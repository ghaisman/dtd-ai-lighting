"""
drop_wave — drops as physical shockwaves.

  build      → a charge glows at the center of every strip, growing and
               heating with build_intensity (white-hot core near the top).
  DROP       → a shockwave erupts from the center: white wavefront racing to
               the strip ends with a hue afterglow trail, repeated as two
               echoes with decaying energy.
  breakdown  → sparse dim twinkles.
  steady     → beat ripples: small waves launched from center on each
               scheduled beat, downbeats bigger.

Uses the last_drop_t timestamp latch, not the one-frame is_drop flag.
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class DropWave(Effect):
    name = "drop_wave"

    WAVE_S = 0.7             # time for the wavefront to reach the strip ends
    ECHOES = 3               # wavefront + echoes
    ECHO_GAP_S = 0.45

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3), dtype=np.uint8)
        self._drop_t = 0.0
        self._beat_t = 0.0
        self._beat_gain = 1.0
        self._hue = 0.62
        self._twinkle = np.random.default_rng(7)

    def on_enter(self) -> None:
        super().on_enter()
        self._drop_t = 0.0
        self._beat_t = 0.0

    def _wave_strip(self, age: float, gain: float, x: np.ndarray) -> np.ndarray:
        """One outward wavefront at `age` seconds, brightness scaled by gain."""
        n = self.leds_per_strip
        half = n / 2.0
        dist = np.abs(x - half) / half               # 0 center … 1 ends
        front = age / self.WAVE_S                    # wavefront position 0..1
        if front > 1.6:
            return np.zeros((n, 3), dtype=np.float32)
        # Narrow white core at the front, hue afterglow behind it.
        core = np.exp(-((dist - front) ** 2) / (2 * 0.035 ** 2))
        behind = np.clip(front - dist, 0.0, 1.0)
        glow = np.exp(-3.0 * behind) * (behind > 0)
        r, g, b = self.hsv_to_rgb(self._hue, 1.0, 1.0)
        out = (np.array([255.0, 255.0, 255.0])[None, :] * core[:, None]
               + np.array([r, g, b], dtype=np.float32)[None, :] * 0.6 * glow[:, None])
        return out * gain

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()
        x = np.arange(self.leds_per_strip, dtype=np.float32)
        n = self.leds_per_strip

        # Age guard: ignore stale drop latches (see strobe_drop).
        if (state.last_drop_t > self._drop_t
                and now - state.last_drop_t < 3.0):
            self._drop_t = state.last_drop_t
            self._hue = (self._hue + 0.13) % 1.0     # new color per drop
        if state.is_beat_scheduled or (state.grid_confidence < 0.2 and state.is_kick):
            self._beat_t = now
            self._beat_gain = 1.0 if state.beat_in_bar == 0 else 0.5

        since_drop = now - self._drop_t if self._drop_t > 0 else 1e9
        strip = np.zeros((n, 3), dtype=np.float32)

        if since_drop < self.WAVE_S + self.ECHOES * self.ECHO_GAP_S:
            # ── Shockwave + echoes ───────────────────────────────────────
            for e in range(self.ECHOES):
                age = since_drop - e * self.ECHO_GAP_S
                if age >= 0:
                    strip += self._wave_strip(age, 1.0 / (1 + e * 1.2), x)

        elif state.section == "build":
            # ── Center charge: grows + heats with intensity ──────────────
            inten = float(np.clip(state.build_intensity, 0.0, 1.0))
            half = n / 2.0
            dist = np.abs(x - half) / half
            radius = 0.08 + 0.85 * inten
            core = np.clip(1.0 - dist / max(radius, 1e-3), 0.0, 1.0) ** 1.5
            hue = 0.62 - 0.54 * inten                # cool blue → hot amber
            r, g, b = self.hsv_to_rgb(hue % 1.0, 1.0 - 0.8 * inten,
                                      0.35 + 0.65 * inten)
            flicker = 1.0 + 0.15 * inten * np.sin(now * (8 + 18 * inten) * 2 * np.pi)
            strip = (np.array([r, g, b], dtype=np.float32)[None, :]
                     * core[:, None] * flicker)

        elif state.section == "breakdown":
            # ── Sparse twinkles ──────────────────────────────────────────
            idx = self._twinkle.integers(0, n, size=3)
            strip[idx] = 30.0

        else:
            # ── Steady: beat ripples ─────────────────────────────────────
            since_beat = now - self._beat_t if self._beat_t > 0 else 1e9
            if since_beat < self.WAVE_S:
                strip += self._wave_strip(since_beat, 0.35 * self._beat_gain, x)
            strip += 6.0                              # faint ambient floor

        self._buf[:] = np.clip(strip, 0, 255).astype(np.uint8)[None, :, :]
        self.wled.set_pixels(self._buf)
