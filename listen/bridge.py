"""Puts the new engine's answers into the AudioState and song view the show already reads."""
from __future__ import annotations

import math

import numpy as np

BAND_RECOVER_S = 12.0        # how slowly a band's own range shrinks back
BAND_FLOOR = 0.08            # ... but never below this share of the loudest band
SURE = 0.6                   # Grid.confidence that means "on the beat"
TRUST = 0.4                  # what the show calls a trusted beat (GRID_TRUST)


def trust(confidence):
    """Grid confidence on the show's scale, where TRUST and up means go."""
    c = confidence
    return c * TRUST / SURE if c < SURE else TRUST + (c - SURE) * (1 - TRUST) / (1 - SURE)


class Bridge:
    def __init__(self, listener, hop_s: float):
        self.ears, self.hop_s = listener, hop_s
        self._beat = None            # last beat number passed on
        self._ref = np.zeros(16)
        self._drop_t = 0.0
        self._hit = {k: (0.0, 0.0) for k in ("kick", "snare", "hat")}

    def _bands(self, raw, silent):
        """16 bands, each against its own recent peak, so bass can't hide the rest."""
        keep = math.exp(-self.hop_s / BAND_RECOVER_S)
        self._ref = np.maximum(raw, self._ref * keep)
        ref = np.maximum(self._ref, BAND_FLOOR * self._ref.max())
        if silent or ref.max() <= 0:
            return np.zeros(16, np.uint8)
        return (255 * np.clip(raw / ref, 0, 1)).astype(np.uint8)

    def fill(self, state, x, now, raw_bands, manual_drop):
        """Overwrites `state` (the old engine's reading of the same block) in place."""
        hits = self.ears.push(x, now)
        lv, sec, g = self.ears.levels, self.ears.section(), self.ears.grid()

        kinds = set()
        for h in hits:
            kinds.add(h.kind)
            self._hit[h.kind] = (h.t, h.strength)
        state.is_kick, state.is_snare, state.is_hat = ("kick" in kinds, "snare" in kinds, "hat" in kinds)
        state.is_energy_beat = state.sample_peak = bool(kinds)
        for k, (t, s) in self._hit.items():
            setattr(state, f"last_{k}_t", t)
            setattr(state, f"{k}_strength", s)

        state.fft_bands = self._bands(raw_bands, lv.silent)
        state.sample_raw = state.sample_smth = 255.0 * lv.loudness
        state.energy_low, state.energy_mid, state.energy_high = 255 * lv.bass, 255 * lv.mid, 255 * lv.high

        if self.ears.beats_alive:            # otherwise the old beat clock stands in
            self._fill_beat(state, g, now, bool(kinds & {"kick", "snare"}))

        state.section = sec.kind if sec.kind in ("build", "breakdown") else "steady"
        state.build_intensity = sec.build if sec.kind == "build" else 0.0
        if not manual_drop:
            # the same drop's time moves by microseconds as the clock is corrected
            state.is_drop = sec.drop_t > self._drop_t + 1.0 and now - sec.drop_t < 1.0
            state.last_drop_t = sec.drop_t if state.is_drop else self._drop_t
            state.last_drop_conf = 0.0          # "the full drop": every drop reported here is worth it,
            state.drop_prob = sec.drop_confidence   # and this number does not tell good from false ones
        self._drop_t = state.last_drop_t
        return state

    def _fill_beat(self, state, g, now, onset):
        if g.period <= 0:
            state.is_beat = onset or state.is_tap_beat
            state.is_predicted_beat = False
            state.grid_confidence = state.beat_phase = state.bpm = state.bar_phase = 0.0
            state.next_beat_eta_s, state.beat_in_bar = -1.0, 0
            return
        ago = (now - g.t) / g.period
        n = math.floor(ago)
        index, phase = g.index + n, ago - n
        crossed = self._beat is not None and index > self._beat
        self._beat = index if self._beat is None or index > self._beat or index < self._beat - 1 else self._beat
        state.beat_phase = phase
        state.bpm = state.aubio_bpm = g.bpm
        state.bpm_source = "tap" if g.source == "tap" else "clock"
        state.confidence = state.grid_confidence = trust(g.confidence)
        state.next_beat_eta_s = (1 - phase) * g.period
        state.beat_in_bar = (g.beat_in_bar + n) % g.beats_per_bar
        state.bar_phase = (state.beat_in_bar + phase) / g.beats_per_bar
        state.bar_confidence = g.bar_confidence
        sure = g.confidence >= SURE
        state.is_predicted_beat = sure and crossed and not state.is_kick
        state.is_beat = crossed if sure else (onset or state.is_tap_beat)
