"""
beatnet.infer — the runtime adapter soundserver imports.

RealTimeBeatNet wraps a trained checkpoint behind the same one-call-per-hop
interface the SpectralFluxOnsetDetector exposes, so AudioAnalyzer can swap
engines with a config flag and nothing else changes.

State carried between calls:
  • a ring buffer of the last `receptive_field` normalized mel frames, and
  • per-class refractory timers,
so each .update() is one tiny forward pass + threshold + refractory.

torch is imported lazily inside __init__ so that merely importing this module
(which soundserver does in a try/except) doesn't hard-require torch — a missing
torch surfaces as a clean RuntimeError the caller catches to fall back.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .features import MelExtractor


@dataclass
class BeatNetResult:
    is_kick: bool
    is_hat: bool
    kick_prob: float
    hat_prob: float
    # Drop head outputs (0/False when the checkpoint has no drop head).
    # is_drop only ever fires when a drop threshold is configured
    # (cfg.NN_DROP_THRESHOLD); otherwise the probability is probe-only.
    drop_prob: float = 0.0
    is_drop: bool = False


class RealTimeBeatNet:
    def __init__(self, model_path: str,
                 kick_threshold: float | None = None,
                 hat_threshold: float | None = None,
                 kick_refractory_s: float = 0.09,
                 hat_refractory_s: float = 0.04,
                 drop_threshold: float | None = None,
                 drop_refractory_s: float = 8.0,
                 device: str = "cpu") -> None:
        try:
            import torch  # noqa: F401  (lazy; absence → RuntimeError below)
        except ImportError as e:
            raise RuntimeError(
                "PyTorch is required for BEAT_ENGINE='nn'. "
                "Install it (pip install torch) or set BEAT_ENGINE='spectralflux'."
            ) from e
        import torch
        from .model import BeatTCN

        self._torch = torch
        ckpt = torch.load(model_path, map_location=device)

        self.extractor = MelExtractor.from_params(ckpt["feature"])
        self.classes: list[str] = list(ckpt.get("classes", ["kick", "hat"]))

        self.model = BeatTCN(n_mels=self.extractor.n_mels, **ckpt["hparams"])
        self.model.load_state_dict(ckpt["model_state"])
        self.model.to(device).eval()
        self.device = device

        self.context = int(ckpt.get("receptive_field", self.model.receptive_field))
        norm = ckpt["norm"]
        self._mean = np.asarray(norm["mean"], dtype=np.float32)[:, None]
        self._std = np.asarray(norm["std"], dtype=np.float32)[:, None]

        # Thresholds: explicit arg wins; else the value baked in at train time;
        # else a neutral 0.5.
        baked = ckpt.get("thresholds", {})
        self.kick_threshold = self._pick(kick_threshold, baked.get("kick"), 0.5)
        self.hat_threshold = self._pick(hat_threshold, baked.get("hat"), 0.5)
        self.kick_refractory_s = float(kick_refractory_s)
        self.hat_refractory_s = float(hat_refractory_s)
        # Drop head: only meaningful when the checkpoint trained one. The
        # threshold is NOT defaulted from the checkpoint — None means "probe
        # only" (probability exposed, no firing) until the user opts in via
        # cfg.NN_DROP_THRESHOLD.
        self.has_drop = "drop" in self.classes
        self.drop_threshold = drop_threshold
        self.drop_refractory_s = float(drop_refractory_s)
        self._dr = {"p1": 0.0, "p2": 0.0, "t1": -1e9, "last": -1e9}
        self.last_drop_prob = 0.0

        self._buf = np.zeros((self.extractor.n_mels, self.context), dtype=np.float32)
        # Per-class peak-picker state: the two most recent probabilities and the
        # timestamp of the one-frame-ago sample (the peak candidate), plus the
        # last-fire time for refractory gating. See update() for the algorithm.
        self._k = {"p1": 0.0, "p2": 0.0, "t1": -1e9, "last": -1e9}
        self._h = {"p1": 0.0, "p2": 0.0, "t1": -1e9, "last": -1e9}
        self.last_kick_prob = 0.0
        self.last_hat_prob = 0.0

    @staticmethod
    def _pick(*candidates) -> float:
        for c in candidates:
            if c is not None:
                return float(c)
        return 0.5

    def update(self, spectrum: np.ndarray, now: float) -> BeatNetResult:
        """
        spectrum: linear rfft magnitude for this hop — exactly what
        AudioAnalyzer already computes (np.abs(np.fft.rfft(hann*fft_buf))).
        now: a perf_counter timestamp, for refractory gating.
        """
        torch = self._torch
        mel = self.extractor.spectrum_to_mel(spectrum)             # [n_mels]
        col = (mel[:, None] - self._mean) / self._std              # [n_mels, 1]

        # Advance the ring buffer by one frame.
        self._buf = np.roll(self._buf, -1, axis=1)
        self._buf[:, -1:] = col

        with torch.no_grad():
            x = torch.from_numpy(self._buf[None])                  # [1, n_mels, ctx]
            logits = self.model(x)                                 # [1, n_out, ctx]
            probs = torch.sigmoid(logits[0, :, -1]).cpu().numpy()  # last frame only

        kp = float(probs[0])
        hp = float(probs[1]) if probs.shape[0] > 1 else 0.0
        self.last_kick_prob = kp
        self.last_hat_prob = hp

        # Causal local-max peak-picking — the runtime twin of the trainer's
        # peak_pick(). We fire on the *previous* frame (one ago) once we can see
        # it was a genuine local maximum: p1 >= its neighbours p2 (older) and the
        # current prob, and over threshold, and past the refractory gap. This
        # fires exactly once per onset regardless of plateau width, and unlike a
        # bare threshold crossing it's robust when the probability hovers near
        # the threshold. Cost: one hop (~11.6 ms) of latency, far below the
        # analyzer's existing FFT latency and imperceptible for lighting.
        is_kick = self._peak(self._k, kp, now, self.kick_threshold,
                             self.kick_refractory_s)
        is_hat = self._peak(self._h, hp, now, self.hat_threshold,
                            self.hat_refractory_s)

        dp = 0.0
        is_drop = False
        if self.has_drop and probs.shape[0] > 2:
            dp = float(probs[2])
            self.last_drop_prob = dp
            if self.drop_threshold is not None:
                is_drop = self._peak(self._dr, dp, now, self.drop_threshold,
                                     self.drop_refractory_s)
        return BeatNetResult(is_kick, is_hat, kp, hp, dp, is_drop)

    @staticmethod
    def _peak(st: dict, cur: float, now: float, thr: float, refr: float) -> bool:
        """Advance one class's peak-picker; return True if the prior frame peaked."""
        p1, p2, t1 = st["p1"], st["p2"], st["t1"]
        fire = (p1 >= thr and p1 >= p2 and p1 >= cur
                and (t1 - st["last"]) >= refr)
        if fire:
            st["last"] = t1
        # Shift the two-frame window forward.
        st["p2"], st["p1"], st["t1"] = p1, cur, now
        return fire

    def reset(self) -> None:
        self._buf[:] = 0.0
        self._k = {"p1": 0.0, "p2": 0.0, "t1": -1e9, "last": -1e9}
        self._h = {"p1": 0.0, "p2": 0.0, "t1": -1e9, "last": -1e9}
        self._dr = {"p1": 0.0, "p2": 0.0, "t1": -1e9, "last": -1e9}
        self.last_kick_prob = 0.0
        self.last_hat_prob = 0.0
        self.last_drop_prob = 0.0
