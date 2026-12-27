"""What the person at the desk wants, on top of what the show does by itself.

One object for the dashboard, the APC and anything else: `do(name, ...)` changes something,
`state()` says how things are. It works at three points of every frame:

    hear()   before the conductor: a drop or a build-up asked for by hand
    guide()  after it: pinned colours and energy, permission to strobe
    paint()  on the finished light: hits, holds and levels

Holds last only as long as someone says so: without a word for half a second (a closed
laptop, a pulled cable) they let go by themselves.
"""
from __future__ import annotations

import math
import threading
from dataclasses import replace

import numpy as np

from .colors import PALETTES, WHITE
from .room import BOOTH, HEAD_XYZ, MID, SCREEN_X, TRI_TIP, U, V, X, Heads

LEVELS = ("ceiling", "triangle", "booth", "mid", "screen", "energy")          # faders, 0..1; energy 0.5 = as the music wants
MOODS = ("calm", "groove", "peak")
HOLDS = ("build", "strobe", "strobe_fast", "white", "dark", "freeze", "only_ceiling", "only_triangle", "only_heads")
HITS = ("flash", "white", "to_back", "to_front", "out", "triangle", "heads", "left", "right")
LET_GO_S = 0.5
HIT_BEATS = 1.6                 # how long a hit takes to fade
BUILD_BARS = 8                  # a build held this long is full


class Desk:
    def __init__(self, seed: int = 0):
        self.lock = threading.RLock()
        self.level = dict.fromkeys(LEVELS, 1.0) | {"energy": 0.5}
        self.palette = self.mood = None
        self.off: set[str] = set()              # surfaces switched off
        self.held: dict[str, dict] = {}         # hold -> {who: until when}
        self.since: dict[str, float] = {}       # hold -> the beat it began
        self.hits: list[tuple[str, float]] = [] # (what, beat)
        self.drop_t = -1.0
        self.now, self.beat = 0.0, 0.0
        self.turn = False                       # "next pattern, please"
        self.frozen: dict[str, object] = {}

    # ── being told ────────────────────────────────────────────────────
    def do(self, name: str, value=None, on: bool = True, who: str = "") -> str:
        """Returns what is wrong, "" if nothing is."""
        with self.lock:
            if name == "palette":
                if value and value not in PALETTES:
                    return f"no colours called {value!r}"
                self.palette = value or None
            elif name == "mood":
                if value and value not in MOODS:
                    return f"no energy called {value!r}"
                self.mood = value or None
            elif name == "next":
                self.turn = True
            elif name == "drop":
                self._drop()
            elif name in LEVELS:
                try:
                    v = float(value)
                except (TypeError, ValueError):
                    return f"{name} needs a number"
                if not math.isfinite(v):
                    return f"{name} needs a number"
                self.level[name] = min(1.0, max(0.0, v))
            elif name == "off":
                if value not in LEVELS[:-1]:
                    return f"no light called {value!r}"
                (self.off.add if on else self.off.discard)(value)
            elif name == "hold":
                if value not in HOLDS:
                    return f"no hold called {value!r}"
                self._hold(value, on, who)
            elif name == "hit":
                if value not in HITS:
                    return f"no hit called {value!r}"
                self.hits = [h for h in self.hits if self.beat - h[1] < 4][-7:] + [(value, self.beat)]
            else:
                return f"can't do {name!r}"
        return ""

    def _drop(self):
        self.drop_t = self.now

    def _hold(self, what, on, who):
        people = self.held.setdefault(what, {})
        if on:
            if not people:
                self.since[what] = self.beat
                if what == "freeze":
                    self.frozen = {}
            people[who] = self.now + LET_GO_S
        elif people.pop(who, None) is not None and not people and what == "build":
            self._drop()                        # letting go of a build IS the drop

    def leave(self, who: str) -> None:
        """Someone is gone: let go of what they held. That is no drop."""
        with self.lock:
            for people in self.held.values():
                people.pop(who, None)

    def on(self, what: str) -> bool:
        return bool(self.held.get(what))

    # ── every frame ───────────────────────────────────────────────────
    def hear(self, h, now: float, beat: float):
        """h: music.Heard."""
        with self.lock:
            self.expire(now)
            self.beat = beat
            if self.on("build"):
                h.to_drop = math.inf
                h.section = replace(h.section, kind="build", build=min(1.0, (beat - self.since["build"]) / 4 / BUILD_BARS))
            if self.drop_t > h.section.drop_t:
                h.section = replace(h.section, drop_t=self.drop_t)
            return h

    def expire(self, now: float) -> None:
        with self.lock:
            self.now = now
            for people in self.held.values():
                for who in [w for w, until in people.items() if until < now]:
                    del people[who]             # not a release: nobody let go on purpose

    def guide(self, conductor, m) -> None:
        with self.lock:
            conductor.pin, conductor.force, conductor.build = self.palette, self.mood, self.on("build")
            if self.turn:
                self.turn = False
                conductor.next(m)

    def score(self, s) -> None:
        """Last word on the conductor's copy for one surface."""
        s.level = min(1.0, max(0.0, s.level + (self.level["energy"] - 0.5) * 0.8))

    def paint(self, surface: str, light, m, s, room: str = ""):
        """light: linear LEDs, or Heads. Returns what is really sent. room: "" the real one; another keeps its own frozen light."""
        with self.lock:
            hits = [(w, m.beat - b) for w, b in self.hits if 0 <= m.beat - b < 4]
            hold = {k for k in HOLDS if self.on(k)}
            level, off = dict(self.level), set(self.off)
        only = {k[5:] for k in hold if k.startswith("only_")}
        if "freeze" in hold:
            light = self.frozen.setdefault(room + surface, light)
        if surface == "movers":
            return self._heads(light, m, s, hits, hold, only, level, off)
        x = light
        shape = SHAPE[surface]
        for what, age in hits:
            x = np.maximum(x, _hit(what, age, shape) * (WHITE if what == "white" else s.colors.accent))
        if "white" in hold:
            x = np.broadcast_to(WHITE, x.shape)
        if hold & {"strobe", "strobe_fast"}:
            x = x * 0 + (WHITE if _blink(m, "strobe_fast" in hold) else 0)
        if "dark" in hold or surface in off or only and surface not in only:
            return x * 0
        return x * level[surface] ** 2

    def _heads(self, light, m, s, hits, hold, only, level, off):
        h = Heads()
        h.__dict__.update({k: v.copy() for k, v in light.__dict__.items()})
        for what, age in hits:
            fade = math.exp(-age / HIT_BEATS * 2.5)
            which = {"left": HEAD_XYZ[:, 0] > 0.2, "right": HEAD_XYZ[:, 0] < -0.2}.get(what, np.ones(12, bool))
            if what != "triangle":
                h.dim = np.maximum(h.dim, which * fade)
        if "white" in hold:
            h.dim[:] = 1
            h.color = ["white"] * 12
        if hold & {"strobe", "strobe_fast"}:
            h.dim[:] = _blink(m, "strobe_fast" in hold)
        if "dark" in hold or only and "heads" not in only:
            h.dim[:] = 0
        for part, name in ((BOOTH, "booth"), (MID, "mid")):
            h.dim[part] *= 0 if name in off else level[name] ** 2
        return h

    def state(self) -> dict:
        with self.lock:
            return {"levels": dict(self.level), "palette_pin": self.palette, "mood_pin": self.mood, "off": sorted(self.off),
                    "held": [k for k in HOLDS if self.on(k)]}


SHAPE = {"ceiling": (V, U, X), "triangle": (TRI_TIP * 0.25, None, None), "screen": (SCREEN_X * 0, SCREEN_X, -SCREEN_X)}      # x is the DJ's left


def _hit(what, age, shape):
    """Brightness of a hit `age` beats after it: some light up at once, some travel."""
    v, u, x = shape
    fade = np.float32(math.exp(-age / HIT_BEATS * 2.5))
    ceiling = u is not None
    if what in ("flash", "white"):
        y = np.full(v.shape, fade, np.float32)
    elif what in ("to_back", "to_front"):
        where = v if what == "to_back" else 1 - v
        y = np.exp(-((where - age / 0.9) / 0.16) ** 2) * (age < 1.4)
    elif what == "out":
        y = np.exp(-((np.abs(u) - age / 0.8) / 0.2) ** 2) * (age < 1.2) if ceiling else v * 0
    elif what == "triangle":
        y = v * 0 if ceiling else np.full(v.shape, fade, np.float32)
    elif what in ("left", "right") and ceiling:
        y = fade * np.clip((x if what == "left" else -x) * 3, 0, 1)
    else:
        y = v * 0
    return y.astype(np.float32)[..., None]


def _blink(m, fast):
    """Flashes on the beat grid, never more than ten a second."""
    n = next(n for n in ((4, 3, 2, 1) if fast else (2, 1)) if n * m.bpm / 60 < 9.6)
    return (m.bar * 4 * n) % 1 < 0.4
