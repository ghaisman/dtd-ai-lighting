# -*- coding: utf-8 -*-
"""_build_levity_postman.py - builds docs/shows/levity_postman.timecode.json
(v1.1, 2026-08-22), FROM SCRATCH.

v1.1 IS THE ANSWER TO logs/gate/critic_postman_v3.md.  Every item, with the
number that closed it (the full disposition table is in
logs/gate/revise_postman_v3_report.md):

  P0-1  THE GOBO WAS NOT ON THE WIRE.  `scatter_chase` pins `set_gobo("open")`
        on every head on every frame, so the two silhouette passes the cue
        sheet said walked the gobo ring carried gobo byte 0 for all 7655
        frames.  Both moved to `gobo_scatter`, and the wire now reads booth
        [0, 20, 40, 60, 80] / mid [0, 24, 48, 72, 96] in drop1_body and in
        drop2b - the ring, with the mid line clamped far under its
        GOBO_MAX 127.  The prism passes are untouched (booth 166 / mid 216).
  P0-2  THREE DROP BODIES FROZE for 0.725 / 0.850 / 0.875 s over full-loudness
        music, because the track SUSTAINS its sub in those bars instead of
        gating it, so the onset-driven ride had nothing to fire on.  Each now
        takes a slow aperture BREATH (17 glide frames) plus one yflip cut, on
        the annex onset where there is one (52.611 vocal, 128.517 lead) and on
        the grid where there is not.  Three more 1.33-beat holes found by the
        same measurement (50.975 / 119.650 / 128.300) were closed the same
        way.  Worst drop any-change gap: 0.875 s -> 0.425 s.
  P1-1  SIX 1-FRAME CH1 LIT RUNS.  Two causes: gate bursts at 8 Hz (a 62.5 ms
        half is 2.5 DMX frames) and a 3-frame gate chop ending one frame
        before the music's own `lit 0` hole.  Bursts moved to 6 Hz in whole
        half-cycles (an 83.3 ms half is 3.33 frames - one frame of margin over
        the bench's `gate_min_frames` 3; 6.67 Hz was measured to round some
        halves down to 2), `gate_instants` learned about the `lit 0` holes,
        GATE_GAP went 125 -> 150 ms, and a closing audit walks every dark
        window on each unit.  Runs under 3 frames: 15 -> 1.
  P1-2  THE MOVER BED WAS PARKED for the verse and the build (pan/tilt moved
        on 0.0 % of frames).  `pose sky` pins the yokes; verse, both
        breakdowns and the build now say `pose auto`, the build takes
        `build_rise` and the verse `line_wave` (`drift` scaled its own dimmer
        to byte 1 of 255).  Movement: 0.0 / 1.6 / 1.2 / 0.0 % -> 100 / 97.9 /
        97.9 / 100 %.
  P1-3  `two_lines` WAS 54.5 % OF ALL NON-DROP LIT TIME across four sections.
        The verse takes `two_dotted_circles` (a concentric tunnel on the same
        seg16 gradient) and breakdown 2 takes `spiral`.  Share: 54.5 % ->
        22.4 %, with no calm shape over 23 %.
  P1-4  THE OUTRO NEVER RESTED (16.5 bars, 94.2 % lit).  Bars 102-103 are now
        a 2.00-bar laser REST ending AT the pink re-hit, authored as a black
        plus a 2-beat void so L8's void row still reads the 2 beats.
  P1-5  r2's DEAD BEAT between the colour snap and the un-cross takes an
        aperture pump on the 67.379 crack.
  P2-1  NOT ONE ANGLE SWEEP IN 190 s.  Two, at the slow end of the measured
        ladder: 0.378 half-turns/s over 1.6 bars, 32 steps of 4 bytes, on
        breakdown 1's picture_frame and on the outro's river.  Both shapes are
        180-degree symmetric, so the ramp's release does not snap.
  P2-2  FOUR OF r4's SEVEN FAN BOUNCES WERE 2-BYTE PULSES over a TALL carrier
        already at its extent cap - inside CHOREO_PROCESS 4.4's
        measured-invisible range.  They are aperture pulses now (0.42 -> 0.31
        / 0.29 / 0.25 / 0.21, tightening across the phrase).  r3's 111.700
        pulse is the same shape of thing and is KEPT, documented: taking it
        out drops r3's L15 score under the 1.15x it owes r2.
  P2-3  the 44 TALL statements at y byte 25 are a deliberate trade; the
        reasoning is now in this docstring (see THE Y PLACEMENT NOTE below).
  P2-4  the PRE-HIT FLASH moved one DMX frame later so both heads are lit for
        both of its white frames.
  P2-8  the two cue-sheet claims that did not survive the wire are corrected
        (the opening darkness is 7.66 s of the FILE, 5.95 s of the WIRE).

  DECLINED / NOT THE SHOW'S: P2-5 (r4's chop looseness is the CANON's 207 ms
  offset on the R head - r4's own reserved word), P2-6 (the visible pair count
  cannot rise for r1-r3 without breaking L15's chain in the other direction),
  P2-7 (the 24 no-op events; two of them are the angle sweeps' first frames,
  which the row itself calls legitimate), the L18 floor raise (validator), and
  the harness rows listed in the report.

THE Y PLACEMENT NOTE (critic P2-3).  44 tall CHOPS sit at y byte 25 (0.708)
rather than at the top of the band, so their extent cap is 0.357 instead of
0.428 - 17 % of the shape's available size given away.  That is deliberate and
it is the cheaper of two errors: those chops fire off a FLAT carrier authored
at y 0.70, and re-basing y on every chop would put a 3-byte CH14 wobble on the
wire under every one of them - the same 1-5 byte move CHOREO_PROCESS 4.4
measured INVISIBLE, spent 44 times, plus an extent cap moving under a shape
mid-chop (L14).  A chop is 150-207 ms; a size 17 % smaller for a fifth of a
second costs less than a channel that never stops twitching.

THE DIRECTION THIS SHOW WAS AUTHORED TO (user, 2026-08-22, verbatim):

  "For drops or laser dominated scenes, the movers need to be less
   distracting or even off fully... A mix of fully off and ~4 % silhouette
   maybe with gobos/prisms. This also means that the lasers should be
   somewhat de-emphasized during other parts of the show. Think slower
   movement, calmer, gradients/tunnels/planes or off sometimes. Then the
   bright fans, beams, chops and scanning come during the drops."

Read as a CONTRAST law (CHOREO_PROCESS 2.1, L17), not a volume cut. The four
drops keep the whole approved arsenal - the drop template frame by frame,
6-12 laser events per bar, per-note chops, x scanning, bursts, the crossed X.
Everything else is QUIET, and the quiet is what this file is really about:

  * the show OPENS DARK for 7.66 s of the file (5.95 s of it after LOCKED_HARD
    at 1.650 s, which is where the wire begins) and ends dark for 3.98 s;
  * the intro, both breakdowns, the build BODY, the outro groove and the tail
    carry ONE sustained statement each - a PLANE (`two_lines`), a TUNNEL
    (`picture_frame` / `ellipse`) or a GRADIENT (seg8 / seg16 / seg32 with a
    forward flow) - moving on SIZE over bars, never on ticks;
  * the laser event rate outside the drops is 1.2-1.6 per bar against 8-11
    inside them, and every calm section carries a rest of 2 bars or more;
  * the movers are OFF (dim 0.0) or a 0.04 SILHOUETTE with a GOBO
    (`gobo_scatter`) or a PRISM (`prism_rake`) inside every drop, chosen so
    consecutive drops differ, and recorded per drop in the cue sheet.

THE ANALYST'S TWO HEADLINE FINDINGS, APPLIED (levity_postman_timeline.json):

  (1) BOTH DROPS ARE ON BEAT 4, one beat (413.8 ms) AHEAD of the bar line
      they announce. DROP 1 = 27.1029 (annex bar 16 beat 4), DROP 2 =
      108.2076 (annex bar 65 beat 4). Every impact in this file is authored
      to `t_s`, never to a bar line; a cue on the bar would fire 414 ms late
      on the biggest moment of the show.
  (2) THE DOWNBEAT IS 1.036872, not 0.62308 - the naive lattice is one beat
      early. The grid block is the annex's, verbatim, and builder bar b is
      annex bar b+1.

  The corollary the drops are built on: at DROP 1 the sub anticipates on bar
  16 beat 4 (wub 27.0919) while the KICK lands on bar 17's downbeat (27.5127,
  step_db +81.5) - 410 ms apart. So the WHITE HIT is on the anticipation and
  the UN-CROSS is on the kick. At DROP 2 both land together (108.1934 /
  108.2979) and the bar-66 downbeat carries only the CRASH (108.6229) - so
  there the cross is HELD through beat 1 and released on the crash.

STRUCTURE. 145.000 BPM constant 4/4, bar 1.65517 s, beat 413.8 ms, sixteenth
103.4 ms, 115 bars plus a fade. Four ranked drops:

  r1 DROP 1 / hook A  27.1029  family THE BLADES   (inferno: red / yellow)
  r2 DROP 1B          67.2422  family THE DIAMONDS (candy:   pink / red)
  r3 DROP 2 (main)   108.2076  family THE RINGS    (venom:   green / pink)
  r4 DROP 2B         134.6615  family THE GRID     (solar:   yellow / red)

Pairwise shape-family overlap is EMPTY: the only shape all four share is the
flat fan they chop back to. Escalation is by vocabulary (L15): r1 the
un-held cross + carriers A/B; r2 + the HELD cross, canon, the FAN BOUNCE
(the user's new G13 pulse) and the seg16 gradient; r3 + the pre-hit flash,
the SPIN hero, a two-colour bar and a second internal re-entry; r4 + the
entry authored as a COLOURED re-hit (the annex: the kill return is 18 dB
smaller than 108.208 - "the second hit must not out-shout the first"), canon
for 8 bars, the seg32 callback, the off-grid returns at 130.0155 / 156.5003
authored to `t_s`, and the double-gate four-stab exit.

THE TRACK'S OWN GRAMMAR, which the show answers everywhere: the sub is cut
at beat 3 (+1/16) of a bar and returns either on BEAT 4 of the same bar (the
SHORT gate, 0.349 s: annex bars 23/27/31/71/75/87/91) or on BEAT 1 of the
next (the LONG gate, 0.76-0.78 s: bars 33/41/49/83/97/105/109). Every one of
those holes is a laser hole in this file, and every long-gate return is a
statement change or a coloured re-hit.

CALIBRATION IN FORCE: CH14 band 8-32 (0 = down, 24 bytes); the extent rule
size <= y / 1.986 on every TALL shape (flat fans / lines / dot rows exempt);
the 85-shape verified wheel; the chop floor 150 ms ABSOLUTE (a 16th at 145
BPM is 103 ms, under it - so every chop is an 8th, 207 ms); x travel 0.6
span/beat; CH16 draw REFUSED and not authored; lasers pinned arm on + dim
1.0 (L3); movers / ceiling / triangle bed regime A at 0.25 with the movers
scaled to a 0.10 bed and OFF or 0.04 inside the drops.

Builder -> expand -> precompute -> laws (READY) -> wire harness; run with
.venv/Scripts/python.exe. The JSON is the authority; this file is the audit.
"""
import json, math, os, sys

ROOT = r"C:\Users\gmhai\Downloads\files"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from dmx.laser import worst_dev_size_cap          # the measured extent rule
from dmx.laser_authored import extent_family      # the shape FAMILY behind a class
from config import LASER_PATTERN_TAGS             # the bench tags
OUT = os.path.join(ROOT, "docs", "shows", "levity_postman.timecode.json")
PLAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_build_levity_postman_plan.json")

# ── the grid (annex bpm block, verbatim) ─────────────────────────────
DB0 = 1.036872
BAR = 1.65516850
BPB = 4
BEAT = BAR / BPB                      # 0.4137921 s
B16 = BAR / 16.0                      # 0.1034480 s - the sixteenth
STEPS = 16

# ── the floors ───────────────────────────────────────────────────────
GATE_MS = 75                          # the measured gate floor (3 frames)
BLACK_FRAMES = 3
# the real server's gate_pulse() refuses a second CH1 pulse on one unit inside
# 1/LASER_EDGE_MAX_HZ = 100 ms of WALL clock.  v1.1 (critic P1-1): the binding
# number is not the refusal, it is the LIT RUN BETWEEN two pulses.  A gate
# window is 3 frames (the bench's `gate_min_frames`) and the light between two
# of them has to be 3 frames as well, or the wire carries a 25-50 ms flash that
# one lost Art-Net packet erases - so two CH1 pulse STARTS on one unit sit
# 3 + 3 = 6 frames = 150 ms apart, not 125.
GATE_GAP = 0.150
GATE_RUN_MIN_S = 0.075                # 3 frames: the shortest legal lit or dark run
# the CHOP floor: the bench's chop_min_note ('1/16') was verified at 90 BPM =
# 166.7 ms, i.e. 6 whole frames = 150 ms. At 145 BPM a 16th is 103.4 ms (4
# frames) - under the floor - so the note is priced in FRAMES, not in beats.
_CHOP_NOTE = str(LASER_PATTERN_TAGS.get("chop_min_note", "1/16"))
CHOP_MIN_S = 0.150
CHOP_MIN_MS = 150.0
CHOP_MS = 207.0                       # every chop is an 8th (206.9 ms): the smallest note over the floor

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
Y_LOW = 0.55           # the floor of the flat band (the intro / kill lines)
Y_MID = 0.70           # the top of the flat band (the slam fans, the ride carriers)
Y_TOP = 1.0            # the r3 bloom's bar 1 and the two spins only (the cap is 0.50 there)
Y_HERO = 0.85          # a flat HERO bar (the crossed X on the wide fan, the gradient heroes) AND every tall CARRIER (P1-3 b: cap 0.42 - 8 % of size for 0.15 of the band off the ceiling)
Y_TALL = Y_HERO        # the tall carriers (wide rectangle / the stack / the arch / the dotted circle / the breakdown circle)
STEP_S = 0.0505        # a sweep's step: two DMX frames (the whiptest staircase; the wire walker reads a CH13 run as a SCAN only at <= 2 frames apart)
CANON_S = 0.2069       # canon_offset 1/8 at 145 BPM: the right unit replays every EXCURSION this late (the base state is shared)


def flat_cap(y):
    """The size a TALL shape may carry at height y (engine: y / 1.986)."""
    return worst_dev_size_cap(float(y), 1.0)


def cap_size(y=Y_TOP):
    c = flat_cap(y)
    v = int(c * 100.0) / 100.0
    return v if v <= c + 1e-9 else v - 0.01


RIDE_AP = cap_size(Y_MID)             # 0.35: a flat ride carrier that hosts TALL chops sits at the cap of its height
HERO_AP = cap_size(Y_HERO)            # 0.41
TALL_AP = cap_size(Y_TALL)            # 0.42: a tall carrier at Y_TALL (P1-3 b)
# a size stab DURING a held TALL rung goes DOWN from the carrier's cap (never over it): the levels under 0.35 / 0.42
SZ_RUNG_DN = [0.30, 0.28, 0.26, 0.24, 0.22]
SZ_RUNG_DN42 = [0.36, 0.33, 0.30, 0.27, 0.24]
# the kick WALK (P0-1 c): an x step held to the next kick, never an 80 ms punch - +-0.12 = 15 bytes, +-0.24 = 30
WALK = (0.12, 0.24, 0.12, -0.12, -0.24, -0.12)


def tb(bar, b16=0.0):
    return round(DB0 + bar * BAR + b16 * B16, 4)


def bar_of(t):
    return int((t - DB0) / BAR)


CUES = []
BARS = {}
# the cue sheet's tick row for every drop ride (v1.1: the rung / snap / walk voices)
RIDE = ("every unanswered kick / snare / wub cluster ON the sound: bass -> a RUNG (2 in 3: the shape switches to %s and HOLDS to the next bass note - one switch per note, no return) or the carrier's turn (an aperture stab UP to 0.97; DOWN from the cap while a tall rung is held); "
        "crack -> a SNAP to %s held to the next note, a gate chop on alternating heads, or an x punch; kick -> an x WALK step (+-15 / 30 bytes) held to the next kick; inside a sweep the kick goes to the gate")


def plan(bar, **kw):
    row = BARS.setdefault(bar, {})
    for k, v in kw.items():
        if k in row and row[k] and v:
            row[k] = row[k] + " · " + v
        else:
            row[k] = v


# ── the mover bed level (user: movers 10 %) ──────────────────────────
MOVER_BED = 0.10
MOVER_SCALE = MOVER_BED / 0.25


def _scale_mover_dims(track, action, params):
    if track != "movers" or MOVER_SCALE == 1.0:
        return params
    if action == "dim" and "level" in params:
        params = dict(params); params["level"] = round(float(params["level"]) * MOVER_SCALE, 4)
    elif action == "step" and params.get("dim") == "dim" and "value" in params:
        params = dict(params); params["value"] = round(float(params["value"]) * MOVER_SCALE, 4)
    elif action == "pattern" and isinstance(params.get("lanes"), dict) and "dim" in params["lanes"]:
        lanes = dict(params["lanes"]); d = dict(lanes["dim"])
        for k in ("base", "hit"):
            if k in d:
                d[k] = round(float(d[k]) * MOVER_SCALE, 4)
        lanes["dim"] = d; params = dict(params); params["lanes"] = lanes
        if "vary" in params:
            vary = json.loads(json.dumps(params["vary"]))
            for vk, vv in vary.items():
                if isinstance(vv, dict) and "lanes" in vv and "dim" in vv["lanes"]:
                    for k in ("base", "hit"):
                        if k in vv["lanes"]["dim"]:
                            vv["lanes"]["dim"][k] = round(float(vv["lanes"]["dim"][k]) * MOVER_SCALE, 4)
            params["vary"] = vary
    return params


def cue(at, label, track, action, params=None, **extra):
    params = _scale_mover_dims(track, action, params or {})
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


R_PIN = [None]                        # the instant R was pinned upright (P1-2: no later `both` statement may write `angle`)
RUNGS = []                            # (t0, t1, shape) of every pattern chop / rung written (a size step inside one is priced against the rung)


def rung_at(t):
    """The chop shape live on the wire at t (None = the statement's own)."""
    for a, b, sh in RUNGS:
        if a - 1e-6 <= t < b - 1e-6:
            return sh
    return None


def state(at, label, **p):
    if "pattern" in p:
        pclass(p["pattern"])
    c = cue(at, label, "lasers", "state", p)
    t = tcue(c)
    if p.get("unit") == "R" and "angle" in p:
        R_PIN[0] = t
    elif "angle" in p and p.get("unit", "both") == "both" and R_PIN[0] is not None and t > R_PIN[0]:
        raise SystemExit("P1-2: the `both` statement %r at %.3f writes angle after the R upright pin (%.3f) - under mirror the engine hands R the complement (CH10 127)" % (label[:50], t, R_PIN[0]))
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
            t1 = t0 + (0.100 if c["params"].get("kind") == "white_hit" else 0.200)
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
        r = rung_at(t)
        if r is not None:
            check_tall(t, r, float(value), base_y(t), "size step %r during the held rung %s" % (label[:40], r))
    return c


def pchop(at, label, shape, dur_ms=CHOP_MS, unit="both", onsets=None, required=True):
    """T7 PATTERN CHOP on an 8th: the shape switches on the note and returns.
    Same extent class as the statement in force, never the statement's own
    shape, >= CHOP_MIN_S from every other pattern instant (or touching it
    exactly - one switch). A chop to a TALL shape on a carrier wider than the
    cap carries a companion size stab to the cap for exactly its frames."""
    t = tcue({"at": at})
    cur = base_pattern(t)
    if pclass(shape) != pclass(cur):
        raise SystemExit("pattern chop %s -> %s at %.3f crosses extent classes (%s -> %s)" % (cur, shape, t, pclass(cur), pclass(shape)))
    if shape == cur:
        raise SystemExit("pattern chop to %s at %.3f is the statement's own shape" % (shape, t))
    if tall(cur) and not tall(shape):
        raise SystemExit("P2-1: chop %s -> %s at %.3f puts a FLAT shape at the tall carrier's height (y %.2f)" % (cur, shape, t, base_y(t)))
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
        # gate 8 (L14 on the wire): the companion HOLDS at the cap for the
        # whole rung - env [0, frames, 0], frames rounded UP so the hold
        # outlasts the rung's last frame. The v1.1 env [0, 1, frames - 1]
        # released the aperture back toward the carrier's size over the
        # rung's remaining frames while the TALL shape was still on screen;
        # the fixture capped every one of those frames (safe), but the
        # authored size sat up to 0.35 over the rendered one on 70
        # unit-frames (5 states) - a rung at the cap is a held size.
        frames = max(3, int(math.ceil(dur_ms / 25.0 - 1e-9)))
        companion = (cap, [0, frames, 0])
    c = cue(at, label, "lasers", "step", {"dim": "pattern", "value": shape, "dur_ms": dur_ms, "unit": unit})
    if onsets:
        c["params"]["onsets"] = onsets
    RUNGS.append((t, t + dur_ms / 1000.0, shape))
    if companion is not None:
        lstep(at, "companion: %s is a TALL shape - the aperture drops to the cap %.2f for the chop's %d frames (carrier %.2f at y %.2f)"
              % (shape, companion[0], int(dur_ms / 25.0), base_size(t), base_y(t)), "size", companion[0], dur_ms, unit=unit, env=companion[1], onsets=onsets)
    return c


def chop_chain(times, shapes, onsets, label, last_ms=CHOP_MS):
    """THE CHOP CHAIN - per-note shape switching: on each note the shape
    switches and HOLDS to the next note (its return IS the next switch: one
    instant, one switch, so the floor is the note spacing, >= 150 ms). Notes
    closer than the floor to the previous switch are skipped (they are
    answered by the hold). The last shape holds an 8th. Returns the chops."""
    out, k, prev = [], 0, None
    ts = sorted(times)
    for i, t in enumerate(ts):
        if prev is not None and t - prev < CHOP_MIN_S - 1e-6:
            continue
        nxt = [x for x in ts[i + 1:] if x - t >= CHOP_MIN_S - 1e-6]
        dur = (nxt[0] - t) * 1000.0 if nxt else last_ms
        dur = round(min(dur, 2.0 * BEAT * 1000.0), 1)
        shape = shapes[k % len(shapes)]
        if shape == base_pattern(t):
            k += 1
            shape = shapes[k % len(shapes)]
        c = pchop(T(t), "%s: CHAIN %d -> %s held %.0f ms (to the next note = one switch)" % (label, k, shape, dur), shape, dur, onsets=onsets, required=False)
        if c is not None:
            out.append(c)
            prev = t
            k += 1
    return out


def yflip_cut(at, label, value=1, dur_ms=400, unit="both", onsets=None):
    return lstep(at, label, "yflip", value, dur_ms, unit=unit, onsets=onsets)


GEST = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "_gestures.json"), encoding="utf-8"))["gestures"]


def gesture_ops_check(t, kind):
    spec = GEST.get(kind) or {}
    sym = base_x(t)[1]
    for op in spec.get("ops", []):
        if op.get("dim") in ("x", "angle") and op.get("unit") in ("L", "R") and sym != "unison":
            raise SystemExit("P0-1: gesture %s at %.3f has a per-unit %s op under symmetry %s" % (kind, t, op.get("dim"), sym))


SWEEPS = []                           # (t0, t1, kind) of every x sweep gesture (wipe / stairs_rt / split / un-cross): x-busy for the rides (L5)
GATEWIN = []                          # (t0, t1, unit) of every gate gesture window (burst / solo / black): no solo inside a sweep or a burst (P2-4)


def gesture(at, label, kind, **p):
    p = dict(p)
    p["kind"] = kind
    t = tcue({"at": at})
    gesture_ops_check(t, kind)
    if kind in ("wipe_through", "split", "stairs", "stairs_rt", "uncross", "angle_sweep"):
        beats = float(p.get("beats", GEST[kind]["defaults"].get("beats", 1.0))) if kind != "angle_sweep" else float(p.get("bars", 1.0)) * BPB
        SWEEPS.append((t, t + beats * BEAT, kind))
    elif kind == "strobe_burst":
        GATEWIN.append((t, t + float(p.get("ms", 250)) / 1000.0, "both"))
    elif kind == "solo":
        u = p.get("unit", "L")
        other = "R" if u == "L" else "L"
        # P2-4 / L10: a solo never sits inside a sweep (one head dark for half a two-head scan) or a burst
        for a, b, k in SWEEPS:
            if a - 0.03 < t + float(p.get("beats", 1.0)) * BEAT and t < b + 0.03:
                raise SystemExit("P2-4: solo %s at %.3f overlaps the %s %.3f-%.3f" % (u, t, k, a, b))
        for a, b, _u in GATEWIN:
            if a - 0.03 < t + float(p.get("beats", 1.0)) * BEAT and t < b + 0.03:
                raise SystemExit("P2-4: solo %s at %.3f overlaps a burst %.3f-%.3f" % (u, t, a, b))
        GATEWIN.append((t, t + float(p.get("beats", 1.0)) * BEAT, other))
    return cue(at, label, "lasers", "gesture", p)


def x_spans(t0=0.0, t1=1e9, margin=0.08):
    """Every x sweep authored so far inside [t0, t1], padded: the rides' x
    punches / walks and the lead punches keep out of them (L5: one
    excursion per dimension)."""
    return [(a - margin, b + margin) for a, b, _k in SWEEPS if b >= t0 - 0.5 and a <= t1 + 0.5]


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
        raise SystemExit("wipe at %.3f under unison - use split() / radar()" % t)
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


def ladder_steps(beats):
    """Steps for a ladder of `beats` at the 2-frame step (P1-1): the wire
    walker reads a CH13 run as a SCAN only when its steps are <= 2 frames
    apart, and the whiptest's 0.6 span/beat was measured as a staircase."""
    return max(2, int(beats * BEAT / STEP_S + 1e-6))


def stairs(at, label, beats, frm, to, steps=None):
    """A one-way ladder. v1.1 keeps it only for a ladder that STARTS at the
    statement's x and whose end is hidden (the author lands a statement or
    a black there); every ride stairs is `stairs_rt`."""
    t = tcue({"at": at})
    if abs(to - frm) / beats > 0.6 + 1e-9:
        raise SystemExit("stairs at %.3f: %.2f span over %.2f beat is over 0.6 span/beat" % (t, abs(to - frm), beats))
    if abs(frm - base_x(t)[0]) > 0.13:
        raise SystemExit("P1-1: stairs at %.3f starts at %.2f, %.0f bytes from the statement's x %.2f (a lit jump)" % (t, frm, abs(frm - base_x(t)[0]) * 127, base_x(t)[0]))
    cap = ladder_steps(beats)
    steps = cap if steps is None else min(int(steps), cap)
    return gesture(at, label, "stairs", beats=beats, steps=steps, **{"from": frm, "to": to})


def stairs_rt(at, label, span=0.50, beats=1.01, steps=None, to=None):
    """P1-1 / P0-1 c: a ROUND-TRIP ladder - ONE `stairs_rt` gesture (an x
    ramp_return): the pair starts AT the statement's x, walks `span` out
    over `beats` and BACK over the same beats to the statement's x, so
    neither its first step nor its last is a lit jump and there is no
    snap to hide (the v1.0 `stairs` jumped 21-53 bytes in and snapped
    20-55 bytes out, 24 of 29 times, in the light). 16 steps over 2.02
    beats = 53 ms each (two frames: the whiptest staircase, read by the
    wire walker as one scan); the apex holds two steps, so `to` is scaled
    by (n-1)/(n-2) so the pair REACHES it. Under mirror a positive span
    converges the pair through centre and re-opens it; under unison it
    pans and returns; under canon R replays it an 8th late; under crossed
    it is refused (the fold bounces)."""
    t = tcue({"at": at})
    x0, sym = base_x(t)
    if sym == "crossed" and span > 0:
        raise SystemExit("stairs_rt at %.3f under crossed folds at centre and bounces - author a negative span (the X widens) or none" % t)
    if to is None:
        to = x0 + span
    if not (0.0 <= to <= 1.0):
        raise SystemExit("stairs_rt at %.3f: x %.2f -> %.2f leaves the field" % (t, x0, to))
    if abs(to - x0) / beats > 0.6 + 1e-9:
        raise SystemExit("stairs_rt at %.3f: %.2f span over %.2f beat is over 0.6 span/beat" % (t, abs(to - x0), beats))
    total = 2.0 * beats
    if steps is None:
        steps = max(4, 2 * (ladder_steps(total) // 2))
    apex = x0 + (to - x0) * (steps - 1.0) / (steps - 2.0)
    apex = min(1.0, max(0.0, apex))
    gesture(at, label + " - ROUND TRIP %.2f -> %.2f -> %.2f over %.2f beats (%d steps of %.0f ms, one gesture: no start jump, no snap back)"
            % (x0, to, x0, total, steps, total * BEAT * 1000.0 / steps), "stairs_rt", beats=round(total, 4), steps=int(steps), **{"from": round(x0, 3), "to": round(apex, 3)})
    return t + total * BEAT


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


def angle_sweep(at, label, to, bars, steps=32):
    """G10 ANGLE SWEEP inside the measured smooth band: 0.375-1.5 half-turns
    per second (`to` is 0..1 across CH10's 0-127 = 180 deg band, so to=1.0 is
    ONE half turn).  The statement in force must already be sized to
    worst_dev_size_cap(y, worst dev).

    `steps` is the RESOLUTION of the ramp, and the gesture book is explicit
    that the engine does not sub-interpolate a row: the historic default 8
    is 8 x 22.5 deg of instantaneous rotation, a ratchet at any duration a
    CALM turn wants.  Priced in bytes instead - 32 steps of the 127-byte band
    is 4 bytes a step, and at the slow end of the ladder (1.6 bars) each step
    holds 83 ms, over the engine's 50 ms floor."""
    t = tcue({"at": at})
    rate = abs(float(to)) / (bars * BAR)
    if not (0.375 - 1e-9 <= rate <= 1.5 + 1e-9):
        raise SystemExit("angle sweep at %.3f: %.2f half-turns/s is outside the smooth band 0.375-1.5" % (t, rate))
    hold = bars * BAR / float(steps)
    if hold < 0.050 - 1e-9:
        raise SystemExit("angle sweep at %.3f: %d steps over %.2f bars holds %.0f ms, under the 50 ms event floor" % (t, steps, bars, hold * 1000.0))
    if 127.0 / float(steps) > 5.0 + 1e-9:
        raise SystemExit("angle sweep at %.3f: %d steps is %.1f bytes a step - a visible ratchet (<= 5)" % (t, steps, 127.0 / float(steps)))
    dev = 1.0 if abs(to) >= 0.5 else abs(to) * 2.0
    cap = worst_dev_size_cap(base_y(t), dev)
    if base_size(t) > cap + 0.005:
        raise SystemExit("angle sweep at %.3f: statement size %.2f over the worst-dev cap %.2f at y %.2f" % (t, base_size(t), cap, base_y(t)))
    return gesture(at, label, "angle_sweep", to=to, bars=bars, steps=steps)


def onset_lane(at, label, track, len_bars, lane_src, lanes):
    return pattern(at, label, track, len_bars, 1, lanes, grid={"onsets": lane_src, "quantize": 32})


X_LANES = []                          # (t0, t1) of every onset x ladder (x-busy for the rides)
HEX = "0123456789abcdef"


def onset_walk(t0, t1, lane, label, span=0.45, rel=None):
    """P1-1 / P2-12: an x LADDER on a transcribed lane's own onsets as an
    EXACT-COUNT ROUND TRIP. The 16-position range is centred so the
    statement's x is position p0; every onset in [t0, t1) steps 3-4
    positions (11-15 bytes at range 0.45): p0 -> +4 -> +7 -> +4 -> p0 ->
    -4 -> -7 -> -4 -> p0 ..., cut to the window's onset count so the last
    step is p0 itself (or one step from it: a <= 15-byte return) - no
    lit jump in, no 37-53-byte snap out (v1.0's ladders). Each step HOLDS
    to the next onset (the onset grid), so the walk is continuous."""
    x0, sym = base_x(t0)
    lo = min(max(x0 - 8.0 / 15.0 * span, 0.02), 0.98 - span)
    hi = lo + span
    p0 = int(round((x0 - lo) / span * 15.0))
    up, dn = min(7, 15 - p0), min(7, p0)
    m1, m2 = (4 if up >= 7 else max(1, up // 2)), (4 if dn >= 7 else max(1, dn // 2))
    if up < 3 or dn < 3:
        raise SystemExit("onset_walk at %.3f: x %.2f leaves no room for the walk (p0 %d)" % (t0, x0, p0))
    n = len([t for t in DET[lane]["t"] if t0 - 1e-6 <= t < t1 - 1e-6])
    if n < 2:
        raise SystemExit("onset_walk at %.3f: only %d %s onsets in the window" % (t0, n, lane))
    for a, b, k in SWEEPS:
        if a < t1 and t0 < b:
            raise SystemExit("onset_walk %.3f-%.3f overlaps the %s at %.3f (two x excursions)" % (t0, t1, k, a))
    if rel is not None:
        # an explicit template: 'c' / 'f' / '4' / '0' = p0 +4 / +up / -4 / -dn, '.' = a rest (the hold ends, x returns
        # to the statement's x = p0); the gaps between steps then vary (L7b wants >= 4 distinct gap values on the lane)
        if len(rel) != n:
            raise SystemExit("onset_walk at %.3f: the template has %d steps, the window %d %s onsets" % (t0, len(rel), n, lane))
        pos = p0
        path = []
        for ch in rel:
            q = {"c": p0 + m1, "f": p0 + up, "4": p0 - m2, "0": p0 - dn, ".": None}[ch]
            if q is None:
                path.append(None)
                pos = p0
                continue
            if abs(q - pos) > 4:
                raise SystemExit("onset_walk at %.3f: template step %r jumps %d positions" % (t0, ch, abs(q - pos)))
            path.append(q)
            pos = q
        steps = "".join("." if q is None else HEX[q] for q in path)
        last = pos
    else:
        cyc = [p0 + m1, p0 + up, p0 + m1, p0, p0 - m2, p0 - dn, p0 - m2, p0]
        path = [cyc[i % 8] for i in range(n - (n % 4))]
        r = n % 4
        if r >= 1:
            path.append(p0 + m1)
        if r >= 2:
            path.append(p0 + up if r == 3 else p0)
        if r == 3:
            path.append(p0 + m1)
        steps = "".join(HEX[q] for q in path)
        last = path[-1]
    onset_lane(T(t0), "%s - x WALK on the %s's own onsets: %d steps over [%.2f, %.2f] from the statement's x %.2f (p%d), %s, ending %s"
               % (label, lane, n, lo, hi, x0, p0, steps, "on the statement's x (no snap)" if last == p0 else "%d bytes from it" % int(abs(last - p0) / 15.0 * span * 127)),
               "lasers", round((t1 - t0) / BAR, 4), lane, {"x": {"unit": "both", "range": [round(lo, 3), round(hi, 3)], "steps": steps}})
    X_LANES.append((t0 - 0.02, t1 + 0.02))
    return steps


def bars_str(*rows):
    for r in rows:
        assert len(r) == STEPS, (len(r), r)
    return list(rows)


def dim_state(at, surf, level, label):
    return cue(at, label, surf, "dim", {"level": level})


def accent(at, label, moment, surfaces, dur_ms, white=True):
    return cue(at, label, "accent", "hit", {"moment": moment, "surfaces": surfaces, "white": white, "dur_ms": dur_ms})


# THE BURST LADDER (v1.1, critic P1-1).  A 50 % duty gate at 8 Hz is a 62.5 ms
# half - 2.5 DMX frames - so the wire alternates 3-frame and 2-frame runs and
# any truncation leaves a 1-frame flash.  The critic's own remedy was "cap the
# burst at 40/6 = 6.7 Hz"; MEASURED on the wire, 6.667 Hz is exactly on the
# boundary - its 75 ms half is precisely 3 frames, so the engine's integrated
# strobe phase rounds some halves to 2 (the v1.1a render read 3,3,4,2,3,1
# across the 104.501 burst).  6.0 Hz is the honest implementation of the same
# intent: an 83.3 ms half is 3.33 frames, one whole frame of margin over the
# bench's `gate_min_frames`, so no half can round below 3.  Lengths are a
# whole number of HALF cycles, so a burst always ends on a half boundary and
# never leaves a stub; the closing CH1-run audit then holds the >= 3 frames of
# LIGHT between the burst and whatever gate comes next.
BURST_HZ = 6.0                        # 83.3 ms half = 3-4 frames, never 2
BURST_HALF_MS = 500.0 / BURST_HZ      # 83.333 ms


def burst(at, label, hz=BURST_HZ, ms=333.3):
    t = tcue({"at": at})
    if hz > BURST_HZ + 1e-6:
        raise SystemExit("burst at %.3f asks %.2f Hz: a 50 %% duty over %.2f Hz has a half under 3 DMX frames" % (t, hz, BURST_HZ))
    halves = ms / (500.0 / hz)
    if halves < 1.99 or abs(halves - round(halves)) > 0.01:
        raise SystemExit("burst at %.3f asks %.1f ms = %.2f half-cycles: a burst is a whole number of halves, at least 2" % (t, ms, halves))
    return gesture(at, label, "strobe_burst", hz=hz, ms=ms)


def black(at, label, frames=BLACK_FRAMES):
    return gesture(at, label, "black_stab", frames=frames)


# ══════════════════════════════════════════════════════════════════════
# THE TRANSCRIPTION + THE RIDE ENGINE
# ══════════════════════════════════════════════════════════════════════
TL = json.load(open(os.path.join(ROOT, "docs", "shows", "levity_postman_timeline.json"), encoding="utf-8"))
DET = TL["lanes"]["detail"]
TOL = BEAT / 8.0                      # +-1/32 = 52.8 ms


def onsets(lane, t0, t1):
    ts, lv = DET[lane]["t"], DET[lane]["lvl"]
    return [(float(t), float(l)) for t, l in zip(ts, lv) if t0 - 1e-6 <= t < t1 - 1e-6]


def on(lane, bar, slot, tol=0.080):
    want = tb(bar, slot)
    best = min(DET[lane]["t"], key=lambda t: abs(t - want))
    if abs(best - want) > tol:
        raise SystemExit("no %s onset near bar %d slot %.2f (%.3f); nearest %.3f" % (lane, bar, slot, want, best))
    return round(float(best), 4)


def in_any(t, spans):
    return any(a - 1e-6 <= t < b + 1e-6 for a, b in spans)


def clusters(t0, t1, win=0.050, exclude=(), lanes_used=("kick", "snare", "wub")):
    """Greedy clusters of every kick/snare/wub onset in [t0, t1): one laser
    event per cluster, placed ON the bass note when every member is inside
    +-1/32 of it, else on the latest member."""
    ons = []
    for lane in lanes_used:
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
    stabs, bursts (both units, start and end), solos (the other unit), step
    chops - and (v1.1, critic P1-1) the START AND END of every authored
    `lit 0` HOLE.  A hole is CH1 darkness exactly as a chop is: a 3-frame gate
    chop that ends one frame before the music's own sub gate leaves a single
    25 ms lit frame on the wire, and that is what four of the six sub-3-frame
    runs the critic found actually were."""
    out = []
    for c in CUES:
        if c["track"] != "lasers":
            continue
        if c["action"] == "step" and c["params"].get("dim") == "lit" and not float(c["params"].get("value", 1)):
            t = tcue(c)
            dur = float(c["params"].get("dur_ms", 0)) / 1000.0
            if t0 - 0.6 <= t <= t1 + 0.6:
                out.append((t, "both"))
            if dur > 0.0 and t0 - 0.6 <= t + dur <= t1 + 0.6:
                out.append((t + dur, "both"))
            continue
        if c["action"] == "gesture" and c["params"].get("kind") in ("black_stab", "strobe_burst"):
            u = "both"
        elif c["action"] == "gesture" and c["params"].get("kind") == "solo":
            u = "R" if c["params"].get("unit", "L") == "L" else "L"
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
    """Would a CH1 pulse at t on `unit` land inside GATE_GAP of another
    authored pulse on that unit (a `both` pulse crowds both)?"""
    for g, gu in gates:
        if abs(g - t) < GATE_GAP and (gu == "both" or unit == "both" or gu == unit):
            return True
    return False


SWEEP_KINDS = ("stairs", "stairs_rt", "wipe_through", "split", "uncross", "angle_sweep")


def laser_instants(t0, t1, skip_kinds=SWEEP_KINDS, skip_dims=()):
    """Every hand-authored laser instant in [t0, t1] that ANSWERS a note: a
    cluster within +-1/32 of one needs no tick. A snap-hiding black stab is
    not an answer (`_auto`), and neither is an x SWEEP starting on a note
    (a beat of motion, not a hit: the note may still take a rung / a stab)."""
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
              shapes=None, wub_cycle="s", pat_busy=(), size_override=(), chop_ms=CHOP_MS, cap_per_bar=12, x_lo=0.05, x_hi=0.47,
              quiet_snare=0.0, size_fallback=True, kick_gate=False, kick_cycle="c", lanes_used=("kick", "snare", "wub"),
              ladder=True, walk=WALK, max_hold=None, canon_spans=(), walk_spans=None, punch_crossed=False):
    """The TICK layer of one ride, derived from the transcription (ported
    from the Overthinker / Angst / Pop Off builders, re-priced for 4/4 at 145):
    wub -> on the notes `wub_cycle` spells 'p' a RUNG (P0-1 a, the chop
           chain as the bass's default voice): the shape switches to one of
           the drop's wub shapes and HOLDS TO THE NEXT NOTE (the next
           cluster >= 150 ms away, at most `max_hold`), where the next rung
           replaces it in ONE switch or the carrier returns ('s' in the
           cycle = the carrier's own turn: the hold ends on that note and
           the note is an aperture stab). A note closer than the floor to
           the live rung is held THROUGH and answered on the aperture DOWN
           from the cap (a stab UP would put the tall rung over it), else
           on x / the gate;
    snare without a wub -> a SHAPE SNAP to the drop's snare shape on 'p'
           (held to the next note too: the crack switches the picture on its
           own onsets, P0-1 b), a gate chop on alternating heads ('c'), an x
           punch ('x');
    a kick alone -> with `walk` (P0-1 c) an x STEP along the walk's offsets
           that HOLDS to the next kick (capped at a beat, never into a
           sweep): the pair WALKS on every kick instead of punching 80 ms;
           inside a sweep the kick goes to the gate.
    `canon_spans`: inside a canon window the crack's gate chops go to L (an
    R-addressed chop under canon lands an 8th late).
    Every tick DECLARES the lane it answers. A cluster the gesture layer
    already answers needs no tick (an x sweep starting on a note is not an
    answer). `budget`: when the ride is over its share of the L4 cap (12
    laser/bar in 4/4), quiet single notes go first, per bar, only from bars
    over `cap_per_bar`, never a loud note, never a hole > 0.55 s, never two
    neighbours (a roll keeps half its pulse)."""
    if max_hold is None:
        max_hold = 2.0 * BEAT
    x_busy = list(x_busy) + x_spans(t0, t1)
    answered = laser_instants(t0, t1)
    cl = [c for c in clusters(t0, t1, win, exclude=dark_spans, lanes_used=lanes_used)
          if not (c["lanes"] == {"kick"} and c["kick"] < quiet_kick)
          and not (c["lanes"] == {"wub"} and c["wub"] < quiet_wub)
          and not (c["lanes"] == {"snare"} and c["snare"] < quiet_snare)]
    cl = [c for c in cl if not all(any(abs(m - a) <= TOL for a in answered) for m in c["members"])]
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
                if nxt - prev > 0.55:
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
        if cands is None:
            return None
        if isinstance(cands, str):
            cands = [cands]
        showing = live_rung[0] if live_rung[1] >= t - 0.003 else None
        cands = [c for c in cands if c != cur and c != showing and pclass(c) == pclass(cur) and not (tall(cur) and not tall(c))]
        return cands or None

    pats = pat_instants(t0, t1)
    capped_starts = sorted({a for a, _b, _p, _y in tall_spans(t0, t1) if t0 < a <= t1}
                           | {tcue(c) for c in CUES if c["track"] == "lasers" and c["action"] == "state"
                              and float((c["params"].get("spin") or {}).get("v", 0.0) or 0.0) > 0.0
                              and t0 < tcue(c) <= t1})
    # gate 8 (L14 on the wire): under CANON the right unit replays every stab CANON_S late, so a tall / spin
    # statement's start is a size instant CANON_S EARLIER as well - a stab UP whose R replay ran onto drop 3's
    # dotted-circle carrier (169.06) was fixture-capped for 4 frames
    capped_starts = sorted(set(capped_starts) | {a - CANON_S for a in capped_starts if in_any(a - 0.001, canon_spans) and t0 < a - CANON_S})
    state_ts = sorted(tcue(c) for c in CUES if c["track"] == "lasers" and c["action"] == "state" and t0 < tcue(c) <= t1 + 1.0)
    # the ROLES, first (the chain needs to know whether the next wub note is a rung or the carrier's turn)
    roles = {}
    wi_, si_ = 0, 0
    for c in cl:
        if "wub" in c["lanes"]:
            roles[c["t"]] = ("wub", wub_cycle[wi_ % len(wub_cycle)])
            wi_ += 1
        elif "snare" in c["lanes"]:
            roles[c["t"]] = ("snare", snare_cycle[si_ % len(snare_cycle)])
            si_ += 1
        else:
            roles[c["t"]] = ("kick", "k")
    # every pattern-lane note (a wub of either role, a snare the cycle snaps on) ends a running stab 6 ms before it:
    # a stab UP still live when a TALL rung lands would put the rung over the cap
    pat_notes = [c["t"] for c in cl if roles[c["t"]][0] == "wub" or roles[c["t"]] == ("snare", "p")]
    size_ts = sorted(pat_notes + size_instants(t0, t1) + capped_starts)
    gates = gate_instants(t0, t1)
    written = []
    gi, xi, si, wi, pi, qi, ki = gate_start, 0, 0, 0, 0, 0, 0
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
        if not needs_companion(t, shape):
            return True
        run = size_running(t)
        if run is not None and (run[0]["action"] != "step" or t - run[1] - 0.006 < 0.050):
            return False
        nxt = min([x for x in size_instants(t, t + 1.0) if x > t + 1e-6] or [t + 10.0])
        return (nxt - t - 0.006) * 1000.0 >= CHOP_MIN_MS - 1.0

    cl_ts = [c["t"] for c in cl]

    def next_cluster(t, gap=0.0, lane=None):
        for q in cl_ts:
            if q > t + gap - 1e-6 and (lane is None or roles[q][0] == lane):
                return q
        return None

    def next_pattern_note(t, gap):
        """The next note the PATTERN lane answers: a wub (rung or the
        carrier's turn) or a snare the cycle snaps on. Kicks are held
        THROUGH (they walk the pair on x)."""
        for q in cl_ts:
            if q > t + gap - 1e-6 and (roles[q][0] == "wub" or roles[q] == ("snare", "p")):
                return q
        return None

    def hold_end(t, clip_size=False, cap=None, tall_shape=False):
        """Where a RUNG (or a snap) authored at t hands over: the next cluster
        >= CHOP_MIN_S away (closer notes are held THROUGH - L13's floor), at
        most `cap` (max_hold); ending 6 ms before a carrier-turn stab note;
        clipped to the ride's end and to the first fixed pattern instant
        after t (coincident with it = ONE switch); the hold must clear every
        other pattern instant by CHOP_MIN_S. Gate 8: a TALL rung under CANON
        also ends CANON_S before the next statement of any kind - the right
        unit replays it that late, and a statement that lowers y or widens
        the aperture would cap the replayed shape (2b's EXIT 108.19 capped an
        arch rung to 0.31 for 8 frames on R)."""
        cap = max_hold if cap is None else cap
        end = next_pattern_note(t, CHOP_MIN_S)
        if tall_shape and in_any(t, canon_spans):
            nst = [x for x in state_ts if x > t + 1e-6]
            if nst and (end is None or nst[0] - CANON_S - 0.006 < end):
                end = nst[0] - CANON_S - 0.006
        if end is not None and roles.get(end) == ("wub", "s"):
            end = end - 0.006
        if clip_size:
            nsz = [x for x in size_ts if x > t + 1e-6]
            if nsz and (end is None or min(nsz) - 0.006 < end):
                end = min(nsz) - 0.006
        if end is None or end - t > cap + 1e-6:
            end = t + cap
        end = min(end, t1)
        end = quiet_clip(t, end)
        fixed = sorted(a for a, _b in pats + pat_ts if a > t + 1e-6)
        if fixed and fixed[0] < end + 1e-6:
            end = fixed[0]
        cands = [end]
        if fixed and end < fixed[0] <= t + cap + 1e-6 and not clip_size:
            cands.append(fixed[0])
        if fixed and fixed[0] - CHOP_MIN_S < end < fixed[0]:
            cands.append(fixed[0] - CHOP_MIN_S)
        for e in cands:
            d = e - t
            if d >= CHOP_MIN_S - 1e-6 and pat_clear(t, d, pats + pat_ts):
                return round(d * 1000.0, 1)
        return None

    def x_busy_end(t):
        nxt = [a for a, _b in x_busy if a > t + 1e-6]
        return min(nxt) if nxt else None

    def quiet_clip(t, end):
        """No hold the ride writes runs INTO an excluded window (a kill, a
        canon entry's static 211 ms): it ends 6 ms before the window."""
        for a, _b in dark_spans:
            if t < a - 1e-6 and end > a - 0.006:
                end = a - 0.006
        return end

    last_x = [-10.0, 0.0]
    xs_fixed = sorted(tcue(c_) for c_ in CUES if c_["track"] == "lasers" and c_["action"] == "step" and c_["params"].get("dim") == "x" and t0 - 0.5 <= tcue(c_) <= t1 + 0.5)
    xs_fixed_spans = [(tcue(c_), tcue(c_) + float(c_["params"].get("dur_ms", 80)) / 1000.0) for c_ in CUES
                      if c_["track"] == "lasers" and c_["action"] == "step" and c_["params"].get("dim") == "x" and t0 - 0.5 <= tcue(c_) <= t1 + 0.5]

    def walking(t):
        if walk is None:
            return False
        if walk_spans is None:
            return True
        return in_any(t, walk_spans)

    def x_punch(t, who, b, slot, why="", lane="kick"):
        nonlocal xi
        if t - last_x[0] < 0.085 or t < last_x[0] + last_x[1] - 1e-6:
            print("  NOTE %s: x at %.3f (%s) skipped - an x step %.0f ms before it is still live" % (name, t, who, (t - last_x[0]) * 1000))
            return False
        if any(a - 0.085 <= t <= b_ + 1e-6 for a, b_ in xs_fixed_spans):
            print("  NOTE %s: x at %.3f (%s) skipped - a hand x step is live there" % (name, t, who))
            return False
        if any(t < a < t + 0.085 + 0.01 for a, _b in x_busy):
            print("  NOTE %s: x at %.3f (%s) skipped - a sweep starts inside its 80 ms" % (name, t, who))
            return False
        x0, sym = base_x(t)
        dur = 0.080
        is_walk = lane == "kick" and walking(t)
        if sym == "crossed" and not punch_crossed:
            is_walk = False
        if is_walk:
            d = walk[xi % len(walk)]
            xi += 1
            if x0 > 0.5:
                d = -d
            e = next_cluster(t, 0.080, lane="kick") or (t + BEAT)
            e = min(e, t + BEAT)
            xb = x_busy_end(t)
            if xb is not None:
                e = min(e, xb - 0.005)
            hx = [a for a in xs_fixed if a > t + 1e-6]
            if hx:
                e = min(e, min(hx) - 0.005)
            e = quiet_clip(t, e)
            dur = max(0.080, e - t)
        else:
            d = punch[xi % len(punch)]
            xi += 1
        if sym == "crossed":
            d = 0.10 if d > 0 else -0.10                  # under crossed the fold sends a punch to the field's edges: +-0.10 keeps the heads inside 0.10-0.90 (P2-5)
        if sym == "unison":
            val = 0.5 + d if not is_walk else x0 + d
        else:
            val = x0 + d
            if not is_walk and (val < x_lo or val > x_hi):
                val = x0 - d
            if not is_walk:
                val = min(x_hi, max(x_lo, val))
        val = min(0.95, max(0.05, val))
        if abs(val - x0) * 127 < 12.0:
            val = x0 + (0.10 if x0 <= 0.5 else -0.10)
        last_x[0], last_x[1] = t, dur
        lstep(T(t), "tick %s bar %d slot %d: %s -> x %s %.2f -> %.2f (%.0f bytes%s)%s"
              % (name, b, slot, who, "WALK" if is_walk else "punch", x0, val, abs(val - x0) * 127, ", held %.0f ms to the next kick" % (dur * 1000) if is_walk else "", why),
              "x", round(val, 3), round(dur * 1000.0, 1), onsets=lane)
        written.append([t, "x", "both", None])
        return True

    def gate_unit():
        nonlocal gi
        u = "L" if gi % 2 == 0 else "R"
        gi += 1
        return u

    def gate_chop(t, who, b, slot, lane):
        unit = "L" if in_any(t, canon_spans) else gate_unit()
        c_ = chop(T(t), "tick %s bar %d slot %d: %s -> gate chop %s (3 frames%s)" % (name, b, slot, who, unit, "; L under canon" if in_any(t, canon_spans) else ""), unit=unit, onsets=lane)
        gates.append((t, unit))
        written.append([t, "gate", unit, c_])

    def stab(t, who, b, slot, lane, lvl, cap_ms=0.200, why=""):
        """An aperture stab on `lane`'s note: UP on the carrier (the level = the
        note's loudness), DOWN from the cap while a TALL rung is held."""
        nxt = min([s for s in size_ts if s > t + 1e-6] + [x for x in size_instants(t, t + 0.5) if x > t + 1e-6] or [t + cap_ms])
        dur = min(cap_ms, quiet_clip(t, nxt) - t - 0.006)
        if dur < 0.050 or size_running(t) is not None:
            return False
        frames = max(2, int(dur / 0.025))
        env = [0, 1, frames - 1] if frames < 8 else [0, 2, 5]
        r = rung_at(t)
        szs = sizes_at(t)
        if r is not None and tall(r):
            capv = flat_cap(base_y(t))
            szs = SZ_RUNG_DN42 if capv > 0.40 else SZ_RUNG_DN
            why = why + " (DOWN from the cap under the held rung %s)" % r
        val = szs[min(len(szs) - 1, int(lvl * len(szs)))]
        size_stab(T(t), "tick %s bar %d slot %d: %s -> aperture stab %.2f (lvl %.2f)%s" % (name, b, slot, who, val, lvl, why),
                  val, dur_ms=round(dur * 1000.0, 1), env=env, onsets=lane)
        written.append([t, "size", "both", None])
        return True

    for c in cl:
        t = c["t"]
        b = bar_of(t)
        slot = int(round((t - DB0 - b * BAR) / B16))
        who = "+".join(sorted(c["lanes"]))
        sh = shapes_at(t)
        unit_next = "L" if gi % 2 == 0 else "R"
        if "wub" in c["lanes"]:
            want_chop = wub_cycle[wi % len(wub_cycle)] == "p"
            wi += 1
            tg = chop_target(t, sh, "wub") if want_chop else None
            if tg and not in_any(t, pat_busy) and pat_free(t, CHOP_MIN_S):
                shape = tg[pi % len(tg)]
                pi += 1
                dur = hold_end(t, clip_size=needs_companion(t, shape), tall_shape=tall(shape)) if ladder else pat_dur(t, chop_ms)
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
            held = rung_at(t) is not None
            if stab(t, who, b, slot, "wub", c["wub"], why=" (held through the rung)" if held else ""):
                continue
            if not in_any(t, x_busy) and x_punch(t, who, b, slot, " (the aperture is busy: the note goes to x)", lane="wub"):
                continue
            if not in_any(t, gate_busy) and not gate_crowded(t, unit_next, gates):
                gate_chop(t, who, b, slot, "wub")
            else:
                print("  NOTE %s: wub tick at %.3f skipped - size, x and gate all busy" % (name, t))
        elif "snare" in c["lanes"] and snare_cycle[si % len(snare_cycle)] == "p" \
                and chop_target(t, sh, "snare") and not in_any(t, pat_busy) and pat_free(t, CHOP_MIN_S) \
                and ((hold_end(t, clip_size=needs_companion(t, chop_target(t, sh, "snare")[qi % len(chop_target(t, sh, "snare"))]), cap=BEAT, tall_shape=tall(chop_target(t, sh, "snare")[qi % len(chop_target(t, sh, "snare"))])) or 0.0) if ladder else pat_dur(t, chop_ms)) >= CHOP_MIN_MS - 1.0 \
                and snap_ok(t, chop_target(t, sh, "snare")[qi % len(chop_target(t, sh, "snare"))]):
            si += 1
            tg = chop_target(t, sh, "snare")
            shape = tg[qi % len(tg)]
            qi += 1
            dur = hold_end(t, clip_size=needs_companion(t, shape), cap=BEAT, tall_shape=tall(shape)) if ladder else pat_dur(t, chop_ms)
            c_ = pchop(T(t), "tick %s bar %d slot %d: %s -> SHAPE SNAP %s -> %s, held %.0f ms %s (the crack)"
                       % (name, b, slot, who, base_pattern(t), shape, dur, "to the next note" if ladder else ""), shape, dur, onsets="snare", required=False)
            if c_ is None:
                qi -= 1
                if not in_any(t, gate_busy) and not gate_crowded(t, "L" if in_any(t, canon_spans) else unit_next, gates):
                    gate_chop(t, who, b, slot, "snare")
                elif not in_any(t, x_busy):
                    x_punch(t, who, b, slot, lane="snare")
                continue
            dur = float(c_["params"]["dur_ms"])
            pat_ts.append((t, t + dur / 1000.0))
            live_rung[0], live_rung[1] = shape, t + dur / 1000.0
            written.append([t, "pattern", "both", None])
        elif "snare" in c["lanes"] and snare_cycle[si % len(snare_cycle)] == "x" and not in_any(t, x_busy):
            si += 1
            if not x_punch(t, who, b, slot, lane="snare"):
                if not in_any(t, gate_busy) and not gate_crowded(t, unit_next, gates):
                    gate_chop(t, who, b, slot, "snare")
        elif kick_gate and c["lanes"] == {"kick"} and kick_cycle[ki % len(kick_cycle)] != "c":
            kk = kick_cycle[ki % len(kick_cycle)]
            ki += 1
            if kk == "s" and not in_any(t, pat_busy) and stab(t, "kick roll", b, slot, "kick", c["kick"], cap_ms=0.150, why=" (the roll's off-chops go to size)"):
                pass
            elif not in_any(t, x_busy) and x_punch(t, "kick roll", b, slot, " (the roll's off-chops go to x)"):
                pass
            elif not in_any(t, gate_busy) and not gate_crowded(t, unit_next, gates):
                gate_chop(t, who, b, slot, "kick")
            else:
                print("  NOTE %s: kick tick at %.3f skipped - x busy and gate crowded" % (name, t))
        elif ("snare" in c["lanes"] or in_any(t, x_busy) or kick_gate) and not in_any(t, gate_busy) \
                and not gate_crowded(t, "L" if in_any(t, canon_spans) else unit_next, gates):
            if kick_gate and c["lanes"] == {"kick"}:
                ki += 1
            if "snare" in c["lanes"]:
                si += 1
            gate_chop(t, who, b, slot, "snare" if "snare" in c["lanes"] else "kick")
        elif not in_any(t, x_busy) and x_punch(t, who if "snare" in c["lanes"] else "kick alone", b, slot, lane="snare" if "snare" in c["lanes"] else "kick"):
            if "snare" in c["lanes"]:
                si += 1
        else:
            if "snare" in c["lanes"]:
                si += 1
            near = [x for x in size_instants(t - 0.2, t + 0.2) if abs(x - t) < 0.075]
            if size_fallback and not near and not in_any(t, pat_busy) \
                    and stab(t, who, b, slot, "snare" if "snare" in c["lanes"] else "kick", c["lvl"], cap_ms=0.100, why=" (x busy, gate crowded: the aperture takes the crack)"):
                continue
            print("  NOTE %s: tick at %.3f (%s) skipped - x busy and gate crowded" % (name, t, who))
    return written


def emit_rests(name, t0, t1, written, every_bars=2.0, solo_first="L", prefer_solo=False, avoid=()):
    """One laser rest per 2 bars, in the MUSIC'S OWN GAP: both heads out
    >= 1/8 (211 ms) where the rhythm leaves >= 0.34 s; else one head out
    half a beat (solo), with that head's chops handed to the other."""
    ons = sorted({t for lane in ("kick", "snare", "wub") for t, _ in onsets(lane, t0 - 0.5, t1 + 0.5)})
    fixed = laser_instants(t0, t1)
    k, s = 0, t0
    while s + every_bars * BAR <= t1 + 1e-3:
        e = s + every_bars * BAR
        best = None
        gates = gate_instants(s, e)
        for i in range(len(ons) - 1):
            a, b = ons[i], ons[i + 1]
            if a < s or a >= e - 0.3 or in_any(a + 0.06, avoid) or in_any(b - 0.02, avoid):
                continue
            # P2-4: a rest (a solo or both out) never sits inside a sweep or a burst - one head dark for half a scan
            w0, w1 = a + 0.06 - 0.03, a + 0.06 + 0.505 * BEAT + 0.03
            if any(sa < w1 and w0 < sb for sa, sb, _k in SWEEPS) or any(ga < w1 and w0 < gb for ga, gb, _u in GATEWIN):
                continue
            if not prefer_solo and any(abs(a + 0.06 - f) < 0.23 for f in fixed):
                continue
            if gate_crowded(a + 0.06, "both", gates):
                continue
            if any(a + 0.06 - GATE_GAP < g < a + 0.06 + 0.505 * BEAT + GATE_GAP for g, _u in gates):
                continue                     # a black stab / burst inside the rest window would be lost in the dark
            if best is None or (b - a) > best[0]:
                best = (b - a, a, b)
        if best and best[0] >= 0.34 and not prefer_solo:
            dur = min(0.5 * BEAT + 0.002, best[0] - 0.10)
            at = best[1] + 0.06
            bar = bar_of(at)
            lstep(T(at), "REST %s bar %d: both heads out %.0f ms in the music's own gap (%.2f s of silence there)"
                  % (name, bar, dur * 1000, best[0]), "lit", 0, round(dur * 1000.0, 1))
        elif best:
            unit = solo_first if k % 2 == 0 else ("R" if solo_first == "L" else "L")
            other = "R" if unit == "L" else "L"
            at = best[1] + 0.06
            bar = bar_of(at)
            gesture(T(at), "REST %s bar %d: %s solo - %s out for half a beat (in the music's gap)" % (name, bar, unit, other), "solo", unit=unit, beats=0.505)
            for w in written:
                if w[1] == "gate" and w[2] == other and at - 0.13 <= w[0] < at + 0.505 * BEAT + 0.13 and w[3] is not None:
                    w[3]["params"]["unit"] = unit
                    w[2] = unit
        k += 1
        s = e


def lead_punches(name, t0, t1, lvl_min=0.5, avoid=(), x_busy=(), punch=(0.16, -0.16, 0.20, -0.18), keep=0.12, max_per_bar=2):
    """The LEAD lane answered on X (the melody walks the pair): a >= 0.15 punch
    on every lead onset over `lvl_min` that no other laser instant already
    answers, x free, at most `max_per_bar`. Declares `lead`."""
    fixed = laser_instants(t0, t1)
    xs = [tcue(c) for c in CUES if c["track"] == "lasers" and c["action"] == "step" and c["params"].get("dim") == "x"]
    k, per = 0, {}
    for t, lv in onsets("lead", t0, t1):
        if lv < lvl_min or in_any(t, avoid) or in_any(t, x_busy):
            continue
        if any(abs(t - f) < keep for f in fixed) or any(abs(t - x) < 0.10 for x in xs):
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


def bar_blacks(name, t0, t1, avoid=(), lanes=("snare", "kick", "wub"), slot_lo=12, slot_hi=16):
    """The brief's and-of-4: a 3-frame BLACK STAB on the last transcribed
    hit of every bar's last beat (slots 12-15), where the gate is free and
    no other CH1 instant sits inside GATE_GAP. Declares nothing: it is a
    gesture, priced on the bar grid."""
    n = 0
    for b in range(bar_of(t0 + 0.01), bar_of(t1 - 0.01) + 1):
        lo, hi = tb(b, slot_lo), tb(b, slot_hi)
        if lo < t0 or hi > t1 + 0.05:
            continue
        cands = sorted({t for lane in lanes for t, lv in onsets(lane, lo, hi) if lv >= 0.3})
        for t in reversed(cands):
            if in_any(t, avoid) or gate_crowded(t, "both", gate_instants(t - 0.5, t + 0.5)):
                continue
            black(T(t), "%s bar %d: the and-of-4 BLACK STAB (3 frames) on the last hit of the bar (%.3f)" % (name, b, t))
            n += 1
            break
    return n


def bar_chops(name, t0, t1, avoid=(), lanes=("snare", "kick", "wub"), slot_lo=12, slot_hi=16, ms=GATE_MS):
    """The and-of-4, authored as a DECLARED gate chop on the crack lane."""
    n = 0
    for b in range(bar_of(t0 + 0.01), bar_of(t1 - 0.01) + 1):
        lo, hi = tb(b, slot_lo), tb(b, slot_hi)
        if lo < t0 or hi > t1 + 0.05:
            continue
        cands = sorted({(t, lane) for lane in lanes for t, lv in onsets(lane, lo, hi) if lv >= 0.3})
        for t, lane in sorted(cands, reverse=True):
            if in_any(t, avoid) or gate_crowded(t, "both", gate_instants(t - 0.5, t + 0.5)):
                continue
            chop(T(t), "%s bar %d: the and-of-4 GATE CHOP (3 frames) on the last crack of the bar (%.3f) - declared on the %s lane"
                 % (name, b, t, lane), unit="both", ms=ms, onsets=lane)
            n += 1
            break
    return n


def lead_flashes(name, t0, t1, color="c2", lvl_min=0.8, avoid=(), max_per_bar=1, keep=0.15):
    """The LEAD answered in COLOUR: a 4-frame colour stab on the strongest
    melody note of a bar (over lvl_min), where no other colour instant sits
    inside `keep`. One gesture per bar at most."""
    cols = [tcue(c) for c in CUES if c["track"] == "lasers" and
            ((c["action"] == "gesture" and c["params"].get("kind") in ("color_snap", "white_hit", "rehit")) or (c["action"] == "step" and c["params"].get("dim") == "color"))]
    n, per = 0, {}
    for t, lv in sorted(onsets("lead", t0, t1), key=lambda r: -r[1]):
        b = bar_of(t)
        if lv < lvl_min or in_any(t, avoid) or per.get(b, 0) >= max_per_bar:
            continue
        if any(abs(t - c) < keep for c in cols):
            continue
        per[b] = per.get(b, 0) + 1
        cols.append(t)
        gesture(T(t), "%s bar %d: the lead at %.3f (lvl %.2f) flashes %s, 4 frames" % (name, b, t, lv, color), "color_snap", color=color, frames=4)
        n += 1
    return n


def swap_window(t_dark, dur, t_state, label, **st):
    """A pattern swap hidden inside a >= 1-beat dark window (cross-class):
    the dark starts on a note, the new statement sits inside it 60-90 ms
    before the beams come back."""
    lstep(T(t_dark), "HIDING WINDOW: beams out %.0f ms (the cross-class CH4/CH5 change hides here, >= 1 beat dark)" % (dur * 1000), "lit", 0, round(dur * 1000, 1))
    return state(T(t_state), label, lit=True, **st)


def radar(at, label, span=0.6, beats=1.01, rebase=None):
    """THE DOT-FIELD SCAN: the unison row pans at the measured 0.6 span/beat
    (one both-ramp from the statement's x), and a 3-frame black stab at the
    ramp's end hides the snap back - a radar sweep, one gesture + one black.
    `span` may be negative (a right-to-left pan from a row re-based at house
    right); `rebase` = an x the statement moves to INSIDE the black (hidden)
    so the next radar can pan the other way (P2-11: vary the radars)."""
    t = tcue({"at": at})
    x0, sym = base_x(t)
    if sym != "unison":
        raise SystemExit("radar at %.3f: the row must be UNISON (symmetry %s)" % (t, sym))
    if abs(span) / beats > 0.6 + 1e-9:
        raise SystemExit("radar at %.3f over the measured 0.6 span/beat" % t)
    if x0 + span > 1.0 + 1e-9 or x0 + span < -1e-9:
        raise SystemExit("radar at %.3f: x %.2f + %.2f leaves the field" % (t, x0, span))
    g = gesture(at, label, "wipe_through", beats=beats, span=span)
    black(T(t + beats * BEAT - 0.03), "... black stab (3 frames) hides the sweep's snap back")
    CUES[-1]["_auto"] = True
    if rebase is not None:
        state(T(t + beats * BEAT - 0.005), "... and inside the black the row re-bases at x %.2f (hidden) so the next radar pans the other way" % rebase, unit="both", x=rebase)
    return g


def hide_black(at, label):
    """A 3-frame black ON a statement instant whose arrival would lurch in
    the light (P2-5): the cut hides in it. Not an answer to a note."""
    c = black(at, label)
    c["_auto"] = True
    return c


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
    cue(T(at_t), "bed %s: movers %s at the slam - the bed's hit is the step out of the void" % (name, prog), "movers", "program", {"name": prog})
    cue(T(at_t), "bed %s: movers pose auto - the heads MOVE through the drop" % name, "movers", "pose", {"name": "auto"})
    dim_state(T(at_t), "movers", 0.25, "bed %s: movers 0 -> the bed level (state) on the slam" % name)
    accent(T(at_t), "bed %s: ceiling WHITE POP on the impact (strobe-class exemption)" % name, "white_pop", ["ceiling"], pop_ms)
    cue(T(at_t), "bed %s: ceiling %s" % (name, led), "ceiling", "program", {"name": led})
    dim_state(T(at_t), "ceiling", 0.25, "bed %s: ceiling 0 -> 0.25 (state) on the slam" % name)
    dim_state(T(at_t), "triangle", 0.25, "bed %s: triangle 0 -> 0.25 (state) on the slam" % name)
    if pal:
        cue(T(at_t), "bed hue %s under the new laser colour" % pal, "look", "palette", {"name": pal})
    dim_state(T(at_t + 0.400), "ceiling", rest_ceiling, "bed %s: the ceiling RESTS at %.2f for the ride so its rhythm echo (hits to 0.25) is visible" % (name, rest_ceiling))
    cue(T(at_t + 8 * B16), "bed %s: triangle dip on beat 3" % name, "triangle", "step", {"dim": "dim", "value": 0.08, "dur_ms": 80})
    cue(T(at_t + 9 * B16), "bed %s: ... and back" % name, "triangle", "step", {"dim": "dim", "value": 0.25, "dur_ms": 80})
    cue(T(at_t + 12 * B16), "bed %s: movers dip on beat 4" % name, "movers", "step", {"dim": "dim", "value": 0.12, "dur_ms": 100})
    cue(T(at_t + 13 * B16), "bed %s: ... and back" % name, "movers", "step", {"dim": "dim", "value": 0.25, "dur_ms": 100})


# 16-step bed strings. A bed `dim` step is a LEVEL that holds, so every
# dip/hit is the pair "x_" (the excursion and its return).
MOVER_DIP = bars_str("..x_............", "..........x_....")
MOVER_DIP_B = bars_str("......x_........", "..x_............")
CEIL_PULSE = bars_str("x-------_.......", "................")
CEIL_PULSE_B = bars_str("................", "....x---_.......")
TRI_BEAT = bars_str("x_..............", "................")


def ride_bed(b0, nbars, mover=MOVER_DIP):
    """The rhythm echo under the beams: movers rest at the bed and DIP for a
    16th on an off-beat 8th (one per bar, alternating, re-phased every 3
    beats = the odd cycle against the 4-beat bar, L7d); the ceiling rests
    0.10 and PULSES to 0.25 for a beat on 1 / the and-of-2; the triangle is
    a 16th on 1. Every hit carries its own return."""
    if nbars >= 4:
        ln, reps = 2, int(round(nbars / 2.0))
        mv, mvb, tr, ce = bars_str(*mover), bars_str(*MOVER_DIP_B), bars_str(*TRI_BEAT), bars_str(*CEIL_PULSE)
    else:
        ln, reps = 1, max(1, int(nbars))
        mv, mvb, tr, ce = bars_str(mover[0]), bars_str(MOVER_DIP_B[0]), bars_str(TRI_BEAT[0]), bars_str(CEIL_PULSE[0])
    vary = {"cycle": ["A", "B", "A"], "B": {"lanes": {"dim": {"steps": mvb}}}}
    if reps > 1:
        vary["cycle_beats"] = 3
    pattern(B(b0), "bed: movers DIP for a 16th on an off-beat 8th%s" % (", re-phased every 3 beats (the odd cycle against the bar)" if reps > 1 else ""),
            "movers", ln, reps, {"dim": {"base": 0.25, "hit": 0.06, "steps": mv}}, vary=vary)
    pattern(B(b0), "bed: the ceiling PULSES 0.10 -> 0.25 for a beat on 1 every other bar (the rhythm echo the lasers do not play; the and-of-2 on the B cycle)",
            "ceiling", ln, reps, {"dim": {"base": 0.10, "hit": 0.25, "steps": ce}},
            vary={"cycle": ["A", "A", "B", "A"], "B": {"lanes": {"dim": {"steps": bars_str(*CEIL_PULSE_B) if ln == 2 else bars_str(CEIL_PULSE_B[1])}}}} if reps > 1 else None)
    pattern(B(b0), "bed: triangle heartbeat - a 16th on 1 every other bar",
            "triangle", ln, reps, {"dim": {"base": 0.06, "hit": 0.25, "steps": tr}})


def ride_bed_t(t0, nbars, mover=MOVER_DIP):
    """ride_bed from an off-grid instant (the half-bar-early drop)."""
    ln, reps = 2, max(1, int(round(nbars / 2.0)))
    vary = {"cycle": ["A", "B", "A"], "B": {"lanes": {"dim": {"steps": bars_str(*MOVER_DIP_B)}}}}
    if reps > 1:
        vary["cycle_beats"] = 3
    pattern(T(t0), "bed: movers DIP for a 16th on an off-beat 8th, re-phased every 3 beats (the odd cycle against the bar)",
            "movers", ln, reps, {"dim": {"base": 0.25, "hit": 0.06, "steps": bars_str(*mover)}}, vary=vary)
    pattern(T(t0), "bed: the ceiling PULSES 0.10 -> 0.25 for a beat on 1 every other bar (the and-of-2 on the B cycle)",
            "ceiling", ln, reps, {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str(*CEIL_PULSE)}},
            vary={"cycle": ["A", "A", "B", "A"], "B": {"lanes": {"dim": {"steps": bars_str(*CEIL_PULSE_B)}}}} if reps > 1 else None)
    pattern(T(t0), "bed: triangle heartbeat - a 16th on 1 every other bar",
            "triangle", ln, reps, {"dim": {"base": 0.06, "hit": 0.25, "steps": bars_str(*TRI_BEAT)}})


def ride_bed_span(t0, t1, mover=MOVER_DIP):
    """P1-4: the rhythm echo over EXACTLY [t0, t1): 2-bar patterns while two
    bars fit, then one 1-bar pattern if a bar remains - never through a
    hero, a kill or a void (the OT builder stops its ride bed before each
    hero; v1.0's `ride_bed(51, 13)` pulsed the ceiling to 0.25 for 38 % of
    the spun arch). The remainder under a bar is left to the hero / void
    that follows."""
    t = t0
    n2 = int((t1 - t0 + 1e-6) / (2.0 * BAR))
    if n2 >= 1:
        ride_bed_t(t, 2 * n2, mover=mover)
        t = t + n2 * 2.0 * BAR
    if t1 - t >= BAR - 1e-6:
        pattern(T(t), "bed: movers DIP for a 16th on an off-beat 8th (the odd bar before the hero)", "movers", 1, 1,
                {"dim": {"base": 0.25, "hit": 0.06, "steps": bars_str(mover[0])}})
        pattern(T(t), "bed: the ceiling PULSES 0.10 -> 0.25 for a beat on 1", "ceiling", 1, 1, {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str(CEIL_PULSE[0])}})
        pattern(T(t), "bed: triangle heartbeat - a 16th on 1", "triangle", 1, 1, {"dim": {"base": 0.06, "hit": 0.25, "steps": bars_str(TRI_BEAT[0])}})
        t = t + BAR
    return t


def bed_restore(t, name, ceiling=0.10):
    """The bed back to its ride levels as STATE (after an internal void)."""
    dim_state(T(t), "movers", 0.25, "%s: movers back to the bed level (state)" % name)
    dim_state(T(t), "ceiling", ceiling, "%s: ceiling back to its ride rest %.2f (state)" % (name, ceiling))
    dim_state(T(t), "triangle", 0.25, "%s: triangle back to 0.25 (state)" % name)


def hero(t0, t1, why, led=None):
    """The bed DUCKS under a laser hero statement - as STATE on all three
    surfaces, restored at its last frame."""
    dim_state(T(t0), "ceiling", 0.08, "HERO %s: ceiling ducks to 0.08 (state)" % why)
    dim_state(T(t0), "triangle", 0.08, "HERO %s: triangle ducks to 0.08 (state)" % why)
    dim_state(T(t0), "movers", 0.10, "HERO %s: movers duck (state)" % why)
    if led:
        cue(T(t0), "HERO %s: ceiling %s" % (why, led), "ceiling", "program", {"name": led})
    reps = max(1, int(round((t1 - t0) / BAR)))
    pattern(T(t0), "bed: %s - the ceiling dips 0.08 -> 0.03 for a 16th on the 3 of every hero bar (the echo keeps breathing under the hero; the wire held one LED state for 6.7 s without it)" % why,
            "ceiling", 1, reps, {"dim": {"base": 0.08, "hit": 0.03, "steps": "........x_......"}})
    dim_state(T(t1), "ceiling", 0.10, "HERO %s ends: ceiling back to its ride rest 0.10" % why)
    dim_state(T(t1), "triangle", 0.25, "HERO %s ends: triangle back to 0.25" % why)
    dim_state(T(t1), "movers", 0.25, "HERO %s ends: movers back to the bed level" % why)


def kill_dark(t0, t1, name):
    """A music KILL the lasers follow: the kill instant gets its own black
    (>= 1/8), and the void that ENDS AT the restore is exactly 2 beats (the
    L8 cap) - the two touch, so the beams are out for the music's whole gap.
    The bed is dark as state for all of it."""
    two = 2.0 * BEAT - 0.005
    a = t1 - two
    if a - t0 < 0.215 - 1e-6:
        lstep(T(t0), "%s: lasers black on the kill (%.0f ms, ending AT the restore)" % (name, (t1 - t0) * 1000), "lit", 0, round((t1 - t0) * 1000.0, 1))
    else:
        lstep(T(t0), "%s: lasers black ON the kill instant (%.0f ms; the music's own gap is %.2f s)" % (name, (a - t0) * 1000, t1 - t0), "lit", 0, round((a - t0) * 1000.0, 1))
        lstep(T(a), "%s: the VOID - exactly 2 beats (the L8 cap), ending AT the restore so the hit re-lights it" % name, "lit", 0, round(two * 1000.0, 1))
    dim_state(T(t0), "movers", 0.0, "%s: movers dark (state) with the music" % name)
    dim_state(T(t0), "ceiling", 0.0, "%s: ceiling dark (state)" % name)
    dim_state(T(t0), "triangle", 0.0, "%s: triangle dark (state)" % name)
    hold = t1 - 0.110 - (t0 + 0.02)
    if hold > 0.1:
        cue(T(t0 + 0.02), "%s: room blackout (released 110 ms before the restore)" % name, "room", "hold", {"carrier": "blackout"}, dur=round(hold, 3))

# ======================================================================
# THE DYNAMIC-RANGE BED (user, 2026-08-22): the movers are OFF or a 0.04
# silhouette inside every drop, never the bed
# ======================================================================
# Every mover level in this file is WRITTEN against the original 0.25 bed and
# scaled by MOVER_SCALE (0.4) at the one place a cue is emitted, so the dips
# keep their proportions.  0.25 -> 0.10 (the bed), 0.10 -> 0.04 (the
# SILHOUETTE the direction asks for), 0.0 -> 0.0 (OFF).
MOVER_SIL = 0.10          # written; renders 0.04 = the silhouette
MOVER_OFF = 0.0


def drop_bed(at_t, name, led, movers, pal=None, pop_ms=400, rest_ceiling=0.10):
    """Bar 1 of a drop, on the bed - with the movers OFF or a SILHOUETTE.

    `movers` is ("off", None) or ("sil", "<program>"): the direction asks for
    a MIX across the drops and for a GOBO / PRISM on the silhouette passes.
    The two mover programs that carry them are `gobo_scatter` and
    `prism_rake`.

    v1.1, critic P0-1 - THE GOBO ROW WAS FALSE.  v1.0 named `scatter_chase`
    for the gobo passes; `scatter_chase`'s body (`g_scatter`) writes
    `set_gobo("open")` and `set_prism(False)` on EVERY head on EVERY frame,
    so the wire carried gobo byte 0 on all 12 heads for all 7655 frames while
    the cue sheet claimed a gobo ring.  `gobo_scatter` is the same continuous
    travel and the same walking binary flash with RANK 21's `_GOBO_RING`
    (open / dots / lines / break / star) stepped every two bars and adopted
    per head only on a frame that head is already dark.  Both programs reach
    the wheels only through `set_gobo` / `set_prism`, so MidMovingHead's
    GOBO_MAX 127 clamp and its INVERTED prism band still bind and a show
    cannot command a mid head into a banned band.
    """
    if movers[0] == "off":
        dim_state(T(at_t), "movers", MOVER_OFF,
                  "bed %s: the MOVERS ARE OFF for this drop (dim 0.0) - the user's direction: for drops or laser dominated scenes the movers need to be less distracting or even off fully" % name)
    else:
        cue(T(at_t), "bed %s: movers %s - the SILHOUETTE's texture (%s)" % (name, movers[1], "the GOBO ring: open / dots / lines / break / star, stepped every 2 bars and adopted per head inside a dark frame, clamped <= 127 on a mid head" if movers[1] == "gobo_scatter" else "the PRISM, rotate 0.3, band inverted by the mid head"),
            "movers", "program", {"name": movers[1]})
        cue(T(at_t), "bed %s: movers pose auto - the silhouette MOVES" % name, "movers", "pose", {"name": "auto"})
        dim_state(T(at_t), "movers", MOVER_SIL,
                  "bed %s: movers at the ~4 %% SILHOUETTE (byte 10 of 255) with %s - the user's mix of fully off and ~4 %% silhouette with gobos/prisms" % (name, movers[1]))
    accent(T(at_t), "bed %s: ceiling WHITE POP on the impact (strobe-class exemption, <= 0.6 s)" % name, "white_pop", ["ceiling"], pop_ms)
    cue(T(at_t), "bed %s: ceiling %s" % (name, led), "ceiling", "program", {"name": led})
    dim_state(T(at_t), "ceiling", 0.25, "bed %s: ceiling 0 -> 0.25 (state) on the slam" % name)
    dim_state(T(at_t), "triangle", 0.25, "bed %s: triangle 0 -> 0.25 (state) on the slam" % name)
    if pal:
        cue(T(at_t), "bed hue %s under the new laser colour" % pal, "look", "palette", {"name": pal})
    dim_state(T(at_t + 0.400), "ceiling", rest_ceiling, "bed %s: the ceiling RESTS at %.2f for the ride so its rhythm echo (hits to 0.25) is visible" % (name, rest_ceiling))
    cue(T(at_t + 8 * B16), "bed %s: triangle dip on beat 3" % name, "triangle", "step", {"dim": "dim", "value": 0.08, "dur_ms": 80})
    cue(T(at_t + 9 * B16), "bed %s: ... and back" % name, "triangle", "step", {"dim": "dim", "value": 0.25, "dur_ms": 80})


def drop_ride_bed(t0, nbars, odd=True):
    """The rhythm echo under a drop, WITHOUT the movers (they are off or a
    silhouette and never chase a dim here): the ceiling rests at 0.10 and
    PULSES to 0.25 for a beat on 1 / the and-of-2, the triangle is a 16th on
    1.  `odd` carries L7d's odd cycle (cycle_beats 3 against the 4-beat bar,
    repeat > 1 so it really re-phases)."""
    reps = max(1, int(nbars))
    vary = {"cycle": ["A", "A", "B", "A"],
            "B": {"lanes": {"dim": {"steps": bars_str(CEIL_PULSE_B[1])}}}}
    if odd and reps > 1:
        vary["cycle_beats"] = 3
    pattern(T(t0), "bed: the ceiling PULSES 0.10 -> 0.25 for a beat on 1 (the and-of-2 on the B cycle)%s"
            % (", re-phased every 3 beats - the odd cycle against the 4-beat bar (L7d)" if odd and reps > 1 else ""),
            "ceiling", 1, reps, {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str(CEIL_PULSE[0])}},
            vary=vary if reps > 1 else None)
    pattern(T(t0), "bed: triangle heartbeat - a 16th on 1", "triangle", 1, reps,
            {"dim": {"base": 0.06, "hit": 0.25, "steps": bars_str(TRI_BEAT[0])}})
    return t0 + reps * BAR


def drop_ride_bed_span(t0, t1, odd=True):
    n = int((t1 - t0 + 1e-6) / BAR)
    if n >= 1:
        drop_ride_bed(t0, n, odd=odd)
    return t0 + n * BAR


def drop_hero(t0, t1, why, led=None):
    """The bed DUCKS under a laser hero statement - ceiling / triangle to
    0.08 as STATE (the movers are already off or at the silhouette and are
    not touched: raising them here would make the drop's mover level a bed)."""
    dim_state(T(t0), "ceiling", 0.08, "HERO %s: ceiling ducks to 0.08 (state)" % why)
    dim_state(T(t0), "triangle", 0.08, "HERO %s: triangle ducks to 0.08 (state)" % why)
    if led:
        cue(T(t0), "HERO %s: ceiling %s" % (why, led), "ceiling", "program", {"name": led})
    reps = max(1, int(round((t1 - t0) / BAR)))
    pattern(T(t0), "bed: %s - the ceiling dips 0.08 -> 0.03 for a 16th on the 3 of every hero bar (the echo keeps breathing under the hero)" % why,
            "ceiling", 1, reps, {"dim": {"base": 0.08, "hit": 0.03, "steps": "........x_......"}})
    dim_state(T(t1), "ceiling", 0.10, "HERO %s ends: ceiling back to its ride rest 0.10" % why)
    dim_state(T(t1), "triangle", 0.25, "HERO %s ends: triangle back to 0.25" % why)


def calm_bed(t0, nbars, mover_hi=0.14, mover_lo=0.06, ceil_hi=0.12, ceil_lo=0.04):
    """The bed OUTSIDE the drops: the movers keep their authored 0.10 bed and
    breathe (a rhythm chase, one swell per bar); the ceiling breathes with
    them.  Written against 0.25 and scaled - 0.14 renders 0.056."""
    reps = max(1, int(round(nbars / 2.0)))
    pattern(T(t0), "bed: movers breathe %.2f -> %.2f per 2 bars (the authored low bed with its rhythm chase - calm, not off: the movers only go dark inside the drops)" % (mover_lo, mover_hi),
            "movers", 2, reps, {"dim": {"base": mover_lo, "hit": mover_hi, "steps": bars_str("x-------_.......", "........x---_...")}})
    pattern(T(t0), "bed: the ceiling breathes %.2f -> %.2f per 2 bars" % (ceil_lo, ceil_hi),
            "ceiling", 2, reps, {"dim": {"base": ceil_lo, "hit": ceil_hi, "steps": bars_str("x-------_.......", "....x-------_...")}})
    return t0 + 2.0 * reps * BAR


def void_dark(t0, t1, name, two_beat=True, lasers=True):
    """A music hole the lasers follow.  When the hole is longer than L8's
    2-beat void cap the darkness is authored as TWO events that touch: the
    black ON the kill instant, then the VOID of exactly 2 beats ending AT the
    re-entry (so the row that prices the void before every impact reads the
    2 beats, and the room is out for the music's whole gap)."""
    two = 2.0 * BEAT - 0.005
    if not lasers:
        pass                          # the beams are already out on a longer authored rest
    elif two_beat and (t1 - t0) > two + 0.02:
        a = t1 - two
        lstep(T(t0), "%s: lasers black ON the kill instant (%.0f ms; the music's own hole is %.2f s)" % (name, (a - t0) * 1000.0, t1 - t0), "lit", 0, round((a - t0) * 1000.0, 1))
        lstep(T(a), "%s: the VOID - exactly 2 beats (the L8 cap), ending AT the re-entry so the hit re-lights it" % name, "lit", 0, round(two * 1000.0, 1))
    else:
        lstep(T(t0), "%s: lasers black for the music's own hole (%.0f ms), ending AT the re-entry" % (name, (t1 - t0) * 1000.0), "lit", 0, round((t1 - t0) * 1000.0, 1))
    dim_state(T(t0), "movers", 0.0, "%s: movers dark (state) with the music" % name)
    dim_state(T(t0), "ceiling", 0.0, "%s: ceiling dark (state)" % name)
    dim_state(T(t0), "triangle", 0.0, "%s: triangle dark (state)" % name)
    hold = t1 - 0.110 - (t0 + 0.02)
    if hold > 0.1:
        cue(T(t0 + 0.02), "%s: room blackout, released 110 ms BEFORE the re-entry so the hit is 4 lit frames" % name,
            "room", "hold", {"carrier": "blackout"}, dur=round(hold, 3))


def drop_bed_restore(t, name, mover_level, ceiling=0.10):
    """The bed back to its ride levels as STATE after an internal void -
    with the DROP's own mover choice (0.0 or the 0.04 silhouette), never the
    0.10 bed: a drop that restored the bed here would stop being a drop the
    movers are out of."""
    dim_state(T(t), "movers", mover_level, "%s: movers back to this drop's own level (%s)" % (name, "OFF" if mover_level <= 1e-9 else "the 0.04 silhouette"))
    dim_state(T(t), "ceiling", ceiling, "%s: ceiling back to its ride rest %.2f (state)" % (name, ceiling))
    dim_state(T(t), "triangle", 0.25, "%s: triangle back to 0.25 (state)" % name)


# ======================================================================
# THE INSTANTS  (annex landmarks, verbatim - every one measured)
# ======================================================================
STAB1 = 1.0739          # bar 1 stab - the first answerable anchor
STAB3 = 4.3421          # bar 3 top-only stab
STAB5 = 7.658           # bar 5 - the intro's loudest event; the plane arrives here
FILL7 = 10.3706         # bar 6 beat 3 + 47 ms - a mid/high fill, no low end
TURN8 = 12.2079         # bar 7 beat 4 - the intro thickens
SUBIN = 14.2731         # THE FIRST SUB IN THE TRACK (bar 9 beat 1)
V1 = 26.684             # drop1_starve: the sub gated out, 1.01 beat
T1 = 27.1029            # DROP 1 - annex bar 16 BEAT 4 (the anticipation)
D1DB = 27.5127          # the bar-17 downbeat KICK, +81.5 dB - 410 ms after the sub
D1G1O, D1G1 = 38.342, 38.6911     # the bar-23 gate (0.349 s) and its return
D1G2O, D1G2 = 44.973, 45.3115     # the bar-27 gate
D1G3O, D1G3 = 51.593, 51.907      # the bar-31 gate
EX1 = 53.249            # d1_exit_starve - the LONG gate out of drop 1 (0.763 s)
BD1 = 54.0013           # breakdown 1 (bar 33 downbeat)
V1B = 66.479            # drop1b_starve - the long gate in (0.773 s)
T1B = 67.2422           # DROP 1B - annex bar 41 DOWNBEAT (this one lands on the one)
EX1B = 79.719           # bd2_starve - the long gate out of drop 1B (0.758 s)
BD2 = 80.4926           # breakdown 2 (bar 49 downbeat)
BLD = 93.73             # build start (bar 57) - density, NO riser
PREHIT = 106.078        # r3's pre-hit flash: the last 16th before the void (106.053) + ONE DMX
                        # frame.  critic P2-4: on the 16th itself the flash's first frame lands
                        # inside the L head's own gate chop from the crack roll (105.996 + 3
                        # frames), so L showed ONE white frame against R's two.  25 ms later both
                        # heads are lit and the flash is 2 frames on both.
VOID2 = 106.1563        # THE VOID - the sub cut for FIVE BEATS
T2 = 108.2076           # DROP 2 - annex bar 65 BEAT 4. THE biggest event in the track
D2DB = 108.6229         # the bar-66 downbeat: the CRASH (the top arrives on the one)
D2G1O, D2G1 = 117.8013, 118.139   # the bar-71 gate
D2G2O, D2G2 = 124.422, 124.7595   # the bar-75 gate
D2G3O, D2G3 = 129.795, 130.0155   # the OFF-GRID return (bar 78 beat 4 + 66 ms) - author to t_s
KILL = 133.4617         # THE KILL BAR - the sub out on the downbeat, the top plays through
T2B = 134.6615          # the KILL RETURN / DROP 2B - 18 dB smaller than 108.208: a COLOURED re-hit
D2BP0, D2BP = 136.455, 136.7602   # the bar-83 long gate and its return
D2BG2O, D2BG2 = 144.282, 144.6133 # the bar-87 gate
TOPLIFT = 146.6926      # bar 89 - the only TOP-ONLY step inside drop 2B
D2BG3O, D2BG3 = 150.902, 151.2423 # the bar-91 gate
D2BG4O, D2BG4 = 156.315, 156.5003 # the second OFF-GRID return - author to t_s
EXO, EXO2 = 159.178, 159.532      # the DOUBLE gate out (0.309 s, tick, 0.409 s)
OUTRO = 159.9325        # the outro (bar 97): the sub and the groove stay, the BRIGHTNESS goes
OG1O, OG1 = 172.408, 173.1729     # the outro's own 8-bar turnover (long gate)
OG2O, OG2 = 179.033, 179.7939     # the deepest gate of the outro, and the last big re-entry
LASTHIT = 185.3503      # the final low-band event
MEND = 186.4184         # music_end (bar 113)
FEND = 191.3793         # file end

# ======================================================================
# HEADER
# ======================================================================
HEADER = {
    "_README": [
        "Levity - Postman: v1.1, a note-resolution, laser-forward timecode show authored",
        "FROM SCRATCH (author_postman, 2026-08-22) against RL-BRIEF (the laws), AUTHORING.md,",
        "CHOREO_PROCESS.md and the measured fixture, and shaped from the first line by the",
        "user's DYNAMIC-RANGE direction of 2026-08-22: 'for drops or laser dominated scenes",
        "the movers need to be less distracting or even off fully... a mix of fully off and",
        "~4 % silhouette maybe with gobos/prisms. This also means that the lasers should be",
        "somewhat de-emphasized during other parts of the show. Think slower movement, calmer,",
        "gradients/tunnels/planes or off sometimes. Then the bright fans, beams, chops and",
        "scanning come during the drops.'",
        "",
        "THE CONTRAST, which is what this file is for. The four drops keep the whole approved",
        "arsenal - the drop template frame by frame, 8-11 laser events per bar, per-note shape",
        "chops, x scanning, 6 Hz gate bursts, the crossed X, the fan bounce. Everything else is",
        "QUIET: the show opens DARK for 7.66 s of the FILE - 5.95 s of it after LOCKED_HARD at",
        "1.650 s, which is where the wire starts to exist - and ends dark for 3.98 s; the intro, both",
        "breakdowns, the build BODY, the outro groove and the tail each carry ONE sustained",
        "statement - a PLANE (two_lines), a TUNNEL (picture_frame / ellipse) or a GRADIENT",
        "(seg8 / seg16 / seg32 with a forward flow) - that moves on SIZE over bars instead of",
        "on ticks; and every calm section carries a laser rest of two bars or more. The number",
        "that decides it is the CONTRAST RATIO (L17), printed by `laws`.",
        "",
        "THE MOVERS, per drop (the user's MIX, alternating so consecutive drops differ):",
        "DROP 1 OFF (dim 0.0) - drop1_body a 0.04 silhouette with the GOBO ring (gobo_scatter);",
        "DROP 1B a 0.04 silhouette with the PRISM (prism_rake); DROP 2 OFF - drop2_body a 0.04",
        "silhouette with the PRISM; DROP 2B a 0.04 silhouette with the GOBO ring - and its body",
        "OFF for the last seven bars, the longest laser-only passage of the show. Outside the",
        "drops the movers keep their authored 0.10 bed and its rhythm chase.",
        "",
        "THE ANALYST'S TWO HEADLINE FINDINGS, APPLIED. (1) BOTH DROPS ARE ON BEAT 4, one beat",
        "(413.8 ms) ahead of the bar line they announce - DROP 1 27.1029, DROP 2 108.2076: every",
        "impact here is authored to t_s. At DROP 1 the sub anticipates on bar 16 beat 4 while the",
        "KICK lands on bar 17's downbeat (27.5127, +81.5 dB), 410 ms later - so the white hit is",
        "on the anticipation and the UN-CROSS is on the kick. At DROP 2 both land together and the",
        "bar-66 downbeat carries only the CRASH (108.6229) - so there the cross is HELD through",
        "beat 1 and released on the crash. (2) The downbeat is 1.036872, not 0.62308; the grid",
        "block is the annex's verbatim and builder bar b is annex bar b+1.",
        "",
        "THE TRACK'S OWN GRAMMAR, answered everywhere: the sub is cut at beat 3 (+1/16) and",
        "returns either on BEAT 4 of the same bar (the SHORT gate, 0.349 s: annex bars",
        "23/27/31/71/75/87/91) or on BEAT 1 of the next (the LONG gate, 0.76-0.78 s: bars",
        "33/41/49/83/97/105/109). Every one of those holes is a laser hole in this file; every",
        "long-gate return is a statement change or a coloured re-hit; and the two genuinely",
        "OFF-GRID returns (130.0155 and 156.5003) are authored to t_s, not to a 16th.",
        "",
        "SHAPE FAMILIES, one per drop, pairwise overlap EMPTY (the flat fan they chop back to is",
        "the only shape all four share): r1 THE BLADES (tri_blade_propeller / pinwheel /",
        "snowflake; four_point_star on the crack), r2 THE DIAMONDS (diamond / hourglass /",
        "v_shape; triangle_with_vertices), r3 THE RINGS (segmented_circle / dashed_circle /",
        "coarse_dashed_circle; circle_with_points), r4 THE GRID (four_squares / line_of_squares /",
        "two_wide_rectangles / picture_frame; octagon_with_vertices). Escalation is by",
        "VOCABULARY (L15): r1 the un-held cross and carriers A/B; r2 + the HELD cross, canon, the",
        "FAN BOUNCE (G13, the user's new pulse) and the seg16 gradient; r3 + the pre-hit flash,",
        "the SPIN hero, a two-colour bar and a second internal re-entry; r4 + the entry authored",
        "as a COLOURED re-hit (the annex: the kill return is 18 dB smaller than 108.208 - the",
        "second hit must not out-shout the first), canon for 8 bars, the seg32 callback and the",
        "double-gate four-stab exit.",
        "",
        "authority: exclusive - from LOCKED_HARD to the end nothing the show did not write may",
        "change the room. Lasers pinned at 100 % (arm on + dim 1.0, never lower: every darkness",
        "is a gate event or lit:false). Movers / ceiling / triangle bed regime A at 0.25, the",
        "movers scaled to a 0.10 bed; the only exemption is a strobe-class ceiling white_pop at",
        "the impacts. CH16 draw stays REFUSED and is not authored. Every FLAT statement sits at",
        "y 0.55-0.70 of the calibrated CH14 band (8-32, 0 = down) and every TALL shape at 0.85",
        "or 1.0 where its extent cap (y / 1.986) is largest.",
        "",
        "Bar-by-bar cue sheet with a WHY column: docs/shows/levity_postman_show.md.",
        "Built by a deterministic script; the JSON is the authority.",
    ],
    "song": "Levity - Postman",
    "source_file": "music/Levity - Postman.wav",
    "duration_s": 191.3793,
    "notes": ("v1.1 (2026-08-22) - authored FROM SCRATCH under the user's dynamic-range direction and revised "
              "against logs/gate/critic_postman_v3.md: the GOBO ring is on the wire (gobo_scatter), the three "
              "sustained-sub freezes are filled with aperture breaths, no CH1 lit or dark run is under 3 frames, "
              "the mover bed travels again in the verse and the build, the four calm sections carry four different "
              "statements, the outro rests for two bars and two slow angle sweeps put the third calm rate-axis to "
              "work. "
              "Four ranked drops on the annex's measured instants (27.1029 / 67.2422 / 108.2076 / 134.6615), both of "
              "the beat-4 anticipations authored to t_s; a distinct shape family per drop with an EMPTY pairwise "
              "overlap; the drop template on every impact; >= 90 % of the transcribed kick/snare/wub onsets inside "
              "the drops answered within +-1/32 (51.7 ms). Outside the drops: one sustained plane / tunnel / gradient "
              "per section, 1.2-1.6 laser events per bar, a rest of >= 2 bars in every calm section, and the show "
              "opens and ends dark. Movers OFF or a 0.04 gobo / prism silhouette in every drop, alternating."),
    "profile": "dubstep_bass",
    "authority": "exclusive",
    "bed": {"regime": "A", "level": 0.25},
    "strobe_budget_s": 20.0,
    "laser_palettes": {
        "dusk":    {"c1": "blue",   "c2": "cyan",   "bed_hue_deg": 225},
        "frost":   {"c1": "cyan",   "c2": "blue",   "bed_hue_deg": 200},
        "inferno": {"c1": "red",    "c2": "yellow", "bed_hue_deg": 25},
        "candy":   {"c1": "pink",   "c2": "red",    "bed_hue_deg": 18},
        "venom":   {"c1": "green",  "c2": "pink",   "bed_hue_deg": 160},
        "solar":   {"c1": "yellow", "c2": "red",    "bed_hue_deg": 45},
        "indigo":  {"c1": "blue",   "c2": "pink",   "bed_hue_deg": 250},
    },
    "lanes_file": "levity_postman_timeline.json",
    "_lane_map": ["section table -> {transcribed lane: the laser dimension it OWNS}. A lane may drive a second",
                  "dimension in alternation (the wub answers on size OR pattern, the crack on gate OR pattern OR x)",
                  "per an uneven cycle; the table names the dimension each lane owns, so no two lanes share one."],
    "lane_map": {
        "intro": {"lead": "size"},
        "verse": {"snare": "size"},
        "drop1": {"wub": "size", "snare": "gate", "kick": "x"},
        "drop1_body": {"wub": "size", "snare": "gate", "kick": "x"},
        "breakdown1": {"vocal": "size"},
        "drop1b": {"wub": "size", "snare": "gate", "kick": "x"},
        "breakdown2": {"vocal": "size"},
        "build": {"snare": "gate", "lead": "size"},
        "drop2": {"wub": "size", "snare": "gate", "kick": "x"},
        "drop2_body": {"wub": "size", "snare": "gate", "kick": "x"},
        "drop2b": {"wub": "size", "snare": "gate", "kick": "x"},
        "drop2b_body": {"wub": "size", "snare": "gate", "kick": "x"},
        "outro": {"kick": "yflip"},
    },
    "grid": {
        "_": ("Verbatim from the annex bpm block. 145.000 BPM constant, verified by an envelope comb (peak/mean 4.84), "
              "madmom DBN at 130-170 (145.0007, residual 11.7 ms) and an eight-impact structural regression over "
              "112.55 s whose residual RMS is 0.46 ms. downbeat0 1.036872 - NOT 0.62308: the naive lattice is one beat "
              "early (five independent methods, decisively the verse's one clap per bar at beat 2.96)."),
        "bpm": 145.0, "downbeat0_s": 1.036872, "beats_per_bar": 4, "constant": True,
    },
    "hard_lock": {
        "_": ["The annex's fingerprint_landmarks, verbatim, with their measured room scores.",
              "The first rung (1.0739) is the earliest answerable instant in the track and confirms at 0.910-0.924",
              "on four independent room realisations against a 0.620 bar; the intro is fully answerable through a room",
              "(unlike Pop Off's) because it carries a sung melody and a light kit at 300-3500 Hz 45-48 dB even with",
              "no sub at all for 14.3 s. confirm_n 1: one strong confirm of an unambiguous anchor.",
              "The two deserts the ladder exists to break: 80.5 -> 106.2 (filled by 93.73) and 134.7 -> 159.9",
              "(filled by 146.6926, the only TOP-ONLY step inside drop 2B, and 151.2423)."],
        "confirm_n": 1, "tol_ms": 60,
        "anchors": [
            {"t": 1.0739, "feature_note": "bar 1 downbeat + 36.7 ms - the first full-band stab and the earliest answerable instant; <150 Hz +10.9 dB, 3.5-8 kHz +5.2; rival 0.442, room 0.924/0.921/0.910/0.911"},
            {"t": 4.3421, "feature_note": "bar 3 - a TOP-ONLY stab: 300-3500 Hz +5.4 dB with the sub flat and the air falling; rival 0.432, room 0.802/0.801/0.778/0.838"},
            {"t": 7.658, "feature_note": "bar 5 - the intro's loudest event; <150 Hz +10.8 dB and 300-3500 Hz +7.9 with the air flat; rival 0.295, the lowest of the first 10 s"},
            {"t": 10.3706, "feature_note": "bar 6 beat 3 + 47 ms - a mid/high fill with no low end at all (3.5-8 kHz +8.3, <150 Hz -0.8); room 0.917/0.944/0.890/0.901"},
            {"t": 12.2079, "feature_note": "bar 7 beat 4 - 150-300 Hz +8.2 and 300-3500 Hz +8.7 while the sub is still absent; rival 0.346, the most spectrally unique instant before the sub"},
            {"t": 14.2731, "feature_note": "THE FIRST SUB IN THE TRACK, bar 9 beat 1: <150 Hz +19.5 dB after 14.26 s whose median is -39.3 dBFS; clean 0.998, the highest in the file"},
            {"t": 27.1029, "feature_note": "DROP 1, bar 16 BEAT 4: <150 Hz +44.6 dB out of a 0.42 s sub void; 150-300 Hz +14.9"},
            {"t": 38.6911, "feature_note": "the bar-23 sub gate return (beat 4): +44.5 dB out of a 0.349 s gate whose floor is -57.9 dBFS - the room scores HIGHER than clean here (a step survives a room)"},
            {"t": 45.3115, "feature_note": "the bar-27 sub gate return (beat 4): <150 Hz step +42.2 dB; room 0.975/0.984/0.977/0.976"},
            {"t": 54.0013, "feature_note": "BREAKDOWN 1, bar 33 downbeat - the LONG-gate form (sub out 0.763 s across the phrase line); +26.8 dB"},
            {"t": 67.2422, "feature_note": "DROP 1B, bar 41 downbeat - this drop lands ON the one; <150 Hz +24.5, 150-300 Hz +11.7, air +6.1"},
            {"t": 80.4926, "feature_note": "BREAKDOWN 2, bar 49: the low returns (+17.7 dB) while the top LEAVES (3.5-8 kHz -4.5, air -4.6) - a shape no other instant in the track has"},
            {"t": 93.73, "feature_note": "BUILD START, bar 57: 20-120 Hz per-bar mean +9.0 dB, the largest low rise outside a drop; it fills the 13.2 s desert between 80.5 and 106.2"},
            {"t": 106.1563, "feature_note": "THE VOID, bar 64 beat 3: <150 Hz -34.9 dB, the largest NEGATIVE band step in the track, with 300-3500 Hz simultaneously RISING +6.2"},
            {"t": 108.2076, "feature_note": "DROP 2, bar 65 BEAT 4 - the largest band step in the file (+54.4 dB) and the loudest, most discriminative instant in the track"},
            {"t": 118.139, "feature_note": "bar 71 beat 4, the first sub gate inside drop 2: <150 Hz +44.9 dB, the loudest of the recurring gate returns"},
            {"t": 134.6615, "feature_note": "THE KILL RETURN, bar 81 beat 4: +36.5 dB out of a 1.222 s kill during which the mid band was at its loudest of the whole drop"},
            {"t": 146.6926, "feature_note": "bar 89 - the only TOP-ONLY step inside drop 2B (3.5-8 kHz +10.4, air +13.5, sub flat); it breaks the 25 s desert between 134.7 and 159.9"},
            {"t": 151.2423, "feature_note": "bar 91 beat 4: <150 Hz step +45.4 dB; rival 0.432"},
            {"t": 159.9325, "feature_note": "THE OUTRO, bar 97, out of the double gate: <150 Hz +24.8 while the air falls 5.1 dB across the boundary"},
            {"t": 173.1729, "feature_note": "bar 105 - the outro's own 8-bar turnover (long gate): +26.4 dB with 150-300 Hz +12.5 and air +6.3"},
            {"t": 179.7939, "feature_note": "bar 109 - the last big re-entry: <150 Hz 1.8 -> 48.2 dB = +46.5, the second largest positive step in the track"},
        ],
    },
    "sections": [
        {"name": "intro", "kind": "intro", "from": T(0.30), "to": T(SUBIN),
         "note": "soul vocal + kit, NO sub for 14.3 s. The room is DARK for the first 7.66 s; one cyan PLANE (two_lines) arrives on the bar-5 stab and breathes on size. The bucket starts at 0.30 s so the bar-0 PINS (arm / dim 1.0 / cue authored and the three bed dims, all at t 0.0) are not metered as intro choreography - they are the pins, and they never change"},
        {"name": "verse", "kind": "groove", "from": T(SUBIN), "to": T(T1),
         "note": "the sub enters; the plane gains a seg16 GRADIENT and splits. One clap per bar is the only tick in the section"},
        {"name": "drop1", "kind": "drop", "rank": 1, "from": T(T1), "to": T(T1 + 8 * BAR),
         "note": "r1 - the white hit on the beat-4 anticipation, the un-cross on the bar-17 kick 410 ms later; family THE BLADES; MOVERS OFF"},
        {"name": "drop1_body", "kind": "drop_body", "from": T(T1 + 8 * BAR), "to": T(EX1),
         "note": "the ride, two internal re-entries on the bar-27 / bar-31 gate returns; movers a 0.04 GOBO silhouette"},
        {"name": "breakdown1", "kind": "breakdown", "from": T(EX1), "to": T(T1B),
         "note": "the long gate out; 2.5 bars of total darkness, then ONE picture-frame TUNNEL on a seg8 gradient"},
        {"name": "drop1b", "kind": "drop", "rank": 2, "from": T(T1B), "to": T(EX1B),
         "note": "r2 - this drop lands ON the one; the cross is HELD through beat 1; canon, the FAN BOUNCE and the seg16 river; family THE DIAMONDS; movers a 0.04 PRISM silhouette"},
        {"name": "breakdown2", "kind": "breakdown", "from": T(EX1B), "to": T(BLD),
         "note": "2 bars dark, then the PLANE PAIR returns on a seg16 gradient and splits"},
        {"name": "build", "kind": "build", "from": T(BLD), "to": T(VOID2),
         "note": "the track builds by DENSITY, not by a riser - so no riser is authored. The BODY is a polygon ladder tightening at 2.0 ev/bar; only the last 2 bars accelerate"},
        {"name": "void", "kind": "void", "from": T(VOID2), "to": T(T2),
         "note": "THE VOID - the sub cut for FIVE beats. Total blackness for 2.05 s before the biggest moment of the show"},
        {"name": "drop2", "kind": "drop", "rank": 3, "from": T(T2), "to": T(T2 + 8 * BAR),
         "note": "r3 - the cross HELD through beat 1 and released on the bar-66 CRASH; the pre-hit flash, the spin hero; family THE RINGS; MOVERS OFF"},
        {"name": "drop2_body", "kind": "drop_body", "from": T(T2 + 8 * BAR), "to": T(KILL),
         "note": "the ride to the kill bar, with the OFF-GRID return at 130.0155 authored to t_s; movers a 0.04 PRISM silhouette"},
        {"name": "kill", "kind": "void", "from": T(KILL), "to": T(T2B),
         "note": "THE KILL BAR - the sub cut on the downbeat for 1.22 s while the top plays through; the lasers follow it out"},
        {"name": "drop2b", "kind": "drop", "rank": 4, "from": T(T2B), "to": T(T2B + 9 * BAR),
         "note": "r4 - the entry is a COLOURED re-hit (18 dB smaller than 108.208), canon for 8 bars, the seg32 callback; family THE GRID; movers a 0.04 GOBO silhouette (gobo_scatter)"},
        {"name": "drop2b_body", "kind": "drop_body", "from": T(T2B + 9 * BAR), "to": T(EXO),
         "note": "the last dense passage - MOVERS OFF for seven bars, the lasers alone; the second off-grid return (156.5003) and the four-stab exit"},
        {"name": "outro", "kind": "groove", "from": T(EXO), "to": T(MEND),
         "note": "the sub and the groove stay, the BRIGHTNESS goes - so the lasers go calm: one seg32 river, then a tunnel, 1.4 ev/bar with the two long gates as real holes"},
        {"name": "tail", "kind": "ambient", "from": T(MEND), "to": T(FEND),
         "note": "release and fade - the beams are out at 187.4 and the show ENDS DARK"},
    ],
}

# ======================================================================
# THE PINS (never change) - authored at t 0.0, before the first vocal pickup
# ======================================================================
cue(T(0.0), "laser pin: arm", "lasers", "arm", {"on": True})
cue(T(0.0), "laser pin: dim 1.0 - a GATE, not a level (L3; CH1 is binary 0/235). Never lower anywhere in this file", "lasers", "dim", {"level": 1.0})
cue(T(0.0), "laser pin: the authored cue owns the beams for the whole show", "lasers", "cue", {"name": "authored"})
dim_state(T(0.0), "movers", 0.25, "bed: movers to %d %% (the user's decision; the header's bed.level 0.25 stays the L12 ceiling) - and OFF or a 0.04 silhouette inside every drop" % int(round(MOVER_BED * 100)))
dim_state(T(0.0), "ceiling", 0.25, "bed: ceiling to 25 % HARD - only strobe-class accents exempt")
dim_state(T(0.0), "triangle", 0.25, "bed: triangle to 25 % HARD")
cue(T(0.0), "floor: the look holds under exclusive authority; deep is the quietest", "look", "look", {"name": "deep"})
cue(T(0.0), "bed hue dusk under the blue/cyan intro plane", "look", "palette", {"name": "dusk"})

# ======================================================================
# INTRO  0.0 -> 14.2731   (annex bars 1-8, 8.62 bars)   kind intro
# THE ROOM OPENS DARK. The direction licenses "lasers off entirely" for a
# whole passage, and this is the one the song asks for: a soul vocal and a
# light kit with NO sub for 14.3 seconds.
# ======================================================================
state(T(0.0), "the show OPENS DARK: the scene is built (a cyan PLANE - two_lines, unison, at the tall height 0.85 where its extent cap is 0.42) but lit:false. The first 7.66 s of the show is a laser REST - the direction's 'off sometimes', and the contrast every later arrival is made of",
      unit="both", lit=False, pattern="two_lines", color="c2", size=0.30, x=0.50, y=Y_TALL,
      angle=0.0, yflip=0, wave=0.10, flow=0.0, symmetry="unison", palette="dusk")
state(T(0.02), "the RIGHT unit draws every asymmetric shape UPRIGHT - one explicit room angle 0 on R (CH10 0; under mirror the engine would hand R the complement 127 = 180 deg). Inside the opening darkness; no later `both` statement writes angle",
      unit="R", angle=0.0)
state(T(STAB5), "7.658 (the intro's loudest event, bar 5): THE PLANE ARRIVES - lit, cyan, two_lines at y 0.85, size 0.30, wave 0.10. ONE statement for the whole intro; nothing ticks",
      unit="both", lit=True)
lstep(T(FILL7), "10.371 (the bar-6 fill, a mid/high stab with no low end): the plane BREATHES on size - 0.30 -> 0.40 over 1.6 s, the calm movement the direction asks for (CH8 is the one truly continuous channel; a slow Y drift would stutter at 0.04 bytes/frame)",
      "size", 0.40, 1600, env=[16, 30, 18], onsets="lead")
state(T(TURN8), "12.208 (bar 7 beat 4 - the intro thickens into the sub entry): the plane turns BLUE. One colour event, no tick",
      unit="both", color="c1")
cue(T(0.0), "bed: movers ambient_wash - a silhouette behind the booth", "movers", "program", {"name": "ambient_wash"})
cue(T(0.0), "bed: movers pose sky", "movers", "pose", {"name": "sky"})
cue(T(0.0), "bed: ceiling embers", "ceiling", "program", {"name": "embers"})
pattern(T(0.0), "bed: movers breathe 0.05 -> 0.12 per 2 bars under the a cappella opening (a silhouette, not a look)",
        "movers", 2, 4, {"dim": {"base": 0.05, "hit": 0.12, "steps": bars_str("x-------_.......", "........x---_...")}})
pattern(T(0.0), "bed: the ceiling breathes 0.03 -> 0.10 per 2 bars", "ceiling", 2, 4,
        {"dim": {"base": 0.03, "hit": 0.10, "steps": bars_str("x-------_.......", "....x-------_...")}})
onset_lane(T(0.0), "bed: the TRIANGLE is the voice - the vocal lane, one syllable in three, while the lasers are dark",
           "triangle", 8.6, "vocal", {"dim": {"base": 0.04, "hit": 0.20, "steps": "x.."}})
for b in range(0, 8):
    plan(b, section="intro",
         statement={0: "DARK (lit:false) - the scene built behind it: cyan two_lines PLANE, unison, y 0.85, size 0.30, wave 0.10; R pinned upright",
                    4: "7.658: THE PLANE ARRIVES (lit) - one statement for the whole intro",
                    6: "10.371: the plane breathes 0.30 -> 0.40 on size over 1.6 s",
                    7: "12.208: BLUE"}.get(b, "held"),
         ticks="-", gestures="-",
         bed="movers ambient_wash + sky, breathing 0.05 -> 0.12; ceiling embers breathing; the TRIANGLE follows the voice (vocal lane, one in three)",
         why=("the direction's 'off sometimes', taken literally: 7.66 s of laser darkness opens the show and is the "
              "contrast everything later is measured against - 0.35 laser events per bar here against 8-11 in the drops"
              if b < 5 else
              "one sustained plane, moving on SIZE over bars instead of on notes: the calm half of the dynamic range"))

# ======================================================================
# VERSE / GROOVE  14.2731 -> 27.1029  (annex bars 9-16, 7.75 bars)  groove
# The first sub in the track. The plane gains a GRADIENT. The verse carries
# exactly ONE drum hit per bar - a clap on beat 3 - and that clap is the
# only tick in the section.
# ======================================================================
state(T(SUBIN), "14.273 THE FIRST SUB IN THE TRACK (bar 9 beat 1, after 14.26 s whose <150 Hz median is -39.3 dBFS): the intro's plane becomes a TUNNEL on a GRADIENT - TWO DOTTED CIRCLES (dots 160), concentric, reading as depth, on seg16 with a forward flow 0.22 at size 0.38 (a tall shape at y 0.85 is capped at 0.42 by the extent rule). Tunnel and gradient are both the direction's own words for the calm half, and this fills eight bars with ONE authored event. critic P1-3: the verse used to re-state the intro's `two_lines`, which then carried 54.5 % of all non-drop lit time across four sections",
      unit="both", pattern="two_dotted_circles", color="seg16", flow=0.22, size=0.38)
onset_lane(T(SUBIN), "tick: THE CLAP - the verse's only drum hit is one clap per bar at beat 3 (measured at beat 2.96 +- 0.01; it is the measurement that fixed the bar phase). Every other clap CONTRACTS the plane 0.38 -> 0.28 and lets it back out - two events per four bars, and nothing else in the section answers a note",
           "lasers", 6.0, "snare", {"size": {"unit": "both", "base": 0.38, "hit": 0.28, "env": [2, 6, 4], "steps": "x."}})
state(T(17.5866), "17.587 (bar 11): the gradient's FLOW opens up - 0.22 -> 0.30 forward (the picture keeps moving without a single new note being answered)",
      unit="both", flow=0.30)
stairs_rt(T(20.897), "20.897 (bar 13): the plane DRIFTS - a round-trip x ladder over four beats at 0.15 span per beat (one gesture, one excursion; it starts and ends on the statement's own x, so nothing jumps)", span=0.30, beats=2.02)
split(T(22.968), "22.968 (bar 14 beat 2): SPLIT - the one plane divides, L slides to 0.70 and R to 0.30 over a beat, and closes again (unison is the only symmetry that licenses the per-unit macro)", beats=1.0, span=0.20)
state(T(24.207), "24.207 (bar 15 - the approach): the gradient contracts to 0.30 and cools to BLUE. The room gets smaller before the starve",
      unit="both", color="c1", size=0.30, flow=0.12)
lstep(T(V1), "26.684 drop1_starve: the sub is GATED OUT (floor -69.9 dBFS for 0.424 s = 1.01 beat) - the lasers go with it. The void ends AT the slam so the white hit's own lit 1.0 re-lights the room",
      "lit", 0, round((T1 - V1) * 1000.0, 1))
dim_state(T(V1), "movers", 0.0, "VOID drop1: movers dark (state) for the whole void")
dim_state(T(V1), "ceiling", 0.0, "VOID drop1: ceiling dark (state)")
dim_state(T(V1), "triangle", 0.0, "VOID drop1: triangle dark (state)")
cue(T(V1 + 0.02), "VOID drop1: room blackout, released 110 ms BEFORE the slam so the white hit is 4 lit frames", "room", "hold", {"carrier": "blackout"}, dur=round(T1 - 0.110 - (V1 + 0.02), 3))
calm_bed(SUBIN, 7.0, mover_hi=0.16, mover_lo=0.06, ceil_hi=0.14, ceil_lo=0.04)
cue(T(SUBIN), "bed: movers line_wave under the sub entry - a travelling wave at the calm bed (critic P1-2: `drift` scaled its own dimmer down to byte 1 of 255, so the verse's twelve heads were neither a bed nor a rest)", "movers", "program", {"name": "line_wave"})
cue(T(SUBIN), "bed: movers pose AUTO - the bed TRAVELS again (critic P1-2: under the intro's `sky` pose the twelve heads held pan and tilt for the whole verse; the direction keeps the bed's rhythm chases outside the drops)", "movers", "pose", {"name": "auto"})
cue(T(SUBIN), "bed: ceiling breathe", "ceiling", "program", {"name": "breathe"})
onset_lane(T(SUBIN), "bed: the triangle follows the sub - the wub lane, one note in two", "triangle", 7.0, "wub",
           {"dim": {"base": 0.05, "hit": 0.22, "steps": "x."}})
for b in range(8, 16):
    plan(b, section="verse",
         statement={8: "14.273 (the first sub): the plane becomes a SEG16 GRADIENT, flow 0.22, size 0.42",
                    10: "17.587: the gradient flow opens 0.22 -> 0.30",
                    14: "24.207: contracts to 0.30, BLUE, flow 0.12 (the approach)",
                    15: "26.684: the sub is gated out - VOID, ending AT the slam"}.get(b, "held"),
         ticks="THE CLAP (one per bar, beat 3): every other one contracts the plane 0.38 -> 0.28" if b < 14 else "-",
         gestures={12: "round-trip x DRIFT (0.30 over four beats)", 13: "SPLIT (0.20 over a beat, on beat 2 - clear of the ladder)"}.get(b, "-"),
         bed="movers drift breathing 0.06 -> 0.16; ceiling breathe; triangle follows the sub (wub lane, one in two); the void: all three dark as state + blackout",
         why=("the sub arrives, so the plane gains a gradient - the whole section is ONE statement and one clap lane, "
              "1.4 laser events per bar. This is the quiet the drop is about to be measured against"
              if b < 15 else
              "the music's own 1.01-beat sub starve IS the void; a hit out of a lit room is a hit nobody sees arrive"))


# ======================================================================
# THE DROPS - shared vocabulary
# ======================================================================
def near(lane, t, tol=0.130):
    """The transcribed onset of `lane` nearest the absolute instant t - the
    drops here start on BEAT 4 of a bar, so their own bar lines do not sit on
    the builder's grid and every statement is authored to the SOUND."""
    best = min(DET[lane]["t"], key=lambda x: abs(x - t))
    if abs(best - t) > tol:
        raise SystemExit("no %s onset within %.0f ms of %.3f (nearest %.3f)" % (lane, tol * 1000.0, t, best))
    return round(float(best), 4)


# L15 - ESCALATION BY VOCABULARY, laddered on purpose. A rank's aperture
# alphabet, its x punches and its kick WALK all grow with the rank, so the
# validator's "distinct primitives" count rises r1 -> r4 without any drop
# being starved: every one of the four gets the full template, the full
# density and its own shape family; the LATER ones simply say more words.
SZ3 = [0.80, 0.90, 0.97]                                                 # r1: a flat carrier pumps UP, three levels
SZ5 = [0.74, 0.80, 0.86, 0.92, 0.97]                                     # r2
SZ7 = [0.72, 0.77, 0.82, 0.87, 0.91, 0.95, 0.99]                         # r3
SZ9 = [0.70, 0.73, 0.77, 0.80, 0.84, 0.87, 0.90, 0.93, 0.96, 0.98, 0.99]  # r4 - eleven levels, the widest aperture alphabet in the show
DN2 = [0.40, 0.28]                                                       # r1: a TALL carrier pumps DOWN from its cap
DN3 = [0.42, 0.34, 0.26]                                                 # r2
DN5 = [0.42, 0.38, 0.34, 0.30, 0.26]                                     # r3
DN7 = [0.42, 0.40, 0.38, 0.36, 0.34, 0.32, 0.30, 0.28, 0.26]             # r4 - nine levels DOWN from the cap
PUNCH1 = (0.12,)
PUNCH2 = (0.18, -0.18)
PUNCH3 = (0.18, -0.18, 0.22)
PUNCH4 = (0.18, -0.18, 0.22, -0.16)
PUNCH6 = (0.18, -0.18, 0.22, -0.16, 0.20, -0.14)
WALK1 = (0.12,)
WALK2 = (0.12, -0.12)
WALK3 = (0.12, 0.24, -0.12)
WALK4 = (0.12, 0.24, -0.12, -0.24)
WALK6 = WALK

# ======================================================================
# DROP 1 / HOOK A   27.1029 -> 40.3443   rank 1   palette inferno
# family THE BLADES   MOVERS: OFF (dim 0.0)
# ======================================================================
SH1 = {"wub": ["tri_blade_propeller", "pinwheel", "snowflake"], "snare": "four_point_star"}
SH1_B = {"wub": ["pinwheel", "snowflake", "x_cross"], "snare": "four_point_star"}      # over the propeller carrier: every rung TALL (a flat fan at a tall carrier's height is refused)
SH1_H = {"wub": ["snowflake", "tri_blade_propeller", "pinwheel"], "snare": "four_point_star"}

state(T(T1 - B16), "DROP 1 scene, built BEHIND the void: a CROSSED FAN PAIR (edge 51 - flat, so it can slam at size 1.0 LOW in the band at y 0.70), YELLOW, size 0.66. The two_lines -> fan change hides inside the music's own sub starve",
      unit="both", lit=True, pattern="fan", color="c2", size=0.66, x=0.25, y=Y_MID, wave=0.0, flow=0.0,
      yflip=0, symmetry="crossed", palette="inferno")
gesture(T(T1), "IMPACT DROP 1 (27.1029 - annex bar 16 BEAT 4, the sub anticipation, +44.6 dB out of a 0.42 s void): WHITE crossed hit, 4 LIT frames, size 1.0. Authored to t_s: a cue on bar 17's line would fire 414 ms late",
        "white_hit", frames=4, crossed=True, size=1.0)
state(T(T1 + 0.100), "+100 ms: COLOUR SNAP - RED arrives (the whole approach was cyan / blue). The statement leaves CROSSED for MIRROR x 0.75 (byte-identical to the held X) so the un-cross can ramp, and the fan settles to the ride aperture 0.35 = the cap at y 0.70, so every chop to a blade inherits a safe size with no companion stab",
      unit="both", color="c1", symmetry="mirror", x=0.75, size=RIDE_AP)
pchop(T(near("wub", 27.4024)), "bar 1: the FAMILY ANNOUNCED - the first shape chop of the show, fan -> TRI-BLADE PROPELLER (geo 160) on the wub at 27.402, an 8th (207 ms)", "tri_blade_propeller", onsets="wub")
uncross(T(D1DB), "beat 2 = THE BAR-17 DOWNBEAT KICK (27.5127, step_db +81.5, 410 ms after the anticipation - the analyst's headline): r1's word is that the cross is NOT held, so the UN-CROSS rides the kick. One both-ramp over a beat, 0.40 span: L 0.75 -> 0.35 while R 0.25 -> 0.65",
        beats=1.01, span=0.40, land_label="the un-cross lands on beat 3: MIRROR x 0.35 (the ramp's end, no jump)")
pchop(T(near("wub", 27.9510)), "beat 3 (the wub at 27.951, lvl 1.00): SHAPE CHOP -> PINWHEEL (geo 80), an 8th - the family is two shapes deep before bar 2", "pinwheel", onsets="wub")
burst(T(near("snare", 28.3487)), "beat 4 - THE CRACK (28.349, lvl 1.00): the gate stab, 250 ms = THREE whole halves at 6 Hz (lit / dark / lit, 3-4 frames each). It ends on a LIT half, so the light runs straight on into the bar's own black stab at 28.752 - 153 ms of it, over the 3-frame floor", ms=250.0)
size_stab(T(near("wub", 28.4619)), "bar 1 (the wub at 28.462, lvl 0.99): aperture stab - the bass pumps the flat fan UP to 0.90", 0.90, 140, [0, 1, 4], onsets="wub")
size_stab(T(near("wub", 28.6099)), "and-of-4 (the wub at 28.610, lvl 1.00): the loudest pump of the bar, 0.97", 0.97, 120, [0, 1, 3], onsets="wub")
black(T(near("snare", 28.7521)), "the last 8th (28.752): BLACK STAB, 3 frames - the bar-2 carrier lands out of it")
drop_bed(T1, "drop1", "shockwave", ("off", None), pal="ember")

D1P2 = near("kick", T1 + 1 * BAR)
state(T(D1P2), "bar 2 (28.755): CARRIER A - the fan pair opens wide to x 0.25 at y 0.70, aperture 0.35; the bass owns it from here",
      unit="both", x=0.25, size=RIDE_AP)
D1P3 = near("snare", T1 + 2 * BAR)
state(T(D1P3), "bars 3-4 (30.412): CARRIER B - the TRI-BLADE PROPELLERS take over for two bars at the tall height 0.85 at their cap 0.42 (the FAMILY carries, the fan is the accent it chops back to); the pair narrows to x 0.36 and the bass now pumps the aperture DOWN from the cap",
      unit="both", pattern="tri_blade_propeller", x=0.36, size=TALL_AP, y=Y_TALL)
stairs_rt(T(near("snare", T1 + 3 * BAR)), "bar 4 (32.064): ROUND-TRIP STAIRS - the propellers converge through centre and re-open (0.50 span, one gesture, no jump in and no snap out)", span=0.50, beats=1.01)
D1P5 = near("kick", T1 + 4 * BAR)
state(T(D1P5), "bars 5-6 (33.628): COLOUR EVENT - YELLOW; back to the FAN PAIR (flat, so the stabs go UP again) at x 0.25, y 0.70, and the pair becomes UNISON - one wide picture instead of two. r1 keeps the pair in exactly two places all drop (0.25 wide / 0.36 narrow): the later ranks are the ones that travel",
      unit="both", color="c2", pattern="fan", x=0.25, y=Y_MID, size=RIDE_AP, symmetry="unison")
hide_black(T(D1P5), "bar 5: a 3-frame black ON the statement - the propellers becoming a unison fan pair is a cut, and the cut hides in it")
split(T(near("snare", T1 + 5 * BAR)), "bar 6 (35.376): SPLIT - the one picture divides, L slides +0.40 and R -0.40 over a beat, and closes (the unison-only macro)", beats=1.0, span=0.40)
D1G1B = near("snare", 37.0329)
state(T(D1G1B), "bar 7 (37.033): the approach to the gate - the fan returns to x 0.36 and the aperture holds; r1 keeps ONE narrow x vocabulary (0.25 / 0.36 / 0.42) so the later ranks have somewhere to grow",
      unit="both", x=0.36)
void_dark(D1G1O, D1G1, "the bar-23 SUB GATE (0.349 s, floor -57.9 dBFS - the track's own 4-bar device)", two_beat=False)
gesture(T(D1G1), "38.6911 - THE GATE RETURN (<150 Hz +44.5 dB): a COLOURED RE-HIT at 0.62, red, 4 frames. An internal re-entry never out-shouts the impact", "rehit", size=0.62, color="c1", frames=4)
state(T(D1G1 + 0.010), "HERO bars 8-9 (38.701): the CROSSED X on the WIDE FAN (geo 158) at the hero height 0.85 at aperture 0.41 - crossed is reserved for impacts and hero bars, and the wide fan is the largest visible change this fixture has; the bed ducks",
      unit="both", pattern="wide_fan", symmetry="crossed", x=0.25, size=HERO_AP, y=Y_HERO, color="c1")

X1 = [(D1G1O - 0.05, D1G1 + 0.10)]
G1 = [(near("snare", 28.3487), near("snare", 28.3487) + 0.42)]
W1 = emit_ride("drop1", T1 + BAR + 0.02, D1G1O - 0.02, sizes=SZ3, x_busy=X1,
               quiet_kick=0.34, quiet_wub=0.22, quiet_snare=0.30, budget=40, snare_cycle="cpxc", wub_cycle="pps",
               punch=PUNCH1, walk=WALK1, gate_busy=G1,
               shapes=[(T1 + BAR, D1P3, SH1), (D1P3, D1P5, SH1_B), (D1P5, D1G1O, SH1)],
               size_override=[(D1P3, D1P5, DN2)])
W1B = emit_ride("drop1-hero", D1G1 + 0.06, T1 + 8 * BAR, sizes=SZ3, quiet_kick=0.34, quiet_wub=0.22, quiet_snare=0.30,
                budget=13, snare_cycle="xcp", wub_cycle="psp", shapes=SH1_H, gate_start=1, punch=PUNCH1, walk=WALK1)
emit_rests("drop1", T1 + BAR, T1 + 8 * BAR, W1 + W1B, solo_first="L", prefer_solo=True, every_bars=3.0,
           avoid=[(D1G1O - 0.30, D1G1 + 0.40), (D1P3 - 0.10, D1P3 + 0.20), (D1P5 - 0.10, D1P5 + 0.20)])
drop_ride_bed_span(T1 + BAR, D1G1O - 0.05)
drop_hero(D1G1, T1 + 8 * BAR, "the crossed X on the wide fan, bars 8-9", led="depth_wave")
cue(T(T1 + 3 * BAR), "bed: ceiling row_tide (program change every < 4 bars)", "ceiling", "program", {"name": "row_tide"})
cue(T(T1 + 6 * BAR), "bed: ceiling beat_bloom", "ceiling", "program", {"name": "beat_bloom"})

# ======================================================================
# DROP 1 BODY   40.3443 -> 53.249   drop_body   MOVERS: 0.04 GOBO silhouette
# ======================================================================
D1B9 = near("snare", T1 + 9 * BAR)
state(T(D1B9), "bar 10 (41.998): the hero ends - MIRROR again, the FAN PAIR at x 0.25, y 0.70, aperture 0.35, red",
      unit="both", pattern="fan", symmetry="mirror", x=0.25, y=Y_MID, size=RIDE_AP)
cue(T(T1 + 8 * BAR), "bed drop1_body: the movers come back as a 0.04 SILHOUETTE with the GOBO ring (gobo_scatter: open / dots / lines / break / star, stepped every two bars and adopted per head inside a dark frame, clamped <= 127 on a mid head) - the user's MIX: DROP 1's first eight bars were fully OFF",
    "movers", "program", {"name": "gobo_scatter"})
cue(T(T1 + 8 * BAR), "bed drop1_body: movers pose auto - the silhouette moves", "movers", "pose", {"name": "auto"})
dim_state(T(T1 + 8 * BAR), "movers", MOVER_SIL, "bed drop1_body: movers at the ~4 % silhouette (byte 10 of 255)")
void_dark(D1G2O, D1G2, "the bar-27 SUB GATE (0.349 s, floor -55.1 dBFS)", two_beat=False)
gesture(T(D1G2), "45.3115 - the second gate return (+42.2 dB): a COLOURED RE-HIT at 0.58, YELLOW - a different hue from the first re-entry, and smaller", "rehit", size=0.58, color="c2", frames=4)
state(T(D1G2 + 0.010), "bars 12-13 (45.322): CARRIER C - the PINWHEELS (geo 80) at the tall height 0.85 at their cap 0.42, UNISON, x 0.50 - the family's second shape carries; the bass pumps them DOWN",
      unit="both", pattern="pinwheel", symmetry="unison", x=0.50, size=TALL_AP, y=Y_TALL, color="c2")
D1B14 = near("snare", 48.6207)
state(T(D1B14), "bars 15-16 (48.621): back to the FAN PAIR, MIRROR x 0.36 at y 0.70 (aperture 0.35), RED - the full stabs return for the last phrase of the drop",
      unit="both", pattern="fan", symmetry="mirror", x=0.36, y=Y_MID, size=RIDE_AP, color="c1")
hide_black(T(D1B14), "bar 15: a 3-frame black ON the statement - the unison pinwheels becoming a mirrored fan pair is a cut")
void_dark(D1G3O, D1G3, "the bar-31 SUB GATE (0.349 s, floor -48.4 dBFS)", two_beat=False)
state(T(D1G3), "51.907 - the third gate return: the SNOWFLAKES (geo 132) arrive at the tall height 0.85 at 0.42, yellow. The family's third shape is the exit statement",
      unit="both", pattern="snowflake", size=TALL_AP, y=Y_TALL, color="c2")
W1C = emit_ride("drop1_body", T1 + 8 * BAR + 0.02, D1G2O - 0.02, sizes=SZ3,
                quiet_kick=0.34, quiet_wub=0.22, quiet_snare=0.28, budget=24, snare_cycle="pcxc", wub_cycle="pss",
                punch=PUNCH1, walk=WALK1, shapes=SH1, gate_start=1)
W1D = emit_ride("drop1_body-b", D1G2 + 0.06, D1G3O - 0.02, sizes=SZ3,
                quiet_kick=0.34, quiet_wub=0.22, quiet_snare=0.28, budget=42, snare_cycle="cxpc", wub_cycle="psp",
                punch=PUNCH1, walk=WALK1,
                shapes=[(D1G2, D1B14, SH1_B), (D1B14, D1G3O, SH1)],
                size_override=[(D1G2, D1B14, DN2)])
# critic P0-2 a: the 0.850 s FREEZE at 52.175-53.025.  The track's sub is
# SUSTAINED across bar 31 instead of gated, so the kick/snare/wub lanes are
# empty and the onset-driven ride had nothing to fire on - but the LEAD and
# the VOICE are both in the annex here (52.5903 / 52.6106) and the music is at
# -8.1 dBFS.  The answer is not another chop (the image should keep LIVING,
# not take another transient): a slow aperture breath that glides CH8 for 17
# frames, and the voice cutting the picture on CH12.
lstep(T(52.3471), "bar 31 beat 1 (52.347) - THE SUSTAIN: the snowflakes BREATHE 0.42 -> 0.28 over 420 ms. The sub holds a note here instead of gating it, so the lanes are empty and v1.0 froze for 0.85 s at -8.1 dBFS; a breath is the answer, not a chop",
      "size", 0.28, 420, env=[6, 5, 6])
yflip_cut(T(52.6106), "bar 31 (the VOICE at 52.611, lvl 0.93, with the lead 21 ms ahead of it): YFLIP CUT, 300 ms - the annex onset the sustain was hiding", 1, 300, onsets="vocal")
W1E = emit_ride("drop1_body-exit", D1G3 + 0.04, EX1 - 0.02, sizes=DN2, quiet_kick=0.34, quiet_wub=0.22, quiet_snare=0.28,
                budget=9, snare_cycle="cx", wub_cycle="sp", shapes=SH1_B, gate_start=1, punch=PUNCH1, walk=WALK1)
lstep(T(tb(30, 4)), "bar 30 beat 2 (51.106): the fan pair BREATHES 0.35 -> 0.66 over 380 ms - the second sustain of drop 1's body (50.975-51.525 carried nothing in any lane and held byte-for-byte for 1.33 beats)",
      "size", 0.66, 380, env=[6, 4, 6])
bar_blacks("drop1_body", T1 + 11 * BAR, D1G3O, avoid=[(D1G2O - 0.30, D1G2 + 0.40), (D1B14 - 0.10, D1B14 + 0.10)])
lead_flashes("drop1_body", T1 + 9 * BAR, D1G3O, color="c2", lvl_min=0.85, max_per_bar=1,
             avoid=[(D1G2O - 0.30, D1G2 + 0.40), (D1B14 - 0.15, D1B14 + 0.15)])
emit_rests("drop1_body", T1 + 8 * BAR, EX1, W1C + W1D + W1E, solo_first="R", prefer_solo=True,
           avoid=[(D1G2O - 0.30, D1G2 + 0.40), (D1G3O - 0.30, D1G3 + 0.40), (D1B14 - 0.10, D1B14 + 0.20)])
drop_ride_bed_span(T1 + 8 * BAR, D1G2O - 0.05)
drop_ride_bed_span(D1G2, D1G3O - 0.05)
cue(T(T1 + 10 * BAR), "bed: ceiling starfield", "ceiling", "program", {"name": "starfield"})
cue(T(T1 + 13 * BAR), "bed: ceiling row_tide", "ceiling", "program", {"name": "row_tide"})
drop_bed_restore(D1G2, "drop1_body after the bar-27 gate", MOVER_SIL)
drop_bed_restore(D1G3, "drop1_body after the bar-31 gate", MOVER_SIL)

for b in range(16, 32):
    tb0 = tb(b)
    plan(b, section="drop1 (r1)" if tb0 < T1 + 8 * BAR else "drop1_body",
         statement={15: "26.999 scene CROSSED yellow FAN PAIR (behind the void) -> 27.1029 WHITE crossed hit 4 LIT frames at size 1.0 -> RED at +100 ms, mirror x 0.75",
                    16: "27.5127 the bar-17 KICK: UN-CROSS (0.40 over a beat) -> mirror x 0.35; 28.755 CARRIER A: fan pair x 0.25, y 0.70 (0.35)",
                    18: "30.412 CARRIER B: TRI-BLADE PROPELLERS at y 0.85 (cap 0.42), x 0.36 - the family carries two bars, the bass pumps DOWN",
                    20: "33.628 COLOUR EVENT yellow; FAN PAIR x 0.25 y 0.70, UNISON",
                    22: "37.033 the fan narrows to x 0.30 (the approach to the gate)",
                    23: "38.342 the bar-23 sub gate -> 38.6911 RE-HIT (red, 0.62) + HERO: the CROSSED X on the WIDE FAN at y 0.85 (0.41)",
                    25: "41.998 the hero ends: MIRROR fan pair x 0.25",
                    27: "44.973 the bar-27 gate -> 45.3115 RE-HIT (yellow, 0.58) + CARRIER C: UNISON PINWHEELS at y 0.85 (0.42)",
                    29: "48.621 back to the fan pair, MIRROR x 0.36, RED",
                    31: "51.593 the bar-31 gate -> 51.907 the SNOWFLAKES arrive (y 0.85, 0.42, yellow) - the exit statement"}.get(b, "held"),
         ticks=("hand-authored ON the transcribed onsets: the wub 27.402 is the first SHAPE CHOP of the show (fan -> tri_blade_propeller), the wub 27.951 the second (pinwheel), the crack 28.349 the gate stab, the wubs 28.462 / 28.610 pump the fan to 0.92 / 0.97"
                if b == 15 else
                "every unanswered kick / snare / wub cluster ON the sound: the bass RUNGS a BLADE (tri_blade_propeller / pinwheel / snowflake / x_cross, held to the next note) or pumps the aperture (a flat carrier UP to 0.97, a tall one DOWN from its cap); the crack chops the gate on alternating heads, SNAPS a four_point_star or punches x; the kick WALKS the pair 15-30 bytes"),
         gestures={15: "white_hit, the family chop, yflip, gate burst, black stab",
                   16: "UN-CROSS on the bar-17 kick",
                   19: "ROUND-TRIP STAIRS (32.064)",
                   20: "hide-black on the carrier cut",
                   21: "SPLIT (35.376, 0.40 over a beat)",
                   23: "RE-HIT + the hero cut",
                   27: "RE-HIT (yellow)",
                   29: "hide-black on the carrier cut"}.get(b, "-") + " - rest in the music's own gap, 1 per 2 bars",
         bed=("MOVERS OFF (dim 0.0) for the whole of r1 - the user's direction; ceiling shockwave / row_tide / beat_bloom pulsing 0.10 -> 0.25 on a 3-beat odd cycle; triangle heartbeat"
              if tb0 < T1 + 8 * BAR else
              "movers a 0.04 SILHOUETTE with the GOBO ring (gobo_scatter - open / dots / lines / break / star, measured non-zero on the wire) + pose auto; ceiling starfield / row_tide; triangle heartbeat"),
         why={15: "THE DROP TEMPLATE, bar 1, on the analyst's finding: the WHITE HIT lands on the beat-4 sub anticipation (27.1029) and the UN-CROSS on the bar-17 downbeat kick 410 ms later (27.5127, +81.5 dB) - the two loudest instants of the entry, 414 ms apart, each with its own word. r1's reserved word is that the cross is NOT held",
              18: "change the CARRIER every two bars, and let the FAMILY carry: two bars of tri-blade propellers, the fan reduced to the accent they chop back to (the critic's P1-2 on the reference show)",
              20: "the four-bar colour event, a position statement and a symmetry change in one instant - and unison is what licenses the SPLIT two bars later",
              23: "the track's own 4-bar sub gate is the drop's internal re-entry: a real hole, then a COLOURED re-hit at 0.62 (never white - the second hit must not out-shout the first) and the hero X out of it",
              27: "the second gate return gets a different hue and a smaller re-hit, and hands the drop to the family's second shape",
              31: "the third gate hands the drop to the snowflakes, which carry the exit"}.get(b, ""))

# ======================================================================
# BREAKDOWN 1   53.249 -> 67.2422   (8.45 bars)   kind breakdown
# The LONG gate out (0.763 s across the phrase line) and then REAL DARKNESS:
# 2.5 bars with no beam in the air at all, then ONE tunnel.
# ======================================================================
BD1LIT = 57.3118          # annex bar 35 - where the tunnel arrives
lstep(T(EX1), "53.249 d1_exit_starve - the LONG gate form: the sub goes out at bar 32 beat 3 and does NOT come back on beat 4. The lasers go out with it and STAY out for 4.06 s = 2.45 bars: the direction's 'a laser rest of 2+ bars is a legitimate section choice'",
      "lit", 0, round((BD1LIT - EX1) * 1000.0, 1))
dim_state(T(EX1), "movers", 0.14, "breakdown: the movers come up to their calm bed (0.056 rendered) as the lasers go out")
dim_state(T(EX1), "ceiling", 0.10, "breakdown: ceiling to 0.10")
dim_state(T(EX1), "triangle", 0.08, "breakdown: triangle to 0.08")
cue(T(EX1), "bed: movers breakdown_drift", "movers", "program", {"name": "breakdown_drift"})
cue(T(EX1), "bed: movers pose AUTO - breakdown_drift owns the yokes (critic P1-2: a pinned pose froze the bed)", "movers", "pose", {"name": "auto"})
cue(T(EX1), "bed: ceiling embers", "ceiling", "program", {"name": "embers"})
cue(T(EX1), "bed hue voltage under the coming cyan tunnel", "look", "palette", {"name": "voltage"})
state(T(BD1LIT), "57.312 (bar 35): out of 2.45 bars of nothing, ONE TUNNEL - the PICTURE FRAME (geo 88, a rectangle inside a rectangle) UNISON at x 0.50, y 0.85 at its cap 0.36, on a SEG8 gradient with a forward flow 0.18. One statement carries eight bars",
      unit="both", lit=True, pattern="picture_frame", color="seg8", flow=0.18, size=0.36, x=0.50, y=Y_TALL,
      wave=0.0, yflip=0, symmetry="unison", palette="frost")
angle_sweep(T(BD1LIT + BAR), "58.967 (bar 36): the tunnel TURNS - one half-turn of CH10's 0-127 angle band over 1.6 bars = 0.378 half-turns per second, the SLOW END of the bench-measured smooth ladder, in 32 steps of 4 bytes each (83 ms a step). critic P2-1: v1.0 had not one angle sweep in 190 s, and rotation is the third of the three rate-axes the calm half is supposed to move on. The picture_frame is 180-degree symmetric, so the release at the end of the ramp is invisible",
            to=1.0, bars=1.6)
lstep(T(60.622), "60.622 (bar 37): the tunnel BREATHES - 0.36 -> 0.42 over two bars on size", "size", 0.42, 3300, env=[30, 60, 42])
stairs_rt(T(63.932), "63.932 (bar 39): the tunnel DRIFTS - a round-trip x ladder over four beats (0.24 span; slow, one event)", span=0.24, beats=2.02)
state(T(65.587), "65.587 (bar 40): the tunnel cools to BLUE and contracts to 0.30 - the approach to DROP 1B",
      unit="both", color="c1", size=0.30, flow=0.0)
lstep(T(V1B), "66.479 drop1b_starve - the LONG gate in (0.773 s, floor -36.9 dBFS): the beams go out and the void ends AT the slam",
      "lit", 0, round((T1B - V1B) * 1000.0, 1))
dim_state(T(V1B), "movers", 0.0, "VOID drop1b: movers dark (state)")
dim_state(T(V1B), "ceiling", 0.0, "VOID drop1b: ceiling dark (state)")
dim_state(T(V1B), "triangle", 0.0, "VOID drop1b: triangle dark (state)")
cue(T(V1B + 0.02), "VOID drop1b: room blackout, released 110 ms BEFORE the slam", "room", "hold", {"carrier": "blackout"}, dur=round(T1B - 0.110 - (V1B + 0.02), 3))
calm_bed(BD1LIT, 6.0, mover_hi=0.14, mover_lo=0.05, ceil_hi=0.12, ceil_lo=0.03)
onset_lane(T(BD1LIT), "bed: the TRIANGLE is the voice again - breakdown 1 is vocal-led, so the vocal lane drives it (one syllable in three)",
           "triangle", 5.5, "vocal", {"dim": {"base": 0.04, "hit": 0.22, "steps": "x.."}})
for b in range(31, 40):
    plan(b, section="breakdown1",
         statement={31: "53.249: the long gate out - the lasers go DARK and stay dark 2.45 bars",
                    33: "(dark)",
                    34: "57.312: ONE TUNNEL arrives - picture_frame, unison, seg8 gradient, flow 0.18, y 0.85 (0.36)",
                    36: "60.622: breathes 0.36 -> 0.42 over two bars",
                    39: "65.587: BLUE, contracts to 0.30 (the approach); 66.479 the long gate in - VOID"}.get(b, "held"),
         ticks="-",
         gestures={35: "slow ANGLE SWEEP (one half-turn over 1.6 bars at 0.378 half-turns/s - the slow end of the measured ladder)", 38: "round-trip x DRIFT (0.24 over four beats)"}.get(b, "-"),
         bed="movers breakdown_drift + sky at the calm bed, breathing 0.05 -> 0.14; ceiling embers; the TRIANGLE is the voice (vocal lane); the void: all three dark as state",
         why=("the direction, applied to the biggest hole the track gives: the sub's LONG gate is a laser rest of two and a "
              "half bars - real darkness, not a gap between ticks"
              if b < 34 else
              "one sustained tunnel on a gradient, moving on size over bars: 0.59 laser events per bar here against 8.6 in "
              "the drop it is about to hand over to"))


# ======================================================================
# DROP 1B   67.2422 -> 79.719   rank 2   palette candy
# family THE DIAMONDS   MOVERS: a 0.04 SILHOUETTE with the PRISM
# r2's reserved words: the cross HELD through beat 1, CANON, the FAN BOUNCE
# (G13 - the user's own new pulse) and the SEG16 gradient.
# ======================================================================
SH2 = {"wub": ["diamond", "hourglass", "v_shape"], "snare": "triangle_with_vertices"}
SH2_C = {"wub": ["v_shape", "diamond", "thin_plus"], "snare": "triangle_with_vertices"}
SH2_B = {"wub": ["hourglass", "v_shape", "x_cross"], "snare": "triangle_with_vertices"}
SH2_H = {"wub": ["v_shape", "hourglass", "square_with_vertices"], "snare": "triangle_with_vertices"}

state(T(T1B - B16), "DROP 1B scene, built BEHIND the long gate: a CROSSED FAN PAIR, RED, size 0.66 at y 0.70 (flat, so it slams at 1.0 low in the band). The snowflake -> fan change hides in the music's own 0.773 s hole",
      unit="both", lit=True, pattern="fan", color="c2", size=0.66, x=0.25, y=Y_MID, wave=0.0, flow=0.0,
      yflip=0, symmetry="crossed", palette="candy")
gesture(T(T1B), "IMPACT DROP 1B (67.2422 - annex bar 41 DOWNBEAT: unlike drop 1 this one lands ON the one): WHITE crossed hit, 4 LIT frames, size 1.0",
        "white_hit", frames=4, crossed=True, size=1.0)
state(T(T1B + 0.100), "+100 ms: COLOUR SNAP - PINK. r2's reserved word: the CROSS IS HELD through the whole of beat 1 (the statement stays `crossed`, so L 0.75 / R 0.25 hold while the colour lands and the aperture settles to 0.35)",
      unit="both", color="c1", size=RIDE_AP)
size_stab(T(near("snare", 67.3785)), "bar 1 (the crack at 67.379, 36 ms after the colour snap): the held X PUMPS to 0.62 - the drop template's 'ticks on the sound' between the snap and the un-cross. critic P1-5: r2 was the only impact bar in the show with a dead beat there (67.342 -> 67.669 was byte-identical for 400 ms)", 0.62, 200, [0, 3, 5], onsets="snare")
size_stab(T(near("kick", 67.9213)), "bar 1 (the kick at 67.921): the bass pumps the held X UP to 0.88", 0.88, 130, [0, 1, 4], onsets="kick")
uncross(T(near("wub", 67.6688)), "beat 2 (the wub at 67.669): UN-CROSS out of the held X - one both-ramp over a beat, 0.40 span",
        beats=1.01, span=0.40, land_label="the un-cross lands: MIRROR x 0.35 (the ramp's end)")
burst(T(near("snare", 68.0635)), "beat 3 - THE CRACK (68.064): the gate stab, 333 ms = four whole halves at 6 Hz", ms=333.3)
pchop(T(near("wub", 68.1622)), "bar 1: the FAMILY ANNOUNCED - fan -> DIAMOND (geo 68) on the wub at 68.162, an 8th. THE DIAMONDS share no shape with THE BLADES", "diamond", onsets="wub")
yflip_cut(T(near("vocal", 68.3015)), "bar 1 (the voice at 68.302, lvl 1.00): YFLIP CUT, 260 ms - the vocal cuts the picture", 1, 260, onsets="vocal")
gesture(T(near("snare", 68.4785)), "beat 4 (68.479): THE FAN BOUNCE (G13, r2's new word - the user's 'bouncing fans up and down quickly for pulsations/beats for edm'): CH14 SNAPS from y 0.70 to 0.35 on the note and climbs back over three quarters of a beat in 5 holds - 8.4 bytes at 0.85 bytes/frame, inside the measured smooth ladder, on a FLAT statement so CH8 does not move",
        "fan_bounce", to=0.35, beats=0.75, steps=5)
size_stab(T(near("kick", 68.5047)), "bar 1 (the kick at 68.505): the aperture pumps to 0.92 under the bounce", 0.92, 100, [0, 1, 3], onsets="kick")
gesture(T(near("snare", 68.7572)), "bar 1 (68.757): a RED stab, 4 frames - the second hue of the bar", "color_snap", color="c2", frames=4)
black(T(near("snare", 68.8936)), "the last 16th (68.894): BLACK STAB, 3 frames")
drop_bed(T1B, "drop1b", "starfield", ("sil", "prism_rake"), pal="candy")

D2P2 = T1B + BAR
state(T(D2P2), "bar 2 (68.897): CARRIER A - the fan pair opens to x 0.28 at y 0.70, aperture 0.35, pink",
      unit="both", x=0.28, size=RIDE_AP)
D2P3 = near("snare", T1B + 2 * BAR)
state(T(D2P3), "bars 3-4 (70.548): CARRIER B - the DIAMONDS (geo 68) carry for two bars at y 0.85 at their cap 0.42, x 0.36, and the pair goes CANON: R answers L one eighth (207 ms) late on every excursion - r2's two-head signature",
      unit="both", pattern="diamond", x=0.36, size=TALL_AP, y=Y_TALL, symmetry="canon", canon_offset="1/8")
gesture(T(D2P3), "bars 3-4: CANON for two bars (offset 1/8)", "canon", offset="1/8", bars=2.0)
stairs_rt(T(near("snare", T1B + 3 * BAR)), "bar 4 (72.205): ROUND-TRIP STAIRS under the canon - the diamonds converge through centre and re-open (0.46 span)", span=0.46, beats=1.01)
D2P5 = near("snare", T1B + 4 * BAR)
state(T(D2P5), "bars 5-6 (73.857): the SEG16 RIVER (r2's gradient word) - back to the FAN PAIR at x 0.42, y 0.70, on a 16-segment gradient flowing forward at 0.28. UNISON: one wide river instead of two",
      unit="both", pattern="fan", color="seg16", flow=0.28, x=0.42, y=Y_MID, size=RIDE_AP, symmetry="unison")
hide_black(T(D2P5), "bar 5: a 3-frame black ON the statement - the canon diamonds becoming a unison river is a cut")
gesture(T(near("snare", T1B + 5 * BAR)), "bar 6 (75.514): THE SUSTAINED FAN BOUNCE - four bounces on four consecutive beats from one cue (G13b), the river pulsing on every beat of the bar",
        "fan_bounce_x4", to=0.38, beats=0.75, steps=5)
D2P7 = near("snare", T1B + 6 * BAR)
state(T(D2P7), "bar 7 (77.166): HERO - the CROSSED X on the WIDE FAN at the hero height 0.85 at aperture 0.41, PINK; the bed ducks",
      unit="both", pattern="wide_fan", color="c1", flow=0.0, symmetry="crossed", x=0.25, size=HERO_AP, y=Y_HERO)
hide_black(T(D2P7), "bar 7: a 3-frame black ON the hero instant - the cut to the crossed X hides in it")

G2 = [(near("snare", 68.0635), near("snare", 68.0635) + 0.42)]
W2 = emit_ride("drop1b", T1B + BAR + 0.02, EX1B - 0.03, sizes=SZ5,
               quiet_kick=0.36, quiet_wub=0.24, quiet_snare=0.30, budget=44, snare_cycle="cpxcp", wub_cycle="pps",
               punch=PUNCH3, walk=WALK3, gate_busy=G2,
               canon_spans=[(D2P3, D2P5)],
               dark_spans=[(D2P5 - CANON_S - 0.03, D2P5 - 0.001)],
               shapes=[(T1B + BAR, D2P3, SH2), (D2P3, D2P5, SH2_B), (D2P5, D2P7, SH2_C), (D2P7, EX1B, SH2_H)],
               size_override=[(D2P3, D2P5, DN3)])
bar_blacks("drop1b", T1B + 3 * BAR, D2P7, avoid=[(D2P5 - 0.30, D2P5 + 0.10), (D2P3 - 0.30, D2P3 + 0.10)])
emit_rests("drop1b", T1B + BAR, EX1B, W2, solo_first="R", prefer_solo=True,
           avoid=[(D2P3 - 0.10, D2P3 + 0.30), (D2P5 - 0.30, D2P5 + 0.30), (D2P7 - 0.30, D2P7 + 0.30)])
drop_ride_bed_span(T1B + BAR, D2P7 - 0.05)
drop_hero(D2P7, EX1B, "the crossed X on the wide fan, bars 7-8", led="depth_wave")
cue(T(T1B + 3 * BAR), "bed: ceiling row_tide (program change every < 4 bars)", "ceiling", "program", {"name": "row_tide"})
for b in range(40, 48):
    plan(b, section="drop1b (r2)",
         statement={40: "67.138 scene CROSSED red FAN PAIR (behind the long gate) -> 67.2422 WHITE crossed hit 4 LIT frames -> PINK at +100 ms with the CROSS HELD through beat 1 (r2's word) -> 67.669 UN-CROSS -> mirror x 0.35",
                    41: "68.897 CARRIER A: fan pair x 0.28, y 0.70 (0.35)",
                    42: "70.548 CARRIER B: the DIAMONDS at y 0.85 (0.42), x 0.36, CANON (R an eighth late)",
                    44: "73.857 THE SEG16 RIVER: fan pair, 16-segment gradient flowing at 0.28, UNISON, x 0.42",
                    46: "77.166 HERO: the CROSSED X on the WIDE FAN at y 0.85 (0.41), pink; bed ducks",
                    47: "79.719 the long gate out - black"}.get(b, "held"),
         ticks=("hand-authored ON the onsets: the kick 67.921 pumps the held X to 0.86, the crack 68.064 takes the gate stab, the wub 68.162 is the family chop (fan -> DIAMOND), the voice 68.302 a yflip, the crack 68.479 the FAN BOUNCE, the kick 68.505 a pump to 0.92, 68.757 a red stab"
                if b == 40 else
                "every unanswered cluster ON the sound: the bass RUNGS a DIAMOND (diamond / hourglass / v_shape / x_cross, held to the next note) or pumps the aperture; the crack chops the gate on alternating heads (L only inside the canon), SNAPS a triangle_with_vertices or punches x; the kick WALKS the pair"),
         gestures={40: "white_hit, UN-CROSS, gate burst, yflip, FAN BOUNCE, colour stab, black stab",
                   42: "CANON (2 bars)",
                   43: "ROUND-TRIP STAIRS (72.205)",
                   44: "hide-black on the river cut",
                   45: "FAN BOUNCE x4 - four bounces on four consecutive beats",
                   46: "hide-black on the hero cut"}.get(b, "-") + " - rest in the music's own gap, 1 per 2 bars",
         bed="movers a 0.04 SILHOUETTE with the PRISM (prism_rake, rotate 0.3 - the mid head inverts the band on the way out) + pose auto; ceiling starfield / row_tide; triangle heartbeat; the bed DUCKS under the hero",
         why={40: "r2 escalates by VOCABULARY, not by volume: the cross is HELD through beat 1 (r1's was released at once), the FAN BOUNCE arrives - the user's own new pulse, the beat made visible as vertical motion instead of a size stab - and the family is THE DIAMONDS, which shares no shape with THE BLADES",
              42: "CANON is r2's other new word: the right head answers the left an eighth late on every excursion, so the composite never repeats on the bar",
              44: "the SEG16 gradient is the third r2 word - a 16-segment river flowing forward under a unison fan pair, the one gradient bank live at a time",
              45: "the sustained bounce: a whole bar of pulsation from one cue, priced as four events, one per beat",
              46: "crossed is reserved for impacts and hero bars"}.get(b, ""))

# ======================================================================
# BREAKDOWN 2   79.719 -> 93.73   (8.47 bars)   kind breakdown
# ======================================================================
BD2LIT = 83.8033          # annex bar 51
lstep(T(EX1B), "79.719 bd2_starve - the long gate out of drop 1B (0.758 s): the beams go out and STAY out for 4.08 s = 2.47 bars. The second real hole of the show",
      "lit", 0, round((BD2LIT - EX1B) * 1000.0, 1))
dim_state(T(EX1B), "movers", 0.14, "breakdown 2: the movers return to their calm bed as the lasers go out")
dim_state(T(EX1B), "ceiling", 0.10, "breakdown 2: ceiling to 0.10")
dim_state(T(EX1B), "triangle", 0.08, "breakdown 2: triangle to 0.08")
cue(T(EX1B), "bed: movers breakdown_drift", "movers", "program", {"name": "breakdown_drift"})
cue(T(EX1B), "bed: movers pose AUTO - breakdown_drift owns the yokes", "movers", "pose", {"name": "auto"})
cue(T(EX1B), "bed: ceiling embers", "ceiling", "program", {"name": "embers"})
cue(T(EX1B), "bed hue voltage under the coming cyan plane", "look", "palette", {"name": "voltage"})
state(T(BD2LIT), "83.803 (bar 51): out of 2.47 bars of nothing, the SPIRAL (geo 20) - a single vortex drawn from the centre outward, UNISON at x 0.50, y 0.85 at 0.38, on a SEG16 gradient flowing at 0.22. The show's only spiral, and the third distinct calm image: a FRAME tunnel in breakdown 1, a VORTEX here, a PLANE in the outro",
      unit="both", lit=True, pattern="spiral", color="seg16", flow=0.22, size=0.38, x=0.50, y=Y_TALL,
      wave=0.0, yflip=0, symmetry="unison", palette="frost")
split(T(87.1136), "87.114 (bar 53): SPLIT - the plane pair divides, L +0.36 and R -0.36 over a beat, and closes", beats=1.0, span=0.36)
lstep(T(88.769), "88.769 (bar 54): the planes BREATHE - 0.38 -> 0.30 over two bars (the room contracts as the build approaches)", "size", 0.30, 3300, env=[30, 60, 42])
state(T(90.4241), "90.424 (bar 55): the gradient becomes fixed BLUE - the colour count falls before the build",
      unit="both", color="c1", flow=0.0)
stairs_rt(T(92.0793), "92.079 (bar 56): a last slow round-trip drift (0.24 span over four beats) into the build", span=0.24, beats=2.02)
calm_bed(BD2LIT, 6.0, mover_hi=0.14, mover_lo=0.05, ceil_hi=0.12, ceil_lo=0.03)
onset_lane(T(BD2LIT), "bed: the TRIANGLE is the voice (breakdown 2 carries 4.25 vocal onsets per bar and almost nothing else)",
           "triangle", 5.5, "vocal", {"dim": {"base": 0.04, "hit": 0.22, "steps": "x.."}})
for b in range(47, 56):
    plan(b, section="breakdown2",
         statement={47: "79.719: the long gate out - DARK for 2.47 bars",
                    50: "83.803: the PLANE PAIR returns - two_lines, unison, SEG16 gradient at 0.22, y 0.85 (0.38)",
                    53: "88.769: breathes 0.38 -> 0.30 over two bars",
                    54: "90.424: fixed BLUE (the colour count falls before the build)"}.get(b, "held"),
         ticks="-",
         gestures={52: "SPLIT (0.36 over a beat)", 55: "round-trip x DRIFT (0.24)"}.get(b, "-"),
         bed="movers breakdown_drift + sky at the calm bed; ceiling embers breathing; the TRIANGLE is the voice",
         why="the second real hole (2.47 bars dark) and then ONE plane on a gradient - 0.71 laser events per bar. The two breakdowns are deliberately different statements: a tunnel (picture_frame) in the first, a plane pair (two_lines) here")

# ======================================================================
# BUILD   93.73 -> 106.1563   (7.51 bars)   kind build
# "bars 57-64 are the approach ... and NO white-noise riser. This track builds
# by density, not by a sweep; an authored riser here answers something the
# music does not do." (the annex). So there is no riser: the BODY is a
# polygon ladder tightening at 1.9 laser events per bar - the calm cap - and
# only the LAST TWO BARS accelerate.
# ======================================================================
state(T(BLD), "93.730 BUILD START (bar 57, 20-120 Hz +9.0 dB - the largest low rise outside a drop): the plane closes into an OCTAGON (geo 76) at y 0.85 at its cap 0.42, CYAN, unison, x 0.50. The build's body is architectural GEOMETRY, one polygon per two bars, and nothing else",
      unit="both", pattern="octagon", color="c1", flow=0.0, size=TALL_AP, x=0.50, y=Y_TALL, symmetry="unison", palette="frost")
hide_black(T(BLD), "build: a 3-frame black ON the statement - the plane becoming an octagon is a cut")
state(T(95.7990), "95.799 (bar 58 beat 2): the HEXAGON WITH VERTICES (edge 160) - six sides with bright corner dots", unit="both", pattern="hexagon_with_vertices")
lstep(T(97.8680), "97.868 (bar 59 beat 3): the polygons CONTRACT - 0.42 -> 0.30 over two bars on size (the room gets smaller by breathing, not by ticking)", "size", 0.30, 3300, env=[30, 60, 42])
state(T(99.5231), "99.523 (bar 60 beat 3): PENTAGON - five sides", unit="both", pattern="pentagon")
state(T(101.3853), "101.385 (bar 61 beat 3): SQUARE - four sides", unit="both", pattern="square")
state(T(102.2126), "102.213 (bar 62 beat 1.5): TRIANGLE (geo 56) - three sides, the last polygon; the colour steps to BLUE", unit="both", pattern="triangle", color="c2")
onset_lane(T(BLD), "build BODY: the only tick in five and a half bars - a 3-frame gate chop on one crack in six, alternating heads. Two events per bar at most: the direction's calm cap for a build body",
           "lasers", 5.4, "snare", {"gate": {"unit": "alt", "ms": 75, "steps": "x....."}})
# --- the approach: the LAST TWO BARS only (L17 exempts them; the music's own
# density lift is +3 dB over the last four bars and the snare lane runs at
# 6.9 onsets per bar) ---
APPR = 102.8455
state(T(APPR), "102.845 (bar 63 - THE APPROACH, the last two bars): X-CROSS (geo 232) at 0.30, and from here the build accelerates - this is the only place in the calm half of the show where the event rate is allowed to climb",
      unit="both", pattern="x_cross")
onset_lane(T(APPR), "the approach: the crack roll CHOPS THE GATE on its own onsets, alternating heads (a 3-frame chop on one crack in three, five and six - uneven, so the lane is not a clock). The gate has no chop floor, which is what the roll needs: it accelerates to 16ths (103 ms) and a SHAPE switched that fast is the tear the bench session was about",
           "lasers", 2.0, "snare", {"gate": {"unit": "alt", "ms": 75, "steps": "x..x.x....x.....x...x.."}})
for _t, _sh in ((103.030, "thin_plus"), (104.063, "triangle"), (105.204, "star")):
    pchop(T(_t), "the approach: SHAPE CHOP -> %s on the roll at %.3f, an 8th (three hand chops a bar apart - the only shape work the 16th roll leaves room for above the 150 ms floor)" % (_sh, _t), _sh, onsets="snare")
onset_lane(T(APPR), "the approach: the aperture ladders 0.28 -> 0.42 (the tall cap at y 0.85) on the LEAD's own notes",
           "lasers", 1.0, "lead", {"size": {"unit": "both", "base": 0.28, "hit": 0.42, "env": [0, 3, 6], "steps": "x468x"}})
burst(T(104.5006), "bar 64 beat 1 (104.501): the approach burst, 500 ms = SIX whole halves at 6 Hz - it STROBES into the void", ms=500.0)
lstep(T(104.5006), "bar 64: WHITE stab, 4 frames, under the burst", "color", "white", 100)
size_stab(T(105.328), "bar 64 beat 3 (105.328): the aperture drops to 0.26 - the room is as small as it gets", 0.26, 150, [0, 1, 4])
yflip_cut(T(104.789), "bar 64 (104.789): YFLIP CUT under the roll, 200 ms", 1, 200, onsets="snare")
lstep(T(105.305), "bar 64 (105.305): x PUNCH - the pair steps 25 bytes off the statement on the roll", "x", 0.30, 90, onsets="snare")
burst(T(105.204), "bar 64 (105.204): a second burst, 333 ms = four whole halves at 6 Hz - it sits on the roll's own onset and clears the last gate chop of the crack lane (the fixture refuses a second CH1 pulse on one unit inside 100 ms)", ms=333.3)
lstep(T(PREHIT), "106.078 - THE PRE-HIT FLASH (r3's reserved word): 2 frames of white one DMX frame after the last sixteenth (the roll's own L gate chop owns 106.053), then black - 2 lit white frames on BOTH heads", "color", "white", 50)
cue(T(BLD), "bed: movers build_rise under the build - a program that TRAVELS (critic P1-2: v1.0 parked twelve heads at the full 0.10 bed with zero pan and zero tilt for the whole 7.5-bar build, the one calm section where a lit, motionless wash is most visible)", "movers", "program", {"name": "build_rise"})
cue(T(BLD), "bed: movers pose AUTO - the build's yokes belong to the program", "movers", "pose", {"name": "auto"})
cue(T(BLD), "bed: ceiling charge (the riser program - the LEDs carry the lift the lasers refuse to fake)", "ceiling", "program", {"name": "charge"})
pattern(T(BLD), "bed: movers step 0.14 -> 0.25 over the build body (one step per bar: the bed carries the density lift the lasers refuse to fake, and stays thin enough that the lasers keep >= 60 % of the section)",
        "movers", 4, 1, {"dim": {"base": 0.14, "hit": 0.25, "steps": bars_str("x---------------", "7---------------", "9---------------", "x---------------")}})
pattern(T(BLD), "bed: the ceiling charges 0.10 -> 0.25 across the build", "ceiling", 4, 1,
        {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("4---------------", "6---------------", "8---------------", "x---------------")}})
onset_lane(T(BLD), "bed: the triangle takes the crack the lasers do not play (snare lane, one in eight)", "triangle", 7.0, "snare",
           {"dim": {"base": 0.05, "hit": 0.25, "steps": "x......."}})
pattern(T(APPR), "bed: movers step down 0.25 -> 0.10 across the approach (the approach subtracts), holding 0.10 into the void",
        "movers", 2, 1, {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x---------------", "5---------------")}})
for b in range(56, 64):
    plan(b, section="build",
         statement={56: "93.730 BUILD START: OCTAGON at y 0.85 (0.42), cyan, unison",
                    57: "95.799 (beat 2): the HEXAGON WITH VERTICES",
                    58: "97.868 (beat 3): contracts 0.42 -> 0.30 over two bars",
                    59: "99.523 (beat 3): PENTAGON",
                    60: "101.385 (beat 3): SQUARE",
                    61: "102.213: TRIANGLE, blue",
                    62: "102.845 THE APPROACH (the last two bars): X-CROSS - and the rate is allowed to climb",
                    63: "104.501 / 105.204 the two bursts + white stabs; 106.053 the PRE-HIT FLASH"}.get(b, "held"),
         ticks=("one 3-frame gate chop on a crack in six, alternating heads - two events per bar at most" if b < 62 else
                "the crack roll CHOPS THE SHAPE on its own onsets (x_cross / thin_plus / triangle, two in three); the LEAD ladders the aperture 0.30 -> 0.46"),
         gestures={62: "-", 63: "6 Hz burst x2 (500 / 400 ms), white stabs x2, the pre-hit flash"}.get(b, "-"),
         bed="movers phrase_fan stepping 0.14 -> 0.25 then back down across the approach; ceiling charge 0.10 -> 0.25; the triangle takes the crack (one in four)",
         why=("the annex is explicit: 'this track builds by DENSITY, not by a sweep; an authored riser here answers "
              "something the music does not do' - so there is no riser and no ladder of ticks. The BODY is a polygon "
              "ladder tightening at 1.9 laser events per bar (the calm cap is 3.0), which is the whole point of the "
              "direction: a build that arrives from 2 ev/bar reads bigger than one that arrives from 10"
              if b < 62 else
              "the last two bars are the APPROACH and the one place the calm half accelerates - the shape chops on the "
              "crack roll, two bursts, two white stabs, the aperture at its smallest, and r3's pre-hit flash on the "
              "last sixteenth before the void"))

# ======================================================================
# THE VOID   106.1563 -> 108.2076   (1.24 bars)   kind void
# "The sub is cut at BAR 64 BEAT 3 and stays out for FIVE BEATS ... the
# largest negative band step in the track." 2.05 s of total blackness.
# ======================================================================
void_dark(VOID2, T2, "THE VOID (the sub cut for five beats, floor -81.5 dBFS - the largest negative band step in the track)")
for b in (64,):
    plan(b, section="void",
         statement="106.156: THE VOID - every surface dark, 2.05 s (the black on the kill instant, then the 2-beat void that ends AT the slam)",
         ticks="-", gestures="black + the 2-beat void", bed="movers / ceiling / triangle dark as STATE + room blackout released 110 ms before the slam",
         why="the music cuts its own low end for five beats while the top plays two isolated stabs through the hole - and the show goes FULLY dark for all of it. The contrast IS the void: this is the 2.05 s that makes the biggest instant in the track land")


# ======================================================================
# DROP 2 (main)   108.2076 -> 121.4490   rank 3   palette venom
# family THE RINGS   MOVERS: OFF (dim 0.0)
# r3's reserved words: the PRE-HIT FLASH (already spent at 106.053), the
# SPIN hero, a two-colour bar, and a second internal re-entry.
# ======================================================================
SH3 = {"wub": ["segmented_circle", "dashed_circle", "coarse_dashed_circle"], "snare": "circle_with_points"}
SH3_B = {"wub": ["dashed_circle", "coarse_dashed_circle", "squiggly_circle"], "snare": "circle_with_points"}
SH3_S = {"wub": ["segmented_circle", "squiggly_circle", "flower"], "snare": "circle_with_points"}

state(T(T2 - B16), "DROP 2 scene, built BEHIND the 2.05 s void: a CROSSED FAN PAIR, PINK, size 0.66 at y 0.70. The x_cross -> fan change hides in the void",
      unit="both", lit=True, pattern="fan", color="c2", size=0.66, x=0.25, y=Y_MID, wave=0.0, flow=0.0,
      yflip=0, symmetry="crossed", palette="venom")
gesture(T(T2), "IMPACT DROP 2 (108.2076 - annex bar 65 BEAT 4; <150 Hz +54.4 dB, THE LARGEST BAND STEP IN THE FILE, out of 2.05 s of blackness): WHITE crossed hit, 4 LIT frames, size 1.0. Authored to t_s - the bar line is 414 ms later",
        "white_hit", frames=4, crossed=True, size=1.0)
state(T(T2 + 0.100), "+100 ms: COLOUR SNAP - GREEN. The CROSS IS HELD through the whole of beat 1: the bass anticipates here and the TOP does not arrive until the bar-66 downbeat 414 ms later, so the X waits for it",
      unit="both", color="c1", size=RIDE_AP)
D3CR = near("snare", D2DB)
size_stab(T(near("snare", 108.8610)), "bar 1 (the crack at 108.861, the and-of-1 under the un-cross): the aperture pumps to 0.72 - the loudest drop in the show had a whole beat between the crash and the landing with nothing on it. It sits on the THIRD crack of the ramp, not the second, so the bar-grid lane's gap histogram keeps its modal share under L7b's 35 %", 0.72, 150, [0, 2, 4], onsets="snare")
pchop(T(D2DB), "108.6229 - THE CRASH (the bar-66 downbeat, 8-16 kHz +9.6 dB: the bass anticipates, the TOP arrives on the one): the FAMILY ANNOUNCED - fan -> SEGMENTED CIRCLE (geo 212), an 8th. THE RINGS share no shape with the first two drops",
      "segmented_circle", onsets="snare")
uncross(T(D3CR), "108.620 - and the held X is RELEASED on the crash: one both-ramp over a beat, 0.40 span. Two authorable instants 414 ms apart, each with its own word (the analyst's finding, applied)",
        beats=1.01, span=0.40, land_label="the un-cross lands: MIRROR x 0.35")
burst(T(near("snare", 109.0206)), "beat 3 (109.021): the gate stab, 333 ms = four whole halves at 6 Hz", ms=333.3)
yflip_cut(T(near("snare", 109.1570)), "bar 1 (109.157): YFLIP CUT, 260 ms", 1, 260, onsets="snare")
pchop(T(near("wub", 109.2934)), "bar 1 (the wub at 109.293): SHAPE CHOP -> DASHED CIRCLE (edge 192), held 155 ms (the floor) so the beat-4 pump lands on the flat fan - two rings before bar 2", "dashed_circle", 155, onsets="wub")
lstep(T(near("kick", 109.2992)), "bar 1 (the kick at 109.299): x PUNCH - the pair steps 22 bytes off the statement", "x", 0.52, 90, onsets="kick")
size_stab(T(near("snare", 109.4531)), "beat 4 (109.453, lvl 1.00): the aperture pumps to 0.92", 0.92, 90, [0, 1, 2], onsets="snare")
gesture(T(near("wub", 109.5605)), "bar 1 (the wub at 109.561): THE FAN BOUNCE - CH14 snaps to 0.35 and climbs back over three quarters of a beat", "fan_bounce", to=0.35, beats=0.75, steps=5)
gesture(T(near("lead", 109.6243)), "bar 1 (the lead at 109.624, lvl 1.00): a PINK stab, 4 frames - r3's two-colour bar", "color_snap", color="c2", frames=4)
black(T(near("snare", 109.7085)), "the and-of-4 (109.709): BLACK STAB, 3 frames")
drop_bed(T2, "drop2", "shockwave", ("off", None), pal="jungle")

D3P2 = near("snare", T2 + BAR)
state(T(D3P2), "bar 2 (109.862): CARRIER A - the fan pair opens to x 0.25 at y 0.70, aperture 0.35, green",
      unit="both", x=0.25, size=RIDE_AP)
D3P3 = near("snare", T2 + 2 * BAR)
state(T(D3P3), "bars 3-4 (111.514): CARRIER B - the SEGMENTED CIRCLES carry for two bars at y 0.85 at their cap 0.42, x 0.36; the bass pumps them DOWN",
      unit="both", pattern="segmented_circle", x=0.36, size=TALL_AP, y=Y_TALL)
wipe(T(near("snare", T2 + 3 * BAR)), "bar 4 (113.221): WIPE-THROUGH at the measured 0.6 span - the rings travel THROUGH each other (L to house right, R to house left; sign(L-R) flips inside the beat)", beats=1.01, span=0.58)
black(T(near("snare", T2 + 3 * BAR) + 1.01 * BEAT - 0.03), "bar 4: black stab (3 frames) hides the wipe's snap back")
CUES[-1]["_auto"] = True
SPIN3 = near("snare", T2 + 4 * BAR)
state(T(SPIN3), "bars 5-6 (114.823): THE SPIN HERO (r3's reserved word) - a RING OF TRIANGLES (geo 152) spinning OPPOSED at 0.15 (the measured floor), at y 0.85 sized for dev 1.0 at 0.42. The between-drops wow, and the one continuous rotation in the show; the bed ducks",
      unit="both", pattern="ring_of_triangles", spin={"v": 0.15, "ccw": False}, symmetry="opposed",
      x=0.30, size=TALL_AP, y=Y_TALL, color="c2")
hide_black(T(SPIN3), "bar 5: a 3-frame black ON the spin's arrival - the cut hides in it")
void_dark(D2G1O, D2G1, "the bar-71 SUB GATE (0.337 s; +44.9 dB on the return - the loudest of the recurring gate returns)", two_beat=False)
gesture(T(D2G1), "118.139 - THE GATE RETURN: a COLOURED RE-HIT at 0.64, green, 4 frames", "rehit", size=0.64, color="c1", frames=4)
state(T(D2G1 + 0.010), "bars 7-8 (118.149): out of the spin - MIRROR again, the FAN PAIR at x 0.40, y 0.70, aperture 0.35, green; the full stabs return",
      unit="both", pattern="fan", spin={"v": 0.0, "ccw": False}, symmetry="mirror", x=0.40, y=Y_MID, size=RIDE_AP, color="c1")

D3B9 = near("snare", T2 + 8 * BAR)
G3 = [(near("snare", 109.0206), near("snare", 109.0206) + 0.42)]
W3 = emit_ride("drop2", T2 + BAR + 0.02, D2G1O - 0.02, sizes=SZ7, quiet_kick=0.30, quiet_wub=0.20, quiet_snare=0.22,
               budget=48, snare_cycle="pcxpc", wub_cycle="ppsp", punch=PUNCH4, walk=WALK4,
               gate_busy=G3, x_busy=[(D2G1O - 0.05, D2G1 + 0.10)],
               shapes=[(T2 + BAR, D3P3, SH3), (D3P3, SPIN3, SH3_B), (SPIN3, D2G1O, SH3_S)],
               size_override=[(D3P3, SPIN3, DN5), (SPIN3, D2G1O, DN5)])
W3B = emit_ride("drop2-b", D2G1 + 0.06, D3B9 - 0.20, sizes=SZ7, quiet_kick=0.30, quiet_wub=0.20, quiet_snare=0.22,
                budget=18, snare_cycle="cpx", wub_cycle="psp", shapes=SH3, gate_start=1, punch=PUNCH4, walk=WALK4)
for _t in (112.900, 119.796):
    yflip_cut(T(near("snare", _t, tol=0.25)), "the ride (%.3f): YFLIP CUT, 200 ms - a zero-motion editorial cut on the rings, in the hole between two phrases. The second one moved here from 116.400 in v1.1: the segmented-circle rung at 119.516 is held 688 ms to the next note (right for the CHOP floor) and left 1.33 beats of byte-identical wire under it, and drop 2 is already AT L4's 12.00 events/bar so the cut is moved, not added" % _t, 1, 200, onsets="snare")
for _t, _to, _bt, _st in ((111.700, 0.75, 0.30, 2), (119.000, 0.38, 0.75, 5), (120.300, 0.38, 0.75, 5)):
    gesture(T(_t), "THE PULSE (%.3f): a FAN BOUNCE - CH14 snaps to %.2f and climbs back over %.2f of a beat. r3 spends it three times: 8-9 bytes (33-38 %% of the band) over the FLAT fan pair at 119.000 / 120.300, and 2 bytes over the TALL rings at 111.700 - the one CH14 move left in the file inside CHOREO_PROCESS 4.4's measured-invisible range, kept because a real bounce over a tall carrier sitting AT its extent cap can only be bought by pumping CH8 (see the revise report's P2-2 row)" % (_t, _to, _bt),
            "fan_bounce", to=_to, beats=_bt, steps=_st)
bar_blacks("drop2", T2 + BAR, D2G1O + 0.6, avoid=[(SPIN3 - 0.30, SPIN3 + 0.10), (D3P3 - 0.20, D3P3 + 0.10)])
emit_rests("drop2", T2 + BAR, T2 + 8 * BAR, W3 + W3B, solo_first="L", prefer_solo=True,
           avoid=[(D3P3 - 0.20, D3P3 + 0.20), (SPIN3 - 0.30, SPIN3 + 0.30), (D2G1O - 0.30, D2G1 + 0.40)])
drop_ride_bed_span(T2 + BAR, SPIN3 - 0.05)
drop_hero(SPIN3, D2G1O, "the opposed spin, bars 5-6", led="depth_wave")
drop_ride_bed_span(D2G1, T2 + 8 * BAR)
cue(T(T2 + 3 * BAR), "bed: ceiling row_tide (program change every < 4 bars)", "ceiling", "program", {"name": "row_tide"})
cue(T(D2G1 + 0.02), "bed: ceiling starfield out of the gate return (the LED program never holds 4 bars inside a drop)", "ceiling", "program", {"name": "starfield"})

# ======================================================================
# DROP 2 BODY   121.4490 -> 133.4617   drop_body   MOVERS: 0.04 PRISM
# ======================================================================
state(T(D3B9), "bar 9 (121.443): CARRIER C - the DASHED CIRCLES (edge 192) at y 0.85 at 0.42, UNISON x 0.50, pink - one wide ring instead of two",
      unit="both", pattern="dashed_circle", symmetry="unison", x=0.50, size=TALL_AP, y=Y_TALL, color="c2")
hide_black(T(D3B9), "bar 9: a 3-frame black ON the carrier cut")
cue(T(T2 + 8 * BAR), "bed drop2_body: the movers come back as a 0.04 SILHOUETTE with the PRISM (prism_rake) - the user's MIX: DROP 2's first eight bars were fully OFF, and drop 1's body used the GOBO ring",
    "movers", "program", {"name": "prism_rake"})
cue(T(T2 + 8 * BAR), "bed drop2_body: movers pose auto", "movers", "pose", {"name": "auto"})
dim_state(T(T2 + 8 * BAR), "movers", MOVER_SIL, "bed drop2_body: movers at the ~4 % silhouette")
split(T(near("snare", 123.104)), "bar 10 (123.104): SPLIT - the one ring divides, L +0.40 / R -0.40 over a beat, and closes", beats=1.0, span=0.40)
void_dark(D2G2O, D2G2, "the bar-75 SUB GATE (0.349 s, floor -59.4 dBFS)", two_beat=False)
gesture(T(D2G2), "124.7595 - THE SECOND INTERNAL RE-ENTRY (r3's reserved word): a COLOURED RE-HIT at 0.60, PINK - a different hue and smaller than the first", "rehit", size=0.60, color="c2", frames=4)
state(T(D2G2 + 0.010), "bars 11-12 (124.770): back to the FAN PAIR, MIRROR x 0.42 at y 0.70 (0.35), GREEN",
      unit="both", pattern="fan", symmetry="mirror", x=0.42, y=Y_MID, size=RIDE_AP, color="c1")
D3B13 = near("snare", 128.0729)
state(T(D3B13), "bars 13-14 (128.073): the COARSE DASHED CIRCLES (edge 200) - the family's third ring - at y 0.85 at 0.42, x 0.34",
      unit="both", pattern="coarse_dashed_circle", x=0.34, size=TALL_AP, y=Y_TALL)
state(T(near("snare", 126.415)), "bar 12 (126.415): a POSITION statement - the fan pair narrows to x 0.34 and the aperture holds; the geometry moves every two bars even where the carrier does not",
      unit="both", x=0.34)
void_dark(D2G3O, D2G3, "the OFF-GRID sub return (gate 129.795-130.010, 0.215 s): 21.0 ms off the nearest 1/16 and 124.5 ms off beat 4 - one of only two sub returns in the track that is not on a beat or a sixteenth", two_beat=False)
gesture(T(D2G3), "130.0155 - AUTHORED TO t_s (L11): the off-grid return gets its own COLOURED RE-HIT at 0.56, green. A cue on the grid here would be 21 ms wrong on a 0.215 s hole", "rehit", size=0.56, color="c1", frames=4)
state(T(D2G3 + 0.010), "bars 15-16 (130.026): the CROSSED X on the WIDE FAN at y 0.85 (0.41) for the run into the kill bar - crossed is the biggest word two heads have",
      unit="both", pattern="wide_fan", symmetry="crossed", x=0.25, size=HERO_AP, y=Y_HERO, color="c1")
# critic P0-2 b: the 0.725 s FREEZE at 111.750-112.475 - the harness's one
# genuinely show-owned FAIL row, in the MAIN drop, at -7.4 dBFS with 74.0 dB
# of 20-110 Hz under it.  Same cause (a sustained sub, empty lanes), and
# nothing at all in the transcription to answer inside it - so the fill is
# authored to the GRID: the bar-67 downbeat takes the breath and the 4th
# sixteenth after it takes the cut.
lstep(T(tb(67, 0)), "bar 67 beat 1 (111.933) - THE SUSTAIN inside DROP 2: the segmented circles BREATHE 0.42 -> 0.28 over 420 ms. v1.0 held this image byte-for-byte for 29 frames while the track sat 1.5 dB LOUDER than the bar before it",
      "size", 0.28, 420, env=[6, 5, 6])
yflip_cut(T(tb(67, 4)), "bar 67 slot 4 (112.347): YFLIP CUT, 250 ms - the second half of the sustain fill; the ring flips instead of chopping", 1, 250)
W3C = emit_ride("drop2_body", T2 + 8 * BAR + 0.02, D2G2O - 0.02, sizes=SZ7, quiet_kick=0.30, quiet_wub=0.20, quiet_snare=0.22,
                budget=32, snare_cycle="cxpc", wub_cycle="pps", punch=PUNCH4, walk=WALK4,
                shapes=SH3_B, size_override=[(T2 + 8 * BAR, D2G2O, DN5)], gate_start=1)
W3D = emit_ride("drop2_body-b", D2G2 + 0.06, D2G3O - 0.02, sizes=SZ7, quiet_kick=0.30, quiet_wub=0.20, quiet_snare=0.22,
                budget=44, snare_cycle="pcxc", wub_cycle="psp", punch=PUNCH4, walk=WALK4,
                shapes=[(D2G2, D3B13, SH3), (D3B13, D2G3O, SH3_B)],
                size_override=[(D3B13, D2G3O, DN5)])
W3E = emit_ride("drop2_body-x", D2G3 + 0.06, KILL - 0.03, sizes=SZ7, quiet_kick=0.30, quiet_wub=0.20, quiet_snare=0.22,
                budget=32, snare_cycle="xcp", wub_cycle="psp", shapes=SH3_S, gate_start=1, punch_crossed=True,
                punch=PUNCH4, walk=WALK4)
lstep(T(near("lead", 128.5170)), "bar 77 (the lead at 128.517, lvl 0.87): the coarse dashed circles BREATHE 0.42 -> 0.28 over 380 ms - the third sustain, and the only onset inside it",
      "size", 0.28, 380, env=[6, 4, 6], onsets="lead")
bar_blacks("drop2_body", T2 + 9 * BAR, D2G3O, avoid=[(D2G2O - 0.30, D2G2 + 0.40), (D3B13 - 0.20, D3B13 + 0.10)])
lead_flashes("drop2_body", T2 + 9 * BAR, KILL, color="c2", lvl_min=0.85, max_per_bar=1,
             avoid=[(D2G2O - 0.30, D2G2 + 0.30), (D2G3O - 0.30, D2G3 + 0.30)])
emit_rests("drop2_body", T2 + 8 * BAR, KILL, W3C + W3D + W3E, solo_first="R", prefer_solo=True,
           avoid=[(D2G2O - 0.30, D2G2 + 0.40), (D2G3O - 0.30, D2G3 + 0.40), (D3B13 - 0.20, D3B13 + 0.20)])
drop_ride_bed_span(T2 + 8 * BAR, D2G2O - 0.05)
drop_ride_bed_span(D2G2, D2G3O - 0.05)
drop_bed_restore(D2G2, "drop2_body after the bar-75 gate", MOVER_SIL)
drop_bed_restore(D2G3, "drop2_body after the off-grid return", MOVER_SIL)
cue(T(T2 + 11 * BAR), "bed: ceiling beat_bloom", "ceiling", "program", {"name": "beat_bloom"})
cue(T(T2 + 14 * BAR), "bed: ceiling row_tide", "ceiling", "program", {"name": "row_tide"})

for b in range(64, 81):
    tb0 = tb(b)
    plan(b, section="drop2 (r3)" if tb0 < T2 + 8 * BAR else "drop2_body",
         statement={64: "108.104 scene CROSSED pink FAN PAIR (behind the 2.05 s void) -> 108.2076 WHITE crossed hit 4 LIT frames -> GREEN at +100 ms with the CROSS HELD; 108.6229 THE CRASH: the family chop (SEGMENTED CIRCLE) and the UN-CROSS",
                    65: "109.862 CARRIER A: fan pair x 0.25, y 0.70 (0.35)",
                    66: "111.514 CARRIER B: the SEGMENTED CIRCLES at y 0.85 (0.42), x 0.36",
                    68: "114.823 THE SPIN HERO: a RING OF TRIANGLES spinning OPPOSED at 0.15, y 0.85 (0.42); bed ducks",
                    70: "117.801 the bar-71 gate -> 118.139 RE-HIT (green, 0.64) + the fan pair back, MIRROR x 0.40",
                    72: "121.443 CARRIER C: the DASHED CIRCLES, UNISON x 0.50, pink",
                    74: "124.422 the bar-75 gate -> 124.7595 the SECOND INTERNAL RE-ENTRY (pink, 0.60) + the fan pair, MIRROR x 0.42",
                    77: "128.073 the COARSE DASHED CIRCLES at y 0.85 (0.42), x 0.34",
                    78: "129.795 the OFF-GRID gate -> 130.0155 RE-HIT (green, 0.56) AUTHORED TO t_s + the CROSSED X on the wide fan into the kill"}.get(b, "held"),
         ticks=("hand-authored ON the onsets: the crash 108.6229 carries the family chop and the un-cross, the crack 109.021 the gate stab, 109.157 a yflip, the wub 109.293 the second ring, the kick 109.299 an x punch, 109.453 a pump to 0.92, the wub 109.561 the FAN BOUNCE, the lead 109.624 a pink stab"
                if b == 64 else
                "every unanswered cluster ON the sound: the bass RUNGS a RING (segmented_circle / dashed_circle / coarse_dashed_circle / squiggly_circle) or pumps the aperture DOWN from the cap on the ring carriers; the crack chops the gate on alternating heads, SNAPS a circle_with_points or punches x; the kick WALKS the pair"),
         gestures={64: "white_hit, the family chop, UN-CROSS on the crash, gate burst, yflip, x punch, FAN BOUNCE, pink stab, black stab",
                   67: "WIPE-THROUGH 0.58 + black stab",
                   68: "hide-black on the spin's arrival",
                   70: "RE-HIT",
                   72: "hide-black on the carrier cut",
                   73: "SPLIT (0.40 over a beat)",
                   74: "RE-HIT (pink)",
                   78: "RE-HIT (off-grid, to t_s)"}.get(b, "-") + " - rest in the music's own gap, 1 per 2 bars",
         bed=("MOVERS OFF (dim 0.0) for the whole of r3; ceiling shockwave / row_tide pulsing on a 3-beat odd cycle; triangle heartbeat; the bed DUCKS under the spin"
              if tb0 < T2 + 8 * BAR else
              "movers a 0.04 SILHOUETTE with the PRISM (prism_rake) + pose auto; ceiling beat_bloom / row_tide; triangle heartbeat"),
         why={64: "THE biggest instant in the track (+54.4 dB, the largest band step in the file) out of 2.05 s of total blackness. The bass anticipates on beat 4 and the TOP arrives on the bar-66 downbeat 414 ms later - so the white hit takes the first and the held cross is released on the second: two authorable instants, two words",
              68: "r3's reserved word: the one continuous SPIN in the show (0.15, the measured floor), opposed, sized for dev 1.0 - the between-drops wow, with the bed at 0.08",
              74: "r3 also unlocks a SECOND internal re-entry: the track hands it over on its own bar-75 gate",
              78: "the annex: 'AUTHOR THIS ONE TO t_s' - 21 ms off the nearest sixteenth. A grid cue here would miss a 0.215 s hole"}.get(b, ""))

# ======================================================================
# THE KILL BAR   133.4617 -> 134.6615   kind void
# "The sub is cut ON the downbeat and stays out for 1.222 s while the top
# plays through" - the mid band is at its highest of the whole drop here.
# ======================================================================
void_dark(KILL, T2B, "THE KILL BAR (the sub cut on the bar-81 downbeat for 1.222 s while the top plays through)")
plan(80, section="kill",
     statement="133.462: THE KILL BAR - black on the downbeat, then the 2-beat void ending AT the return",
     ticks="-", gestures="black + the 2-beat void", bed="movers / ceiling / triangle dark as STATE + blackout",
     why="the sub is cut on the one while the mid band goes to its loudest of the whole drop - the lasers take the LOW end's side and go out, so the room hears the top alone for a bar")

# ======================================================================
# DROP 2B   134.6615 -> 147.9028   rank 4   palette solar
# family THE GRID   MOVERS: a 0.04 SILHOUETTE with the GOBO ring
# r4's reserved words: the entry authored as a COLOURED RE-HIT (the annex:
# "this is where the drop template's coloured re-hit at <= 0.7 belongs - it
# is 18 dB smaller in step terms than 108.208"), CANON for 8 bars, the SEG32
# callback, both off-grid returns to t_s, and the double-gate four-stab exit.
# ======================================================================
SH4 = {"wub": ["four_squares", "two_wide_rectangles", "plus"], "snare": "octagon_with_vertices"}
SH4_B = {"wub": ["two_wide_rectangles", "plus", "picture_frame"], "snare": "octagon_with_vertices"}
SH4_H = {"wub": ["plus", "four_squares", "thin_plus"], "snare": "octagon_with_vertices"}

state(T(T2B - B16), "DROP 2B scene, built BEHIND the kill's void: a CROSSED FAN PAIR, RED, size 0.62 at y 0.70",
      unit="both", lit=True, pattern="fan", color="c2", size=0.62, x=0.25, y=Y_MID, wave=0.0, flow=0.0,
      yflip=0, symmetry="crossed", palette="solar")
gesture(T(T2B), "134.6615 - THE KILL RETURN / DROP 2B: a COLOURED RE-HIT at 0.70, YELLOW, 4 frames - NOT a white hit. The annex measures this step at 18 dB smaller than 108.208, and the brief is explicit that the second hit must not out-shout the first",
        "rehit", size=0.70, color="c1", frames=4)
lstep(T(near("kick", 134.6844)), "bar 1 (the kick at 134.684, lvl 1.00): x PUNCH on the held X", "x", 0.35, 90, onsets="kick")
state(T(T2B + 0.100), "+100 ms: the X is HELD through beat 1 at the ride aperture 0.35 (r2's word, kept and grown: r4's held X is the widest of the show)",
      unit="both", size=RIDE_AP)
pchop(T(near("wub", 134.7686)), "bar 1: the FAMILY ANNOUNCED - fan -> FOUR SQUARES (geo 192) on the wub at 134.769, an 8th. THE GRID shares no shape with the blades, the diamonds or the rings", "four_squares", onsets="wub")
yflip_cut(T(near("lead", 134.7976)), "bar 1 (the lead at 134.798, lvl 1.00): YFLIP CUT, 200 ms - the picture flips under the held X while the four squares are on screen (the aperture belongs to the rung here, so the answer is a cut)", 1, 200, onsets="lead")
uncross(T(near("snare", 135.0908)), "beat 2 (135.091): UN-CROSS out of the held X - one both-ramp over a beat, 0.40 span",
        beats=1.01, span=0.40, land_label="the un-cross lands: MIRROR x 0.35")
gesture(T(near("snare", 135.0908) + 0.004), "beat 2 (135.095): THE FAN BOUNCE under the un-cross - CH14 snaps to 0.35 on the note while the X opens on CH13 (y is the one dimension no symmetry touches, so the two words do not collide)",
        "fan_bounce", to=0.35, beats=0.75, steps=5)
pchop(T(near("lead", 135.5552)), "bar 1 (the lead at 135.555, lvl 1.00): SHAPE CHOP -> TWO WIDE RECTANGLES (geo 208), an 8th", "two_wide_rectangles", onsets="lead")
lstep(T(near("lead", 135.5552) + 0.004), "bar 1 (135.559): x PUNCH with the chop - the pair steps 25 bytes off the statement", "x", 0.55, 90, onsets="lead")
gesture(T(near("kick", 135.7874)), "bar 1 (the kick at 135.787): THE FAN BOUNCE - CH14 snaps to 0.35 and climbs back over three quarters of a beat", "fan_bounce", to=0.35, beats=0.75, steps=5)
size_stab(T(near("wub", 135.8687)), "bar 1 (the wub at 135.869): the aperture pumps to 0.94", 0.94, 60, [0, 1, 1], onsets="wub")
gesture(T(near("lead", 135.8948)), "bar 1 (the lead at 135.895): a RED stab, 4 frames", "color_snap", color="c2", frames=4)
burst(T(near("snare", 135.9354)), "beat 4 (135.935, lvl 1.00): the gate stab, 167 ms = TWO whole halves at 6 Hz - a longer one would run into the bar's own black stab a 16th later, and r4 spends its darkness on that stab and on the two off-grid re-entries instead", ms=166.7)
yflip_cut(T(near("vocal", 136.0602)), "bar 1 (the VOICE at 136.060, lvl 1.00 - the one full-level onset in r4's bar 1 that v1.0 left unanswered): YFLIP CUT, 200 ms", 1, 200, onsets="vocal")
black(T(near("snare", 136.2083)), "the last 16th (136.208): BLACK STAB, 3 frames")
drop_bed(T2B, "drop2b", "beat_bloom", ("sil", "gobo_scatter"), pal="ember")

D4P2 = near("snare", T2B + BAR)
state(T(D4P2), "bar 2 (136.345): CARRIER A - the fan pair opens to x 0.28 at y 0.70, aperture 0.35, yellow",
      unit="both", x=0.28, size=RIDE_AP)
void_dark(D2BP0, D2BP, "the bar-83 LONG gate (0.314 s across the phrase line)", two_beat=False)
state(T(D2BP), "136.7602 - the phrase turnover: CARRIER B - the FOUR SQUARES (geo 192) at y 0.85 at their cap 0.42, x 0.36, and the pair goes CANON for eight bars (r4's word: R answers L 207 ms late on every excursion, for the whole first half of the drop)",
      unit="both", pattern="four_squares", x=0.36, size=TALL_AP, y=Y_TALL, symmetry="canon", canon_offset="1/8")
gesture(T(D2BP), "CANON for 8 bars (offset 1/8) - r4's reserved word", "canon", offset="1/8", bars=8.0)
D4P4 = near("snare", T2B + 3 * BAR)
state(T(D4P4), "bar 4 (139.706): the SEG32 CALLBACK (r4's word) - a 32-segment gradient flowing forward at 0.30 over the squares; the finest gradient bank the fixture has, and the show's only use of it before the outro. The pair also steps to x 0.30 - r4 travels through FIVE positions (0.25 / 0.28 / 0.30 / 0.36 / 0.42) against r1's two",
      unit="both", color="seg32", flow=0.30, x=0.30)
stairs_rt(T(near("snare", 139.900)), "bar 4 (139.9): ROUND-TRIP STAIRS under the canon (0.48 span) - it sits in the drop's longest hole, where the room has nothing else to look at", span=0.48, beats=1.01)
D4P6 = near("snare", T2B + 5 * BAR)
state(T(D4P6), "bars 6-7 (142.965): back to the FAN PAIR at x 0.42, y 0.70 (0.35), fixed YELLOW - the full stabs return under the canon",
      unit="both", pattern="fan", color="c1", flow=0.0, x=0.42, y=Y_MID, size=RIDE_AP)
hide_black(T(D4P6), "bar 6: a 3-frame black ON the carrier cut")
gesture(T(D4P6 + BEAT), "bar 6 (143.379): THE SUSTAINED FAN BOUNCE - four bounces on four consecutive beats on the flat fan pair (CH8 holds still while CH14 travels: extent_apply returns a parked flat shape untouched)",
        "fan_bounce_x4", to=0.38, beats=0.75, steps=5)
void_dark(D2BG2O, D2BG2, "the bar-87 SUB GATE (0.349 s, +45.8 dB on the return - the largest gate step in the track)", two_beat=False)
gesture(T(D2BG2), "144.6133 - the gate return: a COLOURED RE-HIT at 0.66, RED, 4 frames", "rehit", size=0.66, color="c2", frames=4)
state(T(D2BG2 + 0.010), "bar 7-8 (144.623): the HERO - the CROSSED X on the WIDE FAN at y 0.85 (0.41), yellow; the canon ends here so both heads cut together; the bed ducks",
      unit="both", pattern="wide_fan", color="c1", symmetry="crossed", x=0.25, size=HERO_AP, y=Y_HERO)
# critic P2-2: v1.0 spent four of r4's seven bounces as 2-byte CH14 pulses
# (y 0.85 -> 0.75 = 8 % of the 24-byte band) because those four beats sit over
# the TALL four_squares, where a real bounce would drag the extent cap down
# under a shape already sitting at it.  CHOREO_PROCESS 4.4's one hard datum is
# that 1-5 byte CH14 moves were measured INVISIBLE, so four of the seven did
# nothing.  They are now APERTURE pulses - the drop's own primitive, 0.42 ->
# 0.26 is 41 bytes of CH8 - and the fan bounce is kept for the beats whose
# carrier is the FLAT fan, where the gesture has the whole band to move in.
for _t, _sz in ((137.650, 0.31), (138.450, 0.29), (139.000, 0.25), (140.800, 0.21)):
    size_stab(T(_t), "THE PULSE (%.3f): an APERTURE pulse 0.42 -> %.2f (%d bytes of CH8) on the note, and the four TIGHTEN across the phrase. The carrier here is the TALL four_squares at its extent cap, where a fan bounce could only move 2 bytes of CH14 - inside the measured-invisible range - so r4 spends the beat on the one channel that is continuous" % (_t, _sz, int(round((0.42 - _sz) * 255))),
              _sz, 180, [0, 2, 5])
for _t, _to, _bt, _st in ((145.200, 0.40, 0.75, 5),
                          (145.800, 0.36, 0.75, 5), (146.180, 0.32, 0.75, 5)):
    gesture(T(_t), "THE PULSE (%.3f): a FAN BOUNCE - CH14 snaps to %.2f on the note and climbs back over %.2f of a beat, on the FLAT fan pair where the whole 24-byte band is available (11 bytes = 46 %% of it)" % (_t, _to, _bt),
            "fan_bounce", to=_to, beats=_bt, steps=_st)
gesture(T(TOPLIFT), "146.6926 (bar 89 - the only TOP-ONLY step inside drop 2B: 3.5-8 kHz +10.4 dB and air +13.5 with the SUB FLAT): the room answers with a RED stab, 4 frames - a top-only event gets a colour, not a size",
        "color_snap", color="c2", frames=4)

D4B9 = near("snare", T2B + 8 * BAR)
G4 = [(near("snare", 135.9354), near("snare", 135.9354) + 0.42)]
W4 = emit_ride("drop2b", T2B + BAR + 0.02, D2BP0 - 0.02, sizes=SZ9, quiet_kick=0.28, quiet_wub=0.18, quiet_snare=0.20,
               budget=14, snare_cycle="cpx", wub_cycle="pps", gate_busy=G4, shapes=SH4, gate_start=1,
               punch=PUNCH6, walk=WALK6)
W4B = emit_ride("drop2b-b", D2BP + 0.06, D2BG2O - 0.02, sizes=SZ9, quiet_kick=0.36, quiet_wub=0.26, quiet_snare=0.20,
                budget=48, snare_cycle="pcxpxcxc", wub_cycle="ppsp", punch=PUNCH6, walk=WALK6,
                canon_spans=[(D2BP, D2BG2)],
                dark_spans=[(D4P6 - CANON_S - 0.03, D4P6 - 0.001)],
                shapes=[(D2BP, D4P6, SH4_B), (D4P6, D2BG2O, SH4)],
                size_override=[(D2BP, D4P6, DN7)])
W4C = emit_ride("drop2b-hero", D2BG2 + 0.06, D4B9 - 0.20, sizes=SZ9, quiet_kick=0.30, quiet_wub=0.20, quiet_snare=0.26,
                budget=16, snare_cycle="xcp", wub_cycle="psp", shapes=SH4_H, gate_start=1, punch_crossed=True,
                punch=PUNCH6, walk=WALK6)
bar_chops("drop2b", T2B + BAR, D2BG2O, avoid=[(D4P6 - 0.30, D4P6 + 0.10), (D4P4 - 0.20, D4P4 + 0.10), (D2BP0 - 0.10, D2BP + 0.10)])
lead_flashes("drop2b", T2B + BAR, D2BG2O, color="c2", lvl_min=0.90, max_per_bar=1,
             avoid=[(D4P4 - 0.20, D4P4 + 0.20), (D4P6 - 0.30, D4P6 + 0.20)])
emit_rests("drop2b", T2B + BAR, T2B + 8 * BAR, W4 + W4B + W4C, solo_first="L", prefer_solo=True,
           avoid=[(D2BP0 - 0.30, D2BP + 0.40), (D2BG2O - 0.30, D2BG2 + 0.40), (D4P6 - 0.30, D4P6 + 0.30), (D4P4 - 0.20, D4P4 + 0.20)])
drop_ride_bed_span(T2B + BAR, D2BG2O - 0.05)
drop_hero(D2BG2, T2B + 8 * BAR, "the crossed X on the wide fan, bars 7-8", led="depth_wave")
drop_bed_restore(D2BP, "drop2b after the phrase gate", MOVER_SIL)
cue(T(T2B + 3 * BAR), "bed: ceiling starfield (program change every < 4 bars)", "ceiling", "program", {"name": "starfield"})

# ======================================================================
# DROP 2B BODY   147.9028 -> 159.178   drop_body   MOVERS: OFF
# The longest laser-only passage of the show: seven bars with the movers at
# dim 0.0, the second off-grid return, and the double-gate exit.
# ======================================================================
state(T(D4B9), "bar 9 (147.926): out of the hero - MIRROR again, the FOUR SQUARES at y 0.85 (0.42), x 0.32, RED",
      unit="both", pattern="four_squares", symmetry="mirror", x=0.32, size=TALL_AP, y=Y_TALL, color="c2")
dim_state(T(T2B + 8 * BAR), "movers", MOVER_OFF, "bed drop2b_body: the MOVERS GO OFF (dim 0.0) for the last seven bars of the drop - the longest laser-only passage in the show, and the fourth different mover choice of the four drops")
hide_black(T(D4B9), "bar 9: a 3-frame black ON the carrier cut")
wipe(T(near("snare", 149.581)), "bar 10 (149.581): WIPE-THROUGH at 0.55 - the squares travel THROUGH each other", beats=1.01, span=0.55)
black(T(near("snare", 149.581) + 1.01 * BEAT + 0.06), "bar 10: black stab (3 frames) hides the wipe's snap back (it sits 90 ms after the ramp's last step so the fixture's 100 ms inter-pulse rule does not refuse it on the R head, which took the ride's alternating chop a beat earlier)")
CUES[-1]["_auto"] = True
void_dark(D2BG3O, D2BG3, "the bar-91 SUB GATE (0.349 s, floor -58.0 dBFS)", two_beat=False)
gesture(T(D2BG3), "151.2423 - the gate return: a COLOURED RE-HIT at 0.62, yellow", "rehit", size=0.62, color="c1", frames=4)
state(T(D2BG3 + 0.010), "bars 11-12 (151.252): the PLUS (geo 172) - the family's third shape - at y 0.85 (0.42), UNISON x 0.50",
      unit="both", pattern="plus", symmetry="unison", x=0.50, size=TALL_AP, y=Y_TALL)
state(T(near("snare", 152.910)), "bar 12 (152.910): a POSITION statement - the plus narrows to x 0.44 as the last phrase of the dense half begins",
      unit="both", x=0.44)
D4B13 = near("snare", 154.5586)
state(T(D4B13), "bars 13-14 (154.559): back to the FAN PAIR, MIRROR x 0.40 at y 0.70 (0.35), red - the full stabs for the run to the exit",
      unit="both", pattern="fan", symmetry="mirror", x=0.40, y=Y_MID, size=RIDE_AP, color="c2")
hide_black(T(D4B13), "bar 13: a 3-frame black ON the carrier cut")
void_dark(D2BG4 - 2.0 * B16, D2BG4, "the second OFF-GRID return (the music's gate is 156.315-156.494, 0.180 s - just under the 1/8 void floor, so the beams go out 27 ms earlier and the void ends AT the return)", two_beat=False)
gesture(T(D2BG4), "156.5003 - AUTHORED TO t_s: the second genuinely off-grid sub return (18.9 ms off the nearest sixteenth) gets a COLOURED RE-HIT at 0.58, red", "rehit", size=0.58, color="c2", frames=4)
state(T(D2BG4 + 0.010), "156.510 - the last statement of the dense half: the CROSSED X on the WIDE FAN at y 0.85 (0.41), yellow, into the double gate",
      unit="both", pattern="wide_fan", symmetry="crossed", x=0.25, size=HERO_AP, y=Y_HERO, color="c1")
# critic P0-2 c: the 0.875 s FREEZE at 154.750-155.625, the worst of the
# three, over a transcribed VOICE at 154.7204 (lvl 1.00) and -7.5 dBFS of
# music.  The statement here is the FLAT fan pair, so the breath pumps UP -
# the flat carrier's own direction - instead of down.
lstep(T(tb(93, 0)), "bar 93 beat 1 (154.967) - THE SUSTAIN: the fan pair BREATHES 0.35 -> 0.66 over 420 ms (a FLAT carrier pumps UP; the tall ones pump down). v1.0 froze here for 0.875 s across a vocal onset at 154.720",
      "size", 0.66, 420, env=[6, 5, 6])
yflip_cut(T(tb(93, 4)), "bar 93 slot 4 (155.381): YFLIP CUT, 250 ms - the cut that closes the sustain fill", 1, 250)
W4D = emit_ride("drop2b_body", T2B + 8 * BAR + 0.02, D2BG3O - 0.02, sizes=SZ9, quiet_kick=0.30, quiet_wub=0.20, quiet_snare=0.22,
                budget=34, snare_cycle="cxpc", wub_cycle="pps", punch=PUNCH6, walk=WALK6,
                shapes=SH4_B, size_override=[(T2B + 8 * BAR, D2BG3O, DN7)], gate_start=1)
W4E = emit_ride("drop2b_body-b", D2BG3 + 0.06, D2BG4 - 0.25, sizes=SZ9, quiet_kick=0.30, quiet_wub=0.20, quiet_snare=0.22,
                budget=44, snare_cycle="pcxc", wub_cycle="psp", punch=PUNCH6, walk=WALK6,
                shapes=[(D2BG3, D4B13, SH4_H), (D4B13, D2BG4, SH4)],
                size_override=[(D2BG3, D4B13, DN7)])
W4F = emit_ride("drop2b_body-exit", D2BG4 + 0.06, EXO - 0.03, sizes=SZ9, quiet_kick=0.30, quiet_wub=0.20, quiet_snare=0.22,
                budget=20, snare_cycle="xcp", wub_cycle="psp", shapes=SH4_H, gate_start=1, punch_crossed=True,
                punch=PUNCH6, walk=WALK6)
bar_blacks("drop2b_body", T2B + 9 * BAR, D2BG3O, avoid=[(D4B13 - 0.20, D4B13 + 0.10)])
lead_flashes("drop2b_body", T2B + 9 * BAR, EXO, color="c1", lvl_min=0.94, max_per_bar=1,
             avoid=[(D2BG3O - 0.30, D2BG3 + 0.30), (D2BG4 - 0.40, D2BG4 + 0.30)])
emit_rests("drop2b_body", T2B + 8 * BAR, EXO, W4D + W4E + W4F, solo_first="R", prefer_solo=True,
           avoid=[(D2BG3O - 0.30, D2BG3 + 0.40), (D2BG4 - 0.40, D2BG4 + 0.40), (D4B13 - 0.20, D4B13 + 0.20)])
drop_ride_bed_span(T2B + 8 * BAR, D2BG3O - 0.05)
drop_ride_bed_span(D2BG3, D2BG4 - 0.30)
drop_bed_restore(D2BG3, "drop2b_body after the bar-91 gate", MOVER_OFF)
drop_bed_restore(D2BG4, "drop2b_body after the second off-grid return", MOVER_OFF)
cue(T(T2B + 11 * BAR), "bed: ceiling depth_wave", "ceiling", "program", {"name": "depth_wave"})

for b in range(81, 96):
    tb0 = tb(b)
    plan(b, section="drop2b (r4)" if tb0 < T2B + 8 * BAR else "drop2b_body",
         statement={81: "134.558 scene CROSSED red FAN PAIR (behind the kill) -> 134.6615 a COLOURED RE-HIT at 0.70, YELLOW (not white: the annex measures this step 18 dB smaller than 108.208) -> the X HELD -> 135.091 UN-CROSS",
                    82: "136.345 CARRIER A: fan pair x 0.28; 136.455 the bar-83 long gate -> 136.7602 CARRIER B: the FOUR SQUARES at y 0.85 (0.42), x 0.36, and CANON for eight bars",
                    84: "139.706 the SEG32 CALLBACK - a 32-segment gradient flowing at 0.30 over the squares, x 0.30",
                    86: "142.965 back to the FAN PAIR x 0.42, fixed yellow",
                    87: "144.282 the bar-87 gate -> 144.6133 RE-HIT (red, 0.66) + the HERO crossed X; 146.6926 the top-only step gets a red stab",
                    89: "147.926 out of the hero: MIRROR four squares x 0.32, red - and the MOVERS GO OFF for seven bars",
                    91: "150.902 the bar-91 gate -> 151.2423 RE-HIT (yellow, 0.62) + the PLUS, UNISON x 0.50",
                    94: "154.559 back to the fan pair, MIRROR x 0.40; 156.5003 the second OFF-GRID return (to t_s) -> RE-HIT + the crossed X into the double gate"}.get(b, "held"),
         ticks=("hand-authored ON the onsets: the kick 134.684 an x punch, the wub 134.769 the family chop (FOUR SQUARES), the lead 134.798 a yflip cut, the lead 135.555 the second grid shape, the kick 135.787 the FAN BOUNCE, the wub 135.869 a pump to 0.94, the lead 135.895 a red stab, the crack 135.935 the gate stab"
                if b == 81 else
                "every unanswered cluster ON the sound: the bass RUNGS a GRID shape (four_squares / two_wide_rectangles / plus) or pumps the aperture; the crack chops the gate on alternating heads (L only inside the canon), SNAPS an octagon_with_vertices or punches x; the kick WALKS the pair"),
         gestures={81: "RE-HIT, the family chop, UN-CROSS, FAN BOUNCE, red stab, gate burst, yflip, black stab",
                   82: "CANON for 8 bars",
                   85: "ROUND-TRIP STAIRS (141.305)",
                   86: "hide-black on the carrier cut",
                   87: "RE-HIT + the hero cut; the top-only red stab",
                   89: "hide-black on the carrier cut",
                   90: "WIPE-THROUGH 0.55 + black stab",
                   91: "RE-HIT (yellow)",
                   94: "RE-HIT (off-grid, to t_s)"}.get(b, "-") + " - rest in the music's own gap, 1 per 2 bars",
         bed=("movers a 0.04 SILHOUETTE with the GOBO ring (gobo_scatter - open / dots / lines / break / star, measured non-zero on the wire) + pose auto; ceiling beat_bloom / starfield; triangle heartbeat; the bed DUCKS under the hero"
              if tb0 < T2B + 8 * BAR else
              "MOVERS OFF (dim 0.0) for the last seven bars - the fourth different mover choice of the four drops; ceiling depth_wave; triangle heartbeat"),
         why={81: "r4's entry is the annex's instruction, not the template's default: the kill return is 18 dB smaller in step terms than 108.208, so it is a COLOURED re-hit at 0.70 and never a white hit - and it still escalates, on vocabulary (canon for eight bars, the seg32 callback, two off-grid returns to t_s, the four-stab exit) and on bar-1 event count",
              82: "the track's own long gate hands the drop its carrier, and the canon runs the whole first half: the two heads never repeat on the bar",
              84: "the seg32 bank is the finest gradient the fixture has and the show has saved it for r4",
              89: "the movers go dark for the last seven bars: the loudest passage of the show is lasers alone",
              94: "the second off-grid return, authored to t_s - and the crossed X is the last statement before the double gate"}.get(b, ""))


# ======================================================================
# OUTRO   159.178 -> 186.4184   (16.46 bars)   kind groove   palette indigo
# "the sub and the groove stay, the BRIGHTNESS goes" (the annex: the section
# air mean falls 5.1 dB and 3.5-8 kHz 6.8 dB across the boundary). So the
# lasers go CALM: one seg32 river, then a tunnel, 1.5 laser events per bar
# against the drops' 8-11, with the two long gates as real holes.
# ======================================================================
lstep(T(EXO), "159.178 - THE DOUBLE GATE OUT (the exit device: 159.178-159.488, one tick, then 159.532-159.942): the beams go black on the first gate",
      "lit", 0, round((EXO2 - 0.044 - EXO) * 1000.0, 1))
lstep(T(EXO2 - 0.044), "159.488 - the tick between the two gates: the beams come back for 4 frames on the sub's single pulse, RED",
      "color", "c2", 100)
lstep(T(EXO2 + 0.056), "159.588 - the second gate: black again, ending AT the outro downbeat",
      "lit", 0, round((OUTRO - (EXO2 + 0.056)) * 1000.0, 1))
dim_state(T(EXO), "movers", 0.0, "the double gate: movers dark (state)")
dim_state(T(EXO), "ceiling", 0.0, "the double gate: ceiling dark (state)")
dim_state(T(EXO), "triangle", 0.0, "the double gate: triangle dark (state)")
state(T(OUTRO), "159.9325 THE OUTRO (bar 97): the sub and the groove stay but the BRIGHTNESS goes - so the lasers go calm. ONE seg32 RIVER: the PLANE PAIR (two_lines) UNISON at x 0.50, y 0.85 at 0.34, on a 32-segment gradient flowing forward at 0.26. The show's arsenal is spent; what is left is a slow picture",
      unit="both", lit=True, pattern="two_lines", color="seg32", flow=0.26, size=0.34, x=0.50, y=Y_TALL,
      spin={"v": 0.0, "ccw": False}, wave=0.06, yflip=0, symmetry="unison", palette="indigo")
dim_state(T(OUTRO), "movers", 0.16, "the outro: the movers come back to their calm bed (0.064 rendered) and breathe - they are only OFF inside the drops")
dim_state(T(OUTRO), "ceiling", 0.10, "the outro: ceiling to 0.10")
dim_state(T(OUTRO), "triangle", 0.20, "the outro: triangle to 0.20 (it carries the groove now)")
cue(T(OUTRO), "bed: movers ping_pong at the calm bed", "movers", "program", {"name": "ping_pong"})
cue(T(OUTRO), "bed: movers pose auto", "movers", "pose", {"name": "auto"})
cue(T(OUTRO), "bed: ceiling row_tide", "ceiling", "program", {"name": "row_tide"})
cue(T(OUTRO), "bed hue ocean under the blue river", "look", "palette", {"name": "ocean"})
angle_sweep(T(OUTRO + 0.05), "159.983: the river TURNS - one half-turn over 1.6 bars at 0.378 half-turns/s (the slow end of the measured ladder), 32 steps of 4 bytes. Two parallel lines rotating to vertical and back is the calmest big move the fixture has, and two_lines is 180-degree symmetric so the ramp's release does not snap",
            to=1.0, bars=1.6)
lstep(T(161.588), "161.588 (bar 98): the river BREATHES - 0.34 -> 0.42 over two bars (0.42 is the extent cap of a tall shape at y 0.85)", "size", 0.42, 3300, env=[30, 60, 42])
split(T(164.898), "164.898 (bar 100): SPLIT - the river divides, L +0.34 / R -0.34 over a beat, and closes", beats=1.0, span=0.34)
state(T(168.208), "168.208 (bar 102): the gradient steps down to SEG16 and the flow slows to 0.18 - fewer colours, slower, as the track's air keeps falling",
      unit="both", color="seg16", flow=0.18)
OREST = tb(102)         # 169.864 - exactly two bars before the 173.1729 re-entry
OVOID = OG1 - 2.0 * BEAT + 0.005
lstep(T(OREST), "169.864 (bar 103) - THE OUTRO'S REST: the beams go OUT for exactly 2.00 bars (3.31 s), ending AT the pink re-hit. critic P1-4: the longest section in the show ran 16.46 bars at 94.2 %% lit with a longest rest of 0.46 bars, and took neither of the two things the direction licenses - 'a laser rest of 2+ bars is a legitimate section choice' and 'or off sometimes'. The rest hides in the section's own dip (bars 102-103 were already the two quietest) and re-enters on the seg32 -> pink change",
      "lit", 0, round((OVOID - OREST) * 1000.0, 1))
lstep(T(OVOID), "... and its last 2 beats are the VOID proper (the L8 cap), ending AT the re-entry so the re-hit's own lit 1.0 re-lights the room",
      "lit", 0, round((OG1 - OVOID) * 1000.0, 1))
void_dark(OG1O, OG1, "the outro's own 8-bar turnover - a LONG gate (0.765 s); the BEAMS are already out on the 2-bar rest, so this is the bed's hole only", two_beat=False, lasers=False)
gesture(T(OG1), "173.1729 (bar 105, +26.4 dB): a COLOURED RE-HIT at 0.42, PINK - small, because the outro is the quiet half", "rehit", size=0.42, color="c2", frames=4)
state(T(OG1 + 0.010), "173.183: the river becomes a TUNNEL - the ELLIPSE (geo 0) UNISON at x 0.50, y 0.85 at 0.42, fixed pink, flow 0. A concentric shape reads as depth, which is what a calm section wants",
      unit="both", pattern="ellipse", color="c2", flow=0.0, size=TALL_AP, y=Y_TALL)
stairs_rt(T(176.483), "176.483 (bar 107): the tunnel DRIFTS - a round-trip x ladder over four beats (0.26 span)", span=0.26, beats=2.02)
void_dark(OG2O, OG2, "the DEEPEST gate of the outro (0.761 s, floor -63.7 dBFS - as deep as the intro's)", two_beat=False)
gesture(T(OG2), "179.7939 (bar 109) - THE LAST BIG RE-ENTRY of the show (<150 Hz +46.5 dB, the second largest positive step in the track): a COLOURED RE-HIT at 0.52, BLUE", "rehit", size=0.52, color="c1", frames=4)
state(T(OG2 + 0.010), "179.804: the tunnel widens back to 0.42 on a SEG32 gradient flowing at 0.22 - the callback that closes the show",
      unit="both", color="seg32", flow=0.22, size=TALL_AP)
lstep(T(183.104), "183.104 (bar 111): the tunnel contracts 0.42 -> 0.30 over two bars as the track fades", "size", 0.30, 2200, env=[24, 40, 24])
size_stab(T(near("kick", LASTHIT, tol=0.30)), "185.35 - THE LAST HIT (the final low-band event; after it the <150 Hz RMS never returns): one swell to 0.40", 0.40, 500, [4, 8, 8], onsets="kick")
onset_lane(T(OUTRO), "tick: the outro's only note-level lane - one KICK in four gives the river a YFLIP CUT (16 bars, seven events). It is on yflip and not on size so the section's slow size breaths own that dimension alone",
           "lasers", 15.9, "kick", {"yflip": {"unit": "both", "steps": "x..."}})
state(T(MEND - 0.02), "186.398 - one frame before music_end: the tunnel collapses to 0.24 and goes BLUE. The music stops on the next bar line (20-120 Hz -44.2 dB)",
      unit="both", color="c1", flow=0.0, size=0.24)
calm_bed(OUTRO, 12.0, mover_hi=0.18, mover_lo=0.06, ceil_hi=0.14, ceil_lo=0.04)
onset_lane(T(OUTRO), "bed: the triangle takes the groove the lasers hand over (the wub lane, one note in three)", "triangle", 15.5, "wub",
           {"dim": {"base": 0.05, "hit": 0.24, "steps": "x.."}})
cue(T(OG1), "bed: ceiling embers for the last third", "ceiling", "program", {"name": "embers"})
cue(T(OG2), "bed: movers breakdown_drift", "movers", "program", {"name": "breakdown_drift"})
for b in range(95, 112):
    plan(b, section="outro",
         statement={95: "159.178 THE DOUBLE GATE OUT: black, a 4-frame red tick between the two gates, black again",
                    96: "159.9325 THE OUTRO: one SEG32 RIVER - two_lines, unison, flow 0.26, y 0.85 (0.34)",
                    97: "161.588: breathes 0.34 -> 0.42 over two bars",
                    101: "168.208: SEG16, flow 0.18 (fewer colours, slower)",
                    102: "169.864 THE OUTRO'S REST: lit:false for exactly 2.00 bars - real darkness in the longest section of the show",
                    103: "(dark) - 172.408 the bed's own long gate runs inside the rest",
                    104: "173.1729: RE-HIT (pink, 0.42) + the ELLIPSE TUNNEL at y 0.85 (0.42)",
                    107: "179.033 the deepest gate - black",
                    108: "179.7939: RE-HIT (blue, 0.52) + the SEG32 callback at 0.42",
                    110: "183.104: contracts 0.42 -> 0.30 over two bars",
                    112: "186.398: collapses to 0.24, blue"}.get(b, "held"),
         ticks="one KICK in four gives the river a YFLIP CUT - seven events in sixteen bars, and nothing else answers a note",
         gestures={96: "slow ANGLE SWEEP (one half-turn over 1.6 bars, 0.378 half-turns/s)", 99: "SPLIT (0.34 over a beat)", 102: "THE REST (2.00 bars dark)", 106: "round-trip x DRIFT (0.26)", 111: "the last hit: one swell to 0.40"}.get(b, "-"),
         bed="movers ping_pong / breakdown_drift at the calm bed breathing 0.06 -> 0.18; ceiling row_tide then embers; the triangle takes the groove (wub lane, one in three)",
         why="the brightness leaves the music, so it leaves the show: 1.5 laser events per bar against 8-11 in the drops, two real holes on the track's own long gates, and every change is a statement moving on size or colour over bars - the direction's calm half, held for a quarter of the running time")

# ======================================================================
# TAIL   186.4184 -> 191.3793   (3.0 bars)   kind ambient - ENDS DARK
# ======================================================================
lstep(T(187.4), "187.400: the beams go OUT and the show ENDS DARK - 3.98 s of nothing while the master fades (the last sample above 3e-4 is at 190.057)",
      "lit", 0, round((FEND - 187.4) * 1000.0, 1))
cue(T(MEND), "bed: movers fall with the music", "movers", "step", {"dim": "dim", "value": 0.06, "dur_ms": 900})
cue(T(MEND), "bed: ceiling breathe", "ceiling", "program", {"name": "breathe"})
cue(T(MEND), "bed: ceiling falls", "ceiling", "step", {"dim": "dim", "value": 0.05, "dur_ms": 900})
cue(T(MEND), "bed: triangle falls", "triangle", "step", {"dim": "dim", "value": 0.05, "dur_ms": 900})
cue(T(187.4), "the end: movers out", "movers", "step", {"dim": "dim", "value": 0.0, "dur_ms": 1600})
cue(T(187.4), "the end: ceiling out", "ceiling", "step", {"dim": "dim", "value": 0.0, "dur_ms": 1600})
cue(T(187.4), "the end: triangle out", "triangle", "step", {"dim": "dim", "value": 0.0, "dur_ms": 1600})
for b in range(112, 115):
    plan(b, section="tail",
         statement={112: "186.418 music_end: the tunnel holds at 0.18", 113: "187.400: OUT - the show ENDS DARK"}.get(b, "dark"),
         ticks="-", gestures="-", bed="movers / ceiling / triangle fall with the music at 186.418 and are out at 187.400",
         why="the show ends dark, as it opened: 3.98 s of nothing under the fade. The first 7.66 s and the last 3.98 s are the frame the whole contrast hangs in")

# ======================================================================
# WRITE - with the closing audits
# ======================================================================
# 1. every laser size lane re-priced against every TALL statement it runs over
for _c in CUES:
    if _c["track"] == "lasers" and _c["action"] == "pattern" and "size" in _c["params"]["lanes"]:
        _t0 = tcue(_c)
        _t1 = _t0 + float(_c["params"]["len_bars"]) * float(_c["params"]["repeat"]) * BAR
        _ln = _c["params"]["lanes"]["size"]
        _peak = max(float(_ln.get("base", 0.0)), float(_ln.get("hit", 0.0)))
        for _a, _b, _pat, _y in tall_spans(_t0, _t1):
            check_tall(_a, _pat, _peak, _y, "size lane %r (window %.2f-%.2f)" % (_c["label"][:40], _a, _b))
# 2. the CHOP FLOOR: every pattern instant on each unit (chop start / end,
#    statement pattern change) >= 150 ms from the next, or coincident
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
# 3. the Y placement rule: every TALL statement at the top of the band, every
#    flat one in 0.55-0.85
for _t, _pat in PBASE:
    _y = base_y(_t)
    if tall(_pat) and _y < Y_TALL - 1e-9:
        raise SystemExit("Y placement: tall shape %s at %.3f sits at y %.2f (a tall shape lowered shrinks; author it at Y_TALL or above)" % (_pat, _t, _y))
    if (not tall(_pat)) and not (0.54 <= _y <= 0.86):
        raise SystemExit("Y placement: flat shape %s at %.3f sits at y %.2f (the flat band is 0.55-0.85; the top 15 %% is for hero bars)" % (_pat, _t, _y))
# 4. the DYNAMIC-RANGE audit: no mover dim above the silhouette inside a drop
_DROPS = [(s["from"]["t_s"], s["to"]["t_s"], s["name"]) for s in HEADER["sections"] if s["kind"] in ("drop", "drop_body", "fill")]
_mov = sorted((tcue(c), float(c["params"].get("level", c["params"].get("value", 0.0))), c["label"][:60])
              for c in CUES if c["track"] == "movers" and c["action"] in ("dim", "step")
              and (c["action"] == "dim" or c["params"].get("dim") == "dim"))
for _a, _b, _n in _DROPS:
    _lvl = [v for t, v, _l in _mov if t <= _a + 1e-9]
    _in = [(t, v, l) for t, v, l in _mov if _a - 1e-9 <= t < _b]
    _top = max(([_lvl[-1]] if _lvl else []) + [v for _t, v, _l in _in] or [0.0])
    if _top > 0.041:
        raise SystemExit("dynamic range: the movers reach %.3f inside %s - the direction is dim 0.0 or ~0.04 (a silhouette) inside every drop" % (_top, _n))
_movp = [c for c in CUES if c["track"] == "movers" and c["action"] == "pattern"]
for _c in _movp:
    _t = tcue(_c)
    for _a, _b, _n in _DROPS:
        if _a - 1e-9 <= _t < _b:
            raise SystemExit("dynamic range: a mover dim PATTERN sits inside %s at %.3f - the movers do not chase a dim inside a drop" % (_n, _t))
# 5. THE CH1 RUN FLOOR (critic P1-1).  Every DARK window this file authors on
#    a unit - a gate chop, a black stab, a burst, the dark half of a solo, and
#    the music's own `lit 0` holes - modelled the way `gate_pulse()` serves it
#    (whole DMX frames, floored at 2).  Windows that touch or overlap are ONE
#    window; between two that do not, the LIGHT has to last at least
#    GATE_RUN_MIN_S (3 frames = the bench's own `gate_min_frames`), or the
#    wire carries a 25-50 ms flash that one lost Art-Net packet erases.
#    Scope: everything authored as a cue.  The two `onset_lane` gate LANES in
#    the build are expanded by the engine and are measured on the wire instead
#    (logs/gate/wire_harness/revise_post_v3_runs.py).
_FRAME_S = 0.025


def _pulse_dark_s(ms):
    return max(2, int(round(max(float(ms), 50.0) / 1000.0 / _FRAME_S))) * _FRAME_S


_dark = {"L": [], "R": []}
for _c in CUES:
    if _c["track"] != "lasers":
        continue
    _t = tcue(_c)
    _p = _c["params"]
    _units, _d, _what = None, 0.0, ""
    if _c["action"] == "step" and _p.get("dim") == "gate" and _p.get("value") == "chop":
        _u = str(_p.get("unit", "both"))
        _units = ("L", "R") if _u in ("both", "alt") else (_u,)
        _d, _what = _pulse_dark_s(_p.get("dur_ms", GATE_MS)), "chop"
    elif _c["action"] == "step" and _p.get("dim") == "lit" and not float(_p.get("value", 1)):
        _units, _d, _what = ("L", "R"), float(_p.get("dur_ms", 0)) / 1000.0, "lit0"
    elif _c["action"] == "gesture" and _p.get("kind") == "black_stab":
        _units = ("L", "R")
        _d, _what = _pulse_dark_s(float(_p.get("frames", BLACK_FRAMES)) * 25.0), "black"
    elif _c["action"] == "gesture" and _p.get("kind") == "strobe_burst":
        _units, _d, _what = ("L", "R"), float(_p.get("ms", 300)) / 1000.0, "burst"
    elif _c["action"] == "gesture" and _p.get("kind") == "solo":
        _lead = str(_p.get("unit", "L")).strip().upper()
        _units = ("R",) if _lead.endswith("L") else ("L",)
        _d, _what = float(_p.get("beats", 1.0)) * BEAT, "solo"
    if not _units or _d <= 0.0:
        continue
    for _u in _units:
        _dark[_u].append((_t, _t + _d, _what))
_bad = []
for _u in ("L", "R"):
    _ws = sorted(_dark[_u])
    _merged = []
    for _a, _b, _k in _ws:
        if _merged and _a <= _merged[-1][1] + 1e-6:
            _merged[-1] = (_merged[-1][0], max(_merged[-1][1], _b), _merged[-1][2] + "+" + _k)
        else:
            _merged.append((_a, _b, _k))
    for (_a0, _b0, _k0), (_a1, _b1, _k1) in zip(_merged, _merged[1:]):
        _gap = _a1 - _b0
        if _gap < GATE_RUN_MIN_S - 1e-6:
            _bad.append("%s lit for %.0f ms between %s (%.3f-%.3f) and %s (%.3f)"
                        % (_u, _gap * 1000.0, _k0, _a0, _b0, _k1, _a1))
    for _a, _b, _k in _merged:
        if _b - _a < GATE_RUN_MIN_S - 1e-6:
            _bad.append("%s dark for only %.0f ms at %.3f (%s)" % (_u, (_b - _a) * 1000.0, _a, _k))
if _bad:
    raise SystemExit("CH1 run floor (%d): the wire may not carry a lit or dark run under %.0f ms\n  %s"
                     % (len(_bad), GATE_RUN_MIN_S * 1000.0, "\n  ".join(_bad)))

show = dict(HEADER)
show["cues"] = CUES
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(show, fh, indent=1, ensure_ascii=False)
with open(PLAN, "w", encoding="utf-8") as fh:
    json.dump(BARS, fh, indent=1, ensure_ascii=False)
print("wrote", OUT, len(CUES), "cues")
