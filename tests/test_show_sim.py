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

Twelve assertion groups, one PASS/FAIL line each, non-zero exit on any FAIL.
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

import logging
import os
import sys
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
                           STRUCT_EXIT_MIN_S, Director, ShowFrame)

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
    n_err = len(SINK.records)

    def spy_for(i, head):
        real = type(head).finalize.__get__(head)     # bound, class-level

        def spy(*a, **kw):
            snaps[i] = head.snap                     # read BEFORE finalize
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
    return {"snaps": snaps, "dt": show._ctx.dt,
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
    g.check(seq == ["hit", "burst", "tail", "none"],
            "drop phase sequence was %r, expected hit->burst->tail->none" % (seq,))

    env = [p[2] for p in phases[first_hit:]]
    breaks = [i for i in range(1, len(env)) if env[i] > env[i - 1] + 1e-9]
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
    front = zones.get("booth") or heads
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
    import tempfile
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
    finally:
        sup.stop()
    SINK.drain()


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
