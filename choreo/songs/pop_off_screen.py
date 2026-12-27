"""What the LED screen shows while "Pop Off" plays: brass and velvet, the inside of the instruments, seen from so close that there is nothing but material and light.

    velvet        cobalt, heavy, in folds: the curtain it all begins and ends behind; the sub. A blow goes through it as a fold
    lacquer       cobalt and black, like a piano: the cone of the speaker that takes the kicks, the cylinders of the machine
    brass         polished tubes, slides, valves, bells, the blades of an iris: the horns. It has no light of its own, it mirrors lamps that race along it
    a slit        vermilion, molten: what the snare opens. It cuts the picture in two, and the next kick slams it shut
    silk          vermilion with a lining of gold: the voice. A ribbon from one end to the other; every syllable throws it into another shape, where it
                  locks; as wide as he is loud, as high as his voice is, and a long note runs through it as a wave
    scales        little plates of lacquer, blue on one side and red on the other, that a wave turns over: the last drop

How things move is popping all the same: hit, spring, lock, wave, freeze. Nothing drifts that isn't being played.
Clock, tables and colours are those of the ceiling (pop_off.py). There is no text and nobody to be seen.

A picture in here is three planes, (3, 64, 512), red, green and blue: a plane times a mask is five times as quick as pixels times a mask. draw() puts them together at the end.
"""
from __future__ import annotations

from functools import lru_cache
from math import cos, exp, pi, sin

import numpy as np

from .. import screen as S
from ..screen import H, W, X, Y
from . import pop_off as P
from .pop_off import BAR, BATTLE, BEAT, BLOWN, CALL, CHOPS, CHORDS, CLICKS, CLIMB, CREW, CYPHER, FALLS, GOLDEN, HORNS, SOLO, STABS, STEPS16, T, body, ease, fade, pop, snap, through

TAU = 2 * pi
rgb = lambda *c: np.asarray(c[0] if len(c) == 1 else c, np.float32).reshape(3, 1, 1)  # noqa: E731     a colour, for three planes
COBALT, SHEEN, VERMILION, BRASS, WHITE = map(rgb, (P.COBALT, P.SHEEN, P.VERMILION, P.BRASS, P.WHITE))
FX, FY = np.broadcast_to(X, (H, W)).astype(np.float32), np.broadcast_to(Y, (H, W)).astype(np.float32)
EMBER, GILT = rgb(1, .50, .12), rgb(1, .40, .05)             # hot light, and gold
LINING = rgb(.62, .20, .018)                               # of the silk
AX = np.abs(X)


# ── plain numbers: one of numpy's own would make every field it touches twice as wide and half as quick ──────
def since(times, pos):
    i, ago = P.since(times, pos)
    return i, float(ago)


def said(m):
    i, ago, long = P.said(m)
    return i, float(ago), long


def step_of(steps, m):
    """The form of this moment, as on the ceiling."""
    mv = steps.at(m.pos)
    return mv._replace(age=float(mv.age), wave=None if mv.wave is None else float(mv.wave))


def last(m, lane):
    return float(m.last(lane)[1])


# ── light on polished things ──────────────────────────────────────────────────────────────
N = 256
METALS = {
    "brass": [(0, (0, 0, 0)), (.05, (.05, .012, .001)), (.18, (.30, .085, .006)), (.40, (.78, .30, .03)), (.70, (1, .56, .11)), (.92, (1, .80, .38)), (1.1, (1, .96, .80))],
    "blue": [(0, (0, 0, 0)), (.05, (0, .002, .035)), (.18, (0, .012, .24)), (.40, (0, .05, .74)), (.70, (.01, .16, 1)), (.92, (.07, .34, 1)), (1.1, (.40, .70, 1))],
    "red": [(0, (0, 0, 0)), (.05, (.045, .001, 0)), (.18, (.26, .010, .001)), (.40, (.78, .045, .004)), (.70, (1, .12, .012)), (.92, (1, .42, .09)), (1.1, (1, .88, .60))],
}


LEVELS = 1024                                            # a metal is a scale of colours, from dark (0) to glaring (1.2)
METAL_OF = {k: np.stack([np.interp(np.linspace(0, 1.2, LEVELS), [s[0] for s in v], [s[1][c] for s in v]) for c in range(3)]).astype(np.float32) for k, v in METALS.items()}
BOTH = np.concatenate([METAL_OF["blue"], METAL_OF["red"]], 1)
CLOTH = {k: METAL_OF[k] / (1 + .45 * METAL_OF[k].max(0)) * 1.15 for k in ("blue", "red")}        # the same, less hard: the cone


@lru_cache(1)
def _room():
    """How bright what a polished thing mirrors is, by where its surface looks (up or down, left or right): a dark room with a long lamp above, its light on the floor and an open door."""
    v, u = np.mgrid[-1:1:N * 1j, -1:1:N * 1j]

    def lamp(c, w, s):
        return 1 / (1 + np.exp(np.clip((np.abs(c) - w) / s, -50, 50)))
    lum = np.maximum.reduce([lamp(v - .42 - .10 * u, .085, .018), lamp(v - .72, .035, .02) * .5, lamp(v + .55 + .12 * u, .05, .03) * .35, lamp(u - .80, .05, .02) * lamp(v, .7, .1) * .6])
    lum = lum + np.clip(v + .15, 0, 1) ** 1.5 * .20 + .018
    return (np.clip(lum, 0, 1.2) * ((LEVELS - 1) / 1.2) + .5).astype(np.intp).ravel()


def lay(pic, mask, colour):
    """Laid over what is there, not added to it: blue and gold light together would be grey and pink."""
    pic *= 1 - mask
    pic += mask * colour


def tinted(pic, mask, ink, gain=1.6):
    """What is there, in the light of another lamp where the mask is: as bright as it was, in that colour."""
    lum = np.maximum(np.maximum(pic[0], pic[1]), pic[2]) * gain
    lay(pic, mask, lum * ink + np.maximum(lum - .8, 0) * ((SHEEN if ink[2, 0, 0] > ink[0, 0, 0] else EMBER) * .8))


def look(nx, ny, turn=0.0, tilt=0.0):
    """Which level of its metal a polished surface shows that looks to (nx, ny), -1..1. turn, tilt: how far the lamps have moved."""
    half = N / 2 - 1
    i = (np.clip(nx + turn, -1, 1) * half + N / 2).astype(np.int32)
    j = (np.clip(ny + tilt, -1, 1) * half + N / 2).astype(np.int32)
    return _room().take(j * N + i)


def polish(nx, ny, kind="brass", turn=0.0, tilt=0.0):
    """And its colour, on three planes."""
    return METAL_OF[kind].take(look(nx, ny, turn, tilt), 1)


def unfold(half):
    """The left half, and the same mirrored."""
    return np.concatenate([half, half[..., ::-1]], -1)


# ── velvet ────────────────────────────────────────────────────────────────────────────────
PILE = (1 + .7 * (S.blur(S.dice(5, H, W), 1, 1) - .5)).astype(np.float32)


def velvet(gx, gy, ink=COBALT, sheen=SHEEN, light=1.0, lx=-1.0, ly=.25):
    """Cloth with these slopes. Velvet is dark where it faces you and shines where it turns away, on the side of the lamp (lx, ly). ink, light: also one for each pixel."""
    nz = 1 / np.sqrt(1 + gx * gx + gy * gy)
    a = (.022 + 1.55 * (1 - nz) * np.clip(.32 - (gx * lx + gy * ly) * nz, 0, 1.35)) * PILE * light
    b = np.clip(a - .5, 0, 1)
    return a * ink + (b * b * 1.7) * sheen


def folds(t, aside=0.0, sway=0.0, deep=9.0):
    """The slopes of a curtain. aside: how many pixels each half has been drawn from the middle; sway: a push that goes through it."""
    x = np.maximum(0, np.abs(X[0]) - aside) * np.sign(X[0])
    p = x / 46 * (1 + aside / 170) * pi + sway
    x, p = x.astype(np.float32), p.astype(np.float32)
    y = Y[::16]                                             # it hangs almost straight: a few rows are enough
    h = (np.sin(p + .8 * np.sin(x / 90 + .3 * t) + y * .012 * np.sin(x / 60)) + .45 * np.sin(2.3 * p + 1 + y * .02 + .2 * t) + .22 * np.sin(4.1 * p + 2.2)) * deep
    gx = np.gradient(h, axis=1).astype(np.float32)
    u = np.arange(H) / 16
    i = np.minimum(u.astype(int), len(gx) - 2)
    f = (u - i)[:, None].astype(np.float32)
    return gx[i] * (1 - f) + gx[i + 1] * f, np.float32(-.10)


# ── silk: the voice ───────────────────────────────────────────────────────────────────────
def silk(pic, c, w, th, lamp=.4, light=1.0, ink=VERMILION, back=LINING, moat=0.0, glow=EMBER, glow2=EMBER):
    """A ribbon across the whole width: for each column its middle c, half its width w, and how far it is twisted there, th."""
    n = pic.shape[2]
    c, w, th = (np.asarray(v, np.float32)[None, :n] for v in (c, w, th))
    co, si = np.cos(th), np.sin(th)
    half = np.abs(co) * w + np.minimum(1.4, w)
    reach = half + (14 if moat else 1)
    y0, y1 = max(0, int(32 - (c + reach).max())), min(H, int(33 - (c - reach).min()))          # the rows it can be on
    if y0 >= y1:
        return
    pic, dy = pic[:, y0:y1], Y[y0:y1] - c
    far = np.abs(dy)
    v = dy / np.maximum(half, .2)
    a = np.clip(half - np.abs(v) * half, 0, 1) * np.clip(w * 2, 0, 1)
    til = th + .72 * v * si + (.27 * np.cos(2 * th)) * (v * v)
    d = np.cos(til - lamp)
    dif = d * d * (1 + .10 * np.sin(dy * 1.9 + X[:, :n] * .35))                         # the weave
    g = np.cos(til - lamp - .4)
    g *= g                                                  # to the 30th: a hard glare
    g2 = g * g
    g4 = g2 * g2
    g = np.maximum(g4 * g4 * g4 * g2 * g, 1e-9)
    hem = np.clip((far - half + 2.4) / 1.2, 0, 1)
    keep = 1 - a
    if moat:
        keep *= 1 - np.clip(1.25 - np.maximum(far - half, 0) / 11, 0, 1) * (moat * np.clip(w / 6, 0, 1))
    a *= np.asarray(light, np.float32)
    front = co >= 0
    body_, shine = (.05 + .95 * dif) * a, (g * .75 + hem * (.10 + .6 * dif)) * a
    pic *= keep
    pic += np.where(front, ink, back) * body_
    pic += (glow if glow2 is glow else np.where(front, glow, glow2)) * shine


@lru_cache(512)
def _throw(i):
    """The shape syllable number i throws it into: (middle, twist) of each column, once and for all."""
    r = S.dice(7000 + i, 8)
    x = X[0]
    c = (6 + 9 * r[0]) * np.sin(x / (46 + 50 * r[1]) + TAU * r[2]) + 5 * np.sin(x / (22 + 16 * r[3]) + TAU * r[4])
    th = x / (38 + 46 * r[5]) * (1 if r[6] > .5 else -1) + 1.1 * np.sin(x / 70 + TAU * r[7]) + TAU * r[1]
    return c.astype(np.float32), th.astype(np.float32)


@lru_cache(2)
def _pitch(_):
    """How high he speaks, 50 times a second, without gaps and slips: -1 low .. 1 high."""
    if "voice.pitch" not in T.curves:
        return np.zeros(2, np.float32)
    p = T.curves["voice.pitch"] / 2.0
    ok = np.flatnonzero((p > 40) & (p < 80))
    p = np.interp(np.arange(len(p)), ok, p[ok]) if len(ok) else p * 0 + 57
    w = np.hanning(9)
    return np.clip((np.convolve(p, w / w.sum(), "same") - 57) / 10, -1, 1).astype(np.float32)


def voice(pic, m, size=1.0, light=1.0, squeeze=1.0, moat=.85, lamp=.4, alone=False, y=0.0, after=.35, echo=False):
    """He speaks: the ribbon. Between two words it is a thread. squeeze: how much a blow draws it together. alone: lit from one side only.
    Returns how much of it there is."""
    i, ago, long = said(m)
    if i < 0 or ago > long + after:
        return 0.0
    here = min(1.0, ago / .03) if i == 0 or m.pos - ago - (P_END(i - 1)) > after else 1.0
    here *= 1 - float(ease(ago, long + .05, long + after))
    k = snap(ago / .075)
    (c0, t0), (c1, t1) = _throw(i - 1), _throw(i)
    turn = round(float((t0 - t1).mean()) / TAU) * TAU           # the short way round
    c, th = c0 + (c1 - c0) * k, t0 + (t1 + turn - t0) * k + .35 * sin(1.3 * m.pos)
    loud = m.level("voice")
    w = (5 + 19 * loud) * size * (1 + .45 * fade(ago, .05)) * (.12 + .88 * here)
    lift = 9 * float(_pitch(0)[min(len(_pitch(0)) - 1, int(m.pos * 50))])
    if long > .2:                                           # a long one waves
        u = ago / long * 620 - 310
        b = np.exp(-((X[0] - u) / 46) ** 2)
        c, th = c + 15 * b, th + 1.5 * b
    x = np.clip((X[0] / squeeze + 255.5), 0, W - 1)          # drawn together toward the middle
    if squeeze < .999:
        at = x.astype(int)
        c, th = c[at] * (2 - squeeze), th[at]
    shine = light * (.55 + .45 * here)
    if alone:
        shine = shine * np.clip(1.15 - (X[0] + 256) / 520, .06, 1) ** 1.3
    if echo and here > .2:                                   # the shape before is still there, behind it, on its other side
        silk(pic, -.8 * c0 - lift, np.full(W, w * .75), t0 + 1.2 + .3 * ago, lamp + .5, shine * .38 * fade(max(0, ago - .1), .5), moat=.5)
    silk(pic, c * (.35 + .65 * here) + lift + y, np.full(W, w), th, lamp, shine, moat=moat * here)
    if ago < .12:                                            # the blow itself: a glint that runs out to both ends
        g = np.exp(-((AX - ago * 2600) / 40) ** 2) * (fade(ago, .07) * light)
        if g.max() > .003:
            pic += g * np.clip(1 - np.abs(Y - c[None].astype(np.float32) - (lift + y)) / max(w, 4), 0, 1) * EMBER
    return here


def P_END(i):
    """When syllable number i is over."""
    from .pop_off import SPOKEN, SPOKEN_FOR
    return float(SPOKEN[i] + SPOKEN_FOR[i])


def thread(pic, y, light, ink=EMBER, wide=1.3, glow=7.0, halo=.35):
    """A thread, or a wire, with its glow, which gets narrow where the light runs out. y, light: for each column."""
    y, light = np.asarray(y, np.float32), np.asarray(light, np.float32)
    glow = glow * np.maximum(.05, light / max(1e-6, float(light.max())))
    reach = max(3 * float(glow.max()), wide + 1)
    y0, y1 = max(0, int(32 - y.max() - reach)), min(H, int(33 - y.min() + reach))
    d = np.abs(Y[y0:y1] - y)
    e = d / glow
    pic[:, y0:y1] += (np.clip(wide + .5 - d, 0, 1) + halo * np.exp(-e) * np.clip(3 - e, 0, 1)) * light * ink


# ── brass ─────────────────────────────────────────────────────────────────────────────────
def slides(pic, items, race, light=1.0, kind="brass", step=1):
    """Slides like those of a trombone, the farthest first: (height, where the bend is, 1 from the left or -1 from the right, how thick, how wide the bend, light).
    race: where the lamp is that runs along them. step 2: half as fine across, for what is far away."""
    n = pic.shape[2]
    for y, end, side, R, gap, li in items:
        y0, y1 = int(max(0, 32 - y - gap / 2 - R - 12)), int(min(H, 32 - y + gap / 2 + R + 12))
        tip = end + side * (gap / 2 + R + 22)               # nothing of it beyond that
        x0, x1 = (0, min(n, int(tip + 257))) if side > 0 else (max(0, int(tip + 256)) // step * step, n)
        if y0 >= y1 or x0 >= x1 or li <= .01:
            continue
        xs = X[:, x0:x1:step]
        px, dy = (xs - end) * side, Y[y0:y1] - y
        bend = np.maximum(px, 0)
        q = np.maximum(np.sqrt(bend * bend + dy * dy), 1e-3)
        e = q - gap / 2
        a = np.clip(R - np.abs(e), 0, 1)
        d = np.clip(e / R, -1, 1)
        ny = d * dy / q
        nx = d * bend / q * side + (.5 * np.sin(xs * side / 70 - race)) * np.sqrt(1 - d * d)
        f = xs * side / 256 - (race * .6 - 3)
        flash = np.exp(-((f - 2.4 * np.floor(f / 2.4) - 1.2) / .13) ** 2)
        ring = np.clip(7 - np.abs(px + 46), 0, 1) + np.clip(7 - np.abs(px + 128), 0, 1)
        col = polish(nx, ny, kind, 0, .12 * np.sin(xs / 45 - race * 1.3))
        col *= .6 + 1.7 * flash
        if ring.any():                                      # where one tube goes into the other
            i = np.flatnonzero(ring[0])
            i = slice(i[0], i[-1] + 1)
            col[..., i] += (ring[:, i] * np.exp(-((ny[:, i] - .35) / .2) ** 2)) * RING
        col *= a * (li * light)
        keep = (1 - .8 * np.exp(np.minimum(R - np.abs(e), 0) / 5)) * (1 - a)       # its shadow, and itself
        if step > 1:
            col, keep = np.repeat(col, step, 2)[..., :x1 - x0], np.repeat(keep, step, 1)[:, :x1 - x0]
        p = pic[:, y0:y1, x0:x1]
        p *= keep
        p += col


RING = rgb(.6, .45, .25)


def bell(pic, x, y, R, blaze, light=1.0, ax=1.7, kind="brass", turn=0.0, inner=GILT, moat=.9):
    """A horn that looks at you: a rolled rim, spun brass with the two bright wedges that spun brass has, a throat that goes deep, and what comes out of it.
    blaze: how hard it is being blown; turn: how the wedges stand."""
    x0, x1 = int(max(0, x - R * ax - 10 + 256)), int(min(pic.shape[2], x + R * ax + 11 + 256))
    if x0 >= x1:
        return
    y0, y1 = max(0, int(32 - y - R - 28)), min(H, int(33 - y + R + 28))
    if y0 >= y1:
        return
    px, py = (X[:, x0:x1] - x) / ax, Y[y0:y1] - y
    r2 = px * px + py * py + 1e-3
    r = np.sqrt(r2)
    u = r / R
    c, s = cos(turn), sin(turn)
    one = (px * c + py * s) ** 2 / r2                        # cos² toward the lamp: a wedge on either side
    two = (px * (c * .5 - s * .866) + py * (s * .5 + c * .866)) ** 2 / r2
    o2, t2 = one * one, two * two
    o4, t4 = o2 * o2, t2 * t2
    flare = np.clip((u - .10) / .5, 0, 1)
    lum = (.07 + o4 * o4 * one + .42 * (t4 * t4 * t4 * t2)) * (.35 + .65 * flare) + .10 * np.sin(r * 1.35 + 2 * turn) * flare * (.3 + one)
    rim = .12 + 1.1 * np.exp(-((u - .945) / .022) ** 2) * (.30 + .70 * np.clip(.5 + (py * .4 - px * .25) / r, 0, 1))
    at = u > .90
    lum = (lum + at * (rim - lum)) * np.clip((u - .05) / .16, 0, 1)
    col = METAL_OF[kind].take((np.clip(lum, 0, 1.2) * ((LEVELS - 1) / 1.2)).astype(np.intp), 1)
    if blaze > .01:
        g = blaze * (np.exp(-(u / (.14 + .34 * blaze)) ** 2) * 1.5 + .45 * np.exp(-u * 2.6))
        col *= light * (1 + 1.2 * blaze * (1 - u))
        col += g * inner
        col += (np.exp(-(u / (.05 + .18 * blaze)) ** 2) * blaze) * WHITE
    else:
        col *= light
    a = np.clip(R - r, 0, 1)
    p = pic[:, y0:y1, x0:x1]
    p *= (1 - moat * np.exp(np.minimum(R - r, 0) / 6)) * (1 - a)
    p += col * a


def pistons(pic, down, glow, kind="blue", light=1.0):
    """Eight cylinders in lacquer with rings and lids of brass. down: how far each is pressed, glow: how hot its lid is, 0..1. kind: one for all or one for each."""
    w = W // 8
    drawn = {}
    for k in range(8):                                      # those that stand alike look alike
        what = float(down[k]), float(glow[k]), kind if isinstance(kind, str) else kind[k]
        if what not in drawn:
            drawn[what] = _piston(*what, light)
        pic[..., k * w:(k + 1) * w] += drawn[what]


_XS = (np.arange(W // 8, dtype=np.float32) - (W // 8 - 1) / 2)[None]
_PR = np.float32(W // 8 * .41)
_NX = np.clip(_XS / _PR, -1, 1)
_PA = np.clip(_PR - np.abs(_XS), 0, 1)
_CURVE = 5 * np.sqrt(np.clip(1 - _NX * _NX, 0, 1))
_ROD = np.clip(_PR * .30 - np.abs(_XS), 0, 1)


def _piston(down, g, kind, light):
    lac, br = polish(_NX * .2, _NX * .95, kind, 0, .05), polish(_NX * .3, _NX * .9)     # what a cylinder and a ring mirror: one row is enough
    rod = polish(0 * _NX, np.clip(_XS / (_PR * .30), -1, 1))
    top = 21 - 36 * down
    q = lac * (np.clip(.38 + .62 * np.exp((Y - top) / 34), 0, 1) * (Y < top) * _PA * (light * (.75 + .6 * g)))
    for off, thick in ((9, 2.8), (16, 1.4), (40, 1.0)):
        i = int(32 - top + off)
        i = slice(max(0, i - 4), max(0, min(H, i + 10)))
        b = np.clip(thick - np.abs(Y[i] - (top - off) + _CURVE) + .5, 0, 1) * _PA
        q[:, i] = q[:, i] * (1 - b) + br * (b * (light * (.8 + .5 * g)))
    i = slice(max(0, int(32 - top) - 8), min(H, int(32 - top) + 9))
    oval = np.clip((1 - (_XS / _PR) ** 2 - ((Y[i] - top) / 6.5) ** 2) * 7, 0, 1)
    q[:, i] = q[:, i] * (1 - oval) + (polish(_NX * .5, (Y[i] - top) / 12 + .28) * (light * (.4 + .5 * g)) + rgb(1, .55, .16) * (g * .7)) * oval
    r = _ROD * (Y > top)
    q = q * (1 - r) + rod * (r * (light * .9))
    if g > .02:                                             # the light it throws up when it lands
        q += (np.exp(-np.abs(Y - top) / 9) * np.clip(1.2 - np.abs(_XS) / _PR, 0, 1) * (g * .35)) * EMBER
    return q


@lru_cache(4)
def _fan(cy, wide, cols):
    """For ribs that fan out from (0, cy): the angle of each pixel, its cosine and sine, and how far out it is."""
    x, y = FX[:, :cols] / wide, FY[:, :cols] - cy
    a = np.arctan2(x, y)
    return a, np.cos(a), np.sin(a), np.sqrt(x * x + y * y) / 11


def flutes(phase, roll, n=26, cy=-70.0, kind="brass", wide=1.9, cols=W):
    """A sun of fluted metal: ribs that fan out from below the picture. roll: a wave of light that goes along them."""
    a, ca, sa, r = _fan(float(cy), wide, cols)
    f = a * (n / pi) + phase
    v = 2 * (f - np.floor(f)) - 1
    nz = np.sqrt(np.maximum(1 - v * v, 0))
    out = polish(v * ca, v * sa * -.8 + .25 * nz + .18 * np.sin(r - roll), kind)
    out *= .20 + .80 * np.sqrt(nz)
    return out


# ── the iris ──────────────────────────────────────────────────────────────────────────────
BLADES = 9


_IX, _IR = FX / np.float32(2.6), np.sqrt((FX / np.float32(2.6)) ** 2 + FY ** 2) + np.float32(1e-3)
_IA = np.arctan2(FY, _IX)


def iris(open_, turn, light=1.0, kind="brass", hot=0.0):
    """Nine blades of brass round a hole. open_: how wide it is, in pixels up and down; hot: how much the light behind comes through between the blades. Returns the picture, and where the hole is."""
    step = TAU / BLADES
    reach = np.arccos(np.minimum(open_ / _IR, 1))            # each blade ends in a straight edge that touches the hole: the one on top here is the last whose edge we are behind
    k = np.floor((_IA + reach - turn) / step).astype(np.intp)
    k += 2 * BLADES
    every = (np.arange(4 * BLADES) * step + turn)            # long enough that no k has to be wrapped
    of = [np.cos(every).astype(np.float32).take(k), np.sin(every).astype(np.float32).take(k)]
    ca, sa = of
    along, across = _IX * ca + FY * sa, FY * ca - _IX * sa
    dk = along - open_
    dn = open_ - along * np.float32(cos(step)) - across * np.float32(sin(step))
    t = .010 * across - .30
    lip = .35 * np.exp(-np.maximum(dk, 0) / 2.5)
    grain = .07 * np.sin(dk * .55)
    lean, tip = .8776 * .55 - lip, .4794 * .55 + t           # the way each blade leans
    col = polish(ca * lean - sa * tip + grain, sa * lean + ca * tip + grain, kind)
    col *= (.30 + .70 * np.clip(dn / 9, 0, 1)) * light
    col += np.clip(1.6 - dk, 0, 1) * light * rgb(.8, .55, .24)
    if hot > .01:
        lay(col, np.minimum(np.exp(np.minimum(dk, dn).clip(0) / -3.0) * hot, 1), rgb(1, .075, .006))
    return col, dk <= 0


def well(m, r, ink, core, speed=46.0, light=1.0):
    """What one sees through it: rings of light that come up out of the deep."""
    x = np.log2(np.maximum(r, 1.0)) * 1.6 - m.pos * speed / 24
    ring = .5 + .5 * np.sin(TAU * x)
    two = ring * ring
    return (two * two * ring * np.clip(r / 26, 0, 1.3) * light) * ink + (np.exp(-(r / 7) ** 2) * light) * core


R26 = _IR


# ── the speaker, and the slit ─────────────────────────────────────────────────────────────
_SLOPE = np.interp(np.arange(0, 400, .05), [0, 11, 12.5, 14, 58, 61, 63, 66, 70, 74, 78, 82, 86, 90, 94, 98, 200], [0, .85, 1.3, -.42, -.62, -.2, .9, 1.3, 0, -1.2, 0, 1.2, 0, -1.2, 0, .4, .1]).astype(np.float32)


def cone(x, age, push, kind="blue", light=1.0, ax=2.3, y=0.0, wave=None):
    """The speaker from the front: dome, cone, corrugated edge, in black and blue lacquer. The blow runs outward in it as a fold. x: (1, 512) places, folded or not."""
    px, py = x / ax, Y - y
    r = np.sqrt(px * px + py * py) + 1e-3
    s = _SLOPE.take((r * 20).astype(np.intp))
    if age < 1.2:
        d = r - (4 + 150 * (1 - exp(-age / .28)))
        s += (2.3 / 5 * push * exp(-age / .5)) * (np.exp(-(d / 6) ** 2) * d)
        if age < .7:
            s += (.5 * push * exp(-age / .12)) * np.exp(-r / 20)
    if wave is not None:                                    # and while the bass stands, a second, slower one
        d = r - (8 + 135 * wave)
        s += (1.7 / 6 * push) * (np.exp(-(d / 8) ** 2) * d)
    n = s / (np.sqrt(1 + s * s) * r)
    groove = np.sin(r * 1.6)
    col = CLOTH[kind].take(look(n * px, n * py), 1)
    col += (.05 + .10 * np.exp(-r / 40)) * (1 + .6 * groove) * (COBALT if kind == "blue" else VERMILION)
    col *= (1 + .12 * groove) * np.clip(1.25 - r / 125, .25, 1) * light
    return col


def slit(pic, wide, m, age, lean=.55, light=1.0, x=0.0):
    """Cuts the picture along a slanted line and draws the halves apart; in between it is molten."""
    if wide < .5:
        return pic
    side = X - x - Y * lean
    n = int(wide / 2)
    was = np.maximum(np.maximum(pic[0], pic[1]), pic[2])
    lum = np.zeros((H, W), np.float32)
    lum[:, n:] = was[:, :W - n] * (side[:, n:] >= n)
    lum[:, :W - n] += was[:, n:] * (side[:, :W - n] <= -n)
    e = np.abs(side) - wide / 2                             # negative in the gap
    lum *= (.45 + 1.7 * np.exp(-np.maximum(e, 0) / 60)) * light                         # nothing else gives light now
    out = lum * VERMILION + np.maximum(lum - .75, 0) * EMBER
    i0, i1 = int(max(0, x - wide / 2 - 32 * abs(lean) - 3 + 256)), int(min(W, x + wide / 2 + 32 * abs(lean) + 4 + 256))
    g, s = e[:, i0:i1], side[:, i0:i1]                      # it runs along the cut: long thin streams, the hottest in the middle
    along, t = Y + s * lean, m.pos
    a = _bent(s / 11 + 1.6 * np.sin(along / 13 + 3 * t), along / 30 - 3.2 * t, 1.5 * t, 9)
    b = _bent(s / 4.5 + 2.2 * a, along / 15 - 5 * t, 2 * t, 11)
    deep = np.clip(-g / max(4, wide * .5), 0, 1)
    vein = 1 - np.abs(2 * (a * .65 + b * .35) - 1)           # bright where two streams meet
    v = .20 + .95 * np.maximum(vein, 0) ** 2.2 + .28 * deep * deep + .6 * fade(age, .10)
    out[..., i0:i1] += lava(v) * ((g < 0) * light) + (np.exp(-np.abs(g) / 1.5) * (light * 1.2)) * EMBER
    return out


def _bent(x, y, z, seed):
    """S.noise for coordinates that are bent, on a grid of any size."""
    k = int(np.floor(z))
    f = z - k
    f = f * f * (3 - 2 * f)
    lattice = S.dice(77 + seed, 16, 64, 64)
    grid = (lattice[k % 16] * (1 - f) + lattice[(k + 1) % 16] * f).ravel()
    x, y = np.broadcast_arrays(x, y)
    i, j = np.floor(x), np.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    i, j = i.astype(np.intp) & 63, j.astype(np.intp) & 63
    i1, j0, j1 = (i + 1) & 63, j * 64, ((j + 1) & 63) * 64
    top = grid.take(j0 + i) * (1 - u) + grid.take(j0 + i1) * u
    return top * (1 - v) + (grid.take(j1 + i) * (1 - u) + grid.take(j1 + i1) * u) * v


def lava(v):
    return LAVA.take((np.clip(v, 0, 1.6) * (511 / 1.6)).astype(np.intp), 1)


LAVA = np.stack([np.interp(np.linspace(0, 1.6, 512), [0, .20, .42, .68, .95, 1.25, 1.6], v) for v in ((.05, .30, .85, 1, 1, 1, 1), (0, .008, .045, .13, .34, .66, .88), (0, 0, .003, .012, .04, .16, .45))]).astype(np.float32)


# ── scales ────────────────────────────────────────────────────────────────────────────────
def _tiles():
    """Plates in rows, each hanging over the one below: for each pixel which plate, and where on it."""
    best, lx, ly, mid, n = np.zeros((H, W), np.int32), np.zeros((H, W), np.float32), np.zeros((H, W), np.float32), [], 0
    for j in range(5, -2, -1):
        for i in range(-1, 24):
            cx, cy = -270 + 24 * (i + .5 * (j % 2)), 32 - 15 * j
            hit = (FX - cx) ** 2 + (FY - cy) ** 2 < 14.6 ** 2
            best[hit], lx[hit], ly[hit] = n, ((FX - cx) / 14.6)[hit], ((FY - cy) / 14.6)[hit]
            mid.append((cx, cy))
            n += 1
    return best, lx, ly, np.array(mid, np.float32)


PLATE, PX, PY, MID_ = _tiles()
CHANCE = S.dice(3, len(MID_), 3)
PLATE = PLATE.astype(np.intp)
_BEVEL = 1 - .8 * np.clip(PX ** 2 + PY ** 2, 0, 1) ** 5
_Y01 = (1 - PY) / 2 - .08
_LOOKS = (np.clip(((CHANCE[:, 1] - .5) * .4)[PLATE] - .3 * PX, -1, 1) * (N / 2 - 1) + N / 2).astype(np.int32)          # left or right: that never changes
_LOOKS_UP = .22 - .30 * PY


def scales(phi, sway, light):
    """Blue on one side, red on the other. phi: how far each plate has been turned over, 0 .. pi; sway, light: also one for each. Edge on they flash."""
    co, si = np.cos(phi), np.sin(phi)
    ny = _LOOKS_UP + ((CHANCE[:, 0] - .5) * .34 + sway + .5 * si * np.sign(co)).astype(np.float32)[PLATE]
    show = _Y01 < np.abs(co).astype(np.float32)[PLATE]
    j = (np.clip(ny, -1, 1) * (N / 2 - 1) + N / 2).astype(np.int32)
    col = BOTH.take(_room().take(j * N + _LOOKS) + np.where(co > 0, 0, LEVELS)[PLATE], 1)
    light = np.broadcast_to(light, phi.shape)
    col *= _BEVEL
    if si.max() > .15:
        col += (si ** 4).astype(np.float32)[PLATE] * (.35 + .65 * show) * GILT
        col += (.25 * si ** 12).astype(np.float32)[PLATE] * (.35 + .65 * show)
    return col * ((.05 + .95 * show) * light.astype(np.float32)[PLATE])


# ── mirrors ───────────────────────────────────────────────────────────────────────────────
@lru_cache(4)
def _mirrors(n, ax):
    """Each pixel of the upper left quarter, folded into one wedge of a kaleidoscope with n mirrors: how far out, how far across; and how far from the middle every pixel is."""
    px, py = FX / ax, FY
    r = np.sqrt(px * px + py * py)
    a = np.arctan2(py, px)
    w = pi / n
    a = np.abs((a + w) % (2 * w) - w)
    q = slice(0, H // 2), slice(0, W // 2)                   # the other three quarters are the same, mirrored
    return (r * np.cos(a)).astype(np.float32)[q], (r * np.sin(a)).astype(np.float32)[q], r.astype(np.float32)


def mirrored(src, m_, turn, size=1.0, slide=0.0):
    """The part src (3, 64, 256) of a picture, seen through mirrors: turned by `turn`, pushed outward by `slide`."""
    u, v, _ = m_
    c, s = np.cos(turn) / size, np.sin(turn) / size
    x, y = u * c - v * s + slide, u * s + v * c
    x = np.abs((x + 128) % 512 - 256)                       # and the source itself is mirrored at its edges, so there never is a hole
    y = np.abs((y + 32) % 128 - 64)
    x, y = np.minimum(x, 254.9), np.minimum(y, 62.9)
    i, j = x.astype(np.int32), y.astype(np.int32)
    f, g = x - i, y - j
    k, flat = (j * 256 + i).astype(np.intp), src.reshape(3, -1)
    top = flat.take(k, 1)
    top += (flat.take(k + 1, 1) - top) * f
    low = flat.take(k + 256, 1)
    low += (flat.take(k + 257, 1) - low) * f
    top += (low - top) * g
    half = np.concatenate([top, top[:, ::-1]], 1)
    return np.concatenate([half, half[..., ::-1]], 2)


def edges(pic, light, ink=GILT, wide=11):
    """The snare at the walls, seen here too: both ends of the screen."""
    if light > .02:
        f = np.clip((AX[:, :wide + 1] - 256 + wide) / wide, 0, 1) ** 1.5 * (light * 1.3) * ink
        pic[..., :wide + 1] += f
        pic[..., -wide - 1:] += f[..., ::-1]


# ── the scenes, with the names they have on the ceiling ───────────────────────────────────
def asleep(q, m, pic):
    """A curtain in the dark. Every stab is a lamp that falls on one fold, further to the right each time. From bar 5 on the whole of it is there, breathing, and with the
    line that climbs a light goes up in it."""
    i, ago = since(STABS, m.pos)
    if i < 0:
        return
    loud = min(1.0, m.level("music") * 1.5) ** 1.3
    gx, gy = folds(m.pos, sway=.5 * fade(ago, .25) * (1 if i % 2 else -1))
    if m.bar < 5:
        x = -218 + 62 * min(i, 7)
        light = loud * (np.exp(-((X - x) / 34) ** 2) + .10 * np.exp(-((X - x) / 110) ** 2)) * (1.1 + .9 * fade(ago, .06))
    else:
        up = float(ease(m.bar, 5.6, 8.2))
        light = loud * (.16 + .55 * float(ease(m.bar, 5, 8))) + (.9 * up + .2) * np.exp(-((Y + 34 - 74 * up) / 9) ** 2) * (.35 + .65 * loud) + .25 * fade(ago, .1)
    pic += velvet(gx, gy, light=light)


def called(q, m, pic):
    """The voice, four times: each time the curtain is torn a little further open, and it is burning behind it."""
    i, ago = since(CALL, m.pos)
    wide = (5, 13, 26, 46)[i] * (1 - .5 * fade(ago, .05))
    x = fade(ago, .16)
    gx, gy = folds(m.pos, aside=wide, sway=.4 * x)
    warm = ease(np.exp(-np.maximum(AX - wide, 0) / (46 + 60 * x)) * 1.2, .38, .60)
    out = np.sign(X)                                        # the folds are lit from the slit now
    pic += velvet(gx, gy, COBALT, SHEEN, .20) * (1 - warm) + velvet(gx * out, gy, VERMILION, EMBER, 1.0 + .9 * x, lx=1.0) * warm
    i0, i1 = 256 - int(wide) - 1, 256 + int(wide) + 1
    s = X[:, i0:i1]
    a = _bent(s / 9 + 1.5 * np.sin(Y / 11), Y / 26 - 4 * m.pos, 2 * m.pos, 9)
    v = .22 + (1 - np.abs(2 * a - 1)) ** 2 * .8 + .5 * x
    pic[..., i0:i1] = lava(v) * (np.clip(wide - np.abs(s), 0, 1) * (.35 + .65 * x))


def _behind(pic, m, mv, light=.30):
    """Behind the voice in drop 1: tubes, far away and dark; with every kick a light runs along them and they are pushed on."""
    k = mv.i + snap(mv.age / .09)
    items = [(18, 60 + 70 * sin(1.9 * k), 1, 6, 20, .8), (-18, -40 + 80 * sin(1.3 * k + 2), -1, 6, 20, .8), (0, 170 - 60 * sin(.9 * k), 1, 8, 27, 1.0)]
    slides(pic, items, 1.2 * mv.i + 3.4 * (1 - exp(-mv.age / .35)), light * (1 + 1.5 * mv.blow(.12)), step=2)


def solo(q, m, pic):
    """The curtain is thrown open. He raps, and the ribbon takes another shape on every syllable; the kick draws it together; behind it the light runs along brass; the snare is at both ends."""
    mv = step_of(SOLO, m)
    since_drop = m.pos - T.time(9)
    _behind(pic, m, mv, .50 * min(1.0, since_drop / .3))
    if since_drop < .55:
        aside = 40 + 300 * snap(since_drop / .5, 2)
        gx, gy = folds(m.pos, aside=aside, sway=2 * since_drop)
        keep = np.clip(np.abs(X) - aside + 1, 0, 1)
        cloth = velvet(gx, gy, light=1.2)
        lay(pic, keep, cloth)
        pic += np.exp(-(X / (30 + 700 * since_drop)) ** 2) * (1.3 * fade(since_drop, .09)) * EMBER
    voice(pic, m, squeeze=.55 + .45 * mv.size(), echo=m.bar >= 13)
    edges(pic, fade(last(m, "snare"), .11))


def robot(q, m, pic):
    """The machine: eight valves. One is pressed on every eighth, the one after the other to the right and back again; when the bass goes up a third there are two."""
    if m.bar < 17.12:
        solo(q, m, pic)
        return
    n = int((m.beat - 64) * 2)
    age = ((m.beat - 64) * 2 - n) * BEAT / 2
    down, glow = np.zeros(8), np.zeros(8)
    for back in range(3):
        k = n - back
        if k < 1:
            break
        for s in ((k % 16 if k % 16 < 8 else 15 - k % 16,) if k < 16 else (k % 8, 7 - k % 8)):
            a = age + back * BEAT / 2
            down[s] = max(down[s], snap(a / .035) if back == 0 else 1 - snap((a - BEAT / 2) / .10))
            glow[s] = max(glow[s], (.35 + .65 * fade(a, .06)) * max(.3, body(m)) if back == 0 else .3 * fade(a - BEAT / 2, .1))
    pistons(pic, down * .9, glow, "blue", .34 + .30 * body(m) + (.12 if n >= 16 else 0))
    if m.bar >= 20.25:
        voice(pic, m)


def _wires(pic, m, light=1.0):
    """The wires under a snare drum: seven coils of brass that tremble when it is hit, sixteen times a bar."""
    i, ago = since(T.lanes["snare"][0], m.pos)
    loud = m.level("snares")
    out = np.zeros((H, W), np.float32)
    far = 1.2 + 5 * loud
    for k in range(7):
        y = 27 - 9 * k + far * np.sin(X / 256 * pi * (1 + k % 3) + k) * sin(m.pos * 160 + k * 2)
        at = slice(max(0, int(32 - 27 + 9 * k - far - 3)), min(H, int(33 - 27 + 9 * k + far + 4)))         # the rows it can be on
        d = Y[at] - y
        c = .5 + .5 * np.sin(X * 1.05 + d * .9 + k * 2)
        run = .45 + .55 * (1 + fade(ago, .05)) * np.exp(-((X / 256 - ((i * .37 + k * .29) % 2 - 1)) / .22) ** 2)
        out[at] = np.maximum(out[at], np.clip(2.6 - np.abs(d), 0, 1) * (.35 + .65 * c * c * c) * run)
    pic += out * light * rgb(1, .36, .05)


def roll(q, m, pic):
    """The drums roll: the wires sing. Chopped vowels, one on every beat: the ribbon flips over."""
    mv = step_of(SOLO, m)
    _wires(pic, m, .30 + .55 * m.level("snares"))
    voice(pic, m, squeeze=.55 + .45 * mv.size(), size=1.05)
    edges(pic, .8 * fade(last(m, "snare"), .06))


def confession(q, m, pic):
    """The band is gone. One ribbon, lit from one side."""
    voice(pic, m, 1.15, alone=True)


def brass(q, m, pic):
    """The horns alone. Each chord is one bell, somewhere else in the dark, that opens and blazes. The last one sinks, and its light goes out while it does; and then there is one
    thread that somebody draws tight."""
    i, ago = since(HORNS, m.pos)
    kick = m.pos - T.time(25)
    if i < 0 or kick < BEAT * .4:                           # the blow that ends it: the light shrinks to a point
        u = fade(kick, .07)
        pic += np.exp(-(X / (6 + 220 * u)) ** 2 - (Y / (2 + 10 * u)) ** 2) * WHITE * (.3 + .9 * u) * fade(max(0, kick - .06), .05)
        return
    if m.pos > 42.90:
        u = (m.pos - 42.90) / (T.time(26, 3) - 42.90)
        thread(pic, (5 * (1 - u) * np.sin(X * .05 * (1 + 2 * u) + 30 * m.pos)), np.clip((300 * ease(u, 0, .7) - np.abs(X)) / 44, 0, 1) * (.25 + .75 * u), rgb(1, .16, .02), 1.0, 5)
        return
    loud = min(1.0, m.level("music") * 1.4)
    x = BLOWN[i][1] * 300
    y, dim = 0.0, 1.0
    if i == 7:
        d = float(ease(ago, .10, .42))
        y, dim = -70 * d ** 1.5, 1 - d
    size = {3: 58, 7: 60}.get(i, 46)
    if i and ago < .30:                                     # the last one cools
        bell(pic, BLOWN[i - 1][1] * 300, 0, 46, 0, .30 * fade(ago, .08), turn=.1 * i)
    blow = .35 + .65 * fade(ago, .10)
    pic += np.exp(np.sqrt(((X - x) / 2.3) ** 2 + (Y - y) ** 2) / -34) * (.16 * loud * dim) * GILT
    bell(pic, x, y, size * pop(ago), blow * loud * dim, loud * dim * (1 + .8 * fade(ago, .06)), turn=.35 * np.sin(2.1 * i) + .5 * ago * (1 if i % 2 else -1))


RIFF_X = (-168, 44, -44, 168)


def _riff(pic, m):
    """The four chords of the horns between the blows: four bells, one after the other."""
    i, ago = since(HORNS, m.pos)
    if i < 8 or ago > .26 or m.bar < 27:
        return False
    first = HORNS[HORNS > HORNS[i] - 1.6 * BEAT]
    n = int(np.searchsorted(first, HORNS[i])) % 4
    loud = min(1.0, m.level("music") * 1.3)
    if n and ago < .2:
        bell(pic, RIFF_X[n - 1], 0, 38, 0, .4 * fade(ago, .07))
    bell(pic, RIFF_X[n], 0, 40 * pop(ago), loud * (.4 + .6 * fade(ago, .09)), loud, turn=.3 * n)
    return True


def battle(q, m, pic):
    """The kick is a blow on the cone of a speaker, and one sees it run outward; the snare tears the picture in two along a slanting line, and it is molten in between; the next kick slams
    it shut. One cone, then two, then four. The horns blaze in between. When he speaks the ribbon is in front of it all."""
    mv = step_of(BATTLE, m)
    light = .30 + .70 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    if m.pos > T.time(42, 3.6):
        light *= .45
    if m.pos < T.time(27):                                  # four stabs that fall: light that shoots down ribs of lacquer
        n, ago = since(FALLS, m.pos)
        fall = float(ease(ago, 0, .20))
        cloth = flutes(.5 * mv.i, 3 + 9 * fall, 22, kind="blue" if mv.who == "b" else "red")
        band = np.exp(-((Y - 40 + 92 * fall) / 15) ** 2)
        pic += cloth * ((.35 + 1.5 * band) * light) + (band * (.8 * fade(ago, .1))) * (SHEEN if mv.who == "b" else EMBER)
        voice(pic, m, .8)
        return
    fold_ = 0 if m.bar < 31 else 1 if m.bar < 37 else 2
    x = X if fold_ == 0 else AX[:, :256] - 128 if fold_ == 1 else np.abs(AX[:, :128] - 128) - 64          # one cone is enough: the others are its mirror images
    blue = mv.who == "b"
    j = mv.i if blue else mv.i - 1                          # the last kick still rings in it
    while j > 0 and BATTLE.who[j] != "b":
        j -= 1
    riff = since(HORNS, m.pos)[1] < .24 and m.bar >= 27
    i, ago, long = said(m)
    talking = ago < long + .2
    dim = (.30 if riff else 1) * (.55 if talking else 1)
    c = cone(x, m.pos - float(BATTLE.t[j]), 1.0, "blue", light * dim * (1.45 if blue else .75) * (1 + .7 * mv.blow(.06)), 2.3 if fold_ < 2 else 1.5, wave=mv.wave if blue else None)
    for _ in range(fold_):
        c = unfold(c)
    pic += c
    if blue:                                                # it is slammed shut, and the seam still glows
        was = 1 - snap(mv.age / .05)
        if mv.old == "r" and mv.age < .5:
            if was > .02:
                pic[:] = slit(pic, 92 * was, m, mv.age, light=.9)
            else:
                pic[..., 200:312] += np.exp(-np.abs(X[:, 200:312] - Y * .55) / 1.5) * (fade(mv.age, .15) * 1.4) * VERMILION
        if mv.blow(.06) > .001:                             # the blow itself, over all of it
            g = np.exp(np.sqrt((x / 2.3) ** 2 + Y * Y) / -16) * mv.blow(.06)
            for _ in range(fold_):
                g = unfold(g)
            pic += g * SHEEN
    else:
        wide = 92 * (snap(mv.age / .06) * (1 + .22 * mv.blow(.09)) + (.25 * mv.wave if mv.wave is not None else 0))
        pic[:] = slit(pic, wide, m, mv.age, lean=.55 if mv.i % 4 else -.55, light=max(.35, light) * dim)
    _riff(pic, m)
    if talking:
        voice(pic, m, 1.0, echo=33 <= m.bar < 35)


SLIDE_AT = [(20, 1, 6.5, 22, .75), (-20, -1, 6.5, 22, .75), (6, -1, 7, 24, .9), (-6, 1, 8, 27, 1.0)]


def elbows(q, m, pic):
    """Trombones, nothing but the slides: with every beat all of them are somewhere else, and stand. From 47 on twice as fast; in 50 every sixteenth takes something away."""
    if 46.5 <= m.bar < 47 or m.bar >= 50.5:
        voice(pic, m, 1.1, alone=True)
        edges(pic, fade(m.pos - T.time(int(m.bar), 3), .1))
        return
    rate = 1 if m.bar < 47 else 2
    n = int(m.beat * rate)
    age = (m.beat * rate - n) * BEAT / rate
    kick = int(m.beat) % 2 == 0
    left = 9
    if m.bar >= 50:
        left = 8 - int((m.beat - 196) * 4)
        age = ((m.beat * 4) % 1) * BEAT / 4

    def end(n, k):
        side = SLIDE_AT[k][1]
        r = S.dice(4400 + n, 4)[k]
        far = r if (n + k) % 2 else 1 - .45 * r
        return side * (-190 + 400 * far)
    k = snap(age / .075)
    over = 14 * exp(-age / .06) * sin(age * 40)
    items = []
    for j, (y, side, R, gap, li) in enumerate(SLIDE_AT):
        x = end(n - 1, j) + (end(n, j) - end(n - 1, j)) * k + side * over
        if m.bar >= 50 and j >= (left + 1) // 2:
            continue
        items.append((y, x, side, R, gap, li))
    ink = VERMILION if kick else BRASS
    glow = np.exp(-((Y + (12 if kick else -12)) / 22) ** 2) * (.10 + .16 * fade(age, .10))
    pic += glow * ink
    slides(pic, items, .9 * n + 2.6 * (1 - exp(-age / .16)), .85 + .5 * fade(age, .07), "red" if kick else "brass")
    if m.bar >= 49.7:
        voice(pic, m, .9)


def cypher(q, m, pic):
    """An iris of brass. The kick throws it open: there is blue behind it, deep; the snare shuts it, and what burns shows only between the blades. In between it turns by one blade.
    At 51 and 59, one blow: shut to a point, and for six beats it opens."""
    mv = step_of(CYPHER, m)
    if (52.5 <= m.bar < 53) or (60.5 <= m.bar < 61) or m.bar >= 66.5:
        voice(pic, m, 1.15, alone=True)
        edges(pic, mv.blow(.1))
        return
    light = .35 + .65 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    step = TAU / BLADES
    slow = mv.big and mv.who == "g"
    turn = (mv.i + snap(mv.age / .09)) * step * .5 + (step * .5 * float(ease(mv.wave)) if mv.wave is not None else 0)
    if slow:
        u = min(1.0, mv.age / (5.4 * BEAT))
        open_, turn = .8 + 34 * u ** 1.25, .15 + 1.5 * u * u
        ink, core, hot = GILT, WHITE, .9 * fade(mv.age, .3)
        glare = 1.0
    elif mv.who == "g":
        open_, ink, core, hot, glare = 24 + 7 * (mv.i % 2), GILT, WHITE, .2, 1.0
    elif mv.who == "b":
        open_, ink, core, hot, glare = 2 + 24 * snap(mv.age / .10) + 5 * mv.blow(.10), COBALT, SHEEN, 0.0, 1.0
    else:
        open_, ink, core, hot, glare = 1.2 + 25 * (1 - snap(mv.age / .06)), VERMILION, EMBER, .35 + .9 * mv.blow(.14), 1.3
    i, ago, long = said(m)
    talking = ago < long + .15 and not slow
    if mv.who == "r" and talking:                           # a syllable gets through
        open_ += 9 * fade(ago, .10)
    out, hole = iris(open_, turn, light * (.62 if talking else .85) * (1 + .6 * mv.blow(.05)), hot=hot * light)
    pic += out
    wide = open_ * 1.07 + 1                                 # no more than that is seen of what is behind
    at = slice(max(0, int(32 - wide)), min(H, int(33 + wide))), slice(max(0, int(256 - 2.6 * wide)), min(W, int(257 + 2.6 * wide)))
    behind, hole = well(m, R26[at], ink * 1.25, core * glare, light=light), hole[at]
    pic[(slice(None), *at)] += (behind - pic[(slice(None), *at)]) * hole
    spill = np.exp(np.maximum(R26 - open_, 0) / -15) * (R26 > open_)
    tinted(pic, np.minimum(spill * (1.7 * light), 1), ink if mv.who != "g" else EMBER, 1.5)
    if mv.big:
        pic += np.exp(-(R26 / 16) ** 2) * (1.2 * fade(mv.age, .09)) * WHITE
    if talking and mv.who != "r":
        voice(pic, m, .8)
    edges(pic, mv.blow(.1) * (mv.who == "r"))


def liquid(q, m, pic):
    """No drums: the cloth lies there, and every new chord is one long wave through it, from one end to the other. In 67 it still has the red of the drop, and the wave dyes it blue.
    Who sings is a thread of gold that rides on it, and stands up with every syllable."""
    i, ago = since(CHORDS, m.pos)
    i = max(i, 0)
    ago = m.pos - float(CHORDS[i])
    long = float((CHORDS[i + 1] if i + 1 < len(CHORDS) else CHORDS[i] + 2 * BAR) - CHORDS[i])
    way = 1 if i % 2 == 0 else -1
    u = (X[0] * way / 250 + 1) / 2
    w = ago / max(1.6, long) * 1.9 + .06
    crest = np.exp(-((u - w) / .13) ** 2) - .5 * np.exp(-((u - w + .25) / .13) ** 2)
    x = X[0]
    y = Y[::4]                                              # soft cloth: every fourth row is enough
    slant = y * (.9 + .5 * np.sin(x / 80))
    h = 78 * np.interp(np.clip(x + slant * .9 * way, -256, 256), x, crest).astype(np.float32)
    h = h + 6.5 * np.sin((x + 1.7 * y) / 30 + .5 * np.sin(x / 60 + .4 * m.pos) + .35 * m.pos) + 2.6 * np.sin((x - 2.3 * y) / 17 - .5 * m.pos)
    h = np.repeat(np.concatenate([h, 2 * h[-1:] - h[-2:-1]]), 4, 0).astype(np.float32)
    h = (h[:-3] + h[1:-2] + h[2:-1] + h[3:])[:H] / 4
    gx, gy = np.gradient(h, axis=1).astype(np.float32), -np.gradient(h, axis=0).astype(np.float32)
    soft = .8 + .5 * m.level("music")
    ink, sheen = COBALT, SHEEN
    if m.bar < 69:
        old = np.clip((u - w) / .05, 0, 1)[None]
        ink, sheen = COBALT + (VERMILION - COBALT) * old, SHEEN + (EMBER - SHEEN) * old
    pic += velvet(gx, gy, ink, sheen, soft * (.95 + .8 * np.clip(crest, 0, 1)), lx=-.9 * way, ly=.45)
    n, since_, held = said(m)
    if m.bar > 70.2 and since_ < held + .8:
        quiet = 1 - float(ease(since_, held + .1, held + .8))
        up = np.exp(-((np.abs(x) / 256 - since_ / max(.3, held) * 1.1) / .22) ** 2)
        r = S.dice(600 + n, 3)
        yy = 12 * crest + (9 + 6 * m.level("voice")) * up * (1 if n % 2 else -1) + 6 * np.sin(x / (50 + 30 * r[0]) + TAU * r[1] + 1.5 * since_) * quiet
        pic *= (1 - .6 * quiet * np.exp(np.abs(Y - yy) / -5))
        thread(pic, yy[None], (quiet * (.55 + .45 * up + .5 * fade(since_, .1)))[None], rgb(1, .55, .14), 1.7, 6, .45)


@lru_cache(1)
def _horn():
    """One big instrument in eleven parts, each lit by itself: [(where, picture, how much of what is
    behind it is left)]."""
    parts = []
    tubes = [(24, 200, 1, 5, 14, 1.0), (-24, -210, -1, 5, 14, 1.0), (14, -60, 1, 6, 20, 1.0), (-14, 70, -1, 6, 20, 1.0), (4, 120, 1, 7, 26, 1.0), (-3, -130, -1, 7.5, 28, 1.0)]
    for k, it in enumerate(tubes):
        a, b = np.zeros((3, H, W), np.float32), np.ones((3, H, W), np.float32)
        slides(a, [it], .8 * k + 1)
        slides(b, [(*it[:5], .011)], .8 * k + 1, 0)
        parts.append((a, 1 - b[0]))
    for x, R, ax in ((-150, 27, 1.25), (-92, 23, 1.25), (92, 23, 1.25), (150, 27, 1.25), (0, 46, 1.6)):
        a, b = np.zeros((3, H, W), np.float32), np.ones((3, H, W), np.float32)
        bell(a, x, 0, R, 0, 1.0, ax, turn=x / 500)
        bell(b, x, 0, R, 0, 0, ax)
        parts.append((a, 1 - b[0]))
    out = []
    for a, cover in parts:
        there = cover > .004
        y, x = np.flatnonzero(there.any(1)), np.flatnonzero(there.any(0))
        at = slice(y[0], y[-1] + 1), slice(x[0], x[-1] + 1)
        out.append((at, a[(slice(None), *at)].copy(), 1 - cover[at]))
    return out


@lru_cache(12)
def _whole_horn(many):
    """The first so many parts laid over each other, each with its own lamp: only their light is still open. [(where, picture)]"""
    keep, out = np.ones((H, W), np.float32), []
    for at, a, k in _horn()[:many][::-1]:
        out.append((at, a * keep[at]))
        keep[at] *= k
    return out[::-1], keep


def _lit(pic, m, lights, sweep):
    """The instrument with these lamps on its parts, and one lamp that goes over all of it at sweep, -1 .. 1."""
    many = sum(li > .005 for li in lights)                   # they go on one after the other
    parts, keep = _whole_horn(many)
    out = np.zeros((3, H, W), np.float32)
    for (at, a), li in zip(parts, lights):
        out[(slice(None), *at)] += a * li
    out *= 1 + 1.4 * np.exp(-((X / 256 - sweep - Y / 200) / .16) ** 2)
    pic *= keep
    pic += out


def rebuilt(q, m, pic):
    """A click, and a lamp goes on over one part of something big; another click, another part, until one sees that it is one instrument with five bells. Then the kick comes, and it is played."""
    n, ago = since(CLICKS, m.pos)
    chord = m.pos - T.time(75)
    if m.bar < 79:
        have = n + 1
        lights = [0.0 if k >= have else (.42 + .9 * fade(ago, .10) if k == have - 1 else .42) for k in range(11)]
        if have > 11:
            lights = [.42 + (.5 * fade(ago, .12) if k == (n * 4) % 11 else 0) for k in range(11)]
        if chord < 2 * BEAT:
            pic += velvet(*folds(m.pos), light=.8 * fade(chord, .35))
        _lit(pic, m, lights, (m.beat * .25) % 1 * 2.6 - 1.3)
        if m.bar >= 78.3:
            voice(pic, m, 1.0)
        return
    mv = step_of(CLIMB, m)
    heavy = int(m.beat) % 2 == 0
    up = float(ease(m.bar, 79, 83))
    lights = [.34 + .20 * up + (.75 if (k % 2 == mv.i % 2) else .15) * fade(mv.age, .13) for k in range(11)]
    _lit(pic, m, lights, (mv.i * .7 + snap(mv.age / .25)) % 2.6 - 1.3)
    k = 10 if heavy else 6 + mv.i % 4                       # and one bell blows
    x, R, ax = ((-150, 27, 1.25), (-92, 23, 1.25), (92, 23, 1.25), (150, 27, 1.25), (0, 46, 1.6))[k - 6]
    b = mv.blow(.16)
    if b > .03:
        u = np.sqrt(((X - x) / ax) ** 2 + Y * Y) / R
        pic += ((np.exp(-(u / .35) ** 2) * 1.3 + .25 * np.exp(-u * 1.6)) * b) * (SHEEN * 1.2 if heavy else GILT * 1.3)
    if 79.5 <= m.bar < 80 or m.bar >= 82.3:
        voice(pic, m, 1.0)


def crew(q, m, pic):
    """All eight valves at once, four up and four down on every snare, in blue, then in both, then in red. In 90 the bell comes nearer and nearer until there is nothing but what comes out of it."""
    mv = step_of(CLIMB, m)
    ago = last(m, "kick")
    if m.bar >= 90:
        u = min(1.0, max(0.0, (m.bar - 90) / .95))
        R = 30 * 14 ** (u ** 1.3)
        glow = .15 + .85 * u ** 2
        bell(pic, 0, 0, R * (1.015 if sin(m.beat * 8 * pi) > 0 else .985), glow, .9, 1.9, turn=2.2 * u, inner=GILT)
        pic += (np.exp(np.sqrt((X / 2.2) ** 2 + Y * Y) / -(6 + 160 * u ** 3)) * u ** 2) * (EMBER + (WHITE - EMBER) * u)
        if m.bar < 90.3:
            voice(pic, m, 1.0)
        return
    two = int(m.bar - 83) // 2
    a, b = (np.arange(8) % 2 == mv.i % 2), (np.arange(8) % 2 != mv.i % 2)
    s = snap(mv.age / .05)
    down = .80 * (a * s + b * (1 - s))
    glow = a * (.25 + .75 * fade(mv.age, .08))
    if m.bar >= 89:
        n = int((m.beat - 352) * 4)
        glow = np.maximum(glow, 1.0 * (np.arange(8) == n % 8))
    up = .42 + .25 * float(ease(m.bar, 83, 89)) + .25 * fade(ago, .10)
    pistons(pic, down, glow, "blue" if two == 0 else ("blue", "red") * 4 if two == 1 else "red", up + .08)
    if m.bar >= 89:
        voice(pic, m, 1.0)


def fallen(q, m, pic):
    """The curtain comes down, all of it at once, and out of the picture. Then black, and a wire that begins to glow while a voice swells; and when he speaks it is the ribbon."""
    age = m.pos - T.time(91)
    if age < .75:
        top = 40 - 90 * (age / .7) ** 1.8
        gx, gy = folds(m.pos, sway=3 * age, deep=11)
        pic += velvet(gx, gy, light=1.3 * np.clip(top - Y + 12 * S.noise(X / 40, 0 * Y[:1], 0, 4) * (age > .05), 0, 1) * (1 - age / .9)) + (1 - float(ease(age, 0, .12))) * (WHITE * .5)
        return
    if m.bar < 92.5:
        x = m.level("voice")
        long = 256 * float(ease(m.bar, 91.6, 92.5))
        if x > .02:
            y = 2.2 * x * np.sin(X * .11 + 40 * m.pos) * np.exp(-(X / 200) ** 2)
            thread(pic, y, ease(1.2 * long - np.abs(X), 0, 70) * min(1, 1.7 * x), rgb(1, .15 + .3 * x, .02 + .06 * x), .8 + 1.2 * x, 5 + 5 * x, .5)
        return
    voice(pic, m, 1.15, alone=True)


def golden(q, m, pic):
    """The horns stand up: a sun of fluted brass from edge to edge. One blow, and a wave of light goes slowly out along the ribs. Then the light comes down in steps, and climbs again; and with
    the sixteenths the ribs begin to turn."""
    mv = step_of(GOLDEN, m)
    light = .35 + .65 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    phase = .5 * mv.i
    if mv.i == 0:
        roll_ = 7.5 * mv.age + 5 * (1 - exp(-mv.age / .2))
        pic += flutes(0, roll_) * light * .62 * (1 + .9 * mv.blow(.12))
        pic += np.exp(np.sqrt((X / 2.6) ** 2 + (Y + 40) ** 2) / -34) * (light * .5) * GILT
        lay(pic, mv.blow(.05), WHITE)
        return
    if m.bar < 95:
        step = (0, 0, 1, 2, 3, 3, 2, 1, 0)[min(8, mv.i)]
        high = 30 - 17 * step
        lamp = .16 + .95 * np.clip((high - Y) / 5 + .5, 0, 1) * (1 - .5 * np.clip((high - Y) / 70, 0, 1))
        pic += flutes(phase, 2.0 * mv.i, 26) * (lamp * light * .8)
        pic += (np.exp(-np.abs(Y - high) / 1.6) * light) * EMBER * (.5 + .7 * mv.blow(.1))
        return
    n, ago = since(STEPS16, m.pos)
    u = float(ease(m.bar, 95, 95.95))
    pic += flutes(n * .25, 1.3 * n, 26) * (.55 + .35 * u) * (1 + .3 * fade(ago, .04))
    glow = np.exp(np.sqrt((X / 2.6) ** 2 + (Y + 46) ** 2) / -(20 + 60 * u))
    pic *= 1 + 1.6 * u * glow                  # hotter and hotter from below, but always metal
    pic += (glow * glow * (.12 + .5 * u)) * EMBER


def says_it(q, m, pic):
    """Black, and the voice: one ribbon, lit from one side, that jumps from shape to shape and is gone between the syllables."""
    if m.pos < T.time(96, 1.4) or m.pos > T.time(96, 4.94):
        return
    voice(pic, m, 1.0 + .35 * float(ease(m.bar, 96.3, 96.9)), alone=True, after=.12)


def _wedge(m, mv, who, light, bright=0.0):
    """What lies between the mirrors: tubes, a ribbon and a bell, small, (3, 64, 256). It is drawn on the left half of a screen."""
    src = np.zeros((3, H, 256), np.float32)
    k = mv.i + snap(mv.age / .10)
    kind = "blue" if who == "b" else "red" if who == "r" else "brass"
    slides(src, [(17, -80 + 50 * sin(1.7 * k), 1, 7, 24, .9)], 1.1 * mv.i + 3 * (1 - exp(-mv.age / .4)), 1.0, "brass")
    slides(src, [(-14, -120 + 60 * sin(1.1 * k + 1), 1, 9, 26, 1.0)], .7 * mv.i + 3 * (1 - exp(-mv.age / .4)), 1.1, kind)
    x = X[0]
    silk(src, 16 * np.sin(x / 34 + 1.3 * k) + 4, np.full(W, 11.0), x / 16 + 1.6 * k + 1.5 * mv.age, .4, 1.0, VERMILION if who != "r" else GILT * .9, COBALT if who == "b" else GILT * .7, moat=.7, glow2=SHEEN if who == "b" else EMBER)
    bell(src, -205, 6, 30, .35 + .65 * mv.blow(.15) + bright, 1.1, 1.0, kind, .3 * k)
    return src * light


def finale(q, m, pic):
    """97: a wall of little plates, blue on one side, red on the other. The blow comes in at the left edge and turns them over, one after the other, and leaves the screen on the right: from there it
    goes on over the ceiling. With the four stabs of 98 they show their edges, and those are gold. 101: all of it between mirrors. 105: every cut sets one half against the other.
    109: the mirrors, the sun and the gold together, and every blow sets it off from the middle."""
    mv = step_of(CREW, m)
    part = min(3, int((m.bar - 97) // 4))
    light = .34 + .66 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    if 100.55 <= m.bar < 101 or 104.55 <= m.bar < 105:
        voice(pic, m, 1.2, alone=True, after=.4)
        return
    if part == 0:
        if m.bar >= 98.5 and m.bar < 99:                    # four stabs fall through it
            n, ago = since(FALLS, m.pos)
            down = float(ease(ago, 0, .22))
            y = 44 - 100 * down
            phi = np.where(MID_[:, 1] > y, 0.0, pi) if n % 2 else np.where(MID_[:, 1] > y, pi, 0.0)
            near = np.exp(-((MID_[:, 1] - y) / 11) ** 2)
            phi = phi * (1 - near) + near * pi / 2
            pic += scales(phi.astype(np.float32), .2 * near, .45 + 1.6 * near)
            lay(pic, np.exp(-((Y - y) / 6) ** 2) * (1 - .6 * down), GILT + (WHITE - GILT) * np.exp(-((Y - y) / 2.5) ** 2))
            return
        f = through(mv)
        now, was = (pi if mv.who == "r" else 0.0), (pi if mv.old == "r" else 0.0)
        if mv.big:
            was = pi - now
        x = MID_[:, 0] + .45 * MID_[:, 1] + 22 * (CHANCE[:, 2] - .5)
        u = np.clip((-300 + 330 * (f + 2) - x) / 74, 0, 1)
        u = u * u * (3 - 2 * u)
        phi = was + (now - was) * u
        drift = .22 * np.sin(MID_[:, 0] / 46 - 5 * m.pos + MID_[:, 1] / 20) * (.4 + .6 * body(m))
        glint = np.exp(-(((MID_[:, 0] / 256 - 2.2 * mv.age + 1.6) % 2.6 - 1.3) / .22) ** 2)
        pic += scales(phi.astype(np.float32), drift.astype(np.float32), (light * (.85 + .6 * glint) * (1 + .6 * mv.blow(.06))).astype(np.float32))
        if mv.big:
            lay(pic, np.clip(np.exp(-np.abs(X + 256 - 3400 * mv.age) / 60) + fade(mv.age, .03), 0, 1) * fade(mv.age, .12), WHITE)
    elif part == 1:
        who = mv.who
        mir = _mirrors(6, 2.2)
        src = _wedge(m, mv, who, light)
        jump = mv.i * .55 + .55 * snap(mv.age / .08)
        pic += mirrored(src, mir, jump + .10 * mv.age, .85 * mv.size() + .25, 14 * mv.age + 30 * snap(mv.age / .2)) * (.80 + .7 * mv.blow(.07))
        lay(pic, np.exp(-(mir[2] / (7 + 16 * mv.blow(.12))) ** 2), (SHEEN * 1.3 if who == "b" else EMBER * 1.2) * light)
        _wave_out(pic, mir[2], mv, light)
    elif part == 2:                                         # two materials, one cut
        cut, ago = since(CHOPS, m.pos)
        even = cut % 2 == 0
        shift = 9 * (1 if even else -1) * (1 + .8 * fade(min(ago, 1), .05))                 # and they slide against each other
        a = flutes(.5 * cut, 4 + 7 * (1 - exp(-min(ago, 1) / .12)), 22, kind="red", cy=-62 - shift) * .85
        b = unfold(cone(AX[:, :256] - 128, min(ago, 1.0), 1.2, "blue", 1.0, 1.7, shift))
        edge = X - Y * .35 * (1 if even else -1)
        right = edge > 0
        pic += np.where(right == even, a, b) * (light * (1 + .5 * fade(min(ago, 1), .05)))
        g = np.exp(np.abs(edge) / -2.2) + .30 * np.exp(np.abs(edge) / -26)
        pic += (g * (.55 + .9 * fade(min(ago, 1), .09))) * EMBER
        i, spoke, long = said(m)
        if spoke < long + .2 and m.bar % 2 >= .5:
            voice(pic, m, 1.0)
    else:
        mir = _mirrors(8, 2.0)
        src = _wedge(m, mv, mv.who, light, .4)
        jump = mv.i * .4 + .4 * snap(mv.age / .08)
        fan = flutes(.5 * mv.i + .6 * mv.age, 6 + 9 * (1 - exp(-mv.age / .3)), 22, cols=256) * light
        src = np.maximum(src, fan * (np.clip((X[:, :256] + 150) / 60, 0, 1) * .8))
        size = (.55 + .45 * snap(mv.age / .14)) * (1 + .10 * mv.age)
        pic += mirrored(src, mir, -jump - .16 * mv.age, .9 * size + .1, 40 * snap(mv.age / .25) + 20 * mv.age) * (.85 + .7 * mv.blow(.07))
        r = mir[2]
        ray = .5 + .5 * np.cos(_RAYS + 2 * jump)
        ray *= ray
        core = np.exp(-(r / (9 + 20 * mv.blow(.13))) ** 2) * 1.5 + ray * ray * ray * np.exp(-r / (16 + 40 * mv.blow(.2))) * .8
        lay(pic, np.clip(core, 0, 1) * light, (EMBER + (WHITE - EMBER) * np.clip(core - .55, 0, 1)) * (1.05 + .3 * mv.blow(.1)))
        _wave_out(pic, r, mv, light, .9)
        heat = S.sparks(mv.age, 70, mv.i, 0, 0, 900, 90, 180, 240, .8, 1.5, .03)
        pic += heat * (GILT * 1.2)
        if mv.big:
            lay(pic, mv.blow(.045), WHITE)


_RAYS = np.arctan2(FY, FX / 2) * 16                       # sixteen rays


def _wave_out(pic, r, mv, light, much=.7):
    """In the long holds a ring of light goes out through all of it."""
    if mv.wave is not None:
        g = np.exp(-((r - 150 * mv.wave) / 9) ** 2) * (much * light)
        pic *= 1 + 2.2 * g
        pic += g * (.10 * EMBER)


def last_word(q, m, pic):
    voice(pic, m, 1.2, alone=True, after=.3)


def statue(q, m, pic):
    """The last blow: the sun, once more, white. Then the curtain closes, one piece with every chord, until one fold at the left is all there is: the one it began with."""
    age = m.pos - T.time(113)
    loud = min(1.0, m.level("music") * 1.6 + .1) * float(ease(m.pos, T.seconds - .1, T.seconds - 1.0))
    n = max(0, since(HORNS, m.pos)[0] - (len(HORNS) - 5))
    ago = since(HORNS, m.pos)[1]
    bright = max(loud * .5, fade(age, .5)) * (1 - float(ease(m.bar, 113.6, 114)))
    if bright > .002:
        pic += flutes(0, 7 * age + 5 * (1 - exp(-age / .2))) * bright
    lay(pic, .95 * fade(age, .10), WHITE)
    if n >= 1:
        gaps = (300, 170, 95, 34, 0)
        k = snap(ago / .16)
        aside = gaps[n - 1] + (gaps[n] - gaps[n - 1]) * k
        gx, gy = folds(m.pos, aside=max(0, aside), sway=1.2 * fade(ago, .2) * (1 if n % 2 else -1))
        keep = np.clip(AX - aside + 1, 0, 1)
        lamp = loud * (.75 * (1 - float(ease(m.bar, 113.75, 114.05))) + 1.2 * np.exp(-((X + 218) / 36) ** 2))
        lay(pic, keep, velvet(gx, gy, light=lamp + .5 * fade(ago, .08) * (n < 4)))


def draw(name, q, m, r):
    pic = np.zeros((3, H, W), np.float32)
    globals()[name](q, m.tune.at(float(m.pos)), pic)
    out = np.empty((H, W, 3), np.float32)
    for k in range(3):
        out[..., k] = pic[k]
    r.screen = np.clip(out, 0, 1, out=out)


_horn()                                                     # it takes a moment: now, not in the middle of the song
