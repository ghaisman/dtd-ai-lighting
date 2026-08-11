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
(beat_count / pulse_count) via last-seen deltas. Never one-frame booleans: any
consumer slower than the 86 Hz analyzer will miss them.

The right-hand unit is patched mirror=True: X position and rotation direction
invert inside the fixture, so a cue writes ONE set of values and the room reads
symmetric for free.

Config keys from the wave-2 block are read through getattr defaults, so this
module imports cleanly before that block exists.
"""
from __future__ import annotations

import logging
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

    def strobe(self, hz: float, now: float) -> bool:
        """Gate-strobe CH1 at `hz` (capped at LASER_STROBE_MAX_HZ). Phase is
        derived from the timestamp rather than a frame counter, so this is
        immune to jitter and to frames the consumer never sees. Returns whether
        this frame is an ON frame."""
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
        emit = ((t * rate) % 1.0) < 0.5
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


class LaserCue:
    """Mirrors the mover Scene interface. ctx.lasers is the fixture list,
    ctx.show is the Director's ShowFrame."""
    name = "base"
    label = "Base"
    _seen_beat = -1               # -1 = not yet synced to the counters
    _seen_pulse = -1

    def enter(self, ctx) -> None:
        """Called once when the cue becomes active."""
        self._sync(ctx)

    def render(self, ctx) -> None:
        raise NotImplementedError

    # ── Event edges: counter deltas, never one-frame flags ────────────
    def _sync(self, ctx) -> None:
        self._seen_beat = int(_frame(ctx, "beat_count", 0))
        self._seen_pulse = int(_frame(ctx, "pulse_count", 0))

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
    """The "liquid sky" idle: one geometric line per unit in the palette colour,
    a slow colour flow, a gentle X wave and a rotation drift slow enough that
    the room reads it as breathing rather than movement."""
    name, label = "ambient_lines", "Ambient Lines"

    def render(self, ctx):
        now = _now(ctx)
        energy = _clip01(_frame(ctx, "energy", 0.35))
        color, flow = palette_laser(ctx)
        for las in _lasers(ctx):
            las.color(color, flow if flow else 18)
            las.pattern("geo", 0.03)
            las.size(0.40 + 0.20 * energy)
            las.rotate_angle((now * 0.010) % 1.0)   # ~100 s per turn
            las.pos(0.35, 0.62)                     # mirrored -> opens outward
            las.wave(0.10 + 0.10 * energy)
            las.on(True)


class SkyFan(LaserCue):
    """Beam-group fan held at the top of the safe band, L and R rotating in
    opposition — the mirrored unit inverts the direction for free."""
    name, label = "sky_fan", "Sky Fan"

    def render(self, ctx):
        energy = _clip01(_frame(ctx, "energy", 0.4))
        color, flow = palette_laser(ctx)
        for las in _lasers(ctx):
            las.color(color, flow)
            las.pattern("edge", 0.20)
            las.size(0.55 + 0.35 * energy)
            las.rotate_speed(0.10 + 0.25 * energy)
            las.pos(0.5, 1.0)                       # top of the safe band
            las.wave(0.0)
            las.on(True)


class BeatStep(LaserCue):
    """Angle steps through 8 quantised positions on every beat (on pulses when
    the grid isn't trusted); size breathes with the energy macro and swells for
    a moment after each step so the step reads as a hit, not a jump."""
    name, label = "beat_step", "Beat Step"
    STEPS = 8
    _i = 0
    _step_t = 0.0

    def enter(self, ctx):
        super().enter(ctx)
        self._i = 0
        self._step_t = _now(ctx)

    def render(self, ctx):
        self._render(ctx, 1.0)

    def _render(self, ctx, gain: float) -> None:
        """gain lets drop_burst reuse this look while it decays with drop_env."""
        now = _now(ctx)
        n = self._steps(ctx)
        if n:
            self._i = (self._i + n) % self.STEPS
            self._step_t = now
        env = _clip01(1.0 - (now - self._step_t) / 0.28)
        energy = _clip01(_frame(ctx, "energy", 0.4))
        color, flow = palette_laser(ctx)
        g = _clip01(gain)
        # A drop tail still belongs to the drop. This cue IS the `afterglow`
        # look, so it takes over from drop_burst mid-decay; without a floor on
        # the room's envelope the fan snaps from the burst's near-full size to
        # the ambient one on the handoff frame. Floor it instead and the tail
        # decays out of the burst the way every other surface does.
        tail = (_clip01(_frame(ctx, "drop_env", 0.0))
                if str(_frame(ctx, "drop_phase", "none")) == "tail" else 0.0)
        for las in _lasers(ctx):
            las.color(color, flow)
            las.pattern("geo", 0.50)
            las.size(_clip01(max(0.30 + 0.35 * energy + 0.20 * env,
                                 0.45 + 0.55 * tail) * g))
            las.rotate_angle(self._i / self.STEPS)
            las.pos(0.5, 0.55 + 0.35 * energy)
            las.wave(0.0)
            las.on(g > 0.05)


class BuildSpin(LaserCue):
    """The riser: spin rate, size and colour-flow all ramp with build_intensity,
    and the last bar of the phrase (phrase_pos > 0.875) adds the X wave so the
    room can feel the drop is one bar out."""
    name, label = "build_spin", "Build Spin"

    def render(self, ctx):
        b = _clip01(_frame(ctx, "build_intensity", 0.0))
        pp = _clip01(_frame(ctx, "phrase_pos", 0.0))
        color, _flow = palette_laser(ctx)
        for las in _lasers(ctx):
            # Flow accelerates with the build — and stays in CH3's FORWARD
            # band. The old `20 + 190*b` crossed 128 at b=0.57, so the second
            # half of every riser stalled and ran backwards.
            las.color(color, _flow_forward(0.10 + 0.90 * b))
            las.pattern("geo", 0.35)
            las.size(0.30 + 0.60 * b)
            las.rotate_speed(0.12 + 0.80 * b)
            las.pos(0.5, 0.55 + 0.45 * b)           # climbs inside the safe band
            las.wave((0.35 + 0.55 * b) if pp > 0.875 else 0.0)
            las.on(True)


class DropBurst(LaserCue):
    """The big moment, driven entirely by the Director's one drop envelope:

        hit    rainbow-7, widest fan, steady on;
        burst  8-segment colour on a fast flow + a CH1 gate-strobe (the only
               strobe these units have) at the capped rate;
        tail   settles into the beat_step look, decaying with drop_env;
        none   dark — the cue is harmless if it is left selected.
    """
    name, label = "drop_burst", "Drop Burst"
    RAINBOW7 = 90                 # CH2 rainbow-7 band
    SEG8 = 153                    # CH2 8-segment band centre
    SEG8_FLOW = 210               # fast, still under the speed cap
    STROBE_HZ = 8.0               # capped again by LASER_STROBE_MAX_HZ

    def enter(self, ctx):
        super().enter(ctx)
        self._step = BeatStep()
        self._step.enter(ctx)

    def render(self, ctx):
        if getattr(self, "_step", None) is None:     # never entered — be safe
            self._step = BeatStep()
            self._step.enter(ctx)
        phase = str(_frame(ctx, "drop_phase", "none"))
        env = _clip01(_frame(ctx, "drop_env", 0.0))
        now = _now(ctx)
        if phase == "hit":
            for las in _lasers(ctx):
                las.color(self.RAINBOW7, 0)
                las.pattern("geo", 0.62)
                las.size(1.0)
                las.rotate_angle(0.5)
                las.pos(0.5, 0.85)
                las.wave(0.0)
                las.on(True)
        elif phase == "burst":
            for las in _lasers(ctx):
                las.color(self.SEG8, self.SEG8_FLOW)
                las.pattern("anim1", 0.40)
                las.size(0.80 + 0.20 * env)
                las.rotate_speed(0.55 + 0.45 * env)
                las.pos(0.5, 0.80)
                las.wave(0.25)
                las.strobe(self.STROBE_HZ, now)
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
    """Breakdown: the dot group, small and near-static with a slow colour crawl.
    Keeps the room alive without competing with the movers' drift."""
    name, label = "breakdown_dots", "Breakdown Dots"

    def render(self, ctx):
        now = _now(ctx)
        energy = _clip01(_frame(ctx, "energy", 0.2))
        color, flow = palette_laser(ctx)
        for las in _lasers(ctx):
            las.color(color, min(flow, 24) if flow else 14)
            las.pattern("dots", 0.20)
            las.size(0.18 + 0.12 * energy)
            las.rotate_angle((now * 0.006) % 1.0)
            las.pos(0.5, 0.50)
            las.wave(0.0)
            las.on(True)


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
