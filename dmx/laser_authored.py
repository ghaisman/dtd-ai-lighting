"""
dmx.laser_authored — the `authored` laser cue: a pre-expanded per-step
schedule evaluated by song position inside the 40 Hz DMX thread.

WHY THIS EXISTS (RL-diagnosis, measured): the shipped shows author 0.17
laser events per bar, hold one laser statement for 88 s across two drops,
and 15 of their 18 authored laser gestures render NOTHING because the names
they fire have no renderer. The registry cues cannot fix that — they are
statement machines with their own internal clocks. RL-BRIEF section 4.1 is
the answer: the show writes statements, gestures and off-grid hits by hand,
the tick layer is a step sequencer expanded at LOAD time into ordinary
per-step events, and ONE cue walks the expanded list at frame precision.

THE SHAPE OF IT
---------------
    T2 (show loader)                     T1 (here)
    ----------------                     ---------
    lasers.state / .pattern / .gesture   compile_schedule() once
        |  expand at show load               |
        v                                    v
    {"steps": [...]}  --> ShowFrame.laser_schedule --> AuthoredLaserCue
                          ShowFrame.song_pos_s   -->   .render() @ 40 Hz

Each DMX frame the cue reads `frame.song_pos_s + LASER_SCHEDULE_LEAD_S`,
looks up the base state and the live excursions at that instant, and writes
them THROUGH THE EXISTING SETTERS — so the extent rule, the Y band, the
speed caps, the CH1 gate and blit()'s re-clamps all still bind exactly as
they do for the legacy cues. Nothing here can reach a byte the 15 legacy
cues could not; it can only reach MORE of them, on the beat.

Evaluating by song position (not by Director tick dispatch) is what makes a
step land at frame precision: the Director publishes at 100 Hz and the DMX
thread samples asynchronously, so a dispatched accent carries 0-25 ms of
quantization it cannot see. A schedule read against the locked position
carries the same quantization but KNOWS it, so one lead constant corrects
it — and a seek or a late lock re-asserts the whole show for free, because
position is the only state the evaluation has.

WHAT IS NEW HERE AND WHY IT IS SAFE
-----------------------------------
  * ROOM SPACE. Authors write x in room coordinates (0 = house left) and
    the engine converts for the mirrored right unit (dmx.laser.pos_room).
    The envelope's trap — `right.pos(0.20)` landing at x ~ 0.80 — is not
    the author's problem any more.
  * SYMMETRY MODES as a first-class statement variable: mirror / unison /
    opposed / crossed / canon / solo_L / solo_R.
  * PER-UNIT DARKNESS is `gate_pulse()` on one unit. There is no per-unit
    arm or dim on this fixture and none is invented (RL-BRIEF section 2.7).
  * THE BENCH GATE. Every pattern byte, colour byte and channel capability
    resolves through a DATA table (dmx/laser_bench.json + the config tags
    the bench session writes). An unverified byte is REFUSED with a named
    reason. Unlocking one after the user's bench session is a data edit,
    never a code change.
  * NO NEW SAFETY SURFACE. Emission still goes through on() / strobe() /
    gate_pulse(); the CH1 edge ceiling (gap G1) and the CH12/CH13/CH6/CH9/
    CH4 wire clamps (gap G2) live in dmx/laser.py's blit() and bind here
    like they bind on a raw poke.

THE PIN (the user's "lasers at 100 %")
--------------------------------------
CH1 is binary and `dim_lasers` is a 0.05 threshold: there is no laser
dimmer, so "100 %" is not a level, it is a GATE that must stay open. See
PIN_DOC / pin_report() for the byte-level definition and the exact list of
conditions T2 asserts.

See SCHEDULE_CONTRACT for the schema this module reads. Everything the
brief left open is written down there, so T2 can match it exactly.
"""
from __future__ import annotations

import logging
import math

from .laser import (FIXED_COLORS, GROUP_BANDS, LASER_CUES, LaserCue,
                    _BENCH_CACHE, _BENCH_FALLBACK, _BENCH_PATH,
                    _bar_index, _cfg, _clampi, _clip01, _ctx_knobs,
                    _flow_forward, _frame, _lr, _now, _spin_span,
                    angle_room, bench_table, palette_laser, pos_room,
                    preview_extent, spin_pair_max, spin_room,
                    worst_dev_size_cap)

log = logging.getLogger("laser.authored")


def _fps() -> float:
    try:
        f = float(_cfg("DMX_FPS", 40))
    except (TypeError, ValueError):
        f = 40.0
    if f != f:
        f = 40.0
    return max(1.0, min(240.0, f))


def _frame_s() -> float:
    return 1.0 / _fps()


# ══════════════════════════════════════════════════════════════════════
# LEAD — how far ahead of the song instant the schedule is read
# ══════════════════════════════════════════════════════════════════════
# RL-BRIEF Q7. The configured accent lead (LASER_BEAT_LEAD_S = 0.052) is the
# TRANSPORT of the laser path only: Art-Net -> DMX512 slot -> fixture
# response. accent_due() adds half of its own measured poll period on top,
# because a consumer polling at F Hz can only land within 1/(2F) of any
# instant. The schedule path has no accent_due: it is sampled once per DMX
# frame, so its quantization is a fixed uniform 0..1 frame of LATENESS
# whose mean is half a frame — and unlike a dispatched accent it is
# measurable, because the sample instants are the DMX frames themselves.
#
# Measured decomposition (tests/test_laser_authored.py group 9 re-measures
# the sampling term on every run; the transport terms are R1's):
#     transport, config LASER_BEAT_LEAD_S (R1)             52.0 ms
#     mean sampling lateness at DMX_FPS = 40 (1/80 s)      12.5 ms
#     DMX512 slot position of laser_l (450 x 44 us)        19.8 ms
#                              laser_r (470 x 44 us)       20.7 ms
#     R1 end-to-end measured laser path                 72 .. 78 ms
#
# 52.0 + 12.5 = 64.5 ms counts the transport constant plus our sampling.
# R1's end-to-end band already contains the slot term and the fixture
# response, so 72..78 is the honest floor for everything downstream of the
# packet; our sampling term is the only thing R1 could not see. Splitting
# the difference across the two accountings lands at 75 ms, which is also
# what RL-BRIEF section 4.4.1 names. So LASER_SCHEDULE_LEAD_S = 0.075 s,
# recorded as MEASURED-COMPOSED rather than guessed. The residual (which
# end of R1's 6 ms band this room actually is) is a bench calibration —
# film the rig against a click track — not a code change.
LASER_SCHEDULE_LEAD_S = 0.075


def schedule_lead_s() -> float:
    """Read live so a config edit (or a bench calibration) takes effect
    without a restart, clamped to a sane band."""
    try:
        v = float(_cfg("LASER_SCHEDULE_LEAD_S", LASER_SCHEDULE_LEAD_S))
    except (TypeError, ValueError):
        v = LASER_SCHEDULE_LEAD_S
    if v != v:
        v = LASER_SCHEDULE_LEAD_S
    return max(0.0, min(0.5, v))


# ══════════════════════════════════════════════════════════════════════
# STATS — what the gate / the wire logger reads back
# ══════════════════════════════════════════════════════════════════════
# ShowFrame is immutable and owned by the Director, so the counter the brief
# hangs on `frame.laser_gate_refused` lives here instead and T2 reads it off
# the module (or off the cue instance, which mirrors it). A valid show under
# a sufficient strobe budget leaves every one of these at 0.
STATS = {
    "gate_refused": 0,       # gate steps the grant or the ceiling refused
    "gate_degraded": 0,      # ... of those, how many rendered a size stab
    "edge_refused": 0,       # CH1 rises the G1 ceiling held back
    "unverified_refused": 0,  # bench-gated bytes refused
    "travel_clamped": 0,     # X sweeps clipped to the whiptest span cap
    "spin_clamped": 0,       # CH10 spins asked for above spin_pair_max()
    "excursion_frames": 0,   # live excursions x units x frames -
                             # the cheapest proof the schedule is
                             # actually being read every frame
    "frames": 0,
}
_REFUSAL_REASONS: dict = {}


def reset_stats() -> None:
    for k in STATS:
        STATS[k] = 0
    _REFUSAL_REASONS.clear()


def refusals() -> dict:
    """{reason: count} — every named bench refusal seen since the reset."""
    return dict(_REFUSAL_REASONS)


def _refuse(reason: str) -> None:
    STATS["unverified_refused"] += 1
    _REFUSAL_REASONS[reason] = _REFUSAL_REASONS.get(reason, 0) + 1


# ══════════════════════════════════════════════════════════════════════
# THE BENCH GATE — data, not code
# ══════════════════════════════════════════════════════════════════════
# The loader itself now lives in dmx/laser.py: the EXTENT RULE needs the
# per-select `extent_class` (P0-2's tall shapes), and safety code may not
# import the authoring layer that imports it. These are the SAME function
# and the SAME cache dict, re-exported so `la.bench_table()` and the
# `la._BENCH_CACHE` test hatch keep meaning what they meant.


def _tags() -> dict:
    t = _cfg("LASER_PATTERN_TAGS", None)
    return t if isinstance(t, dict) else {}


def _overrides(section: str) -> dict:
    o = _cfg("LASER_BENCH_VERIFIED", None)
    if isinstance(o, dict):
        sub = o.get(section)
        if isinstance(sub, dict):
            return sub
    return {}


def _entry_verified(section: str, name: str, ent: dict) -> bool:
    """Precedence: the json entry, then the config tag flag the bench
    session writes, then the direct LASER_BENCH_VERIFIED override."""
    ok = bool(ent.get("verified", False))
    flag = ent.get("tag_flag")
    if flag:
        tv = _tags().get(flag)
        if tv is not None:
            ok = bool(tv)
    ov = _overrides(section).get(name)
    if ov is not None:
        ok = bool(ov)
    return ok


# The four bench extent classes collapse to THREE shape families. `tall`
# was carved out of `fanlike` by P0-2 so the size rule can tell a flat beam
# fan from a closed shape that hangs below its centre at angle 0; as a
# FAMILY — "is this the same kind of look" — the two are one, which is what
# the chop gate and any same-class swap ask about.
_EXTENT_FAMILY = {"tall": "fanlike"}


def extent_family(extent_class) -> str:
    """The shape FAMILY behind a bench extent class (tall -> fanlike)."""
    c = str(extent_class or "").strip().lower()
    return _EXTENT_FAMILY.get(c, c)


def resolve_pattern(name, allow_unverified: bool = False) -> tuple:
    """(group, sel_0_1, extent_class, ok, reason). ok=False means REFUSED —
    the caller keeps the last verified pattern rather than guessing."""
    key = str(name or "").strip().lower()
    ents = bench_table().get("patterns") or {}
    ent = ents.get(key)
    if not isinstance(ent, dict):
        return ("edge", 51 / 255.0, "fanlike", False,
                "unknown pattern name %r (bench table has: %s)"
                % (name, ", ".join(sorted(ents))))
    sel_b = _clampi(ent.get("sel_byte", 51), 0, 255)
    sel_tag = ent.get("tag_sel")
    if sel_tag:
        tv = _tags().get(sel_tag)
        if tv is not None:
            try:
                sel_b = _clampi(int(round(float(tv) * 255.0)), 0, 255)
            except (TypeError, ValueError):
                pass
    grp = str(ent.get("group", "edge")).lower()
    ext = str(ent.get("extent_class", "fanlike"))
    if grp not in GROUP_BANDS or grp.startswith("anim"):
        return (grp, sel_b / 255.0, ext, False,
                "pattern %r names group %r - the anim clipart groups are "
                "contract-banned (CH4 < 192)" % (name, grp))
    ok = _entry_verified("patterns", key, ent) or bool(allow_unverified)
    return grp, sel_b / 255.0, ext, ok, str(ent.get("reason", "unverified"))


def resolve_color(name, allow_unverified: bool = False) -> tuple:
    """(ch2_byte, ok, reason)."""
    key = str(name or "").strip().lower()
    ents = bench_table().get("colors") or {}
    ent = ents.get(key)
    if not isinstance(ent, dict):
        return (FIXED_COLORS["white"], False,
                "unknown colour name %r (bench table has: %s)"
                % (name, ", ".join(sorted(ents))))
    ch2 = _clampi(ent.get("ch2", 5), 0, 255)
    vtag = ent.get("tag_value")
    if vtag:
        tv = _tags().get(vtag)
        if tv is not None:
            ch2 = _clampi(tv, 0, 255)
    ok = _entry_verified("colors", key, ent) or bool(allow_unverified)
    return ch2, ok, str(ent.get("reason", "unverified"))


def capability(name, allow_unverified: bool = False) -> tuple:
    """(ok, reason, entry) for a channel capability (yflip_cut, draw_band1,
    draw_band2, pattern_chop, x_travel, ...)."""
    key = str(name or "").strip().lower()
    ents = bench_table().get("capabilities") or {}
    ent = ents.get(key)
    if not isinstance(ent, dict):
        return False, "unknown capability %r" % (name,), {}
    ok = _entry_verified("capabilities", key, ent) or bool(allow_unverified)
    return ok, str(ent.get("reason", "unverified")), ent


def x_travel_cap() -> float:
    """Max X span per beat until laser_test 'whiptest' passes (envelope P6)."""
    _ok, _r, ent = capability("x_travel")
    try:
        v = float(ent.get("max_span_per_beat", 0.4))
    except (TypeError, ValueError):
        v = 0.4
    try:
        v = min(v, float(_cfg("LASER_X_TRAVEL_MAX_SPAN_PER_BEAT", v)))
    except (TypeError, ValueError):
        pass
    return max(0.05, min(1.0, v))


def draw_band(band: int = 1) -> tuple:
    """(lo, hi) CH16 manual-band bytes for band 1 or 2, tag-overridable."""
    name = "draw_band2" if int(band) == 2 else "draw_band1"
    _ok, _r, ent = capability(name)
    lo = _clampi(ent.get("lo", 2 if name == "draw_band1" else 64), 0, 255)
    hi = _clampi(ent.get("hi", 63 if name == "draw_band1" else 127), lo, 255)
    if name == "draw_band1":
        t = _tags()
        lo = _clampi(t.get("draw_manual_lo", lo), 0, 255)
        hi = _clampi(t.get("draw_manual_hi", hi), lo, 255)
    return lo, hi


# ══════════════════════════════════════════════════════════════════════
# THE SCHEDULE CONTRACT
# ══════════════════════════════════════════════════════════════════════
SCHEDULE_CONTRACT = """
LASER SCHEDULE v1 — the object T2 publishes on ShowFrame.laser_schedule.

  {
    "version": 1,
    "song_id": "inzo_overthinker",     # optional, for logging only
    "beat_s": 0.6667,                  # OR "bpm": 90.0 - required only if
                                       #   any step measures time in beats
    "lead_s": 0.075,                   # optional override of the config lead
    "allow_unverified": false,         # RL-BRIEF 4.4.6; ERROR on a gate run
    "palette": {"c1": "red", "c2": "pink"},   # flat colour aliases, OR
    "palettes": {"bloodmoon": {"c1": "red", "c2": "pink"}},  # named, and a
                                       #   state picks one with "palette"
    "steps": [ ... ]                   # ANY order; compile sorts by t_s
  }

`ShowFrame.laser_schedule` may equally carry the SHOW LOADER's own schedule
object instead of this dict — anything exposing `.events` / `.states` /
`.palettes` / `.lead_s` is translated by adapt_producer() at compile time.
That seam is the T1/T2 contract; both shapes render identically.

Every step: {"t_s": float, "kind": ..., "unit": "both"|"L"|"R",
             "source": "<authoring label, for the wire logger>"}
`unit` defaults to "both". "alt" is accepted and resolved deterministically
by step index parity (even -> L, odd -> R) so a canon lane may ship
un-expanded.

--- kind "state" -----------------------------------------------------------
A PATCH of the base state, sticky until the next state step touches the same
key. Only the keys present are written.
  {"t_s": 69.335, "kind": "state", "unit": "both", "params": {
     "lit": true,                # false = that unit dark (gate, not a dim)
     "pattern": "fan",           # bench-table name
     "color": "c1",              # bench-table name or a palette alias
     "flow": 0.0,                # 0..1 -> CH3 FORWARD band only
     "size": 0.90,               # 0..1 -> CH8, extent-capped
     "x": 0.25, "y": 0.65,       # ROOM space (0 = house left; y 0 = band floor)
     "angle": 0.0,               # 0..1 across CH10's 0-127 angle band, ROOM
     "spin": 0.0, "spin_ccw": false,   # >0 replaces angle with CH10 spin
     "yflip": 0,                 # 0 or 1 (CH12 0 <-> 127)
     "wave": 0.0, "draw": 0.0,   # 0..1; draw maps into the CH16 manual band
     "draw_band": 1,             # 1 = CH16 2-63, 2 = CH16 64-127
     "symmetry": "mirror",       # mirror|unison|opposed|crossed|canon|solo_L|solo_R
     "canon_offset": "1/8"       # 1/8|1/4|1/2 or a float in beats
  }}

SYMMETRY IS A DERIVATION OF THE RIGHT UNIT FROM THE LEFT, and it applies
ONLY to state/excursions written with unit "both":
    mirror   L = x,               R = 1 - x        (one object, twice as wide)
    unison   L = x,               R = x            (two sources, same aim)
    opposed  positions as mirror; spin counter-rotates
    crossed  L = max(x, 1-x),     R = min(x, 1-x)  (each aims PAST centre)
    canon    as mirror; R's EXCURSIONS are replayed canon_offset beats late
    solo_L   R dark (gate).       solo_R  L dark.
A step addressed to "L" or "R" writes that unit's ROOM value verbatim and
the symmetry mode does not touch that key on that unit again until a "both"
step re-takes it. Y is never mirrored — the fixture does not mirror it and a
flyover is correctly in unison already.

--- kind "excursion" -------------------------------------------------------
A timed deviation on ONE dimension that returns to the base state.
  {"t_s": 69.502, "kind": "excursion", "unit": "both",
   "dim": "size", "shape": "env", "value": 0.60, "env": [0, 2, 6]}

  dim      shapes                      notes
  -------  --------------------------  --------------------------------------
  size     step | env | sweep          T1 stab / T2 wub follow. env is
                                       [attack, hold, release] IN FRAMES.
  gate     pulse | burst               T3. pulse = a dark window of `ms`;
                                       burst = strobe at `hz` for `ms`. BOTH
                                       walk _strobe_grant; a refused grant
                                       degrades to a size stab and is counted.
  color    step                        T4 colour stab / split flip.
  x, y     step | sweep | roundtrip    T5 jump-cut / G1 wipe / G2 flyover.
                                       X sweeps are clamped to the whiptest
                                       span cap (0.4 span per beat).
  angle    sweep | step                G10, the only phase-lockable rotation.
                                       "size_for_worst_dev": true pre-caps
                                       CH8 for the worst dev in the move so
                                       the fan does not pump (envelope P8).
  spin     step                        continuous rotation (texture only).
  yflip    step                        T6, bench-gated on yflip_cut.
  draw     sweep | step                G9 write-on, bench-gated.
  pattern  step                        T7 chop. REFUSED unless both the
                                       from- and to-select are verified AND
                                       in the same extent class.
  flow     step | sweep                CH3 forward band.
  wave     step | sweep                CH15 gears (texture; free-running,
                                       so it ramps, it never lands).
  freeze   step                        every excursion suppressed for the
                                       window; the statement holds (the
                                       vocal-break freeze).

  Duration: "dur_s", or "frames" (x 1/DMX_FPS), or "beats" (x beat_s), or —
  for size/env — the env frames themselves. Anything under 2 frames is
  raised to 2 frames (RL-BRIEF L13) and reported by validate_schedule().

--- kind "gesture" ---------------------------------------------------------
A one-shot macro EXPANDED IN CODE at compile time (expand_gesture), so the
40 Hz loop only ever walks states and excursions and the expansion is a
single definition both the engine and tools/expand_show.py can call.
  {"t_s": 90.668, "kind": "gesture", "gesture": "white_hit",
   "params": {"frames": 4, "crossed": true}}
Kinds: wipe_through, flyover, stairs, strobe_burst, black_stab, color_snap,
white_hit, cross, uncross, write_on, angle_sweep, solo, canon, freeze,
rehit.  See GESTURE_KINDS for each one's parameters.
"""

_STATE_KEYS = ("lit", "pattern", "color", "flow", "size", "x", "y", "angle",
               "spin", "spin_ccw", "yflip", "wave", "draw", "draw_band",
               "palette", "hero")
_PAIR_KEYS = ("symmetry", "canon_offset")
_SYMMETRIES = ("mirror", "unison", "opposed", "crossed", "canon",
               "solo_l", "solo_r")
_DIMS = ("size", "gate", "color", "x", "y", "angle", "spin", "yflip",
         "draw", "pattern", "flow", "wave", "freeze", "lit", "symmetry",
         "canon")
# Lane names the show loader may use that mean an existing dimension
# here. size_follow (T2) is the wub follower: it arrives already
# discretised into per-extremum size steps, which IS the size lane.
_DIM_ALIAS = {"size_follow": "size", "sym": "symmetry"}
_SHAPES = ("step", "env", "sweep", "roundtrip", "pulse", "burst")

BASE_STATE = {
    "lit": False, "pattern": "fan", "color": "white", "flow": 0.0,
    "size": 0.45, "x": 0.5, "y": 0.65, "angle": 0.0, "spin": 0.0,
    "spin_ccw": False, "yflip": 0.0, "wave": 0.0, "draw": 0.0,
    "draw_band": 1, "palette": "", "hero": False,
}
_CANON_OFFSETS = {"1/8": 0.5, "1/4": 1.0, "1/2": 2.0, "1": 1.0}


def _f(d, key, default=0.0) -> float:
    try:
        v = float(d.get(key, default))
    except (TypeError, ValueError):
        return float(default)
    return float(default) if v != v else v


def _canon_beats(v) -> float:
    if isinstance(v, str):
        return _CANON_OFFSETS.get(v.strip(), 0.5)
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0.5
    return 0.0 if f != f else max(0.0, min(4.0, f))


# ══════════════════════════════════════════════════════════════════════
# GESTURES — one definition, shared by the engine and the expander
# ══════════════════════════════════════════════════════════════════════
def _dur_of(params: dict, beat_s: float, default_s: float) -> float:
    if "dur_s" in params:
        return max(0.0, _f(params, "dur_s", default_s))
    if "frames" in params:
        return max(0.0, _f(params, "frames", 0.0)) * _frame_s()
    if "beats" in params:
        return max(0.0, _f(params, "beats", 0.0)) * beat_s
    if "bars" in params:
        return max(0.0, _f(params, "bars", 0.0)) * 4.0 * beat_s
    return default_s


def expand_gesture(t_s: float, kind: str, params: dict, unit: str,
                   beat_s: float, source: str = "") -> list:
    """One gesture -> the ordinary state/excursion steps that render it.

    THE point of the diagnosis's root cause #3 ("15 of 18 authored laser
    gestures render nothing") is that a name must BE its expansion. Every
    kind below produces at least one step that moves at least one byte, and
    tests/test_laser_authored.py proves it on a real ZQ03251Laser."""
    k = str(kind or "").strip().lower()
    p = params if isinstance(params, dict) else {}
    u = str(unit or "both")
    src = source or ("gesture:" + k)
    out: list = []

    def ex(dim, **kw):
        st = {"t_s": t_s, "kind": "excursion", "unit": u, "dim": dim,
              "source": src}
        st.update(kw)
        out.append(st)

    def state(**kw):
        out.append({"t_s": kw.pop("at", t_s), "kind": "state", "unit": u,
                    "source": src, "params": kw})

    if k == "wipe_through":
        beats = max(0.25, _f(p, "beats", 1.0))
        span = _f(p, "span", 0.4)
        ex("x", shape="sweep", rel=span, dur_s=beats * beat_s,
           beats=beats)
    elif k == "flyover":
        beats = max(0.5, _f(p, "beats", 2.0))
        ex("y", shape="roundtrip", value=_f(p, "to", 0.95),
           dur_s=beats * beat_s)
    elif k == "stairs":
        beats = max(1.0, _f(p, "beats", 4.0))
        n = max(2, int(_f(p, "steps", 8.0)))
        lo, hi = _f(p, "lo", 0.2), _f(p, "hi", 0.8)
        step = (beats * beat_s) / float(n)
        for i in range(n):
            out.append({"t_s": t_s + i * step, "kind": "excursion",
                        "unit": u, "dim": "x", "shape": "step",
                        "value": lo + (hi - lo) * (i / float(n - 1)),
                        "dur_s": step, "source": src})
    elif k == "strobe_burst":
        ms = max(50.0, _f(p, "ms", 250.0))
        ex("gate", shape="burst", hz=_f(p, "hz", 6.0), ms=ms,
           dur_s=ms / 1000.0)
    elif k == "black_stab":
        fr = max(2.0, _f(p, "frames", 3.0))
        ms = _f(p, "ms", fr * _frame_s() * 1000.0)
        ex("gate", shape="pulse", ms=ms, dur_s=ms / 1000.0)
    elif k == "color_snap":
        state(color=p.get("color", "c1"))
    elif k == "white_hit":
        fr = max(2.0, _f(p, "frames", 4.0))
        dur = fr * _frame_s()
        if bool(p.get("crossed", True)):
            state(symmetry="crossed", x=_f(p, "x", 0.75))
        ex("color", shape="step", value="white", dur_s=dur)
        ex("size", shape="step", value=_f(p, "size", 1.0), dur_s=dur)
    elif k == "cross":
        state(symmetry="crossed", x=_f(p, "x", 0.75))
    elif k == "uncross":
        # The un-cross has to leave CROSSED at t0, not at the end: crossed
        # derives L = max(x, 1-x), which is always the far side, so a sweep
        # under it drives the pair further apart instead of opening it. In
        # MIRROR the same sweep reads exactly as the brief's un-cross —
        # L 0.75 -> 0.35 while R 0.25 -> 0.65.
        beats = max(0.25, _f(p, "beats", 1.0))
        span = abs(_f(p, "span", 0.4))
        x0 = _f(p, "from_x", 0.75)
        state(symmetry=p.get("to", "mirror"), x=x0)
        ex("x", shape="sweep", rel=-span, dur_s=beats * beat_s, beats=beats)
        out.append({"t_s": t_s + beats * beat_s, "kind": "state", "unit": u,
                    "source": src, "params": {"x": _clip01(x0 - span)}})
    elif k == "write_on":
        beats = max(0.5, _f(p, "beats", 2.0))
        ex("draw", shape="sweep", value=1.0, dur_s=beats * beat_s,
           band=int(_f(p, "band", 1.0)))
    elif k == "angle_sweep":
        dur = _dur_of(p, beat_s, 4.0 * beat_s)
        ex("angle", shape="sweep", value=_f(p, "to", 0.5), dur_s=dur,
           size_for_worst_dev=bool(p.get("size_for_worst_dev", True)))
    elif k == "solo":
        # G11. Darkness on ONE unit for a beat or more is a STATEMENT, not a
        # chop: gate_pulse is the rate-limited 2-frame..500 ms primitive and
        # would silently truncate a 667 ms solo at 90 BPM. A `lit` state pair
        # holds every other channel exactly the same way, for any length, and
        # still leaves the G1 edge ceiling binding on the two CH1 edges it
        # makes. Short solo ACCENTS are authored as a per-unit black_stab.
        beats = max(0.25, _f(p, "beats", 1.0))
        lead = str(p.get("unit", "L")).strip().upper()
        dark = "R" if lead.endswith("L") else "L"
        dur = beats * beat_s
        if dur * 1000.0 <= float(_cfg("LASER_GATE_PULSE_MAX_MS", 500.0)):
            out.append({"t_s": t_s, "kind": "excursion", "unit": dark,
                        "dim": "gate", "shape": "pulse",
                        "ms": dur * 1000.0, "dur_s": dur, "source": src})
        else:
            out.append({"t_s": t_s, "kind": "state", "unit": dark,
                        "source": src, "params": {"lit": False}})
            out.append({"t_s": t_s + dur, "kind": "state", "unit": dark,
                        "source": src, "params": {"lit": True}})
    elif k == "canon":
        bars = max(1.0, _f(p, "bars", 4.0))
        state(symmetry="canon", canon_offset=p.get("offset", "1/8"))
        out.append({"t_s": t_s + bars * 4.0 * beat_s, "kind": "state",
                    "unit": u, "source": src,
                    "params": {"symmetry": p.get("to", "mirror")}})
    elif k == "freeze":
        beats = max(0.5, _f(p, "beats", 4.0))
        ex("freeze", shape="step", value=1.0, dur_s=beats * beat_s)
    elif k == "rehit":
        state(size=_f(p, "size", 0.7), color=p.get("color", "c1"),
              symmetry=p.get("symmetry", "mirror"), lit=True)
    else:
        raise ValueError("unknown laser gesture kind %r" % (kind,))
    return out


GESTURE_KINDS = {
    "wipe_through": "{beats=1, span=0.4} G1 — CH13 sweep; mirror sends L and "
                    "R toward and THROUGH each other, crossing at centre.",
    "flyover": "{beats=2, to=0.95} G2 — CH14 round trip (unison; Y is not "
               "mirrored).",
    "stairs": "{beats=4, steps=8, lo=0.2, hi=0.8} G3 — the honest per-beam "
              "chase substitute.",
    "strobe_burst": "{hz=6, ms=250} G4 — CH1 gate burst through _strobe_grant.",
    "black_stab": "{frames=3} G5 — a gate_pulse dark window.",
    "color_snap": "{color='c1'} G6 — CH2 jump, persists (a state patch).",
    "white_hit": "{frames=4, crossed=true, size=1.0} G7 — the impact.",
    "cross": "{} G8a — symmetry -> crossed (each head aims past centre).",
    "uncross": "{beats=1, span=0.4, x=0.25, to='mirror'} G8b.",
    "write_on": "{beats=2, band=1} G9 — CH16 manual-band reveal.",
    "angle_sweep": "{to=0.5, bars=1, size_for_worst_dev=true} G10.",
    "solo": "{unit='L', beats=1} G11 — the OTHER unit takes a gate pulse.",
    "canon": "{offset='1/8', bars=4, to='mirror'} G12.",
    "freeze": "{beats=4} — hold the statement, suppress every excursion.",
    "rehit": "{size=0.7, color='c1'} — the internal re-entry statement.",
}


# ══════════════════════════════════════════════════════════════════════
# COMPILATION
# ══════════════════════════════════════════════════════════════════════
class _Excursion:
    """One live deviation, pre-resolved so the 40 Hz loop does no parsing."""
    __slots__ = ("t0", "t1", "dim", "shape", "unit", "value", "rel", "env",
                 "hz", "ms", "src", "extra", "idx")

    def __init__(self, t0, t1, dim, shape, unit, value, rel, env, hz, ms,
                 src, extra, idx):
        self.t0, self.t1 = t0, t1
        self.dim, self.shape, self.unit = dim, shape, unit
        self.value, self.rel, self.env = value, rel, env
        self.hz, self.ms = hz, ms
        self.src, self.extra, self.idx = src, extra, idx

    def __repr__(self):
        return "<exc %s/%s %s %.3f..%.3f>" % (self.dim, self.shape,
                                              self.unit, self.t0, self.t1)


class LaserSchedule:
    """A compiled, immutable schedule: state snapshots + excursion lists.

    Compiled ONCE (at show load, or on the first frame that sees a new
    dict). The per-frame cost is two bisects and a short backward scan, so
    a 1000-step show costs the DMX thread nothing measurable."""

    def __init__(self, obj: dict):
        obj = obj if isinstance(obj, dict) else {}
        self.raw = obj
        self.song_id = str(obj.get("song_id", "") or "")
        self.allow_unverified = bool(obj.get("allow_unverified", False))
        # Two colour-alias forms, both from RL-BRIEF 4.2: a FLAT map
        # ({"c1": "red"}) for a single-palette show, and the header
        # `laser_palettes` form ({"bloodmoon": {"c1": "red", ...}})
        # selected per state by the `palette` field.
        self.palette = dict(obj.get("palette") or {})
        self.palettes = {str(k): dict(v) for k, v in
                         (obj.get("palettes") or {}).items()
                         if isinstance(v, dict)}
        try:
            bpm = float(obj.get("bpm", 0.0) or 0.0)
        except (TypeError, ValueError):
            bpm = 0.0
        self.beat_s = _f(obj, "beat_s", (60.0 / bpm) if bpm > 0 else 0.5)
        if self.beat_s <= 0.0:
            self.beat_s = 0.5
        self.lead_s = (_f(obj, "lead_s", -1.0) if "lead_s" in obj else -1.0)
        self.errors: list = []
        self.warnings: list = []
        self._compile(obj.get("steps") or [])

    # ── build ────────────────────────────────────────────────────────
    def _compile(self, steps) -> None:
        beat = self.beat_s
        flat: list = []
        for i, raw in enumerate(steps or []):
            if not isinstance(raw, dict):
                self.errors.append("step %d is not an object" % i)
                continue
            kind = str(raw.get("kind", "excursion")).strip().lower()
            unit = self._unit(raw, i)
            if kind == "gesture":
                try:
                    gname = raw.get("gesture", raw.get("name", ""))
                    flat.extend(expand_gesture(
                        _f(raw, "t_s", 0.0), gname, raw.get("params") or {},
                        unit, beat,
                        str(raw.get("source", "")) or "gesture:%s" % gname))
                except ValueError as e:
                    self.errors.append("step %d: %s" % (i, e))
            else:
                r = dict(raw)
                r["unit"] = unit
                flat.append(r)
        flat.sort(key=lambda s: (_f(s, "t_s", 0.0),
                                 0 if str(s.get("kind", "")) == "state" else 1))

        self.state_t: list = []
        self.state_snap: list = []
        self.exc: dict = {"L": [], "R": []}
        self.max_dur = 0.0
        # "B" is the PAIR-authored view: only a unit:"both" step writes it.
        # Without it an L-only state step would leak into R through the
        # symmetry derivation, and "left beam at x=0.3" would move the right
        # beam too — the exact confusion room space exists to remove.
        cur = {"B": dict(BASE_STATE), "L": dict(BASE_STATE),
               "R": dict(BASE_STATE), "explL": set(), "explR": set(),
               "sym": "mirror", "canon": 0.5}
        n_exc = 0
        for i, st in enumerate(flat):
            kind = str(st.get("kind", "excursion")).strip().lower()
            t = _f(st, "t_s", 0.0)
            unit = str(st.get("unit", "both"))
            if kind == "state":
                cur = self._apply_state(cur, st, i)
                self.state_t.append(t)
                self.state_snap.append(self._snap(cur))
            elif kind == "excursion":
                e = self._make_exc(st, i, beat)
                if e is None:
                    continue
                n_exc += 1
                self.max_dur = max(self.max_dur, e.t1 - e.t0)
                if unit in ("L", "R"):
                    self.exc[unit].append(e)
                else:
                    self.exc["L"].append(e)
                    self.exc["R"].append(e)
            else:
                self.errors.append("step %d: unknown kind %r" % (i, kind))
        for side in ("L", "R"):
            self.exc[side].sort(key=lambda e: e.t0)
        self.n_states = len(self.state_t)
        self.n_excursions = n_exc
        ends = list(self.state_t[-1:])
        ends.extend(e.t1 for e in self.exc["L"])
        ends.extend(e.t1 for e in self.exc["R"])
        self.t_end = max(ends) if ends else 0.0

    def _unit(self, raw: dict, idx: int) -> str:
        u = str(raw.get("unit", "both")).strip()
        low = u.lower()
        if low in ("both", "pair", ""):
            return "both"
        if low in ("l", "left"):
            return "L"
        if low in ("r", "right"):
            return "R"
        if low == "alt":
            # Deterministic, never random: even step -> L, odd -> R.
            return "L" if (idx % 2 == 0) else "R"
        self.errors.append("step %d: bad unit %r" % (idx, u))
        return "both"

    def _apply_state(self, cur: dict, st: dict, idx: int) -> dict:
        p = st.get("params")
        if not isinstance(p, dict):
            self.errors.append("state step %d has no params object" % idx)
            return cur
        unit = str(st.get("unit", "both"))
        nxt = {"B": dict(cur["B"]), "L": dict(cur["L"]),
               "R": dict(cur["R"]), "explL": set(cur["explL"]),
               "explR": set(cur["explR"]), "sym": cur["sym"],
               "canon": cur["canon"]}
        for k, v in p.items():
            if k == "symmetry":
                s = str(v).strip().lower()
                if s not in _SYMMETRIES:
                    self.errors.append("state step %d: bad symmetry %r"
                                       % (idx, v))
                    continue
                nxt["sym"] = s
                continue
            if k == "canon_offset":
                nxt["canon"] = _canon_beats(v)
                continue
            if k not in _STATE_KEYS:
                self.errors.append("state step %d: unknown field %r"
                                   % (idx, k))
                continue
            if k == "spin" and isinstance(v, dict):
                # RL-BRIEF 4.3 writes continuous rotation as
                # {"v": 0.12, "ccw": false}; we carry it as two scalars
                # so one dimension is one number everywhere else.
                ccw = self._coerce("spin_ccw", v.get("ccw", False))
                if unit == "both":
                    nxt["B"]["spin_ccw"] = ccw
                    nxt["L"]["spin_ccw"] = ccw
                    nxt["R"]["spin_ccw"] = ccw
                    nxt["explL"].discard("spin_ccw")
                    nxt["explR"].discard("spin_ccw")
                else:
                    nxt[unit]["spin_ccw"] = ccw
                    nxt["expl" + unit].add("spin_ccw")
                v = v.get("v", 0.0)
            val = self._coerce(k, v)
            if unit == "both":
                nxt["B"][k] = val
                nxt["L"][k] = val
                nxt["R"][k] = val
                nxt["explL"].discard(k)
                nxt["explR"].discard(k)
            else:
                nxt[unit][k] = val
                nxt["expl" + unit].add(k)
        return nxt

    def _coerce(self, key: str, v):
        if key in ("lit", "spin_ccw", "hero"):
            return bool(v)
        if key in ("pattern", "color", "palette"):
            return str(v)
        if key == "draw_band":
            try:
                return 2 if int(v) == 2 else 1
            except (TypeError, ValueError):
                return 1
        try:
            f = float(v)
        except (TypeError, ValueError):
            return BASE_STATE.get(key, 0.0)
        if f != f:
            return BASE_STATE.get(key, 0.0)
        return _clip01(f)

    def _snap(self, cur: dict) -> tuple:
        return (dict(cur["B"]), dict(cur["L"]), dict(cur["R"]),
                frozenset(cur["explL"]), frozenset(cur["explR"]),
                cur["sym"], cur["canon"])

    def _make_exc(self, st: dict, idx: int, beat: float):
        dim = str(st.get("dim", "")).strip().lower()
        dim = _DIM_ALIAS.get(dim, dim)
        if dim not in _DIMS:
            self.errors.append("excursion %d: unknown dim %r" % (idx, dim))
            return None
        shape = str(st.get("shape", "")).strip().lower()
        if not shape:
            shape = ("pulse" if dim == "gate" else
                     "env" if (dim == "size" and "env" in st) else "step")
        if shape not in _SHAPES:
            self.errors.append("excursion %d: unknown shape %r" % (idx, shape))
            return None
        t0 = _f(st, "t_s", 0.0)
        env = st.get("env")
        env_t = None
        if isinstance(env, (list, tuple)) and len(env) >= 3:
            try:
                env_t = [max(0.0, float(x)) * _frame_s() for x in env[:3]]
            except (TypeError, ValueError):
                env_t = None
        if dim == "gate":
            ms = _f(st, "ms", 75.0)
            dur = _dur_of(st, beat, ms / 1000.0)
        elif env_t is not None:
            dur = sum(env_t)
            ms = 0.0
        else:
            dur = _dur_of(st, beat, 2.0 * _frame_s())
            ms = 0.0
        floor = 2.0 * _frame_s()
        if dur < floor - 1e-9:
            self.warnings.append(
                "excursion %d (%s) is %.0f ms - raised to the 2-frame floor"
                % (idx, dim, dur * 1000.0))
            dur = floor
        extra = {k: st[k] for k in
                 ("size_for_worst_dev", "band", "to_pattern", "beats",
                  "quantize", "base") if k in st}
        return _Excursion(t0, t0 + dur, dim, shape,
                          str(st.get("unit", "both")), st.get("value"),
                          _f(st, "rel", 0.0) if "rel" in st else None,
                          env_t, _f(st, "hz", 6.0), ms,
                          str(st.get("source", "")), extra, idx)

    # ── lookup ───────────────────────────────────────────────────────
    def state_at(self, pos: float) -> tuple:
        """The materialised base state at `pos` — O(log n), seek-free."""
        ts = self.state_t
        blank = (dict(BASE_STATE), dict(BASE_STATE), dict(BASE_STATE),
                 frozenset(), frozenset(), "mirror", 0.5)
        if not ts:
            return blank
        lo, hi = 0, len(ts)
        while lo < hi:
            mid = (lo + hi) // 2
            if ts[mid] <= pos:
                lo = mid + 1
            else:
                hi = mid
        return blank if lo == 0 else self.state_snap[lo - 1]

    def active(self, side: str, pos: float) -> list:
        """Every excursion live at `pos` on `side`, oldest first."""
        lst = self.exc.get(side) or ()
        if not lst:
            return []
        lo, hi = 0, len(lst)
        while lo < hi:
            mid = (lo + hi) // 2
            if lst[mid].t0 <= pos:
                lo = mid + 1
            else:
                hi = mid
        out = []
        floor = pos - self.max_dur - 1e-6
        i = lo - 1
        while i >= 0 and lst[i].t0 >= floor:
            e = lst[i]
            if e.t0 <= pos < e.t1:
                out.append(e)
            i -= 1
        out.reverse()
        return out


_COMPILED: dict = {}


def adapt_producer(obj) -> dict:
    """A show-loader LaserSchedule -> the step list this module compiles.

    THE INTEROP SEAM. The loader (show/timecode.py) expands the show and
    publishes its own immutable schedule object; this module renders it.
    Both shapes come from RL-BRIEF §4.4.1 and they agree on everything that
    matters — instants in library seconds, ROOM-space values, per-unit
    addressing, a lead the schedule carries — so the translation is
    mechanical:

        producer                      here
        --------                      ----
        .states  (t_s, unit, params)  kind "state"
        .events  ExpandedEvent        kind "excursion"
          .dim/.value/.unit/.dur_s      dim/value/unit/dur_s
          .env (attack, hold, release)  shape "env"
          .hz  (gate lanes)             shape "burst"
          .control  (canon, freeze)     a marker, drawn by nobody
        .palettes {name: {c1: ...}}   palettes
        .lead_s                       lead_s

    Read duck-typed, never by import: dmx/ must not depend on show/ (the
    fixture layer is the one thing that has to build on a bench machine
    with no Director)."""
    steps = []
    for row in tuple(getattr(obj, "states", ()) or ()):
        try:
            t0, unit, params = float(row[0]), row[1], row[2]
        except (TypeError, ValueError, IndexError):
            continue
        if isinstance(params, dict):
            steps.append({"t_s": t0, "kind": "state",
                          "unit": str(unit or "both"),
                          "params": dict(params), "source": "state"})
    for e in tuple(getattr(obj, "events", ()) or ()):
        if str(getattr(e, "track", "lasers")) != "lasers":
            continue
        dim = str(getattr(e, "dim", "") or "")
        if dim in ("", "state"):
            continue
        try:
            t_s = float(getattr(e, "t_s", 0.0) or 0.0)
            dur = float(getattr(e, "dur_s", 0.0) or 0.0)
            hz = float(getattr(e, "hz", 0.0) or 0.0)
        except (TypeError, ValueError):
            continue
        env = tuple(getattr(e, "env", ()) or ())
        st = {"t_s": t_s, "kind": "excursion", "dim": dim,
              "unit": str(getattr(e, "unit", "both") or "both"),
              "value": getattr(e, "value", None), "dur_s": dur,
              "source": str(getattr(e, "label", "") or "")}
        if dim == "gate":
            burst = hz > 0.0 or str(st["value"]).strip().lower() == "burst"
            st["shape"] = "burst" if burst else "pulse"
            st["hz"] = hz or 6.0
            st["ms"] = dur * 1000.0
            st["value"] = None
        elif env:
            st["shape"] = "env"
            st["env"] = list(env)
        else:
            st["shape"] = "step"
        steps.append(st)
    # `beat_s` is load-bearing and was missing: the producer resolves every
    # instant to absolute seconds EXCEPT `canon_offset` ("1/8"), which stays
    # in the statement's params and is multiplied by beat_s HERE. Left at the
    # 0.5 s default a canon on a 90 BPM show offsets the right unit by 500 ms
    # instead of 83 ms - a whole 16th late, on the one primitive whose entire
    # point is the delay. `allow_unverified` travels with it so the renderer
    # refuses exactly the bytes the validator refused (T2 report section 4).
    return {"version": 1, "song_id": str(getattr(obj, "song", "") or ""),
            "lead_s": float(getattr(obj, "lead_s", -1.0) or -1.0),
            "beat_s": float(getattr(obj, "beat_s", 0.0) or 0.0),
            "bpm": float(getattr(obj, "bpm", 0.0) or 0.0),
            "allow_unverified": bool(getattr(obj, "allow_unverified", False)),
            "palettes": dict(getattr(obj, "palettes", {}) or {}),
            "steps": steps}


def compile_schedule(obj) -> LaserSchedule:
    """Compile (and memoise by object identity) a schedule. Accepts a raw
    dict, an already-compiled LaserSchedule, a show-loader schedule object
    (see adapt_producer), or a zero-arg callable returning any of those."""
    if isinstance(obj, LaserSchedule):
        return obj
    if callable(obj):
        try:
            obj = obj()
        except Exception:  # noqa: BLE001 — a bad provider must not tear a frame
            obj = None
        if isinstance(obj, LaserSchedule):
            return obj
    if not isinstance(obj, dict) and hasattr(obj, "events"):
        key = id(obj)
        hit = _COMPILED.get(key)
        if hit is not None and hit[0] is obj:
            return hit[1]
        sched = LaserSchedule(adapt_producer(obj))
        if len(_COMPILED) > 8:
            _COMPILED.clear()
        _COMPILED[key] = (obj, sched)
        return sched
    if not isinstance(obj, dict):
        return LaserSchedule({})
    key = id(obj)
    hit = _COMPILED.get(key)
    if hit is not None and hit[0] is obj:
        return hit[1]
    sched = LaserSchedule(obj)
    if len(_COMPILED) > 8:
        _COMPILED.clear()
    _COMPILED[key] = (obj, sched)
    return sched


def validate_schedule(obj, allow_unverified: bool = None) -> dict:
    """{"errors": [...], "warnings": [...], "stats": {...}} — the loader's
    door (RL-BRIEF section 4.8). Every unknown or unverified byte is an
    ERROR here so the show never reaches the wire carrying one, which is
    what closes the diagnosis's root cause #3."""
    sched = compile_schedule(obj)
    allow = (sched.allow_unverified if allow_unverified is None
             else bool(allow_unverified))
    errs = list(sched.errors)
    warns = list(sched.warnings)
    if allow:
        warns.append("allow_unverified is set - this show may NOT be gated")
    seen, allexc = set(), []
    for e in sched.exc["L"] + sched.exc["R"]:
        # a unit:"both" excursion is the SAME object in both lists
        if id(e) not in seen:
            seen.add(id(e))
            allexc.append(e)
    pats, cols = set(), set()
    for snap in sched.state_snap:
        for side in (0, 1, 2):                    # B, L, R
            pats.add(str(snap[side].get("pattern", "")))
            cols.add(str(snap[side].get("color", "")))
    for e in allexc:
        if e.dim == "pattern":
            pats.add(str(e.value))
        elif e.dim == "color":
            cols.add(str(e.value))
    for name in sorted(p for p in pats if p):
        _g, _s, _x, ok, why = resolve_pattern(name, allow)
        if not ok:
            errs.append("pattern %r is REFUSED: %s" % (name, why))
    aliases = set()
    for name in sorted(c for c in cols if c):
        hit = [row[name] for row in sched.palettes.values() if name in row]
        aliases.update(hit or [sched.palette.get(name, name)])
    for alias in sorted(str(a) for a in aliases if a):
        _b, ok, why = resolve_color(alias, allow)
        if not ok:
            errs.append("colour %r is REFUSED: %s" % (alias, why))
    caps = {"yflip": "yflip_cut", "draw": "draw_band1",
            "pattern": "pattern_chop"}
    for e in allexc:
        cap = caps.get(e.dim)
        if cap:
            if e.dim == "draw" and int(e.extra.get("band", 1)) == 2:
                cap = "draw_band2"
            ok, why, _ent = capability(cap, allow)
            if not ok:
                errs.append("excursion %d (%s) needs capability %s, REFUSED: "
                            "%s" % (e.idx, e.dim, cap, why))
        if e.dim == "gate":
            hz_cap = float(_cfg("LASER_STROBE_MAX_HZ", 8.0))
            if e.shape == "burst" and e.hz > hz_cap + 1e-9:
                errs.append("excursion %d: gate burst %.2f Hz exceeds "
                            "LASER_STROBE_MAX_HZ %.2f" % (e.idx, e.hz, hz_cap))
            if e.shape == "pulse" and e.ms > float(
                    _cfg("LASER_GATE_PULSE_MAX_MS", 500.0)):
                errs.append("excursion %d: gate pulse %.0f ms exceeds the "
                            "burst ceiling" % (e.idx, e.ms))
        if e.dim == "x" and e.shape in ("sweep", "roundtrip"):
            beats = max(1e-6, _f(e.extra, "beats",
                                 (e.t1 - e.t0) / max(1e-6, sched.beat_s)))
            span = abs(e.rel if e.rel is not None else 0.4)
            if span / beats > x_travel_cap() + 1e-9:
                warns.append("excursion %d: X travel %.2f span/beat exceeds "
                             "the whiptest cap %.2f - it will be CLAMPED"
                             % (e.idx, span / beats, x_travel_cap()))
    # Same-dimension overlap (RL-BRIEF 2.5 rule 2) — a validator error.
    for side in ("L", "R"):
        by_dim: dict = {}
        for e in sched.exc[side]:
            by_dim.setdefault(e.dim, []).append(e)
        for dim, lst in by_dim.items():
            if dim in ("gate", "freeze"):
                continue
            for a, b in zip(lst, lst[1:]):
                if b.t0 < a.t1 - 1e-6:
                    errs.append("%s: excursions %d and %d overlap on %r"
                                % (side, a.idx, b.idx, dim))
    return {"errors": errs, "warnings": warns,
            "stats": {"states": sched.n_states,
                      "excursions": sched.n_excursions,
                      "beat_s": sched.beat_s, "t_end": sched.t_end,
                      "lead_s": (sched.lead_s if sched.lead_s >= 0.0
                                 else schedule_lead_s())}}


# ══════════════════════════════════════════════════════════════════════
# SYMMETRY
# ══════════════════════════════════════════════════════════════════════
def sym_pair_x(sym: str, x: float) -> tuple:
    """(L, R) room x from a 'both'-authored room x."""
    x = _clip01(x)
    if sym == "crossed":
        return max(x, 1.0 - x), min(x, 1.0 - x)
    if sym == "unison":
        return x, x
    return x, 1.0 - x


def sym_pair_angle(sym: str, a: float) -> tuple:
    a = _clip01(a)
    if sym == "unison":
        return a, a
    return a, 1.0 - a


def sym_pair_ccw(sym: str, ccw: bool) -> tuple:
    return (bool(ccw), bool(ccw)) if sym == "unison" else (bool(ccw),
                                                           not bool(ccw))


# ══════════════════════════════════════════════════════════════════════
# THE PIN
# ══════════════════════════════════════════════════════════════════════
PIN_DOC = """
"LASERS PINNED AT 100 %" — what it means at the byte level.

CH1 is the ONLY emission control and it is BINARY (0-9 off, 10-255 on).
There is no dimmer channel, no shutter channel and no intensity band
anywhere in the 16-channel personality, and `dim_lasers` is not a fader --
it is a THRESHOLD. dmx/show.py folds it into set_gate() as
`master * dim_lasers`, which the fixture compares against
_MASTER_MIN = 0.05: at or above that threshold is full emission, below it
is full darkness, so 0.5 and 1.0 are byte-identical on the wire. The pin
is therefore a GATE that must stay open, not a level:

    frame.laser_armed        True          (lasers.arm on at bar 0)
    frame.blackout           False         (panic latch clear)
    frame.dim_lasers         1.0           (>= 0.05 emits; 1.0 is the pin)
    frame.grand_master       >= 0.05       (x room_dim)
    frame.mode               "auto", or a laser_override pinned
    ZQ03251Laser.ON_VALUE    235           (the only on-value; 255 is the
                                            same "on" to the fixture)

Under an authored show the RESTING state is: CH1 = 235 on every frame whose
authored state is lit and which carries no gate event, and CH1 = 0 only
where the show wrote darkness. There is no dark carrier and no per-unit arm
or dim — per-unit darkness is a gate_pulse() on one unit.

Apparent brightness is therefore authored with the only levers the fixture
has (envelope 2.2): gate duty, pattern SIZE (a small pattern is brighter per
line), COLOUR (white fires every diode set — the brightest state there is)
and beam count via the pattern select.

pin_report(frame) returns each condition with its live value so T2 can
assert the pin on the wire without duplicating any of this.
"""


def pin_report(frame) -> dict:
    """Every pin condition, its live value and whether it holds."""
    def gv(name, default):
        v = getattr(frame, name, default) if frame is not None else default
        return default if v is None else v

    try:
        master = float(gv("grand_master", 1.0))
    except (TypeError, ValueError):
        master = 0.0
    try:
        dim = float(gv("dim_lasers", 1.0))
    except (TypeError, ValueError):
        dim = 0.0
    armed = bool(gv("laser_armed", False))
    black = bool(gv("blackout", False))
    mode = str(gv("mode", "auto") or "auto")
    override = str(gv("laser_override", "") or "")
    conds = {
        "laser_armed": (armed, armed is True, "lasers.arm on at bar 0"),
        "not_blackout": (black, black is False, "panic latch clear"),
        "dim_lasers_is_1": (dim, abs(dim - 1.0) < 1e-9,
                            "no lasers.dim < 1.0 anywhere in the file (L3)"),
        "dim_lasers_emits": (dim, dim >= 0.05,
                             "dim_lasers is a 0.05 THRESHOLD, not a fader"),
        "master_emits": (master, master >= 0.05,
                         "grand_master x room_dim >= _MASTER_MIN"),
        "cue_reachable": (mode + ("/" + override if override else ""),
                          mode == "auto" or bool(override),
                          "manual mode with no override resolves to off"),
    }
    ok = all(c[1] for c in conds.values())
    return {"pinned": ok,
            "on_value": 235,
            "threshold": 0.05,
            "conditions": {k: {"value": v, "ok": bool(o), "why": w}
                           for k, (v, o, w) in conds.items()},
            "failing": sorted(k for k, c in conds.items() if not c[1])}


def pin_ok(frame) -> bool:
    return bool(pin_report(frame)["pinned"])


# ══════════════════════════════════════════════════════════════════════
# THE CUE
# ══════════════════════════════════════════════════════════════════════
def _ease(t: float) -> float:
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
    return t * t * (3.0 - 2.0 * t)


class AuthoredLaserCue(LaserCue):
    """The `authored` cue (RL-BRIEF section 4.4.1).

    Holds NO clock of its own: everything it renders is a pure function of
    `frame.song_pos_s + lead` and the compiled schedule. That is what makes
    a seek, a late lock and a re-assert free, and it is why the diagnosis's
    "pins without releases" cannot happen here — there is no pin, only a
    position.

    With no schedule, or before LOCKED_HARD (song_pos_s is None), it renders
    DARK. `off` is the only other legal laser cue in an authored show, so a
    show that forgets its schedule is silent, not wrong."""

    name, label = "authored", "Authored"

    def __init__(self) -> None:
        self._sched = None
        self._sched_src = None
        self._fired: dict = {}
        self._degrade: dict = {}
        self._last_pattern = {"L": None, "R": None}
        self._logged: set = set()
        self.gate_refused = 0
        self.gate_degraded = 0
        self.last_pos = None

    # ── lifecycle ────────────────────────────────────────────────────
    def enter(self, ctx) -> None:
        LaserCue.enter(self, ctx)
        self._reset_run()

    def _reset_run(self) -> None:
        self._fired.clear()
        self._degrade.clear()
        self._last_pattern = {"L": None, "R": None}
        self.gate_refused = 0
        self.gate_degraded = 0
        self.last_pos = None

    def _schedule(self, ctx):
        obj = _frame(ctx, "laser_schedule", None)
        if obj is None:
            self._sched, self._sched_src = None, None
            return None
        if obj is not self._sched_src:
            self._sched_src = obj
            self._sched = compile_schedule(obj)
            if self._sched.errors:
                log.warning("laser schedule has %d compile errors; first: %s",
                            len(self._sched.errors), self._sched.errors[0])
        return self._sched

    def _warn_once(self, key: str, msg: str, *args) -> None:
        if key not in self._logged:
            self._logged.add(key)
            log.warning(msg, *args)

    # ── render ───────────────────────────────────────────────────────
    def render(self, ctx) -> None:
        # NO moment overlay. Under `authority: exclusive` (RL-BRIEF L1) the
        # show owns the clock: a generative moment darkening or resizing
        # these beams would be exactly the unrequested state change the
        # diagnosis measured 7 times inside one Angst drop. _size_fx stays
        # neutral because _ov_size is never moved off 1.0.
        left, right = _lr(ctx)
        units = [(u, s) for u, s in (("L", left), ("R", right))
                 if s is not None]
        if not units:
            return
        sched = self._schedule(ctx)
        pos = _frame(ctx, "song_pos_s", None)
        if sched is None or pos is None:
            for _side, las in units:
                las.on(False)
            return
        try:
            pos = float(pos)
        except (TypeError, ValueError):
            for _side, las in units:
                las.on(False)
            return
        lead = sched.lead_s if sched.lead_s >= 0.0 else schedule_lead_s()
        pos += lead
        # A SEEK (or a re-lock that moves the position backwards) re-arms
        # every one-shot: the schedule is a pure function of position, so
        # the only thing that has to be forgotten is what already fired.
        if self.last_pos is not None and pos < self.last_pos - 0.05:
            self._fired.clear()
            self._degrade.clear()
        elif len(self._fired) > 8192:
            self._fired.clear()
        self.last_pos = pos
        STATS["frames"] += 1

        stB, stL, stR, explL, explR, sym, canon = sched.state_at(pos)
        # PAIR-LEVEL CONTROLS. `symmetry` and `canon` are statement
        # variables, not per-unit excursions: they decide how the right unit
        # is DERIVED from the left, so they have to resolve before either
        # unit is looked up. They live on the L list because a "both"
        # excursion is filed under both.
        for e in sched.active("L", pos):
            if e.dim == "symmetry" and e.value is not None:
                want = str(e.value).strip().lower()
                if want in _SYMMETRIES:
                    sym = want
            elif e.dim == "canon":
                sym = "canon"
                canon = _canon_beats(e.value if e.value is not None else 0.5)
        canon_s = canon * sched.beat_s
        allow = sched.allow_unverified
        now = _now(ctx)
        for side, las in units:
            base = stL if side == "L" else stR
            expl = explL if side == "L" else explR
            # CANON: the right unit replays the left's excursion stream
            # canon_offset beats late (RL-BRIEF G12). The BASE state is
            # shared — only the excursions are delayed, which is what makes
            # it read as one rig playing a rhythm instead of two rigs.
            p = pos - canon_s if (sym == "canon" and side == "R") else pos
            act = sched.active(side, p)
            if any(e.dim == "freeze" for e in act):
                act = [e for e in act if e.dim == "freeze"]
            STATS["excursion_frames"] += len(act)
            self._render_unit(ctx, side, las, base, expl, sym, act, p, now,
                              sched, allow, stB)

    # ── one unit ─────────────────────────────────────────────────────
    def _render_unit(self, ctx, side, las, base, expl, sym, act, pos, now,
                     sched, allow, author):
        exc = {}
        for e in act:
            exc[e.dim] = e                      # last started wins
        both_src = author                        # the "both"-authored view

        def authored(key):
            """The author-space value for `key`: the unit's own when a
            unit-addressed state step took it, otherwise the pair value."""
            return base[key] if key in expl else both_src[key]

        # ── colour (CH2) + flow (CH3) ────────────────────────────────
        cname = authored("color")
        e = exc.get("color")
        if e is not None:
            cname = e.value if e.value is not None else cname
        ch2 = self._color_byte(ctx, cname, sched, allow,
                               str(authored("palette") or ""))
        flow = _clip01(self._val(exc.get("flow"), authored("flow"), pos,
                                 authored("flow")))
        las.color(ch2, _flow_forward(flow) if flow > 0.0 else 0)

        # ── pattern (CH4/CH5) ────────────────────────────────────────
        pname = authored("pattern")
        e = exc.get("pattern")
        if e is not None:
            pname = self._chop(side, pname, e, allow)
        grp, sel, _ext, ok, why = resolve_pattern(pname, allow)
        if not ok:
            _refuse("pattern %s: %s" % (pname, why))
            self._warn_once("pat:" + str(pname),
                            "laser pattern %r REFUSED (%s) - holding %r",
                            pname, why, self._last_pattern[side])
            keep = self._last_pattern[side]
            if keep is None:
                las.on(False)
                return
            grp, sel = keep
        else:
            self._last_pattern[side] = (grp, sel)
        las.pattern(grp, sel)

        # ── rotation (CH10) ──────────────────────────────────────────
        spin = self._val(exc.get("spin"), authored("spin"), pos,
                         authored("spin"))
        worst_dev = 0.0
        if spin > 0.0:
            ccw_l, ccw_r = sym_pair_ccw(sym, bool(authored("spin_ccw")))
            # RIG DIAGNOSTIC 2026-08-22: a mirrored pair counter-rotates by
            # sitting in OPPOSITE CH10 direction bands, and the rate that is
            # reachable is `spin_pair_max()`. `_cap_rotate` now enforces one
            # ceiling for both bands, so a higher authored number is not a
            # faster spin — it is the SAME byte, silently. Count it, so an
            # author who wrote one sees it in STATS instead of on the rig.
            pair_max = spin_pair_max()
            if pair_max > 0.0 and spin > pair_max + 1e-9:
                STATS["spin_clamped"] += 1
                self._warn_once(
                    "spin:%.3f" % spin,
                    "laser spin %.3f exceeds the pair-symmetric ceiling "
                    "%.3f (CH10 offset %d); both units render the ceiling",
                    spin, pair_max, _spin_span())
                spin = pair_max
            # pair_max == 0 means LASER_MAX_SPEED_VAL has been set below the
            # CCW band base (192): every spin is already pinned to offset 0
            # on BOTH units, so the pair is symmetric and there is nothing to
            # clamp. Clamping to 0.0 here would park CH10 flat instead —
            # turning a spin into a static angle, which is a different look,
            # not a slower one. Let _cap_rotate keep its documented
            # behaviour: slowest spin in the band, direction preserved.
            spin_room(las, spin, ccw_r if side == "R" else ccw_l)
            # Any continuous spin passes vertical every half turn, so the
            # extent rule prices it at dev = 1.0 (envelope P9).
            worst_dev = 1.0
        else:
            a_auth = authored("angle")
            e = exc.get("angle")
            a_now = a_auth
            if e is not None:
                a_now = self._val(e, a_auth, pos, a_auth)
                worst_dev = max(_dev_of(a_auth), _dev_of(
                    _clip01(e.value if e.value is not None else a_auth)))
                if not bool(e.extra.get("size_for_worst_dev", True)):
                    worst_dev = 0.0
            if "angle" in expl:
                angle_room(las, a_now)
            else:
                aL, aR = sym_pair_angle(sym, a_now)
                angle_room(las, aL if side == "L" else aR)

        # ── position (CH13/CH14), ROOM SPACE ─────────────────────────
        x_auth = authored("x")
        y_auth = authored("y")
        x_now = self._sweep_x(exc.get("x"), x_auth, pos, sched)
        y_now = self._val(exc.get("y"), y_auth, pos, y_auth)
        if "x" in expl:
            x_room = _clip01(x_now)
        else:
            xL, xR = sym_pair_x(sym, x_now)
            x_room = xL if side == "L" else xR
        pos_room(las, x_room, _clip01(y_now))

        # ── size (CH8) ───────────────────────────────────────────────
        size = self._size_at(exc.get("size"), authored("size"), pos)
        if worst_dev > 0.0:
            # L14 / envelope P8: the extent cap MOVES during a rotation, so
            # a fan authored for its parked dev pumps as it sweeps. Author
            # for the WORST dev in the move and it holds still instead.
            size = min(size, worst_dev_size_cap(_clip01(y_now), worst_dev))
        stab = self._degrade.get(side)
        if stab is not None and stab[0] <= pos < stab[1]:
            size = _clip01(size * 0.55)
        las.size(self._size_fx(size))

        # ── yflip (CH12) ─────────────────────────────────────────────
        yf = authored("yflip")
        e = exc.get("yflip")
        if e is not None:
            ok, why, _ent = capability("yflip_cut", allow)
            if ok:
                yf = 1.0 - _clip01(yf) if e.value is None else _clip01(
                    _f({"v": e.value}, "v", 0.0))
            else:
                _refuse("yflip_cut: " + why)
                self._warn_once("yflip", "CH12 yflip cut REFUSED (%s)", why)
        las.yflip(1.0 if _clip01(yf) >= 0.5 else 0.0)

        # ── wave (CH15) + draw (CH16) ────────────────────────────────
        las.wave(_clip01(self._val(exc.get("wave"), authored("wave"), pos,
                                   authored("wave"))))
        las.draw(self._draw_byte_auth(exc.get("draw"), authored("draw"),
                                      int(authored("draw_band") or 1), pos,
                                      allow))

        # ── emission (CH1): the state, then the gate ─────────────────
        lit = bool(authored("lit")) and not self._ov_dark
        e = exc.get("lit")
        if e is not None and e.value is not None:
            try:
                lit = bool(float(e.value))
            except (TypeError, ValueError):
                lit = bool(e.value)
        if sym == "solo_l" and side == "R":
            lit = False
        elif sym == "solo_r" and side == "L":
            lit = False
        las.on(lit)
        if lit:
            self._gate(ctx, side, las, exc.get("gate"), pos, now)

    # ── helpers ──────────────────────────────────────────────────────
    def _color_byte(self, ctx, cname, sched, allow, pal_name="") -> int:
        row = sched.palettes.get(str(pal_name)) if pal_name else None
        alias = (row or {}).get(str(cname))
        if alias is None:
            alias = sched.palette.get(str(cname), cname)
        if str(alias) in ("palette", "auto"):
            return palette_laser(ctx)[0]
        ch2, ok, why = resolve_color(alias, allow)
        if not ok:
            _refuse("colour %s: %s" % (alias, why))
            self._warn_once("col:" + str(alias),
                            "laser colour %r REFUSED (%s) - white instead",
                            alias, why)
            return FIXED_COLORS["white"]
        return ch2

    def _chop(self, side, pname, e, allow):
        """T7 pattern chop — refused unless BOTH selects are verified and in
        the SAME extent FAMILY (envelope P1: a chop across extent classes
        snaps CH8 and CH14 in the same frame).

        P0-2 (gate 7) split the old `fanlike` class in two — `fanlike` for
        the flat beam fans, `tall` for the closed and 2-D shapes — because
        the SIZE rule needs to know which of them has height at angle 0.
        That split is about the shape's HEIGHT, not about which family of
        looks it belongs to, and the bench measured the chop on the wheel as
        a whole; so the family test folds them back together. What P1 is
        guarding — a chop that snaps CH8 in the same frame — is the AUTHORED
        size's problem, and it is visible before the show runs: the
        validator's L14 dry render walks the real extent rule, so a
        statement sized above the tall cap is an authoring error rather than
        a surprise on the wire."""
        want = str(e.value) if e.value is not None else str(
            e.extra.get("to_pattern", pname))
        ok, why, _ent = capability("pattern_chop", allow)
        if not ok:
            _refuse("pattern_chop: " + why)
            self._warn_once("chop", "CH5 pattern chop REFUSED (%s)", why)
            return pname
        g0, _s0, x0, ok0, w0 = resolve_pattern(pname, allow)
        g1, _s1, x1, ok1, w1 = resolve_pattern(want, allow)
        if not (ok0 and ok1):
            _refuse("pattern_chop across unverified select: %s"
                    % (w0 if not ok0 else w1))
            return pname
        f0, f1 = extent_family(x0), extent_family(x1)
        if f0 != f1:
            _refuse("pattern_chop crosses extent classes %s->%s" % (x0, x1))
            self._warn_once("chopext:%s>%s" % (x0, x1),
                            "pattern chop %s -> %s crosses extent classes - "
                            "refused", pname, want)
            return pname
        return want

    def _val(self, e, base, pos, fallback):
        """Scalar value of an excursion at `pos` (or the base when none)."""
        if e is None:
            return base
        span = max(1e-9, e.t1 - e.t0)
        t = (pos - e.t0) / span
        try:
            target = (float(e.value) if e.value is not None
                      else float(fallback))
        except (TypeError, ValueError):
            return base
        if e.shape == "step":
            return target
        if e.shape == "sweep":
            return base + (target - base) * _ease(t)
        if e.shape == "roundtrip":
            u = 2.0 * t if t < 0.5 else 2.0 * (1.0 - t)
            return base + (target - base) * _ease(u)
        return target

    def _sweep_x(self, e, base, pos, sched):
        """X with the whiptest travel cap applied (envelope P6)."""
        if e is None:
            return base
        if e.rel is not None:
            beats = max(1e-6, _f(e.extra, "beats",
                                 (e.t1 - e.t0) / max(1e-6, sched.beat_s)))
            span = e.rel
            cap = x_travel_cap() * beats
            if abs(span) > cap + 1e-9:
                STATS["travel_clamped"] += 1
                span = math.copysign(cap, span)
            target = _clip01(base + span)
        else:
            target = _clip01(_f({"v": e.value}, "v", base)
                             if e.value is not None else base)
        t = (pos - e.t0) / max(1e-9, e.t1 - e.t0)
        if e.shape == "step":
            return target
        if e.shape == "roundtrip":
            u = 2.0 * t if t < 0.5 else 2.0 * (1.0 - t)
            return base + (target - base) * _ease(u)
        return base + (target - base) * _ease(t)

    def _size_at(self, e, base, pos):
        if e is None:
            return base
        try:
            target = float(e.value) if e.value is not None else base
        except (TypeError, ValueError):
            target = base
        if e.env is not None:
            a, h, r = e.env
            t = pos - e.t0
            if t < a:
                return base + (target - base) * (t / a if a > 0 else 1.0)
            if t < a + h:
                return target
            if r > 0.0:
                return target + (base - target) * _clip01((t - a - h) / r)
            return base
        return self._val(e, base, pos, base)

    def _draw_byte_auth(self, e, base, band, pos, allow) -> int:
        v = base
        if e is not None:
            ok, why, _ent = capability(
                "draw_band2" if int(e.extra.get("band", band)) == 2
                else "draw_band1", allow)
            if ok:
                band = int(e.extra.get("band", band))
                v = self._val(e, base, pos, 1.0)
            else:
                _refuse("draw: " + why)
                self._warn_once("draw", "CH16 write-on REFUSED (%s)", why)
        v = _clip01(v)
        if v <= 0.0:
            return 0
        lo, hi = draw_band(band)
        return _clampi(lo + int(round(v * (hi - lo))), lo, hi)

    def _strobe_grant(self, ctx, hz: float) -> float:
        """The authored cue's grant (revise_ot P0-2). While the Director
        publishes a per-song budget (`frame.strobe_budget_left` >= 0 - the
        v2.0.1 exclusive meter, which bills exactly what L13 priced) the
        cue-LOCAL per-song belt stands down: it billed `dt` per UNIT per
        CALL against the PROFILE's number (14 s, not the header's), so a
        50 ms chop cost 0.075 s per head and the validator's 12.2 s of gate
        ran out at bar 73.8 - every gate event from there to the end of the
        song degraded to a size stab (52 refusals on the Overthinker wire).
        The Hz caps, the operator's STROBE-RATE and the Director's soft
        stop are untouched and still win. With NO published budget (an
        unmetered room) the parent's local meter applies, v2 exactly."""
        try:
            left = float(_frame(ctx, "strobe_budget_left", -1.0))
        except (TypeError, ValueError):
            left = -1.0
        if left < 0.0:
            return LaserCue._strobe_grant(self, ctx, hz)
        if hz <= 0.0:
            return 0.0
        try:
            hz *= max(0.0, float(_frame(ctx, "strobe_rate", 1.0)))
        except (TypeError, ValueError):
            pass
        if hz <= 0.0:
            return 0.0
        try:
            hz = min(hz, float(_ctx_knobs(ctx).get("strobe_max_hz", 10.0)))
        except (TypeError, ValueError):
            pass
        if left < 1e-3 and self._sb_grant_bar != _bar_index(ctx):
            return 0.0
        self._sb_grant_bar = _bar_index(ctx)
        return hz

    def _gate(self, ctx, side, las, e, pos, now) -> None:
        """T3. Every gate event walks _strobe_grant; a refused grant renders
        a SIZE STAB instead of nothing (RL-BRIEF 4.4.5) and is counted."""
        if e is None:
            return
        key = (side, e.idx)
        if e.shape == "burst":
            hz = self._strobe_grant(ctx, e.hz)
            if hz <= 0.0:
                if key not in self._fired:
                    self._fired[key] = True
                    self._bill_refusal(side, pos, e)
                return
            las.strobe(hz, now)
            return
        # pulse
        if self._fired.get(key):
            return
        self._fired[key] = True
        hz_equiv = 1.0 / max(2.0 * (e.t1 - e.t0), 1e-3)
        if self._strobe_grant(ctx, min(hz_equiv, 8.0)) <= 0.0:
            self._bill_refusal(side, pos, e)
            return
        if not las.gate_pulse(e.ms if e.ms > 0.0 else
                              (e.t1 - e.t0) * 1000.0, now):
            self._bill_refusal(side, pos, e)
            return
        # (revise_ot P0-2) the pulse is NOT billed a second time here: the
        # grant above already metered it (Director's ledger under exclusive
        # authority; the local belt otherwise).

    def _bill_refusal(self, side, pos, e) -> None:
        self.gate_refused += 1
        self.gate_degraded += 1
        STATS["gate_refused"] += 1
        STATS["gate_degraded"] += 1
        self._degrade[side] = (pos, pos + max(2.0 * _frame_s(),
                                              e.t1 - e.t0))


def _dev_of(angle_0_1: float) -> float:
    """Deviation-from-horizontal (0..1) for a 0..1 angle-band value."""
    off = (_clip01(angle_0_1) * 180.0) % 180.0
    return min(off, 180.0 - off) / 90.0


def preview_state(params: dict, allow_unverified: bool = False) -> dict:
    """RL-BRIEF 4.4.7: what a `lasers.state` actually RENDERS, without a
    fixture — so the validator can compute L14 (|authored - rendered| size
    <= 0.05) and see every bench refusal before the show runs."""
    p = params if isinstance(params, dict) else {}
    pname = str(p.get("pattern", BASE_STATE["pattern"]))
    cname = str(p.get("color", BASE_STATE["color"]))
    grp, sel, ext, pok, pwhy = resolve_pattern(pname, allow_unverified)
    ch2, cok, cwhy = resolve_color(cname, allow_unverified)
    size = _clip01(_f(p, "size", BASE_STATE["size"]))
    y = _clip01(_f(p, "y", BASE_STATE["y"]))
    ang = _clip01(_f(p, "angle", 0.0))
    spin = _clip01(_f(p, "spin", 0.0))
    r_size, r_y = preview_extent(size, y, ang, grp, sel, spin)
    refusals_ = []
    if not pok:
        refusals_.append("pattern %s: %s" % (pname, pwhy))
    if not cok:
        refusals_.append("colour %s: %s" % (cname, cwhy))
    return {"pattern": pname, "group": grp, "sel": sel,
            "extent_class": ext, "ch2": ch2,
            "size_authored": size, "size_rendered": r_size,
            "size_delta": abs(size - r_size),
            "y_authored": y, "y_rendered": r_y,
            "y_delta": abs(y - r_y),
            "extent_ok": abs(size - r_size) <= 0.05 and abs(y - r_y) <= 0.05,
            "refusals": refusals_, "ok": not refusals_}


# The registry entry. Deliberately NOT added to CUE_ORDER: that list builds
# the dashboard chips and the 8x8 busk grid, and an authored show's cue is
# not a buskable look (with no schedule on the frame it renders dark, which
# is exactly right for a pad and useless on one).
LASER_CUES[AuthoredLaserCue.name] = AuthoredLaserCue
