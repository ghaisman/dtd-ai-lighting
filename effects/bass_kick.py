"""
bass_kick — Triggered by `state.is_energy_beat` (bass-band onset). Each kick
slams a different strip with a bright pulse from both ends that converges in
the middle, while every other strip glows dim ambient. The active strip cycles
through 0..7 so a 4-on-the-floor pattern paints across the ceiling.
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class BassKick(Effect):
    name = "bass_kick"

    KICK_DECAY_S = 0.45          # how long each kick stays visible
    PULSE_SIGMA = 9.0            # width of the convergent pulses (pixels)
    AMBIENT = 0.06               # background brightness on idle strips

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        self._kick_strip = 0
        self._kick_time = np.full(self.num_strips, -10.0, dtype=np.float64)
        self._kick_color = np.zeros((self.num_strips, 3), dtype=np.float32)
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3), dtype=np.uint8)

    def on_enter(self) -> None:
        super().on_enter()
        self._kick_strip = 0
        self._kick_time[:] = -10.0
        self._buf[:] = 0

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()

        # Beat trigger: keeps this effect locked to the groove so hats/snares
        # don't reassign the active strip. Manual taps also count — they're the
        # user driving the show directly. The scheduled grid beat (or the pulse
        # latch when the grid is untrusted) replaces state.is_kick, a one-frame
        # flag this effect's poll rate missed 43-48% of the time (R1).
        triggered = self.accent_due(now, state=state)
        if triggered:
            self._kick_strip = (self._kick_strip + 1) % self.num_strips
            hue = self.freq_to_hue(state.fft_major_peak)
            self._kick_color[self._kick_strip] = np.array(
                self.hsv_to_rgb(hue, 0.9, 1.0), dtype=np.float32
            )
            self._kick_time[self._kick_strip] = now

        x = np.arange(self.leds_per_strip, dtype=np.float32)
        center = self.leds_per_strip / 2.0
        self._buf[:] = 0

        for s in range(self.num_strips):
            age = now - self._kick_time[s]
            if age < 0 or age > self.KICK_DECAY_S:
                # Dim ambient: just a faint version of last color (or white).
                col = self._kick_color[s]
                if col.sum() == 0:
                    col = np.array([255, 255, 255], dtype=np.float32)
                self._buf[s, :] = (col * self.AMBIENT).astype(np.uint8)
                continue

            # Two pulses race from each end toward the center.
            progress = age / self.KICK_DECAY_S         # 0..1
            envelope = (1.0 - progress)                # brightness fades
            pos = progress * center                    # distance traveled inward
            left_center = pos
            right_center = self.leds_per_strip - 1 - pos

            pulse = (np.exp(-((x - left_center) ** 2) / (2 * self.PULSE_SIGMA ** 2))
                     + np.exp(-((x - right_center) ** 2) / (2 * self.PULSE_SIGMA ** 2)))
            pulse = np.clip(pulse, 0, 1.0) * envelope

            color = self._kick_color[s]
            strip = pulse[:, None] * color[None, :] + color * self.AMBIENT
            self._buf[s] = np.clip(strip, 0, 255).astype(np.uint8)

        self.wled.set_pixels(self._buf)
