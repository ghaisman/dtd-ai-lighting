"""How a recording goes in a few numbers, 100 times a second, and where in it a few heard seconds belong.

Two plays of one recording are the same down to the noise, so the way eight parts of its spectrum jump up fits at one
place only, to about a millisecond, and doesn't fit at all in another song. That is how we know the exact place where the
music app is off by up to a second, and how we notice that something else plays than we think.
"""
from __future__ import annotations

import numpy as np

from choreo.songs.measure import EDGES, FINE, MIDS, SR, _bank, _db, _power

STEP = 2 * FINE                             # samples between two looks
FPS = SR / STEP
UP = np.flatnonzero(MIDS > 200)             # below that measure.py looks long and vague; the kick has a quick look of its own
CUT = [0, 4, 8, 12, 16, 19]                 # the 22 bands above, in six parts
FLOOR = -70.0                               # dB below the loudest: silence, nothing to compare
BANK = np.vstack([_bank(1024, np.array([0, 60, 150.])), _bank(1024, EDGES)[UP]])
BANDS = 1 + len(CUT)


def look(x) -> np.ndarray:
    """[looks, 7] dB. x: one channel, 44.1 kHz; look i is around sample i * STEP."""
    p = _power(np.asarray(x, np.float32), 1024, STEP, BANK)
    return _parts(p[:, :1], p[:, 1:])


def of(d) -> np.ndarray:
    """The same from what measure.py has measured."""
    n = min(len(d["fine"]), len(d["kick"]))
    return _parts(10 ** (d["kick"][:n:2] / 10), 10 ** (d["fine"][:n:2, UP] / 10))


def _parts(kick, fine):
    return _db(np.hstack([kick, np.add.reduceat(fine, CUT, 1)])).astype(np.float32)


def pack(db) -> np.ndarray:
    """To bytes, half a dB each."""
    return np.clip((db + 110) * 2, 0, 255).astype(np.uint8)


def unpack(b) -> np.ndarray:
    return b.astype(np.float32) / 2 - 110


def jumps(db, top=None):
    """What is compared: how much each part got louder within 20 ms."""
    top = db.max() if top is None else top
    db = np.maximum(db, top + FLOOR)
    j = np.zeros_like(db)
    j[2:] = np.clip(db[2:] - db[:-2], 0, 24)
    return j


class Finder:
    """One song, ready to be found in."""

    def __init__(self, db, heard=None):
        """db: its looks. heard: [[from, to], ...] seconds that are known; None: all."""
        self.j = jumps(db, float(np.quantile(db, 0.999)))
        self.known = np.zeros(len(db), bool)
        for a, b in heard if heard is not None else [[0, len(db) / FPS]]:
            self.known[max(0, int(a * FPS)):int(b * FPS) + 1] = True

    def place(self, db, at, reach, rate=1.0, near=0.0):
        """db: looks of the last seconds. at: seconds in the song where the first of them should be. reach: how far off
        that may be. near: of places that fit as well (loops!), take one about this close to `at`. -> (seconds in the song of the first look, fit 0..1, fit of the best other place), None: can't tell."""
        q = jumps(db)
        n = len(q)
        lo = int(np.floor((at - reach) * FPS)) - 2
        m = int(np.ceil(n * rate + 2 * reach * FPS)) + 6
        i = np.arange(m) + lo
        ok = (i >= 0) & (i < len(self.j))
        ok[ok] = self.known[i[ok]]
        s = np.zeros((m, q.shape[1]), np.float32)
        s[ok] = self.j[i[ok]]
        if rate != 1.0:                                 # the known song as fast as it is played
            k = np.arange(int(m / rate)) * rate
            s = np.stack([np.interp(k, np.arange(m), s[:, b]) for b in range(s.shape[1])], 1)
            ok = np.interp(k, np.arange(m), ok) > 0.5
        lags = len(s) - n + 1
        if lags < 3 or n < 2 * FPS:
            return None
        size = 1 << int(np.ceil(np.log2(len(s) + n)))
        one = np.r_[0, np.cumsum(ok)]
        share = (one[n:] - one[:-n])[:lags] / n         # how much of it lies where the song is known
        w = 1 / (q.std(0) + 0.7)                        # a part of the spectrum that never stops jumping says little
        q = q * w
        s = s * w
        cross = np.fft.irfft(np.fft.rfft(s, size, axis=0) * np.conj(np.fft.rfft(q, size, axis=0)), size, axis=0)[:lags].sum(1)
        c1, c2 = np.vstack([np.zeros(s.shape[1]), np.cumsum(s, 0)]), np.r_[0, np.cumsum((s * s).sum(1))]
        sums, squares = (c1[n:] - c1[:-n])[:lags], (c2[n:] - c2[:-n])[:lags]
        mine = (q * q).sum() - (q.sum(0) ** 2).sum() / n
        theirs = squares - (sums ** 2).sum(1) / n
        if mine < 20:                                   # next to nothing happens
            return None
        total = (cross - sums @ q.sum(0) / n) / np.sqrt(mine * np.maximum(theirs, 0.3 * mine))
        total = np.where(share > 0.6, total, -1)
        way = (np.arange(lags) * rate + lo) / FPS - at
        liking = 0.92 + 0.08 * np.exp(-0.5 * (way / near) ** 2) if near else 1.0
        best = int((total * liking).argmax())
        if total[best] <= 0:
            return None
        far = np.abs(np.arange(lags) - best) > 6
        other = float(total[far].max(initial=0))
        part = 0.0
        if 0 < best < lags - 1:
            a, b, c = total[best - 1:best + 2]
            part = 0.5 * (a - c) / min(a - 2 * b + c, -1e-6)
        return (lo + (best + np.clip(part, -0.5, 0.5)) * rate) / FPS, float(total[best]), other
