"""What a known song tells the conductor: puts the song's own beat, parts and drops in place of what is heard live."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from choreo.music import Heard, Story
from listen.types import Grid, Section

from .book import Known

ROUGH_S = 3.0           # as long as the place is only roughly known, what comes sooner than this is left to the ear
SECTION = {"drop": "drop", "build": "build", "break": "breakdown"}


@dataclass(slots=True)
class Place:
    known: Known
    at: float               # seconds in the song now
    rate: float = 1.0       # seconds of song in a second
    exact: bool = True


def tell(p: Place, now: float, h: Heard) -> Heard:
    """h: what the live ear says at `now`. Returns it with what is known put in."""
    k, at = p.known, p.at
    here = k.beat(at)
    beats = lambda t: k.beat(t) - here          # noqa: E731
    s = _story(p, beats)
    drop = next((d for d in reversed(k.drops) if d["at"] <= at), None)
    coming = next((d for d in k.drops if d["at"] > at), None)
    to_drop = beats(coming["at"]) if coming and _known_between(k, at, coming["at"]) else math.inf
    if not p.exact:
        near = coming and coming["at"] - at < ROUGH_S or drop and at - drop["at"] < ROUGH_S
        return replace(h, to_drop=h.to_drop if near else to_drop, story=None if near else s)
    grid = h.grid
    if k.grid:
        i = math.floor(here + 1e-6)
        begun, length = k.at(i), max(0.2, k.at(i + 1) - k.at(i))
        grid = Grid(now - (at - begun) / p.rate, length / p.rate, i, k.in_bar(i), 4, 0.99, 0.99, "known")
    kind = SECTION.get(s.part, "steady")
    whole = s.since + s.left
    section = Section(kind, now - (at - k.at(here - s.since)) / p.rate, min(1.0, max(0.0, s.since / whole)) if kind == "build" and math.isfinite(whole) and whole > 0 else 0.0,
                      now - (at - drop["at"]) / p.rate if drop else -1.0, 1.0 if drop else 0.0)
    return replace(h, grid=grid, section=section, to_drop=to_drop, story=s)


def _known_between(k, a, b):
    return any(u <= a + 0.5 and b < v + 0.5 for u, v in k.heard)


def _story(p, beats) -> Story:
    k, at = p.known, p.at
    n = max((i for i, x in enumerate(k.parts) if x[0] <= at), default=0)
    part = k.parts[n] if k.parts else [0.0, "groove", 0.5]
    after = k.parts[n + 1][0] if n + 1 < len(k.parts) else k.end
    number = sum(d["at"] <= at for d in k.drops)
    sizes = tuple(d.get("size", 1.0) for d in k.drops)
    on = part[1] == "drop"
    size = sizes[number - 1] if on and number else sizes[number] if number < len(sizes) else 1.0
    hole = next((x for x in k.holes if x[1] > at), None)
    bar = int(max(0.0, (math.floor(beats(at) + k.beat(at)) - k.counts[0][1]) // 4)) if k.energy else 0
    return Story(id=k.id, exact=p.exact, drops=len(sizes), number=number, size=size, sizes=sizes, part=part[1], turn=n, since=-beats(part[0]),
                 left=beats(after) if after > at else 0.0, energy=k.energy[min(bar, len(k.energy) - 1)] / 100 if k.energy else part[2],
                 hole=beats(hole[0]) if hole else math.inf, back=beats(hole[1]) if hole else math.inf, ends=beats(k.end))
