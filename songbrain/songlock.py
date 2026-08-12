"""SongLock — streaming identification + timeline tracking.

Feeds on the same mono audio the analyzer already has. Emits, every tick:
    state, song_id, position_seconds, scale (live/library tempo ratio), confidence
"""
from __future__ import annotations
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
V_MIN_SEARCH = 30       # votes needed to consider a hypothesis at all
V_RATIO = 4.0           # winner must beat runner-up song by this factor
V_MIN_TRACK = 20
N_CONFIRM = 2           # consecutive consistent hits required to LOCK
# Continuity guard (SONGBRAIN §3): a DISCONTINUOUS position jump inside the
# locked song — a self-similar repeat (copy-paste second chorus) matching the
# wrong occurrence — is adopted only on overwhelming evidence: 2.5x the vote
# floor AND 3 consecutive confirms, vs the ordinary 2. Vote strength is the
# only usable escalation axis here: lookup2 keeps one offset bin per song, so
# the runner-up OFFSET within the same song never appears in the ratio test.
JUMP_V_MULT = 2.5
N_CONFIRM_JUMP = 3
DRIFT_S = 4.0           # no confirming match for this long -> DRIFTING
LOST_S = 12.0           # ... this long -> LOST


class SongLock:
    def __init__(self, db, keylock=True):
        self.db = db
        self.keylock = keylock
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
        self._pending = None
        self._pending_n = 0
        self._next_query = 0.0
        self._next_rival = 0.0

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

    # ---- state machine --------------------------------------------------
    def tick(self):
        now = self.t_end
        if now < self._next_query or self.filled < int(2.0 * SR):
            return self.report()
        searching = self.state in ('SEARCHING', 'LOST', 'DRIFTING')
        # While LOCKED we still run a full RIVAL search on a slow cadence, so an
        # incoming track in a DJ blend is found without waiting for the incumbent
        # lock to decay. This is the parallel-hypothesis path.
        rival = (not searching) and (now >= self._next_rival)
        win = SEARCH_WIN if (searching or rival) else TRACK_WIN
        grid = SEARCH_GRID if (searching or rival) else (self.scale,)
        x, t_start = self._window(win)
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
        vmin = V_MIN_SEARCH if searching else V_MIN_TRACK
        good = v1 >= vmin and v1 >= V_RATIO * max(v2, 1)
        if not good:
            self._decay(now); return self.report()

        jump = False
        if self.state in ('LOCKED', 'DRIFTING') and sid == self.sid:
            pred = self.position(t_start)
            if abs(pred - pos_start) < 0.75:          # consistent -> refine
                a = 0.25
                self.pos0 = (1 - a) * pred + a * pos_start
                self.t0 = t_start
                self.scale = (1 - 0.2) * self.scale + 0.2 * sc
                self.state = 'LOCKED'; self.last_good = now
                self.conf = min(1.0, v1 / 120.0)
                # A confirmed continuous timeline clears any SAME-SONG jump
                # hypothesis: the 3 confirms must be consecutive, not merely
                # paired across an arbitrary span. A different-song rival
                # (the incoming track in a blend) keeps its pending count.
                if self._pending and self._pending[0] == sid:
                    self._pending = None; self._pending_n = 0
                return self.report()
            # same song, inconsistent position -> a DISCONTINUOUS JUMP
            # hypothesis (continuity guard): reject outright unless the
            # evidence is overwhelming — the same-song wrong-repeat has no
            # runner-up-offset ratio to fail, so ordinary-strength hits on a
            # copy-paste chorus must not restart the timeline 60 s away.
            jump = True
            if v1 < JUMP_V_MULT * vmin:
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
        if self._pending_n >= (N_CONFIRM_JUMP if jump else N_CONFIRM):
            self.sid, self.pos0, self.t0, self.scale = sid, pos_start, t_start, sc
            self.state = 'LOCKED'; self.last_good = now
            self.conf = min(1.0, v1 / 120.0)
            self._pending_n = 0; self._pending = None
        return self.report()

    def _decay(self, now):
        if self.state in ('LOCKED', 'DRIFTING'):
            age = now - self.last_good
            if age > LOST_S:
                self.state = 'LOST'; self.sid = None; self.conf = 0.0
            elif age > DRIFT_S:
                self.state = 'DRIFTING'; self.conf *= 0.9

    def report(self):
        return dict(state=self.state, sid=self.sid, pos=self.position(),
                    scale=self.scale, conf=self.conf, t=self.t_end)
