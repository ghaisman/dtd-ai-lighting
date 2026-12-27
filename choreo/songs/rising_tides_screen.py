"""What the LED screen shows while "Rising Tides" plays: the surface of the water, and where we are to it.

    from above      The triangle is the lamp over the water, the screen is the water under it. Her light lies in it, broken by the ripples, and
                    each syllable falls in and makes a ring. Then the sea comes in over it, from the far edge toward us.
    at the line     Drop 1 cuts the picture in half: black air, and under it the water, in which the eight voices of the wall are eight strings that
                    tremble as fast as they really do. Lightning comes off the ceiling and strikes it.
    from above      Low tide: pools on the sand. Then the night, the lighthouse, and the sea that draws back until it is one line.
    from below      Drop 2: shafts of light fall through the surface; the snares tear it open, and it is she who shines in.
    through it      The last push: we come up, and her light was the sun.

The title is there twice, half a song apart, and is made of the water each time. In the climb before the storm runs out it is eleven hulls that the water
lifts off the ground, rocks and lets sink; in the same climb at the end it is sunlight on the sea, seen from above, that the tide carries off. If the
owner's recording knows her words, they lie in her light where she is alone (carried); the picture doesn't need them.
Same clock, same tables, same places as rising_tides.py: a metre in the room is 200 pixels here. Rows of the ceiling are heights here too: far is up.
Black in every hole.
"""
from __future__ import annotations

from math import cos, exp, pi, sin

import numpy as np

from .. import screen as S
from . import rising_tides as R
from .rising_tides import (AMBER, CANDLE, CHANCE, COLD, DEEP, FOAM, GLARE, GOLD, JADE, LAMP_ON, LAMP_X, NIGHT, NOTES, ROSE, STORM, T, TAU, WARM, Chop, at100, dye, ease, heave, since)

X, Y, W, H = S.X, S.Y, S.W, S.H
XX, YY = S.full(X), S.full(Y)
PX = 200.0
V8 = np.arange(8, dtype=np.float32)
LOW = -H / 2                                               # the bottom edge
FAR = np.hypot(XX / 250, YY / 38)                          # from the middle: 1 at the ends of the screen


def put(pic, k, color):
    """Lay light over the picture."""
    k = np.clip(S.full(k), 0, 1)[..., None]
    pic *= 1 - k
    pic += k * color


def soft(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# ── her, from above ───────────────────────────────────────────────────────────────────────

def reflection(pic, t, gain=1.0, wide=1.0, rest=.10):
    """Her lamp in the water: a column of light, broken into dashes that never lie still. It is as bright as she sings and moves with her melody."""
    on = at100(LAMP_ON, t)
    x, g = at100(LAMP_X, t) * PX, gain * (rest + (1 - rest) * on)
    far = wide * (12 + 20 * on)
    i, j = max(0, int(x + 256 - 3.4 * far - 14)), min(W, int(x + 256 + 3.4 * far + 14))
    if j <= i or g < .01:
        return
    u, pic = X[:, i:j], pic[:, i:j]
    sway = 9 * np.sin(Y * .23 + t * 2.1) + 5 * np.sin(Y * .61 - t * 3.7)
    dash = .5 + .5 * np.sin(Y * .82 - t * 4.2 + .9 * np.sin(u * .045 + t * 1.3))
    w = far * (1 + .3 * np.sin(Y * .4 + t * 1.7))
    k = np.clip(np.exp(-((u - x - sway) / w) ** 2) * soft(dash * 1.7 - .25) * g, 0, 1)[..., None]
    pic *= 1 - k
    pic += k * AMBER + (CANDLE - AMBER) * (np.clip(k - .55, 0, 1) * 1.6)


def rings(pic, t, gain=1.0, life=1.5, far=150.0, y=-3.0):
    """Every syllable falls into the water. The rings are what is left of the last few words."""
    n = int(np.searchsorted(NOTES[:, 0], t + .004, "right"))
    for k in range(max(0, n - 4), n):
        a = max(0.0, float(t - NOTES[k, 0]))
        if a >= life:
            continue
        x, size = float(NOTES[k, 2]) * PX, 12 + far * (a / life) ** .62
        i, j = max(0, int(x + 256 - size - 5)), min(W, int(x + 256 + size + 6))
        if j <= i:
            continue
        dx, dy = X[:, i:j] - x, (Y - y) * 4.0
        dx2, dy2 = dx * dx, dy * dy
        q = np.sqrt(dx2 + dy2) + 1e-3
        d = np.abs(q - size) * q / np.sqrt(dx2 + 16 * dy2 + 1)                              # in real pixels, though the ring lies flat
        v = (np.clip(1.9 - d * (.75 + .4 * a), 0, 1) * ((1 - a / life) ** 1.3 * gain))[..., None]
        pic[:, i:j] *= 1 - v
        pic[:, i:j] += v * AMBER


def hiss(pic, t, gain=1.0):
    """Her s and t: spray, thrown up from the place where she is."""
    k, j = R.spray(t)
    if k > .05:
        a = t - R.SPRAY[j, 0] + .02
        x = at100(LAMP_X, t) * PX
        pic += S.tint(np.minimum(1, S.sparks(a % .34, 34, 90 + j * 3 + int(a / .34), x, -6, 330, 90, 75, 520, .5, 1.0, .02, 60) * k * gain), FOAM)


# ── the sea, from above ───────────────────────────────────────────────────────────────────

def seams(t, k=1.0):
    """Light on moving water."""
    a = X * .016 * k + 1.1 * np.sin(Y * .07 + t * .6)
    b = Y * .085 * k + 1.3 * np.sin(X * .013 * k - t * .5)
    p = 1 - np.abs(np.sin(a * 2 + .8 * np.sin(b * 2)))
    q = 1 - np.abs(np.sin(b * 2 - .7 * np.sin(a * 2.6)))
    return p * p * p * .6 + q * q * q * .5


def coast(t, wet, rough=1.0):
    """How far every pixel is behind the water line, in pixels; wet 0..8, as on the ceiling: the sea comes from the top edge."""
    line = 34 - 68 * wet / 8 + rough * (6 * np.sin(X * .017 + t * .7) + 3.5 * np.sin(X * .043 - t * 1.1) + 1.6 * np.sin(X * .11 + t * 1.9))
    return Y - line


def water(d, t, near=.9, far=.35, reach=26.0, k=1.0):
    return S.fill(-d, 1.5) * (far + (near - far) * np.exp(-np.maximum(d, 0) / reach)) * (.62 + .75 * seams(t, k))


def foam(d, w=4.0):
    return np.exp(-(d / w) ** 2)


def gleam(q, m, pic):
    """Black water. Her light in it, her words as rings. With every second bar one cold line at the far edge takes a breath."""
    t = m.pos
    chord = (q.beat - .8) % 8
    breath = ease(chord, 0, 1.5) * exp(-chord / 5)
    u = max(0.0, q.beat - 1) / 32
    rise = ease(q.beat, 26.8, 32)
    line = np.exp(-(X / (70 + 170 * u + 50 * breath)) ** 4) * S.stroke(Y - 27 - 1.6 * np.sin(X * .03 + t), 2 + 4 * breath) * (.25 + .5 * breath + .2 * u)
    if rise > 0:                                                    # 8:4: it has thought about it
        d = coast(t * 3, 3.4 * rise * rise)
        line = np.maximum(line, water(d, t * 3, .6, .2) * rise + foam(d) * rise)
    pic += dye(line, JADE)
    away = 1 - .7 * ease(t, 13.9, 14.9)
    rings(pic, t, .9 * away)
    reflection(pic, t, ease(t, 1.45, 1.6) * away)
    hiss(pic, t)


def laps(q, m, pic):
    """The sub: four waves run down over the picture, each further, and drain. Her light stays where it is, on wet sand and on water."""
    i, b = int(q.beat // 8), q.beat % 8
    rest, high = (.7, 1.3, 1.8, 2.3, 2.3)[i], (3.4, 4.6, 5.6, 6.6, 6.6)[i]
    rush, sub = ease(b, 0, .9), m.level("sub") / .75
    old = (.7, .7, 1.3, 1.8, 2.3)[i]
    glide = ease(q.beat, 30.9, 32)
    up = rush * ease(sub, .1, 1.0)
    d = coast(m.pos, old + (rest - old) * rush + (high - rest) * up + 2.0 * glide)
    pic += dye(water(d, m.pos, .55 + .35 * up, .14) + foam(d) * (.8 * exp(-b / 1.2) + .16 + .4 * glide), JADE)
    rings(pic, m.pos, .85)
    reflection(pic, m.pos)
    hiss(pic, m.pos)


def mirror(q, m, pic):
    """She is alone, and it is still: nothing but her. The rings of her words run to the edges before the next one falls."""
    rise = ease(m.pos, 39.4, 41.75)
    d = coast(m.pos * .4, 2 + 3.2 * rise ** 2, .5)
    pic += dye(water(d, m.pos * .5, .3 + .3 * rise, .12) + foam(d, 2.5) * (.10 + .7 * rise ** 2), JADE)
    rings(pic, m.pos, 1.0, 2.2, 250)
    reflection(pic, m.pos, 1.0, 1.25, .05)
    carried(pic, m)
    hiss(pic, m.pos)


def shallows(q, m, pic):
    """The water is here. The bass runs through it toward us as bands of light; each clap throws its foam in from one side, left, right."""
    b = q.beat
    wet = 3.4 + .6 * (b // 8) + .6 * ease(b % 8, 0, 1)
    d = coast(m.pos, wet)
    late = np.array([m.level("bass", .42 * k / 63) for k in range(0, 64, 3)], np.float32)
    band = np.interp(np.arange(64), np.arange(0, 64, 3), late)[:, None].astype(np.float32)
    side = 1 if int(b) % 2 else -1
    clap = exp(-(b % 1) * T.beat_s / .12) * (b > .9)
    h = water(d, m.pos, 1.0, .5, 40) * (.18 + .75 * band ** 2) + foam(d, 3) * .15
    h = h + foam(d - 9 * (1 - clap), 7) * clap * soft(X * side / 150 + .55) * (.6 + .9 * S.noise(X / 9, Y / 7 + int(b) * 3.3, 0))
    pic += dye(h, JADE)
    reflection(pic, m.pos, .95)
    rings(pic, m.pos, .55)


def tremble(m, d, gain=1.0):
    """The bass that shakes in sixteenths: every shake is a bar of light that comes toward us."""
    v = np.array([max(m.level("sub", .30 * k / 63), m.level("bass", .30 * k / 63)) for k in range(0, 64, 2)], np.float32)
    band = np.interp(np.arange(64), np.arange(0, 64, 2), v)[:, None].astype(np.float32)
    return water(d, m.pos, 1.0, .72, 60) * (.12 + 1.0 * band ** 2.6) * gain


def breakers(q, m, pic):
    """The wave that passed over the heads comes in at the top edge exactly on the kick and runs down over the picture."""
    b = q.beat
    d = coast(m.pos, 6.0 + q.u)
    a = (b % 2) * T.beat_s
    h = tremble(m, d)
    front = 34 - 90 * min(1, a / .3) ** .8 + 5 * np.sin(X * .02 + b)
    h = h + np.where(Y > front, np.exp(-(Y - front) / 26), np.exp(-((Y - front) / 4) ** 2)) * 1.25 * exp(-a / .2)
    clap = exp(-(b % 1) * T.beat_s / .1) * (b % 2 >= 1)
    h = h + clap * np.exp(-((XX * (1 if b % 4 < 2 else -1) - 190) / 90) ** 2) * (.4 + .9 * S.noise(X / 9, Y / 7 + int(b) * 3.3, 0))
    pic += dye(h, JADE)
    reflection(pic, m.pos, .95)
    rings(pic, m.pos, .5)


def nothing(q, m, pic):
    """A beat of nothing; then she breathes in, and there is a glow without a place."""
    k = ease(m.pos, 61.74, 62.0)
    if k:
        put(pic, np.exp(-(X / (30 + 170 * k)) ** 2) * S.stroke(Y + 2 * np.sin(X * .05 + 8 * m.pos), 2 + 5 * k) * k, AMBER)


def swell(q, m, pic):
    """Every kick lifts it: the whole sea jumps nearer and turns from jade by way of blue to violet."""
    b, u = q.beat, q.u
    a = (b % 1) * T.beat_s
    kick, dark = exp(-a / .14), ease(u, .35, 1)
    h = tremble(m, coast(m.pos * 1.3, 7.0 + 1.4 * u + .4 * kick), .9)
    for k in (0, .5) if b >= 8 else (0,):
        front = 40 - 90 * ((b + k) % 1)
        h = h + np.exp(-((Y - front - 5 * np.sin(X * .02 + int(b))) / 7) ** 2) * (.6 + .3 * u)
    h = h * (.75 + .35 * kick)
    pic += dye(h, JADE, NIGHT, dark * 2) if dark < .5 else dye(h, NIGHT, STORM, dark * 2 - 1)
    reflection(pic, m.pos, .95, 1 + .5 * u)


def soar(q, m, pic):
    """The water is black and wide, and only she is on it: the column has fallen over and is a road from edge to edge. Kicks without a bottom: thin rings of violet, each smaller."""
    b, t = q.beat, m.pos
    i, a = since(m.beat, R.FAR_KICKS)
    size = (260 - 130 * q.u) * (1 - exp(-a / .16))
    dx, dy = X, (Y + 2) * 4.2
    r = np.sqrt(dx * dx + dy * dy) + 1e-3
    pic += dye(np.clip(2.4 - np.abs(r - size) * r / np.sqrt(dx * dx + 17.6 * dy * dy + 1) * .6, 0, 1) * exp(-a / .3) * (1 - .4 * q.u), STORM)
    on, x = at100(LAMP_ON, t), at100(LAMP_X, t) * PX
    wide = (50 + 190 * ease(b, 0, 12)) * (.55 + .45 * on)
    ripple = np.sin(Y * .8 - t * 3 + 1.2 * np.sin(X * .035 + t * 1.1)) + .5 * np.sin(X * .13 - t * 2 + Y * .4)
    k = np.exp(-((X - x * .5) / wide) ** 2) * np.exp(-((Y + 2) / 13) ** 2) * soft(ripple * .55 + .45) * (.12 + .88 * on)
    put(pic, k, AMBER)
    pic += (CANDLE - AMBER) * np.clip(k - .6, 0, 1)[..., None] * 1.8
    rings(pic, t, .6, 1.8, 230)
    carried(pic, m)


def gather(q, m, pic):
    """The camera sinks to the line. Every stroke of the roll is a line that has come a step higher; they crowd toward the middle, until in the trough there is only that one line, and it trembles."""
    b = q.beat
    fast = b >= 8
    n = int((b - 8) * 4 + 16.03 if fast else b * 2 + .03)
    f = ((b * 4) if fast else b * 2) % 1
    trough = ease(b, 11.8, 15.2)
    h = 0.0
    for k in range(5):                                              # five lines on their way from the bottom edge to the middle
        p = ((n + k * 8 / 5) % 8 + ease(f, 0, .3)) / 9
        y = LOW + 36 * p ** .7
        h = h + np.exp(-((Y - y - (4 - 3 * p) * np.sin(X * .025 + n + k)) / (1.6 + 1.5 * (1 - p))) ** 2) * (.35 + .5 * p + .3 * exp(-f * 3) * (k == n % 5))
    h = h * (1 - trough)
    shake = (.6 + 3.5 * trough * (1 if int(b * 8) % 2 else -1)) * np.sin(X * .09 + n * 1.7)
    line = np.exp(-((Y - 4 - shake) / (1.4 + 1.2 * trough)) ** 2) * (.4 + .85 * trough) * soft((40 + 280 * ease(b, 0, 14) - np.abs(X)) / 40)
    if b < 15.75:
        pic += dye(h + line, STORM)
        reflection(pic, m.pos, .9 * (1 - ease(b, 8, 14)), .8)


# ── at the line: the wall as eight strings ────────────────────────────────────────────────
_BAND = ((np.arange(H) % 8) - 3.5)[:, None].astype(np.float32)               # every voice has eight rows of the screen
_VOICE = np.arange(H) // 8                                                    # high ones on top


def strings(t, c, comb, thick=1.5):
    """The eight voices of the chord. Each swings as fast as it beats in the recording, high ones short and close, low ones long and wide."""
    wave = np.cos(R.RIBS * .8 * X / 256 + comb * (1.3 + .5 * V8[:, None])) * np.cos(TAU * R.RATE * t + V8[:, None])
    d = np.abs(_BAND + 3.0 * wave[_VOICE])
    return np.clip(thick + .5 - d, 0, 1) * (.62 + .34 * np.abs(wave))[_VOICE] + .30 * np.exp(-d / 2.4)


def sound(m, c, comb=None):
    """The chord as light on the whole screen, cut as it is cut, 0.0 where it is silent."""
    if not c.kind or c.kind in "zlvth":
        return 0.0
    k, t = c.kind, m.pos
    comb = c.n if comb is None else comb
    hit = c.loud
    if k == "m":
        ring = exp(-c.age / .55)
        out = 0.0                                                                  # rods of glass that hang from the triangle, each as long as it is low
        for j, x in enumerate((-.8, -.42, .04, .38, .77)):
            long = (58, 34, 50, 26, 42)[j]
            out = out + np.clip((3.4 - 2 * (32 - Y) / long) * (.7 + .5 * ring) - np.abs(X - x * 256), 0, 1) * np.clip((Y - 32 + long) / 3, 0, 1)
        return out * (.35 + .95 * ring) * (.85 + .15 * np.sin(Y * .35 + 30 * t))
    s = strings(t, c, comb, 1.2 if k == "o" else 1.5)
    if k == "o":
        return s * soft((160 - np.abs(X)) / 24) * hit
    if k == "c":
        return (.62 + .3 * np.cos(X * .02 + comb * 2.1 + _VOICE[:, None] * .8)) * hit
    if k == "g":
        return (.5 * s + 1.1 * soft(S.noise(X / 7 + 30 * t, Y / 5 + 9 * t, t * 9) * 3 - 1.35)) * hit
    if k == "r":
        return s * soft((64 * c.u * 1.15 - (Y - LOW)) / 6) * (.75 + .4 * c.u)
    if k == "f":
        return s * soft((64 * (1 - c.u ** 1.3) - (Y - LOW)) / 6 + .5)
    return s * hit


def surface(m, y0, kick, lean=0.0, power=1.0):
    """The line itself, a height for every column: a kick drives a hole into the middle of it, that runs out to both sides as a wave."""
    x, t = X[0], m.pos
    line = y0 + lean * x + 1.6 * np.sin(x * .045 + 2.2 * t) + 1.2 * np.sin(x * .11 - 3.1 * t)
    if kick < .8:
        run = np.abs(x) - 900 * kick
        line = line + power * (13 * np.exp(-(run / 34) ** 2) * exp(-kick / .3) - 26 * np.exp(-(x / (50 + 500 * kick)) ** 2) * exp(-kick / .07))
    return line


def strike(pic, n, age, gain=1.0, top=32.0, low=0.0, sx=1.0, dx=0.0, color=STORM):
    """Lightning: it comes off the ceiling at the place where the bolt up there ends, forks, and goes down to the line."""
    a = (max(exp(-age / .07), .8 * exp(-(age - .1) / .13) if age > .1 else 0.0)) * gain
    if a < .03:
        return
    x0 = R.zigzag(n % 64)[0][0] * 220 * sx + dx
    q, d = S.dice(300 + n, 2, 9), np.full((H, W), 99.0, np.float32)
    for part, m_ in ((0, 9), (1, 5)):                                # the stroke and its branch
        xs = x0 + np.cumsum(np.r_[0, (q[part, :m_] - .5) * 2]) * 26 * (1 if part == 0 else 1.7)
        ys = np.linspace(top, low, m_ + 1) + np.r_[0, (q[part, ::-1][:m_] - .5) * 5]
        for k in range(m_):
            i, j = max(0, int(min(xs[k], xs[k + 1]) + 256 - 30)), min(W, int(max(xs[k], xs[k + 1]) + 256 + 30))
            if j > i:
                seg = S.line(xs[k], ys[k], xs[k + 1], ys[k + 1], (X[:, i:j], Y)) + 1.0 * part
                d[:, i:j] = np.minimum(d[:, i:j], seg)
    pic *= 1 - .8 * exp(-(age / .1) ** 2)
    pic += dye(np.exp(-d / 6) * (d < 24) * a * .95, color)
    put(pic, np.clip(2.0 - d, 0, 1) * min(1, a * 1.2), FOAM)


def crumbs(pic, m, c, sea, y0=4.0, light=FOAM):
    """What stands alone in the holes: drops, the lone line, tom and whistle, hats."""
    t = m.pos
    if c.last == "z" and c.age < .3:                                  # one drop falls, and where it lands the water jumps
        x, fall = (CHANCE[3, c.n % 256] - .5) * 1.7 * 256, 34 - (34 - y0) * min(1, c.age / .07)
        k = np.clip(3 - np.abs(X - x), 0, 1) * (Y > fall) * np.clip(1 - (Y - fall) / 46, 0, 1) * exp(-max(0, c.age - .05) / .04)
        a = max(0.0, c.age - .05)
        k = k + np.clip(2.2 - np.abs(np.hypot(X - x, (Y - y0) * 1.6) - 160 * a), 0, 1) * (Y > y0 - 6) * exp(-a / .07) * (a > 0)
        put(pic, k, light)
    if c.kind == "l":
        y = y0 + (30 - y0) * c.u
        k = np.exp(-((Y - y - .8 * np.sin(X * .16 + 40 * t)) / 1.8) ** 2) * soft((60 + 230 * c.u - np.abs(X)) / 30)
        put(pic, k, light)
    if c.kind == "v":
        j = int(m.beat * 8)
        put(pic, S.stroke(Y - 17, 5) * (np.sin(X * .125 + j * pi * .5) > .1) + .5 * S.stroke(Y + 1, 3) * (np.sin(X * .125 + (j + 2) * pi * .5) > .1), light)
    if c.last == "t" and c.age < .5:
        pic += dye(S.fill(Y - LOW - 30 * exp(-c.age / .12)) * 1.15 * exp(-c.age / .15) + 0 * X, sea)
    i, a = since(m.beat, R.TICKS)
    if a < .12:
        d = S.disc((-1.05 + .7 * (i % 4)) * PX, 20, 4)
        put(pic, (S.fill(d) + .5 * np.exp(-np.maximum(d, 0) / 5)) * exp(-a / .06), light)
    if any(p <= m.bar < q for p, q in R.TRILL):
        q = S.dice(7000 + int(m.beat * 8 + .05) % 97, 2, 14)
        pic += S.tint(np.minimum(1, S.dots((q[0] - .5) * W, 6 + q[1] * 24, 1.0, 1.6)), light)


def cry(pic, m, c):
    """Her one torn syllable: the lamp itself, a mouth of amber from edge to edge of the picture, ragged like a scream."""
    if c.last != "h" or c.age > .9 or (c.gone > .05 and c.beats < 1):
        return
    k = exp(-c.gone / .12) * (.72 + .4 * exp(-c.age / .1))
    q = S.dice(400 + c.n * 3 + int(m.pos * 16), 2, W // 16 + 1)
    wide = 120 + 130 * (1 - exp(-c.age / .08))
    lens = (24 + 40 * exp(-c.age / .1)) * np.maximum(0, 1 - (X[0] / wide) ** 2) ** .8
    up, down = (lens * (1 - .5 * np.interp(np.arange(W), np.arange(0, W + 16, 16), v)) for v in q)
    d = np.where(Y > 0, Y - up, -Y - down)
    on = (lens > .5)[None]
    pic *= 1 - .9 * k
    put(pic, np.clip(.5 - d / 3, 0, 1) * on * k, AMBER)
    put(pic, np.clip(.5 - (d + lens * .5) / 5, 0, 1) * on * k, CANDLE)


HEIGHT = {49: 4.0, 50: 4.0, 51: 5.0, 52: 5.0, 53: 12.0, 54: 12.0, 55: 19.0, 56: 19.0}          # the wave comes nearer: the line stands higher


def flood(m, c, line, sub, sea, gain=1.0, comb=None):
    """Everything under the line: the strings of the chord, or only the deep glow of the sub; and the line itself, white while the chord sounds."""
    d = Y - line[None]
    in_ = S.fill(d, 1.5)
    v = sound(m, c, comb)
    cut = isinstance(v, float)
    h = in_ * (.40 * sub * sub * np.clip(1 + (Y - 10) / 60, .3, 1) if cut else .84 * v + .12 + .1 * sub) * gain
    if c.kind != "m":
        h = np.maximum(h, np.clip(2.6 - np.abs(d), 0, 1) * (1.3 if not cut else .55 * sub))
    return dye(h, sea)


def storm(q, m, pic):
    """The picture is cut in half. Under the line stand the eight strings of the held wall; nothing moves but their trembling. Then black, the first blow, and lightning. Each cut of the chord cuts them all;
    the line stands higher with every phrase, and at the end there is little air left."""
    b, (k, kick), (n, crack) = R.drop(m)
    c, sub = Chop(m.beat), m.level("sub")
    y0 = HEIGHT[min(56, int(m.bar + 1e-6))] + 3 * ease(b, 1, 6) * (b < 6)
    if c.kind or sub > .3 or kick < .2:
        if c.kind not in ("l", "v", "h"):
            pic += flood(m, c, surface(m, y0, kick if b > .5 else 9), sub, STORM, comb=0 if b < 6 else None)
    strike(pic, n, crack, 1.1 * (bool(c.kind) or crack < .1), low=y0 - 4)
    crumbs(pic, m, c, STORM, y0)
    cry(pic, m, c)
    if k == 0 and kick < .2:
        put(pic, exp(-kick / .06) + 0 * X, FOAM)


def thunder(q, m, pic):
    """One thing at a time. The boom is a black hill of water that lifts in the dark and sinks; glass; the lightning that repeats and walks away, smaller each time; and three strokes that fall: high, lower, down."""
    b, (k, kick), (n, crack) = R.drop(m)
    c, b, sub = Chop(m.beat), b - 32, m.level("sub")
    top = LOW + 44 * ease(kick, 0, .14) * exp(-max(0.0, kick - .2) / .3) * np.exp(-(X[0] / 170) ** 2)
    shake = .55 + .6 * S.noise(X / 26, Y / 6 + 9 * m.pos, 9 * m.pos)
    pic += dye(S.fill(Y - top[None], 2) * shake * (.35 + .6 * sub) + np.clip(2.4 - np.abs(Y - top[None]), 0, 1) * (top[None] > LOW + 2) * exp(-kick / .35), STORM)
    if c.kind == "m":
        pic += dye(sound(m, c) * 1.3, STORM)
    if 2 <= b < 3.4:
        e = int(crack / (T.beat_s / 8))
        if e < 9:
            f = .78 ** e
            strike(pic, 21 + e, crack % (T.beat_s / 8), 1.2 * f ** .7, 32, 32 - 62 * f, .5 * f, -150 + 48 * e)
    elif b >= 6:
        j = 0 if b < 6.45 else 1 if b < 7.1 else 2
        strike(pic, 33 + n, crack, 1.2 * (crack < .11), (32, 14, -2)[j], (12, -6, -32)[j], .5, (-150, 0, 150)[j])
        q = np.hypot((X - (-150, 0, 150)[j]) / 6, Y - (12, -6, -28)[j])           # where it hits something it leaves a ring
        put(pic, S.stroke(q - 3 - 60 * crack, 2) * exp(-crack / .1), FOAM)


def rolling(q, m, pic):
    """The ship: the line leans to one side for the kick and to the other for the snare, and with it all eight strings. Where the chord is cut out one sees only the line, over the black of the sub."""
    b, (k, kick), (n, crack) = R.drop(m)
    c, sub = Chop(m.beat), m.level("sub")
    lean = cos(TAU * (b % 4) / 4)
    lean = (1 if lean > 0 else -1) * abs(lean) ** .6
    if c.kind != "l":
        line = surface(m, 0 + 7 * heave(m), kick, .105 * lean, .8)
        pic += flood(m, c, line, sub, STORM)
    strike(pic, n + 7, crack, 1.1 * (bool(c.kind) or crack < .1), low=-6)
    crumbs(pic, m, c, STORM, 0)


TITLE = "RISING TIDES"
SINK = (7, 2, 9, 0, 5, 10, 3, 8, 1, 6, 4)                   # which letter goes when: never so that half the title is left standing


def moored(t, x, level):
    """Every letter is a hull. On the ground it stands upright; once the water is up to it, it bobs and leans with the waves; when the water goes it keels over, and one after another they sink. x: beats since the climb began."""
    up = min(1.0, max(0.0, (level - .45) / .3))

    def move(l, n):
        c = l.x + l.wide / 2
        a = max(0.0, (x - 5.0 - .5 * SINK[l.i]) * T.beat_s)                                   # seconds since it began to sink
        side = 1 if SINK[l.i] % 2 else -1
        roll = up * (.07 * sin(2.6 * t + c * .021) + .05 * sin(4.3 * t - c * .034))
        keel = side * .13 * ease(x, 4, 9) * (1 - .5 * up)
        dy = up * (2.4 * sin(3.1 * t + c * .03) + 1.6 * sin(5.0 * t - c * .017) + 1.5) - 3 * (1 - up) - 26 * a - 90 * a * a
        return None if a > 1.0 else S.Move(dx=up * 2.0 * sin(1.7 * t + c * .05) + 9 * side * a, dy=dy, lean=.5 * roll, turn=roll + keel + side * .9 * a)
    return move


def afloat(pic, m, bar):
    """RISING TIDES in the climb before the storm runs out: eleven hulls on dry ground. The sub climbs, the water runs through all of them, takes them off the ground and rocks them; the sub falls, and it leaves them."""
    x, t = m.beat - (bar - 1) * 4 - 2, m.pos
    level = x / 2 if x < 2 else R.low_tide(m, bar + 1)
    line = -34 + 52 * level + (1 + 1.6 * level) * (1.6 * np.sin(X * .031 + 4.2 * t) + 1.1 * np.sin(X * .083 - 6.1 * t))
    d = S.letters(TITLE, 47, y=-1, width=490, each=moored(t, x, level))
    gone = 1 - ease(x, 10.2, 11.8)
    wet, light = S.fill(Y - line, 1.5), seams(t * 2, 1.4)
    skin = np.clip(2.3 - np.abs(Y - line), 0, 1)
    sea = (wet * (.10 + .24 * light) + .8 * skin) * (1 - S.fill(d - 5, 4))                    # the water between them, dark, so that they stand out
    hull = S.fill(d) * wet * (.82 + .36 * light) + S.stroke(d, 2.4) * (1 - wet) * (.72 + .5 * exp(-x * T.beat_s / .12))
    hull = np.maximum(hull, S.fill(d - 2) * skin * 1.3)
    pic += dye(np.maximum(sea * ease(level, 0, .15), hull) * gone, STORM)


def on_water(pic, d, t, calm, sea=0.0, gain=1.0):
    """Letters that are nothing but light lying on the water, seen from above: every row of them is pushed aside by a ripple. calm 1: one can read them, 0: broken to glitter. sea: how much lit water there is round them."""
    rough = 1 - calm
    push = (2.0 + 34 * rough) * (.62 * np.sin(Y[:, 0] * .33 + 3.1 * t) + .38 * np.sin(Y[:, 0] * .87 - 5.3 * t))
    at = np.clip(np.arange(W) - np.rint(push).astype(int)[:, None], 0, W - 1)
    d = np.take_along_axis(d, at, 1)
    k = np.clip(1.05 - d * .55, 0, 1) + .32 * np.clip(1 - d * .16, 0, 1) ** 2 * (d > 0)
    dash = .5 + .5 * np.sin(Y * .82 - 4.2 * t + .9 * np.sin(X * .045 + 1.3 * t))
    k = k * np.clip(1 - (.22 + 1.5 * rough) * dash, 0, 1) * gain
    if sea > 0:
        pic += dye((.10 + .46 * seams(t * 1.4, 1.2)) * (1 - np.minimum(1, k * 1.8)) * sea, GOLD)
    k = np.minimum(1, k)[..., None]
    pic *= 1 - k
    pic += k * (AMBER + (CANDLE - AMBER) * np.clip(-.1 - d * .25, 0, 1)[..., None])


def sunlit(pic, m, bar):
    """RISING TIDES once more, half a song later, and now it is no fleet but light: the sun lays it on the sea, and we look down on it. In the climb it comes together out of the glitter; then the tide takes it along, letter from letter, and it is glitter again."""
    x, t = m.beat - (bar - 1) * 4 - 2, m.pos
    calm = ease(x, 0, 1.1) * (1 - ease(x, 4.8, 10))
    away = max(0.0, x - 3.0)

    def drift(l, n):
        c = l.i - 5
        return S.Move(dx=-22 + 8 * x + .55 * c * away ** 1.5, dy=4 * sin(1.9 * t + l.i * .8) + .16 * away ** 2 + (l.i % 3 - 1) * .5 * away, sy=1 - .03 * away)
    here = 1 - ease(x, 8.5, 11.5)
    on_water(pic, S.letters(TITLE, 42, width=424, each=drift), t, calm, ease(x, .1, .8) * here, here)
    glint = np.exp(-((X - 420 * (x / 2.2) + 260 + Y * .8) / 26) ** 2)                # the sun runs over it once
    if x < 3:
        pic *= 1 + .5 * glint[..., None]


def carried(pic, m, gain=1.0):
    """If the owner's recording knows what she sings, the word lies in her light for as long as she sings it, at the place of her note, and the next ring takes it away. Without words: nothing."""
    x = m.line(.25)
    if x is None:
        return 0.0
    w = next((w for w in reversed(x.words) if w.start <= m.pos), None)
    if w is None or m.pos > w.end + .22 or not S.can_spell(w.text):
        return 0.0
    calm = ease(m.pos - w.start, -.05, .12) * (1 - ease(m.pos, w.end, w.end + .22))
    last = S.layout(w.text, 40, align=0, wide=.5)[0][-1]
    wide = min(460.0, last.x + last.wide)
    here = float(np.clip(at100(LAMP_X, m.pos) * PX, wide / 2 - 246, 246 - wide / 2))
    sway = lambda l, n: S.Move(dy=2.5 * sin(3 * m.pos + l.i), turn=.05 * sin(2.3 * m.pos + 1.1 * l.i))  # noqa: E731
    pic *= 1 - .75 * calm * gain
    on_water(pic, S.letters(w.text, 40, here, width=wide, each=sway), m.pos, calm, 0, .85 * gain * calm)
    return calm


def brink(q, m, pic):
    """The chord opens like an eye, in three blinks. Then the sub climbs, and it takes the title off the ground."""
    b, (k, kick), (n, crack) = R.drop(m)
    c, sub = Chop(m.beat), m.level("sub")
    if b < 58:
        wide = 30 + 230 * ease(b, 56.3, 57.9)
        lid = 31 * np.maximum(0, 1 - (X / wide) ** 2) * (.45 + .55 * ease(b, 56.3, 57.9))
        d = np.abs(Y) - lid
        v = sound(m, c)
        h = S.fill(d, 1.5) * (lid > .5) * (v * .95 if not isinstance(v, float) else 0) + np.clip(2.4 - np.abs(d), 0, 1) * (lid > .5) * bool(c.kind)
        pic += dye(np.maximum(h, S.fill(Y - LOW - 34 * exp(-kick / .1)) * exp(-kick / .12)), STORM)
    elif c.kind == "r":
        afloat(pic, m, 64)
    else:
        pic += flood(m, c, surface(m, 6, kick), sub, STORM)
    strike(pic, n + 9, crack, 1.1 if b < 62 else .7, low=0)
    crumbs(pic, m, c, STORM, 0)


# ── low water, night, and the sea that draws back ─────────────────────────────────────────

def pools(pic, m, gain=1.0, live=1.2):
    """Pools on the sand, seen from above: the same notes as on the strips, near ones low, far ones high. The new one is full of light, of the ones before only the edge is left."""
    if gain <= 0:
        return
    out = np.zeros((H, W), np.float32)
    for i, row, x, a, left in R.pools_of(m.pos, live)[-4:]:
        cx, cy, w = x * PX, -22 + row * 6.2, 24 + 46 * ease(a, 0, .6)
        j0, j1 = max(0, int(cx + 256 - w * 2)), min(W, int(cx + 256 + w * 2))
        if j1 <= j0:
            continue
        r = np.hypot((X[:, j0:j1] - cx) / w, (Y - cy) / (w * .2))
        k = np.clip((1 - r) * 5, 0, 1) * (.2 + .9 * exp(-a / .14)) * exp(-a / .2) + np.clip(1.6 - np.abs(r - 1.05 - .35 * a) * w * .32, 0, 1) * .8 * left
        out[:, j0:j1] = np.maximum(out[:, j0:j1], k)
    put(pic, out * gain, AMBER)
    pic += (CANDLE - AMBER) * np.clip(out * gain - .7, 0, 1)[..., None] * 1.8


def ebb(q, m, pic):
    """The water goes as the sub falls, and the hulls sink one after another. What is left on the sand is hers."""
    b = q.beat
    if b < 10:
        afloat(pic, m, 64)
    pools(pic, m, ease(b, 6, 11))
    i, a = since(m.beat, R.FAR_KICKS)
    k = exp(-a / .24) * ease(b, 8, 26) * (1 - ease(b, 31.2, 31.9))
    if k > .02:
        pic += dye(S.fill(-(Y - 32 + 13 * k + 2 * np.sin(X * .03 + i))) * k * .9, NIGHT)            # the next tide looks over the far edge
    hiss(pic, m.pos, .8)


def beam_x(m, beats, reach=64.0):
    return -np.tan(np.radians(R.beam_at(m.beat, beats, reach))) * 150


def beam(m, beats):
    """The lighthouse on the water: where the head up there looks, a wedge of glitter lies."""
    w = 14 + (32 - Y) * .55
    return np.exp(-((X - beam_x(m, beats) * (1 + (32 - Y) / 90)) / w) ** 2)


def tidewater(q, m, pic):
    """Night. The sea has come back, deep blue. Kicks are waves that run in from the far edge and push the line down, claps are foam, and the lighthouse lays a wedge of glitter over it. Where the sub has
    holes the water is black. In 76 and 84 it stands up in light blue; from 78 on it is only outlines, until the sub is back."""
    b = m.beat - 72 * 4
    k, kick = since(b % 32, R.VERSE_KICKS)
    clap = exp(-((b - 1) % 2) * T.beat_s / .13)
    sub = max(m.level("sub") if kick > .16 or b % 4 > 3.4 else 0, .8 * exp(-kick / .12))
    high = 15 <= b % 32 < 16
    d = coast(m.pos, 3.2 + 4.4 * ease(b / 64, 0, .92) + .7 * exp(-kick / .3) + 1.6 * high)
    glitter = seams(m.pos, 1.0)
    h = S.fill(-d, 1.5) * (.10 + .55 * sub * np.exp(-np.maximum(d, 0) / 70) + (.45 if high else 0)) * (.55 + .8 * glitter)
    front = 36 - 74 * min(1, kick / .42) + 4 * np.sin(X * .021 + k) + 2 * np.sin(X * .057 - k * 2)
    h = h + S.fill(-d - 3) * np.where(Y > front, np.exp(-(Y - front) / 14), np.exp(-((Y - front) / 3) ** 2)) * .95 * exp(-max(0, kick - .3) / .12)
    side = 1 if int((b + 1) // 2) % 2 else -1
    h = h + foam(d, 3) * .28 + foam(d - 7 * (1 - clap), 6) * clap * 1.1 * soft(X * side / 170 + .7) * (.45 + .9 * S.noise(X / 9, Y / 7 + int(b) * 3.3, 0))
    light = beam(m, 8) * S.fill(-d) * (.12 + .9 * glitter)
    pic += dye(h + .75 * light, NIGHT, DEEP, 1.0 * high)
    reflection(pic, m.pos, .95, 1.0 + .5 * (b % 32 > 28))
    if b % 32 > 28:
        rings(pic, m.pos, .7, 1.8, 230)


def drawback(q, m, pic):
    """The sea draws back to the far edge, an eighth with each of the eight chords, and it packs its light into what is left. After it runs the sand, in lines that are dragged away once a beat and in 32nds of glitter. At the last chord it is one white
    line far out; and then it isn't a line any more: it stands up."""
    b = q.beat
    i, c, pack = R.packed(b)
    speed = ease(m.bpm, 134, 158)
    wet = 8.2 - 7.5 * pack
    d = coast(m.pos, wet, 1 - .85 * pack)
    h = S.fill(-d, 1.5) * (.34 + .75 * pack ** 1.3 + .22 * exp(-(b % 1) / .4) + .4 * exp(-c / .5)) * (.6 + .6 * seams(m.pos, 1.0 + pack) * (1 - pack))
    h = h + foam(d, 2.6 + pack) * (.45 + .8 * pack)
    p = (b % 1) ** .8                                               # dragged sand
    drag = np.exp(-((((Y - LOW - 3 * np.sin(X * .02 + int(b))) / 64 - p + .25) % .5 - .25) / .028) ** 2) * soft(S.noise(X / 60 + int(b) * 7, Y * 0, 0) * 5 - 2.4)
    q, j = S.dice(1789, 4, 170), int(b * 8)                          # grains: they run after it, and with every 32nd another eighth of them catches the light
    lit = np.where(np.arange(170) % 8 == j % 8, 1.0, .16) * (.4 + .5 * speed)
    gx = (q[0] - .5) * W + 5 * np.sin(b * .8 + q[3] * 6)
    gy = LOW + 64 * ((q[1] + (.12 + .1 * q[2]) * b) % 1)
    far = beam_x(m, 8 if b < 32 else 4) if b < 60 else -999
    lit = lit + 1.3 * np.exp(-((gx - far) / 34) ** 2)                # and all of them where the lighthouse looks
    h = h + S.fill(d) * (drag * (.42 + .2 * speed) + np.minimum(1.2, S.dots(gx, gy, lit, 1.3)))
    if 45.4 <= b < 48:                                               # the low line that falls
        h = h + S.fill(d) * np.exp(-((Y - 30 + 62 * (b - 45.5) / 2.4) / 2.5) ** 2) * .9
    stand = ease(b, 57.5, 64) ** 2
    if stand > 0:
        jag = 3 * stand * np.sin(X * .19 + 23 * m.pos)
        h = h + S.fill(np.abs(Y - 28 + 10 * stand) - (2 + 9 * stand) - jag) * (.7 + .5 * stand)
    pic += dye(h, NIGHT, STORM, ease(pack, .3, .75))
    reflection(pic, m.pos, .55 + .45 * pack, 1 + .8 * ease(b, 24, 56))
    rings(pic, m.pos, .3 + .5 * pack, 1.6)


def silence(q, m, pic):
    """The line bursts, runs down over everything once, and dies with the sound. Then really nothing."""
    a, left = m.pos - 175.962, m.level("mid")
    if m.pos > 178.3:
        return
    k, last = since(m.beat - 104 * 4, R.BOOMS)
    front = 30 - 80 * (1 - exp(-a / .16))
    h = np.where(Y > front, 1.0, np.exp(-((Y - front) / 5) ** 2)) * (1.3 * exp(-a / .22) + (.55 * left + .5 * exp(-last / .1) * exp(-a)) * (.3 + .9 * seams(m.pos))) * min(1, left * 3)
    pic += dye(h, STORM)
    put(pic, exp(-a / .06) * .9 + 0 * X, FOAM)


def comes(q, m, pic):
    """Three leaps, and it is over us."""
    b = m.beat - (105 * 4 + 3)
    y, hit, prev = 40.0, 9.0, 40.0
    for (at, _), to in zip(R.LEAPS, (16.0, -8.0, -44.0)):
        if b >= at - .02:
            hit = (b - at) * T.beat_s
            y, prev = prev + (to - prev) * (1 - exp(-max(0.0, hit) / .03)), to
    if b > .06 and not .3 < b < .38:
        d = Y - y - 5 * np.sin(X * .03 + 3 * b) - 2 * np.sin(X * .11)
        pic += dye(S.fill(-d, 2) * (.35 + .9 * np.exp(-np.maximum(d, 0) / 18) * exp(-hit / .15)) + foam(d, 3.5) * 1.3, DEEP)


# ── from below ────────────────────────────────────────────────────────────────────────────
_U = ((XX / (1 + .55 * (32 - YY) / 64) + 256).clip(0, W - 1)).astype(np.int32)          # shafts of light spread as they fall: where each pixel's light came in
_FALL = np.clip(1.02 - (32 - YY) / 105, 0, 1)
_q = S.dice(61, 3, 8, 3)                                                                  # every voice has three shafts, high ones thin: 24 in all, spread over the width as if at random
_AT = (((np.arange(24) * 7 % 24).reshape(8, 3) + .15 + .7 * _q[0]) / 24 - .5) * (W + 40)
_WIDE = (4 + 1.5 * V8)[:, None] * (.7 + .8 * _q[1])


def fan(t, comb):
    """The eight voices as light from somewhere above, for each column: every voice trembles at its own speed, and a cut moves them all."""
    loud = .66 + .5 * np.cos(TAU * R.RATE[:, 0] * t + V8 * 1.9)
    at = _AT + 20 * np.sin(comb * 2.4 + _q[2] * 40) + 6 * np.sin(.6 * t + _AT)
    u = (loud[:, None, None] * np.exp(-((X - at[..., None]) / _WIDE[..., None]) ** 2)).sum((0, 1))
    return (1.12 * u / (.25 + u)).astype(np.float32)


def shafts(m, c, comb=None, still=False):
    """The same eight voices, from below: shafts of light that fall through the surface and tremble, every voice at its own speed. A cut moves them, and where the chord is cut there is no light."""
    if not c.kind or c.kind in "zlvth":
        return 0.0
    k, t = c.kind, m.pos
    comb = c.n if comb is None else comb
    if k == "m":
        return sound(m, c)
    if k == "c":
        return .50 + .26 * np.cos(X * .02 + comb * 2.1 + Y * .06 - 2 * t) + .3 * seams(t * 2)
    s = fan(t, comb)[_U] * _FALL + (.08 + .36 * _FALL) * seams(t * 1.6, 1.3) + .08
    s = s * c.loud
    if k == "o":
        return s * soft((130 - np.abs(X)) / 24)
    if k == "g":
        return .55 * s + .95 * soft(S.noise(X / 7 + 11 * t, Y / 5 - 26 * t, t * 9) * 3 - 1.35)
    if k == "r":
        return s * soft((np.abs(X) - 256 * (1 - 1.15 * c.u)) / 30) * (.7 + .5 * c.u)
    if k == "f":
        return s * soft((256 * (1 - c.u ** 1.2) - np.abs(X)) / 30)
    return s


def ring(kick, speed=5.2, wide=.13):
    f = kick * speed
    return .75 * np.exp(-((FAR - f) / wide) ** 2) * exp(-kick / .25) if kick < .6 else 0.0


def beneath(m, c, sub, kick, sea, window=.3, comb=None, held=False):
    """Looking up: the shafts, the round window through which one sees the sky, and the rings of the blows. The chord is cut: only the window is left, dim over the sub."""
    v = shafts(m, c, comb)
    sky = soft((window - FAR * .55) * 7 + .4)
    if isinstance(v, float):
        h = .36 * sub * sub * (1 - .6 * FAR) + 0 * XX
    else:
        h = .92 * v + .26 * sky
    h = h * (1 - .7 * exp(-kick / .08) * (not held)) + (0 if held else ring(kick))
    return dye(h, sea)


def tear(pic, m, n, age, size, rim, heart):
    """The snare rips the surface open: a crack of light from the middle outwards, wide where it was hit, thin and forked at its ends, that closes again. Every one is torn another way."""
    if age > .36:
        return
    wide = (60 + 230 * size) * (1.02 - exp(-age / .02))
    shut = 1 - ease(age, .09, .34)
    q, at = S.dice(800 + n, 3, 41), np.linspace(0, W, 41)
    slope = np.maximum(0, 1 - np.abs(X[0]) / wide)
    up, down = (slope ** 1.5 * (16 + 40 * size) * shut * (.35 + np.interp(np.arange(W), at, v) ** 1.6) for v in q[:2])
    mid = 9 * (np.interp(np.arange(W), at, q[2]) - .5) * np.minimum(1, 3 * (1 - slope))
    y = Y - mid
    d = np.where(y > 0, y - up - 1.2 * (slope > 0), -y - down - 1.2 * (slope > 0))
    taper = np.minimum(1, slope * 6)[None]
    pic *= 1 - .92 * shut
    put(pic, np.exp(-np.maximum(d, 0) / 5) * soft(slope * 3)[None] * shut * .7, rim)
    put(pic, np.clip(.5 - d / 1.5, 0, 1) * taper, rim)
    put(pic, np.clip(.5 - (d + .45 * np.where(y > 0, up, down)) / 3, 0, 1) * taper * exp(-age / .16), heart)


def under(q, m, pic):
    """We are in it, and look up. Shafts of light fall through the surface and tremble with the chord. Blows are rings, snares tear it; and once, at her cry, it is amber up there."""
    b, (k, kick), (n, crack) = R.drop(m)
    c, sub = Chop(m.beat), m.level("sub")
    held = b < 6
    if c.kind not in ("l", "v", "h") and (c.kind or sub > .3 or kick < .3):
        pic += beneath(m, c, sub, kick, DEEP, .26 + .08 * ease(b, 0, 6) * held, 0 if held else None, held)
    if n != 1:
        tear(pic, m, n, R.brief(c, crack), .45, COLD, FOAM)
    crumbs(pic, m, c, DEEP, -20)
    cry(pic, m, c)
    if k == 0 and kick < .2:
        put(pic, exp(-kick / .06) + 0 * X, FOAM)


def pressure(q, m, pic):
    """The boom presses from all sides: the ring closes. Glass. The snare tears eight times, each time less. And five chords in triplets, five panes from the edges to the middle; the last one falls out at the bottom."""
    b, (k, kick), (n, crack) = R.drop(m)
    c, b, sub = Chop(m.beat), b - 32, m.level("sub")
    close = 1.35 - 1.25 * ease(kick, 0, .62)
    h = np.exp(-((FAR - close) / .12) ** 2) * 1.2 * exp(-max(0.0, kick - .5) / .12) + (.35 * soft((close - FAR) * 3) + .2 * sub) * exp(-kick / .3)
    if c.kind == "c":
        j = c.n - R.CHOP_KIND[:c.n].rfind("m") - 1
        at = 226 - 52 * j                                                       # two curtains of light, nearer to each other each time
        fold = np.abs(np.abs(X) - at) - 21 - 2.5 * np.sin(Y * .16 + 3 * m.pos + j)
        h = S.fill(fold, 3) * (.62 + .35 * np.sin(X * .45 + Y * .02 + j) + .5 * exp(-c.age / .06)) * _FALL + .5 * np.exp(-np.maximum(fold, 0) / 9) * _FALL
    elif c.kind == "f":
        low = 30 - 74 * c.u ** 1.4                                              # it drops like a sheet, and light trails off it upwards
        h = np.exp(-(X / 95) ** 4) * np.where(Y > low, np.exp(-(Y - low) / 13), np.exp(-((Y - low) / 2.5) ** 2)) * 1.25
    elif c.kind == "m":
        h = sound(m, c) * 1.3
    pic += dye(h, DEEP)
    if 2 <= b < 3.4:
        e = int(crack / (T.beat_s / 8))
        if e < 9:
            tear(pic, m, 60 + e, crack % (T.beat_s / 8) + .02, .75 * .8 ** e, COLD, FOAM)
    elif b >= 6:
        tear(pic, m, n, crack, .5, COLD, FOAM)


def undertow(q, m, pic):
    """The current: fronts of water that run from both ends of the screen into the middle, one step for each cut of the chord; it drags."""
    b, (k, kick), (n, crack) = R.drop(m)
    c, sub, t = Chop(m.beat), m.level("sub"), m.pos
    if c.kind == "l":
        h = 0 * XX
    elif not c.kind or c.kind in "zvth":
        h = .34 * sub * sub * (1 - .6 * FAR) + 0 * XX
    else:
        go = c.n + .8 * ease(c.age, 0, .16) + .5 * heave(m)
        e = (np.abs(X) / 66 + 1.0 * (Y / 32) ** 2 + go + .06 * np.sin(Y * .13 + X * .021 + 3 * t)) % 2
        front = np.exp(-e / .62) * soft(e / .05) * soft((1.3 - e) * 8) + np.exp(-(np.minimum(e, 2 - e) / .06) ** 2) * .35             # a hard white edge in front, and what it drags behind it
        if 56 <= b < 58:
            front = front * soft((np.abs(X) - 256 * (1 - ease(b, 56.2, 58))) / 30)
        loud = (.72 + .28 * np.cos(TAU * R.RATE[:, 0] * t + V8))[_VOICE][:, None]
        h = front * (.70 + .28 * loud + .45 * seams(t * 2, 1.4)) * (.3 + .75 * c.loud) + .05
        if c.kind == "o":
            h = h * soft((150 - np.abs(X)) / 24)
        elif c.kind == "g":
            h = h * (.5 + .9 * S.noise(X / 7 + 11 * t, Y / 5, 9 * t))
    pic += dye(h * (1 - .7 * exp(-kick / .07)) + ring(kick), JADE)
    crumbs(pic, m, c, JADE, -20)
    tear(pic, m, n, R.brief(c, crack), .6, WARM, FOAM)


NINTH = (0, 8, 1, 7, 2, 6, 3, 5, 4)


def nine(q, m, pic):
    """Nine blows, nine panes, from the ends to the middle; and when the last one is in, she tears through all of them."""
    b, (k, kick), (n, crack) = R.drop(m)
    c, b = Chop(m.beat), b - 64
    done = min(9, k - R.KICKS2.index(64) + 1)
    if b < 6.2:
        lit = np.zeros(9)
        lit[list(NINTH[:done])] = .5 + .2 * bool(c.kind)
        lit[NINTH[done - 1]] += .6 * exp(-kick / .13)
        lit += .22 * exp(-kick / .06) * (lit > 0)
        u = (X[0] + 256) / W * 9
        i = np.minimum(8, u.astype(int))
        pane = soft((.5 - np.abs(u % 1 - .5)) * 12) * lit[i]
        pic += dye(pane[None] * (.66 + .7 * seams(m.pos, 1.2)), DEEP)
    if b >= 6:
        tear(pic, m, n, crack, .8, WARM, FOAM) if b < 7 else None
        crumbs(pic, m, c, DEEP, -20)
        cry(pic, m, c)


def ball(pic, x, y, r, gain=1.0, edge=10.0):
    """The sun."""
    d = S.disc(x, y, r)
    put(pic, np.exp(-np.maximum(d, 0) / edge) * .8 * gain, AMBER)
    put(pic, soft(-d / (r * .55) + .15) * gain, CANDLE)


def daybreak(q, m, pic):
    """It is day up there. The water is rose, and in the window hangs something round and warm that is bigger after every blow."""
    b, (k, kick), (n, crack) = R.drop(m)
    c, b, sub = Chop(m.beat), b - 72, m.level("sub")
    held = b < 4.2
    if c.kind == "l":
        h = np.exp(-((FAR - 1.4 * c.u) / .12) ** 2) + .1 * soft((1.4 * c.u - FAR) * 3)
        pic += dye(h, ROSE)
        ball(pic, 0, 4, 10 + 14 * c.u, .9)
    elif c.kind != "h" and (c.kind or sub > .3 or kick < .3):
        pic += beneath(m, c, sub, kick, ROSE, .3 + .014 * b, 0 if held else None, b < .6)
        if c.kind:
            ball(pic, 0, 4 + 2 * sin(2 * m.pos), (9 + .7 * b) * (1 + .3 * exp(-kick / .12)), .95, 7 + .4 * b)
    crumbs(pic, m, c, ROSE, -20, GLARE) if c.kind != "l" else None
    tear(pic, m, n, R.brief(c, crack), .6 + .015 * b, AMBER, CANDLE)
    cry(pic, m, c)


def breath(q, m, pic):
    """It shuts to a point, and there is a murmur, the last ember; nothing; the snare; and then it opens from both ends to the middle, and it is gold that comes in."""
    b, (k, kick), (n, crack) = R.drop(m)
    c, b, sub = Chop(m.beat), b - 96, m.level("sub")
    close = 1.35 - 1.25 * ease(kick, 0, .62)
    h = np.exp(-((FAR - close) / .13) ** 2) * 1.2 * exp(-max(0.0, kick - .5) / .1) + (.4 * soft((close - FAR) * 3) + .2 * sub) * exp(-kick / .25)
    if c.kind == "r" and b >= 3:
        h = np.maximum(h, shafts(m, c, 0) * (.6 + .5 * c.u))
    elif c.kind in ("c", "f") and b > 4:
        drop_ = 70 * ease(b, 7.4, 8.0) if c.kind == "f" else 0
        h = np.maximum(h * .2, S.fill(Y - 32 + drop_ + 3 * np.sin(X * .04)) * (.7 + .3 * np.cos(X * .02 + Y * .06 - 3 * m.pos) + .12 * cos(TAU * 4.8 * m.pos)))
    pic += dye(h, ROSE, GOLD, ease(b, 3.5, 6.4))
    murmur = ease(b, .9, 1.1) * (1 - ease(b, 1.4, 1.55))
    if murmur > 0:
        put(pic, np.exp(-(X / 60) ** 2 - ((Y + 8) / 9) ** 2) * murmur * (.75 + .25 * np.sin(Y * .9 + 50 * m.pos)), AMBER)
    if 2 <= b < 3.4:
        e = int(crack / (T.beat_s / 8))
        if e < 9:
            tear(pic, m, 80 + e, crack % (T.beat_s / 8) + .02, .85 * .8 ** e, AMBER, CANDLE)
    else:
        tear(pic, m, n, crack, .8, AMBER, CANDLE)


# ── through it ────────────────────────────────────────────────────────────────────────────

def sunrise(q, m, pic):
    """We break through the surface, and there it is: a sun as wide as the picture is high, half in the sea, and it rises for six bars. It is made of the eight voices, ring in ring, each trembling at its own speed;
    and every time they cut the chord, it is eclipsed: a black disc with a burning edge. Kicks run out of it as rings of heat, on the snares it is all one sees. In the last climb of the sub it lays the title on the sea."""
    b, (k, kick), (n, crack) = R.drop(m)
    c, b, sub, t = Chop(m.beat), b - 104, m.level("sub"), m.pos
    y = -44 + 36 * ease(b, 0, 21)
    size = 42 + 6 * ease(b, 0, 21) + 4 * exp(-kick / .12)
    sea = -13.0
    r = np.hypot(XX, YY - y)
    on = bool(c.kind) and c.kind not in "zv"
    turn = .7 * b if b < 4 else c.n * .85 + .5 * ease(c.age, 0, .12)
    hit = exp(-c.age / .07)
    if on:
        a = np.arctan2(XX, YY - y + 26)                                        # light through haze, no two rays alike
        rays = fan(t, turn * .5)[(a * (W / pi) + W / 2).astype(np.int32).clip(0, W - 1)] * (.75 + .35 * S.noise(a * 3 + .4 * t, r / 90 - t, .5 * t))
        reach = 190.0 if c.kind != "o" else 40.0
        if 16.2 <= b < 18:
            reach = 14 + 220 * ease(b, 16, 18)
        out = np.exp(-np.maximum(r - size, 0) / reach)
        h = rays * out * (.35 + .65 * c.loud) + .14 * out
    else:
        h = (.10 + .30 * sub * sub) * np.exp(-np.maximum(r - size, 0) / 34)
    if kick < .6:
        h = h + .65 * np.exp(-((r - size - 760 * kick) / 11) ** 2) * exp(-kick / .25)
    pic += dye(h, GOLD)
    if on:                                                                     # the face of it
        voice = np.minimum(7, (r / size * 8).astype(np.int32))
        loud = (.70 + .30 * np.cos(TAU * R.RATE[:, 0] * t + V8 * 1.3))[voice]
        put(pic, S.fill(r - size, 2), AMBER)
        put(pic, S.fill(r - size + 1, 2) * loud * (.8 + .2 * hit), CANDLE)
        put(pic, S.fill(r - size * .5, 8) * (.25 + .5 * hit), GLARE)
    else:                                                                      # eclipse
        pic *= 1 - S.fill(r - size, 2)[..., None]
        put(pic, np.exp(-(np.abs(r - size - 1) / 2.4) ** 2) * 1.0, CANDLE)
        put(pic, np.exp(-np.maximum(r - size, 0) / 7) * (r > size) * .6, AMBER)
    if b < 21.9:                                                               # it stands in the water: everything above the line once more, upside down and broken
        rows = np.flatnonzero(Y[:, 0] < sea)
        up = np.clip((H - 1) / 2 - (2 * sea - Y[rows, 0]), 0, H - 1).astype(int)
        deep = (sea - Y[rows, 0])
        for row, src, z in zip(rows, up, deep):
            pic[row] = np.roll(pic[src], int((2 + z * .7) * sin(z * 1.1 - 5 * t)), 0) * (.80 - .02 * z) * (.35 + .65 * (sin(z * 1.55 + 4 * t) > -.25))
        put(pic, np.clip(1.4 - np.abs(Y - sea - .8 * np.sin(X * .05 + 3 * t)), 0, 1) * np.exp(-(X / 190) ** 2) * (.9 if on else .35), GLARE)
    if b < .5:                                                                 # the surface runs off the lens
        line = -34 + 74 * ease(b, 0, .42)
        put(pic, foam(Y - line - 5 * np.sin(X * .04), 4) * (1 - ease(b, .35, .5)), GLARE)
    crumbs(pic, m, c, GOLD, -13, GLARE)
    if b >= 22:
        pic *= 1 - ease(b, 22, 22.35)
        sunlit(pic, m, 138)
    elif crack < .34:                                                          # the flare: from edge to edge along the water, and gone
        z = 1 - ease(crack, .1, .34)
        put(pic, soft((330 * z - np.abs(X)) / 90) * np.exp(-np.abs(Y - y) / (5 + 30 * z)) * z, AMBER)
        put(pic, soft((250 * z - np.abs(X)) / 90) * np.exp(-np.abs(Y - y) / (2 + 14 * z)) * exp(-crack / .15), CANDLE)


def last_ebb(q, m, pic):
    """The tide takes the title along until it is only glitter, and nobody is afraid of it. Then her pools again, in the first light."""
    b = q.beat
    if b < 10:
        sunlit(pic, m, 138)
    pools(pic, m, ease(b, 6, 11), 1.6)
    pulse(pic, m, .6 * ease(b, 9, 12))


def pulse(pic, m, gain):
    """The tide far out: the kick lifts a line at the far edge."""
    i, a = since(m.beat, R.FAR_KICKS)
    k = exp(-a / .26) * gain
    if k > .02:
        pic += dye(S.fill(-(Y - 33 + 11 * k + 2 * np.sin(X * .03 + i))) * k * .8, ROSE)
    i, a = since(m.beat, R.FAR_SNARES)
    k = exp(-a / .12) * gain
    if k > .03:
        put(pic, S.stroke(Y - 22 - np.sin(X * .06), 2.5) * np.exp(-((X + 20 + 100 * (-1) ** i) / 90) ** 2) * k, GLARE)


def wet_sand(q, m, pic):
    """Pools, and slowly they flow together: her light in the water again, as in the beginning, only that the water is warm. Around bar 147 one more swell leans in from the far edge."""
    t = m.pos
    air = ease(t, 243.5, 247) * (1 - ease(t, 249, 252))
    d = coast(t * .6, .4 + 3.2 * air, .8)
    pic += dye(water(d, t * .6, .3 + .5 * air, .12) + foam(d, 3) * .3 * air, ROSE, GOLD, .35)
    flow = ease(t, 241, 247)
    pools(pic, m, 1 - flow, 2.0)
    if flow > 0:
        rings(pic, t, .9 * flow, 2.2, 250)
        reflection(pic, t, flow, 1.3)
        carried(pic, m, flow)
    pulse(pic, m, .8)


def alone(q, m, pic):
    """As it began, her light in dark water. The rings stop, the column gets narrow, then it is a point, and with her last note that is gone too."""
    t = m.pos
    end = ease(t, 256, 258.8)
    line = np.exp(-(X / (240 - 200 * ease(t, 253.5, 257.6))) ** 4) * S.stroke(Y - 27 - 1.4 * np.sin(X * .03 + t), 2) * .4 * (1 - ease(t, 254, 257.8))
    pic += dye(line, GOLD)
    pulse(pic, m, .6 * (1 - ease(t, 254, 257.8)))
    rings(pic, t, .8 * (1 - ease(t, 255.5, 257.5)), 2.2, 250)
    if end < 1 and t < 258.85:
        reflection(pic, t, (1 - end ** 3) * (1 - end), 1.3 - .7 * end, .2)
        put(pic, S.fill(S.disc(at100(LAMP_X, min(t, 258.2)) * PX * (1 - end * .5), 0, 5 - 2.5 * end)) * end * (1 - end ** 4), CANDLE)


SCENES = {
    R.gleam: gleam, R.laps: laps, R.mirror: mirror, R.shallows: shallows, R.breakers: breakers, R.nothing: nothing, R.swell: swell, R.soar: soar, R.gather: gather,
    R.storm: storm, R.thunder: thunder, R.rolling: rolling, R.brink: brink, R.ebb: ebb, R.tidewater: tidewater, R.drawback: drawback, R.silence: silence, R.comes: comes,
    R.under: under, R.pressure: pressure, R.undertow: undertow, R.nine: nine, R.daybreak: daybreak, R.breath: breath, R.sunrise: sunrise,
    R.last_ebb: last_ebb, R.pools: wet_sand, R.alone: alone,
}
S.letters(TITLE, 47, width=490), S.letters(TITLE, 42, width=424)                                             # cut now, not in the middle of a drop
