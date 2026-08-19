"""apc.mapping — the FROZEN semantic map of the APC mini mk2 surface.

Normative sources: RE §"Pad grid" (rows, note ranges, row colours, button and
fader tables) and RF's BUSK wireframe (which pad is which, left to right).
BUSKING §1 is the command contract those pads dispatch into.

Three rules govern this file:

  1. **pad_note() is the single source of pad geometry.** RE's orientation
     (note = row_from_bottom*8 + col_from_left, 0x00 bottom-left) is what the
     vendor diagram and the JS library agree on; bench test #2 settles it for
     real. If the bench says otherwise, PAD_ORIGIN_BOTTOM_LEFT flips and
     nothing else in the package changes.

  2. **The 8x8 map is FROZEN** (RF risk "spatial-memory regression"): pads may
     light up later, they may never move. Rows, columns and bank-A contents
     below are the contract; unauthored slots are reserved holes, not free
     space.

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
    """row 0 = BOTTOM row (RF's r1), col 0 = left. The orientation flip that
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
        return frozenset(out)


# ── Pad specs ───────────────────────────────────────────────────────────
class PadSpec:
    """One frozen cell of the 8x8 map.

    kind:
      "latch"     — TAP pins an override (dispatch on press only)
      "momentary" — HOLD only (dispatch on press AND release; never latchable)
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


# ── ROW 1 (bottom) — FLASH, hold-only, red ──────────────────────────────
# RF's r1 wireframe verbatim: [STB][BLND][GASP][BLK][swpL][swpR][cnpy][DROP].
# BUSKING §1.3's APRON-hold has no bank-A cell in that layout, so it lives at
# bank B col 0 (recorded as a deviation) — the layout is normative, and a pad
# may never move once frozen.
_FLASH_A = ("strobe", "blinder", "gasp", "blackout",
            "sweep_l", "sweep_r", "canopy", "drop")
_FLASH_B = ("apron",)


def _flash(name: str) -> PadSpec:
    return PadSpec(name, "flash", "momentary",
                   {"type": "momentary", "name": name}, color=C_RED,
                   name=name)


# ── ROW 2 — POSE / ZONE, violet ─────────────────────────────────────────
# BUSKING §1.7 vocabulary. APRON is the RF wireframe's DTILT booth-down zone,
# renamed in v4; it carries its own capability because the zone refuses when
# uncalibrated or disabled (BUSKING §3).
_POSES = ("wall", "fan", "fan_tight", "cross", "crown", "focus", "sky",
          "apron")

# ── ROW 3 — PALETTE, per-palette swatch ────────────────────────────────
_PALETTES_A = ("dusk", "ocean", "bloodmoon", "ultra",
               "mono", "jungle", "candy", "aurora")
_PALETTES_B = ("ember", "toxic", "voltage")

# ── ROW 4 — LED PROGRAM, phosphor ──────────────────────────────────────
_LED_A = ("breathe", "embers", "depth_wave", "row_tide",
          "beat_bloom", "starfield", "charge")
_LED_B = ("shockwave", "afterglow_embers", "strobe_wall")

# ── ROW 5 — LASER CUE, cyan ────────────────────────────────────────────
_LASER_A = ("off", "ambient_lines", "sky_fan", "beat_step",
            "build_spin", "drop_burst", "breakdown_dots")
_LASER_B = ("converge_diverge", "scissor", "pillars")

# ── ROW 6 — MOVER PROGRAM, amber ───────────────────────────────────────
_MOVER_A = ("drift", "line_wave", "crossover", "phrase_fan",
            "center_bloom", "build_rise", "drop_slam", "breakdown_drift")
# v4.1 ring recast (CHOREOGRAPHY 8.2/8.4): the standalone catalog programs
# take bank B's holes — the map's sanctioned growth path ("pads may light
# up later, they may never move"); every existing pad keeps its cell.
_MOVER_B = ("drop_ride", "lazy_ballyhoo", "pod_work", "beam_ladder",
            "ping_pong", "ballyhoo", "prism_rake")
# v4.2 (CHOREOGRAPHY §9.2/9.3): bank B's mover row is FULL (7 programs +
# AUTO), so the sanctioned growth path continues onto bank C — new pads
# light up in previously-empty cells; every existing pad keeps its cell.
_MOVER_C = ("scatter_chase", "down_matrix")

# ── ROW 7 — MOMENTS, white ─────────────────────────────────────────────
_MOMENT_A = ("room_wave", "unison_hit", "spotlight", "call_response",
             "heartbeat", "laser_statement")
# BUSKING §1.6 / RB: the laser moment vocabulary rides bank B of the same row.
_MOMENT_B = ("beam_whip", "triple_pop", "scissor_arm", "sheet_drop",
             "pillars", "laser_dark")


def _moment(name: str) -> PadSpec:
    return PadSpec(name, "moment", "oneshot",
                   {"type": "moment", "name": name}, color=C_WHITE,
                   active=("moment", name), name=name)


# ── ROW 8 (top) — DROP SEQ, red ────────────────────────────────────────
def _drop(seq: int) -> PadSpec:
    # seq 1 = the default arc path (as old as /manual_drop); 2-5 = the
    # CHOREOGRAPHY §8.3 arcs A-E; 6 = BIG DROP alias; 7-8 reserved holes.
    if seq >= 7:
        return PadSpec("seq%d" % seq, "never", "hole", color=C_RED)
    if seq == 6:
        return PadSpec("bigdrop", "bigdrop", "oneshot", {"type": "bigdrop"},
                       color=C_RED, name="bigdrop")
    cap = "drop" if seq == 1 else "drop_seq"
    return PadSpec("seq%d" % seq, cap, "oneshot",
                   {"type": "manual_drop", "seq": seq}, color=C_RED,
                   name="seq%d" % seq)


def _pad_row(row: int, bank: int) -> Tuple[PadSpec, ...]:
    """Build one row of one bank. Called once at import; the result is frozen
    into PADS below."""
    def fill(specs: Sequence[PadSpec]) -> Tuple[PadSpec, ...]:
        out = list(specs)[:8]
        while len(out) < 8:
            out.append(HOLE)
        return tuple(out)

    if row == 0:                                   # r1 FLASH
        names = _FLASH_A if bank == 0 else (_FLASH_B if bank == 1 else ())
        return fill([_flash(n) for n in names])
    if row == 1:                                   # r2 POSE / ZONE
        if bank != 0:
            return fill([])
        return fill([
            PadSpec(p, "pose_apron" if p == "apron" else "pose", "latch",
                    {"type": "set_pose", "pose": p}, color=C_VIOLET,
                    active=("pose_active", p), latch=("pose_override", p),
                    name=p, shift_cmd={"type": "set_pose", "pose": "auto"})
            for p in _POSES])
    if row == 2:                                   # r3 PALETTE
        if bank == 0:
            return fill([_latch(p, "palette", "force_palette", "name", p,
                                "palette", "palette_override",
                                PALETTE_SWATCH.get(p, C_WHITE))
                         for p in _PALETTES_A])
        if bank == 1:
            specs = [_latch(p, "palette", "force_palette", "name", p,
                            "palette", "palette_override",
                            PALETTE_SWATCH.get(p, C_WHITE))
                     for p in _PALETTES_B]
            specs += [HOLE] * 4
            specs.append(_auto("auto", "palette", "force_palette", "name",
                               "palette_override", C_WHITE))
            return fill(specs)
        return fill([])
    if row == 3:                                   # r4 LED PROGRAM
        if bank == 0:
            specs = [_latch(p, "led", "set_led_override", "program", p,
                            "led_active", "led_override", C_PHOSPHOR)
                     for p in _LED_A]
            specs.append(_auto("auto", "led", "set_led_override", "program",
                               "led_override", C_PHOSPHOR))
            return fill(specs)
        if bank == 1:
            return fill([_latch(p, "led", "set_led_override", "program", p,
                                "led_active", "led_override", C_PHOSPHOR)
                         for p in _LED_B])
        return fill([])
    if row == 4:                                   # r5 LASER CUE
        if bank == 0:
            specs = [_latch(c, "laser", "set_laser_override", "cue", c,
                            "laser_active", "laser_override", C_CYAN)
                     for c in _LASER_A]
            specs.append(_auto("auto", "laser", "set_laser_override", "cue",
                               "laser_override", C_CYAN))
            return fill(specs)
        if bank == 1:
            return fill([_latch(c, "laser", "set_laser_override", "cue", c,
                                "laser_active", "laser_override", C_CYAN)
                         for c in _LASER_B])
        return fill([])
    if row == 5:                                   # r6 MOVER PROGRAM
        if bank == 0:
            return fill([_latch(m, "mover", "set_mover_override", "scene", m,
                                "mover_active", "mover_override", C_AMBER)
                         for m in _MOVER_A])
        if bank == 1:
            specs = [_latch(m, "mover", "set_mover_override", "scene", m,
                            "mover_active", "mover_override", C_AMBER)
                     for m in _MOVER_B]
            specs += [HOLE] * max(0, 7 - len(specs))
            specs.append(_auto("auto", "mover", "set_mover_override", "scene",
                               "mover_override", C_AMBER))
            return fill(specs)
        if bank == 2:                              # v4.2 growth (bank C)
            return fill([_latch(m, "mover", "set_mover_override", "scene", m,
                                "mover_active", "mover_override", C_AMBER)
                         for m in _MOVER_C])
        return fill([])
    if row == 6:                                   # r7 MOMENTS
        names = _MOMENT_A if bank == 0 else (_MOMENT_B if bank == 1 else ())
        return fill([_moment(n) for n in names])
    if row == 7:                                   # r8 DROP SEQ
        if bank != 0:
            return fill([])
        return fill([_drop(i + 1) for i in range(8)])
    return fill([])


# PADS[bank][row] -> 8 PadSpecs (col 0 = left). FROZEN.
PADS: Tuple[Tuple[Tuple[PadSpec, ...], ...], ...] = tuple(
    tuple(_pad_row(row, bank) for row in range(8)) for bank in range(N_BANKS))

ROW_LABELS = ("FLASH", "POSE/ZONE", "PALETTE", "LED PRG", "LASER CUE",
              "MOVER PRG", "MOMENTS", "DROP SEQ")
ROW_COLORS = (C_RED, C_VIOLET, C_WHITE, C_PHOSPHOR, C_CYAN, C_AMBER,
              C_WHITE, C_RED)


def pad_spec(note: int, bank: int = 0) -> PadSpec:
    """The frozen meaning of a pad note in a bank. Out-of-range banks are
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
    """
    if not available(spec, caps):
        return LED_DARK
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
