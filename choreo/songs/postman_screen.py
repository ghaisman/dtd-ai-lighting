"""Levity, "Postman", on the LED screen: the paper itself, so close that it fills everything.

The room shows the letter's way; the screen shows the letter. A lamp slides over its fibres while somebody writes (the pen stands exactly
under the pen on the ceiling); stamps slam onto it, a flap closes over it, a seal holds it. On the drops it leaves through the
top edge and flies over people's heads; when it comes back it is stamped, crumpled, struck out, ripped from end to end and
eaten by fire from one side. At the end the pieces find each other, and it is signed.

Who is who is as in postman.py, with its clock and its functions:
    voice   ink: the pen moves for one bar from left to right, loops only while somebody sings. Handwriting as rhythm, never words
    clap    a stamp, a postmark, a line through the page
    kick    the airmail edge jumps on by one
    bass    how much light lies on the paper; in every hole of the sub the screen is black, because the letter is in the air
    lead    letters into pigeonholes, glints
No words anywhere: the handwriting is rhythm, the postmarks have strokes where a town would be, and where the letter is sent back a hand says so.
"""
from __future__ import annotations

from bisect import bisect_right
from functools import lru_cache
from math import cos, exp, floor, pi, sin

import numpy as np

from .. import screen as S
from . import postman as P
from .postman import BEAT, BLUE, CHANCE, FIRE, LAMP, PAPER, RED, SNOW, WHITE, c3, clap, clapped, ease, kicks, landed, notch, throb
from .show import Scene

X, Y, W, H = S.X, S.Y, S.W, S.H
ROOM = 333.0                    # pixels here for the half width of the ceiling: the same place in the room is u * ROOM
AMBER = PAPER * .5 + LAMP * .5
RED_INK, BLUE_INK = c3(.82, .008, .004), c3(0, .05, .85)


# ── paper ─────────────────────────────────────────────────────────────────────────────

@lru_cache(1)
def _paper():
    """A sheet twice as wide as the screen: its slope across and down, and how light it is. Fibres as thick as they can be seen."""
    from PIL import Image, ImageDraw
    r, w = np.random.default_rng(7), 2 * W
    img = Image.new("F", (2 * w, 2 * H), 0.0)
    d = ImageDraw.Draw(img)
    for _ in range(520):
        n, a = 26, r.normal(0, .55) + (pi if r.random() < .5 else 0)
        t = np.linspace(0, 1, n) * r.uniform(60, 260)
        turn = a + np.cumsum(r.normal(0, .10, n)) + r.normal(0, .5) * np.linspace(0, 1, n)
        step = t[1] - t[0]
        x, y = r.uniform(0, 2 * w) + np.cumsum(np.cos(turn)) * step, r.uniform(-10, 2 * H + 10) + np.cumsum(np.sin(turn)) * step
        d.line(list(zip(x, y)), fill=float(r.uniform(.4, 1)), width=int(r.integers(2, 6)))
    fibre = S.blur(np.asarray(img, np.float32), 2)
    fibre = fibre.reshape(H, 2, w, 2).mean((1, 3))
    soft = S.clouds(np.arange(w, dtype=np.float32)[None] / 46, Y / 26, 0, 3)
    fine = S.noise(np.arange(w, dtype=np.float32)[None] / 3.1, Y / 3.1, 0, 9)
    high = fibre * .72 + soft * 1.6 + fine * .16
    gy, gx = np.gradient(high)
    body = .52 + .60 * (soft - .5) + .20 * (fibre - fibre.mean())
    return np.clip(gx * 1.6, -.5, .5).astype(np.float32), np.clip(-gy * 1.6, -.5, .5).astype(np.float32), body.astype(np.float32)


@lru_cache(4)
def _creases(seed=3):
    """What crumpling does to it: facets that face another way each, and the ridges between them."""
    which, edge, at = S.shards(46, seed, 1.3)
    r = np.random.default_rng(seed)
    tilt = r.uniform(-1, 1, (2, len(at))).astype(np.float32)
    ridge = np.exp(-edge / 1.6) * (.5 + .5 * r.random(len(at)).astype(np.float32)[which])
    return tilt[0][which] * .17, tilt[1][which] * .13, ridge


def leaf(x=0.0, y=46.0, reach=170.0, gain=1.0, crease=0.0, slip=0.0):
    """The paper under a lamp at (x, y) that lights it from the side: 0..1. slip: the sheet has moved that far to the right."""
    i = int(-slip) % W
    gx, gy, body = (f[:, i:i + W] for f in _paper())
    ex, ey = x - X, y - Y
    if crease:
        cx, cy, ridge = _creases()
        gx, gy, body = gx + cx * crease, gy + cy * crease, body + (ridge - .1) * .8 * crease
    k = ex / np.sqrt(ex * ex + 1600)
    v = body + gx * k * 1.25 + gy * (.9 if y > 0 else -.9)
    pool = 1 / (1 + (ex / reach) ** 2) ** 2 * (1 / (1 + (ey / max(26, reach, min(90, reach * 2))) ** 2))
    return np.clip(v, .02, 1.2) * pool * gain


@lru_cache(8)
def _tone(name):
    stops = dict(lamp=((0, P.BLACK), (.25, c3(.105, .036, .005)), (.6, c3(.54, .255, .080)), (1, c3(1, .68, .38))),
                 night=((0, P.BLACK), (.3, c3(0, .012, .16)), (.7, c3(.01, .09, .85)), (1, c3(.35, .50, 1))),
                 blood=((0, P.BLACK), (.3, c3(.12, .004, .001)), (.7, c3(.62, .03, .008)), (1, c3(1, .30, .16))),
                 cold=((0, P.BLACK), (.3, c3(.05, .06, .09)), (.7, c3(.42, .46, .55)), (1, c3(1, .92, .84))))[name]
    u = np.linspace(0, 1, 256)
    at, col = [s[0] for s in stops], np.array([s[1] for s in stops])
    return np.stack([np.interp(u, at, col[:, k]) for k in range(3)], 1).astype(np.float32)


def lit(v, tone="lamp"):
    return S.look_up(v, _tone(tone))


@lru_cache(2)
def _tooth():
    """What ink on this paper looks like: never quite even."""
    gx, gy, body = (f[:, :W] for f in _paper())
    return np.clip(.86 + (body - .5) * .9 + (gy - gx) * .9, .35, 1.15).astype(np.float32)


def lay(c, mask, colour):
    c += (colour - c) * np.clip(mask, 0, 1)[..., None]


def shine(c, mask, colour):
    c += np.asarray(mask, np.float32)[..., None] * colour


# ── ink ───────────────────────────────────────────────────────────────────────────────

def _pen(x, y, t, w):
    """A line drawn with a broad nib, w wide at most: (ink, when each pixel was written). x, y, t, w: arrays; nan lifts the pen."""
    ink, when = np.zeros((H + 24, W + 24), np.float32), np.full((H + 24, W + 24), 1e3, np.float32)
    far = np.hypot(np.diff(x), np.diff(y))
    n = np.where(np.isfinite(far), np.ceil(far / 1.1), 0).astype(int)               # so many points from each to the next: a dense row of dots
    i = np.repeat(np.arange(len(n)), n)
    u = (np.arange(len(i)) - np.repeat(np.cumsum(n) - n, n)) / np.maximum(1, n[i])
    along = np.arctan2(np.diff(y), np.diff(x))[i]
    nib = (w[i] * (.36 + .64 * np.abs(np.sin(along + .55)))).astype(np.float32)
    nib = S.blur(nib[None], 3, 0)[0] / np.maximum(.3, S.blur(np.ones_like(nib)[None], 3, 0)[0])
    px, py = x[i] + np.diff(x)[i] * u + (W - 1) / 2, (H - 1) / 2 - y[i] - np.diff(y)[i] * u
    ok = (px > -8) & (px < W + 8) & (py > -8) & (py < H + 8)
    px, py, nib, at = px[ok], py[ok], nib[ok], (t[i] + np.diff(t)[i] * u)[ok].astype(np.float32)
    o = np.arange(-8, 9)
    a, b = np.rint(px).astype(int), np.rint(py).astype(int)
    d = np.sqrt((a[:, None] + o - px[:, None])[:, None, :] ** 2 + (b[:, None] + o - py[:, None])[:, :, None] ** 2)
    on = np.clip(nib[:, None, None] / 2 + .5 - d, 0, 1).astype(np.float32)
    k = (np.clip(b[:, None] + o, -12, H + 11) + 12)[:, :, None] * (W + 24) + (np.clip(a[:, None] + o, -12, W + 11) + 12)[:, None, :]
    np.maximum.at(ink.ravel(), k.ravel(), on.ravel())
    seen = on > 0
    np.minimum.at(when.ravel(), k[seen], np.broadcast_to(at[:, None, None], on.shape)[seen])
    return ink[12:-12, 12:-12].copy(), when[12:-12, 12:-12].copy()


@lru_cache(64)
def script(tune, bar, tall, w):
    """What is sung in that bar as handwriting, `tall` high: (ink, second of the song each pixel is written). The pen crosses the screen
    in exactly this bar and only makes loops while somebody sings; how high they go is dice."""
    t, v = tune.lanes["vocal"]
    long = np.minimum(np.diff(t, append=t[-1] + 1) * .92, .62)
    t0 = P.BAR1 + (bar - 1) * BEAT * 4
    xs, ys, ts, ws = [], [], [], []
    speed = W / (BEAT * 4)
    loop = max(.06, tall * .62 / speed)                                       # seconds a loop takes
    for i in np.flatnonzero((t + long > t0) & (t < t0 + BEAT * 4)):
        n = max(1, round(long[i] / loop))
        s = np.linspace(0, 1, 16 * n + 1)
        high = np.repeat([(1, .55, .6, 1.6, .5, .62, .55, -1.3)[int(CHANCE[k % 4, (i * 7 + k) % 512] * 8)] for k in range(n)], 16)
        high = S.blur(np.append(high, high[-1]).astype(np.float32)[None], 3, 0)[0] / np.maximum(.2, S.blur(np.ones((1, len(s)), np.float32), 3, 0)[0])
        a = s * n * 2 * pi
        y = tall * .30 * (high * (1 - np.cos(a)) - .75 + .10 * np.sin(s * 5 + i))
        when = t[i] + s * long[i]
        xs += [*(-W / 2 + (when - t0) * speed - np.sin(a) * tall * .20 + y * .38), np.nan]
        ys += [*y, np.nan]
        ts += [*when, 0]
        ws += [*(w * (.75 + .25 * v[i]) * np.minimum(1, .45 + 4 * (1 - s))), w]
    if not xs:
        return np.zeros((H, W), np.float32), np.full((H, W), 1e3, np.float32)
    return _pen(np.array(xs), np.array(ys), np.array(ts), np.array(ws))


@lru_cache(64)
def _shine_of(key_script):
    """The edge of a stroke that faces the lamp."""
    m = script(*key_script)[0]
    e = np.zeros_like(m)
    e[1:, 1:] = np.clip(m[1:, 1:] - m[:-1, :-1], 0, 1)
    return np.maximum(e, np.roll(e, (1, 1), (0, 1)) * m)


def write(c, m, bar, tall, w, dry=.30, up=0.0, wet=PAPER, ink=.92, light=1.0):
    """Puts that bar's line on the paper in c: wet ink catches the lamp, dry ink is dark. up: how far the page has moved on."""
    key = (m.tune, bar, tall, w)
    mask, when = script(*key)
    age = m.pos - when
    here = mask * (age >= 0)
    fresh = np.exp(-np.maximum(age, 0) / dry)
    edge = _shine_of(key)
    if up:
        n = int(round(up * H))
        here, fresh, edge = (np.concatenate([f[n:], np.zeros((n, W), np.float32)]) for f in (here, fresh, edge))
    c *= (1 - ink * here)[..., None]
    shine(c, here * light * (fresh * .95 + edge * (.10 + .5 * fresh)), wet)


def tip(c, x, y, size=3.5, colour=WHITE):
    """The pen: a point of light."""
    d = S.disc(x, y, size)
    shine(c, S.fill(d) + .35 * S.glow(d, 5), colour)


def nib_at(m, bar, tall, w):
    """How high the pen is right now."""
    mask, when = script(m.tune, bar, tall, w)
    i = int(np.clip((m.bar - bar) * W, 0, W - 1))
    near = np.abs(when[:, max(0, i - 26):i + 14] - m.pos)
    k = int(near.argmin())
    if near.flat[k] > .05:
        return None
    r, q = divmod(k, near.shape[1])
    return max(0, i - 26) + q - W / 2, H / 2 - r


# ── things made of paper ──────────────────────────────────────────────────────────────

def patch(x, y, w, h, turn=0.0):
    """The part of the screen a thing at (x, y) can touch, and its own coordinates there. None: outside."""
    c, s = cos(turn), sin(turn)
    rx, ry = (abs(c) * w + abs(s) * h) / 2 + 3, (abs(s) * w + abs(c) * h) / 2 + 3
    x0, x1, y0, y1 = max(0, int(x - rx + W / 2)), min(W, int(x + rx + W / 2) + 1), max(0, int(H / 2 - y - ry)), min(H, int(H / 2 - y + ry) + 1)
    if x0 >= x1 or y0 >= y1:
        return None
    gx, gy = X[:, x0:x1] - x, Y[y0:y1] - y
    if turn:
        gx, gy = gx * c + gy * s, gy * c - gx * s
    return (slice(y0, y1), slice(x0, x1)), gx, gy


def mail(c, x, y, w, h=None, light=1.0, turn=0.0, tumble=0.0, colour=PAPER, back=False, edge=True):
    """A letter: paper with an airmail edge, on its back the lines of the flap. tumble: how far it has turned over, in half turns."""
    h = h or w * .52
    flat = max(.12, abs(cos(tumble * pi)))
    p = patch(x, y, w, h * flat, turn)
    if p is None or w < 4:
        return
    at, gx, gy = p
    gy = gy / flat
    d = np.maximum(np.abs(gx) - w / 2, (np.abs(gy) - h / 2) * flat)
    here = np.clip(.5 - d, 0, 1)
    shade = light * (.72 + .28 * flat)
    col = np.ones(here.shape + (3,), np.float32) * colour * shade
    if back or int(floor(tumble + .5)) % 2:
        under = h / 2 - h * .60 * (1 - 2 * np.abs(gx) / w) - gy                      # > 0: below the flap, in its shadow
        col *= (1 - np.clip(under + .5, 0, 1) * (.16 + .74 * np.exp(-np.maximum(under - max(1, h * .035), 0) / (h * .055))))[..., None]
    elif w > 56:                                                                      # on its front an address and a stamp
        words = np.minimum(np.abs(gy + h * .02), np.abs(gy + h * .20)) - h * .045
        col *= (1 - .7 * np.clip(.5 - np.maximum(words, np.abs(gx + w * .12) - w * .20 - (gy > -h * .1) * w * .05), 0, 1))[..., None]
        col += (RED * shade * .9 - col) * np.clip(.5 - np.maximum(np.abs(gx - w * .33) - h * .13, np.abs(gy - h * .20) - h * .15), 0, 1)[..., None]
    if edge and w > 16 and h * flat > 13:
        b = max(2.5, w * .055)
        rim = np.clip(b + d + .5, 0, 1)
        s = ((gx + gy) / (b * 5)) % 1
        k = np.where((s < .36)[..., None], RED, np.where(((s >= .5) & (s < .86))[..., None], BLUE, colour * .9)) * shade
        col += (k - col) * rim[..., None]
    c[at] += (col - c[at]) * here[..., None]


def motif(k, px, py, s):
    """Pictures for stamps, about s high: signed distances."""
    k %= 7
    if k == 0:                                                                     # sun
        r, a = np.hypot(px, py), np.arctan2(py, px)
        return np.minimum(r - s * .27, np.maximum(np.abs(r - s * .43) - s * .09, np.abs(np.sin(a * 4)) * r * .5 - s * .085))
    if k == 1:                                                                     # moon
        return np.maximum(np.hypot(px, py) - s * .42, -(np.hypot(px - s * .20, py - s * .10) - s * .34))
    if k == 2:                                                                     # waves
        u = py + s * .09 * np.sin(px * 2 * pi / s * 1.4)
        return np.maximum(np.abs((u / (s * .29) + .5) % 1 - .5) * s * .29 - s * .075, np.abs(py) - s * .43)
    if k == 3:                                                                     # mountains
        return np.maximum(np.minimum(py - s * .40 + np.abs(px + s * .10) * 1.25, py - s * .12 + np.abs(px - s * .26) * 1.2), -s * .36 - py) * .65
    if k == 4:                                                                     # a bird
        q = np.abs(px)
        return np.maximum(np.abs(np.hypot(q - s * .24, py + s * .16) - s * .28) - s * .07, -(py + s * .14))
    if k == 5:                                                                     # a star
        a = np.arctan2(px, py)
        f = np.abs((a / (2 * pi / 5) + .5) % 1 - .5) * 2 * pi / 5
        r = np.hypot(px, py)
        return (r * np.cos(f) + r * np.sin(f) * 1.30 - s * .44) * .6
    return np.maximum(np.maximum(-py - s * .34 + np.abs(px) * .0, py - s * .42 + np.abs(px) * 2.1), -(np.maximum(np.abs(px) - s * .045, py - s * .1))) * .5      # a paper plane


def stamp(c, x, y, w, h, k, colour, ago=9.0, keep=.6, cool=.5, turn=0.0, force=1.0, paper=PAPER, big=.6):
    """A postage stamp with perforated edges. It comes from above, as on the ceiling: too big and white for an instant."""
    s = 1 + big * exp(-ago / .03) if ago < .3 else 1.0
    w, h = w * s, h * s
    p = patch(x, y, w, h, turn)
    if p is None:
        return
    at, gx, gy = p
    hole = max(5.0, h / 8)
    nx, ny = max(3, round(w / hole)), max(3, round(h / hole))
    d = np.maximum(np.abs(gx) - w / 2, np.abs(gy) - h / 2)
    fx, fy = (gx / w * nx) % 1 - .5, (gy / h * ny) % 1 - .5
    bite = np.minimum(np.hypot(fx * w / nx, np.abs(gy) - h / 2), np.hypot(fy * h / ny, np.abs(gx) - w / 2)) - hole * .30
    here = np.clip(.5 - np.maximum(d, -bite), 0, 1)
    inner = np.clip(.5 - np.maximum(np.abs(gx) - w / 2 + hole * .85, np.abs(gy) - h / 2 + hole * .85), 0, 1)
    pic = np.clip(.5 - motif(k, gx, gy, min(w, h) * .82), 0, 1)
    light = max(keep, force * exp(-ago / cool))
    col = np.ones(here.shape + (3,), np.float32) * paper
    col += (colour - col) * inner[..., None]
    col += (paper - col) * (inner * pic)[..., None]
    col *= light
    col += (WHITE - col) * exp(-ago / .04) * force
    c[at] += (col - c[at]) * here[..., None]


@lru_cache(4)
def _worn(seed):
    """Where rubber touches paper and where it doesn't quite: 1 = ink."""
    grain = S.noise(X / 3.4, Y / 3.0, 0, 60 + seed) * .7 + S.noise(X / 8, Y / 6, 0, 70 + seed) * .3
    return (.12 + .88 * np.clip((grain - .57 + S.clouds(X / 52, Y / 30, 0, 40 + seed) * .95) / .13, 0, 1)).astype(np.float32)


def cancel(x, y, r, w=4.0):
    """A round postmark: a ring, short strokes where the name of the town would be, three lines of a date. A mask."""
    p = patch(x, y, 2 * r + 12, 2 * r + 12)
    out = np.zeros((H, W), np.float32)
    if p is None:
        return out
    at, gx, gy = p
    d = np.hypot(gx, gy)
    a = np.arctan2(np.broadcast_to(gy, d.shape), np.broadcast_to(gx, d.shape))
    ticks = np.maximum(np.abs(d - r * .74) - r * .10, (np.abs((a / (2 * pi) * 18) % 1 - .5) - .27) * r * .26)
    date = np.maximum(np.abs(np.abs(gy) - r * .15) - r * .075, np.abs(gx) - r * (.44 - .16 * (gy < 0)))
    out[at] = np.maximum(S.stroke(d - r, w), np.clip(.5 - np.minimum(ticks, date), 0, 1))
    return out


@lru_cache(2)
def _lump():
    a = np.linspace(-pi, pi, 361)
    return (1 + .055 * np.sin(a * 3 + 1) + .045 * np.sin(a * 5 + 4) + .03 * np.sin(a * 8)).astype(np.float32)


def wax(c, x, y, r, light=1.0, half=0, turn=0.0, lamp=(-.6, .8)):
    """Sealing wax with the mark of an envelope pressed into it. half: -1 or 1 for one side of a broken one."""
    p = patch(x, y, 2.3 * r, 2.3 * r, turn)
    if p is None or r < 2:
        return
    at, gx, gy = p
    d = np.hypot(gx, gy)
    a = np.arctan2(np.broadcast_to(gy, d.shape), np.broadcast_to(gx, d.shape))
    out = _lump()[((a + pi) * (180 / pi)).astype(np.int32)] * r
    here = np.clip(.5 + out - d, 0, 1)
    if half:
        crack = r * (.10 * np.sin(gy / r * 9) + .07 * np.sin(gy / r * 23))
        here = here * np.clip((gx - crack) * half + .5, 0, 1)
    side = (gx * lamp[0] + gy * lamp[1]) / np.maximum(d, 1)
    rim, ring = np.exp(-((d - out * .88) / (r * .10)) ** 2), np.exp(-((d - r * .68) / (r * .07)) ** 2)
    m = np.maximum(np.abs(gx) - r * .42, np.abs(gy) - r * .28)
    v = gy - r * .28 + r * .36 * (1 - np.abs(gx) / (r * .42))
    mark = np.maximum(np.clip(r * .055 - np.abs(m) + .5, 0, 1), np.clip(r * .05 - np.abs(v) * .8 + .5, 0, 1) * (m < 0))
    glossy = .42 + .34 * side * rim - .5 * side * ring + .55 * np.maximum(0, side) ** 6 * rim + .40 * mark
    col = np.clip(glossy, .06, 1.2)[..., None] * RED + np.clip(glossy - .78, 0, 1)[..., None] * c3(0, .5, .35)
    c[at] += (np.minimum(1, col * light) - c[at]) * here[..., None]


def border(phase, period=60.0, slant=.9):
    """Airmail stripes over the whole screen: where it is red, where it is blue. They move to the right as phase grows."""
    x = (X + Y * slant) / period - phase
    return S.stripes(x, .32), S.stripes(x - .5, .32)


def bits(x, y, size, turn, flat, light):
    """Many scraps of paper, arrays: small turned rectangles. A mask."""
    r = 12
    keep = (light > .01) & (np.abs(x) < W / 2 + r) & (np.abs(y) < H / 2 + r)
    x, y, size, turn, flat, light = (v[keep] for v in (x + (W - 1) / 2, (H - 1) / 2 - y, size, turn, flat, light))
    o = np.arange(-r, r + 1)
    i, j = np.round(x).astype(np.int32), np.round(y).astype(np.int32)
    dx, dy = (i[:, None] + o - x[:, None])[:, None, :], (j[:, None] + o - y[:, None])[:, :, None]
    c, s = np.cos(turn)[:, None, None], np.sin(turn)[:, None, None]
    a, b = np.abs(dx * c + dy * s) - size[:, None, None] / 2, np.abs(dy * c - dx * s) - (size * flat)[:, None, None] * .36
    m = np.clip(.5 - np.maximum(a, b), 0, 1) * light[:, None, None]
    k = (np.clip(j[:, None] + o, -r, H + r - 1) + r)[:, :, None] * (W + 2 * r) + (np.clip(i[:, None] + o, -r, W + r - 1) + r)[:, None, :]
    return np.minimum(1, np.bincount(k.ravel(), m.ravel(), (H + 2 * r) * (W + 2 * r)).reshape(H + 2 * r, W + 2 * r)[r:-r, r:-r]).astype(np.float32)


@lru_cache(8)
def jag(seed, coarse=5.0):
    """How a tear wanders, for each column, in pixels."""
    x = np.arange(W + 200, dtype=np.float32)[None]
    n = sum((S.noise(x / s, np.zeros((1, 1), np.float32), 0, seed + i)[0] - .5) * a for i, (s, a) in enumerate(((70, 2.4), (23, 1.6), (8, .8), (3.2, .5))))
    return (n * coarse).astype(np.float32)


def struck(m, seconds=.5):
    """The claps since the last hole: what was on the screen before the dark doesn't come back after it."""
    return clap(m, max(0.0, min(seconds, landed(m)[0] * BEAT + .03)))


BAR17_CLAP = P.BAR1 + 66 * BEAT


def home(m):
    """The hole is over. The wave of light that starts where the letter came down reaches the screen a little later: how bright it is now."""
    b, row, force, _ = landed(m)
    b -= max(0, row - 2.6) / 9
    return force * exp(-b / .55) if 0 <= b < 4 else 0.0


def came_in(c, m, light=1.0):
    """Where the letter came down over the booth, it comes down in here: a letter that is too big, white, and gone in a beat."""
    b, row, force, _ = landed(m)
    if row < 1.5 and b < 1.6:
        s = 1 + .9 * exp(-b / .10)
        mail(c, 0, 0, 260 * s, 132 * s, light=light * exp(-b / .7), turn=.03, colour=WHITE + (PAPER - WHITE) * min(1, b * 2), back=True)


# ── bars 0..16: written, stamped, sealed ──────────────────────────────────────────────

def writing(q, m, c):
    """A lamp and a pen. At first a point of light and small loops in the dark; with every line we are closer, until in bar 8 one line is
    as high as the screen and the fibres lie there like straw. At the end of a line the page moves up, over to the ceiling."""
    bar, x = floor(m.bar), m.bar % 1
    k = float(np.clip((m.bar - .6) / 7.4, 0, 1))
    tall, w = 20 + 5 * max(0, min(7, bar - 1)), 3.6 + .75 * max(0, min(7, bar - 1))
    up = float(ease((x - .9) / .1))
    px = (x if x < .93 else 1 - (x - .93) / .07) * W - W / 2                          # the pen, and its way back
    c += lit(leaf(px - 14, 44, 34 + 150 * k, (.42 + .30 * k + .35 * m.hit("lead", .8, .5)) * min(1, .35 + m.bar * .4), slip=0))
    write(c, m, bar, tall, w, .35, up)
    at = nib_at(m, bar, tall, w)
    if at and x < .92:
        tip(c, at[0], at[1], 1.6 + .25 * w)


SPOTS = [(186, 0), (-146, 1), (-214, 2), (66, 3), (127, 4), (-24, 5), (-85, 6), (0, 0)]          # where the stamps go: the same side as on the ceiling


def album(c, m, ago, light=1.0):
    for k, a in enumerate(ago[:7]):
        x, pic = SPOTS[k]
        colour = P.CORNER[k][2]
        stamp(c, x, (3, -3, 2)[k % 3], 56, 54, pic, colour * .8, a, .42 * light, .5, (.05, -.07, .03, -.04)[k % 4], paper=AMBER)


def stamping(q, m, c):
    """The sub lifts the page and it is an envelope. One clap a bar: one stamp a bar, and it stays. Between them the lamp breathes with the bass."""
    turned = min(1.0, q.beat * 1.6)
    breath = .8 + .2 * sin(pi * m.beat / 4) + .7 * m.hit("wub", .5)
    c += lit(leaf(150 * sin(q.beat / 32 * 2 * pi - 1.2), 50, 230, .42 * breath * turned))
    red, blue = border(0, 56)
    foot = S.fill(np.abs(Y + 28) - 5) * q.u * .5
    lay(c, red * foot * 2, RED * .5 * q.u)
    lay(c, blue * foot * 2, BLUE * .5 * q.u)
    if q.beat < 1.2:                                                                  # its edge goes up through the picture and on over the ceiling
        rise = Y + 46 - 104 * q.beat - 9 * np.cos(X / 150 + .6)                       # the sheet is bent: bright along its edge, darker below
        shine(c, S.fill(rise) * np.exp(np.minimum(0, rise) / 15) * .95 * _tooth(), PAPER)
    album(c, m, clap(m, q.bar * BEAT * 4)[1])


def sealing(q, m, c):
    """The flap comes down over the whole width while the ceiling draws in to the booth, and the wax grows at its tip. Then the
    sub is gone, and the seal is on the triangle, alone."""
    x = min(1.0, q.beat / 2)
    c += lit(leaf(-40, 50, 230, .34))
    n = clap(m, (q.bar + 7) * BEAT * 4)[1]
    album(c, m, n)
    low = 36 - 64 * float(ease(x * 1.15)) * (1 - np.abs(X) / 270)                     # the edge of the flap, for each column
    d = low - Y                                                                       # > 0: below the flap
    c *= (1 - .85 * np.exp(-np.maximum(d, 0) / 9))[..., None]                         # its shadow
    flap = S.fill(d)
    lay(c, flap, lit(leaf(0, 60, 260, .50 + .25 * x, slip=200)))
    shine(c, S.stroke(d, 3) * .55, PAPER)
    r = 27 * float(ease((x - .3) / .7))
    if r > 3:
        wax(c, 0, max(-1, float(low[0, W // 2]) + 12), r)


# ── bars 16.4..33: drop 1, it is carried ──────────────────────────────────────────────

def opened(q, m, c):
    """DROP 1. The seal breaks in two, light comes out between the halves, and they fly off to both sides. The letter is gone, over people's heads;
    on the one it hits the back wall, and in here a wheel rolls over the paper and cancels it."""
    b = q.beat
    if b < 1:
        wide = 14 + 330 * (1 - exp(-b * 2.6))
        ax = np.abs(X)
        light = np.exp(-np.clip(wide - ax, 0, None) / (30 + 400 * exp(-b / .12))) * (1 - .6 * b)      # it runs away to both sides and leaves the dark behind
        shine(c, S.fill(ax - wide + 5 * np.sin(Y * .5), 3) * light * np.minimum(1, _tooth() + exp(-b / .1)), WHITE)
        for s in (-1, 1):
            wax(c, s * (wide - 14), -4 * b, 30 + 26 * b, .9 * (1 - .5 * b), s, -s * b * 1.4)
        return
    cancelled(q, m, c, b - 1)


ROLL = 1.9                      # beats the wheel needs from one end to the other: it is through on the clap
TURNS = -165, 30, 200           # where its postmark comes down: once in every turn


def cancelled(q, m, c, b):
    """Bar 17: the wheel of a cancelling machine rolls over the letter from the one to the clap, and out from under it come the long wavy lines and, with every
    turn, a round postmark: wet and white first, then the ink spreads and is blue. The clap strikes them, the kick plucks them like strings, the next clap
    throws it all up onto the ceiling."""
    ago, gone = b * BEAT, float(ease((b - 3.62) / .38)) ** 2
    wheel = -262 + 562 * b / ROLL
    kick = m.hit("kick", .10, .5) * (b > 2)
    hit = exp(-(m.pos - BAR17_CLAP) / .10) if m.pos >= BAR17_CLAP else 0.0
    c += lit(leaf(min(230, wheel), 46, 200, .34 + .7 * exp(-ago / .16) + .25 * hit + .12 * m.hit("kick", .2, .5), slip=-10 * b), "night")
    c *= 1 - gone
    age = b - (X + 262) / 562 * ROLL                                                  # beats since the wheel was there, for each column
    since, there = np.maximum(age, 0), age > 0
    up = 74 * gone * (1 + .25 * np.sin(X / 60))
    pluck = 9 * kick * np.sin(X / 13 + m.pos * 60)                                    # short, fast waves on the long ones
    y = Y - up - (6.5 + 5 * np.exp(-since / .25) + 2 * hit) * np.sin(X / 27 + m.beat * .35) - pluck
    row = np.rint(y / 13.5)
    thick = 2.9 + 1.5 * hit - 1.7 * np.exp(-since / .30)                              # at first thin, then it runs into the paper
    lines = S.fill(np.abs(y - row * 13.5) - thick) * (np.abs(row) < 2.5) * there * S.fill(np.abs(X) - 249, 3)
    ink, heat = lines, lines * np.exp(-since / .30)
    for k, x in enumerate(TURNS):
        t_ = b - (x + 26 + 262) / 562 * ROLL
        if t_ < 0:
            continue
        s = 1 + .35 * exp(-t_ / .12) + .10 * hit + .10 * kick
        yy = 74 * gone * (1 + .25 * sin(x / 60)) + 7 * kick * (1 if k % 2 else -1)
        round_ = S.disc(x, yy, 0)
        clear = 1 - S.fill(round_ - 31 * s)
        mark = cancel(x, yy, 26 * s, 5.5)
        ink = np.maximum(ink * clear, mark)
        heat = np.maximum(heat * clear, mark * exp(-t_ / .30))
        lay(c, 1 - clear, P.BLACK)
    worn = _worn(1)
    lay(c, ink * worn * 1.1, BLUE + c3(.02, .16, 0))
    shine(c, np.maximum(heat, ink * max(hit, .5 * kick)) * worn, WHITE)
    shine(c, .8 * exp(-ago / .035) * _tooth(), WHITE)
    if wheel < 300:
        lay(c, S.fill(S.disc(wheel, 0, 33)), P.BLACK)
        p = patch(wheel, 0, 80, 80, -wheel / 31)                                      # it really rolls: as far round as it goes along
        if p:
            at_, gx, gy = p
            r, a = np.hypot(gx, gy), np.arctan2(np.broadcast_to(gy, np.broadcast_shapes(gx.shape, gy.shape)), np.broadcast_to(gx, np.broadcast_shapes(gx.shape, gy.shape)))
            teeth = np.maximum(np.abs(r - 23) - 3.5, (np.abs((a / (2 * pi) * 14) % 1 - .5) - .28) * 10)
            spoke = np.maximum(np.minimum(np.abs(gx), np.abs(gy)) - 2.2, r - 17)
            shine_ = np.clip(.5 - np.minimum(np.minimum(np.abs(r - 30) - 2.4, teeth), np.minimum(spoke, r - 6)), 0, 1)
            c[at_] += shine_[..., None] * (WHITE * .9)


def delivery(q, m, c):
    """An envelope from edge to edge, on its way: the stripes above and below jump on with every kick, the voice writes the address
    in light, the clap cancels it where the clap cancels it on the ceiling."""
    k = kicks(m) / 4
    c += lit(leaf(0, 60, 340, .52 * throb(m), slip=-kicks(m) * 37), "night")
    ink, when = script(m.tune, floor(m.bar), 30, 6)
    age = m.pos - when
    shine(c, ink * (age >= 0) * (.25 + .75 * np.exp(-np.maximum(age, 0) / .5)), WHITE)
    red, blue = border(k, 72, 1.0)
    rail = S.fill(19.5 - np.abs(Y))
    lay(c, rail, P.BLACK)
    push = .45 + .55 * m.hit("kick", .3, .5)
    lay(c, rail * blue, BLUE * push)
    lay(c, rail * red, RED * push)
    for n, ago, v in zip(*struck(m, .9)):
        x, col = (.2 if n % 2 else -.2) * ROOM * 1.6, RED if n % 2 else BLUE
        s = 1 + .6 * exp(-ago / .03)
        mark = cancel(x, 0, 27 * s, 5)
        lay(c, S.fill(S.disc(x, 0, 29 * s)) * min(1, 2.5 * exp(-ago / .3)), P.BLACK)
        lay(c, mark * min(1, 2.5 * v * exp(-ago / .3)), col + (WHITE - col) * exp(-ago / .1))


def crossing(q, m, c):
    """Two lanes, two letters: a blue one goes out, a red one comes home, and they pass each other."""
    k, x = kicks(m) / 4, notch(q.beat / 2, .25)
    for side, colour in ((1, BLUE), (-1, RED)):
        y = np.abs(Y - side * 16)
        u = (X * side + y * 1.3) / 104 - k
        lane = S.fill(y - 13.5)
        lay(c, S.stripes(u, .60) * lane * throb(m, .3), colour)
        lay(c, S.stripes(u - .72, .12) * lane * throb(m, .3), PAPER * .5)
        at = side * (-215 + x * 86)
        lay(c, S.fill(S.box(at, side * 16, 88, 32)), P.BLACK)
    c *= _tooth()[..., None]
    for side, colour in ((1, BLUE), (-1, RED)):
        mail(c, side * (-215 + x * 86), side * 16, 70, 29, colour=colour * .12 + PAPER * .88, light=.95)
    for n, ago, v in zip(*struck(m, .7)):
        side = 1 if n % 2 == 0 else -1
        at = side * (-215 + x * 86)
        s = 1 + .8 * exp(-ago / .03)
        lay(c, cancel(at, side * 6, 25 * s, 5) * min(1, 2.5 * v * exp(-ago / .25)), WHITE)


def postmark(q, m, c):
    """The way home, red. The wavy lines of a cancelling machine across the whole screen, deeper with every wobble; each clap
    strikes a round postmark into them, which rolls out over the edge and on over the ceiling."""
    deep = 4 + 9 * throb(m, .25)
    y = Y - deep * np.sin(X / 34 + m.beat * pi / 2) * np.exp(-np.abs(X) / 900)
    lines = np.clip(3.2 - np.abs((y / 13 + .5) % 1 - .5) * 13 + .5, 0, 1) * (np.abs(y) < 33)
    lay(c, lines, (RED + (WHITE - RED) * .9 * home(m)) * ((.34 + .50 * throb(m, .2)) * _tooth())[..., None])
    for n, ago, v in zip(*struck(m, 1.0)):
        x = 125 if n % 2 else -125
        s = 1 + .7 * exp(-ago / .03)
        near = S.fill(S.disc(x, 0, 30 * s))
        lay(c, near * min(1, 3 * exp(-ago / .4)), P.BLACK)
        col = RED + (WHITE - RED) * exp(-ago / .16)
        lay(c, cancel(x, 0, 27 * s, 5) * min(1, 3 * v * exp(-ago / .4)), col)
        r = 27 + 620 * max(0, ago - .05)
        lay(c, S.stroke(S.disc(x, 0, r), 7) * v * exp(-ago / .3) * (ago > .05), WHITE)


def sorting(q, m, c):
    """The sorting office: sixteen pigeonholes, and every note of the lead throws a letter into one. The clap shuts a rank of them."""
    c += lit(leaf(0, 60, 400, .20 + .25 * throb(m, .2, .5)), "night")
    posts = np.maximum(S.fill(np.abs((X / 64) % 1 - .5) * -64 + 30), S.fill(1.6 - np.abs(Y)) * 0 + S.fill(np.abs(Y) - 1.6))
    lay(c, posts, BLUE * .75)
    for n, ago, v in zip(*m.recent("lead", 1.7)):
        i = int(CHANCE[2, n % 512] * 16)
        x, y = (i % 8 - 3.5) * 64, 16 if i > 7 else -16
        s = 1 + 1.6 * (1 - S.snap(ago / .12))
        colour = (RED, PAPER, BLUE)[n % 3]
        mail(c, x, y, 57 * s, 27 * s, light=min(1.0, .15 + (.4 + .6 * v) * exp(-ago / .6)), colour=colour, back=True, edge=False)
    for n, ago, v in zip(*struck(m, .8)):
        x = (n * 3 % 4 - 1.5) * 128
        col = WHITE + (RED - WHITE) * min(1, ago / .12)
        for y in (16, -16):
            for dx in (-32, 32):
                mail(c, x + dx, y, 60, 29, light=1, colour=col * v * exp(-ago / .22), back=True, edge=False) if exp(-ago / .22) > .12 else None
    came_in(c, m)


# ── bars 33..41: breakdown 1, the night train ─────────────────────────────────────────

def night_mail(q, m, c):
    """In the mail van. Moonlight on paper; lamps beside the track sweep over it, first one every four quarters, then every two. One window
    is lit, and somebody sits behind it and writes: the voice, in amber."""
    gap = 4 if q.bar < 4 else 2
    p = (m.beat / gap) % 1
    c += lit(leaf(330 - 660 * p, 40, 95, .85) + .16 * m.pulse(.6) + leaf(0, 60, 300, .10), "night")
    for n, ago, v in zip(*m.recent("snare", .5)):                                     # the hats: lamps far away, high up
        shine(c, S.fill(S.box(250 - ago * 1100, 27, 26, 4, 2)) * (.3 + .5 * v), PAPER * .5 + BLUE)
    wide, high, tall = (404, 40, 32) if q.bar < 4 else (470, 46, 40)                  # after four bars we sit nearer to it
    d = S.box(0, -5, wide, high, 8)
    inside = S.fill(d)
    lay(c, S.fill(d - 6), P.BLACK)
    glass = inside * _tooth() * (.040 + .085 * m.hit("vocal", .4)) * (1 - .85 * S.fill(np.abs(X - (330 - 660 * ((p + .5) % 1))) - 22, 14))      # a mast goes by
    shine(c, glass, LAMP)
    ink, when = script(m.tune, floor(m.bar), tall, 5 + tall / 40)
    age = m.pos - when
    x = m.bar % 1
    shine(c, S.slide(ink * (age >= 0) * (.30 + .70 * np.exp(-np.maximum(age, 0) / .45)), dy=-5) * inside * (1 - float(ease((x - .92) / .08))), PAPER * .8 + LAMP * .2)
    shine(c, S.stroke(d - 1, 2.5) * (.35 + .3 * m.hit("vocal", .4)), LAMP)


# ── bars 41..49: drop 1B, returned to sender ──────────────────────────────────────────

@lru_cache(1)
def _hand():
    """The hand that is stamped on every letter that has to go back: an arm from the right edge, and one finger that points left. Distances in pixels."""
    def bone(r, *points):                                                             # thinner toward its end
        d = 1e9
        for (a, b), (e, f) in zip(points, points[1:]):
            d = np.minimum(d, S.line(a, b, e, f))
        x0, x1 = points[0][0], points[-1][0]
        return d - r * (.80 + .20 * np.clip((X - x1) / (x0 - x1), 0, 1))
    palm = np.minimum((np.hypot((X - 84) / 44, (Y + 3) / 26) - 1) * 26, S.box(118, -3, 46, 34, 6))
    d = np.minimum(palm, bone(9, (70, 9), (18, 10), (-48, 7)))
    for part in (bone(6.6, (84, -7), (34, -6)), bone(6.0, (84, -16), (38, -17)), bone(5.0, (88, -24), (46, -26)), bone(6.4, (92, 14), (60, 22), (22, 23))):
        d = np.minimum(np.maximum(d, 2.6 - part), part)                               # each finger lies on the hand, with a dark line round it
    cuff = S.box(153, -2, 22, 52, 4)
    d = np.minimum(np.maximum(d, 3.0 - cuff), cuff)
    cloth = np.minimum(np.abs((Y + 2) / 9.5 - np.rint((Y + 2) / 9.5)) * 9.5 - 2.6, X - 202 + 0 * Y)                   # hatched, as such stamps are cut
    sleeve = np.maximum(np.maximum(S.box(230, -2, 124, 60, 3), cloth), 5.5 - np.minimum(S.disc(186, 12, 0), S.disc(186, -14, 0)))
    return np.minimum(d, sleeve).astype(np.float32)


@lru_cache(1)
def _bleed():
    """When red ink that soaks into the paper gets to each place, in seconds: along the fibres, in bays."""
    n = S.clouds(X / 30, Y / 13, 0, 91, 3)
    return (np.maximum(_hand(), 0) / 30 + (n - .30) * 2.6).astype(np.float32)


def refused(q, m, c):
    """DROP 1B, two bars, and the show is red. The same letter, its address, and with the sub a red hand is stamped over it that points back the way it
    came. The clap strikes the address out, the kicks jab, the ink soaks through the paper, and the second clap throws the whole letter out to the left."""
    b = q.beat
    ago = b * BEAT
    clap1, clap2 = b - 2.0, b - 6.0
    v, wrote, red, blue = _envelope(m.tune)
    since = m.last("kick", .5)[1]
    jab = exp(-since / .10) if b > .5 else 0.0
    here = S.fill(X + 66, 10)                                                         # the address, left of the finger
    wrote = np.concatenate([wrote[:, 34:], np.zeros((H, 34), np.float32)], 1) * here
    # the sheet stays pale: in a red room red ink is only seen on paper
    c += (v * (.34 + .10 * here + .40 * exp(-ago / .22) + .12 * throb(m, .2)))[..., None] * c3(1, .80, .56)
    rim = .22 + .5 * exp(-ago / .3)
    lay(c, red, RED * rim)
    lay(c, blue, BLUE * rim * .6)
    soaked = np.clip((ago - .5 - _bleed()) * 3, 0, 1)
    c *= (1 - .94 * wrote)[..., None]
    lay(c, soaked * .34 * (1 - .6 * wrote), (RED * .50) * _tooth()[..., None])
    if clap1 >= 0:                                                                    # struck out: twice, one stroke after the other
        for way, late in ((1, 0.0), (-1, .16)):
            along = (X + 158) * way
            run = np.clip(((clap1 - late) * 900 - along - 86) / 16, 0, 1) * S.fill(np.abs(X + 158) - 86, 6)
            d = np.abs(Y - way * (X + 158) * .22 - 1.5 * np.sin(X / 19)) - 4.6 - 1.1 * np.sin(X / 13 + way)
            lay(c, S.fill(d) * run, RED + (WHITE - RED) * exp(-max(0, clap1 - late) * BEAT / .12))
    s = 1 + .8 * exp(-ago / .035)
    d = _hand()
    mask = S.fill(d) * (.45 + .55 * _worn(2))
    dark = S.fill(d - 5) * .8
    if s > 1.01:
        mask, dark = S.zoom(mask, s, 160, 0), 0 * mask
    n = int(round(22 * jab))
    if n:                                                                             # it jabs to the left, and the arm follows from the edge
        mask, dark = (np.concatenate([f[:, n:], np.repeat(f[:, -1:], n, 1)], 1) for f in (mask, dark))
    lay(c, dark, P.BLACK)
    lay(c, mask, RED * (.72 + .28 * exp(-ago / .6)) + (WHITE - RED) * min(1, exp(-ago / .10) + .40 * jab))
    if clap2 >= 0:                                                                    # and out
        x = min(1.0, clap2 / 1.7)
        z = 1 - .42 * float(ease(x * 1.6))
        c[:] = S.slide(S.zoom(c, z), dx=-620 * x ** 2.2 + 26 * sin(min(1, x * 5) * pi), dy=(X[0] + 620 * x ** 2.2) * .09 * float(ease(x * 2)))
        shine(c, exp(-clap2 * BEAT / .05) * .5 * np.ones((H, W), np.float32), RED)


def returned(q, m, c):
    """The show turns red: the letter is refused (above). Then everything points in here, from both sides: it comes home."""
    if q.bar < 2:
        return refused(q, m, c)
    late = q.bar >= 4
    u = (np.abs(X) - np.abs(Y) * 1.5) / (92 if late else 150) + kicks(m) / (2 if late else 4) * 1.0
    c += (S.stripes(u, .5) * (.35 + .45 * throb(m, .3)))[..., None] * RED
    lay(c, S.fill(np.abs(X) - np.abs(Y) * 1.5 - 40), P.BLACK)
    c *= _tooth()[..., None]
    beat8 = q.beat % 8
    if late and (beat8 >= 7 or q.beat >= 8 and beat8 < 5):                            # it arrives from the ceiling, through the upper edge
        a = beat8 - 7 if beat8 >= 7 else beat8 + 1
        drop = float(ease(a / .3))
        mail(c, 0, 62 * (1 - drop), 104 * (1.6 - .6 * drop), 52 * (1.6 - .6 * drop), light=.25 + .75 * exp(-max(0, a - .3) * .6), back=True, turn=-.08 * drop)
    elif not late:
        wax(c, 0, 0, 24, .35 + .5 * m.pulse(.5))
    for n, ago, v in zip(*struck(m, 1.0)):                                              # crossed out, as on the ceiling
        cross = S.fill(np.abs(np.abs(Y) - np.abs(X) / 8) - 4)
        lay(c, np.ones((H, W), np.float32) * v * exp(-ago / .12) * .9, P.BLACK)
        lay(c, cross * v * min(1.0, 2.5 * exp(-ago / .3)), WHITE + (RED - WHITE) * float(ease(ago / .25)))


# ── bars 49..57: breakdown 2, written again and crossed out ───────────────────────────

def rewriting(q, m, c):
    """The pen of the intro again, but this sheet has been in a fist: with every bar it is more crumpled, the lamp stands on the other
    side, and each clap draws a red line through what was written. It glows, and it is gone."""
    bar, x = floor(m.bar), m.bar % 1
    tall, w = 44, 7.5
    up = float(ease((x - .9) / .1))
    ago = clap(m, 1.7)[1]
    gone = float(ago[-1]) if len(ago) and q.bar > 1 else 99.0
    b = gone / BEAT
    c += lit(leaf(215 - 30 * q.u, 34, 260, .50 + .25 * m.hit("wub", .5) + .2 * exp(-b / .4), crease=.25 + 1.0 * floor(q.bar + .5) / 8, slip=300))
    c[..., 1:] *= 1 - .45 * q.u
    ink, when = script(m.tune, bar, tall, w)
    age = m.pos - when
    here = ink * (age >= 0)
    old = here * (when < m.pos - gone)
    fresh = (here - old) * np.exp(-np.maximum(age, 0) / .4)
    n = int(round(up * H))
    if n:
        here, old, fresh = (np.concatenate([f[n:], np.zeros((n, W), np.float32)]) for f in (here, old, fresh))
    c *= (1 - .9 * (here - old) - .9 * old * exp(-b / .8))[..., None]
    shine(c, fresh + here * 0, PAPER)
    shine(c, old * exp(-b / .5), RED)
    if b < 3:
        s = (X + W / 2) / W
        y = -2 + 5 * np.sin(X / 70 + bar) + 2.5 * np.sin(X / 23 + bar * 2)
        lay(c, S.fill(np.abs(Y - y) - 5 - 1.5 * np.sin(X / 40)) * (s < b * 3) * np.clip((s - b * 1.2 + .5) * 6, 0, 1) * min(1, 1.6 * exp(-b / .7)), RED + WHITE * .5 * exp(-b / .15))
    at = nib_at(m, bar, tall, w)
    if at and x < .92:
        tip(c, at[0], at[1], 3)


# ── bars 57..65: the build, a sheet of stamps ─────────────────────────────────────────

SALMON = c3(1, .42, .22)


def _one(c, k, x, near, franked, ago, keep, paper, big, force=1.0):
    stamp(c, x, 0, 30 * near, 58 * near, k * 3, RED if franked else (LAMP * .8 if k % 2 else c3(.42, .13, .02)), ago, keep, .10, 0, force, paper, big)


@lru_cache(1)
def _waves():
    """The wavy lines that cancel them."""
    y = Y + np.where((X / 32 + 8).astype(int) % 2, 4, -4) * np.sin(X / 5.1)
    return S.fill(np.abs(np.abs(y) - 9) - 2.2)


@lru_cache(2)
def _row(franked):
    """The sixteen stamps at rest."""
    c = S.dark()
    for k in range(16):
        _one(c, k, (k - 7.5) * 32, 1.0, franked, 9, 1.0, SALMON if franked else PAPER, 0, 0.0)
        if franked:
            lay(c, _waves() * (np.abs(X - (k - 7.5) * 32) < 13), P.BLACK)
    return c


def counting(q, m, c):
    """Sixteen quarters stick sixteen stamps from left to right: everybody sees how much is left. Sixteen eighths cancel them, from amber to red. Then
    sixteenths run over the sheet, and in the last two beats it comes a leap closer with every hit, until only one is left. Then black."""
    step = q.beat if q.beat < 16 else (q.beat - 16) * 2 if q.beat < 24 else (q.beat - 24) * 4
    act, n = (0 if q.beat < 16 else 1 if q.beat < 24 else 2), int(step)
    ago = (step - n) * (BEAT, BEAT / 2, BEAT / 4)[act]
    last, near = act == 2 and n >= 16, 1.0
    if last:
        i, ago, _ = m.last("snare", .5)
        t = m.tune.lanes["snare"]
        first = np.searchsorted(t[0], m.tune.time(64) - .02)
        near = 1.42 ** (np.count_nonzero(t[1][first:i + 1] >= .5) + .4 * (1 - exp(-ago / .05)))
    if not last:                                                                      # what is stuck there already
        amber, red = _row(0), _row(1)
        done = (X < (n - 8) * 32) if act < 2 else np.ones((1, W), bool)
        keep = (.42, .50, .55)[act] + (.15 * m.pulse(.4) if act else 0)
        c += (red if act == 2 else np.where(done[..., None], red, amber) if act else amber * done[..., None]) * np.float32(keep)
    for k in range(16) if last else (n % 16,):                                        # and what is being hit
        x = (k - (7.5 if not last else 8)) * 32 * near
        if abs(x) < 256 + 20 * near:
            _one(c, k, x, near, act > 0, ago, 1.0 if last else keep, PAPER if last or not act else SALMON, .6 if act == 0 else .1 if last else .25)
            if act and not last:
                lay(c, _waves() * (np.abs(X - x) < 13), P.BLACK)
    if act == 2 and not last:
        stamp(c, -(n - 7.5) * 32, 0, 30, 58, n, WHITE, ago, .0, .06, big=.25)
    if last:
        c *= .30 + .70 * exp(-ago / .06)


def falling(q, m, c):
    """THE VOID. The letter is over people's heads. In here there is nothing."""


# ── bars 65.4..81: drop 2, angry mail ─────────────────────────────────────────────────

SHEET = 34, 11, 1.25            # how it cracks


def burst(q, m, c):
    """DROP 2, the biggest step in the song. The screen is one white sheet; on the next three sixteenths it cracks, wider each time;
    on the one it bursts, and its pieces fly past us while the first letters come out of the hole behind it."""
    b = q.beat
    which, edge, at = S.shards(*SHEET)
    if b < 1:
        n, a = int(b * 4), b * 4 % 1
        flash = exp(-b * 1.2) if n == 0 else exp(-a / .35)
        open_ = (0, 1.6, 4.5, 9.0)[n]
        on = np.clip(edge - open_ + .5, 0, 1) if n else np.ones((H, W), np.float32)
        side = (which % 2 == n % 2) if n else 1.0
        shine(c, on * (flash * (.25 + .75 * side)) * _tooth(), WHITE)
        if n:
            shine(c, (1 - on) * .55, RED if n == 2 else BLUE)
        return
    storm(q, m, c)
    t = b - 1
    if t < 2.2:
        s = 1 + 1.3 * t ** .8 + .9 * t * t
        i, j = np.clip((X[0] / s + W / 2).astype(int), 0, W - 1), np.clip((H / 2 - Y[:, 0] / s).astype(int), 0, H - 1)
        e, who = S.zoom(edge, s), which[j][:, i]
        far = np.hypot(at[:, 0] / 256, at[:, 1] / 40)
        shrink = 4 + 13 * np.clip(t * 1.2 - far * .2 + CHANCE[0, :len(at)] * .4, 0, 2)
        on = np.clip((e - shrink[who]) * s + .5, 0, 1)
        glow = (.45 + .55 * CHANCE[1, :len(at)])[who] * _tooth()
        lay(c, on, (WHITE * exp(-t * 1.6) + PAPER * .85 * exp(-t * .5) * (1 - exp(-t * 1.6))) * np.minimum(1, glow + exp(-t * 4))[..., None])
        shine(c, exp(-t / .08) * np.ones((H, W), np.float32) * .8, WHITE)


def thrown(c, m, n, age, seed, home_=False):
    """One letter in depth. At age 0 it goes through the upper edge of the screen, at the very place where it appears on the ceiling;
    before that it comes toward us out of the dark. home_: the other way, thrown back from the far end of the room."""
    u = (CHANCE[seed, n % 512] * 1.5 - .75) * ROOM
    a = -age if home_ else age
    z = 1 - a * 6.5 if a < 0 else 1 / (1 + a * 8)
    y = (18 + 12 * CHANCE[(seed + 1) % 4, n % 512]) / z - 6 if a < 0 else 28 + a * 700
    mail(c, u / z, y * (1 if n % 3 else .1 + .9 / z), 176 / z, 92 / z, light=min(1, 1.5 / z) * (.9 if a < 0 else 1), turn=.25 * sin(a * 5 + n) , tumble=a * 1.4 + n * .5)


def storm(q, m, c):
    """A storm of letters. Each kick throws three: they come at us out of the depth of the screen and go through its edge exactly on the kick,
    on to the ceiling. What the clap throws back at the far end arrives in here 1.3 s later. The clap itself is a red stamp."""
    c += lit(leaf(0, 0, 120 + 120 * m.pulse(.6), .24 + .62 * m.pulse(.6)), "night")
    fly = []
    t, v = m.tune.lanes["kick"]
    for n in range(*np.searchsorted(t, (m.pos - .3, m.pos + .62))):
        if v[n] > .4 and t[n] > 108.5:
            fly += [(m.pos - t[n] - .05 - j * .07, n * 3 + j, j, False) for j in range(3)]
    for n, ago, _ in zip(*struck(m, 1.9)):
        if ago > 1.28:
            fly.append((ago - 1.31, n, 3, True))
    for k in range(12):                                                              # and far behind them the rest of it, without end
        d = S.dice(88, 4, 12)[:, k]
        z = 7.5 * (1 - (m.beat * .22 + k / 12) % 1) + 1.1
        mail(c, ((k * 5 % 12 + d[0]) / 12 - .5) * 1700 / z, (d[1] - .5) * 210 / z, 150 / z, 80 / z, light=min(.8, 1.7 / z) * min(1, (8.6 - z)), turn=(d[2] - .5) * 1.6 + m.beat * (d[3] - .5) * .5, tumble=m.beat * .3 * d[3] + k)
    for age, n, j, back in sorted(fly, key=lambda f: -f[0] if f[3] else f[0]):
        if -.62 < age < .16 or back and age < .5:
            thrown(c, m, n, age, j, back)
    for n, ago, v in zip(*struck(m, .7)):
        if exp(-ago / .2) > .06 and m.pos - ago > 108.7:
            stamp(c, 0, 0, 190, 60, n, RED, ago, 0, .2, force=v)
    came_in(c, m)


def franking(q, m, c):
    """The franking machine, one postmark as large as the wall: each kick prints one half of it, blue or red, outward from the seam, and it stays until
    the next kick takes the other. The clap comes down on the seam."""
    n, ago, _ = m.last("kick", .4)
    left = n % 2
    side = np.clip((-X if left else X) + .5, 0, 1)
    r = S.disc(0, 0, 0)
    rings = S.stripes(r / 34 - .12, .56)
    colour = BLUE if left else RED
    printed = np.clip((40 + 3200 * ago - np.abs(X)) / 20, 0, 1)
    shine(c, side * rings * printed * (.32 + .68 * exp(-ago / .35)) * _tooth(), colour)
    shine(c, side * rings * printed * exp(-ago / .06) * .7, WHITE)
    shine(c, (1 - side) * rings * .05 * m.pulse(.4), RED if left else BLUE)
    for k, a, v in zip(*struck(m, 1.0)):
        light = v * exp(-a / .22)
        if light > .05:
            s = 1 + .5 * exp(-a / .03)
            lay(c, S.fill(S.disc(0, 0, 33 * s)), P.BLACK)
            wax_or = PAPER * .8 + (WHITE - PAPER * .8) * exp(-a / .06)
            lay(c, cancel(0, 0, 28 * s, 6) * min(1, 2 * light), wax_or)
            lay(c, S.fill(S.box(0, 0, 40 * s, 9 * s)) * min(1, 2 * light), wax_or)


def rolling(q, m, c):
    """One airmail border as large as the wall, the same that rolls over the ceiling: on with every kick, round and in the other colour with every bar. It
    is paper: it bends."""
    blue = int(m.bar) % 2
    way = 1 if blue else -1
    wave = np.sin(X / 62 - m.beat * pi / 2 * way)
    y = Y + 7 * wave
    x = X / ROOM * 1.5 * way + y * .011 - kicks(m) / 3 - m.beat * .125
    main, other = (BLUE, RED) if blue else (RED, BLUE)
    bright = (.62 + .38 * np.cos(X / 62 - m.beat * pi / 2 * way)) * _tooth()
    lay(c, S.stripes(x, .60), main * (throb(m, .35) * bright)[..., None])
    white = np.maximum(S.stripes(x - .68, .06), S.stripes(x - .92, .06))
    lay(c, white, WHITE * ((.25 + .75 * m.hit("lead", .2)) * bright)[..., None])
    lay(c, S.stripes(x - .77, .12), other * (throb(m, .35) * bright)[..., None])
    c *= np.clip(.5 + 29 - np.abs(y), 0, 1)[..., None]
    for n, ago, v in zip(*struck(m, .5)):
        if ago < .4:
            at = .5 * ROOM * .8 * (1 if n % 2 else -1)
            s = 1 + .6 * exp(-ago / .03)
            lay(c, S.fill(S.disc(at, 0, 31 * s)) * min(1, 3 * exp(-ago / .14)), P.BLACK)
            lay(c, cancel(at, 0, 27 * s, 6) * min(1, 3 * v * exp(-ago / .14)), WHITE)
    came_in(c, m)


def jamming(q, m, c):
    """One letter is stuck. It jerks on the eighths, and with every beat it is bigger, until there is only its flap, as wide as the wall."""
    x = floor(q.beat * 2) / (q.bars * 8 - 1)
    jerk = max(m.pulse(.4), exp(-landed(m)[0] / .4))
    odd = 1 if int(q.beat * 2) % 2 else -1
    w = 70 + 560 * x ** 1.3
    mail(c, 26 * odd * (1 - x), 5 * odd * (1 - x), w, 34 + 150 * x ** 1.6, light=.35 + .65 * jerk, turn=.10 * odd * (1 - x), colour=BLUE, back=True, edge=x < .5)
    c *= _tooth()[..., None]
    for n, ago, v in zip(*struck(m, .8)):
        if exp(-ago / .2) > .06:
            stamp(c, 130 if n % 2 else -130, 0, 62, 56, n, RED, ago, 0, .2, .06, v)


def frozen(q, m, c):
    """THE KILL BAR. The letter is the whole ceiling, white and still, and a crack comes down on us. In here it is dark."""


# ── bars 81.4..97: drop 2B, torn, scattered, burned ───────────────────────────────────

def torn(q, m, c):
    """The crack has crossed the ceiling, and on the drop it goes through the screen from end to end. The upper left half is red, the lower right half is blue;
    each kick pulls them apart, their stripes run against each other, and in the clap the torn edges flare. After bar 85 there is a second tear."""
    age = q.beat * BEAT
    tip_ = -270 + 2000 * age
    ran = np.clip((tip_ - X[0]) / 110, 0, 1)
    push = m.hit("kick", .35, .5)
    gap = (2.0 + 14 * push + 4 * min(1, q.u)) * (1 if m.bar < 85 else .6) * ran
    came = home(m) if q.beat > 2 else 0.0
    k = kicks(m) / 3
    flare = clapped(m, .3)
    line = X[0] * .105
    second = float(ease((m.bar - 85.05) * 8)) * (m.bar > 85)
    a, b = jag(20), jag(31)
    top, low = line + a[:W] + gap, line + a[:W] - gap
    slide = int(10 * push)
    up, down = Y - top, low - Y                                                       # > 0: on that half
    if second:
        cut = -X[0] * .105 + jag(44)[60:60 + W]
        g2 = gap * second * .55
        apart = np.abs(Y - cut) - g2
    if age < .5:
        base = exp(-age / .16)
        c += (_tooth() * .55 * base * (1 - ran))[..., None] * WHITE
    grain = _tooth()
    for d, colour, u, rough in ((up, RED, (X + Y * 1.1 + slide) / 118 + k, b[30:30 + W]), (down, BLUE, (X - Y * 1.1 - slide) / 118 - k, b[90:90 + W])):
        here = np.clip(d + .5, 0, 1) * ran
        inner = np.clip(d - 4.5 - np.abs(rough) * .8 + .5, 0, 1)                      # the print ends before the paper does: a white torn rim
        if second:
            here = here * np.clip(apart + .5, 0, 1)
            inner = inner * np.clip(apart - 4 + .5, 0, 1)
        lay(c, here, P.BLACK)
        shine(c, here * (1 - inner) * min(1, .42 + .58 * flare + came) * grain, WHITE)
        shine(c, inner * S.stripes(u, .80) * min(1.1, throb(m, .4) + came) * grain * .85, colour + WHITE * .5 * came)
    if tip_ < 330:
        x = tip_
        shine(c, S.glow(S.disc(x, x * .105, 5), 16) * 1.2, WHITE)
    n, ago, v = (z[-1:] for z in struck(m, .7))
    if len(n) and age > .5:                                                           # shreds fly off the edge
        z = 26
        r = S.dice(900 + int(n[0]) % 60, 5, z)
        x = (r[0] - .5) * 480
        way = np.where(r[1] < .5, 1, -1)
        y = x * .105 + way * (5 + float(ago[0]) * (60 + 130 * r[2]))
        lay(c, bits(x + (r[3] - .5) * 120 * float(ago[0]), y, 6 + 9 * r[4], r[2] * 6 + float(ago[0]) * 9, np.abs(np.cos(r[3] * 6 + float(ago[0]) * 12)) * .8 + .2, np.full(z, exp(-float(ago[0]) / .35), np.float32)), WHITE)


def scraps(q, m, c):
    """Only the top of the sound opens, so only white opens: scraps of paper, falling and turning, everything else nearly dark."""
    g = .05 + .30 * m.pulse(.4)
    side = np.clip((np.abs(X) - 120) / 136, 0, 1) ** 1.5 * np.ones((H, 1), np.float32) * _tooth()
    c += (side * (X < 0) * g)[..., None] * RED + (side * (X > 0) * g)[..., None] * BLUE
    lift, n = exp(-q.beat / 1.5), 110
    r = S.dice(77, 7, n)
    speed = .16 + .30 * r[1]
    fall = (r[0] + m.beat * speed) % 1
    turn = m.beat * (1.2 + 3 * r[2]) + r[3] * 6
    size = np.where(r[4] > .75, 17, 7 + 6 * r[4]).astype(np.float32)
    x = (r[5] - .5) * 540 + 16 * np.sin(m.beat * (.6 + r[6]) + r[3] * 6)
    much = (r[6] < .55 + .45 * lift) * (.35 + .65 * (r[1] + .15)) * (.75 + .25 * m.hit("snare", .1))
    lay(c, bits(x, 44 - 88 * fall, size, turn, .25 + .75 * np.abs(np.cos(turn * .8 + r[2] * 5)), much.astype(np.float32)), SNOW)
    for k, ago, v in zip(*struck(m, .8)):
        if exp(-ago / .2) > .06:
            stamp(c, 120 if k % 2 else -120, 0, 62, 56, k, RED, ago, 0, .2, -.06, v)
    if q.beat < 1.2:
        lay(c, exp(-q.beat * 3.2) * np.minimum(1, _tooth() + exp(-q.beat * 8)), WHITE)


@lru_cache(1)
def _burnt():
    """When the fire reaches each place: from the right to the left, in bays and tongues. 0..1"""
    n = S.clouds(X / 74, Y / 40, 0, 21, 4)
    x = (W / 2 - X) / W + (n - .5) * .42
    return ((x - x.min()) / (x.max() - x.min())).astype(np.float32)


def fire(m, t, lift=1.0):
    """Flames: noise that climbs, thin at the top. 0..1"""
    bend = 6 * np.sin(Y / 11 + t * 7)
    n = S.noise((X + bend) / 21, Y / 26 - t * 3.4, t * 1.3, 5) * .62 + S.noise((X - bend) / 9, Y / 13 - t * 5.2, t * 2, 6) * .38
    return np.clip((n - .30 - (Y + 32) / 64 * .34 / max(.2, lift)) * 2.6, 0, 1)


def burning(q, m, c):
    """Somebody puts a match to it. The page is eaten from the right, in bays, behind a white-hot rim; what is behind the rim burns, and then it is black with
    a few embers. The kicks feed the flames. When the last bit of paper is gone, so is the sub."""
    burnt, now = _burnt(), -.01 + 1.03 * (.30 * min(1, q.u * 1.03) + .70 * float(ease(q.u * 1.03)))
    d = burnt - now                                                                   # > 0: still paper
    kick = m.hit("kick", .3, .5)
    k = kicks(m) / 4
    paper = np.clip(d * 160, 0, 1)
    brown = np.clip(d * 11, 0, 1)
    red, blue = border(-k, 118, 1.0)
    face = lit(leaf(-60, 50, 330, .46 * throb(m, .5)))
    lay(face, red, RED * (throb(m, .4) * .8))
    lay(face, blue, BLUE * (throb(m, .4) * .8))
    c += face * (paper * brown ** .7 * _tooth())[..., None]
    f = fire(m, m.pos, 1 + .8 * kick)
    behind = np.exp(-np.maximum(-d, 0) / (.10 + .10 * kick)) * (d < .012)
    heat = behind * (.25 + 1.0 * f)
    rim = np.exp(-(d / .011) ** 2)
    c += S.look_up(heat * .85, _flame())
    shine(c, rim * (.75 + .25 * f), c3(1, .52, .16))
    r = S.dice(31, 5, 130)
    ex, ey = r[0] * (W - 1), r[1] * (H - 1)
    since = -d[ey.astype(int), ex.astype(int)]
    glim = (since > .02) * np.exp(-since * (2 + 5 * r[2])) * (.35 + .65 * np.sin(m.pos * (3 + 5 * r[3]) + r[4] * 6) ** 2)
    c += S.tint(S.dots(ex - W / 2 + 5 * np.sin(m.pos * 2 + r[4] * 6), H / 2 - ey + 60 * since * r[3], glim * (.6 + .5 * m.pulse(.5)), 1.2 + 1.5 * r[2]), c3(1, .16, .01))
    n, ago, v = (z[-1:] for z in struck(m, .7))
    if len(n):
        x = 256 - 512 * min(1.0, max(0.0, (now - .07) / .86))
        shine(c, S.sparks(float(ago[0]), 46, int(n[0]) % 50, x, -26, 560, 95, 60, 420, .7, 1.3, .022, 150), c3(1, .62, .25))
        shine(c, np.exp(-(d / .03) ** 2) * exp(-float(ago[0]) / .06), WHITE)


@lru_cache(1)
def _flame():
    u = np.linspace(0, 1, 256)
    stops = ((0, P.BLACK), (.22, c3(.10, .004, 0)), (.5, c3(.85, .07, 0)), (.75, c3(1, .30, .02)), (1, c3(1, .72, .30)))
    col = np.array([s[1] for s in stops])
    return np.stack([np.interp(u, [s[0] for s in stops], col[:, k]) for k in range(3)], 1).astype(np.float32)


def last_stand(q, m, c):
    """The last six beats: everything the letter was, one picture for each eighth, then one for each sixteenth, faster than one can read. Two cuts of the
    sub, and with the tick between them it is there once more, whole."""
    if m.pos > 159.4:
        return mail(c, 0, 0, 220, 60, light=1, back=True)
    s = q.beat * 2 if q.beat < 3 else 6 + (q.beat - 3) * 4
    n, a = int(s), s % 1
    colour, other = (BLUE, RED) if int(m.beat) % 2 else (RED, BLUE)
    lightness = .45 + .55 * exp(-a / .5)
    near = 1 + .12 * a
    look = (0, 1, 2, 3, 4, 5, 6, 1, 7, 2, 0, 3, 5, 4, 6, 1, 2, 7)[n % 18]
    if look == 0:                                                                     # the seal, larger than the wall
        c += colour * .45
        wax(c, 0, 0, 78 * near, 1.7)
    elif look == 1:                                                                   # the edge
        shine(c, S.stripes((X + Y * 1.2) / (150 * near) - n * .3, .42), colour)
        shine(c, S.stripes((X + Y * 1.2) / (150 * near) - n * .3 - .5, .40), WHITE)
    elif look == 2:                                                                   # ink
        ink = script(m.tune, (3, 37, 39, 52)[n % 4], 60, 11)[0]
        c += colour * .85
        c *= (1 - S.zoom(ink, 1.25 * near))[..., None]
    elif look == 3:                                                                   # a postmark
        shine(c, S.stripes(S.disc(-170, 10, 0) / (44 * near) - .1, .5), WHITE)
        shine(c, 1 - S.stripes(S.disc(-170, 10, 0) / (44 * near) - .1, .5), colour * .8)
    elif look == 4:                                                                   # the tear
        d = Y - X * .11 - jag(20 + n)[:W]
        shine(c, S.fill(9 - d), colour)
        shine(c, S.fill(9 + d), other)
        shine(c, S.fill(np.abs(np.abs(d) - 6) - 3), WHITE)
    elif look == 5:                                                                   # fire
        c += S.look_up(np.clip(fire(m, m.pos, 3) * 1.1 + .15, 0, 1), _flame())
    elif look == 6:                                                                   # its back
        mail(c, 0, 0, 540 * near, 74 * near, colour=WHITE, back=True, edge=False)
    else:                                                                             # a stamp, so near that it is only a picture
        stamp(c, 0, 0, 300 * near, 96 * near, n, colour, paper=WHITE, keep=1)
    c *= lightness * _tooth()[..., None]


# ── bars 97..116: the outro, put together again and signed ────────────────────────────

@lru_cache(2)
def _envelope(tune):
    """The front of the letter, whole: two lines of an address, the edge, and where the stamp was. (light, ink, red, blue)."""
    ink = np.maximum(S.slide(script(tune, 3, 18, 5)[0], -60, 11), S.slide(script(tune, 7, 18, 5)[0], -20, -11)) * np.clip((165 - np.abs(X + 40)) / 14, 0, 1)
    rim = S.fill(-(S.box(0, 0, 502, 58) + 9))
    red, blue = border(0, 44)
    gx, gy, body = (f[:, 100:100 + W] for f in _paper())
    v = np.clip(body + gy * .45 - gx * .25, 0, 1) * S.fill(S.box(0, 0, 502, 58, 2))
    return v.astype(np.float32), ink * (1 - rim), rim * red, rim * blue


@lru_cache(1)
def _lots():
    """Eight torn pieces of it: which piece each pixel belongs to, and where the torn edges are."""
    cuts = [-256 + 64 * k + (Y[:, 0] * (.35 if k % 2 else -.45) + jag(60 + k, 4)[:H] * 1.2) for k in range(9)]
    cuts[0], cuts[8] = np.full(H, -300.0), np.full(H, 300.0)
    return [np.minimum(X[0][None] - cuts[k][:, None], cuts[k + 1][:, None] - X[0][None]).astype(np.float32) for k in range(8)]


def together(c, m, near, light, edge, ink=0.0, breath=0.0):
    """The letter in eight pieces. near: 0 scattered .. 1 one page, the same number as on the ceiling."""
    v, wrote, red, blue = _envelope(m.tune)
    off = 1 - near
    page = lit(v * light)
    lay(page, red, RED * edge * light)
    lay(page, blue, BLUE * edge * light)
    page *= (1 - .95 * wrote)[..., None]
    shine(page, wrote * ink, PAPER)
    if off < .004:
        c += page
        return
    order = (3, 0, 6, 2, 5, 7, 1, 4)
    for k in range(8):
        d = _lots()[k]
        mid = -224 + 64 * k
        go = ((order[k] - 3.5) * 62 - mid) * off * .9 + 26 * off * sin(k * 2.1), 34 * off * sin(k * 2.4 + 1) + 1.5 * off * sin(m.beat * .4 + k)
        turn = .55 * off * sin(k * 1.7 + .5)
        x, y = mid + go[0], go[1]
        p = patch(x, y, 122, 84, turn)
        if p is None:
            continue
        at, gx, gy = p
        i, j = np.rint(np.broadcast_to(gx + mid + (W - 1) / 2, np.broadcast_shapes(gx.shape, gy.shape))).astype(np.int32), np.rint(np.broadcast_to((H - 1) / 2 - gy, np.broadcast_shapes(gx.shape, gy.shape))).astype(np.int32)
        ok = (i >= 0) & (i < W) & (j >= 0) & (j < H)
        i, j = np.clip(i, 0, W - 1), np.clip(j, 0, H - 1)
        e = d[j, i]
        here = ok * np.clip(e + .5, 0, 1)
        char = np.clip(1 - (e - 1) / 5, 0, 1) * min(1, off * 3)                       # the edges are burnt, and still glow a little
        col = page[j, i] * (1 - char)[..., None] + char[..., None] * (FIRE * (.10 + .30 * breath) + LAMP * .08)
        c[at] += (col - c[at]) * here[..., None]


def mending(q, m, c):
    """After the fire: eight pieces with glowing edges in the dark. With every clap they slide closer, as on the ceiling, until after
    twelve bars they are one letter. When the voice comes, the ink on them lights up."""
    ago = clap(m, 2.0)[1]
    whole = floor(max(0, q.bar + .5))
    near = float(ease((whole - 1 + ease(ago[-1] / .25 if len(ago) and (q.bar + .5) % 1 < .9 else 1)) / 11.5)) if whole else 0.0
    f = np.clip(S.noise(X / 40, Y / 22 - m.pos * .25, m.pos * .5, 3) - .45, 0, 1) * 1.6
    shine(c, f * (.06 + .16 * m.pulse(.7)) * (1 - .7 * q.u), FIRE * .6 + LAMP * .3)
    together(c, m, near, .34 + .22 * m.pulse(.5) + .30 * clapped(m, .18), .5 + .5 * q.u, .9 * m.hit("vocal", .5), m.pulse(.7))


def delivered(q, m, c):
    """The last time the sub comes in, the letter is whole, lamplight on it from end to end. The last hit of the song puts the seal
    in the middle, and that is what stays."""
    end = m.pos - 185.3503
    left = exp(-end / .5) if end > 0 else 1.0
    b = landed(m)[0]
    together(c, m, 1.0, (.50 + .30 * m.pulse(.6) + .45 * exp(-b * 1.2)) * left, .5 + .4 * m.pulse(.6), .0)
    if end < 0:
        for n, ago, v in zip(*clap(m, 1.2)):
            x = 205
            stamp(c, x, 3, 52, 50, n, LAMP * .8, ago, .25, .45, .05, v, paper=PAPER)
    else:
        s = 1 + .8 * exp(-end / .03)
        lay(c, S.fill(S.disc(0, 0, 36 * s), 8) * .8 * min(1, end * 20 + .4), P.BLACK)
        wax(c, 0, 0, 29 * s, max(0, 1.0 - .55 * max(0, end - .4)) + 1.6 * exp(-end / .07))


@lru_cache(2)
def _signature(tune):
    """One line without lifting the pen: a tall first letter, a run, a loop, and a stroke back under all of it. It takes one bar, then half a beat for the stroke."""
    u = np.linspace(0, 1, 900)
    x = -190 + 370 * u
    y = np.full_like(u, -9.0)
    a = np.clip(u / .20, 0, 1) * 2 * pi * 1.5                                         # the first letter: one and a half turns, as high as the screen
    big = np.sin(np.clip(u / .20, 0, 1) * pi) ** .6
    x -= big * 30 * np.sin(a)
    y += big * 20 * (1 - np.cos(a))
    run = np.clip((u - .19) * 30, 0, 1) * np.clip((.99 - u) * 24, 0, 1)
    f = (u - .19) * 2 * pi * 11
    high = np.interp(u, (.19, .27, .32, .38, .46, .55, .62, .70, .76, .82, .90, 1), (12, 13, 34, 13, 10, 16, 11, 14, 38, 12, 9, 3))
    x -= run * (4 + high * .26) * np.sin(f)
    y += run * high * (1 - np.cos(f)) * .5
    x += (y + 9) * .30
    back = np.linspace(0, 1, 120)
    bx = x[-1] + 26 * np.sin(back * pi) - 385 * ease(back) ** 1.0
    by = y[-1] - 14 * np.sin(np.minimum(1, back * 1.6) * pi / 2) + 5 * back + 2.5 * np.sin(back * 6)
    t = np.r_[u * .93, .95 + back * .30]
    w = np.r_[np.full(len(u), 6.4), 7 * (1 - .75 * back)]
    return _pen(np.r_[x, bx], np.r_[y, by], t, w)


def signing(q, m, c):
    """The tail: the last notes of the voice are the signature. Then somebody turns the lamp down, and it goes out with the last sound."""
    ink, when = _signature(m.tune)
    left = float(np.clip((190.0 - m.pos) / 1.9, 0, 1))
    x = -205 + 385 * min(1, q.bar) if q.bar < 1 else 180 - 180 * float(ease((q.bar - 1) * 1.6))
    reach = 60 + 150 * float(ease(q.bar)) if left > .99 else 210 * left ** 1.4 + 6
    c += lit(leaf(x, 44 * left ** .5, reach, (.62 + .10 * sin(m.pos * 9) * (1 - left)) * left ** .5))
    age = (q.bar - when) * BEAT * 4
    here = ink * (age >= 0)
    c *= (1 - .93 * here)[..., None]
    far = np.exp(-((X - x) / max(12, reach * 1.1)) ** 2)
    shine(c, here * (.30 + .70 * np.exp(-np.maximum(age, 0) / .7)) * far * left ** .5, PAPER)
    old = max(0, 1 - q.bar / .5)
    if old:                                                                           # the seal of the last hit cools
        wax(c, 0, 0, 29, .42 * old)


PICTURES = [
    # bar                scene
    (-1, writing),              # a pen, a lamp, and the paper nearer with every line
    (9, stamping),              # an envelope; one stamp a bar
    (16, sealing),              # the flap over the whole width, wax
    (P.at(27.1029), opened),    # DROP 1: the seal breaks; a wheel rolls postmarks and waves onto the letter from the one
    (18, delivery),             # the airmail edge runs, the address is written in light
    (20.75, crossing),          # two lanes, blue out, red home
    (P.at(38.6911), postmark),  # red wavy lines, round postmarks
    (P.at(45.3115), sorting),   # pigeonholes
    (P.at(54.0013), night_mail),  # moonlight, one amber window
    (P.at(67.2422), returned),  # DROP 1B: the stamped hand, thrown back; everything points home, crossed out
    (P.at(80.4926), rewriting),  # crumpled, written again, struck out
    (57, counting),             # sixteen stamps, sixteen cancelled, closer with every hit
    (P.at(106.1563), falling),  # VOID
    (P.at(108.2076), burst),    # DROP 2: the white sheet cracks and bursts
    (66.75, storm),             # letters out of the depth, through the edge on the kick
    (P.at(118.1390), franking),  # half a postmark each kick
    (P.at(124.7595), rolling),  # the airmail edge as large as the wall
    (P.at(130.0155), jamming),  # one letter, bigger with every beat
    (P.at(133.4617), frozen),   # KILL BAR: dark
    (P.at(134.6615), torn),     # DROP 2B: ripped from end to end
    (89, scraps),               # snow
    (P.at(151.2423), burning),  # eaten by fire from the right
    (P.at(156.5003), last_stand),  # everything, one picture for each note
    (P.at(159.9325), mending),  # eight pieces, closer with every clap
    (P.at(179.7939), delivered),  # whole; the seal on the last hit
    (113, signing),             # the signature, then the lamp
]
STARTS = [p[0] for p in PICTURES]


@lru_cache(2)
def _ready(tune):
    """Whatever takes longer than a frame to make is made in the first dark moment, a fifth of a second in all: nothing may stutter on a drop."""
    _tooth(), _creases(), _burnt(), _lots(), _envelope(tune), _signature(tune), _row(0), _row(1), _worn(1), _worn(2), _hand(), _bleed(), S.shards(*SHEET)


def picture(m, r):
    """The screen at this moment."""
    _ready(m.tune)
    if P.hole(m) is not None:
        return
    i = max(0, bisect_right(STARTS, m.bar + 1e-6) - 1)
    a, end = STARTS[i], STARTS[i + 1] if i + 1 < len(STARTS) else 116
    x = m.bar - a
    PICTURES[i][1](Scene(x, x * 4, end - a, min(1.0, max(0.0, x / (end - a)))), m, r.screen)
