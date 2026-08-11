"""
dmx.fixtures — the moving-head fixture model + patch/zone loading.

MovingHead encodes the 120W beam's 12-channel map and exposes a clean,
normalized API for scenes (pan/tilt in 0..1, dimmer 0..1, colour by name,
strobe rate 0..1). Each fixture owns its 12 DMX bytes; render() blits them
into the right universe buffer at its start address.

Two things belong to the fixture and NOT to the cues, so no scene can get them
wrong: finalize() (run once per frame after render, before blit) slew-limits
pan/tilt against what we actually sent last frame — a cue change or a program
switch glides instead of slamming the gearbox — then applies the show-wide
grand master and honours blackout. A program that genuinely wants to slam sets
head.snap for that frame; finalize clears it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import config as cfg


def _clip01(v: float) -> float:
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


def _toward(cur: int, target: int, max_delta: float) -> int:
    """Step cur toward target by at most max_delta raw units, never past it.
    Rounds INWARD (floor going up, ceil going down) so the clamp is never
    exceeded by the integer conversion."""
    if target > cur + max_delta:
        return min(65535, int(math.floor(cur + max_delta)))
    if target < cur - max_delta:
        return max(0, int(math.ceil(cur - max_delta)))
    return target


@dataclass
class MovingHead:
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
            tilt = _toward(self._last_tilt, tilt,
                           budget * self._arc_raw(cfg.MH_TILT_MIN, cfg.MH_TILT_MAX))
            self._write16_raw(pan_ch, pan)
            self._write16_raw(tilt_ch, tilt)
        self._last_pan, self._last_tilt = pan, tilt
        self.snap = False

        if blackout:
            self.ch[self.DIMMER] = 0
            self.ch[self.STROBE] = 0
        else:
            self.ch[self.DIMMER] = int(self.ch[self.DIMMER] * _clip01(master))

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


def load_moving_heads() -> list[MovingHead]:
    """Build the fixture list from the config patch table."""
    heads = []
    for name, universe, addr, zone in cfg.DMX_MOVING_HEADS:
        heads.append(MovingHead(name=name, universe=int(universe),
                                addr=int(addr), zone=str(zone)))
    return heads


def universes_used(heads: list[MovingHead]) -> set:
    return {h.universe for h in heads}


def zones_of(heads: list[MovingHead]) -> dict:
    """Ordered fixture lists per zone (order = patch order = physical row)."""
    z: dict = {}
    for h in heads:
        z.setdefault(h.zone, []).append(h)
    return z
