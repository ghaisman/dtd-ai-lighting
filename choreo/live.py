"""Runs a design on the real room, inside soundserver.py.

One `Stage` listens and conducts for all three surfaces; each surface then asks for its own
light at its own rate, a little ahead of the music to make up for the way to the lamps:

    ceiling and triangle   soundserver.EffectRunner (every design is an entry in the effects list)
    heads                  dmx.show.DMXShow, before its speed limits, master and blackout

The show steps back whenever an authored show plays or a person takes over a surface.
"""
from __future__ import annotations

import copy
import logging
import math
import threading
import time
from dataclasses import replace

import numpy as np

import config as cfg
from effects.base import Effect
from listen.types import Grid

from . import design
from .music import Heard, Reader
from .room import Rig
from .score import Conductor

log = logging.getLogger("choreo")
LEAD = {"ceiling": cfg.TRANSPORT_LATENCY_S, "triangle": cfg.TRIANGLE_BEAT_LEAD_S, "movers": cfg.MOVER_BEAT_LEAD_S}
TICK_S = 0.008                # the music is read at most this often
MIX = "mix"                   # effect name for cfg.CHOREO with different designs per surface
current: "Stage | None" = None


class Stage:
    def __init__(self, listener, director=None):
        self.ears, self.director = listener, director
        self.lock = threading.Lock()
        self.reader, self.conductor = Reader(), Conductor(seed=int(time.time()))
        self.music, self.score = self.reader.m, self.conductor.s
        self.look, self.pick = None, ""
        self.drawn = dict.fromkeys(LEAD, 0.0)
        self.rig = Rig()
        self.hit_t = 0.0
        self.due = None               # when a drop we know of will land
        self.landed = -1.0            # when the last known one did
        self.moved = 0.0
        self.effect = ""              # the entry of the effects list that is on

    def choose(self, pick: str) -> None:
        look = design.Look(pick)      # outside the lock: may load a module
        with self.lock:
            self.look, self.pick = look, pick
        log.info("Choreography: %s", pick)

    # ── what plays ────────────────────────────────────────────────────
    def _frame(self):
        return self.director.snapshot() if self.director is not None else None

    def _hear(self, now) -> Heard:
        g, sec, f = self.ears.grid(), self.ears.section(), self._frame()
        to_drop = math.inf
        if f is not None:
            if f.beat_reliable and f.timeline_conf >= 0.6 and f.bpm > 0:         # a song with its own beat grid
                g = Grid(f.last_beat_t, 60 / f.bpm, f.beat_count, f.beat_in_bar, 4, 0.98, 0.95, "song")
            if f.bars_to_drop >= 0:
                to_drop = f.bars_to_drop * 4
            drop_t = f.last_drop_t or -1.0                                       # heard, scheduled or pressed
            if to_drop < 8 and g.period > 0:
                self.due = now + to_drop * g.period
            elif self.due is not None:
                if abs(now - self.due) < 0.5:
                    self.landed = self.due                                       # the count ran out: this is the drop
                self.due = None
            if self.landed > 0 and -0.5 < drop_t - self.landed < 4:
                drop_t = self.landed                                             # and this its echo
            sec = replace(sec, drop_t=max(drop_t, self.landed))
        new = [h for h in list(self.ears.recent) if h.t > self.hit_t]
        if new:
            self.hit_t = max(h.t for h in new)
        return Heard(g, self.ears.levels, sec, tuple(new), to_drop)

    def draw(self, surface: str, now: float):
        """Light for one surface now. Safe to call from any thread."""
        with self.lock:
            if now - self.reader.m.t > TICK_S:
                self.music = self.reader.read(now, self._hear(now))
                self.score = self.conductor.read(self.music)
            dt = min(0.25, now - self.drawn[surface]) if self.drawn[surface] else 0.0
            self.drawn[surface] = now
            m = self.music.ahead(max(0.0, now - self.music.t) + LEAD[surface], dt)
            return self.look.draw(surface, m, copy.copy(self.score))

    # ── who is in charge ──────────────────────────────────────────────
    def leads(self, effect: str) -> bool:
        """Is this effect one of ours, and nothing with more right to the room playing?"""
        f = self._frame()
        return self.look is not None and effect in NAMES and not (f is not None and f.timecode == "HARD")

    def master(self, f) -> float:
        """The operator's master. The old show's own dimming before drops isn't ours, but the
        dark buttons are."""
        return float(f.operator_master) * (float(f.room_dim) if f.busk_hold else 1.0)

    def move(self, fixtures, now: float) -> bool:
        """Sets the heads for this frame, if the heads are ours. The caller finalizes and sends."""
        f = self._frame()
        if not self.leads(self.effect) or f is not None and (f.mode == "manual" or f.mover_override or f.blackout):
            return False
        heads = self.draw("movers", now)
        dt = min(0.25, now - self.moved)
        self.moved = now
        self.rig.apply(heads, fixtures, self.score.strobe, dt)
        return True


NAMES: dict[str, str] = {}            # effect name -> pick


def _effect(name: str):
    class Choreo(Effect):
        def __init__(self, wled, config):
            super().__init__(wled, config)
            from effects.led_show import LedShow
            self.authored = LedShow(wled, config)     # draws the ceiling of authored shows

        def set_show_frame(self, frame):
            self.authored.set_show_frame(frame)

        def on_enter(self):
            current.effect = self.name
            if current.pick != NAMES[self.name]:
                current.choose(NAMES[self.name])

        def on_exit(self):
            current.effect = ""

        def update(self, state):
            if not current.leads(self.name):
                return self.authored.update(state)
            light = current.draw("ceiling", time.perf_counter())
            self.wled.set_pixels((light * 255 + 0.5).astype(np.uint8))
    Choreo.name = name
    return Choreo


def triangle(renderer) -> None:
    light = current.draw("triangle", time.perf_counter())
    renderer.wled.set_pixels((light[None] * 255 + 0.5).astype(np.uint8))


def start(listener, director, effects: dict) -> str:
    """Adds every design to the effects list. Returns the one config.py asks for, "" for none."""
    global current
    current = Stage(listener, director)
    want = str(getattr(cfg, "CHOREO", "") or "").replace(" ", "")
    NAMES.update({n: n for n in design.names() if n != "plain" or want == "plain"})
    if "," in want:
        NAMES[MIX] = want
    for n in NAMES:
        effects[n] = _effect(n)
        cfg.EFFECT_HTTP_FPS[n] = 72
    if want and "," not in want and want not in NAMES:
        log.error("config.CHOREO is %r, but the designs are %s", want, ", ".join(NAMES))
        return ""
    return MIX if "," in want else want
