"""SongLock — streaming identification + timeline tracking.

Feeds on the same mono audio the analyzer already has. Emits, every tick:
    state, song_id, position_seconds, scale (live/library tempo ratio), confidence

States: SEARCHING / LOCKED / DRIFTING / HOLDING / LOST.
"""
from __future__ import annotations
import math
import os, sys, time
import numpy as np, soxr
if __package__ in (None, ''):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import fp, match
else:
    from . import fp, match

SR = fp.SR
FR = fp.SR / fp.HOP                 # 62.5 fingerprint frames / s

SEARCH_GRID = (0.92, 0.96, 1.00, 1.04, 1.08)
SEARCH_WIN, TRACK_WIN = 4.0, 6.0
SEARCH_PERIOD, TRACK_PERIOD = 0.5, 1.0
RIVAL_PERIOD = 2.0      # full search cadence while LOCKED (finds incoming track)
V_MIN_SEARCH = 30       # votes needed to ADOPT a hypothesis (R2 impostor ceiling 10-15)
V_RATIO = 4.0           # winner must beat runner-up song by this factor
V_MIN_TRACK = 20        # votes needed to CONTINUE an established, position-consistent lock
N_CONFIRM = 2           # consecutive consistent hits required to LOCK
# Continuity guard (SONGBRAIN §3): a DISCONTINUOUS position jump inside the
# locked song — a self-similar repeat (copy-paste second chorus) matching the
# wrong occurrence — is adopted only on overwhelming evidence: 2.5x the vote
# floor AND 3 consecutive confirms, vs the ordinary 2. Vote strength is the
# only usable escalation axis here: lookup2 keeps one offset bin per song, so
# the runner-up OFFSET within the same song never appears in the ratio test.
JUMP_V_MULT = 2.5
N_CONFIRM_JUMP = 3
DRIFT_S = 4.0           # no confirming match for this long -> DRIFTING / HOLDING
LOST_S = 12.0           # ... this long -> LOST   (auto mode only)

# Confidence is votes PER SECOND OF ANALYSIS WINDOW, not a raw vote count.
# MEASURED defect (this session): the old `min(1, v1/120)` compared a 6 s TRACK
# probe against a 4 s SEARCH/RIVAL probe on the same scale, so every rival fire
# (RIVAL_PERIOD = 2 s) published roughly HALF the confidence of the track fire
# either side of it — a 2 s sawtooth in `timeline_conf` that crossed
# CEREMONY_MIN_CONF repeatedly on songs whose lock never wavered. 20 votes/s is
# exactly the old 120/6 s calibration, so the TRACK path is unchanged and only
# the short-window probes stop under-reporting.
CONF_VOTES_PER_S = 20.0

# ── Sticky lock (operator request; see SHOW_ARCHITECTURE 11.1) ──────────
LOCK_MODE_STICKY = 'sticky'
LOCK_MODE_AUTO = 'auto'
HOLD_CONF_FLOOR = 0.60      # coasting confidence never publishes below this
HOLD_CONF_TAU_S = 20.0      # ... and decays toward it with this time constant
RELEASE_GRACE_S = 10.0      # extrapolated pos past duration + this = track over
N_CONFIRM_SWITCH = N_CONFIRM + 1   # confirms to steal a sticky hold (a NEW song)


class SongLock:
    """Streaming song identification + library-time position.

    Two lock modes (config.LOCK_MODE):

    ``auto``    LOCKED -> DRIFTING (4 s without a confirm) -> LOST (12 s). The
                position is thrown away on LOST. This is the R2 design and is
                kept verbatim for regression comparison.

    ``sticky``  (default) LOCKED -> HOLDING (4 s without a confirm) and then
                HOLDS: the lock is NEVER given up because confidence sagged.
                A hard low-pass sweep, a quiet breakdown or a 50/50 crossfade
                is a gap in the EVIDENCE, not evidence that the song ended
                (R2 measured both: filter sweeps collapse votes to p10 = 6,
                and coasting position error over the seconds involved is
                7-12 ms). While HOLDING the position keeps extrapolating on
                the last good (pos0, scale) and only three things end the
                hold:
                  * a fresh confirming match          -> back to LOCKED
                  * a DIFFERENT song winning the full search grid at the R2
                    adoption thresholds, N_CONFIRM_SWITCH times consecutively
                    with self-consistent positions   -> the next track
                  * the extrapolated position running past the song's own
                    duration + RELEASE_GRACE_S       -> the track is over
                plus `request_relock()`, the operator's manual re-search.
    """

    def __init__(self, db, keylock=True, mode=LOCK_MODE_STICKY,
                 hold_after_s=DRIFT_S,
                 hold_conf_floor=HOLD_CONF_FLOOR,
                 hold_conf_tau_s=HOLD_CONF_TAU_S,
                 release_grace_s=RELEASE_GRACE_S,
                 switch_confirms=N_CONFIRM_SWITCH):
        self.db = db
        self.keylock = keylock
        self.mode = (LOCK_MODE_STICKY if str(mode).lower() == LOCK_MODE_STICKY
                     else LOCK_MODE_AUTO)
        self.hold_after_s = float(hold_after_s)
        self.hold_conf_floor = float(hold_conf_floor)
        self.hold_conf_tau_s = max(1e-3, float(hold_conf_tau_s))
        self.release_grace_s = float(release_grace_s)
        self.switch_confirms = max(N_CONFIRM, int(switch_confirms))
        self.buf = np.zeros(int(TRACK_WIN * SR) + SR, np.float32)
        self.filled = 0
        self.t_end = 0.0                 # stream time of the newest sample
        self.state = 'SEARCHING'
        self.sid = None
        self.pos0 = 0.0                  # library seconds at ref stream time
        self.t0 = 0.0
        self.scale = 1.0
        self.conf = 0.0
        self.last_good = -1e9
        self.hold_since = 0.0            # stream time the current HOLD began
        self._hold_conf0 = 0.0           # confidence the hold started from
        self._pending = None
        self._pending_n = 0
        self._next_query = 0.0
        self._next_rival = 0.0
        self._relock_req = False

    @property
    def sticky(self) -> bool:
        return self.mode == LOCK_MODE_STICKY

    # ---- audio in -------------------------------------------------------
    def push(self, x, t_end):
        n = len(x)
        if n >= self.buf.size:
            self.buf[:] = x[-self.buf.size:]
            self.filled = self.buf.size
        else:
            self.buf[:-n] = self.buf[n:]
            self.buf[-n:] = x
            self.filled = min(self.buf.size, self.filled + n)
        self.t_end = t_end

    def _window(self, secs):
        n = int(secs * SR)
        n = min(n, self.filled)
        return self.buf[-n:], self.t_end - n / SR

    # ---- position -------------------------------------------------------
    def position(self, now=None):
        """Library-time position, extrapolated between queries."""
        if self.sid is None:
            return None
        now = self.t_end if now is None else now
        return self.pos0 + self.scale * (now - self.t0)

    def duration(self, sid=None):
        """Library duration of a song, or None when the index cannot say."""
        sid = self.sid if sid is None else sid
        if sid is None:
            return None
        durs = getattr(self.db, 'durs', None)
        if durs is None:
            return None
        try:
            d = float(durs[int(sid)])
        except Exception:                      # noqa: BLE001 - a fake/absent db
            return None
        return d if d > 0.0 else None

    # ---- operator control ----------------------------------------------
    def request_relock(self):
        """Ask for a fresh SEARCH (POST /show/relock, WS 'relock').

        Called from ANOTHER thread, so it only sets a flag; `tick()` applies
        it on the owning thread at the top of the next query. A single bool
        store is atomic in CPython, which is the same discipline the analyzer
        uses for its manual-drop flag."""
        self._relock_req = True

    def relock(self):
        """Clear any hold and restart identification from scratch, now."""
        self.state = 'SEARCHING'
        self.sid = None
        self.conf = 0.0
        self.pos0 = 0.0
        self.t0 = 0.0
        self.scale = 1.0
        self.last_good = -1e9
        self.hold_since = 0.0
        self._hold_conf0 = 0.0
        self._pending = None
        self._pending_n = 0
        self._next_query = 0.0
        self._next_rival = 0.0
        self._relock_req = False

    # ---- one probe ------------------------------------------------------
    def _probe(self, x, grid, keylock):
        """Return list of (votes, sid, lib_frame_at_window_start, scale)."""
        out = []
        S0 = fp.logspec(x)
        t0f, f0f = fp.peaks(S0)
        for s in grid:
            z = soxr.resample(x, SR, SR * s, quality='HQ') if s != 1.0 else x
            S = fp.logspec(z); ti, fi = fp.peaks(S)
            k, qt = fp.make_hashes(ti, fi)
            if k.size == 0: continue
            res, _ = self.db.lookup2(k, qt, 1.0, ncand=6)
            for sid, off, v in res:
                r = self.db.refine(sid, off)
                sc = s * (r['b'] if r else 1.0)
                out.append((v, sid, off, sc))
        if keylock:
            for s in grid:
                if s == 1.0: continue
                k, qt = fp.make_hashes(t0f, f0f, tscale=s)
                if k.size == 0: continue
                res, _ = self.db.lookup2(k, qt, s, ncand=6)
                for sid, off, v in res:
                    r = self.db.refine(sid, off)
                    sc = s * (r['b'] if r else 1.0)
                    out.append((v, sid, off, sc))
        out.sort(key=lambda r: -r[0])
        return out

    def _conf_of(self, votes, win_s):
        """Match confidence, normalised by the analysis window (see
        CONF_VOTES_PER_S). Comparable across the 4 s search/rival probe and
        the 6 s track probe, which the raw vote count never was."""
        win_s = max(1e-6, float(win_s))
        c = min(1.0, (float(votes) / win_s) / CONF_VOTES_PER_S)
        if self.sticky:
            # While STICKY holds a song, the published confidence is a
            # statement about the TIMELINE, not about this one probe's vote
            # count — and the timeline is exactly as good as the coast, which
            # R2 measured at 7-12 ms of position error. So the floor applies
            # to a weak-but-consistent confirm just as it does to a silent
            # coast: a hard low-pass sweep that drags the vote count to 30
            # has not made the position less known, and publishing 0.2 there
            # closed the ceremony gate for a median 12.8 s per song on audio
            # whose lock never actually wavered (measured, this session).
            # Everything that must know the match was WEAK or STALE reads
            # `confirm_age_s`, and the gasp's own 0.9 gate sits far above the
            # floor by construction.
            c = max(c, self.hold_conf_floor)
        return c

    # ---- state machine --------------------------------------------------
    def tick(self):
        if self._relock_req:
            self.relock()
        now = self.t_end
        if now < self._next_query or self.filled < int(2.0 * SR):
            return self.report()
        # A sticky hold coasts on extrapolation; when that extrapolation runs
        # off the end of the song the track is simply over, and no amount of
        # further waiting will confirm it. This is the ONLY automatic way out
        # of a hold that is not a positive identification.
        if self._auto_release(now):
            return self.report()
        # "held" = we currently claim an identity and a timeline for it.
        # DRIFTING is included because in AUTO mode that is still a held lock
        # (it owns pos0/t0/scale); sticky mode never enters it.
        held = self.sid is not None and self.state in ('LOCKED', 'DRIFTING',
                                                       'HOLDING')
        searching = self.state in ('SEARCHING', 'LOST', 'DRIFTING')
        # While holding a lock (LOCKED, or a sticky HOLDING coast) we still run
        # a full RIVAL search, so an incoming track in a DJ blend is found
        # without waiting for the incumbent lock to decay. This is the
        # parallel-hypothesis path, and under a sticky hold it is the ONLY
        # path that can change songs.
        #
        # A sticky HOLD tightens that cadence to EVERY query. While the
        # incumbent is being confirmed, R2's 2 s cadence is the right price
        # (42 ms a fire). Once we have had no confirming match for hold_after_s
        # the odds that the music actually changed have gone up sharply, and a
        # switch costs switch_confirms CONSECUTIVE rival confirms — at a 2 s
        # cadence that is a 6 s floor on recognising the next track, on top of
        # however long the hold had already run. Searching every tick instead
        # cuts that floor to switch_confirms seconds. It is also CHEAPER than
        # what auto mode does in the same situation (DRIFTING/LOST search at
        # SEARCH_PERIOD = 0.5 s, i.e. twice this rate).
        rival = (not searching) and (now >= self._next_rival
                                     or self.state == 'HOLDING')
        win = SEARCH_WIN if (searching or rival) else TRACK_WIN
        grid = SEARCH_GRID if (searching or rival) else (self.scale,)
        x, t_start = self._window(win)
        win_s = len(x) / SR
        self._next_query = now + (SEARCH_PERIOD if searching else TRACK_PERIOD)
        if rival:
            self._next_rival = now + RIVAL_PERIOD
        res = self._probe(x, grid, self.keylock and (searching or rival))
        if not res:
            self._decay(now); return self.report()
        v1, sid, off, sc = res[0]
        v2 = next((r[0] for r in res if r[1] != sid), 0)
        # library seconds at the START of the analysis window
        pos_start = off / FR

        # Is this the INCUMBENT, still where the timeline says it should be?
        cont = False
        if held and sid == self.sid:
            pred = self.position(t_start)
            cont = abs(pred - pos_start) < 0.75

        # Two different questions, two different vote floors. R2 set
        # V_MIN_SEARCH = 30 from the impostor ceiling (10 on true unindexed
        # audio, 15 self-excluded) — that is the bar for ADOPTING an identity
        # out of 345 candidates. CONTINUING an identity we already hold is a
        # far cheaper claim: it must also land within 0.75 s of a position
        # this tracker predicted independently, which no impostor can do, so
        # it keeps the V_MIN_TRACK floor.
        #
        # MEASURED defect this replaces: the old code chose the floor from the
        # STATE (`V_MIN_SEARCH if searching else V_MIN_TRACK`), so the instant
        # a sag pushed a good lock into DRIFTING the bar for re-confirming it
        # ROSE 20 -> 30 while the evidence window SHRANK 6 s -> 4 s (median
        # votes 117 -> 53 on the same audio). Recovery needed ~3.3x the votes
        # that had just gone missing — a ratchet that turned a 4 s filter
        # sweep into a 12 s walk to LOST.
        vmin_adopt = V_MIN_SEARCH if (searching or rival) else V_MIN_TRACK
        vmin = V_MIN_TRACK if cont else vmin_adopt
        good = v1 >= vmin and v1 >= V_RATIO * max(v2, 1)
        if not good:
            self._decay(now); return self.report()

        jump = False
        if cont:                                   # consistent -> refine
            a = 0.25
            self.pos0 = (1 - a) * self.position(t_start) + a * pos_start
            self.t0 = t_start
            self.scale = (1 - 0.2) * self.scale + 0.2 * sc
            self.state = 'LOCKED'; self.last_good = now
            self.conf = self._conf_of(v1, win_s)
            self.hold_since = 0.0
            # A confirmed continuous timeline clears any SAME-SONG jump
            # hypothesis: the 3 confirms must be consecutive, not merely
            # paired across an arbitrary span. A different-song rival
            # (the incoming track in a blend) keeps its pending count.
            if self._pending and self._pending[0] == sid:
                self._pending = None; self._pending_n = 0
            return self.report()
        if held and sid == self.sid:
            # same song, inconsistent position -> a DISCONTINUOUS JUMP
            # hypothesis (continuity guard): reject outright unless the
            # evidence is overwhelming — the same-song wrong-repeat has no
            # runner-up-offset ratio to fail, so ordinary-strength hits on a
            # copy-paste chorus must not restart the timeline 60 s away.
            jump = True
            if v1 < JUMP_V_MULT * vmin:
                self._age_hold(now)
                return self.report()
        if self._pending and self._pending[0] == sid:
            pred = self._pending[1] + self._pending[3] * (t_start - self._pending[2])
            if abs(pred - pos_start) < 0.75:
                self._pending_n += 1
            else:
                self._pending_n = 1
        else:
            self._pending_n = 1
        self._pending = (sid, pos_start, t_start, sc)
        if self._pending_n >= self._confirms_needed(jump, held, sid):
            self.sid, self.pos0, self.t0, self.scale = sid, pos_start, t_start, sc
            self.state = 'LOCKED'; self.last_good = now
            self.conf = self._conf_of(v1, win_s)
            self.hold_since = 0.0
            self._pending_n = 0; self._pending = None
        else:
            # This tick found SOMETHING, but nothing that confirms the song we
            # currently claim — a rival part-way to its confirm count, or a
            # rejected wrong-repeat. The incumbent's evidence is still ageing,
            # so it must decay: reporting LOCKED at the last good confidence
            # for as long as a rival keeps nearly-winning would hide the coast
            # from `state`, from `conf`, and from the dashboard.
            self._age_hold(now)
        return self.report()

    def _age_hold(self, now):
        """Age the incumbent on a tick that found SOMETHING but confirmed
        NOTHING — sticky only, deliberately.

        In sticky mode ageing can only deepen a HOLD, so it is pure honesty:
        `state` and `conf` stop claiming a freshness the last match no longer
        has. In AUTO mode ageing can reach LOST, which CLEARS `sid` — and the
        commonest way to arrive here is a stream of rejected wrong-repeat hits
        (a copy-paste chorus). Aging on those would let the guard reject the
        jump for 12 s and then hand the very next two identical hits a COLD
        lock at that same wrong position, defeating the continuity guard by
        the back door (regression: tests/test_songlock.py group 2). Auto keeps
        the R2 rule: only a probe that finds nothing usable ages the lock."""
        if self.sticky:
            self._decay(now)

    def _confirms_needed(self, jump, held, sid):
        """How many consecutive self-consistent confirms this adoption needs."""
        if jump:
            return N_CONFIRM_JUMP
        if self.sticky and held and sid != self.sid:
            # Stealing a sticky hold is a claim that the NEXT TRACK is playing,
            # not that the incumbent went quiet. It costs one confirm more than
            # an ordinary cold lock (R2's rival rule + 1), on top of the full
            # V_MIN_SEARCH adoption floor the rival path now uses.
            return self.switch_confirms
        return N_CONFIRM

    def _auto_release(self, now):
        """Sticky only: the extrapolated position has run past the end of the
        song. Returns True if the lock was released."""
        if not self.sticky or self.sid is None:
            return False
        if self.state not in ('LOCKED', 'HOLDING'):
            return False
        dur = self.duration()
        if dur is None:
            return False
        pos = self.position(now)
        if pos is None or pos <= dur + self.release_grace_s:
            return False
        self.relock()
        return True

    def _decay(self, now):
        if self.state not in ('LOCKED', 'DRIFTING', 'HOLDING'):
            return
        age = now - self.last_good
        if self.sticky:
            # NEVER demote on a confidence sag. After the same DRIFT_S grace
            # the lock becomes an explicit HOLD: the position keeps coasting
            # on (pos0, scale) and the published confidence decays honestly
            # toward — but never below — the floor. The floor is
            # CEREMONY_MIN_CONF, so a coasting lock can still arm the small
            # ceremonies while the gasp (0.9 AND a fresh -4-bar re-confirm,
            # which `confirm_age_s` keeps failing as the coast lengthens)
            # stays correctly out of reach until a real match returns.
            if age > self.hold_after_s:
                if self.state != 'HOLDING':
                    self.state = 'HOLDING'
                    self.hold_since = now
                    self._hold_conf0 = max(self.conf, self.hold_conf_floor)
                span = max(0.0, now - self.hold_since)
                k = math.exp(-span / self.hold_conf_tau_s)
                self.conf = (self.hold_conf_floor
                             + (self._hold_conf0 - self.hold_conf_floor) * k)
            return
        if self.state in ('LOCKED', 'DRIFTING'):
            if age > LOST_S:
                self.state = 'LOST'; self.sid = None; self.conf = 0.0
            elif age > DRIFT_S:
                self.state = 'DRIFTING'; self.conf *= 0.9

    def report(self):
        return dict(state=self.state, sid=self.sid, pos=self.position(),
                    scale=self.scale, conf=self.conf, t=self.t_end,
                    mode=self.mode, holding=(self.state == 'HOLDING'))
