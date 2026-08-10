"""
dmx.show — the DMX show runner.

A thread that, at DMX_FPS, snapshots the analyzed audio, runs the active scene
to compute every moving head's DMX, and ships each universe over Art-Net. It
also derives the beat-free trigger signals scenes rely on (pulse edge, grid
beat when confident, drop age) and overlays a coordinated DROP look on a manual
drop — mirroring the LED "berserk" so the whole room hits together.
"""
from __future__ import annotations

import logging
import threading
import time

import config as cfg
from .artnet import ArtNetLink
from .fixtures import load_moving_heads, universes_used, zones_of
from .scenes import SCENES, DropStrobe

log = logging.getLogger("dmxshow")


class ShowContext:
    """Everything a scene reads for one frame."""
    def __init__(self, heads, zones):
        self.heads = heads
        self.zones = zones
        self.state = None
        self.now = 0.0
        self.dt = 0.0
        self.pulse = False          # edge: a new amplitude pulse this frame
        self.pulse_rate = 0.0
        self.beat = False           # edge: grid beat, only when confident
        self.drop_age = 1e9         # seconds since last drop

    def zone(self, name):
        return self.zones.get(name, [])


class DMXShow(threading.Thread):
    def __init__(self, shared) -> None:
        super().__init__(daemon=True, name="DMXShow")
        self.shared = shared
        self._stop = threading.Event()
        self._lock = threading.Lock()

        self.heads = load_moving_heads()
        self._universes = sorted(universes_used(self.heads))
        self._buffers = {u: bytearray(512) for u in self._universes}
        self._ctx = ShowContext(self.heads, zones_of(self.heads))
        self._link = ArtNetLink(cfg.ARTNET_IP, cfg.ARTNET_PORT)

        # Scene state
        self._scene = None
        self._scene_name = None
        self._drop_overlay = DropStrobe()      # used during a manual-drop window

        # Trigger-edge state
        self._seen_pulse_t = 0.0
        self._prev_phase = 0.0
        self._last_t = time.perf_counter()

        self.set_scene(getattr(cfg, "DMX_DEFAULT_SCENE", "ambient_wash"))
        log.info("DMXShow: %d heads across universes %s -> Art-Net %s:%d",
                 len(self.heads), self._universes, cfg.ARTNET_IP, cfg.ARTNET_PORT)

    # ── Control ───────────────────────────────────────────────────────
    def set_scene(self, name: str) -> bool:
        if name not in SCENES:
            log.warning("Unknown DMX scene %r; have %s", name, list(SCENES))
            return False
        with self._lock:
            self._scene = SCENES[name]()
            self._scene_name = name
            try:
                self._scene.enter(self._ctx)
            except Exception as e:  # noqa: BLE001
                log.exception("scene enter failed: %s", e)
        log.info("DMX scene -> %s", name)
        return True

    def current_scene(self):
        return self._scene_name

    def scene_list(self):
        from .scenes import SCENE_ORDER
        return SCENE_ORDER

    def stop(self) -> None:
        self._stop.set()

    # ── Frame loop ────────────────────────────────────────────────────
    def _update_triggers(self, state, now: float) -> None:
        c = self._ctx
        c.state = state
        c.now = now
        c.dt = max(1e-4, now - self._last_t)
        self._last_t = now

        # Pulse edge (beat-free) — same latch the LED effects use.
        c.pulse = state.last_pulse_t > self._seen_pulse_t
        if c.pulse:
            self._seen_pulse_t = state.last_pulse_t
        c.pulse_rate = state.pulse_rate

        # Grid beat edge, only trusted when the clock is confident.
        c.beat = False
        if state.grid_confidence >= 0.4 and state.bpm > 0:
            ph = state.beat_phase
            if ph + 1e-6 < self._prev_phase:      # phase wrapped -> new beat
                c.beat = True
            self._prev_phase = ph
        else:
            self._prev_phase = state.beat_phase

        c.drop_age = (now - state.last_drop_t) if state.last_drop_t > 0 else 1e9

    def run(self) -> None:
        log.info("DMXShow thread started.")
        period = 1.0 / max(1, cfg.DMX_FPS)
        next_t = time.perf_counter()
        while not self._stop.is_set():
            now = time.perf_counter()
            if now < next_t:
                time.sleep(max(0.0, next_t - now))
            next_t += period
            if time.perf_counter() - next_t > period * 4:
                next_t = time.perf_counter() + period

            state = self.shared.snapshot()
            now = time.perf_counter()
            self._update_triggers(state, now)

            for h in self.heads:
                h.reset_defaults()

            # A manual drop overlays the coordinated DROP look for the same
            # window as the LED berserk, whatever scene is selected.
            with self._lock:
                scene = self._scene
            active = scene
            if self._ctx.drop_age < getattr(cfg, "BERSERK_DROP_S", 2.6):
                active = self._drop_overlay
            try:
                if active is not None:
                    active.render(self._ctx)
            except Exception as e:  # noqa: BLE001
                log.exception("scene render error: %s", e)

            for h in self.heads:
                h.blit(self._buffers)
            for u in self._universes:
                self._link.send(u, bytes(self._buffers[u]))

        # Blackout on exit so fixtures don't hold their last frame.
        for u in self._universes:
            self._link.send(u, bytes(512))
        self._link.close()
        log.info("DMXShow thread exiting.")
