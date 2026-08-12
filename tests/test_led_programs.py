"""
tests/test_led_programs.py — the ceiling-realism flight test (SONGBRAIN §4/§8,
R6's test list). Plain stdlib script, same posture as test_show_sim.py:

    .venv\\Scripts\\python.exe tests\\test_led_programs.py

It drives the real LedShow host (the "show" effect) with a synthetic ShowFrame
timeline and an injected clock, captures the buffers a fake WLED receives, and
asserts the R6 gates:

  1. registry + wiring (EFFECTS['show'], 72 fps, ten programs, duck-typed
     set_show_frame gate removed from the EffectRunner)
  2. every program x palette x profile, 200 frames, no exception
  3. palette hull compliance — every pixel inside the convex hull of
     {anchors, accent, white, black} (catches any freq_to_hue regression)
  4. depth ordering — booth crest precedes back in depth_wave AND shockwave,
     under BOTH booth_at_strip0 settings
  5. fps invariance — 20 vs 72 fps crest positions agree at matching times
  6. strobe windows <= 10 Hz across any 1 s window (house rule)
  7. no all-black frame while loud > 0.1 outside the gasp; the gasp IS black;
     white stays reserved for drop hits + final-bar blinks
  8. ceremony consumption (trench dim, convergence fill, unison blinks) and
     Director-less operation
  9. 200 ms crossfades on program switches, hard cut into shockwave
"""
from __future__ import annotations

import os
import sys
from itertools import combinations
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg                                              # noqa: E402
from effects import EFFECTS                                       # noqa: E402
from effects.base import AudioState                               # noqa: E402
import effects.led_show as led_show_mod                           # noqa: E402
from effects.led_show import LedShow                              # noqa: E402
from effects.programs import LED_PROGRAM_ORDER, LED_PROGRAMS      # noqa: E402
from effects.programs.base import LED_PROFILES                    # noqa: E402
from show.palettes import PALETTE_ORDER, PALETTES                 # noqa: E402

BPM = 124.0
BEAT_S = 60.0 / BPM
BAR_S = 4.0 * BEAT_S
T0 = 100.0                      # synthetic clock epoch == beat-grid anchor
N_STRIPS = int(cfg.NUM_STRIPS)
N_LEDS = int(cfg.LEDS_PER_STRIP)

TEN = ["breathe", "embers", "depth_wave", "row_tide", "beat_bloom",
       "starfield", "charge", "shockwave", "afterglow_embers", "strobe_wall"]


# ══════════════════════════════════════════════════════════════════════
# Harness
# ══════════════════════════════════════════════════════════════════════
class Group:
    def __init__(self, num, title):
        self.num, self.title = num, title
        self.fails, self.checks = [], 0

    def check(self, cond, msg):
        self.checks += 1
        if not cond:
            self.fails.append(msg)
            return False
        return True

    def report(self, note=""):
        tag = "PASS" if not self.fails else "FAIL"
        extra = (" - " + note) if note else ""
        print("%s  group %d: %s (%d checks)%s"
              % (tag, self.num, self.title, self.checks, extra))
        for msg in self.fails[:6]:
            print("        %s" % msg)
        if len(self.fails) > 6:
            print("        ... and %d more" % (len(self.fails) - 6))
        return not self.fails


class FakeClock:
    """Injected wall clock: the host reads time.perf_counter() through the
    module attribute, so shadowing effects.led_show.time steps the whole
    render path deterministically."""
    def __init__(self):
        self.t = T0

    def perf_counter(self):
        return self.t


CLOCK = FakeClock()
led_show_mod.time = CLOCK        # type: ignore[assignment]


class FakeWLED:
    def __init__(self):
        self.frames = []
        self.solids = []

    def set_pixels(self, pixels):
        self.frames.append(np.array(pixels, copy=True))

    def set_all_segments_solid(self, colors):
        self.solids.append(list(colors))


def drop_fields(now, drop_t):
    """The Director's piecewise drop envelope (same numbers the mover/LED
    fallbacks synthesise), so the synthetic timeline matches the real one."""
    hit_s = float(getattr(cfg, "DROP_HIT_S", 0.5))
    burst_s = float(getattr(cfg, "DROP_BURST_S", 2.6))
    tail_s = float(getattr(cfg, "DROP_TAIL_S", 8.0))
    if drop_t <= 0.0 or now < drop_t:
        return "none", 0.0, (drop_t if drop_t > 0 else 0.0), 0
    age = now - drop_t
    if age < hit_s:
        return "hit", 1.0, drop_t, 1
    if age < burst_s:
        return "burst", 1.0 - 0.35 * ((age - hit_s) / (burst_s - hit_s)), drop_t, 1
    if age < tail_s:
        return "tail", 0.65 * (1.0 - (age - burst_s) / (tail_s - burst_s)), drop_t, 1
    return "none", 0.0, drop_t, 1


def make_frame(now, led_program="breathe", palette="dusk", profile="default",
               loud=0.7, energy=0.6, build=0.0, drop_t=0.0, bpm=BPM,
               reliable=True, **extra):
    beat_s = 60.0 / bpm
    beats_f = max(0.0, (now - T0) / beat_s)
    bi, frac = int(beats_f), beats_f - int(beats_f)
    bpp = 4 * int(getattr(cfg, "PHRASE_BARS", 8))
    phase, env, ldt, dc = drop_fields(now, drop_t)
    return SimpleNamespace(
        t=now, beat_count=bi, pulse_count=bi,
        last_beat_t=T0 + bi * beat_s, next_beat_t=T0 + (bi + 1) * beat_s,
        beat_lead_ok=reliable, beat_phase=frac, bpm=bpm,
        beat_reliable=reliable, bar_count=bi // 4, beat_in_bar=bi % 4,
        phrase_count=bi // bpp, phrase_pos=((bi % bpp) + frac) / bpp,
        section="steady", build_intensity=build, energy=energy, loud=loud,
        silent=False, drop_count=dc, last_drop_t=ldt, drop_phase=phase,
        drop_env=env, look="groove", look_since=T0, palette=palette,
        mover_program="line_wave", laser_cue="off", mode="auto",
        grand_master=1.0, blackout=False,
        led_program=led_program, profile=profile, **extra)


STATE = AudioState()
STATE.sample_smth = 140.0
STATE.energy_low, STATE.energy_mid, STATE.energy_high = 120.0, 110.0, 140.0


def run_show(n_frames, fps, frame_fn):
    """Drive a fresh LedShow through n synthetic frames -> (wled, host, ts)."""
    wled = FakeWLED()
    CLOCK.t = T0
    host = LedShow(wled, cfg)
    host.on_enter()
    ts = []
    for i in range(n_frames):
        now = T0 + i / fps
        CLOCK.t = now
        host.set_show_frame(frame_fn(now))
        host.update(STATE)
        ts.append(now)
    return wled, host, np.array(ts)


def row_means(frames):
    """(n_frames, n_strips) mean brightness per strip."""
    return np.array([f.astype(np.float32).mean(axis=(1, 2)) for f in frames])


# ── Convex-hull membership via supporting hyperplanes ─────────────────
def hull_facets(points):
    pts = np.asarray(points, dtype=np.float64)
    facets = []
    for i, j, k in combinations(range(len(pts)), 3):
        a, b, c = pts[i], pts[j], pts[k]
        nrm = np.cross(b - a, c - a)
        ln = np.linalg.norm(nrm)
        if ln < 1e-9:
            continue
        nrm = nrm / ln
        d = float(nrm @ a)
        s = pts @ nrm - d
        if s.max() <= 1e-6:
            facets.append((nrm, d))
        elif s.min() >= -1e-6:
            facets.append((-nrm, -d))
    return facets


def hull_violation(pixels, facets):
    """Worst signed distance (8-bit units) of any pixel outside any facet."""
    p = pixels.reshape(-1, 3).astype(np.float64)
    worst = 0.0
    for nrm, d in facets:
        v = float((p @ nrm - d).max())
        if v > worst:
            worst = v
    return worst


def crest_first_peak_times(frames, ts, lo=0):
    """Per strip: time of that strip's max brightness within the window."""
    rm = row_means(frames[lo:])
    return np.array([ts[lo:][int(np.argmax(rm[:, s]))]
                     for s in range(rm.shape[1])])


def max_edges_per_second(frames, ts, fps):
    """Max count of OFF->ON transitions of the frame-mean in any 1 s window."""
    means = np.array([f.astype(np.float32).mean() for f in frames])
    if means.max() <= 0:
        return 0
    lo, hi = float(means.min()), float(means.max())
    on = means > lo + 0.35 * (hi - lo)
    edges = np.flatnonzero(on[1:] & ~on[:-1]) + 1
    if len(edges) == 0:
        return 0
    w = int(round(fps))
    return int(max(np.sum((edges >= e) & (edges < e + w)) for e in edges))


def main() -> int:
    ok = True
    profiles = list(LED_PROFILES.keys())

    # ── group 1: registry + wiring ─────────────────────────────────────
    g = Group(1, "registry + wiring")
    g.check("show" in EFFECTS, "EFFECTS['show'] missing")
    g.check(EFFECTS.get("show") is LedShow, "EFFECTS['show'] is not LedShow")
    g.check(cfg.EFFECT_HTTP_FPS.get("show") == 72,
            "EFFECT_HTTP_FPS['show'] != 72")
    g.check(list(LED_PROGRAM_ORDER) == TEN,
            "LED_PROGRAM_ORDER != R6's ten: %r" % (LED_PROGRAM_ORDER,))
    g.check(set(LED_PROGRAMS) == set(TEN), "LED_PROGRAMS keys mismatch")
    # Flipped by the wave-3 evals gate (SONGBRAIN 8). The assertion stays —
    # inverted — because the default ceiling is a shipped decision, not a
    # preference: 'show' is what the room starts on, and auto_pilot must remain
    # reachable (key A) rather than being removed.
    g.check(cfg.DEFAULT_EFFECT == "show",
            "DEFAULT_EFFECT is %r, expected 'show' (wave-3 gate flipped it)"
            % cfg.DEFAULT_EFFECT)
    g.check("auto_pilot" in EFFECTS,
            "auto_pilot was removed - the legacy ceiling stays on key A")
    g.check(set(profiles) == {"default", "edm", "dnb", "house", "pop_hiphop"},
            "LED_PROFILES keys wrong: %r" % profiles)
    src = open(os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "soundserver.py"), encoding="utf-8").read()
    g.check('if name == "auto_pilot":' not in src,
            "EffectRunner still gates set_show_frame on the auto_pilot name")
    ok &= g.report()

    # ── group 2 + 3: matrix no-exception, palette hull compliance ─────
    g2 = Group(2, "program x palette x profile, 200 frames, no exception")
    g3 = Group(3, "palette hull compliance (anchors+accent+white+black)")
    facets_by_pal = {}
    for pal_name in PALETTE_ORDER:
        p = PALETTES[pal_name]
        verts = list(p.anchors) + [p.accent, (255, 255, 255), (0, 0, 0)]
        facets_by_pal[pal_name] = hull_facets(verts)
        g3.check(len(facets_by_pal[pal_name]) >= 4,
                 "%s: degenerate hull (%d facets)" %
                 (pal_name, len(facets_by_pal[pal_name])))

    for prog in TEN:
        for pal in PALETTE_ORDER:
            for prof in profiles:
                def tl(now, _p=prog, _pal=pal, _pr=prof):
                    i = (now - T0) * 72.0
                    return make_frame(now, led_program=_p, palette=_pal,
                                      profile=_pr,
                                      build=min(1.0, i / 80.0),
                                      drop_t=T0 + 100.0 / 72.0)
                try:
                    wled, _h, ts = run_show(200, 72, tl)
                except Exception as e:  # noqa: BLE001
                    g2.check(False, "%s/%s/%s raised: %r" % (prog, pal, prof, e))
                    continue
                fr = wled.frames
                g2.check(len(fr) == 200 and fr[0].shape == (N_STRIPS, N_LEDS, 3)
                         and fr[0].dtype == np.uint8,
                         "%s/%s/%s bad capture" % (prog, pal, prof))
                if prof == "default":
                    v = max(hull_violation(f, facets_by_pal[pal])
                            for f in fr[::5])
                    g3.check(v <= 3.0, "%s/%s outside hull by %.1f (8-bit)"
                             % (prog, pal, v))
    ok &= g2.report("%d runs" % (len(TEN) * len(PALETTE_ORDER) * len(profiles)))
    ok &= g3.report()

    # ── group 4: depth ordering, both booth_at_strip0 settings ────────
    g = Group(4, "depth ordering (booth crest precedes back, both flips)")
    saved_depth = dict(cfg.CEILING_DEPTH)
    try:
        for booth0 in (True, False):
            cfg.CEILING_DEPTH["booth_at_strip0"] = booth0
            booth_strip = 0 if booth0 else N_STRIPS - 1
            back_strip = N_STRIPS - 1 if booth0 else 0

            # depth_wave: one crest per bar rolling booth -> back.
            n = int(BAR_S * 72)
            wled, _h, ts = run_show(n, 72, lambda now: make_frame(
                now, led_program="depth_wave"))
            tp = crest_first_peak_times(wled.frames, ts)
            g.check(tp[booth_strip] < tp[back_strip] - 0.2,
                    "depth_wave booth0=%s: booth %.3f !< back %.3f"
                    % (booth0, tp[booth_strip], tp[back_strip]))
            order = tp[np.argsort([abs(s - booth_strip)
                                   for s in range(N_STRIPS)])]
            g.check(np.all(np.diff(order) >= -2.5 / 72.0),
                    "depth_wave booth0=%s: crest times not monotonic along "
                    "depth: %s" % (booth0, np.round(tp - ts[0], 3)))

            # shockwave burst: the first wavefront lap, booth -> back. The
            # run starts just after the hit and covers slightly less than one
            # lap, so each row's global max is that single front passing it
            # (the strobe gate's OFF frames sit at the floor and cannot win).
            drop_t = T0 - 0.6                       # hit over, burst begins
            wled, _h, ts = run_show(int(1.9 * 72), 72, lambda now: make_frame(
                now, led_program="shockwave", drop_t=drop_t))
            tw = crest_first_peak_times(wled.frames, ts)
            g.check(tw[booth_strip] < tw[back_strip] - 0.2,
                    "shockwave burst booth0=%s: booth %.3f !< back %.3f"
                    % (booth0, tw[booth_strip], tw[back_strip]))
            order = tw[np.argsort([abs(s - booth_strip)
                                   for s in range(N_STRIPS)])]
            g.check(np.all(np.diff(order) >= -2.5 / 72.0),
                    "shockwave burst booth0=%s: front times not monotonic "
                    "along depth: %s" % (booth0, np.round(tw - ts[0], 3)))
    finally:
        cfg.CEILING_DEPTH.clear()
        cfg.CEILING_DEPTH.update(saved_depth)
    ok &= g.report()

    # ── group 5: fps invariance (20 vs 72) ─────────────────────────────
    g = Group(5, "fps invariance (20 vs 72 fps crest positions)")
    runs = {}
    for fps in (20, 72):
        wled, _h, ts = run_show(int(6.5 * fps), fps, lambda now: make_frame(
            now, led_program="depth_wave"))
        runs[fps] = (wled.frames, ts)
    for t_rel in (2.0, 3.0, 5.0):
        rows = {}
        for fps in (20, 72):
            frames, ts = runs[fps]
            i = int(np.argmin(np.abs(ts - (T0 + t_rel))))
            rows[fps] = int(np.argmax(frames[i].astype(np.float32)
                                      .mean(axis=(1, 2))))
        g.check(abs(rows[20] - rows[72]) <= 1,
                "depth_wave t=%.1f: crest row %d @20fps vs %d @72fps"
                % (t_rel, rows[20], rows[72]))
    # shockwave burst front, sampled mid gate-ON windows (age = (k+0.25)/8)
    for fps in (20, 72):
        wled, _h, ts = run_show(int(3.0 * fps), fps, lambda now: make_frame(
            now, led_program="shockwave", drop_t=T0 + 0.5))
        runs[fps] = (wled.frames, ts)
    for age in (0.78125, 1.03125, 1.28125):
        rows = {}
        for fps in (20, 72):
            frames, ts = runs[fps]
            i = int(np.argmin(np.abs(ts - (T0 + 0.5 + age))))
            rows[fps] = int(np.argmax(frames[i].astype(np.float32)
                                      .mean(axis=(1, 2))))
        g.check(abs(rows[20] - rows[72]) <= 1,
                "shockwave age=%.2f: front row %d @20fps vs %d @72fps"
                % (age, rows[20], rows[72]))
    ok &= g.report()

    # ── group 6: strobe windows <= 10 Hz in any 1 s window ─────────────
    g = Group(6, "strobe windows <= 10 Hz (wall clock, any 1 s window)")
    for prog, prof, kw in (("shockwave", "default", dict(drop_t=T0 + 0.3)),
                           ("shockwave", "dnb", dict(drop_t=T0 + 0.3)),
                           ("strobe_wall", "edm", dict(energy=0.9)),
                           ("charge", "edm", dict(build=0.9))):
        n = int((16.0 if prog == "charge" else 3.5) * 72)
        wled, _h, ts = run_show(n, 72, lambda now, _p=prog, _f=prof, _k=kw:
                                make_frame(now, led_program=_p, profile=_f, **_k))
        e = max_edges_per_second(wled.frames, ts, 72)
        g.check(e <= 10, "%s/%s: %d rising edges in a 1 s window" % (prog, prof, e))
    ok &= g.report()

    # ── group 7: black + white discipline ─────────────────────────────
    g = Group(7, "no black while loud (outside gasp); white discipline")
    for prog in TEN:
        wled, _h, ts = run_show(260, 72, lambda now, _p=prog: make_frame(
            now, led_program=_p, drop_t=T0 + 60.0 / 72.0))
        worst = min(int(f.max()) for f in wled.frames)
        g.check(worst >= 2, "%s: all-black frame while loud=0.7 (max=%d)"
                % (prog, worst))
    # the gasp: a published room dim of 0 = black, honored exactly
    wled, _h, ts = run_show(40, 72, lambda now: make_frame(
        now, led_program="breathe", ceremony_dim=0.0))
    g.check(max(int(f.max()) for f in wled.frames) == 0,
            "gasp (dim 0) did not black the ceiling")
    # white reserved: groove/ambient programs, no drop, no final bar
    for prog in ("breathe", "embers", "depth_wave", "row_tide", "beat_bloom",
                 "starfield"):
        wled, _h, ts = run_show(200, 72, lambda now, _p=prog: make_frame(
            now, led_program=_p, build=0.2))
        white = any(bool((f.min(axis=2) >= 250).any()) for f in wled.frames)
        g.check(not white, "%s painted pure white outside drop/final bar" % prog)
    ok &= g.report()

    # ── group 8: ceremony consumption + Director-less ──────────────────
    g = Group(8, "ceremony (trench/convergence/blinks/gasp) + Director-less")
    drop_at = T0 + 10.0

    def ceremony_tl(now, dim_override=None):
        ttd = drop_at - now
        bars = ttd / BAR_S if ttd > 0 else -1.0
        dim = 0.75 if ttd > 0 else 1.0
        if 0.0 < ttd <= BEAT_S:
            dim = 0.0                        # THE GASP: one dark beat
        if dim_override is not None:
            dim = dim_override
        return make_frame(now, led_program="breathe",
                          drop_t=drop_at, bars_to_drop=bars,
                          drop_ceremony=3, ceremony_dim=dim)

    wled, _h, ts = run_show(int(11.5 * 72), 72, ceremony_tl)
    frames = wled.frames
    rel = ts - T0
    # trench: the host must NOT pre-dim its buffer — room_dim rides the
    # published grand_master, applied once at the controller gain
    # (set_output_gain); re-applying it here would SQUARE the trench on the
    # ceiling while the movers ride it once (wave-2 gate fix).
    wled_ref, _h2, _ts2 = run_show(int(11.5 * 72), 72, lambda now: make_frame(
        now, led_program="breathe"))
    i0, i1 = 30, 90                          # bars_to_drop > 4 here
    m_dim = np.mean([frames[i].astype(np.float32).mean() for i in range(i0, i1)])
    m_ref = np.mean([wled_ref.frames[i].astype(np.float32).mean()
                     for i in range(i0, i1)])
    g.check(abs(m_dim - m_ref) <= 0.05 * m_ref + 0.6,
            "ceiling pre-dimmed its buffer (%.2f vs ref %.2f) — room_dim "
            "already rides grand_master; applying it here doubles the trench"
            % (m_dim, m_ref))
    # convergence at ~2 bars out: booth side outshines the back wall
    i2 = int(np.argmin(np.abs(rel - (10.0 - 2.0 * BAR_S))))
    rm = frames[i2].astype(np.float32).mean(axis=(1, 2))
    g.check(rm[0] > 2.0 * rm[N_STRIPS - 1] + 1.0,
            "convergence fill missing (booth %.1f vs back %.1f)"
            % (rm[0], rm[N_STRIPS - 1]))
    # unison blinks in the last bar: at least two near-white dimmed frames
    last_bar = [f for f, r in zip(frames, rel)
                if 10.0 - BAR_S <= r < 10.0 - BEAT_S]
    blinks = sum(1 for f in last_bar if f.min(axis=2).mean() > 100.0)
    g.check(blinks >= 2, "unison blinks missing in the final bar (%d)" % blinks)
    # gasp beat black, then the hit lands
    gasp = [f for f, r in zip(frames, rel) if 10.0 - BEAT_S + 0.02 <= r < 9.99]
    g.check(gasp and max(int(f.max()) for f in gasp) == 0,
            "gasp beat was not black")
    hit = [f for f, r in zip(frames, rel) if 10.02 <= r < 10.3]
    g.check(hit and min(int(f.max()) for f in hit) >= 2,
            "ceiling did not come back for the drop after the gasp")
    # Director-less: no frame at all, clocks synthesised from AudioState
    wled = FakeWLED()
    CLOCK.t = T0
    host = LedShow(wled, cfg)
    host.on_enter()
    st = AudioState()
    st.sample_smth = 120.0
    err = None
    try:
        for i in range(100):
            CLOCK.t = T0 + i / 50.0
            st.last_pulse_t = T0 + 0.5 * int((i / 50.0) / 0.5)
            host.set_show_frame(None)
            host.update(st)
    except Exception as e:  # noqa: BLE001
        err = e
    g.check(err is None, "Director-less run raised: %r" % (err,))
    g.check(len(wled.frames) == 100 and
            min(int(f.max()) for f in wled.frames) >= 2,
            "Director-less ceiling went dark")
    ok &= g.report()

    # ── group 9: crossfades (200 ms melt; hard cut into shockwave) ────
    g = Group(9, "program crossfades (melt) + hard cut into impact")
    switch_t = T0 + 40.0 / 72.0

    def ab(now, target):
        prog = "breathe" if now < switch_t else target
        return make_frame(now, led_program=prog,
                          drop_t=(switch_t if target == "shockwave" else 0.0))

    # soft switch: host A melts from breathe into depth_wave and converges
    # onto host B, which starts depth_wave cold at the same instant.
    wa, _ha, tsa = run_show(120, 72, lambda now: ab(now, "depth_wave"))
    wb = FakeWLED()
    CLOCK.t = switch_t - 1.0 / 72.0
    hb = LedShow(wb, cfg)
    hb.on_enter()
    # one warmup frame so host B's dt/phase bookkeeping matches host A's
    # (A's first depth_wave render already carries a full frame of dt)
    for i in range(81):
        now = switch_t + (i - 1) / 72.0
        CLOCK.t = now
        hb.set_show_frame(make_frame(now, led_program="depth_wave"))
        hb.update(STATE)
    i_sw = int(np.argmin(np.abs(tsa - switch_t)))
    d_early = np.abs(wa.frames[i_sw + 3].astype(np.float32)
                     - wb.frames[1 + 3].astype(np.float32)).mean()
    d_late = np.abs(wa.frames[i_sw + 30].astype(np.float32)
                    - wb.frames[1 + 30].astype(np.float32)).mean()
    g.check(d_early > 1.0, "no melt: frame 3 after switch already identical")
    g.check(d_late <= 1.0, "melt never converged (mean delta %.2f)" % d_late)
    # hard cut: the first frame into shockwave's hit is the solid wall
    wa, _ha, tsa = run_show(50, 72, lambda now: ab(now, "shockwave"))
    first = wa.frames[i_sw]
    g.check(int(first.min()) >= 150,
            "cut into shockwave hit was blended (min=%d)" % int(first.min()))
    ok &= g.report()

    print("\n%s — test_led_programs" % ("ALL GREEN" if ok else "FAILURES"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
