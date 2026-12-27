"""A sketch: what a Pepper's ghost over the booth could show while "Ignition" plays. Only the visualizer draws it (key P).

The ghost has no edge and no black: what isn't lit isn't there. So it shows things, not pictures: fire that stands on the
booth, a star that turns in front of the DJ, sparks that circle around them. Same clock, same notes and same colours as the show.
draw(pos) gives linear light (32, 512, 3), row 0 on top, as the crowd sees it.
"""
from __future__ import annotations

from math import cos, exp, pi, sin

import numpy as np

from .. import screen as S
from ..screen import X
from . import ignition as I
from .ignition import AIR, GAS, GLARE, GOLD, HEAT, ICE, MAGENTA, PLASMA, SIGNAL, T, dye, ease, hits, since, soft

H = 32                                                     # low: a pane at 45 degrees is as deep as it is high
MINE = slice(32 - H // 2, 32 + H // 2)                     # S draws for the big screen: these rows are ours
Y = S.Y[MINE]
XX, UP = X[0], (Y + H / 2) / H                               # UP: 0 at the booth .. 1 at the top of the glass
RNG = np.random.default_rng(11)
SPARK = RNG.random((90, 4)).astype(np.float32)
JETS = np.linspace(-234, 234, 13)
CLUSTER = {1: (0,), 2: (-120, 120), 3: (-170, 0, 170), 5: (-216, -108, 0, 108, 216)}


def noise(x, y, z=0.0, seed=0):
    """S.noise for a piece of the picture of any size."""
    k = int(np.floor(z))
    f = z - k
    f, cells = f * f * (3 - 2 * f), S.dice(77 + seed, 16, 64, 64)
    grid = (cells[k % 16] * (1 - f) + cells[(k + 1) % 16] * f).ravel()
    x, y = np.broadcast_arrays(np.asarray(x, np.float32), np.asarray(y, np.float32))
    i, j = np.floor(x), np.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    i, j = i.astype(np.int32) & 63, j.astype(np.int32) & 63
    i1, j0, j1 = (i + 1) & 63, j * 64, ((j + 1) & 63) * 64
    top, low = grid.take(j0 + i) * (1 - u) + grid.take(j0 + i1) * u, grid.take(j1 + i) * (1 - u) + grid.take(j1 + i1) * u
    return top * (1 - v) + low * v


def light(img, field, fire):
    np.maximum(img, dye(field, fire), out=img)


def wall(img, m, high, fire, lean=0.0, power=1.0, fine=1.0):
    """Fire on the booth. high: 0..1 of the glass, for each column. Tongues rise, tear off and curl; it is hottest at its foot."""
    x, t = X + lean * 32 * UP * UP, m.pos
    slow = noise(x / 25, UP * 1.5 - t * 1.9, t * .5, 3)
    n = .62 * noise(x / (13 * fine) + 1.3 * slow, UP * 2.6 - t * 3.6, t * .9, 5) + .38 * noise(x / (6 * fine), UP * 5.2 - t * 6.4, t * 1.3, 8)
    tongue = noise(x / 19 - UP * .8, t * 1.6, t * .3, 12)          # single tongues, with the dark between them
    h = np.maximum(high, .02) * (.42 + 1.0 * soft((tongue - .18) * 1.5))
    u = UP / h
    f = 1.10 - 1.12 * u ** .75 + (n - .5) * 1.5 * np.minimum(1, .25 + u) + .16 * (slow - .5)
    light(img, np.clip(f, 0, 1.22) * soft(h * 5) * power * np.clip((1.02 - UP) * 4, 0, 1), fire)


def jet(img, m, x0, high, fire, wide=8.0, seed=0.0):
    """One burner: a blue cone with a bright core, that trembles."""
    if high < .02:
        return
    a, b = max(0, int(x0 + 256 - 4 * wide)), min(512, int(x0 + 256 + 4 * wide))
    x, up = X[:, a:b] - x0, UP
    u = up / high
    x = x + 3 * u * (noise(up * 5 - m.pos * 5, m.pos * 1.5 + seed, 0, 4) - .5) * 2
    r = np.abs(x) / (wide * (.35 + .75 * np.sqrt(np.clip(u, 0, 1)) * np.clip(1.15 - u, 0, 1) * 1.6) + .5)
    f = np.clip(1.25 - .75 * r - .55 * u ** 2, 0, 1.3) * np.clip((1.08 - u) * 5, 0, 1)
    np.maximum(img[:, a:b], dye(f, fire), out=img[:, a:b])


def star(img, m, x0, y0, R, fire, power=1.0, corona=.8, speed=.35, lit=None):
    """A ball of fire that turns, with the light of its edge. lit: (x, y, z) of a lamp: then it is a planet instead."""
    if R < 1 or power < .02:
        return
    a, b = max(0, int(x0 + 256 - 3.2 * R)), min(512, int(x0 + 256 + 3.2 * R))
    if b - a < 4:
        return
    x, y = (X[:, a:b] - x0) / R, (Y - y0) / R
    r = np.sqrt(x * x + y * y)
    z = np.sqrt(np.clip(1 - r * r, 0, 1))
    lon = np.arctan2(x, np.maximum(z, 1e-3)) + m.pos * speed
    t = m.pos
    n = .6 * noise(lon * 2.6, y * 2.6, t * .35, 2) + .4 * noise(lon * 6.5 + 2 * y, y * 6.5, t * .7, 9)
    inside = np.clip((1 - r) * R * .7, 0, 1)
    if lit is None:
        f = (.55 + 1.7 * (n - .36)) * (.62 + .38 * z) + .5 * np.exp(-z / .2)
    else:
        day = np.clip(x * lit[0] + y * lit[1] + z * lit[2] + .08, 0, 1)
        f = (.18 + 1.1 * soft((n - .42) * 3.2)) * day + .75 * np.exp(-z / .17) * np.clip(day + .22, 0, 1)
    img[:, a:b] *= 1 - inside[..., None]
    out = np.zeros(r.shape + (3,), np.float32)
    ang = np.arctan2(y, x)
    ray = .55 + .9 * noise(np.cos(ang) * 2.4 + 9, np.sin(ang) * 2.4 + 9, t * 1.1, 6)
    halo = np.exp(-np.clip(r - 1, 0, 9) / (.30 * ray)) * corona * (1 - inside)
    light(out, np.maximum(np.clip(f, 0, 1.28) * inside, np.clip(halo, 0, 1) * .82) * power, fire)
    np.maximum(img[:, a:b], out, out=img[:, a:b])


def orbit(img, m, n=60, rx=236.0, ry=8.5, tilt=.035, speed=.9, color=ICE, power=1.0, tail=10, size=1.15):
    """Sparks that circle around the DJ: in front they are big and bright, behind them small and dim."""
    for ring, (dy, tip, way) in enumerate(((0, tilt, 1), (1, -tilt, -1))):
        s = SPARK[ring::2][:n // 2]
        for k in range(tail):
            w = 2 * pi * s[:, 0] + way * speed * (m.pos - k * .0085) * (.8 + .4 * s[:, 1])
            front = .5 - .5 * np.sin(w)
            x = rx * np.cos(w) * (.92 + .12 * s[:, 2])
            y = ry * np.sin(w) + dy + x * tip + (s[:, 3] - .5) * 3
            dot = S.dots(x, y, (.12 + .95 * front ** 1.5) * power * (1 - k / tail) ** 1.4, size * (.7 + .7 * front.mean()))
            img += dot[MINE, :, None] * (color if ring == 0 else SIGNAL * .6 + color * .4)


def sparks(img, a, x0, color=GOLD, seed=0, n=70, speed=250.0):
    if 0 <= a < .7:
        img += (S.sparks(a, n, seed, x0, -15, speed * .62, 90, 78, 230, .7, 1.05) * 1.4)[MINE, :, None] * color


def words(img, m, y=0.0, wide=150):
    """A syllable: a line of light that hangs in the air and trembles."""
    i, a = since(m, I.TALK)
    if a < .32:
        k = exp(-(a / .16) ** 2)
        d = np.abs(Y - y - 6 * k * np.sin(XX / 11 + m.pos * 40) * np.clip(1 - (XX / wide) ** 2, 0, 1))
        img += ((np.exp(-d / 1.3) + .4 * np.exp(-d / 6)) * k * np.clip((wide - np.abs(XX)) / 40, 0, 1))[..., None] * SIGNAL * 1.4


def draw(pos: float) -> np.ndarray:
    img = np.zeros((H, 512, 3), np.float32)
    if pos < 0 or pos > T.seconds:
        return img
    m = T.at(pos)
    if I.hole(m):
        return img
    b, (kick, snare) = m.bar, hits(m)
    k, s = exp(-kick / .16), exp(-snare / .10)
    cut, n, u = I.stutter(m)
    side = 1 if n % 2 else -1
    pump = .52 + .46 * k
    snares = since(m, I.SNARES)[0]
    if b < 9:                                              # the burners catch, one after the other, from the middle out
        lit = 1 + 1.6 * (b - 1)
        for i in np.argsort(np.abs(JETS)):
            order = int(np.argsort(np.argsort(np.abs(JETS)))[i])
            on = ease(lit - order, 0, .25)
            jet(img, m, JETS[i], on * (.52 + .22 * ease(b, 5, 9) + .14 * s + .05 * sin(m.pos * 9 + i)), GAS, 7.5, i)
        sparks(img, snare, JETS[snares * 5 % 13], seed=snares)
    elif b < 12.5:                                         # they grow together to one fire, and are squeezed to a wire
        g, q = ease(b, 9, 11.4), ease(b, 11.7, 12.45)
        wall(img, m, (.28 + .62 * g + .10 * k) * (1 - .93 * q) * (1 - .35 * (np.abs(XX) / 256) ** 2 * (1 - g)), GAS)
        d = np.abs(Y + 12 - 12 * q)
        img += (np.exp(-d / 1.6) * q)[..., None] * GLARE
    elif b < 13:
        words(img, m)
    elif b < 17.5:                                         # DROP 1
        if cut is not None:
            wall(img, m, np.where(XX * side > 0, .95, .06), GAS)
        else:
            wall(img, m, pump * (.72 + .28 * np.cos(XX / 256 * pi * .5)), GAS)
            jet(img, m, 0, .7 + .4 * k, GAS, 19)
        sparks(img, snare, 0, MAGENTA * .7 + GOLD * .5, snares, 90, 330)
    elif b < 18.75:                                        # weightless
        for j, (x, y, R) in enumerate(((-190, 2, 8), (-88, -2, 10), (6, 1, 12), (104, 3, 9), (196, -2, 7))):
            star(img, m, x + 14 * sin(m.pos * .9 + j), y + 2 * sin(m.pos * 1.3 + 2 * j), R, PLASMA, speed=.9)
    elif b < 23:
        way = 1 if int(b) % 2 else -1
        if cut is not None:
            wall(img, m, np.where(XX * side > 0, .95, .06), GAS)
        else:
            wall(img, m, pump * (.45 + .55 * soft(.5 + way * XX / 380)), GAS, lean=-way)
        sparks(img, snare, 120 * way, MAGENTA * .7 + GOLD * .5, snares, 80, 300)
    elif b < 25:                                           # the stage falls away: the fire goes out to both ends
        g = (b - 23) / 2
        wall(img, m, .8 * (1 - g) * soft((np.abs(XX) - 250 * g) / 60 + .3), PLASMA)
        star(img, m, 0, -3 + 5 * g, 6 + 5 * g, AIR, .9 * ease(g, 0, .3))
    elif b < 28:                                           # two fires, and the DJ between them
        wall(img, m, pump * 1.05 * soft((np.abs(XX) - 95) / 90), PLASMA)
        sparks(img, snare, 180 * (1 if snares % 2 else -1), GOLD, snares, 80, 320)
    elif b < 33:                                           # nothing but sparks around the DJ
        orbit(img, m, power=ease(b, 28, 29.5) * (.8 + .5 * k))
    elif b < 37:                                           # the sun
        g = ease(b, 33, 34)
        orbit(img, m, 40, color=GOLD, power=.7)
        star(img, m, 0, 0, 12 * g + 1.5 * k, HEAT, .75 + .35 * k, .9)
    elif b < 41:                                           # a planet at night, thunderstorms on it
        w = m.pos * .35
        flash = .0 + max(0.0, sin(m.pos * 23) * sin(m.pos * 7.3)) ** 6
        star(img, m, 0, 0, 13.5, AIR, .85, .5, lit=(cos(w), .25, sin(w) * .6 + .2 + 1.2 * flash))
        orbit(img, m, 30, power=.6)
    elif b < 45:                                           # one, two, three, five engines
        many = (1, 2, 3, 5)[min(3, int(b - 41))]
        for j, x in enumerate(CLUSTER[many]):
            jet(img, m, x, .68 + .32 * k + .1 * (b - 41) / 4, PLASMA, 15, j)
        sparks(img, snare, CLUSTER[many][snares % many], GOLD, snares, 60, 300)
    elif b < 48:
        words(img, m)
        if b >= 46:                                        # it lights, and fails
            wall(img, m, .75 * exp(-(b - 46) * 3.2) + .55 * exp(-max(0, b - 47) * 5) * (b >= 47), PLASMA)
    elif b < 56:                                           # DROP 2
        if cut is not None:
            wall(img, m, np.where(np.abs(XX - side * 128) < 122, 1.05, .05), PLASMA, fine=.8)
            star(img, m, side * 128, 2, 9, HEAT, 1.0)
        else:
            wall(img, m, pump * 1.1, PLASMA, lean=.6 * sin(m.pos * 1.7))
            star(img, m, 0, 1, 9 + 4 * k, HEAT, 1.0, 1.1)
        sparks(img, snare, 200 * (1 if snares % 2 else -1), GOLD, snares, 90, 340)
    elif b < 58:                                           # weightless: the planet comes up behind the glass
        star(img, m, 0, -44 + 24 * ease(b, 56, 57.2), 30, AIR, 1, .5, .12, lit=(.45, .75, .35))
        orbit(img, m, 40, power=.9)
        words(img, m, 9, 120)
    elif b < 64:                                           # falling: a stone that burns, and its tail
        g = -1 if int(b) % 2 else 1
        x0 = 150 * g if cut is None else 170 * side
        away = np.clip((XX - x0) * -np.sign(x0) / 330, 0, 1)
        wall(img, m, (.35 + .75 * (1 - away) ** 1.5) * (.6 + .5 * k), HEAT, lean=1.7 * np.sign(x0))
        star(img, m, x0, 0, 10 + 3 * k, HEAT, 1.1, 1.2, 1.5)
        sparks(img, snare, x0, GOLD, snares, 90, 360)
    elif b < 66:                                           # everything
        wall(img, m, .75 + .4 * k, HEAT, lean=1.2 * sin(m.pos * 2.6))
        star(img, m, 90 * sin(m.pos * 2.6), 1, 12 + 3 * k, HEAT, 1.15, 1.4, 1.2)
        orbit(img, m, 60, color=GOLD, power=1.1, speed=2.4)
    elif b < 68.5:                                         # a glow that swings, lower and lower
        g = (b - 66) / 2.5
        star(img, m, 120 * (1 - .6 * g) * sin(m.pos * 2.6), 3 - 10 * g, 8 * (1 - .5 * g), HEAT, 1 - .6 * g, 1.2)
    else:                                                  # a small light climbs away
        g = min(1.0, (m.pos - T.time(68.5)) / 5)
        star(img, m, 60 * g, -12 + 25 * g, 3.2 - 2 * g, AIR, 1 - g, 1.6)
    img *= soft((256 - np.abs(XX)) / 26)[None, :, None]    # no hard edge at its ends: it would give the glass away
    return np.clip(np.nan_to_num(img), 0, 1)
