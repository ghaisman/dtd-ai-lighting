"""What the LED screen shows while "Pressure" plays: the black wall from close by, the line, and the stone.

    graphite   layers and thousands of flakes, only there where the lamp of the voice grazes them; between the layers the bass glows blue
    the jaws   above and below: they close with every bar and every pulse; what is between them gets thinner and brighter, until it is one line
    raw stone  drop 1: a dark blue body, deep and clear, with veils and grains in it that turn with it, growth steps on its faces, a core that goes white with the kick, and the bass as a light that
               runs through it. In pictures (SHOTS): the whole stone, coming nearer; from inside; small and far away, with its light all over the black; so near that its steps are a country at
               night; two grown together; and once more nearer and nearer. It has no outlines: a bevel is only there where it meets a lamp
    the cut    drop 2: a black lump; each blow puts a plane through it, and through every plane one looks into it
    brilliant  the finished stone, 33 planes, the opposite of the raw one: nothing in it, faces that are white or black and change sides with every snare, fans of all colours where it splits a
               lamp, and with each blow they shoot out over the black. One long one, then four round ones, eight, and at last a wall of thirty-two, the brightest picture of the song

All of it is calculated from the same bodies, lamps and turns as the ceiling (pressure.py): what flashes here flashes up there. No text.
"""
from __future__ import annotations

from functools import lru_cache
from math import cos, exp, pi, sin

import numpy as np

from .. import screen as S
from . import pressure as R
from .pressure import EMBER, F, HIGH, HOT, ICE, KICK, SIX, SNARE, VOLT, WEIGHT, WIDE, bass, ease, hit, since, voice, when

X, Y, W, H = S.X, S.Y, S.W, S.H
PX, PY = X / 32, Y / 32                                     # the stone's measure: the screen is 16 wide and 2 high
TAU = 2 * pi


# ── the black ─────────────────────────────────────────────────────────────────────────────
def paint(pic, k, colour):
    """pic += k in one colour, channel by channel, which is twice as fast."""
    for c in range(3):
        if colour[c]:
            pic[..., c] += k * F(colour[c])


def strata(pic, m, left=1.0, light=1.0, glow=0.0, lamp=None, look=0.0, slide=0, white=0.0, beat=True, reach=2.7):
    """The wall of layers between the jaws. left: how much room there is, 1 the whole height. glow: the blue light in the seams, white: how far it has gone to white."""
    half = max(1.0, 32 * left)
    band = slice(max(0, int(31 - half)), min(H, int(33 + half) + 1))                   # only what isn't covered has to be drawn
    rows = np.clip(HIGH / 2 + look - Y[band, 0] / max(.03, left), 0, HIGH - 1).astype(int)
    cols = slice(slide, slide + W)
    _, seam, shine, layer = R.coal()
    here, part = np.clip(half + .5 - np.abs(Y[band]), 0, 1), pic[band]
    if light > .01:
        part += R.cold(R.grazed(rows, np.arange(W) + slide, PX, PY[band], lamp or R.lamp_at(m), reach) * light * here)
    if glow > .01:
        near = np.exp(-seam[rows, cols] / (1.25 - .45 * white))
        n, ago = since(R.EIGHTHS, m.pos)
        if beat and ago < 1:
            near *= .24 + .76 * exp(-ago / .15) * ((layer[rows, cols] + 2 * n) % 5 < 2)
        k = near * (.35 + .65 * S.noise(X / 70 - .9 * m.pos, Y[:1] * 0, .5 * m.pos, 17)) * glow * here
        paint(part, k, R.hotter(white))
        if glow > .5:
            paint(part, np.clip(k - .55, 0, 1), HOT)
    if left < .97:
        jaws(pic, half, glow * .8 + .10 * light, white)


def jaws(pic, half, light, white=0.0, at=0.0):
    """The two black blocks: one only sees their edges, in the light of what they press on."""
    d = np.abs(Y - at) - half
    _, _, shine, _ = R.coal()
    skin = shine[90:90 + H, 40:40 + W]
    far = 1.2 + .14 * half                                   # the less light there is between them, the less far it reaches
    k = np.exp(-np.maximum(d, 0) / far) * (d > 0) * (.04 + .9 * skin * skin) * np.clip((4 * far - d) / far, 0, 1) + np.clip(1 - np.abs(d - .5), 0, 1) * .4
    paint(pic, k * light, VOLT * .8 + HOT * .15 + (ICE * .75 - VOLT * .5) * white * white)


def hair(pic, y, light, colour, wide=256.0, thick=.8):
    """One line, as thin as a hair."""
    d = np.abs(Y - y)
    k = np.clip(thick + .5 - d, 0, 1) + .22 * np.exp(-d / 3.2)
    pic += (k * np.clip((wide - np.abs(X)) / (3 + .1 * wide), 0, 1) * light)[..., None] * colour


# ── the stone ─────────────────────────────────────────────────────────────────────────────
def _scale(*stops):
    x = np.linspace(0, 3, 1024)
    return np.stack([np.interp(x, [s[0] for s in stops], [s[1][k] for s in stops]) for k in range(3)], 1).astype(F)


# the lamp in this stone: blue black, blue, ice, white; there is no grey. And the bass: night blue, electric, glaring
_ice = _scale((0, (0, 0, 0)), (.10, (.002, .014, .060)), (.28, (.020, .110, .340)), (.55, (.200, .520, .900)), (.85, (.660, .900, 1)), (1.3, (1, 1, 1)))
_volt = _scale((0, (0, 0, 0)), (.12, (0, .001, .030)), (.45, (.002, .012, .33)), (.95, (.008, .055, 1)), (1.5, (.09, .38, 1)), (2.6, (.60, .88, 1)))


# the finished stone is cut hard: black, for a moment ice, white
_hard = _scale((0, (0, 0, 0)), (.16, (0, .002, .012)), (.34, (.06, .24, .60)), (.52, (.52, .84, 1)), (.72, (.92, .99, 1)), (1, (1, 1, 1)))


@lru_cache(2)
def _fan(turned):
    """What the edge of a lamp looks like through a cut diamond: dark, then all colours one after the other, clean, then white. 512 steps. turned: violet first instead of red."""
    x = np.linspace(0, 1, 512)
    hues = np.array([(0, 0, 0), (1, 0, .03), (1, .13, 0), (1, .55, 0), (.55, 1, 0), (0, 1, .12), (0, .9, 1), (.06, .22, 1), (.50, 0, 1)])
    if turned:
        hues = np.vstack([hues[:1], hues[:0:-1]])
    colours = np.vstack([hues, [(.9, .98, 1), (.95, 1, 1)]])
    at = np.r_[0, np.linspace(.06, .74, 8), .86, 1]
    return np.stack([np.interp(x, at, colours[:, k]) for k in range(3)], 1).astype(F)


def shade(k, scale):
    return scale.take((np.clip(k, 0, 3) * 341).astype(np.int32), 0, mode="clip")


@lru_cache(1)
def matter():
    """What is in a stone and what it throws, made once: veils (feathers, clouds and grains inside it, 0..1), skin (how uneven its faces are, -1..1), thrown (light it casts on a wall, 0..1).
    Each 256 x 1024; they close from right to left."""
    r = np.random.default_rng(11)
    big, mid, fine = R._hills(9, 3, 21), R._hills(26, 9, 22), R._hills(80, 34, 23)
    bent = 1 - np.abs(2 * (.55 * R._hills(7, 6, 24) + .3 * R._hills(24, 17, 25) + .15 * R._hills(70, 40, 26)) - 1)
    veils = np.clip((bent - .80) / .20, 0, 1) ** 2 * np.clip(big * 2.2 - .5, 0, 1) + .35 * np.clip(mid * 1.6 + fine * .5 - 1.15, 0, 1)
    for x, y, a in zip(r.integers(8, WIDE - 8, 110), r.integers(4, HIGH - 4, 110), r.random(110)):           # grains
        veils[y:y + 1 + int(a * 2), x:x + 1 + int(a * 3)] += .5 + a
    veils = S.blur(np.concatenate([veils, veils[:, :16]], 1), 2, 1)[:, :WIDE] * 1.35
    skin = 1.1 * (R._hills(14, 7, 27) - .5) + .7 * (R._hills(50, 24, 28) - .5) + .18 * (R._hills(120, 90, 29) - .5)
    # light through the raw stone, ray by ray
    thrown = np.zeros((HIGH, WIDE), F)
    x, y = np.meshgrid(np.linspace(-6.6, 6.6, 400, dtype=F), np.linspace(-1.4, 1.4, 100, dtype=F))
    for i in range(3):
        s = R.Stone(R.RAW, R._turn(1, .25 * i - .2) @ R._turn(0, .4 + .9 * i))
        px, py = x + .037 * (r.random(x.shape, F) - .5), y + .031 * (r.random(x.shape, F) - .5)
        who, z, _ = s.front(px, py)
        at = np.nonzero(who.ravel() >= 0)[0]
        way = s._inside(0, who.ravel()[at], px.ravel()[at], py.ravel()[at], z.ravel()[at], 3, 2.3, np.empty((2, len(R.RAW) * len(at)), F))
        d, p, much = (np.concatenate(v, -1) for v in list(zip(*way))[1:])
        d = d / (np.abs(d[2]) + .35)
        a, b = ((d[0] * 150 + p[0] * 34 + 341 * i) % WIDE).astype(int), (d[1] * 70 + p[1] * 40 + 128).astype(int)
        ok = (b >= 0) & (b < HIGH)
        thrown += np.bincount(b[ok] * WIDE + a[ok], much[ok], HIGH * WIDE).reshape(HIGH, WIDE)
    thrown = S.blur(np.concatenate([thrown, thrown[:, :16]], 1), 5, 4)[:, :WIDE]
    thrown = np.minimum(thrown / np.quantile(thrown, .985), 1.6) ** .8
    return tuple(np.ascontiguousarray(a, F) for a in (np.minimum(veils, 1.5), skin, thrown))


def _planes(stone, x, y):
    """For every place: the plane that faces us, the one that comes next to it, the one at the back (numbers), how high the first lies, how far behind it the second, how thick
    the stone is there (below 0: there is none); and all pairs that meet. Which planes they are is found for every block of 2 x 2, how high they lie for every pixel."""
    n, none = stone.n, len(stone.n)
    left, top = x[0, 1] - x[0, 0], y[1, 0] - y[0, 0]
    x, y = (x[:, ::2] + x[:, 1::2]) * .5, (y[::2] + y[1::2]) * .5
    shape = (y.shape[0], x.shape[1])
    z, z2, back, t = np.full(shape, 99, F), np.full(shape, 99, F), np.full(shape, 0, F), np.empty(shape, F)
    a, b, c, bits, spare = z.view(np.int32), z2.view(np.int32), back.view(np.int32), t.view(np.int32), np.empty(shape, np.int32)
    steep = np.where(np.abs(n[:, 2]) < .02, 1, n[:, 2])
    gx, gy = np.append(-n[:, 0] / steep, 0).astype(F), np.append(-n[:, 1] / steep, 0).astype(F)
    for i, nz in enumerate(n[:, 2]):
        if abs(nz) < .02:
            continue
        across, down = 16 + stone.c[i] / nz + gx[i] * x, gy[i] * y                    # heights from 16 up are positive, and then their last bits can carry the number of the plane
        np.add(across, down, out=t)
        if min(across[0, 0], across[0, -1]) + min(down[0, 0], down[-1, 0]) < 0:
            np.maximum(t, 0, out=t)
        np.bitwise_and(bits, ~63, out=bits)
        np.bitwise_or(bits, i, out=bits)
        if nz > 0:
            np.maximum(a, bits, out=spare)
            np.minimum(b, spare, out=b)
            np.minimum(a, bits, out=a)
        else:
            np.maximum(c, bits, out=c)
    one, two, far = a & 63, b & 63, c & 63
    size = none + 1
    met = np.bincount((one * size + two).ravel(), minlength=size * size) + np.bincount((two * size + one).ravel(), minlength=size * size)
    met += np.bincount((one * size + far).ravel(), minlength=size * size) + np.bincount((two * size + far).ravel(), minlength=size * size)

    def tall(z, k):
        """The heights of plane k at each of the four pixels of a block."""
        dx, dy = gx.take(k) * (left / 2), gy.take(k) * (top / 2)
        out = np.empty((2 * shape[0], 2 * shape[1]), F)
        out[::2, ::2], out[::2, 1::2], out[1::2, ::2], out[1::2, 1::2] = z - dx - dy, z + dx - dy, z - dx + dy, z + dx + dy
        return out
    z, z2, back = tall(z, one), tall(z2, two), tall(back, far)
    one, two, far = (k.repeat(2, 0).repeat(2, 1) for k in (one, two, far))
    first = z <= z2
    who, two = np.where(first, one, two), np.where(first, two, one)
    low = np.minimum(z, z2)
    return who, two, far, low - 16, np.abs(z2 - z), low - back, np.flatnonzero(met)


def _edges(stone, near, used):
    """What each pair of planes that meets here (their numbers: a * (how many + 1) + b) makes of its edge: how many pixels from it a step in height is, which way it runs, where the ground falls, and
    for each lamp how far it is from throwing it at us."""
    size = len(stone.n) + 1
    n = np.vstack([stone.n, [[0, 0, 1]]]).astype(F)
    one, two = n[used // size], n[used % size]
    slope = -n[:, :2] / np.where(np.abs(n[:, 2:]) < .02, .02, n[:, 2:])
    fall = slope[used % size] - slope[used // size]          # from the first plane to the second, how the height between them grows
    steep = np.sqrt((fall ** 2).sum(1, keepdims=True)) + 1e-3
    along = np.stack([one[:, 1] * two[:, 2] - one[:, 2] * two[:, 1], one[:, 2] * two[:, 0] - one[:, 0] * two[:, 2], one[:, 0] * two[:, 1] - one[:, 1] * two[:, 0]], 1)
    along /= np.sqrt((along ** 2).sum(1, keepdims=True)) + 1e-6
    mean = one + two
    mean /= np.sqrt((mean ** 2).sum(1, keepdims=True)) + 1e-6
    half = (mean * one).sum(1)

    def table(v):
        t = np.zeros((size * size,) + v.shape[1:], F)
        t[used] = v
        return t
    lit = []
    for l, w, light in stone.lamps:
        h = l + R.rgb(0, 0, 1)
        h = h / (np.linalg.norm(h) + 1e-6)
        off = along @ h
        within = np.clip(((mean @ h) - half * np.sqrt(np.maximum(1 - off * off, 0)) + .22) / .22, 0, 1)
        if light > .01 and len(within) and within.max() > 0:
            lit.append((table(off), table(within * min(light, 1.4))))
    return table(32 * near / steep[:, 0]), table(along[:, :2] / (np.sqrt((along[:, :2] ** 2).sum(1, keepdims=True)) + 1e-6)), lit, table(fall / steep)


def _through(stone, who, x, y, z, bounces, eye=None):
    """What one sees through the faces, at these places: like Stone.inside, but the body is not empty. (red, green, blue of the lamps, or only one number if there is no fire; last the blue of the bass.)
    On its way the light passes veils and grains, and the lights that are in the stone (stone.inner: where, how large, how much ice, how much blue). eye: no face, we are inside, looking along these directions."""
    n, turn = stone.n, stone.turn.T.astype(F)
    colours = 3 if stone.fire else 1
    out, size = np.zeros((len(x), colours + 1), F), 100000 // len(n)
    veils = matter()[0].ravel()
    number, reach = np.arange(len(n), dtype=np.int32)[:, None], stone.c[:, None] + 1e-4
    dense = 2.3
    enter = ((n[:, 2] / dense - np.sqrt(np.maximum(1 - (1 - n[:, 2] ** 2) / dense ** 2, 0)))[:, None] * n).astype(F)
    enter[:, 2] -= 1 / dense
    room, seen = np.empty((2, len(n) * size), F), []
    strong, high = stone.bass[:2]
    for first in range(0, len(x), size):
        s = slice(first, first + size)
        if eye is None:
            p, d = np.stack([x[s], y[s], z[s]]).astype(F), enter.T.take(who[s], 1)
        else:
            d = np.stack([x[s], y[s], z[s]]).astype(F)
            p = np.repeat(np.asarray(eye, F)[:, None], d.shape[1], 1)
        at, left = np.arange(first, first + p.shape[1]), np.ones(p.shape[1], F)
        for step in range(bounces):
            k = len(n) * len(at)
            quick, gap = room[0, :k].reshape(len(n), -1), room[1, :k].reshape(len(n), -1)
            np.matmul(n, p, out=gap)
            np.subtract(reach, gap, out=gap)
            np.maximum(gap, 1e-4, out=gap)
            np.divide(np.matmul(n, d, out=quick), gap, out=quick)
            bits = quick.view(np.int32)
            bits &= ~63
            bits |= number
            bits = bits.max(0)
            hit_, far = bits & 63, 1 / np.maximum(bits.view(F), 1e-3)
            ice, blue = np.zeros(len(at), F), (.016 + .040 * strong) * np.minimum(far, 3)
            if eye is not None:                              # walls: each in a light of its own
                m = n.T.take(hit_, 1)
                blue *= np.clip(.45 + 1.1 * m[1] - .6 * m[0], .05, 1.5)
            for (cx, cy, cz), wide, i_, b_ in stone.inner:    # how near the ray comes to each light in the stone
                a, b, c = cx - p[0], cy - p[1], cz - p[2]
                t = np.clip(a * d[0] + b * d[1] + c * d[2], 0, far)
                e = wide / (wide + .18 * (a - t * d[0]) ** 2 + (b - t * d[1]) ** 2 + (c - t * d[2]) ** 2)
                e *= e
                if i_:
                    ice += i_ * e
                if b_:
                    blue += b_ * e
            bx, by, bz = turn @ (p + d * ((.30 if step == 0 else .5) * far))             # the veils belong to the stone and turn with it
            v = veils.take(((by * 34 + bz * 30 + 128).astype(np.int32) & 255) * WIDE + ((bx * 27 + bz * 44 + 512).astype(np.int32) & 1023))
            if step:
                v = v * .55
            ice += v * (stone.dust + 1.1 * ice)
            blue += v * (.05 + .16 * strong + 1.4 * blue)
            out[at, -1] += left * blue
            for ch in range(colours):
                out[at, ch] += left * ice
            p += d * far
            m = n.T.take(hit_, 1)
            c = np.einsum("ij,ij->j", m, d)
            free = 1 - (1 - c * c) * dense * dense
            go = np.nonzero(free > 0)[0]
            if len(go):
                o, cg = free[go], c[go]
                gone = np.minimum(o * 5, 1)
                seen.append((at[go], dense * d[:, go] + (np.sqrt(o) - dense * cg) * m[:, go], p[:, go], left[go] * gone, v[go]))
                left[go] *= 1 - gone
            left *= .92
            d -= 2 * c * m
            stay = np.nonzero(left > .06)[0]
            if len(stay) < .8 * len(at):
                at, left, p, d, v = at[stay], left[stay], p[:, stay], d[:, stay], v[stay]
                if not len(at):
                    break
        if len(at):
            seen.append((at, d, p, left * .7, v))
    at, d, p, much, v = (np.concatenate(a, -1) for a in zip(*seen))
    for number, (l, w, light) in enumerate(stone.lamps):      # out of the stone: does it meet a lamp?
        c = l @ d
        i = np.nonzero(c > w - .22)[0]
        if light < .01 or not len(i):
            continue
        q = p[:, i]
        u = c[i] - w + .05 * (l @ q) + .16 * (v[i] - .25) + .04 * np.sin(3.1 * q[0] + 2.3 * q[1])                   # veils break its picture to pieces
        u *= 16
        k = much[i] * light * (.40 + .75 * np.clip((c[i] - w) / (1.001 - w), 0, 1))                # bright in its middle
        if colours == 1:
            u = np.clip(u, 0, 1)
            out[:, 0] += np.bincount(at[i], u * u * (3 - 2 * u) * k, len(out))
        else:
            side = 1.0 if number % 2 else -1.0
            for ch in range(3):                              # its edge is not where it is for the other colours: that is all a diamond's fire is
                t = np.clip(u + stone.fire * side * (1.0, -.30, -1.0)[ch], 0, 1)
                out[:, ch] += np.bincount(at[i], t * t * (3 - 2 * t) * k, len(out))
    if strong > .01:                                         # or the bass?
        l = R.direction(0, 1.7 * high - .85, stone.behind)
        c = l @ d * .86 + stone.broad + .055 * l[2] * p[0] * np.clip(3 * d[0], -1, 1) + .16 * l[1] * p[1]
        i = np.nonzero(c > .36)[0]
        c = np.minimum(c[i], 1)
        c *= c
        c = c * c * strong * (.55 + .9 * v[i])
        if stone.tremble:
            q = p[:, i]
            c *= .35 + .80 * (.5 + .5 * np.sin(stone.tremble + 11 * np.sqrt(.12 * q[0] * q[0] + (q[1] - 1.6 * l[1]) ** 2 + q[2] * q[2]))) ** 1.5
        out[:, -1] += np.bincount(at[i], much[i] * c, len(out))
    return out


def _crystal(stone, who, x, y, z, bounces):
    """What one sees through the faces of the finished stone: nothing is in it, so all of this is lamps, black, fans of colour, and here and there the pure blue of the bass. Colours."""
    n, dense, seen, size = stone.n, 2.3, [], 100000 // len(stone.n)
    number, reach = np.arange(len(n), dtype=np.int32)[:, None], stone.c[:, None] + 1e-4
    enter = ((n[:, 2] / dense - np.sqrt(np.maximum(1 - (1 - n[:, 2] ** 2) / dense ** 2, 0)))[:, None] * n).astype(F)
    enter[:, 2] -= 1 / dense
    room = np.empty((2, len(n) * size), F)
    for first in range(0, len(x), size):
        s = slice(first, first + size)
        p, d = np.stack([x[s], y[s], z[s]]).astype(F), enter.T.take(who[s], 1)
        at, left = np.arange(first, first + p.shape[1]), np.ones(p.shape[1], F)
        for step in range(bounces):
            k = len(n) * len(at)
            quick, gap = room[0, :k].reshape(len(n), -1), room[1, :k].reshape(len(n), -1)
            np.matmul(n, p, out=gap)
            np.subtract(reach, gap, out=gap)
            np.maximum(gap, 1e-4, out=gap)
            np.divide(np.matmul(n, d, out=quick), gap, out=quick)
            bits = quick.view(np.int32)
            bits &= ~63
            bits |= number
            bits = bits.max(0)
            p += d / np.maximum(bits.view(F), 1e-3)
            m = n.T.take(bits & 63, 1)
            c = np.einsum("ij,ij->j", m, d)
            free = 1 - (1 - c * c) * dense * dense
            go = np.nonzero(free > .02)[0]
            if len(go):
                o, cg = free[go], c[go]
                gone = np.minimum(o * 6, 1)
                seen.append((at[go], dense * d[:, go] + (np.sqrt(o) - dense * cg) * m[:, go], p[:, go], left[go] * gone))
                left[go] *= 1 - gone
            d -= 2 * c * m
            stay = np.nonzero(left > .15)[0]
            if len(stay) < .8 * len(at):
                at, left, p, d = at[stay], left[stay], p[:, stay], d[:, stay]
                if not len(at):
                    break
        if len(at):
            seen.append((at, d, p, left))
    at, d, p, much = (np.concatenate(a, -1) for a in zip(*seen))
    out = np.zeros((len(x), 3), F)
    ripple = .034 * np.sin(2.1 * p[0] + 1.7 * p[1]) + .016 * np.sin(4.3 * p[1] - 1.9 * p[0])           # the lamps stand near: over one facet the colours run through
    for i, (l, w, light) in enumerate(stone.lamps):
        c = l @ d + ripple + .05 * (l @ p) - w + .10
        k = np.nonzero(c > 0)[0]
        light = float(ease(light, .10, .50)) if light < .5 else light                       # colours that are hardly lit would be mud
        if light < .02 or not len(k):
            continue
        fan = _fan(i % 2).take(np.minimum(c[k] * (511 / .175), 511).astype(np.int32), 0)
        fan *= (ease(much[k], .15, .55) * light)[:, None]    # there or not there: half a white would be grey
        for ch in range(3):
            out[:, ch] += np.bincount(at[k], fan[:, ch], len(out))
    strong, high = stone.bass[:2]
    if strong > .02:
        l = R.direction(.62, 1.5 * high - .75, stone.behind)   # from the side, so that never a whole table is blue
        c = l @ d + .06 * p[0] * l[2] * np.clip(3 * d[0], -1, 1) + .16 * l[1] * p[1]
        low = stone.sharp                                    # only a few facets lead to it
        k = np.nonzero(c > low)[0]
        u = np.clip((c[k] - low) / .30, 0, 1)
        blue = np.bincount(at[k], (.15 + u) * much[k] * strong * 1.5, len(out)).astype(F)
        i = np.nonzero(blue)[0]
        out[i] += shade(blue[i], _volt) * (1 - np.minimum(out[i].max(1), 1))[:, None]
    return np.minimum(out, 1)


_shift = {1: (0, 0, 0, 0), 2: (0, 1, 0, 1), 4: (0, 2, 1, 3), 6: (1, 4, 2, 5), 8: (1, 5, 3, 7)}


def _places(h, w, step, down, even=False):
    """Where to look: every `down`-th row, in it every `step`-th column, and in each row somewhere else, so that nothing lies in steps (even: not that). (rows, columns), flat."""
    r = np.arange(0, h, down)
    c = np.minimum(np.arange(0, w, step)[None] + np.array((step // 2,) * 4 if even else _shift[step])[np.arange(len(r)) % 4][:, None], w - 1)
    return np.repeat(r, c.shape[1]), c.ravel()


def _spread(a, h, w, step, down, even=False):
    """From those places to all pixels, soft in between."""
    a = a.reshape(-(-h // down), -1, 3)
    if even and step > 1:
        u = np.clip((np.arange(w) - step // 2) / step, 0, a.shape[1] - 1.001)
        i = u.astype(np.int32)
        wide = a.take(i, 1)
        wide += (a.take(i + 1, 1) - wide) * (u - i).astype(F)[:, None]
        a = wide
    elif step > 1:
        wide = np.empty((len(a), w, 3), F)
        for k in range(4):
            u = np.clip((np.arange(w) - _shift[step][k]) / step, 0, a.shape[1] - 1.001)
            i = u.astype(np.int32)
            row = a[k::4]
            b = row.take(i, 1)
            b += (row.take(i + 1, 1) - b) * (u - i).astype(F)[:, None]
            wide[k::4] = b
        a = wide
    if down > 1:                                             # two rows out of each, three quarters of the near one and a quarter of the far one
        up, low = np.concatenate([a[:1], a[:-1]]), np.concatenate([a[1:], a[-1:]])
        a, near = np.empty((h, w, 3), F), a * .75
        a[::2], a[1::2] = near + .25 * up, near + .25 * low
        return a
    return a.copy() if step == 1 else a


def _calm(a, long):
    """Takes single splinters away: the middle one of three, up and down, then sideways. long: a little softer from row to row."""
    b = a.copy()
    b[1:-1] = np.maximum(np.minimum(a[:-2], a[1:-1]), np.minimum(np.maximum(a[:-2], a[1:-1]), a[2:]))
    a = b.copy()
    a[:, 1:-1] = np.maximum(np.minimum(b[:, :-2], b[:, 1:-1]), np.minimum(np.maximum(b[:, :-2], b[:, 1:-1]), b[:, 2:]))
    if long:
        pair = (a[1:] + a[:-1]) * .25
        a[1:-1] = pair[1:] + pair[:-1]
    return a


def coloured(k):
    """Light in the stone as colours: ice for the lamps, a rainbow where they split, electric blue for the bass."""
    if k.shape[1] == 2:
        return np.minimum(shade(k[:, 0], _ice) + shade(k[:, 1], _volt), 1)
    grey = k[:, :3].min(1)
    much = np.clip(4 * k[:, :3].max(1) - .35, 0, 1)          # a rainbow that is hardly lit would be mud
    return np.minimum((k[:, :3] - grey[:, None]) * much[:, None] + shade(grey, _ice) + shade(k[:, 3], _volt), 1)


def _bevel(face, d, pair, here, x, y, ways, lit, uneven, much, outline=0.0, halo=.16):
    """The bevels, d pixels away: a burning place runs along each of them when the stone turns, and where no lamp is met there is nothing."""
    i = np.flatnonzero((d < 2.2) & here)
    if not len(i):
        return
    q, dd, w = pair.ravel()[i], d.ravel()[i], face.shape[1]
    run = x[0].take(i % w) * ways[q, 0] + y[:, 0].take(i // w) * ways[q, 1]
    if not isinstance(uneven, float):
        run += .5 * uneven.ravel()[i]
    k = np.full(len(i), outline, F)
    for off, within in lit:
        u = off.take(q) + .13 * run
        u *= u
        k += within.take(q) * (np.exp(u * -110) + halo * np.exp(u * -16))
    k = np.maximum(k * much - .07, 0)
    face.ravel()[i] += np.clip(.75 + .85 * np.minimum(k, 1.6) - dd, 0, 1) * np.minimum(k * 1.5, 2.2)


@lru_cache(1)
def _ledges():
    """Growth steps, seen from the side: which way they lean at each distance from the edge of a face, -1..1. No two are alike."""
    x, out = np.arange(2048) / 2048 * 40, np.zeros(2049, F)
    at = np.cumsum(.35 + 1.3 * S.dice(63, 40))
    for a, much in zip(at, .35 + .65 * S.dice(64, 40)):
        out[:2048] += much * np.exp(-((x - a) / .10) ** 2) - .5 * much * np.exp(-((x - a - .22) / .12) ** 2)
    return out


def _unevenness(stone, near, at, who, j, band):
    """The skin of the faces at each pixel, -1..1. It goes where its face goes."""
    k = np.arange(len(stone.n) + 1)
    sx, sy = np.append(stone.n[:, 0] * stone.c, 0) * 32 * near, np.append(stone.n[:, 1] * stone.c, 0) * 32 * near
    where = (((90 - at[1] - sy + 37 * k).astype(np.int32) & 127) * WIDE + ((-at[0] - sx + 211 * k).astype(np.int32) & 511)).astype(np.int32)
    return matter()[1].ravel().take(where.take(who) + _raster(j, band))


def gem(pic, stone, near=1.0, at=(0.0, 0.0), steps=0.0, edges=1.0, light=1.0, flat=1.0, part=None, rows=None, bounces=2, step=None, outline=0.0, relief=.30, inside=1.0):
    """Draws the stone and returns how much of it there is at each pixel. near: how big, at: its middle in pixels, steps: growth steps on its faces, edges: how much its bevels catch, flat: squashed to that
    height. part, rows: only these columns and rows. outline: draws all its edges, for the one moment in which there is nothing else. relief: how strongly the growth steps lean. inside: how much one sees of what lies behind the faces."""
    j, band = part or slice(0, W), rows or slice(0, H)
    x, y = (PX[:, j] - at[0] / 32) / near, (PY[band] - at[1] / 32) / (near * flat)
    who, two, far, z, behind, thick, met = _planes(stone, x, y)
    h, w = who.shape
    none = len(stone.n)
    if light < .01 or thick.max() <= 0:
        return np.zeros((h, w), F)
    pair, last = who * (none + 1) + two, who * (none + 1) + far
    px, ways, lit, falls = _edges(stone, near, met)
    rim = thick * px.take(last)                              # pixels from where the stone ends
    body = np.clip(rim + .5, 0, 1)
    who[rim < -.5] = none
    inner = behind * px.take(pair)                           # and from the nearest edge on it
    # through the faces
    clear = getattr(stone, "clear", 0)                       # how far it is the finished stone: water-clear, hard, with fire
    step, down = step or (2 if w < 100 else 4 if w < 200 else 6 if none < 20 else 8), 1 if w <= 40 else 2
    if clear:                                                # its splinters have straight sides: the long one, drawn out to the sides as it is, needs every row for them, the round ones every column
        step, down = (8, 1) if w > 200 else (1, 2)
    even = bool(clear)
    r, cols = _places(h, w, step, down, even)
    small = who[r, cols]
    see = small < none
    if stone.rough is not None:
        see &= ~np.append(stone.rough, True)[small]
    i = np.nonzero(see)[0]
    deep = np.zeros((small.size, 3), F)
    if len(i):
        r, cols = r[i], cols[i]
        places = stone, small[i], x[0, cols], y[r, 0], z[r, cols], bounces
        if clear < 1:
            deep[i] = coloured(_through(*places)) * (1 - clear)
        if clear:
            deep[i] += _crystal(*places) * clear
    if clear:
        deep = _calm(deep.reshape(-(-h // down), -1, 3), w > 200)
    out = _spread(deep, h, w, step, down, even)
    if clear == 1 and w > 200:                               # a harder edge along what lies between two places
        k = np.maximum(np.maximum(out[..., 0], out[..., 1]), out[..., 2])
        full_ = min(1.0, max(l[2] for l in stone.lamps[:3])) + 1e-3
        out *= (ease(k * (1 / full_), .22, .72) * full_ / np.maximum(k, .02))[..., None]
    if inside != 1:
        out *= inside
    # on the faces: the lamps mirrored, on skin that is not quite even and in steps
    if clear == 1:                                           # polished: quite even
        uneven = 0.0
    else:
        uneven = _unevenness(stone, near, at, who, j, band)
    if steps:                                                # the steps are worn: here a sharp one, there hardly any, and none where they would be finer than the lamps of the screen
        lean = _ledges().take((np.minimum(behind * (steps * 51.2) + 26 * uneven, 2048)).clip(0).astype(np.int32))
        lean *= np.clip(.45 + 1.5 * uneven, 0, 1) * np.clip(px / (4 * steps) - .8, 0, 1).take(pair)
    face, rough_ = np.zeros((h, w), F), uneven * (.05 * (1 - .7 * clear) if stone.fire else .16)          # what is cut is polished
    mirrored = 2 * stone.n[:, 2:3] * stone.n
    mirrored[:, 2] -= 1
    for l, wide, k in stone.lamps:
        c = np.append(mirrored @ l - wide, -9).astype(F)
        if k < .01 or c.max() < (-.40 if steps else -.16):
            continue
        u = c.take(who)
        if clear < 1:
            u += rough_
        u += (.07 * l[0]) * x + (.18 * l[1]) * y
        if steps:
            u += lean * ((falls @ l[:2]) * relief).astype(F).take(pair)
        u += .10
        np.clip(u, 0, .34, out=u)
        u *= 3.0
        u *= u
        face += u * (.80 * k)
    if steps:
        face += np.maximum(lean, 0) * .04
    if stone.rough is not None:                              # what is not cut yet: graphite
        rough = np.append(stone.rough, False)[who]
        if rough.any():
            on = np.nonzero(rough.any(0))[0]
            on = slice(on[0], on[-1] + 1)
            k = R.grazed((np.arange(H) + 60) % HIGH, (np.arange(W)[j] + 130)[on] % WIDE, PX[:, j][:, on], PY, (-1.6, 1.3, .9), 4.2) * 1.7
            tone = .45 + .65 * np.clip(stone.n[:, 1] * .7 + stone.n[:, 0] * -.8 + .3, 0, 1)
            face[:, on] = np.where(rough[:, on], k * np.append(tone, 0).astype(F)[who[:, on]], face[:, on])
    for d, p in ((inner, pair), (rim, last)):
        _bevel(face, d, p, who < none, x, y, ways, lit, uneven, edges * (.62 + .25 * clear if stone.fire else 1), outline, .02 if stone.fire else .16)
    out += shade(face, _hard if clear > .5 else _ice)
    stone.who = who
    out *= (body * light)[..., None]
    pic[band, j] += out
    return body


@lru_cache(64)
def _raster_of(a, b, c, d):
    return (np.arange(c, d)[:, None] * WIDE + np.arange(a, b)[None]).astype(np.int32)


def _raster(j, band):
    return _raster_of(j.start, j.stop, band.start, band.stop)


@lru_cache(4)
def corners(kind):
    """Where the corners of a stone are."""
    p = {"raw": R.RAW, "long": R.LONG, "round": R.ROUND}[kind]
    a, b, c = np.array([(i, j, k) for i in range(len(p)) for j in range(i) for k in range(j)]).T
    m = np.stack([p[a, :3], p[b, :3], p[c, :3]], 1)
    ok = np.abs(np.linalg.det(m)) > 1e-3
    v = np.linalg.solve(m[ok], np.stack([p[a, 3], p[b, 3], p[c, 3]], 1)[ok][..., None])[..., 0]
    return v[(v @ p[:, :3].T <= p[:, 3] + 1e-6).all(1)].astype(F)


def star(pic, x, y, size, angle, light):
    """A sparkle: a soft hot point with a few short rays, one of them the longest."""
    r = int(size * 5) + 2
    i, j = int(x + 256), int(32 - y)
    a, b, c, d = max(0, j - r), min(H, j + r + 1), max(0, i - r), min(W, i + r + 1)
    if a >= b or c >= d or light < .02:
        return
    dx, dy = X[:, c:d] - x, Y[a:b] - y
    u, v = dx * np.cos(angle) + dy * np.sin(angle), dy * np.cos(angle) - dx * np.sin(angle)
    k = 1.5 * np.exp(-(u * u + v * v) / (.9 * size) ** 2) + .16 * np.exp(-(u * u + v * v) / (2.6 * size) ** 2)
    u, v = np.abs(u), np.abs(v)
    k = k + np.exp(-u / (1.7 * size)) * np.clip(1 - v / (.75 * size * np.clip(1 - u / (5 * size), 0, 1) + .05), 0, 1) + .7 * np.exp(-v / (1.1 * size)) * np.clip(1 - u / (.65 * size * np.clip(1 - v / (3.5 * size), 0, 1) + .05), 0, 1)
    pic[a:b, c:d] += shade(k * light, _ice)


def sparkle(pic, m, kind, turn, near=1.0, at=(0, 0), light=1.0):
    """The hats: a corner of the stone catches the light, large or small, and it stays on that corner while it goes out."""
    if not len(m.recent("hat", .16)[0]):
        return
    v = corners(kind) @ turn.T.astype(F)
    x, y = v[:, 0] * 32 * near + at[0], v[:, 1] * 32 * near + at[1]
    ok = np.nonzero((v[:, 2] > -.05) & (np.abs(x) < 250) & (np.abs(y) < 30))[0]
    if not len(ok):
        return
    for i, ago, strong in zip(*m.recent("hat", .16)):
        a = S.dice(int(i) + 700, 8)
        k = next((int(b * len(x)) for b in a[:6] if int(b * len(x)) in ok), None)
        if k is not None:
            star(pic, float(x[k]), float(y[k]), .8 + 1.5 * a[6] * strong, a[7] * 1.2 - .3, light * (.35 + .8 * strong) * exp(-ago / .045))


def _twice(a):
    """Twice as many rows: out of each two, three quarters of it and a quarter of its neighbour."""
    out = np.empty((2 * len(a),) + a.shape[1:], F)
    out[::2] = a * .75
    out[1::2] = out[::2]
    out[2::2] += a[:-1] * .25
    out[1:-1:2] += a[1:] * .25
    out[0] += a[0] * .25
    out[-1] += a[-1] * .25
    return out


def cast_out(pic, m, body, blue, white, turned, snare=9.0, n=0):
    """What the stone throws on the black around it: slow light, blue as the bass, and when a face goes off like a mirror, its reflection, that flies out over the wall."""
    if body[::4, ::4].min() > .98:
        return
    _, _, wall = matter()
    a, b = int(turned * 95 + 6 * m.pos) % 512, int(-turned * 60 + 9 * m.pos) % 512
    one, two = wall[62:124:4, a + 2:a + W:4], wall[132:194:4, b + 2:b + W:4][::-1]            # it is soft: every fourth pixel is enough
    k = .35 * one + 1.3 * one * two
    light = shade(k * blue, _volt) + shade(k * white, _ice)
    if snare < .5:
        side = 1 if n % 2 else -1
        x = side * (30 + 250 * (1 - exp(-snare / .09)))
        d = np.abs(X[:, 2::4] - x - side * (.9 + .5 * (n % 3)) * Y[2::4]) - 34 - 160 * min(snare, .3)
        light += shade(np.clip(-d / 14, 0, 1) * (.20 + 1.1 * one) * exp(-snare / .13) * white * 3.2, _ice)
    light = _twice(_twice(light).transpose(1, 0, 2)).transpose(1, 0, 2).repeat(2, 0).repeat(2, 1)
    light *= (1 - body)[..., None]
    pic += light


def rays(pic, m, body, at, light=1.0, few=False):
    """The fire of the finished stone: with each blow fans of all colours shoot out of it over the black, and on the next one others."""
    for track, ago, first in ((SNARE, .30, 0), (KICK, .26, 50)):
        n, old = since(track, m.pos)
        if old > ago:
            continue
        a = S.dice(900 + first + n, 5, 5)
        k = light * (1 - old / ago) ** 1.5
        x, y = X[:, ::2] - at[0], Y[::2] - at[1]
        out = np.zeros((H // 2, W // 2, 3), F)
        for i in range(3 if first or few else 5):
            side = 1 if (i + n) % 2 else -1
            turn = side * (a[0, i] - .5) * 1.1 + .25 * old * side                      # low angles: the screen is wide
            c, q = side * np.cos(turn), np.sin(turn)
            x0 = side * 60 * a[1, i]
            along, across = (x - x0) * c + y * q, y * c - (x - x0) * q
            wide = 3 + along * (.05 + .07 * a[2, i])
            u = across / np.maximum(wide, 1) * .5 + .5
            on = (u > 0) & (u < 1) & (along > 20)
            far = 200 + 1700 * old
            j = np.nonzero(on)
            reach = np.clip((far - along[j]) / 190, 0, 1) * np.clip(1.25 - along[j] / 420, .2, 1)
            out[j] += _bow.take((u[j] * 255).astype(np.int32), 0) * (k * (.8 + .9 * a[3, i]) * reach)[:, None]
        out = out.repeat(2, 0).repeat(2, 1)
        out *= (1 - body)[..., None]
        pic += out


_bow = np.stack([np.interp(np.linspace(0, 1, 256), np.linspace(0, 1, 9), v) for v in ((0, 1, 1, .9, .2, 0, 0, .4, 0), (0, 0, .30, .75, 1, .9, .25, 0, 0), (0, 0, 0, 0, .05, .8, 1, 1, 0))], 1).astype(F)


def shock(pic, m, light=1.0):
    """The kick: two hard lines leave the middle, as on the ceiling."""
    _, ago = since(KICK, m.pos)
    if ago < .3:
        at = 330 * (1 - exp(-ago / .06))
        k = np.clip(1.5 - np.abs(np.abs(X) - at) / (1.2 + 5 * exp(-ago / .03)), 0, 1) * exp(-ago / .09) * light
        pic += k[..., None] * ICE


# ── the scenes, named as in pressure.py ───────────────────────────────────────────────────
def blast(q, m, pic):
    k = float(ease(m.pos, .02, .05) * ease(.47 - m.pos, 0, .02))
    if k:
        strata(pic, m, 1.0, 1.9 * k, 0, (-5 + 24 * m.pos, .5, .8), reach=4.5)
    else:
        strata(pic, m, 1.0, 0, .55 * m.level("sub") * float(ease(m.pos, .7, 1.3)))


def layers(q, m, pic):
    v, sub = voice(m), m.level("sub")
    if m.bar >= 16:                                          # everything slides down out of the picture
        u = (m.bar - 16) / .97
        strata(pic, m, R.room_left(m), 0, .9 * max(0, 1 - u) ** .5, look=70 * u ** 1.6, beat=False)
        pic *= (.15 + .85 * ease(Y, 34 - 74 * u, 14 - 74 * u))[..., None] if u < 1 else 0
        return
    strata(pic, m, R.room_left(m), 2.1 * v ** 1.3, 1.05 * sub * float(ease(m.bar, 1.2, 5)), look=5 * sin(.2 * m.pos))
    for b in (5, 9, 13):
        ago = m.pos - when(b)
        if 0 <= ago < .8:
            pic *= 1 + .8 * exp(-ago / .2)


def alone(q, m, pic):
    v = voice(m)
    first = m.pos - when(17)
    if first < 1.0:
        strata(pic, m, R.room_left(m), 2.4 * exp(-first / .3), 0, (0, .4, 1.0), reach=5)
    i, ago = since(np.array(R.CHORDS), m.pos)
    low = m.level("sub") * float(ease(m.bar, 24.9, 25.1))
    drop = 0
    if 31 <= m.bar < 32.3:
        drop = 60 * max(0, (m.pos - when(31)) / 1.5) ** 1.5
    strata(pic, m, R.room_left(m), 2.4 * v ** 1.3, .95 * max(low, .55 * exp(-ago / 1.0)), look=30 - drop, slide=240, beat=m.bar >= 28)


def press(q, m, pic):
    v, u = voice(m), q.u
    left = R.room_left(m)
    n, ago = since(R.PULSE, m.pos)
    k = exp(-ago / .13)
    strata(pic, m, left, 2.2 * v ** 1.3 * (1 - .5 * u), .42 + .25 * u + (.50 - .1 * u) * k, look=0, slide=430, white=.75 * u ** 1.5, beat=False)
    if left < .4:                                            # the line is already there inside
        hair(pic, 0, (.4 - left) * 2.4 * (.55 + .45 * k), HOT + (ICE - HOT) * u)


def line(q, m, pic):
    second = m.bar > 100
    x = q.beat * 4
    u = min(1, x / 28)
    if x >= 28:
        s = m.pos - when(int(m.bar), 12)
        if s < .09:                                          # the snare breaks it
            y = np.where(np.sin(X * .11 + 2) > .1, 7.0, -8.0) * min(1, s / .05)
            paint(pic, np.clip(1.4 - np.abs(Y - y), 0, 1) * (1 - s / .09), ICE)
        k = m.pos - when(int(m.bar), 14)
        if 0 <= k < .1:
            shock(pic, m)
        return
    shiver = (2.6 - 2.0 * u) * np.sin(X * (.045 + .10 * u) + 4 * m.pos) * sin(TAU * (6 + 9 * u) * m.pos)
    wide = 256 * (1 - .985 * float(ease(u, .30, .98))) if second else 256
    left = R.room_left(m)
    if left > .03:
        strata(pic, m, left, 0, .9 * (1 - u), white=.8, beat=False)
    hair(pic, shiver, .75 + .55 * u, HOT + (ICE - HOT) * u, wide * 1.12 + 2, .55 + .35 * u)
    n, ago = since(np.arange(when(int(m.bar)), when(int(m.bar) + 1), SIX), m.pos)
    a = S.dice(int(m.bar) * 16 + n, 1)[0] * 2 - 1            # flashes that run along it, sixteen a bar
    paint(pic, np.exp(-np.abs(X - a * wide) / 26) * np.exp(-np.abs(Y - shiver) / 2.2) * exp(-ago / .04) * .8, ICE)
    if second and u > .7:                                    # the point: all of it in one place
        k = (u - .7) / .3
        d = np.sqrt(X * X + Y * Y)
        paint(pic, np.clip(2.2 * k + .5 - d, 0, 1) + .5 * k * np.exp(-d / 7) + .35 * k * np.exp(-np.abs(Y)) * np.exp(-np.abs(X) / 46), ICE)


def veil(m, half=32.0, shake=0.0, much=.3):
    """The held note, seen from the side: blue lines that tremble, tighter the less room there is. How bright, for every pixel."""
    ripple = np.sin(X * .19 + 9 * np.sin(X * .021 + 2.2 * m.pos)) * sin(TAU * 12.5 * m.pos)
    d = (Y - shake) / half * 3.2 + much * ripple
    return np.clip(1 - np.abs(d - np.round(d)) * (2.6 + .1 * half), 0, 1) ** 2


def weight(q, m, pic):
    n, ago = since(WEIGHT, m.pos)
    n = max(0, n)
    strong = bass(m)[0]
    x = (m.bar - 44) * 16
    gap = lambda k: 27 - 1.75 * k  # noqa: E731
    half = gap(n - 1) + (gap(n) - gap(n - 1)) * float(S.snap(ago / .09, 3)) if n else 2 + 25 * float(S.snap(ago / .07, 3))
    shake = 1.1 * strong * sin(TAU * 12.5 * m.pos)
    if x >= 9.9:                                             # kick, snare, kick: it gives way
        half = 5 + 2 * hit(KICK, m, .05)
        shock(pic, m)
        hair(pic, 0, .9 * max(hit(SNARE, m, .06), hit(KICK, m, .06)), ICE)
        jaws(pic, half, .5 * hit(KICK, m, .08), 1)
        return
    s = R.Stone(R.RAW, R._turn(1, .12 * (R._lean[n][0])) @ R._turn(0, .46 * n + .20 * float(S.snap(ago / .1)) + .02 * sin(TAU * 12.5 * m.pos)), R.lamps(.6), (strong, .5), 0,
                plane=(n * 3 + 1, 1.3 * exp(-ago / .12)))
    s.tremble = 40 - 4 * m.pos % TAU + .9 * sin(TAU * 12.5 * m.pos)
    s.inner = [((0, 0, 0), .07, 1.2 * exp(-ago / .10), .5)]
    band = np.clip(half + .5 - np.abs(Y - shake), 0, 1)
    light = S.dark()
    body = gem(light, s, 1.30, (0, shake), 6, .8 + .7 * exp(-ago / .08), flat=max(.2, half / 32 * .92))
    # round it the held note: blue, in lines that tremble, tighter the less room there is
    lines, empty = veil(m, half, shake), 1 - body
    light += ((lines * .8 + .10) * empty * strong)[..., None] * VOLT + (lines * empty * strong * exp(-ago / .10) * .8)[..., None] * HOT
    pic += light * band[..., None]
    jaws(pic, half, 1.0 * strong * (.6 + .4 * exp(-ago / .12)), .3 * exp(-ago / .1), shake)
    if n == 0 and ago < .12:
        pic += exp(-ago / .04) * band[..., None] * ICE


def alive(s, m, much=1.0):
    """What is in the stone: a core that goes white with the kick, and the bass, a light that runs through it from end to end; a held note goes to and fro."""
    strong, high, old = bass(m)
    n = since(R.BASS_T, m.pos)[0]
    if len(s.n) > 30:                                        # the finished one: nothing is in it. The kick makes all its lamps flare up
        s.clear, s.fire, s.sharp, grow = 1, 1.0, .74, (m.bar - 117) / 39
        flare = .95 + .45 * hit(KICK, m, .10) + .30 * grow
        i, ago = since(SNARE, m.pos)                         # and with every snare the lamps change sides: what was white goes black, what was black goes white
        side = (1 if i % 2 else -1) * (1 - 2 * float(S.snap(ago / .11, 3)))
        s.lamps = [(R.direction(l[0] * side, l[1], l[2]), w, k * flare) for l, w, k in R.lamps(1, True)] + s.lamps[-1:]
        return s
    way, y = 1 if n % 2 else -1, .95 * (high - .5)
    if len(s.n) < 20 and s.lamps[0][2] < .5 and 69 <= m.bar < 85:
        s.lamps[:3] = R.lamps(.9)
    if len(s.n) < 20 and s.lamps[0][2] > .5:                 # the raw stone gets a small lamp more, for something to break up inside
        s.lamps.insert(3, (R.direction(.10, -.75, .62), .92, .85))
    s.inner = [((0, 0, 0), .05 + .10 * hit(KICK, m, .2), 1.5 * much * hit(KICK, m, .09), .9 * much * hit(KICK, m, .16))]
    if strong > .02:
        x = way * (-6.5 + 13 * float(S.snap(old / .75, 2))) if old < .55 else way * 5.2 * sin(2.6 * old)
        s.inner += [((x, y, .1), .10, .10 * strong, 1.5 * strong * much)]
    return s


# drop 1 on the screen, in pictures: (from bar, which, how near at its beginning and at its end, how many growth steps)
SHOTS = [(45, "stone", 1.30, .92, 5.5), (49, "stone", 1.15, 2.6, 5.5), (53, "stone", 1.35, 1.0, 5.5), (57, "inside", 1, 1, 0), (61, "stone", .50, .95, 5.5), (65, "land", 2.2, 2.8, 8.5),
         (69, "stone", 2.2, .95, 5.5), (73, "twin", 1.35, 1.35, 5.5), (81, "stone", .75, 2.4, 5.5), (85, "end", 1, 1, 0)]


class Walls:
    """The same planes, seen from a point inside. How near a wall is (one over its distance) goes up evenly across the picture, as the height of a plane does: so what draws a stone draws a room, too."""

    def __init__(self, stone, eye):
        k = 1 / (stone.c - stone.n @ eye)
        flat = np.stack([stone.n[:, 0] * k, stone.n[:, 1] * k, np.ones(len(k))], 1)
        size = np.sqrt((flat ** 2).sum(1))
        self.n, self.c = (flat / size[:, None]).astype(F), ((3 + stone.n[:, 2] * k) / size).astype(F)
        self.lamps = [(l, w, 1.0) for l, w, _ in stone.lamps]


LATE = [(117, 121, 1.30, .92), (121, 125, 1.0, 1.9), (125, 127, 1.15, .85), (133, 137, .80, 1.5), (137, 143, 1.35, .95)]      # the finished stone alone: from bar, to bar, how near


def cave(pic, m):
    """57-60: inside. We float in the stone, and it turns round us: walls of crystal that mirror each other, and what little of the world gets through."""
    s = alive(R.turning(m), m)
    s.dust = .14
    s.lamps = [(l, w, .62 * k) for l, w, k in s.lamps]
    eye = np.array([2.6 * sin(.55 * m.pos), .12 * sin(1.3 * m.pos), .1], F)
    k = hit(KICK, m, .10)                                    # the core is a small one here and well before us, or it would blind us
    s.inner[0] = ((eye[0] + (2.4 if since(KICK, m.pos)[0] % 2 else -2.1), .15, -.75), .035, 1.1 * k, .5 * k)
    s.inner[1:] = [(p, .05, i, .7 * b) for p, w, i, b in s.inner[1:]]
    x, y = PX * .30, PY * .42
    far = 1 / np.sqrt(1 + x * x + y * y)
    r, c = _places(H, W, 4, 2)
    f = far[r, c]
    pic += _spread(coloured(_through(s, None, x[0, c] * f, y[r, 0] * f, -f, 2, eye)), H, W, 4, 2)
    walls = Walls(s, eye)
    who, two, _, _, behind, _, met = _planes(walls, x, y)
    px, ways, lit, _ = _edges(walls, 1, met)
    pair = who * (len(walls.n) + 1) + two
    uneven = matter()[1].ravel().take((who * 7919 + int(14 * m.pos)) % (WIDE // 2) + (who * 37 % 128) * WIDE + _raster(slice(0, W), slice(0, H)))
    tone = np.clip(s.n[:, 1] * .8 - s.n[:, 2] * .3 + .25, .05, 1).astype(F)
    face = np.maximum(uneven, 0) * tone.take(who) * (.22 + .25 * bass(m)[0])
    _bevel(face, behind * px.take(pair) / .36, pair, True, PX * .5, PY * .5, ways, lit, uneven, 1.5 + 1.2 * hit(KICK, m, .09), .16)
    pic += shade(face, _ice)


def many(pic, m, kind, near, edges):
    """Rows of round stones. One or two of them are real, the others are the same turned over; but each has a white face of its own, with every snare and every eighth another one, and a spark of its own."""
    across, down, real = {"four": (4, 1, 1), "eight": (8, 1, 2), "wall": (16, 2, 2)}[kind]
    double = 2 if down == 2 else 1                           # small ones are drawn twice as large and then made smaller, for clean edges
    w, high, blow = W // across, bass(m)[1], since(SNARE, m.pos)
    h, tick = (32 if down == 2 else H), int(m.beat * 2)
    stones = []
    for i in range(real):
        s, big = alive(R.turning(m, .16 * i, i * 3), m), w * double
        canvas = np.zeros((H, W, 3), F)
        gem(canvas, s, near * double, (-256 + big / 2, 0), 0, edges, part=slice(0, big))
        faces = np.nonzero(s.n[1:17, 2] > .35)[0] + 1
        cells = [canvas[:, :big]] + [(s.who == f)[..., None].astype(F) for f in faces]
        if double == 2:
            cells = [(c[::2, ::2] + c[1::2, ::2] + c[::2, 1::2] + c[1::2, 1::2]) * .25 for c in cells]
        stones.append((cells[0], cells[1:]))
    grow = {"four": .92, "eight": 1.0, "wall": 1.2}[kind]
    snare, eighth = shade(np.float32([1.1 * exp(-blow[1] / .13)]), _hard) * grow, shade(np.float32([.8 * grow * exp(-(m.beat * 2 % 1) / .5)]), _hard) * grow
    both, flash = [], {}
    for own, faces in stones:                                # each of them with the blue of the bass, and without
        dry = own.copy()
        dry[..., 2] = np.minimum(dry[..., 2], 2.6 * dry[..., 1] + dry[..., 0])
        both.append((own * grow, dry * grow, faces))
    white = S.dice(3000 + 97 * blow[0], across * down), S.dice(5000 + 41 * tick, across * down)
    for i in range(across * down):
        col, row = i % across, i // across
        side = min(col, across - 1 - col)
        which = (side + row) % real
        wet, dry, faces = both[which]
        cell = wet if .4 < high < .6 or (side >= across / 4) == (high > .5) else dry         # low notes: the outer ones are blue, high ones: the inner ones
        for k, much in ((0, snare),) if i * 7 % 9 > 4 else ((0, snare), (1, eighth)):
            f = int(white[k][i] * len(faces))
            if (which, k, f) not in flash:
                flash[which, k, f] = faces[f] * much
            cell = cell + flash[which, k, f]
        turned = 1 if (side % 2 == 0) == (col < across / 2) else -1
        pic[h * row:h * row + h, w * col:w * col + w] = cell[::-1 if row or real == 1 and side % 2 else 1, ::turned]
    np.minimum(pic, 1, out=pic)
    for i, ago, v in zip(*m.recent("hat", .15)):
        a = S.dice(int(i) + 700, 12)
        for k in range(1 if kind == "four" else 2 if kind == "eight" else 3):
            star(pic, -256 + w * (int(a[k] * across) + .5 + .5 * (a[4 + k] - .5)), 44 * (a[8 + k] - .5), 1.2 + 1.4 * a[k - 1], a[k], (.6 + .5 * v) * exp(-ago / .05))


def groove(q, m, pic, rainbow=0.0):
    _, kind, near, k, *_ = R.phrase(m)
    kick, (n, snare), (j, old) = hit(KICK, m, .09), since(SNARE, m.pos), since(KICK, m.pos)
    turned, first = j + float(S.snap(old / .26, 5)), q.beat * .345 if q.beat < 1 else 9
    strong, high, _ = bass(m)
    edges, steps, at, name = 1 + .8 * kick, 0, (0, 0), "raw" if kind in ("raw", "twin") else "long"
    a, what, steps, more = 0, "stone", 0, {}
    if m.bar < 85:
        i = max(i for i, x in enumerate(SHOTS) if m.bar >= x[0] - 1e-6)
        a, what, one, two, steps = SHOTS[i]
        u = float(ease((m.bar - a) / (SHOTS[i + 1][0] - a)))
        near = one * (two / one) ** u
    elif kind == "long":
        i = max(i for i, x in enumerate(LATE) if m.bar >= x[0] - 1e-6)
        a, b, one, two = LATE[i]
        near = one * (two / one) ** float(ease((m.bar - a) / (b - a)))
    if what == "inside":
        cave(pic, m)
    elif kind == "twin":                                     # two grown together: the seam in the middle opens on the high note
        s = alive(R.turning(m), m)
        half = S.dark()
        body = gem(half, s, near, (-70 - 14 * float(ease(high, .5, .9)) * strong, 0), steps, edges, part=slice(0, 256))
        cast_out(half, m, np.pad(body, ((0, 0), (0, 256)), constant_values=1), .5 * strong, .30, turned, snare, n)
        pic += half
        pic[:, 256:] += half[:, 255::-1]
    elif kind in ("four", "eight", "wall"):                  # round ones side by side: four, then eight, and at last a wall of thirty-two
        many(pic, m, kind, near, edges)
    else:
        s = alive(R.turning(m), m)
        if what == "land":                                   # 65-68: so near that it is a country at night: terraces, and one low light that wanders over them
            s.turn = R._turn(1, .10 * sin(.4 * m.pos)) @ R._turn(0, .35 + .10 * m.pos)
            s.n = (R.RAW[:, :3] @ s.turn.T).astype(F)
            s.lamps = s.lamps[-1:]
            for i, f in enumerate(np.argsort(-s.n[:, 2])[:3]):                         # for each of the three faces before us, a lamp that is just about to be mirrored in it
                face = s.n[f]
                low = 2 * face[2] * face - R.rgb(0, 0, 1) + R.rgb(.34 * sin(.9 * m.pos + 2 * i), .34 * cos(.7 * m.pos + i), 0)
                s.lamps.insert(0, (R.direction(*low), .97, .85))
            more = dict(relief=.62, inside=.55)
        at = (0 if near < 1.2 else 18 * sin(.8 * m.pos) * min(1, near - 1.2), 0)
        body = gem(pic, s, near, at, steps, edges, **more)
        if name == "raw":
            cast_out(pic, m, body, .25 + .75 * strong, .35, turned, snare, n)
        else:
            rays(pic, m, body, at)
        sparkle(pic, m, name, s.turn, near, at)
    if first < .16:                                          # the jaws fly apart
        half = 5 + 260 * first
        pic *= (np.abs(Y) < half)[..., None]
        jaws(pic, half, 1.0, .8)


def wail(q, m, pic):
    i, ago = next(((i, m.pos - w[0]) for i, w in reversed(list(enumerate(R.WAILS))) if m.pos >= w[0] - 1e-3), (0, 0))
    a, b, hi, lo = R.WAILS[i]
    u = min(1.0, max(0.0, (m.pos - a) / (b - a)))
    late = m.bar > 100
    if m.pos < b:
        # the stone tips over and slides down, and comes back for the next
        fall = u ** 1.5
        way = 1 if i % 2 else -1
        turn = R._turn(2, way * .16 * fall) @ R._turn(1, way * (.15 + .3 * fall)) @ R._turn(0, .5 * i + 1.6 * fall + .39 * since(KICK, m.pos)[0])
        j, snare = since(SNARE, m.pos)
        s = R.Stone(R.LONG if late else R.RAW, turn, R.lamps(.45 * (1 - .5 * u)), (bass(m)[0], hi + (lo - hi) * u), float(late), plane=(j * 5, 1.2 * exp(-snare / .11)))
        alive(s, m)
        if not late:
            s.inner[1:] = [((way * (-5 + 10 * u), .5 - u, 0), .10, .10, 1.1)]
        at = (way * 90 * fall, 20 - 62 * fall)
        body = gem(pic, s, 1.35, at, 0 if late else 5.5, 1 + hit(KICK, m, .09))
        if late:
            rays(pic, m, body, at, .8)
        else:
            cast_out(pic, m, body, .8, .3, .6 * i + 2 * fall, snare, j)
        sparkle(pic, m, "long" if late else "raw", turn, 1.35, at, .8)
    else:                                                    # the hole: a glint, where the high note is
        x = m.pos - b
        d = np.abs(Y) * 1.0 + np.abs(X) * .06 * (1 + 8 * x)
        paint(pic, np.exp(-d / 1.5) * float(ease(x, 0, .04)) * exp(-x / .22), ICE)


def bare(q, m, pic):
    late = m.bar > 150
    fade = 1 - .55 * q.u
    s = R.turning(m)
    alive(s, m, 1.3)
    s.lamps = [(l, w, k * (.03 + 1.1 * hit(KICK, m, .15) + .55 * hit(SNARE, m, .10))) for l, w, k in R.lamps()] + s.lamps[-1:]
    s.dust = .22 * hit(KICK, m, .16)
    near = R.phrase(m)[2]
    body = gem(pic, s, near, (0, 0), 0 if late else 5.5, 1.6 if late else 1.2, fade)
    n, snare = since(SNARE, m.pos)
    if late:
        rays(pic, m, body, (0, 0), .8 * fade, True)
    else:
        cast_out(pic, m, body, .25 * hit(KICK, m, .2), .4 * fade * hit(KICK, m, .2) + .3 * fade * exp(-snare / .2), since(KICK, m.pos)[0] + float(S.snap(since(KICK, m.pos)[1] / .26, 5)), snare, n)
    sparkle(pic, m, "long" if late else "raw", s.turn, near, (0, 0), .8 * fade)


def clear(q, m, pic):
    s, body = lit_from_inside(m, pic, 1.25, 1 - .25 * q.u)
    cast_out(pic, m, body, .12, (.08 + .22 * voice(m)) * (1 - .25 * q.u), .05 * m.pos)


def lit_from_inside(m, pic, near, light, part=None):
    """The clear stone in the middle of the song: the voice is a lamp that walks about in it, through its veils."""
    s, v = R.still(m), voice(m)
    a = .55 * m.pos
    s.inner = [((4.2 * sin(a), .45 * cos(.8 * a), .3 * sin(1.7 * a)), .05 + .10 * v, 1.5 * v ** 1.2, .55 * v), ((-3.4 * sin(.7 * a + 1), -.3, 0), .10, 0, .28)]
    s.lamps = [(l, w, k * .55) for l, w, k in s.lamps]
    s.dust = .05 + .30 * v
    return s, gem(pic, s, near, (0, 0), 5.5, .9, light, part=part)


def closing(q, m, pic):
    cover = float(ease(m.bar, 97, 103.5))
    in_sight = 262 * (1 - cover) + 20
    if cover < .97:
        lit_from_inside(m, pic, 1.25, .75, part=slice(max(0, int(256 - in_sight)) // 2 * 2, min(W, int(256 + in_sight) // 2 * 2)))
    # the black comes from both sides, with a chipped edge
    edge = 262 * (1 - cover) - 30 * float(ease(cover, .75, 1)) + 24 * (S.noise(X * 0 + 3, Y / 7, .3 * m.pos, 51) - .5) + 10 * (S.noise(X / 9, Y / 4, 0, 52) - .5)
    skin = np.clip((np.abs(X) - edge) / 2 + .5, 0, 1)
    dark = S.dark()
    strata(dark, m, 1.0, 2.2 * voice(m) ** 1.3 + .15, 1.0 * m.level("sub") * cover, slide=500, beat=m.bar >= 100,
           look=50 * max(0, (m.bar - 104.1) / .9) ** 1.5 if m.bar > 104.1 else 0)
    pic *= (1 - skin)[..., None]
    pic += dark * skin[..., None]
    paint(pic, np.clip(1.3 - np.abs(np.abs(X) - edge), 0, 1) * .5 * (cover > 0) * (cover < 1), HOT)


def cut(q, m, pic):
    s, n, ago = R.cutting(m)
    strong = bass(m)[0]
    near = .88 + .030 * max(0, n)
    s.inner = [((0, 0, 0), .10, 1.1 * exp(-ago / .10), .35 * strong)]
    s.clear, s.sharp = {11: .35, 12: .7, 13: 1, 14: 1}.get(n, 0), .74                  # with the last three blows it clears
    body = gem(pic, s, near, (0, 1.0 * strong * sin(TAU * 12.5 * m.pos)), 0, .8 + .9 * exp(-ago / .08))
    lines = veil(m, 32, 0, .5) * (1 - body) * strong
    paint(pic, lines * .9 + .06 * (1 - body) * strong, VOLT)
    paint(pic, lines * exp(-ago / .10) * .9, HOT)
    # the blade: a straight line from edge to edge, another way each time; then dust
    lean = (S.dice(n + 40, 2) - .5) * [1.4, 160]
    if ago < .30 and n >= 0:
        d = np.abs(Y - lean[0] * .35 * (X - lean[1]) * (1 if n % 3 else .12))
        run = -300 + 640 * min(1.0, ago / .06)
        paint(pic, np.clip(1.6 - d * .8, 0, 1) * (X < run) * exp(-ago / .055), ICE)
        pic += S.tint(S.sparks(ago, 46, 300 + n, lean[1], 0, 420, 90, 160, 260, .30, 1.0, .02, 120), ICE) * .8
    if n == 0 and ago < .12:
        pic += exp(-ago / .035) * ICE * .9


def finished(q, m, pic):
    x = (m.bar - 120) * 16
    if 1.5 <= x < 9.6:                                       # the hole
        k = voice(m)
        s = R.Stone(R.LONG, R._turn(1, .05) @ R._turn(0, .2 + .1 * m.pos), [(R.KEY, .86, 0.0)])
        s.dust = 0
        gem(pic, s, 1.3, bounces=1, outline=.24 + .7 * hit(SNARE, m, .08) * (x > 3.9))
        paint(pic, np.exp(-(np.abs(Y - 11) + .09 * np.abs(X + 96)) / 1.6) * (.25 + .9 * k), ICE)
        return
    groove(q, m, pic, 1.0)


def afterglow(q, m, pic):
    """The stone in the dark, red from inside, and slowly out of breath."""
    first = m.pos - when(161)
    k = R.glow_left(m)
    turn = R._turn(1, .10 * sin(.3 * m.pos)) @ R._turn(0, .35 + .05 * m.pos)
    if first < .5:
        gem(pic, R.Stone(R.LONG, turn, R.lamps(1.6 * exp(-first / .12)), (0, .5), 1.0), 1.3, edges=.8, light=1)
        return
    if k > .01:
        light = S.dark()
        s = R.Stone(R.LONG, turn, [(R.direction(.1, .2, -1), .82, .4), (R.direction(-.5, -.4, .7), .80, .5), (R.direction(.6, .5, .5), .80, .45), (R.direction(.0, -.8, -.4), .84, .4)], (0, .5), 0.0)
        s.inner = [((2.5 * sin(.5 * m.pos), .3 * cos(.7 * m.pos), 0), .30, .9, 0), ((-3.2 * sin(.4 * m.pos + 1), -.2, 0), .16, .7, 0)]
        s.dust = .3
        gem(light, s, 1.3, edges=.8)
        slow = S.noise(X / 74 + .12 * m.pos, Y / 30, .22 * m.pos, 71)
        lit = np.minimum(light[..., 2] * 1.1, 1) * (.25 + 1.1 * slow) * (.25 + .75 * np.exp(-(X / 170) ** 2)) * k
        pic += lit[..., None] * EMBER + (np.clip(lit - .42, 0, 1) * 1.1)[..., None] * R.rgb(1, .24, .03)


SCENES = {R.blast: blast, R.layers: layers, R.alone: alone, R.press: press, R.line: line, R.weight: weight, R.groove: groove, R.wail: wail, R.bare: bare, R.clear: clear,
          R.closing: closing, R.cut: cut, R.finished: finished, R.afterglow: afterglow}

matter()                     # when the shows are loaded, not in the middle of the song
