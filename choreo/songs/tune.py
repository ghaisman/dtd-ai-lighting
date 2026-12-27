"""A song we know by heart: its grid, its parts and every kick, snare, bass note, sung word
and lead note, from choreo/songs/data. `Tune.at(seconds)` is the song at that moment.
"""
from __future__ import annotations

import base64
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

DATA = Path(__file__).with_name("data")
LANES = ("kick", "snare", "wub", "vocal", "lead")
FAR = 1e3
CURVE_FPS = 50


class Time:
    """Seconds to beats and back: one tempo, except between the points of `bends`, [[seconds, beat], ...],
    where it is whatever leads from one to the next. Beat 0 is bar 1; after the last point the tempo is the song's again."""

    def __init__(self, bar1, beat_s, bends=()):
        self.bar1, self.beat_s = bar1, beat_s
        self.t, self.b = (np.array(bends, float).reshape(-1, 2).T if len(bends) else (None, None))

    def beat(self, pos):
        if self.t is None or pos <= self.t[0]:
            return (pos - self.bar1) / self.beat_s
        if pos >= self.t[-1]:
            return float(self.b[-1] + (pos - self.t[-1]) / self.beat_s)
        return float(np.interp(pos, self.t, self.b))

    def pos(self, beat):
        if self.t is None or beat <= self.b[0]:
            return self.bar1 + beat * self.beat_s
        if beat >= self.b[-1]:
            return float(self.t[-1] + (beat - self.b[-1]) * self.beat_s)
        return float(np.interp(beat, self.b, self.t))


class Tune:
    def __init__(self, slug: str, saved: str = ""):
        """saved: as this older version of the shows knew it (versions.py)."""
        folder = DATA.parent / "saved" / saved / "data" if saved else DATA
        d = json.loads((folder / f"{slug}.json").read_text(encoding="utf-8"))
        self.saved = saved
        self.slug, self.title, self.artists, self.seconds = slug, d["title"], d["artists"], d["seconds"]
        self.bpm, self.beat_s, self.bar1, self.beats = d["bpm"], d["beat"], d["bar1"], d["beats"]
        self.bar_s = self.beat_s * self.beats
        self.clock = Time(self.bar1, self.beat_s, d.get("bends", ()))
        self.lengths = d.get("lengths", {})      # of the notes of some lanes, in seconds
        self.curves = {k: np.frombuffer(base64.b64decode(v), np.uint8) for k, v in d.get("curves", {}).items()}
        self.parts, self.marks, self.phrases, self.wobble = d["parts"], d["marks"], d["phrases"], d["wobble"]
        self.lanes = {k: np.array(v, float).reshape(-1, 2).T for k, v in d["lanes"].items()}      # times, strengths 0..1
        # what the live ear (listen.hits) heard in the recording, mistakes and all: it hears the same again next time
        self.ear = {k: np.array(v, float) for k, v in d.get("ear", {}).items()} or {k: self.lanes[k][0] for k in ("kick", "snare")}

    def at(self, pos: float) -> "Now":
        return Now(self, pos)

    def time(self, bar: float, beat: float = 1.0) -> float:
        """Seconds of a place in the song: bar 1, beat 1 is the first downbeat."""
        return self.clock.pos((bar - 1) * self.beats + beat - 1)


@dataclass(slots=True)
class Now:
    """Everything follows from the position alone, so a show can start anywhere and be the same."""
    tune: Tune
    pos: float                      # seconds in the song

    @property
    def bar(self) -> float:         # 17.5 = half way through bar 17
        return self.beat / self.tune.beats + 1

    @property
    def beat(self) -> float:        # beats since bar 1; whole numbers are beats
        return self.tune.clock.beat(self.pos)

    @property
    def bpm(self) -> float:         # right now: some songs bend it
        return 600 / (self.tune.clock.pos(self.beat + 5) - self.tune.clock.pos(self.beat - 5)) if self.tune.clock.t is not None else self.tune.bpm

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

    def level(self, curve: str, before: float = 0.0) -> float:
        """0..1, how loud a part of the spectrum is (songs measured by learn.py only): "sub" up to 90 Hz,
        "bass" to 300, "mid" to 2 kHz, "high" to 7, "air" above. before: that many seconds ago."""
        c = self.tune.curves.get(curve)
        if c is None:
            return 0.0
        x = (self.pos - before) * CURVE_FPS
        i = int(x)
        return float(c[i] + (c[i + 1] - float(c[i])) * (x - i)) / 255 if 0 <= x < len(c) - 1 else 0.0

    def long(self, lane: str, least: float = 0.0) -> float:
        """Seconds the latest note of that lane lasts, 0 where it isn't known (songs taken apart into instruments only)."""
        i = self.last(lane, least)[0]
        c = self.tune.lengths.get(lane, ())
        return float(c[i]) if 0 <= i < len(c) else 0.0

    def pitch(self, before: float = 0.0, of: str = "pitch") -> float:
        """The strongest note of the melody range as a MIDI number (60 = middle C), 0 where none stands out.
        of: "voice.pitch", "bassline.pitch" or "music.pitch" for one instrument, where the song was taken apart."""
        c = self.tune.curves.get(of)
        i = int((self.pos - before) * CURVE_FPS)
        return c[i] / 2 if c is not None and 0 <= i < len(c) else 0.0

    def line(self, after: float = 0.4):
        """What is being sung, as a lyrics.Line of Words with their times, or None: also where no words are known."""
        from .lyrics import line_at
        return line_at(self.tune, self.pos, after)

    def sings(self) -> bool:
        return any(a <= self.pos < b for a, b in self.tune.phrases)
