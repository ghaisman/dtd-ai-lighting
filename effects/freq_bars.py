"""
freq_bars — The first 6 FFT bands drive the last 6 strips (indices 2-7) as
centered VU meters: each bar grows symmetrically out from the middle pixel
toward both ends. Color is a fixed rainbow across the 6 active strips
(bin 0 = red bass, bin 5 = violet); peak markers ride at both tips.
Strips 0 and 1 stay dark.
"""
from __future__ import annotations

import numpy as np

from .base import Effect, AudioState


class FreqBars(Effect):
    name = "freq_bars"

    PEAK_DECAY = 0.92            # how fast the per-strip peak indicator falls
    FILL_SMOOTH = 0.4            # EMA factor for the bar fill itself
    NUM_BINS = 6                 # how many FFT bands to display
    STRIP_OFFSET = 2             # first strip index that gets a bar

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        # Pre-bake bar colors (rainbow across the 6 active strips).
        self._colors = np.zeros((self.NUM_BINS, 3), dtype=np.uint8)
        for i in range(self.NUM_BINS):
            hue = (i / max(self.NUM_BINS - 1, 1)) * 0.75   # red→violet
            self._colors[i] = self.hsv_to_rgb(hue, 0.95, 1.0)

        self._fill = np.zeros(self.NUM_BINS, dtype=np.float32)
        self._peak = np.zeros(self.NUM_BINS, dtype=np.float32)
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3), dtype=np.uint8)
        self._center = self.leds_per_strip // 2
        # Half-length of strip in pixels; bar fills from center to ±half.
        self._half = self.leds_per_strip / 2.0

    def on_enter(self) -> None:
        super().on_enter()
        self._fill[:] = 0
        self._peak[:] = 0
        self._buf[:] = 0

    def update(self, state: AudioState) -> None:
        # First N bands directly (no aggregation). Bands are 0..255 already.
        bands = state.fft_bands.astype(np.float32) / 255.0
        per_strip = bands[:self.NUM_BINS]

        # Smooth the fill (EMA) — prevents flicker on jittery bands.
        self._fill = self.FILL_SMOOTH * per_strip + (1 - self.FILL_SMOOTH) * self._fill
        # Peak indicators: instantly jump to current fill if higher, else decay.
        self._peak = np.maximum(self._peak * self.PEAK_DECAY, self._fill)

        self._buf[:] = 0
        for i in range(self.NUM_BINS):
            s = self.STRIP_OFFSET + i
            # half_lit = how many LEDs to light on each side of center.
            half_lit = int(self._fill[i] * self._half)
            if half_lit > 0:
                # Brightness falls off toward the tips for depth.
                bright = np.linspace(1.0, 0.6, half_lit, dtype=np.float32)
                color = self._colors[i].astype(np.float32)
                # Right side: pixels [center .. center+half_lit), brightening
                # outward becomes dimming → reverse bright for symmetry.
                left_start = max(0, self._center - half_lit)
                left_end = self._center
                right_start = self._center
                right_end = min(self.leds_per_strip, self._center + half_lit)

                left_n = left_end - left_start
                right_n = right_end - right_start
                # Left side: brightest at center (rightmost pixel of slice),
                # dimming toward outside (leftmost). Use bright reversed.
                left_bright = bright[:left_n][::-1]
                right_bright = bright[:right_n]

                self._buf[s, left_start:left_end] = np.clip(
                    left_bright[:, None] * color, 0, 255
                ).astype(np.uint8)
                self._buf[s, right_start:right_end] = np.clip(
                    right_bright[:, None] * color, 0, 255
                ).astype(np.uint8)

            # Peak hats: white markers at both bar tips.
            peak_half = int(self._peak[i] * self._half)
            if peak_half > 0:
                left_tip = max(0, self._center - peak_half)
                right_tip = min(self.leds_per_strip - 1, self._center + peak_half)
                self._buf[s, max(0, left_tip - 1):left_tip + 1] = (255, 255, 255)
                self._buf[s, right_tip:min(self.leds_per_strip, right_tip + 2)] = (255, 255, 255)

        self.wled.set_pixels(self._buf)
