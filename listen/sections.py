"""Knows whether the track is running, broken down, building up or dropping.

A drop is the moment bass and drums come back together after having been thinner or away.
How much louder each band is than its last seconds, how long it was away, how hard it
hits, whether the sound is a new one and whether it falls on a bar line are added up
with weights learnt from marked drops. Everything is measured against the same track's
own recent past, so there is nothing to set per genre.
"""
from __future__ import annotations

from collections import deque

import numpy as np

from .levels import EDGES, FLOOR_DB, SIZE, Ring, db_of, fine_bands, volume_step
from .types import HOP, SR, Section

DT = HOP / SR
BANDS = np.array([0, 3, 6, 11])         # where low, low mid, mid and high start in the fine bands
UPPER = np.array([8, 10, 12, 14])        # 1.1, 2.6, 5.5 and 10 kHz: where risers show
HEARD = np.array([0.25, 1.0, 1.0, 2.0])
BLOCK = 6                               # pushes averaged for one reading, 70 ms
LOW, LOW_MID, MID, HIGH, ALL = range(5)

MUSIC_S = 8.0                           # music needed before anything but "steady" makes sense
GONE_DB = 8.0                           # bass this far below its usual peaks counts as away
DROP_S = 8.0                            # how long "drop" is shown
AGAIN_S = 20.0                          # no two drops closer than this, unless the second is clearer
FADE_S = 1.2                            # bass gone again this soon: that was no drop
SAME_DB = 2.4                           # spectra closer than this are the same sound
QUIETER_S = 15                          # everything softer for this long: a softer song, not a breakdown
LOUD = np.repeat(HEARD, np.diff([*BANDS, len(EDGES) - 1]))

# From `python -m listen.bench.reactive fit`: the evidence for a drop in SectionTracker._evidence.
WEIGHTS = np.array([0.167, 0.024, 0.068, 0.043, -0.042, 0.033, 0.025, -0.021, 0.073, -0.077, 0.022,
                    0.062, 0.014, 0.002, -0.017, 1.178, 0.766, -0.017, 0.782, 0.316, 0.034, 1.738])
BIAS = 8.81
FIRE = 1.2                              # 1.6 finds a fifth fewer drops for half the false ones, 0.6 no more for twice
TRUST = 0.45, -1.5                      # turns the score into the share of real ones among drops like it


class SectionTracker:
    def __init__(self):
        self.section = Section()
        self.x = np.zeros(SIZE, np.float32)
        self.shape = Ring(int(8.5 / DT), len(EDGES) - 1, 0.0)
        self.power = Ring(BLOCK, 5, 0.0)
        self.read = Ring(int(11 / DT), 5, -100.0)       # 70 ms levels in dB
        self.peaks = Ring(90, 5, -100.0)                # loudest reading of each second
        self.usual = np.full(5, -100.0)                 # what those normally are in this track
        self.attacks = Ring(int(10 / DT), 1, 0.0)       # 1 where something struck in mids or highs
        self.music = 0.0                                # seconds of music since the last silence
        self.heard = 0.0                                # and in all: early in a song much is louder than before
        self.quiet = 9.0                                # seconds of silence just now
        self.bass_t = 0.0                               # when bass was last there
        self.scores = deque(maxlen=4)                   # how much the latest pushes sound like a drop
        self.locked, self.known = 0.0, 0.0              # until when only a better one than this counts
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
        if now[ALL] < max(FLOOR_DB, self.usual[ALL] - 35):
            self.quiet += DT
            if self.quiet > 1.0:                        # stopped, or the next song comes: no drop when it starts
                self.music, self.heard = 0.0, min(self.heard, 25.0)
        else:
            self.quiet = 0.0
            self.music += DT
            self.heard += DT
        n = self.read.n
        before = self.read.rows[(n - 5) % len(self.read.rows)]
        struck = max(now[MID] - before[MID], now[HIGH] - before[HIGH]) > 3
        self.attacks.add([struck and not self.attacks.rows[self.attacks.last(4)].any()])
        if n % 86 == 0 and self.quiet == 0:
            self.peaks.add(self.read.rows[self.read.last(86)].max(0))
            self.usual = np.percentile(self.peaks.rows[self.peaks.last(90)], 75, axis=0)
            softer = self.usual[ALL] - np.percentile(self.peaks.rows[self.peaks.last(QUIETER_S), ALL], 75)
            if softer > 3:
                self.peaks.rows[self.peaks.last(90, QUIETER_S)] -= softer
                self.usual = self.usual - softer

    def _volume(self):
        step = volume_step(self.shape)
        if step:
            self.read.rows[self.read.last(len(self.read.rows), 60)] += step
            self.peaks.rows += step
            self.usual = self.usual + step

    # ── drops ─────────────────────────────────────────────────────────
    def _drop(self, now, t, grid):
        if self.music > MUSIC_S and (now > self.usual - 9)[[LOW, ALL]].all():
            before = self.read.rows[self.read.last(12, 9)].max(0)
            struck = (now > before + 3)[[LOW, ALL]].any()
        else:
            struck = False
        evidence = self._evidence(now, t, grid) if struck else None
        if evidence is None:
            self.scores.clear()
            return
        self.scores.append(evidence @ WEIGHTS - BIAS)
        score = float(np.mean(self.scores))
        known = self.known if t < self.locked else FIRE            # a clearly better one overrules the last
        if len(self.scores) == 4 and score > known and t > self.section.drop_t + 0.7:
            start = self._attack(t)
            self.locked, self.known = t + AGAIN_S, score + 1
            self.section = Section("drop", start, 0.0, start, float(1 / (1 + np.exp(-TRUST[0] * (score - TRUST[1])))))

    def _evidence(self, now, t, grid):
        """What speaks for a drop, in the order of WEIGHTS. None if it only got louder."""
        back = self.read.rows[self.read.last(int(10 / DT), 9)]
        rise = now - np.percentile(back, 98, axis=0)
        body = now - np.median(back[:int(8 / DT)], axis=0)
        hit = now - back[:4].mean(0)
        gap = [np.argmax(np.append(back[:, b], 99) > now[b] - 4) * DT for b in (LOW, HIGH, ALL)]      # since it was this loud
        rows = db_of(self.shape.rows[self.shape.last(int(4.5 / DT))])
        change = rows[0] - rows[9:]
        step = np.median(change, axis=1)
        new = np.where(step > 4, np.abs(change - step[:, None]).mean(1), 9.0).min()   # small: the same sound, louder
        if new < SAME_DB:
            return None
        place = 0.0                                                 # on a bar line, as far as anyone knows
        if grid.period > 0:
            beats = (t - 0.03 - grid.t) / grid.period
            if abs((beats + 0.5) % 1 - 0.5) * grid.period < 0.12 and round(beats + grid.beat_in_bar) % grid.beats_per_bar == 0:
                place = grid.confidence * grid.bar_confidence
        return np.array([*np.clip(rise, -10, 12), *np.clip(body, 0, 25), *np.clip(hit, -3, 30),
                         *np.clip(np.array(gap) - 1, 0, 2.5), place, min(new, 6.0), min(self.heard, 60.0),
                         self.section.build])

    def _attack(self, t):
        """When what is heard now began: the steepest step up in the last pushes."""
        db = db_of(self.shape.rows[self.shape.last(16)] @ LOUD)
        return t - (int(np.argmax(db[:-3] - db[3:])) + 1) * DT - 0.012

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
            if t - s.drop_t < DROP_S:
                self.locked = 0.0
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
