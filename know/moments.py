"""What happens in a song that is known from end to end: its drops to a few milliseconds, its parts, its holes, its end.

Everything here looks at both sides of a moment. A drop is told from a kick after a pause by what the next seconds and
the last ones are like, by how the bar falls, and by the rest of the song. The judge (`Judge`) has learnt that from
drops marked by hand; `python -m know.teach` makes it anew.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

from choreo.songs.measure import MIDS, RATE
from choreo.songs.understand import attacks

WEIGHTS = Path(__file__).with_name("judge.npz")
SURE = -1.1                 # score from which a moment counts as a drop: finds 5 of 6, and in one song of six something that is none
APART_S = 8.0               # of two drops closer than this only the better one stays,
FILL_S, FILL = 2.5, 0.5     # but one that comes this soon after a fill as good, or nearly (score), is the real thing
AIR = 25.0                  # dB: more or less than this makes no difference
BANDS = ("sub", "low", "mid", "hi", "air", "all")


def _db(p):
    return 10 * np.log10(p + 1e-10)


class Song:
    """Loudness of a song by parts of the spectrum, ready for questions like: how loud from here to there?"""

    def __init__(self, d, grid=None):
        """d: what measure.py measured. grid: (times of the beats, the beat a bar begins with (mod 4) for each, how sure)"""
        self.fine = d["fine"]
        self.n = n = min(len(self.fine), len(d["kick"]))
        p = 10 ** (self.fine[:n] / 10)
        part = lambda lo, hi: p[:, (MIDS > lo) & (MIDS <= hi)].sum(1)          # noqa: E731
        b = {"sub": 10 ** (d["kick"][:n, 0] / 10), "low": part(0, 130), "mid": part(200, 2000), "hi": part(2000, 7000), "air": part(7000, 1e5)}
        b["all"] = b["mid"] + b["hi"] + b["air"] + 0.3 * b["low"]
        self.power = b
        self.sums = {k: np.r_[0, np.cumsum(v, dtype=np.float64)] for k, v in b.items()}
        self.top = {k: float(_db(np.quantile(uniform_filter1d(v, int(RATE)), 0.92))) for k, v in b.items()}      # when it is in full swing
        self.sound = np.vstack([np.zeros(p.shape[1]), np.cumsum(p, 0, dtype=np.float64)])
        self.attack = np.convolve(attacks(d)[:n], [0.25, 0.5, 0.25], "same")
        self.sharp = max(1e-6, float(np.quantile(self.attack, 0.99)))
        self.grid = grid if grid is not None and len(grid[0]) > 8 else None

    def _span(self, k, a, b):
        i = np.clip(k + int(a * RATE), 0, self.n - 1)
        return i, np.maximum(np.clip(k + int(b * RATE), 1, self.n), i + 1)

    def loud(self, band, k, a, b):
        """dB from a to b seconds after look k (an array)."""
        i, j = self._span(k, a, b)
        c = self.sums[band]
        return _db((c[j] - c[i]) / (j - i))

    def spectrum(self, k, a, b):
        i, j = self._span(k, a, b)
        return _db((self.sound[j] - self.sound[i]) / (j - i)[:, None])

    # ── where a drop could be ─────────────────────────────────────────
    def moments(self):
        """Looks at which bass or everything jumps up and stays: far more of them than drops."""
        if self.n < 8 * RATE:
            return np.zeros(0, int)
        k = np.arange(self.n)
        jump = lambda b, a, w: self.loud(b, k, a, w) - self.loud(b, k, -w, -0.02 - a)          # noqa: E731
        bass = np.minimum(np.maximum(jump("low", 0.02, 0.4), jump("sub", 0.0, 0.3)), AIR)
        everything = np.minimum(jump("all", 0.0, 0.4), 15)
        sharp = self.attack / self.sharp
        ok = ((bass > 5) | (everything > 6)) & (sharp > 0.2) & (k > 2 * RATE) & (k < self.n - 4 * RATE)
        ok &= self.loud("low", k, 0, 3) > self.top["low"] - 14
        v = np.where(ok, (bass + everything) * np.minimum(sharp, 1.2), 0)
        found = np.flatnonzero((v > 0) & (v == maximum_filter1d(v, int(0.16 * RATE))))
        found = list(found[(found > 9) & (found < self.n - 9)])
        if self.grid is not None:                       # and every bar line where something changes
            beats, first, _ = self.grid
            ones = np.rint(beats[(np.arange(len(beats)) - first) % 4 == 0] * RATE).astype(int)
            ones = ones[(ones > 4 * RATE) & (ones < self.n - 4 * RATE)]
            if len(ones):
                step = np.maximum(self.loud("low", ones, 0, 2) - self.loud("low", ones, -2, -0.03), self.loud("all", ones, 0, 2) - self.loud("all", ones, -2, -0.03))
                found += list(ones[step > 3])
        hill = np.hanning(19)[1:-1]
        exact = [q - 8 + int((self.attack[q - 8:q + 9] * hill).argmax()) for q in found]        # when the attack is steepest
        return np.unique(exact).astype(int)

    # ── what speaks for one ───────────────────────────────────────────
    def evidence(self, c) -> dict:
        """name -> a number for each look in c."""
        x, t = {}, c / RATE
        for b in BANDS:
            top = self.top[b]
            of = lambda a, e: self.loud(b, c, a, e)       # noqa: B023, E731
            x[b + "_step"] = np.clip(of(0.01, 0.4) - of(-0.4, -0.03), -15, 30)
            for s, most in ((2, 30), (7, 25), (13, 25)):
                x[f"{b}_step{s}"] = np.clip(of(0, s) - of(-s, -0.03), -15, most)
            x[b + "_after7"], x[b + "_after14"] = np.clip(of(0, 7) - top, -25, 6), np.clip(of(0, 14) - top, -25, 6)
            x[b + "_before2"], x[b + "_before7"] = np.clip(of(-2, -0.05) - top, -40, 6), np.clip(of(-7, -0.05) - top, -40, 6)
        for b in ("sub", "low", "all"):
            top = self.top[b]
            back = np.stack([self.loud(b, c - int(j * 0.25 * RATE), 0, 0.25) for j in range(1, 97)], 1)
            back[(c[:, None] - np.arange(1, 97) * 0.25 * RATE) < 0] = -99
            ref = self.loud(b, c, 0, 4)[:, None] - 6
            there = back > ref
            x[b + "_away"] = np.log2(np.where(there.any(1), there.argmax(1), 96) * 0.25 + 0.25)         # since when it is gone
            x[b + "_there8"], x[b + "_there24"] = there[:, :32].mean(1), there.mean(1)
            ahead = np.stack([self.loud(b, c + int(j * 0.25 * RATE), 0, 0.25) for j in range(64)], 1) > ref - 3
            x[b + "_stays8"], x[b + "_stays16"] = ahead[:, :32].mean(1), ahead.mean(1)
            # to the tenth of a second: a pick-up before the drop is not the drop
            now = np.clip(np.stack([self.loud(b, c + int(j * 0.1 * RATE), 0, 0.1) for j in range(5)], 1) - top, -40, 8)
            x[b + "_now"], x[b + "_next"], x[b + "_least"] = now[:, 0], now[:, :4].mean(1), now.min(1)
            near = np.clip(np.stack([self.loud(b, c + int(j * 0.1 * RATE), 0, 0.3) for j in range(-13, 14)], 1) - top, -40, 8)
            x[b + "_more"] = near[:, 15:].max(1) - near[:, 13]
            x[b + "_had"], x[b + "_had_near"] = near[:, :11].max(1) - near[:, 13], near[:, 6:11].max(1) - near[:, 13]
        for b in ("hi", "air"):
            x[b + "_climb"] = np.clip(self.loud(b, c, -2, -0.1) - self.loud(b, c, -9, -6), -10, 20)
        sums = np.r_[0, np.cumsum(self.attack)] / RATE / self.sharp
        busy = lambda a, b: (sums[np.clip(c + int(b * RATE), 0, self.n)] - sums[np.clip(c + int(a * RATE), 0, self.n)]) / (b - a)         # noqa: E731
        x["busy_before"], x["busier"], x["busy_after"] = busy(-4, 0), busy(-2, 0) - busy(-9, -5), busy(0, 6)
        x["attack"] = np.clip(self.attack[c] / self.sharp, 0, 2.5)
        x["attack_here"] = self.attack[c] / np.maximum(1e-6, maximum_filter1d(self.attack, int(16 * RATE))[c])
        d = np.clip(self.spectrum(c, 0, 6) - self.spectrum(c, -6, -0.05), -30, 30)
        x["new"] = np.abs(d - np.median(d, 1)[:, None]).mean(1)
        x["t"], x["left"], x["part"] = np.minimum(t, 120), np.minimum(self.n / RATE - t, 60), t / (self.n / RATE)
        big = np.maximum(x["low_step"], x["sub_step"]) + np.minimum(x["low_step7"], 15) + np.minimum(x["all_step2"], 10)
        x["big"], x["rank"] = big, big - np.sort(big)[-min(3, len(big))]
        x["alone"] = np.array([v - max((big[j] for j in np.flatnonzero(np.abs(c - k) < 8 * RATE) if c[j] != k), default=0) for k, v in zip(c, big)])
        x |= self._place(t, big)
        return x

    def _place(self, t, big):
        """How the moment sits on beats, bars and phrases."""
        if self.grid is None:
            return dict.fromkeys(("off_beat", "one", "sure", "phrase4", "phrase8", "beat"), np.zeros(len(t)))
        beats, first, sure = self.grid
        i = np.clip(np.searchsorted(beats, t), 1, len(beats) - 1)
        i = np.where(np.abs(beats[i] - t) < np.abs(beats[i - 1] - t), i, i - 1)
        period = float(np.median(np.diff(beats)))
        on = np.abs(t - beats[i]) < 0.09
        one = np.where(on, ((i - first[i]) % 4 == 0) * 1.0, -0.5)
        bar = (i - first[i]) // 4
        out = {"off_beat": np.minimum(np.abs(t - beats[i]), 0.5), "one": one, "sure": np.full(len(t), sure), "beat": np.full(len(t), period)}
        weight = np.clip(big + 3 * one - 10, 0, None) * (one > 0)
        for m in (4, 8):                                # which bars of eight do the big moments fall on in this song?
            v = np.bincount(bar % m, weight, m)
            out[f"phrase{m}"] = np.where(one > 0, v[bar % m] / max(v.max(), 1e-9), 0)
        return out


class Judge:
    """Many small decision trees (gradient boosting), each a list of [what, limit, if not above, if above, score]."""

    def __init__(self, names, trees, start):
        self.names, self.trees, self.start = list(names), trees, start

    @classmethod
    def load(cls, path=WEIGHTS):
        with np.load(path) as z:
            return cls([str(n) for n in z["names"]], z["trees"].astype(np.float64), float(z["start"]))

    def save(self, path=WEIGHTS):
        np.savez_compressed(path, names=np.array(self.names), trees=self.trees.astype(np.float32), start=self.start)

    def score(self, evidence) -> np.ndarray:
        """The higher, the more it is like a drop in the songs it learnt from."""
        x = np.stack([evidence[n] for n in self.names], 1)
        rows, total = np.arange(len(x)), np.full(len(x), self.start)
        for t in self.trees:
            i = np.zeros(len(x), int)
            while True:
                what = t[i, 0].astype(int)
                if (what < 0).all():
                    break
                i = np.where(what < 0, i, np.where(x[rows, np.maximum(what, 0)] <= t[i, 1], t[i, 2], t[i, 3]).astype(int))
            total += t[i, 4]
        return total


def choose(t, score, sure=SURE, apart=APART_S):
    """The best moments, none close to a better one. -> their numbers, in order of time"""
    out = []
    for i in np.argsort(-score):
        if score[i] <= sure:
            break
        if all(abs(t[i] - t[j]) > apart for j in out):
            out.append(int(i))
    later = lambda i: [j for j in np.flatnonzero((t > t[i] + 0.08) & (t < t[i] + FILL_S)) if score[j] > max(sure, score[i] - FILL)]        # noqa: E731
    out = {int(max(later(i), key=lambda j: score[j], default=i)) for i in out}
    return sorted(out, key=lambda i: t[i])
