"""Knows whether the track is running, broken down, building up or dropping.

A drop is the moment the bass comes back harder than anything in the last seconds,
after it has been away for a while. Everything is measured against the same track's
own recent past, so there is nothing to set per genre. When in doubt it is no drop:
the strobes are kept for real ones.
"""
from __future__ import annotations

import numpy as np

from .levels import EDGES, FLOOR_DB, SIZE, Ring, db_of, fine_bands, volume_step
from .types import HOP, SR, Section

DT = HOP / SR
BANDS = np.array([0, 3, 6, 11])         # where low, low mid, mid and high start in the fine bands
UPPER = np.array([8, 10, 12, 14])        # 1.1, 2.6, 5.5 and 10 kHz: where risers show
HEARD = np.array([0.25, 1.0, 1.0, 2.0])
BLOCK = 6                               # pushes averaged for one reading, 70 ms
LOW, LOW_MID, MID, HIGH, ALL = range(5)

LATELY_S, BEFORE_S = 4.5, 10.0          # a drop's bass tops everything in the first of these
JUMP_DB, RISE_DB = 5.0, 12.0            # by the first, and nearly everything in the second by the other
MUSIC_S = 8.0                           # music needed before anything but "steady" makes sense
GONE_DB = 8.0                           # bass this far below its usual peaks counts as away
DROP_S = 8.0                            # how long "drop" is shown
AGAIN_S = 12.0                          # no two drops closer than this
FADE_S = 1.2                            # bass gone again this soon: that was no drop


class SectionTracker:
    def __init__(self):
        self.section = Section()
        self.x = np.zeros(SIZE, np.float32)
        self.shape = Ring(int(8.5 / DT), len(EDGES) - 1, 0.0)
        self.power = Ring(BLOCK, 5, 0.0)
        self.read = Ring(int(11 / DT), 5, -100.0)       # 70 ms levels in dB
        self.peaks = Ring(90, 5, -100.0)                # loudest reading of each second
        self.usual = np.full(5, -100.0)                 # what those normally are in this track
        self.best = np.full(5, -100.0)                  # the highest `usual` got, forgotten over minutes
        self.attacks = Ring(int(10 / DT), 1, 0.0)       # 1 where something struck in mids or highs
        self.music = 0.0                                # seconds of music since the last silence
        self.quiet = 9.0                                # seconds of silence just now
        self.bass_t = 0.0                               # when bass was last there
        self.pickup = None                              # reading number where bass came in off the beat
        self.step_t = 0.0                               # when it last got louder at once
        self.lift = 0.0                                 # smoothed dB of climbing, see _rising

    def push(self, x, t, grid):
        self.x[:-HOP] = self.x[HOP:]
        self.x[-HOP:] = x
        self.feed(fine_bands(self.x), t, grid)

    def feed(self, fine, t, grid):
        self.shape.add(fine)
        four = np.add.reduceat(fine, BANDS)
        self.power.add(np.append(four, four @ HEARD))
        now = db_of(self.power.rows.mean(0))
        self.read.add(now)
        self._listen(now)
        if self.read.n % 8 == 0:
            self._volume()
            self._slow(t)
        self._drop(now, t, grid)

    def _listen(self, now):
        if now[ALL] < max(FLOOR_DB, self.usual[ALL] - 45):
            self.quiet += DT
            if self.quiet > 2.5:
                self.music = 0.0
        else:
            self.quiet = 0.0
            self.music += DT
        n = self.read.n
        before = self.read.rows[(n - 5) % len(self.read.rows)]
        struck = max(now[MID] - before[MID], now[HIGH] - before[HIGH]) > 3
        self.attacks.add([struck and not self.attacks.rows[self.attacks.last(4)].any()])
        if n % 86 == 0 and self.quiet == 0:
            self.peaks.add(self.read.rows[self.read.last(86)].max(0))
            self.usual = np.percentile(self.peaks.rows[self.peaks.last(90)], 75, axis=0)
            self.best = np.maximum(self.best - 0.03, self.usual)

    def _volume(self):
        step = volume_step(self.shape)
        if step:
            self.read.rows[self.read.last(len(self.read.rows), 60)] += step
            self.peaks.rows += step
            self.usual, self.best = self.usual + step, self.best + step

    # ── drops ─────────────────────────────────────────────────────────
    def _drop(self, now, t, grid):
        s = self.section
        if now[LOW] < self.usual[LOW] - 5 or (now[[LOW, ALL]] < self.best[[LOW, ALL]] - 9).any() or self.music < MUSIC_S \
                or (s.drop_t >= 0 and t - s.drop_t < AGAIN_S):
            return
        skip = 9 if self.pickup is None else min(self.read.n - self.pickup + 9, 200)
        jump = now - self.read.rows[self.read.last(int(LATELY_S / DT), skip)].max(0)
        alike = jump[LOW] - jump[ALL] < 4.5 or now[ALL] > self.usual[ALL] + 9      # all got louder: volume, or play pressed
        if jump[LOW] < JUMP_DB or alike:
            self.pickup = None
            return
        rise = now[LOW] - np.percentile(self.read.rows[self.read.last(int(BEFORE_S / DT), skip), LOW], 98)
        spare, place = rise - RISE_DB + 2 * s.build, 0
        if grid.period > 0 and grid.confidence > 0.6:
            beats = (t - 0.03 - grid.t) / grid.period
            if abs((beats + 0.5) % 1 - 0.5) * grid.period > 0.12:
                place = -1
            elif grid.bar_confidence > 0.6 and round(beats + grid.beat_in_bar) % grid.beats_per_bar == 0:
                place = 1
            spare += (0, 1.5, -5)[place]
        if spare < 0:
            if place < 0:                                   # bass between two beats: a pickup, keep waiting
                self.pickup = self.read.n if self.pickup is None else self.pickup
            return
        self.pickup = None
        if self._only_louder():
            return
        score = 0.3 + 0.1 * spare + 0.05 * min(t - self.bass_t, 16.0) + 1.2 * s.build + 0.7 * place
        self.section = Section("drop", t, 0.0, t, float(1 / (1 + np.exp(-score))))

    def _only_louder(self):
        """The same sound was there a moment ago, just quieter: that is the volume knob."""
        rows = db_of(self.shape.rows[self.shape.last(int(LATELY_S / DT))])
        change = rows[0] - rows[9:]
        step = np.median(change, axis=1)
        same = np.abs(change - step[:, None]).mean(1)
        return bool(((step > 4) & (same < 2.5)).any())

    # ── the slow part ─────────────────────────────────────────────────
    def _slow(self, t):
        s = self.section
        heard = self.read.rows[self.read.last(55)].max(0) - self.usual
        bass = heard[LOW] > min(-GONE_DB, max(heard[ALL], -6.0) - 4)      # measured with the rest, in case only the volume fell
        if bass or self.quiet or self.music < MUSIC_S:
            self.bass_t = t
        if s.kind == "drop":
            if t - s.drop_t < (DROP_S if bass else FADE_S):
                return
            self.section = s = Section("steady" if bass else "breakdown", t, 0.0, s.drop_t, s.drop_confidence)
        away = t - self.bass_t
        level = self.read.rows[self.read.last(80), ALL]
        if len(level) == 80 and level[:40].mean() - level[40:].mean() > 6:
            self.step_t = t
        self.lift += 0.2 * ((0.0 if t - self.step_t < 8.5 else self._rising(away > 2)) - self.lift)
        kind, build = s.kind, s.build
        if kind != "build" and self.lift > (4 if away > 2 else 9):
            kind, build = "build", 0.0
        elif kind == "build" and self.lift < 1.5:
            kind = "breakdown" if away > 0 else "steady"
        elif kind == "steady" and away > 2.0:
            kind = "breakdown"
        elif kind == "breakdown" and away == 0 and self._bass_for(1.0):
            kind = "steady"
        if kind == "build":
            since = s.since if s.kind == kind else t
            build = max(build, min(1.0, 0.5 * self.lift / 10 + 0.06 * (t - since)))
        else:
            build = 0.0
        since = s.since if kind == s.kind else self.bass_t if kind == "breakdown" else t
        self.section = Section(kind, since, float(build), s.drop_t, s.drop_confidence)

    def _bass_for(self, seconds):
        low = self.read.rows[self.read.last(int(seconds / DT)), LOW]
        return (low > self.usual[LOW] - GONE_DB).mean() > 0.3

    def _rising(self, no_bass):
        """dB gained above 1 kHz over eight seconds of steady climbing; a roll getting faster counts too.
        Without bass a single riser is enough, with it everything has to climb."""
        if self.music < MUSIC_S:
            return 0.0
        two, three = int(2 / DT), int(3 / DT)
        was, mid, now = (db_of(np.add.reduceat(self.shape.rows[self.shape.last(two, k * three)].mean(0), UPPER)) for k in (2, 1, 0))
        climb = np.where((mid - was > 1) & (now - mid > 1), now - was, 0.0)
        rate = [self.attacks.rows[self.attacks.last(two, k * three)].sum() / 2 for k in (0, 2)]
        faster = 4.0 if rate[0] > 6 and 3 < 1.6 * rate[1] < rate[0] else 0.0
        return float(climb.max() if no_bass else climb.mean()) + faster
