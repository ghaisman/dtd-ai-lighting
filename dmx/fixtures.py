"""
dmx.fixtures — the moving-head fixture model + patch/zone loading.

MovingHead encodes the 120W beam's 12-channel map and exposes a clean,
normalized API for scenes (pan/tilt in 0..1, dimmer 0..1, colour by name,
strobe rate 0..1). Each fixture owns its 12 DMX bytes; render() blits them
into the right universe buffer at its start address.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import config as cfg


def _clip01(v: float) -> float:
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


@dataclass
class MovingHead:
    name: str
    universe: int
    addr: int                     # 1-based DMX start channel
    zone: str
    ch: list = field(default_factory=lambda: [0] * cfg.MH_CHANNELS)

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

    # ── Output ────────────────────────────────────────────────────────
    def blit(self, buffers: dict) -> None:
        """Write our 12 channels into the universe buffer at addr (1-based)."""
        buf = buffers.get(self.universe)
        if buf is None:
            return
        start = self.addr - 1
        buf[start:start + cfg.MH_CHANNELS] = bytes(
            max(0, min(255, c)) for c in self.ch)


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
