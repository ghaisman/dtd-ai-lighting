"""
note_fall — a tempo-synced piano-roll waterfall of the melody.

The top strip is "now": a bright blob sits at the position of the melody's
actual pitch (left = low notes, right = high, log-scaled over ~180–4500 Hz)
and its color is the MUSICAL NOTE CLASS — every C is the same hue in any
octave, a semitone step visibly shifts the color. Every half-beat the whole
image scrolls down one strip, so the rig displays a rolling ~1-bar history:

    arpeggios   → staircases marching across the rig
    held notes  → straight vertical streaks
    runs/slides → diagonals
    silence     → the waterfall drains to black

Pitch is confidence-gated (weak/noisy frames draw nothing, so pads and noise
don't smear) and note changes snap rather than glide — the motion IS the
melody. Kicks flash the "now" row; hats spark white pixels into it.
"""
from __future__ import annotations

import time

import numpy as np

from .base import Effect, AudioState


class NoteFall(Effect):
    name = "note_fall"

    F_LO = 180.0
    F_HI = 4500.0
    SCROLLS_PER_BEAT = 2          # scroll every half-beat (8 strips = 1 bar)
    FALLBACK_SCROLL_S = 0.30      # no beat lock → time-based scroll
    HISTORY_DIM = 0.80            # rows dim by this each scroll step
    NOW_TRAIL = 0.62              # within-row persistence between frames

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        self._rows = np.zeros((self.num_strips, self.leds_per_strip, 3),
                              dtype=np.float32)
        self._x = np.arange(self.leds_per_strip, dtype=np.float32)
        self._mag_peak = 1e-3         # rolling melody-magnitude normalizer
        self._freq_hist = [0.0, 0.0, 0.0]
        self._last_scroll_idx = -1
        self._last_scroll_t = 0.0
        self._kick_t = 0.0
        self._rng = np.random.default_rng(11)
        self._log_lo = np.log2(self.F_LO)
        self._log_span = np.log2(self.F_HI) - self._log_lo

    def on_enter(self) -> None:
        super().on_enter()
        self._rows[:] = 0.0
        self._last_scroll_idx = -1

    # ── Musical mappings ──────────────────────────────────────────────
    def _pitch_pos(self, f: float) -> float:
        """Frequency → 0..1 position along the strip (log scale)."""
        return float(np.clip((np.log2(max(f, 1.0)) - self._log_lo)
                             / self._log_span, 0.0, 1.0))

    @staticmethod
    def _note_hue(f: float) -> float:
        """Frequency → hue by pitch class: same note = same color, any octave."""
        return float(np.log2(max(f, 1.0)) % 1.0)

    # ── Frame update ──────────────────────────────────────────────────
    def update(self, state: AudioState) -> None:
        now = time.perf_counter()

        # ── Scroll on the half-beat grid (time-based without a lock) ──
        scrolled = False
        if state.bpm > 0 and state.grid_confidence >= 0.2:
            idx = int(state.beat_phase * self.SCROLLS_PER_BEAT)
            if idx != self._last_scroll_idx:
                self._last_scroll_idx = idx
                scrolled = True
        elif now - self._last_scroll_t > self.FALLBACK_SCROLL_S:
            scrolled = True
        if scrolled:
            self._last_scroll_t = now
            self._rows[1:] = self._rows[:-1] * self.HISTORY_DIM
            self._rows[0] *= self.NOW_TRAIL

        # ── Melody confidence gate ─────────────────────────────────────
        mag = float(state.melody_mag)
        self._mag_peak = max(self._mag_peak * 0.999, mag, 1e-3)
        level = mag / self._mag_peak                  # 0..1 vs recent loudest
        self._freq_hist = self._freq_hist[1:] + [float(state.melody_freq)]
        freq = float(np.median(self._freq_hist))     # de-jitter the pitch

        # ── Draw "now" into row 0 ──────────────────────────────────────
        self._rows[0] *= self.NOW_TRAIL ** 0.25      # gentle per-frame fade
        if level > 0.12 and freq > 0:
            pos = self._pitch_pos(freq) * (self.leds_per_strip - 1)
            sigma = self.leds_per_strip * 0.022
            blob = np.exp(-((self._x - pos) ** 2) / (2 * sigma ** 2))
            r, g, b = self.hsv_to_rgb(self._note_hue(freq), 0.95,
                                      0.25 + 0.75 * level)
            self._rows[0] += (np.array([r, g, b], dtype=np.float32)[None, :]
                              * blob[:, None] * 255.0 / max(r + g + b, 1) * 1.6)

        # ── Drums on the "now" row ─────────────────────────────────────
        # Scheduled grid beat (pulse latch when the grid is untrusted, taps
        # always) instead of the one-frame state.is_kick — R1 measured this
        # poll dropping 43-48% of the beats at 50 fps.
        if self.accent_due(now, state=state):
            self._kick_t = now
        kick_glow = float(np.exp(-(now - self._kick_t) / 0.12))
        if state.is_hat:
            idx = self._rng.integers(0, self.leds_per_strip, size=4)
            self._rows[0, idx] = 255.0

        out = self._rows.copy()
        if kick_glow > 0.05:
            out[0] += 40.0 * kick_glow                # warm flash on "now"
        self.wled.set_pixels(np.clip(out, 0, 255).astype(np.uint8))
