"""
tests/test_laser_authored.py — T1 LASER ENGINE checks (RL-BRIEF section 4.4).

Plain stdlib script, same doctrine as test_show_sim.py / test_surfaces_v3.py:
no pytest, no rig, no sockets. It drives the REAL ZQ03251Laser fixture and
the REAL `authored` cue and reads the bytes out of a universe buffer, because
the diagnosis's headline failure was a vocabulary that validated and then
rendered nothing.

  1. G1 — the CH1 edge ceiling is STRUCTURAL. Per-frame on() toggling, the
     path the envelope names as gap G1, cannot exceed 10 Hz on any route,
     and darkness is never delayed.
  2. G2 — blit() band-clamps CH12/CH13 and holds CH4/CH6/CH9 out of their
     banned bands, the way it already did CH11/CH14.
  3. gate_pulse — the 2-frame floor, the burst ceiling, the rate limit, and
     a refused grant that DEGRADES to a size stab and is counted.
  4. ROOM SPACE — "left beam at x=0.3" lands at x=0.3 in the room on both
     units, and every symmetry mode derives the pair the way §2.6 says.
  5. RENDERS BYTES — every gesture kind and every lane kind moves at least
     one byte on the wire. Root cause #3, closed.
  6. EXTENT — the rule is recomputed every frame through an angle sweep and
     is never violated; size_for_worst_dev stops the fan pumping.
  7. THE BENCH GATE — unverified bytes are refused with a NAMED reason, and
     unlocking one is a data edit (config), never a code change.
  8. THE PIN — what "lasers at 100 %" means, asserted field by field.
  9. THE LEAD — the sampling term of LASER_SCHEDULE_LEAD_S, re-measured.
 10. SCHEDULE SEMANTICS — seek, canon, freeze, solo, pair isolation, and the
     validator's errors.
 11. LEGACY — the 15 registry cues still render, and the authored cue is
     dark and inert when no schedule is on the frame.
 12. LEGACY BYTE IDENTITY — the ceiling never clips a shipped cue.
 13. INTEROP — the show loader's own schedule object renders through
     the same path, byte for byte (the T1/T2 seam).
 14. FUZZ — 100k+ frames of random writes on every channel: zero frames
     violate any hard limit, zero CH1 edges above 10 Hz in any 1 s window.
 16. THE FAN BOUNCE (G13) - the show loader expands it, adapt_producer
     translates it and the authored cue renders it: every step of a 24-byte
     CH14 band reaches the wire, CH8 holds still under a flat statement,
     and a per-unit bounce is room space even under `crossed`.

Run:  .venv\\Scripts\\python.exe tests\\test_laser_authored.py
"""
from __future__ import annotations

import io
import json
import os
import random
import sys
import tempfile
import time
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg                                              # noqa: E402

import dmx.laser as lz                                            # noqa: E402
import dmx.laser_authored as la                                   # noqa: E402
from dmx.laser import (CUE_ORDER, LASER_CUES, ZQ03251Laser,       # noqa: E402
                       extent_apply, render_cue)

BPM = 90.0
BEAT_S = 60.0 / BPM
DT = 0.025
BASE_T = 70000.0

SWITCH, COLOR, FLOW, GROUP = 0, 1, 2, 3
PATTERN, DYN, DYN_SPEED, SIZE = 4, 5, 6, 7
SCALE, ROTATE, XFLIP, YFLIP = 8, 9, 10, 11
POS_X, POS_Y, WAVE, DRAW = 12, 13, 14, 15
SPEED_CHANNELS = (FLOW, DYN_SPEED, SCALE, ROTATE, POS_X, WAVE)
SPEED_CEILING = 220
ON = ZQ03251Laser.ON_VALUE


class Group:
    def __init__(self, num: int, title: str) -> None:
        self.num, self.title = num, title
        self.fails: list = []
        self.checks = 0

    def check(self, cond, msg: str) -> bool:
        self.checks += 1
        if not cond:
            self.fails.append(msg)
        return bool(cond)

    def report(self) -> bool:
        tag = "PASS" if not self.fails else "FAIL"
        print("%s  group %d: %s (%d checks)" % (tag, self.num, self.title,
                                                self.checks))
        for m in self.fails[:6]:
            print("        %s" % m)
        if len(self.fails) > 6:
            print("        ... and %d more" % (len(self.fails) - 6))
        return not self.fails


# ── Harness ───────────────────────────────────────────────────────────
def y_band():
    lo = max(0, min(127, int(getattr(cfg, "LASER_Y_MIN", 70))))
    hi = max(0, min(127, int(getattr(cfg, "LASER_Y_MAX", 127))))
    return (hi, lo) if hi < lo else (lo, hi)


def xflip_band():
    lo = max(0, min(127, int(getattr(cfg, "LASER_XFLIP_MIN", 0))))
    hi = max(0, min(127, int(getattr(cfg, "LASER_XFLIP_MAX", 0))))
    return (hi, lo) if hi < lo else (lo, hi)


def mk_lasers():
    """The real patch: laser_l plain, laser_r MIRRORED."""
    return [ZQ03251Laser(name="laser_l", universe=0, addr=450, mirror=False),
            ZQ03251Laser(name="laser_r", universe=0, addr=470, mirror=True)]


class Ctx:
    def __init__(self, lasers) -> None:
        self.lasers = lasers
        self.heads = []
        self.state = None
        self.show = None
        self.now = BASE_T
        self.dt = DT

    def zone(self, name):
        return []

    def front(self):
        return []

    def floor(self):
        return []


def frame(pos, sched=None, **kw):
    """A ShowFrame stand-in carrying the two fields the authored cue reads
    plus every field the base LaserCue touches."""
    d = dict(song_pos_s=pos, laser_schedule=sched, laser_armed=True,
             grand_master=1.0, blackout=False, dim_lasers=1.0, bpm=BPM,
             beat_reliable=True, beat_count=0, pulse_count=0, phrase_count=0,
             beat_phase=0.0, next_beat_t=0.0, beat_lead_ok=False,
             palette="", moment="", moment_t0=0.0, strobe_budget_left=-1.0,
             strobe_rate=1.0, song_id="song", mode="auto", laser_override="",
             profile="default", energy=0.6, look="peak", section="steady",
             drop_phase="none", drop_env=0.0, wub=0.0, timeline_conf=0.0,
             bars_to_drop=-1.0, drop_ceremony=0, drop_arc="", drop_block=-1,
             drop_fill=0.0, drop_escalation=0, drop_count=0, last_drop_t=0.0)
    d.update(kw)
    return SimpleNamespace(**d)


def las_bytes(buf, las):
    return list(buf[las.universe][las.addr - 1:las.addr - 1 + 16])


def run_schedule(sched, seconds, lasers=None, cue=None, armed=True,
                 t0=0.0, frame_kw=None, dt=DT):
    """Drive the authored cue over a synthetic song and return the per-frame
    wire bytes: [(pos, [L16], [R16]), ...]."""
    lasers = lasers or mk_lasers()
    ctx = Ctx(lasers)
    cue = cue or LASER_CUES["authored"]()
    kw = dict(frame_kw or {})
    ctx.show = frame(t0, sched, **kw)
    ctx.now = BASE_T + t0
    cue.enter(ctx)
    buf = {0: bytearray(512)}
    out = []
    n = int(round(seconds / dt))
    for i in range(n):
        pos = t0 + i * dt
        ctx.now = BASE_T + pos
        ctx.dt = dt
        ctx.show = frame(pos, sched, **kw)
        for las in lasers:
            las.reset_defaults()
            las.set_gate(armed, False, 1.0)
        render_cue(cue, ctx)
        for las in lasers:
            las.blit(buf)
        out.append((pos, las_bytes(buf, lasers[0]), las_bytes(buf, lasers[1])))
    return out, cue, lasers


def max_edges_per_s(ts, window=1.0):
    if not ts:
        return 0
    worst = 0
    for i, t0 in enumerate(ts):
        n = 0
        for t in ts[i:]:
            if t - t0 < window - 1e-9:
                n += 1
            else:
                break
        worst = max(worst, n)
    return worst


def sched(steps, **hdr):
    d = {"version": 1, "beat_s": BEAT_S, "steps": steps,
         "palette": {"c1": "red", "c2": "pink"}}
    d.update(hdr)
    return d


def state(t, **params):
    unit = params.pop("unit", "both")
    return {"t_s": t, "kind": "state", "unit": unit, "params": params}


def gest(t, kind, **params):
    unit = params.pop("unit", "both")
    return {"t_s": t, "kind": "gesture", "gesture": kind, "unit": unit,
            "params": params}


LIT = dict(lit=True, pattern="fan", color="c1", size=0.6, x=0.25, y=0.65,
           angle=0.0, symmetry="mirror")


# ── CALIBRATION FIXTURES ──────────────────────────────────────────────
# Two of these groups assert the RL-fixture-envelope's WORKED EXAMPLES —
# "a spinning fan at y 0.40 size 0.90 renders 0.80", "the cone is refused
# until the bench says otherwise". Those numbers are a property of the
# ENGINE against the calibration they were computed for, not of whatever
# room config.py happens to describe today. Read against a live config
# they measure the room instead of the arithmetic, and the day the user
# ran the real bench they broke — which is exactly backwards: the room
# changed, the engine did not.
#
# So each group states the calibration it is written against and restores
# whatever was there. `group_15_live_calibration` then runs the
# INVARIANTS (not the worked examples) against the real config, so a
# real-room calibration is exercised on every run too.
ENVELOPE_CALIB = {
    # The shipped placeholders, i.e. the numbers §8.5 and P8's worked
    # examples were computed against: a 58-byte Y band, 0 = down, and the
    # conservative proportional table (half-span 0.50 at vertical).
    "LASER_Y_MIN": 70,
    "LASER_Y_MAX": 127,
    "LASER_Y_INVERT": False,
    "LASER_EXTENT_RULE": [(0.15, 0.05), (0.35, 0.25), (0.65, 0.40),
                          (1.01, 0.50)],
    "LASER_EXTENT_MIN_SIZE": 0.08,
    # The pre-bench tag sheet: every *_verified flag False, because §0's
    # whole point is that the bench session had never been run.
    "LASER_PATTERN_TAGS": {
        "circle_sel": 0.28, "circle_verified": False,
        "geo:71": "circle guess - rotation-invariant, extent-safe",
        "draw_manual_lo": 2, "draw_manual_hi": 63, "draw_verified": False,
        "yflip_clean": True, "yflip_verified": False,
        "whip_x_lo": 0.15, "whip_x_hi": 0.85,
        "seg16_color": 186, "seg32_color": 232, "seg_verified": False,
        "dot_grid_sel": 0.20, "dot_scatter_sel": 0.20, "dots_verified": False,
    },
    "LASER_BENCH_VERIFIED": {},
    "LASER_X_TRAVEL_MAX_SPAN_PER_BEAT": 0.4,
}
_MISSING = object()


class calibration:
    """Swap the laser calibration for the duration of a `with` block.

    Everything the extent rule and the bench gate read lives in config and
    is read through `_cfg` on every call, so patching the module is enough
    — with ONE exception: dmx.laser_authored caches the bench TABLE by
    (path, mtime). The cache is cleared on the way in and on the way out,
    so a fixture that repoints LASER_BENCH_TABLE cannot leak into the next
    group and the next group cannot inherit a stale table.
    """

    def __init__(self, **values) -> None:
        self.values = values
        self.old: dict = {}

    def __enter__(self):
        for k, v in self.values.items():
            self.old[k] = getattr(cfg, k, _MISSING)
            setattr(cfg, k, v)
        la._BENCH_CACHE.update(path=None, mtime=None, data=None)
        return self

    def __exit__(self, *_exc):
        for k, v in self.old.items():
            if v is _MISSING:
                try:
                    delattr(cfg, k)
                except AttributeError:
                    pass
            else:
                setattr(cfg, k, v)
        la._BENCH_CACHE.update(path=None, mtime=None, data=None)
        return False


# ══════════════════════════════════════════════════════════════════════
def group_1_g1_edge_ceiling(g: Group) -> None:
    """G1: no path — per-frame on() toggling included — puts CH1 above the
    10 Hz photosensitivity ceiling, and DARK is never delayed."""
    hz_hard = 10.0
    buf = {0: bytearray(512)}

    # (a) the gap-G1 attack itself: on(True)/on(False) every single frame.
    las = mk_lasers()[0]
    ts, rs, prev = [], [], None
    for i in range(2000):                       # 50 s at 40 fps
        las.reset_defaults()
        las.set_gate(True, False, 1.0)
        las.on(i % 2 == 0)
        las.blit(buf)
        v = las_bytes(buf, las)[SWITCH]
        if prev is not None and v != prev:
            ts.append(i * DT)
            if v != 0:
                rs.append(i * DT)
        prev = v
    worst = max_edges_per_s(ts)
    worst_cyc = max_edges_per_s(rs)
    g.check(worst <= int(2 * hz_hard) + 1,
            "per-frame on() toggling produced %d CH1 edges in 1 s (> %d) - "
            "gap G1 is still open" % (worst, int(2 * hz_hard) + 1))
    g.check(worst_cyc <= int(hz_hard),
            "per-frame on() toggling produced %d GATE CYCLES in 1 s (> %.0f "
            "Hz) - gap G1 is still open" % (worst_cyc, hz_hard))
    g.check(las.edge_refused > 0,
            "the edge ceiling never refused anything under a 20 Hz attack")
    g.check(len(ts) > 10, "the attack never lit at all (%d edges) - the "
            "limiter is a blackout, not a ceiling" % len(ts))

    # (b) DARK is never delayed: ask for dark on a frame where a rise would
    #     have been refused, and it must land on THAT frame.
    las = mk_lasers()[0]
    for i in range(6):                          # settle lit
        las.reset_defaults()
        las.set_gate(True, False, 1.0)
        las.on(True)
        las.blit(buf)
    las.reset_defaults()
    las.set_gate(True, False, 1.0)
    las.on(False)
    las.blit(buf)
    g.check(las_bytes(buf, las)[SWITCH] == 0,
            "a cue-requested DARK was delayed by the edge ceiling")

    # (c) the sanctioned path is untouched: strobe() at the config cap keeps
    #     its full rate through the limiter.
    cap = float(getattr(cfg, "LASER_STROBE_MAX_HZ", 8.0))
    las = mk_lasers()[0]
    ts, prev, refused0 = [], None, las.edge_refused
    for i in range(1600):
        las.reset_defaults()
        las.set_gate(True, False, 1.0)
        las.strobe(cap, BASE_T + i * DT)
        las.blit(buf)
        v = las_bytes(buf, las)[SWITCH]
        if prev is not None and v != prev:
            ts.append(i * DT)
        prev = v
    g.check(las.edge_refused == refused0,
            "strobe(%.1f Hz) - the SANCTIONED path - was clipped by the "
            "edge ceiling %d times" % (cap, las.edge_refused - refused0))
    g.check(max_edges_per_s(ts) <= int(2 * cap) + 1,
            "strobe(%.1f) produced %d edges/s - the config cap is the show's "
            "16-edge wire metric" % (cap, max_edges_per_s(ts)))
    g.check(len(ts) >= 2 * cap * 0.8 * 40 * DT,
            "strobe(%.1f) only made %d edges in 40 s - the limiter ate the "
            "gate" % (cap, len(ts)))

    # (d) the safety gate still wins outright and is never rate-limited.
    las = mk_lasers()[0]
    for i in range(4):
        las.reset_defaults()
        las.set_gate(True, False, 1.0)
        las.on(True)
        las.blit(buf)
    for armed, black, master, label in ((False, False, 1.0, "disarmed"),
                                        (True, True, 1.0, "blackout"),
                                        (True, False, 0.01, "master 0.01")):
        las.reset_defaults()
        las.set_gate(armed, black, master)
        las.on(True)
        las.blit(buf)
        g.check(las_bytes(buf, las)[SWITCH] == 0,
                "%s: CH1=%d survived the gate" % (label,
                                                  las_bytes(buf, las)[SWITCH]))
        for i in range(8):                      # re-light for the next case
            las.reset_defaults()
            las.set_gate(True, False, 1.0)
            las.on(True)
            las.blit(buf)

    # (e) config may only SLOW the ceiling, never raise it.
    old = getattr(cfg, "LASER_EDGE_MAX_HZ", 10.0)
    cfg.LASER_EDGE_MAX_HZ = 1000.0
    try:
        las = mk_lasers()[0]
        ts, prev = [], None
        for i in range(800):
            las.reset_defaults()
            las.set_gate(True, False, 1.0)
            las.on(i % 2 == 0)
            las.blit(buf)
            v = las_bytes(buf, las)[SWITCH]
            if prev is not None and v != prev:
                ts.append(i * DT)
            prev = v
        g.check(max_edges_per_s(ts) <= int(2 * hz_hard) + 1,
                "LASER_EDGE_MAX_HZ=1000 raised the house ceiling to %d "
                "edges/s" % max_edges_per_s(ts))
    finally:
        cfg.LASER_EDGE_MAX_HZ = old


def group_2_g2_wire_clamps(g: Group) -> None:
    """G2: the channels blit() used to let a raw poke through."""
    buf = {0: bytearray(512)}
    ylo, yhi = y_band()
    xlo, xhi = xflip_band()
    for las in mk_lasers():
        for poke in (255, 200, 192, 128, 64):
            las.reset_defaults()
            las.set_gate(True, False, 1.0)
            for i in range(16):
                las.ch[i] = poke
            las.blit(buf)
            raw = las_bytes(buf, las)
            g.check(raw[POS_X] <= 127,
                    "%s poke %d: CH13=%d is in the AUTO-MOVE band (gap G2)"
                    % (las.name, poke, raw[POS_X]))
            g.check(raw[YFLIP] <= 127,
                    "%s poke %d: CH12=%d is in the flip-SPEED band (gap G2)"
                    % (las.name, poke, raw[YFLIP]))
            g.check(raw[DYN] <= 1,
                    "%s poke %d: CH6=%d - the fixture's own dynamics"
                    % (las.name, poke, raw[DYN]))
            g.check(raw[SCALE] == 0,
                    "%s poke %d: CH9=%d - auto-scaling is banned"
                    % (las.name, poke, raw[SCALE]))
            g.check(raw[GROUP] < 192,
                    "%s poke %d: CH4=%d - an anim clipart group"
                    % (las.name, poke, raw[GROUP]))
            g.check(raw[SWITCH] in (0, ON),
                    "%s poke %d: CH1=%d is neither 0 nor ON_VALUE"
                    % (las.name, poke, raw[SWITCH]))
            g.check(ylo <= raw[POS_Y] <= yhi, "%s poke %d: CH14=%d out of band"
                    % (las.name, poke, raw[POS_Y]))
            g.check(xlo <= raw[XFLIP] <= xhi, "%s poke %d: CH11=%d out of band"
                    % (las.name, poke, raw[XFLIP]))
            for i in SPEED_CHANNELS:
                g.check(raw[i] <= SPEED_CEILING,
                        "%s poke %d: speed ch%d=%d" % (las.name, poke, i + 1,
                                                       raw[i]))
    # the setter door too: dynamics() and pattern("anim1") are reachable API
    las = mk_lasers()[0]
    las.reset_defaults()
    las.set_gate(True, False, 1.0)
    las.dynamics(200, 1.0)
    las.pattern("anim1", 0.5)
    las.on(True)
    las.blit(buf)
    raw = las_bytes(buf, las)
    g.check(raw[DYN] <= 1, "dynamics(200) reached the wire as CH6=%d"
            % raw[DYN])
    g.check(raw[GROUP] < 192, "pattern('anim1') reached the wire as CH4=%d"
            % raw[GROUP])


def group_3_gate_pulse(g: Group) -> None:
    """gate_pulse: the floor, the ceiling, the rate limit, the refusal."""
    buf = {0: bytearray(512)}
    las = mk_lasers()[0]

    def light(n, t0):
        for i in range(n):
            las.reset_defaults()
            las.set_gate(True, False, 1.0)
            las.on(True)
            las.blit(buf)
        return t0 + n * DT

    # (a) a 75 ms pulse darkens for 3 frames and returns.
    t = light(8, BASE_T)
    g.check(las.gate_pulse(75.0, t), "gate_pulse(75) was refused outright")
    dark = 0
    for i in range(12):
        las.reset_defaults()
        las.set_gate(True, False, 1.0)
        las.on(True)
        las.blit(buf)
        if las_bytes(buf, las)[SWITCH] == 0:
            dark += 1
    g.check(dark == 3, "gate_pulse(75 ms) darkened %d frames, wanted 3" % dark)

    # (b) sub-floor pulses are raised to the 2-frame authoring minimum.
    las = mk_lasers()[0]
    t = light(8, BASE_T + 100.0)
    las.gate_pulse(5.0, t)
    dark = 0
    for i in range(10):
        las.reset_defaults()
        las.set_gate(True, False, 1.0)
        las.on(True)
        las.blit(buf)
        if las_bytes(buf, las)[SWITCH] == 0:
            dark += 1
    g.check(dark == 2, "gate_pulse(5 ms) darkened %d frames - the 2-frame "
            "floor (RL-BRIEF L13) is not held" % dark)

    # (c) the burst ceiling clamps a runaway pulse.
    las = mk_lasers()[0]
    t = light(8, BASE_T + 200.0)
    las.gate_pulse(5000.0, t)
    cap_s = float(getattr(cfg, "LASER_GATE_PULSE_MAX_MS", 500.0)) / 1000.0
    dark = 0
    for i in range(int(cap_s / DT) + 8):
        las.reset_defaults()
        las.set_gate(True, False, 1.0)
        las.on(True)
        las.blit(buf)
        if las_bytes(buf, las)[SWITCH] == 0:
            dark += 1
    g.check(abs(dark * DT - cap_s) <= DT + 1e-9,
            "gate_pulse(5000 ms) held dark %.3f s, ceiling is %.3f s"
            % (dark * DT, cap_s))

    # (d) re-arming an OPEN window is idempotent (a caller that asks every
    #     frame must not extend the stab), and a NEW pulse inside the gate
    #     period is REFUSED and COUNTED.
    las = mk_lasers()[0]
    t = light(8, BASE_T + 300.0)
    g.check(las.gate_pulse(50.0, t), "the first pulse was refused")
    g.check(las.gate_pulse(50.0, t + 0.01) and las.gate_refused == 0,
            "re-arming an open window was not idempotent")
    for i in range(2):                           # serve the window out
        las.reset_defaults()
        las.set_gate(True, False, 1.0)
        las.on(True)
        las.blit(buf)
    g.check(not las.gate_pulse(50.0, t + 0.06),
            "a second gate_pulse 60 ms after the first was allowed - that "
            "is a 16 Hz gate")
    g.check(las.gate_refused >= 1, "the refused pulse was not counted")
    g.check(las.gate_pulse(50.0, t + 0.30),
            "a pulse a full gate period later was still refused")


def group_4_room_space(g: Group) -> None:
    """ROOM SPACE and the six symmetry modes (RL-BRIEF section 2.6)."""
    buf = {0: bytearray(512)}
    left, right = mk_lasers()

    def wire_x(las, x_room):
        las.reset_defaults()
        las.set_gate(True, False, 1.0)
        lz.pos_room(las, x_room, 0.65)
        las.on(True)
        las.blit(buf)
        return las_bytes(buf, las)[POS_X]

    # The envelope's trap: right.pos(0.20) lands at x ~ 0.80 in mirror space.
    right.reset_defaults()
    right.set_gate(True, False, 1.0)
    right.pos(0.20, 0.65)
    right.blit(buf)
    g.check(las_bytes(buf, right)[POS_X] > 90,
            "the harness is wrong: the mirrored unit no longer inverts X")
    # ...and room space removes it: 0.20 means 0.20 on BOTH units.
    for x in (0.0, 0.2, 0.25, 0.5, 0.75, 1.0):
        bl, br = wire_x(left, x), wire_x(right, x)
        g.check(abs(bl - br) <= 1,
                "room x=%.2f: L byte %d vs R byte %d (mirror not undone)"
                % (x, bl, br))
        g.check(abs(bl - int(x * 127)) <= 1,
                "room x=%.2f rendered CH13=%d, wanted ~%d"
                % (x, bl, int(x * 127)))

    # Symmetry derivations.
    for mode, x, want in (("mirror", 0.25, (0.25, 0.75)),
                          ("unison", 0.25, (0.25, 0.25)),
                          ("crossed", 0.25, (0.75, 0.25)),
                          ("crossed", 0.75, (0.75, 0.25)),
                          ("opposed", 0.30, (0.30, 0.70)),
                          ("canon", 0.30, (0.30, 0.70))):
        gotL, gotR = la.sym_pair_x(mode, x)
        g.check(abs(gotL - want[0]) < 1e-6 and abs(gotR - want[1]) < 1e-6,
                "symmetry %s at x=%.2f gave (%.2f, %.2f), wanted %r"
                % (mode, x, gotL, gotR, want))

    # ... and end to end on the wire.
    rows, _cue, _ls = run_schedule(
        sched([state(0.0, **dict(LIT, x=0.25, symmetry="mirror")),
               state(2.0, symmetry="unison"),
               state(4.0, symmetry="crossed")]), 6.0)
    def at(t):
        for pos, l, r in rows:
            if pos >= t:
                return l, r
        return rows[-1][1], rows[-1][2]
    l, r = at(1.0)
    g.check(abs(l[POS_X] - int(0.25 * 127)) <= 1
            and abs(r[POS_X] - (127 - int(0.25 * 127))) <= 1,
            "mirror on the wire: L=%d R=%d" % (l[POS_X], r[POS_X]))
    l, r = at(3.0)
    g.check(abs(l[POS_X] - r[POS_X]) <= 1,
            "unison on the wire: L=%d R=%d should be equal"
            % (l[POS_X], r[POS_X]))
    l, r = at(5.0)
    g.check(l[POS_X] > 90 and r[POS_X] < 40,
            "crossed on the wire: L=%d R=%d - each head should aim PAST "
            "centre" % (l[POS_X], r[POS_X]))

    # solo: one unit dark, the other lit — with no per-unit arm or dim.
    rows, _c, _l = run_schedule(
        sched([state(0.0, **LIT), state(1.0, symmetry="solo_r")]), 2.0)
    l, r = at2 = None, None
    for pos, l_, r_ in rows:
        if pos >= 1.2:
            l, r = l_, r_
            break
    g.check(l is not None and l[SWITCH] == 0 and r[SWITCH] == ON,
            "solo_r did not dark the LEFT unit only (L=%r R=%r)"
            % (l[SWITCH] if l else None, r[SWITCH] if r else None))


def group_5_renders_bytes(g: Group) -> None:
    """Every primitive moves at least one byte. Root cause #3, closed."""
    base = state(0.0, **LIT)
    # A TICK for the two SUPPRESSION/DELAY primitives to act on: freeze
    # and canon are defined by what they do to OTHER events, so a bare
    # one moves no byte by construction. Both are proved against a
    # control run at the end of this group.
    tick = {"t_s": 1.30, "kind": "excursion", "unit": "both",
            "dim": "size", "shape": "step", "value": 0.95,
            "dur_s": 0.15}
    cases = []
    for kind in sorted(la.GESTURE_KINDS):
        params = {}
        if kind == "solo":
            params = {"unit": "L", "beats": 1.0}
        elif kind == "color_snap":
            params = {"color": "blue"}
        elif kind == "rehit":
            params = {"size": 0.35, "color": "blue"}
        elif kind == "angle_sweep":
            params = {"to": 0.5, "bars": 1}
        elif kind == "freeze":
            params = {"beats": 1.0}
        steps = [base, gest(1.0, kind, **params)]
        if kind in ("freeze", "canon"):
            steps.append(dict(tick))
        # allow_unverified so this group tests the RENDERER; the bench
        # gate has its own group and must not be able to hide a dead
        # primitive behind a refusal.
        cases.append(("gesture:" + kind,
                      sched(steps, allow_unverified=True)))
    lanes = [
        ("lane:size", {"dim": "size", "shape": "env", "value": 0.3,
                       "env": [0, 2, 6]}),
        ("lane:size_sweep", {"dim": "size", "shape": "sweep", "value": 0.95,
                             "beats": 1.0}),
        ("lane:gate_pulse", {"dim": "gate", "shape": "pulse", "ms": 75.0}),
        ("lane:gate_burst", {"dim": "gate", "shape": "burst", "hz": 6.0,
                             "ms": 250.0}),
        ("lane:color", {"dim": "color", "shape": "step", "value": "blue",
                        "dur_s": 0.2}),
        ("lane:x_step", {"dim": "x", "shape": "step", "value": 0.7,
                         "dur_s": 0.2}),
        ("lane:x_sweep", {"dim": "x", "shape": "sweep", "rel": 0.3,
                          "beats": 1.0}),
        ("lane:y", {"dim": "y", "shape": "roundtrip", "value": 0.95,
                    "beats": 2.0}),
        ("lane:angle", {"dim": "angle", "shape": "sweep", "value": 0.4,
                        "beats": 4.0}),
        ("lane:spin", {"dim": "spin", "shape": "step", "value": 0.12,
                       "beats": 4.0}),
        ("lane:flow", {"dim": "flow", "shape": "step", "value": 0.28,
                       "beats": 2.0}),
        ("lane:wave", {"dim": "wave", "shape": "step", "value": 0.12,
                       "beats": 2.0}),
    ]
    for name, spec in lanes:
        step = {"t_s": 1.0, "kind": "excursion", "unit": "both"}
        step.update(spec)
        cases.append((name, sched([base, step])))
    # The bench-gated lanes, unlocked so their RENDERER is exercised too.
    for name, spec in (("lane:yflip", {"dim": "yflip", "shape": "step",
                                       "value": 1.0, "dur_s": 0.2}),
                       ("lane:draw", {"dim": "draw", "shape": "sweep",
                                      "value": 1.0, "beats": 2.0}),
                       ("lane:pattern", {"dim": "pattern", "shape": "step",
                                         "value": "wide_fan",
                                         "dur_s": 0.4})):
        step = {"t_s": 1.0, "kind": "excursion", "unit": "both"}
        step.update(spec)
        cases.append((name, sched([base, step], allow_unverified=True)))

    for name, sc in cases:
        if name == "gesture:freeze":
            # freeze's byte change IS the SUPPRESSION of a tick that would
            # otherwise have moved: measured against a bare statement it is
            # correctly a no-op. The control run below is its proof.
            continue
        la.reset_stats()
        rows, _cue, _ls = run_schedule(sc, 4.0)
        ref = rows[20][1] + rows[20][2]          # t = 0.5 s, before the step
        moved = set()
        for pos, l, r in rows:
            if pos < 0.9:
                continue
            for i, (a, b) in enumerate(zip(ref, l + r)):
                if a != b:
                    moved.add(i)
        g.check(moved, "%s renders NO byte change on the wire - dead "
                       "vocabulary" % name)

    # freeze and canon are defined by their effect on OTHER events, so
    # they are proved against a control run: same tick, no gesture.
    control = run_schedule(sched([base, dict(tick)]), 4.0)[0]
    for kind, params, verb in (("freeze", {"beats": 1.0}, "suppress"),
                               ("canon", {"offset": "1/8", "bars": 1},
                                "delay")):
        got = run_schedule(sched([base, gest(1.0, kind, **params),
                                  dict(tick)],
                                 allow_unverified=True), 4.0)[0]
        diff = sum(1 for (p0, l0, r0), (p1, l1, r1)
                   in zip(control, got) if (l0, r0) != (l1, r1))
        g.check(diff > 0, "gesture:%s changed nothing about the tick it "
                          "is supposed to %s" % (kind, verb))


def group_6_extent(g: Group) -> None:
    """L14: the extent rule is recomputed EVERY frame through a rotation,
    and size_for_worst_dev stops the fan pumping (envelope P8).

    Fixtured on ENVELOPE_CALIB: these are the envelope's own worked
    examples, so they are asserted against the calibration they were
    worked out on. group 15 runs the same rule's INVARIANTS on the
    live room.
    """
    with calibration(**ENVELOPE_CALIB):
        _group_6_extent(g)


def _group_6_extent(g: Group) -> None:
    ylo, yhi = y_band()
    invert = bool(getattr(cfg, "LASER_Y_INVERT", False))

    def sweep(worst):
        st = dict(LIT, size=0.9, y=0.40, angle=0.0)
        step = {"t_s": 1.0, "kind": "excursion", "unit": "both",
                "dim": "angle", "shape": "sweep", "value": 0.5,
                "beats": 8.0, "size_for_worst_dev": worst}
        return run_schedule(sched([state(0.0, **st), step]), 8.0)[0]

    for worst in (False, True):
        rows = sweep(worst)
        sizes = []
        for pos, l, r in rows:
            for raw in (l, r):
                s2, y2 = extent_apply(raw[ROTATE], raw[GROUP], raw[PATTERN],
                                      raw[SIZE], raw[POS_Y], (ylo, yhi),
                                      invert)
                g.check(s2 == raw[SIZE] and y2 == raw[POS_Y],
                        "extent violated mid-sweep at %.3f: CH8 %d->%d "
                        "CH14 %d->%d" % (pos, raw[SIZE], s2, raw[POS_Y], y2))
            if 1.0 <= pos <= 6.0:
                sizes.append(l[SIZE])
        if worst:
            g.check(max(sizes) - min(sizes) == 0,
                    "size_for_worst_dev: CH8 still pumped %d bytes across "
                    "the sweep" % (max(sizes) - min(sizes)))
        else:
            g.check(max(sizes) - min(sizes) > 0,
                    "the harness is wrong: an unprotected sweep should pump "
                    "(the extent cap moves with dev)")

    # preview_state is the validator's door onto the same arithmetic.
    p = la.preview_state({"pattern": "fan", "color": "red", "size": 0.9,
                          "y": 0.40, "spin": 0.12})
    g.check(abs(p["size_rendered"] - 0.80) < 0.02,
            "preview_state: spinning fan at y=0.40 size 0.90 rendered %.3f, "
            "the envelope's worked example says 0.80" % p["size_rendered"])
    g.check(not p["extent_ok"],
            "preview_state should FLAG a 0.10 size delta as an authoring "
            "error (L14 threshold is 0.05)")
    p = la.preview_state({"pattern": "fan", "color": "red", "size": 0.9,
                          "y": 0.65, "spin": 0.12})
    g.check(p["extent_ok"], "preview_state: the envelope says y=0.65 size "
                            "0.90 spinning is uncapped, got %r" % p)


def group_7_bench_gate(g: Group) -> None:
    """Unverified bytes are REFUSED with a named reason; the unlock is data.

    Fixtured on ENVELOPE_CALIB's PRE-BENCH tag sheet: the question this
    group asks is "does the gate refuse an unverified byte", and it can
    only ask it while something is still unverified. On a room whose
    bench session HAS been run the same names are legitimately unlocked
    - that is the gate working, and group 15 checks that side.
    """
    with calibration(**ENVELOPE_CALIB):
        _group_7_bench_gate(g)


def _group_7_bench_gate(g: Group) -> None:
    # (a) the four field-verified selects pass; the guesses do not.
    for name in ("fan", "wide_fan", "line", "dots"):
        _g, _s, _x, ok, why = la.resolve_pattern(name)
        g.check(ok, "field-verified pattern %r is refused: %s" % (name, why))
    for name in ("cone", "pose127"):
        _g, _s, _x, ok, why = la.resolve_pattern(name)
        g.check(not ok, "unverified pattern %r was allowed" % name)
        g.check(len(why) > 20 and "bench" in why.lower() or "GUESS" in why
                or "RETIRED" in why,
                "pattern %r refused without a usable reason: %r" % (name, why))
    for name in ("white", "red", "blue", "pink", "cyan", "yellow", "green",
                 "seg2", "seg8"):
        _b, ok, why = la.resolve_color(name)
        g.check(ok, "colour %r is refused: %s" % (name, why))
    for name in ("seg16", "seg32", "seg3", "seg4", "rainbow7", "flow_whole",
                 "pattern_default"):
        _b, ok, why = la.resolve_color(name)
        g.check(not ok, "unverified colour %r was allowed" % name)
        g.check(len(why) > 10, "colour %r refused with no reason" % name)

    # (b) a schedule naming an unverified byte is a VALIDATOR ERROR.
    v = la.validate_schedule(sched([state(0.0, **dict(LIT, pattern="cone"))]))
    g.check(any("cone" in e for e in v["errors"]),
            "validate_schedule accepted the unverified cone select: %r"
            % v["errors"])
    v = la.validate_schedule(sched([state(0.0, **dict(LIT, color="seg16"))]))
    g.check(any("seg16" in e for e in v["errors"]),
            "validate_schedule accepted the guessed 16-seg band")

    # (c) at RUNTIME the refusal is graceful and NAMED, never a wrong byte.
    la.reset_stats()
    rows, _c, _l = run_schedule(
        sched([state(0.0, **LIT), state(1.0, pattern="cone")]), 3.0)
    tail = rows[-1][1]
    g.check(tail[GROUP] == (64 + 127) // 2 and tail[PATTERN] == 51,
            "a refused pattern did not HOLD the last verified select "
            "(CH4=%d CH5=%d)" % (tail[GROUP], tail[PATTERN]))
    g.check(la.STATS["unverified_refused"] > 0, "the refusal was not counted")
    g.check(any("cone" in k for k in la.refusals()),
            "the refusal was not NAMED: %r" % la.refusals())

    # (d) T7 chops: inside the verified selects and one extent class only.
    la.reset_stats()
    chop = {"t_s": 1.0, "kind": "excursion", "unit": "both",
            "dim": "pattern", "shape": "step", "value": "line",
            "dur_s": 0.4}
    run_schedule(sched([state(0.0, **LIT), chop], allow_unverified=True), 3.0)
    g.check(any("extent class" in k for k in la.refusals()),
            "a fan->line chop crosses extent classes and must be refused "
            "even when the wheel is unlocked: %r" % la.refusals())
    la.reset_stats()
    chop["value"] = "wide_fan"
    rows, _c, _l = run_schedule(
        sched([state(0.0, **LIT), chop], allow_unverified=True), 3.0)
    g.check(not any("extent class" in k for k in la.refusals()),
            "fan -> wide_fan is one extent class and must be allowed")
    g.check(any(l[PATTERN] == 158 for _p, l, _r in rows),
            "the allowed chop never reached CH5")

    # (e) UNLOCKING IS A DATA EDIT. No code changes; config alone.
    old = getattr(cfg, "LASER_BENCH_VERIFIED", {})
    cfg.LASER_BENCH_VERIFIED = {"patterns": {"cone": True}}
    try:
        _g2, _s2, _x2, ok, _w = la.resolve_pattern("cone")
        g.check(ok, "LASER_BENCH_VERIFIED did not unlock the cone select - "
                    "the bench gate is not data-driven")
    finally:
        cfg.LASER_BENCH_VERIFIED = old
    tags = dict(getattr(cfg, "LASER_PATTERN_TAGS", {}) or {})
    old_tags = cfg.LASER_PATTERN_TAGS
    tags["yflip_verified"] = True
    cfg.LASER_PATTERN_TAGS = tags
    try:
        ok, _why, _e = la.capability("yflip_cut")
        g.check(ok, "the bench 'yfliptest' tag did not unlock CH12")
    finally:
        cfg.LASER_PATTERN_TAGS = old_tags
    ok, why, _e = la.capability("yflip_cut")
    g.check(not ok, "CH12 yflip is unlocked by DEFAULT - yflip_clean is an "
                    "assumption, not a measurement (%s)" % why)


def group_8_pin(g: Group) -> None:
    """The pin: what "lasers at 100 %" means, field by field."""
    ok = la.pin_report(frame(0.0))
    g.check(ok["pinned"], "the frozen authored frame is not pinned: %r"
            % ok["failing"])
    g.check(ok["on_value"] == ON and ok["threshold"] == 0.05,
            "pin_report's byte facts drifted: %r" % ok)
    for kw, want in (({"laser_armed": False}, "laser_armed"),
                     ({"blackout": True}, "not_blackout"),
                     ({"dim_lasers": 0.5}, "dim_lasers_is_1"),
                     ({"dim_lasers": 0.0}, "dim_lasers_emits"),
                     ({"grand_master": 0.0}, "master_emits"),
                     ({"mode": "manual", "laser_override": ""},
                      "cue_reachable")):
        rep = la.pin_report(frame(0.0, **kw))
        g.check(not rep["pinned"] and want in rep["failing"],
                "pin_report missed %s under %r (failing=%r)"
                % (want, kw, rep["failing"]))
    # dim_lasers 0.5 is byte-identical to 1.0 on the wire — it is a
    # THRESHOLD, not a fader. That is why L3 bans it in the file instead.
    outs = []
    for dim in (1.0, 0.5):
        rows, _c, _l = run_schedule(sched([state(0.0, **LIT)]), 0.5,
                                    frame_kw={"dim_lasers": dim})
        outs.append([(l, r) for _p, l, r in rows])
    g.check(outs[0] == outs[1],
            "dim_lasers 0.5 changed the wire - the envelope says it cannot")
    g.check("threshold" in la.PIN_DOC and "binary" in la.PIN_DOC.lower(),
            "PIN_DOC no longer documents the threshold/binary facts")

    # the resting state under an authored show: CH1 = 235 wherever lit.
    rows, _c, _l = run_schedule(sched([state(0.0, **LIT)]), 2.0)
    g.check(all(l[SWITCH] == ON and r[SWITCH] == ON
                for p, l, r in rows if p > 0.1),
            "a lit authored state with no gate event is not CH1=235 on "
            "every frame")


def group_9_lead(g: Group) -> None:
    """The schedule lead, and the sampling term it has to carry."""
    # (a) MEASURE the sampling lateness: put a step at a random phase inside
    #     the DMX frame and see how late the wire is with lead = 0.
    old = getattr(cfg, "LASER_SCHEDULE_LEAD_S", 0.075)
    cfg.LASER_SCHEDULE_LEAD_S = 0.0
    try:
        lates = []
        rnd = random.Random(20260820)
        for _ in range(400):
            phase = rnd.random() * DT
            t_hit = 1.0 + phase
            rows, _c, _l = run_schedule(
                sched([state(0.0, **LIT),
                       state(t_hit, color="blue")]), 2.0)
            for pos, l, _r in rows:
                if pos >= 0.9 and l[COLOR] == 25:
                    lates.append(pos - t_hit)
                    break
        mean = sum(lates) / max(1, len(lates))
        g.check(len(lates) == 400, "only %d of 400 probes landed" % len(lates))
        g.check(0.0 <= min(lates) and max(lates) < DT + 1e-9,
                "sampling lateness left [0, %.3f): %.4f .. %.4f"
                % (DT, min(lates), max(lates)))
        g.check(abs(mean - DT / 2.0) < 0.003,
                "measured mean sampling lateness %.4f s, expected half a "
                "frame (%.4f s)" % (mean, DT / 2.0))
        print("        measured sampling lateness: mean %.1f ms "
              "(min %.1f, max %.1f) over %d probes at DMX_FPS=%s"
              % (mean * 1000, min(lates) * 1000, max(lates) * 1000,
                 len(lates), getattr(cfg, "DMX_FPS", 40)))
    finally:
        cfg.LASER_SCHEDULE_LEAD_S = old

    # (b) the constant itself, and the accounting behind it.
    lead = la.schedule_lead_s()
    transport = float(getattr(cfg, "LASER_BEAT_LEAD_S", 0.052))
    g.check(abs(lead - 0.075) < 1e-9,
            "LASER_SCHEDULE_LEAD_S is %.4f, not the measured-composed 0.075"
            % lead)
    g.check(lead >= transport + DT / 2.0 - 0.005,
            "the lead (%.4f) is below transport + the measured sampling "
            "term (%.4f) - a schedule step will land late"
            % (lead, transport + DT / 2.0))
    g.check(0.072 <= lead <= 0.078,
            "the lead left R1's measured 72-78 ms band: %.4f" % lead)

    # (c) the lead actually MOVES the wire by the amount it claims.
    rows, _c, _l = run_schedule(sched([state(0.0, **LIT),
                                       state(1.0, color="blue")]), 2.0)
    hit = next(p for p, l, _r in rows if p >= 0.5 and l[COLOR] == 25)
    g.check(abs((1.0 - hit) - lead) <= DT + 1e-9,
            "a step authored at 1.000 s reached the wire at %.3f - the lead "
            "is not being applied" % hit)


def group_10_schedule(g: Group) -> None:
    """Schedule semantics: seek, canon, freeze, pair isolation, validation."""
    # (a) SEEK: the schedule is a pure function of position, so jumping back
    #     must re-render the same bytes AND re-arm the one-shots.
    sc = sched([state(0.0, **LIT), gest(1.0, "black_stab", frames=3),
                state(1.5, color="blue")])
    fwd, cue, lasers = run_schedule(sc, 3.0)
    buf = {0: bytearray(512)}
    ctx = Ctx(lasers)
    replay = []
    for i in range(int(3.0 / DT)):               # same span, seeked back
        pos = i * DT
        ctx.now = BASE_T + 500.0 + pos
        ctx.dt = DT
        ctx.show = frame(pos, sc)
        for las in lasers:
            las.reset_defaults()
            las.set_gate(True, False, 1.0)
        render_cue(cue, ctx)
        for las in lasers:
            las.blit(buf)
        replay.append((pos, las_bytes(buf, lasers[0])))
    dark_fwd = sum(1 for _p, l, _r in fwd if l[SWITCH] == 0)
    dark_rep = sum(1 for _p, l in replay if l[SWITCH] == 0)
    g.check(dark_fwd == 3, "the black stab was %d frames on the first pass"
                           % dark_fwd)
    g.check(dark_rep == dark_fwd,
            "after a seek the black stab rendered %d frames, not %d - the "
            "one-shot did not re-arm" % (dark_rep, dark_fwd))

    # (b) CANON: R replays L's excursions one 8th late; the STATE is shared.
    off = 0.5 * BEAT_S
    sc = sched([state(0.0, **dict(LIT, symmetry="canon", canon_offset="1/8")),
                {"t_s": 1.0, "kind": "excursion", "unit": "both",
                 "dim": "size", "shape": "step", "value": 0.95,
                 "dur_s": 0.15}])
    rows, _c, _l = run_schedule(sc, 3.0)
    tl = [p for p, l, _r in rows if l[SIZE] > 200]
    tr = [p for p, _l, r in rows if r[SIZE] > 200]
    g.check(tl and tr, "the canon excursion never fired (L=%d R=%d frames)"
            % (len(tl), len(tr)))
    if tl and tr:
        g.check(abs((tr[0] - tl[0]) - off) <= DT + 1e-9,
                "canon offset on the wire was %.3f s, authored 1/8 = %.3f s"
                % (tr[0] - tl[0], off))

    # (c) FREEZE: the statement holds and every excursion is suppressed.
    sc = sched([state(0.0, **LIT), gest(1.0, "freeze", beats=2.0),
                {"t_s": 1.2, "kind": "excursion", "unit": "both",
                 "dim": "size", "shape": "step", "value": 0.95,
                 "dur_s": 0.2}])
    rows, _c, _l = run_schedule(sc, 3.0)
    frozen = [l for p, l, _r in rows if 1.1 <= p <= 2.0]
    g.check(frozen and all(x[SIZE] == frozen[0][SIZE] for x in frozen),
            "freeze did not suppress the size excursion")

    # (d) PAIR ISOLATION: an L-only state step must not move R.
    sc = sched([state(0.0, **LIT), state(1.0, unit="L", x=0.9)])
    rows, _c, _l = run_schedule(sc, 2.0)
    before = next(r for p, _l, r in rows if p >= 0.5)
    after = next(r for p, _l, r in rows if p >= 1.5)
    g.check(before[POS_X] == after[POS_X],
            "an L-only state step moved the RIGHT unit (CH13 %d -> %d)"
            % (before[POS_X], after[POS_X]))
    lafter = next(l for p, l, _r in rows if p >= 1.5)
    g.check(abs(lafter[POS_X] - int(0.9 * 127)) <= 1,
            "the L-only step did not land verbatim (CH13=%d)"
            % lafter[POS_X])

    # (e) the validator catches the things the brief calls errors.
    v = la.validate_schedule(sched([
        state(0.0, **LIT),
        {"t_s": 1.0, "kind": "excursion", "dim": "size", "shape": "step",
         "value": 0.9, "dur_s": 1.0},
        {"t_s": 1.5, "kind": "excursion", "dim": "size", "shape": "step",
         "value": 0.2, "dur_s": 1.0}]))
    g.check(any("overlap" in e for e in v["errors"]),
            "two excursions on the same dimension must be an error: %r"
            % v["errors"])
    v = la.validate_schedule(sched([state(0.0, **LIT),
                                    state(1.0, symmetry="sideways")]))
    g.check(any("symmetry" in e for e in v["errors"]),
            "an unknown symmetry mode must be an error")
    v = la.validate_schedule(sched([state(0.0, **LIT), gest(1.0, "nonesuch")]))
    g.check(any("nonesuch" in e for e in v["errors"]),
            "an unknown gesture name must be an error - that is root cause "
            "#3: %r" % v["errors"])
    v = la.validate_schedule(sched([
        state(0.0, **LIT),
        {"t_s": 1.0, "kind": "excursion", "dim": "gate", "shape": "burst",
         "hz": 20.0, "ms": 250.0}]))
    g.check(any("Hz" in e for e in v["errors"]),
            "a 20 Hz gate burst must be an error")
    v = la.validate_schedule(sched([state(0.0, **LIT)]))
    g.check(not v["errors"], "a clean schedule reported errors: %r"
            % v["errors"])

    # (f) a sub-floor step is raised to 2 frames and SAID SO.
    v = la.validate_schedule(sched([
        state(0.0, **LIT),
        {"t_s": 1.0, "kind": "excursion", "dim": "size", "shape": "step",
         "value": 0.9, "frames": 1}]))
    g.check(any("2-frame floor" in w for w in v["warnings"]),
            "a 1-frame excursion was not reported: %r" % v["warnings"])

    # (g) the whiptest travel cap binds.
    la.reset_stats()
    sc = sched([state(0.0, **LIT),
                {"t_s": 1.0, "kind": "excursion", "dim": "x",
                 "shape": "sweep", "rel": 0.9, "beats": 1.0}])
    v = la.validate_schedule(sc)
    g.check(any("whiptest" in w for w in v["warnings"]),
            "a 0.9 span/beat X sweep was not flagged: %r" % v["warnings"])
    rows, _c, _l = run_schedule(sc, 3.0)
    xs = [l[POS_X] for p, l, _r in rows if 1.0 <= p <= 1.8]
    g.check(la.STATS["travel_clamped"] > 0, "the travel cap never engaged")
    # the cap is whatever the room measured (0.4 was the placeholder; the
    # 2026-08-21 bench set config / laser_bench.json to 0.6 - revise_ot_v22
    # P2-3), so the assertion reads it from the same door the renderer does
    cap = la.x_travel_cap()
    g.check(max(xs) - min(xs) <= int(cap * 127) + 2,
            "X travelled %d bytes in one beat, the cap is %d"
            % (max(xs) - min(xs), int(cap * 127)))


def group_11_gate_degradation(g: Group) -> None:
    """A refused gate grant degrades to a SIZE STAB and is counted — never
    to nothing (RL-BRIEF section 4.4.5)."""
    la.reset_stats()
    sc = sched([state(0.0, **LIT),
                {"t_s": 1.0, "kind": "excursion", "dim": "gate",
                 "shape": "pulse", "ms": 75.0}])
    # STROBE-RATE 0 neutralises every gate the operator's fader can reach,
    # which is exactly the "refused grant" path.
    rows, cue, _l = run_schedule(sc, 3.0, frame_kw={"strobe_rate": 0.0})
    dark = sum(1 for p, l, _r in rows if l[SWITCH] == 0)
    g.check(dark == 0, "a refused gate still darkened %d frames" % dark)
    g.check(cue.gate_refused > 0 and la.STATS["gate_refused"] > 0,
            "the refused grant was not counted (cue=%d module=%d)"
            % (cue.gate_refused, la.STATS["gate_refused"]))
    # The gate step is authored at t_s = 1.0 and the lead pulls it
    # forward, so the degradation window is just BEFORE that instant.
    base = next(l[SIZE] for p, l, _r in rows if 0.5 <= p <= 0.8)
    stab = [l[SIZE] for p, l, _r in rows if 0.90 <= p <= 1.05]
    g.check(stab and min(stab) < base,
            "the degradation did not render a size stab (base %d, stab %r)"
            % (base, stab[:4]))
    # ...and with the budget available the gate itself renders.
    la.reset_stats()
    rows, cue, _l = run_schedule(sc, 3.0)
    dark = sum(1 for p, l, _r in rows if l[SWITCH] == 0)
    g.check(dark == 3, "the granted gate darkened %d frames, wanted 3" % dark)
    g.check(cue.gate_refused == 0, "a granted gate was counted as refused")


def group_12_legacy(g: Group) -> None:
    """The 15 legacy cues still render, and the authored cue is inert with
    no schedule on the frame."""
    buf = {0: bytearray(512)}
    lasers = mk_lasers()
    ctx = Ctx(lasers)
    lit_any = 0
    for name in CUE_ORDER:
        cue = LASER_CUES[name]()
        ctx.show = frame(None)
        ctx.now, ctx.dt = BASE_T, DT
        cue.enter(ctx)
        for i in range(80):
            ctx.now = BASE_T + i * DT
            ctx.show = frame(None, beat_count=i // 8, pulse_count=i // 5,
                             phrase_count=i // 32, beat_phase=(i % 8) / 8.0)
            for las in lasers:
                las.reset_defaults()
                las.set_gate(True, False, 1.0)
            ok = render_cue(cue, ctx)
            g.check(ok, "legacy cue %s raised" % name)
            for las in lasers:
                las.blit(buf)
                raw = las_bytes(buf, las)
                if raw[SWITCH] > 0:
                    lit_any += 1
                g.check(raw[GROUP] < 192, "legacy %s CH4=%d" % (name,
                                                                raw[GROUP]))
                g.check(raw[POS_X] <= 127, "legacy %s CH13=%d" % (name,
                                                                  raw[POS_X]))
                g.check(raw[SWITCH] in (0, ON),
                        "legacy %s CH1=%d" % (name, raw[SWITCH]))
    g.check(lit_any > 0, "no legacy cue emitted at all - the new limiter is "
                         "a blackout")
    # BYTE IDENTITY: the G1 ceiling must be invisible to the shipped show.
    # None of the 15 cues gates CH1 outside strobe(), so not one rise may be
    # refused across the whole sweep — if this ever fires, a legacy cue has
    # started hand-rolling per-frame on() and needs the sanctioned path.
    refused = sum(l.edge_refused for l in lasers)
    g.check(refused == 0,
            "the edge ceiling clipped the LEGACY cues %d times - the v4.4 "
            "show is no longer byte-identical" % refused)
    g.check(sum(l.gate_refused for l in lasers) == 0,
            "a legacy cue was refused a gate pulse (none of them call it)")
    g.check("authored" in LASER_CUES,
            "the `authored` cue is not in the registry - lasers.cue authored "
            "would resolve to off")
    g.check("authored" not in CUE_ORDER,
            "the `authored` cue leaked into CUE_ORDER (the busk grid)")

    # No schedule -> DARK, and no exception.
    rows, _c, _l = run_schedule(None, 1.0)
    g.check(all(l[SWITCH] == 0 and r[SWITCH] == 0 for _p, l, r in rows),
            "the authored cue emitted with no schedule on the frame")
    # song_pos_s None (before LOCKED_HARD) -> DARK.
    lasers = mk_lasers()
    ctx = Ctx(lasers)
    cue = LASER_CUES["authored"]()
    sc = sched([state(0.0, **LIT)])
    ctx.show = frame(None, sc)
    cue.enter(ctx)
    for i in range(20):
        ctx.now = BASE_T + i * DT
        ctx.show = frame(None, sc)
        for las in lasers:
            las.reset_defaults()
            las.set_gate(True, False, 1.0)
        render_cue(cue, ctx)
        for las in lasers:
            las.blit(buf)
            g.check(las_bytes(buf, las)[SWITCH] == 0,
                    "the authored cue emitted before LOCKED_HARD "
                    "(song_pos_s is None)")


def group_13_interop(g: Group) -> None:
    """THE T1/T2 SEAM. The show loader expands the show and publishes its
    own immutable schedule object; this cue renders it. Both shapes come
    from RL-BRIEF section 4.4.1, so adapt_producer() translates rather than
    negotiates — and this group proves the translation on the wire, first
    against a stand-in we own outright, then against the loader's real type
    when it is importable."""

    class FakeEvent:
        """Exactly the loader's ExpandedEvent surface, duck-typed."""

        def __init__(self, t_s, dim, value, unit="both", dur_s=0.0,
                     hz=0.0, env=(), label="", track="lasers",
                     kind="gesture", control=False):
            self.t_s, self.dim, self.value = t_s, dim, value
            self.unit, self.dur_s, self.hz = unit, dur_s, hz
            self.env, self.label, self.track = env, label, track
            self.kind, self.control = kind, control

    class FakeSchedule:
        def __init__(self, events, states, palettes, lead_s=0.075):
            self.events, self.states = tuple(events), tuple(states)
            self.palettes, self.lead_s = dict(palettes), lead_s
            self.song = "interop"

        def __len__(self):
            return len(self.events)

    states = ((0.0, "both", {"lit": True, "pattern": "fan", "color": "c1",
                             "size": 0.6, "x": 0.25, "y": 0.65,
                             "palette": "bloodmoon", "symmetry": "mirror"}),
              (4.0, "both", {"symmetry": "crossed", "color": "c2"}))
    events = [
        FakeEvent(1.0, "size", 0.95, dur_s=0.2, env=(0, 2, 6), label="kick"),
        FakeEvent(2.0, "gate", "chop", dur_s=0.075, label="snare"),
        FakeEvent(3.0, "gate", "burst", dur_s=0.25, hz=6.0, label="burst"),
        FakeEvent(5.0, "x", 0.7, dur_s=0.2, label="step"),
        FakeEvent(6.0, "color", "c2", dur_s=0.2, unit="L", label="split"),
        FakeEvent(7.0, "lit", 0.0, dur_s=0.3, unit="R", label="solo"),
        FakeEvent(9.0, "size_follow", 0.3, dur_s=0.2, label="wub"),
    ]
    pals = {"bloodmoon": {"c1": "red", "c2": "pink"}}

    def drive(obj, label):
        la.reset_stats()
        v = la.validate_schedule(obj)
        g.check(not v["errors"], "%s: the loader's schedule did not "
                                 "validate: %r" % (label, v["errors"]))
        rows, cue, _l = run_schedule(obj, 10.0)
        g.check(cue.last_pos is not None,
                "%s: the cue never read a position" % label)
        at = lambda t: next(x for x in rows if x[0] >= t)      # noqa: E731
        # the named palette resolves c1 -> red and c2 -> pink
        _p, l, _r = at(0.5)
        g.check(l[COLOR] == 15, "%s: c1 did not resolve through the named "
                                "palette (CH2=%d)" % (label, l[COLOR]))
        _p, l, _r = at(4.5)
        g.check(l[COLOR] == 35, "%s: c2 did not resolve (CH2=%d)"
                % (label, l[COLOR]))
        # the size envelope stabs and decays back
        peak = max(l[SIZE] for p, l, _r in rows if 0.9 <= p <= 1.2)
        base = at(0.5)[1][SIZE]
        g.check(peak > base, "%s: the env lane did not stab (%d vs %d)"
                % (label, peak, base))
        # the chop darkens for its 3 frames and the burst gates
        dark = sum(1 for p, l, _r in rows if 1.9 <= p <= 2.1
                   and l[SWITCH] == 0)
        g.check(dark == 3, "%s: the gate chop rendered %d dark frames"
                % (label, dark))
        gated = sum(1 for p, l, _r in rows if 2.9 <= p <= 3.3
                    and l[SWITCH] == 0)
        g.check(gated >= 1, "%s: the gate burst never gated" % label)
        # crossed at 4.0 puts each head past centre
        _p, l, r = at(4.5)
        g.check(l[POS_X] > 90 and r[POS_X] < 40,
                "%s: symmetry crossed did not reach the wire (%d/%d)"
                % (label, l[POS_X], r[POS_X]))
        # a unit-addressed lit=0 darkens ONLY that unit
        _p, l, r = at(7.1)
        g.check(l[SWITCH] == ON and r[SWITCH] == 0,
                "%s: the per-unit lit excursion darkened the wrong head "
                "(L=%d R=%d)" % (label, l[SWITCH], r[SWITCH]))
        # size_follow is the size lane under another name
        moved = min(l[SIZE] for p, l, _r in rows if 8.9 <= p <= 9.2)
        g.check(moved < base, "%s: the size_follow lane rendered nothing"
                % label)
        g.check(la.STATS["unverified_refused"] == 0
                and la.STATS["gate_refused"] == 0,
                "%s: the loader's own schedule was refused: %r"
                % (label, la.refusals()))
        return rows

    rows_fake = drive(FakeSchedule(events, states, pals), "duck-typed")

    # ...and the loader's REAL type, byte for byte the same.
    try:
        from show.timecode import ExpandedEvent, LaserSchedule
    except Exception as e:                                     # noqa: BLE001
        print("        NOTE: show.timecode did not import (%r) - the real "
              "producer type was not exercised this run." % (e,))
        return
    real = []
    for i, f in enumerate(events):
        try:
            real.append(ExpandedEvent(seq=i, src=0, t_s=f.t_s,
                                      track="lasers", dim=f.dim,
                                      value=f.value, unit=f.unit,
                                      dur_s=f.dur_s, kind="gesture",
                                      hz=f.hz, env=tuple(f.env),
                                      label=f.label))
        except TypeError as e:
            g.check(False, "ExpandedEvent's fields moved: %r" % (e,))
            return
    try:
        sch = LaserSchedule(song="interop", lead_s=0.075, events=tuple(real),
                            states=states, palettes=pals)
    except TypeError as e:
        g.check(False, "LaserSchedule's fields moved: %r" % (e,))
        return
    rows_real = drive(sch, "show.timecode")
    g.check([(l, r) for _p, l, r in rows_fake]
            == [(l, r) for _p, l, r in rows_real],
            "the real producer type and the duck-typed stand-in rendered "
            "DIFFERENT bytes - the adapter is reading something it should "
            "not be")


def group_14_fuzz(g: Group) -> None:
    """100k+ frames of random writes on EVERY channel. Zero frames violate
    any hard limit; zero CH1 edges above 10 Hz in any 1 s window."""
    frames = int(os.environ.get("LASER_FUZZ_FRAMES", "110000"))
    rnd = random.Random(0xF00D)
    ylo, yhi = y_band()
    xlo, xhi = xflip_band()
    invert = bool(getattr(cfg, "LASER_Y_INVERT", False))
    buf = {0: bytearray(512)}
    lasers = mk_lasers()
    bad = {"ch1_value": 0, "ch1_gate": 0, "ch4": 0, "ch6": 0, "ch9": 0,
           "ch11": 0, "ch12": 0, "ch13": 0, "ch14": 0, "speed": 0,
           "extent": 0}
    ring = [[] for _ in lasers]                  # CH1 edge times per unit
    ringr = [[] for _ in lasers]                 # ... and RISES only
    prev = [None for _ in lasers]
    worst_edges = 0
    worst_rises = 0
    t0 = time.perf_counter()
    for i in range(frames):
        now = BASE_T + i * DT
        armed = rnd.random() > 0.08              # sometimes gated off
        for u, las in enumerate(lasers):
            las.reset_defaults()
            las.set_gate(armed, rnd.random() < 0.03, 1.0 if armed else 0.0)
            mode = rnd.randrange(4)
            if mode == 0:                        # raw pokes on all 16
                for c in range(16):
                    las.ch[c] = rnd.randrange(256)
            elif mode == 1:                      # the setter API, extremes
                las.color(rnd.randrange(256), rnd.randrange(256))
                las.pattern(rnd.choice(("geo", "edge", "dots", "anim1",
                                        "anim2")), rnd.random())
                las.size(rnd.random() * 1.5 - 0.25)
                las.rotate_angle(rnd.random())
                if rnd.random() < 0.5:
                    las.rotate_speed(rnd.random(), rnd.random() < 0.5)
                las.pos(rnd.random() * 1.4 - 0.2, rnd.random() * 1.4 - 0.2)
                las.yflip(rnd.random() * 2.0)
                las.xflip(rnd.random())
                las.wave(rnd.random())
                las.draw(rnd.randrange(256))
                las.dynamics(rnd.randrange(256), rnd.random())
                las.on(rnd.random() < 0.6)
            elif mode == 2:                      # the gap-G1 attack
                las.on(i % 2 == 0)
                if rnd.random() < 0.2:
                    las.gate_pulse(rnd.randrange(1, 4000), now)
            else:                                # the sanctioned gate
                las.strobe(rnd.random() * 40.0, now)
                if rnd.random() < 0.3:
                    las.ch[rnd.randrange(16)] = rnd.randrange(256)
            las.blit(buf)
            raw = las_bytes(buf, las)
            if raw[SWITCH] not in (0, ON):
                bad["ch1_value"] += 1
            if raw[SWITCH] != 0 and not (las.armed and las.emit_ok):
                bad["ch1_gate"] += 1
            if raw[GROUP] >= 192:
                bad["ch4"] += 1
            if raw[DYN] > 1:
                bad["ch6"] += 1
            if raw[SCALE] != 0:
                bad["ch9"] += 1
            if not xlo <= raw[XFLIP] <= xhi:
                bad["ch11"] += 1
            if raw[YFLIP] > 127:
                bad["ch12"] += 1
            if raw[POS_X] > 127:
                bad["ch13"] += 1
            if not ylo <= raw[POS_Y] <= yhi:
                bad["ch14"] += 1
            for c in SPEED_CHANNELS:
                if raw[c] > SPEED_CEILING:
                    bad["speed"] += 1
                    break
            s2, y2 = extent_apply(raw[ROTATE], raw[GROUP], raw[PATTERN],
                                  raw[SIZE], raw[POS_Y], (ylo, yhi), invert)
            if s2 != raw[SIZE] or y2 != raw[POS_Y]:
                bad["extent"] += 1
            v = raw[SWITCH]
            if prev[u] is not None and v != prev[u]:
                for r, keep in ((ring[u], True), (ringr[u], v != 0)):
                    if not keep:
                        continue
                    r.append(now)
                    while r and now - r[0] >= 1.0 - 1e-9:
                        r.pop(0)
                if len(ring[u]) > worst_edges:
                    worst_edges = len(ring[u])
                if len(ringr[u]) > worst_rises:
                    worst_rises = len(ringr[u])
            prev[u] = v
    dt = time.perf_counter() - t0
    for k, n in sorted(bad.items()):
        g.check(n == 0, "fuzz: %d of %d frames violated %s" % (n, frames, k))
    # The 10 Hz ceiling is a GATE CYCLE rate, and a cycle is one rise.
    g.check(worst_rises <= 10,
            "fuzz: %d CH1 gate cycles inside a 1 s window - above the 10 Hz "
            "photosensitivity ceiling" % worst_rises)
    # Counting raw edges, the same 10 cycles show as at most 2*10 + 1: the
    # trailing fall of a cycle whose rise sits just outside the window.
    g.check(worst_edges <= 21,
            "fuzz: %d CH1 edges inside a 1 s window (> 2*10+1)" % worst_edges)
    print("        fuzz: %d frames x %d units in %.1f s; worst 1 s window "
          "%d gate cycles / %d edges (ceiling 10 Hz); %d rises refused"
          % (frames, len(lasers), dt, worst_rises, worst_edges,
             sum(l.edge_refused for l in lasers)))


def group_15_live_calibration(g: Group) -> None:
    """THE ROOM THAT IS ACTUALLY PATCHED.

    Groups 6 and 7 fixture the envelope's calibration so their worked
    examples stay meaningful. This group does the opposite: it reads
    whatever config.py says TODAY — the user's measured band, their
    measured extent table, their bench tag sheet, their bench json — and
    asserts the INVARIANTS, the statements that must hold in any room:

      A. the extent rule never lets a lit pattern hang below the band
         floor, on either regime, at any angle or spin;
      B. it never crushes a lit pattern below LASER_EXTENT_MIN_SIZE (a
         zero-scan dot is a hot beam, which is the worse hazard);
      C. it is a FIXPOINT — blit() re-derives the rule from the output
         bytes every frame, so a rule that moved on its own output would
         walk a held statement down to nothing;
      D. every refusal the gate makes carries a usable reason; and
      E. the bench json's names resolve to the bytes the user verified —
         including the ones the bench session RENAMED.
    """
    ylo, yhi = y_band()
    span = max(1, yhi - ylo)
    invert = bool(getattr(cfg, "LASER_Y_INVERT", False))
    min_size = float(getattr(cfg, "LASER_EXTENT_MIN_SIZE", 0.08))
    min_byte = int(min(0.2, min_size) * 255)
    table = lz._extent_table()
    g.check(len(table) >= 1 and all(0.02 <= hs <= 2.0 for _d, hs in table),
            "the live LASER_EXTENT_RULE is not a usable table: %r" % (table,))
    print("        live calibration: CH14 %d-%d (%d steps, 0 = %s), extent "
          "table %s" % (ylo, yhi, span, "up" if invert else "down",
                        ", ".join("%.2f/%.3f" % r for r in table)))

    def y_norm(b):
        yn = (max(ylo, min(yhi, b)) - ylo) / float(span)
        return 1.0 - yn if invert else yn

    # ── A/B/C: sweep the whole rule on the LIVE band and table ────────
    ents = la.bench_table().get("patterns") or {}
    sels = [("geo", 7), ("geo", 12), ("edge", 51), ("geo", 158),
            ("dots", 51), ("geo", 217), ("edge", 200)]
    for _name, ent in sorted(ents.items()):
        grp = str(ent.get("group", "")).lower()
        if grp in lz.GROUP_BANDS and not grp.startswith("anim"):
            sels.append((grp, int(ent.get("sel_byte", 51))))
    rots = (0, 4, 8, 15, 27, 40, 63, 90, 127, 128, 160, 200, 220)
    worst = None
    for grp, sel in sorted(set(sels)):
        lo, hi = lz.GROUP_BANDS[grp]
        gb = (lo + hi) // 2
        interim = lz._extent_interim(gb, sel)
        # P0-2: a TALL select has height at angle 0, so "parked" stops
        # meaning "exempt" for it and the half-span it is charged is the
        # larger of the rotation's and its own.
        hs_flat = lz._extent_flat_half_span(gb, sel)
        for rot in rots:
            dev = lz._rotate_dev(rot)
            hs = max(lz._extent_half_span(dev), hs_flat)
            parked = (dev <= lz._EXTENT_DEV_TOL and rot < 128
                      and hs_flat <= lz._extent_half_span(0.0) + 1e-9)
            for size_b in (255, 200, 140, 89, 40, 20, 0):
                for y_b in (ylo, ylo + span // 3, ylo + 2 * span // 3, yhi):
                    s2, y2 = extent_apply(rot, gb, sel, size_b, y_b,
                                          (ylo, yhi), invert)
                    where = ("%s:%d rot=%d size=%d y=%d"
                             % (grp, sel, rot, size_b, y_b))
                    # C. the fixpoint: blit() re-runs this every frame
                    s3, y3 = extent_apply(rot, gb, sel, s2, y2, (ylo, yhi),
                                          invert)
                    g.check((s3, y3) == (s2, y2),
                            "%s: the rule moved on its own output "
                            "(%d,%d)->(%d,%d)" % (where, s2, y2, s3, y3))
                    g.check(s2 <= size_b and ylo <= y2 <= yhi,
                            "%s: the rule RAISED the size or left the band "
                            "(%d,%d)" % (where, s2, y2))
                    # B. never crushed into a hot beam
                    if size_b >= min_byte:
                        g.check(s2 >= min_byte,
                                "%s: crushed to %d, below the "
                                "LASER_EXTENT_MIN_SIZE floor %d"
                                % (where, s2, min_byte))
                    if size_b == 0 or parked:
                        continue      # dark, or parked flat: no rule
                    # A. the floor. The one documented exception is the
                    # min-size floor itself: once the cap has taken the
                    # pattern down to the hot-beam floor, the residual
                    # overhang is the exposure §8.5 accepted rather than
                    # concentrating the whole beam into a zero-scan dot.
                    yn, sn = y_norm(y2), s2 / 255.0
                    dip = yn - hs * sn
                    allow = (hs * min_size + 0.01) if sn <= min_size + 0.02 \
                        else 0.0
                    if worst is None or dip < worst[0]:
                        worst = (dip, where)
                    g.check(dip >= -0.02 - allow,
                            "%s: hangs %.3f below the band floor (y_norm "
                            "%.2f, size %.2f, dev %.2f, half_span %.2f) — "
                            "the measured table is what the room IS"
                            % (where, dip, yn, sn, dev, hs))
                    if interim:
                        g.check(s2 <= int(lz._EXTENT_INTERIM_SIZE * 255) + 1
                                and yn >= lz._EXTENT_INTERIM_MIN_Y - 0.03,
                                "%s: an UNMEASURED rotated select escaped "
                                "the interim pair (size %d, y_norm %.2f)"
                                % (where, s2, yn))
    if worst is not None:
        print("        worst overhang on the live table: %.3f at %s"
              % (worst[0], worst[1]))

    # worst_dev_size_cap is the AUTHORING door onto the same arithmetic
    # (AUTHORING.md): a size authored AT the cap must survive the whole
    # rotation, or authoring to the door is a lie.
    for y in (0.2, 0.4, 0.6, 0.8, 1.0):
        cap = lz.worst_dev_size_cap(y, 1.0)
        g.check(cap >= min_size,
                "worst_dev_size_cap(%.1f) = %.3f, under the hot-beam floor"
                % (y, cap))
        for spin in (0.05, 0.3, 0.6):
            p = la.preview_state({"pattern": "fan", "color": "red",
                                  "size": cap, "y": y, "spin": spin})
            g.check(abs(p["size_rendered"] - cap) <= 0.05,
                    "a size authored AT worst_dev_size_cap(%.2f)=%.3f still "
                    "rendered %.3f at spin %.2f — the authoring door and the "
                    "rule disagree" % (y, cap, p["size_rendered"], spin))

    # ── D. every refusal names a reason ───────────────────────────────
    for name in sorted(ents):
        _g2, _s2, _x2, ok, why = la.resolve_pattern(name)
        g.check(len(str(why)) >= 10,
                "pattern %r resolves with no reason: %r" % (name, why))
        if not ok:
            v = la.validate_schedule(
                sched([state(0.0, **dict(LIT, pattern=name))]))
            g.check(any(name in e for e in v["errors"]),
                    "the validator accepted refused pattern %r: %r"
                    % (name, v["errors"]))
    for name in sorted(la.bench_table().get("colors") or {}):
        _b, _ok, why = la.resolve_color(name)
        g.check(len(str(why)) >= 10,
                "colour %r resolves with no reason: %r" % (name, why))
    for name in sorted(la.bench_table().get("capabilities") or {}):
        _ok, why, _e = la.capability(name)
        g.check(len(str(why)) >= 10,
                "capability %r resolves with no reason: %r" % (name, why))
    _g2, _s2, _x2, ok, why = la.resolve_pattern("no_such_shape_at_all")
    g.check(not ok and "unknown pattern" in why,
            "an unknown name was not refused by name: %r" % why)

    # ── E. the bench session's names, including the RENAMES ───────────
    def sel_of(name):
        grp, sel, ext, ok, why = la.resolve_pattern(name)
        return grp, int(round(sel * 255)), ext, ok, why

    for name, grp, byte in (("line", "geo", 12), ("line_legacy", "geo", 7),
                            ("x_cross", "geo", 232), ("v_shape", "geo", 228),
                            ("two_lines", "geo", 220),
                            ("four_point_star", "geo", 92)):
        if not g.check(name in ents, "the bench table lost %r" % name):
            continue
        gr, b, _ext, ok, why = sel_of(name)
        g.check((gr, b) == (grp, byte),
                "%r resolves to %s byte %d; the bench says %s byte %d"
                % (name, gr, b, grp, byte))
        g.check(ok, "the bench-verified %r is refused: %s" % (name, why))
    g.check(sel_of("line")[1] != sel_of("line_legacy")[1],
            "`line` and `line_legacy` collapsed onto one byte — repointing "
            "`line` at the shape the user actually verified was the point")

    # the fan family the bench re-classed: every one of these edge bytes
    # has HEIGHT, so none of them may ride the flat exemption.
    fan_bytes = (20, 32, 40, 52, 60, 72, 120)
    seen_fan = set()
    for name, ent in sorted(ents.items()):
        if str(ent.get("group", "")).lower() != "edge":
            continue
        b = int(ent.get("sel_byte", -1))
        if b not in fan_bytes:
            continue
        seen_fan.add(b)
        g.check(str(ent.get("extent_class")) == "fanlike",
                "edge %d (%s) is classed %r — the bench measured the fan "
                "family as fanlike, and a fan riding the flat exemption is "
                "exactly the extent gap §8.5 is about"
                % (b, name, ent.get("extent_class")))
    g.check(seen_fan == set(fan_bytes),
            "the bench table is missing fan-family edge byte(s) %s"
            % sorted(set(fan_bytes) - seen_fan))

    # one byte, one name. The bench session RE-POINTED `line` from geo 7 to
    # geo 12 and kept the old byte as `line_legacy`; that pair is the only
    # sanctioned two-names situation, and they sit on DIFFERENT bytes.
    byte_names: dict = {}
    for name, ent in sorted(ents.items()):
        key = (str(ent.get("group", "")).lower(),
               int(ent.get("sel_byte", -1)))
        byte_names.setdefault(key, []).append(name)
    dups = {k: v for k, v in byte_names.items() if len(v) > 1}
    g.check(not dups,
            "two names share one byte: %s. Every select is a shape the user "
            "looked at once; two names on one byte means one of them was "
            "never seen." % dups)
    for name, ent in sorted(ents.items()):
        grp = str(ent.get("group", "")).lower()
        g.check(grp in lz.GROUP_BANDS,
                "%r names group %r, which is not a CH4 band" % (name, grp))
        g.check(0 <= int(ent.get("sel_byte", -1)) <= 255,
                "%r has no usable sel_byte: %r" % (name, ent.get("sel_byte")))
        g.check(str(ent.get("extent_class"))
                in ("fanlike", "tall", "line", "dot"),
                "%r has extent_class %r, which the rule cannot read"
                % (name, ent.get("extent_class")))

    # ── and the show's own carriers still render on this room ─────────
    for name in ("fan", "wide_fan", "line", "dots"):
        _gr, _b, _ext, ok, why = sel_of(name)
        g.check(ok, "the show's carrier %r is refused on the live "
                    "calibration: %s" % (name, why))

    # ══════════════════════════════════════════════════════════════════
    # P0-2 (gate 7): THE TALL HALF OF THE WHEEL
    # ══════════════════════════════════════════════════════════════════
    # The rule used to key on CH10 alone: `extent_apply` returned early
    # whenever the pattern was parked, because a beam fan IS flat at angle
    # 0. Every CLOSED shape the bench wheel unlocked - circles, polygons,
    # stars, frames, crosses, dot fields - hangs below its centre at angle
    # 0 exactly the way the rotated line does, and the critic measured
    # light 1.40 bands under the floor the user marked at the 1B slam.
    # Four claims, in the room that is actually patched:
    #   A. a TALL shape at angle 0 never puts light below the floor, at
    #      any authored size and any height in the band;
    #   B. a FLAT shape at angle 0 is byte-identical to what it was
    #      before the rule could read the wheel;
    #   C. the 15 legacy cues are byte-identical unless they write a tall
    #      select themselves; and
    #   D. every closed / 2-D shape in the table IS classed tall - the
    #      classification is the safety fix, so it is audited, not trusted.
    hs_flat_row = lz._extent_half_span(0.0)
    hs_deep = lz._extent_half_span(1.0)
    tall = sorted(n for n, e in ents.items()
                  if str(e.get("extent_class")) == "tall")
    flat = sorted(n for n, e in ents.items()
                  if str(e.get("extent_class")) != "tall")
    g.check(len(tall) >= 40,
            "only %d of %d bench shapes are classed tall - the wheel is "
            "mostly closed shapes, so this is a classification regression"
            % (len(tall), len(ents)))
    print("        P0-2: %d tall / %d flat selects; flat half-span "
          "%.3f vs %.3f bands" % (len(tall), len(flat), hs_flat_row, hs_deep))

    # A. the floor, at angle 0, for every tall shape
    worst_tall = None
    for name in tall:
        grp, sel, ext, ok, _why = sel_of(name)
        if not ok:
            continue
        lo, hi = lz.GROUP_BANDS[grp]
        gb, sb = (lo + hi) // 2, sel
        g.check(abs(lz._extent_flat_half_span(gb, sb) - hs_deep) <= 1e-9,
                "%r is classed tall but the rule charges it %.3f bands "
                "flat, not the table's %.3f"
                % (name, lz._extent_flat_half_span(gb, sb), hs_deep))
        for y in (0.0, 0.2, 0.4, 0.58, 0.75, 0.92, 1.0):
            for size in (1.0, 0.8, 0.66, 0.5, 0.3):
                p = la.preview_state({"pattern": name, "color": "white",
                                      "size": size, "y": y, "angle": 0.0})
                sn, yn = p["size_rendered"], p["y_rendered"]
                dip = yn - hs_deep * sn
                # the one documented exception, exactly as above: once the
                # cap has taken the shape to the hot-beam floor, the
                # residual overhang is the exposure 8.5 accepted rather
                # than concentrating the beam into a zero-scan dot.
                allow = (hs_deep * min_size + 0.01) \
                    if sn <= min_size + 0.02 else 0.0
                if worst_tall is None or dip < worst_tall[0]:
                    worst_tall = (dip, "%s y=%.2f size=%.2f" % (name, y, size))
                g.check(dip >= -0.02 - allow,
                        "%s at ANGLE 0, y %.2f, authored size %.2f renders "
                        "%.2f and hangs %.3f below the band floor - a closed "
                        "shape has height whether or not CH10 is rotated"
                        % (name, y, size, sn, dip))
                g.check(sn <= size + 1e-6,
                        "%s: the rule RAISED the authored size %.2f to %.2f"
                        % (name, size, sn))
        # a size authored AT the tall cap survives it (the authoring door)
        for y in (0.5, 0.75, 1.0):
            cap = lz.worst_dev_size_cap(y, 1.0)
            p = la.preview_state({"pattern": name, "color": "white",
                                  "size": cap, "y": y, "angle": 0.0})
            g.check(abs(p["size_rendered"] - cap) <= 0.05,
                    "%s authored AT worst_dev_size_cap(%.2f)=%.3f still "
                    "rendered %.3f at angle 0 - the authoring door and the "
                    "tall rule disagree" % (name, y, cap, p["size_rendered"]))
    if worst_tall is not None:
        print("        worst tall overhang at angle 0: %.3f at %s"
              % (worst_tall[0], worst_tall[1]))

    # B. a FLAT select at angle 0 is untouched - byte for byte
    for name in flat:
        grp, sel, _ext, ok, _why = sel_of(name)
        if not ok:
            continue
        lo, hi = lz.GROUP_BANDS[grp]
        gb = (lo + hi) // 2
        g.check(abs(lz._extent_flat_half_span(gb, sel) - hs_flat_row) <= 1e-9,
                "%r is not tall but the rule charges it %.3f bands flat"
                % (name, lz._extent_flat_half_span(gb, sel)))
        for size_b in (255, 200, 128, 40, 20, 0):
            for y_b in (ylo, ylo + span // 3, ylo + 2 * span // 3, yhi):
                out = extent_apply(0, gb, sel, size_b, y_b, (ylo, yhi),
                                   invert)
                g.check(out == (size_b, y_b),
                        "%r (%s) at angle 0 moved (%d,%d) -> %r; a flat "
                        "shape must render exactly what it always did"
                        % (name, grp, size_b, y_b, out))

    # C. the 15 legacy cues, A/B against the rule with no wheel to read
    def legacy_wire():
        buf = {0: bytearray(512)}
        out, wrote = [], {}
        for name in CUE_ORDER:
            lz.DUTY = lz._LaserDuty()
            lasers = mk_lasers()
            ctx = Ctx(lasers)
            cue = LASER_CUES[name]()
            ctx.show = frame(None)
            ctx.now, ctx.dt = BASE_T, DT
            cue.enter(ctx)
            for i in range(80):
                ctx.now = BASE_T + i * DT
                ctx.show = frame(None, beat_count=i // 8, pulse_count=i // 5,
                                 phrase_count=i // 32,
                                 beat_phase=(i % 8) / 8.0)
                for las in lasers:
                    las.reset_defaults()
                    las.set_gate(True, False, 1.0)
                render_cue(cue, ctx)
                for las in lasers:
                    las.blit(buf)
                    b = las_bytes(buf, las)
                    out.append((name, i, las.name, tuple(b)))
                    if lz._extent_classes().get(
                            (lz._group_name(b[GROUP]), b[PATTERN]),
                            ("", None))[0] == "tall":
                        wrote.setdefault(name, set()).add(
                            (lz._group_name(b[GROUP]), b[PATTERN]))
        return out, wrote

    after, tall_selects = legacy_wire()
    src, saved = lz.bench_table(), dict(lz._EXTENT_CLASS_CACHE)
    try:
        # the same rule with NOTHING classified tall: exactly the engine as
        # it shipped before P0-2, on the same calibration.
        lz._EXTENT_CLASS_CACHE.update(src=src, map={})
        before, _w = legacy_wire()
    finally:
        lz._EXTENT_CLASS_CACHE.update(saved)
        lz.DUTY = lz._LaserDuty()
    moved = sorted({a[0] for a, b in zip(after, before) if a[3] != b[3]})
    g.check(len(after) == len(before),
            "the legacy A/B renders are not comparable (%d vs %d frames)"
            % (len(after), len(before)))
    for name in moved:
        g.check(name in tall_selects,
                "legacy cue %r changed bytes under the tall rule without "
                "ever writing a tall select - the fan/line/dot cues must be "
                "byte-identical" % name)
    print("        legacy cues: %d of %d moved a byte under the tall rule%s"
          % (len(moved), len(CUE_ORDER),
             (" (%s - they draw %s)"
              % (", ".join(moved),
                 ", ".join(sorted("%s:%d" % s
                                  for n in moved
                                  for s in tall_selects.get(n, ())))))
             if moved else " - all 15 byte-identical"))

    # D. the classification audit: a closed shape may not be called flat
    CLOSED = ("circle", "ellipse", "elipse", "polygon", "triangle", "square",
              "diamond", "pentagon", "hexagon", "octagon", "star", "heart",
              "arch", "ring", "spiral", "flower", "snowflake", "clock",
              "frame", "propeller", "pinwheel", "hourglass",
              "vertices", "semicircle", "quarter", "cone", "plus",
              "x:", "cross", "grid", "stacked")
    OPEN_WORDS = ("fan", "beam")
    for name, ent in sorted(ents.items()):
        desc = str(ent.get("desc", "")).lower()
        cls = str(ent.get("extent_class"))
        looks_closed = any(w in desc or w in name for w in CLOSED)
        if looks_closed and not any(w in name for w in OPEN_WORDS):
            g.check(cls == "tall",
                    "%r is a closed / 2-D shape (%r) classed %r - that is "
                    "the P0-2 gap: the engine would treat it as a flat row "
                    "at angle 0 and let it hang below the floor"
                    % (name, desc[:60], cls))
        if cls == "tall":
            g.check(str(ent.get("extent_class_reason", "")).strip() != "",
                    "%r is classed tall with no recorded reason" % name)
    # and the beam-fan family is still FLAT - a tall fan would be a false
    # positive that costs the show half the size of its carrier
    for name in ("fan", "wide_fan", "fan_with_fill", "dashed_line_fan",
                 "finer_dashed_line_fan", "even_finer_dashed_line_fan",
                 "finest_dashed_line_fan", "two_dashed_line_fans",
                 "two_dashes_on_the_same_level", "line", "line_legacy",
                 "short_line", "dashed_line", "line_with_endpoints", "dots"):
        if name in ents:
            g.check(str(ents[name].get("extent_class")) != "tall",
                    "%r is a flat fan / line / dot row classed tall - the "
                    "carrier would lose half its size for nothing" % name)

    # the ESCAPE HATCH: a bench that measures one shape writes
    # `flat_half_span` on its entry and the class default gives way. It is
    # documented in the json's own _doc block, so it is tested, not
    # promised - a conservatively-tall wide rectangle must be relaxable by
    # a DATA edit, with no code change and nothing else moving.
    tbl = json.loads(json.dumps(la.bench_table()))
    tbl["patterns"]["wide_rectangle"]["flat_half_span"] = 0.30
    tmp = os.path.join(tempfile.gettempdir(), "test_la_flat_half_span.json")
    with io.open(tmp, "w", encoding="utf-8") as fh:
        json.dump(tbl, fh)
    try:
        with calibration(LASER_BENCH_TABLE=tmp):
            a = la.preview_state({"pattern": "wide_rectangle",
                                  "color": "white", "size": 1.0, "y": 0.5,
                                  "angle": 0.0})
            b = la.preview_state({"pattern": "star", "color": "white",
                                  "size": 1.0, "y": 0.5, "angle": 0.0})
            g.check(a["size_rendered"] > 0.9,
                    "a measured flat_half_span of 0.30 did not relax the "
                    "class default (rendered %.3f at y 0.5)"
                    % a["size_rendered"])
            g.check(abs(b["size_rendered"] - 0.5 / hs_deep) <= 0.01,
                    "an override on ONE entry moved another shape "
                    "(star rendered %.3f)" % b["size_rendered"])
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    back = la.preview_state({"pattern": "wide_rectangle", "color": "white",
                             "size": 1.0, "y": 0.5, "angle": 0.0})
    g.check(abs(back["size_rendered"] - 0.5 / hs_deep) <= 0.01,
            "the override leaked out of its `with` block (%.3f)"
            % back["size_rendered"])

    # the chop gate asks about the shape FAMILY, and `tall` was carved out
    # of `fanlike` for the SIZE rule only: folding it back is what keeps a
    # fan -> saw_wheel chop legal.
    g.check(la.extent_family("tall") == la.extent_family("fanlike")
            == "fanlike",
            "extent_family no longer folds tall into fanlike - every chop "
            "between a fan carrier and a closed shape is refused")
    for c in ("line", "dot"):
        g.check(la.extent_family(c) == c,
                "extent_family moved %r out of its own family" % c)



def group_16_fan_bounce(g: Group) -> None:
    """G13 THE FAN BOUNCE, on the wire (user, 2026-08-22: "bouncing fans up
    and down quickly for pulsations/beats for edm").

    The point of failure this group exists for is the diagnosis's root
    cause #3 one dimension over: CH14's authorable band is 24 bytes
    (LASER_Y_MIN..LASER_Y_MAX), so a y ramp with more steps than bytes is
    a gesture that validates, dispatches, and puts nothing on the wire.
    So the whole path is driven here — the show LOADER expands the macro,
    adapt_producer translates it, the real `authored` cue renders it, and
    the bytes come back out of a universe buffer.

    It also proves the claim the macro's own doc makes: y is the ONE
    dimension the symmetry pair rule does not touch (_render_unit passes x
    through sym_pair_x and angle through sym_pair_angle and writes y
    straight into pos_room), so a per-unit bounce is room space under
    `crossed`, where a per-unit x op is not even loadable.
    """
    try:
        from show import timecode as tc
    except Exception as e:                                     # noqa: BLE001
        print("        NOTE: show.timecode did not import (%r) - the fan "
              "bounce was not exercised this run." % (e,))
        return

    tmp = tempfile.mkdtemp(prefix="fanbounce_")

    def show(gest, *, y=0.60, pattern="fan", symmetry="mirror", size=0.5,
             name="fb"):
        body = {
            "song": "fanbounce", "source_file": "music/none.wav",
            "duration_s": 60.0,
            "grid": {"bpm": BPM, "downbeat0_s": 0.0, "beats_per_bar": 4,
                     "constant": True},
            "hard_lock": {"confirm_n": 1, "tol_ms": 60,
                          "anchors": [{"t": 4.0, "feature_note": "x"}]},
            "cues": [
                {"at": {"bar": 0}, "label": "arm", "track": "lasers",
                 "action": "arm", "params": {"on": True}},
                {"at": {"bar": 0}, "label": "pin", "track": "lasers",
                 "action": "dim", "params": {"level": 1.0}},
                {"at": {"bar": 1}, "label": "statement", "track": "lasers",
                 "action": "state",
                 "params": {"unit": "both", "lit": True, "pattern": pattern,
                            "color": "red", "size": size, "x": 0.5, "y": y,
                            "angle": 0.0, "symmetry": symmetry}},
                {"at": {"bar": 3}, "label": "bounce", "track": "lasers",
                 "action": "gesture", "params": dict(gest)}]}
        p = os.path.join(tmp, "%s.timecode.json" % name)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(body, fh)
        return tc.load_show(p, expectations="off")

    def y_raw(v):
        probe = ZQ03251Laser(name="probe", universe=0, addr=1)
        probe.pos(0.5, float(v))
        return probe.ch[POS_Y]

    lo, hi = y_band()
    t0 = 3.0 * 4.0 * BEAT_S            # bar 3 is where the gesture sits
    span_s = 2.0

    # ── 1. the default bounce reaches the wire, step by step ────────
    la.reset_stats()
    s = show({"kind": "fan_bounce"}, name="default")
    rows, _cue, _l = run_schedule(s.schedule, span_s, t0=t0 - 0.5)
    seen = [l[POS_Y] for _p, l, _r in rows]
    want = sorted({y_raw(e.value) for e in s.expanded if e.dim == "y"})
    got = sorted(set(seen))
    g.check(set(want) <= set(got),
            "the bounce did not reach the wire: authored CH14 %r, the wire "
            "carried %r" % (want, got))
    g.check(len(want) >= 4,
            "a bounce must be more than three distinct CH14 bytes on a "
            "%d-byte band, or it is a jump: %r" % (hi - lo, want))
    g.check(min(want) == y_raw(0.20) and max(want) == y_raw(0.60),
            "the bounce must SNAP to `to` and climb back to the statement: "
            "CH14 %d..%d" % (min(want), max(want)))
    g.check(all(lo <= b <= hi for b in seen),
            "every rendered CH14 byte must sit inside the calibrated band "
            "%d..%d: %r" % (lo, hi, sorted(set(seen))[:8]))
    # a flat parked fan is returned UNTOUCHED by extent_apply, so the
    # aperture must hold still while the beam travels
    sizes = {l[SIZE] for _p, l, _r in rows}
    g.check(len(sizes) == 1,
            "CH8 moved while CH14 bounced under a FLAT statement — the "
            "extent rule must return a parked fan untouched: %r"
            % sorted(sizes))
    g.check(la.STATS["gate_refused"] == 0
            and la.STATS["unverified_refused"] == 0
            and la.STATS["travel_clamped"] == 0,
            "the bounce was refused somewhere: %r" % (la.refusals(),))

    # ── 2. both units bounce together on a `both` op ─────────────────
    lseq = [l[POS_Y] for _p, l, _r in rows]
    rseq = [r[POS_Y] for _p, _l, r in rows]
    g.check(lseq == rseq,
            "a `both` y op must land identically on both heads (y is never "
            "mirrored): L %r vs R %r" % (lseq[:6], rseq[:6]))

    # ── 3. per unit, under CROSSED — the trap x has and y does not ───
    s = show({"kind": "fan_bounce", "unit": "L"}, symmetry="crossed",
             name="perunit")
    rows, _cue, _l = run_schedule(s.schedule, span_s, t0=t0 - 0.5)
    lmove = len({l[POS_Y] for _p, l, _r in rows})
    rmove = len({r[POS_Y] for _p, _l, r in rows})
    g.check(lmove >= 4 and rmove == 1,
            "under `crossed` a unit-addressed y op is ROOM SPACE and must "
            "move L only (L had %d distinct CH14 values, R had %d)"
            % (lmove, rmove))

    # ── 4. four bounces on four beats ────────────────────────────────
    s = show({"kind": "fan_bounce_x4"}, name="x4")
    rows, _cue, _l = run_schedule(s.schedule, 4.0 * BEAT_S + 0.5,
                                  t0=t0 - 0.25)
    floor = y_raw(0.20)
    hits, prev = 0, None
    for _p, l, _r in rows:
        if l[POS_Y] == floor and prev != floor:
            hits += 1
        prev = l[POS_Y]
    g.check(hits == 4,
            "fan_bounce_x4 must hit the floor of its bounce four times on "
            "the wire (got %d)" % hits)


def main() -> int:
    groups = [
        (1, "G1: the CH1 edge ceiling is structural", group_1_g1_edge_ceiling),
        (2, "G2: blit() clamps CH12/CH13 and bans CH4/CH6/CH9",
         group_2_g2_wire_clamps),
        (3, "gate_pulse: floor, ceiling, rate limit, refusal",
         group_3_gate_pulse),
        (4, "room space + the six symmetry modes", group_4_room_space),
        (5, "every primitive renders bytes (root cause #3)",
         group_5_renders_bytes),
        (6, "extent rule survives an angle sweep (L14)", group_6_extent),
        (7, "the bench gate: refused with a reason, unlocked by data",
         group_7_bench_gate),
        (8, "the pin: what 100 % means", group_8_pin),
        (9, "LASER_SCHEDULE_LEAD_S, re-measured", group_9_lead),
        (10, "schedule semantics: seek, canon, freeze, validation",
         group_10_schedule),
        (11, "a refused gate degrades to a size stab",
         group_11_gate_degradation),
        (12, "the 15 legacy cues still render", group_12_legacy),
        (13, "interop: the show loader's own schedule object",
         group_13_interop),
        (14, "fuzz: 100k+ frames, zero violations", group_14_fuzz),
        (15, "the LIVE calibration: extent invariants, refusal reasons, and "
             "the bench session's own names", group_15_live_calibration),
        (16, "G13 the FAN BOUNCE: CH14 on the wire, per unit, under "
             "crossed", group_16_fan_bounce),
    ]
    t0 = time.perf_counter()
    ok = True
    for num, title, fn in groups:
        grp = Group(num, title)
        try:
            fn(grp)
        except Exception as e:  # noqa: BLE001
            grp.check(False, "raised: %r" % (e,))
        ok = grp.report() and ok
    print("\nwall %.2f s" % (time.perf_counter() - t0))
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
