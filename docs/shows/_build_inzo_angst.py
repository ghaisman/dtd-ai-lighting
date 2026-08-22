# -*- coding: utf-8 -*-
"""_build_inzo_angst.py - builds docs/shows/inzo_angst.timecode.json (v2.3.1, exclusive).

v2.3.1 (revise_angst_v3, 2026-08-22, against logs/gate/critic_angst_v3.md, whose
verdict was THE DIRECTION LANDED with one engine P0 and four P1s). Report:
logs/gate/revise_angst_v3_report.md. Probes: logs/gate/wire_harness/revise_angst_v3_*.py.

  P1-1  act3's `movers.pose sky` pin at 135.767 is DELETED. dmx/show.py is
        explicit that a pinned pose "outranks the program's own aim", so
        `breakdown_drift` - the program whose own label says "moving, slow" -
        aimed nothing and the heads were PARKED for all 33 bars of the Watts
        monologue, the one section where the lasers are (correctly) dark for
        15.90 bars and the movers are the only surface left breathing.
        Measured after: front pan/tilt moving 98.1 % of act3 frames, mid 29.8 %
        (before: 0.8 % / 0.6 %).
  P1-2  the two RISER fan bounces (38.745 / 39.102) are DELETED. On the wire
        each moved CH14 by 9 bytes - 7 % of the fixture's manual Y range -
        while the co-located aperture words swung CH8 by 59 and 66 bytes in the
        SAME frames, so the room read the aperture and the vertical nod was
        invisible. RL-BRIEF makes the fan bounce a DROP primitive; the show now
        carries ONE clean three-beat bounce statement (the drop pulse at
        97.700 / 98.100 / 98.500, CH8 parked at 142, swing 0, CH1 lit 9/9) and
        the riser's two kicks answer in the one channel pair an aperture stab
        cannot smother: a 28 -> 20 and a 28 -> 16 DOT-COUNT chop, which is
        build A's own language.
  P1-3  the calm size breaths are authored at the amplitude the ROOM reads,
        not at the one that moved `laser_byte_change_events_per_bar_median`:
        build A 0.56 -> 0.68 and 0.60 -> 0.48, build B 0.40 -> 0.52 (31 / 31 /
        29 bytes of CH8 = 12 % of full scale, the depth of the groove's kept
        breath), every step still a 1-byte ramp. The groove's own breath is on
        the critic's keep list and is UNTOUCHED. The contrast is published on
        the DISCRETE-hit proxy, which can tell a 1-byte ramp from a stab.
  P1-4  THE OUTRO EXHALES. It used to be 8 bars carrying one wire event with
        CH8 at 86 and zero bytes of swing. One cue now decays the aperture
        0.40 -> 0.21 across the whole lit outro: 47 bytes of CH8, 47 changes,
        every one 1 byte, a byte every 140 ms, monotone, still running when the
        button cuts it - and never under CH8 51, because a small picture over a
        parked galvo is the envelope's banned hot beam. The final_line / outro
        boundary moves to the RELIGHT (184.412): v2.3's 4.8 s hole had put 2.54
        bars of black at the head of a section whose note promises a held
        gradient, and L4 prices an `outro` at 0.10 laser ev/bar - i.e. no
        authored laser cue at all in 8 bars - so the decay is authored 12 ms
        before the relight, where it is already live on the first lit frame.
  P2-1  act3 held a byte-identical laser frame for 9.78 s and again for 6.05 s.
        One slow breath per spoken phrase (157.300 / 162.300 / 168.400) breaks
        both: the longest identical LIT run in act3 is now 1.18 s. The arrival's
        draw-in became ONE continuous aperture ramp instead of a 4-step pattern
        lane - one event, 46 bytes in 1-byte steps instead of four 10-byte snaps.
  NEW   the reprise's silhouette moves to `gobo_scatter`, which the engine
        registered on 2026-08-22 (the critic's STILL-OWED item 3). The GOBO half
        of the user's "gobos/prisms" is authorable for the first time, so the
        four lit mover passes read PRISM / PRISM / PRISM / GOBO. It is inert on
        today's wire (P0-1) and the render sha proves it.

  DECLINED, with the measurement: P0-1 is ENGINE (`Director._latch_envelope`
  must be guarded with `_tc_exclusive()`); the show already authors the right
  program at the right instant and the render is byte-identical with or without
  the change, so the fix here is the CUE SHEET, which now records the wire truth
  beside the authored choice for every drop. P0-2: the ROOM LADDER was run over
  2.0-20.4 s through the gate-8 degraded chain and NOTHING survives - the whole
  intro scores 0.02-0.62 against confirm bars of 0.62-0.80 and the first instant
  that clears is 20.2 s, the sub entry the show already anchors; the intro is
  structurally unreachable and the honest contrast is the intro-excluded one.
  P2-2 is the drop_ride program's, not the show's. P2-3's `drop_min 3` bar is
  122.568, the KEEPER one-bar kill. P2-4 was tried and reverted: deleting the
  three "no-op" lit:0 voids breaks L8's "void before every impact" at all three
  internal re-entries. P2-5 / P2-7 are explicitly "do not fix". P2-6 would
  require adding vocabulary inside a drop, which the keep list forbids.

v2.2 (revise_angst, 2026-08-21, against logs/gate/critic_angst.md): the ride
answers the bass with a shape LADDER held to the next note and the crack with
a SNAP (P0-1), every ladder is ONE round-trip gesture at the 2-frame step
(the 17th macro `stairs_rt`: no start jump, no snap back - P1-1), the bloom's
lead switches the shape, the reprise has its own ride, the beat-2 word is an
L size stab so both heads are seen un-crossing (P1-2), tall carriers of the
second halves sit at Y_HI (P1-3 b), drop 1's rows are the sparse 8 / 12 and
the line class's dashes so no row is shared with 2b (P1-4 a), every rung of
every family crosses a visible boundary and drop 2's crack snaps the fan to
two points / the wide fan (P1-4 b/c), the kill-2 scene is re-based under
MIRROR in the kill's own statement so both heads re-light on 123.768 (P0-2),
the 92.800 kill has its blackout and every hero its own ducked chase (P1-5),
the re-hits' colour is a 16-frame colour_snap (P2-6), the tape stop's ticks
hold to the next tick (P2-5), the angle sweep lands on the plus (P2-2), the
bodies carry L/R colour splits (P2-3), canon bars' cracks and rests go to L
(P2-4), and the validator prices the chop note at the bench's 90 BPM (P2-8).
The report: logs/gate/revise_angst_report.md.

INZO - Angst, authored FROM SCRATCH (author_angst, 2026-08-21) in the style the
user approved in the room on the Overthinker v2.2r show
(docs/shows/_build_inzo_overthinker.py is the reference implementation; the
helpers below are ported from it and re-priced for a 3-beat bar at 150.010 BPM:
bar 1.19992 s, beat 400 ms, sixteenth 100 ms, 12 sixteenths per bar).

THE USER'S DIRECTION FOR THIS SONG (normative, verbatim): "Angst should be very
chop and fast scanning heavy on the drops. Generally laser heavy. Generally move
the effects a bit lower down in the y range as well so it doesn't hit the ceiling
as much." The rules that follow, all enforced here:

  Y   - every FLAT statement (beam fans, lines, dot rows) sits at y 0.55-0.70 of
        the calibrated band (config CH14 8-32, 0 = down). The top 15 % of the
        band is spent only on hero moments and on TALL shapes that need the
        height for their extent cap (cap = y / 1.986 until the user re-measures
        the extent step: a round shape at the top is 0.50, at 0.62 it is 0.31).
        Blooms live at the top; fans live lower.
  CHOP - the bench verified the mid-scan CH4/CH5 switch at 1/16 @ 90 BPM
        (167 ms); the engine floor is 6 DMX frames = 150 ms. At 150 BPM a 16th
        is 100 ms, so every pattern chop here is an 8TH (200 ms) and sits >=
        150 ms from every other pattern instant on its unit. "Fast" comes from
        the DENSITY of distinct events across lanes (chop + gate + size + x +
        yflip + colour), never from sub-floor chops.
  SCAN - x sweeps and ladders at up to the measured 0.6 span/beat (0.6 of the
        scan field per 400 ms beat), wipe-throughs
        (one `both` ramp: the heads pass THROUGH each other under mirror),
        dot-field scans (the wheel's dot rows 8_dots..28_dots, the line class,
        flat), angle sweeps only inside the measured smooth band (0.375-1.5
        half-turns per SECOND), spin >= 0.15. Y is texture, not gesture.
  GATE - CH1 chops never closer than 150 ms on the wire (the validator's 3/4
        rule: a 16th gate at 150 BPM is 10 Hz); chops go on 8ths and the fast
        end of a roll is carried by size / x (T1 and T5 have no rate ceiling).
  BED  - movers 0.10 (MOVER_BED, proportional dips as in the OT builder),
        ceiling / triangle 0.25 HARD; strobe-class ceiling events exempt; the
        movers keep MOVING (pose auto + a program per section).
  PIN  - lasers arm on + dim 1.0 (never lower), authority exclusive, no registry
        cue names, no ceremony.drop, every name dry-renders; CH16 write-on is
        still refused and is not authored.

Every hit is authored to its TRANSCRIBED onset (docs/shows/inzo_angst_timeline.json
`lanes`: 894 onsets, 12-step bars). logs/gate/lanes_angst_report.md findings
applied: the tape-stop "silence" 112.968-116.568 carries a full-scale 16th
tick train accelerating 100 -> 41 ms into the restart slam, authored here as the
pre-slam build it is (size stairs + x jumps on every tick, gate chops on the
8ths, the fast end on size / x only); kick / snare / lead run ~15 ms EARLY
against the grid, so every impact is placed on the onset, not the slot; slot 10
of 12 is the off-beat, where the black stabs and pickups go.

KEEPERS from the v1 cue sheet, instants verbatim (everything around them is
re-authored): the tape-stop (112.968 black -> the triangle ALONE for the speech
114.974-116.123 -> black -> 116.568 slam), the one-bar void 76.971 -> 78.171,
the 133.180 early re-entry, the 175.860 filter re-open, the kill doublets
105.769 / 106.969 and 122.568 / 123.768 (and 92.800, 132.167 for L16).

Drops, ranked (L15): r1 DROP 1 39.773 (a BLOOM, no drum kit - the wub lane
carries it; withhold nothing, but the family is softer: THE DOTTED CIRCLES),
r2 DROP 2 MAIN 78.171 (+48 dB; the chop + scan drop: THE BEAM LADDER, six beam
fans chopped by density on the bass, the crack chopping the gate on alternating
heads, the unison beam row split in two, then the dot rows in 2b with the crack
chopping the dot count and the seg16 river), r3 RESTART 116.568 (the largest
step in the file; THE CROSSES: plus / x_cross / thin_plus chopped at 8ths = a
cross that rotates by shape, spun opposed at the top for the hero, the rotating
square (diamond / square / four_squares) under canon, hourglass and the vertex
dots on the crack, the two-colour fill).
Shape families are disjoint per drop; every bar 1 announces its family.

Builder -> expand -> precompute -> laws (READY) -> wire harness; run with
.venv\\Scripts\\python.exe. The JSON is the authority; this file is the audit.
"""
import json, os, sys

ROOT = r"C:\Users\gmhai\Downloads\files"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from dmx.laser import worst_dev_size_cap          # the measured extent rule
from dmx.laser_authored import extent_family      # the shape FAMILY behind a class
from config import LASER_PATTERN_TAGS             # the bench tags
OUT = os.path.join(ROOT, "docs", "shows", "inzo_angst.timecode.json")
PLAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_build_inzo_angst_plan.json")

# ── the grid (annex bpm block, verbatim) ─────────────────────────────
DB0 = 0.176
RELIGHT = 184.412       # 179.612 (annex speech_end) + 4.800: the gradient returns
                        # out of the v2.3 hole. It is the final_line / outro boundary.
BAR = 1.19992
BPB = 3
BEAT = BAR / BPB                      # 0.39997 s
B16 = BAR / 12.0                      # 0.09999 s - the sixteenth
STEPS = 12

# ── the floors ───────────────────────────────────────────────────────
GATE_MS = 75                          # the measured gate floor (3 frames)
BLACK_FRAMES = 3
# the validator's 3/4 rule: two CH1 events closer than 1.5 x a 16th (150 ms)
# are a 10 Hz gate. Everything that touches CH1 (chops, black stabs, bursts,
# solos) keeps this much clear of every other CH1 instant, both units.
GATE_GAP = 0.160
# the CHOP floor: the bench's chop_min_note ('1/16') was verified at 90 BPM =
# 166.7 ms, i.e. 6 whole frames = 150 ms. At 150 BPM a 16th is 100 ms (4
# frames) - under the floor - so the note is priced in FRAMES, not in beats:
# every pattern instant on a unit sits >= CHOP_MIN_S from the next.
_CHOP_NOTE = str(LASER_PATTERN_TAGS.get("chop_min_note", "1/16"))
CHOP_MIN_S = 0.150
CHOP_MIN_MS = 150.0
CHOP_MS = 200.0                       # every chop is an 8th: the smallest note over the floor

# ── the wheel ────────────────────────────────────────────────────────
_BENCH = json.load(open(os.path.join(ROOT, "dmx", "laser_bench.json"), encoding="utf-8"))
PCLASS = {k: extent_family(v["extent_class"])
          for k, v in _BENCH["patterns"].items() if v.get("verified")}
TALL = {k for k, v in _BENCH["patterns"].items() if v.get("verified") and v.get("extent_class") == "tall"}


def pclass(name):
    if name not in PCLASS:
        raise SystemExit("pattern %r is not a verified wheel entry" % name)
    return PCLASS[name]


def tall(name):
    return name in TALL


# ── Y: the user's direction ──────────────────────────────────────────
Y_FLAT = 0.62          # every flat statement (fans, lines, dot rows) lives here
Y_LOW = 0.55           # the floor of the flat band (speech lines, the trench)
Y_MID = 0.70           # the top of the flat band (the slam fans)
Y_TOP = 1.0            # hero moments and TALL shapes only (the cap is 0.50 there)
Y_HI = 0.84            # a tall carrier one step under the top (cap 0.42)


def flat_cap(y):
    """The size a TALL shape may carry at height y (engine: y / 1.986)."""
    return worst_dev_size_cap(float(y), 1.0)


def cap_size(y=Y_TOP):
    c = flat_cap(y)
    v = int(c * 100.0) / 100.0
    return v if v <= c + 1e-9 else v - 0.01


def tb(bar, b16=0.0):
    return round(DB0 + bar * BAR + b16 * B16, 4)


def bar_of(t):
    return int((t - DB0) / BAR)


CUES = []
BARS = {}


def plan(bar, **kw):
    row = BARS.setdefault(bar, {})
    for k, v in kw.items():
        if k in row and row[k] and v:
            row[k] = row[k] + " · " + v
        else:
            row[k] = v


# ── the mover bed level (user: movers 10 %) ──────────────────────────
# Every mover level in this file is WRITTEN against the 0.25 bed and scaled
# here, at the one place a cue is emitted, so dips and swells keep their
# PROPORTIONS. The header's bed.level stays 0.25 = the L12 ceiling for all
# three wash surfaces; ceiling / triangle rest at 0.25.
MOVER_BED = 0.10
MOVER_SCALE = MOVER_BED / 0.25

# ── v2.3 DYNAMIC RANGE: the movers inside a DROP (user, 2026-08-22) ──
# "For drops or laser dominated scenes, the movers need to be less
#  distracting or even off fully... A mix of fully off and ~4 %
#  silhouette maybe with gobos/prisms."
# So every drop SECTION declares its own regime and consecutive drops never
# read the same:
#   OFF        - no mover dim is authored at all inside the window; the level
#                carried in (0.0, from the void / the previous OFF) stands, so
#                the heads keep MOVING behind a closed dimmer and no dead
#                restatement reaches the wire.
#   SILHOUETTE - every authored mover level in the window is scaled by
#                MOVER_SIL / MOVER_BED, so the bed's dips keep their
#                proportions at 4 % (byte 10 rests, byte 2 dips) and the pass
#                carries a GOBO or PRISM program. `prism_rake` calls
#                h.set_prism(True, rotate=0.3) on every front head;
#                `scatter_chase` walks _GOBO_RING (open/dots/lines/break/star).
#                The mid-head clamps are STRUCTURAL - MidMovingHead.set_gobo
#                clamps at GOBO_MAX 127 and set_prism inverts the rotation band
#                (byte = 255 - rotate*127), both re-clamped in finalize() - so a
#                show cannot command a mid head into a banned band through a
#                program. Nothing new is authored per channel; the programs are
#                the handle.
MOVER_SIL = 0.04
DROP_MOVERS = [
    # (t0, t1, drop section, level, the gobo/prism program on the silhouette)
    (tb(33), tb(41), "drop1", MOVER_SIL, "prism_rake"),
    (tb(41), tb(49), "drop1_body", 0.0, None),
    (tb(65), tb(73), "drop2", MOVER_SIL, "prism_rake"),
    (tb(73), 96.960, "drop2_body", 0.0, None),
    (96.960, tb(94), "drop2b", MOVER_SIL, "prism_rake"),
    (tb(97), tb(105), "restart", 0.0, None),
    (tb(105), 134.400, "reprise", MOVER_SIL, "gobo_scatter"),
]


def drop_mover_regime(t):
    for a, b, name, lvl, prog in DROP_MOVERS:
        if a - 1e-6 <= t < b - 1e-6:
            return (name, lvl, prog)
    return None


def _scale_mover_dims(track, action, params, scale=None):
    scale = MOVER_SCALE if scale is None else scale
    if track != "movers" or scale == 1.0:
        return params
    if action == "dim" and "level" in params:
        params = dict(params); params["level"] = round(float(params["level"]) * scale, 4)
    elif action == "step" and params.get("dim") == "dim" and "value" in params:
        params = dict(params); params["value"] = round(float(params["value"]) * scale, 4)
    elif action == "pattern" and isinstance(params.get("lanes"), dict) and "dim" in params["lanes"]:
        lanes = dict(params["lanes"]); d = dict(lanes["dim"])
        for k in ("base", "hit"):
            if k in d:
                d[k] = round(float(d[k]) * scale, 4)
        lanes["dim"] = d; params = dict(params); params["lanes"] = lanes
        if "vary" in params:
            vary = json.loads(json.dumps(params["vary"]))
            for vk, vv in vary.items():
                if isinstance(vv, dict) and "lanes" in vv and "dim" in vv["lanes"]:
                    for k in ("base", "hit"):
                        if k in vv["lanes"]["dim"]:
                            vv["lanes"]["dim"][k] = round(float(vv["lanes"]["dim"][k]) * scale, 4)
            params["vary"] = vary
    return params


def _touches_mover_dim(action, params):
    return ((action == "dim" and "level" in params)
            or (action == "step" and params.get("dim") == "dim")
            or (action == "pattern" and isinstance(params.get("lanes"), dict)
                and "dim" in params["lanes"]))


def cue(at, label, track, action, params=None, **extra):
    params = params or {}
    if track == "movers" and _touches_mover_dim(action, params):
        reg = drop_mover_regime(tcue({"at": at}))
        if reg is not None:
            if reg[1] <= 0.0:
                return None                     # OFF: nothing is authored at all
            params = _scale_mover_dims(track, action, params, MOVER_SIL / 0.25)
        else:
            params = _scale_mover_dims(track, action, params)
    else:
        params = _scale_mover_dims(track, action, params)
    c = {"at": at, "label": label, "track": track, "action": action, "params": params}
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


# ── the statement in force ───────────────────────────────────────────
XBASE, PBASE, SBASE, YBASE = [], [], [], []


def base_of(rows, t, default):
    best = default
    for t0, v in rows:
        if t0 <= t + 1e-6:
            best = v
    return best


def base_pattern(t):
    return base_of(PBASE, t, "fan")


def base_x(t):
    best = (0.30, "mirror")
    for t0, x, sym in XBASE:
        if t0 <= t + 1e-6:
            best = (x, sym)
    return best


def base_size(t):
    return base_of(SBASE, t, 0.5)


def base_y(t):
    return base_of(YBASE, t, Y_FLAT)


def check_tall(t, pat, size, y, what):
    """A tall shape never carries light below the floor the user marked:
    size <= worst_dev_size_cap(y, 1.0) whenever the shape is not a flat fan /
    line / dot row (the engine prices it the same way; L14 reads 0)."""
    if tall(pat) and float(size) > flat_cap(y) + 0.005:
        raise SystemExit("TALL: %s at %.3f puts %s at size %.2f, y %.2f - the cap there is %.2f (author it higher or smaller)"
                         % (what, t, pat, size, y, flat_cap(y)))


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
    if p.get("unit", "both") == "both" and ("pattern" in p or "size" in p or "y" in p):
        check_tall(t, base_pattern(t), base_size(t), base_y(t), "statement %r" % label[:60])
    return c


def pat_instants(t0, t1):
    out = []
    for c in CUES:
        if c["track"] != "lasers" or c["action"] != "step" or c["params"].get("dim") != "pattern":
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
        elif c["action"] == "gesture" and c["params"].get("kind") in ("white_hit", "rehit"):
            t1 = t0 + (0.200 if c["params"].get("kind") == "rehit" else 0.100)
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
        elif c["action"] == "gesture" and c["params"].get("kind") in ("white_hit", "rehit"):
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
        check_tall(t, base_pattern(t), float(value), base_y(t), "size step %r" % label[:50])
    return c


def pchop(at, label, shape, dur_ms=CHOP_MS, unit="both", onsets=None, required=True):
    """T7 PATTERN CHOP on an 8th: the shape switches on the note and returns.
    Same extent class as the statement in force, never the statement's own
    shape, >= CHOP_MIN_S from every other pattern instant. A chop to a TALL
    shape on a carrier wider than the cap carries a companion size stab to the
    cap for exactly its frames (the snap reads as a contraction)."""
    t = tcue({"at": at})
    cur = base_pattern(t)
    if pclass(shape) != pclass(cur):
        raise SystemExit("pattern chop %s -> %s at %.3f crosses extent classes (%s -> %s)" % (cur, shape, t, pclass(cur), pclass(shape)))
    if shape == cur:
        raise SystemExit("pattern chop to %s at %.3f is the statement's own shape" % (shape, t))
    dur_ms = float(dur_ms)
    if dur_ms < CHOP_MIN_MS - 1.0:
        if required:
            raise SystemExit("chop floor: chop to %s at %.3f holds %.0f ms (< %.0f)" % (shape, t, dur_ms, CHOP_MIN_MS))
        return None
    if not pat_clear(t, dur_ms / 1000.0, pat_instants(t - 2.0, t + 2.0)):
        if required:
            raise SystemExit("chop floor: chop to %s at %.3f (%.0f ms) sits inside %.0f ms of another pattern instant (%s)" % (shape, t, dur_ms, CHOP_MIN_MS, pat_instants(t - 0.5, t + 0.5)))
        return None
    companion = None
    if tall(shape) and base_size(t) > flat_cap(base_y(t)) + 0.005:
        cap = cap_size(base_y(t))
        run = size_running(t)
        if run is not None:
            c0, t0, t1 = run
            if c0["action"] != "step" or t - t0 - 0.006 < 0.050:
                if required:
                    raise SystemExit("chop to %s at %.3f needs a companion size stab but a size excursion from %.3f is live" % (shape, t, t0))
                return None
            c0["params"]["dur_ms"] = round((t - t0 - 0.006) * 1000.0, 1)
            fr = int((t - t0 - 0.006) / 0.025)
            c0["params"]["env"] = [0, 1, max(1, fr - 1)]
        nxt = min([x for x in size_instants(t, t + 1.0) if x > t + 1e-6] or [t + 10.0])
        dur_ms = min(dur_ms, round((nxt - t - 0.006) * 1000.0, 1))
        if dur_ms < CHOP_MIN_MS - 1.0:
            if required:
                raise SystemExit("chop to %s at %.3f cannot carry its companion size stab for %.0f ms (next size instant %.3f)" % (shape, t, CHOP_MIN_MS, nxt))
            return None
        frames = max(3, int(dur_ms / 25.0))
        companion = (cap, [0, 1, frames - 1])
    c = cue(at, label, "lasers", "step", {"dim": "pattern", "value": shape, "dur_ms": dur_ms, "unit": unit})
    if onsets:
        c["params"]["onsets"] = onsets
    if companion is not None:
        lstep(at, "companion: %s is a TALL shape - the aperture drops to the cap %.2f for the chop's %d frames (carrier %.2f at y %.2f)"
              % (shape, companion[0], int(dur_ms / 25.0), base_size(t), base_y(t)), "size", companion[0], dur_ms, unit=unit, env=companion[1], onsets=onsets)
    return c


def yflip_cut(at, label, value=1, dur_ms=400, unit="both", onsets=None):
    return lstep(at, label, "yflip", value, dur_ms, unit=unit, onsets=onsets)


GEST = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "_gestures.json"), encoding="utf-8"))["gestures"]


def gesture_ops_check(t, kind):
    spec = GEST.get(kind) or {}
    sym = base_x(t)[1]
    for op in spec.get("ops", []):
        if op.get("dim") in ("x", "angle") and op.get("unit") in ("L", "R") and sym != "unison":
            raise SystemExit("P0-1: gesture %s at %.3f has a per-unit %s op under symmetry %s" % (kind, t, op.get("dim"), sym))


SWEEPS = []                         # (t0, t1) of every x sweep gesture authored (wipes, splits, stairs, un-crosses)


def gesture(at, label, kind, **p):
    p = dict(p)
    p["kind"] = kind
    t = tcue({"at": at})
    gesture_ops_check(t, kind)
    c = cue(at, label, "lasers", "gesture", p)
    if kind in ("wipe_through", "split", "stairs", "stairs_rt", "uncross"):
        t1_ = t + float(p.get("beats", 1.0)) * BEAT
        for a, b_ in SWEEPS:
            if a < t1_ - 1e-6 and t < b_ - 1e-6:
                raise SystemExit("sweep %s at %.3f-%.3f overlaps a sweep at %.3f-%.3f (one excursion per dimension)" % (kind, t, t1_, a, b_))
        SWEEPS.append((t, t1_))
    return c


def x_spans(t0=0.0, t1=1e9, margin=0.02):
    """Every x sweep authored so far inside [t0, t1], padded: the ride's
    x punches / walks and the lead punches keep out of them (L5: one
    excursion per dimension)."""
    return [(a - margin, b + margin) for a, b in SWEEPS if b >= t0 - 0.5 and a <= t1 + 0.5]


def tall_spans(t0, t1):
    out = []
    ts = sorted({t0} | {t for t, _ in PBASE if t0 < t < t1} | {t for t, _ in YBASE if t0 < t < t1})
    for k, a in enumerate(ts):
        b = ts[k + 1] if k + 1 < len(ts) else t1
        pat = base_pattern(a)
        if tall(pat):
            out.append((a, b, pat, base_y(a)))
    return out


def size_stab(at, label, value, dur_ms=200, env=None, onsets=None):
    return lstep(at, label, "size", value, dur_ms, env=env or [0, 2, 6], onsets=onsets)


def hand_stabs(bar, items, why):
    """Bar-1 aperture ticks ON the transcribed onsets: [(slot, lane, size)]."""
    ts = sorted((on(lane, bar, slot), lane, slot, sz) for slot, lane, sz in items)
    later = size_instants(tb(bar), tb(bar + 1))
    for k, (t, lane, slot, sz) in enumerate(ts):
        nxt = min([x for x in ([q[0] for q in ts[k + 1:]] + [x for x in later if x > t + 1e-6])] or [t + 0.150])
        dur = max(0.050, min(0.150, nxt - t - 0.006))
        frames = max(2, int(dur / 0.025))
        env = [0, 1, frames - 1] if frames < 6 else [0, 1, 5]
        size_stab(T(t), "tick bar %d slot %.2f: %s -> aperture stab %.2f (%s)" % (bar, slot, lane, sz, why), sz, round(dur * 1000.0, 1), env, onsets=lane)


def chop(at, label, unit="both", ms=GATE_MS, onsets=None):
    p = {"dim": "gate", "value": "chop", "dur_ms": ms, "unit": unit}
    if onsets:
        p["onsets"] = onsets
    return cue(at, label, "lasers", "step", p)


def pattern(at, label, track, len_bars, repeat, lanes, grid=STEPS, vary=None):
    p = {"len_bars": len_bars, "repeat": repeat, "grid": grid, "lanes": lanes}
    if vary:
        p["vary"] = vary
    c = cue(at, label, track, "pattern", p)
    if track == "lasers" and "size" in lanes:
        t0 = tcue(c)
        t1 = t0 + float(len_bars) * float(repeat) * BAR
        peak = max(float(lanes["size"].get("base", 0.0)), float(lanes["size"].get("hit", 0.0)))
        for a, b, pat, y in tall_spans(t0, t1):
            check_tall(a, pat, peak, y, "size lane %r (window %.2f-%.2f)" % (label[:40], a, b))
    return c


def wipe(at, label, beats=1.01, span=0.6):
    """G1 WIPE-THROUGH: one `both` ramp +span from the statement's x; under
    mirror L -> house right while R -> house left, THROUGH each other."""
    t = tcue({"at": at})
    x0, sym = base_x(t)
    if sym == "unison":
        raise SystemExit("wipe at %.3f under unison - use split()" % t)
    if sym == "crossed":
        raise SystemExit("wipe at %.3f under crossed folds to max/min and bounces" % t)
    if span / beats > 0.6 + 1e-9:
        raise SystemExit("wipe at %.3f: %.2f span over %.2f beat is over the measured 0.6 span/beat" % (t, span, beats))
    if x0 + span > 1.0 + 1e-9:
        raise SystemExit("wipe at %.3f: x %.2f + span %.2f leaves the scan field" % (t, x0, span))
    return gesture(at, label, "wipe_through", beats=beats, span=span)


def split(at, label, beats=1.0, span=0.4):
    t = tcue({"at": at})
    x0, sym = base_x(t)
    if sym != "unison":
        raise SystemExit("split at %.3f is unison-only (symmetry %s)" % (t, sym))
    if span / beats > 0.6 + 1e-9:
        raise SystemExit("split at %.3f over the measured 0.6 span/beat" % t)
    return gesture(at, label, "split", beats=beats, span=span)


STEP_S = 0.0505                      # the ladder's step: 50.5 ms = two DMX frames (+0.5 ms so no step rounds under the floor)


def ladder_steps(beats):
    """Steps for a ladder of `beats` at the 2-frame step (revise_angst
    P0-1 / P1-1): the walker reads a CH13 run as a SCAN only when its steps
    are <= 2 frames apart, and the whiptest's 0.6 span/beat was measured
    as a staircase - so every ladder here steps every 50.5 ms (8 over 1.01
    beat, 6 over 0.76, 10 over 1.26), never 57-96 ms."""
    return max(2, int(beats * BEAT / STEP_S + 0.02))   # +0.02: 2.02 beats / 50.5 ms is 15.9988 in floating point - it IS 16 steps


def stairs(at, label, beats, frm, to, steps=None):
    if abs(to - frm) / beats > 0.6 + 1e-9:
        raise SystemExit("stairs at %.3f: %.2f span over %.2f beat is over 0.6 span/beat" % (tcue({"at": at}), abs(to - frm), beats))
    cap = ladder_steps(beats)
    steps = cap if steps is None else min(int(steps), cap)   # every step >= 2 frames (50 ms)
    if steps < 2:
        raise SystemExit("stairs at %.3f: %.2f beat is too short for two steps" % (tcue({"at": at}), beats))
    return gesture(at, label, "stairs", beats=beats, steps=steps, **{"from": frm, "to": to})


def chain(at, label, legs):
    """A multi-leg x sweep: [(beats, to), ...] from the statement's own x,
    every leg starting ON the instant the last one's final step ends (to
    the file's 0.1 ms: no base can show between legs - the v2.0 3-beat
    sweeps started their legs 1.5-3 ms after the previous one ended and
    the 40 Hz wire found the seam, one frame of base at bar 43 and at bar
    25; the overlap law forbids going the other way), ending
    on the statement's x when the last `to` is it. Every leg at the
    2-frame step."""
    t = tcue({"at": at})
    x0, sym = base_x(t)
    frm = x0
    for k, (beats, to) in enumerate(legs):
        stairs(T(t), "%s - leg %d: %.2f -> %.2f over %.2f beat" % (label, k + 1, frm, to, beats), beats, round(frm, 3), round(to, 3))
        if k:
            CUES[-1]["_auto"] = True
        t = round(t + beats * BEAT + 0.00005, 4)   # the next leg starts AT this leg's end (rounded UP to the file's 0.1 ms: never an overlap)
        frm = to
    return t


def stairs_rt(at, label, span, beats=1.0, steps=None, to=None, out=None):
    """A ROUND-TRIP ladder (revise_angst P1-1 c / P0-1 c): ONE `stairs_rt`
    gesture (the 17th macro in _gestures.json: an x ramp_return) - the
    pair starts AT the statement's x, walks `span` out over `beats`, and
    walks BACK over the same beats to the statement's x, so neither its
    first step nor its last is a lit jump, and there is no frame of base
    between an out and a back (v2.1 wrote it as two `stairs` gestures: two
    events, a 1.5 ms seam). One gesture = ONE event (RL-BRIEF 5.1) and one
    excursion. Every step is 50.5 ms = two DMX frames (16 over 2.02
    beats), the whiptest's smooth staircase, which the wire walker reads
    as one continuous scan. Under mirror a positive span converges the
    pair through centre and back; under crossed it closes the X and
    re-opens it; under unison it pans; under canon R replays it late."""
    t = tcue({"at": at})
    x0, sym = base_x(t)
    if to is None:
        to = x0 + span
    if not (0.0 <= to <= 1.0):
        raise SystemExit("stairs_rt at %.3f: x %.2f -> %.2f leaves the field" % (t, x0, to))
    total = 2.02 * beats
    if steps is None:
        steps = max(4, 2 * (ladder_steps(total) // 2))       # even: the apex holds two steps
    if abs(to - x0) / beats > 0.6 + 1e-9:
        raise SystemExit("stairs_rt at %.3f: %.2f span over %.2f beat is over 0.6 span/beat" % (t, abs(to - x0), beats))
    apex = x0 + (to - x0) * (steps - 1.0) / (steps - 2.0)   # ramp_return's apex is f = (n-2)/(n-1): scale so the pair REACHES `to`
    apex = min(1.0, max(0.0, apex))
    gesture(at, label + " - ROUND TRIP %.2f -> %.2f -> %.2f over %.2f beats (%d steps of %.1f ms, one gesture: no start jump, no snap back)"
            % (x0, to, x0, total, steps, total * BEAT * 1000.0 / steps), "stairs_rt", beats=round(total, 4), steps=int(steps), **{"from": round(x0, 3), "to": round(apex, 3)})
    return t + total * BEAT


def radar(at, label, span=0.6, beats=1.01, rebase=None):
    """THE DOT-FIELD SCAN: the row pans at the measured 0.6 span/beat (one
    both-ramp from the statement's x), and a 3-frame black stab at the
    ramp's end hides the snap back - a radar sweep, one gesture. `span` may
    be negative (a right-to-left pan from a row re-based at house right);
    `rebase` = an x the statement moves to INSIDE the black (hidden), so
    the next radar can pan the other way (revise_angst P1-4 a: vary the
    radar)."""
    if beats < 1.01:
        raise SystemExit("radar: an 8-step ramp under 1.01 beats is under the 2-frame floor at 150 BPM")
    if abs(span) / beats > 0.6 + 1e-9:
        raise SystemExit("radar at %.3f over the measured 0.6 span/beat" % tcue({"at": at}))
    t = tcue({"at": at})
    x0, sym = base_x(t)
    if x0 + span > 1.0 + 1e-9 or x0 + span < -1e-9:
        raise SystemExit("radar at %.3f: x %.2f + %.2f leaves the field" % (t, x0, span))
    g = gesture(at, label, "wipe_through", beats=beats, span=span)
    black(T(t + beats * BEAT - 0.03), "... black stab (3 frames) hides the sweep's snap back")
    CUES[-1]["_auto"] = True
    if rebase is not None:
        state(T(t + beats * BEAT - 0.005), "... and inside the black the row re-bases at x %.2f (hidden) so the next radar pans the other way" % rebase, unit="both", x=rebase)
    return g


def uncross(at, label, beats=1.01, span=0.40, land_label=None):
    t = tcue({"at": at})
    if span / beats > 0.6 + 1e-9:
        raise SystemExit("uncross at %.3f over the measured 0.6 span/beat" % t)
    if base_x(t) != (0.75, "mirror"):
        state(at, "UN-CROSS leaves CROSSED at t0: MIRROR x 0.75 (L 0.75 / R 0.25 - the same bytes as the held X)",
              unit="both", symmetry="mirror", x=0.75)
    g = gesture(at, label, "uncross", beats=beats, span=span)
    state(T(t + beats * BEAT), land_label or "the un-cross lands: MIRROR x %.2f (the ramp's end, no jump)" % (0.75 - span),
          unit="both", x=round(0.75 - span, 3))
    return g


def angle_sweep(at, label, to, bars):
    """G10 ANGLE SWEEP inside the measured smooth band: 0.375-1.5 half-turns
    per second (the ladder's 1.0-4.0 half-turns/bar @ 90 BPM). The statement
    in force must already be sized to worst_dev_size_cap(y, worst dev)."""
    t = tcue({"at": at})
    a0 = 0.0
    rate = abs(float(to) - a0) / (bars * BAR)
    if not (0.375 - 1e-9 <= rate <= 1.5 + 1e-9):
        raise SystemExit("angle sweep at %.3f: %.2f half-turns/s is outside the smooth band 0.375-1.5" % (t, rate))
    dev = 1.0 if abs(to) >= 0.5 else abs(to) * 2.0
    cap = worst_dev_size_cap(base_y(t), dev)
    if base_size(t) > cap + 0.005:
        raise SystemExit("angle sweep at %.3f: statement size %.2f over the worst-dev cap %.2f at y %.2f" % (t, base_size(t), cap, base_y(t)))
    return gesture(at, label, "angle_sweep", to=to, bars=bars)


def onset_lane(at, label, track, len_bars, lane_src, lanes):
    return pattern(at, label, track, len_bars, 1, lanes, grid={"onsets": lane_src, "quantize": 32})


def bars_str(*rows):
    for r in rows:
        assert len(r) == STEPS, (len(r), r)
    return list(rows)


def dim_state(at, surf, level, label):
    return cue(at, label, surf, "dim", {"level": level})


def drop_movers_off(t, name):
    """v2.3 DYNAMIC RANGE: the ONE mover dim authored inside an OFF drop.
    The regime in `cue()` suppresses every other mover level in the window,
    so this is written RAW - and it is a real byte move, not a restatement:
    it closes the previous drop's 4 % silhouette (byte 10) to 0. Authored ONE
    DMX FRAME before the section line so the level is already 0 when L17 reads
    "the level in force at t0" - a chase's return step landing ON the line would
    otherwise be the one the row prices."""
    CUES.append({"at": T(t - 0.025), "track": "movers", "action": "dim", "params": {"level": 0.0},
                 "label": "DYNAMIC RANGE %s: movers FULLY OFF for the whole section (dim 0.0, the user's 'even off fully') - "
                          "the heads keep MOVING behind a closed dimmer, so the lasers own the room and the next drop's "
                          "silhouette walks in already in motion" % name})


def accent(at, label, moment, surfaces, dur_ms, white=True):
    return cue(at, label, "accent", "hit", {"moment": moment, "surfaces": surfaces, "white": white, "dur_ms": dur_ms})


def burst(at, label, hz=6.0, ms=250):
    return gesture(at, label, "strobe_burst", hz=hz, ms=ms)


def black(at, label, frames=BLACK_FRAMES):
    return gesture(at, label, "black_stab", frames=frames)


# ══════════════════════════════════════════════════════════════════════
# THE TRANSCRIPTION + THE RIDE ENGINE
# ══════════════════════════════════════════════════════════════════════
TL = json.load(open(os.path.join(ROOT, "docs", "shows", "inzo_angst_timeline.json"), encoding="utf-8"))
DET = TL["lanes"]["detail"]
TOL = BEAT / 8.0                      # +-1/32 = 50 ms


def onsets(lane, t0, t1):
    ts, lv = DET[lane]["t"], DET[lane]["lvl"]
    return [(float(t), float(l)) for t, l in zip(ts, lv) if t0 - 1e-6 <= t < t1 - 1e-6]


def on(lane, bar, slot, tol=0.095):
    want = tb(bar, slot)
    best = min(DET[lane]["t"], key=lambda t: abs(t - want))
    if abs(best - want) > tol:
        raise SystemExit("no %s onset near bar %d slot %.2f (%.3f); nearest %.3f" % (lane, bar, slot, want, best))
    return round(float(best), 4)


def in_any(t, spans):
    return any(a - 1e-6 <= t < b + 1e-6 for a, b in spans)


def clusters(t0, t1, win=0.050, exclude=()):
    """Greedy clusters of every kick/snare/wub onset in [t0, t1): one laser
    event per cluster, placed ON the bass note when every member is inside
    +-1/32 of it, else on the latest member. win = the 1/32 at 150 BPM."""
    ons = []
    for lane in ("kick", "snare", "wub"):
        ons += [(t, lane, lv) for t, lv in onsets(lane, t0, t1) if not in_any(t, exclude)]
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
        lanes = {m[1] for m in mem}
        for m in mem:
            if m[1] == "wub" and all(abs(q[0] - m[0]) <= TOL - 0.002 for q in mem):
                te, at_lane = m[0], "wub"
                break
        out.append({"t": round(te, 4), "lanes": lanes, "n": len(mem), "at_lane": at_lane,
                    "members": [m[0] for m in mem],
                    "lvl": max(m[2] for m in mem),
                    "wub": max([m[2] for m in mem if m[1] == "wub"] or [0.0]),
                    "kick": max([m[2] for m in mem if m[1] == "kick"] or [0.0]),
                    "snare": max([m[2] for m in mem if m[1] == "snare"] or [0.0])})
        i = j
    return out


def gate_instants(t0, t1):
    """(t, unit) of every authored CH1 instant so far inside [t0, t1]: black
    stabs, bursts (both units), solos (the other unit) and step chops."""
    out = []
    for c in CUES:
        if c["track"] != "lasers":
            continue
        if c["action"] == "gesture" and c["params"].get("kind") in ("black_stab", "strobe_burst"):
            u = "both"
        elif c["action"] == "gesture" and c["params"].get("kind") == "solo":
            u = "R" if c["params"].get("unit", "L") == "L" else "L"
            out.append((tcue(c) + float(c["params"].get("beats", 1.0)) * BEAT, u, "end"))
        elif c["action"] == "step" and c["params"].get("dim") == "gate":
            u = str(c["params"].get("unit", "both"))
        else:
            continue
        t = tcue(c)
        if t0 - 0.6 <= t <= t1 + 0.6:
            out.append((t, u))
            if c["action"] == "gesture" and c["params"].get("kind") == "strobe_burst":
                out.append((t + float(c["params"].get("ms", 250)) / 1000.0, u))
    return out


def gate_crowded(t, unit, gates):
    """The validator's 3/4 gate rule is unit-agnostic: ANY two CH1 instants
    closer than 150 ms are a 10 Hz gate. So is the real server's gate_pulse
    (100 ms wall clock per unit). Both units, GATE_GAP."""
    for row in gates:
        g = row[0]
        if len(row) > 2:                      # a solo's END: a chop inside the dark has no byte to move
            if g - 0.21 - 0.01 <= t <= g + 0.03:
                return True
            continue
        if abs(g - t) < GATE_GAP:
            return True
    return False


def laser_instants(t0, t1, skip_kinds=(), skip_dims=()):
    """Every hand-authored laser instant in [t0, t1] that ANSWERS a note: a
    cluster within +-1/32 of one needs no tick. The BACK half of a round
    trip and a snap-hiding black stab are not answers (`_auto`); a ride may
    also declare gesture kinds / step dims that do not answer (a sweep is a
    beat of motion, a colour stab is a hue - the note may still take a rung)."""
    out = []
    for c in CUES:
        if c["track"] != "lasers" or c["action"] in ("arm", "dim", "cue", "pattern", "state"):
            continue
        if c["action"] == "gesture" and c["params"].get("kind") in ("canon", "freeze"):
            continue
        if c["action"] == "gesture" and c["params"].get("kind") in skip_kinds:
            continue
        if c["action"] == "step" and c["params"].get("dim") in skip_dims:
            continue
        if c.get("_auto"):
            continue
        t = tcue(c)
        if t0 - 0.2 <= t <= t1 + 0.2:
            out.append(t)
    return sorted(out)


def emit_ride(name, t0, t1, sizes, x_busy=(), quiet_kick=0.0, quiet_wub=0.0, gate_start=0, win=0.050,
              budget=None, dark_spans=(), snare_cycle="c", merge_ms=0.0, gate_busy=(), punch=(0.18, -0.18, 0.22, -0.15),
              shapes=None, wub_cycle="s", pat_busy=(), size_override=(), chop_ms=CHOP_MS, cap_per_bar=9, x_lo=0.05, x_hi=0.47,
              quiet_snare=0.0, size_fallback=False, ladder=False, walk=None, canon_spans=(), max_hold=None, answered_tol=None,
              lead_rungs=0.0, lead_keep=0.060, sweep_answers=True, colour_answers=True):
    """The TICK layer of one ride, derived from the transcription (ported
    from the Overthinker builder, re-priced for the 3-beat bar):
    wub -> aperture stab (level = the note's loudness) OR, on the notes
           `wub_cycle` spells 'p', a PATTERN CHOP to one of the drop's wub
           shapes - alternating, never the carrier, one class. With
           `ladder=True` (revise_angst P0-1 a) the chop is a RUNG: the
           shape switches on the note and HOLDS TO THE NEXT NOTE (the next
           cluster >= 150 ms away, a lead note, or at most `max_hold`),
           where the next rung replaces it in ONE switch, or the carrier
           returns ('s' in the cycle = the carrier's own turn: the hold
           ends on that note and the note is a stab). Build B's idiom
           ("the crack changes the picture, the next crack takes it back"),
           which is why v2.0's build out-chopped its drop;
    snare without a wub -> gate chop on alternating heads ('c'), an x punch
           ('x'), or a SHAPE SNAP to the drop's snare shape ('p') - under
           `ladder` the snap holds to the next note too (P0-1 b);
    a kick alone -> x punch >= 0.15 off the statement in force - or, with
           `walk` (P0-1 c), an x STEP along the walk's offsets that HOLDS
           to the next cluster (capped at a beat): the pair walks on every
           note instead of punching for 80 ms.
    `canon_spans`: inside a canon window the crack's gate chops go to L
    (P2-4: an R-addressed chop under canon lands an 8th late).
    `lead_rungs` (revise_angst P0-1, the bloom): a LEAD note over this
    level that no kick / snare / wub cluster sits within `lead_keep` of is
    a cluster of its own, answered by a RUNG from the shapes' "lead" list
    (else the "wub" list) - the melody switches the shape where the music
    has no kit to chop on; declared `lead`. A rung never repeats the shape
    the wire is already showing (the previous rung's, while it is live).
    `sweep_answers=False`: an x SWEEP gesture (stairs / wipe / split /
    un-cross / angle sweep) starting on a note does not count as the
    note's answer - the sweep is a beat-long motion, not a hit, and the
    note may still take a rung or a stab on another dimension.
    Every tick DECLARES the lane it answers. A cluster the gesture layer
    already answers needs no tick. `budget`: when the ride is over its
    share of the L4 cap (9 laser/bar in 3/4), quiet single notes go first,
    per bar, only from bars over `cap_per_bar`, never a loud note, never a
    hole > 0.50 s, never two neighbours."""
    if max_hold is None:
        max_hold = BAR
    x_busy = list(x_busy) + x_spans(t0, t1)         # every sweep authored so far is x-busy (L5)
    skip_k = () if sweep_answers else ("stairs", "stairs_rt", "wipe_through", "split", "uncross", "angle_sweep")
    if not colour_answers:
        skip_k = tuple(skip_k) + ("color_snap",)
    answered = laser_instants(t0, t1, skip_kinds=skip_k, skip_dims=() if colour_answers else ("color",))
    cl = [c for c in clusters(t0, t1, win, exclude=dark_spans)
          if not (c["lanes"] == {"kick"} and c["kick"] < quiet_kick)
          and not (c["lanes"] == {"wub"} and c["wub"] < quiet_wub)
          and not (c["lanes"] == {"snare"} and c["snare"] < quiet_snare)]
    if lead_rungs > 0.0:
        kit = [m for c in clusters(t0, t1, win) for m in c["members"]]
        for lt, lv in onsets("lead", t0, t1):
            if lv < lead_rungs or in_any(lt, dark_spans) or any(abs(lt - m) < lead_keep for m in kit):
                continue
            cl.append({"t": round(lt, 4), "lanes": {"lead"}, "n": 1, "at_lane": "lead", "members": [lt],
                       "lvl": lv, "wub": 0.0, "kick": 0.0, "snare": 0.0, "lead": lv})
        cl.sort(key=lambda c: c["t"])
    n_all = len(cl)
    atol = TOL if answered_tol is None else float(answered_tol)
    cl = [c for c in cl if not all(any(abs(m - a) <= atol for a in answered) for m in c["members"])]
    if os.environ.get("DEBUG_RIDE"):
        print("  DEBUG %s: %d clusters after the quiet filter, %d after the answered filter (%d hand instants)" % (name, n_all, len(cl), len(answered)))
    if merge_ms > 0:
        out = []
        for c in cl:
            if out and out[-1]["lanes"] == {"wub"} and c["lanes"] == {"wub"} \
                    and c["t"] - out[-1]["t"] <= merge_ms / 1000.0 and not out[-1].get("merged"):
                a = out[-1]
                a["wub"] = max(a["wub"], c["wub"]); a["n"] += c["n"]; a["merged"] = True
                continue
            out.append(dict(c))
        cl = out
    if budget is not None and len(cl) > budget:
        fixed_t = [tcue(c) for c in CUES if c["track"] == "lasers" and c["action"] in ("state", "gesture", "step")
                   and t0 - 0.2 <= tcue(c) <= t1 + 0.2]
        gone = set()
        for ceiling in (0.5, 0.7, 0.9):
            cand = sorted([k for k, c in enumerate(cl) if c["n"] == 1 and c["lvl"] < ceiling and not c.get("merged")],
                          key=lambda k: (cl[k]["lvl"], cl[k]["t"]))
            for k in cand:
                if len(cl) - len(gone) <= budget:
                    break
                if k in gone or (k - 1) in gone or (k + 1) in gone:
                    continue
                b = bar_of(cl[k]["t"])
                nbar = sum(1 for q, c in enumerate(cl) if q not in gone and bar_of(c["t"]) == b) \
                    + sum(1 for f in fixed_t if bar_of(f) == b)
                if nbar <= cap_per_bar:
                    continue
                keep = sorted([c["t"] for q, c in enumerate(cl) if q not in gone and q != k] + answered)
                t = cl[k]["t"]
                prev = max([x for x in keep if x < t] or [t0 - 10.0])
                nxt = min([x for x in keep if x > t] or [t1 + 10.0])
                if nxt - prev > 0.50:
                    continue
                gone.add(k)
        cl = [c for k, c in enumerate(cl) if k not in gone]
        if len(cl) > budget:
            print("  NOTE %s: %d ticks over its budget %d (nothing more is removable without a loud note or a hole)" % (name, len(cl), budget))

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

    live_rung = [None, -10.0]                       # (shape, end) of the last rung / snap this ride wrote

    def chop_target(t, sh, role):
        cur = base_pattern(t)
        cands = sh.get(role) if sh else None
        if cands is None and role == "lead":
            cands = sh.get("wub") if sh else None
        if cands is None:
            return None
        if isinstance(cands, str):
            cands = [cands]
        showing = live_rung[0] if live_rung[1] >= t - 0.003 else None   # a rung still on the wire (or handing over on this instant)
        cands = [c for c in cands if c != cur and c != showing and pclass(c) == pclass(cur)]
        return cands or None

    pats = pat_instants(t0, t1)
    capped_starts = sorted({a for a, _b, _p, _y in tall_spans(t0, t1) if t0 < a <= t1}
                           | {tcue(c) for c in CUES if c["track"] == "lasers" and c["action"] == "state"
                              and float((c["params"].get("spin") or {}).get("v", 0.0) or 0.0) > 0.0
                              and t0 < tcue(c) <= t1})
    size_ts = sorted([c["t"] for c in cl if "wub" in c["lanes"]] + size_instants(t0, t1) + capped_starts)
    gates = gate_instants(t0, t1)
    written = []
    gi, xi, si, wi, pi, qi = gate_start, 0, 0, 0, 0, 0
    pat_ts = []

    def pat_free(t, dur):
        return pat_clear(t, dur, pats + pat_ts)

    def pat_dur(t, cap):
        nxt = min([a - CHOP_MIN_S for a, _ in pats + pat_ts if a > t + 1e-6] + [x for x in size_ts if x > t + 1e-6] or [t + cap])
        d = min(cap / 1000.0, nxt - t - 0.006)
        return round(d * 1000.0, 1)

    def needs_companion(t, shape):
        return tall(shape) and base_size(t) > flat_cap(base_y(t)) + 0.005

    def snap_ok(t, shape):
        if not (tall(shape) and base_size(t) > flat_cap(base_y(t)) + 0.005):
            return True
        run = size_running(t)
        if run is not None and (run[0]["action"] != "step" or t - run[1] - 0.006 < 0.050):
            return False
        nxt = min([x for x in size_instants(t, t + 1.0) if x > t + 1e-6] or [t + 10.0])
        return (nxt - t - 0.006) * 1000.0 >= CHOP_MIN_MS - 1.0

    last_x = [-10.0, 0.0]
    cl_ts = [c["t"] for c in cl]
    x_held = []                                     # (t0, t1) of every held x step this ride wrote

    def next_cluster(t, gap=0.0):
        for q in cl_ts:
            if q > t + gap - 1e-6:
                return q
        return None

    def hold_end(t, clip_size=False):
        """Where a RUNG (or a snap) authored at t hands over: the next cluster
        >= CHOP_MIN_S away (closer notes are held THROUGH - L13's floor), else
        the first lead note >= CHOP_MIN_S away inside `max_hold`, else
        t + max_hold; clipped to the ride's end and to the first fixed pattern
        instant after t (coincident with it = ONE switch); and the resulting
        hold must clear every other pattern instant by CHOP_MIN_S. `clip_size`
        (a TALL snap whose companion contraction owns the aperture) also ends
        it before the next size instant."""
        end = next_cluster(t, CHOP_MIN_S)
        if clip_size:
            nsz = [x for x in size_ts if x > t + 1e-6]
            if nsz and (end is None or min(nsz) - 0.006 < end):
                end = min(nsz) - 0.006
        if end is None or end - t > max_hold + 1e-6:
            leads = [x for x, _ in onsets("lead", t + CHOP_MIN_S, t + max_hold)]
            end = leads[0] if leads else t + max_hold
        end = min(end, t1)
        fixed = sorted(a for a, _b in pats + pat_ts if a > t + 1e-6)
        if fixed and fixed[0] < end + 1e-6:
            end = fixed[0]
        cands = [end]
        if fixed and end < fixed[0] <= t + max_hold + 1e-6 and not clip_size:
            cands.append(fixed[0])                    # extend to the fixed instant (one switch) if the gap to it is sub-floor
        for e in cands:
            d = e - t
            if d >= CHOP_MIN_S - 1e-6 and pat_clear(t, d, pats + pat_ts):
                return round(d * 1000.0, 1)
        return None

    def x_busy_end(t):
        """The first x-busy span (sweeps, hand x) that starts after t."""
        nxt = [a for a, _b in x_busy if a > t + 1e-6]
        return min(nxt) if nxt else None

    def x_punch(t, who, b, slot, why="", lane="kick"):
        nonlocal xi
        if t - last_x[0] < 0.085 or t < last_x[0] + last_x[1] - 1e-6:
            print("  NOTE %s: x punch at %.3f (%s) skipped - an x punch %.0f ms before it is still live" % (name, t, who, (t - last_x[0]) * 1000))
            return
        if any(a - 0.085 <= t <= b_ + 1e-6 for a, b_ in xs_fixed_spans):
            print("  NOTE %s: x punch at %.3f (%s) skipped - a hand x step is live there" % (name, t, who))
            return
        if any(t < a < t + 0.085 + 0.01 for a, _b in x_busy):
            print("  NOTE %s: x punch at %.3f (%s) skipped - a sweep starts inside its 80 ms" % (name, t, who))
            return
        x0, sym = base_x(t)
        dur = 0.080
        if walk:
            d = walk[xi % len(walk)]
            xi += 1
            if x0 > 0.5:
                d = -d                              # a row re-based at house right walks LEFT
            if d == 0.0:                            # the walk's own return: the previous hold ended here, the note IS the step back
                last_x[0], last_x[1] = t, 0.0
                return
            # the step HOLDS to the next cluster (capped at a beat), never into a sweep or a hand x step
            e = next_cluster(t, 0.080) or (t + BEAT)
            e = min(e, t + BEAT)
            xb = x_busy_end(t)
            if xb is not None:
                e = min(e, xb - 0.005)
            hx = [a for a in xs_fixed if a > t + 1e-6]
            if hx:
                e = min(e, min(hx) - 0.005)
            dur = max(0.080, e - t)
            if e - t < 0.080 - 1e-6:
                dur = 0.080
        else:
            d = punch[xi % len(punch)]
            xi += 1
        if sym == "unison":
            val = 0.5 + d if not walk else x0 + d
        else:
            val = x0 + d
            if val < x_lo or val > x_hi:
                val = x0 - d
            val = min(x_hi, max(x_lo, val))
        val = min(0.95, max(0.05, val))
        last_x[0], last_x[1] = t, dur
        lstep(T(t), "tick %s bar %d slot %d: %s -> x %s %.2f -> %.2f (%.0f bytes%s)%s"
              % (name, b, slot, who, "WALK" if walk else "punch", x0, val, abs(val - x0) * 127, ", held %.0f ms to the next note" % (dur * 1000) if walk else "", why),
              "x", round(val, 3), round(dur * 1000.0, 1), onsets=lane)
        x_held.append((t, t + dur))
        written.append([t, "x", "both", None])

    xs_fixed = sorted(tcue(c_) for c_ in CUES if c_["track"] == "lasers" and c_["action"] == "step" and c_["params"].get("dim") == "x" and t0 - 0.5 <= tcue(c_) <= t1 + 0.5)
    xs_fixed_spans = [(tcue(c_), tcue(c_) + float(c_["params"].get("dur_ms", 80)) / 1000.0) for c_ in CUES
                      if c_["track"] == "lasers" and c_["action"] == "step" and c_["params"].get("dim") == "x" and t0 - 0.5 <= tcue(c_) <= t1 + 0.5]

    def gate_unit():
        nonlocal gi
        u = "L" if gi % 2 == 0 else "R"
        gi += 1
        return u

    for c in cl:
        t = c["t"]
        b = bar_of(t)
        slot = int(round((t - DB0 - b * BAR) / B16))
        who = "+".join(sorted(c["lanes"]))
        sh = shapes_at(t)
        if c["lanes"] == {"lead"}:
            tg = chop_target(t, sh, "lead")
            if tg and not in_any(t, pat_busy) and pat_free(t, CHOP_MIN_S):
                shape = tg[pi % len(tg)]
                pi += 1
                dur = hold_end(t) if ladder else pat_dur(t, chop_ms)
                c_ = None
                if dur is not None and dur >= CHOP_MIN_MS - 1.0:
                    c_ = pchop(T(t), "tick %s bar %d slot %d: LEAD (lvl %.2f) -> RUNG %s -> %s, held %.0f ms to the next note (the melody switches the shape where there is no kit)"
                               % (name, b, slot, c["lvl"], base_pattern(t), shape, dur), shape, dur, onsets="lead", required=False)
                if c_ is not None:
                    dur = float(c_["params"]["dur_ms"])
                    pat_ts.append((t, t + dur / 1000.0))
                    live_rung[0], live_rung[1] = shape, t + dur / 1000.0
                    written.append([t, "pattern", "both", None])
                    continue
            if not in_any(t, x_busy):
                x_punch(t, "lead", b, slot, lane="lead")
            continue
        if "wub" in c["lanes"]:
            want_chop = wub_cycle[wi % len(wub_cycle)] == "p"
            wi += 1
            tg = chop_target(t, sh, "wub") if want_chop else None
            if tg and not in_any(t, pat_busy) and pat_free(t, CHOP_MIN_S):
                shape = tg[pi % len(tg)]
                pi += 1
                dur = hold_end(t) if ladder else pat_dur(t, chop_ms)
                c_ = None
                if dur is not None and dur >= CHOP_MIN_MS - 1.0:
                    c_ = pchop(T(t), "tick %s bar %d slot %d: %s -> %s %s -> %s, held %.0f ms %s (bass lvl %.2f)"
                               % (name, b, slot, who, "RUNG" if ladder else "SHAPE CHOP", base_pattern(t), shape, dur,
                                  "to the next note" if ladder else "(an 8th)", c["wub"]), shape, dur, onsets="wub", required=False)
                if c_ is not None:
                    dur = float(c_["params"]["dur_ms"])
                    pat_ts.append((t, t + dur / 1000.0))
                    live_rung[0], live_rung[1] = shape, t + dur / 1000.0
                    written.append([t, "pattern", "both", None])
                    continue
                elif os.environ.get("DEBUG_RIDE"):
                    print("  DEBUG %s: wub %.3f no rung: hold_end %s pats %s" % (name, t, hold_end(t) if ladder else "-", [p_ for p_ in pats + pat_ts if abs(p_[0] - t) < 1.0]))
            elif os.environ.get("DEBUG_RIDE"):
                print("  DEBUG %s: wub %.3f no rung: want %s tg %s busy %s free %s" % (name, t, want_chop, tg, in_any(t, pat_busy), pat_free(t, CHOP_MIN_S)))
            nxt = min([s for s in size_ts if s > t + 1e-6] or [t + 0.200])
            dur = min(0.200, nxt - t - 0.006)
            run = size_running(t)
            if run is not None and not in_any(t, x_busy):
                x_punch(t, who, b, slot, " (a size excursion from %.3f is live: the note goes to x)" % run[1])
                continue
            if dur < 0.050:
                x_punch(t, who, b, slot, " (no room for a stab before the next size instant %.3f)" % nxt)
                continue
            frames = max(2, int(dur / 0.025))
            env = [0, 1, frames - 1] if frames < 8 else [0, 2, 5]
            lvl = c["wub"]
            szs = sizes_at(t)
            val = szs[min(len(szs) - 1, int(lvl * len(szs)))]
            size_stab(T(t), "tick %s bar %d slot %d: %s -> aperture stab %.2f (bass lvl %.2f)" % (name, b, slot, who, val, lvl),
                      val, dur_ms=round(dur * 1000.0, 1), env=env, onsets="wub")
            written.append([t, "size", "both", None])
        elif "snare" in c["lanes"] and snare_cycle[si % len(snare_cycle)] == "p" \
                and chop_target(t, sh, "snare") and not in_any(t, pat_busy) and pat_free(t, CHOP_MIN_S) \
                and ((hold_end(t, clip_size=needs_companion(t, chop_target(t, sh, "snare")[qi % len(chop_target(t, sh, "snare"))])) or 0.0) if ladder else pat_dur(t, chop_ms)) >= CHOP_MIN_MS - 1.0 \
                and snap_ok(t, chop_target(t, sh, "snare")[qi % len(chop_target(t, sh, "snare"))]):
            si += 1
            tg = chop_target(t, sh, "snare")
            shape = tg[qi % len(tg)]
            qi += 1
            dur = hold_end(t, clip_size=needs_companion(t, shape)) if ladder else pat_dur(t, chop_ms)
            c_ = pchop(T(t), "tick %s bar %d slot %d: %s -> SHAPE SNAP %s -> %s, held %.0f ms %s (the crack)"
                       % (name, b, slot, who, base_pattern(t), shape, dur, "to the next note" if ladder else ""), shape, dur, onsets="snare", required=False)
            if c_ is None:
                si -= 1
                qi -= 1
                print("  NOTE %s: snap at %.3f refused by the companion rule - the crack goes to the gate" % (name, t))
                if not in_any(t, gate_busy) and not gate_crowded(t, "L", gates):
                    unit = "L" if in_any(t, canon_spans) else gate_unit()
                    c_ = chop(T(t), "tick %s bar %d slot %d: %s -> gate chop %s (3 frames)" % (name, b, slot, who, unit), unit=unit, onsets="snare")
                    gates.append((t, unit))
                    written.append([t, "gate", unit, c_])
                elif not in_any(t, x_busy):
                    x_punch(t, who, b, slot, lane="snare")
                continue
            dur = float(c_["params"]["dur_ms"])
            pat_ts.append((t, t + dur / 1000.0))
            live_rung[0], live_rung[1] = shape, t + dur / 1000.0
            written.append([t, "pattern", "both", None])
        elif "snare" in c["lanes"] and snare_cycle[si % len(snare_cycle)] == "x" and not in_any(t, x_busy):
            si += 1
            x_punch(t, who, b, slot, lane="snare")
        elif "snare" in c["lanes"] and snare_cycle[si % len(snare_cycle)] == "s" and size_running(t) is None                 and not any(abs(x - t) < 0.075 for x in size_instants(t - 0.2, t + 0.2)):
            # 's': the crack goes to the APERTURE (a 2-frame+ stab DOWN / UP, declared snare) - r3's reprise, where the
            # snare owns the pattern but the floor refuses most snaps and the gate is the hand layer's
            si += 1
            nxt = min([x for x in size_ts if x > t + 1e-6] + [x for x in size_instants(t, t + 0.5) if x > t + 1e-6] or [t + 0.150])
            dur = max(0.050, min(0.150, nxt - t - 0.006))
            frames = max(2, int(dur / 0.025))
            szs = sizes_at(t)
            val = szs[min(len(szs) - 1, int(c["lvl"] * len(szs)))]
            size_stab(T(t), "tick %s bar %d slot %d: %s -> aperture stab %.2f (the crack on the aperture)" % (name, b, slot, who, val),
                      val, dur_ms=round(dur * 1000.0, 1), env=[0, 1, frames - 1], onsets="snare")
            written.append([t, "size", "both", None])
        elif ("snare" in c["lanes"] or in_any(t, x_busy)) and not in_any(t, gate_busy) \
                and not gate_crowded(t, "L" if gi % 2 == 0 else "R", gates):
            if "snare" in c["lanes"]:
                si += 1
            # P2-4: under canon an R-addressed chop lands an 8th late - the canon bars' cracks go to L
            unit = "L" if in_any(t, canon_spans) else gate_unit()
            c_ = chop(T(t), "tick %s bar %d slot %d: %s -> gate chop %s (3 frames%s)" % (name, b, slot, who, unit, "; L under canon" if in_any(t, canon_spans) else ""), unit=unit, onsets="snare")
            gates.append((t, unit))
            written.append([t, "gate", unit, c_])
        elif not in_any(t, x_busy):
            if "snare" in c["lanes"]:
                si += 1
            x_punch(t, who if "snare" in c["lanes"] else "kick alone", b, slot, lane="snare" if "snare" in c["lanes"] else "kick")
        else:
            # x busy, gate crowded: a 2-frame aperture stab when the size lane is free (size_fallback), else the gesture's
            if "snare" in c["lanes"]:
                si += 1
            near = [x for x in size_instants(t - 0.2, t + 0.2) if abs(x - t) < 0.075]
            if size_fallback and not near and size_running(t) is None and not in_any(t, pat_busy):
                nxt = min([s for s in size_ts if s > t + 1e-6] + [x for x in size_instants(t, t + 0.5) if x > t + 1e-6] or [t + 0.100])
                dur = min(0.100, nxt - t - 0.006)
                if dur >= 0.050:
                    frames = max(2, int(dur / 0.025))
                    szs = sizes_at(t)
                    val = szs[min(len(szs) - 1, int(c["lvl"] * len(szs)))]
                    size_stab(T(t), "tick %s bar %d slot %d: %s -> aperture stab %.2f (x busy, gate crowded: the aperture takes the crack)" % (name, b, slot, who, val),
                              val, dur_ms=round(dur * 1000.0, 1), env=[0, 1, frames - 1], onsets="snare" if "snare" in c["lanes"] else "kick")
                    written.append([t, "size", "both", None])
                    continue
            print("  NOTE %s: tick at %.3f (%s) skipped - x busy and gate crowded" % (name, t, who))
    if os.environ.get("DEBUG_RIDE"):
        import collections as _cc
        print("  DEBUG %s: %d clusters -> %d ticks: %s" % (name, len(cl), len(written), dict(_cc.Counter(w[1] for w in written))))
    return written


def emit_rests(name, t0, t1, written, every_bars=2.0, solo_first="L", prefer_solo=False, avoid=(), canon_spans=()):
    """One laser rest per 2 bars, in the MUSIC'S OWN GAP: both heads out
    >= 1/8 (200 ms) where the rhythm leaves >= 0.36 s; else one head out
    half a beat (solo), with that head's chops handed to the other."""
    ons = sorted({t for lane in ("kick", "snare", "wub") for t, _ in onsets(lane, t0 - 0.5, t1 + 0.5)})
    fixed = laser_instants(t0, t1)
    k, s = 0, t0
    while s + every_bars * BAR <= t1 + 1e-3:
        e = s + every_bars * BAR
        best = None
        gates = gate_instants(s, e)
        for keep in ((0.23 if not prefer_solo else 0.15), 0.0):
            for i in range(len(ons) - 1):
                a, b = ons[i], ons[i + 1]
                if a < s or a >= e - 0.3 or in_any(a + 0.13, avoid) or in_any(b - 0.02, avoid) or b - a < 0.36:
                    continue
                if keep and any(abs(a + 0.13 - f) < keep for f in fixed):
                    continue
                if gate_crowded(a + 0.13, "both", gates) or any(a + 0.13 - 0.01 <= g[0] <= a + 0.13 + 0.22 for g in gates if len(g) == 2):
                    continue
                if best is None or (b - a) > best[0]:
                    best = (b - a, a, b)
            if best is not None:
                break
        if best and best[0] >= 0.36 and not prefer_solo:
            dur = min(0.5 * BEAT + 0.002, best[0] - 0.17)
            at = best[1] + 0.13
            bar = bar_of(at)
            lstep(T(at), "REST %s bar %d: both heads out %.0f ms in the music's own gap (%.2f s of silence there)"
                  % (name, bar, dur * 1000, best[0]), "lit", 0, round(dur * 1000.0, 1))
        elif best:
            unit = solo_first if k % 2 == 0 else ("R" if solo_first == "L" else "L")
            at = best[1] + 0.13
            if in_any(at, canon_spans):
                unit = "R"                        # under canon an R-side excursion replays an 8th late: the rest darkens L (evaluated on time), never R
            other = "R" if unit == "L" else "L"
            bar = bar_of(at)
            gesture(T(at), "REST %s bar %d: %s solo - %s out for half a beat (in the music's gap)" % (name, bar, unit, other), "solo", unit=unit, beats=0.505)
            for w in written:
                if w[1] == "gate" and w[2] == other and at - 0.17 <= w[0] < at + 0.505 * BEAT + 0.17 and w[3] is not None:
                    w[3]["params"]["unit"] = unit
                    w[2] = unit
        k += 1
        s = e


def lead_punches(name, t0, t1, lvl_min=0.5, avoid=(), x_busy=(), punch=(0.16, -0.16, 0.20, -0.18), keep=0.12, max_per_bar=2, gate_free=False):
    """The LEAD lane answered on X (the melody walks the pair): a >= 0.15 punch
    on every lead onset over `lvl_min` that no other laser instant already
    answers, x free, at most `max_per_bar`. Declares `lead`."""
    fixed = laser_instants(t0, t1)
    xs = [tcue(c) for c in CUES if c["track"] == "lasers" and c["action"] == "step" and c["params"].get("dim") == "x"]
    xspans = [(tcue(c), tcue(c) + float(c["params"].get("dur_ms", 80)) / 1000.0) for c in CUES
              if c["track"] == "lasers" and c["action"] == "step" and c["params"].get("dim") == "x"]
    x_busy = list(x_busy) + x_spans(t0, t1)
    k, per = 0, {}
    for t, lv in onsets("lead", t0, t1):
        if lv < lvl_min or in_any(t, avoid) or in_any(t, x_busy):
            continue
        if any(abs(t - f) < keep for f in fixed) or any(abs(t - x) < 0.10 for x in xs) \
                or any(a - 0.01 <= t <= b + 0.085 for a, b in xspans):
            continue
        b = bar_of(t)
        if per.get(b, 0) >= max_per_bar:
            continue
        per[b] = per.get(b, 0) + 1
        x0, sym = base_x(t)
        d = punch[k % len(punch)]
        k += 1
        if sym == "unison":
            val = 0.5 + d
        else:
            val = x0 + d
            if val < 0.05 or val > 0.47:
                val = x0 - d
            val = min(0.47, max(0.05, val))
        lstep(T(t), "tick %s bar %d: LEAD (lvl %.2f) -> x punch %.2f -> %.2f (%.0f bytes)" % (name, b, lv, x0, val, abs(val - x0) * 127),
              "x", round(val, 3), 80, onsets="lead")
        xs.append(t)


def swap_window(t_dark, dur, t_state, label, **st):
    """A pattern swap hidden inside a >= 1-beat dark window (cross-class):
    the dark starts on a note, the new statement sits inside it 60-90 ms
    before the beams come back."""
    lstep(T(t_dark), "HIDING WINDOW: beams out %.0f ms (the cross-class CH4/CH5 change hides here, >= 1 beat dark)" % (dur * 1000), "lit", 0, round(dur * 1000, 1))
    return state(T(t_state), label, lit=True, **st)


# ── the bed ───────────────────────────────────────────────────────────
def void_bed(t_void, t_slam, name):
    dim_state(T(t_void), "movers", 0.0, "VOID %s: movers dark (state) for the whole void" % name)
    dim_state(T(t_void), "ceiling", 0.0, "VOID %s: ceiling dark (state)" % name)
    dim_state(T(t_void), "triangle", 0.0, "VOID %s: triangle dark (state)" % name)
    hold = t_slam - 0.110 - (t_void + 0.02)
    if hold > 0.1:
        cue(T(t_void + 0.02), "VOID %s: room blackout, released 110 ms BEFORE the slam so the white hit is 4 lit frames" % name,
            "room", "hold", {"carrier": "blackout"}, dur=round(hold, 3))


def bar1_bed(at_t, name, prog, led, pal=None, pop_ms=400, rest_ceiling=0.10):
    # +1 ms: T() rounds to 4 dp and a bar time can round a few MICROSECONDS below
    # the bar line the engine derives from the unrounded grid (bar 97 is 116.56824
    # and rounds to 116.5682), which would put the bed's own mover events in the bar
    # BEFORE the slam - and L4's impact-bar row counts SURFACES in that bar.
    cue(T(at_t + 0.001), "bed %s: movers %s at the slam - the bed's hit is the step out of the void" % (name, prog), "movers", "program", {"name": prog})
    cue(T(at_t + 0.001), "bed %s: movers pose auto - the heads MOVE through the drop (even at dim 0: an OFF pass keeps travelling)" % name, "movers", "pose", {"name": "auto"})
    dim_state(T(at_t), "movers", 0.25, "bed %s: movers 0 -> the bed level (state) on the slam" % name)
    accent(T(at_t), "bed %s: ceiling WHITE POP on the impact (strobe-class exemption)" % name, "white_pop", ["ceiling"], pop_ms)
    cue(T(at_t), "bed %s: ceiling %s" % (name, led), "ceiling", "program", {"name": led})
    dim_state(T(at_t), "ceiling", 0.25, "bed %s: ceiling 0 -> 0.25 (state) on the slam" % name)
    dim_state(T(at_t), "triangle", 0.25, "bed %s: triangle 0 -> 0.25 (state) on the slam" % name)
    if pal:
        cue(T(at_t), "bed hue %s under the new laser colour" % pal, "look", "palette", {"name": pal})
    dim_state(T(at_t + 0.400), "ceiling", rest_ceiling, "bed %s: the ceiling RESTS at %.2f for the ride so its rhythm echo (hits to 0.25) is visible" % (name, rest_ceiling))


# 12-step bed strings. A bed `dim` step is a LEVEL that holds, so every
# dip/hit is the pair "x_" (the excursion and its return).
MOVER_DIP = "..x_........"          # the and-of-1 (an off-beat 8th)
MOVER_DIP_B = "......x_...."        # the and-of-2
CEIL_PULSE = bars_str("x---_.......", "............", "............", "............")
CEIL_PULSE_B = bars_str("............", "............", "......x-_...", "............")
TRI_BEAT = bars_str("x_..........", "............")


def ride_bed(b0, nbars, mover=MOVER_DIP, mover_b=MOVER_DIP_B, tri=True):
    """The rhythm echo under the beams, thin enough for the lasers to keep
    >= 60 % of a drop's events: movers rest at the bed and DIP for a 16th
    on an off-beat 8th (one per bar, re-phased every 2 beats = the odd cycle
    against the 3-beat bar, L7d); the ceiling rests 0.10 and PULSES to 0.25
    for a beat on 1 every other bar; the triangle is a 16th on 1 every other
    bar. Every hit carries its own return."""
    # revise_angst P1-5 b: the chase covers EXACTLY nbars - it never runs into a hero's bars (the hero authors its
    # own chase at the ducked base) or a kill's (the kill's dark state must not be re-raised by a dip's return)
    reps = int(nbars // 2)
    nb = int(nbars)
    # one-bar pattern repeated nbars times: the A / B / A cycle alternates the dip's position and `cycle_beats 4`
    # re-phases it against the 3-beat bar (L7d's odd cycle) in every chase of >= 2 bars
    vary = {"cycle": ["A", "C", "B", "C"], "B": {"lanes": {"dim": {"steps": [mover_b]}}}, "C": {"lanes": {"dim": {"steps": ["............"]}}}}
    if nb > 1:
        vary["cycle_beats"] = 4
    _reg = drop_mover_regime(tb(b0))
    off = bool(_reg) and _reg[1] <= 0.0
    if off:
        # v2.3 DYNAMIC RANGE: this pass's movers are FULLY OFF, so the rhythm echo
        # moves to the TRIANGLE - one small element instead of twelve heads, the same
        # off-beat 8th and the same re-phase every 4 beats (L7d's odd cycle against
        # the 3-beat bar, which used to live on the mover chase).
        pattern(B(b0), "bed (movers OFF): the DIP chase moves to the TRIANGLE - 0.25 -> 0.06 for a 16th on an off-beat 8th every other bar, re-phased every 4 beats (the odd cycle against the 3-beat bar) - bars %d-%d" % (b0, b0 + nb - 1),
                "triangle", 1, nb, {"dim": {"base": 0.25, "hit": 0.06, "steps": [mover]}}, vary=vary)
    else:
        pattern(B(b0), "bed: movers DIP 0.25 -> 0.06 for a 16th on an off-beat 8th every other bar, the position alternating and re-phased every 4 beats (the odd cycle against the 3-beat bar: the dip walks) - bars %d-%d" % (b0, b0 + nb - 1),
                "movers", 1, nb, {"dim": {"base": 0.25, "hit": 0.06, "steps": [mover]}}, vary=vary)
    creps = int(nbars // 4)
    codd = int(nbars) - 4 * creps
    if creps >= 1:
        pattern(B(b0), "bed: the ceiling PULSES 0.10 -> 0.25 for a beat on 1 every 4 bars (the rhythm echo the lasers do not play)",
                "ceiling", 4, creps, {"dim": {"base": 0.10, "hit": 0.25, "steps": CEIL_PULSE}},
                vary={"cycle": ["A", "B"], "B": {"lanes": {"dim": {"steps": CEIL_PULSE_B}}}})
    if codd:
        pattern(B(b0 + 4 * creps), "bed: the ceiling pulses on 1 of the chase's last bar(s) %d-%d (once)" % (b0 + 4 * creps, b0 + int(nbars) - 1),
                "ceiling", codd, 1, {"dim": {"base": 0.10, "hit": 0.25, "steps": ["x---_......."] + ["............"] * (codd - 1)}})
    if tri and reps >= 1 and not off:
        pattern(B(b0), "bed: triangle heartbeat - a 16th on 1 every other bar",
                "triangle", 2, reps, {"dim": {"base": 0.06, "hit": 0.25, "steps": TRI_BEAT}})


def hero(t0, t1, why, led=None, b0=None, nbars=None):
    """The bed DUCKS under a laser hero statement - as STATE on all three
    surfaces (ceiling 0.08, triangle 0.08, movers 0.10 x the scale) at the
    hero's first frame, restored at its last - AND (revise_angst P1-5 b,
    ported from the Overthinker builder) the chase inside the hero is
    authored HERE at the ducked base with the dips DOWN from it, so no
    ride_bed return can park the movers back at the bed level under the
    hero (v2.0: movers at the bed 92 % of the crossed-rings hero, 40 % of
    the river). `b0` / `nbars` = the whole bars the hero covers."""
    dim_state(T(t0), "ceiling", 0.08, "HERO %s: ceiling ducks to 0.08 (state)" % why)
    dim_state(T(t0), "triangle", 0.08, "HERO %s: triangle ducks to 0.08 (state)" % why)
    dim_state(T(t0), "movers", 0.10, "HERO %s: movers duck (state)" % why)
    if led:
        cue(T(t0), "HERO %s: ceiling %s" % (why, led), "ceiling", "program", {"name": led})
    if b0 is not None and nbars:
        mv = ["..x_........"] * int(nbars)
        ce = ["........x_.."] * int(nbars)
        pattern(B(b0), "bed: HERO %s - movers dip 0.10 -> 0.03 for a 16th on the and-of-1 (the chase keeps breathing UNDER the duck, never above it)" % why,
                "movers", int(nbars), 1, {"dim": {"base": 0.10, "hit": 0.03, "steps": mv}})
        pattern(B(b0), "bed: HERO %s - the ceiling dips 0.08 -> 0.03 for a 16th on beat 3" % why,
                "ceiling", int(nbars), 1, {"dim": {"base": 0.08, "hit": 0.03, "steps": ce}})
    dim_state(T(t1), "ceiling", 0.10, "HERO %s ends: ceiling back to its ride rest 0.10" % why)
    dim_state(T(t1), "triangle", 0.25, "HERO %s ends: triangle back to 0.25" % why)
    dim_state(T(t1), "movers", 0.25, "HERO %s ends: movers back to the bed level" % why)


def kill_dark(t0, t1, name, slam_label):
    """A music KILL the lasers follow (the keeper doublets): the kill instant
    gets its own black (the keeper, >= 1/8), and the void that ENDS AT the
    restore is exactly 2 beats (the L8 cap) - the two touch, so the beams are
    out for the music's whole gap. The bed is dark as state for all of it."""
    two = 2.0 * BEAT
    a = t1 - two
    if a - t0 < 0.200 - 1e-6:
        lstep(T(t0), "KEEPER %s: lasers black on the kill (%.0f ms, ending AT the restore)" % (name, (t1 - t0) * 1000), "lit", 0, round((t1 - t0) * 1000.0, 1))
    else:
        lstep(T(t0), "KEEPER %s: lasers black ON the kill instant (%.0f ms; the music's own gap is %.2f s)" % (name, (a - t0) * 1000, t1 - t0), "lit", 0, round((a - t0) * 1000.0, 1))
        lstep(T(a), "%s: the VOID - exactly 2 beats (the L8 cap), ending AT the restore so the re-hit re-lights it" % name, "lit", 0, round(two * 1000.0, 1))
    dim_state(T(t0), "movers", 0.0, "KEEPER %s: movers dark (state) with the music" % name)
    dim_state(T(t0), "ceiling", 0.0, "KEEPER %s: ceiling dark (state)" % name)
    dim_state(T(t0), "triangle", 0.0, "KEEPER %s: triangle dark (state)" % name)
    hold = t1 - 0.110 - (t0 + 0.02)
    if hold > 0.1:
        cue(T(t0 + 0.02), "KEEPER %s: room blackout (released 110 ms before the restore)" % name, "room", "hold", {"carrier": "blackout"}, dur=round(hold, 3))


# ══════════════════════════════════════════════════════════════════════
# HEADER
# ══════════════════════════════════════════════════════════════════════
HEADER = {
    "_README": [
        "INZO - Angst: v2.0 note-resolution, laser-forward timecode show, authored FROM",
        "SCRATCH (author_angst, 2026-08-21) in the style the user approved in the room on",
        "Overthinker v2.2r, against RL-BRIEF (the 16 laws), AUTHORING.md and the measured",
        "fixture (CH14 band 8-32, 0 = down; the extent rule y / 1.986 on every TALL shape;",
        "the verified 85-shape wheel; the 150 ms chop floor; 0.6 span/beat x travel; the",
        "smooth angle band 0.375-1.5 half-turns/s; spin >= 0.15). CH16 draw is refused and",
        "not authored. authority: exclusive - from LOCKED_HARD to the end nothing the show",
        "did not write may change the room. Lasers pinned (arm on + dim 1.0, never lower).",
        "Movers at 10 % (MOVER_BED), ceiling / triangle at 25 % HARD (regime A); the only",
        "exemption is a strobe-class ceiling white_pop at the three impacts; the movers",
        "keep MOVING (pose auto + a program per section).",
        "",
        "THE USER'S DIRECTION FOR ANGST (normative): 'very chop and fast scanning heavy on",
        "the drops. Generally laser heavy. Generally move the effects a bit lower down in",
        "the y range so it doesn't hit the ceiling as much.' So: every FLAT statement (beam",
        "fans, lines, dot rows) sits at y 0.55-0.70 of the band; the top is spent only on",
        "hero moments and on TALL shapes that need it for their cap (the blooms, the spun",
        "crosses, at 0.50). Every pattern chop is an 8TH (200 ms; a 16th at 150 BPM is",
        "100 ms, under the 150 ms floor) and 'fast' is the DENSITY of distinct events across",
        "lanes: chop + gate + size + x + yflip + colour. Scanning: x ladders / stairs at the",
        "measured 0.6 span/beat, wipe-throughs (one both-ramp: the heads pass THROUGH each",
        "other), dot-row scans (8_dots..28_dots = the line class, flat), angle sweeps inside",
        "the smooth band, the finale's spun crosses.",
        "",
        "Shape families, disjoint per drop: DROP 1 (r1, the BLOOM) THE DOTTED CIRCLES",
        "(dotted_circle / finer_dotted_circle / two_dotted_circles / circle_with_points /",
        "dashed_circle on the bass, a dot-ROW scan carrier mid-drop); DROP 2 (r2, the main",
        "drop) THE BEAM LADDER (fan -> dashed_line_fan -> fan_with_fill -> finer -> even_finer",
        "-> finest -> two_dashed_line_fans: beam DENSITY chopped on the bass, the crack chopping",
        "the gate on alternating heads, the unison beam row split in two; the dot rows",
        "12..28_dots as 2b's radar-scan carrier with the crack chopping the dot count and the",
        "seg16 river); RESTART (r3, the finale) THE CROSSES (plus / x_cross / thin_plus",
        "chopped at 8ths = a cross that rotates by shape, spun opposed at the top for the",
        "hero, the rotating square under canon; square / four_squares / hourglass snaps and",
        "the vertex dots on the crack; the two-colour fill).",
        "",
        "Colour plan: COOL approaches, HOT drops, two hues per instant. Intro / build A",
        "blue -> cyan -> white; DROP 1 GREEN (the bloom) with cyan; the trench blue; build B",
        "blue -> white; DROP 2 RED with pink (the split); the tape stop WHITE ticks;",
        "RESTART YELLOW with red; act 3 blue under the monologue; the final line's filter",
        "re-open = the seg16 gradient (colour IS the show, 175.860).",
        "",
        "Three laser layers everywhere the music is dense: a STATEMENT every 2-4 bars in",
        "drops, a GESTURE lane (wipes, stairs, bursts, yflip cuts, solos, black stabs,",
        "angle sweeps, the spin), a TICK lane that answers every transcribed kick / snare /",
        "wub onset cluster (+-1/32 = 50 ms) the gesture layer has not already answered: a",
        "bass note moves the aperture or SWITCHES THE SHAPE (an 8th, inside its class), a",
        "crack chops the gate on alternating heads / punches x / SNAPS the drop's snare",
        "shape, a kick alone punches the pair >= 0.15. The LEAD walks the pair in x where",
        "it carries the rhythm (build A, drop 1). Each tick DECLARES its lane. Rests sit",
        "in the music's own gaps; cross-class shape changes hide in >= 1 beat of dark.",
        "",
        "KEEPERS verbatim (v1 instants, everything around them re-authored): the one-bar",
        "VOID 76.971 -> 78.171; the kill doublets 92.800, 105.769 / 106.969, 122.568 /",
        "123.768, 132.167 / the 133.180 EARLY re-entry; the tape stop 112.968 black -> the",
        "triangle ALONE for the speech 114.974-116.123 -> black -> the 116.568 slam - with",
        "the lanes' finding applied: the 'silence' is a full-scale 16th tick train that",
        "accelerates 100 -> 41 ms into the slam, authored as the pre-slam build (size",
        "stairs + x jumps on every tick, gate chops on the 8ths, the fast end on size / x);",
        "the 175.860 filter re-open; the 191.050 button.",
        "",
        "Bar-by-bar cue sheet with a WHY column: docs/shows/inzo_angst_show.md. Built by",
        "docs/shows/_build_inzo_angst.py (deterministic; the tick layer is derived from the",
        "transcription); the JSON is the authority.",
    ],
    "song": "INZO - Angst",
    "source_file": "music/INZO - Angst.wav",
    "duration_s": 202.246,
    "notes": ("v2.3.1 (2026-08-22, revise_angst_v3 - THE CRITIC PASS, logs/gate/revise_angst_v3_report.md, against logs/gate/critic_angst_v3.md). Applied: P1-1 the act3 `pose sky` pin is deleted (a pinned pose outranks the program, so breakdown_drift aimed nothing and the movers were PARKED for 33 bars; front heads now move in 98.1 % of act3 frames, mid 29.8 %, was 0.8 / 0.6). P1-2 the two RISER fan bounces are deleted (CH14 moved 9 bytes under a 59-66 byte aperture stab in the same frames; the drop pulse at 97.700 / 98.100 / 98.500 is the show's one clean bounce and is untouched) and the riser's two kicks keep a dot-count chop instead. P1-3 the calm breaths are back at the depth the room reads (31 / 31 / 29 bytes of CH8, every step a 1-byte ramp) rather than the +/-0.05-0.08 a harness median wanted. P1-4 the outro exhales - one monotone aperture ramp 0.40 -> 0.21, 47 bytes of CH8 in 47 one-byte steps, a byte every 140 ms, never under the 0.20 hot-beam floor. P2-1 act3's 9.78 s and 6.05 s frozen frames are broken by one slow breath per spoken phrase (longest identical lit run now 1.18 s). The final_line / outro boundary moved to the RELIGHT 184.412. The reprise silhouette moves to `gobo_scatter` (registered 2026-08-22) so the four lit mover passes read PRISM / PRISM / PRISM / GOBO. Declined with measurements: P0-1 (the generative envelope steals the movers 124.650-135.725) is ENGINE and the render is byte-identical either way - the cue sheet records the wire truth beside the authored choice; P0-2 the ROOM LADDER was run over the intro and NOTHING survives the degraded chain, so the honest contrast is the intro-excluded one; P2-4 deleting the three no-op lit:0 voids breaks L8's 'void before every impact'. CONTRAST after: authored 8.53x (L17), wire DISCRETE-hit 8.69x / 10.43x intro-excluded, hit-frames 11.87x / 14.88x. "
              "v2.3 (2026-08-22, recho_angst - THE DYNAMIC RANGE PASS, logs/gate/recho_angst_report.md). "
              "The user's direction: 'For drops or laser dominated scenes, the movers need to be less distracting or even off fully... "
              "A mix of fully off and ~4 % silhouette maybe with gobos/prisms. This also means that the lasers should be somewhat "
              "de-emphasized during other parts of the show. Think slower movement, calmer, gradients/tunnels/planes or off sometimes. "
              "Then the bright fans, beams, chops and scanning come during the drops.' Read as a CONTRAST law: THE DROPS KEEP EVERYTHING "
              "(the only laser change inside any drop section is three fan_bounce gestures in bar 84) and the quiet around them was rebuilt. "
              "CONTRAST 4.54x -> 8.63x; non-drop lit 65.8 % -> 55.4 %; wire byte-change contrast 2.81x -> 4.09x. The groove is one plane "
              "breathed over BARS + a seg16 gradient the fixture animates, ending in 2 bars of dark; build A's body 3.33 -> 0.67 ev/bar with "
              "both Watts lines played with the beams OUT; build B's body 8.00 -> 1.60 with a 1.17-bar hole; the tape stop's body 10.00 -> 0.00; "
              "the final line's bloom arrives out of a 959 ms void and the outro carries a 2.5-bar hole. MOVERS per drop, alternating: "
              "silhouette 0.04 under prism_rake / OFF / silhouette / OFF / silhouette / OFF / silhouette. FAN BOUNCE (the user's experiment) "
              "in two situations: build A's riser bar (2 bounces on the riser kicks) and drop 2b bars 81-82 (3 bounces on three consecutive beats straight after the 97.370 re-hit: one bar of pulsation on the "
              "dot row, rendered with CH8 parked and 11-14 of 14 frames lit). v2.2.1 (2026-08-21, gate 8): the four re-hits pass frames=2 to the shared `rehit` macro, whose colour op now holds `frames` (revise_popoff P2-7) - the +50 ms 14-frame colour_snap no longer overlaps it (L5 two-excursions row); the wire is byte-identical to the gated v2.2 (sha 085f4dea83d94ba9). v2.2 (2026-08-21, revise_angst, against logs/gate/critic_angst.md): the bass answered by a shape LADDER held to the next note, every crack a SNAP, "
              "every ladder ONE round-trip gesture at the 2-frame step (no start jump, no snap back), the bloom's lead switching the shape, the reprise's own ride, "
              "both heads seen un-crossing, tall carriers at Y_HI, disjoint dot rows, the kill-2 scene under mirror, every hero with its own ducked chase, "
              "16-frame colour on every re-hit, the tick train held tick to tick. "
              "v2.0 (2026-08-21, author_angst): from-scratch note-resolution rebuild in the approved Overthinker v2.2r style, re-priced for the 3-beat bar at 150.010 BPM; "
              "the user's Angst direction (chop + fast-scan heavy drops, laser heavy, effects lower in Y) is the design brief. Every chop an 8th (the 150 ms floor), "
              "every flat statement at y 0.55-0.70, tall shapes at the top at their cap, the tape-stop tick train authored as the pre-slam build, every hit on its transcribed onset. "
              "confirm_n 1 on the 20.575 sub entry (documented in v1: the only fingerprint before the main drop; confirm_n 3 would arm at ~106 s and skip drop 1, the void and the slam). "
              "Three ranked drops (bar 33 / 65 / 97): r1 the bloom, r2 the chop + scan main drop, r3 the restart finale; drop 2b (bars 81-93) is metered as drop body."),
    "profile": "big_room",
    "authority": "exclusive",
    "bed": {"regime": "A", "level": 0.25},
    "strobe_budget_s": 20.0,
    "laser_palettes": {
        "cold":    {"c1": "blue",   "c2": "cyan",   "bed_hue_deg": 220},
        "verdant": {"c1": "green",  "c2": "cyan",   "bed_hue_deg": 150},
        "trench":  {"c1": "blue",   "c2": "cyan",   "bed_hue_deg": 230},
        "blood":   {"c1": "red",    "c2": "pink",   "bed_hue_deg": 350},
        "inferno": {"c1": "yellow", "c2": "red",    "bed_hue_deg": 30},
        "night":   {"c1": "blue",   "c2": "seg16",  "bed_hue_deg": 240},
    },
    "lanes_file": "inzo_angst_timeline.json",
    "_lane_map": ["section table -> {transcribed lane: the laser dimension it OWNS}. A lane may drive a second dimension in alternation",
                  "(the wub answers on size OR pattern, the snare on gate OR pattern OR x, per an uneven cycle); no two lanes share one."],
    "lane_map": {
        "intro":       {"lead": "size"},
        "groove":      {"lead": "x", "wub": "size"},
        "buildA":      {"lead": "x", "wub": "size", "kick": "gate", "vocal": "yflip"},
        "drop1":       {"wub": "size", "lead": "x", "kick": "gate"},
        "drop1_body":  {"wub": "size", "lead": "x"},
        "trench":      {"snare": "gate"},
        "buildB":      {"snare": "gate", "lead": "x", "wub": "size", "kick": "pattern"},
        "drop2":       {"wub": "size", "snare": "gate", "kick": "x"},
        "drop2_body":  {"wub": "size", "snare": "gate", "kick": "x"},
        "drop2b":      {"wub": "size", "snare": "gate", "kick": "x"},
        "tape_stop":   {"snare": "size", "vocal": "yflip"},
        "restart":     {"wub": "size", "snare": "pattern", "kick": "x"},
        "reprise":     {"wub": "size", "snare": "pattern", "kick": "x"},
        "act3":        {"vocal": "size"},
        "final_line":  {"vocal": "size"},
    },
    "grid": {
        "_": "Verbatim from the annex bpm block. 150.010 BPM constant (drift <= 3 ms over 75 s), 3 beats per bar (3/4 felt as 6/8), established four ways; songbpm.com agrees.",
        "bpm": 150.01, "downbeat0_s": 0.176, "beats_per_bar": 3, "constant": True,
    },
    "hard_lock": {
        "_": ["The annex's six fingerprint_landmarks, verbatim (as shipped in v1.x, gate 5 READY).",
              "confirm_n 1, deliberately (v1 notes): Angst has ONE fingerprint before the main drop (the 20.575 sub entry, the only low-band-only edge in the file);",
              "confirm_n 3 would arm LOCKED_HARD at ~106 s and skip drop 1, the void bar and the drop-2 slam on every fresh play. One strong confirm of an unambiguous anchor is the second verification."],
        "confirm_n": 1, "tol_ms": 60,
        "anchors": [
            {"t": 20.575, "feature_note": "SUB ENTRY - the only instant where 20-120 Hz steps from below -30 dB to above -10 dB in one 50 ms frame while 400-2000 Hz is already steady; low-band-only edge, no broadband change"},
            {"t": 78.171, "feature_note": "DROP-2 SLAM - largest low-band transition in the track: -8.9 dB (a full bar of engineered sub void) to +39.6 dB, +48 dB across 1.1 s, final +12 dB inside 100 ms; the void-then-slam pair is unique"},
            {"t": 105.769, "feature_note": "1-BAR KILL DOUBLET - low band falls 35.3 -> 0.3 dB in 200 ms and is restored EXACTLY 1.200 s (one bar) later, mid-way through the loudest section"},
            {"t": 113.5, "feature_note": "FULL-STOP FLOOR - broadband 5.8 dB, -36 dB below the level 0.8 s earlier, held 113.4-114.4; the only near-silence between 20 and 190 s; 2nd-largest novelty peak"},
            {"t": 141.787, "feature_note": "MONOLOGUE ONSET OVER A DARK BED - vocals stem jumps -16 dB floor -> +40.3 dB while the air band sits at ~+1 dB; loud speech over a low-passed bed occurs nowhere else"},
            {"t": 175.86, "feature_note": "FILTER RE-OPEN ON THE FINAL LINE - mel-novelty GLOBAL MAXIMUM (1.000); air -8.7 -> +5.5 dB and 400-2000 Hz 25.8 -> 32.2 dB within 200 ms, with the loudest vocal in the track"},
        ],
    },
    "sections": [
        {"name": "intro", "kind": "intro", "from": B(0), "to": B(17), "note": "pad swell, beatless (1.654-20.575): dark until the first lead note at 8.835 draws one liquid blue line in, low; it rests, and the dot ROW arrives on the crest (15.775)"},
        {"name": "groove", "kind": "groove", "from": B(17), "to": B(25), "note": "sub entry 20.575 (anchor 0): the bass pulse + the melody's 8ths - the dot rows (8 -> 12 dots) scan on the LEAD, the sub swells them"},
        {"name": "buildA", "kind": "build", "from": B(25), "to": B(33), "note": "build stage 2 (30.174, +13 dB): 16 -> 20 -> 24 -> 28 dots, the row flies the room in a beat; Watts 1a / 1b cut the picture; the riser (38.500) is the bar -1; void on beat 3 of bar 32"},
        {"name": "drop1", "kind": "drop", "rank": 1, "from": B(33), "to": B(41), "note": "the BLOOM (no drum kit), bars 1-8: white X on the flat fan -> GREEN + the DOTTED CIRCLE bloom at the top; the bass owns the circles, the lead walks the pair; the dot-row radar scan carrier in bars 5-8; family THE DOTTED CIRCLES"},
        {"name": "drop1_body", "kind": "drop_body", "from": B(41), "to": B(49), "note": "the bloom's second phrase (the block-2 switch 49.373): two dotted circles, cyan, the green split; the crossed rings hero on the 1/8 bass roll; the white stab on the bass's last word; the cut with the sub"},
        {"name": "trench", "kind": "breakdown", "from": B(49), "to": B(57), "note": "the filtered breakdown: lasers cut with the sub at 58.972, one liquid line returns low on the snare run at 62.555 and holds; the bed carries the snare"},
        {"name": "buildB", "kind": "build", "from": B(57), "to": B(64), "note": "the line chops the gate on the snare 8ths (alternating heads), scans in x, splits into a converging short-line pair, desaturates to white; bar -1 bursts; the hiding dark before the void"},
        {"name": "void", "kind": "void", "from": B(64), "to": B(65), "note": "KEEPER 76.971: the engineered one-bar sub void - the lasers and the bed follow it (black on the keeper instant + a 2-beat void ending AT the slam)"},
        {"name": "drop2", "kind": "drop", "rank": 2, "from": B(65), "to": B(73), "note": "THE MAIN DROP (+48 dB), bars 1-8: the chop + scan drop. White X on the LOW fan -> RED; the BEAM LADDER chopped on every bass note, the crack chops the gate on alternating heads, kick x punches, wipes at 0.6, stairs, the unison beam row + the L/R split; family THE BEAM LADDER"},
        {"name": "drop2_body", "kind": "drop_body", "from": B(73), "to": T(96.96), "note": "the block-2 switch (87.742): two fans per head in CANON, pink; the dotted-8th ladder; the 92.800 KEEPER kill; the hero X on the wide fan, low; the un-cross on the kick; the exit into the re-slam's void"},
        {"name": "drop2b", "kind": "drop_body", "from": T(96.96), "to": B(94), "note": "the void (96.96) -> 97.370 re-hit on the DOT ROWS (the scan carrier: 12..28_dots chopped on the snare, x stairs / wipes every 2 bars, the seg16 river), the 105.769 / 106.969 kill doublet, the roll into the tape stop"},
        {"name": "tape_stop", "kind": "build", "from": B(94), "to": B(97), "note": "KEEPER 112.968 black; the 'silence' is a full-scale 16th tick train (lanes report 7.1): from 113.752 a white short line ticks with it - size stairs + x jumps per tick, gate chops on the 8ths, the triangle ALONE for the speech 114.974-116.123, the accelerating end on size / x, the pre-hit flash, the void 116.368 -> 116.568"},
        {"name": "restart", "kind": "drop", "rank": 3, "from": B(97), "to": B(105), "note": "THE RESTART SLAM (the largest step in the file) - the finale: white X -> YELLOW + the X-CROSS at the top; THE CROSSES chopped at 8ths (plus / x_cross / thin_plus = a cross that rotates by shape), spun opposed for the hero, canon, the kill doublet 122.568 / 123.768 with its own re-hit, "},
        {"name": "reprise", "kind": "drop_body", "from": B(105), "to": T(134.400), "note": "the reprise's second phrase: the rotating square under canon, the r3 two-colour fill, the two-stage kill 131.067 / 132.167 (KEEPER) -> the 133.180 EARLY re-hit on the hero X, the three-stab exit into 134.400"},
        {"name": "act2_close", "kind": "void", "from": T(134.400), "to": T(135.767), "note": "134.400 (measured): the low-pass closes - lasers cut; the room sinks"},
        {"name": "act3", "kind": "speech", "from": T(135.767), "to": T(175.364), "note": "the Watts monologue over a low-passed bed: 20 s of laser darkness, ONE arrival (the line at the longest sentence 154.924, low), sentence-cadence rests, the bed breathes on the real pauses"},
        {"name": "final_line", "kind": "speech", "from": T(175.364), "to": T(RELIGHT), "note": "KEEPER 175.860: the filter re-opens on the loudest line - the line blooms into the seg16 gradient (colour IS the show) - and when the last word lands at 179.612 the room goes DARK with it for 4.8 s. v2.3.1: the boundary is the RELIGHT (184.412), not the old 181.364, because v2.3's hole put 2.54 bars of black at the head of a section whose note promises a held gradient"},
        {"name": "outro", "kind": "outro", "from": T(RELIGHT), "to": T(191.0), "note": "184.412: the gradient line RETURNS out of the hole and DECAYS with the music - one monotone aperture ramp 0.40 -> 0.21 (48 bytes of CH8, a byte every ~138 ms) running until the button cuts it; the bed fades under it"},
        {"name": "tail", "kind": "ambient", "from": T(191.0), "to": T(202.246), "note": "191.050 the button: black on the cut; the reverb tail is dark"},
    ],
}

# ══════════════════════════════════════════════════════════════════════
# BAR 0 - THE PINS (never change)
# ══════════════════════════════════════════════════════════════════════
cue(B(0), "laser pin: arm", "lasers", "arm", {"on": True})
cue(B(0), "laser pin: dim 1.0 - a GATE, not a level (L3); never lower anywhere", "lasers", "dim", {"level": 1.0})
cue(B(0), "laser pin: the authored cue owns the beams for the whole show", "lasers", "cue", {"name": "authored"})
dim_state(B(0), "movers", 0.25, "bed: movers to %d %% (the user's decision) - never higher" % int(round(MOVER_BED * 100)))
dim_state(B(0), "ceiling", 0.25, "bed: ceiling to 25 % HARD - only strobe-class accents exempt")
dim_state(B(0), "triangle", 0.25, "bed: triangle to 25 % HARD")
cue(B(0), "floor: the look holds under exclusive authority; deep is the quietest", "look", "look", {"name": "deep"})
cue(B(0), "bed hue for the cold opening: voltage (blue)", "look", "palette", {"name": "voltage"})

# ══════════════════════════════════════════════════════════════════════
# S0  INTRO  bars 0-17  (1.654 -> 20.575, the pad swell, beatless)
# ══════════════════════════════════════════════════════════════════════
LEAD0 = 8.835                       # the first lead note (bar 7 slot 3, lvl 0.05)
CREST = 15.775                      # bar 13: the pad crests (the lead at 15.763, lvl 0.77)
state(T(LEAD0), "ATMOSPHERE: the pad alone is dark (patience is the look); the FIRST visible thing arrives with the first melody note (8.835): one thin blue LIQUID LINE, LOW (y 0.55 - the user's direction), size 0.22, wave 0.12, unison",
      unit="both", lit=True, pattern="line", color="c1", size=0.22, x=0.5, y=Y_LOW, angle=0.0,
      wave=0.12, flow=0.0, symmetry="unison", palette="cold")
lstep(T(12.234), "the line RESTS as the melody thickens (12.234, bar 10 - the lead's first 0.5-level phrase): lasers dark > 50 % of the intro; the crest brings them back", "lit", 0, round((CREST - 12.234) * 1000.0, 1))
state(T(CREST), "the CREST (15.775, bar 13, the lead at 0.77): the line has become a ROW OF DOTS (8_dots - the dots group; the line -> dots change hid in the rest), cyan, LOW (y 0.60), size 0.40 - the first scan field",
      unit="both", lit=True, pattern="8_dots", color="c2", size=0.40, y=0.60, wave=0.0, symmetry="unison")
cue(B(0), "bed: movers silhouette behind the booth (pose sky) under the pad", "movers", "pose", {"name": "sky"})
cue(B(0), "bed: movers ambient wash under the pose", "movers", "program", {"name": "ambient_wash"})
cue(B(0), "bed: ceiling starfield - a still sky under the pad", "ceiling", "program", {"name": "starfield"})
pattern(T(1.654), "bed: movers breathe 0.06-0.16 per 2 bars under the pad (a silhouette, not a look)",
        "movers", 2, 8, {"dim": {"base": 0.06, "hit": 0.16, "steps": bars_str("x-----------", "5-----------")}},
        vary={"cycle": ["A", "B", "A", "B"], "B": {"lanes": {"dim": {"steps": bars_str("7-----------", "x-----------")}}}})
pattern(T(1.654), "bed: ceiling breathes per 2 bars, low", "ceiling", 2, 8, {"dim": {"base": 0.06, "hit": 0.14, "steps": bars_str("x-----------", "4-----------")}})
onset_lane(B(7), "bed: the triangle flickers on one melody note in four (lead lane; the next note takes it back)", "triangle", 10, "lead", {"dim": {"base": 0.05, "hit": 0.18, "steps": "x_.."}})
cue(T(CREST), "bed: the crest - movers open to the bed level once", "movers", "step", {"dim": "dim", "value": 0.25, "dur_ms": 600})
for b in range(0, 17):
    plan(b, section="intro",
         statement={0: "DARK (the pad alone)", 7: "8.835: one blue LIQUID LINE, low (y 0.55), size 0.22 (the first melody note)", 10: "dark from 12.234 (the rest)", 13: "15.775 the CREST: a cyan ROW OF DOTS (8_dots), y 0.60, 0.40", 15: "the row swells to 0.56 on the lead's first full note"}.get(b, "line held" if 7 < b < 10 else "dark" if 10 <= b < 13 else "dot row held" if b > 13 else "dark"),
         ticks="-", gestures="-",
         bed="movers sky silhouette breathing 0.06-0.16; ceiling starfield breathing; triangle flickers on one melody note in four",
         why="Intro: atmospheric, dark > 50 % by law - the first light arrives with the first NOTE, not the pad; everything sits low in the band (the user's direction); the line -> dot row change hides in the rest so the build's scan field is already there when the sub enters")

# ══════════════════════════════════════════════════════════════════════
# S1  BUILD A  bars 17-33  (20.575 -> 39.773)   the dot rows scan on the LEAD
# ══════════════════════════════════════════════════════════════════════
SUB0 = 20.575                       # anchor 0: the sub entry (wub 20.561)
# ── v2.3 DYNAMIC RANGE (user, 2026-08-22) ────────────────────────────
# "the lasers should be somewhat de-emphasized during other parts of the show.
#  Think slower movement, calmer, gradients/tunnels/planes or off sometimes.
#  Then the bright fans, beams, chops and scanning come during the drops."
# The groove and build A used to run 2.62 and 3.33 laser ev/bar of melody-walked
# x ladders, wipes, flights, punches, yflip cuts and per-phrase breaths. They now
# run ONE sustained statement each, moved by SIZE over BARS (CH8 is the only
# truly continuous channel; the measured y ladder is choppy below 0.5 bytes per
# frame, so a slow Y drift would stutter - Y is kept for the BOUNCE), by a SEG16
# gradient, and by real DARKNESS: a two-bar hole ends the groove and the two
# Watts lines are played with the lasers OUT.
state(B(17), "SUB ENTRY (20.575, anchor 0) - the groove's ONE statement: the dot row becomes a PLANE (8_dots MIRROR x 0.30 - two rows at the same height, one per head, reading as one plane across the room), BLUE, size 0.50, low (y 0.62)",
      unit="both", lit=True, pattern="8_dots", color="c1", size=0.50, x=0.30, y=Y_FLAT, symmetry="mirror")
lstep(T(on("wub", 17, 0)), "groove: the plane BREATHES over TWO BARS, not on the beat - 0.50 -> 0.55 and back over 2.4 s from the sub's first pulse (20.561). Slow parameter movement is the direction's word for the quiet half", "size", 0.55, 2400, env=[32, 16, 48], onsets="wub")
state(T(23.037), "bar 19 (the lead at 23.037): the plane OPENS - x 0.22, the two rows walk apart ONE STATEMENT at a time (not a scan: the scanning is the drops' word)", unit="both", x=0.22)
lstep(T(24.239), "groove: the breath OUT over two bars - 0.50 -> 0.44 and back (the lead at 24.239)", "size", 0.44, 2300, env=[30, 16, 46], onsets="lead")
state(T(on("wub", 21, 0)), "bar 21 (25.382, the second sub pulse): the picture stops changing and the COLOUR starts - 12_dots on the SEG16 GRADIENT flowing forward at 0.06, the slowest flow in the file (a gradient is the direction's named calm vocabulary; the shape swap is same-class, legal in the light)", unit="both", pattern="12_dots", color="seg16", flow=0.06)
state(T(26.633), "bar 22 (the lead at 26.633): the gradient DOUBLES its flow to 0.14 - and for the bar and a half before the hole the ONLY thing moving in the room is the colour. CH3 is a speed byte: the FIXTURE runs the flow, so this costs the wire one byte and then nothing at all", unit="both", flow=0.14)
REST_G = 27.762
lstep(T(REST_G), "bar 23 (the lead at 27.762): THE GROOVE RESTS - lit:false for TWO FULL BARS, ending AT build A (30.174). The direction's real darkness: the build has to arrive out of a hole, not out of more light", "lit", 0, round((on("wub", 25, 0) - REST_G) * 1000.0, 1) - 1.0, onsets="lead")

# ── BUILD A body: bars 25-30. One statement, one swell, and the two Watts
#    lines played with the lasers OUT (the direction licenses "lasers off
#    entirely" for whole passages, and speech is the passage it names). The
#    last two bars - the riser - are the APPROACH and keep everything.
state(T(on("wub", 25, 0)), "BUILD A (30.171, build stage 2, +13 dB): the plane becomes ONE LONG ROW - 16_dots UNISON x 0.5 from both heads, cyan, 0.56. One statement for the whole build body; the flight, the wipe, the punches and the per-phrase breaths are gone (they were the build shouting louder than its own drop)",
      unit="both", pattern="16_dots", symmetry="unison", x=0.5, size=0.56, color="c2", flow=0.0)
lstep(T(on("wub", 25, 0)), "build A: ONE slow swell over TWO BARS - 0.56 -> 0.68 and back (the build breathes; it does not tick). v2.3.1 P1-3: the amplitude is the one the ROOM reads (31 bytes of CH8 = 12 % of full scale, the same depth as the groove's kept breath), NOT the +/-0.08 v2.3 re-priced it to in order to move `laser_byte_change_events_per_bar_median`; the envelope is stretched with it so every step stays a 1-byte ramp", "size", 0.68, 2400, env=[40, 6, 50], onsets="wub")
# Watts line 1a (31.300-33.414) and 1b (36.711-38.500): the lasers are OUT
lstep(T(31.300), "WATTS 1a (31.300-33.414): THE LASERS ARE OUT for the whole sentence - 2.11 s of room-dark. v2.2 answered every other syllable with a yflip cut; the direction says a speech passage is where the beams stop", "lit", 0, 2114)
state(T(33.30), "... the next picture is re-based INSIDE that darkness (20_dots MIRROR x 0.25, 0.60, BLUE) so nothing is seen changing", unit="both", pattern="20_dots", symmetry="mirror", x=0.25, size=0.60, color="c1")
lstep(T(33.414), "build A: the sentence has ended - the row returns and breathes DOWN over nearly three bars, 0.60 -> 0.48 and back (v2.3.1 P1-3: 31 bytes over 1.3 s of ramp, a byte every 42 ms - the amplitude the room reads, at the slow end)", "size", 0.48, 3200, env=[52, 16, 60])
state(T(on("lead", 30, 0)), "bar 30 (36.165, the lead on the downbeat): 24_dots, CYAN, x 0.30 - the densest row, and the last thing seen before the second sentence", unit="both", pattern="24_dots", color="c2", x=0.30)
state(T(35.033), "bar 29 (the lead at 35.033): the row picks up the SEG16 GRADIENT flowing at 0.10 - the build's last colour move before the voice. CH2 + CH3 are two static bytes and the FIXTURE animates the flow, so the last bar and a half of the build costs the wire two byte changes and reads as continuous motion", unit="both", color="seg16", flow=0.10)
lstep(T(36.711), "WATTS 1b (36.711-38.400): OUT again, 1.69 s - the room is dark when the riser breaks it", "lit", 0, 1689)
# bar -1: the riser (38.500, measured) + the kicks of bar 32
RISER = 38.500
state(T(RISER), "bar -1 (the riser, 38.500): 28_dots, the gradient stops (white is a stab, not a statement - so BLUE desaturated by the white stabs); MIRROR x 0.30, size 0.56, flat at y 0.62", unit="both", pattern="28_dots", color="c1", flow=0.0, x=0.30, size=0.56)
burst(B(32, 0), "bar -1 beat 1: 5 Hz burst, 250 ms (the 8th-rate burst the brief gives a 3-beat bar)", hz=5.0, ms=250)
lstep(B(32, 0), "bar -1: white stab (4 frames) under the burst", "color", "white", 100)
size_stab(T(on("kick", 32, 2)), "bar -1: the riser's first kick (38.745) -> the rows swell 0.56 -> 0.80", 0.80, 150, [0, 1, 4], onsets="kick")
pchop(T(on("kick", 32, 2)), "bar -1 (v2.3.1 P1-2): the riser's first kick THINS THE ROW - 28_dots -> 20_dots for 200 ms and back. This is the word the deleted fan bounce was reaching for, in the one channel pair the aperture cannot smother: the dot COUNT is build A's own language (8 -> 12 -> 16 -> 20 -> 24 -> 28 as it climbs) and a count change is the whole picture, not 7 % of the Y band", "20_dots", 200, onsets="kick")
pchop(T(on("kick", 32, 5)), "bar -1 (v2.3.1 P1-2): the second kick (39.102) thins it again, to 16_dots, under the contraction - the row loses dots and aperture together and the room shrinks into the void", "16_dots", 200, onsets="kick")
# v2.3.1 P1-2 (critic_angst_v3): the RISER FAN BOUNCE PAIR IS DELETED. Measured on
# the wire, both riser bounces moved CH14 by 9 bytes while the co-located aperture
# words swung CH8 by 59 and 66 bytes in the SAME frames - 7 % of the fixture's manual
# Y range under 23 % of the aperture, so the eye read the aperture and the vertical
# nod was invisible. RL-BRIEF is explicit that the fan bounce is a DROP primitive;
# the show now carries ONE clean three-beat bounce statement (the drop-1 pulse at
# 97.700 / 98.100 / 98.500, where CH8 is parked at 142 with swing 0 and CH1 is lit for
# all 9 frames) instead of one clean one and two smothered ones. The riser keeps its
# own words - the swell to 0.80, the black stab and the contraction into the void.
black(T(on("kick", 32, 4)), "bar -1 beat 2: BLACK STAB on the kick at 38.989 (the template's beat-2 black)")
lstep(T(on("kick", 32, 5)), "bar -1: the kick at 39.102 -> the rows CONTRACT to 0.30 and HOLD to the void (the room is as small as it gets)", "size", 0.30, 270, env=[0, 10, 0], onsets="kick")
V1 = tb(32, 8) - 0.010              # the void is a whole beat + a frame (>= 1 beat for the hiding rule)
T1 = tb(33)                         # 39.7734: DROP 1 on the bar line (annex: -0 ms)
lstep(T(V1), "THE VOID before DROP 1: beat 3 of bar 32 (39.363 -> 39.773, a beat and a frame), ending AT the bloom (the white hit's own lit 1.0 re-lights)", "lit", 0, round((T1 - V1) * 1000.0, 1) - 1.0)
void_bed(V1, T1, "drop1")
state(T(T1 - B16), "DROP 1 scene, built BEHIND the void: CROSSED WIDE FAN (geo 158 - flat, so it can slam at size 1.0 at y 0.70), cyan, size 0.66 (the CH4/CH5 change hides here)",
      unit="both", lit=True, pattern="wide_fan", color="c2", size=0.66, x=0.25, y=Y_MID, wave=0.0, flow=0.0,
      yflip=0, symmetry="crossed", palette="verdant")
cue(B(17), "bed: movers hand the aim back to the program - they keep moving", "movers", "pose", {"name": "auto"})
cue(B(17), "bed: movers lazy ballyhoo - slow, never a static bed", "movers", "program", {"name": "lazy_ballyhoo"})
cue(B(17), "bed: ceiling depth_wave - the room breathes front-to-back with the sub", "ceiling", "program", {"name": "depth_wave"})
# v2.3 DYNAMIC RANGE: 2 reps, not 4 - the bar-line pulse belongs to the GROOVE; build A's
# bed is the step-down chase alone, so the calm build stays laser-primary (L2) with a
# quarter of the events it used to carry
pattern(B(17), "bed: movers pulse on the sub's bar line every 4 bars (and back) - the GROOVE only", "movers", 4, 2,
        {"dim": {"base": 0.12, "hit": 0.25, "steps": bars_str("x---_.......", "............", "............", "............")}},
        vary={"cycle": ["A", "B", "A", "B"], "B": {"lanes": {"dim": {"steps": bars_str("............", "............", "x---_.......", "............")}}}})
pattern(B(17), "bed: triangle = the sub pulse, once (the groove's own 8 bars)", "triangle", 8, 1,
        {"dim": {"base": 0.05, "hit": 0.25, "steps": bars_str("x-------_...", "............", "............", "............", "............", "............", "............", "............")}})
cue(B(25), "bed: ceiling charge (the riser program)", "ceiling", "program", {"name": "charge"})
cue(B(25), "bed: movers crossover - the beams trade sides under the scan", "movers", "program", {"name": "crossover"})
pattern(B(31), "bed: movers step down 0.25 -> 0.10 over the last 2 bars (the approach subtracts)", "movers", 2, 1,
        {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x-----------", "4-----------")}})
pattern(B(31), "bed: ceiling 0.25 -> 0.10 over the last 2 bars, holds 0.10 for the void", "ceiling", 2, 1,
        {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x-----------", "4-----------")}})
for b in range(17, 33):
    plan(b, section="buildA",
         statement={17: "SUB ENTRY 20.575: the PLANE - 8_dots MIRROR x 0.30, BLUE, 0.50, y 0.62", 19: "the plane OPENS: x 0.22 (23.037)", 21: "12_dots on the SEG16 GRADIENT, flow 0.06 (25.382)", 22: "flow 0.14 - only the colour moves", 23: "27.762 THE HOLE: lit:false for TWO BARS, ending AT build A", 25: "16_dots UNISON x 0.5, 0.56 (build stage 2, 30.171)", 26: "WATTS 1a: lasers OUT (31.300-33.414)", 28: "20_dots MIRROR x 0.25, 0.60, BLUE - re-based inside the dark", 29: "the SEG16 gradient returns, flow 0.10 (35.033)", 30: "24_dots CYAN x 0.30 (36.165)", 31: "WATTS 1b: lasers OUT (36.711-38.400)", 32: "bar -1: 28_dots, gradient off, white stabs; VOID beat 3"}.get(b, "held"),
         ticks=("v2.3 CALM: ONE slow size breath per phrase over TWO BARS (0.50 <-> 0.55 / 0.44), nothing on the beat  [KEEP LIST: untouched]" if b < 21 else
                "-  (the gradient flows: CH2 + CH3 are static bytes, the FIXTURE animates them)" if b < 25 else
                "ONE slow swell over two bars, 0.56 -> 0.68 (v2.3.1 P1-3)" if b == 25 else
                "-  (the lasers are OUT for the sentence)" if b in (26, 27, 31) else
                "ONE slow breath down, 0.60 -> 0.48 (v2.3.1 P1-3)" if b < 30 else
                "-" if b < 32 else
                "kicks -> swell 0.56 -> 0.80 + a dot-count chop, black stab, the contraction to 0.30 + a second chop (v2.3.1: the two riser FAN BOUNCES are deleted and answered with the dot count - P1-2)"),
         gestures={23: "the two-bar HOLE", 26: "the Watts 1a hole (1.76 bars)", 31: "the Watts 1b hole (1.41 bars)", 32: "5 Hz burst + white stab (beat 1), the swell + a 28->20_dots chop on the kick 38.745, black stab (38.989), the contraction + a 28->16_dots chop (39.102), VOID (39.363)"}.get(b, "-"),
         bed=("movers lazy_ballyhoo + a bar-line pulse per 4 bars (the GROOVE's own, 2 reps not 4); ceiling depth_wave; triangle sub pulse once" if b < 25 else "movers crossover, stepping down 0.25 -> 0.10 over the last 2 bars; ceiling charge, stepping to 0.10; void = all three dark (state) + blackout"),
         why={17: "v2.3 DYNAMIC RANGE: the groove was 2.62 laser ev/bar of melody-walked x ladders and per-phrase breaths and 100 % lit with no rest at all. It is now ONE sustained statement moved by SIZE over BARS and by a SEG16 gradient whose motion the FIXTURE generates (CH3 is a speed byte - it costs the wire nothing), and it ends in two full bars of darkness so the build arrives out of a hole",
              23: "the direction: 'a laser rest of 2+ bars is a legitimate section choice'. This is the first one",
              25: "build A's BODY was 3.33 laser ev/bar - a build louder than the drop it announces. The flight, the wipe, the lead punches and the yflip lane are gone; one statement per phrase, one breath per phrase, and the two Watts lines played with the beams OUT",
              26: "'lasers off entirely is licensed for whole passages - the Watts speech'. v2.2 answered every other syllable with a yflip cut; the room now stops for the voice and the bed carries it",
              32: "the APPROACH is exempt and keeps everything: burst + white stab -> the swell and the dot-count chop on the riser's kick -> black -> the contraction and its chop -> one beat of VOID. A build that arrives from 0.67 ev/bar reads bigger than one that arrives from 3.33"}.get(b, "the dot rows densify 8 -> 12 -> 16 -> 20 -> 24 -> 28 as the build climbs: the dot count IS the build, and it is carried by STATEMENTS, which cost the density laws nothing and the room everything"))

# ══════════════════════════════════════════════════════════════════════
# DROP 1  bars 33-49  rank 1   THE BLOOM - palette verdant (c1 green, c2 cyan)   family THE DOTTED CIRCLES
# ══════════════════════════════════════════════════════════════════════
SZ_UP = [0.74, 0.80, 0.86, 0.92, 0.97]                    # a flat carrier pumps UP
SZ_DN = [0.42, 0.38, 0.34, 0.30, 0.26]                    # a tall carrier at the cap 0.50 pumps DOWN
SZ_DN_HI = [0.35, 0.32, 0.29, 0.26, 0.23]                 # a tall carrier at Y_HI (cap 0.42, size 0.41) pumps DOWN
# revise_angst P1-4 b: every rung crosses a VISIBLE boundary - one circle / two circles / a half / a quarter / a
# circle with bright points - never two circles that differ only by dot spacing
SH1 = {"wub": ["two_dotted_circles", "dotted_semicircle", "circle_with_points", "dotted_quarter_circle"]}
SH1_ROW = {"wub": ["8_dots", "dashed_line"]}               # the SPARSE rows (drop 1's field: 8 / 12 dots) and the line class's dashes; 2b owns the dense rows (16 / 20 / 24 / 28) - no row in common
SH1_ROW2 = {"wub": ["12_dots", "line_with_endpoints"]}
SH1_C = {"wub": ["dotted_circle", "dotted_semicircle", "circle_with_points"]}
SH1_D = {"wub": ["two_dotted_circles", "dotted_semicircle", "finer_dotted_circle"]}
gesture(B(33), "IMPACT DROP 1 (39.773, the BLOOM - a swell, placed by the 16-bar chain): WHITE crossed hit, 4 LIT frames, size 1.0 on the flat wide fan at y 0.70", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T1 + 0.100), "+100 ms: COLOUR SNAP - GREEN arrives (the build was blue / cyan / white) and THE BLOOM: a DOTTED CIRCLE (dots 212 - the dots group, a tall shape) at the TOP of the band at its cap 0.50; the X becomes MIRROR x 0.75 (the same bytes) so the un-cross can ramp",
      unit="both", color="c1", pattern="dotted_circle", size=0.50, y=Y_TOP, symmetry="mirror", x=0.75)
uncross(T(T1 + 0.200), "r1: the cross is NOT held - UN-CROSS from +200 ms over one beat (0.40 span): the rings open into a pair", beats=1.01, span=0.40,
        land_label="the un-cross lands: MIRROR x 0.35 (the ramp's end, no jump)")
hand_stabs(33, [(2.9, "kick", 0.36), (5.4, "kick", 0.32)],
           "bar 1 of DROP 1: the quiet kicks at 40.06 and 40.31 pump the rings DOWN from the cap (the only kit in the drop; the 40.208 kick between them is under the floor)")
gesture(T(on("lead", 33, 5.7)), "bar 1: the lead at 40.339 (lvl 0.99) - a CYAN stab (4 frames): the melody flashes the rings", "color_snap", color="c2", frames=4)
pchop(T(on("wub", 33, 7.3)), "bar 1 (r1): the family announced - SHAPE CHOP dotted_circle -> TWO DOTTED CIRCLES on the wub at 40.501 (an 8th, 200 ms)", "two_dotted_circles", onsets="wub")
black(B(33, 10), "bar 1 slot 10 (the verified off-beat): BLACK STAB, 3 frames")
black(B(38, 10), "bar 38 slot 10 (the off-beat, after the rest): BLACK STAB, 3 frames - the rows blink between scans")
burst(B(34, 0), "bar 2 beat 1: the template's gate stab - 6 Hz, 200 ms (the accent of a 3-beat bar is beat 1, so the stab lands here) on the sustaining sub", hz=6.0, ms=200)
bar1_bed(T1, "drop1", "prism_rake", "beat_bloom", pal="jungle")
# the ride
state(T(on("lead", 35, 1)), "statement bar 3 (on the lead, 42.225): CARRIER A - the rings at x 0.32 (position every 2 bars), 0.50 at the top", unit="both", x=0.32)
wipe(T(tb(34, 4) + 0.08), "gesture bar 2 beat 2: WIPE-THROUGH - the rings travel THROUGH each other at the measured 0.6 span (bar 34 has no onsets: the geometry is the event)", beats=1.01, span=0.6)
black(T(tb(34, 8) + 0.06), "bar 2: black stab (3 frames) hides the wipe's snap back on beat 3")
pattern(B(34), "r1 L/R colour split: L goes CYAN for 2 beats in every 6 against R green (T4, per 2 beats) - bars 34-36", "lasers", 2, 1,
        {"color": {"unit": "L", "tokens": {"a": "c2"}, "steps": ["a-------....", "....a-------"]}})
stairs_rt(B(35, 4.7), "gesture bar 3 beats 2-3: ROUND-TRIP STAIRS - the rings converge 0.32 -> 0.68 (through centre) and re-open (a sweep in every bar of the bloom)", 0.36, beats=1.0)
stairs_rt(B(36, 1.5), "gesture bar 4 slot 1.5: ROUND-TRIP STAIRS - the rings converge through centre and re-open (one gesture, no black)", 0.36, beats=1.0)
# bars 37-40: the dot-ROW scan carrier (cross-class: tall -> line, hidden in a dark window inside the bass roll's tail)
SWR = 44.05
swap_window(SWR, 0.402, 44.30, "CARRIER B bars 37-40 (inside the dark, the bass roll's tail): 12_DOTS MIRROR x 0.20 - TWO sparse rows of dots at the walls, LOW (y 0.62), size 0.70, green - drop 1's dot-field scan (the SPARSE rows 8 / 12 / 16; 2b owns the dense ones, and its radar is the unison pan - here the rows pass THROUGH each other)",
            pattern="12_dots", symmetry="mirror", x=0.20, y=Y_FLAT, size=0.70, color="c1")
stairs_rt(B(37, 1.6), "the DOT-FIELD SCAN bar 37 slot 1.6: ROUND-TRIP - the two rows walk in to centre (0.20 -> 0.50) and back out (one gesture, no black)", 0.30, beats=1.0)
stairs_rt(B(38, 3.8), "the DOT-FIELD SCAN bar 38 beats 2-3: ROUND-TRIP - the rows walk in 0.20 -> 0.50 (they meet at centre) and walk back out", 0.30, beats=1.0)
pchop(T(on("wub", 37, 0)), "bar 37 (44.553, the bass on the downbeat, lvl 0.62): the rows SWITCH 12_dots -> the DASHED LINE (the line class's other word) for an 8th as they start to scan", "dashed_line", onsets="wub")
size_stab(T(on("wub", 37, 0)), "bar 37 (44.553): ... and swell 0.70 -> 0.92 on the same note", 0.92, 200, [0, 2, 6], onsets="wub")
lstep(T(tb(37, 8.8)), "bar 37 slot 8.8 (the bar is empty after its downbeat): the rows BREATHE 0.70 -> 0.84 and back", "size", 0.84, 300, env=[4, 4, 4])
state(B(39), "statement bar 39: 8_DOTS (same-class, in the light - the sparsest row; 2b owns 16+), CYAN - the colour event of the scan", unit="both", pattern="8_dots", color="c2")
wipe(B(39, 1.2), "the DOT-FIELD SCAN bar 39 slot 1.2: the rows fly THROUGH each other again (0.6), blink, return", beats=1.01, span=0.6)
black(T(tb(39, 1.2) + 1.01 * BEAT - 0.03), "... black stab (3 frames) hides the sweep's snap back")
stairs_rt(B(40, 1.2), "the DOT-FIELD SCAN bar 40 slots 1-9: ROUND-TRIP - the rows walk in to centre and back out (no snap, no black)", 0.30, beats=1.0)
# bars 41-44: back to the circles (line -> tall: hidden); CYAN pair - at Y_HI 0.84 (cap 0.42): revise_angst P1-3 b, the
# tall CARRIERS of the second halves sit one step under the top so the top of the picture lands lower; the blooms
# (bar 1) and the heroes keep the top
SWB = 49.38                                               # the hiding window 49.38 -> 49.78 (>= 1 beat) - the swap lands on the phrase's first bass notes
swap_window(SWB, 0.405, 49.70, "CARRIER C bars 41-44 (inside the dark, across the block-2 switch 49.373): TWO DOTTED CIRCLES (dots 160) MIRROR x 0.28 at Y_HI 0.84 (one step under the top: cap 0.42, size 0.41 - the top of the picture lands a third of a band lower than at the top), CYAN",
            pattern="two_dotted_circles", symmetry="mirror", x=0.28, y=Y_HI, size=cap_size(Y_HI), color="c2")
pattern(B(42), "r1 L/R colour split: L goes GREEN for 2 beats in every 6 against R cyan - bars 42-43", "lasers", 2, 1,
        {"color": {"unit": "L", "tokens": {"a": "c1"}, "steps": ["a-------....", "....a-------"]}})
stairs_rt(B(41, 4.4), "gesture bar 41 beats 2-3: ROUND-TRIP STAIRS - the circles converge 0.28 -> 0.66 and re-open (from the statement's x: no jump)", 0.38, beats=1.0)
wipe(T(tb(42, 0) + 0.05), "gesture bar 42 (50.573, the downbeat - the bar has one lead note): WIPE-THROUGH 0.6 - the circles pass through each other", beats=1.01, span=0.6)
black(T(tb(42, 4) + 0.01), "bar 42: black stab hides the wipe's snap back")
state(B(43), "statement bar 43: UNISON x 0.5 - the two heads draw the two circles on top of each other, one picture (the symmetry word of the second phrase)", unit="both", symmetry="unison", x=0.5)
chain(B(43, 0), "gesture bar 43: a THREE-BEAT SWEEP - the circles pan 0.50 -> 0.20, fly 0.20 -> 0.80 across the room (0.6 span/beat) and return to 0.50 (one bar of scanning from the statement's x, landing on it: no jump, no snap, no frame of base between the legs)",
      [(0.76, 0.20), (1.01, 0.80), (1.2, 0.50)])
split(B(44, 0), "gesture bar 44 beat 1: SPLIT - the two circles divide, L to 0.90 and R to 0.10 (unison's per-unit macro)", beats=1.01, span=0.40)
black(T(tb(44, 0) + 1.01 * BEAT - 0.03), "bar 44: black stab hides the split's snap back")
lstep(T(tb(44, 9)), "bar 44 slot 9 (the music rests): the circles BREATHE 0.41 -> 0.32 and back", "size", 0.32, 300, env=[4, 4, 4])
lstep(T(tb(42, 8.5)), "bar 42 slot 8.5 (the bar has one lead note): the circles BREATHE 0.41 -> 0.34 and back", "size", 0.34, 250, env=[3, 4, 3])
lstep(T(tb(46, 10.2)), "bar 46 slot 10.2 (the roll's tail): the crossed rings BREATHE 0.50 -> 0.40 and back", "size", 0.40, 250, env=[3, 4, 3])
lstep(T(tb(41, 8) + 0.03), "bar 41 beat 3 (the music rests): the circles BREATHE - 0.41 -> 0.31 and back over 300 ms", "size", 0.31, 300, env=[4, 4, 4])
lstep(T(tb(45, 5)), "bar 45 slot 5 (the bar before the bass roll is empty): the crossed rings BREATHE - 0.50 -> 0.40 and back", "size", 0.40, 300, env=[4, 4, 4])
black(T(tb(45, 8) + 0.03), "bar 45 beat 3: black stab (3 frames) - the rest before the roll")
lstep(T(tb(47, 5)), "bar 47 slot 5 (between the roll's bass notes): the rings BREATHE 0.50 -> 0.40 and back", "size", 0.40, 250, env=[3, 4, 3])
gesture(T(on("lead", 45, 0) + 0.04), "bar 45 (54.195, a frame after the lead on the downbeat): R SOLO half a beat (L dark) - the stereo alternation into the hero", "solo", unit="R", beats=0.5)
lstep(T(on("wub", 40, 11.3)), "bar 40: the pickup's second bass note (49.351) punches the rows 0.20 -> 0.38 (the chop on its first note is still held)", "x", 0.38, 80, onsets="wub")
# bars 45-48: the HERO - the rings CROSS (crossed is reserved for impacts and hero bars) at the TOP; the 1/8 bass roll chops them
state(T(on("lead", 45, 0)), "HERO bars 45-48 (on the lead, 54.155): the rings CROSS - crossed x 0.25 (L 0.75 / R 0.25), DOTTED CIRCLE, GREEN, back at the TOP at 0.50 (a hero moment: the cut rides the symmetry change); bed ducks",
      unit="both", symmetry="crossed", x=0.25, pattern="dotted_circle", color="c1", y=Y_TOP, size=0.50)
stairs_rt(B(45, 4.3), "gesture bar 45 beats 2-3: ROUND-TRIP under crossed - the X CLOSES (0.25 -> 0.45: L 0.75 -> 0.55, R 0.25 -> 0.45) and re-opens", 0.20, beats=1.0)
burst(T(on("wub", 46, 1)), "bar 46 (the 1/8 bass roll starts, 55.522): 6 Hz burst 250 ms on the X", hz=6.0, ms=250)
stairs_rt(B(46, 4.6), "gesture bar 46 beats 2-3: the X closes and re-opens under the roll", 0.20, beats=1.0)
state(T(on("wub", 47, 2)), "statement bar 47 (the wub at 56.782): the crossed rings narrow - x 0.30 (position every 2 bars)", unit="both", x=0.30)
stairs_rt(B(47, 4.2), "gesture bar 47 beats 2-3: the X closes (0.30 -> 0.48) and re-opens", 0.18, beats=1.0)
stairs_rt(T(tb(48) + 0.03), "gesture bar 48 beats 1-2: the X closes and re-opens one last time before the cut", 0.18, beats=1.0)
gesture(T(on("lead", 48, 2.6)), "bar 48: the lead at 58.035 - CYAN stab (4 frames) before the last bass word", "color_snap", color="c2", frames=4)
lstep(T(on("wub", 48, 7.7)), "bar 48: the bass's last word (58.54, lvl 0.78) - WHITE stab, 4 frames", "color", "white", 100, onsets="wub")
size_stab(T(on("wub", 48, 7.7)), "... and the rings contract to 0.26 on it (DOWN from the cap)", 0.26, 150, [0, 1, 5], onsets="wub")
black(T(on("wub", 48, 11)), "bar 48: black stab on the wub at 58.868 - the last 8th before the cut")
W1 = emit_ride("drop1", tb(34), tb(49), sizes=SZ_DN,
               quiet_wub=0.10, budget=60, snare_cycle="c", punch=(0.18, -0.18, 0.22),
               gate_busy=[(tb(34), tb(34) + 0.4), (on("wub", 46, 1), on("wub", 46, 1) + 0.4)],
               dark_spans=[(SWR, SWR + 0.402), (SWB, SWB + 0.405)], wub_cycle="p", ladder=True, max_hold=1.5 * BEAT, lead_rungs=0.75, sweep_answers=False,
               shapes=[(tb(34), SWR, SH1), (SWR, tb(39), SH1_ROW), (tb(39), SWB, SH1_ROW2), (SWB, on("lead", 45, 0), SH1_C), (on("lead", 45, 0), tb(49), SH1_D)],
               size_override=[(SWR, SWB, SZ_UP), (SWB, on("lead", 45, 0), SZ_DN_HI)])
lead_punches("drop1", tb(34), tb(49), lvl_min=0.75, x_busy=[(SWR - 0.05, SWR + 0.5), (SWB - 0.05, SWB + 0.5)], max_per_bar=2)
emit_rests("drop1", tb(33), tb(49), W1, solo_first="L", prefer_solo=True, avoid=[(tb(33), tb(34, 1)), (SWR - 0.1, SWR + 0.6), (SWB - 0.1, SWB + 0.6), (tb(34, 4) - 0.1, tb(34, 9)), (on("lead", 45, 0) - 0.1, on("lead", 45, 0) + 0.3), (tb(48, 5), tb(49, 1))])
ride_bed(34, 7)
ride_bed(41, 4, tri=False)
pattern(B(41), "bed: triangle heartbeat - a 16th on 1 every 4 bars (thin: the lasers keep >= 60 % of the phrase)", "triangle", 4, 1,
        {"dim": {"base": 0.06, "hit": 0.25, "steps": bars_str("x_..........", "............", "............", "............")}})
hero(on("lead", 45, 0), tb(49), "the crossed rings, bars 45-48", led="depth_wave", b0=45, nbars=4)
# v2.3 DYNAMIC RANGE: no program change inside drop 1 - `prism_rake` is the SILHOUETTE pass
# and it holds the prism (set_prism(True, rotate=0.3) on every front head) for all 8 bars;
# swapping to ping_pong here would disengage the one wheel the direction asks for.
cue(B(37), "bed: ceiling charge under the scan (program change every <= 4 bars)", "ceiling", "program", {"name": "charge"})
cue(B(41), "bed: ceiling row_tide (program change every <= 4 bars)", "ceiling", "program", {"name": "row_tide"})
drop_movers_off(tb(41), "drop1_body")
cue(B(41), "bed: movers scatter chase - the heads keep MOVING behind the closed dimmer, so the drop-2 silhouette walks in already in motion", "movers", "program", {"name": "scatter_chase"})
plan(33, section="drop1 (r1)", statement="scene CROSSED cyan WIDE FAN low (behind the void) -> WHITE crossed 4 LIT fr at 1.0 -> GREEN + the DOTTED CIRCLE BLOOM at the top (0.50) at +100 ms -> un-cross at once (r1: one both-ramp 0.75 -> 0.35)",
     ticks="hand-authored ON the onsets: the two quiet kicks pump the rings DOWN (40.06 / 40.31 - the 40.208 between them is under the floor), the lead flashes cyan (40.339), the wub at 40.501 is the first SHAPE CHOP (dotted_circle -> finer_dotted_circle, an 8th)",
     gestures="white_hit, UN-CROSS (+200 ms, 0.6 span/beat), cyan stab, shape chop, black stab (slot 10), 6 Hz burst on bar 2 beat 1",
     bed="void dark (state) -> movers to the SILHOUETTE (0.04) + prism_rake + pose AUTO; ceiling WHITE POP + beat_bloom, rests 0.10 from +400 ms; triangle dips; hue jungle",
     why="THE DROP TEMPLATE (3/4): void -> white X on the flat fan (safe at 1.0, low) -> colour + the bloom at the top where a tall shape's cap is 0.50 -> the bass owns the rings -> black on the off-beat -> the gate stab on bar 2's beat 1; r1's word is the un-held cross; the family (the dots group) is announced in bar 1")
for b in range(34, 49):
    plan(b, section="drop1 (r1)" if b < 41 else "drop1_body",
         statement={35: "CARRIER A: rings x 0.32 (position every 2 bars), L cyan / R green split per 2 beats (34-36)", 37: "CARRIER B (in the dark, 44.30): 12_DOTS MIRROR x 0.20 - two SPARSE rows at the walls, LOW (y 0.62), 0.70, green: drop 1's dot-field scan (the sparse rows 8 / 12 + the line class's dashes; 2b owns 16-28)", 39: "8_DOTS, CYAN (the sparsest row)", 41: "CARRIER C (in the dark): TWO DOTTED CIRCLES mirror x 0.28 at Y_HI 0.84 (cap 0.42, size 0.41 - one step under the top, P1-3), CYAN; L green split (41-44)", 45: "HERO: the rings CROSS (x 0.25), green, back at the TOP at 0.50, bed ducks (its own chase)"}.get(b, "held"),
         ticks=("EVERY bass note is a RUNG - the shape switches (two circles / a half / a quarter / the circle with points: every rung a visible boundary) and HOLDS to the next note or returns after 1.5 beats (the bloom is sparse: a rung reads as a chop-and-return); the LEAD, where no kit sits on it, switches the shape too (revise_angst P0-1: the melody carries the bloom's rhythm); a refused rung is a stab DOWN from the cap" if b < 37 else
                "the rows SCAN (a round trip or a wipe in every bar); the bass RUNGS the row 12 -> 8 dots / the dashed line (the line class's word), the lead rungs too (44.632, 47.218); 44.553: the row switches to the dashed line AND swells on the downbeat" if b < 41 else
                "bass -> rungs among dotted_circle / dotted_semicircle / circle_with_points held to the next note, stabs DOWN between; the lead rungs where it is alone" if b < 45 else
                "the 1/8 bass roll (bar 46) rungs two circles / a half / the finer circle at 8ths; stabs DOWN between; bar 48: white stab + contraction on the last word, black on 58.868"),
         gestures={34: "WIPE-THROUGH 0.6 (beat 2) + black stab", 35: "cyan stab on the lead; ROUND-TRIP STAIRS 0.32 -> 0.68 -> 0.32 (one gesture, 2-frame steps)", 36: "ROUND-TRIP STAIRS (the rings converge and re-open; no black needed)", 37: "ROUND-TRIP: the rows walk in to centre and back out", 38: "ROUND-TRIP STAIRS; black stab (slot 10)", 39: "WIPE-THROUGH 0.6 + black stab", 40: "ROUND-TRIP STAIRS; the hiding window 49.38", 41: "ROUND-TRIP STAIRS 0.28 -> 0.66", 42: "WIPE-THROUGH 0.6 (downbeat) + black stab, green stab (lead)", 43: "a THREE-BEAT SWEEP chain: pan 0.5 -> 0.2, fly 0.2 -> 0.8, return to 0.5 (no jump, no seam)", 44: "SPLIT to the walls + black stab", 45: "R SOLO on the lead; ROUND-TRIP under crossed (the X closes and re-opens)", 46: "6 Hz burst on the roll; ROUND-TRIP", 47: "L SOLO; ROUND-TRIP", 48: "ROUND-TRIP; cyan stab, WHITE stab + contraction (58.54), black stab (58.868)"}.get(b, "-") + " · rest in the music's gap (1 per 2 bars)",
         bed=("bed DUCKED (state) under the crossed rings" if b >= 45 else "movers DIP chase (2-beat cycle) + center_bloom / ping_pong / scatter_chase; ceiling rests 0.10, pulses on 1 every other bar; triangle heartbeat"),
         why={34: "bar 2 of a bloom with no kit: the geometry is the event - the rings pass through each other", 37: "change the CARRIER every 4 bars: the dots group has a flat member (the row), so the middle of the bloom is a SCAN, low in the band, at 0.48 span/beat", 41: "the 8-bar switch (v1's block-2 statement, 49.373) with the 4-bar colour event: two circles per head, cyan", 45: "crossed is reserved for impacts and hero bars: the rings cross for the last four bars and the 1/8 bass roll chops them at 8ths", 48: "the exit: the bass's last word is a white stab + a contraction, then the cut with the sub at 58.972"}.get(b, "ride: every bass note answered on the sound; a distinct shape family (dotted circles) chopped at 8ths, never faster than the 150 ms floor"))

# ══════════════════════════════════════════════════════════════════════
# TRENCH  bars 49-57  (58.972 -> 68.571, breakdown)   one line, low; the bed carries the snare
# ══════════════════════════════════════════════════════════════════════
T49 = tb(49)
LINE_T = on("snare", 52, 0)                               # 62.555: the snare run x.x.x.x.x
lstep(T(T49), "EXIT: the sub is cut (58.972) - the lasers cut WITH it, on the downbeat, and stay out 3.6 s", "lit", 0, round((LINE_T - T49 + 0.02) * 1000.0, 1))
state(T(LINE_T), "the TRENCH: on the snare run (62.555) ONE liquid LINE returns, LOW (y 0.55), BLUE, size 0.26, wave 0.10, unison - the bookend of the intro (the circle -> line change hid in the dark)",
      unit="both", lit=True, pattern="line", color="c1", size=0.26, x=0.5, y=Y_LOW, wave=0.10, flow=0.0, symmetry="unison", yflip=0, palette="trench")
state(T(on("snare", 55, 0)), "bar 55 (66.157): the line turns CYAN as the air opens", unit="both", color="c2")
cue(B(49), "bed hue voltage under the blue line", "look", "palette", {"name": "voltage"})
cue(B(49), "bed: movers breakdown drift (they keep moving, low)", "movers", "program", {"name": "breakdown_drift"})
cue(B(49), "bed: ceiling embers", "ceiling", "program", {"name": "embers"})
pattern(B(49), "bed: movers hold one bar dark with the cut, then a low bed", "movers", 1, 1, {"dim": {"base": 0.0, "hit": 0.12, "steps": "0-------x---"}})
pattern(B(49), "bed: ceiling dark a bar, then embers at 0.08", "ceiling", 1, 1, {"dim": {"base": 0.0, "hit": 0.08, "steps": "0-------x---"}})
onset_lane(B(50), "bed: the ceiling takes the filtered SNARE - a pulse to 0.22 on every other crack, back on the next (snare lane)", "ceiling", 7, "snare", {"dim": {"base": 0.08, "hit": 0.22, "steps": "x_"}})
pattern(B(50), "bed: triangle heartbeat on the bar line, every other bar", "triangle", 2, 4, {"dim": {"base": 0.05, "hit": 0.22, "steps": bars_str("x_..........", "............")}})
for b in range(49, 57):
    plan(b, section="trench", statement={49: "CUT to black with the sub (58.972)", 52: "62.555: one blue LIQUID LINE, low (y 0.55), 0.26", 55: "cyan"}.get(b, "dark" if b < 52 else "line held"),
         ticks="-", gestures="-", bed="movers breakdown_drift low; the ceiling pulses on every other filtered snare; triangle heartbeat per 2 bars",
         why="Breakdown: <= 0.8 laser ev/bar by law and a full laser-dark bar per 16 - the emptiness is the tension; the line comes back LOW (the user's direction) as a bookend of the intro; the snare belongs to the bed")

# ══════════════════════════════════════════════════════════════════════
# BUILD B  bars 57-64  (68.571 -> 76.971)   the line chops the gate on the snare 8ths, scans, splits, converges
# ══════════════════════════════════════════════════════════════════════
# v2.3 DYNAMIC RANGE: build B's BODY (bars 57-61) ran 8.00 laser ev/bar - louder
# than the drop it announces (drop 2 rides 8.25 and drop 1 5.12). The snare-8th
# gate chops, the per-crack shape chops and the melody-walked x ladder are gone.
# What is left is ONE PLANE that breathes over bars, a real 1.17-BAR HOLE in the
# middle of the build, and the kicks the music actually gives. The last two bars
# - the approach - keep every stab, burst, punch and white flash they had.
state(B(57), "BUILD B (68.571, the drums re-enter): the line becomes a PLANE - a MIRROR PAIR at x 0.30 (one horizontal line per head at the same height, reading as a single plane across the room), BLUE, size 0.40, y 0.58",
      unit="both", pattern="line", symmetry="mirror", x=0.30, size=0.40, y=0.58, color="c1", wave=0.0)
lstep(T(on("wub", 57, 0)), "build B: the plane BREATHES over two bars - 0.40 -> 0.52 and back (v2.3.1 P1-3: the amplitude the room reads, 31 bytes of CH8, every step a 1-byte ramp) from the bass at 68.537 (slow parameter movement; the build's first two bars are ONE gesture, not sixteen ticks - and the breath is the re-entry's swell, so the kicks do not get a stab of their own)", "size", 0.52, 2400, env=[44, 10, 42], onsets="wub")
state(T(on("snare", 58, 0)), "bar 58 (69.756): the plane turns CYAN as the air opens (a statement, not a tick)", unit="both", color="c2")
state(T(70.356), "bar 59 (the snare at 70.356): the plane starts to RIPPLE - wave 0.08 on CH15, texture rather than a tick; the last thing that moves before the hole", unit="both", wave=0.08)
REST_B = 70.771
lstep(T(REST_B), "bar 59: THE HOLE IN THE BUILD - lit:false for 1.17 bars (1.40 s), ending AT bar 60 (72.171, where the snare goes to 8ths and the kick enters). A build that arrives out of darkness reads bigger than one that arrives out of more light", "lit", 0, 1400)
state(T(71.60), "... the plane is re-based INSIDE the hole: WIDER (x 0.20 - the two lines walk to the walls, the plane deepens into a TUNNEL between them), size 0.52", unit="both", x=0.20, size=0.52)
lstep(T(72.171), "bar 60: the plane returns and SWELLS out of the hole - 0.52 -> 0.60 over 900 ms, landing on the kick that follows it", "size", 0.60, 900, env=[16, 8, 12])
lstep(T(72.353), "bar 60 (the snare at 72.353): the plane's two lines DRIFT apart - x 0.20 -> 0.26 over a bar and a half. 0.05 of the scan field per beat is a TWELFTH of the measured 0.6 span/beat cap: this is drift, not scanning, and scanning is the drops' word", "x", 0.26, 1800, env=[24, 12, 36], onsets="snare")
yflip_cut(T(72.757), "bar 60 (the lead at 72.757): ONE yflip cut in the whole build body - the plane turns over once (CH12, the cheapest 'something changed' the fixture has). v2.2 spent one on every other syllable of both Watts lines", 1, 400, onsets="lead")
state(T(72.954), "bar 60 (the snare at 72.954): the ripple STOPS - wave 0, the plane hardens as the kit comes back", unit="both", wave=0.0)
size_stab(T(on("kick", 60, 10)), "bar 60: the kick at 73.149 (the first of the build's own kit) -> the plane swells 0.52 -> 0.74", 0.74, 150, [0, 1, 4], onsets="kick")
size_stab(T(on("kick", 61, 0)), "bar 61: the kick at 73.349 (lvl 0.90) -> swell 0.80", 0.80, 150, [0, 1, 4], onsets="kick")
state(T(on("snare", 61, 2)), "bar 61 (on the snare 73.555): the plane CONVERGES - x 0.36 (bar -3)", unit="both", x=0.36)
chop(T(74.153), "bar 61 (the snare at 74.153): the FIRST gate chop of the build - one crack, not thirty-two; the acceleration starts here and belongs to the approach", onsets="snare")
onset_lane(T(74.30), "tick: the snare chops the gate on alternating heads through the APPROACH (bars 61-62, 2 in 3) - the last two bars are exempt from the calm cap by the direction's own wording", "lasers", round((75.70 - 74.30) / BAR, 4), "snare", {"gate": {"unit": "alt", "ms": GATE_MS, "steps": "x.x"}})
state(T(on("snare", 62, 0)), "bar 62 (74.553): x 0.42, CYAN, size 0.46 - the pair is nearly one line (bar -2)", unit="both", x=0.42, size=0.46)
size_stab(T(on("wub", 62, 3)), "bar 62: the bass enters (74.855, lvl 0.83) -> the lines swell to 0.82", 0.82, 100, [0, 1, 2], onsets="wub")
size_stab(T(on("wub", 62, 4)), "bar 62: ... and 74.963 -> 0.88", 0.88, 150, [0, 1, 4], onsets="wub")
lead_punches("buildB", tb(62), tb(63), lvl_min=0.85, avoid=[(73.7, 74.2)])
# bar -1 (bar 63, 75.771): bursts + white stabs, the contraction, the black on beat 2, then THE VOID BAR (keeper)
state(B(63), "bar -1 (75.771): the pair at x 0.45 - one narrow V; the colour stays cyan (white is the stab)", unit="both", x=0.45, size=0.46)
burst(B(63, 0), "bar -1 beat 1: 5 Hz burst 250 ms + white stab", hz=5.0, ms=250)
lstep(B(63, 0), "bar -1: white stab (4 frames) under burst 1", "color", "white", 100)
size_stab(T(on("wub", 63, 3)), "bar -1: the bass at 76.089 (lvl 0.84) -> the lines CONTRACT to 0.30 and hold", 0.30, 170, [0, 5, 1], onsets="wub")
black(T(76.21), "bar -1 beat 2: BLACK STAB (3 frames), then the re-light at 0.30")
lstep(T(76.30), "bar -1: re-light at size 0.30 - the room is as small as it gets (held to the void)", "size", 0.30, 660, env=[0, 26, 0])
burst(B(63, 8), "bar -1 beat 3: burst 2 (5 Hz, 250 ms) + white stab - the last light before the void", hz=5.0, ms=250)
lstep(B(63, 8), "bar -1: white stab (4 frames) under burst 2", "color", "white", 100)
VOID1 = 76.971
T2 = tb(65)                         # 78.1708: DROP 2 on the bar line (annex: +0 ms, measured 78.145 half-rise)
state(T(VOID1), "KEEPER 76.971 - THE VOID BAR: the track engineers one full bar of sub silence (-33 dB) before the slam; the lasers go to lit:false ON the keeper instant (the music's own gap, exempt from the dark cap by the brief's own wording)", unit="both", lit=False)
lstep(T(T2 - 2 * BEAT), "the VOID proper: exactly 2 beats (the L8 cap), ending AT the slam - the white hit's own lit 1.0 re-lights", "lit", 0, round(2 * BEAT * 1000.0, 1) - 1.0)
void_bed(VOID1, T2, "drop2")
state(T(T2 - B16), "DROP 2 scene, built BEHIND the void: CROSSED FAN PAIR (edge 51 - flat, LOW: y 0.62), PINK, size 0.70 - palette blood (the CH4/CH5 change hides in the void)",
      unit="both", lit=True, pattern="fan", color="c2", size=0.70, x=0.25, y=Y_FLAT, wave=0.0, flow=0.0, yflip=0, symmetry="crossed", palette="blood")
cue(B(57), "bed: movers prism rake under the build", "movers", "program", {"name": "prism_rake"})
cue(B(57), "bed: ceiling charge (the riser)", "ceiling", "program", {"name": "charge"})
dim_state(B(57), "ceiling", 0.25, "bed: ceiling back to the bed level for the build")
# v2.3: 1 rep - build B's body is one plane and a hole; the bed does not fill the hole
pattern(B(57), "bed: movers dip the off-beat 8ths (and back), one per bar - the first two bars only", "movers", 2, 1, {"dim": {"base": 0.25, "hit": 0.08, "steps": bars_str("..x_........", "......x_....")}})
pattern(B(62), "bed: movers step down 0.25 -> 0.10 over the last 2 bars (the approach subtracts; they keep moving)", "movers", 2, 1,
        {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x-----------", "5-----------")}})
pattern(B(62), "bed: ceiling 0.25 -> 0.08 over the last 2 bars", "ceiling", 2, 1,
        {"dim": {"base": 0.08, "hit": 0.25, "steps": bars_str("x-----------", "5-----------")}})
pattern(B(57), "bed: triangle sub-follow, thinning (levels; the first hit returns)", "triangle", 4, 1,
        {"dim": {"base": 0.04, "hit": 0.25, "steps": bars_str("x-------_...", "7-----------", "5-----------", "3-----------")}})
for b in range(57, 65):
    plan(b, section="buildB" if b < 64 else "void",
         statement={57: "BUILD B 68.571: the line becomes a PLANE - mirror PAIR x 0.30, blue, 0.40, y 0.58", 58: "CYAN (69.756)", 59: "the plane RIPPLES (wave 0.08, 70.356) -> 70.771 THE HOLE: lit:false for 1.17 bars", 60: "re-based INSIDE the hole: x 0.20, 0.52 - the plane deepens into a TUNNEL; the ripple stops at 72.954", 61: "the plane CONVERGES x 0.36 (bar -3)", 62: "x 0.42, 0.46 (bar -2)", 63: "bar -1: x 0.45; white stabs", 64: "KEEPER 76.971 THE VOID BAR: lit:false on the keeper + a 2-beat void ending AT the slam; the scene (crossed pink fans, low) hides inside it"}.get(b, "held"),
         ticks=("v2.3 CALM: ONE slow breath over two bars (0.40 <-> 0.52) and nothing else - the snare-8th gate chops and the per-crack shape chops are gone" if b < 59 else
                "-  (the hole)" if b == 59 else
                "ONE swell out of the hole (0.52 -> 0.60), a slow x DRIFT 0.20 -> 0.26 over a bar and a half, ONE yflip cut, and the two kicks the music gives" if b == 60 else
                "the kick at 73.349; the FIRST gate chop of the build (74.153) - the acceleration starts in the last two bars" if b == 61 else
                "bass enters -> swells; snare chops the gate on alternating heads" if b == 62 else "hand-authored" if b == 63 else "-"),
         gestures={59: "THE HOLE (1.17 bars of room-dark, ending AT bar 60)", 63: "5 Hz burst + white stab (beat 1), contraction on the bass, black stab (beat 2) -> re-light at 0.30, burst 2 + white stab (beat 3)", 64: "VOID (bed dark as state, blackout released 110 ms before the slam)"}.get(b, "-"),
         bed=("movers prism_rake + off-beat dips (1 rep, the first two bars only); ceiling charge; triangle sub-follow thinning" if b < 62 else "movers step down 0.25 -> 0.10 over the last 2 bars (moving); ceiling -> 0.08; triangle thinning" if b < 64 else "all three dark (state) + blackout"),
         why={57: "v2.3 DYNAMIC RANGE: build B's BODY ran 8.00 laser ev/bar - louder than drop 2's own ride at 8.25 and than drop 1 at 5.12. It now runs 1.60. The recipe is a PLANE (a mirrored line pair reading as one plane, then widened into a tunnel), a ripple the fixture generates on CH15, one breath per phrase and a real HOLE",
              59: "the direction's real darkness inside a build: 1.17 bars of nothing, ending exactly where the snare goes to 8ths and the kick enters. The cross-class change hides in it (L8), so the tunnel is simply THERE when the light returns",
              61: "bar -3: the plane converges (the brief's approach: subtract, converge, desaturate) and the first gate chop lands - the acceleration is the last two bars' job",
              63: "bar -1 at 150 BPM: beat 1 burst + white, beat 2 black -> re-light at 0.3, beat 3 burst, then the music's own void bar",
              64: "the keeper: the room does exactly what the music does for exactly as long"}.get(b, "the approach subtracts"))

# ══════════════════════════════════════════════════════════════════════
# DROP 2 MAIN  bars 65-81  rank 2   palette blood (c1 red, c2 pink)   family THE BEAM LADDER - the chop + scan drop
# ══════════════════════════════════════════════════════════════════════
# revise_angst P1-4 b: every rung of THE BEAM LADDER crosses a VISIBLE boundary - the fan / a sparse dashed fan / TWO
# fans per head / the finest fan / the tape stop's tiny pair of dashes (a callback) - and fan_with_fill ("practically
# the same look as dashed_line_fan") is dropped. The crack SNAPS to the family's TALL words (hourglass / diamond at the
# y-0.62 cap 0.31: the companion contraction) one crack in three, and chops the gate on the others.
LADDER = ["dashed_line_fan", "two_dashed_line_fans", "finest_dashed_line_fan", "two_dashes_on_the_same_level"]
# the crack's words (revise_angst P0-1 b / P1-4 b): the crack SNAPS the fan to TWO POINTS (the beam fan collapses to two
# dots) or to the WIDE FAN (it opens) - both FLAT members of the fan family: no companion contraction, the picture stays
# LOW (the user's Y direction), and the drop's family stays the beam ladder (the tall crosses are r3's word; v2.1's
# hourglass / diamond at the 0.31 cap were a tiny closed shape the room would not attribute to the crack)
SH2 = {"wub": LADDER, "snare": ["two_dots", "wide_fan"]}
SH2_B = {"wub": ["fan", "two_dashed_line_fans", "dashed_line_fan", "two_dashes_on_the_same_level"], "snare": ["two_dots", "wide_fan"]}
SH2_C = {"wub": ["fan", "finest_dashed_line_fan", "two_dashes_on_the_same_level", "dashed_line_fan"], "snare": ["two_dots", "wide_fan"]}
SH2_H = {"wub": ["fan", "two_dashed_line_fans", "dashed_line_fan"], "snare": ["two_dots", "fan"]}
gesture(B(65), "IMPACT DROP 2 MAIN (78.171, +48 dB out of the void - THE hit of the song): WHITE crossed hit, 4 LIT frames, size 1.0 on the LOW fan pair (y 0.62)", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T2 + 0.100), "+100 ms: COLOUR SNAP - RED arrives (the trench and the build were blue / cyan / white); the X HOLDS through the whole of beat 1 (the r2 word) as MIRROR x 0.75 (the same bytes); the fan settles to the ride aperture 0.62 (flat: the bass pumps it UP to 0.97)",
      unit="both", color="c1", symmetry="mirror", x=0.75, size=0.62)
size_stab(T(on("kick", 65, 2)), "bar 1: the second kick (78.33) -> the X swells to 0.93 (size does not disturb the held X)", 0.93, 150, [0, 1, 4])
uncross(B(65, 4), "beat 2: UN-CROSS over one beat (0.40 span; one both-ramp: L 0.75 -> 0.35 while R 0.25 -> 0.65) - BOTH heads lit and seen opening (revise_angst P1-2)", beats=1.01, span=0.40,
        land_label="beat 3: the un-cross lands - MIRROR x 0.35 (the ramp's end)")
lstep(B(65, 4), "beat 2 (the Angst recipe: beat 1 both, beat 2 L, beat 3 R): the L-only T1 STAB - L swells to 0.95 for 150 ms while R holds (the brief's beat-2 word; v2.0's L solo darkened R for the first half of the un-cross)", "size", 0.95, 150, unit="L", env=[0, 1, 4])
pchop(B(65, 6.6), "bar 1 (r2): the family announced - SHAPE CHOP fan -> DASHED-LINE FAN (edge 40: the first rung of THE BEAM LADDER) after beat 2, an 8th", "dashed_line_fan")
gesture(B(65, 8), "beat 3: R SOLO - L dark half a beat", "solo", unit="R", beats=0.5)
yflip_cut(B(65, 8), "beat 3 word (T6): YFLIP CUT - the fans flip for 300 ms (R flips; L is dark under the R solo)", 1, 300)
black(B(65, 10.2), "slot 10.2 (the off-beat, 160 ms clear of bar 2's burst): BLACK STAB, 3 frames")
pchop(B(65, 11), "bar 1 (r2): the second rung - SHAPE CHOP fan -> TWO DASHED-LINE FANS (edge 120: two fans per head) on the last 16th, an 8th into bar 2", "two_dashed_line_fans")
burst(T(on("snare", 66, 0)), "bar 2 beat 1 (the snare at 79.354): the template's gate stab - 6 Hz, 250 ms", hz=6.0, ms=250)
stairs_rt(T(on("snare", 66, 4)), "bar 2 (the ghost snare at 79.74, beats 2-3): ROUND-TRIP STAIRS - the pair walks IN 0.35 -> 0.73 (through centre, almost an X) and back OUT (from the statement's x: no jump, no snap)", 0.38, beats=0.9)
bar1_bed(T2, "drop2", "prism_rake", "shockwave", pal="bloodmoon")
# the ride, bars 66-80
state(T(on("kick", 67, 1)), "statement bar 3 (on the kick 80.698): CARRIER A - the FAN PAIR wide, x 0.30 (position every 2 bars), 0.62, low", unit="both", x=0.30)
wipe(T(on("snare", 67, 4) - 0.025), "gesture bar 3 (the snare at 80.954, beat 2 - a frame early so its black clears the next crack): WIPE-THROUGH at the measured 0.6 span - the fans travel THROUGH each other (L to house right, R to house left)", beats=1.01, span=0.6)
black(T(81.28), "bar 3: black stab (3 frames) hides the wipe's snap back")
stairs(T(on("snare", 68, 4)), "gesture bar 4 (the snare at 82.161, beats 2-3 into bar 5): the pair CONVERGES 0.30 -> 0.50 over 2.04 beats (16 steps) - L and R meet at centre exactly as bar 5's UNISON beam row takes over at 82.977 (byte-identical x: the carrier cut has no jump; revise_angst P1-1)", round((on("kick", 69, 0) - on("snare", 68, 4)) / BEAT, 4), 0.30, 0.50)
state(T(on("kick", 69, 0)), "statement bars 5-8 (on the kick 82.977): CARRIER B - the EVEN-FINER DASHED-LINE FAN (edge 60: the beam ladder climbs), UNISON x 0.5 (ONE wide row of beams from both heads), 0.62, red", unit="both", pattern="even_finer_dashed_line_fan", symmetry="unison", x=0.5)
chain(T(on("kick", 69, 0) + 0.01), "gesture bar 5: a THREE-BEAT SWEEP - the beam row pans 0.50 -> 0.20, flies 0.20 -> 0.80 across the room (0.6 span/beat, under the 8 Hz burst) and returns to 0.50 (lands on the statement's x: no snap)",
      [(0.76, 0.20), (1.01, 0.80), (1.18, 0.50)])
pattern(B(69), "r2 L/R SPLIT FLIP: L goes PINK for 2 beats in every 6 against R red (T4, per 2 beats) - bars 69-71 (bar 72 is the roll's)", "lasers", 3, 1,
        {"color": {"unit": "L", "tokens": {"a": "c2"}, "steps": ["a-------....", "......a-----", "a-------...."]}})
burst(T(on("snare", 69, 4)), "gesture bar 5 (the snare at 83.354): 8 Hz burst, 375 ms (3 cycles) - the crack strobes the beam row", hz=8.0, ms=375)
stairs_rt(B(70, 1.5), "gesture bar 6 slots 1.5-9.6: ROUND-TRIP PAN - the unison beam row pans 0.50 -> 0.88 and back (one gesture, no snap; the two SPLITS to the walls are bars 7 and 8's word)", 0.38, beats=1.0)
gesture(T(on("wub", 69, 11)), "bar 5 (the wub at 84.106, slot 11, lvl 1.0): PINK stab, 4 frames", "color_snap", color="c2", frames=4)
split(T(on("snare", 71, 4)), "gesture bar 7 (the snare at 85.763): SPLIT - the beam row divides, L flies to 0.95 and R to 0.05 over 1.27 beats (unison's per-unit macro, 0.45 span)", beats=1.27, span=0.45)
black(T(on("snare", 71, 4) + 1.27 * BEAT - 0.03), "bar 7: black stab hides the snap back")
split(T(on("snare", 72, 4)), "bar 8 (the snare at 86.956, beat 2): SPLIT - the beam row divides again, 0.45 each way in a beat", beats=1.01, span=0.45)
black(T(on("snare", 72, 4) + 1.01 * BEAT - 0.03), "bar 8: black stab hides the split's snap back")
lstep(T(on("wub", 72, 8)), "bar 8 (the roll into the switch, 87.371): WHITE stab, 4 frames", "color", "white", 100, onsets="wub")
black(T(on("wub", 72, 10)), "bar 8 slot 10 (the wub at 87.574): BLACK STAB - dark on the last 8th before the switch")
SW2 = on("kick", 73, 0)
state(T(SW2), "statement bars 9-12 (the block-2 SWITCH, 87.742): CARRIER C - TWO DASHED-LINE FANS (edge 120: two fans per head), CANON (R answers L an 8th late - the r2 word), x 0.28 (the pair again), PINK (the colour event)",
      unit="both", pattern="two_dashed_line_fans", symmetry="canon", canon_offset="1/8", x=0.28, color="c2")
pattern(B(73), "r2 L/R split under the CANON (revise_angst P2-3): L goes RED for 2 beats in every 6 against R pink - bars 73-74", "lasers", 2, 1,
        {"color": {"unit": "L", "tokens": {"a": "c1"}, "steps": ["......a-----", "a-------...."]}})
stairs_rt(B(73, 4), "gesture bar 9 beats 2-3: ROUND-TRIP STAIRS under canon - the four fans converge 0.28 -> 0.66 and re-open (R an 8th late)", 0.38, beats=1.0)
wipe(T(on("snare", 74, 4)), "gesture bar 10 (the snare at 89.35): WIPE-THROUGH 0.6 under canon (R crosses an 8th late)", beats=1.01, span=0.6)
black(T(89.73), "bar 10: black stab hides the snap back (on the snare at 89.751)")
stairs_rt(B(75, 1.5), "gesture bar 11 slots 1.5-9.6: ROUND-TRIP STAIRS 0.28 -> 0.66 -> 0.28 under canon (off the downbeat: L7a)", 0.38, beats=1.0)
gesture(T(on("snare", 75, 4)), "bar 11 (the snare at 90.549): R SOLO half a beat", "solo", unit="R", beats=0.5)
gesture(T(on("snare", 75, 6)), "bar 11 (the snare at 90.752): RED stab (4 frames) on the pink carrier", "color_snap", color="c1", frames=4)
stairs_rt(B(76, 2.5), "gesture bar 12 slots 2.5-10.6: ROUND-TRIP STAIRS under the dotted-8th pattern", 0.38, beats=1.0)
pchop(T(on("wub", 76, 0)), "bar 12 (91.376, the dotted-8th pattern begins): the ladder's first rung - SHAPE CHOP -> DASHED-LINE FAN (an 8th)", "dashed_line_fan", onsets="wub")
pchop(T(on("wub", 76, 6)), "bar 12 (91.98): the fourth rung - SHAPE CHOP -> THE TINY PAIR OF DASHES (an 8th)", "two_dashes_on_the_same_level", onsets="wub")
lead_punches("drop2-whip", tb(76, 9), tb(77), lvl_min=0.8, max_per_bar=1)
burst(T(on("kick", 77, 0)), "bar 13 (92.555, kick + snare at 1.0): 6 Hz burst 250 ms - the last light before the kill", hz=6.0, ms=250)
KILL0 = 92.800
state(T(KILL0), "KEEPER 92.800 - the drop's kill fill (measured, +230 ms off the bar): the lasers go lit:false WITH the music for its 0.55 s (authored to the SOUND)", unit="both", lit=False)
dim_state(T(KILL0), "movers", 0.0, "KEEPER 92.800: movers dark with the kill")
dim_state(T(KILL0), "ceiling", 0.0, "KEEPER 92.800: ceiling dark")
dim_state(T(KILL0), "triangle", 0.0, "KEEPER 92.800: triangle dark")
HERO2 = 93.35
cue(T(KILL0 + 0.02), "KEEPER 92.800: room blackout for the kill (released 110 ms before the restore) - revise_angst P1-5 a: v2.0 left the movers at the bed through the one kill without a blackout", "room", "hold", {"carrier": "blackout"}, dur=round(HERO2 - 0.110 - KILL0 - 0.02, 3))
state(T(HERO2), "HERO bars 13-14 (the restore, 93.35): the CROSSED X on the WIDE FAN (geo 158 - flat, so the X is LOW at y 0.62 and the bass pumps it to 0.97), RED, 0.62 - the drop's pattern swap, in the dark; bed ducks",
      unit="both", lit=True, pattern="wide_fan", symmetry="crossed", x=0.25, size=0.62, color="c1")
stairs_rt(B(78, 1.5), "gesture bar 14 slots 1.5-9.6: ROUND-TRIP under crossed - the X CLOSES (0.25 -> 0.45) and re-opens under the burst", 0.20, beats=1.0)
burst(T(on("snare", 78, 4)), "bar 14 (the snare at 94.163): 8 Hz burst 375 ms on the X", hz=8.0, ms=375)
black(T(on("wub", 78, 10)), "bar 14 slot 10 (the wub at 94.755, lvl 1.0): BLACK STAB on the pickup")
UNX2 = on("kick", 79, 0)
state(T(UNX2), "bar 15 (on the kick 94.946): the X leaves CROSSED for MIRROR x 0.75 (the same bytes) so the un-cross can ramp", unit="both", symmetry="mirror", x=0.75)
size_stab(T(UNX2), "bar 15: the kick at 94.946 (lvl 1.0) -> the X swells to 0.97", 0.97, 150, [0, 1, 4], onsets="kick")
uncross(T(UNX2 + 0.010), "bar 15: UN-CROSS over one beat (0.40) - the X opens into the pair for the exit", beats=1.01, span=0.40,
        land_label="bar 15: the un-cross lands - MIRROR x 0.35; CARRIER D = the FAN PAIR (edge 51) for the exit")
state(T(UNX2 + 0.010 + BEAT), "... the fan pair (same-class swap in the light) for the last two bars", unit="both", pattern="fan")
lstep(T(on("snare", 80, 0)), "bar 16 (96.151, the snare at 1.0): WHITE stab, 4 frames", "color", "white", 100, onsets="snare")
size_stab(T(on("snare", 80, 0)), "bar 16: ... and the pair swells to 0.97 on it", 0.97, 150, [0, 1, 4], onsets="snare")
stairs(T(on("kick", 80, 0)), "bar 16 (the kick at 96.206): STAIRS - the pair walks IN 0.35 -> 0.75 under the kick roll (0.4 span in a beat): it CLOSES TO AN X for the re-slam", 1.0, 0.35, 0.75)
state(T(on("kick", 80, 0) + BEAT + 0.002), "bar 16: the stairs LAND - the pair stays closed at x 0.75 (an X) into the void (no snap back; the 2b scene re-bases x in the dark)", unit="both", x=0.75)
V2B = 96.96
T2B = 97.370
lstep(T(V2B), "VOID before the re-slam (97.370, drop-2 phrase 2 - exactly 16 bars after the slam): the beams out 410 ms (> 1 beat), ending AT the re-hit; the 2b scene (the dot rows) hides inside it (a cross-class change)", "lit", 0, round((T2B - V2B) * 1000.0, 1))
void_bed(V2B, T2B, "drop2b")
state(T(97.30), "DROP 2b scene, built inside the void: 16_DOTS (the dot row - the line class, flat) UNISON at house LEFT (x 0.20: the radar sweeps start here), LOW (y 0.58), size 0.56, RED - the scan carrier",
      unit="both", lit=True, pattern="16_dots", symmetry="unison", x=0.20, y=0.58, size=0.56, color="c1", flow=0.0)
W2 = emit_ride("drop2", tb(66), SW2, sizes=SZ_UP,
               quiet_kick=0.25, quiet_wub=0.50, quiet_snare=0.40, budget=24, cap_per_bar=8, snare_cycle="p", wub_cycle="pps", punch=(0.18, -0.18, 0.22, -0.16),
               gate_busy=[(on("snare", 66, 0), on("snare", 66, 0) + 0.41), (on("snare", 69, 4), on("snare", 69, 4) + 0.55)],
               shapes=[(tb(66), on("kick", 69, 0), SH2), (on("kick", 69, 0), SW2, SH2_B)], ladder=True)
W2 += emit_ride("drop2_body", SW2, V2B, sizes=SZ_UP,
                quiet_kick=0.25, quiet_wub=0.10, quiet_snare=0.30, budget=40, cap_per_bar=8, snare_cycle="cpcp", wub_cycle="pps", punch=(0.18, -0.18, 0.22, -0.16),
                gate_busy=[(on("kick", 77, 0), on("kick", 77, 0) + 0.41), (on("snare", 78, 4), on("snare", 78, 4) + 0.55)],
                dark_spans=[(KILL0, HERO2)], canon_spans=[(SW2, HERO2)],
                shapes=[(SW2, HERO2, SH2_C), (HERO2, UNX2 + 0.010 + BEAT, SH2_H), (UNX2 + 0.010 + BEAT, V2B, SH2)], ladder=True,
                walk=(0.12, 0.22, 0.12, 0.0, -0.12, -0.22, -0.12, 0.0))
yflip_cut(T(on("snare", 73, 10)), "bar 9 (the snare + lead at 88.764, slot 10 - the pickup): YFLIP CUT, 300 ms", 1, 300, onsets="snare")
yflip_cut(T(on("kick", 75, 10)), "bar 11 (kick + snare + lead at 91.153, slot 10 - the pickup): YFLIP CUT, 300 ms", 1, 300, onsets="kick")
emit_rests("drop2", tb(65), V2B, W2, solo_first="R", prefer_solo=True, avoid=[(KILL0 - 0.1, HERO2 + 0.3), (tb(65), tb(66, 2)), (UNX2 - 0.1, UNX2 + 0.5), (V2B - 0.3, T2B + 0.1)], canon_spans=[(SW2, HERO2)])
ride_bed(66, 7)
ride_bed(73, 4)
hero(HERO2, UNX2, "the crossed X on the wide fan, bars 13-14", led="depth_wave", b0=78, nbars=1)
ride_bed(79, 2, tri=False)
# v2.3 DYNAMIC RANGE: drop 2 is the second SILHOUETTE pass - `prism_rake` holds for its 8 bars
cue(B(69), "bed: ceiling beat_bloom (program change every <= 4 bars)", "ceiling", "program", {"name": "beat_bloom"})
drop_movers_off(tb(73), "drop2_body")
cue(B(73), "bed: movers line wave under the canon (dark: the pass is OFF, but the heads keep travelling)", "movers", "program", {"name": "line_wave"})
cue(B(73), "bed: ceiling row_tide", "ceiling", "program", {"name": "row_tide"})
cue(B(77), "bed: movers ballyhoo for the exit", "movers", "program", {"name": "ballyhoo"})
plan(65, section="drop2 (r2)", statement="scene CROSSED pink FANS, LOW (behind the void) -> WHITE crossed 4 LIT fr at 1.0 -> RED at +100 ms, the X HELD through beat 1 (r2) -> un-cross on beat 2 (one both-ramp, BOTH heads lit) -> mirror x 0.35 on beat 3",
     ticks="hand-authored: the kick at 78.33 swells the X to 0.93; beat 2 = the L-only T1 stab (L 0.95 for 150 ms, R holds - the recipe's beat-2 word); SHAPE CHOPS fan -> dashed_line_fan (slot 6.6) and -> two_dashed_line_fans (slot 11, an 8th into bar 2): the BEAM LADDER announced",
     gestures="white_hit, UN-CROSS (both heads seen opening), R SOLO + YFLIP CUT (beat 3; R flips, L is dark), black stab (slot 10.2), 6 Hz burst on bar 2's snare",
     bed="void dark (state) -> movers to the SILHOUETTE (0.04) + prism_rake + pose AUTO; ceiling WHITE POP + shockwave, rests 0.10; triangle dips; hue bloodmoon",
     why="Rank 2: the held cross (no tick disturbs the X during beat 1), the Angst recipe (beat 1 both, beat 2 L, beat 3 R), TWO rungs of the ladder in bar 1 - strictly more events and primitives than the bloom; the white X slams LOW (y 0.62) on the flat fan where the user wants the light; revise_angst P1-2: the beat-2 word is a size stab on L, not R dark, so the un-cross is seen on both heads")
for b in range(66, 81):
    plan(b, section="drop2 (r2)" if b < 73 else "drop2_body",
         statement={67: "CARRIER A: fan pair x 0.30, 0.62, red", 69: "CARRIER B: EVEN-FINER DASHED-LINE FAN unison x 0.5 (one beam row); L pink / R red split per 2 beats (69-71)", 73: "CARRIER C: TWO DASHED-LINE FANS, CANON (R an 8th late), x 0.28, PINK (the colour event); L red / R pink split (73-74)", 77: "92.800 KEEPER kill (lit:false with the music + blackout) -> 93.35 HERO: CROSSED X on the WIDE FAN, red, low, bed ducks (its own chase)",
                    79: "the X un-crosses on the kick 94.946 -> MIRROR x 0.35, the FAN PAIR for the exit", 80: "white stab + swell on the snare; STAIRS walk the pair IN to an X (0.35 -> 0.75, lands, no snap); VOID 96.96 -> 97.370"}.get(b, "held"),
         ticks="every unanswered kick / snare / wub cluster ON the sound: bass -> a RUNG of THE BEAM LADDER held TO THE NEXT NOTE (2 in 3: dashed / TWO fans per head / finest / the tiny pair of dashes - beam DENSITY as the note; the next note replaces it in one switch or takes the carrier back) or an aperture stab UP (0.74-0.97, flat); EVERY crack SNAPS the fan to TWO POINTS or to the WIDE FAN held to the next note (flat words: no companion, the picture stays low; where the 150 ms floor refuses the snap the crack chops the gate on alternating heads); kick alone -> x punch >= 0.15" if b < 73 else
               ("every cluster on the sound under canon: bass -> RUNG (fan / finest / the tiny pair / dashed) held to the next note or a stab UP; crack -> two-points / wide-fan SNAP (every other crack) or a gate chop on L (canon: an R chop would land an 8th late); kick alone -> an x WALK step (0.12 / 0.22 off the pair) held to the next note" if b != 76 else "the dotted-8th pattern (x..x..x..x..): hand chops on 91.376 (dashed) and 91.98 (the tiny pair), rungs / stabs on the others, the walk on the kicks, the lead whip at 92.392"),
         gestures={66: "6 Hz burst (bar 2 beat 1); ROUND-TRIP STAIRS 0.35 -> 0.73 -> 0.35 (one gesture, 16 steps of 50.5 ms)", 67: "WIPE-THROUGH 0.6 (beat 2) + black stab", 68: "the pair CONVERGES 0.30 -> 0.50 over 2.04 beats into bar 5's unison row (byte-identical landing: the carrier cut has no jump)", 69: "3-BEAT SWEEP chain: the beam row pans 0.5 -> 0.2 -> 0.8 -> 0.5 (a bar of scanning, no seam) under the 8 Hz burst", 70: "ROUND-TRIP PAN 0.50 -> 0.88 -> 0.50 (one gesture); L SOLO (beat 2), R SOLO (beat 3)", 71: "SPLIT 0.45 to the walls + black stab", 72: "SPLIT 0.45 + black stab; WHITE stab (87.371), black stab (slot 10)", 73: "ROUND-TRIP STAIRS under canon (beats 2-3)", 74: "WIPE-THROUGH 0.6 under canon + black stab", 75: "ROUND-TRIP STAIRS; R SOLO (90.549), RED stab (90.752)", 76: "ROUND-TRIP STAIRS; two ladder chops, the lead whip", 77: "6 Hz burst (92.555), KEEPER 92.800 kill + blackout", 78: "ROUND-TRIP under crossed: the X closes and re-opens; 8 Hz burst (94.163), black stab (the pickup 94.755)", 79: "UN-CROSS on the kick", 80: "white stab, STAIRS into the X (lands), VOID"}.get(b, "-") + (" · rest (solo) in the gap" if b < 80 else ""),
         bed=("bed DUCKED (state) under the hero X, its own dip chase at the ducked base" if b in (77, 78) else "movers DIP chase (2-beat cycle) + down_matrix / scatter_chase / line_wave / ballyhoo; ceiling rests 0.10, pulses on 1 every other bar; triangle heartbeat") if b != 80 else "void = all three dark (state)",
         why={66: "the ride begins: 11.6 onsets per bar answered on the sound, the chop cap at 9 laser events per bar (L4) - the density is real, the shimmer is not; every bar of the main drop carries a sweep (revise_angst P0-1 c)", 69: "change the CARRIER every 4 bars and climb the ladder: a finer beam fan IS 'more' without being bigger; the r2 split per 2 beats; the beam row pans the width of the room in a bar", 73: "the 16-bar phrase's second half: canon is the pair's signature rhythmic word, reserved for rank >= 2; two fans per head = four fans; the crack's chops go to L under canon (P2-4)", 76: "the dotted-8th pattern is the drop's own syncopation: the ladder climbs on it", 77: "the kill is the music's (92.800, +230 ms off the bar, authored to the sound) and the room goes dark WITH it (blackout); the hero X is what the restore reveals - LOW, on the flat wide fan", 80: "the exit into the re-slam: the pair walks IN to an X under the kick roll and stays closed into the void (no snap) - the void is the music's own 2-beat dip"}.get(b, "ride: change something every 2 bars; every bass note a rung held to the next note or a swell, every crack a chop or a snap, every kick a punch or a walk step; a sweep in every bar"))

# ══════════════════════════════════════════════════════════════════════
# DROP 2b  bars 81-94  (97.370 -> 112.968, drop body)   THE DOT-FIELD SCAN + the seg16 river + the kill doublet
# ══════════════════════════════════════════════════════════════════════
# revise_angst P1-4 a: 2b owns the DENSE rows (16 / 20 / 24 / 28 dots; drop 1's middle is the sparse 8 / 12 / 16 on a
# mirror pair), and its radar VARIES: left-to-right, then right-to-left from a row re-based in the black, a 1.52-beat
# pan, and the last one ending on the river's own black (P2-1)
SH2B = {"wub": ["20_dots", "24_dots", "28_dots"], "snare": ["28_dots", "20_dots", "24_dots"]}
SH2B_R = {"wub": ["16_dots", "28_dots", "20_dots"], "snare": ["28_dots", "16_dots", "20_dots"]}
SH2B_E = {"wub": ["20_dots", "16_dots", "24_dots"], "snare": ["16_dots", "24_dots", "20_dots"]}
gesture(T(T2B), "RE-SLAM 97.370 (drop-2 phrase 2, exactly 16 bars after the slam; the music dips 2 beats and re-slams): RE-HIT - coloured (pink on the red row), size 0.70, 2 frames of its own colour (gate 8: the shared rehit colour op now holds `frames`; 2 keeps the +50 ms colour_snap clear of it - the same 16 frames of pink on the wire) - the second hit must not out-shout the first", "rehit", size=0.70, color="c2", frames=2)
gesture(T(T2B + 0.05), "... and the row stays PINK for 14 more frames (0.4 s with the re-hit's own 2: revise_angst P2-6 - 'coloured, not white' was two frames of colour; one colour_snap, as the critic asked)", "color_snap", color="c2", frames=14)
lstep(T(on("wub", 81, 1)), "bar 17: the wub at 97.501 (131 ms after the re-hit, whose size pulse is still live) -> x punch 0.20 -> 0.38", "x", 0.38, 80, onsets="wub")
stairs(T(on("lead", 81, 3)), "bar 17 (the lead at 97.654): STAIRS - the row flies house left -> right in ONE BEAT (0.20 -> 0.80, 7 steps, 0.6 span/beat) from the statement's own x", 1.0, 0.20, 0.80)
black(T(on("lead", 81, 3) + BEAT - 0.03), "bar 17: black stab (3 frames) hides the stairs' snap back")
cue(T(T2B), "bed: movers back to the bed level on the re-slam (no second pile-on)", "movers", "dim", {"level": 0.25})
cue(T(T2B), "bed: ceiling back on the re-slam, resting 0.10 for the ride", "ceiling", "dim", {"level": 0.10})
cue(T(T2B), "bed: triangle back on the re-slam", "triangle", "dim", {"level": 0.25})
cue(T(T2B), "bed: movers prism rake under the scan", "movers", "program", {"name": "prism_rake"})
cue(T(T2B), "bed: ceiling shockwave on the re-slam", "ceiling", "program", {"name": "shockwave"})
radar(B(82, 0), "the DOT-FIELD SCAN bar 82: the row flies house LEFT -> RIGHT over 1.27 beats (<= 0.6 span/beat), blinks - and re-bases at house right inside the black", beats=1.27, span=0.6, rebase=0.80)
radar(B(83, 4), "the DOT-FIELD SCAN bar 83 beat 2: the row flies house RIGHT -> LEFT in a beat (the other way), blinks, re-bases at house left", beats=1.01, span=-0.6, rebase=0.20)
radar(B(84, 0), "the DOT-FIELD SCAN bar 84: LEFT -> RIGHT over 1.52 beats (a slower pan), blinks, re-bases at house right", beats=1.52, span=0.6, rebase=0.80)
radar(B(84, 8), "the DOT-FIELD SCAN bar 84 beat 3: RIGHT -> LEFT in a beat, ending ON the river's black (P2-1: the hero arrives as the black lifts)", beats=1.01, span=-0.6)
gesture(T(on("kick", 83, 10)), "bar 19 (the kick at 100.743, lvl 1.0, slot 10): PINK stab (4 frames) on the pickup", "color_snap", color="c2", frames=4)
size_stab(T(on("wub", 83, 10)), "bar 19: the wub under the pickup (100.737, lvl 0.77) -> the row swells 0.56 -> 0.92", 0.92, 150, [0, 1, 4], onsets="wub")
lstep(T(on("kick", 84, 0) + 0.0), "bar 20: the snare at 100.952 -> WHITE stab, 4 frames", "color", "white", 100, onsets="snare")
RIVER = tb(85)
state(T(RIVER), "HERO bars 21-22 (102.169): THE RIVER - 24_DOTS with the SEG16 GRADIENT flowing (flow 0.28, the bench-verified 16-segment bank; the r2 unlock S8), MIRROR x 0.30 (two rows flowing toward each other), low; bed ducks (it lands inside the last radar's black)",
      unit="both", pattern="24_dots", color="seg16", flow=0.28, symmetry="mirror", x=0.30, size=0.60)
stairs_rt(B(85, 4), "gesture bar 21 beats 2-3: ROUND-TRIP STAIRS - the two rivers converge 0.30 -> 0.68 and re-open", 0.38, beats=1.0)
burst(T(on("snare", 86, 0)), "bar 22 (the snare at 103.355): 8 Hz burst 250 ms on the river", hz=8.0, ms=250)
wipe(T(on("snare", 86, 4)), "bar 22 (the snare at 103.753): WIPE-THROUGH 0.6 - the two rivers pass through each other", beats=1.01, span=0.6)
black(T(104.13), "bar 22: black stab hides the wipe's snap back")
state(T(on("snare", 87, 0)), "bar 23 (104.551, the roll into the kill): the gradient stops - RED, 28_DOTS, x 0.26 (the room tightens with the roll)", unit="both", color="c1", flow=0.0, pattern="28_dots", x=0.26)
stairs_rt(T(on("snare", 87, 0) + 0.01), "bar 23: ROUND-TRIP STAIRS 0.26 -> 0.64 -> 0.26 under the snare 16ths (from the statement's x: no jump)", 0.38, beats=1.0)
lstep(T(on("wub", 87, 10)), "bar 23: the last breath before the kill (the wub at 105.558, lvl 0.99) - WHITE stab, 4 frames", "color", "white", 100, onsets="wub")
KILL1, REST1 = 105.769, 106.969
state(T(KILL1), "KEEPER 105.769 - the ONE-BAR KILL (anchor 2): the music goes to zero for exactly 1.200 s at full level - the lasers go lit:false ON the keeper instant (the music's own gap)", unit="both", lit=False)
lstep(T(REST1 - 0.21), "the VOID before the restore: 210 ms (the 1/8 floor), ending AT 106.969 so the re-hit re-lights (the keeper's lit:false covers the rest of the music's bar)", "lit", 0, 210)
dim_state(T(KILL1), "movers", 0.0, "KEEPER 105.769: movers dark (state) with the kill")
dim_state(T(KILL1), "ceiling", 0.0, "KEEPER 105.769: ceiling dark")
dim_state(T(KILL1), "triangle", 0.0, "KEEPER 105.769: triangle dark")
cue(T(KILL1 + 0.02), "KEEPER 105.769: room blackout for the bar, released 110 ms before the restore", "room", "hold", {"carrier": "blackout"}, dur=round(REST1 - 0.110 - KILL1 - 0.02, 3))
state(T(KILL1 + 0.55), "the restore's scene, re-based IN THE DARK: 28_DOTS mirror x 0.30, RED, size 0.56 (the re-hit pops it to 0.70)", unit="both", lit=False, size=0.56, x=0.30)
gesture(T(REST1), "KEEPER 106.969 - the restore EXACTLY one bar later: RE-HIT (pink on the red row, 0.70, 2 frames of its own colour; gate 8, see 97.370) - the second internal re-entry", "rehit", size=0.70, color="c2", frames=2)
state(T(REST1), "... and the statement re-lights (deferred one frame behind the re-hit)", unit="both", lit=True)
gesture(T(REST1 + 0.05), "... PINK for 14 more frames behind the re-hit's 2 (P2-6: the re-hit's colour is a beat, not two frames)", "color_snap", color="c2", frames=14)
cue(T(REST1), "bed: movers back on the restore", "movers", "dim", {"level": 0.25})
cue(T(REST1), "bed: ceiling back on the restore (rests 0.10)", "ceiling", "dim", {"level": 0.10})
cue(T(REST1), "bed: triangle back on the restore", "triangle", "dim", {"level": 0.25})
cue(T(REST1), "bed: ceiling beat_bloom after the kill", "ceiling", "program", {"name": "beat_bloom"})
cue(B(91), "bed: ceiling row_tide for the roll into the stop (program change every <= 4 bars)", "ceiling", "program", {"name": "row_tide"})
cue(T(REST1), "bed: movers scatter chase after the kill", "movers", "program", {"name": "scatter_chase"})
stairs_rt(B(89, 4), "bar 25 beats 2-3: ROUND-TRIP STAIRS 0.30 -> 0.64 -> 0.30 after the restore (1.8 beats: it lands before the canon opens at 108.153)", 0.34, beats=0.9)
CANON2B = on("snare", 90, 0)
state(T(CANON2B), "bar 26 (108.153): CANON (R an 8th late) - the dots echo; x 0.26", unit="both", symmetry="canon", canon_offset="1/8", x=0.26)
wipe(T(on("snare", 90, 4)), "bar 26 (the snare at 108.547): WIPE-THROUGH 0.6 under canon", beats=1.01, span=0.6)
black(T(108.93), "bar 26: black stab hides the snap back (on the snare at 108.954)")
pattern(B(91), "2b L/R split under the CANON (revise_angst P2-3): L goes PINK for 2 beats in every 6 against R red - bars 91-92", "lasers", 2, 1,
        {"color": {"unit": "L", "tokens": {"a": "c2"}, "steps": ["..a-------..", "......a---.."]}})
stairs_rt(B(91, 1.5), "bar 27 slots 1.5-9.6: ROUND-TRIP STAIRS 0.26 -> 0.64 -> 0.26 under canon", 0.38, beats=1.0)
burst(T(on("kick", 91, 10)), "bar 27 (110.344: kick + snare + wub at 1.0): 8 Hz burst 250 ms", hz=8.0, ms=250)
stairs_rt(T(on("kick", 92, 3)), "bar 28 (the kick roll from 110.849): ROUND-TRIP STAIRS 0.26 -> 0.64 -> 0.26 under the kicks", 0.38, beats=1.0)
chop(T(on("snare", 92, 2)), "bar 28 (the snare at 110.756, lvl 1.0): gate chop L (3 frames; L under canon) - the crack before the kick roll", unit="L", onsets="snare")
stairs_rt(B(93, 2.5), "bar 29 slots 2.5-10.6: ROUND-TRIP STAIRS under the last hits before the stop", 0.38, beats=1.0)
lstep(T(on("kick", 93, 0)), "bar 29 (111.76, kick + snare at 1.0): WHITE stab, 4 frames", "color", "white", 100, onsets="kick")
size_stab(T(on("kick", 93, 0)), "bar 29: ... and the row swells to 0.97", 0.97, 120, [0, 1, 3], onsets="kick")
lstep(T(on("kick", 93, 10)), "bar 29 (112.742, the last kick + snare before the stop): WHITE stab, 4 frames", "color", "white", 100, onsets="kick")
size_stab(T(on("kick", 93, 11.6)), "bar 29: the hit the tape stop decays FROM (the kick at 112.924 + the wub at 112.948) -> the row swells to 0.97 one last time", 0.97, 100, [0, 1, 3], onsets="kick")
TAPE = 112.968
state(T(TAPE), "KEEPER 112.968 - THE TAPE-STOP: cut to black ON the stop's own bar line (lit:false)", unit="both", lit=False)
dim_state(T(TAPE), "movers", 0.0, "KEEPER 112.968: movers dark (state)")
dim_state(T(TAPE), "ceiling", 0.0, "KEEPER 112.968: ceiling dark (state)")
dim_state(T(TAPE), "triangle", 0.0, "KEEPER 112.968: triangle dark (state) - it comes back ALONE for the voice")
W2B = emit_ride("drop2b", tb(81, 1), TAPE, sizes=SZ_UP,
                quiet_kick=0.25, quiet_wub=0.10, quiet_snare=0.20, budget=70, snare_cycle="pc", wub_cycle="pps", punch=(0.18, -0.18, 0.22, -0.16), merge_ms=160,
                gate_busy=[(on("snare", 86, 0), on("snare", 86, 0) + 0.42), (on("kick", 91, 10), on("kick", 91, 10) + 0.42)],
                dark_spans=[(KILL1, REST1)], canon_spans=[(CANON2B, TAPE)],
                shapes=[(tb(81), RIVER, SH2B), (RIVER, on("snare", 87, 0), SH2B_R), (on("snare", 87, 0), TAPE, SH2B_E)], size_fallback=False, ladder=True,
                walk=(0.15, 0.30, 0.45, 0.30, 0.15, 0.0), x_hi=0.95, answered_tol=0.030)
lead_punches("drop2b", tb(81, 4), TAPE, lvl_min=0.8, x_busy=[(KILL1 - 0.05, REST1 + 0.25)], max_per_bar=2)
emit_rests("drop2b", tb(81), TAPE, W2B, solo_first="L", prefer_solo=True, avoid=[(KILL1 - 0.1, REST1 + 0.3), (tb(81), tb(81, 3)), (107.05, 107.55), (TAPE - 0.6, TAPE + 0.1)], canon_spans=[(CANON2B, TAPE)])
ride_bed(82, 3)
# v2.3 FAN BOUNCE, experiment 2 of 2 (the user, 2026-08-22): a DROP RIDE PULSE on three
# consecutive beats across the bar line - beats 2 and 3 of bar 81 and beat 1 of bar 82,
# i.e. the three beats straight after the 97.370 RE-HIT, so the new carrier announces
# itself vertically. The carrier is the DOT ROW (16_dots, extent class `line`, angle 0,
# no spin, y 0.58): extent_apply returns a parked flat shape untouched, so CH8 holds
# still while CH14 travels and the accent is PURELY vertical while the radar pans the
# row in x underneath it. The window was chosen off the WIRE: all three beats render
# 92-100 % CH1-lit with dCH8 = 0, so nothing else is competing for the eye. Authored in
# r2, not r1, so L15's vocabulary ladder keeps climbing.
for _k, _bt in enumerate((tb(81, 4), tb(81, 8), tb(82, 0))):
    gesture(T(_bt), "bars 81-82 FAN BOUNCE %d/3 - THE PULSE: CH14 snaps 0.58 -> 0.24 on the beat and climbs back over half a beat in 3 holds (8 of the band's 24 bytes at 1.53 bytes/frame, the fast end of the measured y ladder where Y is SMOOTH). One bar of pulsation on the beam row - the user's 'bouncing fans up and down quickly for pulsations/beats for edm'" % (_k + 1),
            "fan_bounce", to=0.24, beats=0.5, steps=3)
hero(RIVER, on("snare", 87, 0), "the seg16 river, bars 21-22", led="row_tide", b0=85, nbars=2)
ride_bed(87, 1, tri=False)
ride_bed(89, 5)
plan(81, gestures="v2.3 FAN BOUNCE 1-2/3 (beats 2-3): CH14 snaps 0.58 -> 0.24 and climbs back in 3 holds - a PURELY vertical accent (CH8 parked: a flat carrier at angle 0 is returned untouched by extent_apply)")
plan(82, gestures="v2.3 FAN BOUNCE 3/3 (beat 1)")
for b in range(81, 94):
    plan(b, section="drop2b",
         statement={81: "97.370 RE-HIT (pink, 0.70; the colour held 16 frames = a beat, P2-6) on the DOT ROW (16_dots UNISON, low, built in the void)", 85: "HERO: THE RIVER - 24_dots + the SEG16 gradient flowing, mirror x 0.30, bed ducks (its own chase); lands inside the last radar's black", 87: "the gradient stops: RED 28_dots x 0.26 (the roll)", 88: "KEEPER 105.769 ONE-BAR KILL: lit:false on the keeper + the 2-beat void; scene inside it", 89: "KEEPER 106.969 RE-HIT (pink 0.70, the colour held a beat) exactly one bar later", 90: "CANON x 0.26 (the dots echo)", 91: "L pink / R red split under the canon (91-92)", 93: "112.968 KEEPER: black on the tape stop"}.get(b, "held"),
         ticks=("the RADAR scans the row (left -> right, then RIGHT -> LEFT from a row re-based in the black, a slow 1.52-beat pan, then back) while the crack CHOPS THE DOT COUNT (28 / 20 / 24 dots, held to the next note - 2 cracks in 3) or chops the gate, the bass climbs 20 -> 24 -> 28 dots (rungs held to the next note) or swells the row UP; kicks under the scan -> an x WALK step (the row steps 0.15 / 0.30 / 0.45 along and back, each held to the next note)" if 82 <= b < 86 else
                "every cluster on the sound: crack -> dot-count snap held to the next note / gate chop (L under canon), alternating; bass -> rung (2 in 3) or swell; kick -> walk step; under canon the rests darken L (an R-side solo would replay an 8th late)" if b not in (88,) else "the kill: nothing fires in the music's silence (2 onsets inside it unanswered)"),
         gestures={81: "STAIRS 0.20 -> 0.80 in a beat (the lead) + black stab", 82: "RADAR left -> right (1.27 beats) + black, re-based right", 83: "RADAR RIGHT -> LEFT (beat 2) + black, re-based left; pink stab on the pickup kick (100.743)", 84: "RADAR left -> right (1.52 beats) + black; RADAR right -> left (beat 3) ending on the river's black; white stab (100.952)", 85: "ROUND-TRIP STAIRS (beats 2-3)", 86: "8 Hz burst, WIPE-THROUGH 0.6 + black stab", 87: "ROUND-TRIP STAIRS under the 16ths, white stab (the last breath 105.558)", 89: "ROUND-TRIP STAIRS after the restore", 90: "WIPE-THROUGH 0.6 under canon + black stab", 91: "ROUND-TRIP STAIRS; 8 Hz burst on the 110.344 hit", 92: "ROUND-TRIP STAIRS under the kick roll", 93: "ROUND-TRIP STAIRS; white stab + swell (111.76), white stab (112.742), the decay hit's swell (112.924)"}.get(b, "-") + (" · rest (solo) in the gap" if b not in (88, 93) else ""),
         bed=("bed DUCKED (state) under the river, its own dip chase at the ducked base" if b in (85, 86) else "KEEPER kill: all three dark (state) + blackout" if b == 88 else "movers DIP chase (2-beat cycle) + prism_rake / scatter_chase; ceiling rests 0.10, pulses every other bar; triangle heartbeat"),
         why={81: "the internal re-entry: void + a COLOURED re-hit <= 0.7 (the second hit must not out-shout the first) on a NEW carrier - the dot row, the flat member of the dots group, LOW", 82: "fast scanning on a flat carrier: the row flies at 0.47-0.6 span/beat in alternating directions while the snare changes its dot count - two rhythms on one picture; 2b owns the DENSE rows, drop 1's middle the sparse ones", 85: "the r2 gradient unlock on the row: 16 segments flowing = the dots become a river; one bank at a time, drop body only", 88: "the fingerprint anchor: off / on at exactly one-bar spacing - the room does what the music does, the re-hit is the restore", 93: "the roll into the tape stop: white on the 111.76 hit, a burst on the last crack, the swell on the hit the stop decays from, then BLACK on the stop's own bar line (keeper)"}.get(b, "ride: the crack is the dot count, the bass is the size, the kick is the walk; a sweep in every bar but the kill's"))

# ══════════════════════════════════════════════════════════════════════
# THE TAPE STOP  bars 94-97  (112.968 -> 116.568)   the 16th tick train IS the pre-slam build (lanes report 7.1)
# ══════════════════════════════════════════════════════════════════════
# The snare lane's ticks (one per 16th, 100 ms, measured median gap 100.1 ms) run 113.154-115.354 + 115.807; the raw
# waveform carries the train to ~116.15 at 100 ms and then COLLAPSES (86, 72, 43, 44, 41 ms) into the slam. The lane is
# used where it exists; the tail is extrapolated at 100 ms from its last tick and the measured collapse appended.
_TK = [t for t, _ in onsets("snare", 113.70, 115.90)]
_TK += [115.454, 115.554, 115.654, 115.954, 116.054, 116.154]
_TK = sorted(set(round(t, 4) for t in _TK))
# v2.3 DYNAMIC RANGE: the lasers now return on the BAR-95 line, not on the 8th tick.
# The keeper black at 112.968 therefore owns a WHOLE BAR of room-dark (1.20 s) and the
# tick train runs entirely inside the tape stop's last two bars - which the direction
# licenses as the APPROACH. That took the section's 1-bar body from 10.00 laser ev/bar
# (a build louder than any drop in the file) to 0.83, and it made the stop a real hole
# instead of a short one: the collapse is the only thing that breaks it.
LINE_IN = min(t for t in _TK if t >= tb(95))              # 114.253: a full bar after the cut
TICK_A = [t for t in _TK if LINE_IN - 1e-6 <= t < 114.974]   # the ticks before the voice
TICK_B = [t for t in _TK if t >= 114.974]                # 11 ticks under the voice
TICK_C = [116.240, 116.312]                              # the collapse (86 / 72 ms) - size and x only
state(T(LINE_IN), "the tape stop is NOT silent - but the room stays black for a WHOLE BAR after the keeper cut. On the first tick of bar 95 (%.3f, a full bar after 112.968) TWO DASHES (edge 32: two short beams side by side - the beam-fan family, flat) return, tiny (0.20), CYAN, LOW (y 0.55), MIRROR x 0.42 - the tick train's instrument" % LINE_IN,
      unit="both", lit=True, pattern="two_dashes_on_the_same_level", color="c2", size=0.20, x=0.42, y=Y_LOW, wave=0.0, flow=0.0, symmetry="mirror", palette="trench")
SPEECH0, SPEECH1 = 114.974, 116.123


def tick_train(ticks, s0, s1, label, xs=True, gates=True, gate_phase=1, t_end=None):
    """Every tick: a size STEP that HOLDS to the next tick (env [0, hold, 0] = a staircase, not a flicker);
    every other tick an x SWAP (mirror x 0.42 -> 0.58 = the heads trade sides for 80 ms: a 16th-rate
    crossing flicker); every other tick a 3-frame gate chop (200 ms apart - the 8th, over the 150 ms rule)."""
    n = len(ticks)
    for k, t in enumerate(ticks):
        nxt = ticks[k + 1] if k + 1 < n else (t_end if t_end else t + 0.100)
        dur = max(0.050, nxt - t - 0.004)           # held TO the next tick (revise_angst P2-5: the 100 ms cap left two one-frame dips where ticks were 147-153 ms apart)
        fr = max(2, int(round(dur / 0.025)))
        sz = round(s0 + (s1 - s0) * k / max(1, n - 1), 3)
        lstep(T(t), "%s tick %d/%d: size step %.2f, held to the next tick" % (label, k + 1, n, sz), "size", sz, round(dur * 1000.0, 1), env=[0, fr, 0], onsets="snare")
        if xs and k % 2 == 0:
            lstep(T(t), "%s tick %d: x SWAP 0.42 -> 0.58 for 80 ms (the heads trade sides)" % (label, k + 1), "x", 0.58, 80, onsets="snare")
        if gates and k % 2 == gate_phase:
            chop(T(t), "%s tick %d: gate chop (3 frames) - the 8th" % (label, k + 1), onsets="snare")


tick_train(TICK_A, 0.22, 0.46, "tape stop (a)", gates=True)
dim_state(T(SPEECH0), "triangle", 0.25, "KEEPER 114.974: the speech in the gap - the booth triangle ALONE answers the voice (movers and ceiling stay dark)")
tick_train(TICK_B, 0.44, 0.24, "tape stop (b, under the voice)", gates=False, t_end=TICK_C[0])
dim_state(T(SPEECH1), "triangle", 0.0, "KEEPER 116.123: the voice ends - the triangle out; the room is black again for the collapse")
V3 = 116.365
for k, t in enumerate(TICK_C):
    _nxt = TICK_C[k + 1] if k + 1 < len(TICK_C) else V3
    _d = max(0.050, _nxt - t - 0.004)
    lstep(T(t), "the COLLAPSE tick %d (%.3f, the measured 86 / 72 ms gaps): size pop %.2f, held %.0f ms to the next tick (T1 has no rate ceiling; P2-5: no frame of base between the pops)" % (k + 1, t, 0.34 + 0.12 * k, _d * 1000.0), "size", 0.34 + 0.12 * k, round(_d * 1000.0, 1), env=[0, max(2, int(round(_d / 0.025))), 0], onsets="snare")
    lstep(T(t), "the collapse tick %d: x swap, 2 frames" % (k + 1), "x", 0.58, 50, onsets="snare")
lstep(T(116.312), "r3 PRE-HIT FLASH: 2 frames of white on the last tick before the void", "color", "white", 50)
T3 = tb(97)                         # 116.5682: the restart on the bar line (annex: -0 ms)
lstep(T(V3), "THE VOID before the RESTART: 116.368 -> 116.568 (200 ms = the 1/8 floor; the 41-44 ms ticks inside it are below anything the rig can articulate), ending AT the slam", "lit", 0, round((T3 - V3) * 1000.0, 1) - 1.0)
state(T(T3 - B16), "RESTART scene, built BEHIND the void: CROSSED WIDE FAN (flat, y 0.66), RED, size 0.74 - palette inferno (two dashes -> wide fan is a same-class swap; it lands in the void anyway)",
      unit="both", lit=True, pattern="wide_fan", color="c2", size=0.74, x=0.25, y=0.66, wave=0.0, flow=0.0, yflip=0, symmetry="crossed", palette="inferno")
for b in range(94, 97):
    plan(b, section="tape_stop",
         statement={94: "KEEPER 112.968 BLACK on the stop's bar line - and the room stays black for the WHOLE BAR (v2.3: the lasers used to return on the 8th tick at 113.752; they now return on the bar-95 line, 114.253)", 95: "114.253 (the first tick of bar 95): TWO DASHES (edge 32, the beam-fan family), tiny, cyan, low, mirror x 0.42; KEEPER 114.974: the triangle ALONE for the voice", 96: "KEEPER 114.974: the triangle ALONE for the voice", 96: "KEEPER 116.123: triangle out; the collapse; pre-hit flash 116.312; VOID 116.368 -> 116.568; the scene (crossed red wide fan) behind it"}.get(b),
         ticks={94: "- (a whole bar of room-dark: v2.3 took the tape stop's body from 10.00 laser ev/bar - the busiest build body in the file - to 0.00, and made the stop a real hole instead of a short one)", 95: "from 114.253 every 16th tick: a size STEP held to the next (0.22 -> 0.46, a staircase); every other tick the heads SWAP sides (x 0.42 <-> 0.58, 80 ms); every other tick a 3-frame gate chop (200 ms apart). Under the voice: the staircase goes DOWN (0.44 -> 0.24), the swaps continue, no gate (the voice owns the air)", 96: "the collapse (116.240 / 116.312): 2-frame size pops UP + swaps; then the void"}.get(b),
         gestures={96: "pre-hit flash (white, 2 frames) on the last tick; VOID"}.get(b, "-"),
         bed={94: "all three dark (state) on the stop - nothing is lit at all", 95: "triangle 0.25 ALONE from 114.974", 96: "triangle out at 116.123; black to the slam"}.get(b),
         why="the lanes' largest finding: the 'silence' is a full-scale 16th tick train accelerating into the slam - a gift-wrapped build the v1 show threw away; authored on every tick within the 150 ms chop floor (gate on the 8ths, size / x on the 16ths, the collapse on size / x only), the keeper instants verbatim")

# ══════════════════════════════════════════════════════════════════════
# RESTART  bars 97-112  rank 3   palette inferno (c1 yellow, c2 red)   family THE CROSSES - the finale
# ══════════════════════════════════════════════════════════════════════
# revise_angst P1-4 b: the rungs cross visible boundaries (an X / a thick + / a thin + / a four-point star / the
# squares); P1-3 b: the tall CARRIERS of bars 3-4 and of the reprise sit at Y_HI 0.84 (cap 0.42, size 0.41) so the
# top of the picture lands a third of a band lower; the slam (bar 1), the spin hero and the hero X keep the top
SH3 = {"wub": ["plus", "thin_plus", "four_point_star", "tri_blade_propeller", "snowflake"], "snare": ["square", "four_squares"]}
SH3_SPIN = {"wub": ["x_cross", "thin_plus", "snowflake", "four_point_star"], "snare": "hourglass"}
SH3_B = {"wub": ["square", "plus", "four_squares", "x_cross", "tri_blade_propeller"], "snare": ["square_vertices", "hexagon_vertices"]}
SH3_X = {"wub": ["plus", "thin_plus"], "snare": "hexagon_vertices"}
SZ_SPIN = [0.40, 0.37, 0.34, 0.31, 0.28]
gesture(B(97), "IMPACT - THE RESTART SLAM (116.568, the largest positive step in the file: low +50 dB, RMS +16 dB): WHITE crossed hit, 4 LIT frames, size 1.0 on the flat wide fan", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T3 + 0.100), "+100 ms: COLOUR SNAP - YELLOW arrives (the stop was cyan ticks and white) and THE X-CROSS (geo 232: an X made of X's) at the TOP of the band at its cap 0.50; the X HOLDS through beat 1 as MIRROR x 0.75",
      unit="both", color="c1", pattern="x_cross", size=0.50, y=Y_TOP, symmetry="mirror", x=0.75)
size_stab(T(on("wub", 97, 2)), "bar 1: the wub + kick at 116.727 -> the crosses contract to 0.30 (DOWN from the cap)", 0.30, 150, [0, 1, 4], onsets="wub")
gesture(T(on("wub", 97, 2)), "bar 1: ... and a RED stab (4 frames) on it", "color_snap", color="c2", frames=4)
gesture(T(on("wub", 104, 10)), "bar 8 (the wub at 125.951, after the split's flip): YELLOW stab (4 frames) on the red carrier", "color_snap", color="c1", frames=4)
uncross(B(97, 4), "beat 2: UN-CROSS over one beat (0.40) - the crosses open into a pair, BOTH heads lit (revise_angst P1-2)", beats=1.01, span=0.40,
        land_label="beat 3: the un-cross lands - MIRROR x 0.35")
lstep(B(97, 4), "beat 2 (the Angst recipe): the L-only T1 STAB - L contracts to 0.34 for 150 ms while R holds at the cap (the beat-2 word as a size stab, not R dark)", "size", 0.34, 150, unit="L", env=[0, 1, 4])
pchop(B(97, 5.5), "bar 1 (r3): the family announced - SHAPE CHOP x_cross -> PLUS (geo 172) after beat 2: a cross that ROTATES 45 degrees by shape, an 8th", "plus")
gesture(B(97, 8), "beat 3: R SOLO - L dark half a beat", "solo", unit="R", beats=0.5)
gesture(B(97, 8), "beat 3: ... and a RED stab (4 frames) with the R solo (the r3 two-colour word in bar 1)", "color_snap", color="c2", frames=4)
yflip_cut(B(97, 8), "beat 3 word (T6): YFLIP CUT, 300 ms", 1, 300)
pchop(B(97, 9.2), "bar 1 (r3): the second rung - SHAPE CHOP x_cross -> THIN PLUS (geo 236) after beat 3, an 8th (199 ms: its return is one switch with the third rung)", "thin_plus", dur_ms=199)
black(B(97, 10), "slot 10 (the off-beat): BLACK STAB, 3 frames")
pchop(B(97, 11.2), "bar 1 (r3): the third rung - SHAPE CHOP x_cross -> FOUR-POINT STAR (geo 92) on the thin plus's return (one switch), an 8th into bar 2", "four_point_star")
burst(B(98, 0), "bar 2 beat 1: the template's gate stab - 6 Hz, 250 ms", hz=6.0, ms=250)
bar1_bed(T3, "restart", "drop_ride", "shockwave", pal="ember", pop_ms=400)
# bar 98: the snare roll (118.253-118.851, 7 x 100 ms) - hand-authored: a dip ladder on every tick, chops on two
_ROLL = [t for t, _ in onsets("snare", 118.2, 118.9)]
for k, t in enumerate(_ROLL):
    if k not in (1, 5):
        continue
    nxt = _ROLL[k + 1] if k + 1 < len(_ROLL) else t + 0.100
    sz = 0.34 if k == 1 else 0.28
    size_stab(T(t), "bar 2 snare roll tick %d (%.3f): aperture %.2f (DOWN from the cap)" % (k + 1, t, sz), sz, round(max(0.050, nxt - t - 0.004) * 1000.0, 1), [0, 1, max(1, int((nxt - t) / 0.025) - 1)])
pchop(T(_ROLL[0]), "bar 2: the roll's first crack (118.253) - SHAPE CHOP x_cross -> plus, an 8th", "plus", onsets="snare")
gesture(T(_ROLL[0]), "bar 2 (the roll's first crack, 118.253, with the chop): RED stab, 4 frames", "color_snap", color="c2", frames=4)
pchop(T(_ROLL[4]), "bar 2: the roll's fifth crack (118.651) - SHAPE CHOP x_cross -> thin_plus, an 8th", "thin_plus", onsets="snare")
stairs_rt(B(98, 4), "bar 2 beats 2-3: ROUND-TRIP STAIRS under the snare roll - the crosses converge 0.35 -> 0.73 and re-open (from the statement's x)", 0.38, beats=1.0)
wipe(T(on("wub", 99, 1)), "gesture bar 3 (the wub at 119.115): WIPE-THROUGH 0.6 - the crosses pass through each other", beats=1.01, span=0.6)
black(T(119.49), "bar 3: black stab hides the snap back")
gesture(T(on("snare", 99, 10)), "bar 3 (the snare + lead at 119.963, slot 10): RED stab, 4 frames", "color_snap", color="c2", frames=4)
state(T(119.50), "bars 3-4 CARRIER (inside the black, revise_angst P1-3 b): the X-CROSS steps down to Y_HI 0.84 at its cap there, 0.41 - one step under the top; the spin hero takes the top back at bar 5", unit="both", y=Y_HI, size=cap_size(Y_HI))
stairs_rt(T(tb(100, 4) + 0.03), "bar 4 beats 2-3 (the bar is sparse): ROUND-TRIP STAIRS 0.35 -> 0.73 -> 0.35 under the angle sweep (x and angle are different dimensions)", 0.38, beats=1.0)
stairs_rt(T(on("wub", 101, 4)), "bar 5 (the wub at 121.786, under the spin): ROUND-TRIP STAIRS - the spinning pair converges 0.30 -> 0.68 and re-opens, ending before the kill", 0.38, beats=0.9, out=0.675)
stairs_rt(T(on("wub", 103, 2) + 0.005), "bar 7 (from the wub at 124.0): ROUND-TRIP STAIRS 0.30 -> 0.68 -> 0.30 over 1.8 beats - it ends before the canon opens at bar 8 (the delayed head would replay its last steps)", 0.38, beats=0.9)
gesture(T(on("wub", 103, 5)), "bar 7 (the wub at 124.291, slot 5): L SOLO half a beat - moved off the bar-8 canon boundary (revise_angst P0-2: R would replay the dark)", "solo", unit="L", beats=0.5)
gesture(T(on("wub", 103, 5)), "bar 7 (the wub at 124.291): YELLOW stab (4 frames) on the red diamond - the two-colour word", "color_snap", color="c1", frames=4)
gesture(T(on("snare", 101, 10)), "bar 5 (the snare at 122.352, kick + wub at 1.0): RED stab, 4 frames - the last before the kill", "color_snap", color="c2", frames=4)
SPIN0 = on("wub", 101, 0)
SWEEP0 = on("lead", 100, 1)
SWEEP1 = SWEEP0 + 0.5 * (SPIN0 - SWEEP0)
angle_sweep(T(SWEEP0), "gesture bar 4 (the lead at 120.297, a sparse bar): ANGLE SWEEP - the X turns an EIGHTH turn into a PLUS over half the bar (0.53 s = 0.48 half-turns/s, inside the measured smooth band; under mirror R counter-rotates) and ARRIVES on the plus (revise_angst P2-2: a quarter turn of an X is an X again); the pair is at the Y_HI cap 0.41 for the worst dev", 0.25, round((SWEEP1 - SWEEP0) / BAR, 4))
black(B(100, 10), "bar 4 slot 10 (the off-beat): BLACK STAB, 3 frames - the template's off-beat word under the angle sweep")
state(T(SWEEP1), "... the sweep LANDS: angle 0.25 (a plus made of an X) holds until the SPIN statement takes CH10 - no snap back", unit="both", angle=0.25)
state(T(SPIN0), "HERO bars 5-6 (121.35, the bass goes to 8ths): the SPIN - PLUS pair, OPPOSED spin 0.15 (the slowest the bench measured smooth), back at the TOP at 0.50 (= worst_dev_size_cap(1.0, 1.0): a spin is dev 1.0 every frame), x 0.30, yellow; bed ducks",
      unit="both", pattern="plus", symmetry="opposed", spin={"v": 0.15, "ccw": False}, size=0.50, x=0.30, y=Y_TOP)
KILL2, REST2 = 122.568, 123.768
state(T(KILL2), "KEEPER 122.568 - the reprise's ONE-BAR KILL: lit:false ON the keeper instant (the music's own gap) - and the restore's scene re-based in the same statement, IN THE DARK, under MIRROR (revise_angst P0-2: under canon the R head evaluated the re-hit an 8th late and stayed dark 200 ms): the spin is OFF (spin 0, angle 0), DIAMOND (geo 68), RED (the colour event), x 0.30, Y_HI 0.84 at 0.34 (the re-hit pops it to the cap there, 0.41)",
      unit="both", lit=False, symmetry="mirror", spin={"v": 0.0, "ccw": False}, angle=0.0, pattern="diamond", color="c2", x=0.30, y=Y_HI, size=0.34)
lstep(T(REST2 - 0.21), "the VOID before the restore: 210 ms (the 1/8 floor), ending AT 123.768 (the keeper's lit:false covers the rest of the music's bar)", "lit", 0, 210)
dim_state(T(KILL2), "movers", 0.0, "KEEPER 122.568: movers dark (state)")
dim_state(T(KILL2), "ceiling", 0.0, "KEEPER 122.568: ceiling dark")
dim_state(T(KILL2), "triangle", 0.0, "KEEPER 122.568: triangle dark")
cue(T(KILL2 + 0.02), "KEEPER 122.568: room blackout for the bar, released 110 ms before the restore", "room", "hold", {"carrier": "blackout"}, dur=round(REST2 - 0.110 - KILL2 - 0.02, 3))
gesture(T(REST2), "KEEPER 123.768 - the restore exactly one bar later: RE-HIT (yellow on the new red carrier, size 0.41 = the cap at Y_HI, 2 frames of its own colour; gate 8, see 97.370) - BOTH heads on the frame", "rehit", size=cap_size(Y_HI), color="c1", frames=2)
state(T(REST2), "... and the statement re-lights (deferred one frame behind the re-hit)", unit="both", lit=True)
gesture(T(REST2 + 0.05), "... YELLOW for 14 more frames behind the re-hit's 2 (P2-6) on the red diamond", "color_snap", color="c1", frames=14)
state(B(104), "bar 8 (124.968, the first downbeat after the restore): CANON (R an 8th late - the r2 word) for bars 8-11 - opened on a downbeat, not inside the re-hit (P0-2)", unit="both", symmetry="canon", canon_offset="1/8")
cue(T(REST2), "bed: movers back on the restore", "movers", "dim", {"level": 0.25})
cue(T(REST2), "bed: ceiling back on the restore (rests 0.10)", "ceiling", "dim", {"level": 0.10})
cue(T(REST2), "bed: triangle back on the restore", "triangle", "dim", {"level": 0.25})
cue(T(REST2), "bed: movers center bloom after the kill", "movers", "program", {"name": "center_bloom"})
cue(T(REST2), "bed: ceiling beat_bloom", "ceiling", "program", {"name": "beat_bloom"})
pattern(B(104), "r3 L/R SPLIT FLIP: L goes YELLOW for 2 beats in every 6 against R red - bars 104-105 (the second flip ends before the bar-106 stab)", "lasers", 2, 1,
        {"color": {"unit": "L", "tokens": {"a": "c1"}, "steps": ["a-------....", "....a-----.."]}})
stairs_rt(T(on("snare", 104, 4)), "gesture bar 8 (the snare at 125.362): ROUND-TRIP STAIRS 0.30 -> 0.68 -> 0.30 under canon (R an 8th late)", 0.38, beats=1.0, out=1.0)
cue(B(105), "DYNAMIC RANGE reprise: the SILHOUETTE returns for the last pass - movers back to 4 % under `gobo_scatter` (v2.3.1: the GOBO half of the user's 'gobos/prisms' becomes authorable for the first time - the engine registered `gobo_scatter` on 2026-08-22, and it walks _GOBO_RING open/dots/lines/break/star, stepping the wheel only on a frame a head is already dark and reaching the wheel ONLY through set_gobo, so MidMovingHead's GOBO_MAX 127 clamp still binds. Drops 1 / 3 / 5 are PRISM silhouettes and this one is the GOBO silhouette, so the four lit passes are not one repeated word. NOTE, measured: the generative drop envelope still owns the heads from 124.650 to 135.725 under `exclusive` (critic_angst_v3 P0-1, owner ENGINE), so THIS cue does not reach the fixtures on today's wire - the render is byte-identical with or without it. It is authored where it belongs and the cue sheet records both the authored choice and the wire truth)", "movers", "program", {"name": "gobo_scatter"})
burst(T(on("kick", 105, 0)), "bar 9 (126.151: kick + snare + wub at 1.0): 8 Hz burst, 375 ms", hz=8.0, ms=375)
stairs_rt(B(105, 7), "bar 9 slot 7: ROUND-TRIP STAIRS under canon", 0.38, beats=1.0)
onset_lane(T(127.45), "the '...' aside (127.486): the syllable flips the picture (vocal lane)", "lasers", 0.25, "vocal", {"yflip": {"unit": "both", "steps": "x"}})
stairs_rt(B(106, 4), "bar 10 beats 2-3: ROUND-TRIP STAIRS (the '...' bar, after the aside's flip)", 0.38, beats=1.0)
lstep(T(128.25), "bar 10 slot 7 (the aside's tail): the diamonds BREATHE 0.41 -> 0.32 and back", "size", 0.32, 250, env=[3, 4, 3])
gesture(T(on("kick", 107, 0)), "bar 11 (the kick at 128.554): YELLOW stab, 4 frames", "color_snap", color="c1", frames=4)
stairs_rt(T(on("wub", 107, 6)), "bar 11 (the loudest hit, 129.19): ROUND-TRIP STAIRS under canon's last bar - the pair converges ON the white stab", 0.38, beats=1.0)
lstep(T(on("wub", 107, 6)), "bar 11: the reprise's LOUDEST low hit (the wub at 129.19 with the lead, both 1.0) - WHITE stab, 4 frames", "color", "white", 100, onsets="wub")
size_stab(T(on("wub", 107, 6)), "bar 11: ... and the diamonds contract to 0.22 on it", 0.22, 150, [0, 1, 4], onsets="wub")
# bar 108: the FILL - the wub ladder chopped, two colours per bar (r3 word), the kick roll walked
gesture(T(on("kick", 108, 3)), "bar 12 FILL (the kick at 130.052, with the stairs): YELLOW stab (4 frames) - two colours per bar, the r3 word", "color_snap", color="c1", frames=4)
gesture(T(on("wub", 108, 11)), "bar 12 FILL (the wub at 130.856, lvl 1.0 - the fill's last bass note): YELLOW stab (4 frames)", "color_snap", color="c1", frames=4)
state(B(108), "bar 12 FILL (129.767): the canon ENDS - MIRROR x 0.28, the diamonds in step again for the fill", unit="both", symmetry="mirror", x=0.28)
cue(B(108), "bed: ceiling shockwave for the fill (program change every <= 4 bars)", "ceiling", "program", {"name": "shockwave"})
stairs_rt(T(on("kick", 108, 3)), "bar 12 FILL (the kick roll from 130.052): ROUND-TRIP STAIRS 0.28 -> 0.66 -> 0.28 under the roll", 0.38, beats=1.0)
burst(T(on("kick", 109, 0)), "bar 13 (130.943, the kick at 1.0): 6 Hz burst 250 ms", hz=6.0, ms=250)
STAGE1 = 131.067
dim_state(T(STAGE1), "movers", 0.10, "KEEPER-grade 131.067: the two-stage kill, stage 1 (the shallow 5-beat dip, -22 dB) - the movers sink")
dim_state(T(STAGE1), "ceiling", 0.10, "131.067 stage 1: the ceiling sinks")
state(T(STAGE1), "131.067 stage 1 (the shallow 5-beat dip): the diamonds SINK to 0.26 (a statement - the room sinks with the dip)", unit="both", size=0.26)
stairs_rt(T(131.521), "bar 13 (the aside's first syllable, 131.521): ROUND-TRIP STAIRS 0.28 -> 0.66 -> 0.28 over 1.4 beats, ending before the kill", 0.38, beats=0.7)
onset_lane(T(131.50), "the '...' aside (131.521 / 131.695): the voice cuts the picture - yflip on each syllable", "lasers", 0.25, "vocal", {"yflip": {"unit": "both", "steps": "x0"}})
lstep(T(on("wub", 109, 8)), "bar 13: the wub + lead at 131.788 (1.0) - WHITE stab, 4 frames", "color", "white", 100, onsets="wub")
size_stab(T(on("wub", 109, 8)), "bar 13: ... and the diamonds pop to 0.41 (the Y_HI cap) on it", cap_size(Y_HI), 150, [0, 1, 4])
KILL3, REST3 = 132.167, 133.180
state(T(KILL3 + 0.003), "KEEPER 132.167 - stage 2 of the kill (the sharpest single-frame low-band fall in the track): lit:false ON the keeper instant", unit="both", lit=False)
lstep(T(REST3 - 0.21), "the VOID before the early re-entry: 210 ms, ending AT 133.180 (the music re-enters 187 ms BEFORE its own bar line - authored to the sound, like v1)", "lit", 0, 210)
dim_state(T(KILL3), "movers", 0.0, "KEEPER 132.167: movers dark (state)")
dim_state(T(KILL3), "ceiling", 0.0, "KEEPER 132.167: ceiling dark")
dim_state(T(KILL3), "triangle", 0.0, "KEEPER 132.167: triangle dark")
cue(T(KILL3 + 0.02), "KEEPER 132.167: room blackout, released 110 ms before the early re-entry", "room", "hold", {"carrier": "blackout"}, dur=round(REST3 - 0.110 - KILL3 - 0.02, 3))
state(T(KILL3 + 0.45), "the early re-entry's scene, re-based IN THE DARK: the HERO X - X-CROSS, CROSSED x 0.25 (L 0.75 / R 0.25), YELLOW, back at the TOP at 0.40 (a hero: the re-hit pops it to the cap 0.50)",
      unit="both", lit=False, pattern="x_cross", symmetry="crossed", x=0.25, color="c1", size=0.40, y=Y_TOP)
gesture(T(REST3), "KEEPER 133.180 - THE EARLY RE-ENTRY (187 ms before the bar): RE-HIT (red on the yellow X, 0.50, 2 frames of its own colour; gate 8, see 97.370) WITH the sound, not the grid", "rehit", size=0.50, color="c2", frames=2)
state(T(REST3), "... and the statement re-lights (deferred one frame behind the re-hit)", unit="both", lit=True)
gesture(T(REST3 + 0.05), "... RED for 14 more frames behind the re-hit's 2 (P2-6) on the yellow X", "color_snap", color="c2", frames=14)
ACT2 = 134.400
hero(REST3, ACT2 - 0.01, "the hero X of the early re-entry, bar 15", led="depth_wave", b0=111, nbars=1)
cue(T(REST3), "bed: movers drop slam program for the exit", "movers", "program", {"name": "drop_slam"})
burst(T(on("kick", 111, 0)), "THE EXIT 1/3 (133.375, kick + snare at 1.0): 8 Hz burst, 375 ms", hz=8.0, ms=375)
stairs_rt(T(on("kick", 111, 0)), "THE EXIT 1/3 (with the burst, 133.375): ROUND-TRIP under crossed - the X closes (0.25 -> 0.45) and re-opens over 1.5 beats", 0.20, beats=0.75)
lead_punches("restart-exit", tb(111, 1), tb(111, 6), lvl_min=0.9, max_per_bar=2, keep=0.06)
black(T(on("kick", 111, 8)), "THE EXIT 2/3 (134.145, kick + snare + wub): BLACK STAB, 3 frames")
size_stab(T(on("kick", 111, 8) + 0.080), "THE EXIT 2/3: ... the X steps down to 0.30 and HOLDS to the last hit", 0.30, 105, [0, 4, 0], onsets="kick")
lstep(T(on("wub", 111, 10)), "THE EXIT 3/3 (the wub at 134.336, 1.0 - the last hit of act 2): WHITE stab, 4 frames", "color", "white", 100, onsets="wub")
size_stab(T(on("wub", 111, 10)), "THE EXIT 3/3: ... and the X contracts to 0.22 on it", 0.22, 64, env=[0, 2, 0], onsets="wub")
state(T(ACT2), "act2_close (134.400, measured 167 ms early): the low-pass closes - the lasers CUT (lit:false): 20 s of laser darkness begins", unit="both", lit=False)
W3 = emit_ride("restart", tb(99), tb(105), sizes=SZ_DN,
               quiet_kick=0.25, quiet_wub=0.20, quiet_snare=0.30, budget=24, cap_per_bar=7, snare_cycle="p", wub_cycle="pps", punch=(0.18, -0.18, 0.22, -0.16), sweep_answers=False,
               gate_busy=[(tb(97), SPIN0), (KILL2, KILL3)],
               dark_spans=[(KILL2, REST2)], canon_spans=[(tb(104), tb(108))],
               shapes=[(tb(99), SPIN0, SH3), (SPIN0, KILL2, SH3_SPIN), (REST2 - 0.07, KILL3, SH3_B)],
               size_override=[(119.50, SPIN0, SZ_DN_HI), (SPIN0, KILL2, SZ_SPIN), (REST2 - 0.07, KILL3, SZ_DN_HI)], size_fallback=True, ladder=True,
               walk=(0.12, 0.22, 0.12, 0.0, -0.12, -0.22, -0.12, 0.0))
W3 += emit_ride("reprise", tb(105), KILL3, sizes=SZ_DN,
                quiet_kick=0.25, quiet_wub=0.15, quiet_snare=0.30, budget=44, cap_per_bar=9, snare_cycle="s", wub_cycle="p", punch=(0.18, -0.18, 0.22, -0.16),
                sweep_answers=False, colour_answers=False,
                gate_busy=[(KILL2, KILL3)],
                dark_spans=[(KILL3 - 0.05, KILL3 + 0.1)], canon_spans=[(tb(104), tb(108))],
                shapes=[(REST2 - 0.07, KILL3, SH3_B)],
                size_override=[(REST2 - 0.07, KILL3, SZ_DN_HI)], size_fallback=True, ladder=True,
                walk=(0.12, 0.22, 0.12, 0.0, -0.12, -0.22, -0.12, 0.0))
lead_punches("reprise", tb(105), KILL3, lvl_min=0.7, x_busy=[(STAGE1 - 0.05, STAGE1 + 0.2)], max_per_bar=2)
emit_rests("restart", tb(97), KILL3, W3, solo_first="R", prefer_solo=True, avoid=[(tb(97), tb(98, 2)), (119.05, 119.35), (SWEEP0 - 0.1, 120.95), (KILL2 - 0.1, REST2 + 0.3), (STAGE1 - 0.1, KILL3 + 0.1), (tb(104) - 0.25, tb(104) + 0.05), (127.55, 128.05)], canon_spans=[(tb(104), tb(108))])
ride_bed(98, 3)
hero(SPIN0, KILL2, "the spinning plus pair, bars 5-6", led="depth_wave", b0=101, nbars=1)
ride_bed(103, 2, tri=False)
ride_bed(105, 4, tri=False)
plan(97, section="restart (r3)", statement="pre-hit flash 116.312 -> scene CROSSED red WIDE FAN (behind the void) -> WHITE crossed 4 LIT fr at 1.0 -> YELLOW + the X-CROSS at the top (0.50) at +100 ms, the X HELD through beat 1 -> un-cross beat 2 (BOTH heads lit) -> mirror x 0.35 beat 3",
     ticks="hand-authored: the wub + kick at 116.727 contract the crosses + a red stab; beat 2 = the L-only T1 stab (L 0.34 for 150 ms, R holds - the recipe's beat-2 word); SHAPE CHOPS x_cross -> PLUS (slot 5.5), -> THIN PLUS (slot 9.2) and -> FOUR-POINT STAR on the thin plus's return (slot 11.2): three rungs, a cross that rotates by shape - THE CROSSES announced",
     gestures="white_hit, red stabs (the wub 116.727, the R solo), UN-CROSS (both heads seen opening), R SOLO + YFLIP CUT (beat 3), black stab (slot 10), 6 Hz burst on bar 2 beat 1",
     bed="void dark -> movers stay FULLY OFF (0.0) through the whole restart + drop_ride keeps them travelling + pose AUTO; ceiling WHITE POP + shockwave, rests 0.10; triangle dips; hue ember",
     why="Rank 3: the pre-hit flash (the r3 word), the held cross, the beat-2 L stab + beat-3 R solo, three chops in bar 1 on a new family - strictly more events and primitives than the main drop; the largest step in the file gets the tallest picture (the crosses at the top) after a tick train built it")
for b in range(98, 112):
    plan(b, section="restart (r3)" if b < 105 else "reprise",
         statement={99: "bars 3-4 CARRIER (in the wipe's black): the X-CROSS at Y_HI 0.84, 0.41 (one step under the top - P1-3)", 101: "HERO: the SPIN - PLUS pair OPPOSED spin 0.15 back at the TOP (0.50 = the cap for dev 1.0), yellow, bed ducks (its own chase)", 102: "KEEPER 122.568 ONE-BAR KILL: lit:false on the keeper (the restore's scene re-based in the SAME statement, in the dark: MIRROR, diamond, red, spin off, Y_HI 0.84) + the 2-beat void", 103: "KEEPER 123.768 RE-HIT (yellow, 0.41, BOTH heads on the frame - P0-2; the colour held 16 frames = a beat, P2-6) - DIAMOND (the rotating square), RED, at Y_HI", 104: "CANON opens on the downbeat (R an 8th late) for bars 8-11; L yellow split (104-105)",
                    109: "131.067 stage 1: the diamonds sink to 0.26, the bed sinks", 110: "KEEPER 132.167 stage 2: lit:false + the 2-beat void; 133.180 KEEPER THE EARLY RE-ENTRY: RE-HIT on the HERO X (x_cross CROSSED, yellow, 0.50 at the top, the colour held)", 111: "THE EXIT: burst -> black + step down -> white stab + contraction -> 134.400 CUT"}.get(b, "held"),
         ticks=({98: "the snare roll (7 x 100 ms): a DIP LADDER on every tick (0.40 -> 0.28 -> 0.40), chops to plus / thin_plus on the 1st and 5th; the round trip under it"}.get(b,
                "every cluster on the sound: bass -> a RUNG among plus / thin_plus / four_point_star / the three-blade PROPELLER / the six-armed SNOWFLAKE held TO THE NEXT NOTE (2 in 3: a cross that changes its arm count by shape) or a stab DOWN from the cap; EVERY crack -> SQUARE / FOUR-SQUARES snap held to the next note (a refused snap goes to x / the aperture; the gate is the hand layer's here); kick -> walk step (0.12 / 0.22 off the pair, held to the next note); a sweep does not count as the note's answer (P0-1)" if b < 101 else
                "under the spin: the bass 8ths rung x_cross / thin_plus / snowflake / four_point_star (held to the next note, 2 in 3 - the rest are stabs DOWN); crack -> hourglass snap" if b < 102 else
                "bass -> rungs among square / plus / four_squares / x_cross / propeller (the rotating square, held to the next note) or stabs; crack -> SQUARE-VERTICES / HEXAGON-VERTICES snaps (the dots group); kick -> walk steps (the kick's x goes to L under canon)" if b < 105 else
                "THE REPRISE RIDE (its own ride, bars 105-111): EVERY bass note a rung among square / plus / four_squares / x_cross / propeller held to the next note (a refused rung is a stab DOWN); the crack goes to the APERTURE (a 2-frame stab, declared snare: the snare owns the pattern in r3 but the 150 ms floor refuses most snaps here and the gate is the hand layer's); kick -> walk step; a colour stab or a sweep on a note does not stop it taking a rung" if b < 109 else
                "the 131.788 hit: white stab + pop; the '...' syllables flip the picture; the exit's three hits hand-authored")),
         gestures={98: "6 Hz burst (beat 1); ROUND-TRIP STAIRS (beats 2-3)", 99: "WIPE-THROUGH 0.6 (the wub 119.115) + black stab; the carrier steps to Y_HI inside the black", 100: "ANGLE SWEEP: the X turns an eighth turn INTO a plus (0.48 half-turns/s) and lands there; ROUND-TRIP STAIRS (beats 2-3); BLACK STAB on the off-beat (slot 10)", 101: "ROUND-TRIP STAIRS under the spin (1.9 beats, ends before the kill); red stabs", 103: "ROUND-TRIP STAIRS from the wub 124.0 (1.8 beats, ends before the canon opens); L SOLO + yellow stab on the wub 124.291 (no yflip under the solo: one head cannot flip alone)", 104: "ROUND-TRIP STAIRS under canon (the snare 125.362); the split", 105: "8 Hz burst (126.151); ROUND-TRIP STAIRS (slot 7)", 106: "ROUND-TRIP STAIRS (beat 2, after the '...' flip); L SOLO (the rest darkens L under canon: an R-side solo replays an 8th late)", 107: "ROUND-TRIP STAIRS starting ON the loudest hit (129.19) with the yellow stab, WHITE stab + contraction", 108: "FILL: two YELLOW stabs (two colours per bar), ROUND-TRIP STAIRS under the kick roll", 109: "6 Hz burst (130.943), stage 1 sink, ROUND-TRIP STAIRS starting ON the '...' flip (131.521, 1.4 beats, ends before the kill), white stab + pop (131.788)", 110: "the kill, the early RE-HIT", 111: "THE EXIT: 8 Hz burst (133.375) with the ROUND-TRIP under crossed on the same instant (the X closes and re-opens), lead punches, black stab (134.145), white stab (134.336)"}.get(b, "-") + (" · rest (solo) in the gap" if b < 109 else ""),
         bed=("bed DUCKED (state) under the spin, its own dip chase" if b == 101 else "KEEPER kill: all three dark (state) + blackout" if b in (102, 110) else "stage 1: movers 0.10 x scale, ceiling 0.10" if b == 109 else "bed DUCKED under the hero X, its own dip chase" if b == 111 else "movers DIP chase (2-beat cycle) + drop_ride / center_bloom; ceiling rests 0.10, pulses every other bar; triangle heartbeat"),
         why={98: "the snare roll is the first thing the reprise says: a dip ladder on every tick (T1 has no rate ceiling), chops where the 150 ms floor lets them", 100: "the only rotation gesture in the show, where the bar is sparse enough to read it: the X turns INTO a plus (an eighth turn - a quarter turn of an X is an X again), inside the measured smooth band, and stays there until the spin", 101: "the spin is the between-drops wow reserved for rank 3: a plus spinning opposed reads as rotation where a fan does not; sized to the cap so L14 reads 0",
              102: "the fingerprint doublet: off / on at exactly one-bar spacing; the re-hit coloured, not white; the second internal re-entry with its own void is the r3 word; the scene re-bases under MIRROR so both heads re-light on the frame (P0-2)", 103: "the rotating square (diamond <-> square chops) at Y_HI + the r3 two-colour split; canon opens on the next downbeat: everything r2 had plus a new family", 108: "fill bar: two colours per bar (r3), the kick roll walked under a round trip, the wub ladder chopped",
              110: "the v1 keeper kept verbatim: the room hits WITH the early sound (133.180), not with the grid - on the hero X at the top", 111: "the exit: three hits, three words (burst / black + step / white + contraction), then the cut with the low-pass at 134.400"}.get(b, "ride: the crosses rotate by shape, each rung held to the next note; the density is distinct events across lanes, never sub-floor chops; a sweep in every bar but the kills'"))

# ══════════════════════════════════════════════════════════════════════
# ACT 2 CLOSE + ACT 3  (134.400 -> 175.364)   the Watts monologue: darkness, one arrival, sentence cadence
# ══════════════════════════════════════════════════════════════════════
ACT3 = 135.767
MONO = 141.787                      # anchor 4: the monologue over a dark bed
P1E, P2S, P2E, P3S, P3E, P4S, P4E = 147.876, 149.293, 153.107, 154.924, 165.889, 168.101, 169.895
TURN = 174.164
dim_state(T(ACT2), "movers", 0.06, "act2_close 134.400: movers sink to 0.06 (x scale) - the room sinks with the low-pass")
dim_state(T(ACT2), "ceiling", 0.06, "134.400: ceiling sinks")
dim_state(T(ACT2), "triangle", 0.06, "134.400: triangle sinks")
cue(T(ACT3), "act 3 (135.767): palette ember - coals in the dark", "look", "palette", {"name": "ember"})
# v2.3.1 P1-1 (critic_angst_v3): the `pose sky` pin used to sit here, and
# dmx/show.py is explicit that a pinned pose "outranks the program's own aim" -
# so for all 33 bars of the monologue the booth heads' pan/tilt moved in 0.8 %
# of frames and the mid heads' in 0.6 %, the only such stretch in the file, in
# the one section where the lasers are (correctly) dark for 15.90 bars and the
# movers are the only surface left breathing. The pose is handed back to the
# program: `breakdown_drift` aims, and its label stops being false.
cue(T(ACT3), "bed: movers pose AUTO - `breakdown_drift` aims and the silhouette WALKS through the monologue (v2.3.1 P1-1: a pinned pose outranks the program, so the pin is gone)", "movers", "pose", {"name": "auto"})
cue(T(ACT3), "bed: movers breakdown drift (moving, slow)", "movers", "program", {"name": "breakdown_drift"})
cue(T(ACT3), "bed: ceiling embers", "ceiling", "program", {"name": "embers"})
state(T(MONO), "MONOLOGUE p1 (141.787, anchor 4): the lasers stay DARK - but the statement is re-based in the dark for the arrival (a LINE, blue, 0.22, low, liquid; palette night) so no hold exceeds 16 bars and the CH4/CH5 change is hidden",
      unit="both", lit=False, pattern="line", color="c1", size=0.22, x=0.5, y=Y_LOW, wave=0.12, flow=0.0, yflip=0, angle=0.0, spin={"v": 0.0, "ccw": False}, symmetry="unison", palette="night")
state(T(P3S), "THE ARRIVAL (154.924, p3 - the longest sentence in the track, 10.97 s): out of 20 s of laser darkness ONE liquid LINE returns, LOW (y 0.55), blue, thin - timed to the sentence",
      unit="both", lit=True, size=0.22)
lstep(T(P3S + 0.020), "the arrival DRAWS IN: size 0.22 -> 0.40 over 1.18 s, one continuous aperture ramp (CH16 write-on is refused, so the aperture draws it). v2.3.1: this was a 4-step pattern lane - four counted events and four 10-byte snaps; it is now ONE excursion and 46 bytes of CH8 in 1-byte steps, which is what 'slow parameter movement' means and what leaves act3 the budget for its breaths", "size", 0.40, 1180, env=[47, 0, 0])
state(T(P3S + BAR), "... the line holds at 0.40", unit="both", size=0.40)
# v2.3.1 P2-1 (critic_angst_v3): the arrival then held a byte-identical laser
# frame for 9.78 s (156.050-165.825) and the p4 line for another 6.05 s - inside
# L6's 16-bar cap and inside the passage the user licensed, but "slow parameter
# movement" was authored nowhere in those 14 bars. One breath per spoken phrase,
# at the slow end: ~20 bytes of CH8 over 2.4 s of ramp = a byte every ~120 ms.
lstep(T(157.300), "p3, phrase 1: the line BREATHES IN over 4.8 s - 0.40 -> 0.32 and back, a byte of CH8 every ~120 ms. The monologue's lasers stay one sustained statement; what moves is the aperture, over bars", "size", 0.32, 4800, env=[96, 0, 96])
lstep(T(162.300), "p3, phrase 2: and OUT - 0.40 -> 0.46 and back over 3.5 s, ending before the sentence's own rest at 165.889", "size", 0.46, 3500, env=[70, 0, 70])
lstep(T(P3E), "p3 ends (165.889): the line RESTS for the pause (2.2 s) - sentence cadence", "lit", 0, round((P4S - P3E) * 1000.0, 1))
state(T(P4S), "p4 (168.101, the last small line): the line returns as a DASHED LINE (same class), 0.30", unit="both", lit=True, pattern="dashed_line", size=0.30)
lstep(T(168.400), "p4: the dashed line breathes ONCE across the whole phrase - 0.30 -> 0.38 and back over 5.6 s (a byte every ~140 ms), ending before the turn at 174.164 (v2.3.1 P2-1)", "size", 0.38, 5600, env=[112, 0, 112])
state(T(TURN), "outro_phrase_turn (174.164, exactly 32 bars after act 3 began): the line thins to 0.20 - the room strips to one element before the final line", unit="both", size=0.20)
lstep(T(174.900), "v2.3: the BREATH before the bloom - the line goes out at 174.900 and stays out until the keeper (959 ms, ending AT 175.860). The drop template's void, applied to the quiet climax: the filter re-open has to arrive out of darkness", "lit", 0, 959)
for tp, why in ((MONO, "p1 in"), (P2S, "p2 in"), (P3S, "p3 in"), (P4S, "p4 in")):
    cue(T(tp - 0.05), "bed: movers swell on the sentence START at %.3f (%s - the voice's real cadence, not a clock)" % (tp, why), "movers", "step", {"dim": "dim", "value": 0.18, "dur_ms": 700})
for tp in (P1E, P2E, P3E, P4E):
    cue(T(tp), "bed: the ceiling breathes out on the sentence END at %.3f" % tp, "ceiling", "step", {"dim": "dim", "value": 0.14, "dur_ms": 900})
pattern(T(ACT3), "bed: ceiling breathes per 2 bars under the monologue, low", "ceiling", 2, 16, {"dim": {"base": 0.04, "hit": 0.10, "steps": bars_str("x-----------", "5-----------")}})
onset_lane(T(MONO), "bed: the triangle is the VOICE - one syllable in four, back on the next (vocal lane)", "triangle", 28, "vocal", {"dim": {"base": 0.04, "hit": 0.20, "steps": "x_.."}})
dim_state(T(TURN), "movers", 0.0, "174.164: movers OUT - strip to one element (the laser line + the triangle) before the final line")
dim_state(T(TURN), "ceiling", 0.0, "174.164: ceiling OUT")
for b in range(112, 146):
    plan(b, section="act2_close" if b < 113 else "act3",
         statement={112: "134.400 CUT (lit:false)", 118: "141.787 monologue p1 (anchor 4): dark; the line re-based in the dark", 129: "154.924 THE ARRIVAL: one blue LIQUID LINE, low, draws in 0.22 -> 0.40 over 2 beats", 138: "165.889: the line rests (sentence pause)", 140: "168.101 p4: a DASHED LINE, 0.30", 145: "174.164: the line thins to 0.20"}.get(b, "dark" if b < 129 else "line held" if b < 138 else "dark" if b < 140 else "dashed line held"),
         ticks=("ONE slow size breath per spoken phrase (v2.3.1 P2-1): 0.40 <-> 0.32 from 157.300, 0.40 <-> 0.46 from 162.300, 0.30 <-> 0.38 from 168.400 - a byte of CH8 every 120-140 ms" if b >= 129 else "-"), gestures="-",
         bed="movers pose AUTO + breakdown_drift (v2.3.1: the heads WALK - the `pose sky` pin froze them for all 33 bars), swelling on each sentence START; the ceiling breathes out on each sentence END; triangle = the voice (1 in 4 syllables); 174.164 movers + ceiling OUT",
         why="Act 3: the emotional centrepiece - <= 0.4 laser ev/bar by law, dark > 50 %, ONE arrival timed to the longest sentence, rests on the real pauses, the bed authored to the voice's cadence; everything low (the user's direction)")

# ══════════════════════════════════════════════════════════════════════
# THE FINAL LINE + OUTRO + TAIL  (175.364 -> 202.246)
# ══════════════════════════════════════════════════════════════════════
REOPEN = 175.860                    # KEEPER: the filter re-open, the mel-novelty global maximum
END = 191.050                       # the button: music_end (measured, 87 ms after the bar)
state(T(REOPEN), "KEEPER 175.860 - THE FILTER RE-OPEN on the final line ('No amount of anxiety makes any difference...', the loudest vocal in the track): the line BLOOMS INTO COLOUR - the SEG16 GRADIENT flowing (flow 0.28), size 0.40 - colour IS the show, exactly as the spectrum re-opens (v2.3.1: 0.34 -> 0.40, so the outro's decay has 48 bytes of CH8 to spend and still lands ABOVE the 0.20 hot-beam floor - a small picture with a parked galvo is a burn risk the envelope forbids)",
      unit="both", lit=True, pattern="line", color="c2", flow=0.28, size=0.40)
dim_state(T(REOPEN), "movers", 0.25, "KEEPER 175.860: the movers re-open WITH the filter")
dim_state(T(REOPEN), "ceiling", 0.25, "KEEPER 175.860: the ceiling re-opens")
cue(T(REOPEN), "KEEPER 175.860: palette aurora - the breakdown sky's colour, resolved", "look", "palette", {"name": "aurora"})
cue(T(REOPEN), "bed: movers drift, pose auto - one slow exhale", "movers", "pose", {"name": "auto"})
cue(T(REOPEN), "bed: movers drift", "movers", "program", {"name": "drift"})
cue(T(REOPEN), "bed: ceiling depth_wave - the room exhales", "ceiling", "program", {"name": "depth_wave"})
pattern(T(REOPEN), "bed: movers breathe per 2 bars as the music decays", "movers", 2, 7, {"dim": {"base": 0.08, "hit": 0.22, "steps": bars_str("x-----------", "5-----------")}},
        vary={"cycle": ["A", "A", "B", "A"], "B": {"lanes": {"dim": {"steps": bars_str("7-----------", "3-----------")}}}})
pattern(T(REOPEN), "bed: ceiling breathes", "ceiling", 2, 7, {"dim": {"base": 0.06, "hit": 0.18, "steps": bars_str("x-----------", "4-----------")}})
onset_lane(T(REOPEN), "bed: the triangle follows the final line's syllables (1 in 3, back on the next)", "triangle", 4, "vocal", {"dim": {"base": 0.05, "hit": 0.22, "steps": "x_."}})
lstep(T(179.612), "v2.3: the final line ENDS (annex speech_end 179.612) and the room goes DARK with it - 4.8 s, spanning the last 1.46 bars of the line and the first 2.54 bars of the outro, then the gradient returns for the decay. The outro used to be 8 bars of continuous beam with no rest at all", "lit", 0, 4800)
lstep(T(RELIGHT - 0.012), "v2.3.1 P1-4 (critic_angst_v3): THE OUTRO EXHALES. The gradient line re-lights at 184.412 and used to hold CH8 at 86 with ZERO bytes of swing for the last 8 bars - one wire event in 20.9 s, the passage closest to the boredom line and the last thing the audience sees. It now DECAYS with the music: size 0.40 -> 0.21 in one monotone ramp, 48 bytes of CH8 (102 -> 54) at a byte every ~138 ms, and never under CH8 51 - the envelope forbids a small picture over a parked galvo, still running when the button cuts it black. The cue is authored 12 ms BEFORE the relight so the ramp is already live on the first lit frame (the schedule runs 75 ms ahead), which also keeps the `outro` section at ZERO laser cues - L4 prices an outro at 0.10 laser ev/bar, i.e. none at all in 8 bars. One cue, no new vocabulary, and the flow / wave the fixture animates stay exactly as they were", "size", 0.21, 6800, env=[272, 0, 0])
state(T(END), "THE BUTTON (191.050, music_end - a -15.9 dB cut in 100 ms, measured 87 ms after the bar): the lasers go black ON the cut (lit:false) - the show ENDS DARK", unit="both", lit=False)
cue(T(END), "the button: movers out with the cut", "movers", "step", {"dim": "dim", "value": 0.0, "dur_ms": 300})
cue(T(END), "the button: ceiling out", "ceiling", "step", {"dim": "dim", "value": 0.0, "dur_ms": 300})
cue(T(END), "the button: triangle out", "triangle", "step", {"dim": "dim", "value": 0.0, "dur_ms": 300})
for b in range(146, 169):
    plan(b, section="final_line" if b < 151 else "outro" if b < 159 else "tail",
         statement={146: "174.900 the BREATH: the line goes OUT for 959 ms, ending AT the keeper (v2.3) -> KEEPER 175.860: the line blooms into the SEG16 GRADIENT (flow 0.28), 0.40, out of darkness", 149: "179.612 the final line ENDS (annex speech_end) and the room goes DARK with it - 4.8 s, through the last 1.46 bars of the line and the first 2.54 bars of the outro (v2.3)", 153: "the gradient line RETURNS for the decay - and DECAYS with it: one monotone size ramp 0.40 -> 0.21, 48 bytes of CH8 at a byte every ~138 ms, running until the button cuts it (v2.3.1 P1-4)", 159: "191.050 THE BUTTON: black on the cut"}.get(b, "dark" if 149 <= b < 153 else "gradient line DECAYING (0.40 -> 0.21)" if b < 159 else "dark"),
         ticks=("ONE slow size decay across the whole lit outro (v2.3.1 P1-4)" if 153 <= b < 159 else "-"), gestures="-",
         bed=("movers + ceiling re-open at 175.860 (aurora), drift breathing per 2 bars; triangle on the final line's syllables" if b < 159 else "all out on the cut"),
         why=("v2.3 DYNAMIC RANGE: the filter re-open is the track's novelty maximum, so the drop template's VOID is applied to it - the line goes out for 959 ms and the bloom arrives out of darkness. When the last word lands (179.612) the room goes dark WITH it for 4.8 s: the outro used to be 8 bars of continuous beam with no rest at all, and it now carries a 2.5-bar hole before the gradient returns for the decay" if b < 159 else "the button: black on the cut, authored to the sound; the reverb tail is dark"))

# ══════════════════════════════════════════════════════════════════════
# v2.3 DYNAMIC RANGE - the MOVER CHOICE per drop, recorded in the cue sheet
# (the user: "A mix of fully off and ~4 % silhouette maybe with gobos/prisms",
#  "chosen so consecutive drops differ, and recorded per drop in the cue sheet")
# ══════════════════════════════════════════════════════════════════════
for _a, _b, _nm, _lvl, _prog in DROP_MOVERS:
    if _lvl <= 0.0:
        _tag = ("MOVERS FULLY OFF for the whole of %s (dim 0.0) - the user's 'even off fully'. "
                "The dimmer is closed and the heads keep TRAVELLING behind it, so the next "
                "silhouette pass walks in already in motion and nothing about the drop is a wash" % _nm)
    elif _prog == "gobo_scatter":
        _tag = ("MOVERS = a %d %% SILHOUETTE through %s (dim %.2f = byte %d of 255) under `%s` - the GOBO "
                "pass. It walks _GOBO_RING (open/dots/lines/break/star), steps the wheel every 2 bars and "
                "adopts it PER HEAD only on a frame that head is already dark, and reaches the wheel only "
                "through set_gobo, so MidMovingHead's GOBO_MAX 127 clamp binds and no head can be commanded "
                "into a banned band. WIRE TRUTH, measured (critic_angst_v3 P0-1, owner ENGINE): the "
                "generative drop envelope publishes drop_phase='sustain' from 124.650 to 135.725 under "
                "`exclusive` and the DROP KIT renders the heads for the whole of this section, so what the "
                "room actually gets here is the kit's own chase - silhouette dim, prism 0, gobo 0, and the "
                "four mid heads at their reset-default aim. The authored program is the one above and it "
                "will reach the fixtures the moment `_latch_envelope` is guarded with `_tc_exclusive()`"
                % (round(_lvl * 100), _nm, _lvl, round(_lvl * 255), _prog))
    else:
        _tag = ("MOVERS = a %d %% SILHOUETTE through %s (dim %.2f = byte %d of 255) under `%s`, the "
                "authorable program that engages the PRISM (set_prism(True, rotate=0.3) on every front head; "
                "MidMovingHead inverts the band to byte %d and re-clamps it in finalize(), so a show cannot "
                "command a mid head into a banned band). Measured on the wire: prism 166 front / %d mid, "
                "gobo 0 (clamped), dimmer byte <= %d"
                % (round(_lvl * 100), _nm, _lvl, round(_lvl * 255), _prog, int(255 - 0.3 * 127),
                   int(255 - 0.3 * 127), round(_lvl * 255) + 1))
    plan(max(0, int(round((_a - DB0) / BAR))), bed=_tag)

# ══════════════════════════════════════════════════════════════════════
# WRITE  (with the closing audits)
# ══════════════════════════════════════════════════════════════════════
for _c in CUES:
    if _c["track"] == "lasers" and _c["action"] == "pattern" and "size" in _c["params"]["lanes"]:
        _t0 = tcue(_c)
        _t1 = _t0 + float(_c["params"]["len_bars"]) * float(_c["params"]["repeat"]) * BAR
        _ln = _c["params"]["lanes"]["size"]
        _peak = max(float(_ln.get("base", 0.0)), float(_ln.get("hit", 0.0)))
        for _a, _b, _pat, _y in tall_spans(_t0, _t1):
            check_tall(_a, _pat, _peak, _y, "size lane %r (window %.2f-%.2f)" % (_c["label"][:40], _a, _b))
# the chop floor, the closing audit: every pattern instant per unit >= CHOP_MIN_S from the next, or coincident
_inst = {"L": [], "R": []}
for _c in CUES:
    if _c["track"] != "lasers":
        continue
    _t = tcue(_c)
    _us = ("L", "R") if _c["params"].get("unit", "both") in ("both", "alt") else (_c["params"]["unit"],)
    if _c["action"] == "step" and _c["params"].get("dim") == "pattern":
        for _u in _us:
            _inst[_u].append((_t, "chop %s" % _c["params"]["value"], _c["label"][:48]))
            _inst[_u].append((_t + float(_c["params"]["dur_ms"]) / 1000.0, "chop-end", _c["label"][:48]))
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
            raise SystemExit("chop floor: pattern instants %.0f ms apart on %s (min %.0f ms): %.3f %s [%s] -> %.3f %s [%s]"
                             % (_g * 1000.0, _u, CHOP_MIN_MS, _a[0], _a[1], _a[2], _b[0], _b[1], _b[2]))
# the gate audit: every CH1 instant (chops, black stabs, burst edges, solos) >= 150 ms from the next, both units
_g = sorted(r for r in gate_instants(0.0, 210.0) if len(r) == 2)
for _a, _b in zip(_g, _g[1:]):
    if 0.0015 < _b[0] - _a[0] < 0.150 - 1e-6:
        _near = [c["label"][:60] for c in CUES if c["track"] == "lasers" and abs(tcue(c) - _a[0]) < 0.002 or abs(tcue(c) - _b[0]) < 0.002]
        raise SystemExit("gate floor: CH1 instants %.0f ms apart (%.3f %s -> %.3f %s) - a 16th gate at 150 BPM is 10 Hz: %s" % ((_b[0] - _a[0]) * 1000.0, _a[0], _a[1], _b[0], _b[1], _near))
show = dict(HEADER)
show["cues"] = CUES
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(show, fh, indent=1, ensure_ascii=False)
with open(PLAN, "w", encoding="utf-8") as fh:
    json.dump(BARS, fh, indent=1, ensure_ascii=False)
print("wrote", OUT, len(CUES), "cues")
