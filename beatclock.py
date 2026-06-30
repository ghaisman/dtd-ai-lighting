"""
beatclock.py — tempo induction + phase-locked beat grid.

The reliability core of the analyzer. Onset detectors *react* to transients;
this clock *predicts* the pulse, which is what lets effects stay locked through
breakdowns and fire ON the beat (even slightly ahead, to cancel transport
latency) instead of trailing it.

Three cooperating parts:

  1. Tempo induction (every BEATCLOCK_REINDUCE_S): autocorrelate an ~8 s ring
     buffer of the kick-weighted onset envelope, score candidate periods with a
     harmonic comb (period + its 2× and 3× multiples), apply a continuity prior
     toward the current tempo plus a broad EDM-centric tempo prior, and pick
     the best lag with parabolic interpolation for sub-frame precision.

  2. Phase-locked loop: the grid is `anchor + k × period`. Every confident
     onset near a predicted beat nudges the anchor toward it (gain
     BEATCLOCK_PLL_GAIN); a run of off-grid onsets at low confidence re-anchors
     outright. So the grid continuously self-corrects to the music without
     accumulating drift.

  3. Confidence: comb-peak prominence × recent onset agreement (what fraction
     of the last predicted beats had a real onset nearby). Decays in silence so
     the grid goes quiet instead of free-running over a stopped track.

Pure numpy, no torch. One instance lives inside AudioAnalyzer; the offline
eval_clock.py harness drives the same code over recorded WAVs.
"""
from __future__ import annotations

from collections import deque

import numpy as np

import config as cfg


class BeatClock:
    def __init__(self, frame_rate: float,
                 window_s: float = cfg.BEATCLOCK_WINDOW_S,
                 reinduce_s: float = cfg.BEATCLOCK_REINDUCE_S,
                 bpm_min: float = cfg.BEATCLOCK_BPM_MIN,
                 bpm_max: float = cfg.BEATCLOCK_BPM_MAX,
                 pll_gain: float = cfg.BEATCLOCK_PLL_GAIN,
                 continuity: float = cfg.BEATCLOCK_CONTINUITY,
                 grace_s: float = cfg.BEATCLOCK_GRACE_S,
                 min_confidence: float = cfg.BEATCLOCK_MIN_CONFIDENCE) -> None:
        self.frame_rate = float(frame_rate)
        self.n_frames = max(64, int(round(window_s * frame_rate)))
        self.reinduce_frames = max(8, int(round(reinduce_s * frame_rate)))
        # Lag bounds in frames (lag = beat period). Fast BPM = short lag.
        self.lag_min = max(2, int(np.floor(frame_rate * 60.0 / bpm_max)))
        self.lag_max = min(self.n_frames // 2,
                           int(np.ceil(frame_rate * 60.0 / bpm_min)))
        self.pll_gain = float(pll_gain)
        self.continuity = float(continuity)
        self.grace_s = float(grace_s)
        self.min_confidence = float(min_confidence)

        self._env = np.zeros(self.n_frames, dtype=np.float32)
        self._frames_seen = 0

        # PLL state. period <= 0 means "no lock yet".
        self.period = 0.0
        self.anchor = 0.0
        self._comb_conf = 0.0          # tempo-evidence component of confidence
        self._last_grid_idx = -1       # last grid beat index emitted/passed
        self._last_real_beat = -1e9
        self._phase_err_run = 0        # consecutive large fold-phase errors

        # Onset agreement: per predicted beat, did a real onset land nearby?
        self._agreement: deque = deque(maxlen=16)

        # Tempo-snap debounce: a different tempo must win this many CONSECUTIVE
        # inductions before we abandon the current one. Kills one-off comb
        # harmonics (4/3, 3/2 locks) while real tempo changes still land ~1.5 s.
        self._pending_period = 0.0
        self._pending_count = 0

        # Broad log-domain tempo preference centered ~128 BPM (EDM/pop). Wide
        # enough (sigma 0.45 in log space ≈ 80–200 at 1σ) that strong evidence
        # for any tempo wins; it only breaks octave ties.
        lags = np.arange(self.lag_min, self.lag_max + 1)
        bpms = 60.0 * frame_rate / lags
        self._tempo_prior = np.exp(
            -0.5 * ((np.log(bpms / 128.0)) / 0.45) ** 2
        ).astype(np.float32)
        self._lags = lags

    # ── Per-frame input ───────────────────────────────────────────────
    def feed_frame(self, env_value: float, now: float) -> None:
        """Push one onset-envelope sample (kick-weighted flux); ~86 Hz."""
        self._env = np.roll(self._env, -1)
        self._env[-1] = max(0.0, float(env_value))
        self._frames_seen += 1
        if self._frames_seen % self.reinduce_frames == 0:
            self._induce_tempo(now)

    def on_onset(self, now: float, weight: float = 1.0) -> None:
        """A real kick (weight 1.0) or snare (≈0.5) fired — pull the grid."""
        self._last_real_beat = now
        if self.period <= 0:
            # First lock: anchor the grid to the first strong onset.
            if weight >= 0.9:
                self.anchor = now
            return
        # Signed error to the NEAREST grid line, in [-period/2, period/2).
        # Micro-timing only: small, error-proportional nudges keep the grid
        # tight between inductions. Macro phase correction is the fold-based
        # estimate in _induce_tempo — deterministic, can't wedge anti-phase.
        err = (now - self.anchor) % self.period
        if err > self.period / 2:
            err -= self.period
        self._agreement.append(1.0 if abs(err) < 0.25 * self.period else 0.0)
        if abs(err) < 0.35 * self.period:
            falloff = 1.0 - abs(err) / (0.35 * self.period)
            self.anchor += self.pll_gain * weight * falloff * err

    def force_tempo(self, bpm: float, anchor: float) -> None:
        """Tap-tempo override: user intent wins outright."""
        if bpm <= 0:
            return
        self.period = 60.0 / bpm
        self.anchor = anchor
        self._comb_conf = 1.0
        self._agreement.clear()
        self._phase_err_run = 0
        self._resync_grid(anchor)

    def _resync_grid(self, now: float) -> None:
        """After any anchor/period snap, mark the current grid slot consumed so
        grid-fill neither goes silent (stale high index) nor fires a flurry."""
        if self.period > 0:
            self._last_grid_idx = int(np.floor((now - self.anchor) / self.period))
        else:
            self._last_grid_idx = -1

    # ── Tempo induction ───────────────────────────────────────────────
    def _induce_tempo(self, now: float) -> None:
        e = self._env - np.median(self._env)
        if float(np.max(e)) <= 1e-6:        # silence — decay and bail
            self._comb_conf *= 0.8
            return
        ac = np.correlate(e, e, mode="full")[self.n_frames - 1:]
        if ac[0] <= 0:
            return
        ac = ac / ac[0]

        # Harmonic comb: a true beat period also shows correlation at its
        # 2× and 3× multiples (bars) AND at its half (offbeat hats/snares).
        # A non-integer-harmonic lock (4/3, 3/2) gets none of these boosts,
        # which is what keeps the comb off those classic failure tempos.
        lags = self._lags
        score = ac[lags].astype(np.float64)
        l2 = lags * 2
        m2 = l2 < self.n_frames
        score[m2] += 0.5 * ac[l2[m2]]
        l3 = lags * 3
        m3 = l3 < self.n_frames
        score[m3] += 0.33 * ac[l3[m3]]
        lh = lags // 2
        mh = lh >= 1
        score[mh] += 0.25 * ac[lh[mh]]
        score *= self._tempo_prior

        # Continuity prior: prefer staying near the current tempo. Applied as
        # a bounded multiplicative bonus so real tempo changes can still win.
        if self.period > 0:
            cur_lag = self.period * self.frame_rate
            rel = np.abs(lags - cur_lag) / cur_lag
            score *= 1.0 + self.continuity * np.exp(-0.5 * (rel / 0.06) ** 2)

        best = int(np.argmax(score))
        # Parabolic interpolation around the peak for sub-frame lag precision.
        lag = float(lags[best])
        if 0 < best < len(lags) - 1:
            y0, y1, y2 = score[best - 1], score[best], score[best + 1]
            denom = (y0 - 2 * y1 + y2)
            if abs(denom) > 1e-12:
                lag += 0.5 * (y0 - y2) / denom

        new_period = lag / self.frame_rate
        # Peak prominence → tempo-evidence confidence.
        med = float(np.median(score))
        ratio = float(score[best]) / (med + 1e-9)
        self._comb_conf = float(np.clip((ratio - 1.0) / 1.5, 0.0, 1.0))

        if self.period <= 0:
            self.period = new_period
            self.anchor = self._last_real_beat if self._last_real_beat > 0 else now
            self._estimate_phase(now)
            self._resync_grid(now)
            return
        rel_change = abs(new_period - self.period) / self.period
        if rel_change < 0.04:
            # Same tempo — refine smoothly, then re-check phase against the
            # folded envelope.
            self.period += 0.3 * (new_period - self.period)
            self._pending_period = 0.0
            self._pending_count = 0
            self._estimate_phase(now)
            return
        # Different tempo candidate. Count consecutive agreeing inductions.
        if (self._pending_period > 0
                and abs(new_period - self._pending_period) / self._pending_period < 0.04):
            self._pending_count += 1
        else:
            self._pending_period = new_period
            self._pending_count = 1
        # Snap only on persistent evidence + a grid the music isn't confirming.
        if (self._pending_count >= 3 and self._comb_conf > 0.5
                and self.onset_agreement < 0.4):
            self.period = self._pending_period
            self._pending_period = 0.0
            self._pending_count = 0
            self._agreement.clear()
            self._estimate_phase(now)
            self._resync_grid(now)
        # Otherwise hold the current tempo (continuity beats noisy evidence).

    def _estimate_phase(self, now: float) -> None:
        """
        Fold the recent envelope modulo the current period and find the offset
        where onset energy concentrates — that's where the beats are. Recency-
        weighted so a tempo-stable song with evolving pattern tracks correctly.

        The estimate is blended (one large persistent disagreement is required
        before snapping) so envelope noise can't jitter a good grid, but an
        anti-phase lock — the failure mode PLL nudging alone can't escape —
        always gets corrected within two inductions.
        """
        if self.period <= 0:
            return
        L = int(round(self.period * self.frame_rate))
        if L < 2 or L > self.n_frames // 2:
            return
        # Use the most recent ~4 periods, recency-weighted.
        n_use = min(self.n_frames, 4 * L)
        tail = self._env[-n_use:]
        w = np.linspace(0.4, 1.0, n_use)
        folded = np.zeros(L, dtype=np.float64)
        # offsets measured backwards from `now`: index j in tail is
        # (n_use - 1 - j) frames before now.
        back = (n_use - 1 - np.arange(n_use)) % L
        np.add.at(folded, back, tail * w)
        best_back = int(np.argmax(folded))    # frames before now of last beat
        est_last_beat = now - best_back / self.frame_rate

        # Disagreement between the folded estimate and the current grid.
        err = (est_last_beat - self.anchor) % self.period
        if err > self.period / 2:
            err -= self.period
        if abs(err) < 0.15 * self.period:
            self.anchor += 0.5 * err          # gentle correction
            self._phase_err_run = 0
        else:
            self._phase_err_run += 1
            if self._phase_err_run >= 2:      # persistent → snap (anti-phase fix)
                self.anchor = est_last_beat
                self._phase_err_run = 0
                self._resync_grid(now)

    # ── Outputs ───────────────────────────────────────────────────────
    @property
    def bpm(self) -> float:
        return 60.0 / self.period if self.period > 0 else 0.0

    @property
    def onset_agreement(self) -> float:
        if not self._agreement:
            return 0.5      # optimistic until evidence accumulates
        return float(sum(self._agreement)) / len(self._agreement)

    @property
    def confidence(self) -> float:
        if self.period <= 0:
            return 0.0
        return float(np.clip(self._comb_conf * (0.4 + 0.6 * self.onset_agreement),
                             0.0, 1.0))

    def beat_phase(self, now: float) -> float:
        if self.period <= 0:
            return 0.0
        return float(((now - self.anchor) % self.period) / self.period)

    def next_beat_eta(self, now: float) -> float:
        """Seconds until the next grid beat; -1.0 if there's no usable lock."""
        if self.period <= 0 or self.confidence < self.min_confidence:
            return -1.0
        phase = (now - self.anchor) % self.period
        return float(self.period - phase)

    def maybe_grid_beat(self, now: float) -> bool:
        """
        Grid-fill: emit a beat when `now` crosses a grid line that no real
        onset claimed (within ±grace). Called once per analysis frame.
        """
        if self.period <= 0 or self.confidence < self.min_confidence:
            return False
        idx = int(np.floor((now - self.anchor) / self.period))
        if idx <= self._last_grid_idx:
            return False
        grid_t = self.anchor + idx * self.period
        # Give a real beat arriving slightly late its chance to win.
        if now < grid_t + self.grace_s:
            return False
        self._last_grid_idx = idx
        # A real onset already covered this grid slot — don't double-fire.
        if abs(self._last_real_beat - grid_t) < 0.25 * self.period:
            self._agreement.append(1.0)
            return False
        self._agreement.append(0.0)
        return True

    def reset(self) -> None:
        self._env[:] = 0.0
        self._frames_seen = 0
        self.period = 0.0
        self.anchor = 0.0
        self._comb_conf = 0.0
        self._last_grid_idx = -1
        self._last_real_beat = -1e9
        self._phase_err_run = 0
        self._agreement.clear()
        self._pending_period = 0.0
        self._pending_count = 0
