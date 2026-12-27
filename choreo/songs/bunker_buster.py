"""Excision & Subtronics, Bunker Buster VIP: the basement is the bunker.

One lamp on a wire, a radar, and something heavy that walks over our heads. It finds us: a bomb opens above
one point and shakes outward through the ceiling, and every bomb leaves its cracks. The song plays its first
84 bars twice, so the second half is the same places in a bunker that is breaking: cold light falls through
the cracks, the lamp dies, and in the last drop the roof goes, plate by plate, until there is only sky.

Who is who: the KICK is what comes from above (steps, bombs), the SNARE is hard light at the walls (strip ends,
front wall), the GROWL is the emergency red, the LEAD is the radar panel (triangle), the VOICE only the triangle.
The drops run in fours: three bars of bombs, and a fourth where the power fails (it goes on beat 4 of the third).
The LED screen is the bunker's viewing slit: what one sees through it is in bunker_buster_screen.py.
"""
from __future__ import annotations

import math

import numpy as np

from ..colors import WHITE
from ..room import BOOTH, HEAD_XYZ, LEDS, MID, ROW_Z, STRIPS, TRI_ON, TRI_RING, TRI_SIDE, TRI_TIP, TRI_XYZ, X, Z

ABOUT = "We are in the bunker, and something walks overhead. Every bomb leaves cracks in the ceiling, until in the last drop the roof goes."

TUNGSTEN = np.array([1.0, 0.36, 0.05], np.float32)         # the lamp: the only warm, friendly light in here
PHOSPHOR = np.array([0.03, 0.85, 0.16], np.float32)        # radar and exit signs: what still works
RED = np.array([1.0, 0.0, 0.012], np.float32)              # emergency
SODIUM = np.array([1.0, 0.26, 0.0], np.float32)            # dust lit by fire
FROST = np.array([0.05, 0.3, 1.0], np.float32)             # the night outside
COLD = np.array([0.3, 0.68, 1.0], np.float32)              # fluorescent tubes, flashes
BEAT = 60 / 145


# ── light ─────────────────────────────────────────────────────────────────────────────

def ramp(*stops):
    """Heat 0..1.4 to colour, as a table."""
    at, col = [s[0] for s in stops], np.array([s[1] for s in stops], np.float32)
    x = np.linspace(0, 1.4, 512)
    table = np.stack([np.interp(x, at, col[:, i]) for i in range(3)], 1).astype(np.float32)
    return lambda heat: table[(np.clip(heat, 0, 1.4) * (511 / 1.4)).astype(np.int32)]


FIRE = ramp((0, (0, 0, 0)), (0.2, (0.08, 0.004, 0)), (0.45, (0.55, 0.06, 0)), (0.7, (1, 0.2, 0)), (0.95, (1, 0.4, 0.04)), (1.15, (1, 0.62, 0.25)), (1.35, WHITE))
SKY = ramp((0, (0, 0, 0)), (0.3, (0, 0.012, 0.09)), (0.6, (0.0, 0.1, 0.55)), (0.9, (0.1, 0.45, 1)), (1.15, (0.55, 0.85, 1)), (1.35, (1, 0.95, 0.85)))


def rnd(i, j=0.0):
    """Chance that is the same every time, 0..1."""
    x = np.sin(np.asarray(i, float) * 12.9898 + np.asarray(j, float) * 78.233 + 4.1) * 43758.5453
    return x - np.floor(x)


def bump(d, width):
    return np.exp(-np.square(d / width))


def fall(ago, seconds):
    """Gone after so many seconds, and even to the eye on the way."""
    return max(0.0, 1 - ago / seconds) ** 2 if ago >= 0 else 0.0


def rise(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def chop(m):
    """Sixteenths, 9.7 a second: only while strobing is allowed."""
    x = m.beat * 4 + 1e-3
    return int(x), x % 1 < 0.45


def ago(m, bar, beat=1.0):
    return m.pos - m.tune.time(bar, beat)


def inbar(m):
    """(bar, sixteenth in it) as whole numbers."""
    x = m.beat * 4 + 1e-3
    return int(x // 16) + 1, int(x % 16)


# ── the ceiling and the triangle are one plan of the room, seen from below ────────────

EYE = (0.0, 5.0)                                           # above the middle of the crowd: the radar stands here, and here it hits first
SEEDS = np.array([(-1.2, 1.6), (0.1, 1.9), (1.3, 1.5), (-0.6, 3.1), (0.85, 3.0), (-1.45, 4.1), (0.15, 4.35), (1.4, 4.4),
                  (-0.75, 5.5), (0.65, 5.7), (-1.4, 6.9), (0.0, 6.8), (1.35, 6.8), (-0.8, 8.1), (0.7, 8.2)])


class Plan:
    def __init__(self, x, z):
        self.x, self.z = x.astype(np.float32), z.astype(np.float32)
        self.d = np.hypot(x - EYE[0], z - EYE[1])
        self.turn = np.arctan2(x - EYE[0], z - EYE[1]) / (2 * np.pi)                  # 0 toward the back of the room
        # the concrete breaks into plates; cracks are where two of them meet
        wx, wz = x + 0.10 * np.sin(5 * z + 1) + 0.05 * np.sin(13 * x + 2), z + 0.2 * np.sin(4 * x) + 0.12 * np.sin(11 * x)
        d = np.hypot(wx[..., None] - SEEDS[:, 0], wz[..., None] - SEEDS[:, 1])
        near = np.sort(d, -1)
        self.plate, self.edge = d.argmin(-1), (near[..., 1] - near[..., 0]) / 2
        self.far = self.d + 0.35 * np.sin(7 * x + 3 * z)                              # how late a crack gets here
        self.dark = np.zeros(x.shape, np.float32)


CEIL, SIGN = Plan(X, Z), Plan(TRI_XYZ[:, 0], TRI_XYZ[:, 2])
SIGN.turn = np.arctan2(TRI_XYZ[:, 0] + 0.1, TRI_XYZ[:, 2] - 2.42) / (2 * np.pi)      # the radar panel has its own middle
PLATE_XZ = np.array([(CEIL.x[CEIL.plate == p].mean(), CEIL.z[CEIL.plate == p].mean()) for p in range(len(SEEDS))])
PLATE_ORDER = np.argsort(np.hypot(PLATE_XZ[:, 0], PLATE_XZ[:, 1] - EYE[1]))          # from the middle of the crowd outward
WALLS = np.clip((np.abs(X) - 1.22) / 0.1, 0, 1).astype(np.float32)                   # the last 40 cm of every strip
ROW = np.arange(STRIPS)[:, None]
CORNER = np.minimum(TRI_ON, 1 - TRI_ON)                                              # 0 at the corners of the triangle, 0.5 mid side
FROM_BACK = np.abs((TRI_RING - TRI_RING[TRI_SIDE == 0].mean() + 0.5) % 1 - 0.5) * 2      # 0 middle of the booth edge .. 1 at the tip


def surfaces(r):
    if "ceiling" in r.want:
        yield CEIL, r.ceiling
    if "triangle" in r.want:
        yield SIGN, r.triangle


def add(out, heat, color):
    out += np.asarray(heat, np.float32)[..., None] * color


def shock(g, x, z, t, life=0.42, tail=1.0, reach=9.0):
    """A bomb: a wall of light runs outward from one point, slower and slower, and glows behind itself."""
    if t < 0 or t > life * 4:
        return g.dark
    behind = reach * (1 - math.exp(-t * 1.9)) + 0.25 - np.hypot(g.x - x, g.z - z)
    return np.where(behind > 0, np.exp(-behind / tail), np.exp(-np.square(behind / 0.12))) * 1.45 * math.exp(-t / life)


def cracks(g, grown, width=0.05):
    """The broken concrete, as far as it has come (metres from the middle)."""
    return bump(g.edge, width) * np.clip((grown - g.far) * 3, 0, 1)


DAMAGE = ((0, 0), (37.99, 0), (38, 0.9), (42, 1.3), (46, 1.7), (50, 2.1), (62, 2.4), (76, 3.0), (109, 3.3), (113, 4.2), (121.99, 4.6), (122, 6))


def damage(m):
    """How far the cracks have come at this point of the song. They never heal."""
    return float(np.interp(m.bar, *zip(*DAMAGE)))


def specks(rows, xs, light, soft=1):
    """Single points on the strips: dust, sparks, blips."""
    h = np.zeros((STRIPS, LEDS), np.float32)
    at = np.round((X[0, 0] - xs) / (2 * X[0, 0]) * (LEDS - 1)).astype(int)
    ok = (at >= soft) & (at < LEDS - soft)
    rows, at, light = np.asarray(rows)[ok].astype(int), at[ok], np.broadcast_to(light, len(ok))[ok]
    for k in range(-soft, soft + 1):
        np.maximum.at(h, (rows, at + k), light * (1 if k == 0 else 0.35 / abs(k)))
    return h


def dust(m, many=40, life=4.5):
    """Hangs in the air and drifts, always."""
    i = np.arange(many)
    x = m.pos / life + rnd(i, 1)
    k, f = np.floor(x), x % 1
    return specks(rnd(i, k) * STRIPS, (rnd(i, k + 0.5) * 2 - 1) * 1.6 + 0.25 * (f - 0.5) * np.where(i % 2, 1, -1), np.sin(np.pi * f) ** 2 * (0.3 + 0.7 * rnd(i, 7)))


def shower(m, lane, seconds=0.7, each=14, least=0.0, where=None, spread=1.2):
    """Every note shakes some grains loose; they blink out one by one."""
    n, t, v = m.recent(lane, seconds)
    keep = v >= least
    n, t, v = n[keep][:, None], t[keep][:, None], v[keep][:, None]
    if not n.size:
        return CEIL.dark
    j = np.arange(each)[None]
    a, b = rnd(n, j), rnd(n + 0.5, j)
    x, row = ((a * 2 - 1) * 1.62, b * STRIPS) if where is None else (where[0] + (a - 0.5) * 2 * spread, np.clip((where[1] - 1.7) / 0.943 + (b - 0.5) * 2.4 * spread, 0, 7.4))
    life = seconds * (0.35 + 0.65 * rnd(n, j + 40))
    return specks(np.broadcast_to(row, a.shape).ravel(), x.ravel(), (v * np.clip(1 - t / life, 0, 1) ** 2).ravel(), 1)


# ── the lamp ──────────────────────────────────────────────────────────────────────────

BLOWS = ((1, 0.75), (16, 0.35), (17, -0.3), (24, 0.8), (25, -0.4), (32, 0.95), (37, -0.6), (40.75, 1.25), (44.99, -1.2), (48.75, 1.25), (60, -1.0), (64.75, 1.2), (68.99, -1.1),
         (72.75, 1.25), (85, 0.4), (99, 0.3), (101, -0.5), (108, 0.8), (116, 1.0), (121, -0.5), (124.75, 1.5))
LAMP_ROW = 4


def swing(m):
    """The lamp hangs on 70 cm of wire: once left and right in a bar, less and less since the last blow."""
    x = 0.0
    for bar, push in BLOWS:
        t = ago(m, bar)
        if 0 <= t < 20:
            x += push * math.exp(-t / 5.5) * math.sin(2 * math.pi * t / (4 * BEAT))
    return max(-1.45, min(1.45, x))


def lamp(m, power, color=TUNGSTEN, pool=1.0):
    """A bulb and the round pool it throws on the concrete, wherever the wire has swung to."""
    x = swing(m)
    near = bump(X - x, 0.62 * pool) * bump(Z - ROW_Z[LAMP_ROW], 1.3 * pool)
    return (near * 0.8 * power)[..., None] * color + (bump(X - x, 0.07) * (ROW == LAMP_ROW) * power)[..., None] * (0.55 * color + 0.45 * WHITE)


def bad_contact(m, worse=0.1, seed=0):
    """A bulb with a loose wire: dips for a sixteenth now and then."""
    i = int(m.pos * 11)
    return (0.12 if rnd(i, seed) < worse else 0.85 + 0.15 * rnd(i, seed + 1)) * (0.9 + 0.1 * math.sin(m.pos * 7))


# ── the radar ─────────────────────────────────────────────────────────────────────────

ROUND = 8                                                                            # beats for one turn


def heading(beat):
    return (beat / ROUND) % 1


def radar(g, m, gain=1.0, fade=5.0):
    """A line that turns over the room, and its afterglow."""
    late = (heading(m.beat) - g.turn) % 1
    line = np.where(late < (0.022 if g is SIGN else 0.014), 0.95, 0)
    return gain * (line + 0.7 * np.exp(-late * fade * 1.5) * (0.55 + 0.45 * (np.abs(g.d % 1.1 - 0.55) < 0.09)))


def blips(m, seconds=3.0):
    """Bass notes of the intro are echoes: each lies on the line where the radar stood at that moment."""
    n, t, v = m.recent("wub", seconds)
    if not len(n):
        return CEIL.dark
    a = heading(m.beat - t / BEAT) * 2 * np.pi
    reach = np.minimum(1.5 / np.maximum(np.abs(np.sin(a)), 1e-3), 3.2 / np.maximum(np.abs(np.cos(a)), 1e-3))
    far = reach * (0.35 + 0.65 * rnd(n, 3))
    return specks(np.round((EYE[1] + far * np.cos(a) - 1.7) / 0.943).clip(0, 7), far * np.sin(a), v * np.clip(1 - t / seconds, 0, 1) ** 1.6, 4)


def panel(m, seconds=0.5, steps=12, width=0.03, least=0.0):
    """The lead on the triangle: every note is the next tick round the dial."""
    h = SIGN.dark.copy()
    for n, t, v in zip(*m.recent("lead", seconds)):
        if v >= least:
            h = np.maximum(h, (np.abs((TRI_RING - n * (5 / steps) + 0.5) % 1 - 0.5) < width) * (0.35 + 0.65 * v) * fall(t, seconds))
    return h


# ── what walks up there ───────────────────────────────────────────────────────────────

def foot(g, x, z, t, life=0.55, size=1.0, halo=0.5):
    """Weight comes down: a sole of light in the concrete, the push runs out of it, and all round it the ceiling groans dark red."""
    d = np.square((g.x - x) / (0.34 * size)) + np.square((g.z - z) / (0.62 * size))
    out = np.hypot(g.x - x, g.z - z) - 0.4 - 4.5 * t
    sole = np.clip(1.6 - d, 0, 1) * 1.05 * math.exp(-t / life * 1.4) + 0.6 * bump(out, 0.2) * math.exp(-t / 0.18)
    return np.maximum(sole, halo * np.exp(-d / (9 if size < 1.5 else 5)) * math.exp(-t / life)) * (0.55 if g is SIGN else 1)


def walk(g, m, way, seconds=0.6, least=0.0, size=1.0, sides=0.62):
    """Steps on every kick. way(beats into its bar, bar) says how deep in the room it is, and where across."""
    heat = g.dark
    for n, t, v in zip(*m.recent("kick", seconds)):
        if v < least:
            continue
        b = m.beat - t / BEAT + 1e-3
        x, z = way(b % 4, int(b // 4) + 1)
        heat = np.maximum(heat, foot(g, x + (sides if n % 2 else -sides), z, t, size=size) * (0.45 + 0.55 * v))
    return heat


# ── the growl, which the measured bass lane lost in the drops: from the raw mix, in sixteenths ──

GROWL = {38: "x.....x.x...x...x...x...x.x.....x.......x...xxxxx...x.x.x...x.x.x...x...x...x...x...x..xx.......xx......x.x.x...x...x...x...x.x."
             "x......xx.......xx....x.x....xx.x.....x.x...xxx.x...x.x.x.x.x...x...x...x.....x.x...x...x.....x.x.......x.xxxxxx",
         62: "x....x..x.......x...xxx.xx......xxx.x.x.x..xx.xxx...x.x..x.xxx.xx.......x....x..x....xxxx.x.x...x..x....x.......x...x.x.x.....x."
             "x.......x.......x......xx....xx.x......x....x..xx....x.xx......xx.......x.......x.....x.x...x.x.x...x...x.xxxx.x",
         122: "x.......x.......x.....x.x.......x...x...xx..xxxxx...x.x..x..x.x.x.x.x...x..x....x...xx..xx.....xx.......x.......x...x.x.x...x.xx"
              "x...x.x.x.......xx......x.....x.xx......x...xx..x...xx..x.......x.......x.......xx..x.x.x.x.....x.......x.xxxxxx",
         146: "x.......x.......x...xxx.x...x...x...x...x.x.x...x...x.x.x..xxx..x...x...x....x..x...xxxx........x.x.x...x.x.x.x.x...x...x.....x."
              "x.....x.x..x..x.xx...xx.x....xxxx......xx...x.x.x....x..x.x...x.x....x..x...x...x....x..x...x...x.......x.xxxx.x"}
GROWL_AT = np.array([((bar - 1) * 16 + i) * BEAT / 4 for bar, s in GROWL.items() for i, c in enumerate(s) if c == "x"])


def growl(m):
    """(how many so far, seconds since the last)"""
    i = int(np.searchsorted(GROWL_AT, m.pos + 1e-3))
    return i, m.pos - GROWL_AT[i - 1] if i else 1e3


def glow_bed(m, level=0.09):
    """While the bass runs, the room is never quite dark: it is red. That is what goes missing when the power is cut."""
    return level * (1 + 0.9 * math.exp(-growl(m)[1] / 0.25))


def night_bed(g, m, level=0.13):
    """The same in the second half: what comes in through the broken ceiling between two bombs is blue."""
    return (level * (0.75 + 0.5 * math.exp(-growl(m)[1] / 0.25)) * (0.7 + 0.6 * bump(g.edge, 0.3)))[..., None] * FROST


def red_bed(g, m, gain=1.0, hold=0.2, rows=2):
    """The growl under everything: a red block that throws itself somewhere else with each note."""
    i, t = growl(m)
    deep = (i * 3) % 4 * 2
    side = (-1, 1, 0)[i % 3]
    if g is CEIL:
        on = (ROW >= deep) & (ROW < deep + rows) & (np.abs(X - side * 0.85) < 0.8)
    else:
        on = TRI_SIDE == i % 3
    return np.maximum(on * gain * math.exp(-t / hold), glow_bed(m))


# ── heads: they stand still where they are lit, and move in the dark ──────────────────

def spread(xs, y=2.1, z=9.0):
    return [(x, y, z) for x in xs]


WALK = spread(np.linspace(2.6, -3.0, 8))                                            # eight spots along the back wall
PAIRS = spread([2.3, 2.1, 0.5, 0.3, -0.7, -0.9, -2.5, -2.7])
ONE = spread([-0.2] * 8)                                                            # all of them on one spot
FLANKS = [(-3.4, 2.1, z) for z in (5.2, 6.2, 7.2, 8.2)] + [(2.95, 2.1, z) for z in (8.2, 7.2, 6.2, 5.2)]
STAIRS = [(x, 2.55 - 0.1 * i, 9.0) for i, x in enumerate(np.linspace(2.6, -3.0, 8))]
FRONT = [(2.7, 1.8, 0.0), (0.9, 2.37, -0.3), (-1.0, 2.37, -0.3), (-3.1, 1.8, -0.3)]
FRONT_TWO = [(1.0, 2.37, -0.3), (0.8, 2.37, -0.3), (-0.9, 2.37, -0.3), (-1.1, 2.37, -0.3)]
FLOOR = [(HEAD_XYZ[8 + i, 0] * 1.5, 0.0, 5.78 + dz) for i, dz in enumerate((-0.7, 0.6, -0.6, 0.7))]


def heads(r, booth=0.0, mid=0.0, at=WALK, front=FRONT, paint="red", wash="white", **extra):
    if "movers" not in r.want:
        return
    h = r.heads
    h.aim(BOOTH, at)
    h.aim(MID, front)
    h.dim[BOOTH], h.dim[MID] = booth, mid
    h.paint(BOOTH, paint)
    h.paint(MID, wash)
    for k, v in extra.items():
        if k in ("gobo", "prism", "spin"):
            for i in range(8):
                getattr(h, k)[i] = v
        else:
            for i in range(8, 12):
                getattr(h, k[4:])[i] = v


def turning(r, turn, color, dim, pairs=False):
    """A light that turns along the walls: the booth heads do the back half, the middle heads take over for the front.
    turn 0 looks to the back. On its way home, each is dark."""
    if "movers" not in r.want:
        return
    h = r.heads
    for k in range(2):
        a = (turn + (0.5 * k if pairs else 0) + 0.5) % 1 * 360 - 180
        back, front = (slice(4 * k, 4 * k + 4), slice(8 + 2 * k, 10 + 2 * k)) if pairs else (slice(3 + k, 4 + k), slice(9 + k, 10 + k))
        fan = np.linspace(-1, 1, 4) * 6 if pairs else 0
        lit = abs(a) < 68
        home = 68 - 136 * ((a - 68) % 360) / 224                                    # from one end back to the other
        h.az[back] = -(a if lit else home) + fan
        h.dip[back], h.dim[back] = 5.0, dim * lit * (1 if pairs or k == 0 else 0)
        b = (360 - a) % 360 - 180                                                    # the same direction as the middle heads see it
        seen = abs(b) < 96
        h.az[front] = b if seen else -96 + 192 * ((-96 - b) % 360) / 168
        h.dip[front], h.dim[front] = 2.0, dim * seen * (1 if pairs or k == 0 else 0)
    h.paint(slice(0, 12), color)


def spot_walk(m, lane, seconds=0.4, order=(0, 1, 2, 3, 4, 5, 6, 7), least=0.0):
    """One head for each note, one after the other."""
    d = np.zeros(len(order))
    for n, t, v in zip(*m.recent(lane, seconds)):
        if v >= least:
            i = order[n % len(order)]
            d[i] = max(d[i], fall(t, seconds) * (0.4 + 0.6 * v))
    return d


# ══ FIRST HALF: under attack ══════════════════════════════════════════════════════════

def far_off(q, m, r):
    """Bars 1-2. The song starts at full level on its first sample: something fell, far away. The lamp swings, dust comes down."""
    t = m.pos
    for g, out in surfaces(r):
        out += FIRE(shock(g, 0, 11.5, t * 0.8, 0.5, 1.6, 12) * 0.7 + 0.95 * math.exp(-t / 0.22))
    if "ceiling" in r.want:
        r.ceiling += lamp(m, 0.2 + 0.8 * rise((t - 0.35) / 0.1) * bad_contact(m, 0.3))
        add(r.ceiling, dust(m, 90, 2.2) * math.exp(-t / 1.6), SODIUM * 0.8)
    heads(r, at=ONE, paint="green", wash="green")


def radar_on(q, m, r):
    """Bars 3-8. The hats start, and with them the machine: a green line turns once in two bars, the bass notes are its echoes,
    the lead ticks round the panel. A single spot goes round the walls where the line points."""
    up = rise(q.beat / 6)
    for g, out in surfaces(r):
        add(out, radar(g, m, 0.85 * up), PHOSPHOR)
    if "ceiling" in r.want:
        add(r.ceiling, blips(m) * 0.9, PHOSPHOR + 0.1)
        r.ceiling += lamp(m, 0.62 * bad_contact(m, 0.06))
    if "triangle" in r.want:
        add(r.triangle, panel(m) * 0.55, PHOSPHOR)
    turning(r, heading(m.beat), "green", 0.55 * up * (q.bar >= 2))


def contact(q, m, r):
    """Bars 9-14. Air comes into the mix, dust into the light. And the radar has found something: at every turn it is closer,
    and it isn't green."""
    radar_on(type(q)(q.bar + 8, q.beat + 32, 99, 1), m, r)
    if "ceiling" not in r.want:
        return
    add(r.ceiling, dust(m, 46) * 0.3 * rise(q.beat / 8), TUNGSTEN)
    k = int(q.bar / 2 + 0.44)                                                        # it lies ahead at the back: the line gets there on the bar
    z, x = 8.3 - k * 1.05, (0.9, -0.7, 0.4, 0.0)[k % 4]
    seen = ((q.bar + 0.88) % 2) * 4 * BEAT
    big = np.clip(1.5 - np.square((X - x) / (0.3 + 0.09 * k)) - np.square((Z - z) / 0.5), 0, 1)
    r.ceiling *= (1 - 0.8 * big * fall(seen, 3.0))[..., None]
    r.ceiling += FIRE(big * 0.88 * fall(seen, 2.6) ** 0.6)


def overhead(q, m, r):
    """Bars 15-16. It is here. Four steps, one on each beat, from the back to right above us; then it runs, in eighths, with a snare
    on each: the wall lights stutter, the lamp fails, and for the last breath of the bar everything is off."""
    b, i = inbar(m)
    if b == 16 and i >= 14:
        return heads(r, at=WALK, paint="orange", wash="white")
    way = lambda beat, bar: (0.0, 8.3 - 1.0 * beat) if bar == 15 else (0.35 * math.sin(beat * 2.4), 5.2 - 0.95 * beat)  # noqa: E731
    fear = 1 - 0.75 * rise((q.bar - 1) / 0.2)
    for g, out in surfaces(r):
        out += FIRE(walk(g, m, way, 0.5))
        add(out, radar(g, m, 0.5 * fear), PHOSPHOR)
    if "ceiling" in r.want:
        r.ceiling += lamp(m, 0.7 * bad_contact(m, 0.1 + 0.4 * (q.bar > 1), 5))
        add(r.ceiling, shower(m, "kick", 0.7, 10), SODIUM)
        if b == 16:                                                                 # one wall light for each snare, never all of them
            for n, t, v in zip(*m.recent("snare", 0.3)):
                add(r.ceiling, WALLS * (ROW == (n * 3) % 8) * v * fall(t, 0.3), COLD)
    if "triangle" in r.want:
        add(r.triangle, panel(m, width=0.05), PHOSPHOR if b == 15 else RED)
    heads(r, booth=spot_walk(m, "kick", 0.35) * (b == 16), at=WALK, paint="orange", wash="white")


# ── groove A: it walks in the odd bars, and stands and listens in the even ones, as the bass does ──

WAYS = {17: lambda b: (0.0, 8.4 - 1.75 * b), 19: lambda b: (0.2 * b - 0.3, 1.8 + 1.75 * b), 21: lambda b: (0.75 * math.sin(b * 1.7), 5.0 + 2.6 * math.cos(b * 1.7)),
        23: lambda b: (0.1, 5.0)}


def way_a(beat, bar):
    return WAYS.get(bar if bar in WAYS else bar + (1 if bar < 17 else -1), WAYS[23])(beat)


def it_walks(q, m, r):
    """Bars 17-23. Odd bars: every kick is a step, across the whole ceiling, and a spot walks the back wall with it. Even bars: it stands
    still. So do we: the radar turns twice as fast, the lamp holds its breath. In bar 23 it takes one single step, right above us."""
    b, i = inbar(m)
    quiet = b % 2 == 0
    calm = rise((q.bar % 2 - 1) * 6) * (1 - rise((q.bar % 2 - 1.9) * 10)) if quiet else 0.0
    for g, out in surfaces(r):
        out += FIRE(walk(g, m, way_a, 0.75 if b < 23 else 1.6, size=1.0 if b < 23 else 1.7))
        if quiet:
            late = (heading(m.beat * 2) - g.turn) % 1
            add(out, (0.75 * (late < 0.02) + 0.3 * np.exp(-late * 7)) * calm, PHOSPHOR)
    if "ceiling" in r.want:
        add(r.ceiling, shower(m, "kick", 0.9, 9), SODIUM * 0.9)
        r.ceiling += lamp(m, (0.2 + 0.45 * calm) * bad_contact(m, 0.08, 9))
    if "triangle" in r.want:                                                         # 3 3 3 3 2 2: the corners of the sign, one after the other
        for n, t, v in zip(*m.recent("lead", 0.5)):
            add(r.triangle, (CORNER < 0.13) * (np.roll([0, 1, 2], n)[(TRI_SIDE + (TRI_ON > 0.5)) % 3] == 0) * fall(t, 0.5) * v * (0.9 if not quiet else 0.5), PHOSPHOR if quiet else SODIUM)
    if quiet:
        turning(r, heading(m.beat * 2), "orange", 0.0)
    heads(r, booth=spot_walk(m, "kick", 0.4) * (not quiet), at=WALK, paint="orange", wash="white")


SHOUT = (0.0, 0.33, 0.62, 0.86, 1.0)                                                 # how much of the sign each syllable opens


def shout(q, m, r, broken=False):
    """Bar 24 (and 108): the bass is gone for exactly this bar and a voice shouts into the hole. One blow, then nothing in the room but
    the sign over the booth: it opens with each syllable, holds the long one, and is full for the last."""
    t = ago(m, int(m.bar + 1e-3))
    blow = 1.3 * math.exp(-t / 0.09)
    n, since, v = m.last("vocal")
    say = int(np.sum(m.recent("vocal", t)[2] > 0)) if t > 0 else 0
    if "ceiling" in r.want:
        r.ceiling += FIRE(CEIL.dark + blow) if blow > 0.02 else 0
        r.ceiling += lamp(m, 0.16, RED if broken else TUNGSTEN)
        if broken and say:                                                           # the second time the ceiling answers
            add(r.ceiling, cracks(CEIL, damage(m), 0.09) * fall(since, 0.45), FROST + 0.1 * COLD)
    if "triangle" in r.want:
        r.triangle += FIRE(SIGN.dark + blow) if blow > 0.02 else 0
        if say:
            wide = SHOUT[min(say, 4)]
            mouth = FROM_BACK > 1 - wide if say < 5 else FROM_BACK >= 0
            mouth = mouth & (rnd(np.arange(len(TRI_RING)) // 40, int(m.pos * 14)) > 0.35) if broken else mouth
            live = 0.84 + 0.16 * math.exp(-since / 0.12) - 0.06 * (int(m.pos * 24) % 2) * (say == 4)
            add(r.triangle, mouth * live, RED * 0.95 + 0.05 if broken else COLD)
    lit = np.isin(np.arange(4), ((1,), (2,), (1, 2), (0, 3), (0, 1, 2, 3))[max(0, min(say, 5) - 1)]) * fall(since, 0.7) if say else 0
    heads(r, booth=np.full(8, fall(t, 0.3)), mid=lit, at=WALK, paint="orange", wash="red" if broken else "white")


def march(q, m, r):
    """Bars 25-28. Now it is sure of itself: one heavy step on each beat, up the room and down again. The snare on three is the light on
    the walls: the whole length of the room, both sides. The lead runs round the sign."""
    b, i = inbar(m)
    way = lambda beat, bar: (0.0, (2.0 + 0.95 * (round(beat) + 4 * ((bar - 25) % 2)))) if (bar - 25) % 4 < 2 else (0.0, 8.6 - 0.95 * (round(beat) + 4 * ((bar - 25) % 2)))  # noqa: E731
    for g, out in surfaces(r):
        out += FIRE(walk(g, m, way, 0.9, 0.3, 1.35, 0.7) * 1.25 + 0.12)
    snare = m.hit("snare", 0.13, 0.85) if i >= 8 else 0
    small = m.hit("snare", 0.06)
    if "ceiling" in r.want:
        add(r.ceiling, WALLS * np.maximum(snare, 0.45 * small * (ROW == (b * 3 + i) % 8)), COLD)
        add(r.ceiling, shower(m, "kick", 0.7, 12), SODIUM * 0.9)
        n, t, v = m.last("wub")
        add(r.ceiling, (np.abs(X) < 0.1) * (np.abs(ROW - (n * 3) % 8) < 1) * 0.6 * fall(t, 0.35), RED)
        r.ceiling += lamp(m, 0.18 * bad_contact(m, 0.3))
    if "triangle" in r.want:
        add(r.triangle, panel(m, 0.3, 12, 0.05), SODIUM)
        add(r.triangle, (CORNER > 0.3) * snare, COLD)
    heads(r, booth=spot_walk(m, "kick", 0.5, (0, 7, 1, 6, 2, 5, 3, 4)), mid=snare, at=WALK if b < 27 else PAIRS, paint="orange", wash="white")


def it_runs(q, m, r):
    """Bars 29-31. Kick and snare on every eighth: there are two of them now, running from both ends. They pass above us, turn, and in the
    roll of bar 31 they close in on the one point above the crowd, sixteenth by sixteenth."""
    b, i = inbar(m)
    x = q.beat - 8
    close = rise(x / 3)
    for g, out in surfaces(r):
        heat = g.dark
        for n, t, v in zip(*m.recent("kick", 0.9)):
            at = m.beat - t / BEAT
            f = (at - 112) / 8 % 2
            deep = 1.8 + 6.4 * (f if f < 1 else 2 - f)
            if b == 31:
                c = rise((at - 120) / 3)
                deep = 8.2 + (5.0 - 8.2) * c
            side = 0.7 * (1 if n % 2 else -1) * (1 - 0.7 * close)
            heat = np.maximum(heat, foot(g, side, deep, t, 1.1, 1.0, 0.34) * (0.5 + 0.5 * v))
            heat = np.maximum(heat, foot(g, -side, 10.0 - deep, t, 1.1, 1.0, 0.34) * (0.5 + 0.5 * v))
        out += FIRE(heat)
    if "ceiling" in r.want:
        for n, t, v in zip(*m.recent("snare", 0.4)):
            add(r.ceiling, WALLS * (ROW // 2 == (n * 3) % 4) * fall(t, 0.4) * v * 0.6, COLD)
        add(r.ceiling, shower(m, "kick", 0.6, 12), SODIUM)
    if "triangle" in r.want:
        add(r.triangle, panel(m, 0.5, 12, 0.03) * 0.6, RED)
    heads(r, booth=spot_walk(m, "kick", 0.5, (0, 7, 1, 6, 2, 5, 3, 4)) * 0.8, mid=spot_walk(m, "snare", 0.5, (0, 3, 1, 2)) * 0.7, at=PAIRS, paint="orange", wash="white")


def void(q, m, r):
    """Bar 32. One last step, and it stands still, right above. Only the bulb, swinging, and three words from the sign.
    Then the bulb goes, too."""
    t = q.beat * BEAT
    for g, out in surfaces(r):
        out += FIRE(foot(g, 0, 5.0, t, 0.5, 2.2) * 1.15)
    if "ceiling" in r.want:
        r.ceiling += lamp(m, 0.75 * rise((t - 0.25) / 0.2) * (1 - rise((q.beat - 3.05) / 0.12)) * bad_contact(m, 0.12, 3), pool=0.8)
        add(r.ceiling, dust(m, 60, 3) * 0.35 * (q.beat < 3), TUNGSTEN)
    if "triangle" in r.want:
        n, since, v = m.last("vocal")
        if since < t + 0.01:
            add(r.triangle, (CORNER < 0.1 + 0.1 * (n % 3)) * fall(since, 0.5) * 0.7, COLD)
    heads(r, at=WALK, paint="orange", wash="red")


# ── build: nothing rises in this song, it takes away ──

def ceiling_comes_down(q, m, r):
    """Bars 33-36. The filter goes down step by step, and the ceiling with it: each bar the light between the walls is narrower, and more
    red. It pushes on every beat. The lead burns down the edges of the sign like two fuses. Cut off by the song itself, 99 ms early."""
    b = min(3, int(q.bar))
    w = (1.62, 1.12, 0.66, 0.26)[b] * (1 - 0.12 * (q.beat % 1))
    push = m.hit("snare", 0.2)
    lead = m.hit("lead", 0.1)
    if "ceiling" in r.want:
        heat = (np.abs(X) < w) * (0.24 + (0.86, 0.72, 0.68, 0.78)[b] * push * (1 - 0.5 * np.abs(X) / w))
        edge = bump(np.abs(X) - w, 0.045) * (0.65 + 0.5 * push)
        r.ceiling += FIRE(np.maximum(heat, edge) * np.where((ROW + int(q.beat)) % 2 == 0, 1.0, 0.55 if b < 2 else 0.8))
    if "triangle" in r.want:
        left = 1 - min(1.0, q.beat / 13.7)
        r.triangle += FIRE(np.where(FROM_BACK < left, 0.36 + 0.2 * push, 0) + bump(FROM_BACK - left, 0.03) * (0.7 + 0.6 * lead))
        n, since, _ = m.last("vocal")
        add(r.triangle, (FROM_BACK > 0.86) * fall(since, 0.4) * (q.beat < 3 or q.beat > 13), COLD)
    order = np.abs(np.arange(8) - 3.5)
    heads(r, booth=(order < (4, 3, 2, 1)[b]) * push ** 0.7 * 0.9, at=WALK, paint="orange", wash="red")


def cut(q, m, r):
    """Bar 36, beat 3 less 99 ms (and bar 120): the power is cut. Two words in the dark."""
    n, since, _ = m.last("vocal")
    if "triangle" in r.want and since < q.beat * BEAT + 0.05:
        add(r.triangle, (np.abs(CORNER - 0.5) < 0.06) * fall(since, 0.6) * 0.8, COLD)
    heads(r, at=ONE, paint="orange", wash="white")


def target(q, m, r):
    """Bar 37. The last stutter, and then it aims. With each of the lead's three notes a ring closes on one point above the crowd,
    faster each time; the third is still closing when the music stops, and arrives with the bomb."""
    aim(m, r, m.tune.time(38), [(EYE[0], EYE[1])], RED)
    t = q.beat * BEAT
    for g, out in surfaces(r):
        out += FIRE(g.dark + 1.0 * math.exp(-t / 0.07) * (t < 0.4)) if t < 0.4 else 0
    heads(r, at=ONE, paint="orange", wash="white")


def aim(m, r, when, points, color):
    """Rings that close on a point and land there at `when`: started by the three notes of the lead."""
    left = (when - m.pos) / BEAT
    for g, out in surfaces(r):
        for k, start in enumerate((2.876, 1.876, 1)):
            if not 0 <= left <= start:
                continue
            x, z = points[k % len(points)]
            d = np.hypot(g.x - x, (g.z - z) * 0.8)
            f = 1 - left / start if k == 2 else min(1.0, (start - left) / 1.1)
            size = 3.6 * (1 - f) ** 1.3 + 0.08
            glow = 0.5 + 0.5 * f if k == 2 else (1 - f) ** 0.4 * 0.8
            add(out, (np.abs(d - size) < 0.1 + 0.2 * (1 - f)) * glow + (d < size) * 0.05 * f, color)
            add(out, bump(g.x - x, 0.05) * (np.abs(g.z - z) < 0.48) * (0.3 + 0.25 * k), color + 0.12)


# ── drop 1: the bomb ──

HIT_AT = {38: ((0, 5.0), (0, 5.0)), 39: ((0.5, 2.6), (-0.6, 7.2)), 40: ((-1.0, 4.0), (0.9, 6.2)), 42: ((0, 8.2), (0, 1.8)), 43: ((-1.5, 5.0), (1.5, 5.0)), 44: ((0.8, 7.4), (-0.4, 3.4))}


def fire_bed(m, r, points, life=0.4, tail=0.9, power=1.0):
    """The bombs of the last bar: points(bar, half) says where each fell."""
    for g, out in surfaces(r):
        heat = g.dark
        for n, t, v in zip(*m.recent("kick", 1.2)):
            b = m.beat - t / BEAT + 1e-3
            if v > 0.5 and b % 2 < 0.1 and t < life * 3.2:                              # on one and three, not the small ones between
                for x, z in points(int(b // 4) + 1, int(b % 4 >= 2)):
                    heat = np.maximum(heat, shock(g, x, z, t, life, tail) * power)
                heat = np.maximum(heat, 0.85 * power * math.exp(-t / 0.11))          # you see the flash before the wave gets to you
        out += FIRE(heat)


def slam(m, r, t, seconds=0.075):
    """The very first moment: everything, white."""
    if 0 <= t < seconds:
        for _, out in surfaces(r):
            out += WHITE


def half(m):
    """(half bars so far, seconds since the last): the big kicks of the drops, one and three, without the little ones between."""
    return int(m.beat / 2 + 1e-3), (m.beat + 1e-3) % 2 * BEAT


def snare_walls(m, r, color=COLD, level=1.0, decay=0.09, least=0.5):
    """The back beat. On one and three it hides behind the kick, so there it is only a shimmer."""
    n, t, v = m.last("snare", least)
    hit = v * math.exp(-t / decay) * level * (1.0 if 0.9 < (m.beat - t / BEAT) % 2 < 1.15 else 0.25)
    if "ceiling" in r.want and hit > 0.02:
        add(r.ceiling, WALLS * hit, color)
    return hit


def first_bomb(q, m, r):
    """Bar 38. White, then the wall of fire runs from the point it aimed at, out to the ends of the room. Half a bar of only embers and
    the cracks it left. The second one comes with flashes from all sides."""
    t = q.beat * BEAT
    r.strobe = True
    fire_bed(m, r, lambda b, h: [EYE], 0.85 if q.beat < 2 else 0.5, 1.8)
    slam(m, r, t)
    for g, out in surfaces(r):
        out += FIRE(cracks(g, damage(m), 0.09) * 1.0 * math.exp(-t / 1.1))
    i, on = chop(m)
    if q.beat >= 2.5 and on and "ceiling" in r.want:
        r.ceiling += COLD * ((ROW // 2 == (i * 3) % 4) * 0.95)[..., None]
    heads(r, booth=fall(t, 0.9) if q.beat < 2 else fall(t - 2 * BEAT, 0.7), mid=(q.beat >= 2.5) * on * (np.arange(4) == i % 4), at=ONE, paint="orange", gobo="break")


def bombs(q, m, r):
    """Bars 39-40 and 42-44. Two bombs a bar, on one and three, never in the same place; the growl throws red blocks in between, the snare
    lights the walls. The second time they fall in from the ends and the sides."""
    b, _ = inbar(m)
    fire_bed(m, r, lambda bar, h: [HIT_AT.get(bar, HIT_AT[38])[h]], 0.42, 1.2)
    for g, out in surfaces(r):
        add(out, red_bed(g, m, 0.8 if g is CEIL else 0.7), RED)
        out += FIRE(cracks(g, damage(m)) * 0.42)
    hit = snare_walls(m, r)
    n, t, v = m.last("kick", 0.65)
    side = (np.arange(8) < 4) == (n % 2 == 0)
    heads(r, booth=side * fall(t, 0.55), mid=hit * (np.array([1, 0, 0, 1]) if m.beat % 2 < 1 else np.array([0, 1, 1, 0])), at=FLANKS if b >= 42 else ONE, paint="orange", gobo="break")


def power_cut(q, m, r):
    """The fourth bar, from beat 4 of the third: the bass is gated, so the power is gone. Only the emergency bulb, thrown about by the blast,
    embers in the cracks, and sparks where the snare hits. Every time it returns something else is left."""
    t = q.beat * BEAT
    b, i = inbar(m)
    if "ceiling" in r.want:
        r.ceiling += lamp(m, 0.95 * rise((t - 0.12) / 0.08) * bad_contact(m, 0.18), RED, 1.25)
        r.ceiling += FIRE(cracks(CEIL, damage(m)) * (0.55 * math.exp(-t / 0.9) + 0.18))
        add(r.ceiling, shower(m, "snare", 0.45, 12, 0.0, (swing(m), 5.4), 0.8) * (q.beat > 0.2), COLD)
        if q.beat > 1:
            r.ceiling += FIRE(shock(CEIL, *EYE, t - BEAT, 0.3, 0.6) * 0.75)            # the lonely kick on one
    if "triangle" in r.want:
        n, since, _ = m.last("vocal")
        add(r.triangle, (CORNER < 0.08) * fall(since, 0.5) * 0.8, COLD)
        add(r.triangle, panel(m, 0.25, 9, 0.03) * 0.6, RED)
    heads(r, at=FLANKS, paint="orange", gobo="break")


def slow_shock(q, m, r):
    """Bar 45: the bass only thins out, so time does. One ring of deep red walks from the crowd to both ends of the room, a row a beat;
    the kicks only shake it."""
    x = q.beat + 0.25 * m.hit("kick", 0.1)
    for g, out in surfaces(r):
        d = g.d - 0.3 - 0.95 * x
        heat = np.where(d > 0, bump(d, 0.1), np.exp(d / 0.55)) * (0.72 + 0.25 * m.hit("kick", 0.12))
        out += FIRE(np.maximum(heat, cracks(g, damage(m)) * 0.5))
    hit = snare_walls(m, r, COLD, 0.9)
    if "triangle" in r.want:
        add(r.triangle, panel(m, 0.3, 9, 0.04) * 0.8, COLD)
    heads(r, mid=hit * np.array([1, 0, 0, 1]), at=STAIRS, paint="red")


def quake(q, m, r):
    """Bars 46-48. No more single points: the whole ceiling is a wall of planks, and the growl jolts it sideways. On the kick the light
    breaks through all the gaps at once. Each bar the planks are thinner."""
    b, i = inbar(m)
    g, t = growl(m)
    size = (0.66, 0.44, 0.3)[min(2, int(q.bar))]
    jolt = (g * 0.381 + 0.07 * math.exp(-t / 0.05) * math.sin(t * 90)) * size
    kick = m.hit("kick", 0.16, 0.65)
    if "ceiling" in r.want:
        lean = (Z - 5) * (0.0, 0.12, -0.2)[min(2, int(q.bar))]
        f = ((X + lean + np.where(ROW % 2, jolt, -jolt)) / size) % 1
        plank = f < 0.42
        near = 0.35 + 0.65 * bump(Z - (2.0, 8.0, 5.0, 3.0)[g % 4], 2.0)
        add(r.ceiling, glow_bed(m) + plank * near * (0.5 + 0.3 * math.exp(-t / 0.2)), RED)
        r.ceiling += FIRE(np.maximum((np.abs(f - 0.71) < 0.15) * 1.3 * kick, 0.75 * kick ** 1.5))
    hit = snare_walls(m, r)
    if "triangle" in r.want:
        add(r.triangle, ((TRI_RING * 9 + g * 0.5) % 1 < 0.5) * (0.5 + 0.15 * math.exp(-t / 0.16)), RED)
        r.triangle += FIRE((CORNER > 0.4) * 1.2 * kick)
    n, a = half(m)
    heads(r, booth=((np.arange(8) + n * 3) % 4 == 0) * fall(a, 0.6), mid=hit, at=STAIRS, paint="red")


def lamp_back(q, m, r):
    """Bars 48.75-49: the power fails again, but this time the radar starts by itself: one turn, green, over the whole dark room.
    It is still there. And it is everywhere."""
    t = q.beat * BEAT
    turn = min(1.0, max(0.0, (q.beat - 1) / 3.9))
    for g, out in surfaces(r):
        late = turn - (g.turn + 0.5) % 1
        add(out, np.where(late > 0, 0.95 * (late < 0.03) + 0.42 * np.exp(-late * 3), 0) * (q.beat > 1), PHOSPHOR)
        out += FIRE(cracks(g, damage(m)) * 0.6 * math.exp(-t / 0.8))
    if "ceiling" in r.want:
        for p, (x, z) in enumerate(PLATE_XZ):                                        # echoes on every side
            late = turn - (math.atan2(x, z - EYE[1]) / (2 * math.pi) + 0.5) % 1
            if 0 < late < 0.5 and q.beat > 1:
                r.ceiling += FIRE(bump(X - x, 0.13) * (np.abs(Z - z) < 0.5) * 1.0 * fall(late, 0.5))
        r.ceiling += lamp(m, 0.3 * bad_contact(m, 0.4, 8), RED)
    snare_walls(m, r, COLD, 0.6 * (q.beat > 0.2), 0.07, 0.9)
    heads(r, at=FLANKS, paint="orange", gobo="break")


def carpet(q, m, r):
    """Bars 50-52: they come in a row, one row of the ceiling after the other, from the booth over our heads to the back, and back again;
    kick and growl carry it. Bar 52 is the fill: the snare tears the whole ceiling to pieces."""
    b, i = inbar(m)
    if b == 52 and i >= 9:
        r.strobe = True
    for g, out in surfaces(r):
        heat = g.dark
        for k in range(16):                                                          # one bomb each eighth, the last ones still glow
            t = ((m.beat * 2) % 1 + k) * BEAT / 2
            n = math.floor(m.beat * 2) - k
            if n < 49 * 8 or t > 1.1:
                break
            lane = n % 16
            z = ROW_Z[lane % 8 if lane < 8 else 15 - lane]
            x = (rnd(n) - 0.5) * 2.2
            w = 0.45 + 2.4 * t
            heat = np.maximum(heat, (np.abs(g.z - z) < 0.5) * np.clip((w - np.abs(g.x - x)) / 0.1, 0, 1) * 1.35 * math.exp(-t / 0.22) * (1 if n % 4 == 0 else 0.75))
        out += FIRE(heat)
        out += FIRE(cracks(g, damage(m)) * 0.5)
        add(out, glow_bed(m), RED)
    hit = snare_walls(m, r, COLD, 1.0 if b < 52 else 0.6)
    s, on = chop(m)
    if r.strobe and on:
        for g, out in surfaces(r):
            out += WHITE * (((g.plate * 7 + s) % 3 == 0) * 0.95)[..., None]
    n, t, v = m.last("kick", 0.65)
    heads(r, booth=(np.arange(8) // 2 == [0, 3, 1, 2][n % 4]) * fall(t, 0.6), mid=hit * (np.arange(4) == n % 4), at=FLANKS, paint="orange", gobo="break")


# ── ride 1: the alarm ──

def alarm(q, m, r):
    """Bars 53-59. The bass rolls, four on the floor, and the alarm turns: two red beams round the room, over the ceiling and along all four
    walls. It pumps with the kick; three is the snare on the walls. From bar 57 a second pair turns against it, and in 59 it all locks up."""
    b, i = inbar(m)
    late = b >= 57
    kick = m.hit("kick", 0.16)
    n, _, _ = m.last("kick")
    if "ceiling" in r.want or "triangle" in r.want:
        for g, out in surfaces(r):
            a = m.beat / 8
            if b == 59:                                                              # stuck: it jumps from kick to kick
                a = n * 0.137
            beam = np.minimum((a - g.turn) % 0.5, (g.turn - a) % 0.5 * 4)
            heat = np.exp(-beam * (11 if g is CEIL else 9)) * (0.5 + 0.5 * kick if not late else 0.75 + 0.2 * kick)
            if late:
                back = np.minimum((g.turn + a * (2 if b < 59 else 1)) % 0.5, (-g.turn - a * (2 if b < 59 else 1)) % 0.5 * 4)
                heat = np.maximum(heat, np.exp(-back * 16) * (0.6 + 0.2 * kick))
            add(out, heat, RED)
            out += FIRE(cracks(g, damage(m)) * 0.35)
    hit = snare_walls(m, r, COLD, 0.9, 0.12, 0.85) if i >= 8 or late else 0
    if "ceiling" in r.want and not late:                                             # the bass between the beats
        g, t = m.last("wub")[:2]
        add(r.ceiling, bump(np.abs(X) - 0.3 - 0.35 * (g % 4), 0.06) * fall(t, 0.2) * 0.6, SODIUM)
    if "triangle" in r.want:
        add(r.triangle, panel(m, 0.22, 12, 0.045) * 0.9, SODIUM)
        add(r.triangle, (CORNER > 0.38) * hit, COLD)
    turning(r, (m.beat / 8) % 1, "red", (0.5 + 0.45 * kick if not late else 0.8) * rise((q.beat - 1) / 0.5), pairs=True)
    if b == 59 and i >= 8:
        r.strobe = True
        s, on = chop(m)
        for g, out in surfaces(r):
            out += COLD * ((np.floor(g.turn * 12).astype(int) % 4 == s % 4) * on * 0.8)[..., None]


def bulb_words(q, m, r):
    """Bar 60. Kill. One blow, and the room is black: the sign speaks, corner by corner, and the middle heads throw each word on the wall
    behind the booth."""
    t = q.beat * BEAT
    for g, out in surfaces(r):
        out += FIRE(g.dark + 1.25 * math.exp(-t / 0.08)) if t < 0.35 else 0
        out += FIRE(cracks(g, damage(m)) * 0.6 * math.exp(-t / 0.6))
    n, since, v = m.last("vocal")
    since = since if since < t else 9.0
    if "triangle" in r.want:
        for k, a, w in zip(*m.recent("vocal", min(t, 0.9))):                         # the words overlap: it talks, it doesn't blink
            r.triangle[TRI_SIDE == k % 3] += (PHOSPHOR if q.bar < 0.9 else COLD) * fall(a, 0.9)
    heads(r, mid=(np.arange(4) == n % 4) * fall(since, 0.4) * 0.9, at=PAIRS, paint="red" if q.beat < 1 else "cyan", wash="green")


# ── power back, drop 1B: short circuit ──

def tube(age, n):
    """A fluorescent tube that starts: flash, nothing, flash, on."""
    if age >= 0.2:
        return 0.5 + 0.06 * math.sin(60 * age + n)
    return (1.0, 0.12, 0.8, 0.2)[int(age / 0.05)] if age >= 0 else 0.0


STRIKE_ORDER = (4, 1, 6, 3, 0, 7, 2, 5)


def power_on(q, m, r):
    """Bar 61. Somebody gets the power back. This bar has exactly eight snares and we have eight tubes: each snare strikes one of them.
    When all are lit, drop 1B blows the fuses."""
    n, t, v = m.recent("snare", q.beat * BEAT + 0.02)
    if "ceiling" in r.want:
        for k, a in enumerate(t):
            r.ceiling[STRIKE_ORDER[k % 8]] += COLD * tube(a, k) * (0.85 if q.beat < 3.75 else 0.0)
    if "triangle" in r.want:
        add(r.triangle, (FROM_BACK < len(t) / 8) * (0.6 + 0.12 * m.hit("snare", 0.06)) * (q.beat < 3.75), COLD)
        add(r.triangle, (CORNER < 0.12) * m.hit("vocal", 0.12) * (q.beat < 3.75), PHOSPHOR)
    heads(r, mid=(np.arange(4) < len(t) / 2) * m.hit("snare", 0.12) * 0.8, at=PAIRS, paint="cyan")


def short_circuit(q, m, r):
    """Bars 62-64 and 74-76. Every kick throws one half of the tubes on, the fast ones jump from tube to tube; every snare is an arc that
    jumps over a gap, sodium orange. Hard edges, nothing round: this is electricity."""
    b, i = inbar(m)
    if q.bar < 0.75 or (b == 76 and i >= 6):
        r.strobe = True
    slam(m, r, q.beat * BEAT + (0 if b < 70 else 1))
    n, t, v = m.recent("kick", 0.4)
    if "ceiling" in r.want:
        add(r.ceiling, CEIL.dark + glow_bed(m, 0.04), SODIUM)
        h = np.zeros(STRIPS)
        for k, a, w in zip(n, t, v):
            beat = m.beat - a / BEAT + 1e-3
            main = beat % 2 < 0.1
            who = (np.arange(8) % 2 == int(beat / 2) % 2) if main else np.arange(8) == (k * 3) % 8
            h = np.maximum(h, who * fall(a, 0.36 if main else 0.2) * (1.0 if main else 0.8) * w)
        gap = np.abs(X + 0.9 * np.sin(ROW * 2.1 + int(q.beat) * 1.7)) > 0.07
        r.ceiling += COLD * (h[:, None] * gap)[..., None]
        sn, st, sv = m.recent("snare", 0.22)
        for k, a, w in zip(sn, st, sv):
            x, row = (rnd(k, 1) - 0.5) * 2.4, (k * 5) % 8
            zag = np.abs(X - x - 0.25 * (rnd(ROW + k, 2) - 0.5)) < 0.42
            add(r.ceiling, zag * (np.abs(ROW - row) < 2) * fall(a, 0.22) * w, SODIUM * 1.0)
        g, a = growl(m)
        add(r.ceiling, (np.abs(ROW - (g * 5) % 8) < 1) * (np.arange(LEDS) % 25 < 5) * 0.7 * math.exp(-a / 0.12), RED)
    if "triangle" in r.want:
        g, a = growl(m)
        k, ka = half(m)
        add(r.triangle, (TRI_SIDE == k % 3) * fall(ka, 0.5), COLD)
        add(r.triangle, (np.abs((TRI_RING * 3 - g / 3 + 0.5) % 1 - 0.5) < 0.09) * (0.6 + 0.3 * math.exp(-a / 0.15)), SODIUM)
    s, on = chop(m)
    if r.strobe and on and (q.beat > 0.9 or b == 76):
        for g, out in surfaces(r):
            out += COLD * (((np.floor(g.x / 0.55) + np.floor(g.z / 1.9) + s) % 3 == 0) * 0.85)[..., None]
    k, ka = half(m)
    heads(r, booth=(np.arange(8) % 4 == [0, 2, 1, 3][k % 4]) * fall(ka, 0.5), mid=m.hit("snare", 0.08, 0.8) * (np.arange(4) == m.last("snare")[0] % 4), at=PAIRS, paint="cyan", mid_gobo="open")


def one_tube(q, m, r):
    """Bars 64.75-65: the gate. One single tube left, over the crowd, and it can't start. It buzzes with the snare."""
    t = q.beat * BEAT
    b, i = inbar(m)
    if "ceiling" in r.want:
        n, a, v = m.last("snare")
        lit = (0.12 + 0.88 * fall(a, 0.17) * v) if q.beat > 0.3 else 0.1
        x0 = np.clip((X + 1.66) / 3.3 * 3, 0, 1) if n % 2 else np.clip((1.66 - X) / 3.3 * 3, 0, 1)
        r.ceiling[3] += COLD * (lit * (0.35 + 0.65 * x0[3]))[..., None]
        r.ceiling += FIRE(cracks(CEIL, damage(m)) * (0.2 + 0.4 * math.exp(-t / 0.5)))
        if q.beat > 1:
            r.ceiling += FIRE(shock(CEIL, *EYE, t - BEAT, 0.25, 0.5) * 0.6)
    if "triangle" in r.want:
        add(r.triangle, 0.8 * (CORNER < 0.08) * fall(m.last("vocal")[1], 0.3), PHOSPHOR)
        add(r.triangle, (CORNER < 0.05) * 0.3, PHOSPHOR)
    heads(r, at=FLANKS if q.beat > 0.5 else PAIRS, paint="cyan")


def half_lines(q, m, r):
    """Bars 66-68. The current runs back and forth: the left half of the room on one, the right on three, and between them single arcs hop
    over the middle. The broken cable swings diagonally through the room."""
    k, ka, kv = m.last("kick", 0.6)
    beat = m.beat - ka / BEAT + 1e-3
    if "ceiling" in r.want:
        add(r.ceiling, CEIL.dark + glow_bed(m, 0.04), SODIUM)
        for n, a, v in zip(*m.recent("kick", 0.45)):
            at = m.beat - a / BEAT + 1e-3
            if at % 2 < 0.1:
                side = 1 if int(at / 2) % 2 == 0 else -1
                edge = 0.35 * np.sin(ROW * 1.9 + n)                                  # torn, not straight
                r.ceiling += COLD * ((X * side > edge) * fall(a, 0.42) * (0.55 + 0.45 * (np.abs(X * side - edge) < 0.12)))[..., None]
            else:
                add(r.ceiling, (np.abs(X - (Z - 5) * 0.4 * (1 if n % 2 else -1)) < 0.2) * fall(a, 0.25) * 0.9, COLD)
        for n, a, v in zip(*m.recent("snare", 0.2)):
            add(r.ceiling, (ROW == (n * 3) % 8) * (np.abs(X - (rnd(n, 5) - 0.5) * 2.4) < 0.38) * fall(a, 0.2) * v, SODIUM)
        g, a = growl(m)
        add(r.ceiling, bump(X - (Z - 5) * 0.4 * (1 if g % 2 else -1), 0.05) * 0.8 * math.exp(-a / 0.2), RED)
    if "triangle" in r.want:
        left = TRI_XYZ[:, 0] > -0.1
        add(r.triangle, (left == (int(beat / 2) % 2 == 0)) * fall(ka, 0.4), COLD)
        add(r.triangle, panel(m, 0.25, 9, 0.05), SODIUM)
    side = (np.arange(8) < 4) == (int(beat / 2) % 2 == 1)
    heads(r, booth=side * fall(ka, 0.5), mid=m.hit("snare", 0.08, 0.8) * (np.arange(4) == m.last("snare")[0] % 4), at=FLANKS, paint="cyan")


def bulkhead(q, m, r):
    """Bars 69-72. Steel doors: two walls of red run in from the sides with each growl and shut on the kick, white in the seam. Bar 69 only
    shows them, dim and slow; then each bar shuts harder."""
    b, i = inbar(m)
    g, a = growl(m)
    n, ka, kv = m.last("kick", 0.65)
    thin = b == 69
    open_ = 0.2 + 1.35 * min(1.0, (ka / BEAT) / 1.7) ** 1.6                          # they creep open and slam
    open_ = 0.05 if ka < 0.05 else open_
    if "ceiling" in r.want:
        way = np.where(ROW % 2 == 0, 1.0, 0.72) if b >= 71 else 1.0                  # teeth
        door = np.abs(X) > open_ * way
        rib = ((np.abs(X) - open_ * way) / 0.24) % 1 < 0.55
        add(r.ceiling, door * rib * ((0.2 if thin else 0.4) + (0.2 if thin else 0.34) * math.exp(-a / 0.2)), RED)
        r.ceiling += FIRE(bump(np.abs(X) - open_ * way, 0.05) * (0.75 if thin else 0.95))
        seam = fall(ka, 0.22 if thin else 0.34)
        add(r.ceiling, bump(X, 0.03 + 0.42 * seam) * seam * (0.6 if thin else 1.1), COLD)
    hit = snare_walls(m, r, SODIUM, 0.9, 0.1)
    if "triangle" in r.want:
        r.triangle += FIRE((TRI_TIP > 1 - min(1.0, open_ / 1.5)) * 0.55 + bump(TRI_TIP - 1 + min(1.0, open_ / 1.5), 0.05) * 0.5)
        add(r.triangle, (TRI_SIDE == 0) * fall(ka, 0.3), COLD)
    heads(r, booth=fall(ka, 0.35) * (np.abs(np.arange(8) - 3.5) < 1.1 + (n % 3)) * (not thin), mid=hit * np.array([1, 0, 0, 1]), at=PAIRS, paint="red")


def two_eyes(q, m, r):
    """Bars 72.75-73: dark again. Behind the crack over the crowd something looks in: two white points, side by side. They blink on the voice."""
    t = q.beat * BEAT
    blink = 1 - fall(m.last("vocal")[1], 0.16)
    look = 0.5 * math.sin((q.beat - 1) * 0.9) * (q.beat > 1)
    if "ceiling" in r.want:
        up = rise((q.beat - 1.15) / 0.2) * blink
        for side in (-0.34, 0.34):
            h = bump(X - look - side, 0.075) * (ROW == 3) + 0.3 * bump(X - look - side, 0.17) * (np.abs(ROW - 3) < 2)
            add(r.ceiling, h * up, COLD)
        r.ceiling += FIRE(cracks(CEIL, damage(m)) * (0.24 + 0.5 * math.exp(-t / 0.5)))
        if q.beat > 1:
            r.ceiling += FIRE(shock(CEIL, *EYE, t - BEAT, 0.25, 0.5) * 0.6)
        add(r.ceiling, WALLS * m.hit("snare", 0.06, 0.4) * 0.35, RED)
    if "triangle" in r.want:
        add(r.triangle, panel(m, 0.3, 9, 0.03) * 0.5, RED)
    heads(r, at=PAIRS, paint="cyan")


# ── breakdown: the hole ──

def embers(q, m, r):
    """Bar 77. The last two kicks, one word, and the bass runs out. What burned goes out from the ends of the room inward."""
    t = q.beat * BEAT
    for g, out in surfaces(r):
        out += FIRE(shock(g, *EYE, t, 0.5, 1.6) * 0.95 + (rnd(g.plate, 1) * 0.5 + 0.3) * np.clip(1 - t / 1.5 - g.d / 9, 0, 1))
        out += FIRE(cracks(g, damage(m)) * 0.6 * (1 - q.u))
    if "triangle" in r.want:
        add(r.triangle, 0.8 * (CORNER < 0.08) * fall(m.last("vocal")[1], 0.5) * 0.7, COLD)
    heads(r, booth=fall(t, 0.5) * 0.8, at=PAIRS, paint="red", wash="blue")


NOTES_IN_THE_DARK = 42                                                               # leads from bar 79 to 84


def hole(q, m, r):
    """Bars 78-84. The deepest hole of the song. First nothing: dust in the dark. Then a lonely melody, and every note breaks the ceiling a
    little further: a crack opens above the crowd, and the light that falls through is blue. We had forgotten there is an outside."""
    n, t, v = m.recent("lead", q.beat * BEAT)
    grown = len(n) / NOTES_IN_THE_DARK
    since = t[-1] if len(t) else 9.0
    near = 0.35 + 3.2 * (grown - (1 / NOTES_IN_THE_DARK) * (1 - rise(since / 0.25))) if len(n) else 0.0
    dawn = rise((m.pos - 136.62) / (139.03 - 136.62))                                # the only riser of the whole song
    for g, out in surfaces(r):
        line = cracks(g, near, 0.07 + 0.05 * dawn)
        tip = line * bump(g.far - near + 0.3, 0.35) * fall(since, 0.6)
        add(out, line * (0.55 + 0.45 * dawn ** 2), FROST)
        add(out, tip * 0.9 + cracks(g, near + dawn, 0.03) * dawn ** 3 * 0.8, COLD)
        add(out, bump(g.edge, 0.3) * np.clip((near - g.far) * 2, 0, 1) * (0.05 + 0.3 * dawn ** 2), FROST)
    if "ceiling" in r.want:
        add(r.ceiling, dust(m, 26, 5.5) * 0.17, FROST * 0.7 + 0.12)
    if "triangle" in r.want and q.bar > 6:
        add(r.triangle, (CORNER < 0.1) * fall(m.last("vocal")[1], 0.4) * 0.5, COLD)
    heads(r, at=ONE, front=FLOOR, paint="blue", wash="blue")


# ══ SECOND HALF: the same places, broken ══════════════════════════════════════════════

def _tour():
    """The places where a crack crosses a strip, in an order that always steps to the nearest next one: a path for a melody."""
    at = [(row, i) for row in range(STRIPS) for i in range(4, LEDS - 4) if CEIL.edge[row, i] == CEIL.edge[row, i - 4:i + 5].min() and CEIL.edge[row, i] < 0.05]
    p = np.array([(X[a], Z[a]) for a in at])
    left, path = set(range(len(at))), [int(np.hypot(p[:, 0] - EYE[0], p[:, 1] - EYE[1]).argmin())]
    left.discard(path[0])
    while left:
        k = min(left, key=lambda j: np.hypot(*(p[j] - p[path[-1]])))
        left.discard(k)
        path.append(k)
    return p[path]


TOUR = _tour()


def moonlight(q, m, r):
    """Bars 85-88: the riser breaks open into the intro again, and now we see it by the light from outside. The cracks pour, and the melody
    runs along them, note by note, like water. Two pale beams stand among the people. The most beautiful moment before the end."""
    peak = math.exp(-abs(m.pos - 140.235) / 0.7)                                      # the riser only stops here, in the middle of bar 85
    level = 0.42 + 0.5 * peak + 0.08 * math.sin(q.beat * math.pi / 8)
    for g, out in surfaces(r):
        out += SKY(cracks(g, 9, 0.06) * (0.6 + 0.6 * peak) + (0.45 + 0.55 * bump(g.edge, 0.3)) * (0.95 * level + 0.3 * peak) * (0.8 + 0.2 * np.sin(g.z * 1.3 - q.beat * math.pi / 8)))
    if "ceiling" in r.want:
        water(m, r)
        add(r.ceiling, shower(m, "kick", 1.1, 16), COLD * 0.7)
        add(r.ceiling, dust(m, 30, 5) * 0.2, COLD)
        n, t, v = m.last("wub")
        r.ceiling *= 1 + 0.35 * v * fall(t, 0.4) * bump(Z - (3.0, 6.5, 5.0, 8.0)[n % 4], 1.2)[..., None]
    if "triangle" in r.want:
        add(r.triangle, panel(m, 0.6, 12, 0.03) * 0.6, COLD)
    beams(q, m, r, 0.34 + 0.3 * peak)


def water(m, r, seconds=0.9, gain=1.0):
    n, t, v = m.recent("lead", seconds)
    k = np.minimum(n % (2 * len(TOUR)), 2 * len(TOUR) - 1 - n % (2 * len(TOUR)))
    p = TOUR[k]
    add(r.ceiling, specks(np.round((p[:, 1] - 1.7) / 0.943), p[:, 0], (0.35 + 0.65 * v) * np.clip(1 - t / seconds, 0, 1) ** 1.7 * gain, 5), COLD)


def beams(q, m, r, dim, color="cyan"):
    """The middle heads look straight down and drift, slower than breathing."""
    a = m.beat * math.pi / 32
    heads(r, mid=np.array([1, 0, 0, 1]) * dim, at=WALK, front=[(x + 0.3 * math.sin(a + i), 0.0, z + 0.3 * math.cos(a * 0.7 + i)) for i, (x, _, z) in enumerate(FLOOR)], paint="blue", wash=color)


def jammed(q, m, r):
    """Bars 89-92. The radar tries again. It has lost every other row, it hangs, jumps back, and the echoes are nowhere near the line."""
    moonlight(q, m, r)
    b = q.beat
    stuck = math.floor(b) + rise(min(1, (b % 1) * 2.2)) - 1.4 * (b % 8 > 6) * (int(b * 4) % 2)
    if "ceiling" in r.want:
        late = (heading(stuck) - CEIL.turn) % 1
        r.ceiling *= 0.75
        add(r.ceiling, (0.8 * (late < 0.018) + 0.3 * np.exp(-late * 9)) * (ROW % 2 == int(b / 8) % 2) * rise(q.beat / 2), PHOSPHOR)
        n, t, v = m.last("wub")
        add(r.ceiling, (np.abs(X - (rnd(n, 2) - 0.5) * 2.6) < 0.09) * (ROW == int(rnd(n, 3) * 8)) * fall(t, 0.8) * v, PHOSPHOR)
    if "triangle" in r.want:
        late = (heading(stuck) - SIGN.turn) % 1
        r.triangle *= 0.4
        add(r.triangle, (np.exp(-late * 9) * 0.6 + (late < 0.02)) * (np.arange(len(TRI_RING)) // 26 % 3 > 0), PHOSPHOR)


def shadow(q, m, r):
    """Bars 93-98. Air: dust falls through the moonlight like snow, and the lamp is back, one warm point against all the blue. But every
    two bars the light goes away for a moment, row after row: something very large passes between us and the sky."""
    moonlight(q, m, r)
    x = q.bar % 2 * 0.72 - 0.15
    way = 1 if int(q.bar / 2) % 2 == 0 else -1
    size = 1.3 + 0.4 * int(q.bar / 2)
    for g, out in surfaces(r):
        z = 5 + way * (x * 9.6 - 5.4)
        body = np.clip(1.35 - np.square((g.z - z) / size) - np.square((g.x + 0.2 * way) / (1.5 + 0.2 * size)), 0, 1)
        out *= (1 - 0.97 * body)[..., None]
    if "ceiling" in r.want:
        add(r.ceiling, dust(m, 80, 3.2) * 0.45 * rise(q.beat / 4), COLD)
        r.ceiling += lamp(m, 0.6 * rise(q.beat / 6 - 0.4) * bad_contact(m, 0.14, 11), pool=0.9)


def overhead_again(q, m, r):
    """Bars 99-100. The steps are back, and now each one lands on a broken ceiling: it blocks the blue light, and fire runs through the cracks
    round its feet. Then it runs, and the lamp fails as before."""
    b, i = inbar(m)
    if b == 100 and i >= 14:
        return heads(r, at=WALK, front=FLOOR, paint="orange", wash="white")
    way = lambda beat, bar: (0.0, 1.8 + 1.0 * beat) if bar == 99 else (0.4 * math.sin(beat * 2.4), 4.6 + 0.95 * beat)  # noqa: E731
    walk_on_cracks(m, r, way, 0.5, 1.15, blue=0.62 * (1 - 0.8 * rise(q.bar - 0.6)))
    if "ceiling" in r.want:
        r.ceiling += lamp(m, 0.6 * bad_contact(m, 0.1 + 0.5 * (q.bar > 1), 5))
        if b == 100:
            for n, t, v in zip(*m.recent("snare", 0.3)):
                add(r.ceiling, WALLS * (ROW == (n * 3) % 8) * v * fall(t, 0.3), RED)
    if "triangle" in r.want:
        add(r.triangle, panel(m, width=0.05), COLD if b == 99 else RED)
    heads(r, booth=spot_walk(m, "kick", 0.35, (7, 6, 5, 4, 3, 2, 1, 0)) * (b == 100), at=WALK, front=FLOOR, paint="orange", wash="white")


def walk_on_cracks(m, r, way, seconds, size, blue=0.5, sides=0.62, least=0.0):
    for g, out in surfaces(r):
        feet = walk(g, m, way, seconds, least, size, sides)
        line = cracks(g, damage(m) if m.bar > 109 else 9, 0.05)
        out += SKY(line * blue * (1 - np.minimum(1, feet * 2)))
        out += FIRE(np.maximum(feet * 0.9, bump(g.edge, 0.09) * np.minimum(1, feet * 2.2) * 1.15))


WAYS_B = {101: lambda b: (0.0, 1.6 + 1.75 * b), 103: lambda b: (0.75 * math.sin(b * 1.7), 5.0 - 2.6 * math.cos(b * 1.7)), 105: lambda b: (0.0, 3.4), 107: lambda b: (0.0, 5.0)}


def it_looks_in(q, m, r):
    """Bars 101-107, the walk again. It has seen the light. In the even bars it kneels down and looks through the cracks: a white searchlight
    moves behind the broken ceiling, and where it shines through, it wanders over the floor among us. In bars 105 and 107 it puts down one single foot."""
    b, i = inbar(m)
    look = b % 2 == 0 or (b in (105, 107) and i >= 6)
    way = lambda beat, bar: WAYS_B.get(bar, WAYS_B[105])(beat)  # noqa: E731
    big = b >= 105
    walk_on_cracks(m, r, way, 1.3 if big else 0.7, 1.9 if big else 1.2, 0.36, least=0.6 if big or b == 102 else 0.0)
    a = q.beat * math.pi / 8
    x, z = 0.95 * math.sin(a), 5.4 + 1.5 * math.cos(a)
    up = rise(((q.beat % 4) if b % 2 == 0 else q.beat % 4 - 1.5) * 2) if look else 0.0
    if look and "ceiling" in r.want:
        near = bump(X - x, 0.62) * bump(Z - z, 1.25)
        r.ceiling += SKY((cracks(CEIL, 9, 0.075) * near * 1.35 + near * 0.3) * up)
    if "ceiling" in r.want:
        add(r.ceiling, shower(m, "kick", 0.9, 9), SODIUM * 0.8)
        r.ceiling += lamp(m, 0.24 * bad_contact(m, 0.22, 9))
    if "triangle" in r.want:
        for n, t, v in zip(*m.recent("lead", 0.5)):
            add(r.triangle, (CORNER < 0.13) * (np.roll([0, 1, 2], n)[(TRI_SIDE + (TRI_ON > 0.5)) % 3] == 0) * fall(t, 0.5) * v * 0.8, COLD if look else SODIUM)
    heads(r, booth=spot_walk(m, "kick", 0.4, (7, 6, 5, 4, 3, 2, 1, 0)) * (not look), mid=np.array([0, 1, 1, 0]) * 0.6 * up, at=WALK,
          front=[(hx + 0.95 * math.sin(a), 0.0, hz + 0.95 * math.cos(a)) for hx, _, hz in HEAD_XYZ[MID]], paint="orange", wash="white")


def broken_shout(q, m, r):
    """Bar 108. The same shout, 84 bars later, through a broken speaker, and the ceiling flickers with it."""
    shout(q, m, r, broken=True)


def two_of_them(q, m, r):
    """Bars 109-112. The march: two of them, from both ends. They meet above the crowd on every fourth beat, and the ceiling gives way
    around them: the cracks grow to the walls. The snare on three is red now."""
    b, i = inbar(m)
    if "triangle" in r.want or "ceiling" in r.want:
        for g, out in surfaces(r):
            feet = g.dark
            for n, t, v in zip(*m.recent("kick", 0.8)):
                beat = round(m.beat - t / BEAT) % 4
                for way in (1, -1):
                    feet = np.maximum(feet, foot(g, way * 0.72 * (1 if beat % 2 else -1), 5 - way * (3.15 - 0.95 * beat), t, 0.6, 1.25))
            line = cracks(g, damage(m), 0.05)
            out += SKY(line * 0.42)
            out += FIRE(np.maximum(feet * 0.95, bump(g.edge, 0.09) * np.minimum(1, feet * 2.2) * 1.2) + 0.14)
    snare = m.hit("snare", 0.14, 0.85) if i >= 8 else 0
    small = m.hit("snare", 0.06)
    if "ceiling" in r.want:
        add(r.ceiling, WALLS * np.maximum(snare, 0.5 * small * (ROW == (b * 3 + i) % 8)), RED)
        add(r.ceiling, shower(m, "kick", 0.8, 18), SODIUM)
        r.ceiling += lamp(m, 0.2 * bad_contact(m, 0.4))
    if "triangle" in r.want:
        add(r.triangle, panel(m, 0.3, 12, 0.05), COLD)
        add(r.triangle, (CORNER > 0.3) * snare, RED)
    order = (0, 7, 2, 5, 1, 6, 3, 4) if b < 111 else (3, 4, 2, 5, 1, 6, 0, 7)
    heads(r, booth=spot_walk(m, "kick", 0.5, order), mid=snare, at=PAIRS if b < 111 else STAIRS, paint="orange", wash="red")


def it_bends(q, m, r):
    """Bars 113-115. They run, and each step pushes a whole plate of the ceiling down toward us. In the roll of 115 it is one plate after
    the other, from the walls in, until only the one above the crowd is left."""
    b, i = inbar(m)
    for g, out in surfaces(r):
        heat = g.dark
        for n, t, v in zip(*m.recent("kick", 0.6)):
            at = int((m.beat - t / BEAT) * 4 + 0.5) - 448
            p = PLATE_ORDER[max(0, 14 - (at - 32))] if b == 115 and at >= 32 else PLATE_ORDER[(n * 4) % 15]
            heat = np.maximum(heat, (g.plate == p) * (0.6 + 0.5 * np.clip(1 - g.edge / 0.35, 0, 1)) * fall(t, 0.6) * (0.7 + 0.4 * v))
        out += FIRE(heat * (0.6 if g is SIGN else 0.92) + 0.17)
        out += SKY(cracks(g, damage(m), 0.045) * 0.4 * (1 - q.u))
    if "ceiling" in r.want:
        for n, t, v in zip(*m.recent("snare", 0.45)):
            add(r.ceiling, WALLS * (ROW // 2 == (n * 3) % 4) * fall(t, 0.45) * v * 0.5, RED)
        add(r.ceiling, shower(m, "kick", 0.6, 14), SODIUM)
    if "triangle" in r.want:
        add(r.triangle, panel(m, 0.5, 12, 0.03) * 0.6, RED)
    heads(r, booth=spot_walk(m, "kick", 0.5, (3, 4, 2, 5, 1, 6, 0, 7)) * 0.8, mid=spot_walk(m, "snare", 0.5, (0, 3, 1, 2)) * 0.7, at=STAIRS, paint="orange", wash="red")


def lies_down(q, m, r):
    """Bar 116. The void again. This time it doesn't stand still: it lies down on the hole. The blue goes out from the walls to the middle,
    and then it is black. The bulb doesn't even try."""
    t = q.beat * BEAT
    left = 4.4 * (1 - rise(q.beat / 3.4))
    for g, out in surfaces(r):
        out += FIRE(foot(g, 0, 5.0, t, 0.4, 2.4) * 1.2)
        out += SKY(bump(g.edge, 0.06) * np.clip((left - g.d) * 2.5, 0, 1) * (0.75 + 0.3 * rise(t)))
        add(out, bump(g.d - left, 0.12) * bump(g.edge, 0.12) * 0.7 * (q.beat < 3.3), COLD)
    if "triangle" in r.want:
        n, since, v = m.last("vocal")
        if since < t + 0.01:
            add(r.triangle, (CORNER < 0.1 + 0.1 * (n % 3)) * fall(since, 0.5) * 0.7, RED)
    heads(r, at=WALK, paint="red", wash="white")


def rows_die(q, m, r):
    """Bars 117-120. The second build takes the room away in the other direction: eight tubes burn, and in each bar the two at the ends blow out,
    white, and stay dark. The rest get redder and pump harder. The last two are the ones above our heads."""
    b = min(3, int(q.bar))
    inner = np.minimum(ROW, 7 - ROW)
    push = math.exp(-(m.beat % 1) * BEAT / 0.2)
    if "ceiling" in r.want:
        heat = np.where(inner >= b, 0.3 + (0.6, 0.55, 0.55, 0.65)[b] * push * (1 - 0.35 * np.abs(X) / 1.6), 0)
        n, t, v = m.last("lead")
        gap = np.abs(X - (rnd(n, ROW) - 0.5) * 3) > 0.12                             # the lead bites holes into them
        r.ceiling += FIRE(heat * np.where(gap, 1, 1 - fall(t, 0.35)))
        blown = fall((q.beat % 4) * BEAT, 0.5) * (inner == b - 1) * (np.abs(X) < 1.7 * (1 - 0.7 * min(1, (q.beat % 4) / 1.1)))
        add(r.ceiling, blown * 1.0, COLD)
        r.ceiling += SKY(cracks(CEIL, damage(m), 0.04) * (inner < b) * 0.33)
    if "triangle" in r.want:
        lit = TRI_SIDE < 3 if b < 1 else TRI_SIDE > 0 if b < 2 else TRI_TIP > 0.45 if b < 3 else TRI_TIP > 0.85
        r.triangle += FIRE(lit * (0.35 + 0.55 * push))
        add(r.triangle, (CORNER < 0.1) * fall(m.last("vocal")[1], 0.4) * (q.beat < 3 or q.beat > 13), COLD)
    pair = np.minimum(np.arange(8), 7 - np.arange(8))
    heads(r, booth=(pair >= b) * push ** 0.7 * 0.9, at=WALK, paint="red", wash="white")


def target_again(q, m, r):
    """Bar 121. It aims again, and now at three places at once. The last ring is the one above us."""
    t = q.beat * BEAT
    aim(m, r, m.tune.time(122), [(0.9, 7.4), (-0.9, 2.7), EYE], RED)
    for g, out in surfaces(r):
        out += FIRE(g.dark + 1.0 * math.exp(-t / 0.07)) if t < 0.4 else 0
    heads(r, at=ONE, paint="white", wash="white")


# ── drop 2: it comes through ──

def second_bomb(q, m, r):
    """Bars 122-123. Twice as long, twice as white. The fire doesn't stop at the ring any more: it runs along the cracks to the walls, and the
    whole broken ceiling stands there in glowing lines."""
    b, i = inbar(m)
    t = q.beat * BEAT
    r.strobe = True
    slam(m, r, t, 0.1)
    fire_bed(m, r, lambda bar, h: [EYE], 0.75 if q.beat < 2 else 0.45, 1.7)
    n, ka, _ = m.last("kick", 0.65)
    for g, out in surfaces(r):
        run = np.clip((0.3 + 9 * ka - g.far) * 2, 0, 1)
        out += FIRE(bump(g.edge, 0.07) * run * 1.3 * math.exp(-ka / 0.8) + cracks(g, 9) * 0.5)
    s, on = chop(m)
    if on and (2 <= q.beat % 4 and q.beat > 2 and q.beat % 2 >= 0.5):
        for g, out in surfaces(r):
            out += COLD * (((g.plate * 4 + s * 7) % 5 < 2) * 0.95)[..., None]
    heads(r, booth=fall(ka, 0.8), mid=on * (q.beat % 2 > 0.5) * (np.arange(4) == s % 4), at=ONE, paint="white", prism=True, spin=0.4)


def burning_cracks(q, m, r):
    """Bars 124 and 126-128. The kick sends fire through the cracks from a different wall each time; the growl throws whole plates of red."""
    n, ka, _ = m.last("kick", 0.65)
    b, _ = inbar(m)
    fx, fz = ((-1.5, 2.0), (1.5, 8.0), (1.5, 2.0), (-1.5, 8.0))[n % 4]
    i, a = growl(m)
    for g, out in surfaces(r):
        run = 0.4 + 11 * ka - np.hypot(g.x - fx, g.z - fz)
        out += FIRE(bump(g.edge, 0.085) * np.clip(run * 2, 0, 1) * np.exp(-np.maximum(run, 0) / 3.5) * 1.4 * math.exp(-ka / 0.55) + cracks(g, 9) * 0.42)
        out += FIRE(shock(g, fx, fz, ka, 0.22, 0.8, 8))
        plates = (g.plate == PLATE_ORDER[(i * 4) % 15]) | (g.plate == PLATE_ORDER[(i * 4 + 7) % 15])
        out += FIRE(g.dark + 0.8 * math.exp(-ka / 0.11)) + night_bed(g, m)
        add(out, plates * (g.edge > 0.09) * 0.95 * math.exp(-a / 0.22), RED)
    hit = snare_walls(m, r)
    side = (np.arange(8) < 4) == (n % 2 == 1)
    heads(r, booth=side * fall(ka, 0.55), mid=hit * (np.array([1, 0, 0, 1]) if m.beat % 2 < 1 else np.array([0, 1, 1, 0])), at=ONE if b == 124 else FLANKS, paint="orange", wash="white", gobo="break")


def lamp_dies(q, m, r):
    """Bars 124.75-125. The power is gone, and the lamp swings wider than ever, twice through the room, and on the second word it hits the
    beam: a flash, a handful of sparks, and from here on there is no warm light in this song."""
    t = q.beat * BEAT
    end = 4.0                                                                        # beat 4 of bar 125, on the voice
    if "ceiling" in r.want:
        r.ceiling += lamp(m, 1.0 * rise((t - 0.1) / 0.08) * (q.beat < end) * bad_contact(m, 0.1, 2), pool=1.15)
        r.ceiling += FIRE(cracks(CEIL, 9) * (0.6 * math.exp(-t / 0.7) + 0.16))
        dead = (q.beat - end) * BEAT
        if dead >= 0:
            x = swing(m)
            r.ceiling += ((np.hypot(X - x, (Z - ROW_Z[LAMP_ROW]) * 0.6) < 0.7 + 3 * dead) * math.exp(-dead / 0.05))[..., None] * WHITE
            j = np.arange(60)
            sx, sr = x + (rnd(j, 1) - 0.5) * (0.4 + 5 * dead), LAMP_ROW + (rnd(j, 2) - 0.5) * (1 + 9 * dead)
            add(r.ceiling, specks(np.clip(sr, 0, 7.4), sx, np.clip(1 - dead / (0.15 + 0.3 * rnd(j, 3)), 0, 1) ** 1.5, 1), SODIUM * 0.6 + 0.4 * WHITE)
        if 1 < q.beat < end:
            r.ceiling += FIRE(shock(CEIL, *EYE, t - BEAT, 0.3, 0.6) * 0.7)
    if "triangle" in r.want:
        add(r.triangle, 0.8 * (CORNER < 0.08) * fall(m.last("vocal")[1], 0.35) * (q.beat > 1), COLD)
        add(r.triangle, panel(m, 0.25, 9, 0.03) * 0.5, TUNGSTEN)
    heads(r, at=FLANKS, paint="orange", gobo="break")


def hangs(q, m, r):
    """Bar 129, the thin one. All plates hang loose: each glows from its edges and tips the other way with every beat, slowly, like something
    that is about to fall."""
    k = int(q.beat)
    f = rise(min(1, (q.beat % 1) * 1.6))
    for g, out in surfaces(r):
        tip = rnd(g.plate, k) * (1 - f) + rnd(g.plate, k + 1) * f
        lean = np.clip(0.5 + (tip - 0.5) * 2.4 + (g.x - PLATE_XZ[g.plate, 0]) * (tip - 0.5) * 3, 0, 1)
        out += FIRE(np.where(g.edge > 0.05, lean * 0.62, 0) * (0.75 + 0.25 * m.hit("kick", 0.15)))
        add(out, cracks(g, 9, 0.03) * 0.2, FROST)
    hit = snare_walls(m, r, COLD, 0.9)
    heads(r, mid=hit * np.array([1, 0, 0, 1]), at=STAIRS, paint="red")


def plates_fall(q, m, r):
    """Bars 130-132. They do. On each kick a third of the ceiling flares up and drops out, black; the growl beats on what is still there, and
    through every hole you see the night for a moment."""
    n, ka, _ = m.last("kick", 0.65)
    i, a = growl(m)
    for g, out in surfaces(r):
        turn = (g.plate * 7 + n) % 3
        down = turn == 0                                                             # these fall now
        shrink = np.where(down, g.edge > 0.02 + 0.9 * ka, False)
        out += FIRE(shrink * 1.2 * math.exp(-ka / 0.35))
        add(out, down * (ka > 0.16) * 0.30 * fall(ka - 0.16, 0.6), FROST)
        stay = (turn == 1 + i % 2) & (g.edge > 0.06)
        add(out, stay * (0.3 + 0.45 * math.exp(-a / 0.2)), RED)
        out += FIRE(cracks(g, 9, 0.04) * 0.4)
    hit = snare_walls(m, r, COLD, 0.7)
    heads(r, booth=((np.arange(8) + n * 3) % 4 == 0) * fall(ka, 0.5), mid=hit, at=STAIRS, paint="orange", wash="white", gobo="open")


def it_searches(q, m, r):
    """Bars 132.75-133. Dark, no lamp any more. Its light moves in the cracks and over the floor between us, fast. With each snare it has
    jumped somewhere else."""
    n, a, v = m.last("snare")
    t = q.beat * BEAT
    x, z = (rnd(n, 1) - 0.5) * 2.2, 3.2 + 4.4 * rnd(n, 2)
    up = rise((q.beat - 0.4) / 0.2)
    if "ceiling" in r.want:
        near = bump(X - x, 0.6) * bump(Z - z, 0.95)
        r.ceiling += SKY((cracks(CEIL, 9, 0.09) * near * 1.4 + near * 0.42) * up * (0.55 + 0.45 * fall(a, 0.4)))
        r.ceiling += FIRE(cracks(CEIL, 9) * (0.5 * math.exp(-t / 0.5) + 0.12))
        if q.beat > 1:
            r.ceiling += FIRE(shock(CEIL, *EYE, t - BEAT, 0.25, 0.5) * 0.6)
    if "triangle" in r.want:
        add(r.triangle, panel(m, 0.3, 9, 0.03) * 0.6, RED)
    heads(r, mid=(np.arange(4) == n % 4) * up * 0.6 * fall(a, 0.8), at=FLANKS, front=FLOOR, paint="orange", wash="white")


def carpet_again(q, m, r):
    """Bars 134-136. The row of bombs again, in twos, from both ends, and it doesn't stop at the ceiling: in bar 136 the snare tears it off."""
    b, i = inbar(m)
    if b == 136 and i >= 9:
        r.strobe = True
    now = math.floor(m.beat * 2 + 1e-3)
    for g, out in surfaces(r):
        heat = g.dark
        for k in range(8):
            n, t = now - k, (m.beat * 2 - (now - k)) * BEAT / 2
            if n < 133 * 8:
                break
            for way in (0, 1):
                z = ROW_Z[(n % 8) if way else 7 - n % 8]
                x = (rnd(n, way) - 0.5) * 2.0
                near = np.hypot((g.x - x) / (0.5 + 5 * t), (g.z - z) / 0.62)
                heat = np.maximum(heat, np.clip(1.5 - near, 0, 1) * 1.38 * math.exp(-t / 0.2) * (1 if n % 4 == 0 else 0.72))
        out += FIRE(heat * (0.5 if g is SIGN else 1))
        out += FIRE(cracks(g, 9, 0.06) * (0.45 + 0.5 * m.hit("kick", 0.2, 0.65)) + 0.75 * math.exp(-half(m)[1] / 0.11))
        out += night_bed(g, m)
    hit = snare_walls(m, r, COLD, 1.0 if b < 136 else 0.6)
    s, on = chop(m)
    if r.strobe and on:
        for g, out in surfaces(r):
            out += WHITE * (((g.plate * 7 + s) % 3 > 0) * 0.95)[..., None]
    n, t, v = m.last("kick", 0.65)
    heads(r, booth=(np.arange(8) // 2 == [0, 3, 1, 2][n % 4]) * fall(t, 0.6), mid=hit * (np.arange(4) == n % 4), at=FLANKS, paint="orange", wash="white", gobo="break" if b < 136 else "open")


# ── ride 2: out of here ──

def way_out(q, m, r):
    """Bars 137-143. The alarm rolls again, but the exit signs are on: green arrows run over the ceiling to the door behind the booth, a push with
    every kick, twice as fast from 141, and the triangle is the last arrow. Red still turns behind them. In 143 they run in all directions."""
    b, i = inbar(m)
    fast = b >= 141
    n, ka, kv = m.last("kick")
    each = 0.5 if fast else 1.0
    step = math.floor(m.beat / each + 1e-3) + min(1.0, (m.beat / each + 1e-3) % 1 / 0.45) ** 0.6
    kick = m.hit("kick", 0.16)
    for g, out in surfaces(r):
        a = m.beat / 8
        beam = np.minimum((a - g.turn) % 0.5, (g.turn - a) % 0.5 * 4)
        add(out, np.exp(-beam * 16) * (0.16 + 0.16 * kick), RED)
    if "ceiling" in r.want:
        chev = Z + 0.95 * np.abs(X)
        if b == 143:
            chev = np.where((np.floor(X / 1.12 + 0.5).astype(int) + int(n)) % 2 == 0, chev, -chev)
        on = (chev / 3.0 + step * 0.25) % 1 < (0.36 if fast else 0.32)
        r.ceiling *= np.where(on, 0.1, 1.0)[..., None]
        add(r.ceiling, on * (0.5 + 0.5 * kick if not fast else 0.8), PHOSPHOR)
        r.ceiling += FIRE(cracks(CEIL, 9, 0.04) * 0.3)
        hit = m.hit("snare", 0.12, 0.8) if i >= 8 or fast else 0
        add(r.ceiling, WALLS * hit * 0.9, COLD)
    if "triangle" in r.want:
        arrow = np.abs(TRI_TIP - (step * 0.34) % 1.02) < 0.13
        add(r.triangle, arrow * (0.35 if (step * 0.34) % 1.02 < 0.13 else 0.9), PHOSPHOR)
        add(r.triangle, panel(m, 0.4, 12, 0.02) * 0.7, COLD)
        add(r.triangle, (CORNER < 0.07) * fall(m.last("vocal")[1], 0.6) * (b >= 140) * 0.8, RED)
    turning(r, (m.beat / 8) % 1, "red" if not fast else "green", (0.5 + 0.45 * kick if not fast else 0.8) * rise((q.beat - 1) / 0.5), pairs=True)
    if b == 143 and i >= 8:
        r.strobe = True
        s, on = chop(m)
        for g, out in surfaces(r):
            out += COLD * (((np.floor(g.z * 1.07) + s) % 4 == 0) * on * 0.9)[..., None]


def shut_in(q, m, r):
    """Bar 144. Black. The door doesn't open. Two words, and the sign is red."""
    t = q.beat * BEAT
    for g, out in surfaces(r):
        out += FIRE(g.dark + 1.25 * math.exp(-t / 0.08)) if t < 0.35 else 0
    n, since, v = m.last("vocal")
    if "triangle" in r.want and since < t + 0.01:
        add(r.triangle, (TRI_TIP > (0.6, 0.3, 0.0)[n % 3]) * fall(since, 0.6), RED)
    if "ceiling" in r.want:
        r.ceiling += SKY(cracks(CEIL, 9, 0.04) * 0.4 * rise(q.beat - 1.5))
    heads(r, at=ONE, paint="green" if q.beat < 1 else "blue", wash="white")


def last_fuse(q, m, r):
    """Bar 145. The power comes back once more: eight snares, eight tubes, from the walls in, and all of them red. But this time the snare hits
    nine times, and the ninth takes everything out."""
    n, t, v = m.recent("snare", q.beat * BEAT + 0.02)
    r.strobe = True
    if len(t) < 9 and "ceiling" in r.want:
        for k, a in enumerate(t):
            r.ceiling[(0, 7, 1, 6, 2, 5, 3, 4)[k]] += (RED * 0.8 + 0.2 * WHITE * (a < 0.05)) * tube(a, k) * 1.5
        r.ceiling += SKY(cracks(CEIL, 9, 0.05) * (0.3 + 0.12 * len(t)))
    if len(t) < 9 and "triangle" in r.want:
        add(r.triangle, (FROM_BACK < len(t) / 8) * (0.6 + 0.12 * m.hit("snare", 0.06)), RED)
        add(r.triangle, (CORNER < 0.12) * m.hit("vocal", 0.12), COLD)
    heads(r, mid=(len(t) < 9) * (np.arange(4) < len(t) / 2) * m.hit("snare", 0.12) * 0.8, at=ONE, paint="blue", wash="red")


# ── drop 2B: the roof goes. Fifteen bars, fifteen plates ──

FIRST_OPEN = 146
OPENS = np.empty(len(SEEDS), int)
OPENS[PLATE_ORDER] = np.arange(len(SEEDS)) + FIRST_OPEN                              # the bar in which each plate goes


def roof(m, r, night, flash, rim, red):
    """What is left of the ceiling. night: how bright the sky is in the holes, flash: extra light in them, rim: how the torn edges glow,
    red: the growl on the plates that still hold. A plate goes in white, on the one."""
    i, a = growl(m)
    bar, _ = inbar(m)
    t0 = m.pos - m.tune.time(bar)
    for g, out in surfaces(r):
        opens = OPENS[g.plate]
        gone = opens <= bar
        new = opens == bar
        inside = np.clip(g.edge / 0.07, 0, 1)
        deep = 0.75 + 0.25 * np.sin(g.x * 2.3 + m.beat * 0.4) * np.sin(g.z * 1.7 - m.beat * 0.3)
        out += SKY(gone * inside * np.clip(night * deep + flash, 0, 1.4))
        out += FIRE(np.where(new, inside * 1.4 * math.exp(-t0 / 0.28), 0) + bump(g.edge, 0.055) * rim)
        if red:
            hold = ~gone & ((g.plate * 5 + i * 3) % 4 == 0)
            add(out, hold * inside * red * math.exp(-a / 0.19), RED)


def roof_goes(q, m, r):
    """Bars 146-148. The brightest bars of the song, and it is not our light: with the first beat of every bar one plate is torn off, and behind it
    is the sky, ice blue. It jumps to white on the kick. What still holds is red and beats with the growl."""
    b, i = inbar(m)
    if b == 146:
        r.strobe = True
        slam(m, r, q.beat * BEAT, 0.12)
        for g, out in surfaces(r):                                                   # and the light stays: white, ice, blue, night
            out += SKY(g.dark + 1.35 * math.exp(-(q.beat % 2) * BEAT / (0.6 if q.beat < 2 else 0.3)))
    big = math.exp(-half(m)[1] / 0.3)
    roof(m, r, 0.72, 0.8 * big, 0.6 + 0.4 * big, 0.6)
    fire_bed(m, r, lambda bar, h: [tuple(PLATE_XZ[PLATE_ORDER[(bar - 146) % 15]])], 0.2, 0.7, 0.9)
    s, on = chop(m)
    if r.strobe and on and q.beat > 1:
        for g, out in surfaces(r):
            out += COLD * (((g.plate * 7 + s * 4) % 5 == 0) * 0.95)[..., None]
    hit = snare_walls(m, r, WHITE, 0.9)
    n, ka, _ = m.last("kick", 0.8)
    heads(r, booth=((np.arange(8) % 2 == n % 2) | (b == 146)) * fall(ka, 0.8), mid=hit, at=ONE, paint="blue", wash="white", prism=b == 146, spin=0.3)


def eye_of_it(q, m, r):
    """Bars 148.75-149 and 156.75-157: the gate, the last times. No lamp, no radar, nothing of ours is left: only the holes, night blue, with
    stars in them, and something that passes above, slowly, and doesn't look down any more."""
    t = q.beat * BEAT
    way = 1 if m.bar < 153 else -1
    roof(m, r, 0.5 * rise((q.beat - 0.3) / 0.3) + 0.5 * math.exp(-t / 0.15), 0, 0.5 * math.exp(-t / 0.4) + 0.1, 0)
    z = 5 - way * 5.2 + way * q.beat * 2.1
    for g, out in surfaces(r):
        out *= (1 - 0.95 * np.clip(1.5 - np.abs(g.z - z) / 0.9, 0, 1))[..., None]
    if "ceiling" in r.want:
        add(r.ceiling, stars(m) * (OPENS[CEIL.plate] <= inbar(m)[0]) * rise(q.beat - 0.5), COLD)
        add(r.ceiling, WALLS * m.hit("snare", 0.06, 0.4) * 0.4, RED)
    if "triangle" in r.want:
        add(r.triangle, 0.8 * (CORNER < 0.08) * fall(m.last("vocal")[1], 0.9), COLD)
    heads(r, at=FLANKS, paint="blue")


def stars(m, many=70):
    j = np.arange(many)
    return specks(rnd(j, 11) * 7.99, (rnd(j, 12) * 2 - 1) * 1.63, (0.35 + 0.65 * rnd(j, 13)) * (0.7 + 0.3 * np.sin(m.pos * (1 + 2 * rnd(j, 14)) + 6 * rnd(j, 15))), 0)


def lightning(q, m, r):
    """Bars 150-152. The storm comes in: the kick is thunder behind all the holes, the snare a bolt that jumps from row to row down the room,
    never twice the same way."""
    b, i = inbar(m)
    big = m.hit("kick", 0.2, 0.8)
    roof(m, r, 0.62, 0.75 * big, 0.55 + 0.4 * big, 0.55)
    n, a, v = m.last("snare", 0.5)
    if "ceiling" in r.want:
        path = np.cumsum((rnd(np.arange(8), n) - 0.5) * 1.1) + (rnd(n, 50) - 0.5) * 1.6
        path = np.abs((path + 1.5) % 6 - 3) - 1.5                                    # stays in the room
        lean = np.roll(path, -1) - path
        lean[-1] = 0
        bolt = np.maximum(bump(X - path[:, None], 0.05), (np.abs(X - path[:, None] - lean[:, None] / 4) < np.abs(lean[:, None] / 4) + 0.03) * 0.75)
        add(r.ceiling, bolt * fall(a, 0.2) * v * 1.3, COLD * 0.5 + 0.5 * WHITE)
    if "triangle" in r.want:
        jag = (np.arange(len(TRI_RING)) // 34 * 7 + n * 5) % 8 == 0
        add(r.triangle, jag * fall(a, 0.22) * v, WHITE)
    k, ka, _ = m.last("kick", 0.8)
    heads(r, booth=((np.arange(8) < 4) == (k % 2 == 0)) * fall(ka, 0.6), mid=(np.arange(4) == n % 4) * fall(a, 0.2), at=FLANKS, paint="blue", wash="white")


def hold_on(q, m, r):
    """Bar 153, the thin bar. The sky breathes in: from both ends of the room its light draws together over the crowd, beat by beat."""
    x = 1 - q.beat / 4
    roof(m, r, 0.36, 0, 0.55, 0)
    for g, out in surfaces(r):
        d = np.abs(g.d - 0.4 - 3.4 * x)
        out += SKY((OPENS[g.plate] <= 153) * np.clip(1.4 - d / 0.5, 0, 1) * 0.95)
        add(out, bump(g.edge, 0.06) * np.clip(1.4 - d / 0.5, 0, 1), COLD)
    hit = snare_walls(m, r, WHITE, 0.8)
    if "triangle" in r.want:
        add(r.triangle, panel(m, 0.3, 9, 0.04) * 0.8, WHITE)
    heads(r, mid=hit * np.array([1, 0, 0, 1]), at=STAIRS, paint="blue")


def fire_and_ice(q, m, r):
    """Bars 154-156. More sky than roof. They fight: the kick is the sky, the snare the fire on what is left, and the growl is the wind, a front of
    light that goes round the room, one push with each note."""
    big = m.hit("kick", 0.18, 0.8)
    snare = math.exp(-(m.beat % 2 - 1) * BEAT / 0.13) if m.beat % 2 >= 0.999 else 0
    i, a = growl(m)
    roof(m, r, 0.5, 0.85 * big, 0.5 + 0.4 * snare, 0)
    turn = (i - 1 + min(1, a / 0.1)) * 0.11
    for g, out in surfaces(r):
        gone = OPENS[g.plate] <= inbar(m)[0]
        out += FIRE(~gone * np.clip(g.edge / 0.07, 0, 1) * 0.95 * snare)
        out += SKY(gone * np.exp(-((turn - g.turn) % 0.5) * 9) * 0.95)
    if "ceiling" in r.want:
        add(r.ceiling, WALLS * snare, SODIUM)
    k, ka, _ = m.last("kick", 0.8)
    n = m.last("snare", 0.5)[0]
    heads(r, booth=(np.arange(8) // 2 == [0, 3, 1, 2][k % 4]) * fall(ka, 0.55), mid=snare * (np.arange(4) % 2 == n % 2), at=STAIRS, paint="blue", wash="orange")


def open_sky(q, m, r):
    """Bars 158-160: the last three plates, and everything this song has got: the bombs, now in white and blue, from wall to wall; and in the last
    bar the snare roll, flat out. With the last plate the ceiling of this basement does not exist."""
    b, i = inbar(m)
    r.strobe = b == 160 or i >= 12 and b == 159
    big = m.hit("kick", 0.24, 0.8)
    roof(m, r, 0.72 if b < 160 else 0.85 + 0.2 * q.beat / 12, 0.8 * big, 0.55 + 0.4 * big if b < 160 else 0.3, 0.7 if b < 160 else 0)
    n, ka, _ = m.last("kick", 0.8)
    x, z = ((0, 8.2), (0, 1.8), (-1.5, 5), (1.5, 5), (0, 5), (0, 5))[int(q.beat / 2) % 6]
    ring = q.beat % 2 * BEAT
    for g, out in surfaces(r):
        out += SKY(shock(g, x, z, ring, 0.3, 0.6, 11))
    s, on = chop(m)
    if r.strobe and on:
        for g, out in surfaces(r):
            part = (np.floor(g.turn * 6).astype(int) + s) % 3 == 0 if b == 159 or i < 4 else (g.plate * 7 + s) % 2 == 0 if i < 10 else g.edge > -1
            out += WHITE * (part * 0.95)[..., None]
    hit = snare_walls(m, r, WHITE, 0.9)
    heads(r, booth=fall(ka, 0.6) * ((np.arange(8) + n) % 2 == 0 if b < 160 else 1), mid=hit, at=FLANKS, paint="blue", wash="white")


# ── after it ──

def silence(q, m, r):
    """Bars 161-168. Three last thunders, each further away. Then there is no ceiling, only night: stars, the glow in the edges dies,
    and one pale beam stands in the crowd until the reverb is gone."""
    t = q.beat * BEAT
    n, ka, kv = m.last("kick")
    away = math.exp(-t / 0.5) if t < 1.5 else 0
    out_ = 1 - rise((q.bar - 2) / 5.5)
    for g, out in surfaces(r):
        deep = 0.7 + 0.3 * np.sin(g.x * 1.6 + m.beat * 0.12) * np.sin(g.z * 1.1 - m.beat * 0.09)
        out += SKY(np.clip(0.46 * deep * (0.35 + 0.65 * out_) * (1 - rise((q.bar - 5) / 3)) + 0.8 * away * m.hit("kick", 0.2), 0, 1.4))
        out += FIRE(bump(g.edge, 0.05) * 0.62 * fall(t, 7.0))
    if "ceiling" in r.want:
        add(r.ceiling, stars(m) * rise(q.beat / 4 - 0.6) * 0.8, COLD)
    if "triangle" in r.want:
        add(r.triangle, 0.8 * (CORNER < 0.08) * fall(m.last("vocal")[1], 0.6) * 0.8, COLD)
    heads(r, booth=fall(t, 1.2) * 0.8 * (q.beat < 4), mid=np.array([0, 1, 0, 0]) * 0.34 * rise(q.beat / 4 - 1) * (1 - rise((q.bar - 6) / 2)), at=FLANKS, front=[(0.0, 0, 5.5)] * 4,
          paint="blue", wash="cyan")


def still_there(q, m, r):
    """Bars 169-176. The stars go out one by one. When it is black, the radar on the booth, which should be dead, turns once more. Something answers."""
    j = np.arange(70)
    if "ceiling" in r.want and q.bar < 3:
        gone = q.bar / 2.0 > rnd(j, 30)
        add(r.ceiling, specks(rnd(j, 11) * 7.99, (rnd(j, 12) * 2 - 1) * 1.63, ~gone * (0.35 + 0.65 * rnd(j, 13)) * 0.8, 0), COLD)
    if "triangle" in r.want and 2.2 < q.bar < 5:
        turn = (q.bar - 2.2) / 1.5
        late = turn - (SIGN.turn + 0.5) % 1
        add(r.triangle, np.where((late > 0) & (turn < 1.02), (late < 0.02) * 0.7 + 0.25 * np.exp(-late * 7), 0) * (turn < 1), PHOSPHOR)
        seen = (q.bar - 2.95) * 4 * BEAT                                             # at the tip, toward us
        add(r.triangle, (TRI_TIP > 0.93) * fall(seen, 2.2) * 0.9, RED)
    heads(r, at=WALK, paint="blue")


CUT = 36 + (58.660 - 35 * 4 * BEAT) / (4 * BEAT)                                     # the two edits that are off the grid
CUT_2 = 120 + (197.700 - 119 * 4 * BEAT) / (4 * BEAT)

SCENES = [
    # intro: the bunker                   # groove A: the walk                    # build: it takes away
    (-9, far_off), (3, radar_on), (9, contact), (15, overhead),
    (17, it_walks), (24, shout), (25, march), (29, it_runs), (32, void),
    (33, ceiling_comes_down), (CUT, cut), (37, target),
    # drop 1: bombs, in fours; the power goes on beat 4
    (38, first_bomb), (39, bombs), (40.75, power_cut), (42, bombs), (45, slow_shock), (46, quake), (48.75, lamp_back), (50, carpet),
    (53, alarm), (60, bulb_words), (61, power_on),
    # drop 1B: short circuit
    (62, short_circuit), (64.75, one_tube), (66, half_lines), (69, bulkhead), (72.75, two_eyes), (74, short_circuit),
    # the hole, and the sky through it
    (77, embers), (78, hole),
    (85, moonlight), (89, jammed), (93, shadow), (99, overhead_again),
    (101, it_looks_in), (108, broken_shout), (109, two_of_them), (113, it_bends), (116, lies_down),
    (117, rows_die), (CUT_2, cut), (121, target_again),
    # drop 2: it comes through
    (122, second_bomb), (124, burning_cracks), (124.75, lamp_dies), (126, burning_cracks), (129, hangs), (130, plates_fall), (132.75, it_searches), (134, carpet_again),
    (137, way_out), (144, shut_in), (145, last_fuse),
    # drop 2B: the roof goes, one plate in every bar
    (146, roof_goes), (148.75, eye_of_it), (150, lightning), (153, hold_on), (154, fire_and_ice), (156.75, eye_of_it), (158, open_sky),
    (161, silence), (169, still_there),
]


# ── the LED screen: the bunker's viewing slit, drawn in bunker_buster_screen.py ──
SCREEN = True
from . import bunker_buster_screen  # noqa: E402 - it uses everything above


def _with_screen(scene):
    def play(q, m, r):
        scene(q, m, r)
        if "movers" in r.want:
            bunker_buster_screen.give_way(scene.__name__, m, r.heads)
        if "screen" in r.want:
            bunker_buster_screen.draw(scene.__name__, q, m, r)
    play.__name__ = scene.__name__
    return play


SCENES = [(bar, _with_screen(scene)) for bar, scene in SCENES]
