"""
beatnet.features — the one and only log-mel front-end.

Everything that turns audio into model input goes through `MelExtractor`, so
the collector (offline, from a recorded WAV), the trainer (offline) and
soundserver (online, frame by frame) all produce byte-identical features.

Why log-mel and not the raw 2049-bin rfft the analyzer already has?
  • 64 mel bins is a far smaller, smoother input for a tiny CNN to learn from.
  • log1p compression mirrors what the existing onset detector relies on:
    attacks stay visible at any loudness and the feature can't drift the way an
    AGC'd value does.

Frame timing is matched *exactly* to AudioAnalyzer._process(): a rolling
FFT_CHUNK buffer is advanced HOP_SIZE samples per frame and a Hann-windowed
rfft is taken. Frame i therefore ends at input sample (i+1)*HOP_SIZE — the same
instant the live analyzer would have emitted that frame.
"""
from __future__ import annotations

import numpy as np

import config as cfg


def hz_to_mel(f: np.ndarray | float) -> np.ndarray | float:
    """HTK mel scale (matches the common definition used by librosa's 'htk')."""
    return 2595.0 * np.log10(1.0 + np.asarray(f, dtype=np.float64) / 700.0)


def mel_to_hz(m: np.ndarray | float) -> np.ndarray | float:
    return 700.0 * (10.0 ** (np.asarray(m, dtype=np.float64) / 2595.0) - 1.0)


def build_mel_filterbank(sr: int, n_fft: int, n_mels: int,
                         fmin: float, fmax: float) -> tuple[np.ndarray, np.ndarray]:
    """
    Return (filterbank [n_mels, n_bins], center_freqs_hz [n_mels]).

    Triangular filters evenly spaced on the mel scale. Not area-normalized —
    we feed magnitudes straight through log1p, so a constant per-filter gain
    would just shift the log baseline uniformly and is irrelevant to a net with
    its own per-bin normalization.
    """
    n_bins = n_fft // 2 + 1
    fft_freqs = np.linspace(0.0, sr / 2.0, n_bins)
    mel_pts = np.linspace(hz_to_mel(fmin), hz_to_mel(fmax), n_mels + 2)
    hz_pts = mel_to_hz(mel_pts)

    fb = np.zeros((n_mels, n_bins), dtype=np.float32)
    for i in range(n_mels):
        lo, ctr, hi = hz_pts[i], hz_pts[i + 1], hz_pts[i + 2]
        left = (fft_freqs - lo) / (ctr - lo) if ctr > lo else np.zeros_like(fft_freqs)
        right = (hi - fft_freqs) / (hi - ctr) if hi > ctr else np.zeros_like(fft_freqs)
        fb[i] = np.maximum(0.0, np.minimum(left, right))
    center_freqs = hz_pts[1:-1].astype(np.float32)
    return fb, center_freqs


class MelExtractor:
    """
    Stateless log-mel transformer. Construct once, reuse everywhere.

    The FFT geometry (sample rate, window size, hop) is locked to config so it
    matches AudioAnalyzer; only the mel resolution/range is BeatNet-specific.
    """

    def __init__(self, sr: int, n_fft: int, hop: int,
                 n_mels: int, fmin: float, fmax: float) -> None:
        self.sr = int(sr)
        self.n_fft = int(n_fft)
        self.hop = int(hop)
        self.n_mels = int(n_mels)
        self.fmin = float(fmin)
        self.fmax = float(fmax)
        self.window = np.hanning(self.n_fft).astype(np.float32)
        self.filterbank, self.center_freqs = build_mel_filterbank(
            self.sr, self.n_fft, self.n_mels, self.fmin, self.fmax
        )

    # ── Construction helpers ──────────────────────────────────────────
    @classmethod
    def from_config(cls) -> "MelExtractor":
        return cls(
            sr=cfg.SAMPLE_RATE, n_fft=cfg.FFT_CHUNK, hop=cfg.HOP_SIZE,
            n_mels=cfg.NN_N_MELS, fmin=cfg.NN_MEL_FMIN, fmax=cfg.NN_MEL_FMAX,
        )

    @classmethod
    def from_params(cls, params: dict) -> "MelExtractor":
        return cls(
            sr=params["sr"], n_fft=params["n_fft"], hop=params["hop"],
            n_mels=params["n_mels"], fmin=params["fmin"], fmax=params["fmax"],
        )

    def params(self) -> dict:
        return {
            "sr": self.sr, "n_fft": self.n_fft, "hop": self.hop,
            "n_mels": self.n_mels, "fmin": self.fmin, "fmax": self.fmax,
        }

    # ── The transforms ────────────────────────────────────────────────
    def spectrum_to_mel(self, spectrum: np.ndarray) -> np.ndarray:
        """
        Linear rfft magnitude [n_bins] → log-mel [n_mels].

        `spectrum` must be exactly what the analyzer computes:
        np.abs(np.fft.rfft(hann * fft_buf, n=n_fft)).  This is the online path.
        """
        mel = self.filterbank @ spectrum
        return np.log1p(mel).astype(np.float32)

    def melgram_from_audio(self, audio: np.ndarray) -> np.ndarray:
        """
        Whole-clip log-mel spectrogram [n_frames, n_mels]. The offline path used
        by the collector (for snapping) and the trainer.

        Replicates AudioAnalyzer's rolling buffer precisely: one frame per hop,
        each frame the rfft of the most recent n_fft samples (front zero-padded
        for the first few frames, exactly like a freshly-started analyzer).
        """
        audio = np.ascontiguousarray(audio, dtype=np.float32)
        n = audio.shape[0]
        n_frames = n // self.hop
        if n_frames == 0:
            return np.zeros((0, self.n_mels), dtype=np.float32)

        buf = np.zeros(self.n_fft, dtype=np.float32)
        out = np.empty((n_frames, self.n_mels), dtype=np.float32)
        for i in range(n_frames):
            chunk = audio[i * self.hop:(i + 1) * self.hop]
            buf = np.roll(buf, -self.hop)
            buf[-self.hop:] = chunk
            spec = np.abs(np.fft.rfft(buf * self.window, n=self.n_fft))
            out[i] = self.spectrum_to_mel(spec)
        return out

    # ── Time/frame conversion (depends only on hop & sr) ──────────────
    def time_to_frame(self, t_seconds: float) -> int:
        """Audio time (s) → index of the frame whose window ends at that time."""
        return max(0, int(round(t_seconds * self.sr / self.hop)) - 1)

    def frame_to_time(self, frame: int) -> float:
        return (frame + 1) * self.hop / self.sr

    def band_bins(self, lo_hz: float, hi_hz: float) -> np.ndarray:
        """Indices of mel bins whose center frequency falls in [lo, hi]."""
        return np.where((self.center_freqs >= lo_hz) &
                        (self.center_freqs <= hi_hz))[0]
