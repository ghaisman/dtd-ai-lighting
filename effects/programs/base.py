"""
effects.programs.base — the ceiling joins the room (SONGBRAIN.md §4, R6).

Until v3 the ceiling was the odd renderer out: it picked its own colours
(freq_to_hue), mapped its 8 strips to FREQUENCY bands instead of to the room,
and let go of drops on private timers. These programs are the mover grammar
(dmx/mover_programs.py) translated to pixels, so the ceiling finally speaks
the language the heads and lasers already speak:

    The palette gradient is the base, `palette.accent` is the fast dancing,
    pure WHITE exists only at the drop hit and the build's final-bar blinks.
    Space is the DEPTH AXIS — strip = room row, booth -> back — the same
    axis the mover depth-chases travel, so a wavefront born at the booth
    rolls over the crowd's heads into the back wall.

Machinery ported 1:1 from _MoverProgram, because the discipline is the point:

  * `_Frame` — duck-typed read of the Director's ShowFrame with defaults, so
    a missing Director (bench tools, tests) degrades instead of raising;
  * `accent_due()` — scheduled beat accents (poll nearest `next_beat_t -
    LED_BEAT_LEAD_S`, latched per grid beat) with the exact v2 counter-edge
    fallback (`beat_count` under a trusted grid, `pulse_count` otherwise);
    never a one-frame boolean;
  * `_fallback()` — Director-less clock synthesis from AudioState timestamps,
    including the same piecewise drop envelope the Director publishes;
  * `_phase()` — integrated bpm-locked phases, so a DJ's tempo bend BENDS a
    travelling crest instead of teleporting it;
  * `_gate()` — the ONE wall-clock strobe gate, capped at the 10 Hz house
    rule. Never frame parity: the triangle's 20 fps aliasing bug is the
    lesson (a parity gate at the wled_builtin idle cadence never flips).

Per-genre variants are PARAMETERS, not forks: LED_PROFILES maps
`frame.profile` (SongBrain's vibe classifier, 'default' until it locks) to a
row of knobs — crest rate/width, attack/decay, sparkle density, strobe rate,
base floor, saturation, halftime — resolved once per render.

Colour discipline is structural: every pixel a program emits is a convex
combination of {palette anchors, palette accent, white, black}, which the
ceiling-realism test group asserts. Spectral info (energy_low/mid/high) may
modulate INTENSITY only. There is no freq_to_hue here and never will be.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

import config as cfg

log = logging.getLogger("ledprog")

# ── House limits ──────────────────────────────────────────────────────
# Structural strobe ceiling: config may only LOWER it (same posture as the
# laser/mover caps — a config typo must not unlock a faster strobe).
STROBE_CEIL_HZ = 10.0
# Longest call gap still treated as "our cadence" when accent_due measures
# its own poll period (0.25 s = 4 fps, slower than any surface we run).
_ACCENT_GAP_MAX_S = 0.25
# Grid-confidence floor for the Director-less fallback (same number as
# show.director.GRID_TRUST / effects.base — duplicated so this package keeps
# importing with no show/ present).
_GRID_TRUST = 0.4

_LUT_N = 256


def _clip01(v: float) -> float:
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else float(v)


def _ease(x: float) -> float:
    """Smoothstep — swells accelerate out and settle in, never machine-linear."""
    x = _clip01(x)
    return x * x * (3.0 - 2.0 * x)


def _wave(phase: float) -> float:
    """Sine 0..1 from a 0..1 phase."""
    return 0.5 + 0.5 * math.sin(2.0 * math.pi * phase)


def _tri(phase: float) -> float:
    """Triangle 0..1..0 from a 0..1 phase — a slide that comes back without
    the snap a sawtooth wrap would paint across a non-cyclic gradient."""
    p = phase % 1.0
    return 2.0 * p if p < 0.5 else 2.0 * (1.0 - p)


def _mix(a, b, w):
    """Convex blend a→b by w (numpy broadcast). Everything a program paints
    goes through convex blends, which is what keeps every pixel inside the
    palette hull the test group asserts."""
    return a + (b - a) * w


def _now(ctx) -> float:
    return float(getattr(ctx, "now", 0.0))


def _dt(ctx) -> float:
    """Frame time, clamped: a stalled frame must not authorise a huge step."""
    return max(0.0, min(0.25, float(getattr(ctx, "dt", 0.0))))


def _bands(ctx) -> tuple:
    """(low, mid, high) 0..1 — AGC-shaped, INTENSITY texture only (R6)."""
    st = getattr(ctx, "state", None)
    if st is None:
        return (0.0, 0.0, 0.0)
    return (_clip01(float(getattr(st, "energy_low", 0.0)) / 255.0),
            _clip01(float(getattr(st, "energy_mid", 0.0)) / 255.0),
            _clip01(float(getattr(st, "energy_high", 0.0)) / 255.0))


def _peak_energy() -> float:
    return float(getattr(cfg, "ENERGY_PEAK_THRESHOLD", 0.65))


def _phrase_bars() -> int:
    return max(1, int(getattr(cfg, "PHRASE_BARS", 8)))


# Send-ahead for this surface: DDP -> ESP32 -> WS2812 (R1). The consumer's own
# frame quantization is NOT in here — accent_due adds half of its own measured
# poll period, so this stays correct at 20, 50 or 72 fps.
LED_BEAT_LEAD_S = float(getattr(cfg, "LED_BEAT_LEAD_S",
                                getattr(cfg, "TRANSPORT_LATENCY_S", 0.030)))


# ── v4 drop arcs (CHOREOGRAPHY 8.3, RC rec 2) ─────────────────────────
# The Director publishes `drop_arc` as an arc id. The five arcs are lettered
# A..E in the contract; the Director side may publish letters or names, so
# both spellings normalise here. Unknown ids normalise to '' — an arc this
# package has never heard of renders the arc-less sustain, never raises.
_ARC_ALIASES = {
    "a": "A", "chase": "A",
    "b": "B", "strobe": "B",
    "c": "C", "canopy": "C", "depth": "C", "canopy_depth": "C",
    "canopy/depth": "C",
    "d": "D", "wub": "D",
    "e": "E", "soft": "E",
}


def arc_id(raw) -> str:
    """Canonical arc letter ('A'..'E') for a published drop_arc id, '' when
    there is no arc (the v2/v3 identity path) or the id is unknown."""
    s = str(raw or "").strip().lower()
    if not s:
        return ""
    return _ARC_ALIASES.get(s, "")


# ── Genre profile table (R6 recommendation 8) ─────────────────────────
# One row of knobs per SongBrain profile family. `frame.profile` arrives from
# the vibe classifier ('default' until SongBrain locks); vibe names that are
# finer than the LED families resolve through _PROFILE_ALIASES. Per-key
# overrides may land in cfg.LED_PROFILES (the S4 config block) and are merged
# over these defaults.
LED_PROFILES: dict = {
    # crest_rate: travelling crests per bar (depth_wave)
    # crest_width: crest sigma in depth units (0..1 booth->back)
    # attack_s / decay_beats: accent envelope shape
    # sparkle_density: 0..1 scaler for embers/starfield spawn rates
    # strobe_hz: gate rate for the FEW licensed strobe windows (<= house 10)
    # base_floor: 0..1 ambient bed under every look
    # saturation: 1.0 = palette as-is, <1 melts a touch toward white*
    #   (*still inside the hull: white is a vertex)
    # halftime: chase/step rates derive from the HALF tempo (dnb/dubstep)
    # backbeat: crests launch on the backbeat (pop/hip-hop pocket)
    "default": dict(crest_rate=1.0, crest_width=0.30, attack_s=0.05,
                    decay_beats=0.80, sparkle_density=0.35, strobe_hz=8.0,
                    base_floor=0.050, saturation=1.00,
                    halftime=False, backbeat=False),
    "edm": dict(crest_rate=1.0, crest_width=0.24, attack_s=0.03,
                decay_beats=0.60, sparkle_density=0.45, strobe_hz=9.0,
                base_floor=0.060, saturation=1.00,
                halftime=False, backbeat=False),
    "dnb": dict(crest_rate=2.0, crest_width=0.14, attack_s=0.02,
                decay_beats=0.45, sparkle_density=0.55, strobe_hz=9.0,
                base_floor=0.040, saturation=1.00,
                halftime=True, backbeat=False),
    "house": dict(crest_rate=1.0, crest_width=0.38, attack_s=0.08,
                  decay_beats=1.00, sparkle_density=0.25, strobe_hz=6.0,
                  base_floor=0.070, saturation=0.95,
                  halftime=False, backbeat=False),
    "pop_hiphop": dict(crest_rate=1.0, crest_width=0.30, attack_s=0.04,
                       decay_beats=0.70, sparkle_density=0.30, strobe_hz=7.0,
                       base_floor=0.050, saturation=1.00,
                       halftime=False, backbeat=True),
}
# SongBrain vibe names -> LED profile families (identity for the table keys).
_PROFILE_ALIASES = {
    "party_pop": "pop_hiphop",
    "house_melodic": "house",
    "tech_house": "house",
    "big_room": "edm",
    "dubstep_bass": "dnb",
}
_profile_cache: dict = {}


def resolve_profile(name: str) -> dict:
    """LED parameter row for a SongBrain profile name, cfg overrides merged.
    Unknown names land on 'default' — a new vibe cluster must never raise."""
    key = str(name or "default")
    hit = _profile_cache.get(key)
    if hit is not None:
        return hit
    fam = key if key in LED_PROFILES else _PROFILE_ALIASES.get(key, "default")
    row = dict(LED_PROFILES.get(fam, LED_PROFILES["default"]))
    try:
        over = dict(getattr(cfg, "LED_PROFILES", {}) or {})
        row.update(dict(over.get(fam, {})))
    except Exception:  # noqa: BLE001 — a malformed override is not a show-stopper
        log.debug("cfg.LED_PROFILES override unreadable for %r", fam)
    _profile_cache[key] = row
    return row


# ── Depth axis (CEILING_DEPTH) ────────────────────────────────────────
def _depth_cfg() -> tuple:
    d = getattr(cfg, "CEILING_DEPTH", None) or {}
    return (bool(d.get("booth_at_strip0", True)),
            tuple(bool(x) for x in d.get("row_flip", ()) or ()))


def depth_positions(n_strips: int) -> np.ndarray:
    """Per-STRIP depth 0..1 (0 = booth row, 1 = back wall), honouring the
    booth_at_strip0 flag. Read per call so the rig verification (flip the flag,
    watch which wall lights first) needs no restart."""
    booth0, _flip = _depth_cfg()
    idx = np.arange(max(1, n_strips), dtype=np.float32)
    d = idx if booth0 else (n_strips - 1 - idx)
    return d / max(1, n_strips - 1)


def row_flip(n_strips: int) -> tuple:
    """Per-strip within-row reversal flags (possible serpentine wiring). All
    v1 programs paint depth + within-row-symmetric shapes, so they are safe
    under either setting; the host applies this at the very end."""
    _booth0, flip = _depth_cfg()
    out = list(flip[:n_strips])
    out += [False] * (n_strips - len(out))
    return tuple(out)


# ── Palette LUTs (memoized per name, like triangle.py's hue memo) ─────
_WHITE = np.array([255.0, 255.0, 255.0], dtype=np.float32)
# show.palettes is a soft dependency (same posture as the movers' bridge):
# the fallback is a warm two-anchor gradient, not a crash.
_FALLBACK_LUT = None
_lut_cache: dict = {}


def _fallback_palette() -> tuple:
    global _FALLBACK_LUT
    if _FALLBACK_LUT is None:
        t = np.linspace(0.0, 1.0, _LUT_N, dtype=np.float32)[:, None]
        a = np.array([255.0, 108.0, 24.0], dtype=np.float32)
        b = np.array([108.0, 40.0, 178.0], dtype=np.float32)
        _FALLBACK_LUT = (a + (b - a) * t,
                         np.array([255.0, 196.0, 120.0], dtype=np.float32))
    return _FALLBACK_LUT


def palette_lut(name: str) -> tuple:
    """(lut, accent) for a palette name: lut is (256, 3) float32 sampling
    led_gradient(t) booth->back, accent is (3,) float32. Memoized per name —
    the per-frame path is one dict hit."""
    key = str(name or "")
    hit = _lut_cache.get(key)
    if hit is not None:
        return hit
    try:
        from show.palettes import get as pal_get   # lazy: optional layer
        p = pal_get(key)
        t = np.linspace(0.0, 1.0, _LUT_N)
        lut = np.array([p.led_gradient(float(x)) for x in t], dtype=np.float32)
        accent = np.array(p.accent, dtype=np.float32)
    except Exception:  # noqa: BLE001 — colour is decoration, never fatal
        log.info("show.palettes unavailable; ceiling falls back to warm dusk")
        lut, accent = _fallback_palette()
    _lut_cache[key] = (lut, accent)
    return _lut_cache[key]


class PaletteMelt:
    """Palette changes MELT on the ceiling — 400 ms LUT crossfade — where the
    movers must change in darkness. Deliberate grammar divergence (additive
    pixels vs a mechanical wheel), recorded per R6. snap=True (a drop hit, a
    dark frame) lands the new palette instantly: nobody sees a melt they
    cannot see."""

    def __init__(self) -> None:
        self._melt_s = max(0.05, float(getattr(cfg, "LED_PALETTE_MELT_S", 0.4)))
        self._name: Optional[str] = None
        self._lut: Optional[np.ndarray] = None
        self._accent: Optional[np.ndarray] = None
        self._from: Optional[tuple] = None
        self._t0 = -1e9

    def resolve(self, name: str, now: float, snap: bool = False) -> tuple:
        lut, accent = palette_lut(name)
        if name != self._name:
            if snap or self._lut is None:
                self._from = None
            else:
                self._from = (self._lut, self._accent)
                self._t0 = now
            self._name = name
        if self._from is not None:
            w = (now - self._t0) / self._melt_s
            if w >= 1.0:
                self._from = None
            else:
                w = _ease(w)
                lut = _mix(self._from[0], lut, w)
                accent = _mix(self._from[1], accent, w)
        self._lut, self._accent = lut, accent
        return lut, accent


# ── The one frame of show state every program reads ───────────────────
@dataclass
class _Frame:
    """Duck-typed read of ShowFrame — the ceiling's subset, with defaults so
    a missing Director (or a pre-S3 Director without the v3 fields) degrades
    instead of raising."""
    beat_count: int = 0
    pulse_count: int = 0
    next_beat_t: float = 0.0       # absolute instant of the NEXT grid beat
    beat_lead_ok: bool = False     # that instant is trustworthy (else v2)
    bar_count: int = 0
    beat_in_bar: int = 0
    beat_phase: float = 0.0
    phrase_count: int = 0
    phrase_pos: float = 0.0
    section: str = "steady"
    build_intensity: float = 0.0
    energy: float = 0.0
    loud: float = 0.0              # RAW dynamics — the dimmer authority
    drop_count: int = 0
    drop_phase: str = "none"
    drop_env: float = 0.0
    last_drop_t: float = 0.0
    palette: str = ""
    bpm: float = 0.0
    beat_reliable: bool = False
    profile: str = "default"       # SongBrain vibe family (S3 publishes)
    bars_to_drop: float = -1.0     # ceremony countdown (-1 = no known drop)
    drop_ceremony: int = 0         # 0..3 ceremony level from the show plan
    strobe_left: float = -1.0      # Director-published strobe seconds left
                                   #   (-1 = unmetered; <= 0 = soft stop)
    # v4 drop-arc block clock (CHOREOGRAPHY 8.3). Frozen defaults: with these
    # values every branch below stays cold and the render is byte-identical
    # to v3 — the drop_arc=='' identity the sim enforces.
    drop_bar: float = -1.0         # bars since the slam (-1 = no drop arc)
    drop_section_bars: float = -1.0  # known section length (-1 = open-ended)
    drop_block: int = -1           # 8-bar cell index, 0-based
    drop_fill: float = 0.0         # 0->1 through the LAST bar of each block
    drop_arc: str = ""             # arc id ('' = no arc = today's sustain)
    drop_escalation: int = 0       # per-showplan escalation 0..2
    wub: float = 0.0               # 40-120 Hz follower (the D arc's driver)


def _beat_s(f: _Frame) -> float:
    """Seconds per beat, with a musical stand-in when the grid is unsure."""
    bpm = f.bpm if (f.beat_reliable and f.bpm > 0.0) else 120.0
    return 60.0 / min(200.0, max(60.0, bpm))


def _bars_hz(f: _Frame, bars: float) -> float:
    """Cycles/sec for one full cycle every `bars` bars of 4/4."""
    return 1.0 / (4.0 * max(0.25, bars) * _beat_s(f))


# ── Render context (built once per frame by the LedShow host) ─────────
@dataclass
class LedContext:
    """What a program sees each frame. Programs read it, render a float32
    (n_strips, n_leds, 3) buffer 0..255, and NEVER touch the wire — the host
    owns the single set_pixels."""
    now: float = 0.0
    dt: float = 0.0
    state: object = None           # AudioState snapshot (texture only)
    show: object = None            # Director ShowFrame or None
    lut: np.ndarray = field(default_factory=lambda: palette_lut("")[0])
    accent: np.ndarray = field(default_factory=lambda: palette_lut("")[1])
    depth: np.ndarray = field(default_factory=lambda: depth_positions(8))
    n_strips: int = 8
    n_leds: int = 200


# ──────────────────────────────────────────────────────────────────────
class LedProgram:
    """Shared machinery — the _MoverProgram port. Subclasses write render()
    (and extend _init_state for their own knobs)."""
    name, label = "program", "Program"

    def __init__(self) -> None:
        self._init_state()

    # ── Lifecycle ─────────────────────────────────────────────────────
    def _init_state(self) -> None:
        self._ph: dict = {}            # integrated phases, keyed by role
        self._buf: Optional[np.ndarray] = None
        # Accent gate state (see accent_due). Counters are adopted on the
        # first rendered frame, so entering never fakes an accent.
        self._acc_call_t = -1.0
        self._acc_period = 0.0
        self._acc_target = -1.0
        self._acc_sched_t = -1e9
        self._acc_seen_beat = -1
        self._acc_seen_pulse = -1
        self._accent = False           # this frame only — never read elsewhere
        self._accent_i = 0             # monotonic: survives missed frames
        self._accent_scheduled = False  # the accent above rode the schedule
        self._last_accent_t = -1e9
        # Director-published strobe budget (frame.strobe_budget_left): _gate
        # soft-stops when it is spent — finish the bar, start nothing new.
        self._sb_spent = False
        self._sb_bar = 0
        self._sb_gate_bar = -10
        # RD R4 fill parity: phrase-turnaround blip state (adopt-on-first).
        self._fillp_seen = -1
        self._fillp_t = -1e9
        # Fallback clocks, used only when no ShowFrame is attached.
        self._fb_pulse_t = 0.0
        self._fb_pulse_n = 0
        self._fb_beat_n = 0
        self._fb_beat_ph = 0.0

    def enter(self, ctx) -> None:
        """Called by the host when the Director casts this program. ctx.state
        may be None; must not touch the audio."""
        self._init_state()

    # ── Show state ────────────────────────────────────────────────────
    def _read_show(self, ctx) -> _Frame:
        show = getattr(ctx, "show", None)
        if show is None:
            return self._fallback(ctx)
        g = getattr
        energy = _clip01(float(g(show, "energy", 0.0)))
        loud = g(show, "loud", None)
        return _Frame(
            beat_count=int(g(show, "beat_count", 0)),
            pulse_count=int(g(show, "pulse_count", 0)),
            next_beat_t=float(g(show, "next_beat_t", 0.0) or 0.0),
            beat_lead_ok=bool(g(show, "beat_lead_ok", False)),
            bar_count=int(g(show, "bar_count", 0)),
            beat_in_bar=int(g(show, "beat_in_bar", 0)),
            beat_phase=_clip01(float(g(show, "beat_phase", 0.0))),
            phrase_count=int(g(show, "phrase_count", 0)),
            phrase_pos=_clip01(float(g(show, "phrase_pos", 0.0))),
            section=str(g(show, "section", "steady")),
            build_intensity=_clip01(float(g(show, "build_intensity", 0.0))),
            energy=energy,
            loud=_clip01(float(loud)) if loud is not None else energy,
            drop_count=int(g(show, "drop_count", 0)),
            drop_phase=str(g(show, "drop_phase", "none")),
            drop_env=_clip01(float(g(show, "drop_env", 0.0))),
            last_drop_t=float(g(show, "last_drop_t", 0.0) or 0.0),
            palette=str(g(show, "palette", "")),
            bpm=float(g(show, "bpm", 0.0)),
            beat_reliable=bool(g(show, "beat_reliable", False)),
            profile=str(g(show, "profile", "default") or "default"),
            bars_to_drop=float(g(show, "bars_to_drop", -1.0)),
            drop_ceremony=int(g(show, "drop_ceremony", 0) or 0),
            strobe_left=float(g(show, "strobe_budget_left", -1.0)
                              if g(show, "strobe_budget_left", None) is not None
                              else -1.0),
            drop_bar=float(g(show, "drop_bar", -1.0)),
            drop_section_bars=float(g(show, "drop_section_bars", -1.0)),
            drop_block=int(g(show, "drop_block", -1)),
            drop_fill=_clip01(float(g(show, "drop_fill", 0.0))),
            drop_arc=str(g(show, "drop_arc", "") or ""),
            drop_escalation=int(g(show, "drop_escalation", 0) or 0),
            wub=_clip01(float(g(show, "wub", 0.0) or 0.0)),
        )

    def _fallback(self, ctx) -> _Frame:
        """No Director attached: synthesise the same clocks from AudioState so
        every program still runs standalone (bench tools, tests). Counters are
        ours and monotonic; edges come from timestamps and a phase wrap, never
        from a one-frame boolean. Same semantics as _MoverProgram._fallback."""
        st = getattr(ctx, "state", None)
        if st is None:
            return _Frame()
        now = _now(ctx)

        lpt = float(getattr(st, "last_pulse_t", 0.0))
        if lpt > self._fb_pulse_t:
            self._fb_pulse_t = lpt
            self._fb_pulse_n += 1

        bpm = float(getattr(st, "bpm", 0.0))
        reliable = (float(getattr(st, "grid_confidence", 0.0)) >= _GRID_TRUST
                    and bpm > 0)
        ph = _clip01(float(getattr(st, "beat_phase", 0.0)))
        if reliable and ph + 1e-6 < self._fb_beat_ph:
            self._fb_beat_n += 1
        self._fb_beat_ph = ph

        bars = _phrase_bars()
        bpp = max(4, 4 * bars)
        if reliable:
            beats = self._fb_beat_n
            bar_count, phrase_count = beats // 4, beats // bpp
            phrase_pos = ((beats % bpp) + ph) / bpp
            beat_in_bar = beats % 4
        else:
            cyc = now / (bpp * 0.5)
            bar_count, phrase_count = int(now / 2.0), int(cyc)
            phrase_pos = cyc % 1.0
            beat_in_bar = self._fb_pulse_n % 4

        # Same piecewise envelope the Director publishes, so shockwave behaves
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

        level = _clip01(float(getattr(st, "sample_smth", 0.0)) / 255.0)
        return _Frame(
            beat_count=self._fb_beat_n,
            pulse_count=self._fb_pulse_n,
            bar_count=bar_count,
            beat_in_bar=beat_in_bar,
            beat_phase=ph,
            phrase_count=phrase_count,
            phrase_pos=_clip01(phrase_pos),
            section=str(getattr(st, "section", "steady")),
            build_intensity=_clip01(float(getattr(st, "build_intensity", 0.0))),
            energy=level,
            loud=level,
            drop_phase=phase,
            drop_env=_clip01(env),
            last_drop_t=ldt,
            palette="",
            bpm=bpm,
            beat_reliable=reliable,
        )

    def _sync(self, ctx) -> _Frame:
        """Read the show state and advance the accent edge detector. Every
        render() starts with this."""
        f = self._read_show(ctx)
        now = _now(ctx)
        self._sb_bar = int(f.bar_count)
        self._sb_spent = 0.0 <= f.strobe_left < 1e-3
        hit = self.accent_due(now, f, LED_BEAT_LEAD_S)
        self._accent = hit
        if hit:
            self._accent_i += 1
            self._last_accent_t = now
            self._accent_scheduled = (self._acc_sched_t == now)
        return f

    # ── Scheduled beat accents (SONGBRAIN 1.2) ────────────────────────
    def accent_due(self, now: float, frame, lead_s: float = 0.0) -> bool:
        """True on the ONE call that should carry this grid beat's accent.

        SCHEDULED path — a frame with `beat_lead_ok`: the accent is issued on
        the poll NEAREST `next_beat_t - lead_s`, latched per grid beat so one
        beat fires exactly once however fast we are called. The half-frame
        centring term comes from this helper's OWN observed call interval, so
        one config lead stays correct at 20, 50 and 72 fps alike.

        FALLBACK — no grid trust, no eta, no Director: exactly the v2 edge
        this replaces. Beat when the grid is trusted, pulse otherwise;
        counters compared with !=, so a Director restart re-syncs instead of
        going deaf. (Verbatim port of _MoverProgram.accent_due.)
        """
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
        if hit and (now - self._acc_sched_t) < 0.5 * beat_s:
            return False
        return hit

    def _accent_downbeat(self, f: _Frame) -> bool:
        """Was THIS frame's accent the bar's downbeat? A scheduled accent
        fires ahead of the grid line, so the beat it announces is the NEXT
        one; the reactive edge fires after the counter already moved."""
        if self._accent_scheduled:
            return (f.beat_in_bar + 1) % 4 == 0
        return f.beat_in_bar == 0

    # ── The one strobe gate (house rule: <= 10 Hz, wall clock) ────────
    def _gate(self, age_s: float, hz: float) -> bool:
        """Square gate read off a wall-clock AGE, never frame parity — the
        triangle 20 fps aliasing lesson. hz is clamped to the structural
        house ceiling; config may only lower it."""
        ceil = min(STROBE_CEIL_HZ,
                   float(getattr(cfg, "LED_STROBE_MAX_HZ", STROBE_CEIL_HZ)))
        hz = max(0.0, min(ceil, float(hz)))
        if hz <= 0.0 or age_s < 0.0:
            return False
        # Director-published room budget (frame.strobe_budget_left) — SOFT
        # stop when spent: a gate already chopping this bar finishes its bar,
        # nothing new starts. Unmetered frames (-1, every pre-v3 path) never
        # reach this branch.
        if self._sb_spent and self._sb_gate_bar != self._sb_bar:
            return False
        lit = (age_s * hz) % 1.0 < 0.5
        if lit:
            self._sb_gate_bar = self._sb_bar
        return lit

    # ── Profile + tempo helpers ───────────────────────────────────────
    def _prof(self, f: _Frame) -> dict:
        return resolve_profile(f.profile)

    def _step_beat_s(self, f: _Frame, prof: dict) -> float:
        """The beat that chases/steps derive from: the half-tempo beat for
        halftime profiles (dnb/dubstep), the grid beat otherwise."""
        return _beat_s(f) * (2.0 if prof.get("halftime") else 1.0)

    # ── Integrated phases ─────────────────────────────────────────────
    def _phase(self, ctx, f: _Frame, key: str, bars: float) -> float:
        """Integrated 0..1 phase for one cycle per `bars` bars. Integrating
        (rather than now*hz) means a bpm correction bends a crest instead of
        teleporting it across the room."""
        p = (self._ph.get(key, 0.0) + _bars_hz(f, bars) * _dt(ctx)) % 1.0
        self._ph[key] = p
        return p

    def _phase_s(self, ctx, key: str, period_s: float) -> float:
        """Integrated 0..1 phase with a WALL-CLOCK period (idle breathing)."""
        p = (self._ph.get(key, 0.0) + _dt(ctx) / max(1e-3, period_s)) % 1.0
        self._ph[key] = p
        return p

    # ── RD R4 fill parity: the phrase-turnaround blip ─────────────────
    def _fill_blip(self, ctx, f: _Frame, buf: np.ndarray,
                   amp: float = 1.0) -> np.ndarray:
        """On every phrase turnaround, a one-beat ACCENT runner blips
        booth -> back over whatever the program painted — the ceiling's echo
        of phrase_fan's white runner (accent, not white: white stays reserved
        for the drop hit and the final-bar blinks). Composited by SELECT so
        the frame stays inside the palette hull; amplitude rides `loud` so an
        idle room barely notices it. Adopt-on-first: entering a program never
        fakes a turnaround. Steady programs call this at the end of render();
        charge and shockwave do NOT (the build and the drop own their own
        fill grammar), and afterglow_embers gates it on a spent drop_env
        (CHOREOGRAPHY 7.7: no new gestures during a drop tail)."""
        now = _now(ctx)
        pc = int(f.phrase_count)
        if self._fillp_seen < 0:
            self._fillp_seen = pc
        elif pc != self._fillp_seen:
            self._fillp_seen = pc
            self._fillp_t = now
        beat_s = _beat_s(f)
        blip_age = now - self._fillp_t
        if not 0.0 <= blip_age < beat_s:
            return buf
        d = np.asarray(ctx.depth, dtype=np.float32)
        pos = blip_age / beat_s            # booth -> back in exactly one beat
        w = (np.exp(-0.5 * ((d - pos) / 0.16) ** 2)
             * (1.0 - 0.5 * pos)).astype(np.float32)
        a = _clip01(amp) * (0.35 + 0.65 * f.loud)
        rgb = (ctx.accent[None, :] * (0.9 * a * w)[:, None])[:, None, :]
        return self._brighter(buf, rgb)

    # ── Pixel helpers ─────────────────────────────────────────────────
    def _zeros(self, ctx) -> np.ndarray:
        """Reused float32 scratch buffer, zeroed."""
        shape = (int(ctx.n_strips), int(ctx.n_leds), 3)
        if self._buf is None or self._buf.shape != shape:
            self._buf = np.zeros(shape, dtype=np.float32)
        else:
            self._buf[:] = 0.0
        return self._buf

    @staticmethod
    def _rows_rgb(ctx, t_rows: np.ndarray) -> np.ndarray:
        """(n_strips, 3) palette colours at gradient positions t_rows."""
        idx = np.clip(t_rows * (_LUT_N - 1), 0, _LUT_N - 1).astype(np.int32)
        return ctx.lut[idx]

    def _base_rows(self, ctx) -> np.ndarray:
        """The room's resting coat: the palette gradient laid along the depth
        axis, booth -> back — exactly the order palettes.py documents."""
        return self._rows_rgb(ctx, np.asarray(ctx.depth, dtype=np.float32))

    @staticmethod
    def _paint(buf: np.ndarray, row_rgb: np.ndarray,
               row_gain: np.ndarray) -> np.ndarray:
        """buf[:] = per-row colour * per-row gain (uniform within a row)."""
        buf[:] = (row_rgb * np.clip(row_gain, 0.0, 1.0)[:, None])[:, None, :]
        return buf

    @staticmethod
    def _brighter(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        """Per-pixel SELECT of the brighter of two in-hull colours. This is
        the compositing op for overlays (embers over the coat, a fill over a
        look): a channelwise max of two hull points can leave the hull
        (max(red, blue) is magenta), a selection never can."""
        sel = b.sum(axis=-1, keepdims=True) > a.sum(axis=-1, keepdims=True)
        return np.where(sel, b, a)

    def _sat(self, rgb: np.ndarray, prof: dict) -> np.ndarray:
        """Profile saturation: <1 melts a touch toward white (hull vertex)."""
        s = _clip01(float(prof.get("saturation", 1.0)))
        if s >= 0.999:
            return rgb
        return _mix(rgb, _WHITE, (1.0 - s) * 0.5)

    def render(self, ctx) -> np.ndarray:
        raise NotImplementedError
