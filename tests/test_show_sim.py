"""
tests/test_show_sim.py — the show's flight test (SHOW_ARCHITECTURE section 9).

Plain stdlib script, no pytest: the rig is a Windows box with a venv, and one
more dependency between "I changed a cue" and "is the laser still safe?" is one
too many. Run it before every gig:

    .venv\\Scripts\\python.exe tests\\test_show_sim.py

It synthesises an AudioState timeline (steady 124 BPM -> build -> drop ->
breakdown, with grid-confident beats, pulses and a silence gap), drives the
Director with an injected clock and the DMXShow render path with a fake Art-Net
link, and audits the DMX bytes that actually reach the wire. Nothing here opens
a socket, sleeps for realtime longer than a fraction of a second, or needs a
rig plugged in.

Why it drives internals instead of free-running the threads: the interesting
assertions are about a TIMELINE (an 11 s drop envelope, a 32-beat phrase) and
about consecutive frames (slew). Waiting for those in wall time would take a
minute and still be flaky. So the Director is stepped through _tick() with a
synthetic clock, and DMXShow through _frame() — the REAL per-frame body, which
run() does nothing but pace. The mandated order (reset_defaults -> set_gate ->
render_cue -> blit for lasers, render -> finalize -> blit for heads) is
therefore the shipped one being audited, not a copy of it that could drift.
One short bounded run of the real DMXShow.run() loop is included as well, so
the pacing/shutdown wiring is covered too.

Fifteen assertion groups, one PASS/FAIL line each, non-zero exit on any FAIL.
Groups 13-15 are the v4 additions (CHOREOGRAPHY.md section 8.7): the drop-arc
block clock, the one-fast-voice coordination law and the laser extent rule;
group 8 additionally carries the 8.1 three-tier motion license checks.
Group 8 is CHOREOGRAPHY.md section 5 verbatim: the v2 motion language's own
regression — lit motion is never clipped, fast moves are dark or snapping,
the travelling looks actually travel, and no laser cue can reach the anim
groups or the built-in dynamics in any drop phase. Group 9 is section 6's:
the second line (the 4 middle heads over the dancefloor, a DIFFERENT 11-ch
model) — the CH10/CH11 pins, the colour/gobo auto-cycle clamps, the inverted
prism band, the focus default, the 8-bit arc mapping and the floor voice's
own slew discipline.

Group 12 is the mover-FREEZE regression, and it is the one group that
deliberately injects faults (it drains the error sink itself, so it runs
last). An Art-Net node holds its last frame, which means every way this
thread can stop driving the rig looks identical from the floor — frozen
movers — and identical on the dashboard, which keeps reporting a running
scene. It pins all of it: no exception anywhere in the frame body may escape
_frame(), a faulted frame ships dark rather than half-written, a stopped
DMXShow can still be ASKED whether it is alive (Thread._stop used to be
shadowed, so is_alive() raised in exactly the state a watchdog detects), NaN
in the signal chain costs nothing, a pinned drop_slam with no drop still
visibly grooves, fault logging is rate-limited, the flight recorder is
bounded and dumpable, and the supervisor restarts a crashed thread once a
minute while never fighting a deliberate shutdown.

Since v2.1 the rig has TWO patches worth defending: the live 12-head patch
(booth 8 + floor 4) and the booth-only 8-head patch the show ran on before
the middle heads' chart arrived (and would run on again if they were ever
unpatched — every floor layer must no-op cleanly). Groups 1-8 therefore run
TWICE, once per patch; group 9 needs the floor line, so it runs on the
12-head patch only. The two fixture models put the same job on different
channels (the mid dimmer is ch4 where the beam's is ch6, pan/tilt are single
bytes, the slew budget is 8-bit), so every buffer reader here goes through
the head's own channel indices rather than a hard-coded 12-ch map.
"""
from __future__ import annotations

import dataclasses
import logging
import math
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg                                              # noqa: E402
from effects.base import AudioState                               # noqa: E402

import dmx.show as dmx_show                                       # noqa: E402
from dmx.fixtures import (MidMovingHead, MovingHead,              # noqa: E402
                          load_moving_heads, zones_of)
from dmx.laser import (CUE_ORDER, LASER_CUES, ZQ03251Laser,       # noqa: E402
                       load_lasers, render_cue)
from dmx.mover_programs import MOVER_PROGRAMS, PROGRAM_ORDER      # noqa: E402
from dmx.scenes import SCENES                                     # noqa: E402
from dmx.show import DMXShow, ShowContext, _drop_window           # noqa: E402
from show import palettes                                         # noqa: E402
from show.director import (LOOK_ORDER, QUANTIZE_STALE_S,          # noqa: E402
                           STRUCT_EXIT_MIN_S, Director, ShowFrame,
                           SongLockView)

BPM = 124.0
BEAT_S = 60.0 / BPM
SUBSTEPS = 12                       # director ticks per beat -> dt ~= 40 ms
DT = BEAT_S / SUBSTEPS

MASTER_MIN = 0.05                   # dmx.laser._MASTER_MIN (emission threshold)
SPEED_CEILING = 220                 # hardware fact, config may only lower it
STROBE_CEILING_HZ = 10.0            # house rule, config may only slow it down


# ══════════════════════════════════════════════════════════════════════
# Harness
# ══════════════════════════════════════════════════════════════════════
class Group:
    """One assertion group -> one PASS/FAIL line."""

    def __init__(self, num: int, title: str) -> None:
        self.num, self.title = num, title
        self.fails: list = []
        self.checks = 0

    def check(self, cond, msg: str) -> bool:
        self.checks += 1
        if not cond:
            self.fails.append(msg)
            return False
        return True

    def report(self, note: str = "") -> bool:
        tag = "PASS" if not self.fails else "FAIL"
        extra = (" - " + note) if note else ""
        print("%s  group %d: %s (%d checks)%s"
              % (tag, self.num, self.title, self.checks, extra))
        for msg in self.fails[:6]:
            print("        %s" % msg)
        if len(self.fails) > 6:
            print("        ... and %d more" % (len(self.fails) - 6))
        return not self.fails


class ErrorSink(logging.Handler):
    """Production code swallows render exceptions and logs them (the show must
    not stop mid-set). For the sim that is exactly the failure we are hunting,
    so every ERROR record is captured and counted."""

    def __init__(self) -> None:
        super().__init__(logging.ERROR)
        self.records: list = []

    def emit(self, record) -> None:
        self.records.append(record)

    def drain(self) -> list:
        out = [("%s: %s" % (r.name, r.getMessage()))[:160] for r in self.records]
        self.records = []
        return out


SINK = ErrorSink()
logging.root.handlers = [SINK]
logging.root.setLevel(logging.ERROR)


class FakeLink:
    """Art-Net link stand-in: captures (universe, bytes) instead of sending."""

    def __init__(self, ip=None, port=0) -> None:
        self.sent: list = []
        self.closed = False

    def send(self, universe: int, data: bytes) -> None:
        self.sent.append((universe, bytes(data)))

    def close(self) -> None:
        self.closed = True


class StubShared:
    """SharedState stand-in with a settable snapshot."""

    def __init__(self, state=None) -> None:
        self.state = state if state is not None else audio(0.0)

    def snapshot(self):
        return self.state


class StubDirector:
    """Just enough Director for DMXShow.run(): a settable frame."""

    def __init__(self, frame) -> None:
        self.frame = frame

    def snapshot(self):
        return self.frame


def audio(now: float, *, phase: float = 0.0, beat_in_bar: int = 0,
          bpm: float = BPM, grid: float = 0.9, section: str = "steady",
          level: float = 120.0, mag: float = 400.0, build: float = 0.0,
          pulse_t: float = 0.0, drop_t: float = 0.0) -> AudioState:
    """One analyzer frame. Only the fields the show layer reads are set."""
    return AudioState(
        sample_raw=level, sample_smth=level,
        fft_magnitude=mag,
        beat_phase=phase, bpm=bpm, grid_confidence=grid,
        beat_in_bar=beat_in_bar, bar_phase=phase,
        section=section, build_intensity=build,
        last_drop_t=drop_t, last_pulse_t=pulse_t, pulse_rate=2.0,
        energy_low=0.6 * level, energy_mid=0.5 * level, energy_high=0.4 * level,
    )


def beat_timeline(n_beats: int, t0: float, *, sub: int = SUBSTEPS):
    """(now, beat_index, phase, beat_in_bar) per tick for `n_beats` trusted
    beats, preceded by ONE priming tick.

    The priming tick matters: Director._update_triggers adopts the phase it
    first sees, so a timeline that opens at phase 0 loses its first beat. Open
    at 0.9 instead and the wrap into beat 1 is a real edge. beat_in_bar is
    (index-1) % 4 so beat 1 is a downbeat -- which is what makes the first
    trusted beat open bar 1 AND phrase 1.
    """
    yield (t0 - DT, 0, 0.9, 3)
    for k in range(1, n_beats + 1):
        for s in range(sub):
            yield (t0 + ((k - 1) * sub + s) * DT, k, s / sub, (k - 1) % 4)


# ── Buffer readers (what actually reaches the wire) ───────────────────
def las_bytes(buffers, las) -> list:
    buf = buffers[las.universe]
    return list(buf[las.addr - 1:las.addr - 1 + 16])


def head_bytes(buffers, head) -> list:
    """The head's OWN footprint on the wire — 12 bytes for a booth beam,
    11 for a middle head. Slicing cfg.MH_CHANNELS here would read one byte of
    the NEXT fixture's pan off every 11-ch head."""
    buf = buffers[head.universe]
    return list(buf[head.addr - 1:head.addr - 1 + len(head.ch)])


def read16(raw: list, coarse: int) -> int:
    return (raw[coarse] << 8) | raw[coarse + 1]


PAN_CH = 2 if cfg.MH_PAN_TILT_SWAP else 0
TILT_CH = 0 if cfg.MH_PAN_TILT_SWAP else 2
DIMMER_CH = 5
POS_Y, XFLIP, SWITCH = 13, 10, 0


# ── Two fixture profiles, one set of readers ──────────────────────────
def is_mid(h) -> bool:
    return isinstance(h, MidMovingHead)


def head_units(h) -> float:
    """Raw units in a full pan/tilt sweep on this fixture."""
    return 255.0 if is_mid(h) else 65535.0


def head_arc_cfg(h, axis: str) -> tuple:
    """The head's calibrated (MIN, MAX) arc fractions for 'PAN' or 'TILT'."""
    pre = "MID_" if is_mid(h) else "MH_"
    return (float(getattr(cfg, pre + axis + "_MIN", 0.0)),
            float(getattr(cfg, pre + axis + "_MAX", 1.0)))


def wire_pt(raw: list, h) -> tuple:
    """Pan/tilt as blitted, in the head's own raw units."""
    if is_mid(h):
        return raw[h.PAN], raw[h.TILT]
    return read16(raw, PAN_CH), read16(raw, TILT_CH)


def commanded_pt(h) -> tuple:
    """Pan/tilt as COMMANDED by the program — channel state, pre-finalize."""
    if is_mid(h):
        return h.ch[h.PAN], h.ch[h.TILT]
    return h._read16(h._pan_ch()), h._read16(h._tilt_ch())


def pan_arc_raw(h) -> float:
    """Width of the head's calibrated pan arc in its own raw units (full sweep
    when uncalibrated) — the denominator for travel-in-arcs numbers."""
    lo, hi = head_arc_cfg(h, "PAN")
    span = abs(hi - lo)
    return (span if span > 1e-6 else 1.0) * head_units(h)


def tilt_arc_raw(h) -> float:
    """Width of the head's calibrated tilt window in its own raw units."""
    lo, hi = head_arc_cfg(h, "TILT")
    span = abs(hi - lo)
    return (span if span > 1e-6 else 1.0) * head_units(h)


SPEED_CHANNELS = ZQ03251Laser.SPEED_CHANNELS


def y_band() -> tuple:
    lo = int(getattr(cfg, "LASER_Y_MIN", 70))
    hi = int(getattr(cfg, "LASER_Y_MAX", 127))
    return (min(lo, hi), max(lo, hi))


def xflip_band() -> tuple:
    lo = int(getattr(cfg, "LASER_XFLIP_MIN", 0))
    hi = int(getattr(cfg, "LASER_XFLIP_MAX", 0))
    return (min(lo, hi), max(lo, hi))


# ══════════════════════════════════════════════════════════════════════
# One DMXShow frame, in the mandated order
# ══════════════════════════════════════════════════════════════════════
def show_step(show: DMXShow, state, frame, now: float) -> dict:
    """One frame of the REAL DMXShow._frame() — the shipped frame body itself,
    not a re-implementation of it — driven from an injected clock. run() owns
    only the pacing, so stepping _frame() is stepping production code: a change
    to the mandated order (reset_defaults -> set_gate -> render_cue -> blit,
    render -> finalize -> blit) is now a change this sim actually executes.

    Everything the audits need is read back off the show afterwards. The one
    exception is each head's `snap`, which finalize clears: so finalize is
    spied on for the duration of the call and the flag is recorded at the real
    call site, immediately before the real finalize runs. A render that raises
    is swallowed and logged by production code, so `err` is any ERROR record
    that landed during THIS frame."""
    master = float(frame.grand_master) if frame is not None else 1.0
    blackout = bool(frame.blackout) if frame is not None else False
    armed = bool(frame.laser_armed) if frame is not None else False

    snaps = [False] * len(show.heads)
    cmds = [(0, 0)] * len(show.heads)                # COMMANDED pan/tilt
    cdims = [0] * len(show.heads)                    # commanded dimmer byte
    n_err = len(SINK.records)


    def spy_for(i, head):
        real = type(head).finalize.__get__(head)     # bound, class-level

        def spy(*a, **kw):
            snaps[i] = head.snap                     # read BEFORE finalize
            cmds[i] = commanded_pt(head)             # pre-clamp channel state
            cdims[i] = head.ch[head.DIMMER]
            return real(*a, **kw)
        return spy

    for i, h in enumerate(show.heads):
        h.finalize = spy_for(i, h)                   # instance attr shadows class
    try:
        show._frame(state, frame, now)
    finally:
        for h in show.heads:
            del h.finalize                           # back to the class method

    new_errs = SINK.records[n_err:]
    err = None
    if new_errs:
        r = new_errs[0]
        err = ("frame logged %s: %s" % (r.name, r.getMessage()))[:200]
    return {"snaps": snaps, "cmds": cmds, "cdims": cdims, "dt": show._ctx.dt,
            "mover": show._active_mover_name, "cue": show._active_cue_name,
            "master": master, "blackout": blackout, "armed": armed, "err": err}


def slew_budget(dt: float, lo: float, hi: float,
                units: float = 65535.0) -> float:
    """The same budget finalize() grants itself — raw 16-bit units for the
    booth beam, 8-bit for a middle head (pass units=255.0) — so the audit
    measures the clamp and not a re-derivation of it. MH_MAX_SLEW_PER_S is
    deliberately the one budget for both lines (fractions of arc per second)."""
    span = abs(float(hi) - float(lo))
    arc = (span if span > 1e-6 else 1.0) * float(units)
    return max(0.0, min(0.25, dt)) * float(getattr(cfg, "MH_MAX_SLEW_PER_S", 1.4)) * arc


def head_budgets(h, dt: float) -> tuple:
    """(pan, tilt) slew budget for THIS head in its own raw units, +1 for the
    integer rounding finalize() is allowed."""
    u = head_units(h)
    plo, phi = head_arc_cfg(h, "PAN")
    tlo, thi = head_arc_cfg(h, "TILT")
    return (slew_budget(dt, plo, phi, u) + 1.0,
            slew_budget(dt, tlo, thi, u) + 1.0)


# ══════════════════════════════════════════════════════════════════════
# The audits, shared by every driver below
# ══════════════════════════════════════════════════════════════════════
class Audit:
    """Per-frame invariant checks over the blitted buffers. One object so the
    soak, the coverage sweep and the DMXShow thread all get the same rules."""

    def __init__(self, g_laser: Group, g_mover: Group) -> None:
        self.gl, self.gm = g_laser, g_mover
        self._prev: dict = {}
        self.frames = 0

    def lasers(self, buffers, lasers, *, armed: bool, blackout: bool,
               master: float, where: str) -> None:
        ylo, yhi = y_band()
        xlo, xhi = xflip_band()
        emit_ok = armed and not blackout and master >= MASTER_MIN
        for las in lasers:
            raw = las_bytes(buffers, las)
            self.gl.check(ylo <= raw[POS_Y] <= yhi,
                          "%s %s CH14=%d outside [%d,%d]"
                          % (where, las.name, raw[POS_Y], ylo, yhi))
            self.gl.check(raw[POS_Y] < 128,
                          "%s %s CH14=%d in the forbidden auto-move band"
                          % (where, las.name, raw[POS_Y]))
            self.gl.check(xlo <= raw[XFLIP] <= xhi,
                          "%s %s CH11=%d outside [%d,%d]"
                          % (where, las.name, raw[XFLIP], xlo, xhi))
            for i in SPEED_CHANNELS:
                self.gl.check(raw[i] <= SPEED_CEILING,
                              "%s %s speed ch%d=%d > %d"
                              % (where, las.name, i + 1, raw[i], SPEED_CEILING))
            if not emit_ok:
                self.gl.check(raw[SWITCH] == 0,
                              "%s %s CH1=%d while armed=%s blackout=%s master=%.2f"
                              % (where, las.name, raw[SWITCH], armed, blackout,
                                 master))

    def movers(self, buffers, heads, *, snaps, dt: float, blackout: bool,
               where: str) -> None:
        for i, h in enumerate(heads):
            raw = head_bytes(buffers, h)
            bad = [c for c in raw if not 0 <= c <= 255]
            self.gm.check(not bad, "%s %s byte out of range: %r" % (where, h.name, bad))
            if blackout:
                self.gm.check(raw[h.DIMMER] == 0,
                              "%s %s dimmer=%d under blackout"
                              % (where, h.name, raw[h.DIMMER]))
            budget_pan, budget_tilt = head_budgets(h, dt)
            pan, tilt = wire_pt(raw, h)
            prev = self._prev.get(h.name)
            if prev is not None and not snaps[i]:
                self.gm.check(abs(pan - prev[0]) <= budget_pan,
                              "%s %s pan slew %d > %.0f"
                              % (where, h.name, abs(pan - prev[0]), budget_pan))
                self.gm.check(abs(tilt - prev[1]) <= budget_tilt,
                              "%s %s tilt slew %d > %.0f"
                              % (where, h.name, abs(tilt - prev[1]), budget_tilt))
            self._prev[h.name] = (pan, tilt)
        self.frames += 1


# ══════════════════════════════════════════════════════════════════════
# Driver 1 — the musical timeline: Director + DMXShow, injected clock
# ══════════════════════════════════════════════════════════════════════
def run_timeline(g_laser: Group, g_mover: Group, g_drop: Group) -> dict:
    """Steady -> build -> drop -> tail -> breakdown -> silence, with the full
    DMXShow render path on every tick."""
    shared = StubShared()
    director = Director(shared)
    director.arm_lasers(True)
    director.set_master(1.0)

    dmx_show.ArtNetLink = FakeLink
    show = DMXShow(shared, director=director)
    audit = Audit(g_laser, g_mover)

    t0 = time.perf_counter()
    n_beats = 42
    drop_beat = 13                       # the drop lands on this beat
    # The gap has to outlast BOTH the silence timer (AUTOPILOT_SILENCE_S) and
    # the look hysteresis (LOOK_MIN_S) or the room never reaches `idle`.
    gap_s = float(cfg.AUTOPILOT_SILENCE_S) + float(cfg.LOOK_MIN_S) + 1.5
    drop_t = 0.0
    rows: list = []

    def step(now, st):
        shared.state = st
        director._tick(st, now, DT)
        frame = director.snapshot()
        info = show_step(show, st, frame, now)
        g_drop.check(info["err"] is None, str(info["err"]))
        audit.lasers(show._buffers, show.lasers, armed=info["armed"],
                     blackout=info["blackout"], master=info["master"],
                     where="timeline")
        audit.movers(show._buffers, show.heads, snaps=info["snaps"],
                     dt=info["dt"], blackout=info["blackout"], where="timeline")
        # Dimmer bytes as they reached the wire: the burst -> tail handoff is
        # judged on brightness continuity, not just on the look name.
        dims = [head_bytes(show._buffers, h)[h.DIMMER] for h in show.heads]
        rows.append((now, frame, info, dims))

    last_now = t0
    for now, k, phase, bib in beat_timeline(n_beats, t0):
        if k < 9:
            section, build, mag, level = "steady", 0.0, 400.0, 120.0
        elif k < drop_beat:
            section = "build"
            build = min(1.0, (k - 8 + phase) / 4.0)
            mag, level = 400.0 + 500.0 * build, 130.0
        elif k < 20:
            section, build, mag, level = "drop", 0.0, 950.0, 160.0
        elif k < 34:
            section, build, mag, level = "steady", 0.0, 700.0, 140.0
        else:
            section, build, mag, level = "breakdown", 0.0, 180.0, 60.0
        if k == drop_beat and phase == 0.0:
            drop_t = now
        # The first tick primes the energy peak high, so "steady" reads as
        # groove (energy < 0.65) rather than jumping straight to peak.
        if k == 0:
            mag = 1000.0

        step(now, audio(now, phase=phase, beat_in_bar=bib, section=section,
                        level=level, mag=mag, build=build,
                        pulse_t=(now - 0.01) if (k and phase == 0.0) else 0.0,
                        drop_t=drop_t))
        last_now = now
    music_rows = len(rows)
    music_end_t = last_now

    # ── The silence gap: the music stops, so the grid stops being trusted too.
    now = last_now
    while now - music_end_t < gap_s:
        now += DT
        step(now, audio(now, phase=0.0, grid=0.0, bpm=0.0, level=0.5, mag=2.0,
                        drop_t=drop_t))

    return {"rows": rows, "director": director, "show": show, "shared": shared,
            "audit": audit, "drop_t": drop_t, "beats": n_beats,
            "music_rows": music_rows,
            "music_duration": music_end_t - rows[0][0]}


# ══════════════════════════════════════════════════════════════════════
# Groups
# ══════════════════════════════════════════════════════════════════════
def group_1_laser_bands(g: Group, extra_lasers) -> None:
    """CH14 / CH11 / speed ceilings — including a raw poke, because the whole
    point of blit() re-clamping is that a channel written by hand still cannot
    escape the envelope."""
    buffers = {0: bytearray(512)}
    ylo, yhi = y_band()
    xlo, xhi = xflip_band()

    for las in extra_lasers:
        las.reset_defaults()
        las.set_gate(True, False, 1.0)
        for i in range(16):
            las.ch[i] = 255                      # a cue gone completely rogue
        las.blit(buffers)
        raw = las_bytes(buffers, las)
        g.check(ylo <= raw[POS_Y] <= yhi,
                "raw-poke %s CH14=%d escaped [%d,%d]" % (las.name, raw[POS_Y], ylo, yhi))
        g.check(raw[POS_Y] < 128, "raw-poke %s CH14 in the auto-move band" % las.name)
        g.check(xlo <= raw[XFLIP] <= xhi,
                "raw-poke %s CH11=%d escaped [%d,%d]" % (las.name, raw[XFLIP], xlo, xhi))
        for i in SPEED_CHANNELS:
            g.check(raw[i] <= SPEED_CEILING,
                    "raw-poke %s speed ch%d=%d > %d" % (las.name, i + 1, raw[i],
                                                        SPEED_CEILING))

    # Hardening: config may LOWER the scanner cap, never raise it.
    old = getattr(cfg, "LASER_MAX_SPEED_VAL", 220)
    cfg.LASER_MAX_SPEED_VAL = 255
    try:
        for las in extra_lasers:
            las.reset_defaults()
            las.set_gate(True, False, 1.0)
            las.color(150, 255)
            las.dynamics(120, 1.0)
            las.rotate_speed(1.0, ccw=True)
            las.pos(1.0, 1.0)
            las.wave(1.0)
            for i in SPEED_CHANNELS:             # and by hand, for good measure
                las.ch[i] = max(las.ch[i], 255)
            las.blit(buffers)
            raw = las_bytes(buffers, las)
            for i in SPEED_CHANNELS:
                g.check(raw[i] <= SPEED_CEILING,
                        "LASER_MAX_SPEED_VAL=255: %s ch%d=%d > %d"
                        % (las.name, i + 1, raw[i], SPEED_CEILING))
            g.check(raw[POS_Y] <= yhi, "%s CH14 escaped with the cap raised" % las.name)
    finally:
        cfg.LASER_MAX_SPEED_VAL = old

    # rotate_angle takes a NORMALIZED 0..1 — never raw bytes.
    las = extra_lasers[0]
    las.reset_defaults()
    las.rotate_angle(1.0)
    g.check(las.ch[9] <= 127, "rotate_angle(1.0) wrote %d into CH10's speed band"
            % las.ch[9])


def group_2_emission(g: Group, show: DMXShow, director: Director,
                     shared: StubShared) -> None:
    """CH1 == 0 whenever disarmed, blacked out or under the master threshold —
    for EVERY cue, and through the full DMXShow frame path."""
    buffers = {las.universe: bytearray(512) for las in show.lasers}
    ctx = ShowContext(show.heads, zones_of(show.heads), show.lasers)
    ctx.state = audio(0.0)
    ctx.now, ctx.dt = 100.0, 0.025
    ctx.show = ShowFrame(laser_armed=True, grand_master=1.0, drop_phase="burst",
                         drop_env=0.9, beat_count=3, pulse_count=3,
                         beat_reliable=True, energy=0.7, build_intensity=0.6,
                         phrase_pos=0.9, palette=palettes.DEFAULT_PALETTE)

    gates = [(False, False, 1.0, "disarmed"),
             (True, True, 1.0, "blackout"),
             (True, False, 0.04, "master 0.04"),
             (True, False, 0.0, "master 0.0"),
             (False, True, 0.0, "everything off")]
    for name in CUE_ORDER:
        cue = LASER_CUES[name]()
        cue.enter(ctx)
        for armed, blackout, master, label in gates:
            for las in show.lasers:
                las.reset_defaults()
                las.set_gate(armed, blackout, master)
            render_cue(cue, ctx)
            for las in show.lasers:
                las.blit(buffers)
                raw = las_bytes(buffers, las)
                g.check(raw[SWITCH] == 0,
                        "cue %s / %s: %s CH1=%d" % (name, label, las.name, raw[SWITCH]))

    # blit() is a SECOND line of defence, and the only one that still holds if
    # a cue writes CH1 as a raw byte instead of going through on(). Poke it.
    for armed, blackout, master, label in gates:
        for las in show.lasers:
            las.reset_defaults()
            las.set_gate(armed, blackout, master)
            las.ch[SWITCH] = 255                 # a cue poking bytes directly
            las.blit(buffers)
            raw = las_bytes(buffers, las)
            g.check(raw[SWITCH] == 0,
                    "raw CH1 poke survived blit under %s: %s CH1=%d"
                    % (label, las.name, raw[SWITCH]))

    # ...and armed + clear, so we know the gate is not simply always closed.
    lit = 0
    for name in ("ambient_lines", "sky_fan", "beat_step", "build_spin",
                 "breakdown_dots"):
        cue = LASER_CUES[name]()
        cue.enter(ctx)
        for las in show.lasers:
            las.reset_defaults()
            las.set_gate(True, False, 1.0)
        render_cue(cue, ctx)
        for las in show.lasers:
            las.blit(buffers)
            if las_bytes(buffers, las)[SWITCH] > 0:
                lit += 1
    g.check(lit > 0, "no cue ever emitted even when armed - the gate is stuck shut")

    # Full DMXShow frame path with the lasers disarmed: CH1 must stay 0 all the
    # way through reset_defaults -> set_gate -> render_cue -> blit.
    director.arm_lasers(False)
    now = time.perf_counter() + 500.0
    for i in range(20):
        st = audio(now, phase=(i % 12) / 12.0, beat_in_bar=i % 4)
        shared.state = st
        director._tick(st, now, DT)
        frame = director.snapshot()
        info = show_step(show, st, frame, now)
        g.check(not frame.laser_armed, "arm_lasers(False) did not reach the frame")
        for las in show.lasers:
            raw = las_bytes(show._buffers, las)
            g.check(raw[SWITCH] == 0,
                    "full path disarmed: %s CH1=%d" % (las.name, raw[SWITCH]))
        now += DT
    director.arm_lasers(True)

    # Strobe ceiling: config is allowed to slow the gate down, never speed it up.
    old = getattr(cfg, "LASER_STROBE_MAX_HZ", 8.0)
    cfg.LASER_STROBE_MAX_HZ = 60.0
    try:
        probe = ZQ03251Laser(name="probe", universe=0, addr=1)
        pbuf = {0: bytearray(512)}
        dur, steps, edges, prev = 2.0, 400, 0, 0
        for i in range(steps + 1):
            t = i * (dur / steps)
            probe.reset_defaults()
            probe.set_gate(True, False, 1.0)
            probe.strobe(50.0, t)
            probe.blit(pbuf)
            v = pbuf[0][0]
            if v > 0 and prev == 0:
                edges += 1
            prev = v
        rate = edges / dur
        g.check(rate <= STROBE_CEILING_HZ + 0.5,
                "LASER_STROBE_MAX_HZ=60: measured gate rate %.1f Hz > %.1f Hz"
                % (rate, STROBE_CEILING_HZ))
        g.check(rate > 0.0, "gate strobe never fired at all")
    finally:
        cfg.LASER_STROBE_MAX_HZ = old


def group_3_movers(g: Group, show: DMXShow, director: Director,
                   shared: StubShared) -> None:
    """Blackout and panic. (Byte range + slew are audited on every frame of the
    timeline and the coverage sweep; this covers the operator paths.)"""
    now = time.perf_counter() + 1000.0
    director.resume()
    director.arm_lasers(True)
    director.set_master(1.0)
    director.set_mover_override(None)
    director.set_laser_override("sky_fan")

    # A few live frames first, so "everything went dark" means something.
    lit_before = 0
    for i in range(8):
        st = audio(now, phase=(i % 12) / 12.0, beat_in_bar=i % 4)
        shared.state = st
        director._tick(st, now, DT)
        show_step(show, st, director.snapshot(), now)
        now += DT
    for h in show.heads:
        if head_bytes(show._buffers, h)[h.DIMMER] > 0:
            lit_before += 1
    for las in show.lasers:
        if las_bytes(show._buffers, las)[SWITCH] > 0:
            lit_before += 1
    g.check(lit_before > 0, "rig was already dark before panic - test proves nothing")

    # PANIC: one published frame is all it may take.
    director.panic()
    st = audio(now)
    shared.state = st
    director._tick(st, now, DT)
    frame = director.snapshot()
    g.check(frame.blackout, "panic() did not latch blackout in the frame")
    g.check(not frame.laser_armed, "panic() did not disarm the lasers")
    show_step(show, st, frame, now)
    for h in show.heads:
        raw = head_bytes(show._buffers, h)
        g.check(raw[h.DIMMER] == 0,
                "panic: %s dimmer=%d one frame later" % (h.name, raw[h.DIMMER]))
        g.check(raw[h.STROBE] == 0, "panic: %s still strobing" % h.name)
    for las in show.lasers:
        raw = las_bytes(show._buffers, las)
        g.check(raw[SWITCH] == 0, "panic: %s CH1=%d one frame later"
                % (las.name, raw[SWITCH]))
    now += DT

    # Resume lifts the blackout but must NOT re-arm the lasers.
    director.resume()
    st = audio(now)
    shared.state = st
    director._tick(st, now, DT)
    frame = director.snapshot()
    g.check(not frame.blackout, "resume() did not lift the blackout")
    g.check(not frame.laser_armed, "resume() re-armed the lasers by itself")

    # Grand master reaches the dimmer byte. Measured on drop_strobe, the one
    # look that holds the dimmer pinned at 1.0 every frame — comparing two
    # frames of an animated look would only measure the animation.
    director.set_mover_override("drop_strobe")
    levels = {}
    for master in (1.0, 0.5, 0.0):
        director.set_master(master)
        for i in range(3):
            now += DT
            st = audio(now, phase=(i % 12) / 12.0, beat_in_bar=i % 4)
            shared.state = st
            director._tick(st, now, DT)
            show_step(show, st, director.snapshot(), now)
        levels[master] = [head_bytes(show._buffers, h)[h.DIMMER]
                          for h in show.heads]
    g.check(all(v == 255 for v in levels[1.0]),
            "master 1.0 gave dimmers %r, expected 255" % (levels[1.0][:3],))
    g.check(all(v == 127 for v in levels[0.5]),
            "master 0.5 gave dimmers %r, expected 127" % (levels[0.5][:3],))
    g.check(all(v == 0 for v in levels[0.0]),
            "master 0.0 gave dimmers %r, expected 0" % (levels[0.0][:3],))
    director.set_master(1.0)
    director.set_mover_override(None)


def group_4_drop(g: Group, sim: dict) -> None:
    """One drop envelope for the whole room: phase order, monotonic decay, an
    immediate `impact` look, and a beat count that matches the tempo."""
    rows = sim["rows"]
    phases = [(now, f.drop_phase, f.drop_env, f.look) for now, f, _, _ in rows]

    first_hit = next((i for i, p in enumerate(phases) if p[1] == "hit"), None)
    if not g.check(first_hit is not None, "the drop never produced a 'hit' phase"):
        return

    g.check(all(p[1] == "none" for p in phases[:first_hit]),
            "a drop phase appeared before the drop")

    seq: list = []
    for p in phases[first_hit:]:
        if not seq or seq[-1] != p[1]:
            seq.append(p[1])
    # v4 AMENDMENT (CHOREOGRAPHY 8.3 / RC rec 4): this timeline is still
    # LOUD when the 8 s tail ends (steady mag 700 after the drop), so the
    # heuristic promotion legally re-enters sustain at 0.6 — the "drop dies
    # at 11 s" fix. Both the plain v2 sequence (a quiet aftermath) and the
    # promoted one are in contract; anything else is still a failure.
    g.check(seq in (["hit", "burst", "tail", "none"],
                    ["hit", "burst", "tail", "sustain", "tail", "none"]),
            "drop phase sequence was %r, expected hit->burst->tail->none "
            "(optionally with the 8.3 promotion re-entering sustain from "
            "the tail)" % (seq,))

    env = [p[2] for p in phases[first_hit:]]
    breaks = [i for i in range(1, len(env))
              if env[i] > env[i - 1] + 1e-9
              # the single sanctioned rise: the 8.3 promotion stepping the
              # dying tail back up to the 0.6 plateau (tail -> sustain)
              and not (phases[first_hit + i][1] == "sustain"
                       and phases[first_hit + i - 1][1] == "tail")]
    g.check(not breaks, "drop_env rose again at %d frame(s), first at index %d"
            % (len(breaks), breaks[0] if breaks else -1))
    g.check(abs(env[0] - 1.0) < 1e-6, "drop_env at the hit was %.3f, expected 1.0" % env[0])
    g.check(env[-1] == 0.0, "drop_env never returned to 0 (ended at %.3f)" % env[-1])

    g.check(phases[first_hit][3] == "impact",
            "look was %r on the hit frame, expected 'impact'" % phases[first_hit][3])

    # impact -> afterglow: the burst boundary is a stopwatch, so the handoff is
    # quantized to the NEXT TRUSTED BEAT rather than cutting the whole rig from
    # full to ambient on an arbitrary off-beat frame. It must still land inside
    # one beat, only `impact` may precede it, and drop_slam's own drop_env
    # tail branch is what covers the gap — so the dimmers must not fall off a
    # cliff across the seam either.
    tail_i = next((i for i, p in enumerate(phases) if p[1] == "tail"), None)
    if tail_i is not None:
        after_i = next((i for i, p in enumerate(phases[tail_i:], tail_i)
                        if p[3] == "afterglow"), None)
        if g.check(after_i is not None, "the tail never reached 'afterglow'"):
            g.check(all(p[3] == "impact" for p in phases[tail_i:after_i]),
                    "a look other than impact/afterglow ran during the tail")
            lag = phases[after_i][0] - phases[tail_i][0]
            g.check(lag <= BEAT_S + DT + 1e-6,
                    "afterglow arrived %.3f s into the tail, more than one beat"
                    % lag)
            g.check(rows[after_i][1].beat_count > rows[tail_i][1].beat_count
                    or after_i == tail_i,
                    "afterglow did not land on a beat (count %d -> %d)"
                    % (rows[tail_i][1].beat_count, rows[after_i][1].beat_count))
            before = sum(rows[after_i - 1][3]) / max(1, len(rows[after_i - 1][3]))
            now_d = sum(rows[after_i][3]) / max(1, len(rows[after_i][3]))
            g.check(now_d >= 0.5 * before,
                    "burst->tail handoff cut the mean dimmer %.0f -> %.0f "
                    "(drop_env was %.2f)" % (before, now_d, phases[after_i][2]))

    # The mover program and laser cue the drop asked for.
    hit_row = rows[first_hit][2]
    g.check(hit_row["mover"] == "drop_slam",
            "movers ran %r on the hit, expected drop_slam" % hit_row["mover"])
    g.check(hit_row["cue"] == "drop_burst",
            "lasers ran %r on the hit, expected drop_burst" % hit_row["cue"])

    # Beat authority: counted beats vs what the tempo says the MUSICAL part of
    # the timeline holds (the silence gap carries no trusted grid, by design).
    music = rows[sim["music_rows"] - 1][1]
    want = sim["music_duration"] * BPM / 60.0
    g.check(abs(music.beat_count - want) <= 2.0,
            "beat_count %d, expected ~%.1f (+/-2) over %.1f s"
            % (music.beat_count, want, sim["music_duration"]))
    g.check(music.beat_count == sim["beats"],
            "beat_count %d != the %d synthesised beats"
            % (music.beat_count, sim["beats"]))
    final = rows[-1][1]
    g.check(final.beat_count == music.beat_count,
            "beat_count advanced during the silence gap (%d -> %d)"
            % (music.beat_count, final.beat_count))

    # The silence gap at the end parks the room.
    g.check(final.silent, "the silence gap did not register as silent")
    g.check(final.look == "idle", "silence left the look at %r" % final.look)


def group_5_coverage(g: Group, g_laser: Group, g_mover: Group,
                     show: DMXShow, director: Director,
                     shared: StubShared, frames_per_combo: int) -> None:
    """Every look x every mover program, and every look x every laser cue,
    rendered across the whole drop envelope. Nothing may raise; the safety
    audits run on every frame of it too."""
    heads = load_moving_heads()
    lasers = load_lasers()
    buffers = {u: bytearray(512) for u in
               {h.universe for h in heads} | {las.universe for las in lasers}}
    ctx = ShowContext(heads, zones_of(heads), lasers)
    audit = Audit(g_laser, g_mover)

    drop_cycle = (("none", 0.0), ("hit", 1.0), ("burst", 0.8), ("tail", 0.3))
    now = 5000.0
    dt = 0.025

    def make_frame(look: str, i: int, palette: str) -> ShowFrame:
        phase, env = drop_cycle[(i // max(1, frames_per_combo // 4)) % 4]
        beats = i // 8
        return ShowFrame(
            t=now, beat_count=beats, pulse_count=i // 5,
            beat_phase=(i % 8) / 8.0, bpm=BPM, beat_reliable=(i % 2 == 0),
            bar_count=beats // 4, beat_in_bar=beats % 4,
            phrase_count=beats // 32, phrase_pos=((i % 64) / 64.0),
            section=("build" if look == "lift" else
                     "breakdown" if look == "deep" else "steady"),
            build_intensity=((i % 40) / 40.0), energy=((i % 20) / 20.0),
            silent=(look == "idle"),
            drop_count=1, last_drop_t=now - 0.2, drop_phase=phase, drop_env=env,
            look=look, palette=palette, laser_armed=True, grand_master=1.0,
        )

    combos = 0
    for li, look in enumerate(LOOK_ORDER):
        palette = palettes.PALETTE_ORDER[li % len(palettes.PALETTE_ORDER)]
        for pname in PROGRAM_ORDER:
            prog = MOVER_PROGRAMS[pname]()
            ctx.state = audio(now)
            ctx.now, ctx.dt = now, dt
            try:
                prog.enter(ctx)
            except Exception as e:                    # noqa: BLE001
                g.check(False, "program %s enter raised: %r" % (pname, e))
                continue
            combos += 1
            for i in range(frames_per_combo):
                now += dt
                frame = make_frame(look, i, palette)
                ctx.state = audio(now, phase=(i % 8) / 8.0)
                ctx.now, ctx.dt, ctx.show = now, dt, frame
                ctx.beat, ctx.pulse = (i % 8 == 0), (i % 5 == 0)
                ctx.drop_age = 0.2
                for h in heads:
                    h.reset_defaults()
                try:
                    prog.render(ctx)
                except Exception as e:                # noqa: BLE001
                    g.check(False, "program %s in look %s frame %d raised: %r"
                            % (pname, look, i, e))
                    break
                snaps = [h.snap for h in heads]
                for h in heads:
                    h.finalize(dt, master=1.0, blackout=False)
                    h.blit(buffers)
                audit.movers(buffers, heads, snaps=snaps, dt=dt, blackout=False,
                             where="sweep %s/%s" % (look, pname))

        for cname in CUE_ORDER:
            cue = LASER_CUES[cname]()
            ctx.state = audio(now)
            ctx.now, ctx.dt = now, dt
            ctx.show = make_frame(look, 0, palette)
            try:
                cue.enter(ctx)
            except Exception as e:                    # noqa: BLE001
                g.check(False, "cue %s enter raised: %r" % (cname, e))
                continue
            combos += 1
            for i in range(frames_per_combo):
                now += dt
                frame = make_frame(look, i, palette)
                ctx.state = audio(now, phase=(i % 8) / 8.0)
                ctx.now, ctx.dt, ctx.show = now, dt, frame
                for las in lasers:
                    las.reset_defaults()
                    las.set_gate(True, False, 1.0)
                try:
                    cue.render(ctx)
                except Exception as e:                # noqa: BLE001
                    g.check(False, "cue %s in look %s frame %d raised: %r"
                            % (cname, look, i, e))
                    break
                for las in lasers:
                    las.blit(buffers)
                audit.lasers(buffers, lasers, armed=True, blackout=False,
                             master=1.0, where="sweep %s/%s" % (look, cname))

    g.check(combos == len(LOOK_ORDER) * (len(PROGRAM_ORDER) + len(CUE_ORDER)),
            "only %d of %d look/program/cue combinations ran"
            % (combos, len(LOOK_ORDER) * (len(PROGRAM_ORDER) + len(CUE_ORDER))))

    # Operator overrides: a manual SCENE and an auto PROGRAM must both resolve,
    # and a name in neither registry must be REJECTED rather than latched.
    # (Re-arm first: a laser override still resolves to `off` while disarmed,
    # which is the gate doing its job, not the override failing.)
    director.resume()
    director.arm_lasers(True)
    director.set_master(1.0)
    now = time.perf_counter() + 2000.0
    for name, expect in (("sweep", "sweep"), ("crossover", "crossover"),
                         ("blackout", "blackout")):
        ok = director.set_mover_override(name)
        g.check(ok, "set_mover_override(%r) was rejected" % name)
        st = audio(now)
        shared.state = st
        director._tick(st, now, DT)
        info = show_step(show, st, director.snapshot(), now)
        now += DT
        g.check(info["mover"] == expect,
                "override %r resolved to %r" % (name, info["mover"]))
    g.check("sweep" in SCENES and "crossover" in MOVER_PROGRAMS,
            "the override test no longer covers both registries")

    for name in ("ambient_lines", "drop_burst"):
        ok = director.set_laser_override(name)
        g.check(ok, "set_laser_override(%r) was rejected" % name)
        st = audio(now)
        shared.state = st
        director._tick(st, now, DT)
        info = show_step(show, st, director.snapshot(), now)
        now += DT
        g.check(info["cue"] == name, "laser override %r resolved to %r"
                % (name, info["cue"]))

    g.check(director.set_mover_override("no_such_scene") is False,
            "an unknown mover name was accepted")
    g.check(director.set_laser_override("no_such_cue") is False,
            "an unknown laser cue was accepted")
    g.check(director.force_look("no_such_look") is False,
            "an unknown look was accepted")
    g.check(director.force_palette("no_such_palette") is False,
            "an unknown palette was accepted")
    g.check(director.set_mode("sideways") is False, "an unknown mode was accepted")
    g.check(director.set_mover_override(None) is True, "clearing the override failed")
    g.check(director.set_laser_override(None) is True, "clearing the cue failed")
    return audit.frames


def group_6_phrase(g: Group) -> None:
    """32 trusted beats => exactly one phrase increment (PHRASE_BARS = 8)."""
    shared = StubShared()
    director = Director(shared)
    t0 = time.perf_counter() + 3000.0
    increments, prev_phrase = 0, 0
    frame = None
    for now, k, phase, bib in beat_timeline(32, t0):
        st = audio(now, phase=phase, beat_in_bar=bib)
        director._tick(st, now, DT)
        frame = director.snapshot()
        if frame.phrase_count != prev_phrase:
            increments += 1
            prev_phrase = frame.phrase_count
    g.check(frame.beat_count == 32,
            "32 synthesised beats produced beat_count %d" % frame.beat_count)
    g.check(increments == 1,
            "32 beats produced %d phrase increments, expected exactly 1" % increments)
    g.check(frame.phrase_count == 1,
            "phrase_count ended at %d, expected 1" % frame.phrase_count)
    g.check(frame.bar_count == 8,
            "bar_count ended at %d, expected 8" % frame.bar_count)
    g.check(0.0 <= frame.phrase_pos <= 1.0,
            "phrase_pos out of range: %.3f" % frame.phrase_pos)
    g.check(frame.beat_reliable, "grid_confidence 0.9 did not read as reliable")

    # ...and 33 beats trips the second phrase, so the boundary is where we think.
    d2 = Director(StubShared())
    t0 = time.perf_counter() + 4000.0
    last = None
    for now, k, phase, bib in beat_timeline(33, t0):
        st = audio(now, phase=phase, beat_in_bar=bib)
        d2._tick(st, now, DT)
        last = d2.snapshot()
    g.check(last.phrase_count == 2,
            "33 beats gave phrase_count %d, expected 2" % last.phrase_count)


def drive(director: Director, shared: StubShared, t: float, dur: float,
          **kw) -> float:
    """Tick `dur` seconds of trusted-grid audio into a Director. Returns the
    clock. Beats fall every SUBSTEPS ticks, so the phrase clock really runs."""
    end, i = t + dur, 0
    while t < end:
        st = audio(t, phase=(i % SUBSTEPS) / SUBSTEPS,
                   beat_in_bar=(i // SUBSTEPS) % 4, **kw)
        shared.state = st
        director._tick(st, t, DT)
        t += DT
        i += 1
    return t


def group_7_regressions(g: Group) -> None:
    """Focused regressions for the wave-3 review fixes. One assertion per
    defect, each written so it fails on the code as it was."""
    # ── The manual-drop overlay may not steal `blackout` ──────────────────
    shared = StubShared()
    director = Director(shared)
    dmx_show.ArtNetLink = FakeLink
    show = DMXShow(shared, director=director)
    now = time.perf_counter() + 9000.0
    director.set_mover_override("blackout")
    for drop_t in (0.0, now):            # first tick primes the drop latch
        st = audio(now, drop_t=drop_t)
        shared.state = st
        director._tick(st, now, DT)
        frame = director.snapshot()
        info = show_step(show, st, frame, now)
        now += DT
    g.check(frame.drop_phase in ("hit", "burst") and not frame.blackout,
            "the overlay window never opened (phase %r, blackout %r)"
            % (frame.drop_phase, frame.blackout))
    g.check(info["mover"] == "blackout",
            "the blackout override resolved to %r" % info["mover"])
    g.check(show.current_mover() == "blackout",
            "the drop overlay stole the operator's blackout - rendering %r"
            % show.current_mover())
    for h in show.heads:
        raw = head_bytes(show._buffers, h)
        g.check(raw[h.DIMMER] == 0,
                "blackout override during a drop: %s dimmer=%d"
                % (h.name, raw[h.DIMMER]))
        g.check(raw[h.STROBE] == 0,
                "blackout override during a drop: %s strobing" % h.name)
    director.set_mover_override(None)

    # ── MANUAL takes the lasers too, and pins what auto was already doing ──
    director.arm_lasers(True)
    now = drive(director, shared, now, 2.0, mag=900.0, level=140.0)
    auto = director.snapshot()
    g.check(auto.laser_cue != "off",
            "the auto look had no live laser cue; the manual test proves nothing")
    g.check(director.set_mode("manual"), "set_mode('manual') was rejected")
    now = drive(director, shared, now, 0.2, mag=900.0, level=140.0)
    frame = director.snapshot()
    g.check(frame.mover_override == auto.mover_program,
            "manual did not pin the running mover program (%r vs %r)"
            % (frame.mover_override, auto.mover_program))
    g.check(frame.laser_override == auto.laser_cue,
            "manual did not pin the running laser cue (%r vs %r)"
            % (frame.laser_override, auto.laser_cue))
    st = audio(now)
    shared.state = st
    director._tick(st, now, DT)
    info = show_step(show, st, director.snapshot(), now)
    now += DT
    g.check(info["cue"] == auto.laser_cue,
            "the pinned laser cue resolved to %r" % info["cue"])
    # Clearing the cue in MANUAL means the operator asked for nothing, and
    # nothing on a laser is dark — never the Director's look-driven cue.
    director.set_laser_override(None)
    st = audio(now)
    shared.state = st
    director._tick(st, now, DT)
    frame = director.snapshot()
    info = show_step(show, st, frame, now)
    now += DT
    g.check(frame.laser_cue != "off",
            "the Director stopped publishing a cue; the test proves nothing")
    g.check(info["cue"] == "off",
            "MANUAL with no cue pinned still fired %r" % info["cue"])
    # Back to auto: what MANUAL pinned is handed back, what the operator
    # pinned by hand is not.
    director.set_mode("auto")
    now = drive(director, shared, now, 0.2, mag=900.0, level=140.0)
    g.check(director.snapshot().mover_override is None,
            "leaving manual kept the auto-pinned mover override %r"
            % director.snapshot().mover_override)
    director.set_mover_override("crossover")
    director.set_mode("manual")
    director.set_mode("auto")
    g.check(director.snapshot() is not None
            and director._mover_override == "crossover",
            "a hand-set override was cleared by a mode round-trip")
    director.set_mover_override(None)

    # ── Arming is refused behind the blackout latch; resume disarms ───────
    director.panic()
    director.arm_lasers(True)
    now = drive(director, shared, now, 0.1, mag=900.0, level=140.0)
    g.check(not director.snapshot().laser_armed,
            "arm_lasers(True) was accepted while the blackout latch was held")
    director.resume()
    now = drive(director, shared, now, 0.1, mag=900.0, level=140.0)
    frame = director.snapshot()
    g.check(not frame.blackout, "resume() did not lift the blackout")
    g.check(not frame.laser_armed, "resume() published an armed laser state")
    director.arm_lasers(True)
    g.check(director.snapshot() is not None and director._laser_armed,
            "arming after resume was refused")
    director.arm_lasers(False)

    # ── Structural looks leave as soon as the structure does ─────────────
    sh2 = StubShared()
    d2 = Director(sh2)
    t = time.perf_counter() + 11000.0
    t = drive(d2, sh2, t, 12.0, mag=900.0, level=140.0)
    t = drive(d2, sh2, t, 3.0, section="breakdown", mag=200.0, level=60.0)
    g.check(d2.snapshot().look == "deep",
            "a breakdown did not enter 'deep' (look %r)" % d2.snapshot().look)
    t_back, left, end, i = t, None, t + float(cfg.LOOK_MIN_S) + 4.0, 0
    while t < end:
        st = audio(t, phase=(i % SUBSTEPS) / SUBSTEPS,
                   beat_in_bar=(i // SUBSTEPS) % 4, mag=900.0, level=140.0)
        sh2.state = st
        d2._tick(st, t, DT)
        if left is None and d2.snapshot().look != "deep":
            left = t - t_back
        t += DT
        i += 1
    if g.check(left is not None,
               "the room never left 'deep' after the section returned"):
        g.check(left <= STRUCT_EXIT_MIN_S + 0.5,
                "'deep' held %.2f s into a full-energy section (LOOK_MIN_S is "
                "%.1f s; structural looks must leave with the structure)"
                % (left, float(cfg.LOOK_MIN_S)))

    # ── phrase_pos must not freeze in the last bar when the grid goes ─────
    sh3 = StubShared()
    d3 = Director(sh3)
    t0 = t = time.perf_counter() + 12000.0
    for tnow, _k, phase, bib in beat_timeline(30, t0):
        st = audio(tnow, phase=phase, beat_in_bar=bib)
        sh3.state = st
        d3._tick(st, tnow, DT)
        t = tnow
    locked = d3.snapshot().phrase_pos
    g.check(locked > 0.875,
            "the fixture did not park the clock in the last bar (%.3f)" % locked)
    end = t + 3.0 * QUANTIZE_STALE_S
    while t < end:
        t += DT
        st = audio(t, phase=0.0, grid=0.0, bpm=0.0)
        sh3.state = st
        d3._tick(st, t, DT)
    stale = d3.snapshot().phrase_pos
    g.check(stale == 0.0,
            "phrase_pos froze at %.3f with the grid stale (was %.3f) - every "
            "`phrase_pos > 0.875` gate latches on" % (stale, locked))
    g.check(d3.snapshot().phrase_count > 0,
            "the phrase clock was reset rather than held")

    # ── Energy rolling peak decays on the clock, not on the tick count ────
    def peak_after(dt: float, n: int) -> float:
        d = Director(StubShared())
        d._update_energy(audio(0.0, mag=1000.0), 0.01)
        for _ in range(n):
            d._update_energy(audio(0.0, mag=1.0), dt)
        return d._energy_peak
    fast, slow = peak_after(0.01, 100), peak_after(0.1, 10)
    g.check(abs(fast - slow) <= 1e-9 * max(1.0, fast),
            "one second of decay differs with the tick rate: %.6f at 100 Hz "
            "vs %.6f at 10 Hz" % (fast, slow))

    # ── Startup into a silent room parks at idle immediately ─────────────
    sh4 = StubShared()
    d4 = Director(sh4)
    t = time.perf_counter() + 13000.0
    st = audio(t, level=0.5, mag=2.0, grid=0.0, bpm=0.0)
    sh4.state = st
    d4._tick(st, t, DT)
    f4 = d4.snapshot()
    g.check(f4.look == "idle",
            "the first tick of a silent startup published look %r" % f4.look)
    g.check(f4.laser_cue == "off" and f4.mover_program == "drift",
            "a silent startup published %r / %r"
            % (f4.mover_program, f4.laser_cue))
    end = t + float(cfg.AUTOPILOT_SILENCE_S) + float(cfg.LOOK_MIN_S) + 2.0
    worst = "idle"
    while t < end:
        t += DT
        st = audio(t, level=0.5, mag=2.0, grid=0.0, bpm=0.0)
        sh4.state = st
        d4._tick(st, t, DT)
        if d4.snapshot().look != "idle":
            worst = d4.snapshot().look
    g.check(worst == "idle",
            "a silent room reached look %r before parking" % worst)

    # ── The palette rotation mark survives a look change ─────────────────
    d5 = Director(StubShared())
    d5._phrase_count, d5._palette_phrase_mark = 7, 5
    d5._enter_look("impact", 100.0)
    g.check(d5._palette_phrase_mark == 5,
            "a look change reset the palette rotation mark to %d - drops and "
            "builds restart the counter, so the palette never turns over"
            % d5._palette_phrase_mark)

    # ── BuildSpin keeps CH3 in the FORWARD flow band (10-127) ────────────
    probe = ZQ03251Laser(name="flow_probe", universe=0, addr=1)
    pbuf = {0: bytearray(512)}
    cue = LASER_CUES["build_spin"]()
    fctx = ShowContext([], {}, [probe])
    fctx.state = audio(0.0)
    fctx.now, fctx.dt = 6000.0, 0.025
    prev_flow = -1
    for i in range(41):
        b = i / 40.0
        fctx.show = ShowFrame(build_intensity=b, phrase_pos=0.5,
                              laser_armed=True, grand_master=1.0,
                              palette=palettes.DEFAULT_PALETTE)
        probe.reset_defaults()
        probe.set_gate(True, False, 1.0)
        render_cue(cue, fctx)
        probe.blit(pbuf)
        flow = las_bytes(pbuf, probe)[2]
        g.check(10 <= flow <= 127,
                "build_intensity %.2f wrote CH3=%d - outside the 10-127 "
                "forward-flow band (128+ is REVERSE)" % (b, flow))
        g.check(flow >= prev_flow,
                "colour flow went backwards at build_intensity %.2f "
                "(%d -> %d)" % (b, prev_flow, flow))
        prev_flow = flow

    # ── DropSlam stays inside the calibrated pan arc ─────────────────────
    heads = load_moving_heads()
    slam = MOVER_PROGRAMS["drop_slam"]()
    sctx = ShowContext(heads, zones_of(heads), [])
    sctx.state = audio(0.0)
    sctx.now, sctx.dt = 7000.0, 0.025
    sctx.show = ShowFrame(drop_phase="hit", drop_env=1.0, bpm=BPM,
                          beat_reliable=True, palette=palettes.DEFAULT_PALETTE)
    slam.enter(sctx)
    sbuf = {h.universe for h in heads}
    sbuf = {u: bytearray(512) for u in sbuf}
    for h in heads:
        h.reset_defaults()
    slam.render(sctx)
    for h in heads:
        h.finalize(0.025, master=1.0, blackout=False)
        h.blit(sbuf)
    # Per LINE, in each profile's own raw units: the front's FAN and the
    # floor's FAN_TIGHT canopy each spread their heads onto distinct pans and
    # keep every head off the mechanical stops.
    by_line: dict = {}
    for h in heads:
        pan, _tilt = wire_pt(head_bytes(sbuf, h), h)
        top = int(head_units(h))
        g.check(0 < pan < top,
                "drop_slam slammed %s into a mechanical stop: %d" % (h.name, pan))
        by_line.setdefault(type(h).__name__, []).append(pan)
    for line, pans in by_line.items():
        g.check(len(set(pans)) == len(pans),
                "drop_slam's hit collapsed %s heads onto the same pan value: "
                "%r - the request is wider than the calibrated arc"
                % (line, pans))

    # ── The exit blackout is repeated, not a single UDP datagram ──────────
    dmx_show.ArtNetLink = FakeLink
    exiting = DMXShow(StubShared(audio(time.perf_counter())), director=None)
    exiting._link.sent = []
    exiting._blackout_exit()
    zeros = [d for _u, d in exiting._link.sent if set(d) == {0}]
    g.check(len(zeros) >= 3 * len(exiting._universes),
            "the exit path sent %d all-zero frames for %d universe(s); one "
            "lost datagram leaves the lasers emitting"
            % (len(zeros), len(exiting._universes)))
    g.check(exiting._link.closed, "the exit path did not close the link")

    # ── laser_test 'off' clears BOTH units, not just the selection ────────
    import io
    import contextlib
    import laser_test
    old_link = laser_test.ArtNetLink
    laser_test.ArtNetLink = FakeLink
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            bench = laser_test.LaserBench()
            bench._set_armed(True, quiet=True)
            bench._select("l")                    # drive the LEFT unit only
            bench.apply("strobe 6")
            for las in bench.lasers:              # _send_loop strobes them ALL
                las.strobe(6.0, 0.0)
            latched = all(las.ch[0] > 0 for las in bench.lasers)
            bench.apply("off")
            after_off = [las.ch[0] for las in bench.lasers]
            strobe_off = bench.strobe_hz
            bench.apply("strobe 6")
            for las in bench.lasers:
                las.strobe(6.0, 0.0)
            bench.apply("strobe 0")
            after_zero = [las.ch[0] for las in bench.lasers]
        g.check(latched, "the global gate-strobe did not latch both units; "
                         "the laser_test case is not set up")
        g.check(all(v == 0 for v in after_off),
                "laser_test 'off' left CH1 %r - a deselected unit keeps "
                "emitting while the tool prints CH1 = 0" % (after_off,))
        g.check(strobe_off == 0.0, "laser_test 'off' left the gate-strobe on")
        g.check(all(v == 0 for v in after_zero),
                "laser_test 'strobe 0' left CH1 %r ('0 = off' per its own "
                "command help)" % (after_zero,))
    finally:
        laser_test.ArtNetLink = old_link

    # ── The triangle drop burst still strobes at the 20 fps idle cadence ──
    class StubWLED:
        def set_pixels(self, buf) -> None:
            pass

        def set_all_segments_solid(self, cols) -> None:
            pass

        def set_power(self, on) -> None:
            pass

    from effects.triangle import TriangleRenderer
    tri = TriangleRenderer(StubWLED(), cfg)
    on_frames = off_frames = 0
    for i in range(int(float(cfg.DROP_BURST_S) * 20.0)):
        age = i / 20.0                            # wled_builtin idle cadence
        base = time.perf_counter()
        fr = ShowFrame(drop_phase=("hit" if age < float(cfg.DROP_HIT_S)
                                   else "burst"),
                       drop_env=1.0, last_drop_t=base - age,
                       palette=palettes.DEFAULT_PALETTE)
        tri.update(audio(base, level=40.0), frame=fr)
        if int(tri._buf[0].max()) >= 250:
            on_frames += 1
        else:
            off_frames += 1
    g.check(on_frames > 0 and off_frames > 0,
            "the triangle drop burst aliased at 20 fps: %d lit / %d dark "
            "frames (a solid wash, not a strobe)" % (on_frames, off_frames))


def group_8_motion(g: Group) -> None:
    """CHOREOGRAPHY.md section 5 — "motion realism". For each groove-family
    program over 35 s of steady state at 124 BPM:

      1. >= 98 % of LIT frames (dimmer > 0.05, no snap) command per-frame
         pan/tilt deltas inside the slew budget — authored motion is never
         the thing the finalize() clamp has to rescue;
      2. every over-budget commanded frame is dark or snapping (the
         dark-move rule);
      3. cumulative commanded |dpan| on the OUTER heads meets the travel
         floor (line_wave / phrase_fan >= 1.2 arc per 30 s; drift and
         breakdown_drift are exempt — near-stillness is their design).

    The deltas are measured on the COMMANDED position (the channel bytes the
    program wrote, read before finalize()), because finalize() clamps the
    wire values into budget by force — measuring after it would prove only
    that the clamp exists, not that the choreography respects it.

    v2.1: with the floor line patched, its 4 heads are held to the SAME slew
    and dark-move rules, in their own 8-bit units. The travel floors stay on
    the FRONT line's outer heads — section 5's numbers are about the booth
    choreography and must hold identically on both patches (the front voice
    is unchanged by the floor's presence); the floor voice's own motion is
    group 9's business.

    Then, for every laser cue in every drop phase: CH4 stays < 192 (the anim
    clipart groups are banned from cues) and CH6 stays <= 1 (never the
    built-in dynamics)."""
    heads = load_moving_heads()
    zones = zones_of(heads)
    n = len(heads)
    dt = 0.025
    frames = 1400                                    # 35 s of steady state
    budgets = [head_budgets(h, dt) for h in heads]
    arcs = [pan_arc_raw(h) for h in heads]
    tilt_arcs = [tilt_arc_raw(h) for h in heads]
    front = zones.get("booth") or heads
    front_set = {heads.index(h) for h in front}
    front_idx = [heads.index(front[0]), heads.index(front[-1])]
    phrase_beats = 4 * int(getattr(cfg, "PHRASE_BARS", 8))
    phrase_s = phrase_beats * BEAT_S
    dim_dark = int(0.05 * 255)                       # dimmer <= 0.05 = "dark"

    def steady_frame(t: float) -> ShowFrame:
        beats = int(t / BEAT_S)
        return ShowFrame(
            t=t, beat_count=beats, pulse_count=beats,
            beat_phase=(t / BEAT_S) % 1.0, bpm=BPM, beat_reliable=True,
            bar_count=beats // 4, beat_in_bar=beats % 4,
            phrase_count=beats // phrase_beats,
            phrase_pos=(t % phrase_s) / phrase_s,
            section="steady", build_intensity=0.0, energy=0.5,
            drop_phase="none", drop_env=0.0, look="groove",
            palette=palettes.DEFAULT_PALETTE,
            laser_armed=False, grand_master=1.0)

    groove_family = ("drift", "line_wave", "crossover", "phrase_fan",
                     "center_bloom", "breakdown_drift")
    floors = {"line_wave": 1.2, "phrase_fan": 1.2}   # arc per 30 s, outer heads
    buffers = {h.universe: bytearray(512) for h in heads}
    base = 20000.0

    for pname in groove_family:
        prog = MOVER_PROGRAMS[pname]()
        ctx = ShowContext(heads, zones, [])
        for h in heads:                              # fresh fixture state per run
            h._last_pan = h._last_tilt = None
            h.snap = False
        ctx.state = audio(base)
        ctx.now, ctx.dt = base, dt
        try:
            prog.enter(ctx)
        except Exception as e:                       # noqa: BLE001
            g.check(False, "program %s enter raised: %r" % (pname, e))
            continue

        prev: list = [None] * n
        lit_total = lit_ok = over_lit = 0
        first_over = ""
        outer = set(front_idx) if len(front) > 1 else {front_idx[0]}
        travel = {i: 0.0 for i in outer}
        completed = True

        for i in range(frames):
            t = i * dt
            now = base + t
            fr = steady_frame(t)
            ctx.state = audio(now, phase=fr.beat_phase,
                              beat_in_bar=fr.beat_in_bar)
            ctx.now, ctx.dt, ctx.show = now, dt, fr
            ctx.beat, ctx.pulse, ctx.drop_age = False, False, 1e9
            for h in heads:
                h.reset_defaults()
            try:
                prog.render(ctx)
            except Exception as e:                   # noqa: BLE001
                g.check(False, "program %s frame %d raised: %r" % (pname, i, e))
                completed = False
                break
            for hi, h in enumerate(heads):
                pan, tilt = commanded_pt(h)          # COMMANDED, pre-finalize
                dim, snap = h.ch[h.DIMMER], h.snap
                budget_pan, budget_tilt = budgets[hi]
                p = prev[hi]
                if p is not None:
                    dp, dtl = abs(pan - p[0]), abs(tilt - p[1])
                    lit = dim > dim_dark and not snap
                    over = dp > budget_pan or dtl > budget_tilt
                    if lit:
                        lit_total += 1
                        if not over:
                            lit_ok += 1
                    if over and lit:
                        over_lit += 1
                        if not first_over:
                            first_over = ("%s frame %d dpan=%d dtilt=%d "
                                          "dim=%d" % (h.name, i, dp, dtl, dim))
                    if hi in travel:
                        travel[hi] += dp / arcs[hi]
                prev[hi] = (pan, tilt)
                h.finalize(dt, master=1.0, blackout=False)
                h.blit(buffers)
        if not completed:
            continue

        dur = (frames - 1) * dt
        g.check(lit_total > 200,
                "%s: only %d lit frames in %.0f s - the audit saw nothing"
                % (pname, lit_total, dur))
        ratio = lit_ok / max(1, lit_total)
        g.check(ratio >= 0.98,
                "%s: only %.2f%% of %d lit frames commanded inside the slew "
                "budget (need >= 98%%) - lit motion is being clipped"
                % (pname, 100.0 * ratio, lit_total))
        g.check(over_lit == 0,
                "%s: %d over-budget frame(s) were neither dark nor snapping "
                "(first: %s) - the dark-move rule is broken"
                % (pname, over_lit, first_over))
        floor = floors.get(pname)
        if floor is not None:
            for hi, tr in sorted(travel.items()):
                scaled = tr * 30.0 / dur
                g.check(scaled >= floor,
                        "%s: outer head %d travelled %.2f arc per 30 s "
                        "(floor %.1f) - the look reads as a slideshow"
                        % (pname, hi, scaled, floor))

    # ── Lasers: no anim groups, no built-in dynamics — any cue, any phase ──
    lasers = load_lasers()
    lbuf = {las.universe: bytearray(512) for las in lasers}
    lctx = ShowContext([], {}, lasers)
    drop_cycle = (("none", 0.0), ("hit", 1.0), ("burst", 0.8), ("tail", 0.3))
    lnow = 30000.0
    GROUP_CH, DYN_CH = 3, 5                          # CH4 / CH6, 0-based
    for cname in CUE_ORDER:
        for phase, env in drop_cycle:
            cue = LASER_CUES[cname]()
            lctx.state = audio(lnow)
            lctx.now, lctx.dt = lnow, dt
            lctx.show = ShowFrame(drop_phase=phase, drop_env=env, bpm=BPM,
                                  laser_armed=True, grand_master=1.0,
                                  palette=palettes.DEFAULT_PALETTE)
            try:
                cue.enter(lctx)
            except Exception as e:                   # noqa: BLE001
                g.check(False, "cue %s enter raised: %r" % (cname, e))
                continue
            for i in range(48):
                lnow += dt
                fr = ShowFrame(
                    t=lnow, beat_count=i // 8, pulse_count=i // 5,
                    beat_phase=(i % 8) / 8.0, bpm=BPM,
                    beat_reliable=(i % 2 == 0),
                    bar_count=i // 32, beat_in_bar=(i // 8) % 4,
                    phrase_count=i // 64, phrase_pos=(i % 48) / 48.0,
                    section="steady", build_intensity=i / 47.0, energy=0.6,
                    drop_count=1, last_drop_t=lnow - 0.2,
                    drop_phase=phase, drop_env=env, look="impact",
                    palette=palettes.DEFAULT_PALETTE,
                    laser_armed=True, grand_master=1.0)
                lctx.state = audio(lnow)
                lctx.now, lctx.dt, lctx.show = lnow, dt, fr
                for las in lasers:
                    las.reset_defaults()
                    las.set_gate(True, False, 1.0)
                try:
                    cue.render(lctx)
                except Exception as e:               # noqa: BLE001
                    g.check(False, "cue %s phase %s frame %d raised: %r"
                            % (cname, phase, i, e))
                    break
                for las in lasers:
                    las.blit(lbuf)
                    raw = las_bytes(lbuf, las)
                    g.check(raw[GROUP_CH] < 192,
                            "cue %s phase %s: %s CH4=%d - an anim clipart "
                            "group" % (cname, phase, las.name, raw[GROUP_CH]))
                    g.check(raw[DYN_CH] <= 1,
                            "cue %s phase %s: %s CH6=%d - built-in dynamics"
                            % (cname, phase, las.name, raw[DYN_CH]))

    # ── v4 CHOREOGRAPHY 8.1: the three-tier motion license ────────────────
    # groove stays at 0.5 arc/s lit; peak-look frames may author up to 0.9;
    # drop blocks / impact frames up to 1.15 (82% of the 1.4 slew budget —
    # the clamp must NEVER touch authored motion, so a lit frame over its
    # tier ceiling IS a clipped frame). Fast lit motion (> 0.5 arc/s) must
    # additionally be line-coherent: a shared motion vector, or a phased
    # wave. Coherence is detected as a per-frame direction vote with a
    # common-period wave-family fallback (period detune <= 15% plus
    # estimator slack, per 8.1). Programs that never exceed the groove rate
    # pass vacuously — the checks bite on v4's licensed moves, wherever the
    # production tree registers them.
    lic_frames = 800
    tier_cases = (
        ("groove", 0.5, dict(look="groove", energy=0.5,
                             drop_phase="none", drop_env=0.0)),
        ("peak", 0.9, dict(look="peak", energy=0.85,
                           drop_phase="none", drop_env=0.0)),
        ("impact", 1.15, dict(look="impact", energy=0.9,
                              drop_phase="sustain", drop_env=0.7,
                              drop_bar=9.0, drop_section_bars=32.0,
                              drop_block=1, drop_fill=0.0, drop_arc="A",
                              drop_escalation=1)),
    )
    for tname, ceil_arc, tkw in tier_cases:
        in_drop = tkw["drop_phase"] != "none"
        for pname in PROGRAM_ORDER:
            prog = MOVER_PROGRAMS[pname]()
            lctx2 = ShowContext(heads, zones, [])
            for h in heads:
                h._last_pan = h._last_tilt = None
                h.snap = False
            base_t = 60000.0
            lctx2.state = audio(base_t)
            lctx2.now, lctx2.dt = base_t, dt
            try:
                prog.enter(lctx2)
            except Exception as e:                   # noqa: BLE001
                g.check(False, "license %s/%s enter raised: %r"
                        % (tname, pname, e))
                continue
            prev = [None] * n
            over = 0
            first_over = ""
            fast_frames = incoherent = 0
            flips = [0] * n
            prev_sign = [0] * n
            for i in range(lic_frames):
                t = i * dt
                now = base_t + t
                beats = int(t / BEAT_S)
                fr = mk_frame(
                    t=now, beat_count=beats, pulse_count=beats,
                    beat_phase=(t / BEAT_S) % 1.0, bpm=BPM,
                    beat_reliable=True,
                    bar_count=beats // 4, beat_in_bar=beats % 4,
                    phrase_count=beats // phrase_beats,
                    phrase_pos=(t % phrase_s) / phrase_s,
                    section="steady", build_intensity=0.0,
                    drop_count=(1 if in_drop else 0),
                    last_drop_t=(now - 18.0 if in_drop else 0.0),
                    palette=palettes.DEFAULT_PALETTE,
                    laser_armed=False, grand_master=1.0, **tkw)
                lctx2.state = audio(now, phase=fr.beat_phase,
                                    beat_in_bar=fr.beat_in_bar)
                lctx2.now, lctx2.dt, lctx2.show = now, dt, fr
                lctx2.beat, lctx2.pulse = False, False
                lctx2.drop_age = 18.0 if in_drop else 1e9
                for h in heads:
                    h.reset_defaults()
                try:
                    prog.render(lctx2)
                except Exception as e:               # noqa: BLE001
                    g.check(False, "license %s/%s frame %d raised: %r"
                            % (tname, pname, i, e))
                    break
                fast_dirs = []
                for hi, h in enumerate(heads):
                    pan, tilt = commanded_pt(h)
                    dim, snap = h.ch[h.DIMMER], h.snap
                    p = prev[hi]
                    prev[hi] = (pan, tilt)
                    if p is None:
                        continue
                    dp, dtl = pan - p[0], tilt - p[1]
                    if hi in front_set and abs(dp) > 1.0:
                        s = 1 if dp > 0 else -1
                        if prev_sign[hi] and s != prev_sign[hi]:
                            flips[hi] += 1
                        prev_sign[hi] = s
                    if not (dim > dim_dark and not snap):
                        continue        # dark moves stay group 8's business
                    rate = max(abs(dp) / arcs[hi],
                               abs(dtl) / tilt_arcs[hi]) / dt
                    ceil_eff = (ceil_arc * 1.08
                                + (2.0 / min(arcs[hi], tilt_arcs[hi])) / dt)
                    if rate > ceil_eff:
                        over += 1
                        if not first_over:
                            first_over = ("%s frame %d rate %.2f arc/s"
                                          % (h.name, i, rate))
                    if hi in front_set and rate > 0.55:
                        if abs(dp) / arcs[hi] >= abs(dtl) / tilt_arcs[hi]:
                            fast_dirs.append(1 if dp >= 0 else -1)
                        else:
                            fast_dirs.append(1 if dtl >= 0 else -1)
                if len(fast_dirs) >= 2:
                    fast_frames += 1
                    pos = sum(1 for s in fast_dirs if s > 0)
                    minority = (min(pos, len(fast_dirs) - pos)
                                / float(len(fast_dirs)))
                    if minority > 0.34:
                        incoherent += 1
            g.check(over == 0,
                    "license tier %s: %s authored %d lit frame(s) above the "
                    "%.2f arc/s ceiling (first: %s) - licensed motion must "
                    "never be slew-clipped (8.1)"
                    % (tname, pname, over, ceil_arc, first_over))
            if fast_frames >= 20:
                dur_l = lic_frames * dt
                periods = [2.0 * dur_l / f for hi2, f in enumerate(flips)
                           if hi2 in front_set and f >= 4]
                family_ok = (len(periods) >= 2
                             and max(periods) / max(min(periods), 1e-9)
                             <= 1.35)
                g.check(family_ok or incoherent <= 0.02 * fast_frames,
                        "license tier %s: %s ran %d fast lit frames, %d "
                        "incoherent (no shared vector, no common-period "
                        "family) - fast incoherent motion is the banned "
                        "amateur signature (8.1)"
                        % (tname, pname, fast_frames, incoherent))


def group_9_floor(g: Group) -> None:
    """CHOREOGRAPHY.md section 6 — the second line's regression. Needs the
    12-head patch; the other half of section 6's demand ("every program
    renders with floor present AND with floor empty") is the full 8-head pass
    of this whole suite, which main() runs after this.

    Fixture-level, against SHOW_ARCHITECTURE 0.2: CH10 (auto mode) and CH11
    (reset) pinned to 0 on the wire even against raw pokes of 255; colour
    clamped <= 139 and gobo <= 127 in the setters AND re-clamped at blit;
    prism rotation byte INVERTED (128 = fastest on this model) so the shared
    rotate(0..1) slow->fast contract holds; CH9 focus on the wire every frame
    from MID_FOCUS_DEFAULT; 8-bit pan/tilt mapped into MID_PAN/TILT_MIN..MAX
    with the MID_*_INVERT flags; the slew memory surviving reset_defaults and
    `snap` bypassing it, exactly like the booth head.

    Program-level: every program x drop phase renders 240 frames on the full
    12-head patch with a hostile ch[AUTO]=255 / ch[RESET]=255 poked into every
    mid head every frame (colour/gobo 255 pokes on alternate frames). The pins
    and clamps must win on the wire on every single frame, the prism byte must
    stay in {0} | [100,255], and the floor line must obey the front's own
    discipline: a lit commanded move stays inside the slew budget; anything
    over budget is dark or snapping."""
    heads = load_moving_heads()
    mids = [h for h in heads if is_mid(h)]
    booth = [h for h in heads if not is_mid(h)]
    if not g.check(len(mids) == 4 and len(booth) == 8,
                   "expected the 12-head patch (8 beam12 + 4 mid11), got "
                   "%d + %d - is config.py's patch table intact?"
                   % (len(booth), len(mids))):
        return
    g.check([h.zone for h in mids] == ["middle"] * 4,
            "mid heads not zoned 'middle': %r" % [h.zone for h in mids])
    g.check([h.addr for h in mids] == [400, 411, 422, 433],
            "mid heads not at d400/d411/d422/d433: %r" % [h.addr for h in mids])
    g.check(all(len(h.ch) == 11 for h in mids),
            "a mid head does not own 11 channels")

    # ── API parity: one program must be able to speak to both lines ───────
    for name in ("set_pan", "set_tilt", "set_pan_raw", "set_tilt_raw",
                 "set_speed", "set_dimmer", "set_strobe", "set_color",
                 "set_gobo", "set_prism", "reset_defaults", "finalize",
                 "blit"):
        g.check(callable(getattr(MidMovingHead, name, None)),
                "MidMovingHead is missing %s() - the shared program API is "
                "broken" % name)

    probe = MidMovingHead(name="probe_mid", universe=0, addr=1, zone="middle")
    pbuf = {0: bytearray(512)}

    def wire() -> list:
        probe.blit(pbuf)
        return list(pbuf[0][0:11])

    # ── CH10/CH11 pins beat raw pokes ─────────────────────────────────────
    probe.reset_defaults()
    probe.ch[probe.AUTO] = 255
    probe.ch[probe.RESET] = 255
    raw = wire()
    g.check(raw[probe.AUTO] == 0,
            "raw CH10 poke reached the wire: %d (>= 60 hands the head to its "
            "internal auto/sound shows)" % raw[probe.AUTO])
    g.check(raw[probe.RESET] == 0,
            "raw CH11 poke reached the wire: %d (>= 250 held 5 s resets the "
            "fixture mid-set)" % raw[probe.RESET])

    # ── Colour/gobo auto-cycle clamps: setter AND wire ────────────────────
    probe.reset_defaults()
    probe.set_color(255)
    probe.set_gobo(255)
    g.check(probe.ch[probe.COLOR] == 139,
            "set_color(255) wrote %d, expected the 139 clamp (140+ is the "
            "fixture's own colour-cycle)" % probe.ch[probe.COLOR])
    g.check(probe.ch[probe.GOBO] == 127,
            "set_gobo(255) wrote %d, expected the 127 clamp (129+ is the "
            "auto pattern-cycle)" % probe.ch[probe.GOBO])
    probe.ch[probe.COLOR] = 255              # a scene poking bytes directly
    probe.ch[probe.GOBO] = 255
    raw = wire()
    g.check(raw[probe.COLOR] <= 139,
            "raw colour poke reached the wire: %d > 139" % raw[probe.COLOR])
    g.check(raw[probe.GOBO] <= 127,
            "raw gobo poke reached the wire: %d > 127" % raw[probe.GOBO])
    for cname, v in getattr(cfg, "MID_COLORS", {}).items():
        g.check(0 <= int(v) <= 139, "MID_COLORS[%r] = %r outside 0-139"
                % (cname, v))
    for gname, v in getattr(cfg, "MID_GOBOS", {}).items():
        g.check(0 <= int(v) <= 127, "MID_GOBOS[%r] = %r outside 0-127"
                % (gname, v))

    # ── Prism: off / static / INVERTED rotation band ──────────────────────
    probe.set_prism(False)
    g.check(probe.ch[probe.PRISM] == 0,
            "prism off wrote %d" % probe.ch[probe.PRISM])
    probe.set_prism(True, rotate=0.0)
    g.check(100 <= probe.ch[probe.PRISM] <= 127,
            "static prism wrote %d, outside the 100-127 band"
            % probe.ch[probe.PRISM])
    prev_b = 256
    for k in range(1, 21):
        probe.set_prism(True, rotate=k / 20.0)
        b = probe.ch[probe.PRISM]
        g.check(128 <= b <= 255,
                "prism rotation byte %d outside 128-255 at rotate %.2f"
                % (b, k / 20.0))
        g.check(b <= prev_b,
                "prism byte ROSE %d -> %d at rotate %.2f - rotate 0..1 must "
                "map monotonically onto fast->slow bytes (128 = fastest on "
                "this model, the inverse of the booth head)"
                % (prev_b, b, k / 20.0))
        prev_b = b
    g.check(prev_b == 128,
            "rotate=1.0 gave byte %d, expected 128 (this model's fastest)"
            % prev_b)
    # ...and the booth head's band runs the other way, which is the point of
    # the inversion: one cue value, the same spin on both lines.
    bprobe = MovingHead(name="probe_beam", universe=0, addr=100, zone="booth")
    bprobe.set_prism(True, rotate=1.0)
    g.check(bprobe.ch[bprobe.PRISM] == 255,
            "booth prism rotate=1.0 wrote %d, expected 255 - the shared "
            "contract this class inverts against has moved"
            % bprobe.ch[bprobe.PRISM])

    # ── 8-bit arc mapping with inverts (config restored afterwards) ───────
    keys = ("MID_PAN_MIN", "MID_PAN_MAX", "MID_PAN_INVERT",
            "MID_TILT_MIN", "MID_TILT_MAX", "MID_TILT_INVERT")
    saved = {k: getattr(cfg, k) for k in keys if hasattr(cfg, k)}
    try:
        cfg.MID_PAN_MIN, cfg.MID_PAN_MAX, cfg.MID_PAN_INVERT = 0.2, 0.8, False
        probe.set_pan(0.0)
        lo_b = probe.ch[probe.PAN]
        probe.set_pan(1.0)
        hi_b = probe.ch[probe.PAN]
        probe.set_pan(0.5)
        mid_b = probe.ch[probe.PAN]
        g.check(lo_b == int(0.2 * 255) and hi_b == int(0.8 * 255),
                "8-bit arc mapping wrong: pan 0/1 -> bytes %d/%d, expected "
                "51/204 for a 0.2..0.8 arc" % (lo_b, hi_b))
        g.check(lo_b < mid_b < hi_b,
                "pan 0.5 -> byte %d, not between the arc edges %d..%d"
                % (mid_b, lo_b, hi_b))
        cfg.MID_PAN_INVERT = True
        probe.set_pan(0.0)
        g.check(probe.ch[probe.PAN] == hi_b,
                "MID_PAN_INVERT did not flip: pan 0 -> byte %d, expected %d"
                % (probe.ch[probe.PAN], hi_b))
        cfg.MID_TILT_MIN, cfg.MID_TILT_MAX = 0.0, 1.0
        cfg.MID_TILT_INVERT = True
        probe.set_tilt(0.25)
        g.check(probe.ch[probe.TILT] == int(0.75 * 255),
                "MID_TILT_INVERT did not flip: tilt 0.25 -> byte %d, expected "
                "%d" % (probe.ch[probe.TILT], int(0.75 * 255)))
    finally:
        for k, v in saved.items():
            setattr(cfg, k, v)

    # ── CH9 focus rides the config default every frame; set_focus overrides ──
    focus_want = max(0, min(255, int(getattr(cfg, "MID_FOCUS_DEFAULT", 128))))
    probe.reset_defaults()
    raw = wire()
    g.check(raw[probe.FOCUS] == focus_want,
            "CH9 after reset_defaults is %d, expected MID_FOCUS_DEFAULT %d"
            % (raw[probe.FOCUS], focus_want))
    g.check(raw[probe.SPEED] == int(getattr(cfg, "MID_SPEED", 0)),
            "CH3 after reset_defaults is %d, expected MID_SPEED %d"
            % (raw[probe.SPEED], int(getattr(cfg, "MID_SPEED", 0))))
    probe.set_focus(200)
    raw = wire()
    g.check(raw[probe.FOCUS] == 200, "set_focus(200) did not reach the wire")

    # ── Slew memory survives reset_defaults; snap bypasses; both 8-bit ────
    probe.reset_defaults()
    probe.set_pan_raw(0.0)
    probe.set_tilt_raw(0.0)
    probe.finalize(0.025)                    # first frame adopts the target
    probe.reset_defaults()                   # a frame later, a scene asks FAR
    probe.set_pan_raw(1.0)
    probe.finalize(0.025)
    budget = slew_budget(0.025, getattr(cfg, "MID_PAN_MIN", 0.0),
                         getattr(cfg, "MID_PAN_MAX", 1.0), 255.0)
    g.check(0 < probe.ch[probe.PAN] <= budget + 1,
            "the slew memory did not survive reset_defaults: pan jumped to "
            "byte %d (frame budget %.1f)" % (probe.ch[probe.PAN], budget))
    probe.reset_defaults()
    probe.set_pan_raw(0.0)
    probe.snap = True
    probe.finalize(0.025)
    g.check(probe.ch[probe.PAN] == 0 and not probe.snap,
            "snap did not bypass the mid slew clamp (pan byte %d) or was not "
            "cleared" % probe.ch[probe.PAN])

    # ── Every program x drop phase, floor patched, hostile pokes ──────────
    zones = zones_of(heads)
    buffers = {h.universe: bytearray(512) for h in heads}
    dt = 0.025
    frames = 240
    drop_cycle = (("none", 0.0), ("hit", 1.0), ("burst", 0.8), ("tail", 0.4))
    dim_dark = int(0.05 * 255)
    base = 40000.0
    floor_lit = 0

    for pname in PROGRAM_ORDER:
        for phase, env in drop_cycle:
            prog = MOVER_PROGRAMS[pname]()
            ctx = ShowContext(heads, zones, [])
            for h in heads:                  # fresh fixture state per run
                h._last_pan = h._last_tilt = None
                h.snap = False
            ctx.state = audio(base)
            ctx.now, ctx.dt = base, dt
            try:
                prog.enter(ctx)
            except Exception as e:                   # noqa: BLE001
                g.check(False, "%s enter raised: %r" % (pname, e))
                continue
            prev = {h.name: None for h in mids}
            for i in range(frames):
                t = i * dt
                now = base + t
                beats = int(t / BEAT_S)
                fr = ShowFrame(
                    t=now, beat_count=beats, pulse_count=beats,
                    beat_phase=(t / BEAT_S) % 1.0, bpm=BPM,
                    beat_reliable=True,
                    bar_count=beats // 4, beat_in_bar=beats % 4,
                    phrase_count=beats // 32,
                    phrase_pos=(t % (32.0 * BEAT_S)) / (32.0 * BEAT_S),
                    section="steady",
                    build_intensity=(0.7 if pname == "build_rise" else 0.0),
                    energy=0.6, drop_count=1, last_drop_t=now - 0.2,
                    drop_phase=phase, drop_env=env, look="impact",
                    palette=palettes.DEFAULT_PALETTE,
                    laser_armed=False, grand_master=1.0)
                ctx.state = audio(now, phase=fr.beat_phase,
                                  beat_in_bar=fr.beat_in_bar)
                ctx.now, ctx.dt, ctx.show = now, dt, fr
                ctx.beat, ctx.pulse, ctx.drop_age = False, False, 0.2
                for h in heads:
                    h.reset_defaults()
                try:
                    prog.render(ctx)
                except Exception as e:               # noqa: BLE001
                    g.check(False, "%s/%s frame %d raised: %r"
                            % (pname, phase, i, e))
                    break
                # The floor voice's slew discipline, on the COMMANDED bytes.
                for h in mids:
                    pan, tilt = h.ch[h.PAN], h.ch[h.TILT]
                    dim, snap = h.ch[h.DIMMER], h.snap
                    p = prev[h.name]
                    if p is not None:
                        bp, bt = head_budgets(h, dt)
                        over = (abs(pan - p[0]) > bp
                                or abs(tilt - p[1]) > bt)
                        g.check(not (over and dim > dim_dark and not snap),
                                "%s/%s frame %d: %s commanded an over-budget "
                                "move while LIT (dpan=%d dtilt=%d dim=%d) - "
                                "the dark-move rule is broken on the floor "
                                "line" % (pname, phase, i, h.name,
                                          abs(pan - p[0]), abs(tilt - p[1]),
                                          dim))
                    prev[h.name] = (pan, tilt)
                    if dim > dim_dark:
                        floor_lit += 1
                # The hostile pokes: what a stray scene or bench script could
                # do between render and the wire. The pins/clamps must win.
                for h in mids:
                    h.ch[h.AUTO] = 255
                    h.ch[h.RESET] = 255
                    if i % 2:
                        h.ch[h.COLOR] = 255
                        h.ch[h.GOBO] = 255
                for h in heads:
                    h.finalize(dt, master=1.0, blackout=False)
                    h.blit(buffers)
                for h in mids:
                    raw = head_bytes(buffers, h)
                    g.check(raw[h.AUTO] == 0,
                            "%s/%s frame %d: %s CH10=%d on the wire"
                            % (pname, phase, i, h.name, raw[h.AUTO]))
                    g.check(raw[h.RESET] == 0,
                            "%s/%s frame %d: %s CH11=%d on the wire"
                            % (pname, phase, i, h.name, raw[h.RESET]))
                    g.check(raw[h.COLOR] <= 139,
                            "%s/%s frame %d: %s colour byte %d > 139"
                            % (pname, phase, i, h.name, raw[h.COLOR]))
                    g.check(raw[h.GOBO] <= 127,
                            "%s/%s frame %d: %s gobo byte %d > 127"
                            % (pname, phase, i, h.name, raw[h.GOBO]))
                    g.check(raw[h.PRISM] == 0 or 100 <= raw[h.PRISM] <= 255,
                            "%s/%s frame %d: %s prism byte %d in the dead "
                            "1-99 band" % (pname, phase, i, h.name,
                                           raw[h.PRISM]))
                    g.check(raw[h.FOCUS] == focus_want,
                            "%s/%s frame %d: %s CH9=%d, expected the "
                            "MID_FOCUS_DEFAULT %d a program never overrides"
                            % (pname, phase, i, h.name, raw[h.FOCUS],
                               focus_want))
                    g.check(all(0 <= c <= 255 for c in raw),
                            "%s/%s frame %d: %s byte out of range: %r"
                            % (pname, phase, i, h.name, raw))

    g.check(floor_lit > 1000,
            "the floor line was lit on only %d head-frames across the whole "
            "sweep - the answer voice never spoke" % floor_lit)


# ══════════════════════════════════════════════════════════════════════
# group 10 — the SongBrain timeline layer (SONGBRAIN 8: sim group "timeline")
# ══════════════════════════════════════════════════════════════════════
def group_10_timeline(g: Group) -> None:
    """The ceremony state machine, folded in from tests/test_timeline.py.

    The sim is THE regression home, so the timeline layer has to be reachable
    from the one script that runs before every gig. Rather than copy six
    groups' worth of assertions (and let the copy rot), this RUNS
    test_timeline's own group bodies against its own fake-lock machinery,
    with an adapter that forwards every check into this group. Editing
    test_timeline therefore edits the sim, which is the point — the
    standalone harness stays a standalone harness.

    What is covered (see test_timeline's docstring for the full statement):
      1  lock -> trench(-16 bars) -> strip(-8) -> convergence(-4) -> blinks
         (-1 bar) -> THE GASP(-1 beat) -> slam at the scheduled instant ->
         sustain plateau -> tail
      2  gasp gating: conf 0.8 arms level 2 only and never gasps
      3  abort easing: lock dies mid-trench, room_dim eases back over a bar
      4  v2 identity: timeline_conf 0 is field-for-field the no-provider show
      5  novelty budgets: ceremony-3 4/h, gasp 1/song
      6  wled_builtin refuses ceremonies outright
      7  operator drop absorbs the ceremony; suppression-window lifecycle
      8  per-song resets: moments, sustain plateau, artifact-less locks
      9  octave reconciliation (half-time live grid vs library beats)
     10  timeline beat authority: a locked, self-vouching artifact grid owns
         the beat, so a flapping live BeatClock costs the room nothing
    """
    class Adapter:
        """test_timeline.Group's surface (it only ever calls .check)."""

        def __init__(self, sink: Group, tag: str) -> None:
            self.sink, self.tag = sink, tag

        def check(self, cond, msg: str) -> bool:
            return self.sink.check(cond, "%s: %s" % (self.tag, msg))

    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    # test_timeline disables logging wholesale at import (it audits frames, not
    # logs). This script's ErrorSink IS an assertion, so the disable level is
    # saved and restored around the import — otherwise every later group's
    # "production code logged no errors" check would go quietly vacuous.
    disable_was = logging.root.manager.disable
    try:
        import test_timeline as tt
    except Exception as e:                                    # noqa: BLE001
        g.check(False, "tests/test_timeline.py did not import: %r" % e)
        return
    finally:
        logging.disable(disable_was)

    bodies = [(1, tt.group_1, "full ceremony"),
              (2, tt.group_2, "gasp gate"),
              (3, tt.group_3, "abort easing"),
              (4, tt.group_4, "v2 identity"),
              (5, tt.group_5, "novelty budgets"),
              (6, tt.group_6, "wled_builtin"),
              (7, tt.group_7, "manual drop + suppression"),
              (8, tt.group_8, "per-song resets"),
              (9, tt.group_9, "octave reconciliation"),
              (10, tt.group_10, "timeline beat authority")]
    for num, body, title in bodies:
        try:
            body(Adapter(g, "t%d %s" % (num, title)))
        except Exception as e:                                # noqa: BLE001
            g.check(False, "t%d %s raised %r" % (num, title, e))


# ══════════════════════════════════════════════════════════════════════
# group 11 — ceiling realism (SONGBRAIN 8 / R6: hull, depth, fps, 10 Hz,
#            no black while loud)
# ══════════════════════════════════════════════════════════════════════
def group_11_ceiling(g: Group) -> None:
    """R6's five ceiling gates, folded in from tests/test_led_programs.py.

    The full harness sweeps ten programs x eleven palettes x five profiles;
    that is a 550-run matrix and belongs in the dedicated script. What the
    pre-gig sim needs is the part that fails VISIBLY in a room: colour that
    escapes the palette, a depth axis pointing the wrong way, motion that
    changes with the frame rate, a strobe over the house 10 Hz rule, and a
    ceiling that goes black while the music is loud. Those five run here,
    against the real LedShow host, reusing the harness's own helpers so the
    two scripts cannot disagree about what "crest" or "edge" means.
    """
    import numpy as np           # the ceiling is the one numpy surface here

    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import test_led_programs as tlp
    except Exception as e:                                    # noqa: BLE001
        g.check(False, "tests/test_led_programs.py did not import: %r" % e)
        return

    from show.palettes import PALETTES, PALETTE_ORDER
    n_strips = tlp.N_STRIPS
    ten = list(tlp.TEN)

    # ── 1. palette hull compliance: every pixel inside the convex hull of
    # {anchors, accent, white, black}. This is the freq_to_hue tripwire —
    # a program inventing its own colour leaves the hull immediately.
    for pal in PALETTE_ORDER:
        p = PALETTES[pal]
        facets = tlp.hull_facets(list(p.anchors)
                                 + [p.accent, (255, 255, 255), (0, 0, 0)])
        if not g.check(len(facets) >= 4,
                       "palette %s: degenerate colour hull (%d facets)"
                       % (pal, len(facets))):
            continue
        for prog in ten:
            wled, _h, _ts = tlp.run_show(
                60, 72, lambda now, _p=prog, _pal=pal: tlp.make_frame(
                    now, led_program=_p, palette=_pal,
                    build=min(1.0, (now - tlp.T0) * 72.0 / 40.0),
                    drop_t=tlp.T0 + 20.0 / 72.0))
            worst = max(tlp.hull_violation(f, facets)
                        for f in wled.frames[::12])
            g.check(worst <= 3.0,
                    "%s/%s: pixel outside the palette hull by %.1f (8-bit)"
                    % (prog, pal, worst))

    # ── 2. depth ordering: the booth crest precedes the back wall under
    # BOTH booth_at_strip0 wirings (the rig's flag is a guess until the
    # front_back cascade is run on the ceiling itself).
    saved = dict(cfg.CEILING_DEPTH)
    try:
        for booth0 in (True, False):
            cfg.CEILING_DEPTH["booth_at_strip0"] = booth0
            booth = 0 if booth0 else n_strips - 1
            back = n_strips - 1 if booth0 else 0
            wled, _h, ts = tlp.run_show(
                int(tlp.BAR_S * 72), 72,
                lambda now: tlp.make_frame(now, led_program="depth_wave"))
            tp = tlp.crest_first_peak_times(wled.frames, ts)
            g.check(tp[booth] < tp[back] - 0.2,
                    "depth_wave booth_at_strip0=%s: booth crest %.3f is not "
                    "ahead of back %.3f" % (booth0, tp[booth], tp[back]))
            wled, _h, ts = tlp.run_show(
                int(1.9 * 72), 72,
                lambda now: tlp.make_frame(now, led_program="shockwave",
                                           drop_t=tlp.T0 - 0.6))
            tw = tlp.crest_first_peak_times(wled.frames, ts)
            g.check(tw[booth] < tw[back] - 0.2,
                    "shockwave booth_at_strip0=%s: front %.3f is not ahead "
                    "of back %.3f" % (booth0, tw[booth], tw[back]))
    finally:
        cfg.CEILING_DEPTH.clear()
        cfg.CEILING_DEPTH.update(saved)

    # ── 3. fps invariance: the same wave is in the same place at the same
    # WALL time whether the host ran at 20 or 72 fps (integrated phases, not
    # per-frame increments).
    runs = {}
    for fps in (20, 72):
        wled, _h, ts = tlp.run_show(
            int(6.5 * fps), fps,
            lambda now: tlp.make_frame(now, led_program="depth_wave"))
        runs[fps] = (wled.frames, ts)
    for t_rel in (2.0, 3.0, 5.0):
        rows = {}
        for fps in (20, 72):
            frames, ts = runs[fps]
            i = int(np.argmin(np.abs(ts - (tlp.T0 + t_rel))))
            rows[fps] = int(np.argmax(frames[i].astype(np.float32)
                                      .mean(axis=(1, 2))))
        g.check(abs(rows[20] - rows[72]) <= 1,
                "depth_wave t=%.1fs: crest on strip %d at 20 fps but %d at "
                "72 fps" % (t_rel, rows[20], rows[72]))

    # ── 4. the 10 Hz house rule, measured on the wire in any 1 s window.
    for prog, prof, kw in (("shockwave", "default", dict(drop_t=tlp.T0 + 0.3)),
                           ("shockwave", "dnb", dict(drop_t=tlp.T0 + 0.3)),
                           ("strobe_wall", "edm", dict(energy=0.9)),
                           ("charge", "edm", dict(build=0.9))):
        n = int((16.0 if prog == "charge" else 3.5) * 72)
        wled, _h, ts = tlp.run_show(
            n, 72, lambda now, _p=prog, _f=prof, _k=kw: tlp.make_frame(
                now, led_program=_p, profile=_f, **_k))
        e = tlp.max_edges_per_second(wled.frames, ts, 72)
        g.check(e <= STROBE_CEILING_HZ,
                "%s/%s: %d rising edges inside a 1 s window (house cap %d)"
                % (prog, prof, e, int(STROBE_CEILING_HZ)))

    # ── 5. no black while loud — outside THE GASP, which IS black.
    for prog in ten:
        wled, _h, _ts = tlp.run_show(
            200, 72, lambda now, _p=prog: tlp.make_frame(
                now, led_program=_p, drop_t=tlp.T0 + 60.0 / 72.0))
        worst = min(int(f.max()) for f in wled.frames)
        g.check(worst >= 2,
                "%s: an all-black ceiling frame while loud=0.7 (max %d)"
                % (prog, worst))
    wled, _h, _ts = tlp.run_show(
        40, 72, lambda now: tlp.make_frame(now, led_program="breathe",
                                           ceremony_dim=0.0))
    g.check(max(int(f.max()) for f in wled.frames) == 0,
            "the gasp (published room_dim 0) did not black the ceiling")


def group_2b_real_loop(g: Group) -> None:
    """One short, bounded run of the REAL DMXShow.run() loop: proves the shipped
    frame order works end to end, not just the pieces this script calls."""
    dmx_show.ArtNetLink = FakeLink
    frame = ShowFrame(laser_armed=False, grand_master=1.0,
                      mover_program="line_wave", laser_cue="sky_fan",
                      beat_reliable=True, bpm=BPM, energy=0.5,
                      palette=palettes.DEFAULT_PALETTE)
    shared = StubShared(audio(time.perf_counter(), phase=0.25))
    show = DMXShow(shared, director=StubDirector(frame))
    show.start()
    time.sleep(0.35)
    live = len(show._link.sent)
    show.stop()
    time.sleep(0.10)
    sent = list(show._link.sent)

    g.check(live > 5, "the real DMXShow loop only sent %d packets in 0.35 s" % live)
    ylo, yhi = y_band()
    for idx, (universe, data) in enumerate(sent):
        for las in show.lasers:
            if las.universe != universe:
                continue
            raw = list(data[las.addr - 1:las.addr - 1 + 16])
            g.check(raw[SWITCH] == 0,
                    "real loop: %s CH1=%d while disarmed" % (las.name, raw[SWITCH]))
            if idx < live:          # the exit frame is an all-zero universe
                g.check(ylo <= raw[POS_Y] <= yhi,
                        "real loop: %s CH14=%d outside [%d,%d]"
                        % (las.name, raw[POS_Y], ylo, yhi))
    if sent:
        g.check(set(sent[-1][1]) == {0}, "the exit frame was not an all-zero universe")


# ══════════════════════════════════════════════════════════════════════
def group_12_faults(g: Group) -> None:
    """Fault containment, thread liveness and the flight recorder.

    Every check here is a rig symptom, not a hypothetical. The operator
    reported movers that froze mid-show, a pinned drop look that "did
    nothing", and heads that went black and pointed down. Those are three
    different bugs that all looked the same from the floor, and this group is
    the line that stops each of them coming back.
    """
    dmx_show.ArtNetLink = FakeLink
    # Watched below: this suite must not touch the rig's flight recorder.
    _rig_flight = os.path.join("logs", "dmx_flight.json")
    _rig_flight_mtime = (os.path.getmtime(_rig_flight)
                         if os.path.exists(_rig_flight) else 0.0)

    def mkshow():
        return DMXShow(StubShared(audio(time.perf_counter())), director=None)

    def a_frame(**kw):
        base = dict(mode="auto", blackout=False, grand_master=1.0,
                    laser_armed=False, mover_program="drop_slam",
                    mover_override="drop_slam", drop_phase="none")
        base.update(kw)
        return ShowFrame(**base)

    def boom(*a, **k):
        raise ValueError("injected fault")

    # ── 1. NOTHING escapes _frame ────────────────────────────────────────
    # Before the catch-all, only active.render() was guarded. Every one of
    # these sites escaped _frame, escaped run()'s while loop, and hit the
    # `finally` that blacks out the rig -- the thread was gone, the process
    # was fine, and the movers simply stopped.
    for site in ("finalize", "blit", "reset_defaults", "_update_triggers",
                 "_resolve_mover", "_select_cue"):
        show = mkshow()
        # One CLEAN frame first, so the universe buffers hold a LIT look
        # before the fault lands. This is what catches the nastier variant:
        # when the faulting site is the fixture's OWN method, the fault path
        # cannot use that method either, and skipping the fixture's blit
        # would ship its previous lit frame straight out of the buffer.
        show._frame(show.shared.snapshot(), a_frame(energy=0.5),
                    time.perf_counter())
        g.check(sum(head_bytes(show._buffers, h)[h.DIMMER]
                    for h in show.heads) > 0,
                "the pre-fault frame should be lit (harness sanity)")
        if site in ("finalize", "blit", "reset_defaults"):
            setattr(show.heads[0], site, boom)
        else:
            setattr(show, site, boom)
        raised = None
        try:
            show._frame(show.shared.snapshot(), a_frame(), time.perf_counter())
        except Exception as e:  # noqa: BLE001
            raised = e
        g.check(raised is None,
                "an exception in %s ESCAPED _frame (%r) - that kills the DMX "
                "thread and freezes the rig on its last Art-Net frame"
                % (site, raised))
        g.check(show.faults >= 1,
                "the fault in %s was not counted; /status would report a "
                "healthy show over a frozen rig" % site)
        # ...and the frame it did ship is Blackout-safe, not half-written.
        for h in show.heads:
            raw = head_bytes(show._buffers, h)
            g.check(raw[h.DIMMER] == 0,
                    "%s fault left %s at dimmer %d; a faulted frame must be "
                    "dark, not whatever the exception left behind"
                    % (site, h.name, raw[h.DIMMER]))

    # ── 2. A dead DMXShow can still be ASKED whether it is alive ─────────
    # `self._stop = Event()` used to shadow Thread._stop, and
    # _wait_for_tstate_lock calls self._stop() on a FINISHED thread -- so
    # is_alive() raised TypeError in exactly the state a watchdog exists to
    # detect. The watchdog was unbuildable until this was renamed.
    dead = mkshow()
    dead.start()
    dead.stop()
    for _ in range(50):
        if not dead.is_alive():
            break
        time.sleep(0.02)
    ok = True
    try:
        alive = dead.is_alive()
    except Exception as e:  # noqa: BLE001
        ok, alive = False, e
    g.check(ok, "is_alive() on a stopped DMXShow raised %r - a watchdog "
                "cannot detect the failure it exists for" % (alive,))
    g.check(ok and alive is False, "the stopped DMXShow never exited")

    # ── 3. run() survives a fault storm ─────────────────────────────────
    storm = mkshow()
    storm.heads[0].finalize = boom
    storm.director = StubDirector(a_frame())
    storm.start()
    time.sleep(0.35)
    still_up = storm.is_alive()
    frames, faults = storm.frames, storm.faults
    storm.stop()
    g.check(still_up, "the DMXShow thread DIED under a per-frame fault; the "
                      "movers freeze and nothing anywhere says so")
    g.check(frames > 3, "the faulting loop only advanced %d frames" % frames)
    g.check(faults > 3, "faults were not counted during the storm (%d)" % faults)

    # ── 4. NaN cannot black out or kill the rig ─────────────────────────
    # `nan < 0` and `nan > 1` are both False, so the old clamp passed NaN
    # into int() one line later. From set_dimmer that aborted the whole scene
    # render (every head left on reset_defaults = black at the centred pose,
    # the rig's "black and pointing down"); from finalize's grand-master
    # multiply -- which sits outside every try -- it killed the thread.
    from dmx.fixtures import _clip01 as fx_clip01, _clip8 as fx_clip8, _toward
    nan = float("nan")
    g.check(fx_clip01(nan) == 0.0, "_clip01(NaN) must pin to 0.0")
    g.check(fx_clip8(nan) == 0, "_clip8(NaN) must pin to 0")
    g.check(_toward(1000, nan, 50.0) == 1000,
            "_toward with a NaN target must hold position")
    g.check(fx_clip01(float("inf")) == 1.0 and fx_clip01(float("-inf")) == 0.0,
            "_clip01 must still pin the infinities")

    for field in ("grand_master", "energy", "drop_env", "build_intensity"):
        show = mkshow()
        raised = None
        try:
            for k in range(5):
                show._frame(show.shared.snapshot(),
                            a_frame(**{field: nan}),
                            time.perf_counter() + k * DT)
        except Exception as e:  # noqa: BLE001
            raised = e
        g.check(raised is None,
                "a NaN %s escaped the frame (%r)" % (field, raised))
        g.check(show.faults == 0,
                "a NaN %s still faulted the frame (%d faults) - one NaN in "
                "the signal chain must cost nothing, not a dark rig"
                % (field, show.faults))

    # ── 5. A pinned drop_slam with no drop must be ALIVE ─────────────────
    # This is the branch an operator lands on every time they select the drop
    # look by hand outside a drop. It used to hold tilt at a constant 0.60
    # (zero travel) and sway pan by 0.05 arc over 16 s, with a dimmer that was
    # a pure function of energy -- lit, motionless and deaf to the beat, which
    # is indistinguishable from a wedged program.
    show = mkshow()
    dims, pans, tilts = [], {}, {}
    t0 = time.perf_counter()
    for k in range(800):
        show._frame(show.shared.snapshot(),
                    a_frame(drop_phase="none", energy=0.4, bpm=BPM,
                            beat_reliable=True, beat_count=k // 12,
                            bar_count=k // 48),
                    t0 + k * DT)
        tot = 0
        for h in show.heads:
            raw = head_bytes(show._buffers, h)
            tot += raw[h.DIMMER]
            p, t = wire_pt(raw, h)
            pans.setdefault(h.name, []).append(p)
            tilts.setdefault(h.name, []).append(t)
        dims.append(tot)
    g.check(show.faults == 0, "pinned drop_slam faulted %d times" % show.faults)
    g.check(min(dims) > 0, "pinned drop_slam went fully black")
    g.check(max(dims) - min(dims) > 0.10 * max(dims),
            "pinned drop_slam's dimmer never moved (%d..%d) - the calm branch "
            "must still breathe on the beat, or it reads as stuck"
            % (min(dims), max(dims)))
    for h in show.heads:
        arc = pan_arc_raw(h)
        pt = max(pans[h.name]) - min(pans[h.name])
        tt = max(tilts[h.name]) - min(tilts[h.name])
        g.check(pt > 0.10 * arc,
                "%s pan travelled %.3f arc in 20 s of pinned drop_slam - the "
                "calm branch has to visibly move" % (h.name, pt / arc))
        g.check(tt > 0.0,
                "%s tilt never moved at all in pinned drop_slam" % h.name)

    # ── 6. Flight recorder: bounded, populated, dumpable ─────────────────
    g.check(len(show._flight) <= int(getattr(cfg, "DMX_FLIGHT_FRAMES", 100)),
            "the flight ring grew past its bound (%d) - it runs for the whole "
            "set and must not be a leak" % len(show._flight))
    last = show._flight[-1]
    for key in ("t", "frame", "program", "phase", "dimmer_sum", "exc"):
        g.check(key in last, "flight frames must record %r" % key)
    g.check(last["program"] == "drop_slam" and last["dimmer_sum"] > 0,
            "the flight recorder logged %r/dimmer=%s instead of the look that "
            "actually rendered" % (last["program"], last["dimmer_sum"]))

    faulty = mkshow()
    faulty.heads[0].finalize = boom
    faulty._frame(faulty.shared.snapshot(), a_frame(), time.perf_counter())
    import json as _json
    path = os.path.join(tempfile.mkdtemp(), "dmx_flight.json")
    out = faulty.dump_flight(path)
    g.check(out == path, "dump_flight did not write %s" % path)
    try:
        with open(path, encoding="utf-8") as fh:
            payload = _json.load(fh)
    except Exception as e:  # noqa: BLE001
        payload = {}
        g.check(False, "the flight dump is not readable JSON: %r" % e)
    g.check(payload.get("frames"), "the flight dump carried no frames")
    g.check(any(fr.get("exc") for fr in payload.get("frames", [])),
            "the flight dump recorded no exception for a faulted frame - the "
            "whole point is that the NEXT rig occurrence is diagnosable")
    g.check("health" in payload, "the flight dump must carry the health block")

    # ── 7. Rate-limited logging ─────────────────────────────────────────
    # A persistent fault throws 40x a second. The first traceback is the only
    # one worth reading, and the unthrottled version buried it.
    spam = mkshow()
    inst, _m = spam._mover_instance("drop_slam")
    inst.render = boom
    n0 = len(SINK.records)
    t0 = time.perf_counter()
    for k in range(200):
        spam._frame(spam.shared.snapshot(), a_frame(), t0 + k * DT)
    logged = len(SINK.records) - n0
    g.check(logged <= 3,
            "a permanently-raising program logged %d tracebacks in 200 frames "
            "- rate limiting is what keeps the first one findable" % logged)
    g.check(spam.faults == 200,
            "render faults must still all be COUNTED even when not logged "
            "(counted %d of 200)" % spam.faults)
    SINK.drain()

    # ── 8. The watchdog restarts a dead thread, at most once a minute ────
    from soundserver import DMXSupervisor

    def kill(show):
        """Make `show`'s thread exit the way a CRASH would: gone, with no stop
        request outstanding. (A deliberate stop() must NOT trigger a restart,
        which is why the supervisor checks `stopping` first — so the request
        flag is cleared once the thread is actually down.)"""
        show.stop()
        for _ in range(50):
            if not show.is_alive():
                break
            time.sleep(0.02)
        show._stopped.clear()

    # The watchdog dumps the flight recorder on every restart it decides on
    # — through cfg.DMX_FLIGHT_PATH, whose default is the RIG's
    # logs/dmx_flight.json. Left alone, running this suite OVERWRITES the
    # one artifact that exists to diagnose a real freeze on the rig, with a
    # dump of a deliberately killed test thread that is indistinguishable
    # from the real thing (alive=false, frames=2, faults=0, scene 'sweep',
    # no exception). That cost a v4.3 investigation a day of chasing a
    # watchdog restart that had never happened. The recorder is production
    # evidence: the tests get their own file.
    _flight_saved = getattr(cfg, "DMX_FLIGHT_PATH", None)
    _flight_dir = tempfile.mkdtemp()
    cfg.DMX_FLIGHT_PATH = os.path.join(_flight_dir, "dmx_flight.json")
    sup = DMXSupervisor(StubShared(audio(time.perf_counter())), director=None)
    try:
        first = sup._show
        g.check(sup.status()["ok"], "a fresh supervisor reports unhealthy")
        sup.set_scene("sweep")

        # A deliberate shutdown is not a fault: no restart, no alarm.
        first.stop()
        for _ in range(50):
            if not first.is_alive():
                break
            time.sleep(0.02)
        sup._check()
        g.check(sup.restarts == 0 and sup._show is first,
                "the watchdog restarted a DELIBERATELY stopped thread - it "
                "would fight every shutdown")

        first._stopped.clear()          # ...now it looks like a crash
        sup._check()
        g.check(sup._show is not first,
                "the watchdog did not replace the dead DMXShow - the rig "
                "stays frozen and the dashboard keeps saying it is fine")
        g.check(sup.restarts == 1, "restart was not counted (%d)" % sup.restarts)
        g.check(sup._show.current_scene() == "sweep",
                "the restart lost the operator's scene (%r) - coming back on "
                "the startup default silently undoes their last choice"
                % sup._show.current_scene())
        # Rate limit: a fault that reproduces instantly must not become a
        # restart loop that strobes the rig.
        second = sup._show
        kill(second)
        sup._check()
        g.check(sup.restarts == 1,
                "the watchdog restarted twice inside "
                "DMX_RESTART_MIN_INTERVAL_S (%d restarts)" % sup.restarts)
        st = sup.status()
        g.check(st["ok"] is False and st["alive"] is False,
                "a dead DMX thread must surface as not-ok in /status: %r" % st)
        g.check(st["restarts"] == 1 and st["last_reason"],
                "the status block must carry the restart count and reason")
        g.check(os.path.exists(cfg.DMX_FLIGHT_PATH),
                "the watchdog restart wrote no flight dump")
    finally:
        sup.stop()
        if _flight_saved is None:
            delattr(cfg, "DMX_FLIGHT_PATH")
        else:
            cfg.DMX_FLIGHT_PATH = _flight_saved
    g.check(not os.path.exists(os.path.join("logs", "dmx_flight.json"))
            or os.path.getmtime(os.path.join("logs", "dmx_flight.json"))
            < _rig_flight_mtime + 0.5,
            "the suite overwrote the RIG's logs/dmx_flight.json - that file "
            "is evidence, not scratch space")
    SINK.drain()


# ══════════════════════════════════════════════════════════════════════
# v4 harness — CHOREOGRAPHY.md section 8 (drop arcs, one fast voice,
# extent rule). Written against CONTRACT names; where section 8 leaves a
# name open, the choice is recorded here (TEAM E charter):
#   * showplan drops[] carry per-drop "arc" and "escalation" keys (RC rec 3
#     compiles "(arc_k, escalation_k)" into showplan.json — key names are
#     this suite's choice).
#   * arc ids accept the letters A-E or the words chase/strobe/canopy/wub/
#     soft (8.3 names both forms).
#   * the manual BIG DROP's Director entry point is probed as big_drop /
#     bigdrop / trigger_big_drop / manual_big_drop — the contract names only
#     the POST /show/bigdrop route.
# ══════════════════════════════════════════════════════════════════════
_SF_FIELDS = frozenset(f.name for f in dataclasses.fields(ShowFrame))

V4_FIELD_DEFAULTS = {"drop_bar": -1.0, "drop_section_bars": -1.0,
                     "drop_block": -1, "drop_fill": 0.0, "drop_arc": "",
                     "drop_escalation": 0,
                     # v4.2 (CHOREOGRAPHY 9.5/9.6): the variant plumbing
                     # joins the frozen-default contract — '' / 0 render
                     # the pre-9.5 hit/tail/deck byte for byte.
                     "drop_hit": "", "drop_block_off": 0}
HALF_FRAME_S = 0.5 / 40.0          # the 8.7 boundary tolerance at DMX_FPS 40
_ARC_WORDS = {"a": "a", "chase": "a", "b": "b", "strobe": "b",
              "c": "c", "canopy": "c", "depth": "c",
              "d": "d", "wub": "d", "e": "e", "soft": "e"}


def arc_norm(v) -> str:
    s = str(v if v is not None else "").strip().lower()
    return _ARC_WORDS.get(s, _ARC_WORDS.get(s.split("_", 1)[0], s))


def mk_frame(**kw) -> ShowFrame:
    """ShowFrame from kwargs, silently dropping fields this build does not
    have — so every v4 sweep still RUNS against a pre-v4 tree and fails on
    its own missing-feature checks instead of on TypeError."""
    return ShowFrame(**{k: v for k, v in kw.items() if k in _SF_FIELDS})


def v4_of(f) -> dict:
    return {k: getattr(f, k, d) for k, d in V4_FIELD_DEFAULTS.items()}


def v4_at_defaults(f) -> bool:
    return all(getattr(f, k, d) == d for k, d in V4_FIELD_DEFAULTS.items())


def v4_fields_gate(g: Group) -> bool:
    """The 8.3 ShowFrame contract: the six fields exist and their dataclass
    DEFAULTS are the frozen ones (a changed default silently breaks every
    v2/v3 consumer constructing frames by hand)."""
    missing = [k for k in V4_FIELD_DEFAULTS if k not in _SF_FIELDS]
    if not g.check(not missing,
                   "ShowFrame is missing the v4 drop-arc fields %r "
                   "(CHOREOGRAPHY 8.3) - the drop-arc layer is not built"
                   % missing):
        return False
    ok = True
    for f in dataclasses.fields(ShowFrame):
        if f.name in V4_FIELD_DEFAULTS:
            want = V4_FIELD_DEFAULTS[f.name]
            ok = g.check(f.default == want,
                         "ShowFrame.%s default is %r, the frozen default is "
                         "%r" % (f.name, f.default, want)) and ok
    return ok


def v4_artifacts(bpm: float, drop_beats, *, profile: str,
                 section_after: int = 128, ceremony: int = 1,
                 arcs=None, escalations=None, strobe_budget: float = 10.0,
                 n_beats: int = 8000, song: str = "v4-song",
                 title: str = "V4 Song") -> tuple:
    """songbrain.json + showplan.json shaped like the real artifacts (and
    like tests/test_timeline.py's fake pair), on a linear grid at `bpm`.
    Every drop carries the v4 per-drop plan keys 8.3 compiles: arc +
    escalation."""
    beat_s = 60.0 / bpm
    dur = n_beats * beat_s
    songbrain = {
        "schema_version": 1, "name": title, "song_key": song,
        "duration_s": dur,
        "grid": {"source": "madmom_dbn", "n_beats": n_beats,
                 "n_downbeats": n_beats // 4, "beats_per_bar": 4,
                 "fault_rate": 0.0, "gap_rate": 0.0,
                 "grid_confidence": 1.0, "bpm_octave_confidence": 0.95,
                 "octave_ratio": 1.0, "disputed": False,
                 "beat_reliable": True},
        "bpm": {"global": bpm, "variable": False},
        "segments": [{"start": 0.0, "end": dur, "start_beat": 0,
                      "end_beat": n_beats, "label": "verse",
                      "section": "steady", "look": "groove",
                      "palette": "ultra"}],
        "drops": [{"t": b * beat_s, "beat": b, "confidence": "high"}
                  for b in drop_beats],
        "vibe": {"profile": profile},
        "palette": {"primary": "ultra", "secondary": "ocean",
                    "family": ["ultra", "ocean", "bloodmoon"]},
    }
    sections = [{"start_beat": 0, "section": "steady", "label": "intro",
                 "palette": "ultra"}]
    for b in drop_beats:
        sections.append({"start_beat": b + section_after,
                         "section": "steady", "label": "verse",
                         "palette": ""})
    drops = []
    for i, b in enumerate(drop_beats):
        d = {"beat": b, "ceremony": ceremony, "reveal": "unison_pop",
             "gasp_planned": False}
        if arcs is not None:
            d["arc"] = arcs[i % len(arcs)]
        if escalations is not None:
            d["escalation"] = escalations[i % len(escalations)]
        drops.append(d)
    showplan = {
        "schema_version": 1, "profile": profile, "beats_per_bar": 4,
        "palette": dict(songbrain["palette"]), "opening_look": "groove",
        "cast": {"mover_programs": [], "laser_cues": [], "led_programs": []},
        "sections": sections, "drops": drops, "moments": [],
        "budgets": {"strobe_budget_s": strobe_budget,
                    "gasp_max_per_song": 1, "moment_min_beats": 32},
    }
    return songbrain, showplan


class V4Lock:
    """Minimal SongLock protocol (mirrors tests/test_timeline.py FakeLock)."""

    def __init__(self, sb, sp, t0_wall: float, pos0_s: float,
                 song: str = "v4-song", title: str = "V4 Song") -> None:
        self.sb, self.sp = sb, sp
        self.t0, self.pos0 = t0_wall, pos0_s
        self.song, self.title = song, title
        self.state, self.conf, self.confirm_age = "LOCKED", 0.95, 0.5

    def view(self, now: float):
        if self.state in ("SEARCHING", "LOST"):
            return SongLockView(state=self.state)
        return SongLockView(
            state=self.state, song_id=self.song, title=self.title,
            conf=self.conf, pos_s=self.pos0 + (now - self.t0), scale=1.0,
            confirm_age_s=self.confirm_age, songbrain=self.sb,
            showplan=self.sp)


def v4_audio(now: float, t0: float, bpm: float, *, level: float = 130.0,
             mag: float = 700.0, grid: float = 0.9, section: str = "steady",
             drop_t: float = 0.0) -> AudioState:
    t = max(0.0, now - t0)
    beats = t * bpm / 60.0
    phase = beats % 1.0
    return AudioState(
        sample_raw=level, sample_smth=level, fft_magnitude=mag,
        beat_phase=phase, bpm=bpm, grid_confidence=grid,
        next_beat_eta_s=(1.0 - phase) * 60.0 / bpm,
        beat_in_bar=int(beats) % 4, section=section, last_drop_t=drop_t,
        energy_low=0.6 * level, energy_mid=0.5 * level,
        energy_high=0.4 * level)


def v4_drive(director: Director, shared: StubShared, t0: float,
             seconds: float, bpm: float, *, show=None, state_fn=None,
             on_tick=None, rows=None, g=None, audit=None) -> list:
    """Step the real _tick (and, when `show` is given, the real DMXShow
    frame) over an injected clock; collect one record per tick."""
    dt = (60.0 / bpm) / SUBSTEPS
    rows = rows if rows is not None else []
    start = rows[-1]["now"] + dt if rows else t0
    n = int(seconds / dt)
    for i in range(n):
        now = start + i * dt
        st = state_fn(now) if state_fn else v4_audio(now, t0, bpm)
        shared.state = st
        director._tick(st, now, dt)
        f = director.snapshot()
        rec = {"now": now, "f": f, "stage": director._cer_stage}
        if show is not None:
            info = show_step(show, st, f, now)
            if g is not None:
                g.check(info["err"] is None, str(info["err"]))
            rec["info"] = info
            rec["heads"] = [
                (head_bytes(show._buffers, h)[h.DIMMER],
                 head_bytes(show._buffers, h)[h.STROBE])
                + wire_pt(head_bytes(show._buffers, h), h)
                for h in show.heads]
            rec["lasers"] = [las_bytes(show._buffers, las)
                             for las in show.lasers]
            if audit is not None:
                audit.lasers(show._buffers, show.lasers, armed=info["armed"],
                             blackout=info["blackout"],
                             master=info["master"], where="v4")
                audit.movers(show._buffers, show.heads, snaps=info["snaps"],
                             dt=info["dt"], blackout=info["blackout"],
                             where="v4")
        rows.append(rec)
        if on_tick is not None:
            on_tick(now, rec)
    return rows


def v4_arc_run(g: Group, *, bpm: float, profile: str, arc: str, esc: int,
               section_bars: int, budget: float = 10.0, drop_beat: int = 256,
               preroll_bars: float = 6.0, post_s: float = 14.0,
               render: bool = False, ceremony: int = 1, base: float = None,
               state_fn=None, on_tick=None) -> dict:
    beat_s = 60.0 / bpm
    bar_s = 4.0 * beat_s
    sb, sp = v4_artifacts(bpm, [drop_beat], profile=profile,
                          section_after=section_bars * 4, ceremony=ceremony,
                          arcs=[arc], escalations=[esc],
                          strobe_budget=budget)
    shared = StubShared()
    director = Director(shared)
    director.set_night_arc(0.5)
    t0 = base if base is not None else (time.perf_counter() + 50000.0)
    pos0 = drop_beat * beat_s - preroll_bars * bar_s
    lock = V4Lock(sb, sp, t0, pos0)
    director.attach_songlock(lock)
    show = audit = None
    if render:
        director.arm_lasers(True)
        director.set_master(1.0)
        dmx_show.ArtNetLink = FakeLink
        show = DMXShow(shared, director=director)
        audit = Audit(g, g)
    seconds = preroll_bars * bar_s + section_bars * bar_s + post_s
    rows = v4_drive(director, shared, t0, seconds, bpm, show=show,
                    state_fn=state_fn, on_tick=on_tick, g=g, audit=audit)
    return {"rows": rows, "bpm": bpm, "beat_s": beat_s, "bar_s": bar_s,
            "dt": beat_s / SUBSTEPS, "arc": arc, "esc": esc,
            "section_bars": section_bars, "budget": budget,
            "director": director, "lock": lock, "show": show,
            "profile": profile, "t0": t0}


def _first_hit(rows) -> int:
    return next((i for i, r in enumerate(rows)
                 if r["f"].drop_phase == "hit"), None)


def _audit_block_clock(g: Group, res: dict, tag: str) -> None:
    """8.7: switch-ups on 8-bar boundaries (+-half a frame beyond one tick of
    publication latency), fills exactly the last bar of each block, the
    published clock fields tracking real bars, and RESOLVE at section end."""
    rows, bar_s, dt = res["rows"], res["bar_s"], res["dt"]
    sec_bars = res["section_bars"]
    hit_i = _first_hit(rows)
    if not g.check(hit_i is not None,
                   "%s: the locked slam never fired" % tag):
        return
    slam_t = rows[hit_i]["f"].last_drop_t
    g.check(slam_t > 0.0, "%s: hit frame published last_drop_t=0" % tag)

    bad = next((r for r in rows[:hit_i] if not v4_at_defaults(r["f"])), None)
    g.check(bad is None,
            "%s: v4 fields left their frozen defaults BEFORE the slam (%r)"
            % (tag, v4_of(bad["f"]) if bad is not None else None))

    # ── the block clock, inside burst+sustain ─────────────────────────
    incs, prev_b = [], None
    for r in rows[hit_i:]:
        f = r["f"]
        if f.drop_phase not in ("hit", "burst", "sustain"):
            continue
        b = getattr(f, "drop_block", -1)
        if not g.check(b >= 0 or f.drop_phase == "hit",
                       "%s: drop_block=%d during %s - the clock is dark "
                       "inside its own drop" % (tag, b, f.drop_phase)):
            break
        if prev_b is not None and b > prev_b >= 0:
            g.check(b == prev_b + 1,
                    "%s: drop_block jumped %d -> %d" % (tag, prev_b, b))
            incs.append((r["now"], b))
        if b >= 0:
            prev_b = b
    # A block that never got to LIVE is not a switch-up: the clock rolling
    # over exactly as RESOLVE takes the room (an increment landing ON the
    # section end) is bookkeeping, not a gesture — the eval's count is
    # floor(bars/8)-1 switch-ups the CROWD saw. Anything else spurious will
    # still fail the boundary-precision check below.
    drop_end_t = next((r["now"] for r in rows[hit_i:]
                       if r["f"].drop_phase not in ("hit", "burst",
                                                    "sustain")),
                      rows[-1]["now"])
    incs = [(t_inc, b) for t_inc, b in incs
            if drop_end_t - t_inc >= 0.5 * bar_s]
    want = sec_bars // 8 - 1
    g.check(len(incs) == want,
            "%s: %d switch-up(s) across a %d-bar section, expected "
            "floor(bars/8)-1 = %d" % (tag, len(incs), sec_bars, want))
    for t_inc, b in incs:
        exp = slam_t + b * 8.0 * bar_s
        err = t_inc - exp
        g.check(-(HALF_FRAME_S + 0.002) <= err <= dt + HALF_FRAME_S + 0.002,
                "%s: SWITCH into block %d landed %+.1f ms off its 8-bar "
                "boundary (allowed -%.1f..+%.1f ms)"
                % (tag, b, err * 1000.0, (HALF_FRAME_S + 0.002) * 1000.0,
                   (dt + HALF_FRAME_S + 0.002) * 1000.0))

    # ── fills: exactly the last bar of each block, ramping up ─────────
    fill_peak: dict = {}
    prev_fill, prev_key = 0.0, None
    for r in rows[hit_i:]:
        f = r["f"]
        if f.drop_phase not in ("burst", "sustain"):
            if f.drop_phase == "tail":
                g.check(getattr(f, "drop_fill", 0.0) <= 1e-6,
                        "%s: drop_fill=%.2f during RESOLVE"
                        % (tag, getattr(f, "drop_fill", 0.0)))
            continue
        bars = (r["now"] - slam_t) / bar_s
        fill = float(getattr(f, "drop_fill", 0.0))
        bib = bars % 8.0
        near_edge = min(bib % 1.0, 1.0 - (bib % 1.0)) < 0.10
        if fill > 1e-6 and not near_edge:
            g.check(bib >= 7.0,
                    "%s: drop_fill=%.2f at bar-in-block %.2f - fills are "
                    "the LAST bar only" % (tag, fill, bib))
        if 7.10 <= bib <= 7.90:
            blk = int(bars // 8.0)
            fill_peak[blk] = max(fill_peak.get(blk, 0.0), fill)
            key = blk
            if prev_key == key:
                g.check(fill >= prev_fill - 0.05,
                        "%s: drop_fill fell %.2f -> %.2f inside block %d's "
                        "fill bar - the ramp must rise 0 -> 1"
                        % (tag, prev_fill, fill, blk))
            prev_fill, prev_key = fill, key
    for blk in range(max(0, want)):          # every block that has a SWITCH
        g.check(fill_peak.get(blk, 0.0) >= 0.5,
                "%s: block %d's last bar never filled (peak %.2f)"
                % (tag, blk, fill_peak.get(blk, 0.0)))

    # ── the published clock tracks real bars; arc + escalation ────────
    sus = [r for r in rows[hit_i:] if r["f"].drop_phase == "sustain"]
    g.check(len(sus) > 50, "%s: no sustain to audit (%d rows)"
            % (tag, len(sus)))
    for r in sus[::9]:
        f = r["f"]
        bars = (r["now"] - slam_t) / bar_s
        g.check(abs(getattr(f, "drop_bar", -1.0) - bars) <= 0.35,
                "%s: drop_bar %.2f vs real %.2f bars since the slam"
                % (tag, getattr(f, "drop_bar", -1.0), bars))
        g.check(abs(getattr(f, "drop_section_bars", -1.0) - sec_bars) <= 0.51,
                "%s: drop_section_bars %.1f, artifact says %d"
                % (tag, getattr(f, "drop_section_bars", -1.0), sec_bars))
        g.check(arc_norm(getattr(f, "drop_arc", "")) == arc_norm(res["arc"]),
                "%s: drop_arc %r, the plan asked for %r"
                % (tag, getattr(f, "drop_arc", ""), res["arc"]))
        e = int(getattr(f, "drop_escalation", 0))
        g.check(0 <= e <= res["esc"],
                "%s: drop_escalation %d outside 0..%d (plan value; degrade "
                "only)" % (tag, e, res["esc"]))

    # ── RESOLVE at the artifact section end; defaults after `none` ────
    tail_i = next((i for i, r in enumerate(rows[hit_i:], hit_i)
                   if r["f"].drop_phase == "tail"), None)
    if g.check(tail_i is not None,
               "%s: the sustain never resolved into a tail" % tag):
        got = (rows[tail_i]["now"] - slam_t) / bar_s
        g.check(abs(got - sec_bars) <= 1.5,
                "%s: RESOLVE fired at %.1f bars, the section ends at %d"
                % (tag, got, sec_bars))
        none_i = next((i for i, r in enumerate(rows[tail_i:], tail_i)
                       if r["f"].drop_phase == "none"), None)
        if g.check(none_i is not None,
                   "%s: the tail never ended (immortal drop)" % tag):
            bad = next((r for r in rows[none_i:]
                        if not v4_at_defaults(r["f"])), None)
            g.check(bad is None,
                    "%s: v4 fields did not return to their defaults after "
                    "the drop (%r)"
                    % (tag, v4_of(bad["f"]) if bad is not None else None))


def _audit_chase_noclip(g: Group, res: dict, tag: str) -> None:
    """8.7: CHASE-arc lit frames are never slew-clipped — commanded deltas
    (pre-finalize) of every lit, non-snapping frame fit the slew budget."""
    rows = [r for r in res["rows"] if "info" in r]
    if not g.check(bool(rows), "%s: no rendered frames" % tag):
        return
    heads = res["show"].heads
    dim_dark = int(0.05 * 255)
    prev = None
    over = 0
    first = ""
    for r in rows:
        info = r["info"]
        dt = max(1e-3, info["dt"])
        if prev is not None:
            for hi, h in enumerate(heads):
                lit = info["cdims"][hi] > dim_dark and not info["snaps"][hi]
                if not lit:
                    continue
                bp, bt = head_budgets(h, dt)
                dp = abs(info["cmds"][hi][0] - prev["cmds"][hi][0])
                dtl = abs(info["cmds"][hi][1] - prev["cmds"][hi][1])
                if dp > bp or dtl > bt:
                    over += 1
                    if not first:
                        first = ("%s dpan=%d dtilt=%d (budget %.0f/%.0f) "
                                 "phase %s" % (h.name, dp, dtl, bp, bt,
                                               r["f"].drop_phase))
        prev = info
    g.check(over == 0,
            "%s: %d lit frame(s) commanded over the slew budget - the CHASE "
            "arc is being clipped into smear (first: %s)" % (tag, over, first))


def _laser_chop_flags(rows, dt: float) -> list:
    """Per-row bool: the CH1 gate is CHOPPING (>= 5 rising edges within the
    surrounding second) — eval_show's own strobe definition."""
    rises = []
    prev = None
    for i, r in enumerate(rows):
        ch1 = max(raw[0] for raw in r["lasers"]) if r.get("lasers") else 0
        if prev is not None and prev == 0 and ch1 > 0:
            rises.append(i)
        prev = ch1
    w = max(1, int(round(0.5 / dt)))
    flags = [False] * len(rows)
    for i in range(len(rows)):
        lo, hi = i - w, i + w
        if sum(1 for j in rises if lo <= j < hi) >= 5:
            flags[i] = True
    return flags


def _audit_strobe_budget(g: Group, res: dict, tag: str) -> None:
    """8.7: total strobe-on seconds across the WHOLE arc (hit through tail,
    movers + laser gate chop) stay inside the song's strobe budget."""
    rows = [r for r in res["rows"] if "info" in r]
    if not g.check(bool(rows), "%s: no rendered frames" % tag):
        return
    dt = res["dt"]
    chop = _laser_chop_flags(rows, dt)
    hit_i = _first_hit(rows)
    if hit_i is None:
        g.check(False, "%s: no slam rendered" % tag)
        return
    sec = 0.0
    spent_any = False
    for i, r in enumerate(rows[hit_i:], hit_i):
        if r["f"].drop_phase == "none":
            break
        mover = any(hd[1] > 0 for hd in r["heads"])
        if mover or chop[i]:
            sec += dt
            spent_any = True
    g.check(sec <= res["budget"] + 0.6,
            "%s: %.1f s of strobe across the arc vs a %.1f s budget - the "
            "arc tables must be authored against the budget (RC risk 1)"
            % (tag, sec, res["budget"]))
    g.check(spent_any,
            "%s: a STROBE arc that never strobed at all" % tag)
    floor_left = min((getattr(r["f"], "strobe_budget_left", -1.0)
                      for r in rows), default=-1.0)
    g.check(floor_left >= -0.5,
            "%s: strobe_budget_left went to %.2f - the shared meter ran "
            "past its reserve" % (tag, floor_left))


def _audit_arc_renders(g: Group, res: dict, tag: str, *,
                       require_motion: bool, require_strobe: bool) -> None:
    """The arc must actually REACH the wire — the block clock publishing
    while the sustain renders the ordinary peak ring is the 'drop dies'
    verdict wearing a v4 badge. Two contract-anchored render checks:

      * CHASE (arc A): 'fast sweeping beams' — a sustain whose booth line
        moves on fewer than half its frames is not a chase arc (RD measured
        the v3 plateau at 8.6% any-head-moving; the RD gate is >= 90% and
        lives in eval_show — this is the sim's coarse floor);
      * STROBE (arc B, escalation 2): the chase deck / fills must spend —
        a STROBE arc whose SUSTAIN never strobes at all means the Drop Kit
        never rendered (fills are its licensed strobe window, 8.3)."""
    rows = [r for r in res["rows"] if "info" in r
            and r["f"].drop_phase == "sustain"]
    if not g.check(len(rows) > 100, "%s: no rendered sustain" % tag):
        return
    heads = res["show"].heads
    booth = [hi for hi, h in enumerate(heads) if not is_mid(h)]
    arcs_p = [pan_arc_raw(h) for h in heads]
    arcs_t = [tilt_arc_raw(h) for h in heads]
    dt = res["dt"]
    if require_motion:
        moving = 0
        prev = None
        for r in rows:
            if prev is not None:
                any_mv = False
                for hi in booth:
                    dp = abs(r["heads"][hi][2] - prev["heads"][hi][2])
                    dtl = abs(r["heads"][hi][3] - prev["heads"][hi][3])
                    if max(dp / arcs_p[hi], dtl / arcs_t[hi]) / dt >= 0.01:
                        any_mv = True
                        break
                if any_mv:
                    moving += 1
            prev = r
        frac = moving / max(1, len(rows) - 1)
        g.check(frac >= 0.5,
                "%s: only %.0f%% of sustain frames have ANY booth head "
                "moving - the CHASE arc's ride is not rendering (the v3 "
                "plateau measured 8.6%%; eval gates >= 90%%)"
                % (tag, 100.0 * frac))
    if require_strobe:
        strobed = sum(1 for r in rows if any(hd[1] > 0 for hd in r["heads"]))
        g.check(strobed > 0,
                "%s: a STROBE arc whose sustain never strobed - the Drop "
                "Kit's chase deck / fill windows are not rendering (8.3)"
                % tag)


def _audit_arc_identity(g: Group) -> None:
    """The v4 identity hook: with drop_arc == '' every OTHER v4 field must be
    inert — same frames, arc fields active vs at defaults, byte-identical on
    every mover program and laser cue. This is what makes drop_arc the single
    key the whole layer hangs off (8.3: 'drop_arc==\\'\\' byte-identical')."""
    def frames(active: bool) -> list:
        out = []
        for i in range(240):
            t = i * 0.025
            beats = int(t / BEAT_S)
            if i < 40:
                phase, env = "burst", 0.9
            elif i < 180:
                phase, env = "sustain", 0.7
            else:
                phase, env = "tail", max(0.0, 0.7 * (1.0 - (i - 180) / 60.0))
            kw = dict(
                t=70000.0 + t, beat_count=beats, pulse_count=beats,
                beat_phase=(t / BEAT_S) % 1.0, bpm=BPM, beat_reliable=True,
                bar_count=beats // 4, beat_in_bar=beats % 4,
                phrase_count=beats // 32, phrase_pos=(t % 15.5) / 15.5,
                section="steady", build_intensity=0.0, energy=0.8,
                loud=0.7, wub=0.5 + 0.5 * math.sin(t * 6.0),
                drop_count=1, last_drop_t=70000.0 - 12.0,
                drop_phase=phase, drop_env=env, look="impact",
                palette=palettes.DEFAULT_PALETTE, laser_armed=True,
                grand_master=1.0)
            if active:
                kw.update(drop_bar=6.0 + t / 1.9355, drop_section_bars=32.0,
                          drop_block=1 + (i // 120),
                          drop_fill=(0.6 if (i // 30) % 2 else 0.0),
                          drop_arc="", drop_escalation=2)
            out.append(mk_frame(**kw))
        return out

    fa, fb = frames(False), frames(True)
    dt = 0.025

    for pname in PROGRAM_ORDER:
        outs = []
        for stream in (fa, fb):
            heads = load_moving_heads()
            zones = zones_of(heads)
            buffers = {h.universe: bytearray(512) for h in heads}
            prog = MOVER_PROGRAMS[pname]()
            ctx = ShowContext(heads, zones, [])
            ctx.state = audio(70000.0)
            ctx.now, ctx.dt = 70000.0, dt
            try:
                prog.enter(ctx)
            except Exception as e:                    # noqa: BLE001
                g.check(False, "identity: %s enter raised %r" % (pname, e))
                outs = None
                break
            caps = []
            for i, fr in enumerate(stream):
                now = 70000.0 + i * dt
                ctx.state = audio(now, phase=fr.beat_phase,
                                  beat_in_bar=fr.beat_in_bar)
                ctx.now, ctx.dt, ctx.show = now, dt, fr
                ctx.beat, ctx.pulse, ctx.drop_age = False, False, 12.0
                for h in heads:
                    h.reset_defaults()
                try:
                    prog.render(ctx)
                except Exception as e:                # noqa: BLE001
                    g.check(False, "identity: %s frame %d raised %r"
                            % (pname, i, e))
                    break
                for h in heads:
                    h.finalize(dt, master=1.0, blackout=False)
                    h.blit(buffers)
                caps.append(b"".join(bytes(head_bytes(buffers, h))
                                     for h in heads))
            if outs is not None:
                outs.append(caps)
        if outs and len(outs) == 2:
            diff = next((i for i, (a, b) in enumerate(zip(*outs))
                         if a != b), None)
            g.check(diff is None,
                    "identity: %s renders DIFFERENT bytes at frame %r when "
                    "the other v4 fields go live under drop_arc=='' - the "
                    "fallback identity is broken" % (pname, diff))

    for cname in CUE_ORDER:
        outs = []
        for stream in (fa, fb):
            lasers = load_lasers()
            buffers = {las.universe: bytearray(512) for las in lasers}
            cue = LASER_CUES[cname]()
            ctx = ShowContext([], {}, lasers)
            ctx.state = audio(70000.0)
            ctx.now, ctx.dt = 70000.0, dt
            ctx.show = stream[0]
            try:
                cue.enter(ctx)
            except Exception as e:                    # noqa: BLE001
                g.check(False, "identity: cue %s enter raised %r"
                        % (cname, e))
                outs = None
                break
            caps = []
            for i, fr in enumerate(stream):
                now = 70000.0 + i * dt
                ctx.state = audio(now, phase=fr.beat_phase,
                                  beat_in_bar=fr.beat_in_bar)
                ctx.now, ctx.dt, ctx.show = now, dt, fr
                for las in lasers:
                    las.reset_defaults()
                    las.set_gate(True, False, 1.0)
                try:
                    cue.render(ctx)
                except Exception as e:                # noqa: BLE001
                    g.check(False, "identity: cue %s frame %d raised %r"
                            % (cname, i, e))
                    break
                for las in lasers:
                    las.blit(buffers)
                caps.append(b"".join(bytes(las_bytes(buffers, las))
                                     for las in lasers))
            if outs is not None:
                outs.append(caps)
        if outs and len(outs) == 2:
            diff = next((i for i, (a, b) in enumerate(zip(*outs))
                         if a != b), None)
            g.check(diff is None,
                    "identity: cue %s renders DIFFERENT bytes at frame %r "
                    "under drop_arc=='' with the other v4 fields live"
                    % (cname, diff))


def _audit_unlocked(g: Group) -> None:
    """8.3 AUTO-EXTEND. (a) the kill switch IS the identity gate: with
    DROP_ARCS_ENABLED=False a reactive drop leaves every v4 field at its
    frozen default on every frame and still ends gracefully (the config
    block's own promise). (b) heuristic promotion on a NON-SUSTAIN profile
    (locked party_pop so the unlocked-vibe guesser cannot wander onto
    big_room, which legitimately sustains in v4): still loud as the tail
    ends => sustain re-entered at 0.6 with an arc running, held open-ended
    under the loudness-hold, capped at 48 bars, resolved through a tail
    (never a snap to none)."""
    bpm = BPM
    bar_s = 4.0 * 60.0 / bpm

    # (a) DROP_ARCS_ENABLED = False — the arc layer never wakes up
    had = hasattr(cfg, "DROP_ARCS_ENABLED")
    saved = getattr(cfg, "DROP_ARCS_ENABLED", None)
    try:
        cfg.DROP_ARCS_ENABLED = False
        shared = StubShared()
        d = Director(shared)                 # reads the flag at construction
        d.set_night_arc(0.5)
        t0 = time.perf_counter() + 90000.0
        state = {"drop_t": 0.0}

        def fn(now):
            t = now - t0
            mag = 1200.0 if t < 0.1 else 700.0
            if t >= 4.0:
                if state["drop_t"] == 0.0:
                    state["drop_t"] = now    # the reactive drop fires
                mag = 250.0
            return v4_audio(now, t0, bpm, mag=mag, drop_t=state["drop_t"])

        rows = v4_drive(d, shared, t0, 30.0, bpm, state_fn=fn)
        g.check(any(r["f"].drop_phase == "hit" for r in rows),
                "arcs-off: the reactive drop never fired (harness)")
        bad = next((r for r in rows if not v4_at_defaults(r["f"])), None)
        g.check(bad is None,
                "DROP_ARCS_ENABLED=False: a v4 field left its frozen "
                "default (%r) - the kill switch is the drop_arc=='' "
                "identity gate" % (v4_of(bad["f"]) if bad is not None
                                   else None))
        seq = []
        for r in rows:
            if not seq or seq[-1] != r["f"].drop_phase:
                seq.append(r["f"].drop_phase)
        g.check(seq[-1] == "none" and "tail" in seq,
                "arcs-off drop did not end through a graceful tail (%r)"
                % (seq,))
    finally:
        if had:
            cfg.DROP_ARCS_ENABLED = saved
        else:
            try:
                delattr(cfg, "DROP_ARCS_ENABLED")
            except AttributeError:
                pass

    # (b) heuristic promotion, non-sustain profile, loud aftermath
    sb, sp = v4_artifacts(bpm, [], profile="party_pop", section_after=64,
                          ceremony=0, strobe_budget=3.0)
    shared = StubShared()
    d = Director(shared)
    d.set_night_arc(0.5)
    t0 = time.perf_counter() + 95000.0
    d.attach_songlock(V4Lock(sb, sp, t0, 100.0))
    state = {"drop_t": 0.0}
    cap_bars = 52.0

    def fn2(now):
        t = now - t0
        mag = 1200.0 if t < 0.1 else 850.0
        if t >= 4.0 and state["drop_t"] == 0.0:
            state["drop_t"] = now
        return v4_audio(now, t0, bpm, mag=mag, drop_t=state["drop_t"])

    rows = v4_drive(d, shared, t0, 6.0 + cap_bars * bar_s + 14.0, bpm,
                    state_fn=fn2)
    seq = []
    for r in rows:
        if not seq or seq[-1] != r["f"].drop_phase:
            seq.append(r["f"].drop_phase)
    g.check("sustain" in seq,
            "loud non-sustain drop never promoted into a sustain (phases "
            "%r) - this is THE 'drop dies at 11 s' fix (8.3)" % (seq[:8],))
    if "sustain" in seq:
        g.check("tail" in seq[:seq.index("sustain")],
                "promotion should re-enter FROM the dying tail (phases %r)"
                % (seq[:8],))
        sus = [r for r in rows if r["f"].drop_phase == "sustain"]
        envs = sorted(r["f"].drop_env for r in sus[: max(1, len(sus) // 3)])
        mid = envs[len(envs) // 2]
        g.check(0.45 <= mid <= 0.75,
                "promoted sustain runs drop_env %.2f, the contract says 0.6"
                % mid)
        g.check(any(arc_norm(getattr(r["f"], "drop_arc", "")) != ""
                    for r in sus),
                "promoted sustain never published an arc - 're-enter "
                "sustain at 0.6 with the arc running' (8.3)")
        slam_t = next(r["f"].last_drop_t for r in rows
                      if r["f"].drop_phase == "hit")
        end = next((r["now"] for r in rows
                    if r["f"].drop_phase == "tail"
                    and (r["now"] - slam_t) / bar_s > 6.0), None)
        if g.check(end is not None, "promoted sustain never resolved"):
            g.check((end - slam_t) / bar_s <= 48.0 + 2.0,
                    "open-ended sustain ran %.1f bars - the 48-bar cap is "
                    "the immortal-drop guard" % ((end - slam_t) / bar_s))
        i_t = seq.index("sustain")
        g.check("tail" in seq[i_t:] and seq[-1] == "none",
                "the promoted sustain did not end through RESOLVE to none "
                "(%r)" % (seq,))


def _audit_resolve_lockloss(g: Group) -> None:
    """8.7: RESOLVE always fires under lock-loss at EVERY block boundary —
    the lock dies exactly on the boundary, the music collapses, and the drop
    must still end through a tail (no immortal drops, no snap to none)."""
    bpm = 124.0
    bar_s = 4.0 * 60.0 / bpm
    for kb in (1, 2, 3):
        sb, sp = v4_artifacts(bpm, [256], profile="dubstep_bass",
                              section_after=128, ceremony=1, arcs=["D"],
                              escalations=[0])
        shared = StubShared()
        d = Director(shared)
        d.set_night_arc(0.5)
        t0 = time.perf_counter() + 110000.0 + kb * 7000.0
        beat_s = 60.0 / bpm
        lock = V4Lock(sb, sp, t0, 256 * beat_s - 6.0 * bar_s)
        d.attach_songlock(lock)
        killed = {"t": None, "slam": None}

        def fn(now, _killed=killed):
            if _killed["t"] is not None and now >= _killed["t"]:
                return v4_audio(now, t0, bpm, level=50.0, mag=60.0, grid=0.0)
            return v4_audio(now, t0, bpm)

        def tick(now, rec, _killed=killed, _lock=lock):
            f = rec["f"]
            if _killed["slam"] is None and f.drop_phase == "hit":
                _killed["slam"] = f.last_drop_t
                _killed["t"] = f.last_drop_t + kb * 8.0 * bar_s
            if (_killed["t"] is not None and now >= _killed["t"]
                    and _lock.state == "LOCKED"):
                _lock.state = "LOST"

        seconds = 6.0 * bar_s + kb * 8.0 * bar_s + 10.0
        rows = v4_drive(d, shared, t0, seconds, bpm, state_fn=fn,
                        on_tick=tick)
        tag = "lock-loss@block %d" % kb
        if not g.check(killed["slam"] is not None,
                       "%s: the slam never fired" % tag):
            continue
        after = [r for r in rows if r["now"] >= killed["t"]]
        tail_t = next((r["now"] for r in after
                       if r["f"].drop_phase == "tail"), None)
        if not g.check(tail_t is not None,
                       "%s: no RESOLVE after the lock died (immortal drop)"
                       % tag):
            continue
        g.check(tail_t - killed["t"] <= 6.0,
                "%s: RESOLVE took %.1f s after lock-loss + collapse "
                "(collapse rule is 0.30 loud for 1.0 s)"
                % (tag, tail_t - killed["t"]))
        seq = []
        for r in after:
            if not seq or seq[-1] != r["f"].drop_phase:
                seq.append(r["f"].drop_phase)
        g.check("sustain" not in seq[seq.index("tail"):] if "tail" in seq
                else False,
                "%s: the drop re-entered sustain after its RESOLVE" % tag)
        g.check(seq[-1] == "none" or "none" in seq,
                "%s: the drop never returned to none (%r)" % (tag, seq))
        envs = [r["f"].drop_env for r in after]
        rises = sum(1 for a, b2 in zip(envs, envs[1:]) if b2 > a + 1e-6)
        g.check(rises == 0,
                "%s: drop_env rose %d time(s) during the abort - the exit "
                "must be monotone (7.4 doctrine)" % (tag, rises))


def _audit_reslam(g: Group) -> None:
    """8.3 RE-SLAM: a locked second drop >= 8 bars into a sustain re-enters
    IMPACT with escalation +1 and a reset block counter; a SongLock song
    switch mid-sustain is a SWITCH arrival, not a tail-out."""
    bpm = 124.0
    beat_s = 60.0 / bpm
    bar_s = 4.0 * beat_s

    # (a) double-drop
    sb, sp = v4_artifacts(bpm, [256, 304], profile="dubstep_bass",
                          section_after=384, ceremony=1, arcs=["D", "A"],
                          escalations=[0, 1])
    shared = StubShared()
    d = Director(shared)
    d.set_night_arc(0.5)
    t0 = time.perf_counter() + 130000.0
    lock = V4Lock(sb, sp, t0, 256 * beat_s - 6.0 * bar_s)
    d.attach_songlock(lock)
    rows = v4_drive(d, shared, t0, (6.0 + 12.0 + 10.0) * bar_s, bpm)
    hits = [i for i, r in enumerate(rows)
            if r["f"].drop_phase == "hit"
            and (i == 0 or rows[i - 1]["f"].drop_phase != "hit")]
    if g.check(len(hits) >= 2,
               "re-slam: only %d hit(s) - the second locked slam %s"
               % (len(hits), "was swallowed by the sustain suppression"
                  if len(hits) == 1 else "never fired")):
        i1, i2 = hits[0], hits[1]
        g.check(rows[i2 - 1]["f"].drop_phase == "sustain",
                "re-slam: the second slam did not land inside the first "
                "sustain (phase before it: %r)"
                % rows[i2 - 1]["f"].drop_phase)
        esc1 = max(int(getattr(r["f"], "drop_escalation", 0))
                   for r in rows[i1:i2])
        after2 = [r for r in rows[i2:]
                  if r["f"].drop_phase in ("burst", "sustain")][:200]
        if g.check(bool(after2), "re-slam: nothing rendered after slam 2"):
            esc2 = max(int(getattr(r["f"], "drop_escalation", 0))
                       for r in after2)
            g.check(esc2 >= esc1 + 1,
                    "re-slam: escalation %d -> %d, the second hit must "
                    "EXCEED the first (+1)" % (esc1, esc2))
            early = [r for r in after2
                     if r["now"] - rows[i2]["now"] <= 2.0 * bar_s]
            g.check(any(getattr(r["f"], "drop_block", -1) == 0
                        for r in early),
                    "re-slam: drop_block never reset to 0 after the "
                    "re-entered IMPACT")
            g.check(min(getattr(r["f"], "drop_bar", 99.0)
                        for r in early) <= 1.5,
                    "re-slam: drop_bar never restarted near 0")

    # (b) song switch mid-sustain = SWITCH arrival, not tail
    sb1, sp1 = v4_artifacts(bpm, [256], profile="dubstep_bass",
                            section_after=384, ceremony=1, arcs=["D"],
                            escalations=[0])
    sb2, sp2 = v4_artifacts(bpm, [4000], profile="dubstep_bass",
                            section_after=128, ceremony=1, arcs=["A"],
                            escalations=[0], song="v4-song-b",
                            title="V4 Song B")
    shared = StubShared()
    d = Director(shared)
    d.set_night_arc(0.5)
    t0 = time.perf_counter() + 140000.0
    lock = V4Lock(sb1, sp1, t0, 256 * beat_s - 6.0 * bar_s)
    d.attach_songlock(lock)
    sw = {"slam": None, "t": None}

    def tick(now, rec):
        f = rec["f"]
        if sw["slam"] is None and f.drop_phase == "hit":
            sw["slam"] = f.last_drop_t
            sw["t"] = f.last_drop_t + 10.0 * bar_s
        if sw["t"] is not None and now >= sw["t"] and lock.song == "v4-song":
            lock.sb, lock.sp = sb2, sp2
            lock.song, lock.title = "v4-song-b", "V4 Song B"

    rows = v4_drive(d, shared, t0, (6.0 + 10.0 + 5.0) * bar_s, bpm,
                    on_tick=tick)
    if g.check(sw["slam"] is not None, "song-switch: the slam never fired"):
        after = [r for r in rows if r["now"] >= sw["t"]]
        win = [r for r in after if r["now"] - sw["t"] <= 2.5 * bar_s]
        g.check(all(r["f"].drop_phase != "tail" for r in win),
                "song-switch mid-sustain tailed out - the contract says "
                "SWITCH arrival, the blend keeps riding (8.3)")
        pre_block = max((getattr(r["f"], "drop_block", -1)
                         for r in rows if sw["t"] - 1.0 <= r["now"]
                         < sw["t"]), default=-1)
        g.check(any(getattr(r["f"], "drop_block", -1) > pre_block
                    for r in win),
                "song-switch mid-sustain produced no SWITCH arrival "
                "(drop_block stayed at %d)" % pre_block)


def _probe_bigdrop(d: Director):
    for name in ("big_drop", "bigdrop", "trigger_big_drop",
                 "manual_big_drop"):
        m = getattr(d, name, None)
        if callable(m):
            return m, name
    return None, None


def _audit_bigdrop(g: Group) -> None:
    """8.3 BIG DROP: outside a drop = the full drop path, open-ended under
    loudness-hold; during sustain = +16 bars, escalation +1, immediate
    SWITCH; 2 s debounce; never buys refused strobe; never arms a gasp."""
    bpm = 124.0
    beat_s = 60.0 / bpm
    bar_s = 4.0 * beat_s

    # ── outside a drop (unlocked): full drop path + debounce + hold ────
    shared = StubShared()
    d = Director(shared)
    d.set_night_arc(0.5)
    m, mname = _probe_bigdrop(d)
    if not g.check(m is not None,
                   "no Director BIG DROP entry point found (probed "
                   "big_drop/bigdrop/trigger_big_drop/manual_big_drop; the "
                   "contract mandates POST /show/bigdrop => a Director "
                   "method must back it)"):
        return
    t0 = time.perf_counter() + 150000.0

    def loud_fn(now):
        t = now - t0
        return v4_audio(now, t0, bpm, mag=(1100.0 if t < 0.1 else 800.0))

    rows = v4_drive(d, shared, t0, 5.0, bpm, state_fn=loud_fn)
    g.check(d.snapshot().drop_phase == "none",
            "bigdrop: harness expected a groove before the button")
    m(rows[-1]["now"])                # the debounce is a wall-clock gate;
    #                                   the sim's wall is the injected clock
    rows = v4_drive(d, shared, t0, 1.2, bpm, state_fn=loud_fn, rows=rows)
    lit = [r for r in rows if r["f"].drop_phase in ("hit", "burst")]
    g.check(bool(lit) and d.snapshot().drop_count == 1,
            "bigdrop outside a drop did not fire the full drop path within "
            "a second (phase %r, count %d)"
            % (d.snapshot().drop_phase, d.snapshot().drop_count))
    esc1 = int(getattr(d.snapshot(), "drop_escalation", 0))
    m(rows[-1]["now"])                        # 1.2 s later: inside debounce
    rows = v4_drive(d, shared, t0, 1.0, bpm, state_fn=loud_fn, rows=rows)
    g.check(d.snapshot().drop_count == 1,
            "bigdrop double-press within 2 s fired twice (debounce)")
    g.check(int(getattr(d.snapshot(), "drop_escalation", 0)) == esc1,
            "bigdrop double-press within 2 s escalated twice (debounce)")
    rows = v4_drive(d, shared, t0, 14.0 * bar_s, bpm, state_fn=loud_fn,
                    rows=rows)
    g.check(d.snapshot().drop_phase == "sustain",
            "bigdrop's open-ended drop is not riding the loudness hold "
            "12+ bars in (phase %r)" % d.snapshot().drop_phase)
    quiet = {"t": rows[-1]["now"]}
    rows = v4_drive(d, shared, t0, 6.0, bpm, rows=rows,
                    state_fn=lambda now: v4_audio(now, t0, bpm, level=50.0,
                                                  mag=60.0))
    seq = [r["f"].drop_phase for r in rows if r["now"] >= quiet["t"]]
    g.check("tail" in seq,
            "bigdrop's sustain did not RESOLVE when the music collapsed")

    # ── during a locked sustain: +16 bars, +1 escalation, SWITCH now ───
    def sustain_run(press_bars):
        sb, sp = v4_artifacts(bpm, [256], profile="dubstep_bass",
                              section_after=96, ceremony=1, arcs=["D"],
                              escalations=[0])
        sh = StubShared()
        dd = Director(sh)
        dd.set_night_arc(0.5)
        tb = time.perf_counter() + 160000.0 + (press_bars or 0.0) * 1000.0
        lock = V4Lock(sb, sp, tb, 256 * beat_s - 6.0 * bar_s)
        dd.attach_songlock(lock)
        mm, _ = _probe_bigdrop(dd)
        st = {"slam": None, "pressed": False}

        def tick(now, rec):
            f = rec["f"]
            if st["slam"] is None and f.drop_phase == "hit":
                st["slam"] = f.last_drop_t
            if (press_bars is not None and st["slam"] is not None
                    and not st["pressed"]
                    and now >= st["slam"] + press_bars * bar_s):
                st["pressed"] = True
                mm(now)

        rows = v4_drive(dd, sh, tb, (6.0 + 46.0) * bar_s, bpm,
                        on_tick=tick)
        return rows, st, dd

    base_rows, base_st, _ = sustain_run(None)
    prs_rows, prs_st, _ = sustain_run(10.0)
    if g.check(base_st["slam"] is not None and prs_st["slam"] is not None,
               "bigdrop sustain runs: a slam is missing"):
        def tail_bars(rows, slam):
            t = next((r["now"] for r in rows
                      if r["f"].drop_phase == "tail"), None)
            return None if t is None else (t - slam) / bar_s
        tb0 = tail_bars(base_rows, base_st["slam"])
        tb1 = tail_bars(prs_rows, prs_st["slam"])
        g.check(tb0 is not None and tb1 is not None,
                "bigdrop sustain runs never resolved (%r / %r)" % (tb0, tb1))
        if tb0 is not None and tb1 is not None:
            g.check(tb1 - tb0 >= 12.0,
                    "bigdrop during sustain extended it by %.1f bars, the "
                    "contract says +16" % (tb1 - tb0))
        press_t = prs_st["slam"] + 10.0 * bar_s
        pre = [r for r in prs_rows
               if press_t - 1.0 <= r["now"] < press_t]
        post = [r for r in prs_rows
                if press_t <= r["now"] <= press_t + 1.5 * bar_s]
        if g.check(bool(pre) and bool(post), "bigdrop press window empty"):
            e0 = max(int(getattr(r["f"], "drop_escalation", 0)) for r in pre)
            e1 = max(int(getattr(r["f"], "drop_escalation", 0)) for r in post)
            g.check(e1 >= e0 + 1,
                    "bigdrop during sustain did not escalate (+%d)"
                    % (e1 - e0))
            b0 = max(getattr(r["f"], "drop_block", -1) for r in pre)
            g.check(any(getattr(r["f"], "drop_block", -1) > b0
                        for r in post),
                    "bigdrop during sustain produced no immediate SWITCH "
                    "(block stayed %d)" % b0)
        # never arms a gasp: no gasp stage, and the room never goes black
        after_press = [r for r in prs_rows if r["now"] >= press_t]
        g.check(all(r["stage"] != "gasp" for r in after_press),
                "bigdrop armed a gasp - gasps stay ceremony-gated")
        g.check(min(r["f"].grand_master for r in after_press) > 0.02,
                "bigdrop blacked the room out (grand_master hit %.3f)"
                % min(r["f"].grand_master for r in after_press))

    # ── never buys refused strobe: tech_house, budget 0, rendered ──────
    sb, sp = v4_artifacts(bpm, [4000], profile="tech_house",
                          section_after=64, ceremony=0, arcs=None,
                          escalations=None, strobe_budget=0.0)
    sh = StubShared()
    dd = Director(sh)
    dd.set_night_arc(0.5)
    dd.arm_lasers(True)
    dd.set_master(1.0)
    tb = time.perf_counter() + 170000.0
    lock = V4Lock(sb, sp, tb, 100.0)
    dd.attach_songlock(lock)
    dmx_show.ArtNetLink = FakeLink
    show = DMXShow(sh, director=dd)
    mm, _ = _probe_bigdrop(dd)
    rows = v4_drive(dd, sh, tb, 3.0, bpm, show=show, g=g,
                    state_fn=lambda now: v4_audio(now, tb, bpm, mag=800.0))
    mm(rows[-1]["now"])
    rows = v4_drive(dd, sh, tb, 16.0, bpm, show=show, g=g, rows=rows,
                    state_fn=lambda now: v4_audio(now, tb, bpm, mag=800.0))
    rendered = [r for r in rows if "info" in r]
    strobed = sum(1 for r in rendered if any(hd[1] > 0 for hd in r["heads"]))
    g.check(strobed == 0,
            "bigdrop on a 0 s strobe budget strobed the movers on %d "
            "frame(s) - a BIG DROP never buys refused strobe" % strobed)
    chop = _laser_chop_flags(rendered, 60.0 / bpm / SUBSTEPS)
    g.check(not any(chop),
            "bigdrop on a 0 s strobe budget chopped the laser gate")


def group_13_droparc(g: Group):
    """v4 drop arcs, 8.7's sim list. Returns the rendered captures for
    group 14, or None when the layer is not built."""
    if not v4_fields_gate(g):
        return None
    # both BPMs (174 dnb / 124 big_room), rendered end to end
    res_a = v4_arc_run(g, bpm=174.0, profile="dnb", arc="A", esc=0,
                       section_bars=32, budget=8.0, render=True,
                       base=time.perf_counter() + 60000.0)
    res_b = v4_arc_run(g, bpm=124.0, profile="big_room", arc="B", esc=2,
                       section_bars=24, budget=8.0, render=True,
                       base=time.perf_counter() + 65000.0)
    _audit_block_clock(g, res_a, "arc A/dnb 174")
    _audit_block_clock(g, res_b, "arc B/big_room 124")
    _audit_chase_noclip(g, res_a, "arc A/dnb 174")
    _audit_strobe_budget(g, res_b, "arc B/big_room 124")
    _audit_arc_renders(g, res_a, "arc A/dnb 174",
                       require_motion=True, require_strobe=False)
    _audit_arc_renders(g, res_b, "arc B/big_room 124",
                       require_motion=False, require_strobe=True)
    _audit_arc_identity(g)
    _audit_unlocked(g)
    _audit_resolve_lockloss(g)
    _audit_reslam(g)
    _audit_bigdrop(g)
    return {"A": res_a, "B": res_b}


# ══════════════════════════════════════════════════════════════════════
# group 14 — one fast voice (CHOREOGRAPHY 8.5 coordination law)
# ══════════════════════════════════════════════════════════════════════
def _v4_peak_run(g: Group) -> dict:
    """An unlocked, rendered peak-groove run with one reactive drop — the
    hero-phrase / whip territory, and it exists even on a pre-v4 tree."""
    bpm = BPM
    shared = StubShared()
    d = Director(shared)
    d.set_night_arc(0.5)
    d.arm_lasers(True)
    d.set_master(1.0)
    dmx_show.ArtNetLink = FakeLink
    show = DMXShow(shared, director=d)
    t0 = time.perf_counter() + 180000.0
    state = {"drop_t": 0.0}

    def fn(now):
        t = now - t0
        if 25.0 <= t and state["drop_t"] == 0.0:
            state["drop_t"] = now
        return v4_audio(now, t0, bpm, mag=(1100.0 if t < 0.1 else 900.0),
                        level=150.0, drop_t=state["drop_t"])

    rows = v4_drive(d, shared, t0, 45.0, bpm, show=show, state_fn=fn, g=g)
    return {"rows": rows, "bpm": bpm, "bar_s": 4.0 * 60.0 / bpm,
            "dt": 60.0 / bpm / SUBSTEPS, "show": show}


def _audit_one_fast(g: Group, res: dict, tag: str) -> None:
    """At any instant at most ONE surface class performs a fast position
    gesture: a laser whip (a fast CH13 move while emitting) or an emitting
    statement change requires the movers held (no snap, nothing lit moving
    above the groove rate); the sole sanctioned pile-on is drop burst bar 1."""
    rows = [r for r in res["rows"] if "info" in r]
    if not g.check(len(rows) > 100, "%s: no rendered frames" % tag):
        return
    heads = res["show"].heads
    arcs_p = [pan_arc_raw(h) for h in heads]
    arcs_t = [tilt_arc_raw(h) for h in heads]
    dim_dark = int(0.05 * 255)
    bar_s = res["bar_s"]
    GRP, PAT, PX = (ZQ03251Laser.GROUP, ZQ03251Laser.PATTERN,
                    ZQ03251Laser.POS_X)
    prev = None
    both = 0
    first = ""
    for r in rows:
        f, info = r["f"], r["info"]
        dt = max(1e-3, info["dt"])
        if prev is not None:
            exempt = (f.drop_phase in ("hit", "burst")
                      and f.last_drop_t > 0.0
                      and (r["now"] - f.last_drop_t) <= bar_s + 0.05)
            mover_fast = any(info["snaps"])
            if not mover_fast:
                for hi in range(len(heads)):
                    if info["cdims"][hi] <= dim_dark or info["snaps"][hi]:
                        continue
                    dp = abs(info["cmds"][hi][0] - prev["info"]["cmds"][hi][0])
                    dtl = abs(info["cmds"][hi][1] - prev["info"]["cmds"][hi][1])
                    if max(dp / arcs_p[hi], dtl / arcs_t[hi]) / dt > 0.55:
                        mover_fast = True
                        break
            laser_fast = False
            what = ""
            for li in range(len(r["lasers"])):
                a, b = prev["lasers"][li], r["lasers"][li]
                if a[0] > 0 and b[0] > 0:
                    if abs(b[PX] - a[PX]) >= 3:
                        laser_fast, what = True, "whip"
                    if b[GRP] != a[GRP] or b[PAT] != a[PAT]:
                        laser_fast, what = True, "statement change"
            if mover_fast and laser_fast and not exempt:
                both += 1
                if not first:
                    first = ("t=%.2f phase=%s laser %s during a mover "
                             "snap/fast move" % (r["now"] - rows[0]["now"],
                                                 f.drop_phase, what))
        prev = r
    g.check(both == 0,
            "%s: %d frame(s) with TWO fast voices at once (first: %s) - "
            "the one-fast-voice law allows the pile-on only in drop burst "
            "bar 1 (8.5)" % (tag, both, first))


def group_14_one_fast_voice(g: Group, caps) -> None:
    runs = []
    if caps:
        runs.append((caps["A"], "arc A/dnb 174"))
        runs.append((caps["B"], "arc B/big_room 124"))
    runs.append((_v4_peak_run(g), "reactive peak 124"))
    for res, tag in runs:
        _audit_one_fast(g, res, tag)


# ══════════════════════════════════════════════════════════════════════
# group 15 — laser extent rule + rotation/draw bands (CHOREOGRAPHY 8.5, RB)
# ══════════════════════════════════════════════════════════════════════
# The CH14 clamp constrains the pattern CENTRE, not its extents: a large
# pattern rotated toward vertical dips below centre by ~half its projected
# height (RB risk 1). The normative structural form is the config table
# LASER_EXTENT_RULE — rows of (dev_hi, half_span) with half_span in units
# of the calibrated Y band — and the invariant this group enforces on every
# emitting frame is the contract sentence itself:
#
#     y_norm - half_span(dev) * size_norm >= the band floor
#
# (dev 0 = horizontal, 1 = vertical; a continuous spin counts as worst-case
# vertical). The table's numbers are the bench session's to retune; the
# clamped fallback below matches config's conservative placeholder, so the
# gate holds even if the config block is deleted.
_EXTENT_FALLBACK = ((0.15, 0.05), (0.35, 0.25), (0.65, 0.40), (1.01, 0.50))


def _extent_rows() -> tuple:
    rows = getattr(cfg, "LASER_EXTENT_RULE", None) or _EXTENT_FALLBACK
    out = []
    try:
        for dev_hi, half in rows:
            out.append((float(dev_hi), min(2.0, max(0.02, float(half)))))
    except Exception:                                     # noqa: BLE001
        out = list(_EXTENT_FALLBACK)
    return tuple(sorted(out))


def _half_span(dev: float) -> float:
    rows = _extent_rows()
    for dev_hi, half in rows:
        if dev <= dev_hi:
            return half
    return rows[-1][1]


def _y_norm(raw_y: int) -> float:
    ylo, yhi = y_band()
    span = max(1, yhi - ylo)
    yn = (raw_y - ylo) / float(span)
    if bool(getattr(cfg, "LASER_Y_INVERT", False)):
        yn = 1.0 - yn
    return yn


def _extent_check(g: Group, raw: list, where: str, phase: str) -> None:
    rot = raw[ZQ03251Laser.ROTATE]
    size_n = raw[ZQ03251Laser.SIZE] / 255.0
    # CH9 stays out of the auto zoom-cycle: cue-level CH9 == 0 always (RB).
    g.check(raw[ZQ03251Laser.SCALE] == 0,
            "%s: CH9=%d - the auto zoom-cycle band is toy territory"
            % (where, raw[ZQ03251Laser.SCALE]))
    # CH16 draw: manual bands + auto-grow only (0-153); 154+ are the
    # auto-cycle modes.
    g.check(raw[ZQ03251Laser.DRAW] <= 153,
            "%s: CH16=%d past the auto-grow band" % (where,
                                                     raw[ZQ03251Laser.DRAW]))
    if rot >= 128:                       # continuous spin
        base = 192 if rot >= 192 else 128
        offset = rot - base
        cap = int(0.6 * 63) + 1 if phase in ("hit", "burst") \
            else int(0.30 * 63) + 1
        g.check(offset <= cap,
                "%s: continuous rotation offset %d over the %s cap"
                % (where, offset,
                   "0.6 drop" if phase in ("hit", "burst") else "0.30"))
        dev = 1.0                        # a spin sweeps through vertical
    else:
        a = rot / 127.0
        dev = min(a, 1.0 - a) * 2.0
    if raw[0] == 0:                      # not emitting: geometry is moot
        return
    half = _half_span(dev)
    yn = _y_norm(raw[ZQ03251Laser.POS_Y])
    dip = yn - half * size_n
    # The structural floor LASER_EXTENT_MIN_SIZE exists so the cap never
    # crushes a lit pattern into a hot dot; when the size already sits ON
    # that floor the residual dip is the exposure everyone accepted.
    min_size = float(getattr(cfg, "LASER_EXTENT_MIN_SIZE", 0.08))
    allow = (half * min_size + 0.01) if size_n <= min_size + 0.02 else 0.0
    g.check(dip >= -0.02 - allow,
            "%s: pattern dips %.2f below the Y floor (y_norm %.2f, size "
            "%.2f, dev %.2f, half_span %.2f) - a rotated large pattern "
            "must never dip below the Y floor (8.5)"
            % (where, -dip, yn, size_n, dev, half))


def group_15_extent(g: Group) -> None:
    """Extent rule + rotation/draw band discipline across every cue x every
    drop phase, then the structural poke: a hostile rotated-line command
    must come out of the setters already inside the rule."""
    lasers = load_lasers()
    lbuf = {las.universe: bytearray(512) for las in lasers}
    lctx = ShowContext([], {}, lasers)
    drop_cycle = (("none", 0.0), ("hit", 1.0), ("burst", 0.8),
                  ("sustain", 0.7), ("tail", 0.3))
    lnow = 200000.0
    dt = 0.025
    for cname in CUE_ORDER:
        for phase, env in drop_cycle:
            cue = LASER_CUES[cname]()
            lctx.state = audio(lnow)
            lctx.now, lctx.dt = lnow, dt
            lctx.show = mk_frame(drop_phase=phase, drop_env=env, bpm=BPM,
                                 beat_reliable=True, laser_armed=True,
                                 grand_master=1.0, look="impact",
                                 palette=palettes.DEFAULT_PALETTE)
            try:
                cue.enter(lctx)
            except Exception as e:                    # noqa: BLE001
                g.check(False, "cue %s enter raised: %r" % (cname, e))
                continue
            for i in range(56):
                lnow += dt
                fr = mk_frame(
                    t=lnow, beat_count=i // 8, pulse_count=i // 5,
                    beat_phase=(i % 8) / 8.0, bpm=BPM,
                    beat_reliable=True, bar_count=i // 32,
                    beat_in_bar=(i // 8) % 4, phrase_count=i // 64,
                    phrase_pos=(i % 56) / 56.0, section="steady",
                    build_intensity=i / 55.0, energy=0.7, drop_count=1,
                    last_drop_t=lnow - 0.2, drop_phase=phase, drop_env=env,
                    look="impact", palette=palettes.DEFAULT_PALETTE,
                    laser_armed=True, grand_master=1.0,
                    drop_bar=(2.0 if phase == "sustain" else -1.0),
                    drop_block=(0 if phase == "sustain" else -1),
                    drop_arc=("B" if phase == "sustain" else ""))
                lctx.state = audio(lnow)
                lctx.now, lctx.dt, lctx.show = lnow, dt, fr
                for las in lasers:
                    las.reset_defaults()
                    las.set_gate(True, False, 1.0)
                try:
                    cue.render(lctx)
                except Exception as e:                # noqa: BLE001
                    g.check(False, "cue %s phase %s frame %d raised: %r"
                            % (cname, phase, i, e))
                    break
                for las in lasers:
                    las.blit(lbuf)
                    _extent_check(g, las_bytes(lbuf, las),
                                  "cue %s/%s %s" % (cname, phase, las.name),
                                  phase)

    # ── structural poke: the rule must live in the fixture layer ───────
    pbuf = {0: bytearray(512)}
    for mirror in (False, True):
        probe = ZQ03251Laser(name="ext_%s" % ("r" if mirror else "l"),
                             universe=0, addr=1 if not mirror else 33,
                             mirror=mirror)
        for order in ("size-first", "rotate-first"):
            probe.reset_defaults()
            probe.set_gate(True, False, 1.0)
            probe.pattern("geo", 0.03)             # the LINE
            if order == "size-first":
                probe.size(1.0)
                probe.rotate_angle(0.5)            # vertical
            else:
                probe.rotate_angle(0.5)
                probe.size(1.0)
            probe.pos(0.5, 0.05)                   # low in the band
            probe.on(True)
            probe.blit(pbuf)
            _extent_check(g, las_bytes(pbuf, probe),
                          "structural poke (%s, %s)" % (probe.name, order),
                          "none")


# ══════════════════════════════════════════════════════════════════════
# group 16 — laser moments (CHOREOGRAPHY 8.5 / RB M1-M11): worst-case
#            extent geometry, whip vs mover snaps, hero duty budgets,
#            every cue alive under every drop arc
# ══════════════════════════════════════════════════════════════════════
def group_16_laser_moments(g: Group) -> None:
    import dmx.laser as lz

    dt = 0.025
    ylo, yhi = y_band()
    span = max(1, yhi - ylo)
    inv = bool(getattr(cfg, "LASER_Y_INVERT", False))

    def y_norm(b: int) -> float:
        yn = (b - ylo) / float(span)
        return 1.0 - yn if inv else yn

    # The worst-case geometry MATH, derived here independently of dmx.laser:
    # dev = deviation-from-horizontal for the CH10 byte (spin = 1.0), and
    # half_span(dev) from the config table. The invariant on the wire is
    #   y_norm - half_span(dev) * size_norm >= 0   (verified/tagged patterns)
    # and RB's interim caps (size <= 0.35, y >= 0.55) for everything else.
    def dev_of(rot: int) -> float:
        if rot >= 128:
            return 1.0
        off = ((rot / 127.0) * 180.0) % 180.0
        return min(off, 180.0 - off) / 90.0

    rows = sorted((max(0.0, min(1.01, float(a))), max(0.02, min(2.0, float(b))))
                  for a, b in getattr(cfg, "LASER_EXTENT_RULE",
                                      [(0.15, 0.05), (0.35, 0.25),
                                       (0.65, 0.40), (1.01, 0.50)]))

    def hs_of(dev: float) -> float:
        for dev_hi, hs in rows:
            if dev <= dev_hi:
                return hs
        return rows[-1][1]

    min_floor_b = int(min(0.2, float(getattr(cfg, "LASER_EXTENT_MIN_SIZE",
                                             0.08))) * 255)
    tags = getattr(cfg, "LASER_PATTERN_TAGS", {}) or {}
    circle_sel = float(tags.get("circle_sel", 0.28))
    GRP, PAT, SZ, ROT, PX, PY = 3, 4, 7, 9, 12, 13

    # WHICH SELECTS ARE STILL UNMEASURED is a property of the room's tag
    # sheet, not a constant. §8.5's two regimes are re-derived here from
    # config alone (the same key/word grammar the rule documents) so this
    # group keeps asking "does an UNMEASURED rotated select obey the
    # interim pair" in a room where the bench session HAS run: after the
    # 2026-08-21 bench, geo 216 — the old hard-coded interim probe — is a
    # tagged flat line and rides the proportional table instead, which is
    # the tag doing its job, not the rule failing.
    _FANLIKE_B = {"geo": (127, 158), "edge": (51,), "dots": (51,)}
    _LINE_B = {"geo": (7,)}

    def _tag_safe(grp: str, sel: int) -> bool:
        for key in (sel, (grp, sel), "%s:%d" % (grp, sel), str(sel)):
            try:
                v = tags.get(key)
            except TypeError:
                v = None
            if not v:
                continue
            if isinstance(v, dict):
                v = v.get("extent", v.get("tag", v.get("shape", "")))
            if any(w in str(v).lower() for w in ("flat", "fan", "dot",
                                                 "safe", "measured", "ok")):
                return True
        return False

    def _is_interim(grp: str, sel: int) -> bool:
        if _tag_safe(grp, sel):
            return False
        if any(abs(sel - v) <= 3 for v in _LINE_B.get(grp, ())):
            return True
        return not any(abs(sel - v) <= 3 for v in _FANLIKE_B.get(grp, ()))

    def pick_interim(grp: str, prefer: float) -> float:
        """`prefer` if the live tag sheet still leaves it unmeasured, else
        the highest select in the group that IS still unmeasured."""
        if _is_interim(grp, int(prefer * 255)):
            return prefer
        for b in range(255, -1, -1):
            if _is_interim(grp, b):
                return b / 255.0
        return prefer

    def wire_of(probe, buf):
        probe.on(True)
        probe.blit(buf)
        return las_bytes(buf, probe)

    # ── A. EXTENT RULE: forced angles x sizes x heights x setter orders,
    # on both mirrors, through the setters AND as raw pokes ─────────────
    pbuf = {0: bytearray(512)}
    kinds = (("geo", 0.62, "fan"), ("edge", 0.20, "fan"),
             ("geo", circle_sel, "tagged"),
             ("geo", pick_interim("geo", 0.03), "interim"),
             ("geo", pick_interim("geo", 0.85), "interim"))
    spins = ((0.0, None), (0.125, None), (0.25, None), (0.5, None),
             (None, 0.12), (None, 0.28))
    for mirror in (False, True):
        probe = ZQ03251Laser(name="m16%d" % mirror, universe=0, addr=1,
                             mirror=mirror)
        probe.set_gate(True, False, 1.0)
        for grp, sel, kind in kinds:
            for angle01, spin in spins:
                for size in (0.35, 0.6, 1.0):
                    for y in (0.1, 0.3, 0.6, 0.9):
                        for order in ("size-first", "size-last"):
                            probe.reset_defaults()
                            probe.pattern(grp, sel)
                            if order == "size-first":
                                probe.size(size)
                                if spin is None:
                                    probe.rotate_angle(angle01)
                                else:
                                    probe.rotate_speed(spin)
                                probe.pos(0.5, y)
                            else:
                                if spin is None:
                                    probe.rotate_angle(angle01)
                                else:
                                    probe.rotate_speed(spin)
                                probe.pos(0.5, y)
                                probe.size(size)
                            raw = wire_of(probe, pbuf)
                            where = ("extent %s/%s a=%r s=%r y=%r %s m%d"
                                     % (grp, kind, angle01, size, y, order,
                                        mirror))
                            d = dev_of(raw[ROT])
                            if d <= 0.12 and raw[ROT] < 128:
                                continue          # parked flat: no rule
                            if kind == "interim":
                                g.check(raw[SZ] <= int(0.35 * 255) + 3,
                                        "%s: unmeasured rotated pattern at "
                                        "size byte %d (interim cap 0.35)"
                                        % (where, raw[SZ]))
                                g.check(y_norm(raw[PY]) >= 0.55 - 0.03,
                                        "%s: unmeasured rotated pattern at "
                                        "y_norm %.2f (interim floor 0.55)"
                                        % (where, y_norm(raw[PY])))
                            else:
                                lowest = (y_norm(raw[PY])
                                          - hs_of(d) * raw[SZ] / 255.0)
                                g.check(lowest >= -0.05
                                        or raw[SZ] <= min_floor_b + 1,
                                        "%s: lowest extent %.3f below the Y "
                                        "floor (dev %.2f hs %.2f size %d)"
                                        % (where, lowest, d, hs_of(d),
                                           raw[SZ]))
        # raw pokes bypass every setter — blit alone must hold the rule
        for rot, y_raw in ((63, ylo), (255, ylo + span // 4), (140, ylo)):
            probe.reset_defaults()
            probe.ch[GRP], probe.ch[PAT] = 31, 7        # the LINE
            probe.ch[SZ], probe.ch[ROT] = 255, rot
            probe.ch[PY] = y_raw
            raw = wire_of(probe, pbuf)
            g.check(raw[SZ] <= int(0.35 * 255) + 3
                    and y_norm(raw[PY]) >= 0.55 - 0.03,
                    "raw poke rot=%d m%d: line reached the wire at size %d "
                    "y_norm %.2f - blit is not enforcing the extent rule"
                    % (rot, mirror, raw[SZ], y_norm(raw[PY])))

    # ── A2. the rule across CUES x phases x the angles the cues author:
    # beat_step walks all 8 poses in a hot tail; the cone spins in a
    # dubstep sustain (group 15 sweeps default profiles only) ───────────
    def sweep_cue(cname: str, n: int, frame_fn, tag: str,
                  ctx_heads=None) -> list:
        lasers = load_lasers()
        buf = {las.universe: bytearray(512) for las in lasers}
        ctx = ShowContext(ctx_heads or [], {}, lasers)
        t0 = 400000.0 + hash(tag) % 1000
        ctx.state = audio(t0)
        ctx.now, ctx.dt = t0, dt
        ctx.show = frame_fn(t0, 0)
        cue = LASER_CUES[cname]()
        try:
            cue.enter(ctx)
        except Exception as e:                            # noqa: BLE001
            g.check(False, "%s: enter raised %r" % (tag, e))
            return []
        out = []
        for i in range(n):
            now = t0 + (i + 1) * dt
            ctx.state = audio(now)
            ctx.now, ctx.dt, ctx.show = now, dt, frame_fn(now, i)
            for las in lasers:
                las.reset_defaults()
                las.set_gate(True, False, 1.0)
            ok = render_cue(cue, ctx)
            g.check(ok, "%s: frame %d rendered dark (cue raised)" % (tag, i))
            rawrow = []
            for las in lasers:
                las.blit(buf)
                raw = las_bytes(buf, las)
                rawrow.append(raw)
                d = dev_of(raw[ROT])
                if raw[0] > 0 and (d > 0.12 or raw[ROT] >= 128):
                    lowest = y_norm(raw[PY]) - hs_of(d) * raw[SZ] / 255.0
                    interim_ok = (raw[SZ] <= int(0.35 * 255) + 3
                                  and y_norm(raw[PY]) >= 0.55 - 0.03)
                    g.check(lowest >= -0.05 or raw[SZ] <= min_floor_b + 1
                            or interim_ok,
                            "%s frame %d %s: lit rotated pattern dips %.3f "
                            "below the floor" % (tag, i, las.name, lowest))
            out.append((ctx.show, rawrow, cue))
        return out

    beat_s = 60.0 / BPM

    def poses_frame(now, i):
        beats = int(i * dt / beat_s)
        return mk_frame(t=now, beat_count=beats, pulse_count=beats,
                        bpm=BPM, beat_reliable=True, bar_count=beats // 4,
                        beat_in_bar=beats % 4, phrase_count=beats // 32,
                        phrase_pos=(beats % 32) / 32.0, energy=0.6,
                        drop_phase="tail", drop_env=1.0, look="impact",
                        palette=palettes.DEFAULT_PALETTE, laser_armed=True,
                        grand_master=1.0)
    sweep_cue("beat_step", int(8 * 4 * beat_s / dt), poses_frame,
              "poses/beat_step tail")

    def cone_frame(now, i):
        return mk_frame(t=now, beat_count=i // 19, pulse_count=i // 19,
                        bpm=BPM, beat_reliable=True, profile="dubstep_bass",
                        drop_phase="sustain", drop_env=0.8,
                        wub=0.5 + 0.5 * math.sin(i * 0.3), look="impact",
                        last_drop_t=now - 10.0,
                        palette=palettes.DEFAULT_PALETTE, laser_armed=True,
                        grand_master=1.0)
    cone_rows = sweep_cue("drop_burst", 160, cone_frame, "cone/dubstep")
    cone_lit = [r for _f, rr, _c in cone_rows for r in rr if r[0] > 0]
    g.check(any(r[PAT] == int(circle_sel * 255) for r in cone_lit),
            "the dubstep sustain never rendered the cone (M5) - the flat "
            "branch was not replaced")

    # ── B. THE WHIP NEVER FIRES DURING MOVER SNAP FRAMES ────────────────
    # Real DMXShow._frame with an injected snapping program vs a holding
    # one; the whip-armed cue is beat_step at the last beat of an odd peak
    # phrase. ONE FAST VOICE, read off ctx.heads inside the frame body.
    class _M16Snap:
        name = "m16_snapper"

        def enter(self, ctx):
            pass

        def render(self, ctx):
            for h in ctx.heads:
                h.set_dimmer(0.6)
                h.set_pan(0.2 if int(ctx.now * 4.0) % 2 else 0.8)
                h.snap = True

    class _M16Hold:
        name = "m16_holder"

        def enter(self, ctx):
            pass

        def render(self, ctx):
            for h in ctx.heads:
                h.set_dimmer(0.6)
                h.set_pan(0.5)
                h.set_tilt(0.55)

    MOVER_PROGRAMS["m16_snapper"] = _M16Snap
    MOVER_PROGRAMS["m16_holder"] = _M16Hold
    dmx_show.ArtNetLink = FakeLink
    try:
        for prog, want_whip in (("m16_snapper", False), ("m16_holder", True)):
            lz.DUTY.reset()
            lz._MOVER_WATCH.clear()
            shared = StubShared()
            stub = StubDirector(None)
            show = DMXShow(shared, director=stub)
            t0 = 500000.0 if want_whip else 510000.0
            lit_fast = 0
            prev = {}
            for i in range(80):
                now = t0 + i * dt
                fr = mk_frame(t=now, bpm=BPM, beat_reliable=True,
                              beat_count=i // 19, pulse_count=i // 19,
                              look="peak", phrase_count=1, phrase_pos=0.98,
                              mover_override=prog, laser_override="beat_step",
                              laser_armed=True, grand_master=1.0,
                              palette=palettes.DEFAULT_PALETTE)
                stub.frame = fr
                show._frame(shared.snapshot(), fr, now)
                for las in show.lasers:
                    raw = las_bytes(show._buffers, las)
                    p = prev.get(las.name)
                    if (p is not None and p[0] > 0 and raw[0] > 0
                            and abs(raw[PX] - p[1]) >= 3):
                        lit_fast += 1
                    prev[las.name] = (raw[0], raw[PX])
            inst = show._cue_cache.get("beat_step")
            started = inst is not None and inst._whip_t0 > 0.0
            if want_whip:
                g.check(started and lit_fast > 0,
                        "movers held, whip armed (peak, odd phrase, last "
                        "beat) - but no whip fired (started=%r, fast lit "
                        "CH13 frames=%d)" % (started, lit_fast))
            else:
                g.check(not started and lit_fast == 0,
                        "the whip fired DURING mover snap frames (started="
                        "%r, fast lit CH13 frames=%d) - one fast voice"
                        % (started, lit_fast))
    finally:
        MOVER_PROGRAMS.pop("m16_snapper", None)
        MOVER_PROGRAMS.pop("m16_holder", None)

    # ── C. HERO DUTY BUDGETS ────────────────────────────────────────────
    # scissor: continuous rotation ONLY when the Director casts the hero
    # (frame.moment == "scissor_hero" — which since the carry-forward
    # amendment may land on a CARRIED phrase, not just %4==3), offset
    # <= the amended 0.15 license, entered through a dark gap. This sweep
    # designates phrases 3 and 7 the way the Director does; a second
    # sweep below proves an uncast, unpinned scissor NEVER spins — the
    # amendment made the un-herolded case strictly tighter.
    lz.DUTY.reset()
    ppf = 128                                     # frames per phrase here
    spin_phrases = set()
    entry_dark = {}
    offsets = []

    def scissor_frame(now, i):
        ph, k = i // ppf, i % ppf
        return mk_frame(t=now, bpm=BPM, beat_reliable=True,
                        beat_count=int(i * dt / beat_s),
                        pulse_count=int(i * dt / beat_s), look="peak",
                        phrase_count=ph, phrase_pos=k / float(ppf),
                        energy=0.6, palette=palettes.DEFAULT_PALETTE,
                        laser_armed=True, grand_master=1.0,
                        moment="scissor_hero" if ph % 4 == 3 else "")
    rows16 = sweep_cue("scissor", 8 * ppf, scissor_frame, "scissor/8phrases")
    for idx, (fr, rawrow, _cue) in enumerate(rows16):
        ph, k = idx // ppf, idx % ppf
        for raw in rawrow:
            if raw[ROT] >= 128:
                spin_phrases.add(ph)
                offsets.append(raw[ROT] - (192 if raw[ROT] >= 192 else 128))
            if k < 10:
                entry_dark.setdefault(ph, 0)
                entry_dark[ph] += (1 if raw[0] == 0 else 0)
    g.check(spin_phrases and spin_phrases <= {3, 7},
            "scissor spun in phrases %r - the hero license is the cast "
            "scissor_hero moment ONLY" % sorted(spin_phrases))
    # the stricter half of the carry-forward amendment: no moment, no pin,
    # no blades — ever, regardless of phrase arithmetic.
    def scissor_uncast(now, i):
        ph, k = i // ppf, i % ppf
        return mk_frame(t=now, bpm=BPM, beat_reliable=True,
                        beat_count=int(i * dt / beat_s),
                        pulse_count=int(i * dt / beat_s), look="peak",
                        phrase_count=ph, phrase_pos=k / float(ppf),
                        energy=0.6, palette=palettes.DEFAULT_PALETTE,
                        laser_armed=True, grand_master=1.0)
    rows16b = sweep_cue("scissor", 4 * ppf, scissor_uncast, "scissor/uncast")
    uncast_spin = any(raw[ROT] >= 128 for _, rawrow, _cue in rows16b
                      for raw in rawrow)
    g.check(not uncast_spin,
            "uncast unpinned scissor spun - it must park without the "
            "scissor_hero moment (carry-forward contract)")
    g.check(offsets and max(offsets) <= int(0.15 * 63) + 1,
            "scissor spin offset %r over the amended <= 0.15 license"
            % (max(offsets) if offsets else None))
    g.check(entry_dark.get(3, 0) > 0,
            "the scissor hero did not ENTER through a dark gap")
    duty = lz.DUTY.gesture_duty()
    g.check(duty <= float(getattr(cfg, "LASER_SUPPORT_DUTY_MAX", 0.30)) + 0.02,
            "scissor run duty %.2f over the 30%% support ceiling" % duty)

    # pillars: <= 1/night, mid-moment re-entry REJOINS instead of burning
    # a second slot, and the second activation falls back to the starfield.
    lz.DUTY.reset()
    DOTS_GRP = 159                                # dots band centre

    def pillars_frame(base):
        def fn(now, i):
            return mk_frame(t=now, bpm=BPM, beat_reliable=True,
                            beat_count=i // 19, pulse_count=i // 19,
                            look="deep", palette=palettes.DEFAULT_PALETTE,
                            laser_armed=True, grand_master=1.0)
        return fn

    def run_pillars(t0: float, n: int = 60) -> tuple:
        lasers = load_lasers()
        buf = {las.universe: bytearray(512) for las in lasers}
        ctx = ShowContext([], {}, lasers)
        ctx.state = audio(t0)
        ctx.now, ctx.dt = t0, dt
        ctx.show = pillars_frame(t0)(t0, 0)
        cue = LASER_CUES["pillars"]()
        cue.enter(ctx)
        line = dots = 0
        for i in range(n):
            now = t0 + (i + 1) * dt
            ctx.state = audio(now)
            ctx.now, ctx.show = now, pillars_frame(t0)(now, i)
            for las in lasers:
                las.reset_defaults()
                las.set_gate(True, False, 1.0)
            render_cue(cue, ctx)
            for las in lasers:
                las.blit(buf)
                raw = las_bytes(buf, las)
                if raw[0] > 0:
                    if raw[GRP] == 31 and raw[PAT] == 7:
                        line += 1
                    elif raw[GRP] == DOTS_GRP:
                        dots += 1
        return line, dots

    t_p = 600000.0
    line1, _d1 = run_pillars(t_p)
    g.check(line1 > 0, "pillars never rendered its hero X (fresh budget)")
    line_rejoin, _d = run_pillars(t_p + 3.0)      # look flap mid-moment
    g.check(line_rejoin > 0,
            "a re-entry 3 s into the pillars moment cut to the fallback - "
            "mid-moment re-selection must REJOIN the hero")
    line2, dots2 = run_pillars(t_p + 120.0)       # same night, new attempt
    g.check(line2 == 0 and dots2 > 0,
            "a SECOND pillars activation in the same night rendered the "
            "hero again (line=%d dots=%d) - the <= 1/night budget is not "
            "enforced" % (line2, dots2))

    # sheet lift: rides bars_to_drop monotonically down, aborts by EASING
    # back over ~a bar (monotone, rate-bounded), and its lead slot is one
    # of the four licensed ones.
    lz.DUTY.reset()
    lasers = load_lasers()
    buf = {las.universe: bytearray(512) for las in lasers}
    ctx = ShowContext([], {}, lasers)
    t0 = 700000.0
    bar_s = 4.0 * beat_s
    ctx.state = audio(t0)
    ctx.now, ctx.dt = t0, dt
    ctx.show = mk_frame(t=t0, laser_armed=True, grand_master=1.0,
                        palette=palettes.DEFAULT_PALETTE)
    cue = LASER_CUES["build_spin"]()
    cue.enter(ctx)
    ys = []
    n_desc = int(7.8 * bar_s / dt)     # ride to ~btd 0.2 (y ~0.25), THEN abort
    for i in range(n_desc + 160):
        now = t0 + (i + 1) * dt
        aborted = i >= n_desc
        btd = max(0.0, 8.0 - (i * dt) / bar_s)
        beats = int(i * dt / beat_s)
        ctx.state = audio(now)
        ctx.now, ctx.show = now, mk_frame(
            t=now, bpm=BPM, beat_reliable=True, beat_count=beats,
            pulse_count=beats, beat_in_bar=beats % 4,
            section="build", build_intensity=0.5,
            bars_to_drop=(-1.0 if aborted else btd),
            drop_ceremony=(0 if aborted else 2), timeline_conf=0.9,
            look="lift", palette=palettes.DEFAULT_PALETTE,
            laser_armed=True, grand_master=1.0)
        for las in lasers:
            las.reset_defaults()
            las.set_gate(True, False, 1.0)
        render_cue(cue, ctx)
        las0 = lasers[0]
        las0.blit(buf)
        raw = las_bytes(buf, las0)
        if raw[GRP] == 31 and raw[PAT] == 7:      # the sheet statement
            ys.append((i, aborted, raw[PY]))
    g.check(any(not a for _i, a, _y in ys),
            "the sheet never engaged under ceremony 2 / conf 0.9")
    down = [y for _i, a, y in ys if not a]
    up = [y for _i, a, y in ys if a]
    sgn = -1.0 if inv else 1.0
    g.check(all(sgn * (b - a) <= 1e-9 + 1 for a, b in zip(down, down[1:])),
            "the sheet's descent is not monotone (bytes %r...)" % down[:6])
    g.check(down and abs(y_norm(down[-1]) - 0.25) < 0.10,
            "the sheet bottomed at y_norm %.2f, expected ~0.25"
            % (y_norm(down[-1]) if down else -1.0))
    g.check(up, "the abort never eased the sheet back (it snapped away)")
    max_step = span * dt / bar_s + 2.0
    g.check(all(0 <= sgn * (b - a) <= max_step
                for a, b in zip(up, up[1:])),
            "the abort ease is not monotone/rate-bounded (bytes %r...)"
            % up[:6])
    g.check(set(lz.DUTY.leads_seen) <= set(lz.LEAD_SLOTS),
            "lead slots %r outside the four licensed places %r"
            % (sorted(lz.DUTY.leads_seen), list(lz.LEAD_SLOTS)))

    # ...and the sheet's own novelty budget: <= LASER_SHEET_PER_HOUR. The
    # abort above spent slot 1; a second activation engages, a third is
    # refused (the strip/ramp fallback renders, never the sheet).
    def sheet_frames(t_base: float) -> int:
        lasers3 = load_lasers()
        buf3 = {las.universe: bytearray(512) for las in lasers3}
        ctx3 = ShowContext([], {}, lasers3)
        ctx3.state = audio(t_base)
        ctx3.now, ctx3.dt = t_base, dt
        ctx3.show = mk_frame(t=t_base, laser_armed=True, grand_master=1.0,
                             palette=palettes.DEFAULT_PALETTE)
        cue3 = LASER_CUES["build_spin"]()
        cue3.enter(ctx3)
        n_sheet = 0
        for i in range(80):
            now3 = t_base + (i + 1) * dt
            ctx3.state = audio(now3)
            ctx3.now, ctx3.show = now3, mk_frame(
                t=now3, bpm=BPM, beat_reliable=True, beat_count=i // 19,
                pulse_count=i // 19, section="build", build_intensity=0.5,
                bars_to_drop=6.0, drop_ceremony=2, timeline_conf=0.9,
                look="lift", palette=palettes.DEFAULT_PALETTE,
                laser_armed=True, grand_master=1.0)
            for las in lasers3:
                las.reset_defaults()
                las.set_gate(True, False, 1.0)
            render_cue(cue3, ctx3)
            las0 = lasers3[0]
            las0.blit(buf3)
            raw = las_bytes(buf3, las0)
            if raw[GRP] == 31 and raw[PAT] == 7:
                n_sheet += 1
        return n_sheet

    per_hr = max(0, int(getattr(cfg, "LASER_SHEET_PER_HOUR", 2)))
    if per_hr >= 2:
        g.check(sheet_frames(t0 + 100.0) > 0,
                "the second sheet activation inside the hour was refused "
                "(budget is %d/hour)" % per_hr)
        g.check(sheet_frames(t0 + 200.0) == 0,
                "a THIRD sheet inside the hour still rendered - the <= "
                "%d/hour hero budget is not enforced" % per_hr)

    # ── D. every cue x every drop_arc renders ALIVE (and the variant ring
    # is licensed by drop_arc alone) ────────────────────────────────────
    lz.DUTY.reset()
    phases = (("none", 0.0), ("hit", 1.0), ("burst", 0.8),
              ("sustain", 0.7), ("tail", 0.3))
    for arc in ("", "chase", "strobe", "canopy", "wub", "soft", "A", "B"):
        for cname in CUE_ORDER:
            if cname == "off":
                continue
            lit_any = 0

            def arc_frame(now, i, _arc=arc):
                phase, env = phases[(i // 24) % len(phases)]
                return mk_frame(
                    t=now, bpm=BPM, beat_reliable=True,
                    beat_count=i // 19, pulse_count=i // 19,
                    bar_count=i // 76, beat_in_bar=(i // 19) % 4,
                    phrase_count=i // 608, phrase_pos=(i % 608) / 608.0,
                    energy=0.6, drop_count=2, last_drop_t=now - 1.0,
                    drop_phase=phase, drop_env=env, look="impact",
                    profile="dubstep_bass" if phase == "sustain" else
                    "default",
                    wub=0.6, drop_arc=_arc,
                    drop_bar=(4.0 if phase == "sustain" else -1.0),
                    drop_block=(int(i // 60) if phase == "sustain" else -1),
                    drop_fill=(0.5 if (phase == "sustain" and
                                       (i // 12) % 4 == 3) else 0.0),
                    drop_escalation=1,
                    palette=palettes.DEFAULT_PALETTE, laser_armed=True,
                    grand_master=1.0)
            rows_d = sweep_cue(cname, 120, arc_frame,
                               "alive/%s/%s" % (arc or "none", cname))
            for _fr, rawrow, _cue in rows_d:
                lit_any += sum(1 for raw in rawrow if raw[0] > 0)
            g.check(lit_any > 0,
                    "cue %s under drop_arc %r never emitted - the arc "
                    "machinery killed a look" % (cname, arc or ""))

    # the variant ring: licensed by drop_arc alone (8.3 identity), cross
    # slam only as variant B of a LIVE arc.
    def hit_sig(arc: str, dc: int) -> bytes:
        lasers2 = load_lasers()
        buf2 = {las.universe: bytearray(512) for las in lasers2}
        ctx2 = ShowContext([], {}, lasers2)
        t2 = 800000.0
        ctx2.state = audio(t2)
        ctx2.now, ctx2.dt = t2, dt
        ctx2.show = mk_frame(t=t2, drop_phase="hit", drop_env=1.0,
                             drop_count=dc, drop_arc=arc, bpm=BPM,
                             beat_reliable=True, last_drop_t=t2 - 0.1,
                             look="impact", palette=palettes.DEFAULT_PALETTE,
                             laser_armed=True, grand_master=1.0)
        cue2 = LASER_CUES["drop_burst"]()
        cue2.enter(ctx2)
        sig = b""
        for i in range(4):
            ctx2.now = t2 + (i + 1) * dt
            ctx2.show = mk_frame(t=ctx2.now, drop_phase="hit", drop_env=1.0,
                                 drop_count=dc, drop_arc=arc, bpm=BPM,
                                 beat_reliable=True, last_drop_t=t2 - 0.1,
                                 look="impact",
                                 palette=palettes.DEFAULT_PALETTE,
                                 laser_armed=True, grand_master=1.0)
            for las in lasers2:
                las.reset_defaults()
                las.set_gate(True, False, 1.0)
            render_cue(cue2, ctx2)
            for las in lasers2:
                las.blit(buf2)
                sig += bytes(las_bytes(buf2, las))
        return sig

    g.check(hit_sig("", 1) == hit_sig("chase", 1),
            "drop 1's hit differs between drop_arc '' and a live arc - "
            "IMPACT must stay byte-identical (8.3)")
    g.check(hit_sig("", 5) == hit_sig("", 1),
            "the variant ring fired WITHOUT a drop arc - drop_arc '' must "
            "render the v2 wall whatever drop_count says")
    g.check(hit_sig("strobe", 2) != hit_sig("", 2),
            "drop 2 under a live arc did not take the CROSS SLAM variant - "
            "repeated drops replay (M7)")

    # ══ E. RB2 v4.4 — the vocabulary round's own gates ══════════════════
    from show.director import LOOKS

    # E1. RING COMPOSITION (RB2 rec 2 — Director policy, asserted so a
    # future recast is a deliberate contract change, not drift). Peak 5-
    # member with beat_step at exactly 20%; groove gains the two winners;
    # afterglow 3-member rotating EVERY phrase — the "always beat_step" fix.
    peak_ring = ("beat_step", "fan_wipe", "dot_scan", "mirror_cross",
                 "gradient_line")
    groove_ring = ("ambient_lines", "sky_fan", "converge_diverge",
                   "dot_scan", "gradient_line")
    after_ring = ("beat_step", "matrix_pop", "gradient_line")
    g.check(LOOKS["peak"].lasers == peak_ring
            and LOOKS["peak"].laser_phrases == 5,
            "peak laser ring %r @ %d - RB2 prescribes %r @ 5"
            % (LOOKS["peak"].lasers, LOOKS["peak"].laser_phrases, peak_ring))
    share = (peak_ring.count("beat_step") / float(len(peak_ring)))
    g.check(abs(share - 0.20) < 1e-9,
            "beat_step holds %.0f%% of the peak ring (RB2 caps it at 20%%)"
            % (100.0 * share))
    g.check(LOOKS["groove"].lasers == groove_ring,
            "groove laser ring %r - RB2 prescribes %r"
            % (LOOKS["groove"].lasers, groove_ring))
    g.check(LOOKS["afterglow"].lasers == after_ring
            and LOOKS["afterglow"].laser_phrases == 1,
            "afterglow laser ring %r @ %d - RB2 prescribes %r @ 1"
            % (LOOKS["afterglow"].lasers, LOOKS["afterglow"].laser_phrases,
               after_ring))
    exits = [LOOKS["afterglow"].laser_at(p) for p in (7, 8, 9)]
    g.check(len(set(exits)) == 3,
            "3 consecutive afterglow phrases landed %r - the post-drop exit "
            "must ROTATE (every drop funnels through this ring)" % (exits,))
    # unchanged rings: deep/lift/impact/idle keep their v2/v4 cast.
    for lname, want in (("deep", ("breakdown_dots",)),
                        ("lift", ("build_spin",)),
                        ("impact", ("drop_burst",)), ("idle", ("off",))):
        g.check(LOOKS[lname].lasers == want,
                "look %s laser ring changed to %r (RB2 keeps it %r)"
                % (lname, LOOKS[lname].lasers, want))

    # E2. THE GRADIENT LICENSE, ring side: <= 2 gradient-licensed cues per
    # ring (the guard that ships WITH the amendment — CHOREOGRAPHY 4 v4.4).
    licensed = {"gradient_line", "mirror_cross", "drop_burst"}
    for lname, look in LOOKS.items():
        n = sum(1 for c in look.lasers if c in licensed)
        g.check(n <= 2,
                "look %s carries %d gradient-licensed cues - the license "
                "caps 2 per ring" % (lname, n))

    # E3. THE GRADIENT LICENSE, wire side: the 16/32-seg CH2 bytes reach
    # the wire ONLY from the licensed cues (same gate style as the CH4<192
    # anim check). Swept hot: peak look, live arc, even drop_count — the
    # exact conditions that make drop_burst's SEG16 variant fire, so the
    # check demonstrably has teeth.
    s16 = int(tags.get("seg16_color", 186))
    s32 = int(tags.get("seg32_color", 232))
    COLOR_CH = ZQ03251Laser.COLOR
    grad_seen: dict = {}
    for cname in CUE_ORDER:
        if cname == "off":
            continue

        def seg_frame(now, i, _c=cname):
            phase, env = phases[(i // 24) % len(phases)]
            return mk_frame(
                t=now, bpm=BPM, beat_reliable=True,
                beat_count=i // 19, pulse_count=i // 19,
                bar_count=i // 76, beat_in_bar=(i // 19) % 4,
                phrase_count=i // 120, phrase_pos=(i % 120) / 120.0,
                energy=0.7, drop_count=2, last_drop_t=now - 1.0,
                drop_phase=phase, drop_env=env, look="peak",
                drop_arc="B", wub=0.5,
                drop_bar=(4.0 if phase == "sustain" else -1.0),
                drop_block=(0 if phase == "sustain" else -1),
                palette=palettes.DEFAULT_PALETTE, laser_armed=True,
                grand_master=1.0)
        rows_e = sweep_cue(cname, 260, seg_frame, "seg/%s" % cname)
        seen = {raw[COLOR_CH] for _fr, rr, _cue in rows_e
                for raw in rr if raw[0] > 0}
        grad_seen[cname] = sorted(seen & {s16, s32})
    offenders = {c: b for c, b in grad_seen.items()
                 if b and c not in ("gradient_line", "drop_burst")}
    g.check(not offenders,
            "CH2 gradient bytes escaped the license: %r (licensed: "
            "gradient_line, drop_burst's burst)" % (offenders,))
    g.check(bool(grad_seen.get("gradient_line")),
            "gradient_line never wrote a 16/32-seg byte - the license "
            "check has no teeth")
    g.check(s16 in (grad_seen.get("drop_burst") or ()),
            "drop_burst under a live arc / even drop_count never fired the "
            "SEG16 gradient-burst variant (RB2 C8)")

    # E4. ONE FAST VOICE x fan_wipe: the 1-beat wipes fire on bar-4/bar-8
    # turnarounds while the movers hold, and NEVER while a mover snaps —
    # the same real-DMXShow harness as the whip check above.
    class _M16eSnap:
        name = "m16e_snapper"

        def enter(self, ctx):
            pass

        def render(self, ctx):
            for h in ctx.heads:
                h.set_dimmer(0.6)
                h.set_pan(0.2 if int(ctx.now * 4.0) % 2 else 0.8)
                h.snap = True

    class _M16eHold:
        name = "m16e_holder"

        def enter(self, ctx):
            pass

        def render(self, ctx):
            for h in ctx.heads:
                h.set_dimmer(0.6)
                h.set_pan(0.5)
                h.set_tilt(0.55)

    MOVER_PROGRAMS["m16e_snapper"] = _M16eSnap
    MOVER_PROGRAMS["m16e_holder"] = _M16eHold
    dmx_show.ArtNetLink = FakeLink
    try:
        for prog, want_wipe in (("m16e_snapper", False),
                                ("m16e_holder", True)):
            lz.DUTY.reset()
            lz._MOVER_WATCH.clear()
            shared = StubShared()
            stub = StubDirector(None)
            show = DMXShow(shared, director=stub)
            t0 = 900000.0 if want_wipe else 910000.0
            lit_fast = 0
            prev = {}
            for i in range(700):
                now = t0 + i * dt
                beats = i // 4               # a bar every 16 frames -> the
                fr = mk_frame(               # bar-4 turnaround inside the run
                    t=now, bpm=BPM, beat_reliable=True,
                    beat_count=beats, pulse_count=beats,
                    bar_count=beats // 4, beat_in_bar=beats % 4,
                    look="peak", phrase_count=beats // 32,
                    phrase_pos=(beats % 32) / 32.0, energy=0.7,
                    mover_override=prog, laser_override="fan_wipe",
                    laser_armed=True, grand_master=1.0,
                    palette=palettes.DEFAULT_PALETTE)
                stub.frame = fr
                show._frame(shared.snapshot(), fr, now)
                for las in show.lasers:
                    raw = las_bytes(show._buffers, las)
                    p = prev.get(las.name)
                    if (p is not None and p[0] > 0 and raw[0] > 0
                            and abs(raw[PX] - p[1]) >= 3):
                        lit_fast += 1
                    prev[las.name] = (raw[0], raw[PX])
            inst = show._cue_cache.get("fan_wipe")
            started = inst is not None and inst._whip_t0 > 0.0
            if want_wipe:
                g.check(started and lit_fast > 0,
                        "movers held across a bar-4 turnaround but fan_wipe "
                        "never wiped (started=%r, fast lit CH13 frames=%d)"
                        % (started, lit_fast))
            else:
                g.check(not started and lit_fast == 0,
                        "fan_wipe wiped DURING mover snap frames (started="
                        "%r, fast lit CH13 frames=%d) - one fast voice"
                        % (started, lit_fast))
    finally:
        MOVER_PROGRAMS.pop("m16e_snapper", None)
        MOVER_PROGRAMS.pop("m16e_holder", None)

    lz.DUTY.reset()
    lz._MOVER_WATCH.clear()


def group_17_busk_render(g: Group) -> None:
    """v4 BUSKING render half (review closure): the published busk fields
    REACH THE WIRE. Per-surface dims fold into finalize()/set_gate exactly
    like the grand master (§1.8), the pinned r2 pose aims the heads
    (§1.7), held STROBE/BLINDER render and obey the room strobe budget +
    the STROBE-RATE scale (§1.3/§1.9) — and the frozen busk defaults are
    byte-identical to a show with the overlay disabled."""
    dmx_show.ArtNetLink = FakeLink

    def mk(**kw):
        base = dict(mode="auto", blackout=False, grand_master=1.0,
                    laser_armed=True, mover_program="drift",
                    laser_cue="sky_fan", beat_reliable=True, bpm=BPM,
                    energy=0.7, loud=0.7, palette=palettes.DEFAULT_PALETTE)
        base.update(kw)
        return ShowFrame(**base)

    def run_frames(frame, seconds=1.5, t0=200000.0, kill_overlay=False):
        shared = StubShared(audio(t0, phase=0.25))
        show = DMXShow(shared, director=StubDirector(frame))
        if kill_overlay:
            show._busk_overlay = lambda *_a, **_k: None
        n = int(seconds / DT)
        for i in range(n):
            now = t0 + i * DT
            shared.state = audio(now, phase=((i * DT) / BEAT_S) % 1.0)
            show._frame(shared.state, frame, now)
        return show

    def las_switch(show):
        """CH1 per laser per sent frame — the emission fact on the wire."""
        out = []
        for universe, data in show._link.sent:
            for las in show.lasers:
                if las.universe == universe:
                    out.append(data[las.addr - 1 + SWITCH])
        return out

    # (a) harness sanity: with busk defaults the rig is lit and emitting
    base = run_frames(mk())
    base_dim = sum(head_bytes(base._buffers, h)[h.DIMMER]
                   for h in base.heads)
    g.check(base_dim > 0, "busk-default baseline rendered dark (harness)")
    g.check(any(v != 0 for v in las_switch(base)),
            "busk-default baseline never emitted (harness)")

    # (a') identity: the busk defaults ARE the overlay disabled, byte-exact
    plain = run_frames(mk(), kill_overlay=True)
    g.check(base._link.sent == plain._link.sent,
            "the busk overlay is not inert at the frozen defaults - the "
            "wave-1 identity is broken")

    # (b) §1.8 MOVERS/LASERS dims reach the wire (the review's dead faders)
    show = run_frames(mk(dim_movers=0.0))
    g.check(all(head_bytes(show._buffers, h)[h.DIMMER] == 0
                for h in show.heads),
            "dim_movers=0 left a head lit - the MOVERS fader still does "
            "not reach finalize()")
    g.check(any(v != 0 for v in las_switch(show)),
            "dim_movers=0 gated the LASERS too (dims are per-surface)")
    show = run_frames(mk(dim_lasers=0.0))
    g.check(all(v == 0 for v in las_switch(show)),
            "dim_lasers=0 left CH1 up - the LASERS fader still does not "
            "reach set_gate()")
    g.check(sum(head_bytes(show._buffers, h)[h.DIMMER]
                for h in show.heads) > 0,
            "dim_lasers=0 darkened the movers (dims are per-surface)")
    show = run_frames(mk(dim_movers=0.5))
    half_dim = sum(head_bytes(show._buffers, h)[h.DIMMER]
                   for h in show.heads)
    g.check(0 < half_dim <= base_dim,
            "dim_movers=0.5 did not scale the head dimmers (%d vs %d)"
            % (half_dim, base_dim))

    # (c) §1.7 the pinned pose aims the heads under the program's intensity
    show = run_frames(mk(pose="wall"), seconds=3.0)
    from dmx.mover_programs import _wall
    n_heads = len(show.heads)
    for i, h in enumerate(show.heads):
        wp, wt = _wall(i, n_heads)
        exp = type(h)(name="x", universe=h.universe, addr=h.addr,
                      zone=h.zone)
        exp.set_pan(wp)
        exp.set_tilt(wt)
        want = wire_pt(list(exp.ch), exp)
        got = wire_pt(head_bytes(show._buffers, h), h)
        tol = 3 if not is_mid(h) else 2
        g.check(abs(got[0] - want[0]) <= tol and abs(got[1] - want[1]) <= tol,
                "pose=wall did not aim %s (wire %r want %r) - the POSE row "
                "still reaches no renderer" % (h.name, got, want))

    # (d) §1.3 held STROBE renders, obeys the budget and the RATE scale
    show = run_frames(mk(busk_hold=("strobe",)))
    g.check(all(head_bytes(show._buffers, h)[h.STROBE] > 0
                for h in show.heads),
            "a held STROBE renders nothing - the r1 pad is still dead")
    show = run_frames(mk(busk_hold=("strobe",), strobe_budget_left=0.0))
    g.check(all(head_bytes(show._buffers, h)[h.STROBE] == 0
                for h in show.heads),
            "a held STROBE ignored an exhausted room budget (it must stop "
            "exactly where the auto strobes stop)")
    show = run_frames(mk(busk_hold=("strobe",), strobe_rate=0.0))
    g.check(all(head_bytes(show._buffers, h)[h.STROBE] == 0
                for h in show.heads),
            "STROBE-RATE 0 did not zero the held strobe (§1.9)")

    # (e) BLINDER: all-white at full, still under the master/panic gates
    show = run_frames(mk(busk_hold=("blinder",)))
    g.check(all(head_bytes(show._buffers, h)[h.DIMMER] == 255
                for h in show.heads),
            "a held BLINDER did not drive every head to full")
    show = run_frames(mk(busk_hold=("blinder",), blackout=True))
    g.check(all(head_bytes(show._buffers, h)[h.DIMMER] == 0
                for h in show.heads),
            "BLINDER out-shouted PANIC - blackout must win outright")

    # (f) deviation #69 closure, laser side: a held STROBE-GATE gates CH1
    # over the cue's emission; a spent budget / zeroed rate renders the
    # cue's steady emission (never a gate the meter is not counting).
    import dmx.laser as _lz
    _lz.DUTY.reset()
    show = run_frames(mk(busk_hold=("strobe_gate",)), seconds=2.0,
                      t0=220000.0)
    sw = las_switch(show)
    g.check(any(v == 0 for v in sw) and any(v != 0 for v in sw),
            "a held STROBE-GATE did not gate the laser CH1 (the r7 pad is "
            "still the deviation-#69 neutral)")
    # (skip the cue's own 1-beat entry gap — v4.4 arrivals land dark)
    n_gap = 2 * (int(BEAT_S / DT) + 2)
    show = run_frames(mk(busk_hold=("strobe_gate",),
                         strobe_budget_left=0.0), seconds=2.0, t0=221000.0)
    g.check(all(v != 0 for v in las_switch(show)[n_gap:]),
            "STROBE-GATE kept gating on an exhausted room budget")
    show = run_frames(mk(busk_hold=("strobe_gate",), strobe_rate=0.0),
                      seconds=2.0, t0=222000.0)
    g.check(all(v != 0 for v in las_switch(show)[n_gap:]),
            "STROBE-RATE 0 did not neutralise the held STROBE-GATE")

    # (g) deviation #69 closure: the FAN WIPE one-shot (moment) flies over
    # whatever cue is cast — CH14 dives and returns inside its beat.
    _lz.DUTY.reset()
    _lz._MOVER_WATCH.clear()
    t0g = 223000.0
    show = run_frames(mk(moment="fan_wipe", moment_t0=t0g), seconds=1.5,
                      t0=t0g)
    ys = []
    for universe, data in show._link.sent:
        for las in show.lasers:
            if las.universe == universe and data[las.addr - 1 + SWITCH] > 0:
                ys.append(data[las.addr - 1 + POS_Y])
    # The flyover is authored as a FRACTION of the calibrated band
    # (_busk_flyover dives 0.32 of it), so the floor is a fraction too. A
    # fixed byte count silently encoded the 58-byte placeholder band: this
    # room's measured band is 12 steps, where the same gesture is 4 bytes
    # and is still the whole dive the fixture can make. What deviation #69
    # was about is that CH14 MOVES at all, not that it moves 12 bytes.
    ylo, yhi = y_band()
    fly_span = max(2, int(0.28 * (yhi - ylo)))
    g.check(ys and (max(ys) - min(ys)) >= fly_span,
            "the fan_wipe moment never flew (CH14 span %r of the %d-step "
            "band, floor %d) - the r3 pad is still the deviation-#69 neutral"
            % ((max(ys) - min(ys)) if ys else None, yhi - ylo, fly_span))
    _lz.DUTY.reset()


def run_suite(frames_per_combo: int) -> tuple:
    """Groups 1-8 against whatever patch cfg.DMX_MOVING_HEADS currently
    holds. Returns (groups, timeline_frames, sweep_frames)."""
    g1 = Group(1, "laser geometry + speed ceilings")
    g2 = Group(2, "laser emission gate (CH1)")
    g3 = Group(3, "movers: range, slew, blackout, panic")
    g4 = Group(4, "drop envelope + beat authority")
    g5 = Group(5, "coverage: every look x program x cue")
    g6 = Group(6, "phrase clock")
    g7 = Group(7, "wave-3 review regressions")
    g8 = Group(8, "motion realism (CHOREOGRAPHY 5)")

    sim = run_timeline(g1, g3, g4)
    show, director, shared = sim["show"], sim["director"], sim["shared"]

    group_1_laser_bands(g1, load_lasers())
    group_2_emission(g2, show, director, shared)
    group_2b_real_loop(g2)
    group_3_movers(g3, show, director, shared)
    group_4_drop(g4, sim)
    sweep_frames = group_5_coverage(g5, g1, g3, show, director, shared,
                                    frames_per_combo)
    group_6_phrase(g6)
    group_7_regressions(g7)
    group_8_motion(g8)

    errors = SINK.drain()
    g5.check(not errors, "production code logged %d error(s); first: %s"
             % (len(errors), errors[0] if errors else ""))

    return ([g1, g2, g3, g4, g5, g6, g7, g8],
            sim["audit"].frames, sweep_frames)


# ══════════════════════════════════════════════════════════════════════
# group 18 — v4.2 binary grammar, Director half (CHOREOGRAPHY 9.4/9.5/
# 9.6/9.7): the hit-variant ring rotates across drops, the opening-block
# rule rotates the deck on same-arc drops, and LED strobe seconds bill
# the room budget at LED_STROBE_WEIGHT — separately from the lamps.
# ══════════════════════════════════════════════════════════════════════
def group_18_v42(g: Group) -> None:
    bpm = 124.0
    beat_s = 60.0 / bpm
    bar_s = 4.0 * beat_s

    # (a) hit-variant ring: four planned drops wear >= 3 distinct hits
    # (the ring actually yields all four), one stable variant per drop,
    # and drop_hit sits at '' on every out-of-envelope frame.
    drops = [256, 384, 512, 640]
    sb, sp = v4_artifacts(bpm, drops, profile="dubstep_bass",
                          section_after=64, ceremony=1,
                          arcs=["wub", "chase", "wub", "chase"],
                          escalations=[0, 1, 1, 2], strobe_budget=14.0)
    shared = StubShared()
    d = Director(shared)
    d.set_night_arc(0.5)
    t0 = time.perf_counter() + 160000.0
    lock = V4Lock(sb, sp, t0, 256 * beat_s - 4.0 * bar_s)
    d.attach_songlock(lock)
    seconds = (4.0 + (640 - 256) / 4.0 + 16.0 + 10.0) * bar_s
    rows = v4_drive(d, shared, t0, seconds, bpm)
    seen: dict = {}
    off_env_bad = 0
    for r in rows:
        f = r["f"]
        hv = str(getattr(f, "drop_hit", ""))
        if f.drop_phase in ("hit", "burst"):
            if hv:
                seen.setdefault(f.drop_count, set()).add(hv)
        elif f.drop_phase == "none" and hv:
            off_env_bad += 1
    g.check(off_env_bad == 0,
            "drop_hit published on %d out-of-envelope frames (identity: "
            "the variant rides only a live envelope)" % off_env_bad)
    g.check(len(seen) >= 4,
            "only %d of 4 planned drops carried a hit variant" % len(seen))
    g.check(all(len(v) == 1 for v in seen.values()),
            "a drop's hit variant CHANGED mid-envelope: %r" % (seen,))
    distinct = {x for v in seen.values() for x in v}
    g.check(len(distinct) >= 3,
            "4 drops wore only %r - the 9.5 ring must show >= 3 distinct "
            "hits" % (sorted(distinct),))

    # (b) the opening-block rule: two consecutive drops FORCED onto the
    # same arc must publish different deck offsets (the second drop may
    # not open on the block family the first one opened on).
    sb, sp = v4_artifacts(bpm, [256, 384], profile="dubstep_bass",
                          section_after=64, ceremony=1,
                          arcs=["wub", "wub"], escalations=[1, 1],
                          strobe_budget=14.0)
    shared = StubShared()
    d = Director(shared)
    d.set_night_arc(0.5)
    t0 = time.perf_counter() + 165000.0
    lock = V4Lock(sb, sp, t0, 256 * beat_s - 4.0 * bar_s)
    d.attach_songlock(lock)
    rows = v4_drive(d, shared, t0, (4.0 + 32.0 + 16.0 + 10.0) * bar_s, bpm)
    offs: dict = {}
    for r in rows:
        f = r["f"]
        if f.drop_phase == "sustain" and getattr(f, "drop_arc", ""):
            offs.setdefault(f.drop_count,
                            set()).add(int(getattr(f, "drop_block_off", 0)))
    g.check(len(offs) >= 2, "the second same-arc drop never sustained "
                            "(%r)" % (sorted(offs),))
    g.check(all(len(v) == 1 for v in offs.values()),
            "drop_block_off changed mid-drop: %r" % (offs,))
    if len(offs) >= 2:
        vals = [next(iter(offs[k])) for k in sorted(offs)][:2]
        g.check(vals[0] != vals[1],
                "two consecutive drops on ONE arc published the same deck "
                "offset %r - the opening-block rule (9.5) is not enforced"
                % (vals,))

    # (c) LED strobe weight billing: the identical drop, run at weight
    # 0.0 vs 0.5, must deplete strobe_budget_left ~0.5 * (hit+burst)
    # faster — the ceiling's promoted wall bills the room budget at half
    # the lamp cost, in the ONE metering path (9.4).
    def run_weight(w: float) -> float:
        had = hasattr(cfg, "LED_STROBE_WEIGHT")
        saved = getattr(cfg, "LED_STROBE_WEIGHT", None)
        cfg.LED_STROBE_WEIGHT = w
        try:
            sbw, spw = v4_artifacts(bpm, [256], profile="big_room",
                                    section_after=32, ceremony=1,
                                    arcs=["strobe"], escalations=[1],
                                    strobe_budget=10.0)
            sh = StubShared()
            dw = Director(sh)
            dw.set_night_arc(0.5)
            tw = time.perf_counter() + 170000.0 + w * 3600.0
            dw.attach_songlock(V4Lock(sbw, spw, tw,
                                      256 * beat_s - 4.0 * bar_s))
            rws = v4_drive(dw, sh, tw, (4.0 + 8.0) * bar_s, bpm)
            slam = next((r["f"].last_drop_t for r in rws
                         if r["f"].drop_phase == "hit"), None)
            if slam is None:
                return float("nan")
            return next((float(getattr(r["f"], "strobe_budget_left", -1.0))
                         for r in rws if r["now"] >= slam + 3.0),
                        float("nan"))
        finally:
            if had:
                cfg.LED_STROBE_WEIGHT = saved
            else:
                try:
                    delattr(cfg, "LED_STROBE_WEIGHT")
                except AttributeError:
                    pass
    left0, left5 = run_weight(0.0), run_weight(0.5)
    g.check(left0 == left0 and left5 == left5,
            "weight-billing runs never slammed (left0=%r left5=%r)"
            % (left0, left5))
    if left0 == left0 and left5 == left5:
        delta = left0 - left5
        g.check(0.8 <= delta <= 1.8,
                "LED weight billing off: budget delta %.2f s between "
                "weight 0.0 and 0.5 across a ~2.6 s hit+burst (want "
                "~1.3 = 0.5 x the promoted-wall seconds)" % delta)


def group_19_two_band(g: Group) -> None:
    """CHOREOGRAPHY 8.6 — the TWO-BAND TILT MODEL, fuzzed on the real
    fixtures through the REAL frame body.

    The claim under test is structural, so it is tested structurally: not
    "the programs behave" but "nothing that reaches finalize() can light a
    beam in the forbidden region". The fuzz therefore crosses every mover
    program with every busk hold/pose AND with hostile RAW pokes written
    into the channel array after the program and busk layers have run and
    before finalize — the exact seam a stray scene, a bench script or a
    future program would come through.

      (a) ZERO lit frames with the output tilt in the derived forbidden
          region, on both fixture classes;
      (b) the transit is DARK in both directions — a head crossing between
          the bands carries no light until it has arrived;
      (c) in-zone frames obey the structural caps (dim <= MH_APRON_DIM_MAX,
          strobe 0, prism 0);
      (d) SHOW-BAND IDENTITY: with no apron gesture in the frame, arming
          the zone changes not one byte on the wire;
      (e) the eval's two new columns compute (the smoke half of the
          twice-deferred scoreboard work).
    """
    import dmx.fixtures as fx
    dmx_show.ArtNetLink = FakeLink

    cap = int(float(getattr(cfg, "MH_APRON_DIM_MAX", 0.4)) * 255) + 1
    transit = fx.transit_s()

    def band_of(head, raw) -> str:
        if len(head.ch) == 11:
            return fx.tilt_band(raw[0] / 255.0, raw[1] / 255.0, mid=True)
        return fx.tilt_band(read16(raw, PAN_CH) / 65535.0,
                            read16(raw, TILT_CH) / 65535.0)

    # The hostile pokes, in RAW fractions: the gap itself, apron depth with
    # the pan OUTSIDE the recorded slice, past the strip's far edge — each
    # with the dimmer, strobe and prism jammed wide open. None of these can
    # be authored through set_tilt(); all of them can be poked.
    POKES = [(0.50, 0.20), (0.65, 0.35), (0.65, 0.39), (0.90, 0.50),
             (0.20, 0.55), (0.65, 0.85), (0.65, 1.00)]

    def run_frames(frame, seconds, *, poke=None, t0=300000.0):
        """The real DMXShow frame body, with an optional hostile poke
        installed between render and finalize. Returns per-frame
        (head, wire bytes) rows."""
        shared = StubShared(audio(t0, phase=0.25))
        show = DMXShow(shared, director=StubDirector(frame))
        rows = []

        def spy_for(head):
            real = type(head).finalize.__get__(head)

            def spy(*a, **kw):
                if poke is not None:
                    pf, tf = poke
                    head.set_pan_raw(pf)
                    head.set_tilt_raw(tf)
                    head.set_dimmer(1.0)
                    head.ch[head.STROBE] = 255
                    head.ch[head.PRISM] = 255
                    head.snap = True
                return real(*a, **kw)
            return spy

        for h in show.heads:
            h.finalize = spy_for(h)
        try:
            for i in range(int(seconds / DT)):
                now = t0 + i * DT
                shared.state = audio(now, phase=((i * DT) / BEAT_S) % 1.0)
                show._frame(shared.state, frame, now)
                rows.append([(h, head_bytes(show._buffers, h))
                             for h in show.heads])
        finally:
            for h in show.heads:
                del h.finalize
        return show, rows

    def mk(**kw):
        base = dict(mode="auto", blackout=False, grand_master=1.0,
                    laser_armed=True, mover_program="drift",
                    laser_cue="sky_fan", beat_reliable=True, bpm=BPM,
                    energy=0.7, loud=0.7, look="peak",
                    palette=palettes.DEFAULT_PALETTE)
        base.update(kw)
        return ShowFrame(**base)

    def audit(rows, where: str, seen: dict) -> None:
        """The structural claims, over one run's wire rows."""
        # name -> [band, frame index of the last band CHANGE]. The initial
        # -10**6 is "no crossing yet": a fixture's first frame adopts
        # wherever it points and owes no transit.
        state = {}
        for k, row in enumerate(rows):
            for h, raw in row:
                band = band_of(h, raw)
                dim, strobe = raw[h.DIMMER], raw[h.STROBE]
                lit = bool(dim or strobe)
                seen[band] = seen.get(band, 0) + 1
                if band == "gap" and lit:
                    seen["gap_lit"] += 1
                    seen.setdefault("gap_where", []).append(
                        (where, h.name, k, dim, strobe))
                elif band == "apron" and (dim > cap or strobe
                                          or raw[h.PRISM]):
                    seen.setdefault("cap_where", []).append(
                        (where, h.name, k, dim, strobe, raw[h.PRISM]))
                st = state.get(h.name)
                if st is None:
                    state[h.name] = [band, -10 ** 6]
                elif st[0] != band:
                    st[0], st[1] = band, k
                    if lit:
                        seen.setdefault("cross_where", []).append(
                            (where, h.name, k, band, dim, strobe))
                elif (k - st[1]) * DT < transit and lit:
                    # inside the dark hold a crossing owes
                    seen.setdefault("hold_where", []).append(
                        (where, h.name, k, round((k - st[1]) * DT, 3), dim))

    seen = {"gap_lit": 0}
    # (a)+(b)+(c) the cross product: every program, the busk holds and
    # poses that aim, and the hostile pokes — including one pass with NO
    # poke at all, so the programs' own apron gestures are audited too.
    holds = [(), ("apron",), ("canopy",), ("sweep_l",), ("blinder",),
             ("strobe",), ("apron", "strobe")]
    poses = ["", "apron", "wall", "fan"]
    progs = sorted(MOVER_PROGRAMS)
    for i, name in enumerate(progs):
        hold = holds[i % len(holds)]
        pose = poses[i % len(poses)]
        poke = POKES[i % len(POKES)]
        for pk in (None, poke):
            _s, rows = run_frames(
                mk(mover_program=name, mover_override=name,
                   busk_hold=hold, pose=pose,
                   moment="crowd_dip", moment_t0=300000.0,
                   moment_until=300000.0 + 2.0,
                   drop_phase="hit", drop_env=1.0, drop_hit="down",
                   last_drop_t=300000.0, drop_count=2),
                1.6, poke=pk)
            audit(rows, "%s/%s/%s/%s" % (name, hold, pose, pk), seen)
    g.check(seen["gap_lit"] == 0,
            "%d LIT head-frame(s) with the beam in the forbidden region, "
            "e.g. %r - this is the one thing the two-band model exists to "
            "make impossible"
            % (seen["gap_lit"], seen.get("gap_where", [])[:3]))
    g.check(not seen.get("cap_where"),
            "%d in-zone head-frame(s) escaped the structural caps: %r"
            % (len(seen.get("cap_where", [])), seen.get("cap_where", [])[:3]))
    g.check(not seen.get("cross_where"),
            "%d band crossing(s) carried light: %r - the transit across the "
            "crowd's faces has to be dark in BOTH directions"
            % (len(seen.get("cross_where", [])),
               seen.get("cross_where", [])[:3]))
    g.check(not seen.get("hold_where"),
            "%d frame(s) relit inside the %.2f s dark transit: %r - the head "
            "is still swinging there"
            % (len(seen.get("hold_where", [])), transit,
               seen.get("hold_where", [])[:3]))
    g.check(seen.get("gap", 0) > 0,
            "the fuzz never put a beam in the forbidden region at all - the "
            "hostile pokes are not reaching finalize()")
    g.check(seen.get("apron", 0) > 0,
            "the fuzz never reached the apron strip - the deployment half "
            "of this group is measuring nothing")

    # The busk APRON hold is the one operator-driven door onto the strip
    # (BUSKING §1.3/1.7). It has to reach the RECORDED zone — a held pad
    # that quietly aims at the show band would look like a working feature
    # and light nothing the operator asked for — and it stays booth-only.
    _s, rows = run_frames(mk(busk_hold=("apron",), laser_armed=False), 1.2)
    busk = {}
    for row in rows:
        for h, raw in row:
            busk.setdefault(band_of(h, raw), set()).add(h.name)
    g.check(any(len(h.ch) == 12 for h in _s.heads)
            and busk.get("apron"),
            "the busk APRON hold never put a booth head on the strip")
    g.check(not any(n.startswith("mid") for n in busk.get("apron", ())),
            "the busk APRON hold aimed the MIDDLE line at the booth-front "
            "strip: %r" % (sorted(busk.get("apron", ())),))

    # Both head types, on geometry each line actually owns: the middle line
    # has no apron, so its legal band is its own calibrated window. Config
    # may NARROW that window, so narrow it and re-poke — on the shipped
    # uncalibrated 0..1 there is nothing to forbid and nothing to prove.
    mid_saved = (getattr(cfg, "MID_TILT_MIN", 0.0),
                 getattr(cfg, "MID_TILT_MAX", 1.0))
    try:
        cfg.MID_TILT_MIN, cfg.MID_TILT_MAX = 0.30, 0.70
        mid_seen = {"gap_lit": 0}
        for poke in POKES:
            _s, rows = run_frames(mk(mover_program="drift",
                                     mover_override="drift"),
                                  0.6, poke=poke)
            audit([[(h, raw) for h, raw in row if len(h.ch) == 11]
                   for row in rows], "mid/%r" % (poke,), mid_seen)
        g.check(mid_seen["gap_lit"] == 0,
                "%d LIT middle-head frame(s) outside the line's own "
                "calibrated tilt window: %r"
                % (mid_seen["gap_lit"], mid_seen.get("gap_where", [])[:3]))
        g.check(mid_seen.get("gap", 0) > 0,
                "the middle-head fuzz never left the narrowed window - the "
                "second fixture class is not being audited")
    finally:
        cfg.MID_TILT_MIN, cfg.MID_TILT_MAX = mid_saved

    # (d) SHOW-BAND IDENTITY: no apron gesture in the frame, so arming the
    # zone may not change one byte. This is the promise that the model is
    # additive — the whole non-apron show is untouched.
    plain = mk(mover_program="line_wave", mover_override="line_wave")
    armed, _r = run_frames(plain, 2.0)
    saved = getattr(cfg, "MH_APRON_AVAILABLE", False)
    try:
        cfg.MH_APRON_AVAILABLE = False
        off, _r2 = run_frames(plain, 2.0)
    finally:
        cfg.MH_APRON_AVAILABLE = saved
    g.check(armed._link.sent == off._link.sent,
            "arming the apron changed the wire on a frame with no apron "
            "gesture - the show band is supposed to be byte-identical")

    # (e) the eval's twice-deferred columns compute off a wire log.
    import eval_show
    occ = eval_show.laser_occupancy({
        "laser_lit": {"sky_fan": 30, "beat_step": 10},
        "laser_lit_total": 40, "laser_armed_ticks": 50,
    })
    g.check(occ["top_cue"] == "sky_fan" and abs(occ["top_pct"] - 75.0) < 1e-6,
            "laser cue-share column is wrong: %r" % (occ,))
    g.check(abs(occ["duty_pct"] - 80.0) < 1e-6,
            "laser gesture-duty column is wrong: %r" % (occ,))
    empty = eval_show.laser_occupancy({})
    g.check(empty["top_cue"] is None and empty["duty_pct"] is None,
            "a run with no laser capture must report nothing, not 0: %r"
            % (empty,))


def main() -> int:
    t_start = time.perf_counter()
    frames_per_combo = int(os.environ.get("SHOW_SIM_FRAMES", "200"))

    full_patch = list(cfg.DMX_MOVING_HEADS)
    booth_patch = [row for row in full_patch if str(row[3]) == "booth"]

    # ── Pass 1: the live 12-head patch (booth 8 + floor 4), groups 1-9 ────
    groups12, tl12, sweep12 = run_suite(frames_per_combo)
    g9 = Group(9, "second line: floor voice + 11-ch hazards (CHOREOGRAPHY 6)")
    if any(len(row) > 4 and str(row[4]) == "mid11" for row in full_patch):
        group_9_floor(g9)
    else:
        g9.check(False, "config.py no longer patches any mid11 head - group 9 "
                        "needs the 12-head patch")
    errors = SINK.drain()
    g9.check(not errors, "production code logged %d error(s) during group 9; "
                         "first: %s" % (len(errors),
                                        errors[0] if errors else ""))

    # ── Pass 2: the booth-only 8-head patch. Every floor layer must no-op
    # cleanly and every group must hold the same numbers it always did — an
    # unpatched middle line is a supported rig, not a degraded one. ─────────
    cfg.DMX_MOVING_HEADS = booth_patch
    try:
        groups8, tl8, sweep8 = run_suite(frames_per_combo)
    finally:
        cfg.DMX_MOVING_HEADS = full_patch

    # ── Pass 3: the layers that have no DMX patch at all (SONGBRAIN 8).
    # The timeline state machine and the LED ceiling are patch-independent,
    # so they run once — but they run HERE, because this is the script that
    # runs before every gig and a regression home nobody visits is not one.
    g10 = Group(10, "timeline: ceremony state machine (SONGBRAIN 3)")
    group_10_timeline(g10)
    g11 = Group(11, "ceiling realism (R6: hull, depth, fps, 10 Hz, no black)")
    group_11_ceiling(g11)
    errors = SINK.drain()
    g11.check(not errors, "production code logged %d error(s) during groups "
                          "10-11; first: %s"
                          % (len(errors), errors[0] if errors else ""))

    # ── Pass 4: the v4 groups (CHOREOGRAPHY 8.7). Group 13 owns the drop-arc
    # block clock end to end and hands its rendered captures to group 14's
    # one-fast-voice audit; group 15 sweeps the laser extent rule. All three
    # run on the live 12-head patch. ───────────────────────────────────────
    g13 = Group(13, "v4 drop arcs: block clock, budget, identity, BIG DROP "
                    "(CHOREOGRAPHY 8.3/8.7)")
    v4_caps = None
    try:
        v4_caps = group_13_droparc(g13)
    except Exception as e:                                    # noqa: BLE001
        g13.check(False, "group 13 raised %r" % e)
    errors = SINK.drain()
    g13.check(not errors, "production code logged %d error(s) during group "
                          "13; first: %s"
                          % (len(errors), errors[0] if errors else ""))
    g14 = Group(14, "v4 one fast voice (CHOREOGRAPHY 8.5)")
    try:
        group_14_one_fast_voice(g14, v4_caps)
    except Exception as e:                                    # noqa: BLE001
        g14.check(False, "group 14 raised %r" % e)
    g15 = Group(15, "v4 laser extent rule + rotation/draw bands "
                    "(CHOREOGRAPHY 8.5/RB)")
    try:
        group_15_extent(g15)
    except Exception as e:                                    # noqa: BLE001
        g15.check(False, "group 15 raised %r" % e)
    errors = SINK.drain()
    g15.check(not errors, "production code logged %d error(s) during groups "
                          "14-15; first: %s"
                          % (len(errors), errors[0] if errors else ""))
    g16 = Group(16, "v4 laser moments: extent math, whip vs snaps, hero "
                    "duty, cues x arcs (CHOREOGRAPHY 8.5/RB)")
    try:
        group_16_laser_moments(g16)
    except Exception as e:                                    # noqa: BLE001
        g16.check(False, "group 16 raised %r" % e)
    errors = SINK.drain()
    g16.check(not errors, "production code logged %d error(s) during group "
                          "16; first: %s"
                          % (len(errors), errors[0] if errors else ""))
    g17 = Group(17, "v4 busk render half: dims/pose/holds reach the wire "
                    "(BUSKING §1.3/1.7/1.8/1.9)")
    try:
        group_17_busk_render(g17)
    except Exception as e:                                    # noqa: BLE001
        g17.check(False, "group 17 raised %r" % e)
    errors = SINK.drain()
    g17.check(not errors, "production code logged %d error(s) during group "
                          "17; first: %s"
                          % (len(errors), errors[0] if errors else ""))
    g18 = Group(18, "v4.2 binary grammar: hit ring, opening-block rule, "
                    "LED strobe weight (CHOREOGRAPHY 9.4/9.5/9.7)")
    try:
        group_18_v42(g18)
    except Exception as e:                                    # noqa: BLE001
        g18.check(False, "group 18 raised %r" % e)
    errors = SINK.drain()
    g18.check(not errors, "production code logged %d error(s) during group "
                          "18; first: %s"
                          % (len(errors), errors[0] if errors else ""))
    g19 = Group(19, "v4.4 two-band tilt model: forbidden region dark, "
                    "transits dark, caps bind, show band identical (8.6)")
    try:
        group_19_two_band(g19)
    except Exception as e:                                    # noqa: BLE001
        g19.check(False, "group 19 raised %r" % e)
    errors = SINK.drain()
    g19.check(not errors, "production code logged %d error(s) during group "
                          "19; first: %s"
                          % (len(errors), errors[0] if errors else ""))

    # Group 12 deliberately INJECTS faults, so it runs last and drains the
    # error sink itself — its expected output is exactly the errors every
    # other group treats as failure.
    g12 = Group(12, "fault containment, thread liveness, flight recorder")
    group_12_faults(g12)

    print("")
    ok = True
    for g in groups12:
        ok = g.report("12-head patch") and ok
    ok = g9.report("12-head patch") and ok
    for g in groups8:
        ok = g.report("8-head patch") and ok
    ok = g10.report("patch-independent") and ok
    ok = g11.report("patch-independent") and ok
    ok = g13.report("12-head patch") and ok
    ok = g14.report("12-head patch") and ok
    ok = g15.report("patch-independent") and ok
    ok = g16.report("patch-independent") and ok
    ok = g17.report("12-head patch") and ok
    ok = g18.report("patch-independent") and ok
    ok = g19.report("12-head patch") and ok
    ok = g12.report("patch-independent") and ok
    print("")
    print("12-head: timeline %d, sweep %d | 8-head: timeline %d, sweep %d "
          "(%d per combination), wall %.2f s"
          % (tl12, sweep12, tl8, sweep8, frames_per_combo,
             time.perf_counter() - t_start))
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
