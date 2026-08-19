"""apc.mapping — the semantic map of the APC mini mk2 surface (JAM map v2).

Normative sources: BUSKING.md §5 (the user-ordered 2026-08-19 remap — it
REPLACES the §1/RE frozen map by direct order), RE §"Pad grid" (note ranges,
LED grammar, button and fader tables — still normative for the protocol).

Three rules govern this file:

  1. **pad_note() is the single source of pad geometry.** RE's orientation
     (note = row_from_bottom*8 + col_from_left, 0x00 bottom-left) is what the
     vendor diagram and the JS library agree on; bench test #2 settles it for
     real. If the bench says otherwise, PAD_ORIGIN_BOTTOM_LEFT flips and
     nothing else in the package changes.

  2. **The 8x8 map is the ONE table** (BUSKING §5.2): the dashboard BUSK grid
     mirrors it name-for-name and the map-parity tests regenerate from it.
     Rows, bottom (r1) to top (r8):

        r1  JAM ROW        — 8 impact altitudes, the semi-auto instrument
        r2  MOMENTS        — BIG DROP · gasp · room_wave · sheet_drop ·
                             crowd-dip (apron) · scissor_arm · unison_hit ·
                             jam-clear
        r3  LASERS         — whip · gradient-line · fan-wipe · dots-scan ·
                             laser-dark (HOLD) · AUTO
        r4  BOOTH 5-8      — per-fixture pads (TAP flash / HOLD solo)
        r5  BOOTH 1-4      — per-fixture pads
        r6  MID MOVERS     — mid1-4 per-fixture + floor-line flash +
                             floor-solo toggle
        r7  STROBE         — chase A (tap-latch block) + five HOLD strobes,
                             all budget-metered
        r8  WLED STRIPS    — led programs/gestures + strobe_wall (HOLD) +
                             strips-dark (HOLD) + AUTO

     Columns 7-8 span r3-r8 as the COLOR SCHEMES block: 12 slots = the 11
     palettes + AUTO. Rows r1-r2 span all 8 columns.

  3. **Phase-1 gating**: a pad lights only when the endpoint behind it exists.
     Availability is derived from the published state — an explicit
     `busk.caps` list when the server offers one, otherwise inferred from the
     presence of the state fields each feature publishes. An unavailable pad
     renders dark AND refuses to dispatch: a dark pad that still fires is the
     worst of both worlds on a dark stage.

Nothing here imports MIDI, threads or the Director. It is tables plus pure
functions, which is why the whole busk map is testable in microseconds.
"""
from __future__ import annotations

from typing import Dict, FrozenSet, Iterable, List, Optional, Sequence, Tuple

# ── Protocol constants (Akai APC mini mk2 Communications Protocol v1.0) ──
PAD_LO, PAD_HI = 0x00, 0x3F              # 64 RGB pads
TRACK_LO, TRACK_HI = 0x64, 0x6B          # 8 single-colour track buttons
SCENE_LO, SCENE_HI = 0x70, 0x77          # 8 single-colour scene buttons
SHIFT_NOTE = 0x7A                        # modifier only, HAS NO LED
FADER_CC: Tuple[int, ...] = tuple(range(0x30, 0x39))   # 9 faders, ch 0
MASTER_CC = 0x38                         # fader 9 = GRAND MASTER
N_BANKS = 8                              # scene column = banks A..H

# Pad LED behaviour is selected by the MIDI CHANNEL (0-based on the wire).
CH_10, CH_25, CH_50, CH_65, CH_75, CH_90, CH_100 = 0, 1, 2, 3, 4, 5, 6
CH_PULSE_16, CH_PULSE_8, CH_PULSE_4, CH_PULSE_2 = 7, 8, 9, 10
CH_BLINK_24, CH_BLINK_16, CH_BLINK_8, CH_BLINK_4, CH_BLINK_2 = 11, 12, 13, 14, 15
# Single-colour buttons are ALWAYS status 0x90; the velocity is the state.
SINGLE_OFF, SINGLE_ON, SINGLE_BLINK = 0x00, 0x01, 0x02

# Palette velocities (RE's row-colour column).
C_OFF = 0
C_WHITE = 3
C_RED = 5
C_AMBER = 96          # RE r6
C_YELLOW = 13
C_PHOSPHOR = 28       # RE r4, #4CFF88 ~ the CRT phosphor
C_GREEN = 21
C_CYAN = 37           # RE r5
C_BLUE = 45
C_VIOLET = 48         # RE r2
C_MAGENTA = 53
C_ORANGE = 9
C_TEAL = 33
C_LIME = 17

# Palette pads carry their own swatch (RE r3 "per-palette swatch"). Nearest
# APC palette entries to the show palettes; cosmetic, not load-bearing.
PALETTE_SWATCH: Dict[str, int] = {
    "dusk": C_VIOLET, "ocean": C_CYAN, "bloodmoon": C_RED, "ultra": C_BLUE,
    "mono": C_WHITE, "jungle": C_GREEN, "candy": C_MAGENTA, "aurora": C_TEAL,
    "ember": C_ORANGE, "toxic": C_LIME, "voltage": C_YELLOW,
}

# ── Pad geometry — the ONE function that knows the orientation ──────────
PAD_ORIGIN_BOTTOM_LEFT = True    # RE: vendor diagram + JS lib agree


def pad_note(row: int, col: int) -> int:
    """row 0 = BOTTOM row (r1), col 0 = left. The orientation flip that
    the bench may demand is this function and nothing else."""
    if not (0 <= row <= 7 and 0 <= col <= 7):
        raise ValueError("pad out of range: row=%r col=%r" % (row, col))
    if PAD_ORIGIN_BOTTOM_LEFT:
        return row * 8 + col
    return (7 - row) * 8 + col


def note_pad(note: int) -> Tuple[int, int]:
    """Inverse of pad_note(): (row_from_bottom, col_from_left)."""
    if not (PAD_LO <= note <= PAD_HI):
        raise ValueError("not a pad note: %r" % (note,))
    row, col = divmod(note, 8)
    return (row if PAD_ORIGIN_BOTTOM_LEFT else 7 - row), col


def is_pad(note: int) -> bool:
    return PAD_LO <= note <= PAD_HI


def is_track(note: int) -> bool:
    return TRACK_LO <= note <= TRACK_HI


def is_scene(note: int) -> bool:
    return SCENE_LO <= note <= SCENE_HI


# ── Capability gating (phase 1) ─────────────────────────────────────────
# Two probe classes, because the server publishes two kinds of evidence:
#
#   CAP_PROBES  — the field's PRESENCE proves the endpoint shipped. Its value
#                 may legitimately be empty ("" pose, "" moment, 0.0 dim).
#   CAP_TRUTHY  — a REGISTRY or an availability flag: present-but-empty means
#                 the vocabulary is not there (or the zone is uncalibrated),
#                 and the pads must stay dark.
#
# An explicit `busk.caps` list from the server overrides all of it, and a
# command that dispatch_command answers with None (its documented "this
# server is older than your pad map") retires the capability at runtime —
# see ApcBridge._dispatch.
CAP_PROBES: Dict[str, Tuple[str, ...]] = {
    "mover": ("mover_program",),
    "laser": ("laser_cue",),
    "palette": ("palette",),
    "look": ("look",),
    "led": ("led_program", "led_active"),
    "pose": ("pose", "pose_active"),
    "drop": ("bars_to_drop",),           # /manual_drop is as old as the rig
    "bigdrop": ("bigdrop", "big_drop", "drop_arc"),
    "arm": ("laser_armed",),
    "mode": ("mode",),
    "master": ("grand_master",),
    "dim": ("dims",),
    "strobe_rate": ("strobe_rate",),
    "speed": ("speed", "motion_scale"),
    "arc": ("night_arc",),
    "triangle": ("triangle_on", "triangle_dim", "triangle_available"),
    "resume": ("blackout",),
    "relock": ("lock_state", "songlock"),
    "tap": ("bpm", "beat_reliable"),
    "jam": (),                           # published as busk.jam (see caps())
    "never": (),                         # reserved holes: never available
}

CAP_TRUTHY: Dict[str, Tuple[str, ...]] = {
    "led": ("led_programs",),
    "pose": ("poses",),
    "pose_apron": ("apron_available",),   # False = uncalibrated/disabled zone
    "moment": ("moments",),               # the REGISTRY, not the published
                                          # `moment` field (write-only in v3)
    "flash": ("momentaries",),
    "drop_seq": ("drop_seqs",),
    "dim": ("dim_surfaces",),
    "src": ("audio_sources",),
    "jam": ("fixtures",),                 # the per-fixture/jam registry
}


class StateView:
    """Read-only lens over whatever `state()` returns.

    Tolerates three shapes so Team A's wiring choice cannot break the bridge:
    the show block itself, the whole 30 Hz WS payload (`{"show": {...}}`), or
    None/{} when no Director is running (which renders the grid dark).
    """

    def __init__(self, raw) -> None:
        raw = raw if isinstance(raw, dict) else {}
        self.raw = raw
        inner = raw.get("show")
        self.show = inner if isinstance(inner, dict) else raw
        busk = self.show.get("busk")
        if not isinstance(busk, dict):
            busk = raw.get("busk") if isinstance(raw.get("busk"), dict) else {}
        self.busk = busk
        self.present = bool(self.show)

    def get(self, key: str, default=None):
        if key in self.show:
            return self.show[key]
        return self.raw.get(key, default)

    def has(self, key: str) -> bool:
        return key in self.show or key in self.raw

    def names(self, key: str) -> FrozenSet[str]:
        v = self.busk.get(key)
        if isinstance(v, dict):
            return frozenset(str(x) for x in v.values() if x)
        if isinstance(v, (list, tuple, set, frozenset)):
            return frozenset(str(x) for x in v if x)
        return frozenset()

    def jam(self) -> dict:
        """The busk block's jam sub-block ({} = no jam layer)."""
        j = self.busk.get("jam")
        return j if isinstance(j, dict) else {}

    def caps(self) -> FrozenSet[str]:
        """Explicit publication wins; inference fills the rest."""
        if not self.present:
            return frozenset()
        out = set(str(c) for c in (self.busk.get("caps") or ()) if c)
        for cap, probes in CAP_PROBES.items():
            if probes and any(self.has(p) for p in probes):
                out.add(cap)
        for cap, probes in CAP_TRUTHY.items():
            if any(bool(self.get(p)) for p in probes):
                out.add(cap)
        # The jam layer announces itself through the busk block itself: a
        # Director that runs the JamConductor publishes busk.jam.
        if self.jam():
            out.add("jam")
        return frozenset(out)


# ── Pad specs ───────────────────────────────────────────────────────────
class PadSpec:
    """One cell of the 8x8 map.

    kind:
      "latch"     — TAP pins an override (dispatch on press only)
      "momentary" — press AND release dispatch (with keepalives while held).
                    Carries both the hold-only strobe class AND the §5
                    tap/hold per-fixture + jam grammar: the SERVER decides
                    tap-vs-hold from the press/release timing, so the surface
                    stays dumb and the dead-man stays the guarantee.
      "oneshot"   — TAP fires a queued/quantised event (press only)
      "hole"      — authored later; dark, inert, position reserved
    """

    __slots__ = ("label", "cap", "kind", "cmd", "color", "active", "latch",
                 "name", "shift_cmd")

    def __init__(self, label: str, cap: str, kind: str,
                 cmd: Optional[dict] = None, color: Optional[int] = None,
                 active: Optional[Tuple[str, object]] = None,
                 latch: Optional[Tuple[str, object]] = None,
                 name: str = "", shift_cmd: Optional[dict] = None) -> None:
        self.label = label
        self.cap = cap
        self.kind = kind
        self.cmd = cmd
        self.color = color
        self.active = active
        self.latch = latch
        self.name = name or label
        self.shift_cmd = shift_cmd

    def commands(self, pressed: bool, shift: bool = False) -> List[dict]:
        """The command dicts this pad dispatches. Never touches the Director:
        the bridge has exactly one authority path, the same one the browser
        uses."""
        if self.kind == "hole" or self.cmd is None:
            return []
        if self.kind == "momentary":
            c = dict(self.cmd)
            c["on"] = bool(pressed)
            return [c]
        if not pressed:
            return []                      # taps ignore note-off entirely
        if shift and self.shift_cmd is not None:
            return [dict(self.shift_cmd)]
        return [dict(self.cmd)]


HOLE = PadSpec("", "never", "hole")


def _latch(label: str, cap: str, cmd_type: str, key: str, value: str,
           active_field: str, latch_field: str,
           color: Optional[int] = None) -> PadSpec:
    return PadSpec(label, cap, "latch", {"type": cmd_type, key: value},
                   color=color, active=(active_field, value),
                   latch=(latch_field, value), name=value,
                   shift_cmd={"type": cmd_type, key: "auto"})


def _auto(label: str, cap: str, cmd_type: str, key: str, latch_field: str,
          color: Optional[int] = None) -> PadSpec:
    """The AUTO pad of a row: clears the override, lit while nothing is
    pinned (RF: 'AUTO-chosen = solid, no pin')."""
    return PadSpec(label, cap, "latch", {"type": cmd_type, key: "auto"},
                   color=color, active=(latch_field, None), name="auto")


def _flash(name: str, color: int = C_RED) -> PadSpec:
    """A HOLD-ONLY momentary carrier (the server dead-man is the guarantee).
    Strobe-class carriers spend the room budget while held (BUSKING §3/§5)."""
    return PadSpec(name, "flash", "momentary",
                   {"type": "momentary", "name": name}, color=color,
                   name=name)


def _moment(name: str, color: int = C_WHITE) -> PadSpec:
    return PadSpec(name, "moment", "oneshot",
                   {"type": "moment", "name": name}, color=color,
                   active=("moment", name), name=name)


def _jam(alt: int) -> PadSpec:
    """r1 JAM ROW (BUSKING §5.1): pad = IMPACT ALTITUDE 1..8. TAP = a
    16th-quantized orchestrated impact; HOLD = the altitude's sustained
    form. Momentary on the wire — the JamConductor reads the timing."""
    return PadSpec("jam%d" % alt, "jam", "momentary",
                   {"type": "jam", "alt": alt}, color=C_MAGENTA,
                   name="jam%d" % alt)


def _fixture(name: str, color: Optional[int] = None) -> PadSpec:
    """A per-fixture pad (§5 rows r4-r6): TAP = beat-quantized flash on THAT
    head (accent path), HOLD = solo-hold with the room dimmed 0.3 around it.
    Momentary on the wire; the server times the tap/hold split."""
    return PadSpec(name, "jam", "momentary",
                   {"type": "jam_fixture", "fixture": name}, color=color,
                   name=name)


# ── Row vocabularies (the ONE table both surfaces regenerate from) ──────
JAM_FIXTURES_MID = ("mid1", "mid2", "mid3", "mid4")
JAM_FIXTURES_BOOTH = ("booth1", "booth2", "booth3", "booth4",
                      "booth5", "booth6", "booth7", "booth8")

# r8 WLED STRIPS: led programs/gestures.
_STRIP_LATCHES = ("depth_wave", "beat_bloom")
# r7 STROBE OPTIONS (all budget-metered; HOLD except chase A's block latch).
_STROBE_HOLDS = ("strobe_front", "strobe", "led_strobe", "strobe_gate",
                 "strobe_bar")
# r3 LASERS. v4.4 (RB2 busking hooks, user order — the map grew this week):
# the latching pads now carry the NEW vocabulary — GRAD LINE pins the real
# rainbow-gradient line (gradient_line, not its palette sibling
# ambient_lines) and DOTS pins the scanning field (dot_scan, not the
# breakdown starfield). Same row grammar, same routes (set_laser_override).
_LASER_LATCHES = {"gradient": "gradient_line", "dots": "dot_scan"}

# The COLOR SCHEMES block (cols 7-8, r3-r8): 11 palettes + AUTO, read
# top-down the way §5 lists it (r8 col7 first, AUTO bottom-right at r3 col8).
PALETTES_IN_ORDER = ("dusk", "ocean", "bloodmoon", "ultra", "mono", "jungle",
                     "candy", "aurora", "ember", "toxic", "voltage")


def _palette_pad(name: str) -> PadSpec:
    return _latch(name, "palette", "force_palette", "name", name,
                  "palette", "palette_override",
                  PALETTE_SWATCH.get(name, C_WHITE))


def _palette_cells() -> Dict[Tuple[int, int], PadSpec]:
    """(row, col) -> PadSpec for the 12-slot palette block."""
    slots = []
    for row in range(7, 1, -1):          # r8 down to r3
        slots.append((row, 6))
        slots.append((row, 7))
    specs = [_palette_pad(p) for p in PALETTES_IN_ORDER]
    specs.append(_auto("auto", "palette", "force_palette", "name",
                       "palette_override", C_WHITE))
    return dict(zip(slots, specs))


def _pad_row(row: int, bank: int) -> Tuple[PadSpec, ...]:
    """Build one row of one bank. Called once at import; the result is frozen
    into PADS below. Bank A carries the whole JAM map v2; the other banks are
    reserved growth space (holes)."""
    def fill(specs: Sequence[PadSpec], cols: int = 8) -> List[PadSpec]:
        out = list(specs)[:cols]
        while len(out) < cols:
            out.append(HOLE)
        return out

    if bank != 0:
        return tuple(fill([]))

    pal = _palette_cells()

    if row == 0:                                   # r1 JAM ROW (full 8)
        return tuple(fill([_jam(a) for a in range(1, 9)]))
    if row == 1:                                   # r2 MOMENTS (full 8)
        return tuple(fill([
            PadSpec("bigdrop", "bigdrop", "oneshot", {"type": "bigdrop"},
                    color=C_RED, name="bigdrop"),
            _flash("gasp"),
            _moment("room_wave"),
            _moment("sheet_drop"),
            # crowd-dip = the CHOREOGRAPHY 10.1 apron moment (the movers
            # dive off the ceiling and wash the crowd's feet). Gated on the
            # calibrated zone (pose_apron truthy probe) — an uncalibrated
            # rig keeps the pad dark, same refusal every apron path makes.
            PadSpec("crowd_dip", "pose_apron", "oneshot",
                    {"type": "moment", "name": "crowd_dip"}, color=C_VIOLET,
                    active=("moment", "crowd_dip"), name="crowd_dip"),
            _moment("scissor_arm"),
            _moment("unison_hit"),
            PadSpec("jam_clear", "jam", "oneshot", {"type": "jam_clear"},
                    color=C_MAGENTA, name="jam_clear"),
        ]))

    # rows r3-r8: cols 1-6 are the function, cols 7-8 the palette block
    if row == 2:                                   # r3 LASERS
        base = [
            _moment("beam_whip", C_CYAN),
            _latch("gradient", "laser", "set_laser_override", "cue",
                   _LASER_LATCHES["gradient"], "laser_active",
                   "laser_override", C_CYAN),
            _moment("fan_wipe", C_CYAN),
            _latch("dots", "laser", "set_laser_override", "cue",
                   _LASER_LATCHES["dots"], "laser_active", "laser_override",
                   C_CYAN),
            _flash("lasers_dark", C_CYAN),
            _auto("auto", "laser", "set_laser_override", "cue",
                  "laser_override", C_CYAN),
        ]
    elif row == 3:                                 # r4 BOOTH MOVERS 5-8
        base = fill([_fixture(n) for n in JAM_FIXTURES_BOOTH[4:]], 6)
    elif row == 4:                                 # r5 BOOTH MOVERS 1-4
        base = fill([_fixture(n) for n in JAM_FIXTURES_BOOTH[:4]], 6)
    elif row == 5:                                 # r6 MIDDLE 4 MOVERS
        base = [_fixture(n, C_ORANGE) for n in JAM_FIXTURES_MID] + [
            PadSpec("floor_flash", "jam", "oneshot",
                    {"type": "jam_flash", "fixture": "floor"},
                    color=C_ORANGE, name="floor_flash"),
            PadSpec("floor_solo", "jam", "latch",
                    {"type": "jam_solo", "fixture": "floor"},
                    color=C_ORANGE, latch=("floor_solo", True),
                    name="floor_solo",
                    shift_cmd={"type": "jam_solo", "fixture": "floor",
                               "clear": True}),
        ]
    elif row == 6:                                 # r7 STROBE OPTIONS
        base = [
            # chase A: TAP latches the strobe chase for ONE BLOCK (8 bars,
            # self-expiring — "tap-latch block"); never an open-ended latch,
            # so the hold-only strobe doctrine keeps its teeth.
            PadSpec("chase A", "moment", "oneshot",
                    {"type": "moment", "name": "strobe_chase"}, color=C_RED,
                    active=("moment", "strobe_chase"), name="strobe_chase"),
            _flash("strobe_front"),           # spatial front/floor (HOLD)
            _flash("strobe"),                 # all-12 unison (HOLD)
            _flash("led_strobe"),             # ceiling wall (HOLD)
            _flash("strobe_gate"),            # laser gate (HOLD)
            _flash("strobe_bar"),             # full-room bar (HOLD)
        ]
    elif row == 7:                                 # r8 WLED STRIPS
        base = [
            _latch("depth_wave", "led", "set_led_override", "program",
                   "depth_wave", "led_active", "led_override", C_PHOSPHOR),
            _latch("beat_bloom", "led", "set_led_override", "program",
                   "beat_bloom", "led_active", "led_override", C_PHOSPHOR),
            _moment("white_pop", C_PHOSPHOR),
            _flash("led_strobe", C_PHOSPHOR),  # strobe_wall, HOLD
            _flash("strips_dark", C_PHOSPHOR),
            _auto("auto", "led", "set_led_override", "program",
                  "led_override", C_PHOSPHOR),
        ]
    else:
        base = []

    out = fill(base, 6)
    out.append(pal.get((row, 6), HOLE))
    out.append(pal.get((row, 7), HOLE))
    return tuple(out)


# PADS[bank][row] -> 8 PadSpecs (col 0 = left). Regenerated from §5.
PADS: Tuple[Tuple[Tuple[PadSpec, ...], ...], ...] = tuple(
    tuple(_pad_row(row, bank) for row in range(8)) for bank in range(N_BANKS))

ROW_LABELS = ("JAM", "MOMENTS", "LASERS", "BOOTH 5-8", "BOOTH 1-4",
              "MID MOVERS", "STROBE", "STRIPS")
ROW_COLORS = (C_MAGENTA, C_WHITE, C_CYAN, C_AMBER, C_AMBER, C_ORANGE,
              C_RED, C_PHOSPHOR)


def pad_spec(note: int, bank: int = 0) -> PadSpec:
    """The meaning of a pad note in a bank. Out-of-range banks are
    empty (all holes), never an exception mid-show."""
    row, col = note_pad(note)
    if not (0 <= bank < N_BANKS):
        return HOLE
    return PADS[bank][row][col]


def pad_color(spec: PadSpec, row: int) -> int:
    return spec.color if spec.color is not None else ROW_COLORS[row]


# ── Track row (RE: 0x64-0x6B = MODE·ARM·TAP·SRC·TRI·RESUME·RESEARCH·PAGE) ──
# PANIC is deliberately absent from every table in this file (BUSKING §3:
# "PANIC never binds to the APC"). test_apc_bridge asserts that absence.
class TrackSpec:
    __slots__ = ("label", "cap", "action")

    def __init__(self, label: str, cap: str, action: str) -> None:
        self.label, self.cap, self.action = label, cap, action


TRACKS: Tuple[TrackSpec, ...] = (
    TrackSpec("MODE", "mode", "mode"),
    TrackSpec("ARM", "arm", "arm"),            # two-step, in-bridge
    TrackSpec("TAP", "tap", "tap"),
    TrackSpec("SRC", "src", "src"),
    TrackSpec("TRI", "triangle", "triangle"),
    TrackSpec("RESUME", "resume", "resume"),
    TrackSpec("RESEARCH", "relock", "relock"),
    TrackSpec("PAGE", "", "page"),             # bridge-local: bank cycle
)


def track_spec(note: int) -> Optional[TrackSpec]:
    if not is_track(note):
        return None
    return TRACKS[note - TRACK_LO]


# ── Faders (RE: CC 0x30-0x38, ch 0, 0-127 absolute) ────────────────────
class FaderSpec:
    __slots__ = ("label", "cap", "cmd")

    def __init__(self, label: str, cap: str, cmd: Optional[dict]) -> None:
        self.label, self.cap, self.cmd = label, cap, cmd

    def command(self, v01: float) -> List[dict]:
        if self.cmd is None:
            return []
        c = dict(self.cmd)
        c["v"] = v01
        return [c]


FADERS: Dict[int, FaderSpec] = {
    0x30: FaderSpec("MOVERS", "dim", {"type": "set_dim", "surface": "movers"}),
    0x31: FaderSpec("LASERS", "dim", {"type": "set_dim", "surface": "lasers"}),
    0x32: FaderSpec("CEILING", "dim", {"type": "set_dim",
                                       "surface": "ceiling"}),
    0x33: FaderSpec("TRIANGLE", "triangle", {"type": "set_triangle_dim"}),
    0x34: FaderSpec("STROBE-RATE", "strobe_rate", {"type": "set_strobe_rate"}),
    0x35: FaderSpec("SPEED", "speed", {"type": "set_speed"}),
    0x36: FaderSpec("NIGHT-ARC", "arc", {"type": "set_arc"}),
    0x37: FaderSpec("SPARE", "never", None),
    0x38: FaderSpec("GRAND MASTER", "master", {"type": "set_master"}),
}


# ── LED state grammar (RE R5) ──────────────────────────────────────────
LED_DARK, LED_AVAIL, LED_AUTO = "dark", "avail", "auto"
LED_LATCH, LED_PENDING, LED_HELD = "latch", "pending", "held"


def available(spec, caps: FrozenSet[str]) -> bool:
    """Phase-1 gate. An empty cap string means 'always'; 'never' is a hole."""
    cap = getattr(spec, "cap", "")
    if getattr(spec, "kind", "") == "hole" or cap == "never":
        return False
    if not cap:
        return True
    return cap in caps


def pad_led_state(spec: PadSpec, view: StateView, caps: FrozenSet[str],
                  held: Iterable[str] = (),
                  pending: Iterable[str] = ()) -> str:
    """Which of RE R5's six states this pad is in, in precedence order.

    Held beats pending beats latched beats auto-running beats merely
    available — the operator's own finger outranks every inference.

    JAM ECHO (BUSKING §5.1): while an echo loop runs, the jam row pulses
    on-beat — expressed through the EXISTING busk LED grammar as LED_HELD
    (0x99 pulse 1/4), so no surface needs a new wire state.
    """
    if not available(spec, caps):
        return LED_DARK
    if (spec.cmd is not None and spec.cmd.get("type") == "jam"
            and bool(view.jam().get("echo"))):
        return LED_HELD                       # pulse-on-echo
    name = spec.name
    if name and (name in set(held) or name in view.names("held")):
        return LED_HELD
    if name and (name in set(pending) or name in view.names("pending")):
        return LED_PENDING
    if spec.latch is not None:
        field, value = spec.latch
        if view.get(field, None) == value and value is not None:
            return LED_LATCH
    if name and name in view.names("latched"):
        return LED_LATCH
    if spec.active is not None:
        field, value = spec.active
        cur = view.get(field, "__missing__")
        if cur != "__missing__" and cur == value:
            return LED_AUTO
    if name and name in view.names("active"):
        return LED_AUTO
    return LED_AVAIL
