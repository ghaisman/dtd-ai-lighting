"""
dmx.fixtures — the moving-head fixture models + patch/zone loading.

MovingHead encodes the 120W beam's 12-channel map and exposes a clean,
normalized API for scenes (pan/tilt in 0..1, dimmer 0..1, colour by name,
strobe rate 0..1). Each fixture owns its 12 DMX bytes; render() blits them
into the right universe buffer at its start address.

MidMovingHead is the second line over the dancefloor: a DIFFERENT model in
11-channel mode (SHOW_ARCHITECTURE.md 0.2) with the SAME public API, so one
program drives both lines and nothing above this file has to know which line
it is talking to. Everything that differs — 8-bit pan/tilt, a focus channel,
an inverted prism-rotation band, and the two channels that would hand the
fixture to itself — is contained in that class.

Two things belong to the fixture and NOT to the cues, so no scene can get them
wrong: finalize() (run once per frame after render, before blit) slew-limits
pan/tilt against what we actually sent last frame — a cue change or a program
switch glides instead of slamming the gearbox — then applies the show-wide
grand master and honours blackout. A program that genuinely wants to slam sets
head.snap for that frame; finalize clears it. The middle heads add a third:
the hazard channels are clamped/pinned in the fixture, not remembered in cues.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field

import config as cfg

log = logging.getLogger("fixtures")


def _cfg(name: str, default):
    """The MID_* keys arrived with the middle heads' chart — never explode on
    a config.py that predates them."""
    return getattr(cfg, name, default)


def _clip01(v: float) -> float:
    """0..1 clamp. NaN and the infinities are pinned, not passed through.

    This is a safety boundary, not a nicety. `nan < 0.0` and `nan > 1.0` are
    BOTH False, so the old two-branch clamp returned NaN unchanged and the
    int() one line later raised ValueError. Where that landed decided how bad
    it was: inside set_dimmer it aborted the scene render, and because
    DMXShow catches render errors and still ships the frame, every head kept
    receiving reset_defaults() — dimmer 0 at the centred pose — for as long as
    the NaN lasted (the rig's "black and pointing down"). Inside finalize()'s
    grand-master multiply it was worse: that call sits OUTSIDE any try, so it
    killed the DMX thread outright and froze the rig on its last frame.

    One NaN in the signal chain must cost at most a dark frame. +inf pins to
    1.0 and -inf to 0.0, which the comparisons already did correctly.
    """
    if v != v:                    # NaN — the only value unequal to itself
        return 0.0
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


def _clip8(v) -> int:
    """0..255 byte clamp, NaN-safe for the same reason as _clip01."""
    if v != v:                    # NaN
        return 0
    return 0 if v < 0 else 255 if v > 255 else int(v)


# ══════════════════════════════════════════════════════════════════════
# The TWO-BAND TILT MODEL (CHOREOGRAPHY.md 8.6; annex RC rec 8)
# ══════════════════════════════════════════════════════════════════════
# The room has TWO separate places a booth beam may point, and a wide band
# between them that is the CROWD'S FACES. All three are RAW mechanical
# fractions — the units dmx_calibrate records:
#
#   SHOW band   tilt MH_TILT_MIN..MH_TILT_MAX (0.000..0.070) at ANY pan in
#               the show arc. This band IS program space: set_tilt() maps
#               0..1 onto it and clamps, so no cue can author anything else.
#   APRON zone  tilt MH_APRON_TILT_LO..HI (0.400..0.700) AND pan
#               MH_APRON_PAN_LO..HI (0.500..0.815) — the strip of floor in
#               front of the booth, recorded by the calibrator's 'tdown'
#               flow. Reached ONLY by explicit apron gestures, through the
#               raw setters, and only while MH_APRON_AVAILABLE arms it.
#   FORBIDDEN   everything else. It is DERIVED from the two bands, never
#     region    configured: tilt strictly between them (0.070, 0.400) at any
#               pan; PLUS tilt at apron depth with the pan OUTSIDE the apron
#               slice; PLUS tilt past the apron's far edge (> 0.700).
#
# ENFORCEMENT (this file, finalize(), same tier as the laser Y-clamp): any
# frame whose OUTPUT tilt lands in the forbidden region is forced DARK —
# dimmer 0 AND strobe 0 — after every program/busk layer and before blit.
# Eye safety is a fact about the fixture, not a rule a cue can be trusted
# to remember (same doctrine as the MID CH10/CH11 pins).
#
# The head may still MOVE through the gap: that is the DARK TRANSIT, and it
# is exactly why the darkening is keyed on the OUTPUT and not on intent.
# Crossing between the two legal bands stays dark for MH_APRON_TRANSIT_S
# after the crossing as well — the wire lands in one frame, but the gearbox
# needs the better part of a second to swing the ~60 degrees the gap spans,
# and the light must not come back while the beam is still sweeping across
# the faces the gap describes.
#
# The recorded numbers below are the OUTER BOUND of every legal band, hard-
# coded for the same reason MidMovingHead.COLOR_MAX is: config may NARROW a
# band (a smaller window is a smaller hazard) but may not widen one past the
# geometry that was actually surveyed. Re-surveying the room is a bench job
# that edits this constant beside config.py, deliberately two keys.
RECORDED_SHOW_TILT = (0.0, 0.07)        # MH_TILT_MIN..MH_TILT_MAX, recorded
RECORDED_APRON_TILT = (0.4, 0.7)        # MH_APRON_TILT_LO..HI, recorded
RECORDED_APRON_PAN = (0.5, 0.815)       # MH_APRON_PAN_LO..HI, recorded
# Dark-transit hold. Floor = the dark-move doctrine's own minimum (8.4's
# 0.35-0.5 s band); config may only LENGTHEN it, because a longer dark
# crossing is the safer one.
APRON_TRANSIT_S = 0.9
APRON_TRANSIT_MIN_S = 0.35
APRON_TRANSIT_MAX_S = 3.0

_WARNED: set = set()


def _warn_once(key: str, msg: str, *args) -> None:
    """Geometry complaints repeat 40x a second or not at all."""
    if key not in _WARNED:
        _WARNED.add(key)
        log.warning(msg, *args)


def _ordered(a, b) -> tuple:
    a, b = float(a), float(b)
    return (a, b) if a <= b else (b, a)


def _narrowed(lo: float, hi: float, bound: tuple, key: str,
              what: str) -> tuple:
    """[lo, hi] intersected with the recorded bound. Config may only NARROW."""
    blo, bhi = bound
    nlo, nhi = max(lo, blo), min(hi, bhi)
    if nlo > lo + 1e-9 or nhi < hi - 1e-9:
        _warn_once(key, "%s is %.3f..%.3f, wider than the recorded geometry "
                        "%.3f..%.3f - NARROWED to the recording. Widening it "
                        "means re-surveying the room and editing "
                        "dmx/fixtures.RECORDED_* beside config.py.",
                   what, lo, hi, blo, bhi)
    return (nlo, nhi)


def show_band() -> tuple:
    """(lo, hi) raw fractions of the SHOW band — the whole of program space."""
    lo, hi = _ordered(_cfg("MH_TILT_MIN", RECORDED_SHOW_TILT[0]),
                      _cfg("MH_TILT_MAX", RECORDED_SHOW_TILT[1]))
    lo, hi = _narrowed(lo, hi, RECORDED_SHOW_TILT, "show_band",
                       "the tilt window MH_TILT_MIN..MH_TILT_MAX")
    if hi <= lo:
        _warn_once("show_empty",
                   "the configured tilt window does not overlap the recorded "
                   "show band %.3f..%.3f - falling back to the recording, "
                   "which is the band the room was surveyed at.",
                   *RECORDED_SHOW_TILT)
        return RECORDED_SHOW_TILT
    return (lo, hi)


def apron_zone():
    """(pan_lo, pan_hi, tilt_lo, tilt_hi) in raw fractions, or None while
    uncalibrated / nonsensical / merged with the show band.

    A degenerate or partial recording means NO zone — the safe reading of
    'we are not sure where the strip is'. So does a band that TOUCHES the
    show window: the whole point of the two-band model is that the face
    band between the two stays illegal, and one merged window would
    legalize every tilt from the ceiling to the floor."""
    try:
        lo_p, hi_p = _ordered(_cfg("MH_APRON_PAN_LO", -1.0),
                              _cfg("MH_APRON_PAN_HI", -1.0))
        lo_t, hi_t = _ordered(_cfg("MH_APRON_TILT_LO", -1.0),
                              _cfg("MH_APRON_TILT_HI", -1.0))
    except (TypeError, ValueError):
        return None
    if min(lo_p, hi_p, lo_t, hi_t) < 0.0 or hi_p <= lo_p or hi_t <= lo_t:
        return None
    lo_p, hi_p = _narrowed(lo_p, hi_p, RECORDED_APRON_PAN, "apron_pan",
                           "the apron pan slice MH_APRON_PAN_LO..HI")
    lo_t, hi_t = _narrowed(lo_t, hi_t, RECORDED_APRON_TILT, "apron_tilt",
                           "the apron tilt band MH_APRON_TILT_LO..HI")
    if hi_p <= lo_p or hi_t <= lo_t:
        return None
    s_lo, s_hi = show_band()
    if lo_t <= s_hi and hi_t >= s_lo:
        _warn_once("apron_merge",
                   "APRON refused: the apron tilt band %.3f..%.3f touches the "
                   "show window %.3f..%.3f. The two-band model exists to keep "
                   "the face band BETWEEN them illegal; one merged window "
                   "would legalize it.", lo_t, hi_t, s_lo, s_hi)
        return None
    return (lo_p, hi_p, lo_t, hi_t)


def apron_available() -> bool:
    """True only when the feature flag is ON and the zone is calibrated —
    the flag alone can never buy an uncalibrated aim."""
    return bool(_cfg("MH_APRON_AVAILABLE", False)) and apron_zone() is not None


def apron_aim_tilt():
    """The recorded wash aim (MH_APRON_TILT) as a RAW fraction, clamped into
    the zone, or None while the zone is unavailable. The one place the
    programs and the busk layer read the aim from, so neither can invent a
    depth the enforcement below would refuse."""
    z = apron_zone()
    if z is None or not apron_available():
        return None
    t = float(_cfg("MH_APRON_TILT", -1.0))
    if t != t or t < 0.0:
        return None
    if not (z[2] <= t <= z[3]):
        _warn_once("apron_aim",
                   "MH_APRON_TILT %.3f is outside the recorded apron band "
                   "%.3f..%.3f - clamped into it.", t, z[2], z[3])
        t = min(z[3], max(z[2], t))
    return t


def transit_s() -> float:
    """The dark-transit hold, wall-clock seconds. Config may lengthen it up
    to APRON_TRANSIT_MAX_S; it may never shorten it below the dark-move
    doctrine's own floor."""
    try:
        v = float(_cfg("MH_APRON_TRANSIT_S", APRON_TRANSIT_S))
    except (TypeError, ValueError):
        v = APRON_TRANSIT_S
    if v != v:                            # NaN
        v = APRON_TRANSIT_S
    return min(APRON_TRANSIT_MAX_S, max(APRON_TRANSIT_MIN_S, v))


def _classify(pan: float, tilt: float, show: tuple, zone, eps: float) -> str:
    """'show' | 'apron' | 'gap' for one RAW (pan, tilt).

    `eps` is a raw quantisation slack (~1.5 wire units): a command of
    exactly the band edge survives int(frac * units) and comes back a hair
    under it, and an edge that classifies its own aim as forbidden would
    black out the very frame the geometry was recorded for."""
    if show[0] - eps <= tilt <= show[1] + eps:
        return "show"
    if (zone is not None
            and zone[2] - eps <= tilt <= zone[3] + eps
            and zone[0] - eps <= pan <= zone[1] + eps):
        return "apron"
    return "gap"


def tilt_band(pan: float, tilt: float, *, mid: bool = False) -> str:
    """The band one RAW (pan, tilt) is in — the ONE predicate the eval, the
    tests and finalize() all read, so nobody re-derives the geometry.

    The middle line has no apron: the strip is the floor in front of the
    BOOTH, only the booth line's throw reaches it, and that line's arc is
    the one the zone was recorded in. Its legal band is its own calibrated
    tilt window and nothing else."""
    if mid:
        lo, hi = _ordered(_cfg("MID_TILT_MIN", 0.0), _cfg("MID_TILT_MAX", 1.0))
        return _classify(pan, tilt, (lo, hi), None, 1.5 / 255.0)
    z = apron_zone() if apron_available() else None
    return _classify(pan, tilt, show_band(), z, 1.5 / 65535.0)


def tilt_forbidden(pan: float, tilt: float, *, mid: bool = False) -> bool:
    """Is this RAW (pan, tilt) in the derived forbidden region?"""
    return tilt_band(pan, tilt, mid=mid) == "gap"


class _TwoBandTilt:
    """The structural half of the two-band model, shared by both fixture
    models (the geometry itself differs; the discipline does not).

    State lives as class attributes shadowed per instance on first write,
    deliberately outside the dataclass fields: like the slew memory it
    describes where the fixture physically IS, not what a scene is asking
    for, so it must survive reset_defaults() and program switches."""

    _band_last = None                 # band of the frame we last SENT
    _gap_hold = 0.0                   # seconds of dark transit still owed

    def _tilt_bands(self) -> tuple:
        """(show, zone|None, eps) in this fixture's raw fractions."""
        raise NotImplementedError

    def _band_of(self, pan_f: float, tilt_f: float) -> str:
        show, zone, eps = self._tilt_bands()
        return _classify(pan_f, tilt_f, show, zone, eps)

    def _band_jump(self, pan_f: float, tilt_f: float) -> bool:
        """Does this frame's tilt COMMAND leave the band the wire is in?

        The slew clamp stands aside for exactly that move. A crossing is
        dark either way, and clamping it would drag a beam through the
        crowd's faces for seconds instead of frames — slow is the unsafe
        direction here, which is why this is the one exception to the
        gearbox rule (the fixture's own `snap` is the other)."""
        return (self._band_last is not None
                and self._band_of(pan_f, tilt_f) != self._band_last)

    def _band_guard(self, dt: float, pan_f: float, tilt_f: float,
                    crossing: bool = False) -> str:
        """Classify the OUTPUT and enforce the dark. Returns the band.

        Called once per frame from finalize(), after the slew clamp (so it
        judges what the wire will actually carry) and before the grand
        master (0 x master is still 0). `crossing` is the caller telling us
        it FORCED a crossing this frame (the dwell/disarmed auto-lift):
        that is a jump the band history cannot always see — on a fixture's
        very first frame there is no history at all — and it owes the same
        dark settling time as any other.

        The hold is never decremented on the frame it is armed, so a
        crossing is dark for at least the full MH_APRON_TRANSIT_S and never
        a frame less."""
        band = self._band_of(pan_f, tilt_f)
        armed = crossing or (self._band_last is not None
                             and band != self._band_last)
        if band == "gap":
            self._gap_hold = transit_s()   # re-armed for every gap frame
        elif armed:
            self._gap_hold = max(self._gap_hold, transit_s())
        elif self._gap_hold > 0.0:
            self._gap_hold = max(0.0, self._gap_hold
                                 - max(0.0, min(0.25, float(dt))))
        self._band_last = band
        if band == "gap" or self._gap_hold > 0.0:
            self.ch[self.DIMMER] = 0
            self.ch[self.STROBE] = 0
        return band


def _toward(cur: int, target: int, max_delta: float) -> int:
    """Step cur toward target by at most max_delta raw units, never past it.
    Rounds INWARD (floor going up, ceil going down) so the clamp is never
    exceeded by the integer conversion.

    A NaN target holds position: both comparisons below are False against NaN,
    so returning `target` would hand the caller a NaN to write to the wire.
    Staying put is the safe reading of "we do not know where to go"."""
    if target != target:          # NaN
        return cur
    if target > cur + max_delta:
        return min(65535, int(math.floor(cur + max_delta)))
    if target < cur - max_delta:
        return max(0, int(math.ceil(cur - max_delta)))
    return target


@dataclass
class MovingHead(_TwoBandTilt):
    name: str
    universe: int
    addr: int                     # 1-based DMX start channel
    zone: str
    ch: list = field(default_factory=lambda: [0] * cfg.MH_CHANNELS)

    # Set by a program for ONE frame to bypass the slew clamp (drop hits are
    # supposed to slam). finalize() clears it every frame.
    snap: bool = False
    # Slew memory: the raw 16-bit pan/tilt we last SENT. Deliberately outside
    # reset_defaults() — it describes where the fixture physically is, not what
    # a scene is asking for, so wiping it every frame would defeat the clamp.
    # None until the first finalize(), so startup adopts the target instead of
    # crawling out of 0.
    _last_pan: int | None = field(default=None, repr=False)
    _last_tilt: int | None = field(default=None, repr=False)
    # APRON dwell meter (seconds the WIRE has sat inside the down-tilt
    # zone). Fixture state, not scene state: the 2-bar auto-lift must
    # survive program switches, so it lives beside the slew memory.
    _apron_dwell: float = field(default=0.0, repr=False)

    # ── Channel indices (0-based within this fixture) ─────────────────
    PAN, PAN_FINE, TILT, TILT_FINE = 0, 1, 2, 3
    SPEED, DIMMER, STROBE = 4, 5, 6
    COLOR, GOBO, PRISM, AUTO, RESET = 7, 8, 9, 10, 11

    def reset_defaults(self) -> None:
        """Blackout + sane control channels (called each frame before a scene)."""
        for i in range(cfg.MH_CHANNELS):
            self.ch[i] = 0
        self.ch[self.SPEED] = cfg.MH_SPEED
        # pan/tilt default to centre so an unset scene doesn't slam to a corner
        self.set_pan(0.5)
        self.set_tilt(0.5)

    # ── Movement (16-bit coarse+fine) ─────────────────────────────────
    def _write16(self, coarse_ch: int, frac: float) -> None:
        raw = int(_clip01(frac) * 65535)
        self.ch[coarse_ch] = (raw >> 8) & 0xFF
        self.ch[coarse_ch + 1] = raw & 0xFF

    def _write16_raw(self, coarse_ch: int, raw: int) -> None:
        """Same as _write16 but in raw 16-bit units (used by the slew clamp,
        which works in the units it last sent)."""
        raw = 0 if raw < 0 else 65535 if raw > 65535 else int(raw)
        self.ch[coarse_ch] = (raw >> 8) & 0xFF
        self.ch[coarse_ch + 1] = raw & 0xFF

    def _read16(self, coarse_ch: int) -> int:
        return ((self.ch[coarse_ch] & 0xFF) << 8) | (self.ch[coarse_ch + 1] & 0xFF)

    def _pan_ch(self) -> int:
        return self.TILT if cfg.MH_PAN_TILT_SWAP else self.PAN

    def _tilt_ch(self) -> int:
        return self.PAN if cfg.MH_PAN_TILT_SWAP else self.TILT

    def set_pan_raw(self, frac: float) -> None:
        """Raw mechanical position 0..1 (full sweep). For calibration only —
        bypasses invert + usable-range mapping."""
        self._write16(self._pan_ch(), frac)

    def set_tilt_raw(self, frac: float) -> None:
        self._write16(self._tilt_ch(), frac)

    def set_pan(self, v: float) -> None:
        """Scene-facing: 0..1 maps into the calibrated [MH_PAN_MIN, MAX] arc,
        with optional inversion."""
        if cfg.MH_PAN_INVERT:
            v = 1.0 - v
        self._write16(self._pan_ch(),
                      cfg.MH_PAN_MIN + _clip01(v) * (cfg.MH_PAN_MAX - cfg.MH_PAN_MIN))

    def set_tilt(self, v: float) -> None:
        if cfg.MH_TILT_INVERT:
            v = 1.0 - v
        self._write16(self._tilt_ch(),
                      cfg.MH_TILT_MIN + _clip01(v) * (cfg.MH_TILT_MAX - cfg.MH_TILT_MIN))

    def set_speed(self, v: int) -> None:
        self.ch[self.SPEED] = max(0, min(255, int(v)))

    # ── Intensity ─────────────────────────────────────────────────────
    def set_dimmer(self, level: float) -> None:
        self.ch[self.DIMMER] = int(_clip01(level) * 255)

    def set_strobe(self, rate: float) -> None:
        """rate 0 = open (steady), 0<rate<=1 = slow→fast strobe on ch7."""
        if rate <= 0.0:
            self.ch[self.STROBE] = 0
        else:
            lo = cfg.MH_STROBE_MIN
            self.ch[self.STROBE] = int(lo + _clip01(rate) * (255 - lo))

    # ── Colour / gobo / prism (wheels) ────────────────────────────────
    def set_color(self, name_or_val) -> None:
        if isinstance(name_or_val, str):
            val = cfg.MH_COLORS.get(name_or_val, 0)
        else:
            val = int(name_or_val)
        self.ch[self.COLOR] = max(0, min(127, val))

    def set_gobo(self, name_or_val) -> None:
        if isinstance(name_or_val, str):
            val = cfg.MH_GOBOS.get(name_or_val, 0)
        else:
            val = int(name_or_val)
        self.ch[self.GOBO] = max(0, min(127, val))

    def set_prism(self, on: bool = False, rotate: float = 0.0) -> None:
        # ch10: 0-99 off, 100-127 static, 128-255 rotation speed.
        if not on:
            self.ch[self.PRISM] = 0
        elif rotate <= 0.0:
            self.ch[self.PRISM] = 110
        else:
            self.ch[self.PRISM] = int(128 + _clip01(rotate) * 127)

    # ── Frame finalize (slew limit + grand master + blackout) ─────────
    @staticmethod
    def _arc_raw(lo: float, hi: float) -> float:
        """Width of the calibrated arc in raw 16-bit units. A degenerate arc
        (MIN == MAX, i.e. uncalibrated) falls back to the full sweep so the
        slew budget still means something for raw/calibration writes."""
        span = abs(float(hi) - float(lo))
        return (span if span > 1e-6 else 1.0) * 65535.0

    def finalize(self, dt: float, master: float = 1.0,
                 blackout: bool = False) -> None:
        """Called once per frame AFTER the scene rendered, BEFORE blit.

        Three jobs the cues must not have to think about:
          1. slew limit — pan/tilt may move at most MH_MAX_SLEW_PER_S (in
             fractions of the calibrated arc per second) away from the frame we
             actually sent. Compared against the OUTPUT, not the target, so a
             scene spamming a far-away position still walks there smoothly.
             `snap` opts this frame out; it is always cleared here.
          2. grand master — applied to the dimmer byte, so no scene can escape
             the show-wide fader.
          3. blackout — panic beats everything: dark and not strobing.
          4. the TWO-BAND TILT MODEL (8.6) — the forbidden region is forced
             dark, structurally, whatever the cue authored.
        """
        pan_ch, tilt_ch = self._pan_ch(), self._tilt_ch()
        pan, tilt = self._read16(pan_ch), self._read16(tilt_ch)

        if self._last_pan is None or self._last_tilt is None:
            pass                        # first frame: adopt wherever we point
        elif not self.snap:
            budget = (max(0.0, min(0.25, float(dt)))
                      * float(getattr(cfg, "MH_MAX_SLEW_PER_S", 1.4)))
            pan = _toward(self._last_pan, pan,
                          budget * self._arc_raw(cfg.MH_PAN_MIN, cfg.MH_PAN_MAX))
            # A tilt COMMAND that leaves the band the wire is in crosses the
            # forbidden gap: dark either way, so it goes at once (see
            # _band_jump) instead of crawling through the crowd's faces.
            if not self._band_jump(pan / 65535.0, tilt / 65535.0):
                tilt = _toward(self._last_tilt, tilt,
                               budget * self._arc_raw(cfg.MH_TILT_MIN,
                                                      cfg.MH_TILT_MAX))
            self._write16_raw(pan_ch, pan)
            self._write16_raw(tilt_ch, tilt)
        # The two-band enforcement (CHOREOGRAPHY 8.6) — after the slew clamp
        # so it judges what the wire will actually carry, before the slew
        # memory so a lift is what we remember having sent. The motion
        # LICENSE (8.1) needs no plumbing here on purpose: its impact tier
        # is capped at 1.15 arc/s, 82% of MH_MAX_SLEW_PER_S, so licensed
        # authored motion passes the clamp above untouched by design.
        tilt = self._band_enforce(dt, tilt_ch, pan, tilt)
        self._last_pan, self._last_tilt = pan, tilt
        self.snap = False

        if blackout:
            self.ch[self.DIMMER] = 0
            self.ch[self.STROBE] = 0
        else:
            self.ch[self.DIMMER] = int(self.ch[self.DIMMER] * _clip01(master))

    def _tilt_bands(self) -> tuple:
        """The booth line's own geometry: the show window, the apron zone
        while it is armed, and one 16-bit unit of quantisation slack."""
        return (show_band(),
                apron_zone() if apron_available() else None,
                1.5 / 65535.0)

    def _band_enforce(self, dt: float, tilt_ch: int,
                      pan: int, tilt: int) -> int:
        """The two-band model on the wire (CHOREOGRAPHY 8.6).

        Three jobs, in the order the geometry demands:

          1. the APRON's structural caps — dimmer <= MH_APRON_DIM_MAX,
             strobe 0, prism off — bind on EVERY in-zone wire frame,
             whoever authored it and whatever the dwell says. A beam at
             chest height is an eye-safety adjacency (annex RC).
          2. the DWELL auto-lift. Past MH_APRON_DWELL_S in the zone the
             beam leaves, and it leaves the only way the gap can be
             crossed: at once, onto the show-band edge NEAREST the zone,
             with the transit dark. (Nearest is the whole answer now that
             the model is two bands — every tilt in the show window is
             crowd-safe by construction, so the shortest crossing is also
             the safest one. The dwell meter decays while the command is
             clear, so re-entry needs roughly the time it spent dipped.)
             With the zone RECORDED but the feature disarmed the same lift
             runs immediately: an unarmed zone must never carry a frame.
          3. the FORBIDDEN region — everything outside both bands is forced
             dark, and so is the settling time after any band crossing.
             That is _band_guard, and it is the guarantee the whole model
             rests on: no lit frame, ever, with the beam in the gap.
        """
        dt = max(0.0, min(0.25, float(dt)))
        z = apron_zone()
        pf, tf = pan / 65535.0, tilt / 65535.0
        # The SAME box, with the same quantisation slack, that _classify
        # calls "apron": a frame the guard is about to call legal must be a
        # frame these caps have already bound.
        eps = 1.5 / 65535.0
        in_zone = (z is not None
                   and z[0] - eps <= pf <= z[1] + eps
                   and z[2] - eps <= tf <= z[3] + eps)
        if not in_zone:
            self._apron_dwell = max(0.0, self._apron_dwell - dt)
            self._band_guard(dt, pf, tilt / 65535.0)
            return tilt
        # The caps first: they bind on this frame even if the lift below
        # ends the wash on it.
        cap = int(_clip01(float(_cfg("MH_APRON_DIM_MAX", 0.4))) * 255)
        if self.ch[self.DIMMER] > cap:
            self.ch[self.DIMMER] = cap
        self.ch[self.STROBE] = 0
        self.ch[self.PRISM] = 0
        dwell_max = max(0.1, float(_cfg("MH_APRON_DWELL_S", 3.9)))
        lifted = (not apron_available()) or self._apron_dwell >= dwell_max
        if lifted:
            s_lo, s_hi = show_band()
            # The show-band edge on the zone's side — the shortest crossing.
            edge = s_hi if z[2] >= s_hi else s_lo
            tilt = max(0, min(65535, int(round(edge * 65535.0))))
            self._write16_raw(tilt_ch, tilt)
            # The meter is NOT reset here. It decays only while the command
            # is genuinely clear of the zone, so a program that keeps
            # asking parks against the boundary instead of buying itself a
            # fresh dwell every frame — re-entry costs the time it spent.
            # And it parks DARK: the lift is a forced crossing, so it owes
            # the dark transit, and it re-owes it for as long as the
            # program keeps commanding the pose the fixture just refused.
        else:
            self._apron_dwell += dt
        self._band_guard(dt, pf, tilt / 65535.0, crossing=lifted)
        return tilt

    # ── Output ────────────────────────────────────────────────────────
    def blit(self, buffers: dict) -> None:
        """Write our 12 channels into the universe buffer at addr (1-based)."""
        buf = buffers.get(self.universe)
        if buf is None:
            return
        out = bytes(max(0, min(255, c)) for c in self.ch[:cfg.MH_CHANNELS])
        start = self.addr - 1
        end = min(start + len(out), len(buf))     # a bad patch address must not
        if start < 0 or end <= start:             # grow the universe buffer and
            return                                # change the packet length
        buf[start:end] = out[:end - start]


@dataclass
class MidMovingHead(_TwoBandTilt):
    """The 4 middle heads — the second line over the dancefloor, 11-ch mode.

    A different model from the booth beams (SHOW_ARCHITECTURE.md 0.2): pan and
    tilt are 8-bit on CH1/CH2, there is a focus channel the booth heads do not
    have, the prism's rotation band runs backwards, and two channels can take
    the fixture away from us entirely.

    The public API is deliberately identical to MovingHead's — set_pan/set_tilt/
    set_dimmer/set_strobe/set_color/set_gobo/set_prism/reset_defaults/finalize/
    blit plus `snap` — because CHOREOGRAPHY.md 6 asks the same program to speak
    to both lines. A cue never learns which line it is driving; it asks for 0..1
    and this class decides what that means on this fixture.

    The hazards are structural, not conventions: colour is clamped to the 0-139
    slot band (140+ is the fixture's own colour-cycle), gobo to 0-127 (129+ is
    its pattern-cycle), and CH10/CH11 are pinned at blit time — see blit().
    """
    name: str
    universe: int
    addr: int                     # 1-based DMX start channel
    zone: str
    ch: list = field(default_factory=lambda: [0] * _cfg("MID_CHANNELS", 11))

    # Same one-frame slam bypass as MovingHead; finalize() clears it.
    snap: bool = False
    # Slew memory in this fixture's 8-bit units. Outside reset_defaults() for
    # the same reason as the booth head's: it describes where the head
    # physically is, not what a scene is asking for.
    _last_pan: int | None = field(default=None, repr=False)
    _last_tilt: int | None = field(default=None, repr=False)

    # ── Channel indices (0-based within this fixture) ─────────────────
    PAN, TILT, SPEED, DIMMER, STROBE = 0, 1, 2, 3, 4
    COLOR, GOBO, PRISM, FOCUS, AUTO, RESET = 5, 6, 7, 8, 9, 10

    # Hazard ceilings from the manufacturer chart. Hard-coded rather than
    # config, exactly like the laser's speed cap: config may not raise a limit
    # whose whole job is to keep the fixture out of its own auto modes.
    COLOR_MAX = 139               # 140-255 = auto colour-cycle
    GOBO_MAX = 127                # 129-255 = auto pattern-cycle (128 is the
                                  #   last fixed slot; we stop one below it)

    def reset_defaults(self) -> None:
        """Blackout + sane control channels (called each frame before a scene)."""
        for i in range(int(_cfg("MID_CHANNELS", 11))):
            self.ch[i] = 0
        self.ch[self.SPEED] = int(_cfg("MID_SPEED", 0))
        # CH9 is not a "leave it at zero" channel — 0 is a real focus position,
        # so every frame starts from the configured default. A cue or the
        # calibrator may still override it for this frame via set_focus().
        self.set_focus(_cfg("MID_FOCUS_DEFAULT", 128))
        # pan/tilt default to centre so an unset scene doesn't slam to a corner
        self.set_pan(0.5)
        self.set_tilt(0.5)

    # ── Movement (8-bit, CH1/CH2) ─────────────────────────────────────
    def _write8(self, chan: int, frac: float) -> None:
        self.ch[chan] = int(_clip01(frac) * 255)

    def set_pan_raw(self, frac: float) -> None:
        """Raw mechanical position 0..1 (full sweep). For calibration only —
        bypasses invert + usable-range mapping."""
        self._write8(self.PAN, frac)

    def set_tilt_raw(self, frac: float) -> None:
        self._write8(self.TILT, frac)

    def set_pan(self, v: float) -> None:
        """Scene-facing: 0..1 maps into the calibrated [MID_PAN_MIN, MAX] arc,
        with optional inversion. Same contract as the booth head — the floor
        line's arc is simply its own."""
        if _cfg("MID_PAN_INVERT", False):
            v = 1.0 - v
        lo, hi = _cfg("MID_PAN_MIN", 0.0), _cfg("MID_PAN_MAX", 1.0)
        self._write8(self.PAN, lo + _clip01(v) * (hi - lo))

    def set_tilt(self, v: float) -> None:
        if _cfg("MID_TILT_INVERT", False):
            v = 1.0 - v
        lo, hi = _cfg("MID_TILT_MIN", 0.0), _cfg("MID_TILT_MAX", 1.0)
        self._write8(self.TILT, lo + _clip01(v) * (hi - lo))

    def set_speed(self, v: int) -> None:
        self.ch[self.SPEED] = _clip8(v)

    # ── Intensity ─────────────────────────────────────────────────────
    def set_dimmer(self, level: float) -> None:
        self.ch[self.DIMMER] = int(_clip01(level) * 255)

    def set_strobe(self, rate: float) -> None:
        """rate 0 = open (steady), 0<rate<=1 = slow→fast strobe on ch5.
        The chart documents no bands, so MID_STROBE_MIN is a guess until a
        dmx_calibrate session finds the onset — the mapping is the booth
        head's so a cue's rate means the same thing on both lines."""
        if rate <= 0.0:
            self.ch[self.STROBE] = 0
        else:
            lo = int(_cfg("MID_STROBE_MIN", 20))
            self.ch[self.STROBE] = int(lo + _clip01(rate) * (255 - lo))

    # ── Colour / gobo / prism / focus (wheels) ────────────────────────
    def set_color(self, name_or_val) -> None:
        """Colour wheel (CH6). 140+ is the fixture's OWN colour-cycle program:
        it would start changing colour on its own clock, against the palette
        the whole room agreed on. Clamped here so no cue — and no raw value
        handed in by a bench tool — can reach it."""
        if isinstance(name_or_val, str):
            val = _cfg("MID_COLORS", {}).get(name_or_val, 0)
        else:
            val = int(name_or_val)
        self.ch[self.COLOR] = max(0, min(self.COLOR_MAX, val))

    def set_gobo(self, name_or_val) -> None:
        """Gobo wheel (CH7). 129+ is the auto pattern-cycle; same reasoning."""
        if isinstance(name_or_val, str):
            val = _cfg("MID_GOBOS", {}).get(name_or_val, 0)
        else:
            val = int(name_or_val)
        self.ch[self.GOBO] = max(0, min(self.GOBO_MAX, val))

    def set_prism(self, on: bool = False, rotate: float = 0.0) -> None:
        # CH8: 0-99 off, 100-127 static on, 128-255 rotation — but on THIS
        # model the rotation band runs 128 = fastest -> 255 = slowest, the
        # inverse of the booth head's. The shared API keeps its meaning
        # (rotate 0..1 = slow -> fast), so the byte is flipped right here:
        # byte = 255 - rotate*127. One cue asking both lines for 0.8 gets the
        # same spin on both.
        if not on:
            self.ch[self.PRISM] = 0
        elif rotate <= 0.0:
            self.ch[self.PRISM] = 110
        else:
            self.ch[self.PRISM] = int(255 - _clip01(rotate) * 127)

    def set_focus(self, v) -> None:
        """CH9 — no booth-head equivalent. reset_defaults() writes
        MID_FOCUS_DEFAULT every frame; this is the override (the calibrator
        hunts the sharp value with it)."""
        self.ch[self.FOCUS] = _clip8(v)

    # ── Frame finalize (slew limit + grand master + blackout) ─────────
    def _tilt_bands(self) -> tuple:
        """This line's own geometry: its calibrated window, NO apron, and
        one 8-bit unit of quantisation slack."""
        lo, hi = _ordered(_cfg("MID_TILT_MIN", 0.0), _cfg("MID_TILT_MAX", 1.0))
        return ((lo, hi) if hi > lo else (0.0, 1.0), None, 1.5 / 255.0)

    @staticmethod
    def _arc_raw(lo: float, hi: float) -> float:
        """Width of the calibrated arc in raw 8-bit units. A degenerate arc
        (MIN == MAX, i.e. uncalibrated) falls back to the full sweep so the
        slew budget still means something for raw/calibration writes."""
        span = abs(float(hi) - float(lo))
        return (span if span > 1e-6 else 1.0) * 255.0

    def finalize(self, dt: float, master: float = 1.0,
                 blackout: bool = False) -> None:
        """Identical discipline to MovingHead.finalize(), in 8-bit units.

        MH_MAX_SLEW_PER_S is deliberately the ONE budget for the whole rig:
        both lines travel at the same fraction-of-arc per second, so a gesture
        that crosses from the booth line to the floor line arrives at the speed
        it was authored at instead of racing ahead on whichever fixture has the
        coarser resolution. `snap` opts this frame out and is always cleared.
        """
        # Clamped on the way in as well as out: the slew memory has to be what
        # the wire will actually carry, or one out-of-range poke would leave
        # the clamp walking back from a position the head never went to.
        pan, tilt = _clip8(self.ch[self.PAN]), _clip8(self.ch[self.TILT])

        if self._last_pan is None or self._last_tilt is None:
            pass                        # first frame: adopt wherever we point
        elif not self.snap:
            budget = (max(0.0, min(0.25, float(dt)))
                      * float(_cfg("MH_MAX_SLEW_PER_S", 1.4)))
            pan = _clip8(_toward(
                self._last_pan, pan,
                budget * self._arc_raw(_cfg("MID_PAN_MIN", 0.0),
                                       _cfg("MID_PAN_MAX", 1.0))))
            if not self._band_jump(pan / 255.0, tilt / 255.0):
                tilt = _clip8(_toward(
                    self._last_tilt, tilt,
                    budget * self._arc_raw(_cfg("MID_TILT_MIN", 0.0),
                                           _cfg("MID_TILT_MAX", 1.0))))
            self.ch[self.PAN], self.ch[self.TILT] = pan, tilt
        # The two-band guard on this line too (CHOREOGRAPHY 8.6). The middle
        # line owns NO apron — the strip is the floor in front of the booth
        # and the zone's geometry is expressed in the BOOTH heads' arc — so
        # its legal band is its own calibrated tilt window and everything
        # outside it is forbidden. On the uncalibrated MID_TILT_MIN..MAX =
        # 0..1 that window is the whole sweep and this is a no-op, which is
        # the honest answer: an unsurveyed line has no geometry to enforce.
        # Narrow the window on the bench and the same guard binds here.
        self._band_guard(dt, pan / 255.0, tilt / 255.0)
        self._last_pan, self._last_tilt = pan, tilt
        self.snap = False

        if blackout:
            self.ch[self.DIMMER] = 0
            self.ch[self.STROBE] = 0
        else:
            self.ch[self.DIMMER] = int(self.ch[self.DIMMER] * _clip01(master))

    # ── Output ────────────────────────────────────────────────────────
    def blit(self, buffers: dict) -> None:
        """Write our 11 channels into the universe buffer at addr (1-based),
        with CH10 and CH11 PINNED to 0 whatever the channel state says.

        The pin lives here, at the last write before the wire, because it is a
        fact about the fixture rather than a rule a cue can be trusted to
        remember: CH10 >= 60 hands the head to its internal auto/sound shows
        (it stops taking our pan/tilt at all) and CH11 >= 250 held ~5 s resets
        it mid-set. Pinning the OUTPUT means even a raw poke of ch[AUTO] = 255
        — a stray scene, a bench script, a future program — never reaches the
        fixture. dmx_calibrate's `fixreset` writes the buffer AFTER blit, which
        is precisely why that one deliberate bench path still works.
        """
        buf = buffers.get(self.universe)
        if buf is None:
            return
        vals = [max(0, min(255, c))
                for c in self.ch[:int(_cfg("MID_CHANNELS", 11))]]
        for pinned in (self.AUTO, self.RESET):
            if pinned < len(vals):
                vals[pinned] = 0
        # The colour/gobo ceilings are re-clamped on the way out for the same
        # reason CH10/CH11 are pinned here: set_color/set_gobo already refuse
        # the auto-cycle bands, but a raw ch[] poke never went through them,
        # and 140+/129+ on the wire hands the wheel to the fixture's own clock.
        if self.COLOR < len(vals):
            vals[self.COLOR] = min(self.COLOR_MAX, vals[self.COLOR])
        if self.GOBO < len(vals):
            vals[self.GOBO] = min(self.GOBO_MAX, vals[self.GOBO])
        out = bytes(vals)
        start = self.addr - 1
        end = min(start + len(out), len(buf))     # a bad patch address must not
        if start < 0 or end <= start:             # grow the universe buffer and
            return                                # change the packet length
        buf[start:end] = out[:end - start]


# Fixture profiles a patch row may name in its optional 5th field. "beam12" is
# the historical default: every row written before the field existed is a booth
# beam, and must keep loading as one.
PROFILES = {"beam12": MovingHead, "mid11": MidMovingHead}
DEFAULT_PROFILE = "beam12"


def load_moving_heads() -> list:
    """Build the fixture list from the config patch table.

    Rows are (name, universe, addr, zone[, profile]). An unknown profile is
    skipped rather than guessed: writing a channel map we are not sure of into
    a live universe is how a head ends up in auto mode, or how a 12-channel
    write walks over the next fixture's pan.
    """
    heads = []
    for row in cfg.DMX_MOVING_HEADS:
        try:
            name, universe, addr = row[0], int(row[1]), int(row[2])
            zone = str(row[3])
            profile = str(row[4]) if len(row) > 4 else DEFAULT_PROFILE
        except (TypeError, ValueError, IndexError, KeyError):
            log.warning("Bad DMX_MOVING_HEADS row %r - skipped", row)
            continue
        cls = PROFILES.get(profile)
        if cls is None:
            log.warning("Unknown fixture profile %r for head %r - skipped "
                        "(have %s)", profile, name, list(PROFILES))
            continue
        heads.append(cls(name=str(name), universe=universe,
                         addr=addr, zone=zone))
    return heads


def universes_used(heads: list[MovingHead]) -> set:
    return {h.universe for h in heads}


def zones_of(heads: list[MovingHead]) -> dict:
    """Ordered fixture lists per zone (order = patch order = physical row)."""
    z: dict = {}
    for h in heads:
        z.setdefault(h.zone, []).append(h)
    return z
