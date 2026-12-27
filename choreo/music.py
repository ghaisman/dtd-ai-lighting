"""The music right now, in the terms a light designer thinks in.

`Heard` is one reading of the listening engine (live, or from a saved trace).
`Reader` turns a stream of them into `Music`: a beat that runs smoothly and never
backwards, bars, envelopes for hits, and how long ago the drop was.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from listen.types import Grid, Levels, Section

NEVER = 1e6
SLEW = 0.25          # how much faster or slower the beat may run to catch up with a correction
THUMP_S = 0.36       # kicks closer than this don't each move the room while the beat is unknown
TOLD = 128           # beats for which a person's "one" stands
DECIDED = 3.0        # beats a different "one" must be heard before the bar moves


@dataclass(slots=True)
class Story:
    """What is known of the whole song that plays, as of now. Lengths are in beats; inf: never, or not known."""
    id: str = ""                 # which song
    exact: bool = False          # its place is known to the millisecond; else to about half a second
    drops: int = 0               # in the whole song
    number: int = 0              # of the latest one, 0 = none yet
    size: float = 1.0            # of the drop that is on, else of the next one: 0.3..1 next to the song's biggest
    sizes: tuple = ()            # of all of them
    part: str = "groove"         # "intro", "groove", "break", "build", "drop" or "outro"
    turn: int = 0                # number of this part in the song
    since: float = 0.0           # it began
    left: float = math.inf       # it ends
    energy: float = 0.5          # of this bar, 0..1 within the whole song
    hole: float = math.inf       # until the music stops for a moment; below 0: it has
    back: float = math.inf       # until it goes on after that
    ends: float = math.inf       # the song does

    @property
    def last(self) -> bool:
        """No bigger thing comes: this drop, or the next one, is the song's last."""
        return self.number >= self.drops if self.part == "drop" else self.number >= self.drops - 1

    @property
    def dark(self) -> bool:
        """In a hole right now."""
        return self.hole <= 0 < self.back

    def later(self, beats: float, scale: float = 1.0) -> "Story":
        """The same some beats later; scale: how many beats to count for each of these."""
        move = lambda x: x * scale - beats        # noqa: E731
        return replace(self, since=self.since * scale + beats, left=move(self.left), hole=move(self.hole), back=move(self.back), ends=move(self.ends))


@dataclass(slots=True)
class Heard:
    grid: Grid = field(default_factory=Grid)
    levels: Levels = field(default_factory=Levels)
    section: Section = field(default_factory=Section)
    hits: tuple = ()             # new listen.types.Hit since the last reading
    to_drop: float = math.inf    # beats until a drop that is known to come (songs in the library)
    story: Story | None = None   # the whole song, if it has been learned (know/)


@dataclass(slots=True)
class Music:
    t: float = 0.0               # seconds, only ever forward
    dt: float = 0.0              # since the last frame
    beat: float = 0.0            # runs continuously; every whole number is a beat
    bar: float = 0.0             # the same in bars of four; every whole number is a "one"
    bpm: float = 120.0
    lock: float = 0.0            # 0..1, how sure the beat is. pulse() already takes it into account
    bass: float = 0.0            # 0..1, follow the sound, a little smoothed
    mid: float = 0.0
    high: float = 0.0
    loud: float = 0.0
    energy: float = 0.0          # 0..1, how intense this passage is within the last minutes; slow
    silent: bool = True
    section: str = "steady"      # "steady", "breakdown", "build" or "drop"
    build: float = 0.0           # 0..1 while building
    since_drop: float = NEVER    # beats since the last drop
    drops: int = 0               # how many so far
    to_drop: float = math.inf    # beats until a drop known in advance; inf for unknown songs
    story: Story | None = None   # the whole song, if it has been learned: what comes when, and how big it is
    since: dict = field(default_factory=lambda: dict(kick=NEVER, snare=NEVER, hat=NEVER, thump=NEVER))     # seconds since the last one; a thump is a kick that is not part of a roll
    strength: dict = field(default_factory=lambda: dict(kick=0.0, snare=0.0, hat=0.0, thump=0.0))         # and how hard it was, 0..1

    def hit(self, kind: str, decay: float = 0.12) -> float:
        """A drum hit as an envelope: its strength at once, then fading (decay in seconds)."""
        return self.strength[kind] * math.exp(-self.since[kind] / decay)

    def pulse(self, decay: float = 0.35, every: float = 1.0, at: float = 0.0) -> float:
        """1 on the beat, fading after it (decay in beats). every=4, at=2 is the third
        beat of each bar. While the beat isn't known this follows the kicks instead."""
        x = (self.bar * 4 - at) % every
        steady = math.exp(-x / decay)
        if self.lock >= 1:
            return steady
        return self.lock * steady + (1 - self.lock) * self.hit("thump", decay * 60 / self.bpm)

    def ahead(self, seconds: float, dt: float) -> "Music":
        """The same music a moment later, for a surface that is drawn at its own time."""
        beats = seconds * self.bpm / 60
        return replace(self, t=self.t + seconds, dt=dt, beat=self.beat + beats, bar=self.bar + beats / 4,
                       since_drop=self.since_drop + beats, to_drop=max(0.0, self.to_drop - beats),
                       story=self.story and self.story.later(beats),
                       since={k: v + seconds for k, v in self.since.items()}, strength=dict(self.strength))

    def phase(self, beats: float = 1.0) -> float:
        """0..1 through each stretch of that many beats, counted from the bar line."""
        return (self.bar * 4 / beats) % 1


class Reader:
    def __init__(self):
        self.m = Music()
        self.first = -4                  # bar 0 starts at this beat
        self.found = False               # has a "one" been heard at all?
        self.told = -NEVER               # when a person said where the "one" is
        self.half = False                # the beat we hear is counted at half speed
        self.moved = 0.0                 # beats for which another "one" has been heard
        self.drop_t = None

    def read(self, t: float, h: Heard) -> Music:
        """The music at time t. Times in `h` are on the same clock; t may be a little ahead of
        what was heard, to make up for the time light takes to appear."""
        m = self.m
        m.dt = min(0.25, max(0.0, t - m.t)) if m.t else 0.0
        m.t = max(t, m.t)
        g = h.grid
        if g.period > 0:                 # 70 BPM is 140 felt in half time: pulse at 140
            self.half = g.bpm < (84 if self.half else 78)
        if self.half:
            g = replace(g, period=g.period / 2, index=g.index * 2, beat_in_bar=g.beat_in_bar * 2 % 4)
        self._beat(m, g)
        lv = h.levels
        for name, up, down in (("bass", 0.02, 0.09), ("mid", 0.02, 0.12), ("high", 0.01, 0.08), ("loud", 0.05, 0.3), ("energy", 1.5, 1.5)):
            new, old = getattr(lv, "loudness" if name == "loud" else name), getattr(m, name)
            setattr(m, name, old + (new - old) * (1 - math.exp(-m.dt / (up if new > old else down))))
        m.silent = lv.silent
        for k in m.since:
            m.since[k] += m.dt
        for hit in h.hits:
            m.since[hit.kind], m.strength[hit.kind] = max(0.0, t - hit.t), hit.strength
            if hit.kind == "kick" and m.since["thump"] > THUMP_S:
                m.since["thump"], m.strength["thump"] = m.since["kick"], hit.strength
        m.section, m.build, m.to_drop = h.section.kind, h.section.build, h.to_drop * (2 if self.half else 1)
        m.since_drop += m.dt * m.bpm / 60
        drop_t = h.section.drop_t
        if drop_t >= 0 and (self.drop_t is None or drop_t > self.drop_t + 0.6):
            if t - drop_t < 2:
                m.since_drop, m.drops = max(0.0, t - drop_t) * m.bpm / 60, m.drops + 1
                if h.grid.bar_confidence < 0.8:      # drops fall on the one
                    self._one(round(m.beat - m.since_drop))
            self.drop_t = drop_t
        m.story = h.story and h.story.later(0.0, 2 if self.half else 1)
        if m.story and m.story.exact and m.story.number and drop_t >= 0:
            m.since_drop = max(0.0, t - drop_t) * m.bpm / 60          # also when we came in in the middle of it
        return m

    def _beat(self, m, g):
        sure = min(1.0, max(0.0, (g.confidence - 0.35) / 0.3)) if g.period > 0 else 0.0
        m.lock += max(-m.dt / 1.5, min(m.dt / 0.4, sure - m.lock))
        step = m.dt * m.bpm / 60
        if g.period > 0 and sure > 0:
            m.bpm = g.bpm
            step = m.dt / g.period
            true = g.index + (m.t - g.t) / g.period
            off = (true - m.beat - step + 0.5) % 1 - 0.5
            if m.lock < 0.2 and abs(off) > 0.1:             # nobody is following yet: jump
                step += off % 1 if off < 0 else off
            else:
                step += max(-SLEW * step, min(SLEW * step, off))
            if g.bar_confidence > 0.4:
                one = round(true) - (g.beat_in_bar + round(true) - g.index)     # a downbeat, in the grid's count
                here = round(m.beat + step - (true - one))                      # the same one in ours
                if not self.found:
                    self._one(here)
                    self.found = True
                self.moved = self.moved + step * g.bar_confidence if (here - self.first) % 4 else 0.0
                if self.moved > (0 if g.source == "known" else DECIDED) and m.beat > self.told + TOLD:
                    self._one(here)
        m.beat += step
        m.bar = max(m.bar, (m.beat - self.first) / 4)

    def one(self):
        """A person says: the bar starts now."""
        self._one(round(self.m.beat))
        self.found, self.told = True, self.m.beat

    def _one(self, beat):
        """That beat is a "one". The bar count may jump ahead for it, never back."""
        k = (beat - self.first) % 4
        self.first += k - 4 if k else 0
        self.moved = 0.0
