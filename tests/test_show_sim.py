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
synthetic clock, and DMXShow's frame is stepped through its own methods in the
mandated order (reset_defaults -> set_gate -> render_cue -> blit for lasers,
render -> finalize -> blit for heads). One short bounded run of the real
DMXShow.run() loop is included as well, so the wiring of the real loop is
covered and not only the pieces.

Six assertion groups, one PASS/FAIL line each, non-zero exit on any FAIL.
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
from dmx.fixtures import load_moving_heads, zones_of              # noqa: E402
from dmx.laser import (CUE_ORDER, LASER_CUES, ZQ03251Laser,       # noqa: E402
                       load_lasers, render_cue)
from dmx.mover_programs import MOVER_PROGRAMS, PROGRAM_ORDER      # noqa: E402
from dmx.scenes import SCENES                                     # noqa: E402
from dmx.show import DMXShow, ShowContext, _drop_window           # noqa: E402
from show import palettes                                         # noqa: E402
from show.director import LOOK_ORDER, Director, ShowFrame         # noqa: E402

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
    buf = buffers[head.universe]
    return list(buf[head.addr - 1:head.addr - 1 + cfg.MH_CHANNELS])


def read16(raw: list, coarse: int) -> int:
    return (raw[coarse] << 8) | raw[coarse + 1]


PAN_CH = 2 if cfg.MH_PAN_TILT_SWAP else 0
TILT_CH = 0 if cfg.MH_PAN_TILT_SWAP else 2
DIMMER_CH = 5
POS_Y, XFLIP, SWITCH = 13, 10, 0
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
    """Exactly DMXShow.run()'s body for one frame, driven from an injected
    clock. Returns what the audits need, including each head's `snap` read
    BEFORE finalize (finalize clears it)."""
    show._update_triggers(state, frame, now)
    master = float(frame.grand_master) if frame is not None else 1.0
    blackout = bool(frame.blackout) if frame is not None else False
    armed = bool(frame.laser_armed) if frame is not None else False

    with show._lock:
        scene, scene_name = show._scene, show._scene_name
    inst, name, manual_look = show._resolve_mover(frame, scene, scene_name)
    show._select_mover(inst, name)
    active = inst
    if manual_look and not blackout and show._ctx.drop_age < _drop_window():
        active = show._drop_overlay
    cue = show._select_cue(show._resolve_cue(frame))

    for h in show.heads:
        h.reset_defaults()
    for las in show.lasers:
        las.reset_defaults()
        las.set_gate(armed, blackout, master)       # MANDATORY every frame

    err = None
    if active is not None:
        try:
            active.render(show._ctx)
        except Exception as e:                       # noqa: BLE001
            err = "mover %r render raised: %r" % (name, e)
    if cue is not None:
        render_cue(cue, show._ctx)                   # a raising cue renders DARK

    snaps = [h.snap for h in show.heads]             # read BEFORE finalize
    dt = show._ctx.dt
    for h in show.heads:
        h.finalize(dt, master=master, blackout=blackout)
        h.blit(show._buffers)
    for las in show.lasers:
        las.blit(show._buffers)                      # final safety gate
    return {"snaps": snaps, "dt": dt, "mover": name, "cue": show._active_cue_name,
            "master": master, "blackout": blackout, "armed": armed, "err": err}


def slew_budget(dt: float, lo: float, hi: float) -> float:
    """The same budget MovingHead.finalize() grants itself, in raw 16-bit
    units, so the audit measures the clamp and not a re-derivation of it."""
    span = abs(float(hi) - float(lo))
    arc = (span if span > 1e-6 else 1.0) * 65535.0
    return max(0.0, min(0.25, dt)) * float(getattr(cfg, "MH_MAX_SLEW_PER_S", 1.4)) * arc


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
        budget_pan = slew_budget(dt, cfg.MH_PAN_MIN, cfg.MH_PAN_MAX) + 1.0
        budget_tilt = slew_budget(dt, cfg.MH_TILT_MIN, cfg.MH_TILT_MAX) + 1.0
        for i, h in enumerate(heads):
            raw = head_bytes(buffers, h)
            bad = [c for c in raw if not 0 <= c <= 255]
            self.gm.check(not bad, "%s %s byte out of range: %r" % (where, h.name, bad))
            if blackout:
                self.gm.check(raw[DIMMER_CH] == 0,
                              "%s %s dimmer=%d under blackout"
                              % (where, h.name, raw[DIMMER_CH]))
            pan, tilt = read16(raw, PAN_CH), read16(raw, TILT_CH)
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
        rows.append((now, frame, info))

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
        if head_bytes(show._buffers, h)[DIMMER_CH] > 0:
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
        g.check(raw[DIMMER_CH] == 0,
                "panic: %s dimmer=%d one frame later" % (h.name, raw[DIMMER_CH]))
        g.check(raw[6] == 0, "panic: %s still strobing" % h.name)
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
        levels[master] = [head_bytes(show._buffers, h)[DIMMER_CH] for h in show.heads]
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
    phases = [(now, f.drop_phase, f.drop_env, f.look) for now, f, _ in rows]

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
    tail_i = next((i for i, p in enumerate(phases) if p[1] == "tail"), None)
    if tail_i is not None:
        g.check(phases[tail_i][3] == "afterglow",
                "look was %r in the tail, expected 'afterglow'" % phases[tail_i][3])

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
def main() -> int:
    t_start = time.perf_counter()
    frames_per_combo = int(os.environ.get("SHOW_SIM_FRAMES", "200"))

    g1 = Group(1, "laser geometry + speed ceilings")
    g2 = Group(2, "laser emission gate (CH1)")
    g3 = Group(3, "movers: range, slew, blackout, panic")
    g4 = Group(4, "drop envelope + beat authority")
    g5 = Group(5, "coverage: every look x program x cue")
    g6 = Group(6, "phrase clock")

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

    errors = SINK.drain()
    g5.check(not errors, "production code logged %d error(s); first: %s"
             % (len(errors), errors[0] if errors else ""))

    print("")
    ok = True
    for g in (g1, g2, g3, g4, g5, g6):
        ok = g.report() and ok
    print("")
    print("timeline frames: %d, sweep frames: %d (%d per combination), wall %.2f s"
          % (sim["audit"].frames, sweep_frames, frames_per_combo,
             time.perf_counter() - t_start))
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
