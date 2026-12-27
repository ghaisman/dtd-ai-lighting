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
from .player import PlayerWatcher
from .sections import SectionTracker
from .types import HOP, SR, Grid, PlayerInfo, Song
from .worker import Worker

GAP_S = 0.1             # no audio for this long: the player stopped sending
LOST_S = 0.015          # every recent block later than usual by this: audio went missing
LOOK = SR // 2 // HOP   # how many blocks that is judged by
SLEPT_S = 3.0           # a hole longer than this is not worth filling
DRIFT = 2e-4            # sound card clocks are within 0.02 % of the PC's
STALE_S = 3.0           # a listener silent for longer than this has no opinion


class Clock:
    """Maps audio time (samples counted) to perf_counter. Blocks arrive late by a
    varying amount but never early, so the earliest arrivals tell the truth.

    Audio that never arrives (a stall, a glitch, a paused player) would leave audio
    time behind for good and the lights early; `stopped` and `lost` say what to make up."""

    def __init__(self):
        self.t = 0.0            # audio time at the end of the newest block
        self.offset = None
        self.lates = deque(maxlen=LOOK)

    def block(self, now, n=HOP):
        self.t += n / SR
        late = now - self.t
        self.lates.append(late)
        self.offset = late if self.offset is None else min(late, self.offset + DRIFT * n / SR)
        return self.t

    def stopped(self, now):
        """Seconds of audio to make up because nothing has come for a while."""
        gap = 0.0 if self.offset is None else now - (self.t + self.offset)
        return gap - GAP_S / 2 if gap > GAP_S else 0.0          # leave room for a late block

    def lost(self):
        """Seconds of audio to make up because it plays on, but a piece never came."""
        gap = min(self.lates) - self.offset if len(self.lates) == LOOK else 0.0
        return gap if gap > LOST_S else 0.0

    def fill(self, n=HOP):
        """Silence put in for missing audio."""
        self.t += n / SR
        self.lates.clear()
        return self.t

    def skip(self, now):
        self.offset = None if self.offset is None else now - self.t
        self.lates.clear()


class Listener:
    def __init__(self, song_db=None, on_restart=None):
        self.clock = Clock()
        self.hits, self.meter, self.sections = HitDetector(), LevelMeter(), SectionTracker()
        self._grid = self._song = None          # (value, audio time it was heard at)
        self._key = ""                          # the last song recognised
        self._track = None                      # the last track a player reported
        self.player = None                      # the latest PlayerInfo, t in time.perf_counter()
        self._fill = 0                          # blocks of made-up silence about to come
        self.recent = deque(maxlen=64)          # latest hits, for whoever polls slower
        self.beats = Worker(["beats"], self._on_grid)
        self.songs = Worker(["song", str(song_db)], self._on_song) if song_db else None
        self.know = None                        # know.knower.Knower, if songs are learned while they play
        self.watcher = None                     # tells what players say, when the song process doesn't

    def attach(self, know):
        """Before start(). know: gets all sound and news, and its songs are recognised by ear."""
        self.know = know
        if self.songs is not None:
            self.songs.args.append(str(know.book.folder))

    def relearn(self, told=False):
        """The songs that know/ has learned have changed. told: a music app says what plays."""
        if self.songs is not None:
            self.songs.call("relearn")
        elif not told and self.know is not None and self.watcher is not None:       # until now nobody had to recognise songs by ear
            songs = Worker(["song", "", str(self.know.book.folder), "told"], self._on_song)
            songs.start()
            self.songs = songs

    def start(self):
        if self.songs is None:                  # else that process passes on what players say
            self.watcher = PlayerWatcher(self._on_player)
            self.watcher.start()
        if self.know is not None:
            self.know.start()
        for w in (self.beats, self.songs):
            if w is not None:
                w.start()

    def stop(self):
        if self.know is not None:
            self.know.stop()
        for w in (self.beats, self.songs):
            if w is not None:
                w.stop()

    def _on_grid(self, g):
        self._grid = (g, self.clock.t)

    def _on_player(self, info):
        """From a watcher of our own."""
        self._on_song(info)
        if self.songs is not None and self.clock.offset is not None:
            self.songs.call("player", dataclasses.replace(info, t=info.t - self.clock.offset))

    def _on_song(self, s):
        """From the song process: the song, or what a player says."""
        if isinstance(s, PlayerInfo):
            self.player = s
            if self.know is not None:
                self.know.player(s)
            track = s.app, s.title, s.artist
            if s.playing and s.title and track != self._track:
                if self._track:
                    self.beats.call("next_song")
                self._track = track
            return
        self._song = (s, self.clock.t)
        if s.key and s.key != self._key:
            if self._key and self._heard(self._grid, Grid()).source == "tap":
                self.beats.call("reset")        # that beat was tapped for another song
            self._key = s.key

    # ── feeding ───────────────────────────────────────────────────────
    def push(self, x, now):
        """One block of audio that arrived at `now`. Returns the hits in it."""
        if self._fill:
            self._fill -= 1
            t = self.clock.fill(len(x))
        else:
            t = self.clock.block(now, len(x))
        if self.know is not None:
            self.know.sound(x, t)
        self.beats.send(x, t)
        if self.songs is not None:
            self.songs.send(x, t)
        self.meter.push(x, t)
        self.sections.push(x, t, self._heard(self._grid, Grid()))
        found = [dataclasses.replace(h, t=h.t + self.clock.offset) for h in self.hits.push(x, t)]
        self.recent.extend(found)
        return found

    def silence_due(self, now, playing):
        """Blocks of silence to push now, in place of audio that is missing. playing = we
        just had a block and no more are waiting; False = none came for a moment, as
        Windows sends nothing while nothing plays."""
        gap = self.clock.lost() if playing else self.clock.stopped(now)
        if gap > SLEPT_S:                       # the PC slept, or the device was reopened
            self.clock.skip(now)
            gap = HOP / SR
        self._fill = round(gap * SR / HOP)
        return self._fill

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
        if self.songs is None or not self.songs.ready:
            self._song = None                   # a restarted process starts from nothing
        s, off = self._heard(self._song, Song()), self.clock.offset or 0.0
        if not s.key:
            return s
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
