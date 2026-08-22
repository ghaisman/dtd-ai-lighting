# -*- coding: utf-8 -*-
"""_build_excision_bunker_buster.py - builds
docs/shows/excision_bunker_buster.timecode.json (v1.0, exclusive).

Excision, Subtronics - Bunker Buster VIP. 145.000 BPM constant, 4/4,
downbeat0 = 0.0000 s, 291.310375 s = EXACTLY 176 bars. Authored FROM
SCRATCH against docs/shows/CHOREO_PROCESS.md (the pipeline + the law
table), docs/research/RL-BRIEF.md (the laws + the drop template),
docs/shows/AUTHORING.md (the mechanics) and the analyst's verified annex
docs/shows/excision_bunker_buster_timeline.json.

THE CENTRAL DIRECTION (user, 2026-08-22) is DYNAMIC RANGE, read as a
CONTRAST law:

  * the DROPS keep everything - bright fans, beams, chops, scanning, the
    full template, L4's 6-12 laser ev/bar;
  * every NON-DROP section is CALM - one sustained statement instead of a
    busy one, slow parameter movement (angle sweeps at the slow end of the
    measured smooth band, size breathing over BARS), gradients (seg16 /
    seg32 with a forward flow), PLANES and TUNNELS (two_lines, line pairs,
    concentric-reading shapes), long holds and REAL DARKNESS: this show is
    laser-dark for the first 8 bars, for both kill bars, for both void
    bars, for four bars of the breakdown and for the whole tail;
  * the MOVERS inside a drop are OFF or a ~0.04 silhouette with a gobo or
    prism program, chosen so consecutive drops differ (D1 OFF, D1B
    silhouette + prism_rake, D2 OFF, D2B silhouette + scatter_chase).

WHAT THE ANALYST FOUND THAT CHANGES THE CRAFT (all of it answered here):

  1. THERE ARE NO RISERS. The only uplift ramp in the track leads into the
     MELODIC RETURN, not into a drop; both drops are approached by
     SUBTRACTION (-27.6 dB of 8-16 kHz in the two bars before DROP 1). So
     every build here DESCENDS - the picture contracts, the colour cools,
     the pair converges - and nothing rises.
  2. THE PRE-SLAM VOID IS A LOW-END VOID, NOT A BLACKOUT. Broadband RMS
     still bursts to -13.9 dBFS at 60.49 s while 20-150 Hz sits at -70.9.
     So the starve bar keeps a thin white line CHOPPING through its first
     two beats and the room only goes black for the last 1.5 beats,
     ending AT the slam.
  3. THE IN-DROP SUB GATE CLOSES ON BEAT 4 OF THE BAR BEFORE. Bars
     41/45/49, 65/69/73, 125/129/133 and 149/153/157 (1-based) are gated;
     the gate closes 1.66 s earlier than a bar-line cue would. Every drop
     is therefore built on the music's own 4-bar cycle: the beat-4 rest,
     then the gated bar carries the drop's SHAPE FAMILY as the carrier.
  4. THE SUB LAGS THE TRANSIENT BY +25.6 ms. Every flash, stab and slam is
     authored to the BROADBAND transient (the kick lane), never to the sub.
  5. BARS 85-168 ARE A RE-RENDER OF BARS 1-84. The music repeats; the SHOW
     does not. Every mirrored section gets a different statement, a
     different family, a different palette and a different gesture
     vocabulary - that is the whole answer to a track that plays itself
     twice.
  6. THE WUB LANE IS EMPTY IN ALL FOUR DROPS (a demucs separation failure,
     documented by the analyst, not worked around). The drop tick layer
     therefore answers the KICK (2.3-6.4 onsets/bar) and the SNARE
     (3.6-6.8) - the two lanes that ARE voted there - and the growl's own
     onsets (the annex's single-method `growl_supplement`) are used only to
     CHARACTERISE a cluster (a cluster with a growl in it gets the
     aperture; one without gets the gate or the x punch). No instant in
     this file comes from an unvoted measurement.
  7. BOTH DROP SLAMS FAIL THE ROOM AS ANCHORS. The ladder ships the
     analyst's 19 room-scored anchors verbatim - the starve bars at
     59.5857 / 198.6207 stand in for the slams - and arms at 1.388 s.

Calibration in force (config.py + dmx/laser_bench.json, 2026-08-21):
CH14 band 8-32 with 0 = down; 85 verified wheel shapes; the CH4/CH5 chop
floor is an ABSOLUTE 150 ms (a 16th of the BENCH's 90 BPM, floored to
whole DMX frames), so at 145 BPM chops sit on EIGHTHS (206.9 ms), never
16ths; x travel 0.6 span/beat; angle sweeps smooth 1.0-4.0 half-turns per
90-BPM bar; the gate floor is 3 frames; CH16 write-on is REFUSED and is
not authored.

The JSON is the authority. This builder is deterministic: two runs
produce a byte-identical file.
"""
import bisect, json, os, sys

ROOT = r"C:\Users\gmhai\Downloads\files"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from dmx.laser import worst_dev_size_cap        # the measured extent rule
from dmx.laser_authored import extent_family    # the shape FAMILY behind a class
from config import LASER_PATTERN_TAGS           # the bench tags

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "docs", "shows", "excision_bunker_buster.timecode.json")
PLAN = os.path.join(HERE, "_build_excision_bunker_buster_plan.json")

# -- the verified grid (annex bpm block, five independent methods) ------
BPM = 145.0
DB0 = 0.0
BAR = 1.6551724138
BEAT = BAR / 4.0
B16 = BAR / 16.0
DUR = 291.310375
MIRROR_LAG = 139.0344828          # bars 85-168 == bars 1-84, exactly

FRAME = 0.025
GATE_MS = 75                      # bench gate_min_frames 3
BLACK_FRAMES = 3
# The bench verified the mid-scan CH4/CH5 switch at `chop_min_note` of the
# BENCH SESSION's 90 BPM - an ABSOLUTE 166.7 ms, floored to whole DMX
# frames = 150 ms. At 145 BPM a 16th is 103.4 ms (under the floor) and an
# EIGHTH is 206.9 ms, so every chop in this show is an eighth.
_CHOP_NOTE = str(LASER_PATTERN_TAGS.get("chop_min_note", "1/16"))
_CHOP_BPM = float(LASER_PATTERN_TAGS.get("chop_note_bpm", 90.0) or 90.0)
CHOP_MIN_S = int(((60.0 / _CHOP_BPM) * 4.0 / float(_CHOP_NOTE.split("/")[-1]))
                 / FRAME + 1e-9) * FRAME
CHOP_MIN_MS = CHOP_MIN_S * 1000.0
CHOP_MS = 200.0                   # an eighth at 145 BPM is 206.9 ms

_BENCH = json.load(open(os.path.join(ROOT, "dmx", "laser_bench.json"),
                        encoding="utf-8"))
PCLASS = {k: extent_family(v["extent_class"])
          for k, v in _BENCH["patterns"].items() if v.get("verified")}


def pclass(name):
    if name not in PCLASS:
        raise SystemExit("pattern %r is not a verified wheel entry" % name)
    return PCLASS[name]


# The FLAT half of the wheel (no height of its own at angle 0) vs the TALL
# half (every closed / 2-D shape, which hangs below its centre even flat).
FLAT = {k for k, v in _BENCH["patterns"].items()
        if v.get("extent_class") in ("fanlike", "line", "dot")}

# -- Y PLACEMENT on the 8-32 band (25 steps, 0 = down) ------------------
Y_TOP = 1.0       # every TALL shape + every slam bar: the cap is largest (0.50)
Y_HERO = 0.85     # flat HERO bars (the crossed X on the wide fan): cap 0.41
Y_RIDE = 0.70     # flat RIDE carriers the family chops over: cap 0.35
Y_FLAT = 0.60     # flat statements nothing tall chops over
Y_CALM = 0.55     # the calm half's flat planes - the lowest of the flat band


def tall(name):
    return name not in FLAT


def flat_cap(y):
    return worst_dev_size_cap(float(y), 1.0)


def cap_size(y=Y_TOP):
    c = flat_cap(y)
    v = int(c * 100.0) / 100.0
    return v if v <= c + 1e-9 else v - 0.01


RIDE_AP = cap_size(Y_RIDE)        # 0.35
HERO_AP = cap_size(Y_HERO)        # 0.41
TOP_AP = cap_size(Y_TOP)          # 0.50
CALM_AP = cap_size(Y_CALM)        # 0.27


def tb(bar, b16=0.0):
    """Show bar (0-based) -> seconds. The annex's bars are 1-based, so
    show bar N is annex bar N+1."""
    return round(DB0 + bar * BAR + b16 * B16, 4)


CUES = []
BARS = {}


def plan(bar, **kw):
    row = BARS.setdefault(bar, {})
    for k, v in kw.items():
        if k in row and row[k] and v:
            row[k] = row[k] + " | " + v
        else:
            row[k] = v


# -- the bed -----------------------------------------------------------
# The user's decisions: lasers pinned at 100 %, ceiling + triangle 0.25
# HARD (strobe-class exempt), movers at a 0.10 bed - and, from 2026-08-22,
# movers OFF or a 0.04 SILHOUETTE inside every drop. Mover levels are
# written here as the REAL value (no scaling): 0.10 is the bed, 0.04 the
# silhouette, 0.0 off. The header's bed.level stays 0.25 (the L12 ceiling
# for all three wash surfaces).
MOVER_BED = 0.10
MOVER_SIL = 0.04
CEIL_BED = 0.25
TRI_BED = 0.25


def cue(at, label, track, action, params=None, **extra):
    c = {"at": at, "label": label, "track": track, "action": action,
         "params": params or {}}
    c.update(extra)
    CUES.append(c)
    return c


def B(bar, b16=0):
    return {"bar": bar, "beat16": b16}


def T(t):
    return {"t_s": round(float(t), 4)}


def tcue(c):
    a = c["at"]
    if "t_s" in a:
        return float(a["t_s"])
    return tb(a["bar"], a.get("beat16", 0))


# ======================================================================
# THE STATEMENT IN FORCE - every excursion is priced against it
# ======================================================================
XBASE = []      # (t, x, symmetry)
PBASE = []      # (t, pattern)
SBASE = []      # (t, size)
YBASE = []      # (t, y)


def base_of(rows, t, default):
    best = default
    for t0, v in rows:
        if t0 <= t + 1e-6:
            best = v
    return best


def base_pattern(t):
    return base_of(PBASE, t, "fan")


def base_size(t):
    return base_of(SBASE, t, 0.5)


def base_y(t):
    return base_of(YBASE, t, Y_TOP)


def base_x(t):
    best = (0.28, "mirror")
    for t0, x, sym in XBASE:
        if t0 <= t + 1e-6:
            best = (x, sym)
    return best


def check_tall(t, pat, size, y, what):
    """A TALL shape never carries light below the floor the user marked:
    size <= worst_dev_size_cap(y, 1.0). The engine's L14 keys on rotation
    only and cannot see a round shape parked flat, so the SHOW refuses."""
    if tall(pat) and float(size) > flat_cap(y) + 0.005:
        raise SystemExit(
            "extent: %s at %.3f puts %s at size %.2f, y %.2f - the flat-shape "
            "cap there is %.2f (author it at y 1.0 and <= %.2f)"
            % (what, t, pat, size, y, flat_cap(y), cap_size()))


def state(at, label, **p):
    if "pattern" in p:
        pclass(p["pattern"])
    c = cue(at, label, "lasers", "state", p)
    t = tcue(c)
    if "x" in p or "symmetry" in p:
        x0, sym0 = base_x(t)
        XBASE.append((t, float(p.get("x", x0)), p.get("symmetry", sym0)))
        XBASE.sort(key=lambda r: r[0])
    if "pattern" in p:
        PBASE.append((t, p["pattern"]))
        PBASE.sort(key=lambda r: r[0])
    if "size" in p:
        SBASE.append((t, float(p["size"])))
        SBASE.sort(key=lambda r: r[0])
    if "y" in p:
        YBASE.append((t, float(p["y"])))
        YBASE.sort(key=lambda r: r[0])
    if p.get("unit", "both") == "both" and ("pattern" in p or "size" in p
                                            or "y" in p):
        check_tall(t, base_pattern(t), base_size(t), base_y(t),
                   "statement %r" % label[:60])
    return c


def lstep(at, label, dim, value, dur_ms, unit="both", env=None, onsets=None):
    p = {"dim": dim, "value": value, "dur_ms": round(float(dur_ms), 1),
         "unit": unit}
    if env:
        p["env"] = env
    if onsets:
        p["onsets"] = onsets
    c = cue(at, label, "lasers", "step", p)
    if dim == "size":
        t = tcue(c)
        check_tall(t, base_pattern(t), float(value), base_y(t),
                   "size step %r" % label[:50])
    return c


def size_stab(at, label, value, dur_ms=200, env=None, onsets=None):
    return lstep(at, label, "size", value, dur_ms, env=env or [0, 2, 6],
                 onsets=onsets)


def chop(at, label, unit="both", ms=GATE_MS, onsets=None):
    p = {"dim": "gate", "value": "chop", "dur_ms": ms, "unit": unit}
    if onsets:
        p["onsets"] = onsets
    return cue(at, label, "lasers", "step", p)


def yflip_cut(at, label, value=1, dur_ms=400, unit="both", onsets=None):
    return lstep(at, label, "yflip", value, dur_ms, unit=unit, onsets=onsets)


GEST = json.load(open(os.path.join(HERE, "_gestures.json"),
                      encoding="utf-8"))["gestures"]


def gesture_ops_check(t, kind):
    """A per-unit x / angle op is room space only under UNISON (the
    renderer re-maps a pair-space value by the statement's symmetry)."""
    spec = GEST.get(kind) or {}
    if not spec:
        raise SystemExit("gesture %r is not in _gestures.json" % kind)
    sym = base_x(t)[1]
    for op in spec.get("ops", []):
        if op.get("dim") in ("x", "angle") and op.get("unit") in ("L", "R") \
                and sym != "unison":
            raise SystemExit(
                "per-unit %s op in gesture %s at %.3f under symmetry %s"
                % (op.get("dim"), kind, t, sym))


# P1-1: every authored canon, as (t0, t1, offset_s). The engine delays the
# right unit's EXCURSIONS by canon_offset beats and leaves its STATEMENT
# undelayed (dmx/laser_authored.py l.1344-1370: "the BASE state is shared -
# only the excursions are delayed"), so inside a canon window unit R draws a
# CH4/CH5 timeline nobody authored: statement pattern changes at their own
# instants, chop edges canon_offset late. That is where the critic's three
# one-frame holds came from, and no L-side audit can see them.
CANONS = []
_CANON_BEATS = {"1/8": 0.5, "1/4": 1.0, "1/2": 2.0, "1": 1.0}


def gesture(at, label, kind, **p):
    p = dict(p)
    p["kind"] = kind
    t = tcue({"at": at})
    gesture_ops_check(t, kind)
    if kind == "canon":
        off = p.get("offset", "1/8")
        cs = (_CANON_BEATS.get(str(off).strip(), 0.5)
              if isinstance(off, str) else float(off)) * BEAT
        CANONS.append((t, t + float(p.get("bars", 4.0)) * BAR, cs))
    return cue(at, label, "lasers", "gesture", p)


def canon_at(t):
    """The canon offset in force at `t`, or 0.0. A chop authored here is
    replayed on R that much later while the STATEMENT it returns to is
    not - so both timelines have to clear the bench's 150 ms."""
    for t0, t1, cs in CANONS:
        if t0 - 1e-6 <= t < t1 + 1e-6:
            return cs
    return 0.0


def burst(at, label, hz=8.0, ms=250):
    """A burst that really strobes: 8 Hz x 0.25 s = 2 cycles."""
    return gesture(at, label, "strobe_burst", hz=hz, ms=ms)


def black(at, label, frames=BLACK_FRAMES):
    return gesture(at, label, "black_stab", frames=frames)


def rest(at, label, dur_ms):
    """A LASER REST - both heads out. L8 wants one of >= 1/8 per 2 bars
    inside every drop, and the direction wants whole bars of it outside."""
    return lstep(at, label, "lit", 0, dur_ms)


def wipe(at, label, beats=1.0, span=0.6):
    t = tcue({"at": at})
    x0, sym = base_x(t)
    if sym in ("unison", "crossed"):
        raise SystemExit("wipe at %.3f under %s" % (t, sym))
    if span / beats > 0.6 + 1e-9:
        raise SystemExit("wipe at %.3f over the 0.6 span/beat cap" % t)
    if x0 + span > 1.0 + 1e-9:
        raise SystemExit("wipe at %.3f leaves the scan field" % t)
    return gesture(at, label, "wipe_through", beats=beats, span=span)


def uncross(at, label, beats=1.0, span=0.40, land_label=None):
    """The statement leaves CROSSED for MIRROR x 0.75 AT the gesture
    instant (byte-identical to the held X), one `both` ramp opens the X
    into a parallel pair, and the landing statement restates the ramp's
    end so nothing jumps."""
    t = tcue({"at": at})
    if span / beats > 0.6 + 1e-9:
        raise SystemExit("uncross at %.3f over the 0.6 span/beat cap" % t)
    if base_x(t) != (0.75, "mirror"):
        state(at, "UN-CROSS leaves CROSSED at t0: MIRROR x 0.75 (L 0.75 / "
                  "R 0.25 - the same picture as the held X)",
              unit="both", symmetry="mirror", x=0.75)
    g = gesture(at, label, "uncross", beats=beats, span=span)
    state(T(t + beats * BEAT),
          land_label or "the un-cross lands: MIRROR x %.2f (the ramp's end, "
                        "no jump)" % (0.75 - span),
          unit="both", x=round(0.75 - span, 3))
    return g


BOUNCES = []            # (t0, t1, unit) - every authored y pulse


def bounce(at, label, to=0.20, beats=0.75, steps=5, unit="both", x4=False):
    """G13 THE PULSE (the user's 'bouncing fans'): CH14 SNAPS to `to` on
    the note and climbs back to the statement's y over `beats`. L18 prices
    amp_bytes / D_frames against the measured 0.5-2.0 ladder at THIS
    tempo, so every call below is sized here first."""
    t = tcue({"at": at})
    y0 = base_y(t)
    amp = abs(y0 - float(to)) * 24.0
    dfr = ((steps - 1) / float(steps)) * beats * (60.0 / BPM) * 40.0
    rate = amp / max(1e-9, dfr)
    if not (0.5 - 1e-6 <= rate <= 2.0 + 1e-6):
        raise SystemExit("fan_bounce at %.3f: %.2f bytes/frame (ladder "
                         "0.5-2.0); amp %.1f bytes over %.1f frames"
                         % (t, rate, amp, dfr))
    if steps - 1 > amp + 1e-6:
        raise SystemExit("fan_bounce at %.3f: %d steps over %.1f bytes"
                         % (t, steps, amp))
    if beats * (60.0 / BPM) * 40.0 / steps < 1.0 - 1e-6:
        raise SystemExit("fan_bounce at %.3f: steps closer than a DMX frame"
                         % t)
    pat = base_pattern(t)
    if tall(pat):
        raise SystemExit("fan_bounce at %.3f on TALL shape %s - the extent "
                         "cap pumps CH8 while CH14 travels" % (t, pat))
    # the x4 train is ONE pulse per BEAT, so it runs three beats plus the
    # last pulse's own climb - not four times the climb.
    BOUNCES.append((t, t + (3.0 * BEAT if x4 else 0.0) + beats * BEAT, unit))
    return gesture(at, label, "fan_bounce_x4" if x4 else "fan_bounce",
                   to=to, beats=beats, steps=steps, unit=unit)


def bounce4(at, label, to=0.20, beats=0.75, steps=5, unit="both"):
    return bounce(at, label, to=to, beats=beats, steps=steps, unit=unit,
                  x4=True)


def y_windows(t0, t1, guard=0.25):
    """P1-4(a)/(b): the span around every authored y pulse in which the
    aperture may not move and a TALL shape may not be drawn. The bounce is
    9.4 % of CH14's manual travel and the biggest Y move on this project;
    a simultaneous 158-byte CH8 ramp buries it, and the extent cap on a
    tall shape crushes CH8 as CH14 falls."""
    return [(a - guard, b + guard) for a, b, _u in BOUNCES
            if a - guard < t1 and b + guard > t0]


def dim_state(at, surf, level, label):
    return cue(at, label, surf, "dim", {"level": level})


def accent(at, label, moment, surfaces, dur_ms, white=True):
    return cue(at, label, "accent", "hit",
               {"moment": moment, "surfaces": surfaces, "white": white,
                "dur_ms": dur_ms})


def bars_str(*rows):
    for r in rows:
        assert len(r) == 16, (len(r), r)
    return list(rows)


def pattern(at, label, track, len_bars, repeat, lanes, grid=16, vary=None):
    p = {"len_bars": len_bars, "repeat": repeat, "grid": grid, "lanes": lanes}
    if vary:
        p["vary"] = vary
    return cue(at, label, track, "pattern", p)


def onset_lane(at, label, track, len_bars, lane_src, lanes):
    return pattern(at, label, track, len_bars, 1, lanes,
                   grid={"onsets": lane_src, "quantize": 32})


# ======================================================================
# THE TRANSCRIPTION + THE RIDE ENGINE
# ======================================================================
TL = json.load(open(os.path.join(ROOT, "docs", "shows",
                                 "excision_bunker_buster_timeline.json"),
                    encoding="utf-8"))
DET = TL["lanes"]["detail"]
GROWL = sorted(float(t) for t in TL["growl_supplement"]["onsets"])
TOL = BEAT / 8.0                  # L5's window: +-1/32 = 51.7 ms at 145 BPM



def calm_breath(bar, slot, sz, lane, name, frac=0.85, env=(6, 38, 12),
                nxt=None):
    """A CALM-half breath: the picture's size moves once, on the bar's own
    transcribed note when there is one within a 16th and on the grid slot
    when the lane is silent there (the calm half answers the SECTION, not
    the beat, so a grid landing is honest and is labelled as one)."""
    want = tb(bar, slot)
    best = min(DET[lane]["t"], key=lambda t: abs(t - want))
    hit = abs(best - want) <= 0.075
    t = round(float(best), 4) if hit else round(want, 4)
    dur = frac * BAR
    if nxt is not None:
        dur = min(dur, max(0.10, nxt - t - 0.030))
    fr = max(3, int(dur / FRAME))
    _env = list(env) if dur >= frac * BAR - 1e-9 else [
        min(env[0], fr - 2), max(1, fr // 3), max(1, fr - min(env[0], fr - 2)
                                                  - max(1, fr // 3))]
    size_stab(T(t), "%s bar %d: the picture BREATHES to %.2f %s"
              % (name, bar, sz,
                 "on the bar's own transcribed %s" % lane if hit
                 else "on the grid (the %s lane is silent in this bar)" % lane),
              sz, dur_ms=round(dur * 1000.0, 1), env=_env,
              onsets=lane if hit else None)


def onsets(lane, t0, t1):
    ts, lv = DET[lane]["t"], DET[lane]["lvl"]
    return [(float(t), float(l)) for t, l in zip(ts, lv)
            if t0 - 1e-6 <= t < t1 - 1e-6]


def on(lane, bar, slot, tol=0.075):
    """The transcribed onset of `lane` nearest grid slot (bar, slot) - the
    SOUND, not the grid (RL-BRIEF L11)."""
    want = tb(bar, slot)
    best = min(DET[lane]["t"], key=lambda t: abs(t - want))
    if abs(best - want) > tol:
        raise SystemExit("no %s onset near bar %d slot %.2f (%.3f); nearest "
                         "%.3f" % (lane, bar, slot, want, best))
    return round(float(best), 4)


def growl_at(t, win=0.045):
    """Is there a GROWL attack here? The annex's `growl_supplement` is a
    single-method measurement and carries no vote, so it never places an
    instant in this file - it only tells the ride WHICH voice a cluster is
    (bass -> the aperture; crack alone -> the gate or the punch)."""
    i = bisect.bisect_left(GROWL, t - win)
    return i < len(GROWL) and abs(GROWL[i] - t) <= win


def in_any(t, spans):
    return any(a - 1e-6 <= t < b + 1e-6 for a, b in spans)


def clusters(t0, t1, win=0.050, exclude=()):
    """Greedy clusters of every kick/snare/wub onset in [t0, t1): ONE
    laser event per cluster, on the cluster's LATEST member, with `win`
    chosen so every member stays inside L5's +-1/32 of it."""
    ons = []
    for lane in ("kick", "snare", "wub"):
        ons += [(t, lane, lv) for t, lv in onsets(lane, t0, t1)
                if not in_any(t, exclude)]
    ons.sort()
    out, i = [], 0
    while i < len(ons):
        a = ons[i][0]
        k = i
        while k + 1 < len(ons) and ons[k + 1][0] <= a + win:
            k += 1
        te = ons[k][0]
        j = k
        while j < len(ons) and ons[j][0] <= te + win:
            j += 1
        mem = ons[i:j]
        near = min(mem, key=lambda m: abs(m[0] - te))
        out.append({"t": round(te, 4), "lanes": {m[1] for m in mem},
                    "n": len(mem), "lane": near[1],
                    "members": [m[0] for m in mem],
                    "lvl": max(m[2] for m in mem),
                    "kick": max([m[2] for m in mem if m[1] == "kick"] or [0.0]),
                    "snare": max([m[2] for m in mem if m[1] == "snare"] or [0.0]),
                    "wub": max([m[2] for m in mem if m[1] == "wub"] or [0.0])})
        i = j
    return out


def laser_instants(t0, t1):
    """Every laser EXCURSION already authored in [t0, t1] - the notes the
    statement and gesture layers answer already."""
    out = []
    for c in CUES:
        if c["track"] != "lasers" or c["action"] in ("arm", "dim", "cue",
                                                     "pattern", "state"):
            continue
        if c["action"] == "gesture" and c["params"].get("kind") in ("canon",
                                                                    "freeze"):
            continue
        t = tcue(c)
        if t0 - 0.2 <= t <= t1 + 0.2:
            out.append(t)
    return sorted(out)


def size_instants(t0, t1):
    out = []
    for c in CUES:
        if c["track"] != "lasers":
            continue
        t = tcue(c)
        if not (t0 - 0.3 <= t <= t1 + 0.3):
            continue
        if c["action"] == "step" and c["params"].get("dim") == "size":
            out.append(t)
        elif c["action"] == "gesture" and c["params"].get("kind") in (
                "white_hit", "rehit"):
            out.append(t)
    return sorted(out)


def pat_instants(t0, t1):
    """Every authored CH4/CH5 instant as (start, end, is_chop): a chop's
    start and its return (is_chop True - the canon delays these on R), and
    every statement whose pattern differs from the one in force (is_chop
    False - a canon does NOT delay a statement)."""
    out = []
    for c in CUES:
        if c["track"] != "lasers" or c["action"] != "step"                 or c["params"].get("dim") != "pattern":
            continue
        t = tcue(c)
        if t0 - 0.5 <= t <= t1 + 0.5:
            out.append((t, t + float(c["params"].get("dur_ms", 100)) / 1000.0,
                        True))
    prev = None
    for t, pat in PBASE:
        if prev is not None and pat != prev and t0 - 0.5 <= t <= t1 + 0.5:
            out.append((t, t, False))
        prev = pat
    return sorted(out)


def _pat_room(t, dur, rows):
    for a, b in rows:
        if abs(a - (t + dur)) <= 0.0015 or abs(b - t) <= 0.0015:
            continue
        if a < t + dur + CHOP_MIN_S - 1e-6 and t - CHOP_MIN_S + 1e-6 < b:
            return False
    return True


def r_time(t, is_chop):
    """When unit R actually DRAWS an instant authored at `t`. A canon
    delays R's EXCURSIONS by canon_offset and leaves its STATEMENT alone,
    so a chop authored just inside a window is replayed just past its end,
    on top of whatever was authored there."""
    cs = canon_at(t)
    return t + cs if (is_chop and cs > 0.0) else t


def canon_straddle(t, dur):
    """True if [t, t+dur] crosses a canon's entry or exit. At the entry R
    rewinds canon_offset and drops the chop it was drawing; at the exit it
    snaps forward and PICKS UP a chop it never started. Either way R draws a
    fragment nobody authored, and the fragment is shorter than the bench's
    150 ms hold."""
    for t0, t1, _cs in CANONS:
        for edge in (t0, t1):
            if t + 1e-3 < edge < t + dur - 1e-3:
                return True
    return False


def pat_clear(t, dur, pats, is_chop=True):
    """Every CH4/CH5 instant on a unit sits >= CHOP_MIN_S from the next, or
    is coincident with it (one switch, not two) - checked on BOTH timelines
    the room can be drawing: unit L (everything at its authored instant)
    and unit R (the canon-delayed one). P1-1: three holds of a single DMX
    frame on R, all inside an authored canon, were invisible to every
    L-side audit and to L11's canon row."""
    if is_chop and canon_straddle(t, dur):
        return False
    if not _pat_room(t, dur, [(a, b) for a, b, _k in pats]):
        return False
    rows = [(r_time(a, k), r_time(a, k) + (b - a)) for a, b, k in pats]
    return _pat_room(r_time(t, is_chop), dur, rows)


def pchop(at, label, shape, dur_ms=CHOP_MS, unit="both", lane=None,
          required=True):
    """T7 PATTERN CHOP - the shape switches ON the note and returns to the
    statement. Inside ONE extent class only, never the statement's own
    shape, and never shorter than the bench's ABSOLUTE 150 ms hold (so at
    145 BPM every chop is an eighth, not a sixteenth)."""
    t = tcue({"at": at})
    cur = base_pattern(t)
    if pclass(shape) != pclass(cur):
        raise SystemExit("chop %s -> %s at %.3f crosses extent classes"
                         % (cur, shape, t))
    if shape == cur:
        raise SystemExit("chop to %s at %.3f is the statement's own shape"
                         % (shape, t))
    dur_ms = float(dur_ms)
    if dur_ms < CHOP_MIN_MS - 1.0:
        if required:
            raise SystemExit("chop to %s at %.3f holds %.0f ms (floor %.0f)"
                             % (shape, t, dur_ms, CHOP_MIN_MS))
        return None
    if not pat_clear(t, dur_ms / 1000.0, pat_instants(t - 2.0, t + 2.0)):
        if required:
            raise SystemExit("chop to %s at %.3f sits inside %.0f ms of "
                             "another pattern instant"
                             % (shape, t, CHOP_MIN_MS))
        return None
    if tall(shape) and base_size(t) > flat_cap(base_y(t)) + 0.005:
        raise SystemExit("chop to TALL %s at %.3f from a carrier at size "
                         "%.2f / y %.2f (cap %.2f) - the carrier must sit at "
                         "cap_size(y) so every chop inherits a safe size"
                         % (shape, t, base_size(t), base_y(t),
                            flat_cap(base_y(t))))
    c = cue(at, label, "lasers", "step",
            {"dim": "pattern", "value": shape, "dur_ms": dur_ms, "unit": unit})
    if lane:
        c["params"]["onsets"] = lane
    return c


# The fixture's gate_pulse() refuses a second CH1 pulse on a unit inside
# 1/LASER_EDGE_MAX_HZ = 100 ms of WALL clock; one DMX frame of margin.
GATE_GAP = 0.100 + 0.025


def gate_instants(t0, t1):
    out = []
    for c in CUES:
        if c["track"] != "lasers":
            continue
        p = c["params"]
        if c["action"] == "gesture" and p.get("kind") in ("black_stab",
                                                          "strobe_burst"):
            u = "both"
        elif c["action"] == "step" and p.get("dim") in ("gate", "lit"):
            u = str(p.get("unit", "both"))
        else:
            continue
        t = tcue(c)
        if t0 - 0.5 <= t <= t1 + 0.5:
            out.append((t, u))
    return out


def gate_crowded(t, unit, gates):
    for g, gu in gates:
        if abs(g - t) < GATE_GAP and (gu == "both" or unit == "both"
                                      or gu == unit):
            return True
    return False


def emit_ride(name, t0, t1, sizes, shapes=None, snare_cycle="cxpc",
              bass_cycle="ssp", x_busy=(), gate_busy=(), pat_busy=(),
              ap_busy=(), dark_spans=(), gate_start=0, chop_ms=CHOP_MS,
              punch=(0.18, -0.18, 0.22, -0.15), size_override=(), budget=None):
    """The TICK layer of one ride, derived from the transcription.

    Every kick/snare/wub cluster the STATEMENT and GESTURE layers have not
    already answered gets exactly ONE laser event, placed ON the sound:

      * a cluster the growl is playing under (annex `growl_supplement`,
        +-45 ms) is the BASS voice: an APERTURE STAB whose level is the
        note's own measured loudness, or - on the notes `bass_cycle`
        spells 'p' - a SHAPE CHOP to one of the drop's bass shapes;
      * a crack with no growl under it is the SNARE voice: `snare_cycle`
        spells gate chop ('c', alternating heads), x punch ('x') or a
        vertex SNAP to the drop's snare shape ('p');
      * a kick alone punches the pair >= 0.15 off the statement in force.

    The cycles are uneven strings so no lane is a clock, and every tick
    DECLARES the transcribed lane it answers so L7b prices it against the
    music's own gap histogram instead of the bar grid.
    """
    answered = laser_instants(t0, t1)
    cl = [c for c in clusters(t0, t1, exclude=dark_spans)]
    cl = [c for c in cl
          if not all(any(abs(m - a) <= TOL for a in answered)
                     for m in c["members"])]
    if budget is not None and len(cl) > budget:
        # the deletion rule: quiet single notes go first, never two
        # neighbours, never a hole longer than a beat, never a loud note
        gone = set()
        cand = sorted([k for k, c in enumerate(cl)
                       if c["n"] == 1 and c["lvl"] < 0.75],
                      key=lambda k: (cl[k]["lvl"], cl[k]["t"]))
        for k in cand:
            if len(cl) - len(gone) <= budget:
                break
            if k in gone or (k - 1) in gone or (k + 1) in gone:
                continue
            keep = sorted([c["t"] for q, c in enumerate(cl)
                           if q not in gone and q != k] + answered)
            t = cl[k]["t"]
            prev = max([x for x in keep if x < t] or [t0 - 10.0])
            nxt = min([x for x in keep if x > t] or [t1 + 10.0])
            if nxt - prev > BEAT * 1.05:
                continue
            gone.add(k)
        cl = [c for k, c in enumerate(cl) if k not in gone]

    def shapes_at(t):
        if shapes is None:
            return None
        if isinstance(shapes, dict):
            return shapes
        for a, b, sh in shapes:
            if a - 1e-6 <= t < b + 1e-6:
                return sh
        return None

    def sizes_at(t):
        for a, b, sz in size_override:
            if a - 1e-6 <= t < b + 1e-6:
                return sz
        return sizes

    def chop_target(t, sh, role):
        cur = base_pattern(t)
        cands = sh.get(role) if sh else None
        if cands is None:
            return None
        if isinstance(cands, str):
            cands = [cands]
        cands = [c for c in cands if c != cur and pclass(c) == pclass(cur)]
        return cands or None

    pats = pat_instants(t0, t1)
    # P1-4 + P2-1: the spans in which the tick layer may not move CH8 - the
    # guard around every y pulse, plus any bar whose aperture a hand-
    # authored contraction owns (the four-stab exit).
    ywin = y_windows(t0, t1) + [tuple(w) for w in ap_busy]
    pat_ts = []
    size_ts = sorted(size_instants(t0, t1))
    gates = gate_instants(t0, t1)
    written = []
    gi, xi, si, wi, pi, qi = gate_start, 0, 0, 0, 0, 0

    def pat_free(t, dur):
        return pat_clear(t, dur, pats + pat_ts)

    def pat_dur(t, cap):
        """The hold a chop at t can have: <= cap, and either coincident
        with the next pattern instant or CHOP_MIN_S clear of it - on the L
        timeline AND on the canon-delayed R one."""
        rt = r_time(t, True)
        rows = [a for a, _b, _k in pats + pat_ts]
        rows += [r_time(a, k) - (rt - t) for a, _b, k in pats + pat_ts]
        rows += [e for t0, t1, _cs in CANONS for e in (t0, t1)
                 if t + 1e-3 < e]
        nxt = min([a for a in rows if a > t + 1e-6] or [t + 99.0])
        gap = nxt - t
        if gap >= cap / 1000.0 + CHOP_MIN_S:
            return cap
        if gap >= CHOP_MIN_S - 1e-6:
            return round(gap * 1000.0, 1)
        return 0.0

    for c in cl:
        t = c["t"]
        b = int((t - DB0) / BAR)
        slot = int(round((t - DB0 - b * BAR) / B16))
        who = "+".join(sorted(c["lanes"]))
        sh = shapes_at(t)
        lane = c["lane"]
        # P1-4: a y pulse owns this instant - and a stab that STARTS
        # before the guard but decays into it is exactly what the critic
        # measured, so the left edge is widened by the longest stab.
        ybusy = in_any(t, ywin) or in_any(t + 0.22, ywin)
        bass = growl_at(t) or "wub" in c["lanes"]
        if bass and not ybusy:
            want_chop = bass_cycle[wi % len(bass_cycle)] == "p"
            wi += 1
            tg = chop_target(t, sh, "bass") if want_chop else None
            if ybusy and tg:
                tg = [q for q in tg if not tall(q)] or None
            if tg and not in_any(t, pat_busy):
                dur = pat_dur(t, chop_ms)
                if dur >= CHOP_MIN_MS - 1.0 and pat_free(t, dur / 1000.0):
                    shape = tg[pi % len(tg)]
                    pi += 1
                    cc = pchop(T(t), "tick %s bar %d slot %d: %s -> SHAPE "
                                     "CHOP %s -> %s for %.0f ms (the growl)"
                               % (name, b, slot, who, base_pattern(t), shape,
                                  dur), shape, dur, lane=lane, required=False)
                    if cc is not None:
                        pat_ts.append((t, t + dur / 1000.0, True))
                        written.append([t, "pattern", "both", cc])
                        continue
            nxt = min([s for s in size_ts if s > t + 1e-6] or [t + 0.220])
            dur = min(0.200, nxt - t - 0.006)
            if dur >= 0.050:
                frames = max(2, int(dur / FRAME))
                env = [0, 1, frames - 1] if frames < 8 else [0, 2, 6]
                szs = sizes_at(t)
                lvl = max(c["kick"], c["wub"], c["snare"])
                val = szs[min(len(szs) - 1, int(lvl * len(szs)))]
                size_stab(T(t), "tick %s bar %d slot %d: %s -> APERTURE STAB "
                                "%.2f (growl, note lvl %.2f)"
                          % (name, b, slot, who, val, lvl), val,
                          dur_ms=round(dur * 1000.0, 1), env=env, onsets=lane)
                size_ts = sorted(size_ts + [t])
                written.append([t, "size", "both", None])
                continue
        unit = "L" if gi % 2 == 0 else "R"
        if "snare" in c["lanes"]:
            mode = snare_cycle[si % len(snare_cycle)]
            si += 1
        else:
            mode = "x"
        if mode == "p" and not in_any(t, pat_busy):
            tg = chop_target(t, sh, "snare")
            if ybusy and tg:
                tg = [q for q in tg if not tall(q)] or None
            dur = pat_dur(t, chop_ms) if tg else 0.0
            if tg and dur >= CHOP_MIN_MS - 1.0 and pat_free(t, dur / 1000.0):
                shape = tg[qi % len(tg)]
                qi += 1
                cc = pchop(T(t), "tick %s bar %d slot %d: %s -> VERTEX SNAP "
                                 "%s -> %s for %.0f ms (the crack)"
                           % (name, b, slot, who, base_pattern(t), shape, dur),
                           shape, dur, lane=lane, required=False)
                if cc is not None:
                    pat_ts.append((t, t + dur / 1000.0, True))
                    written.append([t, "pattern", "both", cc])
                    continue
            mode = "c"
        if mode == "c" and not in_any(t, gate_busy) \
                and not gate_crowded(t, unit, gates):
            gi += 1
            cc = chop(T(t), "tick %s bar %d slot %d: %s -> GATE CHOP %s "
                            "(3 frames)" % (name, b, slot, who, unit),
                      unit=unit, onsets=lane)
            gates = gates + [(t, unit)]
            written.append([t, "gate", unit, cc])
            continue
        x0, sym = base_x(t)
        d = punch[xi % len(punch)]
        if sym == "unison":
            val = 0.5 + d
        else:
            val = x0 + d
            if val < 0.05 or val > 0.47:
                val = x0 - d
            val = min(0.47, max(0.05, val))
        xi += 1
        lstep(T(t), "tick %s bar %d slot %d: %s -> X PUNCH %.2f -> %.2f "
                    "(%.0f bytes)" % (name, b, slot, who, x0, val,
                                      abs(val - x0) * 127),
              "x", round(val, 3), 80, onsets=lane)
        written.append([t, "x", "both", None])
    return written


def emit_rests(name, t0, t1, every_bars=2.0, dur_ms=240, avoid=()):
    avoid = list(avoid) + y_windows(t0, t1, guard=0.05)
    """One LASER REST per 2 bars, placed in the MUSIC's OWN GAP - both
    heads out for >= 1/8 (206.9 ms at 145 BPM) where the rhythm already
    leaves room. L8 counts one of these per 2 bars in every drop."""
    ons = sorted({t for lane in ("kick", "snare", "wub")
                  for t, _ in onsets(lane, t0 - 0.5, t1 + 0.5)})
    fixed = laser_instants(t0, t1)
    s, n = t0, 0
    while s + every_bars * BAR <= t1 + 1e-3:
        e = s + every_bars * BAR
        best = None
        for i in range(len(ons) - 1):
            a, b = ons[i], ons[i + 1]
            if a < s or a >= e - 0.30 or in_any(a + 0.05, avoid):
                continue
            if best is None or (b - a) > best[0]:
                best = (b - a, a, b)
        if best is not None and best[0] >= 0.245:
            at = best[1] + 0.030
            d = min(dur_ms / 1000.0, best[0] - 0.035)
            clear = not any(at - 0.012 <= f <= at + d + 0.012 for f in fixed) \
                and not any(at - 0.012 <= g <= at + d + 0.012
                            for g, _u in gate_instants(at - 0.8, at + d + 0.8))
            if d >= BEAT / 2.0 and clear:
                bar = int((at - DB0) / BAR)
                rest(T(at), "REST %s bar %d: both heads out %.0f ms in the "
                            "music's own gap (%.2f s of silence there)"
                     % (name, bar, d * 1000.0, best[0]), round(d * 1000.0, 1))
                n += 1
        s = e
    return n


# ======================================================================
# THE BED - a rhythm echo under the beams, never geometry (L2 / L12)
# ======================================================================
# Every hit or dip is written as the PAIR "x_" (the excursion and its
# forced return to `base`): a bed `dim` step is a LEVEL that HOLDS until
# the next one, so a chase without a return parks the surface.
MOVER_DIP = bars_str("..x_............", "..........x_....")
MOVER_DIP_B = bars_str("......x_........", "..x_............")
CEIL_PULSE = bars_str("x-------_.......", "....x---_.......")
TRI_BEAT = bars_str("x_..............", "8_..............")
# inside a drop the movers are OFF or a silhouette, so the bed's rhythm
# echo is carried by the ceiling (beats 1 and 3) and the triangle (2 and
# 4): between them every beat of every drop bar is touched.
CEIL_DROP = bars_str("x---_...........", "........x---_...")
TRI_DROP = bars_str("........x---_...", "....x---_.......")


def calm_bed(b0, nbars, pose, prog, led, mover=(0.04, 0.10),
             ceil=(0.05, 0.16), tri=(0.04, 0.14), pal=None):
    """The CALM half's bed: slow breathing over BARS, not beats. The
    lasers are a single sustained statement here, so the bed is the only
    thing that moves - and it moves at the speed of the section."""
    cue(B(b0), "bed: movers pose %s" % pose, "movers", "pose", {"name": pose})
    cue(B(b0), "bed: movers %s" % prog, "movers", "program", {"name": prog})
    cue(B(b0), "bed: ceiling %s" % led, "ceiling", "program", {"name": led})
    if pal:
        cue(B(b0), "bed hue %s (analogous to the laser colour, darker)" % pal,
            "look", "palette", {"name": pal})
    reps = max(1, int(nbars // 2))
    pattern(B(b0), "bed: movers breathe %.2f-%.2f over 2 bars (the calm half "
                   "moves at the speed of the section)" % mover,
            "movers", 2, reps,
            {"dim": {"base": mover[0], "hit": mover[1],
                     "steps": bars_str("x-------6-------", "8-------4-------")}},
            vary={"cycle": ["A", "B"],
                  "B": {"lanes": {"dim": {"steps": bars_str(
                      "6-------9-------", "4-------7-------")}}}})
    pattern(B(b0), "bed: the ceiling breathes %.2f-%.2f per 2 bars" % ceil,
            "ceiling", 2, reps,
            {"dim": {"base": ceil[0], "hit": ceil[1],
                     "steps": bars_str("x-------_.......", "6-------_.......")}})
    pattern(B(b0), "bed: the triangle marks the 2-bar cycle the groove "
                   "breathes on (the analyst's bar on / bar off sub)",
            "triangle", 2, reps,
            {"dim": {"base": tri[0], "hit": tri[1],
                     "steps": bars_str("x_..............", "................")}})


def groove_bed(b0, nbars, prog="ping_pong", led="row_tide", pal=None):
    """The groove's rhythm echo: movers DIP for a 16th on an off-beat 8th
    (re-phased every 3 beats - the odd cycle against the bar), the ceiling
    pulses on 1 and the and-of-2, the triangle is the half-time
    heartbeat. All three stay under the bed."""
    cue(B(b0), "bed: movers %s" % prog, "movers", "program", {"name": prog})
    cue(B(b0), "bed: movers pose auto - the heads MOVE", "movers", "pose",
        {"name": "auto"})
    cue(B(b0), "bed: ceiling %s" % led, "ceiling", "program", {"name": led})
    reps = max(1, int(nbars // 2))
    vary = {"cycle": ["A", "B", "A"],
            "B": {"lanes": {"dim": {"steps": bars_str(*MOVER_DIP_B)}}}}
    if reps > 1:
        vary["cycle_beats"] = 3
    pattern(B(b0), "bed: movers DIP %.2f -> %.2f for a 16th on an off-beat "
                   "8th, re-phased every 3 beats" % (MOVER_BED, 0.025),
            "movers", 2, reps,
            {"dim": {"base": MOVER_BED, "hit": 0.025,
                     "steps": bars_str(*MOVER_DIP)}}, vary=vary)
    pattern(B(b0), "bed: the ceiling PULSES 0.10 -> 0.25 for a beat on 1 / "
                   "the and-of-2 (the rhythm echo the lasers do not play)",
            "ceiling", 2, reps,
            {"dim": {"base": 0.10, "hit": CEIL_BED,
                     "steps": bars_str(*CEIL_PULSE)}})
    pattern(B(b0), "bed: triangle heartbeat - a 16th on 1, the 72.5 BPM "
                   "half-time skeleton the track is felt in",
            "triangle", 2, reps,
            {"dim": {"base": 0.06, "hit": TRI_BED,
                     "steps": bars_str(*TRI_BEAT)}})


def drop_bed(b0, nbars, led, movers, prog=None, pal=None, leds=()):
    """The bed inside a drop. `movers` is the user's per-drop choice:
    'off' (dim 0.0) or 'sil' (0.04 with a gobo / prism program). The
    ceiling answers beats 1 and 3, the triangle beats 2 and 4, so every
    beat of every drop bar is touched with the movers gone."""
    cue(B(b0), "bed: ceiling %s" % led, "ceiling", "program", {"name": led})
    for k, nm in enumerate(leds):
        cue(B(b0 + 3 * (k + 1)), "bed: ceiling %s (the LED program rotates "
                                 "every 3 bars inside a drop - a program held "
                                 "for a whole drop is one of the things the "
                                 "diagnosis measured)" % nm,
            "ceiling", "program", {"name": nm})
    if movers == "off":
        cue(B(b0), "bed: the movers keep MOVING at dim 0 (%s, pose auto) - "
                   "they are dark, not parked, so the pair is already in "
                   "place when the drop hands them back" % (prog or "drop_ride"),
            "movers", "program", {"name": prog or "drop_ride"})
        cue(B(b0), "bed: movers pose auto (dark)", "movers", "pose",
            {"name": "auto"})
    if pal:
        cue(B(b0), "bed hue %s" % pal, "look", "palette", {"name": pal})
    reps = max(1, int(nbars // 2))
    pattern(B(b0), "bed: the ceiling answers beat 1 of one bar and beat 3 "
                   "of the next, RE-PHASED EVERY 3 BEATS (L7d's odd cycle "
                   "against the 4-beat bar, so the composite repeats every "
                   "12 beats and not every bar)",
            "ceiling", 2, reps,
            {"dim": {"base": 0.10, "hit": CEIL_BED,
                     "steps": bars_str(*CEIL_DROP)}},
            vary={"cycle": ["A", "B"], "cycle_beats": 3,
                  "B": {"lanes": {"dim": {"steps": bars_str(
                      "....x---_.......", "............x-_.")}}}})
    pattern(B(b0), "bed: the triangle answers beat 3 of one bar and beat 2 "
                   "of the next - one hit a bar, because the lasers own this "
                   "room and the bed may not out-count them (L2)",
            "triangle", 2, reps,
            {"dim": {"base": 0.06, "hit": TRI_BED,
                     "steps": bars_str(*TRI_DROP)}})
    if movers == "sil":
        pattern(B(b0), "bed: the mover SILHOUETTE breathes 0.04 -> 0.01 "
                       "under %s - a moving shadow, not a wash" % prog,
                "movers", 2, reps,
                {"dim": {"base": MOVER_SIL, "hit": 0.01,
                         "steps": bars_str("....x-----------",
                                           "........_.......")}})


def void_bed(t_void, t_slam, name):
    """The VOID is everything: all three wash surfaces dark as STATE (not
    a hold that releases a frame early), and the room blackout ends >= 110
    ms BEFORE the slam so the white hit is four LIT frames."""
    dim_state(T(t_void), "movers", 0.0, "VOID %s: movers dark (state)" % name)
    dim_state(T(t_void), "ceiling", 0.0, "VOID %s: ceiling dark (state)" % name)
    dim_state(T(t_void), "triangle", 0.0, "VOID %s: triangle dark (state)" % name)
    hold = t_slam - 0.110 - (t_void + 0.02)
    if hold > 0.1:
        cue(T(t_void + 0.02), "VOID %s: room blackout, released 110 ms BEFORE "
                              "the slam so the white hit is 4 LIT frames" % name,
            "room", "hold", {"carrier": "blackout"}, dur=round(hold, 3))


def slam_bed(t, name, led, movers, prog=None, pose=None, pal=None,
             pop_ms=350):
    """Bar 1 of a drop on the bed: the step out of the void IS the bed's
    hit; the ceiling white pop is the one strobe-class exemption; the
    movers go where the user's per-drop choice says."""
    accent(T(t), "bed %s: ceiling WHITE POP on the impact (strobe-class "
                 "exemption, %d ms)" % (name, pop_ms), "white_pop",
           ["ceiling"], pop_ms)
    cue(T(t), "bed %s: ceiling %s" % (name, led), "ceiling", "program",
        {"name": led})
    dim_state(T(t), "ceiling", CEIL_BED,
              "bed %s: ceiling 0 -> 0.25 (state) on the slam" % name)
    dim_state(T(t), "triangle", TRI_BED,
              "bed %s: triangle 0 -> 0.25 (state) on the slam" % name)
    if movers == "off":
        cue(T(t), "bed %s: movers pose auto - the heads keep MOVING behind a "
                  "dimmer of zero" % name, "movers", "pose", {"name": "auto"})
        dim_state(T(t), "movers", 0.0,
                  "MOVERS OFF for %s (the user's direction: 'for drops or "
                  "laser dominated scenes the movers need to be less "
                  "distracting or even off fully') - the lasers carry this "
                  "drop alone" % name)
    else:
        cue(T(t), "bed %s: movers %s - the GOBO/PRISM pass (mid heads clamp "
                  "gobo <= 127 and invert the prism band in the fixture, so "
                  "a program cannot command a banned band)" % (name, prog),
            "movers", "program", {"name": prog})
        cue(T(t), "bed %s: movers pose %s" % (name, pose or "auto"),
            "movers", "pose", {"name": pose or "auto"})
        dim_state(T(t), "movers", MOVER_SIL,
                  "MOVERS at the 0.04 SILHOUETTE for %s (the user's mix: "
                  "'a mix of fully off and ~4 %% silhouette maybe with "
                  "gobos/prisms')" % name)
    if pal:
        cue(T(t), "bed hue %s under the new laser colour" % pal, "look",
            "palette", {"name": pal})
    dim_state(T(t + 0.350), "ceiling", 0.10,
              "bed %s: the ceiling RESTS at 0.10 for the ride so its rhythm "
              "echo (hits to 0.25) is visible" % name)


# ======================================================================
# HEADER
# ======================================================================
HEADER = {
    "_README": [
        "Excision, Subtronics - Bunker Buster VIP: a from-scratch,",
        "note-resolution, laser-forward timecode show authored under the",
        "user's DYNAMIC RANGE direction (2026-08-22). authority: exclusive -",
        "from LOCKED_HARD to the end nothing the show did not write may",
        "change the room. Lasers pinned at 100 % (arm on + dim 1.0, never",
        "lower; every darkness is a gate event or lit:false). Ceiling and",
        "triangle rest at 0.25 HARD (bed regime A) with only the",
        "strobe-class white_pop exempt; the movers rest at 0.10 OUTSIDE the",
        "drops and are OFF or a 0.04 silhouette INSIDE them.",
        "",
        "THE CONTRAST LAW. The drops keep everything - the template, the",
        "chops, the scanning, 6-12 laser events per bar. Everything else is",
        "CALM: one sustained statement, slow parameter movement (angle",
        "sweeps at the slow end of the measured smooth band, size breathing",
        "over bars), gradients (seg16 / seg32 with a forward flow), planes",
        "and tunnels (two_lines, line pairs, concentric shapes), long holds",
        "- and REAL DARKNESS. The lasers are off for the first 8 bars, for",
        "both kill bars, for both void bars, for four bars of the",
        "breakdown, and the show ends dark.",
        "",
        "THE MUSIC (analyst's annex, five independent methods): 145.000 BPM",
        "constant, 4/4, downbeat0 0.0000, 291.310375 s = EXACTLY 176 bars.",
        "Bars 85-168 are a RE-RENDER of bars 1-84 (mel corr 0.87-0.98 at an",
        "exactly-84-bar lag). The music plays itself twice; the show does",
        "not - every mirrored section gets a different statement, family,",
        "palette and gesture vocabulary. There are NO RISERS: every drop is",
        "approached by SUBTRACTION, so every build here DESCENDS. The",
        "pre-slam void is a LOW-END void, not a blackout, so the starve bar",
        "keeps a thin white line chopping and only the last 1.5 beats are",
        "black. The in-drop sub gate closes on BEAT 4 OF THE BAR BEFORE, so",
        "every drop is built on the music's own 4-bar gate cycle. The sub",
        "lags the transient by +25.6 ms, so every hit is authored to the",
        "kick lane, never to the sub.",
        "",
        "THE WUB LANE IS EMPTY IN ALL FOUR DROPS - a demucs separation",
        "failure the analyst documented and did not work around. The drop",
        "tick layer therefore answers the KICK and the SNARE, the two lanes",
        "that are voted there, and the annex's single-method growl",
        "supplement is used only to CHARACTERISE a cluster (growl under it",
        "-> the aperture; crack alone -> the gate or the punch). No instant",
        "in this file comes from an unvoted measurement.",
        "",
        "Shape families, one per drop, pairwise disjoint and disjoint from",
        "the three shipped shows: DROP 1 THE SHOCKWAVE RINGS (dashed_circle",
        "/ coarse_dashed_circle on the growl, dashed_semicircle on the",
        "crack); DROP 1B THE SHRAPNEL (hourglass / diamond; thin_plus);",
        "DROP 2 THE VERTEX FIELD (pentagon_vertices / hexagon_vertices /",
        "octagon_vertices; square_vertices); DROP 2B THE BUNKER FRAME",
        "(picture_frame / line_of_squares / four_squares; wide_rectangle).",
        "The family CARRIES at least two bars of its drop and the fan is",
        "the accent it chops back to. Chops never cross an extent class and",
        "every chop is an EIGHTH (206.9 ms) because the bench's chop floor",
        "is an absolute 150 ms and a 16th at 145 BPM is 103.4 ms.",
        "",
        "Colour: COOL outside (blue / cyan planes and gradients), HOT",
        "inside - DROP 1 red/pink, DROP 1B green/cyan, DROP 2 yellow/red,",
        "DROP 2B pink/yellow. Two hues per instant, white only as the",
        "4-frame impact accent.",
        "",
        "Movers per drop (the user's mix, recorded in the cue sheet): DROP",
        "1 OFF, DROP 1B silhouette 0.04 + prism_rake (PRISM on the booth",
        "heads at byte 166 and the mids at 216, both legal, neither in a",
        "banned band), DROP 2 OFF, DROP 2B silhouette 0.04 + gobo_scatter",
        "(the GOBO RING walked open/dots/lines/break/star inside a dark",
        "frame, bytes 0-80 on the booth heads and 0-96 on the mids, under",
        "MidMovingHead's GOBO_MAX 127 clamp). Consecutive drops differ by",
        "BOTH the device and the treatment, and both silhouette passes",
        "MOVE: pose `auto`, never a pinned _BUSK_POSES entry - a head at",
        "4 % that has not moved in 24 s is a dim wash, not a silhouette.",
        "",
        "Y PLACEMENT. Flat statements sit at y 0.55-0.70. The band-top flat",
        "FAN at y 1.000 is the HERO/IMPACT posture and is named as a hero",
        "here on purpose: it is the white hit's own carrier and the gated-",
        "bar posture, where the extent cap is largest and the fan has no",
        "vertical extent of its own to cap. Every TALL shape is at y 1.000",
        "for the same reason (a tall shape lowered SHRINKS).",
        "",
        "Anchors: the analyst's 19 room-scored rungs verbatim. BOTH DROP",
        "SLAMS FAIL THE ROOM and are NOT anchors - the starve bars 1.66 s",
        "earlier stand in for them. Arms at 1.388 s, 25 bars before the",
        "first low-end event of the track.",
        "",
        "Bar-by-bar cue sheet with a WHY column:",
        "docs/shows/excision_bunker_buster_show.md. Built by a",
        "deterministic script; the JSON is the authority.",
    ],
    "song": "Excision, Subtronics - Bunker Buster VIP",
    "source_file": "music/Excision, Subtronics - Bunker Buster VIP.wav",
    "duration_s": DUR,
    "notes": ("v1.0 (2026-08-22, author_bunker): from-scratch note-resolution "
              "laser show under the user's DYNAMIC RANGE direction. Four "
              "ranked drops (61.2414 / 100.9781 / 200.2758 / 240.0008), each "
              "with the full template, its own shape family, its own palette "
              "and its own mover choice (OFF / silhouette+prism / OFF / "
              "silhouette+gobo). Everything outside the drops is one "
              "sustained statement, slow movement, gradients and planes, "
              "with whole bars of real darkness. authority exclusive, bed "
              "regime A, lasers pinned 1.0, movers 0.10 outside the drops."),
    "profile": "dubstep_bass",
    "authority": "exclusive",
    "bed": {"regime": "A", "level": 0.25},
    "strobe_budget_s": 22.0,
    "laser_palettes": {
        "frost":     {"c1": "blue",   "c2": "cyan",   "bed_hue_deg": 200},
        "steel":     {"c1": "cyan",   "c2": "blue",   "bed_hue_deg": 225},
        "bloodmoon": {"c1": "red",    "c2": "pink",   "bed_hue_deg": 20},
        "venom":     {"c1": "green",  "c2": "cyan",   "bed_hue_deg": 160},
        "inferno":   {"c1": "yellow", "c2": "red",    "bed_hue_deg": 40},
        "candy":     {"c1": "pink",   "c2": "yellow", "bed_hue_deg": 330},
    },
    "lanes_file": "excision_bunker_buster_timeline.json",
    "_lane_map": ["section -> {transcribed lane: the laser dimension it OWNS}.",
                  "The wub lane is EMPTY in all four drops (a demucs failure the",
                  "analyst documented), so the drop bodies are answered by the",
                  "kick and the snare; the rides, where the wub lane does",
                  "publish, give the aperture back to the bass."],
    "lane_map": {
        "intro": {"lead": "size"},
        "groove": {"kick": "size"},
        "groove_b": {"kick": "size", "snare": "x"},
        "build": {"snare": "gate", "kick": "size"},
        "drop1": {"kick": "size", "snare": "gate"},
        "drop1_ride": {"wub": "size", "snare": "gate", "kick": "x"},
        "drop1b": {"kick": "size", "snare": "gate"},
        "melodic": {"wub": "size"},
        "melodic_lead": {"lead": "size"},
        "groove2": {"kick": "size"},
        "groove2_b": {"kick": "size", "snare": "x"},
        "build2": {"snare": "gate", "kick": "size"},
        "drop2": {"kick": "size", "snare": "gate"},
        "drop2_ride": {"wub": "size", "snare": "gate", "kick": "x"},
        "drop2b": {"kick": "size", "snare": "gate"},
    },
    "grid": {
        "_": ("Verbatim from the annex bpm block. 145.000 BPM constant, "
              "proven five ways (envelope comb razor peak at 145.000; madmom "
              "DBN 97.2 % of 677 beats within 50 ms and 97.1 % of its "
              "downbeats on OUR bar lines; a 16-impact structural regression "
              "with 12 inside +-1 ms; DROP 1 -> DROP 2 = 139.0344 s against "
              "84 bars = 139.034483 s, 0.1 ms of slip over 336 beats; and "
              "the file being an integer 176 bars)."),
        "bpm": BPM, "downbeat0_s": DB0, "beats_per_bar": 4, "constant": True,
    },
}

# -- the hard lock: the analyst's 19 room-scored rungs, VERBATIM --------
# The headline negative result of the analysis: BOTH DROP SLAMS FAIL THE
# ROOM (61.2414 scores 0.792-0.822 against a 0.810 confirm bar; 200.2758
# scores 0.769-0.790 against 0.828) because the drop body repeats every
# bar - the +-3.5 s rival scan always finds a near-twin - and the anchor's
# own window straddles a low-end void a microphone chain fills with its
# own noise. The Overthinker rule "the biggest step is the best anchor"
# does NOT generalise. The starve bars 1.66 s earlier replace them at
# +0.339 / +0.147 worst margin on four independent room realisations.
_LAD = [f for f in TL["fingerprint_landmarks"] if f.get("role") == "ladder"]
HEADER["hard_lock"] = {
    "_": ["The annex's fingerprint_landmarks (role: ladder), verbatim - 19",
          "anchors, every one confirming on FOUR independent room",
          "realisations (gate8 chain, five RBJ biquads + pink noise at",
          "22-25 dB SNR). Arms at 0.8276 + SIG_POST_S 0.5 + tol 0.060 =",
          "1.388 s, i.e. 25 bars before the first low-end event of the",
          "track. No anchor desert longer than 26.5 s (one 16-bar phrase).",
          "REJECTED and NOT authored: 61.2414 and 200.2758 (both drop",
          "slams - they fail the room on 3 of 4 / 4 of 4 realisations) and",
          "199.4483 (inside the void: an anchor on near-silence is",
          "unusable through a microphone).",
          "confirm_n 1: rungs 1-3 all sit inside the first 3.4 s and all",
          "three clear their bars on every realisation, so a confirm_n of",
          "2 would cost 2.48 s of arm time and reach no cue."],
    "confirm_n": 1, "tol_ms": 60,
    "anchors": [{"t": round(float(f["t"]), 4),
                 "feature_note": str(f["note"]).split(". ")[0]
                 + " (rival %.3f, confirm bar %.3f, worst room margin %+.3f)"
                 % (float(f["rival"]), float(f["confirm_bar"]),
                    float(f["room_min_margin"]))}
                for f in _LAD],
}

# -- section instants --------------------------------------------------
T_D1 = 61.2414          # DROP 1 slam (bar 38, 1-based; = the bar line)
T_D1B = 100.9781        # DROP 1B slam (12.6 ms after bar 62's line)
T_D2 = 200.2758         # DROP 2 slam (exactly 84 bars after DROP 1)
T_D2B = 240.0008        # DROP 2B slam
T_RIDE1 = tb(52)        # 86.0690 - drop-1 ride texture change (anchor)
T_KILL1B = tb(59)       # 97.6552 - the 1-bar sub kill into 1B
T_BRK = tb(76)          # 125.7931 - the breakdown (anchor)
T_MEL = tb(84)          # 139.0345 - the melodic return (head of the mirror)
T_RIDE2 = tb(136)       # 225.1034 - drop-2 ride texture change (anchor)
T_KILL2B = tb(143)      # 236.6897
T_OUT = tb(160)         # 264.8276 - the outro (anchor)
T_TAIL = tb(168)        # 278.0690

HEADER["sections"] = [
    {"name": "intro", "kind": "intro", "from": B(0), "to": B(16),
     "note": "16 bars, no sub at all. LASERS OFF for the first 8 bars - the "
             "show starts in the dark; at 13.2414 (the anchor, the 8-16 kHz "
             "layer entering) ONE blue two_lines PLANE arrives and breathes"},
    {"name": "groove", "kind": "groove", "from": B(16), "to": B(23),
     "note": "the sub arrives (26.4828). One sustained fan pair, low in the "
             "band, breathing on the 2-BAR cycle the analyst measured the "
             "groove's bar-on/bar-off sub on"},
    {"name": "kill_bar", "kind": "void", "from": B(23), "to": B(24),
     "note": "the sub gated out for a whole bar and the track's only vocal "
             "shout in the hole: LASERS OUT for the bar, the ceiling answers "
             "the shout alone"},
    {"name": "groove_b", "kind": "groove", "from": B(24), "to": B(31),
     "note": "sub steady, kick density doubles. The plane turns into a "
             "seg16 GRADIENT with a slow angle sweep - calmer, not busier"},
    {"name": "void_bar", "kind": "void", "from": B(31), "to": B(32),
     "note": "the 1-bar total sub kill into the build: LASERS OUT again"},
    {"name": "build", "kind": "build", "from": B(32), "to": B(36),
     "note": "4 bars, a DESCENDING filter and no uplift riser - so the "
             "picture CONTRACTS: the polygon tightens, the pair converges, "
             "the colour cools to white. Bars 1-2 are the calm body, bars "
             "3-4 the approach"},
    {"name": "starve", "kind": "void", "from": B(36), "to": T(T_D1),
     "note": "the STARVE bar (and the DROP-1 anchor proxy). The void here "
             "is a LOW-END void, not a blackout - a thin white line keeps "
             "chopping through beats 1-2 and the room goes black only for "
             "the last 1.5 beats, ending AT the slam"},
    {"name": "drop1", "kind": "drop", "rank": 1, "from": T(T_D1),
     "to": B(52),
     "note": "DROP 1 - RED arrives. Full riddim on the music's own 4-bar "
             "gate cycle (the sub gate closes on beat 4 of bars 40/44/48). "
             "Family THE SHOCKWAVE RINGS. MOVERS OFF"},
    {"name": "drop1_ride", "kind": "drop_body",
     "from": B(52), "to": B(59),
     "note": "the ride: lowmid restored, mid-forward roll, and the ONE "
             "place in drop 1 where the wub lane publishes - the bass gets "
             "the aperture back. MOVERS still OFF"},
    {"name": "kill_1b", "kind": "build", "from": B(59), "to": T(T_D1B),
     "note": "1 bar of sub kill + 1 bar of partial refill: the approach to "
             "1B. Two bars, so all approach - it accelerates"},
    {"name": "drop1b", "kind": "drop", "rank": 2, "from": T(T_D1B),
     "to": B(76),
     "note": "DROP 1B - GREEN, brighter (hi -13.1 dB). The cross is HELD "
             "through beat 1 (the r2 word), the fan BOUNCES on the beat, "
             "canon opens at bar 9. Family THE SHRAPNEL. MOVERS at the 0.04 "
             "SILHOUETTE under prism_rake"},
    {"name": "breakdown", "kind": "breakdown", "from": B(76), "to": B(84),
     "note": "the deepest hole in the track (sub -61.3 dB, air -50.2). "
             "LASERS OFF for four bars, then one cyan TUNNEL breathes in "
             "under the pad"},
    {"name": "melodic", "kind": "ambient", "from": B(84), "to": B(92),
     "note": "the melodic return - the intro material 84 bars later, and "
             "the ONE uplift riser in the track leads into it. A seg32 "
             "gradient tunnel arrives and holds"},
    {"name": "melodic_lead", "kind": "verse", "from": B(92), "to": B(99),
     "note": "the lead takes over: the tunnel opens into a slow plane pair "
             "and answers one lead phrase per bar - still <= 3 ev/bar"},
    {"name": "lift2", "kind": "build", "from": B(99), "to": B(100),
     "note": "the 1-bar anticipation into groove B (the mirror of bar 16)"},
    {"name": "groove2", "kind": "groove", "from": B(100), "to": B(107),
     "note": "the 84-bar mirror of groove A - and a DIFFERENT look: two "
             "line PLANES at two heights (depth, where groove A was width)"},
    {"name": "kill_bar2", "kind": "void", "from": B(107), "to": B(108),
     "note": "the second (and last) vocal shout in the same sub hole: "
             "LASERS OUT again"},
    {"name": "groove2_b", "kind": "groove", "from": B(108), "to": B(115),
     "note": "mirror of groove A'. The planes cross into a two_lines TUNNEL "
             "with a seg32 river"},
    {"name": "void_bar2", "kind": "void", "from": B(115), "to": B(116),
     "note": "the second 1-bar total sub kill: LASERS OUT"},
    {"name": "build2", "kind": "build", "from": B(116), "to": B(120),
     "note": "build 2 descends like build 1 but through a different "
             "architecture (frame -> arches -> the plane) and ends on the "
             "r3 PRE-HIT FLASH"},
    {"name": "starve2", "kind": "void", "from": B(120), "to": T(T_D2),
     "note": "the second starve (and the DROP-2 anchor proxy): the same "
             "low-end void, a 2-frame white pre-hit flash on the last 16th "
             "(the r3 reserved word), then black to the slam"},
    {"name": "drop2", "kind": "drop", "rank": 3, "from": T(T_D2),
     "to": B(136),
     "note": "DROP 2 - the 84-bar mirror of DROP 1, and the show's answer "
             "to a track that repeats itself: YELLOW, a new family (THE "
             "VERTEX FIELD), the fan bounce on four consecutive beats, a "
             "slow angle sweep and a second internal re-entry. MOVERS OFF"},
    {"name": "drop2_ride", "kind": "drop_body",
     "from": B(136), "to": B(143),
     "note": "the drop-2 ride: the wub lane publishes again and the "
             "aperture goes back to the bass, under a canon"},
    {"name": "kill_2b", "kind": "build", "from": B(143), "to": T(T_D2B),
     "note": "kill + refill 2 - the approach to the last drop"},
    {"name": "drop2b", "kind": "drop", "rank": 4, "from": T(T_D2B),
     "to": B(160),
     "note": "DROP 2B - the brightest 25 s in the track and the last "
             "drop-class material. PINK/YELLOW, family THE BUNKER FRAME, "
             "the held cross, the seg32 gradient callback, canon for 4 bars "
             "and the four-stab exit. MOVERS at the 0.04 SILHOUETTE under "
             "scatter_chase (the gobo ring)"},
    {"name": "outro", "kind": "ambient", "from": B(160), "to": B(167),
     "note": "the sub is gone and the top decays: ONE ring CLOSING, "
             "0.34 -> 0.13 over five bars, and a colour turn at bar 166. "
             "Tagged `ambient`, not `outro`: L4's outro band (0.10 ev/bar) "
             "was priced when an outro meant a fade, and under the dynamic-"
             "range direction it converted CALM into STASIS - the critic "
             "measured 11.40 s of a byte-identical picture here. Calm is "
             "slow movement, not a frozen frame"},
    {"name": "tail", "kind": "ambient", "from": B(167), "to": T(DUR),
     "note": "reverb decay to digital silence; nothing above -60 dBFS after "
             "bar 171. One last breath, then the show ENDS DARK"},
]

# ======================================================================
# BAR 0 - THE PINS (never change)
# ======================================================================
cue(B(0), "laser pin: arm", "lasers", "arm", {"on": True})
cue(B(0), "laser pin: dim 1.0 - a GATE, not a level (CH1 is binary 0/235); "
          "never lower anywhere in this file", "lasers", "dim", {"level": 1.0})
cue(B(0), "laser pin: the authored cue owns the beams for the whole show",
    "lasers", "cue", {"name": "authored"})
dim_state(B(0), "movers", MOVER_BED,
          "bed: movers to 10 % - the resting level OUTSIDE the drops; inside "
          "a drop they are OFF or a 0.04 silhouette (the user's direction)")
dim_state(B(0), "ceiling", CEIL_BED,
          "bed: ceiling to 25 % HARD - only strobe-class accents exempt")
dim_state(B(0), "triangle", TRI_BED, "bed: triangle to 25 % HARD")
cue(B(0), "floor: the look holds under exclusive authority; deep is the "
          "quietest", "look", "look", {"name": "deep"})
cue(B(0), "bed hue for the blue plane: ultra (blue, analogous and darker "
          "than the beams)", "look", "palette", {"name": "ultra"})

# ======================================================================
# S0  INTRO  bars 0-15  (0.000 - 26.483)   REAL DARKNESS, then one plane
# ======================================================================
# The direction's strongest move on this track: the show opens with the
# lasers OFF for eight bars. The track starts at full level with a hat/arp
# figure and a pad and NO sub at all; there is nothing here for a beam to
# answer, and eight bars of black is what makes the sub's arrival at
# 26.4828 - and the slam 35 s later - an event.
state(B(0), "the show opens DARK: no beam at all for 8 bars (13.2 s). The "
            "track has no sub until bar 17 and nothing here needs a laser; "
            "the darkness is the first statement",
      unit="both", lit=False, pattern="two_lines", color="c1", size=0.28,
      x=0.5, y=Y_TOP, wave=0.0, flow=0.0, symmetry="unison",
      palette="frost")
state(T(13.2414), "13.2414 (the anchor: the intro's 8-16 kHz layer enters, "
                  "+7.0 dB held for 8 bars): ONE blue PLANE arrives - "
                  "two_lines (geo 220, two parallel horizontal lines) at the "
                  "top of the band where a tall shape's cap is largest, size "
                  "0.28, unison, dead still. A plane, not a fan: the calm "
                  "half is planes, tunnels and gradients",
      unit="both", lit=True, size=0.28)
gesture(T(tb(9, 8)), "bar 9 (15.724): the plane TILTS - a slow angle sweep "
                     "to 0.22 over one bar. v1.0 held this picture "
                     "byte-identical from 13.241 to 18.207 (4.95 s, the "
                     "second-longest lit-static run in the show): the "
                     "direction asks a calm section for SLOW MOVEMENT, and "
                     "an untouched frame is not slow, it is stopped",
        "angle_sweep", bars=1.0, to=0.22)
lstep(T(18.2069), "bar 11: the plane BREATHES - 0.28 -> 0.44 over two bars "
                  "(size is the one truly continuous channel; the direction "
                  "asks for breathing over BARS, not beats)",
      "size", 0.44, 3310, env=[10, 100, 22])
lstep(T(24.8276), "bar 16 (24.8276): the intro's first low-end hit - the "
                  "plane contracts to 0.24 on it and holds into the groove",
      "size", 0.24, 620, env=[0, 4, 20], onsets="kick")
calm_bed(0, 16, "sky", "breakdown_drift", "starfield",
         mover=(0.03, 0.09), ceil=(0.04, 0.14), tri=(0.03, 0.12))
onset_lane(B(2), "bed: the triangle flickers on one lead note in five (the "
                 "hat/arp figure, transcribed)", "triangle", 10, "lead",
           {"dim": {"base": 0.03, "hit": 0.18, "steps": "x...."}})
for b in range(0, 16):
    plan(b, section="intro",
         statement={0: "DARK - no beam for 8 bars", 8: "13.2414: the blue "
                    "two_lines PLANE arrives, size 0.28, unison, top of band",
                    11: "breathes 0.28 -> 0.44 over 2 bars",
                    15: "24.8276: contracts to 0.24 on the first low hit"}
         .get(b, "dark" if b < 8 else "the plane held"),
         ticks="-", gestures="-",
         bed=("movers sky + breakdown_drift breathing 0.03-0.12 over 2 bars; "
              "ceiling starfield; triangle on one lead note in five"),
         why=("The user's direction, at its strongest: 'lasers off "
              "sometimes'. Eight bars of black, then ONE plane that breathes "
              "over bars. 0.13 laser events per bar against a cap of 0.5"
              if b < 12 else
              "the plane holds and contracts on the bar-16 hit - the calm "
              "half never answers a note twice"))

# ======================================================================
# S1  GROOVE A  bars 16-22  (26.483 - 38.069)   palette steel - COOL
# ======================================================================
# The sub arrives. The direction says the calm half gets ONE sustained
# statement and slow parameter movement, so the plane stays and the only
# things that move are its ANGLE (a sweep at the slow end of the measured
# smooth band) and its SIZE (breathing over the 2-BAR cycle the analyst
# measured the groove's bar-on / bar-off sub on). One kick per bar is
# answered - not thirteen.
state(T(26.4828), "26.4828 (the anchor: THE SUB ARRIVES, 20-60 Hz steps "
                  "-25.0 -> -14.1 dBFS): the plane turns CYAN and widens to "
                  "0.44, the pair opens to x 0.30 under MIRROR - one object, "
                  "twice the width. Still the same two_lines plane: the "
                  "arrival is colour and size, not a new picture",
      unit="both", color="c1", size=0.44, x=0.30, y=Y_TOP, symmetry="mirror",
      palette="steel")
GROOVE_A = [(16, 4.34, 0.49), (17, 14.16, 0.40), (18, 5.0, 0.50),
            (19, 2.98, 0.36), (20, 8.66, 0.48), (21, 13.96, 0.34),
            (22, 0.18, 0.46)]
for _i, (b, slot, sz) in enumerate(GROOVE_A):
    _n = tb(GROOVE_A[_i + 1][0], GROOVE_A[_i + 1][1]) if _i + 1 < len(GROOVE_A) else None
    calm_breath(b, slot, sz, "kick", "groove A", frac=0.9, env=(6, 40, 12), nxt=_n)
gesture(T(tb(18)), "groove A bar 3: a SLOW ANGLE SWEEP - the plane tilts to "
                   "0.60 over one bar (0.97 half-turns per 90-BPM bar: the "
                   "SLOW end of the measured smooth band 1.0-4.0). The "
                   "picture moves, and it takes a bar to do it",
        "angle_sweep", bars=1.0, to=0.60)
gesture(T(tb(20)), "groove A bar 5: the sweep comes back to 0.15 over a bar "
                   "- the whole gesture vocabulary of this section is two "
                   "tilts and a breath", "angle_sweep", bars=1.0, to=0.15)
wipe(T(tb(22)), "groove A bar 7: ONE wipe-through, 0.50 span over 2 beats "
                "(0.25 span/beat - half the measured travel cap): the heads "
                "pass through each other slowly into the kill bar",
     beats=2.0, span=0.50)
groove_bed(16, 7, prog="line_wave", led="row_tide", pal="ocean")
for b in range(16, 23):
    plan(b, section="groove A",
         statement={16: "26.4828 THE SUB ARRIVES: the plane goes CYAN, size "
                    "0.44, mirror x 0.30 (top of band)"}.get(b, "held"),
         ticks="one kick per bar -> a size breath over 0.9 bar",
         gestures={18: "SLOW ANGLE SWEEP to 0.60 over 1 bar",
                   20: "ANGLE SWEEP back to 0.15 over 1 bar",
                   22: "WIPE-THROUGH 0.50 over 2 beats"}.get(b, "-"),
         bed="movers dip chase (3-beat odd cycle) + line_wave; ceiling "
             "row_tide pulsing 0.10 -> 0.25; triangle half-time heartbeat",
         why="Groove: 1.9 laser events per bar against L17's calm cap of 3.0 "
             "and L4's cap of 4.0. One statement, two slow tilts, one wipe "
             "and a breath per bar - the room has heard nothing bright yet, "
             "which is the whole point of the drops")

# ======================================================================
# S2  KILL BAR  bar 23  (38.069 - 39.724)   LASERS OUT
# ======================================================================
# The sub is gated for a whole bar (20-60 Hz at -60.1 dBFS) and the
# track's ONLY vocal shout plays in the hole. The lasers leave the hole
# empty; the ceiling answers the shout alone.
rest(T(38.069), "KILL BAR: the sub is gated out for the whole bar and the "
                "track's only vocal shout plays in the hole - THE LASERS GO "
                "OUT FOR THE BAR. A hole in the music answered by a hole in "
                "the light", round((39.7241 - 38.069) * 1000.0, 1))
accent(T(on("vocal", 23, 0.87)), "KILL BAR: the ceiling answers the SHOUT "
                                 "alone (38.159, the transcribed vocal "
                                 "onset) - strobe-class exemption, 300 ms",
       "white_pop", ["ceiling"], 300)
dim_state(T(38.069), "movers", 0.03, "KILL BAR: the movers drop to a "
                                     "silhouette under the hole")
dim_state(T(39.7241), "movers", MOVER_BED, "the movers come back with the sub")
plan(23, section="kill bar", statement="LASERS OUT for the whole bar",
     ticks="-", gestures="the rest IS the gesture",
     bed="movers to 0.03; the ceiling white-pops on the transcribed shout "
         "(38.159); triangle silent",
     why="'Real darkness: a laser rest of 2+ bars is a legitimate section "
         "choice.' The music makes a one-bar hole and puts a shout in it; "
         "the light makes the same hole and lets the shout be the event")

# ======================================================================
# S3  GROOVE A'  bars 24-30  (39.724 - 51.310)   the GRADIENT
# ======================================================================
# Sub steady, kick density doubles. The show does NOT get busier: the
# plane becomes a GRADIENT (seg16 over a forward flow) and then a TUNNEL
# (segmented_circle - a circle broken into four arcs, concentric-reading).
state(T(39.7241), "39.7241: the plane re-lights as a GRADIENT - seg16 (CH2 "
                  "186) over a slow forward flow 0.20. One bank, one "
                  "picture: the colour moves and nothing else does",
      unit="both", lit=True, color="seg16", flow=0.20, size=0.40, x=0.30)
GROOVE_B = [(24, 7.93, 0.46), (25, 12.0, 0.36), (26, 4.1, 0.44),
            (27, 8.19, 0.33), (29, 10.17, 0.42), (30, 5.25, 0.30)]
for _i, (b, slot, sz) in enumerate(GROOVE_B):
    _n = tb(GROOVE_B[_i + 1][0], GROOVE_B[_i + 1][1]) if _i + 1 < len(GROOVE_B) else None
    calm_breath(b, slot, sz, "kick", "groove A'", frac=0.85, env=(6, 38, 12), nxt=_n)
gesture(T(tb(26)), "groove A' bar 3: the SLOW ANGLE SWEEP again, to 0.45 "
                   "over a bar - the same slow word in a new colour",
        "angle_sweep", bars=1.0, to=0.45)
state(T(tb(28)), "bar 28 (46.345): the gradient becomes a TUNNEL - "
                 "segmented_circle (geo 212: a circle broken into four arc "
                 "segments with gaps), still at the top of the band at the "
                 "flat cap 0.50, x 0.36. Same extent class, so the swap is "
                 "the bench-verified chop and needs no dark window",
      unit="both", pattern="segmented_circle", size=0.42, x=0.36, y=Y_TOP)
size_stab(T(on("kick", 28, 1.93)), "bar 28: the tunnel opens to 0.50 on the "
                                   "kick that lands with it", 0.50,
          dur_ms=1200, env=[5, 30, 13], onsets="kick")
gesture(T(tb(30)), "groove A' bar 7: one last slow tilt to 0.20 into the "
                   "void bar", "angle_sweep", bars=1.0, to=0.20)
groove_bed(24, 7, prog="pod_work", led="depth_wave", pal="ultra")
for b in range(24, 31):
    plan(b, section="groove A'",
         statement={24: "39.7241: seg16 GRADIENT over a 0.20 forward flow, "
                    "size 0.40", 28: "46.345: the TUNNEL - segmented_circle "
                    "at the flat cap, x 0.36"}.get(b, "held"),
         ticks="one kick per bar -> a size breath over 0.85 bar",
         gestures={26: "ANGLE SWEEP to 0.45 over a bar",
                   30: "ANGLE SWEEP to 0.20 over a bar"}.get(b, "-"),
         bed="movers dip chase + pod_work; ceiling depth_wave; triangle "
             "heartbeat",
         why="The kick density DOUBLES here and the laser rate does not: "
             "the answer to a busier groove is a gradient and a tunnel, not "
             "more events. This is the section that buys DROP 1 its size")

# ======================================================================
# S4  VOID BAR  bar 31  (51.310 - 52.965)   LASERS OUT
# ======================================================================
rest(T(51.3103), "VOID BAR: a 1-bar TOTAL sub kill (20-60 Hz at -68.8 dBFS, "
                 "the second deepest hole before the breakdown) - THE "
                 "LASERS GO OUT AGAIN, and this time nothing answers it at "
                 "all", round((52.9502 - 51.3103) * 1000.0, 1))
dim_state(T(51.3103), "movers", 0.02, "VOID BAR: the movers all but vanish")
dim_state(T(51.3103), "ceiling", 0.06, "VOID BAR: the ceiling drops to 0.06")
dim_state(T(51.3103), "triangle", 0.04, "VOID BAR: the triangle drops to 0.04")
plan(31, section="void bar", statement="LASERS OUT", ticks="-",
     gestures="-", bed="movers 0.02, ceiling 0.06, triangle 0.04 - the "
                       "whole room goes quiet with the sub",
     why="The second full bar of darkness in 30 bars. The build that "
         "follows has to arrive out of something")

state(T(tb(31, 2)), "VOID BAR (51.517, the beams are OUT): unit R is given "
                    "ONE EXPLICIT ROOM ANGLE, 0.0, for the rest of the show. "
                    "Under `mirror` the engine hands R the complement (CH10 "
                    "127 = 180 deg), which is invisible on a fan but draws "
                    "an arch, a triangle, a polygon or a vertex field UPSIDE "
                    "DOWN - and both builds of this show are an arch/polygon "
                    "architecture. 665 frames of R were inverted. The state "
                    "is authored inside a dark bar so the CH10 127 -> 0 jump "
                    "is never seen, and no `both` statement writes `angle` "
                    "again (that would discard the per-unit flag). The "
                    "standing rig check - which way is R actually hung - is "
                    "still the user's, and this line is where the answer "
                    "goes",
      unit="R", angle=0.0)

# ======================================================================
# S5  BUILD  bars 32-35  (52.965 - 59.586)   it DESCENDS
# ======================================================================
# THE ANALYST'S HEADLINE CRAFT FINDING: there are NO risers on this track.
# The only uplift ramp leads into the melodic return; both drops are
# approached by SUBTRACTION (-27.6 dB of 8-16 kHz in the two bars before
# DROP 1), and the build's own filter DESCENDS bar by bar. So this build
# contracts: the polygon tightens, the pair converges, the colour cools to
# the coldest thing on the wheel, and the last bar is a stutter, not a
# lift. A show that played "riser = rising laser" here would be
# contradicting the music.
state(T(52.9502), "52.9502 (the build's entry on the transcribed kick, 15 ms "
                  "ahead of the bar line and +42 dB in 20-150 Hz out of a "
                  "one-bar total void): the tunnel snaps to an OCTAGON (geo "
                  "76) at the flat cap 0.50, BLUE, mirror x 0.30. "
                  "Architecture, not a fan: the build is geometry tightening",
      unit="both", lit=True, pattern="octagon", color="c1", size=0.50,
      x=0.30, y=Y_TOP, flow=0.0, palette="frost")
dim_state(T(52.9502), "ceiling", 0.14, "the build: the ceiling comes back to "
                                       "0.14, no higher")
dim_state(T(52.9502), "triangle", 0.12, "the build: triangle 0.12")
dim_state(T(52.9502), "movers", 0.08, "the build: movers 0.08 and falling")
# -- bars 32-33: the BODY. L17's calm cap is 3.0 laser ev/bar here and
#    this runs at 1.50: two events in two bars, both of them the picture
#    getting SMALLER.
size_stab(T(on("kick", 32, 8.18)), "build bar 1: the octagon CONTRACTS to "
                                   "0.42 on the bar's kick - the first "
                                   "subtraction", 0.42, dur_ms=1300,
          env=[4, 36, 12], onsets="kick")
size_stab(T(on("snare", 33, 4.08)), "build bar 2: ... to 0.34 on the snare",
          0.34, dur_ms=1100, env=[4, 30, 10], onsets="snare")
lstep(T(tb(33, 14)), "build bar 2: one x nudge - the pair starts to "
                     "converge, 0.30 -> 0.38", "x", 0.38, 400)
# -- bars 34-35: the APPROACH (L17 exempts the last 2 bars of a build).
state(T(tb(34)), "build bar 3 (56.276): the octagon tightens to a PENTAGON "
                 "(geo 72) - fewer sides, smaller picture, same class so it "
                 "happens in the light. x 0.38, size 0.34",
      unit="both", pattern="pentagon", size=0.34, x=0.38)
for k, (slot, sz) in enumerate([(0.01, 0.30), (4.10, 0.27), (8.06, 0.24),
                                (12.15, 0.21)]):
    size_stab(T(on("snare", 34, slot)),
              "build bar 3 step %d: the pentagon steps DOWN to %.2f on the "
              "snare (the descending filter, made visible)" % (k + 1, sz),
              sz, dur_ms=350, env=[0, 3, 10], onsets="snare")
lstep(T(tb(34, 6)), "build bar 3: the pair converges to x 0.44", "x", 0.44, 300)
lstep(T(tb(34, 11)), "build bar 3: ... and to 0.47 (a converged pair, one "
                     "object)", "x", 0.47, 300)
state(T(tb(35)), "build bar 4 (57.931): the pentagon collapses to a TRIANGLE "
                 "(geo 56) at 0.24 - three sides, the smallest closed shape "
                 "on the wheel, and the last picture before the void",
      unit="both", pattern="triangle", size=0.24, x=0.47)
burst(T(tb(35, 0)), "build bar 4: an 8 Hz gate burst for 250 ms (2 cycles) - "
                    "the top end is all that is left, so the beam stutters "
                    "instead of growing", hz=8.0, ms=250)
for k, slot in enumerate([2, 5, 7, 9]):
    chop(T(tb(35, slot)), "build bar 4: gate chop on the %s 16th - the "
                          "stutter accelerates while the picture stays small"
         % ("2nd", "5th", "7th", "9th")[k],
         unit="L" if k % 2 == 0 else "R")
size_stab(T(on("snare", 35, 4.12)), "build bar 4: the triangle contracts to "
                                    "0.20 on the snare - the floor, because a "
                                    "rendered size under byte 51 with the "
                                    "position parked is the banned hot beam",
          0.20, dur_ms=300, env=[0, 2, 8], onsets="snare")
lstep(T(tb(35, 10)), "build bar 4: a last x nudge back to 0.40 - the pair "
                     "opens a hair before it dies", "x", 0.40, 250)
black(T(tb(35, 12)), "build bar 4: a 3-frame black stab on beat 4 - the "
                     "first taste of the hole that is coming")
pattern(B(32), "bed: the build - the movers fall 0.08 -> 0.02 over 4 bars "
               "and never rise (there is no riser in this music)",
        "movers", 4, 1,
        {"dim": {"base": 0.02, "hit": 0.08,
                 "steps": bars_str("x---------------", "6---------------",
                                   "4---------------", "2---------------")}})
pattern(B(32), "bed: the ceiling steps down with the filter",
        "ceiling", 4, 1,
        {"dim": {"base": 0.04, "hit": 0.14,
                 "steps": bars_str("x---------------", "8---------------",
                                   "5---------------", "3---------------")}})
for b in range(32, 36):
    plan(b, section="build (descending)",
         statement={32: "52.9502: OCTAGON (geo 76) at the flat cap 0.50, "
                    "BLUE, x 0.30", 34: "PENTAGON at 0.34, x 0.38",
                    35: "TRIANGLE at 0.24, x 0.47"}.get(b, "held"),
         ticks={32: "1 contraction (0.50 -> 0.42)",
                33: "1 contraction + 1 x nudge",
                34: "4 snare-stepped contractions 0.30 -> 0.21 + 2 x "
                    "converges",
                35: "8 Hz burst, 4 gate chops on 16ths, 1 contraction, 1 x "
                    "nudge, black stab on 4"}.get(b),
         gestures={35: "strobe_burst (2 cycles), black_stab"}.get(b, "-"),
         bed="movers 0.08 -> 0.02 over the 4 bars and never rise; ceiling "
             "steps down with the filter; triangle 0.12",
         why={32: "THE BUILD DESCENDS. There is no riser anywhere near this "
                  "drop - the approach is subtraction - so the polygon "
                  "TIGHTENS instead of a fan opening. 1.5 laser ev/bar in "
                  "the body against L17's cap of 3.0",
              34: "the last 2 bars are the APPROACH and are exempt from the "
                  "calm cap: this is where the show is allowed to "
                  "accelerate, and it accelerates by SHRINKING",
              35: "octagon -> pentagon -> triangle, 0.50 -> 0.18, and a "
                  "stutter instead of a lift"}.get(b, ""))

# ======================================================================
# S6  STARVE  bar 36  (59.586 - 61.241)   the LOW-END void
# ======================================================================
# The analyst: "the pre-slam void is a LOW-END void, not a blackout -
# 20-150 Hz at -70.9 dBFS while broadband RMS still bursts to -13.9 dBFS
# at 60.49 s. A laser void authored here must be a LOW-END void, or it
# will contradict the music." So the beams keep CHOPPING through beats
# 1-2 on a thin white pair, and the room goes black only for the last 1.5
# beats - ending AT the slam, which the white hit re-lights.
V1 = T_D1 - 1.5 * BEAT
state(T(59.5857), "59.5857 (the anchor, and the DROP-1 PROXY: the slam "
                  "itself FAILS the room as an anchor): the triangle is "
                  "gone; TWO DASHES (edge 32, two short beams side by side - "
                  "the beam-fan family, flat, so no cap) at 0.30, WHITE, low "
                  "at y 0.60, mirror x 0.42. The top is all the music has "
                  "left and this is what it looks like",
      unit="both", pattern="two_dashes_on_the_same_level", color="blue",
      size=0.30, x=0.42, y=Y_FLAT)
for k, slot in enumerate([0, 2, 4, 6]):
    chop(T(tb(36, slot)), "STARVE: gate chop on 16th %d - the LOW end is at "
                          "-70.9 dBFS but the TOP keeps chopping (broadband "
                          "RMS bursts to -13.9 dBFS at 60.49 s). The void "
                          "here is a low-end void, not a blackout" % slot,
         unit="L" if k % 2 == 0 else "R")
lstep(T(tb(36, 8)), "STARVE: the dashes pull in to x 0.47 - one converged "
                    "pair, waiting", "x", 0.47, 300)
rest(T(V1), "THE VOID: both heads out for 1.5 beats (621 ms), ending EXACTLY "
            "AT the slam - the white hit re-lights the room. The contrast IS "
            "the void", round((T_D1 - V1) * 1000.0, 1))
void_bed(V1, T_D1, "drop1")
plan(36, section="starve", statement="59.5857: TWO DASHES, WHITE, 0.30, low "
                                     "(y 0.60), mirror x 0.42",
     ticks="4 gate chops on 16ths 0/2/4/6 + one x converge",
     gestures="THE VOID: both heads out 60.621 -> 61.241 (1.5 beats), "
              "ending AT the slam",
     bed="all three surfaces dark as STATE for the whole void; the room "
         "blackout is released 110 ms before the slam so the white hit is 4 "
         "LIT frames",
     why="The analyst measured this bar and it is NOT a blackout: the low "
         "end is starved, the top keeps chopping. The light does the same - "
         "a thin blue pair stuttering over a dead low end - and only the "
         "last 1.5 beats are black")

# ======================================================================
# DROP 1  bars 37-51  rank 1   palette bloodmoon (red / pink)
# family THE SHOCKWAVE RINGS   MOVERS: OFF
# ======================================================================
# The music's own architecture is a 4-BAR CYCLE whose sub gate closes on
# BEAT 4 OF THE BAR BEFORE (the analyst measured 65.820 s against a
# 66.2069 bar line). So the show is built on it: the beams REST where the
# sub leaves, and the gated bar is where the drop's SHAPE FAMILY takes
# over as the carrier. Bars 40 / 44 / 48 (show) are the gated bars.
SZ_UP = [0.55, 0.66, 0.77, 0.88, 0.97]     # a FLAT carrier pumps UP
SZ_DN = [0.46, 0.42, 0.38, 0.33, 0.28]     # a ROUND carrier pumps DOWN
SH1 = {"bass": ["dashed_circle", "coarse_dashed_circle"],
       "snare": "dashed_semicircle"}
SH1_RING = {"bass": ["coarse_dashed_circle", "fan"],
            "snare": "dashed_semicircle"}
GATE_LEAD = 0.3869          # the measured sub-gate close before the bar line


def gate_close(bar):
    return round(tb(bar) - GATE_LEAD, 4)


state(T(T_D1 - B16), "DROP 1 scene, built BEHIND the void: a CROSSED fan "
                     "pair (x 0.25 -> L 0.75 / R 0.25, a real X), PINK, size "
                     "0.62, at the top of the band. The CH4/CH5 change hides "
                     "here, in the dark, a 16th before the slam",
      unit="both", lit=True, pattern="fan", color="c2", size=0.62, x=0.25,
      y=Y_TOP, wave=0.0, flow=0.0, symmetry="crossed",
      palette="bloodmoon")
gesture(T(T_D1), "IMPACT DROP 1 (61.2414): WHITE crossed hit, 4 LIT frames, "
                 "size 1.0 on the flat fan (flat = no extent cap, so it "
                 "slams at full width). Authored to the BROADBAND transient, "
                 "not the sub - the sub lags it by +25.6 ms",
        "white_hit", frames=4, crossed=True, size=1.0)
gesture(T(T_D1 + 0.100), "+100 ms: COLOUR SNAP - RED arrives. The approach "
                         "was blue, then white; the slam is an accent and "
                         "the RED is the colour", "color_snap", color="c1",
        frames=2)
state(T(T_D1 + 0.100), "... and the statement leaves CROSSED for MIRROR x "
                       "0.75 (byte-identical to the held X: L 0.75 / R 0.25) "
                       "so the un-cross can ramp under mirror; the fan "
                       "settles to the flat cap 0.50 at the top, so every "
                       "chop to a ring inherits a size under the cap",
      unit="both", color="c1", symmetry="mirror", x=0.75, size=0.50)
uncross(T(T_D1 + 0.272), "r1: the cross is NOT held - UN-CROSS from +272 ms "
                         "over 0.67 beat (0.40 span = the measured 0.6 "
                         "span/beat): L 0.75 -> 0.35 while R 0.25 -> 0.65, "
                         "the X opens into a pair", beats=1.0, span=0.40)
size_stab(T(on("snare", 37, 4.02)), "bar 1 beat 2: APERTURE STAB 0.88 on the "
                                    "snare - the bass takes the aperture",
          0.88, dur_ms=260, env=[0, 2, 8], onsets="snare")
burst(T(61.8187), "bar 1: 8 Hz gate stab for 250 ms (2 cycles) on the "
                  "held fans, on the growl at 61.819 - the bar's second "
                  "bass note", hz=8.0, ms=250)
gesture(T(on("snare", 37, 7.78)), "bar 1 BEAT 3 - THE SNARE: STAIRS, the "
                                  "pair walks in 0.35 -> 0.08 in 8 steps "
                                  "over one beat (0.27 span/beat, under the "
                                  "measured cap; an 8-step ramp needs a "
                                  "whole beat at 145 BPM or its steps land "
                                  "inside one DMX frame of each other)",
        "stairs", beats=1.0, steps=8, **{"from": 0.35, "to": 0.08})
size_stab(T(tb(37, 10)), "bar 1: an aperture stab on the 10th 16th - the "
                         "syncopation the drums do not play", 0.42,
          dur_ms=150, env=[0, 2, 4])
pchop(T(on("snare", 37, 12.05)), "bar 1 (r1): THE FAMILY ANNOUNCED - the "
                                 "first SHAPE CHOP of the show: fan -> "
                                 "DASHED CIRCLE (edge 192, a circle made of "
                                 "dashes) on the beat-4 snare for an eighth "
                                 "(200 ms: the bench floor is an ABSOLUTE "
                                 "150 ms, so at 145 BPM a chop is an 8th)",
      "dashed_circle", 200.0, lane="snare")
yflip_cut(T(tb(37, 14)), "bar 1: YFLIP CUT - the pair flips on the and-of-4 "
                         "and holds it into the black (CH12, bench-verified "
                         "clean: the cheapest 'something changed' there is)",
          1, 200)
black(T(tb(37, 15)), "bar 1: BLACK STAB, 3 frames (the measured gate floor), "
                     "on the last 16th - the carrier lands on bar 2")
slam_bed(T_D1, "drop1", "shockwave", "off", pal="ember")

# -- the ride: statements and gestures first (they answer notes), then
#    the tick layer fills in what is left
state(T(tb(38)), "statement bars 2-3: CARRIER A - the fan pair opens to x "
                 "0.25 and LEAVES THE TOP for y 0.70, at the ride aperture "
                 "0.35 (the flat cap there), so every ring chopped over it "
                 "inherits a safe size with no companion stab. The growl "
                 "pumps it UP to 0.97",
      unit="both", size=RIDE_AP, x=0.25, y=Y_RIDE)
yflip_cut(T(tb(43, 6)), "bar 7: a YFLIP CUT on the and-of-2", 1, 170)
size_stab(T(tb(39, 10)), "bar 3: an aperture stab on the and-of-3", 0.62,
          dur_ms=150, env=[0, 2, 4])
wipe(T(on("snare", 39, 4.04)), "bar 3: WIPE-THROUGH at the measured 0.6 "
                               "span - one both-ramp, L to house right and R "
                               "to house left, the heads pass through each "
                               "other inside the beat", beats=1.0, span=0.6)
rest(T(gate_close(40)), "REST: THE SUB GATE CLOSES on beat 4 of bar 3 "
                        "(measured 65.820 s, 0.387 s before its bar line) - "
                        "the beams leave WITH the low end, 300 ms", 300.0)
state(T(tb(40)), "statement bars 4-5 (the GATED bar): CARRIER B - THE "
                 "SHOCKWAVE RINGS take over. dashed_circle (edge 192) at the "
                 "flat cap 0.50, back at the TOP of the band where a tall "
                 "shape keeps its height, x 0.36. The family CARRIES two "
                 "bars; the fan is the accent it chops back to",
      unit="both", pattern="dashed_circle", size=TOP_AP, x=0.36, y=Y_TOP)
yflip_cut(T(on("snare", 41, 4.02)), "bar 5: the RINGS flip on the snare - a "
                                    "zero-motion editorial cut on the beat",
          1, 260, onsets="snare")
state(T(tb(42)), "statement bars 6-7: the COLOUR EVENT - PINK - and back to "
                 "the FAN PAIR at y 0.70 / 0.35, narrowed to x 0.42 (a "
                 "position statement every 2 bars)",
      unit="both", color="c2", pattern="fan", x=0.42, y=Y_RIDE, size=RIDE_AP)
rest(T(gate_close(44)), "REST: the second SUB GATE close (beat 4 of bar 7) - "
                        "the beams leave with the low end again, 280 ms",
     280.0)
state(T(tb(44)), "statement bars 8-9 (the second GATED bar): CARRIER B' - "
                 "COARSE DASHED CIRCLE (edge 200, fewer and longer dashes): "
                 "the same family, one step coarser, at the cap 0.50, x 0.30",
      unit="both", pattern="coarse_dashed_circle", size=TOP_AP, x=0.30,
      y=Y_TOP)
state(T(tb(45)), "statement bar 9: the rings widen to x 0.42 - a position "
                 "statement every 2 bars, and the last picture before the "
                 "fan pair returns", unit="both", x=0.42)
state(T(tb(46)), "statement bars 10-11: back to the FAN PAIR at x 0.28, y "
                 "0.70 / 0.35 - RED again (the 4-bar colour event)",
      unit="both", pattern="fan", color="c1", x=0.28, y=Y_RIDE, size=RIDE_AP)
wipe(T(on("snare", 47, 7.9)), "bar 11: the second WIPE-THROUGH, 0.55 over a "
                              "beat - the heads cross at centre",
     beats=1.0, span=0.55)
rest(T(gate_close(48)), "REST: the third SUB GATE close (beat 4 of bar 11) "
                        "into the HERO bars", 300.0)
state(T(tb(48)), "HERO bars 12-13: the CROSSED X on the WIDE FAN (geo 158 - "
                 "the biggest picture this fixture has), RED, at the hero "
                 "height 0.85 at its aperture 0.41. `crossed` is reserved "
                 "for impacts and hero bars, and this is the drop's hero",
      unit="both", pattern="wide_fan", symmetry="crossed", x=0.25,
      size=HERO_AP, y=Y_HERO, color="c1")
burst(T(on("snare", 49, 4.03)), "HERO bar 13: the one 8 Hz stab of the hero "
                                "pair (250 ms) - the X holds and the gate "
                                "does the talking", hz=8.0, ms=250)
state(T(tb(50)), "statement bar 14: the X releases to MIRROR x 0.32 on the "
                 "fan pair at y 0.70 / 0.35 for the fill",
      unit="both", pattern="fan", symmetry="mirror", x=0.32, y=Y_RIDE,
      size=RIDE_AP)
gesture(T(tb(51)), "bar 15 (the FILL): STAIRS 0.10 -> 0.46 in 8 steps over 2 "
                   "beats under the snare fill - the mirror converge-scan",
        "stairs", beats=2.0, steps=8, **{"from": 0.10, "to": 0.46})
size_stab(T(62.9000), "bar 1->2 (62.900): the kick+snare "
                      "PAIR at 62.8883 / 62.8912 answered for real. v1.0 "
                      "answered it with the size the statement was already "
                      "showing, so no byte moved and the "
                      "wire froze LIT for 0.425 s across the bar line - the "
                      "longest hold in DROP 1. Authored 9 ms after the snare "
                      "so the answer belongs to bar 2 rather than to the "
                      "impact bar's escalation count; both instants fall in "
                      "the same DMX frame, so the wire cannot tell them apart",
          0.46, dur_ms=170, env=[0, 2, 5], onsets="snare")
W1 = emit_ride("drop1", tb(38), T_RIDE1, sizes=SZ_UP,
               shapes=[(tb(38), tb(40), SH1), (tb(40), tb(42), SH1_RING),
                       (tb(42), tb(44), SH1), (tb(44), tb(46), SH1_RING),
                       (tb(46), tb(48), SH1), (tb(48), T_RIDE1, SH1)],
               size_override=[(tb(40), tb(42), SZ_DN), (tb(44), tb(46), SZ_DN)],
               snare_cycle="cxpcc", bass_cycle="ssp",
               x_busy=[(on("snare", 39, 4.04), tb(39, 8)),
                       (on("snare", 47, 7.9), tb(47, 12)),
                       (tb(51), tb(51, 8))],
               gate_busy=[(on("snare", 49, 4.03), on("snare", 49, 4.03) + 0.30)])
emit_rests("drop1", tb(38), T_RIDE1, every_bars=2.0, dur_ms=240,
           avoid=[(gate_close(40) - 0.2, tb(40)), (gate_close(44) - 0.2, tb(44)),
                  (gate_close(48) - 0.2, tb(48))])
drop_bed(38, 14, "charge", "off", prog="drop_ride",
         leds=("row_tide", "depth_wave", "beat_bloom", "starfield"))
plan(37, section="DROP 1 (r1)",
     statement="scene CROSSED pink fans behind the void -> WHITE crossed hit "
               "4 LIT frames -> RED at +100 ms -> un-cross at +272 ms -> "
               "MIRROR x 0.35",
     ticks="aperture stab on the beat-2 snare, x punch on the 10th 16th, "
           "SHAPE CHOP fan -> dashed_circle on the beat-4 snare (the family "
           "announced)",
     gestures="white_hit, color_snap, uncross (0.40 over 0.67 beat), STAIRS "
              "0.35 -> 0.08, 8 Hz burst on the beat-3 snare, yflip cut, "
              "black stab - 10 counted laser events in bar 1",
     movers="OFF (dim 0.0) for the whole drop",
     bed="void dark as state -> ceiling WHITE POP + shockwave + 0.25, "
         "triangle 0.25, MOVERS OFF; hue ember",
     why="THE DROP TEMPLATE bar 1: void -> white X -> colour -> ticks -> "
         "geometry on beat 2 -> the snare stab -> the yflip cut -> black. "
         "r1's word is the UN-HELD cross. The movers are fully OFF - the "
         "user's direction for a laser-dominated scene - so the room's only "
         "voice is the beams")
for b in range(38, 52):
    plan(b, section="DROP 1 (r1)",
         statement={38: "CARRIER A: fan pair x 0.25 at y 0.70, aperture 0.35",
                    40: "GATED BAR -> CARRIER B: THE SHOCKWAVE RINGS "
                        "(dashed_circle) at the cap 0.50, top of band, x 0.36",
                    42: "PINK (colour event); FAN PAIR again, x 0.42, y 0.70",
                    44: "GATED BAR -> CARRIER B': coarse_dashed_circle, x 0.30",
                    45: "SYMMETRY: UNISON - one ring, double brightness",
                    46: "MIRROR again, fan pair x 0.28, RED",
                    48: "HERO: the CROSSED X on the WIDE FAN, y 0.85 / 0.41",
                    50: "released to MIRROR x 0.32 for the fill"}.get(b, "held"),
         ticks="every unanswered kick/snare cluster: a growl under it -> "
               "APERTURE STAB at the note's own loudness (up from 0.35 on "
               "the fans, DOWN from 0.50 on the rings) or a SHAPE CHOP to "
               "the family; a crack alone -> gate chop on alternating heads, "
               "x punch, or a VERTEX SNAP to dashed_semicircle",
         gestures={39: "WIPE-THROUGH 0.6 span (the heads pass through each "
                       "other) | REST at the sub-gate close 65.820",
                   41: "yflip cut on the snare",
                   43: "REST at the second sub-gate close",
                   47: "WIPE-THROUGH 0.55 | REST at the third gate close",
                   49: "8 Hz burst under the held X",
                   51: "STAIRS 0.10 -> 0.46 (the fill)"}.get(b, "-")
                  + " | a rest in the music's own gap every 2 bars",
         movers="OFF (0.0)",
         bed="ceiling answers beats 1/3 (re-phased every 3 beats: the odd "
             "cycle), triangle answers 2/4; the movers are dark",
         why={38: "the ride begins - the bass owns the aperture and the "
                  "crack owns the gate; 8 laser events a bar against L4's "
                  "cap of 12, against 1.9 in the groove that preceded it",
              40: "the music's OWN 4-bar cycle: the sub gate closes on beat "
                  "4 of the bar before, so the beams REST there and the "
                  "family takes over the bar the sub is missing from. The "
                  "rings ARE the drop, not a flicker on a fan",
              45: "unison is the loudest thing a pair can say without "
                  "crossing - and it is saved for the middle of the drop",
              48: "crossed is reserved for impacts and hero bars; the wide "
                  "fan is the largest visible change this fixture has, and "
                  "it arrives on the third gate close",
              51: "the fill: stairs + chops, then the ride"}.get(b, ""))

# ======================================================================
# DROP 1 RIDE  bars 52-58  (86.069 - 97.655)   drop_body
# ======================================================================
# The one place in drop 1 where the WUB LANE PUBLISHES (24 voted onsets):
# the aperture goes back to the bass by right, not by proxy.
state(B(52), "86.069 (the anchor: the ride's texture change, 150-450 Hz "
                  "+4.8 dB, centroid 5382 -> 4824 Hz): the fans narrow to x "
                  "0.34 and the colour goes PINK - a quieter picture for a "
                  "mid-forward bar",
      unit="both", color="c2", pattern="fan", x=0.34, y=Y_RIDE, size=RIDE_AP,
      symmetry="mirror")
state(T(tb(54)), "ride bars 3-4: the rings return as the carrier - "
                 "dashed_semicircle (edge 220, half a circle of dashes: the "
                 "family's third word) at the cap 0.50, top of band, x 0.40",
      unit="both", pattern="dashed_semicircle", size=TOP_AP, x=0.40, y=Y_TOP)
gesture(T(tb(55)), "ride bar 4: CANON - the right head replays the left an "
                   "eighth late for 2 bars. The two-head signature, and the "
                   "first time this show has used it", "canon", offset="1/8",
        bars=2.0)
black(T(tb(53, 14)), "ride bar 2: a 3-frame black stab on the and-of-4")
burst(T(tb(56, 0)), "ride bar 5: an 8 Hz gate stab, 250 ms, as the fans come "
                    "back opposed", hz=8.0, ms=250)
gesture(T(tb(58, 8)), "ride bar 7: SOLO - the right head goes dark for a "
                      "beat into the kill", "solo", unit="L", beats=0.55)
state(T(tb(56)), "ride bars 5-6: back to the fan pair, RED, x 0.26, y 0.70 - "
                 "and OPPOSED, so the two heads lean away from each other",
      unit="both", pattern="fan", color="c1", x=0.26, y=Y_RIDE, size=RIDE_AP,
      symmetry="opposed")
wipe(T(on("snare", 57, 8.0)), "ride bar 6: WIPE-THROUGH 0.5 over a beat",
     beats=1.0, span=0.5)
state(T(tb(58)), "ride bar 7: MIRROR again at x 0.30 for the kill",
      unit="both", symmetry="mirror", x=0.30)
W2 = emit_ride("drop1-ride", T_RIDE1, T_KILL1B, sizes=SZ_UP,
               shapes=[(T_RIDE1, tb(54), SH1), (tb(54), tb(56), SH1_RING),
                       (tb(56), T_KILL1B, SH1)],
               size_override=[(tb(54), tb(56), SZ_DN)],
               snare_cycle="cpxc", bass_cycle="spss", gate_start=1,
               x_busy=[(on("snare", 57, 8.0), tb(57, 12))],
               budget=64)
emit_rests("drop1-ride", T_RIDE1, T_KILL1B, every_bars=2.0, dur_ms=230)
drop_bed(52, 6, "depth_wave", "off", prog="ballyhoo",
         leds=("starfield", "row_tide"))
for b in range(52, 59):
    plan(b, section="DROP 1 RIDE",
         statement={52: "86.069: fans narrow to x 0.34, PINK",
                    54: "CARRIER: dashed_semicircle at the cap 0.50, top",
                    56: "fan pair RED at x 0.26, OPPOSED",
                    58: "MIRROR x 0.30 into the kill"}.get(b, "held"),
         ticks="the WUB LANE publishes here (24 voted onsets), so the bass "
               "takes the aperture back by right; the crack keeps the gate",
         gestures={55: "CANON, R an eighth late for 2 bars",
                   57: "WIPE-THROUGH 0.5"}.get(b, "-")
                  + " | a rest every 2 bars",
         movers="OFF (0.0) - the same choice as DROP 1, because it is the "
                "same drop",
         bed="ceiling/triangle rhythm echo only",
         why="The ride is the drop breathing, not a second slam: the same "
             "family, a smaller picture, opposed heads and a canon - "
             "vocabulary the impact did not spend")


# ======================================================================
# KILL + REFILL  bars 59-60  (97.655 - 100.978)   the approach to 1B
# ======================================================================
# 1 bar of sub kill + 1 bar of partial refill. Two bars, so the whole
# section is the APPROACH and it is allowed to accelerate - and the
# refill bar carries a real snare ROLL (8 hits), which is what the beams
# answer.
state(B(59), "97.6552 - THE KILL: the sub is gone for a bar. The fans "
                   "collapse to a thin CYAN pair, size 0.22, low at y 0.60, "
                   "converged at x 0.44 - the approach SUBTRACTS (there is "
                   "no riser anywhere in this track)",
      unit="both", pattern="fan", color="cyan", size=0.22, x=0.44, y=Y_FLAT,
      symmetry="mirror")
size_stab(T(on("kick", 59, 0.16)), "kill bar: one contraction to 0.22 on the "
                                   "kick that ends the drop (0.22, not 0.16: "
                                   "a rendered size under 0.20 held with the "
                                   "position parked is the banned hot beam)",
          0.22, dur_ms=900, env=[0, 26, 10], onsets="kick")
rest(T(tb(59, 8)), "kill bar: the beams go out for half a bar - the hole "
                   "under the missing sub", 700.0)
state(T(99.3107), "99.3107 (the anchor: the REFILL bar, +13.4 dB to only "
                  "-37.7 dBFS): the pair re-lights WHITE at 0.26 - the "
                  "coldest thing on the wheel before the colour arrives "
                  "(white is spent on the impact and nowhere else - four "
                  "frames, then a colour)",
      unit="both", lit=True, color="cyan", size=0.26)
ROLL = [(0.97, "L"), (7.9, "R"), (9.27, "L"), (10.62, "R"), (11.97, "L"),
        (13.34, "R")]
for slot, u in ROLL:
    chop(T(on("snare", 60, slot)), "refill bar: GATE CHOP on the snare roll "
                                   "(slot %.2f, head %s) - the roll is the "
                                   "only riser this track has" % (slot, u),
         unit=u, onsets="snare")
size_stab(T(on("snare", 60, 14.66)), "refill bar: the pair contracts to 0.20 "
                                     "on the roll's last note", 0.20,
          dur_ms=150, env=[0, 2, 4], onsets="snare")
V1B = T_D1B - 0.300
rest(T(V1B), "THE VOID before 1B: 300 ms of black ending AT the slam (the "
             "music gives no gap here, so the show makes one - and it eats "
             "the roll's last two hits, which is what a void is for)",
     round((T_D1B - V1B) * 1000.0, 1))
void_bed(V1B, T_D1B, "drop1b")
dim_state(B(59), "movers", 0.05, "kill: the movers fall to 0.05")
dim_state(B(59), "ceiling", 0.10, "kill: ceiling 0.10")
cue(B(59), "bed: ceiling embers for the kill (a program held from inside "
               "a drop must not run five bars past it)", "ceiling", "program",
    {"name": "embers"})
pattern(B(59), "bed: the kill+refill - the ceiling steps up once per bar "
               "and nothing else moves (a bed dim step is a LEVEL that "
               "holds, so no return is needed and the lasers keep the room)",
        "ceiling", 2, 1,
        {"dim": {"base": 0.06, "hit": 0.20,
                 "steps": bars_str("3---------------", "x---------------")}})
plan(59, section="kill + refill (the 1B approach)",
     statement="97.6552: thin CYAN pair, 0.22, low, converged x 0.44",
     ticks="one contraction on the kick; the beams out for half the bar",
     gestures="-", movers="0.05",
     bed="ceiling 0.10 and stepping; triangle marks the bars",
     why="Two bars = all approach, so L17's calm cap does not apply - but "
         "the approach still SUBTRACTS, because this track has no risers")
plan(60, section="kill + refill (the 1B approach)",
     statement="99.3107: re-lights CYAN at 0.26",
     ticks="6 gate chops on the transcribed snare ROLL, alternating heads, "
           "then a contraction to 0.14",
     gestures="THE VOID: 300 ms of black ending AT the slam",
     movers="0.05 -> 0 in the void",
     bed="dark as state through the void; blackout released 110 ms early",
     why="The roll IS the riser on this track. The beams chop it head to "
         "head, contract, and then the void takes the last two hits")

# ======================================================================
# DROP 1B  bars 61-75  rank 2   palette venom (green / cyan)
# family THE SHRAPNEL   MOVERS: 0.04 SILHOUETTE + prism_rake
# ======================================================================
SH2 = {"bass": ["hourglass", "diamond"], "snare": "thin_plus"}
SH2_TALL = {"bass": ["diamond", "fan"], "snare": "thin_plus"}
state(T(T_D1B - B16), "DROP 1B scene, behind the void: CROSSED fan pair, "
                      "CYAN, size 0.62, top of band",
      unit="both", lit=True, pattern="fan", color="c2", size=0.62, x=0.25,
      y=Y_TOP, wave=0.0, flow=0.0, symmetry="crossed",
      palette="venom")
gesture(T(T_D1B), "IMPACT DROP 1B (100.9781 - 12.6 ms AFTER its bar line, "
                  "authored to the sound): WHITE crossed hit, 4 LIT frames, "
                  "size 1.0", "white_hit", frames=4, crossed=True, size=1.0)
gesture(T(T_D1B + 0.100), "+100 ms: COLOUR SNAP - GREEN", "color_snap",
        color="c1", frames=2)
state(T(T_D1B + 0.100), "... size to the flat cap 0.50 at the top - and the "
                        "CROSS IS HELD (r2's reserved word: no tick disturbs "
                        "the X through beat 1, where r1 un-crossed at once)",
      unit="both", color="c1", size=TOP_AP)
size_stab(T(on("snare", 61, 2.11)), "bar 1: APERTURE STAB 0.44 under the "
                                    "held X", 0.44, dur_ms=170,
          env=[0, 2, 4], onsets="snare")
size_stab(T(on("kick", 61, 3.63)), "bar 1: APERTURE STAB 0.46 on the kick. "
                                   "v1.0 spent r2's FAN BOUNCE here and the "
                                   "critic measured it buried under two "
                                   "aperture stabs 157 ms either side - bar "
                                   "1 of a drop carries the white hit at 1.0 "
                                   "and five size moves, and 10.8 bytes of "
                                   "y travel cannot be seen against that. "
                                   "The pulse moves to bar 2, where the "
                                   "aperture holds still; the note keeps its "
                                   "answer in the voice this bar speaks in",
          0.46, dur_ms=150, env=[0, 2, 4], onsets="kick")

pchop(T(on("kick", 61, 5.62)), "bar 1 (r2): THE FAMILY ANNOUNCED - fan -> "
                               "HOURGLASS (geo 176, two triangles tip to "
                               "tip) for an eighth. THE SHRAPNEL",
      "hourglass", 200.0, lane="kick")
size_stab(T(on("kick", 61, 6.63)), "bar 1: aperture 0.38 on the kick", 0.38,
          dur_ms=150, env=[0, 2, 4], onsets="kick")
burst(T(on("snare", 61, 7.95)), "bar 1 BEAT 3: 8 Hz gate stab, 250 ms, on "
                                "the held X", hz=8.0, ms=250)
size_stab(T(on("kick", 61, 11.48)), "bar 1: aperture 0.46", 0.46, dur_ms=150,
          env=[0, 2, 4], onsets="kick")
yflip_cut(T(on("snare", 61, 12.01)), "bar 1 BEAT 4: YFLIP CUT", 1, 190,
          onsets="snare")
uncross(T(on("kick", 61, 13.73)), "bar 1 (r2): the UN-CROSS comes LATE - "
                                  "beat 4.4, after the X has owned three and "
                                  "a half beats (r1 un-crossed at +272 ms). "
                                  "0.40 over 0.7 beat", beats=1.0, span=0.40)
black(T(on("snare", 61, 14.96)), "bar 1: BLACK STAB, 3 frames, on the last "
                                 "16th")
slam_bed(T_D1B, "drop1b", "beat_bloom", "sil", prog="prism_rake",
         pose="auto", pal="jungle")

state(T(tb(62)), "statement bars 2-3: CARRIER A - the fan pair opens to x "
                 "0.28, leaves the top for y 0.70 at the ride aperture 0.35",
      unit="both", pattern="fan", size=RIDE_AP, x=0.28, y=Y_RIDE)
wipe(T(on("snare", 63, 4.05)), "bar 3: WIPE-THROUGH 0.6", beats=1.0, span=0.6)
rest(T(gate_close(64)), "REST: the sub gate closes on beat 4 of bar 3 - the "
                        "beams leave with it", 280.0)
state(T(tb(64)), "statement bars 4-5 (the GATED bar): CARRIER B - THE "
                 "SHRAPNEL carries. HOURGLASS at the flat cap 0.50, top of "
                 "band, x 0.36",
      unit="both", pattern="hourglass", size=TOP_AP, x=0.36, y=Y_TOP)
state(T(tb(66)), "statement bars 6-7: the COLOUR EVENT - the SEG16 GRADIENT "
                 "(CH2 186 over a 0.28 forward flow) on the fan pair at y "
                 "0.70 / 0.35, x 0.42. r2's second new word: a colour BANK, "
                 "not a colour",
      unit="both", pattern="fan", color="seg16", flow=0.28, x=0.42, y=Y_RIDE,
      size=RIDE_AP)
rest(T(gate_close(68)), "REST: the second sub-gate close", 280.0)
state(T(tb(68)), "statement bars 8-9 (the second GATED bar): CARRIER B' - "
                 "DIAMOND (geo 68, a square on its corner) at the cap 0.50, "
                 "top, x 0.30, GREEN again",
      unit="both", pattern="diamond", color="c1", flow=0.0, size=TOP_AP,
      x=0.30, y=Y_TOP)
gesture(T(tb(69)), "bar 9 (r2): CANON - the right head replays the left an "
                   "eighth late for 4 bars. The two-head signature, held "
                   "long enough to read", "canon", offset="1/8", bars=4.0)
state(T(tb(70)), "statement bars 10-11: the fan pair back at x 0.26, CYAN, "
                 "y 0.70 - under the canon", unit="both", pattern="fan",
      color="c2", x=0.26, y=Y_RIDE, size=RIDE_AP)
rest(T(gate_close(72)), "REST: the third sub-gate close into the hero",
     300.0)
state(T(tb(72)), "HERO bars 12-13: the CROSSED X on the WIDE FAN, GREEN, at "
                 "y 0.85 / 0.41 - bigger than drop 1's because the drop is "
                 "brighter", unit="both", pattern="wide_fan", color="c1",
      symmetry="crossed", x=0.25, size=HERO_AP, y=Y_HERO)
burst(T(on("snare", 73, 4.0)), "HERO bar 13: the 8 Hz stab under the X",
      hz=8.0, ms=250)
black(T(tb(65, 14)), "bar 5: a 3-frame black stab on the and-of-4")
bounce(T(tb(62, 8)), "bar 2 (r2): THE PULSE - a FAN BOUNCE, moved off the "
                     "impact bar to the first bar where nothing else is "
                     "ramping. CH14 snaps down on beat 3 and climbs back "
                     "over an eighth in 5 holds, inside the measured "
                     "0.5-2.0 ladder. The beat as VERTICAL motion - r2's "
                     "new word",
       to=0.25, beats=0.75, steps=5)
bounce(T(tb(67, 8)), "bar 7: a PULSE on beat 3 under the gradient - the "
                     "r2 word said again where drop 1 had a solo",
       to=0.25, beats=0.75, steps=5)
bounce(T(tb(71, 6)), "bar 11: a PULSE on the AND-OF-2 (v1.0 put it on beat 4, 27 ms before the sub-gate-close rest: the beams left and the travel was never seen)", to=0.25, beats=0.75,
       steps=5)
state(T(tb(74)), "statement bar 14: released to MIRROR x 0.32 on the fan "
                 "pair for the fill", unit="both", pattern="fan",
      symmetry="mirror", x=0.32, y=Y_RIDE, size=RIDE_AP)
wipe(T(tb(74, 8)), "bar 14: a WIPE-THROUGH 0.5 over a beat before the fill - "
                   "authored after the release, because under CROSSED a "
                   "both-ramp folds to max/min and the heads bounce",
     beats=1.0, span=0.5)
gesture(T(tb(75)), "bar 15 (the FILL): STAIRS 0.08 -> 0.46 over 2 beats",
        "stairs", beats=2.0, steps=8, **{"from": 0.08, "to": 0.46})
black(T(tb(75, 14)), "bar 15: black stab on the last 8th - the drop hands "
                     "over to the deepest hole in the track")
W3 = emit_ride("drop1b", tb(62), T_BRK, sizes=SZ_UP,
               shapes=[(tb(62), tb(64), SH2), (tb(64), tb(66), SH2_TALL),
                       (tb(66), tb(68), SH2), (tb(68), tb(70), SH2_TALL),
                       (tb(70), T_BRK, SH2)],
               size_override=[(tb(64), tb(66), SZ_DN), (tb(68), tb(70), SZ_DN)],
               snare_cycle="cpxpc", bass_cycle="sspx", gate_start=1,
               x_busy=[(on("snare", 63, 4.05), tb(63, 8)),
                       (tb(75), tb(75, 8))],
               gate_busy=[(on("snare", 73, 4.0), on("snare", 73, 4.0) + 0.30)],
               budget=100)
emit_rests("drop1b", tb(62), T_BRK, every_bars=2.0, dur_ms=240,
           avoid=[(gate_close(64) - 0.2, tb(64)), (gate_close(68) - 0.2, tb(68)),
                  (gate_close(72) - 0.2, tb(72))])
drop_bed(62, 14, "depth_wave", "sil", prog="prism_rake",
         leds=("charge", "row_tide", "shockwave", "starfield"))
plan(61, section="DROP 1B (r2)",
     statement="scene CROSSED cyan fans -> WHITE crossed hit -> GREEN at "
               "+100 ms -> THE CROSS IS HELD to beat 4.4",
     ticks="4 aperture stabs, an x punch, and the SHAPE CHOP fan -> "
           "HOURGLASS (the family announced) - all on transcribed kicks and "
           "snares",
     gestures="white_hit, color_snap, FAN BOUNCE (r2's new word), 8 Hz burst "
              "on beat 3, yflip cut on beat 4, LATE un-cross at beat 4.4, "
              "black stab - 15 counted laser events in bar 1 against r1's 13",
     movers="0.04 SILHOUETTE under prism_rake, pose crown",
     bed="void dark -> ceiling white pop + beat_bloom; movers at the "
         "silhouette with the PRISM (the mid heads clamp the prism band in "
         "the fixture, so a program cannot command a banned one)",
     why="Rank 2 escalates by VOCABULARY, not by volume: the held cross, "
         "the fan bounce and the late un-cross are all words r1 did not "
         "spend, and the movers change from OFF to a prism silhouette so "
         "consecutive drops differ - the user's mix, exactly")
for b in range(62, 76):
    plan(b, section="DROP 1B (r2)",
         statement={62: "CARRIER A: fan pair x 0.28, y 0.70",
                    64: "GATED -> CARRIER B: HOURGLASS at the cap 0.50, top",
                    66: "COLOUR EVENT: the SEG16 GRADIENT over a 0.28 flow",
                    68: "GATED -> CARRIER B': DIAMOND, green",
                    70: "fan pair CYAN x 0.26 under the canon",
                    72: "HERO: CROSSED X on the WIDE FAN, y 0.85 / 0.41",
                    74: "MIRROR x 0.32 for the fill"}.get(b, "held"),
         ticks="growl -> aperture stab or a SHAPE CHOP to hourglass/diamond; "
               "crack -> gate chop, x punch or a SNAP to thin_plus",
         gestures={63: "WIPE-THROUGH 0.6 | REST at the gate close",
                   67: "REST at the second gate close",
                   69: "CANON, 4 bars",
                   71: "REST at the third gate close",
                   73: "8 Hz burst under the X",
                   75: "STAIRS + black stab"}.get(b, "-")
                  + " | a rest every 2 bars",
         movers="0.04 silhouette + prism_rake",
         bed="ceiling beats 1/3 on a 3-beat odd cycle, triangle 2/4; the "
             "mover silhouette breathes 0.04 -> 0.01",
         why={64: "the family carries the gated bar again - but a DIFFERENT "
                  "family, so the second drop of the pair is not the first "
                  "one repainted",
              66: "the seg16 gradient is r2's colour word: the bank moves "
                  "and the geometry does not",
              69: "canon for four bars - long enough that the room reads two "
                  "heads answering each other, not one head twice"}.get(b, ""))

# ======================================================================
# BREAKDOWN  bars 76-83  (125.793 - 139.035)   LASERS OFF, then a tunnel
# ======================================================================
# The deepest hole in the track: sub -61.3 dB, air -50.2 dB, the hat lane
# at zero onsets for the first time since bar 3. Four bars of nothing,
# then one cyan TUNNEL breathing under the pad. 0.50 laser events per bar
# against L17's breakdown cap of 1.5.
rest(B(76), "125.7931 (the anchor: THE BREAKDOWN - the hat lane goes to "
               "zero onsets for the first time since bar 3): THE LASERS GO "
               "OUT FOR FOUR BARS. 6.6 seconds of nothing, in the deepest "
               "hole in the track", round(4.0 * BAR * 1000.0, 1))
state(T(tb(80)), "bar 80 (132.414): out of four bars of black, one cyan "
                 "TUNNEL - TWO_LINES (geo 220) at the top of the band, size "
                 "0.20, dead still, unison. A plane, breathing, and nothing "
                 "else in the room",
      unit="both", lit=True, pattern="two_lines", color="cyan", size=0.24,
      x=0.5, y=Y_TOP, flow=0.0, symmetry="unison", palette="frost")
lstep(T(tb(81)), "the tunnel breathes 0.20 -> 0.34 over two bars (size over "
                 "BARS, not beats - the direction's own words)",
      "size", 0.34, 3310, env=[10, 100, 22])
gesture(T(tb(82)), "the tunnel tilts: a SLOW ANGLE SWEEP to 0.35 over a bar "
                   "(0.97 half-turns per 90-BPM bar, the slow end of the "
                   "measured smooth band)", "angle_sweep", bars=1.0, to=0.35)
lstep(T(tb(83, 8)), "the tunnel contracts to 0.16 as the riser starts "
                    "(136.620 -> 140.235, the ONE uplift in the track, and "
                    "it leads to the melodic return, not to a drop)",
      "size", 0.22, 1300, env=[6, 36, 12])
dim_state(B(76), "movers", 0.03, "breakdown: the movers all but vanish")
dim_state(B(76), "ceiling", 0.06, "breakdown: ceiling 0.06")
dim_state(B(76), "triangle", 0.05, "breakdown: triangle 0.05")
cue(B(76), "bed: movers breakdown_drift", "movers", "program",
    {"name": "breakdown_drift"})
cue(B(76), "bed: movers pose sky - a silhouette behind the booth",
    "movers", "pose", {"name": "sky"})
cue(B(76), "bed: ceiling embers", "ceiling", "program", {"name": "embers"})
cue(B(76), "bed hue voltage under the cyan tunnel", "look", "palette",
    {"name": "voltage"})
pattern(B(76), "bed: the movers breathe 0.02 -> 0.09 over 2 bars through the "
               "hole", "movers", 2, 4,
        {"dim": {"base": 0.02, "hit": 0.09,
                 "steps": bars_str("x-------6-------", "4-------_.......")}})
pattern(B(76), "bed: the ceiling breathes with them", "ceiling", 2, 4,
        {"dim": {"base": 0.03, "hit": 0.12,
                 "steps": bars_str("x-------_.......", "5-------_.......")}})
pattern(B(82), "bed: the riser (136.620 - 140.235, +32.1 dB in 8-16 kHz) - "
               "the ceiling and triangle rise WITH it, the lasers do not",
        "triangle", 2, 1,
        {"dim": {"base": 0.04, "hit": 0.22,
                 "steps": bars_str("3-------6-------", "8-------x-------")}})
for b in range(76, 84):
    plan(b, section="breakdown",
         statement={76: "LASERS OUT for four bars",
                    80: "132.414: one cyan TUNNEL (two_lines), 0.20, unison, "
                        "still", 81: "breathes 0.20 -> 0.34 over 2 bars",
                    83: "contracts to 0.16 as the riser starts"}.get(b, "held"),
         ticks="-",
         gestures={82: "SLOW ANGLE SWEEP to 0.35 over a bar"}.get(b, "-"),
         movers="0.03 + breakdown_drift, pose sky",
         bed="ceiling embers at 0.06; triangle rises WITH the riser (the "
             "lasers deliberately do not)",
         why="0.50 laser events per bar against L17's cap of 1.5, and four "
             "whole bars of black. This is the longest rest in the show and "
             "it is what buys DROP 2 its size 60 seconds later")

# ======================================================================
# MELODIC RETURN  bars 84-91  (139.035 - 152.276)   ambient
# ======================================================================
# The head of the 84-bar mirror: bars 85-168 are a re-render of bars 1-84,
# so this is the intro playing again over a lead - and the ONE uplift
# riser in the whole track leads into it. The show does NOT repeat its
# intro: where the intro was a still blue plane, this is a seg32 GRADIENT
# tunnel that flows.
state(B(84), "139.0345 (the anchor: THE MELODIC RETURN and the head of "
                "the 84-bar mirror, +36.7 dB in 20-150 Hz out of the "
                "deepest hole in the track): the tunnel opens into a SEG32 "
                "GRADIENT (CH2 232) over a 0.22 forward flow, size 0.30, "
                "unison, at the top of the band. The music is repeating "
                "itself; the show is not - the intro was a still blue "
                "plane, this is a river",
      unit="both", lit=True, pattern="two_lines", color="seg32", flow=0.22,
      size=0.30, x=0.5, y=Y_TOP, symmetry="unison", palette="steel")
lstep(T(tb(86)), "the gradient breathes 0.30 -> 0.46 and back over SIX bars "
                 "- 1 s of attack, 1.5 s at the top and a 7.4 s fall, the "
                 "slowest envelope in the show. v1.0 spent this breath over "
                 "two bars and then held the picture byte-identical for "
                 "4.95 s (bars 88-91); one event now moves CH8 continuously "
                 "from bar 86 to the ring at bar 92, and the section still "
                 "carries three laser events in eight bars",
      "size", 0.46, 9931, env=[40, 60, 297])
gesture(T(tb(88)), "a SLOW ANGLE SWEEP to 0.55 over one bar - the river "
                   "tilts", "angle_sweep", bars=1.0, to=0.55)
# (three laser events in eight bars = 0.375/bar against L4's ambient cap of
# 0.50: one statement, one six-bar breath and one tilt, nothing on a beat)
calm_bed(84, 8, "auto", "drift", "starfield", mover=(0.04, 0.10),
         ceil=(0.05, 0.18), tri=(0.04, 0.14), pal="ocean")
for b in range(84, 92):
    plan(b, section="melodic return",
         statement={84: "139.0345: SEG32 GRADIENT tunnel, 0.30, unison, "
                    "flow 0.22", 86: "breathes 0.30 -> 0.46 and back over "
                                      "SIX bars - CH8 never stops moving",
                    90: "still falling, ~0.34"}.get(b, "held"),
         ticks="-", gestures={88: "SLOW ANGLE SWEEP to 0.55"}.get(b, "-"),
         movers="0.10 bed, drift, pose auto",
         bed="movers/ceiling breathe over 2 bars; triangle marks the cycle",
         why="0.38 laser events per bar against L17's ambient cap of 1.0. "
             "The music has 14 onsets per bar here and the show answers "
             "three of them in eight bars - that is the direction")

# ======================================================================
# MELODIC / LEAD  bars 92-98  (152.276 - 163.862)   verse
# ======================================================================
state(T(tb(92)), "bar 92 (152.276): the river becomes a RING - ellipse (geo "
                 "0) at the flat cap 0.50 at the top, still unison, still "
                 "seg32. One picture, one bank, and the lead walks under it",
      unit="both", pattern="ellipse", size=0.44, x=0.5, y=Y_TOP)
LEAD_ANS = [(92, 3.06, 0.36), (93, 6.06, 0.48), (94, 3.05, 0.34),
            (95, 9.05, 0.46), (96, 6.09, 0.32), (97, 12.06, 0.44),
            (98, 3.05, 0.30)]
for _i, (b, slot, sz) in enumerate(LEAD_ANS):
    _n = tb(LEAD_ANS[_i + 1][0], LEAD_ANS[_i + 1][1]) if _i + 1 < len(LEAD_ANS) else None
    calm_breath(b, slot, sz, "lead", "melodic (one lead note per bar)", frac=0.8, env=(6, 36, 12), nxt=_n)
gesture(T(tb(94)), "a slow ANGLE SWEEP to 0.20 over a bar", "angle_sweep",
        bars=1.0, to=0.20)
gesture(T(tb(97)), "and one back to 0.60", "angle_sweep", bars=1.0, to=0.60)
state(T(tb(96)), "bar 96 (158.897): the ring goes CYAN (a fixed colour after "
                 "12 bars of gradient - the colour event of the section) and "
                 "opens to x 0.38 under MIRROR",
      unit="both", color="cyan", flow=0.0, x=0.38, symmetry="mirror")
calm_bed(92, 6, "auto", "line_wave", "beat_bloom", mover=(0.05, 0.10),
         ceil=(0.06, 0.20), tri=(0.05, 0.16), pal="aurora")
for b in range(92, 99):
    plan(b, section="melodic / lead",
         statement={92: "152.276: the RING (ellipse) at 0.44, unison, seg32",
                    96: "158.897: CYAN, mirror, x 0.38"}.get(b, "held"),
         ticks="ONE lead note per bar -> a size breath over 0.8 bar",
         gestures={94: "ANGLE SWEEP to 0.20", 97: "ANGLE SWEEP to 0.60"}
         .get(b, "-"),
         movers="0.10 bed, line_wave",
         bed="movers/ceiling breathe; triangle on the 2-bar cycle",
         why="1.3 laser events per bar against L17's calm cap of 3.0 - the "
             "lead is playing nine notes a bar and the lasers answer one")

# ======================================================================
# LIFT  bar 99  (163.862 - 165.517)   the 1-bar anticipation
# ======================================================================
state(T(tb(99)), "163.862 - THE LIFT (the mirror of bar 16): the ring "
                 "collapses to a converged fan pair, BLUE, size 0.30, low "
                 "at y 0.60, x 0.44 - one bar of anticipation and the only "
                 "white outside a slam",
      unit="both", pattern="fan", color="blue", size=0.30, x=0.44, y=Y_FLAT,
      symmetry="mirror")
for k, (slot, u) in enumerate([(0.01, "L"), (6.02, "R"), (9.97, "L"),
                               (13.98, "R")]):
    chop(T(on("snare", 99, slot)), "LIFT: gate chop on the snare at slot "
                                   "%.2f (head %s)" % (slot, u), unit=u,
         onsets="snare")
size_stab(T(on("kick", 99, 12.13)), "LIFT: the pair contracts to 0.20 on the "
                                    "kick", 0.20, dur_ms=300, env=[0, 3, 8],
          onsets="kick")
pattern(B(99), "bed: the lift - the ceiling steps up once", "ceiling", 1, 1,
        {"dim": {"base": 0.08, "hit": 0.24,
                 "steps": bars_str("x---6---x---_...")}})
plan(99, section="lift",
     statement="163.862: converged BLUE fan pair, 0.30, low",
     ticks="4 gate chops on the transcribed snares + one contraction",
     gestures="-", movers="0.10",
     bed="ceiling steps up once",
     why="A 1-bar build is all approach, so it is allowed to accelerate - "
         "and one bar of blue stutter is exactly how much lift this "
         "one-bar figure asks for")

# ======================================================================
# GROOVE B  bars 100-106  (165.517 - 177.103)   DEPTH, not width
# ======================================================================
state(T(tb(100)), "165.517: groove B is the 84-bar MIRROR of groove A and "
                  "the show answers it with the opposite idea - where "
                  "groove A was WIDTH (one wide plane), this is DEPTH: TWO "
                  "WIDE RECTANGLES (geo 208, stacked vertically) in BLUE at "
                  "the flat cap 0.50 at the top, x 0.34",
      unit="both", pattern="two_wide_rectangles", color="blue", size=0.46,
      x=0.34, y=Y_TOP, flow=0.0, symmetry="mirror", palette="frost")
GROOVE_C = [(100, 7.41, 0.36), (101, 4.79, 0.48), (102, 11.02, 0.34),
            (103, 6.00, 0.46), (104, 9.00, 0.32), (105, 14.14, 0.44),
            (106, 2.00, 0.30)]
for _i, (b, slot, sz) in enumerate(GROOVE_C):
    _n = tb(GROOVE_C[_i + 1][0], GROOVE_C[_i + 1][1]) if _i + 1 < len(GROOVE_C) else None
    calm_breath(b, slot, sz, "kick", "groove B", frac=0.85, env=(6, 38, 12), nxt=_n)
gesture(T(tb(102)), "groove B bar 3: a SLOW ANGLE SWEEP to 0.50 over a bar - "
                    "the two planes tilt together", "angle_sweep", bars=1.0,
        to=0.50)
gesture(T(tb(105)), "groove B bar 6: and back to 0.10", "angle_sweep",
        bars=1.0, to=0.10)
wipe(T(tb(106)), "groove B bar 7: one wipe-through, 0.45 over 2 beats, into "
                 "the second kill bar", beats=2.0, span=0.45)
groove_bed(100, 7, prog="pod_work", led="row_tide", pal="ultra")
for b in range(100, 107):
    plan(b, section="groove B",
         statement={100: "165.517: TWO WIDE RECTANGLES (depth), BLUE, 0.46, "
                    "x 0.34"}.get(b, "held"),
         ticks="one kick per bar -> a size breath",
         gestures={102: "ANGLE SWEEP to 0.50", 105: "ANGLE SWEEP to 0.10",
                   106: "WIPE-THROUGH 0.45"}.get(b, "-"),
         movers="0.10 bed, pod_work",
         bed="movers dip chase, ceiling row_tide, triangle heartbeat",
         why="The music is bit-for-bit the groove from 139 seconds ago. The "
             "show is not: groove A was one wide plane breathing, this is "
             "two stacked planes tilting. 1.4 laser ev/bar either way")

# ======================================================================
# KILL BAR 2  bar 107  (177.103 - 178.759)   LASERS OUT
# ======================================================================
rest(T(tb(107)), "KILL BAR 2 (the anchor at 177.1143): the same one-bar sub "
                 "hole and the track's SECOND and last vocal shout - THE "
                 "LASERS GO OUT AGAIN. The same hole, the same answer: the "
                 "show keeps its word",
     round(BAR * 1000.0, 1))
accent(T(on("vocal", 107, 0.87)), "KILL BAR 2: the ceiling answers the "
                                  "second shout alone", "white_pop",
       ["ceiling"], 300)
dim_state(T(tb(107)), "movers", 0.03, "KILL BAR 2: movers to a silhouette")
dim_state(T(tb(108)), "movers", MOVER_BED, "the movers come back with the sub")
plan(107, section="kill bar 2", statement="LASERS OUT for the whole bar",
     ticks="-", gestures="the rest IS the gesture", movers="0.03",
     bed="the ceiling white-pops on the transcribed shout",
     why="Second full bar of darkness. Two kill bars, two holes, and the "
         "room learns that a hole in this track means a hole in the light")

# ======================================================================
# GROOVE B'  bars 108-114  (178.759 - 190.345)   the seg32 river
# ======================================================================
state(T(tb(108)), "178.759: the stacked planes become a DASHED ELLIPSE (geo "
                  "8) carrying the SEG32 river (CH2 232 over a 0.26 forward "
                  "flow) at the cap 0.50, x 0.30. Groove A' was seg16 and a "
                  "segmented circle; this is seg32 and a dashed one - the "
                  "same idea, one step finer",
      unit="both", lit=True, pattern="dashed_elipse", color="seg32",
      flow=0.26, size=0.44, x=0.30, y=Y_TOP)
GROOVE_D = [(108, 7.94, 0.36), (109, 3.92, 0.48), (110, 11.94, 0.34),
            (111, 5.98, 0.46), (112, 10.19, 0.32), (113, 3.98, 0.44),
            (114, 8.26, 0.30)]
for _i, (b, slot, sz) in enumerate(GROOVE_D):
    _n = tb(GROOVE_D[_i + 1][0], GROOVE_D[_i + 1][1]) if _i + 1 < len(GROOVE_D) else None
    calm_breath(b, slot, sz, "kick", "groove B'", frac=0.85, env=(6, 38, 12), nxt=_n)
gesture(T(tb(110)), "groove B' bar 3: SLOW ANGLE SWEEP to 0.40 over a bar",
        "angle_sweep", bars=1.0, to=0.40)
state(T(tb(112)), "bar 112 (185.379): the river narrows to x 0.40 and the "
                  "flow slows to 0.14 - the last calm statement before the "
                  "second half of the show goes loud",
      unit="both", x=0.40, flow=0.14)
gesture(T(tb(113)), "groove B' bar 6: a last tilt to 0.05", "angle_sweep",
        bars=1.0, to=0.05)
groove_bed(108, 7, prog="line_wave", led="depth_wave", pal="ocean")
for b in range(108, 115):
    plan(b, section="groove B'",
         statement={108: "178.759: DASHED ELLIPSE + the SEG32 river, 0.44",
                    112: "narrows to x 0.40, flow 0.14"}.get(b, "held"),
         ticks="one kick per bar -> a size breath",
         gestures={110: "ANGLE SWEEP to 0.40", 113: "ANGLE SWEEP to 0.05"}
         .get(b, "-"),
         movers="0.10 bed, line_wave",
         bed="movers dip chase, ceiling depth_wave, triangle heartbeat",
         why="The kick density doubles again and the laser rate does not. "
             "Nine bars of the loudest half of this track are about to "
             "arrive and the room has been quiet for a minute")

# ======================================================================
# VOID BAR 2  bar 115  (190.345 - 192.000)   LASERS OUT
# ======================================================================
rest(T(tb(115)), "VOID BAR 2: the second 1-bar TOTAL sub kill - LASERS OUT",
     round((tb(116) - 0.020 - tb(115)) * 1000.0, 1))
dim_state(T(tb(115)), "movers", 0.02, "VOID BAR 2: the movers all but vanish")
dim_state(T(tb(115)), "ceiling", 0.06, "VOID BAR 2: ceiling 0.06")
dim_state(T(tb(115)), "triangle", 0.04, "VOID BAR 2: triangle 0.04")
plan(115, section="void bar 2", statement="LASERS OUT", ticks="-",
     gestures="-", movers="0.02",
     bed="ceiling 0.06, triangle 0.04 - the whole room goes quiet",
     why="The last full bar of darkness before the loud half. Everything "
         "after this is either a build or a drop")

# ======================================================================
# BUILD 2  bars 116-119  (192.000 - 198.621)   it descends too
# ======================================================================
# The 4-bar build is one of only TWO blocks in the whole track that do NOT
# mirror bars 1-84 (waveform correlation 0.224 against 0.60-0.87
# everywhere else), so it gets its own architecture: where build 1 was
# polygons tightening, this is ARCHES closing.
state(T(tb(116)), "192.008 (the anchor: build 2's entry, the mirror of "
                  "52.966 - and one of only TWO blocks in the track that "
                  "genuinely differ from their mirror): a DOUBLE ARCH (geo "
                  "108) at the flat cap 0.50, BLUE, mirror x 0.28. Build 1 "
                  "was polygons tightening; this is arches closing",
      unit="both", lit=True, pattern="double_arch", color="c1", size=0.50,
      x=0.28, y=Y_TOP, flow=0.0, palette="frost")
dim_state(T(tb(116)), "ceiling", 0.14, "build 2: ceiling back to 0.14")
dim_state(T(tb(116)), "triangle", 0.12, "build 2: triangle 0.12")
dim_state(T(tb(116)), "movers", 0.08, "build 2: movers 0.08 and falling")
size_stab(T(on("kick", 116, 8.09)), "build 2 bar 1: the arches CONTRACT to "
                                    "0.40 on the kick", 0.40, dur_ms=1300,
          env=[4, 36, 12], onsets="kick")
lstep(T(tb(116, 13)), "build 2 bar 1: an x nudge, 0.28 -> 0.36", "x", 0.36,
      380)
size_stab(T(on("snare", 117, 4.1)), "build 2 bar 2: ... to 0.32 on the snare",
          0.32, dur_ms=1100, env=[4, 30, 10], onsets="snare")
state(T(tb(118)), "build 2 bar 3 (195.310): ONE ARCH (geo 100) - half the "
                  "picture, same class so it happens in the light. x 0.40, "
                  "size 0.30", unit="both", pattern="arch", size=0.30, x=0.40)
for k, (slot, sz) in enumerate([(3.97, 0.28), (6.02, 0.26), (8.21, 0.23),
                                (12.13, 0.21)]):
    size_stab(T(on("snare", 118, slot)), "build 2 bar 3 step %d: the arch "
                                         "steps DOWN to %.2f on the snare"
              % (k + 1, sz), sz, dur_ms=330, env=[0, 3, 9], onsets="snare")
lstep(T(tb(118, 9)), "build 2 bar 3: the pair converges to x 0.45", "x", 0.45,
      280)
lstep(T(tb(118, 14)), "build 2 bar 3: ... and to 0.48", "x", 0.48, 280)
state(T(tb(119)), "build 2 bar 4 (196.966): a HALF ARCH (geo 168) at 0.18 - "
                  "one leg of a curve, the smallest thing left",
      unit="both", pattern="half_arch", size=0.22, x=0.48)
burst(T(tb(119, 0)), "build 2 bar 4: 8 Hz gate burst, 250 ms", hz=8.0, ms=250)
for k, slot in enumerate([3, 6, 9, 11, 12]):
    chop(T(tb(119, slot)), "build 2 bar 4: gate chop on 16th %d - the "
                           "stutter accelerates into the starve" % slot,
         unit="L" if k % 2 == 0 else "R")
size_stab(T(on("kick", 119, 3.93)), "build 2 bar 4: contract to 0.20 - the "
                                    "smallest legal picture in the show",
          0.20, dur_ms=280, env=[0, 2, 8], onsets="kick")
black(T(tb(119, 14)), "build 2 bar 4: a 3-frame black stab on the and-of-4 "
                      "- a 16th earlier than build 1's, because the starve "
                      "bar's first chop lands on the next bar line and the "
                      "fixture refuses two CH1 pulses inside 100 ms")
pattern(B(116), "bed: build 2 - the movers fall 0.08 -> 0.02 over 4 bars",
        "movers", 4, 1,
        {"dim": {"base": 0.02, "hit": 0.08,
                 "steps": bars_str("x---------------", "7---------------",
                                   "4---------------", "2---------------")}})
pattern(B(116), "bed: the ceiling steps down with the filter", "ceiling", 4, 1,
        {"dim": {"base": 0.04, "hit": 0.14,
                 "steps": bars_str("x---------------", "8---------------",
                                   "5---------------", "3---------------")}})
for b in range(116, 120):
    plan(b, section="build 2 (descending)",
         statement={116: "192.008: DOUBLE ARCH at 0.50, BLUE, x 0.28",
                    118: "ARCH at 0.30, x 0.40",
                    119: "HALF ARCH at 0.22, x 0.48"}.get(b, "held"),
         ticks={116: "1 contraction + 1 x nudge", 117: "1 contraction",
                118: "4 snare-stepped contractions + 2 x converges",
                119: "8 Hz burst, 5 gate chops, 1 contraction, black stab"}
         .get(b),
         gestures={119: "strobe_burst, black_stab"}.get(b, "-"),
         movers="0.08 -> 0.02",
         bed="movers and ceiling step down with the filter",
         why="The other build in the track, and the other architecture: "
             "double arch -> arch -> half arch, 0.50 -> 0.14. 1.5 laser "
             "ev/bar in the body, and the approach accelerates by SHRINKING")

# ======================================================================
# STARVE 2  bar 120  (198.621 - 200.276)   + the r3 PRE-HIT FLASH
# ======================================================================
V2 = T_D2 - 1.5 * BEAT
state(T(198.6207), "198.6207 (the anchor, and the DROP-2 PROXY - the slam "
                   "itself fails the room on ALL FOUR realisations): TWO "
                   "DASHES (edge 32) at 0.28, CYAN this time (starve 1 was "
                   "white, so the pre-hit flash has a byte to move), low at "
                   "y 0.60, x 0.42",
      unit="both", pattern="two_dashes_on_the_same_level", color="cyan",
      size=0.28, x=0.42, y=Y_FLAT)
for k, slot in enumerate([0, 2, 4, 6, 8]):
    chop(T(tb(120, slot)), "STARVE 2: gate chop on 16th %d - the low end is "
                           "at -75.9 dBFS and the top keeps chopping" % slot,
         unit="L" if k % 2 == 0 else "R")
lstep(T(tb(120, 11)), "STARVE 2: the dashes pull in to x 0.47", "x", 0.47,
      260)
lstep(T(V2 - 0.050), "r3 RESERVED WORD - the PRE-HIT FLASH: 2 frames of "
                     "WHITE on the last 16th before the void, then black. "
                     "Rank 3 and above only", "color", "white", 50.0)
rest(T(V2), "THE VOID: both heads out for 1.5 beats (621 ms), ending EXACTLY "
            "AT the slam", round((T_D2 - V2) * 1000.0, 1))
void_bed(V2, T_D2, "drop2")
plan(120, section="starve 2",
     statement="198.6207: TWO DASHES, CYAN, 0.28, low, x 0.42",
     ticks="5 gate chops on 16ths + one x converge",
     gestures="the r3 PRE-HIT FLASH (2 frames white) then THE VOID 199.655 "
              "-> 200.276, ending AT the slam",
     bed="all three surfaces dark as STATE; blackout released 110 ms early",
     why="The same low-end void as the first starve - because it is the "
         "same music - with the rank-3 word added: a two-frame white flash "
         "on the last 16th, which drop 1 never got")


def onx(lane, bar, slot, tol=0.075):
    """`on()` that falls back to the grid slot when the lane has no onset
    inside the tolerance - used for STATEMENT-level words (a wipe, a
    carrier change), never for a tick."""
    want = tb(bar, slot)
    best = min(DET[lane]["t"], key=lambda t: abs(t - want))
    return round(float(best), 4) if abs(best - want) <= tol else round(want, 4)


# ======================================================================
# DROP 2  bars 121-135  rank 3   palette inferno (yellow / red)
# family THE VERTEX FIELD   MOVERS: OFF
# ======================================================================
# The 84-bar mirror of DROP 1 - the same audio, bar for bar - and the
# place where this show earns its keep. Nothing about it looks like DROP
# 1: a new family (corner POINTS instead of dashed rings), a new palette
# (yellow/red instead of red/pink), the pulse on four consecutive beats,
# a slow angle sweep inside a drop, and a second internal re-entry with
# its own void. The music repeats; the show escalates.
SH3 = {"bass": ["pentagon_vertices", "hexagon_vertices"],
       "snare": "square_vertices"}
SH3_TALL = {"bass": ["octagon_vertices", "fan"], "snare": "square_vertices"}
state(T(T_D2 - B16), "DROP 2 scene, behind the void: CROSSED fan pair, RED, "
                     "size 0.62, top of band",
      unit="both", lit=True, pattern="fan", color="c2", size=0.62, x=0.25,
      y=Y_TOP, wave=0.0, flow=0.0, symmetry="crossed",
      palette="inferno")
gesture(T(T_D2), "IMPACT DROP 2 (200.2758 - EXACTLY 84 bars after DROP 1, "
                 "139.0344 s measured against 139.034483 s of grid: 0.1 ms "
                 "of slip over 336 beats): WHITE crossed hit, 4 LIT frames, "
                 "size 1.0", "white_hit", frames=4, crossed=True, size=1.0)
gesture(T(on("lead", 121, 1.23)), "+127 ms: COLOUR SNAP - YELLOW, landed "
                                  "on the lead note at slot 1.2 rather than "
                                  "on a bare +100 ms (drop 1 was red; this "
                                  "is the same music and it is not the same "
                                  "colour)", "color_snap", color="c1",
        frames=2)
state(T(T_D2 + 0.100), "... size to the flat cap 0.50, the cross HELD",
      unit="both", color="c1", size=TOP_AP)
size_stab(T(on("lead", 121, 1.23)), "bar 1: aperture stab 0.44 under the "
                                    "held X, on the lead note at slot 1.2 - "
                                    "the only voice in this bar before the "
                                    "beat-3 crack", 0.44, dur_ms=180,
          env=[0, 2, 5], onsets="lead")

size_stab(T(on("lead", 121, 4.03)), "bar 1 BEAT 2: APERTURE STAB 0.54 on "
                                    "the lead note - r3's impact bar keeps "
                                    "its answer, and the y pulse that used "
                                    "to sit here (buried under a 0.44 stab "
                                    "110 ms earlier) moves to bar 7, where "
                                    "nothing is pumping the aperture",
          0.54, dur_ms=150, env=[0, 2, 4], onsets="lead")
lstep(T(tb(121, 6)), "bar 1: X PUNCH under the held cross", "x", 0.60, 110)
pchop(T(on("snare", 121, 7.96)), "bar 1 (r3): THE FAMILY ANNOUNCED - fan -> "
                                 "PENTAGON VERTICES (dots 232, five corner "
                                 "points) on the beat-3 snare for an eighth. "
                                 "THE VERTEX FIELD: points, where drop 1 was "
                                 "dashed rings", "pentagon_vertices", 200.0,
      lane="snare")
chop(T(on("lead", 121, 4.03)), "bar 1: gate chop on the left head, on the "
                               "same instant as the pulse (the beat is one "
                               "word said on two channels, not two events "
                               "the eye has to separate)", unit="L")
burst(T(tb(121, 9)), "bar 1: 8 Hz gate stab, 250 ms, over the held X",
      hz=8.0, ms=250)
size_stab(T(on("lead", 121, 12.06)), "bar 1 BEAT 4: aperture 0.48 on the "
                                     "lead note at slot 12.1", 0.48,
          dur_ms=170, env=[0, 2, 5], onsets="lead")
yflip_cut(T(tb(121, 13.5)), "bar 1: YFLIP CUT, a 32nd off the beat", 1, 180)
uncross(T(tb(121, 14.5)), "bar 1 (r3): the UN-CROSS at beat 4.6 - later than "
                          "r2's 4.4 and far later than r1's +272 ms. 0.42 "
                          "over 0.7 beat", beats=1.0, span=0.42)
black(T(on("kick", 121, 15.28)), "bar 1: BLACK STAB, 3 frames, on the "
                                 "transcribed kick at slot 15.3")
slam_bed(T_D2, "drop2", "charge", "off", pal="ember")

state(T(tb(122)), "statement bars 2-3: CARRIER A - the fan pair opens to x "
                  "0.24 at y 0.70 / 0.35", unit="both", pattern="fan",
      size=RIDE_AP, x=0.24, y=Y_RIDE)
wipe(T(onx("snare", 123, 4.0)), "bar 3: WIPE-THROUGH 0.6", beats=1.0, span=0.6)
rest(T(gate_close(124)), "REST: the sub gate closes on beat 4 of bar 3",
     300.0)
state(T(tb(124)), "statement bars 4-5 (the GATED bar): CARRIER B - THE "
                  "VERTEX FIELD carries. PENTAGON VERTICES at the flat cap "
                  "0.50, top of band, x 0.36 - five points where drop 1 had "
                  "a ring of dashes",
      unit="both", pattern="pentagon_vertices", size=TOP_AP, x=0.36, y=Y_TOP)
yflip_cut(T(onx("snare", 125, 4.0)), "bar 5: the points flip on the snare",
          1, 240, onsets="snare")
state(T(tb(126)), "statement bars 6-7: the COLOUR EVENT - RED - back on the "
                  "fan pair at y 0.70 / 0.35, opened to x 0.42",
      unit="both", pattern="fan", color="c2", x=0.42, y=Y_RIDE, size=RIDE_AP)
bounce4(T(tb(126)), "bar 6 (r3): THE PULSE ON FOUR CONSECUTIVE BEATS - "
                    "fan_bounce_x4, 12 bytes per bounce at 1.45 bytes/frame. "
                    "Four counted events from one cue, and the r3 word drop "
                    "1B only got once", to=0.20, beats=0.75, steps=5)
rest(T(gate_close(128)), "REST: the second sub-gate close", 280.0)
state(T(tb(128)), "statement bars 8-9 (the second GATED bar): CARRIER B' - "
                  "HEXAGON VERTICES (dots 240), six points, at the cap 0.50, "
                  "top, x 0.30",
      unit="both", pattern="hexagon_vertices", size=TOP_AP, x=0.30,
      y=Y_TOP)
RE2 = tb(130)
rest(T(RE2 - 0.310), "r3 RESERVED WORD - the SECOND INTERNAL RE-ENTRY: 310 "
                     "ms of black ending AT the re-hit (its own void, as the "
                     "brief asks)", 310.0)
gesture(T(RE2), "the RE-HIT at bar 10: size 0.66 and COLOURED, not white - "
                "the second hit must not out-shout the first",
        "rehit", size=0.66, color="c2", frames=4)
state(T(RE2 + 0.100), "... and the picture re-bases: OCTAGON VERTICES (dots "
                      "252, eight points - the family's third and widest "
                      "word) at the cap 0.50, x 0.34",
      unit="both", pattern="octagon_vertices", size=TOP_AP, x=0.34, y=Y_TOP)
rest(T(gate_close(132)), "REST: the third sub-gate close into the hero",
     300.0)
state(T(tb(132)), "HERO bars 12-13: the CROSSED X on the WIDE FAN, YELLOW, "
                  "at y 0.85 / 0.41", unit="both", pattern="wide_fan",
      color="c1", symmetry="crossed", x=0.25, size=HERO_AP, y=Y_HERO)
gesture(T(tb(133)), "HERO bar 13 (r3): a SLOW ANGLE SWEEP INSIDE A DROP - "
                    "the crossed X tilts to 0.45 over one bar (0.97 "
                    "half-turns per 90-BPM bar). Sized at the worst-dev cap "
                    "0.41, so the aperture does not pump while it turns",
        "angle_sweep", bars=1.0, to=0.45)
state(T(tb(134)), "statement bar 14: released to MIRROR x 0.32, angle back "
                  "to 0, fan pair at y 0.70 / 0.35", unit="both",
      pattern="fan", symmetry="mirror", x=0.32, y=Y_RIDE, size=RIDE_AP)
gesture(T(tb(135, 1)), "bar 15 (the FILL): STAIRS 0.46 -> 0.06 over 2 "
                       "beats, entering a 16th late - the reverse of drop "
                       "1's fill", "stairs", beats=2.0, steps=8,
        **{"from": 0.46, "to": 0.06})
bounce(T(tb(123, 8)), "bar 3: a single PULSE on beat 3 - the r3 bounce, once "
                      "on its own before the four-in-a-row - and 1 byte "
                      "shallower than the train, so r3's two depths are two "
                      "words", to=0.24, beats=0.75, steps=5)
yflip_cut(T(tb(125, 10)), "bar 5: a YFLIP CUT on the and-of-3", 1, 170)
size_stab(T(tb(128, 6)), "bar 8: an aperture stab on the and-of-2 of the "
                         "gated bar", 0.30, dur_ms=150, env=[0, 2, 4])
gesture(T(tb(127, 2)), "bar 7: STAIRS 0.42 -> 0.08 over 2 beats under the "
                       "gradient, entering on the second 16th (the "
                       "turnarounds of this drop are not downbeats)",
        "stairs", beats=2.0, steps=8, **{"from": 0.42, "to": 0.08})
black(T(tb(131, 5)), "bar 11: a 3-frame black stab on the and-of-1 - off "
                     "the gate-close rest that already darkens the and-of-4")
yflip_cut(T(tb(129, 6)), "bar 9: a YFLIP CUT on the and-of-2", 1, 170)
lstep(T(tb(133, 6)), "bar 13: an X PUNCH on the and-of-2 under the tilting X",
      "x", 0.62, 100)
size_stab(T(tb(134, 10)), "bar 14: an aperture stab on the and-of-3", 0.30,
          dur_ms=150, env=[0, 2, 4])
# P1-3: DROP 2 carried five of the critic's eleven frozen-LIT holds and
# was, on the wire, the LEAST active drop in the show (P1-2). Each hole over
# the 0.4138 s cap is now a REST in the music's own silence - the show's best
# small idea, spent where the picture used to freeze instead.
for _t, _d, _w in ((203.060, 230.0, "bar 122.7, 0.550 s frozen on a fan"),
                   (206.320, 230.0, "bar 124.7, 0.725 s frozen on the "
                                    "pentagon - the longest lit freeze in "
                                    "the show")):
    rest(T(_t), "REST drop2 (%s): both heads out %.0f ms in the drum lanes' "
                "own silence - v1.0 held the picture LIT and still here, and "
                "a freeze does not read where a hole does" % (_w, _d), _d)
# The other two DROP 2 holes get a BREATH rather than a hole: four rests
# here would put the drop at 16.4 % laser-dark against L8's 15 % cap, and a
# drop that is a fifth dark is not the punctuation the law is protecting.
# The aperture opens and closes across the gap instead - the calm half's own
# device, spent for half a second inside the loudest bar of the show.
for _t, _v, _w in ((219.560, 0.55, "bar 132.6, 0.450 s frozen on a wide fan"),
                   (223.010, 0.50, "bar 134.7, 0.475 s frozen on a fan")):
    size_stab(T(_t), "BREATH drop2 (%s): the aperture opens to %.2f and "
                     "closes again across the drum lanes' own silence - v1.0 "
                     "held the picture LIT and dead still here" % (_w, _v),
              _v, dur_ms=360.0, env=[6, 3, 5])
W4 = emit_ride("drop2", tb(122), T_RIDE2, sizes=SZ_UP,
               shapes=[(tb(122), tb(124), SH3), (tb(124), tb(126), SH3_TALL),
                       (tb(126), tb(128), SH3), (tb(128), tb(130), SH3_TALL),
                       (tb(130), tb(132), SH3_TALL), (tb(132), T_RIDE2, SH3)],
               size_override=[(tb(124), tb(126), SZ_DN),
                              (tb(128), tb(132), SZ_DN)],
               snare_cycle="pcxcc", bass_cycle="sppss", gate_start=1,
               x_busy=[(onx("snare", 123, 4.0), tb(123, 8)),
                       (tb(135), tb(135, 8))],
               pat_busy=[(RE2 - 0.4, RE2 + 0.3)])
emit_rests("drop2", tb(122), T_RIDE2, every_bars=2.0, dur_ms=240,
           avoid=[(gate_close(124) - 0.2, tb(124)),
                  (gate_close(128) - 0.2, tb(128)),
                  (gate_close(132) - 0.2, tb(132)), (RE2 - 0.5, RE2 + 0.3)])
drop_bed(122, 14, "shockwave", "off", prog="ballyhoo",
         leds=("beat_bloom", "starfield", "row_tide", "charge"))
plan(121, section="DROP 2 (r3)",
     statement="scene CROSSED red fans -> WHITE crossed hit -> YELLOW at "
               "+100 ms -> the cross HELD to beat 4.5",
     ticks="two aperture stabs before the bass, a gate chop, two x punches, "
           "the SHAPE CHOP fan -> PENTAGON VERTICES on the beat-3 snare",
     gestures="white_hit, color_snap, FAN BOUNCE on beat 2, 8 Hz burst, "
              "yflip cut, un-cross at beat 4.5, black stab on the "
              "transcribed kick - 16 counted laser events in bar 1",
     movers="OFF (dim 0.0) - back to fully off, so consecutive drops differ",
     bed="void dark -> ceiling white pop + charge; MOVERS OFF; hue ember",
     why="THE SAME AUDIO AS DROP 1, 139 seconds later. A new family (corner "
         "POINTS, not dashed rings), a new palette (yellow), the pulse, a "
         "later un-cross, a slow angle sweep and a second internal "
         "re-entry: rank 3 escalates by vocabulary on music that escalates "
         "not at all")
for b in range(122, 136):
    plan(b, section="DROP 2 (r3)",
         statement={122: "CARRIER A: fan pair x 0.24, y 0.70",
                    124: "GATED -> CARRIER B: PENTAGON VERTICES, cap 0.50",
                    126: "COLOUR EVENT: RED, and UNISON",
                    128: "GATED -> CARRIER B': HEXAGON VERTICES, mirror",
                    130: "RE-HIT (coloured, 0.66) -> OCTAGON VERTICES",
                    132: "HERO: CROSSED X on the WIDE FAN, yellow",
                    134: "MIRROR x 0.32 for the fill"}.get(b, "held"),
         ticks="growl -> aperture stab or a SHAPE CHOP to the vertex sets; "
               "crack -> a SNAP to square_vertices, a gate chop or an x punch",
         gestures={123: "WIPE-THROUGH 0.6 | REST at the gate close",
                   125: "yflip cut",
                   126: "FAN BOUNCE x4 - the pulse on four consecutive beats",
                   127: "REST at the second gate close",
                   129: "the re-entry VOID (310 ms)",
                   130: "RE-HIT, coloured at 0.66",
                   131: "REST at the third gate close",
                   133: "SLOW ANGLE SWEEP inside a drop",
                   135: "STAIRS 0.46 -> 0.06 (the reverse fill)"}.get(b, "-")
                  + " | a rest every 2 bars",
         movers="OFF (0.0)",
         bed="ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4",
         why={126: "the pulse on four consecutive beats is the loudest "
                   "purely-vertical thing this rig can do, and it lands in "
                   "the middle of the drop where drop 1 put a plain unison",
              130: "a second internal re-entry with its own void is a "
                   "rank-3 reserved word - drop 1 and drop 1B have none",
              133: "an angle sweep inside a drop, sized at the worst-dev cap "
                   "so the aperture cannot pump while it turns"}.get(b, ""))

# ======================================================================
# DROP 2 RIDE  bars 136-142  (225.103 - 236.690)   drop_body
# ======================================================================
state(T(tb(140)), "ride bar 5: the fans widen to x 0.30 as the canon ends "
                  "- a position statement every 2 bars", unit="both", x=0.30)
state(B(136), "225.1034 (the anchor, clean score 0.997 - the highest in "
                  "the file): the fans narrow to x 0.36, RED, and the wub "
                  "lane publishes again so the bass takes the aperture back",
      unit="both", color="c2", pattern="fan", x=0.36, y=Y_RIDE, size=RIDE_AP,
      symmetry="mirror")
gesture(T(tb(137)), "ride bar 2: CANON at a QUARTER (not an eighth): the "
                    "right head answers a whole beat late for 3 bars - "
                    "slower and wider than drop 1's canon", "canon",
        offset="1/4", bars=3.0)
black(T(tb(137, 14)), "ride bar 2: a 3-frame black stab on the and-of-4")
burst(T(tb(140, 0)), "ride bar 5: an 8 Hz gate stab, 250 ms", hz=8.0, ms=250)
gesture(T(tb(138, 8)), "ride bar 3: SOLO - the left head goes dark for a "
                       "beat", "solo", unit="R", beats=0.55)
state(T(tb(139)), "ride bars 4-5: the VERTEX FIELD returns as the carrier - "
                  "SQUARE VERTICES (dots 132, four corner points) at the cap "
                  "0.50, top, x 0.42, YELLOW",
      unit="both", pattern="square_vertices", color="c1", size=TOP_AP,
      x=0.42, y=Y_TOP)
state(T(tb(141)), "ride bars 6-7: back to the fan pair, UNISON - one object "
                  "at double brightness, x 0.44, y 0.70", unit="both",
      pattern="fan", x=0.44, y=Y_RIDE, size=RIDE_AP, symmetry="unison")
state(T(tb(142)), "ride bar 7: back to MIRROR at x 0.30 for the kill",
      unit="both", symmetry="mirror", x=0.30)
gesture(T(onx("snare", 142, 8.0)), "ride bar 7: SOLO - the right head goes "
                                   "dark for a beat while the left carries "
                                   "the kill", "solo", unit="L", beats=0.55)
W5 = emit_ride("drop2-ride", T_RIDE2, T_KILL2B, sizes=SZ_UP,
               shapes=[(T_RIDE2, tb(139), SH3), (tb(139), tb(141), SH3_TALL),
                       (tb(141), T_KILL2B, SH3)],
               size_override=[(tb(139), tb(141), SZ_DN)],
               snare_cycle="cxpcc", bass_cycle="ssps", gate_start=0,
               gate_busy=[(onx("snare", 142, 8.0) - 0.05,
                           onx("snare", 142, 8.0) + 0.45)],
               budget=60)
emit_rests("drop2-ride", T_RIDE2, T_KILL2B, every_bars=2.0, dur_ms=230)
drop_bed(136, 6, "depth_wave", "off", prog="drop_ride",
         leds=("embers", "charge"))
for b in range(136, 143):
    plan(b, section="DROP 2 RIDE",
         statement={136: "225.1034: fans narrow to x 0.36, RED",
                    139: "CARRIER: SQUARE VERTICES at the cap, yellow",
                    141: "fan pair OPPOSED at x 0.26"}.get(b, "held"),
         ticks="the wub lane publishes here, so the bass takes the aperture "
               "back by right",
         gestures={137: "CANON at a QUARTER for 3 bars",
                   142: "WIPE-THROUGH 0.5"}.get(b, "-") + " | a rest every 2 bars",
         movers="OFF (0.0), as DROP 2",
         bed="ceiling/triangle rhythm echo only",
         why="Drop 1's ride ran a canon at an EIGHTH; this one runs it at a "
             "QUARTER, which is the same word said more slowly - the "
             "escalation is in the vocabulary, not the rate")

# ======================================================================
# KILL + REFILL 2  bars 143-144  (236.690 - 240.001)
# ======================================================================
state(B(143), "236.6897 - THE SECOND KILL: the pair collapses to a thin "
                   "YELLOW line, 0.20, low at y 0.60, x 0.46 - and this "
                   "time it is a single converged object, not a pair",
      unit="both", pattern="fan", color="yellow", size=0.24, x=0.46,
      y=Y_FLAT, symmetry="mirror")
size_stab(T(on("kick", 143, 0.11)), "kill 2: one contraction to 0.22 on the "
                                    "kick that ends the ride", 0.22,
          dur_ms=900, env=[0, 26, 10], onsets="kick")
rest(T(tb(143, 8)), "kill 2: the beams go out for half a bar", 700.0)
state(T(238.3453), "238.3453 (the anchor: REFILL 2): the line re-lights "
                   "PINK at 0.24 - the last colour of the show arrives one "
                   "bar early", unit="both", lit=True, color="pink", size=0.24)
ROLL2 = [(0.95, "R"), (4.51, "L"), (7.96, "R"), (9.95, "L"), (11.97, "R"),
         (13.97, "L")]
for slot, u in ROLL2:
    chop(T(on("snare", 144, slot)), "refill 2: GATE CHOP on the snare roll "
                                    "(slot %.2f, head %s) - the roll runs "
                                    "the other way round from the first one"
         % (slot, u), unit=u, onsets="snare")
size_stab(T(on("snare", 144, 11.05)), "refill 2: the line swells to 0.34 "
                                      "mid-roll (the first roll contracted; "
                                      "this one opens)", 0.34, dur_ms=200,
          env=[0, 2, 6], onsets="snare")
V2B = T_D2B - 0.271
rest(T(V2B), "THE VOID before 2B: 300 ms of black ending AT the slam",
     round((T_D2B - V2B) * 1000.0, 1))
void_bed(V2B, T_D2B, "drop2b")
dim_state(B(143), "movers", 0.05, "kill 2: the movers fall to 0.05")
dim_state(B(143), "ceiling", 0.10, "kill 2: ceiling 0.10")
cue(B(143), "bed: ceiling afterglow_embers for the second kill", "ceiling",
    "program", {"name": "afterglow_embers"})
pattern(B(143), "bed: the ceiling steps up once per bar and nothing else "
                "moves", "ceiling", 2, 1,
        {"dim": {"base": 0.06, "hit": 0.22,
                 "steps": bars_str("3---------------", "x---------------")}})
plan(143, section="kill + refill 2",
     statement="236.6897: thin YELLOW line, 0.20, converged x 0.46",
     ticks="one contraction; the beams out for half the bar", gestures="-",
     movers="0.05", bed="ceiling 0.10 and stepping",
     why="The mirror of the first kill, with the opposite gesture: that one "
         "contracted into the slam, this one opens")
plan(144, section="kill + refill 2",
     statement="238.3453: re-lights PINK at 0.24",
     ticks="6 gate chops on the roll (heads reversed) + a swell to 0.34",
     gestures="THE VOID: 300 ms of black ending AT the slam",
     movers="0.05 -> 0 in the void", bed="dark as state through the void",
     why="The last approach in the show: the roll opens instead of "
         "contracting, so the brightest drop arrives out of a widening "
         "picture and then nothing")

# ======================================================================
# DROP 2B  bars 145-159  rank 4   palette candy (pink / yellow)
# family THE BUNKER FRAME   MOVERS: 0.04 SILHOUETTE + scatter_chase
# ======================================================================
# The brightest 25 seconds in the track (2-8 kHz at -13.2 dBFS, centroid
# 5620 Hz) and the last drop-class material: everything after 264.8276 is
# decay. Rank 4 spends every word the show has and adds three: the cross
# held through THREE beats, the seg32 gradient as a callback to the calm
# half, and the four-stab exit.
SH4 = {"bass": ["picture_frame", "four_squares"], "snare": "line_of_squares"}
SH4_TALL = {"bass": ["four_squares", "fan"], "snare": "line_of_squares"}
state(T(T_D2B - B16), "DROP 2B scene, behind the void: CROSSED fan pair, "
                      "YELLOW, size 0.62, top of band",
      unit="both", lit=True, pattern="fan", color="c2", size=0.62, x=0.25,
      y=Y_TOP, wave=0.0, flow=0.0, symmetry="crossed",
      palette="candy")
gesture(T(T_D2B), "IMPACT DROP 2B (240.0008): WHITE crossed hit, 4 LIT "
                  "frames, size 1.0 - the last slam in the show",
        "white_hit", frames=4, crossed=True, size=1.0)
gesture(T(T_D2B + 0.100), "+100 ms: COLOUR SNAP - PINK", "color_snap",
        color="c1", frames=2)
state(T(T_D2B + 0.100), "... size to the flat cap 0.50, the cross HELD",
      unit="both", color="c1", size=TOP_AP)
size_stab(T(on("kick", 145, 2.76)), "bar 1: aperture stab 0.46 on the kick",
          0.46, dur_ms=200, env=[0, 2, 6], onsets="kick")
chop(T(on("snare", 145, 4.05)), "bar 1: gate chop on the left head, on "
                                "the same instant as the pulse", unit="L")

size_stab(T(on("snare", 145, 4.05)), "bar 1 BEAT 2 (r4): APERTURE STAB "
                                     "0.56 on the snare. The deepest y "
                                     "pulse in the show used to live here "
                                     "and the critic measured it between a "
                                     "0.46 and a 0.38 stab 130 ms either "
                                     "side; r4 spends the device five more "
                                     "times and once as the hero train, so "
                                     "the impact bar takes the aperture",
          0.56, dur_ms=150, env=[0, 2, 4], onsets="snare")
lstep(T(on("kick", 145, 5.68)), "bar 1: X PUNCH under the held cross", "x",
      0.60, 110, onsets="kick")
size_stab(T(on("snare", 145, 6.13)), "bar 1: aperture 0.38", 0.38,
          dur_ms=200, env=[0, 2, 6], onsets="snare")
lstep(T(tb(145, 6.9)), "bar 1: a second X PUNCH the other way, off the "
                       "grid", "x", 0.88, 100)
pchop(T(on("kick", 145, 8.18)), "bar 1 (r4): THE FAMILY ANNOUNCED - fan -> "
                                "PICTURE FRAME (geo 88, a rectangle inside a "
                                "rectangle) on the beat-3 kick for an "
                                "eighth. THE BUNKER FRAME",
      "picture_frame", 200.0, lane="kick")

burst(T(tb(145, 10.6)), "bar 1: 8 Hz gate stab, 250 ms, over the held X",
      hz=8.0, ms=250)
uncross(T(on("snare", 145, 12.02)), "bar 1 (r4): the UN-CROSS at BEAT 4 - "
                                    "the cross has owned three whole beats, "
                                    "further than any drop before it. 0.42 "
                                    "over 0.7 beat", beats=1.0, span=0.42)
yflip_cut(T(on("kick", 145, 12.92)), "bar 1: YFLIP CUT on the kick", 1, 170,
          onsets="kick")

lstep(T(on("kick", 145, 14.83)), "bar 1: a last X PUNCH", "x", 0.20, 100,
      onsets="kick")
black(T(on("snare", 145, 15.95)), "bar 1: BLACK STAB, 3 frames, on the last "
                                  "16th")
slam_bed(T_D2B, "drop2b", "starfield", "sil", prog="gobo_scatter",
         pose="auto", pal="candy")

state(T(tb(146)), "statement bars 2-3: CARRIER A - the fan pair opens to x "
                  "0.26 at y 0.70 / 0.35", unit="both", pattern="fan",
      size=RIDE_AP, x=0.26, y=Y_RIDE)
wipe(T(onx("snare", 147, 4.0)), "bar 3: WIPE-THROUGH 0.6", beats=1.0, span=0.6)
rest(T(gate_close(148)), "REST: the sub gate closes on beat 4 of bar 3",
     280.0)
state(T(tb(148)), "statement bars 4-5 (the GATED bar): CARRIER B - THE "
                  "BUNKER FRAME carries. PICTURE FRAME at the flat cap 0.50, "
                  "top of band, x 0.36", unit="both", pattern="picture_frame",
      size=TOP_AP, x=0.36, y=Y_TOP)
gesture(T(tb(149)), "bar 5 (r4): CANON at an EIGHTH for 4 bars - the right "
                    "head answers the left inside the frame", "canon",
        offset="1/8", bars=4.0)
state(T(tb(150)), "statement bars 6-7: the COLOUR EVENT and the CALLBACK - "
                  "the SEG32 GRADIENT (CH2 232 over a 0.30 forward flow) "
                  "returns on the fan pair at y 0.70 / 0.35, x 0.42. The "
                  "same bank the melodic return and groove B' were built on, "
                  "brought into the loudest drop in the show",
      unit="both", pattern="fan", color="seg32", flow=0.30, x=0.42,
      y=Y_RIDE, size=RIDE_AP)
rest(T(gate_close(152)), "REST: the second sub-gate close", 280.0)
state(T(tb(152)), "statement bars 8-9 (the second GATED bar): CARRIER B' - "
                  "FOUR SQUARES (geo 192, a 2x2 grid) at the cap 0.50, top, "
                  "x 0.30, YELLOW", unit="both", pattern="four_squares",
      color="c2", flow=0.0, size=TOP_AP, x=0.30, y=Y_TOP)
state(T(tb(154)), "statement bars 10-11: back to the fan pair, PINK, x 0.44, "
                  "and UNISON - one object, double brightness, for the two "
                  "bars before the hero", unit="both", pattern="fan",
      color="c1", symmetry="unison", x=0.44, y=Y_RIDE, size=RIDE_AP)
state(T(tb(154)), "bars 10-11 (r4): the L/R COLOUR SPLIT - the right head "
                  "alone turns YELLOW while the left holds PINK. Two hues at "
                  "one instant is legal everywhere in this show and no drop "
                  "had ever spent it (L9 measured 1 distinct hue at its "
                  "worst); rank 4 spends it, for two bars, and the unison "
                  "pair reads as two objects for the only time in the track",
      unit="R", color="c2")
rest(T(gate_close(156)), "REST: the third sub-gate close into the last hero",
     300.0)
state(T(tb(156)), "HERO bars 12-13: the CROSSED X on the WIDE FAN, PINK, at "
                  "y 0.85 / 0.41 - the last big picture in the show",
      unit="both", pattern="wide_fan", symmetry="crossed", x=0.25,
      size=HERO_AP, y=Y_HERO)
bounce4(T(tb(157)), "HERO bar 13 (r4): the PULSE ON FOUR BEATS under the "
                    "crossed X - 16.8 bytes per bounce at 1.94 bytes/frame, "
                    "on the flat wide fan where the extent rule leaves CH8 "
                    "completely still", to=0.15, beats=0.75, steps=6)
state(T(tb(158)), "statement bar 14: the X holds and the aperture opens to "
                  "0.41 - nothing is released yet", unit="both", size=HERO_AP)
black(T(tb(147, 7)), "bar 3: a 3-frame black stab on the and-of-2 - off "
                     "the gate-close rest at the end of the bar")
gesture(T(tb(151, 8)), "bar 7: SOLO - the right head goes dark for a beat "
                       "under the gradient callback", "solo", unit="L",
        beats=0.55)
black(T(tb(153, 14)), "bar 9: a 3-frame black stab on the and-of-4")
gesture(T(tb(155, 8)), "bar 11: SOLO - the left head goes dark for a beat "
                       "before the last hero", "solo", unit="R", beats=0.55)
black(T(tb(158, 14)), "bar 14: the last black stab before the exit")
bounce(T(tb(146, 8)), "bar 2: a PULSE on beat 3", to=0.25, beats=0.75, steps=5)
gesture(T(tb(150, 2)), "bar 6: STAIRS 0.42 -> 0.06 over 2 beats under the "
                       "gradient callback, entering on the second 16th",
        "stairs", beats=2.0, steps=8, **{"from": 0.42, "to": 0.06})
bounce(T(tb(151, 6)), "bar 7: a PULSE on the and-of-2, 9.6 bytes - r4 gives "
                      "each of its six pulses its own depth, so the device "
                      "escalates by VOCABULARY the way the shapes do",
       to=0.30, beats=0.75, steps=5)
gesture(T(tb(154, 8)), "bar 10: a SPLIT under the unison pair - the "
                       "unison-only per-unit macro, L +0.40 and R -0.40 in "
                       "room space (a wipe would move both heads the same "
                       "way here)", "split", beats=1.0, span=0.40)
bounce(T(tb(155, 6)), "bar 11: a PULSE on the and-of-2, 8.4 bytes - the "
                      "shallowest of the six, one bar before the hero train "
                      "(v1.0 put it on the and-of-3, where the sub-gate-close "
                      "rest took the beams out under it)",
       to=0.35, beats=0.75, steps=5)
gesture(T(tb(159, 8)), "bar 15: STAIRS 0.46 -> 0.10 across the four-stab "
                       "exit", "stairs", beats=1.5, steps=8,
        **{"from": 0.46, "to": 0.10})
bounce(T(tb(147, 8)), "bar 3: a PULSE on BEAT 3, on the flat fan pair "
                       "(the gated bars carry the FRAME, and a bounce on a "
                       "tall shape pumps CH8 while CH14 travels)",
       to=0.40, beats=0.75, steps=5)
gesture(T(tb(152, 6)), "bar 8: a COLOUR SNAP back to PINK on the and-of-2 - "
                       "rank 4 spends a colour inside a bar where every "
                       "other drop spent one only at a phrase boundary",
        "color_snap", color="c1", frames=2)
bounce(T(tb(150, 10)), "bar 6: a PULSE on the and-of-3 under the seg32 "
                       "callback", to=0.40, beats=0.75, steps=5)
EXIT = [(0.05, 0.47), (4.05, 0.39), (7.95, 0.31), (12.05, 0.23)]
for k, (slot, sz) in enumerate(EXIT):
    size_stab(T(onx("snare", 159, slot)), "bar 15 (r4): THE FOUR-STAB EXIT, "
                                          "stab %d of 4 - the picture "
                                          "contracts 0.47 -> 0.23 on the "
                                          "last four hits of the drop"
              % (k + 1), sz, dur_ms=330, env=[0, 3, 9], onsets="snare")
black(T(tb(159, 14)), "bar 15: the last black stab of the show, on the "
                      "and-of-4")
rest(T(259.340), "REST drop2b (bar 156.6): both heads out 210 ms - v1.0 "
                 "froze a wide fan LIT for 0.600 s here, the second-longest "
                 "lit hold in the show", 230.0)
W6 = emit_ride("drop2b", tb(146), T_OUT, sizes=SZ_UP,
               shapes=[(tb(146), tb(148), SH4), (tb(148), tb(150), SH4_TALL),
                       (tb(150), tb(152), SH4), (tb(152), tb(154), SH4_TALL),
                       (tb(154), T_OUT, SH4)],
               size_override=[(tb(148), tb(150), SZ_DN),
                              (tb(152), tb(154), SZ_DN)],
               snare_cycle="cpxpxx", bass_cycle="ssxp", gate_start=1,
               x_busy=[(onx("snare", 147, 4.0), tb(147, 8)),
                       (tb(159, 8) - 0.03, tb(159, 14))],
               pat_busy=[(tb(159), T_OUT)],
               ap_busy=[(tb(159), T_OUT)],
               budget=108)
# bar 15 has NO ride: the four-stab exit is the tick lane there (P2-1). With
# the ride running, CH8 through the last bar read 104 -> 68 -> 104 -> 247 ->
# 196 -> 51 -> 247 -> 226 and the contraction the stabs draw was invisible.
emit_rests("drop2b", tb(146), T_OUT, every_bars=2.0, dur_ms=240,
           avoid=[(gate_close(148) - 0.2, tb(148)),
                  (gate_close(152) - 0.2, tb(152)),
                  (gate_close(156) - 0.2, tb(156)), (tb(159), T_OUT)])
drop_bed(146, 14, "charge", "sil", prog="gobo_scatter",
         leds=("shockwave", "beat_bloom", "depth_wave", "row_tide"))
plan(145, section="DROP 2B (r4)",
     statement="scene CROSSED yellow fans -> WHITE crossed hit -> PINK at "
               "+100 ms -> the cross HELD through THREE beats",
     ticks="5 aperture moves, 3 x punches, a gate chop and the SHAPE CHOP "
           "fan -> PICTURE FRAME on the beat-3 kick",
     gestures="white_hit, color_snap, the deepest FAN BOUNCE in the show "
              "(16.8 bytes), 8 Hz burst, un-cross at BEAT 4, yflip cut, "
              "black stab - 19 counted laser events in bar 1",
     movers="0.04 SILHOUETTE under scatter_chase (the GOBO ring: open / "
            "dots / lines / break / star), pose fan",
     bed="void dark -> ceiling white pop + starfield; the mover silhouette "
         "walks the gobo ring (the mid heads clamp gobo <= 127 inside the "
         "fixture, so a program cannot reach a banned band)",
     why="Rank 4: every word the show has, plus three it has not spent - "
         "the cross held three beats, the seg32 gradient dragged out of the "
         "calm half into the loudest drop, and the four-stab exit. The "
         "movers go back to a silhouette, this time with the GOBO ring "
         "rather than the prism, so no two consecutive drops share a "
         "mover treatment")
for b in range(146, 160):
    plan(b, section="DROP 2B (r4)",
         statement={146: "CARRIER A: fan pair x 0.26, y 0.70",
                    148: "GATED -> CARRIER B: PICTURE FRAME at the cap 0.50",
                    150: "COLOUR EVENT + CALLBACK: the SEG32 GRADIENT",
                    152: "GATED -> CARRIER B': FOUR SQUARES, yellow",
                    154: "fan pair PINK x 0.44, UNISON",
                    156: "HERO: CROSSED X on the WIDE FAN, pink",
                    158: "the X holds, aperture 0.41"}.get(b, "held"),
         ticks="growl -> aperture stab or a SHAPE CHOP to picture_frame / "
               "four_squares; crack -> a SNAP to line_of_squares, a gate "
               "chop or an x punch",
         gestures={147: "WIPE-THROUGH 0.6 | REST at the gate close",
                   149: "CANON at an eighth, 4 bars",
                   151: "REST at the second gate close",
                   155: "REST at the third gate close",
                   157: "FAN BOUNCE x4 under the crossed X",
                   159: "THE FOUR-STAB EXIT + the last black stab"}.get(b, "-")
                  + " | a rest every 2 bars",
         movers="0.04 silhouette + scatter_chase (gobo ring)",
         bed="ceiling beats 1/3 on the 3-beat odd cycle, triangle 2/4; the "
             "silhouette breathes 0.04 -> 0.01",
         why={150: "the gradient is a CALLBACK: the calm half of this show "
                   "was built on seg16 and seg32 rivers, and the loudest "
                   "drop borrows one for two bars",
              157: "the pulse on four beats under a crossed X, on a FLAT "
                   "wide fan where extent_apply leaves CH8 completely still "
                   "- the bounce is pure vertical motion",
              159: "the four-stab exit contracts the picture on the last "
                   "four hits, so the outro inherits a small object rather "
                   "than a cut"}.get(b, ""))

# ======================================================================
# OUTRO  bars 160-167  (264.828 - 278.069)   ZERO counted laser events
# ======================================================================
# L4 caps the outro at 0.10 laser events per bar - eight bars, so ZERO.
# That is not a limitation here, it is the point: a STATEMENT is not an
# event, so the whole outro is authored as one picture contracting, and
# the room sees a tunnel closing over thirteen seconds with nothing
# firing at all.
state(T(tb(159, 14) + 0.020), "the X releases INSIDE the last black stab "
                              "of the show (264.641, hidden in 3 frames of "
                              "dark): a single BLUE RING (ellipse, geo 0), "
                              "unison, dead centre. Its STATEMENT size is "
                              "0.21 - the size it will end on - so the whole "
                              "outro is one excursion decaying INTO the "
                              "statement and nothing has to be re-based",
      unit="both", pattern="ellipse", color="blue", size=0.21, x=0.5,
      y=Y_TOP, flow=0.0, symmetry="unison", palette="frost")
lstep(T(tb(159, 14) + 0.020), "THE OUTRO IS THE RING CLOSING: it opens at "
                              "0.34 inside the same black stab, holds two "
                              "bars, then contracts to 0.21 over five bars "
                              "(0.10 bytes of CH8 a frame - the slowest "
                              "authored move in the show). It STOPS at 0.21: "
                              "under 0.20 a pattern with a static CH13/CH14 "
                              "is the harness's PARKED HOT BEAM, and the "
                              "sheet's old 0.19 / 0.13 rungs were below that "
                              "floor. ONE laser event in seven bars: the "
                              "calm is a SLOW MOVE, not a frozen frame",
      "size", 0.34, 470 * 25.0, env=[0, 140, 330])
dim_state(B(160), "movers", 0.06, "outro: the movers come back to 0.06 and "
                                    "start falling")
dim_state(B(160), "ceiling", 0.12, "outro: ceiling 0.12")
dim_state(B(160), "triangle", 0.10, "outro: triangle 0.10")
cue(B(160), "bed: movers breakdown_drift", "movers", "program",
    {"name": "breakdown_drift"})
cue(B(160), "bed: movers pose sky", "movers", "pose", {"name": "sky"})
cue(B(160), "bed: ceiling afterglow_embers", "ceiling", "program",
    {"name": "afterglow_embers"})
cue(B(160), "bed hue voltage under the blue ring", "look", "palette",
    {"name": "voltage"})
pattern(B(160), "bed: the movers fall 0.06 -> 0.01 over 8 bars", "movers",
        4, 2, {"dim": {"base": 0.01, "hit": 0.06,
                       "steps": bars_str("x-------_.......",
                                         "7-------_.......",
                                         "4-------_.......",
                                         "2-------_.......")}})
pattern(B(160), "bed: the ceiling decays with the top end", "ceiling", 4, 2,
        {"dim": {"base": 0.02, "hit": 0.12,
                 "steps": bars_str("x---------------", "8---------------",
                                   "5---------------", "3---------------")}})
for b in range(160, 168):
    plan(b, section="outro",
         statement={160: "264.6407 (inside the last black stab): one BLUE "
                         "RING, ellipse, unison, dead centre, open at 0.34",
                    162: "the ring starts CLOSING - a five-bar contraction "
                         "0.34 -> 0.21, ~0.10 bytes of CH8 per frame",
                    164: "still closing, ~0.27",
                    166: "... past 0.24, and the ring turns CYAN"}.get(
                             b, "closing"),
         ticks="-", gestures="-", movers="0.06 falling to 0.01",
         bed="movers breakdown_drift, ceiling afterglow_embers, both decaying",
         why="TWO counted laser events in seven bars (0.29/bar against the "
             "ambient cap of 0.50) - and the picture never stops moving. "
             "v1.0 authored ZERO here and the room got 11.40 s of a "
             "byte-identical frame, the longest lit-static run in the show; "
             "the direction asks calm sections for SLOW MOVEMENT, and L4's "
             "`outro` band (0.10 ev/bar, priced when an outro meant a fade) "
             "is what forbade it. Retagged `ambient`, and the contraction "
             "the cue sheet always promised is now actually authored")

# ======================================================================
# TAIL  bars 168-175  (278.069 - 291.310)   ends dark
# ======================================================================
state(T(tb(166)), "bar 166 (274.759): the ring turns CYAN as it closes "
                 "past 0.24 - the second and last laser event of the outro, "
                 "and the only colour the show spends after the drops",
      unit="both", color="cyan")
lstep(T(tb(169)), "bar 169 (280.379): one last breath - the closed cyan "
                  "ring swells 0.21 -> 0.32 over two bars as the reverb "
                  "blooms, then falls back into the dark",
      "size", 0.32, 3310, env=[10, 100, 22])
rest(T(tb(171)), "bar 171 (283.034): the analyst measured nothing above -60 "
                 "dBFS after this bar. THE SHOW ENDS DARK - the beams go out "
                 "and stay out for the last 8.3 seconds",
     round((DUR - tb(171)) * 1000.0, 1))
cue(T(tb(168)), "bed: movers drift", "movers", "program", {"name": "drift"})
cue(T(tb(168)), "bed: ceiling breathe", "ceiling", "program",
    {"name": "breathe"})
pattern(B(168), "bed: the movers breathe once more, then out", "movers", 2, 2,
        {"dim": {"base": 0.01, "hit": 0.05,
                 "steps": bars_str("x-------_.......", "3-------_.......")}})
cue(T(tb(171)), "the end: movers out", "movers", "step",
    {"dim": "dim", "value": 0.0, "dur_ms": 2000})
cue(T(tb(171)), "the end: ceiling out", "ceiling", "step",
    {"dim": "dim", "value": 0.0, "dur_ms": 2000})
cue(T(tb(171)), "the end: triangle out", "triangle", "step",
    {"dim": "dim", "value": 0.0, "dur_ms": 2000})
for b in range(168, 176):
    plan(b, section="tail",
         statement={169: "one last breath - the closed cyan ring swells "
                         "0.21 -> 0.32 over 2 bars as the reverb blooms",
                    171: "OUT - the show ends dark"}.get(b, "held" if b < 171
                                                         else "dark"),
         ticks="-", gestures={171: "the final rest, 8.3 s"}.get(b, "-"),
         movers="0.05 -> 0 at bar 171",
         bed="all three surfaces out at bar 171",
         why="0.25 laser events per bar. The track decays to digital "
             "silence and the room goes with it")

# ======================================================================
# THE CLOSING CLIP + THE AUDITS
# ======================================================================
# L5: no two excursions on one dimension. Long hand-authored moves (the
# calm half's bar-long breaths, the drops' opening stabs) are written for
# the picture they want, and the tick layer is derived from the
# transcription afterwards - so the closing pass shortens every step to
# end 6 ms before the next instant on its own (dimension, unit), and drops
# one that cannot hold two frames.
_CLIP_DIMS = ("size", "x", "y", "yflip", "color")


def clip_excursions():
    rows, blockers = {}, {}
    for c in CUES:
        if c["track"] != "lasers":
            continue
        q = c["params"]
        if c["action"] == "step" and q.get("dim") in _CLIP_DIMS:
            us = ("L", "R") if q.get("unit", "both") in ("both", "alt") \
                else (q["unit"],)
            for u in us:
                rows.setdefault((q["dim"], u), []).append([tcue(c), c])
        elif c["action"] == "gesture":
            k = q.get("kind")
            if k in ("white_hit", "rehit"):
                for u in ("L", "R"):
                    for d in ("size", "color", "x"):
                        rows.setdefault((d, u), []).append([tcue(c), None])
            elif k == "color_snap":
                for u in ("L", "R"):
                    rows.setdefault(("color", u), []).append([tcue(c), None])
            elif k in ("wipe_through", "uncross", "split", "stairs",
                       "stairs_rt"):
                # the ramp owns CH13 from its first frame to its last
                span = float(q.get("beats", 1.0)) * BEAT
                for u in ("L", "R"):
                    blockers.setdefault(("x", u), []).append(
                        (tcue(c), tcue(c) + span))
            elif k in ("fan_bounce", "fan_bounce_x4"):
                span = float(q.get("beats", 0.5)) * BEAT \
                    * (4.0 if k.endswith("x4") else 1.0)
                us = ("L", "R") if q.get("unit", "both") == "both" \
                    else (q["unit"],)
                for u in us:
                    blockers.setdefault(("y", u), []).append(
                        (tcue(c), tcue(c) + span))
            elif k == "angle_sweep":
                for u in ("L", "R"):
                    blockers.setdefault(("angle", u), []).append(
                        (tcue(c), tcue(c) + float(q.get("bars", 1.0)) * BAR))
    dead, n_clip = set(), 0
    for key, wins in sorted(blockers.items()):
        for t0, t1 in wins:
            for t, c in rows.get(key, []):
                if c is not None and t0 - 1e-6 < t < t1 - 1e-6:
                    dead.add(id(c))
        rows.setdefault(key, []).extend([[t0, None] for t0, _ in wins])
        rows[key].extend([[t1, None] for _, t1 in wins])
    for key, lst in sorted(rows.items()):
        lst.sort(key=lambda r: r[0])
        for i, (t, c) in enumerate(lst):
            if c is None:
                continue
            nxt = None
            for t2, _c2 in lst[i + 1:]:
                if t2 > t + 1e-6:
                    nxt = t2
                    break
            if nxt is None:
                continue
            cap = nxt - t - 0.006
            if cap < 0.050:
                dead.add(id(c))
                continue
            if float(c["params"]["dur_ms"]) / 1000.0 > cap + 1e-9:
                fr = max(2, int(cap / FRAME))
                c["params"]["dur_ms"] = round(fr * FRAME * 1000.0, 1)
                if "env" in c["params"]:
                    c["params"]["env"] = [0, 1, max(1, fr - 1)]
                n_clip += 1
    # a chop on a beam that is already out moves no byte: the rests are
    # placed after the ride, so any chop one of them swallowed goes now
    darks = [(tcue(c), tcue(c) + float(c["params"]["dur_ms"]) / 1000.0)
             for c in CUES
             if c["track"] == "lasers" and c["action"] == "step"
             and c["params"].get("dim") == "lit"
             and not float(c["params"].get("value", 0) or 0)]
    n_dark = 0
    for c in CUES:
        if c["track"] != "lasers" or c["action"] != "step" \
                or c["params"].get("dim") != "gate" or id(c) in dead:
            continue
        t = tcue(c)
        if any(a - 1e-6 <= t < b - 1e-6 for a, b in darks):
            dead.add(id(c))
            n_dark += 1
    if dead:
        CUES[:] = [c for c in CUES if id(c) not in dead]
    print("  closing clip: %d step(s) shortened, %d dropped for a same-"
          "dimension overlap, %d gate chop(s) dropped inside an authored "
          "rest" % (n_clip, len(dead) - n_dark, n_dark))


clip_excursions()

# ======================================================================
# THE AUDITS
# ======================================================================
# (1) gate 7: every CH4/CH5 instant on each unit (a chop's start, its
#     return, a statement's pattern change) sits >= CHOP_MIN_S from the
#     next or is coincident with it. A statement authored after a ride in
#     this file would otherwise slip past pat_clear.
#     P1-1: on unit R this is measured on the CANON-DELAYED timeline.
#     The engine replays R's EXCURSIONS canon_offset late and leaves its
#     STATEMENT where it was authored (dmx/laser_authored.py l.1360-1370:
#     "the BASE state is shared - only the excursions are delayed"), so
#     inside a canon window R draws a CH4/CH5 sequence that appears on
#     neither authored list. The critic found three holds of one DMX
#     frame there and every L-side audit - and L11's canon row - was
#     blind to all of them.
def _rt(u, t, is_chop):
    return r_time(t, is_chop) if u == "R" else t


_inst = {"L": [], "R": []}
for _c in CUES:
    if _c["track"] != "lasers":
        continue
    _t = tcue(_c)
    _uu = _c["params"].get("unit", "both")
    _us = ("L", "R") if _uu in ("both", "alt") else (_uu,)
    if _c["action"] == "step" and _c["params"].get("dim") == "pattern":
        _d = float(_c["params"]["dur_ms"]) / 1000.0
        for _u in _us:
            _rr = _rt(_u, _t, True)
            _inst[_u].append((_rr, "chop %s" % _c["params"]["value"],
                              _c["label"][:44]))
            _inst[_u].append((_rr + _d, "chop-end", _c["label"][:44]))
_prev = None
for _t, _pat in PBASE:
    if _prev is not None and _pat != _prev:
        for _u in ("L", "R"):
            _inst[_u].append((_rt(_u, _t, False), "state->%s" % _pat, ""))
    _prev = _pat
# R draws a CH4/CH5 edge at every canon entry and exit as well: the rewind
# (and the snap forward) can change the pattern in force on that unit alone.
# A boundary that lands inside one DMX frame of an R instant the show
# already authored is the SAME switch (L13: coincident instants count once),
# so it is only recorded when the frame around it is otherwise empty.
_rts = sorted(_r[0] for _r in _inst["R"])
for _t0, _t1, _cs in CANONS:
    for _e, _w in ((_t0, "canon entry"), (_t1, "canon exit")):
        if not any(abs(_x - _e) <= FRAME + 1e-6 for _x in _rts):
            _inst["R"].append((_e, _w, "the boundary R redraws at"))
for _u in ("L", "R"):
    _ts = sorted(_inst[_u])
    for _a, _b in zip(_ts, _ts[1:]):
        _g = _b[0] - _a[0]
        if 0.0015 < _g < CHOP_MIN_S - 0.0015:
            raise SystemExit(
                "gate 7: pattern instants %.0f ms apart on %s (min %.0f ms): "
                "%.3f %s [%s] -> %.3f %s [%s]"
                % (_g * 1000.0, _u, CHOP_MIN_MS, _a[0], _a[1], _a[2],
                   _b[0], _b[1], _b[2]))
# (1b) P1-4 THE FAN BOUNCE. Two rules, both measured here because both are
#      broken by layers authored AFTER the pulse (the ride, the closing
#      clip): (a) no size excursion inside +-0.25 s of a y pulse - the
#      critic measured 10 of 19 pulses with CH8 ramping 25-158 bytes under
#      them, and the eye takes the size; (b) no TALL shape in force during
#      a pulse - at 208.900 the snap to CH14 13 landed on a `tall`
#      square_vertices and the extent cap crushed CH8 89 -> 26 for a frame.
_YW = [(a - 0.25, b + 0.25, a, b) for a, b, _u in BOUNCES]
_XR = []
for _c in CUES:
    if _c["track"] != "lasers":
        continue
    _t = tcue(_c)
    _q = _c["params"]
    _kind = None
    if _c["action"] == "step" and _q.get("dim") == "size":
        _kind = "size step"
    elif _c["action"] == "step" and _q.get("dim") == "lit" \
            and not float(_q.get("value", 0) or 0):
        _kind = "LASER REST"
    elif _c["action"] == "state" and "size" in _q:
        _kind = "statement size %s" % _q["size"]
    elif _c["action"] == "gesture" and _q.get("kind") == "black_stab":
        _kind = "black stab"
    elif _c["action"] == "gesture" and _q.get("kind") in ("white_hit",
                                                          "rehit"):
        _kind = _q.get("kind")
    elif _c["action"] == "gesture" and _q.get("kind") in (
            "stairs", "stairs_rt", "wipe_through", "uncross", "split"):
        _kind = "x ramp " + str(_q.get("kind"))
    if _kind is None:
        continue
    _e = _t + max(float(_q.get("dur_ms", 0.0)) / 1000.0,
                  float(_q.get("beats", 0.0)) * BEAT)
    _tight = (_kind.startswith("LASER REST") or _kind.startswith("black")
              or _kind.startswith("statement"))
    for _g0, _g1, _p0, _p1 in _YW:
        _a, _b = (_p0 - 0.05, _p1 + 0.05) if _tight else (_g0, _g1)
        if abs(_t - _p0) <= 0.0015:
            continue                     # coincident with the snap: one event
        if _t < _b and _e > _a:
            if _kind.startswith("x ramp"):
                _XR.append((_t, _p0, _kind))
                continue
            raise SystemExit(
                "fan bounce (a): %s at %.4f overlaps the y pulse at %.4f "
                "(+-0.25 s guard) - the aperture must hold still while "
                "CH14 travels [%s]" % (_kind, _t, _p0, _c["label"][:60]))
_PCH = [(tcue(_c), tcue(_c) + float(_c["params"]["dur_ms"]) / 1000.0,
         _c["params"]["value"]) for _c in CUES
        if _c["track"] == "lasers" and _c["action"] == "step"
        and _c["params"].get("dim") == "pattern"]
for _a, _b, _sh in _PCH:
    if not tall(_sh):
        continue
    for _g0, _g1, _p0, _p1 in _YW:
        if _a < _p1 and _b > _p0:
            raise SystemExit(
                "fan bounce (b): TALL chop %s at %.4f is on screen during "
                "the y pulse at %.4f - worst_dev_size_cap crushes CH8 as "
                "CH14 falls" % (_sh, _a, _p0))
print("  fan bounce: %d y pulse(s), 0 with a live size excursion, 0 on a "
      "tall shape; %d with an x ramp still running (reported, not refused - "
      "the x layer is the critic's keep list)" % (len(BOUNCES), len(_XR)))
# (2) every TALL statement sits at the top of the band (a tall shape
#     lowered SHRINKS), and every flat carrier that hosts tall chops sits
#     at cap_size(its y) so no chop ever needs a companion size stab.
for _t, _pat in PBASE:
    _y = base_y(_t)
    if tall(_pat) and _y < Y_TOP - 1e-9:
        raise SystemExit("y placement: tall shape %s at %.3f sits at y %.2f "
                         "(a tall shape lowered shrinks; author it at Y_TOP)"
                         % (_pat, _t, _y))
# (3) the laser pin is never lowered (L3) and no registry cue name is used
for _c in CUES:
    if _c["track"] == "lasers" and _c["action"] == "dim" \
            and float(_c["params"].get("level", 1.0)) < 1.0:
        raise SystemExit("L3: lasers.dim below 1.0 at %.3f" % tcue(_c))
    if _c["track"] == "lasers" and _c["action"] == "cue" \
            and _c["params"].get("name") not in ("off", "authored"):
        raise SystemExit("L16: registry cue name %r" % _c["params"].get("name"))

# ======================================================================
# WRITE
# ======================================================================
show = dict(HEADER)
show["cues"] = CUES
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(show, fh, indent=1, ensure_ascii=False)
with open(PLAN, "w", encoding="utf-8") as fh:
    json.dump(BARS, fh, indent=1, ensure_ascii=False)
print("wrote", OUT, len(CUES), "cues")
