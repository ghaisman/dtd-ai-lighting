"""
beat_flash — On every detected beat, flash all 8 strips bright with a color
derived from the dominant frequency. Between beats the strips decay back to a
dim ambient glow. Adds a per-strip travelling pulse during the flash so the
200-pixel length is visible (not just a static colored bar).
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class BeatFlash(Effect):
    name = "beat_flash"

    AMBIENT_BRI = 0.10           # baseline brightness between beats
    FLASH_DECAY_S = 0.20         # seconds for full→ambient decay
    PULSE_TRAVEL_S = 0.10        # time for the wash to sweep the strip

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        self._last_beat_t = 0.0
        self._beat_color = (255, 255, 255)
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3), dtype=np.uint8)

    def on_enter(self) -> None:
        super().on_enter()
        self._last_beat_t = 0.0
        self._buf[:] = 0

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()
        # Beat-driven (plus manual taps). Ignoring hats keeps the colour
        # stable instead of flickering on every snare/hi-hat hit. The trigger
        # is the scheduled grid beat / pulse latch, NOT state.is_kick: that
        # flag lives for one 11.6 ms analyzer frame, so polling it at this
        # effect's frame rate dropped 43-48% of the beats outright (R1).
        if self.accent_due(now, state=state):
            self._last_beat_t = now
            hue = self.freq_to_hue(state.fft_major_peak)
            self._beat_color = self.hsv_to_rgb(hue, 0.85, 1.0)

        since = now - self._last_beat_t
        # Decay envelope: 1.0 at beat instant, exponential decay to AMBIENT_BRI.
        if since <= 0 or self._last_beat_t == 0:
            envelope = self.AMBIENT_BRI
        else:
            t = since / self.FLASH_DECAY_S
            envelope = max(self.AMBIENT_BRI, float(np.exp(-3.0 * t)))

        # Travelling pulse position 0..1 along strip; centered around the wash.
        if since < self.PULSE_TRAVEL_S and self._last_beat_t > 0:
            pulse_pos = since / self.PULSE_TRAVEL_S
        else:
            pulse_pos = None

        r, g, b = self._beat_color
        base = np.array([r, g, b], dtype=np.float32) * envelope

        # Build a per-pixel buffer with optional travelling Gaussian pulse.
        x = np.arange(self.leds_per_strip, dtype=np.float32)
        if pulse_pos is not None:
            center = pulse_pos * self.leds_per_strip
            sigma = self.leds_per_strip * 0.15
            pulse = np.exp(-((x - center) ** 2) / (2 * sigma ** 2))
            pulse_color = np.array(self._beat_color, dtype=np.float32) * pulse[:, None]
            strip = np.clip(base[None, :] + pulse_color, 0, 255).astype(np.uint8)
        else:
            strip = np.tile(np.clip(base, 0, 255).astype(np.uint8), (self.leds_per_strip, 1))

        # Same pattern on every strip — wash effect across the whole ceiling.
        for s in range(self.num_strips):
            self._buf[s] = strip

        self.wled.set_pixels(self._buf)
