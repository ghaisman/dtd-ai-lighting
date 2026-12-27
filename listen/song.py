"""Which library song is playing, where in it, and how fast.

A claim is "song s is at position p, running at rate r". The library's peaks say what
should be audible if that is true, so every claim can be proved and disproved from the
audio: each expected peak that is there speaks for it, each one missing against it.
Hash votes, the music player's news and the last known song only suggest claims.

Scores are log likelihood ratios (nats), the claim against chance.
"""
from __future__ import annotations

from collections import deque
from math import log

import numpy as np

from songbrain import fp

from .song_ear import BATCH, CENTRE, FRAME, Ear
from .song_library import HALF, MID, Library, Votes
from .types import Song

P_HIT = 0.6                 # an expected peak is heard: clean about 0.9, noisy room 0.4
TOL = 0.016                 # s, how far a peak may lie from where the claim puts it
OFF = 0.6                   # spectrum bins, the same beyond the edge of its band
SAME = 0.05                 # s, claims on one song closer than this are the same claim
LOOK = 2.5                  # s of past audio a new claim is tested on
MEMORY = 10.0               # s of evidence kept per claim
ACCEPT = 28.0               # score that proves a claim out of the whole library
SHARE = 0.55                # part of the expected peaks that must be there as well: songs that
                            # only use the same loops stay below 0.5, a noisy room above
SWITCH = 10.0               # lead that lets another song replace one that is failing
AHEAD = 20.0                # most that a place in a song can be ahead of the others: how unlikely
                            # it is that someone seeks to a place that sounds the same
TURN = 3.0                  # how far behind the current place has to fall to lose
LETGO = 8.0                 # score against the current claim that ends it
PULLED = 1.2                # errors keep to one side: a hand on the pitch fader
DIM = 3.0                   # nats of amplitude below its usual level: a band says nothing
MISSED, HEARD, FAINT = 0, 1, 2
QUIET = 4.0                 # the same for all bands together: silence, or nearly
PAUSE_S = 1.0
NEWS_S = 15.0               # s for which the player's news is worth looking into
RATES = [1 + 0.03 * k for k in (1, -1, 2, -2, 3, -3)]    # hashes bear 1.5 % of error
OTHERS_S = 0.6              # s between looks at each speed but the normal one
GROUP = fp._groups(fp.NFFT // 2 + 1)[np.maximum(MID, 0).astype(int)]


class Claim:
    def __init__(self, sid, keylock, t, pos, rate):
        self.sid, self.keylock = sid, keylock
        self.t, self.pos, self.rate = t, pos, rate
        self.P = np.diag([1e-4, 1e-5])      # variance of position (s^2) and of rate
        self.score = 0.0
        self.log = deque()                  # (time, chance, HEARD ..., band) per expected peak
        self.upto = t
        self.born = self.placed = t         # `placed`: when it became the current one
        self.began = -1e9                   # its score has been above 0 since
        self.usual = 0.8                    # share of expected peaks heard lately
        self.doubt = 0.0                    # score against it, lately
        self.fine = t                       # last time there was no doubt
        self.pull = 0.0                     # running mean of its errors, in standard deviations
        self.behind = 0.0                   # how much worse it fits than the current place in the song
        self.fresh = np.zeros((0, 4))       # the newest part of the log

    def at(self, t):
        return self.pos + self.rate * (t - self.t)

    def weigh(self, t, p0, heard, band):
        """Take in one expected peak: its time, its chance of being there anyway, and
        whether it was HEARD, MISSED or could not be heard (FAINT)."""
        self.log.append((t, p0, heard, band))
        if heard == FAINT:
            return
        self.score = min(max(self.score + _nat(P_HIT, p0, heard), 0.0), 60.0)
        if self.score == 0:
            self.began = t
        # Doubt compares with how well this very claim has been doing, so it grows fast
        # on clean audio and slowly in a noisy room.
        p = min(max(self.usual - 0.1, 0.4), 0.9)
        self.doubt = max(self.doubt - _nat(p, p0, heard), 0.0)
        if self.doubt == 0:
            self.fine = t
        self.usual += (heard - self.usual) * 0.01

    def table(self):
        return np.array(self.log).reshape(-1, 4)

    def recent(self, since):
        return sum(_nat(P_HIT, p0, h) for t, p0, h, _ in self.log if t > since and h != FAINT)

    def share(self, since):
        """Part of the expected peaks that were heard, and how many were expected."""
        h = [h for t, _, h, _ in self.log if t > since and h != FAINT]
        return sum(h) / max(len(h), 1), len(h)

    def faint(self, since):
        """Part of the expected peaks that could not be heard."""
        h = [h == FAINT for t, _, h, _ in self.log if t > since]
        return sum(h) / max(len(h), 1)


class SongTracker:
    def __init__(self, db_path, learned=None):
        """learned: the folder of songs that know/ has learned; `relearn` reads it again."""
        self.where = db_path, learned
        self._read()
        self._news = deque()                # from the player's thread
        self.info, self.hint = None, []     # the player's latest news, songs it could mean
        self.left = None                    # (claim, time) that the player has just left
        self.changed = -1e9                 # when the player last changed tracks
        self._start()

    def _read(self):
        self.lib = Library(*self.where)
        self.votes = [Votes(self.lib, 1.0, False)] + [Votes(self.lib, r, k) for r in RATES for k in (False, True)]
        self._relearn = False

    def _start(self):
        self.ear = Ear()
        self.claims, self.on = [], None
        self.turn = self.asked = 0
        self.lost = None                    # (claim, time): the last one that audio disproved
        self.compared = -1.0                # places in the song are compared up to here
        self.known = self.confirmed = -1.0  # last time there was a song, and that it was proven
        self.usual = None                   # usual level per frequency group
        self.quiet_s = 0.0
        self.loud_since = -1.0              # start of the latest sound after silence
        self.paused = None
        self.song = Song()
        self._relock = False

    def relock(self):
        self._relock = True

    def relearn(self):
        """There are new songs to know. They are taken in while none is being followed, which takes a moment."""
        self._relearn = True

    def player(self, info):
        self._news.append(info)

    # audio in
    def push(self, x, t):
        if self._relearn and (self.on is None or not self.lib.keys):
            self._read()
            self.info, self.hint, self.left = None, [], None        # row numbers have changed
            self._start()
        if not self.lib.keys:
            self._news.clear()
            self.song = Song(t=t)
            return
        if self._relock:
            self._start()
        while self._news:
            self._take(self._news.popleft())
        if self.info and t - self.info.t > NEWS_S:      # the app is gone, or its reader is
            self.info, self.hint = None, []
        if self.ear.push(x, t):
            self._listen()
            self._ask_player()
            self._decide(t)
        elif self._searching():
            self._search()

    def _searching(self):
        on, now = self.on, self.ear.heard
        if self.quiet_s > 0.3:
            return False
        return on is None or on.doubt > 2 or now - on.born < 8 or on.usual < 0.6

    def _take(self, info):
        old, on = self.info, self.on
        if old is None or (old.title, old.artist, old.duration) != (info.title, info.artist, info.duration):
            if old and old.title and info.title:
                self.changed = info.t
                if old.playing and on and on.sid in self.hint and (old.position < 0 or self._as_player_says(on)):
                    self.left = on, info.t
            self.hint = self.lib.titles.find(info.title, info.artist, info.duration)
        self.info = info

    # looking for claims
    def _ask_player(self):
        """Test the audio against what the player says, one song per batch."""
        info, on, now = self.info, self.on, self.ear.heard
        if not (info and info.playing and self.hint and self.quiet_s < 0.3):
            return
        if on and on.doubt < 3 and on.sid in self.hint and (info.position < 0 or self._as_player_says(on)):
            return
        self.asked += 1
        sid = self.hint[self.asked % len(self.hint)]
        look = min(1.5, now - self.loud_since)
        pos = info.position + now - info.t
        if info.position >= 0 and self.asked // len(self.hint) % 2 == 0:
            self._probe(sid, False, 1.0, max(pos - 3, 0), pos + 3, look)
        else:
            self._probe(sid, False, 1.0, 0, self.lib.durs[sid], look)

    def _as_player_says(self, c):
        i = self.info
        return bool(i and i.playing and c.sid in self.hint and i.position >= 0 and abs(c.at(i.t) - i.position) < 2)

    def _search(self):
        """One step per push: normal speed after every batch of peaks, the others in turn."""
        ear = self.ear
        v = self.votes[0]
        if v.upto >= ear.heard:
            v = self.votes[1 + self.turn % (len(self.votes) - 1)]
            vain = ear.heard - max(self.known, self.loud_since) > 10        # likely not in the library
            if ear.heard - v.upto < OTHERS_S * (2 if vain else 1):
                return
            self.turn += 1
        a = np.searchsorted(ear.t, ear.heard - 3.5)
        for n, sid, f in v.update(ear.t[a:], ear.k[a:], ear.heard, 5, 5):
            self._suggest(sid, v.keylock, f * FRAME + CENTRE, v.rate)

    def _probe(self, sid, keylock, rate, lo, hi, look=1.5, most=3):
        """Suggest where in lo..hi of one song the last `look` seconds fit best."""
        ear = self.ear
        now = ear.heard
        a = np.searchsorted(ear.t, now - look)
        t, k = ear.t[a:], ear.k[a:] / (1 if keylock else rate)
        f, b = self.lib.peaks(sid, int((lo - look * rate) / FRAME), int(hi / FRAME))
        order = np.argsort(b, kind="stable")
        f, edge = f[order] * FRAME + CENTRE, np.searchsorted(b[order], np.arange(len(MID) + 1))
        j, near = np.nonzero(np.abs(k[:, None] - MID) <= HALF + OFF)
        pos = np.concatenate([np.zeros(0)] + [f[edge[m]:edge[m + 1]] + rate * (now - t[i]) for i, m in zip(j, near)])
        pos = pos[(pos >= lo) & (pos <= hi)]
        if len(pos) < 5:
            return
        h = np.bincount(((pos - lo) / 0.01).astype(int) + 1, minlength=int((hi - lo) / 0.01) + 4)
        h = h[:-2] + h[1:-1] + h[2:]
        for _ in range(most):
            at = int(h.argmax())
            if h[at] < 5:
                break
            self._suggest(sid, keylock, lo + (at + 0.5) * 0.01, rate)
            h[max(at - 5, 0):at + 6] = 0

    def _suggest(self, sid, keylock, pos, rate):
        """A claim that `pos` is playing at ear.heard: keep it if the recent audio agrees."""
        now, on, look = self.ear.heard, self.on, LOOK
        for c in self.claims:
            if c.sid == sid and abs(c.at(now) - pos) < (3 * SAME if c is on and c.doubt < 2 else SAME):
                return
        if on and on.sid == sid:            # another place in this song: same speed, and all
            keylock, rate, look = on.keylock, on.rate, MEMORY - 1     # that spoke for this one
        c, start = Claim(sid, keylock, now, pos, rate), max(self.ear.t0 + CENTRE, self.loud_since)
        t, p0, heard, b, e = self._compare(c, max(now - LOOK, start), now - TOL, 2.5 * TOL)
        hit = heard == HEARD
        if hit.sum() < 6 or _peak(_nats(P_HIT, p0, heard)) < 6:
            return
        self._straighten(c, t[hit], e[hit])
        t, p0, heard, b, e = self._compare(c, max(now - look, start), now - TOL, TOL)
        for peak in zip(t, p0, heard, b):
            c.weigh(*peak)
        c.upto, c.doubt, c.usual = now - TOL, 0.0, 0.8
        if c.score > 6 and abs(c.rate - 1) < 0.11:
            c.fresh = c.table()
            if on and on.sid == sid:
                self._rank(c)
            self.claims.append(c)

    def _elsewhere(self):
        return [c for c in self.claims if c is not self.on and c.sid == self.on.sid]

    def _rank(self, c):
        """Compare a new place in the song with the current one, over all that is remembered."""
        on = self.on
        a, b = on.table(), c.table()
        since = max(a[0, 0], b[0, 0], min(on.began, c.began)) if len(a) and len(b) else self.compared
        older = max(since - on.placed, 0.0)             # nobody noticed c then, so it was worse
        c.behind = min(_fits_better(a, b, since - TOL, self.compared) + 2 * older, AHEAD)

    def _straighten(self, c, t, e):
        """Correct a rough claim by the mean and slope of its errors."""
        m = t.mean()
        slope = ((t - m) * (e - e.mean())).sum() / (((t - m) ** 2).sum() + (0.008 / 0.01) ** 2)
        c.pos += e.mean() + slope * (c.t - m)
        c.rate += slope
        n = len(t)
        s2 = 0.008 ** 2
        c.P[:] = [[s2 / n + 0.003 ** 2, 0], [0, 1 / (1 / 0.01 ** 2 + ((t - m) ** 2).sum() / s2)]]

    # testing claims
    def _compare(self, c, t0, t1, tol):
        """Every library peak that claim c expects in t0..t1: (time, chance, HEARD ..., band, error).
        The error is by how much the song is ahead of the claim, in seconds of song."""
        ear = self.ear
        f, b = self.lib.peaks(c.sid, *np.ceil((c.at(np.array([t0, t1])) - CENTRE) / FRAME).astype(int))
        t = c.t + (f * FRAME + CENTRE - c.pos) / c.rate
        if not len(t):
            return t, t, np.zeros(0, int), b, t
        i, j = np.searchsorted(ear.t, (t0 - 0.8, t1 + tol))
        lt, lk = ear.t[i:j], ear.k[i:j]
        if not c.keylock:
            lk = lk / c.rate
        near = np.abs(MID[b][:, None] - lk) <= HALF[b][:, None] + OFF
        dt = np.where(near, lt - t[:, None], 9.0)
        d = np.abs(dt)
        best = d.argmin(1) if len(lt) else np.zeros(len(t), int)
        err = dt[np.arange(len(t)), best] if len(lt) else np.full(len(t), 9.0)
        hit = np.abs(err) <= tol
        # chance: how often this frequency had peaks lately
        lam = ((dt >= -0.8) & (dt < -tol)).sum(1) * 2 * tol / (0.8 - tol)
        p0 = np.clip(1 - np.exp(-lam), 0.02, 0.5)
        heard = np.where(hit, HEARD, MISSED)
        if self.usual is not None:
            g = GROUP[b]
            heard[~hit & (ear.level[ear.row(t), g] < self.usual[g] - DIM)] = FAINT
        return t, p0, heard, b, -err * c.rate

    def _listen(self):
        """New peaks: update levels and every claim."""
        ear = self.ear
        now = ear.heard
        high = np.sort(ear.level[-int(3 / FRAME):], axis=0)
        high = high[int(0.8 * len(high))]
        self.usual = high if self.usual is None else np.maximum(high, self.usual - 0.1 * BATCH * FRAME)
        loud = np.flatnonzero((ear.level > np.maximum(self.usual - QUIET, 0.5)).any(1))
        quiet = (len(ear.level) - 1 - loud[-1] if len(loud) else len(ear.level)) * FRAME
        if self.loud_since < 0:
            self.loud_since = ear.t0
        if quiet == 0 and self.quiet_s > 0.3:
            self.loud_since = now - BATCH * FRAME
        self.quiet_s = quiet

        upto = now - TOL
        for c in self.claims:
            tol = TOL + min(2 * np.sqrt(c.P[0, 0]), TOL)
            if c is self.on and abs(c.pull) > PULLED:
                tol += 2 * TOL
            t, p0, heard, b, e = self._compare(c, c.upto, upto, tol)
            c.upto = upto
            c.fresh = np.concatenate((c.fresh[c.fresh[:, 0] > upto - 0.5], np.stack((t, p0, heard, b), 1)))
            for peak in zip(t, p0, heard, b):
                c.weigh(*peak)
            while c.log and c.log[0][0] < upto - MEMORY:
                c.log.popleft()
            hit = heard == HEARD
            self._follow(c, t[hit], e[hit], upto)
        if self.on:
            for c in self._elsewhere():
                c.behind = min(c.behind + _fits_better(self.on.fresh, c.fresh, self.compared, upto - TOL), AHEAD)
        self.compared = upto - TOL

    def _follow(self, c, t, e, now):
        """Kalman filter: position and rate from the errors of the peaks just heard."""
        dt = now - c.t
        c.pos, c.t = c.at(now), now
        F = np.array([[1, dt], [0, 1]])
        c.P = F @ c.P @ F.T + np.diag([1e-8, 1e-7]) * dt
        if len(e):
            err, r = float(e.mean()), 0.007 ** 2 / len(e)
            c.pull += 0.4 * (err / np.sqrt(c.P[0, 0] + r) - c.pull)
            if abs(c.pull) > PULLED:
                c.P += np.diag([0.003 ** 2, 0.008 ** 2])
            k = c.P[:, 0] / (c.P[0, 0] + r)
            c.pos += k[0] * err
            c.rate += k[1] * err
            c.P -= np.outer(k, c.P[0])

    # deciding
    def _decide(self, t):
        now, on = self.ear.heard, self.on
        info = self.info
        other = self.left and self.left[0] is on and now - self.left[1] < 5
        halted = info and not info.playing and self.hint and on and on.sid in self.hint
        if on and self.quiet_s >= (PAUSE_S / 2 if halted else PAUSE_S) and self._stopped(on):
            self.paused = (on.sid, on.keylock, on.rate, on.at(now - self.quiet_s))
            self.on, self.claims = None, []
        elif on:
            share, n = on.share(on.began)
            # Filtered or very quiet: what is left sounds different too, so be patient.
            faint = on.faint(now - 1.5)
            if (on.doubt >= (LETGO / 2 if other else LETGO) * (1 + faint) or on.at(now) > self.lib.durs[on.sid] + 1
                    or n > 80 and share < SHARE - 0.07 and on.faint(now - MEMORY) < 0.25):
                self.on, self.lost = None, (on, now)
        on = self.on
        if self.paused and self.quiet_s == 0 and now - self.loud_since > 10:
            self.paused = None
        if on is None and self.paused and self.quiet_s == 0 and now - self.loud_since < 5:
            sid, keylock, rate, pos = self.paused
            pos += rate * (now - self.loud_since)
            self._probe(sid, keylock, rate, pos - 2, pos + 2, now - self.loud_since)

        proven = [c for c in self.claims if c is not on and self._proven(c)]
        if on is None:
            best = max((c for c in proven if not self._mere_echo(c)), key=lambda c: c.score + self._bonus(c), default=None)
        else:
            best = max((c for c in proven if c.sid != on.sid and self._better(c, on)), key=lambda c: c.score, default=None)
        if best:
            self._place(best)
        on = self.on
        if on:
            worst = min(((self._behind(c), c) for c in self._elsewhere() if c in proven or self._proven(c)),
                        key=lambda p: p[0], default=(0.0, None))
            if worst[0] < (-TURN if now - on.placed > 0 else 0.0):
                self._move(worst[1])
                on = self.on
        self._tidy(now)

        if not on:
            self.song = Song(t=t)
            return
        self.known = now
        if on.recent(now - 1) > 4:
            self.confirmed = now
        self.song = Song("locked" if now - self.confirmed < 2 else "holding", self.lib.keys[on.sid],
                         self.lib.files[on.sid], on.at(t), on.rate, self._sure(),
                         self.confirmed,
                         "both" if info and info.playing and on.sid in self.hint else "audio", t)

    def _place(self, c):
        """Take c as what is playing, and look for other places in its song that it could be."""
        self.on, now = c, self.ear.heard
        c.placed, c.doubt = now, 0.0
        for o in self._elsewhere():
            self._rank(o)
        self._probe(c.sid, c.keylock, c.rate, 0, self.lib.durs[c.sid], min(2.0, now - self.loud_since), 6)
        if now - self.loud_since < 20:                  # perhaps the song has just begun
            pos = self.lib.begins(c.sid) + c.rate * (now - self.loud_since)
            self._probe(c.sid, c.keylock, c.rate, max(pos - 1, 0), pos + 1, min(2.0, now - self.loud_since))

    def _move(self, c):
        """It is another place in the same song."""
        for o in self._elsewhere():
            o.behind = min(o.behind - c.behind, AHEAD)
        self.on.behind = min(-c.behind, AHEAD)
        c.placed, c.doubt, c.behind, self.on = self.ear.heard, 0.0, 0.0, c

    def _behind(self, c):
        """How far place c is behind the current one, all things considered."""
        return c.behind + self._prior(self.on) - self._prior(c)

    def _prior(self, c):
        """What speaks for a place in a song before listening."""
        if self._as_player_says(c) or self._resumes(c):
            return 8.0
        begins = self.lib.begins(c.sid)
        return 4.0 if any(abs(c.at(t) - begins) < 1.5 for t in (self.loud_since, self.changed)) else 0.0

    def _sure(self):
        """Chance that song and place are right."""
        on = self.on
        worth = np.clip(0.45 - 1.5 * (0.9 - on.usual), 0.15, 0.45)      # measured: 0.45 on clean audio, 0.2 in noise
        rivals = sum(np.exp(-worth * np.clip(self._behind(c), -5, None)) for c in self._elsewhere() if c.doubt < 3)
        return float((1 - np.exp(-on.score / 10)) * np.exp(-on.doubt / LETGO) / (1 + rivals))

    def _mere_echo(self, c):
        """The song has just been lost and c is another place in it: does it fit better than
        simply going on would?"""
        if not self.lost or self.ear.heard - self.lost[1] > 5:
            return False
        lost, t = self.lost
        return (lost in self.claims and c.sid == lost.sid and abs(c.at(t) - lost.at(t)) > 3 * SAME
                and _fits_better(c.table(), lost.table(), lost.fine, self.compared) < TURN)

    def _better(self, c, on):
        """Should the song of claim c replace the current one?"""
        if on.doubt > LETGO / 2:
            return _lead(c, on) >= SWITCH
        (a, n), (b, _) = c.share(c.log[0][0]), on.share(c.log[0][0])    # both play: a blend
        return a > b + 0.06 + 0.6 / np.sqrt(max(n, 1))

    def _proven(self, c):
        now = self.ear.heard
        if c.score + self._bonus(c) < ACCEPT or c.doubt >= 3 or c.recent(now - 1) <= 4:
            return False
        if self.lost and c.sid == self.lost[0].sid and abs(c.at(now) - self.lost[0].at(now)) < 3 * SAME:
            if c.recent(self.lost[1]) < 12:         # the same again: only by what came since
                return False
        share, n = c.share(c.began)
        if c.faint(c.began) > 0.5:                      # a fade-out: next to nothing to go by
            return False
        return n >= 12 and share >= SHARE + 0.2 * np.clip((60 - n) / 45, 0, 1)      # room for luck when few

    def _stopped(self, on):
        """It is silent. Is that the song's own silence?"""
        since = self.ear.heard - self.quiet_s
        heard = [h == HEARD for t, _, h, _ in on.log if t > since]
        return self.quiet_s > 3 or (len(heard) >= 5 and np.mean(heard) < 0.4)

    def _bonus(self, c):
        """Score for what is known beyond the audio: that is few places to be right by chance."""
        b = 0.0
        if self._resumes(c):
            b = 12.0
        if self.info and self.info.playing and c.sid in self.hint and abs(c.rate - 1) < 0.01:
            b = max(b, 12.0 if self._as_player_says(c) else 6.0)
        return b

    def _resumes(self, c):
        return bool(self.paused and c.sid == self.paused[0] and abs(c.at(self.loud_since) - self.paused[3]) < 1.5)

    def _tidy(self, now):
        kept = [self.on] if self.on else []
        for c in sorted(self.claims, key=lambda c: -c.score):
            if (len(kept) < 12 and c not in kept and c.doubt < 20
                    and (now - c.born < 1 or c.log and c.log[-1][0] > now - 2 and c.score > 3)
                    and not any(c.sid == k.sid and abs(c.at(now) - k.at(now)) < SAME for k in kept)):
                kept.append(c)
        self.claims = kept


def _peak(s):
    """Score of a claim that became true somewhere along s: a sum that never goes below 0."""
    if not len(s):
        return 0.0
    c = np.concatenate(([0.0], np.cumsum(s)))
    return float(c[-1] - c.min())


def _lead(a, b):
    """How far claim a has pulled ahead of b on the same audio, since the best moment."""
    a, b = _common(a, b)
    ev = np.concatenate((a, b))
    s = _nats(P_HIT, ev[:, 1], ev[:, 2])
    s[len(a):] *= -1
    return _peak(s[np.argsort(ev[:, 0], kind="stable")])


def _fits_better(a, b, since, upto):
    """Two places in one song often sound nearly the same. What tells them apart are the
    peaks that only one of them expects: each one heard speaks for it, each one missing
    against it. How much better place a does than b; both are logs as arrays."""
    a, b = (c[(c[:, 0] > since - 2 * TOL) & (c[:, 0] <= upto + 2 * TOL)] for c in (a, b))
    same = (np.abs(a[:, None, 0] - b[:, 0]) < TOL) & (np.abs(a[:, None, 3] - b[:, 3]) <= 1)
    total = 0.0
    for c, alone, sign in ((a, ~same.any(1), 1), (b, ~same.any(0), -1)):
        c = c[alone & (c[:, 0] > since) & (c[:, 0] <= upto)]
        total += sign * ((c[:, 2] == HEARD).sum() - (c[:, 2] == MISSED).sum())
    return float(total)


def _common(a, b):
    """The logs of two claims as arrays, over the time both cover and one of them held."""
    since = min(a.began, b.began)
    a, b = a.table(), b.table()
    since = max(a[0, 0], b[0, 0], since) - TOL if len(a) and len(b) else np.inf
    return a[a[:, 0] >= since], b[b[:, 0] >= since]


def _nat(p, p0, heard):
    """Log likelihood ratio of a peak HEARD or MISSED, if it is with chance p against p0."""
    return log(p / p0) if heard else log((1 - p) / (1 - p0))


def _nats(p, p0, heard):
    """The same for arrays, where FAINT counts nothing."""
    return np.where(heard == HEARD, np.log(p / p0), np.log((1 - p) / (1 - p0))) * (heard != FAINT)
