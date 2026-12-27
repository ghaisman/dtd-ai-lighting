"""Where every light is, and what the heads may do.

Metres, as in visualizer/room.json: x toward the DJ's left with 0 in the middle, y up, z from
the booth (0) to the back (9). A frame of the room is three things: ceiling (8, 200, 3),
triangle (1014, 3), both linear light 0..1, and Heads.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

import config as cfg
from dmx.fixtures import show_band

ROOM = json.loads((Path(__file__).resolve().parent.parent / "visualizer" / "room.json").read_text(encoding="utf-8"))
_c, _t, _s = ROOM["ceiling"], ROOM["triangle"], ROOM["shell"]
STRIPS, LEDS, TRI = _c["strips"], _c["leds_per_strip"], _t["leds"]

# ── ceiling: rows go from the booth to the back, pixels from the DJ's left (+x) to right ──
ROW_Z = np.linspace(_c["z_first"], _c["z_last"], STRIPS, dtype=np.float32)
LED_X = np.linspace(_c["strip_length"] / 2, -_c["strip_length"] / 2, LEDS, dtype=np.float32)
X, Z = np.broadcast_to(LED_X, (STRIPS, LEDS)), np.broadcast_to(ROW_Z[:, None], (STRIPS, LEDS))
U = X / LED_X[0]                                   # -1..1 across
V = np.broadcast_to(np.linspace(0, 1, STRIPS, dtype=np.float32)[:, None], (STRIPS, LEDS))      # 0 booth .. 1 back

# ── triangle: a ring that starts at the DJ's left front corner, runs along the booth edge
#    to the right corner, then to the tip that points into the room, and back ──
_corner = np.array(_t["corners"], np.float32)
_edge = np.linalg.norm(np.roll(_corner, -1, 0) - _corner, axis=1)
_d = np.arange(TRI) / TRI * _edge.sum()
_start = np.r_[0, np.cumsum(_edge)]
TRI_SIDE = np.searchsorted(_start, _d, "right") - 1        # 0 booth edge, 1 right side, 2 left side
TRI_ON = ((_d - _start[TRI_SIDE]) / _edge[TRI_SIDE]).astype(np.float32)      # 0..1 along that side
TRI_XYZ = _corner[TRI_SIDE] * (1 - TRI_ON[:, None]) + _corner[(TRI_SIDE + 1) % 3] * TRI_ON[:, None]
TRI_RING = (np.arange(TRI) / TRI).astype(np.float32)       # 0..1 all the way round
TRI_X = TRI_XYZ[:, 0]
TRI_TIP = ((TRI_XYZ[:, 2] - _corner[0, 2]) / (_corner[2, 2] - _corner[0, 2])).astype(np.float32)     # 0 at the booth edge .. 1 at the tip

# ── the LED screen over the booth, which everybody faces: the only light here that can show a picture
#    or a word. A frame is (64, 512, 3), linear light 0..1; row 0 is the top, column 0 the crowd's left ──
SCREEN_ROWS, SCREEN_COLS = ROOM["screen"]["rows"], ROOM["screen"]["cols"]
SCREEN_X = np.broadcast_to(np.linspace(-1, 1, SCREEN_COLS, dtype=np.float32), (SCREEN_ROWS, SCREEN_COLS))                  # -1 crowd's left .. 1 right
SCREEN_Y = np.broadcast_to(np.linspace(1, -1, SCREEN_ROWS, dtype=np.float32)[:, None] * SCREEN_ROWS / SCREEN_COLS, (SCREEN_ROWS, SCREEN_COLS))    # the same scale: +-0.125

# ── heads ──
_m = ROOM["movers"]
HEADS = len(_m)
HEAD_XYZ = np.array([m["position"] for m in _m], np.float32)
FACES = np.array([m["faces"] for m in _m], np.float32)     # +1 toward the back, -1 toward the booth
FORWARD = np.array([m["forward_pan"] for m in _m])
BOOTH, MID = slice(0, 8), slice(8, 12)
PAN_DEG, TILT_DEG = 540.0, 180.0
AZ_MIN, AZ_MAX = ((np.array([cfg.MH_PAN_MIN, cfg.MH_PAN_MAX]) - FORWARD[0]) * PAN_DEG)      # booth heads: about -70..70
DIP_MAX = show_band()[1] * TILT_DEG if cfg.MH_TILT_MAX > show_band()[1] else cfg.MH_TILT_MAX * TILT_DEG   # about 9
DOWN = 62.0                  # a middle head steeper than this shines on heads and floor, not into eyes
DOWN_DIM = 0.6
SPEED = np.array([[180.0], [135.0]])        # degrees/s the heads surely manage, pan and tilt
SETTLE_S = 0.15              # dark this long after passing eye level
BLANK_S = 0.1                # dark while the colour wheel turns
CROWD = (-3.4, 2.95, 3.0, 9.0, 1.95)       # x, x, z, z, height
DJ = (-1.5, 1.2, 0.2, 1.95, 2.25)


class Heads:
    """What the twelve heads should do in this frame. All arrays run over the heads:
    0..7 over the booth (from the DJ's left), 8..11 in the middle of the room."""

    def __init__(self):
        self.az = np.zeros(HEADS)            # degrees left/right of where the head faces, + toward -x for the booth
        self.dip = np.zeros(HEADS)           # degrees below level
        self.dim = np.zeros(HEADS)           # 0..1
        self.strobe = np.zeros(HEADS)        # 0 = steady, else 0..1 slow to fast; ignored unless Score.strobe
        self.color = ["white"] * HEADS       # red green blue yellow orange cyan white, and magenta on the booth heads
        self.gobo = ["open"] * HEADS         # open dots lines break star
        self.prism = np.zeros(HEADS, bool)   # splits the spot in a ring of spots ...
        self.spin = np.zeros(HEADS)          # ... that turns, 0..1
        self.floor = np.zeros(8, bool)       # booth heads that light the floor before the booth instead (dim, 4 s at most)

    def aim(self, which, points):
        """Point heads (index, slice or list) at places in the room, metres."""
        i = np.arange(HEADS)[which]
        d = np.asarray(points, float) - HEAD_XYZ[i]
        self.az[i] = np.degrees(np.arctan2(-d[..., 0] * FACES[i], d[..., 2] * FACES[i]))
        self.dip[i] = np.degrees(np.arctan2(-d[..., 1], np.hypot(d[..., 0], d[..., 2])))

    def paint(self, which, color):
        for i in np.atleast_1d(np.arange(HEADS)[which]):
            self.color[i] = color


def rays(az, dip):
    a, e = np.radians(az), np.radians(dip)
    return np.stack([-np.sin(a) * np.cos(e) * FACES, -np.sin(e), np.cos(a) * np.cos(e) * FACES], 1)


def landing(az, dip):
    """Where each beam meets a wall, the ceiling or the floor."""
    d = rays(az, dip)
    lo, hi = np.array([_s["x"][0], 0, _s["z"][0]]), np.array([_s["x"][1], _s["ceiling"], _s["z"][1]])
    with np.errstate(divide="ignore", invalid="ignore"):
        far = np.where(d > 0, (hi - HEAD_XYZ) / d, np.where(d < 0, (lo - HEAD_XYZ) / d, np.inf))
    return HEAD_XYZ + d * far.min(1)[:, None]


def in_eyes(az, dip, spare=0.0):
    """Does the beam cross where people's heads are, or come within `spare` metres of it?"""
    end = landing(az, dip)
    p = HEAD_XYZ[:, None] + (end - HEAD_XYZ)[:, None] * np.linspace(0, 1, 40)[None, :, None]
    hit = np.zeros(HEADS, bool)
    for x0, x1, z0, z1, top in (CROWD, DJ):
        hit |= ((p[..., 0] > x0 - spare) & (p[..., 0] < x1 + spare) & (p[..., 2] > z0 - spare) & (p[..., 2] < z1 + spare) & (p[..., 1] < top + spare)).any(1)
    return hit


class Rig:
    """Puts Heads onto the real fixture classes, with the limits no design can get around."""

    def __init__(self):
        self.color = [None] * HEADS
        self.blank = np.zeros(HEADS)
        self.az = np.zeros(HEADS)
        self.at = None               # where the heads are by now if they are slow
        self.dark = np.zeros(HEADS)  # seconds they still have to stay dark

    def apply(self, heads: Heads, fixtures, strobe: bool, dt: float) -> None:
        """fixtures: the MovingHead / MidMovingHead objects, in the order of the patch. The
        caller finalizes (speed limits, master, blackout) and sends them."""
        az = np.nan_to_num(np.array(heads.az, float))
        dip = np.nan_to_num(np.array(heads.dip, float))
        dim = np.clip(np.nan_to_num(np.array(heads.dim, float)), 0, 1)
        az[BOOTH] = np.clip(az[BOOTH], AZ_MIN, AZ_MAX)
        dip[BOOTH] = np.clip(dip[BOOTH], 0, DIP_MAX)
        dip[MID] = np.clip(dip[MID], 0, 90)
        az[MID] = self.az[MID] + (az[MID] - self.az[MID] + 180) % 360 - 180          # the short way round
        az[MID] = np.where(np.abs(az[MID]) > 265, (az[MID] + 180) % 360 - 180, az[MID])
        self.az = az
        want = np.stack([az, dip])
        self.at = want if self.at is None else self.at + np.clip(want - self.at, -SPEED * dt, SPEED * dt)
        danger = np.zeros(HEADS, bool)                     # anywhere on the way that is left
        for u in np.linspace(0, 1, 6) if np.abs(want - self.at)[:, MID].max() > 0.5 else (1.0,):
            a, d = self.at + (want - self.at) * u
            danger |= in_eyes(a, d, 0.12) & (d < DOWN)
        self.dark = np.where(danger, SETTLE_S, np.maximum(0, self.dark - dt))
        dim[MID] = np.where(self.dark > 0, 0, np.where(np.maximum(self.at[1], dip) > 45, np.minimum(dim, DOWN_DIM), dim))[MID]
        self.blank = np.maximum(0, self.blank - dt)
        for i, f in enumerate(fixtures[:HEADS]):
            color = heads.color[i]
            if i >= 8 and color == "magenta":        # not on that wheel
                color = "red"
            if color != self.color[i]:
                self.blank[i] = BLANK_S if self.color[i] is not None else 0
                self.color[i] = color
            f.reset_defaults()
            if i < 8 and heads.floor[i]:
                f.set_pan_raw(np.clip(FORWARD[i] + az[i] / PAN_DEG, cfg.MH_APRON_PAN_LO, cfg.MH_APRON_PAN_HI))
                f.set_tilt_raw(cfg.MH_APRON_TILT)
            else:
                f.set_pan_raw(FORWARD[i] + az[i] / PAN_DEG)
                f.set_tilt_raw(dip[i] / TILT_DEG)
            f.set_dimmer(0 if self.blank[i] > 0 else dim[i])
            f.set_strobe(heads.strobe[i] if strobe else 0)
            f.set_color(color)
            f.set_gobo(heads.gobo[i])
            f.set_prism(bool(heads.prism[i]), float(heads.spin[i]))
