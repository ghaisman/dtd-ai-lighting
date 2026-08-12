"""
rainbow_rain — Coloured drops fall from the "top" of each strip toward the
center, fading as they descend. New drops spawn on every beat (and randomly
in between proportional to mid/high energy). Hue is set per-drop from the
dominant frequency at spawn time.
"""
from __future__ import annotations

import random
import time
from collections import deque

import numpy as np

from .base import Effect, AudioState


class RainbowRain(Effect):
    name = "rainbow_rain"

    MAX_DROPS_PER_STRIP = 8
    BASE_SPEED_PX_S = 90.0       # fallback when BPM is unknown
    DROP_SIGMA = 3.0
    DROP_LIFETIME_S = 1.5
    AMBIENT = 0.04

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        # Each drop: (start_t, color, speed_px_s, lane_start_pos)
        self._drops: list[deque] = [deque() for _ in range(self.num_strips)]
        self._last_t = time.perf_counter()
        self._spawn_accum = 0.0
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3), dtype=np.uint8)
        self._rng = random.Random(0xC0FFEE)

    def on_enter(self) -> None:
        super().on_enter()
        for d in self._drops:
            d.clear()
        self._buf[:] = 0
        self._last_t = time.perf_counter()

    def _spawn(self, now: float, color: np.ndarray, speed: float) -> None:
        # Pick a strip with the fewest active drops to spread the rain.
        strip_idx = int(np.argmin([len(d) for d in self._drops]))
        if len(self._drops[strip_idx]) >= self.MAX_DROPS_PER_STRIP:
            return
        self._drops[strip_idx].append((now, color.copy(), speed))

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()
        dt = max(1e-3, now - self._last_t)
        self._last_t = now

        bpm = state.bpm if state.bpm > 30 else 110.0
        # Speed is tuned so a drop crosses the strip in roughly one beat.
        speed_px_s = max(self.BASE_SPEED_PX_S,
                         (bpm / 60.0) * self.leds_per_strip * 0.45)

        # Kick → heavy, slow warm drop. Hat → fast bright cool drop.
        # Different speed/colour profiles per percussion type so the two
        # channels are visually distinguishable on the same strips.
        # The warm drop spawns on the scheduled grid beat (pulse latch when the
        # grid is untrusted) rather than on state.is_kick, whose one-frame life
        # cost this effect 43-48% of its beats at 50 fps (R1). Hats keep their
        # own flag — there is no grid to schedule a hi-hat against.
        if self.accent_due(now, state=state):
            kick_color = np.array((255, 120, 60), dtype=np.float32)
            self._spawn(now, kick_color, speed_px_s * 0.7)
        if state.is_hat:
            hat_color = np.array((150, 220, 255), dtype=np.float32)
            self._spawn(now, hat_color, speed_px_s * 1.6)

        # Continuous trickle proportional to mid/high energy.
        mid_hi = (self.scale(state.energy_mid) + self.scale(state.energy_high)) / 2.0
        self._spawn_accum += mid_hi * dt * 4.0   # ~4 drops/sec at full mid+hi
        while self._spawn_accum >= 1.0:
            self._spawn_accum -= 1.0
            hue = self._rng.random()
            color = np.array(self.hsv_to_rgb(hue, 0.9, 1.0), dtype=np.float32)
            self._spawn(now, color, speed_px_s)

        # Render: ambient white-ish baseline, then sum drop Gaussians.
        x = np.arange(self.leds_per_strip, dtype=np.float32)
        self._buf[:] = int(255 * self.AMBIENT)

        for s in range(self.num_strips):
            if not self._drops[s]:
                continue
            strip = np.zeros((self.leds_per_strip, 3), dtype=np.float32)
            # Iterate over a copy because we may evict expired drops.
            still: deque = deque()
            for start_t, color, speed in self._drops[s]:
                age = now - start_t
                if age > self.DROP_LIFETIME_S:
                    continue
                pos = age * speed
                if pos > self.leds_per_strip + 4 * self.DROP_SIGMA:
                    continue
                still.append((start_t, color, speed))
                envelope = max(0.0, 1.0 - age / self.DROP_LIFETIME_S)
                gauss = np.exp(-((x - pos) ** 2) / (2 * self.DROP_SIGMA ** 2)) * envelope
                strip += gauss[:, None] * color[None, :]
            self._drops[s] = still
            self._buf[s] = np.clip(self._buf[s].astype(np.float32) + strip,
                                   0, 255).astype(np.uint8)

        self.wled.set_pixels(self._buf)
