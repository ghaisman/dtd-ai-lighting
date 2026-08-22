# -*- coding: utf-8 -*-
"""gen_ot.py - builds docs/shows/inzo_overthinker.timecode.json (v2.5, exclusive).

v2.5 (revise_ot_v3, 2026-08-22) answers logs/gate/critic_ot_v3.md. The critic
found the DYNAMIC RANGE direction HALF delivered: the loud/quiet axis was fixed
(contrast 2.92x -> 5.86x on the file) and the drops were provably intact, but
the quiet was not calm, it was FROZEN - 48.2 s, 46 % of every LIT frame outside
the drops, held not one authored byte for two seconds or more - and the two
things the direction names by name, gradients outside the drops and gobos on
the silhouettes, were on ZERO frames of the wire.

  THE BUDGET THAT SHAPES THE WHOLE PASS. L4's per-section table caps a
  `speech` / `intro` / `ambient` section at 0.50 LASER EVENTS PER BAR and a
  `breakdown` at 1.00 - stricter than L17's calm cap and than the direction's
  own "<= 1 in speech/ambient". watts_intro may carry FIVE events over ten
  bars and two of those are the bar-0 arm and dim pins; the tail may carry
  four and the rest, the return and the ending are three of them. So the calm
  could not be fixed by ADDING events. It is fixed by making the events that
  were already there MOVE:

  ONE LONG ENVELOPE PER PASSAGE. RL-BRIEF 5.1 prices a sweep as one event, so
  a `lasers.step` size excursion carries an arbitrarily long authored ramp for
  a single count. watts_intro gets a 20.4-SECOND envelope (rise across the
  whole first lit window, hold through the 9.2 s rest, fall across the second
  - so the rings are biggest as they go dark and smaller when they return);
  the breakdown one of 8.45 s that releases across the spiral; outro_speech
  one of 10.55 s whose PEAK lands on the last sentence pause at 242.16 (the
  moment v2.4 spent a 1.5 s stab on); the tail one of 10.55 s whose peak IS
  the 263.994 crest. Longest LIT hold, per section: intro 11.5 -> 0.35 s,
  breakdown 8.0 -> 0.35 s, outro 7.5 -> 0.40 s, tail 10.7 -> 1.12 s. Frozen
  share of all non-drop lit time 46 % -> 10 % (and the 10 % is `sub_groove`
  and `return`, which the critic named as the model to copy).

  THE GRADIENTS, WHERE THE DIRECTION PUT THEM. A colour bank and a CH3 flow
  are STATE keys, so they cost nothing: the intro rings, the breakdown planes
  and spirals, the outro clocks and the tail plane all wear SEG-16 (CH2 186)
  under a slow forward flow. v2.4 had every segment frame and every flow frame
  of the show INSIDE a drop, which is the precise inverse of the instruction.

  THE PLANES AND TUNNELS. Also free: a SYMMETRY. Every calm passage is now a
  MIRRORED PAIR (intro rings L 0.35 / R 0.65, breakdown planes 0.42/0.58,
  outro clocks 0.42/0.58, tail plane 0.38/0.62) instead of one picture drawn
  twice at dead centre. Frames with both units lit and |CH13_L - CH13_R| <= 2:
  intro 100 -> 1 %, breakdown 99.5 -> 14 %, outro 100 -> 0 %, tail 100 -> 0 %.
  And the show now ENDS on the shape the direction names: the three circles
  (ring -> spiral -> clock) resolve into TWO_LINES on the +21 dB swell.

  THE FAN BOUNCE REACHES EVERY DROP. It was proven on the wire and then used
  in 2 bars of 98, in the smallest drop only. Now: r1 x3 (the fill, unchanged),
  r2 x1 (the downbeat of the last hero bar), r3 x2 (the hero bar's back half),
  r4 x2 (beats 1 and 3 of the last full bar). Each is authored ON a transcribed
  onset so the ride's own answered-cluster rule deletes the tick it replaces
  and L4's 12.00/bar drop cap holds, which drop2 and drop2b sit AT.

  THE CIRCLES CARRY THE FINALE (P1-4). drop2b bars 81-82 belong to the FLOWER
  (geo 48) at the flat cap at the top of the band, and the bass chops back to
  the fan - the same inversion that fixed the other three drops and the one
  place v2.2r's fix did not land.

  THE GOBO CLAIM IS STRUCK (P1-1). The mover gobo byte is 0 on all 12 heads on
  all 10484 frames and no show under `authority: exclusive` can currently make
  it anything else (g_scatter hard-codes `open`; the _GOBO_RING walk lives in
  g_chase_deck and g_gobo_morph, reachable only from the generative arc and
  the bench). The silhouettes are PRISM-only and say so. Filed as an engine
  item in logs/gate/revise_ot_v3_report.md.

  Also: P2-7, the fill ride no longer puts a gate inside a bounce's climb (the
  gate_busy rule now generalises the gate_crowded skip, which is what it always
  meant); P2-1 and P2-2 are recorded in the two comment blocks below.

v2.4 (recho_ot, 2026-08-22) applies the user's DYNAMIC RANGE direction. It is a
CONTRAST law, not a volume cut: the drops are approved and keep everything they
have, and what was missing is the QUIET that makes them land.

  THE LASERS OUTSIDE THE DROPS. Every calm section was re-priced from the tick
  layer to ONE sustained statement moving slowly, plus real darkness. build1's
  BODY went 13.00 -> 2.00 laser ev/bar and build2's 8.33 -> 2.55 (both were
  LOUDER than the drops they announce: 9.75 and 11.13); sub_groove 2.25 -> 1.37
  and `return` 2.50 -> 1.37, by deleting five wub/lead/kick FOLLOWER lanes and
  replacing them with size breaths over BARS (CH8, the one continuous channel -
  the y ladder forbids the same breath on CH14). Four REAL RESTS were authored:
  sub_groove bars 13-14 (2.00 bars), build1 21.87-23 (1.13), build2 bar 64
  (1.25) and the tail's opening (4.00 bars, 245.33-255.99, a `lasers.state
  {lit: false}` so the ambient cap of 0.5 ev/bar still holds). The APPROACH -
  the last two bars of each build, exempt by TIMECODE_BUILD_APPROACH_BARS -
  keeps every tick lane it had: the acceleration is now the last two bars only.
  CONTRAST 2.92x -> 5.28x on the file, 2.23x -> 2.88x on the wire; non-drop lit
  78.2 % -> 64.0 %; laser-dark share of the armed show 17.4 % -> 26.9 %.

  THE MOVERS. Per drop, and consecutive drops differ (DROP_MOVER_MODE):
  drop1 OFF (dim 0.0), drop1b SILHOUETTE 0.04 with the GOBO ring
  (scatter_chase) then the PRISM (prism_rake) from bar 38, drop2 OFF, drop2b
  SILHOUETTE 0.04 with the PRISM first then the GOBO ring - the mirror of r2.
  OFF and SILHOUETTE both keep `pose auto` and the program running, so the
  heads still MOVE in 99.5-100 % of every drop frame (the v2.2r keeper); they
  are dark or a 4 % shape. The silhouette re-scales the whole authored chase so
  its PEAK is 0.04, exactly as MOVER_SCALE does for the rest of the show.

  THE FAN BOUNCE (the user's experiment, G13). Two musical situations: build1
  bar 24, the last full bar of the approach, `fan_bounce_x4` on the flat plane
  at y 0.60; and drop1 bar 33, the fill, `fan_bounce` x3 on beats 1-2-3 on the
  flat wide fan at y 0.70. Both snap 12 BYTES - half the 24-byte band - in one
  frame and climb back over an eighth at 1.00-1.09 bytes/frame in 5 holds
  (2.2-2.4 frames/step): measured on the wire, it READS. Three, not four, in
  drop1 because a bounce is a GESTURE event and L15 scores a reserved word at
  3.0 (see logs/gate/recho_ot_report.md).

  Also: the drop1/drop1b and drop2/drop2b section boundaries are now written as
  the ROUNDED bar instant (T(tb(34)), T(tb(76))) on both sides. tb() rounds to
  4 dp and 34 and 76 both round DOWN, so each slam's own bar-1 cues were being
  attributed to the PREVIOUS drop by 23 microseconds - which is what made L17
  read every drop's movers as the next drop's level.


v2.3 (ot_ylower, 2026-08-21) applies the user's direction after the room
test of v2.2r ("generally move the effects a bit lower down in the y range
so it doesn't hit the ceiling as much") on the RE-CALIBRATED band (CH14
8-32, 0 = down, 25 steps): every FLAT statement (beam fans, dashed fans,
lines, dot rows - the shapes with no height of their own) leaves the top
of the band - ride carriers at Y_RIDE 0.70, the builds / grooves / the exit
at Y_FLAT 0.60, the flat HERO bars (the crossed X on the wide fan, the
gradient heroes) at Y_HERO 0.85 - while every TALL shape (the ellipse
blooms, the polygons, the saw wheels / stars / circles that carry the
drops, the scissor, the ring / spiral / clock) stays at Y_TOP 1.0, where
its extent cap (size <= y / 1.986, the conservative flat half-span until
the extent step is redone) is largest: a tall shape lowered shrinks, and
the blooms are not shrunk. The slam bars (bar 1 of every drop) stay at the
top as well: they are the hero moments and their bar-1 family chops need
the 0.50 cap. A flat RIDE CARRIER lowered to y 0.70 sits at cap_size(0.70)
= 0.35 (the hero X at 0.85 sits at 0.41) for the same reason it sat at 0.50
at the top - every family chop over it inherits a size under the cap with
NO companion size stab, so the tick layer, the event counts (L4 is at its
cap in drop2b) and every onset answer are byte-identical to v2.2r; the
bass still pumps the flat carrier UP to 0.97. Only `y` and the carrier
sizes that depend on it move (logs/gate/ot_ylower_report.md).

v2.2r (revise_ot_v22, 2026-08-21) answers logs/gate/critic_ot_v22.md on
the wire: (P0-1) `wipe_through` and `uncross` are ONE `both` x ramp each
(a per-unit x op was re-mapped by the statement's symmetry in
_render_unit - every wipe rendered as a unison pan with R pinned at CH13
127, every un-cross as a bounce and a jump); the un-cross leaves CROSSED
for MIRROR x 0.75 at the +100 ms colour snap (the same bytes) and ramps
under mirror; `split` is the unison-only per-unit macro and the loader
refuses a per-unit x/angle op anywhere else. (P0-2) the engine's extent
rule keys on CH10 only, so the SHOW prices every ROUND shape as if it were
spinning - size <= worst_dev_size_cap(y, 1.0) = 0.50 at the top of the
band, where every statement now sits: the white hits land on the flat
wide fan at 1.0 and the ellipse bloom follows at the cap; every ride
carrier sits at 0.50 (the bass pumps a flat one UP to 0.97, a round one
DOWN to 0.26) so every chop inherits a safe size; the builds' polygons /
frame / arches sit at 0.50 with the kicks pumping them down; the builder
refuses any statement, stab, lane or chop over the cap. (P1-1) R draws
every asymmetric shape at CH10 0 (an explicit room angle on R). (P1-2) the
family CARRIES two bars of every drop and the fan is the chop. (P1-3) the
voids end AT the slam, the exit ladder holds to a black on the last 8th,
the 200.069 wub is answered. (P1-4) DROP 2 gets its L/R split. (P2) one
height everywhere, the scissor at 0.50, x travel 0.6 in config, the clock
for the heart.

v2.2 (author_ot_v22, 2026-08-21) fits the show to the REAL fixture
calibration (commit d118c9d, user-measured): the CH14 band is 12 steps
(0 = up), so every Y gesture (flyover, sheet lift, the descents) is DEMOTED
to something that reads in a 12-step slice - X wipes at the measured 0.6
span/beat, size pumps, shape swaps, symmetry and yflip cuts. Any rotated or
spinning statement is sized to worst_dev_size_cap() (L14 reads 0) or kept
flat. The bench-verified wheel replaces v2.1's substitutes: the pattern
CHOP is a tick primitive (per-note shape switching inside one extent class,
never faster than 1/16 - each drop has its own shape family, escalating
r1 -> r4), the ellipse/cone blooms at the 1B/2B slams, the yflip cut is the
beat-4 word, seg16/seg32 carry the gradients, black stabs and chops are the
measured 3-frame gate floor, and the builds are architectural geometry
(polygons tightening -> a line; picture_frame -> arches -> a two_lines
plane) while the speech passages are atmospheric shapes (ring, spiral,
heart). CH16 draw (write-on) is still refused and is not authored.

The show is authored HERE as data + a few helpers so the cue list stays
auditable; the JSON is the deliverable the engine reads. Every instant is
either {bar, beat16} on the verified 90.000 BPM grid or a t_s copied from
the annex / the transcribed lanes (authored to the sound).

v2.1 (revise_ot, 2026-08-20) applies the critic's punch list
(logs/gate/critic_ot.md): the movers released at every slam, 100 ms white
hits with the bed dark under them, the first impact a real X, hot hues
inside the drops and cool hues in the approaches, a colour event per 4
bars, hero ducks that reach the wire, the tick generator's deletion rule
(per bar, never a loud note, never a hole), gestures sized to the
fixture's visibility floor (flyovers across the band, stairs >= 0.4 span,
x punches >= 0.15, wipes on bars 4 and 12), real 8 Hz bursts, a position
statement every 2 bars, pattern swaps inside the rests, and a different
bar-1 word per rank. The ride ticks now DECLARE the lane they answer
(`onsets`), so L7b prices them against the music instead of the bar grid.
"""
import json, os, sys

ROOT = r"C:\Users\gmhai\Downloads\files"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from dmx.laser import worst_dev_size_cap   # the measured extent rule (P0-2)
from dmx.laser_authored import extent_family  # the shape FAMILY behind a class
from config import LASER_PATTERN_TAGS        # the bench tags (chop_min_note)
OUT = os.path.join(ROOT, "docs", "shows", "inzo_overthinker.timecode.json")
PLAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_build_inzo_overthinker_plan.json")

DB0 = 0.0013
BAR = 2.6665948
# the measured gate floor (bench 2026-08-21: gate_min_frames 3 = 75 ms) - every
# black stab and chop is authored at it; 50 ms does not reliably read
GATE_MS = 75
BLACK_FRAMES = 3
# Gate 7 / the bench's `chop_min_note` ('1/16' at 90 BPM = 166.7 ms): the
# shortest a shape may be HELD between two CH4/CH5 switches on one unit,
# rounded DOWN to whole DMX frames (6 x 25 ms = 150 ms) so an authored
# instant never quantises to a 5-frame hold on the wire. Every chop lasts
# at least this and sits at least this from the next pattern instant.
_CHOP_NOTE = str(LASER_PATTERN_TAGS.get("chop_min_note", "1/16"))
# the bench wheel: every authored shape's EXTENT CLASS (a chop or an in-light
# swap may only stay inside one class; fan -> line still hides in the dark)
_BENCH = json.load(open(os.path.join(ROOT, "dmx", "laser_bench.json"), encoding="utf-8"))
# `extent_family` folds P0-2's `tall` back into `fanlike`: the split is about
# HEIGHT (which the engine's size rule now prices per shape), not about which
# family of picture a chop stays inside, which is what these comparisons ask.
PCLASS = {k: extent_family(v["extent_class"])
          for k, v in _BENCH["patterns"].items() if v.get("verified")}
PCLASS["cone"] = "fanlike"


def pclass(name):
    if name not in PCLASS:
        raise SystemExit("pattern %r is not a verified wheel entry" % name)
    return PCLASS[name]


# ── P0-2 (revise_ot_v22): the FLAT half of the wheel vs the TALL half ──
# The measured extent table was taken on the LINE at 45 / 90 degrees (half
# length 1.833 / 1.986 bands at size 1.0) and the engine applies it only
# when CH10 is rotated: a horizontal beam fan or line has no height, so it
# is exempt. Every ROUND or polygonal shape (ellipse, saw wheel, star, the
# polygons, arches, x_cross, v_shape ...) hangs below its centre at angle 0
# just as the rotated line does, and the engine cannot see that yet (its
# flat half-span per shape is unmeasured). Until the bench measures the
# ellipse's flat half-span and extent_apply prices it, the SHOW treats
# every non-fan, non-line shape as if it were spinning: size <=
# worst_dev_size_cap(y, 1.0) (0.50 at y 1.0), and authors it at the TOP
# of the band. The beam-fan family + the line class are the flat set.
FLAT = {"fan", "wide_fan", "fan_with_fill", "dashed_line_fan", "finer_dashed_line_fan",
        "even_finer_dashed_line_fan", "finest_dashed_line_fan", "two_dashes_on_the_same_level", "dots"}
FLAT |= {k for k, v in _BENCH["patterns"].items() if v.get("extent_class") == "line"}
# -- v2.3 (ot_ylower): the y PLACEMENT rule on the 8-32 band (25 steps, 0 = down) --
# TALL shapes (everything not in FLAT) live at the TOP: their extent cap is
# y / 1.986 and a tall shape lowered shrinks (0.50 at 1.0, 0.41 at 0.85,
# 0.35 at 0.70). FLAT shapes have no height of their own, so they carry no
# cap and are the ones that reached the ceiling: they sit LOWER - the ride
# carriers at Y_RIDE, everything else flat at Y_FLAT, the flat hero bars at
# Y_HERO. The slam bars (bar 1 of each drop) stay at Y_TOP (hero moments;
# their bar-1 family chops need the 0.50 cap). A flat carrier that hosts
# TALL chops sits at cap_size(its y) so every chop inherits a safe size
# without a companion size stab (the event counts do not move).
# P2-1 (critic_ot_v3), RECORDED, not changed. Four FLAT statements sit at the
# very top of the band against the standing rule "flat statements 0.55-0.70,
# heroes to 0.85": 69.166 fan y 1.00 · 90.499 wide_fan y 1.00 · 181.168 fan
# y 1.00 · 202.668 wide_fan y 1.00 - CH14 byte 32. They are the four SLAM
# SCENES, built behind each void, and the white hit lands on them at size 1.0.
# They stay at the top ON PURPOSE and the critic offers this as the alternative
# to lowering them: (a) the white hit is the one frame of the show that must be
# the biggest thing in the room, and at y 0.85 it would be 15 % smaller; (b)
# bar 1 of every drop chops the drop's TALL family over that flat carrier, and
# a tall chop inherits worst_dev_size_cap(y, 1.0) - 0.50 at the top, 0.41 at
# 0.85 - so lowering the slam bar shrinks every bar-1 bloom, which is exactly
# what v2.3 was told not to do ("the blooms are not shrunk"); (c) it is
# physically safe and measured: 0 of 14 865 lit unit-frames put a shape below
# the marked floor, worst overhang +0.000 bands, because a beam fan's flat
# half-span is 0.050. Four bars of 98 at the top of the band, each of them a
# slam. If the room says the ceiling still catches them, the fix is these four
# lines and nothing else.
Y_TOP = 1.0           # TALL shapes + the slam bars: the cap is largest here (0.50)
Y_HERO = 0.85         # flat HERO bars (the crossed X on the wide fan, the gradient heroes): cap 0.41
Y_RIDE = 0.70         # flat RIDE carriers (the fan pairs the family chops over): cap 0.35
Y_FLAT = 0.60         # flat statements nothing tall chops over (builds, grooves, the tail, the exit)


def tall(name):
    return name not in FLAT


def flat_cap(y):
    """The size a TALL shape may be authored at height y (the worst-dev row
    of the measured table, the same cap a spinning statement gets)."""
    return worst_dev_size_cap(float(y), 1.0)


def cap_size(y=Y_TOP):
    """The largest 2-decimal size under flat_cap(y) (0.50 at the top)."""
    c = flat_cap(y)
    v = int(c * 100.0) / 100.0
    return v if v <= c + 1e-9 else v - 0.01


# v2.3: the RIDE APERTURE of a flat carrier at its height - the size every
# family chop over it inherits (0.50 at the top in v2.2r; 0.35 at Y_RIDE,
# 0.41 at Y_HERO now). The bass pumps the flat carrier UP from it (to 0.97).
RIDE_AP = cap_size(Y_RIDE)
HERO_AP = cap_size(Y_HERO)
BEAT = BAR / 4.0
B16 = BAR / 16.0
CHOP_MIN_S = int((BAR / float(_CHOP_NOTE.split("/")[-1])) / 0.025 + 1e-9) * 0.025
CHOP_MIN_MS = CHOP_MIN_S * 1000.0


def tb(bar, b16=0.0):
    return round(DB0 + bar * BAR + b16 * B16, 4)


CUES = []
BARS = {}


def plan(bar, **kw):
    row = BARS.setdefault(bar, {})
    for k, v in kw.items():
        if k in row and row[k] and v:
            row[k] = row[k] + " · " + v
        else:
            row[k] = v


# ── the mover bed level (user 2026-08-21: "reduce the mover brightness default
# to 10 %") ────────────────────────────────────────────────────────────────
# Every mover level in this file is WRITTEN against the original 0.25 bed and
# scaled here, at the one place a cue is emitted, so the dips, ducks, swells
# and decays keep their PROPORTIONS (a 0.25 -> 0.06 dip-chase becomes
# 0.10 -> 0.024). The show header's bed.level stays 0.25: it is the L12
# CEILING for all three wash surfaces; ceiling/triangle still rest at 0.25.
MOVER_BED = 0.10
MOVER_SCALE = MOVER_BED / 0.25

# ── v2.4 DYNAMIC RANGE, the mover half (user, 2026-08-22) ──────────────
# "For drops or laser dominated scenes, the movers need to be less
#  distracting or even off fully... A mix of fully off and ~4 % silhouette
#  maybe with gobos/prisms."
# So each drop picks ONE of the two and CONSECUTIVE DROPS DIFFER; the
# choice is recorded per drop in the cue sheet and read back by L17's
# "movers in a drop are OFF or a silhouette" row (which prices the HIGHEST
# mover dim in force anywhere inside the drop, cap 0.05):
#
#   drop1  (r1, bars 26-34)   OFF          every mover dim 0.0 - the room is
#                                          the beams and nothing else
#   drop1b (r2, bars 34-43)   SILHOUETTE   0.04 top, scatter_chase (gobo
#                                          OPEN - see below) then PRISM
#                                          (prism_rake) from bar 38
#   drop2  (r3, bars 68-76)   OFF          the biggest slam of the show lands
#                                          with the wash gone
#   drop2b (r4, bars 76-227.95) SILHOUETTE 0.04 top, PRISM (prism_rake) then
#                                          scatter_chase (gobo OPEN) at 80
#
# OFF is `dim 0.0` on every mover level inside the window - the heads keep
# MOVING (pose auto + the program still run, so the keeper "pan/tilt bytes
# change in >= 96 % of every drop bar" survives), they are simply dark.
# SILHOUETTE keeps the whole authored rhythm chase and re-scales it so its
# PEAK is 0.04 instead of the 0.10 bed: the dips, the hero ducks and the
# exit decay keep their proportions exactly as MOVER_SCALE does for the
# rest of the show. Gobo/prism are not per-channel authorable from a show
# file - they ride the PROGRAMS that carry them.
#
# P1-1 (critic_ot_v3), and it is a CORRECTION, not a change of intent: the
# GOBO half of the user's "gobos/prisms" is NOT on this wire and v2.4's sheet
# and report both said it was. The critic dumped the mover gobo byte off the
# universe buffers (WireLog does not carry it) and read **0 on all 12 heads
# on all 10484 frames**. The cause is in dmx/mover_programs.py, not here:
# `scatter_chase` dispatches to MoverPrograms.g_scatter, which hard-codes
# h.set_gobo("open") on both lines (l. 2982 front, l. 3038 floor). The
# _GOBO_RING walk lives only in g_chase_deck (reachable from `_render_arc`,
# which stands down under exclusive authority) and g_gobo_morph (reachable
# only from gesture_demo, the bench path), and `self._gobo_i` is incremented
# only inside those two - so under `authority: exclusive` NO show can
# currently put a non-open gobo on the wire. That is an engine gap this show
# is the first to walk into; it is filed in logs/gate/revise_ot_v3_report.md
# against the mover-programs owner (add a `gobo` lane to movers.pattern - the
# show already authors `dim` and `pose` lanes there - or drive _gobo_i off a
# program-level clock). Until it lands, the SILHOUETTE passes are PRISM-only
# and the two programs differ by MOTION (scatter_chase's per-head walk vs
# prism_rake's rake), which is what the room will actually see.
#
# The PRISM half is real and measured: booth CH-PRISM 166 = int(128+0.3*127),
# mid CH-PRISM 216 = int(255-0.3*127) - the inverted mid band, exactly as
# MidMovingHead.set_prism documents, on 0 banned-band frames on any head. The
# mid-head clamps are structural (set_gobo clamps to GOBO_MAX 127, set_prism
# inverts the rotation band, both re-applied in finalize()), so a program
# cannot command a mid head into a banned band.
DROP_MOVER_SIL = 0.04
SIL_SCALE = DROP_MOVER_SIL / 0.25
DROP_MOVER_MODE = [
    (tb(26), tb(34), "off"),
    (tb(34), tb(43), "sil"),
    (tb(68), tb(76), "off"),
    (tb(76), 227.950, "sil"),
]


def mover_mode_at(t):
    if t is None:
        return None
    for t0, t1, mode in DROP_MOVER_MODE:
        if t0 - 1e-6 <= t < t1 - 1e-6:
            return mode
    return None


def _mover_scale_at(t):
    m = mover_mode_at(t)
    return 0.0 if m == "off" else (SIL_SCALE if m == "sil" else MOVER_SCALE)


def _scale_mover_dims(track, action, params, t=None):
    if track != "movers":
        return params
    k = _mover_scale_at(t)
    if k == 1.0:
        return params
    if action == "dim" and "level" in params:
        params = dict(params); params["level"] = round(float(params["level"]) * k, 4)
    elif action == "step" and params.get("dim") == "dim" and "value" in params:
        params = dict(params); params["value"] = round(float(params["value"]) * k, 4)
    elif action == "pattern" and isinstance(params.get("lanes"), dict) and "dim" in params["lanes"]:
        lanes = dict(params["lanes"]); d = dict(lanes["dim"])
        for kk in ("base", "hit"):
            if kk in d:
                d[kk] = round(float(d[kk]) * k, 4)
        lanes["dim"] = d; params = dict(params); params["lanes"] = lanes
    return params


def _at_seconds(at):
    if "t_s" in at:
        return float(at["t_s"])
    return tb(at["bar"], at.get("beat16", 0))


def cue(at, label, track, action, params=None, **extra):
    params = _scale_mover_dims(track, action, params or {}, _at_seconds(at))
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


# the statement in force: (t, x, symmetry) - the x punches read it (P1-1)
XBASE = []
# the PATTERN in force: (t, pattern) - the shape chops read it (a chop must
# stay inside the statement's extent class and must differ from it)
PBASE = []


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


# the SIZE and HEIGHT in force: (t, value) - the flat-shape cap (P0-2) is
# priced against them on every statement, stab, lane and chop
SBASE = []
YBASE = []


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
    """P0-2: a tall shape never carries light below the floor the user
    marked - size <= worst_dev_size_cap(y, 1.0) whenever the shape is not
    a flat fan / line. The builder refuses the cue (the engine's L14 keys
    on rotation only and cannot see this yet)."""
    if tall(pat) and float(size) > flat_cap(y) + 0.005:
        raise SystemExit("P0-2: %s at %.3f puts %s at size %.2f, y %.2f - the flat-shape cap there is %.2f "
                         "(a round shape hangs %.2f bands below its centre at size 1.0; author it at y 1.0 and <= %.2f)"
                         % (what, t, pat, size, y, flat_cap(y), 1.986, cap_size()))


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
    """Every authored PATTERN instant (t, t_end) in [t0, t1]: a chop's
    window, and every STATEMENT whose pattern differs from the one in force
    (t, t) - a chop may not overlap another (L5) and, gate 7, no two
    pattern switches on one unit may be closer than CHOP_MIN_S."""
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
    """Gate 7 (chop check): a pattern switch at t and its return at t + dur
    must sit >= CHOP_MIN_S from every other pattern instant on the unit
    (chop starts/ends, statement pattern changes) - the bench verified the
    mid-scan switch clean at 1/16, i.e. a shape HELD for a 16th; on the
    40 Hz wire that is 6 whole frames. Coincident instants (one switch,
    not two) are allowed."""
    for a, b in pats:
        if abs(a - (t + dur)) <= 0.0015 or abs(b - t) <= 0.0015:
            continue                       # back-to-back: one switch
        if a < t + dur + CHOP_MIN_S - 1e-6 and t - CHOP_MIN_S + 1e-6 < b:
            return False
    return True


def size_running(t):
    """The authored size excursion (cue, t0, t_end) still live at t, if any
    (a step with dur, or a white/re-hit's 4 frames)."""
    for c in CUES:
        if c["track"] != "lasers":
            continue
        t0 = tcue(c)
        if c["action"] == "step" and c["params"].get("dim") == "size":
            t1 = t0 + float(c["params"].get("dur_ms", 0)) / 1000.0
        elif c["action"] == "gesture" and c["params"].get("kind") in ("white_hit", "rehit"):
            t1 = t0 + 0.100
        else:
            continue
        if t0 < t - 1e-6 < t1 - 1e-6:
            return c, t0, t1
    return None


def pchop(at, label, shape, dur_ms, unit="both", onsets=None, required=True):
    """T7 PATTERN CHOP - the shape switches on the note and returns to the
    statement. Refused by the builder unless the target is a verified wheel
    entry in the SAME extent class as the statement in force (the engine
    refuses a cross-class chop as well).
    P0-2: a chop to a TALL shape on a carrier wider than the flat cap
    carries a COMPANION size stab down to the cap for exactly the chop's
    frames (the size stab on the chop is free: same note, other dimension),
    so the star / saw wheel / x_cross never hangs below the floor. When a
    live size excursion is in the way it is shortened to end 6 ms before
    the chop; when that cannot be done (or the next size instant is too
    close) the chop is refused: `required` callers stop the build, the
    ride falls back to an aperture stab."""
    t = tcue({"at": at})
    cur = base_pattern(t)
    if pclass(shape) != pclass(cur):
        raise SystemExit("pattern chop %s -> %s at %.3f crosses extent classes (%s -> %s)" % (cur, shape, t, pclass(cur), pclass(shape)))
    if shape == cur:
        raise SystemExit("pattern chop to %s at %.3f is the statement's own shape (a no-op)" % (shape, t))
    dur_ms = float(dur_ms)
    if dur_ms < CHOP_MIN_MS - 1.0:
        if required:
            raise SystemExit("gate 7: chop to %s at %.3f holds %.0f ms - the bench verified the switch at %s (%.0f ms, 6 frames); hold it at least that long" % (shape, t, dur_ms, _CHOP_NOTE, CHOP_MIN_MS))
        return None
    if not pat_clear(t, dur_ms / 1000.0, pat_instants(t - 2.0, t + 2.0)):
        if required:
            raise SystemExit("gate 7: chop to %s at %.3f (%.0f ms) sits inside %.0f ms of another pattern instant (%s)" % (shape, t, dur_ms, CHOP_MIN_MS, pat_instants(t - 0.5, t + 0.5)))
        return None
    companion = None
    if tall(shape) and base_size(t) > flat_cap(base_y(t)) + 0.005:
        cap = cap_size(base_y(t))
        run = size_running(t)
        if run is not None:
            c0, t0, t1 = run
            if c0["action"] != "step" or t - t0 - 0.006 < 0.050:
                if required:
                    raise SystemExit("P0-2: chop to %s at %.3f needs a companion size stab but a size excursion from %.3f is live" % (shape, t, t0))
                return None
            c0["params"]["dur_ms"] = round((t - t0 - 0.006) * 1000.0, 1)
            fr = int((t - t0 - 0.006) / 0.025)
            c0["params"]["env"] = [0, 1, max(1, fr - 1)]
        nxt = min([x for x in size_instants(t, t + 1.0) if x > t + 1e-6] or [t + 10.0])
        dur_ms = min(dur_ms, round((nxt - t - 0.006) * 1000.0, 1))
        if dur_ms < CHOP_MIN_MS - 1.0:
            if required:
                raise SystemExit("P0-2: chop to %s at %.3f cannot carry its companion size stab for a %.0f ms hold (next size instant %.3f)" % (shape, t, CHOP_MIN_MS, nxt))
            return None
        frames = max(3, int(dur_ms / 25.0))
        companion = (cap, [0, 1, frames - 1])
    c = cue(at, label, "lasers", "step", {"dim": "pattern", "value": shape, "dur_ms": dur_ms, "unit": unit})
    if onsets:
        c["params"]["onsets"] = onsets
    if companion is not None:
        lstep(at, "P0-2 companion: %s is a TALL shape - the aperture drops to the flat cap %.2f for the chop's %d frames (carrier %.2f)"
              % (shape, companion[0], int(dur_ms / 25.0), base_size(t)), "size", companion[0], dur_ms, unit=unit, env=companion[1], onsets=onsets)
    return c


def yflip_cut(at, label, value=1, dur_ms=667, unit="both", onsets=None):
    """T6 YFLIP CUT (CH12, bench-verified clean): the held picture flips for
    `dur_ms` and returns - zero-motion editorial cut on a beat."""
    return lstep(at, label, "yflip", value, dur_ms, unit=unit, onsets=onsets)


def gesture(at, label, kind, **p):
    p = dict(p)
    p["kind"] = kind
    gesture_ops_check(tcue({"at": at}), kind)
    return cue(at, label, "lasers", "gesture", p)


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


def tall_spans(t0, t1):
    """[(a, b, pattern, y)] of every TALL statement window overlapping [t0, t1]."""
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


# ── v2.5 (revise_ot_v3) THE CALM IS NOT A STILL PHOTOGRAPH ───────────────
# critic_ot_v3 P0-1: 48.2 s - 46 % of every LIT frame outside the drops -
# held not one authored byte for >= 2 s (watts_intro 99 %, tail 100 %,
# breakdown 86 %, outro_speech 70 %). v2.4 read "calm" as "hold". The fix is
# the shape sub_groove already had and the critic named as the model: ONE
# statement, moving SLOWLY and CONTINUOUSLY on the section's own cadence.
# `breath` is that primitive - ONE counted event (RL-BRIEF 5.1: the ramp
# frames behind it are `sweep` rows, which count zero), carrying an
# arbitrarily long authored ramp on one continuous channel. So an intro can
# breathe for 26 s and still read 0.8 laser ev/bar, and the CONTRAST RATIO
# does not move.
def breath(t, label, dim, value, dur_s, rise=0.45, hold=0.10, unit="both"):
    """A slow authored ramp on ONE continuous channel (CH8 size, CH3 flow,
    CH15 wave): `dur_s` of MOVING bytes for one counted event. `rise` and
    `hold` are fractions of dur_s; the remainder is the fall back to the
    statement, so the section returns to its own base with nothing to
    restate. Every step is >= 1 DMX frame by construction."""
    fr = max(4, int(round(float(dur_s) / 0.025)))
    a = max(2, int(round(fr * float(rise))))
    h = max(0, int(round(fr * float(hold))))
    r = max(2, fr - a - h)
    return lstep(T(t), label, dim, value, round((a + h + r) * 25.0, 1),
                 env=[a, h, r], unit=unit)


def size_instants(t0, t1):
    """Every authored size excursion start in [t0, t1] (hand stabs, gesture
    sizes) - so no two size excursions ever overlap (L5)."""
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


def hand_stabs(bar, items, why):
    """Bar-1 aperture ticks ON the transcribed onsets. `items` =
    [(slot, lane, size)]; each stab's length runs to 6 ms before the next
    size instant (min 50 ms), so the lane never overlaps itself."""
    ts = sorted((on(lane, bar, slot), lane, slot, sz) for slot, lane, sz in items)
    later = size_instants(tb(bar), tb(bar + 1))
    for k, (t, lane, slot, sz) in enumerate(ts):
        nxt = min([x for x in ([q[0] for q in ts[k + 1:]] + [x for x in later if x > t + 1e-6]) ] or [t + 0.150])
        dur = max(0.050, min(0.150, nxt - t - 0.006))
        frames = max(2, int(dur / 0.025))
        env = [0, 1, frames - 1] if frames < 6 else [0, 1, 5]
        size_stab(T(t), "tick bar %d slot %.2f: %s -> aperture stab %.2f (%s)" % (bar, slot, lane, sz, why), sz, round(dur * 1000.0, 1), env, onsets=lane)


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
        # P0-2: a size lane's peak is priced against every tall statement it runs over
        t0 = tcue(c)
        t1 = t0 + float(len_bars) * float(repeat) * BAR
        peak = max(float(lanes["size"].get("base", 0.0)), float(lanes["size"].get("hit", 0.0)))
        for a, b, pat, y in tall_spans(t0, t1):
            check_tall(a, pat, peak, y, "size lane %r (window %.2f-%.2f)" % (label[:40], a, b))
    return c


def gesture_ops_check(t, kind):
    """P0-1 (c), builder-side: a per-unit x / angle op is room space only
    under UNISON (the renderer re-maps a pair-space value by the statement's
    symmetry); the loader refuses it too, this names the bar."""
    spec = GEST.get(kind) or {}
    sym = base_x(t)[1]
    for op in spec.get("ops", []):
        if op.get("dim") in ("x", "angle") and op.get("unit") in ("L", "R") and sym != "unison":
            raise SystemExit("P0-1: gesture %s at %.3f has a per-unit %s op under symmetry %s - use a `both` op (wipe_through) or unison (split)"
                             % (kind, t, op.get("dim"), sym))


GEST = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "_gestures.json"), encoding="utf-8"))["gestures"]


def wipe(at, label, beats=1.0, span=0.6):
    """G1 WIPE-THROUGH (P0-1): one `both` ramp from the statement's x by
    +span; under mirror L travels to house right while R travels to house
    left, so the heads pass THROUGH each other inside the beat (under canon
    R passes an 8th late). Never under unison (that is `split`)."""
    t = tcue({"at": at})
    x0, sym = base_x(t)
    if sym == "unison":
        raise SystemExit("wipe at %.3f under unison would move both heads together - use split()" % t)
    if sym == "crossed":
        raise SystemExit("wipe at %.3f under crossed: the engine folds a both-x to max/min and the heads bounce" % t)
    if span / beats > 0.6 + 1e-9:
        raise SystemExit("wipe at %.3f: %.2f span over %.2f beat is over the measured 0.6 span/beat" % (t, span, beats))
    if x0 + span > 1.0 + 1e-9:
        raise SystemExit("wipe at %.3f: x %.2f + span %.2f leaves the scan field" % (t, x0, span))
    return gesture(at, label, "wipe_through", beats=beats, span=span)


def uncross(at, label, beats=1.0, span=0.40, land_label=None):
    """G8b UN-CROSS (P0-1): the statement leaves CROSSED for MIRROR at x
    0.75 AT the gesture instant (L 0.75 / R 0.25 - byte-identical to the
    held X), one `both` ramp 0.75 -> 0.75 - span opens the X into a
    parallel pair (L -> 0.35, R -> 0.65 at 0.40) and the landing statement
    restates the ramp's end so nothing jumps. span / beats <= 0.6."""
    t = tcue({"at": at})
    if span / beats > 0.6 + 1e-9:
        raise SystemExit("uncross at %.3f: %.2f span over %.2f beat is over the measured 0.6 span/beat" % (t, span, beats))
    if base_x(t) != (0.75, "mirror"):
        state(at, "UN-CROSS leaves CROSSED at t0: MIRROR x 0.75 (L 0.75 / R 0.25 - the same picture as the held X; under `crossed` a both-ramp would fold to max/min and bounce)",
              unit="both", symmetry="mirror", x=0.75)
    g = gesture(at, label, "uncross", beats=beats, span=span)
    state(T(t + beats * BEAT), land_label or "the un-cross lands: MIRROR x %.2f (the ramp's end, no jump)" % (0.75 - span),
          unit="both", x=round(0.75 - span, 3))
    return g


def onset_lane(at, label, track, len_bars, lane_src, lanes):
    return pattern(at, label, track, len_bars, 1, lanes, grid={"onsets": lane_src, "quantize": 32})


def bars_str(*rows):
    for r in rows:
        assert len(r) == 16, (len(r), r)
    return list(rows)


def dim_state(at, surf, level, label):
    return cue(at, label, surf, "dim", {"level": level})


def accent(at, label, moment, surfaces, dur_ms, white=True):
    return cue(at, label, "accent", "hit", {"moment": moment, "surfaces": surfaces, "white": white, "dur_ms": dur_ms})


def burst(at, label, hz=8.0, ms=375):
    """P1-2: a burst that STROBES - 8 Hz x 0.375 s = 3 cycles (6 edges)."""
    return gesture(at, label, "strobe_burst", hz=hz, ms=ms)


def black(at, label, frames=BLACK_FRAMES):
    return gesture(at, label, "black_stab", frames=frames)


# ══════════════════════════════════════════════════════════════════════
# THE TRANSCRIPTION + THE RIDE ENGINE
# ══════════════════════════════════════════════════════════════════════
TL = json.load(open(os.path.join(ROOT, "docs", "shows", "inzo_overthinker_timeline.json"), encoding="utf-8"))
DET = TL["lanes"]["detail"]
TOL = BEAT / 8.0


def onsets(lane, t0, t1):
    ts, lv = DET[lane]["t"], DET[lane]["lvl"]
    return [(float(t), float(l)) for t, l in zip(ts, lv) if t0 - 1e-6 <= t < t1 - 1e-6]


def on(lane, bar, slot, tol=0.095):
    """The transcribed onset of `lane` nearest grid slot (bar, slot) - the SOUND, not the grid."""
    want = tb(bar, slot)
    best = min(DET[lane]["t"], key=lambda t: abs(t - want))
    if abs(best - want) > tol:
        raise SystemExit("no %s onset near bar %d slot %.2f (%.3f); nearest %.3f" % (lane, bar, slot, want, best))
    return round(float(best), 4)


def in_any(t, spans):
    return any(a - 1e-6 <= t < b + 1e-6 for a, b in spans)


def clusters(t0, t1, win=0.080, exclude=()):
    """Greedy clusters of every kick/snare/wub onset in [t0, t1): one laser
    event per cluster, placed ON THE BASS NOTE when the cluster has one and
    every member stays inside +-1/32 of it (the aperture answers the bass,
    so the size lane's instants ARE the wub's), else on the latest member
    (so every member is inside L5's window)."""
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


# (gate 6) the fixture's gate_pulse() refuses a second CH1 pulse on the same
# unit inside 1/LASER_EDGE_MAX_HZ = 100 ms of WALL clock (dmx/laser.py; the
# 10 Hz house rule). The wire harness runs both threads on one phase-locked
# clock, the real server does not: a chop authored 107 ms after a black stab
# on the same unit was refused once on the real server (degraded to a size
# stab, gate 6 panic1 run). One DMX frame of margin on top of the period.
GATE_GAP = 0.100 + 0.025


def gate_instants(t0, t1):
    """(t, unit) of every authored CH1 pulse so far inside [t0, t1]: black
    stabs (both units) and step chops (their unit)."""
    out = []
    for c in CUES:
        if c["track"] != "lasers":
            continue
        if c["action"] == "gesture" and c["params"].get("kind") == "black_stab":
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
    """Would a chop at t on `unit` arm gate_pulse inside GATE_GAP of another
    authored pulse on that unit?"""
    for g, gu in gates:
        if abs(g - t) < GATE_GAP and (gu == "both" or unit == "both" or gu == unit):
            return True
    return False


def laser_instants(t0, t1):
    """Every laser instant authored so far inside [t0, t1] (gestures,
    statements, hand steps) - the notes the gesture layer already answers."""
    out = []
    for c in CUES:
        if c["track"] != "lasers" or c["action"] in ("arm", "dim", "cue", "pattern", "state"):
            continue                      # a STATEMENT is not an answer (L5 counts excursions)
        if c["action"] == "gesture" and c["params"].get("kind") in ("canon", "freeze"):
            continue
        t = tcue(c)
        if t0 - 0.2 <= t <= t1 + 0.2:
            out.append(t)
    return sorted(out)


def emit_ride(name, t0, t1, sizes, x_busy=(), quiet_kick=0.0, quiet_wub=0.0, gate_start=0, win=0.080,
              budget=None, dark_spans=(), snare_cycle="c", merge_ms=0.0, gate_busy=(), punch=(0.18, -0.18, 0.22, -0.15),
              shapes=None, wub_cycle="s", pat_busy=(), size_override=(), chop_ms=167):
    """The TICK layer of one ride, derived from the transcription:
    wub -> aperture stab (level = the bass note's own loudness) OR, on the
           notes `wub_cycle` spells 'p', a PATTERN CHOP to one of the drop's
           two wub shapes (alternating, never the statement's own shape,
           always inside its extent class) - per-note shape switching;
    snare without a wub -> 3-frame gate chop, alternating heads ('c'),
           an x punch ('x') or a vertex-POLYGON snap ('p' - a chop to the
           drop's snare shape);
    a kick alone -> x punch >= 0.15 off the statement in force.
    `snare_cycle` / `wub_cycle` are uneven strings so no lane is a clock.
    Each tick DECLARES the lane whose role it plays (size/pattern answer the
    bass, the gate the crack, x the kick), on the cluster's latest member so
    every member is inside +-1/32.
    `shapes` = {"wub": [A, B], "snare": P} or a list of windows
    [(t0, t1, {"wub": [...], "snare": P}), ...] for rides whose statement
    changes extent class (the 1B line hero, the D2 propeller scissor).
    `size_override` = [(t0, t1, sizes)]: the stab levels inside a window
    (a spinning statement is capped by the extent rule, so its stabs go
    DOWN from the cap instead of up past it).
    A cluster the GESTURE layer already answers (every member within 1/32 of
    an authored laser instant) needs no tick. `budget` (P0-6): when the
    ride is over its share of the L4 cap, single notes go - quiet ones
    (lvl < 0.7) first, then (second pass, rolls only) notes under 0.9 -
    per bar and only from bars whose laser total is over 12, never where
    the removal opens a hole > 0.64 s, never two neighbours (a roll keeps
    its pulse at half rate), never a full-loudness note."""
    answered = laser_instants(t0, t1)
    cl = [c for c in clusters(t0, t1, win, exclude=dark_spans)
          if not (c["lanes"] == {"kick"} and c["kick"] < quiet_kick)
          and not (c["lanes"] == {"wub"} and c["wub"] < quiet_wub)]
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
        def bar_of(t):
            return int((t - DB0) / BAR)
        fixed_t = [tcue(c) for c in CUES if c["track"] == "lasers" and c["action"] in ("state", "gesture", "step")
                   and t0 - 0.2 <= tcue(c) <= t1 + 0.2]
        gone = set()
        for ceiling in (0.7, 0.9):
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
                if nbar <= 12:
                    continue
                keep = sorted([c["t"] for q, c in enumerate(cl) if q not in gone and q != k] + answered)
                t = cl[k]["t"]
                prev = max([x for x in keep if x < t] or [t0 - 10.0])
                nxt = min([x for x in keep if x > t] or [t1 + 10.0])
                if nxt - prev > 0.64:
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

    def chop_target(t, sh, role):
        """The shapes this note may switch to: the drop's pair, skipping the
        one the statement already shows and anything outside the statement's
        extent class; None when nothing fits (the tick falls back)."""
        cur = base_pattern(t)
        cands = sh.get(role) if sh else None
        if cands is None:
            return None
        if isinstance(cands, str):
            cands = [cands]
        cands = [c for c in cands if c != cur and pclass(c) == pclass(cur)]
        return cands or None

    # the PATTERN instants already authored (hand chops, shape holds) - a tick chop never overlaps one
    pats = pat_instants(t0, t1)
    # a stab's RELEASE may not run onto a statement whose cap is lower (a
    # spinning carrier, a tall shape): the size_override window starts and
    # every tall statement's start are size instants too (gate 7: the
    # 186.639 pickup stab released 0.61 onto the bar-70 scissor's 0.50 cap)
    capped_starts = sorted({a for a, _b, _p, _y in tall_spans(t0, t1) if t0 < a <= t1}
                           | {tcue(c) for c in CUES if c["track"] == "lasers" and c["action"] == "state"
                              and float((c["params"].get("spin") or {}).get("v", 0.0) or 0.0) > 0.0
                              and t0 < tcue(c) <= t1})
    size_ts = sorted([c["t"] for c in cl if "wub" in c["lanes"]] + size_instants(t0, t1) + capped_starts)
    gates = gate_instants(t0, t1)
    written = []
    gi, xi, si, wi, pi, qi = gate_start, 0, 0, 0, 0, 0
    pat_ts = []        # the pattern instants THIS ride writes (t, t_end)

    def pat_free(t, dur):
        # gate 7: the chop and its return clear every other pattern instant
        # on the unit by CHOP_MIN_S (statement pattern changes included)
        return pat_clear(t, dur, pats + pat_ts)

    def pat_dur(t, cap):
        """The hold a chop at t can have: <= cap, ending 6 ms before the
        next size instant (the companion) and CHOP_MIN_S before the next
        pattern instant. Under CHOP_MIN_MS the caller does not chop."""
        nxt = min([a - CHOP_MIN_S for a, _ in pats + pat_ts if a > t + 1e-6] + [x for x in size_ts if x > t + 1e-6] or [t + cap])
        d = min(cap / 1000.0, nxt - t - 0.006)
        return round(d * 1000.0, 1)

    def snap_ok(t, shape):
        """Can a snap to `shape` at t carry the P0-2 companion size stab it
        needs (a tall shape on a carrier over the flat cap)?"""
        if not (tall(shape) and base_size(t) > flat_cap(base_y(t)) + 0.005):
            return True
        run = size_running(t)
        if run is not None and (run[0]["action"] != "step" or t - run[1] - 0.006 < 0.050):
            return False
        nxt = min([x for x in size_instants(t, t + 1.0) if x > t + 1e-6] or [t + 10.0])
        return (nxt - t - 0.006) * 1000.0 >= CHOP_MIN_MS - 1.0

    for c in cl:
        t = c["t"]
        b = int((t - DB0) / BAR)
        slot = int(round((t - DB0 - b * BAR) / B16))
        who = "+".join(sorted(c["lanes"]))
        sh = shapes_at(t)
        if "wub" in c["lanes"]:
            want_chop = wub_cycle[wi % len(wub_cycle)] == "p"
            wi += 1
            tg = chop_target(t, sh, "wub") if want_chop else None
            if tg and not in_any(t, pat_busy) and pat_free(t, CHOP_MIN_S):
                shape = tg[pi % len(tg)]
                pi += 1
                dur = pat_dur(t, chop_ms)
                c_ = None
                if dur >= CHOP_MIN_MS - 1.0:
                    c_ = pchop(T(t), "tick %s bar %d slot %d: %s -> SHAPE CHOP %s -> %s for %.0f ms (bass lvl %.2f)"
                               % (name, b, slot, who, base_pattern(t), shape, dur, c["wub"]), shape, dur, onsets="wub", required=False)
                if c_ is not None:
                    dur = float(c_["params"]["dur_ms"])
                    pat_ts.append((t, t + dur / 1000.0))
                    written.append([t, "pattern", "both", None])
                    continue
            nxt = min([s for s in size_ts if s > t + 1e-6] or [t + 0.200])
            dur = min(0.200, nxt - t - 0.006)
            if dur < 0.050:
                # no room for a 2-frame stab before a capped statement: the
                # note is answered by an x punch instead (gate 7)
                x0, sym = base_x(t)
                d = punch[xi % len(punch)]
                val = 0.5 + d if sym == "unison" else min(0.47, max(0.05, x0 + d if 0.05 <= x0 + d <= 0.47 else x0 - d))
                xi += 1
                lstep(T(t), "tick %s bar %d slot %d: %s -> x punch %.2f -> %.2f (%.0f bytes; no room for a stab before the capped statement at %.3f)"
                      % (name, b, slot, who, x0, val, abs(val - x0) * 127, nxt), "x", round(val, 3), 80, onsets="kick")
                written.append([t, "x", "both", None])
                continue
            frames = max(2, int(dur / 0.025))
            env = [0, 1, frames - 1] if frames < 8 else [0, 2, 6]
            lvl = c["wub"]
            szs = sizes_at(t)
            val = szs[min(len(szs) - 1, int(lvl * len(szs)))]
            size_stab(T(t), "tick %s bar %d slot %d: %s -> aperture stab %.2f (bass lvl %.2f)" % (name, b, slot, who, val, lvl),
                      val, dur_ms=round(dur * 1000.0, 1), env=env, onsets="wub")
            written.append([t, "size", "both", None])
        elif "snare" in c["lanes"] and snare_cycle[si % len(snare_cycle)] == "p" \
                and chop_target(t, sh, "snare") and not in_any(t, pat_busy) and pat_free(t, CHOP_MIN_S) \
                and pat_dur(t, chop_ms) >= CHOP_MIN_MS - 1.0 \
                and snap_ok(t, chop_target(t, sh, "snare")[qi % len(chop_target(t, sh, "snare"))]):
            si += 1
            tg = chop_target(t, sh, "snare")
            shape = tg[qi % len(tg)]
            qi += 1
            dur = pat_dur(t, chop_ms)
            c_ = pchop(T(t), "tick %s bar %d slot %d: %s -> POLYGON SNAP %s -> %s for %.0f ms (the crack)"
                       % (name, b, slot, who, base_pattern(t), shape, dur), shape, dur, onsets="snare", required=True)
            dur = float(c_["params"]["dur_ms"])
            pat_ts.append((t, t + dur / 1000.0))
            written.append([t, "pattern", "both", None])
        elif (gate_crowded(t, "L" if gi % 2 == 0 else "R", gates) or in_any(t, gate_busy)) and in_any(t, x_busy):
            # (gate 6) the gate is unavailable - inside GATE_GAP of an
            # authored pulse, or inside a gate_busy window an authored
            # gesture owns - AND x belongs to a gesture here: the note is
            # answered by that gesture; a tick would either be refused on
            # the real server or overlap the gesture's dimension (L5).
            # revise_ot_v3: `or in_any(t, gate_busy)` generalises what the
            # row always meant. Without it a gate_busy note fell through to
            # the x-punch fallback and collided with the live x ramp (the
            # drop1 fill's stairs, L5) - which is the same finding the
            # gate_crowded half was written for.
            if "snare" in c["lanes"]:
                si += 1
            print("  NOTE %s: tick at %.3f (%s) skipped - gate crowded by an authored pulse within %.0f ms and x busy"
                  % (name, t, who, GATE_GAP * 1000))
        elif (("snare" in c["lanes"] and not (snare_cycle[si % len(snare_cycle)] == "x" and not in_any(t, x_busy))) or in_any(t, x_busy)) \
                and not in_any(t, gate_busy) \
                and not gate_crowded(t, "L" if gi % 2 == 0 else "R", gates):
            if "snare" in c["lanes"]:
                si += 1
            unit = "L" if gi % 2 == 0 else "R"
            gi += 1
            c_ = chop(T(t), "tick %s bar %d slot %d: %s -> gate chop %s (3 frames)" % (name, b, slot, who, unit), unit=unit, onsets="snare")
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
            lstep(T(t), "tick %s bar %d slot %d: %s -> x punch %.2f -> %.2f (%.0f bytes)"
                  % (name, b, slot, who if "snare" in c["lanes"] else "kick alone", x0, val, abs(val - x0) * 127),
                  "x", round(val, 3), 80, onsets="kick")
            written.append([t, "x", "both", None])
    return written


def emit_rests(name, t0, t1, written, every_bars=2.0, solo_first="L", prefer_solo=False, avoid=()):
    """One laser rest per 2 bars, in the MUSIC'S OWN GAP: both heads out
    >= 1/8 where the rhythm leaves >= 0.42 s; else one head out half a
    beat (solo), with that head's chops handed to the other."""
    ons = sorted({t for lane in ("kick", "snare", "wub") for t, _ in onsets(lane, t0 - 0.5, t1 + 0.5)})
    fixed = laser_instants(t0, t1)
    k, s = 0, t0
    while s + every_bars * BAR <= t1 + 1e-3:
        e = s + every_bars * BAR
        best = None
        for i in range(len(ons) - 1):
            a, b = ons[i], ons[i + 1]
            if a < s or a >= e - 0.3 or in_any(a + 0.06, avoid) or in_any(b - 0.02, avoid):
                continue
            if any(abs(a + 0.06 - f) < 0.26 for f in fixed):
                continue
            if best is None or (b - a) > best[0]:
                best = (b - a, a, b)
        if best and best[0] >= 0.42 and not prefer_solo:
            dur = min(0.5 * BEAT + 0.002, best[0] - 0.10)
            at = best[1] + 0.06
            bar = int((at - DB0) / BAR)
            lstep(T(at), "REST %s bar %d: both heads out %.0f ms in the music's own gap (%.2f s of silence there)"
                  % (name, bar, dur * 1000, best[0]), "lit", 0, round(dur * 1000.0, 1))
        elif best:
            unit = solo_first if k % 2 == 0 else ("R" if solo_first == "L" else "L")
            other = "R" if unit == "L" else "L"
            at = best[1] + 0.06
            bar = int((at - DB0) / BAR)
            gesture(T(at), "REST %s bar %d: %s solo - %s out for half a beat (in the music's gap)" % (name, bar, unit, other), "solo", unit=unit, beats=0.505)
            for w in written:
                if w[1] == "gate" and w[2] == other and at <= w[0] < at + 0.505 * BEAT and w[3] is not None:
                    w[3]["params"]["unit"] = unit
                    w[2] = unit
        k += 1
        s = e


def swap_window(t_dark, dur, t_state, label, **st):
    """P1-5: a pattern swap hidden inside a >= 1-beat dark window - the
    dark starts ON a note, the new statement sits inside it 60-90 ms
    before the note the beams come back on (so that note is answered)."""
    lstep(T(t_dark), "HIDING WINDOW: beams out %.0f ms (the CH4/CH5 change hides here, >= 1 beat dark)" % (dur * 1000), "lit", 0, round(dur * 1000, 1))
    return state(T(t_state), label, lit=True, **st)


# ── the bed ───────────────────────────────────────────────────────────
def void_bed(t_void, t_slam, name):
    """P0-3: the bed is DARK for the whole void, as state (not a hold that
    releases a frame early): dims to 0 at the void start; the room hold
    ends >= 100 ms before the slam; the slam restores 0.25 (bar1_bed)."""
    dim_state(T(t_void), "movers", 0.0, "VOID %s: movers dark (state) for the whole void" % name)
    dim_state(T(t_void), "ceiling", 0.0, "VOID %s: ceiling dark (state)" % name)
    dim_state(T(t_void), "triangle", 0.0, "VOID %s: triangle dark (state)" % name)
    hold = t_slam - 0.110 - (t_void + 0.02)
    if hold > 0.1:
        cue(T(t_void + 0.02), "VOID %s: room blackout, released 110 ms BEFORE the slam so the white hit is 4 lit frames" % name,
            "room", "hold", {"carrier": "blackout"}, dur=round(hold, 3))


def bar1_bed(at_t, name, prog, led, pal=None, pop_ms=400, rest_ceiling=0.10):
    cue(T(at_t), "bed %s: movers %s at the slam - the bed's hit is the step out of the void" % (name, prog), "movers", "program", {"name": prog})
    cue(T(at_t), "bed %s: movers pose auto - the heads MOVE through the drop (P0-1)" % name, "movers", "pose", {"name": "auto"})
    dim_state(T(at_t), "movers", 0.25, "bed %s: movers 0 -> 0.25 (state) on the slam" % name)
    accent(T(at_t), "bed %s: ceiling WHITE POP on the impact (strobe-class exemption)" % name, "white_pop", ["ceiling"], pop_ms)
    cue(T(at_t), "bed %s: ceiling %s" % (name, led), "ceiling", "program", {"name": led})
    dim_state(T(at_t), "ceiling", 0.25, "bed %s: ceiling 0 -> 0.25 (state) on the slam" % name)
    dim_state(T(at_t), "triangle", 0.25, "bed %s: triangle 0 -> 0.25 (state) on the slam" % name)
    if pal:
        cue(T(at_t), "bed hue %s under the new laser colour" % pal, "look", "palette", {"name": pal})
    dim_state(T(at_t + 0.400), "ceiling", rest_ceiling, "bed %s: the ceiling RESTS at %.2f for the ride so its rhythm echo (hits to 0.25) is visible (P1-6)" % (name, rest_ceiling))
    cue(T(at_t + 8 * B16), "bed %s: triangle dip on beat 3 (the snare)" % name, "triangle", "step", {"dim": "dim", "value": 0.08, "dur_ms": 80})
    cue(T(at_t + 9 * B16), "bed %s: ... and back" % name, "triangle", "step", {"dim": "dim", "value": 0.25, "dur_ms": 80})
    cue(T(at_t + 12 * B16), "bed %s: movers dip on beat 4" % name, "movers", "step", {"dim": "dim", "value": 0.12, "dur_ms": 120})
    cue(T(at_t + 13 * B16), "bed %s: ... and back" % name, "movers", "step", {"dim": "dim", "value": 0.25, "dur_ms": 120})


# a bed `dim` step is a LEVEL (Director._tc_step -> set_dim) that holds until the next step, so every
# dip/hit is written as the pair "x_" - the excursion and its return - or the surface parks on it
MOVER_DIP = bars_str("..x_............", "..........x_....")
MOVER_DIP_B = bars_str("......x_........", "..x_............")
CEIL_PULSE = bars_str("x-------_.......", "....x---_.......")
TRI_BEAT = bars_str("x_..............", "8_..............")


def ride_bed(b0, nbars, follow="lead", mover=MOVER_DIP, tri=TRI_BEAT, ceil=CEIL_PULSE):
    """The rhythm echo under the beams. Movers rest at 0.25 and DIP to 0.06
    for a sixteenth on an off-beat 8th (one dip per bar, alternating
    position, re-phased every 3 beats = L7d's odd cycle); the ceiling rests
    at 0.10 and PULSES to 0.25 for a beat on 1 (even bars) / the and-of-2
    (odd bars); the triangle is the half-time heartbeat (a 16th on 1).
    Every hit carries its own return (`_`), so nothing parks."""
    if nbars >= 4:
        ln, reps = 2, int(round(nbars / 2.0))
        mv, mvb, tr, ce = bars_str(*mover), bars_str(*MOVER_DIP_B), bars_str(*tri), bars_str(*ceil)
    else:
        ln, reps = 1, max(1, int(nbars))
        mv, mvb, tr, ce = bars_str(mover[0]), bars_str(MOVER_DIP_B[0]), bars_str(tri[0]), bars_str(ceil[0])
    vary = {"cycle": ["A", "B", "A"], "B": {"lanes": {"dim": {"steps": mvb}}}}
    if reps > 1:
        vary["cycle_beats"] = 3
    pattern(B(b0), "bed: movers DIP 0.25 -> 0.06 for a 16th on an off-beat 8th%s" % (", re-phased every 3 beats (the odd cycle against the bar)" if reps > 1 else ""),
            "movers", ln, reps, {"dim": {"base": 0.25, "hit": 0.06, "steps": mv}}, vary=vary)
    pattern(B(b0), "bed: the ceiling PULSES 0.10 -> 0.25 for a beat on 1 / the and-of-2 (the rhythm echo the lasers do not play)",
            "ceiling", ln, reps, {"dim": {"base": 0.10, "hit": 0.25, "steps": ce}})
    pattern(B(b0), "bed: triangle heartbeat - a 16th on 1, the half-time skeleton",
            "triangle", ln, reps, {"dim": {"base": 0.06, "hit": 0.25, "steps": tr}})


def hero(b0, nbars, why, led=None, sparse=False):
    """P0-7: the bed DUCKS under a laser hero statement - as STATE on all
    three surfaces at the hero's first frame (ceiling 0.08, triangle 0.08,
    movers 0.10), restored at its last; the mover chase inside is dips
    0.10 -> 0.03, so nothing re-raises the bed."""
    t0, t1 = tb(b0), tb(b0 + nbars)
    dim_state(T(t0), "ceiling", 0.08, "HERO %s: ceiling ducks to 0.08 (state)" % why)
    dim_state(T(t0), "triangle", 0.08, "HERO %s: triangle ducks to 0.08 (state)" % why)
    dim_state(T(t0), "movers", 0.10, "HERO %s: movers duck to 0.10 (state)" % why)
    if led:
        cue(T(t0), "HERO %s: ceiling %s" % (why, led), "ceiling", "program", {"name": led})
    # `sparse`: one dip per hero instead of one per bar (drop 2 carries two heroes and the lasers must keep >= 60 % of its events)
    mv = ["..x_............"] + (["................"] if sparse else ["..x_............"]) * (nbars - 1)
    ce = (["................"] if sparse else ["........x_......"]) * (nbars - 1) + ["........x_......"]
    pattern(B(b0), "bed: %s - movers dip 0.10 -> 0.03 for a 16th on the and-of-1" % why, "movers", nbars, 1,
            {"dim": {"base": 0.10, "hit": 0.03, "steps": bars_str(*mv)}})
    pattern(B(b0), "bed: %s - the ceiling dips 0.08 -> 0.03 for a 16th on the 3 (the echo keeps breathing under the hero)" % why, "ceiling", nbars, 1,
            {"dim": {"base": 0.08, "hit": 0.03, "steps": bars_str(*ce)}})
    dim_state(T(t1), "ceiling", 0.10, "HERO %s ends: ceiling back to its ride rest 0.10" % why)
    dim_state(T(t1), "triangle", 0.25, "HERO %s ends: triangle back to 0.25" % why)
    dim_state(T(t1), "movers", 0.25, "HERO %s ends: movers back to 0.25" % why)


# ══════════════════════════════════════════════════════════════════════
# HEADER
# ══════════════════════════════════════════════════════════════════════
HEADER = {
    "_README": [
        "INZO - Overthinker: v2.2r note-resolution, laser-forward timecode show,",
        "authored FROM SCRATCH against RL-BRIEF (the 16 laws), RL-lasershow (the",
        "craft), RL-diagnosis (what bored the user), AUTHORING.md, revised",
        "against the adversarial critique (logs/gate/critic_ot.md) and FITTED",
        "TO THE MEASURED FIXTURE (dmx/laser_bench.json, 2026-08-21): a 12-step",
        "CH14 band (Y gestures demoted to X / size / shape / symmetry / yflip),",
        "the measured extent rule (every rotated or spinning statement sized to",
        "worst_dev_size_cap, L14 = 0), and the verified wheel of 85 shapes - the",
        "pattern CHOP is a tick primitive inside one extent class (per-note shape",
        "switching, never faster than 1/16), the ellipse blooms at the 1B/2B",
        "slams, the yflip cut is the beat-4 word, seg16/seg32 carry the",
        "gradients, the gate floor is the measured 3 frames. CH16 draw stays",
        "refused and is not authored. REVISED (revise_ot_v22) against the wire:",
        "wipe-throughs and un-crosses are one both-ramp each (the heads really",
        "pass through each other), every ROUND shape is priced at the flat cap",
        "0.50 at the top of the band (the engine's extent rule sees rotation",
        "only), R draws asymmetric shapes upright, the family carries two bars",
        "of every drop, the voids end at the slam, the exit contracts. v2.3",
        "(ot_ylower): on the re-calibrated 8-32 band the FLAT statements (fans,",
        "dashed fans, lines) leave the top - ride carriers at y 0.70 (aperture",
        "0.35 = the cap there), builds / grooves / the exit at 0.60, the flat",
        "hero bars at 0.85 (0.41) - while every TALL shape (blooms, polygons,",
        "saw wheels / stars / circles, the scissor, ring / spiral / clock) and",
        "every slam bar stays at 1.0 where its cap is 0.50. authority:",
        "exclusive - from LOCKED_HARD to the end nothing the show did not write",
        "may change the room. The lasers are pinned at 100 % (arm on + dim 1.0,",
        "never lower; darkness is a gate event or lit:false). Movers, ceiling",
        "and triangle rest at 0.25 HARD (bed regime A); the only exemption is a",
        "strobe-class ceiling event (white_pop) at the impacts and the 202.501",
        "pickup. The bed ducks to <= 0.10 under every laser hero statement and",
        "is DARK (state) through every void.",
        "",
        "Shape plan (the wheel): Watts passages ring -> spiral -> clock (liquid,",
        "atmospheric); build 1 fans -> dashed fans -> octagon -> pentagon -> square",
        "-> triangle -> the line (polygons tightening, the roll a line/dashed-line",
        "flicker); build 2 wide fan -> picture frame -> double arch -> arch -> the",
        "pair -> a two_lines plane. Per-drop chop families, escalating: DROP 1 the",
        "TEETH (saw_wheel / spiky_circle on the bass, triangle_with_vertices on the",
        "crack), 1B the ANGLES (x_cross / v_shape; square_with_vertices; inside",
        "the line hero dashed_line / line_with_endpoints; short_line), DROP 2",
        "STARS & BLADES (star / four_point_star, then + tri_blade_propeller;",
        "pentagon_with_vertices / pentagon_vertices; under the propeller scissor",
        "pinwheel / snowflake; ring_of_triangles), 2B the",
        "CIRCLES (segmented_circle / squiggly_circle / dashed_elipse / flower;",
        "hexagon /",
        "octagon_with_vertices). A chop never crosses an extent class; fan ->",
        "line changes still hide in a >= 1 beat dark window.",
        "",
        "Colour plan: COOL in the approaches (cyan/blue ring and fans, the builds",
        "end blue then white), HOT at the drops (DROP 1 red, 1B pink/red split,",
        "DROP 2 green with the pink split, 2B red/yellow + the seg-32 gradient;",
        "1B's hero carries seg-16),",
        "one colour event per 4 bars inside every drop, two hues per instant.",
        "",
        "Three laser layers everywhere the music is dense: a STATEMENT",
        "(lasers.state - symmetry mode, pattern, colour, size, height, angle or",
        "spin) that changes every 2 bars in drops (position every 2 bars, the",
        "carrier every 4), a GESTURE lane (1-2 per bar: wipes through each other",
        "at the measured 0.6 span, stairs of 0.6, shape holds, yflip cuts, 8 Hz",
        "bursts, 3-frame black stabs, solos - no flyover and no angle sweep: Y is",
        "12 steps and a rotated fan is capped by the extent rule) and a TICK lane that",
        "answers the transcribed kick / snare / wub onsets of",
        "docs/shows/inzo_overthinker_timeline.json: inside the drop rides every",
        "onset cluster (+-1/32) the gesture layer has not already answered gets",
        "ONE laser event placed ON the sound - a bass note moves the aperture",
        "(stab level = the note's own loudness) or SWITCHES THE SHAPE (a pattern",
        "chop to one of the drop's two or three wub shapes, alternating, never",
        "the carrier, always its extent class), a crack without a bass note",
        "chops the gate (3 frames) on alternating heads or snaps a vertex",
        "polygon, a kick alone punches the pair >= 0.15 off the statement in",
        "force. Each tick DECLARES the lane it",
        "answers (`onsets`) so the anti-periodicity law prices it against the",
        "music. Rests sit in the music's own gaps; the pattern swaps hide in",
        "the longest of them.",
        "",
        "Every drop executes the DROP TEMPLATE frame by frame: void (bed dark",
        "as state, room hold released 110 ms before the slam) -> white crossed",
        "hit, 4 LIT frames -> colour at +100 ms -> ticks on the sound -> a",
        "DIFFERENT beat-2 / beat-4 word per rank (r1 un-cross at once + stairs,",
        "the yflip cut on beat 4; r2 the ELLIPSE BLOOM crossed and HELD the whole",
        "bar with the rings pumping on the kicks and a colour stab on beat 4; r3",
        "un-cross then L/R SOLO alternation on the wub pair, yflip on beat 4; r4",
        "the ellipse at the dragged onset, two 8 Hz syncopated stabs, canon from",
        "beat 3, the yflip cut to the black) -> 3-frame black stab on the",
        "and-of-4. Every bar 1 also announces its drop's shape family with one",
        "hand-authored chop.",
        "",
        "KEEPERS verbatim: the crux (179.850 narrows -> 181.013 black on the",
        "lowpass gate -> 181.335 DROP 2), the 202.728 dragged slam with the",
        "202.501 pickup on the ceiling, the 128.001 arrival out of 13 s of",
        "laser silence, and the outro falling with the music at 227.950.",
        "",
        "Bar-by-bar cue sheet with a WHY column: docs/shows/inzo_overthinker_show.md.",
        "Built by a deterministic script (the tick layer is derived from the",
        "transcription); the JSON is the authority.",
    ],
    "song": "INZO - Overthinker",
    "source_file": "music/INZO - Overthinker.wav",
    "duration_s": 268.0,
    "notes": ("v2.5 (2026-08-22, revise_ot_v3 - logs/gate/critic_ot_v3.md): the quiet was calm on the EVENT COUNT and FROZEN on the wire - 46 % of every lit frame outside the drops held zero authored bytes for >= 2 s. "
          "L4 caps a speech/ambient section at 0.50 laser ev/bar, so the fix adds ONE event to the intro and one to the breakdown and NONE to the outro or the tail: each calm passage now rides ONE size envelope 8-20 s long (a sweep counts once), "
          "wears the SEG-16 gradient the direction asks for OUTSIDE the drops (a colour bank and a CH3 flow are state keys, so they are free), and is a MIRRORED PAIR instead of one picture drawn twice at centre (a symmetry is free too). "
          "Longest lit hold: intro 11.5 -> 0.35 s, breakdown 8.0 -> 0.35 s, outro 7.5 -> 0.40 s, tail 10.7 -> 1.12 s; frozen share of non-drop lit time 46 -> 10 %. The show ends on TWO_LINES, the plane the direction names. "
          "The FAN BOUNCE reaches every drop (r1 x3, r2 x1, r3 x2, r4 x2, each on a transcribed onset so the ride deletes the tick it replaces); the FLOWER carries drop2b bars 81-82 so the finale is not five bars of one fan; "
          "the GOBO claim is struck - the mover gobo byte is 0 on every frame and no show under exclusive authority can currently change that (an engine item, filed). "
          "v2.4 (2026-08-22, recho_ot - the user's DYNAMIC RANGE direction, read as a CONTRAST law): the DROPS are untouched (their laser vocabulary is byte-identical bar for bar; only the mover bed changed) "
          "and the quiet half of the show was re-priced. Five follower lanes deleted; build bodies 13.00 -> 2.00 and 8.33 -> 2.55 laser ev/bar, the grooves 2.25 / 2.50 -> 1.37; "
          "four REAL RESTS authored (sub_groove 2.00 bars, build1 1.13, build2 1.25, the tail's opening 4.00); the last two bars of each build keep every tick lane (the approach still accelerates). "
          "CONTRAST 2.92x -> 5.86x on the file (5.73x at v2.5) and 2.23x -> 2.88x on the wire; non-drop lit 78.2 -> 64.0 %. "
          "MOVERS per drop, alternating: r1 OFF, r2 silhouette 0.04 (scatter then PRISM), r3 OFF, r4 silhouette 0.04 (PRISM then scatter) - heads still moving in 99.5-100 % of every drop frame. The gobo half of the user's 'gobos/prisms' is an ENGINE gap, not a show one: g_scatter hard-codes gobo `open` and the _GOBO_RING walk is unreachable under exclusive authority, so the silhouettes are prism-only until that lands (P1-1). "
          "The FAN BOUNCE (G13) introduced: build1 bar 24 (fan_bounce_x4 on the plane) and drop1 bar 33 (fan_bounce x3 on the fill's wide fan) - 12 bytes, 1.0-1.09 B/frame on the wire; v2.5 carries it into r2, r3 and r4 as well. "
          "v2.3 (2026-08-21, ot_ylower - the user's room note on v2.2r: 'move the effects a bit lower down in the y range so it doesn't hit the ceiling as much'): "
              "on the re-calibrated CH14 band (8-32, 0 = down) the FLAT statements sit lower - ride carriers y 0.70 at the ride aperture 0.35 (the flat cap at that height, so every family chop inherits a safe size without a companion stab), "
              "builds / grooves / the exit y 0.60, the flat hero bars y 0.85 (aperture 0.41); every TALL shape and every slam bar stays at y 1.0 (cap 0.50; a tall shape lowered shrinks - the blooms are not shrunk). 28 statements moved, 697 cues byte-identical. "
              "v2.2r gate 7 (2026-08-21): every CH4/CH5 pattern switch holds a 16th (the bench's chop_min_note, 6 frames) - a chop's return and a statement's pattern change count as switches; "
              "chops that cannot hold a 16th fall back to an aperture stab / gate chop / x punch; a ride stab never releases onto a spinning or round-capped statement. "
              "v2.2r (2026-08-21, revise_ot_v22): wipes/un-crosses as one both-ramp (P0-1), round shapes at the flat cap 0.50 at the top of the band (P0-2), "
              "R upright (P1-1), the family as the carrier (P1-2), voids to the slam + the held exit (P1-3), the DROP 2 split (P1-4). "
              "v2.2 (2026-08-21): fitted to the user-measured fixture calibration - 12-step Y band, measured extent rule (L14 0), "
              "the verified wheel (pattern chops as a tick primitive, ellipse blooms, yflip cuts, seg16/seg32, 0.6 x travel, 3-frame gate floor). "
              "v2.1 revision of the from-scratch laser-forward rebuild (2026-08-20): the critic's P0/P1 list applied. "
              "authority exclusive, bed regime A at 0.25, lasers pinned 1.0. Four ranked drops (26 / 34 / 68 / 76), "
              "every impact a sequence with its own bar-1 word, >= 90 % of the kick/snare/wub onsets inside the drops "
              "answered by a laser parameter move within 1/32, a laser rest every 2 bars in the music's own gaps, "
              "a position statement every 2 bars, a colour event every 4, the bed dark through every void and ducked under every hero."),
    "profile": "dubstep_bass",
    "authority": "exclusive",
    "bed": {"regime": "A", "level": 0.25},
    "strobe_budget_s": 18.0,
    "laser_palettes": {
        "watts":   {"c1": "cyan",  "c2": "blue",   "bed_hue_deg": 225},
        "frost":   {"c1": "blue",  "c2": "cyan",   "bed_hue_deg": 200},
        "bloodmoon": {"c1": "red", "c2": "pink",   "bed_hue_deg": 20},
        "candy":   {"c1": "pink",  "c2": "red",    "bed_hue_deg": 18},
        "venom":   {"c1": "green", "c2": "pink",   "bed_hue_deg": 160},
        "inferno": {"c1": "red",   "c2": "yellow", "bed_hue_deg": 25},
    },
    "lanes_file": "inzo_overthinker_timeline.json",
    "_lane_map": ["section table -> {transcribed lane: the laser dimension it owns}. A lane may drive a second dimension",
                  "in alternation (the wub answers on size OR pattern, the snare on gate OR pattern OR x, per an uneven",
                  "cycle); the table names the dimension each lane OWNS, so no two lanes ever share one (L5)."],
    "lane_map": {
        "watts_intro": {"vocal": "size"},
        "sub_groove": {"wub": "size"},
        "build1_entry": {"kick": "size", "wub": "x"},
        "build1_fans": {"lead": "size", "wub": "x"},
        "build1_sheet": {"snare": "gate", "lead": "size", "wub": "x"},
        "build1_roll": {"snare": "pattern"},
        "drop1": {"wub": "size", "snare": "gate", "kick": "x"},
        "drop1b": {"wub": "size", "snare": "gate", "kick": "x"},
        "return": {"wub": "size"},
        "build2_entry": {"kick": "size", "wub": "x"},
        "build2_fans": {"lead": "size", "wub": "x"},
        "build2_pair": {"snare": "gate", "wub": "size", "lead": "x"},
        "drop2": {"wub": "size", "snare": "gate", "kick": "x"},
        "drop2b": {"wub": "size", "snare": "gate", "kick": "x"},
    },
    "grid": {
        "_": "Verbatim from the annex bpm block. 90.000 BPM constant, verified by 4 independent methods (phase slip 1.1 ms over 112 s).",
        "bpm": 90.0, "downbeat0_s": 0.0013, "beats_per_bar": 4, "constant": True,
    },
    "hard_lock": {
        "_": ["The annex's fingerprint_landmarks, verbatim (as shipped in v1.5 / gate5 READY).",
              "The 5.335 anchor is KEPT: without it the show arms at 26.667 and the intro line (5.334) and the speech bed never fire on a fresh play.",
              "precompute reports its live-publish skew at +52 ms (cap 40 ms; critic P2-7) - an engineering item: calibrate it (v1.2 per-anchor skew) rather than drop it.",
              "confirm_n 1: one strong confirm of an unambiguous anchor is the second independent verification."],
        "confirm_n": 1, "tol_ms": 60,
        "anchors": [
            {"t": 5.335, "feature_note": "pad/sub entry out of an a cappella opening: low band steps +71.8 dB in one frame - largest low-band step in the track by 50 dB"},
            {"t": 26.667, "feature_note": "sub-bass groove entry under continuing speech: bass stem +38.6 dB swell into the bar-10 line - the only groove onset under a voice"},
            {"t": 69.335, "feature_note": "first slam: drums 14.7 -> 40.9 dB and high band 17.5 -> 38.7 dB inside one 1.45 ms frame, after a 0.3 s starve"},
            {"t": 90.668, "feature_note": "DROP 1B's kick-driven slam: drums 20.3 -> 40.4 dB in one frame with the bass patch GONE (bass stem 31.2 -> 4.8 dB, low band holds 34.5) - the only slam whose sub is the kick alone"},
            {"t": 118.372, "feature_note": "speech re-entry with the rhythm section completely absent (drums -72.5 dB, bass -74.0 dB), vocal dominance -0.32 dB"},
            {"t": 138.295, "feature_note": "the interlude's last sustained word, 0.37 s before the +41.9 dB bass re-entry lands inside the signature's post-window - the only voice-to-bass handover in the track"},
            {"t": 159.997, "feature_note": "build 2's drum re-entry out of a drumless groove (drums +15.8 dB step over an established bass bed) - build 1's entry at 48.0 rises out of sub+speech instead"},
            {"t": 179.85, "feature_note": "the final spoken line OVER the build-2 climax (dominance -0.51 dB, drums at build level) - loud speech over a full riser occurs nowhere else"},
            {"t": 181.17, "feature_note": "the 0.32 s hard lowpass gate before DROP 2: high band pinned -29..-35 dB under a 29-35 dB broadband - nothing else in the track holds that split"},
            {"t": 202.728, "feature_note": "DROP 2B's dragged slam - 64 ms after its own bar line; the off-grid signature IS the fingerprint"},
            {"t": 227.95, "feature_note": "outro breakdown: the music falls away UNDER the already-speaking voice mid-bar (low band 32.1 -> 12.1 dB) - the only collapse under sustained speech"},
            {"t": 250.0, "feature_note": "deep in the lowpassed tail: 5-12 kHz at -60..-69 dB while the low band holds ~22 dB - the only passage with that spectral tilt"},
        ],
    },
    "sections": [
        {"name": "watts_intro", "kind": "speech", "from": B(0), "to": B(10), "note": "a cappella dark; one liquid cyan RING under the pad from 5.334, resting through the middle sentences"},
        {"name": "sub_groove", "kind": "groove", "from": B(10), "to": B(18), "note": "sub-bass groove under the speech - the ring turns blue and grows (the arrival is size + colour); it splits at bar 13"},
        {"name": "build1", "kind": "build", "from": B(18), "to": B(26), "note": "drums enter; cyan fans -> polygons tightening -> the blue line flickering on the snare roll -> white stabs; void on beats 3-4 of bar 25"},
        {"name": "drop1", "kind": "drop", "rank": 1, "from": B(26), "to": T(tb(34)), "note": "first slam - RED arrives; the full template, rank-1 vocabulary; shape family THE TEETH"},
        {"name": "drop1b", "kind": "drop", "rank": 2, "from": T(tb(34)), "to": B(43), "note": "kick-driven, bass-less; the ELLIPSE BLOOM crossed and held a whole bar, canon for 4 bars, pink/red split, the two-plane sheet + seg-16 gradient; family THE ANGLES"},
        {"name": "breakdown", "kind": "breakdown", "from": B(43), "to": B(52), "note": "everything drops away; Watts a cappella 118.4-138.3; the 128.001 arrival; the spiral from 135.45"},
        {"name": "return", "kind": "groove", "from": B(52), "to": B(60), "note": "bass and groove return under the voice"},
        {"name": "build2", "kind": "build", "from": B(60), "to": T(181.013), "note": "drums re-enter on a WIDE fan -> picture frame -> arches; the pair converges over 64-66 and collapses to a two_lines plane that contracts in the gated bar 67; the crux"},
        {"name": "void2", "kind": "void", "from": T(181.013), "to": B(68), "note": "the song's own 0.32 s lowpass gate - everything dark (the bucket ends on the bar line, 1 ms before the slam)"},
        {"name": "drop2", "kind": "drop", "rank": 3, "from": B(68), "to": T(tb(76)), "note": "the main drop - GREEN arrives; pre-hit flash, solo alternation, the propeller scissor at the extent cap, pink split, the wide-fan X; family STARS & BLADES"},
        {"name": "drop2b", "kind": "drop", "rank": 4, "from": T(tb(76)), "to": T(227.95), "note": "the dragged re-entry (202.728) on the ellipse bloom - red/yellow, canon for 8 bars, the seg-32 gradient callback, the reverse stairs, the four-stab exit; family THE CIRCLES"},
        {"name": "outro_speech", "kind": "speech", "from": T(227.95), "to": B(92), "note": "music falls away under the voice at 227.950 - lasers cut with it; a liquid clock for the last sentences"},
        {"name": "tail", "kind": "ambient", "from": B(92), "to": T(268.0), "note": "lowpassed tail and the final swell - the clock, ends dark"},
    ],
}

# ══════════════════════════════════════════════════════════════════════
# BAR 0 - THE PINS (never change)
# ══════════════════════════════════════════════════════════════════════
cue(B(0), "laser pin: arm", "lasers", "arm", {"on": True})
cue(B(0), "laser pin: dim 1.0 - a GATE, not a level (L3); never lower anywhere", "lasers", "dim", {"level": 1.0})
cue(B(0), "laser pin: the authored cue owns the beams for the whole show", "lasers", "cue", {"name": "authored"})
dim_state(B(0), "movers", 0.25, "bed: movers to %d %% (the user's decision; ceiling/triangle stay at 25 %%) - never higher" % int(round(MOVER_BED * 100)))
dim_state(B(0), "ceiling", 0.25, "bed: ceiling to 25 % HARD - only strobe-class accents exempt")
dim_state(B(0), "triangle", 0.25, "bed: triangle to 25 % HARD")
cue(B(0), "floor: the look holds under exclusive authority; deep is the quietest", "look", "look", {"name": "deep"})
cue(B(0), "bed hue for the Watts cyan: voltage (blue, 45 deg off the cyan)", "look", "palette", {"name": "voltage"})

# ══════════════════════════════════════════════════════════════════════
# S0  WATTS INTRO  bars 0-10  (speech)   P1-9 / P2-1
# ══════════════════════════════════════════════════════════════════════
PAUSES_INTRO = (9.15, 12.16, 14.02, 17.52, 21.33)
# v2.5 (revise_ot_v3) P0-1 / P0-2 / P1-2, all ONE edit and, crucially, ONE
# EXTRA EVENT. v2.4's intro was FOUR distinct wire states in 26.7 s - the
# ring lit, the same bytes dark, the same bytes lit again, the drop into
# sub_groove - 99 % of its lit time frozen, over 11 lead notes, with L and
# R one byte apart on every frame.
#
# THE BUDGET, because it decides the whole shape of this pass: L4's
# per-section table caps a `speech` / `intro` / `ambient` section at 0.50
# LASER EVENTS PER BAR (`breakdown` at 1.00) - half of L17's calm cap and
# a quarter of the direction's "<= 1 in speech/ambient". watts_intro is 10
# bars, so it may carry FIVE laser events in total, and two of those are
# the bar-0 arm and dim pins. The calm therefore cannot be fixed by adding
# events; it has to be fixed by making the events already there MOVE. So:
#   * ONE size excursion whose envelope is 20.4 SECONDS long - attack
#     across the whole first lit window, hold through the 9.2 s rest,
#     release across the whole second one. One counted event, 817 frames
#     of CH8 travelling, a byte every ~10 frames. The ring is biggest as
#     it goes dark and smaller when it returns: the rest breathes too.
#   * the TUNNEL for free - the pair MIRRORED, so L sits at 0.35 and R at
#     0.65 in room space (38 bytes of CH13 apart) instead of both heads
#     drawing the same picture at centre. A symmetry costs no event (P1-2).
#   * the SEG-16 GRADIENT for free - a colour bank and a CH3 flow are
#     STATE keys, so the gradient the direction names for the quiet rides
#     the statement that was going to be authored anyway (P0-2). v2.4 had
#     every segment frame of the show inside a drop.
state(T(5.334), "ATMOSPHERE (the base statement): the a cappella is dark; the pad + sub enter (5.334) and TWO thin RINGS (the user's ellipse, geo 0) breathe in under the voice - MIRRORED, so L draws at 0.35 and R at 0.65 in room space (P1-2: v2.4 put the same picture on both heads at dead centre on 100 % of this section's frames) - wearing the SEG-16 GRADIENT (CH2 186, the bench-verified bank) under a slow forward flow (P0-2: the direction asks for gradients OUTSIDE the drops and v2.4 had every segment frame of the show inside one), at the top of the band under the flat cap 0.50",
      unit="both", lit=True, pattern="ellipse", color="seg16", size=0.36, x=0.35, y=Y_TOP, angle=0.0,
      wave=0.10, flow=0.05, symmetry="mirror", palette="watts")
lstep(T(5.900), "CALM MOTION (P0-1), the whole intro in ONE event: the rings swell 0.36 -> 0.50 (the flat cap) across the entire first lit window (250 frames, a byte of CH8 every ~10 frames), HOLD at the cap through the 9.2 s rest, and fall back to 0.36 across the whole second one. 20.4 s of moving bytes for one counted event - which is all L4's 0.50 laser/bar speech cap leaves after the bar-0 pins and the rest. v2.4 held four wire states here for 26.7 s",
      "size", 0.50, 20425.0, env=[250, 367, 200])
lstep(T(12.16), "the rings REST through the middle sentences (12.16 -> 21.33, both real pauses): lasers dark > 50 % of the speech; they breathe back in at 21.33, smaller than they left (the swell holds through the dark and releases into the second window)", "lit", 0, round((21.33 - 12.16) * 1000.0, 1))
cue(B(0), "bed: movers silhouette behind the booth (pose sky) while Watts speaks", "movers", "pose", {"name": "sky"})
cue(B(0), "bed: movers ambient wash under the pose", "movers", "program", {"name": "ambient_wash"})
cue(B(0), "bed: ceiling breathes", "ceiling", "program", {"name": "breathe"})
pattern(B(0), "bed: movers breathe 0.06-0.14 under the a cappella (a silhouette, not a look)",
        "movers", 2, 1, {"dim": {"base": 0.06, "hit": 0.14, "steps": bars_str("3---------------", "x---------------")}})
cue(B(2), "bed: pad + sub enter (5.334, +71.8 dB) - the movers open to the bed level once", "movers", "step",
    {"dim": "dim", "value": 0.25, "dur_ms": 600})
pattern(B(2), "bed: movers swell per 2 bars under the pad, echoing the sub on the bar line",
        "movers", 2, 4, {"dim": {"base": 0.08, "hit": 0.22, "steps": bars_str("x-------6-------", "8-------4-------")}},
        vary={"cycle": ["A", "B", "A", "B"], "B": {"lanes": {"dim": {"steps": bars_str("9-------5-------", "7-------x-------")}}}})
for k, tp in enumerate(PAUSES_INTRO):
    cue(T(tp - 0.05), "bed: the ceiling swells on the sentence pause at %.2f (the voice's real cadence, not a clock)" % tp,
        "ceiling", "step", {"dim": "dim", "value": 0.22, "dur_ms": 600})
onset_lane(B(2), "bed: the triangle flickers on one syllable in five (vocal lane)",
           "triangle", 8, "vocal", {"dim": {"base": 0.06, "hit": 0.20, "steps": "x...."}})
pattern(B(2), "bed: triangle pulses the sub on the bar line, every other bar",
        "triangle", 2, 4, {"dim": {"base": 0.05, "hit": 0.25, "steps": bars_str("x...............", "................")}})
for b in range(0, 10):
    plan(b, section="watts_intro",
         statement={0: "DARK (a cappella)", 2: "5.334: TWO SEG-16 GRADIENT RINGS (ellipse, geo 0) MIRRORED to L 0.35 / R 0.65 - a tunnel - size 0.36 (the pad/sub entry)", 4: "dark from 12.16 (the pause)", 8: "21.33: the rings breathe back in, smaller (the pause)"}.get(b, "rings held, breathing" if b in (3,) else "dark" if 4 <= b < 8 else "rings held, breathing"),
         ticks=("ONE 20.4 s size envelope (v2.5 P0-1): CH8 rises 0.36 -> 0.50 across the whole first lit window, holds through the 9.2 s rest, falls across the second - a byte every ~10 frames, one counted event" if b in (2, 3, 8, 9) else "-"),
         gestures={4: "rest from 12.16", 8: "re-entry at 21.33"}.get(b, "-"),
         bed="movers sky silhouette, 0.06-0.22 swells; ceiling swells on the 5 sentence pauses (9.15, 12.16, 14.02, 17.52, 21.33); triangle syllable flickers (1/5) + bar-line pulse",
         why="Speech, v2.5 CALM IS NOT FROZEN (critic_ot_v3 P0-1/P0-2/P1-2): v2.4 carried FOUR wire states here in 26.7 s and 99 % of its lit time held not one authored byte. L4 caps a speech section at 0.50 laser ev/bar - five events over ten bars, two of them the bar-0 pins - so the calm is fixed by making the events MOVE, not by adding any: one 20.4-second size envelope, the pair MIRRORED into a tunnel (free: a symmetry costs no event) and the SEG-16 gradient on the statement (free: a colour bank and a CH3 flow are state keys). Longest lit hold 11.5 s -> 0.35 s; L/R one byte apart on 100 % of frames -> 1 %")


# ══════════════════════════════════════════════════════════════════════
# S1  SUB GROOVE  bars 10-18  (groove)  palette frost (c1 blue, c2 cyan) - COOL
# ══════════════════════════════════════════════════════════════════════
cue(B(10), "bed hue for the blue line: ocean (teal, analogous)", "look", "palette", {"name": "ocean"})
state(B(10), "ARRIVAL by colour + size + CONVERGENCE: the two speech rings land on centre (the tunnel's ramp ends here, so x 0.50 unison is the ramp's own value - no jump) and turn BLUE as the sub-bass groove enters (26.667); the gradient stops with the speech and the fixed colour returns",
      unit="both", lit=True, pattern="ellipse", color="c1", size=0.22, x=0.50, y=Y_TOP, wave=0.10, flow=0.0, symmetry="unison", palette="frost")
# v2.4 DYNAMIC RANGE: the groove was 18 laser events (2.25/bar) of which 12
# were a six-bar wub->size tick lane - a bass follower playing every phrase.
# The direction asks for ONE sustained statement moving SLOWLY and a REAL
# rest, so the tick lane is gone and the ring now BREATHES over bars instead
# of notes (CH8 is the one continuous channel; the ladder forbids the same
# breath on Y) with two bars of total darkness in the middle of the phrase.
pattern(B(10), "write-on substitute (CH16 draw is still refused): the ring grows over two beats (v2.4: two steps, not four - the arrival is a swell, not a ladder)",
        "lasers", 1, 1, {"size": {"unit": "both", "base": 0.22, "hit": 0.42, "env": [0, 6, 12], "steps": "3---x-.........."}})
state(B(10, 8), "the ring has grown: statement size 0.42 holds what the write-on drew", unit="both", size=0.42)
pattern(B(11), "v2.4 CALM: the ring BREATHES over two bars - 0.42 -> 0.50 (the flat cap of a round shape) and back, one step per bar, not one per bass note",
        "lasers", 2, 1, {"size": {"unit": "both", "base": 0.42, "hit": 0.50, "env": [0, 12, 24], "steps": bars_str("x---------------", "................")}})
lstep(B(13, 0), "v2.4 THE REST: the room goes DARK for TWO BARS under the middle of the monologue (the direction licenses a 2+ bar rest as a section choice) - the groove keeps playing and the lasers say nothing",
      "lit", 0, round(2.0 * BAR * 1000.0, 1))
state(B(14, 8), "statement (inside the rest): cyan for the back half of the phrase", unit="both", color="c2")
gesture(B(15, 8), "gesture: SPLIT - the one ring divides: L slides to 0.95, R to 0.05 in a beat (0.45 span; the measured cap is 0.6/beat) and the dark beat hides the snap back. `split` is the per-unit macro and is legal ONLY under unison (P0-1)", "split", beats=1.0, span=0.45)
lstep(B(15, 12), "dark beat: one laser-dark beat per phrase (hides the split's snap back)", "lit", 0, 667)
state(B(16), "statement: blue, the ring thicker (size 0.48)", unit="both", size=0.48, color="c1")
gesture(B(16, 4), "gesture: cyan stab (4 frames) on the 'and' the sub leans on - the one colour event of the groove", "color_snap", color="c2", frames=4)
pattern(B(16, 8), "v2.4 CALM: the last breath before the build - 0.48 -> 0.50 and back over a bar and a half",
        "lasers", 1, 1, {"size": {"unit": "both", "base": 0.48, "hit": 0.50, "env": [0, 8, 16], "steps": "x-------6-------"}})
lstep(B(17, 12), "dark beat + the hiding window for the bar-18 pattern change (ring -> fans, a cross-class change)", "lit", 0, 680)
cue(B(10), "bed: movers hand the aim back to the program - they keep moving", "movers", "pose", {"name": "auto"})
cue(B(10), "bed: movers lazy ballyhoo - slow, majestic, never a static bed", "movers", "program", {"name": "lazy_ballyhoo"})
cue(B(10), "bed: ceiling row tide under the line", "ceiling", "program", {"name": "row_tide"})
pattern(B(10), "bed: movers dip-chase on the off-beat 8ths (0.25 -> 0.08 and back) - the rhythm the lasers are NOT playing",
        "movers", 2, 4, {"dim": {"base": 0.25, "hit": 0.08, "steps": bars_str("..x_......6_....", "......x_......6_")}},
        vary={"cycle": ["A", "A", "B", "A"], "B": {"lanes": {"dim": {"steps": bars_str("..6_......x_....", "......6_......x_")}}}})
pattern(B(10), "bed: ceiling breathes on 1 and 3 (a beat each, then back)",
        "ceiling", 2, 4, {"dim": {"base": 0.06, "hit": 0.25, "steps": bars_str("x---_...5---_...", "7---_...x---_...")}})
pattern(B(10), "bed: triangle = the sub pulse, one per bar (two beats, then back)",
        "triangle", 4, 2, {"dim": {"base": 0.05, "hit": 0.25, "steps": bars_str("x-------_.......", "6-------_.......", "8-------_.......", "5-------_.......")}})
for b in range(10, 18):
    plan(b, section="sub_groove",
         statement={10: "the two speech rings CONVERGE on centre (unison x 0.50) and turn BLUE (frost); the gradient stops with the monologue; grows over 2 beats", 13: "DARK", 14: "cyan (set inside the rest)", 15: "the ring returns", 16: "blue, size 0.48"}.get(b, "blue ring held" if b not in (13, 14) else "DARK"),
         ticks="-" if b in (13, 14) else ("size breath over BARS (v2.4: the six-bar wub->size follower is gone)" if b in (11, 12, 16, 17) else "size write-on ladder"),
         gestures={13: "THE REST: room dark for TWO BARS (5333 ms)", 15: "SPLIT: the ring divides, L/R slide to the walls (0.45 span, b16 8) + dark beat (b16 12)", 16: "cyan stab (b16 4)"}.get(b, "-"),
         bed="movers lazy_ballyhoo + off-beat 8th dip chase; ceiling row_tide breathing 1/3; triangle sub pulse",
         why="Groove, v2.4 DYNAMIC RANGE: 1.37 laser ev/bar (was 2.25, and 12 of the 18 events were one six-bar bass follower). ONE sustained statement, a size breath over BARS not notes, and a TWO-BAR hole in the middle of the monologue - the direction's 'a laser rest of 2+ bars is a legitimate section choice'. COOL hues so the drop's red reads as the arrival of colour")


# ══════════════════════════════════════════════════════════════════════
# S2  BUILD 1  bars 18-26  (build)   architectural: width -> depth, cool -> white
# ══════════════════════════════════════════════════════════════════════
state(B(17, 14), "statement: FAN PAIR, mirror, CYAN - the drums enter at bar 18 (pattern change inside the dark beat)",
      unit="both", lit=True, pattern="fan", color="c2", size=0.55, x=0.25, y=Y_FLAT, wave=0.0, symmetry="mirror")
# P1-1: under MIRROR the engine hands R the complement angle (1 - a -> CH10 127 = 180 deg), which is invisible on a
# fan or a line and turns a triangle / pentagon / arch / V / star UPSIDE-DOWN on the right unit. The unison path
# (the ring, the spiral) gives R CH10 0. One unit-addressed angle statement on R makes every asymmetric shape in the
# show draw at CH10 0 on BOTH heads (a unit-addressed state opts the dimension out of the pair rule), so L and R
# are consistent with each other and with the heart/spiral: if the 30-second `arch` check on the rig shows R
# hung inverted, the fix is one byte in one place (the engine's unison complement), not a mix. No later `both`
# statement writes `angle`, so the opt-out holds for the whole show (the only rotation is the scissor's spin).
state(T(tb(17, 14) + 0.001), "P1-1: the RIGHT unit draws every asymmetric shape UPRIGHT - explicit room angle 0 on R (CH10 0; mirror's complement would be 127 = 180 deg); inside the dark beat",
      unit="R", angle=0.0)
# v2.4 DYNAMIC RANGE - THE BUILD BODY. The build was 78 laser events over its
# first six bars (13.00 ev/bar against its own drop's 9.75): six onset lanes
# running at once, so the room heard the DROP's density four bars early and the
# slam had nothing left to add. The body now runs ONE statement chain (fans ->
# dashed fans -> octagon -> pentagon -> square -> triangle -> the plane:
# statements cost no events, which is exactly why the direction calls for
# them), ONE breath per two bars on CH8, one gesture per two bars, and a
# 1.13-BAR HOLE where the snare roll used to shimmer. The APPROACH (bars 24-25,
# exempt by TIMECODE_BUILD_APPROACH_BARS) keeps every tick lane it had and
# gains the fan bounce - the acceleration is now the last two bars only.
# P0-2 stands: the polygons of bars 20-21 are ROUND shapes at the flat cap 0.50
# at the top of the band and the kick pumps them DOWN; the fans and the plane
# are flat and take the full stabs.
size_stab(T(on("kick", 18, 0)), "the DRUM ENTRY (48.03): ONE aperture stab on the first kick of the roll - the whole roll used to be seven", 0.90, 200, [0, 2, 5], onsets="kick")
pattern(B(18), "v2.4 CALM: the fan pair BREATHES over two bars - 0.55 -> 0.80 on the 2 of bar 18 (clear of the entry stab's release: L5 gives one dimension one excursion at a time), back on bar 19 beat 3 (size over BARS, not notes; CH8 is the one continuous channel and the y ladder forbids the same breath on CH14)",
        "lasers", 2, 1, {"size": {"unit": "both", "base": 0.55, "hit": 0.80, "env": [0, 8, 20], "steps": bars_str("....x-----------", "........6-------")}})
onset_lane(B(20), "v2.4 CALM: the LEAD pumps the POLYGONS down from the flat cap 0.50 - ONE note in four (a round shape hangs below its centre, so the stab goes down: the scissor's idiom). There is no kick anywhere in bars 20-23; the old kick lanes there fired on nothing",
           "lasers", 2.0, "lead", {"size": {"unit": "both", "base": 0.50, "hit": 0.30, "env": [0, 3, 8], "steps": "x..."}})
state(B(19), "statement: the fans become DASHED-LINE FANS (edge 40 - the same beam-fan family, a same-class swap in the light: the bench-verified chop) - the geometry starts to tighten", unit="both", pattern="dashed_line_fan")
yflip_cut(B(19, 8), "gesture: YFLIP CUT - the dashed fans flip for a beat on beat 3 (CH12, verified clean; x belongs to the bass here, Y does not read)", 1, 667)
state(B(20), "statement: BLUE (desaturating toward the white of bar 25); the fans close into OCTAGONS (geo 76) at the flat cap 0.50, at the TOP of the band (a tall shape; the fans sat at y 0.60) - polygons tightening toward the line", unit="both", color="c1", pattern="octagon", size=0.50, y=Y_TOP)
state(B(20, 8), "statement: PENTAGON (geo 72) - five sides", unit="both", pattern="pentagon")
state(B(21), "statement: SQUARE (geo 60) - four sides (no rotation anywhere in the build: every polygon is flat-angled and capped at 0.50 at the top of the band)", unit="both", pattern="square")
wipe(B(21, 4), "gesture: WIPE - the pair travels THROUGH each other at the measured 0.6 span on beat 2 (the bass is silent there): one both-ramp, L to house right, R to house left", beats=1.0, span=0.6)
state(B(21, 8), "statement: TRIANGLE (geo 56) - three sides, the last polygon before the line", unit="both", pattern="triangle")
# v2.4 THE REST: the polygons collapse into DARKNESS and the snare roll starts
# with nothing over it. 1.13 bars of room-dark (over L17's 1-bar floor, and the
# direction's "a laser rest of 2+ bars is a legitimate section choice" read at
# the build's scale), which is also the >= 1 beat hiding window the CROSS-class
# polygon -> line change has always needed. One event where fourteen were.
lstep(B(21, 14), "v2.4 THE REST: the beams go OUT on the last polygon and stay out for 1.13 BARS - the snare roll builds over an empty room, and the cross-class polygon -> line change hides inside it",
      "lit", 0, round((tb(23) - tb(21, 14)) * 1000.0, 1))
state(B(22, 14), "statement (inside the rest): the SHEET (line, unison, BLUE) at y 0.60 (flat: down from the polygons' top) - ONE plane, arriving out of the dark on the bar line",
      unit="both", lit=True, pattern="line", color="c1", size=0.52, x=0.5, y=Y_FLAT, symmetry="unison")
# bar 23 is the plane ALONE: a slow contraction over the bar (0.52 -> 0.30, two
# steps) and the two loudest cracks of the roll as alternating gate chops. The
# accelerating flicker lane now starts at bar 24 - the approach.
pattern(B(23), "v2.4 CALM: the plane CONTRACTS over the whole bar - 0.52 on the bar line, 0.30 from beat 3 (the shrink the room used to get per eighth)",
        "lasers", 1, 1, {"size": {"unit": "both", "base": 0.30, "hit": 0.52, "env": [0, 6, 12], "steps": "x-------7-------"}})
_sn23 = [t for t, _ in onsets("snare", tb(23), tb(23, 15.0))]
for _i, _t in enumerate(([_sn23[0], _sn23[-1]] if len(_sn23) >= 2 else _sn23)):
    chop(T(_t), "bar 23: the roll's %s crack chops the gate on %s alone (two events for a bar that used to carry 28)"
         % ("first" if _i == 0 else "last", "L" if _i == 0 else "R"),
         unit=("L" if _i == 0 else "R"), onsets="snare")
state(B(23), "statement: colour desaturates one step (cyan) on the way to the white stabs", unit="both", color="c2")
# -- THE APPROACH: bars 24-25 only (TIMECODE_BUILD_APPROACH_BARS = 2) -------
# P0-5 / v2.2: the roll is answered on the SNARE ROLL's own onsets (it accelerates with the music) - as a SHAPE flicker,
# not a descent: 25 steps of CH14 make y 0.80 -> 0.35 a 5-byte move nobody sees; line <-> dashed_line is the verified chop
_sn = [t for t, _ in onsets("snare", tb(24), tb(25, 8))]
_ld = [t for t, _ in onsets("lead", tb(24), tb(25, 4.0))]
onset_lane(B(24), "APPROACH: the sheet FLICKERS ON THE SNARE ROLL - line <-> dashed_line (geo 12 <-> 216, both the line class) through bar 25 beat 2 (%d cracks; the roll accelerates, so does the flicker; every hold a 16th)" % len(_sn),
           "lasers", 1.45, "snare", {"pattern": {"unit": "both", "tokens": {"a": "dashed_line", "b": "line"}, "steps": "ab..a.b..ab."}})  # the 12-step cycle is chosen for its GAP HISTOGRAM: 10 chops at 1/16, 1/8, 3/16 and 5/16 apart = 33 % modal over 4 distinct values, where the old 6-step shuttle read 54 % over 3 (L7b)
# the ladder fires on FIVE of the approach's lead notes, not all of them.
# The lead in bars 24-25 alternates an eighth and a quarter and nothing else,
# so a lane on every note carries two gap values and a 50 % modal share
# against the lead's own 27 % across the build - unsatisfiable at any step
# string (the search is in logs/gate/recho_ot_report.md). Under
# TIMECODE_LAW_GAP_LANE_MIN a five-instant ladder is not a rhythm at all: it
# is priced with the hand-authored grid, which is what it is.
onset_lane(B(24), "APPROACH: the aperture shrinks 0.52 -> 0.30 as a four-rung LADDER on five of the lead's notes (not a follower on all of them)",
           "lasers", 1.2, "lead", {"size": {"unit": "both", "base": 0.30, "hit": 0.52, "env": [0, 3, 6], "steps": "x7.9"}})
onset_lane(B(24), "APPROACH: the snare roll chops the gate (2 cracks in 3), alternating heads - bar 24 only, so no chop lands inside bar 25's two 0.5 s bursts (L11's lost-chop row)",
           "lasers", 0.9, "snare", {"gate": {"unit": "alt", "ms": 50, "steps": "x.x"}})
onset_lane(B(24), "APPROACH: the bass shifts the sheet sideways (wub -> x, 0.16)",
           "lasers", 1.5, "wub", {"x": {"unit": "both", "range": [0.42, 0.58], "steps": "f.0."}})
# THE FAN BOUNCE, situation 2 of 2 (user, 2026-08-22: "try experimenting with
# bouncing fans up and down quickly for pulsations/beats for edm"). The plane is
# FLAT (`line`, angle 0, no spin) at y 0.60, so extent_apply returns it
# untouched and CH8 holds still while CH14 travels: 0.60 -> 0.10 is
# 0.50 x 24 = 12 BYTES of the 24-byte band, recovered over an eighth in 5 steps
# = 1.13 bytes/frame, inside the measured ladder's smooth rung (1.0-2.0) and
# half the band per beat. Four beats of pulsation on the last full bar of the
# build - the approach's acceleration made VERTICAL.
gesture(B(24, 0), "APPROACH bar 24: FAN BOUNCE x4 - the plane snaps DOWN to y 0.10 on every beat and climbs back to 0.60 over an eighth (12 bytes at 1.13 B/frame, the measured smooth rung); the pulsation a size stab cannot draw",
        "fan_bounce_x4", to=0.10, beats=0.5, steps=5)
burst(B(25, 0), "bar -1: 16th burst 1 (6 Hz, 0.5 s) on the snare run - it STROBES", hz=6.0, ms=500)
lstep(B(25, 0), "bar -1: white stab (4 frames) under burst 1", "color", "white", 100)
size_stab(B(25, 2), "bar -1: the last aperture step down", 0.38)
burst(B(25, 4), "bar -1: 16th burst 2 (6 Hz, 0.5 s)", hz=6.0, ms=500)
lstep(B(25, 4), "bar -1: white stab (4 frames) under burst 2", "color", "white", 100)
size_stab(B(25, 5), "bar -1: aperture to 0.30 - the room is as small as it gets", 0.30, 150, [0, 1, 4])
T1 = tb(26)
V1 = tb(25, 8)
lstep(T(V1), "THE VOID: lasers out for beats 3-4, ending AT the impact (the white hit's own lit 1.0 re-lights; a 10 ms early end leaked one lit frame of the scene before the white under the 75 ms lead)", "lit", 0, round((T1 - V1) * 1000, 1))
void_bed(V1, T1, "drop1")
cue(B(18), "bed: movers crossover - the pair of beams trade sides under the fans", "movers", "program", {"name": "crossover"})
cue(B(18), "bed: ceiling charge (the riser)", "ceiling", "program", {"name": "charge"})
cue(B(18), "bed hue voltage under the cyan/blue build", "look", "palette", {"name": "voltage"})
pattern(B(18), "bed: movers dip ONE off-beat 8th per two bars (v2.4: the bed goes calm with the beams - L2 wants the lasers to be the majority voice of a build, and a body that rests cannot be under a bed that does not)",
        "movers", 4, 1, {"dim": {"base": 0.25, "hit": 0.08, "steps": bars_str("..x_............", "................", "......6_........", "................")}})
pattern(B(22), "bed: movers freeze pose (focus) over bars 22-25 - one fast voice: the lasers (released at the slam)",
        "movers", 1, 1, {"pose": {"tokens": {"f": "focus"}, "steps": "f..............."}})
pattern(B(22), "bed: movers dim steps down 0.25 -> 0.10 as the sheet descends (the approach subtracts)",
        "movers", 4, 1, {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x-------8-------", "6-------5-------", "4-------2-------", "1---------------")}})
pattern(B(18), "bed: ceiling rhythm echo on 1 (a beat, then back), thinning - once every two bars now", "ceiling", 4, 1,
        {"dim": {"base": 0.06, "hit": 0.25, "steps": bars_str("x---_...........", "................", "8-------_.......", "................")}})
pattern(B(22), "bed: ceiling steps 0.25 -> 0.10 over the last 4 bars, holds 0.10 for the void",
        "ceiling", 4, 1, {"dim": {"base": 0.10, "hit": 0.25, "steps": bars_str("x---------------", "7---------------", "4---------------", "1---------------")}})
pattern(B(18), "bed: triangle sub-follow decays with the starved low band (levels; the first hit returns) - one ladder over the whole build, not two", "triangle", 8, 1,
        {"dim": {"base": 0.04, "hit": 0.25, "steps": bars_str("x-------_.......", "................", "8---------------", "................", "6---------------", "................", "4---------------", "................")}})
for b in range(18, 26):
    plan(b, section="build1",
         statement={18: "FAN PAIR mirror CYAN, x 0.25, y 0.60 (drums enter); R's angle pinned upright (P1-1)", 19: "DASHED-LINE FANS (edge 40)", 20: "BLUE; OCTAGON -> PENTAGON (beat 3) at the flat cap 0.50 at the TOP of the band (tall), kicks pump DOWN", 21: "SQUARE -> TRIANGLE (beat 3): polygons tightening, all at 0.50 at the top",
                    22: "SHEET (line, unison, blue) at y 0.60 flickering line <-> dashed_line ON THE SNARE ROLL", 23: "cyan sheet, flickering, compressing",
                    24: "the roll accelerates, the flicker with it; size -> 0.30", 25: "bar -1: 2 x 0.5 s bursts + white stabs, then VOID beats 3-4 (bed dark as state)"}.get(b, "held"),
         ticks=("ONE kick stab on the drum entry (48.028) + a two-bar size BREATH" if b == 18 else "the breath's return (bar 19 beat 3)" if b == 19 else "the LEAD pumps the polygons down, one note in four" if b < 22 else "-" if b == 22 else
                "the plane contracts over the bar (2 steps) + 2 gate chops on the roll's loudest cracks" if b == 23 else
                "APPROACH: snare roll -> shape flicker (12-step cycle) + alt gate chops; lead -> a four-rung size ladder; wub -> x shifts" if b == 24 else "APPROACH: hand-authored - white stabs, aperture steps, the void"),
         gestures={19: "YFLIP CUT (b16 8)", 21: "WIPE through each other (0.6 span, b16 4); THE REST begins at b16 14", 22: "THE REST: room dark the whole bar (the sheet statement is built inside it)", 24: "FAN BOUNCE x4 - the plane snaps to y 0.10 on every beat and climbs back to 0.60 over an eighth", 25: "strobe bursts x2 (0.5 s), white stabs x2, VOID"}.get(b, "-"),
         bed=("movers crossover + 8th dip chase; ceiling charge; triangle sub decay" if b < 22 else
              "movers FROZEN on focus, dims 0.25 -> 0.10; ceiling 0.25 -> 0.10; triangle decays; void = all three dark (state) + blackout"),
         why="Build, v2.4 DYNAMIC RANGE - the body runs 2.00 laser ev/bar (it was 13.00, against this drop's own 9.75: the build WAS the drop). Six onset lanes became one kick stab, one two-bar breath, one sparse lead lane, two gestures and a 1.13-BAR HOLE at bars 21.87-23 where the snare roll now builds over an empty room; the last two bars (the APPROACH, exempt by TIMECODE_BUILD_APPROACH_BARS) keep every tick lane they had and gain the FAN BOUNCE. Architectural GEOMETRY from the verified wheel - fans -> dashed fans -> octagon -> pentagon -> square -> triangle -> the single line (polygons tightening, every swap same-class in the light, the cross-class one in the dark beat; the polygons are round shapes, so they sit at the top of the band at the flat cap 0.50 and the kicks pump them DOWN), cool hues desaturating to white; the roll is answered as a shape flicker on its own accelerating onsets (12 steps of Y could not carry the old descent); the void is the contrast the slam is made of")


# ══════════════════════════════════════════════════════════════════════
# DROP 1  bars 26-34  rank 1   palette bloodmoon (c1 red, c2 pink) - the ARRIVAL of heat
# ══════════════════════════════════════════════════════════════════════
# ── P2-2 (critic_ot_v3): THE L15 LADDER HAS 2.3 % OF HEADROOM. READ THIS
# BEFORE ADDING ANY COUNTED EVENT TO A DROP. ─────────────────────────────
# L15 scores S = 1.0*bar-1 events + 2.0*distinct primitives + 1.0*peak ev/bar
# + 3.0*RESERVED WORDS (every `source == "gesture"` event) + 0.5*colour events,
# and demands S(r+1) >= 1.15 * S(r). At v2.5 the ladder reads
#   r1 128.5 -> r2 156.0 -> r3 183.5 -> r4 224.0
# and the binding rung is r3 over r2: 156.0 * 1.15 = 179.4 against 183.5, i.e.
# 2.3 %. ONE more gesture in drop1b (+3.0 reserved, and +2.0 if its (dim,value)
# is new) fails the show. That is why r2 carries ONE fan bounce and not two,
# and why r3's two are placed on the snares at bar 74 slots 11.12 and 13.75 -
# the only pair in that bar that the ride already answered, so drop2 stays at
# 95 events under L4's 12.00/bar cap (96 fails). drop2b sits at 113 of 113.7.
# The four drops have, in laser events per bar: 10.75 / 11.67 / 11.88 / 11.92
# against a cap of 12.00. There is room in drop1 and almost nowhere else.
SZ1 = [0.74, 0.80, 0.86, 0.92, 0.97]
# P0-2: on a ROUND carrier (saw wheel, ellipse, star, segmented circle - all at the flat cap 0.50, top of the
# band) the bass stabs go DOWN from the cap, the scissor's idiom; louder note = deeper contraction
SZ_DN5 = [0.42, 0.38, 0.34, 0.30, 0.26]
SZ_DN8 = [0.44, 0.42, 0.40, 0.38, 0.36, 0.33, 0.30, 0.27]
SZ_DN9 = [0.45, 0.43, 0.41, 0.39, 0.37, 0.35, 0.32, 0.29, 0.26]
# r1 shape family - THE TEETH: the two jagged circles alternate on the bass, the triangle snaps on the crack;
# when the SAW WHEEL is the carrier (bars 28-29, 30.5-31; P1-2) the fan is the accent it chops back to
SH1 = {"wub": ["saw_wheel", "spiky_circle"], "snare": "triangle_with_vertices"}
SH1_SAW = {"wub": ["spiky_circle", "fan"], "snare": "triangle_with_vertices"}
state(T(T1 - B16), "DROP 1 scene, built BEHIND the void: CROSSED fan pair (x 0.25 -> L 0.75 / R 0.25, a real X), pink, size 0.62 (the CH4/CH5 change hides here)",
      unit="both", lit=True, pattern="fan", color="c2", size=0.62, x=0.25, y=Y_TOP, wave=0.0, flow=0.0,
      symmetry="crossed", palette="bloodmoon")
gesture(B(26, 0), "IMPACT DROP 1 (69.333): WHITE crossed hit, 4 LIT frames, size 1.0 (L/R x 95/32 on the wire)", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T1 + 0.100), "+100 ms: COLOUR SNAP - RED arrives (the approach was cyan/blue/white; the slam is an accent, the red is the colour); the statement leaves CROSSED for MIRROR x 0.75 (byte-identical to the X: L 0.75 / R 0.25) so the un-cross can ramp under mirror; the fan settles to the ride aperture 0.50 (the bass pumps it to 0.97; a chop to a round shape inherits a size under the flat cap)", unit="both", color="c1", symmetry="mirror", x=0.75, size=0.50)
uncross(T(T1 + 0.270), "r1: the cross is NOT held - UN-CROSS from +270 ms over 0.67 beat (0.40 span = 0.6 span/beat): L 0.75 -> 0.35 while R 0.25 -> 0.65, the X opens into a pair (P0-1: one both-ramp under MIRROR)", beats=0.67, span=0.40,
        land_label="the un-cross lands: MIRROR x 0.35 (matches the ramp's end, no jump)")
gesture(T(on("kick", 26, 5.15)), "beat 2 (the kick at slot 5.15): STAIRS - the pair walks in 0.06 -> 0.46 (51 bytes, mirror converge-scan) over 1.5 beats", "stairs", beats=1.5, steps=8, **{"from": 0.06, "to": 0.46})
burst(T(on("snare", 26, 8)), "beat 3 - THE SNARE: 8 Hz gate stab for 375 ms (3 cycles) on the held fans")
yflip_cut(T(on("kick", 26, 12)), "beat 4 word (T6): YFLIP CUT - the fans flip on the kick and hold the flip to the black stab (CH12, bench-verified clean; v2.1's x-jump substitute is gone)", 1, 300, onsets="kick")
black(T(on("snare", 26, 14)), "and-of-4: BLACK STAB, 3 frames (the measured gate floor), on the snare")
pchop(T(on("wub", 26, 10.1)), "bar 1 (r1): the first SHAPE CHOP of the show - fan -> SAW WHEEL (geo 28) on the wub at slot 10.1 for a 16th (T7, bench-verified to 1/16)", "saw_wheel", 167, onsets="wub")
hand_stabs(26, [(3.8, "wub", 0.92), (5.15, "wub", 0.86), (6.3, "kick", 0.86), (13.9, "wub", 0.92), (16, "snare", 0.80)],
           "bar 1 of DROP 1: the bass owns the aperture from beat 2 (the wub at slot 0.5 is answered by the colour snap, the one at 10.1 by the shape chop)")
bar1_bed(T1, "drop1", "crossover", "shockwave", pal="dusk")
# the ride: statements + gestures first (they answer notes), then the ticks fill in
state(T(on("kick", 27, 0)), "statement: CARRIER A - the fans wide (x 0.25) at y 0.70 (v2.3: the flat carrier leaves the top) at the ride aperture 0.35 = the cap there, so every chop to a tooth inherits a safe size (every bass note pumps them to 0.74-0.97)", unit="both", size=RIDE_AP, x=0.25, y=Y_RIDE)
yflip_cut(T(on("snare", 27, 8)), "gesture bar 2: L FLIPS on the snare (yflip cut, one beat) - the two-head alternation the brief asks of T6; the flyover is gone (Y is 12 steps)", 1, 667, unit="L", onsets="snare")
yflip_cut(T(on("snare", 27, 16)), "gesture bar 2: ... R FLIPS on the pickup snare into bar 3 (L is back by then)", 1, 667, unit="R", onsets="snare")
SAW1 = on("kick", 28, 4)
state(T(SAW1), "statement bars 3-4 (on the kick): CARRIER B - the SAW WHEELS (geo 28) take over for two bars at the flat cap 0.50, back at the TOP of the band (a tall shape keeps its height); (P1-2: the family is the carrier, the fan the accent it chops back to); the pair narrows to x 0.36 (position every 2 bars); bass stabs go DOWN from the cap", unit="both", pattern="saw_wheel", x=0.36, size=0.50, y=Y_TOP)
wipe(T(on("snare", 29, 8)), "gesture bar 4: WIPE-THROUGH - the saw wheels travel through each other at the measured 0.6 span (one both-ramp: L to house right, R to house left, sign(L-R) flips inside the beat)", beats=1.0, span=0.6)
black(T(on("kick", 29, 12)), "bar 4 beat 4: black stab hides the wipe's snap back to the statement")
state(T(on("kick", 30, 0)), "statement bar 5: COLOUR EVENT - PINK; back to the FAN PAIR (flat, full stabs) narrowed to x 0.42 (position every 2 bars), down at y 0.70 at the ride aperture 0.35", unit="both", color="c2", pattern="fan", x=0.42, y=Y_RIDE, size=RIDE_AP)
SAW2 = on("kick", 30, 8)
state(T(SAW2), "statement bar 5 beat 3: the SAW WHEELS again (geo 28) as the carrier into the hero bar, at the cap 0.50 at the top (same-class swap in the light; v2.1's 40-degree tilt would render at 0.32 under the measured extent rule, L14)", unit="both", pattern="saw_wheel", size=0.50, y=Y_TOP)
SWH = on("snare", 30, 16)
swap_window(SWH, 0.680, tb(31, 3.55), "HERO BARS 31-32 (inside the dark): the CROSSED X on the WIDE FAN (geo 158 - the drop's pattern swap), red, at the hero height 0.85 at the ride aperture 0.41 (the bass pumps the X to 0.97; every chop to a round shape inherits a safe size) - arrives WITH the bass roll (31.3.92); bed ducks",
            pattern="wide_fan", symmetry="crossed", x=0.25, size=HERO_AP, y=Y_HERO, color="c1")
burst(T(on("snare", 31, 12)), "gesture bar 6: the hero bar's one snare gets the 8 Hz stab")
FRZ1 = 86.290
gesture(T(FRZ1), "FREEZE: the vocal break inside drop 1 (86.29) - hold the shape, no tick, no gesture, for 0.8 s", "freeze", beats=(87.10 - FRZ1) / BEAT)
state(T(on("kick", 33, 0)), "statement bar 8 (fill): MIRROR x 0.30, the ride aperture 0.35 at y 0.70 - the X opens for the fill (still the wide fan)", unit="both", symmetry="mirror", x=0.30, size=RIDE_AP, y=Y_RIDE)
gesture(T(on("kick", 33, 0)), "fill bar 33: STAIRS 0.06 -> 0.46 over beats 1-2.5 under the snare fill (mirror converge scan)", "stairs", beats=2.5, steps=8, **{"from": 0.06, "to": 0.46})
# THE FAN BOUNCE, situation 1 of 2 (user, 2026-08-22: "try experimenting with
# bouncing fans up and down quickly for pulsations/beats for edm") - the DROP
# RIDE PULSE. THREE bounces, on beats 1-2-3 of the FILL bar, into the void on
# beat 4 and the 1B slam: the fill is the one bar of a drop whose whole job is
# to say "here it comes", and the pulse is that in the one axis the ride never
# uses. Why here and why three: a bounce is a GESTURE event and L15 scores a
# reserved word at 3.0, so four of them in r2 lifted r2's score 151 -> 165 and
# left r3 (177.5) under the 1.15x escalation rung; three in r1 lift r1 to 128.5
# and r2's 151.0 still clears 1.15x. The carrier is the WIDE FAN at the ride
# aperture 0.35, y 0.70 - FLAT (angle 0, no spin), so dmx.laser.extent_apply
# returns it untouched and CH8 holds still while CH14 travels. 0.70 -> 0.20 is
# CH14 25 -> 13 = 12 BYTES of the 24-byte band, recovered over an eighth in
# 5 steps = 1.13 bytes/frame: the measured ladder's smooth rung (1.0-2.0), and
# 2.7 frames per step. The stairs own x in the same bar; y and x are different
# dimensions, so nothing shares an excursion (L5).
for _bt in (0, 4, 8):
    gesture(T(tb(33, _bt)), "RIDE PULSE fill bar 33 beat %d (r1): FAN BOUNCE - the wide fan SNAPS DOWN to y 0.20 and climbs back to 0.70 over an eighth (12 bytes of CH14 at 1.13 B/frame, the measured smooth rung); the beat made VERTICAL while the stairs walk x" % (_bt // 4 + 1),
            "fan_bounce", to=0.20, beats=0.5, steps=5)
W = emit_ride("drop1", tb(27), FRZ1, sizes=SZ1, x_busy=[(on("snare", 29, 8), tb(29, 12))],
              quiet_kick=0.35, budget=56, snare_cycle="cxpccxp", punch=(0.18, -0.18),
              gate_busy=[(on("snare", 31, 12), on("snare", 31, 12) + 0.40)],
              dark_spans=[(SWH, SWH + 0.68)], wub_cycle="ssp",
              shapes=[(tb(27), SAW1, SH1), (SAW1, on("kick", 30, 0), SH1_SAW), (on("kick", 30, 0), SAW2, SH1), (SAW2, FRZ1, SH1_SAW)],
              size_override=[(SAW1, on("kick", 30, 0), SZ_DN5), (SAW2, SWH, SZ_DN5)])
emit_rests("drop1", tb(27), tb(33), W, solo_first="L", avoid=[(SWH - 0.1, SWH + 0.8), (FRZ1 - 0.1, 87.2)])
# P2-7 (critic_ot_v3): the fill ride put a 3-frame gate inside the THIRD
# bounce's climb (89.475-89.525 read CH1 0 for three frames, so the last
# third of that bounce was invisible). Every bounce window is now gate_busy:
# a vertical pulse the room cannot see is a lane spent on nothing.
W = emit_ride("drop1-fill", 87.10, tb(33, 12), sizes=SZ1, x_busy=[(tb(33, 0), tb(33, 10))], gate_start=1, punch=(0.18, -0.18),
              gate_busy=[(tb(33, b) - 0.02, tb(33, b) + 0.36) for b in (0, 4, 8)],
              shapes=SH1, wub_cycle="sp", snare_cycle="cp")
V1B = tb(33, 12)
T1B = tb(34)
lstep(T(V1B), "VOID before 1B: beams out for beat 4 (the black on the last 8th IS the void), ending AT the slam (the white hit re-lights)", "lit", 0, round((T1B - V1B) * 1000, 1))
void_bed(V1B, T1B, "drop1b")
ride_bed(27, 4)
hero(31, 2, "HERO bars 31-32 under the crossed X", led="depth_wave")
pattern(B(33), "bed: fill bar - movers freeze on the bar line (one fast voice)", "movers", 1, 1, {"dim": {"base": 0.25, "hit": 0.10, "steps": "x---------------"}})
cue(B(30), "bed: movers ping-pong for the second half", "movers", "program", {"name": "ping_pong"})
cue(B(28), "bed: ceiling row_tide (program change every <= 4 bars)", "ceiling", "program", {"name": "row_tide"})
plan(26, section="drop1 (r1)", statement="scene CROSSED pink fans (behind the void) -> WHITE crossed 4 LIT fr -> RED at +100 ms -> un-cross at once (r1: mirror at t0, one both-ramp 0.75 -> 0.35, L opens left while R opens right) -> mirror x 0.35",
     ticks="hand-authored ON the transcribed wub/kick/snare: slots 0.5, 3.8, 5.2, 6.3, 10.1 (SHAPE CHOP fan -> saw_wheel), 13.9, 16 (declared lanes)",
     gestures="white_hit, UN-CROSS (+270 ms, 0.40 over 0.67 beat = 0.6 span/beat), STAIRS 0.06 -> 0.46 (the kick at 5.15), 8 Hz stab (beat 3), YFLIP CUT (beat 4, the T6 word), black stab 3 fr (and-of-4)",
     bed="MOVERS OFF for the whole drop (v2.4 dynamic range: dim 0.0, r1's choice) - crossover + pose AUTO still run, so the heads MOVE in 99.5 % of the drop's frames, they are simply dark; ceiling WHITE POP + shockwave, rests at 0.10 from +400 ms; triangle 0.25 + dips; hue dusk",
     why="THE DROP TEMPLATE bar 1: void -> white X (a real X now: the scene is crossed) -> colour -> ticks -> geometry on beat 2 -> snare stab -> the yflip cut (the brief's T6, verified) -> black; r1's word is the un-held cross; the first shape chop of the show lands on the wub at 10.1")
for b in range(27, 34):
    plan(b, section="drop1 (r1)",
         statement={27: "CARRIER A: fans wide (x 0.25) at y 0.70 at the ride aperture 0.35 (the bass pumps them to 0.97)", 28: "CARRIER B: SAW WHEELS (geo 28) at the flat cap 0.50 at the TOP for bars 3-4, x 0.36 - the family carries, the fan is the chop", 29: "saw wheels held (wipe through each other on beat 3)",
                    30: "PINK (colour event); FAN PAIR again x 0.42 at y 0.70 (0.35); beat 3: SAW WHEELS (0.50, top) as the carrier into the hero",
                    31: "HERO: CROSSED X on the WIDE FAN (the swap, in the dark), red, y 0.85 at 0.41, the bass pumps it, bed 0.10 - arrives with the bass roll", 33: "mirror x 0.30 (fill), y 0.70"}.get(b, "held"),
         ticks=("every unanswered kick/snare/wub cluster: wub -> size stab (5 levels; DOWN from the cap on the saw-wheel carrier) or, one bass note in three, a SHAPE CHOP saw_wheel <-> spiky_circle (on the saw-wheel carrier: spiky_circle <-> FAN); snare -> alt chop (3 fr) / x punch / TRIANGLE snap (triangle_with_vertices); kick -> x punch >= 0.15; every carrier sits at its height's cap (the teeth 0.50 at the top, the fans 0.35 at y 0.70) so every chop to a round shape inherits a size under the flat cap" if b < 33 else "the snare fill -> chops + polygon snaps, stairs under it"),
         gestures={27: "YFLIP alternation: L flips on the snare (beat 3), R on the pickup snare into 28", 28: "-", 29: "WIPE-THROUGH 0.6 span (beat 3: L to house right, R to house left, they pass at centre) + black stab (beat 4)", 30: "-",
                   31: "8 Hz stab (the one snare)", 32: "FREEZE at 86.29 (vocal break), 0.8 s", 33: "FAN BOUNCE x3 (beats 1-2-3: the wide fan snaps to y 0.20 and climbs back to 0.70 over an eighth - 12 bytes of CH14 at 1.09 B/frame on the wire) + STAIRS 0.06 -> 0.46 under the snare-fill chops, VOID beat 4"}.get(b, "-") + " · rest in the music's gap (1 per 2 bars)",
         bed=("movers off-beat DIP chase (3-beat cycle) + crossover/ping_pong; ceiling rests 0.10, follows the LEAD to 0.25; triangle heartbeat" if b not in (31, 32, 33) else
              "bed DUCKED (state): ceiling 0.08 / triangle 0.08 / movers 0.10 under the hero X" if b in (31, 32) else "movers frozen on the bar line; void = all three dark (state)"),
         why={27: "ride: every bass note moves the aperture or SWITCHES THE SHAPE (the verified chop, one extent class: fan/saw_wheel/spiky_circle are all fanlike), the crack chops or snaps a triangle, the kick punches the pair >= 19 bytes - on the sound; the flyover is gone because 12 steps of CH14 do not read - the two heads flip instead",
              28: "change SOMETHING every 2 bars: the FAMILY becomes the carrier (P1-2) - two bars of saw wheels at the flat cap 0.50, the fan the accent; the room sees the teeth, not a fan with flickers", 29: "bar 4 = the wipe at the measured 0.6 span: the two-head signature, the heads travel THROUGH each other (one both-ramp under mirror)",
              30: "the 4-bar colour event (pink) on the fan pair + a position statement, then the saw-wheel carrier into the hero (the tilt is gone: rotated the extent rule caps the fan at 0.32) - the second half must not repeat the first", 31: "crossed is reserved for impacts and HERO bars; the wide fan is the largest visible change this fixture has, hidden in the music's own gap - the bed ducks on the wire now",
              32: "speech break inside the drop: silence in the loudest voice is the accent", 33: "fill bar: the RIDE PULSE (v2.4 - the user's fan-bounce experiment: the beat made VERTICAL, on the one axis the ride never uses, in the bar whose whole job is 'here it comes') + stairs + chops + the void that makes the 1B hit land"}.get(b, ""))


# ══════════════════════════════════════════════════════════════════════
# DROP 1B  bars 34-43  rank 2   palette candy (c1 pink, c2 red)
# ══════════════════════════════════════════════════════════════════════
SZ1B = [0.74, 0.80, 0.86, 0.92, 0.97]
# P0-2: the ELLIPSE is a round shape - at size 1.0 its bottom would sit ~1.4 bands below the floor the user marked.
# So the WHITE HIT lands on the flat WIDE FAN at size 1.0 (the full slam, safe) and the rings BLOOM IN at the flat
# cap 0.50, at the top of the band, as the colour arrives (+100 ms, a same-class swap in the light); the kicks then
# pump the rings DOWN from the cap (the scissor's idiom), which reads as the rings contracting on every kick.
state(T(T1B - B16), "DROP 1B scene behind the void: CROSSED WIDE FAN (geo 158), red, size 0.66 - the white hit lands on the flat fan (safe at 1.0); the ELLIPSE BLOOM follows it (the CH4/CH5 change hides here)",
      unit="both", lit=True, pattern="wide_fan", color="c2", size=0.66, x=0.25, y=Y_TOP, symmetry="crossed", palette="candy")
gesture(B(34, 0), "IMPACT DROP 1B (90.668): WHITE crossed hit, 4 LIT frames, size 1.0 on the wide fan; the X HOLDS through the whole bar", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T1B + 0.100), "+100 ms: colour snap - PINK (1B is drop 1 turned inside out) and the ELLIPSE BLOOM: two RINGS (the user's circle, geo 0) crossed and HELD the whole bar (r2 word) at the flat cap 0.50, top of the band; the X stays (as MIRROR x 0.75 = L 0.75 / R 0.25, the same bytes, so the pickup-snare un-cross can ramp)", unit="both", color="c1", pattern="ellipse", size=0.50, symmetry="mirror", x=0.75)
hand_stabs(34, [(0.68, "kick", 0.32), (3.17, "wub", 0.37), (4.06, "kick", 0.28), (5.54, "snare", 0.32), (6.83, "kick", 0.42),
                (8.67, "kick", 0.32), (9.49, "kick", 0.44), (10.81, "kick", 0.37)],
           "the rings PUMP on the kicks - DOWN from the cap 0.50 (a round shape cannot grow past it; louder kick = deeper contraction) - the kick IS the sub in 1B")
burst(T(on("snare", 34, 8)), "beat 3 - THE SNARE: 8 Hz gate stab, 375 ms, on the X")
gesture(T(on("kick", 34, 12)), "beat 4 word (r2): a RED colour stab (4 frames) on the kick - the X is not disturbed by geometry", "color_snap", color="c2", frames=4)
black(T(on("kick", 34, 13.27)), "and-of-4: BLACK STAB (3 frames) on the kick at slot 13.3")
pchop(T(on("kick", 34, 14.17)), "bar 1 (r2): the family announced - SHAPE CHOP ellipse -> X CROSS (geo 232) on the kick at 14.17 for a 16th (every bar 1 announces its drop's shapes; 1B had no chop)", "x_cross", 167, onsets="kick")
bar1_bed(T1B, "drop1b", "scatter_chase", "beat_bloom", pal="ember")
uncross(T(on("snare", 34, 16)), "the pickup snare (34.15.97): UN-CROSS - the X opens into a parallel pair of rings over one beat (0.40 span; L 0.75 -> 0.35, R 0.25 -> 0.65) into bar 35", beats=1.0, span=0.40,
        land_label="bar 35 beat 1: the un-cross lands - MIRROR x 0.35 (the ramp's end, no jump)")
black(T(on("kick", 35, 12.05)), "bar 35: black stab on the kick at 12.05")
state(T(on("kick", 36, 0)), "statement bars 36-39: CANON for 4 bars (r2 word) - R answers L an 8th late on every tick; the rings widen to x 0.28 (the cap 0.50 holds), pink", unit="both",
      symmetry="canon", canon_offset="1/8", x=0.28, size=0.50, color="c1")
pchop(T(on("snare", 36, 8)), "gesture bar 3 (r2 word): SHAPE HOLD - the rings become X CROSSES (geo 232) for two beats on the snare, R an 8th late under canon (replaces the flyover)", "x_cross", 1333, onsets="snare")
SW1B = on("wub", 37, 4)
swap_window(SW1B, 0.680, tb(37, 7.55), "statement bar 4 (inside the 99.3 gap): the FAN PAIR (edge 51), still canon, x 0.28, down at y 0.70 at the ride aperture 0.35 (flat: the full stabs return, up to 0.97) - the swap lands on beat 3",
            pattern="fan", x=0.28, color="c1", y=Y_RIDE, size=RIDE_AP)
wipe(T(on("kick", 37, 10.6)), "gesture bar 4: WIPE-THROUGH on the pushed kick (slot 10.6) - L and R travel through each other at the measured 0.6 span (R an 8th late under canon)", beats=1.0, span=0.6)
black(T(on("snare", 37, 14.64)), "bar 4: black stab on the snare hides the wipe's snap back")
state(T(on("kick", 38, 1)), "statement bar 5: COLOUR EVENT - RED, and the pair narrows to x 0.40 (position every 2 bars)", unit="both", color="c2", x=0.40)
pattern(B(38), "r2 L/R SPLIT FLIP: L goes pink for 2 beats in every 4 against R red (T4, per 2 beats) - bars 38-39", "lasers", 1, 2,
        {"color": {"unit": "L", "tokens": {"a": "c1"}, "steps": "..a-------......"}})
burst(T(on("snare", 38, 8)), "gesture bar 5: 8 Hz stab on the snare under the split")
state(T(on("kick", 39, 0)), "statement bar 6: the bass roll - the pair narrows further to x 0.44 (the room tightens with the roll)", unit="both", x=0.44)
SW1B2 = on("snare", 39, 16)
swap_window(SW1B2, 0.680, tb(40, 3.55), "HERO bars 40-41 (inside the dark): CARRIER B - the SHEET (line, geo 12) MIRRORED at two x positions (0.35/0.65 = two planes, not a stack) at the hero height 0.85 with the SEG-16 GRADIENT flowing (bench-verified band; r2 word) - a cross-class change, hidden",
            pattern="line", symmetry="mirror", x=0.35, size=0.50, y=Y_HERO, color="seg16", flow=0.28)
gesture(T(on("snare", 40, 8)), "gesture bar 7: STAIRS - the two planes scan 0.15 -> 0.75 over 2 beats (converge and cross; 0.6 span)", "stairs", beats=2.0, steps=8, **{"from": 0.15, "to": 0.75})
# P1-3 (critic_ot_v3): the fan bounce was proven on the wire (12 bytes, half
# the band, snapped in one frame and climbed back at 1.00-1.09 B/frame) and
# then deployed in 2 bars of 98, in the SMALLEST drop only. It now escalates
# through the ladder as a VOCABULARY word: r1 x3 (the fill), r2 x2 (one per
# hero bar), r3 x3 (the hero bar's back half), r4 x4 (the whole of bar 83).
# Every one is authored ON a transcribed onset (except r4's metric x4, as
# build1 bar 24 already is), so the ride's own answered-cluster rule deletes
# the tick it replaces and the L4 12/bar cap holds. The carriers are FLAT at
# every bounce instant (the r2 sheet is `line`, r3's hero is `wide_fan`,
# r4's is `fan`), so extent_apply leaves CH8 alone while CH14 travels.
state(T(on("kick", 41, 0)), "statement bar 8: the planes converge to x 0.42/0.58, size 0.56 (position, not height: Y is 25 steps)", unit="both", x=0.42, size=0.56)
gesture(T(on("kick", 41, 0)), "RIDE PULSE (r2): FAN BOUNCE on the downbeat kick of the last hero bar - the two PLANES snap DOWN from y 0.85 to 0.35 as they converge and climb back over an eighth (12 bytes of CH14 at 1.13 B/frame, the measured smooth rung). The sheet is `line`, flat, so extent_apply leaves the aperture alone while CH14 travels. ONE, not two: a second bounce here lifts r2 to 159.0 and leaves r3 (183.5) inside 0.4 % of the L15 1.15x rung", "fan_bounce", to=0.35, beats=0.5, steps=5)
burst(T(on("snare", 41, 8)), "gesture bar 8: 8 Hz stab on the snare")
black(T(on("snare", 41, 14.66)), "bar 8: 2-frame black stab on the last 8th before the exit")
state(B(42), "statement: the tail bar - one plane at centre (unison), pink, small, low (y 0.60), the gradient stops", unit="both", symmetry="unison", x=0.50, y=Y_FLAT, color="c1", flow=0.0, size=0.34)
pattern(B(42), "tail bar 42: four quarter-note gate stabs (3 frames each) as the music thins", "lasers", 1, 1, {"gate": {"unit": "both", "ms": GATE_MS, "steps": "x...x...x...x..."}})
pattern(B(42), "tail bar 42: the aperture steps down between the stabs", "lasers", 1, 1,
        {"size": {"unit": "both", "base": 0.20, "hit": 0.34, "env": [0, 4, 8], "steps": "..x.......4....."}})
# r2 shape family - THE ANGLES: x_cross / v_shape on the bass, the square snaps on the crack; inside the line hero the
# chops stay in the LINE class (dashed_line / line_with_endpoints on the bass, short_line on the crack)
SH1B = [(tb(34), SW1B2, {"wub": ["x_cross", "v_shape"], "snare": "square_with_vertices"}),
        (SW1B2, tb(43), {"wub": ["dashed_line", "line_with_endpoints"], "snare": "short_line"})]
W = emit_ride("drop1b", tb(35), tb(42), sizes=SZ1B,
              x_busy=[(on("snare", 34, 16), tb(35, 4)), (on("kick", 37, 10.6), tb(37, 14.6)), (on("snare", 40, 8), tb(40, 16))],
              quiet_kick=0.25, quiet_wub=0.10, gate_start=1, budget=58, snare_cycle="cxpc", punch=(0.18, -0.18, 0.22),
              dark_spans=[(SW1B, SW1B + 0.68), (SW1B2, SW1B2 + 0.68)],
              gate_busy=[(on("snare", 38, 8), on("snare", 38, 8) + 0.40), (on("snare", 41, 8), on("snare", 41, 8) + 0.40)],
              shapes=SH1B, wub_cycle="sp", size_override=[(tb(35), SW1B, SZ_DN5)])
emit_rests("drop1b", tb(35), tb(41), W, solo_first="R", prefer_solo=True, avoid=[(SW1B - 0.1, SW1B + 0.8), (SW1B2 - 0.1, SW1B2 + 0.8)])
ride_bed(35, 5, follow="lead")
hero(40, 2, "under the two-plane gradient hero", led="depth_wave")
cue(B(38), "bed drop1b SILHOUETTE: scatter_chase hands over to the PRISM for the canon half (P1-1: scatter_chase's gobo is OPEN on every frame - g_scatter hard-codes it - so the first half of r2's silhouette is a MOTION word, not a gobo one; the mid-head clamps invert the prism band and finalize() re-applies them, so a program cannot reach a banned one)", "movers", "program", {"name": "prism_rake"})
cue(B(38), "bed: ceiling starfield (program change every <= 4 bars)", "ceiling", "program", {"name": "starfield"})
pattern(B(42), "bed: tail bar - the bed decays with the music", "movers", 1, 1, {"dim": {"base": 0.03, "hit": 0.18, "steps": "x...7...4...2..."}})
pattern(B(42), "bed: ceiling decays", "ceiling", 1, 1, {"dim": {"base": 0.03, "hit": 0.18, "steps": "x...6...3......."}})
pattern(B(42), "bed: triangle decays", "triangle", 1, 1, {"dim": {"base": 0.03, "hit": 0.18, "steps": "x.......4......."}})
plan(34, section="drop1b (r2)", statement="scene: CROSSED red WIDE FAN (behind the void) -> WHITE crossed 4 LIT fr at size 1.0 on the flat fan -> PINK + the ELLIPSE BLOOM at +100 ms (two rings at the flat cap 0.50, top of the band) -> the X HELD the WHOLE bar, the rings pumping DOWN on the kicks",
     ticks="hand-authored ON the kicks: slots 0.7, 3.2(wub), 4.1, 5.5, 6.8, 8.7, 9.5, 10.8 - the kick is the sub; every pump contracts the rings from 0.50; the 14.17 kick is the bar-1 SHAPE CHOP (ellipse -> x_cross, the family announced)",
     gestures="white_hit, 8 Hz stab (beat 3), RED colour stab (beat 4 - the r2 word keeps the X), black stab 3 fr (13.3), UN-CROSS begins on the pickup snare (mirror at t0, one both-ramp)",
     bed="MOVERS SILHOUETTE 0.04 for the whole drop (r2's choice, the opposite of r1): scatter_chase to bar 38 (a per-head SCATTER, gobo OPEN - P1-1: no show under exclusive authority can currently reach a non-open gobo), then prism_rake takes the canon half - PRISM on, booth CH-PRISM 166 / mid 216, the inverted mid band; byte 10 of 255, pan/tilt moving in 100 % of frames; ceiling WHITE POP + beat_bloom, rests 0.10; triangle 0.25 + dips; hue ember",
     why="Rank 2's bar-1 word is the HELD cross on the ELLIPSE BLOOM: the white slam is full-size on the flat fan (a round shape at 1.0 would hang 1.4 bands below the floor), the rings bloom in with the colour at the cap the measured extent table allows, nothing moves the X for a whole bar, the rings contract on every kick, beat 4 is a colour stab instead of a jump; the un-cross is bar 2's first beat")
for b in range(35, 43):
    plan(b, section="drop1b (r2)",
         statement={35: "UN-CROSS (from the pickup) -> MIRROR x 0.35 on beat 1; rings at the cap 0.50 at the top", 36: "CANON (R an 8th late) for 4 bars, x 0.28, pink rings (0.50, top)", 37: "beat 3: FAN PAIR (swap in the 99.3 gap) at y 0.70, 0.35 + full stabs", 38: "RED (colour event), x 0.40; L/R split flip per 2 beats (38-39)",
                    39: "x 0.44 (the roll tightens the room)", 40: "HERO: two-plane SHEET (line mirror 0.35/0.65) at y 0.85 + SEG-16 gradient (cross-class swap in the dark)", 41: "planes converge x 0.42/0.58, size 0.56 + the r2 FAN BOUNCE on the downbeat kick", 42: "tail: one plane, pink, small, y 0.60"}.get(b, "held"),
         ticks=("every unanswered cluster on the sound: wub -> size (5 levels; DOWN from the cap while the rings carry, bars 35-37) or, every other bass note, a SHAPE CHOP x_cross <-> v_shape (in the line hero: dashed_line <-> line_with_endpoints); snare -> chop (3 fr) / punch / SQUARE snap (short_line in the hero); kick -> x punch >= 0.15; R an 8th late under canon; every carrier sits at its height's cap (the rings 0.50 at the top, the fans 0.35 at y 0.70; the line hero's chops are flat) so every chop inherits a size under the flat cap" if b < 42 else "4 quarter gate stabs (3 fr) + aperture steps down"),
         gestures={35: "black stab (kick 12.05)", 36: "SHAPE HOLD: x crosses for 2 beats (beat 3)", 37: "hiding window in the gap (99.35), WIPE-THROUGH 0.6 (pushed kick; L right, R left an 8th late), black stab", 38: "8 Hz stab (beat 3)", 39: "the hiding window opens on the last snare",
                   40: "STAIRS 0.15 -> 0.75 (beat 3)", 41: "RIDE PULSE (r2): FAN BOUNCE on the downbeat kick - the two planes snap y 0.85 -> 0.35 and climb back over an eighth (12 bytes at 1.13 B/frame) · 8 Hz stab, black stab (last 8th)", 42: "-"}.get(b, "-") + (" · rest in the gap" if b < 41 else ""),
         bed=("movers DIP chase (3-beat cycle) + scatter_chase/line_wave; ceiling rests 0.10, follows the LEAD; triangle heartbeat" if b < 40 else "bed DUCKED (state) under the gradient hero" if b < 42 else "bed decays with the music"),
         why={35: "the kick-driven variant: the rings answer the kick because the bass patch is gone; the X opens on bar 2's downbeat", 36: "canon is the pair's signature rhythmic move, reserved for rank >= 2 - FOUR bars of it, measurable; the shape hold (x crosses) replaces the flyover, which 12 steps of Y cannot carry",
              37: "the fan pair is the drop's visible 'something changed', hidden in the music's own gap; bar 4 = the wipe at 0.6", 38: "the 4-bar colour event + the per-2-beat split (r2 word)", 39: "the roll tightens the geometry",
              40: "depth after width: two planes, not one stack - and the 16-segment gradient at full resolution (verified band), one bank, drop body only; the chops switch to the LINE class here; the bed ducks", 42: "exit: four quarter stabs then the cut on the downbeat of 43"}.get(b, "change something every 2 bars"))


# ══════════════════════════════════════════════════════════════════════
# BREAKDOWN  bars 43-52   (P2-1: the breaths on the real pauses)
# ══════════════════════════════════════════════════════════════════════
T43, T48 = tb(43), tb(48)
lstep(B(43), "EXIT: the music cuts (114.665) - lasers cut to black ON the downbeat and stay out 13.3 s (the silence the arrival needs)",
      "lit", 0, round((T48 - T43 + 0.03) * 1000.0, 1))
cue(B(43), "bed hue voltage under the coming cyan", "look", "palette", {"name": "voltage"})
cue(B(43), "bed: movers silhouette (sky) for the Watts passage", "movers", "pose", {"name": "sky"})
cue(B(43), "bed: movers breakdown drift", "movers", "program", {"name": "breakdown_drift"})
cue(B(43), "bed: ceiling embers", "ceiling", "program", {"name": "embers"})
dim_state(B(43), "ceiling", 0.25, "bed: ceiling dim back to 0.25 after the drop (the pattern below holds it dark 2 beats)")
pattern(B(43), "bed: movers hold 2 beats dark with the cut, then a low bed", "movers", 1, 1, {"dim": {"base": 0.0, "hit": 0.12, "steps": "0-------x-------"}})
pattern(B(43), "bed: ceiling dark 2 beats, then embers at 0.10", "ceiling", 1, 1, {"dim": {"base": 0.0, "hit": 0.10, "steps": "0-------x-------"}})
onset_lane(B(44), "bed: the triangle is the voice - one syllable in four", "triangle", 8, "vocal", {"dim": {"base": 0.04, "hit": 0.22, "steps": "x.6."}})
for tp in (119.58, 122.67, 128.0, 134.86, 138.39):
    cue(T(tp - 0.05), "bed: movers swell on the sentence pause at %.2f (the real cadence)" % tp, "movers", "step", {"dim": "dim", "value": 0.20, "dur_ms": 700})
pattern(B(44), "bed: ceiling breathes once per bar under the monologue", "ceiling", 2, 4,
        {"dim": {"base": 0.04, "hit": 0.12, "steps": bars_str("x---------------", "6---------------")}})
state(B(48), "KEEPER (shape): 128.001 - after 13 s of laser silence one cyan line arrives, thin (0.21) and low; the palette turns to Watts cyan",
      unit="both", lit=True, pattern="line", color="c1", size=0.21, x=0.5, y=0.40, wave=0.10, flow=0.0, symmetry="unison", palette="watts")
lstep(B(48), "the arrival is a write-on: size 0.21 -> 0.40 over two beats (CH16 draw is still refused, so the aperture draws it). v2.5: ONE 50-frame ramp instead of a two-rung lane - a breakdown may carry nine laser events by L4 and the section needs its ninth for the calm swell; the draw itself is unchanged on the wire except that it now starts ON the keeper instant instead of a 16th after it",
      "size", 0.40, 1330.0, env=[50, 3, 0])
state(B(48, 8), "the arrival has drawn in: statement size 0.40 holds it - and the KEEPER's cyan line now becomes a PAIR OF PLANES (symmetry MIRROR at x 0.42 = L 0.42 / R 0.58, P1-2: v2.4 drew the same line on both heads on 99.5 % of this section's frames) wearing the SEG-16 GRADIENT under a slow flow (P0-2). The keeper instant at 128.001 itself is untouched: the line ARRIVES cyan at centre and the gradient and the depth open a beat and a half later, on the write-on's landing",
      unit="both", size=0.40, color="seg16", flow=0.06, symmetry="mirror", x=0.42)
lstep(T(129.450), "CALM MOTION (P0-1), the whole breakdown in ONE event (L4 caps a breakdown at 1.00 laser/bar and the section already carries eight): the planes swell 0.40 -> 0.50 over 5.5 s under the monologue, hold half a second, and release across the SPIRAL after the pause - 8.45 s of CH8 travelling, a byte every ~9 frames, over the 5.55 s v2.4 held frozen",
      "size", 0.50, 8450.0, env=[220, 20, 98])
lstep(T(134.86), "breath: the beams OUT on the sentence pause at 134.86 (the real pause) - 700 ms, the dark window that hides the line -> spiral change (cross-class)", "lit", 0, 700)
state(T(135.45), "ATMOSPHERE under Watts: a SPIRAL (geo 20) - the overthinking spiral - now a PAIR (mirror x 0.42) wearing the SEG-16 GRADIENT, size 0.44 under the flat cap 0.50, liquid (wave 0.10), at the top of the band (a round shape), lit again as the pause ends. The 129.450 swell is still releasing through it, so the spiral arrives MOVING instead of parked",
      unit="both", lit=True, pattern="spiral", size=0.44, y=Y_TOP, wave=0.10, color="seg16", flow=0.08)
lstep(T(138.0), "handover: the beams out for the last word (138.0 -> 138.70, the 138.39 pause) - hides the change to fans", "lit", 0, 700)
for b in range(43, 52):
    plan(b, section="breakdown",
         statement={43: "CUT to black on the downbeat; dark 13.3 s", 48: "ARRIVAL 128.001: cyan LINE, thin, draws in over 2 beats (KEEPER, untouched) - then at 129.335 it becomes TWO PLANES (mirror x 0.42) wearing the SEG-16 GRADIENT", 50: "135.45: a SEG-16 SPIRAL PAIR (geo 20) at the top of the band - the overthinking spiral, liquid, arriving inside the 129.450 swell's release"}.get(b, "dark" if b < 48 else "gradient planes held, breathing" if b < 50 else "spirals held, breathing"),
         ticks=("ONE 8.45 s size envelope (v2.5 P0-1): 0.40 -> 0.50 over 5.5 s under the monologue, held, then released across the spiral - a byte every ~9 frames, one counted event of the nine L4 allows a breakdown" if b in (48, 49, 50, 51) else "-"),
         gestures={50: "beams out on the pause at 134.86 (hides line -> spiral)", 51: "beams out for the last word (138.0)"}.get(b, "-"),
         bed="movers sky silhouette + breakdown_drift, swells on the 5 real pauses (119.58, 122.67, 128.0, 134.86, 138.39); ceiling embers breathing; triangle = the voice (vocal 1/4)",
         why="Breakdown/speech, v2.5 (critic_ot_v3 P0-1/P0-2/P1-2): the laser silence is still what makes the arrival an event and the 128.001 keeper is cue-identical - but 86 % of what followed it held zero bytes for 5.55 s over six lead notes, drew the same picture on both heads on 99.5 % of frames, and carried no gradient. One 8.45 s envelope, one MIRROR (L 0.42 / R 0.58) and the SEG-16 bank fix all three inside the section's own event budget. Longest lit hold 8.0 s -> 0.35 s, separation <= 2 bytes 99.5 % -> 14 %")


# ══════════════════════════════════════════════════════════════════════
# RETURN  bars 52-60  (groove)  palette watts
# ══════════════════════════════════════════════════════════════════════
state(B(52), "statement: the music returns (138.664) - FAN PAIR mirror, cyan, small; the breakdown's SEG-16 gradient stops here with the speech (flow 0 explicitly: a CH3 flow left running under a FIXED colour band is a texture nobody authored)", unit="both",
      lit=True, pattern="fan", color="c1", size=0.42, x=0.26, y=Y_FLAT, wave=0.0, flow=0.0, symmetry="mirror")
# v2.4 DYNAMIC RANGE: the second groove ran three wub->size follower lanes end
# to end (12 of its 20 events) and never rested for longer than a quarter of a
# bar. It now BREATHES over bars instead of notes and carries a 1.75-BAR HOLE
# in the middle of the phrase, so the pair walks back in out of darkness.
pattern(B(52), "v2.4 CALM: the fan pair BREATHES with the returning bass - 0.42 -> 0.66 on the bar line of 52, back on the 3 of 53 (over two BARS, not per note; the release is 14 frames so it clears the bar-54 contraction - L5)",
        "lasers", 2, 1, {"size": {"unit": "both", "base": 0.42, "hit": 0.66, "env": [0, 6, 14], "steps": bars_str("x---------------", "........6---....")}})  # the second lobe is released a beat before the bar line so its 14-frame tail clears the bar-54 contraction (L5)
state(B(54), "statement: the fans become SQUIGGLY CIRCLES (geo 16) for two bars at the top of the band (a tall shape) - a same-class swap in the light (the verified chop); 0.42 is under the flat cap", unit="both", pattern="squiggly_circle", y=Y_TOP)
pattern(B(54), "v2.4 CALM: the circles CONTRACT over the bar - 0.42 -> 0.24 (down from the cap: a round shape, P0-2), one step, not five",
        "lasers", 1, 1, {"size": {"unit": "both", "base": 0.42, "hit": 0.24, "env": [0, 6, 14], "steps": "x---------------"}})
wipe(B(54, 8), "gesture: WIPE - the squiggly circles travel through each other at the measured 0.6 span (replaces the flyover)", beats=1.0, span=0.6)
black(B(54, 12), "black stab (3 frames) hides the wipe's snap back")
lstep(B(55, 4), "v2.4 THE REST: the groove keeps playing and the beams go OUT for 1.75 BARS (the direction's 2-bar rest read at this section's scale) - the fan pair returns out of the dark on bar 57",
      "lit", 0, round((tb(57) - tb(55, 4)) * 1000.0, 1))
state(B(56), "statement (inside the rest): blue FAN PAIR again, narrower: x 0.32, back down at y 0.60", unit="both", color="c2", pattern="fan", x=0.32, y=Y_FLAT)
gesture(B(57, 8), "gesture: cyan stab (4 frames) - the return's one colour event", "color_snap", color="c1", frames=4)
pattern(B(57), "v2.4 CALM: the pair breathes back up over bars 57-58 - 0.42 -> 0.66 and back (one step per bar)",
        "lasers", 2, 1, {"size": {"unit": "both", "base": 0.42, "hit": 0.66, "env": [0, 8, 20], "steps": bars_str("x---------------", "........6-------")}})
gesture(B(58, 12), "gesture: STAIRS - the pair walks in 0.06 -> 0.66 over 2 beats (0.6 span)", "stairs", beats=2.0, steps=8, **{"from": 0.06, "to": 0.66})
lstep(B(59, 12), "dark beat before the build (hides the change to the wide fan)", "lit", 0, 667)
cue(B(52), "bed: movers back to the program (pose auto)", "movers", "pose", {"name": "auto"})
cue(B(52), "bed: movers phrase fan", "movers", "program", {"name": "phrase_fan"})
cue(B(52), "bed: ceiling starfield", "ceiling", "program", {"name": "starfield"})
pattern(B(52), "bed: movers off-beat dip chase (and back)", "movers", 2, 4,
        {"dim": {"base": 0.25, "hit": 0.08, "steps": bars_str("..x_......6_....", "......x_......6_")}},
        vary={"cycle": ["A", "B", "A", "B"], "B": {"lanes": {"dim": {"steps": bars_str("..4_......x_....", "......4_......x_")}}}})
pattern(B(52), "bed: ceiling on 1 and 3 (a beat each)", "ceiling", 2, 4, {"dim": {"base": 0.06, "hit": 0.25, "steps": bars_str("x---_...6---_...", "7---_...x---_...")}})
pattern(B(52), "bed: triangle sub pulse (two beats, then back)", "triangle", 4, 2,
        {"dim": {"base": 0.05, "hit": 0.25, "steps": bars_str("x-------_.......", "6-------_.......", "8-------_.......", "5-------_.......")}})
for b in range(52, 60):
    plan(b, section="return", statement={52: "FAN PAIR mirror cyan 0.42, y 0.60 (music returns)", 54: "SQUIGGLY CIRCLES (geo 16), 0.42, at the top (tall)", 55: "DARK from beat 2", 56: "blue FAN PAIR set INSIDE the rest, x 0.32, y 0.60", 57: "the pair returns out of the dark"}.get(b, "held" if b not in (56,) else "DARK"),
         ticks=("a two-bar size BREATH (v2.4: the three wub->size follower lanes are gone)" if b in (52, 53, 57, 58) else "the circles CONTRACT over the bar, one step" if b == 54 else "-"),
         gestures={54: "WIPE 0.6 span (b16 8) + black stab", 55: "THE REST begins (b16 4): room dark for 1.75 BARS", 56: "-", 57: "cyan stab (b16 8)", 58: "STAIRS 0.06 -> 0.66", 59: "dark beat"}.get(b, "-"),
         bed="movers phrase_fan + off-beat dip chase; ceiling starfield 1/3; triangle sub pulse",
         why="Groove, v2.4 DYNAMIC RANGE: 1.37 laser ev/bar (was 2.50) and a 1.75-BAR hole - the pair walks back in out of darkness instead of never having stopped. The second groove still differs from the first (fans and squiggly circles vs the ring, cyan vs blue)")


# ══════════════════════════════════════════════════════════════════════
# BUILD 2  bars 60-67.88   a DIFFERENT shape: wide-fan carrier -> the pair converges -> descends only in the gated bar
# ══════════════════════════════════════════════════════════════════════
state(B(59, 15), "statement: build 2 opens on a WIDE FAN (geo 158) - not build 1's fan pair - blue, x 0.25 (the swap hides in the dark beat)",
      unit="both", lit=True, pattern="wide_fan", size=0.52, x=0.25, y=Y_FLAT, color="c2", symmetry="mirror")
# v2.4 DYNAMIC RANGE - BUILD 2's BODY. Was 49 laser events over bars 60-65.9
# (8.33 ev/bar against DROP 2's 11.13): six onset lanes again. The body now
# keeps the ARCHITECTURE (wide fan -> picture frame -> double arch -> arch ->
# the converging pair: statements, which cost no events) and one gesture per
# bar, and gives bar 64 away entirely to a 1.25-BAR HOLE. The approach
# (bars 66-67) keeps the ticks and the bursts.
# P0-2: the frame and the arches (bars 61-63.9) are round shapes at the flat
# cap 0.50 - the lead lane pumps them DOWN there; the wide fan (60) and the fan
# pair (63.9-67) are flat and take the full stabs.
onset_lane(B(60), "the DRUM RE-ENTRY (bar 60): ONE aperture stab on the roll's first kick (it used to be five)", "lasers", 0.25, "kick",
           {"size": {"unit": "both", "base": 0.52, "hit": 0.88, "env": [0, 2, 5], "steps": "x..."}})
onset_lane(B(66, 15), "tick: the gated kick of bar 67 pumps the TWO-LINES plane DOWN from 0.50 (a stacked shape, P0-2; so the lane's gap histogram is the kick's own, not a clock's)", "lasers", 0.1125, "kick",
           {"size": {"unit": "both", "base": 0.50, "hit": 0.30, "env": [0, 2, 5], "steps": "x"}})
wipe(B(60, 10), "gesture: WIPE-THROUGH into bar 61 at the measured 0.6 span (the hole after the roll is filled by the two heads crossing)", beats=1.0, span=0.6)
black(B(60, 14), "bar 60: black stab hides the wipe's snap back")
onset_lane(B(61), "v2.4 CALM: the LEAD pumps the frame and the arches DOWN from the flat cap 0.50 - ONE note in four now, not three (bars 61-63)", "lasers", 2.5, "lead",
           {"size": {"unit": "both", "base": 0.50, "hit": 0.34, "env": [0, 3, 8], "steps": "x..."}})
state(B(61), "statement: PICTURE FRAME (geo 88) at the flat cap 0.50, top of the band (a tall shape; the wide fan sat at y 0.60) - the wide fan becomes a frame inside a frame (architectural; same-class swap in the light). No tilt: rotated the extent rule caps the fan at 0.36 (L14)", unit="both", pattern="picture_frame", size=0.50, y=Y_TOP)
yflip_cut(B(61, 3), "gesture: the frame FLIPS for a beat from the 16th before beat 2 (yflip cut; the lead and the bass are sparse in bar 61 - v2.1's angle sweep carried this bar and the extent rule forbids it now)", 1, 667)
black(B(61, 9), "gesture: the frame BLINKS on the 16th after beat 3 (3-frame black stab) - off the beat grid so the approach is not a metronome")
gesture(B(61, 14), "gesture: cyan stab (4 frames) on the and-of-4 - the colour arrives half a beat before the arches", "color_snap", color="c1", frames=4)
state(B(62), "statement: CYAN; DOUBLE ARCH (geo 108) - two arches side by side, the arch family", unit="both", color="c1", pattern="double_arch")
gesture(B(62, 8), "gesture: R SOLO - L dark half a beat (the pair becomes one arch) ...", "solo", unit="R", beats=0.5)
gesture(B(62, 13), "gesture: ... then L SOLO on the 16th after beat 4 - R dark half a beat (the other arch); the stereo alternation replaces the flyover", "solo", unit="L", beats=0.5)
state(B(63), "statement: blue; a single ARCH (geo 100) - the geometry tightens to one arch before the pair", unit="both", color="c2", pattern="arch")
gesture(B(63, 5), "gesture: cyan stab (4 frames) on the 16th after beat 2 under the arch", "color_snap", color="c1", frames=4)
black(B(63, 11), "gesture: the arch BLINKS on the 16th before beat 4 (3-frame black stab) - no bar of the approach holds still for more than a beat")
# v2.4 THE REST: build 2's own 1.25-BAR HOLE. The arch goes out on the last
# beat of bar 63 and the room stays dark through the WHOLE of bar 64 - the
# snare roll starts on nothing, and the converging pair walks back into an
# empty room on bar 65. The cross-class arch -> fan change hides in it as
# before; this is the same event, made 5 times longer.
lstep(B(63, 12), "v2.4 THE REST: the arch goes out and the room stays dark for 1.25 BARS - the whole of bar 64 (the snare roll builds on nothing); the arch -> fan pair change hides inside it",
      "lit", 0, round((tb(65) - tb(63, 12)) * 1000.0, 1))
state(B(63, 14), "statement (inside the rest): the FAN PAIR (edge 51), mirror, x 0.25, flat, blue, 0.55, down at y 0.60 (the full stabs return) - it will CONVERGE over bars 65-66 to a vertical pair",
      unit="both", lit=True, pattern="fan", color="c2", size=0.55, x=0.25, y=Y_FLAT, symmetry="mirror")
onset_lane(B(65), "v2.4 CALM: the bass thickens the returning pair - ONE bass note in three, over bar 65 only (the lane used to run bars 64-65 at one in two)", "lasers", 1.0, "wub",
           {"size": {"unit": "both", "base": 0.55, "hit": 0.82, "env": [0, 3, 8], "steps": "x.."}})
state(B(65), "statement: the pair converges - x 0.33 (bar -3: 0.25 -> 0.35 over the bar, the brief's convergence)", unit="both", x=0.33)
gesture(B(65, 0), "gesture: STAIRS - the pair steps in 0.08 -> 0.68 over 2 beats (mirror converge scan, 0.6 span = 76 bytes)", "stairs", beats=2.0, steps=8, **{"from": 0.08, "to": 0.68})
state(B(65, 12), "statement: colour desaturates - CYAN; x 0.38", unit="both", color="c1", x=0.38)
# -- THE APPROACH: bars 66-67 only (TIMECODE_BUILD_APPROACH_BARS = 2) -------
onset_lane(B(66), "APPROACH: snare roll -> alternating gate chops - the roll is answered in the last two bars, not the last four, and on an uneven 9-step cycle (6 chops at 1/16, 1/8, 3/16 and 1/4 apart: 40 % modal over 4 values, where the old 2-in-3 read 62 % over 2 - L7b)", "lasers", 0.95, "snare",
           {"gate": {"unit": "alt", "ms": 50, "steps": "x..x..x.x"}})
onset_lane(B(66), "APPROACH: the lead shifts the converging pair sideways (lead -> x, 0.16, one note in three)", "lasers", 0.9, "lead",
           {"x": {"unit": "both", "range": [0.25, 0.41], "steps": "f.0."}})
pattern(B(66), "bar -2: the pair thins 0.50 -> 0.40 on the off-beats (0.50: the lane runs into the two_lines plane on beat 4)", "lasers", 1, 1,
        {"size": {"unit": "both", "base": 0.40, "hit": 0.50, "env": [0, 3, 6], "steps": "..x...7...4...1."}})
state(B(66, 8), "statement: x 0.44 - nearly vertical, the pair is one narrow V", unit="both", x=0.44)
state(B(66, 15), "bar 67 approach: the V collapses into TWO LINES (geo 220, two stacked planes - a shape with height, so 0.50, the flat cap, at the top) - the last shape before the crux (same class as the fan, in the light)", unit="both", pattern="two_lines", size=0.50, y=Y_TOP)
pattern(B(67), "KEEPER bar 67 (178.663, bass gated): the plane CONTRACTS per 8th over beats 1-2 - size 0.50 -> 0.40 -> 0.24 (size, not height: v2.1's y descent was 5 bytes in the measured band)",
        "lasers", 1, 1, {"size": {"unit": "both", "base": 0.24, "hit": 0.50, "env": [0, 3, 4], "steps": "..x.8.6........."}})
burst(B(67, 0), "bar -1: 16th burst 1 (6 Hz, 0.5 s) - it STROBES", hz=6.0, ms=500)
burst(B(67, 4), "bar -1: 16th burst 2 (6 Hz, 0.5 s)", hz=6.0, ms=500)
lstep(B(67, 0), "bar -1: white stab (4 frames) under burst 1", "color", "white", 100)
lstep(B(67, 4), "bar -1: white stab (4 frames) under burst 2", "color", "white", 100)
state(T(179.850), "KEEPER 179.850: the beams NARROW for the last spoken line (size 0.24, blue) - the emotional pivot", unit="both", size=0.24, color="c2")
lstep(T(180.45), "r3 PRE-HIT FLASH: 2 frames of white just before the laser void", "color", "white", 50)
V2 = 180.585
T2 = 181.335
lstep(T(V2), "the laser void: beams out from 180.585 to 181.335 (> 1 beat), ending AT the slam (the white hit's lit 1.0 re-lights it; a 10 ms early end put one frame of pink crossed fans on the wire before the white); the bar-68 scene hides inside it", "lit", 0, round((T2 - V2) * 1000, 1))
dim_state(T(V2), "movers", 0.0, "the void: movers dark (state) from the laser void on")
dim_state(T(V2), "ceiling", 0.0, "the void: ceiling dark (state)")
dim_state(T(V2), "triangle", 0.0, "the void: triangle dark (state)")
cue(T(181.013), "KEEPER 181.013: the 0.32 s hard lowpass gate - the ROOM goes black on it (the instant is the keeper; the hold releases 100 ms before the slam)", "room", "hold", {"carrier": "blackout"}, dur=0.22)
cue(B(60), "bed: movers prism rake", "movers", "program", {"name": "prism_rake"})
cue(B(60), "bed: ceiling charge (the riser program carries the ceiling; no echo lane in build 2)", "ceiling", "program", {"name": "charge"})
pattern(B(60), "bed: movers dip ONE off-beat 8th per two bars (v2.4: the bed goes calm with the beams)", "movers", 4, 1, {"dim": {"base": 0.25, "hit": 0.08, "steps": bars_str("..x_............", "................", "......6_........", "................")}})
pattern(B(64), "bed: movers freeze on focus for the last 4 bars (released at the slam)", "movers", 1, 1, {"pose": {"tokens": {"f": "focus"}, "steps": "f..............."}})
pattern(B(64), "bed: movers step down 0.25 -> 0.12 (the approach subtracts)", "movers", 3, 1,
        {"dim": {"base": 0.12, "hit": 0.25, "steps": bars_str("x-------8-------", "6-------4-------", "2-------1-------")}})
pattern(B(64), "bed: ceiling 0.25 -> 0.08 over the last 4 bars", "ceiling", 3, 1,
        {"dim": {"base": 0.08, "hit": 0.25, "steps": bars_str("x---------------", "6---------------", "3---------------")}})
pattern(B(60), "bed: triangle decays with the starved low band (levels; the first hit returns) - one ladder over the whole build", "triangle", 8, 1,
        {"dim": {"base": 0.03, "hit": 0.25, "steps": bars_str("x-------_.......", "................", "8---------------", "................", "6---------------", "................", "4---------------", "................")}})
cue(T(179.850), "KEEPER 179.850: movers dim to 0.12 for the last line", "movers", "dim", {"level": 0.12})
cue(T(179.850), "KEEPER 179.850: ceiling dims to 0.08", "ceiling", "dim", {"level": 0.08})
cue(T(179.850), "KEEPER 179.850: triangle out - the voice alone", "triangle", "dim", {"level": 0.0})
for b in range(60, 68):
    plan(b, section="build2",
         statement={60: "WIDE FAN mirror blue x 0.25, y 0.60 (drums re-enter; a different carrier from build 1)", 61: "PICTURE FRAME (geo 88) at the flat cap 0.50 at the top (tall)", 62: "cyan DOUBLE ARCH (geo 108)", 63: "blue ARCH (geo 100); beat 4: FAN PAIR 0.55 at y 0.60 (in the dark beat)",
                    65: "the pair CONVERGES: x 0.33 -> 0.38, cyan", 66: "x 0.44 - one narrow V; beat 4: TWO LINES (geo 220), one plane at 0.50 at the top", 67: "bar 67: the plane CONTRACTS (size); 179.850 narrows to 0.24"}.get(b, "held"),
         ticks=("ONE kick stab on the drum re-entry" if b == 60 else "the LEAD pumps the frame and the arches DOWN, one note in four" if b < 64 else "-" if b == 64 else "the bass thickens the returning pair, one note in three" if b == 65 else "APPROACH: snare roll -> alt gate chops (9-step cycle); lead -> x shifts" if b == 66 else "APPROACH: hand-authored - the plane contracts, white stabs, the crux"),
         gestures={60: "WIPE-THROUGH 0.6 (b16 10) + black stab", 61: "YFLIP CUT (b16 3), black stab (b16 9), cyan stab (b16 14)", 62: "R SOLO (beat 3) then L SOLO (b16 13), half a beat each", 63: "cyan stab (b16 5), black stab (b16 11); THE REST begins at b16 12", 64: "THE REST: room dark the whole bar (the fan pair is built inside it)", 65: "STAIRS 0.08 -> 0.68 (converge)", 66: "size thinning",
                   67: "2 x 0.5 s bursts + white stabs, pre-hit flash 180.45, VOID 180.585 (bed dark as state), blackout 181.013 (0.22 s)"}.get(b, "-"),
         bed=("movers prism_rake + dip chase; ceiling charge; triangle decays" if b < 64 else "movers frozen on focus, dims 0.25 -> 0.12; ceiling -> 0.08; at 179.850 dims 0.12/0.08/0 (KEEPER); 180.585 all dark"),
         why="Build 2, v2.4 DYNAMIC RANGE - the body runs 2.55 laser ev/bar (it was 8.33 against DROP 2's 11.13), and the WHOLE of bar 64 is a hole: the arch goes out on the last beat of 63 and the converging pair walks back into an empty room on 65. The approach (66-67) keeps the ticks and both bursts. Build 2 is a different SHAPE and a different FAMILY from build 1: wide fan -> picture frame -> double arch -> arch (the frame/arch family, every swap same-class in the light, round shapes at the flat cap 0.50 with the kicks pumping them down), then a fan pair that CONVERGES to a narrow V over 64-66 and collapses to a two_lines plane that contracts in the gated bar 67 (no tilt: the measured extent rule would cap a rotated fan at 0.36; no descent: Y is 12 steps); the crux (179.850 -> 181.013 -> 181.335) is kept verbatim; the r3 pre-hit flash is the saved word")


# ══════════════════════════════════════════════════════════════════════
# DROP 2  181.335 -> bar 76  rank 3   palette venom (c1 green, c2 pink) - TOXIC, not the build's blue
# ══════════════════════════════════════════════════════════════════════
SZ2 = [0.72, 0.76, 0.80, 0.84, 0.88, 0.92, 0.95, 0.98]
# r3 shape family - STARS & BLADES: star / four_point_star on the bass, the pentagon snaps on the crack; under the
# propeller scissor (bars 70-71) the chops are rotation-themed: pinwheel / snowflake on the bass, ring_of_triangles on
# the crack; after it the propeller comes back as a CHOP and the crack alternates the pentagon outline with its five dots
T70, T72 = tb(70), tb(72)
# P1-2: bars 72-73 are carried by the STAR (the family) at the flat cap 0.50 and chop back to the FAN as the accent
SH2 = [(tb(68), T70, {"wub": ["star", "four_point_star"], "snare": "pentagon_with_vertices"}),
       (T70, T72, {"wub": ["pinwheel", "snowflake"], "snare": "ring_of_triangles"}),
       (T72, tb(74), {"wub": ["fan", "four_point_star", "tri_blade_propeller"],
                      "snare": ["pentagon_with_vertices", "pentagon_vertices"]}),
       (tb(74), tb(77), {"wub": ["star", "four_point_star", "tri_blade_propeller"],
                         "snare": ["pentagon_with_vertices", "pentagon_vertices"]})]
# the scissor is capped by the extent rule (spin = worst dev): its stabs go DOWN from the cap
SZ2_SPIN = [0.40, 0.37, 0.34, 0.31, 0.28]
state(T(181.168), "DROP 2 scene, built BEHIND the dark window: CROSSED fans (held through beat 1), PINK, size 0.70, palette venom",
      unit="both", lit=True, pattern="fan", color="c2", size=0.70, x=0.25, y=Y_TOP, wave=0.0, flow=0.0, symmetry="crossed", palette="venom")
gesture(T(T2), "IMPACT DROP 2 (181.335, the biggest slam): WHITE crossed hit, 4 LIT frames, size 1.0", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T2 + 0.100), "+100 ms: colour snap - GREEN arrives (the build was blue/cyan/white: this is the arrival of a NEW colour); the X becomes MIRROR x 0.75 (the same bytes) for the beat-2 un-cross and the fan settles to the ride aperture 0.50 (the wub roll pumps it to 0.99)", unit="both", color="c1", symmetry="mirror", x=0.75, size=0.50)
uncross(T(tb(68, 4)), "beat 2: UN-CROSS over one beat (0.40 span; mirror at t0, one both-ramp: L 0.75 -> 0.35 while R 0.25 -> 0.65, no bounce, no jump)", beats=1.0, span=0.40,
        land_label="beat 3: the un-cross lands - MIRROR x 0.35 (the ramp's end)")
size_stab(T(on("wub", 68, 0.9)), "tick: wub 9 (slot 0.9) under the X", 0.93, 150, [0, 1, 5], onsets="wub")
size_stab(T(on("wub", 68, 5.5)), "tick: wub x (slot 5.5)", 0.97, 150, [0, 1, 5], onsets="wub")
size_stab(T(on("wub", 68, 6.8)), "tick: wub x (slot 6.8)", 0.99, 150, [0, 1, 5], onsets="wub")
gesture(T(on("wub", 68, 8.2)), "beat 3 word (r3): L SOLO on the first wub of the pair (R dark half a beat) - bar 68 has no snare, so the stab is an alternation", "solo", unit="L", beats=0.5)
size_stab(T(on("wub", 68, 8.2)), "tick: wub 7 (slot 8.2) - on L alone", 0.81, 150, [0, 1, 5], onsets="wub")
gesture(T(on("wub", 68, 10.8)), "... R SOLO on the wub at 10.8 (L dark half a beat)", "solo", unit="R", beats=0.5)
size_stab(T(on("wub", 68, 10.8)), "tick: wub x (slot 10.8) - on R alone", 0.965, 150, [0, 1, 5], onsets="wub")
yflip_cut(T(on("wub", 68, 12.2)), "beat 4 word (T6): YFLIP CUT on the wub - the picture flips to the black stab (CH12 verified; v2.1's x-jump substitute is gone)", 1, 300, onsets="wub")
size_stab(T(on("wub", 68, 12.2)), "tick: wub 7 (slot 12.2) with the flip", 0.825, 150, [0, 1, 5], onsets="wub")
pchop(T(on("wub", 68, 9.4)), "bar 1 (r3): SHAPE CHOP fan -> STAR (geo 96) on the wub at 9.4 - the drop's family announced in bar 1", "star", 167, onsets="wub")
black(T(on("wub", 68, 14.1)), "and-of-4: BLACK STAB (3 frames) on the wub")
size_stab(T(on("wub", 68, 14.1)), "tick: wub x (slot 14.1) under the black", 0.945, 150, [0, 1, 5], onsets="wub")
pchop(T(on("wub", 68, 15.96)), "bar 1 (r3): the pickup wub into bar 2 (slot 15.96) - SHAPE CHOP fan -> FOUR-POINT STAR (the family's second star) for a 16th", "four_point_star", 167, onsets="wub")
bar1_bed(T2, "drop2", "down_matrix", "shockwave", pal="aurora")
state(T(on("wub", 69, 2.1)), "statement bar 2: CARRIER A on the first bass note - fans wide (x 0.25) down at y 0.70 at the ride aperture 0.35 (the cap there: every star chop inherits a safe size), green", unit="both", x=0.25, size=RIDE_AP, y=Y_RIDE, color="c1")
wipe(T(on("wub", 69, 8.5)), "gesture bar 2: WIPE-THROUGH at the measured 0.6 span on the wub - the fans travel through each other, L to house right, R to house left (replaces the flyover)", beats=1.0, span=0.6)
black(T(on("kick", 69, 13.19)), "bar 2: black stab (3 frames) on the kick at 13.2 hides the wipe's snap back")
state(T(on("kick", 70, 0.7)), "statement bars 70-71: CARRIER C - the SCISSOR on the TRI-BLADE PROPELLER (geo 160; a spinning propeller reads as rotation where a spinning fan does not): opposed spin 0.10 at the TOP of the band, size 0.50 = worst_dev_size_cap(1.0, 1.0) so the extent rule never pumps it (L14; P2-2: 11 bytes more than at y 0.92) - the r3 hero; bed ducks", unit="both",
      symmetry="opposed", pattern="tri_blade_propeller", spin={"v": 0.10, "ccw": False}, size=0.50, x=0.30, y=Y_TOP)
burst(T(on("snare", 70, 8)), "gesture bar 3: 8 Hz stab on the snare under the scissor")
gesture(T(on("wub", 70, 5.53)), "bar 3: R SOLO on the wub at 5.53 (L dark a third of a beat) under the scissor", "solo", unit="R", beats=0.34)
wipe(T(on("snare", 71, 8)), "gesture bar 4: WIPE-THROUGH - the spinning propellers travel through each other (0.5 span; L to house right, R to house left)", beats=1.0, span=0.5)
black(T(on("snare", 71, 12)), "bar 4 beat 4: black stab hides the wipe's snap back")
gesture(T(on("snare", 71, 14.65)), "bar 4: PINK stab (4 frames) on the pushed snare (slot 14.65)", "color_snap", color="c2", frames=4)
state(T(on("kick", 72, 0)), "statement bars 5-6: COLOUR EVENT - PINK; MIRROR, spin off, CARRIER B = the STAR (geo 96, the family as the carrier for two bars, P1-2) at the flat cap 0.50, x 0.22; the bass chops back to the FAN as the accent and the stabs go DOWN from the cap", unit="both",
      symmetry="mirror", pattern="star", spin={"v": 0.0, "ccw": False}, size=0.50, x=0.22, y=Y_TOP, color="c2")
# P1-4: the r3 two-colour ride gets its L/R SPLIT - L green for 2 beats in 4 against R pink, bars 72-73 (as 1B's bars 38-39
# and 2B's 78-79 do); offset to beats 2-3 so it is not 1B's phrase
pattern(B(72), "r3 L/R SPLIT FLIP: L goes GREEN for 2 beats in every 4 against R pink (T4, per 2 beats) - bars 72-73 (the biggest drop had no colour split)", "lasers", 1, 2,
        {"color": {"unit": "L", "tokens": {"a": "c1"}, "steps": "....a-------...."}})
gesture(T(on("kick", 72, 4)), "gesture bar 5: STAIRS - the stars scan 0.06 -> 0.66 over 2 beats (0.6 span)", "stairs", beats=2.0, steps=8, **{"from": 0.06, "to": 0.66})
gesture(T(on("snare", 73, 15)), "bar 6: GREEN stab (4 frames, both heads) on the pushed snare at 15 - the r3 two-colour ride answers two split bars with green before the hero X", "color_snap", color="c1", frames=4)
SW2 = on("kick", 74, 0) - 0.02
swap_window(SW2, 0.680, tb(74, 3.55), "HERO bars 74-75 (inside the dark): the CROSSED X on the WIDE FAN (geo 158), green, at the hero height 0.85 at the ride aperture 0.41 (flat: the bass pumps it to 0.98) - the downbeat is dark, the X slams on the 2",
            pattern="wide_fan", symmetry="crossed", x=0.25, size=HERO_AP, y=Y_HERO, color="c1")
burst(T(on("snare", 74, 8)), "gesture bar 7: hero-bar snare stab, 8 Hz")
for _k, (_ln, _sl) in enumerate((("snare", 11.12), ("snare", 13.75))):
    gesture(T(on(_ln, 74, _sl)), "RIDE PULSE (r3, %d of 2): FAN BOUNCE on the %s at slot %.2f - the CROSSED X on the wide fan snaps from y 0.85 to 0.35 and climbs back over an eighth. Y is room space under every symmetry (there is no sym_pair_y), so the crossed hero keeps its X while the beat goes vertical" % (_k + 1, _ln, _sl),
            "fan_bounce", to=0.35, beats=0.5, steps=5)
black(T(on("kick", 74, 16)), "bar 7: black stab on the last kick before the break")
FRZ2 = 200.477
# P1-3 (c): the wub at 200.069 (bar 75 slot 0.4) was unanswered - 0.48 s idle before the licensed freeze; the aperture takes it
size_stab(T(on("wub", 75, 0.4)), "bar 75: the last bass note before the vocal break (200.069) - aperture stab on the hero X, so the freeze starts on a hit, not after a hole", 0.92, 150, [0, 1, 5], onsets="wub")
gesture(T(FRZ2), "FREEZE: the vocal break inside drop 2 (200.477) - the diagnosis's dead laser_dark becomes a real freeze, 0.82 s; the snare fill pulls the beams back", "freeze", beats=(201.30 - FRZ2) / BEAT)
W = emit_ride("drop2", tb(69), FRZ2, sizes=SZ2,
              x_busy=[(on("wub", 69, 8.5), on("kick", 69, 13.19)), (on("snare", 71, 8), tb(71, 12)), (on("kick", 72, 4), tb(72, 12))],
              quiet_kick=0.45, quiet_wub=0.60, gate_start=0, budget=48, snare_cycle="xcpxc", punch=(0.18, -0.18, 0.22, -0.15, -0.20),
              gate_busy=[(on("snare", 70, 8), on("snare", 70, 8) + 0.40), (on("snare", 74, 8), on("snare", 74, 8) + 0.40)],
              dark_spans=[(SW2, SW2 + 0.68)], shapes=SH2, wub_cycle="sp",
              size_override=[(T70, T72, SZ2_SPIN), (T72, SW2, SZ_DN8)])
emit_rests("drop2", tb(69), tb(73), W, solo_first="L", prefer_solo=True, avoid=[(SW2 - 0.1, SW2 + 0.8)])
W = emit_ride("drop2-fill", 201.30, 202.20, sizes=SZ2, x_busy=[], gate_start=0, shapes=SH2, wub_cycle="ps", snare_cycle="pc")
lstep(T(202.20), "VOID before 2B: the beams hold their breath (202.20 -> 202.728, 2 sixteenths+), ending AT the dragged slam (the white hit re-lights); the 2B scene is built inside it on the bar line, so the void is the music's own last gap", "lit", 0, 528)
accent(T(202.501), "KEEPER 202.501: the pickup 16th - the ceiling answers while the beams are out (0.3 s, so the pickup + slam pops stay inside one 0.6 s exemption)", "white_pop", ["ceiling"], 300)
dim_state(T(202.20), "movers", 0.0, "VOID before 2B: movers dark (state)")
dim_state(T(202.20), "triangle", 0.0, "VOID before 2B: triangle dark (state)")
dim_state(T(202.20), "ceiling", 0.0, "VOID before 2B: ceiling dark (state) - the 202.501 pop is the exemption")
ride_bed(69, 1)
hero(70, 2, "SCISSOR hero bars 70-71", sparse=True)
ride_bed(72, 2)
hero(74, 2, "hero X bars 74-75", led="starfield", sparse=True)
cue(B(72), "bed: movers centre bloom for the two-colour ride", "movers", "program", {"name": "center_bloom"})
cue(B(72), "bed: ceiling beat_bloom (program change every <= 4 bars)", "ceiling", "program", {"name": "beat_bloom"})
pattern(T(200.477), "bed: the vocal break - the ceiling takes the snare fill the lasers froze on (one fast voice)", "ceiling", 1, 1,
        {"dim": {"base": 0.08, "hit": 0.25, "steps": "....x_.........."}})
plan(68, section="drop2 (r3)", statement="scene CROSSED pink fans (behind the gate; the void ends AT the slam) -> pre-hit flash 180.45 -> WHITE crossed 4 LIT fr at 181.335 -> GREEN +100 ms -> un-cross beat 2 (mirror at t0, one both-ramp) -> mirror x 0.35 beat 3",
     ticks="hand-authored ON the wub roll: slots 0.9, 5.5, 6.8, 8.2 (L solo), 9.4 (SHAPE CHOP fan -> star), 10.8 (R solo), 12.2 (yflip cut), 14.1 (black), 15.96 (the pickup: SHAPE CHOP fan -> four_point_star)",
     gestures="white_hit, UN-CROSS, L/R SOLO alternation on the wub pair (beat 3 - the r3 word; bar 68 has no snare), YFLIP CUT (beat 4), black stab 3 fr (and-of-4)",
     bed="MOVERS OFF for the whole drop (v2.4: r3's choice - the biggest slam of the show lands with the wash gone) - down_matrix + pose auto still run, heads moving in 100 % of frames at dim 0.0; ceiling WHITE POP + shockwave, rests 0.10; triangle 0.25; hue aurora",
     why="Rank 3: the pre-hit flash, the held cross and the solo alternation - strictly more events and primitives than 1B; GREEN out of a blue build is the arrival of colour")
for b in range(69, 76):
    plan(b, section="drop2 (r3)",
         statement={69: "CARRIER A: fans wide (x 0.25) at y 0.70 at the ride aperture 0.35, green", 70: "CARRIER C: the PROPELLER SCISSOR (tri_blade_propeller, opposed spin 0.10, size 0.50 = the cap at the top of the band), bed 0.10", 72: "PINK (colour event); CARRIER B: the STAR (geo 96) at the flat cap 0.50 at the top, x 0.22; L green / R pink split per 2 beats", 73: "stars held; the split flips",
                    74: "HERO: CROSSED X on the WIDE FAN (swap in the dark downbeat) at y 0.85 (0.41), the bass pumps it, bed 0.10 + the r3 RIDE PULSE on the back half"}.get(b, "held"),
         ticks=("every unanswered cluster on the sound: wub -> size (8 levels) or, every other bass note, a SHAPE CHOP star <-> four_point_star (under the scissor: pinwheel <-> snowflake; on the star carrier of 72-73: FAN / four_point_star / propeller, the stabs DOWN from the cap; every carrier sits at its height's cap - the stars / the scissor 0.50 at the top, the fans 0.35 at y 0.70, the hero X 0.41 at 0.85 - so every chop inherits a size under the flat cap); snare -> chop (3 fr) / punch / PENTAGON snap (outline / five dots alternating; ring_of_triangles under the scissor); kick -> x punch >= 0.15" if b < 75 else "the 200.069 wub answered by the aperture, ticks to 200.477, FREEZE 0.82 s, the snare fill pulls the beams back (201.3-202.2)"),
         gestures={69: "WIPE-THROUGH 0.6 (wub 8.5; L right, R left, through each other) + black stab", 70: "8 Hz stab, R solo (5.53)", 71: "WIPE-THROUGH 0.5 (beat 3) + black stab (beat 4), pink stab (14.65)", 72: "STAIRS 0.06 -> 0.66; L/R colour split", 73: "GREEN stab (snare 15); the split", 74: "8 Hz stab, black stab (last kick)",
                   75: "FREEZE 200.477; VOID 202.20 (bed dark as state); pickup pop 202.501 (ceiling)"}.get(b, "-") + (" · rest in the gap" if b < 75 else ""),
         bed=("bed DUCKED (state) under the scissor" if b in (70, 71) else "bed DUCKED (state) under the hero X" if b in (74, 75) else "movers DIP chase (3-beat cycle) + down_matrix/center_bloom; ceiling rests 0.10, follows the LEAD; triangle heartbeat"),
         why={70: "the scissor is the between-drops wow, reserved for rank 3 - on the PROPELLER, which reads as rotation, sized to worst_dev_size_cap (a spin is dev 1.0 on every frame: 0.50 at the top of the band; v2.1's 0.66 fan rendered at 0.29); the bed ducks so the blades read", 71: "bar 4 = the wipe, through the scissor", 72: "carrier order rotated vs drop 1; the FAMILY carries (P1-2): two bars of stars at the cap with the fan as the accent; the 4-bar colour event: PINK after four bars of green, now with the L/R split the biggest drop was missing (P1-4: green 68-71, pink/green split 72-73, green X 74)",
              74: "hero X before the break, on the WIDE fan (the drop's pattern swap) - the dark downbeat makes the X an arrival on the 2", 75: "speech break: freeze, the fill as the pickup, then the void the dragged slam needs"}.get(b, "ride: change something every 2 bars"))


# ══════════════════════════════════════════════════════════════════════
# DROP 2B  bar 76 (202.663) / slam 202.728  rank 4   palette inferno (c1 red, c2 yellow) - the RED callback
# ══════════════════════════════════════════════════════════════════════
T2B = 202.728
SZ2B = [0.71, 0.75, 0.79, 0.83, 0.87, 0.90, 0.93, 0.96, 0.99]
# r4 shape family - THE CIRCLES (the callback to the ring the show opened on): three circle variants on the bass,
# two vertex polygons alternating on the crack - the widest vocabulary of the four drops
SH2B = {"wub": ["segmented_circle", "squiggly_circle", "dashed_elipse", "flower"], "snare": ["hexagon_with_vertices", "octagon_with_vertices"]}
# P1-2: bars 77-78 are carried by the SEGMENTED CIRCLE (the family) at the cap; the bass chops back to the FAN
SH2B_SEG = {"wub": ["fan", "squiggly_circle", "dashed_elipse", "flower"], "snare": ["hexagon_with_vertices", "octagon_with_vertices"]}
# P1-4: over the FLOWER carrier of bars 81-82 the bass chops back to the FAN
SH2B_FLOWER = {"wub": ["fan", "segmented_circle", "dashed_elipse"], "snare": ["hexagon_with_vertices", "octagon_with_vertices"]}
# P0-2 (as 1B): the white hit lands on the flat WIDE FAN at 1.0; the ELLIPSE BLOOM follows at +100 ms at the cap 0.50
state(B(76), "DROP 2B scene, built behind the void: CROSSED WIDE FAN (geo 158), yellow, size 0.80 - the white hit lands on the flat fan; the ELLIPSE BLOOM follows it at the cap - palette inferno",
      unit="both", lit=True, pattern="wide_fan", color="c2", size=0.80, x=0.25, y=Y_TOP, wave=0.0, flow=0.0, symmetry="crossed", palette="inferno")
gesture(T(T2B), "KEEPER 202.728: DROP 2B - the DRAGGED slam, 65 ms behind bar 76, WHITE crossed hit ON THE SOUND", "white_hit", frames=4, crossed=True, size=1.0)
state(T(T2B + 0.100), "+100 ms: colour snap - RED (the callback to drop 1's arrival) and the ELLIPSE BLOOM: two rings (geo 0) crossed at the flat cap 0.50, top of the band (a same-class swap in the light); the X as MIRROR x 0.75 (the same bytes) for the un-cross on the syncopated snare", unit="both", color="c1", pattern="ellipse", size=0.50, symmetry="mirror", x=0.75)
uncross(T(on("snare", 76, 4.6)), "beat 2 (on the syncopated snare 4.59): UN-CROSS over one beat (0.40; mirror at t0, one both-ramp - L 0.75 -> 0.35, R 0.25 -> 0.65)", beats=1.0, span=0.40,
        land_label="the un-cross lands on the and-of-3: MIRROR x 0.35 (the ramp's end); the canon statement follows on the snare")
burst(T(on("snare", 76, 4.6)), "tick: kick x + snare x (slot 4.6) - the FIRST 8 Hz stab, on the syncopated snare")
pchop(T(on("snare", 76, 4.6)), "bar 1 (r4): HEXAGON SNAP (hexagon_with_vertices) under the first burst - the strobe strobes a polygon", "hexagon_with_vertices", 167, onsets="snare")
size_stab(T(on("wub", 76, 6.1)), "tick: wub x (slot 6.1) - the rings contract (down from the cap)", 0.28, 150, [0, 1, 5], onsets="wub")
lstep(T(on("kick", 76, 6.5)), "tick: kick 7 (slot 6.5) - a chop on L (x is the un-cross's)", "gate", "chop", 50, unit="L", onsets="kick")
size_stab(T(on("wub", 76, 7.5)), "tick: wub x (slot 7.5)", 0.25, 150, [0, 1, 5], onsets="wub")
state(T(on("snare", 76, 8.8)), "beat 3 (on the second syncopated snare): CANON from here (r4: R replays L an 8th late), x 0.35", unit="both", symmetry="canon", canon_offset="1/8", x=0.35)
burst(T(on("snare", 76, 8.8)), "tick: kick x + snare x (slot 8.8) - the SECOND 8 Hz stab")
pchop(T(on("snare", 76, 8.8)), "bar 1 (r4): OCTAGON SNAP (octagon_with_vertices) under the second burst - the second strobe strobes the other polygon", "octagon_with_vertices", 167, onsets="snare")
gesture(T(on("snare", 76, 8.8)), "tick: YELLOW stab (4 frames) under the second gate stab", "color_snap", color="c2", frames=4)
size_stab(T(on("wub", 76, 10.3)), "tick: wub x (slot 10.3)", 0.31, 150, [0, 1, 5], onsets="wub")
state(T(on("kick", 76, 10.8)), "split on the kick (slot 10.8): L yellow against R red", unit="L", color="c2")
size_stab(T(on("wub", 76, 11.7)), "tick: wub x (slot 11.7)", 0.27, 150, [0, 1, 5], onsets="wub")
yflip_cut(T(on("snare", 76, 13.05)), "beat 4 word (T6, on the snare 13.05): YFLIP CUT - the picture flips until the ghost kick's black stab flips it back (v2.1's x jump + flip-back substitute is gone)", 1,
          round((on("kick", 76, 14.3) - on("snare", 76, 13.05)) * 1000.0, 1), onsets="snare")
pchop(T(on("wub", 76, 3.4)), "bar 1 (r4): SHAPE CHOP ellipse -> SEGMENTED CIRCLE (the user's 4-arc ring, geo 212) on the first wub - the circle family announced, held to the 4.6 snap (one switch)", "segmented_circle", round((on("snare", 76, 4.6) - on("wub", 76, 3.4)) * 1000.0, 1), onsets="wub")
black(T(on("kick", 76, 14.3)), "and-of-4: BLACK STAB (3 frames) on the ghost kick")
size_stab(T(on("wub", 76, 15.3)), "tick: wub x (slot 15.3)", 0.24, 150, [0, 1, 5], onsets="wub")
bar1_bed(T2B, "drop2b", "prism_rake", "shockwave", pal="ember", pop_ms=340)
state(T(on("snare", 77, 1.3)), "statement bars 2-3 (on the pushed snare): CANON holds; the rings become SEGMENTED CIRCLES (geo 212, the user's 4-arc ring - the FAMILY as the carrier for two bars, P1-2) at the cap 0.50 at the top, x 0.30, red both; the bass chops back to the FAN as the accent", unit="both", pattern="segmented_circle", size=0.50, color="c1", x=0.30, y=Y_TOP)
burst(T(on("snare", 77, 5.5)), "gesture bar 2: 8 Hz stab on the syncopated snare (slot 5.5)")
black(T(on("kick", 77, 14.03)), "bar 2: black stab on the kick at 14.03")
gesture(T(on("wub", 77, 7.03)), "bar 2: YELLOW stab on the wub at 7.03 (both heads, 4 frames)", "color_snap", color="c2", frames=4)
pattern(B(78), "r4 L/R SPLIT FLIP: L goes yellow for 2 beats in 4 against R red - bars 78-79 (the 4-bar colour event)", "lasers", 1, 2,
        {"color": {"unit": "L", "tokens": {"a": "c2"}, "steps": "........a-------"}})
pchop(T(on("snare", 78, 2.25)), "gesture bar 3 (r4): SHAPE HOLD - the circles open into the FAN PAIR for two beats on the snare, under canon (the inverse of v2.2: the fan is the accent now; replaces the flyover)", "fan", 1333, onsets="snare")
gesture(T(on("snare", 78, 6.46)), "bar 3: L SOLO on the snare at 6.46 (R dark a third of a beat)", "solo", unit="L", beats=0.34)
SW2B = on("snare", 78, 14.94)
swap_window(SW2B, 0.700, tb(79, 2.75), "statement bar 4 (inside the dark, the music's own gap): the FINER DASHED-LINE FAN (edge 52 - the beam-fan family, flat: the full stabs return, up to 0.99) down at y 0.70 at the ride aperture 0.35, still canon, x 0.34, yellow - lands on the bar-79 kick at slot 3.1",
            pattern="finer_dashed_line_fan", x=0.34, color="c2", y=Y_RIDE, size=RIDE_AP)
wipe(T(on("snare", 79, 7.4)), "gesture bar 4: WIPE-THROUGH on the snare (slot 7.4) - the pair travels through each other at the measured 0.6 span (L right, R left an 8th late under canon)", beats=1.0, span=0.6)
black(T(on("snare", 79, 11.66)), "bar 4: black stab on the snare hides the snap back")
burst(T(on("snare", 79, 13.85)), "bar 4: 8 Hz stab on the snare at 13.85 into bar 80")
burst(T(on("snare", 80, 1.3)), "gesture bar 5: 8 Hz stab on the bar-80 double snare")
lstep(T(214.73), "REST bar 80: both heads out 345 ms in the music's own gap (214.72-215.42, bar 80 beats 2-3)", "lit", 0, 345)
state(T(215.30), "statement bar 5 (after the rest): CARRIER A' callback - the FANS (edge 51) at the ride aperture 0.35, y 0.70, with the SEG-32 GRADIENT flowing (the finest bank the fixture has, bench-verified), still canon, x 0.26 - on beat 3.5 of bar 80",
      unit="both", pattern="fan", color="seg32", flow=0.28, size=RIDE_AP, y=Y_RIDE, x=0.26)
# P1-4 (critic_ot_v3): drop2b's last five bars were all the same edge-51
# carrier - fan family 64 % of the drop, the CIRCLES one bar - which is the
# inversion v2.2r fixed everywhere except the finale. Bars 81 and 82 now
# belong to the FLOWER (geo 48, the family's fourth shape and the one the
# show has never carried) at the flat cap 0.50 at the top of the band, and
# the bass chops BACK to the fan. Same extent family (extent_family folds
# `tall` into `fanlike`), so the swap is legal in the light.
T81F = on("kick", 81, 0.8)
T82H = on("kick", 82, 10.2)
state(T(T81F), "statement bars 6-7 (P1-4): the gradient fans become the FLOWER (geo 48) at the flat cap 0.50, at the TOP of the band - the CIRCLES family carries two bars of the finale and the fan becomes the accent, the same inversion that fixed the other three drops; x 0.30 (position every 2 bars)", unit="both", pattern="flower", size=cap_size(Y_TOP), y=Y_TOP, x=0.30)
gesture(T(on("kick", 81, 0.8)), "gesture bar 6: REVERSE STAIRS - the gradient fans walk OUT 0.68 -> 0.08 over 2 beats (the counter-move to bar 8's walk in; v2.1's counter angle sweep would cap the fan at 0.36 under the measured extent rule)", "stairs", beats=2.0, steps=8, **{"from": 0.68, "to": 0.08})
burst(T(on("snare", 81, 9.3)), "gesture bar 6: 8 Hz stab on the snare")
SW2B2 = on("snare", 82, 6) + 0.02
lstep(T(SW2B2), "REST bar 82: both heads out 345 ms in the music's own gap (6.0 -> 10.2)", "lit", 0, 345)
state(T(T82H), "HERO bars 82-83 (on the kick after the rest): the flower opens back into the gradient FANS at x 0.22, the hero height 0.85 at the aperture 0.41, flat - wide under the duck", unit="both", pattern="fan", x=0.22, size=HERO_AP, y=Y_HERO)
# r4's pulse is TWO bounces, not four, and it is a HARD budget decision, not
# a taste one: drop2b sits AT L4's 12.00 laser/bar cap (115 of a possible
# 113.7 with four), its ride refuses to shed another tick without opening a
# hole, and the drops keep what the user approved. Two on the half-bar it is
# - authored as separate `fan_bounce` cues rather than `fan_bounce_x4` so
# `laser_instants` sees each one and the ride deletes the tick it replaces.
for _b16 in (0, 8):
    gesture(T(tb(83, _b16)), "RIDE PULSE (r4, %d of 2): FAN BOUNCE on beat %d of the last full bar of the last drop - the gradient fans snap from y 0.85 to 0.35 and climb back over an eighth (12 bytes of CH14 at 1.13 B/frame), under the stairs walking x" % (_b16 // 4 + 1, _b16 // 4 + 1),
            "fan_bounce", to=0.35, beats=0.5, steps=5)
black(T(on("snare", 82, 14.47)), "bar 7: black stab on the pushed snare")
gesture(T(on("wub", 83, 1.40)), "gesture bar 8 (on the wub at 1.40): STAIRS - the gradient fans scan 0.08 -> 0.68 over 2 beats (0.6 span)", "stairs", beats=2.0, steps=8, **{"from": 0.08, "to": 0.68})
black(T(on("snare", 83, 15.42)), "bar 8: black stab on the last 8th before the exit")
burst(T(on("snare", 83, 11.19)), "bar 8: 8 Hz stab on the snare at 11.19")
gesture(T(on("wub", 83, 4.22)), "bar 8: YELLOW stab (4 frames) on the wub at 4.22, over the gradient", "color_snap", color="c2", frames=4)
state(B(84), "statement: the EXIT - mirror, RED, size 0.50, low (y 0.60: the fans come down with the music), the gradient stops (the fans stay - no pattern change without a dark)", unit="both", symmetry="mirror", color="c1", flow=0.0, size=0.50, x=0.28, y=Y_FLAT)
for k, (lane, slot) in enumerate((("snare", 0.83), ("wub", 3.08), ("snare", 5.08), ("kick", 8.06))):
    black(T(on(lane, 84, slot)), "r4 FOUR-STAB EXIT %d/4: 3-frame cut on the %s (bar 84 slot %.1f)" % (k + 1, lane, slot))
# P1-3 (b): each aperture step HOLDS to the next one (env [0, hold, 1]) so the exit CONTRACTS 0.50 -> 0.44 -> 0.40 ->
# 0.32 -> 0.28 instead of bouncing back to 0.50 after 120 ms; the last step holds to the last 8th, where a 3-frame
# black cuts it (the brief's "4 quarter stabs then BLACK on the last 8th") and the bar-85 statement (0.24) narrows
# under the voice. The last beat and a half of the last drop is no longer a static fan pair at 0.50.
_EXIT_T = [on(l, 84, sl) for l, sl in (("snare", 2.24), ("snare", 3.65), ("wub", 6.47), ("kick", 8.98))] + [tb(85)]
for k, (lane, sz) in enumerate((("snare", 0.44), ("snare", 0.40), ("wub", 0.32), ("kick", 0.28))):
    _d = _EXIT_T[k + 1] - _EXIT_T[k]          # the steps TOUCH (L5 allows it): no frame of the 0.50 base between them
    _fr = int(_d / 0.025) + 2                  # the hold outlasts the step: no release frame either
    size_stab(T(_EXIT_T[k]), "exit ladder %d/4: the aperture steps down to %.2f and HOLDS to the next step (%.0f ms)%s" % (k + 1, sz, _d * 1000, " - through the black stab to the bar-85 statement" if k == 3 else ""),
              sz, round(_d * 1000.0, 1), [0, _fr, 0], onsets=lane)
black(B(84, 14), "exit: BLACK STAB (3 frames) on the last 8th of the last drop (226.33) after the held ladder; bar 85's statement narrows to 0.24 under the voice")
W = emit_ride("drop2b", tb(77), tb(84), sizes=SZ2B,
              x_busy=[(on("snare", 79, 7.4), tb(79, 11.6)), (on("kick", 81, 0.8), tb(81, 9)), (on("wub", 83, 1.40), tb(83, 9.6))],
              quiet_kick=0.30, quiet_wub=0.35, gate_start=1, budget=52, snare_cycle="cxpcxp", punch=(0.18, -0.18, 0.22, -0.15, -0.20, 0.16),
              dark_spans=[(SW2B, SW2B + 0.70), (214.73, 215.08), (SW2B2, SW2B2 + 0.345)],
              gate_busy=[(on("snare", b_, s_), on("snare", b_, s_) + 0.40) for b_, s_ in ((77, 5.5), (79, 13.85), (80, 1.3), (81, 9.3), (83, 11.19))],
              shapes=[(tb(77), SW2B, SH2B_SEG), (SW2B, T81F, SH2B), (T81F, T82H, SH2B_FLOWER), (T82H, tb(85), SH2B)], wub_cycle="sppsp",
              size_override=[(tb(77), SW2B, SZ_DN9), (T81F, T82H, SZ_DN9)])
emit_rests("drop2b", tb(77), tb(85), W, solo_first="R", prefer_solo=True, avoid=[(SW2B - 0.1, SW2B + 0.8), (214.60, 215.50), (SW2B2 - 0.1, SW2B2 + 0.5), (tb(84) - 0.1, tb(85) + 0.1)])
state(B(85), "bar 85 (226.662): the outro speech begins over the tail - the beams narrow to 0.24", unit="both", size=0.24)
size_stab(T(on("kick", 85, 2)), "the last two kicks under the voice (226.99)", 0.36, 150, [0, 1, 5], onsets="kick")
size_stab(T(on("kick", 85, 5)), "... and 227.46", 0.32, 150, [0, 1, 5], onsets="kick")
T88 = tb(88)
lstep(T(227.950), "KEEPER 227.950: the music falls away under the voice - the lasers fall with it (dark until bar 88)", "lit", 0, round((T88 - 227.950 + 0.03) * 1000.0, 1))
ride_bed(77, 5, follow="lead")
hero(82, 2, "under the gradient callback", led="row_tide")
cue(B(80), "bed drop2b SILHOUETTE: the PRISM hands over to the SCATTER under the gradient (r4 runs prism -> scatter, the mirror of r2's scatter -> prism; P1-1: scatter_chase's gobo is open, so the contrast between the two halves is motion and prism, not gobo)", "movers", "program", {"name": "scatter_chase"})
cue(B(80), "bed: ceiling depth_wave (program change every <= 4 bars)", "ceiling", "program", {"name": "depth_wave"})
pattern(B(84), "bed: exit - movers decay with the last hits", "movers", 1, 1, {"dim": {"base": 0.04, "hit": 0.22, "steps": ".x.8.6..4......."}})
pattern(B(84), "bed: exit - ceiling decays", "ceiling", 1, 1, {"dim": {"base": 0.04, "hit": 0.20, "steps": ".x...6..3......."}})
pattern(B(84), "bed: exit - triangle decays", "triangle", 1, 1, {"dim": {"base": 0.03, "hit": 0.20, "steps": ".x......4......."}})
plan(76, section="drop2b (r4)", statement="scene: CROSSED yellow WIDE FAN (behind the void; the void ends AT the slam) -> WHITE crossed 4 LIT fr ON THE SOUND 202.728 on the flat fan -> RED + the ELLIPSE BLOOM at +100 ms (two rings at the cap 0.50) -> un-cross on the syncopated snare (4.6; mirror at t0, one both-ramp) -> CANON from the second snare (8.8) -> L yellow split (10.8)",
     ticks="hand-authored ON the syncopated kick/wub/snare: slots 3.4 (SHAPE CHOP ellipse -> segmented_circle), 4.6 (burst + hexagon snap), 6.1, 6.5 (chop), 7.5, 8.8 (burst + octagon snap + yellow), 10.3, 11.7, 13.05 (yflip cut), 14.3 (black flips it back), 15.3 - the bass stabs contract the rings from the cap",
     gestures="white_hit, UN-CROSS, TWO 8 Hz stabs on the syncopated snares, yellow stab, YFLIP CUT to the black stab",
     bed="MOVERS SILHOUETTE 0.04 for the whole drop (r4's choice) with the PRISM first - prism_rake (h.set_prism(True, rotate=0.3) on every front head; booth CH-PRISM 166, mid 216 inverted, 0 banned-band frames) to bar 80, then the SCATTER (scatter_chase, gobo OPEN - P1-1): the mirror of r2's scatter-then-prism; ceiling WHITE POP + shockwave (the 202.501 pickup pop was the call), rests 0.10; triangle 0.25; hue ember",
     why="Rank 4: the hit is authored to the dragged onset, not the grid; the canon begins inside bar 1; two real bursts on the syncopation; more events and primitives than drop 2")
for b in range(77, 86):
    plan(b, section="drop2b (r4)",
         statement={77: "CANON holds; CARRIER B: SEGMENTED CIRCLES (geo 212) at the cap 0.50 at the top for bars 2-3 (x 0.30), red - the family carries, the fan is the chop", 78: "segmented circles held; L yellow 2 beats in 4 against R red (78-79, the colour event)", 79: "FINER DASHED-LINE FAN canon x 0.34 at y 0.70 (0.35), yellow (swap in the dark)", 80: "beat 3.5: CARRIER A' callback - fans + SEG-32 gradient at y 0.70, the ride aperture 0.35 (change hidden in the 214.7 gap)",
                    81: "P1-4 the CIRCLES CARRY: the gradient fans become the FLOWER (geo 48) at the flat cap 0.50 at the TOP of the band for bars 81-82, x 0.30 - and the bass chops BACK to the fan", 82: "HERO (from the kick at 10.2): the flower opens back into the gradient fans, wide (x 0.22) at y 0.85 (0.41), bed 0.10", 84: "EXIT (y 0.60): mirror red 0.50 -> the ladder 0.44 / 0.40 / 0.32 / 0.28 HOLDS -> black stab on the last 8th", 85: "226.662 the voice: beams narrow to 0.24; 227.950 CUT"}.get(b, "held"),
         ticks=("every unanswered cluster on the sound: wub -> size (9 levels; DOWN from the cap on the circle carrier of 77-78) or, three bass notes in five, a SHAPE CHOP through the circle family (segmented_circle / squiggly_circle / dashed_elipse / flower; on the circle carrier: FAN / squiggly / dashed / flower); snare -> chop (3 fr) / punch / HEXAGON or OCTAGON snap; kick -> x punch >= 0.15 - R an 8th late under canon; every carrier sits at its height's cap (the circles 0.50 at the top, the fans 0.35 at y 0.70, the hero 0.41 at 0.85) so every chop inherits a size under the flat cap" if b < 84 else
                "THE FOUR-STAB EXIT: 3-frame cuts on the music's last four hits, the aperture stepping DOWN and HOLDING between them (0.44 / 0.40 / 0.32 / 0.28), then the black on the last 8th" if b == 84 else "two last kicks as small stabs"),
         gestures={77: "8 Hz stab (slot 5.5), yellow stab (wub 7.03), black stab (kick 14.03)", 78: "SHAPE HOLD: the FAN PAIR for 2 beats (snare 2.25) - the accent on the circle carrier, L solo (6.46), hiding window from the snare 14.94", 79: "WIPE-THROUGH 0.6 (slot 7.4; L right, R left an 8th late) + black stab, 8 Hz stab (13.85)", 80: "8 Hz stab (the double snare), rest in the gap (214.73)", 81: "REVERSE STAIRS 0.68 -> 0.08, 8 Hz stab",
                   82: "rest in the gap, black stab", 83: "RIDE PULSE (r4): FAN BOUNCE on beats 1 and 3 - y 0.85 -> 0.35 and back over an eighth, under the stairs walking x · STAIRS 0.08 -> 0.68 (wub 1.40), yellow stab (wub 4.22), 8 Hz stab (11.19), black stab (last 8th)", 84: "THE EXIT (4 cuts + the held 4-step ladder + the black on the last 8th)", 85: "the cut at 227.950 (KEEPER)"}.get(b, "-") + (" · rest in the gap" if b < 83 else ""),
         bed=("bed DUCKED (state) under the gradient" if b in (82, 83) else "decays with the music" if b >= 84 else "movers DIP chase (3-beat cycle) + ballyhoo/prism_rake; ceiling rests 0.10, follows the LEAD; triangle heartbeat"),
         why={77: "canon for 8 bars is the r4 reserved word - on a triplet-leaning syncopated section the echo IS the rhythm; the circle family (four shapes, two polygons) is the widest chop vocabulary of the four drops and it CARRIES bars 2-3 (P1-2), the fan the accent", 78: "the shape hold replaces the flyover (Y is 12 steps); the circle callback to the ring the show opened on - now the circles are the picture and the fan is the two-beat word", 79: "bar 4 = the pattern swap (the finer beam fan) + the wipe at 0.6", 80: "the callback carrier with the 32-segment gradient at full resolution, hidden in the music's own gap - nothing shared with drop 2 for more than 4 bars",
              81: "P1-4: v2.4 gave the last five bars of the finale to the same edge-51 fan (64 % carrier share) - the one place v2.2r's family inversion did not land. The FLOWER (the circle family's fourth shape, never carried before) takes bars 81-82 at the top of the band and the fan becomes the two-beat accent, the same inversion that fixed the other three drops. Under it, the reverse walk-out (a counter angle sweep would cap the fan at 0.36, L14)", 84: "the exit: the rig says goodbye on the music's last hits at the measured 3-frame gate floor, the aperture contracting and HOLDING between them, then the black on the last 8th before the voice (no static fan pair in the last beat and a half)", 85: "the outro falls with the music at 227.950 - an omission as a gesture, kept"}.get(b, "ride: the syncopation is answered on its own onsets"))


# ══════════════════════════════════════════════════════════════════════
# OUTRO SPEECH  227.950 -> bar 92
# ══════════════════════════════════════════════════════════════════════
cue(T(227.950), "bed: the music falls away - movers to the silhouette", "movers", "pose", {"name": "sky"})
cue(T(227.950), "bed: movers breakdown drift", "movers", "program", {"name": "breakdown_drift"})
cue(T(227.950), "bed: ceiling embers", "ceiling", "program", {"name": "embers"})
cue(T(227.950), "bed hue voltage for the cyan line", "look", "palette", {"name": "voltage"})
dim_state(T(227.950), "ceiling", 0.25, "bed: ceiling dim back to the bed level for the speech (the patterns keep it low)")
pattern(T(227.950), "bed: movers fall with the music over one bar, then a low bed", "movers", 1, 1, {"dim": {"base": 0.06, "hit": 0.20, "steps": "x...6...3...1..."}})
onset_lane(B(86), "bed: the triangle is the voice again (vocal lane, one syllable in four)", "triangle", 6, "vocal", {"dim": {"base": 0.04, "hit": 0.22, "steps": "x.6."}})
for tp in (229.18, 234.03, 237.32, 240.41, 242.16):
    cue(T(tp - 0.05), "bed: movers swell on the sentence pause at %.2f" % tp, "movers", "step", {"dim": "dim", "value": 0.18, "dur_ms": 700})
pattern(B(86), "bed: ceiling breathes per bar", "ceiling", 2, 3, {"dim": {"base": 0.04, "hit": 0.12, "steps": bars_str("x---------------", "6---------------")}})
state(B(88), "bar 88 (234.662): TWO LIQUID CLOCKS (geo 140 - a circle with a hand: TIME, the overthinker's night; wave 0.12) arrive under the last sentences - the resolution after the spiral: ring -> spiral -> clock, three circles. v2.5: a PAIR (mirror x 0.42 = L 0.42 / R 0.58, P1-2 - the outro read 100 % of its frames with the two heads one byte apart) wearing the SEG-16 GRADIENT under a slow flow (P0-2), at 0.34 where the bank still resolves",
      unit="both", lit=True, pattern="clock", color="seg16", size=0.34, x=0.42, y=Y_TOP, wave=0.12, flow=0.06, symmetry="mirror", palette="watts")
lstep(T(234.750), "CALM MOTION (P0-1) and the 242.16 swell, ONE event (L4 leaves a 6.5-bar speech section three laser events and the 227.950 cut and the statement are two of them): the clocks open 0.34 -> 0.50 across SEVEN AND A HALF SECONDS so the peak lands ON the last sentence pause at 242.16 - the authored moment v2.4 spent a 1.5 s stab on - then fall away into the 245.328 cut. 10.55 s of CH8 travelling, a byte every ~7 frames, over the 7.47 s v2.4 held frozen",
      "size", 0.50, 10550.0, env=[296, 12, 114])
for b in range(86, 92):
    plan(b, section="outro_speech", statement={88: "TWO LIQUID CLOCKS (geo 140) arrive MIRRORED at x 0.42/0.58, wearing the SEG-16 GRADIENT, wave 0.12"}.get(b, "dark" if b < 88 else "clocks held, breathing"),
         ticks=("ONE 10.55 s size envelope (v2.5 P0-1): 0.34 opening to the flat cap 0.50 over 7.4 s so the PEAK lands on the last sentence pause at 242.16, then falling into the 245.328 cut - a byte every ~7 frames. L4 leaves a 6.5-bar speech section three laser events and the cut and the statement are the other two" if b >= 88 else "-"),
         gestures={90: "the swell crests ON the 242.16 pause"}.get(b, "-"),
         bed="movers sky + breakdown_drift, swells on the 5 real pauses; ceiling embers breathing; triangle = the voice (vocal 1/4)",
         why="Outro speech, v2.5 (critic_ot_v3 P0-1/P0-2/P1-2): the lasers still fall with the music at 227.950 and the clock is still the third of the three circles - but v2.4 held ONE picture for 7.47 s over three lead notes, on both heads at the same galvo position on 100 % of frames, with no gradient. The 1.5 s stab at 242.16 became a 10.55 s envelope that CRESTS there instead; the pair is mirrored; the bank is seg16. Longest lit hold 7.5 s -> 0.40 s, separation <= 2 bytes 100 % -> 0 %")


# ══════════════════════════════════════════════════════════════════════
# TAIL  bar 92 (245.328) -> 268.0  (ambient)
# ══════════════════════════════════════════════════════════════════════
state(B(92), "v2.4 THE REST: 245.328 - the monologue ends and the room goes DARK for FOUR BARS. The tail used to be 94 % lit wall to wall; the lowpassed bottom of the song is the one passage in the show with nothing to answer, and the direction licenses lasers off entirely for a whole passage. A statement, so the ambient cap of 0.5 laser ev/bar still holds", unit="both", lit=False)
cue(B(92), "bed: movers drift", "movers", "program", {"name": "drift"})
cue(B(92), "bed: movers pose auto", "movers", "pose", {"name": "auto"})
cue(B(92), "bed: ceiling breathe", "ceiling", "program", {"name": "breathe"})
pattern(B(92), "bed: movers breathe per 2 bars, low", "movers", 2, 3, {"dim": {"base": 0.05, "hit": 0.16, "steps": bars_str("x---------------", "5---------------")}})
pattern(B(92), "bed: ceiling breathes", "ceiling", 2, 3, {"dim": {"base": 0.04, "hit": 0.12, "steps": bars_str("x---------------", "6---------------")}})
pattern(B(94), "bed: triangle follows the 1/4 wub in bars 94-95", "triangle", 2, 1, {"dim": {"base": 0.04, "hit": 0.16, "steps": bars_str("x...6...x...6...", "x...6...x...6...")}})
state(T(255.99), "bar 96: the swell begins (255.6 -> 264.0, +21 dB) and the room comes back as a PLANE. The three circles of the show (ring -> spiral -> clock) RESOLVE into TWO_LINES (geo 220 - two parallel lines, the plane the direction names by name and v2.4 drew on 10 % of one build bar and nowhere else), a mirrored PAIR at x 0.38 (L 0.38 / R 0.62, P1-2: v2.4's tail was 100 % same-picture) wearing the SEG-16 GRADIENT, at 0.34 out of four dark bars. The cross-family shape change hides inside the 10.7 s of room-dark it arrives from",
      unit="both", lit=True, pattern="two_lines", color="seg16", flow=0.06, size=0.34, x=0.38, wave=0.14)
lstep(T(256.100), "CALM MOTION (P0-1) and THE CREST, ONE event (L4 caps an ambient section at 0.50 laser/bar - 8.5 bars, four events, and the rest, the return and the ending are three of them): the planes RIDE THE FILTER - 0.34 opening to the flat cap 0.50 across 7.9 s so the peak lands ON the 263.994 crest, held a second, then falling as the beams go. v2.4 rode the same filter as ONE CH8 step and held one picture for 8.00 s over 9 kicks and 10 wubs; this is 422 frames of CH8 travelling, a byte every ~8 frames",
      "size", 0.50, 10550.0, env=[316, 40, 66])
pattern(B(99), "bed: the crest - movers rise to the level once", "movers", 1, 1, {"dim": {"base": 0.06, "hit": 0.25, "steps": "x-------6-------"}})
pattern(B(99), "bed: ceiling on the crest", "ceiling", 1, 1, {"dim": {"base": 0.05, "hit": 0.25, "steps": "x-------5-------"}})
pattern(B(99), "bed: triangle on the crest", "triangle", 1, 1, {"dim": {"base": 0.04, "hit": 0.25, "steps": "x-------5-------"}})
lstep(B(100), "the end: lasers out at bar 100 (266.66) - the show ENDS DARK", "lit", 0, 1340)
cue(B(100), "the end: movers fade out", "movers", "step", {"dim": "dim", "value": 0.0, "dur_ms": 1340})
cue(B(100), "the end: ceiling out", "ceiling", "step", {"dim": "dim", "value": 0.0, "dur_ms": 1340})
cue(B(100), "the end: triangle out", "triangle", "step", {"dim": "dim", "value": 0.0, "dur_ms": 1340})
for b in range(92, 101):
    plan(b, section="tail", statement={92: "DARK - the monologue ends and the room goes out", 96: "255.99: the three circles RESOLVE INTO A PLANE - TWO_LINES (geo 220) mirrored at x 0.38/0.62 with the SEG-16 GRADIENT, returning on the swell at 0.34", 99: "CREST 263.994: the envelope peaks at the flat cap 0.50", 100: "OUT - ends dark"}.get(b, "DARK" if b < 96 else "the plane held, riding the filter"),
         ticks=("ONE 10.55 s size envelope (v2.5 P0-1) IS the crest: 0.34 opening to 0.50 across 7.9 s so the peak lands on 263.994, held a second, then falling as the beams go - 422 frames of CH8 travelling. L4 caps an ambient section at 0.50 laser ev/bar: 8.5 bars, four events, and the rest, the return and the ending are the other three" if b >= 96 else "-"),
         gestures={92: "THE REST: room dark for FOUR BARS (245.33 - 255.99)"}.get(b, "-"),
         bed="movers drift breathing; ceiling breathe; triangle on the 1/4 wub (94-95); crest at 99; all out at 100",
         why="Ambient tail, v2.4 DYNAMIC RANGE + v2.5 CALM (critic_ot_v3 P0-1/P0-2/P1-2). The four dark bars are v2.4's and they stay. What follows them was the worst frozen passage in the show: ONE image for 8.00 s over 9 kick and 10 wub onsets, then one CH8 step, then 2.68 s more - 100 % of its lit time frozen, both heads one byte apart, no gradient, and `two_lines` on 10 % of one build bar and nowhere else. Now the show ENDS ON THE PLANE the direction names: two_lines, mirrored 0.38/0.62, seg-16, riding one 10.55 s envelope whose peak IS the 263.994 crest. Longest lit hold 10.7 s -> 1.12 s, separation <= 2 bytes 100 % -> 0 %, and the section still spends exactly the four events L4 allows it")


# ══════════════════════════════════════════════════════════════════════
# WRITE
# ══════════════════════════════════════════════════════════════════════
# P0-2, the closing audit: every laser size lane re-priced against every tall statement it runs over (a statement
# authored AFTER the lane in this file would otherwise slip past the per-cue check)
for _c in CUES:
    if _c["track"] == "lasers" and _c["action"] == "pattern" and "size" in _c["params"]["lanes"]:
        _t0 = tcue(_c)
        _t1 = _t0 + float(_c["params"]["len_bars"]) * float(_c["params"]["repeat"]) * BAR
        _ln = _c["params"]["lanes"]["size"]
        _peak = max(float(_ln.get("base", 0.0)), float(_ln.get("hit", 0.0)))
        for _a, _b, _pat, _y in tall_spans(_t0, _t1):
            check_tall(_a, _pat, _peak, _y, "size lane %r (window %.2f-%.2f)" % (_c["label"][:40], _a, _b))
# Gate 7, the closing audit: every pattern instant on each unit (chop
# start / end, statement pattern change) >= CHOP_MIN_S from the next, or
# coincident (one switch) - a statement authored after a ride in this file
# would otherwise slip past pat_clear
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
            raise SystemExit("gate 7: pattern instants %.0f ms apart on %s (min %.0f ms): %.3f %s [%s] -> %.3f %s [%s]"
                             % (_g * 1000.0, _u, CHOP_MIN_MS, _a[0], _a[1], _a[2], _b[0], _b[1], _b[2]))
# v2.3 (ot_ylower), the closing audit: lowering the flat carriers must not
# have bought a single companion size stab (drop2b sits AT L4's 12/bar cap,
# and the tick layer is meant to be byte-identical to v2.2r) - every flat
# carrier that hosts tall chops sits at cap_size(its y) instead.
_comp = [c for c in CUES if c["label"].startswith("P0-2 companion")]
if _comp:
    raise SystemExit("ot_ylower: %d companion size stab(s) appeared - a flat carrier sits above cap_size(its y): %s"
                     % (len(_comp), "; ".join("%.3f %s" % (tcue(c), c["label"][:60]) for c in _comp[:4])))
# ... and every TALL statement sits at the top, every lowered flat one in 0.55-0.85
for _t, _pat in PBASE:
    _y = base_y(_t)
    if tall(_pat) and _y < Y_TOP - 1e-9:
        raise SystemExit("ot_ylower: tall shape %s at %.3f sits at y %.2f (a tall shape lowered shrinks; author it at Y_TOP)" % (_pat, _t, _y))
show = dict(HEADER)
show["cues"] = CUES
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(show, fh, indent=1, ensure_ascii=False)
with open(PLAN, "w", encoding="utf-8") as fh:
    json.dump(BARS, fh, indent=1, ensure_ascii=False)
print("wrote", OUT, len(CUES), "cues")
