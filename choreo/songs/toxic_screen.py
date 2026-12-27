"""What the LED screen shows while "Toxic" plays: the glass, from the side. Liquid metal, and what falls into it.

    the blade     the strings: one white line, thin as a razor, from edge to edge, as high as the bow is on the string; what it cuts stays shifted
    the ink       the poison: it comes from the top, hangs in the water in folds, has a bright skin, and only ever grows
    the metal     mercury, black chrome with one sharp light on it: the beads that jump with the strokes, the pearls of the rolls, and her voice
    her voice     a bead for each syllable, as long as it is held and as high as it is sung; held notes run together, where she stops it is eaten away.
                  In the verses a small chain, written from left to right; in the hooks it comes out of the middle and runs to both sides; before the
                  last drop it all runs back into one black drop; at the end it is as wide as the glass, black, and drips upward
    the flower    drop 2: the ink is folded like a sheet of paper, and every chord opens another blossom
    turned        from bar 111 the water shines and the drops in it are black, and they rise

There are no words here, no title and no lyrics: the owner wants none.
Same clock, tables and colours as toxic.py: a chord falls in on the same side here as up there.
"""
from __future__ import annotations

from functools import lru_cache
from math import exp, pi, sin

import numpy as np

from .. import screen as S
from . import toxic as R
from .toxic import BLADE, BLOOD, SIX, STEEL, VENOM, VIOLET, WINE, Chord, along, blade, ease, edge, infected, inhale, since, when

X, Y, W, H = S.X, S.Y, S.W, S.H
TAU = 2 * pi
LIGHT = np.array([-.42, .62, .66], np.float32)             # where the one lamp stands


# ── metal ─────────────────────────────────────────────────────────────────────────────────
@lru_cache(40)
def _room(e, dark):
    """What chrome mirrors, from the floor (0) over the horizon (.5) to the ceiling (1): poison below, clear light above. e: how acid, 0..16; dark: for the bright water at the end."""
    u = e / 16
    skin = R._edge(round(48 * u))
    floor = BLOOD * .75 + VIOLET * .12
    sky = STEEL + (skin - STEEL) * .22 * u
    white = STEEL * .55 + .40
    if dark:
        stops = [(0, VENOM * .5), (.16, VENOM * .12), (.34, 0 * sky), (.60, 0 * sky), (.70, BLOOD * .25), (.84, 0 * sky), (1, VENOM * .9)]
    else:
        stops = [(0, floor), (.10, floor * .55), (.24, floor * .05), (.46, 0 * sky), (.515, sky * .30), (.56, white), (.60, white * .8), (.66, sky * .22), (.80, sky * .05), (.92, sky * .30), (1, skin * .85)]
    x = np.linspace(0, 1, 256)
    return np.stack([np.interp(x, [s[0] for s in stops], [s[1][k] for s in stops]) for k in range(3)], 1).astype(np.float32)


def mirror(h, m, dark=False):
    """A surface of liquid metal, h: how high it stands at each pixel. Its colour is what it mirrors, plus one sharp light."""
    gx, gy = np.zeros_like(h), np.zeros_like(h)
    gx[:, 1:-1] = (h[:, 2:] - h[:, :-2]) * .5
    gy[1:-1] = (h[:-2] - h[2:]) * .5
    n = 1 / np.sqrt(1 + gx * gx + gy * gy)
    ny, nx = -gy * n, -gx * n
    look = .47 + .46 * ny + .13 * nx + .055 * np.sin(X[:, :h.shape[1]] * .055 + Y[:h.shape[0]] * .09 + 1.7 * m.pos) * n        # what it mirrors never lies quite still
    out = _room(round(16 * infected(m)), dark).take((np.clip(look, 0, 1) * 255).astype(np.int32), 0)
    s = np.clip(nx * LIGHT[0] + ny * LIGHT[1] + n * LIGHT[2], 0, 1)
    for _ in range(5):
        s *= s
    return out + s[..., None] * (np.float32(.95) if not dark else rgb_dark)


rgb_dark = np.array([.95, 1, .55], np.float32)


def metal(pic, d, m, gain=1.0, thick=8.0, moat=.92, dark=False, bulge=1.2, body=None):
    """Draws the shape d (distances in pixels, negative inside) as a body of liquid metal, and keeps the picture away from it.
    bulge: how round it is; body: how high it stands at each pixel, where that is known better than from its edge."""
    near = d < 16
    cols, rows = np.nonzero(near.any(0))[0], np.nonzero(near.any(1))[0]
    if not len(cols) or gain < .01:
        return
    at = slice(max(0, rows[0] - 2), rows[-1] + 3), slice(max(0, cols[0] - 2), cols[-1] + 3)
    d, p = d[at], pic[at]
    if moat:
        p *= (1 - moat * gain * S.glow(d, 8))[..., None]
    if body is not None:
        h = body[at]
    else:
        deep = np.clip(-d / thick, 0, 1)
        h = thick * bulge * np.sqrt(np.clip(1 - (1 - deep) ** 2, 0, 1))
    a = S.fill(d, 1.2)[..., None] * gain
    p *= 1 - a
    p += mirror(h, m, dark) * a


def melt(a, b, k=6.0):
    """Two bodies that flow into each other where they come near."""
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def beads(where, k=6.0):
    """Drops at [(x, y, radius)]: distances."""
    out = S.field(99)
    for x, y, r in where:
        if r > .8 and abs(x) < 256 + r and abs(y) < 32 + r:
            i, j = max(0, int(x + 256 - r - 22)), min(W, int(x + 256 + r + 22))
            out[:, i:j] = melt(out[:, i:j], np.sqrt((X[:, i:j] - x) ** 2 + (Y - y) ** 2) - r, k)
    return out


# ── her voice ─────────────────────────────────────────────────────────────────────────────
HERS = ((13.9, 17.4), (20.9, 22.4), (30.6, 34.0), (55.3, 57.4), (70.2, 72.9), (77.8, 80.5), (81.7, 87.9), (91.3, 95.1), (98.9, 101.6),
        (141.8, 143.5), (148.0, 152.1), (156.7, 158.4), (162.7, 168.9), (183.5, 186.1), (190.3, 192.7), (195.6, 199.6))      # seconds: where she has a body of her own


@lru_cache(4)
def _throat(slug, saved):
    """Her melody and her loudness, 50 times a second, without gaps and slips (-1 low .. 1 high; 0..1), and the shape of it 200 times a second: each syllable a drop as long as it is held."""
    from .tune import Tune
    t = Tune(slug, saved)
    if "voice" not in t.curves:
        return (np.zeros(2, np.float32),) * 3
    p, loud = t.curves["voice.pitch"] / 2.0, t.curves["voice"] / 255.0
    at = np.nonzero((p > 55) & (p < 77))[0]
    p = np.interp(np.arange(len(p)), at, p[at]) if len(at) else p * 0 + 66
    w = np.hanning(11)
    p = np.convolve(p, w / w.sum(), "same")
    shape = np.zeros(len(loud) * 4 + 4, np.float32)
    on, long = t.lanes["vocal"][0], t.lengths["vocal"]
    for i, x in enumerate(on):
        end = x + max(.10, float(long[i]))
        if i + 1 < len(on) and on[i + 1] - end < .09:       # the next one follows at once: they touch
            end = on[i + 1] + .012
        k = np.arange(max(0, int(x * 200) - 2), min(len(shape), int(end * 200) + 3))
        if len(k) > 2:
            u = (k - k[0]) / (k[-1] - k[0]) * 2 - 1
            hold = np.interp(k / 4, np.arange(len(loud)), loud)
            shape[k] = np.maximum(shape[k], (.35 + .65 * float(hold.max())) * (.55 + .45 * hold) * (1 - np.abs(u) ** (2 + 4 * min(1, (end - x) / .9))) ** .55)
    return np.clip((p - 66) / 8, -1, 1).astype(np.float32), loud.astype(np.float32), shape


def hit_of(m):
    """The last syllable, as a push."""
    return m.hit("vocal", .07)


def hers(m):
    """The stretch of her song that has a body now, (from, to), or None."""
    return next(((a, b) for a, b in HERS if a <= m.pos < b), None)


def chain(pic, m, y=-3.0, size=1.0, wide=205.0):
    """In the verses: she writes a chain of drops from left to right. Each syllable is one, high or low as she sings it; while she holds it, it is drawn out, and near ones run together. A second later they shrink and sink."""
    on = hers(m)
    if on is None:
        return
    a, b = on
    tune, _, _ = _throat(m.tune.slug, m.tune.saved)
    pace = 2 * wide / (b - a)
    d = S.field(99)
    for i, ago, strong in zip(*m.recent("vocal", 1.5)):
        born = m.pos - ago
        if not a <= born < b:
            continue
        held = float(m.tune.lengths["vocal"][i])
        old = max(0.0, ago - held)
        rad = size * (4.5 + 5.5 * strong) * float(S.snap(ago / .07, 2)) * (1 - float(ease(old, .25, 1.05))) * float(ease(b - m.pos, 0, .18))
        if rad < .8:
            continue
        x0 = -wide + (born - a) * pace
        x1 = x0 + min(ago, held) * pace * .8
        y0, y1 = (y + 15 * float(tune[min(len(tune) - 1, int(t * 50) + 2)]) - 22 * old * old for t in (born, born + min(ago, held)))
        i0, i1 = max(0, int(x0 + 256 - rad - 24)), min(W, int(x1 + 256 + rad + 24))
        if i1 > i0:
            d[:, i0:i1] = melt(d[:, i0:i1], S.line(x0, y0, x1, y1, (X[:, i0:i1], Y)) - rad, 8)
    metal(pic, d, m)


def stream(pic, m, thick=12.0, y=0.0, pace=300.0, swing=9.0, inward=False, dark=False, drip=0.0):
    """In the hooks: her voice comes out of the middle and runs to both sides, as thick as it is loud, a bead for each syllable, one long body where she holds. inward: from both ends back into the middle.
    y may be a number for each column: what it swims on."""
    on = hers(m)
    if on is None:
        return
    a, b = on
    tune, _, shape = _throat(m.tune.slug, m.tune.saved)
    late = (256 - np.abs(X[0]) if inward else np.abs(X[0])) / pace
    t = m.pos - late
    at = np.clip(t * 50, 0, len(tune) - 1.01)
    v = np.interp(np.clip(t * 200, 0, len(shape) - 1), np.arange(len(shape)), shape) * ease(t, a - .02, a)
    h = thick * v * (1 - .40 * np.clip(late, 0, 1)) * float(ease(b - m.pos, 0, .22))
    mid = y + swing * np.interp(at, np.arange(len(tune)), tune)
    lean = np.sqrt(1 + np.minimum(np.gradient(h) ** 2 + np.gradient(mid) ** 2, 6))
    d = ((np.abs(Y - mid[None]) - h[None]) / lean[None]).astype(np.float32) + 14 * np.clip(1.5 - h[None], 0, 1.5)
    d = np.maximum(d, (np.clip(late[None] * 1.3 - .55, 0, 1) - S.noise(X / 15, Y / 11, 0, 22)) * 9)             # the farther, the more is eaten away
    if drip:                                                 # what is thickest runs up out of the glass
        tops = [i for i in range(24, W - 24, 6) if h[i] > .55 * thick and h[i] >= h[i - 18:i + 19].max() - .01]
        runs = S.field(99)
        for i in tops[:14]:
            x, long = float(X[0, i]), drip * (.35 + .65 * float(S.dice(i, 1)[0])) * min(1.0, float(h[i]) / thick)
            j = slice(max(0, i - 24), i + 25)
            top = float(mid[i] + h[i])
            runs[:, j] = np.minimum(runs[:, j], np.minimum(S.line(x, top - 6, x, top + long, (X[:, j], Y)) - 1.7, S.disc(x, top + long, 3.6, (X[:, j], Y))))
        metal(pic, runs, m, thick=4, dark=dark, moat=.5)
        if dark:
            pic += S.tint(S.stroke(runs, 1.4) * .8, VENOM)
    w = np.hanning(33)
    wide = np.convolve(np.pad(h, 16, mode="edge"), w / w.sum(), "valid")
    pic *= (1 - .9 * np.exp(np.minimum(0, wide[None] - np.abs(Y - mid[None])) / 7) * np.clip(wide / (.5 * thick + .1), 0, 1)[None])[..., None]      # dark water round her
    metal(pic, d, m, moat=0, dark=dark, body=.85 * np.sqrt(np.clip(h[None] ** 2 - (Y - mid[None]) ** 2, 0, None)).astype(np.float32))
    if dark:
        pic += S.tint(S.stroke(d, 1.6) * .9, VENOM)


# ── ink, and the blade ────────────────────────────────────────────────────────────────────
def _bent(x, y, z, seed):
    """S.noise for coordinates that are bent, on a grid of any size."""
    k = int(np.floor(z))
    f = z - k
    f = f * f * (3 - 2 * f)
    lattice = S.dice(77 + seed, 16, 64, 64)
    grid = (lattice[k % 16] * (1 - f) + lattice[(k + 1) % 16] * f).ravel()
    i, j = np.floor(x), np.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    i, j = i.astype(np.int32) & 63, j.astype(np.int32) & 63
    i1, j0, j1 = (i + 1) & 63, j * 64, ((j + 1) & 63) * 64
    top = grid.take(j0 + i) * (1 - u) + grid.take(j0 + i1) * u
    return top * (1 - v) + (grid.take(j1 + i) * (1 - u) + grid.take(j1 + i1) * u) * v


def _double(a, axis):
    """Twice as many pixels along an axis, the new ones between the old ones."""
    a = np.moveaxis(a, axis, 0)
    out = np.empty((2 * len(a),) + a.shape[1:], np.float32)
    out[::2] = a
    out[1:-1:2] = (a[:-1] + a[1:]) * .5
    out[-1] = a[-1] * 1.5 - a[-2] * .5
    return np.moveaxis(out, 0, axis)


def folds(m, x, y, z=.22, seed=2, bend=1.5, fall_=.30):
    """Ink in water: slow folds that sink, noise bent by noise. 0..1, about a half. x is one row, y one column; it is drawn at half size, that is fine enough and four times as fast."""
    t = z * m.pos
    x, y = np.asarray(x, np.float32)[:, ::2] + .02 * m.pos, np.asarray(y, np.float32)[::2] + fall_ * m.pos
    a, b = S.noise(x + 5.2, y + 1.3, t, seed + 5) - .5, S.noise(x + 1.7, y + 9.2, t + 4, seed + 6) - .5
    out = _bent(x + 2 * bend * a, y + 2 * bend * b, .6 * t, seed) * .72 + _bent(x * 2.1 + bend * a, y * 2.1 + .5 * bend * b, t, seed + 1) * .28
    return _double(_double(out, 0), 1)


@lru_cache(256)
def _dye(e, n, hot):
    """The same poison as on the ceiling (toxic.py, _film), with a lamp behind it: black marble. The skin is a line, blood glows behind it and is swallowed by the dark; deeper in there are more such lines, fainter."""
    skin, note, h = R._edge(e), n / 8, hot / 8
    body = BLOOD * (.90 + .10 * note)
    glow = body + (np.float32([1, .20, 0]) - body) * h
    deep = VIOLET * (.50 - .42 * note)
    stops = [(0, glow), (.09, glow * .9), (.17, body * .62 + glow * .1), (.29, WINE * .6), (.37, deep * .8), (.45, deep * .25), (.50, glow * .8), (.57, body * .8), (.68, WINE * .7),
             (.80, deep * .2), (.88, deep * .7), (.94, deep * .2), (.98, body * .7), (1.1, WINE * .7), (1.25, deep), (1.6, 0 * skin)]
    x = np.linspace(0, 1.6, 640)
    t = np.stack([np.interp(x, [q[0] for q in stops], [q[1][k] for q in stops]) for k in range(3)], 1).astype(np.float32)
    return np.clip(t, 0, 1)


def ink(pic, v, m, light, note=.5, hot=0.0, shine=.5):
    """Colours v, how deep each pixel lies in the ink (0 its skin). The lamp from the upper left lies on its folds, what is turned away is dark."""
    gx, gy = np.zeros_like(v), np.zeros_like(v)
    gx[:, 1:-1] = (v[:, 2:] - v[:, :-2]) * .5
    gy[1:-1] = (v[:-2] - v[2:]) * .5
    g = gx * 12 - gy * 10
    c = _dye(round(48 * float(ease(infected(m), .05, .95))), round(8 * min(1, max(0, note))), round(8 * min(1, max(0, hot)))).take((np.clip(v, 0, 1.6) * (639 / 1.6)).astype(np.int32), 0)
    per = 1 / np.sqrt(gx * gx + gy * gy + 3e-5)              # pixels until v has changed by 1: so the lines are equally thin everywhere
    line = np.clip(1.7 - np.abs(v - .035) * per, 0, 1) + .5 * np.clip(1.35 - np.abs(v - .49) * per, 0, 1) + .25 * np.clip(1.2 - np.abs(v - .96) * per, 0, 1)
    line = np.minimum(line, 1) * (v > -.08)
    much = np.clip(.92 + .9 * g, .35, 1.6) * (v > 0) * (1 - line) * light
    fold = np.clip(g - .30, 0, .5) ** 1.5 * (2.0 * shine * light) * (v > .08)
    skin = edge(m)
    lamp = skin * .5 + STEEL * .6
    for k in range(3):
        pic[..., k] += c[..., k] * much + line * (skin[k] * light) + fold * lamp[k]


def water(pic, m, light=.45, y=27.0, track=R.SNARE, much=5.0):
    """The surface: a thin line of steel, that the snare shakes."""
    i, ago = since(track[0], m.pos)
    k = exp(-ago / .13) if i >= 0 else 0
    at = slice(max(0, int(32 - y - 8)), int(32 - y + 9))        # only the rows it can be on
    line = y + .7 * np.sin(X * .021 + 1.1 * m.pos) + much * k * np.sin(X * .16 - 60 * ago) * np.exp(-np.abs(X) / 190)
    pic[at] += (np.clip(1.3 + .5 * k - np.abs(Y[at] - line), 0, 1) * light * (.55 + .8 * k) * (.35 + .65 * S.noise(X / 40 + .4 * m.pos, 0 * Y[:1], 0, 5)))[..., None] * STEEL * 1.3


def lines_of(b, many):
    """[(height in the middle, slope)] of the blade's octaves."""
    p, speed = b[0], float(np.clip(b[1], -.5, .5))
    if many == 4:
        return [(-34 + 21 * k + 15 * (p - .4), .070 + .10 * speed) for k in range(4)]
    if many == 2:
        return [(s * (5 + 22 * p), -s * .012 * (1 - p)) for s in (-1, 1)]
    return [((p - .5) * 46, .035 + .16 * speed)]


def razor(pic, m, light=1.0, colour=BLADE):
    """The strings. The line is there from edge to edge at once; along it runs one glint; where it has just been it still gleams."""
    now = blade(m.pos)
    if now is None:
        return
    p, speed, many, ago, left = now
    k = light * float(ease(ago, -.02, .015) * ease(left, 0, .05))
    out, ghost = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
    for g in range({1: 4, 2: 2, 4: 3}[many], 0, -1):
        b = blade(m.pos - .025 * g)
        if b and b[2] == many and abs(b[0] - p) > .004:
            for y, s in lines_of(b, many):
                ghost = np.maximum(ghost, np.clip(1.2 - np.abs(Y - y - s * X), 0, 1) * .62 ** g)
    glint = np.exp(-((X - (-330 + 660 * ((ago / R.T.bar_s) * 1.25))) / 70) ** 2)
    for y, s in lines_of(now, many):
        e = np.abs(Y - y - s * X)
        out = np.maximum(out, np.clip(1.75 - e, 0, 1) * (.72 + .28 * glint) + np.clip(1 - e / 6, 0, 1) ** 2 * glint * .5)
    pic *= 1 - np.clip(out * k, 0, 1)[..., None]
    pic += ghost[..., None] * STEEL * k + (np.clip(out, 0, 1) * k)[..., None] * colour


def sever(pic, m, much):
    """What the blade has cut: above the line everything has slid one way, below it the other."""
    now = blade(m.pos)
    if now is None or now[2] != 1 or much < 1:
        return
    (y, s), = lines_of(now, 1)
    n = int(much)
    up = np.zeros_like(pic)
    up[:, n:] = pic[:, :-n]
    down = np.zeros_like(pic)
    down[:, :-n] = pic[:, n:]
    pic[:] = np.where((Y > y + s * X)[..., None], up, down)


def bleeding(pic, m, colour=BLOOD, down=True, tall=1.0):
    """The cuts bleed: from each line thin runs, long and short."""
    for a, b, curve, many in R.STRINGS:
        x = (m.pos - a) / SIX
        if curve is R.HALF or not 4.4 < x < 22:
            continue
        s0 = lines_of((along(curve, min(x, 15.9)), 0), many)
        go, stay = 1 - exp(-(x - 4.4) / 5), 1 - float(ease(x, 15, 21))
        out = np.zeros((H, W), np.float32)
        for k, (y, s) in enumerate(s0):
            r = S.dice(int(a) + k, 3, 13)
            for i in range(13):
                cx = r[0, i] * 500 - 250
                long = (5 + 34 * r[1, i] ** 2) * go * tall
                i0, i1 = max(0, int(cx + 250)), min(W, int(cx + 263))
                top, dirn = y + s * cx, -1 if down else 1
                u = (Y - top) * dirn
                w = .7 + (1.2 + 1.4 * r[2, i]) * np.exp(-((u - long + 3) / 3.2) ** 2)            # a thread with a bead at its end
                out[:, i0:i1] = np.maximum(out[:, i0:i1], np.clip(w + .5 - np.abs(X[:, i0:i1] - cx), 0, 1) * np.clip(long - u, 0, 1) * np.clip(u + .5, 0, 1))
        pic += (out * stay)[..., None] * colour


def burst(m, x, age, size=330.0, seed=2, fold=False, petals=0, tau=.24, start=58.0):
    """A chord falls in at x and the ink opens: how deep each pixel lies in it. fold: like a sheet of paper, both halves alike; petals: how many lobes the blossom has."""
    big = start + size * (1 - exp(-max(0, age) / tau)) + 26 * age
    px = np.abs(X) + (4 - .4 * abs(x)) if fold else X - x
    n = folds(m, px / 82 + seed * 1.7, Y / 27 + seed * .9, .30, 2 + seed % 5, 1.8, .10)
    r = np.sqrt((px / big) ** 2 + (Y / (20 + .16 * big)) ** 2)
    v = (n - .5) * 1.9 + .82 * (1 - r ** 1.4)
    if petals:
        turn = np.arctan2(Y * 2.6, px)
        v = v + .30 * np.cos(petals * turn + .5 * age) * np.clip(r * 2, 0, 1) - .16 * np.exp(-(px / 26) ** 2 - (Y / 12) ** 2)
    return v - 3 * np.clip(r - 1.05, 0, 1)


# ── the scenes ────────────────────────────────────────────────────────────────────────────
def shiver(pic, m, light=1.0):
    """The trembling bow: hairlines, close together, never at the same place twice."""
    k = R.bow(m.pos)
    if k < .02:
        return
    r = S.dice(900 + int(m.pos * 16), 7)
    out = np.zeros((H, W), np.float32)
    for i in range(7):
        y = (i - 3) * (3 + 5 * k) + 7 * (r[i] - .5)
        out = np.maximum(out, np.clip(1.15 - np.abs(Y - y - (.035 + .03 * (r[(i + 3) % 7] - .5)) * X), 0, 1) * (.25 + .75 * r[(i + 2) % 7]) * (.35 + .65 * S.noise(X / 60 + i * 5 + 3 * m.pos, 0 * Y[:1], 0, 6)))
    pic += (out * k * light)[..., None] * BLADE


def heavy(m, dx=0.0, dy=0.0):
    """The body of mercury that hangs in the strings, bars 5 to 8: drops gather on them, slide along with the bow, run together into one long heavy thing, and it trembles as the bow trembles."""
    x = (m.bar - 5) * 16
    few, one = float(ease(x, 7, 30)), float(ease(x, 17, 37))
    y, lean = 0.0, .035
    now = blade(m.pos) if m.bar < 7 else None
    if now:                                                  # they cling to the blade, the more the lighter they are
        (y, lean), = lines_of(now, 1)
        y *= 1 - .55 * one
    elif 7 <= m.bar < 7.4:
        y = -23 * .5 * (1 - float(ease(m.bar, 7, 7.4)))
    k = R.bow(m.pos)
    px, py = X - dx, Y - dy
    mid = y + lean * px + 2.6 * k * np.sin(px * .052) * sin(TAU * 15 * m.pos) + 1.2 * np.sin(px * .023 + 1.9 * m.pos) - 3.5 * one * (1 - (px / 256) ** 2)
    long = 40 + 196 * one
    h = 17.5 * one * np.sqrt(np.clip(1 - (px / long) ** 2, 0, 1)) * (1 + .13 * np.sin(px * .041 + 1.1 * m.pos) + .10 * k * np.sin(px * .11 + 40 * m.pos))
    d = (np.abs(py - mid) - h + 8 * (h < .6)).astype(np.float32)
    if one < .97:
        r = S.dice(515, 3, 16)
        for i in range(16):
            size = (2.2 + 7 * r[1, i]) * float(ease(few, .55 * r[2, i], .45 + .55 * r[2, i])) * (1 - .3 * one)
            bx = (-232 + 31 * i + 14 * (r[0, i] - .5)) * (1 - .35 * one)
            if size > .8:
                j = slice(max(0, int(bx + dx + 256 - 34)), min(W, int(bx + dx + 256 + 34)))
                by = y + lean * bx - .6 * size + dy
                d[:, j] = melt(d[:, j], np.sqrt((X[:, j] - bx - dx) ** 2 + (Y - by) ** 2) - size, 9)
    return d


def sliced(pic, m):
    """Bar 8: the slide goes through it. The two halves part along the cut, the cut is red, and what was one body falls as drops into the silence."""
    x = (m.bar - 8) * 16
    if x < 4.1:                                              # the blade comes down from above
        return metal(pic, heavy(m), m, thick=17, moat=0, bulge=.72)
    go = 1 - exp(-(x - 4.1) / 3.4)
    y0, lean = 1.0, -.045
    side = Y - y0 - lean * X
    part = 5.5 * go                                          # half the gap
    gone = float(ease(x, 8.5, 14.5))
    grain = S.noise(X / 17, Y / 12, 0, 22)
    both = S.field(99)
    for s in (1, -1):
        d = heavy(m, 58 * s * go, 6.5 * s * go - 26 * max(0, x - 8) ** 2 / 60)
        both = np.minimum(both, np.maximum(d, part - side * s))
    if gone > 0:
        both = np.maximum(both, (gone * 1.5 - .1 - grain) * 15)
    r = S.dice(616, 4, 15)                                   # drops, that fall out of it one after another
    fall = []
    for i in range(15):
        t = (x - 6.5 - 5.5 * r[0, i]) * SIX
        if t > 0:
            fall.append((r[1, i] * 430 - 215 + 40 * go * (1 if i % 2 else -1), 2 - 3 * r[2, i] - 210 * t * t - 14 * t, 3 + 4.5 * r[3, i]))
    red = float(ease(x, 4.1, 4.8) * (1 - ease(x, 12, 14.5)))
    metal(pic, melt(both, beads(fall), 7) if fall else both, m, thick=17, moat=0, bulge=.72)
    if red > 0:                                              # the first red in the song: both faces of the cut
        wound = np.clip(2.6 - np.abs(np.abs(side) - part), 0, 1) * (both < 2.5) * red
        pic *= (1 - wound)[..., None]
        pic += wound[..., None] * BLOOD
        q = S.dice(717, 2, 17)
        for i in range(17):                                  # and it runs
            cx = -200 + 25 * i + 14 * (q[0, i] - .5) + 58 * go
            top, long = y0 + lean * cx + part, (4 + 26 * q[1, i] ** 1.5) * float(ease(x, 4.6, 11))
            j = slice(max(0, int(cx + 249)), min(W, int(cx + 263)))
            w = .8 + (1.2 + 1.2 * q[1, i]) * np.exp(-((top - Y - long + 3) / 3.2) ** 2)
            pic[:, j] += (np.clip(w + .5 - np.abs(X[:, j] - cx), 0, 1) * np.clip(long - top + Y, 0, 1) * (Y < top) * red)[..., None] * BLOOD


def intro(q, m, pic):
    """1-8. The blade in the dark. The bow trembles, and slides. Mercury gathers on the strings and becomes one heavy body; then the blade goes through it."""
    if m.bar >= 8:
        sliced(pic, m)
    elif m.bar > 5.4:
        metal(pic, heavy(m), m, thick=17, moat=0, bulge=.72)
    if m.bar >= 5:
        water(pic, m, .30 * float(ease(m.bar, 5, 6)), -29, R.SNARE, 2.5)
    shiver(pic, m, 1.0 if m.bar < 5 else .55)
    razor(pic, m)


def falls(pic, u, m, colour, size=5.0, y0=36.0, y1=-2.0):
    """A drop on its way down, u 0..1."""
    y = y0 + (y1 - y0) * u * u
    tail = 5 + 16 * u
    d = np.minimum(S.disc(0, y, size), np.maximum(np.abs(X) - size * np.clip(1 - (Y - y) / tail, 0, 1) ** 1.3, np.maximum(y - Y, Y - y - tail)))
    pic += S.tint(S.fill(d), colour) + S.tint(S.fill(S.disc(-1.6, y + 1.6, 1.0)), BLADE)


def fallen(q, m, pic):
    """9. In the silence one drop falls. It opens where the voice begins."""
    x = R.six(m)
    if x < 4:
        return falls(pic, x / 4, m, R._edge(48))
    ago = (x - 4) * SIX
    v = burst(m, 0, ago, 96, 2, tau=.8, start=8)
    ink(pic, v, m, .85, .6)
    water(pic, m, .4)
    chain(pic, m)


def spread(m):
    """How wide the ink is in the verses, in pixels: with each bar a little more."""
    return along([(10, 95), (24, 235), (35, 300), (53, 330), (56, 330), (70, 470), (81, 560)], m.bar)


def verse(q, m, pic):
    """The ink hangs in the glass under the surface, and with every note of the bass it glows and pushes on. The strokes are beads of metal that jump; where the voice has the word it is a chain of the same metal."""
    b = m.level("bassline")
    note = float(np.clip((m.pitch(0, "bassline.pitch") - 24) / 22, 0, 1))
    kick, ago = since(R.KICK[0], m.pos)
    k = exp(-ago / .15)
    wide = spread(m) * (.90 + .16 * b + .05 * k)
    n = folds(m, X / 80, Y / 26)
    r = np.sqrt((X / wide) ** 2 + ((Y - 22 - 5 * k) / (30 + 14 * b + .05 * wide)) ** 2)
    v = (n - .5) * 1.9 + .85 * (1 - r ** 1.5)
    busy = hers(m) is not None
    ink(pic, v, m, (.26 + .74 * b ** 1.2) * (.62 if busy else 1), note)
    i, stroke = since(R.STROKE[0], m.pos)
    lift = [(x, (m.pos - x) / (8 * SIX)) for x in R.RISES if 0 <= m.pos - x < 8 * SIX]
    if lift:                                                 # the rise: the bead climbs out of the glass
        u = lift[0][1]
        metal(pic, beads([(110 * sin(2.4 * u), -36 + 78 * u ** 1.5, 5 + 5 * u), (110 * sin(2.4 * u - .3), -46 + 74 * u ** 1.5, 3 + 2 * u)]), m, moat=.6)
    elif i >= 0 and stroke < .42:
        x, row = R.BEAD[i % 12]
        size = (5 + 8 * R.STROKE[1][i]) * exp(-stroke / .20) * (.6 if busy else 1)
        metal(pic, beads([(x * 235, -14 + 5 * (row % 4) - 30 * stroke, size), (x * 235 + 17, -12 + 5 * (row % 4) + 26 * stroke, size * .5)]), m, moat=.6)
    water(pic, m, .5)
    chain(pic, m)
    if blade(m.pos):
        x = R.six(m)
        razor(pic, m)
        sever(pic, m, 2 + 10 * float(ease(x, 3, 12)))
    bleeding(pic, m)


def held(q, m, pic):
    """25, 71. The drop hangs from the upper edge, grows, and nothing else moves. Then the bass slides up and it lets go; the second time it falls the other way."""
    x, again = q.bar * 16, m.bar > 50
    colour = R._edge(48) if again else BLOOD
    if x < 28:
        u = x / 28
        long, size = 5 + 17 * u ** 1.4, 4 + 6.5 * u
        y = 32 - long
        neck = size * (.55 + .9 * np.clip((Y - y) / (long + 6), 0, 1) ** 2)
        d = np.minimum(S.disc(0, y, size), np.maximum(np.abs(X) - neck, np.maximum(y - Y, Y - 40)))
        deep = np.clip(-d / size, 0, 1)
        pic += (S.fill(d) * (.20 + .8 * (1 - deep) ** 2))[..., None] * colour
        pic += S.tint(S.fill(S.disc(-size * .38, y + size * .30, 1.2 + .8 * u)), BLADE)
        return
    k = (x - 28) / 4
    if x < 30:
        return falls(pic, (x - 28) / 2, m, colour, 9, 14, -30)
    v = burst(m, 0, (x - 30) * SIX, 420 if again else 200, 3, tau=.25)
    ink(pic, v, m, .9 * k, .4 + .5 * k)


def pearls(q, m, pic):
    """27-34, 73-80. A string of sixteen pearls, one for each stroke the drum could play. The struck one jumps. With every bar more of them are poisoned. She sings, and the string swings with her melody, from the middle outward."""
    b = m.level("bassline")
    late = m.bar > 60
    _, kick = since(R.KICK[0], m.pos)
    r0, y0 = 11.5, -1.0
    tune, loud, _ = _throat(m.tune.slug, m.tune.saved)
    at = np.clip((m.pos - np.abs(X) / 520) * 50, 0, len(loud) - 1.01)
    swing = 8 * np.interp(at, np.arange(len(tune)), tune) * np.interp(at - 3, np.arange(len(loud)), np.convolve(loud, np.ones(9) / 9, "same"))
    cell = np.clip(((X + 256) // 32).astype(np.int32), 0, 15)
    hop, hot, bad = np.zeros(16, np.float32), np.zeros(16, np.float32), np.zeros(16, np.float32)
    i, _ = since(R.ROLL[0], m.pos)
    for j in range(max(0, i - 8), i + 1):
        ago, big = m.pos - R.ROLL[0][j], R.ROLL[1][j]
        s = round((R.ROLL[0][j] - when(1)) / SIX) % 16
        u = min(1.0, ago / (.13 + .09 * big))
        hop[s] = max(hop[s], 4 * u * (1 - u) * (7 + 10 * big))
        hot[s] = max(hot[s], exp(-ago / .14) * (.5 + .5 * big))
    turn = q.u + .35 * late
    for s in range(16):
        bad[s] = float(ease(turn * .95 - S.dice(400 + s, 1)[0], -.04, .04))
    sag = -4.5 * (1 - (X / 256) ** 2) * (1 + .8 * exp(-kick / .14) * np.cos(kick * 22)) + swing
    mid = y0 + sag + hop[cell]
    at = slice(max(0, int(32 - float(mid.max()) - r0 - 2)), min(H, int(32 - float((y0 + sag).min()) + r0 + 3)))        # the rows with pearls in them
    y, p = Y[at], pic[at]
    u, v = (X + 256) % 32 - 16, y - mid
    d2 = u * u + v * v
    h = np.sqrt(np.clip(r0 * r0 - d2, 0, None))
    a = np.clip(r0 + .5 - np.sqrt(d2), 0, 1)
    skin = np.clip(1.15 - np.abs(h / r0 - .45) * 4, 0, 1) ** 2                 # a ring inside the pearl
    body = mirror(h * .95, m)
    sick = R.film(.04 + .75 * (h / r0) ** 1.4, m, .6)
    body += (sick * (.55 + .3 * b) - body * .45) * bad[cell][..., None]
    p += (np.clip(1.0 - np.abs(y - y0 - sag), 0, 1) * .30 * (1 - a))[..., None] * STEEL
    p += body * (a * (.30 + .85 * hot[cell]))[..., None] + (a * skin * hot[cell] * .35)[..., None] * edge(m)
    low_ = slice(40, H)                                                    # the glass fills from below
    level = -33 + 9 * b + 7 * q.u
    line = level + 1.5 * np.sin(X * .035 + 3 * m.pos) + 2 * exp(-kick / .12) * np.sin(X * .09 - 30 * kick)
    v = np.where(Y[low_] < line, (line - Y[low_]) / 14, 0)
    cover = np.zeros((H, W), np.float32)
    cover[at] = a
    pic[low_] += R.film(np.where(v > 0, .02 + v, 0), m, .4) * ((.35 + .65 * b) * (1 - .7 * cover[low_]))[..., None]


def octaves(q, m, pic):
    """36, 82. Four octaves of the slide, four blades from edge to edge. The cuts bleed; the second time what runs out of them is acid, and it runs up."""
    late = m.bar > 60
    bleeding(pic, m, edge(m) if late else BLOOD, not late, 1.2)
    razor(pic, m)


def riser(q, m, pic):
    """37-38, 83-84. Everything rises: the ink stands higher and higher in the glass, out of it come beads, more and faster, and in the last beat it is pulled together into one drop. Then a blink of black."""
    u, late = q.u, m.bar > 60
    x = q.beat
    if x > 7.93:
        return
    grip = float(ease(x, 7.0, 7.85))
    thin = 1 - .93 * grip
    px = X / thin
    level = -34 + 58 * u ** 1.5
    n = folds(m, px / 60, Y / 20, .3, 4, 1.6, -.5 - u)
    v = (n - .5) * 1.5 + (level - Y) / 30
    ink(pic, v - 2.5 * np.clip(np.abs(px) / 256 - (1.1 - .45 * grip), 0, 2), m, .45 + .5 * u, .4 + .5 * u, .25 * u)
    r = S.dice(77 + late, 4, 40)
    k = 5 + int(17 * u)
    t = q.beat * R.T.beat_s
    up = (r[0, :k] * 90 + t * (28 + 60 * r[2, :k]) * (.6 + 1.9 * u)) % 90 - 44
    where = [((r[1, i] * 500 - 250) * thin, float(up[i]), 2.5 + 5.5 * r[3, i]) for i in range(k)]
    metal(pic, beads(where, 9), m, moat=.4)


def splash_lines(pic, m, x, age, light=.6):
    """Clear water round the splash: thin rings of steel, faster than the ink."""
    r = np.sqrt((X - x) ** 2 + (Y * 2.3) ** 2)
    out = np.zeros((H, W), np.float32)
    for k in range(3):
        out = np.maximum(out, np.clip(1.5 - np.abs(r - (560 * (1 - exp(-(age + .02) / .32)) - 34 * k)) * .55, 0, 1) * .8 ** k)
    pic += (out * exp(-age / .28) * light)[..., None] * (STEEL * .8 + edge(m) * .4)


def shake(pic, m, much=1.0):
    """The snare of the drops: for a blink the picture is sheared, half up and half down."""
    i, ago = since(R.SNARE[0], m.pos)
    if i >= 0 and ago < .09 and R.SNARE[1][i] > .9:
        n = int(12 * much * exp(-ago / .04))
        if n:
            pic[:32, n:] = pic[:32, :-n].copy()
            pic[32:, :-n] = pic[32:, n:].copy()


def drop1(q, m, pic):
    """39-52. Every chord falls in where it falls in up there, and the ink opens in slow motion, in black water with rings of steel. Cut: gone. In 43 one opens over the whole width, and in 44 it sinks to the ground."""
    ch = Chord(m)
    if ch.on:
        sink = float(ease(m.bar, 44.15, 45)) if 44 <= m.bar < 45 else 0.0
        v = burst(m, ch.at[0] * 190, ch.age, 330 if ch.long > .5 else 200, ch.n)
        if sink:
            v = v - 1.5 * sink + (-Y / 32) * 1.2 * sink
        splash_lines(pic, m, ch.at[0] * 190, ch.age)
        ink(pic, v, m, ch.level * (.72 if hers(m) else 1.0), ch.note, .15 * (m.bar >= 47))
        if m.bar >= 51.5:                                    # the chord comes apart into quick notes: drops that fly off to both sides
            s = int(m.beat * 4)
            out = []
            for j in range(4):
                ago = (m.beat * 4 - s + j) * SIX
                x, y = 30 + ((s - j) * 5 % 16) * 13, ((s - j) * 3 % 8) * 6 - 21
                out += [(side * (x + 150 * ago), y, 7 * exp(-ago / .16)) for side in (-1, 1)]
            metal(pic, beads(out), m, moat=.5)
    elif ch.n >= 0 and -ch.left < .3:                        # what falls out of the cut
        ago = -ch.left
        metal(pic, beads([(ch.at[0] * 190 + dx, 6 - 260 * ago * ago - dy, 5) for dx, dy in ((-26, 4), (3, 0), (31, 9))]), m, 1 - ago / .3)
    shake(pic, m)
    stream(pic, m, 10.5)


def zaps(q, m, pic):
    """54. Four zaps from the bottom to the top, each narrower, and a crash in which the picture falls to pieces."""
    v = burst(m, 0, 1.2 - .5 * q.u, 330, 5) - .7 * q.u
    ink(pic, v, m, .10 + .22 * m.level("bassline"), .8)
    for i, (a, b) in enumerate(R.ZAPS):
        u = (m.pos - a) / (b - a)
        if 0 <= u < 1.15:                                    # a needle: it comes from one corner and is gone through the other edge
            side, gone = (1, -1, 1, -1)[i], 1 - float(ease(u, .95, 1.15))
            tip = side * (-250 + 420 * u ** .8)
            t = (X - tip) * side                              # behind the tip it is negative
            y = -26 + 52 * u + t * .16
            d = np.abs(Y - y) - np.clip(-t / 26, 0, 1) * (4.5 - 2.5 * u) * np.exp(np.minimum(t, 0) / 260)
            pic *= (1 - .9 * S.glow(d, 5) * (t < 8) * gone)[..., None]
            pic += (S.fill(d) * (t < 1) * gone)[..., None] * edge(m) + (S.fill(d + 1.8) * (t < -14) * gone * .8)[..., None] * (1 - edge(m)) * .8
    x = R.six(m)
    if x > 11:
        k = float(ease(x, 11, 15.5))
        r = S.dice(int(m.pos * 15), 3, 60)
        pic += S.tint(S.dots(r[0] * 512 - 256, r[1] * 64 - 32, r[2] * k, 1 + 1.4 * k), STEEL)


def again(q, m, pic):
    """55. The boom opens the ink nearly as wide as the glass, and from here on it stays so."""
    ago = m.pos - when(55)
    v = burst(m, 0, ago, 320, 2, tau=.16)
    ink(pic, v, m, .22 + .78 * exp(-ago / .45), .1)
    splash_lines(pic, m, 0, ago)
    water(pic, m, .5 * float(ease(q.u, .2, .6)))
    chain(pic, m, size=1.1)


def four(q, m, pic):
    """62. Four blows: the glass is filled in four pieces, left, right, and between them, and each stays."""
    x = R.six(m)
    v = S.field(-1)
    for n in range(int(x // 4) + 1):
        ago = (x - 4 * n) * SIX
        v = np.maximum(v, burst(m, (-168, 168, -56, 56)[n], ago, 92, n + 3, tau=.07, start=24))
    ago = (x % 4) * SIX
    ink(pic, v, m, .30 + .75 * exp(-ago / .15), .1 + .2 * (x // 4))
    water(pic, m, .4, track=R.KICK, much=4)


PETALS = (5, 7, 3, 6, 9, 4)


def blossom(pic, m, ch, light, hot, beat=0.0):
    """Drop 2: the ink on a folded sheet. Each chord opens another blossom, both halves alike."""
    v = burst(m, 60 * ch.at[0], ch.age, 215 if ch.long > .5 else 180, ch.n, True, PETALS[ch.n % 6], tau=.18)
    if beat:
        v = v + beat * np.sin(np.abs(X) * .045 + Y * .07)
    ink(pic, v, m, light, ch.note, hot, .7)


def drop2(q, m, pic):
    """85-96. A flower for every chord, poisonous and symmetrical. Where the bass beats in triplets the petals beat with it."""
    ch = Chord(m)
    if ch.on:
        i, ago = since(R.WOBBLE, m.pos)
        wob = 89.2 < m.bar < 90.5 and ago < .2
        beat = (.55 if i % 2 else -.55) * exp(-ago / .12) if wob else 0.0
        blossom(pic, m, ch, ch.level * (.72 if hers(m) else 1.0) * (.55 + .45 * exp(-ago / .09) if wob else 1), .30 + .2 * (m.bar >= 91), beat)
    if 87.2 <= m.bar < 87.55:
        for s, x in ((4.2, -120), (6.0, 120)):
            a = m.pos - when(87, s)
            if 0 <= a < .3:
                metal(pic, beads([(x, 0, 15 * exp(-a / .14))]), m)
                pic += (np.clip(1.6 - np.abs(np.sqrt((X - x) ** 2 + Y ** 2) - 12 - 190 * a), 0, 1) * exp(-a / .09))[..., None] * edge(m)
    shake(pic, m, 1.3)
    stream(pic, m, 12)


def hang(q, m, pic):
    """97-102. One horizon: the surface seen from below. It stands as high as the bass is, sinks, climbs, falls for a bar and a half, and over it the light gathers. It is the only place where nothing is cut."""
    b = m.level("bassline")
    h = along(R.HANG, m.bar) if m.bar < 102 else [v for s, v in R.TUNE if s <= R.six(m) + .01][-1]
    grow = float(ease(m.bar, 98.5, 102.4))
    y = -26 + 38 * h
    n = folds(m, X / 95, Y / 30, .2, 7, 1.5, -.12)
    v = (y - Y) / 40 + (n - .5) * .95 + .04 * np.sin(X * .03 - 1.4 * m.pos)
    ink(pic, v, m, .30 + .6 * b, h * .7, .2 + .4 * grow, .8)
    w = S.noise(X / (74 - 26 * grow) + .3 * m.pos + n * .8, Y / 24 - .6 * m.pos, .5 * m.pos, 8)
    web = (np.clip(1.25 - np.abs(w - .5) * 24, 0, 1) + .8 * np.clip(1.1 - np.abs(w - .5 - .16 * grow) * 26, 0, 1)) * (v < .02)
    pic += (web * (.08 + .75 * grow))[..., None] * edge(m)
    stream(pic, m, 13, y + 4 + 2 * np.sin(X[0] * .03 - 1.4 * m.pos), 170, 5)                   # she lies on the surface, slow


def drop3(q, m, pic):
    """103-110. A blossom on every beat, and the acid is deep in it. At 107 it is pulled down from above; in 110 the bass is gone, only the skins are left, and the boom draws everything to the middle."""
    ch = Chord(m)
    bare = float(ease(m.bar, 110.42, 110.48))
    if ch.on:
        v = burst(m, 60 * ch.at[0], ch.age, 215 if ch.n % 2 == 0 else 290, ch.n, ch.n % 2 == 0, PETALS[ch.n % 6] if ch.n % 2 == 0 else 0, tau=.16)
        if 107 <= m.bar < 107.5:
            v = v - 1.4 * (1 - S.snap((m.bar - 107) * 4, 2.5)) * (32 - Y) / 40
        if bare:
            v = np.where(v < .15, v, 1.6)
        ink(pic, v, m, ch.level * (.75 if hers(m) else 1), ch.note, .55, .7 * (1 - bare))
        u = float(ease(m.bar, 110.73, 111))
        if u > 0:
            pic[:] = S.zoom(pic, max(.012, 1 - u), sy=1) * ((1 + u) * np.clip((262 * (1 - u) - np.abs(X)) / 40, 0, 1))[..., None]
    shake(pic, m, 1.5)
    on = hers(m)
    if on:                                                   # all the metal there is runs back into the middle, syllable by syllable, and hangs there, black
        x = m.pos - on[0]
        stream(pic, m, 11 * (1 - float(ease(x, 1.7, 2.15))), 0, 520, 6, inward=True)
        size = 25 * float(ease(x, .4, 2.3)) * (1 + .10 * hit_of(m) * (x < 2))
        d = np.sqrt(X ** 2 + (Y - 1) ** 2 * (1 - .10 * sin(9 * m.pos) * exp(-max(0, x - 1.9) * 2))) - size
        if size > 1:
            metal(pic, d, m, thick=max(6, size), dark=True)
            pic += S.tint(S.stroke(d, 2.0) * .9, VENOM)


def shining(f, sea, note, air):
    """The same marble turned inside out: what was black is light now, glass that glows, blood at its skin, gold inside, and acid only where it is deepest. sea: how much of it is still under water, 0..1."""
    v = f - sea
    gx, gy = np.zeros_like(v), np.zeros_like(v)
    gx[:, 1:-1] = (v[:, 2:] - v[:, :-2]) * .5
    gy[1:-1] = (v[:-2] - v[2:]) * .5
    per = 1 / np.sqrt(gx * gx + gy * gy + 1e-5)
    c = R.turned_film(np.where(v > 0, np.minimum(.20 + (.75 + 1.05 * air) * v, 1), 0), note)
    c *= np.clip(.95 + 22 * gx - 17 * gy, .62, 1.35)[..., None]
    line = np.clip(1.6 - np.abs(v - .004) * per, 0, 1) + .5 * np.clip(1.3 - np.abs(v - .36 / (.75 + 1.05 * air)) * per, 0, 1)
    return c + (line * (.35 + .65 * air))[..., None] * VENOM


def turned(q, m, pic):
    """111-116. The water shines and the drops are black. They rise, on every beat a big one, and the light breathes. The two blades open and close over it."""
    air, u, n = inhale(m), m.beat % 1, int(m.beat)
    note = R.LAST[min(116, int(m.bar))]
    f = folds(m, X / 74, Y / 24, .3, 9, 1.8, -.55)
    pic += shining(f, .72 - .32 * air, note, air) * (.25 + .75 * air)
    where = []
    for j in range(3):                                      # the drops of this beat and of the two before
        age = u + j
        r = S.dice(3000 + n - j, 2, 4)
        for i in range(4):
            x = -192 + 128 * i + 70 * (r[0, i] - .5)
            size = (12 if i == (n - j) % 4 else 5.5) * (.7 + .5 * r[1, i])
            where.append((x, -44 + 34 * age ** 1.25 + 10 * r[1, i], size))
    metal(pic, beads(where, 10), m, moat=.35, dark=True)
    if blade(m.pos):
        pic *= np.float32(.8)
        razor(pic, m, 1.0, np.array([.93, 1, .5], np.float32))
    stream(pic, m, 21, 0, 340, 7, dark=True, drip=15)


def drained(q, m, pic):
    """117-118. What was in the glass drips upward, and it empties from below. Her last line, as wide as the glass. One drop, up and away; black."""
    air, x = inhale(m), q.beat
    if x < 8:
        level = -36 + 72 * float(ease(x, .2, 7.6))
        r = S.dice(61, 2, 24)
        runs = level + 7 * (S.noise(X / 34, 0 * Y[:1], .2 * m.pos, 12) - .5)
        for i in range(17):
            cx = -250 + 30 * i + 26 * r[1, i]
            runs = runs - (4 + 30 * r[0, i] ** 2) * np.exp(-((X - cx) / (2.2 + 3.5 * r[1, 23 - i])) ** 2) * min(1, .3 + .3 * x)
        f = folds(m, X / 74, Y / 24, .3, 9, 1.8, -.8)
        inside = np.clip(Y - runs, 0, 1)
        pic += shining(f, .60 - .30 * air + .02 * x, .5, air) * (inside * (.25 + .7 * air) * (1 - .3 * x / 8))[..., None]
        pic += (np.clip(1.5 - np.abs(Y - runs) * .6, 0, 1) * .8)[..., None] * VENOM
    stream(pic, m, 19, -2, 340, 7, dark=x < 4.9, drip=17)
    if 7.75 < x < 8.7:
        u = (x - 7.75) / .95
        y = -20 + 58 * u * u
        pic += S.tint(S.fill(S.disc(0, y, 5)), VENOM) + S.tint(S.fill(S.disc(-1.5, y + 1.6, 1)), BLADE)


SCENES = {R.intro: intro, R.fallen: fallen, R.verse: verse, R.held: held, R.pearls: pearls, R.octaves: octaves, R.riser: riser, R.drop1: drop1, R.zaps: zaps,
          R.again: again, R.four: four, R.drop2: drop2, R.hang: hang, R.drop3: drop3, R.turned: turned, R.drained: drained}
