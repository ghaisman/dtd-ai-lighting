# -*- coding: utf-8 -*-
"""_build_crankdat_type_shit.py - builds docs/shows/crankdat_type_shit.timecode.json.

CRANKDAT & NGHTMRE - TYPE SH*T (feat. Duke Deuce), 87.500 BPM 4/4,
downbeat0 +0.3780 s, 212.857 s, 76 bars + tail.  Authored FROM SCRATCH
against RL-BRIEF (L1-L18), CHOREO_PROCESS.md (the pipeline), AUTHORING.md
(the mechanics) and the verified annex
docs/shows/crankdat_type_shit_timeline.json (grid, sections, landmarks,
fingerprint anchors, onset lanes AND the measured `sub_events` table - the
riddim sub sits at 37.7-40.4 Hz, below every published lane band, so the
drops' void -> re-entry pairs exist ONLY there).

THE DIRECTION THIS SHOW IS BUILT AROUND (user, 2026-08-22): DYNAMIC RANGE.
"For drops or laser dominated scenes, the movers need to be less
distracting or even off fully... A mix of fully off and ~4 % silhouette
maybe with gobos/prisms.  This also means that the lasers should be
somewhat de-emphasized during other parts of the show.  Think slower
movement, calmer, gradients/tunnels/planes or off sometimes.  Then the
bright fans, beams, chops and scanning come during the drops."

Read as a CONTRAST law (L17), not a volume cut:

  * the DROPS keep everything - the drop template, 6-12 laser ev/bar, the
    per-note chops, the scanning, the fans, the bursts, the bounce;
  * every NON-DROP section is ONE sustained statement that moves slowly
    (size breathing over BARS, angle sweeps at 1.0 half-turns per bar = the
    SLOW end of the measured smooth band, gradients on seg8/seg16/seg32,
    planes and tunnels - `two_lines`, line pairs, dashed lines, the frame
    and the arches), with a REAL rest in it;
  * and the two `kill_void` bars (annex bars 22 and 58 - the only instants
    in the track with NOTHING below 450 Hz) plus the 1.17 s pre-DROP-2
    starve and the 11 s outro tail are authored as LASERS OFF ENTIRELY.

Movers inside the drops are OFF or a silhouette, chosen so consecutive
drops differ (recorded per drop in the cue sheet):
  DROP 1  movers dim 0.00      - fully dark, the beams alone
  DROP 2  movers dim 0.04      - a moving silhouette on `prism_rake`
                                 (the prism program; the mid-head clamps
                                 invert the prism band structurally)
  DROP 3  movers dim 0.00 for bars 1-4, then 0.04 on `gobo_scatter`
                                 (the GOBO ring: open/dots/lines/break/star,
                                 walked inside each head's own dark frames;
                                 `scatter_chase` writes gobo "open" and
                                 prism off on every head every frame, which
                                 is what critic_typeshit_v3 P0-2 caught)

Everything else stands: lasers pinned 100 % (arm on + dim 1.0, L3), ceiling
and triangle 0.25 HARD with the strobe-class ceiling exemption, authority
exclusive, every authored name dry-renders, write-on (CH16) refused, the
150 ms chop floor (absolute, the bench's 1/16 at 90 BPM), the CH14 band
8-32 with 0 = down, flat statements at y 0.55-0.70 and heroes at 0.85,
tall shapes at the top of the band for their extent cap, two colours max,
voids that end AT the slam, escalation by vocabulary, and every hit
authored to its transcribed onset.

Shape plan (85 bench-verified wheel entries, each with a desc):
  calm      two_lines / dashed_line / line / line_with_endpoints /
            picture_frame / octagon / x_cross / four_point_star /
            16_dots  - planes, tunnels, vaults and gradients, nothing
            that flickers, and every one of them 180-degree symmetric so
            the complement angle mirror hands the R unit draws the same
            picture
  DROP 1    THE SLABS   wide_rectangle, two_wide_rectangles,
                        line_of_squares, four_squares - and the slabs
                        take the HERO bar, so rank 1's hero and rank 3's
                        are not the same crossed wide fan
  DROP 2    THE BLADES  hourglass, diamond, plus, thin_plus
  DROP 3    THE RINGS   two_dotted_circles, finer_dotted_circle,
                        dashed_semicircle, circle_with_points, snowflake
Pairwise overlap of the three chop sets is EMPTY, and each family CARRIES
at least two bars of its own drop (the fan is the accent it chops back to).

Colour plan: cool and gradient outside (slate blue/cyan, seg8/seg16/seg32
rivers), hot inside (DROP 1 red/yellow `ember`, DROP 2 green/cyan `acid`,
DROP 3 pink/red `siren`).  White is only ever a <= 4-frame hit.

The show is authored HERE as data + helpers so the cue list stays
auditable; the JSON is the deliverable the engine reads.  Deterministic:
two runs produce a byte-identical file.
"""
import json, os, sys

ROOT = r"C:\Users\gmhai\Downloads\files"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from dmx.laser import worst_dev_size_cap      # the measured extent rule
from dmx.laser_authored import extent_family  # the shape FAMILY behind a class
from config import LASER_PATTERN_TAGS         # the bench tags (chop_min_note)

OUT = os.path.join(ROOT, "docs", "shows", "crankdat_type_shit.timecode.json")
PLAN = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "_build_crankdat_type_shit_plan.json")

# -- the grid, verbatim from the annex bpm block ----------------------
BPM = 87.5
DB0 = 0.378
BAR = 60.0 / BPM * 4.0            # 2.742857142857 s
BEAT = BAR / 4.0                  # 0.685714285714 s
B16 = BAR / 16.0                  # 0.171428571429 s
DUR = 212.85732426303855

# the measured gate floor (bench 2026-08-21: gate_min_frames 3 = 75 ms)
GATE_MS = 75
BLACK_FRAMES = 3

# The RESOLUTION of a calm angle sweep, in ramp steps per bar (P0-1).
# `laser_test.py:1126` drove the ladder the user answered "smooth (no
# visible stair-step)" to at `steps = int(dur / frame)` - ONE STEP PER DMX
# FRAME, 127 / 110 = 1.15 bytes of CH10 each.  The gesture's historic
# default of 8 renders the same RATE as eight 18-byte (25 deg) jumps, two
# per beat: the ratchet the bench screened out.
#
# 110 is not authorable on this engine.  `show.timecode._gesture_events`
# gives every ramp row `dur_s = max(min_event_s(), step)`, so at 110 steps
# the 24.9 ms rows each claim the 50 ms floor and L5's "no two excursions
# on one dimension" reads 436 overlaps of the sweep with ITSELF.  The
# ceiling is therefore one step per TWO frames: BAR / 50 ms = 54 steps =
# 2.35 bytes (3.3 deg) every 50.8 ms, an average 1.16 bytes/frame - the
# bench's own rate, at the finest grain the event floor allows and 7.6x
# finer than the default.  Owed to the engine: a ramp's interpolation rows
# are ONE excursion (RL-BRIEF 5.1 already prices them as one event), so
# they should be exempt from the floor the way L4/L7 already exempt them.
SWEEP_STEPS = int(BAR / 0.050)          # 54 at 87.500 BPM

# gate 7 / L13: the bench verified the mid-scan CH4/CH5 switch at
# `chop_min_note` = 1/16 of the BENCH SESSION's 90 BPM (an ABSOLUTE time,
# `chop_note_bpm`), rounded DOWN to whole DMX frames -> 150 ms = 6 frames.
# At 87.500 BPM a musical 1/16 is 171.4 ms, so this song is the one in the
# repo with real headroom: a 16th chop clears the floor by 21 ms.
_CHOP_NOTE = str(LASER_PATTERN_TAGS.get("chop_min_note", "1/16"))
_CHOP_BPM = float(LASER_PATTERN_TAGS.get("chop_note_bpm", 90.0) or 90.0)
CHOP_MIN_S = int(((60.0 / _CHOP_BPM * 4.0)
                  / float(_CHOP_NOTE.split("/")[-1])) / 0.025 + 1e-9) * 0.025
CHOP_MIN_MS = CHOP_MIN_S * 1000.0
CHOP_MS = 171                     # this song's own 16th: the standard chop hold

_BENCH = json.load(open(os.path.join(ROOT, "dmx", "laser_bench.json"),
                        encoding="utf-8"))
# `extent_family` folds the `tall` split back into `fanlike`: the split is
# about HEIGHT (which the engine's size rule prices per shape), not about
# which family of picture a chop may stay inside.
PCLASS = {k: extent_family(v["extent_class"])
          for k, v in _BENCH["patterns"].items() if v.get("verified")}


def pclass(name):
    if name not in PCLASS:
        raise SystemExit("pattern %r is not a verified wheel entry" % name)
    return PCLASS[name]


# -- the FLAT half of the wheel vs the TALL half (revise_ot_v22 P0-2) --
# A beam fan / line / dot row has no height of its own at angle 0 and is
# exempt from the extent rule; every ROUND or polygonal shape hangs below
# its centre at EVERY rotation, and the engine cannot see that yet.  So the
# SHOW prices every non-fan, non-line shape at worst_dev_size_cap(y, 1.0).
FLAT = {"fan", "wide_fan", "fan_with_fill", "dashed_line_fan",
        "finer_dashed_line_fan", "even_finer_dashed_line_fan",
        "finest_dashed_line_fan", "two_dashes_on_the_same_level",
        "two_dashed_line_fans", "two_dots", "dots"}
FLAT |= {k for k, v in _BENCH["patterns"].items()
         if v.get("extent_class") == "line"}

Y_TOP = 1.0     # TALL shapes + the slam bars: the cap is largest here (0.50)
Y_HERO = 0.85   # flat HERO bars (the crossed X on the wide fan): cap 0.42
Y_RIDE = 0.70   # flat RIDE carriers the families chop over: cap 0.35
Y_FLAT = 0.60   # flat statements in builds / risers / the exit: cap 0.30
Y_CALM = 0.55   # the calm planes and tunnels when they are FLAT: cap 0.27


def tall(name):
    return name not in FLAT


def flat_cap(y):
    return worst_dev_size_cap(float(y), 1.0)


def cap_size(y=Y_TOP):
    c = flat_cap(y)
    v = int(c * 100.0) / 100.0
    return v if v <= c + 1e-9 else v - 0.01


# P1-4's floor for a SUSTAINED aim.  An x PUNCH is an 80-90 ms stab and
# the wire's own extremes for those (CH13 7-10, 3-4 frames) are what the
# critic measured and did not flag; a `stairs` walk HOLDS its first step
# for seven to nine frames, and 0.06 / 0.08 held the near head at CH13
# 7 / 10 - inside a tenth of the end of its manual throw - for a quarter
# of a second at a time.  Every held x in the show is now >= 0.12
# (CH13 15), and the five stairs walks each start from their own
# narrowness so they are not one gesture repeated five times.
X_NEAR = 0.12

RIDE_AP = cap_size(Y_RIDE)          # 0.35
HERO_AP = cap_size(Y_HERO)          # 0.42
TOP_AP = cap_size(Y_TOP)            # 0.50


def tb(bar, b16=0.0):
    return round(DB0 + bar * BAR + b16 * B16, 4)


CUES = []
BARS = {}


def plan(bar, **kw):
    row = BARS.setdefault(bar, {})
    for k, v in kw.items():
        if k in row and row[k] and v:
            row[k] = row[k] + " - " + v
        else:
            row[k] = v


# -- the mover bed level (user 2026-08-21: 10 % default) --------------
# Every mover level written against the original 0.25 bed is scaled HERE,
# at the one place a cue is emitted, so the dips keep their proportions.
# The drop levels (0.00 / 0.04) are ABSOLUTE and go through mover_abs().
MOVER_BED = 0.10
MOVER_SCALE = MOVER_BED / 0.25
SILHOUETTE = 0.04


def _scale_mover_dims(track, action, params):
    if track != "movers" or MOVER_SCALE == 1.0 or params.get("_abs"):
        params = dict(params)
        params.pop("_abs", None)
        return params
    if action == "dim" and "level" in params:
        params = dict(params)
        params["level"] = round(float(params["level"]) * MOVER_SCALE, 4)
    elif action == "step" and params.get("dim") == "dim" and "value" in params:
        params = dict(params)
        params["value"] = round(float(params["value"]) * MOVER_SCALE, 4)
    elif action == "pattern" and isinstance(params.get("lanes"), dict) \
            and "dim" in params["lanes"]:
        lanes = dict(params["lanes"])
        d = dict(lanes["dim"])
        for k in ("base", "hit"):
            if k in d:
                d[k] = round(float(d[k]) * MOVER_SCALE, 4)
        lanes["dim"] = d
        params = dict(params)
        params["lanes"] = lanes
    return params


def cue(at, label, track, action, params=None, **extra):
    params = _scale_mover_dims(track, action, params or {})
    c = {"at": at, "label": label, "track": track, "action": action,
         "params": params}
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


# the statement in force
XBASE = []
PBASE = []
SBASE = []
YBASE = []


def base_pattern(t):
    best = "fan"
    for t0, pat in PBASE:
        if t0 <= t + 1e-6:
            best = pat
    return best


def base_x(t):
    best = (0.28, "mirror")
    for t0, x, sym in XBASE:
        if t0 <= t + 1e-6:
            best = (x, sym)
    return best


def base_of(rows, t, default):
    best = default
    for t0, v in rows:
        if t0 <= t + 1e-6:
            best = v
    return best


def base_size(t):
    return base_of(SBASE, t, 0.5)


def base_y(t):
    return base_of(YBASE, t, Y_TOP)


def check_tall(t, pat, size, y, what):
    """A tall shape never carries light below the floor the user marked:
    size <= worst_dev_size_cap(y, 1.0) whenever the shape is not a flat
    fan / line / dot row.  The builder refuses the cue."""
    if tall(pat) and float(size) > flat_cap(y) + 0.005:
        raise SystemExit(
            "TALL CAP: %s at %.3f puts %s at size %.2f, y %.2f - the cap "
            "there is %.2f (author it at y 1.0 and <= %.2f)"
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


def pat_instants(t0, t1):
    out = []
    for c in CUES:
        if c["track"] != "lasers" or c["action"] != "step" \
                or c["params"].get("dim") != "pattern":
            continue
        t = tcue(c)
        if t0 - 0.5 <= t <= t1 + 0.5:
            out.append((t, t + float(c["params"].get("dur_ms", 100)) / 1000.0))
    prev = None
    for t, pat in PBASE:
        if prev is not None and pat != prev and t0 - 0.5 <= t <= t1 + 0.5:
            out.append((t, t))
        prev = pat
    return sorted(out)


def pat_clear(t, dur, pats):
    for a, b in pats:
        if abs(a - (t + dur)) <= 0.0015 or abs(b - t) <= 0.0015:
            continue
        if a < t + dur + CHOP_MIN_S - 1e-6 and t - CHOP_MIN_S + 1e-6 < b:
            return False
    return True


def size_running(t):
    for c in CUES:
        if c["track"] != "lasers":
            continue
        t0 = tcue(c)
        if c["action"] == "step" and c["params"].get("dim") == "size":
            t1 = t0 + float(c["params"].get("dur_ms", 0)) / 1000.0
        elif c["action"] == "gesture" and c["params"].get("kind") in (
                "white_hit", "rehit"):
            t1 = t0 + 0.100
        else:
            continue
        if t0 < t - 1e-6 < t1 - 1e-6:
            return c, t0, t1
    return None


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


def lstep(at, label, dim, value, dur_ms, unit="both", env=None, onsets=None):
    p = {"dim": dim, "value": value, "dur_ms": dur_ms, "unit": unit}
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


def tall_spans(t0, t1):
    out = []
    ts = sorted({t0} | {t for t, _ in PBASE if t0 < t < t1}
                | {t for t, _ in YBASE if t0 < t < t1})
    for k, a in enumerate(ts):
        b = ts[k + 1] if k + 1 < len(ts) else t1
        pat = base_pattern(a)
        if tall(pat):
            out.append((a, b, pat, base_y(a)))
    return out


def pchop(at, label, shape, dur_ms, unit="both", onsets=None, required=True):
    """T7 PATTERN CHOP - the shape switches on the note and returns to the
    statement.  Same extent family as the statement in force, never the
    statement's own shape, at least CHOP_MIN_S from every other pattern
    instant on the unit, and (when the target is TALL on a carrier wider
    than the flat cap) carrying a companion size stab down to the cap."""
    t = tcue({"at": at})
    cur = base_pattern(t)
    if pclass(shape) != pclass(cur):
        raise SystemExit("pattern chop %s -> %s at %.3f crosses extent "
                         "families (%s -> %s)"
                         % (cur, shape, t, pclass(cur), pclass(shape)))
    if shape == cur:
        raise SystemExit("pattern chop to %s at %.3f is the statement's own "
                         "shape (a no-op)" % (shape, t))
    dur_ms = float(dur_ms)
    if dur_ms < CHOP_MIN_MS - 1.0:
        if required:
            raise SystemExit("gate 7: chop to %s at %.3f holds %.0f ms "
                             "(floor %.0f)" % (shape, t, dur_ms, CHOP_MIN_MS))
        return None
    if not pat_clear(t, dur_ms / 1000.0, pat_instants(t - 2.0, t + 2.0)):
        if required:
            raise SystemExit("gate 7: chop to %s at %.3f (%.0f ms) sits "
                             "inside %.0f ms of another pattern instant"
                             % (shape, t, dur_ms, CHOP_MIN_MS))
        return None
    companion = None
    if tall(shape) and base_size(t) > flat_cap(base_y(t)) + 0.005:
        cap = cap_size(base_y(t))
        run = size_running(t)
        if run is not None:
            c0, t0, t1 = run
            if c0["action"] != "step" or t - t0 - 0.006 < 0.050:
                if required:
                    raise SystemExit("chop to %s at %.3f needs a companion "
                                     "size stab but a size excursion from "
                                     "%.3f is live" % (shape, t, t0))
                return None
            c0["params"]["dur_ms"] = round((t - t0 - 0.006) * 1000.0, 1)
            fr = int((t - t0 - 0.006) / 0.025)
            c0["params"]["env"] = [0, 1, max(1, fr - 1)]
        nxt = min([x for x in size_instants(t, t + 1.0) if x > t + 1e-6]
                  or [t + 10.0])
        dur_ms = min(dur_ms, round((nxt - t - 0.006) * 1000.0, 1))
        if dur_ms < CHOP_MIN_MS - 1.0:
            if required:
                raise SystemExit("chop to %s at %.3f cannot carry its "
                                 "companion for a %.0f ms hold"
                                 % (shape, t, CHOP_MIN_MS))
            return None
        frames = max(3, int(dur_ms / 25.0))
        companion = (cap, [0, 1, frames - 1])
    c = cue(at, label, "lasers", "step",
            {"dim": "pattern", "value": shape, "dur_ms": dur_ms, "unit": unit})
    if onsets:
        c["params"]["onsets"] = onsets
    if companion is not None:
        lstep(at, "companion: %s is TALL - the aperture drops to the flat "
                  "cap %.2f for the chop's %d frames (carrier %.2f)"
              % (shape, companion[0], int(dur_ms / 25.0), base_size(t)),
              "size", companion[0], dur_ms, unit=unit, env=companion[1],
              onsets=onsets)
    return c


def yflip_cut(at, label, value=1, dur_ms=686, unit="both", onsets=None):
    return lstep(at, label, "yflip", value, dur_ms, unit=unit, onsets=onsets)


GEST = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "_gestures.json"),
                      encoding="utf-8"))["gestures"]


def gesture_ops_check(t, kind):
    spec = GEST.get(kind) or {}
    sym = base_x(t)[1]
    for op in spec.get("ops", []):
        if op.get("dim") in ("x", "angle") and op.get("unit") in ("L", "R") \
                and sym != "unison":
            raise SystemExit("P0-1: gesture %s at %.3f has a per-unit %s op "
                             "under symmetry %s"
                             % (kind, t, op.get("dim"), sym))


def gesture(at, label, kind, **p):
    p = dict(p)
    p["kind"] = kind
    gesture_ops_check(tcue({"at": at}), kind)
    return cue(at, label, "lasers", "gesture", p)


def size_stab(at, label, value, dur_ms=200, env=None, onsets=None):
    return lstep(at, label, "size", value, dur_ms, env=env or [0, 2, 6],
                 onsets=onsets)


def chop(at, label, unit="both", ms=GATE_MS, onsets=None):
    p = {"dim": "gate", "value": "chop", "dur_ms": ms, "unit": unit}
    if onsets:
        p["onsets"] = onsets
    return cue(at, label, "lasers", "step", p)


def pattern(at, label, track, len_bars, repeat, lanes, grid=16, vary=None):
    p = {"len_bars": len_bars, "repeat": repeat, "grid": grid, "lanes": lanes}
    if vary:
        p["vary"] = vary
    c = cue(at, label, track, "pattern", p)
    if track == "lasers" and "size" in lanes:
        t0 = tcue(c)
        t1 = t0 + float(len_bars) * float(repeat) * BAR
        peak = max(float(lanes["size"].get("base", 0.0)),
                   float(lanes["size"].get("hit", 0.0)))
        for a, b, pat, y in tall_spans(t0, t1):
            check_tall(a, pat, peak, y,
                       "size lane %r (window %.2f-%.2f)" % (label[:40], a, b))
    return c


def wipe(at, label, beats=1.0, span=0.5, land=None, land_label=None):
    """G1 WIPE-THROUGH: ONE `both` ramp from the statement's x by +span;
    under mirror L travels to house right and R to house left, so the heads
    pass THROUGH each other inside the beat.

    `wipe_through` is a one-way ramp: its last row EXPIRES and x falls back
    to the statement in force in a single frame.  That fallback is a real
    picture - 65-76 bytes of CH13 - and it lands at the ramp's own expiry
    instant, which is nobody's beat (critic_typeshit_v3 P1-2: two of the
    four wipes leaked it into the light).  `land` authors the value the
    fallback resolves to AT that instant, so the teleport is a cue with a
    reason instead of an accident; the drops hide theirs inside the beat-4
    black stab instead, which is the drop template's own word for it."""
    t = tcue({"at": at})
    x0, sym = base_x(t)
    if sym == "unison":
        raise SystemExit("wipe at %.3f under unison - use split()" % t)
    if sym == "crossed":
        raise SystemExit("wipe at %.3f under crossed folds to max/min" % t)
    if span / beats > 0.6 + 1e-9:
        raise SystemExit("wipe at %.3f: %.2f span over %.2f beat is over the "
                         "measured 0.6 span/beat" % (t, span, beats))
    if x0 + span > 1.0 + 1e-9:
        raise SystemExit("wipe at %.3f: x %.2f + span %.2f leaves the field"
                         % (t, x0, span))
    if x0 + span > 0.90 + 1e-9 or x0 + span < 0.10 - 1e-9:
        raise SystemExit("wipe at %.3f lands at x %.2f - CH13 %d is inside "
                         "5 %% of the scan-field edge (P1-4)"
                         % (t, x0 + span, int(round((x0 + span) * 127))))
    g = gesture(at, label, "wipe_through", beats=beats, span=span)
    if land is not None:
        state(T(round(t + beats * BEAT, 4)),
              land_label or "the wipe expires: x lands on %.2f as an "
                            "AUTHORED cut, so there is no unhidden fallback "
                            "to the statement (P1-2)" % land,
              unit="both", x=round(float(land), 3))
    return g


def uncross(at, label, beats=1.0, span=0.40, land_label=None):
    t = tcue({"at": at})
    if span / beats > 0.6 + 1e-9:
        raise SystemExit("uncross at %.3f over the measured 0.6 span/beat" % t)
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


def bounce(at, label, to=0.20, beats=0.5, steps=5, unit="both", x4=False):
    """G13 THE FAN BOUNCE (user, 2026-08-22): CH14 SNAPS to `to` on the
    instant and climbs back to the statement's own y over `beats`.  Priced
    here at THIS song's tempo before it is authored (L18): amplitude in
    BYTES of the 24-byte band against the measured y ladder (usable 0.5,
    smooth 1.0, measured to 2.0 bytes/frame)."""
    t = tcue({"at": at})
    y0 = base_y(t)
    pat = base_pattern(t)
    if tall(pat):
        raise SystemExit("bounce at %.3f is on TALL shape %s - author it on "
                         "a flat fan/line/dot or CH8 pumps with CH14"
                         % (t, pat))
    amp = abs(y0 - float(to)) * 24.0
    d_fr = ((steps - 1) / float(steps)) * beats * (60.0 / BPM) * 40.0
    rate = amp / max(1e-9, d_fr)
    if not (0.5 - 1e-9 <= rate <= 2.0 + 1e-9):
        raise SystemExit("L18: bounce at %.3f runs %.2f bytes/frame (%.1f "
                         "bytes over %.1f frames); the ladder is 0.5-2.0"
                         % (t, rate, amp, d_fr))
    if steps - 1 > amp + 1e-9:
        raise SystemExit("L18: bounce at %.3f has %d steps over %.1f bytes"
                         % (t, steps, amp))
    if beats * (60.0 / BPM) * 40.0 / steps < 1.0 - 1e-9:
        raise SystemExit("L18: bounce at %.3f puts two steps in one frame" % t)
    if beats * (60.0 / BPM) / steps < 0.0505:
        raise SystemExit("bounce at %.3f: its steps are %.0f ms apart and the "
                         "minimum event is 50 ms, so consecutive sweep rows "
                         "would overlap on CH14 (L5's same-dimension rule); "
                         "use <= %d steps"
                         % (t, 1000.0 * beats * (60.0 / BPM) / steps,
                            int(beats * (60.0 / BPM) / 0.0505)))
    return gesture(at, label + " [%.1f bytes at %.2f B/frame]" % (amp, rate),
                   "fan_bounce_x4" if x4 else "fan_bounce",
                   to=to, beats=beats, steps=steps, unit=unit)


def onset_lane(at, label, track, len_bars, lane_src, lanes):
    return pattern(at, label, track, len_bars, 1, lanes,
                   grid={"onsets": lane_src, "quantize": 32})


def bars_str(*rows):
    for r in rows:
        assert len(r) == 16, (len(r), r)
    return list(rows)


def dim_state(at, surf, level, label):
    return cue(at, label, surf, "dim", {"level": level})


def mover_abs(at, level, label):
    """An ABSOLUTE mover level (the drop silhouette / OFF), not scaled
    against the 0.25 authoring bed."""
    return cue(at, label, "movers", "dim", {"level": level, "_abs": True})


def accent(at, label, moment, surfaces, dur_ms, white=True):
    return cue(at, label, "accent", "hit",
               {"moment": moment, "surfaces": surfaces, "white": white,
                "dur_ms": dur_ms})


def burst(at, label, hz=8.0, ms=375):
    return gesture(at, label, "strobe_burst", hz=hz, ms=ms)


def black(at, label, frames=BLACK_FRAMES):
    return gesture(at, label, "black_stab", frames=frames)


def rest(at, label, dur_s):
    """An authored laser REST - both heads out.  The direction licenses
    2+ bars of it outside the drops."""
    return lstep(at, label, "lit", 0, round(dur_s * 1000.0, 1))


# ======================================================================
# THE TRANSCRIPTION + THE RIDE ENGINE
# ======================================================================
TL = json.load(open(os.path.join(ROOT, "docs", "shows",
                                 "crankdat_type_shit_timeline.json"),
                    encoding="utf-8"))
DET = TL["lanes"]["detail"]
SUB = TL["sub_events"]            # the measured riddim-sub lane (82 events)
TOL = BEAT / 8.0                  # +-1/32, L5's window


def onsets(lane, t0, t1):
    ts, lv = DET[lane]["t"], DET[lane]["lvl"]
    return [(float(t), float(l)) for t, l in zip(ts, lv)
            if t0 - 1e-6 <= t < t1 - 1e-6]


def on(lane, bar, slot, tol=0.100):
    """The transcribed onset of `lane` nearest grid slot (bar, slot) - the
    SOUND, not the grid (L11)."""
    want = tb(bar, slot)
    best = min(DET[lane]["t"], key=lambda t: abs(t - want))
    if abs(best - want) > tol:
        raise SystemExit("no %s onset near bar %d slot %.2f (%.3f); nearest "
                         "%.3f" % (lane, bar, slot, want, best))
    return round(float(best), 4)


def sub(t_want, tol=0.120):
    """The measured <150 Hz re-entry nearest t_want - the annex's
    `sub_events` table, which is the ONLY place the riddim voids live."""
    best = min(SUB, key=lambda e: abs(float(e["t"]) - t_want))
    if abs(float(best["t"]) - t_want) > tol:
        raise SystemExit("no sub_event near %.3f; nearest %.3f"
                         % (t_want, float(best["t"])))
    return round(float(best["t"]), 4), float(best["void_s"])


def in_any(t, spans):
    return any(a - 1e-6 <= t < b + 1e-6 for a, b in spans)


def clusters(t0, t1, win=0.080, exclude=(), lanes=("kick", "snare", "wub"),
             bass="wub"):
    """Greedy clusters of every onset in [t0, t1): one laser event per
    cluster, placed ON THE BASS NOTE when the cluster has one and every
    member stays inside +-1/32 of it, else on the latest member (so every
    member is inside L5's window)."""
    ons = []
    for lane in lanes:
        ons += [(t, lane, lv) for t, lv in onsets(lane, t0, t1)
                if not in_any(t, exclude)]
    ons.sort()
    out, i = [], 0
    while i < len(ons):
        a = ons[i][0]
        k = i
        while k + 1 < len(ons) and ons[k + 1][0] <= a + win:
            k += 1
        te, at_lane = ons[k][0], ons[k][1]
        j = k
        while j < len(ons) and ons[j][0] <= te + win:
            j += 1
        mem = ons[i:j]
        for m in mem:
            if m[1] == bass and all(abs(q[0] - m[0]) <= TOL - 0.002
                                    for q in mem):
                te, at_lane = m[0], bass
                break
        out.append({"t": round(te, 4), "lanes": {m[1] for m in mem},
                    "n": len(mem), "at_lane": at_lane,
                    "members": [m[0] for m in mem],
                    "lvl": max(m[2] for m in mem),
                    "bass": max([m[2] for m in mem if m[1] == bass] or [0.0]),
                    "kick": max([m[2] for m in mem if m[1] == "kick"] or [0.0]),
                    "snare": max([m[2] for m in mem if m[1] == "snare"]
                                 or [0.0])})
        i = j
    return out


# (gate 6) the fixture's gate_pulse() refuses a second CH1 pulse on one unit
# inside 1/LASER_EDGE_MAX_HZ = 100 ms of WALL clock.  One DMX frame of
# margin on top of the period.
GATE_GAP = 0.100 + 0.025


def gate_instants(t0, t1):
    out = []
    for c in CUES:
        if c["track"] != "lasers":
            continue
        if c["action"] == "gesture" \
                and c["params"].get("kind") == "black_stab":
            u = "both"
        elif c["action"] == "step" and c["params"].get("dim") == "gate":
            u = str(c["params"].get("unit", "both"))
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


def laser_instants(t0, t1):
    """Every laser instant authored so far inside [t0, t1] - the notes the
    gesture layer already answers (a STATEMENT is not an answer)."""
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


def emit_ride(name, t0, t1, sizes, x_busy=(), quiet_kick=0.0, quiet_bass=0.0,
              gate_start=0, win=0.080, budget=None, dark_spans=(),
              snare_cycle="c", merge_ms=0.0, gate_busy=(),
              punch=(0.18, -0.18, 0.22, -0.15), shapes=None, bass_cycle="s",
              pat_busy=(), size_override=(), chop_ms=CHOP_MS,
              lanes=("kick", "snare", "wub"), bass="wub", size_busy=()):
    """The TICK layer of one ride, derived from the transcription:

      bass note  -> aperture stab (level = the note's own measured
                    loudness) OR, on the notes `bass_cycle` spells 'p',
                    a PATTERN CHOP to one of the drop's family shapes
                    (alternating, never the carrier, always inside the
                    statement's extent family);
      crack without a bass note -> 3-frame gate chop on alternating heads
                    ('c'), an x punch ('x') or a family SNAP ('p');
      a kick alone -> x punch >= 0.15 off the statement in force.

    Each tick DECLARES the lane whose role it plays (`onsets`), so L7b
    prices it against that lane's own onset histogram instead of the bar
    grid.  A cluster the GESTURE layer already answers needs no tick.
    `budget` deletes single quiet notes per bar, never a loud one, never
    two neighbours, never where the removal opens a hole > 0.68 s."""
    answered = laser_instants(t0, t1)
    cl = [c for c in clusters(t0, t1, win, exclude=dark_spans, lanes=lanes,
                              bass=bass)
          if not (c["lanes"] == {"kick"} and c["kick"] < quiet_kick)
          and not (c["lanes"] == {bass} and c["bass"] < quiet_bass)]
    cl = [c for c in cl
          if not all(any(abs(m - a) <= TOL for a in answered)
                     for m in c["members"])]
    if merge_ms > 0:
        out = []
        for c in cl:
            if out and out[-1]["lanes"] == {bass} and c["lanes"] == {bass} \
                    and c["t"] - out[-1]["t"] <= merge_ms / 1000.0 \
                    and not out[-1].get("merged"):
                a = out[-1]
                a["bass"] = max(a["bass"], c["bass"])
                a["n"] += c["n"]
                a["merged"] = True
                continue
            out.append(dict(c))
        cl = out
    if budget is not None and len(cl) > budget:
        def bar_of(t):
            return int((t - DB0) / BAR)
        fixed_t = [tcue(c) for c in CUES
                   if c["track"] == "lasers"
                   and c["action"] in ("state", "gesture", "step")
                   and t0 - 0.2 <= tcue(c) <= t1 + 0.2]
        gone = set()
        for ceiling in (0.7, 0.9, 1.01):
            cand = sorted([k for k, c in enumerate(cl)
                           if c["n"] <= 2 and c["lvl"] < ceiling
                           and not c.get("merged")],
                          key=lambda k: (cl[k]["lvl"], cl[k]["t"]))
            for k in cand:
                if len(cl) - len(gone) <= budget:
                    break
                if k in gone or (k - 1) in gone or (k + 1) in gone:
                    continue
                b = bar_of(cl[k]["t"])
                nbar = sum(1 for q, c in enumerate(cl)
                           if q not in gone and bar_of(c["t"]) == b) \
                    + sum(1 for f in fixed_t if bar_of(f) == b)
                if nbar <= 9:
                    continue
                keep = sorted([c["t"] for q, c in enumerate(cl)
                               if q not in gone and q != k] + answered)
                t = cl[k]["t"]
                prev = max([x for x in keep if x < t] or [t0 - 10.0])
                nxt = min([x for x in keep if x > t] or [t1 + 10.0])
                if nxt - prev > 0.68:
                    continue
                gone.add(k)
        cl = [c for k, c in enumerate(cl) if k not in gone]
        if len(cl) > budget:
            print("  NOTE %s: %d ticks over budget %d (nothing more is "
                  "removable without a loud note or a hole)"
                  % (name, len(cl), budget))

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
    capped_starts = sorted(
        {a for a, _b, _p, _y in tall_spans(t0, t1) if t0 < a <= t1}
        | {tcue(c) for c in CUES
           if c["track"] == "lasers" and c["action"] == "state"
           and float((c["params"].get("spin") or {}).get("v", 0.0) or 0.0) > 0.0
           and t0 < tcue(c) <= t1})
    size_ts = sorted([c["t"] for c in cl if bass in c["lanes"]]
                     + size_instants(t0, t1) + capped_starts)
    gates = gate_instants(t0, t1)
    written = []
    gi, xi, si, wi, pi, qi = gate_start, 0, 0, 0, 0, 0
    pat_ts = []

    def pat_free(t, dur):
        return pat_clear(t, dur, pats + pat_ts)

    def pat_dur(t, cap):
        nxt = min([a - CHOP_MIN_S for a, _ in pats + pat_ts if a > t + 1e-6]
                  + [x for x in size_ts if x > t + 1e-6] or [t + cap])
        d = min(cap / 1000.0, nxt - t - 0.006)
        return round(d * 1000.0, 1)

    def snap_ok(t, shape):
        if not (tall(shape)
                and base_size(t) > flat_cap(base_y(t)) + 0.005):
            return True
        run = size_running(t)
        if run is not None and (run[0]["action"] != "step"
                                or t - run[1] - 0.006 < 0.050):
            return False
        nxt = min([x for x in size_instants(t, t + 1.0) if x > t + 1e-6]
                  or [t + 10.0])
        return (nxt - t - 0.006) * 1000.0 >= CHOP_MIN_MS - 1.0

    for c in cl:
        t = c["t"]
        b = int((t - DB0) / BAR)
        slot = int(round((t - DB0 - b * BAR) / B16))
        who = "+".join(sorted(c["lanes"]))
        sh = shapes_at(t)
        if bass in c["lanes"]:
            want_chop = bass_cycle[wi % len(bass_cycle)] == "p"
            wi += 1
            tg = chop_target(t, sh, "bass") if want_chop else None
            if tg and not in_any(t, pat_busy) and pat_free(t, CHOP_MIN_S):
                shape = tg[pi % len(tg)]
                pi += 1
                dur = pat_dur(t, chop_ms)
                c_ = None
                if dur >= CHOP_MIN_MS - 1.0:
                    c_ = pchop(T(t), "tick %s bar %d slot %d: %s -> SHAPE "
                                     "CHOP %s -> %s for %.0f ms (bass lvl "
                                     "%.2f)"
                               % (name, b, slot, who, base_pattern(t), shape,
                                  dur, c["bass"]),
                               shape, dur, onsets=bass, required=False)
                if c_ is not None:
                    dur = float(c_["params"]["dur_ms"])
                    pat_ts.append((t, t + dur / 1000.0))
                    written.append([t, "pattern", "both", None])
                    continue
            nxt = min([s for s in size_ts if s > t + 1e-6] or [t + 0.200])
            dur = min(0.200, nxt - t - 0.006)
            if in_any(t, size_busy):
                dur = 0.0        # a re-hit's own aperture pulse owns CH8 here
            if dur < 0.050:
                x0, sym = base_x(t)
                d = punch[xi % len(punch)]
                val = 0.5 + d if sym == "unison" else min(
                    0.47, max(0.05, x0 + d if 0.05 <= x0 + d <= 0.47
                              else x0 - d))
                xi += 1
                lstep(T(t), "tick %s bar %d slot %d: %s -> x punch %.2f -> "
                            "%.2f (%.0f bytes; no room for a stab before the "
                            "capped statement at %.3f)"
                      % (name, b, slot, who, x0, val, abs(val - x0) * 127,
                         nxt), "x", round(val, 3), 80,
                      onsets=("kick" if "kick" in c["lanes"] else "snare"))
                written.append([t, "x", "both", None])
                continue
            frames = max(2, int(dur / 0.025))
            env = [0, 1, frames - 1] if frames < 8 else [0, 2, 6]
            lvl = c["bass"]
            szs = sizes_at(t)
            val = szs[min(len(szs) - 1, int(lvl * len(szs)))]
            size_stab(T(t), "tick %s bar %d slot %d: %s -> aperture stab "
                            "%.2f (bass lvl %.2f)"
                      % (name, b, slot, who, val, lvl),
                      val, dur_ms=round(dur * 1000.0, 1), env=env, onsets=bass)
            written.append([t, "size", "both", None])
        elif "snare" in c["lanes"] \
                and snare_cycle[si % len(snare_cycle)] == "p" \
                and chop_target(t, sh, "snare") and not in_any(t, pat_busy) \
                and pat_free(t, CHOP_MIN_S) \
                and pat_dur(t, chop_ms) >= CHOP_MIN_MS - 1.0 \
                and snap_ok(t, chop_target(t, sh, "snare")[
                    qi % len(chop_target(t, sh, "snare"))]):
            si += 1
            tg = chop_target(t, sh, "snare")
            shape = tg[qi % len(tg)]
            qi += 1
            dur = pat_dur(t, chop_ms)
            c_ = pchop(T(t), "tick %s bar %d slot %d: %s -> FAMILY SNAP %s "
                             "-> %s for %.0f ms (the crack)"
                       % (name, b, slot, who, base_pattern(t), shape, dur),
                       shape, dur, onsets="snare", required=True)
            dur = float(c_["params"]["dur_ms"])
            pat_ts.append((t, t + dur / 1000.0))
            written.append([t, "pattern", "both", None])
        elif gate_crowded(t, "L" if gi % 2 == 0 else "R", gates) \
                and in_any(t, x_busy):
            if "snare" in c["lanes"]:
                si += 1
            print("  NOTE %s: tick at %.3f (%s) skipped - gate crowded and "
                  "x busy" % (name, t, who))
        elif (("snare" in c["lanes"]
               and not (snare_cycle[si % len(snare_cycle)] == "x"
                        and not in_any(t, x_busy)))
              or in_any(t, x_busy)) \
                and not in_any(t, gate_busy) \
                and not gate_crowded(t, "L" if gi % 2 == 0 else "R", gates):
            if "snare" in c["lanes"]:
                si += 1
            unit = "L" if gi % 2 == 0 else "R"
            gi += 1
            c_ = chop(T(t), "tick %s bar %d slot %d: %s -> gate chop %s "
                            "(3 frames)" % (name, b, slot, who, unit),
                      unit=unit, onsets="snare")
            written.append([t, "gate", unit, c_])
        else:
            if "snare" in c["lanes"]:
                si += 1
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
            lstep(T(t), "tick %s bar %d slot %d: %s -> x punch %.2f -> %.2f "
                        "(%.0f bytes)"
                  % (name, b, slot,
                     who if "snare" in c["lanes"] else "kick alone",
                     x0, val, abs(val - x0) * 127),
                  "x", round(val, 3), 80,
                  onsets=("kick" if "kick" in c["lanes"] else "snare"))
            written.append([t, "x", "both", None])
    return written


def emit_rests(name, t0, t1, written, every_bars=2.0, solo_first="L",
               prefer_solo=False, avoid=(), lanes=("kick", "snare", "wub")):
    """One laser rest per 2 bars, in the MUSIC'S OWN GAP: both heads out
    >= 1/8 where the rhythm leaves >= 0.42 s; else one head out half a beat
    (solo), with that head's chops handed to the other."""
    ons = sorted({t for lane in lanes
                  for t, _ in onsets(lane, t0 - 0.5, t1 + 0.5)})
    fixed = laser_instants(t0, t1)
    k, s = 0, t0
    while s + every_bars * BAR <= t1 + 1e-3:
        e = s + every_bars * BAR
        best = None
        for i in range(len(ons) - 1):
            a, b = ons[i], ons[i + 1]
            if a < s or a >= e - 0.3 or in_any(a + 0.06, avoid) \
                    or in_any(b - 0.02, avoid):
                continue
            if any(abs(a + 0.06 - f) < 0.26 for f in fixed):
                continue
            if best is None or (b - a) > best[0]:
                best = (b - a, a, b)
        if best and best[0] >= 0.42 and not prefer_solo:
            dur = min(0.5 * BEAT + 0.002, best[0] - 0.10)
            at = best[1] + 0.06
            bar = int((at - DB0) / BAR)
            lstep(T(at), "REST %s bar %d: both heads out %.0f ms in the "
                         "music's own gap (%.2f s of silence there)"
                  % (name, bar, dur * 1000, best[0]), "lit", 0,
                  round(dur * 1000.0, 1))
        elif best:
            unit = solo_first if k % 2 == 0 else ("R" if solo_first == "L"
                                                  else "L")
            other = "R" if unit == "L" else "L"
            at = best[1] + 0.06
            bar = int((at - DB0) / BAR)
            gesture(T(at), "REST %s bar %d: %s solo - %s out for half a beat "
                           "(in the music's gap)" % (name, bar, unit, other),
                    "solo", unit=unit, beats=0.505)
            for w in written:
                if w[1] == "gate" and w[2] == other \
                        and at <= w[0] < at + 0.505 * BEAT and w[3] is not None:
                    w[3]["params"]["unit"] = unit
                    w[2] = unit
        k += 1
        s = e


def swap_window(t_dark, dur, t_state, label, **st):
    """A cross-family pattern swap hidden inside a >= 1-beat dark window -
    the dark starts ON a note, the new statement sits inside it 60-90 ms
    before the note the beams come back on."""
    lstep(T(t_dark), "HIDING WINDOW: beams out %.0f ms (the cross-family "
                     "CH4/CH5 change hides here, >= 1 beat dark)"
          % (dur * 1000), "lit", 0, round(dur * 1000, 1))
    return state(T(t_state), label, lit=True, **st)


# -- the bed ----------------------------------------------------------
def void_bed(t_void, t_slam, name):
    """The bed is DARK for the whole void, as STATE (not a hold that
    releases a frame early); the room hold ends >= 110 ms before the slam
    so the white hit is four LIT frames."""
    mover_abs(T(t_void), 0.0, "VOID %s: movers dark (state) for the whole "
                              "void" % name)
    dim_state(T(t_void), "ceiling", 0.0,
              "VOID %s: ceiling dark (state)" % name)
    dim_state(T(t_void), "triangle", 0.0,
              "VOID %s: triangle dark (state)" % name)
    hold = t_slam - 0.110 - (t_void + 0.02)
    if hold > 0.1:
        cue(T(t_void + 0.02), "VOID %s: room blackout, released 110 ms "
                              "BEFORE the slam so the white hit is 4 lit "
                              "frames" % name,
            "room", "hold", {"carrier": "blackout"}, dur=round(hold, 3))


def bar1_bed(at_t, name, mover_level, prog, led, pal=None, pop_ms=400,
             rest_ceiling=0.10):
    """The bed at a slam.  `mover_level` is ABSOLUTE and is the user's
    per-drop choice: 0.0 = fully off, 0.04 = the moving silhouette."""
    cue(T(at_t), "bed %s: movers %s" % (name, prog), "movers", "program",
        {"name": prog})
    cue(T(at_t), "bed %s: movers pose auto - the heads MOVE through the drop"
        % name, "movers", "pose", {"name": "auto"})
    mover_abs(T(at_t), mover_level,
              "MOVERS IN THE DROP (the user's direction): %s at the slam"
              % ("dim 0.00 - FULLY OFF, the beams alone" if mover_level <= 0
                 else "dim %.2f - a moving SILHOUETTE under %s"
                      % (mover_level, prog)))
    accent(T(at_t), "bed %s: ceiling WHITE POP on the impact (strobe-class "
                    "exemption, <= 0.6 s)" % name, "white_pop", ["ceiling"],
           pop_ms)
    cue(T(at_t), "bed %s: ceiling %s" % (name, led), "ceiling", "program",
        {"name": led})
    dim_state(T(at_t), "ceiling", 0.25,
              "bed %s: ceiling 0 -> 0.25 (state) on the slam" % name)
    dim_state(T(at_t), "triangle", 0.25,
              "bed %s: triangle 0 -> 0.25 (state) on the slam" % name)
    if pal:
        cue(T(at_t), "bed hue %s under the new laser colour" % pal, "look",
            "palette", {"name": pal})
    dim_state(T(at_t + 0.400), "ceiling", rest_ceiling,
              "bed %s: the ceiling RESTS at %.2f for the ride so its rhythm "
              "echo (hits to 0.25) is visible" % (name, rest_ceiling))
    cue(T(at_t + 8 * B16), "bed %s: triangle dip on beat 3 (the crack)"
        % name, "triangle", "step", {"dim": "dim", "value": 0.08,
                                     "dur_ms": 80})
    cue(T(at_t + 9 * B16), "bed %s: ... and back" % name, "triangle", "step",
        {"dim": "dim", "value": 0.25, "dur_ms": 80})


CEIL_PULSE = bars_str("x-------_.......", "....x---_.......")
CEIL_PULSE_B = bars_str("..x-----_.......", "x-------_.......")
TRI_BEAT = bars_str("x_..............", "8_..............")


def drop_bed(b0, nbars, ceil=CEIL_PULSE, tri=TRI_BEAT):
    """The bed inside a drop, with the movers OFF or at the silhouette:
    the CEILING carries the rhythm echo (rests at 0.10, pulses to 0.25) and
    the triangle is the half-time heartbeat.  The ceiling lane runs on a
    3-beat cycle - L7d's odd cycle against the 4-beat bar - so the
    composite repeats every 12 beats instead of every bar."""
    ln, reps = 2, max(1, int(round(nbars / 2.0)))
    vary = {"cycle": ["A", "B", "A"],
            "B": {"lanes": {"dim": {"steps": bars_str(*CEIL_PULSE_B)}}}}
    if reps > 1:
        vary["cycle_beats"] = 3
    pattern(B(b0), "bed: the ceiling PULSES 0.10 -> 0.25 for a beat on 1 / "
                   "the and-of-2 (the rhythm echo the lasers do not play), "
                   "re-phased every 3 beats - the odd cycle against the bar",
            "ceiling", ln, reps,
            {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str(*ceil)}},
            vary=vary)
    pattern(B(b0), "bed: triangle heartbeat - a 16th on 1, the half-time "
                   "skeleton", "triangle", ln, reps,
            {"dim": {"base": 0.06, "hit": 0.25, "steps": bars_str(*tri)}})


def hero(b0, nbars, why, led=None):
    """The bed DUCKS under a laser hero statement - as STATE on ceiling and
    triangle (the movers are already off or at the silhouette inside a
    drop), restored at its last frame."""
    t0, t1 = tb(b0), tb(b0 + nbars)
    dim_state(T(t0), "ceiling", 0.08,
              "HERO %s: ceiling ducks to 0.08 (state)" % why)
    dim_state(T(t0), "triangle", 0.08,
              "HERO %s: triangle ducks to 0.08 (state)" % why)
    if led:
        cue(T(t0), "HERO %s: ceiling %s" % (why, led), "ceiling", "program",
            {"name": led})
    dim_state(T(t1), "ceiling", 0.10,
              "HERO %s ends: ceiling back to its ride rest 0.10" % why)
    dim_state(T(t1), "triangle", 0.25,
              "HERO %s ends: triangle back to 0.25" % why)


# ======================================================================
# THE MEASURED INSTANTS (annex landmarks + sub_events + lanes, verbatim)
# ======================================================================
T_SLAM1 = 68.9360      # annex `drop1`: the 50 % crossing, bar 26 - 13.4 ms
T_PICK1 = 68.7640      # annex `drop1_pickup`: one 16th before the slam
T_SLAM2 = 101.8600     # DROP 2, authored to the snare (bar 38 - 4 ms)
T_SLAM3 = 167.7310     # annex `drop3`: bar 62 + 38.7 ms - the slam DRAGS
T_KILLA = 57.978       # kill_void_a: nothing below 450 Hz for a whole bar
T_KILLB = 156.7209     # kill_void_b: its twin, mel corr 0.985
T_PREDROP2 = 99.1209   # predrop2_kill: 20-120 Hz -28.7 dB
T_HOLE2 = (99.541, 100.712)   # the 1.17 s hole, the deepest in the track
T_DROP1END = 90.8923
T_D3LAST = 188.9490    # the last kit hit of the track
T_D3SUBCUT = 189.3810  # the sub is cut on the 1/32
T_OUTRO = 189.6351     # the drums stop dead at the bar line
T_FINALCUT = 206.0923  # everything stops

# ======================================================================
# HEADER
# ======================================================================
HEADER = {
    "_README": [
        "CRANKDAT & NGHTMRE - TYPE SH*T (feat. Duke Deuce): a laser-forward,",
        "note-resolution timecode show authored FROM SCRATCH against",
        "RL-BRIEF (L1-L18), CHOREO_PROCESS.md, AUTHORING.md and the verified",
        "annex docs/shows/crankdat_type_shit_timeline.json. 87.500 BPM 4/4,",
        "downbeat0 +0.3780 s (the master carries a 2/16 pickup and was NOT",
        "trimmed to its downbeat), 76 bars, 212.857 s. authority: exclusive -",
        "from LOCKED_HARD to the end nothing the show did not write may",
        "change the room.",
        "",
        "THE ORGANISING IDEA IS DYNAMIC RANGE (the user, 2026-08-22): 'the",
        "lasers should be somewhat de-emphasized during other parts of the",
        "show. Think slower movement, calmer, gradients/tunnels/planes or off",
        "sometimes. Then the bright fans, beams, chops and scanning come",
        "during the drops.' So the three drops keep the whole arsenal - the",
        "drop template frame by frame, 8-11 laser events per bar, per-note",
        "CH4/CH5 chops on the transcribed onsets, gate chops, x punches, the",
        "fan bounce, bursts, crossed heroes - and EVERY OTHER SECTION is one",
        "sustained statement that moves over BARS: a seg16/seg32 gradient",
        "flowing through a two_lines TUNNEL in the intro, a dashed-line PLANE",
        "pair through verse A, a picture-frame and its arches through the",
        "builds, a seg32 river through verse B, and REAL DARKNESS - the two",
        "kill_void bars (annex bars 22 and 58, the only instants in the track",
        "with nothing below 450 Hz) are LASERS OFF for their whole bar, the",
        "1.17 s pre-DROP-2 starve is lasers off, and the outro tail is dark",
        "for two bars before one last plane and the final cut.",
        "",
        "MOVERS INSIDE THE DROPS (the user's mix, one choice per drop, and",
        "consecutive drops differ): DROP 1 dim 0.00 - fully off, the beams",
        "alone. DROP 2 dim 0.04 - a moving SILHOUETTE on `prism_rake` (the",
        "prism program; MidMovingHead.set_prism inverts the band and",
        "finalize() re-clamps it, so a show cannot command a mid head into a",
        "banned band). DROP 3 dim 0.00 for bars 1-4 and 0.04 on",
        "`gobo_scatter` (the GOBO ring open/dots/lines/break/star, clamped",
        "to gobo <= 127) for bars 5-8. Outside the drops the movers keep",
        "their authored 0.10 bed and their rhythm chases.",
        "",
        "Shape plan (the bench wheel, 85 verified entries with a desc each):",
        "calm passages are PLANES and TUNNELS - two_lines, dashed_line, line,",
        "line_with_endpoints, picture_frame, octagon, x_cross, 16_dots - and",
        "each drop has its own chop FAMILY which CARRIES at least two of its",
        "bars while the fan is the accent it chops back to:",
        "  DROP 1 THE SLABS  wide_rectangle / two_wide_rectangles /",
        "                    line_of_squares / four_squares",
        "  DROP 2 THE BLADES hourglass / diamond / plus / thin_plus",
        "  DROP 3 THE RINGS  two_dotted_circles / finer_dotted_circle /",
        "                    dashed_semicircle / circle_with_points/snowflake",
        "Pairwise overlap of the three sets is EMPTY. A chop never crosses an",
        "extent family; every cross-family change hides in a >= 1 beat dark.",
        "",
        "Colour plan: COOL and gradient outside (slate blue/cyan with the",
        "seg8 / seg16 / seg32 banks as rivers), HOT at the drops - DROP 1",
        "red/yellow (ember), DROP 2 green/cyan (acid), DROP 3 pink/red",
        "(siren). White only ever appears as a <= 4-frame hit.",
        "",
        "Three laser layers wherever the music is dense: a STATEMENT",
        "(lasers.state) that changes every 2 bars inside a drop; a GESTURE",
        "lane (wipes through each other at the measured 0.6 span/beat,",
        "stairs, the FAN BOUNCE, yflip cuts, 8 Hz bursts, 3-frame black",
        "stabs, solos, un-crosses); and a TICK lane derived from the",
        "transcribed kick / snare / wub onsets of the annex - every onset",
        "cluster (+-1/32) the gesture layer has not already answered gets ONE",
        "laser event placed ON the sound. Each tick DECLARES the lane it",
        "answers (`onsets`) so L7b prices it against the music's own",
        "histogram instead of the bar grid.",
        "",
        "THE RIDDIM SUB IS NOT IN ANY LANE. It sits at 37.7-40.4 Hz (Eb1),",
        "below the wub lane's 90-300 Hz mix band and below its 45-300 Hz stem",
        "band, so not one of the drops' void -> re-entry pairs appears in a",
        "published lane. The annex ships the measured replacement,",
        "`sub_events` (82 events with their void length and floor), and every",
        "internal void and re-hit in this show is authored to it: DROP 1's",
        "75.809 (0.461 s void) and 81.480 (1.238 s void, the biggest re-entry",
        "in the drop), DROP 2's stutter entry and 115.843, DROP 3's 174.776,",
        "179.072, 180.447 (1.237 s) and 185.773 (the largest drag in the",
        "track, +80.7 ms).",
        "",
        "Every impact is authored to the SOUND, not the bar line: DROP 1",
        "PUSHES (68.9360 = bar 26 - 13.4 ms), DROP 3 DRAGS (167.7310 = bar 62",
        "+ 38.7 ms) - 52 ms of difference between two entries that are",
        "otherwise the same music, and DROP 1 has a pickup 16th (68.7640)",
        "that DROP 3 does not.",
        "",
        "Bar-by-bar cue sheet with a WHY column:",
        "docs/shows/crankdat_type_shit_show.md. Built by a deterministic",
        "script (the tick layer is derived from the transcription); the JSON",
        "is the authority.",
    ],
    "song": "Crankdat & NGHTMRE - TYPE SH*T (feat. Duke Deuce)",
    "source_file": "music/Crankdat - Type Shit.wav",
    "duration_s": DUR,
    "notes": ("v1.0 (2026-08-22, author_typeshit). Authored from scratch under "
              "the user's DYNAMIC RANGE direction: the drops keep the full "
              "arsenal (8-11 laser ev/bar, the drop template, per-note chops, "
              "scanning, fans, the fan bounce) and every non-drop section is "
              "one sustained gradient / plane / tunnel that moves over bars, "
              "with real darkness in it - the two kill_void bars, the 1.17 s "
              "pre-DROP-2 starve and two bars of the outro tail are lasers "
              "off entirely. Movers per drop: 0.00 (D1, off) / 0.04 prism "
              "silhouette (D2) / 0.00 then 0.04 gobo silhouette (D3). "
              "authority exclusive, bed regime A at 0.25 with the movers on "
              "their 0.10 bed outside the drops, lasers pinned arm on + dim "
              "1.0. Three ranked drops (68.936 pushing, 101.860, 167.731 "
              "dragging), every impact a sequence with its own bar-1 word, "
              "every internal void authored to the annex's measured "
              "sub_events, a laser rest every 2 bars in the music's own gaps, "
              "and the bed dark through every void."),
    "profile": "dubstep_bass",
    "authority": "exclusive",
    "bed": {"regime": "A", "level": 0.25},
    "strobe_budget_s": 16.0,
    "laser_palettes": {
        "slate": {"c1": "blue",  "c2": "cyan",   "bed_hue_deg": 215},
        "frost": {"c1": "cyan",  "c2": "blue",   "bed_hue_deg": 195},
        "ember": {"c1": "red",   "c2": "yellow", "bed_hue_deg": 25},
        "acid":  {"c1": "green", "c2": "cyan",   "bed_hue_deg": 160},
        "siren": {"c1": "pink",  "c2": "red",    "bed_hue_deg": 340},
        "dusk":  {"c1": "blue",  "c2": "pink",   "bed_hue_deg": 250},
    },
    "lanes_file": "crankdat_type_shit_timeline.json",
    "_lane_map": ["section -> {transcribed lane: the laser dimension it OWNS}.",
                  "A lane may drive a second dimension in alternation (the",
                  "bass answers on size OR pattern, the crack on gate OR",
                  "pattern OR x, per an uneven cycle); the table names the",
                  "dimension each lane OWNS, so no two lanes share one (L5)."],
    "lane_map": {
        "intro": {"vocal": "size"},
        "verse_a": {"snare": "size"},
        "build_a": {"lead": "size", "snare": "gate"},
        "riser_a": {"kick": "size", "snare": "gate"},
        "drop1": {"wub": "size", "snare": "gate", "kick": "x"},
        "break_mid": {"vocal": "size"},
        "starve_b": {"kick": "size", "snare": "gate"},
        "drop2": {"wub": "size", "snare": "gate", "kick": "x"},
        "verse_b": {"snare": "size"},
        "build_b": {"lead": "size", "snare": "gate"},
        "riser_b": {"kick": "size", "snare": "gate"},
        "drop3": {"kick": "size", "snare": "gate", "lead": "x"},
        "outro_tail": {"vocal": "size"},
    },
    "grid": {
        "_": ("Verbatim from the annex bpm block. 87.500 BPM constant, "
              "proven by five independent methods (envelope comb in five "
              "windows; a 1/16-lattice circular resultant on three "
              "independent onset sets; a 16-impact structural regression "
              "over 160.2 s -> 87.5073 +- 0.0044; a 1464-attack drums-stem "
              "regression -> 87.5025; mix-envelope autocorrelation). 1.7 ms "
              "of phase spread over 45-195 s. downbeat0 0.3780 s: the master "
              "is NOT trimmed to its downbeat - 33.6 ms of silence, first "
              "audible sample 0.0341 s, a 343 ms (2/16) pickup."),
        "bpm": BPM, "downbeat0_s": DB0, "beats_per_bar": 4, "constant": True,
    },
    "hard_lock": {
        "_": ["The annex's 22 fingerprint_landmarks, verbatim. All 22 confirm",
              "through four room realisations (worst margin +0.135 at 22 dB",
              "SNR). Modelled arm time 2.995 s - 66 s before DROP 1 - off the",
              "2.4351 anchor, the first low-end event in a file whose first",
              "2.4 s carry none.",
              "confirm_n 1: one strong confirm of an anchor whose rival scan",
              "returns 0.594 is the second independent verification, and the",
              "ladder has no desert longer than 12 s until the drops."],
        "confirm_n": 1, "tol_ms": 60,
        "anchors": [],          # filled from the annex below
    },
    "sections": [],             # filled below
}
for _a in TL["fingerprint_landmarks"]:
    HEADER["hard_lock"]["anchors"].append(
        {"t": round(float(_a["t"]), 4), "feature_note": _a["note"][:400]})

HEADER["sections"] = [
    {"name": "pins", "kind": "void", "from": B(0), "to": B(1),
     "note": "bar 0 - one bar of top-only stabs with no sub at all, and the "
             "show cannot reach LOCKED_HARD before 2.995 s anyway. It holds "
             "the pins (arm / dim 1.0 / the authored cue) and R's one "
             "explicit room angle, and the lasers are DARK for all of it"},
    {"name": "intro", "kind": "intro", "from": B(1), "to": B(8),
     "note": "one bar of top-only stabs then 7 bars of Eb sub drone under a "
             "filtered top - the darkest section in the track. ONE statement: "
             "a two_lines TUNNEL carrying a seg16 gradient that flows and "
             "breathes over bars, resting dark for 2.5 bars in the middle"},
    {"name": "intro_fill", "kind": "build", "from": B(8), "to": B(9),
     "note": "one bar of drum fill closing the intro (kick 4 / snare 3 / lead "
             "5); the last beat is the dark window the verse's cross-family "
             "change hides in"},
    {"name": "verse_a", "kind": "verse", "from": B(9), "to": B(17),
     "note": "Duke Deuce over the full kit. CALM: one dashed-line PLANE pair "
             "on a seg8 river, breathing on size over two bars at a time, "
             "with a 1.25-bar rest at bar 14 - 1.4 laser ev/bar against the "
             "drops' 10"},
    {"name": "build_a", "kind": "build", "from": B(17), "to": T(T_KILLA),
     "note": "bass stem muted, snare lane 14-16/bar. The BODY is two bars: "
             "one size breath and then a whole bar of darkness. The last two "
             "bars are the approach and accelerate"},
    {"name": "kill_a", "kind": "void", "from": T(T_KILLA), "to": B(22),
     "note": "annex bar 22 - NOTHING BELOW 450 Hz for a whole bar, the most "
             "obviously licensed 'lasers off' bar in the first half. Lasers "
             "off, bed dark"},
    {"name": "riser_a", "kind": "build", "from": B(22), "to": T(T_SLAM1),
     "note": "3 bars of noise+sub riser. Body bar 22 is two slow events; bars "
             "23-24 are the approach, ending in the void that the slam comes "
             "out of"},
    {"name": "drop1", "kind": "drop", "rank": 1, "from": T(T_SLAM1),
     "to": B(33),
     "note": "THE FIRST SLAM, and it PUSHES (68.9360 = bar 26 - 13.4 ms), out "
             "of a pickup 16th at 68.7640. Family THE SLABS. MOVERS FULLY OFF"},
    {"name": "break_mid", "kind": "breakdown", "from": B(33), "to": B(36),
     "note": "bass stem out, the rap runs unbroken 90.3-101.8. Lasers: one "
             "seg32 tunnel for three bars and then a 0.9-bar rest - 0.67 "
             "laser ev/bar"},
    {"name": "starve_b", "kind": "build", "from": B(36), "to": T(T_SLAM2),
     "note": "the pre-DROP-2 starve: <150 Hz under -30 dBFS for 1.17 s, "
             "median -62.8 dBFS, the deepest hole in the track. LASERS OFF "
             "for the hole, then three white stutter stabs on the annex's "
             "measured sub re-entries and the void"},
    {"name": "drop2", "kind": "drop", "rank": 2, "from": T(T_SLAM2),
     "to": B(45),
     "note": "the highest section sub level in the track (48.1 dB); the entry "
             "bar is a stutter edit and the sustained body starts at bar 38 "
             "step 8. Family THE BLADES. MOVERS 0.04 SILHOUETTE on prism_rake"},
    {"name": "verse_b", "kind": "verse", "from": B(45), "to": B(53),
     "note": "the half-time verse under a closed filter - the longest "
             "continuous vocal in the track (23.4 s). CALM: two line PLANES "
             "on a seg32 river with a 2-bar rest"},
    {"name": "build_b", "kind": "build", "from": B(53), "to": T(T_KILLB),
     "note": "build A re-cut (raw correlation 0.620). Same law, different "
             "vocabulary: the arches instead of the frame, a stairs ladder "
             "instead of a wipe"},
    {"name": "kill_b", "kind": "void", "from": T(T_KILLB), "to": B(58),
     "note": "the twin of bar 22 (mel corr 0.985 over the whole 4-bar block). "
             "Lasers off, bed dark - but the triangle keeps one heartbeat, so "
             "the two kills are not the same silence"},
    {"name": "riser_b", "kind": "build", "from": B(58), "to": T(T_SLAM3),
     "note": "riser A re-cut to the sixteenth. Adds the rank-3 PRE-HIT FLASH "
             "(2 frames of white on the last 8th) before a 0.51 s void"},
    {"name": "drop3", "kind": "drop", "rank": 3, "from": T(T_SLAM3),
     "to": B(69),
     "note": "the loudest section in the track (RMS 0.5202) and it DRAGS "
             "(167.7310 = bar 62 + 38.7 ms). DROP 1 re-cut - the MUSIC "
             "repeats, the lasers may not (L7c). Family THE RINGS. MOVERS OFF "
             "for bars 1-4, then a 0.04 GOBO silhouette on gobo_scatter"},
    {"name": "outro", "kind": "breakdown", "from": B(69), "to": B(71),
     "note": "the drums stop dead on the bar line (drums stem -6.7 -> -49.2 "
             "dBFS); vocal only over a decaying sub. The lasers fall WITH the "
             "music and stay out"},
    {"name": "outro_tail", "kind": "ambient", "from": B(71), "to": B(75),
     "note": "4 bars with NO low end at all. Two bars of darkness, then one "
             "last blue plane at the bottom of the band for the closing "
             "vocal"},
    {"name": "tail", "kind": "outro", "from": B(75), "to": T(DUR),
     "note": "annex bar 76 - everything stops (-42.1 dB of 20-120 Hz). The "
             "lasers cut ON it; reverb tail to 208.926 and then 3.93 s of "
             "digital silence. Ends dark"},
]

# ======================================================================
# BAR 0 - THE PINS (never change)
# ======================================================================
cue(B(0), "laser pin: arm", "lasers", "arm", {"on": True})
cue(B(0), "laser pin: dim 1.0 - a GATE, not a level (L3); CH1 is binary "
          "(0/235), so 0.5 and 1.0 are byte-identical and every darkness in "
          "this show is a gate event or lit:false",
    "lasers", "dim", {"level": 1.0})
cue(B(0), "laser pin: the authored cue owns the beams for the whole show",
    "lasers", "cue", {"name": "authored"})
dim_state(B(0), "movers", 0.25,
          "bed: movers to %d %% (the user's decision; written against 0.25 "
          "and scaled at the one place a cue is emitted so every dip keeps "
          "its proportion)" % int(round(MOVER_BED * 100)))
dim_state(B(0), "ceiling", 0.25,
          "bed: ceiling to 25 % HARD - only strobe-class accents exempt")
dim_state(B(0), "triangle", 0.25, "bed: triangle to 25 % HARD")
cue(B(0), "floor: the look holds under exclusive authority; deep is the "
          "quietest", "look", "look", {"name": "deep"})
cue(B(0), "bed hue for the slate intro: ocean (blue, analogous to the cyan "
          "gradient, darker)", "look", "palette", {"name": "ocean"})

# ======================================================================
# S0  INTRO  bars 0-8  (0.378 - 22.321)   ONE TUNNEL, AND A REAL REST
# ======================================================================
# Bar 0 is one bar of top-only stabs with no sub at all and the show cannot
# be locked before ~2.995 s anyway (the 2.4351 anchor + SIG_POST_S), so the
# lasers stay DARK for it: the first thing the room sees is the sub drone.
state(T(3.1209), "3.1209 (bar 1, the SUB DRONE enters: <150 Hz +27.6 dB "
                 "while 8-16 kHz falls 6.7 dB): ONE statement for the whole "
                 "intro - a TWO_LINES tunnel (two parallel horizontal lines, "
                 "the plane/tunnel reading the direction asks for) carrying "
                 "the SEG-16 gradient with a slow forward flow. Tall shape, "
                 "so it sits at the TOP of the band where its extent cap is "
                 "0.50; size 0.26 and it BREATHES over bars, not beats",
      unit="both", lit=True, pattern="two_lines", color="seg16", flow=0.18,
      size=0.26, x=0.5, y=Y_TOP, angle=0.0, yflip=0, wave=0.0, draw=0,
      symmetry="unison", palette="slate")
state(B(0), "R draws every asymmetric shape at CH10 0 (under mirror the "
                 "engine hands R the complement angle 127 = 180 deg; until "
                 "the rig check says which way R is hung, give it one "
            "explicit room angle and never write `angle` in a later "
            "`both` statement)", unit="R", angle=0.0)
rest(T(11.3494), "bars 4-6.5: THE INTRO RESTS. 2.5 bars of room-dark under "
                 "the drone while the vocal carries it - the direction "
                 "licenses 'lasers off entirely' for whole passages, and the "
                 "darkness here is what the intro fill is measured against",
     18.2066 - 11.3494)
state(T(18.1500), "bar 6.5: the tunnel returns inside the rest, narrower, "
                  "colder and finer - SEG-32 at size 0.34, flow 0.24. Three "
                  "laser events in eight bars, and the movement in between "
                  "is the gradient's own forward flow (CH3 texture, not an "
                  "authored tick)",
      unit="both", lit=True, color="seg32", size=0.34, flow=0.24)
cue(B(0), "bed: movers silhouette behind the booth (pose sky) under the "
          "intro", "movers", "pose", {"name": "sky"})
cue(B(0), "bed: movers ambient wash", "movers", "program",
    {"name": "ambient_wash"})
cue(B(0), "bed: ceiling breathes", "ceiling", "program", {"name": "breathe"})
pattern(B(0), "bed: movers breathe 0.06-0.16 under the intro stabs and the "
              "drone (a silhouette, not a look)", "movers", 2, 4,
        {"dim": {"base": 0.06, "hit": 0.16,
                 "steps": bars_str("x---------------", "6---------------")}},
        vary={"cycle": ["A", "B", "A", "B"],
              "B": {"lanes": {"dim": {"steps": bars_str("8---------------",
                                                        "4---------------")}}}})
cue(T(2.4351), "bed: the intro stab (the first low-end event in the file, "
               "+32.4 dB of 20-120 Hz) - the ceiling answers it while the "
               "lasers are still dark", "ceiling", "step",
    {"dim": "dim", "value": 0.25, "dur_ms": 300})
cue(T(2.7351), "bed: ... and back", "ceiling", "step",
    {"dim": "dim", "value": 0.10, "dur_ms": 300})
pattern(B(1), "bed: ceiling swells on the bar line every two bars under the "
              "drone", "ceiling", 2, 3,
        {"dim": {"base": 0.08, "hit": 0.22,
                 "steps": bars_str("x-------_.......", "................")}})
onset_lane(B(1), "bed: the triangle flickers on one syllable in four (the "
                 "vocal lane) - the voice is the only rhythm here",
           "triangle", 7, "vocal",
           {"dim": {"base": 0.05, "hit": 0.20, "steps": "x..."}})
for _b in range(0, 8):
    plan(_b, section="pins" if _b == 0 else "intro",
         statement={0: "DARK (one bar of top-only stabs; the show cannot lock "
                       "before 2.995 s)",
                    1: "3.1209: ONE TWO_LINES TUNNEL, seg16 gradient, flow "
                       "0.18, size 0.26 at the top of the band",
                    4: "REST - 2.5 bars of room-dark",
                    6: "18.15: SEG-32, size 0.34 (a finer gradient inside "
                       "the rest)",
                    7: "held into the fill"}.get(_b, "held"),
         ticks="-",
         gestures={4: "the 2.5-bar rest begins", 6: "the tunnel returns"}
         .get(_b, "-"),
         bed="movers sky silhouette breathing 0.06-0.16; ceiling answers the "
             "2.4351 stab and swells every 2 bars; triangle flickers on the "
             "vocal lane",
         why="The quiet the drops are measured against: ONE sustained "
             "statement, a gradient flowing through a tunnel, size breathing "
             "over BARS, and 2.5 bars of real darkness. 0.38 laser ev/bar "
             "against the drops' 10")

# ======================================================================
# S1  INTRO FILL  bar 8  (22.321 - 25.064)
# ======================================================================
size_stab(T(on("kick", 8, 8)), "the fill's first kick (bar 8 slot 8 - the "
                               "fill IS the second half of the bar): one "
                               "aperture stab 0.46 -> 0.30, the tunnel "
                               "contracts", 0.30, 200, onsets="kick")
chop(T(on("snare", 8, 10)), "the fill's crack at slot 10: a 3-frame gate "
                            "chop on L", unit="L", onsets="snare")
rest(T(24.2000), "THE HIDING WINDOW: beams out 0.864 s (>= 1 beat) so verse "
                 "A's cross-family change (two_lines is the fanlike family, "
                 "the dashed line is the LINE family - CH8 and CH14 both snap "
                 "on that switch) happens in the dark, ending AT the verse's "
                 "first full-kit bar", 25.0637 - 24.2000)
plan(8, section="intro_fill",
     statement="the tunnel contracts to 0.30; the last beat is DARK (the "
               "hiding window)",
     ticks="kick slot 8 -> aperture stab; snare slot 10 -> gate chop L (on "
           "the transcribed onsets)",
     gestures="the 0.86 s hiding window into verse A",
     bed="movers breathe; ceiling swell; triangle on the vocal",
     why="One bar of drum fill closes the intro: three ticks announce that "
         "the kit exists, and the beat of darkness at the end is where the "
         "cross-family shape change hides (L8) - it also makes the verse's "
         "arrival an arrival")


# ======================================================================
# S2  VERSE A  bars 9-16  (25.064 - 47.007)   ONE PLANE PAIR, BREATHING
# ======================================================================
state(T(24.9900), "verse A's statement, built INSIDE the hiding window: the "
                  "tunnel becomes a PLANE PAIR - the DASHED LINE (geo 216, "
                  "the LINE extent class: flat, no height of its own) "
                  "mirrored at x 0.30/0.70, low in the band at y 0.55 where "
                  "a flat shape does not reach the ceiling, carrying the "
                  "SEG-8 bank with a slow forward flow. It holds for eight "
                  "bars and only its SIZE and its x drift move",
      unit="both", lit=True, pattern="dashed_line", color="seg8", flow=0.16,
      size=0.62, x=0.30, y=Y_CALM, symmetry="mirror")
lstep(T(27.8066), "bar 10: the planes BREATHE open 0.62 -> 0.82 over two "
                  "bars (5.49 s of CH8) - the only thing moving",
      "size", 0.82, 2743.0, env=[28, 14, 67])
gesture(T(30.5494), "bar 11: STAIRS ROUND TRIP - the pair drifts out to "
                    "x 0.48 and back to 0.30 over a whole bar in 16 discrete "
                    "holds (0.09 span/beat, a seventh of the measured travel "
                    "cap). It starts AND lands on the statement's own x, so "
                    "nothing snaps",
        "stairs_rt", beats=4.0, steps=16, **{"from": 0.30, "to": 0.48})
lstep(T(33.2923), "bar 12: the planes breathe back 0.82 -> 0.58 over two "
                  "bars", "size", 0.58, 2743.0, env=[28, 14, 67])
size_stab(T(on("snare", 12, 12)), "verse A tick 1 of 2: the loudest crack of "
                                  "bar 12 gets ONE aperture stab (0.58 -> "
                                  "0.72). Two ticks in eight bars is the "
                                  "whole tick layer here", 0.72, 200,
          onsets="snare")
state(T(36.0351), "bar 13: the river changes bank - SEG-16 (a finer "
                  "gradient) and the pair widens to x 0.36. A colour event "
                  "per four bars, and it is a STATEMENT, not a stab",
      unit="both", color="seg16", x=0.36, flow=0.20)
lstep(T(38.0000), "bar 13 end: one more breath 0.58 -> 0.74 into the rest",
      "size", 0.74, 700.0, env=[0, 8, 20])
rest(T(38.7780), "bars 14-15.25: VERSE A RESTS. 1.25 bars of room-dark under "
                 "the densest rap bars in the section - the hole the build is "
                 "measured against", 42.2066 - 38.7780)
state(T(42.1500), "bar 15.25, inside the rest: the planes return as LINE "
                  "WITH ENDPOINTS (edge 0, the same LINE family - a bright "
                  "point at each end of each plane), on SEG-32, size 0.66",
      unit="both", lit=True, pattern="line_with_endpoints", color="seg32",
      size=0.66, flow=0.24)
lstep(T(42.2066), "bar 15: the planes contract 0.66 -> 0.50 over two bars as "
                  "the verse closes", "size", 0.50, 2743.0, env=[28, 14, 67])
gesture(T(44.2637), "bar 16: STAIRS ROUND TRIP inward - the pair converges "
                    "to x 0.20 and back over a bar in 12 holds (0.08 "
                    "span/beat). The room gets smaller before the build",
        "stairs_rt", beats=4.0, steps=12, **{"from": 0.36, "to": 0.20})
size_stab(T(on("snare", 16, 14)), "verse A tick 2 of 2: the last crack "
                                  "before the sub kill", 0.66, 200,
          onsets="snare")
rest(T(46.2646), "46.2646: THE HIDING WINDOW into build A (0.742 s, >= 1 "
                 "beat) - the LINE family gives way to the PICTURE FRAME "
                 "(the fanlike family), a cross-family CH4/CH5 change that "
                 "snaps CH8 and CH14 in the same frame and must not be seen. "
                 "It ends AT the build's downbeat, and the annex's own "
                 "sub_kill_a (46.6646, the bass stem muted an 8th before bar "
                 "18) happens inside it", 47.0066 - 46.2646)
cue(B(9), "bed: movers crossover under the verse", "movers", "program",
    {"name": "crossover"})
cue(B(9), "bed: movers pose auto", "movers", "pose", {"name": "auto"})
cue(B(9), "bed: ceiling row_tide", "ceiling", "program", {"name": "row_tide"})
cue(B(9), "bed hue voltage under the blue/cyan gradient", "look", "palette",
    {"name": "voltage"})
pattern(B(9), "bed: the rhythm echo the lasers are NOT playing - movers dip "
              "0.25 -> 0.08 for a 16th on an off-beat 8th, one dip per bar, "
              "alternating position", "movers", 2, 4,
        {"dim": {"base": 0.25, "hit": 0.08,
                 "steps": bars_str("..x_............", "..........x_....")}},
        vary={"cycle": ["A", "B", "A", "B"],
              "B": {"lanes": {"dim": {"steps": bars_str("......x_........",
                                                        "..x_............")}}},
              "cycle_beats": 3})
pattern(B(9), "bed: the ceiling pulses 0.10 -> 0.25 for a beat on 1 / the "
              "and-of-2", "ceiling", 2, 4,
        {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str(*CEIL_PULSE)}})
pattern(B(9), "bed: triangle - the half-time heartbeat", "triangle", 2, 4,
        {"dim": {"base": 0.06, "hit": 0.25, "steps": bars_str(*TRI_BEAT)}})
for _b in range(9, 17):
    plan(_b, section="verse_a",
         statement={9: "25.0637: DASHED-LINE PLANE PAIR (geo 216), seg8 "
                       "river, x 0.30/0.70, y 0.55, size 0.62 - held eight "
                       "bars",
                    10: "breathes 0.62 -> 0.82 over two bars",
                    12: "breathes 0.82 -> 0.58",
                    13: "SEG-16 (the colour event) and x 0.36",
                    14: "REST - 1.25 bars of room-dark",
                    15: "42.15: LINE WITH ENDPOINTS on SEG-32, contracting "
                        "0.66 -> 0.50",
                    16: "converges to x 0.20 and back; 46.2646 the hiding "
                        "window into build A"}.get(_b, "held"),
         ticks={12: "one aperture stab on the bar's loudest crack",
                16: "one aperture stab on the last crack before the sub kill"}
         .get(_b, "-"),
         gestures={11: "STAIRS ROUND TRIP out to 0.48 and back (a whole bar, "
                       "16 holds)",
                   14: "the 1.25-bar rest",
                   16: "STAIRS ROUND TRIP inward to 0.20 and back"}
         .get(_b, "-"),
         bed="movers crossover, one off-beat dip per bar on a 3-beat cycle; "
             "ceiling row_tide pulsing on 1 / the and-of-2; triangle "
             "heartbeat",
         why="Duke Deuce over the full kit is the busiest music in the first "
             "half, and it gets the CALMEST light: one plane pair, a gradient "
             "river, size breathing over two bars at a time, two ticks in "
             "eight bars and a 1.25-bar hole. 1.25 laser ev/bar against the "
             "drops' 10 - the contrast IS the choreography")

# ======================================================================
# S3  BUILD A  bars 17-20  (47.007 - 57.978)   ARCHITECTURE, SLOWLY
# ======================================================================
state(T(46.9400), "build A's statement, built inside the hiding window: the "
                  "PICTURE FRAME (geo 88 - a rectangle inside a rectangle, a "
                  "tunnel you can look through) at the TOP of the band where "
                  "a tall shape's extent cap is largest (0.50), mirrored at "
                  "x 0.30, blue. The bass stem is muted for these four bars, "
                  "so the picture is architecture, not rhythm",
      unit="both", lit=True, pattern="picture_frame", color="c1", flow=0.0,
      size=0.50, x=0.30, y=Y_TOP, symmetry="mirror", palette="slate")
gesture(T(47.0066), "bar 17: ANGLE SWEEP - one half-turn over one bar. That "
                    "is rate 1.0 on the recal ladder, the SLOW end of the "
                    "measured smooth band (1.0-4.0 half-turns per bar), and "
                    "the frame is 180-degree symmetric so the sweep's return "
                    "to angle 0 is byte-visible and picture-identical. Under "
                    "mirror R counter-sweeps. STEPS = %d: the bench drove "
                    "this ladder at ONE STEP PER DMX FRAME "
                    "(laser_test.py:1126, steps = int(dur/frame)), which is "
                    "%.2f bytes of CH10 per frame - the stimulus the user "
                    "answered 'smooth (no visible stair-step)' to. The "
                    "gesture's historic default of 8 is 8 x 25 degrees of "
                    "instantaneous rotation, the ratchet the bench screened "
                    "for (critic_typeshit_v3 P0-1)" % (SWEEP_STEPS,
                                                       127.0 / SWEEP_STEPS),
        "angle_sweep", bars=1.0, to=1.0, steps=SWEEP_STEPS)
rest(T(49.7394), "bar 18: BUILD A'S BODY RESTS. A whole bar of room-dark in "
                 "the middle of a build (2.753 s - a hair over the bar so it "
                 "counts as a full bar of rest at every rounding) - the "
                 "direction's 'real darkness', and the reason the last two "
                 "bars read as an approach at all", 52.4923 - 49.7394)
# -- the approach: the last two bars, exempt from the calm cap ---------
state(T(52.4400), "bar 19 (the APPROACH begins - the last two bars of a "
                  "build are exempt from the calm cap): the frame narrows to "
                  "x 0.24 and the snare roll starts to move it",
      unit="both", lit=True, x=0.24, size=0.46)
for _sl, _v in ((1, 0.30), (5, 0.34), (9, 0.38), (13, 0.42)):
    size_stab(T(on("kick", 19, _sl)), "build A bar 19 slot %d: the frame "
                                      "pumps DOWN from the cap on the kick "
                                      "(a tall shape cannot grow past 0.50, "
                                      "so its stabs contract)" % _sl,
              _v, 160, onsets="kick")
chop(T(on("snare", 19, 6)), "build A bar 19: 3-frame gate chop on L (the "
                            "crack)", unit="L", onsets="snare")
# The wipe's ramp EXPIRES on the bar-20 kick, not at an arbitrary
# instant: `beats` is fitted to the transcribed onset, and `land` authors
# the value it resolves to, so the 65-byte x move the v1.0 file leaked
# into the light two frames after the bar line is now the room shrinking
# ON the kick (critic_typeshit_v3 P1-2).
_WA0 = on("snare", 19, 14)
_WA1 = on("kick", 20, 2)
wipe(T(_WA0), "bar 19 turnaround: WIPE-THROUGH - one both-ramp at 0.45 span "
              "over %.2f beat (the measured cap is 0.6 span/beat): under "
              "mirror L travels to house right while R travels to house left "
              "and they pass through each other. It is fitted to expire on "
              "the bar-20 kick %.3f, where its x lands as an authored cut"
              % ((_WA1 - _WA0) / BEAT, _WA1),
     beats=(_WA1 - _WA0) / BEAT, span=0.45, land=0.18,
     land_label="bar -1 slot 2, ON the transcribed kick: the wipe expires "
                "and the room SHRINKS to x 0.18 in the same frame - the "
                "approach's own contraction, authored to the sound instead "
                "of leaking out of a ramp (P1-2)")
state(T(55.2351), "bar 20 (bar -1): the frame rounds off into the OCTAGON "
                  "(a closed vault, the same extent family - a legal "
                  "same-family switch in the light) and the room shrinks to "
                  "size 0.40. The v1.0 file used the ARCH here; an arch is "
                  "an upside-down U and under `mirror` the engine hands R "
                  "the complement angle (CH10 127 = 180 deg), so it drew a U "
                  "on the right head for every lit frame of the approach. "
                  "The octagon is 8-fold symmetric: CH10 127 and CH10 0 are "
                  "the same picture, so the show stops depending on an "
                  "unmeasured rig fact (critic_typeshit_v3 P1-1)",
      unit="both", pattern="octagon", size=0.40)
gesture(T(55.2371), "55.2371 - BUILD A PEAK (broadband +15.9 dB on the bar "
                    "line): a 4-frame WHITE stab. White is the brightest "
                    "state the fixture has and this is the first time the "
                    "show spends it", "color_snap", color="white", frames=4)
burst(T(on("snare", 20, 1)), "bar -1, the and of 1: 8 Hz gate burst, "
                             "0.375 s (3 cycles) on the held vault - off the "
                             "bar line, so the window's slot histogram does "
                             "not pile onto slot 0", hz=8.0, ms=375)
for _sl, _v in ((2, 0.36), (5, 0.32), (7, 0.30)):
    size_stab(T(on("kick", 20, _sl)), "bar -1 slot %d: the vault contracts "
                                      "on the kick" % _sl, _v, 140,
              onsets="kick")
pchop(T(on("snare", 20, 8)), "bar -1 beat 3: SHAPE FLICKER - octagon -> "
                             "FOUR-POINT STAR (the compass star) for a 16th "
                             "on the crack (the same family; the bench "
                             "verified the mid-scan switch at a held 16th). "
                             "4-fold symmetric, so it reads the same way up "
                             "on both heads", "four_point_star",
      CHOP_MS, onsets="snare")
burst(T(on("snare", 20, 10)), "bar -1 beat 3.5: the second 8 Hz burst, "
                              "0.375 s - two per bar is the cap", hz=8.0,
      ms=375)
for _sl, _v in ((12, 0.28), (14, 0.24)):
    size_stab(T(on("kick", 20, _sl)), "bar -1 slot %d: the last two "
                                      "contractions - the room is as small "
                                      "as it gets" % _sl, _v, 120,
              onsets="kick")
gesture(T(on("snare", 20, 15)), "bar -1, the last 16th: a 4-frame WHITE stab "
                                "into the kill", "color_snap", color="white",
        frames=4)
cue(B(17), "bed: movers build_rise", "movers", "program",
    {"name": "build_rise"})
cue(B(17), "bed: ceiling charge (the riser)", "ceiling", "program",
    {"name": "charge"})
pattern(B(17), "bed: movers step DOWN 0.25 -> 0.10 across the build, one "
               "level per bar (the approach subtracts, and the bed must not "
               "out-count the beams - L2)", "movers", 4, 1,
        {"dim": {"base": 0.10, "hit": 0.25,
                 "steps": bars_str("x---------------", "6---------------",
                                   "5---------------", "2---------------")}})
pattern(B(17), "bed: the ceiling thins 0.25 -> 0.10 over the four bars",
        "ceiling", 4, 1,
        {"dim": {"base": 0.10, "hit": 0.25,
                 "steps": bars_str("x---------------", "7---------------",
                                   "5---------------", "3---------------")}})
dim_state(B(17), "triangle", 0.06,
          "bed: the triangle follows the muted bass out and stays there for "
          "the whole build (one cue, not a chase - the bass stem is at -56 "
          "dBFS and there is nothing for it to echo)")
for _b in range(17, 21):
    plan(_b, section="build_a",
         statement={17: "46.94: the PICTURE FRAME (geo 88) at the top of the "
                        "band, size 0.50, x 0.30, blue - one statement for "
                        "the body",
                    18: "REST - a whole bar of room-dark",
                    19: "the frame narrows to x 0.24, size 0.46 (the APPROACH "
                        "begins)",
                    20: "bar -1: the OCTAGON, size 0.40 -> 0.24"}
         .get(_b, "held"),
         ticks={19: "four aperture stabs on the transcribed kicks (DOWN from "
                    "the cap) + one gate chop on the crack",
                20: "five contractions on the kicks + a compass-star flicker "
                    "on the crack"}.get(_b, "-"),
         gestures={17: "ANGLE SWEEP, one half-turn per bar (rate 1.0 = the "
                       "SLOW end of the smooth band)",
                   18: "the 1-bar rest",
                   19: "WIPE-THROUGH 0.45 span on the turnaround",
                   20: "2 x 8 Hz bursts (0.375 s), 2 white stabs (4 frames "
                       "each)"}.get(_b, "-"),
         bed="movers build_rise stepping 0.25 -> 0.10; ceiling charge "
             "thinning; triangle follows the muted bass out",
         why=("BODY (bars 17-18): the direction says a build should arrive "
              "from quiet, so its body is ONE architectural statement moving "
              "at one half-turn per bar and then a whole bar of darkness - "
              "1.0 laser ev/bar. APPROACH (bars 19-20): the last two bars are "
              "exempt and do the accelerating - stabs on every transcribed "
              "kick, a wipe on the turnaround, then bar -1 with two real 8 Hz "
              "bursts and two white stabs into the kill")
     if _b in (17, 18) else
     "The approach: the only place in this build the event rate is allowed to "
     "climb, and it climbs into a bar with NOTHING under 450 Hz")

# ======================================================================
# S4  KILL VOID A  bar 21  (57.978 - 60.721)   LASERS OFF
# ======================================================================
rest(T(T_KILLA), "57.978 - annex bar 22, THE BIGGEST STEP IN THE FIRST HALF "
                 "(2 s 20-120 Hz -41.7 dB): one whole bar with NOTHING below "
                 "450 Hz. The lasers are OFF for all of it. This is the "
                 "single most obviously licensed 'lasers off' bar in the "
                 "track and the direction asks for exactly this",
     60.7209 - T_KILLA)
mover_abs(T(T_KILLA), 0.0, "KILL A: movers dark for the whole bar")
dim_state(T(T_KILLA), "ceiling", 0.0, "KILL A: ceiling dark")
dim_state(T(T_KILLA), "triangle", 0.0, "KILL A: triangle dark")
plan(21, section="kill_a", statement="LASERS OFF - the whole bar",
     ticks="-", gestures="the room is dark",
     bed="all three surfaces dark (state)",
     why="Annex bar 22: <150 Hz median -55.7 dBFS, 450-2000 Hz only -1.4 dB - "
         "the only instants in the track with nothing below 450 Hz are this "
         "bar and its twin at 157.224. The music turns the room off; so does "
         "the show")

# ======================================================================
# S5  RISER A  bars 22-24  (60.721 - 68.936)
# ======================================================================
state(T(60.7209), "60.7209 - RISER A: out of the dark bar the beams return "
                  "as a FAN PAIR (edge 51, flat, no extent cap) low in the "
                  "band at y 0.60, cyan, size 0.55, x 0.26. One statement, "
                  "and only its size moves for a whole bar",
      unit="both", lit=True, pattern="fan", color="c2", size=0.55, x=0.26,
      y=Y_FLAT, symmetry="mirror", flow=0.0)
lstep(T(60.7209), "bar 22 (the BODY): the fans breathe open 0.55 -> 0.78 "
                  "over the whole bar - one slow move, nothing else",
      "size", 0.78, 1714.0, env=[20, 10, 38])
# -- the approach ------------------------------------------------------
state(T(63.4637), "bar 23 (the APPROACH): the riser's second stage - the "
                  "fans narrow to x 0.20 and the transcribed kicks start "
                  "pumping them", unit="both", x=0.20, size=0.62)
for _sl, _v in ((0, 0.86), (2, 0.74), (4, 0.90), (6, 0.78), (8, 0.94),
                (10, 0.82), (12, 0.97)):
    size_stab(T(on("kick", 23, _sl)), "riser A bar 23 slot %d: the fans pump "
                                      "UP on the kick (a flat shape has no "
                                      "cap, so its stabs GROW - the inverse "
                                      "of the frame's)" % _sl, _v, 150,
              onsets="kick")
chop(T(on("snare", 23, 14)), "bar 23: 3-frame gate chop on R", unit="R",
     onsets="snare")
gesture(T(64.1494), "bar 23 beat 2: STAIRS ROUND TRIP - the pair drifts out "
                    "to x 0.42 and back over half a bar (0.16 span/beat), "
                    "starting and landing on the statement's own x",
        "stairs_rt", beats=2.0, steps=8, **{"from": 0.20, "to": 0.42})
state(T(66.2066), "bar 24 (bar -1): the fans go WHITE-cold and small - "
                  "cyan at size 0.44, x 0.14. The 16th-kick ramp is about to "
                  "arrive", unit="both", size=0.44, x=0.14)
for _sl, _v in ((0, 0.50), (1, 0.54), (2, 0.58), (3, 0.62), (4, 0.66),
                (5, 0.70), (6, 0.74), (7, 0.78)):
    size_stab(T(on("kick", 24, _sl)), "bar -1 slot %d: the 16th-kick ramp - "
                                      "eight aperture steps, each one wider "
                                      "than the last" % _sl, _v, 130,
              onsets="kick")
burst(T(on("snare", 24, 8)), "bar -1 beat 3: 8 Hz gate burst, 0.45 s",
      hz=8.0, ms=450)
gesture(T(on("snare", 24, 10)), "bar -1: a 4-frame WHITE stab", "color_snap",
        color="white", frames=4)
burst(T(on("snare", 24, 12)), "bar -1 beat 4: the second 8 Hz burst, 0.375 s",
      hz=8.0, ms=375)
V1 = 68.4352
state(T(V1 - 0.010), "DROP 1's scene, built BEHIND the void (the CH4/CH5 "
                     "change hides here): CROSSED WIDE FAN (geo 158) at the "
                     "TOP of the band, yellow, size 0.66 - the white hit "
                     "lands on a FLAT fan, which is safe at size 1.0",
      unit="both", lit=True, pattern="wide_fan", color="c2", size=0.66,
      x=0.25, y=Y_TOP, symmetry="crossed", palette="ember")
rest(T(V1), "THE VOID: lasers out from bar 24 step 13 to the slam - 0.501 s, "
            "ending AT 68.9360 (the white hit's own lit 1.0 re-lights the "
            "room; a void that ends even 10 ms early leaks one lit frame of "
            "the scene under the 75 ms schedule lead)", T_SLAM1 - V1)
void_bed(V1, T_SLAM1, "drop1")
accent(T(T_PICK1), "68.7640 - THE PICKUP 16th, exactly one sixteenth before "
                   "the slam (broadband -7.2 -> -0.8 dBFS): the CEILING "
                   "answers it with a white pop while the beams are out. "
                   "DROP 1 has this pickup and DROP 3 does not - that is one "
                   "of the two things that tell the two entries apart",
       "white_pop", ["ceiling"], 260)
cue(B(22), "bed: movers ping_pong under the riser", "movers", "program",
    {"name": "ping_pong"})
cue(B(22), "bed: ceiling charge", "ceiling", "program", {"name": "charge"})
pattern(B(22), "bed: movers climb with the riser then freeze for bar -1 "
               "(one fast voice: the lasers), one level per bar", "movers",
        3, 1,
        {"dim": {"base": 0.10, "hit": 0.25,
                 "steps": bars_str("4---------------", "7---------------",
                                   "x---------------")}})
pattern(B(22), "bed: the ceiling climbs with the riser, one level per bar",
        "ceiling", 3, 1,
        {"dim": {"base": 0.08, "hit": 0.25,
                 "steps": bars_str("4---------------", "6---------------",
                                   "x---------------")}})
pattern(B(22), "bed: the triangle follows the sub back in, one step per "
               "bar", "triangle", 3, 1,
        {"dim": {"base": 0.04, "hit": 0.25,
                 "steps": bars_str("3---------------", "6---------------",
                                   "x---------------")}})
for _b in range(22, 25):
    plan(_b, section="riser_a",
         statement={22: "60.7209: FAN PAIR (edge 51) at y 0.60, cyan, size "
                        "0.55 breathing to 0.78 - the BODY, one slow move",
                    23: "narrows to x 0.20, size 0.62 (the APPROACH)",
                    24: "bar -1: size 0.44, x 0.14; 68.4252 the crossed WIDE "
                        "FAN scene is built behind the void"}.get(_b, "held"),
         ticks={23: "seven aperture stabs UP on the transcribed kicks + a "
                    "gate chop on R",
                24: "the eight-step 16th-kick ramp"}.get(_b, "-"),
         gestures={23: "STAIRS ROUND TRIP to x 0.42 and back",
                   24: "2 x 8 Hz bursts, a white stab, then THE VOID (0.501 "
                       "s) with the ceiling answering the 68.7640 pickup"}
         .get(_b, "-"),
         bed="movers ping_pong climbing then frozen; ceiling charge climbing; "
             "triangle follows the sub; the void is all three dark as STATE "
             "and a room blackout released 110 ms before the slam",
         why={22: "The body of the riser is one fan pair and one breath - "
                  "2 laser events in the bar. Everything the room has seen "
                  "for 22 bars is slow, so the ramp that follows is the first "
                  "acceleration of the night",
              23: "The approach: every transcribed kick pumps the fans UP "
                  "(flat shapes have no extent cap, so they grow where the "
                  "build's frame contracted - the two approaches do not use "
                  "the same gesture)",
              24: "Bar -1 is the 16th-kick ramp the music itself plays: "
                  "eight widening steps, two real bursts, one white stab, "
                  "and then 0.5 s of nothing. The void is what makes the slam "
                  "a slam"}.get(_b, ""))


def hand_stabs(bar, items, why):
    """Bar-1 aperture ticks ON the transcribed onsets.  `items` =
    [(slot, lane, size)]; each stab runs to 6 ms before the next size
    instant (min 50 ms), so the lane never overlaps itself."""
    ts = sorted((on(lane, bar, slot), lane, slot, sz)
                for slot, lane, sz in items)
    later = size_instants(tb(bar), tb(bar + 1))
    for k, (t, lane, slot, sz) in enumerate(ts):
        nxt = min([q[0] for q in ts[k + 1:]]
                  + [x for x in later if x > t + 1e-6] or [t + 0.170])
        dur = max(0.050, min(0.170, nxt - t - 0.006))
        frames = max(2, int(dur / 0.025))
        env = [0, 1, frames - 1] if frames < 6 else [0, 1, 5]
        size_stab(T(t), "tick bar %d slot %.2f: %s -> aperture stab %.2f (%s)"
                  % (bar, slot, lane, sz, why), sz, round(dur * 1000.0, 1),
                  env, onsets=lane)


# ======================================================================
# DROP 1  bars 25-32  (68.936 - 90.892)  rank 1  palette ember (red/yellow)
# FAMILY: THE SLABS - wide_rectangle / two_wide_rectangles /
#         line_of_squares / four_squares.   MOVERS: FULLY OFF (dim 0.00)
# ======================================================================
SZ1 = [0.74, 0.80, 0.86, 0.92, 0.97]          # a FLAT carrier pumps UP
SZ_DN = [0.42, 0.38, 0.34, 0.30, 0.26]        # a TALL carrier pumps DOWN
SH1 = {"bass": ["wide_rectangle", "line_of_squares"],
       "snare": "four_squares"}
SH1_SLAB = {"bass": ["line_of_squares", "fan"], "snare": "four_squares"}

gesture(T(T_SLAM1), "IMPACT DROP 1 (68.9360 - THE SOUND, 13.4 ms BEFORE bar "
                    "26: this slam PUSHES, and the annex measured it on the "
                    "2 ms broadband RMS): WHITE crossed hit, 4 LIT frames, "
                    "size 1.0 on the flat WIDE FAN (L/R at CH13 95/32 - a "
                    "real X)", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T_SLAM1 + 0.100), "+100 ms: COLOUR SNAP - RED arrives (everything "
                          "before this was blue/cyan/white, so the drop IS "
                          "the arrival of colour). The statement leaves "
                          "CROSSED for MIRROR x 0.75 (byte-identical to the "
                          "held X: L 0.75 / R 0.25) so the un-cross can ramp "
                          "under mirror, and the fan settles to 0.50 - the "
                          "cap at the top of the band, so every chop to a "
                          "SLAB inherits a safe size",
      unit="both", color="c1", symmetry="mirror", x=0.75, size=0.50)
uncross(T(T_SLAM1 + 0.270), "r1's bar-1 word: the cross is NOT held - "
                            "UN-CROSS from +270 ms over 0.67 beat (0.40 span "
                            "= 0.6 span/beat, the measured cap): L 0.75 -> "
                            "0.35 while R 0.25 -> 0.65 and the X opens into "
                            "a pair", beats=0.67, span=0.40,
        land_label="the un-cross lands: MIRROR x 0.35 (the ramp's end, no "
                   "jump)")
hand_stabs(25, [(1.9, "wub", 0.60), (3.99, "snare", 0.70),
                (5.23, "wub", 0.80), (9.9, "kick", 0.86),
                (10.46, "wub", 0.78), (13.05, "wub", 0.88)],
           "bar 1 of DROP 1 - the riddim sub owns the aperture from beat 1; "
           "the stab level is the note's own measured loudness")
burst(T(on("snare", 25, 8)), "beat 3 - THE CRACK: 8 Hz gate stab for 375 ms "
                             "(3 cycles) on the held fans", hz=8.0, ms=375)
yflip_cut(T(on("snare", 25, 12)), "beat 4 word (T6): YFLIP CUT - the pair "
                                  "flips on the crack and holds the flip to "
                                  "the black stab (CH12, bench-verified "
                                  "clean; the cheapest 'something changed' "
                                  "the fixture has)", 1, 300, onsets="snare")
pchop(T(on("wub", 25, 14)), "bar 1: the FAMILY ANNOUNCED - the first SHAPE "
                            "CHOP of the show, wide_fan -> TWO WIDE "
                            "RECTANGLES (geo 208, two stacked slabs) on the "
                            "sub note at slot 14 for a 16th",
      "two_wide_rectangles", CHOP_MS, onsets="wub")
black(T(on("wub", 25, 15.81)), "and-of-4 (the pushed sub at 71.6597): BLACK "
                               "STAB, 3 frames - the measured gate floor")
bar1_bed(T_SLAM1, "drop1", 0.0, "drop_slam", "shockwave", pal="ember")
# -- the ride ---------------------------------------------------------
state(T(on("wub", 26, 0)), "statement bar 2: CARRIER A - the fans open wide "
                           "(x 0.25) and drop to y 0.70, where a flat shape "
                           "clears the ceiling, at the ride aperture 0.35 = "
                           "the cap there, so every chop to a SLAB inherits "
                           "a safe size and needs no companion stab. Every "
                           "sub note pumps them UP to 0.74-0.97",
      unit="both", size=RIDE_AP, x=0.25, y=Y_RIDE)
# P2-6: the v1.0 file put a second FAN BOUNCE here, on bar 2 beat 2.75.
# It was the one bounce of fourteen that did not ride a size-constant
# frame: the ride's aperture stab pumps CH8 89 -> 247 -> 89 in the same
# window, and a 12-byte CH14 move under a 158-byte aperture stab is not a
# move anybody sees.  It is deleted rather than relocated - every other
# sub note in this bar carries its own aperture stab, so there is no
# size-constant half-beat to move it to, and deleting it makes the file's
# own escalation story true: RANK 1 GETS ONE PULSE (the hero-bar bounce at
# bar 7), rank 2 gets three including the four-beat form, rank 3 gets
# three including its own.  The kick at 72.879 is still answered - by the
# aperture stab that was masking the bounce.
yflip_cut(T(on("snare", 26, 9.95)), "bar 2: L FLIPS on the crack (one beat) "
                                    "- the two-head alternation", 1, 686,
          unit="L", onsets="snare")
SLAB1 = on("kick", 27, 0)
state(T(SLAB1), "statement bars 3-4: THE FAMILY CARRIES - TWO WIDE "
                "RECTANGLES (geo 208) take the room for two whole bars at "
                "the flat cap 0.50, back at the TOP of the band where a tall "
                "shape keeps its height. The fan becomes the accent they "
                "chop back to, not the other way round; the pair narrows to "
                "x 0.36 and every sub note now contracts the slabs instead "
                "of growing them",
      unit="both", pattern="two_wide_rectangles", x=0.36, size=0.50, y=Y_TOP)
# the annex's measured sub void into the biggest single event of the body
D1H2 = 75.8090
rest(T(75.3480), "the 0.461 s SUB VOID the annex measured (75.348-75.809, "
                 "floor -44.5 dBFS): the beams go out with the sub",
     D1H2 - 75.3480)
gesture(T(D1H2), "75.8090 - DROP 1's biggest internal hit (annex bar 28 step "
                 "8, beat 3, +2.4 ms): a COLOURED RE-HIT at 0.46, not white "
                 "and smaller than the slam - the second hit must not "
                 "out-shout the first", "rehit", size=0.46, color="c2",
        frames=4)
_W1W = on("snare", 28, 8)
wipe(T(_W1W), "bar 4 turnaround: WIPE-THROUGH at 0.50 span - the slabs "
              "travel through each other and sign(L-R) flips inside the "
              "beat. 0.6 is the measured travel cap and the v1.0 file "
              "authored it there with nothing in hand, which put the right "
              "unit at CH13 6 - 4.7 %% of its manual throw from the "
              "scan-field edge - for three frames (P1-4). 0.50 leaves it at "
              "CH13 18", beats=1.0, span=0.50)
black(T(round(_W1W + BEAT, 4)),
      "bar 4 beat 4: the black stab, timed to the wipe's OWN EXPIRY instant "
      "(%.3f, 5 ms before the transcribed crack it used to sit on) instead "
      "of to the sixteenth. The v1.0 file missed the snap by exactly one "
      "DMX frame and the slabs teleported in the light for 25 ms (P1-2); "
      "authored here the stab's first dark frame IS the fallback frame"
      % round(_W1W + BEAT, 4))
state(T(on("kick", 29, 0)), "statement bar 5: COLOUR EVENT - YELLOW, and the "
                            "FAN PAIR returns at y 0.70 / 0.35 (the flat "
                            "stabs come back). Position moves too: x 0.42",
      unit="both", color="c2", pattern="fan", x=0.42, y=Y_RIDE, size=RIDE_AP)
rest(T(79.6000), "the 0.632 s sub void the annex measured (79.473-80.105): "
                 "the beams rest inside the music's own hole", 80.1050 - 79.6)
D1RE = 81.4800
rest(T(80.7920), "THE BIG ONE: 1.238 s of sub void (80.242-81.480, floor "
                 "-78.1 dBFS - the deepest hole inside any drop in this "
                 "track). The lasers hold the last 0.688 s of it dark",
     D1RE - 80.7920)
gesture(T(D1RE), "81.4800 - THE BIGGEST RE-ENTRY IN DROP 1 (annex bar 30 "
                 "step 9, +16.3 ms, +35.4 dB of 20-120 Hz in 2 s): a "
                 "COLOURED re-hit at 0.66 on the flat fan, red",
        "rehit", size=0.66, color="c1", frames=4)
# P1-3: the SLABS carry a THIRD bar, and they carry the hero.  In v1.0
# the fan held 68.3 % of DROP 1's lit unit-frames against 51 % / 56 % in
# the other two drops, and the family carried bars 27-28 only - the band
# critic_ot_v22 P1-2 named "three of four drops are the same fan pair with
# 150 ms flickers".  Giving bar 30 to `wide_rectangle` puts DROP 1's
# family share in line with DROP 2's and DROP 3's, and it stops rank 1's
# hero and rank 3's hero from being the SAME picture (both were the
# crossed X on the wide fan): rank 1 crosses the SLABS, rank 3 crosses the
# wide fan under the seg-32 gradient.  wide_rectangle is `tall`, so the
# ride's aperture lane over this bar pumps DOWN (SZ_DN) instead of up, and
# it is 180-degree symmetric, so P1-1 does not bite.
D1HERO = 82.6637
D1HERO2 = min(tb(31), on("kick", 31, 0))
state(T(D1HERO), "HERO bar 6: the CROSSED X of WIDE RECTANGLES - the SLABS' "
                 "own hero, two slabs crossed into an X at the TOP of the "
                 "band (a tall shape hangs below its centre, so it is "
                 "authored at Y_TOP where its cap is largest) at 0.50, red. "
                 "`crossed` is reserved for impacts and hero bars, and this "
                 "is the second half's arrival. The family now carries three "
                 "of DROP 1's eight bars (27, 28, 30) instead of two, and "
                 "the picture is BIGGER than the fan it replaces (0.50 at "
                 "y 1.0 against 0.42 at y 0.85)",
      unit="both", pattern="wide_rectangle", symmetry="crossed", x=0.25,
      size=TOP_AP, y=Y_TOP, color="c1")
burst(T(on("snare", 30, 8)), "hero bar 6: the crack gets the 8 Hz stab on "
                             "the held X", hz=8.0, ms=375)
size_stab(T(on("wub", 30, 9)), "hero bar 6 slot 9: the sub CONTRACTS the "
                               "slabs to 0.30. Hand-authored because the "
                               "ride's own chop cycle answered this note "
                               "with a shape chop to wide_rectangle while "
                               "wide_rectangle was the ACCENT; now that it "
                               "is the CARRIER the chop has nowhere to go, "
                               "and a tall carrier's rule is that a sub note "
                               "contracts it (L5: this is the onset that "
                               "would otherwise have gone unanswered)",
          0.30, 150, onsets="wub")
state(T(D1HERO2), "hero bar 7: the slabs OPEN into the WIDE FAN and the "
                  "room drops to the hero height 0.85 - the same extent "
                  "family, a legal switch in the light, and the fan is FLAT "
                  "so the bounce below rides a still CH8 while CH14 moves",
      unit="both", pattern="wide_fan", size=HERO_AP, y=Y_HERO)
bounce(T(on("kick", 31, 0)), "hero bar 7 downbeat: the FAN BOUNCE - CH14 "
                             "snaps to 0.20 on the kick and climbs back to "
                             "0.85 over an eighth. Rank 1 gets the single "
                             "pulse; the four-beat version is rank 2's and "
                             "rank 3's word (escalation by vocabulary, never "
                             "by starving rank 1 of the template)",
       to=0.20, beats=0.5, steps=6)
D1RE5 = 86.4570
black(T(D1RE5 - 0.113), "the 0.113 s sub hole at 86.344-86.457: a 3-frame "
                        "black stab in it")
state(T(88.1494), "statement bar 8 (the FILL): back to MIRROR at x 0.30, the "
                  "fans at y 0.70 / 0.35 - the X opens for the exit",
      unit="both", symmetry="mirror", pattern="fan", x=0.30, size=RIDE_AP,
      y=Y_RIDE)
gesture(T(88.1494), "fill bar 8: STAIRS - the pair walks 0.12 -> 0.46 in 8 "
                    "holds over 2.5 beats under the crack fill (mirror "
                    "converge-scan). 0.08 in the v1.0 file put the near head "
                    "at CH13 10 for nine frames; every x excursion in the "
                    "show now starts outside 12 %% of the field, and the "
                    "five stairs walks each start from their own narrowness "
                    "so they are not one gesture repeated (P1-4)",
        "stairs", beats=2.5, steps=8, **{"from": X_NEAR, "to": 0.46})
W1 = emit_ride("drop1", tb(26), 88.1494, sizes=SZ1,
               x_busy=[(on("snare", 28, 8), tb(28, 12)),
                       (D1RE, D1RE + 0.30)],
               quiet_kick=0.30, quiet_bass=0.12, budget=42,
               snare_cycle="cxpccxp", bass_cycle="ssp",
               punch=(0.18, -0.18, 0.22, -0.15),
               gate_busy=[(on("snare", 25, 8), on("snare", 25, 8) + 0.42),
                          (on("snare", 30, 8), on("snare", 30, 8) + 0.42)],
               dark_spans=[(75.3480, D1H2), (79.6000, 80.1050),
                           (80.7920, D1RE)],
               size_busy=[(D1H2, D1H2 + 0.21), (D1RE, D1RE + 0.21)],
               # the tall hero bar pumps DOWN, like the slab carrier
               size_override=[(SLAB1, on("kick", 29, 0), SZ_DN),
                              (D1HERO, D1HERO2, SZ_DN)],
               shapes=[(tb(26), SLAB1, SH1), (SLAB1, on("kick", 29, 0),
                                              SH1_SLAB),
                       (on("kick", 29, 0), 88.1494, SH1)])
emit_rests("drop1", tb(26), 88.1494, W1, solo_first="L",
           avoid=[(75.20, 76.10), (79.50, 80.40), (80.70, 81.80),
                  (82.6637, 83.20), (86.20, 86.70)])
W1B = emit_ride("drop1-fill", 88.1494, 90.4500, sizes=SZ1,
                x_busy=[(88.1494, tb(32, 10))], gate_start=1,
                punch=(0.20, -0.16, 0.24), shapes=SH1, bass_cycle="sp",
                snare_cycle="cp", budget=10)
black(T(tb(32, 14)), "the last 8th of DROP 1 (authored on the grid - "
                     "the kit has already stopped): a 3-frame black stab "
                     "into the break")
drop_bed(26, 6)
hero(30, 2, "under the crossed X of slabs and then of fans",
     led="depth_wave")
cue(B(29), "bed: ceiling row_tide (a programme change every <= 4 bars)",
    "ceiling", "program", {"name": "row_tide"})
cue(B(32), "bed: ceiling beat_bloom for the fill", "ceiling", "program",
    {"name": "beat_bloom"})
plan(25, section="drop1 (r1)",
     statement="scene CROSSED yellow WIDE FAN (built behind the void) -> "
               "WHITE crossed hit, 4 LIT frames at size 1.0 -> RED at +100 "
               "ms, MIRROR x 0.75, size 0.50 -> un-cross at once -> x 0.35",
     ticks="hand-authored ON the transcribed sub notes: slots 1.9, 5.2, "
           "10.5, 13.1 (aperture stabs at the note's own loudness), 14 (the "
           "first SHAPE CHOP of the show, wide_fan -> two_wide_rectangles)",
     gestures="white_hit (4 fr), UN-CROSS (+270 ms, 0.40 span over 0.67 "
              "beat), 8 Hz stab on the beat-3 crack, YFLIP CUT on beat 4, "
              "BLACK STAB 3 fr on the pushed and-of-4",
     bed="void = all three dark as STATE + a room blackout released 110 ms "
         "early; at the slam MOVERS 0.00 - FULLY OFF for the whole drop; "
         "ceiling WHITE POP + shockwave then rests at 0.10; triangle 0.25; "
         "hue ember",
     why="The DROP TEMPLATE, bar by bar: void -> white X -> colour -> ticks "
         "on the sound -> crack stab -> the yflip word -> black. Authored to "
         "68.9360 because that is where the slam IS - 13.4 ms before its own "
         "bar line. Rank 1's word is the un-held cross, and the movers go "
         "FULLY OFF here: the user asked for a mix and this is the drop that "
         "gets nothing but beams")
for _b in range(26, 33):
    plan(_b, section="drop1 (r1)",
         statement={26: "CARRIER A: fans wide (x 0.25) at y 0.70, aperture "
                        "0.35 - the sub pumps them to 0.97",
                    27: "THE SLABS CARRY: two_wide_rectangles (geo 208) at "
                        "the cap 0.50, top of the band, x 0.36 - two whole "
                        "bars of the family, the fan is the accent",
                    28: "slabs held (wipe through each other on beat 3)",
                    29: "YELLOW (colour event); the FAN PAIR returns x 0.42 "
                        "at y 0.70",
                    30: "HERO: the CROSSED X of WIDE RECTANGLES (the "
                        "family's third carrier bar) at y 0.85 / 0.42, red; "
                        "bed ducked to 0.08",
                    31: "the slabs OPEN into the WIDE FAN, the X held - the "
                        "flat statement the fan bounce rides",
                    32: "fill: MIRROR x 0.30, fans at y 0.70"}.get(_b, "held"),
         ticks="every unanswered kick/crack/sub cluster gets ONE event on the "
               "sound: a sub note moves the aperture (FIVE levels, its own "
               "loudness) or SWITCHES THE SHAPE (wide_rectangle <-> "
               "line_of_squares; over the slab carrier line_of_squares <-> "
               "fan); a crack without a sub note chops the gate 3 frames on "
               "alternating heads or SNAPS four_squares; a kick alone punches "
               "the pair >= 0.15",
         gestures={26: "L yflip on the crack",
                   27: "the 0.461 s sub void -> COLOURED RE-HIT 0.46 at "
                       "75.809",
                   28: "WIPE-THROUGH 0.50 span + the black stab on the "
                       "wipe's own expiry instant",
                   29: "the 0.632 s sub void rests; then 0.688 s dark -> the "
                       "0.66 RE-HIT at 81.480",
                   30: "8 Hz stab on the crack; the sub contracts the "
                       "slabs on slot 9",
                   31: "the FAN BOUNCE - rank 1's single pulse",
                   31: "FAN BOUNCE x4 - four vertical bounces on four beats",
                   32: "STAIRS 0.08 -> 0.46; black stab on the last 8th"}
         .get(_b, "-") + " - plus a rest in the music's own gap every 2 bars",
         bed="movers OFF (0.00) for the whole drop; the ceiling carries the "
             "rhythm echo 0.10 -> 0.25 on a 3-beat cycle (L7d's odd cycle) "
             "and the triangle the half-time heartbeat; both duck to 0.08 "
             "under the hero X",
         why={26: "The ride: every sub note moves the aperture or switches "
                  "the shape, every crack chops or snaps, every kick punches "
                  "- on the SOUND, from the annex's own onsets",
              27: "Change SOMETHING every 2 bars: the FAMILY becomes the "
                  "carrier for two bars, so the room reads THE SLABS as an "
                  "identity rather than as flicker on a fan",
              28: "Bar 4 is the wipe: the two-head signature at the measured "
                  "travel cap",
              29: "The colour event per 4 bars, and the annex's two measured "
                  "sub voids are authored as real darkness - the second is "
                  "1.24 s of hole and gets the drop's biggest re-entry",
              30: "crossed is reserved for impacts and hero bars; the wide "
                  "fan is the largest picture the fixture draws and the bed "
                  "ducks under it",
              31: "The fan bounce x4 puts the beat in Y - the one axis "
                  "nothing else in this show uses, and the ladder says Y is "
                  "smooth at the FAST end",
              32: "Fill bar: stairs and chops, then the black that makes the "
                  "break arrive"}.get(_b, ""))


# ======================================================================
# S7  BREAK MID  bars 33-35  (90.892 - 99.121)   ONE TUNNEL, THEN NOTHING
# ======================================================================
rest(T(T_DROP1END - 0.0030), "90.8923 - DROP 1 ENDS (the bass stem falls 17 dB while "
                    "the crack lane DOUBLES to 16 attacks a bar): the beams "
                    "go out on the bar line for a whole beat. The rap runs "
                    "unbroken from 90.3 to 101.8 and the light gets out of "
                    "its way", 0.7000)
state(T(91.5000), "inside the beat of dark: the TUNNEL returns - TWO_LINES "
                  "(geo 220) at the top of the band on the SEG-32 bank with "
                  "a forward flow, unison at centre so both heads draw the "
                  "same plane pair and it reads as depth. Size 0.36, and it "
                  "does not move again for two bars",
      unit="both", lit=True, pattern="two_lines", color="seg32", flow=0.26,
      size=0.36, x=0.50, y=Y_TOP, symmetry="unison", palette="slate")
rest(T(96.3780), "96.3780 (annex break_mid2, the break's second half): a "
                 "FULL BAR of room-dark straight into the pre-drop starve. "
                 "Two laser events in three bars - 0.67 per bar against the "
                 "drops' ten", 99.1209 - 96.3780)
cue(B(33), "bed: movers breakdown_drift", "movers", "program",
    {"name": "breakdown_drift"})
cue(B(33), "bed: ceiling breathe", "ceiling", "program", {"name": "breathe"})
cue(B(33), "bed hue ocean under the seg-32 tunnel", "look", "palette",
    {"name": "ocean"})
mover_abs(T(T_DROP1END), 0.10, "the movers come back to their 0.10 bed for "
                               "the break (they were OFF for the whole of "
                               "DROP 1)")
dim_state(T(T_DROP1END), "ceiling", 0.10, "bed: the ceiling rests low")
dim_state(T(T_DROP1END), "triangle", 0.10, "bed: the triangle rests low")
pattern(B(33), "bed: movers breathe under the rap, one swell per bar",
        "movers", 1, 3,
        {"dim": {"base": 0.08, "hit": 0.22, "steps": "x-------6-------"}})
onset_lane(B(33), "bed: the triangle answers one syllable in five - the "
                  "voice is the only rhythm the bed plays here", "triangle",
           3, "vocal", {"dim": {"base": 0.05, "hit": 0.20, "steps": "x...."}})
pattern(B(33), "bed: the ceiling breathes once per two bars", "ceiling", 2, 1,
        {"dim": {"base": 0.06, "hit": 0.20,
                 "steps": bars_str("x-------_.......", "................")}})
for _b in range(33, 36):
    plan(_b, section="break_mid",
         statement={33: "90.8923 lasers OUT for a beat; 91.50 the TWO_LINES "
                        "TUNNEL returns on SEG-32, unison at centre, size "
                        "0.36",
                    35: "REST - a full bar of room-dark into the starve"}
         .get(_b, "held"),
         ticks="-",
         gestures={33: "the beat of dark on the bar line",
                   35: "the 1-bar rest"}.get(_b, "-"),
         bed="movers back to their 0.10 bed on breakdown_drift, one swell per "
             "bar; ceiling breathes; the triangle answers one syllable in "
             "five",
         why="A breakdown is where the direction is easiest to obey and "
             "hardest to resist: ONE tunnel, no ticks at all, and a whole bar "
             "of darkness before the starve. 0.67 laser ev/bar")

# ======================================================================
# S8  STARVE B  bar 36  (99.121 - 101.860)   THE DEEPEST HOLE IN THE TRACK
# ======================================================================
state(T(99.1300), "99.1209 (annex predrop2_kill: 20-120 Hz -28.7 dB and "
                  "450-2000 Hz -10.0): the tunnel is replaced by a thin "
                  "white-cold FAN PAIR low in the band (y 0.60, size 0.30, "
                  "x 0.18) - the room is as small as it gets before it is "
                  "empty", unit="both", lit=True, pattern="fan", color="c2",
      flow=0.0, size=0.30, x=0.18, y=Y_FLAT, symmetry="mirror")
size_stab(T(99.3530), "99.3530 - the annex's measured sub re-entry (bar 37 "
                      "step 1): one aperture stab before the hole", 0.44, 160,
          onsets="kick")
rest(T(T_HOLE2[0]), "99.541-100.712 - THE DEEPEST HOLE IN THE TRACK (<150 Hz "
                    "median -62.8 dBFS for 1.17 s). LASERS OFF for all of "
                    "it: the direction's 'off sometimes' at the one moment "
                    "the music itself is off", T_HOLE2[1] - T_HOLE2[0])
_ST = [(100.7270, 0.34), (101.0680, None), (101.4120, 0.50)]
size_stab(T(100.7270), "100.7270 - the stutter's first sub stab (annex bar 37 "
                       "step 9, out of the 1.18 s void): the fans re-light "
                       "at 0.34", 0.34, 160, onsets="kick")
gesture(T(101.0680), "101.0680 - the stutter's second stab: a 4-frame WHITE "
                     "flash. Three separate <150 Hz holes make this bar, and "
                     "the light stutters with them",
        "color_snap", color="white", frames=4)
size_stab(T(101.4120), "101.4120 - the stutter's third and last stab at 0.50; "
                       "then nothing", 0.50, 120, onsets="kick")
V2 = 101.4500
state(T(V2 - 0.010), "DROP 2's scene, built BEHIND the void: CROSSED WIDE "
                     "FAN, cyan, size 0.68 at the top of the band - the "
                     "CH4/CH5 change hides here and the white hit lands on a "
                     "flat fan",
      unit="both", lit=True, pattern="wide_fan", color="c2", size=0.68,
      x=0.25, y=Y_TOP, symmetry="crossed", palette="acid")
rest(T(V2), "THE VOID into DROP 2: 0.410 s, ending AT 101.8600 (the snare "
            "onset the annex's landmark check answers, bar 38 - 4 ms)",
     T_SLAM2 - V2)
void_bed(V2, T_SLAM2, "drop2")
plan(36, section="starve_b",
     statement="99.10 a thin white-cold FAN PAIR (y 0.60, size 0.30, x 0.18); "
               "101.44 the crossed WIDE FAN scene behind the void",
     ticks="aperture stabs on the annex's measured sub re-entries 99.353 / "
           "100.727 / 101.412 and a 4-frame WHITE flash on 101.068 - the "
           "stutter edit, answered event for event",
     gestures="THE HOLE: 1.17 s of lasers off (99.541-100.712); then the "
              "three stutter stabs; then the 0.41 s void",
     bed="movers/ceiling/triangle all dark as STATE through the hole and the "
         "void; room blackout released 110 ms before the slam",
     why="The pre-drop starve is the deepest hole in the track and the show "
         "spends it: 1.17 s with nothing in the air, then three stabs on the "
         "annex's own measured sub re-entries (they exist in no published "
         "lane - the riddim sub is at 37.7-40.4 Hz, below every lane band), "
         "then 0.41 s of void. A build's last bars are exempt from the calm "
         "cap because THIS is what they are for")

# ======================================================================
# DROP 2  bars 37-44  (101.860 - 123.807)  rank 2  palette acid (green/cyan)
# FAMILY: THE BLADES - hourglass / diamond / plus / thin_plus
# MOVERS: a 0.04 moving SILHOUETTE on prism_rake
# ======================================================================
# L15, escalation by VOCABULARY and never by events: the aperture lane
# resolves the transcribed note's own loudness in FIVE levels in DROP 1,
# EIGHT here and TEN in DROP 3.  The endpoints of every ladder are the
# v1.0 file's, so no drop's extremes moved a byte and nothing was taken
# out of a drop - what escalates is how finely the light hears the bass.
# (P1-3 gave rank 1 a third family bar and a bigger hero, which lifted its
# own primitive count to 34 and left rank 2 tied with it; this is where
# rank 2 and rank 3 answer, at zero cost to L4's 12.0 ev/bar cap, which
# DROP 2 is already sitting on.)
SZ2 = [0.72, 0.75, 0.79, 0.82, 0.86, 0.90, 0.93, 0.97]
SZ2_DN = [0.44, 0.42, 0.39, 0.37, 0.35, 0.32, 0.30, 0.28]
SH2 = {"bass": ["hourglass", "diamond"], "snare": "plus"}
SH2_BLADE = {"bass": ["diamond", "fan"], "snare": "thin_plus"}

gesture(T(T_SLAM2), "IMPACT DROP 2 (101.8600, the snare onset 4 ms under bar "
                    "38): WHITE crossed hit, 4 LIT frames, size 1.0 on the "
                    "flat wide fan", "white_hit", frames=4, crossed=True,
        size=1.0)
state(T(T_SLAM2 + 0.100), "+100 ms: colour snap - GREEN, and r2's bar-1 "
                          "word: THE CROSS IS HELD for the whole of beat 1. "
                          "Nothing disturbs the X while it stands (the music "
                          "leaves beat 1 empty after the slam, so the picture "
                          "is the note). The fan settles to 0.50, the cap at "
                          "the top of the band",
      unit="both", color="c1", symmetry="crossed", size=0.50)
uncross(T(T_SLAM2 + 0.6857), "beat 2: the UN-CROSS finally comes - one "
                             "both-ramp over a whole beat, 0.40 span, L 0.75 "
                             "-> 0.35 while R 0.25 -> 0.65",
        beats=1.0, span=0.40,
        land_label="beat 3: the un-cross lands - MIRROR x 0.35")
burst(T(on("snare", 37, 4)), "beat 2: 8 Hz gate stab for 375 ms under the "
                             "un-cross", hz=8.0, ms=375)
size_stab(T(on("snare", 37, 5)), "bar 1 slot 5: aperture stab 0.66 (the "
                                 "stutter entry's own crack)", 0.66, 150,
          onsets="snare")
size_stab(T(on("snare", 37, 6)), "bar 1 slot 6: aperture stab 0.72", 0.72, 150,
          onsets="snare")
D2BODY = 103.2200
state(T(D2BODY), "103.2200 (annex drop2_body, bar 38 step 8 - 18.1 ms): THE "
                 "INSTANT DROP 2's SUB ACTUALLY HOLDS. The carrier lands "
                 "half a bar early because the music does: fans wide at "
                 "x 0.28, down to y 0.70 at the ride aperture 0.35",
      unit="both", size=RIDE_AP, x=0.28, y=Y_RIDE)
bounce(T(D2BODY), "and the body arrives as a FAN BOUNCE: CH14 snaps to 0.15 "
                  "and climbs back to y 0.70 over an eighth in 6 holds - the "
                  "sub landing made vertical", to=0.15, beats=0.5, steps=6)
size_stab(T(on("kick", 37, 10)), "bar 1 slot 10: the sub pumps the fans to "
                                 "0.85", 0.85, 150, onsets="kick")
chop(T(on("snare", 37, 10)), "bar 1 slot 10: a 3-frame gate chop on L "
                             "under the aperture stab", unit="L",
     onsets="snare")
lstep(T(on("lead", 37, 12)), "bar 1 slot 12: an X PUNCH of 25 bytes on the "
                             "lead", "x", 0.06, 90, onsets="lead")
pchop(T(on("snare", 37, 12)), "bar 1 slot 12: THE BLADES ANNOUNCED - fan -> "
                              "HOURGLASS (geo 176, two triangles tip to tip) "
                              "for a 16th on the crack", "hourglass", CHOP_MS,
      onsets="snare")
yflip_cut(T(tb(37, 14)), "bar 1 slot 14: YFLIP CUT on the grid (the "
                         "bar's second half is empty in every lane - the "
                         "editorial cut is the event), held to the bar line",
          1, 260)
gesture(T(tb(37, 15)), "bar 1, the last 16th: a 4-frame CYAN stab - the "
                       "colour split that runs through bars 38-39 is "
                       "announced here", "color_snap", color="c2", frames=4)
black(T(104.4700), "the and-of-4: BLACK STAB, 3 frames, into the ride")
bar1_bed(T_SLAM2, "drop2", SILHOUETTE, "prism_rake", "beat_bloom", pal="toxic")
# -- the ride ---------------------------------------------------------
bounce(T(on("kick", 38, 0)), "bar 2 downbeat: a FAN BOUNCE on the carrier - "
                             "CH14 snaps to 0.25 and climbs back to y 0.70",
       to=0.25, beats=0.5, steps=5)
pattern(B(38), "r2 L/R SPLIT FLIP: L goes CYAN for two beats in every four "
               "against R's green (T4, per 2 beats) - bars 38-39. Two hues, "
               "never three", "lasers", 1, 2,
        {"color": {"unit": "L", "tokens": {"a": "c2"},
                   "steps": "..a-------......"}})
BLADE1 = on("kick", 39, 0)
state(T(BLADE1), "statement bars 3-4: THE BLADES CARRY - the HOURGLASS (geo "
                 "176) takes the room for two bars at the cap 0.50, at the "
                 "top of the band, in CANON: R replays L an eighth late on "
                 "every tick (r2's third word, and the pair's signature "
                 "rhythmic move). x 0.34; the sub now contracts the blades "
                 "instead of growing them",
      unit="both", pattern="hourglass", symmetry="canon", canon_offset="1/8",
      x=0.34, size=0.50, y=Y_TOP)
D2RE = 108.4490
black(T(D2RE - 0.111), "the 0.111 s sub hole at 108.338-108.449: a 3-frame "
                       "black stab in it")
size_stab(T(D2RE), "108.4490 - the sub re-entry that DRAGS 71 ms behind its "
                   "own sixteenth (annex bar 40 step 6): the blades contract "
                   "hard to 0.28 on it, authored to the sound", 0.28, 200,
          onsets="kick")
gesture(T(on("kick", 40, 0)), "bar 4 downbeat: STAIRS - the blades walk "
                              "0.12 -> 0.48 in 8 holds over two beats under "
                              "the canon", "stairs", beats=2.0, steps=8,
        **{"from": 0.12, "to": 0.48})
wipe(T(on("snare", 40, 8)), "bar 4 turnaround: WIPE-THROUGH at 0.50 span - "
                            "the blades travel through each other (under "
                            "canon R passes an eighth late). Off the 0.6 "
                            "travel cap: at 0.6 the left unit reached CH13 "
                            "119 for three frames (P1-4)", beats=1.0,
     span=0.50)
black(T(on("snare", 40, 12)), "bar 4 beat 4: black stab hides the wipe's snap")
state(T(112.8351), "112.8351 (annex bar 42 - the LARGEST AIR-BAND RISE IN "
                   "THE FILE: >8 kHz +53.4 dB out of -63.4 dBFS): the canon "
                   "ends and the room opens - MIRROR again, the FAN PAIR "
                   "back at y 0.85 (hero height) and its cap 0.42, carrying "
                   "the SEG-16 GRADIENT with a forward flow. The biggest "
                   "crash in the track gets the biggest colour change",
      unit="both", pattern="fan", symmetry="mirror", color="seg16", flow=0.30,
      x=0.24, size=HERO_AP, y=Y_HERO)
gesture(T(112.8351), "and a 4-frame WHITE stab on the crash itself",
        "color_snap", color="white", frames=4)
bounce(T(112.8500), "bar 5 (r2's word): FAN BOUNCE x4 from the "
                             "hero height - four bounces on the four beats "
                             "of the bar, each a snap to 0.20 and a climb "
                             "back to 0.85. Rank 1 got one pulse; rank 2 "
                             "gets the bar", to=0.20, beats=0.5, steps=6,
       x4=True)
rest(T(115.2000), "the void before DROP 2's second re-entry: 0.378 s, ending "
                  "AT 115.5780 - the annex's biggest broadband event inside "
                  "DROP 2 (bar 43 downbeat), with the 0.308 s sub hole "
                  "straddling it", 115.5780 - 115.2000)
gesture(T(115.5780), "115.5780 - the second internal RE-ENTRY (r3 licenses a "
                     "second one; r2 gets this one): a COLOURED re-hit at "
                     "0.62, cyan - not white, and smaller than the slam",
        "rehit", size=0.62, color="c2", frames=4)
black(T(117.9000), "bar 6: a 3-frame black stab on the music's own gap")
size_stab(T(115.8430), "115.8430 - the sub that PUSHES 78 ms ahead of its "
                       "sixteenth, out of the 0.308 s hole: one more stab, "
                       "authored to the sound", 0.86, 180, onsets="kick")
state(T(on("kick", 43, 0)), "statement bar 7: the BLADES return as the "
                            "carrier - DIAMOND (geo 68) at the cap 0.50, top "
                            "of the band, cyan; the gradient stops and the "
                            "pair narrows to x 0.40",
      unit="both", pattern="diamond", color="c2", flow=0.0, x=0.40, size=0.50,
      y=Y_TOP)
burst(T(on("snare", 43, 8)), "bar 7: 8 Hz stab on the crack", hz=8.0, ms=375)
state(T(on("kick", 44, 0)), "statement bar 8 (the FILL): back to the FAN "
                            "PAIR at y 0.70 / 0.35, green, x 0.30 - the room "
                            "opens for the exit into the half-time verse",
      unit="both", pattern="fan", color="c1", x=0.30, size=RIDE_AP, y=Y_RIDE)
gesture(T(on("kick", 44, 0)), "fill bar 8: STAIRS - the pair walks 0.10 -> "
                              "0.46 in 8 holds over 2.5 beats under the "
                              "crack fill", "stairs", beats=2.5, steps=8,
        **{"from": 0.10, "to": 0.46})
W2 = emit_ride("drop2", 104.4900, 121.0637, sizes=SZ2,
               x_busy=[(on("kick", 40, 0), on("kick", 40, 0) + 2.0 * BEAT),
                       (on("snare", 40, 8), tb(40, 12)),
                       (115.5780, 115.9000)],
               quiet_kick=0.30, quiet_bass=0.10, budget=36,
               snare_cycle="cpxccpx", bass_cycle="psp",
               punch=(0.20, -0.16, 0.24, -0.20),
               gate_busy=[(on("snare", 43, 8), on("snare", 43, 8) + 0.42),
                          (112.4900, 112.4900 + 0.35)],
               dark_spans=[(115.2000, 115.5780)],
               size_busy=[(115.5780, 115.7900)],
               # P2-1: the pattern-free window before the canon ENDS has
               # to be one CANON OFFSET longer than the window you want on
               # the wire.  The v1.0 file guarded 112.492-112.836 and the
               # 112.2917 wub chop still replayed onto the RIGHT unit an
               # eighth late: R ran diamond -> hourglass for ONE FRAME
               # (25 ms, under both the 150 ms chop floor and the 50 ms
               # event floor) before the 112.8351 statement took it to the
               # fan.  `laws` cannot see it - it prices authored instants,
               # not the canon's delayed replay - so the window starts an
               # eighth (0.3429 s at 87.5 BPM) earlier instead.
               pat_busy=[(112.4920 - 2.0 * B16, 112.8360)],
               shapes=[(tb(38), BLADE1, SH2), (BLADE1, 112.8351, SH2_BLADE),
                       (112.8351, 121.0637, SH2)],
               size_override=[(BLADE1, 112.8351, SZ2_DN),
                              (on("kick", 43, 0), on("kick", 44, 0), SZ2_DN)])
emit_rests("drop2", tb(38), 121.0637, W2, solo_first="R", prefer_solo=True,
           avoid=[(108.20, 108.70), (112.40, 113.20), (115.10, 116.00)])
W2B = emit_ride("drop2-fill", 121.0637, 123.6000, sizes=SZ2,
                x_busy=[(on("kick", 44, 0), tb(44, 10))], gate_start=1,
                punch=(0.22, -0.18, 0.20), shapes=SH2, bass_cycle="ps",
                snare_cycle="pc", budget=10)
rest(T(123.0900), "the last beat of DROP 2: the beams fall 0.717 s before "
                  "the bar line, so the FILTER CLOSE at 123.8066 arrives out "
                  "of darkness and verse B's cross-family change (fanlike -> "
                  "the LINE family) hides inside it", 123.8066 - 123.0900)
drop_bed(38, 6)
hero(41, 2, "under the seg-16 gradient fans at the hero height",
     led="depth_wave")
cue(B(40), "bed: ceiling starfield (a programme change every <= 4 bars)",
    "ceiling", "program", {"name": "starfield"})
cue(B(43), "bed: ceiling row_tide", "ceiling", "program", {"name": "row_tide"})
plan(37, section="drop2 (r2)",
     statement="scene CROSSED cyan WIDE FAN -> WHITE crossed hit 4 LIT fr -> "
               "GREEN at +100 ms with the CROSS HELD for the whole of beat 1 "
               "-> un-cross on beat 2 -> 103.2200 the carrier lands where the "
               "sub actually holds",
     ticks="stabs and a chop on the transcribed cracks at slots 6, 10, 12, "
           "14; the family announced with fan -> HOURGLASS",
     gestures="white_hit, 8 Hz stab (beat 2), UN-CROSS (beat 2, one beat, "
              "0.40), FAN BOUNCE on the sub landing, YFLIP CUT (slot 14), "
              "BLACK STAB (and-of-4)",
     bed="void = all three dark; at the slam MOVERS 0.04 - a moving "
         "SILHOUETTE on prism_rake (the prism program; the mid head's prism "
         "band is inverted and re-clamped in finalize(), so a show cannot "
         "command it into a banned band); ceiling WHITE POP + beat_bloom; "
         "hue toxic",
     why="Rank 2 adds vocabulary, never volume: the CROSS IS HELD for a whole "
         "beat (r1's opened at once), the carrier lands at 103.2200 because "
         "that is where the annex measured the sub actually holding, and the "
         "movers change from OFF to a 4 % prism silhouette so the two drops "
         "do not look the same in the room")
for _b in range(38, 45):
    plan(_b, section="drop2 (r2)",
         statement={38: "CARRIER A widens to x 0.28; the L/R COLOUR SPLIT "
                        "starts (L cyan / R green, per 2 beats)",
                    39: "THE BLADES CARRY: HOURGLASS (geo 176) at the cap "
                        "0.50, top of the band, in CANON (R an eighth late) "
                        "for two bars, x 0.34",
                    40: "hourglass held (wipe through each other on beat 3)",
                    41: "112.8351 the canon ends: MIRROR, FAN PAIR at y 0.85 "
                        "/ 0.42 with the SEG-16 GRADIENT flowing - the "
                        "biggest air-band rise in the file",
                    43: "DIAMOND (geo 68) carries, cyan, x 0.40",
                    44: "fill: FAN PAIR at y 0.70, green, x 0.30"}
         .get(_b, "held"),
         ticks="every unanswered cluster on the sound: sub -> aperture stab "
               "(EIGHT levels - rank 2 hears the bass one step finer than "
               "rank 1; DOWN from the cap while a blade carries) or a "
               "SHAPE CHOP hourglass <-> diamond (over the blade carrier: "
               "diamond <-> fan); crack -> gate chop / x punch / PLUS snap; "
               "kick alone -> x punch; R an eighth late under canon",
         gestures={39: "canon opens",
                   40: "WIPE-THROUGH 0.50 + black stab; the 0.111 s sub hole "
                       "gets a black stab and the dragging re-entry a "
                       "contraction",
                   41: "a 4-frame WHITE stab on the crash; FAN BOUNCE from "
                       "y 0.85",
                   42: "0.378 s void -> the 0.62 COLOURED RE-HIT at 115.578, "
                       "then a stab on the pushing sub at 115.843",
                   43: "8 Hz stab",
                   44: "STAIRS 0.10 -> 0.46, black stab on the last 8th"}
         .get(_b, "-") + " - plus a rest in the music's own gap every 2 bars",
         bed="movers hold the 0.04 prism silhouette for the whole drop; "
             "ceiling rhythm echo on the 3-beat odd cycle; triangle "
             "heartbeat; both duck to 0.08 under the gradient hero",
         why={38: "The split flip is a rank-2 reserved word: two hues, never "
                  "three, and it changes every two beats so the pair reads "
                  "as two voices",
              39: "CANON is the two-head signature and it belongs to rank 2 "
                  "and up - four bars of it, measurable on the wire as a 343 "
                  "ms lag",
              41: "The largest air-band rise in the whole file (+53.4 dB) "
                  "gets the largest colour change the fixture has: a "
                  "SEGMENT BANK, which changes the colour COUNT rather than "
                  "the hue",
              42: "The second internal re-entry, with its own void - and the "
                  "sub that pushes 78 ms early is authored to the sound, not "
                  "to its sixteenth",
              44: "Fill bar into a FILTER CLOSE on the bar line: the black "
                  "stab lands on the last 8th and the verse arrives out of "
                  "darkness"}.get(_b, ""))


# ======================================================================
# S10  VERSE B  bars 45-52  (123.807 - 145.749)   TWO PLANES, A DOT ROW
# ======================================================================
state(T(123.7300), "verse B's statement, built inside the exit darkness: two "
                   "plain LINES (geo 12) mirrored at x 0.32/0.68 - two "
                   "PLANES, not a stack - low in the band at y 0.55 on the "
                   "SEG-32 river. The boundary at 123.8066 is a FILTER CLOSE "
                   "on the bar line (the nearest transient is 96 ms late), so "
                   "the light closes with the filter",
      unit="both", lit=True, pattern="line", color="seg32", flow=0.22,
      size=0.70, x=0.32, y=Y_CALM, palette="slate")
lstep(T(126.5494), "bar 46: the planes BREATHE 0.70 -> 0.88 over two bars",
      "size", 0.88, 2743.0, env=[28, 14, 67])
gesture(T(129.2923), "bar 47: STAIRS ROUND TRIP - the pair drifts out to "
                     "x 0.50 and back over a whole bar in 16 holds (0.09 "
                     "span/beat)", "stairs_rt", beats=4.0, steps=16,
        **{"from": 0.32, "to": 0.50})
lstep(T(132.0351), "bar 48: the planes contract 0.88 -> 0.60 over two bars",
      "size", 0.60, 2743.0, env=[28, 14, 67])
size_stab(T(on("snare", 47, 0)), "verse B tick 1 of 3: the bar's loudest "
                                 "crack gets one aperture stab", 0.80, 200,
          onsets="snare")
state(T(134.7780), "134.7780 (annex verse_b2, the verse's second half): the "
                   "planes become a DOT ROW - 16_DOTS (dots 52, the LINE "
                   "extent class) on SEG-16, size 0.66, x 0.38. Same family, "
                   "so the switch is the bench-verified chop and may happen "
                   "in the light", unit="both", pattern="16_dots",
      color="seg16", size=0.66, x=0.38, flow=0.18)
lstep(T(134.7780), "and the dot row breathes 0.66 -> 0.82 over two bars",
      "size", 0.82, 2743.0, env=[28, 14, 67])
size_stab(T(on("snare", 49, 8)), "verse B tick 2 of 3", 0.90, 200,
          onsets="snare")
rest(T(137.5209), "bars 50-51: VERSE B RESTS - TWO WHOLE BARS of room-dark "
                  "under the longest continuous vocal in the track. The "
                  "direction: 'a laser rest of 2+ bars is a legitimate "
                  "section choice'", 143.0066 - 137.5209)
state(T(142.9400), "bar 52, inside the rest: the two PLANES return (geo 12) "
                   "on SEG-8, size 0.58, converged to x 0.42",
      unit="both", lit=True, pattern="line", color="seg8", size=0.58, x=0.42,
      flow=0.14)
lstep(T(143.0066), "bar 52: one last breath 0.58 -> 0.74 into the build",
      "size", 0.74, 1714.0, env=[20, 10, 38])
gesture(T(144.3780), "bar 52 half: STAIRS ROUND TRIP inward to x 0.22 and "
                     "back - the room narrows into build B",
        "stairs_rt", beats=2.0, steps=8, **{"from": 0.42, "to": 0.22})
size_stab(T(on("snare", 52, 12)), "verse B tick 3 of 3: the last crack "
                                  "before the build", 0.86, 180,
          onsets="snare")
rest(T(145.0000), "145.0000: THE HIDING WINDOW into build B (0.749 s, >= 1 "
                  "beat) - the LINE family gives way to the DOUBLE ARCH (the "
                  "fanlike family), a cross-family CH4/CH5 change",
     145.7494 - 145.0000)
cue(B(45), "bed: movers line_wave under the half-time verse", "movers",
    "program", {"name": "line_wave"})
cue(B(45), "bed: ceiling depth_wave", "ceiling", "program",
    {"name": "depth_wave"})
cue(B(45), "bed hue voltage under the seg river", "look", "palette",
    {"name": "voltage"})
mover_abs(T(123.8066), 0.10, "the movers come back to their 0.10 bed for the "
                             "verse (they held the 0.04 prism silhouette "
                             "through DROP 2)")
dim_state(T(123.8066), "ceiling", 0.12, "bed: ceiling rests at 0.12")
dim_state(T(123.8066), "triangle", 0.12, "bed: triangle rests at 0.12")
pattern(B(45), "bed: the rhythm echo - movers dip 0.25 -> 0.08 for a 16th "
               "once a bar, re-phased every 3 beats", "movers", 2, 4,
        {"dim": {"base": 0.25, "hit": 0.08,
                 "steps": bars_str("......x_........", "..x_............")}},
        vary={"cycle": ["A", "B", "A", "B"],
              "B": {"lanes": {"dim": {"steps": bars_str("..........x_....",
                                                        "......x_........")}}},
              "cycle_beats": 3})
pattern(B(45), "bed: the ceiling pulses on the and-of-2", "ceiling", 2, 4,
        {"dim": {"base": 0.12, "hit": 0.25, "steps": bars_str(*CEIL_PULSE_B)}})
onset_lane(B(45), "bed: the triangle answers one syllable in four of the "
                  "longest vocal in the track", "triangle", 8, "vocal",
           {"dim": {"base": 0.06, "hit": 0.22, "steps": "x..."}})
for _b in range(45, 53):
    plan(_b, section="verse_b",
         statement={45: "123.73: two plain LINE PLANES (geo 12) at x "
                        "0.32/0.68, y 0.55, SEG-32 river, size 0.70",
                    46: "breathes 0.70 -> 0.88 over two bars",
                    48: "contracts 0.88 -> 0.60",
                    49: "134.778: the planes become 16_DOTS on SEG-16, "
                        "breathing 0.66 -> 0.82",
                    50: "REST - TWO WHOLE BARS of room-dark",
                    52: "142.94: two LINE planes again on SEG-8, converged "
                        "to x 0.42, breathing to 0.74; 145.00 the hiding "
                        "window into build B"}.get(_b, "held"),
         ticks={47: "one aperture stab on the bar's loudest crack",
                49: "one aperture stab",
                52: "one aperture stab before the build"}.get(_b, "-"),
         gestures={47: "STAIRS ROUND TRIP out to 0.50 and back",
                   50: "the 2-bar rest",
                   52: "STAIRS ROUND TRIP inward to 0.22 and back"}
         .get(_b, "-"),
         bed="movers line_wave with one off-beat dip per bar on a 3-beat "
             "cycle; ceiling depth_wave pulsing on the and-of-2; the triangle "
             "answers one syllable in four",
         why="The longest continuous vocal in the track (23.4 s) under a "
             "closed filter, and the show answers it with two planes, three "
             "ticks in eight bars and TWO BARS of darkness. 1.25 laser ev/bar")

# ======================================================================
# S11  BUILD B  bars 53-56  (145.749 - 156.721)   THE ARCHES
# ======================================================================
state(T(145.6800), "build B's statement, built inside the hiding window: the "
                   "CROSSING (x_cross - two crossing diagonal lines) at the "
                   "TOP of the band at its cap 0.50, mirrored at x 0.28, "
                   "cyan. Build A is the frame and the vault; build B is the "
                   "crossing - the same law, a different word. It replaces "
                   "the DOUBLE ARCH, which under `mirror` drew the colonnade "
                   "upside-down on the right head for every lit frame of the "
                   "body (critic_typeshit_v3 P1-1); an X is 180-degree "
                   "symmetric, and it is also the one shape whose whole "
                   "identity is the slow turn - the sweep below walks it "
                   "through the + at 45 and 135 degrees, so the calmest bar "
                   "in the second half has a picture that MORPHS instead of "
                   "one that merely rotates",
      unit="both", lit=True, pattern="x_cross", color="c2", flow=0.0,
      size=0.50, x=0.28, y=Y_TOP, symmetry="mirror", palette="frost")
gesture(T(145.7494), "bar 53: ANGLE SWEEP - one half-turn over a bar (rate "
                     "1.0, the SLOW end of the measured smooth band) at the "
                     "bench's own resolution, %d steps = %.2f CH10 bytes per "
                     "DMX frame. The X walks through the + at 45 and 135 "
                     "degrees and lands where it started: the sweep IS the "
                     "picture here, which is why it has to drift and not "
                     "ratchet" % (SWEEP_STEPS, 127.0 / SWEEP_STEPS),
        "angle_sweep", bars=1.0, to=1.0, steps=SWEEP_STEPS)
rest(T(148.4823), "bar 54: BUILD B'S BODY RESTS - a whole bar of room-dark "
                  "(2.753 s), the twin of build A's. 1.0 laser ev/bar in the "
                  "body", 151.2351 - 148.4823)
# -- the approach ------------------------------------------------------
state(T(151.1800), "bar 55 (the APPROACH): the crossing narrows to x 0.20 "
                   "and the roll starts moving it", unit="both", lit=True,
      x=0.20, size=0.46)
for _sl, _v in ((0, 0.30), (2, 0.34), (4, 0.38), (8, 0.42), (12, 0.46)):
    size_stab(T(on("kick", 55, _sl)), "build B bar 55 slot %d: the crossing "
                                      "contracts on the kick" % _sl, _v, 150,
              onsets="kick")
gesture(T(on("snare", 55, 8)), "bar 55: STAIRS - the pair walks 0.14 -> 0.44 "
                               "in 8 holds over two beats (build A used a "
                               "wipe here; the two approaches never use the "
                               "same gesture)", "stairs", beats=2.0, steps=8,
        **{"from": 0.10, "to": 0.44})
chop(T(on("snare", 55, 14)), "bar 55: 3-frame gate chop on L", unit="L",
     onsets="snare")
state(T(153.9780), "bar 56 (bar -1): the crossing grows points - the "
                   "FOUR-POINT STAR, the same family, 4-fold symmetric - and "
                   "the room shrinks to 0.38 at x 0.14. Build A holds the "
                   "vault and flickers the star; build B holds the star and "
                   "flickers the vault. The two builds trade the same three "
                   "symmetric words in reverse order, which is what "
                   "'build A re-cut' should mean",
      unit="both", pattern="four_point_star", size=0.38, x=0.14)
gesture(T(153.9870), "153.9870 - BUILD B PEAK (the broadband half-rise, +9.0 "
                     "ms off the bar line): a 4-frame WHITE stab",
        "color_snap", color="white", frames=4)
burst(T(on("snare", 56, 0)), "bar -1 beats 1-2: 8 Hz gate burst, 0.45 s (the "
                             "crack lane plays all sixteen sixteenths here)",
      hz=8.0, ms=450)
for _sl, _v in ((3, 0.34), (5, 0.32), (7, 0.30)):
    size_stab(T(on("kick", 56, _sl)), "bar -1 slot %d: contraction" % _sl,
              _v, 140, onsets="kick")
pchop(T(on("snare", 56, 8)), "bar -1 beat 3: SHAPE FLICKER - the star -> "
                             "the OCTAGON for a 16th on the crack",
      "octagon", CHOP_MS, onsets="snare")
burst(T(on("snare", 56, 10)), "bar -1 beat 3.5: the second 8 Hz burst, "
                              "0.375 s", hz=8.0, ms=375)
for _sl, _v in ((11, 0.28), (13, 0.24)):
    size_stab(T(on("kick", 56, _sl)), "bar -1 slot %d: the last "
                                      "contractions" % _sl, _v, 120,
              onsets="kick")
gesture(T(on("snare", 56, 15)), "bar -1, the last 16th: a 4-frame WHITE stab "
                                "into the second kill", "color_snap",
        color="white", frames=4)
cue(B(53), "bed: movers build_rise", "movers", "program",
    {"name": "build_rise"})
cue(B(53), "bed: ceiling charge", "ceiling", "program", {"name": "charge"})
pattern(B(53), "bed: movers step DOWN 0.25 -> 0.10 across the build, one "
               "level per bar", "movers", 4, 1,
        {"dim": {"base": 0.10, "hit": 0.25,
                 "steps": bars_str("x---------------", "6---------------",
                                   "5---------------", "2---------------")}})
pattern(B(53), "bed: the ceiling thins 0.25 -> 0.10", "ceiling", 4, 1,
        {"dim": {"base": 0.10, "hit": 0.25,
                 "steps": bars_str("x---------------", "7---------------",
                                   "5---------------", "3---------------")}})
dim_state(B(53), "triangle", 0.06,
          "bed: the triangle follows the muted bass out for the whole build")
for _b in range(53, 57):
    plan(_b, section="build_b",
         statement={53: "145.68: the CROSSING (x_cross) at the top of the "
                        "band, size 0.50, x 0.28, cyan",
                    54: "REST - a whole bar of room-dark",
                    55: "narrows to x 0.20, size 0.46 (the APPROACH)",
                    56: "bar -1: the FOUR-POINT STAR, 0.38 -> 0.24, "
                        "x 0.14"}.get(_b, "held"),
         ticks={55: "five contractions on the transcribed kicks + a gate "
                    "chop",
                56: "five contractions + an octagon flicker on the crack"}
         .get(_b, "-"),
         gestures={53: "ANGLE SWEEP, one half-turn per bar",
                   54: "the 1-bar rest",
                   55: "STAIRS 0.10 -> 0.44 (build A used a wipe here)",
                   56: "2 x 8 Hz bursts, 2 white stabs"}.get(_b, "-"),
         bed="movers build_rise stepping down; ceiling charge thinning; "
             "triangle follows the muted bass out",
         why="Build B is build A re-cut (raw correlation 0.620) and gets the "
             "same LAW with different words: the crossing instead of the "
             "frame, a stairs ladder instead of a wipe, the compass star "
             "instead of the vault. All six shapes across the two builds are "
             "180-degree symmetric, so neither build depends on which way up "
             "the right head is hung. Body 1.0 laser ev/bar with a whole bar "
             "of darkness; only the last two bars accelerate")

# ======================================================================
# S12  KILL VOID B  bar 57  (156.721 - 159.464)   LASERS OFF AGAIN
# ======================================================================
rest(T(T_KILLB), "156.7209 - annex bar 58, THE BIGGEST STEP IN THE SECOND "
                 "HALF (2 s 20-120 Hz -41.3 dB): the twin of bar 22, and the "
                 "lasers are OFF for all of it again",
     159.4637 - T_KILLB)
mover_abs(T(T_KILLB), 0.0, "KILL B: movers dark")
dim_state(T(T_KILLB), "ceiling", 0.0, "KILL B: ceiling dark")
dim_state(T(T_KILLB), "triangle", 0.06,
          "KILL B: the triangle keeps ONE ember at 0.06 - kill A was total "
          "silence, kill B is not quite; the two holes are not the same hole")
cue(T(T_KILLB + 2.0 * B16), "KILL B: one triangle heartbeat inside the "
                            "silence", "triangle", "step",
    {"dim": "dim", "value": 0.20, "dur_ms": 200})
cue(T(T_KILLB + 3.2 * B16), "KILL B: ... and out again", "triangle", "step",
    {"dim": "dim", "value": 0.06, "dur_ms": 200})
plan(57, section="kill_b", statement="LASERS OFF - the whole bar",
     ticks="-", gestures="the room is dark",
     bed="movers and ceiling dark; the triangle keeps one 0.06 ember and one "
         "heartbeat",
     why="The twin of bar 22 (mel correlation 0.985 over the whole 4-bar "
         "block). The MUSIC repeats; the show does not quite - kill A was "
         "total silence, kill B keeps one ember, so the second hole reads as "
         "a quotation rather than a loop")

# ======================================================================
# S13  RISER B  bars 58-60  (159.464 - 167.731)
# ======================================================================
state(B(58), "159.4637 - RISER B: out of the dark bar the beams return "
                   "as the FINER DASHED-LINE FAN (edge 52 - more beams, "
                   "finer spacing than riser A's plain fan) low at y 0.60, "
                   "pink, size 0.52, x 0.24",
      unit="both", lit=True, pattern="finer_dashed_line_fan", color="c1",
      size=0.52, x=0.24, y=Y_FLAT, symmetry="mirror", palette="siren")
lstep(B(58), "bar 58 (the BODY): the fan breathes 0.52 -> 0.80 over "
                   "the whole bar - one slow move, and that is the whole bar",
      "size", 0.80, 1714.0, env=[20, 10, 38])
# -- the approach ------------------------------------------------------
state(T(162.2066), "bar 59 (the APPROACH): the fan narrows to x 0.18 and the "
                   "riser's kicks start pumping it", unit="both", x=0.18,
      size=0.60)
for _sl, _v in ((0, 0.84), (2, 0.72), (4, 0.88), (6, 0.76), (8, 0.92),
                (10, 0.80), (12, 0.96), (14, 0.84)):
    size_stab(T(on("kick", 59, _sl)), "riser B bar 59 slot %d: the fan pumps "
                                      "UP on the kick" % _sl, _v, 150,
              onsets="kick")
state(T(164.9494), "bar 60 (bar -1): the fan shrinks to 0.42 at x 0.12 - the "
                   "twin of riser A's bar -1, but the ramp that follows is "
                   "in X, not in size", unit="both", size=0.42, x=0.12)
gesture(T(164.9494), "bar -1: STAIRS - eight X holds 0.16 -> 0.46 across the "
                     "first two beats, on the music's own sixteenth-kick "
                     "ramp (riser A answered that ramp with widening size "
                     "steps; riser B answers it with travel). 0.06 put the "
                     "near head at CH13 7 for seven frames (P1-4)",
        "stairs", beats=2.0, steps=8, **{"from": 0.16, "to": 0.46})
pchop(T(on("snare", 60, 6)), "bar -1 beat 2.5: SHAPE FLICKER - the finer "
                             "fan becomes the FINEST DASHED-LINE FAN (edge "
                             "72) for a 16th", "finest_dashed_line_fan",
      CHOP_MS, onsets="snare")
burst(T(on("snare", 60, 8)), "bar -1 beat 3: 8 Hz gate burst, 0.30 s",
      hz=8.0, ms=300)
burst(T(on("snare", 60, 10)), "bar -1 beat 3.5: the second 8 Hz burst, "
                              "0.30 s - two per bar is the cap", hz=8.0,
      ms=300)
for _sl, _v in ((0, 0.86), (2, 0.74), (4, 0.62)):
    size_stab(T(on("kick", 60, _sl)), "bar -1 slot %d: the fan pumps under "
                                      "the X ladder (riser A put the ramp in "
                                      "SIZE and the travel in nothing; riser "
                                      "B puts the ramp in X and the pumps "
                                      "under it)" % _sl, _v, 140,
              onsets="kick")
size_stab(T(on("kick", 60, 12)), "bar -1: one last contraction to 0.30",
          0.30, 140, onsets="kick")
gesture(T(167.1780), "167.1780 - THE PRE-HIT FLASH (rank 3's reserved word): "
                     "2 frames of white on the last 8th before the void, "
                     "then black. Rank 1 and rank 2 do not get this",
        "color_snap", color="white", frames=2)
V3 = 167.2280
state(T(V3 - 0.010), "DROP 3's scene, built BEHIND the void: CROSSED WIDE "
                     "FAN, red, size 0.70 at the top of the band",
      unit="both", lit=True, pattern="wide_fan", color="c2", size=0.70,
      x=0.25, y=Y_TOP, symmetry="crossed")
rest(T(V3), "THE VOID into DROP 3: 0.503 s, ending AT 167.7310. DROP 3 DRAGS "
            "- its slam sits 38.7 ms BEHIND bar 62 while DROP 1's sat 13.4 ms "
            "in front of bar 26, and there is no pickup here at all (the "
            "riser runs continuously through the instant where DROP 1 had "
            "one)", T_SLAM3 - V3)
void_bed(V3, T_SLAM3, "drop3")
cue(B(58), "bed: movers pod_work under the riser", "movers", "program",
    {"name": "pod_work"})
cue(B(58), "bed: ceiling charge", "ceiling", "program", {"name": "charge"})
mover_abs(B(58), 0.10, "the movers return to their 0.10 bed for the riser")
pattern(B(58), "bed: movers climb with the riser then freeze for bar -1, "
               "one level per bar", "movers", 3, 1,
        {"dim": {"base": 0.10, "hit": 0.25,
                 "steps": bars_str("4---------------", "7---------------",
                                   "x---------------")}})
pattern(B(58), "bed: the ceiling climbs with the riser, one level per bar",
        "ceiling", 3, 1,
        {"dim": {"base": 0.08, "hit": 0.25,
                 "steps": bars_str("4---------------", "6---------------",
                                   "x---------------")}})
pattern(B(58), "bed: the triangle follows the sub back in, one step per "
               "bar", "triangle", 3, 1,
        {"dim": {"base": 0.04, "hit": 0.25,
                 "steps": bars_str("3---------------", "6---------------",
                                   "x---------------")}})
for _b in range(58, 61):
    plan(_b, section="riser_b",
         statement={58: "159.4637: the FINER DASHED-LINE FAN (edge 52) at "
                        "y 0.60, pink, breathing 0.52 -> 0.80 - the BODY",
                    59: "narrows to x 0.18, size 0.60 (the APPROACH)",
                    60: "bar -1: 0.42 at x 0.12; 167.218 the crossed WIDE FAN "
                        "scene behind the void"}.get(_b, "held"),
         ticks={59: "eight aperture stabs UP on the transcribed kicks",
                60: "a shape flicker to the finest fan + one contraction"}
         .get(_b, "-"),
         gestures={60: "STAIRS 0.06 -> 0.46 across the 16th-kick ramp, 2 x 8 "
                       "Hz bursts, THE PRE-HIT FLASH (2 white frames), then "
                       "the 0.503 s VOID"}.get(_b, "-"),
         bed="movers pod_work climbing then frozen; ceiling charge; triangle "
             "follows the sub; the void is all three dark as STATE",
         why="Riser B is riser A re-cut to the sixteenth, so the LIGHT must "
             "not be: A answered the 16th-kick ramp with widening size steps, "
             "B answers it with an eight-hold X ladder, and B alone gets the "
             "rank-3 pre-hit flash before its void")


# ======================================================================
# DROP 3  bars 61-68  (167.731 - 189.635)  rank 3  palette siren (pink/red)
# FAMILY: THE RINGS - two_dotted_circles / dashed_semicircle /
#         circle_with_points / finer_dotted_circle / snowflake
# MOVERS: OFF (0.00) for bars 1-4, then a 0.04 GOBO silhouette on
#         gobo_scatter for bars 5-8
# NOTE: DROP 3 has NO WUB LANE AT ALL (the riddim sub is at 37.7-40.4 Hz,
#       below every published lane band), so the KICK owns the aperture
#       here and every void / re-entry comes from the annex's measured
#       sub_events table.
# ======================================================================
SZ3 = [0.70, 0.73, 0.76, 0.79, 0.82, 0.85, 0.88, 0.91, 0.94, 0.97]
SZ3_DN = [0.46, 0.44, 0.43, 0.41, 0.39, 0.37, 0.35, 0.34, 0.32, 0.30]
SH3 = {"bass": ["two_dotted_circles", "dashed_semicircle"],
       "snare": "circle_with_points"}
SH3_RING = {"bass": ["finer_dotted_circle", "fan"], "snare": "snowflake"}

gesture(T(T_SLAM3), "IMPACT DROP 3 (167.7310 - THE SOUND, 38.7 ms BEHIND bar "
                    "62: this slam DRAGS where DROP 1's pushed, 52 ms of "
                    "difference between two entries that are otherwise the "
                    "same music): WHITE crossed hit, 4 LIT frames, size 1.0",
        "white_hit", frames=4, crossed=True, size=1.0)
state(T(T_SLAM3 + 0.100), "+100 ms: colour snap - PINK, and the CROSS IS "
                          "HELD (rank 3 keeps rank 2's word and adds its "
                          "own). The fan settles to 0.50, the cap at the top "
                          "of the band", unit="both", color="c1",
      symmetry="crossed", size=0.50)
size_stab(T(167.9070), "167.9070 - the slam's own 0.110 s sub hole closes "
                       "(annex bar 62 step 1, +43.3 ms): the fan opens to "
                       "0.62 on it", 0.62, 150, onsets="kick")
size_stab(T(168.0760), "168.0760 - and the second one (step 2, +40.9 ms) "
                       "takes it to 0.76. Both are authored to the annex's "
                       "measured sub crossings, not to their sixteenths",
          0.76, 150, onsets="kick")
uncross(T(on("snare", 61, 4)), "beat 2: the UN-CROSS - one both-ramp over a "
                               "whole beat, 0.40 span", beats=1.0, span=0.40,
        land_label="beat 3: the un-cross lands - MIRROR x 0.35")
size_stab(T(on("snare", 61, 4)), "beat 2: an aperture stab under the "
                                 "un-cross", 0.84, 150, onsets="snare")
gesture(T(on("snare", 61, 6)), "beat 2.5: SOLO L - the right head goes dark "
                               "for 0.30 beat (short enough to clear the "
                               "beat-3 burst; a gate event on a dark head "
                               "moves nothing). Rank 3's word is the SOLO "
                               "ALTERNATION and no earlier drop uses it",
        "solo", unit="L", beats=0.30)
burst(T(on("kick", 61, 8)), "beat 3: 8 Hz gate stab, 0.30 s", hz=8.0, ms=300)
bounce(T(on("kick", 61, 8)), "beat 3: and a FAN BOUNCE from the top of the "
                             "band - CH14 snaps to 0.30 and climbs back to "
                             "1.0 over an eighth in 8 holds", to=0.30,
       beats=0.5, steps=6)
pchop(T(on("kick", 61, 10)), "beat 3.5: THE RINGS ANNOUNCED - wide_fan -> "
                             "TWO DOTTED CIRCLES (dots 160) for a 16th",
      "two_dotted_circles", CHOP_MS, onsets="kick")
size_stab(T(on("snare", 61, 6)), "beat 2.5: an aperture stab of 0.88 under "
                                 "the solo (x belongs to the un-cross for "
                                 "the whole of beat 2)", 0.88, 150,
          onsets="snare")
gesture(T(on("snare", 61, 10)), "beat 3.5: a 4-frame RED stab - rank 3 spends "
                                "a colour event inside bar 1, which rank 1 "
                                "and rank 2 do not", "color_snap", color="c2",
        frames=4)
gesture(T(on("snare", 61, 12)), "beat 4: SOLO R - the left head goes dark. "
                                "The alternation is the pair's answer to a "
                                "drop with no bass lane to follow",
        "solo", unit="R", beats=0.5)
yflip_cut(T(on("snare", 61, 14)), "beat 4.5: YFLIP CUT", 1, 260,
          onsets="snare")
size_stab(T(on("lead", 61, 12)), "beat 4: an aperture stab on the lead",
          0.90, 130, onsets="lead")
black(T(tb(61, 15)), "the and-of-4: BLACK STAB, 3 frames, into the ride")
bar1_bed(T_SLAM3, "drop3", 0.0, "drop_ride", "shockwave", pal="candy")
# -- the ride ---------------------------------------------------------
state(T(on("kick", 62, 0)), "statement bar 2: CARRIER A - the FINER "
                            "DASHED-LINE FAN pair (edge 52) wide at x 0.25, "
                            "down to y 0.70 at the ride aperture 0.35. The "
                            "kick is the sub here, so the kick pumps them",
      unit="both", pattern="finer_dashed_line_fan", size=RIDE_AP, x=0.25,
      y=Y_RIDE)
RING1 = on("kick", 63, 0)
state(T(RING1), "statement bars 3-4: THE RINGS CARRY - TWO DOTTED CIRCLES "
                "(dots 160) take the room for two whole bars at the cap "
                "0.50, at the top of the band, x 0.34. The kicks contract "
                "them instead of growing them",
      unit="both", pattern="two_dotted_circles", x=0.34, size=0.50, y=Y_TOP)
D3H2 = 174.7760
rest(T(174.4000), "the SUB VOID the annex measured at 174.316-174.776: the "
                  "beams hold its last 0.376 s (a void of 1/8..2 beats is "
                  "what the law asks and what the room reads; the first "
                  "60 ms of the hole still carry the kick that opens it)",
     D3H2 - 174.4000)
gesture(T(D3H2), "174.7760 - DROP 3's second hit (annex bar 64 step 9, and it "
                 "DRAGS 55 ms): a COLOURED RE-HIT at 0.48, red",
        "rehit", size=0.48, color="c2", frames=4)
lstep(T(174.9490), "174.9490 - the second sub crossing 173 ms later (step "
                   "10, +56.7 ms): an X PUNCH of 25 bytes rather than a size "
                   "stab - the 174.776 re-hit's own aperture pulse is still "
                   "running", "x", 0.14, 90, onsets="kick")
wipe(T(on("snare", 64, 8)), "bar 4 turnaround: WIPE-THROUGH at 0.50 span - "
                            "the rings travel through each other. Off the "
                            "0.6 travel cap, which put the right unit at "
                            "CH13 8 for three frames (P1-4)", beats=1.0,
     span=0.50)
black(T(on("snare", 64, 12)), "bar 4 beat 4: black stab hides the wipe's snap")
state(T(178.6000), "statement bar 5: back to the FAN PAIR at y 0.70 / 0.35, "
                   "red - two sub voids straddle this bar and the flat fans "
                   "take the re-hits (a flat shape has no extent cap, so a "
                   "re-hit can be big)", unit="both",
      pattern="finer_dashed_line_fan", color="c2", x=0.40, size=RIDE_AP,
      y=Y_RIDE)
rest(T(178.7000), "the first of bar 66's two sub voids (178.442-179.072): "
                  "the beams hold its last 0.372 s", 179.0720 - 178.7000)
gesture(T(179.0720), "179.0720 - the first re-entry (annex bar 66 step 2, "
                     "+65.4 ms): a COLOURED re-hit at 0.56, pink",
        "rehit", size=0.56, color="c1", frames=4)
rest(T(180.0500), "and the second void, the big one: 1.237 s of sub silence "
                  "(179.210-180.447, floor -79.5 dBFS). The lasers hold its "
                  "last 0.397 s - long enough to be the void the re-hit "
                  "comes out of, short enough that DROP 3 stays inside L8's "
                  "15 % darkness cap with five authored voids in it",
     180.4470 - 180.0500)
gesture(T(180.4470), "180.4470 - THE BIGGEST RE-ENTRY IN DROP 3 (annex bar "
                     "66 step 10, +69.0 ms - it DRAGS): a COLOURED re-hit at "
                     "0.68, PINK against the red carrier - the two re-entries "
                     "of bar 66 are one gesture in two halves, and a re-hit "
                     "in the carrier's own colour would move no byte at all",
        "rehit", size=0.68, color="c1", frames=4)
rest(T(181.0500), "the void before the SECOND SUSTAINED re-entry: 0.357 s",
     181.4066 - 181.0500)
gesture(T(181.4066), "181.4066 (annex bar 67 downbeat, +15.0 dB of 20-120 "
                     "Hz): DROP 3's SECOND SUSTAINED RE-ENTRY - a third "
                     "coloured re-hit at 0.60, pink. DROP 1 does not have "
                     "this bar; it is one of the two things the annex found "
                     "that separate the two drops", "rehit", size=0.60,
        color="c1", frames=4)
state(T(181.5000), "statement bar 6: THE RINGS return as the FINER DOTTED "
                   "CIRCLE (dots 220) at the cap 0.50, top of the band, "
                   "x 0.30 - a finer ring than bars 3-4's pair",
      unit="both", pattern="finer_dotted_circle", size=0.50, x=0.30, y=Y_TOP)
state(T(184.1494), "HERO bars 7-8: the CROSSED X on the WIDE FAN at the hero "
                   "height y 0.85 and its cap 0.42, carrying the SEG-32 "
                   "GRADIENT with a forward flow - the finest colour "
                   "division the fixture has, on the biggest picture it "
                   "draws, in the loudest section of the track",
      unit="both", pattern="wide_fan", symmetry="crossed", color="seg32",
      flow=0.30, x=0.25, size=HERO_AP, y=Y_HERO)
bounce(T(184.1494), "hero bar 7: FAN BOUNCE x4 - four bounces on the four "
                    "beats of the bar, each a snap to 0.20 and a climb back "
                    "to 0.85. Rank 3's hero bar puts the beat in Y",
       to=0.20, beats=0.5, steps=6, x4=True)
burst(T(on("snare", 67, 4)), "hero bar 7 beat 2: the crack gets the 8 Hz "
                             "stab on the held X (beat 3 is inside the "
                             "185.310 rest, and a gate chop on a beam that "
                             "is already out moves nothing)", hz=8.0, ms=375)
rest(T(185.3900), "185.3494 - annex drop3_late_cut: 'the sub is CUT here, "
                  "not hit' (<150 Hz -29.4 -> -40.9 dB on an odd sixteenth "
                  "DROP 1 does not have). 0.383 s of dark to the last "
                  "re-entry", 185.7730 - 185.3900)
gesture(T(185.7730), "185.7730 - the LAST re-entry of the track and the "
                     "largest drag in it (+80.7 ms behind its sixteenth): a "
                     "coloured re-hit at 0.66, pink, authored to the sound",
        "rehit", size=0.66, color="c1", frames=4)
state(T(186.8923), "statement bar 8 (the EXIT): back to MIRROR, the FAN PAIR "
                   "at y 0.70 / 0.35, red, x 0.30 - the X opens and the "
                   "track starts to leave", unit="both",
      pattern="finer_dashed_line_fan", symmetry="mirror", color="c2", x=0.30,
      size=RIDE_AP, y=Y_RIDE, flow=0.0)
gesture(T(186.8923), "exit bar 8: STAIRS - the pair walks 0.10 -> 0.46 in 8 "
                     "holds over 2.5 beats", "stairs", beats=2.5, steps=8,
        **{"from": 0.10, "to": 0.46})
bounce(T(on("snare", 68, 8)), "exit bar 8 beat 3: one last FAN BOUNCE",
       to=0.25, beats=0.5, steps=5)
W3 = emit_ride("drop3", 170.3900, 184.1494, sizes=SZ3,
               lanes=("kick", "snare"), bass="kick",
               x_busy=[(on("snare", 64, 8), tb(64, 12))],
               quiet_kick=0.0, quiet_bass=0.0, budget=33,
               snare_cycle="cxpcpx", bass_cycle="ssp",
               punch=(0.22, -0.18, 0.18, -0.22),
               gate_busy=[(on("kick", 61, 8), on("kick", 61, 8) + 0.35)],
               dark_spans=[(174.4000, D3H2), (178.7000, 179.0720),
                           (180.0500, 180.4470), (181.0500, 181.4066)],
               size_busy=[(D3H2, D3H2 + 0.21), (179.0720, 179.2820),
                          (180.4470, 180.6570), (181.4066, 181.6170)],
               shapes=[(tb(62), RING1, SH3), (RING1, 178.6000, SH3_RING),
                       (178.6000, 181.5000, SH3),
                       (181.5000, 184.1494, SH3_RING)],
               size_override=[(RING1, 178.6000, SZ3_DN),
                              (181.5000, 184.1494, SZ3_DN)])
# DROP 3 needs no GENERATED rests: the annex measured five sub voids
# inside it (0.460 / 0.630 / 0.687 / 0.357 / 0.463 s) and every one of them
# is authored above, which is already more than L8's one-per-2-bars and
# takes the drop to the edge of its 15 % darkness cap.
W3B = emit_ride("drop3-hero", 184.1494, 185.3900, sizes=SZ3,
                size_busy=[(185.7730, 185.9830)],
                lanes=("kick", "snare"), bass="kick", gate_start=1,
                snare_cycle="cx", bass_cycle="s", budget=6,
                gate_busy=[(on("snare", 67, 8), on("snare", 67, 8) + 0.42)],
                punch=(0.20, -0.20))
W3C = emit_ride("drop3-exit", 186.8923, 188.8000, sizes=SZ3,
                size_busy=[(185.7730, 185.9830)],
                lanes=("kick", "snare"), bass="kick", gate_start=0,
                x_busy=[(186.8923, tb(68, 10))],
                snare_cycle="pc", bass_cycle="sp", shapes=SH3, budget=9)
gesture(T(T_D3LAST), "188.9490 - THE LAST KIT HIT OF THE TRACK (annex bar 69 "
                     "step 12, beat 4, -0.4 ms): a 4-frame WHITE stab. The "
                     "show spends white five times in 213 s and this is the "
                     "last of them", "color_snap", color="white", frames=4)
size_stab(T(T_D3LAST + 0.020), "and the fans collapse to 0.22 behind it",
          0.22, 300, onsets="snare")
black(T(T_D3SUBCUT), "189.3810 - the sub is cut on the 1/32 (annex: halfway "
                     "between steps 14 and 15, the only 1/32 event the "
                     "annex publishes): a 3-frame BLACK STAB on it")
drop_bed(62, 6)
hero(67, 2, "under the crossed X on the seg-32 gradient", led="depth_wave")
mover_abs(T(178.6637), SILHOUETTE,
          "MOVERS IN DROP 3, second half: the heads come up to a 0.04 "
          "SILHOUETTE on `gobo_scatter` - scatter_chase's per-head ellipse "
          "travel and walking binary flash with RANK 21's _GOBO_RING "
          "(open/dots/lines/break/star) walked on top, each head adopting "
          "the new gate only on a frame it is already dark. `scatter_chase` "
          "itself writes set_gobo(\"open\") and set_prism(False) on every "
          "head every frame, so the v1.0 file DOCUMENTED a gobo pass and "
          "shipped a second plain OFF (critic_typeshit_v3 P0-2). DROP 1 is "
          "fully off, DROP 2 a PRISM silhouette, DROP 3 off for four bars "
          "and then a GOBO silhouette: three different answers to the user's "
          "\"a mix of fully off and ~4 % silhouette maybe with gobos/prisms\"")
cue(T(178.6637), "bed: movers gobo_scatter - the gobo ring walking inside "
                 "each head's own dark frames, under the silhouette",
    "movers", "program", {"name": "gobo_scatter"})
cue(B(64), "bed: ceiling row_tide", "ceiling", "program", {"name": "row_tide"})
cue(B(67), "bed: ceiling starfield", "ceiling", "program",
    {"name": "starfield"})
plan(61, section="drop3 (r3)",
     statement="scene CROSSED red WIDE FAN behind a 0.503 s void (with the "
               "PRE-HIT FLASH before it) -> WHITE crossed hit 4 LIT fr at "
               "167.7310 (the slam DRAGS 38.7 ms) -> PINK at +100 ms with the "
               "CROSS HELD -> un-cross on beat 2 -> mirror x 0.35",
     ticks="stabs on the annex's measured sub crossings 167.907 and 168.076, "
           "on the beat-2 crack and on the lead; the family announced with "
           "wide_fan -> TWO DOTTED CIRCLES",
     gestures="white_hit, UN-CROSS, SOLO L (beat 2.5), 8 Hz stab + FAN BOUNCE "
              "(beat 3), SOLO R (beat 4), YFLIP CUT, BLACK STAB",
     bed="void = all three dark; at the slam MOVERS 0.00 - FULLY OFF for the "
         "first four bars; ceiling WHITE POP + shockwave; hue candy",
     why="Rank 3 gets everything rank 2 had plus the PRE-HIT FLASH, the SOLO "
         "ALTERNATION and a second sustained internal re-entry. And it is "
         "authored to a slam that DRAGS: DROP 3 is DROP 1 re-cut (mel "
         "correlation 0.908) and the two entries are 52 ms apart in opposite "
         "directions - the light has to know that")
for _b in range(62, 69):
    plan(_b, section="drop3 (r3)",
         statement={62: "CARRIER A: the FINER DASHED-LINE FAN pair (edge 52) "
                        "at y 0.70 / 0.35, x 0.25 - the KICK is the sub here",
                    63: "THE RINGS CARRY: TWO DOTTED CIRCLES (dots 160) at "
                        "the cap 0.50, top of the band, x 0.34, for two bars",
                    64: "rings held (wipe through each other on beat 3)",
                    65: "178.60 back to the FAN PAIR, red, x 0.40 - two sub "
                        "voids straddle this bar",
                    66: "181.50 the FINER DOTTED CIRCLE (dots 220) carries, "
                        "x 0.30",
                    67: "HERO: the CROSSED X on the WIDE FAN at y 0.85 / "
                        "0.42 with the SEG-32 GRADIENT",
                    68: "exit: MIRROR fan pair at y 0.70, red, x 0.30"}
         .get(_b, "held"),
         ticks="every unanswered kick/crack cluster on the sound - DROP 3 has "
               "NO wub lane at all, so the kick owns the aperture: a kick "
               "moves the aperture (TEN levels - the finest of the three "
               "drops) or SWITCHES THE SHAPE "
               "(two_dotted_circles <-> dashed_semicircle; over the ring "
               "carrier finer_dotted_circle <-> fan); a crack chops the gate "
               "3 frames on alternating heads, punches x, or snaps "
               "circle_with_points / snowflake",
         gestures={63: "the 0.460 s sub void -> the 0.48 RE-HIT at 174.776 "
                       "(it drags 55 ms), then a contraction on the second "
                       "crossing",
                   64: "WIPE-THROUGH 0.50 + black stab",
                   65: "0.630 s dark -> the 0.56 RE-HIT at 179.072; then "
                       "0.687 s dark -> the 0.68 RE-HIT at 180.447 (out of "
                       "1.24 s of sub silence)",
                   66: "0.357 s void -> the 0.60 RE-HIT at 181.4066 - the "
                       "SECOND sustained re-entry, which DROP 1 does not have",
                   67: "FAN BOUNCE x4 across the bar; 8 Hz stab; the sub CUT "
                       "at 185.349 -> 0.463 s dark -> the 0.66 re-hit at "
                       "185.773, the largest drag in the track",
                   68: "STAIRS 0.10 -> 0.46; a 4-frame WHITE stab on the LAST "
                       "KIT HIT (188.949); a BLACK STAB on the 1/32 sub cut "
                       "(189.381)"}.get(_b, "-")
         + " - plus a rest in the music's own gap every 2 bars",
         bed=("movers OFF (0.00)" if _b < 65 else
              "movers at the 0.04 GOBO silhouette on gobo_scatter")
             + "; ceiling rhythm echo on the 3-beat odd cycle; triangle "
               "heartbeat; both duck to 0.08 under the hero X",
         why={62: "The kick is the aperture lane for the whole drop because "
                  "the annex proved there is no wub lane to follow here",
              63: "The family carries two bars, as in every drop - but with "
                  "RINGS, which share not one shape with the SLABS or the "
                  "BLADES",
              65: "Two measured sub voids in one bar, 0.63 s and 1.24 s: the "
                  "light is out for both and comes back coloured, never "
                  "white, and never as big as the slam",
              66: "The second sustained re-entry is DROP 3's own - DROP 1 "
                  "has no bar 67 - so the show gives it its own void and its "
                  "own re-hit rather than repeating bar 65's",
              67: "The loudest bar of the loudest section: the crossed X, the "
                  "finest gradient the fixture has, and the beat in Y",
              68: "The exit is authored to the last three measured events of "
                  "the track: the last kit hit, the 1/32 sub cut, and the "
                  "bar line where the drums stop dead"}.get(_b, ""))

# ======================================================================
# S15  OUTRO  bars 69-70  (189.635 - 195.121)   THE LASERS FALL WITH IT
# ======================================================================
rest(B(69), "189.6351 - THE DRUMS STOP DEAD ON THE BAR LINE (drums stem "
                 "-6.7 -> -49.2 dBFS in one bar). The lasers fall with the "
                 "music and stay out for eleven seconds: two bars of outro "
                 "and two bars of the tail. Nothing is authored over the "
                 "closing vocal until 200.55", 200.5500 - T_OUTRO)
mover_abs(B(69), 0.06, "outro: the movers drop to a 0.06 silhouette "
                            "behind the voice")
cue(B(69), "outro: movers drift", "movers", "program", {"name": "drift"})
cue(B(69), "outro: movers pose sky - a silhouette behind the booth",
    "movers", "pose", {"name": "sky"})
dim_state(B(69), "ceiling", 0.10, "outro: the ceiling holds low")
dim_state(B(69), "triangle", 0.08, "outro: the triangle holds low")
cue(B(69), "bed hue dusk for the outro", "look", "palette",
    {"name": "dusk"})
cue(B(69), "outro: ceiling afterglow_embers", "ceiling", "program",
    {"name": "afterglow_embers"})
onset_lane(B(69), "bed: the triangle answers one syllable in three of the "
                  "closing vocal - the only rhythm left", "triangle", 6,
           "vocal", {"dim": {"base": 0.05, "hit": 0.18, "steps": "x.."}})
pattern(B(69), "bed: the movers breathe out over the outro", "movers", 2, 3,
        {"dim": {"base": 0.04, "hit": 0.14,
                 "steps": bars_str("x-------6-------", "5-------3-------")}})
pattern(B(69), "bed: the ceiling decays", "ceiling", 2, 3,
        {"dim": {"base": 0.04, "hit": 0.16,
                 "steps": bars_str("x-------6-------", "4-------2-------")}})
plan(69, section="outro",
     statement="LASERS OUT on the bar line and out for 11 s",
     ticks="-", gestures="the fall",
     bed="movers to a 0.06 silhouette on drift/pose sky; ceiling "
         "afterglow_embers decaying; the triangle answers one syllable in "
         "three",
     why="The drums stop dead at 189.6351 and the show stops with them. One "
         "laser event in the whole section - the direction's 'off sometimes' "
         "applied to an ending")
plan(70, section="outro", statement="dark", ticks="-", gestures="-",
     bed="movers/ceiling decaying; triangle on the vocal",
     why="Still dark: the sub is in its staged withdrawal and there is "
         "nothing to answer")

# ======================================================================
# S16  OUTRO TAIL  bars 71-74  (195.121 - 206.092)   ONE LAST PLANE
# ======================================================================
state(T(200.5500), "200.55 (bar 73) - after eleven seconds of darkness one "
                   "last picture: the TWO_LINES tunnel again (geo 220), the "
                   "shape the show opened with, at the top of the band on "
                   "SEG-16, size 0.24, unison at centre, blue. There is no "
                   "low end at all from 195.566 to 206.981, so this is a "
                   "plane in a silent room",
      unit="both", lit=True, pattern="two_lines", color="seg16", flow=0.14,
      size=0.24, x=0.50, y=Y_TOP, symmetry="unison", palette="dusk")
rest(T(206.0900), "206.0923 - THE FINAL CUT (2 s band steps of -42.1 dB, "
                  "-55.9 dB and -20.9 dB: everything stops). The lasers cut "
                  "ON it and the show ends dark, through the 2.8 s reverb "
                  "tail and the 3.93 s of digital silence after it",
     DUR - 206.0900)
plan(71, section="outro_tail", statement="dark", ticks="-", gestures="-",
     bed="movers/ceiling breathing out; triangle on the vocal",
     why="Two more bars of darkness - the longest single rest in the show "
         "outside the drops is the 11 s that spans the outro and this")
plan(72, section="outro_tail", statement="dark", ticks="-", gestures="-",
     bed="-", why="-")
plan(73, section="outro_tail",
     statement="200.55: the TWO_LINES TUNNEL returns on SEG-16, size 0.24, "
               "unison at centre - the shape the show opened with",
     ticks="-", gestures="-",
     bed="movers 0.04 breathing; ceiling embers; triangle on the last "
         "syllables",
     why="A callback, not a reprise: the same tunnel the intro drone got, "
         "smaller and colder, in a room with no low end at all")
plan(74, section="outro_tail", statement="held", ticks="-", gestures="-",
     bed="-", why="One picture holds to the final cut")

# ======================================================================
# S17  TAIL  bars 75-77  (206.092 - 212.857)   ENDS DARK
# ======================================================================
mover_abs(T(T_FINALCUT), 0.0, "the final cut: movers out")
dim_state(T(T_FINALCUT), "ceiling", 0.0, "the final cut: ceiling out")
dim_state(T(T_FINALCUT), "triangle", 0.0, "the final cut: triangle out")
plan(75, section="tail", statement="DARK - the show ends dark",
     ticks="-", gestures="-",
     bed="all three surfaces out at 206.0923",
     why="Everything stops at 206.0923 and so does the room. 0 laser events "
         "in the tail")
plan(76, section="tail", statement="dark", ticks="-", gestures="-", bed="-",
     why="reverb tail to 208.926, then 3.93 s of digital silence")

# ======================================================================
# WRITE - with the closing audits
# ======================================================================
# (0) L5's same-dimension rule, closed by construction: every authored laser
#     STEP is shortened so it ends 6 ms before the next excursion on its own
#     dimension and unit, and a GESTURE that would overlap one raises here
#     rather than in the room.  Gesture windows are derived from the macro
#     table in _gestures.json (the same durations the loader expands).
def _gesture_windows(kind, prm):
    _d = (GEST.get(kind) or {}).get("defaults", {})
    fr = float(prm.get("frames", _d.get("frames", 4) or 4)) * 0.025
    bt = float(prm.get("beats", _d.get("beats", 1.0) or 1.0)) * BEAT
    br = float(prm.get("bars", _d.get("bars", 1.0) or 1.0)) * BAR
    return {
        "white_hit": {"lit": fr, "color": fr, "size": fr, "x": fr},
        "rehit": {"lit": fr, "color": fr, "size": 0.200},
        "color_snap": {"color": fr},
        "cross": {"x": fr},
        "uncross": {"x": bt}, "wipe_through": {"x": bt}, "split": {"x": bt},
        "stairs": {"x": bt}, "stairs_rt": {"x": bt},
        "flyover": {"y": bt}, "fan_bounce": {"y": bt},
        "fan_bounce_x4": {"y": 3.0 * BEAT + bt},
        "angle_sweep": {"angle": br},
    }.get(kind, {})


_rows = {}
for _c in CUES:
    if _c["track"] != "lasers":
        continue
    _t = tcue(_c)
    _u = _c["params"].get("unit", "both")
    _units = ("L", "R") if _u in ("both", "alt") else (_u,)
    if _c["action"] == "step" and _c["params"].get("dim") not in (None, "gate"):
        _spans = {_c["params"]["dim"]:
                  float(_c["params"].get("dur_ms", 0.0)) / 1000.0}
        _is_step = True
    elif _c["action"] == "gesture":
        _spans = _gesture_windows(_c["params"].get("kind"), _c["params"])
        _is_step = False
    else:
        continue
    for _d, _dur in _spans.items():
        for _uu in _units:
            _rows.setdefault((_d, _uu), []).append([_t, _dur, _c, _is_step])
_trimmed = 0
for _k, _es in sorted(_rows.items()):
    _es.sort(key=lambda r: r[0])
    for _a, _b in zip(_es, _es[1:]):
        if _b[0] >= _a[0] + _a[1] - 1e-6:
            continue
        if not _a[3]:
            raise SystemExit("L5: gesture %r at %.3f overlaps %r at %.3f on "
                             "dimension %s" % (_a[2]["label"][:40], _a[0],
                                               _b[2]["label"][:40], _b[0],
                                               _k[0]))
        _new = _b[0] - _a[0] - 0.006
        if _new < 0.050:
            raise SystemExit("L5: step %r at %.3f cannot be trimmed under "
                             "%r at %.3f on %s (only %.0f ms left)"
                             % (_a[2]["label"][:40], _a[0],
                                _b[2]["label"][:40], _b[0], _k[0],
                                _new * 1000.0))
        _a[2]["params"]["dur_ms"] = round(_new * 1000.0, 1)
        _fr = max(2, int(_new / 0.025))
        if "env" in _a[2]["params"]:
            _a[2]["params"]["env"] = [0, min(2, _fr - 1), _fr - 1]
        _a[1] = _new
        _trimmed += 1
print("  trim pass: %d laser step(s) shortened so no two excursions share a "
      "dimension" % _trimmed)

# (1) every laser size lane re-priced against every TALL statement it runs
#     over (a statement authored after the lane would slip the per-cue check)
for _c in CUES:
    if _c["track"] == "lasers" and _c["action"] == "pattern" \
            and "size" in _c["params"]["lanes"]:
        _t0 = tcue(_c)
        _t1 = _t0 + float(_c["params"]["len_bars"]) \
            * float(_c["params"]["repeat"]) * BAR
        _ln = _c["params"]["lanes"]["size"]
        _peak = max(float(_ln.get("base", 0.0)), float(_ln.get("hit", 0.0)))
        for _a, _b, _pat, _y in tall_spans(_t0, _t1):
            check_tall(_a, _pat, _peak, _y, "size lane %r" % _c["label"][:40])

# (2) gate 7: every pattern instant on each unit (chop start / end, statement
#     pattern change) >= CHOP_MIN_S from the next, or coincident (one switch)
_inst = {"L": [], "R": []}
for _c in CUES:
    if _c["track"] != "lasers":
        continue
    _t = tcue(_c)
    _us = ("L", "R") if _c["params"].get("unit", "both") in ("both", "alt") \
        else (_c["params"]["unit"],)
    if _c["action"] == "step" and _c["params"].get("dim") == "pattern":
        for _u in _us:
            _inst[_u].append((_t, "chop %s" % _c["params"]["value"],
                              _c["label"][:48]))
            _inst[_u].append((_t + float(_c["params"]["dur_ms"]) / 1000.0,
                              "chop-end", _c["label"][:48]))
_prev = None
for _t, _pat in PBASE:
    if _prev is not None and _pat != _prev:
        for _u in ("L", "R"):
            _inst[_u].append((_t, "state->%s" % _pat, ""))
    _prev = _pat
for _u in ("L", "R"):
    _ts = sorted(_inst[_u])
    for _a, _b in zip(_ts, _ts[1:]):
        _g = _b[0] - _a[0]
        if 0.0015 < _g < CHOP_MIN_S - 0.0015:
            raise SystemExit("gate 7: pattern instants %.0f ms apart on %s "
                             "(min %.0f ms): %.3f %s [%s] -> %.3f %s [%s]"
                             % (_g * 1000.0, _u, CHOP_MIN_MS, _a[0], _a[1],
                                _a[2], _b[0], _b[1], _b[2]))

# (3) the flat carriers must sit at cap_size(their y), so no chop to a TALL
#     shape ever needed a companion size stab (the tick counts must not move)
_comp = [c for c in CUES if c["label"].startswith("companion:")]
if _comp:
    raise SystemExit("%d companion size stab(s) appeared - a flat carrier "
                     "sits above cap_size(its y): %s"
                     % (len(_comp), "; ".join("%.3f %s" % (tcue(c),
                                                           c["label"][:60])
                                              for c in _comp[:4])))

# (4) every TALL statement sits at the TOP of the band (a tall shape lowered
#     shrinks), every FLAT statement in 0.55-1.0
for _t, _pat in PBASE:
    _y = base_y(_t)
    if tall(_pat) and _y < Y_TOP - 1e-9:
        raise SystemExit("tall shape %s at %.3f sits at y %.2f - author it at "
                         "Y_TOP" % (_pat, _t, _y))
    if not tall(_pat) and _y < Y_CALM - 1e-9:
        raise SystemExit("flat shape %s at %.3f sits at y %.2f - the room "
                         "note asks for 0.55-0.70" % (_pat, _t, _y))

# (5) L3: no lasers.dim below 1.0 anywhere
for _c in CUES:
    if _c["track"] == "lasers" and _c["action"] == "dim" \
            and float(_c["params"].get("level", 1.0)) < 1.0:
        raise SystemExit("L3: a lasers.dim below 1.0 at %.3f" % tcue(_c))

# (6) L12: no bed level above the 0.25 ceiling
for _c in CUES:
    if _c["track"] in ("movers", "ceiling", "triangle"):
        _v = None
        if _c["action"] == "dim":
            _v = float(_c["params"].get("level", 0.0))
        elif _c["action"] == "step" and _c["params"].get("dim") == "dim":
            _v = float(_c["params"].get("value", 0.0))
        if _v is not None and _v > 0.2505:
            raise SystemExit("L12: %s at %.3f is %.3f, over the 0.25 bed"
                             % (_c["track"], tcue(_c), _v))

CUES.sort(key=lambda c: (tcue(c), 0 if c["track"] == "lasers" else 1))
show = dict(HEADER)
show["cues"] = CUES
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(show, fh, indent=1, ensure_ascii=False)
with open(PLAN, "w", encoding="utf-8") as fh:
    json.dump(BARS, fh, indent=1, ensure_ascii=False)
print("wrote", OUT, len(CUES), "cues")
