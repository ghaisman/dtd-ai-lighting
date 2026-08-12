"""
dual_pulse — Visualises the kick/hat split directly.

Bottom half of the rig (strips 0..N/2-1) is the *kick channel*: a warm
solid flash on every kick, decaying over ~300 ms.
Top half (strips N/2..N-1) is the *hat channel*: a cool sparkle pattern
(fresh random pixel subset per hit) with a short, snappy decay.

The two halves are independent so a kick-only or hat-only beat is
immediately distinguishable.
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class DualPulse(Effect):
    name = "dual_pulse"

    KICK_DECAY_S = 0.30
    HAT_DECAY_S = 0.15
    KICK_COLOR = np.array([255, 110, 40], dtype=np.float32)   # warm orange
    HAT_COLOR = np.array([140, 220, 255], dtype=np.float32)   # cool cyan
    HAT_SPARKLE_FRAC = 0.30   # fraction of LEDs lit on a hat hit

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        self._last_kick_t = 0.0
        self._last_hat_t = 0.0
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3), dtype=np.uint8)
        self._half = max(1, self.num_strips // 2)
        # Sparkle pattern is regenerated on each hat hit so it doesn't strobe.
        self._rng = np.random.default_rng(0xBA5E)
        self._sparkle_idx = np.array([], dtype=np.int32)

    def on_enter(self) -> None:
        super().on_enter()
        self._last_kick_t = 0.0
        self._last_hat_t = 0.0
        self._buf[:] = 0
        self._sparkle_idx = np.array([], dtype=np.int32)

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()

        # Kick channel fires on the scheduled grid beat (pulse latch when the
        # grid is untrusted, manual taps always) instead of state.is_kick — the
        # one-frame flag this effect missed 43-48% of the time (R1). The hat
        # channel keeps its own flag: hats have no grid to schedule against.
        if self.accent_due(now, state=state):
            self._last_kick_t = now
        if state.is_hat:
            self._last_hat_t = now
            n_lit = max(1, int(self.leds_per_strip * self.HAT_SPARKLE_FRAC))
            self._sparkle_idx = self._rng.choice(
                self.leds_per_strip, size=n_lit, replace=False,
            )

        self._buf[:] = 0

        # ── Kick channel: bottom half, solid colour with linear decay. ──
        kick_age = now - self._last_kick_t
        if 0 < kick_age < self.KICK_DECAY_S and self._last_kick_t > 0:
            env = 1.0 - kick_age / self.KICK_DECAY_S
            kick_row = np.clip(self.KICK_COLOR * env, 0, 255).astype(np.uint8)
            for s in range(self._half):
                self._buf[s, :] = kick_row

        # ── Hat channel: top half, sparkle pattern with snappier decay. ──
        hat_age = now - self._last_hat_t
        if (0 < hat_age < self.HAT_DECAY_S and self._last_hat_t > 0
                and self._sparkle_idx.size > 0):
            env = 1.0 - hat_age / self.HAT_DECAY_S
            sparkle = np.clip(self.HAT_COLOR * env, 0, 255).astype(np.uint8)
            for s in range(self._half, self.num_strips):
                self._buf[s, self._sparkle_idx] = sparkle

        self.wled.set_pixels(self._buf)
