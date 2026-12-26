"""What a design is: a module in choreo/designs with three classes, one per surface.

    NAME, ABOUT = "Tide", "One sentence for the person choosing."
    class Ceiling:   def draw(self, m, s) -> array (8, 200, 3)
    class Triangle:  def draw(self, m, s) -> array (1014, 3)
    class Movers:    def draw(self, m, s, heads) -> None, fills in a fresh Heads

m is music.Music, s is score.Score. Light is linear 0..1. Each surface keeps its own state
and may be combined with the other surfaces of any other design, so they share nothing but
m and s. Called 40 to 75 times a second with m.dt between calls; anything random must come from
a generator seeded in __init__, so a song looks the same twice.
"""
from __future__ import annotations

import importlib
import pkgutil

import numpy as np

from . import designs
from .room import LEDS, STRIPS, TRI, Heads

SHAPES = {"ceiling": (STRIPS, LEDS, 3), "triangle": (TRI, 3)}
SURFACES = ("ceiling", "triangle", "movers")


def names() -> list[str]:
    return sorted(m.name for m in pkgutil.iter_modules(designs.__path__) if not m.name.startswith("_"))


def load(name: str):
    return importlib.import_module(f"choreo.designs.{name}")


def _hit(s) -> float:
    """The whole room lights up in its accent colour when the bass lands, and lets go within a bar."""
    return float(np.exp(-s.landed * 1.3)) if s.landed < 4 else 0.0


class Look:
    """One design per surface. `pick` is "tide", or "tide,forge,tide" for ceiling, triangle, movers."""

    def __init__(self, pick: str):
        p = [x.strip() for x in pick.split(",")]
        self.parts = dict(zip(SURFACES, (p * 3)[:3]))
        self.ceiling, self.triangle, self.movers = (
            getattr(load(n), k.capitalize())() for k, n in self.parts.items())

    def draw(self, surface, m, s):
        """Checked light for a surface, or Heads. A room that is told to go dark goes dark."""
        if surface == "movers":
            h = Heads()
            self.movers.draw(m, s, h)
            h.dim = np.maximum(h.dim, _hit(s)) * (1 - s.hush)
            return h
        x = np.asarray(getattr(self, surface).draw(m, s), np.float32)
        if x.shape != SHAPES[surface]:
            raise ValueError(f"{surface} drew {x.shape}")
        x = np.nan_to_num(x)
        if _hit(s) > 0.01:
            x = np.maximum(x, s.colors.accent * _hit(s))
        return np.clip(x, 0, 1) * (1 - s.hush)
