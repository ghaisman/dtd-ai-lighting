# -*- coding: utf-8 -*-
"""_build_levity_pop_off.py - builds docs/shows/levity_pop_off.timecode.json (v1.2, exclusive).

v1.2 (2026-08-22) is the DYNAMIC RANGE re-choreography. The user, verbatim:
"For drops or laser dominated scenes, the movers need to be less distracting
or even off fully... A mix of fully off and ~4 % silhouette maybe with
gobos/prisms. This also means that the lasers should be somewhat
de-emphasized during other parts of the show. Think slower movement, calmer,
gradients/tunnels/planes or off sometimes. Then the bright fans, beams, chops
and scanning come during the drops."  It is a CONTRAST law, not a volume cut:
THE DROPS ARE UNTOUCHED (the user approved them; the parked v1.1.2 file is
docs/shows/_v112_levity_pop_off.timecode.json) and everything below is the
quiet that makes them land. Pop Off was the worst of the three shipped shows
on the new L17 rows - 2.02x contrast, and 1.26x on the wire's own byte-change
proxy: its whole song was nearly as busy as its drops.

  CONTRAST   2.02x -> 4.25x (drops 10.53 laser ev/bar unchanged; the non-drop
             half falls 5.22 -> 2.47). Non-drop frames with a beam in the air
             75.9 % -> 58.6 %; authored room-dark outside the drops
             19.7 s -> 34.0 s; longest calm rest 4.00 -> 5.00 bars.
  INTRO      the show now OPENS DARK and stays dark for FIVE BARS (an
             authored `lit: false` on the first frame, before bar 0, so the
             ledger reads what the room shows and the 0.5 ev/bar intro cap
             pays nothing for it). One thin cyan liquid line arrives at
             8.4898 - a verified `lead` onset, the room ladder's second
             anchor - and holds two bars into the riser. No tick, no gesture.
  MIDBREAK   7.62 -> 0.70 laser ev/bar in the body. THE GRADIENT PLANE: the
             short-line pair under the voice recoloured as a SEG16 gradient
             with a slow forward flow, one two-bar size breath, one statement
             change, then 1.12 BARS OF ROOM-DARK through bar 45. The vocal
             yflip lane and the whole 6-bar ride are gone; the ride now runs
             only over bars 48-49, the APPROACH.
  BUILD 1    8.25 -> 1.50 laser ev/bar in the body. THE PLANE: a seg16
             gradient line pair, a two-bar size breath, a two-bar x drift,
             ONE yflip cut, and THE SLOW TURN - an angle sweep of a half turn
             over 1.25 bars (0.47 half-turns/s, the slow end of the measured
             smooth band 0.375-1.5), sized 0.30 for the worst deviation in
             the move so nothing pumps and landing back on the horizontal
             (CH10 127 = 180 deg = dev 0). Then 1.25 BARS DARK ending AT
             build1_stage2. The 16 off-beat x NUDGES - sixteen 80 ms steps,
             not one of them on a note - are deleted.
  BUILD 2    12.00 -> 2.83 laser ev/bar in the body. The whole body ride and
             its lead punches are gone; four statements, one aperture hit,
             one two-bar breath, two yflip cuts, three colour words, three
             scans, a solo - and A WHOLE BAR OF DARK before the 16th roll.
             Bars 88-89 keep every burst, every white stab and the 16th-snare
             scan: the approach is where a build may still accelerate.
  MOVERS     a per-drop POLICY, alternating so no two consecutive drops read
             the same, applied as a CEILING in cue() (the same doctrine as
             MOVER_SCALE - never re-typed at a call site):
               hookA   SILHOUETTE 0.04 + prism_rake   (the prism engages on
                       every front head: set_prism(True, rotate=0.3))
               drop2   OFF 0.0        - the dim lanes are dropped, not
                       flattened to zero; the programs keep the yokes moving
               drop2b  SILHOUETTE 0.04 + scatter_chase (walks _GOBO_RING:
                       open / dots / lines / break / star)
               reprise OFF 0.0
               drop3   SILHOUETTE 0.04 + prism_rake
             The MID heads clamp themselves - MidMovingHead.set_gobo to
             GOBO_MAX 127 and set_prism to the INVERTED band 255 - rotate*127,
             both re-clamped in finalize() - so a show cannot command one into
             a banned band through a program. Nothing is authored per channel.
  BOUNCE     the new G13 `fan_bounce`, twice, in two different musical
             situations: a `fan_bounce_x4` on the LAST BAR of build 2 (bar 89,
             the bar before the low-pass slam) replacing the second 16th-snare
             x walk, and two `fan_bounce` on the bass notes of DROP 3 bar 8 -
             a ride pulse. Both ride FLAT carriers (a beam fan and the fan
             pair) at angle 0 with no spin, so CH8 holds still and the whole
             gesture is CH14. 10.1 / 10.8 bytes of travel at 1.49 / 1.70
             bytes per frame, 4 steps of 52.8 ms (four and not the default
             five: at 142 BPM five steps of an eighth are 42 ms each, under
             the engine's 50 ms event floor, and L5 reads the overlap as two
             excursions on one dimension).
  THE BED    goes calm with the beams in the three thinned sections (L2 keeps
             the lasers >= 60 % of a build's events, so a build whose beams
             are cut and whose bed is not has simply moved the shimmer to
             another surface): one dip / one ceiling breath every 2-4 bars
             instead of every bar, the triangle answering one syllable in
             nine instead of one in five. Outside those sections the bed is
             untouched.

Not changed: every drop's vocabulary, the keepers, the anchors and the room
ladder, the pins, the strobe budget, the extent and chop rules.

v1.1.2 (2026-08-21) answers the ONE gate-8 blocker (logs/timecode_gate8.json):
the hard lock armed at 16.0 s through the degraded room chain - 2.5 s AFTER
the hookA slam - because both early anchors missed their confirm bar and a
missed anchor holds the pre-lock chain for 4.0 s. The anchor list gains the
ROOM LADDER (7.6423 / 8.4898 / 9.3344 / 10.1907 / 13.1483, the five earliest
instants measured to answer at all through a room chain; each is a verified
`lead` lane onset, promoted additively to a fingerprint landmark in
levity_pop_off_timeline.json) and retires riser_start 11.8835, which misses in
a room on all four realisations. Anchor 0 (5.1129) is untouched: it is the
CLEAN seed. The ladder is deep on purpose - the songlock's position estimate
was measured +229 ms out on one boot and +15 ms on another, and a belief
further out than tol_ms makes every confirm miss, so the arm time is then set
by the EARLIEST room-capable instant (its re-seed) rather than the strongest.
NO CUE MOVES - anchors do not touch the cue list: the expanded event list is
byte-identical to v1.1.1 (md5 467c672183348a638c294b7efbb81c8e) and all 47 law
rows are identical. The RENDERED wire is not quite byte-identical: the clean
render now confirms 13 anchors instead of 9 and their nudges move the grid
clock by up to one 40 Hz frame, so windows land 25 ms earlier in places
(sha 8fb69118152d1656 against v1.1.1's 89c6b3ff62f9f91f; 7845 frames, 0 faults,
0 refusals, L14 0 states over 0.05, L11 dead 0 - all unchanged). Measured with
logs/gate/gate8_harness/anchor_room_bench.py (the engine's own confirm and
re-seed path against the room WAV) and wire8.py.

v1.1 (revise_popoff, 2026-08-21) answers logs/gate/critic_popoff.md on the
wire (the disposition table is logs/gate/revise_popoff_report.md):
  P0-1  the bass's default voice in every ride is the CHOP CHAIN (a RUNG:
        the shape switches on the note and HOLDS to the next note, one
        switch per note, no return, no clearance); the crack SNAPS to the
        family's snare shape on its own onsets; the kicks WALK the pair
        (an x step held to the next kick, never an 80 ms punch) in the
        body bars; a sweep (wipe-through / round-trip stairs / radar) in
        three of every four drop bars. Stabs during a held TALL rung go
        DOWN from the cap (never over it).
  P0-2  no gate pulse is ever armed inside a void: the reprise's canon ends
        on the bar-94 downbeat (the 16-kick roll is a unison roll), so the
        last-kick black, the pre-hit flash and the void reach both heads
        and nothing is frozen for the drop-3 white; the builder refuses a
        CH1 instant inside any room blackout (either unit, R's canon copy
        included).
  P0-3  no lit-changing instant sits inside a canon window: drop 2 leaves
        canon for UNISON at the 53.76 kill (both heads out on the instant,
        the bed dark as state + blackout, the re-hit on both), 2b's cut
        with the filter is a STATE (the base state is shared under canon:
        it lands on both heads), drop 3's canon enters on beat 2 of bar 97
        behind a static 211 ms; every canon entry is audited for a live
        excursion inside canon_offset before it.
  P1-1  every `stairs` is a ROUND TRIP from the carrier's own x (`stairs_rt`,
        one ramp_return: no lit jump in, no lit snap out); the build
        ladders and the lead / arpeggio ladders are exact-count round trips
        that end on the statement's x.
  P1-2  no `both` statement writes `angle` after the R upright pin (audited).
  P1-3  the TALL CARRIERS (wide rectangle, the stack, the arch, the dotted
        circle, the breakdown circle) sit at Y_HERO 0.85 (cap 0.42); only
        the r3 bloom's bar 1 and the two spins keep Y_TOP.
  P1-4  `ride_bed` never runs through a hero: split around the spins.
  P1-5  the held X of the reprise / r4 is the slam fan at 0.66 / 0.70 (the
        bar-1 family chop carries its own companion stab to the cap); the
        beat-2.5 word is a one-head SIZE stab, not a solo under the ramp.
  P2    flat fans never chop over a tall carrier; EX4 comes down the band;
        no bar-1 stairs after the un-cross; solos never inside a sweep or a
        burst; statement arrivals that lurch hide in a black; the vocal
        yflip lane unflips; the re-hit colour holds 4 frames; the 97.83
        rest and the 53.76 kill are dark on every surface; the radars vary.

GRiZ x Levity - "Pop Off", authored FROM SCRATCH (author_popoff, 2026-08-21) in
the style the user approved in the room on Overthinker v2.2r
(docs/shows/_build_inzo_overthinker.py is the reference implementation; the
helpers are ported from it and from the Angst v2.0 builder and re-priced for
a 4-beat bar at 142.000 BPM: bar 1.69014 s, beat 422.5 ms, sixteenth 105.6 ms,
16 sixteenths per bar, downbeat0 0.0374 s - the annex's grid block, verbatim).

THE USER'S DIRECTION (normative, verbatim, given on Angst and applied here):
"very chop and fast scanning heavy on the drops. Generally laser heavy.
Generally move the effects a bit lower down in the y range as well so it
doesn't hit the ceiling as much." The rules that follow, all enforced here:

  Y    - every FLAT statement (beam fans, lines, dot rows) sits at y 0.55-0.70
         of the calibrated band (config CH14 8-32, 0 = down). The top 15 % is
         spent only on hero moments and on TALL shapes that need the height for
         their extent cap (cap = y / 1.986 until the user redoes the extent
         step: 0.50 at the top, 0.35 at 0.70). Blooms live at the top; fans
         live lower; the slam fans slam LOW (y 0.70) at size 1.0 (flat, no cap).
  CHOP - the bench verified the mid-scan CH4/CH5 switch at 1/16 @ 90 BPM
         (167 ms); the engine floor is 6 DMX frames = 150 ms. At 142 BPM a 16th
         is 105.6 ms - under the floor - so every pattern chop here is an 8TH
         (211 ms) and sits >= 150 ms from every other pattern instant on its
         unit, OR touches the next chop exactly (a CHOP CHAIN: each shape held
         to the next note = one switch, the per-note shape switching the user
         asked for). "Fast" is the DENSITY of distinct events across lanes
         (chop + gate + size + x + yflip + colour), never a sub-floor chop.
  SCAN - x sweeps / ladders at up to the measured 0.6 span/beat (0.6 of the
         field per 422 ms beat), wipe-throughs (one `both` ramp: the heads pass
         THROUGH each other under mirror), dot-field RADAR scans (a unison dot
         row flying the room and blinking back), angle sweeps only inside the
         measured smooth band 0.375-1.5 half-turns per SECOND (0.5 half-turn
         over 2 beats), spin >= 0.15. Y is texture, not gesture.
  GATE - CH1 chops never closer than 125 ms on one unit (the real server's
         gate_pulse refuses a second pulse inside 100 ms of wall clock, plus a
         frame); alternating heads on 16ths are 211 ms per unit; <= 16 CH1
         edges per unit in any second.
  BED  - movers 0.10 (MOVER_BED, proportional dips), ceiling / triangle 0.25
         HARD; strobe-class ceiling events exempt; the movers keep MOVING.
  PIN  - lasers arm on + dim 1.0 (never lower), authority exclusive, no
         registry cue names, no ceremony.drop, every name dry-renders; CH16
         write-on is still refused and is not authored.

Every hit is authored to its TRANSCRIBED onset (docs/shows/levity_pop_off_timeline.json
`lanes`: 1788 onsets, 16-step bars; logs/gate/popoff_analysis_report.md). The
analyst's three findings applied: (1) DROP 2 is on BEAT 3 of bar 26 (43.1556,
show bar 25 slot 8) - the slam, the void and the impact window are authored
to the sound, not the bar line; (2) the phrase clock shifts by 2 bars mid-song
- every phrase here is cut from the annex's landmarks (27 / 35 / 43 / 51 / 67 /
75 / 83 / 91 then 97 / 105 / 113), never from a naive 8-from-the-top count;
(3) the sub sits +29 ms behind the transient - flashes and gate chops are
placed on the kick / snare, the aperture on the wub.

Drops, ranked (L15): r1 HOOK A / DROP 1 13.5587 (vocal-led, the first sub in
the track; family THE BOXES), r2 DROP 2 43.1556 (the main instrumental drop,
half a bar early; THE DOT FIELD - the scan drop), r3 DROP 2b 84.5441 (out of a
145 ms total sub void; THE ARCS, with the spun arch hero and the seg16 river),
r4 DROP 3 162.291 (the final drop out of a one-bar void; THE DOTTED POLYGONS -
the widest vocabulary, canon for 8 bars, the spun circle, the seg32 callback,
the four-stab exit). The REPRISE slam 155.5304 (the largest RMS step in the
file, 3 bars into the final void) is metered as a FILL: the full template on
a 3-bar chop + scan sprint (THE BLADES chopped in chains on the 1/8 bass, the
16-kick roll chopped on alternating heads at 16ths).

Builder -> expand -> precompute -> laws (READY) -> wire harness; run with
.venv\\Scripts\\python.exe. The JSON is the authority; this file is the audit.
"""
import json, math, os, sys

ROOT = r"C:\Users\gmhai\Downloads\files"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from dmx.laser import worst_dev_size_cap          # the measured extent rule
from dmx.laser_authored import extent_family      # the shape FAMILY behind a class
from config import LASER_PATTERN_TAGS             # the bench tags
OUT = os.path.join(ROOT, "docs", "shows", "levity_pop_off.timecode.json")
PLAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_build_levity_pop_off_plan.json")

# ── the grid (annex bpm block, verbatim) ─────────────────────────────
DB0 = 0.0374
BAR = 1.69014085
BPB = 4
BEAT = BAR / BPB                      # 0.42254 s
B16 = BAR / 16.0                      # 0.10563 s - the sixteenth
STEPS = 16

# ── the floors ───────────────────────────────────────────────────────
GATE_MS = 75                          # the measured gate floor (3 frames)
BLACK_FRAMES = 3
# the real server's gate_pulse() refuses a second CH1 pulse on one unit inside
# 1/LASER_EDGE_MAX_HZ = 100 ms of WALL clock; one frame of margin on top.
GATE_GAP = 0.125
# the CHOP floor: the bench's chop_min_note ('1/16') was verified at 90 BPM =
# 166.7 ms, i.e. 6 whole frames = 150 ms. At 142 BPM a 16th is 105.6 ms (4
# frames) - under the floor - so the note is priced in FRAMES, not in beats.
_CHOP_NOTE = str(LASER_PATTERN_TAGS.get("chop_min_note", "1/16"))
CHOP_MIN_S = 0.150
CHOP_MIN_MS = 150.0
CHOP_MS = 211.0                       # every chop is an 8th (211.3 ms): the smallest note over the floor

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
CANON_S = 0.2113       # canon_offset 1/8 at 142 BPM: the right unit replays every EXCURSION this late (the base state is shared)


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

# ── v1.2 DYNAMIC RANGE: the movers INSIDE a drop (user, 2026-08-22) ───
# "For drops or laser dominated scenes, the movers need to be less
# distracting or even off fully... A mix of fully off and ~4 % silhouette
# maybe with gobos/prisms."  So each drop gets ONE policy, chosen so
# CONSECUTIVE DROPS DIFFER, and it is applied as a CEILING in the one place
# a cue is emitted (the same doctrine as MOVER_SCALE: never re-typed at a
# call site, so a level the bed authors for the groove keeps its proportion
# and simply cannot ride into a drop).
#   OFF        cap 0.0   - the heads are dark for the whole drop; the dim
#                          LANES are dropped rather than flattened to zero
#                          (a lane of identical zeros is a dead event on the
#                          wire, not a rhythm), the programs keep the yokes
#                          moving, and nothing but the beams is in the air.
#   SILHOUETTE cap 0.04  - byte 10 of 255 (L12's gate row measures <= 26 at
#                          the 0.10 bed), the dip lane still breathes
#                          0.04 -> 0.024, and the pass carries a GOBO or a
#                          PRISM: `prism_rake` engages the prism on every
#                          front head (set_prism(True, rotate=0.3)) and
#                          `scatter_chase` walks _GOBO_RING. The MID heads
#                          clamp themselves (MidMovingHead.set_gobo ->
#                          GOBO_MAX 127, set_prism -> the INVERTED band
#                          255 - rotate*127, both re-clamped in finalize()),
#                          so a show cannot command one into a banned band
#                          through a program - verified in dmx/fixtures.py,
#                          nothing new is authored per channel.
MOVER_SIL = 0.04
MOVER_POLICY = []                     # (t0, t1, cap, mode, name), filled below


def mover_cap(t):
    for a, b, cap, mode, _n in MOVER_POLICY:
        if a - 1e-6 <= t < b - 1e-6:
            return cap, mode
    return None, None


def mover_window(t):
    """(cap, mode, name) of the drop policy in force at t - the NAME is what
    routes a mid-drop `movers.program` cue to the pass's own device (P0-1)."""
    for a, b, cap, mode, n in MOVER_POLICY:
        if a - 1e-6 <= t < b - 1e-6:
            return cap, mode, n
    return None, None, None


def _drop_mover_clamp(at, action, params):
    """The drop's mover ceiling, applied to an already-scaled cue. Returns
    None when the cue has nothing left to say under the policy."""
    t = float(at["t_s"]) if "t_s" in at else tb(at["bar"], at.get("beat16", 0))
    cap, _mode, _name = mover_window(t)
    if cap is None:
        return params
    if action == "program" and _mode == "silhouette":
        # v1.2.1 P0-1: the SILHOUETTE's device is a property of the DROP, not
        # of the bed cue that happens to be in the section. v1.2 set it once
        # at bar 1 and then let the ride bed's own `scatter_chase` overwrite
        # it mid-drop (hookA lost the prism at 27.08, drop 3 at 175.81), and
        # drop 2b was pointed at `scatter_chase` in the first place - a
        # program that writes set_gobo("open") / set_prism(False) on every
        # head of both lines, so the pass carried NEITHER device and 16 bars
        # of a laser-led drop read as an undifferentiated 4 % wash.
        want = mover_device(_name, t)
        if want and str(params.get("name")) != want:
            p = dict(params); p["name"] = want
            return p
        return params
    if action == "dim" and "level" in params:
        p = dict(params); p["level"] = round(min(float(p["level"]), cap), 4)
        return p
    if action == "step" and params.get("dim") == "dim":
        # a dip or a restore the silhouette cannot show: the bed is already
        # at (or under) the ceiling, so the step would move no byte
        if float(params.get("value", 0.0)) > cap - 1e-9:
            return None
        return params
    if action == "pattern" and isinstance(params.get("lanes"), dict) \
            and "dim" in params["lanes"]:
        p = json.loads(json.dumps(params))
        d = p["lanes"]["dim"]
        for k in ("base", "hit"):
            if k in d:
                d[k] = round(min(float(d[k]), cap), 4)
        for _vk, vv in (p.get("vary") or {}).items():
            if isinstance(vv, dict) and "dim" in (vv.get("lanes") or {}):
                for k in ("base", "hit"):
                    if k in vv["lanes"]["dim"]:
                        vv["lanes"]["dim"][k] = round(min(float(vv["lanes"]["dim"][k]), cap), 4)
        if len(p["lanes"]) == 1 \
                and abs(float(d.get("base", 0.0)) - float(d.get("hit", 0.0))) < 1e-9:
            return None
        return p
    return params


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
    if track == "movers":
        params = _drop_mover_clamp(at, action, params)
        if params is None:
            return None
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


def angle_sweep(at, label, to, bars, steps=None):
    """G10 ANGLE SWEEP inside the measured smooth band: 0.375-1.5 half-turns
    per second. The statement in force must already be sized to
    worst_dev_size_cap(y, worst dev)."""
    t = tcue({"at": at})
    rate = abs(float(to)) / (bars * BAR)
    if not (0.375 - 1e-9 <= rate <= 1.5 + 1e-9):
        raise SystemExit("angle sweep at %.3f: %.2f half-turns/s is outside the smooth band 0.375-1.5" % (t, rate))
    dev = 1.0 if abs(to) >= 0.5 else abs(to) * 2.0
    cap = worst_dev_size_cap(base_y(t), dev)
    if base_size(t) > cap + 0.005:
        raise SystemExit("angle sweep at %.3f: statement size %.2f over the worst-dev cap %.2f at y %.2f" % (t, base_size(t), cap, base_y(t)))
    # v1.2.1 P1-2: the RESOLUTION of the ramp. The engine does not
    # sub-interpolate a ramp row - what is authored is what the wire carries -
    # so the registry's historic 8 steps put 127/7 = 18 bytes of CH10 on one
    # frame every 264 ms: a visible 25.5-degree ratchet four times a second,
    # in the one gesture that is supposed to BE the calm. Price it in bytes:
    # CH10 0-127 is the 180-degree band, so the default here is the smallest
    # step count that keeps every rung at or under 5 bytes AND every step
    # over the engine's 50 ms / 2-frame floor.
    if steps is None:
        span_ms = bars * BAR * 1000.0
        steps = int(math.ceil(127.0 / 5.0)) + 1                 # <= 5 bytes
        steps = min(steps, int(span_ms // 51.0))                # >= 51 ms
        steps = max(8, steps)
    if bars * BAR / steps < 0.050 - 1e-9:
        raise SystemExit("angle sweep at %.3f: %d steps of %.0f ms is under the 50 ms event floor" % (t, steps, bars * BAR * 1000.0 / steps))
    if 127.0 / max(1, steps - 1) > 5.0 + 1e-9:
        raise SystemExit("angle sweep at %.3f: %d steps is %.1f bytes of CH10 per step (the ratchet ceiling is 5)" % (t, steps, 127.0 / (steps - 1)))
    return gesture(at, label, "angle_sweep", to=to, bars=bars, steps=int(steps))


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


def burst(at, label, hz=8.0, ms=375):
    return gesture(at, label, "strobe_burst", hz=hz, ms=ms)


def black(at, label, frames=BLACK_FRAMES):
    return gesture(at, label, "black_stab", frames=frames)


# ══════════════════════════════════════════════════════════════════════
# THE TRANSCRIPTION + THE RIDE ENGINE
# ══════════════════════════════════════════════════════════════════════
TL = json.load(open(os.path.join(ROOT, "docs", "shows", "levity_pop_off_timeline.json"), encoding="utf-8"))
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
    stabs, bursts (both units, start and end), solos (the other unit) and
    step chops."""
    out = []
    for c in CUES:
        if c["track"] != "lasers":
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
    from the Overthinker / Angst builders, re-priced for 4/4 at 142):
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
    # v1.2: on a SILHOUETTE drop the program is the one that carries the
    # gobo / prism (prism_rake engages the prism, scatter_chase walks the
    # gobo ring) - the silhouette is a shaped head at 4 %, not a dim wash
    cap, mode = mover_cap(at_t)
    prog = (mover_device(name, at_t) or prog) if mode == "silhouette" else prog
    cue(T(at_t), "bed %s: movers %s at the slam (%s) - the bed's hit is the step out of the void"
        % (name, prog, "SILHOUETTE 0.04 with the gobo / prism" if mode == "silhouette"
           else "the heads are OFF for this drop" if mode == "off" else "the bed's step"),
        "movers", "program", {"name": prog})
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


def _odd_to_ceiling(t0, vary):
    """L7d: the odd cycle (3 beats against the 4-beat bar) normally rides the
    MOVERS' dip lane. Where the v1.2 drop policy takes the movers OFF the
    lane goes with them, so the CEILING's own A/B cycle carries the
    re-phase instead - the composite still repeats only every 12 beats."""
    if vary and mover_cap(t0)[1] == "off":
        vary = dict(vary); vary["cycle_beats"] = 3
    return vary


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
            vary=_odd_to_ceiling(tb(b0), {"cycle": ["A", "A", "B", "A"], "B": {"lanes": {"dim": {"steps": bars_str(*CEIL_PULSE_B) if ln == 2 else bars_str(CEIL_PULSE_B[1])}}}}) if reps > 1 else None)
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
            vary=_odd_to_ceiling(t0, {"cycle": ["A", "A", "B", "A"], "B": {"lanes": {"dim": {"steps": bars_str(*CEIL_PULSE_B)}}}}) if reps > 1 else None)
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
    # v1.2: a hero that ends ON the drop's own last frame must NOT restore the
    # mover bed there - that restore is the one level inside the drop over its
    # policy ceiling, and the section that follows re-opens the bed 2 ms later
    if not (mover_cap(t1 - 0.002)[0] is not None and mover_cap(t1 + 0.005)[0] is None):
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


# ══════════════════════════════════════════════════════════════════════
# THE INSTANTS (annex landmarks, verbatim)
# ══════════════════════════════════════════════════════════════════════
T1 = 13.5587                          # DROP 1 / hook A - the first sub in the track (bar 8)
V1 = tb(7, 12)                        # 13.136: the void before it (one beat)
T2 = 43.1556                          # DROP 2 - beat 3 of bar 26 (show bar 25 slot 8), half a bar early
V2 = 42.320                           # the void before it (0.84 s, just under 2 beats; the riser's ghost snares end at 42.29)
T2B = 84.5441                         # DROP 2b - out of the 145 ms total sub void
V2B = T2B - BEAT - 0.004              # 84.117: the void - ONE BEAT (the 145 ms sub notch widened to the hiding-window floor; the roll ends 83.696)
KILL = 152.15                         # the LOW-PASS SLAM (mel-novelty global max)
VOX = 153.8404                        # kill_vox_only: the filtered bed collapses, the voice alone
TR = 155.5304                         # the REPRISE slam (the largest RMS step in the file)
VR = TR - 2.0 * BEAT                  # 154.685: the 2-beat void ending AT the reprise
VOID3 = 160.61                        # the final void bar: the top collapses
GAP3 = 160.7748                       # the only near-silence in the track (46 ms)
T3 = 162.291                          # DROP 3, full scale on bar 97 (show bar 96)
V3 = T3 - 2.0 * BEAT                  # 161.446: the 2-beat void ending AT the slam
KOUT = 188.49                         # the sub is killed while the top plays on (bar 112.5)
LAST = 189.3328                       # one more full-scale hit on bar 113
END_T = 189.39                        # the lasers end dark after the last hit
FILE_END = 196.1157

# ── v1.2: the mover policy, per drop, ALTERNATING (see MOVER_SIL) ─────
# r1 SILHOUETTE (prism)  ->  r2 OFF  ->  r3 SILHOUETTE (gobo ring)  ->
# the REPRISE OFF  ->  r4 SILHOUETTE (prism). No two consecutive drops
# read the same, the two loudest scan drops (r2 and the reprise sprint)
# are the ones the room goes fully dark for, and the cue sheet carries the
# choice per drop.
MOVER_POLICY.extend([
    (T1,  tb(24),  MOVER_SIL, "silhouette", "hookA"),
    (T2,  tb(42),  0.0,       "off",        "drop2"),
    (T2B, tb(66),  MOVER_SIL, "silhouette", "drop2b"),
    (TR,  VOID3,   0.0,       "off",        "reprise"),
    (T3,  END_T,   MOVER_SIL, "silhouette", "drop3"),
])
# v1.2.1 (P0-1): drop 2b's wheel is REAL. `scatter_chase` never turned it -
# g_scatter writes set_gobo("open") and set_prism(False) unconditionally on
# every head of both lines, so the "walks _GOBO_RING" the v1.2 report, the
# cue sheet and this docstring all claimed rendered as gobo [0] / prism [0]
# on all 12 heads for 16 bars. `gobo_scatter` (dmx/mover_programs.py, new,
# registry-only - PROGRAM_ORDER and therefore the auto look ring are
# untouched) is that same scatter travel and walking flash with rank 21's
# _GOBO_RING walked on top, stepped every two bars and adopted per head only
# on a frame that head is already dark. Nothing is written per channel, so
# MidMovingHead.set_gobo's GOBO_MAX 127 clamp still binds: the mids read the
# MID_GOBOS ring 0/24/48/72/96 and the booth heads MH_GOBOS 0/20/40/60/80.
# A value may be one program (held for the whole drop) or a LADDER of
# (t, program) - drop 3, the escalation drop, is the only one that gets two
# devices, which is escalation by vocabulary on the bed as well as the beams.
MOVER_GOBO = {"hookA": "prism_rake",
              "drop2b": "gobo_scatter",
              "drop3": [(T3, "prism_rake"), (tb(104), "gobo_scatter")]}


def mover_device(name, t):
    """The silhouette program in force at t for the drop `name`."""
    v = MOVER_GOBO.get(name)
    if v is None or isinstance(v, str):
        return v
    best = None
    for t0, prog in v:
        if t0 <= t + 1e-6:
            best = prog
    return best or v[0][1]

# ══════════════════════════════════════════════════════════════════════
# HEADER
# ══════════════════════════════════════════════════════════════════════
HEADER = {
    "_README": [
        "GRiZ x Levity - Pop Off: v1.1 note-resolution, laser-forward timecode show, authored",
        "FROM SCRATCH (author_popoff, 2026-08-21) in the style the user approved in the room on",
        "Overthinker v2.2r, against RL-BRIEF (the 16 laws), AUTHORING.md and the measured",
        "fixture (CH14 band 8-32, 0 = down; the extent rule y / 1.986 on every TALL shape; the",
        "verified 85-shape wheel; the 150 ms chop floor; 0.6 span/beat x travel; the smooth",
        "angle band 0.375-1.5 half-turns/s; spin >= 0.15). CH16 draw is refused and not",
        "authored. authority: exclusive - from LOCKED_HARD to the end nothing the show did not",
        "write may change the room. Lasers pinned (arm on + dim 1.0, never lower). Movers at",
        "10 % (MOVER_BED), ceiling / triangle at 25 % HARD (regime A); the only exemption is a",
        "strobe-class ceiling white_pop at the impacts; the movers keep MOVING (pose auto + a",
        "program per section).",
        "",
        "THE USER'S DIRECTION (normative): 'very chop and fast scanning heavy on the drops.",
        "Generally laser heavy. Generally move the effects a bit lower down in the y range so it",
        "doesn't hit the ceiling as much.' So: every FLAT statement (beam fans, lines, dot rows)",
        "sits at y 0.55-0.70 of the band; the top is spent only on hero moments and on TALL",
        "shapes that need it for their cap (the blooms, the spun arch / circle, at 0.50). Every",
        "pattern chop is an 8TH (211 ms; a 16th at 142 BPM is 106 ms, under the 150 ms floor) or",
        "a CHOP CHAIN (each shape held to the next bass note = one switch: per-note shape",
        "switching); 'fast' is the DENSITY of distinct events across lanes: chop + gate + size +",
        "x + yflip + colour. Scanning: x ladders / stairs at the measured 0.6 span/beat,",
        "wipe-throughs (one both-ramp: the heads pass THROUGH each other), dot-row RADAR sweeps",
        "(a unison row flies the room and blinks back), angle sweeps inside the smooth band, the",
        "spun arch and the spun circle-with-points for the heroes.",
        "",
        "Shape families, disjoint per drop: HOOK A / DROP 1 (r1) THE BOXES (wide_rectangle /",
        "two_wide_rectangles / line_of_squares / four_squares / picture_frame on the bass,",
        "square_with_vertices / square_vertices on the crack); DROP 2 (r2, the main drop) THE DOT",
        "FIELD (8..28_dots rows chopped by dot COUNT on the bass, short_line / line_with_endpoints",
        "/ dashed_line snaps on the crack, unison radar sweeps, mirrored rows wiping through each",
        "other, the crossed rows for the hero); DROP 2b (r3) THE ARCS (arch / double_arch /",
        "half_arch / dashed_semicircle / semicircle_with_endpoints / dashed_quarter_circle on the",
        "bass, quarter_circle_with_endpoints / dotted_semicircle on the crack; the double arch",
        "blooms at the slam, the arch SPINS opposed for the hero, the seg16 river); DROP 3 (r4)",
        "THE DOTTED POLYGONS (dotted_triangle / finer_dotted_triangle / dotted_square /",
        "dotted_circle / finer_dotted_circle / two_dotted_circles / circle_with_points on the",
        "bass, triangle / square / pentagon / hexagon / octagon VERTICES on the crack - the widest",
        "vocabulary; the spun circle_with_points hero, the seg32 callback, the four-stab exit);",
        "the REPRISE (a fill, 3 bars) THE BLADES (tri_blade_propeller / pinwheel / x_cross /",
        "thin_plus chopped in CHAINS on the 1/8 bass, hourglass / diamond on the crack).",
        "",
        "Colour plan: COOL approaches, HOT drops, two hues per instant. Intro blue / cyan; hook A",
        "PINK with cyan; the starve blue -> cyan with white stabs; DROP 2 GREEN with yellow; the mid break",
        "blue / cyan; DROP 2b RED with pink + the seg16 river; the breakdown blue; the builds",
        "blue -> cyan -> white; the kill blue; the REPRISE green (drop 2's colour, the callback);",
        "DROP 3 YELLOW with red + the seg32 gradient; the outro dark.",
        "",
        "Three laser layers everywhere the music is dense: a STATEMENT every 2 bars in drops, a",
        "GESTURE lane (wipes, stairs, radar sweeps, bursts, yflip cuts, solos, black stabs, angle",
        "sweeps, the spins), a TICK lane that answers every transcribed kick / snare / wub onset",
        "cluster (+-1/32 = 53 ms) the gesture layer has not already answered. Each tick DECLARES",
        "its lane. Rests sit in the music's own gaps; cross-class shape changes hide in >= 1 beat",
        "of dark; same-class switches are the bench-verified chop, in the light.",
        "",
        "The analyst's findings applied: DROP 2 lands on beat 3 of bar 26 (43.1556) - the slam, the",
        "void and the impact window are authored to the sound; the phrase clock shifts 2 bars",
        "mid-song, so every phrase is cut from the annex's landmarks; the sub trails the transient",
        "by 29 ms, so flashes and gate chops sit on the kick / snare and the aperture on the wub.",
        "",
        "Bar-by-bar cue sheet with a WHY column: docs/shows/levity_pop_off_show.md. Built by",
        "docs/shows/_build_levity_pop_off.py (deterministic; the tick layer is derived from the",
        "transcription); the JSON is the authority.",
    ],
    "song": "GRiZ x Levity - Pop Off",
    "source_file": "music/Levity - Pop Off.wav",
    "duration_s": 196.1157,
    "notes": ("v1.2.1 (2026-08-22, revise_popoff_v3): the DYNAMIC RANGE pass finished against logs/gate/critic_popoff_v3.md. P0-1 THE SILHOUETTE'S DEVICE IS REAL: drop 2b was pointed at `scatter_chase`, a program that writes set_gobo('open') and set_prism(False) on every head of both lines, so 16 bars of a laser-led drop carried NEITHER of the two devices the direction names - and hookA and drop 3 lost their prism mid-drop to the ride bed's own program cues. The drop policy now owns every `movers.program` cue inside a silhouette window (restatements dropped rather than shipped dead), drop 2b runs the new `gobo_scatter` (registry-only; PROGRAM_ORDER and the auto look ring are untouched), and drop 3 - the escalation drop - is the only one that carries two devices, prism through the canon and the gobo ring from bar 104. P1-1 the breakdown stops being stasis: the arrival draws in AND breathes in one CH8 gesture, the circle rests for the voice from 121.727 and returns smaller (0.34) at 123.757, which is what this section's note promised and v1.2 never wrote (214 bit-identical frames). P1-2 THE SLOW TURN stops clicking: 27 ramp steps of 78 ms, <= 4.9 bytes of CH10 each, against the registry default of 8 (18 bytes = 25.5 degrees per frame, four times a second) - `angle_sweep` now reads `steps`, default 8, so no other show moves. P1-4 every authored rest in the calm half is a `lit: false` STATEMENT: a step's dur_s is truncated on the wire (13 of 13 rests ended 56-83 ms early, outside this show's own +-1/32) and build 1's 2.1075 s rest rendered as exactly 2.000 s - the whole of the one new wire FAIL v1.2 introduced. P1-5 the triangle is the bed's heartbeat again in both builds (4 -> 8 and 6 -> 10 events), paid for by the mover dip and one ceiling breath so L2's laser share does not move. P2-1 the two section hand-overs are authored 3 frames inside the new section so the next bed cannot re-open inside the drop. P2-2 the mid break's bar 46 DRIFTS instead of scanning. THE DROPS ARE STILL UNTOUCHED: not one laser event added to or removed from any drop by this pass. Contrast 4.27x -> 4.38x on the cue list; non-drop lit 58.6 -> 56.1 %; authored room-dark outside the drops 34.0 -> 36.0 s. laws READY 0 failed 1 warned, 54 rows. "
              "v1.1.2 (2026-08-21, gate 8 blocker): THE ROOM LADDER. The hard-lock anchors gain the five earliest instants that survive a speaker->room->mic chain - 7.6423 / 8.4898 / 9.3344 / 10.1907 / 13.1483, each a verified `lead` lane onset promoted additively to a fingerprint landmark in the annex - and riser_start 11.8835 is retired as an anchor (measured to miss the confirm bar on four independent room realisations, and every miss holds the pre-lock chain 4.0 s). Anchor 0 (5.1129) is unchanged and is still the CLEAN seed: clean audio arms at ~5.7 s. A degraded room arms on the ladder instead of on the slam itself (v1.1.1: 16.0 s, 2.5 s after the hookA slam). The ladder is deliberately deeper than the confirm needs, because the songlock's position estimate is not always inside tol_ms and a bad-position boot has to be answered by a RE-SEED, which cannot answer before the anchor's own t + 4.0 s. No cue moved: the anchors do not touch the cue list (expanded md5 467c672183348a638c294b7efbb81c8e, unchanged; all 47 law rows unchanged). The rendered wire shifts by up to one 40 Hz frame because 13 anchors nudge the clean-audio grid clock where 9 did (sha 8fb69118152d1656 against 89c6b3ff62f9f91f; 0 faults, 0 refusals, L14 0 states over 0.05, L11 dead 0). "
              "v1.1.1 (2026-08-21, gate 8): a tall rung's companion size stab HOLDS at the cap for the whole rung (env [0, frames, 0], frames rounded up) - the v1.1 release ramp put the authored size up to 0.35 over the fixture-capped rendered one on 70 unit-frames (L14 on the wire); and under CANON the ride prices R's 211 ms replay: a tall rung ends CANON_S before the next statement (2b's EXIT 108.19 lowers the fan to y 0.62 / size 0.50 - an arch rung replayed onto it was capped to 0.31 for 8 frames) and a tall / spin statement's start is a size instant CANON_S earlier too (a 0.99 stab's replay ran onto drop 3's dotted-circle carrier 169.06 for 4 frames). v1.1 (2026-08-21, revise_popoff): the critic's P0/P1 and most P2 items applied on the wire (logs/gate/revise_popoff_report.md) - the RUNG (chop chain) as the bass's default voice, snaps on the crack, kick WALKS, round-trip stairs from the carrier's x and a sweep in three of every four drop bars; "
              "no gate pulse inside a void and no lit instant inside a canon window (drop 2 leaves canon on the kill, 2b's cut is a lit:false state, the reprise's canon ends on bar 94, drop 3's enters on beat 2 behind a static 211 ms); tall carriers at Y_TALL 0.85; the ride bed stops before every hero; the held X grows with the rank. "
              "v1.0 (2026-08-21, author_popoff): from-scratch note-resolution show in the approved Overthinker v2.2r style on the 142.000 BPM 4/4 grid; "
              "the user's direction (chop + fast-scan heavy drops, laser heavy, effects lower in Y) is the design brief. Every chop an 8th or a chain (the 150 ms floor), "
              "every flat statement at y 0.55-0.70, tall shapes at the top at their cap, every hit on its transcribed onset, DROP 2 on beat 3 of bar 26 (the analyst's headline). "
              "confirm_n 1 seeded on intro_stage2 (5.113) - the annex's 0.0374 track-start fingerprint is inside precompute's 0.49 s edge and cannot be measured - so clean audio arms before the intro's first statement (6.798), and the room ladder 9.3344 / 10.1907 / 13.1483 (v1.1.2) arms a degraded room before the first slam; "
              "four ranked drops (13.5587 / 43.1556 / 84.5441 / 162.291) plus the reprise slam (155.5304) as a 3-bar fill with the full template."),
    "profile": "party_pop",
    "authority": "exclusive",
    "bed": {"regime": "A", "level": 0.25},
    "strobe_budget_s": 36.0,
    "laser_palettes": {
        "ice":     {"c1": "blue",   "c2": "cyan",   "bed_hue_deg": 220},
        "candy":   {"c1": "pink",   "c2": "cyan",   "bed_hue_deg": 330},
        "frost":   {"c1": "blue",   "c2": "cyan",   "bed_hue_deg": 240},
        "acid":    {"c1": "green",  "c2": "yellow", "bed_hue_deg": 110},
        "hot":     {"c1": "red",    "c2": "pink",   "bed_hue_deg": 350},
        "inferno": {"c1": "yellow", "c2": "red",    "bed_hue_deg": 35},
    },
    "lanes_file": "levity_pop_off_timeline.json",
    "_lane_map": ["section table -> {transcribed lane: the laser dimension it OWNS}. A lane may drive a second dimension in alternation",
                  "(the wub answers on size OR pattern, the snare on gate OR pattern OR x, per an uneven cycle); no two lanes share one."],
    "lane_map": {
        "intro":     {"lead": "size"},
        "riser":     {"vocal": "color", "lead": "size"},
        "hookA":     {"wub": "size", "snare": "gate", "kick": "x", "vocal": "yflip", "lead": "color"},
        "starve":    {"lead": "x", "snare": "gate"},
        "drop2":     {"wub": "size", "snare": "gate", "kick": "x", "lead": "color"},
        "midbreak":  {"snare": "gate", "kick": "x", "vocal": "yflip", "wub": "size"},
        "drop2b":    {"wub": "size", "snare": "gate", "kick": "x", "vocal": "yflip", "lead": "color"},
        "breakdown": {"vocal": "size"},
        "build1":    {"snare": "gate", "kick": "x", "lead": "color", "wub": "size"},
        "build2":    {"snare": "gate", "kick": "size", "lead": "x"},
        "kill":      {"wub": "size"},
        "reprise":   {"kick": "gate", "snare": "x", "wub": "size"},
        "drop3":     {"wub": "size", "snare": "gate", "kick": "x", "vocal": "yflip", "lead": "color"},
        "outro":     {"vocal": "size"},
    },
    "grid": {
        "_": "Verbatim from the annex bpm block. 142.000 BPM constant (three independent methods agree to four decimals; residual RMS 0.37 ms over 158.9 s), 4 beats per bar, downbeat0 0.0374 s; the track is exactly 116 bars.",
        "bpm": 142.0, "downbeat0_s": 0.0374, "beats_per_bar": 4, "constant": True,
    },
    "hard_lock": {
        "_": ["The annex's fingerprint_landmarks, verbatim - including the five added on 2026-08-21 for the ROOM LOCK (7.6423 / 8.4898 / 9.3344 / 10.1907 / 13.1483, each a verified `lead` lane onset promoted to a fingerprint with its own measured spectral evidence).",
              "confirm_n 1. The annex's track-start fingerprint (0.0374) sits 0.45 s inside the file's edge and precompute cannot measure it (it needs 0.49 s of audio before an anchor), so anchor 0 is the annex's intro_stage2 (5.1129): on CLEAN audio it confirms at 0.89-0.90 against its 0.835 bar and the hard lock arms at ~5.7 s, before the intro's first authored statement (6.798).",
              "THE ROOM LADDER (gate 8 blocker). Through the speaker->room->mic chain (five RBJ biquads + pink noise at 25 dB SNR) the whole first third of the intro is unusable: its top five analyzer bands sit under the room's own noise floor (8 of 16 bands over 6 dB band SNR at 5.113 against 15 of 16 at 13.148), so 5.1129 scores 0.21-0.23 against a 0.835 bar and the OLD second anchor riser_start 11.8835 scored 0.43-0.59 against 0.620 - a MISS, and a missed anchor holds the pre-lock chain for SIG_POST_S + TIMECODE_RESEED_WINDOW_S = 4.0 s (show/director.py _tc_score phase 2), which is what put the v1.1.1 room lock at 16.0 s, 2.5 s AFTER the hookA slam.",
              "TWO clocks decide a room arm, not one. (a) THE CONFIRM: with the position believed right, the earliest instants that clear their bar on four independent room realisations are 9.3344 (0.700-0.747 / bar 0.620), 10.1907 (0.624-0.827 / 0.620) and 13.1483 (0.861-0.908 / 0.672); anchor 0's miss releases the chain at 5.1129 + 4.0 = 9.11 s, so the ladder arms a room at ~9.2-9.9 s. (b) THE RE-SEED: the songlock's own position estimate is NOT always inside tol_ms - measured at +15 ms on one real-server boot and +229 ms on another - and a position that far out makes EVERY confirm miss, because the confirm scan is only +-tol and, when the belief runs AHEAD, the anchor's evidence has not even reached the ring at the instant the confirm is first askable. The only correction is the re-seed, and it cannot answer before the anchor's own t + 4.0 s. So a bad-position boot is bounded by the EARLIEST room-capable instant in the file, not by the strongest one: hence the rungs at 7.6423 (its re-seed answers at 11.64) and 8.4898 (12.49) in front of 9.3344 (13.33). Measured on the real server: with the ladder starting at 9.3344 the three room boots armed 9.93 / 9.89 on the good-position boots and 13.21 on the +229 ms one; the two extra rungs are what bring that third case under 13.0 s. WITH the full ladder, three fresh room boots on the same WAV arm at 9.250 / 9.276 / 9.300 s, all three on rung 7.6423 (score 0.631-0.645 against its 0.622 bar, offsets -20 / -40 / -60 ms), 4.3 s before the slam, 0 cues on an unconfirmed position; clean audio is unchanged at 5.727 s on anchor 0 (2408 of 2436 cues).",
              "riser_start 11.8835 is NOT an anchor any more: it is measured to miss in a room on all four realisations (0.432-0.589 against 0.620) and each miss costs the chain 4 s. It remains a verified landmark and the riser section boundary.",
              "Each later anchor is a unique event (the first sub, the half-bar drop out of a 1.5-bar void, the 145 ms sub notch, the low-pass slam, the only near-silence, the bar-97 full scale, the sub kill under a playing top)."],
        "confirm_n": 1, "tol_ms": 60,
        "anchors": [
            {"t": 5.1129, "feature_note": "intro_stage2 (annex landmark, bar 4 +5 ms; NOT a fingerprint landmark - the annex's track-start fingerprint at 0.0374 is 0.45 s inside the file's edge, which precompute cannot measure): the E3 stab pattern DOUBLES - broadband 2 ms RMS half-rise, mix 300-3500 Hz -23.4 -> -10.6 dBFS, air 8-16 kHz per-bar 5.7 -> 13.4 dB - the first broadband step of the track, before the intro's first authored statement (6.798). THE CLEAN SEED: 0.89-0.90 against its 0.835 bar on clean audio (lock at ~5.7 s); through a room chain it scores 0.21-0.23 and misses, which releases the chain to 9.11 s"},
            {"t": 7.6423, "feature_note": "INTRO STAB ON BAR 5 BEAT 3 (fingerprint landmark added 2026-08-21 for the room lock; verified `lead` onset, agree 3/3, conf HIGH, z 32.77, step_db +10.2): broadband 20 ms RMS -23.0 -> -13.2 dBFS, 300-3500 Hz +9.3 dB, 3.5-8 kHz +19.9 dB, 8-16 kHz +19.3 dB, <150 Hz under -74 dBFS. THE ROOM LADDER'S FIRST RUNG - the earliest instant of the track that can answer at all through a room chain (0.628 / 0.623 / 0.459 / 0.554 against a 0.622 bar on four noise realisations), and therefore the one that bounds the arm time when the songlock's position is further out than tol_ms and the correction has to come from a RE-SEED; clean 0.966"},
            {"t": 8.4898, "feature_note": "INTRO STAB ON BAR 6 (fingerprint landmark added 2026-08-21 for the room lock; verified `lead` onset, agree 3/3, conf HIGH, z 15.71, db 41.4 - the loudest stab of the intro, step_db +10.8): broadband -21.8 -> -12.9 dBFS, 300-3500 Hz +8.6 dB, 8-16 kHz +18.6 dB; 9 of 16 analyzer bands clear 6 dB band SNR through the room chain. The ladder's second rung: 0.651 / 0.683 / 0.452 / 0.574 against a 0.620 bar; clean 0.975"},
            {"t": 9.3344, "feature_note": "INTRO STAB ON BAR 6 BEAT 3 (fingerprint landmark added 2026-08-21 for the room lock; verified `lead` onset, agree 3/3, conf HIGH, z 10.22, step_db +9.5): broadband 20 ms RMS -19.2 -> -12.7 dBFS, 300-3500 Hz +7.5 dB and 8-16 kHz +17.2 dB over the 190 ms either side while <150 Hz stays at -76 dBFS. THE ROOM SEED: the earliest instant in the file that clears its confirm bar through the room chain on four independent noise realisations (0.700 / 0.742 / 0.747 / 0.745 against 0.620); clean 0.984"},
            {"t": 10.1907, "feature_note": "INTRO STAB ON BAR 7 (fingerprint landmark added 2026-08-21 for the room lock; verified `lead` onset, agree 2/3, conf MED, z 4.92, +12.5 ms off the downbeat): broadband -19.4 -> -15.6 dBFS, <150 Hz +7.4 dB, 8-16 kHz +13.9 dB; 10 of 16 analyzer bands clear 6 dB band SNR through the room chain. The room ladder's second rung: 0.723 / 0.752 / 0.624 / 0.809 against 0.620; clean 0.989"},
            {"t": 13.1483, "feature_note": "VOID-1 STAB, 410 ms BEFORE THE FIRST SLAM (fingerprint landmark added 2026-08-21 for the room lock; verified `lead` onset, agree 2/3, conf MED, z 6.90): the riser has filled the spectrum - 15 of 16 analyzer bands clear 6 dB band SNR through the room chain, against 8 at 5.113 and 11 at 11.8835. The most room-robust instant in the first 13.5 s: 0.908 / 0.884 / 0.861 / 0.881 against a 0.672 bar; clean 0.982"},
            {"t": 13.5587, "feature_note": "FIRST SUB IN THE TRACK: <150 Hz median -64.5 dBFS across the whole intro, -10.8 dBFS immediately after; the transition inside 20 ms, the raw waveform to full scale at 13.5579 - a +54 dB low-band regime change with 13.5 s of nothing before it"},
            {"t": 43.1556, "feature_note": "HALF-BAR DROP OUT OF A 1.5-BAR SUB VOID: <150 Hz at -54.6 dBFS median for 2.26 s, then |y| 0.34 -> 1.0 inside 6 ms; the ONLY major impact not on a bar line (beat 3 of bar 26)"},
            {"t": 84.5441, "feature_note": "145 ms TOTAL SUB VOID INTO A SLAM: <150 Hz -38.2 dBFS at 84.400, -66.6 at 84.520 (the deepest low-band floor between 13.6 and 188.5 s), then -5.5 dBFS 40 ms later"},
            {"t": 152.15, "feature_note": "LOW-PASS SLAM, mel-novelty GLOBAL MAXIMUM: 300-4000 Hz -16.3 -> -27.9 dBFS and >6 kHz -23.9 -> -33.1 inside 20 ms WHILE <150 Hz RISES -13.0 -> -6.6 - the only instant where the top collapses and the bottom gains at once"},
            {"t": 160.7748, "feature_note": "THE ONLY NEAR-SILENCE BETWEEN 13.6 AND 188.5 s: broadband 20 ms RMS below -35 dBFS for 46 ms, floor -54.9 dBFS, inside the one-bar void before drop 3"},
            {"t": 162.291, "feature_note": "FULL SCALE EXACTLY ON BAR 97 at the end of a one-bar void (<150 Hz median -44.8 dBFS); broadband -14.2 -> -2.8 dBFS; a 1.30 s solo vocal ends 141 ms earlier"},
            {"t": 188.49, "feature_note": "SUB KILL WHILE THE TOP PLAYS ON (bar 112.5): <150 Hz -8.7 -> -36.7 dBFS across 50 ms while broadband holds -5 dB for another 60 ms; the 2 s low-band step is -40.92 dB, the largest negative in the file"},
        ],
    },
    "sections": [
        {"name": "intro", "kind": "intro", "from": B(0), "to": T(11.8835), "note": "v1.2 DYNAMIC RANGE: the E3 synth cadence, no sub (0.037-11.88). The show OPENS DARK - an authored `lit: false` on the first frame - and the lasers sit out FIVE BARS while the bed alone carries the cadence; ONE thin cyan liquid line arrives at 8.4898 (a verified lead onset, the room ladder's second anchor) and holds two bars into the riser. 0.14 laser ev/bar, 5.00 bars of room-dark - the longest rest in the show"},
        {"name": "riser", "kind": "build", "from": T(11.8835), "to": T(V1), "note": "bar 8 (annex): one bar of noise riser + the vocal pickup 12.75 - the line splits into a short-line pair, white stab on the pickup, void on beat 4"},
        {"name": "void1", "kind": "void", "from": T(V1), "to": T(T1), "note": "one beat of void ending AT the first sub (13.5587)"},
        {"name": "hookA", "kind": "drop", "rank": 1, "from": T(T1), "to": B(24), "note": "MOVERS: SILHOUETTE 0.04 with the PRISM (prism_rake) for ALL 16 BARS - v1.2.1 routes every mid-drop `movers.program` cue through the drop policy, so the ride bed can no longer overwrite the device (v1.2 lost the prism at 27.08). HOOK A / DROP 1 (vocal-led, 16 bars, the 1/8 wobble): white X on the low fan -> PINK; family THE BOXES; the sub restart (27.08) on two stacked rectangles with the lead walking the pair; the hero X at hookA_p3 (33.84)"},
        {"name": "starve", "kind": "build", "from": B(24), "to": T(V2), "note": "pre-drop starve (40.598): sub void + white-noise riser - the pair converges, blue -> cyan under a white stab, the lead 8ths ladder the x, burst on the last ghost, then the void"},
        {"name": "void2", "kind": "void", "from": T(V2), "to": T(T2), "note": "the void ending AT the half-bar-early slam (43.1556)"},
        {"name": "drop2", "kind": "drop", "rank": 2, "from": T(T2), "to": B(42), "note": "MOVERS: OFF (dim 0.0 - the heads are dark for the whole drop; the programs keep the yokes moving). DROP 2 (main, instrumental, 16.5 bars): white X on the crossed dot row -> GREEN, the cross HELD through beat 1; family THE DOT FIELD - the scan drop: radar sweeps, wipe-throughs, canon rows, the one-beat kill + re-hit at 54.12, the crossed rows hero"},
        {"name": "midbreak", "kind": "build", "from": B(42), "to": T(V2B), "note": "v1.2 mid break (71.023): the vocal over thinned bass. THE GRADIENT PLANE - the short-line pair recoloured as a seg16 gradient with a slow forward flow, one two-bar size breath, one statement change, then 1.12 BARS OF ROOM-DARK through bar 45. Bar 46 DRIFTS (x 0.38 -> 0.50 and back, 1 byte a frame) where v1.2 answered a calm body bar with the drop's own stepped-x voice. The tick layer runs only over bars 48-49 (the approach): the kick rolls as x round trips + alternating gate chops, the white stabs, the contraction, the pre-hit flash and the void. Body 0.70 laser ev/bar against a cap of 3.0 (was 7.62)"},
        {"name": "void2b", "kind": "void", "from": T(V2B), "to": T(T2B), "note": "the 145 ms total sub void (84.399-84.544) widened to the L8 floor, ending AT the slam"},
        {"name": "drop2b", "kind": "drop", "rank": 3, "from": T(T2B), "to": B(66), "note": "MOVERS: SILHOUETTE 0.04 with the GOBO RING, and in v1.2.1 the ring is REAL: `gobo_scatter` (scatter travel + rank 21's _GOBO_RING, stepped every 2 bars, adopted per head only in that head's own dark frame). v1.2 named `scatter_chase`, which writes set_gobo('open') / set_prism(False) unconditionally, so the pass carried NEITHER device. DROP 2b (16 bars): pre-hit flash -> white X on the low fan -> RED + the DOUBLE ARCH bloom HELD through the 2-bar hole, un-crossing on the bar-53 fill; family THE ARCS; the spun arch hero, the re-hit at 98.07 out of the dip, canon + the seg16 river, the exit contracts into the filter"},
        {"name": "breakdown", "kind": "breakdown", "from": B(66), "to": B(74), "note": "filtered decay (111.593): the lasers cut with the filter for 6.8 s; one liquid coarse dashed circle arrives at the breakdown floor (118.354), DRAWS IN AND BREATHES in one continuous CH8 gesture (0.26 -> 0.40 over 8 frames, held 46, contracting back over 60 at 0.6 bytes a frame), RESTS for the voice from the bar-72 line (121.727, a `lit: false` STATEMENT) and RETURNS smaller (0.34) for the last phrase at 123.757. v1.2 promised that rest in this note and never wrote it: 214 consecutive bit-identical frames, the longest lit freeze in the show"},
        {"name": "build1", "kind": "build", "from": B(74), "to": B(82), "note": "v1.2 build 1 (125.111): THE PLANE - a seg16 gradient line pair low in the band, a two-bar size breath, a two-bar x drift, one yflip cut and THE SLOW TURN (a half turn over 1.25 bars at 0.47 half-turns/s, the slow end of the measured band, sized 0.30 for the worst deviation so nothing pumps) - v1.2.1 runs it at 27 ramp steps of 78 ms, 4.9 bytes of CH10 each, where v1.2's registry default of 8 put 18 bytes (25.5 degrees) on one frame four times a second and the calm gesture read as a ratchet. Then 1.25 BARS DARK, authored as a `lit: false` STATEMENT so the wire holds the full 2.1075 s, ending at build1_stage2. Bars 80-81 are the approach and keep their ride, wipe, white stabs and lead flashes. Body 1.50 laser ev/bar against a cap of 3.0 (was 8.25); the 16 off-beat x nudges are gone"},
        {"name": "build2", "kind": "build", "from": B(82), "to": B(90), "note": "v1.2 build 2 / pre-drop plateau (138.629): the beam fans still densify (fan -> dashed -> finer -> even finer) but on FOUR statements, one aperture hit, one two-bar breath, two yflip cuts, three colour words, three scans and a solo - and A WHOLE BAR OF ROOM-DARK before the 16th roll (v1.2.1: a `lit: false` STATEMENT, not a timed step - the wire was truncating it). Bars 88-89 keep every 6 Hz burst, every white stab and the 16th-snare x scan; bar 89's second scan is replaced by a FAN BOUNCE x4 (the pulse, 10.1 bytes of CH14 at 1.49 bytes/frame on the flat fan). Body 2.83 laser ev/bar against a cap of 3.0 (was 12.00 - the build WAS the drop)"},
        {"name": "kill", "kind": "build", "from": B(90), "to": T(VOX), "note": "the LOW-PASS SLAM (152.15): the beams sink and narrow as the top collapses, to kill_vox_only (153.84)"},
        {"name": "voidR", "kind": "void", "from": T(VOX), "to": T(TR), "note": "kill_vox_only (153.84): black with the bed on the instant; the 2-beat void ending AT the reprise slam"},
        {"name": "reprise", "kind": "fill", "from": T(TR), "to": T(VOID3), "note": "MOVERS: OFF (dim 0.0). the REPRISE (155.5304, the largest RMS step in the file; 3 bars): the full template in GREEN (drop 2's colour) on THE BLADES - chop chains on the 1/8 bass of bar 93, the 16-kick roll of bar 94 chopped on alternating heads at 16ths with the x ladder over it, black on the last kick"},
        {"name": "void3", "kind": "void", "from": T(VOID3), "to": T(T3), "note": "the final void bar (160.61): the top collapses - lasers black on it, the 46 ms silence (160.775) inside, the solo vocal on the triangle, the 2-beat void ending AT drop 3"},
        {"name": "drop3", "kind": "drop", "rank": 4, "from": T(T3), "to": T(END_T), "note": "MOVERS: SILHOUETTE 0.04, TWO devices - the PRISM (prism_rake) from the slam and the GOBO RING (gobo_scatter) from bar 104 under the arpeggio: escalation by vocabulary on the bed as well as the beams, and the only drop that gets both; the ride pulse of bar 8 is two FAN BOUNCES on the bass notes. DROP 3 (final, 15.5 bars + the sub kill and the last hit): pre-hit flash -> white X -> YELLOW; family THE DOTTED POLYGONS; canon for 8 bars, the lead arpeggio as x ladders, the spun circle hero, the seg32 gradient callback, the four-stab exit on the last hits, black WITH the sub kill (188.49 - the music's own 2-beat gap, the one authored dark the wire gate counts against the drop), the yellow re-hit on the last hit (189.333), dark"},
        {"name": "outro", "kind": "outro", "from": T(END_T), "to": T(FILE_END), "note": "the voice over the decay: lasers dark, the bed fades on the vocal, all out before the hard edit"},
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
# S0  INTRO  bars 0-7  (the E3 synth cadence, no sub)  palette ice (blue / cyan)
# ══════════════════════════════════════════════════════════════════════
STAGE2 = 5.1129                       # intro_stage2: the stab pattern doubles (bar 3 +5 ms)
STAGE3 = 6.798                        # intro_stage3: the low band steps +12 dB (still no sub)
LINE0 = 8.4898                        # bar 5 (a verified `lead` onset, room-ladder anchor 2): the FIRST light of the show
RISER = 11.8835                       # riser_start (bar 7 +15 ms): one bar of noise riser
PICKUP = 12.748                       # the vocal pickup, 0.81 s before the first sub
state(T(0.010), "v1.2 DYNAMIC RANGE: the show OPENS DARK, and the darkness is AUTHORED - a `lit: false` statement on the first frame (before bar 0, so it costs the intro's 0.5 ev/bar cap nothing) instead of an absence the validator had to assume lit. Every laser rest in this show is now a written choice, not a gap",
      unit="both", lit=False)
state(T(LINE0), "THE FIRST LIGHT OF THE SHOW, at 8.4898 - FIVE BARS in (a verified `lead` onset, the same instant the room ladder anchors on). Before it: nothing but the bed. The direction licenses the lasers OFF for whole quiet passages, and the E3 synth cadence is one - so the intro carries 5.0 bars of authored room-dark and then ONE thin CYAN LIQUID LINE, LOW (y 0.55), size 0.26, wave 0.12, unison, held two bars into the riser. One statement, no ticks, no gestures",
      unit="both", lit=True, pattern="line", color="c2", size=0.26, x=0.5, y=Y_LOW,
      wave=0.12, flow=0.0, yflip=0, symmetry="unison", palette="ice")
# v1.2.1 P2-4 DECLINED, with the measurement. The critic reports this line as
# "y 0.625, wave 0 - the one frozen picture with nothing moving at all". It
# dry-renders as CH14 21 (y 0.55) and CH15 39: `wave` 0.12 is a LIVE internal
# X-gear, the same free-running texture the same review credits in the
# breakdown circle ("the room sees a slowly drifting circle rather than a
# dead image"). And a fourth laser event is not available: L4 caps the intro
# at 0.50 laser ev/bar = 3 events over 7.01 bars, and TWO of the three are
# L3's own `lasers.cue authored` + `dim 1.0` pins at bar 0. A size breath
# here reads 0.57/bar and fails L4.
cue(B(0), "bed: movers silhouette behind the booth (pose sky) under the synth", "movers", "pose", {"name": "sky"})
cue(B(0), "bed: movers ambient wash under the pose", "movers", "program", {"name": "ambient_wash"})
cue(B(0), "bed: ceiling starfield - a still sky under the cadence", "ceiling", "program", {"name": "starfield"})
pattern(B(0), "bed: movers breathe 0.06-0.16 per 2 bars under the cadence (a silhouette, not a look)",
        "movers", 2, 4, {"dim": {"base": 0.06, "hit": 0.16, "steps": bars_str("x---------------", "5---------------")}},
        vary={"cycle": ["A", "B", "A", "B"], "B": {"lanes": {"dim": {"steps": bars_str("7---------------", "x---------------")}}}})
pattern(B(0), "bed: ceiling breathes per 2 bars, low", "ceiling", 2, 4, {"dim": {"base": 0.06, "hit": 0.14, "steps": bars_str("x---------------", "4---------------")}})
onset_lane(B(0), "bed: the triangle flickers on every E3 stab (lead lane, 2 per bar)", "triangle", 7, "lead", {"dim": {"base": 0.05, "hit": 0.20, "steps": "x"}})
cue(T(STAGE2), "bed: the ceiling swells once on intro_stage2 (5.113, the stab pattern doubles)", "ceiling", "step", {"dim": "dim", "value": 0.22, "dur_ms": 600})
cue(T(STAGE3), "bed: the movers open to the bed level once on intro_stage3", "movers", "step", {"dim": "dim", "value": 0.25, "dur_ms": 600})
for b in range(0, 7):
    plan(b, section="intro",
         statement={0: "DARK - an authored `lit: false` on the first frame, not an absence", 5: "8.4898 THE FIRST LIGHT: one cyan LIQUID LINE, low (y 0.55), 0.26, held to the riser"}.get(b, "dark" if b < 5 else "line held"),
         ticks="-", gestures={5: "-"}.get(b, "-"),
         bed="movers sky silhouette breathing 0.06-0.16; ceiling starfield breathing, a swell on intro_stage2 (5.113); triangle flickers on every E3 stab",
         why="v1.2 DYNAMIC RANGE: the intro is a PAD, so the lasers sit it out. FIVE BARS of authored room-dark (0.037 -> 8.490) with the bed alone carrying the E3 cadence, then ONE statement - a single thin line, low, liquid, no tick and no gesture behind it - for the last two bars. 0.43 laser ev/bar against the drops' 10.5: the room learns what quiet looks like before it is asked to hear a drop")

# ══════════════════════════════════════════════════════════════════════
# S0b RISER  bar 7 (11.8835 -> the void 13.136)   build
# ══════════════════════════════════════════════════════════════════════
state(T(RISER), "riser_start (11.8835, +15 ms on bar 8): the line divides into a SHORT-LINE PAIR (line class, the verified chop in the light) MIRROR x 0.35, BLUE, size 0.30, y 0.62",
      unit="both", lit=True, pattern="short_line", symmetry="mirror", x=0.35, color="c1", size=0.30, y=Y_FLAT, wave=0.0)
# P1-2: R draws every asymmetric shape UPRIGHT - an explicit room angle 0 on R (under mirror the engine's complement would be CH10 127 = 180 deg), pinned in the riser statement's own frame (v1.0 pinned it inside void 1, so the riser's mirrored pair drew R inverted for 50 frames); no later `both` statement writes `angle` (the builder refuses one)
state(T(RISER + 0.0005), "P1-2: the RIGHT unit draws every asymmetric shape UPRIGHT - explicit room angle 0 on R, in the same frame as the first MIRROR statement (the intro's cap of 0.5 laser events per bar has no room for it at bar 0)", unit="R", angle=0.0)
pattern(T(RISER), "the riser: the pair swells 0.30 -> 0.56 over the bar (a size ladder on the noise riser)", "lasers", 0.75, 1,
        {"size": {"unit": "both", "base": 0.30, "hit": 0.56, "env": [0, 4, 2], "steps": "2..4..6..8.."}}, grid=16)
lstep(T(PICKUP), "THE VOCAL PICKUP (12.748, 0.81 s before the first sub): WHITE stab, 4 frames - the voice is announced", "color", "white", 100, onsets="vocal")
yflip_cut(T(PICKUP), "... and the voice CUTS the picture: YFLIP, 300 ms", 1, 300, onsets="vocal")
gesture(T(on("lead", 7, 10)), "the last synth stab (12.936): CYAN stab, 4 frames", "color_snap", color="c2", frames=4)
void_bed(V1, T1, "hookA")
lstep(T(V1), "THE VOID before DROP 1: beat 4 of bar 7 (13.136 -> 13.5587, one beat), ending AT the first sub (the white hit's own lit 1.0 re-lights)", "lit", 0, round((T1 - V1) * 1000.0, 1))
cue(T(RISER - 0.04), "bed: ceiling charge (the riser program)", "ceiling", "program", {"name": "charge"})
cue(T(RISER - 0.04), "bed: movers crossover under the riser", "movers", "program", {"name": "crossover"})
pattern(T(RISER), "bed: movers step 0.25 -> 0.10 across the riser bar (the approach subtracts)", "movers", 1, 1,
        {"dim": {"base": 0.10, "hit": 0.25, "steps": "x-------4-------"}})
pattern(T(RISER), "bed: ceiling 0.25 -> 0.10 across the riser bar", "ceiling", 1, 1, {"dim": {"base": 0.10, "hit": 0.25, "steps": "x-------4-------"}})
cue(T(PICKUP), "bed: the triangle answers the vocal pickup", "triangle", "step", {"dim": "dim", "value": 0.25, "dur_ms": 200})
plan(7, section="riser", statement="11.8835 riser_start: SHORT-LINE PAIR mirror x 0.35, blue, 0.30 -> 0.56 (the size ladder); VOID from beat 4 (13.136)",
     ticks="size ladder on the riser; white stab + yflip cut on the vocal pickup 12.748; cyan stab on the last synth stab", gestures="white stab, cyan stab, VOID (bed dark as state + blackout)",
     bed="movers crossover 0.25 -> 0.10; ceiling charge 0.25 -> 0.10; triangle on the pickup; void = all three dark",
     why="bar -1: one bar of noise riser, authored as the brief's approach - the picture divides and swells, white is a stab not a colour, the pickup vocal gets its own flash, then one beat of VOID so the first sub has something to arrive out of")

# ══════════════════════════════════════════════════════════════════════
# HOOK A / DROP 1  bars 8-23  rank 1   palette candy (c1 pink, c2 cyan)   family THE BOXES
# ══════════════════════════════════════════════════════════════════════
SZ_UP = [0.74, 0.80, 0.86, 0.92, 0.97]                    # a flat carrier pumps UP
SZ_UP9 = [0.71, 0.75, 0.79, 0.83, 0.87, 0.90, 0.93, 0.96, 0.99]
SZ_DN9 = [0.45, 0.43, 0.41, 0.39, 0.37, 0.35, 0.32, 0.29, 0.26]
SZ_DN9H = [0.42, 0.40, 0.38, 0.36, 0.34, 0.32, 0.30, 0.28, 0.26]                 # a tall carrier at Y_TALL (cap 0.42) pumps DOWN
SZ_DN = [0.42, 0.38, 0.34, 0.30, 0.26]                    # a tall carrier at the cap 0.50 pumps DOWN
SH1 = {"wub": ["wide_rectangle", "line_of_squares", "four_squares"], "snare": "square_with_vertices"}
SH1_B = {"wub": ["line_of_squares", "picture_frame", "four_squares"], "snare": "square_vertices"}        # over the wide-rectangle carrier: no flat fan at a tall carrier's height (P2-1)
SH1_C = {"wub": ["wide_rectangle", "four_squares", "line_of_squares"], "snare": "square_with_vertices"}
SH1_H = {"wub": ["wide_rectangle", "line_of_squares", "picture_frame"], "snare": "square_vertices"}
state(T(T1 - B16), "DROP 1 scene, built BEHIND the void: CROSSED FAN PAIR (edge 51 - flat, so it can slam at size 1.0 LOW at y 0.70), CYAN, size 0.66 (the short_line -> fan change hides here)",
      unit="both", lit=True, pattern="fan", color="c2", size=0.66, x=0.25, y=Y_MID, wave=0.0, flow=0.0,
      yflip=0, symmetry="crossed", palette="candy")
gesture(T(T1), "IMPACT DROP 1 (13.5587 - the first sub in the track, +54 dB): WHITE crossed hit, 4 LIT frames, size 1.0 on the LOW fan pair (y 0.70)", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T1 + 0.100), "+100 ms: COLOUR SNAP - PINK arrives (the intro was blue / cyan / white); the statement leaves CROSSED for MIRROR x 0.75 (the same bytes as the held X) so the un-cross can ramp; the fan settles to the ride aperture 0.35 (the cap at y 0.70: every box chop inherits a safe size; the bass pumps it UP to 0.97)",
      unit="both", color="c1", symmetry="mirror", x=0.75, size=RIDE_AP)
uncross(T(T1 + 0.150), "r1: the cross is NOT held - UN-CROSS from +150 ms over one beat (0.40 span; 8 ramp steps of 53 ms, the 2-frame floor): L 0.75 -> 0.35 while R 0.25 -> 0.65, the X opens into a pair", beats=1.01, span=0.40,
        land_label="the un-cross lands: MIRROR x 0.35 (the ramp's end, no jump)")
# v1.1 (P2-3 / P2-4): no stairs in bar 1 - the un-cross IS bar 1's x word (v1.0 threw the pair to x 0.06 one frame after the ramp landed, and the burst rode the ladder)
pchop(T(on("wub", 8, 7.9)), "bar 1 (r1): the family announced - the first SHAPE CHOP of the show: fan -> WIDE RECTANGLE (THE BOXES) on the wub at 14.393, an 8th", "wide_rectangle", onsets="wub")
burst(T(on("snare", 8, 7.9)), "beat 3 - THE SNARE (14.396): 8 Hz gate stab for 375 ms (3 cycles) on the held fans")
yflip_cut(T(on("kick", 8, 11.9)), "beat 4 word (T6): YFLIP CUT on the kick at 14.811 - the fans flip for 300 ms (CH12, bench-verified clean)", 1, 300, onsets="kick")
black(T(on("snare", 8, 14.6)), "and-of-4: BLACK STAB, 3 frames, on the pickup snare at 15.102")
hand_stabs(8, [(5.9, "wub", 0.86), (6.6, "wub", 0.90), (10.4, "wub", 0.92), (11.9, "wub", 0.97)],
           "bar 1 of DROP 1: the bass owns the aperture - every wub pumps the low fan UP")
bar1_bed(T1, "hookA", "crossover", "shockwave", pal="candy")
# the ride, bars 9-23
state(T(on("kick", 9, 1.9)), "statement bar 2 (on the kick 15.588): CARRIER A - the FAN PAIR wide, x 0.25 (position every 2 bars), y 0.70 at the ride aperture 0.35, pink", unit="both", x=0.25, size=RIDE_AP, y=Y_MID)
stairs_rt(T(tb(9, 4)), "gesture bar 2 beat 2: ROUND-TRIP STAIRS - the pair converges through centre (0.25 -> 0.75) and re-opens")
onset_lane(B(9), "VOCAL -> YFLIP: the rap cadence CUTS the picture - the flip lands on one syllable in eight and UNFLIPS on the next (its own hold: bars 9-15; P2-6: the dead `0` steps are gone - in onset mode a step holds exactly to the next onset)",
           "lasers", 7, "vocal", {"yflip": {"unit": "both", "steps": "x..........."}})
state(T(on("kick", 10, 0)), "statement bar 3 (16.94, the 1/8 wobble starts): x 0.30", unit="both", x=0.30)
wipe(T(on("snare", 10, 6)), "gesture bar 3 (the snare at 17.57): WIPE-THROUGH at the measured 0.6 span - the fans travel THROUGH each other (L to house right, R to house left)", beats=1.01, span=0.6)
black(T(on("snare", 10, 6) + 1.01 * BEAT - 0.03), "bar 3: black stab (3 frames) hides the wipe's snap back")
CUES[-1]["_auto"] = True
stairs_rt(T(on("kick", 11, 2)), "gesture bar 4 (the kick at 18.83): ROUND-TRIP STAIRS - the pair converges through centre (0.30 -> 0.80) and re-opens")
SWB1 = on("kick", 12, 0)
state(T(SWB1), "statement bars 5-6 (20.32): CARRIER B - the WIDE RECTANGLE (THE BOXES as the carrier for two bars) at Y_TALL 0.85 at its cap 0.42 (P1-3 b: 0.15 of the band off the ceiling for 8 % of size), x 0.36, pink - the bass pumps it DOWN (a same-family swap in the light)",
      unit="both", pattern="wide_rectangle", size=TALL_AP, y=Y_TALL, x=0.36)
stairs_rt(T(tb(12, 8)), "gesture bar 5 beat 3: ROUND-TRIP STAIRS - the rectangles converge through centre (0.36 -> 0.86) and re-open")
gesture(T(on("snare", 13, 4)), "bar 6 (the snare at 22.43): R SOLO half a beat (L dark) - the stereo alternation", "solo", unit="R", beats=0.5)
SWA1 = on("kick", 14, 0)
state(T(SWA1), "statement bars 7-8 (23.70, the wobble again): COLOUR EVENT - CYAN; back to the FAN PAIR x 0.42 at y 0.70 (0.35) - the full stabs return", unit="both", color="c2", pattern="fan", x=0.42, y=Y_MID, size=RIDE_AP)
wipe(T(on("snare", 14, 8)), "gesture bar 7 (the snare at 24.54): WIPE-THROUGH 0.55 (0.42 + 0.55 = 0.97)", beats=1.01, span=0.55)
black(T(on("snare", 14, 8) + 1.01 * BEAT - 0.03), "bar 7: black stab hides the wipe's snap back")
CUES[-1]["_auto"] = True
stairs_rt(T(tb(15, 7.5)), "bar 8 (the fill): ROUND-TRIP STAIRS under the 16th roll - the pair converges through centre (0.42 -> 0.92) and re-opens, landing on its own x as the stack arrives")
SWC1 = on("kick", 16, 0)
state(T(SWC1), "statement bars 9-10 (27.08, hookA_p2 - the sub line restarts, the kit drops out): CARRIER C - TWO WIDE RECTANGLES stacked (a tall shape at Y_TALL 0.85, cap 0.42) UNISON x 0.50, PINK; the 1/8 bass pumps them DOWN and the LEAD's 8ths PAN the stack across the room",
      unit="both", pattern="two_wide_rectangles", symmetry="unison", x=0.50, size=TALL_AP, y=Y_TALL, color="c1")
onset_walk(SWC1 + 0.05, tb(17, 3.9), "lead", "tick bar 9: the LEAD PANS the stack - the melody's 8ths step it 15 bytes along a round trip with rests (the scan on the melody's own line; P1-1: an exact-count walk that ends on the statement's x)", rel="cfc.4..4.")
onset_walk(tb(17, 9), tb(18) - 0.02, "lead", "tick bar 10 beat 3: the LEAD pans the stack once more (one step, a rest each side), landing on the split", rel=".c.")
gesture(T(on("lead", 17, 8)), "bar 10 (the lead at 29.62): CYAN stab, 4 frames", "color_snap", color="c2", frames=4)
yflip_cut(T(on("lead", 17, 4)), "bar 10 (the lead at 29.19): YFLIP CUT, 400 ms", 1, 400, onsets="lead")
split(T(on("kick", 18, 0)), "bar 11 (30.46, the kick returns): SPLIT - the one stack divides, L slides to 0.90 and R to 0.10 in a beat (0.4 span; unison is the only symmetry that allows the per-unit macro)", beats=1.0, span=0.4)
black(T(on("kick", 18, 0) + BEAT - 0.03), "bar 11: black stab hides the split's snap back")
state(T(on("kick", 18, 0) + BEAT), "statement bars 11-12: back to MIRROR x 0.30 - the stacked rectangles become a pair", unit="both", symmetry="mirror", x=0.30)
stairs_rt(T(tb(19, 7.6)), "bar 12 (the fill roll): ROUND-TRIP STAIRS under the 16th snares - the pair converges through centre (0.30 -> 0.80) and re-opens, landing as the hero X arrives")
HERO1 = tb(20)
state(T(HERO1), "HERO bars 13-16 (33.84, hookA_p3 - the drums thicken to straight 8ths): the CROSSED X on the WIDE FAN (geo 158) at the hero height 0.85 at the aperture 0.41 (flat: the bass pumps it to 0.97), PINK; bed ducks",
      unit="both", pattern="wide_fan", symmetry="crossed", x=0.25, size=HERO_AP, y=Y_HERO, color="c1")
hide_black(T(HERO1), "bar 13: 3-frame black ON the hero instant - the pair at 0.30 becoming the crossed X (L +57 bytes) is a cut, and the cut hides here (P2-5)")
burst(T(on("snare", 20, 8)), "bar 13 (the snare at 34.68): 8 Hz burst 375 ms on the X")
gesture(T(on("snare", 21, 12)), "bar 14 (the snare at 36.79): R SOLO half a beat on the X", "solo", unit="R", beats=0.5)
state(T(on("kick", 22, 0)), "statement bars 15-16 (37.22): COLOUR EVENT - CYAN on the X (the 4-bar colour event)", unit="both", color="c2")
burst(T(on("snare", 22, 8)), "bar 15 (the snare at 38.06): 8 Hz burst 375 ms")
state(T(on("kick", 23, 13)), "bar 16 (the kick at 40.28, the approach): the X NARROWS to 0.30 - the room gets smaller before the starve", unit="both", size=0.30)
yflip_cut(T(on("vocal", 23, 4.27)), "bar 16 (the vocal at 39.361, lvl 1.0 - the last line before the starve): YFLIP CUT on the X, 300 ms (the wire was still for 0.95 s here)", 1, 300, onsets="vocal")
X1 = list(X_LANES) + [(SWC1 - 0.02, SWC1 + 0.06)]
G1 = [(on("snare", 8, 7.9), on("snare", 8, 7.9) + 0.40), (on("snare", 20, 8), on("snare", 20, 8) + 0.40), (on("snare", 22, 8), on("snare", 22, 8) + 0.40)]
W1 = emit_ride("hookA", tb(9), tb(24) - 0.155, sizes=SZ_UP, x_busy=X1,
               quiet_kick=0.40, quiet_wub=0.20, quiet_snare=0.45, budget=98, snare_cycle="cpxcp", wub_cycle="pps", punch=(0.18, -0.18, 0.22, -0.16),
               gate_busy=G1,
               shapes=[(tb(9), SWB1, SH1), (SWB1, SWA1, SH1_B), (SWA1, SWC1, SH1), (SWC1, HERO1, SH1_C), (HERO1, tb(24), SH1_H)],
               size_override=[(SWB1, SWA1, SZ_DN), (SWC1, HERO1, SZ_DN)])
emit_rests("hookA", tb(9), tb(23), W1, solo_first="L", prefer_solo=True,
           avoid=[(tb(8), tb(9, 1)), (SWB1 - 0.1, SWB1 + 0.3), (SWC1 - 0.1, SWC1 + 0.3), (HERO1 - 0.1, HERO1 + 0.5), (on("kick", 18, 0) - 0.1, on("kick", 18, 0) + 0.5)])
ride_bed(9, 11)
hero(HERO1, tb(24) - 0.02, "the crossed X on the wide fan, bars 13-16", led="depth_wave")
cue(B(12), "bed: movers ping-pong under the boxes", "movers", "program", {"name": "ping_pong"})
cue(B(11, 8), "bed: ceiling row_tide (program change every < 4 bars: 3.5 bars after the slam's shockwave)", "ceiling", "program", {"name": "row_tide"})
cue(B(14), "bed: ceiling starfield under the cyan fans (the colour event bar)", "ceiling", "program", {"name": "starfield"})
cue(B(16), "bed: movers scatter chase under the sub restart", "movers", "program", {"name": "scatter_chase"})
cue(B(16), "bed: ceiling beat_bloom", "ceiling", "program", {"name": "beat_bloom"})
cue(B(22), "bed: ceiling row_tide under the cyan X (program change every < 4 bars)", "ceiling", "program", {"name": "row_tide"})
plan(8, section="hookA (r1)", statement="scene CROSSED cyan FAN PAIR, LOW (behind the void) -> WHITE crossed 4 LIT fr at 1.0 (y 0.70) -> PINK at +100 ms, mirror x 0.75 (the same bytes) -> un-cross at once (r1: one both-ramp 0.75 -> 0.35) -> mirror x 0.35",
     ticks="hand-authored ON the onsets: wub 14.182 / 14.26 / 14.655 / 14.811 pump the fan UP (0.86-0.97; the 13.645 wub is inside the white hit's own size pulse); the wub at 14.393 is the first SHAPE CHOP (fan -> wide_rectangle, an 8th: THE BOXES announced)",
     gestures="white_hit, UN-CROSS (+150 ms, one beat, 0.40 - bar 1's x word: v1.1 removed the stairs that threw the pair to x 0.06 one frame after the ramp landed), 8 Hz burst (the snare 14.396, beat 3), YFLIP CUT (the kick 14.811, beat 4), black stab (the pickup snare 15.102)",
     bed="void dark (state) -> movers 0.25 x scale + crossover + pose AUTO; ceiling WHITE POP + shockwave, rests 0.10 from +400 ms; triangle dips; hue candy",
     why="THE DROP TEMPLATE bar 1: void -> white X on the flat fan LOW in the band (the user's direction; flat = no cap, so it slams at 1.0) -> colour -> the bass owns the aperture -> geometry on beat 2 -> the snare stab -> the yflip cut -> black; r1's word is the un-held cross; the family (THE BOXES) is announced on the wub at beat 3")
for b in range(9, 24):
    plan(b, section="hookA (r1)",
         statement={9: "CARRIER A: fan pair x 0.25, y 0.70 (0.35), pink", 10: "x 0.30 (the 1/8 wobble)", 12: "CARRIER B: WIDE RECTANGLE at Y_TALL 0.85 (cap 0.42 - P1-3 b), x 0.36 - the family carries two bars, the bass pumps it DOWN", 14: "CYAN (colour event); FAN PAIR x 0.42, y 0.70 (0.35)",
                    16: "CARRIER C (27.08, the sub restart): TWO WIDE RECTANGLES stacked, UNISON x 0.5 at Y_TALL 0.85 (0.42), pink - the lead PANS the stack, the bass pumps it", 18: "30.46: SPLIT -> MIRROR x 0.30 (the stack becomes a pair)", 20: "HERO (33.84, hookA_p3): CROSSED X on the WIDE FAN at y 0.85 (0.41), pink; bed ducks",
                    22: "CYAN on the X (colour event)", 23: "the X narrows to 0.30 (the approach)"}.get(b, "held"),
         ticks=(RIDE % ("a BOX (wide_rectangle / line_of_squares / four_squares; on the rectangle carriers: line_of_squares / picture_frame / four_squares, stabs DOWN - never a flat fan at a tall carrier's height)", "a SQUARE (square_with_vertices / square_vertices)") + "; VOCAL -> yflip cut on one syllable in eight" if b not in (16, 17) else
                "the 1/8 bass pumps the stack DOWN from the cap (8 notes per bar) or RUNGS it (wide_rectangle / four_squares / line_of_squares); the LEAD PANS the stack on its own 8ths: an exact-count x WALK (15-byte steps, rests for the gap histogram) that ends on the statement's x"),
         gestures={9: "ROUND-TRIP STAIRS beat 2 (0.25 -> 0.75 -> 0.25: the pair converges through centre and re-opens, one gesture, no jump in, no snap out)", 10: "WIPE-THROUGH 0.6 (the snare 17.57) + black stab", 11: "ROUND-TRIP STAIRS (the kick 18.83)", 12: "ROUND-TRIP STAIRS beat 3", 13: "R SOLO (22.43)", 14: "WIPE-THROUGH 0.55 (the snare 24.54) + black stab", 15: "ROUND-TRIP STAIRS under the fill roll (slot 7.5), landing on its own x as the stack arrives",
                   16: "the lead WALK (27.13 -> 29.18, nine 8ths)", 17: "the lead WALK's tail (29.72 ->, one step)", 18: "SPLIT (30.46, 0.4 span) + black stab", 19: "ROUND-TRIP STAIRS under the 16th snares (slot 7.6), landing as the hero X arrives; 3-frame black ON the hero instant hides the cut to the X", 20: "8 Hz burst (34.68)", 21: "R SOLO (36.79)", 22: "8 Hz burst (38.06)"}.get(b, "-") + " · rest in the music's gap (1 per 2 bars, never inside a sweep or a burst)",
         bed=("bed DUCKED (state) under the crossed X" if b >= 20 else "movers DIP chase (3-beat cycle) + crossover / ping_pong / scatter_chase; ceiling rests 0.10, pulses on 1 / the and-of-2; triangle heartbeat"),
         why={9: "the ride begins: 16 onsets per bar answered on the sound under the L4 cap of 12 laser events per bar; the bass's default voice is the RUNG (the chop chain: per-note shape switching held to the next note) and the kicks WALK the pair - the brief's 'very chop and fast-scanning heavy' on the wire, not in the labels; the voice cuts the picture (yflip) because hook A is vocal-led", 12: "change the CARRIER every 4 bars: the FAMILY carries (the wide rectangle at Y_TALL, 0.15 of the band off the ceiling for 8 % of size), the fan is the accent it chops back to",
              16: "hookA_p2: the kit drops out and the sub restarts under the lead arpeggio - so the geometry changes with the music: a stacked pair the melody pans (the scan) and the bass pumps; unison is the only symmetry that licenses the SPLIT two bars later", 20: "hookA_p3: the drums thicken to straight 8ths - crossed is reserved for impacts and hero bars, and this is the hero: the X on the widest fan, pumped by the bass, with the bed ducked (under crossed the x words are +-0.10 widens, never a ladder: the fold bounces)", 23: "the approach subtracts: the X narrows, then the starve"}.get(b, "ride: a sweep in three of every four bars (round-trip stairs / wipe / split), the bass RUNGS the boxes, the crack snaps and chops, the kicks walk the pair"))


# ══════════════════════════════════════════════════════════════════════
# STARVE  bar 24 (40.601) -> the void 42.32   build   palette frost (blue / white)
# ══════════════════════════════════════════════════════════════════════
HIT24 = on("snare", 24, 0)                               # 40.591: the last drum hit before the sub void
state(T(tb(24) + 0.002), "starve_start (40.598, the sub drops out, a white-noise riser takes over): the X leaves CROSSED for a MIRROR pair converged at x 0.40, BLUE (the approach cools), size 0.50, y 0.62, the FAN (same family as the wide fan, in the light) - the approach subtracts",
      unit="both", pattern="fan", symmetry="mirror", x=0.40, color="c1", size=0.50, y=Y_FLAT, palette="frost")
hide_black(T(tb(24) + 0.002), "starve_start: 3-frame black ON the statement - the crossed X becoming the mirror pair at 0.40 (+-45 bytes) is a cut, and the cut hides here (P2-5)")
lstep(T(tb(24) + 0.080), "the last hit (the snare at 40.591): WHITE stab, 4 frames, as the pair re-lights", "color", "white", 100, onsets="snare")
size_stab(T(on("kick", 24, 0)), "... and the kick at 40.615 swells the pair to 0.80", 0.80, 150, [0, 1, 4], onsets="kick")
onset_lane(T(40.65), "the riser: the LEAD's 8ths (40.705 -> 41.445, six notes) LADDER the pair in - x 0.10 -> 0.46 under mirror (the rows converge in six steps: the fast scan on the melody's own 8ths)",
           "lasers", 0.55, "lead", {"x": {"unit": "both", "range": [0.10, 0.46], "steps": "0369cf"}})
state(T(41.60), "bar -1 beat 3 (41.60): the pair CONTRACTS to 0.30 and cools to CYAN - the room is as small as it gets (white is a stab, never a statement: the wire measured a 22-frame white run here when c2 was white)", unit="both", size=0.30, color="c2")
GHOST = on("snare", 24, 14)                              # 42.075: the last ghost snare + the lead at 42.078
burst(T(GHOST), "bar -1 (the last ghost snare + lead, 42.075): 6 Hz burst, 240 ms - it STROBES into the void", hz=6.0, ms=240)
lstep(T(V2), "THE VOID before DROP 2: 42.32 -> 43.1556 (0.84 s, just under 2 beats), ending AT the half-bar-early slam (the white hit's own lit 1.0 re-lights)", "lit", 0, round((T2 - V2) * 1000.0, 1))
void_bed(V2, T2, "drop2")
cue(B(24), "bed: ceiling charge (the riser program)", "ceiling", "program", {"name": "charge"})
pattern(T(tb(24) + 0.075), "v1.2.1 P2-1: bed: movers step 0.25 -> 0.10 across the starve (the approach subtracts). Authored 3 DMX frames INSIDE the starve, not on its bar line: a bed step fires 2-3 frames early on the wire (the same truncation P1-4 measures on the rests), so on the bar line the next section's 0.10 bed re-opened byte 25 on booth8 + mid4 for 3 frames INSIDE hookA's 0.04 silhouette window",
        "movers", 1, 1, {"dim": {"base": 0.10, "hit": 0.25, "steps": "x-------4-------"}})
pattern(B(24), "bed: ceiling 0.25 -> 0.10 across the starve", "ceiling", 1, 1, {"dim": {"base": 0.10, "hit": 0.25, "steps": "x-------4-------"}})
for b in (24, 25):
    plan(b, section="starve" if b == 24 else "starve / void2",
         statement={24: "40.591 starve_start: MIRROR fan pair x 0.40, BLUE, 0.50, y 0.62; 41.60: contracts to 0.30, CYAN (white is a stab)", 25: "42.32 VOID (bed dark as state + blackout) -> the DROP 2 scene built inside it"}[b],
         ticks={24: "white stab + swell on the last hit; the LEAD 8ths ladder the pair in (0.10 -> 0.46, six steps)", 25: "6 Hz burst on the last ghost (42.075), then nothing"}[b],
         gestures={24: "white stab, the x ladder", 25: "burst, VOID"}[b],
         bed="movers 0.25 -> 0.10; ceiling charge 0.25 -> 0.10; triangle 0.06; the void: all three dark (state)",
         why="bar -1.5 (the analyst's 1.5-bar sub void): the brief's approach - subtract, converge, desaturate, then the void; the slam is on beat 3 of the next bar, so the void ends there and not on a bar line")

# ══════════════════════════════════════════════════════════════════════
# DROP 2  43.1556 (beat 3 of show bar 25) -> bar 42   rank 2   palette acid (c1 green, c2 yellow)   family THE DOT FIELD
# ══════════════════════════════════════════════════════════════════════
SH2 = {"wub": ["28_dots", "8_dots", "24_dots"], "snare": ["short_line", "line_with_endpoints"]}
SH2_B = {"wub": ["12_dots", "28_dots", "8_dots"], "snare": "dashed_line"}
SH2_C = {"wub": ["8_dots", "16_dots", "28_dots"], "snare": ["line_with_endpoints", "short_line"]}
SH2_R = {"wub": ["24_dots", "8_dots", "28_dots"], "snare": "dashed_line"}
SH2_H = {"wub": ["12_dots", "20_dots", "8_dots"], "snare": ["dashed_line", "short_line"]}
state(T(T2 - B16), "DROP 2 scene, built BEHIND the void: a CROSSED ROW OF DOTS (16_dots - the line class, flat: it slams at 1.0 LOW at y 0.70), YELLOW, size 0.66, x 0.25 - the fan -> row change hides in the void",
      unit="both", lit=True, pattern="16_dots", color="c2", size=0.66, x=0.25, y=Y_MID, wave=0.0, flow=0.0,
      yflip=0, symmetry="crossed", palette="acid")
gesture(T(T2), "IMPACT DROP 2 (43.1556 - THE headline: beat 3 of bar 26, half a bar early, out of a 1.5-bar sub void): WHITE crossed hit, 4 LIT frames, size 1.0 on the low dot row", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T2 + 0.100), "+100 ms: COLOUR SNAP - GREEN arrives (the starve was blue / white); the X HOLDS through the whole of beat 1 (the r2 word) as MIRROR x 0.75 (the same bytes); the row settles to 0.60 (flat, no cap: the bass pumps it UP to 0.97)",
      unit="both", color="c1", symmetry="mirror", x=0.75, size=0.62)
pchop(T(on("wub", 25, 10.2)), "bar 1 (r2): the family announced under the held X - RUNG 16_dots -> 28_DOTS on the wub at 43.363 (dot COUNT is the note), HELD to the next bass note (44.138: the stab takes the row back - P2-10, a chain of two under the held X)", "28_dots",
      dur_ms=round((on("wub", 26, 1.5) - on("wub", 25, 10.2) - 0.006) * 1000.0, 1), onsets="wub")
gesture(T(on("lead", 25, 12.1)), "bar 1: the lead at 43.566 - YELLOW stab, 4 frames (the X is not disturbed by geometry)", "color_snap", color="c2", frames=4)
gesture(T(tb(26, 6)), "bar 1: R SOLO for half a beat on the and-of-2 of bar 26 (L dark) - the stereo alternation (P2-4: after the bar-line burst, not inside it)", "solo", unit="R", beats=0.5)
uncross(T(T2 + BEAT), "beat 2 (43.578): UN-CROSS over one beat (0.40 span; one both-ramp: L 0.75 -> 0.35 while R 0.25 -> 0.65)", beats=1.01, span=0.40,
        land_label="beat 3: the un-cross lands - MIRROR x 0.35 (the ramp's end)")
yflip_cut(T(on("vocal", 25, 14.2)), "bar 1: the vocal stab ON the drop ('pop off', 43.793): YFLIP CUT, 300 ms", 1, 300, onsets="vocal")
burst(T(on("snare", 26, 0)), "the bar-26 downbeat (43.973, kick + snare + lead): 8 Hz burst, 375 ms - the template's gate stab lands on the first bar line after the early slam")
hand_stabs(26, [(1.5, "wub", 0.90), (8.8, "wub", 0.95), (12.9, "wub", 0.80)], "bar 1 of DROP 2: the bass pumps the row UP")
pchop(T(on("wub", 26, 4.2)), "bar 1 (r2): the second word - RUNG 16_dots -> 8_DOTS on the wub at 44.426 (the count drops), HELD to the next bass note (44.907)", "8_dots",
      dur_ms=round((on("wub", 26, 8.8) - on("wub", 26, 4.2) - 0.006) * 1000.0, 1), onsets="wub")
lstep(T(on("snare", 26, 6)), "bar 1: the snare at 44.611 (+ the lead) -> x punch 0.35 -> 0.17 (23 bytes)", "x", 0.17, 80, onsets="snare")
yflip_cut(T(on("snare", 26, 7.9)), "bar 1 beat 3 of bar 26 (the snare at 44.82): YFLIP CUT - the T6 word", 1, 300, onsets="snare")
lstep(T(on("kick", 26, 10.7)), "bar 1: the kick at 45.114 -> x punch 0.35 -> 0.53 (23 bytes)", "x", 0.53, 80, onsets="kick")
black(T(on("snare", 26, 11.9)), "bar 1: BLACK STAB (3 frames) on the snare + kick at 45.241 - the and-of-4 of the half bar")
bar1_bed(T2, "drop2", "prism_rake", "shockwave", pal="jungle")
# the ride, bars 27-41
SA2 = on("kick", 27, 4)
state(T(SA2), "statement bar 2 (on the kick 46.08): CARRIER A - MIRRORED ROWS (16_dots) x 0.30, y 0.70, size 0.60, green", unit="both", x=0.30, size=0.60, y=Y_MID)
stairs_rt(T(SA2 + 0.002), "gesture bar 2 (the kick at 46.08): a short ROUND-TRIP STAIRS - the rows converge (0.30 -> 0.57) and re-open, landing before the wipe", span=0.27, beats=0.5, steps=8)
wipe(T(on("snare", 27, 8)), "gesture bar 2 (the snare at 46.92): WIPE-THROUGH at the measured 0.6 span - the two rows travel THROUGH each other (L to house right, R to house left)", beats=1.01, span=0.6)
black(T(on("snare", 27, 8) + 1.01 * BEAT - 0.03), "bar 2: black stab (3 frames) hides the wipe's snap back")
CUES[-1]["_auto"] = True
SB2 = on("kick", 28, 0)
state(T(SB2), "statement bars 3-4 (47.37): 20_DOTS (the count climbs; a same-class swap in the light), x 0.26", unit="both", pattern="20_dots", x=0.26)
stairs_rt(T(SB2 + 0.002), "gesture bar 3 (the kick at 47.37): ROUND-TRIP STAIRS - the rows converge through centre (0.26 -> 0.76) and re-open (0.6 span/beat: the fastest scan the fixture reads smooth)")
gesture(T(tb(29, 1.5)), "bar 4 slot 1.5: R SOLO half a beat (L dark)", "solo", unit="R", beats=0.5)
stairs_rt(T(tb(29, 4)), "gesture bar 4 beat 2: ROUND-TRIP STAIRS - the rows converge and re-open (ending 211 ms clear of the canon entry)")
gesture(T(tb(33, 8)), "bar 8 beat 3: L SOLO half a beat (R dark)", "solo", unit="L", beats=0.5)
SC2 = on("kick", 30, 0)
state(T(SC2), "statement bars 5-8 (50.74): CARRIER B - 24_DOTS in CANON (R answers L an 8th late - the r2 word), x 0.28, YELLOW (the 4-bar colour event)",
      unit="both", pattern="24_dots", symmetry="canon", canon_offset="1/8", x=0.28, color="c2")
stairs_rt(T(tb(30, 4)), "gesture bar 5 beat 2: ROUND-TRIP STAIRS under canon - the rows converge and re-open, R an 8th late")
pattern(B(32), "r2 L/R SPLIT FLIP: L goes GREEN for 2 beats in every 4 against R yellow (T4, per 2 beats) - bars 32-33 (under unison the two rows sit on one spot: a two-colour row)", "lasers", 1, 2,
        {"color": {"unit": "L", "tokens": {"a": "c1"}, "steps": "....a-------...."}})
wipe(T(on("snare", 31, 4)), "gesture bar 6 (the snare at 52.85): WIPE-THROUGH 0.6 under canon (R crosses an 8th late)", beats=1.01, span=0.6)
black(T(on("snare", 31, 4) + 1.01 * BEAT - 0.03), "bar 6: black stab hides the wipe's snap back")
CUES[-1]["_auto"] = True
KILL2 = 53.76
RE2 = on("kick", 32, 0)                                 # 54.102: the fill b33 - out of the one-beat kill
# P0-3 a: the canon ENDS on the kill instant - UNISON from here (the symmetry change is the kill's own: under canon the `lit 0` would reach R 211 ms late and the re-hit 200 ms late; under unison both heads evaluate on time, and the one row from both heads is the radar carrier's word two bars early)
state(T(KILL2), "THE ONE-BEAT KILL (53.76): the canon ends here - UNISON x 0.28 (R jumps to L's state inside the dark: the 211 ms R never plays are hidden by the kill)", unit="both", symmetry="unison", x=0.28)
lstep(T(KILL2), "THE ONE-BEAT KILL before bar 33 (annex): the music drops 41 dB - the beams out 53.76 -> 54.102 (342 ms, the music's own gap), ending AT the re-hit - on BOTH heads (P0-3 a)", "lit", 0, round((RE2 - KILL2) * 1000.0, 1))
void_bed(KILL2, RE2, "drop2 kill")
gesture(T(RE2), "RE-HIT (54.102, drop2_fill_b33 - the internal re-entry): COLOURED, not white - GREEN on the yellow rows, size 0.80, 4 frames (the second hit must not out-shout the first) - on BOTH heads", "rehit", size=0.80, color="c1", frames=4)
bed_restore(RE2, "drop2 re-hit")
stairs_rt(T(on("kick", 32, 12)), "bar 7 (the kick at 55.38): ROUND-TRIP STAIRS under unison - the one row pans house right (0.28 -> 0.78) and back (the radar's word, before the radar)")
SD2 = on("kick", 34, 0)
state(T(SD2), "statement bars 9-12 (57.50, drop2_fill_b35): CARRIER C - ONE ROW from both heads: 16_DOTS UNISON at house LEFT (x 0.20), green - THE RADAR: the row flies the room on every fill and blinks back",
      unit="both", pattern="16_dots", x=0.20, color="c1")
# P2-11: four DIFFERENT radars - left -> right, right -> left (re-based inside the black), left -> right again re-basing at centre, then the SPLIT
radar(T(SD2), "THE DOT-FIELD SCAN bar 9 (57.50): the unison row flies house left -> right in a beat (0.6 span/beat), blinks - and re-bases at house RIGHT inside the black", span=0.6, rebase=0.80)
radar(T(on("kick", 35, 4)), "THE DOT-FIELD SCAN bar 10 (the kick at 59.62): the row flies house RIGHT -> LEFT (the radar the other way), blinks, re-bases at house left", span=-0.6, rebase=0.20)
radar(T(on("kick", 36, 12)), "THE DOT-FIELD SCAN bar 11 (the kick at 62.14): left -> right again, blinks - and re-bases at CENTRE inside the black for the split", span=0.6, rebase=0.50)
split(T(on("kick", 37, 4)), "THE DOT-FIELD SCAN bar 12 (the kick at 63.00): the one row SPLITS - L slides to 0.90 and R to 0.10 in a beat (unison's per-unit macro), the fourth scan a different word", beats=1.0, span=0.4)
black(T(on("kick", 37, 4) + BEAT - 0.03), "bar 12: black stab hides the split's snap back")
CUES[-1]["_auto"] = True
state(T(on("kick", 36, 0)), "statement bar 11 (60.88): 28_DOTS (the densest row), YELLOW", unit="both", pattern="28_dots", color="c2")
HERO2 = on("kick", 38, 0)
state(T(HERO2), "HERO bars 13-16 (64.25, drop2_fill_b39): the rows CROSS - crossed x 0.25 (L 0.75 / R 0.25, two rows through each other), 24_DOTS at the hero height 0.85, GREEN, size 0.60 (flat: the bass pumps it to 0.97); bed ducks",
      unit="both", pattern="24_dots", symmetry="crossed", x=0.25, y=Y_HERO, color="c1", size=0.60)
hide_black(T(HERO2), "bar 13: 3-frame black ON the hero instant - the unison row at centre becoming the crossed rows (L +93 bytes) is a cut, and the cut hides here (P2-5)")
burst(T(on("snare", 38, 8)), "bar 13 (the snare at 65.10): 8 Hz burst 375 ms on the crossed rows")
gesture(T(on("snare", 39, 4)), "bar 14 (the snare at 66.37): L SOLO half a beat", "solo", unit="L", beats=0.5)
gesture(T(on("snare", 37, 10)), "bar 12 (the snare at 63.63): R SOLO half a beat", "solo", unit="R", beats=0.5)
burst(T(on("snare", 40, 8)), "bar 15 (the snare at 68.49): 8 Hz burst 375 ms")
gesture(T(on("wub", 41, 4)), "bar 16 (the wub at 69.75): YELLOW stab, 4 frames, before the exit", "color_snap", color="c2", frames=4)
state(T(on("snare", 41, 10)), "bar 16 (the snare at 70.39): the crossed rows NARROW to 0.40 for the exit", unit="both", size=0.40)
black(T(on("kick", 41, 15)), "bar 16: BLACK STAB (3 frames) on the last kick (70.96) - the last 8th before the mid break")
lstep(T(on("snare", 41, 14)), "bar 16: the pushed snare + kick at 70.806 -> x punch 0.25 -> 0.15 (under crossed the X widens by 13 bytes a side - P2-5: +-0.10 keeps the heads inside 0.10-0.90; the ride ends before the black, so this is hand-authored)", "x", 0.15, 80, onsets="snare")
chop(T(on("snare", 37, 1.84)), "bar 12 (the ghost snare at 62.766, lvl 0.23 - under the ride's quiet floor, but the wire was still for a beat here): gate chop L (3 frames)", unit="L", onsets="snare")
X2 = [(HERO2 - 0.1, HERO2 + 0.1)]
G2 = [(on("snare", 26, 0), on("snare", 26, 0) + 0.40), (on("snare", 38, 8), on("snare", 38, 8) + 0.40), (on("snare", 40, 8), on("snare", 40, 8) + 0.40), (HERO2 - 0.1, HERO2 + 0.1)]
W2 = emit_ride("drop2", 45.40, tb(42) - 0.28, sizes=SZ_UP9, x_busy=X2,
               quiet_kick=0.30, quiet_wub=0.20, quiet_snare=0.25, budget=150, snare_cycle="pcpxpc", wub_cycle="ppsps", punch=(0.18, -0.18, 0.22, -0.16),
               gate_busy=G2, dark_spans=[(KILL2 - CANON_S - 0.12, RE2 + 0.02), (SC2 - CANON_S - 0.03, SC2 - 0.001)], canon_spans=[(SC2, KILL2)],
               shapes=[(45.40, SB2, SH2), (SB2, SC2, SH2_B), (SC2, SD2, SH2_C), (SD2, on("kick", 36, 0), SH2_R), (on("kick", 36, 0), HERO2, SH2_H), (HERO2, tb(42), SH2_C)])
emit_rests("drop2", T2, tb(42), W2, solo_first="R", prefer_solo=True,
           avoid=[(T2 - 0.1, tb(26, 2)), (SC2 - 0.3, SC2 + 0.3), (KILL2 - 0.3, RE2 + 0.3), (SD2 - 0.1, SD2 + 0.5), (HERO2 - 0.1, HERO2 + 0.5), (tb(41, 8), tb(42, 1))])
ride_bed_span(T2 + BAR, KILL2 - 0.05)                     # P1-4 / P0-3: the echo stops before the kill ...
ride_bed_span(RE2, HERO2)                                  # ... and resumes at the re-hit, never through the hero
hero(HERO2, tb(42), "the crossed rows, bars 13-16", led="depth_wave")
cue(B(30), "bed: movers line wave under the canon rows", "movers", "program", {"name": "line_wave"})
cue(T(T2 + 4 * BAR), "bed: ceiling row_tide (program change every <= 4 bars - counted from the half-bar-early SLAM, so bar 29 beat 3)", "ceiling", "program", {"name": "row_tide"})
cue(B(34), "bed: movers down matrix under the radar", "movers", "program", {"name": "down_matrix"})
cue(T(RE2), "bed: ceiling beat_bloom on the RE-HIT (the internal re-entry gets its own LED word)", "ceiling", "program", {"name": "beat_bloom"})
cue(B(35, 8), "bed: ceiling starfield under the radar rows (program change every < 4 bars)", "ceiling", "program", {"name": "starfield"})
cue(B(40), "bed: ceiling row_tide for the last two hero bars (program change every < 4 bars)", "ceiling", "program", {"name": "row_tide"})
plan(26, section="drop2 (r2)", statement="43.1556 (beat 3 of bar 25): scene CROSSED yellow DOT ROW, LOW (behind the void) -> WHITE crossed 4 LIT fr at 1.0 -> GREEN at +100 ms, the X HELD through beat 1 (r2) at 0.62 -> un-cross on beat 2 (one both-ramp) -> mirror x 0.35 on beat 3; the bar-26 line (43.981) gets the 8 Hz burst",
     ticks="hand-authored ON the onsets: RUNG 16 -> 28 dots on the wub 43.363 HELD under the held X to the next bass note (44.138, the stab takes the row back - a chain of two under the X, P2-10), yellow stab on the lead 43.566, yflip on the vocal stab 43.793, wub 44.138 / 44.907 / 45.343 pump the row UP, RUNG -> 8 dots on the wub 44.426 held to 44.907, x punches on the snare 44.611 and the kick 45.114, yflip on the snare 44.82, black on 45.241",
     gestures="white_hit, UN-CROSS (beat 2), R SOLO on the and-of-2 of bar 26 (after the bar-line burst, not inside it), yflip x2, 8 Hz burst (the bar line), black stab", bed="void dark (state) -> movers 0.25 x scale + prism_rake (opens at byte 21) + pose AUTO; ceiling WHITE POP + shockwave, rests 0.10; triangle dips; hue jungle",
     why="Rank 2, authored to the SOUND: the slam is on beat 3 of bar 26 (the analyst's headline - a bar-line cue would fire 845 ms late), so bar 1 of the template runs 43.16 -> 44.85 across the bar line; the held cross is the r2 word (0.62 - the held X grows with the rank: 0.62 / 0.66 / 0.70), the dot COUNT is the family's note (THE DOT FIELD), and the bar-26 downbeat gets the snare stab")
for b in range(27, 42):
    plan(b, section="drop2 (r2)",
         statement={27: "CARRIER A: mirrored rows (16_dots) x 0.30, y 0.70, 0.60, green", 28: "20_dots x 0.26", 30: "CARRIER B: 24_dots in CANON (R an 8th late), x 0.28, YELLOW (colour event)", 31: "53.76 THE KILL: the canon ENDS on the kill instant - UNISON x 0.28, both heads out, the bed DARK (state + blackout) for the music's gap",
                    32: "54.102 RE-HIT (green, 0.80) on BOTH heads out of the one-beat kill; the bed restored; L green / R yellow split per 2 beats (32-33: under unison a two-colour row)", 34: "CARRIER C (57.50): 16_dots UNISON x 0.20 - THE RADAR", 36: "28_dots, YELLOW", 38: "HERO (64.25): the rows CROSS - 24_dots crossed at y 0.85, green; 3-frame black ON the instant hides the cut; bed ducks", 41: "the rows narrow to 0.40; black on the last kick; the exit punch +-0.10 (under crossed the heads stay inside 0.10-0.90)"}.get(b, "held"),
         ticks=(RIDE % ("a dot COUNT (28 / 8 / 24 / 12 / 16 / 20 dots, inside the line class - flat, so the stabs pump UP through all nine levels)", "a LINE (short_line / line_with_endpoints / dashed_line)") + "; under canon (bars 30-31) the crack's chops go to L"),
         gestures={27: "a short ROUND-TRIP STAIRS on the kick (0.30 -> 0.57 -> 0.30), WIPE-THROUGH 0.6 (the snare 46.51) + black stab", 28: "ROUND-TRIP STAIRS on the kick (0.26 -> 0.76 -> 0.26)", 29: "R SOLO (slot 1.5), ROUND-TRIP STAIRS beat 2 (ending 211 ms clear of the canon entry)", 30: "ROUND-TRIP STAIRS beat 2 under canon (R an 8th late)", 31: "WIPE-THROUGH 0.6 under canon + black stab; the ride quiet for the 211 ms before the kill (R's canon copy skips nothing)", 32: "the KILL rest 53.76 -> 54.102 on both heads, RE-HIT, ROUND-TRIP STAIRS under unison (the one row pans house right and back: the radar's word before the radar)", 33: "L SOLO (beat 3)",
                   34: "RADAR left -> right (57.50), re-based at house RIGHT inside its black", 35: "RADAR right -> LEFT (59.62), re-based at house left", 36: "RADAR left -> right (62.14), re-based at CENTRE inside its black", 37: "the SPLIT (63.00): the one row divides, L to 0.90 / R to 0.10, + black stab; R SOLO (63.63)", 38: "8 Hz burst (65.10)", 39: "L SOLO (66.37)", 40: "8 Hz burst (68.49)", 41: "yellow stab (69.75), black stab (70.96)"}.get(b, "-") + " · rest in the music's gap (1 per 2 bars, never inside a sweep or a burst)",
         bed=("bed DUCKED (state) under the crossed rows" if b >= 38 else "dark for the kill (state + blackout), restored at the re-hit" if b == 31 else "movers DIP chase (3-beat cycle) + prism_rake / line_wave / down_matrix; ceiling rests 0.10, pulses on 1 / the and-of-2; triangle heartbeat - never through the hero"),
         why={27: "the scan drop: the rows are the picture and the dot count is the note; the heads pass THROUGH each other on the turnaround", 30: "canon is the pair's signature rhythmic word, reserved for rank >= 2 - entered behind a static 211 ms (R replays nothing) and ended ON the kill, where a lit instant must reach both heads", 31: "the music's one-beat kill: both heads out on the instant and the bed dark on every surface (v1.0 left R chopping into the silence with the bed at 0.25)", 32: "the internal re-entry gets its own void and a COLOURED re-hit on both heads - the second hit must not out-shout the first; unison from here (the symmetry change IS the kill's)",
              34: "change the CARRIER every 4 bars: one unison row from both heads is the dot FIELD, and the radar sweeps - four DIFFERENT ones: left-right, right-left, left-right to centre, the split - are the fast scanning the user asked for", 38: "crossed is reserved for impacts and hero bars: two rows through each other at the hero height with the bed ducked, for the last phrase", 41: "the exit contracts; black on the last 8th before the break"}.get(b, "ride: the dot count RUNGS on the bass (held to the next note), the crack snaps the lines and chops the gate, the kicks walk the rows; a sweep in three of every four bars"))

REST_NOTE = ("v1.2.1 P1-4: the rest is a STATEMENT (`lit: false`), not a timed "
             "step, and the next statement carries the re-light. A step's "
             "`dur_s` is truncated on the wire - all 13 authored rests of "
             ">= 0.4 s ended 56-83 ms EARLY, outside this show's own +-1/32 "
             "(52.8 ms) answering tolerance, and build 1's 2.1075 s rest "
             "rendered as exactly 2.000 s, which is the whole of the one NEW "
             "wire FAIL v1.2 introduced. A statement holds until the next one.")

# ══════════════════════════════════════════════════════════════════════
# MID BREAK  bars 42-49 (71.023 -> the void 84.28)   build   palette ice (blue / cyan)
# ══════════════════════════════════════════════════════════════════════
MB = tb(42) + 0.002                                      # 71.025: the break's downbeat (the snare at 71.018; a one-beat sub gap on the boundary)
state(T(MB), "v1.2 mid_break (71.023 - the vocal over thinned bass): THE GRADIENT PLANE. One sustained statement instead of a tick layer - the SHORT-LINE pair (the line class, in the light) MIRROR x 0.30, size 0.40, y 0.62, coloured as a SEG16 GRADIENT with a slow forward FLOW (0.14): the colour walks the segments instead of the shape walking the beat. No yflip lane, no ride: the voice has the bar",
      unit="both", pattern="short_line", symmetry="mirror", x=0.30, color="seg16", flow=0.14, size=0.40, y=Y_FLAT, palette="ice")
lstep(T(tb(43)), "v1.2 the plane BREATHES over TWO BARS (not beats): size 0.40 -> 0.52 and back, 54 frames out / 27 held / 54 back - one authored event that fills bars 43-44 (CH8 is the one truly continuous channel; the ladder says a slow Y drift would stutter, so the breath is on size)",
      "size", 0.52, round(2.0 * BAR * 1000.0, 1), env=[54, 27, 54])
state(T(on("kick", 44, 2)), "statement bar 44 (the kick at 74.61): LINE WITH ENDPOINTS, x 0.34, the gradient holds", unit="both", pattern="line_with_endpoints", x=0.34)
SR = on("snare", 46, 0)                                  # 77.778: mid_fill_b47 - the kick / snare rolls begin
state(T(tb(44, 14)), "v1.2 THE MID-BREAK REST: the room goes DARK from the last sixteenth of bar 44 through the whole of bar 45 - 1.12 bars under the last vocal phrase, and the rolls of bar 46 arrive out of it. A rest of a bar is a section choice, not a gap. " + REST_NOTE,
      unit="both", lit=False)
state(T(SR), "statement bar 46 (77.778, mid_fill_b47 - the rolls begin): DASHED LINE pair x 0.38, size 0.46, BLUE (the gradient stops: the approach is a colour, not a flow) - the build into 2b. This statement IS the re-light (`lit: true` on the anchor - P1-4)", unit="both", lit=True, pattern="dashed_line", x=0.38, size=0.46, color="c1", flow=0.0)
lstep(T(SR + 0.002), "v1.2.1 P2-2: bar 46 DRIFTS instead of scanning - x 0.38 -> 0.50 and back over the bar (24 frames out / 12 held / 24 back, 1 byte a frame). v1.2 answered a calm body bar with the DROP's own voice: bars 46 and 47 carried 11 and 14 discrete stepped-x rungs each, five times the section's other bars and BEFORE the approach, so the break read quiet-quiet-dark-scan-scan-loud-loud instead of one arc. The round-trip ladder is kept for bar 47 only",
      "x", 0.50, 1500, env=[24, 12, 24])
stairs_rt(T(tb(47, 8.5)), "bar 47 slot 8.5: ROUND-TRIP STAIRS (v1.2: ONE scan a bar in the body, not two - the acceleration is saved for the last two bars)", beats=0.9)
state(T(on("snare", 48, 0)), "statement bar 48 (81.159): LINE pair x 0.42, size 0.52, CYAN - converging into the slam", unit="both", pattern="line", x=0.42, size=0.52, color="c2")
stairs_rt(T(on("snare", 48, 0) + 0.002), "bar 48 (81.159): ROUND-TRIP STAIRS - the lines converge through centre (0.42 -> 0.92) and re-open", beats=0.9)
stairs_rt(T(tb(48, 7.5)), "bar 48 slot 7.5: ROUND-TRIP STAIRS", beats=0.9)
stairs_rt(T(tb(49, 0.5)), "bar 49 slot 0.5 (the 16th roll): ROUND-TRIP STAIRS under the 16ths, landing before the last snare (83.696)", beats=0.9)
lstep(T(on("snare", 49, 6)), "bar 49 (the snare at 83.586): WHITE stab, 4 frames", "color", "white", 100, onsets="snare")
lstep(T(on("snare", 49, 8)), "bar 49 (the last snare of the roll, 83.696): WHITE stab, 4 frames", "color", "white", 100, onsets="snare")
lstep(T(on("snare", 49, 8)), "... and the pair CONTRACTS to 0.30 and HOLDS to the void (the room is as small as it gets)", "size", 0.30, round((V2B - on("snare", 49, 8) - 0.01) * 1000.0, 1), env=[0, 22, 0], onsets="snare")
lstep(T(V2B - 0.080), "r3 PRE-HIT FLASH: 2 frames of white just before the void", "color", "white", 50)
lstep(T(V2B), "THE VOID before DROP 2b: 84.117 -> 84.5441 (one beat: the 145 ms total sub void widened to the >= 1 beat hiding window the line -> fan change needs), ending AT the slam", "lit", 0, round((T2B - V2B) * 1000.0, 1))
void_bed(V2B, T2B, "drop2b")
# v1.2: the tick layer runs ONLY in the last two bars - the APPROACH. Bars
# 42-47 are the body and the direction caps them at 3 laser ev/bar; the
# rolls of bars 48-49 are where the build is allowed to accelerate.
WM = emit_ride("midbreak", tb(48), V2B, sizes=SZ_UP, quiet_kick=0.55, quiet_snare=0.85, budget=26, snare_cycle="ccxc", punch=(0.16, -0.16, 0.20), lanes_used=("kick", "snare"), walk=None)
cue(B(42), "bed hue voltage under the blue lines", "look", "palette", {"name": "voltage"})
cue(B(42), "bed: movers scatter chase under the rap", "movers", "program", {"name": "scatter_chase"})
cue(B(42), "bed: ceiling starfield under the rap (a different program from the drop's last two bars, so the wire sees the section change)", "ceiling", "program", {"name": "starfield"})
dim_state(B(42), "ceiling", 0.25, "bed: ceiling back to the bed level for the break (the hero duck ended on the bar line)")
dim_state(B(42), "triangle", 0.25, "bed: triangle back to 0.25")
dim_state(T(tb(42) + 0.002), "movers", 0.25, "bed: movers back to the bed level - 2 ms INSIDE the break so the restore belongs to the mid break and not to drop 2's last frame (v1.2: the L17 mover row reads every level in [t0, t1) of the drop)")
pattern(B(42), "bed: the ceiling takes beat 1 the lasers thin out on (a beat, then back) - once every TWO bars (v1.2: the bed goes calm with the beams; the room is quiet here, not merely laser-quiet)", "ceiling", 2, 2,
        {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x---_...........", "................")}})
pattern(T(tb(42) + 0.002), "bed: movers dip on the and-of-2 / the and-of-4, re-phased every 3 beats (2 ms inside the break: the lane belongs to the mid break, not to drop 2's last frame)", "movers", 2, 2,
        {"dim": {"base": 0.25, "hit": 0.08, "steps": bars_str("......x_........", "................")}}, vary={"cycle": ["A", "B"], "B": {"lanes": {"dim": {"steps": bars_str("..........x_....", "................")}}}, "cycle_beats": 3})
onset_lane(B(42), "bed: the triangle is the VOICE - one syllable in nine (v1.2: the calm bed answers the voice, it does not chase it)", "triangle", 4, "vocal", {"dim": {"base": 0.06, "hit": 0.22, "steps": "x........"}})
cue(B(46), "bed: movers freeze pose (focus) over the rolls - one fast voice: the lasers (released at the slam)", "movers", "pose", {"name": "focus"})
pattern(B(46), "bed: movers step down 0.25 -> 0.10 over the rolls (the approach subtracts; v1.2: two steps, not four - the bed is calm here too)", "movers", 4, 1,
        {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x---------------", "................", "4---------------", "................")}})
pattern(B(46), "bed: ceiling 0.25 -> 0.10 over the rolls", "ceiling", 4, 1,
        {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x---------------", "................", "4---------------", "................")}})
for b in range(42, 50):
    plan(b, section="midbreak",
         statement={42: "71.018 mid_break: THE GRADIENT PLANE - SHORT-LINE pair mirror x 0.30, size 0.40, y 0.62, coloured SEG16 with a slow forward flow 0.14", 43: "the plane BREATHES 0.40 -> 0.52 and back over bars 43-44 (one event, 54/27/54 frames)", 44: "LINE WITH ENDPOINTS x 0.34, the gradient holds; the REST opens on slot 14", 45: "DARK - 1.12 bars of room-dark under the last vocal phrase", 46: "77.778 mid_fill_b47: DASHED LINE pair x 0.38, 0.46, BLUE (the gradient stops) - the rolls begin", 48: "LINE pair x 0.42, 0.52, CYAN - converging into the slam", 49: "white stabs; contracts to 0.30 to the void; pre-hit flash; VOID 84.117"}.get(b, "held"),
         ticks=("v1.2: NONE. The body of the break is one sustained statement, one size breath and a bar of darkness - the vocal yflip lane and the whole ride are gone (7.62 -> 0.70 laser ev/bar)" if b < 48 else "the kick / snare ROLLS (the APPROACH, the last two bars, where a build may accelerate): alternating gate chops on the 8ths and 16ths (211 ms per unit), x punches between the round trips, the loud 16th snares under the stairs go to the gate"),
         gestures={46: "ONE ROUND-TRIP STAIRS (slot 0): the pair converges through centre (0.38 -> 0.88) and re-opens - one scan a bar in the body, not two", 47: "ONE ROUND-TRIP STAIRS (slot 8.5)", 48: "two ROUND-TRIP STAIRS (slot 0 and slot 7.5)", 49: "ROUND-TRIP STAIRS (slot 0.5) landing before the last snare, white stabs (83.586 / 83.696) + contraction, pre-hit flash (84.04), VOID"}.get(b, "-"),
         bed=("v1.2 CALM: movers scatter_chase, one dip every two bars; ceiling one breath every two bars; triangle = the voice, one syllable in nine" if b < 46 else "movers FROZEN on focus, two steps 0.25 -> 0.10; ceiling 0.25 -> 0.10; void = all three dark (state) + blackout"),
         why=("v1.2 DYNAMIC RANGE: the vocal break is the quiet the drops are supposed to land out of, so the picture is ONE gradient plane that breathes over bars, the voice keeps the room to itself, and bar 45 is dark. The bed goes calm with it (L2 keeps the beams >= 60 % of a build's events - a build whose beams are cut and whose bed is not has moved the shimmer, not removed it)" if b < 46 else
              "the busiest percussion in the track (kick 5.5 / snare 7.9 per bar, 16ths from bar 49) is the approach to 2b: ROUND-TRIP STAIRS fly the pair in through centre and back out at the measured 0.6 span/beat twice a bar (v1.0's one-way ladders jumped 21-53 bytes in and snapped out in the light; these start and end on the carrier's x) with alternating chops on the 8ths; white is a stab, then the contraction, the pre-hit flash (r3) and the one-beat void the 145 ms sub notch becomes"))


# ══════════════════════════════════════════════════════════════════════
# DROP 2b  bars 50-65 (84.5441 -> 111.587)   rank 3   palette hot (c1 red, c2 pink)   family THE ARCS
# ══════════════════════════════════════════════════════════════════════
SH3 = {"wub": ["arch", "dashed_semicircle", "semicircle_with_endpoints", "double_arch"], "snare": ["quarter_circle_with_endpoints", "dotted_semicircle"]}
SH3_D = {"wub": ["arch", "half_arch", "dashed_semicircle"], "snare": "quarter_circle_with_endpoints"}            # over the bloom: no flat fan at the top (P2-1)
SH3_A = {"wub": ["double_arch", "dashed_quarter_circle", "half_arch"], "snare": "dotted_semicircle"}
SH3_S = {"wub": ["half_arch", "dashed_semicircle"], "snare": "quarter_circle_with_endpoints"}
SH3_M = {"wub": ["double_arch", "semicircle_with_endpoints", "dashed_semicircle"], "snare": "dotted_semicircle"}
SH3_H = {"wub": ["arch", "half_arch", "dashed_semicircle"], "snare": "quarter_circle_with_endpoints"}
state(T(T2B - B16), "DROP 2b scene, built BEHIND the void: CROSSED FAN PAIR (flat: it slams at 1.0 LOW at y 0.70), PINK, size 0.66 - the line -> fan change hides in the void",
      unit="both", lit=True, pattern="fan", color="c2", size=0.66, x=0.25, y=Y_MID, wave=0.0, flow=0.0, yflip=0, symmetry="crossed", palette="hot")
gesture(T(T2B), "IMPACT DROP 2b (84.5441 - out of the 145 ms total sub void, the deepest low-band floor in the track): WHITE crossed hit, 4 LIT frames, size 1.0 on the low fan", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T2B + 0.100), "+100 ms: COLOUR SNAP - RED arrives (the break was blue / cyan / white) and THE BLOOM: a DOUBLE ARCH (THE ARCS) at the TOP of the band at its cap 0.50, crossed and HELD through the 2-bar hole the music leaves after the slam (r3: the held cross, the bloom) - as MIRROR x 0.75 (the same bytes) so the un-cross can ramp",
      unit="both", color="c1", pattern="double_arch", size=0.50, y=Y_TOP, symmetry="mirror", x=0.75)
gesture(T(on("lead", 50, 1.1)), "bar 1: the lead at 84.663 - PINK stab, 4 frames", "color_snap", color="c2", frames=4)
hand_stabs(50, [(1.4, "wub", 0.40), (2.3, "wub", 0.32)], "bar 1 of DROP 2b: the bass pumps the arches DOWN from the cap (a tall shape contracts on the note)")
black(T(tb(50, 2)), "bar 1 beat 1.5 (the hole): BLACK STAB, 3 frames - the rig plays the 8th the music leaves out")
size_stab(T(tb(50, 7)), "bar 1 beat 2.75: the arches BREATHE - 0.50 -> 0.30 and back over 100 ms (the hole is the rig's to fill)", 0.30, 100, [0, 1, 3])
yflip_cut(T(tb(50, 4)), "bar 1 beat 2 (the music rests): YFLIP CUT - the arches flip and HOLD the flip to beat 3.5 (a zero-motion cut)", 1, round((tb(50, 10) - tb(50, 4)) * 1000.0, 1))
yflip_cut(T(tb(50, 10)), "bar 1 beat 3.5: ... and flip back (the second cut)", 0, 300)
gesture(T(tb(50, 6)), "bar 1 beat 2.5: R SOLO 0.4 beat (L dark, back a frame before the burst) - the r3 alternation", "solo", unit="R", beats=0.4)
burst(T(tb(50, 8)), "beat 3 (85.39 - the music rests in the hole, so the template stab lands on the grid beat): 8 Hz burst 375 ms on the held X")
pchop(T(on("wub", 50, 12)), "bar 1 (r3): the family's second word - SHAPE CHOP double_arch -> ARCH on the wub at 85.812, an 8th", "arch", onsets="wub")
size_stab(T(on("wub", 50, 12)), "... and the wub contracts the arch to 0.30 under the chop (the same note, the other dimension)", 0.30, 150, [0, 1, 5], onsets="wub")
gesture(T(on("wub", 50, 12)), "... and the arch flashes PINK on the same note (4 frames)", "color_snap", color="c2", frames=4)
black(T(tb(50, 14)), "and-of-4: BLACK STAB, 3 frames")
gesture(T(on("lead", 51, 0)), "bar 2 (86.236, the lead on the downbeat): PINK stab, 4 frames", "color_snap", color="c2", frames=4)
hand_stabs(51, [(4, "wub", 0.38), (6, "wub", 0.34)], "bar 2: the two bass notes in the hole contract the arches")
burst(T(on("snare", 51, 8)), "bar 2 (the one snare in the hole, 87.075): 6 Hz burst 250 ms", hz=6.0, ms=250)
yflip_cut(T(on("vocal", 51, 10)), "bar 2: the vocal at 87.293 - YFLIP CUT, 200 ms (it returns BEFORE the next syllable flips it again: a return coincident with the next flip moves no byte)", 1, 200, onsets="vocal")
yflip_cut(T(on("vocal", 51, 12.8)), "bar 2: ... and the syllable at 87.586 cuts it again, 300 ms", 1, 300, onsets="vocal")
bar1_bed(T2B, "drop2b", "crossover", "shockwave", pal="bloodmoon")
FILL53 = on("kick", 52, 0)                               # 87.908: drop2b_fill_b53 (+17 dB) - the groove resumes
uncross(T(FILL53), "bar 3 (87.908, drop2b_fill_b53 - the groove resumes, +17 dB): UN-CROSS over one beat (0.40 span) - the held X opens into a pair on the fill", beats=1.01, span=0.40,
        land_label="the un-cross lands (88.335): MIRROR x 0.35")
state(T(FILL53 + 1.01 * BEAT + 0.001), "statement bars 3-4 (88.336): CARRIER A - the FAN PAIR x 0.35, y 0.70 at the ride aperture 0.35 (the cap at that height: every arc chop inherits a safe size; the bass pumps it UP to 0.97), RED - the same-family swap in the light", unit="both", pattern="fan", x=0.35, y=Y_MID, size=RIDE_AP)
wipe(T(on("snare", 53, 4)), "gesture bar 4 (the snare at 90.03): WIPE-THROUGH at the measured 0.6 span - the fans travel THROUGH each other", beats=1.01, span=0.6)
black(T(on("snare", 53, 4) + 1.01 * BEAT - 0.03), "bar 4: black stab hides the wipe's snap back")
CUES[-1]["_auto"] = True
stairs_rt(T(tb(52, 10)), "gesture bar 3 slot 10: ROUND-TRIP STAIRS - the fans converge through centre (0.35 -> 0.85) and re-open")
SA3 = on("kick", 54, 0)
state(T(SA3), "statement bars 5-6 (91.305): CARRIER B - the ARCH (the family as the carrier) at Y_TALL 0.85 at its cap 0.42 (P1-3 b), x 0.30, PINK (the 4-bar colour event); the bass pumps it DOWN", unit="both", pattern="arch", size=TALL_AP, y=Y_TALL, x=0.30, color="c2")
stairs_rt(T(tb(54, 4)), "gesture bar 5 beat 2: ROUND-TRIP STAIRS - the arches converge through centre (0.30 -> 0.80) and re-open")
pattern(B(54), "r3 L/R SPLIT FLIP: L goes RED for 2 beats in every 4 against R pink (T4, per 2 beats) - bars 54-55", "lasers", 1, 2,
        {"color": {"unit": "L", "tokens": {"a": "c1"}, "steps": "a-------........"}})
stairs_rt(T(on("kick", 55, 4)), "gesture bar 6 (the kick at 93.40): ROUND-TRIP STAIRS - the arches converge through centre and re-open (0.6 span/beat)")
SPIN3 = on("kick", 56, 0)
state(T(SPIN3), "HERO bars 7-8 (94.685): THE SPUN ARCH - opposed spin 0.15 at the top of the band, size 0.50 = worst_dev_size_cap(1.0, 1.0) so the extent rule never pumps it (L14), x 0.30, RED; the two arches counter-rotate - the r3 scissor word; bed ducks",
      unit="both", symmetry="opposed", pattern="arch", spin={"v": 0.15, "ccw": False}, size=0.50, x=0.30, y=Y_TOP, color="c1")
burst(T(on("snare", 56, 8)), "bar 7 (the snare at 95.52): 8 Hz burst 375 ms under the spin")
stairs_rt(T(tb(56, 12)), "bar 7 beat 4: ROUND-TRIP STAIRS under the spin - the spun arches converge and re-open (opposed: the mirror ramp)")
gesture(T(on("lead", 57, 0)), "bar 8 (the lead at 96.374 - the dip begins): PINK stab, 4 frames", "color_snap", color="c2", frames=4)
lstep(T(on("snare", 57, 8)), "bar 8 (the snare at 97.213, the dip): the spun arches CONTRACT to 0.34 and hold to the rest (the room sinks with the music)", "size", 0.34, round((97.83 - on("snare", 57, 8) - 0.01) * 1000.0, 1), env=[0, 20, 0], onsets="snare")
REST3 = 97.83
RE3 = on("kick", 58, 0)                                  # 98.052: drop2b_fill_b59 (+16 dB out of the dip)
lstep(T(REST3), "the dip's last 8th (97.83 -> 98.052, 222 ms): the beams out - the void before the internal re-entry", "lit", 0, round((RE3 - REST3) * 1000.0, 1))
void_bed(REST3 + 0.001, RE3, "2b dip rest")                # P2-8: the bed at 0 for the internal re-entry's void
bed_restore(RE3, "2b re-hit")
state(T(RE3 - 0.060), "the re-entry's scene, inside the dark: the spin STOPS (spin 0, angle 0 restated), MIRROR x 0.30, the ARCH at 0.42 (the re-hit pops it to the cap 0.50), RED",
      unit="both", symmetry="mirror", spin={"v": 0.0, "ccw": False}, x=0.30, size=0.42, color="c1")
gesture(T(RE3), "RE-HIT (98.052, drop2b_fill_b59 - the internal re-entry out of the dip): COLOURED, not white - pink on the red arches, size 0.50 (the cap), 4 frames", "rehit", size=0.50, color="c2", frames=4)
lstep(T(tb(58, 4)), "bar 9 beat 2 (the hole after the re-entry: the arches BREATHE - 0.42 -> 0.30 and back over 400 ms)", "size", 0.30, 400, env=[5, 6, 5])
yflip_cut(T(tb(58, 8)), "bar 9 beat 3 (still the hole): YFLIP CUT, 300 ms - the rig plays the beat the music leaves out", 1, 300)
stairs_rt(T(tb(58, 9)), "bar 9 slot 9: ROUND-TRIP STAIRS - the arches converge through centre (0.30 -> 0.80) and re-open")
stairs_rt(T(tb(59, 4)), "bar 10 beat 2: ROUND-TRIP STAIRS - converge and re-open, landing 400 ms clear of the canon entry")
gesture(T(on("lead", 59, 0)), "bar 10 (the lead at 99.76): PINK stab, 4 frames", "color_snap", color="c2", frames=4)
gesture(T(tb(59, 1.5)), "bar 10 slot 1.5 (the lead at 99.97): L SOLO half a beat (R dark), landing before the round trip (P2-4)", "solo", unit="L", beats=0.5)
yflip_cut(T(on("vocal", 59, 4)), "bar 10 (the vocal at 100.18): YFLIP CUT, 300 ms", 1, 300, onsets="vocal")
yflip_cut(T(on("vocal", 59, 10)), "bar 10 (the vocal at 100.81): YFLIP CUT, 300 ms", 1, 300, onsets="vocal")
FILL61 = on("kick", 60, 0)                               # 101.431: drop2b_fill_b61 - the groove resumes
state(T(FILL61), "statement bars 11-12 (101.43, drop2b_fill_b61): CARRIER C - the FAN PAIR in CANON (R answers L an 8th late) x 0.28, y 0.70 (0.35), RED (the arch -> fan swap in the light)",
      unit="both", pattern="fan", symmetry="canon", canon_offset="1/8", x=0.28, y=Y_MID, size=RIDE_AP, color="c1")
stairs_rt(T(FILL61 + 0.002), "bar 11 (101.43): ROUND-TRIP STAIRS under canon - the fans converge through centre (0.28 -> 0.78) and re-open, R an 8th late")
wipe(T(on("snare", 61, 4)), "bar 12 (the snare at 103.56): WIPE-THROUGH 0.6 under canon", beats=1.01, span=0.6)
black(T(on("snare", 61, 4) + 1.01 * BEAT - 0.03), "bar 12: black stab hides the wipe's snap back")
CUES[-1]["_auto"] = True
stairs_rt(T(tb(62, 12)), "bar 13 beat 4: ROUND-TRIP STAIRS on the river - the gradient fans converge through centre (0.26 -> 0.76) and re-open (after the burst)")
HERO3 = on("kick", 62, 0)
state(T(HERO3), "HERO bars 13-14 (104.815): THE RIVER - the fans with the SEG16 GRADIENT flowing (flow 0.28, the bench-verified 16-segment bank; the r2 unlock S8) at the hero height 0.85 (aperture 0.41), canon; bed ducks",
      unit="both", color="seg16", flow=0.28, y=Y_HERO, size=HERO_AP, x=0.26)
burst(T(on("snare", 62, 8)), "bar 13 (the snare at 105.67): 8 Hz burst 375 ms on the river")
gesture(T(tb(63, 13.5)), "bar 14 slot 13.5: R SOLO half a beat (P2-4: after the round trip lands)", "solo", unit="R", beats=0.5)
gesture(T(on("snare", 53, 12)), "bar 4 (the snare at 90.88): L SOLO half a beat (R dark)", "solo", unit="L", beats=0.5)
gesture(T(tb(60, 10)), "bar 11 slot 10: L SOLO half a beat under canon (after the round trip lands)", "solo", unit="L", beats=0.5)
EX3 = on("kick", 64, 0)
state(T(EX3), "statement bars 15-16 (108.19): the EXIT - the gradient stops: RED, x 0.32, y 0.62 (the fans come down with the filter)", unit="both", color="c1", flow=0.0, x=0.32, y=Y_FLAT, size=0.50)
stairs_rt(T(on("snare", 64, 8)), "bar 15 (the snare at 109.04): ROUND-TRIP STAIRS - the fans converge through centre (0.32 -> 0.82) and re-open into the exit")
_EXT3 = [on("snare", 65, 4), on("snare", 65, 8), on("wub", 65, 11), on("wub", 65, 14)]
for k, (t_, sz_) in enumerate(zip(_EXT3, (0.44, 0.38, 0.32, 0.26))):
    black(T(t_), "the EXIT %d/4: 3-frame cut on the hit at %.3f" % (k + 1, t_))
    nxt_ = _EXT3[k + 1] if k + 1 < len(_EXT3) else tb(66)
    d_ = nxt_ - t_
    size_stab(T(t_ + 0.003), "exit ladder %d/4: the aperture steps down to %.2f and HOLDS to the next cut" % (k + 1, sz_), sz_, round((d_ - 0.003) * 1000.0, 1), [0, int(d_ / 0.025) + 2, 0], onsets="snare" if k < 2 else "wub")
X3 = []
G3 = [(tb(50, 8), tb(50, 8) + 0.40), (on("snare", 51, 8), on("snare", 51, 8) + 0.30), (on("snare", 56, 8), on("snare", 56, 8) + 0.40), (on("snare", 62, 8), on("snare", 62, 8) + 0.40)]
W3 = emit_ride("drop2b", tb(51), tb(66) - 0.05, sizes=SZ_UP9, x_busy=X3,
               quiet_kick=0.30, quiet_wub=0.20, quiet_snare=0.30, budget=150, snare_cycle="cpxcp", wub_cycle="pps", punch=(0.18, -0.18, 0.22, -0.16, 0.20, -0.14),
               gate_busy=G3, dark_spans=[(REST3 - 0.02, RE3 + 0.02), (tb(65, 3), tb(66)), (FILL61 - CANON_S - 0.03, FILL61 - 0.001)], pat_busy=[(tb(65), tb(66))],
               canon_spans=[(FILL61, tb(66))],
               shapes=[(tb(51), FILL53 + 1.01 * BEAT, SH3_D), (FILL53 + 1.01 * BEAT, SA3, SH3), (SA3, SPIN3, SH3_A), (SPIN3, REST3, SH3_S), (RE3, FILL61, SH3_M), (FILL61, HERO3, SH3), (HERO3, EX3, SH3_H), (EX3, tb(66), SH3)],
               size_override=[(tb(51), FILL53, SZ_DN9), (SA3, SPIN3, SZ_DN9H), (SPIN3, REST3, SZ_DN9), (RE3, FILL61, SZ_DN9)])
bar_blacks("drop2b", tb(52), tb(65), avoid=[(REST3 - 0.3, RE3 + 0.3), (HERO3 - 0.2, HERO3 + 0.1)])
lead_flashes("drop2b", tb(52), tb(65), color="c2", lvl_min=0.85, avoid=[(REST3 - 0.3, RE3 + 0.3), (tb(54) - 0.2, tb(56) + 0.1)])
emit_rests("drop2b", T2B, tb(65), W3, solo_first="L", prefer_solo=True,
           avoid=[(T2B - 0.1, tb(51, 1)), (FILL53 - 0.1, FILL53 + 0.6), (SA3 - 0.1, SA3 + 0.3), (SPIN3 - 0.1, SPIN3 + 0.3), (REST3 - 0.3, RE3 + 0.4), (FILL61 - 0.1, FILL61 + 0.6), (HERO3 - 0.1, HERO3 + 0.4)])
ride_bed_span(tb(51), SPIN3)                               # P1-4: the echo stops at the spin hero ...
ride_bed(58, 4)                                            # ... resumes at the re-entry, stops at the river hero ...
ride_bed(64, 1)                                            # ... and takes the exit bar
hero(SPIN3, REST3 - 0.001, "the spun arches, bars 7-8", led="depth_wave")
hero(HERO3, EX3, "the seg16 river, bars 13-14", led="starfield")
cue(B(54), "bed: movers center bloom under the arches", "movers", "program", {"name": "center_bloom"})
cue(B(53, 8), "bed: ceiling row_tide (program change every < 4 bars: 3.5 bars after the slam's shockwave)", "ceiling", "program", {"name": "row_tide"})
cue(B(58), "bed: movers scatter chase after the re-entry", "movers", "program", {"name": "scatter_chase"})
cue(B(58), "bed: ceiling beat_bloom", "ceiling", "program", {"name": "beat_bloom"})
cue(B(64), "bed: movers ballyhoo for the exit", "movers", "program", {"name": "ballyhoo"})
cue(B(64), "bed: ceiling row_tide for the exit (program change every <= 4 bars)", "ceiling", "program", {"name": "row_tide"})
pattern(B(65), "bed: exit - movers decay with the last hits", "movers", 1, 1, {"dim": {"base": 0.04, "hit": 0.22, "steps": "....x...6..4..2."}})
pattern(B(65), "bed: exit - ceiling decays", "ceiling", 1, 1, {"dim": {"base": 0.04, "hit": 0.20, "steps": "....x...5......."}})
plan(50, section="drop2b (r3)", statement="84.5441: scene CROSSED pink FANS, LOW (behind the 264 ms void; pre-hit flash before it) -> WHITE crossed 4 LIT fr at 1.0 -> RED + THE DOUBLE ARCH bloom at the top (0.50 - the one tall statement that keeps Y_TOP: its cap) at +100 ms, the X HELD through the 2-bar hole the music leaves (r3)",
     ticks="hand-authored ON the onsets: pink stab on the lead 84.663; the wubs 84.689 / 84.785 contract the arches DOWN from the cap; SHAPE CHOP double_arch -> arch on the wub 85.812 (THE ARCS announced)",
     gestures="white_hit, YFLIP CUT (beat 2, held to beat 3.5, then the flip back), R SOLO (beat 2.5, 0.4 beat - back a frame before the burst), 8 Hz burst (beat 3), shape chop + contraction + pink flash on the wub 85.812, black stab (and-of-4)",
     bed="void dark (state) -> movers 0.25 x scale + crossover (opens at byte 17-25) + pose AUTO; ceiling WHITE POP + shockwave, rests 0.10; triangle dips; hue bloodmoon",
     why="Rank 3: the pre-hit flash, the held cross on the BLOOM (the music leaves a 2-bar hole after this slam, so the X holds for the hole and opens on the fill the groove returns on), the solo alternation - strictly more words than drop 2; the bloom is a tall shape so it lives at the top where its cap is 0.50")
for b in range(51, 66):
    plan(b, section="drop2b (r3)",
         statement={51: "the X held on the double arch; the two bass notes and the one snare of the hole answered", 52: "87.908 drop2b_fill_b53: UN-CROSS on the fill -> CARRIER A: FAN PAIR x 0.35, y 0.70 (0.35), red", 54: "CARRIER B: the ARCH at Y_TALL 0.85 (cap 0.42 - P1-3 b) x 0.30, PINK (colour event); L red / R pink split per 2 beats (54-55)",
                    56: "HERO (94.685): THE SPUN ARCH - opposed spin 0.15 at the top, 0.50, red; bed ducks (the ride bed STOPS here - P1-4)", 57: "the dip: the spun arches contract to 0.34; rest 97.83 with the bed DARK on every surface (P2-8)", 58: "98.052 RE-HIT (pink, 0.50) out of the dip: spin off, MIRROR x 0.30, the arch; the bed restored", 59: "the hole: the arches breathe; the voice cuts the picture",
                    60: "101.43 drop2b_fill_b61: CARRIER C - FAN PAIR in CANON x 0.28, y 0.70, red (entered behind a static 211 ms)", 62: "HERO (104.815): THE RIVER - the fans + the SEG16 gradient at y 0.85 (0.41), canon; bed ducks", 64: "the EXIT: the gradient stops, RED, x 0.32, y 0.62", 65: "the four-cut ladder 0.44 / 0.38 / 0.32 / 0.26 on the last hits, then the cut with the filter (111.587) as a lit:false STATE - shared under canon, so BOTH heads cut on the instant (P0-3 b)"}.get(b, "held"),
         ticks=(RIDE % ("an ARC (arch / dashed_semicircle / semicircle_with_endpoints / double_arch / half_arch / dashed_quarter_circle; on the arch carriers never a flat fan)", "an ARC snap (quarter_circle_with_endpoints / dotted_semicircle)") + "; R an 8th late under canon from bar 60 (the crack's chops to L)" if b != 65 else "THE EXIT: 3-frame cuts on the last four hits with the aperture stepping DOWN and HOLDING between them"),
         gestures={51: "pink stab (86.236), 6 Hz burst (87.075), yflip x2 on the vocal", 52: "UN-CROSS on the fill, ROUND-TRIP STAIRS (slot 10)", 53: "WIPE-THROUGH 0.6 (90.03) + black stab, L SOLO (90.88)", 54: "ROUND-TRIP STAIRS beat 2 (0.30 -> 0.80 -> 0.30)", 55: "ROUND-TRIP STAIRS (the kick 93.40)", 56: "8 Hz burst (95.52), ROUND-TRIP STAIRS beat 4 under the spin", 57: "pink stab (96.37), the contraction, the rest (97.83)", 58: "RE-HIT, the breath, ROUND-TRIP STAIRS (slot 9)",
                   59: "pink stab (99.76), L SOLO (slot 1.5), yflip x2 (100.18 / 100.81), ROUND-TRIP STAIRS beat 2 landing 400 ms clear of the canon entry", 60: "ROUND-TRIP STAIRS under canon on the fill, L SOLO (slot 10)", 61: "WIPE-THROUGH 0.6 under canon + black stab", 62: "8 Hz burst (105.67), ROUND-TRIP STAIRS beat 4 on the river", 63: "R SOLO (slot 13.5)", 64: "ROUND-TRIP STAIRS (109.04) into the exit", 65: "four 3-frame cuts + the held ladder"}.get(b, "-") + (" · rest in the music's gap (1 per 2 bars, never inside a sweep or a burst)" if b < 65 else ""),
         bed=("bed DUCKED (state) under the spun arches, the ride bed stopped" if b in (56, 57) else "bed DUCKED (state) under the river" if b in (62, 63) else "decays with the music" if b == 65 else "movers DIP chase (3-beat cycle) + crossover / center_bloom / scatter_chase / ballyhoo; ceiling rests 0.10, pulses on 1 every other bar; triangle heartbeat - stopped before each hero"),
         why={51: "the hole after the slam: the X HOLDS for two bars (nothing moves the geometry) while the bass contracts the arches and the voice cuts the picture - the un-cross waits for the fill the groove returns on", 54: "change the CARRIER every 4 bars and let the FAMILY carry: the arch at Y_TALL (0.15 of the band off the ceiling, 8 % of size), with the colour event and the r2+ L/R split",
              56: "the scissor is the between-drops wow, reserved for rank >= 3: on the ARCH (asymmetric, so the spin READS), sized to the worst-dev cap 0.50 at the top, stabs DOWN, the bed ducked to 0.08 with NO ride pulse through it (v1.0's ride bed pulsed the ceiling to 0.25 for 38 % of the hero)", 58: "the second internal re-entry with its own void (the dip's last 8th, the bed at 0 for it) and a COLOURED re-hit at the cap - the second hit must not out-shout the first",
              60: "canon (the pair's signature rhythmic word, rank >= 2) for the back half, the fans rung to arcs; the canon holds to the cut, which is a STATE so it lands on both heads", 62: "the 16-segment gradient at full resolution on the fans at the hero height - colour IS the statement; one gradient bank, drop body only", 64: "the exit subtracts: the gradient stops, the pair comes down the band, the ladder contracts on the music's last four hits, then the cut WITH the filter"}.get(b, "ride: the bass RUNGS the arcs, the crack snaps and chops, the kicks walk the pair; a sweep in three of every four bars"))

# ══════════════════════════════════════════════════════════════════════
# BREAKDOWN  bars 66-73 (111.587 -> 125.108)   breakdown   palette ice (blue)
# ══════════════════════════════════════════════════════════════════════
FLOOR = 118.3541                                         # breakdown_floor (bar 71, annex): the bottom of the decay
# P0-3 b: the cut with the filter is a STATE - under canon the right unit replays EXCURSIONS an 8th late but the BASE state is shared, so `lit: false` as a statement lands on both heads on the instant (v1.0's `lit 0` step reached R 211 ms after the filter closed); the step stays for the dark's accounting
state(B(66), "EXIT: the filter closes on the bar line (111.593, breakdown_start) - the lasers cut WITH it on BOTH heads (a lit:false STATE, shared under canon) and stay out 6.8 s (the silence the arrival needs)", unit="both", lit=False)
state(T(FLOOR), "THE ARRIVAL (118.354, the breakdown floor): after 6.8 s of laser silence one COARSE DASHED CIRCLE (a tall shape at Y_TALL 0.85, under its cap 0.42) arrives, BLUE, thin (0.26), liquid (wave 0.10), unison - the pattern changed in the dark (no `angle`: the R pin holds - P1-2)",
      unit="both", lit=True, pattern="coarse_dashed_circle", color="c1", size=0.26, x=0.5, y=Y_TALL, wave=0.10, flow=0.0, spin={"v": 0.0, "ccw": False}, yflip=0, symmetry="unison", palette="ice")
lstep(T(FLOOR + 0.10), "v1.2.1 P1-1: the arrival draws in AND BREATHES in one CH8 gesture - size 0.26 -> 0.40 over 8 frames (the aperture draws it; CH16 write-on is refused), HOLDS 46 frames, then contracts back over 60 frames at 0.6 bytes a frame, wholly smooth. v1.2 spent a second event pinning the statement at 0.40 and then held all 32 laser bytes BIT-IDENTICAL for 214 frames (5.36 s, the longest lit freeze in the show); this is the same instrument build 1's plane uses and it costs one event, not two",
      "size", 0.40, 2850, env=[8, 46, 60])
VOC_OUT = 119.972                                        # the second vocal phrase ends
VOC_IN = 123.757                                         # the last phrase before build 1
# v1.2.1 P1-1: v1.2 held the circle BIT-IDENTICAL for 214 consecutive frames
# (5.36 s, the longest lit freeze in the show) and the section's own note
# promised a rest and a return that were never written. Three authored
# events - 0.4 per bar against a 1.5 cap - buy both, in the register build 1
# already proves works: ONE continuous CH8 breath over two bars, then the
# circle OUT under the voice and back for the last phrase.
state(T(tb(72)), "v1.2.1 THE BREAKDOWN REST (121.727, the bar-72 line): the circle goes OUT under the vocal phrase - the section note's own promise, 'rests for the voice'. A `lit: false` STATEMENT, so the dark holds to the next statement and is not truncated (P1-4)",
      unit="both", lit=False)
state(T(VOC_IN), "v1.2.1 ... and RETURNS for the last phrase (123.757, the measured phrase start): the same coarse dashed circle, smaller (0.34) - the last word of the breakdown is quieter than its arrival, and it holds 0.92 s to the dark beat",
      unit="both", lit=True, size=0.34)
lstep(T(tb(74) - 0.431), "the dark beat before build 1 (124.68 -> 125.108): hides the circle -> line change (cross-class)", "lit", 0, 431)
cue(B(66), "bed hue voltage under the blue circle", "look", "palette", {"name": "voltage"})
cue(B(66), "bed: movers silhouette (sky) for the breakdown", "movers", "pose", {"name": "sky"})
cue(B(66), "bed: movers breakdown drift", "movers", "program", {"name": "breakdown_drift"})
cue(B(66), "bed: ceiling embers", "ceiling", "program", {"name": "embers"})
dim_state(B(66), "ceiling", 0.25, "bed: ceiling dim back to 0.25 after the drop (the pattern below holds it low)")
dim_state(B(66), "triangle", 0.25, "bed: triangle back to 0.25")
pattern(B(66), "bed: movers hold 2 beats dark with the cut, then a low bed", "movers", 1, 1, {"dim": {"base": 0.0, "hit": 0.12, "steps": "0-------x-------"}})
pattern(B(66), "bed: ceiling dark 2 beats, then embers at 0.10", "ceiling", 1, 1, {"dim": {"base": 0.0, "hit": 0.10, "steps": "0-------x-------"}})
onset_lane(B(67), "bed: the triangle is the voice - one syllable in three", "triangle", 7, "vocal", {"dim": {"base": 0.04, "hit": 0.22, "steps": "x.."}})
onset_lane(B(66), "bed: the movers breathe on the filtered bass (wub lane, every other note)", "movers", 2, "wub", {"dim": {"base": 0.06, "hit": 0.18, "steps": "x."}})
for tp in (113.49, 119.97, 125.37):
    cue(T(tp - 0.05), "bed: the ceiling swells on the phrase end at %.2f (the real cadence)" % tp, "ceiling", "step", {"dim": "dim", "value": 0.20, "dur_ms": 700})
for b in range(66, 74):
    plan(b, section="breakdown",
         statement={66: "111.587 CUT to black with the filter (a lit:false STATE on both heads); dark 6.8 s", 70: "118.354 THE ARRIVAL: one blue COARSE DASHED CIRCLE at Y_TALL 0.85 (0.26 -> 0.40 over two beats, under the 0.42 cap), liquid", 73: "the dark beat before build 1 at 124.68"}.get(b, "dark" if b < 70 else "circle held"),
         ticks="-", gestures={70: "the size write-on (0.26 -> 0.40)", 73: "dark beat (124.68)"}.get(b, "-"),
         bed="movers sky silhouette + breakdown_drift, breathing on the filtered bass; ceiling embers, swelling on the phrase ends (113.49, 119.97, 125.37); triangle = the voice (1 in 3)",
         why="Breakdown (a filtered decay, no kick, no snare): <= 1 laser event per bar by law and a full dark bar - the laser silence is what makes the arrival an event; the circle (not in any drop's family) arrives on the measured floor of the decay and holds, liquid, under the last two phrases")


# ══════════════════════════════════════════════════════════════════════
# BUILD 1  bars 74-81 (125.108 -> 138.629)   build   THE LINE PAIR   palette ice (blue / cyan)
# ══════════════════════════════════════════════════════════════════════
B1 = tb(74)
state(T(B1 - 0.06), "v1.2 build1_start (125.111, +12.7 ms on bar 75 - the band re-enters at half power): THE PLANE. Two LINES (the line class) MIRROR x 0.20, size 0.40, LOW (y 0.62), coloured as a SEG16 GRADIENT with a slow forward FLOW (0.16) - a line pair reading as a plane, and for two bars the only thing moving in it is the colour walking the segments. The circle -> line change hides in the dark beat",
      unit="both", lit=True, pattern="line", symmetry="mirror", x=0.20, color="seg16", flow=0.16, size=0.40, y=Y_FLAT, wave=0.0, spin={"v": 0.0, "ccw": False})
BUILD1_FLASH = "c2"
lstep(T(tb(74, 3)), "v1.2 the plane BREATHES over two bars: size 0.40 -> 0.30 and back (54 frames out / 27 held / 54 back) - one continuous aperture move on CH8, the one truly continuous channel, where sixteen 80 ms x nudges used to be. It starts on the empty sixteenth (bar 74 slot 3): a texture is not a hit and is not owed an onset",
      "size", 0.30, round(2.0 * BAR * 1000.0, 1), env=[54, 27, 54])
lstep(T(tb(74, 11)), "v1.2 the plane DRIFTS: x 0.20 -> 0.30 and back over two bars (54 out / 27 held / 54 back) - the second slow move, on the other dimension and at a different phase, so nothing in the body lands twice on the same sixteenth",
      "x", 0.30, round(2.0 * BAR * 1000.0, 1), env=[54, 27, 54])
state(T(tb(75, 4)), "statement bar 75 (127.06): DASHED LINE pair (same class, in the light), x 0.26, size 0.30 - the pair converges and thins for the turn", unit="both", pattern="dashed_line", x=0.26, size=0.30)
angle_sweep(T(tb(75, 9)), "v1.2 THE SLOW TURN (bar 75 slot 9): the plane rotates a HALF TURN over 1.25 bars - 0.47 half-turns per second, the SLOW END of the measured smooth band (0.375-1.5), the calm counterpart of a drop 0.6-span/beat scan. It lands back on the horizontal (CH10 127 = 180 deg = deviation 0) and the pair is sized 0.30 for the WORST deviation in the move (the cap at y 0.62 is 0.31), so nothing pumps, and it finishes IN THE LIGHT before the rest",
            to=1.0, bars=1.25)
STAGE2B = on("kick", 78, 0)                              # 131.863: build1_stage2 - the kick enters (+14 dB)
yflip_cut(T(tb(76, 5)), "bar 76 slot 5: YFLIP CUT, 500 ms - the ONE cut in the body of build 1 (a free move on CH12: not a byte of the plane changes and the picture does)", 1, 500)
state(T(tb(76, 12)), "v1.2 THE BUILD-1 REST: the plane goes OUT on the last beat of bar 76 and the room is dark for 1.25 BARS, until the kick enters (131.863) - build1_stage2 is the re-light, not another tick. Two of build 1's eight body bars are silent. " + REST_NOTE,
      unit="both", lit=False)
state(T(STAGE2B), "build1_stage2 (131.876, the kick enters, +14 dB): out of the dark, LINE WITH ENDPOINTS, x 0.32, CYAN (the gradient stops - the approach is a colour), size 0.46. This statement IS the re-light (`lit: true` on the anchor - P1-4)", unit="both", lit=True, pattern="line_with_endpoints", x=0.32, color="c2", flow=0.0, size=0.46)
lstep(T(tb(78, 7)), "bar 78 slot 7: the plane CLOSES - x 0.32 -> 0.40 over a bar and a quarter and back (env 30 / 24 / 30 frames), the second and last slow position move of the body", "x", 0.40, 2100, env=[30, 24, 30])
gesture(T(on("snare", 79, 5.7)), "bar 79 (the snare at slot 6): the plane flashes BLUE, 4 frames - one colour word in the last body bar (the OTHER hue of the pair: a flash in the statement own colour moves no byte)", "color_snap", color="c1", frames=4)
lstep(T(tb(79, 13)), "bar 79 slot 13: the plane OPENS 0.46 -> 0.58 and settles on the last three sixteenths before the approach (env 6 / 4 / 2 frames)", "size", 0.58, 300, env=[6, 4, 2])
state(B(80), "statement bar 80 (135.25): SHORT LINE pair x 0.38, BLUE, size 0.50 - the pair tightens (the APPROACH begins: the last two bars are where a build may accelerate)", unit="both", pattern="short_line", x=0.38, color="c1", size=0.50)
lstep(T(on("lead", 80, 0)), "bar 80 (the lead at 135.25, lvl 0.5): WHITE stab, 4 frames - the build desaturates", "color", "white", 100, onsets="lead")
wipe(T(on("snare", 80, 8)), "bar 80 (the snare at 136.10): WIPE-THROUGH 0.6 - the lines pass through each other", beats=1.01, span=0.6)
black(T(on("snare", 80, 8) + 1.01 * BEAT - 0.03), "bar 80: black stab hides the wipe's snap back")
CUES[-1]["_auto"] = True
state(B(81), "statement bar 81 (136.94): x 0.44 - nearly one line, CYAN", unit="both", x=0.44, color="c2")
lstep(T(on("lead", 81, 10)), "bar 81 (the lead at 138.0): WHITE stab, 4 frames", "color", "white", 100, onsets="lead")
B2 = tb(82)
lstep(T(B2 - 0.425), "the dark beat before build 2 (138.20 -> 138.63): hides the line -> fan change (cross-class); the roll's last 8th is the black before the re-entry", "lit", 0, 425)
# v1.2: the 16 off-beat x NUDGES are gone. They were the shimmer the
# direction names - sixteen 80 ms x steps over eight bars, not one of them
# on a note - and one slow turn plus one size breath says more. The tick
# layer runs only in the APPROACH (bars 80-81).
NUDGE1 = []
XB1 = []
WB1 = emit_ride("build1", tb(80), B2 - 0.43, sizes=SZ_UP, x_busy=XB1,
                quiet_kick=0.0, quiet_snare=0.35, budget=22, snare_cycle="ccxc", punch=(0.16, -0.16, 0.20, -0.14), lanes_used=("kick", "snare"), walk=None)
lead_punches("build1", tb(80), B2 - 0.43, lvl_min=0.55, max_per_bar=2, x_busy=XB1 + x_spans(tb(80), B2))
# the flash is always the OTHER hue of the pair (a flash in the statement own colour moves no byte): cyan on the blue lines, blue on the cyan ones
lead_flashes("build1", tb(80), tb(81) - 0.01, color="c2", lvl_min=0.6)
lead_flashes("build1", tb(81), B2 - 0.43, color="c1", lvl_min=0.6)
cue(B(74), "bed hue voltage under the blue lines", "look", "palette", {"name": "voltage"})
cue(B(74), "bed: movers back to the program (pose auto)", "movers", "pose", {"name": "auto"})
cue(B(74), "bed: movers phrase fan", "movers", "program", {"name": "phrase_fan"})
cue(B(74), "bed: ceiling starfield", "ceiling", "program", {"name": "starfield"})
dim_state(B(74), "movers", 0.25, "bed: movers to the bed level for the build")
pattern(B(74), "bed: ceiling breathes on 1 (a beat, then back), once every FOUR bars (v1.2: the calm bed breathes over bars, like the beams)", "ceiling", 4, 2, {"dim": {"base": 0.08, "hit": 0.25, "steps": bars_str("x---_...........", "................", "................", "................")}})
pattern(B(74), "v1.2.1 P1-5: bed: movers dip on the and-of-2 ONCE in the body (was twice), re-phased every 3 beats - the movers are the surface the direction de-emphasises, and the events they give up here are what pays for the triangle's heartbeat below without moving L2's laser share", "movers", 8, 1, {"dim": {"base": 0.25, "hit": 0.08, "steps": bars_str("......x_........", "................", "................", "................", "................", "................", "................", "................")}})
pattern(B(74), "v1.2.1 P1-5: bed: THE TRIANGLE IS THE HEARTBEAT - the backbeat 16th of bar 1 and beat 3 of bar 3, every four bars (v1.2 cut the triangle 16 -> 4 events, 75 %, and the triangle is the one fixture that can pulse a build without competing with a beam)", "triangle", 4, 2, {"dim": {"base": 0.05, "hit": 0.22, "steps": bars_str("............x_..", "................", "........x_......", "................")}})
cue(B(78), "bed: ceiling charge (the riser program) from stage 2", "ceiling", "program", {"name": "charge"})
for b in range(74, 82):
    plan(b, section="build1",
         statement={74: "125.11 build1_start: THE PLANE - two LINES mirror x 0.20, size 0.40, y 0.62, coloured SEG16 with a slow forward flow 0.16; the size breath (slot 3) and the x drift (slot 11) run two bars each", 75: "DASHED LINE pair x 0.26, size 0.30 (slot 4) - the pair converges and thins for the turn", 76: "THE SLOW TURN runs (from bar 75 slot 9, 1.25 bars); YFLIP CUT slot 5; the REST opens on slot 12", 77: "DARK - the room is out for 1.25 bars, ending AT build1_stage2", 78: "131.88 build1_stage2 (the kick enters): LINE WITH ENDPOINTS x 0.32, CYAN, 0.46; the x close (slot 7) over 1.25 bars", 79: "blue flash (slot 6), the plane opens to 0.58 (slot 13)", 80: "SHORT LINE pair x 0.38, BLUE, 0.50; white stabs - THE APPROACH", 81: "x 0.44 (nearly one line), CYAN; the dark beat at 138.20"}.get(b, "held"),
         ticks=("v1.2: NONE in the body - the 16 off-beat x nudges are deleted (sixteen 80 ms steps, not one of them on a note) and the ride runs only in the approach" if b < 80 else "the snare 2-and-4 chops the gate on alternating heads; the kick punches x; the melody flashes the other hue"),
         gestures={75: "THE SLOW TURN (slot 9): an angle sweep of a HALF TURN over 1.25 bars - 0.47 half-turns/s, the slow end of the measured smooth band 0.375-1.5, sized 0.30 for the worst deviation so nothing pumps, landing back on the horizontal", 76: "YFLIP CUT (slot 5), then the 1.25-bar REST (slot 12)", 79: "blue colour snap on the snare (slot 6)", 80: "WHITE stab (135.25), WIPE-THROUGH 0.6 (136.10) + black stab", 81: "WHITE stab (138.0), the dark beat"}.get(b, "-"),
         bed="v1.2 CALM: movers phrase_fan, one dip every four bars; ceiling starfield, one breath every four bars, charge from bar 78; triangle = the backbeat every other bar",
         why="v1.2 DYNAMIC RANGE: build 1 is a PLANE, not a tick lane - one gradient statement, one size breath over two bars, one x drift over two bars, ONE cut, ONE slow turn, and then 1.25 bars of nothing so that the kick entering at 131.88 is an event. 8.25 -> 1.50 laser ev/bar in the body; the last two bars keep everything they had")

# ══════════════════════════════════════════════════════════════════════
# BUILD 2 / PRE-DROP PLATEAU  bars 82-89 (138.629 -> 152.15)   build   THE BEAM FANS densify   palette ice
# ══════════════════════════════════════════════════════════════════════
state(T(B2 - 0.05), "build2_start (138.629, the full band re-enters for 8 bars): the FAN PAIR (edge 51) MIRROR x 0.25, CYAN, size 0.55, y 0.62 - the line -> fan change hides in the dark beat",
      unit="both", lit=True, pattern="fan", symmetry="mirror", x=0.25, color="c2", size=0.55, y=Y_FLAT)
# v1.2: two kick swells in the body, not five - one per statement, so the
# aperture is a phrase mark and not a pulse. The pulse comes at bar 89.
for _b, _s in ((82, 0),):
    _tk = on("kick", _b, _s)
    size_stab(T(_tk), "build 2 bar %d: the kick on beat %d swells the fans 0.55 -> 0.86 - the ONE aperture hit in the body (v1.2: it was five)" % (_b, 1 if _s == 0 else 3), 0.86, 150, [0, 1, 4], onsets="kick")
lstep(T(tb(83, 6)), "v1.2 the fans BREATHE over two bars: 0.55 -> 0.72 and back (54 out / 27 held / 54 back) - the build climbs on ONE continuous aperture move across bars 83-84 instead of a swell a beat, and it starts on the empty sixteenth (slot 6) so the build does not speak only on bar lines",
      "size", 0.72, round(2.0 * BAR * 1000.0, 1), env=[54, 27, 54])
stairs_rt(T(on("snare", 83, 4)), "bar 83 (the snare at 140.74): ROUND-TRIP STAIRS - the fans converge through centre (0.25 -> 0.75) and re-open (0.6 span/beat)")
gesture(T(on("lead", 82, 5.7)), "bar 82 slot 6 (the melody): the fans flash BLUE, 4 frames - one colour word a bar, on the note", "color_snap", color="c1", frames=4)
yflip_cut(T(on("snare", 83, 10)), "bar 83 slot 10 (the snare): YFLIP CUT, 500 ms - one cut, held half a bar, instead of a chop lane", 1, 500, onsets="snare")
state(B(84), "statement bar 84 (142.01): DASHED-LINE FANS (edge 40 - the beam-fan family, in the light), x 0.32, BLUE", unit="both", pattern="dashed_line_fan", x=0.32, color="c1")
wipe(T(on("snare", 84, 8)), "bar 84 (the snare at 142.85): WIPE-THROUGH 0.6 - the fans pass through each other", beats=1.01, span=0.6)
black(T(on("snare", 84, 8) + 1.01 * BEAT - 0.03), "bar 84: black stab hides the wipe's snap back")
CUES[-1]["_auto"] = True
yflip_cut(T(on("vocal", 84, 4)), "bar 84 (the vocal at 142.43): YFLIP CUT, 400 ms", 1, 400, onsets="vocal")
yflip_cut(T(on("snare", 84, 13)), "bar 84 slot 13 (the snare): YFLIP CUT, 400 ms - the second cut, a bar and a half after the first, so the lane is not a clock", 1, 400, onsets="snare")
gesture(T(on("lead", 85, 2)), "bar 85 slot 2 (the melody): the fans flash CYAN, 4 frames - the one colour word between the statements", "color_snap", color="c2", frames=4)
lstep(T(on("snare", 85, 11)), "bar 85 slot 11 (the snare): the fans NARROW to 0.44 over two beats and hold (env 20 / 14 / 0) - the build tightens on one slow move, not on a stab a beat", "size", 0.44, 850, env=[20, 14, 0], onsets="snare")
state(B(86), "statement bar 86 (145.39): FINER DASHED-LINE FANS (the beams densify as the build climbs), x 0.38, CYAN", unit="both", pattern="finer_dashed_line_fan", x=0.38, color="c2")
stairs_rt(T(on("snare", 86, 4)), "bar 86 (the snare at 145.81): ROUND-TRIP STAIRS - the finer fans converge through centre (0.38 -> 0.88) and re-open")
gesture(T(on("snare", 86, 10)), "bar 86 slot 10 (the snare): the finer fans flash BLUE, 4 frames - the last colour word before the dark", "color_snap", color="c1", frames=4)
gesture(T(tb(86, 13)), "bar 86 slot 13: R SOLO half a beat (after the round trip lands - P2-4)", "solo", unit="R", beats=0.5)
state(T(tb(86, 15)), "v1.2 THE BUILD-2 REST: the beams go OUT on the last 16th of bar 86 and stay out for 1.04 bars - the 16th roll (148.764) is the re-light. The brief approaches by SUBTRACTION, and this is the subtraction: the biggest build in the show goes DARK for a bar before its last two. " + REST_NOTE,
      unit="both", lit=False)
ROLL = on("snare", 88, 0)                                # 148.764: the 16th roll (bar 89 annex) begins
state(T(ROLL), "bar -2 (148.77, the 16th roll): EVEN-FINER DASHED-LINE FANS x 0.44 (the pair nearly one) - WHITE is a stab, not a statement, so BLUE under the white stabs. This statement IS the re-light (`lit: true` on the anchor - P1-4)", unit="both", lit=True, pattern="even_finer_dashed_line_fan", x=0.44, color="c1")
burst(T(ROLL), "bar -2 beat 1: 6 Hz burst, 0.5 s on the 16th roll - it STROBES", hz=6.0, ms=500)
lstep(T(ROLL), "bar -2: WHITE stab (4 frames) under burst 1", "color", "white", 100, onsets="snare")
burst(T(on("snare", 88, 8)), "bar -2 beat 3 (149.716): 6 Hz burst, 0.5 s", hz=6.0, ms=500)
lstep(T(on("snare", 88, 8)), "bar -2: WHITE stab (4 frames) under burst 2", "color", "white", 100, onsets="snare")
onset_walk(ROLL + 0.10, ROLL + 0.10 + 0.95 * BAR, "snare", "bar -2: the 16th SNARES walk the pair on x - 15-byte steps on the roll's own 16ths, out through centre and back (P2-12: a tick voice at 0.6 span/beat; P1-1: ending on the statement's x). v1.2: the template RESTS four times so the lane's gaps are 1 / 2 / 3 sixteenths and not one value - it is the only x lane left in the build and L7b prices it against the snare's own 58 % modal share",
           rel="cf.c..cf...c.4")
state(T(on("snare", 89, 0)), "bar -1 (150.454): the pair CONTRACTS to 0.36 - the room gets smaller", unit="both", size=0.36)
burst(T(on("snare", 89, 0)), "bar -1 beat 1: 6 Hz burst, 0.5 s", hz=6.0, ms=500)
lstep(T(on("snare", 89, 0)), "bar -1: WHITE stab (4 frames) under burst 3", "color", "white", 100, onsets="snare")
burst(T(on("snare", 89, 8)), "bar -1 beat 3 (151.406): 6 Hz burst, 0.5 s", hz=6.0, ms=500)
lstep(T(on("snare", 89, 8)), "bar -1: WHITE stab (4 frames) under burst 4", "color", "white", 100, onsets="snare")
# v1.2 THE FAN BOUNCE, experiment 1 of 2 (the user: "try experimenting with
# bouncing fans up and down quickly for pulsations/beats for edm"). The last
# bar before the low-pass slam, on a FLAT fan pair at y 0.62 - flat, angle 0,
# no spin, so extent_apply leaves CH8 alone and only CH14 moves. Four bounces
# on the four beats, floor 0.20: |0.62 - 0.20| * 24 = 10.1 BYTES of travel,
# recovery ((5-1)/5) * 0.5 beat = 6.8 frames -> 1.49 bytes/frame, inside the
# measured ladder (usable 0.5, smooth 1.0, measured to 2.0), 1.7 frames per
# step. It replaces the second 16th-snare x WALK (14 x steps, one per 16th),
# so the last bar trades a horizontal shimmer for a vertical pulse ON the
# beat and costs the density laws four events instead of fourteen.
gesture(T(on("snare", 89, 0)), "v1.2 FAN BOUNCE x4 (bar -1, 150.454): the pair SNAPS DOWN to y 0.20 on each of the four beats and climbs back to 0.62 in 5 steps over an eighth - 10 bytes of CH14, 1.49 bytes/frame, the pulsation the user asked for, on the flat fan where CH8 holds still",
        "fan_bounce_x4", to=0.20, beats=0.5, steps=4)
state(T(on("snare", 89, 12)), "bar -1 beat 4 (151.827): size 0.26 - as small as it gets before the slam", unit="both", size=0.26)
# v1.2: NO ride in the body. Build 2 was the worst row in the show - 10.50
# laser ev/bar against drop 3 at 11.04, so the build WAS the drop - and the
# ride was where it came from. The body now carries four statements, two
# aperture words, one two-bar breath, three scans, a solo and a bar of
# darkness; the last two bars keep every burst, every white stab and the
# 16th-snare scan they always had.
WB2 = []
cue(B(82), "bed: movers crossover under the fans", "movers", "program", {"name": "crossover"})
cue(B(82), "bed: ceiling row_tide", "ceiling", "program", {"name": "row_tide"})
pattern(B(82), "v1.2.1 P1-5: bed: movers dip on an off-beat 8th ONCE in the body (was twice) - the mover dip and one ceiling breath are what pay for the triangle's pulse below, so L2's laser share does not move", "movers", 6, 1, {"dim": {"base": 0.25, "hit": 0.08, "steps": bars_str("..x_............", "................", "................", "................", "................", "................")}})
pattern(B(82), "v1.2.1 P1-5: bed: ceiling on 1 (a beat, then back), once every SIX bars", "ceiling", 6, 1, {"dim": {"base": 0.08, "hit": 0.25, "steps": bars_str("x---_...........", "................", "................", "................", "................", "................")}})
pattern(B(82), "v1.2.1 P1-5: bed: THE TRIANGLE IS THE PULSE - the sub quarter on every bar line of the odd cycles and an answering and-of-3 in the even one (5 hits where v1.2 left 3; the triangle lost 24 -> 6 events in v1.2 and it is the surface that can carry a build's heartbeat under a plane)", "triangle", 2, 3, {"dim": {"base": 0.05, "hit": 0.22, "steps": bars_str("x_..............", "..........x_....")}},
        vary={"cycle": ["A", "B"], "B": {"lanes": {"dim": {"steps": bars_str("x_..............", "................")}}}})
cue(B(86), "bed: ceiling charge (the riser program)", "ceiling", "program", {"name": "charge"})
pattern(B(88), "bed: movers freeze pose (focus) for the roll - one fast voice: the lasers (released at the slam)", "movers", 1, 1, {"pose": {"tokens": {"f": "focus"}, "steps": "f..............."}})
pattern(B(88), "bed: movers step down 0.25 -> 0.10 over the last 2 bars (the approach subtracts; v1.2: two steps, not four)", "movers", 2, 1, {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x---------------", "4---------------")}})
pattern(B(88), "bed: ceiling 0.25 -> 0.10 over the last 2 bars", "ceiling", 2, 1, {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x---------------", "4---------------")}})
for b in range(82, 90):
    plan(b, section="build2",
         statement={82: "138.629 build2_start (the full band): FAN PAIR mirror x 0.25, CYAN, 0.55, y 0.62; the kick swells it once", 83: "the fans BREATHE 0.55 -> 0.72 and back over bars 83-84 (one event from slot 6)", 84: "DASHED-LINE FANS x 0.32, BLUE", 85: "blue flash (slot 2), the fans narrow to 0.44 over two beats (slot 11)", 86: "FINER DASHED-LINE FANS x 0.38, CYAN; the REST opens on slot 15", 87: "DARK - a whole bar of room-dark before the roll", 88: "bar -2 (148.77, the 16th roll): EVEN-FINER fans x 0.44, blue under the white stabs - THE APPROACH", 89: "bar -1: contracts 0.36 -> 0.26 under the roll"}.get(b, "held"),
         ticks=("v1.2: NONE in the body - the whole ride and its lead punches are gone (12.00 -> 2.83 laser ev/bar). The body speaks in statements, two cuts, three colour words and one aperture hit" if b < 88 else "the 16th snares ladder the pair in and out on x (a 7-step template with FOUR RESTS, so the lane's gaps are 1 / 2 / 3 / 4 sixteenths and not one value); 6 Hz bursts + white stabs on beats 1 and 3"),
         gestures={82: "blue colour snap on the melody (slot 6)", 83: "ROUND-TRIP STAIRS (140.74): the fans converge through centre (0.25 -> 0.75) and re-open; YFLIP CUT (slot 10, 500 ms)", 84: "WIPE-THROUGH 0.6 (142.85) + black stab, YFLIP CUT (142.43), YFLIP CUT (slot 13, 400 ms)", 85: "blue colour snap (slot 2)", 86: "ROUND-TRIP STAIRS (145.81), blue colour snap (slot 10), R SOLO (slot 13), then THE REST (slot 15)", 87: "DARK", 88: "2 x 6 Hz bursts (0.5 s) + white stabs, the 16th-snare x WALK with rests", 89: "2 x 6 Hz bursts + white stabs, THE FAN BOUNCE x4 (the pulse: four snaps to y 0.20 on the four beats, 10 bytes of CH14 at 1.49 bytes/frame on the flat fan - it replaces the second x walk), the contraction"}.get(b, "-"),
         bed=("v1.2 CALM: movers crossover, one dip every three bars; ceiling row_tide, one breath every three bars, charge from bar 86; triangle = one sub pulse every two bars" if b < 88 else "movers FROZEN on focus, two steps 0.25 -> 0.10; ceiling 0.25 -> 0.10"),
         why=("v1.2 DYNAMIC RANGE: build 2 was the worst row in the show - 12.00 laser ev/bar against drop 3's 11.04, so the build WAS the drop and nothing in the room had been quiet for a minute. The beam fans still densify (fan -> dashed -> finer -> even finer) but on statements and slow moves, and bar 87 is BLACK: the brief approaches by subtraction and this is the subtraction" if b < 88 else
              "bars -2 / -1: the brief's approach at 16th-roll density - bursts and white stabs on the beats, the 16th snares themselves WALKING the pair on x (11-15 bytes a 16th = 0.6 span per beat for four 16ths, then back: a tick voice, not a sweep - P2-12), the aperture contracting to 0.26; then the low-pass SLAM"))

# ══════════════════════════════════════════════════════════════════════
# THE KILL  bars 90-91 (152.15 -> the void 154.685)   build   palette frost   THE LOW-PASS SLAM
# ══════════════════════════════════════════════════════════════════════
state(T(KILL), "filter_kill (152.15 - the LOW-PASS SLAM, the mel-novelty global maximum: the top collapses while the sub RISES): the beams SINK and NARROW - size 0.24, y 0.55, BLUE, the FAN, x 0.44",
      unit="both", pattern="fan", size=0.24, y=Y_LOW, color="c1", x=0.44, palette="frost")
lstep(T(KILL), "the slam's own transient: WHITE stab, 4 frames", "color", "white", 100, onsets="kick")
lstep(T(on("kick", 90, 2)), "the kick under the kill (152.366): x punch 0.44 -> 0.26 (23 bytes)", "x", 0.26, 80, onsets="kick")
black(T(tb(90, 12)), "bar 90 beat 4 (the filtered bed): BLACK STAB, 3 frames")
size_stab(T(on("wub", 90, 2)), "the sub's second note under the kill (152.366): the beams swell 0.24 -> 0.50 and settle", 0.50, 300, [0, 4, 8], onsets="wub")
yflip_cut(T(tb(90, 8)), "bar 90 beat 3: YFLIP CUT, 400 ms (the filtered bed breathes)", 1, 400)
lstep(T(tb(91) - 0.05), "bar 91 approach: the beams thin to 0.22 over the last 8th before the voice is alone (not under 0.20: a small beam on a still CH13/CH14 is a parked hot beam)", "size", 0.22, 140, env=[0, 4, 0])
kill_dark(VOX, TR, "kill_vox_only (153.84 - the filtered bed collapses, the voice alone)")
dim_state(T(KILL), "movers", 0.12, "the kill: movers sink to 0.12 (state; the ceiling is already at 0.10 from the approach)")
cue(T(KILL - 0.05), "bed: ceiling embers under the filtered bed", "ceiling", "program", {"name": "embers"})
cue(T(KILL - 0.05), "bed: movers breakdown drift", "movers", "program", {"name": "breakdown_drift"})
cue(T(KILL - 0.05), "bed: movers pose auto again", "movers", "pose", {"name": "auto"})
onset_lane(T(VR + 0.002), "bed: the triangle is the VOICE in the void (every syllable)", "triangle", 0.5, "vocal", {"dim": {"base": 0.0, "hit": 0.22, "steps": "x"}})
for b in (90, 91):
    plan(b, section="kill" if b == 90 else "kill / voidR",
         statement={90: "152.15 filter_kill (the low-pass SLAM): the fans SINK to y 0.55 and NARROW to 0.24, BLUE; the sub swells them to 0.50", 91: "153.84 kill_vox_only: BLACK on the instant, the 2-beat VOID ending AT the reprise"}[b],
         ticks={90: "white stab on the slam's transient; the sub's second note swells the beams; yflip on beat 3; the thin to 0.16", 91: "-"}[b],
         gestures={90: "white stab, yflip cut", 91: "the kill black + the void (bed dark as state + blackout)"}[b],
         bed="movers 0.12 + breakdown_drift, ceiling 0.08 embers on the kill; the void: all three dark, the triangle alone follows the voice",
         why="the analyst's instant: the only place in the track where the top collapses and the bottom gains at once - so the beams do what the spectrum does (sink, narrow, cool to blue) instead of cutting; the voice-only bar is the void the reprise slam needs")

# ══════════════════════════════════════════════════════════════════════
# THE REPRISE  bars 92-94 (155.5304 -> 160.61)   fill   palette acid (green / yellow - drop 2's colour, the callback)   family THE BLADES
# ══════════════════════════════════════════════════════════════════════
SHR = {"wub": ["tri_blade_propeller", "pinwheel", "x_cross", "thin_plus"], "snare": ["hourglass", "diamond"]}
state(T(TR - B16), "REPRISE scene, built BEHIND the void: CROSSED FAN PAIR, YELLOW, size 0.66, LOW (y 0.70), palette acid (drop 2's colours - the callback)",
      unit="both", lit=True, pattern="fan", color="c2", size=0.66, x=0.25, y=Y_MID, wave=0.0, flow=0.0, yflip=0, symmetry="crossed", palette="acid")
gesture(T(TR), "REPRISE SLAM (155.5304 - the largest positive RMS step in the file, +10.77 dB): WHITE crossed hit, 4 LIT frames, size 1.0 on the low fan", "white_hit", frames=4, crossed=True, size=1.0)
state(T(TR + 0.100), "+100 ms: COLOUR SNAP - GREEN (drop 2's colour returns); the X HOLDS through beat 1 as MIRROR x 0.75 (the same bytes) at the slam fan's own size 0.66 (P1-5: the held X is the biggest picture of the bar, not the 0.35 ride aperture; the bar-1 blade chop carries its own companion stab to the cap)", unit="both", color="c1", symmetry="mirror", x=0.75, size=0.66)
pchop(T(TR + 0.110), "bar 1: the family announced under the held X - SHAPE CHOP fan -> TRI-BLADE PROPELLER (THE BLADES) on the first wub (155.597, a frame after the white hit releases the aperture), an 8th (the companion takes the aperture to the cap for its frames)", "tri_blade_propeller", onsets="wub")
uncross(T(TR + BEAT), "beat 2 (155.953): UN-CROSS over one beat (0.40 span)", beats=1.01, span=0.40, land_label="beat 3: the un-cross lands - MIRROR x 0.35")
lstep(T(tb(92, 6)), "bar 1 beat 2.5 (the bar is empty after the slam - the rig plays the 8ths the music leaves out): L-ONLY aperture stab 0.66 -> 0.95 (the brief's beat-2 word, one head; P1-5: not a solo under the un-cross ramp)", "size", 0.95, 150, unit="L", env=[0, 1, 5])
# v1.1 (P2-3): no stairs after the un-cross lands - bar 1's x word is the un-cross
gesture(T(tb(92, 8.4)), "bar 1 slot 8.4 (after the un-cross lands): R SOLO 0.52 beat (L dark) - the bar's rest in the music's own hole (L8: >= 1/8)", "solo", unit="R", beats=0.52)
chop(T(tb(92, 10.5)), "bar 1 slot 10.5: gate chop L (3 frames) - the off-beat 8th", unit="L")
chop(T(tb(92, 11)), "bar 1 slot 11: gate chop R (3 frames)", unit="R")
yflip_cut(T(tb(92, 12)), "beat 4: YFLIP CUT, 180 ms (back before the canon's static window)", 1, 180)
gesture(T(tb(92, 12)), "beat 4: YELLOW stab, 4 frames, into the chop chain", "color_snap", color="c2", frames=4)
black(T(tb(92, 13)), "slot 13: BLACK STAB, 3 frames - the last CH1 instant before the canon entry (P0-3: the 211 ms before a canon statement are static, so R replays nothing)")
bar1_bed(TR, "reprise", "ping_pong", "beat_bloom", pal="jungle")
CANR = tb(93)
state(T(CANR), "bar 2 (157.22, the 1/8 bass pulse): CANON (R answers L an 8th late - the blades ping-pong), x 0.32, the ride aperture 0.35 (every blade in the chain inherits the cap)", unit="both", symmetry="canon", canon_offset="1/8", x=0.32, size=RIDE_AP)
_wubs93 = [t for t, lv in onsets("wub", tb(93), tb(94) - 0.05)]
chop_chain(_wubs93, ["pinwheel", "x_cross", "thin_plus", "tri_blade_propeller"], "wub", "bar 2 THE CHOP CHAIN - the 1/8 bass switches the blade on every note (pinwheel / x_cross / thin_plus / propeller), each HELD to the next note",
           last_ms=round((tb(94) - _wubs93[-1]) * 1000.0, 1))   # the last blade holds exactly to the bar line = the canon's end (P0-2 / P0-3 c: no excursion live across the exit)
# P0-2 / P0-3 c: the canon ENDS on the bar-94 downbeat - the 16-kick roll is a unison roll (alternating heads at 16ths really alternate), and the pre-hit flash, the last-kick black and the void reach BOTH heads: no gate pulse is ever armed inside the void
state(T(tb(94)), "bar 3 (158.911, the 16-kick roll): the canon ENDS - MIRROR x 0.30, YELLOW (the colour event), the ride aperture 0.35", unit="both", symmetry="mirror", color="c2", x=0.30, size=RIDE_AP)
stairs_rt(T(tb(94) + 0.005), "bar 3 beat 1: ROUND-TRIP STAIRS over the roll's first eight kicks - the pair converges through centre (0.30 -> 0.80) and re-opens (0.6 span/beat)")
gesture(T(on("snare", 94, 4)), "bar 3 (the snare at 159.327): GREEN stab, 4 frames, on the yellow fans", "color_snap", color="c1", frames=4)
stairs_rt(T(tb(94, 8.2)), "bar 3 beat 3: ROUND-TRIP STAIRS over the roll's last kicks, landing before the void", beats=0.95)
lstep(T(VOID3 - 0.075), "r4 PRE-HIT FLASH: 2 frames of white on the last 16th before the void (after the last-kick black, before the void: both heads, no gate pulse armed inside the blackout)", "color", "white", 50)
black(T(on("kick", 94, 14)), "bar 3: BLACK STAB on the roll's second-to-last kick (160.406) - the void 200 ms later is the roll's last word (P2-14: no two CH1 off-edges inside 100 ms)")
WR = emit_ride("reprise", tb(93), VOID3 - 0.03, sizes=SZ_UP,
               quiet_kick=0.0, quiet_wub=0.0, quiet_snare=0.0, snare_cycle="x", wub_cycle="s", kick_gate=True, kick_cycle="cxcs", punch=(0.20, -0.20, 0.24, -0.18),
               gate_busy=[(on("kick", 94, 14) - 0.13, VOID3)], shapes=SHR, walk=None, canon_spans=[(CANR, tb(94))])
pattern(T(TR), "bed: movers DIP on an off-beat 8th, re-phased every 3 beats (the odd cycle against the bar) - bars 1-3", "movers", 1, 3,
        {"dim": {"base": 0.25, "hit": 0.06, "steps": "..x_............"}}, vary={"cycle": ["A", "B", "A"], "B": {"lanes": {"dim": {"steps": "......x_........"}}}, "cycle_beats": 3})
pattern(T(TR), "bed: the ceiling PULSES 0.10 -> 0.25 on 1, re-phased every 3 beats (v1.2: the movers are OFF for the reprise, so the CEILING carries the odd cycle against the 4-beat bar - L7d)", "ceiling", 1, 3,
        {"dim": {"base": 0.10, "hit": 0.25, "steps": "x---_..........."}},
        vary=_odd_to_ceiling(TR, {"cycle": ["A", "B", "A"], "B": {"lanes": {"dim": {"steps": "....x---_......."}}}}))
pattern(T(TR), "bed: triangle heartbeat on 1", "triangle", 1, 3, {"dim": {"base": 0.06, "hit": 0.25, "steps": "x_.............."}})
plan(92, section="reprise (fill)", statement="155.5304 REPRISE SLAM: scene CROSSED yellow FANS, LOW (behind the 2-beat void) -> WHITE crossed 4 LIT fr at 1.0 -> GREEN at +100 ms (drop 2's colour: the callback), the X held through beat 1 at the slam fan's own 0.66 (P1-5) -> un-cross on beat 2 -> mirror x 0.35",
     ticks="SHAPE CHOP fan -> tri_blade_propeller on the wub 155.597 (THE BLADES announced; its companion stab takes the aperture to the cap for the chop's 8 frames); the bar is empty after the slam, so the rig plays its 8ths: an L-ONLY aperture stab on beat 2.5 (the brief's one-head word, not a solo under the ramp), gate chops L / R on 10.5 and 11",
     gestures="white_hit, UN-CROSS, R SOLO 0.52 beat on beat 3 (the bar's rest, L8), YFLIP CUT (beat 4, 180 ms) + yellow stab, black stab (slot 13 - the last CH1 instant before the canon entry: the 211 ms before it are static)",
     bed="void dark (state) -> movers 0.25 x scale + ping_pong + pose AUTO; ceiling WHITE POP + shockwave, rests 0.10; triangle dips; hue jungle",
     why="the largest RMS step in the file gets the full template (metered as a FILL: the 3-bar sprint into the final void has no density cap); the colour is drop 2's - a reprise IS a callback; the held X is bigger than r2's (0.66 vs 0.62) and smaller than r4's (0.70): the reserved word grows with the rank")
plan(93, section="reprise (fill)", statement="157.22: CANON (R an 8th late), x 0.32, the ride aperture 0.35", ticks="THE CHOP CHAIN: the 1/8 bass switches the blade on every note - pinwheel / x_cross / thin_plus / propeller, each HELD to the next note (= one switch, 197-238 ms), the last blade held exactly to the bar line (the canon's end, one switch); the kicks alternate gate chop (L under canon) / x punch / size stab; the snares punch x",
     gestures="-", bed="movers dip chase (3-beat cycle); ceiling pulse on 1; triangle heartbeat", why="the chop-heavy word at its purest: per-note shape switching on the bass's own 8ths, and the canon makes the two heads ping-pong the blades")
plan(94, section="reprise (fill)", statement="158.911: the canon ENDS - MIRROR x 0.30, YELLOW (colour event); black on the roll's second-to-last kick 160.406; pre-hit flash 160.535; VOID 160.61", ticks="THE 16-KICK ROLL under MIRROR: the kicks alternate gate chop (L / R really alternating, 211 ms per unit - v1.0's canon put R an 8th late) / x punch / size stab; the snares punch x; the wubs swell",
     gestures="ROUND-TRIP STAIRS over the roll's first eight kicks (0.30 -> 0.80 -> 0.30), green stab (159.327), ROUND-TRIP STAIRS over the last kicks landing before the void, black stab (160.406), pre-hit flash (2 frames white, both heads), the VOID", bed="movers dip chase; ceiling pulse; triangle heartbeat",
     why="the roll into the void: every kick answered on a different lane (the roll keeps its pulse at 16ths across gate + x + size, never more than 8 chops per second per unit), the pair scanning the room at the measured 0.6 span/beat, then the black, the flash and the void - all on BOTH heads, so no gate pulse is armed inside the blackout and the drop-3 white is four frames on both (P0-2)")
plan(93, section="reprise (fill)", statement="157.22: CANON (R an 8th late), x 0.32", ticks="THE CHOP CHAIN: the 1/8 bass switches the blade on every note - pinwheel / x_cross / thin_plus / propeller, each HELD to the next note (= one switch, 197-238 ms); the kicks alternate gate chop / x punch / size stab; the snares punch x",
     gestures="-", bed="movers dip chase (3-beat cycle); ceiling pulse on 1; triangle heartbeat", why="the chop-heavy word at its purest: per-note shape switching on the bass's own 8ths, and the canon makes the two heads ping-pong the blades")
plan(94, section="reprise (fill)", statement="158.911: YELLOW (colour event), x 0.30; pre-hit flash 160.47; black on the last kick 160.522", ticks="THE 16-KICK ROLL: the kicks alternate gate chop (L/R, 211 ms per unit) / x punch / size stab - the fast end on gate, x and size; the snares punch x; the wubs swell",
     gestures="STAIRS 0.08 -> 0.68 in a beat over the first four kicks, green stab (159.327), REVERSE STAIRS over the last (159.75), pre-hit flash, black stab", bed="movers dip chase; ceiling pulse; triangle heartbeat",
     why="the roll into the void: every kick answered on a different lane (the roll keeps its pulse at 16ths across gate + x + size, never more than 8 chops per second per unit), the pair scanning the room at the measured 0.6 span/beat, then the black and the void")

# ══════════════════════════════════════════════════════════════════════
# THE FINAL VOID  bar 95 (160.61 -> 162.291)   void
# ══════════════════════════════════════════════════════════════════════
kill_dark(VOID3, T3, "final_void (160.61 - the top collapses; the only near-silence in the track at 160.775; the solo vocal 160.85-162.15)")
onset_lane(T(VOID3), "bed: the triangle ALONE follows the solo vocal in the void (every syllable)", "triangle", 1, "vocal", {"dim": {"base": 0.0, "hit": 0.25, "steps": "x"}})
plan(95, section="void3", statement="160.61 final_void: BLACK on the instant (the top collapses), the 2-beat VOID ending AT drop 3; the DROP 3 scene built inside it", ticks="-", gestures="the void (bed dark as state + blackout)",
     bed="all three dark; the triangle alone follows the solo vocal", why="the music's own one-bar void (the only near-silence between 13.6 and 188.5 s): the room does exactly what the music does for exactly as long; the voice alone gets the triangle")


# ══════════════════════════════════════════════════════════════════════
# DROP 3  bars 96-112 (162.291 -> 189.39)   rank 4   palette inferno (c1 yellow, c2 red)   family THE DOTTED POLYGONS
# ══════════════════════════════════════════════════════════════════════
SH4 = {"wub": ["dotted_triangle", "dotted_square", "finer_dotted_triangle", "dotted_circle", "two_dotted_circles"], "snare": ["triangle_vertices", "square_vertices", "pentagon_vertices"]}
SH4_C = {"wub": ["dotted_square", "finer_dotted_circle", "circle_with_points"], "snare": ["hexagon_vertices", "octagon_vertices"]}   # over the dotted-circle carrier: no flat fan (P2-1)
SH4_S = {"wub": ["dotted_circle", "finer_dotted_circle"], "snare": "pentagon_vertices"}
SH4_H = {"wub": ["dotted_triangle", "dotted_circle", "two_dotted_circles", "dotted_square"], "snare": ["octagon_vertices", "hexagon_vertices"]}
SH4_L = {"wub": ["finer_dotted_triangle", "circle_with_points", "dotted_square"], "snare": ["square_vertices", "triangle_vertices"]}
state(T(T3 - B16), "DROP 3 scene, built BEHIND the 2-beat void: CROSSED FAN PAIR (flat: it slams at 1.0 LOW at y 0.70), RED, size 0.66, palette inferno - the blades -> fan change hides in the void",
      unit="both", lit=True, pattern="fan", color="c2", size=0.66, x=0.25, y=Y_MID, wave=0.0, flow=0.0, yflip=0, spin={"v": 0.0, "ccw": False}, symmetry="crossed", palette="inferno")
gesture(T(T3), "IMPACT DROP 3 (162.291 - full scale EXACTLY on bar 97, out of the one-bar void; the pre-hit flash was 160.47): WHITE crossed hit, 4 LIT frames, size 1.0 on the low fan", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T3 + 0.100), "+100 ms: COLOUR SNAP - YELLOW arrives (the kill and the void were blue / green); the X HOLDS through beat 1 as MIRROR x 0.75 (the same bytes) at 0.70 - the BIGGEST held X of the show (P1-5: r2 0.62 -> reprise 0.66 -> r4 0.70; the bar-1 polygon chops carry their own companion stabs to the cap)", unit="both", color="c1", symmetry="mirror", x=0.75, size=0.70)
pchop(T(T3 + 0.110), "bar 1 (r4): the family announced under the held X - SHAPE CHOP fan -> DOTTED TRIANGLE (THE DOTTED POLYGONS) on the first wub (162.383, a frame after the white hit releases the aperture), an 8th", "dotted_triangle", onsets="wub")
gesture(T(tb(96, 2)), "bar 1 beat 1.5: RED stab, 4 frames (the X is not disturbed by geometry)", "color_snap", color="c2", frames=4)
gesture(T(tb(96, 3)), "bar 1 slot 3: the SEG32 GRADIENT flashes under the held X, 4 frames (P2-10: the r4 callback announced in bar 1)", "color_snap", color="seg32", frames=4)
uncross(T(T3 + BEAT), "beat 2 (162.714): UN-CROSS over one beat (0.40 span; one both-ramp)", beats=1.01, span=0.40, land_label="beat 3: the un-cross lands - MIRROR x 0.35")
lstep(T(tb(96, 6)), "bar 1 beat 2.5: R-ONLY aperture stab 0.70 -> 0.97 (the brief's beat-2 word on one head; P1-5: not a solo under the un-cross ramp)", "size", 0.97, 150, unit="R", env=[0, 1, 5])
burst(T(on("snare", 96, 8)), "beat 3 - THE SNARE (163.129): 8 Hz burst 375 ms")
gesture(T(on("lead", 96, 8)), "beat 3: the lead at 163.132 - RED stab, 4 frames", "color_snap", color="c2", frames=4)
size_stab(T(on("wub", 96, 8.7)), "bar 1: the wub at 163.204 pumps the fan to 0.92", 0.92, 150, [0, 1, 5], onsets="wub")
size_stab(T(tb(96, 11)), "bar 1 slot 11: the fans BREATHE 0.35 -> 0.60 and back over 100 ms (the 8th the music leaves empty)", 0.60, 100, [0, 1, 3])
yflip_cut(T(on("kick", 96, 12)), "beat 4 word (T6): YFLIP CUT on the kick at 163.573, 300 ms", 1, 300, onsets="kick")
lstep(T(on("kick", 96, 12)), "beat 4: the kick at 163.573 -> x punch 0.35 -> 0.17 (23 bytes)", "x", 0.17, 80, onsets="kick")
pchop(T(on("wub", 96, 13)), "bar 1 (r4): the second word - SHAPE CHOP fan -> DOTTED SQUARE on the wub at 163.663, an 8th", "dotted_square", onsets="wub")
gesture(T(on("lead", 96, 13)), "bar 1: the lead at 163.657 - RED stab, 4 frames", "color_snap", color="c2", frames=4)
gesture(T(tb(96, 4)), "bar 1 beat 2: RED stab, 4 frames, as the un-cross begins", "color_snap", color="c2", frames=4)
black(T(tb(96, 15)), "bar 1 slot 15: BLACK STAB, 3 frames - the last 16th before bar 2")
bar1_bed(T3, "drop3", "ballyhoo", "shockwave", pal="ember")
CAN4 = tb(97, 4)
state(T(tb(97)), "statement bars 2-9 (163.981): CARRIER A - the FAN PAIR x 0.30, y 0.70 (0.35), YELLOW", unit="both", x=0.30, y=Y_MID, size=RIDE_AP, color="c1")
# P0-3 d: the canon enters on BEAT 2 of bar 97 behind a static 211 ms (v1.0 entered on the bar line and R re-drew bar 1's last chop + yflip for 100 ms: the only sub-floor holds in the file)
state(T(CAN4), "bar 2 beat 2 (164.404): CANON for 8 bars (R answers L an 8th late - the r4 word) - entered behind 211 ms with no excursion live, so R replays nothing", unit="both", symmetry="canon", canon_offset="1/8")
stairs_rt(T(tb(97, 8)), "gesture bar 2 beat 3: ROUND-TRIP STAIRS under canon - the fans converge through centre (0.30 -> 0.80) and re-open, R an 8th late")
stairs_rt(T(tb(98, 0.5)), "gesture bar 3 slot 0.5: ROUND-TRIP STAIRS under canon, landing before the wipe", beats=0.9)
wipe(T(on("snare", 98, 8)), "gesture bar 3 (the snare at 166.51): WIPE-THROUGH 0.6 under canon (R crosses an 8th late)", beats=1.01, span=0.6)
black(T(on("snare", 98, 8) + 1.01 * BEAT - 0.03), "bar 3: black stab hides the wipe's snap back")
CUES[-1]["_auto"] = True
stairs_rt(T(tb(98, 15)), "gesture bar 3 slot 15: a short ROUND-TRIP STAIRS (one beat, 13-byte steps) into bar 4", span=0.27, beats=0.5, steps=8)
stairs_rt(T(on("kick", 99, 4)), "gesture bar 4 (the kick at 167.77): ROUND-TRIP STAIRS - converge through centre and re-open (0.6 span/beat)")
gesture(T(tb(99, 13)), "bar 4 slot 13: R SOLO half a beat (P2-4: after the round trip lands)", "solo", unit="R", beats=0.5)
stairs_rt(T(tb(103, 9)), "bar 8 slot 9: ROUND-TRIP STAIRS into the arpeggio - converge and re-open, landing on the fill", beats=0.85)
# v1.1: no stairs on the crossed X (bars 14-15) - under crossed a both-x ladder folds at centre and bounces (P2-5); the X's words are the chain, the seg32 and +-0.10 widens
SB4 = on("kick", 100, 0)
state(T(SB4), "statement bars 5-6 (169.06): CARRIER B - the DOTTED CIRCLE (the family as the carrier) at Y_TALL 0.85 at its cap 0.42 (P1-3 b), x 0.26, RED (the 4-bar colour event); the bass pumps it DOWN; canon holds", unit="both", pattern="dotted_circle", size=TALL_AP, y=Y_TALL, x=0.26, color="c2")
stairs_rt(T(tb(100, 8)), "gesture bar 5 beat 3: ROUND-TRIP STAIRS - the dotted circles converge through centre (0.26 -> 0.76) and re-open, R an 8th late")
pattern(B(100), "r4 L/R SPLIT FLIP: L goes YELLOW for 2 beats in every 4 against R red (T4, per 2 beats) - bars 100-101", "lasers", 1, 2,
        {"color": {"unit": "L", "tokens": {"a": "c1"}, "steps": "....a-------...."}})
stairs_rt(T(tb(101, 0.5)), "gesture bar 6 slot 0.5: ROUND-TRIP STAIRS - the dotted circles converge and re-open, landing before the wipe", beats=0.9)
wipe(T(on("snare", 101, 8)), "gesture bar 6 (the snare at 171.15): WIPE-THROUGH 0.6 - the dotted circles pass through each other (R an 8th late)", beats=1.01, span=0.6)
lstep(T(tb(100, 6)), "bar 5 beat 2.5 (the and-of-2 the music leaves empty under the split): the dotted circles BREATHE 0.50 -> 0.40 and back over 100 ms", "size", 0.40, 100, env=[0, 1, 3])
black(T(on("snare", 101, 8) + 1.01 * BEAT - 0.03), "bar 6: black stab hides the wipe's snap back")
CUES[-1]["_auto"] = True
FILL103 = on("kick", 102, 0)
state(T(FILL103), "statement bars 7-8 (172.42, drop3_fill_b103): CARRIER A again - the FAN PAIR x 0.34, y 0.70 (0.35), YELLOW (the same-family swap in the light)", unit="both", pattern="fan", x=0.34, y=Y_MID, size=RIDE_AP, color="c1")
stairs_rt(T(FILL103 + 0.002), "bar 7 (172.42): ROUND-TRIP STAIRS on the fill - the fans converge through centre (0.34 -> 0.84) and re-open")
stairs_rt(T(tb(102, 8.2)), "bar 7 beat 3: ROUND-TRIP STAIRS again (two scans on the fill bar)")
yflip_cut(T(on("vocal", 103, 0)), "bar 8 (the vocal at 174.11): YFLIP CUT, 300 ms", 1, 300, onsets="vocal")
burst(T(on("snare", 103, 4)), "bar 8 (the snare at 174.55): 8 Hz burst 375 ms")
yflip_cut(T(on("vocal", 103, 10)), "bar 8 (the vocal at 175.18): YFLIP CUT, 300 ms", 1, 300, onsets="vocal")
# v1.2 THE FAN BOUNCE, experiment 2 of 2: a DROP RIDE PULSE. Bar 8 of drop 3
# rides CARRIER A - the flat FAN PAIR at y 0.70, angle 0, no spin - so
# extent_apply leaves CH8 alone and the whole gesture is CH14. TWO bounces,
# not `fan_bounce_x4`: four would put drop 3 at 12.04 laser ev/bar, one
# hundredth over L4's cap of 12, and the drops are approved - the experiment
# does not get to spend a drop's density budget. Both land ON A TRANSCRIBED
# BASS NOTE (the wub at 174.333 and 175.073; authored on their sixteenths, 9-10 ms ahead), which is also
# what keeps the bar-grid gap histogram off its modal value: a straight
# 1-and-3 pair read 38 % against L7b's 35 % cap, and the bass is not on the
# beat here anyway. Floor 0.25: |0.70 - 0.25| * 24 = 10.8 BYTES, recovery
# ((4-1)/4) * 0.5 beat = 6.3 frames -> 1.70 bytes/frame, the top of the
# measured ladder's smooth band, in 4 steps of 52.8 ms (4 and not the
# default 5, because at 142 BPM five steps of an eighth are 42 ms each and
# the engine floors every event at 50 ms - five would overlap and L5 reads
# that as two excursions on one dimension). Under CANON the right head
# replays each bounce an eighth late: the pulse gets the two-head signature.
gesture(T(tb(103, 2)), "v1.2 FAN BOUNCE (drop 3 bar 8 slot 2, 174.324 - 9 ms ahead of the transcribed bass note at 174.333, inside the 25 ms the critic calls on the sound): the RIDE PULSE - the fan pair SNAPS DOWN to y 0.25 and climbs back to 0.70 in 4 steps over an eighth (10.8 bytes of CH14 at 1.70 bytes/frame). The bass made VERTICAL instead of an aperture stab, on the one carrier in the drop flat enough to take it without the size cap pumping",
        "fan_bounce", to=0.25, beats=0.5, steps=4)
gesture(T(tb(103, 9)), "v1.2 FAN BOUNCE (drop 3 bar 8 slot 9, 175.063 - 10 ms ahead of the bass note at 175.073): the second half of the pulse, so the bar reads as a pulsation and not a one-off",
        "fan_bounce", to=0.25, beats=0.5, steps=4)
# ...and BOTH are marked `_auto`, so `laser_instants` does not report them to
# emit_ride as the answer to those two bass notes. Without it the ride reads
# the notes as already answered, drops its own rung there and re-phases the
# whole chop chain of bars 8-11: 14 tick values of an APPROVED drop changed
# for an experiment. The bounce is a LAYER on the ride, not a replacement for
# it - the note keeps its shape chop and gains a vertical pulse, on a
# dimension nothing else in the drop uses.
for _c in CUES[-2:]:
    _c["_auto"] = True
FILL105 = on("kick", 104, 0)
state(T(FILL105), "statement bars 9-10 (175.79, drop3_fill_b105 - the lead ARPEGGIO begins): x 0.30, the fans; the melody's 16ths walk the pair", unit="both", x=0.30)
onset_walk(FILL105 + 0.05, tb(106) - 0.05, "lead", "tick bars 9-10: the LEAD ARPEGGIO walks the pair on x - every melody 16th steps it 15 bytes along a round trip from the statement's x (the fast scan on the melody's own line; P1-1 / P2-12: exact count, no snap)")
gesture(T(on("snare", 105, 8)), "bar 10 (the snare at 178.34): L SOLO half a beat", "solo", unit="L", beats=0.5)
SPIN4 = on("kick", 106, 0)
state(T(SPIN4), "HERO bars 11-12 (179.20): THE SPUN CIRCLE WITH POINTS - opposed spin 0.15 at the top of the band, size 0.50 = worst_dev_size_cap(1.0, 1.0) (L14), x 0.30, YELLOW - the points orbit; the canon ends; bed ducks",
      unit="both", symmetry="opposed", pattern="circle_with_points", spin={"v": 0.15, "ccw": True}, size=0.50, x=0.30, y=Y_TOP, color="c1")
burst(T(on("snare", 106, 8)), "bar 11 (the snare at 180.04): 8 Hz burst 375 ms under the spin")
REST106 = tb(106, 3.3)
lstep(T(REST106), "bar 11 slot 3.3: a REST - both heads out 290 ms under the spun circle with NOTHING else moving (space is a note: the one still 3-sixteenth gap of the phrase, so the wire's gap histogram keeps four values)", "lit", 0, 270)
stairs_rt(T(tb(106, 12)), "bar 11 beat 4: ROUND-TRIP STAIRS under the spin - the spun circles converge through centre (0.30 -> 0.80) and re-open (opposed: the mirror ramp)")
gesture(T(tb(107, 7)), "bar 12 slot 7: R SOLO half a beat (P2-4: between the two round trips)", "solo", unit="R", beats=0.5)
stairs_rt(T(tb(107, 9.5)), "bar 12 slot 9.5: a short ROUND-TRIP STAIRS (1.2 beats, 0.36 span) landing before the seg32 X arrives", span=0.36, beats=0.6)
yflip_cut(T(on("vocal", 107, 9)), "bar 12 (the vocal at 181.47): YFLIP CUT, 300 ms", 1, 300, onsets="vocal")
gesture(T(on("lead", 107, 12)), "bar 12 (the lead at 182.15): RED stab, 4 frames", "color_snap", color="c2", frames=4)
HERO4 = on("kick", 108, 0)
state(T(HERO4), "HERO bars 13-14 (182.58, the 1/8 bass island): the CROSSED X on the WIDE FAN (geo 158) with the SEG32 GRADIENT flowing (flow 0.28 - the finest bank the fixture has; the callback to 2b's river) at the hero height 0.85 (aperture 0.41); the spin stops (spin 0, angle 0 restated); bed ducks",
      unit="both", symmetry="crossed", pattern="wide_fan", spin={"v": 0.0, "ccw": False}, color="seg32", flow=0.28, x=0.25, y=Y_HERO, size=HERO_AP)
hide_black(T(HERO4), "bar 13: 3-frame black ON the hero instant - the spun circles becoming the crossed wide fan (L +57 bytes) is a cut, and the cut hides here (P2-5)")
_wubs108 = [t for t, lv in onsets("wub", HERO4 + 0.03, tb(109) - 0.05)]
chop_chain(_wubs108, ["dotted_triangle", "dotted_circle", "two_dotted_circles", "dotted_square"], "wub", "bar 13 THE CHOP CHAIN on the 1/8 bass island - the X switches shape on every bass note, each HELD to the next",
           last_ms=round((on("wub", 109, 4) - _wubs108[-1]) * 1000.0 - 6.0, 1))   # the last blade holds to the bar-14 bass note (184.694), the chain's own rule
burst(T(on("snare", 109, 8)), "bar 14 (the snare at 185.11): 8 Hz burst 375 ms on the X")
yflip_cut(T(on("vocal", 109, 10)), "bar 14 (the vocal at 185.32): YFLIP CUT, 300 ms", 1, 300, onsets="vocal")
EX4 = on("kick", 110, 0)
state(T(EX4), "statement bars 15-16 (185.94, drop3_fill_b111): the EXIT begins - the gradient stops: RED on the X, and the X COMES DOWN the band with the filter (y 0.62, size 0.44 - P2-2: the exit is not a hero; the CH14 move rides the colour cut)", unit="both", color="c2", flow=0.0, size=0.44, y=Y_FLAT)
_EXT4 = [on("wub", 111, 2), on("kick", 111, 4), on("wub", 111, 6), KOUT]
for k, (t_, sz_) in enumerate(zip(_EXT4[:3], (0.36, 0.30, 0.24))):
    black(T(t_), "THE FOUR-STAB EXIT %d/4: 3-frame cut on the hit at %.3f" % (k + 1, t_))
    d_ = _EXT4[k + 1] - t_
    size_stab(T(t_ + 0.003), "exit ladder %d/3: the aperture steps down to %.2f and HOLDS to the next cut" % (k + 1, sz_), sz_, round((d_ - 0.003) * 1000.0, 1), [0, int(d_ / 0.025) + 2, 0], onsets="wub" if k != 1 else "kick")
lstep(T(KOUT), "THE FOUR-STAB EXIT 4/4 = outro_cut (188.49, the SUB IS KILLED while the top plays on - the largest negative low-band step in the file): the lasers go BLACK with the sub, 188.49 -> 189.333 (2 beats, the music's own gap), ending AT the last hit", "lit", 0, round((LAST - KOUT) * 1000.0, 1))
state(T(LAST - 0.060), "the last hit's scene, inside the dark: the X on the wide fan at 0.50, RED", unit="both", size=0.50, color="c2")
gesture(T(LAST), "THE LAST HIT (189.333, one more full-scale hit on bar 113): RE-HIT - YELLOW on the red crossed wide fan, size 0.70, 4 frames (coloured, not white: the second hit must not out-shout the first)", "rehit", size=0.70, color="c1", frames=4)
state(T(END_T - 0.001), "189.389: the show ENDS DARK - lit:false after the last hit's four frames (the voice over the decay gets the bed, not the beams)", unit="both", lit=False)
X4 = list(X_LANES[-1:])
G4 = [(on("snare", 96, 8), on("snare", 96, 8) + 0.40), (on("snare", 103, 4), on("snare", 103, 4) + 0.40), (on("snare", 106, 8), on("snare", 106, 8) + 0.40), (on("snare", 109, 8), on("snare", 109, 8) + 0.40)]
W4 = emit_ride("drop3", tb(97), tb(111) - 0.05, sizes=SZ_UP9, x_busy=X4,
               quiet_kick=0.38, quiet_wub=0.20, quiet_snare=0.38, budget=140, snare_cycle="pcxpc", wub_cycle="ppsp", punch=(0.18, -0.18, 0.22, -0.16, 0.20, -0.14),
               gate_busy=G4, dark_spans=[(KOUT - 0.05, LAST), (CAN4 - CANON_S - 0.03, CAN4 - 0.001), (REST106 - 0.22, REST106 + 0.37), (SPIN4 - CANON_S - 0.12, SPIN4 - 0.001)], pat_busy=[(tb(110, 12), LAST)],
               canon_spans=[(CAN4, SPIN4)],
               shapes=[(tb(97), SB4, SH4), (SB4, FILL103, SH4_C), (FILL103, SPIN4, SH4), (SPIN4, HERO4, SH4_S), (HERO4, EX4, SH4_H), (EX4, tb(111), SH4_L)],
               size_override=[(SB4, FILL103, SZ_DN9H), (SPIN4, HERO4, SZ_DN9)])
bar_blacks("drop3", tb(97), tb(106), avoid=[(SPIN4 - 0.2, SPIN4 + 0.1), (HERO4 - 0.2, HERO4 + 0.1)])
lead_flashes("drop3", tb(97), tb(110), color="c2", lvl_min=0.55, max_per_bar=2, avoid=[(tb(100) - 0.2, tb(102) + 0.1), (HERO4 - 0.1, EX4)])
emit_rests("drop3", T3, tb(110), W4, solo_first="R", prefer_solo=True,
           avoid=[(T3 - 0.1, tb(97, 1)), (CAN4 - 0.3, CAN4 + 0.3), (SB4 - 0.1, SB4 + 0.3), (FILL103 - 0.1, FILL103 + 0.5), (SPIN4 - 0.1, SPIN4 + 0.3), (REST106 - 0.3, REST106 + 0.5), (HERO4 - 0.1, HERO4 + 0.5)])
ride_bed_span(tb(97), SPIN4)                               # P1-4: the echo stops at the spin hero; the X hero follows it; the exit bar takes its own
ride_bed(110, 1)
hero(SPIN4, HERO4 - 0.001, "the spun circle with points, bars 11-12", led="depth_wave")
hero(HERO4, EX4, "the seg32 X, bars 13-14", led="starfield")
cue(B(100), "bed: movers ping-pong under the dotted circles", "movers", "program", {"name": "ping_pong"})
cue(B(99, 8), "bed: ceiling row_tide (program change every < 4 bars: 3.5 bars after the slam's shockwave)", "ceiling", "program", {"name": "row_tide"})
cue(B(104), "bed: movers scatter chase under the arpeggio", "movers", "program", {"name": "scatter_chase"})
cue(B(103), "bed: ceiling beat_bloom on the fill bar (program change every < 4 bars)", "ceiling", "program", {"name": "beat_bloom"})
cue(B(110), "bed: movers ballyhoo for the exit", "movers", "program", {"name": "ballyhoo"})
cue(B(110), "bed: ceiling beat_bloom for the exit (program change every <= 4 bars)", "ceiling", "program", {"name": "beat_bloom"})
pattern(B(111), "bed: the exit - movers decay with the last hits, dark on the sub kill", "movers", 1, 1, {"dim": {"base": 0.0, "hit": 0.22, "steps": "..x.7.4.0......."}})
pattern(B(111), "bed: the exit - ceiling decays, dark on the sub kill", "ceiling", 1, 1, {"dim": {"base": 0.0, "hit": 0.20, "steps": "..x.6...0......."}})
dim_state(T(KOUT), "triangle", 0.0, "outro_cut: the triangle dark with the sub")
accent(T(LAST), "THE LAST HIT: ceiling WHITE POP (strobe-class exemption) - the bed's last word", "white_pop", ["ceiling"], 300)
dim_state(T(LAST), "movers", 0.25, "the last hit: movers to the bed level once")
plan(96, section="drop3 (r4)", statement="162.291 DROP 3 (full scale on bar 97): scene CROSSED red FANS, LOW (behind the 2-beat void; the pre-hit flash at 160.535) -> WHITE crossed 4 LIT fr at 1.0 on BOTH heads -> YELLOW at +100 ms, the X held through beat 1 at 0.70 (the biggest held X of the show) -> un-cross on beat 2 -> mirror x 0.35",
     ticks="SHAPE CHOP fan -> dotted_triangle on the first wub (THE DOTTED POLYGONS announced; its companion takes the aperture to the cap for 8 frames); the wub 163.204 pumps the fan; the breath on slot 11; x punch + YFLIP (150 ms) on the kick 163.573; SHAPE CHOP -> dotted_square on the wub 163.663 (the chop carries the note); red stabs on the leads 163.132 / 163.657",
     gestures="white_hit, red stab (1.5), the SEG32 flash under the held X (slot 3, P2-10), UN-CROSS (beat 2), R-ONLY aperture stab (2.5: the one-head word, not a solo under the ramp), 8 Hz burst (beat 3), YFLIP CUT (beat 4), black stab (slot 15)",
     bed="void dark (state) -> movers 0.25 x scale + ballyhoo + pose AUTO; ceiling WHITE POP + shockwave, rests 0.10; triangle dips; hue ember",
     why="Rank 4: the full template with the most words in bar 1 and the widest family of the four; every hit on its onset, the X held through beat 1 (r2+) at the largest size, the one-head stab (r3+), canon from beat 2 of bar 2 for 8 bars (r4) - entered behind a static 211 ms so R replays nothing (v1.0's entry re-drew bar 1's last chop on R for 100 ms)")
for b in range(97, 113):
    plan(b, section="drop3 (r4)",
         statement={97: "CARRIER A - fans x 0.30, y 0.70 (0.35), yellow; CANON from beat 2 for 8 bars (R an 8th late)", 100: "CARRIER B: the DOTTED CIRCLE at Y_TALL 0.85 (cap 0.42 - P1-3 b) x 0.26, RED (colour event); L yellow / R red split per 2 beats (100-101)", 102: "172.42 drop3_fill_b103: FAN PAIR x 0.34, yellow",
                    104: "175.79 drop3_fill_b105: x 0.30 - the lead ARPEGGIO WALKS the pair (an exact-count round trip on every melody 16th, 15-byte steps, ending on the statement's x)", 106: "HERO (179.20): THE SPUN CIRCLE WITH POINTS - opposed spin 0.15 at the top, 0.50, yellow; the canon ends (behind a static 211 ms); the ride bed stops; bed ducks",
                    108: "HERO (182.58, the 1/8 bass island): CROSSED X on the WIDE FAN + the SEG32 gradient at y 0.85 (0.41) - the CHOP CHAIN on every bass 8th; 3-frame black ON the instant hides the cut; bed ducks", 110: "185.94 drop3_fill_b111: the EXIT - the gradient stops, RED on the X, and the X COMES DOWN the band (y 0.62, 0.44 - P2-2)", 111: "THE FOUR-STAB EXIT: cuts on 187.85 / 188.07 / 188.28 with the ladder 0.36 / 0.30 / 0.24, then BLACK with the sub kill (188.49)",
                    112: "189.333 THE LAST HIT: RE-HIT (yellow, 0.70, the colour held 4 frames - P2-7) on the red X; 189.389 the show ENDS DARK"}.get(b, "held"),
         ticks=(RIDE % ("a DOTTED POLYGON (dotted_triangle / dotted_square / finer_dotted_triangle / dotted_circle / finer_dotted_circle / two_dotted_circles / circle_with_points; never a flat fan over the circle carrier)", "a VERTEX snap (triangle / square / pentagon / hexagon / octagon vertices)") + "; R an 8th late under canon (bars 97-105, the crack's chops to L); the and-of-4 black on bars 2-10; the melody flashes red" if b < 111 else "-"),
         gestures={97: "ROUND-TRIP STAIRS beat 3 under canon", 98: "a short ROUND-TRIP STAIRS (slot 0.5), WIPE-THROUGH 0.6 under canon (166.51) + black stab, a short ROUND-TRIP STAIRS (slot 15) into bar 4", 99: "ROUND-TRIP STAIRS (the kick 167.77), R SOLO (slot 13)", 100: "ROUND-TRIP STAIRS beat 3 (the dotted circles converge through centre and re-open)", 101: "a short ROUND-TRIP STAIRS (slot 0.5), WIPE-THROUGH 0.6 (171.15) + black stab", 102: "two ROUND-TRIP STAIRS on the fill (172.42 and beat 3)", 103: "yflip x2 on the vocal (174.11 / 175.18), 8 Hz burst (174.55), ROUND-TRIP STAIRS (slot 9) landing on the fill",
                   104: "the lead WALK", 105: "the lead WALK, L SOLO (178.34)", 106: "8 Hz burst (180.04), a REST (270 ms, both heads, nothing else moving - space is a note), ROUND-TRIP STAIRS beat 4 under the spin", 107: "R SOLO (slot 7), a short ROUND-TRIP STAIRS (slot 9.5) landing before the seg32 X, yflip (181.47), red stab (182.15)", 108: "THE CHOP CHAIN (182.68 ...)", 109: "8 Hz burst (185.11), yflip (185.32)", 110: "+-0.10 widens on the X (no ladder under crossed: the fold bounces)", 111: "the four cuts + the held ladder", 112: "RE-HIT, the end"}.get(b, "-") + (" · rest in the music's gap (1 per 2 bars, never inside a sweep or a burst)" if b < 110 else ""),
         bed=("bed DUCKED (state) under the spun circle, the ride bed stopped" if b in (106, 107) else "bed DUCKED (state) under the seg32 X" if b in (108, 109) else "decays with the last hits; dark on the sub kill; the ceiling pops on the last hit" if b >= 111 else "movers DIP chase (3-beat cycle) + ballyhoo / ping_pong / scatter_chase; ceiling rests 0.10, pulses on 1 every other bar; triangle heartbeat - stopped before the spin"),
         why={97: "canon for 8 bars is the r4 reserved word: on a lead-led final drop the echo IS the second voice", 100: "change the CARRIER every 4 bars and let the FAMILY carry (the dotted circle at Y_TALL: off the ceiling), with the colour event and the split",
              104: "the lead arpeggio carries the rhythm here, so the melody's own 16ths scan the pair (T5 has no rate ceiling): fast scanning on the music's fastest line - a walk that ends where it started", 106: "the scissor word on a shape whose spin READS (the points orbit the circle), at the worst-dev cap 0.50, the bed ducked and still",
              108: "the 32-segment gradient at full resolution on the crossed wide fan - the callback to 2b's river and the biggest picture the pair has - while the bass's 1/8 island gets the chop chain: per-note shape switching at the climax", 110: "the exit subtracts: the gradient stops, the X comes down the band and narrows on the last hits, the cuts land on the music's last four hits and the beams go BLACK with the sub while the top plays on (the analyst's sub kill)",
              112: "the last full-scale hit gets a coloured re-hit out of the music's own 2-beat gap, then the show ends dark under the voice"}.get(b, "ride: the bass RUNGS the polygons, the crack snaps the vertices, the kicks walk the pair; a sweep in three of every four bars"))

# ══════════════════════════════════════════════════════════════════════
# OUTRO  189.39 -> 196.1157 (the voice over the decay; the hard edit)   outro
# ══════════════════════════════════════════════════════════════════════
cue(T(END_T), "bed: movers silhouette (sky) under the outro voice", "movers", "pose", {"name": "sky"})
cue(T(END_T), "bed: movers breakdown drift", "movers", "program", {"name": "breakdown_drift"})
cue(T(END_T), "bed: ceiling embers", "ceiling", "program", {"name": "embers"})
cue(T(END_T), "bed hue voltage for the decay", "look", "palette", {"name": "voltage"})
pattern(T(END_T + 0.075), "v1.2.1 P2-1: bed: movers fall with the music over two bars, then a low bed - 3 DMX frames after END_T so the outro's bed cannot re-open inside drop 3's last frames (v1.2 leaked byte 20 on six booth heads for 2 frames at 189.350)", "movers", 2, 1, {"dim": {"base": 0.05, "hit": 0.22, "steps": bars_str("x-------7-------", "5-------3-------")}})
pattern(T(END_T), "bed: ceiling falls", "ceiling", 2, 1, {"dim": {"base": 0.04, "hit": 0.18, "steps": bars_str("x-------6-------", "4-------2-------")}})
onset_lane(T(END_T), "bed: the triangle is the VOICE over the decay (one syllable in two)", "triangle", 3.5, "vocal", {"dim": {"base": 0.04, "hit": 0.20, "steps": "x."}})
cue(T(195.60), "the end: movers out before the hard edit (196.108)", "movers", "step", {"dim": "dim", "value": 0.0, "dur_ms": 400})
cue(T(195.60), "the end: ceiling out", "ceiling", "step", {"dim": "dim", "value": 0.0, "dur_ms": 400})
cue(T(195.60), "the end: triangle out", "triangle", "step", {"dim": "dim", "value": 0.0, "dur_ms": 400})
for b in range(113, 117):
    plan(b, section="outro", statement="dark (the show ended at 189.389)", ticks="-", gestures="-",
         bed="movers sky + breakdown_drift falling; ceiling embers falling; triangle = the voice (1 in 2); all out at 195.60 before the hard edit",
         why="Outro: <= 0.1 laser events per bar by law - the lasers ended with the last hit; the voice over the decay gets the bed, and the room is out before the file's hard edit at 196.108")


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
# the gate audit: every CH1 instant on one unit >= 100 ms from the next (gate_pulse's wall-clock rule), and <= 16 edges per unit in any second
_gu = {"L": [], "R": []}
for _t, _u in gate_instants(0.0, FILE_END + 1.0):
    for _x in (("L", "R") if _u == "both" else (_u,)):
        _gu[_x].append(_t)
for _u, _ts in _gu.items():
    _ts = sorted(_ts)
    for _a, _b in zip(_ts, _ts[1:]):
        if 0.0015 < _b - _a < 0.100 - 1e-6:
            raise SystemExit("gate floor: CH1 instants %.0f ms apart on %s (%.3f -> %.3f) - gate_pulse refuses a second pulse inside 100 ms" % ((_b - _a) * 1000.0, _u, _a, _b))
    for _i, _a in enumerate(_ts):
        _n = sum(1 for _x in _ts if _a <= _x < _a + 1.0)
        if 2 * _n > 16:
            print("  WARN gate: %d CH1 instants on %s inside the second from %.3f (%d edges, cap 16)" % (_n, _u, _a, 2 * _n))
# every TALL statement sits at Y_TALL or above (P1-3 b), every flat one in 0.55-0.85 (the user's direction)
for _t, _pat in PBASE:
    _y = base_y(_t)
    if tall(_pat) and _y < Y_TALL - 1e-9:
        raise SystemExit("Y: tall shape %s at %.3f sits at y %.2f (a tall shape lowered shrinks; author it at Y_TALL or Y_TOP)" % (_pat, _t, _y))
    if not tall(_pat) and _y > Y_HERO + 1e-9 and _t > 0.1:
        print("  NOTE Y: flat shape %s at %.3f sits at y %.2f (over the hero height)" % (_pat, _t, _y))


# ── v1.1 closing audits (the critic's validator rows, enforced here until the validator carries them) ──
def _span(c):
    """(t0, t1, unit) of a laser EXCURSION cue (a step or a gesture), None for a state / pin / pattern."""
    if c["track"] != "lasers":
        return None
    t = tcue(c)
    pr = c["params"]
    if c["action"] == "step":
        d = float(pr.get("dur_ms", 80)) / 1000.0
        if pr.get("dim") == "gate":
            d = float(pr.get("dur_ms", GATE_MS)) / 1000.0
        return (t, t + d, str(pr.get("unit", "both")))
    if c["action"] == "gesture":
        k = pr.get("kind")
        if k in ("canon", "freeze"):
            return None
        if k == "black_stab":
            return (t, t + 0.025 * int(pr.get("frames", 3)), "both")
        if k == "strobe_burst":
            return (t, t + float(pr.get("ms", 250)) / 1000.0, "both")
        if k == "color_snap":
            return (t, t + 0.025 * int(pr.get("frames", 4)), "both")
        if k == "white_hit":
            return (t, t + 0.025 * int(pr.get("frames", 4)), "both")
        if k == "rehit":
            return (t, t + 0.200, "both")
        if k == "solo":
            return (t, t + float(pr.get("beats", 1.0)) * BEAT, "R" if pr.get("unit", "L") == "L" else "L")
        if k in ("wipe_through", "split", "stairs", "stairs_rt", "uncross"):
            return (t, t + float(pr.get("beats", 1.0)) * BEAT, "both")
        if k == "angle_sweep":
            return (t, t + float(pr.get("bars", 1.0)) * BAR, "both")
    return None


_EXC = [(c, _span(c)) for c in CUES if _span(c) is not None]
# (1) CANON ENTRY / EXIT: no excursion live inside canon_offset before a canon statement (R would replay it, and a chop
#     replayed 211 ms after its own return is a sub-floor double-play); no `lit`-changing instant inside a canon window
_CANON = []
_cur = None
for _c in sorted([c for c in CUES if c["track"] == "lasers" and c["action"] == "state" and "symmetry" in c["params"]], key=tcue):
    _sym = _c["params"]["symmetry"]
    if _sym == "canon" and _cur is None:
        _cur = tcue(_c)
    elif _sym != "canon" and _cur is not None:
        _CANON.append((_cur, tcue(_c)))
        _cur = None
if _cur is not None:
    _CANON.append((_cur, FILE_END))
for _a, _b in _CANON:
    for _c, (_s0, _s1, _u) in _EXC:
        if _s0 < _a - 1e-6 and _s1 > _a - CANON_S - 0.026:
            raise SystemExit("P0-3 d: canon entry at %.3f has an excursion live inside canon_offset before it: %.3f-%.3f %r (R would replay it)" % (_a, _s0, _s1, _c["label"][:70]))
        _k = _c["params"].get("kind") if _c["action"] == "gesture" else _c["params"].get("dim")
        _cut = any(d["track"] == "lasers" and d["action"] == "state" and d["params"].get("lit") is False and abs(tcue(d) - _b) < 0.002 for d in CUES)
        if _b < FILE_END - 1.0 and not _cut:
            if _k == "pattern":
                # R's last switch before the exit is the latest L pattern instant p with p + canon < exit; its hold to the exit must clear the floor:
                # no L pattern instant (a rung's start or its return) inside (exit - canon - 150 ms, exit - canon]; instants inside the last canon_offset are SKIPPED by R (a chain may end on the exit)
                for _q in (_s0, _s1):
                    if _b - CANON_S - CHOP_MIN_S + 0.002 < _q <= _b - CANON_S + 0.002:
                        raise SystemExit("P0-3 d: canon exit at %.3f: the pattern instant %.3f %r would leave R a %.0f ms hold to the exit (floor 150)" % (_b, _q, _c["label"][:60], (_b - _q - CANON_S) * 1000.0))
            elif _k in ("size", "x", "yflip") and _s0 < _b - 1e-6 and _s1 > _b - CANON_S - 0.026:
                raise SystemExit("P0-3 d: canon exit at %.3f has a %s excursion live inside canon_offset before it: %.3f-%.3f %r (R skips it: a jump at the exit)" % (_b, _k, _s0, _s1, _c["label"][:60]))
        if _a + 1e-6 < _s0 < _b - 1e-6:
            _k = _c["params"].get("kind") if _c["action"] == "gesture" else _c["params"].get("dim")
            _paired = any(d["track"] == "lasers" and d["action"] == "state" and d["params"].get("lit") is False and abs(tcue(d) - _s0) < 0.002 for d in CUES)
            if (_k in ("lit", "white_hit", "rehit") or (_k == "color" and _c["params"].get("value") == "white")) and not _paired:
                raise SystemExit("P0-3: the lit-changing instant %.3f %r sits inside the canon window %.3f-%.3f (it would reach R 211 ms late)" % (_s0, _c["label"][:70], _a, _b))
print("  audit: %d canon window(s) %s - every entry static for 211 ms, no lit instant inside" % (len(_CANON), ["%.3f-%.3f" % w for w in _CANON]))
# (2) P0-2: no CH1 instant on either unit inside a room blackout (a gate pulse armed while the master is down is frozen
#     and served on the first lit frame after the void - the r4 white lost two frames on R to it); R's canon copy counts
_HOLDS = [(tcue(c), tcue(c) + float(c.get("dur", 0.0))) for c in CUES if c["track"] == "room" and c["action"] == "hold"]
for _c, (_s0, _s1, _u) in _EXC:
    _k = _c["params"].get("kind") if _c["action"] == "gesture" else _c["params"].get("dim")
    if _k not in ("gate", "black_stab", "strobe_burst", "solo"):
        continue
    for _a, _b in _HOLDS:
        for _late in (0.0, CANON_S if any(ca <= _s0 < cb for ca, cb in _CANON) else 0.0):
            if _a - 0.01 <= _s0 + _late < _b:
                raise SystemExit("P0-2: the CH1 instant %.3f%s %r is armed inside the room blackout %.3f-%.3f (frozen, served on the first lit frame)"
                                 % (_s0, " (+canon)" if _late else "", _c["label"][:60], _a, _b))
# (3) P2-4 / L10: no solo inside a sweep or a burst; (4) every size step priced against the rung live at its instant
for _c, (_s0, _s1, _u) in _EXC:
    if _c["action"] == "gesture" and _c["params"].get("kind") == "solo":
        for _d, (_q0, _q1, _qu) in _EXC:
            _k = _d["params"].get("kind") if _d["action"] == "gesture" else None
            if _k in ("wipe_through", "split", "stairs", "stairs_rt", "uncross", "strobe_burst") and _q0 - 0.03 < _s1 and _s0 < _q1 + 0.03:
                raise SystemExit("P2-4: solo at %.3f overlaps the %s at %.3f-%.3f" % (_s0, _k, _q0, _q1))
    if _c["action"] == "step" and _c["params"].get("dim") == "size":
        _r = rung_at(_s0 + 0.001)
        if _r is not None:
            check_tall(_s0, _r, float(_c["params"]["value"]), base_y(_s0), "size step %r over the rung %s" % (_c["label"][:40], _r))
# (5) P1-1: every x ladder gesture starts at the statement's x (the round trips do by construction; a one-way `stairs` is audited in stairs())
print("  audit: %d sweeps (%s), %d onset walks, %d rungs / chops" % (len(SWEEPS), ", ".join("%s %d" % (k, sum(1 for _a, _b, kk in SWEEPS if kk == k)) for k in sorted({k for _a, _b, k in SWEEPS})), len(X_LANES), len(RUNGS)))
# (6) v1.2: a `movers.dim` state clamped by the drop policy onto the level
#     already in force moves no byte - drop it rather than ship a dead event
_MD = sorted([c for c in CUES if c["track"] == "movers" and c["action"] == "dim"], key=tcue)
_prev, _dead = None, []
for _c in _MD:
    _lv = round(float(_c["params"].get("level", 0.0)), 4)
    if _prev is not None and abs(_lv - _prev) < 1e-9 and mover_cap(tcue(_c))[0] is not None:
        _dead.append(_c)
    else:
        _prev = _lv
for _c in _dead:
    CUES.remove(_c)
# (7) v1.2.1 P0-1: the drop policy re-points every `movers.program` cue inside
#     a SILHOUETTE window at that drop's own device, so a mid-drop bed cue
#     that used to switch the program now RESTATES it - a dead event on the
#     wire. Drop it, exactly as (6) drops a clamped-to-identical dim.
_MP = sorted([c for c in CUES if c["track"] == "movers" and c["action"] == "program"], key=tcue)
_pp, _deadp = None, []
for _c in _MP:
    _nm = str(_c["params"].get("name", ""))
    if _pp is not None and _nm == _pp and mover_window(tcue(_c))[1] == "silhouette":
        _deadp.append(_c)
    else:
        _pp = _nm
for _c in _deadp:
    CUES.remove(_c)
print("  audit: mover policy %s; %d clamped-to-identical mover dim cue(s) dropped, %d restated program cue(s) dropped"
      % (", ".join("%s %s%s" % (n, m, (" + " + "/".join(sorted({str(mover_device(n, _tt)) for _tt in (_a, _b - 0.001)})))
                                if m == "silhouette" and n in MOVER_GOBO else "")
                   for _a, _b, _cp, m, n in MOVER_POLICY), len(_dead), len(_deadp)))
show = dict(HEADER)
show["cues"] = CUES
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(show, fh, indent=1, ensure_ascii=False)
with open(PLAN, "w", encoding="utf-8") as fh:
    json.dump(BARS, fh, indent=1, ensure_ascii=False)
print("wrote", OUT, len(CUES), "cues")
