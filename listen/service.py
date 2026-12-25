"""The listening engine as the show uses it: feed it audio, ask it what is going on.

Hits, levels and sections run right here in the caller's thread (they are cheap and
must be quick). Beats and song recognition each run in their own process.
Everything returned is on the time.perf_counter() clock.
"""
from __future__ import annotations

import dataclasses
from collections import deque

import numpy as np

from .hits import HitDetector
from .levels import LevelMeter
from .sections import SectionTracker
from .types import HOP, SR, Grid, Song
from .worker import Worker

GAP_S = 0.1             # no audio for this long: the player stopped sending
DRIFT = 2e-4            # sound card clocks are within 0.02 % of the PC's
STALE_S = 3.0           # a listener silent for longer than this has no opinion


class Clock:
    """Maps audio time (samples counted) to perf_counter. Blocks arrive late by a
    varying amount but never early, so the earliest arrivals tell the truth."""

    def __init__(self):
        self.t = 0.0            # audio time at the end of the newest block
        self.offset = None

    def block(self, now, n=HOP):
        self.t += n / SR
        late = now - self.t
        self.offset = late if self.offset is None else min(late, self.offset + DRIFT * n / SR)
        return self.t

    def missing(self, now):
        """Seconds of audio that should have come by now and did not."""
        return 0.0 if self.offset is None else now - (self.t + self.offset)

    def skip(self, now):
        self.offset = None if self.offset is None else now - self.t


class Listener:
    def __init__(self, song_db=None, on_restart=None):
        self.clock = Clock()
        self.hits, self.meter, self.sections = HitDetector(), LevelMeter(), SectionTracker()
        self._grid = self._song = None          # (value, audio time it was heard at)
        self.recent = deque(maxlen=64)          # latest hits, for whoever polls slower
        self.beats = Worker(["beats"], self._on_grid)
        self.songs = Worker(["song", str(song_db)], self._on_song) if song_db else None

    def start(self):
        for w in (self.beats, self.songs):
            if w is not None:
                w.start()

    def stop(self):
        for w in (self.beats, self.songs):
            if w is not None:
                w.stop()

    def _on_grid(self, g):
        self._grid = (g, self.clock.t)

    def _on_song(self, s):
        self._song = (s, self.clock.t)

    # ── feeding ───────────────────────────────────────────────────────
    def push(self, x, now):
        """One block of audio that arrived at `now`. Returns the hits in it."""
        t = self.clock.block(now, len(x))
        self.beats.send(x, t)
        if self.songs is not None:
            self.songs.send(x, t)
        self.meter.push(x, t)
        self.sections.push(x, t, self._heard(self._grid, Grid()))
        found = [dataclasses.replace(h, t=h.t + self.clock.offset) for h in self.hits.push(x, t)]
        self.recent.extend(found)
        return found

    def silence_due(self, now):
        """Blocks of silence to push because Windows sends nothing while nothing plays."""
        gap = self.clock.missing(now)
        if gap < GAP_S:
            return 0
        if gap > 5.0:                           # the PC slept, or the device was reopened
            self.clock.skip(now)
            return 1
        return int((gap - GAP_S / 2) * SR / HOP)

    # ── asking (any thread) ───────────────────────────────────────────
    def _heard(self, pair, none):
        if pair is None or self.clock.t - pair[1] > STALE_S:
            return none
        return pair[0]

    @property
    def beats_alive(self):
        return self.beats.ready and self._grid is not None and self.clock.t - self._grid[1] <= STALE_S

    def grid(self):
        g = self._heard(self._grid, Grid())
        return dataclasses.replace(g, t=g.t + (self.clock.offset or 0.0)) if g.period > 0 else g

    def song(self):
        if self.songs is None or not self.songs.ready or self._song is None:
            return Song()
        s, off = self._song[0], self.clock.offset or 0.0
        return dataclasses.replace(s, t=s.t + off, confirmed_t=s.confirmed_t + off if s.confirmed_t >= 0 else -1.0)

    def section(self):
        s, off = self.sections.section, self.clock.offset or 0.0
        return dataclasses.replace(s, since=s.since + off, drop_t=s.drop_t + off if s.drop_t >= 0 else -1.0)

    @property
    def levels(self):
        return self.meter.levels

    def tap(self, now):
        if self.clock.offset is not None:
            self.beats.call("tap", now - self.clock.offset)

    def relock(self):
        if self.songs is not None and self.songs.ready:
            self.songs.call("relock")
            return True
        return False
