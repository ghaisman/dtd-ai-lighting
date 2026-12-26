"""How loud bass, mids and highs are right now, each against its own recent range.

A volume knob moves all frequencies by the same amount at once and music almost never
does, so that is how a volume change is recognised and followed within a second.
Hiss and hum give themselves away by not moving at all.
"""
from __future__ import annotations

import numpy as np

from .types import HOP, SR, Levels

DT = HOP / SR
SIZE = 2048
FREQ = np.fft.rfftfreq(SIZE, 1 / SR)
WIN = np.concatenate([np.hanning(2 * 1536)[:1536], np.hanning(2 * 512)[512:]]).astype(np.float32)
WIN /= WIN.sum() / 2                                  # a full-scale sine reads about 0 dB
EDGES = np.array([25, 60, 100, 150, 220, 330, 500, 750, 1100, 1700, 2600, 4000, 5500, 7500, 10000, 13000, 16000])
FINE = np.searchsorted(FREQ, EDGES)
GROUP = np.array([0, 3, 11])                          # where bass, mid and high start in FINE
HEARD = np.array([0.25, 1.0, 2.0])                    # rough weight of each in perceived loudness

HISTORY = int(10 / DT)
SHAPE = int(5 / DT)
NOW = int(0.7 / DT)
RELEASE = np.array([0.11, 0.11, 0.08, 0.35])          # seconds: bass, mid, high, loudness
FLOOR_DB = -75.0                                      # nothing is this quiet but silence


def db_of(power):
    return 10 * np.log10(power + 1e-10)


def fine_bands(x):
    """Power in 16 bands of the newest SIZE samples, most of it from the last 30 ms."""
    s = np.fft.rfft(x * WIN)
    return np.add.reduceat(s.real ** 2 + s.imag ** 2, FINE)[:-1]


class Ring:
    """The newest `size` rows of something."""

    def __init__(self, size, width, fill):
        self.rows, self.n = np.full((size, width), fill, float), 0

    def add(self, row):
        self.rows[self.n % len(self.rows)] = row
        self.n += 1

    def last(self, count, skip=0):
        """Row numbers of up to `count` rows, newest first, leaving out the `skip` newest."""
        have = min(self.n, len(self.rows))
        return (self.n - 1 - np.arange(min(skip, have), min(skip + count, have))) % len(self.rows)


def volume_step(shape):
    """dB by which somebody just turned the volume, 0 if nobody did: the last 0.7 s has
    the spectrum of the seconds before it, only louder or quieter. `shape` is a Ring of
    fine_bands; its older rows are moved to the new volume."""
    now, before = shape.rows[shape.last(NOW)], shape.rows[shape.last(SHAPE, NOW + 5)]
    if len(before) < NOW or db_of(now.sum(1).mean()) < FLOOR_DB + 5:
        return 0.0
    power = before.sum(1)
    before = before[power > power.max() / 300]                       # a pause says nothing about the volume
    if len(before) < NOW:
        return 0.0
    before = db_of(before.mean(0))
    change = db_of(now.mean(0)) - before
    step = float(np.median(change))
    halves = [np.median(db_of(h.mean(0)) - before) for h in (now[:NOW // 2], now[NOW // 2:])]
    if abs(step) < 8 or np.percentile(np.abs(change - step), 80) > 4 or abs(halves[0] - halves[1]) > 4:
        return 0.0
    shape.rows[shape.last(len(shape.rows), NOW)] *= 10 ** (step / 10)
    return step


class LevelMeter:
    def __init__(self):
        self.levels = Levels()
        self.x = np.zeros(SIZE, np.float32)
        self.past = Ring(HISTORY, 4, -100.0)          # dB of bass, mid, high, loudness
        self.shape = Ring(SHAPE, len(EDGES) - 1, 0.0)
        self.top, self.low = np.full(4, -100.0), np.full(4, -100.0)
        self.best = np.full(4, -100.0)                # tops of the last minutes
        self.goal = self.top.copy()                   # where `top` settles
        self.noise = np.full(4, -100.0)
        self.out = np.zeros(4)
        self.quiet = True                             # only hiss, hum or nothing
        self.passages = []                            # loudness every half second, last 3 minutes
        self.energy = 0.0

    def push(self, x, t):
        self.x[:-HOP] = self.x[HOP:]
        self.x[-HOP:] = x
        fine = fine_bands(self.x)
        db = self._bands(fine)
        self.past.add(db)
        self.shape.add(fine)
        if self.past.n % 8 == 0:
            self._look_back()
        if self.past.n % 43 == 0:
            self._passage()

        louder = db > self.top
        self.top += np.where(louder, 0.2, DT / 2.0) * (np.where(louder, db, self.goal) - self.top)
        if self.quiet and (db > np.maximum(self.noise + 8, FLOOR_DB)).any():
            self.quiet = False
        span = np.clip(self.top - self.low, 14, 30)
        v = np.clip(1 + (db - self.top) / span, 0, 1) ** 1.4
        v[(db < self.noise + 5) | (db < FLOOR_DB)] = 0
        if self.quiet:
            v[:] = 0
        k = np.where(v > self.out, [0.8, 0.8, 0.8, 0.25], 1 - np.exp(-DT / RELEASE))
        self.out += k * (v - self.out)
        self.out[self.out < 0.004] = 0
        self.levels = Levels(*(float(o) for o in self.out), 0.0 if self.quiet else self.energy, self.quiet)

    @staticmethod
    def _bands(fine):
        three = np.add.reduceat(fine, GROUP)
        return db_of(np.append(three, three @ HEARD))

    def _look_back(self):
        self._silence(self.shape.rows[self.shape.last(NOW)])
        step = 0.0 if self.quiet else volume_step(self.shape)
        if step:
            self.past.rows[self.past.last(HISTORY, NOW)] += step
            self.passages = [p + step for p in self.passages]
            self.best = self.best + step if step < 0 else np.full(4, -100.0)
        past = self.past.rows[self.past.last(HISTORY)]
        loud = past[past[:, 3] > max(FLOOR_DB, self.noise[3] + 5)]
        if len(loud) > 20:
            self.low, self.goal = np.percentile(loud, (10, 96), axis=0)
            self.best = np.maximum(self.best - 0.15 * 8 * DT, self.goal)
            self.goal = np.maximum(self.goal, self.best - 14)
        if step:
            self.top = self.goal.copy()

    def _silence(self, now):
        """now: fine bands of the last 0.7 s, newest first. Hiss and hum stay put; far below
        the music 0.7 s of that is proof enough, otherwise it takes four seconds."""
        if len(now) < NOW:
            return
        level = db_of(now.sum(1).mean())
        far_below = level < self.best[3] - 28 or self.best[3] < FLOOR_DB
        rows = now if far_below else self.shape.rows[self.shape.last(int(4 / DT))]
        if level < FLOOR_DB or (level < -42 and self._steady(rows)):
            self.quiet = True
            self.noise = self._bands(now.mean(0))

    @staticmethod
    def _steady(rows):
        n = len(rows) // 12                                          # stretches of 0.14 s
        parts = db_of(rows[:12 * n].reshape(n, 12, -1).mean(1))
        return np.percentile(parts.std(0), 60) < 0.9

    def _passage(self):
        """Loudness of the last two seconds against everything in the last three minutes."""
        if self.quiet:
            return
        p = db_of(np.mean(10 ** (self.past.rows[self.past.last(int(2 / DT)), 3] / 10)))
        self.passages = (self.passages + [float(p)])[-360:]
        lo, hi = np.percentile(self.passages, (5, 95))
        self.energy = float(np.clip((p - min(lo, hi - 10)) / max(10.0, hi - lo), 0, 1))
