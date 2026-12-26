"""Beat This! Live as a stream: audio in, one beat and one downbeat score per 20 ms out.

The network is models/beat_live.onnx (see beat_export.py). It hears log-mel frames of
22.05 kHz audio; the lower half of a 44.1 kHz spectrum of twice the length is the
same thing, so nothing is resampled.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .types import SR

MODEL = Path(__file__).resolve().parent.parent / "models" / "beat_live.onnx"
FPS = 50
N, STEP = 2048, SR // FPS
WINDOW = 256                                  # frames of attention memory in the graph
RINGS = [32] * 3 + [4] * 6                    # heads x bands of each attention memory
PEAK = 0.5                                    # peak of the mean mel magnitude in mastered music
QUIET = PEAK * 10 ** (-60 / 20)               # 60 dB below that counts as silence, not as quiet music
RELEASE = np.exp(-1 / (20 * FPS))             # forget a loud passage in about 20 s
CONV = [(1, 128), (32, 32), (64, 16), (128, 8)]


def mel_bank(bands=128, lo=30.0, hi=11000.0):
    """Triangles on the Slaney mel scale (linear below 1 kHz, logarithmic above), rows = bands."""
    knee, per_octave = 15.0, 27.0 / np.log(6.4)
    mel = lambda f: np.where(f < 1000, f * 3 / 200, knee + np.log(np.maximum(f, 1e-9) / 1000) * per_octave)  # noqa: E731
    m = np.linspace(mel(np.float64(lo)), mel(np.float64(hi)), bands + 2)
    f = np.where(m < knee, m * 200 / 3, 1000 * np.exp((m - knee) / per_octave))
    bins = np.arange(N // 4 + 1) * SR / N
    up = (bins - f[:-2, None]) / np.diff(f)[:-1, None]
    down = (f[2:, None] - bins) / np.diff(f)[1:, None]
    top = np.cos(np.pi / 2 * np.clip((bins - 10230) / 620, 0, 1)) ** 2      # as the usual 22 kHz resampler rolls off
    return (np.maximum(0, np.minimum(up, down)) * top).astype(np.float32)


class Mel:
    """Streaming log-mel spectrogram. Frame i is centred on sample i * STEP.

    The network knows music at mastered level, so frames are scaled by their recent
    peak: turning the input up or down changes nothing."""

    def __init__(self):
        self.window = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N) / N)).astype(np.float32) / N ** .5 / 2 ** .5
        self.bank = mel_bank()
        self.buf = np.zeros(N // 2, np.float32)
        self.peak = QUIET
        self.hush = 0                         # silent frames in a row

    def push(self, x):
        self.buf = np.concatenate([self.buf, x])
        out = []
        while len(self.buf) >= N:
            mel = self.bank @ np.abs(np.fft.rfft(self.buf[:N] * self.window)[:N // 4 + 1])
            self.buf = self.buf[STEP:]
            self.hush = self.hush + 1 if mel.mean() < QUIET else 0
            self.peak = max(QUIET, mel.mean(), self.peak * RELEASE)
            out.append(np.log1p(np.float32(1000 * PEAK / self.peak) * mel))
        return out


class Net:
    def __init__(self, model=MODEL):
        import onnxruntime as ort
        o = ort.SessionOptions()
        o.intra_op_num_threads = o.inter_op_num_threads = 1
        self.run = ort.InferenceSession(str(model), o, providers=["CPUExecutionProvider"]).run
        self.freqs = 10000.0 ** (-np.arange(16) / 16)
        self.reset()

    def reset(self):
        self.keys = {f"k{i}": np.zeros((h, 32, WINDOW), np.float32) for i, h in enumerate(RINGS)}
        self.values = {f"v{i}": np.zeros((h, WINDOW, 32), np.float32) for i, h in enumerate(RINGS)}
        self.i = 0
        self.mask = np.full(WINDOW, -1e9, np.float32)
        self.conv = {f"conv{i}": np.zeros((1, c, f, 2), np.float32) for i, (c, f) in enumerate(CONV)}

    def step(self, mel):
        """One log-mel frame -> (beat, downbeat) scores, 0 = as likely as not."""
        angle = self.i * self.freqs
        cos, sin = np.cos(angle), np.sin(angle)
        r = self.run(None, {"mel": mel, "cos": np.r_[cos, cos].astype(np.float32), "sin": np.r_[-sin, sin].astype(np.float32),
                            "mask": self.mask, **self.conv, **self.keys, **self.values})
        slot = self.i % WINDOW
        self.conv = dict(zip(self.conv, r[1:5]))
        for i in range(len(RINGS)):
            self.keys[f"k{i}"][:, :, slot] = r[5 + 2 * i][:, 0]
            self.values[f"v{i}"][:, slot] = r[6 + 2 * i][:, 0]
        self.mask[slot] = 0
        self.i += 1
        return r[0]
