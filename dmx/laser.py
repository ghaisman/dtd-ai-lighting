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

Config keys from the wave-2 block are read through getattr defaults, so this
module imports cleanly before that block exists.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field

import config as cfg

log = logging.getLogger("laser")

# Grand-master below this counts as "off" for emission (invariant 6).
_MASTER_MIN = 0.05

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
#   2-segment = 95-109  -> 102 : beat_step's statement colour;
#   8-segment = 146-161 -> 153 : drop_burst's burst colour.
SEG2_COLOR = 102
SEG8_COLOR = 153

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
    """
    raw = _clampi(raw, 0, 255)
    if raw < 128:
        return raw
    base = 192 if raw >= 192 else 128
    span = _clampi(_speed_cap() - base, 0, 63)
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
        centre) + CH5 pattern select as 0..1 across that group."""
        lo, hi = GROUP_BANDS.get(str(group).lower(), GROUP_BANDS["geo"])
        self.ch[self.GROUP] = (lo + hi) // 2
        self.ch[self.PATTERN] = int(_clip01(sel) * 255)

    def size(self, v: float) -> None:
        """CH8 manual pattern size 0..1 (not a speed field — no cap needed)."""
        self.ch[self.SIZE] = int(_clip01(v) * 255)

    def dynamics(self, sel: int = 0, speed: float = 0.0) -> None:
        """CH6 built-in dynamic (0-1 = none) + CH7 its speed, speed-capped."""
        self.ch[self.DYN] = _clampi(sel, 0, 255)
        self.ch[self.DYN_SPEED] = _clampi(int(_clip01(speed) * 255), 0, _speed_cap())

    # ── Geometry ──────────────────────────────────────────────────────
    def rotate_angle(self, v: float) -> None:
        """Static rotation, 0..1 across CH10's 0-127 angle band. The mirrored
        unit takes 127-v so a pair reads symmetric."""
        raw = int(_clip01(v) * 127)
        if self.mirror:
            raw = 127 - raw
        self.ch[self.ROTATE] = raw

    def rotate_speed(self, v: float, ccw: bool = False) -> None:
        """Continuous spin, 0..1 into CH10's CW (128-191) / CCW (192-255) bands,
        speed-capped. The mirrored unit flips direction, so L and R
        counter-rotate by construction. v <= 0 parks the angle at 0."""
        v = _clip01(v)
        if v <= 0.0:
            self.ch[self.ROTATE] = 0
            return
        if self.mirror:
            ccw = not ccw
        # base + 0..63 offset inside the band; _cap_rotate applies the speed
        # cap to the OFFSET so the cap can never change direction (see there).
        base = 192 if ccw else 128
        self.ch[self.ROTATE] = _cap_rotate(base + int(v * 63))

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
        is armed AND cleared to emit, CH11/CH14 are re-clamped into their
        manual-only bands, every speed channel is re-capped. Setters already do
        this; doing it again here means a raw ch[] poke — from a cue, a bench
        tool, or a future bug — still cannot escape the envelope."""
        buf = buffers.get(self.universe)
        if buf is None:
            return
        out = [_clampi(c, 0, 255) for c in self.ch]
        if not (self.armed and self.emit_ok):
            out[self.SWITCH] = 0
        ylo, yhi = _y_band(self.cal_unlocked)
        out[self.POS_Y] = _clampi(out[self.POS_Y], ylo, yhi)
        xlo, xhi = _xflip_band(self.cal_unlocked)
        out[self.XFLIP] = _clampi(out[self.XFLIP], xlo, xhi)
        cap = _speed_cap()
        for i in self.SPEED_CHANNELS:
            if i == self.ROTATE:
                # CH10 is banded (angle / CW / CCW): cap the in-band offset,
                # never the raw byte, or the cap itself flips direction.
                out[i] = _cap_rotate(out[i])
            elif out[i] > cap:
                out[i] = cap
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
        self._dark_until = -1.0

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        if self._phrase_edge(ctx) and self._seen_phrase % 2 == 0:
            # Every 2 phrases: one beat of darkness, then a new size. The gap
            # is what turns the re-light into an arrival (CHOREOGRAPHY 4).
            self._stmt = (self._stmt + 1) % len(self.SIZES)
            self._dark_until = now + _beat_s(ctx)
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
        self._dark_until = -1.0

    def render(self, ctx):
        now = _now(ctx)
        self._overlay(ctx)
        if self._phrase_edge(ctx):
            # Phrase turnaround: 1-beat dark gap, re-light on the other preset.
            self._wide = not self._wide
            self._dark_until = now + _beat_s(ctx)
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
            las.on(now >= self._dark_until and not self._ov_dark)


class BeatStep(LaserCue):
    """v2 peak: a geo pattern whose rotation angle steps once per BAR through
    8 poses — one full cycle per phrase; size pops +12 % on each beat and
    decays; colour is the 2-segment band on a slow forward flow. Steady-on,
    except the LAST bar of each phrase, where CH1 gates on the quarter notes:
    4 clean hits announcing the turnaround."""
    name, label = "beat_step", "Beat Step"
    STEPS = 8                     # 8 poses per phrase = one step per bar
    _i = 0
    _pop_t = -1e9
    _seen_bar = None
    _acc_n = 0                    # accents seen (halftime pop divider)

    def enter(self, ctx):
        super().enter(ctx)
        self._i = 0
        self._pop_t = -1e9
        self._seen_bar = None      # adopted on the first render (the halftime
        self._acc_n = 0            # divider is only knowable with a frame)

    def render(self, ctx):
        self._render(ctx, 1.0)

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
            self._i = (self._i + 1) % self.STEPS
            self._seen_bar = bar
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
        size = max((0.42 + 0.22 * energy) * (1.0 + 0.12 * pop),
                   0.45 + 0.55 * tail) * g
        # Halftime gates on the half notes instead of the quarters — the
        # pulse the genre counts. Still far under every cap.
        gate_hz = 1.0 / ((2.0 if ht else 1.0) * _beat_s(ctx))
        for las in _lasers(ctx):
            # SEG2_COLOR = 102: CH2 2-segment band centre (95-109), on a slow
            # FORWARD flow — the statement colour the doc names for this cue.
            las.color(SEG2_COLOR, _flow_forward(0.06))
            las.pattern("geo", 0.50)
            las.size(self._size_fx(_clip01(size)))
            las.rotate_angle(self._i / self.STEPS)
            las.pos(0.5, 0.55 + 0.25 * energy)
            las.wave(0.0)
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

    def render(self, ctx):
        b = _clip01(_frame(ctx, "build_intensity", 0.0))
        pp = _clip01(_frame(ctx, "phrase_pos", 0.0))
        color, _flow = palette_laser(ctx)
        self._overlay(ctx)
        # CEREMONY LAYER STRIP (SONGBRAIN 5.3, R4 rank 1 at -8 bars): inside
        # a full ceremony the laser is the SECOND layer stripped — one parked
        # static statement, no spin ramp, no wave, while the movers and the
        # ceiling carry the rise. The Director owns the gates; publishing
        # nothing (bars_to_drop < 0) leaves this branch cold = v2.
        try:
            btd = float(_frame(ctx, "bars_to_drop", -1.0))
        except (TypeError, ValueError):
            btd = -1.0
        strip = (int(_frame(ctx, "drop_ceremony", 0) or 0) >= 3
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

    def enter(self, ctx):
        super().enter(ctx)
        self._step = BeatStep()
        self._step.enter(ctx)
        self._hit_beat = int(_frame(ctx, "beat_count", 0))
        self._hit_t = -1e9
        self._last_phase = "none"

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
        if phase in ("hit", "burst") and self._last_phase not in ("hit", "burst"):
            # The hit lands: remember WHEN in both authorities, so "the first
            # bar" survives a grid that stops being trusted mid-drop.
            self._hit_beat = int(_frame(ctx, "beat_count", 0))
            self._hit_t = now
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
            for las in _lasers(ctx):
                las.color(self.WHITE, 0)
                las.pattern("geo", 0.62)        # the wide fan
                las.size(1.0)
                las.rotate_angle(0.5)
                las.pos(0.5, 0.85)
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
            for las in _lasers(ctx):
                # SEG8_COLOR = 153: CH2 8-segment band centre (146-161), on a
                # fast flow held inside CH3's FORWARD band.
                las.color(SEG8_COLOR, _flow_forward(0.90))
                las.pattern("geo", 0.62)        # same fan — GEO, never anim
                las.size(0.80 + 0.20 * env)
                # Opposing rotation (mirror flips direction): <= 0.6, the only
                # place the 0.30 continuous-rotation ceiling is lifted.
                las.rotate_speed(min(0.60, 0.40 + 0.20 * env))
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
            for las in _lasers(ctx):
                las.color(color, flow)
                las.pattern("geo", 0.62)
                las.size(self._size_fx(_clip01(size)))
                las.rotate_speed(0.18)
                las.pos(0.5, 0.75)
                las.wave(0.0)
                las.on(not self._ov_dark)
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


class BreakdownDots(LaserCue):
    """v2 breakdown: distant stars. The dot group, tiny (0.15-0.25), palette
    colour on a barely-moving flow, a STATIC angle, y parked at 0.5. Every 4
    bars the field takes a 2 s glide to a new mirrored x offset — the only
    motion there is, and slow enough to be felt rather than seen. Emptiness
    is the tension; these must never compete with it."""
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
        for las in _lasers(ctx):
            las.color(color, min(flow, 16))     # barely-moving crawl at most
            las.pattern("dots", 0.20)
            las.size(self._size_fx(0.15 + 0.10 * energy))  # 0.15-0.25: tiny
            las.rotate_angle(0.0)               # static angle — no drift
            las.pos(self._x_at(now), 0.50)
            las.wave(0.0)
            las.on(not self._ov_dark)

    def _x_at(self, now: float) -> float:
        """Current x: smoothstepped over the 2 s glide, then held."""
        t = _clip01((now - self._glide_t0) / self.GLIDE_S)
        t = t * t * (3.0 - 2.0 * t)             # eased — felt, not seen
        return self._x_from + (self.X_OFFSETS[self._xi] - self._x_from) * t


def render_cue(cue, ctx) -> bool:
    """Run a cue under invariant 1's exception rule: if it raises, this frame is
    DARK rather than whatever half-written state it left behind. DMXShow should
    call this instead of cue.render() directly."""
    try:
        cue.render(ctx)
        return True
    except Exception as e:  # noqa: BLE001
        log.exception("laser cue render error: %s", e)
        for las in _lasers(ctx):
            try:
                las.on(False)
            except Exception:  # noqa: BLE001
                pass
        return False


# Registry — order defines the dashboard / cue-list ordering.
LASER_CUES: dict = {
    c.name: c for c in (
        Off, AmbientLines, SkyFan, BeatStep,
        BuildSpin, DropBurst, BreakdownDots,
    )
}
CUE_ORDER = ["off", "ambient_lines", "sky_fan", "beat_step",
             "build_spin", "drop_burst", "breakdown_dots"]
