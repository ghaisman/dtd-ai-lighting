"""The sound of the last minutes, in memory only: what a song is learned from when it has ended."""
from __future__ import annotations

import numpy as np

from listen.types import SR

from . import trace

LOOKS_S = 10.0              # of which the looks are kept


class Tape:
    """Time is the listener's: seconds of sound since the program started."""

    def __init__(self):
        self.blocks, self.starts = [], []       # whole numbers of 16 bit: half the memory
        self.start = self.end = None            # time of the first and after the last sample kept
        self.db = np.zeros((0, trace.BANDS), np.float32)        # the latest looks ...
        self.next = 0                           # ... and the number of the one to come: look i is around sample i * STEP
        self.zero = 0.0                         # the time of sample 0

    def add(self, x, t):
        """x: int16 that ended at time t."""
        begin = t - len(x) / SR
        if self.end is None or abs(begin - self.end) > 0.02:        # the first, or some got lost
            self.clear()
            self.start = self.zero = begin
            self.next, self.n = 1, 0
            self.db = self.db[:0]
        self.blocks.append(x)
        self.starts.append(self.n)
        self.n += len(x)
        self.end = self.zero + self.n / SR

    def clear(self):
        self.blocks, self.starts = [], []

    def cut(self, t):
        """Forgets what was before."""
        k = 0
        while k < len(self.blocks) - 1 and self.zero + self.starts[k + 1] / SR <= t:
            k += 1
        if k:
            del self.blocks[:k], self.starts[:k]
            self.start = self.zero + self.starts[0] / SR

    def get(self, a, b):
        """The sound between two times, as much as there is of it, and when it begins."""
        if not self.blocks:
            return np.zeros(0, np.int16), a
        i, j = (int(round((t - self.zero) * SR)) for t in (a, b))
        i, j = max(i, self.starts[0]), min(j, self.n)
        if j <= i:
            return np.zeros(0, np.int16), a
        u = int(np.searchsorted(self.starts, i, "right")) - 1
        v = int(np.searchsorted(self.starts, j, "left"))
        x = np.concatenate(self.blocks[u:v])
        return x[i - self.starts[u]:j - self.starts[u]], self.zero + i / SR

    def listen(self):
        """Takes the looks (trace.py) of what is new."""
        if self.end is None:
            return
        last = (self.n - 512) // trace.STEP
        if last <= self.next:
            return
        begin = max(self.next - 2, 0)
        x, at = self.get(self.zero + begin * trace.STEP / SR, self.end)
        if abs(at - (self.zero + begin * trace.STEP / SR)) > 1e-3:  # the program stalled: start afresh
            self.next, self.db = last, self.db[:0]
            return
        got = trace.look(x.astype(np.float32) / 32768)[self.next - begin:last - begin]
        self.db = np.concatenate([self.db, got])[-int(LOOKS_S * trace.FPS):]
        self.next += len(got)

    def looks(self, since, seconds):
        """(the looks of the last so many seconds, but none before `since`; the time of the first one)"""
        n = len(self.db)
        first = self.zero + (self.next - n) * trace.STEP / SR
        k = max(0, int(np.ceil((since - first) * trace.FPS)), n - int(seconds * trace.FPS))
        return self.db[k:], first + k * trace.STEP / SR
