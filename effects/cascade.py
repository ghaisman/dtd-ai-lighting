"""
cascade — a shockwave ripples across the rig on each audio pulse.

Triggered by the same fast amplitude pulse detector as stutter_pulse (the
analyzer's PulseFollower → AudioState.last_pulse_t), so it ripples on every
transient and goes rapid-fire through a stutter/rumble, not just on beats.

Three propagation directions, cycled with the V key (toggle_mode):
    center      strips ignite from the centre pair outward to both edges
    front_back  strips ignite in sequence, strip 0 → strip 7 (front to back)
    horizontal  all strips ignite together; the pulse only expands HORIZONTALLY
                from each strip's centre to its ends (no cross-strip travel)

Within every strip the pixel pulse blooms outward from the centre; the modes
differ only in the cross-strip timing.
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class Cascade(Effect):
    name = "cascade"

    MODES = ("center", "front_back", "horizontal")
    TOTAL_PROP_S = 0.16          # time for the wave to cross all strips
    PIXEL_EXPAND_S = 0.20        # per-strip horizontal pulse duration
    LEVEL_END = 0.5              # brightness at the far end of the propagation

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        n = self.num_strips
        self._hit_times = np.full(n, -1.0, dtype=np.float64)
        self._hit_levels = np.zeros(n, dtype=np.float32)
        self._hit_colors = np.zeros((n, 3), dtype=np.float32)
        self._buf = np.zeros((n, self.leds_per_strip, 3), dtype=np.uint8)
        self._seen_pulse_t = 0.0

        # Per-mode "ring" (propagation order) for each strip.
        mid = (n - 1) / 2.0
        self._ring_maps = {
            "center": np.round(np.abs(np.arange(n) - mid)).astype(np.int32),
            "front_back": np.arange(n, dtype=np.int32),
            "horizontal": np.zeros(n, dtype=np.int32),
        }
        self._mode_i = 0
        self._apply_mode()

    def _apply_mode(self) -> None:
        self._rings = self._ring_maps[self.MODES[self._mode_i]]
        self._max_ring = int(self._rings.max())

    def toggle_mode(self) -> "str | None":
        self._mode_i = (self._mode_i + 1) % len(self.MODES)
        self._apply_mode()
        return self.MODES[self._mode_i]

    def on_enter(self) -> None:
        super().on_enter()
        self._hit_times[:] = -1.0
        self._hit_levels[:] = 0.0
        self._buf[:] = 0

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()

        # Fire on each detected amplitude pulse (same source as stutter_pulse).
        if state.last_pulse_t > self._seen_pulse_t:
            self._seen_pulse_t = state.last_pulse_t
            hue = self.freq_to_hue(state.fft_major_peak)
            color = np.array(self.hsv_to_rgb(hue, 0.9, 1.0), dtype=np.float32)
            for s in range(self.num_strips):
                frac = (self._rings[s] / self._max_ring) if self._max_ring else 0.0
                self._hit_times[s] = now + frac * self.TOTAL_PROP_S
                self._hit_levels[s] = self.LEVEL_END ** frac if self._max_ring else 1.0
                self._hit_colors[s] = color

        self._buf[:] = 0
        x = np.arange(self.leds_per_strip, dtype=np.float32)
        center_px = self.leds_per_strip / 2.0

        for s in range(self.num_strips):
            ht = self._hit_times[s]
            if ht < 0 or now < ht:
                continue
            t = now - ht
            if t > self.PIXEL_EXPAND_S:
                continue
            progress = t / self.PIXEL_EXPAND_S          # 0..1
            sigma = max(2.0, progress * self.leds_per_strip * 0.5)
            envelope = (1.0 - progress) * float(self._hit_levels[s])
            pulse = np.exp(-((x - center_px) ** 2) / (2 * sigma ** 2)) * envelope
            color = self._hit_colors[s]
            self._buf[s] = np.clip(pulse[:, None] * color[None, :], 0, 255).astype(np.uint8)

        self.wled.set_pixels(self._buf)
