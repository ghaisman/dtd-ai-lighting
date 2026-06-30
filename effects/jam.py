"""
jam — manual performance pads. Play the lights by ear.

A row of keys on the dashboard (Q W E R T Y U I) is 8 pads, one per strip.
Tap along to the music however feels right — there's no "correct" mapping;
it's an instrument. Each hit fires a colored burst down its strip with a
white core that fades; chords (several keys at once) light several strips;
rapid repeats on a pad pump its brightness up (velocity), so a fast roll
builds into a blaze. Untapped strips rest at a dim ambient glow.

Reads pad_last_t from AudioState (per-pad hit timestamps latched by the
analyzer) and compares against its own last-seen times, so hits are never
dropped between the 20 fps effect frames.
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class Jam(Effect):
    name = "jam"

    DECAY_S = 0.45          # per-pad energy decay to ambient
    AMBIENT = 0.05
    CORE_S = 0.12           # white attack flash duration

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        self.n_pads = int(getattr(cfg, "NUM_PADS", 8))
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3),
                             dtype=np.uint8)
        self._x = np.arange(self.leds_per_strip, dtype=np.float32)
        # Per-pad state: energy (0..1+), last hit time, velocity (repeat ramp).
        self._energy = np.zeros(self.n_pads, dtype=np.float32)
        self._hit_t = np.full(self.n_pads, -1e9, dtype=np.float64)
        self._velocity = np.ones(self.n_pads, dtype=np.float32)
        self._seen_t = np.zeros(self.n_pads, dtype=np.float64)
        # Evenly spaced hues across the pads (rainbow row).
        self._hue = np.linspace(0.0, 0.85, self.n_pads, dtype=np.float32)

    def on_enter(self) -> None:
        super().on_enter()
        self._energy[:] = 0.0
        self._buf[:] = 0

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()
        pad_t = state.pad_last_t

        # Detect newly-hit pads (timestamp newer than we've seen).
        for i in range(min(self.n_pads, pad_t.shape[0])):
            if pad_t[i] > self._seen_t[i]:
                self._seen_t[i] = pad_t[i]
                # Velocity: tap again within 250 ms and the pad ramps hotter.
                gap = now - self._hit_t[i]
                self._velocity[i] = min(1.8, self._velocity[i] + 0.35) \
                    if gap < 0.25 else 1.0
                self._hit_t[i] = now
                self._energy[i] = self._velocity[i]

        n = self.leds_per_strip
        for p in range(self.n_pads):
            s = p % self.num_strips
            e = float(self._energy[p])
            since = now - self._hit_t[p]
            env = max(self.AMBIENT, e * float(np.exp(-since / self.DECAY_S)))
            r, g, b = self.hsv_to_rgb(float(self._hue[p]), 0.9,
                                      min(1.0, env))
            strip = np.tile(np.array([r, g, b], dtype=np.float32), (n, 1))
            # White attack core blooms out from the strip center on a hit.
            if 0 <= since < self.CORE_S:
                spread = 1.0 + (since / self.CORE_S) * n * 0.5
                core = np.exp(-((self._x - n / 2.0) ** 2) / (2 * spread ** 2))
                strip += 255.0 * core[:, None] * float(self._velocity[p])
            self._buf[s] = np.clip(strip, 0, 255).astype(np.uint8)

        self.wled.set_pixels(self._buf)
