"""
structure.py — musical section tracking (steady / build / drop / breakdown)
plus bar position.

Heuristic state machine over slow trends of the RAW (pre-AGC) band energies —
AGC deliberately flattens loudness over time, which would erase exactly the
trends this tracker needs. Tuned for 4/4 EDM/pop; on material it doesn't
understand it simply stays in "steady", which is the safe default.

Signals per frame (~86 Hz):
    low        raw low-band energy (kick/bass region, log-compressed)
    high       raw high-band energy (hats/air region, log-compressed)
    loudness   RMS
    onset_rate onsets in the last ~2 s (kick+snare+hat fires)

State logic:
    steady → build      high-band fast/slow ratio rising AND lows not rising,
                        sustained ≥ STRUCT_BUILD_MIN_S. build_intensity ramps
                        with both duration and the high-band ratio.
    build → drop        low band jumps ≥ STRUCT_DROP_LOW_RATIO × its recent
                        starved level → is_drop one-shot, back to steady.
    build → steady      the rise fizzles out (ratio decays, intensity → 0).
    any → breakdown     loudness < STRUCT_BREAKDOWN_RATIO × its slow baseline
                        AND low onset rate, sustained ~1.5 s.
    breakdown → steady  loudness recovers. (A bass slam straight out of a
                        breakdown also fires is_drop — classic EDM arrangement.)

Bar position: counts BeatClock beats; the downbeat slot is the beat index
(mod 4) where kicks most often land, majority-voted with exponential decay so
it adapts within a few bars.
"""
from __future__ import annotations

import numpy as np

import config as cfg


class _Ema:
    """Exponential moving average with a horizon expressed in seconds."""

    def __init__(self, horizon_s: float, frame_rate: float) -> None:
        self.alpha = 1.0 - np.exp(-1.0 / (horizon_s * frame_rate))
        self.value = 0.0
        self._primed = False

    def update(self, x: float) -> float:
        if not self._primed:
            self.value = x
            self._primed = True
        else:
            self.value += self.alpha * (x - self.value)
        return self.value


class StructureTracker:
    def __init__(self, frame_rate: float) -> None:
        self.frame_rate = float(frame_rate)
        fast, slow = cfg.STRUCT_FAST_S, cfg.STRUCT_SLOW_S
        self._low_f = _Ema(fast, frame_rate)
        self._low_s = _Ema(slow, frame_rate)
        self._high_f = _Ema(fast, frame_rate)
        self._high_s = _Ema(slow, frame_rate)
        self._loud_f = _Ema(fast, frame_rate)
        self._loud_s = _Ema(slow, frame_rate)
        self._onset_rate = _Ema(2.0, frame_rate)

        self.section = "steady"
        self.build_intensity = 0.0
        self._build_frames = 0
        self._breakdown_frames = 0
        # Low-band level while the build was starving the lows — the baseline
        # the drop slam is measured against.
        self._build_low_floor = 0.0
        self._drop_cooldown = 0.0      # seconds left before another drop can fire

        # Bar tracking.
        self._beat_count = 0
        self._kick_votes = np.zeros(4, dtype=np.float64)
        self._downbeat_slot = 0
        self.beat_in_bar = 0

    # ── Per-frame update ──────────────────────────────────────────────
    def update(self, raw_low: float, raw_high: float, loudness: float,
               any_onset: bool, is_kick: bool, now_dt: float) -> bool:
        """
        Feed one analysis frame. Values are raw (pre-AGC) band sums; log1p
        applied here so trends are loudness-ratio shaped, not absolute.
        Returns True if a drop fired this frame (is_drop one-shot).
        """
        low = float(np.log1p(raw_low))
        high = float(np.log1p(raw_high))
        lf = self._low_f.update(low)
        ls = self._low_s.update(low)
        hf = self._high_f.update(high)
        hs = self._high_s.update(high)
        loud_f = self._loud_f.update(loudness)
        loud_s = self._loud_s.update(loudness)
        rate = self._onset_rate.update(1.0 if any_onset else 0.0)
        self._drop_cooldown = max(0.0, self._drop_cooldown - now_dt)

        eps = 1e-6
        high_ratio = hf / (hs + eps)      # >1 = highs swelling above baseline
        low_ratio = lf / (ls + eps)       # >1 = lows above their baseline
        loud_ratio = loud_f / (loud_s + eps)

        is_drop = False
        min_build = int(cfg.STRUCT_BUILD_MIN_S * self.frame_rate)

        if self.section == "build":
            # Drop — ORIGINAL simple heuristic (kick-gating / drought /
            # lows-return experiments reverted 2026-06-11: still over- and
            # under-fired on real material; the trained drop head is the
            # path forward — heuristic kept as the placeholder):
            #   1. the lows slam back well above the starved build floor, or
            #   2. an intense build with the lows jumping over the slow
            #      baseline (builds that never fully starved the bass).
            slam = (lf > max(self._build_low_floor * cfg.STRUCT_DROP_LOW_RATIO,
                             ls * 1.05)
                    or (self.build_intensity > 0.4 and lf > ls * 1.2))
            if slam and self.build_intensity > 0.25 and self._drop_cooldown <= 0:
                is_drop = True
                self._enter_steady()
                self._drop_cooldown = 8.0
            elif high_ratio < 1.02 and low_ratio > 0.95:
                # The rise fizzled — no drop, ease back down.
                self.build_intensity *= 0.99
                if self.build_intensity < 0.05:
                    self._enter_steady()
            else:
                self._build_frames += 1
                self._build_low_floor = min(self._build_low_floor, lf)
                # Intensity grows with sustained duration and the high swell.
                dur_term = min(1.0, self._build_frames / (8.0 * self.frame_rate))
                swell_term = min(1.0, (high_ratio - 1.0) / 0.25)
                target = float(np.clip(0.3 + 0.7 * 0.5 * (dur_term + swell_term),
                                       0.0, 1.0))
                self.build_intensity += 0.02 * (target - self.build_intensity) \
                    + 0.0008  # slow guaranteed ramp while a build persists
                self.build_intensity = min(1.0, self.build_intensity)

        elif self.section == "breakdown":
            if loud_ratio > 0.9 or low_ratio > 1.1:
                # Energy returns. A hard bass slam out of a breakdown is a drop.
                if low_ratio > 1.4 and self._drop_cooldown <= 0:
                    is_drop = True
                    self._drop_cooldown = 8.0
                self._enter_steady()
            self._breakdown_frames += 1

        else:  # steady
            rising = (high_ratio > cfg.STRUCT_BUILD_HIGH_RATIO
                      and low_ratio < 1.05)
            if rising:
                self._build_frames += 1
                if self._build_frames >= min_build:
                    self.section = "build"
                    self.build_intensity = 0.3
                    self._build_low_floor = lf
            else:
                self._build_frames = max(0, self._build_frames - 2)

        # Breakdown entry is checked from any non-breakdown state.
        if self.section != "breakdown":
            quiet = (loud_ratio < cfg.STRUCT_BREAKDOWN_RATIO and rate < 0.02)
            if quiet:
                self._breakdown_frames += 1
                if self._breakdown_frames >= int(1.5 * self.frame_rate):
                    self.section = "breakdown"
                    self.build_intensity = 0.0
                    self._build_frames = 0
            else:
                self._breakdown_frames = 0

        return is_drop

    def _enter_steady(self) -> None:
        self.section = "steady"
        self.build_intensity = 0.0
        self._build_frames = 0
        self._breakdown_frames = 0

    # ── Bar tracking (driven by BeatClock beats) ──────────────────────
    def on_beat(self, had_kick: bool) -> None:
        """Call once per grid beat (real or filled). Kicks vote for downbeat."""
        slot = self._beat_count % 4
        self._kick_votes *= 0.96
        if had_kick:
            self._kick_votes[slot] += 1.0
        self._downbeat_slot = int(np.argmax(self._kick_votes))
        self.beat_in_bar = (self._beat_count - self._downbeat_slot) % 4
        self._beat_count += 1

    def bar_phase(self, beat_phase: float) -> float:
        return float((self.beat_in_bar + np.clip(beat_phase, 0.0, 1.0)) / 4.0)

    def reset(self) -> None:
        self._enter_steady()
        self._drop_cooldown = 0.0
        self._beat_count = 0
        self._kick_votes[:] = 0.0
        self._downbeat_slot = 0
        self.beat_in_bar = 0
