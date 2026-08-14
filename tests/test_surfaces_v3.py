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

from dmx.laser import LASER_CUES, ZQ03251Laser                     # noqa: E402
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
    def __init__(self, name: str) -> None:
        self.name = name
        self.snap = False
        self.pan = 0.5
        self.tilt = 0.5
        self.dim = 0.0
        self.color = "white"
        self.gobo = "open"
        self.strobe = 0.0
        self.prism = False

    def set_pan(self, v): self.pan = float(v)               # noqa: E704
    def set_tilt(self, v): self.tilt = float(v)             # noqa: E704
    def set_dimmer(self, v): self.dim = float(v)            # noqa: E704
    def set_color(self, c): self.color = c                  # noqa: E704
    def set_gobo(self, g): self.gobo = g                    # noqa: E704
    def set_strobe(self, r): self.strobe = float(r)         # noqa: E704
    def set_prism(self, on, rotate=0.0): self.prism = bool(on)  # noqa: E704


class Ctx:
    def __init__(self, n_front: int = 8, n_floor: int = 0,
                 lasers=None) -> None:
        front = [FakeHead("mh%d" % i) for i in range(n_front)]
        floor = [FakeHead("mid%d" % j) for j in range(n_floor)]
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

    # Laser size follows the same field: size = 0.35 + 0.60*wub.
    cue = LASER_CUES["drop_burst"]()
    las = make_laser()
    lctx = Ctx(0, lasers=[las])
    lctx.show = frame(BASE_T, profile="dubstep_bass")
    cue.enter(lctx)
    errs = 0
    for i in range(int(2.0 / DT)):
        t = i * DT
        lctx.now = BASE_T + t
        wub = 0.5 + 0.5 * math.sin(2.0 * math.pi * 2.0 * t)
        lctx.show = frame(lctx.now, profile="dubstep_bass",
                          drop_phase="sustain", drop_env=0.8, wub=wub,
                          last_drop_t=BASE_T)
        cue.render(lctx)
        want = int(min(1.0, 0.35 + 0.60 * wub) * 255)
        if abs(las.ch[las.SIZE] - want) > 2:
            errs += 1
    g.check(errs == 0, "laser size did not follow the wub on %d frames" % errs)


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
    """dnb strobe budget (6 s/song) is metered locally in the sustain."""
    prog = MOVER_PROGRAMS["drop_slam"]()
    ctx = Ctx(8, 4)
    prog.enter(ctx)
    early = late = 0.0
    for t, _ in run(prog, ctx, 9.0,
                    lambda now, t: frame(now, profile="dnb",
                                         drop_phase="sustain", drop_env=0.8,
                                         last_drop_t=BASE_T)):
        s = sum(h.strobe for h in ctx.heads)
        if t < 3.0:
            early += s
        elif t > 7.0:
            late += s
    g.check(early > 0.0, "dnb sustain chains never strobed at all")
    g.check(late == 0.0,
            "strobe budget not enforced: still strobing %.1f after 7 s of a "
            "6 s/song budget" % late)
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

    def run_arc(profile: str, esc: int = 2) -> tuple:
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
        for t, _ in run(prog, ctx, 32.0 * bar_s, arc_frame):
            hot = any(h.strobe > 0.0 for h in ctx.heads)
            for h in ctx.heads:
                h.snap = False
            if hot:
                strobe_s += DT
                if (t / bar_s) % 8.0 < 7.0:
                    off_fill += 1
        return strobe_s, off_fill

    spent, off_fill = run_arc("dubstep_bass")     # 10 s budget
    g.check(spent > 2.0, "STROBE arc never strobed (%.1f s)" % spent)
    g.check(spent <= 10.0 + 2 * DT,
            "dubstep arc spent %.2f s of a 10 s budget" % spent)
    g.check(off_fill == 0,
            "%d strobe frames landed OUTSIDE fill bars" % off_fill)
    spent, _ = run_arc("dnb")                     # 6 s budget < fill demand
    g.check(spent <= 6.0 + 2 * DT,
            "dnb arc spent %.2f s of a 6 s budget - the local meter is not "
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
    """8.6 — APRON: unavailable (the shipped default) renders no in-zone
    frame anywhere; the fixture clamp enforces the caps structurally."""
    import dmx.mover_programs as mp
    from dmx.fixtures import MovingHead, apron_available

    # (a) shipped config: unavailable, and the CANOPY arc + crowd dip
    # never author a tilt below the crowd band.
    g.check(not apron_available(), "APRON is AVAILABLE in shipped config")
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
    low = 0
    for t, _ in run(prog, ctx, 16.0 * bar_s, c_frame):
        low += sum(1 for h in ctx.heads if h.tilt < mp.TILT_FLOOR - 1e-6)
        for h in ctx.heads:
            h.snap = False
    g.check(low == 0,
            "CANOPY arc authored %d below-band tilt frames while APRON is "
            "unavailable" % low)

    # (b) fixture clamp: with a zone recorded, flag OFF lifts the wire out
    # of the zone; flag ON caps dim/strobe/prism and auto-lifts on dwell.
    saved = {k: getattr(cfg, k, None) for k in
             ("MH_APRON_AVAILABLE", "MH_APRON_PAN_LO", "MH_APRON_PAN_HI",
              "MH_APRON_TILT_LO", "MH_APRON_TILT_HI", "MH_APRON_DWELL_S")}
    try:
        cfg.MH_APRON_PAN_LO, cfg.MH_APRON_PAN_HI = 0.40, 0.60
        cfg.MH_APRON_TILT_LO, cfg.MH_APRON_TILT_HI = 0.05, 0.15
        cfg.MH_APRON_DWELL_S = 0.5

        def in_zone(head) -> bool:
            tf = head._read16(head._tilt_ch()) / 65535.0
            pf = head._read16(head._pan_ch()) / 65535.0
            return 0.40 <= pf <= 0.60 and 0.05 <= tf <= 0.15

        def command(head):
            head.set_pan_raw(0.5)
            head.set_tilt_raw(0.10)
            head.set_dimmer(1.0)
            head.set_strobe(0.5)
            head.set_prism(True, rotate=0.5)
            head.snap = True

        cfg.MH_APRON_AVAILABLE = False
        h = MovingHead(name="t", universe=0, addr=1, zone="booth")
        for _ in range(10):
            command(h)
            h.finalize(DT)
        g.check(not in_zone(h),
                "flag OFF but the wire sat inside the down-tilt zone")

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

        # v4 review closure: the auto-lift leaves via the SHALLOW
        # (crowd-safe) edge — with the shipped calibration (TILT_INVERT
        # True, MIN < MAX) that is the LOW raw edge — glides inside the
        # frame slew budget instead of snapping, and the structural caps
        # (dim 0.4 / strobe 0 / prism 0) hold on EVERY in-zone wire frame,
        # the lift glide included, even against a program that re-commands
        # the pose (and full dim/strobe/prism) every single frame.
        h3 = MovingHead(name="t3", universe=0, addr=1, zone="booth")
        wire = []
        for i in range(80):                       # 2 s: dwell + glide + park
            command(h3)
            h3.finalize(DT)
            tf = h3._read16(h3._tilt_ch()) / 65535.0
            wire.append((tf, h3.ch[h3.DIMMER], h3.ch[h3.STROBE],
                         h3.ch[h3.PRISM]))
        tilts = [t for t, _d, _s, _p in wire]
        g.check(min(tilts) < 0.05 - 1e-6,
                "the dwell lift never crossed the SHALLOW edge (min tilt "
                "%.4f) - it parked or left via the deep side" % min(tilts))
        g.check(max(tilts) <= 0.10 + 1e-4,
                "the dwell lift moved the beam DEEPER than the wash aim "
                "(max tilt %.4f > 0.10) - 'nearest edge' picked the deep "
                "boundary" % max(tilts))
        in_zone_rows = [(d, s, p) for t, d, s, p in wire
                        if 0.05 <= t <= 0.15]
        cap = int(0.4 * 255) + 1
        g.check(in_zone_rows and all(d <= cap and s == 0 and p == 0
                                     for d, s, p in in_zone_rows),
                "the structural caps let go on an in-zone frame (the lift "
                "used to skip the cap block)")
        slew = (DT * float(getattr(cfg, "MH_MAX_SLEW_PER_S", 1.4))
                * abs(cfg.MH_TILT_MAX - cfg.MH_TILT_MIN) * 65535.0) + 2.0
        jumps = [abs(tilts[i] - tilts[i - 1]) * 65535.0
                 for i in range(1, len(tilts))]
        g.check(max(jumps) <= slew,
                "the dwell lift snapped %.0f raw units against a %.0f "
                "budget - it must glide like everything else"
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
    t_end = hero[-1][0]
    after = [f for now, f in rows if now > t_end + 0.2]
    g.check(bool(after) and all(f.laser_cue in ("beat_step", "sky_fan")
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
