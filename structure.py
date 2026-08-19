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
                        starved level, CONFIRMED by an attack-normalized
                        low-band jump (AttackGate) → is_drop one-shot, back
                        to steady.
    build → steady      the rise fizzles out (ratio decays, intensity → 0).
    any → breakdown     loudness < STRUCT_BREAKDOWN_RATIO × its slow baseline
                        AND low onset rate, sustained ~1.5 s.
    breakdown → steady  loudness recovers.

The breakdown → drop branch was RETIRED on 2026-08-18 (plan §1.4): the
breakdown state holds 2.2% of the time and produced ZERO fires across the 36
held-out songs. Every live fire comes through build → drop; the branch was
untestable dead weight in the most load-bearing state machine in the show.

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


class AttackGate:
    """Causal attack-normalized confirm gate on the low band (plan §1.5).

        attack_db(t) = mean(low_db[t+0.05 .. t+0.55])
                     - mean(low_db[t-2.5 .. t-0.3])

    A candidate drop is ARMED at its instant and PUBLISHED 0.55 s later, once
    the post window exists — the gate costs that much fire latency and nothing
    else (one ~3 s ring buffer of a value the analyzer already computes).

    Why this gate and not a loudness threshold: 84% of the heuristic's false
    fires are real energy events at the wrong moment, so a LEVEL cannot separate
    them. The causal rolling percentile that can looked excellent in-sample
    (P 0.80 on the 12 cached songs) and collapsed held out (P 0.54, and it costs
    recall) because a trailing percentile sets a low bar over a quiet passage and
    an unreachable one over a loud passage — which of those you get depends on
    the arrangement, not on whether a drop happened. The attack measures a
    DIFFERENCE THE MUSIC MAKES. Held out it removes 9 of 25 false fires at zero
    true-positive cost: P 0.468 → 0.579, FP/min 0.19 → 0.12, recall unchanged.

    `min_db <= 0` disables the gate: `update()` then passes candidates through
    on the frame they arrive, which is the pre-2026-08-18 detector verbatim.
    """

    def __init__(self, frame_rate: float, min_db: float | None = None,
                 pre_s: tuple[float, float] | None = None,
                 post_s: float | None = None) -> None:
        self.frame_rate = float(frame_rate)
        self.min_db = float(getattr(cfg, "STRUCT_DROP_ATTACK_DB", 0.0) or 0.0) \
            if min_db is None else float(min_db)
        pre = pre_s if pre_s is not None else getattr(
            cfg, "STRUCT_DROP_ATTACK_PRE_S", (2.5, 0.3))
        self.pre_lo, self.pre_hi = float(pre[0]), float(pre[1])
        self.post_s = float(getattr(cfg, "STRUCT_DROP_ATTACK_POST_S", 0.5)) \
            if post_s is None else float(post_s)
        self.lead_s = 0.05             # skip the candidate frame itself
        # The ring must still hold the START of the trailing baseline when the
        # confirm lands, i.e. (pre_lo + lead + post) seconds. The +8 absorbs the
        # int() truncations on both ends at any frame rate.
        span = self.pre_lo + self.lead_s + self.post_s
        self._n = max(8, int(span * self.frame_rate) + 8)
        self._buf = np.zeros(self._n, dtype=np.float64)
        self._written = 0              # absolute frames pushed so far
        self._pending = -1             # absolute frame index of the candidate
        self._payload = None
        self.last_attack_db = 0.0

    @property
    def enabled(self) -> bool:
        return self.min_db > 0.0

    def reset(self) -> None:
        self._buf[:] = 0.0
        self._written = 0
        self._pending = -1
        self._payload = None
        self.last_attack_db = 0.0

    def _mean(self, a: int, b: int) -> float | None:
        """Mean of absolute frame indices [a, b), or None if the ring no longer
        holds them (or they haven't happened yet)."""
        a = max(a, 0)
        if b <= a or b > self._written or a < self._written - self._n:
            return None
        idx = np.arange(a, b) % self._n
        return float(self._buf[idx].mean())

    def update(self, low_db: float, candidate: bool,
               payload: object = None) -> tuple[bool, object]:
        """Push one frame of low-band dB; arm `candidate`; return
        (fires_now, payload_of_the_fire).

        With the gate disabled this is the identity function on `candidate`, so
        the caller's timing is untouched. Armed candidates are one-at-a-time: a
        second candidate inside the 0.55 s confirm window is dropped, which the
        8 s / 16 s drop refractories make unreachable in practice.
        """
        here = self._written
        self._buf[here % self._n] = float(low_db)
        self._written += 1
        if not self.enabled:
            return bool(candidate), payload
        if candidate and self._pending < 0:
            self._pending = here
            self._payload = payload
        if self._pending < 0:
            return False, None
        fr = self.frame_rate
        confirm = self._pending + int((self.lead_s + self.post_s) * fr)
        if here < confirm:
            return False, None
        pre = self._mean(self._pending - int(self.pre_lo * fr),
                         self._pending - int(self.pre_hi * fr))
        post = self._mean(self._pending + int(self.lead_s * fr), confirm + 1)
        out, self._payload = self._payload, None
        self._pending = -1
        if pre is None or post is None:
            # Not enough history yet (song start). Fail CLOSED: a drop inside
            # the first ~3 s of audio is not a drop, it is a warm-up artifact.
            self.last_attack_db = 0.0
            return False, None
        self.last_attack_db = post - pre
        return self.last_attack_db >= self.min_db, out


class StructureTracker:
    def __init__(self, frame_rate: float,
                 attack_db: float | None = None) -> None:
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
        # Attack-normalized confirm on the build → drop slam (plan Phase 2).
        # `attack_db` overrides the config knob — eval_drops.py replays the
        # tracker with the gate forced off to score the raw baseline.
        self._attack = AttackGate(frame_rate, min_db=attack_db)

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

        candidate = False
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
                # The SECTION change and the cooldown happen at the candidate
                # instant whether or not the attack gate later confirms it: the
                # gate decides what the SHOW is told, never what the tracker
                # believes, so section/build_intensity stay bit-identical to
                # the ungated detector and only `is_drop` is filtered.
                candidate = True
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
            # Energy returns → back to steady. This branch USED to fire a drop
            # on a hard bass slam out of a breakdown; retired 2026-08-18 (see
            # the module docstring) — zero fires in 130 min of held-out audio.
            if loud_ratio > 0.9 or low_ratio > 1.1:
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

        # Attack confirm. `low` above is log1p-compressed for the EMA trends;
        # the gate wants the same dB the analyzer's low band lives in, so it
        # gets its own conversion of the raw sum.
        fired, _ = self._attack.update(
            10.0 * np.log10(max(float(raw_low), 0.0) + 1e-9), candidate)
        return bool(fired)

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
        self._attack.reset()
        self._drop_cooldown = 0.0
        self._beat_count = 0
        self._kick_votes[:] = 0.0
        self._downbeat_slot = 0
        self.beat_in_bar = 0
