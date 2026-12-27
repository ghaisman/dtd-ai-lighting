"""Bunker Buster VIP on the LED screen: the bunker's viewing slit, a gap in thick concrete with dirty glass in it.

At first there is only the glass: the lamp swings in it, the radar writes on it. Then something passes outside, and it is never
seen whole: a leg, a flank, a light that turns and looks in. Every bomb breaks concrete out of the frame and leaves a star in
the glass, at the bar in which the ceiling cracks too, and nothing of it ever heals (STARS, BREAKS). So the slit earns its size:
30 pixels high in the intro, all 64 when the roof has gone. Then there is no slit, and we are above the clouds.

Who is who: the KICK is outside (steps, bombs, thunder), the GROWL is the red light on the concrete, the SNARE the cold light in the
glass, the RADAR writes on the glass in phosphor. The voice stays with the triangle.
What is far from the booth on the ceiling is far from the slit outside: a step at the back of the room is a small leg on the horizon.
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import NamedTuple

import numpy as np
from PIL import Image, ImageDraw

from .. import screen as S
from ..colors import WHITE
from . import bunker_buster as B
from .bunker_buster import BEAT, COLD, FROST, PHOSPHOR, RED, SODIUM, TUNGSTEN, ago, fall, growl, half, heading, inbar, rise, rnd

W, H, X, Y = S.W, S.H, S.X, S.Y
X1, Y1 = X[0], Y[:, 0]
exp = math.exp


def _quick(ramp):
    """A ramp of the show for whole pictures: the same colours, looked up faster."""
    table = ramp(np.linspace(0, 1.4, 512)).astype(np.float32)
    return lambda heat: table.take((np.clip(heat, 0, 1.4) * np.float32(511 / 1.4)).astype(np.int32), 0)


FIRE, SKY = _quick(B.FIRE), _quick(B.SKY)


def sx(x):
    """Where something at x metres on the ceiling lies on the screen."""
    return -154.0 * x


# ── things with a surface: light from the side shows what they are made of ───────────────────────────────────────────

class Relief:
    """A wall made of heights (pixels). lit() is what one lamp makes of it."""

    def __init__(self, h, albedo):
        self.a = albedo.astype(np.float32)
        self.nx = (-np.gradient(h, axis=1) * albedo).astype(np.float32)
        self.ny = (np.gradient(h, axis=0) * albedo).astype(np.float32)

    def lit(self, x, y, reach=110.0, high=26.0, at=0):
        """A lamp at (x, y), `high` pixels in front of the wall: the lower, the rougher it looks. at: which part of a long wall we see."""
        c = slice(at, at + W)
        x, y = float(x), float(y)
        dx = x - X
        far = 1 / np.sqrt(dx * dx + high * high + 60)
        shade = self.a[:, c] * (high * far) + self.nx[:, c] * (dx * far) + self.ny[:, c] * ((y - Y) * far)
        return np.clip(shade, 0, 1.6) * (1 / (1 + np.square(dx / reach)))


def _concrete():
    """Cast between planks: seams, the round holes of the ties, bubbles, stains that ran down."""
    r = np.random.default_rng(5)
    h = 2.6 * (S.noise(X / 46, Y / 15, 0, 3) - .5) * 2 + 1.3 * S.noise(X / 60, Y / 2.6, 0, 8) + .9 * S.noise(X / 9, Y / 7, 0, 9)
    h = np.array(S.full(h))
    for y, step in ((24, 1.5), (13.5, -1.2), (-13.5, 1.4), (-24, -1.6)):
        h += step * np.clip((Y - y + 1.2 * np.sin(X / 70 + y)) / 1.5, -.5, .5) - 1.8 * np.exp(-np.square((Y - y + 1.2 * np.sin(X / 70 + y)) / 1.1))
    for x in range(-228, 256, 76):
        for y in (22, -21):
            h -= 5.0 * np.clip((5.4 - np.hypot(X - x - (y > 0) * 38, Y - y)) / 2.2, 0, 1)
    for x, y, q in zip((r.random(60) - .5) * W, (r.random(60) - .5) * H, r.random(60)):
        h -= 1.6 * np.clip((1.2 + 1.9 * q - np.hypot(X - x, Y - y)), 0, 1.4)
    stain = S.full(S.noise(X / 11, Y / 90, 0, 21)) * .55 + S.full(S.noise(X / 40, Y / 20, 0, 22)) * .45
    return Relief(h, .55 + .6 * stain)


LONG = 1536


def _flank():
    """What walks by outside: plates over plates, ribs, pipes, a hatch. 1536 pixels, and then it starts again."""
    r = np.random.default_rng(12)
    x, y = np.arange(LONG, dtype=np.float32)[None], Y
    h = np.zeros((H, LONG), np.float32) + 1.5 * np.sin(x * 2 * np.pi / LONG * 9 + 2 * np.sin(y / 20))
    glow = np.zeros((H, LONG), np.float32)
    at, k = 0, 0
    while at < LONG - 60:
        w = int(90 + r.random() * 120) if at < LONG - 260 else LONG - at
        inside = (x >= at) & (x < at + w)
        lean = (r.random() - .5) * .8
        u = (x - at - lean * y) % LONG
        h += np.where(inside, 0, 0) + 5.5 * np.clip(u / 3, 0, 1) * (u < w) * (1 - .6 * u / w)            # each plate rises at its front edge and dives under the next
        glow += np.exp(-np.square((u - w + 4) / 3.2)) * (k % 2 == 0)
        kind, m = k % 5, u - w / 2
        if kind == 0:                                                                     # ribs
            h += 2.8 * np.clip(np.sin(u * 2 * np.pi / 13) * 2.5, 0, 1) * (np.abs(m) < w * .3) * (np.abs(y + 2) < 22)
        elif kind == 1:                                                                   # a round hatch, larger than the slit
            d = np.hypot(m, y * 1.0 + 3)
            h += 4 * np.clip((25 - d) / 2.5, 0, 1) - 6 * np.exp(-np.square((d - 17) / 1.8))
            glow += 1.3 * np.exp(-np.square((d - 17) / 1.8))
        elif kind == 2:                                                                   # pipes
            for py in (14, 1, -15):
                h += 5 * np.sqrt(np.clip(1 - np.square((y - py - 2 * np.sin(u / 30)) / 5.2), 0, 1)) * (u > 8) * (u < w - 8)
        elif kind == 3:                                                                   # one plate on top of another
            h += 5 * np.clip((w * .33 - np.abs(m + .4 * y)) / 2.5, 0, 1) * np.clip((21 - np.abs(y - 3)) / 2.5, 0, 1)
        else:                                                                             # slats
            h += 3.5 * (((y + 40 + .15 * m) / 11) % 1) * (np.abs(m) < w * .36)
            glow += .5 * (((y + 40 + .15 * m) / 11) % 1 < .22) * (np.abs(m) < w * .34)
        for ry in (27, 9, -9, -27):                                                       # bolts along the edge
            h += 2.6 * np.clip(3.4 - np.hypot(u - 11, y - ry), 0, 1.6)
        at, k = at + w, k + 1
    dirt = .6 + .5 * np.concatenate([S.full(S.noise(X / 30, Y / 12, i, 31)) for i in range(LONG // W)], 1)
    twice = lambda a: np.concatenate([a, a[:, :W]], 1)  # noqa: E731
    out = Relief(twice(h), twice(dirt))
    out.glow = twice(np.clip(glow, 0, 1)).astype(np.float32)
    return out


WALL, FLANK = _concrete(), _flank()


# ── the slit: every bomb breaks pieces out of its frame ──────────────────────────────────────────────────────────────

# bar, where, how many pieces
BREAKS = ((32, 40, 1), (38, 0, 4), (39, -77, 1), (39.5, 92, 1), (40, 154, 1), (40.5, -139, 1), (42, 0, 1), (43, 231, 1), (43, -231, 1), (44, -123, 1), (46, 20, 2), (50, -190, 1),
          (51, 170, 1), (52.75, 0, 1), (62, 90, 2), (69, -210, 1), (74, -70, 2), (76.5, 210, 1),
          (105, 0, 1), (109, -150, 1), (113, 120, 1), (122, 0, 5), (126, -230, 1), (128, 110, 1), (130, -60, 1), (134, -200, 1), (136.5, 60, 1)) \
    + tuple((146 + k, (0, -190, 180, -90, 100, -240, 240, 20, -140, 150, -40, 210, -210, 70, -120)[k], 7 if k == 0 else 2) for k in range(14)) + ((160, 0, 99),)
EMBER = RED * .55 + SODIUM * .6
BASE = (214.0, 13.5)                                                                      # half its width and height when it was built
_PIECE, _EDGE, _MIDDLE = S.shards(100, 7, 1.0)


def _order():
    """Which pieces go with which bomb: the nearest ones that still hold, but only from the edge of the gap outward."""
    left, out = set(range(len(_MIDDLE))), []
    teeth = [p for p, (x, y) in enumerate(_MIDDLE) if abs(x) < BASE[0] - 6 and abs(y) < BASE[1] - 4]        # the gap goes through them: what is left of them holds longest
    left -= set(teeth)
    hole = list(teeth)
    for bar, x, n in BREAKS:
        now = [p for p in teeth if bar >= 146 and abs(_MIDDLE[p][0] - x) < 90]
        n += len(now)
        while len(now) < n and left:
            loose = [p for p in left if any(np.hypot(*(_MIDDLE[p] - _MIDDLE[g])) < 34 for g in hole)] or list(left)
            p = min(loose, key=lambda p: abs(_MIDDLE[p][0] - x) * .35 + abs(_MIDDLE[p][1]) * .9)
            left.discard(p)
            hole.append(p)
            now.append(p)
        out.append(now)
    return out


GOES = _order()


class Slit(NamedTuple):
    open: np.ndarray            # 1 where one sees through
    at: np.ndarray              # which pixels are concrete
    flat: tuple                 # the thickness of the wall round the gap (how near, which way it faces: up, right, which pixels), then the surface of all of `at`


@lru_cache(maxsize=60)
def slit(k):
    """After the first k of BREAKS."""
    wob = 1.6 * S.noise(X / 13, np.zeros((1, 1)), 0, 41) - .8
    see = (np.abs(X) < BASE[0] + 5 * (S.noise(np.zeros((1, 1)), Y / 6, 0, 42) - .5)) & (np.abs(Y) < BASE[1] + wob)
    for gone in GOES[:k]:
        see = see | np.isin(_PIECE, gone)
    see = np.pad(see.astype(np.float32), 8, mode="edge" if k >= len(GOES) else "constant")
    near = see.copy()
    for step in range(1, 7):
        grown = np.maximum.reduce([np.roll(see, s, a) for s, a in ((step, 0), (-step, 0), (step, 1), (-step, 1))] + [np.roll(np.roll(see, int(step * .7) * i, 0), int(step * .7) * j, 1) for i in (1, -1) for j in (1, -1)])
        near = np.maximum(near, grown * (1 - step / 7.5))
    soft = S.blur(np.pad(see, 0), 3)
    gy, gx = np.gradient(soft)
    n = np.sqrt(gx * gx + gy * gy) + 1e-3
    cut = (slice(8, 8 + H), slice(8, 8 + W))
    see, rim, up, side = (a.astype(np.float32) for a in (S.blur(see, 1)[cut], (near * (1 - see))[cut], (-gy / n)[cut], (gx / n)[cut]))
    at = np.flatnonzero(see < .999)
    edge = at[rim.take(at) > 0]
    return Slit(see, at, tuple(a.take(edge) for a in (rim, up, side)) + (edge,) + tuple(a.take(at) for a in (WALL.a, WALL.nx, WALL.ny)))


# ── the glass: a star for every bomb, at the bar the ceiling cracks. They stay ───────────────────────────────────────

# bar, x, y, how far, rays
STARS = ((38, 0, 3, 130, 9), (39.5, 92, -7, 80, 6), (40.5, -139, 8, 90, 6), (43, 226, -4, 110, 6), (46, -60, 14, 120, 6), (50, -210, -8, 130, 6), (52.75, 150, 10, 120, 7),
         (62, 20, -12, 190, 8), (74, -170, 14, 140, 6), (109, 196, -14, 150, 6), (113, -96, 6, 170, 7), (122, 0, 0, 330, 10), (130, 130, -8, 180, 6))
GLASS_GOES = 146


@lru_cache(maxsize=32)
def _star(i):
    """One star: (lines, their direction as cos and sin of twice the angle, number of each piece, way from its middle)."""
    _, x, y, reach, rays = STARS[i]
    r = np.random.default_rng(100 + i)
    q, n = 3, 9
    a = (np.arange(rays) + .75 * r.random(rays)) / rays * 2 * np.pi
    a = np.arctan2(np.sin(a) * .6, np.cos(a))                                             # the screen is a slit: they run along it
    dist = reach * (np.arange(n + 1) / n) ** 1.35 * (.5 + .5 * r.random(rays))[:, None]
    turn = a[:, None] + np.cumsum((r.random((rays, n + 1)) - .5) * np.linspace(.34, .1, n + 1), 1)
    px, py = (x + np.cos(turn) * dist + W / 2) * q, (H / 2 - y - np.sin(turn) * dist) * q
    line, way, cell = Image.new("L", (W * q, H * q)), Image.new("L", (W, H)), Image.new("L", (W, H))
    dl, dw, dc = ImageDraw.Draw(line), ImageDraw.Draw(way), ImageDraw.Draw(cell)

    def crack(p, wide, light):
        angle = math.atan2(p[0][1] - p[-1][1], p[-1][0] - p[0][0]) % math.pi
        dl.line(p, fill=int(light), width=max(2, round(wide * q)))
        dw.line([(u / q, v / q) for u, v in p], fill=int(angle / math.pi * 255), width=4)
    for k in range(rays):
        o = (k + 1) % rays
        for j, (s, e) in enumerate(((0, 3), (3, 6), (6, 9))):
            dc.polygon([(px[k, d] / q, py[k, d] / q) for d in range(s, e + 1)] + [(px[o, d] / q, py[o, d] / q) for d in range(e, s - 1, -1)], fill=1 + k * 3 + j)
    for k in range(rays):
        o = (k + 1) % rays
        for j in range(n):
            f = j / n
            crack([(px[k, j], py[k, j]), (px[k, j + 1], py[k, j + 1])], 2.7 - 1.5 * f, (90 + 165 * r.random()) if j > 1 else 255)
            if j in (2, 3) and r.random() < .55 and (turn[o, j] - turn[k, j]) % (2 * np.pi) < 1.5:
                crack([(px[k, j], py[k, j]), (px[o, j], py[o, j])], 1.5, 90 + 140 * r.random())
            if j in (4, 6) and r.random() < .5:                                           # a twig
                b, far_ = turn[k, j] + (.5 + .5 * r.random()) * (1 if r.random() < .5 else -1), reach * (.12 + .15 * r.random()) * q
                crack([(px[k, j], py[k, j]), (px[k, j] + math.cos(b) * far_, py[k, j] - math.sin(b) * far_)], 1.4, 80 + 120 * r.random())
    dl.ellipse([(x + W / 2 - 3) * q, (H / 2 - y - 3) * q, (x + W / 2 + 3) * q, (H / 2 - y + 3) * q], fill=255)
    lines = np.asarray(line.resize((W, H), Image.BOX), np.float32) / 255
    two = np.asarray(way, np.float32) / 255 * 2 * np.pi
    return lines, np.cos(two), np.sin(two), np.asarray(cell, np.int32), np.hypot(X - x, Y - y).astype(np.float32)


class Glass(NamedTuple):
    lines: np.ndarray
    c: np.ndarray
    s: np.ndarray
    piece: np.ndarray           # chance of each piece, 0..1
    bent: np.ndarray            # which pixel one sees through each pixel
    at: np.ndarray              # which pixels have a crack


@lru_cache(maxsize=32)
def glass(k):
    lines, c, s, piece = S.field(), S.field(1), S.field(), S.field()
    dx, dy = S.field(), S.field()
    for i in range(k):
        a, ca, sa, cell, d = _star(i)
        c, s, lines = np.where(a > lines, ca, c), np.where(a > lines, sa, s), np.maximum(lines * .87, a)
        mine = (cell > 0) & ((piece == 0) | (d < STARS[i][3] * .4))                       # the newest star breaks the old pieces only near its middle
        much = 1.2 + 4 * np.exp(-d / (STARS[i][3] * .3))
        dx, dy = np.where(mine, (rnd(cell, i) - .5) * 2 * much, dx), np.where(mine, (rnd(cell, i + 50) - .5) * 1.0 * much, dy)
        piece = np.where(mine, .001 + .998 * rnd(cell, i + 90), piece)
    col = np.clip(np.arange(W)[None] + np.round(dx), 0, W - 1).astype(np.int32)
    row = np.clip(np.arange(H)[:, None] + np.round(dy), 0, H - 1).astype(np.int32)
    return Glass(lines.astype(np.float32), c.astype(np.float32), s.astype(np.float32), piece.astype(np.float32), row * W + col, np.flatnonzero(lines > .05))


_BREAK_AT, _STAR_AT = np.array([b[0] for b in BREAKS]), np.array([s[0] for s in STARS])
DIRT = np.clip(S.full(S.noise((X + .25 * Y1[:, None] ** 2 / 4) / 24, (Y + X / 9) / 5, 0, 51)) * 1.5 - .45, 0, 1) * .8 + .2 * S.noise(X / 5, Y / 4, 0, 52)      # wiped once, with a sleeve


# ── what is outside ──────────────────────────────────────────────────────────────────────────────────────────────────

def _long_clouds(n=1024, seed=60, wide=95.0, high=24.0):
    x = np.arange(n + 160, dtype=np.float32)[None]
    c = sum(np.concatenate([S.noise(x[:, i:i + W] / wide * 2 ** k + 3 * k, Y / high * 2 ** k, 0, seed + k) for i in range(0, x.shape[1], W)], 1) * .5 ** k for k in range(4)) / 1.875
    f = np.linspace(0, 1, 160)[None]
    c[:, :160] = c[:, :160] * f + c[:, n:n + 160] * (1 - f)
    c = c[:, :n]
    return np.concatenate([c, c[:, :W]], 1).astype(np.float32)


CLOUD = _long_clouds()
SMOKE = _long_clouds(1024, 70, 42.0, 17.0)
FLAME = np.clip((SMOKE - .3) * 2.3, 0, 1.15)                                              # the same smoke, burning
LINING = np.clip((CLOUD - np.concatenate([np.repeat(CLOUD[:1], 5, 0), CLOUD[:-5]])) * 5 + .15, 0, 1) * np.clip(CLOUD * 2.4 - .75, 0, 1)          # their upper edges in the moonlight: silver


@lru_cache(maxsize=4)
def land(broken=0):
    """Hills, and a power line for scale: the smallest things out there are 25 metres high. Broken: 1 trampled, 2 gone."""
    q = 3
    img = Image.new("L", (W * q, H * q))
    d = ImageDraw.Draw(img)
    x = np.arange(0, W + 8, 8)
    y = -8 + 5 * S.noise((x[None] - 256.0).astype(np.float32) / 80, np.zeros((1, 1)), 0, 33)[0]
    at = lambda px, py: ((px + W / 2) * q, (H / 2 - py) * q)  # noqa: E731
    d.polygon([at(a - 256, b) for a, b in zip(x, y)] + [at(260, -40), at(-256, -40)], fill=255)
    tops = []
    for k, px in enumerate((-226, -138, -52, 36, 124, 212)):
        foot = float(np.interp(px + 256, x, y))
        lean = (0, 0, 0, 0, 0, 0)[k] if not broken else (.15, 1.2, -.3, 1.4, -1.25, .5)[k]
        if broken == 2 and k in (1, 3, 4):
            continue
        c, s = math.cos(lean), math.sin(lean)
        turn = lambda u, v: at(px + u * c + v * s, foot - 1 + v * c - u * s)  # noqa: E731, B023
        d.line([turn(-3.5, 0), turn(0, 18)], fill=255, width=6)
        d.line([turn(3.5, 0), turn(0, 18)], fill=255, width=6)
        for v, u in ((11, 7), (16, 5)):
            d.line([turn(-u, v), turn(u, v)], fill=255, width=6)
        tops.append((px + 14 * s, foot - 1 + 14 * c))
    if not broken:
        for (a, b), (e, f) in zip(tops, tops[1:]):
            u = np.linspace(0, 1, 9)
            d.line([at(a + (e - a) * t, b + (f - b) * t - 5 * 4 * t * (1 - t)) for t in u], fill=150, width=3)
    return np.asarray(img.resize((W, H), Image.BOX), np.float32) / 255


LIGHTS = ((-190, 1.0), (-152, .7), (-94, .9), (-30, .75), (8, 1.0), (76, .8), (110, 1.0), (166, .7), (204, .9))        # people live there


def mix(out, color, mask):
    out += (np.asarray(color, np.float32) - out) * mask[..., None]


def haze(color, level, y0=-7.0, high=13.0):
    """A glow behind the horizon."""
    return S.tint(np.exp(-np.maximum(0, Y - y0) / high) * level, color)


def far_lights(out, level=1.0, dead=()):
    for k, (x, v) in enumerate(LIGHTS):
        if k in dead:
            continue
        c = slice(max(0, int(x + 256 - 16)), int(x + 256 + 17))
        d = np.hypot(X[:, c] - x, Y + 4.5 - (k * 5) % 3)
        out[:, c] += ((np.clip(2.8 - d, 0, 1) + .22 * np.exp(-d / 3.5) * np.clip((15 - d) / 8, 0, 1)) * v * level)[..., None] * (TUNGSTEN + .06)


def spot(out, x, y, r, heat, flat=.6):
    """Fire somewhere, drawn only where it is; it covers what is behind it."""
    x, y, r = float(x), float(y), float(r)
    a, b = max(0, int(x + 256 - 2 * r)), min(W, int(x + 257 + 2 * r))
    if a < b and heat > .02:
        d = np.square((X[:, a:b] - x) / r) + np.square((Y - y) / (r * flat))
        k = np.clip(1 - d / 4, 0, 1) ** 2 * float(heat)
        out[:, a:b] = out[:, a:b] * (1 - np.clip(k * 1.6, 0, 1))[..., None] + FIRE(k * (.55 + .6 * FLAME[:, a:b]))


def near(z):
    """How large something is that stands z metres from the booth."""
    return 2.15 / max(1.25, z)


def leg(out, x, sole, w, front=None, rim=None, air=None, lean=0.0, side=0.0):
    """One leg, about w pixels to each side of its middle, standing on `sole` (y); up there it doesn't end. A column that gets heavier upward, in
    rings, on a broad foot, and beside it a thin shaft that carries it.
    front: light that falls on it from us, rim: light behind it that runs round its edges, side -1..1: mostly on that side, air: the haze in front of it."""
    x, sole, w = float(x), float(sole), float(w)
    a, b = max(0, int(x + 256 - 1.6 * w - 64 * abs(lean) - 2)), min(W, int(x + 256 + 1.6 * w + 64 * abs(lean) + 3))
    if a >= b or sole > 32:
        return
    s = ((Y1 - sole) / w).astype(np.float32)
    f = ((s - .32) / .95) % 1
    column = .7 + .3 * np.clip((s - .32) / 2.5, 0, 1) + .07 * (1 - f) ** 2
    hw = (np.where(s < .22, 1.14 - .2 * np.clip(s / .22, 0, 1) ** 2, np.where(s < .32, .62, column)) * w)[:, None]
    row = np.where(s < .22, .8, np.where(s < .32, .2, np.where(f < .1, 1.3, np.where(f > .92, .18, .85 - .5 * f))))
    at = X[:, a:b] - x - lean * (Y - sole)
    e = hw - np.abs(at)
    way = -1 if x > 0 else 1
    e2 = np.where(s > .2, .13, -1)[:, None] * w - np.abs(at - way * w * (1.24 + .1 * np.clip(s[:, None], 0, 3)))
    main = e > e2
    e = np.where(main, e, e2)
    mask = (np.clip(e + .5, 0, 1) * np.clip(s[:, None] * w + .5, 0, 1)).astype(np.float32)
    c = np.zeros(mask.shape + (3,), np.float32)
    if air is not None:
        c += air
    if front is not None:
        u = at / hw
        c += ((1.05 - np.minimum(1, u * u)) * row[:, None]).astype(np.float32)[..., None] * np.asarray(front, np.float32)
    if rim is not None:
        c += (np.clip(1 - e / max(3.0, .1 * w), 0, 1) * np.where(main, 1.0, .45) * np.clip(.62 + np.sign(at) * side, 0, 1) * np.clip(row, .35, 1)[:, None]).astype(np.float32)[..., None] * np.asarray(rim, np.float32)
    out[:, a:b] += (c - out[:, a:b]) * mask[..., None]


def place(x, z):
    """(x, sole, half width) on the screen for a foot at ceiling place (x, z)."""
    n = near(z)
    return sx(x) * (.55 + .75 * n), -4 - 19 * n, 58 * n


def by(way, sides=.62):
    """The show's walks as steps() wants them: left foot, right foot."""
    return lambda n, at: [(lambda x, z: (x + (sides if n % 2 else -sides), z))(*way(at % 4, int(at // 4) + 1))]


def steps(m, where, least=0.0, before=.24, stay=.5, away=.4, big=1.0):
    """The legs of what walks to the kick, as (x, sole, w, seconds since it came down), the far ones first: each is seen coming down before its
    kick, stands, and is lifted again. where(number, beat): the places on the ceiling it steps on."""
    t, v = m.tune.lanes["kick"]
    a, b = np.searchsorted(t, (m.pos - stay - away, m.pos + before))
    found = []
    for n in range(a, b):
        if v[n] < least:
            continue
        since = m.pos - t[n]
        for x, z in where(n, t[n] / BEAT + 1e-3):
            px, sole, w = place(x, z)
            up = (min(1.0, -since / before) ** .8 if since < 0 else rise((since - stay) / away) ** 1.5) * (32 - sole + 6)
            found.append((float(px), float(sole + up), float(w * big), float(since)))
    return sorted(found, key=lambda f: f[2])


def burst(out, x, y, size, t, power=1.0, life=.4, seed=0, wide=.25):
    """A bomb goes off outside: a ball of fire rolls open, and the sky behind everything is bright for a moment. Fire covers what was there."""
    if not 0 <= t < life * 5:
        return
    x, y, size, t, power = float(x), float(y), float(size), float(t), float(power)
    r = size * (1 - exp(-t * 7)) + 6
    d = np.square((X - x) / r) + np.square((Y - y - 14 * t) / (r * .72))
    k = int(seed * 211 + 40 * t) % 1000
    heat = (np.exp(-d * 1.1) * 1.55 - (.3 + .7 * min(1, t / .4)) * FLAME[:, k:k + W] * np.exp(-d * .3)) * exp(-t / life) * power * 1.2
    sky = np.exp(-np.abs(Y + 7) / 26) * (wide + (1 - wide) * np.exp(-np.square((X - x) / (size * 1.6)))) * (.72 * power * exp(-t / (life * .7)))
    heat = np.maximum(heat, sky)
    out *= np.clip(1 - 1.8 * heat, 0, 1)[..., None]
    out += FIRE(heat)


def eye(out, x, y, r, front=1.0, lid=1.0, color=COLD, level=1.0, gaze=0.0):
    """The light that looks in: a lens with rings. front: 1 it looks at us, 0 past us. lid: how far it is open. gaze: -1..1, where it looks along the slit."""
    x, y, r, front, lid, level = (float(v) for v in (x, y, r, front, lid, level))
    if level < .01 or lid < .02:
        return
    flat = max(.09, front)
    a, b = max(0, int(x + 256 - 1.1 * r * flat - 2)), min(W, int(x + 258 + 1.1 * r * flat))
    if a < b:
        u, w = (X[:, a:b] - x) / (r * flat), (Y - y) / r
        d = np.sqrt(u * u + w * w)
        inner = np.sqrt(np.square(u - .2 * gaze) + w * w)
        iris = np.interp(inner, (0, .24, .3, .35, .4, .66, .7), (1.5, 1.35, 1.0, .05, .16, .55, .02)).astype(np.float32)
        edge = np.interp(d, (.72, .78, .84, .9, .97, 1.03), (0, .05, .2, 1.0, .9, 0)).astype(np.float32)
        lens = np.maximum(iris, edge) * np.clip((r * lid - np.abs(Y - y)) / 2 + .5, 0, 1) * level
        out[:, a:b] = out[:, a:b] * (1 - np.clip((1.03 - d) * r / 2, 0, 1) * min(1, lid * 1.5))[..., None] + lens[..., None] * color + np.clip(lens - .55, 0, 1)[..., None] * WHITE
    far = np.sqrt(np.square((X - x) / flat) + np.square(Y - y)) - r
    spill = np.where(far > 0, np.exp(-np.maximum(0, far) / 20), 0) * (.13 * level * front * lid) + np.exp(-np.abs(Y - y) / 2.6) * np.exp(-np.abs(X - x) / (3.4 * r)) * (.36 * level * front * lid)
    out += spill[..., None] * color


def flank(at, *lamps, glow=None):
    """The side of it, `at` pixels along. lamps: (x, y, reach, high, colour); glow: the light between its plates."""
    k = int(at) % LONG
    out = S.dark()
    for x, y, reach, high, color in lamps:
        out += FLANK.lit(x, y, reach, high, k)[..., None] * color
    return out if glow is None else out + FLANK.glow[:, k:k + W, None] * glow


def night(m, level=1.0, wind=6.0, moon=None, flash=0.0, at=0.0):
    """The sky: dark, clouds with silver edges. moon: its x. flash: lightning behind them."""
    k = int(m.pos * wind + at) % 1024
    c, silver = CLOUD[:, k:k + W], LINING[:, k:k + W]
    light = .5 if moon is None else .3 + 1.0 * np.exp(-np.square((X - moon) / 110))
    heat = (.17 + .2 * np.exp(-np.maximum(0, Y + 8) / 9) + (1.05 * silver + .14 * c) * light) * level
    if flash > .01:
        heat = heat + flash * (.3 + 1.25 * c * c)
    out = SKY(np.clip(heat, 0, 1.4))
    if moon is not None:
        a, b = max(0, int(moon + 256 - 60)), min(W, int(moon + 256 + 61))
        d = np.hypot(X[:, a:b] - moon, Y - 11)
        cover = np.clip(1.7 - 2.3 * c[:, a:b], .15, 1)
        out[:, a:b] += ((np.clip(12.5 - d, 0, 1) * (1.15 - .3 * SMOKE[:, 300:300 + b - a]) * cover + .2 * np.exp(-np.maximum(0, d - 12) / 11) * np.clip((58 - d) / 20, 0, 1)) * level)[..., None] * (COLD * .5 + .5 * WHITE)
    return out


# ── light on the glass ───────────────────────────────────────────────────────────────────────────────────────────────

_BEND = X * (1 - .0021 * (Y + 6)) + 0 * Y                                                 # the line of the radar leans: its middle is far below
_TURN = (.25 + .5 * (_BEND + 256) / 512).astype(np.float32)
_ARCS = .3 + .5 * S.noise(X / 26, Y / 9, 0, 55) + .9 * np.exp(-np.square(((np.hypot(X * .8, Y + 150) % 40) - 20) / 1.7)).astype(np.float32)


def sweep(turn, gain=1.0, fade=11.0):
    """The radar writes on the glass: once in two bars its line comes by, from left to right, when the one on the ceiling points at the booth."""
    late = (turn - _TURN) % 1
    return gain * (np.clip(1.6 - np.abs(late - .004) / .0032, 0, 1) + np.exp(-late * fade) * .27 * _ARCS)


def bulb(g, x, power, color=TUNGSTEN):
    """The lamp as the glass shows it: twice, because glass has two sides, and with a smear where somebody wiped it."""
    x, power = float(x), float(power)
    if power < .02:
        return
    y = 0 + 7 * (x / 200) ** 2
    lean = -x / 420
    a, b = max(0, int(x + 256 - 66)), min(W, int(x + 256 + 67))
    here, c = (X[:, a:b], Y), np.zeros((H, max(0, b - a), 3), np.float32)
    si, co = math.sin(lean), math.cos(lean)
    u, w = here[0] - x, Y - y
    px, py = u * co + w * si, w * co - u * si
    d = np.sqrt(px * px + np.square(py + 5))
    roof = 23 - 1.75 * (py - 1) - np.abs(px)                                              # a tin shade: how far inside it
    shade = np.clip((py - 1) * 1.2, 0, 1) * np.clip((12 - py) * 1.2, 0, 1) * np.clip(roof, 0, 1)
    c += ((np.clip(5.6 - d, 0, 1) + .5 * np.exp(-np.maximum(0, d - 4) / 7) * (py < 1.5)) * (1 - shade) * power)[..., None] * (color * .8 + .2 * WHITE)
    c += (shade * np.maximum(np.clip(1.15 - roof / 5, .3, 1), np.clip(4.5 - py, 0, 1)) * (.55 * power) + np.clip(1.6 - np.abs(px), 0, 1) * (py > 12) * (.3 * power))[..., None] * color
    if b - a > 20:
        c[2:, 10:] += .28 * c[:-2, :-10]
    c += (DIRT[:, a:b] * np.exp(-np.square((here[0] - x) / 30)) * .14 * power)[..., None] * color
    g[:, a:b] += c


TUBE_Y = np.array([23, 14, 7, 1, -4.2, -8.8, -13, -17.0])                                 # the eight strips of the ceiling as the glass shows them: the nearest hangs highest
TUBE_W = np.array([246, 200, 164, 138, 117, 100, 87, 76.0])


def tubes(g, light, color=COLD, cut=None):
    """The ceiling, mirrored: light for each of its eight strips. color: one, or eight. cut: a mask on them."""
    color = np.broadcast_to(np.asarray(color, np.float32), (8, 3))
    for k in range(8):
        if light[k] > .02:
            a, b = int(max(0, 24 - TUBE_Y[k])), int(min(H, 41 - TUBE_Y[k]))
            d = np.abs(Y[a:b] - TUBE_Y[k])
            line = np.clip(2.7 - .2 * k - d, 0, 1) + (.2 - .015 * k) * np.exp(-d / (2.6 - .18 * k)) * np.clip((8 - d) / 4, 0, 1)
            on = line * np.clip(TUBE_W[k] - np.abs(X), 0, 1) * float(light[k])
            g[a:b] += (on if cut is None else on * cut)[..., None] * color[k]


def arcs(g, m, color=SODIUM, seconds=.2, least=0.0):
    """Every snare is an arc that jumps over the glass from edge to edge."""
    for n, t, v in zip(*m.recent("snare", seconds)):
        if v < least:
            continue
        x0 = -240 + 300 * float(rnd(n, 1))
        x1 = x0 + 130 + 120 * float(rnd(n, 2))
        at = np.linspace(x0, x1, 14)
        y = (rnd(np.arange(14) + int(t * 30) * 13, n) - .5) * 22 + np.linspace(30, -30, 14) * (1 if n % 2 else -1)
        yb = np.interp(X1, at, y).astype(np.float32)
        steep = np.sqrt(1 + np.square(np.gradient(yb)))
        d = np.abs(Y - yb) / steep
        on = np.clip((X1 - x0) / 14, 0, 1) * np.clip((x1 - X1) / 14, 0, 1)
        a = float(v * fall(t, seconds))
        g += ((np.clip(2.7 - d, 0, 1) + .22 * np.exp(-d / 5)) * (on * a))[..., None] * color + (np.clip(1.5 - d, 0, 1) * (on * a * .8))[..., None] * WHITE


# ── putting it together ──────────────────────────────────────────────────────────────────────────────────────────────

class View:
    """One frame: what is outside, what lies on the glass, which lamps the concrete sees. done() looks through one at the other."""

    def __init__(self, m):
        self.m = m
        self.out, self.g, self.lamps = S.dark(), S.dark(), []
        self.breaks = int(np.searchsorted(_BREAK_AT, m.bar + 1e-6, "right"))
        self.stars = int(np.searchsorted(_STAR_AT, m.bar + 1e-6, "right"))
        self.shake, self.clear, self.wrap, self.slide, self.bend = 0.0, False, 1.0, None, True
        self.cold = 0.0                                                                   # the snare in the cracks
        self.wall = None
        self.veins, self.edges, self.flashes, self.slab, self.joints = [], [], [], None, None

    def lamp(self, x, y, color, reach=110.0, high=26.0):
        self.lamps.append((float(x), float(y), float(reach), float(high), np.asarray(color, np.float32)))

    def dust(self, lane="kick", color=SODIUM, seconds=1.0, each=9, least=0.0, much=1.0):
        """Every step shakes it off the upper edge: a curtain, and crumbs."""
        n, t, v = self.m.recent(lane, seconds)
        ok = v >= least
        n, t, v = n[ok][-4:], t[ok][-4:], v[ok][-4:]
        if not len(n):
            return
        for k, a, w in zip(n[-2:].tolist(), t[-2:].tolist(), v[-2:].tolist()):
            low = 20 - 60 * a - 60 * a * a
            sheet = np.clip(S.noise(X / 17 + k * 7.7, np.zeros((1, 1)), 0, 61) * 2.6 - 1.35, 0, 1)
            self.g += (sheet * np.clip((Y - low) / 22, 0, 1) * (.3 * much * w * fall(a, seconds)))[..., None] * color
        j = np.arange(each)[None]
        a, b = rnd(n[:, None], j), rnd(n[:, None] + .5, j)
        age = t[:, None] - .15 * b
        y = 26 - 14 * b - 40 * age * (.4 + b) - 90 * age * age
        self.g += S.dots((a - .5) * 480, y, np.where(age > 0, (v[:, None] * np.clip(1 - age / seconds, 0, 1)) * much, 0), 1.0 + .9 * b * b)[..., None] * color

    def quake(self, lane="kick", px=3.0, least=.3):
        _, t, v = self.m.last(lane, least)
        self.shake = px * v * exp(-t / .1) * math.cos(t * 62) if t < .5 else 0.0

    def red(self, gain=.8, hold=.2, color=RED):
        """The growl: the red lamp on the concrete throws itself to another side with each note."""
        i, t = growl(self.m)
        self.lamp((-165, 165, 0)[i % 3], (24, -22, 26, -26)[i % 4], color * (gain * exp(-t / hold) + .1 * gain), 105, 17)

    def snare(self, gain=1.0, decay=.09, least=.5):
        """The back beat: the cracks flash. On one and three the kick is louder."""
        n, t, v = self.m.last("snare", least)
        self.cold = max(self.cold, v * exp(-t / decay) * gain * (1.0 if .9 < (self.m.beat - t / BEAT) % 2 < 1.15 else .3))
        return self.cold

    def vein(self, heat, color=FIRE):
        """Something runs along the cracks: heat, and the colours for it."""
        self.veins.append((heat, color))

    def edge(self, mask, color):
        """Light on the thickness of the concrete, right round the slit."""
        self.edges.append((mask, color))

    def pieces(self, choose, color):
        """Pieces of the broken glass flash: choose(chance of each piece) -> bool."""
        self.flashes.append((choose, color))

    def done(self, r):
        m, k = self.m, self.stars
        o = self.out
        gone = self.clear or m.bar >= GLASS_GOES
        if k and not gone:
            g = glass(k)
            if self.bend:
                o = o.reshape(-1, 3).take(g.bent, 0)
        col = np.minimum(o[::2].mean(0), 1.2)
        sums = np.cumsum(np.pad(col, ((25, 24), (0, 0)), mode="edge"), 0)
        col = np.pad((sums[48:] - sums[:-48]) / 48, ((0, 1), (0, 0)), mode="edge")[:W]
        pic = o + self.g
        if k and not gone:
            pic = self.cracks(pic, glass(k), col)
        w = slit(self.breaks)
        if self.breaks < len(BREAKS):
            pic = self.frame(pic, w, col)
        if self.slab is not None:                                                         # the concrete over the slit, bent down that far
            low = 32 - self.slab
            pic = S.over(pic, self.wall * .9 + (np.clip(5 - (Y - low), 0, 1) * .55)[..., None] * col * 1.6, np.clip(Y - low + .5, 0, 1))
        if self.slide is not None:
            pic = pic[np.arange(H)[:, None], (np.arange(W)[None] - self.slide.astype(int)[:, None]) % W]
        if self.joints is not None:
            pic = pic + FIRE(self.joints)
        if abs(self.shake) >= .5:
            d = int(round(self.shake))
            pic = pic[np.clip(np.arange(H) + d, 0, H - 1)]
        r.screen = S.add(pic)

    def frame(self, pic, w, col):
        """The concrete round it, lit by the lamps, and its edge by what is outside. When there is little of it left, only its own pixels are worked on."""
        falling = (self.m.bar - BREAKS[self.breaks - 1][0]) * 4 * BEAT < .75 if self.breaks else False
        few = len(w.at) < 11000 and not falling and self.slab is None
        rim, up, side, edge, a, nx, ny = w.flat
        ex = edge % W
        wall = np.zeros((len(w.at) if few else W * H, 3), np.float32)
        on = np.searchsorted(w.at, edge) if few else edge                                 # where the edge is in it
        wall[on] = (rim * (.5 - .45 * up) * (1.5 * self.wrap))[:, None] * col.take(ex, 0)
        for mask, color in self.edges:
            wall[on] += (rim * S.full(mask).ravel().take(edge))[:, None] * color
        if few:
            across, down = w.at % W, Y1.take(w.at // W)
        for x, y, reach, high, color in self.lamps:                                       # as Relief.lit
            if color.max() < .012:
                continue
            dx = x - X1
            weak = 1 / (1 + np.square(dx / reach))
            far = weak / np.sqrt(dx * dx + high * high + 60)
            if few:
                lit = a * (high * far).take(across) + nx * (dx * far).take(across) + ny * (y - down) * far.take(across)
            else:
                lit = (WALL.a * (high * far) + WALL.nx * (dx * far) + WALL.ny * ((y - Y) * far)).ravel()
            np.maximum(lit, 0, out=lit)
            lit[on] += np.clip(.35 - .5 * np.sign(y) * up + .5 * side * np.sign(dx).take(ex), 0, 1) * .8 * weak.take(ex) * rim
            wall += lit[:, None] * color
        if few:
            shut, flat = (1 - w.open.ravel().take(w.at))[:, None], pic.reshape(-1, 3)
            flat[w.at] = flat.take(w.at, 0) * (1 - shut) + (wall + .1 * self.g.reshape(-1, 3).take(w.at, 0)) * shut
            return pic
        self.wall = wall.reshape(H, W, 3)
        pic = pic * w.open[..., None] + (self.wall + .1 * self.g) * (1 - w.open)[..., None]
        return self.crumble(pic, self.wall) if falling else pic

    def cracks(self, pic, g, col):
        """The cracks: dark lines where nothing lights them, bright ones where something does. Only their own pixels are worked on."""
        k, at, since = self.stars, g.at, (self.m.bar - _STAR_AT[self.stars - 1]) * 4 * BEAT
        for choose, color in self.flashes:
            sheen = .25 + .85 * ((X * .012 + Y * .03 + g.piece * 9) % 1)                  # each piece lies a little differently to the light
            pic += (choose(g.piece) * (g.piece > 0) * sheen)[..., None] * color
        lines, c, s, across = g.lines.take(at), g.c.take(at), g.s.take(at), at % W
        if since < .6:                                                                    # the newest one is still running
            young = _star(k - 1)
            lines = np.maximum(glass(k - 1).lines.take(at), young[0].take(at) * (young[4].take(at) < STARS[k - 1][3] * (1 - exp(-since / .09)) + 6))
        here = pic.reshape(-1, 3).take(at, 0)
        light = np.zeros_like(here)
        for x, _, reach, _, color in self.lamps:                                          # each crack flashes when the light stands right for it
            if color.max() > .02:
                phi = (X1 - x) / 70
                near_ = 1 / (1 + np.square((X1 - x) / reach))
                light += (lines * (.5 + .5 * (c * np.cos(phi).take(across) + s * np.sin(phi).take(across))) ** 2 * near_.take(across) * .75)[:, None] * color
        shine = col * (.95 - 1.15 * np.clip(col.max(1, keepdims=True) - .25, 0, 1))         # bright against the dark, dark against the fire
        here = (here + light) * (1 - .88 * lines)[:, None] + lines[:, None] * shine.take(across, 0)
        if self.cold > .02:
            here += (lines * self.cold * (.35 + .65 * (g.piece.take(at) > .4)))[:, None] * COLD
        for heat, color in self.veins:
            h = lines * S.full(heat).ravel().take(at)
            here = here * np.clip(1 - 1.5 * h, 0, 1)[:, None] + color(h)
        if since < .5:
            here += (lines * exp(-since / .13) * np.clip(1.2 - 1.6 * col.max(1), 0, 1).take(across))[:, None] * WHITE
        pic.reshape(-1, 3)[at] = here
        return pic

    def crumble(self, pic, wall):
        """What the bombs of the last second broke out of the frame is on its way down; when the roof goes, up."""
        i = self.breaks - 1
        while i >= 0:
            t = (self.m.bar - BREAKS[i][0]) * 4 * BEAT
            if t > .75:
                break
            up = self.m.bar >= 146
            n = int((30 * t + 420 * t * t) * (-1 if up else 1))
            if GOES[i] and abs(n) < H:
                piece = np.isin(_PIECE, GOES[i]) & (_EDGE > 1 + 5 * t)
                move = np.zeros((H, W), bool)
                body = np.zeros_like(pic)
                a, b = (slice(n, H), slice(0, H - n)) if n >= 0 else (slice(0, H + n), slice(-n, H))
                move[a], body[a] = piece[b], wall[b]
                pic = np.where(move[..., None], body * .8, pic)
            i -= 1
        return pic


def white(r, t, seconds):
    if 0 <= t < seconds:
        r.screen = np.ones((H, W, 3), np.float32)
        return True
    return False


# ══ FIRST HALF: under attack ═════════════════════════════════════════════════════════════════════════════════════════

def kicked(m, decay=.16, least=0.0):
    return m.hit("kick", decay, least)


def far_off(q, m, v):
    """Something fell, far away: for a moment there are hills. Then there is only the glass, and the lamp swinging in it."""
    t = m.pos
    v.out += haze(SODIUM, .95 * exp(-t / .3), -7, 9) + haze(RED, .5 * exp(-t / .7), -7, 7)
    mix(v.out, 0, land(0))
    lamplight(m, v, .25 + .75 * rise((t - .35) / .1) * B.bad_contact(m, .3))
    v.shake = 3 * exp(-t / .12) * math.cos(t * 62)


def lamplight(m, v, power, color=TUNGSTEN):
    """The lamp: in the glass, and on the concrete round it."""
    x = sx(B.swing(m))
    bulb(v.out, x, power, color)
    v.lamp(x, 6, color * (.55 * power), 120, 22)


def radar_on(q, m, v):
    """The machine: its line writes on the glass, every bass note is a ring on it."""
    up = rise(q.beat / 6)
    v.g += (sweep(heading(m.beat), .85 * up))[..., None] * PHOSPHOR
    for n, t, w in zip(*m.recent("wub", 1.6)):
        x = float((heading(m.beat - t / BEAT) - .25) % 1) * 1024 - 256
        if x < 256:
            a, b = max(0, int(x + 256 - 24)), min(W, int(x + 256 + 25))
            d = np.abs(np.hypot(X[:, a:b] - x, Y - float(rnd(n, 3) - .5) * 14) - 12 * t)
            v.g[:, a:b] += (np.clip(3 - d, 0, 1) * float(.6 * w * up * fall(t, 1.6)))[..., None] * PHOSPHOR
    lamplight(m, v, .62 * B.bad_contact(m, .06))


ECHO = ((112, 9), (-46, 21), (30, 62))


def contact(q, m, v):
    """Air comes into the mix, and there is an outside: far away, people have their lights on. And the radar has something, and that isn't
    green: the line draws the edge of it, and where it stands the lights are out. Each time it comes by, it is closer."""
    radar_on(type(q)(q.bar + 8, q.beat + 32, 99, 1), m, v)
    dead = []
    for k, (x, w) in enumerate(ECHO):
        since = (q.beat - 8 * k - 2 - 4 * (_BEND + 256) / 512) * BEAT                     # seconds since the line was there
        if q.beat < 8 * k + 2 + 4 * (x - w + 256) / 512:
            continue
        dead += [i for i, (lx, _) in enumerate(LIGHTS) if abs(lx - x) < w * 1.9 + 6]
        seen = S.dark()
        leg(seen, x, -7 - .42 * w, w, front=EMBER * .16, rim=EMBER * 1.2)
        v.g += seen * (np.where(since > 0, np.clip(1 - since / 2.8, 0, 1) ** 1.4, 0) * _ARCS * 1.3)[..., None]
    far_lights(v.out, .85 * rise(q.beat / 6), dead)


def overhead(q, m, v):
    """It is here. Four steps in the dark: one only sees what they hide. In bar 16 each snare is a flash behind it, and it runs right at us."""
    b, i = inbar(m)
    if b == 16 and i >= 14:
        return
    way = lambda beat, bar: (0.0, 8.3 - 1.0 * beat) if bar == 15 else (.35 * math.sin(beat * 2.4), 5.2 - .95 * beat)  # noqa: E731
    flash = m.hit("snare", .13) if b == 16 else 0
    outside(m, v, (.26 + .55 * kicked(m)) * (1 if b == 16 else .5), (2, 3, 4, 5, 6), 0, .85, .7 * flash)
    for x, sole, w, t in steps(m, by(way), stay=.3, away=.35):
        leg(v.out, x, sole, w, rim=COLD * .9 * flash + SODIUM * .5 * exp(-max(0, t) / .2))
    fear = 1 - .75 * rise((q.bar - 1) / .2)
    v.g += sweep(heading(m.beat), .6 * fear * (1 - rise((q.bar - 1) / .1)))[..., None] * PHOSPHOR
    lamplight(m, v, .7 * B.bad_contact(m, .1 + .4 * (q.bar > 1), 5))
    v.dust()
    v.quake()


# ── groove A ──

def outside(m, v, level, dead=(), broken=0, lights=.8, cold=0.0):
    """The night of the first half: a fire somewhere behind the hills, brighter with every step."""
    v.out += haze(EMBER, level * (1 - .95 * min(1, 3 * cold)), -7, 15)
    if cold > .02:
        v.out += haze(COLD, cold, -8, 30)
    far_lights(v.out, lights, dead)
    mix(v.out, 0, land(broken))


def it_walks(q, m, v):
    """Odd bars: it walks, out of the distance up to the slit, and away again. Even bars: it stands still where it stopped, and the radar feels
    its way over it. In bar 23 one single foot comes down right in front of us, and then there is no outside."""
    b, i = inbar(m)
    kick = kicked(m, .2)
    if b == 23:
        t = q.beat * BEAT - 6 * 4 * BEAT
        v.out += haze(SODIUM, .75 * exp(-max(0, t) / 1.1), -7, 22)
        leg(v.out, 20, -48, 196, rim=SODIUM * .9 * exp(-max(0, t) / 1.0))
        v.shake = 6 * exp(-t / .16) * math.cos(t * 50) if 0 <= t < 1 else 0
        v.dust(much=1.6, seconds=1.6, each=22)
        lamplight(m, v, .42 * rise((t - .15) / .3) * B.bad_contact(m, .08, 9))
        return
    dead = {17: (3, 4, 5), 18: (2, 3, 4, 5, 6)}.get(b, (1, 2, 3, 4, 5, 6) if b < 21 else (0, 1, 2, 3, 4, 5, 6, 7))
    if b % 2:
        outside(m, v, .34 + .66 * kick, dead, 0 if b < 21 else 1)
        for x, sole, w, t in steps(m, by(B.way_a), stay=.42, away=.38):
            leg(v.out, x, sole, w, front=EMBER * (.012 + .05 * kick), rim=SODIUM * (.2 + .8 * exp(-max(0, t) / .22)), side=-np.sign(x) * .4)
        v.quake()
    else:
        calm = rise((q.bar % 2 - 1) * 6) * (1 - rise((q.bar % 2 - 1.9) * 10))
        outside(m, v, .34, dead, 0 if b < 21 else 1)
        x, z = B.way_a(3.9, b - 1)
        turn = heading(m.beat * 2)
        for side in (-1, 1):
            px, sole, w = place(x + .62 * side, z)
            seen = exp(-((turn - .25 - .5 * (px + 256) / 512) % 1) * 7)                   # what the line touches, one sees for a moment
            leg(v.out, px, sole, w, front=EMBER * .012 + PHOSPHOR * .4 * seen * calm, rim=SODIUM * .2 + PHOSPHOR * .8 * seen * calm, side=-side * .3)
        v.g += sweep(turn, .75 * calm)[..., None] * PHOSPHOR
        coming = m.until("kick", .6)
        if b == 22 and coming < .2:
            leg(v.out, 20, 34 - 82 * (1 - coming / .2), 196, rim=SODIUM * .5)
    v.dust(color=SODIUM * .9)
    lamplight(m, v, (.16 + .34 * (b % 2 == 0)) * B.bad_contact(m, .08, 9))


def shout(q, m, v, broken=False):
    """The voice belongs to the sign round the screen. The slit is black; only its edge catches the light of the word."""
    t = ago(m, int(m.bar + 1e-3))
    say = int(len(m.recent("vocal", t)[0])) if t > 0 else 0
    since = m.last("vocal")[1]
    v.out += FIRE(S.field(1.0 * exp(-t / .07))) if t < .3 else 0
    if say:
        color = RED if broken else COLD
        wide = B.SHOUT[min(say, 4)] * 262
        live = (.7 + .3 * exp(-since / .12)) * (1 if say < 5 else 1.2)
        torn = np.clip((S.noise(X / 21 + int(m.pos * 14) * 3.7, np.zeros((1, 1)), 0, 97) - .42) * 7, 0, 1) if broken else 1
        on = np.clip((wide + 8 - np.abs(X)) / 8, 0, 1) * torn
        v.edge(on * live * .75, color)
        v.edge(on * live * 14, color * .03)
        v.lamp(0, 0, color * .34 * live, max(30, wide * .8), 9)
        if broken:
            v.vein(S.full(on * fall(since, .5) * 1.1), lambda h: h[..., None] * (FROST * .5 + .5 * COLD))


def march(q, m, v):
    """One heavy step on each beat, away over the hills and back. The snare is the only white light out there, and shows what stands in it."""
    b, i = inbar(m)
    way = lambda beat, bar: (.25, (2.0 + .95 * (round(beat) + 4 * ((bar - 25) % 2)))) if (bar - 25) % 4 < 2 else (-.25, 8.6 - .95 * (round(beat) + 4 * ((bar - 25) % 2)))  # noqa: E731
    kick, snare = kicked(m, .2, .3), m.hit("snare", .15, .85) if i >= 8 else 0
    outside(m, v, .34 + .7 * kick, range(8), 1, .7, .62 * snare)
    for x, sole, w, t in steps(m, by(way, .7), .3, stay=.62, away=.4, big=1.12):
        leg(v.out, x, sole, w, front=COLD * .22 * snare + EMBER * (.012 + .05 * kick) * (1 - snare), rim=SODIUM * (.18 + .8 * exp(-max(0, t) / .3)) * (1 - snare) + COLD * .9 * snare, side=-np.sign(x) * .4)
    v.dust(least=.3, much=1.2)
    v.quake(px=4)
    lamplight(m, v, .2 * B.bad_contact(m, .3))


def it_runs(q, m, v):
    """Two of them, from both ends. They pass each other in front of the slit, and in bar 31 they close in."""
    b, i = inbar(m)
    close = rise((q.beat - 8) / 3)

    def where(n, at):
        f = (at - 112) / 8 % 2
        deep = 1.8 + 6.4 * (f if f < 1 else 2 - f)
        if at >= 120:
            deep = 8.2 - 3.2 * rise((at - 120) / 3)
        side = .7 * (1 if n % 2 else -1) * (1 - .55 * rise((at - 120) / 3))
        return [(side, deep), (-side, 10.0 - deep)]
    kick = kicked(m, .18)
    outside(m, v, .3 + .5 * kick + .15 * close, range(9), 1, 0)
    for x, sole, w, t in steps(m, where, before=.16, stay=.22, away=.26):
        leg(v.out, x, sole, w, rim=SODIUM * (.2 + .8 * exp(-max(0, t) / .2)), front=EMBER * (.012 + .05 * kick), side=-np.sign(x) * .4)
    v.snare(.5)
    v.dust(seconds=.7)
    v.quake(px=3)
    v.lamp(0, -30, SODIUM * .4 * kick, 160, 20)


def void(q, m, v):
    """One last step, and it stands there: what fills the slit isn't the night. The lamp swings, and its light wanders over something that stands
    against the glass. Then the bulb goes, too."""
    t = q.beat * BEAT
    power = .75 * rise((t - .25) / .2) * (1 - rise((q.beat - 3.05) / .12)) * B.bad_contact(m, .12, 3)
    x = sx(B.swing(m)) * 1.25
    v.out += flank(330, (x, -3, 74, 15, TUNGSTEN * 1.9 * power), (0, -30, 260, 30, SODIUM * .9 * exp(-t / .2)))
    bulb(v.g, x, power * .75)
    v.lamp(x, 6, TUNGSTEN * .5 * power, 110, 22)
    v.shake = 5 * exp(-t / .16) * math.cos(t * 50) if t < 1 else 0
    v.dust(seconds=1.4, each=24, much=1.5 * (q.beat < 3.1))


def ceiling_comes_down(q, m, v):
    """It sits down in front of the slit. There is fire behind it, and with every bar the gap that is left is lower and narrower, as on the ceiling;
    the last one is a line."""
    b = min(3, int(q.bar))
    push = m.hit("snare", .2)
    half_w = sx(-1.62 if b == 0 else (-1.12, -.66, -.26)[b - 1]) * (1 - .1 * (q.beat % 1))
    low, was = (30, 19, 11, 5)[b], (44, 30, 19, 11)[b]
    hgt = low + (was - low) * (1 - rise((q.beat % 4) / .35))
    d = S.box(0, -1, 2 * half_w, hgt + 1.5 * push)
    k = int(m.pos * 60) % 900
    fire = FIRE((.36 + (.5, .5, .55, .7)[b] * push) * (.45 + .3 * b / 3 + .9 * FLAME[:, k:k + W]) + (0, .05, .2, .4)[b])
    glow = FIRE(.4 + .5 * push)
    skin = flank(560, (0, -1, 30 + half_w * .7, 11, glow * .5)) + S.tint(np.exp(-np.maximum(0, d) / 5) * (.15 + .4 * push), RED * .6 + SODIUM * .4)
    v.out += S.over(skin, fire, S.fill(d, 1.5))
    v.lamp(0, -30, glow * .3, 40 + half_w, 20)


def cut(q, m, v):
    """The power is cut. Nothing."""


def aim(m, when):
    """How far each of the three notes of the lead has got: 0..1, landing at `when`."""
    left = (when - m.pos) / BEAT
    return [0.0 if left > start else rise((start - left) / .3) for start in (2.876, 1.876, 1)], max(0.0, 1 - left)


def target(q, m, v):
    """The last stutter, and then it looks for us. Outside a light turns, one step with each of the three notes: past us, nearly, and with the third
    it comes round and looks straight in. That is when the bomb falls."""
    t = q.beat * BEAT
    on, last = aim(m, m.tune.time(38))
    front = .1 * on[0] + .22 * on[1] + .68 * last ** 1.6
    level = .45 * on[0] + .2 * on[1] + .35 * last
    x = -150 * (1 - .45 * on[1] - .55 * rise(last * 1.4))
    r = 21 + 5 * on[1] + 12 * last
    if level > .01:
        v.out += flank(900, (x, 0, 60 + 60 * last, 14, RED * .4 * level))
        eye(v.out, x, 0, r, front, 1, RED + .03, level)
        v.lamp(x, 0, RED * .6 * level * front, 130, 20)
    if t < .4:
        v.out += FIRE(S.field(1.0 * exp(-t / .07)))


# ── drop 1 ──

def at_place(x, z):
    n = near(z)
    return sx(x) * (.5 + .55 * n), -4 - 8 * n, 70 + 150 * n


def crowd(m, v, n, light, many=2, rim=None):
    """What stands in front of the fire. It moves on with every bar, not with every bomb."""
    n = int(m.bar + 1e-3) + n
    for k in range(many):
        w = 26 + 34 * rnd(n, k + 60) + 16 * k
        x = (1 if (n + k) % 2 else -1) * (70 + 130 * rnd(n, k + 70))
        leg(v.out, x, -8 - .4 * w, w, front=(EMBER if rim is None else rim) * (.01 + .05 * light), rim=(SODIUM if rim is None else rim) * light, side=-np.sign(x) * .5)


def strobe_view(m, v, i, color=COLD):
    """A flash from outside: for a twentieth of a second one sees everything, and it stands somewhere else each time."""
    v.out += haze(color, .95, -6, 60)
    mix(v.out, 0, land(1))
    crowd(m, v, i, .2, 2, color)


def first_bomb(q, m, v, r):
    """White. Then the fire rolls open right in front of the glass, and the glass has its first star. The second one comes with flashes, and in
    each flash it stands somewhere else."""
    t = q.beat * BEAT
    if white(r, t, .075):
        return True
    i, on = B.chop(m)
    late = t - 2 * BEAT
    if q.beat >= 2.5 and on:
        strobe_view(m, v, i)
    else:
        burst(v.out, 0, -4, 250, t if late < 0 else late, 1.05 if late < 0 else .9, .8 if late < 0 else .4)
        crowd(m, v, 3 if late < 0 else 6, exp(-(t if late < 0 else late) / .5), 2)
    fire = exp(-(t if late < 0 else late) / .35)
    v.lamp(0, -20, SODIUM * .7 * fire, 170, 22)
    v.vein(S.field(.9 * rise((t - .35) / .5) * exp(-t / 1.1)))                            # black against the fire first, then they glow
    v.shake = 7 * fire * math.cos(t * 55)
    v.dust(much=1.6, each=20)


def bombs(q, m, v):
    """Kick: a bomb out there, where it falls on the ceiling too. Growl: the red lamp on the concrete. Snare: the cracks."""
    n, ka = half(m)
    b, _ = inbar(m)
    x, z = B.HIT_AT.get(b, B.HIT_AT[38])[n % 2]
    px, py, size = at_place(x, z)
    v.out += haze(SODIUM, .1, -7, 14)
    burst(v.out, px, py, size, ka, 1.0, .36, n)
    mix(v.out, 0, land(1))
    crowd(m, v, 0, .12 + .8 * exp(-ka / .3), 2)
    v.lamp(px, -24, SODIUM * .5 * exp(-ka / .15), 110, 20)
    v.red(1.0)
    v.snare()
    v.dust(least=.5, seconds=.8)
    v.shake = 5 * exp(-ka / .11) * math.cos(ka * 60)


def power_cut(q, m, v):
    """No power, no bass: the red bulb, thrown about by the blast, in broken glass. Every crack it passes lights up. Sparks where the snare hits."""
    t = q.beat * BEAT
    v.out += haze(EMBER, .2 * fall(t, .9) + .05, -8, 9)
    if q.beat > 1:
        burst(v.out, 60, -12, 60, t - BEAT, .7, .3, 4)
    mix(v.out, 0, land(1))
    power = .95 * rise((t - .12) / .08) * B.bad_contact(m, .18)
    x = sx(B.swing(m))
    bulb(v.out, x, power, RED)
    v.lamp(x, 4, RED * 1.0 * power, 100, 20)
    for n, a, w in zip(*m.recent("snare", .45)):
        if q.beat > .2:
            v.g += S.sparks(a, 26, int(n), x, 4, 300, 90, 80, 420, .45, 1.5)[..., None] * (COLD * w)


def slow_shock(q, m, v):
    """The bass thins out, so time does: one ball of fire opens at a tenth of the speed, and one can see what stands in front of it."""
    s = (q.beat * BEAT + .06 * kicked(m, .1)) * .13
    r = 40 + 1500 * s
    k = int(60 + 300 * s)
    d = np.square(X / r) + np.square((Y + 8) / (r * .6))
    v.out += FIRE((.35 + .85 * FLAME[:, k:k + W]) * np.clip(1.25 - d, 0, 1) * 1.05 + .35 * np.exp(-np.square((d - 1.1) / .16)))
    mix(v.out, 0, land(1))
    glowing = rise(q.beat / 2.5)
    for x, w in ((-150, 34), (52, 50), (205, 40)):
        leg(v.out, x + 3 * q.beat, -8 - .42 * w, w, front=SODIUM * .07 * glowing, rim=SODIUM * (.15 + .7 * glowing), side=-np.sign(x) * .4)
    v.lamp(0, -30, SODIUM * .3 * glowing, 170, 22)
    v.snare(.9)
    v.quake(px=2)


def quake(q, m, v):
    """The bunker itself tears: the picture is cut into slabs, each growl throws them sideways, and on the kick there is fire in the joints. Every bar
    the slabs are thinner."""
    g, t = growl(m)
    n = (2, 3, 5)[min(2, int(q.bar))]
    kick = kicked(m, .16, .65)
    v.out += flank(700 + 53 * g, (((g * 191) % 440) - 220, 12, 190, 17, RED * (.75 * exp(-t / .22) + .3)), (0, -40, 300, 26, SODIUM * .9 * kick))
    v.red(1.1)
    v.lamp(0, -30, SODIUM * .8 * kick, 220, 20)
    v.snare()
    band = np.minimum(n - 1, ((32 - Y1) / H * n).astype(int))
    v.slide = (rnd(band, g) - .5) * (190, 130, 100)[min(2, int(q.bar))] * (1 + .15 * exp(-t / .05) * math.sin(t * 90))
    away = np.abs((Y - 32 + 1e-3) * (n / H) - np.round((Y - 32) * (n / H))) * (H / n)     # pixels to the nearest joint
    gap = np.clip(S.noise(X / 44 + 9.7 * int(q.bar), np.round((Y - 32) * (n / H)) * 3.3, 0, 66) * 13 - 3.5, -1, 4.5)
    v.joints = np.clip(gap - away, 0, 1) * (np.abs(Y) < 30) * (kick * 1.25) if kick > .03 else None


def lamp_back(q, m, v):
    """The radar starts by itself, one turn, and draws what it finds on the glass. They are everywhere."""
    t = q.beat * BEAT
    turn = (q.beat - 1) / 3.9
    late = turn - (_BEND + 280) / 560
    lit = np.where(late > 0, np.exp(-np.maximum(late, 0) * 2.2), 0).astype(np.float32)
    if q.beat > 1:
        for x, w in ((-128, 9), (-18, 8), (92, 10), (168, 9), (-205, 17), (30, 18), (228, 19), (-84, 34), (136, 38)):
            leg(v.g, x, -6 - .4 * w, w, front=PHOSPHOR * .035, rim=PHOSPHOR * (.45 + .55 * (w > 12)))
        v.g *= lit[..., None]
        v.g += ((np.clip(1.6 - np.abs(late - .004) / .0045, 0, 1) + lit ** 3 * .1 * _ARCS))[..., None] * PHOSPHOR
        v.lamp(-280 + 560 * turn, 0, PHOSPHOR * .3 * (turn < 1), 50, 20)
    v.out += haze(EMBER, .2 * fall(t, .6), -8, 9)
    v.snare(.7)


def carpet(q, m, v, twice=False):
    """They come in a row, one each eighth, from the hills up to the glass and back. In the fill the snare lights the broken glass, piece by piece."""
    b, i = inbar(m)
    now = math.floor(m.beat * 2 + 1e-3)
    v.out += haze(SODIUM, .12, -7, 14)
    shots = []
    for k in range(3 if not twice else 2):
        n, t = now - k, (m.beat * 2 - (now - k)) * BEAT / 2
        if n < (133 if twice else 49) * 8 or t < 0:
            break
        for way in ((0, 1) if twice else (0,)):
            lane = n % 16
            row = (n % 8 if way else 7 - n % 8) if twice else (lane if lane < 8 else 15 - lane)
            shots.append((B.ROW_Z[row], (rnd(n, way) - .5) * 2.2, t, n))
    for z, x, t, n in sorted(shots, reverse=True):
        px, py, size = at_place(x, z)
        burst(v.out, px * 1.3, py, size * .75, t, 1.1 if n % 4 == 0 else .8, .2, n)
    mix(v.out, 0, land(1))
    n, ka = half(m)
    crowd(m, v, n + 9, .2 + exp(-ka / .25), 2)
    v.lamp(((n * 170) % 460) - 230, -24, SODIUM * exp(-ka / .2), 130, 22)
    v.red(.9)
    v.snare(1.0 if b % 84 < 52 else .5)
    v.quake(px=4, least=.6)
    s, on = B.chop(m)
    if b in (52, 136) and i >= 9 and on:
        v.pieces(lambda p: (p * 7 + s * .37) % 1 < (.33 if not twice else .5), WHITE * .95)


# ── ride 1 ──

def alarm(q, m, v):
    """Seven bars, and it still isn't past: its side goes by outside, plate after plate, close enough to touch. One sees as much of it as the red
    light shows that turns through the room. From 57 on it is faster; in 59 it jams, and jumps from kick to kick."""
    b, i = inbar(m)
    late = b >= 57
    kick = kicked(m, .16)
    n = m.last("kick")[0]
    t = q.beat * BEAT
    at = 60 + 150 * t if not late else 60 + 150 * 16 * BEAT + 330 * (t - 16 * BEAT)
    if b == 59:
        at = 60 + 150 * 16 * BEAT + 330 * 8 * BEAT + n * 97 % 700
    a = m.beat / 8 if b < 59 else n * .137
    x = ((a - .25) % .5) * 1024 - 256
    lamps = [(x, 14, 90, 15, RED * (.8 + .6 * kick)), (0, -46, 330, 20, SODIUM * .26 * kick)]
    if late:
        lamps.append((-x, -14, 82, 15, RED * (.6 + .4 * kick)))
    wa = m.last("wub")[1]
    v.out += flank(at, *lamps, glow=SODIUM * (.05 + .75 * fall(wa, .25) * (not late) + .5 * kick * late))
    v.lamp(x, 16, RED * .8, 80, 17)
    v.snare(1.0 if i >= 8 or late else .3)
    v.shake = 2.5 * kick * math.cos(m.last("kick")[1] * 60)
    s, on = B.chop(m)
    if b == 59 and i >= 8 and on:
        v.pieces(lambda p: (p * 7 + s * .37) % 1 < .35, COLD * .9)


def bulb_words(q, m, v):
    """One blow, and black. The words are on the sign."""
    t = q.beat * BEAT
    v.out += FIRE(S.field(1.1 * exp(-t / .07))) if t < .3 else 0
    v.vein(S.field(.75 * exp(-t / .5)))


# ── drop 1B: short circuit. The tubes of the ceiling, as the broken glass shows them ──

def power_on(q, m, v):
    """Eight snares, eight tubes: each lights up in the glass when it does on the ceiling, broken by every crack."""
    t = m.recent("snare", q.beat * BEAT + .02)[1]
    light = np.zeros(8)
    for k, a in enumerate(t):
        light[B.STRIKE_ORDER[k % 8]] = B.tube(a, k) * (q.beat < 3.75)
    tubes(v.out, light)
    v.lamp(0, 40, COLD * .09 * light.sum() ** .7, 260, 20)


def short_circuit(q, m, v, r):
    """Half of the tubes with every kick, and in their flash one sees what is behind the glass: it is right there, and each time it is another part.
    The snare is an arc across the glass."""
    b, i = inbar(m)
    if b < 70 and white(r, q.beat * BEAT, .075):
        return True
    light = np.zeros(8)
    for k, a, w in zip(*m.recent("kick", .4)):
        beat = m.beat - a / BEAT + 1e-3
        main = beat % 2 < .1
        who = (np.arange(8) % 2 == int(beat / 2) % 2) if main else np.arange(8) == (k * 3) % 8
        light = np.maximum(light, who * fall(a, .36 if main else .2) * (1.0 if main else .8) * w)
    n, ka = half(m)
    v.out += flank(n * 389 % LONG, ((-120, 120)[n % 2], 30, 230, 20, COLD * .6 * fall(ka, .55)))
    tubes(v.out, light)
    arcs(v.g, m, least=.4)
    v.red(.9, .12)
    v.lamp(0, 40, COLD * .5 * fall(ka, .3), 240, 20)
    v.shake = 4 * exp(-ka / .1) * math.cos(ka * 60)
    s, on = B.chop(m)
    if on and ((q.bar < .75 and q.beat > .9 and b < 70) or (b == 76 and i >= 6)):
        v.pieces(lambda p: (p * 7 + s * .37) % 1 < .35, COLD * .9)


def one_tube(q, m, v):
    """One tube is left, and it can't start. Outside there is nothing any more."""
    n, a, w = m.last("snare")
    lit = (.12 + .88 * fall(a, .17) * w) if q.beat > .3 else .1
    light = np.zeros(8)
    light[3] = lit
    x0 = np.clip((X + 160) / 320 * 3, 0, 1) if n % 2 == 0 else np.clip((160 - X) / 320 * 3, 0, 1)
    tubes(v.out, light, cut=.3 + .7 * x0)
    v.lamp(0, 20, COLD * .25 * lit, 150, 20)
    v.vein(S.field(.25 + .4 * exp(-q.beat * BEAT / .5)))
    if q.beat > 1:
        burst(v.out, 0, -14, 50, (q.beat - 1) * BEAT, .6, .25, 8)


def half_lines(q, m, v):
    """The current runs back and forth: the left half of the glass on one, the right on three. Each half shows another piece of it."""
    n, ka = half(m)
    side = -1 if n % 2 == 0 else 1
    torn = 14 * np.sign(rnd(np.floor(Y / 7), n) - .5) + 9 * np.sin(Y / 5 + n)
    mine = np.clip((X * side - torn) / 2 + .5, 0, 1)
    v.out += flank(n * 389 % LONG, (110 * side, 30, 190, 19, COLD * .95 * fall(ka, .5))) * mine[..., None]
    v.out += (np.clip(3 - np.abs(X * side - torn), 0, 1) * fall(ka, .3))[..., None] * COLD
    for k, a, _ in zip(*m.recent("kick", .3)):
        if (m.beat - a / BEAT + 1e-3) % 2 >= .1:                                          # the fast ones between: a slash
            d = np.abs(X - (Y * 3.4) * (1 if k % 2 else -1)) / 3.5
            v.g += (np.clip(3 - d, 0, 1) * fall(a, .25) * .9)[..., None] * COLD
    arcs(v.g, m, least=.4)
    v.red(1.0, .2)
    v.lamp(150 * side, 30, COLD * .5 * fall(ka, .4), 130, 20)
    v.shake = 4 * exp(-ka / .1) * math.cos(ka * 60)


def bulkhead(q, m, v):
    """Steel doors in front of the slit: they creep open, behind them it burns, and the kick slams them shut, white in the seam."""
    thin = inbar(m)[0] == 69
    ka = m.last("kick", .65)[1]
    gap = float((.03 if ka < .05 else .2 + 1.35 * min(1.0, (ka / BEAT) / 1.7) ** 1.6) * 154)
    a = growl(m)[1]
    light = RED * float((.34 if thin else .5) + (.3 if thin else .6) * exp(-a / .2))
    k = int(m.pos * 70) % 900
    v.out += FIRE((.55 if thin else .85) * FLAME[:, k:k + W] * np.exp(-np.maximum(0, Y + 10) / 34))
    crowd(m, v, 5, .5, 1)
    for side, at in ((-1, 330 + int(gap)), (1, 1130 - int(gap))):
        skin = FLANK.lit(side * (gap + 60), 22, 120, 13, at)[..., None] * light
        door = np.clip(X * side - gap, 0, 1)
        v.out = S.over(v.out, skin, door)
        v.out += (np.clip(4 - np.abs(X * side - gap - 3), 0, 1) * (.5 if thin else .8))[..., None] * SODIUM
    seam = fall(ka, .22 if thin else .34)
    v.g += (np.exp(-np.square(X / (4 + 50 * seam))) * seam * (.6 if thin else 1.0))[..., None] * (COLD * .7 + .3 * WHITE)
    v.lamp(0, 20, COLD * .7 * seam, 110, 20)
    v.red(.7)
    v.snare(.9)
    v.shake = 5 * exp(-ka / .1) * math.cos(ka * 60) * (not thin)


def two_eyes(q, m, v):
    """Dark again. And then two of them open, right behind the glass, and look in: left, right, along the people. They blink on the voice."""
    t = q.beat * BEAT
    blink = 1 - fall(m.last("vocal")[1], .2)
    look = .5 * math.sin((q.beat - 1) * .9) * (q.beat > 1)
    up = rise((q.beat - 1.15) / .28)
    x = sx(look) * .9
    front = .8 + .2 * math.cos((q.beat - 1) * .9)
    if up:
        v.out += flank(1000, (x, 0, 120, 11, COLD * .09 * up * blink))
        for side in (-92, 92):
            eye(v.out, x + side, 0, 30, front, up * blink, COLD, 1.0, look * 2)
            v.lamp(x + side, 0, COLD * .3 * up * blink, 60, 14)
    v.vein(S.field(.5 * fall(t, 1.0)))
    v.wrap, v.bend = .6, False                                                            # the cracks don't get to break this


# ── breakdown ──

def embers(q, m, v):
    """The last fire goes out, from the ends to the middle, and leaves soot on the glass."""
    t = q.beat * BEAT
    burst(v.out, 0, -8, 240, t, .95, .5, 5)
    k = int(m.pos * 25) % 900
    v.out += FIRE(SMOKE[:, k:k + W] * np.clip(1.15 - t / 1.4 - np.abs(X) / 330, 0, 1) * 1.1)
    mix(v.out, 0, land(1))
    v.lamp(0, -20, SODIUM * .6 * exp(-t / .5), 150, 20)
    v.vein(S.field(.6 * (1 - q.u)))


@lru_cache(maxsize=1)
def _soot():
    """The pieces of soot in the slit, in the order in which the notes of the breakdown take them off."""
    seen = slit(int(np.searchsorted(_BREAK_AT, 80))).open
    ids = [p for p in range(len(_MIDDLE)) if (seen * (_PIECE == p)).sum() > 60]
    ids.sort(key=lambda p: abs(_MIDDLE[p][0] + 30) * .5 + abs(_MIDDLE[p][1]))
    rank = np.full(len(_MIDDLE), 999.0, np.float32)
    rank[ids] = np.linspace(0, B.NOTES_IN_THE_DARK, len(ids), endpoint=False)
    return rank[_PIECE]


def hole(q, m, v):
    """First nothing. Then a lonely melody, and with every note a flake of soot falls off the glass. Behind it is blue. We had forgotten that there is
    an outside."""
    n, t, _ = m.recent("lead", q.beat * BEAT)
    if not len(n):
        return
    dawn = rise((m.pos - 136.62) / (139.03 - 136.62))
    k = len(n)
    late = k - _soot()                                                                    # how many notes ago each piece went
    clear = late > 0
    ages = np.append(t[::-1], 99)[np.clip(np.floor(late), 0, k).astype(int)]              # and how many seconds
    v.out += night(m, .5 + .2 * dawn ** 2, moon=150, at=200) * clear[..., None]
    mix(v.out, 0, land(1) * .97)
    inside = np.clip(_EDGE / 3, 0, 1)
    v.out += (clear * np.exp(-ages / .28) * .85)[..., None] * COLD + (clear * (1 - inside) * (.2 + .6 * np.exp(-ages / .5)))[..., None] * FROST
    v.wrap = 1.3


# ══ SECOND HALF: the same places, broken ═════════════════════════════════════════════════════════════════════════════

def moonscape(m, v, level=1.0, moon=128, broken=1, wind=7.0):
    v.out += night(m, level, wind, moon)
    d = land(broken)
    mix(v.out, FROST * .012, d)
    v.out += (np.clip(d - np.roll(d, 2, 0), 0, 1) * .35 * level * (.3 + np.exp(-np.square((X - moon) / 120))))[..., None] * COLD          # the moon on the hills


def melody(m, v, seconds=.9, gain=1.0):
    """The lead runs along the cracks, note by note, from one end to the other and back."""
    for n, t, w in zip(*m.recent("lead", seconds)):
        x = abs((n * 31) % 900 - 450) - 225
        v.vein(np.exp(-np.square((X - x) / (13 + 26 * t))) * w * (1 - t / seconds) ** 1.6 * 1.5 * gain, lambda h: h[..., None] * (COLD * .6 + .4))


def snow(m, v, many=36, light=.4, life=5.0):
    i = np.arange(many)
    x = m.pos / life + rnd(i, 1)
    k, f = np.floor(x), x % 1
    v.g += S.dots((rnd(i, k) - .5) * 520 + 22 * np.sin(f * 5 + i), 34 - 70 * f, light * np.sin(np.pi * f) * (.4 + .6 * rnd(i, 7)), 1.1 + 1.0 * rnd(i, 9))[..., None] * COLD


def moonlight(q, m, v, level=1.0):
    """The glass is clear, and there it is: the night outside, clouds with silver edges, a moon, and the power line lies in the field. The melody runs
    along the cracks."""
    peak = exp(-abs(m.pos - 140.235) / .7)
    moonscape(m, v, level * (.8 + .5 * peak))
    melody(m, v, gain=.9 * level)
    snow(m, v)
    v.lamp(128, 20, COLD * (.16 + .2 * peak) * level, 170, 22)


def jammed(q, m, v):
    """The radar tries again. It hangs, jumps back, and has lost half of its lines."""
    moonlight(q, m, v, .72)
    b = q.beat
    stuck = math.floor(b) + rise(min(1, (b % 1) * 2.2)) - 1.4 * (b % 8 > 6) * (int(b * 4) % 2)
    v.g += (sweep(heading(stuck), .85 * rise(b / 2), 12) * (((Y + 32) // 9 + int(b / 8)) % 2 == 0))[..., None] * PHOSPHOR


def shadow(q, m, v):
    """The lamp is back, one warm point against all the blue. And every two bars something walks by, without a sound, between us and the moon."""
    moonscape(m, v, .85)
    x = q.bar % 2 / 2
    way = 1 if int(q.bar / 2) % 2 == 0 else -1
    w = 48 + 16 * int(q.bar / 2)
    for k, back in enumerate((0, .23)):                                                   # two legs, one after the other: one stands while the other swings
        s = (x - back) / (1 - .23) * 1.0
        g = s * 3
        px = way * (-256 - 2.2 * w + (512 + 4.4 * w) * (math.floor(g) + rise((g % 1) * 1.6)) / 3)
        lift = 16 * math.sin(math.pi * min(1, (g % 1) * 1.6))
        leg(v.out, px, -24 + lift - 6 * k, w * (.82 + .18 * k), front=FROST * .05, rim=COLD * .42, side=np.sign(128 - px) * .5, lean=-way * .12 * math.cos(math.pi * min(1, (g % 1) * 1.6)))
    melody(m, v, gain=.7)
    snow(m, v, 60, .5, 3.4)
    lamplight(m, v, .6 * rise(q.beat / 6 - .4) * B.bad_contact(m, .14, 11))


def night_steps(m, v, where, blue, fire=1.0, **how):
    """Steps in the second half: black against the blue, and fire where they come down."""
    moonscape(m, v, blue)
    kick = kicked(m, .2)
    for x, sole, w, t in steps(m, where, **how):
        hot = exp(-max(0, t) / .3)
        if t >= 0:
            spot(v.out, x, max(sole, -26) + 1, 26 + .75 * w, 1.15 * fire * hot, .3)
        leg(v.out, x, sole, w, front=FROST * .06 * blue, rim=COLD * .34 * blue * (1 - hot) + SODIUM * hot * fire, side=-np.sign(x) * .35)
    v.vein(np.exp(-np.maximum(0, Y + 14) / 14) * kick * .8 * fire)


def overhead_again(q, m, v):
    """The steps are back, and now there is a moon to see them by. They go away over the hills, and then they run."""
    b, i = inbar(m)
    if b == 100 and i >= 14:
        return
    way = lambda beat, bar: (0.0, 1.8 + 1.0 * beat) if bar == 99 else (.4 * math.sin(beat * 2.4), 4.6 + .95 * beat)  # noqa: E731
    night_steps(m, v, by(way), .8 * (1 - .6 * rise(q.bar - .6)), stay=.3, away=.34)
    if b == 100:
        v.snare(.8)
    v.dust()
    v.quake()
    lamplight(m, v, .6 * B.bad_contact(m, .1 + .5 * (q.bar > 1), 5))


def it_looks_in(q, m, v):
    """The walk again, but it has seen the light. In the even bars it kneels down, and one eye goes along the slit, larger than the slit is high."""
    b, i = inbar(m)
    look = b % 2 == 0 or (b in (105, 107) and i >= 6)
    way = lambda beat, bar: B.WAYS_B.get(bar, B.WAYS_B[105])(beat)  # noqa: E731
    big = b >= 105
    up = rise(((q.beat % 4) if b % 2 == 0 else q.beat % 4 - 1.5) * 2) if look else 0.0
    if b % 2 == 0:
        up *= 1 - rise((q.beat % 4 - 3.7) / .25)
    night_steps(m, v, by(way), .62 * (1 - .9 * up), least=.6 if big or b == 102 else 0.0, stay=.8 if big else .4, away=.4, big=1.8 if big else 1.0)
    if up > .01:
        a = q.beat * math.pi / 8
        x = sx(.95 * math.sin(a)) * 1.15
        side = .5 + .5 * abs(math.cos(a))
        v.out *= 1 - .9 * up
        v.out += flank(420, (x, 0, 120, 13, COLD * .3 * up))
        eye(v.out, x, 2, 40, side, up, COLD, up, -1 if math.cos(a) > 0 else 1)
        v.lamp(x, 0, COLD * .8 * up * side, 120, 17)
        v.wrap, v.bend = .7, False
    v.dust(color=SODIUM * .8)
    v.quake()
    lamplight(m, v, .24 * B.bad_contact(m, .22, 9) * (1 - up))


def broken_shout(q, m, v):
    shout(q, m, v, True)


def two_of_them(q, m, v):
    """Two of them, from both ends. They meet in front of the slit on every fourth beat."""
    b, i = inbar(m)

    def where(n, at):
        k = round(at) % 4
        return [(s * .8 * (1 if k % 2 else -1), 5 - s * (3.15 - .95 * k)) for s in (1, -1)]
    night_steps(m, v, where, .55, stay=.6, away=.4, big=1.15)
    snare = m.hit("snare", .15, .85) if i >= 8 else 0
    v.cold = 0
    v.vein(S.field(snare * .9), lambda h: h[..., None] * (RED + .08))
    v.lamp(((b * 211) % 440) - 220, 24, RED * .8 * snare, 190, 18)
    v.dust(least=.3, much=1.3)
    v.quake(px=4)


def it_bends(q, m, v):
    """They step on the roof itself, and the concrete over the slit bends down under every step. Behind it it burns. In the roll it is pushed down from
    the walls to the middle, until there is hardly a slit left."""
    b, i = inbar(m)
    kick = kicked(m, .2)
    k = int(m.pos * 50) % 900
    v.out += FIRE((.42 + .4 * kick + .15 * q.u) * (.15 + 1.0 * FLAME[:, k:k + W]) * np.exp(-np.maximum(0, Y + 6) / 34))
    mix(v.out, 0, land(1))
    sag = 5 + 9 * q.u + 2 * np.sin(X1 / 37)
    for n, t, w in zip(*m.recent("kick", .7)):
        at = int((m.beat - t / BEAT) * 4 + .5) - 448
        p = B.PLATE_ORDER[max(0, 14 - (at - 32))] if b == 115 and at >= 32 else B.PLATE_ORDER[(n * 4) % 15]
        x = sx(B.PLATE_XZ[p][0]) * 1.15
        sag = sag + 34 * (1 - (1 - min(1, t / .05)) ** 2) * fall(t, .7) * np.exp(-np.square((X1 - x) / 66)) * (.6 + .4 * w)
        if t < .3:
            v.lamp(x, -34, SODIUM * .8 * w * fall(t, .3), 80, 14)
    v.slab = np.minimum(sag, 50).astype(np.float32)
    v.dust(seconds=.7)
    v.snare(.5)
    v.quake(px=2)


def lies_down(q, m, v):
    """It lies down in front of the slit. The night gets narrower from both sides, and then it is black."""
    t = q.beat * BEAT
    left = float(290 * (1 - rise(q.beat / 3.4)))
    moonscape(m, v, .85 * (.4 + .6 * rise(t * 1.5)), moon=20)
    in_ = np.clip((left - np.abs(X + .7 * Y)) / 1.5 + .5, 0, 1)
    v.out *= in_[..., None]
    if left > 6:
        k = int(left)
        v.out += (FLANK.lit(-left - 26, 10, 52, 11, 900 + k) * (X < 0) + FLANK.lit(left + 26, 10, 52, 11, 900 - k) * (X >= 0))[..., None] * (1 - in_)[..., None] * FROST * .9
        v.out += (np.clip(3.5 - np.abs(np.abs(X + .7 * Y) - left - 2), 0, 1) * .7)[..., None] * COLD
    v.dust(seconds=1.4, each=20)
    v.shake = 5 * exp(-t / .16) * math.cos(t * 50) if t < 1 else 0


def rows_die(q, m, v):
    """The second build: eight fires out there, where the lights of the people were. They jump on every beat, and in each bar the two at the ends are
    stepped out, white. The last two are the ones in the middle."""
    b = min(3, int(q.bar))
    push = exp(-(m.beat % 1) * BEAT / .2)
    row = np.clip(np.floor(X / 62) + 4, 0, 7)
    inner = np.minimum(row, 7 - row)
    u = X - (row - 3.5) * 62
    k = int(m.pos * 40) % 900
    high = (16, 20, 25, 34)[b] * (.55 + .6 * push)
    up = np.maximum(0, Y + 16)
    wide = (10 + 2.5 * b + 5 * push) * (1 - .5 * np.clip(up / 44, 0, 1))
    body = np.exp(-np.square((u + 3 * np.sin(up / 7 - m.pos * 9 + row)) / wide)) * np.exp(-np.square(up / high)) * (np.abs(X) < 248)
    lick = np.roll(FLAME[:, k:k + W], int(m.pos * 90) % H, 0)
    v.out += FIRE(np.where(inner >= b, body * (1.0 + .45 * push) * (.62 + .5 * lick), 0))
    v.out += haze(RED * .7 + SODIUM * .3, (.2 + .3 * push) * (1, .8, .6, .5)[b], -14, 8) * np.exp(-np.square(X / (260 - 58 * b)))[..., None]
    if b:
        t = (q.beat % 4) * BEAT
        v.out += ((inner == b - 1) * np.exp(-(np.square(u) + np.square(up - 6)) / (12 + 45 * t) ** 2) * np.clip((31 - np.abs(u)) / 8, 0, 1) * fall(t, .35) * 1.2)[..., None] * (COLD * .5 + .5)
    mix(v.out, 0, np.clip((-16 - Y) / 2 + .5, 0, 1) * np.ones((1, W), np.float32))
    v.lamp(0, -34, FIRE(.25 + .4 * push) * (.7, .55, .4, .3)[b], 220 - 50 * b, 20)


def target_again(q, m, v):
    """It looks for us again, and there are three of them: left, right, and with the last note the one in the middle."""
    v.bend = False
    t = q.beat * BEAT
    on, last = aim(m, m.tune.time(122))
    for x, k, r in ((-150, 0, 21), (150, 1, 21)):
        if on[k]:
            eye(v.out, x, 0, r + 5 * last, (.2 + .8 * last) if on[2] else .2, on[k], RED + .03, .5 + .5 * last)
            v.lamp(x, 0, RED * .5 * on[k] * (.3 + .7 * last), 90, 18)
    if on[2]:
        eye(v.out, 0, 0, 24 + 22 * last, .12 + .88 * last ** 1.5, on[2], RED + .03, .5 + .5 * last)
        v.lamp(0, 0, RED * .8 * last, 130, 18)
    if t < .4:
        v.out += FIRE(S.field(1.0 * exp(-t / .07)))


# ── drop 2 ──

def second_bomb(q, m, v, r):
    """White, twice as long. The fire stands against the glass, and runs along every crack to the ends of the slit."""
    t = q.beat * BEAT
    if white(r, t, .1):
        return True
    ka = m.last("kick", .65)[1]
    s, on = B.chop(m)
    if on and 2 < q.beat and 2 <= q.beat % 4 and q.beat % 2 >= .5:
        strobe_view(m, v, s)
    else:
        burst(v.out, 0, -2, 330, ka, 1.1, .6, int(q.beat / 2))
        crowd(m, v, 21 + int(q.beat / 2), .2 + exp(-ka / .4), 3)
    run = np.clip(40 + 1500 * ka - np.abs(X) - np.abs(Y), 0, 60) / 60
    v.vein(run * 1.35 * exp(-ka / .6) + .1)
    v.lamp(0, -20, SODIUM * 1.3 * exp(-ka / .3), 220, 22)
    v.red(.8)
    v.shake = 8 * exp(-ka / .16) * math.cos(ka * 52)
    v.dust(much=1.6, each=18)


def burning_cracks(q, m, v):
    """With each kick fire shoots through the cracks, from another side each time. The growl is red light in single pieces of the glass."""
    n, ka, _ = m.last("kick", .65)
    fx = (231, -231, -231, 231)[n % 4]
    fy = (24, -24, 24, -24)[n % 4]
    i, a = growl(m)
    v.out += night(m, .4, moon=None)
    burst(v.out, fx * .8, fy * .4, 190, ka, 1.05, .3, n, 0)
    mix(v.out, 0, land(2))
    crowd(m, v, 30, .1 + .8 * exp(-ka / .3), 1)
    run = 40 + 1500 * ka - np.hypot(X - fx, Y - fy)
    v.vein(np.clip(run / 60, 0, 1) * np.exp(-np.maximum(run, 0) / 480) * 1.45 * exp(-ka / .4))
    v.pieces(lambda p: (p * 5 + i * .381) % 1 < .2, RED * 1.1 * exp(-a / .2))
    v.red(1.0)
    v.lamp(fx, 0, SODIUM * .8 * exp(-ka / .2), 170, 20)
    v.snare(.9)
    v.shake = 5 * exp(-ka / .11) * math.cos(ka * 60)


def lamp_dies(q, m, v):
    """The lamp, once more in the glass, wider than ever; on the second word it hits the beam. A flash, sparks, and there is no warm light any more."""
    t = q.beat * BEAT
    end = 4.0
    v.out += night(m, .28)
    mix(v.out, 0, land(2))
    x = float(sx(B.swing(m)))
    if q.beat < end:
        power = rise((t - .1) / .08) * B.bad_contact(m, .1, 2)
        bulb(v.out, x, power * 1.15)
        v.lamp(x, 4, TUNGSTEN * 1.0 * power, 120, 20)
    dead = (q.beat - end) * BEAT
    if dead >= 0:
        far = np.hypot(X - x, Y)
        v.g += (np.exp(-far / (30 + 900 * dead)) * 1.3 * exp(-dead / .06))[..., None] * (WHITE * .8 + TUNGSTEN * .3)
        v.lamp(x, 0, TUNGSTEN * 2 * exp(-dead / .1), 200, 20)
        v.g += S.sparks(dead + .03, 46, 9, x, 4, 700, 90, 120, 480, .66, 1.8)[..., None] * (SODIUM * .75 + .35 * WHITE)
    v.vein(S.field(.6 * fall(t, 1.2) + .9 * (exp(-dead / .2) if dead >= 0 else 0)))
    if 1 < q.beat < end:
        burst(v.out, -40, -14, 60, t - BEAT, .7, .3, 9)


def hangs(q, m, v):
    """Every piece of the glass hangs loose: with each beat it tips the other way, and catches the fire or doesn't."""
    k = int(q.beat)
    f = rise(min(1, (q.beat % 1) * 1.6))
    p = glass(v.stars).piece
    tip = rnd(p * 997, k) * (1 - f) + rnd(p * 997, k + 1) * f
    j = int(m.pos * 30) % 900
    across = ((X * .5 + Y * 1.2) / 40 + p * 9 + tip * 1.6) % 1
    v.out += FIRE((.25 + .8 * FLAME[:, j:j + W]) * np.clip(.08 + 1.4 * (tip - .42), .03, 1) * (.5 + .9 * across) * (.95 + .3 * m.hit("kick", .15)))
    v.lamp(0, -20, SODIUM * .22, 200, 20)
    v.snare(.8)


_SLAB, _SLAB_EDGE, _ = S.shards(30, 3, 1.0)


def plates_fall(q, m, v):
    """It loses its plates, or we do: on each kick a third of what stands in front of the slit breaks loose, glowing at the edges, and drops, and behind it
    is the night."""
    n, ka, _ = m.last("kick", .65)
    i, a = growl(m)
    down = (_SLAB * 7 + n) % 3 == 0
    v.bend = False
    v.out += night(m, .95, 6, 60)
    skin = flank(300 + 30 * n, (((i * 173) % 440) - 220, 14, 170, 13, RED * (.35 + .9 * exp(-a / .2))), (0, -46, 330, 18, RED * .5 * exp(-ka / .15)))
    crumb = np.clip(1 - _SLAB_EDGE / 4, 0, 1)
    skin += FIRE(crumb * 1.2 * exp(-ka / .22) * down)
    stay = (~down & (_SLAB_EDGE > .8)).astype(np.float32)
    v.out = S.over(v.out, skin, stay)
    fell = int(20 * ka + 480 * ka * ka)
    if fell < H:
        body, part = skin[:H - fell], (down & (_SLAB_EDGE > 1.2))[:H - fell]
        v.out[fell:] = np.where(part[..., None], body, v.out[fell:])
    v.red(.9)
    v.snare(.6)
    v.lamp(0, -30, SODIUM * .7 * exp(-ka / .2), 200, 20)
    v.shake = 5 * exp(-ka / .11) * math.cos(ka * 60)


def it_searches(q, m, v):
    """No lamp any more. The eye is back and hunts: with each snare it is somewhere else, and turns to us."""
    n, a, w = m.last("snare")
    up = rise((q.beat - .4) / .2)
    x, y = sx((rnd(n, 1) - .5) * 2.4) * 1.15, (rnd(n, 2) - .5) * 14
    front = .3 + .7 * rise(a / .16)
    if up:
        v.out += flank(140 + n * 71, (x, y, 100, 13, COLD * .3 * up))
        eye(v.out, x, y, 34, front, up * rise(.4 + a / .08), COLD, up * (.6 + .4 * fall(a, .6)))
        v.lamp(x, y, COLD * .7 * up * front, 110, 17)
    v.vein(S.field(.5 * exp(-q.beat * BEAT / .5) + .1))
    v.wrap, v.bend = .7, False


def carpet_again(q, m, v):
    """The bombs again, in twos, from both ends at once."""
    carpet(q, m, v, True)


# ── ride 2: out of here ──

def way_out(q, m, v):
    """The exit sign works. Green arrows on the glass, to the middle, where the door is; behind them it still goes by. In 143 they don't know either."""
    b, i = inbar(m)
    fast = b >= 141
    n, ka, _ = m.last("kick")
    each = .5 if fast else 1.0
    step = math.floor(m.beat / each + 1e-3) + min(1.0, (m.beat / each + 1e-3) % 1 / .45) ** .6
    kick = kicked(m, .16)
    x = ((m.beat / 8 - .25) % .5) * 1024 - 256
    t = q.beat * BEAT
    v.out += flank(700 - 190 * t, (x, 14, 90, 14, RED * (.55 + .5 * kick)), glow=RED * (.05 + .3 * kick))
    way = np.abs(X)
    if b == 143:
        way = np.where((np.floor(X / 128) + n) % 2 == 0, X, -X)
    c = ((way - .8 * np.abs(Y)) / 100 + step * .5) % 1 * 100                              # pixels behind the edge that goes ahead
    on = np.where(c < 17, np.clip(c + .5, 0, 1) * np.clip(17.5 - c, 0, 1), 0)
    tail = np.clip(1 - (c - 17) / 46, 0, 1) ** 2 * (c >= 17)
    level = .5 + .5 * kick if not fast else .85
    v.out *= (1 - .9 * np.maximum(on, tail * .5))[..., None]
    v.out += (on * level + tail * .16 * level)[..., None] * PHOSPHOR + (np.clip(3.5 - np.abs(c - 2.5), 0, 1) * .35 * level)[..., None] * (WHITE * .6 + PHOSPHOR * .4)
    v.lamp(0, 0, PHOSPHOR * .3 * kick, 200, 18)
    v.lamp(x, 16, RED * .5, 80, 17)
    v.snare(.7 if i >= 8 or fast else .3)
    s, flash = B.chop(m)
    if b == 143 and i >= 8 and flash:
        v.pieces(lambda p: (p * 7 + s * .37) % 1 < .4, COLD * .9)


def shut_in(q, m, v):
    """The door doesn't open. Black, and the cracks are the only thing one sees."""
    t = q.beat * BEAT
    v.out += FIRE(S.field(1.1 * exp(-t / .07))) if t < .3 else 0
    v.vein(S.field(.16 * rise(q.beat - 1.5)), lambda h: h[..., None] * FROST)


def last_fuse(q, m, v):
    """Eight snares, eight red tubes, from the outside in. The ninth takes everything out."""
    t = m.recent("snare", q.beat * BEAT + .02)[1]
    if len(t) >= 9:
        return
    light = np.zeros(8)
    for k, a in enumerate(t):
        light[(0, 7, 1, 6, 2, 5, 3, 4)[k]] = B.tube(a, k) * 1.5
    tubes(v.out, light, RED + .02)
    v.lamp(0, 34, RED * .13 * light.sum(), 260, 20)


# ── drop 2B: the slit breaks open ──

@lru_cache(maxsize=1)
def _splinters():
    r = np.random.default_rng(4)
    n = 56
    a = np.sort(r.random((n, 4)), 1) * 2 * np.pi
    size = (7 + 17 * r.random(n) ** 2)[:, None] * (.6 + .5 * r.random((n, 4)))
    return dict(px=np.cos(a) * size * 1.5, py=np.sin(a) * size, x=(r.random(n) - .5) * 470, y=(r.random(n) - .5) * 46, vx=(r.random(n) - .5) * 260, vy=-60 + 380 * r.random(n), s=(r.random(n) - .5) * 14, k=5 + 14 * r.random(n), f=r.random(n) * 6)


def splinters(t, life=1.3):
    """The glass comes down: pieces that turn, and flash when they stand right. (how much of each pixel, how bright)"""
    q, p = 2, _splinters()
    img, lit = Image.new("L", (W * q, H * q)), Image.new("L", (W * q, H * q))
    a, b = ImageDraw.Draw(img), ImageDraw.Draw(lit)
    turn, flip = p["s"] * t + p["f"], np.cos(p["k"] * t + p["f"])
    c, s = np.cos(turn), np.sin(turn)
    x, y = p["x"] * (1 + .5 * t) + p["vx"] * t, p["y"] + p["vy"] * t - 560 * t * t
    for i in range(len(x)):
        u, w = p["px"][i], p["py"][i] * flip[i]
        xs, ys = x[i] + u * c[i] - w * s[i], y[i] + u * s[i] + w * c[i]
        pts = [((e + W / 2) * q, (H / 2 - f) * q) for e, f in zip(xs, ys)]
        a.polygon(pts, fill=255)
        flash = max(0.0, 1 - abs(flip[i] - .6) * 5)
        b.polygon(pts, fill=int(40 + 215 * flash), outline=230, width=3)
    fade = fall(t - life * .6, life * .4) if t > life * .6 else 1.0
    return [np.asarray(z.resize((W, H), Image.BOX), np.float32) / 255 * fade for z in (img, lit)]


def _stars():
    r = np.random.default_rng(8)
    n = 90
    return (r.random(n) - .5) * 510, r.random(n) ** .8 * 62 - 29, .3 + .7 * r.random(n) ** 2, .9 + 1.0 * r.random(n) ** 3


STARRY = _stars()


def stars(m, level=1.0, keep=None, low=-30):
    x, y, light, size = STARRY
    tw = .72 + .28 * np.sin(m.pos * (1 + 2 * rnd(np.arange(len(x)), 14)) + 6 * rnd(np.arange(len(x)), 15))
    return S.dots(x, y, light * tw * level * (y > low) * (1 if keep is None else keep), size)[..., None] * (COLD * .7 + .3)


def leftover(m, v):
    """What still holds of the frame has the growl on it."""
    v.red(1.0, .19)


def roof_goes(q, m, v, r):
    """The glass comes down and the frame goes, piece by piece with every bar, and behind it there is nothing but the sky: white, ice, blue, night. It
    jumps to white on the kick."""
    t = q.beat * BEAT
    if white(r, t, .12):
        return True
    ka = half(m)[1]
    first = 1.25 * exp(-(q.beat % 2) * BEAT / (.55 if q.beat < 2 else .3)) if q.bar < 1 else 0
    v.out += night(m, .95, 40, None, .8 * exp(-ka / .28) + first, at=500)
    if t < 1.3:
        body, lit = splinters(t)
        v.out = v.out * (1 - .75 * body[..., None]) + lit[..., None] * (COLD * .5 + .5) * (.5 + .5 * exp(-t))
    leftover(m, v)
    v.lamp(0, -10, COLD * .9 * exp(-ka / .25), 230, 20)
    v.shake = 6 * exp(-ka / .12) * math.cos(ka * 60)


def eye_of_it(q, m, v):
    """The gate. Stars; and something passes in front of them, slowly, and doesn't look down any more."""
    t = q.beat * BEAT
    way = 1 if m.bar < 153 else -1
    up = rise((q.beat - .3) / .3)
    v.out += night(m, .5 * up + .6 * exp(-t / .15), 5, at=700) + stars(m, .9 * up)
    x = way * (-420 + 170 * q.beat)
    for dx, w, lean in ((-way * 170, 74, .1 * way), (0, 96, -.12 * way)):
        leg(v.out, x + dx, -70, w, front=FROST * .025, rim=COLD * .3, lean=lean, side=way * .4)
    v.edge(S.field(m.hit("snare", .06, .4) * .5), RED)


def bolt(out, n, t, v=1.0):
    """One bolt from end to end of the sky, never twice the same way."""
    r = np.random.default_rng(int(n) + 900)

    def path(count, x0, x1, y0, y1, rough):
        """Broken again and again in the middle, each time by less."""
        y = np.array([y0, y1], float)
        while len(y) < count:
            mid = (y[1:] + y[:-1]) / 2 + (r.random(len(y) - 1) - .5) * rough
            y = np.insert(y, range(1, len(y)), mid)
            rough *= .56
        return np.interp(X1, np.linspace(x0, x1, len(y)), y).astype(np.float32)

    def draw(y, wide, light, on):
        d = np.abs(Y - y) / np.sqrt(1 + np.square(np.gradient(y)))
        core = np.clip(wide + .5 - d, 0, 1) * on
        return ((core + .32 * np.exp(-d / 5) * on) * light)[..., None] * (COLD * .7 + .3) + (core * light * .6)[..., None] * WHITE
    a = float(v * fall(t, .22))
    if a < .02:
        return
    flick = 1.0 if int(t * 40) % 3 != 1 else .55
    y = path(120, -256, 256, (r.random() - .5) * 50, (r.random() - .5) * 50, 62)
    y = np.clip(y, -29, 29)
    out += draw(y, 2.0, a * 1.15 * flick, 1.0)
    for _ in range(3):
        j, way, long = int(60 + 390 * r.random()), 1 if r.random() < .5 else -1, 60 + 90 * r.random()
        x0, down = X1[j], -1 if y[j] > 0 else 1
        b = path(24, *sorted((x0, x0 + way * long)), *((y[j], y[j] + down * 45)[::way]), 16)
        u = (X1 - x0) * way / long
        out += draw(b, 1.1, a * .6 * flick, (u > 0) * np.clip(1.2 - u, 0, 1) * (u < 1))
    out += (np.exp(-np.abs(Y - y) / 26) * .14 * a)[..., None] * FROST


def lightning(q, m, v):
    """The storm comes in. Kick: thunder behind the clouds, and for a moment one sees them far away, walking off over the hills, up into the clouds.
    Snare: a bolt from one end to the other."""
    big = m.hit("kick", .2, .8)
    v.out += night(m, .8, 46, None, .75 * big, at=100)
    mix(v.out, 0, land(2))
    for x, w in ((-170, 11), (-128, 12), (62, 15), (112, 14), (196, 9)):
        s = math.sin(m.beat * math.pi / 2 + x)
        leg(v.out, x + 9 * q.bar, -9 - .4 * w + 2 * max(0, s), w, front=FROST * .02, rim=COLD * .25 * big, lean=.1 * s)
    n, a, w = m.last("snare", .5)
    bolt(v.out, n, a, w)
    leftover(m, v)
    v.lamp(0, 0, COLD * .7 * fall(a, .2), 260, 20)
    v.shake = 4 * big * math.cos(m.last("kick", .8)[1] * 60)


def hold_on(q, m, v):
    """The thin bar. The sky breathes in: its light draws together over the middle."""
    x = 1 - q.beat / 4
    v.out += night(m, 1.0, 20, None, .35 * (1 - x), at=400) * np.exp(-np.square(X / (40 + 260 * x)))[..., None] + stars(m, .7 * (1 - x))
    v.cold = 0
    v.edge(S.field(.6 * m.hit("snare", .1, .5)), WHITE)


def fire_and_ice(q, m, v):
    """More sky than wall. The kick is the sky, the snare is fire on what is left of the concrete, the growl is wind: a front that runs through the
    clouds, one push with each note."""
    big = m.hit("kick", .18, .8)
    snare = exp(-(m.beat % 2 - 1) * BEAT / .13) if m.beat % 2 >= .999 else 0
    i, a = growl(m)
    at = ((i - 1 + min(1, a / .1)) * .22) % 1 * 700 - 350
    v.out += night(m, .75, 60, None, .85 * big, at=(i - 1 + min(1, a / .1)) * 34)
    k = int(m.pos * 90) % 900
    front = at - X + .5 * Y
    v.out += SKY(np.where(front > 0, np.exp(-front / 110), np.exp(np.minimum(front, 0) / 6)) * (.35 + .9 * CLOUD[:, k:k + W]) * 1.0)
    v.lamp(0, -30, SODIUM * 1.5 * snare, 300, 18)
    v.edge(S.field(snare), SODIUM)
    v.shake = 5 * big * math.cos(m.last("kick", .8)[1] * 60)


@lru_cache(maxsize=1)
def _tall():
    """Clouds to fall through: 2048 rows, drawn out downward."""
    y = np.arange(2048 + H, dtype=np.float32)
    parts = [sum(S.noise(X / 100 * 2 ** k + 5 * k, ((31.5 - y[i:i + H]) / 96 * 2 ** k)[:, None], 0, 80 + k) * w for k, w in enumerate((.5, .28, .18, .12))) / 1.08 for i in range(0, 2048, H)]
    c = np.concatenate(parts + [parts[0]])
    return (np.clip((c - .4) * 3.6, 0, 1.15) * (.55 + .9 * np.clip((c - np.roll(c, 3, 1)) * 9 + .4, 0, 1))).astype(np.float32)


def open_sky(q, m, v):
    """The last pieces of the frame, and then we are lifted out. The clouds come down past us, faster and faster, white on every kick."""
    b, i = inbar(m)
    t = q.beat * BEAT
    big = m.hit("kick", .24, .8)
    at = int(140 * t + 70 * t * t + 6 * t ** 3 + 70) % 2048
    c = _tall()[2048 - at:2048 - at + H]
    v.out += SKY(np.clip(.2 + .1 * q.beat / 12 + c * (.62 + .65 * big) + .25 * big, 0, 1.4))
    s, on = B.chop(m)
    if on and (b == 160 or (b == 159 and i >= 12)):
        part = (np.floor((X + 256) / 86) + s) % 3 == 0 if b == 159 or i < 4 else (np.floor((X + 256) / 128) + s) % 2 == 0 if i < 10 else X > -999
        v.out += np.broadcast_to(part, (H, W))[..., None] * (WHITE * .9)
    if b < 160:
        leftover(m, v)
    v.lamp(0, 0, COLD * .8 * big, 260, 20)
    v.shake = 4 * big * math.cos(m.last("kick", .8)[1] * 60)


# ── after it: above the clouds ──

SEA = 3.0                                                                                 # where they end
_DEEP = np.maximum(SEA + 4 - Y, 1.0)
_SEA_U, _SEA_V = X * 13 / _DEEP, 420 / _DEEP
_SEA_ON = np.clip((SEA - Y) / 2, 0, 1)


def clouds_below(m, light, speed=9.0, own=None):
    """A sea of clouds in the moonlight, as far as one can see. It drifts toward us."""
    v = _SEA_V + m.pos * speed
    a = S.noise(_SEA_U / 17 + 30, v / 13, 0, 90)
    b = S.noise(_SEA_U / 17 + 30, v / 13 + .28, 0, 90)
    c = np.clip(.42 + (a - b) * 2.4, 0, 1) * (.35 + .8 * a)
    far = np.clip(_DEEP / 26, .16, 1) * .75 + .45 * np.exp(-np.square((SEA - Y) / 3))
    return c * far * _SEA_ON * light if own is None else c * _SEA_ON * own


def silence(q, m, v):
    """Three last thunders, below us now. We are above the clouds, and it is quiet, and there are stars."""
    t = q.beat * BEAT
    n, ka, _ = m.last("kick")
    away = exp(-t / .6) * exp(-ka / .22) if t < 1.6 else 0
    out_ = 1 - rise((q.bar - 2.2) / 5)
    v.clear = True
    up = rise(q.beat / 3)
    level = .25 + .75 * out_
    v.out += SKY(clouds_below(m, (1.0 * level * up + .1)) + clouds_below(m, 0, own=np.exp(-np.square((X - (n * 190 % 420 - 210)) / 90))) * 1.3 * away)
    v.out += SKY(np.clip(.22 - .0 * Y - np.abs(Y - SEA) / 90, 0, 1) * level * up)
    v.out += stars(m, up * (.35 + .65 * out_), low=SEA + 2)
    d = np.hypot(X + 118, Y - 17)
    v.out += ((np.clip(9.5 - d, 0, 1) * .85 + .25 * np.exp(-np.maximum(0, d - 9) / 14)) * up * level)[..., None] * (COLD * .5 + .5)
    v.out *= (1 - rise((q.bar - 7) / 1))


def still_there(q, m, v):
    """The stars go out one by one. When it is black, the line of the radar comes by once more, and draws the clouds. And under them something answers:
    it glows, it turns, it looks up; and goes out."""
    v.clear = True
    if q.bar < 3:
        gone = q.bar / 2.0 > rnd(np.arange(len(STARRY[0])), 30)
        v.out += stars(m, .8 * rise(1 + q.bar * 4), ~gone, SEA + 2)
    turn = (q.bar - 2.2) / 1.5
    if 0 < turn < 2.2:
        late = turn - (_BEND + 256) / 512
        lit = np.where(late > 0, np.clip(1 - late / .75, 0, 1) ** 2, 0)
        v.g += ((np.clip(1.6 - np.abs(late - .004) / .0045, 0, 1) * .8 + lit * .07 * _ARCS) + clouds_below(m, 0, own=lit * .75))[..., None] * PHOSPHOR
    seen = (q.bar - 2.95) * 4 * BEAT
    if 0 <= seen < 3.2:
        x = 30
        on = rise(seen / .8) * (1 - rise((seen - 2.2) / .8))
        glow = np.exp(-np.square((X - x) / (40 + 110 * on)) - np.square((Y + 6) / 26)) * on
        v.g *= (1 - np.clip(1.6 * glow, 0, 1))[..., None]                                 # its light is stronger than ours
        v.out += (clouds_below(m, 0, own=glow * 1.9) + .12 * glow)[..., None] * (RED + .015)
        eye(v.out, x, -4, 25, .12 + .88 * rise((seen - .5) / .8), on, RED + .02, on, 1 - 2 * rise((seen - .9) / .5) + rise((seen - 1.5) / .4))


# ── what the show calls ──────────────────────────────────────────────────────────────────────────────────────────────

FULL = {"first_bomb", "short_circuit", "second_bomb", "roof_goes"}                         # those that may paint the whole screen white themselves


def draw(name, q, m, r):
    """The picture for one frame, for the scene of that name in bunker_buster.py."""
    v = View(m)
    scene = globals()[name]
    if (scene(q, m, v, r) if name in FULL else scene(q, m, v)) is not True:
        v.done(r)


# the eight lamps over the booth hang right in front of the screen: where it has its moments they are a blink, not a light
BLINK = dict(first_bomb=.14, second_bomb=.16, roof_goes=.12, open_sky=.14, lightning=.2, silence=.25, two_eyes=0, target=0, embers=.2, bombs=.25, burning_cracks=.25)


def give_way(name, m, heads):
    if name in BLINK:
        heads.dim[B.BOOTH] = np.minimum(heads.dim[B.BOOTH], fall(m.last("kick", .65)[1], BLINK[name]) if BLINK[name] else 0)
