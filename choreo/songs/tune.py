"""A song we know by heart: its grid, its parts and every kick, snare, bass note, sung word
and lead note, from choreo/songs/data. `Tune.at(seconds)` is the song at that moment.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

DATA = Path(__file__).with_name("data")
LANES = ("kick", "snare", "wub", "vocal", "lead")
FAR = 1e3


class Tune:
    def __init__(self, slug: str):
        d = json.loads((DATA / f"{slug}.json").read_text(encoding="utf-8"))
        self.slug, self.title, self.artists, self.seconds = slug, d["title"], d["artists"], d["seconds"]
        self.bpm, self.beat_s, self.bar1, self.beats = d["bpm"], d["beat"], d["bar1"], d["beats"]
        self.bar_s = self.beat_s * self.beats
        self.parts, self.marks, self.phrases, self.wobble = d["parts"], d["marks"], d["phrases"], d["wobble"]
        self.lanes = {k: np.array(v, float).reshape(-1, 2).T for k, v in d["lanes"].items()}      # times, strengths 0..1

    def at(self, pos: float) -> "Now":
        return Now(self, pos)

    def time(self, bar: float, beat: float = 1.0) -> float:
        """Seconds of a place in the song: bar 1, beat 1 is the first downbeat."""
        return self.bar1 + (bar - 1) * self.bar_s + (beat - 1) * self.beat_s


@dataclass(slots=True)
class Now:
    """Everything follows from the position alone, so a show can start anywhere and be the same."""
    tune: Tune
    pos: float                      # seconds in the song

    @property
    def bar(self) -> float:         # 17.5 = half way through bar 17
        return (self.pos - self.tune.bar1) / self.tune.bar_s + 1

    @property
    def beat(self) -> float:        # beats since bar 1; whole numbers are beats
        return (self.pos - self.tune.bar1) / self.tune.beat_s

    @property
    def bpm(self) -> float:
        return self.tune.bpm

    def pulse(self, decay: float = 0.35, every: float = 1.0, at: float = 0.0) -> float:
        """1 on the beat, fading (decay in beats). every=4, at=2: the third beat of each bar."""
        return math.exp(-((self.beat - at) % every) / decay)

    def phase(self, beats: float) -> float:
        """0..1 through each stretch of that many beats, counted from bar 1."""
        return (self.beat / beats) % 1

    # ── the notes ─────────────────────────────────────────────────────
    def last(self, lane: str, least: float = 0.0):
        """(number, seconds ago, strength) of the latest note, (-1, FAR, 0) before the first.
        least: ignore weaker ones."""
        t, v = self.tune.lanes[lane]
        i = int(np.searchsorted(t, self.pos, "right")) - 1
        while i >= 0 and v[i] < least:
            i -= 1
        return (i, self.pos - t[i], v[i]) if i >= 0 else (-1, FAR, 0.0)

    def until(self, lane: str, least: float = 0.0) -> float:
        """Seconds to the next note: to be there before it."""
        t, v = self.tune.lanes[lane]
        i = int(np.searchsorted(t, self.pos, "right"))
        while i < len(t) and v[i] < least:
            i += 1
        return t[i] - self.pos if i < len(t) else FAR

    def hit(self, lane: str, decay: float = 0.12, least: float = 0.0) -> float:
        """The latest note as an envelope: its strength at once, then fading (decay in seconds)."""
        _, ago, v = self.last(lane, least)
        return float(v * math.exp(-ago / decay))

    def recent(self, lane: str, seconds: float):
        """(numbers, seconds ago, strengths) of all notes in the last so many seconds, newest
        last: for things that each note starts and that live on together."""
        t, v = self.tune.lanes[lane]
        a, b = np.searchsorted(t, (self.pos - seconds, self.pos), "right")
        return np.arange(a, b), self.pos - t[a:b], v[a:b]

    def sings(self) -> bool:
        return any(a <= self.pos < b for a, b in self.tune.phrases)
