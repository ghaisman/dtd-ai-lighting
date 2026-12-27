"""The second room, for comparing two versions of a show: drawn by the lighting software, shown by the visualizer.

Runs inside the lighting software, but only when the visualizer started it (show_runner.py), and sends to the visualizer's
own address and nowhere else. So the version that isn't playing can't reach a lamp.

One line in both directions, small packets on this computer:
    here -> visualizer    b"{" JSON: what plays, which versions there are (ten times a second)
                          b"L" + ceiling, triangle, DMX window: the second room, only while somebody compares
                          its LED screen goes to a port of its own, as DDP like the first one's
    visualizer -> here    JSON: {"watch": true}, again and again while somebody compares
                          {"ghost": true}, the same while somebody looks at the ghost over the booth: a light that isn't built yet,
                          drawn from choreo/songs/<song>_ghost.py where there is one, and sent to a port of its own
                          {"version": .., "against": ..}, see Stage.prefer in choreo/live.py
"""
from __future__ import annotations

import importlib.util
import json
import logging
import socket
import threading
import time

import numpy as np

import config as cfg

from . import receiver as rx

log = logging.getLogger("visualizer")
LIGHTS_HZ, SCREEN_HZ = 60, cfg.MATRIX_FPS
TELL_S = 0.1
WATCHED_S = 1.5                # without a word for so long nobody compares any more


class Second(threading.Thread):
    def __init__(self, line=(rx.HOST, rx.LINE_PORT), screen=(rx.HOST, rx.SECOND_SCREEN_PORT)):
        super().__init__(daemon=True, name="viz-second")
        if not all(host.startswith("127.") for host, _ in (line, screen)):
            raise ValueError("the second room stays on this computer")
        self.line, self.to_screen = line, screen
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((rx.HOST, 0))
        window = rx.load_room()["dmx_window"]
        self.window = slice(window["first"] - 1, window["first"] - 1 + window["count"])
        self.halt = threading.Event()
        self.watched = 0.0                    # somebody compares until then
        self.haunted = 0.0                    # somebody looks at the ghost until then
        self.ghosts: dict = {}                # song -> its draw(seconds), or None
        self.guard = None
        self.shows = None                     # which song and version the rig below belongs to
        self.drawn = dict.fromkeys(("ceiling", "triangle", "movers", "screen"), 0.0)

    def run(self) -> None:
        lights = screen = ghost = told = trouble = 0.0
        while not self.halt.is_set():
            now, stage = time.perf_counter(), self.stage()
            wait = TELL_S
            try:
                if stage is not None:
                    if now >= told:
                        told = now + TELL_S
                        self.sock.sendto(json.dumps(self.tell(stage)).encode(), self.line)
                    if now < self.watched:
                        if now >= lights:
                            self.lights(stage, now)
                            lights = self._next(lights, LIGHTS_HZ, now)
                        elif now >= screen:                    # never both in one go: the real lights want their turn
                            self.screen(stage, now)
                            screen = self._next(screen, SCREEN_HZ, now)
                        wait = min(told, lights, screen) - time.perf_counter()
                    if now < self.haunted:
                        if now >= ghost:
                            self.ghost(stage, now)
                            ghost = self._next(ghost, SCREEN_HZ, now)
                        wait = min(wait, ghost - time.perf_counter(), told - time.perf_counter())
                if self.listen(stage, max(0.001, wait)):
                    told = 0.0                                 # a change is told at once
            except OSError:
                self.halt.wait(0.05)                           # nobody listens: keep trying
            except Exception:  # noqa: BLE001 - whatever happens here must not end the show
                if time.perf_counter() - trouble > 10:
                    trouble = time.perf_counter()
                    log.exception("The second room could not be drawn.")
                self.halt.wait(0.2)

    @staticmethod
    def _next(due: float, hz: float, began: float) -> float:
        """When the next one is due. A computer that is short of time draws fewer: the real lights come first."""
        now = time.perf_counter()
        took = now - began
        return max(due + 1 / hz, now + 2 * took if took > 0.4 / hz else now - 0.5 / hz)

    def stage(self):
        from choreo import live
        return live.current

    # ── the line ──────────────────────────────────────────────────────
    def tell(self, stage) -> dict:
        now, leads = stage._premade(), stage.leads(stage.effect)
        why = "" if now and leads else "Something from the old dashboard has the lights." if not leads else "No song with a premade show is playing."
        return {**(now or {}), "why": why, "ghost": bool(leads and stage.song and self.haunts(stage.song[0]))}

    def listen(self, stage, wait: float) -> bool:
        """Waits so long for a word, less if one comes. True if something was changed."""
        self.sock.settimeout(wait)
        try:
            said = json.loads(self.sock.recv(4096))
        except (TimeoutError, socket.timeout, ValueError):
            return False
        if said.get("watch"):
            self.watched = time.perf_counter() + WATCHED_S
        if said.get("ghost"):
            self.haunted = time.perf_counter() + WATCHED_S
        if stage is not None and "version" in said:
            wrong = stage.prefer(said["version"], said.get("against"))
            if wrong:
                log.warning("Compare: %s", wrong)
            return True
        return False

    # ── the lights ────────────────────────────────────────────────────
    def _beside(self, stage, surface, now):
        dt = min(0.25, now - self.drawn[surface]) if self.drawn[surface] else 0.0
        self.drawn[surface] = now
        return stage.beside(surface, now, dt), dt

    def lights(self, stage, now: float) -> None:
        from choreo.room import Rig
        from dmx.fixtures import load_moving_heads
        (c, _), (t, _), (h, dt) = (self._beside(stage, k, time.perf_counter()) for k in ("ceiling", "triangle", "movers"))
        if c is None or t is None or h is None:
            return                            # nothing to compare: the visualizer sees the silence
        song = stage.song
        which = song and (song[0], stage.other(song[0]))
        if which != self.shows:               # other heads: they are where this version has them, not on the way there
            self.shows, self.rig, self.heads, self.buffers = which, Rig(), load_moving_heads(), {u: bytearray(512) for u in range(1 + max(r[1] for r in cfg.DMX_MOVING_HEADS))}
        f = stage._frame()
        gain, dark = (stage.master(f), bool(f.blackout)) if f is not None else (1.0, False)
        dim = [min(1.0, max(0.0, float(getattr(f, f"dim_{k}", 1.0)))) for k in ("ceiling", "triangle", "movers")]
        self.rig.apply(h[0], self.heads, h[1], dt)
        for head in self.heads:
            head.finalize(dt, master=gain * dim[2], blackout=dark)
            head.blit(self.buffers)
        leds = [np.zeros(x[0].shape, np.uint8) if dark else ((x[0] * 255 + 0.5).astype(np.uint8) * min(1.0, gain * d)).astype(np.uint8) for x, d in ((c, dim[0]), (t, dim[1]))]
        self.sock.sendto(b"L" + leds[0].tobytes() + leds[1].tobytes() + bytes(self.buffers[0][self.window]), self.line)

    def screen(self, stage, now: float) -> None:
        from choreo.screens.output import Guard, send, wire
        drawn, _ = self._beside(stage, "screen", now)
        if drawn is None:
            return
        (light, may), f = drawn, stage._frame()
        if f is not None and f.blackout:
            light = light * 0
        self.guard = self.guard or Guard()
        may = may or stage.desk.on("strobe") or stage.desk.on("strobe_fast")
        send(wire(self.guard(light, now, may), cfg.MATRIX_BRIGHTNESS * (stage.master(f) if f is not None else 1.0)), self.to_screen)

    def haunts(self, slug: str) -> bool:
        """Are there pictures for the ghost in this song?"""
        if slug not in self.ghosts:
            name = f"choreo.songs.{slug}_ghost"
            self.ghosts[slug] = importlib.import_module(name).draw if importlib.util.find_spec(name) else None
        return self.ghosts[slug] is not None

    def ghost(self, stage, now: float) -> None:
        from choreo.live import LEAD
        from choreo.screens.output import send, wire
        song, f = stage.song, stage._frame()
        if song is None or not stage.leads(stage.effect) or (f is not None and f.blackout):
            return                            # the visualizer sees the silence
        slug, at = song
        if self.haunts(slug):
            light = self.ghosts[slug](at + now - stage.song_t + LEAD["screen"])
            send(wire(light, stage.master(f) if f is not None else 1.0), (rx.HOST, rx.GHOST_PORT))

    def stop(self) -> None:
        self.halt.set()
