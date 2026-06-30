"""
build_strobe — build_drop's charge-up married to strobe_drop's burst,
with the longest, punchiest drop in the set.

  build      → build_drop's signature: strips fill from the outer edges
               toward the center as build_intensity rises, color heating
               amber → white-hot, shimmer accelerating. Above ~0.85
               intensity, pre-drop white blinks start cutting in at an
               increasing rate — the rig audibly "counts in" the drop.
  DROP       → 5 s sequence: a double slam (full-white wall, brief gap,
               second slam) → hard-contrast strobe decaying 10 → 4 Hz,
               white tinting toward the hue as it cools → settles into the
               beat pulse.
  breakdown  → dim breathing glow.
  steady     → bar-synced pulse (downbeats hit harder), hue rotating once
               per bar.

A build that collapses high→0 without a detected drop fires a shortened
burst so a missed slam never reads as a fizzle.
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class BuildStrobe(Effect):
    name = "build_strobe"

    SLAM_S = 0.30            # first solid-white wall
    SLAM2_AT = 0.45          # second slam start (after a 0.15 s black gap)
    SLAM2_S = 0.20
    HZ_HI = 10.0             # opening strobe rate (clean at the 20 fps cap)
    HZ_LO = 4.0
    MINI_BURST_S = 2.5       # collapsed-build fallback
    BEAT_DECAY_S = 0.25

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        # Drop sequence length is a config knob (BUILD_STROBE_BURST_S); the
        # strobe rate/brightness profile is normalized and stretches with it.
        self.BURST_S = float(getattr(cfg, "BUILD_STROBE_BURST_S", 8.0))
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3),
                             dtype=np.uint8)
        self._drop_t = 0.0
        self._burst_len = self.BURST_S
        self._beat_t = 0.0
        self._beat_gain = 1.0
        self._hue = 0.0
        self._prev_intensity = 0.0

    def on_enter(self) -> None:
        super().on_enter()
        self._drop_t = 0.0
        self._beat_t = 0.0
        self._prev_intensity = 0.0

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()
        x = np.arange(self.leds_per_strip, dtype=np.float32)

        # Age-guarded drop latch (stale drops ignored on activation).
        if (state.last_drop_t > self._drop_t
                and now - state.last_drop_t < 3.0):
            self._drop_t = state.last_drop_t
            self._burst_len = self.BURST_S
        elif (self._prev_intensity > 0.6 and state.build_intensity < 0.1
              and state.section != "build"
              and now - self._drop_t > self.BURST_S * 2):
            # Build collapsed without a detected drop — shortened burst
            # instead of a fizzle.
            self._drop_t = now
            self._burst_len = self.MINI_BURST_S
        self._prev_intensity = state.build_intensity

        if state.is_beat_scheduled or (state.grid_confidence < 0.2 and state.is_kick):
            self._beat_t = now
            self._beat_gain = 1.0 if state.beat_in_bar == 0 else 0.55
            self._hue = (self._hue + 0.25 / 4) % 1.0   # one rotation per bar

        since_drop = now - self._drop_t if self._drop_t > 0 else 1e9

        if since_drop < self._burst_len:
            self._render_burst(since_drop)
        elif state.section == "build":
            self._render_build(state, now, x)
        elif state.section == "breakdown":
            breathe = 0.06 + 0.05 * (0.5 + 0.5 * np.sin(now * 0.8 * 2 * np.pi))
            r, g, b = self.hsv_to_rgb(self._hue, 0.9, breathe)
            self._buf[:] = np.array([r, g, b], dtype=np.uint8)[None, None, :]
        else:
            # ── Steady: bar-synced pulse ─────────────────────────────────
            since_beat = now - self._beat_t if self._beat_t > 0 else 1e9
            env = float(np.exp(-3.0 * since_beat / self.BEAT_DECAY_S))
            bri = 0.08 + 0.92 * env * self._beat_gain
            r, g, b = self.hsv_to_rgb(self._hue, 0.85, bri)
            self._buf[:] = np.array([r, g, b], dtype=np.uint8)[None, None, :]

        self.wled.set_pixels(self._buf)

    # ── Drop: double slam → hard strobe → tinted decay ───────────────
    def _render_burst(self, t: float) -> None:
        k = 1.0 - t / self._burst_len                   # 1 → 0
        in_slam1 = t < self.SLAM_S
        in_slam2 = self.SLAM2_AT <= t < self.SLAM2_AT + self.SLAM2_S
        if in_slam1 or in_slam2:
            self._buf[:] = 255                          # full-white wall
        elif t < self.SLAM2_AT:
            self._buf[:] = 0                            # the gap between slams
        else:
            rate = self.HZ_LO + (self.HZ_HI - self.HZ_LO) * k
            on = (t * rate) % 1.0 < 0.45
            if on:
                v = 0.55 + 0.45 * k                     # holds bright, eases late
                sat = 0.65 * (1.0 - k)                  # white → hue-tinted tail
                r, g, b = self.hsv_to_rgb(self._hue, sat, v)
                self._buf[:] = np.array([r, g, b],
                                        dtype=np.uint8)[None, None, :]
            else:
                self._buf[:] = 0                        # hard black = punch

    # ── Build: drop_wave's center charge + pre-drop blink count-in ───
    def _render_build(self, state: AudioState, now: float,
                      x: np.ndarray) -> None:
        inten = float(np.clip(state.build_intensity, 0.0, 1.0))

        # Pre-drop white blinks cut in above 0.85 intensity, accelerating.
        if inten > 0.85:
            blink_rate = 2.0 + 8.0 * (inten - 0.85) / 0.15
            if (now * blink_rate) % 1.0 < 0.22:
                self._buf[:] = 255
                return

        # drop_wave's charge: a glowing core at the strip center that grows
        # and heats (cool blue -> hot amber) with build intensity.
        n = self.leds_per_strip
        half = n / 2.0
        dist = np.abs(x - half) / half
        radius = 0.08 + 0.85 * inten
        core = np.clip(1.0 - dist / max(radius, 1e-3), 0.0, 1.0) ** 1.5
        hue = 0.62 - 0.54 * inten
        r, g, b = self.hsv_to_rgb(hue % 1.0, 1.0 - 0.8 * inten,
                                  0.35 + 0.65 * inten)
        flicker = 1.0 + 0.15 * inten * np.sin(now * (8 + 18 * inten) * 2 * np.pi)
        strip = (np.array([r, g, b], dtype=np.float32)[None, :]
                 * core[:, None] * flicker)
        self._buf[:] = np.clip(strip, 0, 255).astype(np.uint8)[None, :, :]
