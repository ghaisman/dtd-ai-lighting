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

FAULT CONTAINMENT. This thread failing is not like other threads failing: an
Art-Net node holds whatever frame it last received, so a dead DMX thread does
not go dark and does not raise anything anyone sees — the movers simply FREEZE
mid-show in a pose that looks completely deliberate, while the process stays up
and /status keeps reporting a running scene. So the rules here are strict:

  * nothing escapes _frame(). The whole body is guarded, not just the scene
    render; a faulted frame ships Blackout-safe defaults and the loop
    continues. Fault logging is rate-limited, because the fault that matters
    is a persistent one and 40 tracebacks a second buries the first.
  * run()'s loop cannot be ended by a snapshot from another thread either.
  * `health()` is the honest answer to "is this still driving the rig?" —
    both the thread being gone AND the loop being stalled. soundserver's
    DMXSupervisor polls it, restarts on death (rate-limited), and surfaces
    the state as a red chip on the dashboard.
  * a ring buffer of the last DMX_FLIGHT_FRAMES frames (look, drop phase,
    total dimmer, exception) is dumped to logs/dmx_flight.json on a watchdog
    restart or a panic, so the next occurrence on the rig is diagnosable
    without anyone being at the laptop when it happens.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections import deque

import config as cfg
from choreo import live as choreo_live
from .artnet import ArtNetLink
from .fixtures import _clip01, load_moving_heads, universes_used, zones_of
from .laser import LASER_CUES, load_lasers, render_cue
from .mover_programs import (MOVER_PROGRAMS, STROBE_MAX, _apron_prog,
                             _crown, _cross, _fan, _fan_tight, _focus, _pos,
                             _sky, _wall)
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


# v4 BUSKING §1.7: the r2 pose vocabulary, program-space (i, n) -> (pan,
# tilt) — the movers' own pose table, so a pinned WALL is the same WALL the
# programs speak. APRON is resolved separately (raw calibrated zone).
_BUSK_POSES = {"wall": _wall, "fan": _fan, "fan_tight": _fan_tight,
               "cross": _cross, "crown": _crown, "focus": _focus,
               "sky": _sky}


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
        # NOT `_stop`: that name is threading.Thread's own bookkeeping. Binding
        # an Event over it made join() raise TypeError, and — the reason this
        # was finally renamed — it made `is_alive()` raise TypeError too, but
        # ONLY once the thread had actually finished: _wait_for_tstate_lock
        # calls self._stop() on a dead thread. So the one question a watchdog
        # has to ask ("is the DMX thread still running?") was un-askable in
        # exactly the state it needed to detect. Everything below assumes it
        # can be asked.
        self._stopped = threading.Event()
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

        # ── Health + flight recorder ──────────────────────────────────────
        # The rig symptom this exists for is a mover that stops moving. From
        # the outside that looks the same whether the thread died, a program
        # threw every frame, or the choreography genuinely asked for stillness
        # — so record enough per frame to tell those three apart afterwards.
        self.frames = 0                        # monotonic: the liveness proof
        self.faults = 0                        # frames the catch-all swallowed
        self.last_frame_t = 0.0                # perf_counter of the last frame
        self.last_fault = None                 # (t, where, repr) or None
        self._flight = deque(maxlen=int(getattr(cfg, "DMX_FLIGHT_FRAMES", 100)))
        self._fault_log_t = -1e9               # rate-limit clock
        self._fault_suppressed = 0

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
        self._stopped.set()

    # ── Health (what the supervisor polls) ────────────────────────────
    def health(self) -> dict:
        """A snapshot the watchdog and /status can both read without touching
        thread internals. `alive` is the thread; `stalled` is the frame loop —
        a thread that is up but has not shipped a frame in DMX_STALL_S is just
        as dark as one that died, and only this distinguishes them."""
        now = time.perf_counter()
        age = (now - self.last_frame_t) if self.last_frame_t > 0.0 else -1.0
        stall_s = float(getattr(cfg, "DMX_STALL_S", 2.0))
        return {
            "alive": self.is_alive(),
            "stopping": self._stopped.is_set(),
            "frames": self.frames,
            "faults": self.faults,
            "frame_age_s": age,
            "stalled": age > stall_s,
            "last_fault": self.last_fault,
        }

    # ── Flight recorder ───────────────────────────────────────────────
    def _record(self, program, phase, dimmer_sum: int, exc) -> None:
        self._flight.append({
            "t": round(time.time(), 3),
            "frame": self.frames,
            "program": program,
            "phase": phase,
            "dimmer_sum": dimmer_sum,
            "exc": exc,
        })

    def _dimmer_sum(self) -> int:
        """Total dimmer byte across the rig — the cheapest 'is anything lit'
        number there is, and the one that separates 'frozen but lit' from
        'frozen and black' when reading a flight dump."""
        total = 0
        for h in self.heads:
            try:
                total += int(h.ch[h.DIMMER])
            except Exception:  # noqa: BLE001
                pass
        return total

    def dump_flight(self, path: str | None = None) -> str | None:
        """Write the last DMX_FLIGHT_FRAMES frames to logs/dmx_flight.json.

        Called on a watchdog restart and on a panic, because the whole point
        is that the NEXT occurrence on the rig is diagnosable without anyone
        being at the laptop when it happens. Never raises: a diagnostic that
        can take the show down with it is worse than no diagnostic."""
        path = path or str(getattr(cfg, "DMX_FLIGHT_PATH",
                                   os.path.join("logs", "dmx_flight.json")))
        try:
            d = os.path.dirname(path)
            if d:
                os.makedirs(d, exist_ok=True)
            payload = {
                "written": time.time(),
                "health": self.health(),
                "scene": self._scene_name,
                "render_mover": self._render_mover_name,
                "cue": self._active_cue_name,
                "frames": list(self._flight),
            }
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=1, default=str)
            log.warning("DMX flight recorder written to %s (%d frames)",
                        path, len(self._flight))
            return path
        except Exception as e:  # noqa: BLE001
            log.warning("could not write DMX flight recorder: %s", e)
            return None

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
        """Render and ship exactly one DMX frame — the guarded entry point.

        NOTHING may escape this method. Before the catch-all existed, only
        `active.render()` was protected, so an exception anywhere else in the
        body — the trigger read, look resolution, reset_defaults, the laser
        gate, finalize, blit — escaped _frame, escaped run()'s loop, and hit
        run()'s `finally`, which blacked out the rig and let the thread die.
        The process stayed up and /status kept reporting a scene, so the only
        visible symptom was movers that froze mid-show and never came back.

        A frame that faults now paints Blackout-safe defaults for THAT frame
        and the loop continues. Logging is rate-limited because the fault that
        matters is a persistent one, and 40 tracebacks a second buries it.
        """
        try:
            self._render_frame(state, frame, now)
        except Exception as e:  # noqa: BLE001
            self._frame_fault(e)
        finally:
            self.frames += 1
            self.last_frame_t = time.perf_counter()

    def _frame_fault(self, exc: BaseException) -> None:
        """One faulted frame: count it, record it, log it (rate-limited), and
        put a known-safe frame on the wire rather than whatever half-written
        state the exception left in the buffers."""
        self.faults += 1
        self.last_fault = (time.time(), self._render_mover_name, repr(exc))
        self._record(self._render_mover_name, "FAULT", 0, repr(exc))

        every = float(getattr(cfg, "DMX_FAULT_LOG_EVERY_S", 5.0))
        t = time.perf_counter()
        if t - self._fault_log_t >= every:
            extra = ((", %d suppressed" % self._fault_suppressed)
                     if self._fault_suppressed else "")
            log.exception("DMX frame fault (%d total%s): %s",
                          self.faults, extra, exc)
            self._fault_log_t = t
            self._fault_suppressed = 0
        else:
            self._fault_suppressed += 1

        # Blackout-safe defaults: heads dark at the centred pose, lasers
        # gated shut. Every fixture is individually guarded — this is the path
        # that runs when something in the normal path is already broken — and
        # a fixture whose OWN methods raise gets its wire bytes zeroed
        # directly: skipping its blit would ship its LAST (possibly lit)
        # frame out of the buffer, which is the exact frozen-but-lit symptom
        # this path exists to prevent.
        for h in self.heads:
            try:
                h.reset_defaults()
                h.finalize(0.0, master=0.0, blackout=True)
                h.blit(self._buffers)
            except Exception:  # noqa: BLE001
                self._zero_footprint(h)
        for las in self.lasers:
            try:
                las.reset_defaults()
                las.set_gate(False, True, 0.0)
                las.blit(self._buffers)
            except Exception:  # noqa: BLE001
                self._zero_footprint(las)
        for u in self._universes:
            try:
                self._link.send(u, bytes(self._buffers[u]))
            except Exception:  # noqa: BLE001
                pass

    def _zero_footprint(self, fx) -> None:
        """Last-resort dark: zero this fixture's own bytes in its universe
        buffer. Used by _frame_fault when the fixture's reset/finalize/blit
        are themselves what is raising — zero is safe-dark on both fixture
        types (head dimmer 0, laser CH1 0 = no emission)."""
        try:
            buf = self._buffers.get(fx.universe)
            if buf is None:
                return
            start = fx.addr - 1
            end = min(start + len(fx.ch), len(buf))
            if 0 <= start < end:
                buf[start:end] = bytes(end - start)
        except Exception:  # noqa: BLE001
            pass

    # ── v4 BUSKING render half (§1.3 momentaries, §1.7 pose) ──────────
    def _apron_aim(self, n: int):
        """(aim_fn, booth_only) for the calibrated apron wash, or (None,
        False) while the zone is uncalibrated/disabled — the same refusal
        the Director's own setters make, re-checked at render time so a
        mid-set config edit can never aim an unrecorded zone. Booth heads
        only: the middle line has no apron in its fixture model at all.

        The coordinates are RAW (the two-band model — see
        mover_programs._apron_prog), which is why booth_only doubles as the
        flag for the raw write path below."""
        z = _apron_prog()
        if z is None:
            return None, False
        plo, phi, tv = z
        return (lambda i: (plo + _pos(i, n) * (phi - plo), tv)), True

    def _busk_overlay(self, frame, now: float) -> None:
        """The busk layer's renderer: held r1 momentaries (STROBE, BLINDER,
        SWEEP-L/R, CANOPY, APRON) and the pinned r2 pose, applied over the
        running program's output and under finalize() — so the slew clamp,
        the apron enforcement, the per-surface dims and the master all
        still bind. BLACKOUT/GASP ride room_dim upstream and the DROP pad
        fired on its press; neither renders here.

        Inert by construction with nothing held and no pose pinned (the
        frozen ShowFrame defaults), which is what keeps the wave-1 identity
        gates byte-exact.

        Strobe-class holds (STROBE, BLINDER) obey frame.strobe_budget_left,
        the same soft stop the auto strobes get from _strobe_grant — the
        Director bills their held seconds into that budget, and a hold that
        outlived the budget renders nothing (never a strobe the meter is
        not counting)."""
        if frame is None:
            return
        held = tuple(getattr(frame, "busk_hold", ()) or ())
        pose = str(getattr(frame, "pose", "") or "")
        if not held and not pose:
            return
        heads = self.heads
        n = max(1, len(heads))
        try:
            left = float(getattr(frame, "strobe_budget_left", -1.0))
        except (TypeError, ValueError):
            left = -1.0
        budget_ok = not (0.0 <= left < 1e-3)
        try:
            srate = float(getattr(frame, "strobe_rate", 1.0))
        except (TypeError, ValueError):
            srate = 1.0
        # ── intensity gestures (hold-only, dead-man upstream) ─────────
        if "blinder" in held and budget_ok:
            for h in heads:
                h.set_dimmer(1.0)          # all-white at the master's mercy
                h.set_color("white")
                h.set_strobe(0.0)
                h.set_prism(False)
        elif "strobe" in held and budget_ok:
            # SPEED/STROBE-RATE (§1.9) scales the AUTHORED rate; STROBE_MAX
            # and the fixtures' own curves stay the caps, as everywhere.
            rate = min(STROBE_MAX, STROBE_MAX * max(0.0, srate))
            if rate > 0.0:
                for h in heads:
                    h.set_strobe(rate)
                    if h.ch[h.DIMMER] < 178:
                        h.set_dimmer(0.7)  # a strobe on a dark head is no
                        #                    gesture; master still scales it
        # ── position gestures: a held sweep/canopy/apron outranks the
        # pinned pose; the pose outranks the program's own aim. finalize()
        # turns every jump into a glide at the structural slew rate.
        aim, booth_only, raw_aim = None, False, False
        if "canopy" in held:
            aim = lambda i: _sky(i, n)                       # noqa: E731
        elif "sweep_l" in held or "sweep_r" in held:
            try:
                bpm = float(getattr(frame, "bpm", 0.0) or 0.0)
            except (TypeError, ValueError):
                bpm = 0.0
            beat_s = (60.0 / min(200.0, max(60.0, bpm))
                      if (bool(getattr(frame, "beat_reliable", False))
                          and bpm > 0.0) else 0.5)
            # one crossing per bar, ping-pong (a sawtooth would fight the
            # slew clamp on the flyback); L is R mirrored.
            ph = (now / (4.0 * beat_s)) % 1.0
            tri = 2.0 * ph if ph < 0.5 else 2.0 - 2.0 * ph
            pan = tri if "sweep_r" in held else 1.0 - tri
            aim = lambda i, _p=pan: (_p, 0.55)               # noqa: E731
        elif "apron" in held:
            aim, booth_only = self._apron_aim(n)
            raw_aim = aim is not None
        if aim is None and pose:
            if pose == "apron":
                aim, booth_only = self._apron_aim(n)
                raw_aim = aim is not None
            else:
                fn = _BUSK_POSES.get(pose)
                if fn is not None:
                    aim = lambda i, _f=fn: _f(i, n)          # noqa: E731
        if aim is not None:
            for i, h in enumerate(heads):
                if booth_only and not hasattr(h, "PAN_FINE"):
                    continue
                p, t = aim(i)
                if raw_aim:
                    # The APRON is a SECOND BAND, outside program space
                    # (CHOREOGRAPHY 8.6): raw coordinates, and a snap,
                    # because the crossing between the bands is a dark
                    # transit the fixture owns — a glide would drag a lit
                    # beam through the band the model exists to forbid.
                    h.snap = True
                    h.set_pan_raw(p)
                    h.set_tilt_raw(t)
                else:
                    h.set_pan(p)
                    h.set_tilt(t)

    def _render_frame(self, state, frame, now: float) -> None:
        """The frame body. run() owns only the clock; everything that decides
        what goes on the wire lives here, so the sim can drive the REAL frame
        body (tests/test_show_sim.py) instead of a copy that can drift from
        it. Called only through _frame(), which is what guarantees a fault
        here cannot reach the thread's run loop."""
        self._update_triggers(state, frame, now)

        master = float(frame.grand_master) if frame is not None else 1.0
        blackout = bool(frame.blackout) if frame is not None else False
        armed = bool(frame.laser_armed) if frame is not None else False
        # v4 BUSKING §1.8: the per-surface dims fold into the SAME paths the
        # grand master rides — multiplicative, so panic (blackout) and the
        # master both still win outright, and 1.0 (the frozen default) is
        # byte-identical to the pre-busk show. _clip01 is the fixtures' own
        # NaN-safe clamp: a poisoned dim costs brightness, never a raise.
        dim_movers = (_clip01(float(getattr(frame, "dim_movers", 1.0)))
                      if frame is not None else 1.0)
        dim_lasers = (_clip01(float(getattr(frame, "dim_lasers", 1.0)))
                      if frame is not None else 1.0)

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
            # and a fixture that never sees it can never emit. The LASERS
            # dim rides the same scalar the master does: a laser has no
            # dimmer, so below the emission threshold the beams gate OFF —
            # exactly how the grand master has always taken them out.
            las.set_gate(armed, blackout, master * dim_lasers)

        render_exc = None
        try:
            stage = choreo_live.current
            ours = stage is not None and stage.move(self.heads, now)
            if ours:
                self._render_mover_name = stage.pick
                if frame is not None:
                    master = stage.master(frame)
            elif active is not None:
                active.render(self._ctx)
        except Exception as e:  # noqa: BLE001
            # A raising program leaves every head on reset_defaults() — dark
            # at the centred pose — and we still ship it, because a dark frame
            # is recoverable and a torn one is not. Rate-limited: a program
            # that throws once throws every frame, and the old unthrottled
            # log.exception buried the first (only useful) traceback under
            # 40 copies a second of the same one.
            render_exc = repr(e)
            self.faults += 1
            self.last_fault = (time.time(), self._render_mover_name, render_exc)
            every = float(getattr(cfg, "DMX_FAULT_LOG_EVERY_S", 5.0))
            t = time.perf_counter()
            if t - self._fault_log_t >= every:
                log.exception("scene render error in %r (%d faults): %s",
                              self._render_mover_name, self.faults, e)
                self._fault_log_t = t
                self._fault_suppressed = 0
            else:
                self._fault_suppressed += 1
        if cue is not None:
            render_cue(cue, self._ctx)   # a raising cue renders DARK

        # v4 BUSKING §1.3/§1.7 render half: the held momentaries and the
        # pinned pose, layered OVER whatever the program/scene just wrote and
        # UNDER finalize() — so the slew clamp, the apron enforcement and the
        # master fold all still bind on everything the operator asks for.
        self._busk_overlay(frame, now)

        # ── Output ───────────────────────────────────────────────────────
        for h in self.heads:
            h.finalize(self._ctx.dt, master=master * dim_movers,
                       blackout=blackout)
            h.blit(self._buffers)
        for las in self.lasers:
            las.blit(self._buffers)      # final safety gate lives in here
        for u in self._universes:
            self._link.send(u, bytes(self._buffers[u]))

        # Flight recorder — AFTER finalize, so dimmer_sum is what the wire
        # actually carried, not what the program asked for.
        self._record(self._render_mover_name,
                     str(getattr(frame, "drop_phase", "")) if frame is not None
                     else "",
                     self._dimmer_sum(), render_exc)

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
            while not self._stopped.is_set():
                now = time.perf_counter()
                if now < next_t:
                    time.sleep(max(0.0, next_t - now))
                next_t += period
                if time.perf_counter() - next_t > period * 4:
                    next_t = time.perf_counter() + period

                # The snapshots are inside the guard too: `shared` and
                # `director` are other threads' objects, and a raise from
                # either used to end the show exactly as a bad frame did.
                try:
                    state = self.shared.snapshot()
                    frame = (self.director.snapshot()
                             if self.director is not None else None)
                except Exception as e:  # noqa: BLE001
                    self._frame_fault(e)
                    self.frames += 1
                    self.last_frame_t = time.perf_counter()
                    continue
                self._frame(state, frame, time.perf_counter())
        except BaseException:
            # Belt and braces. _frame() already contains everything it can,
            # so reaching here means the loop scaffolding itself failed;
            # dump the flight recorder before the rig goes dark so the next
            # occurrence is diagnosable from the logs alone.
            log.exception("DMXShow run loop died - the rig will go dark")
            self.dump_flight()
            raise
        finally:
            # try/finally, not a trailing block: an exception escaping the loop
            # must still blank the rig rather than leave it lit forever.
            self._blackout_exit()
        log.info("DMXShow thread exiting.")
