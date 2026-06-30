"""
stutter_pulse — locks onto the gated/chopped pulses in a track.

Built for the stutter sections in tracks like Fred again..'s "Rumble",
"Five Hours", "Food for the Soul": when the sub-bass gets rapidly gated, the
whole rig flashes on each pulse. It reads the analyzer's PulseFollower
(last_pulse_t / pulse_level / pulse_rate), which runs at 86 fps so it catches
pulses the 20 fps effect loop couldn't see on its own.

It stays restrained on ordinary music (sparse pulses = a soft beat throb) and
ramps to a hard white strobe as pulse DENSITY climbs — so engaging it during a
build/rumble lights up exactly when the stutter kicks in. Pulse color tracks
the dominant pitch so different sections read differently; a held drop fades
the strobe back down.
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class StutterPulse(Effect):
    name = "stutter_pulse"

    FLASH_DECAY_S = 0.11      # per-pulse brightness decay (fast = punchy)
    AMBIENT = 0.04
    DENSE_RATE = 6.0          # pulses/sec at which we're at full strobe intensity

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3),
                             dtype=np.uint8)
        self._x = np.arange(self.leds_per_strip, dtype=np.float32)
        self._seen_pulse_t = 0.0
        self._flash_t = -1e9
        self._flash_level = 0.0
        self._hue = 0.55
        self._side = 0           # alternate strobe position for visual variety

    def on_enter(self) -> None:
        super().on_enter()
        self._buf[:] = 0
        self._flash_t = -1e9

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()

        # New pulse since last frame? (timestamp latch survives 20 fps sampling)
        if state.last_pulse_t > self._seen_pulse_t:
            self._seen_pulse_t = state.last_pulse_t
            self._flash_t = now
            self._flash_level = max(0.35, float(state.pulse_level))
            self._side ^= 1
            if state.fft_major_peak > 0:
                self._hue = self.freq_to_hue(state.fft_major_peak)

        # Density 0..1 — how stutter-y is this section right now.
        density = float(np.clip(state.pulse_rate / self.DENSE_RATE, 0.0, 1.0))

        since = now - self._flash_t
        env = float(np.exp(-since / self.FLASH_DECAY_S)) * self._flash_level
        bri = max(self.AMBIENT, env)

        # Sparse pulses (low density): a soft colored throb on the whole rig.
        # Dense pulses (a real stutter): hard near-white strobe, and the flash
        # snaps between halves of the rig each pulse for a chopped feel.
        sat = 0.85 * (1.0 - density)            # de-saturate toward white when dense
        r, g, b = self.hsv_to_rgb(self._hue, sat, bri)
        bright = np.clip(np.array([r, g, b], dtype=np.float32), 0, 255).astype(np.uint8)

        if density > 0.4:
            # Real stutter: the bright half snaps between top/bottom each
            # pulse (chopped feel); the other half sits dark.
            dim = (bright.astype(np.float32) * 0.15).astype(np.uint8)
            self._buf[:] = dim[None, None, :]
            half = self.num_strips // 2
            lo, hi = (0, half) if self._side else (half, self.num_strips)
            self._buf[lo:hi] = bright[None, None, :]
        else:
            # Ordinary music: soft whole-rig throb on each pulse.
            self._buf[:] = bright[None, None, :]

        self.wled.set_pixels(self._buf)
