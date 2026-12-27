"""What a design is: a module in choreo/designs with a class per surface.

    NAME, ABOUT = "Tide", "One sentence for the person choosing."
    class Ceiling:   def draw(self, m, s) -> array (8, 200, 3)
    class Triangle:  def draw(self, m, s) -> array (1014, 3)
    class Movers:    def draw(self, m, s, heads) -> None, fills in a fresh Heads
    class Screen:    def draw(self, m, s) -> array (64, 512, 3), the LED screen over the booth; see choreo/screen.py
                     A design without one gets the companion (screens/companion.py), made from its ceiling and triangle.
                     If it has an attribute `card`, that is None, or for a few bars at the beginning of a song whose name
                     is known: a Card, to be shown once in the design's own way.

m is music.Music, s is score.Score. Light is linear 0..1. Each surface keeps its own state
and may be combined with the other surfaces of any other design, so they share nothing but
m and s. Called 40 to 75 times a second with m.dt between calls; anything random must come from
a generator seeded in __init__, so a song looks the same twice.
"""
from __future__ import annotations

import importlib
import math
import pkgutil
import re
from dataclasses import dataclass

import numpy as np

import config as cfg

from . import designs
from .room import LEDS, SCREEN_COLS, SCREEN_ROWS, STRIPS, TRI, Heads
from .screens.companion import companion

SHAPES = {"ceiling": (STRIPS, LEDS, 3), "triangle": (TRI, 3), "screen": (SCREEN_ROWS, SCREEN_COLS, 3)}
SURFACES = ("ceiling", "triangle", "movers")          # what every design draws
EVERY = (*SURFACES, "screen")
CARD_BEATS = 24                  # how long a song's name may be up


@dataclass(slots=True)
class Card:
    title: str
    artist: str
    beat: float = 0.0            # since it came up, on a bar line


def clean(title: str) -> str:
    """Without what record companies write behind a title."""
    title = re.sub(r"\s*[\(\[](feat|ft|with|prod|official|original|radio|extended|remaster|explicit|album|single|bonus|lyric|audio|video)[^\)\]]*[\)\]]", "", title, flags=re.I)
    title = re.sub(r"\s+-\s+.*(remaster|version|edit|single|original).*$", "", title, flags=re.I)
    return re.sub(r"\s+(feat\.?|ft\.?)\s.*$", "", title, flags=re.I).strip()


def names() -> list[str]:
    return sorted(m.name for m in pkgutil.iter_modules(designs.__path__) if not m.name.startswith("_"))


def load(name: str):
    return importlib.import_module(f"choreo.designs.{name}")


def _hit(s) -> float:
    """The whole room lights up in its accent colour when the bass lands, and lets go within a bar."""
    return float(np.exp(-s.landed * 1.3)) if s.landed < 4 else 0.0


class Look:
    """One design per surface. `pick` is "tide", or "tide,forge,tide" for ceiling, triangle, movers; the screen
    goes with the ceiling unless a fourth is named."""

    def __init__(self, pick: str):
        p = [x.strip() for x in pick.split(",")]
        self.parts = dict(zip(SURFACES, (p * 3)[:3]))
        self.every = self.parts | {"screen": (p[3:4] or p[:1])[0]}
        self.ceiling, self.triangle, self.movers = (getattr(load(n), k.capitalize())() for k, n in self.parts.items())
        own = getattr(load(self.every["screen"]), "Screen", None)
        self.screen = own() if own else None
        self.lit = {}                    # the latest ceiling and triangle, for the companion
        self.name = self.named = self.told = None      # the song's, the beat on which it comes up, and when we were told

    def song(self, title: str, artist: str = "") -> None:
        """Its name is known, and it has just begun."""
        if not getattr(cfg, "SCREEN_TITLES", False):        # the owner wants no text; True in config.py brings the titles back
            return
        from .screen import can_spell
        title = clean(title)
        if title and can_spell(title):
            self.name, self.named, self.told = (title, artist if can_spell(artist) else ""), None, None

    def _card(self, m):
        if self.name is None:
            return None
        if self.told is None:
            self.told = m.t
        if self.named is None:                       # on a bar line, but a song that begins without a beat gets its name too
            if m.lock > 0.5:
                self.named = m.beat + (math.ceil(m.bar) - m.bar) * 4
            elif m.t > self.told + 3:
                self.named = math.ceil(m.beat)
            else:
                return None
        beat = m.beat - self.named
        if beat >= CARD_BEATS:
            self.name = None
            return None
        return Card(*self.name, beat) if beat >= 0 else None

    def draw(self, surface, m, s):
        """Checked light for a surface, or Heads. A room that is told to go dark goes dark."""
        if surface == "movers":
            h = Heads()
            self.movers.draw(m, s, h)
            h.dim = np.maximum(h.dim, _hit(s)) * (1 - s.hush)
            return h
        if surface == "screen" and self.screen is None:
            return companion(self.lit.get("ceiling"), self.lit.get("triangle"), s.turn)        # they went dark already where they should
        if surface == "screen" and hasattr(self.screen, "card"):
            self.screen.card = self._card(m)
        x = np.asarray(getattr(self, surface).draw(m, s), np.float32)
        if x.shape != SHAPES[surface]:
            raise ValueError(f"{surface} drew {x.shape}")
        x = np.nan_to_num(x)
        if _hit(s) > 0.01:
            x = np.maximum(x, s.colors.accent * _hit(s) * (0.5 if surface == "screen" else 1))
        x = np.clip(x, 0, 1) * (1 - s.hush)
        self.lit[surface] = x
        return x
