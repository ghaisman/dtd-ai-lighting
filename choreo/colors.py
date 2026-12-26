"""The room's colours. Light is mixed in linear 0..1: 0.5 is half the photons, which looks
like three quarters as bright. The moving heads have a wheel with eight fixed colours, so every
palette names the slots that go with its LEDs."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

WHITE = np.array([1.0, 0.82, 0.62], np.float32)       # looks white on RGB strips


@dataclass(frozen=True)
class Palette:
    name: str
    main: np.ndarray             # most of the room
    second: np.ndarray           # the contrast
    accent: np.ndarray           # small and bright: crests, sparks, edges
    heads: tuple                 # wheel colours: main and contrast
    warm: bool

    def mix(self, u) -> np.ndarray:
        """main at 0, second at 1; u may be an array, the colour becomes the last axis."""
        u = np.clip(np.asarray(u, np.float32), 0, 1)[..., None]
        return self.main * (1 - u) + self.second * u


def _p(name, main, second, accent, heads, warm):
    return Palette(name, *(np.array(c, np.float32) for c in (main, second, accent)), heads, warm)


PALETTES = {p.name: p for p in (
    _p("ember", (1.0, 0.16, 0.01), (0.75, 0.0, 0.05), (1.0, 0.5, 0.12), ("orange", "red"), True),
    _p("dusk", (1.0, 0.09, 0.03), (0.38, 0.0, 0.85), (1.0, 0.42, 0.2), ("orange", "magenta"), True),
    _p("ocean", (0.0, 0.3, 1.0), (0.0, 0.8, 0.5), (0.35, 0.95, 1.0), ("blue", "cyan"), False),
    _p("ultra", (0.42, 0.0, 1.0), (1.0, 0.0, 0.3), (0.95, 0.35, 1.0), ("magenta", "blue"), False),
    _p("voltage", (0.0, 0.06, 1.0), (0.0, 0.7, 1.0), (0.6, 0.9, 1.0), ("blue", "white"), False),
    _p("toxic", (0.05, 1.0, 0.0), (0.45, 0.0, 0.9), (0.6, 1.0, 0.1), ("green", "magenta"), False),
    _p("blood", (1.0, 0.0, 0.01), (0.9, 0.2, 0.0), (1.0, 0.75, 0.5), ("red", "white"), True),
    _p("aurora", (0.0, 0.85, 0.35), (0.25, 0.05, 1.0), (0.4, 1.0, 0.75), ("cyan", "blue"), False),
)}


def blend(a: Palette, b: Palette, u: float) -> Palette:
    """Between two palettes. The wheels can't blend: they change half way."""
    if u >= 1 or a is b:
        return b
    m = lambda x, y: x * (1 - u) + y * u  # noqa: E731
    near = b if u >= 0.5 else a
    return Palette(near.name, m(a.main, b.main), m(a.second, b.second), m(a.accent, b.accent), near.heads, near.warm)
