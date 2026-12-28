"""What the LED screen shows while "Down Low" plays: the way down, and what is there. Everything has a surface, and one sees it only where light falls on it or comes out of it.

    the leaves    canopy(): three storeys of them from below, thin enough to let the light through; the chord goes through them like wind, the voice like sun
    the wall      shaft(): earth, stones and roots, fourteen screens high, lit by the grain that falls past it. Every kick is a drop
    the bottom    floor(): ground in the dark, and threads that grow out of the grain
    the growth    growth(): a wall of roots four screens high, and the bass is where we look (Deep.y): 40 at its top, 28 at its bottom, where all light gathers and trembles
    the caps      Caps, shine(): mushrooms as large as rooms, and the nave of funnels they have grown into by the last drop. Worked out once for every pixel as a camera would see them (which gill, how
                  far from the stem, how far away); after that only the light in them moves: the kick snaps the gills open, the chord holds them there
    the wood      wood(): the forest at night. The mist shines, the trunks stand before it; in the second half of the break the voice carries a light through it
    the grain     grain(): the voice. And what it turns into: cloud(), the snare, and climb(), the voice between two phrases

There are no words here. Same clock, tables and colours as down_low.py.

A picture in here is three planes, (3, 64, 512), red, green and blue, and most of the time only one, how bright: a table of colours makes light of it at the end. drawn() puts them together.
"""
from __future__ import annotations

from functools import lru_cache
from math import cos, exp, pi, sin, sqrt

import numpy as np

from .. import screen as S
from . import down_low as R
from .down_low import KICK, SNARE, Deep, along, breath, depth, ease, gate, hit, since, when

X, Y, W, H = S.X, S.Y, S.W, S.H
TAU = 2 * pi
rgb = lambda c: np.asarray(c, np.float32)[:, None, None]  # noqa: E731     a colour, for three planes
planes = lambda t: np.ascontiguousarray(np.asarray(t, np.float32).T)  # noqa: E731
SUN, DAY, EARTH = planes(R.SUN), planes(R.DAY), planes(R.EARTH)
f32 = np.float32


def paint(v, colours):
    """0..1 to light, by one of the tables: three planes."""
    return colours.take((np.clip(v, 0, 1) * 511).astype(np.int32), 1)


@lru_cache(16)
def _soften(n, step, r):
    """A matrix that makes n lights out of n / step, soft by about r. Outside there is none."""
    sigma = sqrt(max(.3, r * r - (step * step - 1) / 12))
    d = (np.arange(n) + .5)[:, None] - (np.arange(n // step) + .5) * step
    m = np.exp(-.5 * (d / sigma) ** 2) / (sigma * sqrt(TAU))
    return np.where(m > 1e-5, m, 0).astype(f32)


def soft(d, rx, ry, sx=4, sy=4):
    """Softer, by about rx and ry pixels: the light that things throw round them. Added up over sx x sy pixels first, that is nearly the whole work saved."""
    h, w = d.shape
    d = np.add.reduceat(d, np.arange(0, h, sy), 0) if sy > 1 else d
    d = d.reshape(h // sy, w // sx, sx).sum(2)
    return _soften(h, sy, ry) @ d @ _soften(w, sx, rx).T


# ── roots: tubes along a path, drawn once on something larger than the screen ─────────────
class Tubes:
    """Many roots on a canvas (high, wide). For each pixel: how far along its root (s), across it (t, -1..1), which one (own, 0..1), how thick there (r), whether there is one at all (on), and how it is turned (nx, ny, nz)."""

    def __init__(self, high, wide):
        self.shape, self.at, self.parts, self.n = (high, wide), np.full(high * wide, -1, np.int32), [], 0

    def add(self, x, y, r, s, own):
        """Paths side by side, (how many, points), rows count downward. The later ones lie in front."""
        fine = max(1, int(np.ceil(float(np.hypot(np.diff(x, axis=1), np.diff(y, axis=1)).max()) / .8)))
        n = x.shape[1]
        u = np.linspace(0, n - 1, (n - 1) * fine + 1)
        i = np.minimum(u.astype(int), n - 2)
        f = (u - i).astype(f32)
        x, y, r, s = (a[:, i] + (a[:, i + 1] - a[:, i]) * f for a in (np.asarray(b, f32) for b in (x, y, r, s)))
        dx, dy = np.gradient(x, axis=1), np.gradient(y, axis=1)
        q = 1 / np.maximum(np.hypot(dx, dy), 1e-3)
        ax, ay = -dy * q, dx * q
        k = int(np.ceil(2 * (float(r.max()) + .8) / .75)) + 1
        t = np.linspace(-1, 1, k, dtype=f32) * ((r + .8) / np.maximum(r, .3))[..., None]
        px, py = x[..., None] + ax[..., None] * t * r[..., None], y[..., None] + ay[..., None] * t * r[..., None]
        ok = np.flatnonzero((r[..., None] > .25) & (np.abs(t) * r[..., None] < r[..., None] + .8) & (px >= 0) & (px < self.shape[1] - .01) & (py >= 0) & (py < self.shape[0] - .01))
        self.at[py.ravel()[ok].astype(np.int32) * self.shape[1] + px.ravel()[ok].astype(np.int32)] = self.n + np.arange(len(ok), dtype=np.int32)
        a = np.arange(x.size, dtype=np.int32).repeat(k)[ok]
        self.parts.append((s.ravel()[a], t.ravel()[ok], np.broadcast_to(np.asarray(own, f32)[:, None], x.shape).ravel()[a], r.ravel()[a], ax.ravel()[a], ay.ravel()[a]))
        self.n += len(ok)

    def done(self):
        s, t, own, r, ax, ay = (np.concatenate(c + (np.zeros(1, f32),)) for c in zip(*self.parts))
        i, sh = self.at, self.shape
        self.s, self.own, self.r = (c[i].reshape(sh) for c in (s, own, r))
        t = t[i].reshape(sh)
        self.on = np.where(i.reshape(sh) >= 0, np.clip((1 - np.abs(t)) * self.r + .8, 0, 1) * np.clip(self.r * 1.2, 0, 1), 0).astype(f32)
        self.t = np.clip(t, -1, 1)
        self.nz = np.sqrt(1 - self.t ** 2 * .96) * self.on
        self.nx, self.ny = ax[i].reshape(sh) * self.t * self.on, -ay[i].reshape(sh) * self.t * self.on          # ny counts upward, as Y does
        del self.at, self.parts
        return self


def grow(rng, x, y, a, r, s, steps, step=3.0, wild=.16, pull=0.0, down=pi / 2, thin=.75):
    """Roots, all at once: from (x, y) with angle a they wander on. pull: how strongly they turn to `down`. thin: how much of its thickness a root has lost at its end. Returns paths for Tubes.add, and their angles."""
    n = len(x)
    bend = np.cumsum(rng.normal(0, wild, (n, steps)), 1)
    ang = np.empty((n, steps), f32)
    cur = np.asarray(a, f32).copy()
    kick = np.diff(bend, axis=1, prepend=0)
    slow = np.zeros(n, f32)
    for k in range(steps):                                   # smooth: the turning itself changes slowly
        slow = slow * .72 + kick[:, k]
        cur = cur + slow * .45 + pull * np.sin(down - cur)
        ang[:, k] = cur
    px = x[:, None] + np.cumsum(np.cos(ang), 1) * step
    py = y[:, None] + np.cumsum(np.sin(ang), 1) * step
    u = np.linspace(0, 1, steps, dtype=f32)[None]
    return px, py, r[:, None] * (1 - thin * u) * np.clip((1.02 - u) * 9, 0, 1), s[:, None] + u * steps * step, ang


def branch(rng, of, many, back=.95, turn=.9):
    """Where new ones begin on old ones: (x, y, angle, r there, s there), `many` of them."""
    x, y, r, s, ang = of
    i, k = rng.integers(0, len(x), many), (rng.random(many) ** .8 * back * x.shape[1]).astype(int)
    side = np.where(rng.random(many) > .5, 1, -1)
    return x[i, k], y[i, k], ang[i, k] + side * (.35 + turn * rng.random(many)), r[i, k], s[i, k]


# ── ground: earth, and the stones in it ───────────────────────────────────────────────────
def _hills(high, wide, fx, fy, seed, octaves=3):
    """Noise of any size, 0..1: hills fx wide and fy high."""
    out, much, total = 0.0, 1.0, 0.0
    x, y = np.arange(wide, dtype=f32)[None], np.arange(high, dtype=f32)[:, None]
    for k in range(octaves):
        out = out + S.noise(x * (2 ** k / fx) + 7.3 * k, y * (2 ** k / fy) + 3.1 * k, .37 * k, seed + k) * much
        total += much
        much *= .55
    return (out / total).astype(f32)


def _slope(h, much):
    """The way a surface of height h is turned: (nx, ny, nz), ny upward."""
    gx, gy = np.empty_like(h), np.empty_like(h)
    gx[:, 1:-1], gx[:, 0], gx[:, -1] = (h[:, 2:] - h[:, :-2]) * -.5 * much, 0, 0
    gy[1:-1], gy[0], gy[-1] = (h[2:] - h[:-2]) * .5 * much, 0, 0
    nz = 1 / np.sqrt(1 + gx * gx + gy * gy)
    return gx * nz, gy * nz, nz


# ── the growth: a wall of roots and threads, four screens high. The bass is where we look ─
WH, WW = 360, 520                                        # its rows and columns; the top of it is near the surface, the bottom is the bottom


@lru_cache(1)
def _growth():
    rng = np.random.default_rng(7)
    c = Tubes(WH, WW)
    n = 9                                                    # the thick ones come from above and get thinner on their way down
    x = np.linspace(-10, WW + 10, n) + rng.normal(0, 16, n)
    trunks = grow(rng, x, np.full(n, -16.), pi / 2 + rng.normal(0, .5, n), rng.uniform(6, 13, n), np.zeros(n), 150, 3.0, .13, .05, pi / 2, .72)
    a = branch(rng, trunks, 54)
    limbs = grow(rng, *a[:2], a[2], np.clip(a[3] * .5, 1.6, 5), a[4], 74, 3.0, .15, .03, pi / 2, .75)
    b = [np.concatenate(z) for z in zip(branch(rng, limbs, 140), branch(rng, trunks, 100))]
    twigs = grow(rng, *b[:2], b[2], np.clip(b[3] * .5, .8, 1.5), b[4], 50, 2.6, .17, .0, 0, .5)
    d = [np.concatenate(z) for z in zip(branch(rng, twigs, 620, .98, .7), branch(rng, limbs, 200, .98, .7))]
    hairs = grow(rng, *d[:2], d[2], np.full(820, .5), d[4], 24, 2.4, .20, 0, 0, .1)
    for g in (hairs, twigs, limbs, trunks):
        c.add(g[0], g[1], g[2], g[3], rng.random(len(g[0])))
    c.done()
    grain = _hills(WH, WW, 3.0, 3.0, 40, 2)
    cord = .62 + .38 * np.sin(c.t * (2.2 + .75 * c.r) + 5 * c.own + 1.6 * np.sin(c.s * .045 + 9 * c.own))          # fibres that run along it, slowly turning
    c.inner = c.on * (.10 + .90 * c.nz ** 3) * np.where(c.r > 1.6, cord * (.72 + .56 * grain), np.where(c.r > .7, .9, .42))
    c.skin = c.on * (.35 + .65 * grain) * np.where(c.r > 1.6, .55 + .45 * cord, .8)
    h = _hills(WH, WW, 34, 16, 50, 4) * 14 + _hills(WH, WW, 5, 4, 60, 2) * 2.2
    c.sx, c.sy, c.sz = _slope(h, 1.0)
    c.felt = np.clip(_hills(H, W, 30, 2.4, 77, 2) * 2.4 - .70, 0, 1.3)                                       # the bed at the very bottom: matted threads
    c.soil = (.25 + .75 * _hills(WH, WW, 60, 26, 70, 3)) * (1 - c.on)
    return c


def growth(m, y, amp, colours, reach=None, kick=0.0, base=.05, beads=0.0, run=1.0, fresh=0.0, turn=False, thin=0.0):
    """The wall at the height y, 0 .. 1, where 1 is the bottom of everything. amp: how much light runs in it; reach: 0..1 for each pixel, where the light has got to; kick: everything flares;
    beads: grains of amber that run down inside the roots; run: how fast; fresh: seconds since the light has come down here; turn: the same wall from its other end."""
    g = _growth()
    y0 = min(max(y, 0), 1.03) * (WH - H - 10)
    j, f = int(y0), f32(y0 - int(y0))
    cols = slice(3 + W, 3, -1) if turn else slice(4, 4 + W)
    at = (slice(j, j + H), cols)
    s, own, skin, nz = g.s[at], g.own[at], g.skin[at], g.nz[at]
    inner = g.inner[at] + (g.inner[j + 1:j + 1 + H, cols] - g.inner[at]) * f
    w = s * f32(.05) - f32(1.7 * run * R.pace(m)) + 5 * own      # light on its way down, wave after wave
    w = .5 + .5 * np.sin(w)
    e = inner * (base + amp * (.26 + .85 * w * w) + kick * .6 + thin * (g.r[at] < 1.6))
    if reach is not None:
        e = e * reach
    low = ease(y, .72, 1.0)
    if low > .01:                                            # at the bottom the light has nowhere left to go: it gathers there
        up = -32 - Y                                         # how far over the lower edge, below 0
        e = e * (1 - low + low * (.10 + 1.7 * np.exp(up / 15)))
        shake = 1.8 * np.sin(X * .049 + 1) * cos(29 * m.pos) + 1.2 * np.sin(X * .083) * sin(41 * m.pos)                 # and trembles
        splash = 17 * exp(-fresh / .22) * np.exp(-((np.abs(X) - 760 * fresh) / 70) ** 2) if 0 < fresh < 1.2 else 0      # what has fallen comes up again once, and runs off to both sides
        top = 17 + 6 * np.sin(X * .021 + 2) + 4 * np.sin(X * .057) + shake + splash
        lie = np.clip((up + top * low) / 9, 0, 1)
        e = e + lie * (.36 + .44 * g.felt) * low * (.08 * base + .90 * amp + .3 * kick) * (.74 + .26 * np.sin(X * .031 - 7 * m.pos)) * (.55 + .60 * np.exp(up / 9))
    halo = soft(e, 13, 9) * 2.4
    v = 1.05 * e + halo * (.42 * skin * (.4 + .6 * nz) + .62 * g.soil[at] * (.30 + .7 * g.sz[at] + 1.6 * g.sy[at]) + .05)
    if low > .01:
        v = v + low * (.84 * (1 - np.exp(-1.35 * v)) - v)    # deep blue, never white
    pic = paint(v, colours)
    if beads > .01:                                          # one bead every 90 pixels of a root
        b = np.exp(-((((s * f32(1 / 90) - f32(.30 * run * R.pace(m)) + 3 * own) % 1) - .5) * 14) ** 2) * g.on[at] * (g.r[at] > .7) * beads
        near = soft(b, 7, 6) * 1.5
        pic *= 1 - np.minimum(.85, b + .5 * near)
        pic += paint(b * (.4 + .7 * nz) + near * (.10 + .5 * skin + .35 * g.soil[at]), SUN)
    return pic


# ── caps: mushrooms as large as a room, seen from below. Looked up once for every pixel, then only the light moves ───────────────────────────
@lru_cache(1)
def _floor():
    """The ground they stand on, 256 x 256, without a seam worth mentioning: how light it is."""
    h = _hills(256, 256, 22, 22, 81, 4) * 9 + _hills(256, 256, 4, 4, 82, 2) * 2.4
    x, y, z = _slope(h, 1.0)
    return np.clip(.25 + .75 * z + .9 * y - .5 * x, 0, 1.3).astype(f32) * (.35 + .65 * _hills(256, 256, 40, 40, 83, 2))


class Caps:
    """What a camera sees that stands under some caps and looks up. caps: [(x, z, height, radius, how domed (less than 0: a funnel), radius of the stem)] in metres, the camera is at 0, z goes away from it, up is how far it looks up, wide > 1 shows more to the sides.
    For each pixel: round the stem (a, in turns), out from it (rho, 0 .. 1 at the brim), how far away (z), what it is (cap, stem, ground), which one (own)."""

    def __init__(self, caps, lens=150.0, up=.0, y0=0.0, seed=1, n=24, ground=1.3, far=16.0, wavy=1.0, wide=1.0):
        dx, dy = np.broadcast_arrays(X * (wide / lens), (Y + y0) / lens)
        c, s_ = cos(up), sin(up)
        dy, dz = (dy * c + s_).astype(f32), (c - dy * s_).astype(f32)
        near = np.full(H * W, 1e9, f32)
        self.a, self.rho, self.own, self.cap, self.stem, self.side = (np.zeros(H * W, f32) for _ in range(6))
        rnd = np.random.default_rng(seed).random((len(caps), 4)).astype(f32)
        dx, dy, dz = (np.ascontiguousarray(z).ravel() for z in (dx, dy, dz))
        flat = dx * dx + dz * dz
        for k, (cx, cz, high, rad, dome, rs) in enumerate(caps):
            cx, cz, high, rad, dome, rs = (f32(z) for z in (cx, cz, high, rad, dome, rs))
            along_, q = dx * cx + dz * cz, dome / rad ** 2
            A, B, C = q * flat, dy - 2 * q * along_, q * (cx * cx + cz * cz) - high - dome           # the underside: y = high + dome * (1 - (rho / rad)^2)
            D = B * B - 4 * A * C
            i = np.flatnonzero(D > 0)
            root = np.sqrt(D[i])
            for sign in (-1, 1):
                t = (sign * root - B[i]) / (2 * A[i])
                px, pz = t * dx[i] - cx, t * dz[i] - cz
                g = (t > .05) & (t < near[i]) & (px * px + pz * pz < (1.1 * rad) ** 2)
                at, t, px, pz = i[g], t[g], px[g], pz[g]     # only these pixels can be this cap
                a = np.arctan2(pz, px)
                rho = np.sqrt(px * px + pz * pz) / (rad * (1 + f32(wavy) * (f32(.055) * np.sin(3 * a + f32(TAU) * rnd[k, 1]) + f32(.030) * np.sin(7 * a + f32(TAU) * rnd[k, 2]) + f32(.012) * np.sin(17 * a + 1))))
                g = rho < 1
                at = at[g]
                near[at], self.a[at], self.rho[at], self.own[at], self.cap[at], self.stem[at] = t[g], a[g] / f32(TAU) + f32(.5), rho[g], rnd[k, 0], 1, 0
            top, D0 = high + dome, cx * cx + cz * cz
            big = 3 * rs
            i = np.flatnonzero((4 * along_ * along_ > 4 * flat * (D0 - big * big)) & (along_ > 0))
            f, b, y_ = flat[i], -2 * along_[i], dy[i]
            r = rs
            for _ in range(5):                               # the stem opens like a trumpet where it meets the gills
                D = b * b - 4 * f * (D0 - r * r)
                t = (-b - np.sqrt(np.maximum(D, 0))) / (2 * f)
                y = t * y_
                r = rs * (1 + (f32(1.9) if dome > 0 else 1) * np.exp(np.minimum(0, y - top) / (f32(.15) * rad if dome > 0 else f32(.34))) + f32(.12) * np.sin(f32(1.7) * y + 6 * rnd[k, 3]))
            g = (D > 0) & (t > .05) & (t < near[i]) & (y < top) & (y > -ground)
            at, t, y = i[g], t[g], y[g]
            near[at], self.a[at], self.rho[at], self.own[at] = t, np.arctan2(t * dz[at] - cz, t * dx[at] - cx) / f32(TAU) + f32(.5), np.clip((top - y) / (f32(2.2) * rad), 0, 1), rnd[k, 0]
            self.cap[at], self.stem[at], self.side[at] = 0, 1, np.clip((t * dx[at] - cx) / r[g], -1, 1)
        near, dx, dy, dz = (z.reshape(H, W) for z in (near, dx, dy, dz))
        for name in ("a", "rho", "own", "cap", "stem", "side"):
            setattr(self, name, getattr(self, name).reshape(H, W))
        t = np.where(dy < -1e-3, -ground / np.minimum(dy, -1e-3), 1e9)
        on = (t < near) & (t < 60)
        gx, gz = t * dx, t * dz
        self.ground = np.zeros((H, W), f32)
        light = sum(np.exp(-((gx - c[0]) ** 2 + (gz - c[1]) ** 2) / (c[3] * 1.1) ** 2) for c in caps)
        self.ground[on] = (_floor()[(gz[on] * 26).astype(int) & 255, (gx[on] * 26).astype(int) & 255] * np.minimum(1.2, light[on])).astype(f32)
        near[on] = t[on]
        self.z = np.where(near < 1e8, near, 99).astype(f32)
        self.air = np.exp(-np.minimum(self.z, 90) / far).astype(f32)
        self.grain = _hills(H, W, 2.6, 7, 90 + seed, 2)
        out = np.maximum(np.abs(np.diff(self.z, axis=0, prepend=self.z[:1])), np.abs(np.diff(self.z, axis=1, prepend=self.z[:, :1])))
        self.edge = np.clip(1 - np.maximum(out - .5, 0) * .5, .3, 1).astype(f32)
        self.n = n
        g = self.a * n
        g = np.maximum(np.abs(np.diff(g, axis=1, prepend=g[:, :1])), np.abs(np.diff(g, axis=0, prepend=g[:1])))
        g = np.where(g > .5 * n, 0, g)
        self.clear = [np.clip(1.7 - 3.7 * g * k, 0, 1).astype(f32) for k in (1, 2, 4)]                             # where they stand closer than the lamps they are one even shimmer
        self.new = [np.clip((self.rho - .20) * 9, 0, 1), np.clip((self.rho - .46) * 7, 0, 1)]                       # shorter gills begin further out, wherever there is room
        self.width = np.clip(.42 / np.maximum(self.rho * 5, .8), .10, .5).astype(f32)                                # a gill is as thick outside as inside, so the gaps get wider
        self.brim = np.clip((self.rho - .955) * 34, 0, 1) * self.cap
        self.body = np.sqrt(np.maximum(0, 1 - self.side ** 2)) * self.stem
        self.cord = .6 + .4 * np.cos(TAU * 9 * self.a + 3 * self.grain)
        self.under = self.stem * np.exp(-self.rho * 4.5)
        edge = np.zeros((H, W), f32)                         # the ribs: where one cap meets the next
        o = self.own * self.cap
        edge[:, 1:] = np.abs(np.diff(o, axis=1)) > 1e-4
        edge[1:] = np.maximum(edge[1:], np.abs(np.diff(o, axis=0)) > 1e-4)
        self.ribs = np.minimum(1, .75 * edge * self.cap + 1.1 * soft(edge * self.cap, 1.6, 1.3, 1, 1)) * self.air


def shine(c, open_=.5, twist=0.0, amp=1.0, base=.04, pulse=None, turn=0.0, lamp=0.0):
    """The light of the gills, 0..1. It comes from their roots, and one sees it between them. open_: how far they stand apart; twist: they lean, as a shutter turns; pulse: light for each pixel on top;
    lamp: light on the stems and the ground."""
    a = c.a + turn + twist * c.rho * c.rho
    p = a * c.n
    shut = 0
    for much, clear, new in ((1, c.clear[0], 1), (2, c.clear[1], c.new[0]), (4, c.clear[2], c.new[1])):
        q = p * much
        f = np.abs((q - np.floor(q)) * 2 - 1)                                # 1 on the edge of a gill, 0 in the gap
        g = np.clip((f - .92 + (1.0 - .8 * open_) * (.45 + .3 * c.width)) * 4.5, 0, 1)
        g = (g * clear + (1 - clear) * (.75 - .55 * open_)) * new
        shut = np.maximum(shut, g)
        if much == 1:
            lip = np.clip((f - .84) * 6, 0, 1) * clear
    light = base + amp * (1 - .50 * c.rho)
    if pulse is not None:
        light = light + pulse
    gap = 1 - shut
    v = c.cap * light * (gap * (.62 + .55 * c.grain) + .10 + .16 * lip) + c.brim * (.25 + .5 * light)
    st = c.body * (.25 + .75 * c.cord) * (.55 + .6 * c.grain) * (.05 + .95 * c.under) + .22 * np.abs(c.side) ** 7
    v = (v + st * light + c.ground * (lamp + .30 * light)) * c.air * c.edge
    v[1:-1] = .7 * v[1:-1] + .15 * (v[:-2] + v[2:])          # no hard steps at the brims
    return .96 * (1 - np.exp(-1.22 * v))                     # and bright is never pale


@lru_cache(8)
def _view(kind):
    if kind == "one":                                        # right under one of them
        return Caps([(0, 4.6, .9, 6.6, 1.7, .42), (-15, 13, 3, 6, 1.5, .5), (15, 14, 2.6, 6, 1.5, .5)], 120, .36, 0)
    if kind == "near":                                       # beside a stem, with the brim far away
        return Caps([(-2.7, 2.7, .55, 5.2, 1.3, .34), (9.5, 9.0, 1.0, 6.5, 1.8, .45), (-16, 12, 2.0, 6, 1.6, .5)], 135, .30, 0, 6, 30)
    if kind == "group":
        return Caps([(-3.4, 5.2, 1.0, 3.9, 1.5, .30), (4.4, 7.0, .7, 4.4, 1.7, .36), (.6, 13, 2.8, 5.0, 1.8, .4), (-13, 13, 1.6, 6, 1.6, .5), (14, 14, 2.2, 6, 1.6, .5)], 118, .22, 0, 2, 18)
    if kind == "nave":                                       # funnels, side by side: their gills run down to the stem, and between them stand pointed arches
        rows = [(s_ * x, z + k, 3.15, 3.5, -2.5, .23) for k, x, n in ((0, 2.75, 10), (2.1, 8.2, 7), (0, 13.6, 5)) for z in 2.7 + 4.2 * np.arange(n) for s_ in (-1, 1)]
        return Caps(rows, 74, .27, 0, 3, 24, .95, 20, .4)
    def ring(n, r, high, rad, off):
        return [(r * cos(TAU * (k + off) / n), r * sin(TAU * (k + off) / n), high, rad, -2.2, .17) for k in range(n)]
    if kind == "rose":                                       # the crossing of the nave: we stand between six of them and look straight up
        return Caps(ring(6, 2.4, 3.6, 2.45, 0) + ring(12, 6.2, 4.2, 2.9, 0), 60, 1.53, 0, 3, 16, 1, 60, .35, .5)
    if kind == "rose2":                                      # the same, half a step further round, and from lower down
        return Caps(ring(6, 2.4, 3.6, 2.45, .5) + ring(12, 6.2, 4.2, 2.9, .5), 48, 1.53, 0, 5, 14, 1, 60, .35, .38)


# ── the way down: a wall of earth, fourteen screens high ──────────────────────────────────
SH, SW = 896, 512


@lru_cache(1)
def _shaft():
    """Litter and fine roots on top, then earth, then clay with stones in it, then rock: how it is turned to the light, how light it is, and the roots in it. Three times: as it is, and smeared by the speed."""
    rng = np.random.default_rng(21)
    deep = np.linspace(0, 1, SH, dtype=f32)[:, None]
    layer = _hills(SH, SW, 160, 50, 30, 3)
    h = _hills(SH, SW, 46, 13, 31, 4) * (10 + 12 * deep) + _hills(SH, SW, 4.5, 3.5, 34, 2) * (3.4 - 1.6 * deep)
    tone = .34 + .34 * _hills(SH, SW, 5, 4, 36, 2) + .30 * np.sin(26 * deep + 5 * layer) * np.clip(deep * 3, 0, 1)
    stone = np.zeros((SH, SW), f32)
    for _ in range(230):                                     # small ones near the top, large ones further down
        y = rng.random() ** .75 * SH
        r = (3 + 25 * (y / SH) ** .8 * rng.random() ** 1.4) + 3 * rng.random()
        x, ry, tilt = rng.random() * SW, r * rng.uniform(.55, .85), rng.normal(0, .3)
        q = 1.5 * r + 2
        j0, j1, i0, i1 = max(0, int(y - q)), min(SH, int(y + q)), max(0, int(x - q)), min(SW, int(x + q))
        if j1 - j0 < 4 or i1 - i0 < 4:
            continue
        v, u = np.arange(j0, j1, dtype=f32)[:, None] - f32(y), np.arange(i0, i1, dtype=f32)[None] - f32(x)
        ang = np.arctan2(v, u)
        u, v = u * f32(cos(tilt)) + v * f32(sin(tilt)), v * f32(cos(tilt)) - u * f32(sin(tilt))
        o = rng.random(3) * TAU
        d = np.sqrt((u / f32(r)) ** 2 + (v / f32(ry)) ** 2) * (1 + .10 * np.sin(2 * ang + f32(o[0])) + .07 * np.sin(3 * ang + f32(o[1])) + .04 * np.sin(5 * ang + f32(o[2])))
        on = d < 1
        dome = np.sqrt(np.maximum(0, 1 - d ** 2.6)) * f32(r * .62)
        part = h[j0:j1, i0:i1]
        base = float(part[on].mean()) if on.any() else 0
        part[:] = np.where(on, base + dome + .30 * (part - base), part - 2.5 * np.exp(-np.maximum(d - 1, 0) * 7))
        tone[j0:j1, i0:i1] = np.where(on, .55 + .4 * rng.random() + .25 * (tone[j0:j1, i0:i1] - .5), tone[j0:j1, i0:i1] * (.45 + .55 * np.clip((d - 1) * 3, 0, 1)))
        stone[j0:j1, i0:i1] = np.where(on, 1, stone[j0:j1, i0:i1])
    nx, ny, nz = _slope(h, .85)
    c = Tubes(SH, SW)
    n = 26
    y = np.concatenate([np.full(12, -10.), rng.random(n - 12) * SH * .8])
    big = grow(rng, rng.random(n) * SW, y, pi / 2 + rng.normal(0, .8, n), rng.uniform(2.5, 8, n), y, 130, 3.2, .14, .04, pi / 2, .8)
    big = (*big[:2], big[2] * np.where(y[:, None] > 0, np.clip(np.linspace(0, 6, 130)[None], .1, 1), 1), *big[3:])                    # those that come out of the earth come out of it slowly
    a = branch(rng, big, 170)
    mid = grow(rng, *a[:2], a[2], np.clip(a[3] * .45, .9, 2.4), a[4], 50, 2.8, .18, .02, pi / 2, .7)
    b = [np.concatenate(z) for z in zip(branch(rng, mid, 420), branch(rng, big, 260))]
    fine = grow(rng, *b[:2], b[2], np.full(680, .55), b[4], 24, 2.4, .22, 0, 0, .2)
    for g in (fine, mid, big):
        c.add(g[0], g[1], g[2], g[3], rng.random(len(g[0])))
    c.done()
    keep = 1 - c.on
    nx, ny, nz = nx * keep + c.nx, ny * keep + c.ny, nz * keep + c.nz
    cord = .62 + .38 * np.sin(c.t * (2.2 + .75 * c.r) + 5 * c.own)
    tone = np.clip(tone, .05, 1.2) * keep * (1 - .8 * np.clip(soft(c.on, 5, 5) - c.on, 0, 1)) + c.on * (.62 + .30 * cord)
    out = []
    for blur in (0, 9, 40):
        maps = [nx * tone, ny * tone, nz * tone, c.on * (.15 + .85 * c.nz ** 3) * np.where(c.r > 1.6, cord, 1)]
        if blur:
            for k, z in enumerate(maps):
                q = np.cumsum(np.concatenate([z[-blur:], z, z[:blur + 1]]), 0, dtype=f32)
                maps[k] = (q[2 * blur + 1:2 * blur + 1 + SH] - q[:SH]) / (2 * blur + 1)
        out.append([np.concatenate([z, z[:H + 1]]).astype(f32) for z in maps])                    # it goes on for ever
    return out + [np.concatenate([z, z[:H + 1]]) for z in (c.s, c.own)]


def shaft(depth, x, y, light, speed=0.0, day=0.0, reach=95.0, alive=0.0, m=None):
    """The wall `depth` pixels down, lit by the grain at (x, y) before it, and from above by what is left of the day. speed: pixels a second. alive: how brightly the roots in it shine by themselves."""
    *maps, s, own = _shaft()
    if speed > 700:
        nx, ny, nz, root = maps[2]
    else:
        nx, ny, nz, root = maps[1 if speed > 230 else 0]
    j = int(depth) % SH
    f = f32(depth - int(depth))
    cut = lambda z: z[j:j + H] if speed > 60 else z[j:j + H] + (z[j + 1:j + 1 + H] - z[j:j + H]) * f  # noqa: E731
    nx, ny, nz = cut(nx), cut(ny), cut(nz)
    dx, dy = x - X, y - Y
    r2 = dx * dx + dy * dy
    k = 1 / np.sqrt(r2 + 20 * 20)
    v = np.maximum(0, (nx * dx + ny * dy + nz * 20) * k)
    v = v * (light * 1.7) / (1 + r2 * (1 / (reach * reach)))
    pic = paint(v, EARTH)
    if day > .01:
        pic += paint(np.maximum(0, ny * .9 + nz * .35 + nx * .2) * day * (.75 + .25 * Y / 32), DAY)
    if alive > .01:
        e = cut(root) * (.35 + .65 * (.5 + .5 * np.sin(s[j:j + H] * .06 - 10 * m.pos + 5 * own[j:j + H]))) * alive
        halo = soft(e, 12, 8) * 2.2
        pic += paint(e + halo * (.55 * nz + .6 * ny + .05), planes(R.GLOW[1]))
    return pic


def grain(pic, x, y, light=1.0, size=2.6, halo=26.0, tail=0.0):
    """The grain of daylight: small, and too bright to look at. tail: it falls, that many pixels are still lit behind it."""
    if light < .01:
        return
    r = min(170, int(halo * 3.2) + 4)
    at = slice(max(0, int(x + 256 - r)), min(W, int(x + 257 + r)))
    if at.stop - at.start < 2:
        return
    dx, dy = X[:, at] - x, Y - y
    d = np.sqrt(dx * dx + dy * dy)
    v = np.clip(size + .6 - d, 0, 1) + .75 * np.exp(-np.maximum(d - size, 0) / (size * 1.1)) + .30 * np.exp(-d / (halo * .33)) * np.clip((halo * 3 - d) / halo, 0, 1)
    if tail > 2:                                             # a thread of light over it
        v = v + .5 * np.clip(1.4 - np.abs(dx), 0, 1) * np.clip(1 - dy / tail, 0, 1) * (dy > 0)
    part = pic[:, :, at]
    part += paint(v * light, SUN)


# ── the surface: leaves against the last light, and the wood at night ─────────────────────
CW2 = 640


@lru_cache(1)
def _leaves():
    """Three storeys of leaves, seen from below, 80 x 640 each: how much light comes through (0..1), and how much of what is behind they cover. A leaf is thin: where two lie on each other it is darker, its ribs are lighter."""
    rng = np.random.default_rng(5)
    out = []
    for many, long, through in ((330, 26, .85), (120, 44, .62), (34, 92, .26)):
        lum, cover = np.zeros((80, CW2), f32), np.zeros((80, CW2), f32)
        for _ in range(many):
            x, y, a = rng.random() * CW2, rng.random() * 96 - 8, rng.random() * TAU
            n = long * rng.uniform(.6, 1.25)
            w = n * rng.uniform(.17, .25)
            r = n * .55
            j0, j1, i0, i1 = max(0, int(y - r)), min(80, int(y + r) + 1), max(0, int(x - r)), min(CW2, int(x + r) + 1)
            if j1 - j0 < 2 or i1 - i0 < 2:
                continue
            v, u = np.arange(j0, j1, dtype=f32)[:, None] - f32(y), np.arange(i0, i1, dtype=f32)[None] - f32(x)
            c, s_ = f32(cos(a)), f32(sin(a))
            p, q = (u * c + v * s_) / f32(n / 2), v * c - u * s_
            q = q - f32(rng.normal(0, .10) * n) * (1 - p * p)                     # its middle rib is bent
            edge = f32(w) * np.maximum(0, 1 - np.abs(p) ** 1.7) * (1.12 - .35 * p)                                     # pointed at the end
            on = np.clip(edge - np.abs(q) + .5, 0, 1)
            rib = np.exp(-(q / .9) ** 2) + .6 * np.exp(-((((p * 7 - np.abs(q) * f32(3.4 / w)) % 1) - .5) / .13) ** 2) * (np.abs(q) > .8)
            body = f32(through * rng.uniform(.55, 1.1)) * (.62 + .30 * np.minimum(rib, 1) + .22 * np.sign(q) * f32(rng.choice((-1, 1)))) * (1 - .35 * np.exp(-(edge - np.abs(q)) / 1.2))
            part, cov = lum[j0:j1, i0:i1], cover[j0:j1, i0:i1]
            part[:] = part * (1 - on) + on * body * (1 - .55 * cov)
            cov[:] = np.maximum(cov, on * .97)
        out.append((lum, cover))
    return out


def touched(m, light=1.0, x0=0.0, wide=230.0):
    """Where the voice puts its light: with every syllable another place. A mask."""
    v = 0.0
    loud = m.level("voice")
    for i, ago, s_ in zip(*m.recent("vocal", .6)):
        r = S.dice(3300 + int(i), 2)
        v = v + light * float(.45 + .55 * s_) * (.4 + .6 * loud) * exp(-ago / .17) * np.exp(-((X - x0 - (r[0] * 2 - 1) * wide) / 44) ** 2) * np.exp(-((Y - 40 * (r[1] - .5)) / 26) ** 2)
    return v


def canopy(m, sun=1.0, warmth=0.0, drift=0.0):
    """Looking up. The light wanders in the leaves, they hardly move. warmth: the voice, the low sun reaches a little further."""
    t = m.pos
    a, b, c = _leaves()
    sway = lambda k: (int(8 + 5 * sin(.21 * t + k) + drift * (6 + 14 * k)), int(60 + 14 * sin(.13 * t + 2 * k) + 9 * sin(.31 * t + k) * (1 + k)))  # noqa: E731
    v = .9 * S.noise(X / 90 + .05 * t, Y / 40 - .03 * t, .16 * t, 3) ** 1.5 + .25                                       # the sky
    patch = S.noise(X / 46 - .10 * t, Y / 22 + .06 * t, .25 * t, 4)              # and where the sun stands behind them just now
    lamp = np.clip(patch * 2.4 - .62, .08, 1.5)
    for k, (lum, cover) in enumerate((a, b, c)):
        j, i = sway(k)
        j = max(0, min(15, j))
        part, cov = lum[j:j + H, i:i + W], cover[j:j + H, i:i + W]
        v = v * (1 - cov) + part * cov
    i, ago = since(R.CHORD[0], t)
    if 0 <= i and ago < 1.5:                                 # the chord goes through them like wind
        lamp = lamp + .8 * float(R.CHORD[1][i]) * exp(-ago / .5) * np.exp(-((np.abs(X) - 420 * ago) / 90) ** 2)
    v = v * (lamp * (.55 + .75 * warmth) + touched(m, .95)) * sun
    return paint(v, DAY)


@lru_cache(1)
def _wood():
    """The forest at night: branches and three rows of trunks, 64 x 768, each with its bark, and on some of them shelves that shine. For each row: how it is turned to the light, how light it is, what it covers, the shelves, and their light on the bark round them."""
    rng = np.random.default_rng(11)
    y = np.arange(H, dtype=f32)[:, None]
    x = np.arange(768, dtype=f32)[None]
    out, bits = [], _hills(H, 768, 5, 11, 200, 2)
    c = Tubes(H, 768)                                        # undergrowth and bare branches, far away: only seen as shadows in the mist
    n = 46
    low_ = grow(rng, rng.random(n) * 768, np.full(n, 66.), -pi / 2 + rng.normal(0, .35, n), rng.uniform(.9, 1.9, n), np.zeros(n), 26, 2.6, .20, .02, -pi / 2, .7)
    top = grow(rng, rng.random(n) * 768, np.full(n, -3.), pi / 2 + rng.normal(0, .8, n), rng.uniform(.9, 2.2, n), np.zeros(n), 20, 2.4, .22, 0, 0, .7)
    for g in [grow(rng, *b[:3], np.full(260, .5), b[4], 14, 2.2, .24, 0, 0, .3) for b in (branch(rng, low_, 260), branch(rng, top, 260))] + [low_, top]:
        c.add(g[0], g[1], g[2], g[3], rng.random(len(g[0])))
    c.done()
    out.append((c.nx, .35 * c.on, .88 * c.on, 0 * c.on, 0 * c.on, 0 * c.on))
    for many, wide, dark in ((34, 3.6, .50), (17, 8.5, .8), (6, 23, 1.0)):
        nx, tone, cover, glow = (np.zeros((H, 768), f32) for _ in range(4))
        for c in (np.arange(many) + rng.random(many) * .7) * 768 / many:
            w = wide * rng.uniform(.65, 1.25)
            lean = rng.normal(0, .10)
            reach = int(2.4 * w + 16)
            cols = slice(max(0, int(c) - reach), min(768, int(c) + reach))                                     # nothing further away belongs to this one
            x_ = x[:, cols]
            nxt, ton, cov, glo = nx[:, cols], tone[:, cols], cover[:, cols], glow[:, cols]
            c = f32(c)
            mid = c + f32(lean) * (32 - y) + 2 * np.sin(y * f32(.06) + c)
            r = f32(w) * (1 + f32(.05) * np.sin(y * f32(.11) + 2 * c)) + f32(2 + .10 * w) * np.exp((y - 66) / 7)       # it widens where it stands in the ground
            d = (x_ - mid) / r
            on = np.clip((1 - np.abs(d)) * r + f32(.5), 0, 1)
            bark = f32(.5) + f32(.5) * np.sin(np.arcsin(np.clip(d, -1, 1)) * f32(3 + w * .50) + f32(.9) * np.sin(y * f32(.21) + c + 3 * d) + f32(.7) * np.sin(y * f32(.083) + 2 * c - 5 * d))
            bark = (f32(.35) + f32(.65) * bark) * (f32(.55) + f32(.45) * bits[:, cols])
            nxt[:] = np.where(on > .5, np.clip(d, -1, 1) + f32(.35) * (bark - f32(.5)), nxt)
            ton[:] = ton * (1 - on) + on * bark * f32(dark)
            cov[:] = np.maximum(cov * (1 - on), on)
            glo *= 1 - on
            if rng.random() < .85:                           # shelves, like stairs on one side of it: half round ledges that shine underneath
                side, h = int(rng.choice((-1, 1))), rng.random() * 22 + 6
                for _ in range(rng.integers(3, 7)):
                    s_ = f32((2.2 + w * .30) * rng.uniform(.7, 1.4))
                    ex, ey = x_ - (mid + side * r * f32(rng.uniform(.75, 1.0))), y - f32(h)
                    dome = np.clip((1 - np.sqrt((ex / s_) ** 2 + (ey / (s_ * f32(.55))) ** 2)) * s_ * f32(.5) + f32(.5), 0, 1) * (ey < 0)
                    under = np.clip((1 - np.sqrt((ex / s_) ** 2 + (ey / (s_ * f32(.26))) ** 2)) * s_ * f32(.3) + f32(.5), 0, 1)
                    glo *= 1 - np.maximum(dome, under)
                    glo += dome * (f32(.05) + f32(.16) * np.clip(1 + ey / (s_ * f32(.55)), 0, 1)) * (1 - under) + under * (f32(.30) + f32(.18) * np.cos(ex * f32(1.3)) ** 2 + f32(.75) * np.exp(-(ex / (s_ * f32(.6))) ** 2) * np.clip(f32(.6) + ey / (s_ * f32(.3)), 0, 1))
                    h += float(s_) * rng.uniform(.8, 1.7)
        out.append((nx, tone, cover, glow, 2.6 * soft(glow, 10, 9), 1.4 * soft(glow, 30, 16)))
    return out


def wood(m, colours, breath_=.5, glow=1.0, lamp=None, pan=0.0, mist=.5, floor=.6):
    """The forest at night. breath_: how the shelves and the ground shine now, they take turns; lamp: (x, y, light, behind which row it is, 1 .. 3): the grain, between the trunks."""
    t = m.pos
    v, w = np.zeros((H, W), f32), np.zeros((H, W), f32)
    low = np.exp((-32 - Y) / 15)
    for k, (nx, tone, cover, shelf, near, far) in enumerate(_wood()):
        i = int(128 + pan * (6, 12, 26, 60)[k])
        at = (slice(None), slice(i, i + W))
        cov, ton = cover[at], tone[at]
        turn_ = .55 + .45 * np.sin(X * .011 * (1 + .4 * k) + .8 * t + 2.1 * k)            # not all at once
        own = glow * breath_ * turn_
        if k < 3:                                            # the mist between one row and the next: this is what shines, the trunks stand before it
            thick = S.noise(X / 80 - .06 * t * (1 + k), Y / 24, .12 * t + 3 * k, 60 + k) * .62 + .38 * S.noise(X / 21 - .11 * t, Y / 6 + .05 * t, .2 * t + 5 * k, 70 + k)
            fog = mist * (.75 * low + (.62, .30, .13)[k]) * np.clip(thick * 1.9 - .42, 0, 1.2) * (.50 + .85 * breath_) * floor * (.35 + .65 * turn_)
        else:
            fog = 0 * low
        keep = 1 - cov
        back = soft(v, 9, 5) if k > 1 else 0                 # what shines behind a trunk creeps round its edges and shows its bark
        rim = np.clip(np.abs(nx[at]) - .45, 0, 1) if k > 1 else 0
        v = v * keep + (shelf[at] + ton * (near[at] + far[at] * .6)) * own + ton * cov * (low * low * floor * (.10 + .45 * breath_) + back * (.10 + 2.6 * rim)) + fog * .80
        w = w * keep
        if lamp and lamp[2] > .02:
            lx, ly, light, row = lamp
            dx, dy = lx - X, ly - Y
            r2 = dx * dx + dy * dy
            fall = light * np.maximum(0, 1.16 / (1 + r2 * (1 / 5200)) - .16)          # and beyond that it is night
            v *= 1 - .9 * np.clip(fall * 1.5, 0, 1) * (cov if k >= 9 else 1)      # where it is warm it is only warm
            if k >= row:                                     # these stand before it: only their edges are lit
                w += cov * ton * fall * 1.7 * np.clip(np.abs(nx[at]) - .62, 0, 1) * (np.sign(nx[at]) == np.sign(dx))
            else:
                w += ton * cov * fall * 1.5 * np.maximum(0, nx[at] * dx / np.sqrt(r2 + 900) + .55)
            w += fog * fall * .9
    pic = paint(v, colours)
    if lamp and lamp[2] > .02:
        pic += paint(w, SUN)
    return pic


# ── the bottom: a floor in the dark, and what grows out of the grain that lies on it ──────
class _Bottom:
    def __init__(self):
        lens, high, tilt = 120.0, 1.0, .22
        dx, dy = np.broadcast_arrays(X / lens, Y / lens)
        c, s_ = cos(tilt), sin(tilt)
        dy, dz = dy * c - s_, c + dy * s_
        t = np.where(dy < -.012, high / np.maximum(-dy, .012), 0)
        self.on = np.clip((-dy - .012) * 26, 0, 1).astype(f32)
        self.x, self.z = (t * dx).astype(f32), (t * dz).astype(f32)
        h = _hills(256, 256, 26, 26, 91, 4) * 11 + _hills(256, 256, 3.6, 3.6, 92, 2) * 2.2
        n = _slope(h, .9)
        k = (((self.z * 34).astype(int) & 255), ((self.x * 34).astype(int) & 255))
        self.nx, self.nz, self.ny = (z[k].astype(f32) for z in n)
        x, z = self.x, self.z - self.HOME[1]
        self.r, a = np.hypot(x, z), np.arctan2(z, x)
        bent = 1.1 * S.noise((x * 1.1 + 40)[:, :], (z * 1.1 + 40), 0, 12) + .5 * S.noise(x * 3 + 70, z * 3 + 70, 0, 13)
        u = 13 * a / TAU + 1.5 * bent + .5 * np.sin(1.4 * self.r + 3 * a)
        lines = np.exp(-(((u % 1) - .5) * np.maximum(self.r, .15) * 3.0) ** 2 * 34)
        u2 = 31 * a / TAU + 2.2 * bent - .8 * self.r
        fine = np.exp(-(((u2 % 1) - .5) * np.maximum(self.r, .2) * 1.4) ** 2 * 40) * np.clip(self.r * 1.5 - .5, 0, 1)
        self.threads = (np.clip(lines + .55 * fine, 0, 1.2) * self.on * np.exp(-np.maximum(self.z - 3, 0) / 4)).astype(f32)

    HOME = (0.0, 2.35)                                       # where the grain lies, metres


_bottom = lru_cache(1)(_Bottom)


def floor(pic, m, light, high=.05, reach=0.0, glow=1.0, colours=None, x=0.0, wide=1.0):
    """The ground at the bottom, lit by the grain that hangs `high` metres over it. reach: how far, in metres, the threads have grown out of it; the light runs out in them."""
    b = _bottom()
    dx, dz = x - b.x, b.HOME[1] - b.z
    r2 = dx * dx + dz * dz + high * high
    v = np.maximum(0, (b.nx * dx + b.nz * dz * .8 + b.ny * (high + .12)) / np.sqrt(r2 + .02)) * b.on
    pic += paint(v * light * 1.5 / (1 + r2 * (2.6 / wide)), EARTH)
    if reach > .01:
        front = np.clip((reach - b.r) * 5, 0, 1)
        run = .55 + .45 * np.sin(b.r * 7 - 9 * m.pos)
        e = b.threads * front * (.25 + .55 * run + .9 * np.exp(-((b.r - reach) / .22) ** 2)) * glow
        halo = soft(e, 9, 6) * 1.6
        pic += paint(e + halo * (.10 + .5 * b.ny) * b.on, colours)


# ── spores ────────────────────────────────────────────────────────────────────────────────
_SP = 1500


def land(x, y, light):
    """Counts specks at each pixel, a little out of focus."""
    ok = (np.abs(x) < W / 2 + 2) & (np.abs(y) < H / 2 + 2)
    k = (H // 2 + 3 - y[ok]).astype(np.int32) * (W + 6) + (x[ok] + (W // 2 + 3)).astype(np.int32)
    p = np.bincount(k, light[ok], (H + 6) * (W + 6))[:(H + 6) * (W + 6)].reshape(H + 6, W + 6).astype(f32)
    p = p[2:-4] + 2 * p[3:-3] + p[4:-2]
    return (p[:, 2:-4] + 2 * p[:, 3:-3] + p[:, 4:-2]) * f32(1 / 6)


def cloud(pic, seed, ago, x0, y0, light=1.0, reach=150.0, tau=.85, up=0.0, n=_SP):
    """A cloud of spores `ago` seconds after it has burst at (x0, y0): it is thrown out, the air stops it, and then it hangs and drifts."""
    if ago < 0 or ago > 3.2 * tau or light < .02:
        return
    r = S.dice(4400 + seed % 7, 6, _SP)[:, :n]
    a = r[0] * TAU
    far = reach * (.12 + .88 * r[1] ** .8) * (1 - .75 * exp(-ago / .10)) + 16 * ago * r[2]
    knots = 1 + .30 * np.sin(3 * a + seed) + .22 * np.sin(5 * a + 2 * seed)     # never a clean circle
    x = np.cos(a) * far * 1.25 * knots
    y = np.sin(a) * far * .36 * knots
    q = 3.0 * ago + seed
    x, y = (x + 13 * ago * np.sin(y * .10 + q * .6 + 4 * r[3]) + x0, y + 9 * ago * np.sin(x * .035 + q * .8 + 3 * r[3]) - (5 - up) * ago * (1 + r[4]) + y0)
    k = light * exp(-ago / tau) * (1 - ease(ago, 2.2 * tau, 3.2 * tau))
    big = r[5] > .93
    p = land(x, y, (.35 + 1.0 * r[4]) * (.55 + .45 * np.sin(9 * ago + 40 * r[3])) * (1 + 2.2 * big))
    glow = soft(p, 11, 8, 8, 8)
    first = exp(-ago / .07)
    v = np.minimum(p, 1.6) * (.75 * k + first * light * .2) + glow * (.50 * k + .55 * first * light)
    pic *= 1 - np.minimum(.8, 1.1 * v)
    pic += paint(v, SUN)


def dust(m, light, n=260, seed=0, rise=6.0, side=5.0, x=0.0, wide=300.0):
    """Specks that hang in the air and shine when they turn. A mask."""
    r = S.dice(3000 + seed, 6, n)
    t = m.pos
    y = (r[1] * 76 + (rise + 7 * r[2]) * t) % 76 - 38
    px = ((r[0] * 2 - 1) * wide + side * t * (r[3] - .3) * 2 + 12 * np.sin(.5 * t + 9 * r[4] + .05 * y) + wide) % (2 * wide) - wide + x
    return land(px, y, light * (.30 + 1.1 * r[5] ** 3) * (.55 + .45 * np.sin(t * (1 + 2 * r[2]) + 20 * r[4])))


# ── the scenes ────────────────────────────────────────────────────────────────────────────
G = [planes(g) for g in R.GLOW]
FLOOR_Y = -21.0                                          # where the grain lies on the screen


def glowing(v, d, air=.55):
    """The light of the gills and the stems, and the air round them, which is always one step bluer."""
    k = min(3, int(d.y * 3) + 1)
    halo = soft(v, 15, 11) * (1.9 * air)
    return paint(v, planes(d.colour)) + paint(halo * .34, G[k])


_RAG = (7 * S.noise(X / 34, np.zeros((1, 1)), 0, 61) + 5 * S.noise(X / 7, np.zeros((1, 1)), 0, 62)).astype(np.int32)              # a floor is never even


def stack(top, below, off):
    """We go down: `top` leaves the screen upward, and `below` follows it, `off` pixels already."""
    k = int(round(min(H, max(0, off))))
    if k <= 0:
        return top
    if k >= H:
        return below
    line = H - k                                             # the row where the ground begins
    out = np.empty_like(top)
    out[:, :line], out[:, line:] = top[:, k:], below[:, :k]
    r0 = max(0, line - 12)
    rows = np.arange(r0, line)                               # above it, uneven, its own edge
    out[:, r0:line] = np.where((line - rows)[:, None] <= _RAG, below[:, line - 1 - rows] * f32(.4), out[:, r0:line])
    return out


def where(m):
    """Where the grain is on the way down: it swings like a leaf."""
    t = m.pos
    return 62 * sin(.43 * t) + 22 * sin(1.1 * t + 1), 5 * sin(.7 * t) + 3 * sin(1.7 * t)


def daylight(q, m, pic):
    """1-16. We look up into the leaves, the sun is low. The chord is the light that wanders in them; the voice lets it reach further. With its first words a grain leaves the leaves and comes down, slowly, through 9 to 16."""
    b = breath(m)
    up = float(ease(m.pos, .5, 3.2)) * (.42 + .30 * float(ease(m.bar, 4.7, 5.1)) + .28 * float(ease(m.bar, 8.3, 9.0)))
    pic += canopy(m, up * (1.0 + .30 * Deep(m).on), b * .8 + .1)
    t0, t1 = when(8, 9), when(17)
    if m.pos > t0:
        u = (m.pos - t0) / (t1 - t0)
        x, _ = where(m)
        y = 38 - 66 * u + 7 * sin(1.9 * m.pos) + 4 * sin(3.1 * m.pos + 1)
        far = (X - x) ** 2 + (2 * (Y - y)) ** 2
        pic *= 1 - .55 * np.exp(-far / 5200)                 # it stands before dark leaves, or nobody would see it
        pic += paint(np.minimum(1.2, dust(m, .8, 160, 1, -4) * (.3 + .7 * b)) * np.exp(-far / 9000), SUN)
        grain(pic, x, y, .55 + .45 * b, 2.4 + 1.2 * b, 24 + 22 * b)


def descend(q, m, pic):
    """17-31, 83-89. The bass comes, the floor of the wood opens and we sink: litter, roots, earth, stones. The grain lights the wall as it falls past it, the voice is how brightly. 24: the bass slides up and holds us; 25: we fall.
    Then every kick is one drop further, until there are so many that the wall is only streaks. The second time the roots shine by themselves: something down there knows us."""
    which = 1 if m.bar < 60 else 2
    d = depth(which, m.pos)
    v = (d - depth(which, m.pos - .02)) / .02
    x, y = where(m)
    b, k = breath(m), hit(KICK, m, .16)
    first = when(17 if which == 1 else 83)
    if which == 1:
        day = along([(17, .95), (20, .55), (23, .26), (24, .30), (25, .22), (25.6, 0)], m.bar)
        light = .42 + .40 * b + .35 * k
        reach = along([(17, 80), (23, 110), (25, 130), (31, 190)], m.bar)
        alive = 0
    else:
        day, light, reach = 0, .36 + .34 * b + .30 * k, along([(83, 110), (89, 170)], m.bar)
        alive = along([(83, .35), (86, .55), (89, .95), (90, 1.2)], m.bar) * (.55 + .65 * k)
    if 26 <= m.bar < 29 or 84 <= m.bar < 87:                 # one kick, and nothing under it: the wall goes dark, only the grain is left
        light *= .30 + .70 * hit(KICK, m, .42)
        alive *= .25 + .75 * hit(KICK, m, .42)
    wall = shaft(d, x, y, light, abs(v), day, reach, alive, m)
    ago = m.pos - first
    if ago < .6:                                             # the surface leaves the picture upward
        off = H * (1 - (1 - min(1.0, ago / .5)) ** 2.2)
        top = canopy(m, .9, .4) if which == 1 else wood(m, G[1], .9, 1.0, (x, y, .6, 3), R.PAN(m))
        wall = stack(top, wall, off)
    pic += wall
    climb(pic, m, .8)
    i, ago = since(R.CHOP[0], m.pos)
    if i >= 0 and ago < .5:                                  # the voice in pieces lights the wall left and right of it
        k = float(R.CHOP[1][i]) * exp(-ago / .13)
        pic += shaft(d, x + (95 if i % 2 else -95), y, .75 * k, abs(v), 0, 60) if k > .05 else 0
    grain(pic, x, y - min(9, v * .008), .75 + .25 * b, 2.6 + .8 * k, 26 + 16 * b + 10 * k, min(60, max(0, v) * .06))


def bottom(q, m, pic):
    """32-34. The wall ends, and for a moment there is nothing at all, only the grain, falling. The tone comes up: that is the ground. It lies there, alone, and where it lies threads begin to grow, and it feeds them. Then black.
    90. The second time the grain stops in the middle of the dark, and in its light, very faintly, one sees how high it is in here."""
    t = m.pos
    b = breath(m)
    if m.bar < 60:
        ago, land_ = t - when(32), when(33)
        if ago < .35:
            x, y = where(m)
            pic += shaft(depth(1, t), x, y, .9, 1500, 0, 190) * np.clip((Y + 32 - 64 * ago / .16) / 6, 0, 1)
        u = float(np.clip(ago / (land_ - when(32)), 0, 1))
        x0, y0 = where(R.T.at(when(32)))
        x, y = x0 * (1 - float(ease(u, 0, .9))), y0 + (10 - y0) * float(ease(u, 0, .4)) + (FLOOR_Y + 1 - 10) * float(ease(u, .35, 1.0)) ** 1.5
        hold = 1 - (.86 - .55 * b) * float(ease(t, R.HOLE[0] - .02, R.HOLE[0] + .05))                           # the hole: only the voice is left in it
        near = max(.05, 1.7 * (1 - u) ** 1.2)
        g = float(ease(t, land_ - .5, when(34, 6))) * 1.5 + 1.0 * float(ease(t, when(34, 5), when(34, 7))) + 1.2 * float(ease(t, when(34, 7), when(34, 12)))
        if t < R.HOLE[0] + .05:
            dark = 1 - float(ease(t, R.HOLE[0] - .02, R.HOLE[0] + .03))
            flash = exp(-max(0, t - land_) / .4) if t > land_ else 0
            floor(pic, m, (.45 + .30 * b + .25 * flash) * float(ease(u, .3, .9)) * dark, near, g, (.75 + .5 * m.level("sub")) * dark, G[1] if t < when(34, 5) else planes(Deep(m).colour))
        fly = max(0.0, 1 - ago / 1.1)
        if fly > 0:                                          # dust that goes past
            r = S.dice(77, 3, 70)
            yy = (r[1] * 90 + 420 * ago * (.4 + r[2])) % 90 - 45
            pic += paint(np.minimum(1, S.streaks((r[0] - .5) * 500, yy - 14 * fly, (r[0] - .5) * 500, yy, .5 * fly * r[2], .8, 8)), EARTH)
        grain(pic, x, y, (.80 + .20 * b) * hold, 2.6, (24 + 14 * b) * (.35 + .65 * hold), 26 * max(0.0, 1 - ago / .8))
        return
    ago = t - when(90)
    if ago < .3:
        x, y = where(m)
        pic += shaft(depth(2, t), x, y, .9, 1500, 0, 190, .9, m) * np.clip((Y + 32 - 64 * ago / .16) / 6, 0, 1)
    u = float(np.clip(ago / R.T.bar_s, 0, 1))
    x0, y0 = where(R.T.at(when(90)))
    e = float(ease(u, 0, .45))
    x, y = x0 * (1 - e), y0 + (-6 - y0) * e
    out = 1 - float(ease(t, when(90, 15.0), when(90, 15.7)))
    c = _view("nave")
    v = shine(c, .30, .02, .34, .02, None, 0, .28)
    near = np.exp(-(X / (90 + 110 * u)) ** 2) * float(ease(u, .15, .6)) * (.45 + .75 * b) * out
    pic += paint(v * near * 1.8, SUN)
    grain(pic, x, y, (.8 + .2 * b) * (.12 + .88 * out), 2.8 + 1.4 * u, (26 + 40 * u * b) * (.4 + .6 * out), 30 * max(0.0, 1 - ago / .6))


BURSTS = (-120, 130, 10, -190, 185, -60, 75)


def spores(pic, m, light=1.0, reach=150.0, high=4.0):
    """The snare."""
    for back in (1, 0):
        i = since(SNARE[0], m.pos)[0] - back
        if i >= 0 and m.pos - SNARE[0][i] < 2.6:
            cloud(pic, i, float(m.pos - SNARE[0][i]), BURSTS[i % 7], high * (1 if i % 2 else -.6), light, reach)
    i, ago = since(R.CLAP[0], m.pos)
    if i >= 0 and ago < 1.2:
        cloud(pic, i + 40, ago, (150, -150, 60)[i % 3], 6, .6 * light, .6 * reach, .4, n=700)


def climb(pic, m, light=1.0):
    """The voice between two phrases: while the light sinks, a gust of warm spores goes up, winds round itself, and leaves the picture on top."""
    for n, (bar, a, b) in enumerate(R.CLIMB):
        t0, t1 = when(bar, a), when(bar, b)
        if t0 - .02 <= m.pos < t1 + .25:
            t, long = m.pos - t0, t1 - t0
            r = S.dice(810 + n, 6, 900)
            born = r[0] * long * .85
            age = np.maximum(t - born, 0)
            y = -40 + (70 + 130 * r[1]) * age / max(.45, long) * (.5 + age / long)
            wide = 12 + 1.1 * (y + 40)
            w = r[2] * TAU + 3.2 * age + .035 * y
            x = (85 if n % 2 else -85) + 26 * np.sin(.05 * y + 2 * t) + wide * np.sin(w) * (.4 + .6 * r[3])
            on = (t > born) * (.45 + .9 * r[4]) * (.7 + .3 * np.cos(w)) * light * (1 - float(ease(t, long, long + .25)))
            p = land(x, y, on.astype(f32))
            v = np.minimum(1.3, p) * .9 + soft(p, 12, 9) * .8
            pic *= 1 - np.minimum(.8, v)
            pic += paint(v, SUN)


def tips(pic, m, colours, light=.9):
    """The hats: tips of threads that light up, each time others."""
    i, ago = since(R.HAT[0], m.pos)
    if i >= 0 and ago < .2:
        r = S.dice(6000 + i, 2, 34)
        v = S.dots((r[0] - .5) * 508, (r[1] - .5) * 62, light * float(R.HAT[1][i]) * exp(-ago / .06), 1.3)
        pic += paint(np.minimum(1.2, v + soft(v, 5, 4) * 1.5), colours)


def low(m, d, more=0.0, beads=0.0, reach=None):
    """What is under the ground. Each phrase shows another part of it."""
    k = hit(KICK, m, .11)
    g = gate(m)
    n = int(m.bar - 35) // 4
    fresh = d.ago - .10 if d.note == 28 else 9.0
    y = d.y + (0, .05, -.05, .03)[n % 4] * (1 - float(ease(d.y, .7, 1))) + .022 * k * (1 if d.y < .8 else -1)          # and every kick shoves it
    k += 1.3 * exp(-max(0, m.pos - when(35)) / .09) if 0 <= m.pos - when(35) < .6 else 0
    return growth(m, y, (.10 + .80 * d.on * (.55 + .45 * g)) * (1 + more), planes(d.colour), reach, .55 * k, .05, beads, 1.0 + .5 * more, fresh, n % 2 == 1, 1.4 * hit(R.HAT, m, .06))


def high(m, d, kind, more=0.0):
    """What stands on it: the caps. The kick snaps the gills open, the chord holds them there; with every new note they turn a little."""
    c = _view(kind)
    i, ago = since(KICK[0], m.pos)
    k = exp(-ago / .11)
    g = gate(m)
    step = d.n + 1 - exp(-d.ago / .09)
    open_ = min(1.0, .08 + (.60 + .1 * more) * g * d.on + .55 * k)
    pulse = (.95 + .4 * more) * exp(-ago / .35) * np.exp(-((c.z - 3 - 34 * ago) / (2.2 + 9 * ago)) ** 2)            # and a light runs from here to the far end
    if kind[:4] == "rose":
        v = shine(c, open_, .02 * sin(.6 * m.pos) + .05 * k, (.34 + 1.05 * d.on * (.30 + .70 * g)) * (1 + .2 * more), .03, None, .017 * step, .3)
        x = np.abs(X)
        lit = np.clip((50 + 250 * g * g - x) / 90, 0, 1)     # the light itself opens and closes: from the middle to both ends and back
        v = v * (.16 + .84 * lit) * (.40 + .60 * c.rho * c.rho) * (.70 + .60 * np.exp(-(x / 150) ** 2)) + v * .9 * np.exp(-((x - 760 * ago) / 55) ** 2) * exp(-ago / .25)
        pic = glowing(np.minimum(v, .95), d)
        w = c.ribs * (.12 + .55 * lit + .5 * k) * (.55 + .30 * np.sin(x * .045 - 1.7 * R.pace(m)) + .30 * c.grain)            # and warm light runs along the ribs between the caps
        pic *= 1 - np.minimum(.9, 1.2 * w)
        return pic + paint(np.minimum(w, .9), SUN)
    else:
        v = shine(c, open_, .035 * sin(.5 * m.pos + step), (.17 + .80 * d.on * (.38 + .62 * g)) * (1 + .35 * more), .03, pulse, .013 * step, .22)
    v = v + c.brim * c.air * .7 * hit(R.HAT, m, .06)
    return glowing(np.minimum(v, 1.15), d)


def world(m, d, kind, more=0.0, beads=0.0):
    """In the drops the picture is one place, and the bass is where we are in it: the caps above, and under them, when it goes down, the ground, and what is under that."""
    off = H * float(ease(d.y, .42, .66))
    a = high(m, d, kind, more) if off < H - .5 else None
    b = low(m, d, more, beads) if off > .5 else None
    return a if b is None else b if a is None else stack(a, b, off)


def drop1(q, m, pic):
    """35-50. It wakes. From where the grain lies the light runs out through every root there is. 36: up two steps; 37: down; 38: down to the very bottom, and there it stays and trembles. From 39 on we see what stands on these roots.
    From 43 on the gills open and close with the chord."""
    d = Deep(m)
    ago = m.pos - when(35)
    if m.bar < 39:
        reach = None
        if ago < .6:
            r = np.sqrt(X * X + (1.6 * (Y - FLOOR_Y)) ** 2) - 1500 * ago - 20
            reach = np.clip(-r / 60, 0, 1) + 1.3 * np.exp(-(r / 40) ** 2) * (r < 0)
        pic += low(m, d, .1, 0, reach)
        if ago < .5:
            grain(pic, 0, FLOOR_Y, exp(-ago / .07), 3.5, 60)
            cloud(pic, 5, ago, 0, FLOOR_Y + 60 * ago, .9 * exp(-ago / .5), 230, .5, 12)
    else:
        pic += world(m, d, "group" if m.bar < 43 else "one" if m.bar < 47 else "near")
    tips(pic, m, planes(d.colour))
    spores(pic, m)
    climb(pic, m)
    if m.bar >= 50.5:
        pic *= .25 + .75 * m.level("air")


def rise(q, m, pic):
    """51-58. One hit, and everything lights up once more and dies away; we float up through the roots and out of the ground. It is night in the wood. The shelves on the trunks breathe."""
    ago = m.pos - when(51)
    out = float(ease(m.bar, 52.2, 54.4))
    if out < 1:
        y = .40 * (1 - float(ease(m.bar, 51, 53.8)))
        g = growth(m, y, (.85 * exp(-ago / 1.4) + .12 * exp(-ago / 3)) * (1 if m.bar < 52 else .35), G[1], None, 1.0 * exp(-ago / .25), .05 * exp(-ago / 4))
    if out > 0:
        see = float(ease(m.bar, 53, 57))
        i, last = since(R.PLUCK[0], m.pos)
        w = night(m, .30 + .45 * see + .30 * exp(-last / .3), .55 + .35 * see)
        for k in range(max(0, i - 3), i + 1):                # single notes: in one place of the wood it gets light
            q, a = S.dice(8800 + k, 2), float(m.pos - R.PLUCK[0][k])
            w = w * (1 + 1.6 * float(R.PLUCK[1][k]) * exp(-a / .35) * np.exp(-((X - 256 * (q[0] * 1.5 - .75)) / 46) ** 2))
        g = w if out >= 1 else stack(w, g, H * (1 - out))
    pic += g
    cloud(pic, 3, ago, 0, 0, 1.0 * exp(-ago / 2), 250, 1.4)


def night(m, breath_, glow, lamp=None, pan=True):
    c = planes(R.night_colour(m))
    pic = wood(m, c, breath_ * (.72 + .28 * sin(TAU * m.beat / 8)), glow, lamp, R.PAN(m), .9)
    return pic


def forest(q, m, pic):
    """59-82. The wood breathes with the bass, once a beat; from 67 on the bass holds its breath and the grain is back: the voice walks between the trunks with a light. 66 and 82: the bass slides up, and the light climbs the trunks."""
    t = m.pos
    b = breath(m)
    late = m.bar >= 67
    bass = m.level("bassline")
    up = 0.0
    for bar in (66, 82):
        if bar <= m.bar < bar + 1:
            up = float(ease(t, when(bar), when(bar + 1)))
    lamp = None
    if late or m.bar > 60:
        x = 178 * sin(.23 * t + .4) + 30 * sin(.61 * t)
        y = 3 + 9 * sin(.47 * t) + 26 * up ** 2
        lamp = (x, y, (.25 + .95 * b) if late else .55 * b, 2 if cos(.23 * t + .4) > 0 else 3)
    if late:
        breath_ = .34 + .22 * m.level("bass") + .20 * hit(R.SOFT, m, .10) + .35 * exp(-Deep(m).ago / .25)
    else:
        breath_ = .18 + 1.05 * bass ** 2
    breath_ += .22 * hit(R.CHORD, m, .30)
    w = night(m, breath_, .95, lamp)
    if up > 0:                                               # the light goes up the trunks and leaves them dark
        front = -32 + 74 * up
        w = w * (.25 + .75 * np.clip((Y - front) / 14 + 1, 0, 1)) + w * 1.6 * np.exp(-((Y - front) / 9) ** 2)
    pic += w
    if late:
        far = np.exp(-((X - lamp[0]) / 150) ** 2)
        pic += paint(np.minimum(1.1, dust(m, .9, 240, 2, 9)) * far * (.15 + .85 * b), SUN)
        climb(pic, m, .8)
        grain(pic, lamp[0], lamp[1], .45 + .55 * b, 2.4 + 1.2 * b, 24 + 20 * b)
    elif lamp:
        grain(pic, lamp[0], lamp[1], .9 * b, 2.2, 20)


def drop2(q, m, pic):
    """91-106. What grew in the meantime: a nave of caps on their stems, and the light runs down it with every kick. Under it the roots carry amber now, the voice is in them. From 99 on we stand in the middle and look straight up:
    a thousand gills, folded into each other, that open and close like a mouth."""
    d = Deep(m)
    kind = "nave" if m.bar < 99 else "rose" if m.bar < 103 else "rose2"
    pic += world(m, d, kind, .45, .85)
    if kind == "nave" and d.y < .5:                          # at the end of the nave there is a light
        b = breath(m)
        grain(pic, 0, -7, .25 + .75 * b, 1.6 + 1.5 * b, 14 + 26 * b)
    elif kind != "nave" and d.y < .5:                        # and where all the arches meet
        b = breath(m) + .5 * hit(KICK, m, .15)
        grain(pic, 0, 0, .35 + .65 * min(1, b), 2.2 + 1.5 * b, 20 + 26 * b)
    ago = m.pos - when(91)
    if ago < .45:                                            # it is set alight from the far end: from one row of columns to the next, toward us and over us
        c = _view("nave")
        far = 46 * exp(-ago / .042)
        front = np.exp(-((c.z - far) / (.8 + .16 * far)) ** 2)
        pic *= np.clip((c.z - far) / (.4 + .1 * far) + .5, 0, 1)
        pic += paint(np.minimum(1, front * shine(c, .9, 0, 2.2, .5, None, 0, .8) * exp(-ago / .35)), G[1])
        pic += paint(.95 * exp(-ago / .055) * np.exp(-(X / (60 + 2600 * ago)) ** 2 - ((Y + 7) / 26) ** 2), G[1])
        grain(pic, 0, -7, exp(-ago / .15), 3 + 1.5 * exp(-ago / .1), 60)
    tips(pic, m, planes(d.colour))
    spores(pic, m, 1.15, 185)
    climb(pic, m, 1.1)
    if m.bar >= 106.5:
        u = float(ease(m.bar, 106.5, 106.95))
        pic *= 1 - .85 * u


def ending(q, m, pic):
    """107-112. The last hit: every gill in the place stands open, and lets go of everything it has. They close, one hears the chord ring, spores sink through the dark. The grain goes last."""
    ago = m.pos - when(107)
    if ago < 5:
        c = _view("rose")
        v = shine(c, .80 * exp(-ago / 1.2), .05 * ago * exp(-ago / 2), 1.7 * exp(-ago / 1.0), .05 * exp(-ago / 2), None, .02 * ago, .3)
        v = v * (.5 + .5 * np.exp(-(X / 190) ** 2))
        col = Deep(m)
        col.y = .36 + .5 * float(ease(ago, .3, 3))
        pic += glowing(np.minimum(v, 1.1), col)
        pic += paint(c.ribs * .8 * exp(-ago / 1.8), SUN)
    for k, x in enumerate((0, -170, 175)):
        cloud(pic, 20 + k, ago - .03 * k, x, 6 - 4 * k, 1.1, 210, 1.6)
    left = 1 - float(ease(m.pos, when(109), when(111, 8)))
    pic += paint(np.minimum(1, dust(m, .9, 200, 5, -7)) * left * float(ease(ago, .8, 2.5)) * .8, SUN)
    e = float(ease(ago, .3, 5.5))
    glow = 1 - float(ease(m.pos, when(110, 8), when(111, 12)))
    grain(pic, 26 * sin(.8 * ago) * (1 - e), 12 - 26 * e, glow * float(ease(ago, .2, 1.0)), 2.6, 26)


def drawn(scene):
    """A scene on three planes, and its picture. A grain of half a step lies on everything that shines: what fades would end in rings else."""
    def whole(q, m, out):
        pic = np.zeros((3, H, W), f32)
        scene(q, m, pic)
        for k in range(3):
            out[..., k] = pic[k] + (pic[k] > .003) * _NOISE
    return whole


_NOISE = ((S.dice(5, H, W) - .5) * (1.6 / 255)).astype(f32)
SCENES = {name: drawn(scene) for name, scene in dict(daylight=daylight, descend=descend, bottom=bottom, drop1=drop1, rise=rise, forest=forest, drop2=drop2, ending=ending).items()}

_growth(), _shaft(), _leaves(), _wood(), _bottom()           # all that takes longer than a frame, now
for _kind in ("one", "near", "group", "nave", "rose", "rose2"):
    _view(_kind)
