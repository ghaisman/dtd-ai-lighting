"""
berserk_drop — the manual "D" button payoff. Maximum chaos, on command.

Not a selectable mode: the EffectRunner overlays it for BERSERK_DROP_S seconds
whenever a manual drop is triggered, then resumes whatever was playing. So a
single keypress makes the rig go berserk no matter what effect is active.

Sequence (time from the trigger):
    0.00–0.18 s   solid full-white SLAM — the punch
    0.18 s–end    hard ~10 Hz strobe; every on-frame is a different vivid hue
                  with per-strip color chaos and random pixel sparkle, the
                  whole thing decaying in brightness and rate into the resume.
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class BerserkDrop(Effect):
    name = "berserk_drop"

    SLAM_S = 0.18
    HZ_HI = 11.0
    HZ_LO = 5.0

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        self.duration = float(getattr(cfg, "BERSERK_DROP_S", 2.6))
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3),
                             dtype=np.uint8)
        self._t0 = 0.0
        self._rng = np.random.default_rng()
        self._hue = 0.0

    def on_enter(self) -> None:
        # No blanking — we slam instantly. Reset the clock + a fresh palette.
        self._t0 = time.perf_counter()
        self._hue = float(self._rng.random())

    def update(self, state: AudioState) -> None:
        t = time.perf_counter() - self._t0
        k = max(0.0, 1.0 - t / self.duration)        # 1 -> 0 over the burst

        if t < self.SLAM_S:
            self._buf[:] = 255                        # full-white wall
            self.wled.set_pixels(self._buf)
            return

        rate = self.HZ_LO + (self.HZ_HI - self.HZ_LO) * k
        on = (t * rate) % 1.0 < 0.5
        if not on:
            self._buf[:] = 0                          # hard black = punch
            self.wled.set_pixels(self._buf)
            return

        # On-frame: spin the hue fast, give each strip its own offset + a
        # brightness jitter, then pepper in white sparks. Berserk.
        self._hue = (self._hue + 0.13) % 1.0
        v = 0.55 + 0.45 * k
        for s in range(self.num_strips):
            hue = (self._hue + 0.11 * s + 0.05 * self._rng.random()) % 1.0
            jit = v * (0.7 + 0.3 * self._rng.random())
            r, g, b = self.hsv_to_rgb(hue, 0.85, min(1.0, jit))
            self._buf[s] = np.array([r, g, b], dtype=np.uint8)[None, :]
        # Random white sparks across the rig.
        n_spark = int(8 * (0.4 + 0.6 * k))
        ss = self._rng.integers(0, self.num_strips, size=n_spark)
        si = self._rng.integers(0, self.leds_per_strip, size=n_spark)
        self._buf[ss, si] = 255
        self.wled.set_pixels(self._buf)
