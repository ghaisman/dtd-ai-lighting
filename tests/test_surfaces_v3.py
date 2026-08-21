"""
tests/test_surfaces_v3.py — Team S5 quick checks (SONGBRAIN.md section 5).

Plain stdlib script, same doctrine as test_show_sim.py: no pytest, no rig, no
sockets. It drives the mover programs / laser cues / triangle renderer with a
synthetic v3 ShowFrame (a SimpleNamespace — the consumers are duck-typed by
contract) and asserts the SURFACE half of the v3 grammar:

  1. profile modulation — dnb's halftime chase/step clocks run measurably at
     HALF the default rate (line_wave crest, beat_step pops), and everything
     is bit-neutral on the default profile;
  2. soft drop (house_melodic) — zero strobe, zero white, zero snap on the
     movers; palette colour and no gate-strobe on the laser; no white strobe
     frames on the triangle;
  3. wub follower — during drop SUSTAIN with dubstep_bass, frame.wub drives
     the mover dimmer exactly (floor + span·wub) at the wub rate, and the
     laser size follows the same field;
  4. moments — render while young, expire on their own clock (unison_hit,
     spotlight, room_wave front-then-floor ordering, laser_statement gap);
  5. the gasp — movers, lasers and triangle all dark on the SAME beat;
  6. ceremony — trench strips the floor line (exact 0.5x at -12 bars, 0 by
     -8), convergence pulls the outer heads toward FOCUS by -0 bars;
  7. strobe budget — dnb's 6 s/song budget is metered locally: the sustain
     chains strobe early and fall silent once the budget is spent.

Run:  .venv\\Scripts\\python.exe tests\\test_surfaces_v3.py
"""
from __future__ import annotations

import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg                                               # noqa: E402
import numpy as np                                                 # noqa: E402

from dmx.laser import (LASER_CUES, ZQ03251Laser,                   # noqa: E402
                       extent_apply)
from dmx.mover_programs import MOVER_PROGRAMS, _focus              # noqa: E402
from effects.base import AudioState                                # noqa: E402
from effects.triangle import TriangleRenderer                      # noqa: E402
from show import palettes                                          # noqa: E402

BPM = 120.0
BEAT_S = 60.0 / BPM
DT = 0.025
PHRASE_BEATS = 4 * int(getattr(cfg, "PHRASE_BARS", 8))
BASE_T = 50000.0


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
class FakeHead:
    """A duck-typed head in PROGRAM space, plus the raw door.

    The raw setters are not decoration: under the two-band tilt model
    (CHOREOGRAPHY 8.6) the apron strip is a SECOND band that program space
    cannot express, and _aim(apron=True) refuses any head that cannot take
    a raw write — so a fake without them would silently render every apron
    gesture's fallback and the deployment groups would pass on nothing.
    `mid` marks a middle head: it has no 16-bit fine channel, which is
    exactly the test the module uses to keep the strip under the booth
    line's throw only."""

    def __init__(self, name: str, mid: bool = False) -> None:
        self.name = name
        self.snap = False
        self.pan = 0.5
        self.tilt = 0.5
        # Where the RAW door last put this head (None = never), in raw
        # mechanical fractions — the units the apron is recorded in.
        self.pan_raw = None
        self.tilt_raw = None
        self.dim = 0.0
        self.color = "white"
        self.gobo = "open"
        self.strobe = 0.0
        self.prism = False
        if not mid:
            self.PAN_FINE = 1              # the 16-bit booth beam's marker

    def set_pan_raw(self, v): self.pan_raw = float(v)       # noqa: E704
    def set_tilt_raw(self, v): self.tilt_raw = float(v)     # noqa: E704

    def set_pan(self, v):
        self.pan, self.pan_raw = float(v), None

    def set_tilt(self, v):
        self.tilt, self.tilt_raw = float(v), None
    def set_dimmer(self, v): self.dim = float(v)            # noqa: E704
    def set_color(self, c): self.color = c                  # noqa: E704
    def set_gobo(self, g): self.gobo = g                    # noqa: E704
    def set_strobe(self, r): self.strobe = float(r)         # noqa: E704
    def set_prism(self, on, rotate=0.0): self.prism = bool(on)  # noqa: E704


class Ctx:
    def __init__(self, n_front: int = 8, n_floor: int = 0,
                 lasers=None) -> None:
        front = [FakeHead("mh%d" % i) for i in range(n_front)]
        floor = [FakeHead("mid%d" % j, mid=True) for j in range(n_floor)]
        self.heads = front + floor
        self._zones = {"booth": front, "middle": floor}
        self.lasers = lasers if lasers is not None else []
        self.state = None
        self.show = None
        self.now = BASE_T
        self.dt = DT

    def zone(self, name):
        return self._zones.get(name, [])

    def front(self):
        return self._zones["booth"]

    def floor(self):
        return self._zones["middle"]


def frame(now: float, **kw) -> SimpleNamespace:
    """A v3 ShowFrame stand-in: every field the surfaces read, at its frozen
    default unless the test overrides it. now is absolute (BASE_T + t)."""
    t = now - BASE_T
    beats = int(t / BEAT_S)
    d = dict(t=now, beat_count=beats, last_beat_t=0.0, next_beat_t=0.0,
             beat_lead_ok=False, beat_phase=(t / BEAT_S) % 1.0, bpm=BPM,
             beat_reliable=True, pulse_count=beats,
             bar_count=beats // 4, beat_in_bar=beats % 4,
             phrase_count=beats // PHRASE_BEATS,
             phrase_pos=(t % (PHRASE_BEATS * BEAT_S)) / (PHRASE_BEATS * BEAT_S),
             section="steady", build_intensity=0.0, energy=0.5, loud=0.5,
             silent=False, drop_count=0, last_drop_t=0.0, drop_phase="none",
             drop_env=0.0, look="groove", palette=palettes.DEFAULT_PALETTE,
             mode="auto", laser_armed=True, grand_master=1.0, blackout=False,
             profile="default", timeline_conf=0.0, bars_to_drop=-1.0,
             drop_ceremony=0, moment="", moment_t0=0.0, wub=0.0,
             strobe_budget_left=-1.0, song_id="songA",
             # v4 (CHOREOGRAPHY 8) frozen defaults — inert unless overridden
             drop_bar=-1.0, drop_section_bars=-1.0, drop_block=-1,
             drop_fill=0.0, drop_arc="", drop_escalation=0)
    d.update(kw)
    return SimpleNamespace(**d)


def run(prog, ctx: Ctx, seconds: float, frame_fn, t0: float = 0.0):
    """Step a mover program over a synthetic timeline; yields (t, ctx)."""
    steps = int(seconds / DT)
    for i in range(steps):
        t = t0 + i * DT
        ctx.now = BASE_T + t
        ctx.dt = DT
        ctx.show = frame_fn(ctx.now, t)
        prog.render(ctx)
        yield t, ctx


def make_laser() -> ZQ03251Laser:
    las = ZQ03251Laser(name="l", universe=0, addr=1)
    las.armed = True
    las.emit_ok = True
    return las


def audio() -> AudioState:
    return AudioState(sample_smth=100.0, bpm=BPM, grid_confidence=0.9)


# ══════════════════════════════════════════════════════════════════════
def group_1_halftime(g: Group) -> None:
    """dnb halftime clocks are measurably HALF the default's."""
    # line_wave's crest phase rate (the once-per-bar dimmer wave).
    rates = {}
    for prof in ("default", "dnb"):
        prog = MOVER_PROGRAMS["line_wave"]()
        ctx = Ctx(8)
        prog.enter(ctx)
        adv, prev = 0.0, None
        for t, _ in run(prog, ctx, 10.0,
                        lambda now, t, p=prof: frame(now, profile=p)):
            ph = prog._ph.get("crest")
            if ph is not None:
                if prev is not None:
                    adv += (ph - prev) % 1.0
                prev = ph
        rates[prof] = adv / 10.0
    g.check(rates["default"] > 0.0, "line_wave crest never advanced")
    ratio = rates["default"] / max(1e-9, rates["dnb"])
    g.check(1.8 < ratio < 2.2,
            "dnb crest clock is not half rate: default %.3f vs dnb %.3f cyc/s"
            % (rates["default"], rates["dnb"]))

    # beat_step's per-beat size pop count halves under dnb.
    pops = {}
    for prof in ("default", "dnb"):
        cue = LASER_CUES["beat_step"]()
        las = make_laser()
        ctx = Ctx(0, lasers=[las])
        ctx.show = frame(BASE_T, profile=prof)
        cue.enter(ctx)
        n, seen = 0, None
        steps = int(16 * BEAT_S / DT)          # 16 beats
        for i in range(steps):
            t = i * DT
            ctx.now = BASE_T + t
            ctx.show = frame(ctx.now, profile=prof, phrase_pos=0.5)
            cue.render(ctx)
            if cue._pop_t != seen:
                if seen is not None:
                    n += 1
                seen = cue._pop_t
        pops[prof] = n
    g.check(pops["default"] >= 14,
            "beat_step barely popped on default: %d" % pops["default"])
    g.check(abs(pops["dnb"] * 2 - pops["default"]) <= 3,
            "dnb pops not half the default's: %d vs %d"
            % (pops["dnb"], pops["default"]))


def group_2_soft_drop(g: Group) -> None:
    """house_melodic soft drop: zero strobe, zero white, zero snap."""
    def drive(prof: str):
        prog = MOVER_PROGRAMS["drop_slam"]()
        ctx = Ctx(8, 4)
        prog.enter(ctx)
        strobes = whites = snaps = 0
        drop_t = BASE_T + 0.2

        def fr(now, t):
            age = now - drop_t
            if age < 0:
                ph, env = "none", 0.0
            elif age < float(cfg.DROP_HIT_S):
                ph, env = "hit", 1.0
            elif age < float(cfg.DROP_BURST_S):
                ph, env = "burst", 0.9
            else:
                ph, env = "tail", 0.5
            return frame(now, profile=prof, drop_phase=ph, drop_env=env,
                         last_drop_t=drop_t)
        for h in ctx.heads:
            h.snap = False
        for t, _ in run(prog, ctx, 3.0, fr):
            for h in ctx.heads:
                if h.strobe > 0.0:
                    strobes += 1
                if h.color == "white" and h.dim > 0.05:
                    whites += 1
                if h.snap:
                    snaps += 1
                h.snap = False
        return strobes, whites, snaps

    strobes, whites, snaps = drive("house_melodic")
    g.check(strobes == 0, "soft drop strobed %d head-frames" % strobes)
    g.check(whites == 0, "soft drop went white on %d head-frames" % whites)
    g.check(snaps == 0, "soft drop snapped %d times (bloom must GLIDE)" % snaps)
    # Sanity: the default profile still slams (white + strobe chase exist).
    strobes, whites, _snaps = drive("default")
    g.check(strobes > 0 and whites > 0,
            "default drop lost its slam (strobe %d, white %d) - the soft "
            "path leaked into the default profile" % (strobes, whites))

    # Laser: soft drop_burst = palette bloom, steady on, never the white slot.
    cue = LASER_CUES["drop_burst"]()
    las = make_laser()
    ctx = Ctx(0, lasers=[las])
    drop_t = BASE_T
    ctx.show = frame(BASE_T, profile="house_melodic")
    cue.enter(ctx)
    white_frames = off_frames = 0
    steps = int(2.5 / DT)
    for i in range(steps):
        t = i * DT
        ctx.now = BASE_T + t
        ph = "hit" if t < float(cfg.DROP_HIT_S) else "burst"
        ctx.show = frame(ctx.now, profile="house_melodic", drop_phase=ph,
                         drop_env=1.0, last_drop_t=drop_t)
        cue.render(ctx)
        if las.ch[las.COLOR] < 10:              # CH2 0-9 = the white band
            white_frames += 1
        if las.ch[las.SWITCH] == 0:
            off_frames += 1
    g.check(white_frames == 0,
            "soft laser drop hit the white band on %d frames" % white_frames)
    g.check(off_frames == 0,
            "soft laser drop gate-strobed / blanked on %d frames (must be a "
            "steady bloom)" % off_frames)

    # Triangle: soft drop has NO white strobe frames; default profile does.
    class StubWLED:
        def set_pixels(self, buf): pass                     # noqa: E704
        def set_all_segments_solid(self, cols): pass        # noqa: E704
        def set_power(self, on): pass                       # noqa: E704

    def tri_white_frames(prof: str) -> int:
        tri = TriangleRenderer(StubWLED(), cfg)
        import time as _time
        n = 0
        for i in range(int(2.0 / 0.05)):
            age = i * 0.05
            now = _time.perf_counter()
            ph = "hit" if age < float(cfg.DROP_HIT_S) else "burst"
            fr = frame(BASE_T, profile=prof, drop_phase=ph, drop_env=1.0,
                       last_drop_t=now - age)
            tri.update(audio(), frame=fr)
            buf = tri._buf[0].astype(int)
            if int(buf.min(initial=255, axis=None)) >= 250:
                n += 1                          # a full-white (slam) frame
        return n

    g.check(tri_white_frames("house_melodic") == 0,
            "triangle soft drop still strobes white")
    g.check(tri_white_frames("default") > 0,
            "triangle default drop lost its white strobe (harness broken?)")


def group_3_wub(g: Group) -> None:
    """SUSTAIN: frame.wub drives the mover dimmer + laser size at the wub
    rate (dim = floor + span*wub, exactly, on the lit chain)."""
    import math
    prog = MOVER_PROGRAMS["drop_slam"]()
    ctx = Ctx(8)                                # front only: odd/even chains
    prog.enter(ctx)
    wfloor = float(getattr(cfg, "SUSTAIN_WUB_FLOOR", 0.25))
    errs, frames = 0, 0

    def fr(now, t):
        wub = 0.5 + 0.5 * math.sin(2.0 * math.pi * 2.0 * t)   # 2 Hz wub
        return frame(now, profile="dubstep_bass", drop_phase="sustain",
                     drop_env=0.8, wub=wub, last_drop_t=BASE_T)
    for t, _ in run(prog, ctx, 3.0, fr):
        wub = 0.5 + 0.5 * math.sin(2.0 * math.pi * 2.0 * t)
        want = wfloor + (1.0 - wfloor) * wub
        got = max(h.dim for h in ctx.front())   # the lit chain group
        frames += 1
        if abs(got - want) > 1e-6:
            errs += 1
    g.check(frames > 100, "wub run rendered too few frames")
    g.check(errs == 0,
            "mover dimmer did not track the wub follower on %d/%d frames"
            % (errs, frames))

    # Laser size follows the same field: size = 0.35 + 0.60*wub — and then
    # the EXTENT RULE, which is structural, may lower it. Both halves are
    # asserted, because the two failure modes are opposite mistakes:
    #   * a follower that does not write CH8 is the bug this row was
    #     written for, so it is measured on a calibration where the rule
    #     cannot bind (the shipped placeholder band + table);
    #   * on the LIVE calibration the only thing allowed to move CH8 away
    #     from the authored value is extent_apply itself, byte for byte.
    # The 2026-08-21 bench measured a 12-step band and a 1.986 half-span at
    # vertical, and drop_burst's burst SPINS: the cap there is ~0.38, so a
    # 0.35..0.95 wub sweep arrives as a nearly flat 0.35. That is the room,
    # not a broken follower, and the room is what the second half proves.
    def wub_sizes():
        cue = LASER_CUES["drop_burst"]()
        las = make_laser()
        lctx = Ctx(0, lasers=[las])
        lctx.show = frame(BASE_T, profile="dubstep_bass")
        cue.enter(lctx)
        rows = []
        for i in range(int(2.0 / DT)):
            t = i * DT
            lctx.now = BASE_T + t
            wub = 0.5 + 0.5 * math.sin(2.0 * math.pi * 2.0 * t)
            lctx.show = frame(lctx.now, profile="dubstep_bass",
                              drop_phase="sustain", drop_env=0.8, wub=wub,
                              last_drop_t=BASE_T)
            cue.render(lctx)
            rows.append((int(min(1.0, 0.35 + 0.60 * wub) * 255),
                         list(las.ch)))
        return rows

    old_cal = {k: getattr(cfg, k, None) for k in
               ("LASER_Y_MIN", "LASER_Y_MAX", "LASER_Y_INVERT",
                "LASER_EXTENT_RULE")}
    try:
        cfg.LASER_Y_MIN, cfg.LASER_Y_MAX, cfg.LASER_Y_INVERT = 70, 127, False
        cfg.LASER_EXTENT_RULE = [(0.15, 0.05), (0.35, 0.25), (0.65, 0.40),
                                 (1.01, 0.50)]
        errs = sum(1 for want, ch in wub_sizes()
                   if abs(ch[ZQ03251Laser.SIZE] - want) > 2)
    finally:
        for k, v in old_cal.items():
            setattr(cfg, k, v)
    g.check(errs == 0,
            "laser size did not follow the wub on %d frames (on a "
            "calibration where the extent rule cannot bind)" % errs)

    # ...and on the room that is actually patched, CH8 is the authored
    # value with the structural rule applied — nothing else touches it.
    ylo = max(0, min(127, int(getattr(cfg, "LASER_Y_MIN", 70))))
    yhi = max(0, min(127, int(getattr(cfg, "LASER_Y_MAX", 127))))
    if yhi < ylo:
        ylo, yhi = yhi, ylo
    inv = bool(getattr(cfg, "LASER_Y_INVERT", False))
    errs, spread = 0, set()
    for want, ch in wub_sizes():
        capped, _y = extent_apply(ch[ZQ03251Laser.ROTATE],
                                  ch[ZQ03251Laser.GROUP],
                                  ch[ZQ03251Laser.PATTERN], want,
                                  ch[ZQ03251Laser.POS_Y], (ylo, yhi), inv)
        spread.add(ch[ZQ03251Laser.SIZE])
        if abs(ch[ZQ03251Laser.SIZE] - capped) > 2:
            errs += 1
    g.check(errs == 0,
            "on the live calibration CH8 is neither the wub value nor the "
            "wub value through extent_apply, on %d frames - something other "
            "than the structural rule is moving the size" % errs)
    print("        wub -> laser size on the live calibration: %d distinct "
          "CH8 value(s) over the sweep (the extent cap is what closes the "
          "gap between this and the authored 0.35-0.95)" % len(spread))


def group_4_moments(g: Group) -> None:
    """Moments render while young and expire on their own clock."""
    # unison_hit on drift (idle dims ~0.05-0.12 -> a 1.0 pop is unambiguous).
    prog = MOVER_PROGRAMS["drift"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    m_t0 = BASE_T + 1.0
    hit_dims, after_dims = [], []
    for t, _ in run(prog, ctx, 4.0,
                    lambda now, t: frame(now, moment="unison_hit",
                                         moment_t0=m_t0)):
        age = (BASE_T + t) - m_t0
        dim = max(h.dim for h in ctx.heads)
        if 0.0 <= age < BEAT_S * 0.9:
            hit_dims.append(dim)
        elif age > BEAT_S * 1.5:
            after_dims.append(dim)
    g.check(hit_dims and min(hit_dims) >= 0.99,
            "unison_hit did not pop every surface to full")
    g.check(after_dims and max(after_dims) < 0.5,
            "unison_hit never expired (max dim %.2f after the beat)"
            % (max(after_dims) if after_dims else -1))

    # spotlight: centre pair FOCUS white at full, everyone else dipped.
    prog = MOVER_PROGRAMS["line_wave"]()
    ctx = Ctx(8)
    prog.enter(ctx)
    m_t0 = BASE_T + 0.5
    mid_white = others_dipped = True
    seen = 0
    for t, _ in run(prog, ctx, 2.0,
                    lambda now, t: frame(now, moment="spotlight",
                                         moment_t0=m_t0)):
        age = (BASE_T + t) - m_t0
        if 0.5 * BEAT_S <= age < 4.0 * BEAT_S:
            seen += 1
            front = ctx.front()
            centre = [front[3], front[4]]
            if not all(h.color == "white" and h.dim >= 0.99 for h in centre):
                mid_white = False
            rest = [h for h in front if h not in centre]
            if max(h.dim for h in rest) > 0.35:
                others_dipped = False
    g.check(seen > 10, "spotlight window never sampled")
    g.check(mid_white, "spotlight centre pair not FOCUS white at full")
    g.check(others_dipped, "spotlight did not dip the rest of the line")

    # room_wave: the front line crests a half-bar BEFORE the floor line.
    prog = MOVER_PROGRAMS["drift"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    m_t0 = BASE_T + 0.5
    front_peak_t = floor_peak_t = None
    front_max = floor_max = 0.0
    for t, _ in run(prog, ctx, 5.0,
                    lambda now, t: frame(now, moment="room_wave",
                                         moment_t0=m_t0)):
        fd = max(h.dim for h in ctx.front())
        md = max(h.dim for h in ctx.floor())
        if fd > front_max:
            front_max, front_peak_t = fd, t
        if md > floor_max:
            floor_max, floor_peak_t = md, t
    g.check(front_max > 0.9 and floor_max > 0.9,
            "room_wave crest missing (front %.2f floor %.2f)"
            % (front_max, floor_max))
    if front_peak_t is not None and floor_peak_t is not None:
        lag = floor_peak_t - front_peak_t
        g.check(0.5 * BEAT_S < lag < 3.5 * BEAT_S,
                "room_wave floor crest lag %.2fs - not travelling booth->back"
                % lag)

    # laser_statement: the laser takes its own 1-beat gap, then re-arrives.
    cue = LASER_CUES["sky_fan"]()
    las = make_laser()
    lctx = Ctx(0, lasers=[las])
    lctx.show = frame(BASE_T)
    cue.enter(lctx)
    m_t0 = BASE_T + 0.5
    gap_dark = True
    relit = False
    for i in range(int(3.0 / DT)):
        t = i * DT
        lctx.now = BASE_T + t
        lctx.show = frame(lctx.now, moment="laser_statement", moment_t0=m_t0)
        cue.render(lctx)
        age = (BASE_T + t) - m_t0
        if 0.05 <= age < BEAT_S * 0.9 and las.ch[las.SWITCH] != 0:
            gap_dark = False
        if age > 1.2 * BEAT_S and las.ch[las.SWITCH] != 0:
            relit = True
    g.check(gap_dark, "laser_statement gap was not dark")
    g.check(relit, "laser never re-arrived after its statement gap")


def group_5_gasp(g: Group) -> None:
    """The gasp: movers, lasers, triangle all dark on the same beat."""
    m_t0 = BASE_T + 1.0
    # Movers (line_wave, both lines lit before the gasp).
    prog = MOVER_PROGRAMS["line_wave"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    lit_before = dark_inside = True
    for t, _ in run(prog, ctx, 2.5,
                    lambda now, t: frame(now, moment="gasp", moment_t0=m_t0)):
        age = (BASE_T + t) - m_t0
        peak = max(h.dim for h in ctx.heads)
        if -0.5 < age < -0.1 and peak < 0.2:
            lit_before = False
        if 0.05 <= age < BEAT_S * 0.9 and peak > 0.0:
            dark_inside = False
    g.check(lit_before, "room was already dark before the gasp (bad harness)")
    g.check(dark_inside, "movers not fully dark inside the gasp beat")

    # Laser.
    cue = LASER_CUES["beat_step"]()
    las = make_laser()
    lctx = Ctx(0, lasers=[las])
    lctx.show = frame(BASE_T)
    cue.enter(lctx)
    dark = True
    for i in range(int(2.5 / DT)):
        t = i * DT
        lctx.now = BASE_T + t
        lctx.show = frame(lctx.now, moment="gasp", moment_t0=m_t0,
                          phrase_pos=0.5)
        cue.render(lctx)
        age = (BASE_T + t) - m_t0
        if 0.05 <= age < BEAT_S * 0.9 and las.ch[las.SWITCH] != 0:
            dark = False
    g.check(dark, "laser CH1 stayed up inside the gasp beat")

    # Triangle: same beat, buffer fully black.
    class StubWLED:
        def set_pixels(self, buf): pass                     # noqa: E704
        def set_all_segments_solid(self, cols): pass        # noqa: E704
        def set_power(self, on): pass                       # noqa: E704
    import time as _time
    tri = TriangleRenderer(StubWLED(), cfg)
    now = _time.perf_counter()
    fr = frame(BASE_T, moment="gasp", moment_t0=now)   # age 0 -> inside
    fr.bpm = BPM
    tri.update(audio(), frame=fr)
    g.check(int(tri._buf[0].max(initial=0, axis=None)) == 0,
            "triangle not black inside the gasp beat")


def group_6_ceremony(g: Group) -> None:
    """Trench floor-strip and convergence, off bars_to_drop."""
    # Trench: floor dims are exactly 0.5x at -12 bars, 0 by -8 (ceremony 3).
    def floor_dims(btd: float) -> list:
        prog = MOVER_PROGRAMS["line_wave"]()
        ctx = Ctx(8, 4)
        prog.enter(ctx)
        out = []
        for t, _ in run(prog, ctx, 2.0,
                        lambda now, t, b=btd: frame(now, bars_to_drop=b,
                                                    drop_ceremony=3)):
            if t > 1.0:
                out.append([h.dim for h in ctx.floor()])
        return out

    base = floor_dims(-1.0)
    half = floor_dims(12.0)
    gone = floor_dims(8.0)
    ok_half = all(abs(b * 0.5 - h) < 1e-6
                  for rb, rh in zip(base, half) for b, h in zip(rb, rh))
    g.check(ok_half, "trench at -12 bars is not an exact 0.5x floor strip")
    g.check(all(d == 0.0 for row in gone for d in row),
            "floor line not fully stripped by -8 bars")
    g.check(any(d > 0.1 for row in base for d in row),
            "baseline floor was dark (bad harness)")

    # Convergence: by -0.5 bars the outer front head has glided to FOCUS.
    prog = MOVER_PROGRAMS["line_wave"]()
    ctx = Ctx(8)
    prog.enter(ctx)
    for t, _ in run(prog, ctx, 8.0,
                    lambda now, t: frame(now, bars_to_drop=0.5,
                                         drop_ceremony=2)):
        pass
    fp, ft = _focus(0, 8)
    h0 = ctx.front()[0]
    g.check(abs(h0.pan - fp) < 0.15 and abs(h0.tilt - ft) < 0.12,
            "outer head did not converge on FOCUS: pan %.2f (want %.2f) "
            "tilt %.2f (want %.2f)" % (h0.pan, fp, h0.tilt, ft))


def group_7_budget(g: Group) -> None:
    """dnb strobe budget (v4.2 §9.4: raised 6 -> 9 s/song) is metered
    locally in the sustain."""
    prog = MOVER_PROGRAMS["drop_slam"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    early = late = 0.0
    for t, _ in run(prog, ctx, 12.0,
                    lambda now, t: frame(now, profile="dnb",
                                         drop_phase="sustain", drop_env=0.8,
                                         last_drop_t=BASE_T)):
        s = sum(h.strobe for h in ctx.heads)
        if t < 3.0:
            early += s
        elif t > 10.0:
            late += s
    g.check(early > 0.0, "dnb sustain chains never strobed at all")
    g.check(late == 0.0,
            "strobe budget not enforced: still strobing %.1f after 10 s of "
            "a 9 s/song budget" % late)
    # And the default profile is unmetered (v2): no budget ever silences it.
    prog2 = MOVER_PROGRAMS["drop_slam"]()
    ctx2 = Ctx(8, 4)
    prog2.enter(ctx2)
    granted = 0.0
    for t, _ in run(prog2, ctx2, 9.0,
                    lambda now, t: frame(now, drop_phase="burst",
                                         drop_env=0.9, last_drop_t=BASE_T)):
        if t > 7.0:
            granted += sum(h.strobe for h in ctx2.heads)
    g.check(granted > 0.0,
            "default profile got budget-limited - v2 behaviour forked")


# ══════════════════════════════════════════════════════════════════════
# v4 groups (CHOREOGRAPHY.md section 8; annexes RA / RC / RD)
# ══════════════════════════════════════════════════════════════════════
def _track_motion(prog, ctx: Ctx, seconds: float, frame_fn,
                  settle: float = 0.2):
    """Drive a program and yield (t, per-head (rate_arc_per_s, lit, snap))
    rows measured on the COMMANDED FakeHead values, pre-'finalize' — the
    same discipline as sim group 8. Clears head.snap per frame."""
    prev = {}
    for t, _ in run(prog, ctx, seconds, frame_fn):
        rows = []
        for h in ctx.heads:
            p = prev.get(h.name)
            rate = (max(abs(h.pan - p[0]), abs(h.tilt - p[1])) / DT
                    if p is not None else 0.0)
            rows.append((h, rate, h.dim > 0.05 and not h.snap, h.snap))
            prev[h.name] = (h.pan, h.tilt)
            h.snap = False
        if t >= settle:
            yield t, rows


def group_8_license(g: Group) -> None:
    """8.1 — the three-tier motion license: groove programs never author
    past 0.5 arc/s lit; the CHASE arc's rake authors 0.9-1.15 arc/s lit
    frames that are NEVER in slew-clamp territory; licensed frames carry
    exactly ONE motion family."""
    # (a) groove ceiling unchanged: line_wave steady, look=groove.
    prog = MOVER_PROGRAMS["line_wave"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    worst = 0.0
    for t, rows in _track_motion(prog, ctx, 12.0,
                                 lambda now, t: frame(now)):
        for _h, rate, lit, _snap in rows:
            if lit:
                worst = max(worst, rate)
    g.check(worst <= 0.5 + 1e-6,
            "groove program authored %.3f arc/s lit (ceiling 0.5)" % worst)

    # (b) impact tier: drop_ride CHASE arc, rake block — lit frames reach
    # the 0.9-1.15 band and NEVER exceed 1.15 (so the 1.4 clamp is never
    # the thing shaping them).
    prog = MOVER_PROGRAMS["drop_ride"]()
    ctx = Ctx(8)
    prog.enter(ctx)
    fams = set()
    fast_lit = 0
    worst = 0.0

    def arc_frame(now, t):
        return frame(now, profile="big_room", look="impact",
                     drop_phase="sustain", drop_env=0.8, last_drop_t=BASE_T,
                     drop_arc="A", drop_block=2, drop_bar=18.0 + t / 2.0,
                     drop_fill=0.0, drop_escalation=1)
    for t, rows in _track_motion(prog, ctx, 8.0, arc_frame, settle=0.5):
        fams.add(prog._fam_granted)
        for _h, rate, lit, _snap in rows:
            if lit:
                worst = max(worst, rate)
                if rate > 0.55:
                    fast_lit += 1
    g.check(fast_lit > 100,
            "CHASE rake never exceeded the groove rate lit (%d fast frames)"
            % fast_lit)
    g.check(0.9 <= worst <= 1.15 + 1e-6,
            "CHASE rake peak lit rate %.3f arc/s - want inside [0.9, 1.15] "
            "(above = slew-clip territory, below = license unused)" % worst)
    g.check(fams == {"rake"},
            "licensed frames did not share one family: %r" % fams)

    # (c) coherence law directly: one family per frame, travel floor binds.
    p2 = MOVER_PROGRAMS["drift"]()
    p2._tier_max = 2
    p2._fam_granted = ""
    p2._fam_seen = set()
    g.check(p2._lic(2, "famA") == 2, "ceiling-2 grant refused")
    g.check(p2._lic(2, "famB") == 0,
            "a SECOND family got licensed in the same frame")
    g.check(p2._lic(2, "famA", travel=0.1) == 0,
            "travel < 0.3 arc got licensed (fast wiggle is the banned "
            "signature)")
    p2._tier_max = 0
    p2._fam_granted = ""
    g.check(p2._lic(2, "famA") == 0, "groove frame granted a fast tier")


def group_9_ride(g: Group) -> None:
    """RD R1 — the sustain ride: >= 90% of frames keep at least one head
    moving (>= 0.01 arc/s) across a full 32-bar CHASE arc, blocks and
    fills included."""
    prog = MOVER_PROGRAMS["drop_ride"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    bar_s = 4.0 * BEAT_S

    def arc_frame(now, t):
        bar = t / bar_s
        bib = bar % 8.0
        return frame(now, profile="big_room", look="impact",
                     drop_phase="sustain", drop_env=0.8, last_drop_t=BASE_T,
                     drop_arc="A", drop_block=int(bar // 8.0),
                     drop_bar=bar, drop_fill=max(0.0, bib - 7.0),
                     drop_escalation=1)
    total = moving = 0
    for t, rows in _track_motion(prog, ctx, 32.0 * bar_s, arc_frame,
                                 settle=0.5):
        total += 1
        if any(rate >= 0.01 for _h, rate, _lit, _snap in rows):
            moving += 1
    g.check(total > 1000, "ride run too short (%d frames)" % total)
    frac = moving / max(1, total)
    g.check(frac >= 0.90,
            "sustain ride any-head-moving %.1f%% (target >= 90%%)"
            % (100.0 * frac))


def group_10_arc_budget(g: Group) -> None:
    """8.7 — strobe seconds across a FULL 32-bar arc stay inside the
    profile budget, and the fill bars are the only strobe windows."""
    bar_s = 4.0 * BEAT_S

    def run_arc(profile: str, esc: int = 2, bars: float = 32.0) -> tuple:
        prog = MOVER_PROGRAMS["drop_ride"]()
        ctx = Ctx(8, 4)
        prog.enter(ctx)

        def arc_frame(now, t):
            bar = t / bar_s
            bib = bar % 8.0
            return frame(now, profile=profile, look="impact",
                         drop_phase="sustain", drop_env=0.8,
                         last_drop_t=BASE_T, drop_arc="B",
                         drop_block=int(bar // 8.0), drop_bar=bar,
                         drop_fill=max(0.0, bib - 7.0), drop_escalation=esc)
        strobe_s = 0.0
        off_fill = 0
        for t, _ in run(prog, ctx, bars * bar_s, arc_frame):
            hot = any(h.strobe > 0.0 for h in ctx.heads)
            for h in ctx.heads:
                h.snap = False
            if hot:
                strobe_s += DT
                if (t / bar_s) % 8.0 < 7.0:
                    off_fill += 1
        return strobe_s, off_fill

    spent, off_fill = run_arc("dubstep_bass")     # 14 s budget (v4.2 §9.4)
    g.check(spent > 2.0, "STROBE arc never strobed (%.1f s)" % spent)
    g.check(spent <= 14.0 + 2 * DT,
            "dubstep arc spent %.2f s of a 14 s budget" % spent)
    g.check(off_fill == 0,
            "%d strobe frames landed OUTSIDE fill bars" % off_fill)
    # dnb: 9 s budget (v4.2) against a 48-bar arc's ~12 s of fill demand —
    # the local meter must still BIND under the raised number.
    spent, _ = run_arc("dnb", bars=48)
    g.check(spent <= 9.0 + 2 * DT,
            "dnb arc spent %.2f s of a 9 s budget - the local meter is not "
            "binding" % spent)
    # E never strobes, escalation or not.
    prog = MOVER_PROGRAMS["drop_ride"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)

    def soft_frame(now, t):
        bar = t / bar_s
        return frame(now, profile="house_melodic", look="impact",
                     drop_phase="sustain", drop_env=0.8, last_drop_t=BASE_T,
                     drop_arc="E", drop_block=int(bar // 8.0), drop_bar=bar,
                     drop_fill=max(0.0, bar % 8.0 - 7.0), drop_escalation=2)
    hot = 0
    for t, _ in run(prog, ctx, 16.0 * bar_s, soft_frame):
        hot += sum(1 for h in ctx.heads if h.strobe > 0.0)
        for h in ctx.heads:
            h.snap = False
    g.check(hot == 0, "SOFT arc strobed on %d head-frames" % hot)


def group_11_apron(g: Group) -> None:
    """8.6 — APRON discipline, updated for two facts on the ground: the
    user's calibration session ARMED the zone (config 2026-08-18), and
    v4.2's down_matrix (§9.3) legitimately authors low tilt inside the
    calibrated window. So (a) asserts the AUTHOR-side discipline instead
    of unavailability: any commanded tilt below the crowd band carries
    the in-zone caps (dim <= DOWN_ZONE_DIM_CAP, strobe 0, prism off) —
    and with APRON UNAVAILABLE nothing may aim below the down band's own
    floor; (b) keeps the structural fixture-clamp checks verbatim."""
    import dmx.mover_programs as mp
    from dmx.fixtures import MovingHead, apron_available

    # (a) the CANOPY arc (which now carries scatter/down deck rows) obeys
    # the low-tilt author discipline on every below-band frame.
    # v4.3: "available" for an AUTHOR means reachable through the
    # calibrated arc, which is what _apron_prog answers (apron_available()
    # only says the flag is on and a zone was recorded). With the shipped
    # geometry unreachable, the C deck's low frames come from its
    # down_matrix row alone - which is why this walks the whole 4-row deck.
    avail = mp._apron_prog() is not None
    g.check(apron_available() or not avail,
            "the zone is reachable but the feature flag is off")
    bar_s = 4.0 * BEAT_S
    prog = MOVER_PROGRAMS["drop_ride"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)

    def c_frame(now, t):
        bar = t / bar_s
        return frame(now, profile="big_room", look="impact",
                     drop_phase="sustain", drop_env=0.8, last_drop_t=BASE_T,
                     drop_arc="C", drop_block=int(bar // 8.0), drop_bar=bar,
                     drop_fill=max(0.0, bar % 8.0 - 7.0), drop_escalation=2)
    bad = 0
    saw_low = 0
    for t, _ in run(prog, ctx, 40.0 * bar_s, c_frame):
        for h in ctx.heads:
            if h.tilt < mp.TILT_FLOOR - 1e-6:
                saw_low += 1
                ok = (h.dim <= mp.DOWN_DIM_CAP + 1e-6
                      and h.strobe == 0.0 and not h.prism)
                if not ok or (not avail
                              and h.tilt < mp.DOWN_TILT_LO - 1e-6):
                    bad += 1
            h.snap = False
    g.check(bad == 0,
            "CANOPY arc authored %d below-band frames outside the in-zone "
            "discipline (dim cap / no strobe / no prism%s)"
            % (bad, "" if avail else " / APRON unavailable"))
    g.check(saw_low > 0,
            "the C deck never reached its down_matrix row (9.3)")

    # (b) fixture clamp: with a zone recorded, flag OFF lifts the wire out
    # of the zone; flag ON caps dim/strobe/prism and auto-lifts on dwell.
    # The synthetic zone stays INSIDE the recorded box
    # (dmx/fixtures.RECORDED_APRON_*): config may narrow the geometry, never
    # widen it, so a test zone outside the recording is simply refused —
    # which is the rule under test, not a way around it.
    saved = {k: getattr(cfg, k, None) for k in
             ("MH_APRON_AVAILABLE", "MH_APRON_PAN_LO", "MH_APRON_PAN_HI",
              "MH_APRON_TILT_LO", "MH_APRON_TILT_HI", "MH_APRON_DWELL_S")}
    try:
        cfg.MH_APRON_PAN_LO, cfg.MH_APRON_PAN_HI = 0.55, 0.75
        cfg.MH_APRON_TILT_LO, cfg.MH_APRON_TILT_HI = 0.45, 0.55
        cfg.MH_APRON_DWELL_S = 0.5
        transit = float(getattr(cfg, "MH_APRON_TRANSIT_S", 0.9))

        def in_zone(head) -> bool:
            tf = head._read16(head._tilt_ch()) / 65535.0
            pf = head._read16(head._pan_ch()) / 65535.0
            return 0.55 <= pf <= 0.75 and 0.45 <= tf <= 0.55

        def command(head):
            head.set_pan_raw(0.65)
            head.set_tilt_raw(0.50)
            head.set_dimmer(1.0)
            head.set_strobe(0.5)
            head.set_prism(True, rotate=0.5)
            head.snap = True

        cfg.MH_APRON_AVAILABLE = False
        h = MovingHead(name="t", universe=0, addr=1, zone="booth")
        dark = True
        for _ in range(10):
            command(h)
            h.finalize(DT)
            dark = dark and h.ch[h.DIMMER] == 0 and h.ch[h.STROBE] == 0
        g.check(not in_zone(h),
                "flag OFF but the wire sat inside the down-tilt zone")
        g.check(dark, "flag OFF and the zone was commanded, yet the head lit "
                      "on the way through the forbidden gap")

        cfg.MH_APRON_AVAILABLE = True
        h = MovingHead(name="t2", universe=0, addr=1, zone="booth")
        command(h)
        h.finalize(DT)
        g.check(in_zone(h), "flag ON refused a legal in-zone frame")
        g.check(h.ch[h.DIMMER] <= int(0.4 * 255) + 1,
                "in-zone dimmer %d exceeds the 0.4 structural cap"
                % h.ch[h.DIMMER])
        g.check(h.ch[h.STROBE] == 0, "in-zone strobe byte nonzero")
        g.check(h.ch[h.PRISM] == 0, "in-zone prism byte nonzero")
        lifted = False
        for i in range(60):                       # 1.5 s >> 0.5 s dwell
            command(h)
            h.finalize(DT)
            if not in_zone(h):
                lifted = True
        g.check(lifted, "dwell auto-lift never fired past MH_APRON_DWELL_S")

        # The auto-lift under the TWO-BAND model: it leaves onto the SHOW
        # band (the nearest edge of it — every tilt in that band is
        # crowd-safe by construction, so nearest is also safest), it
        # crosses the forbidden gap in ONE frame because a slow crossing
        # is the unsafe one, and every frame of the crossing plus the
        # settling hold is DARK. The structural caps (dim 0.4 / strobe 0 /
        # prism 0) hold on every in-zone wire frame besides, even against a
        # program re-commanding the pose (and full dim/strobe/prism) every
        # single frame.
        h3 = MovingHead(name="t3", universe=0, addr=1, zone="booth")
        wire = []
        for i in range(80):                       # 2 s: dwell + lift + park
            command(h3)
            h3.finalize(DT)
            tf = h3._read16(h3._tilt_ch()) / 65535.0
            wire.append((tf, h3.ch[h3.DIMMER], h3.ch[h3.STROBE],
                         h3.ch[h3.PRISM]))
        tilts = [t for t, _d, _s, _p in wire]
        s_hi = max(float(cfg.MH_TILT_MIN), float(cfg.MH_TILT_MAX))
        g.check(min(tilts) <= s_hi + 1e-4,
                "the dwell lift never reached the SHOW band (min tilt "
                "%.4f > %.4f) - it parked in the gap or left the wrong way"
                % (min(tilts), s_hi))
        g.check(max(tilts) <= 0.55 + 1e-4,
                "the dwell lift moved the beam DEEPER than the wash aim "
                "(max tilt %.4f) - 'nearest edge' picked the deep boundary"
                % max(tilts))
        in_zone_rows = [(d, s, p) for t, d, s, p in wire
                        if 0.45 <= t <= 0.55]
        cap = int(0.4 * 255) + 1
        g.check(in_zone_rows and all(d <= cap and s == 0 and p == 0
                                     for d, s, p in in_zone_rows),
                "the structural caps let go on an in-zone frame (the lift "
                "used to skip the cap block)")
        gap_rows = [(d, s) for t, d, s, _p in wire if s_hi < t < 0.45]
        g.check(all(d == 0 and s == 0 for d, s in gap_rows),
                "%d LIT frame(s) with the beam in the forbidden gap - the "
                "one thing the two-band model exists to make impossible"
                % sum(1 for d, s in gap_rows if d or s))
        # The crossing itself: one frame, then the dark settling hold.
        cross = [i for i in range(1, len(tilts))
                 if (tilts[i] <= s_hi + 1e-4) != (tilts[i - 1] <= s_hi + 1e-4)]
        if g.check(bool(cross), "the wire never crossed between the bands"):
            k = cross[0]
            g.check(all(d == 0 for _t, d, _s, _p
                        in wire[k:k + int(transit / DT)]),
                    "the beam relit inside the %.2f s dark transit - the "
                    "head is still swinging across the crowd there"
                    % transit)
        jumps = [abs(tilts[i] - tilts[i - 1]) * 65535.0
                 for i in range(1, len(tilts))]
        slew = (DT * float(getattr(cfg, "MH_MAX_SLEW_PER_S", 1.4))
                * abs(cfg.MH_TILT_MAX - cfg.MH_TILT_MIN) * 65535.0) + 2.0
        g.check(max(jumps) > slew,
                "the dwell lift CRAWLED out of the zone: the biggest step "
                "was %.0f raw units against a %.0f budget, so the beam "
                "spent seconds inside the gap instead of frames"
                % (max(jumps), slew))
    finally:
        for k, v in saved.items():
            if v is None:
                if hasattr(cfg, k):
                    delattr(cfg, k)
            else:
                setattr(cfg, k, v)


def group_12_dark_move(g: Group) -> None:
    """8.2 — the catalog obeys the dark-move rule: across EVERY gesture
    block, any over-ceiling reposition happens dark or snapping; popcorn
    and volleys (the teleport moves) actually produce such snaps."""
    prog0 = MOVER_PROGRAMS["drop_ride"]()
    names = list(prog0.GESTURE_ORDER)
    g.check("rotor" not in names, "rank 18 rotor shipped before MID cal")
    teleports = {"popcorn": 0, "volley": 0}
    for name in names:
        prog = MOVER_PROGRAMS["drop_ride"]()
        ctx = Ctx(8, 4)
        prog.enter(ctx)
        prev = {}
        bad = 0
        snaps = 0
        for i in range(int(4.0 / DT)):
            t = i * DT
            ctx.now = BASE_T + t
            ctx.dt = DT
            ctx.show = frame(ctx.now, look="peak")
            prog.gesture_demo(ctx, name)
            for h in ctx.heads:
                p = prev.get(h.name)
                if p is not None and t > 0.2:
                    rate = max(abs(h.pan - p[0]), abs(h.tilt - p[1])) / DT
                    if rate > 1.15 + 1e-6:
                        if h.snap or h.dim <= 0.05:
                            snaps += 1
                        else:
                            bad += 1
                    elif rate > 0.5 + 1e-6 and h.dim > 0.05 and not h.snap:
                        # faster than groove while lit: must be licensed
                        if prog._fam_granted == "":
                            bad += 1
                prev[h.name] = (h.pan, h.tilt)
                h.snap = False
        g.check(bad == 0,
                "gesture %r broke the dark-move/license rule on %d "
                "head-frames" % (name, bad))
        if name in teleports:
            teleports[name] = snaps
    g.check(teleports["popcorn"] > 0,
            "popcorn never teleported (no dark snaps seen)")
    g.check(teleports["volley"] > 0,
            "volleys never leapfrogged (no dark snaps seen)")


# ══════════════════════════════════════════════════════════════════════
# v4.1 groups (TEAM R — ring recast + hero scheduling; CHOREOGRAPHY 8.2/
# 8.4/8.5, annexes RA rank 6/7/8/12/13/17 + RB M3/M8/M10 + RD R5)
# ══════════════════════════════════════════════════════════════════════

# (program, its ring look context, energy, lit tier ceiling in-context)
_NEW_PROGRAMS = (
    ("lazy_ballyhoo", "groove", 0.5, 0.5),
    ("pod_work",      "groove", 0.5, 0.5),
    ("beam_ladder",   "groove", 0.5, 0.5),
    ("ping_pong",     "peak",   0.85, 0.9),
    ("ballyhoo",      "peak",   0.85, 0.9),
    ("prism_rake",    "peak",   0.85, 0.9),
)


def _drive_program(name: str, look: str, energy: float, frames: int = 400,
                   n_front: int = 8, n_floor: int = 4):
    """Render `frames` frames of a registered program in a given look
    context; returns (rows, ctx) where each row is
    (t, [(head, rate_arc_per_s, lit, snap, dim), ...])."""
    prog = MOVER_PROGRAMS[name]()
    ctx = Ctx(n_front, n_floor)
    prog.enter(ctx)
    prev = {}
    rows = []
    for i in range(frames):
        t = i * DT
        ctx.now = BASE_T + t
        ctx.dt = DT
        ctx.show = frame(ctx.now, look=look, energy=energy)
        prog.render(ctx)
        row = []
        for h in ctx.heads:
            p = prev.get(h.name)
            rate = (max(abs(h.pan - p[0]), abs(h.tilt - p[1])) / DT
                    if p is not None else 0.0)
            row.append((h, rate, h.dim > 0.05 and not h.snap, h.snap, h.dim))
            prev[h.name] = (h.pan, h.tilt)
            h.snap = False
        rows.append((t, row))
    return rows, prog


def group_13_new_programs(g: Group) -> None:
    """v4.1 — every recast ring program renders 400 frames ALIVE in its
    own look context (lit, with real position or intensity life), and
    obeys its tier: lit motion inside the context ceiling there, and
    inside the groove 0.5 when the same program is driven on a groove
    frame (ring placement is the license context — a peak voice on a
    groove frame runs its groove-legal form, never a clipped one)."""
    for name, look, energy, ceil_arc in _NEW_PROGRAMS:
        try:
            rows, prog = _drive_program(name, look, energy)
        except Exception as e:  # noqa: BLE001
            g.check(False, "%s raised in %s context: %r" % (name, look, e))
            continue
        g.check(len(rows) == 400, "%s rendered %d/400 frames" % (name,
                                                                 len(rows)))
        lit_frames = sum(1 for _t, row in rows
                         if any(lit for _h, _r, lit, _s, _d in row))
        g.check(lit_frames >= 0.5 * len(rows),
                "%s is dark most of its context (%d/%d lit frames)"
                % (name, lit_frames, len(rows)))
        # alive = position life OR per-frame intensity life (beam_ladder's
        # walker is dark-snap + re-light — intensity is its motion).
        settle = [(t, row) for t, row in rows if t >= 0.5]
        moving = sum(1 for _t, row in settle
                     if any(r >= 0.01 for _h, r, _lit, _s, _d in row))
        dims = {}
        dim_active = 0
        for _t, row in settle:
            changed = False
            for h, _r, _lit, _s, d in row:
                if h.name in dims and abs(dims[h.name] - d) > 0.02:
                    changed = True
                dims[h.name] = d
            if changed:
                dim_active += 1
        alive = (moving >= 0.10 * len(settle)
                 or dim_active >= 0.10 * len(settle))
        g.check(alive,
                "%s reads static in its own context: %.0f%% frames moving, "
                "%.0f%% dimmer-active (the exact verdict v4.1 exists to fix)"
                % (name, 100.0 * moving / max(1, len(settle)),
                   100.0 * dim_active / max(1, len(settle))))
        # tier compliance in-context
        worst = max((r for _t, row in settle
                     for _h, r, lit, _s, _d in row if lit), default=0.0)
        g.check(worst <= ceil_arc + 0.02,
                "%s authored %.3f arc/s lit in %s (tier ceiling %.2f)"
                % (name, worst, look, ceil_arc))
        # ring-context clamp: the same program on a GROOVE frame stays
        # inside the groove lit rule — no fill-bar tier leaks to a cast.
        rows_g, _p = _drive_program(name, "groove", 0.5)
        worst_g = max((r for t, row in rows_g if t >= 0.5
                       for _h, r, lit, _s, _d in row if lit), default=0.0)
        g.check(worst_g <= 0.5 + 0.02,
                "%s authored %.3f arc/s lit on a groove frame (0.5 rule)"
                % (name, worst_g))
    # prism_rake actually engages the prism (the rig-doubling move).
    rows, _p = _drive_program("prism_rake", "peak", 0.85)
    prisms = sum(1 for _t, row in rows for h, *_ in row if h.prism)
    g.check(prisms > 0, "prism_rake never engaged the prism")


def group_14_scissor_hero(g: Group) -> None:
    """RB M3 / hero H2 — the scissor hero slot, both halves:
    (a) surface side: the scissor_hero moment freezes the movers on WALL
        at dim <= 0.15 (the supporting cast holds its breath);
    (b) Director side: a locked peak Director casts laser_cue='scissor'
        for exactly the designated phrase (phrase %% 4 == 3), publishes
        the scissor_hero moment, and folds the 40%% ceiling factor into
        room_dim — and releases all three when the phrase ends."""
    from dmx.mover_programs import _wall

    # (a) movers: WALL freeze at <= 0.15 under the moment.
    for name in ("center_bloom", "ballyhoo", "line_wave"):
        prog = MOVER_PROGRAMS[name]()
        ctx = Ctx(8, 4)
        prog.enter(ctx)
        m_t0 = BASE_T + 0.5
        late_dims = []
        late_pose_err = []
        for t, _ in run(prog, ctx, 6.0,
                        lambda now, t: frame(now, look="peak", energy=0.85,
                                             moment="scissor_hero",
                                             moment_t0=m_t0)):
            age = (BASE_T + t) - m_t0
            if age > 3.0:               # give the lit glide time to arrive
                late_dims.append(max(h.dim for h in ctx.heads))
                fr_heads = ctx.front()
                errs = []
                for i, h in enumerate(fr_heads):
                    wp, wt = _wall(i, len(fr_heads))
                    errs.append(max(abs(h.pan - wp), abs(h.tilt - wt)))
                late_pose_err.append(max(errs))
        g.check(late_dims and max(late_dims) <= 0.15 + 1e-6,
                "%s: supporting cast dim %.3f during the scissor hero "
                "(prescribed 0.15)" % (name, max(late_dims) if late_dims
                                       else -1.0))
        g.check(late_pose_err and max(late_pose_err) < 0.10,
                "%s: movers did not freeze on WALL during the hero (max "
                "pose error %.3f)" % (name, max(late_pose_err)
                                      if late_pose_err else -1.0))

    # (b) Director: the hero slot fires on the designated peak phrase.
    from show.director import Director, SongLockView

    class StubShared:
        state = None

        def snapshot(self):
            return self.state

    dur = 1200 / 2.0
    sbrain = {
        "schema_version": 1, "name": "HeroSong", "song_key": "herosong",
        "duration_s": dur,
        "grid": {"n_beats": 1200, "beats_per_bar": 4,
                 "grid_confidence": 0.95, "bpm_octave_confidence": 0.95,
                 "disputed": False},
        "bpm": {"global": BPM},
        "segments": [{"start": 0.0, "end": dur, "start_beat": 0,
                      "end_beat": 1200, "label": "chorus",
                      "section": "steady"}],
        "drops": [], "vibe": {"profile": "party_pop"},
        "palette": {"primary": "ultra", "secondary": "ocean",
                    "family": ["ultra", "ocean"]},
    }
    splan = {
        "schema_version": 1, "profile": "party_pop", "beats_per_bar": 4,
        "palette": {"primary": "ultra", "secondary": "ocean",
                    "family": ["ultra", "ocean"]},
        "opening_look": "peak",
        "sections": [{"start_beat": 0, "section": "steady",
                      "label": "verse", "look": "peak"}],
        "drops": [], "moments": [],
        "budgets": {"strobe_budget_s": 3.0},
    }

    class Lock:
        def view(self, now):
            return SongLockView(
                state="LOCKED", song_id="herosong", title="HeroSong",
                conf=0.95, pos_s=8.0 + (now - t0), scale=1.0,
                confirm_age_s=0.5, songbrain=sbrain, showplan=splan)

    from effects.base import AudioState as _AS
    t0 = 90000.0
    d = Director(StubShared())
    d.set_night_arc(0.6)
    d.attach_songlock(Lock())
    rows = []
    n = int(90.0 / DT)
    for i in range(n):
        now = t0 + i * DT
        t = now - t0
        beats = t * BPM / 60.0
        st = _AS(sample_raw=120.0, sample_smth=120.0, fft_magnitude=400.0,
                 beat_phase=beats % 1.0, bpm=BPM, grid_confidence=0.9,
                 next_beat_eta_s=(1.0 - beats % 1.0) * 60.0 / BPM,
                 beat_in_bar=int(beats) % 4, section="steady",
                 energy_low=72.0, energy_mid=60.0, energy_high=48.0)
        d._tick(st, now, DT)
        rows.append((now, d.snapshot()))
    every = max(2, int(getattr(cfg, "LASER_HERO_PHRASE_EVERY", 4)))
    hero = [(now, f) for now, f in rows if f.laser_cue == "scissor"]
    if not g.check(bool(hero), "the Director never cast the scissor hero "
                               "over 90 s of locked peak"):
        return
    # Carry-forward amendment: the hero's DURATION is one full phrase from
    # ARMING (the moment clock), so a cast may spill into the phrase after
    # its arming phrase — but each run must START on a designated phrase
    # (this harness is quiet locked peak, so no debt ever accrues and
    # carried starts cannot occur) and last at most 2 phrase indices.
    hero_phrases = sorted({f.phrase_count for _n, f in hero})
    runs = []
    for p in hero_phrases:
        if runs and p == runs[-1][-1] + 1:
            runs[-1].append(p)
        else:
            runs.append([p])
    g.check(all(r[0] % every == every - 1 for r in runs),
            "a scissor run started on a non-designated phrase: %r"
            % [r[0] for r in runs])
    g.check(all(len(r) <= 2 for r in runs),
            "a scissor run exceeded its one-phrase duration (spill > 1): %r"
            % runs)
    g.check(all(f.moment == "scissor_hero" for _n, f in hero),
            "hero cast without the supporting-cast moment")
    want_dim = float(getattr(cfg, "SCISSOR_HERO_CEILING_DIM", 0.4))
    g.check(all(abs(f.room_dim - want_dim) < 1e-6 for _n, f in hero),
            "hero room_dim not the prescribed ceiling factor %.2f: %r"
            % (want_dim, sorted({round(f.room_dim, 3) for _n, f in hero})))
    g.check(all(f.look == "peak" for _n, f in hero),
            "hero fired outside the peak look")
    # released after the phrase: ring cue back, moment gone, room_dim 1.0
    # (the ring is v4.4's 5-member peak cast — RB2 rec 2)
    t_end = hero[-1][0]
    peak_ring = ("beat_step", "fan_wipe", "dot_scan", "mirror_cross",
                 "gradient_line")
    after = [f for now, f in rows if now > t_end + 0.2]
    g.check(bool(after) and all(f.laser_cue in peak_ring
                                and f.moment != "scissor_hero"
                                and f.room_dim == 1.0 for f in after),
            "the hero did not release cleanly (cue/moment/room_dim)")
    # and the slot is priced: heroes are contiguous, not every phrase
    hero_phrases = sorted({f.phrase_count for _n, f in hero})
    all_phrases = sorted({f.phrase_count for _n, f in rows})
    g.check(len(hero_phrases) < len(all_phrases),
            "the hero owned every phrase - pricing/cadence is not binding")


def group_15_rehit_moment_clock(g: Group) -> None:
    """v4 review closures:
    (a) RD R2c — the re-hit ACCENT renders: movers pop white on the first
        beat and decay across the bar, the laser answers with a size pop,
        the triangle carries the white flash; it expires with its bar.
    (b) moment-clock authority — frame.moment_until (the Director's own
        octave-reconciled clock) outranks the surface's private bpm-derived
        duration table; without it the bpm table is still the fallback.
        This is the scissor-hero early-unfreeze regression: a double-time
        live bpm halved the mover-side window while the blades kept
        leading."""
    # (a) movers: drift idles dim, so the pop is unambiguous (group 4's rule)
    prog = MOVER_PROGRAMS["drift"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    m_t0 = BASE_T + 1.0
    hit_dims, after_dims = [], []
    for t, _ in run(prog, ctx, 4.0,
                    lambda now, t: frame(now, moment="re_hit",
                                         moment_t0=m_t0)):
        age = (BASE_T + t) - m_t0
        dim = max(h.dim for h in ctx.heads)
        if 0.0 <= age < BEAT_S * 0.9:
            hit_dims.append(dim)
        elif age > 4.5 * BEAT_S:           # past the 1-bar accent window
            after_dims.append(dim)
    g.check(hit_dims and min(hit_dims) >= 0.99,
            "re_hit did not pop the movers on its first beat (min %.2f) - "
            "the RD R2c accent renders as nothing again"
            % (min(hit_dims) if hit_dims else -1.0))
    g.check(after_dims and max(after_dims) < 0.5,
            "re_hit never expired (max dim %.2f after its bar)"
            % (max(after_dims) if after_dims else -1.0))

    # (a) laser: the overlay answers with a size pop for the first beat
    cue = LASER_CUES["sky_fan"]()
    las = make_laser()
    lctx = Ctx(0, lasers=[las])
    lctx.show = frame(BASE_T)
    cue.enter(lctx)
    sizes = {}
    for i in range(int(3.0 / DT)):
        t = i * DT
        lctx.now = BASE_T + t
        lctx.show = frame(lctx.now, moment="re_hit", moment_t0=m_t0)
        cue.render(lctx)
        age = (BASE_T + t) - m_t0
        if 0.05 <= age < BEAT_S * 0.9:
            sizes.setdefault("in", []).append(cue._ov_size)
        elif age > 1.5 * BEAT_S:
            sizes.setdefault("out", []).append(cue._ov_size)
    g.check(sizes.get("in") and min(sizes["in"]) > 1.0,
            "the laser overlay ignored re_hit (no size pop)")
    g.check(sizes.get("out") and max(sizes["out"]) == 1.0,
            "the laser re_hit pop never expired")

    # (a) triangle: white pop inside the first beat
    class StubWLED:
        def set_pixels(self, buf): pass                     # noqa: E704
        def set_all_segments_solid(self, cols): pass        # noqa: E704
        def set_power(self, on): pass                       # noqa: E704
    import time as _time
    tri = TriangleRenderer(StubWLED(), cfg)
    now = _time.perf_counter()
    fr = frame(BASE_T, moment="re_hit", moment_t0=now)   # age 0 -> inside
    fr.bpm = BPM
    tri.update(audio(), frame=fr)
    g.check(int(tri._buf[0].min(initial=255, axis=None)) >= 200,
            "triangle did not carry the re_hit white pop")

    # (b) moment_until outranks the bpm table: a double-time frame bpm
    # halves the table window, but the Director's clock holds the freeze.
    beat_fast = 60.0 / 200.0                 # what a 240 bpm frame clamps to
    table_dur = 4.0 * beat_fast * float(getattr(cfg, "PHRASE_BARS", 8))
    until = m_t0 + 2.0 * table_dur           # the Director's real window
    probe_age = table_dur + 2.0              # dead under the table, live
    #                                          under the moment clock
    prog = MOVER_PROGRAMS["line_wave"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    ctx.now = BASE_T + probe_age
    ctx.dt = DT
    ctx.show = frame(ctx.now, bpm=240.0, moment="scissor_hero",
                     moment_t0=m_t0, moment_until=until, look="peak",
                     energy=0.85)
    f = prog._read_show(ctx)
    prog._moment_sync(ctx, f)
    g.check(prog._m_name == "scissor_hero",
            "frame.moment_until did not hold the hero freeze past the "
            "bpm-table window (the movers unfreeze while the blades lead)")
    # ... and WITHOUT moment_until the bpm table still self-expires it
    ctx.show = frame(ctx.now, bpm=240.0, moment="scissor_hero",
                     moment_t0=m_t0, look="peak", energy=0.85)
    f = prog._read_show(ctx)
    prog._moment_sync(ctx, f)
    g.check(prog._m_name == "",
            "the bpm-table fallback stopped self-expiring moments")


# ══════════════════════════════════════════════════════════════════════
# v4.2 groups (CHOREOGRAPHY §9 — the binary grammar; §9.7 regression)
# ══════════════════════════════════════════════════════════════════════
def _flip_gaps(prog, ctx: Ctx, seconds: float, frame_fn) -> dict:
    """Per-head ON/OFF flip timestamps over a run -> {head: [t, ...]}."""
    state: dict = {}
    flips: dict = {}
    for t, _ in run(prog, ctx, seconds, frame_fn):
        for h in ctx.heads:
            on = h.dim > 0.05
            if h.name in state and state[h.name] != on:
                flips.setdefault(h.name, []).append(t)
            state[h.name] = on
            h.snap = False
    return flips


def group_16_binary_gate(g: Group) -> None:
    """9.7 — the binary gestures' per-head gate stays <= 10 Hz wall-clock
    at 124 AND 174 BPM (min gap between a head's state flips >= half a
    cycle at BINARY_GATE_MAX_HZ), and crossover's 9.1 cut variant: HARD
    0/1 levels above energy 0.75, the untouched analog melt below."""
    import dmx.mover_programs as mp
    min_gap = 0.5 / mp.BIN_GATE_HZ - DT - 1e-6
    for name in ("scatter_chase", "down_matrix"):
        for bpm, prof in ((124.0, "default"), (174.0, "dnb")):
            prog = MOVER_PROGRAMS[name]()
            ctx = Ctx(8, 4)
            prog.enter(ctx)
            flips = _flip_gaps(prog, ctx, 8.0,
                               lambda now, t, b=bpm, p=prof: frame(
                                   now, look="peak", energy=0.85, bpm=b,
                                   profile=p))
            flipped = sum(len(v) for v in flips.values())
            g.check(flipped > 8,
                    "%s@%.0f: heads never cycled ON/OFF (%d flips)"
                    % (name, bpm, flipped))
            worst = min((b - a for v in flips.values()
                         for a, b in zip(v, v[1:])), default=1e9)
            g.check(worst >= min_gap,
                    "%s@%.0f: a head flipped %.0f ms after its last flip - "
                    "the 10 Hz per-head gate is broken (9.1)"
                    % (name, bpm, worst * 1000.0))
    # crossover 9.1: hard cut above the threshold...
    prog = MOVER_PROGRAMS["crossover"]()
    ctx = Ctx(8)
    prog.enter(ctx)
    mid = 0
    for t, _ in run(prog, ctx, 8.0,
                    lambda now, t: frame(now, energy=0.9)):
        if t < 0.5:
            continue
        for h in ctx.heads:
            if 0.05 < h.dim < 0.85:
                mid += 1
    g.check(mid == 0,
            "crossover at energy 0.9 authored %d ANALOG dim frames - the "
            "cut variant must be fully binary (9.1)" % mid)
    # ...and the melt below it is untouched (intermediate levels exist).
    prog = MOVER_PROGRAMS["crossover"]()
    ctx = Ctx(8)
    prog.enter(ctx)
    mid = 0
    for t, _ in run(prog, ctx, 6.0,
                    lambda now, t: frame(now, energy=0.5)):
        mid += sum(1 for h in ctx.heads if 0.40 < h.dim < 0.88)
    g.check(mid > 50,
            "crossover at energy 0.5 lost its melt (%d intermediate "
            "frames) - the hard cut must NOT be global (9.1)" % mid)


def group_17_down_matrix(g: Group) -> None:
    """9.7 — down_matrix: commanded tilt inside [DOWN_ZONE_TILT_LO, 0.15],
    dimmer <= DOWN_ZONE_DIM_CAP with no strobe/prism in the zone, pattern
    cycling alive; the breakdown variant cycles per BAR at dim <= 0.4."""
    import dmx.mover_programs as mp
    prog = MOVER_PROGRAMS["down_matrix"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    bad_tilt = bad_zone = 0
    on_seen = off_seen = 0
    for t, _ in run(prog, ctx, 10.0,
                    lambda now, t: frame(now, look="peak", energy=0.8)):
        if t < 2.0:                      # governor glide-in from the pose
            for h in ctx.heads:
                h.snap = False
            continue
        for h in ctx.heads:
            if not (mp.DOWN_TILT_LO - 1e-6 <= h.tilt
                    <= mp.DOWN_TILT_BAND + 1e-6):
                bad_tilt += 1
            if h.dim > mp.DOWN_DIM_CAP + 1e-6 or h.strobe > 0.0 or h.prism:
                bad_zone += 1
            if h.dim > 0.05:
                on_seen += 1
            else:
                off_seen += 1
            h.snap = False
    g.check(bad_tilt == 0,
            "down_matrix authored %d frames outside the tilt band "
            "[%.2f, %.2f] (9.3)" % (bad_tilt, mp.DOWN_TILT_LO,
                                    mp.DOWN_TILT_BAND))
    g.check(bad_zone == 0,
            "down_matrix broke the in-zone caps on %d frames "
            "(dim <= %.2f, no strobe, no prism)" % (bad_zone,
                                                    mp.DOWN_DIM_CAP))
    g.check(on_seen > 100 and off_seen > 100,
            "down_matrix never CYCLED (on %d / off %d head-frames)"
            % (on_seen, off_seen))
    # the breakdown variant: per-bar cycling at dim 0.4
    prog = MOVER_PROGRAMS["down_matrix"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    hi = 0
    flips = _flip_gaps(prog, ctx, 12.0,
                       lambda now, t: frame(now, look="deep",
                                            section="breakdown"))
    for t, _ in run(prog, ctx, 4.0,
                    lambda now, t: frame(now, look="deep",
                                         section="breakdown"), t0=12.0):
        hi += sum(1 for h in ctx.heads if h.dim > 0.4 + 1e-6)
    g.check(hi == 0,
            "breakdown down_matrix exceeded dim 0.4 on %d frames" % hi)
    gap = min((b - a for v in flips.values() for a, b in zip(v, v[1:])),
              default=1e9)
    bar_s = 4.0 * BEAT_S
    g.check(gap >= 0.8 * bar_s,
            "breakdown down_matrix cycled every %.2f s - the variant is "
            "PER BAR (%.2f s)" % (gap, bar_s))


def group_18_scatter_license(g: Group) -> None:
    """9.7 — scatter_chase lit-motion tier compliance WHILE FLASHING: the
    motion license binds the MOVING heads even when unlit between flashes
    (the dark-move exemption is snap frames only), at all three tiers —
    and the ellipse travel genuinely runs under the binary walk."""
    cases = (
        ("groove", 0.5, lambda now, t: frame(now, look="groove",
                                             energy=0.5)),
        ("peak", 0.9, lambda now, t: frame(now, look="peak", energy=0.85)),
    )
    for tname, ceil_arc, fn in cases:
        prog = MOVER_PROGRAMS["scatter_chase"]()
        ctx = Ctx(8, 4)
        prog.enter(ctx)
        worst = 0.0
        snaps = 0
        travel = 0.0
        flashing = moving_dark = 0
        prev = {}
        for t, _ in run(prog, ctx, 12.0, fn):
            any_dark = False
            any_moving = False
            for h in ctx.heads:
                p = prev.get(h.name)
                if p is not None and t >= 0.5:
                    rate = max(abs(h.pan - p[0]), abs(h.tilt - p[1])) / DT
                    # EVERY head is rate-checked, lit or not (9.7)
                    worst = max(worst, rate)
                    if rate >= 0.03:
                        any_moving = True
                    if h.name == "mh0":
                        travel += abs(h.pan - p[0])
                if h.dim <= 0.05:
                    any_dark = True
                if h.snap:
                    snaps += 1
                prev[h.name] = (h.pan, h.tilt)
                h.snap = False
            if t >= 0.5 and any_dark:
                flashing += 1
                if any_moving:
                    moving_dark += 1
        g.check(snaps == 0,
                "scatter_chase %s SNAPPED %d times - it may never claim "
                "the dark-move exemption (9.7)" % (tname, snaps))
        g.check(worst <= ceil_arc + 0.02,
                "scatter_chase %s authored %.3f arc/s (ceiling %.2f) on a "
                "head - unlit heads are NOT exempt from the license"
                % (tname, worst, ceil_arc))
        g.check(travel >= 0.5,
                "scatter_chase %s: outer head travelled %.2f arc in 11.5 s "
                "- the ellipse travel is not running" % (tname, travel))
        g.check(flashing > 100 and moving_dark >= 0.9 * flashing,
                "scatter_chase %s: heads stop travelling between flashes "
                "(%d/%d flashing frames moving) - the point IS continuous "
                "travel while binary flashing" % (tname, moving_dark,
                                                  flashing))
    # drop-block tier: the Drop Kit's scatter row rides the impact license
    prog = MOVER_PROGRAMS["drop_ride"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    worst = 0.0
    fast = 0
    prev = {}
    for t, _ in run(prog, ctx, 8.0,
                    lambda now, t: frame(now, profile="big_room",
                                         look="impact", drop_phase="sustain",
                                         drop_env=0.8, last_drop_t=BASE_T,
                                         drop_arc="A", drop_block=3,
                                         drop_bar=27.0, drop_fill=0.0,
                                         drop_escalation=1)):
        for h in ctx.heads:
            p = prev.get(h.name)
            if p is not None and t >= 0.5 and not h.snap:
                rate = max(abs(h.pan - p[0]), abs(h.tilt - p[1])) / DT
                worst = max(worst, rate)
                if rate > 0.55:
                    fast += 1
            prev[h.name] = (h.pan, h.tilt)
            h.snap = False
    g.check(fast > 100,
            "the A-deck scatter block never used its impact license "
            "(%d fast head-frames)" % fast)
    g.check(worst <= 1.15 + 0.02,
            "the A-deck scatter block authored %.3f arc/s - above the "
            "impact ceiling (slew-clip territory)" % worst)


def _hit_signature(hv: str, drop_count: int = 2) -> tuple:
    """Render 0.4 s of a DropSlam hit under variant `hv`; returns
    (heads_snapshot, per-frame records) for distinctness checks."""
    prog = MOVER_PROGRAMS["drop_slam"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    recs = []
    for t, _ in run(prog, ctx, 0.4,
                    lambda now, t: frame(now, look="impact",
                                         drop_phase="hit", drop_env=1.0,
                                         last_drop_t=BASE_T, drop_count=2,
                                         drop_hit=hv)):
        recs.append([(h.pan, h.tilt, h.dim, h.color, h.gobo, h.strobe,
                      h.prism) for h in ctx.heads])
        for h in ctx.heads:
            h.snap = False
    return ctx.front(), recs


def group_19_variants(g: Group) -> None:
    """9.7 — the hit-variant surface half + ride diversity:
    (a) the four hits render DISTINCT looks and '' stays byte-identical
        to a frame that never heard of drop_hit;
    (b) hit texture alternates ONE dimension per drop (gray code);
    (c) tail variants render distinct ride-outs, T1 at '' untouched;
    (d) the deck tables draw >= 3 gesture families across ANY 4
        consecutive blocks, cyclically (the sequencer-enforced rule)."""
    import dmx.mover_programs as mp

    # (a) distinctness
    front_wall, recs_wall = _hit_signature("wall")
    front_down, _ = _hit_signature("down")
    front_scat, _ = _hit_signature("scatter")
    front_cross, _ = _hit_signature("cross")
    # H2 goes as deep as the rig allows: onto the recorded APRON strip when
    # the zone is armed (10.3 — a RAW aim, since the strip is the second
    # band of the two-band model), otherwise into the program-space down
    # band. Both are "the down slam"; only one of them exists on any given
    # rig, so the check follows the geometry instead of pinning a look.
    if mp._apron_prog() is not None:
        g.check(all(h.tilt_raw is not None for h in front_down),
                "H2 DOWN SLAM left %d booth head(s) in program space with "
                "the apron armed - the slam is supposed to reach the strip"
                % sum(1 for h in front_down if h.tilt_raw is None))
    else:
        g.check(max(h.tilt for h in front_down) <= mp.DOWN_TILT_BAND + 1e-6,
                "H2 DOWN SLAM did not aim into the down band (max tilt %.3f)"
                % max(h.tilt for h in front_down))
    g.check(max(h.dim for h in front_down) <= mp.DOWN_DIM_CAP + 1e-6,
            "H2 DOWN SLAM ignored DOWN_ZONE_DIM_CAP")
    pans_s = [h.pan for h in front_scat]
    mono = (all(pans_s[i] <= pans_s[i + 1] for i in range(len(pans_s) - 1))
            or all(pans_s[i] >= pans_s[i + 1]
                   for i in range(len(pans_s) - 1)))
    g.check(max(pans_s) - min(pans_s) > 0.2 and not mono,
            "H3 SCATTER HIT aims are not scattered (pan spread %.3f, "
            "monotonic=%s)" % (max(pans_s) - min(pans_s), mono))
    pans = [h.pan for h in front_cross]
    alt = all((pans[i] - 0.5) * (pans[i + 1] - 0.5) < 0
              for i in range(len(pans) - 1))
    g.check(alt, "H4 CROSS slam did not open on the X")
    wall_pans = [h.pan for h in front_wall]
    g.check(all(wall_pans[i] < wall_pans[i + 1]
                for i in range(len(wall_pans) - 1)),
            "H1 wall hit is no longer the FAN")
    # '' identity: byte-equal to a frame with no drop_hit field at all
    def run_hit(kw):
        prog = MOVER_PROGRAMS["drop_slam"]()
        ctx = Ctx(8, 4)
        prog.enter(ctx)
        recs = []
        for t, _ in run(prog, ctx, 0.4,
                        lambda now, t: frame(now, look="impact",
                                             drop_phase="hit", drop_env=1.0,
                                             last_drop_t=BASE_T, **kw)):
            recs.append([(h.pan, h.tilt, h.dim, h.color, h.gobo, h.strobe,
                          h.prism) for h in ctx.heads])
            for h in ctx.heads:
                h.snap = False
        return recs
    g.check(run_hit({"drop_hit": "", "drop_count": 3}) == run_hit({}),
            "drop_hit=='' hit is NOT identical to the pre-9.5 hit - the "
            "identity gate is broken")

    # (b) texture gray code: consecutive drops change exactly ONE of
    # (colour, gobo) on the variant hits.
    tex = []
    for dc in range(4):
        prog = MOVER_PROGRAMS["drop_slam"]()
        f0 = frame(BASE_T, look="impact", drop_phase="hit", drop_env=1.0,
                   last_drop_t=BASE_T, drop_count=dc, drop_hit="wall")
        prog._hit_var = "wall"
        tex.append(prog._hit_texture(
            mp._Frame(drop_count=dc, drop_hit="wall"), "red"))
    changes = [sum(1 for a, b in zip(tex[i], tex[i + 1]) if a != b)
               for i in range(3)]
    g.check(all(c == 1 for c in changes),
            "hit texture must change exactly ONE dimension per drop "
            "(gray code); got %r over %r" % (changes, tex))

    # (c) tail variants distinct
    def run_tail(hv):
        prog = MOVER_PROGRAMS["drop_slam"]()
        ctx = Ctx(8, 4)
        prog.enter(ctx)
        lit_counts = []
        tilts2 = []
        motion = 0.0
        prev = {}
        for t, _ in run(prog, ctx, 6.0,
                        lambda now, t: frame(
                            now, look="afterglow", drop_phase="tail",
                            drop_env=max(0.0, 0.6 * (1.0 - t / 6.0)),
                            last_drop_t=BASE_T - 4.0, drop_count=2,
                            drop_hit=hv)):
            if t < 0.5:
                for h in ctx.heads:
                    prev[h.name] = (h.pan, h.tilt)
                    h.snap = False
                continue
            lit_counts.append(sum(1 for h in ctx.heads if h.dim > 0.05))
            tilts2.extend(h.tilt for h in ctx.front())
            for h in ctx.heads:
                p = prev[h.name]
                motion += abs(h.pan - p[0])
                prev[h.name] = (h.pan, h.tilt)
                h.snap = False
        avg_lit = sum(lit_counts) / max(1, len(lit_counts))
        return avg_lit, (sum(tilts2) / max(1, len(tilts2))), motion
    lit_t1, _tl1, _m1 = run_tail("")
    lit_t2, _tl2, _m2 = run_tail("cross")
    _lit3, tl_t3, _m3 = run_tail("down")
    _lit4, _tl4, m_t4 = run_tail("scatter")
    g.check(lit_t2 <= 2.5 < lit_t1,
            "T2 walking flash-out is not a walk (avg lit %.1f vs T1 %.1f)"
            % (lit_t2, lit_t1))
    g.check(tl_t3 <= mp.DOWN_TILT_BAND + 0.35,
            "T3 down_matrix tail never went low (mean tilt %.2f)" % tl_t3)
    g.check(m_t4 > 3.0,
            "T4 scatter tail does not keep travelling (%.1f arc total)"
            % m_t4)

    # (d) ride diversity: >= 3 gesture families in ANY 4 consecutive
    # blocks of every deck, cyclically — the 9.6 sequencer rule.
    for arc in "ABCDE":
        table = getattr(mp.DropSlam, "_ARC_" + arc)
        rows = [gest.split(":")[0] for gest, _pose in table]
        n = len(rows)
        for start in range(n):
            fams = {rows[(start + k) % n] for k in range(4)}
            g.check(len(fams) >= 3,
                    "deck %s window @%d draws only %r - rides must span "
                    ">= 3 gesture families per 4 blocks (9.6)"
                    % (arc, start, sorted(fams)))


# ══════════════════════════════════════════════════════════════════════
# v4.3 groups (CHOREOGRAPHY.md section 10)
# ══════════════════════════════════════════════════════════════════════
def _build_frame(bpm: float, bi, **kw):
    """A BUILD frame at an arbitrary bpm — beat/bar counters derived from
    THAT tempo, not the module's 120, because the whole point of the 124 +
    174 lock is that the liveness floor holds at both."""
    beat = 60.0 / bpm

    def fn(now, t):
        d = dict(bpm=bpm, beat_reliable=True, section="build",
                 build_intensity=(bi(t) if callable(bi) else bi),
                 look="peak", energy=0.6,
                 beat_count=int(t / beat), bar_count=int(t / (4.0 * beat)),
                 phrase_pos=(t % (32.0 * beat)) / (32.0 * beat))
        d.update(kw)
        return frame(now, **d)
    return fn


def _liveness(prog, ctx: Ctx, seconds: float, frame_fn, heads=None):
    """(moving %, longest still streak in seconds, worst lit arc/s) on the
    RD meter: a frame counts as moving when ANY head of the selected set
    travels >= 0.01 arc/s."""
    total = moving = streak = worst_streak = 0
    worst_rate = 0.0
    for _t, rows in _track_motion(prog, ctx, seconds, frame_fn, settle=0.5):
        sel = [r for r in rows if heads is None or r[0].name in heads]
        total += 1
        for _h, rate, lit, snap in sel:
            if lit and not snap:
                worst_rate = max(worst_rate, rate)
        if any(rate >= 0.01 for _h, rate, _l, _s in sel):
            moving += 1
            streak = 0
        else:
            streak += 1
            worst_streak = max(worst_streak, streak)
    return (100.0 * moving / max(1, total), worst_streak * DT, worst_rate)


def group_20_build_liveness(g: Group) -> None:
    """CHOREOGRAPHY 10 — the BUILD LIVENESS FLOOR, regression-locked.

    The reported freeze: build_rise's pose was a pure function of
    build_intensity, and structure.py's build_intensity is an EMA that
    converges within ~2 s and then sits FLAT (and saturates at 1.0) for the
    rest of the build. Measured before the fix, on this harness: 0.0 %
    any-head-moving on a stalled build_intensity at 124 AND 174 BPM, with
    or without a trusted grid — a dead stop for the whole build. A NaN
    build_intensity (numpy ratios divide) rendered the same way through a
    clamp that passed NaN. Both are locked below at >= 95 %."""
    nan = float("nan")
    pats = [
        ("stall 0.3", 0.3),
        ("stall 1.0 (saturated)", 1.0),
        ("NaN", nan),
        ("sawtooth", lambda t: (t / 16.0) % 1.0),
        ("flap 0.1<->0.6", lambda t: 0.1 if int(t / 1.0) % 2 == 0 else 0.6),
        ("flap fast", lambda t: 0.1 if int(t / 0.25) % 2 == 0 else 0.6),
        ("slow ramp", lambda t: min(1.0, t / 30.0)),
    ]
    for bpm in (124.0, 174.0):
        for name, bi in pats:
            for prof in ("default", "dnb", "house_melodic"):
                prog = MOVER_PROGRAMS["build_rise"]()
                ctx = Ctx(8, 4)
                prog.enter(ctx)
                pct, still, worst = _liveness(
                    prog, ctx, 40.0, _build_frame(bpm, bi, profile=prof))
                g.check(pct >= 95.0,
                        "build_rise %s @%.0f BPM/%s: %.1f%% any-head-moving "
                        "(floor 95%%) - a build may never render still"
                        % (name, bpm, prof, pct))
                g.check(still <= 0.25,
                        "build_rise %s @%.0f BPM/%s went still for %.2f s in "
                        "one stretch - the floor is about the WHOLE build"
                        % (name, bpm, prof, still))
                g.check(worst <= 0.5 + 1e-6,
                        "build_rise %s @%.0f BPM/%s authored %.3f arc/s lit - "
                        "the liveness floor must stay inside the groove "
                        "license, it is not a gesture"
                        % (name, bpm, prof, worst))

    # Both LINES stay alive, not just the room as a whole: the floor voice
    # rides the same nod half a cycle behind, so neither line can be the
    # one holding the average up.
    for line, names in (("front", {"mh%d" % i for i in range(8)}),
                        ("floor", {"mid%d" % j for j in range(4)})):
        prog = MOVER_PROGRAMS["build_rise"]()
        ctx = Ctx(8, 4)
        prog.enter(ctx)
        pct, still, _w = _liveness(prog, ctx, 40.0,
                                   _build_frame(124.0, 0.45), heads=names)
        g.check(pct >= 95.0,
                "build_rise %s line alone: %.1f%% moving (floor 95%%)"
                % (line, pct))

    # The CHOREOGRAPHY still reads: across a full 0 -> 1 build the front
    # line must still close from FAN into FOCUS and rise. A "liveness"
    # layer that swamped the glide would pass every check above.
    prog = MOVER_PROGRAMS["build_rise"]()
    ctx = Ctx(8, 0)
    prog.enter(ctx)
    spread, tilts = [], []
    for t, _c in run(prog, ctx, 40.0, _build_frame(124.0,
                                                   lambda x: min(1.0, x / 30.0))):
        pans = [h.pan for h in ctx.front()]
        spread.append(max(pans) - min(pans))
        tilts.append(sum(h.tilt for h in ctx.front()) / len(ctx.front()))
    g.check(spread[-1] < 0.4 * spread[5],
            "the FAN never closed into FOCUS across the build (%.3f -> %.3f "
            "arc of spread)" % (spread[5], spread[-1]))
    g.check(tilts[-1] - tilts[5] > 0.2,
            "the column never rose across the build (tilt %.3f -> %.3f)"
            % (tilts[5], tilts[-1]))

    # The nod is a NOD: it dips and recovers, so the tilt trace at a
    # stalled build_intensity must oscillate around one level rather than
    # walk away from it.
    prog = MOVER_PROGRAMS["build_rise"]()
    ctx = Ctx(8, 0)
    prog.enter(ctx)
    tr = []
    for _t, _c in run(prog, ctx, 20.0, _build_frame(124.0, 0.45)):
        tr.append(ctx.front()[0].tilt)
    tr = tr[40:]
    g.check(max(tr) - min(tr) > 0.02,
            "the nod never moved tilt at a stalled build (%.4f arc)"
            % (max(tr) - min(tr)))
    g.check(max(tr) - min(tr) < 0.20,
            "the 'nod' swings %.3f arc - a liveness floor that big is a "
            "gesture, and builds are supposed to be the still climb"
            % (max(tr) - min(tr)))


def _in_zone(h, zone) -> bool:
    """Is this head's COMMANDED pose on the apron strip?

    RAW, because under the two-band tilt model that is the only space the
    strip exists in: program space is the SHOW band and maps onto
    MH_TILT_MIN..MAX alone. A head whose last write was a program-space aim
    has no raw pose at all, and is by definition not on the strip."""
    lo_p, hi_p, tv = zone
    if getattr(h, "tilt_raw", None) is None or h.pan_raw is None:
        return False
    return (lo_p - 1e-6 <= h.pan_raw <= hi_p + 1e-6
            and abs(h.tilt_raw - tv) <= 0.03)


def group_21_apron_deploy(g: Group) -> None:
    """CHOREOGRAPHY 10.1-10.4 — the APRON deployment under the TWO-BAND
    TILT MODEL: five gestures reach the RECORDED strip (the shipped config
    geometry, not a synthetic stand-in), each one refuses itself when the
    zone is unavailable, and nothing else in the show ever leaves the show
    band."""
    import dmx.mover_programs as mp

    # ── (0) the SHIPPED geometry is the geometry under test ──────────
    # v4.3 refused it: MH_APRON_TILT 0.5 is ~6 window-widths past the deep
    # edge of MH_TILT_MIN..MAX, and with ONE window that made it
    # unreachable (set_tilt clamps). The model was wrong, not the survey —
    # the strip is a SECOND band, and the space between the two is the
    # forbidden region, so the deployment now drives the real numbers.
    zone = mp._apron_prog()
    if not g.check(zone is not None,
                   "the RECORDED apron geometry was refused (%r) - the "
                   "two-band model is supposed to make exactly these "
                   "numbers reachable" % (zone,)):
        return
    lo_t = float(getattr(cfg, "MH_APRON_TILT_LO", -1.0))
    s_hi = max(float(cfg.MH_TILT_MIN), float(cfg.MH_TILT_MAX))
    g.check(lo_t > s_hi + 1e-6,
            "the apron band starts at %.3f, at or under the show window's "
            "%.3f - with no gap between them there is no forbidden region "
            "left to enforce" % (lo_t, s_hi))
    g.check(abs(zone[2] - float(getattr(cfg, "MH_APRON_TILT", -1.0))) < 1e-9,
            "the wash aim on the wire (%.4f) is not the recorded one (%.4f)"
            % (zone[2], float(getattr(cfg, "MH_APRON_TILT", -1.0))))
    _apron_deploy_checks(g, mp)


def _apron_deploy_checks(g: Group, mp) -> None:
    zone = mp._apron_prog()
    bar_s = 4.0 * BEAT_S

    # ── (1) the crowd_dip MOMENT reaches the strip, and expires ──────
    prog = MOVER_PROGRAMS["drift"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    dur = 2.0 * bar_s
    dipped = late = floor_dipped = 0
    over_cap = 0
    for t, _c in run(prog, ctx, 3.0 * bar_s,
                     lambda now, t: frame(now, look="peak", moment="crowd_dip",
                                          moment_t0=BASE_T,
                                          moment_until=BASE_T + dur)):
        for h in ctx.front():
            if _in_zone(h, zone):
                dipped += 1
                if t > dur + 0.5:
                    late += 1
                if h.dim > 0.4 + 1e-6:
                    over_cap += 1
        for h in ctx.floor():
            if h.tilt < mp.TILT_FLOOR - 1e-6 or h.tilt_raw is not None:
                floor_dipped += 1
    g.check(dipped > 0,
            "the crowd_dip moment never put a booth head on the apron")
    g.check(late == 0,
            "%d in-zone frames after the moment expired - a dive that "
            "outlives its own clock is how a beam ends up parked in "
            "someone's face" % late)
    g.check(over_cap == 0,
            "%d in-zone frames authored above the 0.4 dim cap" % over_cap)
    g.check(floor_dipped == 0,
            "the MIDDLE line dived too (%d frames) - the apron is the floor "
            "in front of the BOOTH; only the booth line's throw reaches it"
            % floor_dipped)

    # a catalog (ring) program must not sleep through the moment
    prog = MOVER_PROGRAMS["pod_work"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    cat_dipped = 0
    for _t, _c in run(prog, ctx, 2.0 * bar_s,
                      lambda now, t: frame(now, look="peak",
                                           moment="crowd_dip",
                                           moment_t0=BASE_T,
                                           moment_until=BASE_T + dur)):
        cat_dipped += sum(1 for h in ctx.front() if _in_zone(h, zone))
    g.check(cat_dipped > 0,
            "a catalog ring program ignored the crowd_dip moment")

    # ── (2) ceremony convergence: FOCUS <-> apron alternate ──────────
    def cer_run(pose: str):
        prog = MOVER_PROGRAMS["line_wave"]()
        ctx = Ctx(8, 4)
        prog.enter(ctx)
        seen, blink_bar = 0, 0
        for t, _c in run(prog, ctx, 4.0 * bar_s,
                         lambda now, t: frame(
                             now, look="peak", drop_ceremony=2,
                             ceremony_pose=pose,
                             bars_to_drop=max(0.0, 4.0 - t / bar_s))):
            btd = max(0.0, 4.0 - t / bar_s)
            for h in ctx.front():
                if _in_zone(h, zone):
                    seen += 1
                    if btd <= 1.0:
                        blink_bar += 1
        return seen, blink_bar

    seen, blink_bar = cer_run("apron")
    g.check(seen > 0,
            "the ceremony's apron alternate never reached the strip")
    g.check(blink_bar == 0,
            "%d in-zone frames inside the BLINK bar - the dip has to be up "
            "again for the four hits, which finalize() would otherwise cap "
            "at 0.4" % blink_bar)
    seen0, _b = cer_run("")
    g.check(seen0 == 0,
            "the DEFAULT ceremony (ceremony_pose '') dipped %d frames - '' "
            "must render the v4.2 convergence exactly" % seen0)

    # ── (3) arc C's fill bar IS the apron wash ───────────────────────
    prog = MOVER_PROGRAMS["drop_ride"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    c_dipped = 0
    for t, _c in run(prog, ctx, 16.0 * bar_s,
                     lambda now, t: frame(
                         now, profile="big_room", look="impact",
                         drop_phase="sustain", drop_env=0.8,
                         last_drop_t=BASE_T, drop_arc="C",
                         drop_block=int((t / bar_s) // 8.0),
                         drop_bar=t / bar_s,
                         drop_fill=max(0.0, (t / bar_s) % 8.0 - 7.0),
                         drop_escalation=2)):
        c_dipped += sum(1 for h in ctx.front() if _in_zone(h, zone))
    g.check(c_dipped > 0,
            "arc C ran 16 bars of fills without one apron frame - the stub "
            "is supposed to be dead (10.2)")

    # ── (4) H2 down slam deepens to the strip; the floor does not ────
    prog = MOVER_PROGRAMS["drop_slam"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    h2_front = h2_floor_zone = 0
    for _t, _c in run(prog, ctx, float(cfg.DROP_HIT_S),
                      lambda now, t: frame(now, drop_phase="hit", drop_env=1.0,
                                           last_drop_t=BASE_T, drop_hit="down",
                                           drop_count=2)):
        h2_front += sum(1 for h in ctx.front() if _in_zone(h, zone))
        h2_floor_zone += sum(1 for h in ctx.floor() if _in_zone(h, zone))
    g.check(h2_front > 0,
            "the H2 DOWN SLAM never reached the apron (10.3)")
    g.check(h2_floor_zone == 0,
            "the H2 slam put the MIDDLE line on the booth-front strip")

    # ── (5) breakdown searchlight: one head, capped, dwell-legal ─────
    prog = MOVER_PROGRAMS["breakdown_drift"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)                     # entry 0: the plain breakdown
    plain = 0
    for _t, _c in run(prog, ctx, 20.0, lambda now, t: frame(now, look="deep")):
        plain += sum(1 for h in ctx.front() if _in_zone(h, zone))
    g.check(plain == 0,
            "the plain breakdown dived (%d frames) - the searchlight is the "
            "ALTERNATE, or it stops being a variant" % plain)

    prog.enter(ctx)                     # entry 1: the searchlight
    names, dwell, worst_dwell, cap_bad = set(), 0.0, 0.0, 0
    for _t, _c in run(prog, ctx, 60.0, lambda now, t: frame(now, look="deep")):
        hot = [h for h in ctx.front() if _in_zone(h, zone)]
        for h in hot:
            names.add(h.name)
            if h.dim > 0.4 + 1e-6:
                cap_bad += 1
        if hot:
            dwell += DT
            worst_dwell = max(worst_dwell, dwell)
        else:
            dwell = 0.0
    g.check(len(names) == 1,
            "the searchlight used %d heads (%r) - the variant is ONE head "
            "washing the floor" % (len(names), sorted(names)))
    g.check(worst_dwell > 0.5,
            "the searchlight never actually reached the floor")
    g.check(cap_bad == 0,
            "%d searchlight frames authored above the 0.4 dim cap" % cap_bad)
    g.check(worst_dwell < float(getattr(cfg, "MH_APRON_DWELL_S", 3.9)),
            "the searchlight sat in the zone for %.2f s against a %.2f s "
            "structural dwell - past it finalize() parks the beam on the "
            "boundary and the wash never comes back" % (
                worst_dwell, float(getattr(cfg, "MH_APRON_DWELL_S", 3.9))))

    # ── (6) nothing else EVER leaves the show band ───────────────────
    # The one-shot latch must not leak: a neutral frame through every
    # steady-state program authors no below-band tilt and takes no head
    # out of program space at all.
    leaked = []
    for pname in ("drift", "line_wave", "crossover", "phrase_fan",
                  "center_bloom", "build_rise", "breakdown_drift"):
        prog = MOVER_PROGRAMS[pname]()
        ctx = Ctx(8, 4)
        prog.enter(ctx)
        for _t, _c in run(prog, ctx, 8.0,
                          lambda now, t: frame(now, look="peak",
                                               build_intensity=0.5)):
            for h in ctx.heads:
                if h.tilt < mp.TILT_FLOOR - 1e-6:
                    leaked.append((pname, round(h.tilt, 3)))
                if h.tilt_raw is not None:
                    leaked.append((pname, "raw %.3f" % h.tilt_raw))
    g.check(not leaked,
            "a neutral frame authored %d below-band/raw aims (%r) - the "
            "apron door is opened per AIM, never per frame"
            % (len(leaked), leaked[:3]))

    # ── (7) an unarmed zone keeps every fallback ─────────────────────
    saved = getattr(cfg, "MH_APRON_AVAILABLE", False)
    try:
        cfg.MH_APRON_AVAILABLE = False
        prog = MOVER_PROGRAMS["drift"]()
        ctx = Ctx(8, 4)
        prog.enter(ctx)
        off = 0
        for _t, _c in run(prog, ctx, 3.0 * bar_s,
                          lambda now, t: frame(now, look="peak",
                                               moment="crowd_dip",
                                               moment_t0=BASE_T,
                                               moment_until=BASE_T + dur)):
            off += sum(1 for h in ctx.heads
                       if h.tilt < mp.TILT_FLOOR - 1e-6
                       or h.tilt_raw is not None)
        g.check(off == 0,
                "with APRON unavailable the crowd_dip moment still authored "
                "%d below-band/raw frames" % off)
    finally:
        cfg.MH_APRON_AVAILABLE = saved


# ══════════════════════════════════════════════════════════════════════
# v4.4 groups — the DROP liveness floor (CHOREOGRAPHY 10, drop side)
# ══════════════════════════════════════════════════════════════════════
HIT_S = float(getattr(cfg, "DROP_HIT_S", 0.5))
BURST_S = float(getattr(cfg, "DROP_BURST_S", 2.6))


def _drop_frame(bpm: float, env, *, arc: str = "", profile: str = "default",
                sustain_s: float = 40.0, poison: dict | None = None, **kw):
    """A full drop timeline at an arbitrary bpm: hit -> burst -> sustain ->
    tail, with `env` (scalar or callable) as drop_env. Counters derive from
    THAT tempo, for the same reason the build harness does it."""
    beat = 60.0 / bpm

    def phase_at(t: float) -> str:
        if t < HIT_S:
            return "hit"
        if t < BURST_S:
            return "burst"
        if t < BURST_S + sustain_s:
            return "sustain"
        return "tail"

    def fn(now, t):
        d = dict(bpm=bpm, beat_reliable=True, section="drop", look="impact",
                 drop_phase=phase_at(t), drop_arc=arc, profile=profile,
                 drop_env=(env(t) if callable(env) else env),
                 energy=0.8, drop_count=1, last_drop_t=BASE_T,
                 drop_block=0, drop_escalation=1, drop_fill=0.0,
                 beat_count=int(t / beat), bar_count=int(t / (4.0 * beat)),
                 phrase_pos=(t % (32.0 * beat)) / (32.0 * beat))
        d.update(kw)
        # `poison` lands LAST and by name, so a test can NaN a field the
        # harness itself derives its clocks from (bpm, the counters)
        # without the harness's own arithmetic being the thing that blows
        # up — the point is what the PROGRAM does with a bad frame.
        d.update(poison or {})
        return frame(now, **d)
    fn.phase_at = phase_at
    return fn


def _phase_liveness(prog, ctx: Ctx, seconds: float, frame_fn, want,
                    heads=None):
    """_liveness restricted to the frames whose drop_phase is in `want` —
    so the HIT's authored stillness cannot be charged against the RIDE, and
    the RIDE's floor cannot be propped up by the tail."""
    total = moving = streak = worst_streak = 0
    worst_rate = 0.0
    for t, rows in _track_motion(prog, ctx, seconds, frame_fn, settle=0.5):
        if frame_fn.phase_at(t) not in want:
            continue
        sel = [r for r in rows if heads is None or r[0].name in heads]
        total += 1
        for _h, rate, lit, snap in sel:
            if lit and not snap:
                worst_rate = max(worst_rate, rate)
        if any(rate >= 0.01 for _h, rate, _l, _s in sel):
            moving += 1
            streak = 0
        else:
            streak += 1
            worst_streak = max(worst_streak, streak)
    return (100.0 * moving / max(1, total), worst_streak * DT, worst_rate,
            total)


def group_22_drop_liveness(g: Group) -> None:
    """CHOREOGRAPHY 10 (drop side) — the DROP LIVENESS FLOOR, the reported
    "drop slam also freezes... movers are just statically pointed in a fan".

    Root cause, measured on this harness before the fix: the arc-less
    SUSTAIN plateau (_render_sustain — the path the Director takes for
    EVERY reactive drop, i.e. every drop in a song that never locked)
    authored a pure-constant pose, _fan/_fan_tight at a fixed tilt, with
    only the dimmer riding the energy. 0.0-0.5 % any-head-moving with one
    continuous still streak of 40-44 s across 124 and 174 BPM and all four
    profiles, bounded only by SUSTAIN_MAX_S = 60 s. The T1/T2 tail and the
    soft drop's post-bloom hold were the same shape (0.0 %). The arc'd ride
    was already 90-92 %, which is why this only ever showed on drops the
    Director had no plan for.

    Locked below at the same >= 95 % floor the build programs guarantee.
    The HIT and the BURST are EXCLUDED by name, not by luck: they are the
    file's two explicitly authored holds ("stillness sells it"; "position
    stays FROZEN while the strobe chase carries all the speed"), they are
    bounded by DROP_HIT_S/DROP_BURST_S, and the last check here proves they
    are still holds."""
    nan = float("nan")
    pats = [
        ("env 1.0 (saturated)", 1.0),
        ("env stalled 0.6", 0.6),
        ("env NaN", nan),
        ("env sawtooth", lambda t: (t / 16.0) % 1.0),
        ("env flap 0.2<->0.9", lambda t: 0.2 if int(t / 1.0) % 2 == 0 else 0.9),
        ("env decaying", lambda t: max(0.0, 1.0 - t / 50.0)),
    ]
    profs = ("default", "dnb", "dubstep_bass", "house_melodic")

    # ── (a) the RIDE: the plateau and the arc'd sequencer both ────────
    for bpm in (124.0, 174.0):
        for name, env in pats:
            for prof in profs:
                for arc in ("", "A"):
                    prog = MOVER_PROGRAMS["drop_slam"]()
                    ctx = Ctx(8, 4)
                    prog.enter(ctx)
                    fn = _drop_frame(bpm, env, arc=arc, profile=prof)
                    pct, still, worst, n = _phase_liveness(
                        prog, ctx, 45.0, fn, ("sustain",))
                    tag = "%s @%.0f/%s arc=%s" % (name, bpm, prof, arc or "-")
                    g.check(n > 1000, "%s: ride window too short (%d)"
                            % (tag, n))
                    g.check(pct >= 95.0,
                            "drop_slam RIDE %s: %.1f%% any-head-moving "
                            "(floor 95%%) - a lit drop may never render "
                            "still" % (tag, pct))
                    g.check(still <= 0.25,
                            "drop_slam RIDE %s went still for %.2f s in one "
                            "stretch - the floor is about the WHOLE section, "
                            "not its average" % (tag, still))
                    g.check(worst <= 0.5 + 1e-6,
                            "drop_slam RIDE %s authored %.3f arc/s lit - the "
                            "plateau is unlicensed, so its liveness floor "
                            "must stay inside the groove ceiling"
                            % (tag, worst))

    # ── (b) the TAIL, all four ride-out variants, stalled + NaN ───────
    for hv in ("", "cross", "down", "scatter"):
        for name, env in (("stalled 0.5", 0.5), ("NaN", nan)):
            prog = MOVER_PROGRAMS["drop_slam"]()
            ctx = Ctx(8, 4)
            prog.enter(ctx)
            fn = _drop_frame(124.0, env, sustain_s=0.0, drop_hit=hv)
            pct, still, _w, n = _phase_liveness(prog, ctx, 10.0, fn, ("tail",))
            tag = "T(%s) env %s" % (hv or "wall", name)
            g.check(n > 200, "%s: tail window too short (%d)" % (tag, n))
            g.check(pct >= 95.0,
                    "drop_slam TAIL %s: %.1f%% moving (floor 95%%) - the "
                    "melt is a pure function of drop_env, so a stalled one "
                    "used to freeze the whole come-down" % (tag, pct))

    # ── (c) the SOFT drop's post-bloom hold ───────────────────────────
    # bloom saturates after 4 beats and _render_soft covers the rest of the
    # hit AND the whole burst; restraint is a look, a frozen head is not.
    prog = MOVER_PROGRAMS["drop_slam"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    fn = _drop_frame(124.0, 1.0, profile="house_melodic", sustain_s=0.0)
    pct, still, worst, _n = _phase_liveness(prog, ctx, 12.0, fn,
                                            ("hit", "burst", "tail"))
    g.check(pct >= 95.0,
            "soft drop: %.1f%% moving (floor 95%%) - the bloom saturates and "
            "the pose behind it was a still picture" % pct)
    g.check(worst <= 0.5 + 1e-6,
            "soft drop authored %.3f arc/s lit - soft grammar glides" % worst)

    # ── (d) BOTH lines alive, not just the room's average ─────────────
    for line, names in (("front", {"mh%d" % i for i in range(8)}),
                        ("floor", {"mid%d" % j for j in range(4)})):
        for arc in ("", "A"):
            prog = MOVER_PROGRAMS["drop_slam"]()
            ctx = Ctx(8, 4)
            prog.enter(ctx)
            fn = _drop_frame(124.0, 0.8, arc=arc)
            pct, _s, _w, _n = _phase_liveness(prog, ctx, 45.0, fn,
                                              ("sustain",), heads=names)
            g.check(pct >= 95.0,
                    "drop_slam RIDE %s line alone (arc=%s): %.1f%% moving "
                    "(floor 95%%)" % (line, arc or "-", pct))

    # ── (e) a poisoned COUNTER may not raise, and may not freeze ──────
    # int(NaN) raises; a raise on every frame is swallowed by the runner's
    # per-frame catch-all and reads on the rig as exactly this freeze.
    for fld in ("drop_block", "drop_escalation", "drop_block_off",
                "drop_bar", "drop_count", "beat_count", "bar_count",
                "drop_section_bars", "bpm", "motion_scale", "wub",
                "drop_fill", "phrase_count"):
        for arc in ("", "A"):
            prog = MOVER_PROGRAMS["drop_slam"]()
            ctx = Ctx(8, 4)
            prog.enter(ctx)
            fn = _drop_frame(124.0, 0.8, arc=arc, profile="dubstep_bass",
                             poison={fld: nan})
            raised = None
            try:
                pct, _s, _w, _n = _phase_liveness(prog, ctx, 20.0, fn,
                                                  ("sustain",))
            except Exception as e:  # noqa: BLE001
                raised, pct = repr(e), 0.0
            g.check(raised is None,
                    "a NaN %s (arc=%s) raised out of render: %s - every "
                    "frame raising IS the freeze" % (fld, arc or "-", raised))
            g.check(pct >= 95.0,
                    "a NaN %s (arc=%s) dropped the ride to %.1f%% moving - a "
                    "poisoned field must cost its own layer, never the "
                    "room's motion" % (fld, arc or "-", pct))

    # ── (f) the CHOREOGRAPHY still reads ──────────────────────────────
    # The floor may not swamp the look: the plateau is still a FAN (the
    # outer heads still spread wide, and no head parks on the arc edge),
    # and the pump OSCILLATES around one level instead of walking away.
    prog = MOVER_PROGRAMS["drop_slam"]()
    ctx = Ctx(8, 0)
    prog.enter(ctx)
    spread, tilts, pans = [], [], []
    fn = _drop_frame(124.0, 0.8)
    for t, _c in run(prog, ctx, 45.0, fn):
        if fn.phase_at(t) != "sustain":
            continue
        ps = [h.pan for h in ctx.front()]
        spread.append(max(ps) - min(ps))
        pans.extend(ps)
        tilts.append(ctx.front()[0].tilt)
    g.check(min(spread) > 0.5,
            "the plateau stopped reading as a FAN: spread fell to %.3f arc"
            % min(spread))
    g.check(min(pans) > 0.01 and max(pans) < 0.99,
            "a head parked on the mechanical edge (%.3f..%.3f) - a clipped "
            "head is just a different way of standing still"
            % (min(pans), max(pans)))
    g.check(max(tilts) - min(tilts) > 0.02,
            "the pump never moved tilt on a stalled envelope (%.4f arc)"
            % (max(tilts) - min(tilts)))
    g.check(max(tilts) - min(tilts) < 0.20,
            "the 'pump' swings %.3f arc - a liveness floor that big is a "
            "gesture, and the plateau's statement is the held pose"
            % (max(tilts) - min(tilts)))

    # ── (g) the two AUTHORED holds are still holds ────────────────────
    # The fix must not have made the slam breathe: the hit is one snap and
    # then stillness, and the burst's position is frozen but for its one
    # dark CROSS snap. Measured as travel per lit, non-snap frame.
    prog = MOVER_PROGRAMS["drop_slam"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    fn = _drop_frame(124.0, 1.0)
    hit_move = burst_move = 0.0
    prev = {}
    for t, _c in run(prog, ctx, BURST_S, fn):
        for h in ctx.heads:
            p = prev.get(h.name)
            if p is not None and not h.snap:
                d = max(abs(h.pan - p[0]), abs(h.tilt - p[1]))
                if fn.phase_at(t) == "hit":
                    hit_move += d
                else:
                    burst_move += d
            prev[h.name] = (h.pan, h.tilt)
            h.snap = False
    g.check(hit_move < 0.02,
            "the HIT is an authored hold - stillness sells it - but it "
            "travelled %.3f arc" % hit_move)
    g.check(burst_move < 0.30,
            "the BURST's position is frozen but for its one dark snap; it "
            "travelled %.3f arc" % burst_move)


def main() -> int:
    groups = [
        (1, "profile modulation: dnb halftime clocks", group_1_halftime),
        (2, "soft drop: no strobe, no white, no snap", group_2_soft_drop),
        (3, "wub follower drives dimmer + laser size", group_3_wub),
        (4, "moments render + expire", group_4_moments),
        (5, "the gasp: all surfaces dark, same beat", group_5_gasp),
        (6, "ceremony: trench strip + convergence", group_6_ceremony),
        (7, "strobe budget metered per song", group_7_budget),
        (8, "v4 motion license: tiers + coherence", group_8_license),
        (9, "v4 sustain ride: >=90% any-head-moving", group_9_ride),
        (10, "v4 arc strobe seconds <= profile budget", group_10_arc_budget),
        (11, "v4 APRON: unavailable = no in-zone frames", group_11_apron),
        (12, "v4 catalog: dark-move compliance", group_12_dark_move),
        (13, "v4.1 ring recast: programs alive + tier compliance",
         group_13_new_programs),
        (14, "v4.1 scissor hero: cast dimming + Director slot",
         group_14_scissor_hero),
        (15, "v4 re-hit accent renders + moment-clock authority",
         group_15_rehit_moment_clock),
        (16, "v4.2 binary gate <= 10 Hz + crossover hard cut (9.1)",
         group_16_binary_gate),
        (17, "v4.2 down_matrix: tilt band, dim cap, breakdown bar (9.3)",
         group_17_down_matrix),
        (18, "v4.2 scatter_chase: license binds unlit travel (9.2)",
         group_18_scatter_license),
        (19, "v4.2 hit/tail variants + deck ride diversity (9.5/9.6)",
         group_19_variants),
        (20, "v4.3 build_rise liveness floor >=95% at 124+174 BPM (10)",
         group_20_build_liveness),
        (21, "v4.3 apron deployed: 5 gestures, caps, fallbacks (10.1-10.4)",
         group_21_apron_deploy),
        (22, "v4.4 drop_slam liveness floor >=95% through IMPACT/RIDE/tail "
             "(10)", group_22_drop_liveness),
    ]
    ok = True
    for num, title, fn in groups:
        grp = Group(num, title)
        try:
            fn(grp)
        except Exception as e:  # noqa: BLE001
            grp.check(False, "raised: %r" % (e,))
        ok = grp.report() and ok
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
