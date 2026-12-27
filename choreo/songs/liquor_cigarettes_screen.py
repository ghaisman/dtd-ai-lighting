"""What the LED screen shows while "Liquor & Cigarettes" plays: the two materials, from a finger's breadth away.

    the smoke     veil(): a thin sheet that leaves the ember as a thread, turns, folds and falls apart. It is drawn the way light sees it: some thirty thousand specks lie on the
                  sheet, and where it lies double it is bright. It is only seen where the cold beam goes through it; next to the ember it is red. Every kick tears a hole in it
    the ember     coal(): ash, and fire under the ash. The rap is its air. It burns its way from the left end of the screen to the right one in three minutes
    the glass     facets(): cuts of heavy crystal. Every facet shows its own small piece of what is behind it, somewhere else and the wrong way round, and flashes when the
                  lamp stands right for it; the lamp goes one step with every stroke of the drums, so the fast notes run through the cuts
    the call      three rosettes, the foot of the glass seen from below: left, middle, right. It grows as on the ceiling (STAGE)
    ice           blocks(): clear blocks that turn a notch and crack inside with every snare. Drop 2
    empty glass   burning(): the light that has fallen through it, on the dark table. Verse 2, ice blue
    thrown        the last drop: the same sheets as the smoke, but of liquor, and the cuts of the glass show pieces of it; from 123 the glass flies apart

There are no words here. Same clock, tables and colours as liquor_cigarettes.py.

A picture in here is three planes, (3, 64, 512), red, green and blue: a plane times a mask is five times as quick as pixels times a mask. drawn() puts them together at the end.
"""
from __future__ import annotations

from functools import lru_cache
from math import cos, exp, pi, sin, sqrt

import numpy as np

from .. import screen as S
from . import liquor_cigarettes as R
from .liquor_cigarettes import AMBER, CHAMPAGNE, CHOP, GOLD, HAT, ICE, KICK, SIX, SNARE, STAB, TOM, Pour, along, breath, call, ease, sings, six, table, when

X, Y, W, H = S.X, S.Y, S.W, S.H
TAU = 2 * pi
GRAIN = np.float32(0)                                    # liquor_cigarettes.py adds this; it is done in drawn() now
_GRAIN = ((S.dice(5, H, W) - .5) * (1.6 / 255)).astype(np.float32)
rgb = lambda c: np.asarray(c, np.float32)[:, None, None]  # noqa: E731     a colour, for three planes
planes = lambda t: np.ascontiguousarray(np.asarray(t, np.float32).T)  # noqa: E731
LIQUOR, EMPTY = planes(R.LIQUOR), planes(R.EMPTY)
AMBER, CHAMPAGNE, GOLD, ICE = rgb(AMBER), rgb(CHAMPAGNE), rgb(GOLD), rgb(ICE)


def since(track, pos):
    """As in liquor_cigarettes.py, but plain numbers: one of numpy's own would make every field it touches twice as wide and half as quick."""
    i, ago = R.since(track, pos)
    return i, float(ago)


def paint(v, colours):
    """0..1 to light, by one of the tables."""
    return colours.take((np.clip(v, 0, 1) * 511).astype(np.int32), 1)


@lru_cache(16)
def _soften(n, step, r):
    """A matrix that makes n lights out of n / step, soft by about r. Outside there is none."""
    sigma = sqrt(max(.3, r * r - (step * step - 1) / 12))
    d = (np.arange(n) + .5)[:, None] - (np.arange(n // step) + .5) * step
    m = np.exp(-.5 * (d / sigma) ** 2) / (sigma * sqrt(TAU))
    return np.where(m > 1e-5, m, 0).astype(np.float32)       # numbers next to nothing take a processor ten times as long as nothing


def soft(d, rx, ry=0.0, sx=2, sy=2):
    """Softer, by about rx and ry pixels. What is soft anyway is added up over sx x sy pixels first: that is nearly the whole work saved."""
    if ry:
        d = _soften(H, sy, ry) @ (sum(d[k::sy] for k in range(1, sy)) + d[::sy])
    return (sum(d[:, k::sx] for k in range(1, sx)) + d[:, ::sx]) @ _soften(W, sx, rx).T


# ── cut glass ─────────────────────────────────────────────────────────────────────────────
CW, CH = 1280, 448                                      # the cuts are ready made on something larger than the screen, so that it can move and come closer
BW, BH = 1024, 256                                       # and so is what stands behind the glass


@lru_cache(8)
def _bar(kind):
    """What is behind the glass, soft and out of focus: a few lamps, and liquor of uneven depth before them. It goes on for ever to all sides."""
    y, x = np.mgrid[0:BH, 0:BW].astype(np.float32)
    x, y = x / BW, y / BH
    r = np.random.default_rng(1)
    n = np.zeros((BH, BW), np.float32)
    for k in range(5):
        fx, fy = r.integers(1, 4 + 2 * k), r.integers(1, 3 + k)
        a, b = r.random(2) * TAU
        n += np.sin(TAU * (fx * x + fy * y) + a + 1.4 * np.sin(TAU * (y * r.integers(1, 4) + x * r.integers(1, 3)) + b)) / (1 + .6 * k)
    n /= 2.2
    deep = np.clip(.75 + .85 * n + .5 * np.sin(TAU * y), .05, 3)
    light = np.full((BH, BW), .07, np.float32)
    for _ in range(9):
        cx, cy = r.random(2)
        w, h = .012 + .03 * r.random(), .10 + .25 * r.random()
        dx, dy = np.abs((x - cx + .5) % 1 - .5), np.abs((y - cy + .5) % 1 - .5)
        light += 1.7 * np.clip(1.5 - dx / w, 0, 1) * np.clip((h - dy) * 20, 0, 1) + .38 * np.exp(-(dx / (4 * w)) ** 2 - (dy / (1.4 * h)) ** 2)
    light *= .5 + .5 * np.sin(TAU * (3 * x + 2 * y) + 2 * n)
    if kind == "liquor":
        deep = deep + .50 + .60 * np.clip(1 - light / .5, 0, 1)          # never without colour: dark glass is brown fire, not grey
        out = np.clip(light * 1.5, 0, 2.2)[..., None] * np.exp(-deep[..., None] * R.SWALLOW)
    else:
        out = R.EMPTY.take((np.clip(light * .62 * np.exp(-.5 * deep), 0, 1) * 511).astype(np.int32), 0)
    return np.pad(np.clip(out, 0, 1.3).reshape(-1, 3).astype(np.float32), ((0, 0), (0, 1)))          # pixels of four: one look into memory each, not three


def behind(u, v, full=True):
    """What stands behind the glass at (u, v), three planes."""
    c = _bar("liquor" if full else "empty").take((v.astype(np.int32) & (BH - 1)) * BW + (u.astype(np.int32) & (BW - 1)), 0)
    return np.stack([c[..., 0], c[..., 1], c[..., 2]])


@lru_cache(8)
def _cut(kind):
    """The cuts: for each pixel where it looks (u, v), which way its facet is turned (nx, ny), how far the next edge is, and a number that belongs to the facet;
    what is wanted together lies together: (nx, ny, edge, number), (u, v), (how far aside it looks in a picture, across and up)."""
    high = CH if kind == "star" else 128                     # only the star is ever seen from far away
    x = np.arange(CW, dtype=np.float32)[None] - CW / 2 + .5
    y = high / 2 - .5 - np.arange(high, dtype=np.float32)[:, None]
    x, y = np.broadcast_to(x, (high, CW)), np.broadcast_to(y, (high, CW))
    if kind == "star":                                   # the foot of a glass: 24 rays, cut across in rings
        n, rings = 24, (10, 30, 62, 115, 190, 290, 420)
        ang, rad = np.arctan2(y, x), np.hypot(x, y)
        a = ang / TAU * n
        i = np.floor(a)
        p = a - i - .5
        bent = rad * (1 + .35 * (np.abs(p) * 2 - .5))
        ring = np.searchsorted(rings, bent)
        side = (p > 0).astype(int)
        who = (i % n).astype(int) * 2 + side + ring * 61
        th = (i + .5 + (side - .5) * .9) / n * TAU + (side - .5) * 1.6
        nx, ny = np.cos(th) * (1 + .4 * (ring % 2)), np.sin(th) * (1 + .4 * (ring % 2))
        e = np.minimum(np.abs(p), .5 - np.abs(p)) * rad * TAU / n
        for q in rings:
            e = np.minimum(e, np.abs(bent - q) * .9)
        u, v = -x * 1.2, -y * 1.1
    elif kind == "stars":                                # many small stars side by side, as on old heavy glass: every cut belongs to the star it is nearest to
        wide, n, rings = 118.0, 16, (7, 20, 42, 74, 120)
        near, bx, by, star = np.full((high, CW), 1e9, np.float32), 0, 0, 0
        two = near
        for k in range(-6, 7):
            for row in (-2, -1, 0, 1, 2):
                cx, cy = (k + .5 * (row % 2)) * wide, row * 47.0 + 14
                d = np.hypot(x - cx, (y - cy) * 1.15)
                two = np.where(d < near, near, np.minimum(two, d))
                here = d < near
                near, bx, by, star = np.where(here, d, near), np.where(here, cx, bx), np.where(here, cy, by), np.where(here, k * 19 + row * 7 + 200, star)
        lx, ly = x - bx, y - by
        ang, rad = np.arctan2(ly, lx), np.hypot(lx, ly)
        a = ang / TAU * n + .25 * (star % 3)
        i = np.floor(a)
        p = a - i - .5
        bent = rad * (1 + .42 * (np.abs(p) * 2 - .5))
        ring = np.searchsorted(rings, bent)
        side = (p > 0).astype(int)
        who = star * 131 + (i % n).astype(int) * 2 + side + ring * 37
        th = (i + .5 + (side - .5) * .9) / n * TAU + (side - .5) * 1.6
        nx, ny = np.cos(th) * (1 + .4 * (ring % 2)), np.sin(th) * (1 + .4 * (ring % 2))
        e = np.minimum(np.minimum(np.abs(p), .5 - np.abs(p)) * rad * TAU / n, (two - near) * .5)
        for q in rings:
            e = np.minimum(e, np.abs(bent - q) * .9)
        u, v = bx * .4 - lx * 1.6, by * .4 - ly * 1.4
    else:                                                # flutes: tall round cuts, like organ pipes of glass
        wide = 46.0
        a = x / wide
        i = np.floor(a)
        p = a - i - .5
        who, nx, ny = i.astype(int) * 7, p * 2.4, np.zeros_like(p)
        e = (.5 - np.abs(p)) * wide
        u, v = -p * wide * 3.2 + i * wide * .3, y * .9
    r = np.random.default_rng(12).random((4096, 3), np.float32)[who % 4096]
    if kind == "flute":
        r = r * .3 + .35
    a = [z.astype(np.float32).ravel() for z in np.broadcast_arrays(
        u + nx * 70 + (r[..., 0] - .5) * 170, v + ny * 38 + (r[..., 1] - .5) * 90, nx + (r[..., 0] - .5) * .7, ny + (r[..., 1] - .5) * .7, e, r[..., 2], nx * 46 + (r[..., 0] - .5) * 60, ny * 16 + (r[..., 1] - .5) * 22)]
    return np.stack([a[2], a[3], a[4], a[5]], 1), np.stack(a[:2], 1), np.stack(a[6:], 1)


def facets(kind, turn=0.0, lift=0.0, lamp=0.0, cx=0.0, cy=0.0, zoom=1.0, gain=1.0, glare=1.0, deep=0.0, full=1.0, gap=0.0, src=None, at=slice(None)):
    """Cut glass before the screen. turn, lift: where the things behind it stand; lamp: the angle it shines from; cx, cy, zoom: where the middle of the cut is and how near;
    deep: more liquor before the light, darker and redder; full 0: empty and cold; gap: the facets come apart, that many pixels; src: a picture to look at instead of the bar."""
    x, y = X[0, at], Y[:, 0]
    turned_, looks, aside = _cut(kind)
    high = len(turned_) // CW
    i = np.clip((x - cx) / zoom + CW / 2, 0, CW - 1).astype(np.int32)
    j = np.clip(high / 2 - (y - cy) / zoom, 0, high - 1).astype(np.int32)
    k = j[:, None] * CW + i[None]
    f = turned_.take(k, 0)
    if src is None:
        q = looks.take(k, 0)
        c = behind(q[..., 0] + turn, q[..., 1] + lift, full > .5)
    else:
        q = aside.take(k, 0)
        col = W - 1 - np.abs(W - 1 - np.abs(np.arange(W, dtype=np.float32)[at][None] + q[..., 0] + turn)).astype(np.int32)       # beyond the ends it goes back
        row = H - 1 - np.abs(H - 1 - np.abs(np.arange(H, dtype=np.float32)[:, None] + q[..., 1] + lift)).astype(np.int32)
        c = src.reshape(3, -1).take(row * W + col, 1)
    e = f[..., 2] * zoom
    s = np.clip((1 - 1.5 * 1.21) - 1.5 * (f[..., 0] * (f[..., 0] - 2.2 * cos(lamp)) + f[..., 1] * (f[..., 1] - 2.2 * sin(lamp))), 0, 1)           # how near its slope is to the lamp's
    s = s * s * s * (.35 + .65 * f[..., 3]) * glare
    line = np.clip(1.4 - e, 0, 1)
    lit_ = 1 - .8 * line
    if gain != 1 or deep:
        if full > .5:
            deep = deep + .45 * max(0.0, 1 - gain)               # less light is redder light
        c *= rgb(gain * np.exp(-deep * R.SWALLOW))
    c *= lit_
    c += paint(np.sqrt(s) * .95 + line * (.16 * gain + .3 * s), LIQUOR if full > .5 else EMPTY) * (.25 + .75 * np.minimum(1, s + line))
    if gap:
        c *= np.clip(e - gap * np.clip((np.abs(x[None] - cx) + 2 * np.abs(y[:, None] - cy)) / 170, .12, 1), 0, 1)
    return c


def dimmed(c, f):
    """Less light in liquor is redder light: gold goes out through amber and brown fire, never through olive."""
    f = np.asarray(f, np.float32)
    return np.stack([c[0] * f, c[1] * (f * np.sqrt(f)), c[2] * (f * f)])


def rosette(pic, x, size, a, m, full=1.0, seed=0, stay=1.0, zoom=.42):
    """The foot of a glass from below, size pixels round, lit from inside: it opens like an eye, and at once it is too bright to look at."""
    if size < 4 or stay < .02:
        return
    at = slice(max(0, int(x + 256 - size - 3)), min(W, int(x + 256 + size + 3)))
    flash = exp(-a / .07)
    c = facets("star", 300 * seed + 70 * (1 - exp(-a / .15)), 40 * seed, 1.3 * seed + 9 * a, x, 0, zoom, 1.25 + 1.1 * flash, 1.0 + .8 * flash, 0, full, at=at)
    d = np.sqrt((X[:, at] - x) ** 2 + Y ** 2) - size
    shine = CHAMPAGNE if full > .5 else ICE
    c += paint(.8 * flash * np.exp(-((d + size) / (.6 * size)) ** 2), LIQUOR if full > .5 else EMPTY)
    on = np.clip(.5 - d, 0, 1)
    ring = np.clip(1.6 - np.abs(d + 1.5), 0, 1) + .45 * np.clip(1.2 - np.abs(d + 6), 0, 1)
    part = pic[:, :, at]
    part *= 1 - on * stay
    part += (c * on + ring * shine * (.55 + .45 * flash)) * stay


# ── smoke, and later liquor: sheets, and specks of light on them ──────────────────────────
NU, NV = 600, 50
_j = S.dice(4, 2, NV, NU)
_U = ((np.arange(NU, dtype=np.float32) + _j[0]) / NU).astype(np.float32)
_V = ((np.arange(NV, dtype=np.float32)[:, None] + _j[1]) / NV * 2 - 1).astype(np.float32)
GU, GV = 181, 21                                         # the sheet itself is bent at so many places; the specks lie on it between them
_GRID = np.linspace(0, 1, GU, dtype=np.float32)[None], np.linspace(-1, 1, GV, dtype=np.float32)[:, None]


def _between(at, n):
    """A matrix: a line known at n places, read at `at` (0..1)."""
    x = at * (n - 1)
    i = np.minimum(x.astype(int), n - 2)
    m = np.zeros((len(at), n), np.float32)
    m[np.arange(len(at)), i], m[np.arange(len(at)), i + 1] = 1 - (x - i), x - i
    return m


@lru_cache(4)
def _specks(few):
    """How to get from the places of the sheet to the specks: they lie in rows, each pushed a little out of its place, or one would see the rows. And what of their light never changes."""
    u = _U[:, ::few]
    return (_between((np.arange(NV) + .5) / NV, GV), _between((np.arange(0, NU, few) + .5) / NU, GU).T, (_j[0][:, ::few] - .5) / few, _j[1][:, ::few] - .5,
            u, ((1.38 - .90 * u) * few) * np.clip(u * 30, 0, 1))


def scatter(place, few):
    """One coordinate of all the specks, from that of the sheet's own places."""
    down, across, ju, jv, _, _ = _specks(few)
    p = down @ (place @ across)
    out_ = p.copy()
    out_[:, :-1] += (p[:, 1:] - p[:, :-1]) * ju[:, :-1]
    out_[:-1] += (p[1:] - p[:-1]) * jv[:-1]
    return out_


def _sn(x):
    """A wave, x in turns."""
    return np.sin(x * np.float32(TAU))


def land(x, y, light=None):
    """Counts the specks at each pixel, a little out of focus."""
    k = np.clip(H // 2 + 8 - y, 0, H + 15).astype(np.int32) * (W + 32) + np.clip(x + (W // 2 + 16), 0, W + 31).astype(np.int32)
    p = np.bincount(k.ravel(), None if light is None else light.ravel(), (H + 16) * (W + 32)).reshape(H + 16, W + 32)[7:-7, 15:-15].astype(np.float32)
    p = p[:-2] + 2 * p[1:-1] + p[2:]
    return (p[:, :-2] + 2 * p[:, 1:-1] + p[:, 2:]) * (1 / 16)


def veil(m, x0, x1, y0=0.0, wide=16.0, wild=1.0, seed=0, calm=.10, flow=.16, tear=1.0, grown=1.0, y1=0.0, few=1):
    """One sheet of smoke, from x0, where it is a thread, to x1. calm: how much of the way it stays a thread; flow: how fast it goes; tear: how much the kicks do to it;
    few: 2 with half as many specks, for what lies behind another."""
    r = S.dice(300 + seed, 8)
    t, (u, v) = m.pos, _GRID
    g = np.clip((u - calm) / (1 - calm), 0, 1)
    far = g
    g = g * (1.6 - .6 * g) * wild
    q = u - flow * t
    a = _sn(1.3 * q + .22 * v + r[0])
    b = _sn(2.1 * q - .31 * v + r[1] + .05 * t)
    c = _sn(3.4 * q + .25 * a + .42 * v + r[2])
    d = _sn(4.7 * q - .3 * b + .55 * v * g + r[3] - .04 * t)
    e = _sn(8.3 * q + .35 * c + .8 * v * g + r[4])
    x = x0 + (x1 - x0) * u + g * (34 * c + 22 * d * a + 13 * e)
    y = y0 + y1 * u + v * wide * (.10 + .9 * far) * (.35 + .65 * b) + g * (9 * a + 11 * d + 7 * c * b)
    if tear:
        for back in range(2):
            i = since(KICK[0], t)[0] - back
            ago = t - KICK[0][i] if i >= 0 else 9
            if ago < 1.0:
                at = 200 * float(S.dice(90 + i, 1)[0]) - 100 + (x0 + x1) / 2
                s = x - at - 30 * _sn(.017 * y + r[5]) - 11 * _sn(.047 * y + r[6] + .2 * v)      # never a clean cut
                far = np.abs(s)
                push = tear * float(KICK[1][i]) * 56 * (1 - exp(-ago / .03)) * exp(-ago / .32) * np.exp(-far / 66)
                x = x + push * s / (far + 5)
                y = y + (.034 * push) * y * _sn(.013 * s + r[5]) + .20 * push * _sn(.021 * s + 1.3 * v + r[7])
    u, light = _specks(few)[4:]
    return land(scatter(x, few), scatter(y, few), light if grown > 1.11 else light * np.clip((grown - u) * 9, 0, 1))


SMOKY = planes(table((0, np.float32([0, 0, 0])), (.12, np.float32([.008, .016, .045])), (.40, np.float32([.07, .13, .29])), (.72, np.float32([.34, .50, .80])), (1, np.float32([.88, .95, 1]))))


def ray(m, x=60.0, lean=.9, wide=70.0):
    """The cold beam: from above, it widens as it comes down. 0..1 for each pixel."""
    x = x + 26 * sin(.27 * m.pos)
    d = np.abs(X - x + lean * (Y - 32)) / (wide * (1 + .010 * (32 - Y)))
    return .13 + .87 * np.clip(1.6 - d * 1.5, 0, 1)


FIRE = planes(table((0, np.float32([0, 0, 0])), (.14, np.float32([.05, .002, 0])), (.34, np.float32([.42, .022, 0])), (.60, np.float32([1, .13, .008])), (.82, np.float32([1, .42, .05])), (1, np.float32([1, .86, .48]))))


def show_smoke(pic, dens, beam, light=1.0, ember=None):
    """Smoke is only there where light falls on it: the beam's, and red next to the coal. ember: (x, how bright)."""
    v = 1 - np.exp(-dens * .55)
    cold = light * (.30 + .70 * beam)
    if ember:
        d = np.sqrt((X - ember[0]) ** 2 + (1.3 * Y) ** 2)
        cold = cold * np.clip((d - 34) / 90, 0, 1)         # red next to the fire, cold away from it, and between them it is dark: the two never mix to pink
        pic += paint(v * np.exp(np.minimum(22 - d, 0) / 40) * (.35 + .75 * ember[1]), FIRE) * light
    pic += paint(v * (.25 + .75 * beam), SMOKY) * cold


PATH = [(1, -196), (33, -150), (49, -128), (66, -70), (80, -10), (81, 0), (89, 0), (90, 40), (105, 104), (120, 150), (133, 178), (136, 196)]


def where(m):
    """How far the ember has come."""
    return along(PATH, m.bar)


@lru_cache(2)
def _ash(n=150):
    """Flakes, 128 x 768: two random numbers that belong to each, and for each pixel how near the crack between them is, and how flat the flake there."""
    r = np.random.default_rng(8)
    at = r.random((n, 2)) * 128
    round_ = lambda d: (d + 64) % 128 - 64                                       # it goes on for ever, without a seam  # noqa: E731
    for _ in range(4):
        d = np.hypot(*round_(at[:, None] - at[None]).transpose(2, 0, 1)) + np.eye(n) * 1e9
        k = d.argmin(1)
        at = (at + round_(at - at[k]) * np.clip(6 / d.min(1) - .5, 0, .5)[:, None]) % 128
    y, x = np.mgrid[0:128, 0:128].astype(np.float32)
    x, y = x + 2.2 * np.sin(y * TAU * 6 / 128), y + 2.2 * np.sin(x * TAU * 5 / 128 + 1)
    d = np.sqrt(round_(x[..., None] - at[:, 0]) ** 2 + (round_(y[..., None] - at[:, 1]) * 1.25) ** 2)
    two = np.sort(d, 2)[..., :2]
    who = d.argmin(2)
    q = r.random((n, 3), np.float32)
    gap = (two[..., 1] - two[..., 0]).astype(np.float32)
    return [np.tile(z, (1, 6)) for z in (q[who, 0], q[who, 1], np.exp(-gap / 1.2), np.clip((gap - .9) * .9, 0, 1))]


def coal(pic, m, x, y=0.0, wide=17.0, light=1.0, b=None, ash=1.0, both=False):
    """The ember, from so near that it is higher than the screen: a ragged front of fire that eats its way to the right. Behind it lies what it has eaten, grey flakes with a last glow in the cracks between them, falling into
    the dark. With every breath the fire goes deeper into the ash and gets lighter in the middle. both: a coal that lies there, with ash to both sides."""
    if light < .02:
        return
    b = breath(m) if b is None else b
    i0, i1 = max(0, int(x + 256 - 112)), min(W, int(x + 256 + (112 if both else 40)))
    if i1 - i0 < 3:
        return
    px = X[:, i0:i1] - x
    t = m.pos
    own, own2, crackline, flat = (z[int(y):int(y) + H, i0 + 32:i1 + 32] for z in _ash())
    rag = 5 * np.sin(Y * .13 + 1 + .11 * t) + 3.2 * np.sin(Y * .37 + 2.1) + 1.6 * np.sin(Y * .83 + .2 * t) + 7 * (own - .5) - .010 * Y * Y       # the front, bent, and it follows the flakes
    d = px - rag                                             # 0 at the front, negative behind it
    if both:
        d = -np.maximum(np.abs(px + -.9 * np.sign(px) * rag) - wide * (.15 + .5 * b), 0) - wide * .25 * (1 - b)
        ahead = np.zeros_like(px)
    else:
        ahead = np.clip(d, 0, None)
    back = np.clip(-d, 0, None)
    live = .5 + .5 * np.sin(t * (2.5 + 5 * own2) + own * 40)
    deep = wide * (.55 + 1.25 * b)
    core = np.maximum(back - wide * .25, 0) / deep
    core = np.exp(-core * np.sqrt(core))
    heat = core * (.24 + .46 * b + .30 * (own - .5) + .14 * live) * (1 - .30 * np.clip(back / (deep + 8), 0, 1)) + crackline * (.13 + .30 * core * (.5 + b) + .16 * np.exp(-back / 34) * (.4 + live) * (.6 + b))
    grey = np.clip((own2 - .15 - 1.5 * core * (.35 + b)) * 5, 0, 1) * flat * ash
    on = (ahead < .5) * light
    tail = np.exp(-back / 46) * np.clip((98 - back) / 24, 0, 1)
    c = paint(heat * (1 - .85 * grey) * np.minimum(1, tail * 3), FIRE)
    c += (grey * tail * (.045 + .06 * own)) * rgb([.86, .90, 1])
    part = pic[:, :, i0:i1]
    part *= 1 - on * np.minimum(1, 2 * tail)
    part += c * on
    if not both:                                             # what it throws ahead
        f = np.exp(-ahead / (4 + 9 * b)) * np.clip(1.6 - ahead / 26, 0, 1) * (ahead > 0)
        part += paint(f * (.34 + .40 * b), FIRE) * light


# ── what light does on the table, and what stands in the glass ────────────────────────────
_PX = ((np.arange(-W * .625 - 40, W * .625 + 40, dtype=np.float32) + .5) / 1.25)[None]
_PY = ((np.arange(-H * .625 - 17, H * .625 + 17, dtype=np.float32) + .5) / 1.25)[:, None]
_JX, _JY = S.dice(71, _PY.shape[0], _PX.shape[1]) * .8 - .4, S.dice(72, _PY.shape[0], _PX.shape[1]) * .8 - .4
_WAVES = ((.052, .030, 0, 1.0), (-.034, .062, 1.1, .85), (.021, -.075, 2.3, .8), (.094, .021, 3.2, .42))


def burning(m, lean=0.0, gather=1.0, drift=0.0, few=1):
    """Light that has fallen through cut glass and lies on the table: it gathers in curved lines and knots. gather: how sharp. The cuts are long waves here, crossed. few: 2 counts half as many specks."""
    x, y, t = _PX[:, ::few], _PY, m.pos
    ax, ay, by = [], [], []                                  # sin(ax + by) is a sum of two products: no wave has to be worked out for each speck
    for a, b, p, much in _WAVES:
        b = b + .03 * lean * (a == .094)
        q = a * x[0] + TAU * (p + drift * a * 6 + .10 * t * (.6 + much))
        sin_, cos_ = np.sin(q) * much, np.cos(q) * much
        ax += [a * sin_, a * cos_]
        ay += [b * sin_, b * cos_]
        by += [np.cos(b * y[:, 0]), np.sin(b * y[:, 0])]
    by = np.stack(by, 1).astype(np.float32)
    f = 150 * gather
    gx, gy = by @ (np.stack(ax).astype(np.float32) * f), by @ (np.stack(ay).astype(np.float32) * (.62 * f))
    d = land(gx + (x + _JX[:, ::few]) + (26 / 32 * lean) * y, gy + (y + _JY[:, ::few])) * (few / 1.56)
    low = soft(d, 2, 2)
    return low + (d - low) * np.clip(low * .9 - .5, 0, 1)                 # where little light falls one would count the single specks: soften those


def shore(m, y, light=1.0, deep=.3, foam=1.0):
    """Liquor from the side, up to the height y (one number for each column): dark in the depth, a burning line where it ends, light that wanders in it."""
    y = np.asarray(y, np.float32).reshape(1, -1)
    d, slope = y - Y, np.gradient(y[0])[None]
    wave = 40 * _sn((X * .015 + .05 * Y + 2.1 * m.pos) / TAU) + 70 * slope
    c = dimmed(behind(X * .9 + wave + 14 * m.pos + 300, Y * 1.6 + .5 * wave + 90) * rgb([1.5, 1.3, .9]), np.clip(d, 0, 1) * light * (1 - .3 * deep) * (.45 + .55 * np.exp(-np.maximum(d, 0) / 40)))
    line = np.clip(1.7 - np.abs(d - 1), 0, 1) * (.55 + .45 * np.clip(slope * 3 + .4, 0, 1)) * foam
    return c + paint(np.clip(line * light + .30 * light * foam * np.exp(-np.maximum(d, 0) / 4) * (d > 0), 0, 1), LIQUOR)


def turned(a, b, c):
    """A rotation, as three rows."""
    ca, sa, cb, sb, cc, sc = cos(a), sin(a), cos(b), sin(b), cos(c), sin(c)
    return np.array([[cc * cb, cc * sb * sa - sc * ca, cc * sb * ca + sc * sa], [sc * cb, sc * sb * sa + cc * ca, sc * sb * ca - cc * sa], [-sb, cb * sa, cb * ca]], np.float32)


@lru_cache(8)
def _flaw(seed):
    """What is inside a block of ice: cracks as flat mirrors: (a number for its clouds, which side of the cracks each place is on, distance to them), 96 x 96."""
    y, x = np.mgrid[-1:1:96j, -1:1:96j].astype(np.float32)
    r = np.random.default_rng(seed)
    near, side = np.full_like(x, 9), np.zeros_like(x)
    for _ in range(4):
        a, o = r.random() * TAU, r.random() * .9 - .45
        d = x * cos(a) + y * sin(a) - o + .06 * np.sin(5 * (y * cos(a) - x * sin(a)) + a)
        near = np.minimum(near, np.abs(d))
        side += np.where(d > 0, 1, -1) * (.5 + r.random())
    return float(a), side.astype(np.float32), near


_AT = np.arange(H * W, dtype=np.int32).reshape(H, W)


def blocks(pic, m, where_, crackle, deep=0.0, ago=9.0):
    """Clear ice in the liquor. where_: [(x, y, half size, (three angles), seed)]. Each side of a block shows the liquor behind it from another place, its edges are white, and in it there are flaws
    that flash when it cracks."""
    all_ = pic.reshape(3, -1)
    dim = rgb(.95 * np.exp(-deep * R.SWALLOW))[:, 0]
    for x, y, size, ang, seed in where_:
        rot = turned(*ang) * np.float32([1.35, .92, 1.1])
        cloud, side, near = _flaw(seed)
        for f in range(3):
            s = 1 if rot[2, f] > 0 else -1                   # the side that looks at us
            (ox, oy), (ax, ay), (bx, by) = ((float(v) for v in rot[:2, g] * h) for g, h in ((f, s * size), ((f + 1) % 3, size), ((f + 2) % 3, size)))
            det = ax * by - ay * bx
            if abs(det) < .05 * size * size:
                continue
            ox, oy, wide, tall = ox + x, oy + y, abs(ax) + abs(bx) + 1, abs(ay) + abs(by) + 1
            i0, i1, j0, j1 = max(0, int(ox + 256 - wide)), min(W, int(ox + 257 + wide)), max(0, int(32 - oy - tall)), min(H, int(33 - oy + tall))
            if i1 - i0 < 3 or j1 - j0 < 3:
                continue
            qx, qy = X[:, i0:i1] - ox, Y[j0:j1] - oy
            p, q = qx * (by / det) - qy * (bx / det), qy * (ax / det) - qx * (ay / det)
            here = np.flatnonzero(np.maximum(np.abs(p), np.abs(q)) < 1.04)              # from here on only the pixels of this side
            if not len(here):
                continue
            p, q = p.ravel()[here], q.ravel()[here]
            flat = _AT[j0:j1, i0:i1].ravel()[here]
            p2, q2 = p * p, q * q
            r = np.sqrt(np.sqrt(np.sqrt(p2 * p2 * p2 * p2 + q2 * q2 * q2 * q2)))         # melted: no sharp corners
            la, lb = sqrt(ax * ax + ay * ay), sqrt(bx * bx + by * by)
            e = (1 - r) * (min(la, lb) * min(1.0, abs(det) / (la * lb) + .25))
            ha = .5 + .28 * np.sin(2.23 * p + 1.26 * q + cloud) + .20 * np.sin(2.81 * q - 1.65 * p + 2 * cloud)                # cloudy, never twice the same
            bend = r * r
            bend = 1 + 1.6 * bend * bend                     # it is thick glass, and it bends most at its edges
            c = behind(p * 34 * bend + ha * 60 + (x * .5 + f * 190 + seed * 77 + 20 * m.pos), q * 26 * bend + ha * 34 + (f * 70 + 90)) * dim
            face = float(np.clip(.30 + .60 * rot[1, f] * s + .35 * rot[0, f] * s, 0, 1))
            glare = np.clip(_sn(p * .334 + q * .207 + ha * .398 + (.35 * f + float(rot[0, f]) * .8)) * 2.4 - 1.35, 0, 1)         # the lamp in the melted, uneven side
            cold_ = .06 + (.42 * face) * np.clip(.55 + (.45 * s) * q - .3 * ha, 0, 1) + (.19 + .56 * face) * glare
            if crackle > .03:
                k = np.clip(q * 46 + 48, 0, 95).astype(np.int32) * 96 + np.clip(p * 46 + 48, 0, 95).astype(np.int32)
                cold_ += .55 * crackle * np.clip(side.take(k) * .7, 0, 1) * ha + crackle * np.clip(1.15 - near.take(k) * 27, 0, 1)
            rim_ = .5 + .5 * _sn(p * .382 + q * .280 + (f * .255 + .1 * m.pos))
            cold_ += np.clip(1.4 - e, 0, 1) * (.22 + .75 * face * rim_) + (.34 * face) * np.exp(np.minimum(e, 20) * (-1 / 3.5)) * rim_
            cold_ = np.clip(cold_, 0, 1.4).astype(np.float32)
            lit_ = np.minimum(cold_, 1)
            c = c * (1 - .55 * lit_) + paint(lit_, EMPTY) * np.minimum(1, .35 + cold_)
            on = np.clip(e * 1.2 + .4, 0, 1)
            c = all_.take(flat, 1) * (1 - on) + c * on
            for plane, new in zip(all_, c):
                plane[flat] = new


@lru_cache(4)
def _broken(seed):
    """Broken ice, larger than the screen: which splinter, how far the next break is, how each one lies (three numbers). Ice breaks along straight lines, into long pieces."""
    r = np.random.default_rng(90 + seed)
    y, x = np.mgrid[0:96, 0:640].astype(np.float32)
    n = 110
    turn_ = (.30, -.38, .22, -.26)[seed]
    ax, ay = r.random(n) * 700 - 30, r.random(n) * 150 - 27
    dx, dy = x[..., None] - ax, y[..., None] - ay
    d = np.hypot((dx * cos(turn_) + dy * sin(turn_)) * .34, dy * cos(turn_) - dx * sin(turn_))
    two = np.partition(d, 1, 2)[..., :2]
    e = two[..., 1] - two[..., 0]
    steep = np.hypot(*np.gradient(e))
    return d.argmin(2).astype(np.int32), (e / np.clip(steep, .3, 2)).astype(np.float32), r.random((n, 3), np.float32)


def split(pic, m, light=1.0, track=SNARE, tau=.12):
    """The snare: ice breaks. From one point the breaks run outward, straight and sharp, and the plates between them come loose: each shows what is behind it a little shifted, and some of them catch the cold light."""
    i, ago = since(track[0], m.pos)
    if i < 0 or ago > .42:
        return
    r = S.dice(620 + i, 4)
    much = light * float(R.SNARE[1][i])
    x0, y0 = (105 if i % 2 else -105) + 150 * (r[0] - .5), 34 * (r[1] - .5)
    reach = 205 * (1 - exp(-ago / .02)) * (.7 + .3 * much)
    at = slice(max(0, int(x0 + 256 - reach)), min(W, int(x0 + 256 + reach) + 1))
    n = at.stop - at.start
    ox, oy = int(r[2] * 120), int(r[3] * 30)
    who, gap, lie = _broken(i % 4)
    who, gap = who[oy:oy + H, ox:ox + W][:, at], gap[oy:oy + H, ox:ox + W][:, at]
    px, part = X[:, at] - x0, pic[:, :, at]
    dist = np.abs(px) + 1.2 * np.abs(Y - y0)
    there = np.clip((reach - dist) / 60, 0, 1)
    here = there * exp(-ago / .16)
    qx, qy, own = (lie[:, a].take(who) for a in range(3))
    k = np.clip(np.arange(H, dtype=np.int32)[:, None] + ((qy - .5) * 16 * here).astype(np.int32), 0, H - 1) * n + np.clip(np.arange(n, dtype=np.int32)[None] + ((qx - .5) * 40 * here).astype(np.int32), 0, n - 1)
    moved = part.reshape(3, -1).take(k, 1)
    face = np.clip(own * 3.2 - 2.0, 0, 1) * (.4 + .6 * np.clip(.5 + px * (qx - .5) / 40 + (Y - y0) * (qy - .5) / 14, 0, 1))
    line = np.clip(1.5 - gap, 0, 1) * np.clip(1.25 - dist / 230, 0, 1)
    cold = there * (line * (.75 * exp(-ago / tau) + .25 * exp(-ago / .22)) + face * .80 * exp(-ago / .085)) * much
    part[:] = moved * (1 - np.clip(cold * 1.3 + .4 * here * much, 0, .92)) + paint(cold * 1.1, EMPTY) * np.minimum(1, .35 + cold)


def ring(pic, m, light=1.0):
    """The finger on the rim: the brim of the glass, a long thin ellipse, and a light that runs round it faster and faster as the tone goes up."""
    now = sings(m)
    if now is None:
        return
    u, k = now
    rx, ry = 120 + 112 * u ** .7, 8 + 19 * u
    out = np.zeros((H, W), np.float32)
    ang = np.arctan2(Y / ry, X / rx) / TAU
    run = (((ang - 3.2 * u * u) % .5) * 2) ** 5              # two lights, opposite each other
    for part, much in ((1.0, 1.0), (.90, .45)):              # the rim has an outer and an inner edge
        a, b = X / (rx * part), (Y - 2 * (1 - part) * ry) / (ry * part)
        r = np.sqrt(a * a + b * b)
        d = np.abs(r - 1) * r / np.maximum(np.sqrt((a / (rx * part)) ** 2 + (b / (ry * part)) ** 2), 1e-4)
        out = np.maximum(out, much * (np.clip(1.6 - d, 0, 1) * (.30 + .85 * run) + .5 * np.exp(-d / 2.6) * run))
    pic += paint(np.clip(out * k * light, 0, 1), LIQUOR)


def beads(pic, m, light=1.0, n=60, speed=1.0, seed=0):
    """Drops of liquor in the air: each one holds a light on one side and throws one on the other."""
    r = S.dice(1300 + seed, 5, n)
    v = (40 + 260 * r[2] ** 2) * speed
    x = (r[0] * 640 + v * m.pos) % 640 - 320
    y = (r[1] - .5) * 70 + 9 * np.sin(m.pos * (1 + 2 * r[3]) + 9 * r[4])
    size = .9 + 2.9 * r[2] ** 2
    o = np.arange(-5, 6)
    at = np.abs(x) < W / 2 + 5
    x, y, size = x[at] + W / 2 + 11.5, H / 2 + 11.5 - y[at], size[at, None, None]
    i, j = np.round(x).astype(int), np.clip(np.round(y).astype(int), 5, H + 18)
    dx, dy = (i[:, None] + o - x[:, None])[:, None, :], (j[:, None] + o - y[:, None])[:, :, None]
    k = ((j[:, None] + o)[:, :, None] * (W + 24) + (i[:, None] + o)[:, None, :]).ravel()
    body, shine = (np.bincount(k, (w * light).ravel(), (H + 24) * (W + 24)).reshape(H + 24, W + 24)[12:-12, 12:-12].astype(np.float32) for w in (
        .75 * np.clip(size + .5 - np.sqrt(dx ** 2 + dy ** 2), 0, 1), np.clip(.45 * size + .85 - np.sqrt((dx + .35 * size) ** 2 + (dy + .35 * size) ** 2), 0, 1)))
    pic += body * AMBER + shine * CHAMPAGNE


# ── the call ──────────────────────────────────────────────────────────────────────────────
PLACE = (-170, 0, 170)


def crown(k, a, m):
    """A splash, seen from above, three pictures of it: a sheet that has been thrown outward from the middle, thick at its brim, with fingers, and drops that have left them."""
    r = S.dice(1700 + int(m.bar), 8)
    turn_, out_ = _U, .5 + .5 * _V
    size = (58, 132, 262)[k] * (1 + .07 * (1 - exp(-a / .12)))
    fingers = .5 + .5 * _sn(turn_ * 13 + .35 * _sn(turn_ * 5 + r[0]))
    long = (.62 + .20 * _sn(turn_ * 3 + r[1]) + .34 * fingers ** 3) * size
    rad = long * (.30 * k * .5 + (1 - .15 * k) * out_ ** .55)
    dens = land(rad * _sn(turn_ + .25) * 1.15, rad * _sn(turn_) * (.44 - .04 * k)) * (.20, .50, .42)[k]
    q = S.dice(1750 + int(m.bar), 4, 90)
    far = size * ((.75 + .4 * q[1]) if k == 0 else (.55 + .75 * q[1]) if k == 1 else (.15 + .85 * q[1]))
    x, y = far * np.cos(q[0] * TAU) * 1.15, far * np.sin(q[0] * TAU) * .42
    drops = S.dots(x, y, .8, 1.0 + 2.2 * q[2]) + S.dots(x - .8, y + .8, .5, .8)
    c = gold(dens, Pour(m), .5) * 1.1
    near = min(size, 95)
    glow = .95 * exp(-a / .045) * np.exp(-(X / near) ** 2 - (2.4 * Y / near) ** 2)
    return c + paint(np.clip(drops + glow, 0, 1), LIQUOR)


def three(pic, m):
    """THE CALL on the screen: black, and then left, middle, right a rosette of cut glass, one with each stab. 0: one takes the light from the other. 1: they stay. 2: larger, and they overlap.
    3: both ends at once, and the third is as wide as the screen. 4: each is the whole screen, nearer every time. 5: the same burst three times, each time further apart."""
    now = call(m)
    if now is None:
        return False
    stage, n, ago = now
    x = six(m)
    pic *= 0
    full = 1.0 if m.bar < 133 else 0.0
    seed = STAB.index(STAB[n - 1]) + int(m.bar) % 7
    if stage >= 4:
        k = n - 1
        flash = exp(-ago / .07)
        near = (.55, .95, 1.7)[k] * (1 + .10 * (1 - exp(-ago / .1))) if stage == 4 else (.8, 1.05, 1.4)[k] * (1 + .06 * (1 - exp(-ago / .08)))
        kind = "star" if stage == 5 or k != 1 else "stars"
        gap = 0 if stage == 4 else (.3, 1.6, 4.2)[k] + 1.2 * (1 - exp(-ago / .1))
        c = facets(kind, 210 * k + 60 * ago, 50 * k, 1.7 * k + 7 * ago, 0, 0, near, 1.35 + .25 * k + 1.1 * flash, 1.0 + .8 * flash, 0, 1, gap)
        reach = (150, 215, 330)[k] * (1 - exp(-ago / .025)) + 20
        d = np.sqrt(X * X + (2.2 * Y) ** 2)
        c *= np.clip((reach - d) / 26, 0, 1)
        if stage == 4:
            c += paint(.55 * flash * np.exp(-(d / (50 + 20 * k)) ** 2), LIQUOR)
        pic += c
        if stage == 5:                                       # and what was in it: a crown of liquor that hangs in the air
            c = crown(k, ago, m)
            pic *= 1 - (.8, .7, .25)[k] * np.minimum(1, 2 * c[0])
            pic += c
        return True
    for k in range(n):
        a = (x - STAB[k] + .55) * SIX
        latest = k == n - 1
        stay = 1.0 if latest else exp(-(a - 2 * SIX) / .03) if stage == 0 else .62
        open_ = 1 - (1 - min(1.0, a / .08)) ** 3
        if stage == 3:
            for s in ((-1, 1) if k < 2 else (0,)):
                rosette(pic, s * (205, 118, 0)[k], (58, 66, 104)[k] * open_, a, m, full, seed + k, stay, (.40, .46, .72)[k])
        else:
            order = 2 - k if stage == 2 else k               # as on the ceiling, the third time it comes from the other side
            rosette(pic, PLACE[order], (60, 62, 80)[min(stage, 2)] * open_, a, m, full, seed + k, stay, (.42, .44, .56)[min(stage, 2)])
    return True


# ── the scenes ────────────────────────────────────────────────────────────────────────────
STEPS = np.unique(np.round(np.concatenate([HAT[0], KICK[0], SNARE[0]]), 2))


def lamp_of(m, slow=False):
    """The lamp goes one step with every stroke of the drums, hats too, and rests in between: so what runs through the cuts is this song's own rhythm. slow: only with the kick."""
    i, ago = since(KICK[0] if slow else STEPS, m.pos)
    return .62 * (i + 1 - exp(-ago / .022))


def lit(q, m, pic):
    """1-8. Black. Something is lit at the left end: sparks, an ember. A thread of smoke leaves it and goes a little further with every line. 7:4 is one long breath out, the whole screen fills, and it is gone."""
    x = where(m)
    fire = float(ease(m.pos, .72, 1.2)) * exp(-max(0, m.pos - 1.25) / .30)
    if fire > .01 and m.pos < 2.6:
        shake = .75 + .25 * sin(m.pos * 70)
        d = np.sqrt((X - x) ** 2 + (1.2 * Y) ** 2)
        pic += (fire * shake * (np.exp(-d / 26) + .7 * np.exp(-(d / 9) ** 2))) * rgb([1, .36, .05])
        pic += np.minimum(1, S.sparks(m.pos - 1.08, 40, 3, x + 4, 0, 420, 0, 80, 120, .7, .8) * float(ease(m.pos, 1.09, 1.17))) * rgb([1, .55, .16])
    if m.pos > 1.2:
        blow = float(ease(m.pos, when(7, 4), when(7, 11)))
        gone = float(ease(m.pos, when(8, 4), when(8, 15)))
        b = ray(m, 40)
        d = veil(m, x + 12, 290, 0, 15, .85 * (1 - blow), 0, .16, .13, 0, float(ease(m.bar, 1.9, 6.5)) * 1.1)
        show_smoke(pic, d, b, .9 * (1 - blow), (x, breath(m)))
        if blow > 0:
            t = m.pos - when(7, 4)
            d = veil(m, x + 10, x + 40 + 560 * float(ease(t, 0, 1.3)), 0, 34, 2.0, 5, .02, .55, 0)
            show_smoke(pic, d, b * .5 + .5, 1.1 * min(1, 2 * blow) * (1 - gone), (x, .8 * (1 - gone)))
        coal(pic, m, x, 0, 16, float(ease(m.pos, 1.1, 1.6)))


def verse(q, m, pic):
    """9-28, 89-100. The smoke hangs in the beam and the ember burns. The kicks tear it. From 22 on there is something behind it that shines golden, cut like a stone."""
    x = where(m)
    late = m.bar > 60
    phrase = int((m.bar - 9) // 4) if not late else 1 + int((m.bar - 89) // 4)
    end = -300 if late else 300
    if phrase in (2, 6):                                     # one phrase of it: the beam alone walks through the room, and shows a wide slow cloud piece by piece
        beam = ray(m, -130 + 380 * ((m.bar - 9) % 4) / 4, -.5, 56)
        d = 1.1 * veil(m, x, end, 0, 34, 1.9, 9, .0, .08, 1.2)
    else:
        beam = ray(m, (40, 110, -30, 80, 10, 120)[phrase % 6] * (-1 if late else 1), .9 if phrase % 2 else -.9)
        d = veil(m, x + (-14 if late else 14), end, 0, 17, 1.0 + .12 * phrase, 1, .10, .15, 1.0)
        if phrase % 2:
            d = d + .8 * veil(m, x, end * .9, 8, 26, 1.7, 2, .05, .10, 1.2, few=2)
    seep = along(R.SEEP, m.bar)
    if seep > .02:                                           # the glass comes forward only where there is no smoke before it, or amber and blue would make mud of each other
        c = facets("star", 9 * m.pos, 3 * m.pos, lamp_of(m, True), 175 if late else 60, 0, .8 + .2 * q.u, seep * 2.3, seep * .5, .85)
        clear = np.exp(-2.6 * soft(d, 7, 4, 4, 4))
        if late:                                             # there the smoke has the left of the ember to itself
            clear = clear * ease(X, x - 40, x + 30)
        pic += dimmed(c, clear * (.30 + .70 * ray(m, 175 if late else 60, .9, 110)))
    show_smoke(pic, d, beam, 1.05, (x, breath(m)))
    split(pic, m, .55 + .25 * (m.bar >= 24))
    coal(pic, m, x, 0, 17)


def roll(q, m, pic):
    """29-32, 63-64, 101-104. The glass is lifted off the table and comes toward us through the smoke. With each tom the lamp jumps on to other cuts; it starts as a point of light and fills the screen."""
    u, x = q.u, where(m)
    late = m.bar > 90
    i, ago = since(TOM[0], m.pos)
    kick = exp(-ago / .06) if i >= 0 else 0
    near = .16 * (1.25 / .16) ** (u ** 1.15) * (1 + .05 * kick)
    c = facets("star", 26 * i, 11 * i, 2.1 * i, 0, 0, near, .45 + .9 * u, .5 + .5 * u + .5 * kick)
    size = 34 + 300 * u ** 1.6
    d = np.sqrt(X * X + (Y * (1 + .6 * u)) ** 2)
    pic += c * np.clip((size - d) / (5 + 26 * u), 0, 1)
    pic += (np.clip(1.5 - np.abs(d - size), 0, 1) * (1 - u) * .7) * GOLD
    smoke = veil(m, x + (-14 if late else 14), -300 if late else 300, 0, 20, 1.2 + u, 1, .08, .2 + .1 * u, 1.1)
    show_smoke(pic, smoke, ray(m, -40, .9, 90), 1.0 - .8 * u, (x, breath(m)))
    split(pic, m, .8)
    coal(pic, m, x, 0, 17, 1 - float(ease(u, .55, .9)))
    if not late:
        stop = when(int(when_end(q, m)), -3)                 # the toms stop three sixteenths before the hit: only the cuts' edges are left
        if m.pos > stop:
            pic[:] = dimmed(pic, 1 - .9 * float(ease(m.pos, stop, stop + .06)))


def when_end(q, m):
    """The bar in which this scene ends."""
    return round(m.bar - q.bar + q.bars)


def fake(q, m, pic):
    """33-34, 65-66, 105-106. The glass is set down. One flash of cut glass, the liquor in it swings and comes to rest as a line; and in the dark there is one curl of smoke, alive, alone.
    The chord comes back in pieces, each lights the smoke somewhere else. The ember breathes twice. Black."""
    x, at = q.bar * 16, where(m)
    ago = q.beat * R.T.beat_s
    third = m.bar > 100
    if x < 12:
        if ago < .5:
            c = facets("star", 40, 0, 1 + 6 * ago, 0, 0, 1.2 - .5 * ago, 1.6, 1.4)
            d = np.sqrt(X * X + (2.6 * Y) ** 2)
            pic += dimmed(c, exp(-ago / .10) * np.clip((330 - 900 * ago - d) / 60, 0, 1))
        swing = exp(-ago / .42)
        y = -19 + swing * (15 * np.sin(X[0] * .017 + 11 * ago) + 6 * np.sin(X[0] * .041 - 17 * ago))
        away = 1 - float(ease(ago, .45, 1.0))
        if away > .02:
            pic += shore(m, y, (.35 + .65 * swing) * away, .2)
    see = float(ease(x, 4.5, 9)) * (1 - float(ease(x, 28, 28.6))) * (0 if third and x < 8 else 1)
    i, a = since(CHOP[0], m.pos)
    chop = x >= 11.95 and 0 <= i and a < .5
    if see > .02:
        side = -1 if at > 40 else 1
        d = veil(m, at + 10 * side, at + side * 330, -3, 15, 1.15, 1, .20, .20, 0, 1.0, 6)
        lone = ray(m, at + side * 120, -.6, 80)
        show_smoke(pic, d, lone, see * (.95 if x < 12 else .35), (at, breath(m)))
        if chop and x < 28.3:                                # a piece of the chord: a hard cold light from another side, for a moment
            n = i % 5
            cx = (150, -120, 40, 200, -20)[n]
            d = veil(m, cx - 260, cx + 300, 0, 30, 2.1, 10 + n, .0, .10, 0)
            k = exp(-a / .16)
            show_smoke(pic, d, np.clip(1.5 - np.abs(X - cx - 1.2 * Y) / (70 + 90 * a), 0, 1), 1.5 * k)
    if third and x > 16:                                     # everything is drawn back into the middle
        u = float(ease(x, 16, 31.5))
        r = S.dice(912, 4, 120)
        go = (r[0] + (x * SIX) * (.5 + 2.2 * u) * (.4 + r[1])) % 1
        far = 270 * (1 - go) ** 1.6
        sx, sy = np.where(r[2] > .5, 1, -1) * far, (r[3] - .5) * 60 * (1 - go) ** .7
        pic += paint(np.clip(S.streaks(sx * 1.09, sy * 1.05, sx, sy, u * (.25 + .6 * go), .8, 26) * .9, 0, 1), LIQUOR)
        pic += paint(u * u * np.exp(-(X / (10 + 30 * u)) ** 2 - (Y / 17) ** 2), LIQUOR)
        split(pic, m, 1.0)
    ring(pic, m)
    coal(pic, m, at, 0, 16, float(ease(x, 5, 9)) * (1 - .7 * third * float(ease(x, 28, 32))))


def poured(pic, m, bar):
    """The first moment of a drop: it is poured in from above, a sheet of light that comes down over the screen in a tenth of a second."""
    ago = m.pos - when(bar)
    if 0 <= ago < .5:
        n = S.noise(X / 26, np.zeros((1, 1)), 6 * ago, 40 + bar) - .5
        front = 32 - 74 * (ago / .11) ** 1.4 - 52 * np.clip(n, 0, 1) ** 1.3 * min(1, ago / .04) + 12 * n                     # it comes in tongues
        pic *= np.clip((Y - front) / 3, 0, 1)
        pic += paint(np.clip(np.clip(1.1 - np.abs(Y - front) / 4, 0, 1) + .95 * exp(-ago / .06) * (Y > front), 0, 1), LIQUOR)


def spot(m, p, wide=165.0):
    """In the drops the light does not fall everywhere: it swings with the bass from one side to the other."""
    return .16 + .84 * np.exp(-((X - 120 * p.lean) / wide) ** 2)


def drop1(q, m, pic):
    """35-40, 43-48. The full glass. The bass tips it, and all that stands behind it slides through the cuts; the kick brings it a hand nearer; the snare is a crack. In every second bar the call."""
    if three(pic, m):
        return
    p, k = Pour(m), since(KICK[0], m.pos)[1]
    n = int((m.bar - 35) // 2)
    kind = ("star", "stars", "star", "flute", "star", "stars", "star")[n % 7]
    cx = (0, 0, -130, 0, 130, 0, 0)[n % 7]
    punch = .24 * exp(-k / .10)
    c = facets(kind, 150 * p.lean + 14 * m.pos, 30 * p.lean + 34 * exp(-k / .12), lamp_of(m), cx, 0, (.95, .90, 1.15, 1, 1.0, 1.15, 1.35)[n % 7] + punch, .35 + 1.0 * p.on, .55 + .55 * p.on, .30 * p.deep)
    pic += dimmed(c, spot(m, p, 190))
    split(pic, m, 1.0)
    poured(pic, m, 35)
    if 43 <= m.bar < 43.4:
        poured(pic, m, 43)
    if m.bar >= 42.9 and m.level("voice") > .5:
        coal(pic, m, where(m), 0, 15)


def stop(q, m, pic):
    """41-42. It stops: one line of liquor, and it trembles. Then six blows, each one pours more into the glass, and we see it through tall round cuts. Then it is gone."""
    x = q.bar * 16
    if x < 11.9:
        ago = q.beat * R.T.beat_s
        c = facets("star", 0, 0, 2, 0, 0, 1.0 + ago, 1.4, 1.2)
        pic += dimmed(c, exp(-ago / .10))
        still = float(ease(ago, .1, .45))
        y = -6 + (17 * exp(-ago / .3) + 1.3) * np.sin(X[0] * .049) * cos(TAU * 6.5 * ago)
        d = np.abs(Y - y[None]) / np.sqrt(1 + np.gradient(y)[None] ** 2)
        pic += (still * (np.clip(2.0 - d, 0, 1) + .25 * np.exp(-d / 4)) * np.clip(1.25 - np.abs(X) / 235, 0, 1)) * GOLD
        coal(pic, m, where(m), 0, 15, still)
        return
    if x < 28:
        i, ago = since(np.array(R.BLOWS), m.pos)
        top = -32 + 64 * np.array([0, .17, .31, .45, .62, .80, 1.08])
        up = 1 - exp(-ago / .035)
        y = top[i] + (top[i + 1] - top[i]) * up + 9 * exp(-ago / .13) * np.sin(X[0] * (.03 + .004 * i) * (-1) ** i + 26 * ago)
        inside = shore(m, y, 1.0, .5 - .08 * i)
        c = facets("flute", 0, 0, lamp_of(m), 23 * (i % 2), 0, 1.0 + .06 * exp(-ago / .06), 1.0, .35, src=inside)
        pic += c + paint(.9 * exp(-ago / .07) * np.clip(1 - np.abs(Y - y[None]) / 11, 0, 1), LIQUOR)
    coal(pic, m, where(m), 0, 15, float(ease(x, 28, 28.5)))


def empty(q, m, pic):
    """49-62. The glass is empty. What falls through it now is cold and lies on the dark table in burning lines; they lean with the bass and draw together with the kick. The rap is the ember in the middle of it.
    From 59 on the bass goes, and the lines go out; the smoke is back."""
    p, x = Pour(m), where(m)
    k = since(KICK[0], m.pos)[1]
    fade = 1 - float(ease(m.bar, 58.9, 60.6))
    if fade > .02:
        d = burning(m, p.lean, .72 + .55 * exp(-k / .12) + .12 * sin(.7 * m.pos), 3.0 * int(m.bar // 2))
        v = np.clip(1 - np.exp(-d * .42), 0, 1) ** 1.35
        light = (.24 + .76 * p.on) * fade * (.22 + .78 * np.exp(-((X - x - 150 + 90 * p.lean) / 190) ** 2))
        pic += paint(v * (.45 + .55 * light), EMPTY) * light
    if m.bar % 4 >= 2 or fade < .9:
        d = veil(m, x + 14, 300, 0, 18, 1.4, 1, .1, .17, 1.2)
        show_smoke(pic, d, ray(m, 60, .9, 80), .75 + .35 * (1 - fade), (x, breath(m)))
    split(pic, m, .9)
    coal(pic, m, x, 0, 18)


def drop2(q, m, pic):
    """67-80. We are in it. The liquor stands high, light burns in it, and in it there is ice: three clear blocks that turn a notch with every snare and crack. The bass is the tide. In the odd bars from 73 on it runs out
    from under the ice, and in the dark the ember speaks."""
    if three(pic, m):
        return
    p, k = Pour(m), since(KICK[0], m.pos)[1]
    rap = m.bar >= 73
    low = 1 - p.on
    tide = 24 - 11 * p.deep - 46 * low * (rap and 1)
    y = tide + 9 * p.lean * np.sin(X[0] * .0062) + (4 + 9 * exp(-k / .14)) * np.sin(X[0] * .021 - 7.5 * m.pos) + 3 * np.sin(X[0] * .049 + 5.2 * m.pos)
    d = burning(m, .8 * p.lean, .55 + .5 * exp(-k / .1), 2.0 * int(m.bar), 2)
    v = np.clip(1 - np.exp(-d * .33), 0, 1) * (.62 + .38 * np.exp(-np.abs(Y + 6) / 26)) * (1 - .25 * p.deep)
    inside = np.clip(y[None] - Y, 0, 1)
    wave = 46 * _sn((X * .013 + .045 * Y + 1.7 * m.pos) / TAU) + 30 * _sn((X * .031 - .06 * Y - 2.3 * m.pos + 1) / TAU) + 60 * p.lean
    pic += behind(X * .9 + wave + 12 * m.pos + 300, Y * 1.5 + .45 * wave + 18 * m.pos + 40) * (inside * (.18 + .82 * p.on) * spot(m, p, 300) * (.95 + .5 * v)) * rgb([1.25, .92, .5])            # what stands behind it, drawn out by the waves
    pic += paint(np.clip(v * 1.45 - .55, 0, 1), LIQUOR) * (inside * (.15 + .85 * p.on))                            # and the light that gathers in it
    e = np.abs(Y - y[None]) / np.sqrt(1 + np.gradient(y)[None] ** 2)
    shine = .30 + .70 * _sn(X * .0021 + .13 * m.pos) ** 2 * (.5 + .5 * _sn(X * .0077 - .21 * m.pos)) + .5 * exp(-k / .08)
    pic += paint(np.clip((np.clip(1.6 - e, 0, 1) + .35 * np.exp(-e / 3)) * (.4 + .6 * p.on) * shine, 0, 1), LIQUOR)
    i, ago = since(SNARE[0], m.pos)
    turn = i + 1 - exp(-ago / .045)                          # a notch with every snare
    crackle = exp(-ago / .10)
    out = []
    for j, (bx, size, seed) in enumerate(((-176, 33, 1), (14, 40, 2), (190, 31, 3))):
        bx = bx + 26 * p.lean + 6 * sin(m.pos * 1.3 + j)
        by = float(np.interp(bx, X[0], y)) - size * .75 + 3 * sin(2 * m.pos + 2 * j)
        out.append((bx, max(-22.0, by), size, (.55 + .23 * turn * (1 if j % 2 else -1) + j, .5 + .31 * turn + 2 * j, .18 * sin(1.1 * m.pos + j) + .10 * p.lean), seed))
    mine = [out[i % 3]]
    blocks(pic, m, [o for o in out if o is not mine[0]], .10 * crackle, .2 + .5 * low)
    blocks(pic, m, mine, crackle, .2 + .5 * low)
    if rap:
        coal(pic, m, where(m) - 80, 2, 17, 1.0)
        ring(pic, m)
    poured(pic, m, 67)


def alone(q, m, pic):
    """81-88. No drums, nothing but the voice and the held chord. The ember is in the middle now, and larger than ever; from it smoke goes out to both sides, slowly, in long folds, through one cold beam."""
    ago = q.beat * R.T.beat_s
    u = q.u
    if ago < .6:
        pic += dimmed(facets("star", 100, 0, 3, 0, 0, 1.4 - .6 * ago, 1.3, 1.0), exp(-ago / .17))
    x = where(m)
    see = float(ease(ago, .15, 1.6))
    beam = ray(m, 130 * sin(.35 * (m.pos - when(81)) - .6), .9, 85)
    d = veil(m, x + 18, 300, 0, 19, 1.3, 1, .12, .11, 0) + veil(m, x - 18, -300, 2, 19, 1.3, 7, .12, .11, 0)
    show_smoke(pic, d, np.maximum(beam, .30 + .15 * u), 1.1 * see, (x, 1.1 * breath(m)))
    coal(pic, m, x, 0, 19, see, both=True)


def sheet(m, seed, y=0.0, wide=22.0, wild=1.6, flow=.55, tear=1.0, back=False):
    """A sheet of liquor from end to end of the screen, and further."""
    return veil(m, 400 if back else -400, -330 if back else 330, y, wide, wild, seed, 0.0, flow, tear)


def gold(dens, p, much=.42):
    """Liquor in the air. The sheets have a body, soft and full of dark amber; where they are folded there is a burning line, and on the side of the lamp they shine like something wet."""
    dens = soft(dens, 2)                                     # it streams along the screen, so that is the way to smooth it
    low = soft(dens, 4.5, 2.8, 4, 2)
    h = 1 - np.exp(low * (-1.3 * much))
    gx, gy = np.zeros_like(h), np.zeros_like(h)
    gx[:, 1:-1], gy[1:-1] = h[:, 2:] - h[:, :-2], h[:-2] - h[2:]
    wet = np.clip((gy * 3.2 - gx * 3.0) - .22, 0, .6)
    fold = np.clip((dens - 1.12 * low) * much * 1.15 - .06, 0, .62)
    body = np.clip(h * 1.3 - .16, 0, 1)
    return paint(np.clip(body * (.36 - .08 * p.deep) + (wet + fold) * np.clip(body * 3, 0, 1), 0, 1), LIQUOR)


def thrown(q, m, pic):
    """107-132. The glass is thrown. The sheets we have seen all night as smoke are liquor now, they stream through the air and burn. From 115 the cuts of the glass are in front of them, and each shows another piece;
    from 123 the glass itself is flying apart. Then the cold comes back into it."""
    if three(pic, m):
        return
    p, k = Pour(m), since(KICK[0], m.pos)[1]
    stage = 0 if m.bar < 115 else 1 if m.bar < 123 else 2 if m.bar < 129 else 3
    flow = .36 if stage < 3 else .24
    hold = .22 + .78 * p.on
    d = sheet(m, 1, -4, 24, 1.7, flow, 1.3)
    if stage in (0, 3):
        d = d + sheet(m, 2, 5 + 6 * p.lean, 24, 1.8, flow, 1.3, True)
    c = gold(d * (1.35 + .5 * exp(-k / .1)), p) * hold
    if stage in (1, 2):
        n = int((m.bar - 115) // 2)
        gap = 0 if stage == 1 else .5 + 1.6 * exp(-k / .16)
        c = facets("star", 50 * p.lean, 0, lamp_of(m), (0, -120, 120)[n % 3], 0, 1.0 + .10 * stage + .22 * exp(-k / .10), 1.15, (.50 + .3 * stage) * hold, 0, 1, gap, src=c)
        if stage == 2:
            c *= .85
    if stage == 3:
        cool = np.clip((-300 + 640 * float(ease(m.bar, 129.6, 133)) - X + 14 * np.sin(Y * .09 + m.pos)) / 40, 0, 1)       # from the left the cold comes back: gold here, smoke there
        c = c * (1 - cool) + paint(c[0] * .85, SMOKY) * cool
    pic += c if stage else dimmed(c, spot(m, p, 260))
    beads(pic, m, (.55 + .45 * p.on) * (1 if stage < 3 else .6), (48, 22, 52, 30)[stage], 1.6, stage)
    split(pic, m, 1.0)
    ring(pic, m)
    if stage != 2 and m.level("voice") > .25:
        coal(pic, m, where(m), 0, 15, 1.0 if stage != 1 else .9)
    poured(pic, m, 107)


def dregs(q, m, pic):
    """133-135. The glass is empty and cold, the call comes once more, in ice. The smoke is back, thin, and the ember has come to the end of the screen."""
    if three(pic, m):
        return
    x = where(m)
    left = 1 - float(ease(q.u, .35, .95))
    if left > .02:
        c = facets("star", 80 * sin(m.pos), 0, lamp_of(m), -60, 0, 1.0 - .25 * q.u, .9, .7, 0, 0)
        pic += c * (left * (.30 + .5 * exp(-since(KICK[0], m.pos)[1] / .2)))
    d = veil(m, x - 14, -300, 0, 18, 1.3, 1, .08, .16, 1.2)
    show_smoke(pic, d, ray(m, -20, .9, 90), .5 + .6 * q.u, (x, breath(m)))
    split(pic, m, .8)
    ring(pic, m, .8)
    coal(pic, m, x, 0, 17)


def out(q, m, pic):
    """136. One hit; the smoke lets go of the ember, the ember glows for the last words, and goes out."""
    x, at = q.bar * 16, where(m)
    left = 1 - float(ease(x, 6.5, 10))
    d = veil(m, at - 14 - 12 * x, -300, 0, 16, 1.2, 1, .1, .16, 1.0)
    show_smoke(pic, d, ray(m, 20, .9, 80), 1.0 * left, (at, breath(m) * left))
    coal(pic, m, at, 0, 17, 1.0 if x < 9.9 else exp(-(x - 9.9) * SIX / .10), None if x < 9.9 else .05)


def drawn(scene):
    """A scene on three planes, and its picture. A grain of half a step lies on everything that shines: what fades would end in rings else."""
    def whole(q, m, out_):
        pic = np.zeros((3, H, W), np.float32)
        scene(q, m, pic)
        for k in range(3):
            out_[..., k] = pic[k] + (pic[k] > .003) * _GRAIN
    return whole


SCENES = {there: drawn(here) for there, here in (
    (R.lit, lit), (R.verse, verse), (R.roll, roll), (R.fake, fake), (R.drop1, drop1), (R.stop, stop), (R.empty, empty), (R.drop2, drop2), (R.alone, alone), (R.thrown, thrown), (R.dregs, dregs), (R.out, out))}

for _kind in ("star", "stars", "flute"):                     # all that takes longer than a frame, now
    _cut(_kind)
_bar("liquor"), _bar("empty"), _ash()
for _k in range(4):
    _broken(_k), _flaw(_k)
_specks(1), _specks(2)
