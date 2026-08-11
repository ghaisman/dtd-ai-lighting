"""
dmx.show — the DMX show runner.

A thread that, at DMX_FPS, snapshots the analyzed audio plus (when one is
running) the Director's ShowFrame, decides what each layer should be doing,
renders the moving heads and the two lasers, and ships every universe over
Art-Net.

Two layers, resolved fresh every frame:

  * movers — blackout wins outright; then the operator (manual mode, or an
    override naming EITHER a manual scene or an auto program); then whatever
    the Director's look asked for. The old manual-drop overlay still fires for
    MANUAL scenes — they have no drop language of their own — but never over an
    auto program: `drop_slam` reads the same drop envelope and driving it twice
    would just fight itself.
  * lasers — dark unless armed, un-blacked-out, above the master threshold AND
    a cue asked to emit. MANUAL mode takes this layer too (the mode switch is
    "who drives movers AND lasers"): in manual the operator's cue override is
    the only thing that emits, never the Director's look-driven cue. The
    per-frame order (reset_defaults -> set_gate -> render_cue -> blit) is not
    optional: set_gate is what derives armed/emit_ok for that frame, render_cue
    turns a raising cue into a dark frame instead of half-written state, and
    blit re-asserts every safety clamp on the way out.

With no Director attached everything degrades to the pre-Director behaviour:
the manual cue list drives the movers, the lasers stay gated off every frame,
and the beat/pulse edges come from the local phase-wrap detector.

Fixtures (heads, lasers) and look instances (scenes, programs, cues) are
LONG-LIVED. Rebuilding any of them per frame would wipe the state they are
built on — the fixture's slew memory, a program's phase integrators, a cue's
last-seen counters — and the show would visibly stutter every frame.
"""
from __future__ import annotations

import logging
import threading
import time

import config as cfg
from .artnet import ArtNetLink
from .fixtures import load_moving_heads, universes_used, zones_of
from .laser import LASER_CUES, load_lasers, render_cue
from .mover_programs import MOVER_PROGRAMS
from .scenes import SCENES, DropStrobe

log = logging.getLogger("dmxshow")


def _drop_window() -> float:
    """Manual-scene drop-overlay length. DROP_BURST_S == BERSERK_DROP_S by
    design (config keeps them equal), so the LED berserk and this overlay end
    on the same frame."""
    return float(getattr(cfg, "DROP_BURST_S", getattr(cfg, "BERSERK_DROP_S", 2.6)))


# Looks the manual-drop overlay may NEVER replace, whichever path selected
# them. `blackout` is the operator saying "heads dark"; the overlay is full
# dimmer + full strobe on all eight, which is the exact opposite. The panic
# latch has always been protected — this protects the same scene reached
# through an operator override, through manual mode, and through the legacy
# no-director cue list (DMX.md: "Blackout is nobody's to override").
_NEVER_OVERLAID = ("blackout",)


def _overlayable(name) -> bool:
    return str(name) not in _NEVER_OVERLAID


class ShowContext:
    """Everything a scene, program or laser cue reads for one frame."""
    def __init__(self, heads, zones, lasers=None):
        self.heads = heads
        self.zones = zones
        self.lasers = lasers if lasers is not None else []
        self.state = None
        self.show = None            # Director ShowFrame (None = no director)
        self.now = 0.0
        self.dt = 0.0
        self.pulse = False          # edge: a new amplitude pulse this frame
        self.pulse_rate = 0.0
        self.beat = False           # edge: grid beat, only when confident
        self.drop_age = 1e9         # seconds since last drop

    def zone(self, name):
        return self.zones.get(name, [])


class DMXShow(threading.Thread):
    def __init__(self, shared, director=None) -> None:
        super().__init__(daemon=True, name="DMXShow")
        self.shared = shared
        self.director = director
        # NOTE: this shadows threading.Thread._stop, so join() on a DMXShow
        # raises TypeError. Nothing joins it (stop() + daemon exit is the
        # shutdown path); renaming the field is its own change.
        self._stop = threading.Event()
        self._lock = threading.Lock()

        self.heads = load_moving_heads()
        self.lasers = load_lasers()
        self._universes = sorted(set(universes_used(self.heads))
                                 | {las.universe for las in self.lasers})
        self._buffers = {u: bytearray(512) for u in self._universes}
        self._ctx = ShowContext(self.heads, zones_of(self.heads), self.lasers)
        self._link = ArtNetLink(cfg.ARTNET_IP, cfg.ARTNET_PORT)

        # Scene state (the manual cue list — unchanged)
        self._scene = None
        self._scene_name = None
        self._drop_overlay = DropStrobe()      # used during a manual-drop window

        # Director-driven looks: one long-lived instance per name, entered on
        # switch — the same contract the manual cue list has always had.
        self._mover_cache: dict = {}
        self._cue_cache: dict = {}
        self._active_mover = None
        self._active_mover_name = None
        self._active_cue = None
        self._active_cue_name = None
        self._render_mover_name = None         # incl. the drop overlay
        self._bad_mover_name = None            # so a bad name warns once, not
        self._bad_cue_name = None              #   40x per second

        # Trigger-edge state
        self._seen_pulse_t = 0.0
        self._prev_phase = 0.0
        self._seen_beat_count = None           # None = adopt on the first frame
        self._seen_pulse_count = None          #   so entering never fakes a beat
        self._last_t = time.perf_counter()

        self.set_scene(getattr(cfg, "DMX_DEFAULT_SCENE", "ambient_wash"))
        log.info("DMXShow: %d heads + %d lasers across universes %s -> Art-Net "
                 "%s:%d (director %s)",
                 len(self.heads), len(self.lasers), self._universes,
                 cfg.ARTNET_IP, cfg.ARTNET_PORT,
                 "attached" if director is not None else "absent")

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

    # ── Look resolution ───────────────────────────────────────────────
    def _mover_instance(self, name):
        """(instance, from_scenes) for a mover look name, or (None, False) when
        it is in neither registry. Overrides may name a manual SCENE or an auto
        PROGRAM — the Director validates against both — and which registry it
        came from decides whether the manual-drop overlay may steal the frame."""
        klass = SCENES.get(name)
        manual = klass is not None
        if klass is None:
            klass = MOVER_PROGRAMS.get(name)
        if klass is None:
            if name != self._bad_mover_name:
                log.warning("Unknown mover look %r - keeping the manual scene",
                            name)
                self._bad_mover_name = name
            return None, False
        inst = self._mover_cache.get(name)
        if inst is None:
            try:
                inst = klass()
            except Exception as e:  # noqa: BLE001
                log.exception("mover look %r failed to build: %s", name, e)
                return None, False
            self._mover_cache[name] = inst
        return inst, manual

    def _select_mover(self, inst, name) -> None:
        """enter() the look when it actually changes (never per frame)."""
        if inst is self._active_mover:
            return
        self._active_mover, self._active_mover_name = inst, name
        if inst is None:
            return
        try:
            inst.enter(self._ctx)
        except Exception as e:  # noqa: BLE001
            log.exception("mover look %r enter failed: %s", name, e)

    def _select_cue(self, name):
        """Cached laser cue instance, entered on switch. An unknown name
        resolves to `off` — the only cue that is safe by definition."""
        want = name if name in LASER_CUES else "off"
        if want != name:
            if name != self._bad_cue_name:
                log.warning("Unknown laser cue %r - lasers off", name)
                self._bad_cue_name = name
        klass = LASER_CUES.get(want)
        if klass is None:
            return None
        inst = self._cue_cache.get(want)
        if inst is None:
            try:
                inst = klass()
            except Exception as e:  # noqa: BLE001
                log.exception("laser cue %r failed to build: %s", want, e)
                return None
            self._cue_cache[want] = inst
        if inst is not self._active_cue:
            self._active_cue, self._active_cue_name = inst, want
            try:
                inst.enter(self._ctx)
            except Exception as e:  # noqa: BLE001
                log.exception("laser cue %r enter failed: %s", want, e)
        return inst

    def _resolve_mover(self, frame, scene, scene_name):
        """(instance, name, manual) for this frame's mover look.

        The third element is what licenses the manual-drop overlay to take the
        frame. Every path runs it through `_overlayable`, so the Blackout scene
        keeps the heads dark no matter how it was selected."""
        if frame is None:
            return scene, scene_name, _overlayable(scene_name)
        if frame.blackout:
            # Panic is not a look the drop overlay may steal (manual=False).
            inst, _from_scenes = self._mover_instance("blackout")
            return inst, "blackout", False
        if frame.mover_override:
            inst, manual = self._mover_instance(frame.mover_override)
            if inst is not None:
                return (inst, frame.mover_override,
                        manual and _overlayable(frame.mover_override))
        elif frame.mode != "manual":
            inst, manual = self._mover_instance(frame.mover_program)
            if inst is not None:
                return (inst, frame.mover_program,
                        manual and _overlayable(frame.mover_program))
        # Manual mode, or a name we could not resolve: the operator's scene.
        return scene, scene_name, _overlayable(scene_name)

    def _resolve_cue(self, frame) -> str:
        """Laser cue name for this frame. Disarmed / blacked out / no director
        all mean `off` — the fixture gate enforces it too, but asking for a
        live cue we intend to gate away would only make the logs lie.

        MANUAL takes BOTH layers, the same way it takes the movers: the mode
        switch is advertised as "who drives movers + lasers", so in manual the
        lasers follow the operator's cue or nothing at all. `frame.laser_cue`
        is the Director's look talking, and in manual the Director is not
        conducting this layer — without this, arming plus a detected drop puts
        `drop_burst` on the wire that no operator asked for."""
        if frame is None or frame.blackout or not frame.laser_armed:
            return "off"
        if frame.laser_override:
            return frame.laser_override
        if frame.mode == "manual":
            return "off"
        return frame.laser_cue or "off"

    # ── What is ACTUALLY on the wire (for /status) ────────────────────
    def current_mover(self):
        """Name of the mover look being rendered right now — the resolved one,
        which is not always `frame.mover_program`: an override, manual mode,
        the blackout scene and the manual-drop overlay all land here."""
        return self._render_mover_name

    def current_cue(self):
        """Name of the laser cue being rendered right now (`off` when gated)."""
        return self._active_cue_name

    # ── Frame loop ────────────────────────────────────────────────────
    def _update_triggers(self, state, frame, now: float) -> None:
        c = self._ctx
        c.state = state
        c.show = frame
        c.now = now
        c.dt = max(1e-4, now - self._last_t)
        self._last_t = now
        c.pulse_rate = state.pulse_rate

        if frame is not None:
            # One authority for the whole room: the Director already decided
            # what counts as a beat (trusted grid wrap) and what counts as a
            # pulse. We only look for its counters CHANGING, so a dropped frame
            # costs an accent instead of desyncing us from the LEDs.
            beat_n, pulse_n = int(frame.beat_count), int(frame.pulse_count)
            if self._seen_beat_count is None:
                self._seen_beat_count, self._seen_pulse_count = beat_n, pulse_n
            c.beat = beat_n != self._seen_beat_count
            c.pulse = pulse_n != self._seen_pulse_count
            self._seen_beat_count, self._seen_pulse_count = beat_n, pulse_n
            # Keep the local detectors primed, so if the Director ever goes
            # away mid-set we resume from the real phase instead of firing a
            # phantom beat on the first frame back.
            self._prev_phase = state.beat_phase
            self._seen_pulse_t = max(self._seen_pulse_t, state.last_pulse_t)
            # The Director's drop timeline folds in operator drops as well.
            last_drop_t = (float(frame.last_drop_t) if frame.last_drop_t > 0
                           else float(state.last_drop_t))
        else:
            # Pulse edge (beat-free) — same latch the LED effects use.
            c.pulse = state.last_pulse_t > self._seen_pulse_t
            if c.pulse:
                self._seen_pulse_t = state.last_pulse_t

            # Grid beat edge, only trusted when the clock is confident.
            c.beat = False
            if state.grid_confidence >= 0.4 and state.bpm > 0:
                ph = state.beat_phase
                if ph + 1e-6 < self._prev_phase:      # phase wrapped -> new beat
                    c.beat = True
                self._prev_phase = ph
            else:
                self._prev_phase = state.beat_phase
            last_drop_t = float(state.last_drop_t)

        c.drop_age = (now - last_drop_t) if last_drop_t > 0 else 1e9

    def _frame(self, state, frame, now: float) -> None:
        """Render and ship exactly one DMX frame from an already-taken pair of
        snapshots. run() owns only the clock; everything that decides what goes
        on the wire lives here, so the sim can drive the REAL frame body
        (tests/test_show_sim.py) instead of a copy that can drift from it."""
        self._update_triggers(state, frame, now)

        master = float(frame.grand_master) if frame is not None else 1.0
        blackout = bool(frame.blackout) if frame is not None else False
        armed = bool(frame.laser_armed) if frame is not None else False

        # ── Pick this frame's looks ──────────────────────────────────────
        with self._lock:
            scene, scene_name = self._scene, self._scene_name
        inst, name, manual_look = self._resolve_mover(frame, scene, scene_name)
        self._select_mover(inst, name)
        active = inst
        # A manual drop overlays the coordinated DROP look for the same
        # window as the LED berserk — but only over a MANUAL scene. The
        # auto programs read the same drop envelope themselves, and
        # blackout is nobody's to override.
        overlay = (manual_look and not blackout
                   and self._ctx.drop_age < _drop_window())
        if overlay:
            active = self._drop_overlay
        self._render_mover_name = (
            getattr(self._drop_overlay, "name", "drop_strobe") if overlay
            else name)
        cue = self._select_cue(self._resolve_cue(frame))

        # ── Render ───────────────────────────────────────────────────────
        for h in self.heads:
            h.reset_defaults()
        for las in self.lasers:
            las.reset_defaults()
            # MANDATORY every frame: this is what derives armed/emit_ok,
            # and a fixture that never sees it can never emit.
            las.set_gate(armed, blackout, master)

        try:
            if active is not None:
                active.render(self._ctx)
        except Exception as e:  # noqa: BLE001
            log.exception("scene render error: %s", e)
        if cue is not None:
            render_cue(cue, self._ctx)   # a raising cue renders DARK

        # ── Output ───────────────────────────────────────────────────────
        for h in self.heads:
            h.finalize(self._ctx.dt, master=master, blackout=blackout)
            h.blit(self._buffers)
        for las in self.lasers:
            las.blit(self._buffers)      # final safety gate lives in here
        for u in self._universes:
            self._link.send(u, bytes(self._buffers[u]))

    def _blackout_exit(self, repeats: int = 3, gap_s: float = 0.025) -> None:
        """Blackout on exit so fixtures don't hold their last frame. The
        all-zero universe write covers the lasers too (CH1 = 0 = dark).

        Sent REPEATEDLY. Art-Net is unacknowledged UDP over a Wi-Fi adapter and
        the node refreshes whatever it last received, so a single lost datagram
        would leave the heads — and, far worse, two shutterless lasers — holding
        the last look with the show process already gone. Everything else in
        this thread survives loss by re-sending 40x a second; the one frame that
        cannot afford to be dropped was the one frame sent once.
        laser_test.finish() has always done this on the same fixtures."""
        for las in self.lasers:
            las.reset_defaults()
        for i in range(max(1, repeats)):
            if i:
                time.sleep(max(0.0, gap_s))
            for u in self._universes:
                self._link.send(u, bytes(512))
        self._link.close()

    def run(self) -> None:
        log.info("DMXShow thread started.")
        period = 1.0 / max(1, cfg.DMX_FPS)
        next_t = time.perf_counter()
        try:
            while not self._stop.is_set():
                now = time.perf_counter()
                if now < next_t:
                    time.sleep(max(0.0, next_t - now))
                next_t += period
                if time.perf_counter() - next_t > period * 4:
                    next_t = time.perf_counter() + period

                state = self.shared.snapshot()
                frame = (self.director.snapshot()
                         if self.director is not None else None)
                self._frame(state, frame, time.perf_counter())
        finally:
            # try/finally, not a trailing block: an exception escaping the loop
            # must still blank the rig rather than leave it lit forever.
            self._blackout_exit()
        log.info("DMXShow thread exiting.")
