"""What a show for one song is: a module in choreo/songs named like its data file, with

    ABOUT  = "one sentence for the person who watches it"
    SCENES = [(bar, scene), ...]        from this bar on (fractions allowed), this function draws

    def scene(q, m, r): ...

m is the song at this moment (tune.Now), q where we are in the scene, r the room to draw on:

    r.ceiling  (8, 200, 3)  r.triangle (1014, 3)   linear light 0..1, black to begin with
    r.heads    room.Heads, all dark to begin with
    r.screen   (64, 512, 3), the LED screen over the booth: row 0 on top, column 0 the crowd's left. Only shown when
               the module says SCREEN = True; else a companion made from the show's own colours fills it
    r.strobe = True         allows flashing faster than the beat while it is set; spend it on drops
    r.want                  the surfaces needed now ("ceiling", "triangle", "movers", "screen"): skip work for others

A scene must be a pure function of m and q (no memory, no random without a fixed seed): people skip and seek.
"""
from __future__ import annotations

import importlib
import pkgutil
from bisect import bisect_right
from dataclasses import dataclass

import numpy as np

from ..room import LEDS, SCREEN_COLS, SCREEN_ROWS, STRIPS, TRI, Heads
from ..screens.companion import companion
from .tune import DATA, Tune

ALL = ("ceiling", "triangle", "movers")          # and "screen", which costs more and is asked for by name


@dataclass(slots=True)
class Scene:
    bar: float              # bars since the scene began
    beat: float             # the same in beats
    bars: float             # how long it is
    u: float                # 0..1 through it


class Room:
    def __init__(self, want=ALL):
        self.want = want
        self.ceiling, self.triangle = np.zeros((STRIPS, LEDS, 3), np.float32), np.zeros((TRI, 3), np.float32)
        self.heads, self.strobe = Heads(), False
        self.screen = np.zeros((SCREEN_ROWS, SCREEN_COLS, 3), np.float32) if "screen" in want else None


def names() -> list[str]:
    """Songs that have both their data and a show."""
    here = importlib.import_module("choreo.songs").__path__
    return sorted(m.name for m in pkgutil.iter_modules(here) if (DATA / f"{m.name}.json").exists())


class SongShow:
    def __init__(self, slug: str, version: str = ""):
        """version: an older one, kept by versions.py; "" is today's."""
        self.slug, self.version = slug, version
        self.module = importlib.import_module(f"choreo.songs.saved.{version}.{slug}" if version else f"choreo.songs.{slug}")
        self.tune = Tune(slug, version)
        self.scenes = sorted(self.module.SCENES, key=lambda s: s[0])
        self.starts = [s[0] for s in self.scenes]
        self.end = self.tune.at(self.tune.seconds).bar
        self.glass = sum(map(ord, slug))         # which of the companion's glasses comes first: another one for each song

    def scene(self, bar: float) -> int:
        return max(0, bisect_right(self.starts, bar + 1e-6) - 1)

    def draw(self, pos: float, want=ALL) -> Room:
        """want=("screen",) for a show without a picture of its own draws ceiling and triangle too: the companion needs them."""
        own = getattr(self.module, "SCREEN", False)
        if "screen" in want and not own:
            want = tuple(dict.fromkeys((*want, "ceiling", "triangle")))
        m, r = self.tune.at(pos), Room(want)
        if pos < -0.5 or pos > self.tune.seconds + 1:
            return r
        i = self.scene(m.bar)
        a = self.starts[i]
        n = max(1e-3, (self.starts[i + 1] if i + 1 < len(self.starts) else self.end) - a)
        x = m.bar - a
        self.scenes[i][1](Scene(x, x * self.tune.beats, n, min(1.0, max(0.0, x / n))), m, r)
        r.ceiling = np.clip(np.nan_to_num(np.broadcast_to(r.ceiling, (STRIPS, LEDS, 3))), 0, 1).astype(np.float32)
        r.triangle = np.clip(np.nan_to_num(np.broadcast_to(r.triangle, (TRI, 3))), 0, 1).astype(np.float32)
        if "screen" in want:
            pic = r.screen if own else companion(r.ceiling, r.triangle, i + self.glass)
            r.screen = np.clip(np.nan_to_num(np.broadcast_to(pic, (SCREEN_ROWS, SCREEN_COLS, 3))), 0, 1).astype(np.float32)
        return r
