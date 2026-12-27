"""Where in a known song are we? Guesses come from the music app or from the song tracker; the sound itself decides."""
from __future__ import annotations

LONG_S = 8.0            # so much sound is compared
SHORT_S = 3.0           # with less nothing is believed
NOW_S = 2.1             # and so little is looked at to notice that it doesn't fit any more
FITS = 0.55             # how well the same recording fits, at least, with LONG_S; and with less, when chance has more to say:
FITS_SHORT = 0.7
GONE = 0.45             # and it doesn't when it fits less than this: the same recording fits 0.6 or better, 99 of 100 other songs 0.4 at most.
GONE_MIXED = 0.3        # From a mixer another song may play along
REACH_S = 2.0           # how wrong the music app may be
HOLD_S = 12.0           # so long we go on while there is too little to compare: a pause in the song, a mix over it
SMOOTH = 0.25


class Placer:
    """Follows one song. Times are the listener's, places are seconds in the song."""

    def __init__(self):
        self.song = None
        self.drop()

    def drop(self):
        """We don't know where we are."""
        self.t = self.at = 0.0
        self.rate, self.placed = 1.0, False
        self.fit, self.good, self.bad, self.other = 0.0, 0.0, 0, []

    def follow(self, song):
        if song is not self.song:
            if self.song is not None:
                self.song.rest()
            self.song = song
            self.drop()

    def where(self, t):
        return self.at + self.rate * (t - self.t)

    def step(self, tape, since, guess=None, rate=1.0, near=0.3, reach=REACH_S, by_ear=False, proven=False):
        """since: from when on the sound is all of one piece. guess: a function, time -> place, or None. near: how wrong it
        usually is. by_ear: no app says what plays. proven: the song tracker hears this very place right now. -> is the place known?"""
        if self.song is None or tape.end is None:
            return False
        now = tape.end
        try:
            finder = self.song.finder()
        except Exception:  # noqa: BLE001 - its file is gone or broken
            return False
        if self.placed:
            return self._check(finder, tape, since, now, rate, guess, reach, by_ear, proven)
        if guess is None:
            return False
        db, t = tape.looks(since, LONG_S)
        have = len(db) / 100
        if have < SHORT_S:
            return False
        got = finder.place(db, guess(t), reach, rate, near)
        if got is None or got[1] < FITS_SHORT - (FITS_SHORT - FITS) * min(1.0, (have - SHORT_S) / (LONG_S - SHORT_S)):
            self.fit = got[1] if got else 0.0
            return False
        self.t, self.at, self.rate, self.placed = t, got[0], rate, True
        self.fit, self.good, self.bad, self.other = got[1], now, 0, []
        return True

    def _check(self, finder, tape, since, now, rate, guess, reach, by_ear, proven):
        self.at, self.t, self.rate = self.where(now), now, rate
        # quick to notice that it doesn't fit any more
        db, t = tape.looks(since, NOW_S)
        got = finder.place(db, self.where(t), 0.06, rate) if len(db) / 100 > NOW_S - 0.05 else None
        if got:
            self.fit = got[1]
            if got[1] < (GONE_MIXED if by_ear else GONE) and not proven:
                self.bad += 1
                if self.bad >= 2:
                    self.drop()
                    return False
            else:
                self.bad = 0
                self.good = now
                if got[1] > FITS:
                    off = got[0] - self.where(t)
                    self.at += SMOOTH * off if abs(off) < 0.03 else 0.0
        elif now - self.good > HOLD_S:
            self.drop()
            return False
        # and now and then: would it fit better elsewhere? Loops sound alike, so it has to say so three times
        db, t = tape.looks(since, LONG_S)
        if len(db) / 100 > LONG_S - 0.5 and guess is not None:
            got = finder.place(db, self.where(t), reach, rate, near=0.05)
            if got and got[1] > FITS:
                off = got[0] - self.where(t)
                if abs(off) > 0.03:
                    self.other = [o for o in self.other if abs(o - off) < 0.02] + [off]
                    if len(self.other) >= 3:
                        self.at += off
                        self.other = []
                else:
                    self.other = []
        return True
