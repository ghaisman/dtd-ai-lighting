"""
dmx.laser — the ZQ03251 laser fixture model + the laser cue list.

Two WZYBUTA ZQ03251 (UKING OEM) units in 16-channel mode sit left and right of
the booth. Unlike the moving heads they have NO dimmer and NO shutter: channel 1
is a hard on/off switch, so "intensity" is emission gating and nothing else.
That is why safety here is STRUCTURAL rather than stylistic — a cue cannot be
trusted to keep the beam off the crowd, so every clamp lives inside the setters
and blit() is a final gate that zeroes CH1 whenever the fixture is not armed,
un-blacked-out and above the master threshold. A buggy cue can make the show
ugly; it must not be able to point a laser at anyone.

The invariants (SHOW_ARCHITECTURE section 0.1), enforced here and not in cues:

  * CH1 = 0 unless armed AND not blackout AND master ok AND the cue asked for
    emission; reset_defaults() parks at 0; a cue that raises renders dark.
  * CH14 (vertical position) is manual-range only — the 128-255 auto-move band
    is forbidden — clamped into the bench-calibrated [LASER_Y_MIN, LASER_Y_MAX]
    band, with LASER_Y_INVERT applied so "1.0 = up" holds whichever way the
    fixture is hung.
  * CH11 (the flip that tilts the fan out of plane) is position-mode only,
    inside [LASER_XFLIP_MIN, LASER_XFLIP_MAX] (0 = flat by default).
  * every speed-range write is capped at LASER_MAX_SPEED_VAL — the manufacturer
    warns that full-speed scan fields kill the scanner.
  * CH1 gate-strobing (the only "strobe" these units have) is capped at
    LASER_STROBE_MAX_HZ and phased off the wall clock, so a dropped frame
    cannot stretch a pulse.

Cues mirror the mover Scene interface (enter/render) but read ctx.show — the
Director's immutable ShowFrame — and detect events from its monotonic counters
(beat_count / pulse_count / phrase_count) via last-seen deltas. Never one-frame
booleans: any consumer slower than the 86 Hz analyzer will miss them.

The cue internals implement CHOREOGRAPHY.md section 4 (v2): one clean
statement, held; a single palette colour (the CH2 segment bands only where the
doc names them); graphics groups geo / edge / dots ONLY — the anim clipart
groups and the CH6 built-in dynamics are banned from cues; continuous rotation
<= 0.30 everywhere except drop_burst's burst phase (<= 0.6); statement changes
land on phrase boundaries behind a 1-beat dark gap, so the new look reads as an
arrival instead of a flicker. Darkness is punctuation, not failure.

The right-hand unit is patched mirror=True: X position and rotation direction
invert inside the fixture, so a cue writes ONE set of values and the room reads
symmetric for free.

v4 (CHOREOGRAPHY.md section 8.5; docs/research/RB-laser) adds the LASER
MOMENTS on top of the v2 statement grammar, which stays the DEFAULT:

  * the EXTENT RULE — a structural size-ceiling-vs-rotation clamp (the CH14
    band constrains the pattern CENTER, not its extents; a large pattern
    rotated toward vertical dips below the calibrated floor). Enforced in
    every setter path AND re-asserted at blit, table in config
    (LASER_EXTENT_RULE, conservative until the bench extent session lands).
  * M1 sheet lift (BuildSpin, ceremony >= 2 + conf gate, rides bars_to_drop,
    aborts by easing y back over one bar — never a snap); M2 beam whip (the
    room's only sub-second position gesture — one eased pos() sweep over one
    beat, licensed ONLY while the movers are held: ONE FAST VOICE, read off
    ctx.heads snap flags, which the DMXShow frame order makes visible to the
    cue); M3 scissor hero (continuous rotation <= 0.15 licensed for ONE peak
    phrase in four — section 4's ban is amended exactly that far); M4 triple
    pop (bars 2 and 1 downbeats, billed through _strobe_grant); M5 cone bloom
    (the dubstep/dnb sustain voice, replacing the flat fan; size law
    unchanged); M6 write-on arrivals (CH16 manual band after every 2nd dark
    gap); M7 cross slam + cone burst (the drop variant ring, keyed on
    drop_count, LICENSED only when frame.drop_arc is non-empty — drop_arc ''
    renders byte-identical to v3); M8 converge/diverge sky sweep (groove
    motion floor); M9 beam stairs (fill bars only); M10 dueling pillars
    (<= 1/night novelty budget); M11 yflip jump cuts.
  * the COORDINATION LAW: lasers SUPPORT by default; they LEAD in exactly the
    four LEAD_SLOTS (sheet lift, scissor hero, pillars, wub sustain); fast
    gestures + hero leads are metered by the module DUTY ledger against
    LASER_SUPPORT_DUTY_MAX of the night. Heroes enter AND exit through the
    1-beat dark gap.

v4.4 (docs/research/RB2-laser; CHOREOGRAPHY section 4 amendment, user
feedback 2026-08-19 — NORMATIVE, it supersedes the v2 rainbow ban exactly
this far): the vocabulary round. Five NEW cues — gradient_line (the classic
rainbow-gradient line: CH2 16/32-seg bands + CH3 forward flow on the parked
horizontal line), dot_scan (the dots winner promoted: eased glides in
groove, the mirrored converge-scan at peak), matrix_pop (the beat-reactive
dots voice: size pops + yflip cuts on the accent schedule), fan_wipe (fast
fans as a held cue: X wipes and flyovers on bar-4/bar-8 turnarounds),
mirror_cross (mirrored fan crossings alternating with the 8-seg colour
chase). Three internals upgraded — beat_step's carrier swaps from the
unidentified geo 0.50 pose byte to the verified edge fan (the pulse
machinery the user praised is untouched); breakdown_dots gains the starfield
drift; drop_burst's burst alternates SEG8 <-> SEG16 by drop_count parity
(arc-licensed). GEO 0.50 (clone byte 127) is RETIRED as a statement carrier;
its extent tag stays. Guards shipped WITH the license: <= 2 gradient cues
per ring, ONE-MOVING-DIMENSION (when the colour flows the geometry is
parked, and vice versa), flow tiering by section, rainbow-7 still drop-hit
only. Every new look rides the existing setters and field-verified bytes
(edge 51 / dots 51 / geo 7); no new safety code, no new fixture writes.

v4.3 deviation #69 closure (BUSKING section 5): the two laser-side busk
carriers render here — a held STROBE-GATE gates CH1 over whatever the
active cue drew (billed through the cue's _strobe_grant, the one strobe
path), and the FAN WIPE one-shot moment fires the flyover over any cue,
walking the same one-fast-voice + duty gates as every fast gesture.

Config keys from the wave-2 block are read through getattr defaults, so this
module imports cleanly before that block exists. Every v4 field (drop_arc,
drop_block, drop_fill, drop_escalation, timeline_conf) is read through
_frame() defaults too: a ShowFrame that predates them renders the v2/v3 show
bit-for-bit.
"""
from __future__ import annotations

import io
import json
import logging
import math
import os
import time
from dataclasses import dataclass, field

import config as cfg

log = logging.getLogger("laser")

# Grand-master below this counts as "off" for emission (invariant 6).
_MASTER_MIN = 0.05

# ── G1 CLOSURE (RL-fixture-envelope §2.5) — the CH1 edge-rate ceiling ──
# The 10 Hz photosensitivity house rule used to live ONLY inside strobe():
# a cue toggling las.on(True/False) on a frame schedule produced 20 Hz at
# 40 fps, spent zero strobe budget, and nothing in the fixture, blit() or
# the Director stopped it. It is now STRUCTURAL, exactly like the Y band
# and the speed cap: blit() — the single wire point, called once per DMX
# frame — rate-limits the RISING edge of CH1 so no path can exceed the
# ceiling. Two asymmetries are deliberate:
#   * DARK is never delayed. Only the 0 -> ON transition is limited, so a
#     panic, a lost gate or an authored kill still lands on the next frame.
#     Limiting the rises alone bounds the GATE CYCLE rate, which is what
#     photosensitivity is about: <= 10 rises per second IS 10 Hz. (Counting
#     raw edges instead, a closed 1 s window can show 2*hz + 1 of them —
#     the same 10 cycles plus one boundary half-cycle.)
#   * The dwell is counted in DMX FRAMES, not wall time. blit() is one
#     frame by construction, so the ledger cannot be fooled by a stalled
#     thread, a jittery clock or a bench tool with its own cadence.
_EDGE_MAX_HZ_HARD = 10.0        # config may only LOWER this (LASER_EDGE_MAX_HZ)

# Patch used when cfg.DMX_LASERS isn't there yet: (name, universe, addr, mirror).
_DEFAULT_LASERS = [("laser_l", 0, 450, False), ("laser_r", 0, 470, True)]

# CH2 fixed-colour band centres (0-69 is 7 colours, ~10 wide each).
FIXED_COLORS = {
    "white": 5, "red": 15, "blue": 25, "pink": 35,
    "cyan": 45, "yellow": 55, "green": 65,
}
# CH4 graphics groups. We aim at band CENTRES: the manual's own boundaries
# overlap (0-69 vs 64-127), so edges are the one place a clone will disagree.
GROUP_BANDS = {
    "geo": (0, 63),        # group 1 — geometric shapes / lines
    "edge": (64, 127),     # group 2 — edge-highlight (beam-ish) shapes
    "dots": (128, 191),    # group 3 — dot patterns
    "anim1": (192, 249),   # group 4 — animation
    "anim2": (250, 255),   # group 5 — animation
}

# CH2 segment-band values (SHOW_ARCHITECTURE 0.1 personality table), written
# at band CENTRES for the same clone-boundary reason as GROUP_BANDS:
#   2-segment  =  95-109 -> 102 : beat_step's statement colour;
#   8-segment  = 146-161 -> 153 : drop_burst's burst / mirror_cross's chase;
#   16-segment = 162-209 -> 186 : the RB2 gradient license (narrow bands
#                                 read as a smooth moving gradient >= 0.5);
#   32-segment = 210-255 -> 232 : the big-statement gradient (size >= 0.7
#                                 ONLY — below ~0.4 the segments approach
#                                 scan resolution and wash toward pastel).
SEG2_COLOR = 102
SEG8_COLOR = 153
SEG16_COLOR = 186
SEG32_COLOR = 232

_FALLBACK_COLOR = FIXED_COLORS["white"]
_FALLBACK_FLOW = 0


def _clip01(v: float) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if f < 0.0 else 1.0 if f > 1.0 else f


def _clampi(v, lo: int, hi: int) -> int:
    try:
        i = int(v)
    except (TypeError, ValueError):
        i = lo
    return lo if i < lo else hi if i > hi else i


def _cfg(name: str, default):
    """Wave-2 config keys may not exist yet — never explode over a missing one."""
    return getattr(cfg, name, default)


def _speed_cap() -> int:
    """Scanner-protection ceiling for every speed-range channel. 220 is a
    hardware fact (manufacturer scanner-damage warning), so config may only
    lower it — a typo can't raise it past the ceiling."""
    return _clampi(_cfg("LASER_MAX_SPEED_VAL", 220), 0, 220)


def _flow_forward(v: float) -> int:
    """0..1 -> CH3 in the FORWARD colour-flow band (10..127).

    CH3 is not a monotonic 0-220 speed field, however much it looks like one:
    0-9 is static, 10-127 is forward slow->fast, and 128-255 is the REVERSE
    half of the same range starting over at slow. A ramp written as
    `20 + 190*x` therefore accelerates forward to 100%, snaps to
    reverse-slowest at x=0.57, and then accelerates BACKWARDS — the speed cap
    never notices, because 128-210 is perfectly legal, just the wrong half.
    Every ramping flow write goes through here so the direction cannot flip
    mid-cue. (The cap still applies: config may only slow it down.)"""
    hi = min(127, _speed_cap())
    lo = min(10, hi)
    return _clampi(int(round(lo + (hi - lo) * _clip01(v))), lo, hi)


def _spin_span() -> int:
    """The 0-63 in-band OFFSET both direction bands may reach — the ONE spin
    rate ceiling, shared by CW and CCW.

    RIG DIAGNOSTIC 2026-08-22 (logs/gate/laser_diag_report.md). The cap used
    to be computed per band, `_speed_cap() - base`, which at the shipped
    cap of 220 gives CW offsets 0-63 and CCW offsets 0-28. Both bands encode
    the SAME physical rate at the same offset, so that is one rate limit
    enforced at two different values — and since `mirror=True` flips the
    right unit into the opposite band, a counter-rotating pair was
    rate-symmetric only up to rotate_speed 0.4603 and the RIGHT unit
    literally rotated slower above it. Measured on the wire: the generative
    room's `drop_burst` (0.40 -> 0.60) put L at offset 37 and R at offset
    28 — the right unit at 75.7% of the left's rate, for 2.1-6.3 s per song.
    That is the "right laser lags behind" symptom, in software.

    Taking the TIGHTER of the two spans fixes it structurally: it can only
    ever LOWER a byte the old code would have written (CW loses offsets
    29-63, CCW is untouched), so it cannot increase scanner stress, and it
    makes L and R rate-identical at every value by construction — no cue,
    now or later, can ask the pair to counter-rotate at two speeds."""
    cap = _speed_cap()
    return _clampi(min(cap - 128, cap - 192), 0, 63)


def spin_pair_max() -> float:
    """The largest `rotate_speed(v)` the fixture pair can actually deliver —
    i.e. the highest v that still maps onto a reachable in-band offset.
    Anything above this is clamped to the same byte, so a cue asking for
    more is asking for a rate it will not get. Authors and cues should
    write `min(spin_pair_max(), wanted)` rather than a bare literal."""
    return _spin_span() / 63.0


def _cap_rotate(raw: int) -> int:
    """Speed-cap CH10 without changing what the byte MEANS.

    Band math: 0-127 = static angle, 128-191 = CW spin, 192-255 = CCW spin —
    the byte carries the DIRECTION as well as the rate, so a plain clamp is
    wrong. Clamping the finished byte drags a CCW value (>=192) down into the
    CW band, and a CW value below 128 into the static-angle band: lowering
    LASER_MAX_SPEED_VAL would silently reverse a spin or stop it dead. So the
    cap bites on the 0-63 OFFSET inside whichever band the value is already
    in; a cap below the band base leaves offset 0 — the slowest spin in that
    band, direction preserved. An angle (0-127) is not a speed and is left be.

    The offset ceiling is `_spin_span()` — the SAME number in both bands, so
    a mirrored counter-rotating pair can never be handed two different rates.
    See there for the measurement that made it one number.
    """
    raw = _clampi(raw, 0, 255)
    if raw < 128:
        return raw
    base = 192 if raw >= 192 else 128
    span = _spin_span()
    return base + min(raw - base, span)


def _y_band(unlocked: bool = False) -> tuple[int, int]:
    """CH14 allowed range. `unlocked` is the laser_test.py bench escape hatch —
    it opens the band to the full MANUAL range but never past 127."""
    if unlocked:
        return 0, 127
    lo = _clampi(_cfg("LASER_Y_MIN", 70), 0, 127)
    hi = _clampi(_cfg("LASER_Y_MAX", 127), 0, 127)
    return (hi, lo) if hi < lo else (lo, hi)


def _xflip_band(unlocked: bool = False) -> tuple[int, int]:
    """CH11 allowed range — position mode only, never the 128-255 speed band."""
    if unlocked:
        return 0, 127
    lo = _clampi(_cfg("LASER_XFLIP_MIN", 0), 0, 127)
    hi = _clampi(_cfg("LASER_XFLIP_MAX", 0), 0, 127)
    return (hi, lo) if hi < lo else (lo, hi)


# ══════════════════════════════════════════════════════════════════════
# THE BENCH TABLE — data, not code
# ══════════════════════════════════════════════════════════════════════
# dmx/laser_bench.json carries one entry per CH5 select: its group, its
# byte, a `verified` flag with a named reason, a human `desc` — and its
# EXTENT CLASS, which is the shape's geometry as the person at the bench
# saw it. That last field is why the loader lives HERE rather than in
# dmx/laser_authored.py, where it used to: the extent rule is safety code
# in this module and it has to be able to ask "is this select a TALL shape
# at angle 0?" without importing the authoring layer (which imports us).
# laser_authored re-exports these names, so `la.bench_table()` and the
# `la._BENCH_CACHE` test hatch keep working unchanged — they are the same
# function and the same dict object.
_BENCH_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "laser_bench.json")
_BENCH_CACHE: dict = {"path": None, "mtime": None, "data": None,
                      "stat_t": -1e9}
# How often the loader may go back to the FILESYSTEM. The mtime check is a
# stat() — about 24 us on this box — and since the extent rule started
# reading the table it runs on every setter call on every unit on every DMX
# frame, which turned a 10 us clamp into a 35 us one for nothing. The
# reload promise ("paste a bench result and re-run the gate without a
# restart") does not need sub-second granularity; a gate run is seconds
# long. Clearing the cache (data=None, the test hatch) still forces an
# immediate re-read, so nothing that repoints the table can be throttled.
_BENCH_STAT_MIN_S = 0.5
_BENCH_FALLBACK = {
    "version": 0,
    "patterns": {
        "line": {"group": "geo", "sel_byte": 7, "extent_class": "line",
                 "verified": True, "reason": "field-verified (built-in)"},
        "fan": {"group": "edge", "sel_byte": 51, "extent_class": "fanlike",
                "verified": True, "reason": "field-verified (built-in)"},
        "wide_fan": {"group": "geo", "sel_byte": 158,
                     "extent_class": "fanlike", "verified": True,
                     "reason": "field-verified (built-in)"},
        "dots": {"group": "dots", "sel_byte": 51, "extent_class": "dot",
                 "verified": True, "reason": "field-verified (built-in)"},
    },
    "colors": {k: {"ch2": v, "verified": True,
                   "reason": "CH2 fixed-colour band (built-in)"}
               for k, v in FIXED_COLORS.items()},
    "capabilities": {},
}


def bench_table() -> dict:
    """The bench table, reloaded when the file changes on disk (so the user
    can paste a bench result and re-run the gate without a restart). A
    missing or malformed file degrades to the four field-verified selects
    and the seven fixed colours — never to 'everything is allowed'."""
    path = _cfg("LASER_BENCH_TABLE", None) or _BENCH_PATH
    fresh = _BENCH_CACHE["data"] is not None and _BENCH_CACHE["path"] == path
    now = time.monotonic()
    if fresh and 0.0 <= now - _BENCH_CACHE.get("stat_t", -1e9)             < _BENCH_STAT_MIN_S:
        return _BENCH_CACHE["data"]
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = None
    _BENCH_CACHE["stat_t"] = now
    if fresh and _BENCH_CACHE["mtime"] == mtime:
        return _BENCH_CACHE["data"]
    data = None
    if mtime is not None:
        try:
            with io.open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as e:
            log.warning("laser bench table %s unreadable (%s) - falling back "
                        "to the field-verified four", path, e)
            data = None
    if not isinstance(data, dict):
        data = _BENCH_FALLBACK
    _BENCH_CACHE.update(path=path, mtime=mtime, data=data)
    return data


# ══════════════════════════════════════════════════════════════════════
# EXTENT RULE (CHOREOGRAPHY 8.5 / RB risks) — size ceiling vs rotation
# ══════════════════════════════════════════════════════════════════════
# The CH14 clamp holds the pattern CENTER inside the calibrated band, but a
# large pattern rotated toward vertical extends BELOW its center by roughly
# half its projected height — under the floor the bench session marked, with
# CH14 perfectly in band. The v2 cues never rotated tall patterns, so the gap
# was latent; the v4 moments (pillars, scissor, cone) make it live.
#
# Two regimes, both structural (every setter path AND blit):
#
#   * VERIFIED / TAGGED patterns (the five field-verified fan/flat/dot
#     selects — RB finding b — plus anything the bench extent session tags in
#     LASER_PATTERN_TAGS) obey the proportional table:
#         y_norm - half_span(dev) * size_norm >= 0   (the band floor)
#     with half_span rows from config LASER_EXTENT_RULE (dev = deviation from
#     horizontal, 0 flat .. 1 vertical; a continuous spin is worst-case 1.0 —
#     it passes vertical every half turn).
#   * UNMEASURED patterns — every other select on this clone wheel — plus the
#     LINE (hazardous BY GEOMETRY, whatever the wheel says) take RB's interim
#     normative caps when rotated past the parked tolerance: size <= 0.35 AND
#     the pattern is RAISED to y >= 0.55 of the band. Raising is the safe
#     direction, so the fixture does it rather than refusing the frame. The
#     proportional cap is then applied ON TOP of that pair, from the raised
#     y: RB's 0.35/0.55 was priced against a 0.50 half-span, and a room whose
#     bench measures a deeper table (this one: 1.986) would otherwise put an
#     unmeasured rotated pattern BELOW the floor while obeying both caps.
#
# ORTHOGONAL to those two regimes (P0-2, gate 7): how much height the shape
# has AT ANGLE 0. The rotation table alone made "parked" mean "flat", which
# is true of a fan and false of every closed shape on the wheel. The bench
# table's `extent_class` now answers it per select — see
# _extent_flat_half_span below — and the cap is the LARGER of the two.
#
# size() records the AUTHORED size and every geometry setter recomputes the
# cap from it, so setter ORDER can only refine the cap, never latch a stale
# one; blit() re-derives the whole rule from the output bytes so a raw ch[]
# poke cannot escape it. The cap never crushes a lit pattern below
# LASER_EXTENT_MIN_SIZE: a zero-scan dot concentrates power (the "hot beam"
# the annex bans), so a tiny pattern is the safe floor, not zero.
_EXTENT_FALLBACK = ((0.15, 0.05), (0.35, 0.25), (0.65, 0.40), (1.01, 0.50))
_EXTENT_DEV_TOL = 0.12           # parked-angle slack (sky_fan parks at 0.06)
_EXTENT_INTERIM_SIZE = 0.35      # RB risks: unmeasured rotated statements
_EXTENT_INTERIM_MIN_Y = 0.55     #   cap at size 0.35 with y >= 0.55
# Field-verified pattern selects (CH5 bytes), rendered on these units by the
# v2 cues: geo 0.03 line (7), geo 0.50 (127), geo 0.62 fan (158),
# edge 0.20 fan (51), dots 0.20 field (51). The LINE is the geometry the
# extent gap is ABOUT, so it is never fan-exempt.
_EXTENT_FANLIKE = {"geo": (127, 158), "edge": (51,), "dots": (51,)}
_EXTENT_LINES = {"geo": (7,)}


def _extent_table() -> tuple:
    """The (dev_hi, half_span) rows, validated: half_span clamped into
    [0.02, 2.0] so a config typo can weaken the table but never delete it."""
    rows = _cfg("LASER_EXTENT_RULE", None) or _EXTENT_FALLBACK
    out = []
    try:
        for row in rows:
            dev_hi = max(0.0, min(1.01, float(row[0])))
            hs = max(0.02, min(2.0, float(row[1])))
            out.append((dev_hi, hs))
    except (TypeError, ValueError, IndexError):
        out = []
    out.sort()
    return tuple(out) if out else _EXTENT_FALLBACK


def _rotate_dev(raw) -> float:
    """Worst-case deviation-from-horizontal (0..1) for a CH10 byte. The
    0-127 angle band spans 0..180 deg (RB: 0.25 ~= 45 deg); either spin band
    is worst-case 1.0 because the pattern passes vertical every half turn."""
    raw = _clampi(raw, 0, 255)
    if raw >= 128:
        return 1.0
    off = ((raw / 127.0) * 180.0) % 180.0
    return min(off, 180.0 - off) / 90.0


def _extent_half_span(dev: float) -> float:
    for dev_hi, hs in _extent_table():
        if dev <= dev_hi:
            return hs
    return _extent_table()[-1][1]


# ── THE FLAT HALF-SPAN (P0-2): height a shape has at angle 0 ──────────
# The rotation table above answers "how far below its centre does a LINE
# reach once you tilt it". It was measured on the line, at 45 and 90
# degrees, and until now it was the WHOLE rule: `extent_apply` returned
# early whenever CH10 was parked, on the doctrine that "a horizontal
# statement cannot dip below its own center".
#
# That doctrine is true of a beam fan and of a line. It is false of every
# CLOSED or 2-D shape on this wheel — a circle, a polygon, a star, a
# frame, a plus, an X, a V, stacked rectangles, an arch, a dot field. Those
# hang below their centre at angle 0 exactly the way the rotated line does,
# and the show now puts one on a unit in half of its lit frames. The
# critic measured light 1.40 bands BELOW the floor the user marked at the
# 1B slam before the author worked around it in the show file.
#
# So the bench table's `extent_class` gains a fourth value, `tall`, and the
# rule reads it:
#
#     hs_flat(tall)               = the table's dev-1.0 row. This is the
#                                   CONSERVATIVE PHYSICS, not a measurement:
#                                   a closed shape's vertical half-extent at
#                                   size 1 is assumed equal to the rotated
#                                   line's, because both are the same scan
#                                   field under the same CH8 law. A bench
#                                   session that measures a shape can write
#                                   `flat_half_span` on its entry (bands at
#                                   size 1.0) and that number wins.
#     hs_flat(fanlike/line/dot)   = the table's FLAT row — i.e. exactly what
#                                   the rule already charged a parked
#                                   pattern, so nothing about a beam fan, a
#                                   line or a dot row changes by a byte.
#
# and the cap is priced at max(hs_rot(dev), hs_flat(class)): a tall shape is
# capped at EVERY rotation including 0, a flat one keeps its behaviour, and
# no path gets looser than it was. A select the bench table does not name
# has no class, so it is priced flat — unknown bytes render exactly as they
# did before this existed.
_EXTENT_TALL_CLASS = "tall"
_EXTENT_CLASS_CACHE: dict = {"src": None, "map": {}}


def _extent_classes() -> dict:
    """{(group, sel_byte): (extent_class, flat_half_span|None)} from the
    bench table, rebuilt whenever bench_table() hands back a new object."""
    data = bench_table()
    if _EXTENT_CLASS_CACHE["src"] is not data:
        out: dict = {}
        pats = data.get("patterns") if isinstance(data, dict) else None
        if isinstance(pats, dict):
            for ent in pats.values():
                if not isinstance(ent, dict):
                    continue
                grp = str(ent.get("group", "")).lower()
                if grp not in GROUP_BANDS or grp.startswith("anim"):
                    continue
                try:
                    sel = int(ent.get("sel_byte", -1))
                except (TypeError, ValueError):
                    continue
                if not 0 <= sel <= 255:
                    continue
                try:
                    hs = ent.get("flat_half_span")
                    hs = None if hs is None else float(hs)
                except (TypeError, ValueError):
                    hs = None
                out[(grp, sel)] = (
                    str(ent.get("extent_class", "")).strip().lower(), hs)
        _EXTENT_CLASS_CACHE["src"] = data
        _EXTENT_CLASS_CACHE["map"] = out
    return _EXTENT_CLASS_CACHE["map"]


def _extent_flat_half_span(group_byte: int, sel_byte: int) -> float:
    """This select's vertical half-extent at angle 0, in band units at
    size 1.0. Never below the table's flat row, never above its deepest —
    a bench typo can retune the number, not delete the rule."""
    flat = _extent_half_span(0.0)
    deep = _extent_half_span(1.0)
    row = _extent_classes().get((_group_name(group_byte),
                                 _clampi(sel_byte, 0, 255)))
    if row is None:
        return flat
    cls, override = row
    if override is not None:
        return max(flat, min(max(flat, deep), override))
    if cls == _EXTENT_TALL_CLASS:
        return max(flat, deep)
    return flat


def _group_name(group_byte: int) -> str:
    b = _clampi(group_byte, 0, 255)
    if b <= 63:
        return "geo"
    if b <= 127:
        return "edge"
    if b <= 191:
        return "dots"
    return "anim"


def _extent_tag_safe(grp: str, sel: int) -> bool:
    """A bench tag in LASER_PATTERN_TAGS may promote a select from the
    interim caps to the proportional table (same key/word grammar the sim
    reads): keys sel / (grp, sel) / 'grp:sel' / 'sel', value carrying
    flat/fan/dot/safe/measured/ok. The tag routes to the TABLE — it never
    turns the rule off entirely."""
    tags = _cfg("LASER_PATTERN_TAGS", None)
    if not isinstance(tags, dict):
        return False
    for key in (sel, (grp, sel), "%s:%d" % (grp, sel), str(sel)):
        try:
            v = tags.get(key)
        except TypeError:
            v = None
        if not v:
            continue
        if isinstance(v, dict):
            v = v.get("extent", v.get("tag", v.get("shape", "")))
        s = str(v).lower()
        if any(w in s for w in ("flat", "fan", "dot", "safe", "measured",
                                "ok")):
            return True
    return False


def _extent_interim(group_byte: int, sel_byte: int) -> bool:
    """True when this pattern takes RB's interim caps: the LINE always
    (unless bench-tagged), any anim-group byte, and every select not within
    +-3 of a field-verified fan/flat/dot byte or a bench tag."""
    grp = _group_name(group_byte)
    sel = _clampi(sel_byte, 0, 255)
    if _extent_tag_safe(grp, sel):
        return False
    if grp == "anim":
        return True
    if any(abs(sel - v) <= 3 for v in _EXTENT_LINES.get(grp, ())):
        return True
    return not any(abs(sel - v) <= 3 for v in _EXTENT_FANLIKE.get(grp, ()))


def extent_size_cap(rotate_raw: int, y_raw: int, band: tuple,
                    invert: bool, hs_flat: float = 0.0) -> int:
    """CH8 SIZE-byte ceiling from the proportional table (verified/tagged
    patterns). 255 means 'no cap'. y_raw is read against `band` with
    LASER_Y_INVERT applied, so 0.0 always means the calibrated FLOOR.

    `hs_flat` is the shape's own half-extent at angle 0 (P0-2): the cap is
    priced at the LARGER of it and the rotation's, so a tall shape is
    charged for its height even parked, and a flat one is charged exactly
    what it always was."""
    lo, hi = int(band[0]), int(band[1])
    span = max(1, hi - lo)
    yn = (_clampi(y_raw, lo, hi) - lo) / float(span)
    if invert:
        yn = 1.0 - yn
    hs = max(_extent_half_span(_rotate_dev(rotate_raw)), float(hs_flat))
    cap = yn / hs if hs > 0.0 else 1.0
    if cap >= 1.0:
        return 255
    floor_norm = min(0.2, _clip01(_cfg("LASER_EXTENT_MIN_SIZE", 0.08)))
    return max(int(floor_norm * 255), int(cap * 255))


def _extent_y_min_raw(band: tuple, invert: bool) -> int:
    """The RAW CH14 value that puts the pattern at the interim y floor
    (0.55 of the band, in UP-normalized terms)."""
    lo, hi = int(band[0]), int(band[1])
    span = hi - lo
    if invert:                    # up = LOW bytes: b <= hi - 0.55*span
        return int(math.floor(hi - _EXTENT_INTERIM_MIN_Y * span))
    return int(math.ceil(lo + _EXTENT_INTERIM_MIN_Y * span))


def extent_apply(rotate_raw: int, group_byte: int, sel_byte: int,
                 size_byte: int, y_raw: int, band: tuple,
                 invert: bool) -> tuple:
    """The whole rule on raw bytes: returns (size_byte, y_raw) after it.

    A parked pattern with NO HEIGHT OF ITS OWN (dev <= tolerance, no spin,
    and a bench class that is not `tall`) passes untouched — a horizontal
    statement cannot dip below its own center. A TALL shape has height at
    every angle including 0, so it never takes that exit: P0-2 is exactly
    the frames where the old rule saw a parked CH10 and stopped looking."""
    rot = _clampi(rotate_raw, 0, 255)
    dev = _rotate_dev(rot)
    hs_flat = _extent_flat_half_span(group_byte, sel_byte)
    if (dev <= _EXTENT_DEV_TOL and rot < 128
            and hs_flat <= _extent_half_span(0.0) + 1e-9):
        return size_byte, y_raw
    if _extent_interim(group_byte, sel_byte):
        size_byte = min(size_byte, int(_EXTENT_INTERIM_SIZE * 255))
        y_floor = _extent_y_min_raw(band, invert)
        if invert:
            y_raw = min(y_raw, y_floor)
        else:
            y_raw = max(y_raw, y_floor)
        # RB's interim PAIR (size <= 0.35 at y >= 0.55) was priced against
        # the SHIPPED table, whose worst half-span is 0.50: 0.55 - 0.50 *
        # 0.35 = +0.38, comfortably inside the band. A bench-measured room
        # can be far deeper — this one measured 1.986 at vertical — and
        # there the same pair puts light 0.09 BELOW the floor the user
        # marked, with CH14 perfectly in band. The interim numbers are a
        # CEILING on an unmeasured pattern, never a licence to ignore the
        # table, so the proportional cap is applied on top, computed from
        # the RAISED y. On the shipped table this line changes no byte
        # (the cap comes back 255); on a measured one it is the floor.
        return (min(size_byte,
                    extent_size_cap(rot, y_raw, band, invert, hs_flat)),
                y_raw)
    cap = extent_size_cap(rot, y_raw, band, invert, hs_flat)
    return min(size_byte, cap), y_raw


# ══════════════════════════════════════════════════════════════════════
# Fixture
# ══════════════════════════════════════════════════════════════════════
@dataclass
class ZQ03251Laser:
    name: str
    universe: int
    addr: int                     # 1-based DMX start channel
    mirror: bool = False          # right unit: X position + rotation invert
    ch: list = field(default_factory=lambda: [0] * _clampi(
        _cfg("LASER_CHANNELS", 16), 16, 512))
    armed: bool = False           # set by DMXShow from ShowFrame each frame
    emit_ok: bool = False         # set by DMXShow: armed, not blackout, master ok
    cal_unlocked: bool = False    # laser_test.py ONLY — opens the safe bands to
                                  # the hardware manual range so they can be
                                  # measured. Show code must never set this.
    # The AUTHORED pattern size (0..1) behind the extent rule: geometry
    # setters recompute CH8 from this, so a cap applied early in a frame
    # relaxes again once pos() raises the pattern — setter order cannot
    # latch a stale clamp.
    _size_req: float = field(default=0.0, repr=False)

    # ── Channel indices (0-based within this fixture) ─────────────────
    SWITCH, COLOR, FLOW, GROUP = 0, 1, 2, 3
    PATTERN, DYN, DYN_SPEED, SIZE = 4, 5, 6, 7
    SCALE, ROTATE, XFLIP, YFLIP = 8, 9, 10, 11
    POS_X, POS_Y, WAVE, DRAW = 12, 13, 14, 15
    # Every channel whose upper range is a SPEED — re-capped at blit time.
    SPEED_CHANNELS = (FLOW, DYN_SPEED, SCALE, ROTATE, POS_X, WAVE)
    ON_VALUE = 235                # CH1: 10-255 = on; sit clear of both edges

    def __post_init__(self) -> None:
        want = _clampi(_cfg("LASER_CHANNELS", 16), 16, 512)
        if len(self.ch) < want:   # a short list would make the gates index-error
            self.ch.extend([0] * (want - len(self.ch)))

    # ── Frame protocol ────────────────────────────────────────────────
    def reset_defaults(self) -> None:
        """ALL 16 channels to 0 — CH1 = 0 means dark. Called each frame before
        the cue renders, exactly like MovingHead.reset_defaults()."""
        for i in range(len(self.ch)):
            self.ch[i] = 0
        self._size_req = 0.0

    def _apply_extent(self) -> None:
        """The EXTENT RULE, setter side (CHOREOGRAPHY 8.5): CH8 recomputed
        from the AUTHORED size against the current rotation + pattern +
        height (and, for unmeasured rotated patterns, CH14 raised to the
        interim floor). Called from every setter that moves any of its
        inputs; blit() re-asserts the same rule on the way out so raw pokes
        cannot escape either."""
        if self.cal_unlocked:
            # Bench escape hatch, same doctrine as the Y band: laser_test's
            # 'extent' session must be able to COMMAND the geometry the rule
            # forbids, or the rule's table can never be measured. Show code
            # never sets cal_unlocked.
            self.ch[self.SIZE] = int(_clip01(self._size_req) * 255)
            return
        size_b, y_b = extent_apply(
            self.ch[self.ROTATE], self.ch[self.GROUP], self.ch[self.PATTERN],
            int(_clip01(self._size_req) * 255), self.ch[self.POS_Y],
            _y_band(self.cal_unlocked), bool(_cfg("LASER_Y_INVERT", False)))
        self.ch[self.SIZE] = size_b
        self.ch[self.POS_Y] = y_b

    def set_gate(self, armed: bool, blackout: bool = False,
                 master: float = 1.0) -> None:
        """DMXShow calls this once per frame from the ShowFrame. BOTH `armed`
        and `emit_ok` must survive for blit() to pass CH1 through, so every
        failure mode (missing field, bad master, exception upstream) is dark."""
        try:
            m = float(master)
        except (TypeError, ValueError):
            m = 0.0
        live = bool(armed) and not bool(blackout)
        self.armed = live
        self.emit_ok = live and m >= _MASTER_MIN

    # ── Emission (CH1) ────────────────────────────────────────────────
    def on(self, emitting: bool = True) -> None:
        """CH1 = ON_VALUE iff the cue asked AND this fixture is cleared to emit."""
        self.ch[self.SWITCH] = self.ON_VALUE if (emitting and self.emit_ok) else 0

    # Integrated gate phase (see strobe): survives rate changes smoothly.
    _sphase = 0.0
    _stime = -1.0

    # ── G1 edge ledger (see _EDGE_MAX_HZ_HARD) ────────────────────────
    # Class-level defaults so no constructor signature changes: every one
    # of these is replaced by an instance attribute the first time blit()
    # or gate_pulse() touches it.
    _wire_sw = 0                  # the CH1 byte the WIRE last carried
    _frame_n = 0                  # blit() calls == DMX frames, monotonic
    _last_rise_n = -1 << 30       # frame index of the last 0 -> ON edge
    _rise_hist = None             # frame indices of the last second's RISES
    _gp_left = 0                  # gate_pulse dark FRAMES still to serve
    _gp_t0 = -1e9                 # last accepted gate_pulse arm time
    edge_refused = 0              # rising edges the ceiling refused (metered)
    gate_refused = 0              # gate_pulse() calls the ceiling refused

    def _edge_max_hz(self) -> float:
        """The CH1 gate-CYCLE ceiling in Hz. 10 Hz is the photosensitivity
        house rule: hard-coded exactly like strobe()'s, so config
        (LASER_EDGE_MAX_HZ) may only ever SLOW the gate down."""
        try:
            v = float(_cfg("LASER_EDGE_MAX_HZ", _EDGE_MAX_HZ_HARD))
        except (TypeError, ValueError):
            v = _EDGE_MAX_HZ_HARD
        if v != v:                                   # NaN
            v = _EDGE_MAX_HZ_HARD
        return max(0.5, min(v, _EDGE_MAX_HZ_HARD))

    def _fps(self) -> float:
        """Frames per second on this path — blit() is called once per DMX
        frame, so the edge dwell is counted in frames and converted here."""
        try:
            f = float(_cfg("DMX_FPS", 40))
        except (TypeError, ValueError):
            f = 40.0
        if f != f:
            f = 40.0
        return max(1.0, min(240.0, f))

    def _gate_edge(self, want: int, n: int) -> int:
        """G1: the structural CH1 edge-rate limiter, applied at the wire.

        Returns the byte that may actually go out this frame.

        The quantity being limited is the GATE CYCLE rate — how many times
        a second the beam turns back on — because that is what the
        photosensitivity rule is about, and it is what "10 Hz" names. So
        the ledger counts RISES: a rising edge passes only if (a) at least
        one full gate period has elapsed since the last rise and (b) fewer
        than hz rises sit inside the trailing one-second window.

        Falling edges always pass and are never counted. Darkness must
        never be delayed, whatever asked for it — a panic, an authored
        kill and a lost gate all have to land on the next frame. (The
        arithmetic consequence is that a closed 1 s window can hold up to
        2*hz + 1 EDGES: hz cycles plus one boundary half-cycle. That is 10
        gate cycles per second either way.)

        Both tests are counted in DMX FRAMES, not wall time: blit() is one
        frame by construction, so the ceiling holds on a stalled thread, on
        a bench tool running at its own cadence, and on a cue hand-rolling
        per-frame on() calls."""
        prev = self._wire_sw
        if want == prev:
            return want
        if not want:
            return want                       # dark is never delayed
        hist = self._rise_hist
        if hist is None:
            hist = self._rise_hist = []
        hz, fps = self._edge_max_hz(), self._fps()
        win = max(1, int(round(fps)))
        while hist and n - hist[0] >= win:
            hist.pop(0)
        rise_gap = max(1, int(math.ceil(fps / hz)))
        if (n - self._last_rise_n) < rise_gap or len(hist) >= int(hz):
            self.edge_refused += 1
            return prev
        self._last_rise_n = n
        hist.append(n)
        return want

    def gate_pulse(self, ms: float, now: float) -> bool:
        """T3 GATE CHOP / P3 blackout stab: a DARK window of `ms` on CH1
        with every other channel held, so the pattern returns identically.

        This is the sanctioned per-note darkness path (the other one is
        strobe(); per-frame on() toggling is what gap G1 was about). The
        window is floored at the 2-frame authoring minimum, capped at the
        burst ceiling, and rate-limited to one pulse per gate period —
        a refused pulse returns False and darkens NOTHING, so the caller
        can degrade to a size stab (RL-BRIEF §4.4.5) instead of losing the
        note. Per-unit darkness is this call on one unit: there is no
        per-unit arm or dim and none is invented.

        The window is served in DMX FRAMES, not wall seconds. blit() is one
        frame by construction, so a 75 ms stab is 3 frames whether it is
        rendered live at 40 fps, replayed by the gate's offline sim faster
        than real time, or stepped by hand at the bench — the same reason
        the edge ledger counts frames. `now` is only the caller's clock for
        the inter-pulse rate limit, so it never has to agree with anything
        blit() can see."""
        try:
            dur = float(ms) / 1000.0
            t = float(now)
        except (TypeError, ValueError):
            return False
        if dur != dur or t != t:                     # NaN
            return False
        lo = max(2.0 / self._fps(),
                 max(0.0, float(_cfg("LASER_GATE_PULSE_MIN_MS", 50.0))) / 1000.0)
        hi = max(lo, float(_cfg("LASER_GATE_PULSE_MAX_MS", 500.0)) / 1000.0)
        dur = min(max(dur, lo), hi)
        if self._gp_left > 0:                        # one already running
            return True
        if t - self._gp_t0 < 1.0 / self._edge_max_hz():
            self.gate_refused += 1
            return False
        self._gp_t0 = t
        self._gp_left = max(2, int(round(dur * self._fps())))
        return True

    def gate_pulse_active(self) -> bool:
        """True while a gate_pulse() dark window still has frames to serve."""
        return self._gp_left > 0

    def wire_switch(self) -> int:
        """The CH1 byte the last blit() actually put on the wire. ch[SWITCH]
        is the REQUEST; this is the fact (they differ for exactly one frame
        when the edge ceiling refuses a rise)."""
        return int(self._wire_sw)

    def strobe(self, hz: float, now: float) -> bool:
        """Gate-strobe CH1 at `hz` (capped at LASER_STROBE_MAX_HZ). Phase is
        INTEGRATED from the timestamps rather than read as (now * hz) % 1:
        with an absolute-phase gate, any rate change (a BPM wobble reaching a
        beat-derived gate rate) teleports the phase by now·Δhz — at a wall
        clock hundreds of kiloseconds in, that is a coin flip per frame, and
        a flapping grid made CH1 chatter at 10+ edges/s. Integration bends
        the gate instead. A gap of more than a second re-anchors ON (a fresh
        gate starts with light — it is an arrival). Still immune to jitter
        and to frames the consumer never sees. Returns whether this frame is
        an ON frame."""
        try:
            rate = float(hz)
        except (TypeError, ValueError):
            rate = 0.0
        try:
            cap = float(_cfg("LASER_STROBE_MAX_HZ", 8.0))
        except (TypeError, ValueError):
            cap = 8.0
        # 10 Hz is the photosensitivity house rule — a hard ceiling, not a
        # config suggestion. Config may only slow the strobe down.
        rate = max(0.0, min(rate, max(0.0, cap), 10.0))
        if rate <= 0.0:
            self.on(True)
            return True
        try:
            t = float(now)
        except (TypeError, ValueError):
            t = 0.0
        if self._stime < 0.0 or t < self._stime or t - self._stime > 1.0:
            self._sphase = 0.0
        else:
            self._sphase = (self._sphase + (t - self._stime) * rate) % 1.0
        self._stime = t
        emit = self._sphase < 0.5
        self.on(emit)
        return emit

    # ── Colour / pattern ──────────────────────────────────────────────
    def color(self, ch2: int, flow: int = 0) -> None:
        """CH2 colour band (raw, see the personality table) + CH3 flow speed.
        CH3's 128-255 half is reverse flow — still a speed field, so capped."""
        self.ch[self.COLOR] = _clampi(ch2, 0, 255)
        self.ch[self.FLOW] = _clampi(flow, 0, _speed_cap())

    def pattern(self, group: str, sel: float) -> None:
        """CH4 graphics group (geo|edge|dots|anim1|anim2, written at the band
        centre) + CH5 pattern select as 0..1 across that group. The extent
        rule re-applies: the pattern identity decides which regime (verified
        table vs the interim caps) the current rotation falls under."""
        lo, hi = GROUP_BANDS.get(str(group).lower(), GROUP_BANDS["geo"])
        self.ch[self.GROUP] = (lo + hi) // 2
        self.ch[self.PATTERN] = int(_clip01(sel) * 255)
        self._apply_extent()

    def size(self, v: float) -> None:
        """CH8 manual pattern size 0..1 (not a speed field — no speed cap;
        the EXTENT RULE may lower the written byte against the current
        rotation + height, and re-relaxes if a later pos() lifts the pattern)."""
        self._size_req = _clip01(v)
        self._apply_extent()

    def dynamics(self, sel: int = 0, speed: float = 0.0) -> None:
        """CH6 built-in dynamic (0-1 = none) + CH7 its speed, speed-capped."""
        self.ch[self.DYN] = _clampi(sel, 0, 255)
        self.ch[self.DYN_SPEED] = _clampi(int(_clip01(speed) * 255), 0, _speed_cap())

    # ── Geometry ──────────────────────────────────────────────────────
    def rotate_angle(self, v: float) -> None:
        """Static rotation, 0..1 across CH10's 0-127 angle band. The mirrored
        unit takes the COMPLEMENT so a pair reads symmetric — 127-v, or
        (127-v) % 127 once the bench has answered which way the right unit
        is hung (see _r_angle_wrap)."""
        raw = int(_clip01(v) * 127)
        if self.mirror:
            raw = (127 - raw) % 127 if _r_angle_wrap() else 127 - raw
        self.ch[self.ROTATE] = raw
        self._apply_extent()

    def rotate_speed(self, v: float, ccw: bool = False) -> None:
        """Continuous spin, 0..1 into CH10's CW (128-191) / CCW (192-255) bands,
        speed-capped. The mirrored unit flips direction, so L and R
        counter-rotate by construction. v <= 0 parks the angle at 0."""
        v = _clip01(v)
        if v <= 0.0:
            self.ch[self.ROTATE] = 0
            self._apply_extent()
            return
        if self.mirror:
            ccw = not ccw
        # base + 0..63 offset inside the band; _cap_rotate applies the speed
        # cap to the OFFSET so the cap can never change direction (see there).
        base = 192 if ccw else 128
        self.ch[self.ROTATE] = _cap_rotate(base + int(v * 63))
        self._apply_extent()

    def xflip(self, v: float) -> None:
        """CH11 flip POSITION only, 0..1 across the allowed band. This channel
        tilts the fan out of plane — i.e. it is the one that could aim output
        downward — so the band defaults to [0, 0] until the bench says otherwise."""
        lo, hi = _xflip_band(self.cal_unlocked)
        self.ch[self.XFLIP] = _clampi(lo + int(_clip01(v) * (hi - lo)), lo, hi)

    def yflip(self, v: float) -> None:
        """CH12 horizontal flip position (0-127); harmless axis, still position
        mode only so we never hand the fixture a free-running flip."""
        self.ch[self.YFLIP] = _clampi(int(_clip01(v) * 127), 0, 127)

    def pos(self, x: float, y: float) -> None:
        """Manual position only. x 0..1 across CH13's 0-127 band (mirrored on
        the right unit); y 0..1 across the calibrated CH14 safe band, with
        LASER_Y_INVERT applied so 1.0 always means UP. The 128-255 auto-move
        ranges of both channels are never written."""
        xr = int(_clip01(x) * 127)
        if self.mirror:
            xr = 127 - xr
        self.ch[self.POS_X] = xr
        self.ch[self.POS_Y] = self._y_raw(y)
        self._apply_extent()

    def _y_raw(self, y: float) -> int:
        y = _clip01(y)
        if bool(_cfg("LASER_Y_INVERT", False)):
            y = 1.0 - y
        lo, hi = _y_band(self.cal_unlocked)
        return _clampi(lo + int(round(y * (hi - lo))), lo, hi)

    def set_y_raw(self, v: int) -> None:
        """Bench only: raw CH14, clamped to whatever band is currently allowed
        (laser_test.py opens it via cal_unlocked to FIND the band)."""
        lo, hi = _y_band(self.cal_unlocked)
        self.ch[self.POS_Y] = _clampi(v, lo, hi)
        self._apply_extent()

    def wave(self, v: float) -> None:
        """CH15 X wave: 0 = none, else the amplitude+speed gears, speed-capped."""
        v = _clip01(v)
        if v <= 0.0:
            self.ch[self.WAVE] = 0
            return
        self.ch[self.WAVE] = _clampi(10 + int(v * 245), 10, _speed_cap())

    def draw(self, v: int) -> None:
        """CH16 gradual-drawing band value, raw (0-1 = none)."""
        self.ch[self.DRAW] = _clampi(v, 0, 255)

    # ── Output — the final gate ───────────────────────────────────────
    def blit(self, buffers: dict) -> None:
        """Write our 16 channels into the universe buffer at addr (1-based) and
        re-assert every invariant on the way out: CH1 dies unless this fixture
        is armed AND cleared to emit, CH11/CH12/CH13/CH14 are re-clamped into
        their manual-only bands, CH4/CH6/CH9 are held out of their banned
        bands, the CH1 edge rate is capped and every speed channel is
        re-capped. Setters already do this; doing it again here means a raw
        ch[] poke — from a cue, a bench tool, or a future bug — still cannot
        escape the envelope.

        This is also the frame tick for the two CH1 ledgers (the gate_pulse
        window and the G1 edge ceiling): blit() is called exactly once per
        DMX frame by every caller there is, so counting frames here needs no
        clock and cannot be fooled by a stalled thread, an offline sim
        running faster than real time, or a bench tool at its own cadence."""
        buf = buffers.get(self.universe)
        if buf is None:
            return
        out = [_clampi(c, 0, 255) for c in self.ch]
        # ── CH1: the gate, the pulse window, then the G1 edge ceiling ──
        # CH1 is BINARY by design (RL-fixture-envelope §2.1): 0 or ON_VALUE.
        # Normalising here makes "CH1 in {0, 235}" a structural fact rather
        # than a convention every writer has to remember.
        want = self.ON_VALUE if out[self.SWITCH] > 0 else 0
        if not (self.armed and self.emit_ok):
            want = 0
        elif self._gp_left > 0:
            self._gp_left -= 1
            want = 0                          # gate_pulse() dark window
        self._frame_n = n = self._frame_n + 1
        want = self._gate_edge(want, n)
        self._wire_sw = want
        out[self.SWITCH] = want
        ylo, yhi = _y_band(self.cal_unlocked)
        out[self.POS_Y] = _clampi(out[self.POS_Y], ylo, yhi)
        xlo, xhi = _xflip_band(self.cal_unlocked)
        out[self.XFLIP] = _clampi(out[self.XFLIP], xlo, xhi)
        # ── G2 CLOSURE (RL-fixture-envelope §2.5) ─────────────────────
        # CH13 and CH12 were prevented by their SETTERS only: a raw poke of
        # ch[POS_X] = 200 survived as a legal AUTO-MOVE SPEED (the fixture
        # pans the pattern by itself), and ch[YFLIP] = 200 as a free-running
        # flip. Both are position-mode-only channels, so both are re-clamped
        # here exactly the way CH14 and CH11 already were. CH6/CH7 built-in
        # dynamics, CH9 auto-scaling and CH4's anim-clipart groups are
        # contract-BANNED (SHOW_ARCHITECTURE §0.1 invariants); they had no
        # wire-side gate at all, so a hand-written primitive could reach the
        # fixture's own show. Now nothing can.
        out[self.POS_X] = _clampi(out[self.POS_X], 0, 127)
        out[self.YFLIP] = _clampi(out[self.YFLIP], 0, 127)
        out[self.DYN] = _clampi(out[self.DYN], 0, 1)
        out[self.SCALE] = 0
        out[self.GROUP] = _clampi(out[self.GROUP], 0, 191)
        cap = _speed_cap()
        for i in self.SPEED_CHANNELS:
            if i == self.ROTATE:
                # CH10 is banded (angle / CW / CCW): cap the in-band offset,
                # never the raw byte, or the cap itself flips direction.
                out[i] = _cap_rotate(out[i])
            elif out[i] > cap:
                out[i] = cap
        # EXTENT RULE, wire side (CHOREOGRAPHY 8.5): re-derived from the
        # clamped output bytes, so a raw ch[] poke that skipped the setters
        # still cannot put a rotated pattern's lowest extent under the floor.
        # cal_unlocked is the bench's measuring hatch, exactly like the band.
        if not self.cal_unlocked:
            out[self.SIZE], out[self.POS_Y] = extent_apply(
                out[self.ROTATE], out[self.GROUP], out[self.PATTERN],
                out[self.SIZE], out[self.POS_Y], (ylo, yhi),
                bool(_cfg("LASER_Y_INVERT", False)))
        start = self.addr - 1
        end = min(start + len(out), len(buf))     # a bad patch address must not
        if start < 0 or end <= start:             # grow the universe buffer and
            return                                # change the packet length
        buf[start:end] = bytes(out[:end - start])


def load_lasers() -> list[ZQ03251Laser]:
    """Build the laser list from the config patch table. cfg.DMX_LASERS is a
    wave-2 key; until it lands we use the contract's patch (450 / 470 on
    universe 0, right unit mirrored)."""
    rows = _cfg("DMX_LASERS", _DEFAULT_LASERS) or []
    lasers: list[ZQ03251Laser] = []
    for row in rows:
        try:
            name, universe, addr = row[0], int(row[1]), int(row[2])
            mirror = bool(row[3]) if len(row) > 3 else False
        except (TypeError, ValueError, IndexError, KeyError):
            log.warning("Bad DMX_LASERS row %r - skipped", row)
            continue
        lasers.append(ZQ03251Laser(name=str(name), universe=universe,
                                   addr=addr, mirror=mirror))
    return lasers


# ══════════════════════════════════════════════════════════════════════
# Cues — the laser half of the cue list
# ══════════════════════════════════════════════════════════════════════
def _frame(ctx, attr: str, default):
    """Read one ShowFrame field defensively: ctx.show may be absent (bench
    tools, early frames) and fields may be None."""
    show = getattr(ctx, "show", None)
    if show is None:
        return default
    v = getattr(show, attr, default)
    return default if v is None else v


def _lasers(ctx) -> list:
    return getattr(ctx, "lasers", None) or []


# ══════════════════════════════════════════════════════════════════════
# PER-UNIT ADDRESSING + ROOM SPACE (RL-fixture-envelope §6.3, §4.4.3)
# ══════════════════════════════════════════════════════════════════════
# Every one of the 15 legacy cues writes IDENTICAL values to both units and
# lets `mirror=True` on the right unit make the pair symmetric inside the
# setters. That is free and correct for symmetric looks and useless for
# everything else — call-and-response, canon, solo, an L/R colour split.
#
# The trap the envelope names: `mirror` is applied INSIDE the setters, so
# per-unit authoring still happens in MIRROR SPACE — `right.pos(0.20, y)`
# puts CH13 at 127-25 = 102, i.e. visually x ~ 0.80. The helpers below are
# the ROOM-SPACE door (0 = house left, 1 = house right, whatever the patch
# says): an author writes "left beam at x=0.3" and the mirror flag is
# handled for them. Y is NOT mirrored by the fixture and is not mirrored
# here — a flyover is already in unison on both units, which is correct.
#
# The legacy cues keep the mirror-space path untouched; the authored cue is
# the only caller of these.
def _lr(ctx) -> tuple:
    """(left, right) — per-unit authoring for L/R interplay. Either entry is
    None when the patch is short, so a one-laser rig degrades to solo_L
    instead of index-erroring."""
    ls = _lasers(ctx)
    return (ls[0] if ls else None, ls[1] if len(ls) > 1 else None)


def room_x(las, x_room: float) -> float:
    """ROOM x (0 = house left, 1 = house right) -> the value to hand pos()."""
    x = _clip01(x_room)
    return (1.0 - x) if getattr(las, "mirror", False) else x


def room_angle(las, a_room: float) -> float:
    """ROOM rotation (0..1 across CH10's 0-127 angle band) -> rotate_angle()."""
    a = _clip01(a_room)
    return (1.0 - a) if getattr(las, "mirror", False) else a


def room_ccw(las, ccw: bool) -> bool:
    """ROOM spin direction -> rotate_speed()'s ccw (the mirror flips it)."""
    return (not bool(ccw)) if getattr(las, "mirror", False) else bool(ccw)


def pos_room(las, x_room: float, y: float) -> None:
    """pos() in room space. y is untouched: the fixture does not mirror it."""
    las.pos(room_x(las, x_room), y)


def angle_room(las, a_room: float) -> None:
    """rotate_angle() in room space (UNISON); pass the mirrored value
    yourself when you want the pair to counter-rotate."""
    las.rotate_angle(room_angle(las, a_room))


def spin_room(las, v: float, ccw: bool = False) -> None:
    """rotate_speed() in room space (UNISON spin, same visual direction)."""
    las.rotate_speed(v, room_ccw(las, ccw))


def preview_extent(size: float, y: float, angle: float, group: str,
                   sel: float, spin: float = 0.0) -> tuple:
    """(rendered_size, rendered_y) for an authored state, WITHOUT touching a
    fixture — the validator's L14 door (RL-BRIEF §4.4.7). Runs the real
    extent_apply() on the real byte formulas, so `|authored - rendered| >
    0.05` is measurable before the show ever renders."""
    lo, hi = GROUP_BANDS.get(str(group).lower(), GROUP_BANDS["geo"])
    grp_b = (lo + hi) // 2
    sel_b = int(_clip01(sel) * 255)
    invert = bool(_cfg("LASER_Y_INVERT", False))
    band = _y_band(False)
    yv = _clip01(y)
    if invert:
        yv = 1.0 - yv
    y_raw = _clampi(band[0] + int(round(yv * (band[1] - band[0]))), band[0],
                    band[1])
    if spin and spin > 0.0:
        rot = _cap_rotate(128 + int(_clip01(spin) * 63))
    else:
        rot = int(_clip01(angle) * 127)
    size_b, y_b = extent_apply(rot, grp_b, sel_b, int(_clip01(size) * 255),
                               y_raw, band, invert)
    span = max(1, band[1] - band[0])
    y_out = (_clampi(y_b, band[0], band[1]) - band[0]) / float(span)
    if invert:
        y_out = 1.0 - y_out
    return size_b / 255.0, y_out


def worst_dev_size_cap(y: float, dev: float = 1.0) -> float:
    """The size an author must write so a rotation sweep does NOT pump
    (RL-fixture-envelope P8 / L14): the proportional table's cap at the
    WORST deviation the move reaches. dev 1.0 = through vertical, which is
    also what any continuous spin costs."""
    band = _y_band(False)
    invert = bool(_cfg("LASER_Y_INVERT", False))
    yv = _clip01(y)
    if invert:
        yv = 1.0 - yv
    y_raw = _clampi(band[0] + int(round(yv * (band[1] - band[0]))), band[0],
                    band[1])
    raw = _clampi(int(round(_clip01(dev) * 90.0 / 180.0 * 127.0)), 0, 127)
    return extent_size_cap(raw, y_raw, band, invert) / 255.0


def _now(ctx) -> float:
    try:
        return float(getattr(ctx, "now", 0.0) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _dt(ctx) -> float:
    """Frame time, clamped like the mover programs': a stalled frame must not
    bill a huge chunk of strobe budget."""
    try:
        return max(0.0, min(0.25, float(getattr(ctx, "dt", 0.0) or 0.0)))
    except (TypeError, ValueError):
        return 0.0


# Genre knobs (SONGBRAIN 5.2). dmx.mover_programs carries the shared fallback
# table and prefers show/profiles.py (team S3) once it lands; a bare laser
# bench that cannot import the mover stack degrades to the v2 neutrals.
_KNOBS_NEUTRAL = dict(halftime=False, wub_follow=False, soft_drop=False,
                      strobe_budget_s=-1.0, strobe_max_hz=10.0)


def _knobs(name: str) -> dict:
    try:
        from .mover_programs import _profile_knobs   # cached over there
        return _profile_knobs(name)
    except Exception:  # noqa: BLE001 — profiles are modulation, never safety
        return _KNOBS_NEUTRAL


def _ctx_knobs(ctx) -> dict:
    return _knobs(str(_frame(ctx, "profile", "default") or "default"))


def _iframe(ctx, attr: str, default: int) -> int:
    """Integer ShowFrame field without the `or` trap (0 is a real value)."""
    try:
        return int(_frame(ctx, attr, default))
    except (TypeError, ValueError):
        return default


# ── Bench pattern tags (config LASER_PATTERN_TAGS; laser_test.py refines) ──
def _tag(name: str, default):
    tags = _cfg("LASER_PATTERN_TAGS", None)
    if isinstance(tags, dict) and name in tags:
        return tags[name]
    return default


def _tag_f(name: str, default: float) -> float:
    try:
        return float(_tag(name, default))
    except (TypeError, ValueError):
        return float(default)


def _r_angle_wrap() -> bool:
    """Does the mirrored unit's ANGLE complement need the 127 wrap?
    (critic P1-1, gate 7.)

    `rotate_angle` mirrors an angle as 127 - raw, so a pair authored FLAT
    under `mirror` renders L CH10 0 and R CH10 127 — and 127 IS 180 degrees
    on this band. That is invisible on a fan, a line, an ellipse, an X or a
    snowflake (all 180-symmetric) and UPSIDE DOWN on an arch, a V, a
    triangle, a star: the shapes the bench wheel just unlocked and the show
    leans on. Under `unison` the same pair renders R CH10 0, so exactly one
    of the two symmetry modes is drawing the right unit inverted — and
    which one is a fact about how the unit is HUNG, not about this code.

    So it is a bench answer, recorded as a tag by laser_recal_wizard's
    `rhead` step (an arch on both units under mirror, then under unison,
    'same way up?'):

      absent / "mirror"   the MIRROR pair is the upright one. Nothing
                          changes — this is the default and what shipped.
      "unison"            the UNISON pair is upright, so the complement of
                          angle 0 has to be 0 as well: (127 - raw) % 127.
                          Byte-neutral for every 180-symmetric shape (127
                          and 0 draw the same picture), and it turns every
                          asymmetric one the right way up.

    Wrong is UGLY, never unsafe: CH10's angle band carries no motion and
    the extent rule prices dev the same either way (dev(0) == dev(127)).
    """
    v = str(_tag("r_unit_rotation_convention", "") or "").strip().lower()
    return v.startswith("unison")


def _circle_sel() -> float:
    """CH5 select (0..1 in the geo group) for the circle/cone pattern —
    a clone-wheel BENCH UNKNOWN; the guess ships, the bench 'circle'
    command replaces it. Wrong is ugly, never unsafe (still a geo select)."""
    return _clip01(_tag_f("circle_sel", 0.28))


def _seg16() -> int:
    """CH2 16-seg band byte (RB2 gradient license). Band CENTRE ships;
    the bench 'segtest' command retunes it if the clone's bands drift.
    Wrong is ugly (blocks instead of gradient), never unsafe — colour
    bytes carry no motion."""
    return _clampi(_tag("seg16_color", SEG16_COLOR), 0, 255)


def _seg32() -> int:
    """CH2 32-seg band byte — the big-statement gradient (size >= 0.7 only,
    see the SEG32_COLOR note). Bench 'segtest' retunes."""
    return _clampi(_tag("seg32_color", SEG32_COLOR), 0, 255)


def _dot_grid_sel() -> float:
    """CH5 select for dot_scan's field. Ships on the ONE field-verified
    dots byte (51 = 0.20); the bench 'dottest'/tags flow may differentiate
    grid vs scatter once the wheel is mapped."""
    return _clip01(_tag_f("dot_grid_sel", 0.20))


def _dot_scatter_sel() -> float:
    """CH5 select for matrix_pop's field — same verified byte until the
    bench tags a distinct scatter pattern (motion differentiates them
    meanwhile, which RB2 prices as acceptable)."""
    return _clip01(_tag_f("dot_scatter_sel", 0.20))


# ══════════════════════════════════════════════════════════════════════
# Coordination law (CHOREOGRAPHY 8.5 / RB): support by default, lead in
# exactly four places, one fast voice, duty + novelty budgets
# ══════════════════════════════════════════════════════════════════════
# The ONLY four places the lasers may LEAD; everything else supports.
LEAD_SLOTS = ("sheet_lift", "scissor_hero", "pillars", "wub_sustain")


class _LaserDuty:
    """The night's coordination-law ledger. Cues MARK (a fast gesture, a lead
    slot) during render; render_cue() COMMITS one frame's marks with the
    frame's dt, so metering rides the one chokepoint DMXShow already uses.
    Module-level on purpose: the night is one night however many cue
    instances render it. Enforcement is at gesture LAUNCH (allow_gesture) and
    hero activation (novelty_ok/spend) — never mid-gesture, so nothing is
    ever cut halfway, and a neutral frame is billed nothing. The v2/v3 cues
    mark nothing, so with no v4 gesture running this ledger observes and
    changes nothing."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.t0 = -1.0
        self.last = -1.0
        self.lit_s = 0.0            # any-emission seconds (observability)
        self.gesture_s = 0.0        # whips / stairs / pops
        self.lead_s = 0.0           # hero-lead seconds
        self.leads_seen: set = set()
        self.events: dict = {}      # novelty budgets: name -> [t, ...]
        self._gesture = False
        self._lead = ""

    # ── marks (cues, during render) ───────────────────────────────────
    def mark_gesture(self) -> None:
        self._gesture = True

    def mark_lead(self, name: str) -> None:
        self._lead = str(name)
        if self._lead:
            self.leads_seen.add(self._lead)

    # ── commit (render_cue, once per frame) ───────────────────────────
    def commit(self, now: float, dt: float, lit: bool) -> None:
        if self.t0 < 0.0 or now < self.t0:
            self.t0 = now
        self.last = max(self.last, now)
        if lit:
            self.lit_s += dt
        if self._gesture:
            self.gesture_s += dt
        if self._lead:
            self.lead_s += dt
        self._gesture, self._lead = False, ""

    # ── the limiter ───────────────────────────────────────────────────
    def elapsed(self) -> float:
        return max(0.0, self.last - self.t0)

    def gesture_duty(self) -> float:
        el = self.elapsed()
        return (self.gesture_s + self.lead_s) / el if el > 0.0 else 0.0

    def allow_gesture(self, now: float) -> bool:
        """May a NEW fast gesture start now? <= LASER_SUPPORT_DUTY_MAX of the
        elapsed night; the first two minutes are grace (nothing to meter)."""
        try:
            cap = float(_cfg("LASER_SUPPORT_DUTY_MAX", 0.30))
        except (TypeError, ValueError):
            cap = 0.30
        if self.elapsed() < 120.0:
            return True
        return self.gesture_duty() <= cap

    def novelty_ok(self, name: str, now: float, limit: int,
                   window_s: float) -> bool:
        ts = [t for t in self.events.get(name, ())
              if 0.0 <= now - t < float(window_s)]
        self.events[name] = ts
        return len(ts) < int(limit)

    def spend(self, name: str, now: float) -> None:
        self.events.setdefault(name, []).append(float(now))

    def last_event(self, name: str):
        ts = self.events.get(name)
        return ts[-1] if ts else None


DUTY = _LaserDuty()


# One-fast-voice watcher: last commanded pose per head, so a LICENSED fast
# lit mover move (a peak/impact rake — no snap flag, just speed) also counts
# as "the movers are talking". Keyed on id(head); heads are long-lived in
# DMXShow, and stale test probes are pruned by age.
_MOVER_WATCH: dict = {}
_MOVER_FAST_ARC_PER_S = 0.55     # above the groove tier = a fast voice


def _head_pt_arc(h):
    """(pan, tilt) in calibrated-arc fractions for either fixture model —
    or the duck-typed floats a test double carries. None = unreadable."""
    try:
        ch = getattr(h, "ch", None)
        if isinstance(ch, list) and hasattr(h, "_read16") \
                and hasattr(h, "_pan_ch"):
            pspan = max(1e-6, abs(float(_cfg("MH_PAN_MAX", 1.0))
                                  - float(_cfg("MH_PAN_MIN", 0.0)))) * 65535.0
            tspan = max(1e-6, abs(float(_cfg("MH_TILT_MAX", 1.0))
                                  - float(_cfg("MH_TILT_MIN", 0.0)))) * 65535.0
            return (h._read16(h._pan_ch()) / pspan,
                    h._read16(h._tilt_ch()) / tspan)
        if isinstance(ch, list) and hasattr(h, "PAN") and hasattr(h, "TILT") \
                and isinstance(getattr(h, "PAN"), int):
            pspan = max(1e-6, abs(float(_cfg("MID_PAN_MAX", 1.0))
                                  - float(_cfg("MID_PAN_MIN", 0.0)))) * 255.0
            tspan = max(1e-6, abs(float(_cfg("MID_TILT_MAX", 1.0))
                                  - float(_cfg("MID_TILT_MIN", 0.0)))) * 255.0
            return ch[h.PAN] / pspan, ch[h.TILT] / tspan
        return float(getattr(h, "pan", 0.5)), float(getattr(h, "tilt", 0.5))
    except Exception:  # noqa: BLE001 — a watcher must never fault a frame
        return None


def _head_dim01(h) -> float:
    try:
        ch = getattr(h, "ch", None)
        if isinstance(ch, list) and hasattr(h, "DIMMER"):
            return ch[h.DIMMER] / 255.0
        return float(getattr(h, "dim", 0.0))
    except Exception:  # noqa: BLE001
        return 0.0


def _movers_held(ctx) -> bool:
    """ONE FAST VOICE: True when the movers are NOT the fast voice right
    now — no head snapped THIS frame (DMXShow renders the mover look before
    the laser cue, and finalize() clears `snap` only after both, so the flag
    is visible right here) and no LIT head is being commanded past the
    groove-tier rate (a licensed 8.1 rake is exactly the fast voice a whip
    must yield to, and it carries no snap flag). A laser-only context has no
    heads and reads held."""
    heads = getattr(ctx, "heads", None) or []
    now = _now(ctx)
    held = True
    for h in heads:
        if getattr(h, "snap", False):
            held = False
        pt = _head_pt_arc(h)
        if pt is None:
            continue
        key = id(h)
        prev = _MOVER_WATCH.get(key)
        if prev is not None and prev[2] == now:
            if prev[3]:
                held = False
            continue                       # same frame: reuse the verdict
        fast = False
        if prev is not None:
            dt = now - prev[2]
            if 1e-4 < dt <= 0.25:
                rate = max(abs(pt[0] - prev[0]), abs(pt[1] - prev[1])) / dt
                fast = rate > _MOVER_FAST_ARC_PER_S and _head_dim01(h) > 0.05
        _MOVER_WATCH[key] = (pt[0], pt[1], now, fast)
        if fast:
            held = False
    if len(_MOVER_WATCH) > 64:             # prune dead test probes
        stale = [k for k, v in _MOVER_WATCH.items() if abs(now - v[2]) > 5.0]
        for k in stale:
            _MOVER_WATCH.pop(k, None)
    return held


def palette_laser(ctx) -> tuple[int, int]:
    """(CH2 colour, CH3 flow) for the frame's palette. show/palettes.py ships in
    this same wave, so the import is lazy and every failure — module missing,
    unknown palette, malformed entry — falls back to plain white."""
    name = _frame(ctx, "palette", "")
    try:
        from show.palettes import PALETTES          # lazy: same-wave module
        p = PALETTES.get(name)
        if p is None:
            return _FALLBACK_COLOR, _FALLBACK_FLOW
        return (_clampi(getattr(p, "laser_color", _FALLBACK_COLOR), 0, 255),
                _clampi(getattr(p, "laser_color_flow", _FALLBACK_FLOW), 0, 255))
    except Exception:      # noqa: BLE001 — palettes are decoration, never safety
        return _FALLBACK_COLOR, _FALLBACK_FLOW


def _beat_s(ctx) -> float:
    """One musical beat, in seconds: 60/bpm when the grid is trusted, else the
    0.5 s house guess (~120 BPM). This is the length of the dark gap that makes
    a phrase-boundary statement change read as an ARRIVAL (CHOREOGRAPHY 4)."""
    if bool(_frame(ctx, "beat_reliable", False)):
        try:
            bpm = float(_frame(ctx, "bpm", 0.0) or 0.0)
        except (TypeError, ValueError):
            bpm = 0.0
        if bpm > 0.0:
            return 60.0 / bpm
    return 0.5


# Send-ahead for this surface: the lasers ride the SAME Art-Net/DMX512 frame
# as the movers, so they inherit the same ~52 ms of transport (R1 put the laser
# path at +72..78 ms end to end). The consumer's own frame quantization is NOT
# in here — accent_due adds half of its own measured poll period.
LASER_BEAT_LEAD_S = float(getattr(cfg, "LASER_BEAT_LEAD_S", 0.052))
# Longest call gap still treated as "our cadence" when accent_due measures its
# own poll period: 0.25 s = 4 fps, slower than any surface the show runs.
_ACCENT_GAP_MAX_S = 0.25


def _bar_index(ctx) -> int:
    """Which bar we are in: every 4th trusted beat, every 4th pulse when the
    grid isn't trusted — the same counter authority as LaserCue._steps."""
    if bool(_frame(ctx, "beat_reliable", False)):
        return int(_frame(ctx, "beat_count", 0)) // 4
    return int(_frame(ctx, "pulse_count", 0)) // 4


class LaserCue:
    """Mirrors the mover Scene interface. ctx.lasers is the fixture list,
    ctx.show is the Director's ShowFrame."""
    name = "base"
    label = "Base"
    _seen_beat = -1               # -1 = not yet synced to the counters
    _seen_pulse = -1
    _seen_phrase = -1
    # Accent-gate state (see accent_due).
    _acc_call_t = -1.0
    _acc_period = 0.0
    _acc_target = -1.0
    _acc_sched_t = -1e9
    _acc_seen_beat = -1
    _acc_seen_pulse = -1
    # v3 overlay + budget state (class-level defaults = neutral = v2).
    _ov_dark = False              # the gasp / laser_statement's own gap
    _ov_size = 1.0                # size pop (room_wave / unison_hit answer)
    _sb_used = 0.0                # local per-song strobe metering (seconds)
    _sb_song = ""
    _sb_grant_bar = -10           # soft stop: the bar the last grant landed in

    def enter(self, ctx) -> None:
        """Called once when the cue becomes active."""
        self._sync(ctx)
        # Local strobe meter: the belt under the Director's published
        # per-song budget (frame.strobe_budget_left, the room authority).
        # Reset on activation, mirroring the movers' _init_state: keyed on
        # song_id alone it never reset while UNLOCKED (song_id None reads
        # back as "", identical to the class default), so a handful of
        # unlocked drops exhausted it permanently and drop_burst rendered a
        # steady beam instead of the gate strobe for the rest of the night.
        self._sb_used = 0.0
        self._sb_song = str(_frame(ctx, "song_id", "") or "")
        self._sb_grant_bar = -10

    # ── v3 overlays (SONGBRAIN 5.5) — call once at the top of render() ──
    def _overlay(self, ctx) -> None:
        """Ceremony gasp + the laser's voice in the moment vocabulary, off
        the room-shared frame.moment/moment_t0. Self-expiring; neutral (no
        Director, no moment) leaves both fields at their v2 defaults."""
        self._ov_dark = False
        self._ov_size = 1.0
        name = str(_frame(ctx, "moment", "") or "")
        if not name:
            return
        beat = _beat_s(ctx)
        t0 = float(_frame(ctx, "moment_t0", 0.0) or 0.0)
        age = _now(ctx) - t0 if t0 > 0.0 else -1.0
        if name == "gasp":
            # THE GASP: every surface dark for one beat before the slam.
            self._ov_dark = 0.0 <= age < beat
        elif name == "laser_statement":
            # Everyone else holds; WE take a 1-beat dark gap and re-arrive
            # a size bigger — the gap is what makes the arrival read
            # (CHOREOGRAPHY 4). Expires after 2 more beats.
            if 0.0 <= age < beat:
                self._ov_dark = True
            elif age < 3.0 * beat:
                self._ov_size = 1.15
        elif name == "room_wave":
            # The wavefront's last stop on the depth axis: the size pop
            # answers the floor line's crest (R4 3d), then expires.
            bar = 4.0 * beat
            if 1.75 * bar <= age < 2.0 * bar:
                self._ov_size = 1.15
        elif name == "unison_hit":
            if 0.0 <= age < beat:
                self._ov_size = 1.12
        elif name == "re_hit":
            # RD R2c: the 1-bar re-hit accent — the beams answer the heads'
            # white pop by re-arriving a size bigger for the first beat.
            if 0.0 <= age < beat:
                self._ov_size = 1.15

    def _size_fx(self, v: float) -> float:
        """Overlay-scaled pattern size — bit-identical when neutral."""
        return v if self._ov_size == 1.0 else _clip01(v * self._ov_size)

    def _strobe_grant(self, ctx, hz: float) -> float:
        """Every WANTED gate-strobe walks through here once per frame: the
        profile's Hz cap, the Director's published remaining budget
        (frame.strobe_budget_left) and the local per-song meter against the
        profile's own budget — 'cap locally regardless'. The structural caps
        (LASER_STROBE_MAX_HZ, the 10 Hz house rule) stay inside the fixture
        and always win. Neutral = the rate untouched = v2."""
        if hz <= 0.0:
            return 0.0
        # v4 (BUSKING §1.9): the operator's STROBE-RATE scales the AUTHORED
        # rate on its way in; every cap below is untouched and still wins.
        try:
            hz *= max(0.0, float(_frame(ctx, "strobe_rate", 1.0)))
        except (TypeError, ValueError):
            pass
        if hz <= 0.0:
            return 0.0
        k = _ctx_knobs(ctx)
        try:
            hz = min(hz, float(k.get("strobe_max_hz", 10.0)))
        except (TypeError, ValueError):
            pass
        try:
            left = float(_frame(ctx, "strobe_budget_left", -1.0))
        except (TypeError, ValueError):
            left = -1.0
        if 0.0 <= left < 1e-3:
            # Director says the song's budget is spent. SOFT stop: a strobe
            # already granted this bar finishes its bar (a hard mid-gesture
            # cut reads as a fault); nothing new starts.
            if self._sb_grant_bar != _bar_index(ctx):
                return 0.0
        try:
            budget = float(k.get("strobe_budget_s", -1.0))
        except (TypeError, ValueError):
            budget = -1.0
        if budget >= 0.0:
            song = str(_frame(ctx, "song_id", "") or "")
            if song != self._sb_song:
                self._sb_song, self._sb_used = song, 0.0
            if self._sb_used >= budget:
                return 0.0
            self._sb_used += _dt(ctx)
        self._sb_grant_bar = _bar_index(ctx)
        return hz

    # ── M2 BEAM WHIP (CHOREOGRAPHY 8.5) — the room's ONLY sub-second
    # position gesture; the lasers own it because their galvos have no slew
    # limit. One eased pos() sweep over exactly one beat, then one beat of
    # darkness (the gap that makes the resumed statement an arrival). ──────
    _whip_t0 = -1e9
    _whip_phrase = -1
    # M9 beam-stairs state (fills only; shared so beat_step and drop_burst
    # step the same ladder math).
    _stair_k = 0
    _stair_t = -1e9
    _stair_half = True
    # M6 write-on arrival state.
    _draw_until = -1e9
    _stmt_n = 0
    # M11 yflip jump-cut state.
    _yf = False

    def _whip_start(self, ctx) -> bool:
        """Launch the whip IF the coordination law allows it right now:
        ONE FAST VOICE (no mover snapped this frame), the duty budget has
        room, and no whip is already in flight. Returns True on launch."""
        now = _now(ctx)
        if now - self._whip_t0 < 2.0 * _beat_s(ctx):
            return False
        if not _movers_held(ctx):
            return False
        if not DUTY.allow_gesture(now):
            return False
        self._whip_t0 = now
        return True

    def _whip_render(self, ctx) -> bool:
        """Render the whip if one is in flight; True when it owned the frame.
        Phase 1 (one beat): the eased CH13 sweep, mirrored so L/R whip toward
        each other and cross at center on the half-beat. Phase 2 (one beat):
        dark — the exit gap. A mover snap landing mid-sweep yields the frame
        the ONE-FAST-VOICE way: the whip cuts straight to its dark beat."""
        now = _now(ctx)
        beat = _beat_s(ctx)
        age = now - self._whip_t0
        if not 0.0 <= age < 2.0 * beat:
            return False
        if age < beat and not _movers_held(ctx):
            self._whip_t0 = now - beat          # jump to the dark phase
            age = beat
        DUTY.mark_gesture()
        if age >= beat:
            for las in _lasers(ctx):
                las.on(False)
            return True
        t = age / beat
        e = t * t * (3.0 - 2.0 * t)             # eased, felt not switched
        lo = _clip01(_tag_f("whip_x_lo", 0.15))
        hi = _clip01(_tag_f("whip_x_hi", 0.85))
        color, _flow = palette_laser(ctx)
        for las in _lasers(ctx):
            las.color(color, 0)
            las.pattern("edge", 0.20)
            las.size(self._size_fx(0.45))
            las.rotate_angle(0.06)
            las.pos(lo + (hi - lo) * e, 0.70)
            las.wave(0.0)
            las.on(not self._ov_dark)
        return True

    def _stairs_render(self, ctx, now: float) -> None:
        """M9 BEAM STAIRS — the honest chase approximation, fills only: the
        whole fan JUMPS through 8 X positions over one bar (a step per
        half-beat), mirror making L/R converge. Callers gate deployment
        (fill bars, movers holding); this only renders the ladder."""
        DUTY.mark_gesture()
        beat = _beat_s(ctx)
        if self.accent_due(now, getattr(ctx, "show", None), LASER_BEAT_LEAD_S):
            self._stair_k += 1
            self._stair_t = now
            self._stair_half = False
        elif not self._stair_half and now - self._stair_t >= 0.5 * beat:
            self._stair_k += 1
            self._stair_half = True
        x = 0.2 + 0.6 * ((self._stair_k % 8) / 7.0)
        color, _flow = palette_laser(ctx)
        for las in _lasers(ctx):
            las.color(color, 0)
            las.pattern("edge", 0.20)
            las.size(self._size_fx(0.45))
            las.rotate_angle(0.06)
            las.pos(x, 0.70)
            las.wave(0.0)
            las.on(not self._ov_dark)

    def _writeon_arm(self, ctx, dark_until: float) -> None:
        """M6 WRITE-ON: every SECOND statement change re-arrives by drawing
        itself into the air (CH16 manual band over 2 beats) instead of
        popping — alternating keeps it special. Call at the statement
        change, alongside the 1-beat dark gap."""
        self._stmt_n += 1
        if self._stmt_n % 2 == 1:
            self._draw_until = dark_until + 2.0 * _beat_s(ctx)
        else:
            self._draw_until = -1e9

    def _draw_byte(self, ctx, now: float) -> int:
        """Current CH16 byte for the write-on: eased through the manual band
        (config-tagged, default 2-63), 0 (= full pattern) outside it."""
        if now >= self._draw_until:
            return 0
        lo = _clampi(_tag("draw_manual_lo", 2), 0, 255)
        hi = _clampi(_tag("draw_manual_hi", 63), lo, 255)
        span = 2.0 * _beat_s(ctx)
        t = _clip01(1.0 - (self._draw_until - now) / span)
        e = t * t * (3.0 - 2.0 * t)
        return lo + int(e * (hi - lo))

    def _yflip_flip(self) -> None:
        """M11 YFLIP JUMP CUT: instant L/R mirror of the held pattern — an
        editorial cut costing zero motion and zero budget. Gated on the
        bench tag so an unclean clone flip stays parked."""
        if bool(_tag("yflip_clean", True)):
            self._yf = not self._yf

    def render(self, ctx) -> None:
        raise NotImplementedError

    # ── Event edges: counter deltas, never one-frame flags ────────────
    def _sync(self, ctx) -> None:
        self._seen_beat = int(_frame(ctx, "beat_count", 0))
        self._seen_pulse = int(_frame(ctx, "pulse_count", 0))
        self._seen_phrase = int(_frame(ctx, "phrase_count", 0))
        self._acc_call_t = -1.0
        self._acc_period = 0.0
        self._acc_target = -1.0
        self._acc_sched_t = -1e9
        self._acc_seen_beat = -1
        self._acc_seen_pulse = -1

    # ── Scheduled beat accents (SONGBRAIN 1.2) ────────────────────────
    def accent_due(self, now: float, frame, lead_s: float = 0.0) -> bool:
        """True on the ONE call that should carry this grid beat's accent.

        SCHEDULED path — a ShowFrame with `beat_lead_ok`: the accent is issued
        on the poll NEAREST `next_beat_t - lead_s`, latched per grid beat so
        one beat fires exactly once however fast we are called. "Nearest", not
        "the first poll at or after": a consumer running at F Hz can only land
        within 1/(2F) of any instant, so firing on the first poll PAST the
        target is systematically half a frame late. The half-frame term comes
        from this helper's OWN observed call interval, so one config lead per
        surface stays correct at 20, 40, 50 and 72 fps alike.

        FALLBACK — no grid trust, no eta, no Director: exactly the v2 counter
        edge `_steps` implements, so every anticipatory behaviour degrades to
        reactive behaviour instead of forking. beat_count keeps every phase and
        pattern job it already had (bar index, phrase steps) — only the ACCENT
        moved onto the schedule.
        """
        prev = self._acc_call_t
        self._acc_call_t = now
        if prev > 0.0:
            gap = now - prev
            if 0.0 < gap <= _ACCENT_GAP_MAX_S:
                self._acc_period = (gap if self._acc_period <= 0.0 else
                                    self._acc_period + 0.25 * (gap - self._acc_period))

        bpm = float(getattr(frame, "bpm", 0.0) or 0.0) if frame is not None else 0.0
        beat_s = 60.0 / bpm if bpm > 0.0 else 0.5
        nbt = float(getattr(frame, "next_beat_t", 0.0) or 0.0) if frame is not None else 0.0
        if frame is not None and bool(getattr(frame, "beat_lead_ok", False)) and nbt > 0.0:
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

        beat = int(getattr(frame, "beat_count", 0) or 0) if frame is not None else 0
        pulse = int(getattr(frame, "pulse_count", 0) or 0) if frame is not None else 0
        if self._acc_seen_beat < 0:          # adopt: entering never fakes one
            self._acc_seen_beat, self._acc_seen_pulse = beat, pulse
            return False
        if frame is not None and bool(getattr(frame, "beat_reliable", False)):
            hit = beat != self._acc_seen_beat
        else:
            hit = pulse != self._acc_seen_pulse
        self._acc_seen_beat, self._acc_seen_pulse = beat, pulse
        # A grid that loses trust between our early accent and the beat it
        # anticipated must not fire that same beat a second time down here.
        if hit and (now - self._acc_sched_t) < 0.5 * beat_s:
            return False
        return hit

    def _phrase_edge(self, ctx) -> bool:
        """True exactly once per phrase_count advance — the anchor for every
        v2 statement change. The Director holds the phrase clock while the
        grid is untrusted, so an outage simply HOLDS the current statement
        (stillness is a look, not a failure)."""
        ph = int(_frame(ctx, "phrase_count", 0))
        if self._seen_phrase < 0 or ph == self._seen_phrase:
            self._seen_phrase = ph
            return False
        self._seen_phrase = ph
        return True

    def _steps(self, ctx) -> int:
        """Beat events since our last frame — pulse events instead when the grid
        isn't trusted. Deltas survive dropped frames and a slow consumer; the
        one-frame booleans in AudioState do not. Capped so a stale cue instance
        can't stampede through a hundred steps on its first frame."""
        beat = int(_frame(ctx, "beat_count", 0))
        pulse = int(_frame(ctx, "pulse_count", 0))
        if self._seen_beat < 0 or self._seen_pulse < 0:
            self._seen_beat, self._seen_pulse = beat, pulse
            return 0
        if bool(_frame(ctx, "beat_reliable", False)):
            n = beat - self._seen_beat
        else:
            n = pulse - self._seen_pulse
        self._seen_beat, self._seen_pulse = beat, pulse
        return max(0, min(4, n))


class Off(LaserCue):
    """Dark. The only cue that is safe by definition — and what every failure
    path falls back to."""
    name, label = "off", "Off"

    def render(self, ctx):
        for las in _lasers(ctx):
            las.on(False)


class AmbientLines(LaserCue):
    """v2 "liquid sky" (deep/idle): ONE horizontal geo line per unit in the
    palette colour, flow static or barely crawling, a shallow X wave, held at
    y ~ 0.6. The rotation angle is FIXED horizontal — no drift; stillness IS
    the statement. Every 2 phrases the line goes dark for one beat and
    re-lights at a slightly different size, so the room notices it is alive
    without ever catching it moving."""
    name, label = "ambient_lines", "Ambient Lines"
    SIZES = (0.42, 0.50, 0.36)    # the re-light sizes, cycled per statement
    _stmt = 0
    _dark_until = -1.0

    def enter(self, ctx):
        super().enter(ctx)
        self._stmt = 0
        # Entering IS a statement change (ring rotations included), so it
        # lands behind the 1-beat dark gap like every arrival (CHOREOGRAPHY
        # 4) — and a rotation can never flip a lit statement while a mover
        # is the fast voice (v4.4: the rings rotate more, so the seam is
        # now common enough to need the gap structurally).
        self._dark_until = _now(ctx) + _beat_s(ctx)
        self._stmt_n = 0
        self._draw_until = -1e9

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        if self._phrase_edge(ctx) and self._seen_phrase % 2 == 0:
            # Every 2 phrases: one beat of darkness, then a new size. The gap
            # is what turns the re-light into an arrival (CHOREOGRAPHY 4).
            self._stmt = (self._stmt + 1) % len(self.SIZES)
            self._dark_until = now + _beat_s(ctx)
            # M6: every 2nd re-light DRAWS itself in over 2 beats (CH16
            # manual band) instead of popping — alternated so it stays special.
            self._writeon_arm(ctx, self._dark_until)
        energy = _clip01(_frame(ctx, "energy", 0.35))
        color, flow = palette_laser(ctx)
        for las in _lasers(ctx):
            las.color(color, min(flow, 12))     # flow <= 12 or static — liquid
            las.pattern("geo", 0.03)            # the line pattern
            las.size(self._size_fx(self.SIZES[self._stmt]))
            # FIXED horizontal: 0 on the left; the mirror writes 127, which is
            # the same line rotated a half-turn — still horizontal.
            las.rotate_angle(0.0)
            las.pos(0.35, 0.60)                 # mirrored -> one line each side
            las.wave(0.08 + 0.07 * energy)      # 0.08-0.15: liquid sky
            las.draw(self._draw_byte(ctx, now))
            las.on(now >= self._dark_until and not self._ov_dark)


class SkyFan(LaserCue):
    """v2 groove: an edge-group fan held high and PARKED — no continuous spin.
    The small fixed angle (0.06; the mirror writes its negative, so L/R oppose
    for free) is the whole gesture. Size breathes +-8 % with energy over a
    two-bar period, y drifts 0.55 -> 0.68 across the 8-bar phrase. Each phrase
    turnaround: one beat dark, then the alternate narrow <-> wide preset."""
    name, label = "sky_fan", "Sky Fan"
    NARROW, WIDE = 0.52, 0.80     # the two presets, alternated per phrase
    _wide = False
    _dark_until = -1.0

    def enter(self, ctx):
        super().enter(ctx)
        self._wide = False
        self._dark_until = _now(ctx) + _beat_s(ctx)   # an arrival, as always
        self._stmt_n = 0
        self._draw_until = -1e9

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        if self._phrase_edge(ctx):
            # Phrase turnaround: 1-beat dark gap, re-light on the other preset.
            self._wide = not self._wide
            self._dark_until = now + _beat_s(ctx)
            self._writeon_arm(ctx, self._dark_until)   # M6, every 2nd change
        energy = _clip01(_frame(ctx, "energy", 0.4))
        pp = _clip01(_frame(ctx, "phrase_pos", 0.0))
        color, flow = palette_laser(ctx)
        base = self.WIDE if self._wide else self.NARROW
        # +-8 % breathe over two bars (8 beats), scaled by the energy macro —
        # slow enough to read as breathing, never as beat-rate pumping.
        breathe = 1.0 + 0.08 * energy * math.sin(now * math.pi / (4.0 * _beat_s(ctx)))
        for las in _lasers(ctx):
            las.color(color, flow)
            las.pattern("edge", 0.20)
            las.size(self._size_fx(_clip01(base * breathe)))
            las.rotate_angle(0.06)              # PARKED; mirror -> L/R oppose
            las.pos(0.5, 0.55 + 0.13 * pp)      # 0.55 -> 0.68 across 8 bars
            las.wave(0.0)
            las.draw(self._draw_byte(ctx, now))
            las.on(now >= self._dark_until and not self._ov_dark)


class BeatStep(LaserCue):
    """v2 peak, carrier REPLACED by RB2 (registry name kept — the project's
    stated convention): the canonical pulsing FAN (verified edge byte 51)
    instead of the unidentified geo 0.50 pose byte the user called "weird".
    The pose walk steps once per BAR through 4 mirrored (x, angle) marks —
    instant galvo repositions, mirror opposing L/R; size pops +18 % on each
    beat and decays (a fan pop reads as SPREAD — stronger carrier, same
    energy); colour is the 2-segment band on a slow forward flow. Steady-on,
    except the LAST bar of each phrase, where CH1 gates on the quarter
    notes: 4 clean hits announcing the turnaround. The pulse machinery the
    user praised — accent scheduling, halftime divider, last-bar gate, whip/
    stairs/yflip, the drop-tail size floor — is untouched."""
    name, label = "beat_step", "Beat Step"
    # RB2 C2: the 4 mirrored (x, angle) pose marks, one step per bar.
    POSES = ((0.50, 0.06), (0.38, 0.10), (0.62, 0.10), (0.50, 0.14))
    STEPS = len(POSES)
    _i = 0
    _pop_t = -1e9
    _seen_bar = None
    _acc_n = 0                    # accents seen (halftime pop divider)
    _step_due = False             # a bar turned while the movers were fast
    _bs_stairs_on = False         # M9 latch: stairs own the whole fill bar
    _bs_gap_until = -1e9          # the base look's re-arrival gap after them

    def enter(self, ctx):
        super().enter(ctx)
        self._i = 0
        self._pop_t = -1e9
        self._seen_bar = None      # adopted on the first render (the halftime
        self._acc_n = 0            # divider is only knowable with a frame)
        self._step_due = False
        self._whip_t0 = -1e9
        self._whip_phrase = -1
        self._yf = False
        self._bs_stairs_on = False
        # v4.4: entering is an arrival — the 1-beat dark gap, like every
        # statement cue. The afterglow ring now ROTATES (RB2), so a ring
        # step can land this cue while a mover is the fast voice; the gap
        # makes "a lit statement flip under a fast mover" structurally
        # impossible at the seam. This also gives the impact -> afterglow
        # handoff one beat of darkness before the floored tail re-arrives —
        # uniform with the other two afterglow members, and the arrival
        # grammar the room already speaks. (drop_burst's own tail rendering
        # of this look calls _render directly and never sees this gap.)
        self._bs_gap_until = _now(ctx) + _beat_s(ctx)

    def render(self, ctx):
        self._overlay(ctx)
        now = _now(ctx)
        if self._whip_render(ctx):              # a whip in flight owns the frame
            # The pop clock keeps ticking THROUGH the whip: the sweep is this
            # beat's acknowledgment, but the accent chain (and the halftime
            # divider's parity) must not skip the two beats the whip owns —
            # the resumed look decays from the real beat, and the scheduled
            # accent fires on every grid beat (test_sync holds this to 100%).
            if self.accent_due(now, getattr(ctx, "show", None),
                               LASER_BEAT_LEAD_S):
                self._acc_n += 1
                if (not bool(_ctx_knobs(ctx).get("halftime", False))
                        or self._acc_n % 2 == 0):
                    self._pop_t = now
            return
        # M11 YFLIP JUMP CUT: every 2 phrases the held pattern mirrors L/R —
        # an instant editorial cut, zero motion, zero budget.
        if self._phrase_edge(ctx) and self._seen_phrase % 2 == 0:
            self._yflip_flip()
        pp = _clip01(_frame(ctx, "phrase_pos", 0.0))
        ph = int(_frame(ctx, "phrase_count", 0))
        peak = str(_frame(ctx, "look", "") or "") == "peak"
        # M2 BEAM WHIP: the last beat of every 2nd peak phrase — ONLY while
        # the movers are held (ONE FAST VOICE; _whip_start reads their snap
        # flags off ctx.heads) and only inside the duty budget.
        if (peak and ph % 2 == 1 and pp > 1.0 - 1.0 / 32.0
                and ph != self._whip_phrase and self._whip_start(ctx)):
            self._whip_phrase = ph
            self._whip_render(ctx)
            return
        # M9 BEAM STAIRS: the fill bar before the turnaround of every 2nd
        # phrase, halftime genres only ("double-time acknowledgment"),
        # entered only while the movers hold. Ownership LATCHES for the
        # bar: if the movers turn fast mid-fill, the stairs yield by going
        # DARK — never by flipping the statement while lit (ONE FAST
        # VOICE) — and the base look re-arrives through a 1-beat gap.
        stairs_window = (peak and pp > 0.875 and ph % 2 == 0
                         and bool(_ctx_knobs(ctx).get("halftime", False)))
        if stairs_window:
            if (not self._bs_stairs_on and _movers_held(ctx)
                    and DUTY.allow_gesture(now)):
                self._bs_stairs_on = True
            if self._bs_stairs_on:
                if _movers_held(ctx):
                    self._stairs_render(ctx, now)
                else:
                    DUTY.mark_gesture()
                    for las in _lasers(ctx):
                        las.on(False)
                return
        elif self._bs_stairs_on:
            self._bs_stairs_on = False
            self._bs_gap_until = now + _beat_s(ctx)
        self._render(ctx, 1.0)
        if now < self._bs_gap_until:
            for las in _lasers(ctx):
                las.on(False)

    def _render(self, ctx, gain: float) -> None:
        """gain lets drop_burst reuse this look while it decays with drop_env."""
        now = _now(ctx)
        self._overlay(ctx)
        # Halftime (SONGBRAIN 5.2, dnb/dubstep_bass): every chase/step clock
        # derives from the HALF tempo — the pose steps once per TWO bars, the
        # pop lands on every OTHER beat, the turnaround gates at half rate.
        ht = bool(_ctx_knobs(ctx).get("halftime", False))
        bar = _bar_index(ctx) // 2 if ht else _bar_index(ctx)
        if self._seen_bar is None:
            self._seen_bar = bar
        if bar != self._seen_bar:               # once per BAR, never per beat
            self._seen_bar = bar
            self._step_due = True
        # RB2 carrier: the pose step is now an instant CH13 reposition, so
        # it is a (tiny) statement change — ONE FAST VOICE says it defers
        # while the movers are the fast voice, and lands the moment they
        # hold again. Deferring keeps the walk's order; nothing is skipped.
        if self._step_due and _movers_held(ctx):
            self._i = (self._i + 1) % self.STEPS
            self._step_due = False
        # Each beat: the +12 % size pop. SCHEDULED (SONGBRAIN 1.2) — the pop is
        # an ACCENT, so it is issued LASER_BEAT_LEAD_S ahead of the grid line
        # and lands with the beat instead of a DMX frame behind it. `_steps`
        # (the v2 counter delta) is what this degrades to when the grid is not
        # trusted, and still owns the per-bar pose stepping above.
        if self.accent_due(now, getattr(ctx, "show", None), LASER_BEAT_LEAD_S):
            self._acc_n += 1
            if not ht or self._acc_n % 2 == 0:
                self._pop_t = now
        pop = _clip01(1.0 - (now - self._pop_t) / 0.30)
        energy = _clip01(_frame(ctx, "energy", 0.4))
        pp = _clip01(_frame(ctx, "phrase_pos", 0.0))
        g = _clip01(gain)
        # A drop tail still belongs to the drop. This cue IS the `afterglow`
        # look, so it takes over from drop_burst mid-decay; without a floor on
        # the room's envelope the fan snaps from the burst's near-full size to
        # the ambient one on the handoff frame. Floor it instead and the tail
        # decays out of the burst the way every other surface does.
        tail = (_clip01(_frame(ctx, "drop_env", 0.0))
                if str(_frame(ctx, "drop_phase", "none")) == "tail" else 0.0)
        # RB2 C2: the accent pop rises +12 % -> +18 % with the carrier swap
        # (a fan pop reads as the aperture SPREADING on the hit); the decay
        # (0.30 s) and every clock feeding `pop` are unchanged.
        size = max((0.42 + 0.22 * energy) * (1.0 + 0.18 * pop),
                   0.45 + 0.55 * tail) * g
        pose_x, pose_a = self.POSES[self._i]
        # Halftime gates on the half notes instead of the quarters — the
        # pulse the genre counts. Still far under every cap.
        gate_hz = 1.0 / ((2.0 if ht else 1.0) * _beat_s(ctx))
        for las in _lasers(ctx):
            # SEG2_COLOR = 102: CH2 2-segment band centre (95-109), on a slow
            # FORWARD flow — the statement colour the doc names for this cue.
            las.color(SEG2_COLOR, _flow_forward(0.06))
            las.pattern("edge", 0.20)     # RB2: the verified fan carrier —
            #                               geo 0.50 (byte 127) is RETIRED
            las.size(self._size_fx(_clip01(size)))
            las.rotate_angle(pose_a)      # mirror opposes the pair for free
            las.pos(pose_x, 0.55 + 0.25 * energy)
            las.wave(0.0)
            las.yflip(1.0 if self._yf else 0.0)   # M11 (0 = the v2 byte)
            if g <= 0.05 or self._ov_dark:
                las.on(False)
            elif pp > 0.875:
                # Last bar of the phrase: gate CH1 on the quarter notes. One
                # gate cycle per beat (~2.1 Hz at 124 BPM) — far under the
                # strobe cap; phase off the wall clock per las.strobe().
                las.strobe(gate_hz, now)
            else:
                las.on(True)


class BuildSpin(LaserCue):
    """v2 riser: opens exactly as sky_fan's parked look, then rotation speed
    ramps 0 -> 0.30 and size 0.3 -> 0.9 with build_intensity; the X wave joins
    in the final quarter; the colour flow accelerates through CH3's FORWARD
    band only. At the very top the room takes one breath — the gasp — and
    goes dark for the beat before the slam."""
    name, label = "build_spin", "Build Spin"
    # M1 sheet-lift state (CHOREOGRAPHY 8.5 / RB rank 1).
    _sheet_on = False
    _sheet_abort = False
    _sheet_y = 1.0
    # M4 triple-pop state.
    _pop_seen = -1
    _pop_until = -1e9

    def enter(self, ctx):
        super().enter(ctx)
        self._sheet_on = False
        self._sheet_abort = False
        self._sheet_y = 1.0
        self._pop_seen = -1
        self._pop_until = -1e9

    def render(self, ctx):
        now = _now(ctx)
        b = _clip01(_frame(ctx, "build_intensity", 0.0))
        pp = _clip01(_frame(ctx, "phrase_pos", 0.0))
        color, _flow = palette_laser(ctx)
        self._overlay(ctx)
        try:
            btd = float(_frame(ctx, "bars_to_drop", -1.0))
        except (TypeError, ValueError):
            btd = -1.0
        cer = _iframe(ctx, "drop_ceremony", 0)
        try:
            conf = float(_frame(ctx, "timeline_conf", 0.0) or 0.0)
        except (TypeError, ValueError):
            conf = 0.0
        beat = _beat_s(ctx)
        bar_s = 4.0 * beat

        # ── M4 TRIPLE POP (ceremony >= 1): at bars_to_drop 2 and 1, on the
        # downbeat, a 0.5 s CH1 gate burst at 6 Hz on the held statement —
        # the echo of the movers' dimmer blinks, on the same accent schedule
        # (LASER_BEAT_LEAD_S), billed through _strobe_grant. SUPPORT, never
        # a replacement. bars_to_drop < 0 (no timeline) leaves it cold.
        if cer >= 1 and 0.0 < btd <= 2.05:
            if (self.accent_due(now, getattr(ctx, "show", None),
                                LASER_BEAT_LEAD_S)
                    and _iframe(ctx, "beat_in_bar", 0) == 0):
                barno = int(math.ceil(btd - 1e-9))
                if barno in (1, 2) and barno != self._pop_seen:
                    self._pop_seen = barno
                    self._pop_until = now + 0.5
        pop_hz = 0.0
        if now < self._pop_until:
            pop_hz = self._strobe_grant(ctx, 6.0)
            if pop_hz > 0.0:
                DUTY.mark_gesture()

        # ── M1 SHEET LIFT (the signature v4 word, ceremony >= 2 + conf
        # gate): ONE flat horizontal sheet over the room, DESCENDING as the
        # build compresses — 8 bars at ceremony 2, 16 at ceremony 3, ridden
        # directly off bars_to_drop. LASERS LEAD; RB prices it <= 2/hour.
        # The abort is designed before the entrance: gates failing mid-sheet
        # EASE y back to 1.0 over one bar, monotonic, never a snap; a
        # bars_to_drop that was never trusted never engages it at all.
        span = 16.0 if cer >= 3 else 8.0
        sheet_ok = (cer >= 2 and 0.0 <= btd <= span
                    and conf >= float(_cfg("LASER_SHEET_MIN_CONF", 0.75)))
        if sheet_ok and not self._sheet_on and not self._sheet_abort:
            per_hr = max(0, int(_cfg("LASER_SHEET_PER_HOUR", 2)))
            if DUTY.novelty_ok("sheet_lift", now, per_hr, 3600.0):
                DUTY.spend("sheet_lift", now)
                self._sheet_on = True
                self._sheet_y = 1.0
        if self._sheet_on and not sheet_ok:
            self._sheet_abort = True
        if self._sheet_on and self._sheet_abort:
            self._sheet_y = min(1.0, self._sheet_y + _dt(ctx) / bar_s)
            if self._sheet_y >= 0.999:
                self._sheet_on = False          # released — back to v2 below
                self._sheet_abort = False
        if self._sheet_on:
            DUTY.mark_lead("sheet_lift")
            if not self._sheet_abort:
                p = _clip01((span - btd) / span)
                p = p * p * (3.0 - 2.0 * p)     # eased descent 1.00 -> 0.25
                target = 1.0 - 0.75 * p
                if target < self._sheet_y:      # monotone down; rate-bounded
                    self._sheet_y = max(target,
                                        self._sheet_y - _dt(ctx) / bar_s)
            for las in _lasers(ctx):
                las.color(color, 0)             # palette fixed, no flow
                las.pattern("geo", 0.03)        # the flat line — the sheet
                las.size(self._size_fx(0.90))
                las.rotate_angle(0.0)           # horizontal, by definition
                las.pos(0.5, self._sheet_y)
                las.wave(0.10)                  # liquid-sky shimmer
                if pop_hz > 0.0:
                    las.strobe(pop_hz, now)
                else:
                    las.on(not self._ov_dark)
            return

        # CEREMONY LAYER STRIP (SONGBRAIN 5.3, R4 rank 1 at -8 bars): inside
        # a full ceremony the laser is the SECOND layer stripped — one parked
        # static statement, no spin ramp, no wave, while the movers and the
        # ceiling carry the rise. The Director owns the gates; publishing
        # nothing (bars_to_drop < 0) leaves this branch cold = v2. Since v4
        # this is the fallback for ceremonies the SHEET may not take (conf
        # below the M1 gate, or the sheet budget spent).
        strip = (cer >= 3
                 and 0.0 <= btd <= float(getattr(cfg, "CEREMONY_STRIP2_BARS",
                                                 8.0)))
        if strip:
            for las in _lasers(ctx):
                las.color(color, _flow_forward(0.06))
                las.pattern("edge", 0.20)       # the sky_fan statement, held
                las.size(self._size_fx(0.40))
                las.rotate_angle(0.06)          # PARKED — stillness is a look
                las.pos(0.5, 0.62)
                las.wave(0.0)
                if pop_hz > 0.0:
                    las.strobe(pop_hz, now)
                else:
                    las.on(not self._ov_dark)
            return
        # The gasp: "dark on the FINAL beat before the drop" is not knowable —
        # the drop has not happened yet — so the proxy is: the build is
        # effectively topped out (>= 0.97) AND the phrase turnaround is within
        # one beat (1/32 of an 8-bar phrase). phrase_pos fades to 0 on a stale
        # grid (SHOW_ARCHITECTURE 11.17), so the gasp cannot latch dark
        # through a beat-tracker outage. The Director's own gasp (the moment
        # mechanism) rides _ov_dark below and needs no proxy.
        gasp = b >= 0.97 and pp >= 1.0 - 1.0 / 32.0
        for las in _lasers(ctx):
            # Flow accelerates with the build — and stays in CH3's FORWARD
            # band. The old `20 + 190*b` crossed 128 at b=0.57, so the second
            # half of every riser stalled and ran backwards.
            las.color(color, _flow_forward(0.10 + 0.90 * b))
            las.pattern("edge", 0.20)           # sky_fan's fan, inherited
            las.size(0.30 + 0.60 * b)
            if b < 0.02:
                las.rotate_angle(0.06)          # parked, exactly like sky_fan
            else:
                las.rotate_speed(0.30 * b)      # ramps to the 0.30 ceiling
            las.pos(0.5, 0.58 + 0.22 * b)       # climbs inside the safe band
            # The wave joins in the final quarter of the build, growing from
            # nothing so its onset is felt rather than switched.
            las.wave(0.40 * (b - 0.75) / 0.25 if b > 0.75 else 0.0)
            if pop_hz > 0.0 and not gasp:       # M4 rides the held statement
                las.strobe(pop_hz, now)
            else:
                las.on(not gasp and not self._ov_dark)


class DropBurst(LaserCue):
    """v2 impact, driven entirely by the Director's one drop envelope:

        hit    0.5 s: WHITE wide geo fan, size 1.0, max safe wave, steady on
               — the slam is a wall of light, not a pattern (rainbow-7 is
               PERMITTED here and nowhere else, but v2 chooses white);
        burst  8-segment colour on a fast FORWARD flow, the same geo fan
               (never the anim groups), opposing rotation up to 0.6 — the one
               place above 0.30 — and the CH1 gate-strobe for the FIRST BAR
               after the hit only, then steady;
        tail   settles into the beat_step look, size floored on drop_env;
        none   dark — the cue is harmless if it is left selected.
    """
    name, label = "drop_burst", "Drop Burst"
    WHITE = FIXED_COLORS["white"]  # the hit is an accent, not a colour
    STROBE_HZ = 8.0               # capped again by LASER_STROBE_MAX_HZ
    BAR_FALLBACK_S = 1.94         # one bar at ~124 BPM, for an untrusted grid
    _hit_beat = 0
    _hit_t = -1e9
    _last_phase = "none"
    _wub_seen_t = -1e9            # last time frame.wub was live (see sustain)
    # v4 drop-arc state (CHOREOGRAPHY 8.3/8.5). All of it is licensed by
    # frame.drop_arc being non-empty; the frozen default '' renders the
    # v2/v3 drop byte-identically.
    _blk_seen = -1                # last drop_block (SWITCH arrival detector)
    _blk_dark_until = -1e9
    _bar_seen = None              # sustain bar turnarounds (whip schedule)
    _stairs_on = False            # M9 latch: stairs own the whole fill bar

    def enter(self, ctx):
        super().enter(ctx)
        self._step = BeatStep()
        self._step.enter(ctx)
        self._hit_beat = int(_frame(ctx, "beat_count", 0))
        self._hit_t = -1e9
        self._last_phase = "none"
        self._blk_seen = -1
        self._blk_dark_until = -1e9
        self._bar_seen = None
        self._stairs_on = False
        self._whip_t0 = -1e9
        self._yf = False

    @staticmethod
    def _arc_letter(ctx) -> str:
        """frame.drop_arc normalized to a letter: the Director publishes the
        word ids (chase|strobe|canopy|wub|soft); plans and tests may say
        A..E. '' = no arc = the v3 drop, byte-identical."""
        s = str(_frame(ctx, "drop_arc", "") or "").strip().lower()
        if not s:
            return ""
        words = {"chase": "a", "strobe": "b", "canopy": "c", "depth": "c",
                 "wub": "d", "soft": "e"}
        return words.get(s.split("_", 1)[0], s[:1])

    def _variant(self, ctx) -> int:
        """The DROP VARIANT RING (M7/M5): 0 = the v2 white wall, 1 = CROSS
        SLAM (x 0.75 — both fans cross over the dancefloor, the laser analog
        of the movers' crossing canopy), 2 = CONE BLOOM burst. Cycled per
        drop_count within the song so repeated drops never replay; arc D
        (WUB) always takes the cone. LICENSED only while the Director
        publishes a drop arc: drop_arc '' is the v2 wall, byte-identical."""
        arc = self._arc_letter(ctx)
        if not arc:
            return 0
        if arc == "d":
            return 2
        return max(0, _iframe(ctx, "drop_count", 1) - 1) % 3

    def render(self, ctx):
        if getattr(self, "_step", None) is None:     # never entered — be safe
            self._step = BeatStep()
            self._step.enter(ctx)
        phase = str(_frame(ctx, "drop_phase", "none"))
        env = _clip01(_frame(ctx, "drop_env", 0.0))
        now = _now(ctx)
        self._overlay(ctx)
        k = _ctx_knobs(ctx)
        soft = bool(k.get("soft_drop", False))
        prev_phase = self._last_phase
        if phase in ("hit", "burst") and prev_phase not in ("hit", "burst"):
            # The hit lands: remember WHEN in both authorities, so "the first
            # bar" survives a grid that stops being trusted mid-drop.
            self._hit_beat = int(_frame(ctx, "beat_count", 0))
            self._hit_t = now
        if phase != prev_phase and "sustain" in (phase, prev_phase):
            # ONE FAST VOICE (8.5): the plateau seam changes the laser's
            # pattern statement (fan <-> cone <-> the tail's beat_step look)
            # at the exact instant the movers re-pose for it. The statement
            # change therefore happens behind a 1-beat CH1 gap — the channel
            # STATE (pattern, size law) still updates on the seam frame, so
            # the wub follower never skips a beat; only the emission waits.
            self._blk_dark_until = now + _beat_s(ctx)
        self._last_phase = phase
        if phase in ("hit", "burst") and soft:
            # SOFT DROP (SONGBRAIN 5.3, house_melodic): an ambient statement
            # BLOOM — the palette colour swelling over a bar, liquid wave,
            # rotation held under the 0.30 ceiling, no white, no strobe.
            color, flow = palette_laser(ctx)
            t = _clip01((now - self._hit_t) / (4.0 * _beat_s(ctx)))
            grow = t * t * (3.0 - 2.0 * t)      # eased — an arrival, felt
            for las in _lasers(ctx):
                las.color(color, flow)
                las.pattern("geo", 0.62)        # the fan, kept in the family
                las.size(self._size_fx(0.35 + 0.55 * grow))
                las.rotate_speed(0.12)          # well under the 0.30 ceiling
                las.pos(0.5, 0.72)
                las.wave(0.12)                  # liquid, nothing like the slam
                las.on(not self._ov_dark)
            return
        if phase == "hit":
            # M7 CROSS SLAM: variant 1 crosses both fans over the dancefloor
            # center (mirror does the crossing); everything else about the
            # wall is IDENTICAL — and variant 0 (drop_arc '') is bit-for-bit
            # the v2 hit.
            x_hit = 0.75 if self._variant(ctx) == 1 else 0.5
            for las in _lasers(ctx):
                las.color(self.WHITE, 0)
                las.pattern("geo", 0.62)        # the wide fan
                las.size(1.0)
                las.rotate_angle(0.5)
                las.pos(x_hit, 0.85)
                las.wave(1.0)                   # max SAFE wave — speed-capped
                las.on(True)                    # steady: the wall, not a flicker
        elif phase == "burst":
            # Strobe for the first bar after the hit only: 4 trusted beats, or
            # 1.94 s of wall clock when the grid is not trusted.
            if bool(_frame(ctx, "beat_reliable", False)):
                first_bar = (int(_frame(ctx, "beat_count", 0))
                             - self._hit_beat) < 4
            else:
                first_bar = (now - self._hit_t) < self.BAR_FALLBACK_S
            # Profile cap + per-song budget, once per frame ('cap locally
            # regardless'); the fixture's own caps still sit underneath.
            hz = self._strobe_grant(ctx, self.STROBE_HZ) if first_bar else 0.0
            cone_burst = self._variant(ctx) == 2      # M5 as burst variant
            # RB2 C8: the GRADIENT BURST variant — burst colour alternates by
            # drop_count parity, SEG8 (the v2 byte) <-> SEG16. LICENSED like
            # the whole variant ring: drop_arc '' always renders SEG8, so the
            # arc-less drop stays byte-identical. The hit stays WHITE — the
            # slam is an accent, not a colour.
            seg = (_seg16() if (self._arc_letter(ctx)
                                and _iframe(ctx, "drop_count", 1) % 2 == 0)
                   else SEG8_COLOR)
            for las in _lasers(ctx):
                # SEG8/SEG16: CH2 segment band centres, on a fast flow held
                # inside CH3's FORWARD band.
                las.color(seg, _flow_forward(0.90))
                if cone_burst:
                    # Twin volumetric cones over the booth — the second-drop
                    # variant (and arc D's voice). Grinding slow spin, never
                    # the 0.6 opposition.
                    las.pattern("geo", _circle_sel())
                    las.size(0.80 + 0.20 * env)
                    las.rotate_speed(0.10)
                    las.pos(0.5, 0.75)
                else:
                    las.pattern("geo", 0.62)    # same fan — GEO, never anim
                    las.size(0.80 + 0.20 * env)
                    # Opposing rotation (mirror flips direction): the only
                    # place the 0.30 continuous ceiling is lifted. The old
                    # literal here was 0.60, which NO mirrored pair can
                    # actually deliver — above spin_pair_max() the left unit
                    # accelerates and the right one clamps, so the burst
                    # counter-rotated at two different rates (the "right
                    # laser lags" symptom; see _spin_span). Ask for the
                    # fastest rate the PAIR has, so the byte and the
                    # intention agree.
                    las.rotate_speed(min(spin_pair_max(), 0.40 + 0.20 * env))
                    las.pos(0.5, 0.80)
                las.wave(0.0)
                if first_bar and hz > 0.0:
                    las.strobe(hz, now)
                else:
                    las.on(True)
        elif phase == "sustain":
            # The SUSTAIN plateau (SONGBRAIN 5.4): a dnb/dubstep drop is a
            # 16-32 bar section. Geometry holds; the SIZE carries the energy —
            # the wub follower (frame.wub, the 40-120 Hz envelope at the wub
            # rate) when the profile listens to it, in sync with the mover
            # dimmers and the ceiling; a steady palette statement otherwise.
            # Rotation back under the 0.30 ceiling; the strobe budget belongs
            # to the burst, so none is spent here.
            #
            # v4: on the halftime genres the flat fan becomes M5's CONE
            # BLOOM — twin breathing volumetric cones, the sustain voice the
            # lasers LEAD (the wub slot of the coordination law). The size
            # law is UNCHANGED (0.35 + 0.60*wub following / 0.55 + 0.25*env
            # otherwise), so the room's three surfaces still breathe as one.
            # The RC block clock (drop_block / drop_fill / bar turnarounds)
            # adds whips, stairs and SWITCH arrivals — every one of them
            # licensed by drop_arc != '' and therefore cold on a frame that
            # predates the arc machinery.
            wub = _clip01(_frame(ctx, "wub", 0.0))
            # Latched like the movers': the follower rides through the wub's
            # own zero crossings; a Director that stops publishing (0.0
            # default) hands back within a second.
            if wub > 0.0:
                self._wub_seen_t = now
            follow = (bool(k.get("wub_follow", False))
                      and (now - self._wub_seen_t) < 1.0)
            color, flow = palette_laser(ctx)
            size = (0.35 + 0.60 * wub) if follow else (0.55 + 0.25 * env)
            arc = self._arc_letter(ctx)
            beat = _beat_s(ctx)
            try:
                fill = float(_frame(ctx, "drop_fill", 0.0) or 0.0)
            except (TypeError, ValueError):
                fill = 0.0
            if arc:
                # SWITCH arrival (8.3): a new block = one beat of darkness,
                # then the statement re-arrives yflip'd — an editorial cut,
                # not a new look.
                blk = _iframe(ctx, "drop_block", -1)
                if blk >= 0 and blk != self._blk_seen:
                    if self._blk_seen >= 0:
                        self._blk_dark_until = now + beat
                        self._yflip_flip()
                    self._blk_seen = blk
                # M2 whips on the bar turnaround (each bar once escalation
                # raises the density, every 2nd bar before that) — never in
                # a fill bar, and only while the movers hold the plateau
                # (_whip_start reads their snap flags AND their lit motion:
                # a CHASE arc's licensed rakes are the fast voice, so the
                # whip yields to them by never launching).
                bar = _bar_index(ctx)
                if bar != self._bar_seen:
                    if self._bar_seen is not None and fill <= 0.0:
                        everyn = 1 if _iframe(ctx, "drop_escalation", 0) >= 1 \
                            else 2
                        if bar % everyn == 0:
                            self._whip_start(ctx)
                    self._bar_seen = bar
                if self._whip_render(ctx):
                    return
                # M9 BEAM STAIRS own the FILL bar (drop_fill runs 0 -> 1
                # through the last bar of each block), movers holding at
                # entry. Ownership LATCHES for the bar: if the movers turn
                # fast mid-fill (the deck's own fill business), the stairs
                # yield by going DARK on those frames — never by flipping
                # the statement while lit, which would be two fast voices.
                # The exit back to the cone re-arrives through a 1-beat gap.
                if fill > 0.0:
                    if (not self._stairs_on and _movers_held(ctx)
                            and DUTY.allow_gesture(now)):
                        self._stairs_on = True
                    if self._stairs_on:
                        if _movers_held(ctx):
                            self._stairs_render(ctx, now)
                        else:
                            DUTY.mark_gesture()
                            for las in _lasers(ctx):
                                las.on(False)
                        return
                elif self._stairs_on:
                    self._stairs_on = False
                    self._blk_dark_until = max(self._blk_dark_until,
                                               now + beat)
            cone = (bool(k.get("wub_follow", False))
                    or bool(k.get("halftime", False)))
            if follow:
                DUTY.mark_lead("wub_sustain")   # the 4th licensed lead slot
            for las in _lasers(ctx):
                if cone:
                    # M5 CONE BLOOM: SEG2 statement colour on a slow forward
                    # flow, grinding spin far under the 0.30 ceiling.
                    las.color(SEG2_COLOR, _flow_forward(0.06))
                    las.pattern("geo", _circle_sel())
                    las.size(self._size_fx(_clip01(size)))
                    las.rotate_speed(0.10)
                    las.pos(0.5, 0.75)
                else:
                    las.color(color, flow)
                    las.pattern("geo", 0.62)
                    las.size(self._size_fx(_clip01(size)))
                    las.rotate_speed(0.18)
                    las.pos(0.5, 0.75)
                las.wave(0.0)
                las.yflip(1.0 if self._yf else 0.0)
                las.on(now >= self._blk_dark_until and not self._ov_dark)
        else:
            # tail (and the quiet frames either side): keep the beat alive,
            # shrinking with the envelope. env 0.0 renders dark.
            # In AUTO the look hands over to `afterglow` (beat_step) on the
            # first trusted beat after the burst, so this branch renders the
            # part-beat in between; pinned as an override it owns the whole
            # tail, which is what it was written for. Either way beat_step
            # floors its size on drop_env, so the two agree across the seam.
            gain = (0.45 + 0.55 * env) if phase == "tail" else env
            self._step._render(ctx, gain)
            if now < self._blk_dark_until:
                # The sustain->tail seam's own arrival gap (see above).
                for las in _lasers(ctx):
                    las.on(False)


class BreakdownDots(LaserCue):
    """v2 breakdown: distant stars. The dot group, tiny (0.15-0.25), palette
    colour on a barely-moving flow, a STATIC angle. Every 4 bars the field
    takes a 2 s glide to a new mirrored x offset — plus, since RB2 (C7), a
    STARFIELD DRIFT: y triangles 0.46 -> 0.54 over 8 bars and the size
    alternates 0.15 <-> 0.22 per offset-glide, so the field breathes across
    visits without ever being caught moving. Emptiness is the tension;
    these must never compete with it (dot_scan is the loud sibling)."""
    name, label = "breakdown_dots", "Breakdown Dots"
    X_OFFSETS = (0.35, 0.58, 0.44, 0.65)   # mirrored by pos(), so L/R agree
    GLIDE_S = 2.0
    _xi = 0
    _x_from = 0.35
    _glide_t0 = -1e9
    _seen_grp = None

    def enter(self, ctx):
        super().enter(ctx)
        self._xi = 0
        self._x_from = self.X_OFFSETS[0]
        self._glide_t0 = -1e9
        self._seen_grp = _bar_index(ctx) // 4

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        grp = _bar_index(ctx) // 4              # every 4 bars: a new offset
        if self._seen_grp is None:
            self._seen_grp = grp
        if grp != self._seen_grp:
            self._seen_grp = grp
            self._x_from = self._x_at(now)      # glide FROM wherever we are
            self._xi = (self._xi + 1) % len(self.X_OFFSETS)
            self._glide_t0 = now
        energy = _clip01(_frame(ctx, "energy", 0.2))
        color, flow = palette_laser(ctx)
        # RB2 C7: the size base alternates per offset-glide (0.15 <-> 0.22,
        # energy adds <= 0.03 so the v2 0.15-0.25 "tiny" band still holds),
        # and y drifts a shallow 8-bar triangle around the old 0.50 park.
        base = 0.22 if self._xi % 2 else 0.15
        beat = _beat_s(ctx)
        period = 32.0 * beat                    # 8 bars out and back
        ph = (now % period) / period
        tri = 2.0 * ph if ph < 0.5 else 2.0 * (1.0 - ph)
        for las in _lasers(ctx):
            las.color(color, min(flow, 16))     # barely-moving crawl at most
            las.pattern("dots", 0.20)
            las.size(self._size_fx(base + 0.03 * energy))
            las.rotate_angle(0.0)               # static angle — no spin
            las.pos(self._x_at(now), 0.46 + 0.08 * tri)
            las.wave(0.0)
            las.on(not self._ov_dark)

    def _x_at(self, now: float) -> float:
        """Current x: smoothstepped over the 2 s glide, then held."""
        t = _clip01((now - self._glide_t0) / self.GLIDE_S)
        t = t * t * (3.0 - 2.0 * t)             # eased — felt, not seen
        return self._x_from + (self.X_OFFSETS[self._xi] - self._x_from) * t


class ConvergeDiverge(LaserCue):
    """M8 (CHOREOGRAPHY 8.5): the groove-idle MOTION FLOOR — both fans slowly
    converge to center and part again, one full breath over 8 bars (the x is
    mirrored, so one triangle wave reads as approach/retreat for free).
    Attacks 'too static between drops' at zero novelty cost: SUPPORT voice,
    palette colour, no spin, no strobe. The Director's groove ring alternates
    it with sky_fan; entering lands behind the usual 1-beat dark gap."""
    name, label = "converge_diverge", "Converge / Diverge"
    _dark_until = -1.0

    def enter(self, ctx):
        super().enter(ctx)
        self._dark_until = _now(ctx) + _beat_s(ctx)   # an arrival, as always

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        beat = _beat_s(ctx)
        period = 32.0 * beat                    # 8 bars out and back
        ph = (now % period) / period
        tri = 2.0 * ph if ph < 0.5 else 2.0 * (1.0 - ph)
        color, flow = palette_laser(ctx)
        for las in _lasers(ctx):
            las.color(color, min(flow, 12))     # liquid crawl at most
            las.pattern("edge", 0.20)
            las.size(self._size_fx(0.55))
            las.rotate_angle(0.06)              # parked; mirror opposes
            las.pos(0.35 + 0.30 * tri, 0.62)    # 0.35 -> 0.65 -> 0.35
            las.wave(0.0)
            las.on(now >= self._dark_until and not self._ov_dark)


class ScissorPhrase(LaserCue):
    """M3 (CHOREOGRAPHY 8.5): the between-drops wow — counter-rotating blades
    (the mirror flips spin direction, so one rotate_speed write crosses the
    pair by construction). THE HERO LICENSE: section 4's continuous-rotation
    ban is amended exactly this far — continuous <= 0.15 for ONE designated
    peak phrase in every LASER_HERO_PHRASE_EVERY (phrase_count % N == N-1),
    parked everywhere else. 0.12 also keeps the counter-rotating pair
    speed-symmetric (the CCW band clamps at offset ~0.44). Hero phrases
    enter through the 1-beat dark gap and EXIT with an M2 whip into the
    next downbeat; outside the hero slot this renders a parked support fan,
    so pinning the cue all night is legal and quiet."""
    name, label = "scissor", "Scissor Phrase"
    _dark_until = -1.0
    _was_hero = False

    def enter(self, ctx):
        super().enter(ctx)
        self._dark_until = _now(ctx) + _beat_s(ctx)
        self._was_hero = False
        self._whip_t0 = -1e9
        self._whip_phrase = -1

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        if self._whip_render(ctx):              # the exit whip owns its frames
            return
        every = max(2, int(_cfg("LASER_HERO_PHRASE_EVERY", 4)))
        ph = int(_frame(ctx, "phrase_count", 0))
        # Hero authority is the Director's cast (the scissor_hero moment —
        # which may land on a CARRIED phrase, not just %N==N-1, since a
        # designation consumed by a drop rolls forward). The arithmetic
        # window survives only for a manually PINNED cue, where no moment
        # will ever arrive and the operator still deserves blades.
        pinned = _frame(ctx, "laser_override", None) == self.name
        hero = (_frame(ctx, "moment", "") == "scissor_hero"
                or (pinned and (ph % every) == (every - 1)))
        edge = self._phrase_edge(ctx)
        if edge or hero != self._was_hero:
            # arrivals BOTH ways: the blades enter through darkness and the
            # resumed support statement re-arrives through darkness too.
            self._dark_until = now + _beat_s(ctx)
        self._was_hero = hero
        pp = _clip01(_frame(ctx, "phrase_pos", 0.0))
        if (hero and pp > 1.0 - 1.0 / 32.0 and ph != self._whip_phrase
                and self._whip_start(ctx)):
            self._whip_phrase = ph              # M2 exit into the downbeat
            self._whip_render(ctx)
            return
        color, flow = palette_laser(ctx)
        if hero:
            DUTY.mark_lead("scissor_hero")
        for las in _lasers(ctx):
            if hero:
                las.color(color, 0)             # single palette colour, held
                las.pattern("edge", 0.20)
                las.size(self._size_fx(0.60))
                las.rotate_speed(0.12)          # the amended license: <= 0.15
                las.pos(0.5, 0.65)
                las.wave(0.0)
            else:
                las.color(color, flow)          # parked support fan (sky_fan
                las.pattern("edge", 0.20)       # family) — stillness is a look
                las.size(self._size_fx(0.52))
                las.rotate_angle(0.06)
                las.pos(0.5, 0.62)
                las.wave(0.0)
            las.on(now >= self._dark_until and not self._ov_dark)


class DuelingPillars(LaserCue):
    """M10 (CHOREOGRAPHY 8.5): the once-a-night breakdown hero — two lines
    rotated to ~45 deg (the mirror gives the opposing blade), an X of
    pillars rising over 4 bars while everything else in the room holds its
    breath. Novelty-priced <= LASER_PILLARS_PER_NIGHT through the DUTY
    ledger; size 0.35 with the EXTENT RULE structurally underneath (a
    rotated line must never dip below the Y floor). Self-expiring after 8
    bars; enters AND exits through the 1-beat dark gap; when the budget is
    already spent it renders the breakdown starfield instead, so the cue is
    always safe to select."""
    name, label = "pillars", "Dueling Pillars"
    HERO_BARS = 8.0
    _hero = False
    _t0 = -1e9
    _dark_until = -1.0
    _exited = False

    def enter(self, ctx):
        super().enter(ctx)
        now = _now(ctx)
        limit = max(0, int(_cfg("LASER_PILLARS_PER_NIGHT", 1)))
        window = float(_cfg("LASER_NIGHT_S", 21600.0))
        last = DUTY.last_event("pillars")
        if last is not None and 0.0 <= now - last <= 30.0:
            # Re-selected MID-MOMENT (a look flap, a Director re-cast): we
            # REJOIN the running hero on its original clock instead of
            # burning a second night slot — or worse, cutting the
            # once-a-night gesture to the fallback halfway through.
            self._hero = True
            self._t0 = last
        else:
            self._hero = limit > 0 and DUTY.novelty_ok("pillars", now,
                                                       limit, window)
            self._t0 = now
            if self._hero:
                DUTY.spend("pillars", now)      # the night budget, at arming
        self._dark_until = now + _beat_s(ctx)   # the entrance gap
        self._exited = False

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        beat = _beat_s(ctx)
        bar = 4.0 * beat
        hero_live = self._hero and (now - self._t0) < self.HERO_BARS * bar
        if self._hero and not hero_live and not self._exited:
            self._exited = True
            self._dark_until = now + beat       # the exit gap
        color, flow = palette_laser(ctx)
        if hero_live:
            DUTY.mark_lead("pillars")
            p = _clip01((now - self._t0) / (4.0 * bar))
            p = p * p * (3.0 - 2.0 * p)         # eased 4-bar rise
            for las in _lasers(ctx):
                las.color(color, 0)
                las.pattern("geo", 0.03)        # the line -> the pillar
                las.size(self._size_fx(0.35))   # RB's rotated-statement cap
                las.rotate_angle(0.25)          # ~45 deg; mirror gives -45
                # RB's recipe rises 0.40 -> 0.75; the interim extent floor
                # (unmeasured rotated LINE: y >= 0.55) squeezes the rise to
                # 0.55 -> 0.75 until the bench extent table lands. The
                # fixture would clamp it anyway — authoring inside the rule
                # keeps the gesture the one we meant.
                las.pos(0.30, 0.55 + 0.20 * p)
                las.wave(0.06)
                las.on(now >= self._dark_until and not self._ov_dark)
        else:
            # Budget spent or hero expired: distant stars keep the breakdown.
            for las in _lasers(ctx):
                las.color(color, min(flow, 16))
                las.pattern("dots", 0.20)
                las.size(self._size_fx(0.18))
                las.rotate_angle(0.0)
                las.pos(0.45, 0.50)
                las.wave(0.0)
                las.on(now >= self._dark_until and not self._ov_dark)


# ══════════════════════════════════════════════════════════════════════
# RB2 vocabulary round — the five new cues (CHOREOGRAPHY 4 as amended).
# Every one rides the existing setters and the field-verified bytes
# (edge 51 / dots 51 / geo 7); the gradient license and its guards
# (one-moving-dimension, flow tiering) are authored INTO the recipes.
# ══════════════════════════════════════════════════════════════════════
class GradientLine(LaserCue):
    """RB2 C1 — the user's classic: ONE parked horizontal line wearing a
    MOVING rainbow gradient (CH2 segmented bands + CH3 forward flow — the
    colour pattern travels along the pattern; zero new motion). COLOUR IS
    THE SHOW and the geometry stays parked (one-moving-dimension).
    Statements alternate per 2 phrases behind the 1-beat dark gap:
    A = 16-seg at size 0.55, B = 32-seg at size 0.80 (the 32-seg byte only
    ever at size >= 0.7 — below ~0.4 it washes toward pastel, RB2 risk);
    write-on every 2nd change. Peak tier: the flow becomes a chase (0.30)
    and the accent adds a subtle +8 % pop. Deep tier: 16-seg at 0.42 on a
    liquid 0.06 crawl. This is liquid sky wearing the rainbow."""
    name, label = "gradient_line", "Gradient Line"
    _big = False                  # statement B (32-seg / 0.80)
    _dark_until = -1.0
    _pop_t = -1e9

    def enter(self, ctx):
        super().enter(ctx)
        self._big = False
        self._dark_until = _now(ctx) + _beat_s(ctx)   # an arrival, as always
        self._pop_t = -1e9
        self._stmt_n = 0
        self._draw_until = -1e9

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        if self._phrase_edge(ctx) and self._seen_phrase % 2 == 0:
            # Statement change: 1-beat dark, the alternate seg band arrives
            # (write-on every 2nd change, like every v2 statement cue).
            self._big = not self._big
            self._dark_until = now + _beat_s(ctx)
            self._writeon_arm(ctx, self._dark_until)
        energy = _clip01(_frame(ctx, "energy", 0.35))
        look = str(_frame(ctx, "look", "") or "")
        peak = look == "peak"
        if peak and self.accent_due(now, getattr(ctx, "show", None),
                                    LASER_BEAT_LEAD_S):
            self._pop_t = now
        pop = _clip01(1.0 - (now - self._pop_t) / 0.30) if peak else 0.0
        # Flow tiering (RB2 cadence rules): 0.06-0.14 liquid in groove/deep,
        # 0.25-0.30 chase at peak; the burst tier (0.90) belongs to
        # drop_burst alone.
        if look == "deep":
            col, flow, size = _seg16(), _flow_forward(0.06), 0.42
        elif self._big:
            col = _seg32()
            flow = _flow_forward(0.30 if peak else 0.14)
            size = 0.80
        else:
            col = _seg16()
            flow = _flow_forward(0.30 if peak else 0.10)
            size = 0.55
        for las in _lasers(ctx):
            las.color(col, flow)
            las.pattern("geo", 0.03)            # the line (verified byte 7)
            las.size(self._size_fx(_clip01(size * (1.0 + 0.08 * pop))))
            las.rotate_angle(0.0)               # PARKED — the gradient is
            las.pos(0.5, 0.62)                  # the only moving dimension
            las.wave(0.08 + 0.05 * energy)      # liquid
            las.draw(self._draw_byte(ctx, now))
            las.on(now >= self._dark_until and not self._ov_dark)


class DotScan(LaserCue):
    """RB2 C3 — the winner look promoted out of breakdowns. The verified
    dot field in the palette colour, y 0.60. TWO TIERS: groove = eased
    2-bar X glides 0.30 <-> 0.70 (felt, slow-voice legal — the
    breakdown_dots family run brighter); peak = the SCAN — 8 instant X
    steps per bar on the stairs cadence, mirrored so the two fields
    converge-scan and cross. The stepped tier latches per bar and only
    while the movers hold (ONE FAST VOICE) inside the duty budget; it
    yields mid-bar by going DARK, never by flipping the statement while
    lit, and everything else degrades to the eased glide. Per 2 phrases:
    1-beat dark, size alternates 0.40 <-> 0.52."""
    name, label = "dot_scan", "Dot Scan"
    GLIDES = (0.30, 0.70)
    _dark_until = -1.0
    _big = False
    _gl_from = 0.30
    _gl_x = 0.30
    _gl_i = 0
    _gl_t0 = -1e9
    _gl_seen = None               # 2-bar glide groups
    _sc_bar = None                # stepped-tier per-bar latch
    _sc_on = False
    _sc_was = False               # for the exit re-arrival gap

    def enter(self, ctx):
        super().enter(ctx)
        self._dark_until = _now(ctx) + _beat_s(ctx)   # an arrival, as always
        self._big = False
        self._gl_from = self._gl_x = self.GLIDES[0]
        self._gl_i = 0
        self._gl_t0 = -1e9
        self._gl_seen = None
        self._sc_bar = None
        self._sc_on = False
        self._sc_was = False
        self._stair_k = 0
        self._stair_t = -1e9
        self._stair_half = True

    def _x_glide(self, ctx, now: float) -> float:
        grp = _bar_index(ctx) // 2              # a new target every 2 bars
        if self._gl_seen is None:
            self._gl_seen = grp
        elif grp != self._gl_seen:
            self._gl_seen = grp
            self._gl_from = self._gl_x         # glide FROM wherever we are
            self._gl_i = (self._gl_i + 1) % len(self.GLIDES)
            self._gl_t0 = now
        t = _clip01((now - self._gl_t0) / (8.0 * _beat_s(ctx)))
        t = t * t * (3.0 - 2.0 * t)             # eased — felt, not seen
        self._gl_x = (self._gl_from
                      + (self.GLIDES[self._gl_i] - self._gl_from) * t)
        return self._gl_x

    def _x_step(self, ctx, now: float) -> float:
        """The stairs math (M9 cadence) on the dot field: 8 instant X marks
        per bar, half-beat cadence, converging 0.30 -> 0.70 (the mirror
        makes the two fields cross)."""
        if self.accent_due(now, getattr(ctx, "show", None),
                           LASER_BEAT_LEAD_S):
            self._stair_k += 1
            self._stair_t = now
            self._stair_half = False
        elif not self._stair_half and now - self._stair_t >= 0.5 * _beat_s(ctx):
            self._stair_k += 1
            self._stair_half = True
        return 0.30 + 0.40 * ((self._stair_k % 8) / 7.0)

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        if self._phrase_edge(ctx) and self._seen_phrase % 2 == 0:
            self._big = not self._big
            self._dark_until = now + _beat_s(ctx)
        peak = str(_frame(ctx, "look", "") or "") == "peak"
        if peak:
            bar = _bar_index(ctx)
            if bar != self._sc_bar:             # the tier latches per bar
                self._sc_bar = bar
                self._sc_on = _movers_held(ctx) and DUTY.allow_gesture(now)
        else:
            self._sc_on = False
        if self._sc_was and not self._sc_on:
            # leaving the stepped tier: the glide re-arrives through a gap
            self._dark_until = max(self._dark_until, now + _beat_s(ctx))
        self._sc_was = self._sc_on
        if self._sc_on and not _movers_held(ctx):
            # ONE FAST VOICE mid-bar: yield by going dark, never by
            # flipping the statement while lit (the stairs' own doctrine).
            DUTY.mark_gesture()
            for las in _lasers(ctx):
                las.on(False)
            return
        if self._sc_on:
            DUTY.mark_gesture()
            x = self._x_step(ctx, now)
        else:
            x = self._x_glide(ctx, now)
        energy = _clip01(_frame(ctx, "energy", 0.4))
        color, flow = palette_laser(ctx)
        size = (0.52 if self._big else 0.40) + 0.15 * energy
        for las in _lasers(ctx):
            las.color(color, min(flow, 16))
            las.pattern("dots", _dot_grid_sel())
            las.size(self._size_fx(_clip01(size)))
            las.rotate_angle(0.0)
            las.pos(x, 0.60)
            las.wave(0.0)
            las.on(now >= self._dark_until and not self._ov_dark)


class MatrixPop(LaserCue):
    """RB2 C4 — the beat-reactive dots voice: the dots answer to "the audio
    reactivity is good". Same accent scheduling as beat_step (halftime
    divider, last-bar quarter gate inherited), different family: size base
    0.32 POPS to 0.55 on the accent (0.25 s decay) AND the field yflips per
    accent — the free zero-motion editorial cut, so the matrix "jumps"
    left-right on the beat while popping. X steps per bar through mirrored
    marks; NO strobe budget spent (the last-bar gate is beat_step's own
    licensed CH1 accent, unbilled there and unbilled here)."""
    name, label = "matrix_pop", "Matrix Pop"
    MARKS = (0.40, 0.60, 0.50, 0.35)
    _i = 0
    _pop_t = -1e9
    _seen_bar = None
    _acc_n = 0
    _step_due = False
    _dark_until = -1.0

    def enter(self, ctx):
        super().enter(ctx)
        self._i = 0
        self._pop_t = -1e9
        self._seen_bar = None
        self._acc_n = 0
        self._step_due = False
        self._yf = False
        self._dark_until = _now(ctx) + _beat_s(ctx)   # an arrival, as always

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        ht = bool(_ctx_knobs(ctx).get("halftime", False))
        bar = _bar_index(ctx) // 2 if ht else _bar_index(ctx)
        if self._seen_bar is None:
            self._seen_bar = bar
        elif bar != self._seen_bar:
            self._seen_bar = bar
            self._step_due = True
        if self._step_due and _movers_held(ctx):
            # the mark step is an instant reposition — it defers while the
            # movers are the fast voice, exactly like beat_step's poses
            self._i = (self._i + 1) % len(self.MARKS)
            self._step_due = False
        if self.accent_due(now, getattr(ctx, "show", None),
                           LASER_BEAT_LEAD_S):
            self._acc_n += 1
            if not ht or self._acc_n % 2 == 0:
                self._pop_t = now
                self._yflip_flip()              # M11: the editorial cut
        pop = _clip01(1.0 - (now - self._pop_t) / 0.25)
        pp = _clip01(_frame(ctx, "phrase_pos", 0.0))
        gate_hz = 1.0 / ((2.0 if ht else 1.0) * _beat_s(ctx))
        color, _flow = palette_laser(ctx)
        for las in _lasers(ctx):
            las.color(color, 0)                 # palette FIXED — the pop is
            las.pattern("dots", _dot_scatter_sel())  # the moving dimension
            las.size(self._size_fx(0.32 + 0.23 * pop))
            las.rotate_angle(0.0)
            las.pos(self.MARKS[self._i], 0.58)
            las.wave(0.0)
            las.yflip(1.0 if self._yf else 0.0)
            if self._ov_dark or now < self._dark_until:
                las.on(False)
            elif pp > 0.875:
                # last bar of the phrase: the inherited quarter-note gate
                las.strobe(gate_hz, now)
            else:
                las.on(True)


class FanWipe(LaserCue):
    """RB2 C5 — "fast moving fans" as a held cue: a quiet parked fan
    between gestures, and on the bar-4/bar-8 turnarounds ONE 1-beat
    gesture, alternating: (a) the X WIPE — the M2 whip's eased sweep
    0.2 <-> 0.8, direction alternating, the mirror making the two fans
    wipe toward and THROUGH each other, exiting through the whip's 1-beat
    dark gap; (b) the FLYOVER — an eased 1-beat y round-trip
    0.90 -> 0.58 -> 0.90 (the fan dives over the room and returns — pure
    CH14 inside the calibrated band, galvo-instant, a gesture the movers
    physically cannot make). Both walk the _whip_start gate (movers held +
    the duty ledger) and cut to the dark beat if a mover snaps mid-sweep;
    the bar-4/bar-8 schedule IS the <= 2 gestures/phrase cap."""
    name, label = "fan_wipe", "Fan Wipe"
    _fw_kind = 0                  # 0 = X wipe, 1 = flyover (alternating)
    _fw_dir = False
    _fw_bar = None
    _dark_until = -1.0

    def enter(self, ctx):
        super().enter(ctx)
        self._fw_kind = 0
        self._fw_dir = False
        self._fw_bar = None
        self._dark_until = _now(ctx) + _beat_s(ctx)   # an arrival, as always
        self._whip_t0 = -1e9

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        if self._fw_render(ctx, now):           # a gesture in flight owns
            return                              # the frame
        bar = _bar_index(ctx)
        if self._fw_bar is None:
            self._fw_bar = bar
        elif bar != self._fw_bar:
            self._fw_bar = bar
            # the bar-4 / bar-8 turnarounds of the 8-bar phrase; launch
            # through the whip gate (ONE FAST VOICE + duty), alternating
            # the gesture and the wipe direction.
            if bar % 4 == 0 and self._whip_start(ctx):
                self._fw_kind ^= 1
                self._fw_dir = not self._fw_dir
                if self._fw_render(ctx, now):
                    return
        color, _flow = palette_laser(ctx)
        for las in _lasers(ctx):                # the held fan — quiet when
            las.color(color, 0)                 # pinned, palette fixed
            las.pattern("edge", 0.20)
            las.size(self._size_fx(0.48))
            las.rotate_angle(0.06)
            las.pos(0.5, 0.68)
            las.wave(0.0)
            las.on(now >= self._dark_until and not self._ov_dark)

    def _fw_render(self, ctx, now: float) -> bool:
        """Render the in-flight gesture; True when it owned the frame.
        The wipe is 1 beat of sweep + 1 beat of dark (the whip grammar);
        the flyover is a 1-beat round trip that hands straight back to the
        held fan. A mover turning fast mid-gesture cuts BOTH to the dark
        beat (ONE FAST VOICE) — never a statement flip while lit."""
        beat = _beat_s(ctx)
        age = now - self._whip_t0
        fly = self._fw_kind == 1
        span = beat if fly else 2.0 * beat
        if not 0.0 <= age < span:
            return False
        if age < beat and not _movers_held(ctx):
            self._whip_t0 = now - beat          # cut to the dark exit beat
            self._dark_until = max(self._dark_until, now + beat)
            DUTY.mark_gesture()
            for las in _lasers(ctx):
                las.on(False)
            return True
        DUTY.mark_gesture()
        if age >= beat:                         # the wipe's exit gap
            for las in _lasers(ctx):
                las.on(False)
            return True
        t = age / beat
        e = t * t * (3.0 - 2.0 * t)             # eased, felt not switched
        color, _flow = palette_laser(ctx)
        if fly:
            yt = 2.0 * t if t < 0.5 else 2.0 * (1.0 - t)  # out and back
            ye = yt * yt * (3.0 - 2.0 * yt)
            x, y = 0.5, 0.90 - 0.32 * ye        # 0.90 -> 0.58 -> 0.90
        else:
            lo, hi = (0.2, 0.8) if self._fw_dir else (0.8, 0.2)
            x, y = lo + (hi - lo) * e, 0.68
        for las in _lasers(ctx):
            las.color(color, 0)
            las.pattern("edge", 0.20)
            las.size(self._size_fx(0.48))
            las.rotate_angle(0.06)
            las.pos(x, y)
            las.wave(0.0)
            las.on(not self._ov_dark)
        return True


class MirrorCross(LaserCue):
    """RB2 C6 — mirrored fan crossings + the colour chase, alternating
    PHRASE statements behind the dark gap, one moving dimension at a time
    EVER: PHRASE A (geometry moves) — palette fixed colour, x stepping per
    half-bar through a triangle 0.35 -> 0.65 -> 0.35 over 4 bars (8
    instant marks; the mirror makes the fans step INTO each other and
    cross at center); PHRASE B (colour moves) — x parked at the crossed
    pose, the 8-seg band on a 0.25 forward flow: the colour chase running
    along the crossed blades (the ONE chase-tier license outside the drop
    machinery). No spin, no strobe."""
    name, label = "mirror_cross", "Mirror Cross"
    # the 4-bar triangle, one mark per half-bar (8 marks)
    MARKS = (0.35, 0.425, 0.50, 0.575, 0.65, 0.575, 0.50, 0.425)
    _color_phase = False
    _dark_until = -1.0
    _i = 0
    _hb_seen = None
    _step_due = False

    def enter(self, ctx):
        super().enter(ctx)
        self._color_phase = False
        self._dark_until = _now(ctx) + _beat_s(ctx)
        self._i = 0
        self._hb_seen = None
        self._step_due = False

    @staticmethod
    def _half_bar(ctx) -> int:
        """Half-bar counter on the same authority as _bar_index."""
        if bool(_frame(ctx, "beat_reliable", False)):
            return int(_frame(ctx, "beat_count", 0)) // 2
        return int(_frame(ctx, "pulse_count", 0)) // 2

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        if self._phrase_edge(ctx):
            # the statement alternates per phrase, behind the dark gap
            self._color_phase = not self._color_phase
            self._dark_until = now + _beat_s(ctx)
        color, _flow = palette_laser(ctx)
        if self._color_phase:
            x = 0.50                            # parked at the crossed pose;
            col, flow = SEG8_COLOR, _flow_forward(0.25)   # the COLOUR moves
        else:
            hb = self._half_bar(ctx)
            if self._hb_seen is None:
                self._hb_seen = hb
            elif hb != self._hb_seen:
                self._hb_seen = hb
                self._step_due = True
            if self._step_due and _movers_held(ctx):
                # instant galvo marks defer while the movers are the fast
                # voice — the same one-fast-voice posture as every step
                self._i = (self._i + 1) % len(self.MARKS)
                self._step_due = False
            x = self.MARKS[self._i]             # the GEOMETRY moves;
            col, flow = color, 0                # colour parked
        for las in _lasers(ctx):
            las.color(col, flow)
            las.pattern("edge", 0.20)
            las.size(self._size_fx(0.55))
            las.rotate_angle(0.10)              # parked; mirror opposes
            las.pos(x, 0.62)
            las.wave(0.0)
            las.on(now >= self._dark_until and not self._ov_dark)


# ══════════════════════════════════════════════════════════════════════
# v4.3 busk carriers, laser side (BUSKING §5 / SHOW_ARCHITECTURE 11.5
# deviation #69 closure; RB2 busking hooks)
# ══════════════════════════════════════════════════════════════════════
# The FLYOVER one-shot (the r3 FAN WIPE pad / the fan_wipe MOMENT): module-
# level state on purpose — the gesture belongs to the ROOM, whatever cue is
# active when the operator taps it, and a moment_t0 is one moment however
# many cue instances render around it.
_FLY = {"t0": -1e9, "seen": -1.0, "dark": False}


def _busk_flyover(cue, ctx) -> bool:
    """The fan_wipe MOMENT: one immediate 1-beat flyover over whatever cue
    is active — the crowd-pleaser button. Launches through the same gates
    as every fast gesture (movers held + the duty ledger); a refusal is a
    missing gesture, never a wrong one (deviation #69 doctrine). Returns
    True when the flyover owned this frame."""
    now = _now(ctx)
    beat = _beat_s(ctx)
    if str(_frame(ctx, "moment", "") or "") == "fan_wipe":
        t0 = float(_frame(ctx, "moment_t0", 0.0) or 0.0)
        if t0 > 0.0 and t0 != _FLY["seen"]:
            _FLY["seen"] = t0
            if _movers_held(ctx) and DUTY.allow_gesture(now):
                _FLY["t0"] = now
                _FLY["dark"] = False
    age = now - _FLY["t0"]
    if not 0.0 <= age < beat:
        return False
    if not _FLY["dark"] and not _movers_held(ctx):
        _FLY["dark"] = True                     # ONE FAST VOICE: cut dark
    DUTY.mark_gesture()
    if _FLY["dark"]:
        for las in _lasers(ctx):
            las.on(False)
        return True
    t = age / beat
    yt = 2.0 * t if t < 0.5 else 2.0 * (1.0 - t)
    ye = yt * yt * (3.0 - 2.0 * yt)
    color, _flow = palette_laser(ctx)
    for las in _lasers(ctx):
        las.color(color, 0)
        las.pattern("edge", 0.20)
        las.size(0.48)
        las.rotate_angle(0.06)
        las.pos(0.5, 0.90 - 0.32 * ye)          # the dive, and back
        las.wave(0.0)
        las.on(True)
    return True


def _busk_gate(cue, ctx) -> None:
    """The held STROBE-GATE (r7): gate CH1 over whatever the cue just drew.
    Billed through the ACTIVE cue's _strobe_grant — the one strobe path —
    so the operator's STROBE-RATE, the profile caps and the room budget
    all bind exactly as they do for the show's own strobes; the fixture's
    structural caps (LASER_STROBE_MAX_HZ, 10 Hz) still sit underneath.
    A spent budget renders the cue's steady emission, never a free gate."""
    held = _frame(ctx, "busk_hold", ()) or ()
    if "strobe_gate" not in held:
        return
    hz = cue._strobe_grant(ctx, 9.0)
    if hz <= 0.0:
        return
    now = _now(ctx)
    for las in _lasers(ctx):
        if las.ch[las.SWITCH] > 0:
            las.strobe(hz, now)


def render_cue(cue, ctx) -> bool:
    """Run a cue under invariant 1's exception rule: if it raises, this frame is
    DARK rather than whatever half-written state it left behind. DMXShow should
    call this instead of cue.render() directly.

    Also the coordination law's metering point (CHOREOGRAPHY 8.5): the frame's
    duty marks are committed here with the frame's dt, so the DUTY ledger sees
    exactly the frames the wire saw — no cue has to remember to bill itself.
    The mover-motion watcher is warmed here EVERY frame (the movers rendered
    just before us), so a gesture launch always judges "are the movers the
    fast voice?" against the previous frame, never against stale history."""
    ok = True
    try:
        _movers_held(ctx)                    # warm the one-fast-voice watcher
    except Exception:  # noqa: BLE001
        pass
    try:
        # v4.3 deviation #69: the fan_wipe MOMENT (busk one-shot) owns its
        # beat over whatever cue is cast; neutral frames never reach it.
        if not _busk_flyover(cue, ctx):
            cue.render(ctx)
    except Exception as e:  # noqa: BLE001
        log.exception("laser cue render error: %s", e)
        for las in _lasers(ctx):
            try:
                las.on(False)
            except Exception:  # noqa: BLE001
                pass
        ok = False
    try:
        # v4.3 deviation #69: the held STROBE-GATE gates whatever emission
        # survived above (billed via the cue's _strobe_grant — never free).
        _busk_gate(cue, ctx)
    except Exception:  # noqa: BLE001 — a busk overlay must never tear a frame
        pass
    try:
        lit = any(las.ch[las.SWITCH] > 0 for las in _lasers(ctx))
        DUTY.commit(_now(ctx), _dt(ctx), lit)
    except Exception:  # noqa: BLE001 — metering must never darken a frame
        pass
    return ok


# Registry — order defines the dashboard / cue-list ordering. RB2: the
# 15-name registry (5 new cues; every v2/v4 name kept STABLE so dashboard
# chips and busking pads survive; geo 0.50 retired as a carrier, not a name).
LASER_CUES: dict = {
    c.name: c for c in (
        Off, AmbientLines, SkyFan, ConvergeDiverge, GradientLine, DotScan,
        BeatStep, MatrixPop, FanWipe, MirrorCross,
        ScissorPhrase, BuildSpin, DropBurst, BreakdownDots, DuelingPillars,
    )
}
CUE_ORDER = ["off", "ambient_lines", "sky_fan", "converge_diverge",
             "gradient_line", "dot_scan", "beat_step", "matrix_pop",
             "fan_wipe", "mirror_cross", "scissor", "build_spin",
             "drop_burst", "breakdown_dots", "pillars"]

# ── The `authored` cue (RL-BRIEF §4.4) ────────────────────────────────
# Imported LAST so laser_authored can import every helper above without a
# circular-import dance, and registered into LASER_CUES (which is what
# DMXShow._resolve_cue looks a name up in) but deliberately NOT into
# CUE_ORDER: that list builds the dashboard chips and the 8x8 busk grid,
# and an authored show's cue is not a buskable look — with no schedule on
# the frame it renders dark, which is right for a show and useless as a pad.
# A failure here degrades the rig to the 15-cue registry instead of taking
# the whole laser module down with it.
# `from . import <mod>` (never `from .mod import <name>`) so the import is
# safe in BOTH directions: when laser_authored is imported first it is
# already in sys.modules, half-built, and asking it for a name it has not
# defined yet would raise. It registers itself on its own last line.
try:                                                        # noqa: E402
    from . import laser_authored as _laser_authored         # noqa: F401,E402
except Exception:  # noqa: BLE001
    log.exception("dmx.laser_authored unavailable - the `authored` cue is "
                  "not registered; an authored show will resolve to `off`")
