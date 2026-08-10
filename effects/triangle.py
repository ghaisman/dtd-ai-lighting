"""
triangle — dedicated renderer for the booth triangle, a SECOND WLED device at
cfg.TRIANGLE_WLED_IP (not one of the 8 ceiling strips, not wired in sequence
with them). It runs on its own WLEDController and is driven every frame by the
EffectRunner from the same AudioState as the main effect, so its look stays
coherent with the ceiling no matter which effect (or wled_builtin) is selected:

  • ambient  — a slow color glow whose hue eases toward the melody / dominant
               pitch and whose floor brightness breathes with the volume.
  • beat     — every kick / tap / scheduled beat flashes the whole triangle in
               the beat color and launches a bright pulse that laps the
               perimeter once (wrap-around, so it's seamless across the seam).
  • build    — brightness + saturation lift with build_intensity.
  • drop     — a white-hot strobe burst for a short window after the drop lands
               (age of last_drop_t — matches the ceiling's drop effects and the
               manual "D" berserk overlay).

The triangle is treated as a single ring of cfg.TRIANGLE_LEDS pixels; set_pixels
takes a (1, N, 3) buffer (the controller flattens it to the DDP/DNRGB stream).
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class TriangleRenderer(Effect):
    name = "triangle"

    AMBIENT_BRI = 0.08           # baseline glow between beats
    FLASH_DECAY_S = 0.22         # beat flash → ambient decay
    PULSE_TRAVEL_S = 0.18        # time for the pulse to lap the perimeter once
    DROP_BURST_S = 0.6           # white-hot window after a drop lands
    HUE_EASE = 0.05              # per-frame easing toward the target hue

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        # This device is a single "strip" of its own length, independent of the
        # ceiling rig's LEDS_PER_STRIP / NUM_STRIPS.
        self.n = int(getattr(cfg, "TRIANGLE_LEDS", 60))
        self._buf = np.zeros((1, self.n, 3), dtype=np.uint8)
        self._x = np.arange(self.n, dtype=np.float32)
        self._last_beat_t = 0.0
        self._beat_color = (255, 255, 255)
        self._hue = 0.0

    def on_enter(self) -> None:
        # Blank the triangle (segment 0 on its own controller).
        self.wled.set_all_segments_solid([(0, 0, 0)])
        self._last_beat_t = 0.0
        self._buf[:] = 0

    def blackout(self) -> None:
        """Park the triangle dark (dashboard disable): push one black frame so
        it goes out immediately, then power the device off so it stays dark
        after the realtime override times out."""
        self._buf[:] = 0
        self.wled.set_pixels(self._buf)
        self.wled.set_power(False)
        self._last_beat_t = 0.0

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()
        n = self.n

        # ── Hue eases toward the melody (falls back to the dominant peak) ─
        pitch = state.melody_freq if state.melody_mag > 0 else state.fft_major_peak
        target_hue = self.freq_to_hue(pitch)
        # Shortest-path easing around the hue circle (no red↔violet snap).
        self._hue = (self._hue
                     + self.HUE_EASE * (((target_hue - self._hue + 0.5) % 1.0) - 0.5)) % 1.0

        # ── Beat flash: latch color + reset the perimeter pulse ──────────
        if state.is_kick or state.is_tap_beat or state.is_beat_scheduled:
            self._last_beat_t = now
            # Desaturate a touch as a build peaks so the flash reads brighter.
            sat = 0.9 - 0.35 * float(np.clip(state.build_intensity, 0.0, 1.0))
            self._beat_color = self.hsv_to_rgb(self._hue, sat, 1.0)

        since = now - self._last_beat_t
        if self._last_beat_t == 0.0:
            envelope = self.AMBIENT_BRI
        else:
            envelope = max(self.AMBIENT_BRI,
                           float(np.exp(-since / self.FLASH_DECAY_S)))
        # Volume breathing lifts the ambient floor with loudness.
        envelope = min(1.0, envelope + 0.15 * self.scale(state.sample_smth))

        strip = np.tile(np.array(self._beat_color, dtype=np.float32) * envelope,
                        (n, 1))

        # ── Perimeter pulse: one lap after each beat, wrap-around Gaussian ─
        if self._last_beat_t > 0.0 and since < self.PULSE_TRAVEL_S:
            pos = (since / self.PULSE_TRAVEL_S) * n
            d = np.abs(self._x - pos)
            d = np.minimum(d, n - d)                 # shortest distance on the ring
            sigma = max(1.0, n * 0.06)
            pulse = np.exp(-(d ** 2) / (2.0 * sigma ** 2))
            strip += np.array(self._beat_color, dtype=np.float32) * pulse[:, None]

        # ── Build ramp: lift the whole triangle as energy rises ──────────
        bi = float(np.clip(state.build_intensity, 0.0, 1.0))
        if bi > 0.0:
            strip += np.array(self.hsv_to_rgb(self._hue, 0.6, 1.0),
                              dtype=np.float32) * (0.25 * bi)

        # ── Drop burst: white-hot strobe for a short window post-drop ────
        if state.last_drop_t > 0.0:
            drop_age = now - state.last_drop_t
            if 0.0 <= drop_age < self.DROP_BURST_S:
                k = 1.0 - drop_age / self.DROP_BURST_S
                # ~20 Hz on/off within the burst so it reads as a drop, not a wash.
                if int(drop_age * 40.0) % 2 == 0:
                    strip += 255.0 * k

        self._buf[0] = np.clip(strip, 0, 255).astype(np.uint8)
        self.wled.set_pixels(self._buf)
