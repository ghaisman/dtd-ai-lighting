"""
show — the coordinated show layer ("Conductor").

    director.py   Director thread: one musical + creative authority for the
                  whole room, published as an immutable ShowFrame
    palettes.py   the colour contract every surface resolves against

The three renderers (LED effects, triangle, DMX movers) plus the laser layer all
poll `director.snapshot()` at whatever rate suits them and read the SAME beat,
phrase, energy, drop envelope, look and palette. Nothing in here talks to
hardware — it only decides — which is what keeps the decision logic testable
(tests/test_show_sim.py) and lets any layer be overridden by the operator
without the others drifting out of agreement.

Consumers detect events from the monotonic counters (beat_count, pulse_count,
drop_count, phrase_count), never from one-frame booleans.
"""
from .director import LOOK_ORDER, LOOKS, Director, Look, ShowFrame
from .palettes import PALETTE_ORDER, PALETTES, Palette

__all__ = [
    "Director", "ShowFrame", "Look", "LOOKS", "LOOK_ORDER",
    "Palette", "PALETTES", "PALETTE_ORDER",
]
