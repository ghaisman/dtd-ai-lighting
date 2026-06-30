"""
build_drop — structure-aware showcase effect.

Steady sections: bar-synced pulse — each beat flashes, the downbeat (beat 1)
flashes harder, hue rotates once per bar. Uses is_beat_scheduled so flashes
land ON the beat, not one frame after it.

Builds: a charge-up — strips fill from the outer edges toward the center as
build_intensity rises, color heating from amber toward white, with an
accelerating shimmer.

Drop: full-white slam that decays into the steady look over ~1.5 s.

Breakdowns: dim slow breathing glow.
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class BuildDrop(Effect):
    name = "build_drop"

    DROP_DECAY_S = 1.5
    BEAT_DECAY_S = 0.25

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3), dtype=np.uint8)
        self._drop_t = 0.0
        self._beat_t = 0.0
        self._beat_gain = 1.0       # downbeats hit harder
        self._hue = 0.0

    def on_enter(self) -> None:
        super().on_enter()
        self._drop_t = 0.0
        self._beat_t = 0.0

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()
        x = np.arange(self.leds_per_strip, dtype=np.float32)

        # last_drop_t (timestamp latch) instead of is_drop: the one-frame flag
        # can fall between two 20 fps effect frames and be missed entirely.
        # Age-guarded so a freshly-activated effect ignores stale drops.
        if (state.last_drop_t > self._drop_t
                and now - state.last_drop_t < 3.0):
            self._drop_t = state.last_drop_t
        # Scheduled beats land on the grid; raw kicks cover unlocked passages.
        if state.is_beat_scheduled or (state.grid_confidence < 0.2 and state.is_kick):
            self._beat_t = now
            self._beat_gain = 1.0 if state.beat_in_bar == 0 else 0.55
            # One hue step per beat → full rotation each bar.
            self._hue = (self._hue + 0.25 / 4) % 1.0

        since_drop = now - self._drop_t if self._drop_t > 0 else 1e9

        if since_drop < self.DROP_DECAY_S:
            # ── Drop slam: white flash decaying into color ───────────────
            k = float(np.exp(-3.0 * since_drop / self.DROP_DECAY_S))
            r, g, b = self.hsv_to_rgb(self._hue, 1.0 - k, max(k, 0.25))
            strip = np.tile(np.array([r, g, b], dtype=np.uint8),
                            (self.leds_per_strip, 1))
            self._buf[:] = strip[None, :, :]

        elif state.section == "build":
            # ── Charge-up: edges → center fill, amber → white ────────────
            inten = float(np.clip(state.build_intensity, 0.0, 1.0))
            half = self.leds_per_strip / 2.0
            dist = np.abs(x - half) / half          # 0 center … 1 edges
            filled = dist > (1.0 - inten)           # fill grows inward
            hue = 0.08 * (1.0 - inten)              # amber cooling to white-hot
            r, g, b = self.hsv_to_rgb(hue, 1.0 - 0.7 * inten, 0.4 + 0.6 * inten)
            # Accelerating shimmer keeps the charge feeling alive.
            shimmer = 0.75 + 0.25 * np.sin(
                now * (4.0 + 10.0 * inten) * 2 * np.pi + x * 0.3)
            strip = np.zeros((self.leds_per_strip, 3), dtype=np.float32)
            strip[filled] = (np.array([r, g, b], dtype=np.float32)[None, :]
                             * shimmer[filled, None])
            self._buf[:] = np.clip(strip, 0, 255).astype(np.uint8)[None, :, :]

        elif state.section == "breakdown":
            # ── Dim breathing glow ───────────────────────────────────────
            breathe = 0.06 + 0.05 * (0.5 + 0.5 * np.sin(now * 0.8 * 2 * np.pi))
            r, g, b = self.hsv_to_rgb(self._hue, 0.9, breathe)
            self._buf[:] = np.array([r, g, b], dtype=np.uint8)[None, None, :]

        else:
            # ── Steady: bar-synced beat pulse ────────────────────────────
            since_beat = now - self._beat_t if self._beat_t > 0 else 1e9
            env = float(np.exp(-3.0 * since_beat / self.BEAT_DECAY_S))
            bri = 0.08 + 0.92 * env * self._beat_gain
            r, g, b = self.hsv_to_rgb(self._hue, 0.85, bri)
            strip = np.tile(np.array([r, g, b], dtype=np.uint8),
                            (self.leds_per_strip, 1))
            self._buf[:] = strip[None, :, :]

        self.wled.set_pixels(self._buf)
