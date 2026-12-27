"""What the LED screen shows while "Ignition" plays: the window of the capsule, and in it the only instrument that is still on: one line.

Nobody has to read it, there is no scale and no number on it. It draws the tone that goes through the whole song. Its pen stands in the
middle; what it wrote runs out to both sides, so a note that climbs is a peak that opens and a note that falls is a valley, and you see the last second
of the sound at once. The line is, one after the other,

    a glow wire that gets longer every time the whistle goes up            0:00
    the sinking bass, and then the core of the flame, squeezed to a wire   0:11
    a mouth, whenever somebody talks: it opens, and what is said is light  0:30
    what is left when the fire is torn away: the siren, step by step down  0:59
    five wires, five engines                                               1:47
    the edge of the planet                                                 2:27
    the one thing that gets through when we fall and everything burns      2:32
    a rope that swings, and that is when the whole room swings with it     2:51
    and at last just a tone: one long line, and two short ones             3:04

Around it is what is outside the glass: the same flames as overhead (the same functions of the same clock), seen from the side: the nozzle is in the
middle, and what runs off the screen at its ends arrives on the ceiling. The scenes have the names of those in ignition.py; x is -256 .. 256, the
crowd's right is +, as on the ceiling.
"""
from __future__ import annotations

from math import cos, exp, pi, sin

import numpy as np

from .. import screen as S
from ..screen import H, W, X, Y
from . import ignition as I
from .ignition import (AIR, BLUE, CURTAINS, GAS, GLARE, GOLD, HEAT, ICE, MAGENTA, PLASMA, SIGNAL, STARS, T, VIOLET, beat_, chop, chopped, comb, dye, ease, hits, line_at, put, recent, rungs, side_of, since, soft,
                       stutter)

BLACK = np.zeros(3, np.float32)
XX = X[0]                                                  # (512,)
OUT = np.abs(X) / 34.0 - .5                                # the strip that is lit at the same time as this column: 0 in the middle, 7 at the ends
UP = Y / 32.0                                              # -1..1, as w on the ceiling
GLASS = S.fill(S.box(0, 0, 510, 62, round=26), 2)          # the window: only what is outside is cut by it
SEED = np.random.default_rng(7).random((64, 4))


# ── the instrument ────────────────────────────────────────────────────────────────────────

def pen(m, line, low, high, speed=330.0, top=26.0, first=9.0):
    """(height in pixels, sounding) for every column: the middle is now, the ends are half a second ago and more. first: seconds since it began to write."""
    p, on = line_at(m, line, low, high, np.minimum(np.abs(XX) / speed, max(0.0, first)))
    if 0 < on.sum() < W:
        i = np.flatnonzero(on)
        p = np.interp(np.arange(W), i, p[i])               # where it is silent it goes on straight, unseen
    c = np.cumsum(np.pad(on, 7, mode="edge"))
    return -top + 2 * top * p, (c[14:] - c[:-14])[:W] / 14 * (on > 0)          # its ends are not cut off with a knife


def away(y):
    """How far every pixel is from a curve y(x), also where it is steep."""
    y = np.broadcast_to(np.asarray(y, np.float32), (W,))
    s = np.gradient(y)
    return np.abs(Y - y[None]) / np.sqrt(1 + s * s)[None]


def air(color):
    """What a bright line lights around itself: never white, that would be grey."""
    return BLUE if min(color) > .4 else color


def stroke(img, y, color, on=1.0, wide=5.0, gap=0.0, core=None, halo=.35, light=1.0, around=None):
    """Draws the line. gap: how far the fire keeps away from it. core: a brighter colour in its middle. around: the colour of the air at it."""
    d = away(y)
    if gap:
        put(img, S.fill(d - wide / 2 - gap, 3) * on * min(1.0, 3 * light), BLACK)
    if halo:
        x = np.maximum(d - wide / 2, 0)
        put(img, np.exp(-x / 5) * np.clip((18 - x) / 8, 0, 1) * halo * on * light, air(color) if around is None else around)
    put(img, S.fill(d - wide / 2, 1.5) * on * light, color)
    if core is not None:
        put(img, S.fill(d - wide / 4, 1.5) * on * light, core)


def siren(m, img, low=480, high=1200, color=GLARE, wide=5.0, gap=6.0, speed=260.0, span=300.0, halo=.4, light=1.0, around=None):
    y, on = pen(m, I.SIREN, low, high, speed)
    if on.any():
        stroke(img, y, color, on * np.clip((span - np.abs(XX)) / 45, 0, 1), wide, gap, halo=halo, light=light, around=around)


STRINGS = np.array((-1, -.5, 0, .5, 1), np.float32)


def mouth(img, open_, wide, color, y=0.0, x=0.0, lips=ICE, light=1.0, pos=0.0):
    """Somebody talks: the line opens. It splits into five strings that are torn apart and tremble, as vocal cords do. open_ in pixels, wide from the middle to the end."""
    if light < .02 or wide < 2:
        return
    u = np.clip(1 - ((XX - x) / wide) ** 2, 0, 1)
    tremble = .72 + .28 * np.sin((XX - x) / 13 - pos * 37) * np.sin((XX - x) / 31 + pos * 23)
    lip = max(0.0, open_) * u ** .8 * tremble
    s = np.gradient(lip)
    there = np.clip((wide - np.abs(XX - x)) / 14, 0, 1)
    d = np.abs((Y - y)[..., None] - lip[None, :, None] * STRINGS) / np.sqrt(1 + (s[:, None] * STRINGS) ** 2)[None]
    outer, inner = np.minimum(d[..., 0], d[..., 4]), np.minimum(np.minimum(d[..., 1], d[..., 3]), d[..., 2])
    glow = np.minimum(outer, inner)
    put(img, np.exp(-glow / 4) * np.clip((16 - glow) / 8, 0, 1) * .55 * light * there, color)
    put(img, S.fill(inner - 1.4, 1.5) * light * there, color)
    put(img, S.fill(outer - 1.9, 1.5) * light * there, lips)


def talk(m, img, table=None, wide=150.0, most=22.0, color=SIGNAL, y=0.0, lips=ICE, light=1.0, hold=.30, least=0.0):
    """The strings are plucked by every syllable of the table; between them they fall shut to one line, and that is gone."""
    i, a = since(m, I.TALK if table is None else table)
    if a < hold:
        k = max(least, (1 - exp(-(a + .02) / .02)) * exp(-(a / hold) ** 2 * 1.4)) * (.8 + .2 * SEED[i % 64][0])
        mouth(img, most * k, wide * (.55 + .45 * k), color, y, 0, lips, light * min(1.0, 3 * (1 - a / hold)), m.pos)


# ── what is outside ───────────────────────────────────────────────────────────────────────

def flame(m, r, fire=GAS, kick=99.0, snare=99.0, width=.5, cell=2.7, other=None, mix=0.0, row=OUT, y=0.0, stutters=True, **kw):
    """The flame from the side: the nozzle is in the middle, the knots stand on both sides of it, the kick is pushed out to both ends. Returns the picture."""
    if stutters:
        cut, core, _ = chopped(m, r, row)
        kw = {"cut": cut, "core": core} | kw
    w = UP - np.asarray(y, np.float32) / 32
    h, rim = I.plume(m, width, cell, kick=kick, row=row, w=w, **kw)
    img = dye(h, fire, other, mix)
    if snare < .4:                                         # the rim comes loose and leaves over the edge
        x = rim - 1.5 * snare / .32
        k = exp(-(snare / .2) ** 2)
        put(img, np.exp(-((x + .10) / .12) ** 2) * k, MAGENTA)
        put(img, np.exp(-(x / .06) ** 2) * k, GOLD)
    return img


def fire(m, kick, snare, colors=PLASMA, other=None, mix=0.0, cx=0.0, rims=.0, wide=.85, power=1.0, **kw):
    """Inside the fire: the glass is full of it. The same shock waves as overhead run from the middle to the ends (back=True: from the ends to the middle)."""
    x = X - cx * 150
    h = I.shock(m, kick, row=np.abs(x) / 34 - .5, w=UP * wide, **kw) * comb(m, OUT, UP)
    h = h * (.62 + .38 * soft(np.abs(x) / 150)) * power    # a little darker where the line is
    img = dye(h, colors, other, mix)
    hot = exp(-snare / .18)
    edge = np.abs(UP) - 1 + rims + .05 * np.sin(X / 23 + m.pos * 5) + .03 * np.sin(X / 9 - m.pos * 8)
    put(img, soft(edge / .2 + .2 + .9 * hot) * (hot if colors is not HEAT else .75 + .25 * hot), MAGENTA)
    if colors is HEAT:
        put(img, soft((edge - .5 * rims) / .12 + .3 * hot) * (.8 + .2 * hot), GOLD)
    what, n, _ = stutter(m)
    if what:                                               # gold teeth along the edge, as along the walls overhead
        place = OUT * 1.5 + .5
        tongue = 1 - 2 * np.abs(place - np.floor(place) - .5)
        on = rungs(-n if kw.get("back") else n, OUT * 1.5, 2, 0)
        reach = np.abs(UP) - 1.04 + .66 * tongue ** 1.6
        put(img, on * soft(reach / .16 + .5), MAGENTA if colors is HEAT else BLUE)
        put(img, on * soft((reach - .14) / .12), GOLD if colors is HEAT else ICE)
    return img * GLASS[..., None]


def sky(img, roll=0.0, gain=1.0, tilt=0.0):
    """A few hard stars."""
    for n, (s, x, b) in enumerate(STARS):
        a = ((x + roll + 1.05) % 2.1 - 1.05) * 256
        y = (s - 3.5) * 7.5 + a * tilt
        i, j = int(a + W / 2), int(H / 2 - y)
        if 1 <= i < W - 2 and 1 <= j < H - 2:
            img[j - 1:j + 1, i - 1:i + 1] = np.maximum(img[j - 1:j + 1, i - 1:i + 1], ICE * (b * gain))


def disc(x, y, radius):
    """rho: 1 at the edge of a round thing."""
    return np.hypot(X - x, Y - y) / radius


def floating(rho):
    return soft((1.5 - rho) * 1.3) * (.40 + .55 * np.exp(-((rho - .75) / .32) ** 2))


def blast(img, a, color=GLARE, colors=PLASMA, fall=.10):
    """A fireball seen through the window."""
    if 0 <= a < .32:
        rho = np.hypot(X / 2.2, Y) / (14 + 420 * a)
        k = 1 - ease(a, .12, .32)
        np.maximum(img, dye(np.exp(-np.maximum(rho - .6, 0) / .25) * exp(-a / fall) * 1.4 * k, colors), out=img)
        put(img, np.exp(-((rho - 1) / .10) ** 2) * exp(-a / fall) * k, color * exp(-a / .05) + (MAGENTA if colors is HEAT else VIOLET + .4 * BLUE) * (1 - exp(-a / .05)))


def limb(img, y, colors=AIR, day=1.0, sag=2600.0, tilt=0.0, light=1.0, wide=4.0, line=GLARE):
    """The planet: the line, bent. Below it ground, above it a breath of air."""
    edge = y - XX ** 2 / sag + XX * tilt
    s = edge[None] - Y                                     # > 0: ground
    h = np.where(s < 0, np.exp(s / 7) * .75, (.25 + .38 * np.exp(-s / 14)) * (.85 + .15 * np.sin(X / 30 + 2 * np.sin(Y / 9 + X / 50)))) * day
    np.maximum(img, dye(h * light, colors), out=img)
    put(img, S.fill(np.abs(s) - wide / 2, 1.5) * light, line)
    return s


def white(img, a, gain=1.0, fall=.06, color=GLARE):
    k = gain * exp(-a / fall) if a >= 0 else 0
    if k > .02:
        color = color * k ** .5 + VIOLET * .6 * (1 - k ** .5)
        img *= 1 - k
        img += k * color


# ══ 1. on the pad ═════════════════════════════════════════════════════════════════════════

def _licks(m, img):
    """The valves, seen from the front: a tongue of gas at the lower edge, on the side where the pipe overhead is open."""
    i = int(np.searchsorted(I.VALVES[:, 0], m.beat + 1e-4, "right"))
    for b, long, side in I.VALVES[max(0, i - 3):i]:
        a, long = (m.beat - b) * T.beat_s, long * T.beat_s
        k = exp(-a / .10) if side == 0 else (.72 + .28 * exp(-a / .06)) * (1 if a < long else exp(-(a - long) / .05))
        if k > .05:
            high, half = (22, 26) if side == 0 else (30 * (.7 + .3 * ease(a, 0, .3)), 58)
            u = (Y + 34) / (high * (.55 + .45 * k))
            x = (X - 138 * side) / half + .12 * np.sin(Y / 6 - m.pos * 17)
            np.maximum(img, dye(soft((1 - u - x ** 2) * 1.4) * (.55 + .6 * np.exp(-u * 3)) * min(1, k * 1.3), GAS), out=img)


def _glow_wire(m, img):
    """Gold, a thumb long at first. Every whistle heats it and pulls it longer; the snare makes a spark jump off one of its ends."""
    bar = int(m.bar)
    b = m.beat - beat_(bar) + 1
    up = ease(b, 1.5, 1.98)
    half = (9, 22, 40, 62, 84, 108, 134, 160, 188)
    k = min(8, bar - 1)
    long = half[k] + (half[min(8, k + 1)] - half[k]) * up
    hot = up * (1 - ease(b, 2, 3.6))
    y = 7 * up * (1 - ease(b, 1.98, 2.5))
    wide = 5 + 2.5 * hot + .5 * sin(m.pos * 23) * sin(m.pos * 9)
    d = S.box(0, y, 2 * long, wide, wide / 2)
    light = ease(m.pos, 0, .4) * (.85 + .15 * hot)
    put(img, S.glow(d, 5 + 5 * hot) * (.28 + .3 * hot) * light, GOLD)
    put(img, S.fill(d, 1.5) * light, GOLD * (1 - .5 * hot) + GLARE * .5 * hot)
    i, a = since(m, I.SNARES)
    if a < .16:
        side = 1 if i % 2 else -1
        x0 = side * (long + 3)
        u = np.clip((XX - x0) * side / (46 + 14 * (i % 3)), 0, 1)
        zig = (np.abs(((XX - x0) / 9 + i * .37) % 2 - 1) - .5) * 26 * u ** .5
        there = ((XX - x0) * side > 0) & (u < 1)
        stroke(img, zig, ICE, there * exp(-a / .07), 3, 0, GLARE, .3)


def pilot_light(q, m, r):
    img = S.dark()
    _licks(m, img)
    _glow_wire(m, img)
    return img


def gantry(q, m, r):
    """The bass sinks, and the line with it: a valley as wide as the window. Then the wire is back, longer."""
    img = S.dark()
    _licks(m, img)
    b = q.beat
    if b < 5.3:
        y, on = pen(m, I.BASS, 33, 125, 300, 25)
        on = on * (1 - ease(b, 4.4, 5.3))
        put(img, (Y < y) * np.exp(-np.maximum(y[None] - Y, 0) / 11) * on * .40 * (1 - ease(b, 3, 5)), BLUE)
        stroke(img, y, BLUE, on, 7, 0, ICE)
        if b < .5:
            white(img, b * T.beat_s, .25, .05, BLUE)
    if b > 4:
        w = S.dark()
        _glow_wire(m, w)
        img = np.maximum(img, w * ease(b, 4.2, 5.2))
    return img


def engine_start(q, m, r):
    """The valley again, deeper and faster; and as the bass comes up a flame stands in the middle, longer with every note."""
    b = q.beat
    k, s = hits(m)
    img = S.dark()
    if b > 2:
        length = .6 + 1.4 * ease(b, 2, 2.4) + 1.4 * ease(b, 4, 4.3) + 1.6 * ease(b, 6, 6.3) + .9 * exp(-k / .16)
        img = flame(m, r, GAS, 99, s if s < .3 and b > 4 else 99, .34 + .012 * b, 2.4, length=length, power=.62 + .40 * exp(-k / .16) + .01 * b, white=1)
    if b < 3.4:
        y, on = pen(m, I.BASS, 38, 140, 300, 26)
        stroke(img, y, BLUE, on * (1 - ease(b, 2.4, 3.4)), 7, 0, ICE)
    if b < .4:
        white(img, b * T.beat_s, .5, .05, BLUE)
    return img


def clamps_hold(q, m, r):
    """Everything glides upward: the flame hangs on the line, the line climbs, and the flame is squeezed until only the line is left, under the upper edge of the window."""
    b = q.beat
    u = min(1.0, b / 6)
    up = ease(u, .15, 1) ** 1.3
    y, _ = pen(m, I.BASS, 47, 560, 150, 25, q.beat * T.beat_s - .02)
    y = y + 2.4 * u * np.sin(np.floor(b * 6) * 2.4 + np.abs(XX) / 19) * exp(-(b * 6 % 1) * 1.2)     # the roll of the kick shakes it
    img = flame(m, r, GAS, width=.62 * (1 - up) + .03, cell=3.4 - 1.35 * up, shift=b * .35, length=4.5 + 5 * ease(u, 0, .45), power=.74 + .4 * up, shake=1 + 2 * u, y=y, white=.8)
    stroke(img, y, ICE, 1.0, 2.5 + 3.5 * up, 0, GLARE if up > .4 else None, .2 + .4 * up, .25 + .75 * up)
    return img


def hold_breath(q, m, r):
    """Black. Four calls out of the dark, each nearer: a mouth that opens wider every time, the last one from edge to edge."""
    img = S.dark()
    i, a = since(m, I.TALK)
    b = m.beat - beat_(12) + 1
    if b < 3.12:
        y, _ = pen(m, I.BASS, 47, 560, 150, 25)
        stroke(img, y, VIOLET, 1.0, 2, 0, None, .1, exp(-(b - 3) * T.beat_s / .05))
    n = min(3, max(0, i))
    wide, most = ((40, 7), (95, 12), (170, 19), (250, 27))[n]
    if a < (.13 if n == 0 else .6):
        k = (.75 + .25 * exp(-a / .06)) * (.55 + .45 * float(I.flow(m, 0, "mid", .3, .85)))
        mouth(img, most * k, wide, SIGNAL, lips=ICE, pos=m.pos)
    return img


# ══ 2. drop 1 ═════════════════════════════════════════════════════════════════════════════

def lift_off(q, m, r):
    """LIFT-OFF: the flame from the side, from edge to edge, knots of light standing in it. Over its first beat the siren yowls: the line rises out of the middle of the fire."""
    k, s = hits(m)
    b = m.beat
    first = q.beat * T.beat_s
    left = 1.0
    for a, z in ((beat_(13, 2.02), beat_(13, 2.99)), (beat_(15, 2.05), beat_(15, 2.99)), (beat_(15, 3.05), beat_(15, 3.5)), (beat_(15, 3.68), beat_(15, 3.82))):
        if a <= b < z:
            left = np.clip(OUT - (m.pos - T.clock.pos(a)) * 40 + .5, 0, 1)
    high = b >= beat_(16, 3)
    img = flame(m, r, GAS, k, s, .56 + .2 * q.u, 3.0 - .6 * high, length=9, white=1.0)
    if np.ndim(left):
        img *= left[..., None]
        talk(m, img, wide=170, most=24, color=VIOLET)
    if first < .75:
        y, on = pen(m, I.SIREN, 470, 2050, 700, 25)
        stroke(img, y, GLARE, on, 5, 7)
    for a, z in I.STAIRS:                                  # eight dots, a scale
        u = (b - a) / (z - a)
        if 0 <= u < 1.2:
            for n in range(8):
                v = u * 8 - n
                if 0 <= v < 3:
                    for side in (-1, 1):
                        put(img, S.fill(S.disc(side * (40 + 27 * n), -26 + 7 * n, 5), 2) * exp(-v / 1.2), GLARE)
    white(img, first, 1.0, .06)
    return img


def shivers(q, m, r):
    k, s = hits(m)
    what, n, u = stutter(m)
    img = flame(m, r, GAS, k, s, .66, 2.2, PLASMA, .5, shift=n * .74, length=9, white=1.0, stutters=False, cut=np.where((np.floor(OUT + .5) + n) % 3 < 2, 1.15, 0) if what else 1.0)
    return img * (0 if what and u >= .56 else 1)


def cut_off(q, m, r):
    """Nothing pulls any more: the flame is five round balls that drift past the window, and the line is a horizon that can't decide where up is. At 46.0 it begins to talk."""
    t = q.beat * T.beat_s
    loose = ease(t, 0, .9)
    i, a = since(m, I.TALK)
    said = m.pos > 45.95
    h = np.zeros((H, W), np.float32)
    for j, (x, z, size, vx, vz) in enumerate(I.BALLS):
        glow = exp(-a / .16) * .5 if said and j in ((i * 2) % 5, (i * 2 + 1) % 5) else 0
        rho = disc((x * loose + vx * t) * 270, (z - 3.5) * 5.5 * loose + vz * t * 14, 21 * size * (.75 + .3 * loose))
        h = np.maximum(h, floating(rho) * (1 - .12 * t + glow))
    img = dye(h * ease(t, .1, .7), GAS)
    if t < .7:
        last = flame(m, r, GAS, t, 99, .56 * (1 - .8 * loose), 3.0, power=1 - ease(t, 0, .6), length=9, stutters=False)
        img = np.maximum(img, last)
    sky(img, .02 * t, .9 * ease(t, .5, 1.3), .05 * sin(t))
    if not said:
        stroke(img, XX * .055 * sin(1.3 * t) + 3 * sin(t * 2), ICE, 1.0, 3, 5, None, .2, .75 * ease(t, .6, 1.2))
    else:
        talk(m, img, wide=190, most=20, hold=.4)
    return img


def cough(q, m, r):
    img = S.dark()
    sky(img, .053, .9)
    t = q.beat * T.beat_s
    blast(img, t, colors=GAS)
    if t > .12:
        talk(m, img, wide=80, most=16, hold=.26)
    return img


def gimbal(q, m, r):
    """It steers: the nozzle is thrown from one side of the window to the other."""
    k, s = hits(m)
    b = m.beat
    n = np.floor(b)
    side = lambda j: (.0, .62, -.62)[0 if j < 0 else 1 + int(j) % 2]  # noqa: E731
    lean = side(n - 1) + (side(n) - side(n - 1)) * ease(b % 1, 0, .38)
    high = b >= beat_(22)
    row = np.abs(X - lean * 190) / 40 - .5
    img = flame(m, r, GAS, k, s, .54 + .1 * high, 3.1 - .6 * high, PLASMA, .25, row=row, length=12, white=1.0)
    if beat_(20, 3.24) <= b < beat_(20, 3.5) or beat_(19, 4.86) < b < beat_(20):
        a = T.clock.pos(beat_(20, 3.24) if b > beat_(20) else beat_(19, 4.86))
        img *= np.clip(row - (m.pos - a) * 40 + .5, 0, 1)[..., None]
    for a, z in I.STAIRS[1:]:
        u = (b - a) / (z - a)
        if 0 <= u < 1.2:
            for j in range(8):
                v = u * 8 - j
                if 0 <= v < 3:
                    put(img, S.fill(S.disc((40 + 27 * j) * (1 if lean < 0 else -1), -26 + 7 * j, 5), 2) * exp(-v / 1.2), GLARE)
    white(img, q.beat * T.beat_s, .8, .05)
    return img


def shudder(q, m, r):
    n, u = divmod(q.beat * 6 + 1e-3, 1)
    s = hits(m)[1]
    if u >= .56:
        return S.dark()
    wide = .45 + .06 * n
    h = soft((wide - np.abs(UP)) / .2 + .5) * np.where((np.floor(OUT + .5) + n) % 3 == 0, 1.25 - .3 * u, .42)
    img = dye(h, GAS, PLASMA, .6)
    if s < .3:
        put(img, np.exp(-((np.abs(UP) - wide - 1.5 * s / .32) / .1) ** 2) * exp(-s / .15), GOLD)
    return img


def separation(q, m, r):
    """The burning stage is gone from the window, and what is left, big and alone, is the siren: it goes down in steps, B, A, G sharp, and the staircase runs out to both sides. Then it falls out of the picture."""
    b = q.beat
    t = b * T.beat_s
    img = S.dark()
    sky(img, 0, .8 * ease(b, 2, 4))
    y, on = pen(m, I.SIREN, 800, 1130, 170, 24)
    u = ease(b, 1.5, 6.5)
    color = ICE * (1 - ease(b, 1.5, 4)) + VIOLET * ease(b, 1.5, 4) * (1 - ease(b, 4, 6.5)) + MAGENTA * ease(b, 4, 6.5)
    put(img, S.between(y - 26, y, 3) * np.exp(-np.clip(y[None] - Y, 0, 60) / 9) * .55 * on, BLUE * (1 - u) + color * u)      # it burns on its lower side
    stroke(img, y, color, on, 8, 0, GLARE, .45)
    blast(img, t, colors=GAS, fall=.2)
    white(img, t, 1.0, .06)
    return img


def second_engine(q, m, r):
    """The starter turns over once: one hump. A spark on the left, a spark on the right."""
    b = q.beat
    t = b * T.beat_s
    img = S.dark()
    sky(img, .05, .8)
    y, on = pen(m, I.BASS, 52, 95, 420, 25)
    stroke(img, y, VIOLET, on * (1 - ease(b, 1.1, 1.5)), 7, 0, ICE)
    blast(img, t, colors=PLASMA, fall=.07)
    for k, side in enumerate((-1, 1)):
        a = (b - 1 - .5 * k) * T.beat_s
        if 0 <= a < .45:
            h = S.sparks(a, 26, 40 + k, side * 178, 0, 300, 90, 180, 300, .42, 1.8)
            put(img, S.fill(S.disc(side * 178, 0, 9 * exp(-a / .08)), 3), GLARE)
            put(img, h, ICE)
    return img


def twin_burn(q, m, r):
    """Two flames, one from each end of the window; between them, in the black, hangs the siren. When the bass is bitten out (68.1) the line is all there is."""
    k, s = hits(m)
    t = m.pos
    row = (256 - np.abs(X)) / 30 - .5
    img = flame(m, r, PLASMA, k, s, .50, 2.5, GAS, .15, row=row, length=5.6, white=.9)
    if 68.13 < t < 68.88:
        img *= np.clip((t - 68.13) * -40 + row + .5, 0, 1)[..., None]
        blast(img, t - T.time(26, 4.3), colors=PLASMA, fall=.08)
    siren(m, img, 820, 1180, ICE, 6, 7, 200, 105 + 60 * (68.13 < t < 68.6))
    white(img, q.beat * T.beat_s, .9, .05)
    return img


def engines_out(q, m, r):
    """THE TURN: both flames leave through the ends, black. Then two thin lines climb out of the middle, side by side."""
    b = q.beat
    t = b * T.beat_s
    k, s = hits(m)
    img = S.dark()
    if t < .5:
        row = (256 - np.abs(X)) / 30 - .5
        img = flame(m, r, PLASMA, t, 99, .50, 2.5, row=row, length=5.6, stutters=False) * (np.clip(row * 0 + 5.6 - row - t * 40, 0, 1))[..., None]
    sky(img, .06, .8 * ease(b, .8, 1.6))
    y, on = pen(m, I.BASS, 50, 97, 190, 20)
    for up, light in ((7, 1.0), (-7, .7)):
        stroke(img, y + up, ICE, on * light, 3.5, 0, GLARE, .35)
    if s < .3 and b < 3.5:
        put(img, np.exp(-((np.abs(X) - 40 - 900 * s) / 14) ** 2) * exp(-s / .12), MAGENTA)
    if b > 1.5:
        blast(img, k, fall=.08)
    white(img, t, .7, .04)
    return img


# ══ 3. in orbit ═══════════════════════════════════════════════════════════════════════════

def orbit(q, m, r):
    """Stars, and the balls of fire that float over the crowd come past the window first. The line is a thin blue horizon that rolls over slowly; the chords make it breathe."""
    (ik, _), (is_, s), (ih, h_) = since(m, I.KICKS), since(m, I.SNARES), since(m, I.HATS)
    img = S.dark()
    roll = .012 * q.beat
    tilt = .07 * sin(q.beat * .28)
    h = np.zeros((H, W), np.float32)
    for j in range(2):
        a = (m.beat - I.KICKS[ik - j]) * T.beat_s
        if a < 2.4 and I.KICKS[ik - j] >= 112:
            x, z = I.PUFFS[(ik - j) % 8]
            h = np.maximum(h, floating(disc((x + .06 * a * (-1) ** (ik - j)) * 250, (z - 3.5) * 4 + 7 * a, 12 + 12 * ease(a, 0, .5) + 2 * a)) * (.35 * exp(-a / .12) + .85 * exp(-a / 1.1)))
    np.maximum(img, dye(h, GAS, PLASMA, .5 * q.u), out=img)
    stroke(img, XX * tilt, BLUE, 1.0, 2.5 + 2 * float(I.flow(m, 0, "mid", .55, .95)), 3, None, .3, .8)
    sky(img, roll, .8, tilt)
    for i, a, size, fall in ((is_ * 5, s, 60, .2), (ih * 7 + 2, h_, 14, .07)):
        st, x, _ = STARS[i % 12]
        g = exp(-a / fall)
        if g > .04:
            x = ((x + roll + 1.05) % 2.1 - 1.05) * 256
            y = (st - 3.5) * 7.5 + x * tilt
            dx, dy = np.abs(X - x), np.abs(Y - y)
            for far, color in ((1.0, BLUE), (.35, ICE)):
                put(img, (S.fill(dy - 1.2 - 1.2 * g, 1.5) * np.exp(-dx / (3 + size * g * far)) + S.fill(dx - 1.2 - 1.2 * g, 1.5) * np.exp(-dy / (3 + size * .4 * g * far))) * g * 1.3, color)
    for i, a in recent(m, I.CHIRPS, .3):
        for j in range(3):
            put(img, S.fill(S.disc((.5 * (1 - j) + .15 * i) * 256, 14 - 12 * j, 1 + 6 * exp(-a / .07)), 2) * exp(-a / .14), GLARE * exp(-a / .06) + BLUE * (1 - exp(-a / .06)))
    if q.beat < 1.2:                                        # dust that falls behind
        n = int(m.pos * 24)
        d = SEED[(n * 5 + np.arange(26) * 11) % 64]
        img += S.tint(np.minimum(1, S.dots(d[:, 0] * 500 - 250, 34 - q.beat * 62 + (d[:, 1] - .5) * 30, (1.1 - q.beat * .8), 1.9)), ICE)
    return img


def porthole(q, m, r):
    """The sun itself, huge, behind the glass: its patch overhead goes to the right when it goes to the left, pushed by the same kick. In front of it the melody, written by the line.
    Where the bass is missing something is in front of the sun."""
    k, s = hits(m)
    x, z, light = I.sun(m)
    img = S.dark()
    rho = disc(-x * 210, (3.5 - z) * 5, 52 + 5 * exp(-k / .1))
    glass = soft((1 - rho) / .05 + .5) * light
    if light > .02:
        np.maximum(img, dye(glass * (.60 + .16 * I.flow(m, rho * .1) + .45 * exp(-k / .14) - .12 * rho), AIR), out=img)
        g = np.exp(-((rho - 1.03) / .045) ** 2) * light
        put(img, g * (.45 + .55 * exp(-min(s, since(m, I.HATS)[1]) / .16)), GOLD)
        put(img, np.exp(-((rho - 1.05 - 3.2 * s) / .09) ** 2) * exp(-s / .18) * light, MAGENTA)
    sky(img, .19 + .02 * q.beat, .7 * (1 - .6 * light))
    y, on = pen(m, I.MELODY, 215, 575, 230, 23)
    stroke(img, y, GLARE, on * np.clip((235 - np.abs(XX)) / 30, 0, 1), 4.5, 5, None, .3)
    return img * GLASS[..., None]


def night_side(q, m, r):
    """The bass falls out of the window. Then the night side: a dark edge, hardly there, and far below it the storms, one bloom for each breath of noise."""
    b = q.beat
    img = S.dark()
    up = ease(b, 1.5, 6)
    if up > 0:
        edge = -34 + 34 * up - XX ** 2 / 3400
        ground = S.fill(Y - edge[None], 2)
        h = np.zeros((H, W), np.float32)
        for x, z, k, i in I.storms(m):
            wide = 34 + 44 * SEED[i % 64][2]
            y0 = -6 - 20 * z - (x * 256) ** 2 / 3400
            cell = .75 + .25 * np.sin(X / 7 + 2 * np.sin(Y / 5 + i))
            h = np.maximum(h, np.exp(-((X - x * 256) / wide) ** 2 - ((Y - y0) / 13) ** 2) * k * cell * 1.25)
        np.maximum(img, dye(h * ground, PLASMA), out=img)
        stroke(img, edge, VIOLET * .5 + BLUE * .5, 1.0, 2.5, 0, None, .2, .75 * up)
        far = S.dark()
        sky(far, .5 + .004 * b, .6 * up)
        img = np.maximum(img, far * (1 - ground)[..., None])
    if b < 5.3:
        y, on = pen(m, I.BASS, 33, 118, 300, 25)
        stroke(img, y, BLUE, on * (1 - ease(b, 4, 5.3)), 7, 0, ICE)
        white(img, b * T.beat_s, .35, .06, BLUE)
    return img


WIRES = ((0.0,), (11.0, -11.0), (19.0, 0.0, -19.0), (25.0, 12.5, 0.0, -12.5, -25.0))


def light_the_cluster(q, m, r):
    """One wire, two, three, five: the engines from the side. Each kick is a bulge of light that runs through all of them to both ends."""
    b = q.beat
    k, _ = hits(m)
    n = min(3, int(b // 4))
    img = S.dark()
    if b > 1.6:
        high = 6 <= b < 8 or b >= 14
        d = np.min([np.abs(Y - y) for y in WIRES[n]], 0)
        z = OUT + .5
        belly = np.abs(np.sin(pi * (z - b * .5) / (2.4 - .1 * n - .5 * high)))
        bulge = np.exp(-((OUT + 1 - 9.5 * k / .30) / .9) ** 2) * (k < .4)
        half = (1.6 + 1.6 * belly + 2.4 * bulge) * (1 + .06 * b / 4)
        long = (4 + .35 * b) * (ease(b - 4 * n, 0, .3) * .4 + .6) + (n == 3) * 4
        h = S.fill(d - half, 2) * (.75 + .3 * (1 - belly) + .5 * bulge + .25 * exp(-k / .09) + .012 * b) * np.clip(long - OUT, 0, 1) * ease(b, 1.8, 2.6)
        glow = np.exp(-np.maximum(d - half, 0) / 3.5) * .5 * np.clip(long - OUT, 0, 1) * ease(b, 1.8, 2.6)
        img = dye(np.maximum(h, glow), PLASMA, GAS, .6 * (1 - q.u))
        heat = ease(b, 9, 16)
        put(img, soft((np.abs(X) - 262 + 40 * heat) / 30) * heat * .8 * (.4 + .6 * float(I.flow(m, 0, "air", .4, .8))), MAGENTA)
    if b < 3.4:
        y, on = pen(m, I.BASS, 38, 140, 300, 26)
        stroke(img, y, BLUE, on * (1 - ease(b, 2.4, 3.4)), 7, 0, ICE)
    if b < .4:
        white(img, b * T.beat_s, .5, .05, BLUE)
    return img


def go_no_go(q, m, r):
    """Mission control. A mouth, alone in the dark: one word that stays on its note, one that falls; both end in a hiss. Nothing. A blow."""
    b = q.beat + 1
    img = S.dark()
    t = q.beat * T.beat_s
    voice = .55 + .45 * float(I.flow(m, 0, "mid", .3, .8))
    if 1.24 <= b < 2.24:
        mouth(img, 17 * voice, 120, SIGNAL, 3, pos=m.pos)
    elif 2.52 <= b < 3.16:
        y = 12 - 26 * ease(b, 2.55, 3.0) + 8 * ease(b, 3.0, 3.15)
        mouth(img, 13 * voice, 165, SIGNAL, y, pos=m.pos)
    elif 2.24 <= b < 2.45 or 3.16 <= b < 3.41:              # sss: nothing but fine spray at both corners
        a = (b - (2.24 if b < 2.5 else 3.16)) * T.beat_s
        for side in (-1, 1):
            put(img, S.sparks(a + .03, 40, 60 + side, side * 90, 3 if b < 2.5 else -6, 700, 0 if side > 0 else 180, 24, 0, .22, 1.5), ICE)
    if b >= 4:
        a = (b - 4) * T.beat_s
        blast(img, a, colors=PLASMA, fall=.16)
        for i, c in recent(m, I.SPARKS, .3):
            x = (.6, -.5, .3, -.2)[i % 4] * 256
            put(img, S.fill(S.disc(x, -8 + 6 * (i % 3), 10 * exp(-c / .06)), 3), GLARE)
            put(img, S.sparks(c, 16, 80 + i, x, -8, 260, 90, 180, 400, .3, 1.6), ICE)
        np.maximum(img, dye(soft((ease(b, 4.2, 5) * 24 - np.abs(Y + 32)) / 20) * (.35 + .15 * np.sin(X / 6 + np.floor(m.pos * 24) * 2.4)) * ease(b, 4.2, 4.8), PLASMA), out=img)
    elif t < .3:
        white(img, t, .5, .08, VIOLET)
    return img


def false_start(q, m, r):
    """Two lines leave the same point, one climbs, one sinks: the window opens. Then tracers from both ends into the middle, and the bass howls up. A snare. A hole. The blow that comes too early."""
    b = q.beat
    t = b * T.beat_s
    img = S.dark()
    if b < 7:
        if b < 4.6:
            u, on = pen(m, I.CLIMB, 90, 1900, 150, 27, t)
            d, _ = pen(m, I.BASS, 41, 330, 150, 27, t)
            u, k = np.maximum(u, d + 2), 1 - ease(b, 3.9, 4.6)
            put(img, S.between(d, u, 2) * (.16 + .30 * ease(b, 0, 4) * (.6 + .4 * np.sin(X / 9 - m.pos * 30))) * k * on, VIOLET * (1 - b / 6) + MAGENTA * b / 6)
            stroke(img, d, BLUE, k * on, 5, 0, ICE, .3)
            stroke(img, u, ICE, k * on, 5, 0, GLARE, .4)
        up = ease(b, 1.5, 7)
        for n in range(max(12, int(b * 4) - 4), int(b * 4) + 1):
            a = b - n / 4
            if a < .9:
                side, y = (-1) ** n, ((n * 5 + n // 8) % 8 - 3.5) * 7.4
                head = side * (270 - a * (330 + 200 * up))
                if head * side > -10:
                    tail = (X - head) * side
                    put(img, S.fill(np.abs(Y - y) - 1.6 - 1.6 * up, 1.5) * np.where(tail >= 0, np.exp(-tail / (22 + 70 * up)), 0) * (1 - a) * (.5 + .5 * up), ICE if n % 4 else GOLD)
        if b > 5.4:
            y, on = pen(m, I.CLIMB, 130, 440, 230, 25)
            stroke(img, y, GLARE, on, 6 + 3 * ease(b, 6, 7), 6, None, .5)
        if t < .4:
            white(img, t, .9, .06)
    else:
        a = (b - 7) * T.beat_s
        white(img, a, .95 if a < .2 else 0, .06)
        c = m.pos - T.time(47, 4.1)
        if 0 <= c < .1:
            mouth(img, 10, 60, SIGNAL, light=1 - c / .1, pos=m.pos)
        blast(img, m.pos - T.time(47, 4.52), fall=.09)
    return img


# ══ 4. drop 2 ═════════════════════════════════════════════════════════════════════════════

def _growl(m, img, bar):
    """The bass opens its mouth in the fire: black inside, white lips."""
    a = (m.beat - beat_(bar, 3.9)) * T.beat_s
    if 0 <= a < .55:
        k = exp(-((a - .16) / .16) ** 2)
        u = np.clip(1 - (XX / (120 + 110 * k)) ** 2, 0, 1)
        lip = 27 * k * u ** .7 * (.92 + .08 * np.sin(XX / 5 + m.pos * 60))
        put(img, S.fill(np.abs(Y) - lip[None], 2) * (u > 0), BLACK)
        put(img, S.fill(np.minimum(away(lip), away(-lip)) - 2.5, 1.5) * (u > 0) * min(1, 3 * k), GLARE)


def second_ignition(q, m, r):
    k, s = hits(m)
    t = q.beat * T.beat_s
    if q.beat > 3.86:
        return S.dark()
    img = fire(m, k, s)
    if t < .25:
        img *= soft(9 * ease(t, -.05, .2) - OUT)[..., None]
    _growl(m, img, 48)
    white(img, t, 1.0, .08)
    return img


def steering_jets(q, m, r):
    """Black glass. Every note of the bass is two jets past the window, one from each end, one high, one low; what only sweeps is the line, thrown across once. Then somebody shouts."""
    img = S.dark()
    sky(img, .1, .8)
    c = chop(m)
    if not c:
        return img
    bar, n, t, long, what, v = c
    side = side_of(c)
    if what == "jet":
        reach = 1.35 * ease(t, -.03, .10)
        lift = np.interp(v, (42, 53, 62, 75), (17, 14, 9, 3))
        h = np.zeros((H, W), np.float32)
        for sx, y in ((side, lift), (-side, -lift)):
            far = 1 - X / 256 * sx
            jet = soft((reach - far) / .22) * np.exp(-((Y - y) / (9 + 9 * far)) ** 4)
            knots = np.exp(-((Y - y) / 5) ** 2) * (.5 + .5 * np.cos(2 * pi * (far / .30 - t * 5))) ** 2
            h = np.maximum(h, jet * (.78 + .50 * knots * np.exp(-far * .8) + .4 * exp(-t / .04)) * (1 - .3 * t / long))
        img = np.maximum(img, dye(h, PLASMA, GAS, .7 if v >= 62 else 0))
    elif what == "zip":
        _zip(img, t, long, v, side, ICE, PLASMA)
    elif what == "shout":
        blast(img, t, fall=.12)
    else:
        talk(m, img, wide=215, most=25, hold=.34, least=.18)
        if bar == 53 and m.pos > 141.0:
            siren(m, img)
    if q.beat < 1:
        white(img, q.beat * T.beat_s, .6, .05, VIOLET * .6 + GLARE * .4)
    return img


def _zip(img, t, long, up, side, color, colors):
    """One throw of the line from one end to the other, upward or downward."""
    u = min(1.3, t / max(.06, min(long, .28)))
    head = side * (-256 + 512 * u)
    behind = (head - XX) * side
    y = up * 24 * np.sin(np.clip(XX * side / 256, -1, 1) * pi / 2)
    stroke(img, y, color, (behind > 0) * np.exp(-np.maximum(behind, 0) / 190), 6, 0, GLARE, .5)


def _held(q, m, r, cx, **kw):
    if q.beat < .985:
        return steering_jets(q, m, r)
    k, s = hits(m)
    t = max(0.0, (q.beat - 1) * T.beat_s)
    img = fire(m, min(k, t), s if q.beat > 1.3 else 9, cx=cx, **kw)
    white(img, t, .75, .05)
    return img


def burn_left(q, m, r):
    return _held(q, m, r, .8, cell=3.2)


def burn_right(q, m, r):
    return _held(q, m, r, -.8, cell=2.7)


def _laser(m, img, bar, color=BLUE):
    """It starts at the lower edge and leaves over the upper one after a quarter of a second; the rest of its way is overhead."""
    a = m.beat - beat_(bar, 1.2)
    if 0 <= a < .95:
        y, on = pen(m, I.LASER, 131, 900, 900, 33)
        put(img, S.between(-40, y, 8) * on * .35 * (1 - ease(a, .5, .9)), color)
        stroke(img, y, GLARE, on * (1 - ease(a, .6, .95)), 8, 10, None, .6, 1.0, color)


def full_burn(q, m, r):
    k, s = hits(m)
    b = q.beat
    step = (b >= 4) + (b >= 6)
    dim = 1 - .65 * ease(b, .2, .35) * (1 - ease(b, .95, 1.02))
    img = fire(m, k, s, PLASMA, GAS, .25 * step, rims=.05 + .1 * step, cell=2.9 - .3 * step, speed=1 + .25 * step, heat=1 + .05 * step, power=dim)
    _laser(m, img, 54)
    _growl(m, img, 54)
    if b >= 4:
        siren(m, img, 500, 1150)
    white(img, b * T.beat_s, .9, .05)
    for a in (4, 6):
        white(img, (b - a) * T.beat_s, .5, .05)
    return img


def the_view(q, m, r):
    """The line bends, and it is the edge of the planet. It comes up over the whole window without a sound of drums."""
    t = q.beat * T.beat_s
    img = S.dark()
    sky(img, .05 * t, ease(t, .3, .9))
    limb(img, -40 + 46 * ease(t, .1, 2.5), light=ease(t, .1, .7), sag=2300, wide=5)
    if t < .5:
        front = np.exp(-((OUT - 9 * t / .35) / 1.2) ** 2)
        np.maximum(img, dye(front * 1.2 * np.ones_like(Y), PLASMA), out=img)
    white(img, t, .8, .05)
    return img


def last_words(q, m, r):
    """The day is a thin line. Ten voices, and each is a curtain of light over the edge of the planet, somewhere else; the fourth and the seventh are the great ones. Then the siren begins to climb."""
    b = q.beat
    t = b * T.beat_s
    img = S.dark()
    y0 = 6 - 15 * ease(b, 0, 3.4)
    edge = y0 - XX ** 2 / 2300
    sky(img, .13, .8)
    air = 1 - S.fill(Y - edge[None], 3)                     # 1 above the edge
    for i, a in recent(m, I.STABS, .9):
        x, _, wide, red = CURTAINS[i % 10]
        big = i in (1, 4, 6, 7)
        k = (.35 * exp(-a / .05) + .9 * exp(-a / .22)) * (1.2 if big else .85)
        px, w = x * 235, wide * (330 if big else 250)
        lean = X - px - (Y - y0) * .35 * (1 if i % 2 else -1) - 6 * np.sin(Y / 9 + a * 7)
        fold = .45 + .55 * np.sin(lean / 7.5 + 2.2 * np.sin(lean / 31) + i) ** 2
        high = np.exp(-np.maximum(Y - edge[None], 0) / (34 if big else 20))
        np.maximum(img, dye(np.exp(-(np.abs(lean) / w) ** 3) * fold * high * air * k * 1.3, AIR, HEAT, red), out=img)
    stroke(img, edge, BLUE * (1 - ease(b, 2, 3.6)) + MAGENTA * ease(b, 2, 3.6), 1.0, 3.5, 0, None, .3, .55 + .45 * exp(-t / .1))
    fall = ease(b, 3.3, 4)
    if b > 3.3:
        put(img, soft((np.abs(X) - 256 + 190 * fall) / 90 + (np.abs(UP) - .9) * .6) * fall * .8, MAGENTA)
        siren(m, img, 300, 1000, GLARE, 6, 5, 240, around=MAGENTA)
    if t < .3:
        np.maximum(img, dye(np.exp(-(7 - OUT) / .8) * exp(-t / .12) * np.ones_like(Y), PLASMA), out=img)
    return img


# ══ 5. re-entry ═══════════════════════════════════════════════════════════════════════════

def _fall(q, m, r, late=False, low=480, high=1200, cx=0.0, rims=.14, **kw):
    """The fire comes toward us: from both ends into the middle, gold where it touches the glass. The line holds."""
    k, s = hits(m)
    t = max(0.0, (q.beat - late) * T.beat_s)
    img = fire(m, min(k, t) if late else k, s if t > .2 or not late else 9, HEAT, cx=cx, rims=rims, back=True, **kw)
    siren(m, img, low, high, gap=7, halo=0)
    return img


def re_entry(q, m, r):
    if q.beat > 3.86:
        return S.dark()
    img = _fall(q, m, r, cell=3.4, speed=1.0, low=400, high=900)
    white(img, q.beat * T.beat_s, 1.0, .07)
    return img


def skipping(q, m, r):
    """What lands overhead comes at us through the window: a plate, red hot, gold at its rim. Far away it is small, near it is larger than the glass. The higher the note, the nearer; the slide at 160.4 is one
    plate that rushes toward us. The five zips are five lines, one above the other."""
    img = S.dark()
    sky(img, .1, .8)
    c = chop(m)
    if not c:
        return img
    bar, n, t, long, what, v = c
    if what in ("jet", "slide"):
        z = I._place(c) if what == "jet" else 6 - 6 * float(line_at(m, I.BASS, 53, 110)[0])
        if what == "jet" and v == 45 and n > 5:
            z = -1 + 9 * t / .27                            # 162.0: this one sinks away
        size = 1.12 - .125 * max(-.2, z)
        rho = np.hypot(X / (262 * size), Y / (36 * size))   # a plate, seen from the front, red hot
        ripple = .5 + .5 * np.cos(2 * pi * (rho * 2.2 - t * 4))
        inside = S.fill(rho - 1, .05)
        h = inside * (.74 + .24 * ripple + .5 * exp(-t / .05)) * (1 - .3 * t / long)
        np.maximum(img, dye(h, HEAT), out=img)
        put(img, np.exp(-((rho - .95) / .055) ** 2) * (.8 + .2 * exp(-t / .1)), GOLD)
        put(img, np.exp(-((rho - 1 - 1.6 * t) / .05) ** 2) * exp(-t / .07), MAGENTA)
    elif what == "zip" and bar == 59:                       # five in a row
        y, u = -24 + 12 * (n - 1), min(1.0, t / .07)
        put(img, S.fill(S.box(0, y, 500 * u, 7, 2), 1.5), GOLD)
        put(img, S.fill(S.box(0, y, 480 * u, 3, 1), 1.5), GLARE)
    elif what == "zip":
        _zip(img, t, long, v, side_of(c), GOLD, HEAT)
    elif what == "shout":
        blast(img, t, GOLD, HEAT, .12)
    else:
        noise = .5 + .5 * np.sin(X / 5 + np.floor(m.pos * 40) * 2.4) * np.sin(X / 13 - np.floor(m.pos * 40) * 1.7)
        put(img, soft((np.abs(UP) - .82) / .12) * noise * (.3 + .7 * float(I.flow(m, 0, "high", .5, .95))), GOLD)
        siren(m, img, 480, 1100 if bar < 63 else 1900, GLARE, 6, 4, 300, around=MAGENTA)
        if bar == 63:
            talk(m, img, wide=190, most=20, color=MAGENTA, lips=GOLD, hold=.24, y=-6)
    if q.beat < 1:
        white(img, q.beat * T.beat_s, .6, .05, VIOLET * .6 + GLARE * .4)
    return img


def heat_shield(q, m, r):
    if q.beat < .985:
        return skipping(q, m, r)
    img = _fall(q, m, r, True, 650, 960, rims=.2, cell=2.8)
    _growl(m, img, 60)
    white(img, (q.beat - 1) * T.beat_s, .75, .05)
    return img


def blackout_phase(q, m, r):
    img = _fall(q, m, r, low=700, high=1160, cx=.55 * sin(pi * q.beat / 2), rims=.22, cell=2.6, speed=1.25)
    white(img, q.beat * T.beat_s, .85, .05)
    return img


def everything(q, m, r):
    """The laser once more, against the fire. Then the line, straight for three minutes, swings: a rope of white light from edge to edge, the wave goes on over the whole ceiling, and it gets shorter as the siren
    climbs."""
    b = q.beat
    step = (b >= 4) + (b >= 6)
    dim = 1 - .65 * ease(b, .2, .35) * (1 - ease(b, .95, 1.02))
    k, s = hits(m)
    img = fire(m, k, s, HEAT, rims=.2 + .05 * step, back=True, cell=2.7 - .2 * step, speed=1.25 + .25 * step, floor=.58, power=dim)
    if b < 4:
        _laser(m, img, 64, MAGENTA)
        if b > 1:
            siren(m, img, 640, 960, gap=7, halo=0)
        _growl(m, img, 64)
    else:
        a = (b - 4) * T.beat_s
        y = 34 * I.river(m, XX / 256, (1.1, 1.0)) * soft(np.clip(a / .15 * 300 - np.abs(XX), 0, 40) / 40)
        stroke(img, y, GOLD, 1.0, 12, 8, GLARE, 0)
    white(img, b * T.beat_s, 1.0, .06)
    for a in (4, 6):
        white(img, (b - a) * T.beat_s, .7, .05)
    return img


# ══ 6. down ═══════════════════════════════════════════════════════════════════════════════

def parachute(q, m, r):
    """The drums are gone and so is what pulled the line straight: it hangs between the ends of the window like a rope and swings with the glow overhead, less each time. The voices sit on it like drops of light."""
    b = q.beat
    t = b * T.beat_s
    u = q.u
    swing = exp(-t / 5.5) * cos(2 * pi * b / 5.33 + .02) * ease(t, 0, .8)
    slack = 20 * ease(t, 0, 1.0) * (1 - .8 * ease(t, 3.5, 6.6))
    x = XX / 256
    y = slack * (x - .55 * swing * (1 - x * x)) ** 2 * 1.6 - slack * .9 + 9 * exp(-t / .35) * np.sin(XX / 22 - t * 25)
    color = MAGENTA * (1 - ease(t, .5, 3)) + VIOLET * ease(t, .5, 3) * (1 - ease(t, 3, 5.6)) + BLUE * ease(t, 3, 5.6)
    img = S.dark()
    if t < 1.2:
        np.maximum(img, dye((.85 * exp(-t / .3)) * (1 - .5 * np.abs(UP)) * np.ones_like(X), HEAT), out=img)
    stroke(img, y, color, 1.0, 6 - 2 * u, 0, GLARE * (1 - u) + ICE * u, .5, 1 - .35 * u)
    for i, a in recent(m, I.SYLLABLES, .7):
        px = (-.62, .48, -.08, .80, -.30)[i % 5] * 250
        py = float(np.interp(px, XX, y))
        k = exp(-a / .2)
        put(img, S.glow(S.disc(px, py, 3 + 6 * k), 5) * k * .9, color)
        put(img, S.fill(S.disc(px, py, 1 + 6 * k), 2) * k ** .5, GLARE * k + color * (1 - k))
    white(img, t, 1.0, .08)
    return img


def _tone(m, img, light):
    """E flat. It was there all the time; now nothing else is."""
    y, on = pen(m, I.SIREN, 330, 1180, 900, 26)
    stroke(img, y, BLUE * (1 - light) + ICE * light, on, 3 + 2 * light, 0, None, .3, min(1.0, .25 + light))


def from_the_ground(q, m, r):
    """Outside. The line is very faint and quite straight. Out of the lower edge a small gold light climbs, with a blue flame under it, and leaves over the upper edge: the rest of its way is over our heads."""
    way, up, _, _ = I.flight(m)
    img = S.dark()
    sky(img, .13, .5 * ease(m.pos, 180, 182))
    late = ease(m.pos, 183.6, 184.4)
    _tone(m, img, .10 * ease(m.pos, 181, 183) + .90 * late)
    for i, a in recent(m, I.SYLLABLES, .5):
        if m.pos < I.LIFT + .6:
            put(img, S.glow(S.disc((-.62, .48, -.08, .80, -.30)[i % 5] * 250, 5, 4), 6) * exp(-a / .15) * .6, VIOLET)
    if 0 < way and up < 1:
        y = -40 + 84 * up
        put(img, np.exp(-(X / (4 + np.clip(y - Y, 0, 60) * .22)) ** 2) * np.exp(-np.clip(y - Y, 0, 90) / 16) * (Y < y) * .9, BLUE)
        put(img, S.glow(S.disc(0, y, 5), 6), GOLD)
        put(img, S.fill(S.disc(0, y, 4), 2), GOLD * .4 + GLARE * .6)
    return img


CLICKS = ((70, 2.86), (70, 2.95), (70, 3.33), (70, 3.78), (70, 4.22))


def answer(q, m, r):
    """One long line. Two clicks of a key. Two short lines, higher, gold: somebody is there. Nothing."""
    img = S.dark()
    t = m.pos
    if t < 185.215:
        stroke(img, np.zeros(W), GLARE, 1.0, 6, 0, None, .35)
    for at in CLICKS:
        a = t - T.time(*at)
        if 0 <= a < .035:
            put(img, S.fill(S.box(0, 0, 3, 12), 1.5) * .6, ICE)
    for x, a, z in ((-75, 3.46, 3.67), (75, 3.92, 4.13)):
        if T.time(70, a) <= t < T.time(70, z):
            d = S.box(x, 13, 104, 7, 3)
            put(img, S.glow(d, 7) * .4, GOLD)
            put(img, S.fill(d, 1.5), GOLD * .75 + GLARE * .25)
    return img


def draw(name, q, m, r):
    """The picture for one frame, for the scene of that name in ignition.py."""
    r.screen = globals()[name](q, m, r)
