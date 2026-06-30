"""
strobe_drop — the drop IS the show.

Steady sections stay deliberately understated (dim beat pulse) so the payoff
is enormous when it comes:

  build      → shimmer accelerates with build_intensity; in the last stretch
               (intensity > 0.8) the whole rig tightens into a pre-drop pulse.
  DROP       → ~2 s full-white strobe burst (~12 Hz), decaying in rate and
               brightness into the steady pulse.
  breakdown  → near-black slow breathing.

Drop detection uses the last_drop_t timestamp latch (a one-frame is_drop flag
can fall between two 20 fps effect frames). A build that collapses without a
detected drop (build_intensity high → ~0 with no drop event) still fires a
softer mini-burst so a missed slam never reads as the lights "giving up".
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class StrobeDrop(Effect):
    name = "strobe_drop"

    SLAM_S = 0.25            # solid full-white slam at the very front
    HZ_HI = 10.0             # opening strobe rate (20 fps clean ceiling)
    HZ_LO = 4.0              # rate it decays to by the end of the burst
    MINI_BURST_S = 2.0       # fallback burst for collapsed builds
    BUILD_DIM = 0.45         # build shimmer brightness scale — keep the build
                             # restrained so the drop slam owns the dynamic range

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        # Burst length is a config knob (STROBE_DROP_BURST_S) — the whole
        # rate/brightness profile is normalized, so it stretches with it.
        self.BURST_S = float(getattr(cfg, "STROBE_DROP_BURST_S", 6.0))
        self._buf = np.zeros((self.num_strips, self.leds_per_strip, 3), dtype=np.uint8)
        self._drop_t = 0.0
        self._burst_len = self.BURST_S
        self._beat_t = 0.0
        self._hue = 0.55
        self._prev_intensity = 0.0

    def on_enter(self) -> None:
        super().on_enter()
        self._drop_t = 0.0
        self._beat_t = 0.0
        self._prev_intensity = 0.0

    def update(self, state: AudioState) -> None:
        now = time.perf_counter()

        # Age guard: only react to RECENT drops — a freshly-activated effect
        # (auto_pilot switching children) must not replay a stale drop latch.
        if (state.last_drop_t > self._drop_t
                and now - state.last_drop_t < 3.0):
            self._drop_t = state.last_drop_t
            self._burst_len = self.BURST_S
        elif (self._prev_intensity > 0.6 and state.build_intensity < 0.1
              and state.section != "build"
              and now - self._drop_t > self.BURST_S * 2):
            # Build collapsed high→0 without a detected drop — fire a softer
            # burst anyway rather than visibly fizzling.
            self._drop_t = now
            self._burst_len = self.MINI_BURST_S
        self._prev_intensity = state.build_intensity

        if state.is_beat_scheduled or (state.grid_confidence < 0.2 and state.is_kick):
            self._beat_t = now
            self._hue = (self._hue + 1 / 16) % 1.0   # slow rotation, 4 bars/rev

        since_drop = now - self._drop_t if self._drop_t > 0 else 1e9

        if since_drop < self._burst_len:
            # ── Drop burst: slam frame, then hard-contrast strobe ────────
            k = 1.0 - since_drop / self._burst_len          # 1 → 0
            if since_drop < self.SLAM_S:
                # Solid full-white slam — the punch that sells the drop.
                self._buf[:] = 255
            else:
                rate = self.HZ_LO + (self.HZ_HI - self.HZ_LO) * k
                on = (since_drop * rate) % 1.0 < 0.45
                if on:
                    # Brightness holds high deep into the burst, only easing
                    # near the end; white early, tinting toward the effect
                    # hue as it decays. Off frames are pure black — the
                    # full-contrast gap is what reads as punch.
                    v = 0.55 + 0.45 * k
                    sat = 0.65 * (1.0 - k)
                    r, g, b = self.hsv_to_rgb(self._hue, sat, v)
                    self._buf[:] = np.array([r, g, b],
                                            dtype=np.uint8)[None, None, :]
                else:
                    self._buf[:] = 0

        elif state.section == "build":
            # ── Accelerating shimmer; tightens to a hard pulse near the top ─
            inten = float(np.clip(state.build_intensity, 0.0, 1.0))
            x = np.arange(self.leds_per_strip, dtype=np.float32)
            if inten > 0.8:
                # Pre-drop: whole rig pulses together, faster as it peaks.
                pulse = 0.5 + 0.5 * np.sin(now * (6 + 14 * (inten - 0.8) / 0.2)
                                           * 2 * np.pi)
                level = np.full_like(x, pulse)
            else:
                speed = 3.0 + 9.0 * inten
                level = 0.5 + 0.5 * np.sin(now * speed * 2 * np.pi + x * 0.25)
                level *= 0.25 + 0.75 * inten
            r, g, b = self.hsv_to_rgb(0.08 * (1 - inten), 1.0 - 0.6 * inten, 1.0)
            strip = (np.array([r, g, b], np.float32)[None, :]
                     * level[:, None] * (0.3 + 0.7 * inten) * self.BUILD_DIM)
            self._buf[:] = np.clip(strip, 0, 255).astype(np.uint8)[None, :, :]

        elif state.section == "breakdown":
            breathe = 0.04 + 0.04 * (0.5 + 0.5 * np.sin(now * 0.6 * 2 * np.pi))
            r, g, b = self.hsv_to_rgb(self._hue, 0.9, breathe)
            self._buf[:] = np.array([r, g, b], dtype=np.uint8)[None, None, :]

        else:
            # ── Steady: understated beat pulse (saves headroom for the drop) ─
            since_beat = now - self._beat_t if self._beat_t > 0 else 1e9
            env = float(np.exp(-4.0 * since_beat / 0.25))
            r, g, b = self.hsv_to_rgb(self._hue, 0.85, 0.05 + 0.45 * env)
            self._buf[:] = np.array([r, g, b], dtype=np.uint8)[None, None, :]

        self.wled.set_pixels(self._buf)
