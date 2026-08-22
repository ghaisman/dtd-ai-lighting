"""
dmx.mover_programs — what the line of heads does while the Director conducts.

scenes.py is a cue list: buttons an operator presses. These are the automatic
looks the show director selects from musical structure, so they read
`ctx.show` (the Director's ShowFrame) instead of poking at raw audio — that is
the whole point of the Director: LEDs, movers and lasers agree on ONE beat,
one phrase clock and one drop envelope, and the room hits together.

This is the v2 motion language (CHOREOGRAPHY.md). v1 moved the heads fast and
small — beat-rate wiggle the slew limiter clipped into a buzz around the pose.
v2 is the inverse, the professional grammar:

    Position moves slow and big, or it moves dark. Intensity, colour and
    strobe do the fast dancing. Stillness is a look, not a failure.

How that is built here:

  * a POSE VOCABULARY — WALL / FAN / FAN_TIGHT / CROSS / CROWN / FOCUS / SKY —
    each a function of (i, n) sized by _spread, mirror-symmetric around the
    line's centre, so the formations mean the same thing on 8 heads or on 12
    the day the middle four arrive;
  * every lit position command goes through _aim(), which limits it to
    LIT_RATE_PER_S (0.5 arc/s — a third of the slew budget) using ctx.dt, so
    authored motion renders exactly as authored, never clipped, at any fps;
  * anything faster moves DARK: _DarkSnap is the dark-move rule as machinery —
    dimmer 0 for 0.35–0.5 s, ONE snap=True jump frame, then a reveal (unison
    pop, L→R ripple, centre-out bloom, odd/even) staggered in seconds, never
    frames;
  * formation changes land on phrase (groove) or bar (peak/impact) boundaries;
    with no trusted grid they fall back to the 2 s timer the doc prescribes;
  * the musicality lives in INTENSITY: a travelling dimmer wave, per-beat
    odd/even melts, centre-out blooms, white runner blips. Colour changes only
    inside dark frames or on phrase downbeats; palette is the base, "white" is
    the accent; strobe exists in the build's final half-bar and the drop burst
    ONLY, capped under the house rate.

Signal discipline (same rule as scenes.py, applied harder): never one-frame
booleans. Beat accents come from `beat_count` changing, with `pulse_count` as
the fallback when the grid is not trusted, and everything else runs off
timestamps and decaying envelopes. A consumer that misses a frame here loses a
little brightness, never a cue.

With no Director attached (the legacy DMXShow, bench tools, tests) every
program still runs: _MoverProgram synthesises the same clocks from AudioState
timestamps, so nothing here depends on wave-2 wiring existing.

v2.1 — the second line (CHOREOGRAPHY.md section 6). The 4 middle heads hang as
a second line over the dancefloor, parallel to and deeper than the booth line.
Every program now speaks in two voices: the FRONT voice is the booth zone,
running the v2 choreography above unchanged; the FLOOR voice is the middle
zone, a 4-head symmetric formation of its own that ANSWERS — echoes at 0.7 a
half-bar late, continues the travelling wavefront into the depth of the room,
counter-poses through dark snaps one bar after the front's, and takes the
breakdown as a solo while the front goes dark. Front leads, floor answers —
never two soloists. With no middle zone patched (the 8-head rig) every floor
layer is a no-op and the front voice renders exactly as v2 did.

Fine-grained deviations from CHOREOGRAPHY.md section 6 are recorded in the
program docstrings, per SHOW_ARCHITECTURE.md section 11 deviation 21.

v3 — SONGBRAIN section 5. The programs now CONSUME the Director's timeline
instead of only its counters: genre-profile knobs (motion_scale on glide
rates, halftime chase/step clocks, per-song strobe budgets, colour cadence),
the ceremony countdown (trench floor-strip, -4 bar FOCUS convergence, -1 bar
room-wide blinks, the gasp), a SUSTAIN drop phase (dnb/dubstep plateau with
the wub follower and halftime spatial chains), the soft-drop variant
(house_melodic: bloom + canopy glide, no white, no strobe), and the moment
one-shot vocabulary (room_wave, unison_hit, spotlight, call_response,
heartbeat, laser_statement) layered over the running look. EVERY one of these
reads frozen-default ShowFrame fields through getattr and is bit-neutral when
they are absent — v2 reactive is the fallback layer, extended, never forked.

v4 — CHOREOGRAPHY section 8 (annexes RA/RC/RD). Three additions, all inert
at the frozen defaults:

  * the THREE-TIER MOTION LICENSE (8.1): _aim grows a `tier` argument fed
    by _lic(), which grants peak (0.9 arc/s) and impact (1.15 arc/s — 82%
    of the slew budget, so the clamp never touches authored motion) lit
    ceilings ONLY from frame context (peak/impact looks, fill bars, drop
    blocks) to gestures with >= 0.3 arc of travel and ONE line-coherent
    motion family per frame. Everything else keeps the 0.5 rule verbatim;
  * the GESTURE CATALOG (8.2): RA ranks 1-22 as reusable g_* blocks on the
    shared base (rank 18 rotor deliberately skipped until the MID_*
    calibration session), driven by the Drop Kit, the steady-state
    retrofits (RD R3 texture / R4 fills / R8 breakdown presence) and
    gesture_demo() for the bench. v4.1 (TEAM R): the annex-prescribed
    steady-state moves also ship as STANDALONE ring programs (the
    _CatalogProgram wrappers at the bottom — lazy_ballyhoo, pod_work,
    beam_ladder, ping_pong, ballyhoo, prism_rake), so the Look rings can
    cast them directly instead of the catalog living only inside drop
    arcs; the searchlight crossing (rank 14) stays folded into
    breakdown_drift's cross-glide;
  * the DROP KIT (8.3): DropSlam._render_arc consumes the Director's
    drop_arc/drop_block/drop_fill/drop_escalation block clock inside the
    sustain — five arc tables (A CHASE, B STROBE, C CANOPY/DEPTH whose
    fill bar IS the apron wash, D WUB, E SOFT), one changed dimension per
    8-bar switch, fills as the only strobe window, all metered through
    _strobe_grant. drop_arc == '' renders the v3 sustain byte-identical —
    the identity gate the sim enforces.

The APRON down-tilt zone (8.6) is CALIBRATED and DEPLOYED, under the
TWO-BAND TILT MODEL: program space is the SHOW band (raw tilt 0.000..0.070)
and the apron is a SECOND band (raw tilt 0.400..0.700 inside the recorded
pan slice), with the crowd's faces in between and structurally illegal.
Five gestures reach the strip — the crowd_dip moment (the Director's peak
fallback), the ceremony convergence's apron alternate
(frame.ceremony_pose), arc C's fill bar, the H2 down slam's front line and
breakdown_drift's searchlight variant. Every one of them aims through
_aim(apron=True), the ONLY door out of program space: it writes RAW
coordinates, snaps (the crossing is a DARK TRANSIT in both directions —
the beam relights only once it is inside the target band) and hands the
in-zone caps (dim <= MH_APRON_DIM_MAX, strobe 0, prism off, dwell
auto-lift) plus the forbidden-region blackout to MovingHead.finalize(),
which binds them on the wire regardless of what any cue authors. Rigs with
no armed zone keep every fallback: _apron_prog() returns None and each site
renders its pre-v4.3 look. The show band's own mapping is untouched: 0..1
-> [MH_TILT_MIN, MH_TILT_MAX], byte for byte, for all non-apron
choreography.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass

import config as cfg

from .scenes import Scene

log = logging.getLogger("moverprog")

# ── House limits for a line of beams over a crowd ─────────────────────
TILT_FLOOR = 0.30          # below this the beams hit the booth / faces
TILT_CEIL = 0.88           # above this they are just painting the ceiling
STROBE_MAX = 0.5           # conservative: ~<10 Hz on these fixture curves
LIT_RATE_PER_S = 0.5       # arc/s ceiling for continuously-lit position moves
                           # (~1/3 of MH_MAX_SLEW_PER_S, so authored motion is
                           # never the thing the slew clamp has to rescue)
# ── v4 three-tier motion license (CHOREOGRAPHY 8.1; annex RA) ─────────
# groove keeps LIT_RATE_PER_S exactly. peak/impact are LICENSED ceilings:
# granted only from frame context (look / fill bars / drop blocks) AND only
# to line-coherent gestures with travel >= 0.3 arc. Impact sits at 82% of
# the 1.4 slew budget so the finalize() clamp never touches authored
# licensed motion — fast INCOHERENT motion stays the banned amateur buzz
# and still has to move dark.
LIT_RATE_PEAK = float(getattr(cfg, "MH_LIT_RATE_PEAK", 0.9))
LIT_RATE_IMPACT = float(getattr(cfg, "MH_LIT_RATE_IMPACT", 1.15))
COHERE_STEP_S = float(getattr(cfg, "MH_COHERENCE_OFFSET_MAX_S", 0.15))
COHERE_DETUNE = float(getattr(cfg, "MH_COHERENCE_DETUNE_MAX", 0.15))
LICENSE_MIN_TRAVEL = 0.3   # arc — below this a "fast" move is just wiggle
DARK_MOVE_S = 0.40         # darkness before a snap (doc band: 0.35–0.5 s)
POSE_TIMER_S = 2.0         # pose-change fallback cadence, untrusted grid
BLOOM_STEP_S = 0.045       # centre → out stagger per head PAIR (seconds)
REVEAL_RAMP_S = 0.08       # a reveal is a pop, not a fade
FLOOR_ECHO = 0.7           # the answer voice repeats at 0.7 brightness (doc 6)
FLOOR_LAG_S = 0.12         # centre-bloom stagger extension into the floor line
CANOPY_TILT = 0.72         # floor line leaning back over the booth (drop hit)
# ── v4.2 binary grammar (CHOREOGRAPHY §9) ─────────────────────────────
# The HARD-CUT intensity mode: fixtures cycling fully ON/OFF — binary
# cuts, not full-vs-dim. Per-head gate rate is structurally <= 10 Hz,
# always wall-clock (config may only LOWER it); the texture/breathing
# layers stay analog on purpose (9.1: the mode is a flavour, not global).
BINARY_CUT_ENERGY = float(getattr(cfg, "BINARY_CUT_ENERGY", 0.75))
BIN_GATE_HZ = min(10.0, max(0.5, float(getattr(cfg, "BINARY_GATE_MAX_HZ",
                                               10.0))))
# 9.3 down_matrix: the LOW end of the user-calibrated tilt window, in
# PROGRAM space ("beams into the crowd airspace") — NOT the APRON floor
# wash, which stays raw-calibrated and structurally clamped in finalize().
DOWN_TILT_LO = min(1.0, max(0.0, float(getattr(cfg, "DOWN_ZONE_TILT_LO",
                                               0.02))))
DOWN_TILT_HI = min(1.0, max(DOWN_TILT_LO,
                            float(getattr(cfg, "DOWN_ZONE_TILT_HI", 0.12))))
DOWN_TILT_BAND = 0.15      # a commanded tilt below this is "in the zone"
DOWN_DIM_CAP = min(1.0, max(0.0, float(getattr(cfg, "DOWN_ZONE_DIM_CAP",
                                               0.85))))
# 9.4: one full-room strobe bar (movers + ceiling) per this many bars —
# the odd block's FILL bar, spent through the same _strobe_grant meter.
FULL_ROOM_BARS = max(8, int(getattr(cfg, "FULL_ROOM_STROBE_BARS", 16)))
# ── v4.3 build liveness floor (CHOREOGRAPHY 10) ───────────────────────
# The per-bar unison nod every build runs under, in arc fractions of tilt.
# Sized to read as a nod and not a gesture (≈2.5° on the calibrated tilt
# window) while its recovery leg stays an order of magnitude above the
# 0.01 arc/s "is it moving" meter at every BPM the room sees.
BUILD_NOD_ARC = min(0.20, max(0.02, float(getattr(cfg, "BUILD_NOD_ARC",
                                                  0.07))))
# ── v4.4 DROP liveness floor (CHOREOGRAPHY 10, extended to the drop) ──
# Same doctrine as BUILD_NOD_ARC, for the other pure-function-of-an-envelope
# render path: the arc-less SUSTAIN plateau, the T1/T2 tail and the soft
# drop's post-bloom hold. Two layers on two clocks — a per-bar tilt PUMP
# (bar-integrated, linear recovery leg = constant non-zero rate by
# construction) and the RD R1 pan counter-sweep — so neither can be the
# only thing moving. Sized to sit inside the GROOVE license (0.5 arc/s):
# the pump's steepest leg is ~0.22 arc/s at 174 BPM, the sweep's ~0.25.
RIDE_PUMP_ARC = min(0.20, max(0.02, float(getattr(cfg, "DROP_RIDE_PUMP_ARC",
                                                  0.06))))
# RD R1's shipped ride amplitude — the GESTURE the Drop Kit rides (a wide
# accordion that deliberately opens and closes the fan). Unchanged.
RIDE_SWEEP_ARC = min(0.45, max(0.02, float(getattr(cfg, "DROP_RIDE_SWEEP_ARC",
                                                   0.32))))
# The FLOOR's own pan half-swing, and it is deliberately a quarter of the
# gesture's: a liveness floor must not restate the pose it is keeping
# alive. At 0.08 the FAN and the X both still read (spread changes by at
# most 0.16 arc of 0.70-0.85) while the sweep peaks at ~0.06 arc/s — six
# times the "is it moving" meter, a tenth of the groove ceiling.
RIDE_LIVE_SWEEP = min(RIDE_SWEEP_ARC, max(0.02, float(
    getattr(cfg, "DROP_RIDE_LIVE_SWEEP", 0.08))))
# _texture's own pan amplitude, mirrored here so the headroom budget below
# can scale the drift instead of letting _clip01 flatten it at the edge.
TEX_PAN_ARC = 0.05
# The APRON's own dimmer ceiling, mirrored author-side. finalize() is the
# authority (it binds on the WIRE, expired dwell included); this is the
# polite half of the double bind, so a cue never asks for what the fixture
# is about to refuse.
APRON_DIM_CAP = min(1.0, max(0.0, float(getattr(cfg, "MH_APRON_DIM_MAX",
                                                0.4))))
# v4.4 (two-band model): the envelope weight at which a dip gesture is ON
# the strip. There is no blend between the bands — the space between them
# is the crowd's faces — so every apron envelope is read as a threshold and
# the crossing itself is the fixture's dark transit.
APRON_DIVE_W = 0.5


def _clip01(v: float) -> float:
    """0..1 clamp, NaN-safe — for the same reason fixtures._clip01 is
    (live fixes 2, 2026-08-13): every comparison against NaN is False, so a
    poisoned value used to walk straight through this clamp and out the
    other side. Downstream that is not an exception, it is a FREEZE: v4.3's
    harness caught a NaN build_intensity rendering 0.0 % any-head-moving for
    the whole build — pan/tilt authored as NaN, sanitized to the arc edge by
    the fixture and held there, dimmer sanitized to black. A NaN signal must
    cost that layer's contribution (0.0 = "no build yet", the pose the show
    already knows how to render), never the room's motion."""
    if v != v:                            # NaN
        return 0.0
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else float(v)


def _ival(v, default: int = 0) -> int:
    """int() that cannot throw — the counter-half of _clip01.

    Same live lesson, different operator: _clip01 exists because NaN walks
    through every comparison, and this exists because NaN walks INTO int()
    and raises. `int(float('nan'))` is a ValueError, and the Director's
    block/escalation counters are derived numbers (a beat count divided by
    a wall period). One poisoned frame field therefore used to raise inside
    _render_arc on EVERY frame, and the runner's per-frame catch-all turns
    a repeating exception into exactly the reported symptom: movers held on
    their last commanded pose, lit, forever. A bad count must cost its own
    layer (the frozen default), never the room's motion."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if f != f or f in (float("inf"), float("-inf")):     # NaN / ±inf
        return default
    return int(f)


def _finite(v, default: float = 0.0) -> float:
    """float() that cannot return NaN/inf — the unbounded partner of
    _clip01, for the frame fields that are NOT 0..1 (bpm, wall-clock
    timestamps, bar counters). A NaN here does not raise, it SPREADS: every
    comparison against it is False, so a NaN bpm silently turns every beat
    gate off and the room's whole clock-driven layer stops. The frozen
    default is the state the show already knows how to render."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return float(default)
    if f != f or f in (float("inf"), float("-inf")):
        return float(default)
    return f


def _ease(x: float) -> float:
    """Smoothstep — formations accelerate out of the old shape and settle into
    the new one instead of ramping linearly like a machine."""
    x = _clip01(x)
    return x * x * (3.0 - 2.0 * x)


def _wave(phase: float) -> float:
    """Sine 0..1 from a 0..1 phase (scenes._lfo, but phase-integrated)."""
    return 0.5 + 0.5 * math.sin(2.0 * math.pi * phase)


def _swing(phase: float) -> float:
    """Sine -1..+1 from a 0..1 phase — the symmetric partner of _wave(), for
    offsets that must stay centred on where the beam already points."""
    return math.sin(2.0 * math.pi * phase)


def _tri(phase: float) -> float:
    """Triangle -1..+1 from a 0..1 phase — _swing's constant-rate twin.

    A sine's rate goes to ZERO at both turning points, so any drift small
    enough to stay under a rate ceiling spends part of every cycle under
    the 0.01 arc/s "is it moving" meter as well. A triangle of the same
    amplitude and period has ONE rate, everywhere but the turn instants:
    that is the difference between a layer that is usually alive and a
    layer that is alive by construction."""
    p = phase % 1.0
    return 4.0 * p - 1.0 if p < 0.5 else 3.0 - 4.0 * p


def _pos(i: int, n: int) -> float:
    """0..1 position along the line (0 = leftmost head)."""
    return i / (n - 1) if n > 1 else 0.5


def _spread(i: int, n: int) -> float:
    """-0.5..+0.5, symmetric about the centre pair."""
    return _pos(i, n) - 0.5 if n > 1 else 0.0


def _dist(i: int, n: int) -> float:
    """0 at the centre pair .. 1 at the outermost heads."""
    return abs(_spread(i, n)) * 2.0


def _pair(i: int, n: int) -> int:
    """Pair index counted OUT from the centre: the middle pair is 0, the
    outermost pair is n//2 - 1. Blooms and runners walk this."""
    return int(abs(i - (n - 1) / 2.0))


def _tilt(v: float) -> float:
    """Clamp into the arc that actually lands on the crowd."""
    return TILT_FLOOR if v < TILT_FLOOR else TILT_CEIL if v > TILT_CEIL else v


# ── APRON bridge (CHOREOGRAPHY 8.6) ───────────────────────────────────
# The down-tilt zone is calibrated in RAW mechanical fractions and enforced
# structurally in MovingHead.finalize(); these helpers translate it into the
# program's pose space so a cue can AIM at it — and refuse to author a
# single in-zone frame while it is unavailable. Lazy import: the programs
# must keep running on a fixtures.py that predates the zone.

# ── Drop-arc id bridge (CHOREOGRAPHY 8.3) ─────────────────────────────
# The contract letters the five arcs A..E; the Director publishes names
# (chase|strobe|canopy|wub|soft). Both spellings normalise here — same
# table as effects/programs/base.py, duplicated on purpose (the dmx
# package must not import the LED package). Unknown ids normalise to ''
# and render the arc-less sustain: never guess a look on a live rig.
_ARC_ALIAS = {
    "a": "A", "chase": "A",
    "b": "B", "strobe": "B",
    "c": "C", "canopy": "C", "depth": "C", "canopy_depth": "C",
    "canopy/depth": "C",
    "d": "D", "wub": "D",
    "e": "E", "soft": "E",
}


def _arc_id(raw) -> str:
    s = str(raw or "").strip().lower()
    if not s:
        return ""
    return _ARC_ALIAS.get(s, _ARC_ALIAS.get(s.split("_", 1)[0], ""))


def _apron_ok() -> bool:
    try:
        from .fixtures import apron_available
        return bool(apron_available())
    except Exception:  # noqa: BLE001 — absent machinery = unavailable
        return False


def _wire_pose(h) -> tuple | None:
    """PROGRAM-space (pan, tilt) of the head's last WIRE frame, or None.

    v4: when a program (re)enters, its governor has no memory (`_cmd` is
    fresh) — before this helper the first command ADOPTED the new target
    instantly, so the commanded position jumped across the room while the
    finalize() clamp dragged the wire behind it: exactly the authored-vs-
    clamped smear the motion-realism gates exist to kill, at every look
    seam. Seeding the governor from the fixture's own slew memory makes a
    program switch GLIDE IN from where the beam physically is, at the
    authored rate. Duck-typed and failure-safe: a head with no slew memory
    (bench fakes, first frame ever) returns None and the old adopt-target
    behaviour stands."""
    try:
        rp, rt = h._last_pan, h._last_tilt
        if rp is None or rt is None:
            return None
        if hasattr(h, "PAN_FINE"):               # 16-bit booth head
            span = 65535.0
            plo, phi = float(cfg.MH_PAN_MIN), float(cfg.MH_PAN_MAX)
            tlo, thi = float(cfg.MH_TILT_MIN), float(cfg.MH_TILT_MAX)
            pinv = bool(getattr(cfg, "MH_PAN_INVERT", False))
            tinv = bool(getattr(cfg, "MH_TILT_INVERT", False))
        else:                                    # 8-bit middle head
            span = 255.0
            plo = float(getattr(cfg, "MID_PAN_MIN", 0.0))
            phi = float(getattr(cfg, "MID_PAN_MAX", 1.0))
            tlo = float(getattr(cfg, "MID_TILT_MIN", 0.0))
            thi = float(getattr(cfg, "MID_TILT_MAX", 1.0))
            pinv = bool(getattr(cfg, "MID_PAN_INVERT", False))
            tinv = bool(getattr(cfg, "MID_TILT_INVERT", False))
        if abs(phi - plo) < 1e-6 or abs(thi - tlo) < 1e-6:
            return None                          # uncalibrated arc: no map
        pv = (rp / span - plo) / (phi - plo)
        tv = (rt / span - tlo) / (thi - tlo)
        if not (-0.02 <= tv <= 1.02):
            # v4.4: the head is OUT of program space — it is on the apron
            # strip (or a bench tool put it somewhere raw). Program space
            # cannot describe that position, and _clip01 would answer with
            # a confident lie (the window edge), which is how the governor
            # used to glide out of a pose the beam was never in. "We do not
            # know" is the honest answer, and it means adopt the target.
            return None
        if pinv:
            pv = 1.0 - pv
        if tinv:
            tv = 1.0 - tv
        return _clip01(pv), _clip01(tv)
    except Exception:  # noqa: BLE001 — a fake or a foreign head model
        return None


def _apron_box() -> tuple | None:
    """The recorded zone (pan_lo, pan_hi, tilt_lo, tilt_hi) in RAW fractions,
    or None. The fixture owns the geometry — including the rule that config
    may only narrow it — so this never re-derives it."""
    try:
        from .fixtures import apron_zone
        return apron_zone()
    except Exception:  # noqa: BLE001 — absent machinery = no zone
        return None


def _apron_prog() -> tuple | None:
    """(pan_lo, pan_hi, tilt) for the apron wash in RAW mechanical
    fractions — the strip as the WIRE spells it — or None while the zone is
    unavailable.

    THE TWO-BAND TILT MODEL (CHOREOGRAPHY 8.6). The strip is not in program
    space and cannot be put there. set_tilt() maps 0..1 onto the SHOW band
    (raw 0.000..0.070) and clamps, by design: that band is the crowd
    airspace and the whole program vocabulary lives inside it. The apron
    sits at raw 0.400..0.700 with the FACE BAND in between, which must stay
    illegal — so the only honest way to aim at the strip is to leave
    program space entirely. _aim(apron=True) reads these numbers as RAW and
    writes them through set_pan_raw/set_tilt_raw, and the fixture keeps
    every frame between the two bands dark whatever anyone authors.

    This replaces v4.3's single-window reading, which inverted the recorded
    raw aim back through the calibrated arc: against the real geometry that
    produced -6.1, _clip01 turned it into 0.0, and every "apron" gesture
    quietly aimed at the deepest CROWD-SAFE tilt while the eval's wire
    meter reported zero appearances all night. Silently aiming somewhere
    else under the name of a surveyed zone is the one outcome an
    eye-safety feature may not have. The refusal that followed was right
    for a single window and is simply the wrong model: the zone IS
    reachable, just not through a mapping that only speaks one band."""
    if not _apron_ok():
        return None
    box = _apron_box()
    if box is None:
        return None
    try:
        from .fixtures import apron_aim_tilt
        tv = apron_aim_tilt()
    except Exception:  # noqa: BLE001
        return None
    if tv is None:
        return None
    return (box[0], box[1], float(tv))


def _strobe(head, rate: float) -> None:
    """Every strobe in this module goes through here — one place to be sure we
    never ask a head for more than the house limit."""
    head.set_strobe(min(STROBE_MAX, max(0.0, rate)))


def _now(ctx) -> float:
    return float(getattr(ctx, "now", 0.0))


def _dt(ctx) -> float:
    """Frame time, clamped: a stalled frame must not authorise a huge step."""
    return max(0.0, min(0.25, float(getattr(ctx, "dt", 0.0))))


def _bands(ctx) -> tuple:
    """(low, mid, high) 0..1 from the analyzer's band energies."""
    st = getattr(ctx, "state", None)
    if st is None:
        return (0.0, 0.0, 0.0)
    return (_clip01(float(getattr(st, "energy_low", 0.0)) / 255.0),
            _clip01(float(getattr(st, "energy_mid", 0.0)) / 255.0),
            _clip01(float(getattr(st, "energy_high", 0.0)) / 255.0))


def _level(ctx) -> float:
    st = getattr(ctx, "state", None)
    return _clip01(float(getattr(st, "sample_smth", 0.0)) / 255.0) if st else 0.0


def _peak_energy() -> float:
    return float(getattr(cfg, "ENERGY_PEAK_THRESHOLD", 0.65))


def _lines(ctx) -> tuple:
    """(front, floor) — the booth line (the front voice) and the middle line
    over the dancefloor (the answer voice), per CHOREOGRAPHY section 6.

    front falls back to ctx.heads when no 'booth' zone is patched, which keeps
    every pre-zone context (bench tools, tests, odd patches) driving whatever
    exists as ONE line — and in that fallback the floor list is forced empty,
    so no head can be conducted by both voices in the same frame. An empty
    floor list IS the 8-head rig: every floor layer must no-op on it."""
    booth = ctx.zone("booth") if hasattr(ctx, "zone") else []
    if not booth:
        return ctx.heads, []
    return booth, ctx.zone("middle")


# ── Pose vocabulary (CHOREOGRAPHY.md section 2) ───────────────────────
# Each pose is (i, n) -> (pan, tilt), mirror-symmetric around the centre via
# the signed _spread, so the same table drives any head count. Coefficients
# keep the widest look INSIDE the calibrated arc (outer head at 0.5 ± 0.425):
# ask for more and set_pan clips heads onto the mechanical stops together.

def _wall(i: int, n: int) -> tuple:
    return 0.5 + _spread(i, n) * 0.15, 0.62


def _fan(i: int, n: int) -> tuple:
    return 0.5 + _spread(i, n) * 0.85, 0.58


def _fan_tight(i: int, n: int) -> tuple:
    return 0.5 + _spread(i, n) * 0.55, 0.58


def _cross(i: int, n: int, sign: float = 1.0) -> tuple:
    """Odd heads aim one way, even the other — beams cross over the floor.
    `sign` flips the direction (crossover snaps it every 4 bars)."""
    return 0.5 + sign * (0.35 if i % 2 else -0.35), 0.55


def _crown(i: int, n: int, invert: bool = False) -> tuple:
    hi = (i % 2 == 1) != bool(invert)
    return 0.5 + _spread(i, n) * 0.50, 0.78 if hi else 0.44


def _focus(i: int, n: int) -> tuple:
    return 0.5 - _spread(i, n) * 0.12, 0.66     # converged, just past centre


def _sky(i: int, n: int) -> tuple:
    return 0.5 + _spread(i, n) * 0.40, 0.84


# ── Dark-move machinery ───────────────────────────────────────────────
def _reveal_delay(style: str, i: int, n: int, step_s: float) -> float:
    """Per-head delay after the jump — the four reveals from the doc."""
    if style == "lr":
        return i * step_s                       # L → R ripple
    if style == "center":
        return _pair(i, n) * step_s             # centre-out bloom
    if style == "oddeven":
        return 0.0 if i % 2 == 0 else 4.0 * step_s
    return 0.0                                  # unison pop


class _DarkSnap:
    """The dark-move rule as a tiny state machine, one per program instance.

    start() begins the darkness; update() returns True exactly ONCE — the jump
    frame, where the program swaps its pose and passes snap=True to _aim();
    gate() is the per-head dimmer multiplier: 0.0 while dark, the reveal's
    staggered pop afterwards, 1.0 in steady state. Colour steps belong on the
    jump frame too — the wheel turns while nobody can see it.

    start(delay=...) schedules the darkness for LATER while staying fully lit
    until it begins: how the floor line rides the front's snap boundary one
    bar behind (CHOREOGRAPHY 6) without a second scheduling mechanism."""

    def __init__(self) -> None:
        self._t0 = -1e9
        self._jump_t = -1e9
        self._dark_s = DARK_MOVE_S
        self._jumped = True
        self.reveal = "unison"
        self.step_s = 0.04

    def start(self, now: float, reveal: str = "unison",
              dark_s: float = DARK_MOVE_S, step_s: float = 0.04,
              delay: float = 0.0) -> None:
        self._t0 = now + max(0.0, float(delay))
        self._dark_s = max(0.35, min(0.5, float(dark_s)))
        self._jumped = False
        self.reveal, self.step_s = reveal, step_s

    def update(self, now: float) -> bool:
        """Advance; True on the single frame the position may jump."""
        if self._jumped:
            return False
        if now - self._t0 >= self._dark_s:
            self._jumped = True
            self._jump_t = now
            return True
        return False

    def gate(self, i: int, n: int, now: float) -> float:
        if not self._jumped:
            # A scheduled snap stays fully lit until its darkness begins.
            return 1.0 if now < self._t0 else 0.0
        age = now - self._jump_t - _reveal_delay(self.reveal, i, n, self.step_s)
        if age <= 0.0:
            return 0.0
        return min(1.0, age / REVEAL_RAMP_S)


# ── Palette bridge ────────────────────────────────────────────────────
# show/palettes.py lands in the same wave as this file, so the import is lazy
# and failure is survivable: "white" on these heads is the open (0) wheel slot,
# which is exactly the right thing to fall back to.
_PALETTES = None
_PALETTES_TRIED = False


def _palettes():
    global _PALETTES, _PALETTES_TRIED
    if not _PALETTES_TRIED:
        _PALETTES_TRIED = True
        try:
            from show.palettes import PALETTES
            _PALETTES = PALETTES
        except Exception:  # noqa: BLE001
            log.info("show.palettes unavailable; movers fall back to white")
            _PALETTES = None
    return _PALETTES


def _mover_color(f: "_Frame") -> str:
    """Colour-wheel slot name for the palette the room is currently on."""
    pal = _palettes()
    if pal:
        p = pal.get(f.palette)
        if p is not None:
            return str(getattr(p, "mover_color", "white") or "white")
    return "white"


# ── Genre-profile bridge (SONGBRAIN 5 / R4 rank 2) ────────────────────
# show/profiles.py (team S3, same wave) is the AUTHORITY for these once it
# lands; this table is the fallback so the surfaces modulate correctly before
# it exists. Only the knobs the SURFACES consume live here — cruise levels,
# ceremony caps and envelopes are the Director's business.
#
# "default" is deliberately ALL-NEUTRAL (motion 1.0, no halftime, budget -1 =
# unmetered): with no profile published every program renders byte-identical
# v2, which is the fallback doctrine, not an accident. Known genre profiles
# meter their own strobe budget locally even if the Director never publishes
# one ("cap locally regardless"); the fixture caps stay structural underneath.
_PROFILE_FALLBACK = {
    "default":       dict(motion_scale=1.0, halftime=False, wub_follow=False,
                          soft_drop=False, strobe_budget_s=-1.0,
                          strobe_max_hz=10.0, color_cadence=1,
                          sustain_level=0.0),
    "party_pop":     dict(motion_scale=1.0, halftime=False, wub_follow=False,
                          soft_drop=False, strobe_budget_s=3.0,
                          strobe_max_hz=8.0, color_cadence=1,
                          sustain_level=0.0),
    "house_melodic": dict(motion_scale=0.5, halftime=False, wub_follow=False,
                          soft_drop=True, strobe_budget_s=1.0,
                          strobe_max_hz=8.0, color_cadence=8,
                          sustain_level=0.5),
    # v4.2 (§9.4): the bass genres' strobe budgets RISE with the strobe-
    # forward drop grammar (dnb 6->9, dubstep 10->14, big_room 8->11);
    # show/profiles.py is the authority, these mirror its new defaults.
    "dnb":           dict(motion_scale=1.0, halftime=True, wub_follow=False,
                          soft_drop=False, strobe_budget_s=9.0,
                          strobe_max_hz=10.0, color_cadence=2,
                          sustain_level=0.75),
    "dubstep_bass":  dict(motion_scale=1.0, halftime=True, wub_follow=True,
                          soft_drop=False, strobe_budget_s=14.0,
                          strobe_max_hz=10.0, color_cadence=2,
                          sustain_level=0.8),
    "big_room":      dict(motion_scale=1.0, halftime=False, wub_follow=False,
                          soft_drop=False, strobe_budget_s=11.0,
                          strobe_max_hz=10.0, color_cadence=1,
                          sustain_level=0.0),
    "tech_house":    dict(motion_scale=1.0, halftime=False, wub_follow=False,
                          soft_drop=False, strobe_budget_s=0.0,
                          strobe_max_hz=8.0, color_cadence=4,
                          sustain_level=0.0),
}
_PROF_CACHE: dict = {}


def _profile_knobs(name: str) -> dict:
    """The surface knobs for one profile name, preferring show/profiles.py
    whenever it imports (per-key, so a partial dataclass still fills in)."""
    name = str(name or "default")
    hit = _PROF_CACHE.get(name)
    if hit is not None:
        return hit
    knobs = dict(_PROFILE_FALLBACK.get(name, _PROFILE_FALLBACK["default"]))
    try:
        from show.profiles import PROFILES          # lazy: S3's module
        p = PROFILES.get(name)
        if p is not None:
            for k in knobs:
                if hasattr(p, k):
                    knobs[k] = getattr(p, k)
            # R4 shapes the plateau as drop_env.sustain_level — accept both.
            env = getattr(p, "drop_env", None)
            if env is not None and hasattr(env, "sustain_level"):
                knobs["sustain_level"] = float(env.sustain_level)
    except Exception:  # noqa: BLE001 — profiles are modulation, never safety
        pass
    _PROF_CACHE[name] = knobs
    return knobs


# ── The one frame of show state every program reads ───────────────────
@dataclass
class _Frame:
    """Duck-typed read of ShowFrame — the subset the movers care about, with
    defaults so a missing Director degrades instead of raising."""
    beat_count: int = 0
    pulse_count: int = 0
    next_beat_t: float = 0.0       # absolute instant of the NEXT grid beat
    beat_lead_ok: bool = False     # that instant is trustworthy (else v2)
    bar_count: int = 0
    phrase_count: int = 0
    phrase_pos: float = 0.0
    section: str = "steady"
    build_intensity: float = 0.0
    energy: float = 0.0
    drop_phase: str = "none"
    drop_env: float = 0.0
    palette: str = ""
    bpm: float = 0.0
    beat_reliable: bool = False
    # ── v3 timeline / profile fields (SONGBRAIN 3+5). The frozen defaults
    # are the v2 fallback: absent Director fields leave all of them here.
    profile: str = "default"       # genre profile name (show/profiles.py)
    timeline_conf: float = 0.0     # SongLock confidence (0 = v2 reactive)
    bars_to_drop: float = -1.0     # countdown to the next planned slam
    drop_ceremony: int = 0         # 0..3 — how much ceremony this drop earned
    moment: str = ""               # one-shot overlay name ("" = none)
    moment_t0: float = 0.0         # the room-shared start instant
    moment_until: float = 0.0      # the Director's moment clock (absolute end
                                   #   instant; 0 = unpublished -> derive from
                                   #   the bpm table). The DURATION AUTHORITY:
                                   #   frame.bpm can sit an octave off the
                                   #   reconciled _tl_period, and a private
                                   #   bpm-derived timer then expires a hero
                                   #   freeze bars early.
    wub: float = 0.0               # 40-120 Hz envelope follower (0..1)
    strobe_left: float = -1.0      # Director-published strobe seconds left
    song_id: str = ""              # per-song identity (budget reset edge)
    # ── v4 fields (CHOREOGRAPHY 8.1 + 8.3). Frozen defaults are the
    # v2/v3 fallback: with all of these absent the license ceiling stays
    # groove and the drop-arc layer is inert — drop_arc == '' renders the
    # sustain byte-identical to v3, which the sim enforces.
    look: str = ""                 # Director look ("" = ungoverned → groove)
    drop_bar: float = -1.0         # bars since the slam (-1 = no arc clock)
    drop_section_bars: float = -1.0  # known drop length (-1 = open-ended)
    drop_block: int = -1           # 8-bar cell index since the slam (-1 = off)
    drop_fill: float = 0.0         # 0→1 through the LAST bar of each block
    drop_arc: str = ""             # arc id "A".."E" ("" = no Drop Kit)
    drop_escalation: int = 0       # 0..2 — per-drop escalation from the plan
    # ── v4.2 fields (CHOREOGRAPHY §9.5/9.6). Frozen defaults are the
    # v4.1 fallback: drop_hit == '' renders the H1 white wall + T1 pulse
    # tail byte-identical to today, and drop_block_off 0 leaves every
    # arc deck opening on its authored row.
    drop_count: int = 0            # per-drop texture alternation (9.5)
    drop_hit: str = ""             # hit variant: wall|down|scatter|cross
    drop_block_off: int = 0        # per-drop deck rotation (opening rule)
    # ── v4.3 field (CHOREOGRAPHY 10). '' = the v4.2 ceremony exactly:
    # convergence glides onto FOCUS and nothing aims at the apron.
    ceremony_pose: str = ""        # '' = FOCUS | 'apron' = FOCUS + the dip
    # ── v4 busk fields (BUSKING §1.9). Frozen defaults = the layer inert:
    # rates and speeds untouched, exactly the pre-busk render.
    strobe_rate: float = 1.0       # operator scale on AUTHORED strobe rates
    motion_scale: float = 1.0      # operator speed multiplier (0.25..2.0)
    # ── v4.3 JAM fields (BUSKING §5). Frozen defaults = the layer inert:
    # no flash window, no solo, nothing held — the pre-jam render exactly.
    busk_hold: tuple = ()          # held momentary carriers (the §5 strobe
                                   #   options render per-zone in _fx)
    busk_flash: tuple = ()         # per-fixture keys inside a flash window
    busk_flash_white: bool = False  # the flash landed on a downbeat
    busk_solo: tuple = ()          # per-fixture keys solo-held right now


def _beat_s(f: _Frame) -> float:
    """Seconds per beat, with a musical stand-in when the grid is unsure."""
    bpm = f.bpm if (f.beat_reliable and f.bpm > 0.0) else 120.0
    return 60.0 / min(200.0, max(60.0, bpm))


def _bars_hz(f: _Frame, bars: float) -> float:
    """Cycles/sec for one full cycle every `bars` bars of 4/4."""
    return 1.0 / (4.0 * max(0.25, bars) * _beat_s(f))


# Send-ahead for this surface: Art-Net wait + DMX slot time + fixture dimmer
# response, measured/derived in R1 as ~52 ms of the movers' +55..92 ms budget.
# The consumer's own frame quantization is NOT in here — accent_due adds half
# of its own measured poll period, so this stays correct at any DMX_FPS.
MOVER_BEAT_LEAD_S = float(getattr(cfg, "MOVER_BEAT_LEAD_S", 0.052))
# Longest call gap still treated as "our cadence" when accent_due measures its
# own poll period: 0.25 s = 4 fps, slower than any surface the show runs.
_ACCENT_GAP_MAX_S = 0.25


# ──────────────────────────────────────────────────────────────────────
class _MoverProgram(Scene):
    """Shared machinery: bpm-locked phase integrators, beat/pulse edge
    tracking (with the pulse fallback), the lit-motion governor (_aim), the
    dark-snap state machine, boundary-quantized pose timing, per-head
    envelopes sized to whatever is patched, and the ShowFrame fallback.
    Subclasses write render() (and extend _init_state for their own knobs).

    Zone-AWARE as of v2.1: render() resolves (front, floor) through _lines()
    and choreographs the two voices separately — the front voice on the booth
    zone exactly as v2 wrote it, the floor voice on the middle zone via the
    section-6 layers. The governor (_aim) is keyed per head, so both lines
    share one door; the floor's dark snaps ride _floor_fx, the same _DarkSnap
    machinery started with a one-bar delay off the front's own boundary.
    """
    name, label = "program", "Program"

    def __init__(self) -> None:
        self._init_state()

    # ── Lifecycle ─────────────────────────────────────────────────────
    def _init_state(self) -> None:
        self._ph: dict = {}            # integrated phases, keyed by role
        self._env: list = []           # per-head envelopes (sized lazily)
        self._cmd: dict = {}           # last COMMANDED (pan, tilt) per head name
        self._snap_fx = _DarkSnap()    # the dark-move machinery (front voice)
        self._floor_fx = _DarkSnap()   # the floor voice's, one bar behind
        self._pose_mark = None         # (phrase, bar, t) of the last pose move
        # Accent gate state (see accent_due). The counters are adopted on the
        # first rendered frame, so entering never fakes an accent.
        self._acc_call_t = -1.0
        self._acc_period = 0.0
        self._acc_target = -1.0
        self._acc_sched_t = -1e9
        self._acc_seen_beat = -1
        self._acc_seen_pulse = -1
        self._accent = False           # this frame only — never read elsewhere
        self._accent_i = 0             # monotonic: survives missed frames
        self._last_accent_t = -1e9
        self._ripple_t = -1e9
        self._ripple_v = 0.0
        self._pulse_env = 0.0          # scalar unison pulse (drop tail)
        # ── v3 state (SONGBRAIN 5). All neutral by default = exact v2. ──
        self._knobs = _PROFILE_FALLBACK["default"]   # active profile knobs
        self._snap_i = 0               # dark snaps seen (colour cadence)
        self._strobe_used = 0.0        # local per-song strobe metering (s)
        self._strobe_song = ""
        self._strobe_grant_bar = -10   # soft stop: bar of the last grant
        self._gasp = False             # the Director's all-dark beat
        self._converge = 0.0           # 0..1 ceremony glide toward FOCUS
        self._trench_floor = 1.0       # floor-line strip multiplier
        self._cblink = False           # ceremony unison blink window
        # ── v4.3 APRON deployment (CHOREOGRAPHY 10) ──
        self._m_apron = False          # crowd_dip moment, zone reachable
        self._cer_apron = 0.0          # 0..1 ceremony apron-dip envelope
        self._pose_apron = False       # one-shot: _fx_pose authored in-zone
        self._dive_s = 0.0             # wall-clock seconds this program has
        #                                held a head on the strip
        self._dive_now = False         # a dive was authored THIS frame
        self._apron_on: set = set()    # head names currently ON the strip
        #                                (two-band model: their position is
        #                                RAW, so the governor has no opinion
        #                                about them until they come back)
        self._m_name = ""              # active moment ("" = none)
        self._m_age = 0.0
        self._m_beat = 0.5
        self._m_dur = 0.0              # the moment's own length (dip envelope)
        self._busk_speed = 1.0         # busk SPEED (frame.motion_scale),
        #                                folded into _mscale; 1.0 = inert
        # ── v4.3 JAM render state (BUSKING §5) — all empty = pre-jam ──
        self._jam_flash: frozenset = frozenset()   # keys in a flash window
        self._jam_white = False        # the flash rode a downbeat
        self._jam_solo: frozenset = frozenset()    # solo-held keys
        self._jam_held: frozenset = frozenset()    # held carriers (§5 r7)
        self._jam_srate = 1.0          # operator strobe-rate scale
        self._jam_budget_ok = True     # room strobe budget not exhausted
        # ── v4 state (CHOREOGRAPHY 8) — all inert until context grants ──
        self._tier_max = 0             # this frame's license ceiling
        self._fam_granted = ""         # the ONE licensed motion family/frame
        self._fam_seen = set()         # families that ASKED this frame (tests)
        self._arc_gate = False         # SWITCH reveal gate active (Drop Kit)
        self._now_cache = 0.0          # frame time for _fx's gate lookups
        self._flyup = 0.0              # ceremony fly-out ease (RA rank 4/19)
        self._fill_t = -1e9            # per-8-bar fill runner start (RD R4)
        self._fill_phrase = None
        self._rake_t0 = None           # rank 2 beam rake pass clock
        self._rake_dir = 1.0
        self._vol_pair = -1            # rank/RC dark-snap volley state
        self._vol_t0 = -1e9
        self._vol_flip: dict = {}
        self._vol_aim: dict = {}
        self._pop_seen: dict = {}      # rank 5 popcorn per-head cycle marks
        self._lad_rungs: list = []     # rank 12 ladder rungs per head
        self._lad_step = None
        self._lad_walker = -1
        self._lad_t0 = -1e9
        self._nod_t = -1e9             # rank 15 unison nod downbeat
        self._stab_i = 0               # rank 22 beam stab rotation
        self._stab_t = -1e9
        self._stab_snapped = -1
        self._gobo_i = 0               # rank 21 gobo morph ring position
        self._wub_seen_t = -1e9        # last time frame.wub was live
        self._ride_ph_t = None         # frame memo for the ride sweep phase
        self._ride_ph = 0.0            #   (advanced once per frame, not /head)
        self._live_t = None            # frame memo for the drop liveness floor
        self._live_v = (0.0, 0.0, 0.0)  #   (texture dp/dtilt, pump phase)
        self._arc_block = None         # Drop Kit: last seen 8-bar block
        self._arc_reveal = 0           # reveal-variant ring position
        self._arc_dir = 1.0            # per-block direction alternation
        # ── v4.2 binary grammar state (CHOREOGRAPHY §9) ──
        self._bin_state: dict = {}     # per-head hard-cut gate: name ->
        #                                [state, last_flip_t] (<= 10 Hz wall)
        self._tail_hold = -1           # T2 walking flash-out: latched head
        # Fallback clocks, used only when no ShowFrame is attached.
        self._fb_pulse_t = 0.0
        self._fb_pulse_n = 0
        self._fb_beat_n = 0
        self._fb_beat_ph = 0.0

    def enter(self, ctx) -> None:
        # NOTE: ctx.state may still be None here (DMXShow calls enter() at
        # construction time), so this must not touch the audio.
        self._init_state()

    # ── Show state ────────────────────────────────────────────────────
    def _read_show(self, ctx) -> _Frame:
        """The ONE door every published frame walks through — and therefore
        the one place a poisoned field can be made harmless for every
        program at once.

        Every count below goes through _ival, not int(). int(NaN) RAISES,
        and the Director's counters are derived numbers (beat counts from a
        wall period, block indices from a division): one NaN reaching here
        used to raise on EVERY frame, which the runner's per-frame catch-all
        swallows into precisely the reported symptom — heads lit and held on
        their last pose while the fault counter climbs. A bad field must
        cost its own layer's frozen default, never the room."""
        show = getattr(ctx, "show", None)
        if show is None:
            return self._fallback(ctx)
        g = getattr
        return _Frame(
            beat_count=_ival(g(show, "beat_count", 0)),
            pulse_count=_ival(g(show, "pulse_count", 0)),
            next_beat_t=_finite(g(show, "next_beat_t", 0.0) or 0.0),
            beat_lead_ok=bool(g(show, "beat_lead_ok", False)),
            bar_count=_ival(g(show, "bar_count", 0)),
            phrase_count=_ival(g(show, "phrase_count", 0)),
            phrase_pos=_clip01(float(g(show, "phrase_pos", 0.0))),
            section=str(g(show, "section", "steady")),
            build_intensity=_clip01(float(g(show, "build_intensity", 0.0))),
            energy=_clip01(float(g(show, "energy", 0.0))),
            drop_phase=str(g(show, "drop_phase", "none")),
            drop_env=_clip01(float(g(show, "drop_env", 0.0))),
            palette=str(g(show, "palette", "")),
            bpm=_finite(g(show, "bpm", 0.0)),
            beat_reliable=bool(g(show, "beat_reliable", False)),
            profile=str(g(show, "profile", "default") or "default"),
            timeline_conf=_clip01(float(g(show, "timeline_conf", 0.0) or 0.0)),
            bars_to_drop=_finite(g(show, "bars_to_drop", -1.0)
                                 if g(show, "bars_to_drop", None) is not None
                                 else -1.0, -1.0),
            drop_ceremony=_ival(g(show, "drop_ceremony", 0) or 0),
            moment=str(g(show, "moment", "") or ""),
            moment_t0=_finite(g(show, "moment_t0", 0.0) or 0.0),
            moment_until=_finite(g(show, "moment_until", 0.0) or 0.0),
            wub=_clip01(float(g(show, "wub", 0.0) or 0.0)),
            strobe_left=_finite(g(show, "strobe_budget_left", -1.0)
                                if g(show, "strobe_budget_left", None)
                                is not None else -1.0, -1.0),
            song_id=str(g(show, "song_id", "") or ""),
            look=str(g(show, "look", "") or ""),
            drop_bar=_finite(g(show, "drop_bar", -1.0)
                             if g(show, "drop_bar", None) is not None
                             else -1.0, -1.0),
            drop_section_bars=_finite(g(show, "drop_section_bars", -1.0)
                                      if g(show, "drop_section_bars", None)
                                      is not None else -1.0, -1.0),
            drop_block=_ival(g(show, "drop_block", -1)
                             if g(show, "drop_block", None) is not None
                             else -1, -1),
            drop_fill=_clip01(float(g(show, "drop_fill", 0.0) or 0.0)),
            drop_arc=str(g(show, "drop_arc", "") or ""),
            drop_escalation=_ival(g(show, "drop_escalation", 0) or 0),
            drop_count=_ival(g(show, "drop_count", 0) or 0),
            drop_hit=str(g(show, "drop_hit", "") or ""),
            drop_block_off=_ival(g(show, "drop_block_off", 0) or 0),
            ceremony_pose=str(g(show, "ceremony_pose", "") or ""),
            strobe_rate=max(0.0, _finite(g(show, "strobe_rate", 1.0)
                                         if g(show, "strobe_rate", None)
                                         is not None else 1.0, 1.0)),
            motion_scale=_finite(g(show, "motion_scale", 1.0)
                                 if g(show, "motion_scale", None) is not None
                                 else 1.0, 1.0),
            busk_hold=tuple(g(show, "busk_hold", ()) or ()),
            busk_flash=tuple(g(show, "busk_flash", ()) or ()),
            busk_flash_white=bool(g(show, "busk_flash_white", False)),
            busk_solo=tuple(g(show, "busk_solo", ()) or ()),
        )

    def _fallback(self, ctx) -> _Frame:
        """No Director attached: synthesise the same clocks from AudioState so
        every program still runs standalone. The counters are ours and
        monotonic; the edges come from timestamps and a phase wrap, never from
        a one-frame boolean."""
        st = getattr(ctx, "state", None)
        if st is None:
            return _Frame()
        now = _now(ctx)

        lpt = float(getattr(st, "last_pulse_t", 0.0))
        if lpt > self._fb_pulse_t:
            self._fb_pulse_t = lpt
            self._fb_pulse_n += 1

        bpm = float(getattr(st, "bpm", 0.0))
        reliable = float(getattr(st, "grid_confidence", 0.0)) >= 0.4 and bpm > 0
        ph = _clip01(float(getattr(st, "beat_phase", 0.0)))
        if reliable and ph + 1e-6 < self._fb_beat_ph:
            self._fb_beat_n += 1
        self._fb_beat_ph = ph

        # Phrase clock from trusted beats when we have them, else a 120 BPM
        # stand-in so formations still change on something musical-shaped.
        bars = int(getattr(cfg, "PHRASE_BARS", 8))
        bpp = max(4, 4 * bars)
        if reliable:
            beats = self._fb_beat_n
            bar_count, phrase_count = beats // 4, beats // bpp
            phrase_pos = ((beats % bpp) + ph) / bpp
        else:
            cyc = now / (bpp * 0.5)
            bar_count, phrase_count = int(now / 2.0), int(cyc)
            phrase_pos = cyc % 1.0

        # Same piecewise envelope the Director publishes, so drop_slam behaves
        # identically with or without one.
        hit_s = float(getattr(cfg, "DROP_HIT_S", 0.5))
        burst_s = float(getattr(cfg, "DROP_BURST_S", 2.6))
        tail_s = float(getattr(cfg, "DROP_TAIL_S", 8.0))
        ldt = float(getattr(st, "last_drop_t", 0.0))
        age = (now - ldt) if ldt > 0 else 1e9
        if age < hit_s:
            phase, env = "hit", 1.0
        elif age < burst_s:
            phase = "burst"
            env = 1.0 - 0.35 * ((age - hit_s) / max(1e-6, burst_s - hit_s))
        elif age < tail_s:
            phase = "tail"
            env = 0.65 * (1.0 - (age - burst_s) / max(1e-6, tail_s - burst_s))
        else:
            phase, env = "none", 0.0

        return _Frame(
            beat_count=self._fb_beat_n,
            pulse_count=self._fb_pulse_n,
            bar_count=bar_count,
            phrase_count=phrase_count,
            phrase_pos=_clip01(phrase_pos),
            section=str(getattr(st, "section", "steady")),
            build_intensity=_clip01(float(getattr(st, "build_intensity", 0.0))),
            energy=_level(ctx),
            drop_phase=phase,
            drop_env=_clip01(env),
            palette="",
            bpm=bpm,
            beat_reliable=reliable,
        )

    def _sync(self, ctx) -> _Frame:
        """Read the show state and advance the accent edge detector. Every
        render() starts with this. v3: also resolves the genre profile and
        the ceremony / moment overlays for the frame — all neutral when the
        Director publishes nothing, so v2 renders untouched."""
        f = self._read_show(ctx)
        self._knobs = _profile_knobs(f.profile)
        # busk SPEED (§1.9): clamped to the documented band here as well as
        # in the Director, so a hand-built frame cannot race the rig.
        self._busk_speed = min(2.0, max(0.25, float(f.motion_scale or 1.0)))
        hit = self.accent_due(_now(ctx), f, MOVER_BEAT_LEAD_S)
        self._accent = hit
        if hit:
            self._accent_i += 1
            self._last_accent_t = _now(ctx)
        self._ceremony_sync(ctx, f)
        self._moment_sync(ctx, f)
        # v4.4: the program's own strip clock, mirroring the fixture's dwell
        # meter (up while dipped, down while clear) — see _apron_budget_ok.
        if self._dive_now:
            self._dive_s += _dt(ctx)
        else:
            self._dive_s = max(0.0, self._dive_s - _dt(ctx))
        self._dive_now = False
        # v4.3 JAM (BUSKING §5): the per-fixture flash/solo + the §5 strobe
        # holds, parsed once per frame and applied at the _fx last stop.
        self._jam_flash = frozenset(f.busk_flash)
        self._jam_white = bool(f.busk_flash_white)
        self._jam_solo = frozenset(f.busk_solo)
        self._jam_held = frozenset(f.busk_hold)
        self._jam_srate = max(0.0, float(f.strobe_rate))
        self._jam_budget_ok = not (0.0 <= f.strobe_left < 1e-3)
        # v4 license state: reset per frame — the ceiling comes from frame
        # context, the family latch enforces ONE coherent gesture at a time.
        self._fam_granted = ""
        self._fam_seen = set()
        self._tier_max = self._license_ceiling(f)
        self._arc_gate = False
        self._pose_apron = False       # v4.3: the dive latch never crosses
        #                                a frame boundary
        self._now_cache = _now(ctx)
        self._fill8_sync(ctx, f)
        return f

    # ── v4 three-tier motion license (CHOREOGRAPHY 8.1; annex RA) ─────
    def _license_ceiling(self, f: _Frame) -> int:
        """The tier the FRAME context grants: 2 (impact) inside published
        drop-arc blocks, 1 (peak) in peak/impact looks and fill bars, else
        0 (groove — today's rule). Frozen defaults leave this at 0, so a
        show with no v4 Director renders exactly v2/v3."""
        if f.drop_block >= 0 and f.drop_arc:
            return 2
        if (f.look in ("peak", "impact") or f.drop_fill > 0.0
                or (f.beat_reliable and f.bar_count % 8 == 7)):
            return 1
        return 0

    def _lic(self, tier: int, family: str, travel: float = 1.0) -> int:
        """Authoring-side license grant — every catalog gesture that wants
        a fast LIT move asks here first. Three refusals, all downgrading to
        groove (never to darkness — the dark-move rule stays available):
        the frame's ceiling; travel < 0.3 arc (fast small wiggle IS the
        amateur signature); and a SECOND motion family in the same frame —
        line-coherence means the room does one fast thing at a time. The
        gestures themselves keep per-head stagger <= COHERE_STEP_S and
        period detune <= COHERE_DETUNE, so a granted family is coherent by
        construction."""
        self._fam_seen.add(family)
        if tier <= 0:
            return 0
        t = min(int(tier), int(self._tier_max))
        if t <= 0 or travel < LICENSE_MIN_TRAVEL:
            return 0
        if self._fam_granted and family != self._fam_granted:
            return 0
        self._fam_granted = family
        return t

    # ── v3 profile modulation (SONGBRAIN 5.2) ─────────────────────────
    def _mscale(self) -> float:
        """motion_scale, clamped so a bad profile can neither freeze nor race
        the rig. It scales AUTHORED glide rates only — the _aim governor still
        owns the 0.5 arc/s lit ceiling regardless, so nothing here can push a
        lit move past it.

        v4 (BUSKING §1.9): the operator's SPEED fader multiplies the
        profile's value — same clamps, same authored-rates-only scope, and
        1.0 (the frozen default) is the profile behaviour bit-exact."""
        try:
            ms = float(self._knobs.get("motion_scale", 1.0))
        except (TypeError, ValueError):
            ms = 1.0
        ms = min(1.5, max(0.25, ms))
        return min(3.0, max(0.1, ms * self._busk_speed))

    def _mbars(self, bars: float) -> float:
        """Bars-per-cycle for a POSITION layer, stretched by motion_scale
        (0.5 = glides at half rate: house_melodic's 8-30 s language)."""
        ms = self._mscale()
        return bars if ms == 1.0 else bars / ms

    def _msecs(self, s: float) -> float:
        """Wall-clock period for a POSITION layer, same scaling."""
        ms = self._mscale()
        return s if ms == 1.0 else s / ms

    def _halftime(self) -> bool:
        """Chase/step clocks derive from the HALF tempo (dnb / dubstep_bass:
        the pulse lives at 85-88 while the grid runs 170-176)."""
        return bool(self._knobs.get("halftime", False))

    def _step_hit(self) -> bool:
        """The accent for chase/step layers: every accent, or every other one
        under halftime. Phase/pattern math keeps the full-rate counters."""
        return self._accent and (not self._halftime()
                                 or self._accent_i % 2 == 0)

    def _step_i(self) -> int:
        """Step index for alternation layers, halved under halftime."""
        return self._accent_i // 2 if self._halftime() else self._accent_i

    def _color_step_due(self) -> bool:
        """Whether THIS dark snap carries the colour step. color_cadence 1
        (default) = every snap, exactly v2; house_melodic holds colour for 8
        snaps — restraint IS the look."""
        try:
            every = max(1, int(self._knobs.get("color_cadence", 1)))
        except (TypeError, ValueError):
            every = 1
        self._snap_i += 1
        return self._snap_i % every == 0

    def _strobe_grant(self, ctx, f: _Frame, rate: float) -> float:
        """Every WANTED strobe rate passes through here ONCE per frame (not
        per head — the budget is metered in wall seconds). Three lowers, in
        order: the profile's Hz cap, the Director's published remaining
        budget (frame.strobe_budget_left), and the local per-song meter
        against the profile's own budget — so an absent Director field cannot
        un-cap a genre look. The structural fixture caps (STROBE_MAX, the
        10 Hz house rule) stay underneath and always win. Neutral (default
        profile, nothing published) returns the rate untouched = v2."""
        if rate <= 0.0:
            return 0.0
        # v4 (BUSKING §1.9): the operator's STROBE-RATE fader scales every
        # AUTHORED rate on its way in; the caps below are untouched by it
        # and still always win. 1.0 (frozen default) = bit-exact.
        rate *= max(0.0, float(f.strobe_rate))
        if rate <= 0.0:
            return 0.0
        per = float(getattr(cfg, "MOVER_STROBE_HZ_PER_RATE", 20.0))
        if per > 0.0:
            try:
                hz_cap = float(self._knobs.get("strobe_max_hz", 10.0))
            except (TypeError, ValueError):
                hz_cap = 10.0
            rate = min(rate, hz_cap / per)
        if 0.0 <= f.strobe_left < 1e-3:
            # Director says the song's budget is spent. SOFT stop: a strobe
            # already granted this bar finishes its bar (a hard mid-gesture
            # cut reads as a fault); nothing new starts.
            if self._strobe_grant_bar != int(f.bar_count):
                return 0.0
        try:
            budget = float(self._knobs.get("strobe_budget_s", -1.0))
        except (TypeError, ValueError):
            budget = -1.0
        if budget >= 0.0:
            if f.song_id != self._strobe_song:
                self._strobe_song, self._strobe_used = f.song_id, 0.0
            if self._strobe_used >= budget:
                return 0.0
            self._strobe_used += _dt(ctx)
        self._strobe_grant_bar = int(f.bar_count)
        return rate

    # ── v3 ceremony (SONGBRAIN 3 timeline, R4 rank 1) ─────────────────
    def _ceremony_sync(self, ctx, f: _Frame) -> None:
        """Trench / convergence / blinks from the Director's countdown.
        bars_to_drop < 0 (no timeline) leaves everything neutral = v2. The
        gates (confidence, re-confirmation, abort) are the Director's: it
        simply stops publishing the countdown and these ease back out."""
        self._trench_floor = 1.0
        self._converge = 0.0
        self._cblink = False
        self._flyup = 0.0
        self._cer_apron = 0.0
        btd, lvl = f.bars_to_drop, f.drop_ceremony
        if btd < 0.0 or lvl <= 0:
            return
        trench = float(getattr(cfg, "CEREMONY_TRENCH_BARS", 16.0))
        strip2 = float(getattr(cfg, "CEREMONY_STRIP2_BARS", 8.0))
        conv = float(getattr(cfg, "CEREMONY_CONVERGE_BARS", 4.0))
        blink = float(getattr(cfg, "CEREMONY_BLINK_BARS", 1.0))
        if lvl >= 3 and btd <= trench:
            # THE TRENCH strips layers: the floor line hands the room back
            # to the front, fading across -16 -> -8 bars, gone by strip two.
            # Perceived light goes DOWN while the music rises: stored tension.
            self._trench_floor = _clip01((btd - strip2)
                                         / max(1e-6, trench - strip2))
        if lvl >= 2 and btd <= conv:
            # CONVERGENCE: everyone glides toward FOCUS over the dancefloor.
            # 0.5 arc/s reaches it comfortably inside 4 bars; _aim enforces.
            self._converge = _ease(_clip01(1.0 - btd / conv))
            # v4.3 (CHOREOGRAPHY 10.1): the reveal ring alternates the
            # convergence between plain FOCUS and FOCUS-with-an-APRON-DIP.
            # The Director owns the alternation (frame.ceremony_pose) and
            # this end owns the safety: no published zone, no dip, ever.
            # The dip is an ENVELOPE inside the convergence, not a new
            # target — it opens over -4→-2 bars and is back on FOCUS by the
            # blink bar, because the unison blinks are the ceremony's
            # payoff and finalize() caps an in-zone dimmer at 0.4. So the
            # room dives at the crowd and is up again for the four hits.
            if f.ceremony_pose == "apron" and _apron_prog() is not None:
                x = _clip01((conv - btd) / max(1e-6, conv - blink))
                self._cer_apron = _ease(_clip01(
                    (x if x < 0.5 else 1.0 - x) / 0.5))
        if lvl >= 1 and btd <= blink:
            # Final bar: room-wide unison blinks on the beats. Timestamp-
            # gated exactly like build_rise's own — a missed frame costs
            # brightness, never the blink.
            self._cblink = (_now(ctx) - self._last_accent_t) < 0.12
        if lvl >= 3 and btd <= blink:
            # v4 FLY-OUT (RA rank 4 + 19): across the ceremony's final bar
            # the beams peel up and away toward SKY, L→R ~65 ms apart — a
            # lit glide (≈0.18 arc of tilt in one bar, far inside the lit
            # rate), so no license needed. The gasp gives the dark beat and
            # the slam's own snap IS the fly-in. Level 3 only: the peel is
            # part of the full strip-down grammar, not every blink bar.
            self._flyup = _ease(_clip01(1.0 - btd / max(1e-6, blink)))

    # ── v3 moments (R4 rank 3d) — one-shots layered OVER the look ─────
    # v4 (CHOREOGRAPHY 8.5 / RB M3): "scissor_hero" is the Director's laser
    # hero slot — it lasts one full phrase, so its window is PHRASE_BARS.
    # v4.3 (CHOREOGRAPHY 10.1): "crowd_dip" is the APRON moment — the peak
    # fallback's third voice. TWO bars: the dive is 1/4 of it, the lift the
    # last 1/4, so the wire sits in the zone for about half the window
    # (≈1.9 s at 124 BPM) and never reaches MH_APRON_DWELL_S — the fixture's
    # auto-lift stays the backstop it is meant to be, not the choreography.
    _MOMENT_BARS = {"room_wave": 2.0, "unison_hit": 0.25, "spotlight": 2.0,
                    "call_response": 1.0, "heartbeat": 2.0,
                    "laser_statement": 0.5, "re_hit": 1.0, "crowd_dip": 2.0,
                    "strobe_chase": 8.0,   # §5 r7 chase A: one 8-bar block
                    "scissor_hero": float(getattr(cfg, "PHRASE_BARS", 8))}

    @staticmethod
    def _dip_env(x: float) -> float:
        """The apron dive envelope over a 0..1 moment age: down over the
        first quarter, held, up over the last quarter. Never a snap — the
        governor would clamp one anyway and a lit jump into the crowd's
        airspace is the one move that must always read as deliberate."""
        x = _clip01(x)
        if x < 0.25:
            return _ease(x / 0.25)
        if x > 0.75:
            return _ease((1.0 - x) / 0.25)
        return 1.0

    def _moment_sync(self, ctx, f: _Frame) -> None:
        """Parse frame.moment against the room-shared t0. Every moment self-
        expires here even if the Director forgets to clear the field.

        Duration authority (v4.1): frame.moment_until — the Director's own
        moment clock, built from the octave-reconciled _tl_period — when it
        is published; the local bpm table is only the fallback for frames
        that do not carry it. frame.bpm can legitimately sit an octave off
        the reconciled grid (a locked song whose artifact grid failed
        _grid_vouches with a double-time live lock), and a private
        bpm-derived timer then unfreezes the scissor hero's supporting cast
        4+ bars before the blades stop leading."""
        self._m_name = ""
        self._gasp = False
        self._m_apron = False
        name = f.moment
        if not name:
            return
        beat = _beat_s(f)
        age = _now(ctx) - f.moment_t0 if f.moment_t0 > 0.0 else -1.0
        if name == "gasp":
            # THE GASP: the Director's all-dark beat before the slam. Honour
            # its clock — dark from moment_t0 for exactly one beat.
            self._gasp = 0.0 <= age < beat
            return
        until = float(f.moment_until or 0.0)
        if f.moment_t0 > 0.0 and until > f.moment_t0:
            dur = until - f.moment_t0     # the moment clock: the authority
        else:
            dur = 4.0 * beat * self._MOMENT_BARS.get(name, 0.0)
        if dur <= 0.0 or age < 0.0 or age >= dur:
            return                        # unknown or expired: neutral
        if name == "crowd_dip":
            # The one moment whose whole content is an aim: with no
            # calibrated zone there is nothing to render and we refuse it
            # outright rather than posing "the lowest safe look" under a
            # name the room reads as a dive. The Director may keep asking;
            # an uncalibrated rig simply never spends the budget.
            if _apron_prog() is None:
                return
            self._m_apron = True
        self._m_name = name
        self._m_age = age
        self._m_beat = beat
        self._m_dur = dur

    def _fx(self, dim: float, i: int, n: int, zone: str = "front"):
        """(dimmer, force_white) after the ceremony + moment overlays. The
        LAST stop before set_dimmer at every site in every program. Neutral
        frames return the input bit-identical — this is where 'degrades to
        v2' is enforced, not hoped for."""
        if self._gasp:
            return 0.0, False             # darkness wins everything
        if self._arc_gate:
            # The Drop Kit's SWITCH arrival: while a block-boundary dark
            # snap runs, every gesture's dim rides the reveal gate — one
            # mechanism for every arc block, applied at the same last stop
            # as every other overlay.
            fx = self._floor_fx if zone == "floor" else self._snap_fx
            dim *= fx.gate(i, n, self._now_cache)
        white = False
        if zone == "floor" and self._trench_floor < 1.0:
            dim *= self._trench_floor
        m = self._m_name
        if m:
            a, b = self._m_age, self._m_beat
            bar = 4.0 * b
            if m == "unison_hit":
                dim = max(dim, 1.0)       # every surface pops the accent
            elif m == "room_wave":
                # One wavefront down the depth axis: triangle and ceiling
                # lead, the front line crests at ~1 bar, the floor half a
                # bar later, the laser pop answers (R4 3d).
                crest = bar * (1.0 if zone == "front" else 1.5)
                x = abs(a - crest) / (0.25 * bar)
                if x < 1.0:
                    dim = max(dim, 0.5 + 0.5 * math.cos(math.pi * x))
            elif m == "spotlight":
                # The room dips to 0.2; the centre pairs hold FOCUS white
                # over the dancefloor (the one non-drop use of white).
                if _pair(i, n) == 0:
                    dim, white = 1.0, True
                else:
                    dim *= 0.2
            elif m == "call_response":
                # The front asks two beats; the floor answers two beats.
                if zone == "front":
                    if a < 2.0 * b:
                        dim = max(dim, 0.9)
                elif a >= 2.0 * b:
                    dim = max(dim, 0.9)
            elif m == "heartbeat":
                # Halftime dim pulses — a thump every 2 beats, decaying.
                ph = (a % (2.0 * b)) / (2.0 * b)
                dim *= 0.35 + 0.65 * math.exp(-4.0 * ph)
            elif m == "laser_statement":
                dim *= 0.55               # everyone holds; the laser arrives
            elif m == "re_hit":
                # RD R2c: the 1-bar re-hit ACCENT — a plan drop that re-fired
                # into a live envelope. Snap + white pop on the first beat
                # (the promised accent), then the bar decays back to the
                # program's own level; never a full impact re-entry.
                if a < b:
                    dim, white = 1.0, True
                else:
                    dim = max(dim, _clip01(1.0 - (a - b) / max(1e-6,
                                                               bar - b)))
            elif m == "scissor_hero":
                # RB M3 hero slot: the movers are SUPPORTING CAST — frozen
                # on WALL at 0.15 while the blades own the room for one
                # phrase. Position side in _fx_pose; the ceiling's 40% is
                # the Director's (folded into room_dim -> grand_master).
                dim = min(dim, float(getattr(cfg, "SCISSOR_HERO_MOVER_DIM",
                                             0.15)))
            elif m == "crowd_dip" and zone != "floor":
                # v4.3 (10.1): the dive is a WASH, not a beam show. The
                # author-side level matches g_crowd_dip's 0.35; finalize()
                # binds the real ceiling (MH_APRON_DIM_MAX) on every in-zone
                # wire frame, so this is the polite half of a double bind.
                dim = min(dim, 0.35)
            elif m == "strobe_chase":
                # v4.3 (BUSKING §5 r7): chase A — ONE tap-latched 8-bar
                # block, a white runner walking the booth line at 16th rate
                # over a held-low base. The Director bills the whole window
                # into the room strobe budget; a spent budget renders the
                # base and no runner (degraded, never a strobe the meter
                # is not counting).
                if zone == "front" and self._jam_budget_ok:
                    step = max(0.04, b / 4.0)
                    if i == int(a / step) % max(1, n):
                        dim, white = 1.0, True
                    else:
                        dim *= 0.35
                else:
                    dim *= 0.35
        # ── v4.3 JAM layer (BUSKING §5): per-fixture flash/solo + the r7
        # strobe holds — applied at the same last stop as every overlay, so
        # the accent path IS the flash path. All-empty = bit-identical.
        key = ("mid%d" % (i + 1)) if zone == "floor" else ("booth%d" % (i + 1))
        if self._jam_solo:
            on_solo = (key in self._jam_solo
                       or (zone == "floor" and "floor" in self._jam_solo))
            if on_solo:
                dim = max(dim, 0.9)       # solo-hold: THAT head stays lit
            else:
                # "the show dims 0.3 around it" — per-head, so the soloed
                # head never pays its own dim (grand_master would).
                dim *= _clip01(float(getattr(cfg, "JAM_SOLO_DIM", 0.3)))
        if self._jam_flash and (key in self._jam_flash
                                or (zone == "floor"
                                    and "floor" in self._jam_flash)):
            # the beat-quantized flash pop on THAT head: current palette,
            # white when the quantized instant was a downbeat (§5 grammar)
            dim = 1.0
            white = white or self._jam_white
        if self._jam_held and self._jam_budget_ok:
            # the §5 r7 HOLD strobes the show-level overlay cannot reach
            # per-zone: a dim-gated square at <= 10 Hz (house rule, always),
            # scaled by the operator's STROBE-RATE fader like every
            # authored rate. Dead-man + budget metering live upstream.
            hz = min(10.0, 9.0 * self._jam_srate)
            lit_now = hz > 0.0 and (self._now_cache * hz) % 1.0 < 0.5
            if "strobe_bar" in self._jam_held:          # full-room bar
                if lit_now:
                    dim, white = 1.0, True
                else:
                    dim = 0.0
            elif "strobe_front" in self._jam_held:      # spatial front/floor
                if zone == "front":
                    dim = 1.0 if lit_now else 0.0
                else:
                    dim *= 0.3
        if self._cblink:
            return 1.0, True              # the -1 bar unison blink, all heads
        return _clip01(dim), white

    def _apron_pose(self, i: int, n: int, scan: float = 0.5):
        """RAW (pan, tilt) on the calibrated apron strip for head i, or None
        while the zone is unavailable. `scan` (0..1) walks the whole line
        along the strip so the wash travels instead of staring.

        RAW, not program space: see _apron_prog. Only _aim(apron=True) —
        which is the only consumer — knows what to do with these numbers."""
        zone = _apron_prog()
        if zone is None:
            return None
        lo_p, hi_p, tv = zone
        return (lo_p + (hi_p - lo_p) * _clip01(0.5 + _spread(i, n) * 0.7
                                               + 0.2 * (scan - 0.5)), tv)

    def _fx_pose(self, i: int, n: int, pan: float, tilt: float,
                 zone: str = "front"):
        """Ceremony convergence (and spotlight's centre-pair FOCUS) blended
        over the authored pose, ahead of _aim — the governor keeps the glide
        lit-legal at any distance. Neutral = untouched.

        v4.3 (CHOREOGRAPHY 10.1): also the APRON overlays — the crowd_dip
        moment and the ceremony's apron alternate. Both are blends toward
        _apron_pose, and both LATCH self._pose_apron, which is the one-shot
        the very next _aim() consumes to widen its tilt clamp. The latch
        (rather than a widened clamp for the whole moment) is deliberate:
        the crowd-safe band must stay clamped for every aim this program
        authors that is NOT the sanctioned dive.

        `zone` exists for those overlays alone: the apron is the strip of
        floor in front of the BOOTH, so only the booth line's throw reaches
        it, and the zone's geometry is expressed in the BOOTH heads'
        calibrated arc — a middle head handed the same numbers aims at
        somewhere nobody surveyed. Every floor-voice call site passes
        zone="floor"; the ceremony and hero overlays are unaffected."""
        if self._m_name == "scissor_hero":
            # RB M3: the supporting cast FREEZES on WALL for the hero
            # phrase — the governor glides there at the lit rate.
            pan, tilt = _wall(i, n)
        w = self._converge
        if self._m_name == "spotlight" and _pair(i, n) == 0:
            w = 1.0
        if w > 0.0:
            fp, ft = _focus(i, n)
            pan, tilt = pan + (fp - pan) * w, tilt + (ft - tilt) * w
        # A dive is a STATE, not a blend. The dip envelope used to
        # interpolate the pose toward the strip, which only made sense while
        # "half way there" was a legal place to point — under the real
        # geometry every pose between the two bands is the crowd's faces.
        # So: the crowd_dip MOMENT is on the strip for its whole window
        # (its envelope's ramps were the old blend's travel, and the travel
        # is the fixture's dark transit now — spending the ramps on it again
        # would leave a two-bar moment with half a second of wash), while
        # the ceremony's slow apron envelope keeps its musical half-way
        # threshold.
        aw = 0.0 if zone == "floor" else self._cer_apron
        dive = aw >= APRON_DIVE_W
        if (self._m_apron and self._m_name == "crowd_dip"
                and zone != "floor"):
            dive = True
        if dive and self._apron_budget_ok():
            ap = self._apron_pose(i, n)
            if ap is not None:
                pan, tilt = ap
                self._pose_apron = True
        fl = self._flyup
        if fl > 0.0:
            # The sequential peel: heads leave L→R, each starting a little
            # after its neighbour (RA rank 19), all riding one ease.
            x = _clip01(fl * 1.3 - 0.3 * _pos(i, n))
            tilt = tilt + (0.84 - tilt) * _ease(x)
            self._pose_apron = False      # the peel is a lift, never a dive
        return pan, tilt

    # ── Scheduled beat accents (SONGBRAIN 1.2) ────────────────────────
    def accent_due(self, now: float, frame, lead_s: float = 0.0) -> bool:
        """True on the ONE call that should carry this grid beat's accent.

        SCHEDULED path — a frame with `beat_lead_ok`: the accent is issued on
        the poll NEAREST `next_beat_t - lead_s`, latched per grid beat so one
        beat fires exactly once however fast we are called. "Nearest", not "the
        first poll at or after": a consumer running at F Hz can only land
        within 1/(2F) of any instant, so firing on the first poll PAST the
        target is systematically half a frame late — which is exactly the
        +12.1 ms R1 measured on this 40 fps path. The half-frame term comes
        from this helper's OWN observed call interval, so one config lead per
        surface stays correct at 20, 40, 50 and 72 fps alike.

        FALLBACK — no grid trust, no eta, no Director: exactly the v2 edge this
        replaces, so every anticipatory behaviour degrades to reactive
        behaviour instead of forking. Beat when the grid is trusted, pulse
        otherwise; counters compared with !=, so a Director restart re-syncs
        instead of going deaf.

        beat_count keeps every phase and pattern job it already had — only the
        ACCENT moved onto the schedule.
        """
        # Our own cadence — half of it is the centring term.
        prev = self._acc_call_t
        self._acc_call_t = now
        if prev > 0.0:
            gap = now - prev
            if 0.0 < gap <= _ACCENT_GAP_MAX_S:
                self._acc_period = (gap if self._acc_period <= 0.0 else
                                    self._acc_period + 0.25 * (gap - self._acc_period))

        beat_s = _beat_s(frame)
        nbt = float(getattr(frame, "next_beat_t", 0.0) or 0.0)
        if bool(getattr(frame, "beat_lead_ok", False)) and nbt > 0.0:
            # One latch per grid beat: the Director republishes next_beat_t
            # every tick and it wobbles by milliseconds, while a genuinely new
            # beat (or a re-anchored clock) moves it by half a period or more.
            if abs(nbt - self._acc_target) < 0.5 * beat_s:
                return False
            if now + lead_s + 0.5 * self._acc_period < nbt:
                return False              # armed, but the beat is still ahead
            self._acc_target = nbt
            self._acc_sched_t = now
            return True

        beat = int(getattr(frame, "beat_count", 0) or 0)
        pulse = int(getattr(frame, "pulse_count", 0) or 0)
        if self._acc_seen_beat < 0:          # adopt: entering never fakes one
            self._acc_seen_beat, self._acc_seen_pulse = beat, pulse
            return False
        if bool(getattr(frame, "beat_reliable", False)):
            hit = beat != self._acc_seen_beat
        else:
            hit = pulse != self._acc_seen_pulse
        self._acc_seen_beat, self._acc_seen_pulse = beat, pulse
        # A grid that loses trust between our early accent and the beat it
        # anticipated must not fire that same beat a second time down here.
        if hit and (now - self._acc_sched_t) < 0.5 * beat_s:
            return False
        return hit

    # ── v4.2 hard-cut intensity gate (CHOREOGRAPHY 9.1) ───────────────
    def _bin(self, key: str, want: bool, now: float) -> bool:
        """The per-head BINARY gate — every hard-cut ON/OFF walks through
        here. Structural and wall-clock: a head's binary state may not
        complete on/off cycles faster than BIN_GATE_HZ (<= the 10 Hz house
        rule), so a flip asked for sooner than half a cycle after the last
        one is HELD, never delivered early. A refused flip is delivered on
        the first frame the gate reopens, so a fast walk degrades to the
        cap instead of aliasing against it."""
        st = self._bin_state.get(key)
        if st is None:
            st = [bool(want), now - 1.0]
            self._bin_state[key] = st
            return st[0]
        if bool(want) != st[0] and (now - st[1]) >= 0.5 / BIN_GATE_HZ:
            st[0] = bool(want)
            st[1] = now
        return st[0]

    # ── The apron door (two-band model, CHOREOGRAPHY 8.6) ─────────────
    def _apron_budget_ok(self) -> bool:
        """May this program still hold a head on the strip?

        The fixture's MH_APRON_DWELL_S auto-lift is a BACKSTOP: it exists so
        that a stuck or crashed program cannot park a beam on the floor. A
        gesture that routinely runs into it has made the safety net part of
        the choreography — and the backstop does not lift musically, it
        parks the head dark against the boundary until the program stops
        asking. The crowd_dip's own window is TWO BARS, which is longer than
        the dwell at any BPM under ~124, so gestures end themselves at 80%
        of the fixture's budget and lift on their own terms. The meter
        mirrors the fixture's: up while dipped, down while clear."""
        return self._dive_s < 0.8 * max(1.0, float(
            getattr(cfg, "MH_APRON_DWELL_S", 3.9)))

    def _apron_raw(self, h, pan: float, tilt: float) -> bool:
        """Write a RAW apron aim. True when it landed, False to fall back.

        This is the ONE write in the module that bypasses the calibrated-arc
        mapping, and it bypasses the lit-motion governor too, because the
        move it makes is not lit motion: it is a DARK TRANSIT across the
        forbidden gap. Snap, both directions, dark on the wire the whole way
        (MovingHead.finalize enforces that, not this), relighting only once
        the beam is inside the target band.

        Refused for anything that is not a 16-bit BOOTH head: the strip is
        the floor in front of the BOOTH, its geometry is expressed in the
        booth line's own raw space, and a middle head handed the same
        numbers aims at somewhere nobody surveyed. Refused with no zone,
        so every caller keeps the fallback it already has for an
        uncalibrated rig."""
        z = _apron_prog()
        box = _apron_box()
        if z is None or box is None:
            return False
        if not (hasattr(h, "PAN_FINE") and hasattr(h, "set_tilt_raw")):
            return False
        lo_p, hi_p, tv = z
        pan = min(hi_p, max(lo_p, _clip01(pan)))
        # A caller may aim shallower/deeper on the strip, never outside the
        # band the room was surveyed at (the fixture would black it out).
        tilt = min(box[3], max(box[2], _clip01(tilt) if tilt is not None
                               else tv))
        h.snap = True
        h.set_pan_raw(pan)
        h.set_tilt_raw(tilt)
        self._dive_now = True
        # Program space no longer describes this head: drop the governor's
        # memory so the next program-space aim adopts instead of gliding
        # out of a pose the beam is not in.
        self._cmd.pop(h.name, None)
        self._apron_on.add(h.name)
        return True

    # ── The lit-motion governor ───────────────────────────────────────
    def _aim(self, ctx, h, pan: float, tilt: float,
             snap: bool = False, tier: int = 0, apron: bool = False,
             low: bool = False) -> None:
        """The ONE door every position command walks through.

        Lit motion is limited to the LICENSED rate against what THIS program
        last commanded, derived from ctx.dt — so authored motion always fits
        inside the fixture's slew budget and renders exactly as written, at
        40 fps or any other. `tier` is the motion-license tier ALREADY
        granted by _lic() (0 = groove, today's 0.5; 1 = peak 0.9; 2 = impact
        1.15 — 82% of the slew budget, so the finalize() clamp never touches
        licensed motion either). Callers that never ask for a license get
        tier 0 and exact v2 behaviour. Keyed by head NAME (unique per
        patch), so the front and floor voices share one governor without
        caring how long either line is. snap=True (a dark-move jump, a drop
        hit) bypasses the governor AND marks the head's snap flag so
        finalize() lets it through. Tilt is clamped to the crowd-safe band
        before anything else — except `apron=True`, the calibrated down-tilt
        dip (CHOREOGRAPHY 8.6), whose coordinates are RAW and leave program
        space through _apron_raw (the two-band model: the strip is a second
        band, not a deeper corner of this one); and `low=True`, the v4.2
        down_matrix band (CHOREOGRAPHY 9.3) — the LOW end of the
        user-calibrated window itself, still inside the calibrated arc by
        construction, with the DOWN_ZONE_DIM_CAP living beside every
        set_dimmer the down gestures make."""
        pan = _clip01(pan)
        if self._pose_apron:
            # _fx_pose just authored the sanctioned dive for THIS head —
            # consumed here so the raw door can never outlive the one aim
            # it was granted for.
            self._pose_apron = False
            apron = True
        if apron and self._apron_raw(h, pan, tilt):
            return                      # raw aim: no governor, no clamp
        # Not an apron aim (or no zone / not a booth head): program space,
        # crowd-safe clamp, exactly as before.
        if low:
            tilt = min(TILT_CEIL, _clip01(tilt))
        else:
            tilt = _tilt(tilt)
        if h.name in self._apron_on:
            # Leaving the strip. The way back crosses the forbidden gap, so
            # it is the same DARK TRANSIT the way in was: a snap, dark on
            # the wire until the beam is inside the show band again. The
            # governor's memory is program space and the head is not in it,
            # so this aim is adopted rather than glided into.
            self._apron_on.discard(h.name)
            snap = True
        prev = self._cmd.get(h.name)
        if prev is None and not snap:
            # (Re)entry: glide in from the fixture's physical position
            # instead of teleporting the COMMAND across the room and
            # leaving the slew clamp to smear the difference (see
            # _wire_pose). No wire memory = adopt the target, as before.
            prev = _wire_pose(h)
        if snap:
            h.snap = True
        elif prev is not None:
            rate = (LIT_RATE_PER_S, LIT_RATE_PEAK,
                    LIT_RATE_IMPACT)[max(0, min(2, int(tier)))]
            lim = rate * _dt(ctx)
            dp, dtl = pan - prev[0], tilt - prev[1]
            if dp > lim:
                pan = prev[0] + lim
            elif dp < -lim:
                pan = prev[0] - lim
            if dtl > lim:
                tilt = prev[1] + lim
            elif dtl < -lim:
                tilt = prev[1] - lim
        self._cmd[h.name] = (pan, tilt)
        h.set_pan(pan)
        h.set_tilt(tilt)

    # ── Pose timing ───────────────────────────────────────────────────
    def _pose_due(self, ctx, f: _Frame, *, bar_every=None,
                  timer_s: float = POSE_TIMER_S) -> bool:
        """True when a formation change should LAND: on the phrase boundary
        (groove) or every `bar_every` bars (peak/impact) while the grid is
        trusted; on the doc's 2 s timer when it is not. The first call only
        adopts the clocks — entering a program never snaps it."""
        now = _now(ctx)
        if self._pose_mark is None:
            self._pose_mark = (f.phrase_count, f.bar_count, now)
            return False
        p0, b0, t0 = self._pose_mark
        if f.phrase_count < p0 or f.bar_count < b0:   # Director restarted
            self._pose_mark = (f.phrase_count, f.bar_count, now)
            return False
        if f.beat_reliable:
            due = (f.bar_count - b0 >= int(bar_every) if bar_every is not None
                   else f.phrase_count != p0)
        else:
            due = now - t0 >= timer_s
        if due:
            self._pose_mark = (f.phrase_count, f.bar_count, now)
        return due

    def _floor_snap(self, now: float, f: _Frame, *, reveal: str = "unison",
                    dark_s: float = DARK_MOVE_S, step_s: float = 0.04) -> None:
        """Floor pose changes ride the SAME dark-snap machinery ONE BAR after
        the front's (CHOREOGRAPHY 6): called where the front's snap starts,
        it schedules _floor_fx off that very boundary — not off a second
        scheduler that could drift from it."""
        self._floor_fx.start(now, reveal=reveal, dark_s=dark_s, step_s=step_s,
                             delay=4.0 * _beat_s(f))

    # ── Motion + envelope helpers ─────────────────────────────────────
    def _phase(self, ctx, f: _Frame, key: str, bars: float) -> float:
        """Integrated 0..1 phase for one cycle per `bars` bars. Integrating
        (rather than now*hz) means a bpm correction bends the motion instead
        of jumping the beams across the room."""
        p = (self._ph.get(key, 0.0) + _bars_hz(f, bars) * _dt(ctx)) % 1.0
        self._ph[key] = p
        return p

    def _phase_s(self, ctx, key: str, period_s: float) -> float:
        """Integrated 0..1 phase with a WALL-CLOCK period, for the layers the
        doc sizes in seconds (a 60 s idle sway, a 30 s breakdown glide)."""
        p = (self._ph.get(key, 0.0) + _dt(ctx) / max(1e-3, period_s)) % 1.0
        self._ph[key] = p
        return p

    def _envs(self, n: int) -> list:
        if len(self._env) != n:
            self._env = [0.0] * n
        return self._env

    def _ripple(self, ctx, delays: list, tau: float, trigger: bool,
                strength: float = 1.0) -> list:
        """Impulse that walks an explicit per-head DELAY schedule (seconds
        after the trigger) — the caller shapes the geography: centre-out over
        one line, or on across the room into the floor line. Analytic
        (age-based) rather than per-frame stepping, so it is identical at
        40 Hz and 200 Hz and survives overlapping accents."""
        env = self._envs(len(delays))
        now, dt = _now(ctx), _dt(ctx)
        if trigger:
            self._ripple_t = now
            self._ripple_v = _clip01(strength)
        k = math.exp(-dt / max(1e-3, tau))
        for i, delay in enumerate(delays):
            age = now - self._ripple_t - delay
            target = (self._ripple_v * math.exp(-age / max(1e-3, tau))
                      if age >= 0.0 else 0.0)
            env[i] = max(env[i] * k, min(1.0, target))
        return env

    # ══════════════════════════════════════════════════════════════════
    # v4 STEADY-STATE LAYERS (RD R3/R4/R8) — retrofitted into the v2
    # programs, cheap by design: the texture layer is sub-perceptual-rate
    # position drift (never clipped, never licensed), the fills are pure
    # intensity. Both go quiet through _fx's gasp/ceremony discipline.
    # ══════════════════════════════════════════════════════════════════
    def _texture(self, ctx, f: _Frame) -> tuple:
        """RD R3 — the always-on micro-motion layer: whole-line pan drift
        ±0.05 arc at a 20-40 s period plus a tilt breathe ±0.03 at ~15 s.
        Peak rate ≈0.016 arc/s — thirty times under the lit governor. Kills
        the 0.6-20 %-frames-moving dead air without changing any look."""
        dp = 0.05 * _swing(self._phase_s(ctx, "tex_p", self._msecs(30.0)))
        dtl = 0.03 * _swing(self._phase_s(ctx, "tex_t", 15.0))
        return dp, dtl

    def _build_live(self, ctx, f: _Frame) -> tuple:
        """CHOREOGRAPHY 10 — the BUILD LIVENESS FLOOR: (dpan, dtilt_front,
        dtilt_floor), the offsets a build renders under no matter what the
        structure tracker is doing.

        Why it exists (measured, v4.3): build_rise's whole pose was a pure
        function of build_intensity, and build_intensity is an EMA that
        CONVERGES — structure.py drives it 0.02 of the way to a target each
        analyzer frame (~86 Hz), so it settles inside ~2 s and then sits
        FLAT for the remaining 20-40 s of the build, and saturates hard at
        1.0. A pure function of a flat input is a still image: the harness
        measures 0.0 % any-head-moving on a stalled build_intensity at both
        124 and 174 BPM, grid or no grid. That is the reported freeze.

        Two layers, deliberately on two different clocks so neither can be
        the only thing moving:

          * the RD R3 TEXTURE drift — whole-line pan/tilt wander, wall-clock
            periods, sub-perceptual;
          * the NOD — every head dips tilt BUILD_NOD_ARC on the downbeat and
            climbs back over the rest of the bar (2 bars under halftime),
            the floor line half a cycle behind (the echo rule). The dip
            eases, the recovery is LINEAR: a linear leg has a constant,
            non-zero rate, so ~3/4 of every bar is moving by construction
            rather than by luck — which is what makes the 95 % floor a
            property of the shape instead of a hope. Peak ≈0.30 arc/s at
            174 BPM, inside the groove license; nothing here asks _lic.

        The nod's clock is an INTEGRATED per-bar phase, so it advances on dt
        alone — no accent, no trusted grid and no build_intensity needed —
        and re-zeroes onto the downbeat whenever the grid IS trusted, which
        is what keeps it musical without making liveness depend on the beat
        detector. motion_scale deliberately does NOT stretch it: a floor
        that a slow profile can scale below the meter is not a floor."""
        dp, dtl = self._texture(ctx, f)
        bars = 2.0 if self._halftime() else 1.0
        ph = self._phase(ctx, f, "build_nod", bars)
        if self._accent and f.beat_reliable and \
                self._accent_i % (8 if self._halftime() else 4) == 0:
            ph = 0.0                      # land the dip ON the downbeat
            self._ph["build_nod"] = 0.0

        def dip(p: float) -> float:
            p = p % 1.0
            return _ease(p / 0.25) if p < 0.25 else 1.0 - (p - 0.25) / 0.75

        amp = BUILD_NOD_ARC
        return dp, dtl - amp * dip(ph), dtl - amp * dip(ph + 0.5)

    def _fill8_sync(self, ctx, f: _Frame) -> None:
        """RD R4 — arm the per-8-bar fill on each phrase turnaround. Never
        during a drop or its tail (CHOREOGRAPHY 7.7: no new gestures until
        the first phrase boundary AFTER the tail ends — which is exactly
        the next arming edge this passes)."""
        if self._fill_phrase is None or f.phrase_count < self._fill_phrase:
            self._fill_phrase = f.phrase_count
            return
        if f.phrase_count != self._fill_phrase:
            self._fill_phrase = f.phrase_count
            if f.drop_phase == "none" and f.drop_env < 0.05:
                self._fill_t = _now(ctx)

    def _fill8(self, f: _Frame, i: int, n: int, now: float,
               zone: str = "front") -> bool:
        """True while head i flashes the fill's white runner blip: L→R at
        40 ms/head, 90 ms each, the floor echoing half a bar later."""
        lag = 2.0 * _beat_s(f) if zone == "floor" else 0.0
        age = now - (self._fill_t + lag + i * 0.04)
        return 0.0 <= age < 0.09

    def _blink_fill(self, now: float, f: _Frame) -> bool:
        """RA rank 20 — phrase-end unison blink: the last beat of every 4th
        bar pops all heads white for ~70 ms off the scheduled accent. The
        cheapest tightness signal there is; needs a trusted grid (it is a
        claim about the bar count) and stays out of drops and tails."""
        if not f.beat_reliable or f.drop_phase != "none" or f.drop_env >= 0.05:
            return False
        if f.beat_count % 16 != 15:
            return False
        return 0.0 <= now - self._last_accent_t < 0.07

    def _ride_phase(self, ctx) -> float:
        """The ride sweep's integrated phase, advanced EXACTLY ONCE per
        rendered frame however many heads read it.

        _phase_s integrates on each call, and every caller of _ride_off()
        reads it from inside a per-head loop — so on the 8-head booth line
        the "6-10 s" sweep was really running at ~1 s, permanently pinned
        against the lit-rate governor instead of breathing under the
        gesture. Memoised on ctx.now: the value is a property of the frame,
        not of how many fixtures happen to be patched."""
        now = _now(ctx)
        if self._ride_ph_t != now:
            per = max(2.0, float(getattr(cfg, "DROP_RIDE_SWEEP_S", 8.0)))
            self._ride_ph_t = now
            self._ride_ph = self._phase_s(ctx, "ride", per)
        return self._ride_ph

    def _ride_off(self, ctx, i: int) -> float:
        """RD R1 — the sustain ride's odd/even counter-sweep: pan ±0.32 arc
        on a 6-10 s period (0.19-0.37 arc/s — inside the groove lit rate,
        yet reading fast because the whole line agrees, halves opposed)."""
        x = _swing(self._ride_phase(ctx))
        return RIDE_SWEEP_ARC * x * (1.0 if i % 2 == 0 else -1.0)

    def _ride_live(self, ctx, f: _Frame, i: int, n: int, pan: float,
                   zone: str = "front", scale: float = 1.0) -> tuple:
        """CHOREOGRAPHY 10 — the DROP LIVENESS FLOOR: (pan, dtilt) for head
        i, the motion a lit drop renders under no matter what the envelope
        is doing. The drop-side twin of _build_live, and it exists for the
        identical measured reason.

        Why it exists (measured, v4.4): the reported freeze was "drop slam
        freezes... movers are just statically pointed in a fan", and on this
        harness the arc-less SUSTAIN plateau renders 0.0-0.5 % any-head-
        moving for its ENTIRE duration — up to SUSTAIN_MAX_S (60 s) of a
        lit, motionless fan, at 124 and 174 BPM, on every profile. The
        plateau's pose is a pure constant (_fan / _fan_tight at a fixed
        tilt) and only the DIMMER rides the energy, so there is nothing for
        a stalled, saturated or NaN envelope to stall: it was authored
        still. The T1/T2 tail and the soft drop's post-bloom hold are the
        same shape — position is a pure function of drop_env, which
        saturates and, on the reactive path, can sit flat for the whole
        come-down. The arc'd ride was already immune (90-92 %), which is
        exactly why this only ever showed up on drops the Director had no
        plan for: an unrecognised song reaches the plateau by design.

        Two layers, deliberately on two different clocks so neither can be
        the only thing moving:

          * the RD R1 PAN COUNTER-SWEEP — the ride sweep the Drop Kit
            already rides, halves opposed, TAPERED per head by its distance
            to the arc edge so the outer beams of a full FAN breathe
            instead of parking on the clip (a head pinned at 0.0 or 1.0 is
            just a different way of standing still);
          * the PUMP — every head pushes tilt RIDE_PUMP_ARC on the downbeat
            and settles back over the rest of the bar (2 bars under
            halftime), the floor line half a cycle behind (the echo rule).
            The push eases, the recovery is LINEAR: a linear leg has a
            constant, non-zero rate, so ~3/4 of every bar is moving by
            construction rather than by luck.

        Same three guarantees as the build's nod: the pump's clock is an
        INTEGRATED per-bar phase (advances on dt alone — no accent, no
        trusted grid, no drop_env), it re-zeroes onto the downbeat whenever
        the grid IS trusted, and `scale` is a per-CALL-SITE constant (the
        tail and the soft drop ask for less) — never a live signal, because
        a floor a stalled input can scale to zero is not a floor."""
        # Both clocks are FRAME properties: _texture and _phase integrate on
        # every call, and this runs once per head, so memoise on ctx.now or
        # an 8-head line would run the whole floor 8x fast (the bug this
        # method's own _ride_phase note describes, one layer up).
        now = _now(ctx)
        if self._live_t != now:
            self._live_t = now
            dp, dtl = self._texture(ctx, f)
            bars = 2.0 if self._halftime() else 1.0
            ph = self._phase(ctx, f, "ride_pump", bars)
            if self._accent and f.beat_reliable and \
                    self._accent_i % (8 if self._halftime() else 4) == 0:
                ph = 0.0                  # land the push ON the downbeat
                self._ph["ride_pump"] = 0.0
            self._live_v = (dp, dtl, ph)
        dp, dtl, ph = self._live_v
        if zone != "front":
            ph += 0.5                     # the floor answers half a cycle late

        def push(p: float) -> float:
            p = p % 1.0
            return _ease(p / 0.25) if p < 0.25 else 1.0 - (p - 0.25) / 0.75

        # Pan: both layers share ONE headroom budget, measured from this
        # head's own authored pan to the arc edge, and both are SCALED into
        # it rather than clipped at it. Clipping is not a smaller move, it
        # is a stopped one: a head pinned at 0.0 or 1.0 for half a cycle is
        # standing still by another name, which is the very failure mode
        # this method exists to remove.
        base = _clip01(pan)
        room = max(0.0, min(base, 1.0 - base) - 0.02)
        amp = min(RIDE_LIVE_SWEEP * scale, 0.7 * room)
        sweep = amp * _swing(self._ride_phase(ctx)) * (1.0 if i % 2 == 0
                                                       else -1.0)
        tex = dp * min(1.0, (0.3 * room) / TEX_PAN_ARC)
        return base + sweep + tex, dtl + RIDE_PUMP_ARC * scale * push(ph)

    def _canopy_live(self, ctx, f: _Frame, j: int, nm: int,
                     scale: float = 0.5) -> tuple:
        """(pan, tilt) for the floor line's CROSSING CANOPY, breathing.

        The canopy is a statement — the two lines crossing in an X over the
        dancefloor — and the Drop Kit's gestures all held it perfectly
        still while the front line rode. Measured: with an arc live, the
        FLOOR LINE ALONE renders 0.0 % any-head-moving for the whole
        32-bar section. The any-head meter never noticed because the front
        was carrying it, which is exactly why the build fix checks each
        line on its own. Half scale: the canopy answers, it does not
        compete."""
        pan, dtl = self._ride_live(ctx, f, j, nm, _fan_tight(j, nm)[0],
                                   zone="floor", scale=scale)
        return pan, CANOPY_TILT + dtl

    # ══════════════════════════════════════════════════════════════════
    # v4 GESTURE CATALOG (CHOREOGRAPHY 8.2; annex RA ranks 1-22, skipping
    # rank 18 rotor — gated on the MID_* calibration session). Reusable
    # blocks: the Drop Kit sequencer (DropSlam._render_arc) and the
    # steady-state retrofits compose them; gesture_demo() drives any one
    # standalone for the bench and the regression harness. House grammar
    # binds everywhere: fast lit motion only through _lic() + _aim(tier=),
    # anything faster moves dark or snapping, strobe only through
    # _strobe_grant, wheels only inside dark frames.
    # ══════════════════════════════════════════════════════════════════
    _GOBO_RING = ("open", "dots", "lines", "break", "star")

    def _chase_lit(self, pattern: str, i: int, n: int, now: float,
                   beat: float, zone: str = "front") -> bool:
        """RANK 1 — the strobe-chase deck's spatial patterns (a-f). Pure
        gating: the caller owns position, dimmer level and any granted
        strobe rate. Pattern b steps on WALL-CLOCK 16ths (scheduling on
        frame counts swims against the grid at >150 BPM, RA risk)."""
        if pattern == "a":                       # odd/even flip
            return (i % 2) == (self._step_i() % 2)
        if pattern == "b":                       # L→R run, 1 head per 16th
            step16 = int(now / max(0.02, beat / 4.0))
            return i == step16 % max(1, n)
        if pattern == "c":                       # out-to-in pincer
            k = self._step_i() % max(1, n // 2)
            return _pair(i, n) == max(0, n // 2 - 1 - k)
        if pattern == "d":                       # front line vs floor line
            return (self._step_i() % 2) == (0 if zone == "front" else 1)
        if pattern == "e":                       # pods-of-2, no-repeat walk
            pod = min(i, n - 1 - i) if n > 1 else 0
            npods = max(1, (n + 1) // 2)
            step = self._step_i()
            cur = ((step * 3) % npods if npods % 3
                   else (step * 2 + 1) % npods)  # never repeats a pod
            return pod == cur
        return True                              # "f": all heads unison

    def g_chase_deck(self, ctx, f, front, floor, now, color,
                     pattern: str = "a", srate: float = 0.0,
                     dim: float = 1.0, drift: bool = True) -> None:
        """RANK 1 — mover strobe-chase: beams FROZEN in the wide fan while
        intensity machine-guns spatial patterns. White for a/f, palette for
        the rest (the annex's colour rule). `srate` arrives ALREADY through
        _strobe_grant (0 = plain dim chase). `drift` adds the RD R3 texture
        under the frozen wall so it never reads wedged."""
        nf, nm = len(front), len(floor)
        beat = _beat_s(f) * (2.0 if self._halftime() else 1.0)
        white = pattern in ("a", "f")
        dp, dtl = self._texture(ctx, f) if drift else (0.0, 0.0)
        for i, h in enumerate(front):
            pan, tilt = _fan(i, nf)
            self._aim(ctx, h, pan + dp, tilt + dtl)
            lit = self._chase_lit(pattern, i, nf, now, beat, "front")
            d, fxw = self._fx(dim if lit else 0.12, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if (white or fxw) else color)
            h.set_gobo(self._GOBO_RING[self._gobo_i % len(self._GOBO_RING)])
            _strobe(h, srate if lit else 0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            self._aim(ctx, h, _fan_tight(j, nm)[0] + dp, CANOPY_TILT + dtl)
            lit = self._chase_lit(pattern, j, nm, now, beat, "floor")
            d, fxw = self._fx((dim if lit else 0.12) * FLOOR_ECHO,
                              j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if (white or fxw) else color)
            h.set_gobo("open")
            _strobe(h, srate if lit else 0.0)
            h.set_prism(False)

    def g_rake(self, ctx, f, front, floor, now, color, waved: bool = True,
               dim: float = 1.0, srate: float = 0.0,
               cross_tilt: bool = False) -> None:
        """RANK 2 — the beam rake: all booth beams, LIT, rake the full
        crowd arc together in ~2 beats; the waved variant staggers heads
        80 ms (≤ COHERE_STEP_S) so the fan cracks like a whip. Authored at
        ≤ 1.15 arc/s through the impact license so the slew clamp NEVER
        touches it; refused license = the same rake at the groove rate.
        Turnarounds are dark (a 2-3 frame dimmer dip at the arc ends), and
        the direction alternates per pass. Floor line rakes the counter-
        direction half a bar late (arc A's table)."""
        nf, nm = len(front), len(floor)
        lo, hi = 0.08, 0.92
        tier = self._lic(2, "rake", travel=hi - lo)
        rate = (0.92 * LIT_RATE_IMPACT if tier >= 2 else
                0.95 * LIT_RATE_PEAK if tier == 1 else 0.9 * LIT_RATE_PER_S)
        step = min(COHERE_STEP_S, 0.08) if waved else 0.0
        dur = (hi - lo) / max(1e-3, rate)
        span = dur + step * max(0, nf - 1)
        if self._rake_t0 is None or now - self._rake_t0 >= span + 0.1:
            self._rake_t0 = now
            self._rake_dir = -self._rake_dir
        for i, h in enumerate(front):
            x = _clip01((now - self._rake_t0 - step * i) / dur)
            if self._rake_dir < 0.0:
                x = 1.0 - x
            tilt = (0.48 if i % 2 else 0.62) if cross_tilt else 0.55
            self._aim(ctx, h, lo + (hi - lo) * x, tilt, tier=tier)
            edge = x <= 0.02 or x >= 0.98        # dark turnaround
            d, fxw = self._fx(0.0 if edge else dim, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            _strobe(h, srate if not edge else 0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            xj = _clip01((now - self._rake_t0 - 2.0 * _beat_s(f)) / dur)
            if self._rake_dir > 0.0:             # counter-direction
                xj = 1.0 - xj
            self._aim(ctx, h, lo + (hi - lo) * xj, CANOPY_TILT, tier=tier)
            edge = xj <= 0.02 or xj >= 0.98
            d, fxw = self._fx(0.0 if edge else FLOOR_ECHO * dim,
                              j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_runner(self, ctx, f, front, floor, now, color,
                 heads_per_s: float = 8.0, direction: float = 1.0,
                 dim: float = 1.0, srate: float = 0.0) -> None:
        """RC's zero-slew fast sweep (a) — the DIMMER-RUNNER: FAN held, a
        1-2 head brightness crest crosses the line at 4-16 heads/s; the
        BEAM of light sweeps the room at arbitrary speed while no head
        moves fast (fps-limited, not slew-limited). The RD R1 ride sway
        keeps the line itself breathing underneath. Floor runs the
        counter-direction crest half a bar late."""
        nf, nm = len(front), len(floor)
        width = 1.5
        for line, n_line, zone, lag in ((front, nf, "front", 0.0),
                                        (floor, nm, "floor",
                                         2.0 * _beat_s(f))):
            if not n_line:
                continue
            span = n_line + 2.0 * width
            pos = (((now - lag) * heads_per_s) % span) - width
            if (direction < 0.0) != (zone == "floor"):
                pos = (n_line - 1) - pos
            for i, h in enumerate(line):
                if zone == "front":
                    pan, tilt = _fan(i, n_line)
                    pan += self._ride_off(ctx, i)
                else:
                    pan, tilt = self._canopy_live(ctx, f, i, n_line)
                self._aim(ctx, h, pan, tilt)
                dx = abs(i - pos)
                crest = max(0.0, math.cos(0.5 * math.pi * min(1.0, dx / width)))
                d, fxw = self._fx((0.18 + 0.82 * crest) * dim
                                  * (FLOOR_ECHO if zone == "floor" else 1.0),
                                  i, n_line, zone=zone)
                h.set_dimmer(d)
                h.set_color("white" if fxw else color)
                h.set_gobo("open")
                _strobe(h, srate if crest > 0.6 else 0.0)
                h.set_prism(False)

    def g_volley(self, ctx, f, front, floor, now, color,
                 dim: float = 1.0, srate: float = 0.0) -> None:
        """RC's zero-slew fast sweep (b) — DARK-SNAP VOLLEYS: pairs
        leapfrog between a fan perch and a crossed perch 0.4-0.8 arc away
        while the rest stay lit — a rolling physical sweep that never
        violates the lit-motion rule (every reposition is dark + snap).
        The held aims ride the R1 counter-sweep so nothing sits still."""
        nf, nm = len(front), len(floor)
        pairs = max(1, nf // 2)
        k = self._step_i() % pairs
        if k != self._vol_pair:
            self._vol_pair = k
            self._vol_t0 = now
            self._vol_flip[k] = not self._vol_flip.get(k, False)
        dark_w = min(0.12, 0.4 * _beat_s(f))
        for i, h in enumerate(front):
            pr = min(i, nf - 1 - i) if nf > 1 else 0
            side = 1.0 if i >= nf / 2.0 else -1.0
            a_pan = _fan(i, nf)[0]
            b_pan = 0.5 - side * 0.35            # crossed to the other side
            tgt = b_pan if self._vol_flip.get(pr, False) else a_pan
            if pr == k and now - self._vol_t0 < dark_w:
                first = self._vol_aim.get(h.name) != tgt
                self._aim(ctx, h, tgt, 0.55, snap=first)
                self._vol_aim[h.name] = tgt
                d, fxw = self._fx(0.0, i, nf)
            else:
                held = self._vol_aim.get(h.name, a_pan)
                self._aim(ctx, h, held + 0.3 * self._ride_off(ctx, i), 0.55)
                d, fxw = self._fx(dim, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            _strobe(h, srate if d > 0.5 else 0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            self._aim(ctx, h, *self._canopy_live(ctx, f, j, nm))
            d, fxw = self._fx(FLOOR_ECHO * dim * 0.6, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def _pop_aim(self, name: str, k: int) -> tuple:
        """RANK 5's curated aim table — a golden-ratio (blue-noise) walk
        over the crowd window, per-head offset so no two heads agree:
        consecutive aims are always ≥ ~0.3 apart in pan, never random and
        never repeating on a visible cycle. No RNG on a render path."""
        s = (sum(map(ord, name)) % 97) * 0.01030928
        pan = 0.10 + 0.80 * ((s + k * 0.6180339887) % 1.0)
        tilt = 0.45 + 0.30 * ((s * 2.0 + k * 0.3819660113) % 1.0)
        return pan, tilt

    def g_popcorn(self, ctx, f, front, floor, now, color,
                  dim: float = 1.0, srate: float = 0.0) -> None:
        """RANK 5 — beam teleport popcorn ('sniper pops'): each head holds
        an aim lit for a beat, goes dark ~0.1 s, SNAPS to the next aim from
        the blue-noise table, re-pops. Reads as impossibly fast motion; all
        of it is dark + snap, zero slew cost, works at 174 BPM. Heads are
        staggered on a golden offset so several are lit at any instant."""
        heads = list(front) + list(floor)
        n = len(heads)
        beat = _beat_s(f)
        cyc = beat + 0.1
        for i, h in enumerate(heads):
            off = (i * 0.6180339887) % 1.0
            ph = ((now / cyc) + off) % 1.0
            k = int((now / cyc) + off)
            dark = ph >= beat / cyc
            zone = "front" if i < len(front) else "floor"
            if dark:
                tgt = self._pop_aim(h.name, k + 1)
                first = self._pop_seen.get(h.name) != k
                if first:
                    self._pop_seen[h.name] = k
                self._aim(ctx, h, tgt[0], tgt[1], snap=first)
                d, fxw = self._fx(0.0, i, n, zone=zone)
            else:
                aim = self._pop_aim(h.name, k)
                self._aim(ctx, h, aim[0], aim[1])
                d, fxw = self._fx(dim, i, n, zone=zone)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            _strobe(h, srate if d > 0.5 else 0.0)
            h.set_prism(False)

    def g_prism_rake(self, ctx, f, front, floor, now, color,
                     dim: float = 0.85) -> None:
        """RANK 6 — prism rake: 8 heads × multi-facet prism = the cheapest
        'suddenly twice the rig' move. Unison lit sweep at ~0.16 arc/s
        (groove-legal), tilts slightly staggered so the multiplied beams
        interleave; palette colour (white prism rake washes out). The
        prism engages here; the caller kills it only inside a dark frame
        (the arc switch snap) — the mechanical clunk is visible."""
        nf, nm = len(front), len(floor)
        sway = 0.30 * _swing(self._phase_s(ctx, "prake", 12.0))
        for i, h in enumerate(front):
            self._aim(ctx, h, _clip01(0.5 + _spread(i, nf) * 0.55 + sway),
                      0.55 + 0.03 * (i % 3))
            d, fxw = self._fx(dim, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(True, rotate=0.3)
        for j, h in enumerate(floor):
            self._aim(ctx, h, _clip01(0.5 + _spread(j, nm) * 0.4 + sway),
                      CANOPY_TILT)
            d, fxw = self._fx(FLOOR_ECHO * dim, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(True, rotate=0.3)

    def g_ballyhoo(self, ctx, f, front, floor, now, color,
                   fast: bool = False, dim: float = 0.9) -> None:
        """RANK 7/8 — audience ballyhoo: every beam looping its own ellipse
        through crowd airspace, phases scattered per the annex recipe
        (i·0.37 wrapped), periods detuned ≤ 15% so it never visibly
        repeats. FAST (drop blocks/peaks): ±0.30 pan at ~1.9 s → ~1.0
        arc/s, impact-licensed as ONE shared-ellipse family. LAZY (the
        'static between drops' fix): the same geometry 10-20× slower, half
        the heads looping while the rest hold — always breathing, never
        busy; deep inside today's lit rule, zero license needed."""
        nf, nm = len(front), len(floor)
        if fast:
            tier = self._lic(2, "bally", travel=0.6)
            amp, per = (0.30, 1.9) if tier >= 2 else (0.14, 2.4)
        else:
            tier, amp, per = 0, 0.20, self._msecs(16.0)
            dim = min(dim, 0.5)
        for i, h in enumerate(front):
            hold = (not fast) and (i % 2 == 1)
            if hold:
                self._aim(ctx, h, *_fan(i, nf))
                d, fxw = self._fx(0.30, i, nf)
            else:
                det = 1.0 + COHERE_DETUNE * 0.87 * (i / max(1, nf - 1))
                ph = self._phase_s(ctx, "bh%d" % i, per * det)
                ang = 2.0 * math.pi * ((ph + i * 0.37) % 1.0)
                self._aim(ctx, h, 0.5 + amp * math.sin(ang),
                          0.58 + 0.40 * amp * math.cos(ang), tier=tier)
                d, fxw = self._fx(dim, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            det = 1.0 + COHERE_DETUNE * 0.6 * (j / max(1, nm - 1))
            ph = self._phase_s(ctx, "bhf%d" % j, per * det)
            ang = 2.0 * math.pi * ((ph + j * 0.37) % 1.0)
            self._aim(ctx, h, 0.5 + 0.66 * amp * math.sin(ang),
                      CANOPY_TILT + 0.25 * amp * math.cos(ang), tier=tier)
            d, fxw = self._fx(FLOOR_ECHO * dim, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_tilt_ripple(self, ctx, f, front, floor, now, color,
                      peak: bool = False, dim: float = 0.7) -> None:
        """RANK 9 — tilt ripple: a physical wave of beams rolling down the
        line and CONTINUING through the floor line half a bar later — one
        wavefront crossing the whole room in depth. Wavelength ≈ 4 heads,
        crest synced to the bar; pan stays put (tilt-only waves read
        cleaner from a line). Groove form is fully lit-legal; the peak
        form takes the peak tier for headroom."""
        nf, nm = len(front), len(floor)
        tier = self._lic(1, "ripple", travel=0.4) if peak else 0
        per = 4.5 if tier >= 1 else self._msecs(10.0)
        amp = 0.28 if tier >= 1 else 0.20
        ph = self._phase_s(ctx, "ripl", per)
        for i, h in enumerate(front):
            tl = 0.58 + amp * math.sin(2.0 * math.pi * (ph - i / 4.0))
            self._aim(ctx, h, _fan(i, nf)[0], tl, tier=tier)
            d, fxw = self._fx(dim, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        lagp = (2.0 * _beat_s(f)) / max(1e-3, per)
        for j, h in enumerate(floor):
            tl = (CANOPY_TILT - 0.06
                  + 0.7 * amp * math.sin(2.0 * math.pi * (ph - lagp - j / 4.0)))
            self._aim(ctx, h, _fan_tight(j, nm)[0], tl, tier=tier)
            d, fxw = self._fx(FLOOR_ECHO * dim, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_crowd_dip(self, ctx, f, front, floor, now, color) -> None:
        """RANK 10 — the crowd dip (the APRON dive). Without a recorded,
        armed zone this renders the lowest SAFE look (FAN_TIGHT at the tilt
        floor, dim wash) and never asks for an in-zone frame.

        With the zone armed (two-band model): the front line SNAPS onto the
        recorded strip — dark across the forbidden gap on the way down and
        again on the way back, which is the fixture's guarantee and not this
        gesture's — then washes at dim <= 0.4, no strobe, no prism, with a
        halftime L-R runway scan along the strip. The dwell auto-lift is the
        fixture's too. Priced <= 3/night by the Director's novelty budget."""
        nf, nm = len(front), len(floor)
        # The strip budget is the gesture's own (see _apron_budget_ok): once
        # it is spent this renders the same safe fallback an unarmed rig
        # gets, rather than leaning on the fixture's backstop.
        zone = _apron_prog() if self._apron_budget_ok() else None
        scan = 0.5 * (1.0 + _swing(self._phase_s(
            ctx, "dip_scan", 8.0 if self._halftime() else 4.0)))
        for i, h in enumerate(front):
            if zone is None:
                self._aim(ctx, h, _fan_tight(i, nf)[0], TILT_FLOOR + 0.05)
                d, fxw = self._fx(0.35, i, nf)
            else:
                lo_p, hi_p, tv = zone
                pan = lo_p + (hi_p - lo_p) * _clip01(
                    0.5 + _spread(i, nf) * 0.7 + 0.2 * (scan - 0.5))
                self._aim(ctx, h, pan, tv, apron=True)
                d, fxw = self._fx(0.35, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            self._aim(ctx, h, *_wall(j, nm))
            d, fxw = self._fx(0.15, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_xmorph(self, ctx, f, front, floor, now, color,
                 dim: float = 0.8) -> None:
        """RANK 11 — X-morph / scissor cross, the LIT slow form: odd heads
        pan one way, even the other, the X inverting hypnotically over
        ~4 bars (≈0.28 arc/s — lit-legal). Palette colour on purpose: beam
        crossings need haze contrast, not white. The floor counter-crosses
        (its X opposes the booth's). The snap form lives in crossover."""
        nf, nm = len(front), len(floor)
        sign = _swing(self._phase(ctx, f, "xm", self._mbars(4.0)))
        for i, h in enumerate(front):
            self._aim(ctx, h, 0.5 + sign * (0.35 if i % 2 else -0.35), 0.55)
            d, fxw = self._fx(dim, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            self._aim(ctx, h, 0.5 - sign * (0.30 if j % 2 else -0.30), 0.60)
            d, fxw = self._fx(FLOOR_ECHO * dim, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_ladder(self, ctx, f, front, floor, now, color, dim: float = 0.7,
                 descend: bool = False) -> None:
        """RANK 12 — beam ladder: heads frozen at stepped tilts forming a
        diagonal; every beat the bottom rung dark-snaps to the top (or
        descends into a breakdown) — the ladder perpetually climbs. All
        walker moves are dark + snap, zero slew cost; halftime walks at
        the half tempo through _step_i. Floor holds a counter-ladder."""
        nf, nm = len(front), len(floor)
        if len(self._lad_rungs) != nf:
            self._lad_rungs = list(range(nf))
            self._lad_step = None
        step = self._step_i()
        if step != self._lad_step:
            self._lad_step = step
            ext = (min if not descend else max)(self._lad_rungs)
            w = self._lad_rungs.index(ext)
            self._lad_rungs[w] = ((max(self._lad_rungs) + 1)
                                  if not descend else
                                  (min(self._lad_rungs) - 1))
            self._lad_walker = w
            self._lad_t0 = now
        lo, hi = 0.32, 0.86
        base = min(self._lad_rungs)
        rng = max(1, max(self._lad_rungs) - base)
        for i, h in enumerate(front):
            r = (self._lad_rungs[i] - base) / rng
            walking = i == self._lad_walker and now - self._lad_t0 < 0.08
            # ONE snap frame — the leap happens entirely inside the dark
            # window (dark-move rule); the reveal is the re-light below.
            self._aim(ctx, h, _fan_tight(i, nf)[0], lo + (hi - lo) * r,
                      snap=walking and now == self._lad_t0)
            d, fxw = self._fx(0.0 if walking else dim * (0.7 + 0.3 * r),
                              i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            r = 1.0 - _pos(j, nm)                 # descending counter-ladder
            self._aim(ctx, h, _fan_tight(j, nm)[0],
                      0.40 + 0.35 * r)
            d, fxw = self._fx(FLOOR_ECHO * dim * 0.6, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_pods(self, ctx, f, front, floor, now, color) -> None:
        """RANK 13 — pod work: the rig stops being one instrument and
        becomes four that trade bars — mirror pods of 2 rotating a micro-
        vocabulary (hold / lazy-loop / 2-beat sweep / 4-pop chase) every
        2 bars; the floor line is the 5th pod, answering half a bar late
        (the two-voice rule). Variety without changing the room's look."""
        nf, nm = len(front), len(floor)
        rot = ((f.bar_count // 2) if f.beat_reliable
               else int(now / 4.0)) % 4
        for i, h in enumerate(front):
            pod = min(i, nf - 1 - i) if nf > 1 else 0
            role = (pod + rot) % 4
            pan, tilt = _fan(i, nf)
            d, white = 0.35, False
            if role == 1:                        # lazy loop
                ph = self._phase_s(ctx, "pod%d" % pod, 12.0)
                ang = 2.0 * math.pi * ph
                pan += 0.08 * math.sin(ang)
                tilt += 0.05 * math.cos(ang)
                d = 0.45
            elif role == 2:                      # 2-beat sweep
                pan += 0.15 * _swing(self._phase(ctx, f, "podswp", 1.0))
                d = 0.55
            elif role == 3:                      # 4-pop chase
                mem = 0 if i < nf / 2.0 else 1
                hot = ((self._step_i() % 2) == mem
                       and (now - self._last_accent_t) < 0.10)
                d = 0.9 if hot else 0.15
                white = hot
            self._aim(ctx, h, pan, tilt)
            dd, fxw = self._fx(d, i, nf)
            h.set_dimmer(dd)
            h.set_color("white" if (white or fxw) else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        bp = _wave(self._phase(ctx, f, "podflr", 1.0)
                   - 0.5)                        # half a bar behind
        for j, h in enumerate(floor):
            self._aim(ctx, h, *_fan_tight(j, nm))
            d, fxw = self._fx(FLOOR_ECHO * (0.2 + 0.3 * bp), j, nm,
                              zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_searchlights(self, ctx, f, front, floor, now, color) -> None:
        """RANK 14 — slow-cross searchlights: the two outer booth beams
        crossing the room at ~40 s per traverse, everything else dark; the
        floor's centre pair counter-crosses deeper in the room. Nearly
        free, and it makes the loud moves land harder by contrast."""
        nf, nm = len(front), len(floor)
        x = _swing(self._phase_s(ctx, "srch", self._msecs(40.0)))
        for i, h in enumerate(front):
            outer = i == 0 or i == nf - 1
            if outer:
                sgn = 1.0 if i == 0 else -1.0
                self._aim(ctx, h, 0.5 + sgn * 0.35 * x, 0.62)
                d, fxw = self._fx(0.5, i, nf)
            else:
                self._aim(ctx, h, *_wall(i, nf))
                d, fxw = self._fx(0.0, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            centre = _pair(j, nm) == 0
            if centre:
                sgn = 1.0 if j < nm / 2.0 else -1.0
                self._aim(ctx, h, 0.5 - sgn * 0.30 * x, 0.66)
                d, fxw = self._fx(0.4, j, nm, zone="floor")
            else:
                self._aim(ctx, h, *_wall(j, nm))
                d, fxw = self._fx(0.0, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_nod(self, ctx, f, front, floor, now, color,
              dim: float = 0.5) -> None:
        """RANK 15 — the unison nod: every beam dips tilt 0.20 of the
        window on the downbeat (0.5 s down, 1.5 s recover — peak ≈0.4
        arc/s, inside the lit rate) and eases back. The rig headbangs,
        subtly, forever; halftime nod is the dubstep signature. Floor
        nods half a bar later (the echo rule)."""
        nf, nm = len(front), len(floor)
        if self._accent and self._accent_i % (8 if self._halftime()
                                              else 4) == 0:
            self._nod_t = now

        def dip(age: float) -> float:
            if age < 0.0:
                return 0.0
            if age < 0.5:
                return 0.20 * _ease(age / 0.5)
            if age < 2.0:
                return 0.20 * (1.0 - _ease((age - 0.5) / 1.5))
            return 0.0

        for i, h in enumerate(front):
            pan, tilt = _fan_tight(i, nf)
            self._aim(ctx, h, pan, tilt - dip(now - self._nod_t))
            d, fxw = self._fx(dim, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        lag = 2.0 * _beat_s(f)
        for j, h in enumerate(floor):
            pan, tilt = _fan_tight(j, nm)
            self._aim(ctx, h, pan, tilt - dip(now - self._nod_t - lag))
            d, fxw = self._fx(FLOOR_ECHO * dim, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_canopy_breathe(self, ctx, f, front, floor, now, color,
                         dim: float = 0.8, xsign: float = 1.0,
                         srate: float = 0.0) -> None:
        """RANK 16 — canopy breathe / travelling X: the two-line crossing
        canopy, ANIMATED — both lines counter-tilt ±0.10 over 8 bars so
        the crossing point migrates front-to-back and the tunnel breathes
        over the dancefloor. Trivially lit-legal; motion WITHOUT strobe,
        so it also fits the house soft grammar. A dimmer wave runs along
        each line during the hold. Degrades to a breathing front X when
        no floor is patched."""
        nf, nm = len(front), len(floor)
        br = 0.10 * _swing(self._phase(ctx, f, "cnpy", self._mbars(8.0)))
        crest = _wave(self._phase(ctx, f, "cnpyw", 1.0))
        for i, h in enumerate(front):
            pan, _t = _cross(i, nf, xsign)
            self._aim(ctx, h, pan, 0.52 + br)
            w = 0.7 + 0.3 * _wave(crest - _pos(i, nf))
            d, fxw = self._fx(dim * w, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            _strobe(h, srate)
            h.set_prism(False)
        for j, h in enumerate(floor):
            self._aim(ctx, h, _fan_tight(j, nm)[0], CANOPY_TILT - br)
            w = 0.7 + 0.3 * _wave(crest - 0.5 - _pos(j, nm))
            d, fxw = self._fx(FLOOR_ECHO * dim * w, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            _strobe(h, srate)
            h.set_prism(False)

    def g_pingpong(self, ctx, f, front, floor, now, color,
                   dim: float = 0.85) -> None:
        """RANK 17 — ping-pong crossing sweep: the left half of the line
        sweeps right while the right half sweeps left, beams passing
        through each other mid-room, then bounce back — a pendulum of
        crossing fans. One pass per bar under the peak tier, one per two
        bars at groove. Booth pings, floor pongs half a bar late."""
        nf, nm = len(front), len(floor)
        tier = self._lic(1, "pingpong", travel=0.5)
        bars = 1.0 if tier >= 1 else 2.0
        ph = self._phase(ctx, f, "pp", bars)
        x = _swing(ph)
        for i, h in enumerate(front):
            left = i < nf / 2.0
            base = 0.30 if left else 0.70
            self._aim(ctx, h, base + (0.25 if left else -0.25) * x, 0.56,
                      tier=tier)
            lead = 0.75 + 0.25 * abs(x)          # crest follows the swing
            d, fxw = self._fx(dim * lead, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        xf = _swing(ph - 0.125)                  # half a bar behind
        for j, h in enumerate(floor):
            left = j < nm / 2.0
            base = 0.35 if left else 0.65
            self._aim(ctx, h, base + (0.20 if left else -0.20) * xf,
                      CANOPY_TILT, tier=tier)
            d, fxw = self._fx(FLOOR_ECHO * dim, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_peel(self, ctx, f, front, floor, now, color,
               dim: float = 0.6) -> None:
        """RANK 4/19 — fly-out / fly-in as a standalone cycle: heads peel
        up toward SKY one at a time (~65 ms apart), dim away, then cascade
        back in — feathers leaving and returning. The CEREMONY wiring of
        the same gesture (fly-out across the final bar, the gasp's dark
        reposition, the slam as fly-in) lives in _ceremony_sync/_fx_pose
        and fires off bars_to_drop; this block is the bench/fill form."""
        nf, nm = len(front), len(floor)
        x = _wave(self._phase_s(ctx, "peel", 8.0))
        for i, h in enumerate(front):
            xi = _clip01(x * 1.4 - 0.4 * _pos(i, nf))
            pan, tilt = _fan(i, nf)
            st = _sky(i, nf)[1]
            self._aim(ctx, h, pan, tilt + (st - tilt) * _ease(xi))
            d, fxw = self._fx(dim * (1.0 - 0.85 * _ease(xi)), i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            self._aim(ctx, h, *_fan_tight(j, nm))
            d, fxw = self._fx(FLOOR_ECHO * dim * (1.0 - 0.6 * x), j, nm,
                              zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_beam_stab(self, ctx, f, front, floor, now, color) -> None:
        """RANK 22 — beam stab: ONE head, dark, snaps to the crowd centre
        and fires a single full-white beat on the '3' of the bar — a rifle
        shot, not a wash. The answering head rotates. Maps 1:1 onto the
        spotlight/unison_hit moment vocabulary and an APC pad later."""
        nf, nm = len(front), len(floor)
        if self._accent and self._accent_i % 4 == 2:
            self._stab_i += 1
            self._stab_t = now
        w = self._stab_i % max(1, nf)
        beat = _beat_s(f)
        for i, h in enumerate(front):
            if i == w:
                age = now - self._stab_t
                if 0.0 <= age < 0.08:
                    first = self._stab_snapped != self._stab_i
                    if first:
                        self._stab_snapped = self._stab_i
                    self._aim(ctx, h, 0.5, 0.58, snap=first)
                    d, fxw = self._fx(0.0, i, nf)
                else:
                    self._aim(ctx, h, 0.5, 0.58)
                    d, fxw = self._fx(1.0 if 0.0 <= age < beat else 0.0,
                                      i, nf)
                h.set_dimmer(d)
                h.set_color("white")
            else:
                self._aim(ctx, h, *_wall(i, nf))
                d, fxw = self._fx(0.12, i, nf)
                h.set_dimmer(d)
                h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            self._aim(ctx, h, *_wall(j, nm))
            d, fxw = self._fx(0.08, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_gobo_morph(self, ctx, f, front, floor, now, color,
                     dim: float = 0.7) -> None:
        """RANK 21 — gobo/texture morph: the beam gains teeth, but the
        wheel only ever turns inside a dark frame (wheel travel is
        visible). Standalone form: a dark snap every 2 bars carries the
        step; in the Drop Kit the block-boundary snap carries it."""
        nf, nm = len(front), len(floor)
        if self._pose_due(ctx, f, bar_every=2):
            self._snap_fx.start(now, reveal="unison", dark_s=0.35)
        jump = self._snap_fx.update(now)
        if jump:
            self._gobo_i += 1                    # inside the darkness
        gobo = self._GOBO_RING[self._gobo_i % len(self._GOBO_RING)]
        for i, h in enumerate(front):
            self._aim(ctx, h, *_fan(i, nf), snap=jump)
            d, fxw = self._fx(dim * self._snap_fx.gate(i, nf, now), i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo(gobo)
            h.set_strobe(0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            self._aim(ctx, h, *_fan_tight(j, nm))
            d, fxw = self._fx(FLOOR_ECHO * dim, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def g_blink_fill(self, ctx, f, front, floor, now, color) -> None:
        """RANK 20 standalone form — a calm wall that counts with the DJ:
        the phrase-end unison blink over a low base. The retrofit form
        (the same _blink_fill gate inside crossover/center_bloom) is what
        the show actually runs."""
        nf, nm = len(front), len(floor)
        bf = self._blink_fill(now, f)
        for i, h in enumerate(front):
            self._aim(ctx, h, *_wall(i, nf))
            d, fxw = self._fx(1.0 if bf else 0.25, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if (bf or fxw) else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            self._aim(ctx, h, *_wall(j, nm))
            d, fxw = self._fx(1.0 if bf else FLOOR_ECHO * 0.25, j, nm,
                              zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if (bf or fxw) else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    # ══════════════════════════════════════════════════════════════════
    # v4.2 BINARY GESTURES (CHOREOGRAPHY §9.2/§9.3) — the hard-cut
    # vocabulary. Both are blocks first (Drop Kit deck rows, hit/tail
    # variants) and ring programs second (the wrappers at the bottom).
    # Every ON/OFF walks the _bin gate (<= 10 Hz per head, wall-clock);
    # every aim walks _aim with its granted tier — the motion license
    # binds the TRAVEL even while a head is unlit between flashes, so the
    # dark-move exemption stays what it always was: snap frames only.
    # ══════════════════════════════════════════════════════════════════
    _SCATTER_WALKS = ("lr", "rl", "noise", "oddeven")
    _DOWN_PATTERNS = ("noise", "lr", "rl", "oddeven", "center", "pairs")

    @staticmethod
    def _stride(n: int) -> int:
        """A stride coprime to n: the blue-noise walk fires every head
        once before any repeats (no RNG on a render path)."""
        for s in (3, 5, 7):
            if n % s:
                return s
        return 1

    def _walk_lit(self, kind: str, i: int, n: int, step: int,
                  dense: bool = False) -> bool:
        """Which head(s) the binary walk lights on this step: 1-2 heads
        walking the line (L->R, R->L, blue-noise) or odd/even hard flips."""
        if n <= 0:
            return False
        if kind == "oddeven":
            return (i % 2) == (step % 2)
        if kind == "noise":
            w = (step * self._stride(n)) % n
        elif kind == "rl":
            w = (n - 1) - (step % n)
        else:                                    # "lr"
            w = step % n
        if i == w:
            return True
        return dense and n >= 6 and i == (w + 1) % n

    def g_scatter(self, ctx, f, front, floor, now, color,
                  tier_want: int = 1, walk: str = "beat",
                  dim: float = 1.0, srate: float = 0.0) -> None:
        """9.2 — scatter_chase, THE user-requested signature: movers
        CONTINUOUSLY TRAVELLING per-head ellipses (ballyhoo family —
        phases scattered i*0.37, period detune <= 15%) WHILE a binary
        flash pattern walks the line — beams thrown in all directions,
        only 1-2 of them lit at any instant. Tiers by license: groove
        travels 0.10-0.2 arc/s on a per-beat walk; peak ~0.7 arc/s on
        8th notes; drop blocks ride the impact license (<= 1.15) on
        8th-16th walks. The TRAVEL always walks _aim at the granted tier
        — unlit heads keep obeying the lit-motion law (9.7: dark-move
        exemption = snap frames only, and this gesture never snaps).
        The floor line joins a half-beat late (the echo law)."""
        nf, nm = len(front), len(floor)
        tier = self._lic(min(2, max(1, tier_want)), "scatter",
                         travel=0.6) if tier_want > 0 else 0
        if tier >= 2:
            amp, per = 0.30, 1.9                 # ~1.0 arc/s peak
        elif tier == 1:
            amp, per = 0.25, 2.2                 # ~0.7 arc/s peak
        else:
            amp, per = 0.16, self._msecs(7.0)    # 0.10-0.2 arc/s band
        beat = _beat_s(f) * (2.0 if self._halftime() else 1.0)
        step_s = {"beat": beat, "8th": beat / 2.0,
                  "16th": beat / 4.0}.get(walk, beat)
        step_s = max(step_s, 0.5 / BIN_GATE_HZ)  # never outrun the gate
        kind = self._SCATTER_WALKS[
            ((f.bar_count // 4) if f.beat_reliable
             else int(now / 8.0)) % len(self._SCATTER_WALKS)]
        dense = tier >= 2
        for line, n_line, zone, lag in ((front, nf, "front", 0.0),
                                        (floor, nm, "floor",
                                         0.5 * _beat_s(f))):
            if not n_line:
                continue
            step = int(max(0.0, now - lag) / step_s)
            lvl = dim * (FLOOR_ECHO if zone == "floor" else 1.0)
            for i, h in enumerate(line):
                det = 1.0 + COHERE_DETUNE * 0.9 * (i / max(1, n_line - 1))
                ph = self._phase_s(ctx, "sc_%s%d" % (zone, i), per * det)
                ang = 2.0 * math.pi * ((ph + i * 0.37) % 1.0)
                if zone == "front":
                    pan = 0.5 + amp * math.sin(ang)
                    tilt = 0.56 + 0.40 * amp * math.cos(ang)
                else:
                    pan = 0.5 + 0.66 * amp * math.sin(ang)
                    tilt = CANOPY_TILT + 0.25 * amp * math.cos(ang)
                self._aim(ctx, h, pan, tilt, tier=tier)
                on = self._bin("sc_%s%d" % (zone, i),
                               self._walk_lit(kind, i, n_line, step, dense),
                               now)
                d, fxw = self._fx(lvl if on else 0.0, i, n_line, zone=zone)
                h.set_dimmer(d)
                h.set_color("white" if fxw else color)
                h.set_gobo("open")
                _strobe(h, srate if (on and zone == "front") else 0.0)
                h.set_prism(False)

    def g_down(self, ctx, f, front, floor, now, color,
               rate: str = "beat", dim: float = 1.0) -> None:
        """9.3 — down_matrix: every head tilted to the LOW end of the
        calibrated window (DOWN_ZONE_TILT_LO..HI in program space — crowd
        airspace, NOT the raw-calibrated APRON wash), pan FAN_TIGHT,
        position static or drifting <= 0.05 arc/s, heads cycling fully
        ON/OFF. Patterns rotate per 4 bars (blue-noise no-repeat, L->R,
        R->L, odd/even, centre-out, pairs); the walk runs per-beat in
        groove/peak, 8ths in drop blocks, per-bar in the breakdown
        variant. DOWN_ZONE_DIM_CAP caps the dimmer while the tilt sits
        under 0.15 — the in-zone discipline, applied at the author side
        (no strobe, no prism in the zone either)."""
        nf, nm = len(front), len(floor)
        beat = _beat_s(f) * (2.0 if self._halftime() else 1.0)
        step_s = {"beat": beat, "8th": beat / 2.0,
                  "bar": 4.0 * _beat_s(f)}.get(rate, beat)
        step_s = max(step_s, 0.5 / BIN_GATE_HZ)
        kind = self._DOWN_PATTERNS[
            ((f.bar_count // 4) if f.beat_reliable
             else int(now / 8.0)) % len(self._DOWN_PATTERNS)]
        # v4.4: TRIANGLE, not sine. down_matrix authors "static or drifting
        # <= 0.05 arc/s" and the flashing walk is the gesture — but a 0.03
        # sine over 12 s spends its turns under the liveness meter, which is
        # how the T3 ride-out measured 60 % moving with 2.6 s still streaks
        # on a stalled envelope. Same amplitude, same ceiling (0.015 arc/s,
        # a third of the gesture's own limit), one constant rate.
        drift = 0.03 * _tri(self._phase_s(ctx, "dm_drift", 8.0))
        span = DOWN_TILT_HI - DOWN_TILT_LO
        for line, n_line, zone in ((front, nf, "front"),
                                   (floor, nm, "floor")):
            if not n_line:
                continue
            step = int(now / step_s) + (1 if zone == "floor" else 0)
            lvl = dim * (FLOOR_ECHO if zone == "floor" else 1.0)
            for i, h in enumerate(line):
                if kind == "center":
                    on = _pair(i, n_line) == (step % max(1, n_line // 2))
                elif kind == "pairs":
                    pod = min(i, n_line - 1 - i) if n_line > 1 else 0
                    npods = max(1, (n_line + 1) // 2)
                    on = pod == (step * self._stride(npods)) % npods
                else:
                    on = self._walk_lit(kind, i, n_line, step)
                tilt = DOWN_TILT_LO + span * (0.5 + 0.5 * _swing(
                    0.13 * i)) + drift
                tilt = max(DOWN_TILT_LO, min(DOWN_TILT_HI, tilt))
                self._aim(ctx, h, _fan_tight(i, n_line)[0], tilt, low=True)
                on = self._bin("dm_%s%d" % (zone, i), on, now)
                d, fxw = self._fx(min(lvl, DOWN_DIM_CAP) if on else 0.0,
                                  i, n_line, zone=zone)
                h.set_dimmer(min(d, DOWN_DIM_CAP))
                h.set_color("white" if fxw else color)
                h.set_gobo("open")
                h.set_strobe(0.0)                # no strobe in the zone
                h.set_prism(False)               # no prism in the zone

    # Bench/regression driver: one catalog block standalone per frame.
    GESTURE_ORDER = ("chase_deck", "rake", "runner", "volley", "popcorn",
                     "prism_rake", "ballyhoo_fast", "ballyhoo_lazy",
                     "tilt_ripple", "crowd_dip", "xmorph", "ladder", "pods",
                     "searchlights", "nod", "canopy_breathe", "pingpong",
                     "peel", "blink_fill", "gobo_morph", "beam_stab",
                     "scatter", "down")

    def gesture_demo(self, ctx, name: str, pattern: str = "a") -> None:
        """Render ONE catalog gesture as a whole frame — how the bench, the
        regression harness and (later) busking pads exercise blocks the
        arc tables compose. Unknown names render nothing."""
        f = self._sync(ctx)
        front, floor = _lines(ctx)
        if not front:
            return
        now = _now(ctx)
        color = _mover_color(f)
        if name == "chase_deck":
            self.g_chase_deck(ctx, f, front, floor, now, color, pattern)
        elif name == "rake":
            self.g_rake(ctx, f, front, floor, now, color)
        elif name == "runner":
            self.g_runner(ctx, f, front, floor, now, color)
        elif name == "volley":
            self.g_volley(ctx, f, front, floor, now, color)
        elif name == "popcorn":
            self.g_popcorn(ctx, f, front, floor, now, color)
        elif name == "prism_rake":
            self.g_prism_rake(ctx, f, front, floor, now, color)
        elif name == "ballyhoo_fast":
            self.g_ballyhoo(ctx, f, front, floor, now, color, fast=True)
        elif name == "ballyhoo_lazy":
            self.g_ballyhoo(ctx, f, front, floor, now, color, fast=False)
        elif name == "tilt_ripple":
            self.g_tilt_ripple(ctx, f, front, floor, now, color, peak=True)
        elif name == "crowd_dip":
            self.g_crowd_dip(ctx, f, front, floor, now, color)
        elif name == "xmorph":
            self.g_xmorph(ctx, f, front, floor, now, color)
        elif name == "ladder":
            self.g_ladder(ctx, f, front, floor, now, color)
        elif name == "pods":
            self.g_pods(ctx, f, front, floor, now, color)
        elif name == "searchlights":
            self.g_searchlights(ctx, f, front, floor, now, color)
        elif name == "nod":
            self.g_nod(ctx, f, front, floor, now, color)
        elif name == "canopy_breathe":
            self.g_canopy_breathe(ctx, f, front, floor, now, color)
        elif name == "pingpong":
            self.g_pingpong(ctx, f, front, floor, now, color)
        elif name == "peel":
            self.g_peel(ctx, f, front, floor, now, color)
        elif name == "blink_fill":
            self.g_blink_fill(ctx, f, front, floor, now, color)
        elif name == "gobo_morph":
            self.g_gobo_morph(ctx, f, front, floor, now, color)
        elif name == "beam_stab":
            self.g_beam_stab(ctx, f, front, floor, now, color)
        elif name == "scatter":
            self.g_scatter(ctx, f, front, floor, now, color,
                           tier_want=1, walk="8th")
        elif name == "down":
            self.g_down(ctx, f, front, floor, now, color, rate="beat")

    def _sustain_base(self, f: _Frame, now: float) -> float:
        """The plateau's dimmer base — the profile's sustain level, or the
        wub follower when the genre licenses it. A live wub is LATCHED for
        a second: the follower must ride through the envelope's own zero
        crossings (wub == 0 twice per cycle) without snapping to the
        plateau for one frame, while a Director that stops publishing
        (field back at its 0.0 default) still hands back. Extracted
        verbatim from _render_sustain so the arc engine and the plateau
        share ONE definition of the ride level."""
        try:
            level = float(self._knobs.get("sustain_level", 0.0))
        except (TypeError, ValueError):
            level = 0.0
        if level <= 0.0:
            level = float(getattr(cfg, "SUSTAIN_LEVEL_DEFAULT", 0.75))
        # NaN-safe: `nan > 0.0` is False so a poisoned wub never re-arms the
        # latch, but a NaN arriving INSIDE a live second would have carried
        # straight into the dimmer and blacked both lines. Clamp at the
        # read — the follower loses that frame's modulation, not the room.
        wub = _clip01(f.wub)
        if wub > 0.0:
            self._wub_seen_t = now
        use_wub = (bool(self._knobs.get("wub_follow", False))
                   and (now - self._wub_seen_t) < 1.0)
        wfloor = _clip01(float(getattr(cfg, "SUSTAIN_WUB_FLOOR", 0.25)))
        return (wfloor + (1.0 - wfloor) * wub) if use_wub else level

    # ── THE DROP KIT (CHOREOGRAPHY 8.3; annexes RA rank 3 + RC) ────────
    # Block tables per arc, indexed by drop_block % len. Each row is
    # (gesture, pose) and differs from its predecessor in exactly ONE slot
    # — the one-dimension-per-switch discipline is authored into the
    # tables, not policed at runtime. Colour steps ride the switch snap
    # through _color_step_due; the gobo morph (rank 21) is the late-block
    # changed dimension for the arcs that have spent position and pattern.
    _ARC_REVEALS = ("unison", "lr", "center", "oddeven")
    # v4.2 (§9.2/9.3/9.6): scatter_chase and down_matrix join every deck,
    # and the RIDE DIVERSITY rule is authored into the tables — any 4
    # consecutive rows (cyclically) draw from >= 3 gesture families, so no
    # ride is a single texture (sequencer-enforced; the 9.7 test walks
    # these tables). The one-dimension-per-switch discipline yields to the
    # diversity rule exactly where §9 amends §8.3.
    _ARC_A = (("runner4", "fan"), ("volley", "fan"),
              ("rake", "fan"), ("scatter", "fan"))
    _ARC_B = (("chase:a", "fan"), ("scatter", "fan"),
              ("chase:b", "fan"), ("down", "fan_tight"))
    _ARC_C = (("canopy", "x+"), ("scatter", "fan"),
              ("canopy", "x-"), ("down", "fan_tight"))
    _ARC_D = (("grind", "fan"), ("scatter", "fan"),
              ("grind", "cross"), ("down", "fan_tight"))
    _ARC_E = (("bloom:0", "soft"), ("canopy", "x+"),
              ("bloom:2", "soft"), ("xmorph", "soft"))

    def _render_arc(self, ctx, f: _Frame, front: list, floor: list,
                    now: float) -> None:
        """The drop-arc sequencer — the 'drop dies after seconds' fix.

        Consumes the Director's published block clock (drop_block /
        drop_fill / drop_arc / drop_escalation) inside drop_phase ==
        'sustain'; IMPACT (bar 0's hit+burst) stays the untouched v2 path
        and RESOLVE is the existing tail. Only reachable while drop_arc is
        non-empty — drop_arc == '' renders _render_sustain byte-identical,
        which is the v2/v3 identity gate the sim enforces.

          RIDE    the block's gesture at the block's intensity, over the
                  RD R1 counter-sweep so ≥90% of frames keep a head moving;
          FILL    the block's last bar: double-time acknowledgment — chase
                  density doubles, and the fill is the ONE licensed strobe
                  window (metered through _strobe_grant; escalation 0
                  withholds to the final half-bar and keeps the floor out,
                  so drop 2 can exceed drop 1);
          SWITCH  on the block edge: a dark snap to the table's next row
                  with a rotated reveal + colour step (+ gobo morph on
                  late blocks) — softened to a lit glide when the grid is
                  untrusted (a mid-cell snap reads worse than none, RC) and
                  always a glide on arc E (soft grammar).

        Arc C's apron fills are STUBBED behind the calibration flag: until
        tdown records the zone, fills fall back to the double-time depth
        chase and no in-zone frame is ever authored."""
        nf, nm = len(front), len(floor)
        color = _mover_color(f)
        arc = _arc_id(f.drop_arc)
        table = getattr(self, "_ARC_" + arc)
        # NaN-safe counters (_ival): int(NaN) RAISES, and a raise on every
        # frame is indistinguishable on the rig from the freeze this whole
        # section exists to prevent — the runner's catch-all swallows it and
        # the heads hold their last pose, lit, until the watchdog notices.
        block = max(0, _ival(f.drop_block))
        esc = max(0, min(2, _ival(f.drop_escalation)))
        fill = _clip01(f.drop_fill)
        # 9.5 opening-block rule: the Director rotates a per-drop deck
        # offset (drop_block_off) so two consecutive drops on the same arc
        # never OPEN with the same block family. 0 (the frozen default)
        # reads the tables exactly as authored.
        off = max(0, _ival(getattr(f, "drop_block_off", 0) or 0))
        gest, pose = table[(block + off) % len(table)]
        soft = bool(self._knobs.get("soft_drop", False))

        # ── SWITCH: the one-bar arrival on the 8-bar boundary ──
        if self._arc_block is None:
            self._arc_block = block
        elif block != self._arc_block:
            self._arc_block = block
            self._arc_dir = -self._arc_dir
            self._rake_t0 = None                 # each block re-arms its pass
            self._arc_reveal += 1
            if arc != "E" and not soft and f.beat_reliable:
                rv = self._ARC_REVEALS[self._arc_reveal
                                       % len(self._ARC_REVEALS)]
                # ONE FAST VOICE (8.5): the laser owns the boundary instant
                # (its statement change + 1-beat dark gap land ON the block
                # edge), so the mover snap takes beat 2 of the arrival bar —
                # the SWITCH is a one-bar arrival, and the two fast voices
                # never share a frame by construction.
                self._snap_fx.start(now, reveal=rv, dark_s=0.35,
                                    delay=_beat_s(f))
                if floor:
                    self._floor_snap(now, f, reveal=rv, dark_s=0.35)
        jump = self._snap_fx.update(now)
        fjump = self._floor_fx.update(now) if floor else False
        # every gesture's dim rides the SWITCH reveal gate through _fx
        self._arc_gate = arc != "E" and not soft
        if jump:
            self._color_step_due()               # accent step, inside the dark
            if arc in ("A", "B") and block % len(table) >= 2:
                self._gobo_i += 1                # rank 21: wheel turns dark
            for h in front:
                h.snap = True                    # the arrival jump is a snap
        if fjump:
            for h in floor:
                h.snap = True

        # ── strobe: fills only, centrally metered (RD R1: one 1-bar burst
        # per 8 bars IS the fill bar). E never strobes; C's fill belongs to
        # the apron wash / depth chase.
        srate = 0.0
        if (arc in ("A", "B", "D") and not soft
                and fill > (0.5 if esc == 0 else 0.0)):
            srate = self._strobe_grant(ctx, f, STROBE_MAX)
        floor_on = esc >= 1                      # drop 1 withholds the floor
        base = self._sustain_base(f, now)
        dense = 1.0 + 0.5 * esc                  # escalation: chase density

        # ── 9.4: ONE full-room strobe bar per FULL_ROOM_BARS — the odd
        # block's fill bar goes all-heads unison (pattern f: movers, with
        # the ceiling's promoted wall joining on the same block clock),
        # spent through the exact same grant above; a refused budget
        # (srate 0) means no full-room bar, ever.
        blocks_per = max(1, int(round(FULL_ROOM_BARS / 8.0)))
        if (srate > 0.0 and fill > 0.0 and arc in ("A", "B", "D")
                and not soft and block % blocks_per == blocks_per - 1):
            self.g_chase_deck(ctx, f, front, floor if floor_on else [],
                              now, color, pattern="f", srate=srate,
                              dim=1.0)
            return

        # ── the v4.2 deck rows (9.2 scatter / 9.3 down / E's xmorph) —
        # shared across arcs, so they dispatch ahead of the arc branches.
        if gest == "scatter":
            self.g_scatter(ctx, f, front, floor if floor_on else [],
                           now, color, tier_want=2,
                           walk=("16th" if esc >= 2 else "8th"),
                           dim=max(0.8, base), srate=srate)
            return
        if gest == "down":
            self.g_down(ctx, f, front, floor if floor_on else [],
                        now, color, rate="8th", dim=max(0.8, base))
            return
        if gest == "xmorph":
            self.g_xmorph(ctx, f, front, floor, now, color, dim=base)
            return

        if arc == "A":
            if gest == "volley":
                self.g_volley(ctx, f, front, floor, now, color,
                              dim=base, srate=srate)
            elif gest.startswith("runner"):
                hps = 4.0 * dense * (2.0 if fill > 0.0 else 1.0)
                self.g_runner(ctx, f, front, floor, now, color,
                              heads_per_s=hps, direction=self._arc_dir,
                              dim=max(0.7, base), srate=srate)
            else:                                # rake blocks
                self.g_rake(ctx, f, front, floor if floor_on else [],
                            now, color, waved=esc >= 1,
                            dim=max(0.7, base), srate=srate,
                            cross_tilt=pose == "cross")
            return

        if arc == "B":
            pat = gest.split(":")[1]
            if fill > 0.0 and srate > 0.0:
                pat = "f"                        # final-bar all-heads unison
            self.g_chase_deck(ctx, f, front, floor if floor_on else [],
                              now, color, pattern=pat, srate=srate,
                              dim=max(0.8, base))
            return

        if arc == "C":
            zone = _apron_prog()
            if fill > 0.0 and zone is not None and not soft:
                # v4.3 (CHOREOGRAPHY 10.2): LIVE. The user's tdown session
                # recorded the zone, so C's fill bar is the apron wash it
                # was always written as — the front dips to the calibrated
                # strip while the floor holds the wall (finalize's
                # structural caps double-bind dim/strobe/prism).
                self.g_crowd_dip(ctx, f, front, floor, now, color)
                return
            # uncalibrated rigs only: the depth chase doubles instead
            self.g_canopy_breathe(ctx, f, front, floor, now, color,
                                  dim=base, xsign=(1.0 if pose == "x+"
                                                   else -1.0),
                                  srate=0.0)
            return

        if arc == "D":
            if fill > 0.0:
                # the wub genre's fill: teleport popcorn at full wub dim
                self.g_popcorn(ctx, f, front, floor if floor_on else [],
                               now, color, dim=base,
                               srate=srate if floor_on else 0.0)
                return
            pose_fn = {"fan": _fan, "cross": _cross,
                       "fan_tight": _fan_tight, "crown": _crown}[pose]
            ph = self._phase_s(ctx, "grind", 10.0)
            ang = 2.0 * math.pi * ph
            for i, h in enumerate(front):
                po = pose_fn(i, nf)
                # the slow grind: pose glides walk in at the lit rate (the
                # governor owns the transition), a ±0.10 ellipse on top
                self._aim(ctx, h, po[0] + 0.10 * math.sin(ang),
                          po[1] + 0.05 * math.cos(ang))
                d, fxw = self._fx(base, i, nf)
                h.set_dimmer(d)
                h.set_color("white" if fxw else color)
                h.set_gobo("open")
                h.set_strobe(0.0)
                h.set_prism(False)
            for j, h in enumerate(floor):
                self._aim(ctx, h, _fan_tight(j, nm)[0]
                          + 0.07 * math.sin(ang), CANOPY_TILT)
                d, fxw = self._fx(base * (1.0 if floor_on else 0.55),
                                  j, nm, zone="floor")
                h.set_dimmer(d)
                h.set_color("white" if fxw else color)
                h.set_gobo("open")
                h.set_strobe(0.0)
                h.set_prism(False)
            return

        # arc E — SOFT: the house bloom extended. Bloom centres rotate per
        # block, the canopy glides, switch-ups are lit glides, never
        # snaps; zero strobe, zero white, ever. v4.2: the deck's ride
        # diversity (9.6) rotates ANALOG families here — canopy breathe
        # and the lit X-morph — because the soft grammar licenses no
        # binary cuts (9.1 is a flavour, not a mandate).
        if gest == "canopy":
            self.g_canopy_breathe(ctx, f, front, floor, now, color,
                                  dim=base, xsign=(1.0 if pose == "x+"
                                                   else -1.0), srate=0.0)
            return
        k = int(gest.split(":")[1]) % 4
        origin = (0.5, 0.15, 0.85, -1.0)[k]      # centre / L / R / edges
        blm = _wave(self._phase(ctx, f, "sbloom", 2.0))
        for i, h in enumerate(front):
            pan, _t = _fan(i, nf)
            self._aim(ctx, h, pan, 0.52)         # lit glide, never a snap
            x = _pos(i, nf)
            dist = (1.0 - _dist(i, nf)) if origin < 0.0 else abs(x - origin)
            w = max(0.0, 1.0 - dist * 1.6)
            d, fxw = self._fx(0.30 + 0.65 * blm * w + 0.05, i, nf)
            h.set_dimmer(d)
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            self._aim(ctx, h, *self._canopy_live(ctx, f, j, nm))
            d, fxw = self._fx(FLOOR_ECHO * (0.30 + 0.55 * blm), j, nm,
                              zone="floor")
            h.set_dimmer(d)
            h.set_color(color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def _arc_takeover(self, ctx, f: _Frame) -> bool:
        """CHOREOGRAPHY 8.3: while the Director publishes a KNOWN drop arc
        inside drop_phase == 'sustain', the DROP KIT owns the room no matter
        which steady program the look ring happened to cast — the Director
        deliberately exits impact into peak for the sustain (RD R1), so the
        ride must not depend on which peak program was on deck. Every steady
        program calls this right after _sync(); True = the frame is already
        rendered. Inert unless drop_arc names a real arc, so the v2/v3
        identity gate holds bit for bit."""
        if f.drop_phase != "sustain" or not _arc_id(f.drop_arc):
            return False
        front, floor = _lines(ctx)
        if front:
            self._render_arc(ctx, f, front, floor, _now(ctx))
        return True

    def render(self, ctx) -> None:
        raise NotImplementedError


# ──────────────────────────────────────────────────────────────────────
class Drift(_MoverProgram):
    """Idle and silence — WALL, nearly still by design. The whole line sways
    ±0.06 on a 60 s period, the dimmer breathes 0.05–0.12, and every ~2 min
    the wall re-strikes itself through a dark snap onto a slightly different
    centre, so an hour of idle never fossilises. This is the look between
    songs: it must never take attention.

    Floor layer (doc 6): a WALL echo of the front's breathing — the same
    breath half a bar late at 0.6 brightness, the re-pose riding its own dark
    snap one bar behind the front's."""
    name, label = "drift", "Drift"

    def _init_state(self) -> None:
        super()._init_state()
        self._repose_t = None          # adopted on the first rendered frame
        self._bias = 0.04              # which side of centre the wall leans
        self._floor_bias = 0.04        # the floor's lean (flips a bar later)

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        if self._arc_takeover(ctx, f):
            return                      # the Drop Kit owns the sustain (8.3)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)

        if self._repose_t is None:
            self._repose_t = now
        if now - self._repose_t >= 120.0:        # the ~2 min dark re-pose
            self._repose_t = now
            self._snap_fx.start(now, reveal="unison")
            if floor:
                self._floor_snap(now, f, reveal="unison")
        jump = self._snap_fx.update(now)
        if jump:
            self._bias = -self._bias             # the re-pose, inside the dark

        sway = 0.06 * _swing(self._phase_s(ctx, "sway", self._msecs(60.0)))
        bp = self._phase_s(ctx, "breath", 9.0)
        breath = _wave(bp)
        for i, h in enumerate(front):
            pan, tilt = self._fx_pose(i, nf, *_wall(i, nf))
            self._aim(ctx, h, pan + sway + self._bias, tilt, snap=jump)
            dim, fxw = self._fx((0.05 + 0.07 * breath)
                                * self._snap_fx.gate(i, nf, now), i, nf)
            h.set_dimmer(dim)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

        if not floor:
            return
        fjump = self._floor_fx.update(now)
        if fjump:
            self._floor_bias = -self._floor_bias
        # The echo gesture: the floor repeats the front's breathing half a bar
        # late, at the row's 0.6 — an answer, not a mirror.
        echo = _wave((bp - 2.0 * _beat_s(f) / 9.0) % 1.0)
        for j, h in enumerate(floor):
            pan, tilt = self._fx_pose(j, nm, *_wall(j, nm), zone="floor")
            self._aim(ctx, h, pan + sway + self._floor_bias, tilt, snap=fjump)
            dim, fxw = self._fx(0.6 * (0.05 + 0.07 * echo)
                                * self._floor_fx.gate(j, nm, now),
                                j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class LineWave(_MoverProgram):
    """The groove signature. FAN held while a DIMMER wave travels the line
    left→right once per bar (crest 1.0, trough 0.25, ~2.5 heads wide — twice
    per bar past the peak-energy threshold, because intensity is what is
    allowed to dance fast). Under it, two slow agreements: a tilt seesaw
    ±0.14 across 8 bars and a whole-line pan sway ±0.10 across 4 bars — the
    formation leans together, which reads huge because every beam agrees.
    Phrase turnaround: dark snap between FAN and FAN_TIGHT with the colour
    step inside the darkness (alternate phrases run the two-tone split:
    odd heads palette, even heads white at low dim).

    Floor layer (doc 6): the wavefront CONTINUES into the floor line — one
    pulse crossing the whole room — while the floor holds FAN_TIGHT and rides
    the turnaround snap one bar late as pure punctuation (no pose change; the
    table holds the floor's pose). Declared deviations: the floor crest runs
    half a WAVE CYCLE behind — half a bar in the slow wave, the doc's own
    number, but still a visible chase when the peak look doubles the wave
    rate (a half-BAR lag there is a full cycle, i.e. no chase at all); the
    front's whole-line sway and tilt seesaw extend to the floor so the room
    keeps leaning together."""
    name, label = "line_wave", "Line Wave"

    def _init_state(self) -> None:
        super()._init_state()
        self._tight = False
        self._two = False

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        if self._arc_takeover(ctx, f):
            return                      # the Drop Kit owns the sustain (8.3)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)

        if self._pose_due(ctx, f):                       # phrase turnaround
            self._snap_fx.start(now, reveal="lr", step_s=0.04)
            if floor:
                self._floor_snap(now, f, reveal="lr", step_s=0.04)
        jump = self._snap_fx.update(now)
        if jump:
            self._tight = not self._tight
            if self._color_step_due():           # colour step, inside the dark
                self._two = not self._two        # (cadence 1 = every snap, v2)

        pose = _fan_tight if self._tight else _fan
        fast = f.energy >= _peak_energy()
        # Halftime (dnb/dubstep): the dimmer wave crosses once per TWO bars —
        # the chase clock derives from the half tempo, per the profile.
        cb = 2.0 if self._halftime() else 1.0
        crest_p = self._phase(ctx, f, "crest", (0.5 if fast else 1.0) * cb)
        seesaw = _swing(self._phase(ctx, f, "seesaw", self._mbars(8.0)))
        sway = 0.10 * _swing(self._phase(ctx, f, "sway", self._mbars(4.0)))
        hw = 1.25 / max(1, nf - 1)               # half-width: ~2.5 heads total
        crest = crest_p * (1.0 + 2.0 * hw) - hw  # enters off-left, exits off-right

        for i, h in enumerate(front):
            pan, tilt = pose(i, nf)
            pan, tilt = self._fx_pose(i, nf, pan + sway,
                                      tilt + 0.14 * (2.0 * _spread(i, nf))
                                      * seesaw)
            self._aim(ctx, h, pan, tilt, snap=jump)
            dx = abs(_pos(i, nf) - crest)
            wave = 0.5 + 0.5 * math.cos(math.pi * min(1.0, dx / hw))
            dim = 0.25 + 0.75 * wave             # trough 0.25, crest 1.0
            white = self._two and i % 2 == 0
            if white:
                dim *= 0.35                      # two-tone: even = white, low
            dim, fxw = self._fx(dim * self._snap_fx.gate(i, nf, now), i, nf)
            h.set_dimmer(dim)
            h.set_color("white" if (white or fxw) else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

        if not floor:
            return
        fjump = self._floor_fx.update(now)
        # Depth chase: the same wavefront, half a cycle behind, crossing the
        # floor line L→R after it leaves head 8.
        hwf = 1.25 / max(1, nm - 1)
        crest_f = ((crest_p - 0.5) % 1.0) * (1.0 + 2.0 * hwf) - hwf
        for j, h in enumerate(floor):
            pan, tilt = _fan_tight(j, nm)        # the table: floor holds FAN_TIGHT
            pan, tilt = self._fx_pose(j, nm, pan + sway,
                                      tilt + 0.14 * (2.0 * _spread(j, nm))
                                      * seesaw, zone="floor")
            self._aim(ctx, h, pan, tilt, snap=fjump)
            dx = abs(_pos(j, nm) - crest_f)
            wave = 0.5 + 0.5 * math.cos(math.pi * min(1.0, dx / hwf))
            dim, fxw = self._fx((0.25 + 0.75 * wave)
                                * self._floor_fx.gate(j, nm, now),
                                j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_color("white" if fxw else color)  # the answer voice: base
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class Crossover(_MoverProgram):
    """CROSS held: odd heads aim one way, even heads the other, the beams
    trading sides over the floor. The fast dancing is the per-beat odd/even
    dimmer flip (0.9 / 0.35) EASED over ~80 ms — a melt, not a cut. The only
    lit motion is a unison tilt drift ±0.08 across 8 bars; every 4 bars the
    cross direction flips through a dark snap with an L→R ripple reveal.

    Floor layer (doc 6): counter-cross — the floor's X held OPPOSITE the
    front's, snapping to the new opposite one bar after the front flips, with
    the odd/even melt running swapped so the two lines trade weight."""
    name, label = "crossover", "Crossover"

    def _init_state(self) -> None:
        super()._init_state()
        self._dir = 1.0
        self._floor_dir = -1.0         # counter-cross: opposite from the start
        self._mix = 0.5                # eased odd/even flip state, 0..1

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        if self._arc_takeover(ctx, f):
            return                      # the Drop Kit owns the sustain (8.3)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)

        if self._pose_due(ctx, f, bar_every=4):
            self._snap_fx.start(now, reveal="lr", step_s=0.04)
            if floor:
                self._floor_snap(now, f, reveal="lr", step_s=0.04)
        jump = self._snap_fx.update(now)
        if jump:
            self._dir = -self._dir

        drift = 0.08 * _swing(self._phase(ctx, f, "drift", self._mbars(8.0)))
        # The odd/even flip rides the STEP clock: per beat, per 2 beats under
        # halftime — the melt breathes at the tempo the genre actually moves.
        target = 1.0 if self._step_i() % 2 == 0 else 0.0
        k = 1.0 - math.exp(-_dt(ctx) / 0.08)     # the ~80 ms melt
        self._mix += (target - self._mix) * k
        # v4.2 (CHOREOGRAPHY 9.1): past BINARY_CUT_ENERGY the flip becomes
        # the HARD-CUT flavour — fully ON vs fully OFF, no easing, each
        # head's flip walking the wall-clock _bin gate (<= 10 Hz). At or
        # below the threshold the 0.35/0.9 melt renders bit-identical.
        hard = f.energy > BINARY_CUT_ENERGY

        # v4 (RD R3 + R4 + RA rank 20): texture drift under the held X, the
        # phrase-turnaround runner fill and the phrase-end unison blink.
        dp, dtl = self._texture(ctx, f)
        bf = self._blink_fill(now, f)

        for i, h in enumerate(front):
            pan, tilt = self._fx_pose(i, nf, *_cross(i, nf, self._dir))
            self._aim(ctx, h, pan + dp, tilt + drift + dtl, snap=jump)
            blip = bf or self._fill8(f, i, nf, now)
            if hard:
                on = self._bin("xc%d" % i,
                               (i % 2) == (self._step_i() % 2), now)
                lvl = 1.0 if on else 0.0
            else:
                m = self._mix if i % 2 == 0 else 1.0 - self._mix
                lvl = 0.35 + 0.55 * m
            if blip:
                lvl = max(lvl, 0.9)
            dim, fxw = self._fx(lvl * self._snap_fx.gate(i, nf, now), i, nf)
            h.set_dimmer(dim)
            h.set_color("white" if (blip or fxw) else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

        if not floor:
            return
        fjump = self._floor_fx.update(now)
        if fjump:
            self._floor_dir = -self._dir         # counter the front's NEW X
        for j, h in enumerate(floor):
            pan, tilt = self._fx_pose(j, nm, *_cross(j, nm, self._floor_dir),
                                      zone="floor")
            self._aim(ctx, h, pan + dp, tilt + drift + dtl, snap=fjump)
            blip = bf or self._fill8(f, j, nm, now, zone="floor")
            if hard:                             # the counter-line, swapped
                on = self._bin("xcf%d" % j,
                               (j % 2) != (self._step_i() % 2), now)
                lvl = 1.0 if on else 0.0
            else:
                m = 1.0 - self._mix if j % 2 == 0 else self._mix   # swapped
                lvl = 0.35 + 0.55 * m
            if blip:
                lvl = max(lvl, 0.9)
            dim, fxw = self._fx(lvl * self._floor_fx.gate(j, nm, now),
                                j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_color("white" if (blip or fxw) else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class PhraseFan(_MoverProgram):
    """The flower. FOCUS opens to FAN across exactly ONE phrase, eased via
    phrase_pos so the shape resolves where the music does; the dimmer rides
    energy 0.3–0.9; once per bar a white runner blip walks outward pair by
    pair; and the phrase wrap is a 0.4 s dark reset back to the closed flower
    (the room's palette rotates on the same phrase cadence, so the new colour
    lands inside this darkness when both align). A gentle whole-line sway
    keeps the flower alive between openings — and keeps the outer heads
    travelling, which is what makes the opening read as motion and not as a
    slideshow of two poses.

    Floor layer (doc 6): breathing room — the floor CLOSES as the front
    opens (FAN shutting into FOCUS across the same phrase), dim echoed at
    0.7, the white runner answered half a bar late at echo strength. Across
    the phrase wrap the floor HOLDS its last counter-pose until its own dark
    snap lands one bar after the front's reset, so the counter never glides
    lit through the wrap discontinuity."""
    name, label = "phrase_fan", "Phrase Fan"

    def _init_state(self) -> None:
        super()._init_state()
        self._runner_t = -1e9
        self._bar_seen = None
        self._w = 0.0                  # last commanded opening, for the reset
        self._floor_hold = None        # counter-pose frozen across the wrap

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        if self._arc_takeover(ctx, f):
            return                      # the Drop Kit owns the sustain (8.3)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)

        # The dark reset only fires when there is an open fan to reset — a
        # parked flower (grid gone, phrase_pos faded to 0) stays still instead
        # of blinking at nothing every 2 s.
        if self._pose_due(ctx, f) and self._w > 0.15:
            self._snap_fx.start(now, reveal="center", step_s=BLOOM_STEP_S,
                                dark_s=0.4)
            if floor:
                self._floor_snap(now, f, reveal="center", step_s=BLOOM_STEP_S,
                                 dark_s=0.4)
                self._floor_hold = self._w       # freeze the counter-pose
        jump = self._snap_fx.update(now)

        # The runner: once per bar (every 2nd bar under halftime — the step
        # clock derives from the half tempo), walking outward pair by pair.
        if self._bar_seen is None:
            self._bar_seen = f.bar_count
        if f.beat_reliable:
            run = f.bar_count != self._bar_seen
            if run and self._halftime() and f.bar_count % 2 != 0:
                run = False
        else:
            every = 8 if self._halftime() else 4
            run = self._accent and self._accent_i % every == 0
        self._bar_seen = f.bar_count
        if run:
            self._runner_t = now

        w = _ease(f.phrase_pos)
        self._w = w
        sway = 0.09 * _swing(self._phase(ctx, f, "sway", self._mbars(4.0)))

        for i, h in enumerate(front):
            fp, ft = _focus(i, nf)
            ap, at = _fan(i, nf)
            pan, tilt = self._fx_pose(i, nf, fp + (ap - fp) * w + sway,
                                      ft + (at - ft) * w)
            self._aim(ctx, h, pan, tilt, snap=jump)
            dim = 0.30 + 0.60 * f.energy
            age = now - (self._runner_t + _pair(i, nf) * 0.07)
            blip = 0.0 <= age < 0.09
            if blip:
                dim = max(dim, 0.95)
            dim, fxw = self._fx(dim * self._snap_fx.gate(i, nf, now), i, nf)
            h.set_dimmer(dim)
            h.set_color("white" if (blip or fxw) else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

        if not floor:
            return
        fjump = self._floor_fx.update(now)
        if fjump:
            self._floor_hold = None              # jump onto the live phrase
        wf = self._floor_hold if self._floor_hold is not None else w
        for j, h in enumerate(floor):
            ap, at = _fan(j, nm)
            fp, ft = _focus(j, nm)
            # Counter-pose: the floor closes as the front opens.
            pan, tilt = self._fx_pose(j, nm, ap + (fp - ap) * wf + sway,
                                      at + (ft - at) * wf, zone="floor")
            self._aim(ctx, h, pan, tilt, snap=fjump)
            dim = FLOOR_ECHO * (0.30 + 0.60 * f.energy)
            agef = now - (self._runner_t + 2.0 * _beat_s(f)
                          + _pair(j, nm) * 0.07)
            blip = 0.0 <= agef < 0.09            # the runner's echo
            if blip:
                dim = max(dim, FLOOR_ECHO * 0.95)
            dim, fxw = self._fx(dim * self._floor_fx.gate(j, nm, now),
                                j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_color("white" if (blip or fxw) else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class CenterBloom(_MoverProgram):
    """Peak and afterglow. CROWN held — pan static, tilts alternating low and
    high — and every beat an INTENSITY bloom walks centre→out at 45 ms per
    pair, dying inside 0.8 of a beat. The position is still; the bloom is the
    dance. Every 4 bars the crown inverts (low↔high swap, a big tilt jump)
    through a dark snap with a centre-out reveal. In a drop tail the whole
    look floors on drop_env, so the hand-over from drop_slam decays instead
    of cutting.

    Floor layer (doc 6): the bloom radiates front-centre → front-edges →
    floor line — the stagger schedule extends ~120 ms past the front's edges
    and keeps walking centre-out across the floor's own CROWN, whose invert
    rides a dark snap one bar behind the front's. The drop_env floor binds
    both lines."""
    name, label = "center_bloom", "Center Bloom"

    def _init_state(self) -> None:
        super()._init_state()
        self._invert = False
        self._floor_invert = False     # the floor crown's, one bar behind

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        if self._arc_takeover(ctx, f):
            return                      # the Drop Kit owns the sustain (8.3)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)

        if self._pose_due(ctx, f, bar_every=4):
            self._snap_fx.start(now, reveal="center", step_s=BLOOM_STEP_S)
            if floor:
                self._floor_snap(now, f, reveal="center", step_s=BLOOM_STEP_S)
        jump = self._snap_fx.update(now)
        if jump:
            self._invert = not self._invert

        # tau such that the bloom has ~died by 0.8 beats (e^-3). The delay
        # schedule is the geography: centre-out over the front, then off the
        # front's edges onto the floor line ~120 ms later, centre-out again.
        # Under halftime the bloom fires on every OTHER accent and breathes
        # over the doubled beat — the pulse the genre actually dances to.
        delays = [_pair(i, nf) * BLOOM_STEP_S for i in range(nf)]
        if floor:
            edge = max(delays) if delays else 0.0
            delays += [edge + FLOOR_LAG_S + _pair(j, nm) * BLOOM_STEP_S
                       for j in range(nm)]
        beat_eff = _beat_s(f) * (2.0 if self._halftime() else 1.0)
        env = self._ripple(ctx, delays, 0.27 * beat_eff, self._step_hit(),
                           strength=_clip01(0.7 + 0.3 * f.energy))
        tail = f.drop_env if f.drop_phase == "tail" else 0.0
        # v4 (RD R3 + R4 + RA rank 20): the texture layer keeps the crown
        # breathing between blooms, and the phrase turnaround carries an
        # L→R white runner fill (echoed by the floor half a bar later) plus
        # the phrase-end unison blink. All intensity-side; the fill arming
        # respects the afterglow discipline through _fill8_sync.
        dp, dtl = self._texture(ctx, f)
        bf = self._blink_fill(now, f)

        for i, h in enumerate(front):
            pan, tilt = self._fx_pose(i, nf, *_crown(i, nf, self._invert))
            self._aim(ctx, h, pan + dp, tilt + dtl, snap=jump)
            e = max(env[i], tail)
            blip = bf or self._fill8(f, i, nf, now)
            lvl = 0.12 + 0.10 * f.energy + 0.78 * e
            if blip:
                lvl = max(lvl, 0.9)
            dim, fxw = self._fx(lvl * self._snap_fx.gate(i, nf, now), i, nf)
            h.set_dimmer(dim)
            h.set_color("white" if (blip or fxw) else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

        if not floor:
            return
        fjump = self._floor_fx.update(now)
        if fjump:
            self._floor_invert = not self._floor_invert
        for j, h in enumerate(floor):
            pan, tilt = self._fx_pose(j, nm, *_crown(j, nm, self._floor_invert),
                                      zone="floor")
            self._aim(ctx, h, pan + dp, tilt + dtl, snap=fjump)
            e = max(env[nf + j], tail)
            blip = bf or self._fill8(f, j, nm, now, zone="floor")
            lvl = 0.12 + 0.10 * f.energy + 0.78 * e
            if blip:
                lvl = max(lvl, 0.9)
            dim, fxw = self._fx(lvl * self._floor_fx.gate(j, nm, now),
                                j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_color("white" if (blip or fxw) else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)


class BuildRise(_MoverProgram):
    """The climb — and NO fast pan anywhere, because the rise IS the effect.
    Across build_intensity 0→0.5 the FAN glides shut into FOCUS (eased on the
    build itself; the governor keeps a jumpy estimate lit-legal); across
    0.5→1.0 the converged column rises in unison, tilt 0.55→0.85 with the
    swell. In the final bar of the phrase — only with a trusted grid, because
    "one bar out" is a claim the phrase clock has to be able to make — four
    clean unison blinks land on the beats, and the final HALF-bar is the one
    place outside a drop this module is allowed to strobe. White is the
    accent; the base stays on palette.

    Floor layer (doc 6): both lines converge on a point above the dancefloor
    centre — the floor runs the same FAN→FOCUS glide and tilt rise on a swell
    10% behind the front's. GEOMETRY ASSUMPTION (commented at the site): the
    two lines hang facing the dancefloor between them, so the floor's high
    tilt leans BACK toward the booth and mirrored tilt values meet overhead.
    The final-bar unison blinks and the half-bar strobe are ALL heads, in
    unison — the one moment the two lines speak at once."""
    name, label = "build_rise", "Build Rise"

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        if self._arc_takeover(ctx, f):
            return                      # the Drop Kit owns the sustain (8.3)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)
        _low, mid, _high = _bands(ctx)

        w = _ease(_clip01(f.build_intensity / 0.5))          # FAN → FOCUS
        rise = _ease(_clip01((f.build_intensity - 0.5) / 0.5))
        # v4.3 (CHOREOGRAPHY 10): the LIVENESS FLOOR. Everything above is a
        # pure function of build_intensity, and build_intensity is an EMA
        # that converges and then sits flat — which rendered as a dead stop
        # mid-build (0.0 % any-head-moving, measured). The texture drift and
        # the nod ride UNDER the glide on their own clocks, so the climb is
        # unchanged in shape and the room never stops breathing.
        dpan, dtilt_f, dtilt_m = self._build_live(ctx, f)
        committed = f.beat_reliable and f.build_intensity > 0.6
        # Ceremony (SONGBRAIN 3): the Director's countdown makes "one bar
        # out" a KNOWN fact instead of a phrase-clock guess — the unison
        # blinks trigger off bars_to_drop too, so a planned drop gets its
        # final bar even when the phrase clock and the song disagree.
        cere_bar = (f.drop_ceremony >= 1 and 0.0 <= f.bars_to_drop
                    <= float(getattr(cfg, "CEREMONY_BLINK_BARS", 1.0)))
        final_bar = (committed and f.phrase_pos > 0.875) or cere_bar
        half_bar = ((committed and f.phrase_pos > 0.9375)
                    or (cere_bar and f.bars_to_drop <= 0.5))
        # Blinks are timestamp-gated, so a missed frame costs brightness, not
        # the flash: 120 ms of white after each accent, final bar only.
        blink = final_bar and (now - self._last_accent_t) < 0.12
        # The final half-bar strobe walks through the budget gate ONCE per
        # frame (profile Hz cap + per-song metering); structural caps under.
        srate = self._strobe_grant(ctx, f, 0.45) if half_bar else 0.0

        for i, h in enumerate(front):
            fp, _ft = _fan(i, nf)
            cp, _ct = _focus(i, nf)
            pan, tilt = self._fx_pose(i, nf, fp + (cp - fp) * w,
                                      0.55 + 0.30 * rise)
            # The floor rides AFTER _fx_pose on purpose: at full ceremony
            # convergence the blend pins the pose exactly onto FOCUS, so a
            # drift folded in before it would be erased by the very frames
            # that hold longest (the same reason g_chase_deck drifts under
            # its "frozen" wall).
            self._aim(ctx, h, pan + dpan, tilt + dtilt_f)
            dim = _clip01(0.25 + 0.55 * _ease(f.build_intensity) + 0.15 * mid)
            if final_bar:
                # Clean blinks need contrast: the base drops away so the four
                # hits read as four hits, not a shimmer on a wash.
                dim = 1.0 if (blink or half_bar) else 0.35
            dim, fxw = self._fx(dim, i, nf)
            h.set_dimmer(dim)
            h.set_color("white" if (blink or half_bar or fxw) else color)
            h.set_gobo("open")
            _strobe(h, srate)
            h.set_prism(False)

        if not floor:
            return
        # The floor rides the same swell 10 % behind. GEOMETRY: both lines
        # hang facing the dancefloor between them, so the same rising tilt
        # values lean the floor line back toward the booth — two columns
        # converging on a point above the dancefloor's centre. 'Toward the
        # booth' is purely the pose's tilt choice, inside the same _tilt
        # band; pan is untouched.
        bi = _clip01(f.build_intensity * 0.9)
        wf = _ease(_clip01(bi / 0.5))
        risef = _ease(_clip01((bi - 0.5) / 0.5))
        for j, h in enumerate(floor):
            ap, _at = _fan(j, nm)
            cp, _ct = _focus(j, nm)
            pan, tilt = self._fx_pose(j, nm, ap + (cp - ap) * wf,
                                      0.55 + 0.30 * risef, zone="floor")
            self._aim(ctx, h, pan + dpan, tilt + dtilt_m)
            dim = _clip01(0.25 + 0.55 * _ease(bi) + 0.15 * mid)
            if final_bar:
                # The four unison blinks are ALL heads — no echo, no lag.
                dim = 1.0 if (blink or half_bar) else 0.35
            dim, fxw = self._fx(dim, j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_color("white" if (blink or half_bar or fxw) else color)
            h.set_gobo("open")
            _strobe(h, srate)
            h.set_prism(False)


class DropSlam(_MoverProgram):
    """The drop, on the room's ONE envelope (ShowFrame.drop_phase):

      hit    ONE snap frame to the widest FAN — white, dimmer full, prism —
             then perfectly still for the whole hit. Stillness sells it: v1
             pumped the fan width at beat rate and the slew clamp turned that
             into mush.
      burst  position stays FROZEN while an odd/even strobe chase carries all
             the speed; exactly one dark snap to CROSS at the bar turn, the
             only move the burst is allowed.
      tail   unison per-beat pulses decaying with drop_env while the tilt
             melts 0.52→0.62; prism off; palette colour back. The come-down,
             not a second drop.
      none   still selected after the envelope (a pinned override): a calm
             FAN_TIGHT that still GROOVES — a wide sway with a counter-phase
             tilt breath, lagged along the line so it travels as a wave, and
             a per-accent unison pulse on the dimmer. Calm is a look; still
             and silent is a fault report, and this branch is what an
             operator sees whenever they pin drop_slam by hand.

    In AUTO the look hands over to afterglow (center_bloom) on the first
    trusted beat of the tail, so this tail branch renders the part-beat in
    between; center_bloom floors on drop_env, so the seam decays instead of
    cutting.

    Floor layer (doc 6): the hit is the CROSSING CANOPY — the floor snaps to
    its own fan leaning back over the booth so the two lines cross overhead
    in an X over the dancefloor, all white, perfectly still. The burst's
    strobe chase goes SPATIAL: the whole front line trades with the whole
    floor line (odd/even within the front only when no floor is patched); the
    floor holds the frozen canopy through the front's CROSS snap. The tail is
    per-beat depth chases — front crest on the accent, floor crest behind —
    decaying with drop_env while both tilts melt toward 0.62, un-crossing the
    canopy. Declared deviations: the canopy uses FAN_TIGHT for the floor
    (counter-pose grammar — front wide, floor narrower — and no two heads in
    the room share a pan); the depth-chase lag is half a BEAT, not half a
    bar — a per-beat pulse echoed two full beats later lands back ON the
    beats and reads as unison, so the travel must fit inside the pulse it
    echoes."""
    name, label = "drop_slam", "Drop Slam"

    def _init_state(self) -> None:
        super()._init_state()
        self._seen_phase = None
        self._crossed = False
        self._burst_t = None
        self._burst_bar = None
        self._pose_now = "fan"
        self._floor_pulse = 0.0        # the depth-chase echo (tail)
        self._echo_i = 0               # which accent the floor last echoed
        self._soft_t0 = -1e9           # when the soft bloom began
        self._hit_var = ""             # v4.2 hit variant, latched at the hit

    # ── v4.2 hit variants (CHOREOGRAPHY 9.5) ──────────────────────────
    # The hit rotates >= 4 variants via the Director's ring (published as
    # frame.drop_hit): '' / 'wall' = H1 the white wall snap (the current
    # hit, byte-identical at ''); 'down' = H2 DOWN SLAM; 'scatter' = H3
    # SCATTER HIT; 'cross' = H4 the CROSS slam. Texture varies too — gobo
    # on/off and white vs palette accent alternate on a GRAY code of the
    # drop count, so consecutive drops change exactly ONE texture
    # dimension (the one-dimension rule, extended per drop).
    def _hit_texture(self, f: _Frame, color: str) -> tuple:
        """(color_name, gobo_name) for a VARIANT hit ('' keeps v4.1)."""
        if not self._hit_var:
            return "white", "open"
        gray = (f.drop_count ^ (f.drop_count >> 1)) & 3
        return (("white" if not (gray & 1) else color),
                ("open" if not (gray & 2) else "dots"))

    def _render_soft(self, ctx, f: _Frame, front: list, floor: list,
                     now: float) -> None:
        """SOFT DROP (SONGBRAIN 5.3, house_melodic): the drop is an ARRIVAL,
        not a slam. One bar of bloom up to the palette base while the canopy
        GLIDES shut at the lit rate (the governor makes the glide legal) —
        no white, no strobe, no prism, no snap. Restraint IS the look."""
        nf, nm = len(front), len(floor)
        color = _mover_color(f)
        bloom = _ease(_clip01((now - self._soft_t0) / (4.0 * _beat_s(f))))
        # v4.4 LIVENESS FLOOR at a third scale: the bloom SATURATES after
        # four beats and this branch renders the rest of the hit AND the
        # whole burst, so past that instant the soft drop was a still
        # picture too. Restraint is a look; a frozen head is a fault
        # report, so the floor here is the smallest one in the file —
        # sub-perceptual travel, still an order of magnitude over the meter.
        for i, h in enumerate(front):
            pan, _t = _fan(i, nf)
            pan, dtl = self._ride_live(ctx, f, i, nf, pan, scale=0.34)
            self._aim(ctx, h, pan, 0.52 + dtl)   # lit glide, never a snap
            dim, _w = self._fx(0.30 + 0.70 * bloom, i, nf)
            h.set_dimmer(dim)
            h.set_strobe(0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")
        for j, h in enumerate(floor):
            pan, _t = _fan_tight(j, nm)
            pan, dtl = self._ride_live(ctx, f, j, nm, pan, zone="floor",
                                       scale=0.34)
            self._aim(ctx, h, pan, CANOPY_TILT + dtl)  # canopy GLIDE, not snap
            dim, _w = self._fx(0.30 + 0.70 * bloom, j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_strobe(0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")

    def _render_sustain(self, ctx, f: _Frame, front: list, floor: list,
                        now: float) -> None:
        """The SUSTAIN plateau (SONGBRAIN 5.4): a dnb/dubstep drop is a
        16-32 bar SECTION — decay-to-zero reads dead. Position holds the
        burst's pose; the ENERGY carries the plateau:

          * wub_follow (dubstep_bass): frame.wub — the 40-120 Hz envelope at
            the wub rate — drives the dimmer of BOTH lines in sync with the
            laser size and the ceiling. The genre signature.
          * halftime (dnb/dubstep): spatial chains — front line trades with
            floor line on the half-tempo pulse, strobing only while the
            budget grants it, plain full/low chase when it does not.
          * anything else that reaches here: a clean plateau at the
            profile's sustain level, unison per-beat breath on top.
        """
        nf, nm = len(front), len(floor)
        color = _mover_color(f)
        ht = self._halftime()
        base = self._sustain_base(f, now)
        group = self._step_i() % 2               # halftime-aware alternation
        srate = self._strobe_grant(ctx, f, STROBE_MAX) if ht else 0.0
        spatial = bool(floor)

        for i, h in enumerate(front):
            pan, _t = (_cross(i, nf) if self._pose_now == "cross"
                       else _fan(i, nf))
            # v4.4: the LIVENESS FLOOR. The plateau's statement is still
            # "position holds the burst's pose, the energy carries the
            # section" — the sweep and pump only keep that pose breathing,
            # which is what separates a held pose from a wedged program.
            pan, dtl = self._ride_live(ctx, f, i, nf, pan)
            self._aim(ctx, h, pan, 0.52 + dtl)
            lit = ((group == 0) if spatial else ((i % 2) == group)) if ht \
                else True
            dim = base if lit else 0.45 * base
            dim, _w = self._fx(dim, i, nf)
            h.set_dimmer(dim)
            _strobe(h, srate if (ht and lit) else 0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")
        for j, h in enumerate(floor):
            pan, _t = _fan_tight(j, nm)
            pan, dtl = self._ride_live(ctx, f, j, nm, pan, zone="floor")
            self._aim(ctx, h, pan, CANOPY_TILT + dtl)
            lit = (group == 1) if ht else True
            dim = base if lit else 0.45 * base
            dim, _w = self._fx(dim, j, nm, zone="floor")
            h.set_dimmer(dim)
            _strobe(h, srate if (ht and lit) else 0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        if self._arc_takeover(ctx, f):
            return                      # the Drop Kit owns the sustain (8.3)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)
        phase = f.drop_phase
        entered = phase != self._seen_phase
        self._seen_phase = phase
        soft = bool(self._knobs.get("soft_drop", False))

        if phase == "hit":
            if entered:
                self._crossed = False
                self._burst_t = None
                self._burst_bar = None
                # v4.2 (9.5): latch the drop's hit variant at the hit —
                # '' (the frozen default) IS the v4.1 white wall, byte for
                # byte; 'cross' opens on the X so the burst's ONE dark
                # snap trades it for the fan instead.
                self._hit_var = str(getattr(f, "drop_hit", "") or "")
                self._pose_now = ("cross" if self._hit_var == "cross"
                                  else "fan")
                self._pulse_env = 1.0            # primes the tail pulses
                self._floor_pulse = 0.0
                self._echo_i = self._accent_i
                self._soft_t0 = now
            if soft:
                self._render_soft(ctx, f, front, floor, now)
                return
            hv = self._hit_var
            hcol, hgobo = self._hit_texture(f, color)
            if hv == "down":
                # H2 DOWN SLAM: snap into the down_matrix pose, every head
                # fully ON (binary, capped by the zone discipline); the
                # peel-up is the burst's business (first bar).
                #
                # v4.3 (CHOREOGRAPHY 10.3): with the APRON armed the FRONT
                # line goes DEEPER — all the way onto the booth-front
                # strip, the true down-slam. Front only: the apron is the
                # floor in front of the BOOTH, so the strip is only under
                # the booth line's throw; the middle line keeps the crowd-
                # airspace down_matrix pose it already had. The snap is
                # still a snap (a slam that glides is not a slam) and
                # finalize() re-caps dim/strobe/prism on every in-zone wire
                # frame regardless of what is authored here.
                # v4.4: the slam's first bar is spent crossing the gap
                # DARK — the strip is a second band, not a deeper corner of
                # this one, and the fixture holds the light until the beam
                # has actually arrived. The hit reads as a hard cut to the
                # floor wash, which is what a down-slam onto the apron IS.
                mid_t = 0.5 * (DOWN_TILT_LO + DOWN_TILT_HI)
                deep = _apron_prog() is not None
                for line, n_line, zone in ((front, nf, "front"),
                                           (floor, nm, "floor")):
                    for i, h in enumerate(line):
                        ap = (self._apron_pose(i, n_line)
                              if (deep and zone == "front") else None)
                        if ap is not None:
                            self._aim(ctx, h, ap[0], ap[1], snap=entered,
                                      apron=True)
                            cap = min(DOWN_DIM_CAP, APRON_DIM_CAP)
                        else:
                            self._aim(ctx, h, _fan_tight(i, n_line)[0], mid_t,
                                      snap=entered, low=True)
                            cap = DOWN_DIM_CAP
                        d, _w = self._fx(cap, i, n_line, zone=zone)
                        h.set_dimmer(min(d, cap))
                        h.set_strobe(0.0)
                        h.set_prism(False)       # no prism in the zone
                        h.set_color(hcol)
                        h.set_gobo(hgobo)
                return
            if hv == "scatter":
                # H3 SCATTER HIT: snap to blue-noise scattered aims (the
                # rank-5 table, keyed per drop), unison flash-on — then
                # the burst rides scatter_chase.
                heads = list(front) + list(floor)
                for i, h in enumerate(heads):
                    # per-HEAD steps on the golden walk (the table's k
                    # spacing guarantees >= ~0.3 arc between neighbours),
                    # re-seeded per drop so no two scatter hits repeat.
                    aim = self._pop_aim(h.name, f.drop_count + 3 * i)
                    self._aim(ctx, h, aim[0], aim[1], snap=entered)
                    h.set_dimmer(1.0)
                    h.set_strobe(0.0)
                    h.set_prism(False)           # separate beams must read
                    h.set_color(hcol)
                    h.set_gobo(hgobo)
                return
            for i, h in enumerate(front):
                # Widest fan the CALIBRATED ARC holds: _spread is ±0.5, so the
                # FAN pose's 0.85 asks for 0.075..0.925 — wider would clip the
                # outer heads onto the mechanical stops together, with `snap`
                # having just removed the clamp that would soften the slam.
                # v4.2: 'cross' snaps the X instead (H4); texture per drop.
                pan, _t = (_cross(i, nf) if hv == "cross" else _fan(i, nf))
                self._aim(ctx, h, pan, 0.52 if hv != "cross" else 0.55,
                          snap=entered)
                h.set_dimmer(1.0)
                h.set_strobe(0.0)
                h.set_prism(True, rotate=0.6)
                h.set_color(hcol)
                h.set_gobo(hgobo)
            for j, h in enumerate(floor):
                # Crossing canopy. GEOMETRY: both lines hang facing the
                # dancefloor between them, so the floor's higher tilt leans
                # its beams BACK over the booth while the front's 0.52 aims
                # deep — an X overhead. 'Toward the booth' is only the pose's
                # tilt choice inside the _tilt band; pan is untouched.
                pan, _t = _fan_tight(j, nm)
                self._aim(ctx, h, pan, CANOPY_TILT, snap=entered)
                h.set_dimmer(1.0)
                h.set_strobe(0.0)
                h.set_prism(True, rotate=0.6)
                h.set_color(hcol)
                h.set_gobo(hgobo)
            return

        if phase == "burst":
            if self._burst_t is None:
                self._burst_t = now
                self._burst_bar = f.bar_count
            if soft:
                # SOFT DROP: the burst is the rest of the bloom — no strobe
                # chase, no white, no CROSS snap. The statement is the glide.
                self._render_soft(ctx, f, front, floor, now)
                return
            hv = self._hit_var
            if hv == "scatter":
                # H3: the hit's frozen scatter aims come alive — the burst
                # IS scatter_chase at the impact tier, the strobe riding
                # the sanctioned pile-on window through the same grant.
                self.g_scatter(ctx, f, front, floor, now, color,
                               tier_want=2, walk="8th", dim=1.0,
                               srate=self._strobe_grant(ctx, f, STROBE_MAX))
                return
            if hv == "down":
                # H2: the peel-up — the down slam rises out of the crowd
                # airspace across the burst (a lit glide, ~0.24 arc/s; the
                # governor owns it), the odd/even chase carrying the speed.
                w = _ease(_clip01((now - self._burst_t)
                                  / (4.0 * _beat_s(f))))
                mid_t = 0.5 * (DOWN_TILT_LO + DOWN_TILT_HI)
                tilt_up = mid_t + (0.52 - mid_t) * w
                in_zone = tilt_up < DOWN_TILT_BAND
                grp = self._step_i() % 2
                spat = bool(floor)
                sr = 0.0 if in_zone else self._strobe_grant(ctx, f,
                                                            STROBE_MAX)
                for i, h in enumerate(front):
                    self._aim(ctx, h, _fan_tight(i, nf)[0], tilt_up,
                              low=True)
                    lit = (grp == 0) if spat else ((i % 2) == grp)
                    d = 1.0 if lit else 0.30
                    if in_zone:
                        d = min(d, DOWN_DIM_CAP)
                    h.set_dimmer(d)
                    _strobe(h, sr if lit else 0.0)
                    h.set_prism(False)
                    h.set_color("white")
                    h.set_gobo("open")
                for j, h in enumerate(floor):
                    self._aim(ctx, h, _fan_tight(j, nm)[0], tilt_up,
                              low=True)
                    lit = grp == 1
                    d = 1.0 if lit else 0.30
                    if in_zone:
                        d = min(d, DOWN_DIM_CAP)
                    h.set_dimmer(d)
                    _strobe(h, sr if lit else 0.0)
                    h.set_prism(False)
                    h.set_color("white")
                    h.set_gobo("open")
                return
            # ONE dark snap at the bar turn (2 s timer, untrusted): FAN
            # trades for CROSS — or back to FAN when the hit OPENED on the
            # X (H4), so the burst's one move stays a trade either way.
            if not self._crossed:
                turn = (f.bar_count != self._burst_bar if f.beat_reliable
                        else now - self._burst_t >= POSE_TIMER_S)
                if turn:
                    self._crossed = True
                    self._snap_fx.start(now, reveal="unison", dark_s=0.35)
            jump = self._snap_fx.update(now)
            if jump:
                self._pose_now = ("fan" if hv == "cross" else "cross")
            group = self._step_i() % 2           # halftime-aware chase clock
            spatial = bool(floor)                # front line vs floor line
            srate = self._strobe_grant(ctx, f, STROBE_MAX)
            for i, h in enumerate(front):
                pan, _t = (_cross(i, nf) if self._pose_now == "cross"
                           else _fan(i, nf))
                self._aim(ctx, h, pan, 0.52, snap=jump)
                gate = self._snap_fx.gate(i, nf, now)
                lit = (group == 0) if spatial else ((i % 2) == group)
                h.set_dimmer((1.0 if lit else 0.30) * gate)
                _strobe(h, srate if (lit and gate >= 1.0) else 0.0)
                h.set_prism(True, rotate=0.6)
                h.set_color("white")
                h.set_gobo("open")
            for j, h in enumerate(floor):
                pan, _t = _fan_tight(j, nm)
                self._aim(ctx, h, pan, CANOPY_TILT)  # canopy stays frozen
                lit = group == 1                     # the spatial alternation
                h.set_dimmer(1.0 if lit else 0.30)
                _strobe(h, srate if lit else 0.0)
                h.set_prism(True, rotate=0.6)
                h.set_color("white")
                h.set_gobo("open")
            return

        if phase == "sustain":
            # The plateau (SONGBRAIN 5.4) — between burst and tail when the
            # profile's envelope holds the section. v4: while the Director
            # publishes a KNOWN drop arc, the Drop Kit sequencer rides the
            # section instead; drop_arc == '' (or an id this build has never
            # heard of) keeps the plateau BYTE-IDENTICAL to v3 — the
            # identity gate, and the never-guess rule.
            if _arc_id(f.drop_arc):
                self._render_arc(ctx, f, front, floor, now)
            else:
                self._render_sustain(ctx, f, front, floor, now)
            return

        if phase == "tail":
            # ── v4.2 ride-out variants (CHOREOGRAPHY 9.6), cycled WITH the
            # hit variant: '' / 'wall' -> T1 the unison pulse decay (the
            # current tail, byte-identical at ''); 'cross' -> T2 the
            # walking flash-out; 'down' -> T3 down_matrix decelerating;
            # 'scatter' -> T4 scatter_chase slowed to the lazy tier.
            hv = self._hit_var or str(getattr(f, "drop_hit", "") or "")
            env = _clip01(f.drop_env)
            if hv == "scatter":
                self.g_scatter(ctx, f, front, floor, now, color,
                               tier_want=0, walk="beat",
                               dim=_clip01(0.30 + 0.55 * env))
                return
            if hv == "down":
                rate = "8th" if env > 0.5 else ("beat" if env > 0.2
                                                else "bar")
                self.g_down(ctx, f, front, floor, now, color, rate=rate,
                            dim=_clip01(0.30 + 0.55 * env))
                return
            if hv == "cross":
                # T2 — the walking flash-out: the binary walk slows
                # 8ths -> quarters -> bars as drop_env decays; the last
                # head fades ANALOG below env 0.12 (a cut to black at the
                # very end reads as a fault, not an ending).
                beat = _beat_s(f) * (2.0 if self._halftime() else 1.0)
                step_s = max(beat * (0.5 if env > 0.5 else
                                     1.0 if env > 0.25 else 4.0),
                             0.5 / BIN_GATE_HZ)
                melt2 = _clip01(1.0 - env / 0.65)
                heads = list(front) + list(floor)
                n_all = len(heads)
                if env >= 0.12:
                    self._tail_hold = int(now / step_s) % max(1, n_all)
                w_hold = self._tail_hold if self._tail_hold >= 0 else 0
                for i, h in enumerate(heads):
                    zone = "front" if i < nf else "floor"
                    n_line = nf if zone == "front" else nm
                    k = i if zone == "front" else i - nf
                    pan, _t = (_cross(k, n_line) if self._pose_now == "cross"
                               else _fan(k, n_line))
                    tl = ((0.52 + 0.10 * melt2) if zone == "front"
                          else (CANOPY_TILT - 0.10 * melt2))
                    # v4.4: T2's walk is INTENSITY — the pose underneath it
                    # is as frozen as T1's, so it takes the same floor.
                    pan, dtl = self._ride_live(ctx, f, k, n_line, pan,
                                               zone=zone, scale=0.5)
                    self._aim(ctx, h, pan, tl + dtl)
                    if env >= 0.12:
                        on = self._bin("tw%d" % i, i == w_hold, now)
                        lvl = (0.25 + 0.60 * env) if on else 0.0
                    else:                        # analog fade-out, last head
                        lvl = ((0.25 + 0.60 * env) * (env / 0.12)
                               if i == w_hold else 0.0)
                    d, _w = self._fx(_clip01(lvl), k, n_line, zone=zone)
                    h.set_dimmer(d)
                    h.set_strobe(0.0)
                    h.set_prism(False)
                    h.set_color(color)
                    h.set_gobo("open")
                return
            # T1 — the unison pulse decay. `env` is the SANITISED envelope
            # from here down (the 'cross' branch above already did this):
            # a NaN drop_env used to poison every dimmer expression below
            # and _clip01 them all to 0.0, so the whole come-down cut to
            # black instead of costing only the envelope's own term.
            tau = 0.30 * _beat_s(f)
            decay = math.exp(-_dt(ctx) / max(1e-3, tau))
            self._pulse_env *= decay
            self._floor_pulse *= decay
            if self._accent:
                self._pulse_env = 1.0
            # The depth chase: the floor crests half a beat behind the front.
            if (floor and self._echo_i != self._accent_i
                    and now - self._last_accent_t >= 0.5 * _beat_s(f)):
                self._echo_i = self._accent_i
                self._floor_pulse = 1.0
            melt = _clip01(1.0 - env / 0.65)                 # 0 → 1 over the tail
            for i, h in enumerate(front):
                pan, _t = (_cross(i, nf) if self._pose_now == "cross"
                           else _fan(i, nf))
                # v4.4 LIVENESS FLOOR at half scale: the melt is a pure
                # function of drop_env, and a stalled/saturated envelope
                # (the reactive path's normal state) froze the whole
                # come-down. A come-down is quieter than a ride, so it
                # takes a smaller floor — but a CONSTANT one.
                pan, dtl = self._ride_live(ctx, f, i, nf, pan, scale=0.5)
                self._aim(ctx, h, pan, 0.52 + 0.10 * melt + dtl)
                dim, _w = self._fx(_clip01(0.20 + 0.50 * env
                                           + 0.30 * self._pulse_env
                                           * env), i, nf)
                h.set_dimmer(dim)
                h.set_strobe(0.0)
                h.set_prism(False)
                h.set_color(color)
                h.set_gobo("open")
            for j, h in enumerate(floor):
                pan, _t = _fan_tight(j, nm)
                pan, dtl = self._ride_live(ctx, f, j, nm, pan, zone="floor",
                                           scale=0.5)
                # The canopy un-crosses: both tilts melt toward 0.62.
                self._aim(ctx, h, pan, CANOPY_TILT - 0.10 * melt + dtl)
                dim, _w = self._fx(_clip01(0.20 + 0.50 * env
                                           + 0.30 * self._floor_pulse
                                           * env), j, nm, zone="floor")
                h.set_dimmer(dim)
                h.set_strobe(0.0)
                h.set_prism(False)
                h.set_color(color)
                h.set_gobo("open")
            return

        # "none" — the drop is over but we are still SELECTED. This is the
        # branch an operator lands on whenever they pin drop_slam by hand
        # outside a drop, so it is the one they judge the look by, and the
        # v3 version of it read as a fault on the rig: tilt was a constant
        # 0.60 (zero travel), the pan sway was ±0.05 of arc on a 16 s period
        # — a tenth of an arc, slower than the eye reads as motion — and the
        # dimmer was a pure function of energy, so on a steady passage it sat
        # at one value forever. Lit, still, and silent on the beat is
        # indistinguishable from a wedged program. "The drop look does
        # nothing" was a fair description of what it actually did.
        #
        # It is still the CALM branch — no white, no strobe, no prism, the
        # drop is over — but it now obeys the house grammar rather than
        # opting out of it: position moves slow and BIG (a wide sway with a
        # counter-phase tilt breath, offset along the line so the heads
        # travel as a wave instead of a block), and INTENSITY does the fast
        # dancing (a per-accent unison pulse over the energy floor). Both
        # layers stay far inside _aim's lit ceiling: the sway peaks at
        # ~0.06 arc/s against the 0.5 the governor allows.
        pan_ph = self._phase(ctx, f, "idle", self._mbars(8.0))
        tilt_ph = self._phase(ctx, f, "idle_t", self._mbars(11.0))
        self._pulse_env *= math.exp(-_dt(ctx) / max(1e-3, 0.55 * _beat_s(f)))
        if self._accent:
            self._pulse_env = 1.0
        pulse = self._pulse_env

        for i, h in enumerate(front):
            # A quarter-cycle of lag per head-pair out from the centre turns
            # the unison sway into a travelling wave down the line.
            lag = 0.08 * _pair(i, nf)
            sway = 0.14 * _swing(pan_ph - lag)
            breath = 0.06 * _swing(tilt_ph - lag)
            pan, tilt = self._fx_pose(i, nf, _fan_tight(i, nf)[0] + sway,
                                      0.60 + breath)
            self._aim(ctx, h, pan, tilt)
            dim, _w = self._fx(0.15 + 0.30 * f.energy + 0.25 * pulse, i, nf)
            h.set_dimmer(dim)
            h.set_strobe(0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")
        for j, h in enumerate(floor):
            # The floor answers half a bar behind the front, at FLOOR_ECHO.
            lag = 0.08 * _pair(j, nm) + 0.125
            sway = 0.14 * _swing(pan_ph - lag)
            breath = 0.06 * _swing(tilt_ph - lag)
            pan, tilt = self._fx_pose(j, nm, _fan_tight(j, nm)[0] + sway,
                                      0.60 + breath, zone="floor")
            self._aim(ctx, h, pan, tilt)
            dim, _w = self._fx(FLOOR_ECHO * (0.15 + 0.30 * f.energy
                                             + 0.25 * pulse),
                               j, nm, zone="floor")
            h.set_dimmer(dim)
            h.set_strobe(0.0)
            h.set_prism(False)
            h.set_color(color)
            h.set_gobo("open")


class DropRide(DropSlam):
    """The Drop Kit voice (CHOREOGRAPHY 8.3; RD R1) — the name the Director
    casts for a drop's sustain when it wants the arc sequencer front and
    centre. Behaviour is DropSlam's in every phase (hit and burst stay the
    byte-identical IMPACT; the tail is RESOLVE); the arc engine lives on
    the shared class and engages only while frame.drop_arc is published,
    so pinning either name with no arc renders exactly the v3 look."""
    name, label = "drop_ride", "Drop Ride"


class BreakdownDrift(_MoverProgram):
    """The breakdown — emptiness is the tension. Only the centre pair is lit
    (0.3, breathing), crossfading to the outer pair every 8 bars over a slow
    4 s; every other head is DARK. The line holds SKY — tilted up into the
    haze, out of everyone's eyes — and the whole formation glides ±0.05 on a
    30 s period. Deliberately the sparsest thing in the show: whatever
    follows it should feel like an event.

    Floor layer (doc 6): the breakdown is the FLOOR'S SOLO. With a middle
    line patched, the whole gesture — centre pair breathing, the 8-bar
    crossfade to the outer pair, the 30 s glide — moves onto the floor's 4
    heads and the front goes fully dark (it keeps holding SKY, dark heads may
    glide freely, so whatever look relights it finds it placed). With no
    floor the front runs the solo itself, exactly as v2 did.

    v4.3 (CHOREOGRAPHY 10.4) — the APRON SEARCHLIGHT variant. On alternate
    entries, and only with the zone calibrated, ONE otherwise-dark head
    washes the strip of floor in front of the booth: a 30 s pan sweep along
    the apron at ≤0.4 dim, lifting back to SKY between passes. The lift is
    not decoration — MovingHead's in-zone dwell meter auto-lifts a beam that
    sits in the zone past MH_APRON_DWELL_S and only decays while the command
    is CLEAR of it, so a searchlight that never leaves would spend the whole
    breakdown parked against the zone boundary. The pass cycle is sized off
    that meter (≈3/4 dwell on the floor, twice that clear), which makes the
    slow swing up and back down part of the gesture instead of a fault."""
    name, label = "breakdown_drift", "Breakdown Drift"

    def _init_state(self) -> None:
        super()._init_state()
        self._outer = False            # which pair carries the light
        self._xf = 0.0                 # 0 = centre pair, 1 = outer pair
        self._fade_mark = None         # (bar_count, t) of the last hand-over

    def enter(self, ctx) -> None:
        # The variant ring counts ENTRIES and therefore has to survive
        # _init_state (which enter() calls): breakdowns alternate plain /
        # searchlight across the night, so consecutive breakdowns never
        # look the same. -1 -> 0 means the first breakdown of a session is
        # the plain one, exactly as before.
        ring = int(getattr(self, "_bd_entry", -1))
        super().enter(ctx)
        self._bd_entry = ring + 1

    def _search_head(self, front: list, floor: list):
        """Which FRONT head the searchlight borrows this breakdown, or None.

        Resolved ONCE per frame and honoured by the solo loops, because a
        head cannot be aimed twice: the solo's own _aim would spend the
        governor's whole per-frame budget dragging the beam back to SKY,
        and the two commands would cancel to a head that never moves."""
        if _apron_prog() is None or self._bd_entry % 2 == 0:
            return None
        nf = len(front)
        if floor:
            return nf // 2             # the front line is dark: take centre
        # No floor line: the front IS the solo, so borrow a head the solo
        # leaves dark (never the centre or outer pairs).
        cand = [k for k in range(nf)
                if _pair(k, nf) != 0 and k not in (0, nf - 1)]
        return cand[len(cand) // 2] if cand else None

    def _searchlight(self, ctx, f: _Frame, front: list, floor: list,
                     now: float, color: str, i) -> None:
        """Wash the apron with ONE head, or do nothing at all."""
        if i is None:
            return
        nf = len(front)
        h = front[i]
        dwell = max(1.0, float(getattr(cfg, "MH_APRON_DWELL_S", 3.9)))
        cyc = 3.0 * 0.75 * dwell
        x = self._phase_s(ctx, "apron_search", cyc)
        w = self._dip_env(_clip01(x / 0.4)) if x < 0.4 else 0.0
        scan = 0.5 * (1.0 + _swing(self._phase_s(ctx, "apron_sweep", 30.0)))
        zone = _apron_prog()
        lo_p, hi_p, tv = zone
        # v4.4 (two-band model): the pass is ON the strip or it is resting
        # in the show band — there is no half-way, because half-way is the
        # crowd's faces. The envelope picks the state and the fixture makes
        # the crossing dark in both directions; the level rides the same
        # envelope, so a pass fades up on the floor and is already dark
        # before the head starts back. The rest pose stays just clear of
        # the crowd-safe floor rather than all the way at SKY: where a dark
        # head waits is a question about travel, not about what the room
        # sees, and the shorter trip fits a dwell budget of a few seconds.
        on_strip = w >= APRON_DIVE_W
        if on_strip:
            self._aim(ctx, h, lo_p + (hi_p - lo_p) * scan, tv, apron=True)
        else:
            self._aim(ctx, h, _sky(i, nf)[0], TILT_FLOOR + 0.10)
        lvl = ((0.22 + 0.10 * _wave(self._phase_s(ctx, "search_b", 7.0)))
               * (w if on_strip else 0.0))
        dim, fxw = self._fx(min(APRON_DIM_CAP, lvl), i, nf)
        h.set_dimmer(dim)
        h.set_color("white" if fxw else color)
        h.set_gobo("open")
        h.set_strobe(0.0)
        h.set_prism(False)

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        if self._arc_takeover(ctx, f):
            return                      # the Drop Kit owns the sustain (8.3)
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)

        # Every 8 bars the light changes hands. The intensity crossfade is not
        # a pose change, so the untrusted-grid fallback is musical time (8
        # bars at the bpm stand-in), not the 2 s pose timer — a breakdown with
        # no kick to trust must not churn every 2 s.
        if self._fade_mark is None:
            self._fade_mark = (f.bar_count, now)
        b0, t0 = self._fade_mark
        if f.bar_count < b0:                     # Director restarted
            self._fade_mark = (f.bar_count, now)
        elif (f.bar_count - b0 >= 8 if f.beat_reliable
              else now - t0 >= 32.0 * _beat_s(f)):
            self._fade_mark = (f.bar_count, now)
            self._outer = not self._outer

        step = _dt(ctx) / 4.0                    # the 4 s crossfade
        if self._outer:
            self._xf = min(1.0, self._xf + step)
        else:
            self._xf = max(0.0, self._xf - step)

        sway = 0.05 * _swing(self._phase_s(ctx, "glide", self._msecs(30.0)))
        breath = _wave(self._phase_s(ctx, "breath", 7.0))
        # v4 (RD R8): breakdown presence — the solo line's breath amplitude
        # comes up (dim 0.20-0.40, amplitude 0.10, from ±0.084 under 0.3)
        # and the outer pair adds a ±0.15 arc cross-glide at 30 s (~0.03
        # arc/s). The emptiness survives; the room stops looking crashed.
        lvl = 0.20 + 0.20 * breath
        xg = 0.15 * _swing(self._phase_s(ctx, "bglide", self._msecs(30.0)))
        xf = _ease(self._xf)

        # v4.3 (10.4): which head (if any) the searchlight variant borrows.
        # Resolved before the solo loops so they can leave it alone.
        sl = self._search_head(front, floor)

        # Floor solo: the middle line carries the whole gesture and the front
        # goes dark (still aimed, so it is placed when something relights it).
        if floor:
            for i, h in enumerate(front):
                if i == sl:
                    continue                     # the searchlight's head
                pan, tilt = self._fx_pose(i, nf, *_sky(i, nf))
                self._aim(ctx, h, pan + sway, tilt)
                dim, _w = self._fx(0.0, i, nf)
                h.set_dimmer(dim)
                h.set_color(color)
                h.set_gobo("open")
                h.set_strobe(0.0)
                h.set_prism(False)
        line, n_line = (floor, nm) if floor else (front, nf)
        solo_zone = "floor" if floor else "front"
        for i, h in enumerate(line):
            if solo_zone == "front" and i == sl:
                continue                         # the searchlight's head
            pan, tilt = self._fx_pose(i, n_line, *_sky(i, n_line),
                                      zone=solo_zone)
            gl = xg * (-1.0 if i == 0 else 1.0 if i == n_line - 1 else 0.0)
            self._aim(ctx, h, pan + sway + gl, tilt)
            if _pair(i, n_line) == 0:            # the centre pair
                w = 1.0 - xf
            elif i == 0 or i == n_line - 1:      # the outer pair
                w = xf
            else:
                w = 0.0                          # everyone else: dark
            # The solo line is the LEAD voice here whichever zone it is, so
            # the trench's floor-strip does not apply to it (stripping the
            # only lit layer would read as failure, not tension).
            dim, fxw = self._fx(lvl * w, i, n_line)
            h.set_dimmer(dim)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        # v4.3 (10.4): the apron searchlight LAST, so it overwrites the one
        # head it borrows and nothing else about the solo changes.
        self._searchlight(ctx, f, front, floor, now, color, sl)


# ══════════════════════════════════════════════════════════════════════
# v4 STANDALONE CATALOG PROGRAMS (CHOREOGRAPHY 8.2/8.4; annex RA — the
# ring-deployment prescriptions). The 22-move catalog shipped as gesture
# blocks that only the Drop Kit could reach; these wrappers put the
# annex-prescribed steady-state moves into the Look rings as first-class
# programs. Each one WRAPS its g_* block (never a rewrite): the block
# already walks every house door — _aim's governor, _lic's license tiers,
# _fx's gasp/trench/moment overlays — so a wrapper adds only the program
# lifecycle: arc takeover, the ceremony position grammar (convergence /
# fly-out, which the blocks don't pose through _fx_pose), the scissor-hero
# WALL freeze, and the per-8-bar fill + phrase-end blink (RD R4 / RA 20).
# Tier/energy context is ring placement (annex-prescribed): lazy_ballyhoo /
# pod_work / beam_ladder are groove voices (no license needed by
# construction); ballyhoo (fast) / prism_rake / ping_pong are peak voices —
# their blocks self-license through _lic, so a groove frame degrades them
# to groove-legal rates instead of ever clipping.
# ══════════════════════════════════════════════════════════════════════
class _CatalogProgram(_MoverProgram):
    """Shared wrapper machinery for a catalog gesture run as a look-ring
    program. Subclasses set _gesture()."""
    _FILLS = True                  # RD R4 white-runner fill + RA 20 blink

    def _gesture(self, ctx, f: _Frame, front: list, floor: list,
                 now: float, color: str) -> None:
        raise NotImplementedError

    def _hold_frame(self, ctx, f: _Frame, front: list, floor: list,
                    now: float, color: str) -> None:
        """The ceremony/hero position grammar for wrapped gestures: the
        blocks author their own aims, so once a position ceremony begins
        (convergence glide, final-bar fly-out) — or the scissor hero
        freezes the supporting cast — the wrapper parks the gesture and
        renders the held FAN through _fx_pose: the same door every v2
        program walks, so the glide, the peel, the blinks and the WALL
        freeze read identically whichever program was on deck."""
        nf, nm = len(front), len(floor)
        for i, h in enumerate(front):
            pan, tilt = self._fx_pose(i, nf, *_fan(i, nf))
            self._aim(ctx, h, pan, tilt)
            d, fxw = self._fx(0.45, i, nf)
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)
        for j, h in enumerate(floor):
            pan, tilt = self._fx_pose(j, nm, *_fan_tight(j, nm), zone="floor")
            self._aim(ctx, h, pan, tilt)
            d, fxw = self._fx(FLOOR_ECHO * 0.45, j, nm, zone="floor")
            h.set_dimmer(d)
            h.set_color("white" if fxw else color)
            h.set_gobo("open")
            h.set_strobe(0.0)
            h.set_prism(False)

    def render(self, ctx) -> None:
        f = self._sync(ctx)
        if self._arc_takeover(ctx, f):
            return                      # the Drop Kit owns the sustain (8.3)
        # Ring placement IS the license context (8.4): a peak-ring voice
        # driven on a groove frame runs its groove-legal form. The frame's
        # fill-bar peak grant stays with the in-program fill GESTURES; a
        # whole cast program never rides it, so the sim's groove ceiling
        # (0.5 arc/s lit, group 8) holds for every ring member.
        if f.look not in ("peak", "impact"):
            self._tier_max = 0
        front, floor = _lines(ctx)
        nf, nm = len(front), len(floor)
        if nf == 0:                     # nothing patched — nothing to conduct
            return
        now = _now(ctx)
        color = _mover_color(f)
        if (self._converge > 0.0 or self._flyup > 0.0
                or self._m_name == "scissor_hero"
                or (self._m_apron and self._m_name == "crowd_dip")):
            # v4.3: the crowd_dip moment joins the ceremony poses on the
            # hold frame — a catalog gesture's own aims never pass through
            # _fx_pose, so without this the dip would be the one overlay
            # the ring programs slept through.
            self._hold_frame(ctx, f, front, floor, now, color)
            return
        self._gesture(ctx, f, front, floor, now, color)
        if not self._FILLS:
            return
        # RD R4 / RA rank 20: the per-8-bar white runner + phrase-end
        # unison blink, an INTENSITY overlay on top of whatever the block
        # authored — re-walked through _fx so the gasp/trench still win.
        bf = self._blink_fill(now, f)
        for i, h in enumerate(front):
            if bf or self._fill8(f, i, nf, now):
                d, _w = self._fx(0.95, i, nf)
                h.set_dimmer(d)
                h.set_color("white")
        for j, h in enumerate(floor):
            if bf or self._fill8(f, j, nm, now, zone="floor"):
                d, _w = self._fx(FLOOR_ECHO * 0.95, j, nm, zone="floor")
                h.set_dimmer(d)
                h.set_color("white")


class LazyBallyhoo(_CatalogProgram):
    """RA rank 8 — THE groove static-fix: 4 of 8 heads on 12-24 s ellipse
    loops while the rest hold a dim FAN; always breathing, never busy.
    Deep inside the lit rule — zero license, zero novelty cost. This is
    the program that replaces whole phrases of held FAN between drops."""
    name, label = "lazy_ballyhoo", "Lazy Ballyhoo"

    def _gesture(self, ctx, f, front, floor, now, color) -> None:
        self.g_ballyhoo(ctx, f, front, floor, now, color, fast=False)


class PodWork(_CatalogProgram):
    """RA rank 13 — the rig becomes four instruments trading bars (hold /
    lazy-loop / 2-beat sweep / 4-pop chase, rotating every 2 bars), the
    floor answering half a bar late. The second-biggest between-drops fix
    after lazy_ballyhoo; a groove voice by construction."""
    name, label = "pod_work", "Pod Work"

    def _gesture(self, ctx, f, front, floor, now, color) -> None:
        self.g_pods(ctx, f, front, floor, now, color)


class BeamLadder(_CatalogProgram):
    """RA rank 12 — stepped tilts forming a diagonal ladder that
    perpetually climbs, one dark-snapped rung per beat (zero slew cost;
    halftime-aware), the floor holding the counter-ladder. Builds and
    restrained grooves; its walker IS the per-beat accent, so the generic
    fill overlay stays off."""
    name, label = "beam_ladder", "Beam Ladder"
    _FILLS = False                 # the walking rung is the fill

    def _gesture(self, ctx, f, front, floor, now, color) -> None:
        self.g_ladder(ctx, f, front, floor, now, color)


class PingPong(_CatalogProgram):
    """RA rank 17 — the crossing pendulum: line halves sweep through each
    other and bounce, floor ponging half a bar late. A PEAK ring voice:
    under the peak tier it passes once per bar; on a groove frame _lic
    refuses and the block runs its 2-bar groove-legal form."""
    name, label = "ping_pong", "Ping-Pong Sweep"

    def _gesture(self, ctx, f, front, floor, now, color) -> None:
        self.g_pingpong(ctx, f, front, floor, now, color)


class Ballyhoo(_CatalogProgram):
    """RA rank 7 — the fast audience ballyhoo: every beam looping crowd
    airspace, phases scattered, periods detuned <= 15%. A spend, never a
    groove texture (the annex is explicit): it lives in the PEAK ring and
    drop blocks only. The block asks for the impact tier; a peak frame
    grants tier 1 (the 0.9 ceiling) and a drop block the full 1.15."""
    name, label = "ballyhoo", "Ballyhoo"

    def _gesture(self, ctx, f, front, floor, now, color) -> None:
        self.g_ballyhoo(ctx, f, front, floor, now, color, fast=True)


class PrismRake(_CatalogProgram):
    """RA rank 6 — 8 heads x multi-facet prism = 24+ apparent beams raking
    the room at a groove-legal rate: the cheapest 'suddenly twice the rig'
    move. A PEAK ring voice per the annex (drop sustain blocks / peak
    grooves). The prism disengages only through the next program's dark
    snap — the wrapper never kills it lit."""
    name, label = "prism_rake", "Prism Rake"

    def _gesture(self, ctx, f, front, floor, now, color) -> None:
        self.g_prism_rake(ctx, f, front, floor, now, color)


class ScatterChase(_CatalogProgram):
    """v4.2 (CHOREOGRAPHY 9.2) — THE user-requested signature: beams
    thrown in all directions. Continuous per-head ellipse travel (phases
    scattered, detune <= 15%) WHILE the binary flash walks the line.
    Ring placement is the license context: a groove frame runs the slow
    tier (0.10-0.2 arc/s travel, per-beat walk), a peak frame the 0.9
    tier on 8th notes; the drop-block form (impact license, 8th-16th
    walk) is the Drop Kit's deck row, reached through _arc_takeover.
    The flashing IS its fill — the generic overlay stays off."""
    name, label = "scatter_chase", "Scatter Chase"
    _FILLS = False                 # the walking flash is the fill

    def _gesture(self, ctx, f, front, floor, now, color) -> None:
        peak = f.look in ("peak", "impact")
        self.g_scatter(ctx, f, front, floor, now, color,
                       tier_want=1 if peak else 0,
                       walk="8th" if peak else "beat")


class GoboScatter(_CatalogProgram):
    """v1.2 DYNAMIC RANGE — the SILHOUETTE's gobo voice. `scatter_chase`'s
    continuous per-head travel and walking binary flash, with RANK 21's
    `_GOBO_RING` walked on top: open / dots / lines / break / star, stepped
    every two bars and adopted PER HEAD only on a frame that head is
    already dark (rank 21's rule — wheel travel is visible, so the wheel
    only ever turns inside a dark frame). Written for the drop policy a
    timecoded show applies at ~4 %: a SHAPED head, not a dim wash, and the
    yokes never park, which `gobo_morph` on its own would do. Nothing is
    written per channel — `set_gobo` is the only door, so MidMovingHead's
    GOBO_MAX 127 clamp still binds and a show cannot reach a banned band.
    Deliberately NOT in `PROGRAM_ORDER`: the auto look ring is unchanged."""
    name, label = "gobo_scatter", "Gobo Scatter"
    _FILLS = False                 # the walking flash is the fill

    def _gesture(self, ctx, f, front, floor, now, color) -> None:
        peak = f.look in ("peak", "impact")
        self.g_scatter(ctx, f, front, floor, now, color,
                       tier_want=1 if peak else 0,
                       walk="8th" if peak else "beat")
        seen = getattr(self, "_gobo_head", None)
        if seen is None:
            seen = self._gobo_head = {}
        if self._pose_due(ctx, f, bar_every=2):
            self._gobo_i += 1
        ring = self._GOBO_RING
        want = self._gobo_i % len(ring)
        for h in list(front) + list(floor):
            try:
                dark = int(h.ch[h.DIMMER]) <= 0
            except (AttributeError, IndexError, TypeError, ValueError):
                dark = False
            if dark:
                seen[h.name] = want
            h.set_gobo(ring[seen.get(h.name, 0) % len(ring)])


class DownMatrix(_CatalogProgram):
    """v4.2 (CHOREOGRAPHY 9.3) — heads down into the crowd airspace (the
    LOW end of the calibrated window, NOT the apron wash), FAN_TIGHT
    spread, cycling fully ON/OFF with the pattern rotating every 4 bars.
    A PEAK ring voice; the drop-block form (8th-note cycling) is the
    Drop Kit's deck row; the BREAKDOWN variant cycles per bar at dim 0.4
    whenever the frame says breakdown/deep. DOWN_ZONE_DIM_CAP binds in
    the gesture on every in-zone frame."""
    name, label = "down_matrix", "Down Matrix"
    _FILLS = False                 # the cycling is the fill

    def _gesture(self, ctx, f, front, floor, now, color) -> None:
        if f.look == "deep" or f.section == "breakdown":
            self.g_down(ctx, f, front, floor, now, color, rate="bar",
                        dim=0.4)
        else:
            self.g_down(ctx, f, front, floor, now, color, rate="beat")


# ── Registry — what the Director's look table selects by name ─────────
MOVER_PROGRAMS = {
    p.name: p for p in (
        Drift, LineWave, Crossover, PhraseFan,
        CenterBloom, BuildRise, DropSlam, DropRide, BreakdownDrift,
        LazyBallyhoo, PodWork, BeamLadder, PingPong, Ballyhoo, PrismRake,
        ScatterChase, GoboScatter, DownMatrix,
    )
}
PROGRAM_ORDER = ["drift", "line_wave", "crossover", "phrase_fan",
                 "center_bloom", "lazy_ballyhoo", "pod_work", "beam_ladder",
                 "ping_pong", "ballyhoo", "prism_rake", "scatter_chase",
                 "down_matrix",
                 "build_rise", "drop_slam", "drop_ride", "breakdown_drift"]
