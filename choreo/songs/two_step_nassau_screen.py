"""The LED screen of "2-step Nassau" is the windscreen of the car. It has the shape for it: 512 x 64.

We look out over the bonnet, and the bonnet is the ceiling: what comes down the road at the kick hits the bumper and runs on
over our heads; when the hydraulics tip the light up there, the horizon in the glass tips with it (the same function, CAR).
On land there is a night road out there. At the great silence the road ends, and through the same glass we look at water.

    kick     a bar of light on the road, that reaches the bumper on the beat; at sea the slap of a wave
    snare    chrome: the two pillars left and right of the glass
    brass    headlights that come the other way and hit the glass, one chord each; at sea they have become the sun
    riff     the horns in every second bar: a row of cars on land, gulls at sea, and at the very end the dancers, one a note
    growl    the neon of the street, bent over the glass in arcs, that jumps on with every cut, in the colour of its note; at sea the water itself
    hats     cat's eyes on the road, one pair each, that light up and shoot past; at sea glints on the crests
    voice    a pair of neon lips as wide as the glass
    the doll on the dashboard: at the fake-out alone, before the last four bars with a partner, in the last four bars a whole chorus line,
             as high as the glass and with the sea inside, and at the end alone again, when the engine is off

There are no words. What this road leads to hangs over it as a neon sign (bars 47 and 48): an island, a palm, the sea, the sun.
Lengths are pixels, x from the middle, y up, as in choreo/screen.py. A letter in the scores below is a sixteenth.
"""
from __future__ import annotations

import math
from functools import lru_cache, wraps

import numpy as np

from .. import screen as S
from . import two_step_nassau as car
from .two_step_nassau import (SPRAY, CHROME, CLAPS, CORAL, COUGHS, DRIPS, EMBER, FLAMINGO, FOAM, GOLD, HATS, HEYS, HIGH, KICKS, LOUD, NOTES, PLACE, PLUCKS, RIFF, SIX, SNARES, STABS, STEP, TAU, TURQ, WOBBLE,
                              T, bump, chord, drip_at, ease, glide, hit, rgb, score, since, six, spring, switched_on, thrown, tune, vowels)

X, Y, W, H = S.X, S.Y, S.W, S.H
NIGHT, BLUE = rgb(0, .10, .52), rgb(0, .34, .88)

# ── the score is in the show. Only the screen has these ────────────────────────────────────
HORNS = score("""
    9,13,45,49         ....B...........
    29,33              .......B........
    37,41              ...............B
    79,87              .........B.B.B..
""")["B"]
STROKES = score("""
    53                 ....s.......s.s.
    54                 s........s......
    55                 ....s.......s...
    56,58              ...s.....s...s..
    57                 ....s.......s...
""")["s"]


def loud_hat(m, decay=.045):
    """The open hat on two and four."""
    return hit(HEYS, m, decay)


# ── drawing ───────────────────────────────────────────────────────────────────────────────
def patch(x, y, rx, ry):
    """(part of the screen, coordinates from (x, y) there), None if it is out of sight."""
    x0, x1 = max(0, int(x - rx) + 256), min(W, int(x + rx) + 257)
    y0, y1 = max(0, int(32 - y - ry)), min(H, int(32 - y + ry) + 1)
    return None if x0 >= x1 or y0 >= y1 else ((slice(y0, y1), slice(x0, x1)), X[:, x0:x1] - x, Y[y0:y1] - y)


def put(c, mask, colour, at=slice(None)):
    """Light through a mask, on what is there. Channel by channel: three times as fast. A colour may be one for each pixel."""
    colour, part = np.asarray(colour, np.float32), c[at]
    for k in range(3):
        light = colour[..., k]
        if light.ndim or light:
            part[..., k] += mask * light


def table(*stops):
    """Colours for 0..1."""
    u = np.linspace(0, 1, 512)
    return np.stack([np.interp(u, [s[0] for s in stops], [s[1][k] for s in stops]) for k in range(3)], 1).astype(np.float32)


# metal: dark, then the colour, then a hot edge
CHROMED = {"low": table((0, 0 * CORAL), (.25, .30 * EMBER), (.62, rgb(.75, .035, .02)), (.86, rgb(1, .12, .03)), (1, rgb(1, .50, .30))),
           "high": table((0, 0 * CORAL), (.25, .40 * EMBER), (.62, rgb(1, .26, .05)), (.86, rgb(1, .48, .08)), (1, rgb(1, .88, .60))),
           "flamingo low": table((0, 0 * CORAL), (.25, rgb(.16, 0, .09)), (.62, rgb(.62, .01, .26)), (.86, rgb(.95, .05, .30)), (1, rgb(1, .45, .55))),
           "flamingo high": table((0, 0 * CORAL), (.25, rgb(.24, .01, .04)), (.62, rgb(1, .10, .13)), (.86, rgb(1, .30, .18)), (1, rgb(1, .75, .55))),
           "coral": table((0, 0 * CORAL), (.25, .35 * EMBER), (.62, .9 * CORAL), (.86, rgb(1, .30, .05)), (1, CHROME)),
           "flamingo": table((0, 0 * CORAL), (.25, rgb(.20, 0, .06)), (.62, .9 * FLAMINGO), (.86, rgb(1, .16, .22)), (1, rgb(1, .62, .55)))}
WATER = table((0, FOAM), (.10, TURQ), (.45, rgb(0, .52, .62)), (1, rgb(0, .10, .46)))
POOL = table((0, rgb(1, .16, .26)), (.12, FLAMINGO), (.5, .55 * FLAMINGO), (1, rgb(.22, 0, .08)))
WATERS = (table((0, rgb(.05, .75, 1)), (.10, rgb(0, .48, 1)), (.45, rgb(0, .28, .80)), (1, rgb(0, .05, .42))), WATER,
          table((0, rgb(.45, 1, .92)), (.10, rgb(.06, 1, .70)), (.45, rgb(0, .70, .60)), (1, rgb(0, .22, .52))))
DARKWATER = table((0, rgb(0, .42, .95)), (.12, rgb(0, .20, .74)), (.5, rgb(0, .08, .42)), (1, rgb(0, .02, .18)))


class View:
    """The world through the glass. high: where the horizon is; lean: how much it is tipped (rise per pixel).
    u, d: along the horizon, and down from it. A point of the road is at u = place * d, and its distance is 32 / d."""

    def __init__(self, high=0.0, lean=0.0):
        self.high, self.lean = high, math.atan(lean)
        self.u, v = S.turn(self.lean, 0, high)
        self.d = -v

    def at(self, u, d):
        c, s = math.cos(self.lean), math.sin(self.lean)
        return u * c + d * s, self.high + u * s - d * c

    def below(self):
        return np.clip(self.d + .5, 0, 1)


def hydraulics(m, pitch=17.0, roll=.085, tip=1.0):
    """The horizon does what the light on the bonnet does. The first strip of the ceiling is the bonnet right behind this glass."""
    p = glide(*car.CAR, m)[0]
    return View(float(np.clip(-p[0] * pitch * tip, -19, 21)), float(np.clip(p[1], -1.5, 1.5)) * roll)


def road(c, v, m, colour, light=1.0, speed=2.0, shift=0.0, reach=99.0, width=5.6, middle=True):
    """Two edges and the dashes between them. speed: dashes that pass in a beat; reach: how far the headlights get (32 / pixels)."""
    d = np.maximum(v.d, .6)
    s = v.u / d - shift                                   # where it is across the road
    z = 32 / d
    lit = v.below() * np.clip(reach - z, 0, 1) * light * np.clip(d / 9, .45, 1)
    edges = np.clip((.30 - np.abs(np.abs(s) - width)) * d + .5, 0, 1)
    if middle:
        f = (z * .8 + m.beat * speed) % 1
        dash = np.clip((.25 - np.abs(f - .5)) * d * d / 25.6 + .5, 0, 1)
        edges = np.maximum(edges, np.clip((.42 - np.abs(s)) * d + .5, 0, 1) * dash)
    put(c, edges * lit, colour)
    if (x := loud_hat(m)) > .1:                           # the open hat: the reflectors of the whole road at once
        put(c, np.clip((.85 - np.abs(np.abs(s) - width)) * d + .5, 0, 1) * v.below() * np.clip(d / 9, .45, 1) * x, CHROME)


def asphalt(c, v, shift, light, colour):
    """All of the road between its edges."""
    d = np.maximum(v.d, .6)
    put(c, (v.d > 0) * np.clip((5.6 - np.abs(v.u / d - shift)) * d * .1, 0, 1) * light, colour)


def crossing(c, v, m, colour, light=1.0, far=.34, stay=.075):
    """The kick: a bar of light comes down the road, faster and faster, and is at the bumper on the beat. From there the ceiling has it."""
    i = int(np.searchsorted(KICKS, m.pos + 1e-4, "right"))
    if i < len(KICKS) and 0 < (to := KICKS[i] - m.pos) < far:
        x = 1 - to / far
        y = 3 + (32 + v.high - 3) * x ** 2.6
        put(c, np.clip(1.4 - np.abs(v.d - y) / (1 + 3.5 * x), 0, 1) * np.clip((7.5 * y - np.abs(v.u)) / 20, 0, 1), colour * light * (.2 + .6 * x))
    ago = m.pos - KICKS[i - 1] if i else 9
    if ago < .4:
        put(c, np.clip(1.25 - (Y + 32) / (7 + 9 * math.exp(-ago / .05)), 0, 1) * np.clip((1.15 - np.abs(X) / 256) * 3, 0, 1), colour * light * 1.1 * math.exp(-ago / stay))


@lru_cache(maxsize=1)
def _pillars():
    """The frame of a windscreen: leaning pillars with a round highlight, and the trim over and under the glass."""
    e = np.abs(X) - (229 - .34 * Y)
    trim = np.clip(np.abs(Y) - 28.5, 0, 1) * (.35 + .45 * np.cos(X / 256 * 2.6) ** 2) * (e < 0)
    return (trim + np.clip(e + .5, 0, 1) * np.clip(15.5 - e, 0, 1) * (.22 + .78 * np.exp(-((e - 6) / 4) ** 2)) + .7 * np.clip(2.6 - np.abs(e - 20.5), 0, 1)).astype(np.float32)


def pillars(c, m, light=1.0, colour=CHROME, decay=.10, cold=GOLD, track=SNARES):
    """The snare, and the claps."""
    s = hit(track, m, decay)
    if s > .03:
        put(c, _pillars(), (colour * s + .8 * cold * (1 - s)) * s * light)


def sung(looks, m):
    """The colours of the note that sounds: a table between three."""
    n = 2 * tune(m)
    a, b, x = (looks[0], looks[1], n) if n <= 1 else (looks[1], looks[2], n - 1)
    return a + (b - a) * np.float32(x)


ARCS = {"coral": [CHROMED[k] for k in ("low", "coral", "high")], "flamingo": [CHROMED[k] for k in ("flamingo low", "flamingo", "flamingo high")]}


def arcs(c, v, m, look="coral", light=1.0, wide=24.0, step=math.pi / 2, wet=.30, kick=.18, steep=1.7):
    """What the glass and the wet road do with the neon of the street: arcs, bent over us, and below the horizon once more,
    duller. Every wobble throws them on by a quarter, towards us; as long as the bass holds, they stand."""
    i, ago = since(WOBBLE, m)
    far = np.abs(v.d)
    q = np.sqrt((v.u / 4.2) ** 2 + (far + 30) ** 2) - 30
    f = (q / wide - thrown(m, step) / TAU + v.u * v.lean * .012) % 1
    metal = f ** steep * np.clip((1 - f) * wide * .6, 0, 1)
    metal = metal * np.clip(.35 + far / 26 + np.abs(v.u) / 500, 0, 1) * (1 - kick + kick * 1.9 * math.exp(-ago / .055))
    c += S.look_up(np.clip(metal, 0, 1) * np.where(v.d > 0, wet, 1.0), sung(ARCS[look], m)) * light


def headlight(c, x, y, size, light, colour=GOLD, hot=CHROME, glare=1.0, halo=.75):
    """Light that comes the other way and hits the glass: a lamp, its halo, and the streak it draws across."""
    p = patch(x, y, size * 3.2, size * 3.2)
    if p and light > .01:
        at, px, py = p
        r = np.sqrt(px * px + py * py) / size
        put(c, halo * light * np.clip(1 - r / 3.2, 0, 1) ** 2.2, colour, at)
        put(c, light * np.clip((.8 - r) * size * .5 + .5, 0, 1), hot, at)
    if glare:
        thick = 1.8 + size * .06
        put(c, (glare * light * .85) * np.exp(-((Y - y) / thick) ** 2) * np.exp(-np.abs(X - x) / (size * 6)), colour)
        put(c, *ghost(-x * .55, -y * .6, size * .9, .22 * light * glare, colour)) if size > 13 else None


def ghost(x, y, r, light, colour):
    """The lens has it too, on the other side."""
    p = patch(x, y, r + 3, r + 3)
    if not p:
        return S.field(), colour
    at, px, py = p
    d = np.sqrt(px * px + py * py) - r
    return light * (np.clip(.5 - d, 0, 1) * .4 + S.stroke(d, 3)), colour, at


def brass(c, m, light=1.0, size=15.0, y=5.0, colour=GOLD, track=HORNS):
    """A single chord in the groove: one headlight that comes the other way."""
    i, ago = since(track, m)
    if i >= 0 and ago < .3:
        x = (-190, -78, 78, 190)[(i * 3 + int(m.bar)) % 4]
        headlight(c, x, y, size * (1 + .25 * math.exp(-ago / .05)), light * float(np.clip(1 - (ago - .10) / .16, 0, 1)), colour)


def riff(c, m, y=4.0, size=12.0):
    """The horns in every second bar: a row of cars comes the other way, one pair of lights a note, the high ones further out and higher."""
    i, ago = since(RIFF, m)
    if ago < .24:
        x, light = (1 if i % 2 else -1) * (60 + 130 * HIGH[i]), float(np.clip(1 - (ago - .06) / .15, 0, 1))
        big = size * (.8 + .4 * HIGH[i]) * (1 + .3 * math.exp(-ago / .03))
        for side in (-1, 1):
            headlight(c, x + side * 1.9 * size, y + 12 * HIGH[i], big, light, glare=.5, halo=.55)


def gulls(c, m, y):
    """The same horns at sea: gulls, one a note."""
    k = int(np.searchsorted(RIFF, m.pos + 1e-4, "right"))
    for i in range(max(0, k - 2), k):
        ago = m.pos - RIFF[i]
        if ago < .34:
            x = (1 if i % 2 else -1) * (50 + 150 * HIGH[i]) + 60 * ago
            gull(c, x, min(24.0, max(6 + 14 * HIGH[i], float(y[int(x) + 256]) + 13)), 21, .9 - 1.2 * float(ease(ago, 0, .2)), float(np.clip(1.4 - ago / .24, 0, 1)))


def eyes(c, v, m, colour=GOLD, light=1.0, places=(4.2, 9.5), start=11.0, hot=CHROME):
    """Hats: a pair of cat's eyes lights up on the road and shoots past us. The loud ones are bigger and further in."""
    k = int(np.searchsorted(HATS, m.pos + 1e-4, "right"))
    for j in range(max(0, k - 3), k):
        ago = m.pos - HATS[j]
        if ago > .125:
            continue
        loud = LOUD[j]
        d = min(start + 4 * loud, .5 * (32 + v.high)) * math.exp(max(0.0, ago - .03) * 9)
        big = (5.6 if loud else 4.2) + d * .16 + 3 * math.exp(-ago / .02)
        heat = float(np.clip(1.25 - ago / .10, 0, 1))
        lens = (hot * heat + colour * (1 - heat)) * heat
        heat *= light * (1.0 if loud else .75)
        for side in (-1, 1):
            x, y = v.at(side * places[0 if loud else j % 2] * d, d)
            p = patch(x, y, big * 5, big * 2.4)
            if p:
                at, px, py = p
                r = np.sqrt((px / 2.1) ** 2 + py * py)
                put(c, light * (1.0 if loud else .75) * np.clip(big - r + .5, 0, 1), lens, at)
                put(c, heat * .5 * np.clip(1 - r / (big * 2.3), 0, 1) ** 1.5, colour, at)


# ── neon signs: each is one bent glass tube or two ────────────────────────────────────────
def _arc(x, y, rx, ry, a, b, n=14):
    t = np.radians(np.linspace(a, b, n))
    return np.stack([x + rx * np.cos(t), y + ry * np.sin(t)], 1)


def _star():
    a = np.pi / 2 + np.arange(11) * np.pi / 5
    r = np.where(np.arange(11) % 2, .42, 1.0)
    return np.stack([r * np.cos(a), r * np.sin(a)], 1)


SIGNS = {
    "palm": [np.array([(-.18, -1), (-.06, -.4), (.10, .12), (.12, .30)]), _arc(-.28, .10, .42, .36, 20, 170), _arc(.56, .06, .45, .40, 15, 165), _arc(-.22, .40, .38, .42, 0, 125), _arc(.45, .40, .36, .44, 60, 180)],
    "glass": [np.array([(-.85, .75), (.85, .75), (0, -.15), (-.85, .75)]), np.array([(0, -.15), (0, -.92)]), np.array([(-.45, -.92), (.45, -.92)]), np.array([(.12, .3), (.62, 1.05)])],
    "star": [_star()],
    "moon": [np.concatenate([_arc(0, 0, .95, .95, 55, 305, 24), _arc(.42, 0, .80, .80, 282, 78, 20)])],
    "arrow": [np.array([(-1, -.32), (.1, -.32), (.1, -.85), (1, 0), (.1, .85), (.1, .32), (-1, .32), (-1, -.32)])],
    "gem": [np.array([(-1, .25), (-.55, .8), (.55, .8), (1, .25), (0, -.95), (-1, .25)]), np.array([(-1, .25), (1, .25)]), np.array([(-.4, .25), (0, -.95), (.4, .25)])],
}
NAMES = tuple(SIGNS)
CELL = 240


@lru_cache(maxsize=16)
def _tube(name):
    """How far from the tube, for -1.5 .. 1.5, in units of the sign's half height."""
    g = (np.arange(CELL) + .5) / CELL * 3 - 1.5
    px, py = np.meshgrid(g, -g)
    out = np.full((CELL, CELL), 9.0)
    for line in SIGNS[name]:
        for a, b in zip(line[:-1], line[1:]):
            out = np.minimum(out, S.line(*a, *b, (px, py)))
    return out.astype(np.float32)


def sign(c, name, x, y, size, light, colour, flip=False):
    """A neon sign, size: half its height. The tube is nearly white, the air around it has the colour."""
    p = patch(x, y, size * 1.45, size * 1.45)
    if not p or light < .01:
        return
    at, px, py = p
    k = CELL / 3 / size
    i = np.clip((px[0] * (-k if flip else k) + CELL / 2).astype(int), 0, CELL - 1)
    j = np.clip((CELL / 2 - py[:, 0] * k).astype(int), 0, CELL - 1)
    d = _tube(name)[j][:, i] * size
    w = max(1.6, size * .085)
    put(c, light * np.clip(w - d + .5, 0, 1), colour * .65 + .35 * CHROME, at)
    put(c, light * .55 * np.clip(1 - d / (w * 4.5), 0, 1) ** 2, colour, at)


# ── the doll ──────────────────────────────────────────────────────────────────────────────
_profile = lambda *p: (np.array([a for a, _ in p], np.float32), np.array([b for _, b in p], np.float32))  # noqa: E731
SKIRT = _profile((-22, 19), (-16, 18), (-6, 15), (2, 11), (4, 9))
BODY = _profile((3, 8), (7, 6), (11, 6.5), (15, 9), (17, 7), (18.5, 2.6), (20, 2.4))


def doll(c, x, sway, light=1.0, skirt=TURQ, skin=GOLD, arms=1, big=1.0, bob=0.0):
    """Hula on the dashboard: sway -1 .. 1 is where her hips are. The shoulders stay, the skirt follows, the hands tell the story:
    both to one side, arms -1 or 1. She stands on a spring, so the head goes the other way a little."""
    p = patch(x, 0, 66 * big, 40)
    if not p or light < .01:
        return
    at, px, py = p
    px, py = px / big, (py / big) - bob
    y = py[:, 0]
    hips = 10 * sway * np.exp(-((y - 1) / 9.0) ** 2) + 6.5 * sway * np.clip((3 - y) / 25, 0, 1) - 2.2 * sway * np.clip((y - 12) / 16, 0, 1)
    q = px - hips[:, None]
    inside = lambda prof: np.clip((np.interp(y, *prof, left=-9, right=-9)[:, None] - np.abs(q)) * big + .5, 0, 1)  # noqa: E731
    s = inside(SKIRT)
    wide = np.interp(y, *SKIRT)[:, None]
    straw = .62 + .38 * np.clip(np.cos(q / wide * 11.5 + sway * 1.5 * (y[:, None] < -4)) * 2, -1, 1)
    put(c, s * straw * light, skirt, at)
    put(c, np.clip(1.5 - np.abs(y[:, None] - 3.2) / 1.6, 0, 1) * np.clip(12.5 - np.abs(q), 0, 1) * light, FOAM if skirt is TURQ else CHROME, at)
    b = inside(BODY)
    head_x = -2.2 * sway
    b = np.maximum(b, np.clip((5.6 - np.sqrt((px - head_x) ** 2 + (py - 24.5) ** 2)) * big + .5, 0, 1))
    side, wave = arms, 3.5 * sway
    for hand in (((7.5, 15), (17, 11), (30, 17 + wave)), ((-7.5, 15), (-13, 7), (4, 10.5), (21, 6 + wave))):
        for a, e in zip(hand[:-1], hand[1:]):
            b = np.maximum(b, np.clip((2.0 - S.line(a[0] * side, a[1], e[0] * side, e[1], (px, py))) * big + .5, 0, 1))
    put(c, b * (1 - .8 * s) * light, skin, at)
    lei = np.abs(np.sqrt(px ** 2 + ((py - 17.5) * 1.05) ** 2) - 6.2) - 1.7
    put(c, np.clip(.5 - lei, 0, 1) * (py < 18) * light, CORAL * 1.2, at)
    put(c, np.clip(3.4 - np.sqrt((px - head_x - 5.2 * side) ** 2 + (py - 27.5) ** 2), 0, 1) * light, CORAL * 1.3, at)
    put(c, np.clip((2.2 - np.abs(py + 24.5)) + .5, 0, 1) * np.clip(24 - np.abs(px), 0, 1) * light * .8, skirt, at)


# ── the lips ──────────────────────────────────────────────────────────────────────────────
def lips(c, open_, wide, light, colour, tooth=0.0, x=0.0):
    """Neon lips. open_ 0..1; wide: half their width in pixels."""
    u = np.clip((X[0] - x) / wide, -1, 1)
    arc = 1 - np.abs(u) ** 2.4
    bow = 1 - .34 * np.exp(-(u / .15) ** 2) + .10 * np.exp(-((np.abs(u) - .27) / .16) ** 2)
    gap = 14 * open_ * (1 - u * u) ** 1.1
    top, low = gap + (17 - 4 * open_) * (1 - np.abs(u) ** 1.5) * bow, -gap - (18 - 4 * open_) * arc
    corner = 5 * u * u                                    # it smiles
    curves = [k + corner - 2 for k in (top, gap, -gap, low)]
    top, gap, dip, low = (k[None] for k in curves)
    off = np.maximum(np.abs(X - x) - wide, 0)             # how far beside the mouth
    d = field_min([np.abs(Y - k) / np.sqrt(1 + np.minimum(np.gradient(k[0]) ** 2, 30)) - (2.5 if i in (0, 3) else 1.8) for i, k in enumerate((top, gap, dip, low))])
    d = np.maximum(d, off)
    flesh = np.clip(np.minimum(top - Y, Y - gap), 0, 1) + np.clip(np.minimum(dip - Y, Y - low), 0, 1)
    shine = .16 + .30 * np.clip(np.where(Y > gap, (Y - gap) / 13, (dip - Y) / 16), 0, 1)
    put(c, light * ((off == 0) * flesh * shine + .5 * np.clip(1 - np.maximum(d + off, 0) / 9, 0, 1) ** 2), colour)
    put(c, light * np.clip(.5 - d, 0, 1), colour * .6 + .4 * (CHROME if colour[0] > .5 else FOAM))
    if tooth > .02 and open_ > .3:                        # one of them is gold
        t = np.clip(.5 + np.minimum(9 - np.abs(X - x - wide * .17), np.minimum(gap - 2.5 - Y, Y - gap + 15 * open_)), 0, 1)
        put(c, t * tooth, GOLD)


def field_min(masks):
    out = masks[0]
    for k in masks[1:]:
        out = np.minimum(out, k)
    return out


# ── water ─────────────────────────────────────────────────────────────────────────────────
def surface(m, level, lean=0.0, high=7.0, long=230.0, drift=0.0, step=1.6):
    """The waterline, a height for each column: pointed crests and flat troughs, that every wobble throws on."""
    a = X[0] * TAU / long - thrown(m, step) - drift
    w = np.sin(a) + .28 * np.cos(2 * a + .6) + .30 * np.sin(a * 2.7 + 1.3 + drift)
    return level + lean * X[0] + high * w


def water(c, y, light=1.0, look=None, deep=52.0, foam=1.0, stripes=.35, drift=0.0, crest=FOAM):
    """Everything under the line y, light on top and dark below, with the shape of the wave repeated in it; then its foam."""
    look = WATER if look is None else look
    d = y[None] - Y
    under = np.clip(d + .5, 0, 1)
    rows = np.clip(np.sin((d ** 1.0 + 5 * np.sin(X / 37 + drift)) * TAU / 15 - 1) * 1.6, -1, 1) * .5 + .5 if stripes else 0
    put(c, under * light * (1 - stripes * rows * np.clip(d / 10, 0, 1)), S.look_up(d / deep, look))
    if foam:
        put(c, np.clip(3.0 - np.abs(d - 2.2), 0, 1) * foam, crest)


def glints(c, m, y, colour=FOAM, light=1.0):
    """Hats at sea: a four-pointed glint on the crest of the wave, another place each time."""
    k = int(np.searchsorted(HATS, m.pos + 1e-4, "right"))
    for j in range(max(0, k - 3), k):
        ago = m.pos - HATS[j]
        if ago < .15:
            loud = LOUD[j]
            for n in range(2 + loud):
                x = ((j * .618 + n * .37) % 1) * 460 - 230
                size = (17 if loud else 13) * (1 - .4 * ago / .15)
                p = patch(x, float(np.clip(y[int(x) + 256] + 4, -24, 25)), size * 2.2, size * 1.3)
                if p:
                    at, px, py = p
                    star = np.clip(1.25 - (np.sqrt(np.abs(px) / (size * 1.9)) + np.sqrt(np.abs(py) / (size * 1.1))), 0, 1) * 2.2
                    put(c, np.minimum(star, 1) * light * float(np.clip(1.3 - ago / .11, 0, 1)), colour, at)


def splash(c, m, y, track=KICKS, light=1.0, colour=FOAM, n=20):
    """What a slap throws at the glass: few drops, big ones."""
    i, ago = since(track, m)
    if .02 < ago < .5 and i >= 0:
        t, r = ago - .02, S.dice(900 + i, 4, 2 * n)
        x = np.repeat([-1, 1], n) * (105 + 90 * ((i * .618) % 1)) + (r[0] - .5) * 210
        base = y[np.clip(x + 256, 0, 511).astype(int)]
        rise = (150 + 190 * r[1]) * t - 560 * t * t
        c += S.tint(np.minimum(1, S.dots(x * (1 + .35 * t), base + rise, light * np.clip(1.3 - t / (.22 + .24 * r[3]), 0, 1), 2.2 + 3.0 * r[2])), colour)


def sun(c, m, ago, y=-9.0, size=35.0, light=1.0):
    """What the headlights have become: it stands half out of the sea, and its light comes to us over the waves."""
    size = size * (1 + .14 * math.exp(-ago / .06))
    r = np.sqrt(X * X + (Y - y) ** 2)
    up = np.clip(Y - y + .5, 0, 1)
    disc = np.clip(size - r + .5, 0, 1)
    put(c, up * disc * light, CHROME * .55 + GOLD * .5)
    put(c, up * (1 - disc) * light * (.60 * np.clip(1 - (r - size) / 26, 0, 1) ** 2 + .30 * np.clip(1 - (r - size) / 150, 0, 1) ** 2), GOLD)
    put(c, np.clip(1.8 - np.abs(Y - y), 0, 1) * np.clip(1.1 - np.abs(X) / 256, 0, 1) * light, GOLD)
    for k in range(3):                                    # its way over the water: broken bars, each its own swing
        yy = y - 6 - 6.8 * k
        wide = (42 + 40 * k) * (.75 + .25 * math.sin(m.beat * TAU + k * 2.1))
        put(c, np.clip(2.6 - np.abs(Y - yy), 0, 1) * np.clip((wide - np.abs(X + 9 * math.sin(m.beat * TAU * .5 + k * 1.7))) / 3, 0, 1) * light * (1 - .12 * k), GOLD)


def flash(c, light, colour):
    """All of the glass, for a blink: what is faint is cut off."""
    if light > .12:
        c += light * colour


# ── 0:00 on the curb ──────────────────────────────────────────────────────────────────────
def on_the_curb(q, m, c, r):
    """Black. Somewhere far down the road stands a car, and with every stab its headlights hit us, and it is nearer.
    You never see it move. The hats are the first cat's eyes: that is all that tells you there is a road."""
    v = View(5)
    eyes(c, v, m, EMBER * 1.2, .34, hot=CORAL * .8)
    i, ago = since(STABS, m)
    if i >= 0:
        k = min(1.0, i / 17) ** 1.5
        x, size, apart = (-150, -60, 60, 150)[int((m.beat + .1) % 4)] * (.55 + .3 * k), 3.6 + 15 * k, 9 + 62 * k
        light = switched_on(ago)
        for side in (-1, 1):
            headlight(c, x + side * apart, 5 - 4 * k, size, light)
    if int(m.bar) in (2, 4) and six(m) > 13.6:           # the yelp: something coral goes past the side window
        x = (six(m) - 13.6) / 2.4
        sign(c, "arrow", -40 + 300 * x, 0, 17 + 8 * x, (1 - x) ** .5, CORAL)


# ── 0:07 the plucked line ─────────────────────────────────────────────────────────────────
def neon_street(q, m, c, r):
    """We roll. Every pluck switches on a neon sign: a high note left, a low one right. It is ours for a moment, then the car has passed it."""
    v = View(-3)
    eyes(c, v, m, EMBER * 1.4, .5, hot=CORAL)
    n = int(np.searchsorted(PLUCKS, m.pos + 1e-4, "right"))
    for k in range(max(0, n - 3), n):
        ago = m.pos - PLUCKS[k]
        strike = 1.0 if ago > .11 or ago < .035 or .06 < ago < .085 else .5
        side = -1 if k % 2 == 0 else 1
        go = math.exp(ago * 1.7)
        sign(c, NAMES[(k * 5 + k // 4) % 6], side * (92 + 26 * (k % 4 > 1)) * go, 5 * go, 17 * go, strike * math.exp(-max(0, ago - .45) / .22), CORAL if side < 0 else FLAMINGO, side < 0)
    i, ago = since(STABS, m)
    b = int((m.beat + .1) % 4)
    size = 9.5 + 2.2 * q.bar
    for side in (-1, 1):                                  # and that car is still there
        headlight(c, (-34, -12, 12, 34)[b] + side * (22 + 7 * q.bar), 1, size, switched_on(ago), glare=.8)
    if 1.35 < q.bar < 2.3:                                # a truck comes the other way, and is gone over our heads
        x = float((q.bar - 1.5) / .75)
        go = math.exp(2.6 * min(x, .55))
        for side in (-1, 1):
            headlight(c, 26 * go + side * 11 * go, 1 + 2.5 * go, 4.6 * go, .8 * float(ease(x, -.2, .2) * (1 - ease(x, .5, .62))))


# ── 0:12 ignition ─────────────────────────────────────────────────────────────────────────
def cone(c, v, light, colour, far=1.0, apart=2.7):
    """Our own headlights: two pools of light on the asphalt. far: how far ahead they lie."""
    y = 21 / far ** .7
    s = np.abs(v.u) / np.maximum(v.d, .6)
    put(c, light * v.below() * np.exp(-((s - apart) / 1.7) ** 2) * np.exp(-((v.d - y) / (.62 * y)) ** 2), colour)


def ignition(q, m, c, r):
    """The starter coughs six times, with every cough the headlights try, and there is not enough road to see. On the kick
    (12.96 s) it catches: headlights, a road. Two pumps on the gas, and dark for one breath."""
    s = six(m)
    v = View(9)
    if s < 10:
        cough = hit(COUGHS, m, .07)
        v = View(9 + 3 * cough)
        cone(c, v, .06 + (.45 + .03 * s) * cough, GOLD, .7 + .02 * s)
        put(c, np.clip(2.4 - np.abs(Y + 27), 0, 1) * np.clip(s / 9 * 460 - 230 - X, 0, 1) * (np.abs((X / 23) % 1 - .5) < .33), .55 * CORAL)
    elif s < 15.2:
        ago = (s - 10) * SIX
        rev = max(math.exp(-(s - a) * SIX / .10) if s >= a else 0 for a in (10, 12, 14))
        v = View(9 + 5 * rev)
        cone(c, v, .40 + .5 * rev, GOLD, .8 + .9 * float(ease(ago / .3)))
        road(c, v, m, CHROME, .55 + .45 * rev, 0)
        crossing(c, v, m, GOLD, .8)
        flash(c, .85 * math.exp(-ago / .06), GOLD)


# ── 0:14 cruising ─────────────────────────────────────────────────────────────────────────
def two_step(m):
    """Where the car is on the road: (-.73 .. .73, number of the step, seconds ago)."""
    k, ago = since(STEP, m)
    return float(glide(STEP, PLACE, m, .09, .34, .022)[0, 0]), k, ago


def cruise(q, m, c, r):
    """Night, a road, and the car can't help it: two steps left, two steps right. The headlights reach as far as the bass is long.
    Once a bar a street lamp comes, goes over the glass, and is on the ceiling. The second time round there are signs."""
    x, k, ago = two_step(m)
    again = q.bar >= 4
    n, on = since(NOTES, m)
    beat = math.exp(-on / .065)                           # the bass: the car squats
    v = View(4 + 5 * hit(KICKS, m, .07) + 5 * beat, .055 * x)
    long = car.deep_bass(m)
    asphalt(c, v, 3.2 * x, .26 * beat, CORAL)
    cone(c, v, .05 + .75 * beat, CORAL, .7 + .09 * long)
    road(c, v, m, CORAL, .50 + .5 * beat, 1, 3.2 * x, 1.2 + long * .9)
    crossing(c, v, m, CORAL, .75)
    eyes(c, v, m, GOLD, .8, start=12)
    if again:
        f = (m.beat / 2) % 1
        for ahead in (0, 1):                              # one passes every half bar, on the free side
            z = 1.05 - f + ahead
            size = 7.5 / max(.18, z)
            side = -1 if int(m.beat / 2) % 2 == ahead else 1
            if z > .16:
                a, b = v.at(side * size * 5.2 - 20 * x, -size * .75)
                sign(c, NAMES[(int(m.beat / 2) + ahead) * 5 % 6], a, b, size, .85 * float(ease(2 - z, .1, .8)), CORAL if side < 0 else FLAMINGO, side < 0)
    lamp_z = (1.115 - m.phase(4)) % 1                     # over the edge of the glass when the ceiling's lamp starts
    d = 5 / max(.1, lamp_z)
    side = -np.sign(PLACE[(k // 2 * 2 + (2 if lamp_z < .5 and m.phase(4) > .5 else 0)) % 4, 0])
    if lamp_z < .8 and d < 60:
        a, b = v.at(side * d * 2.6, -d)
        headlight(c, a, b, 2 + d * .16, .75 * float(ease(.8 - lamp_z, 0, .3)), glare=.5)
    brass(c, m, .8, size=13)
    pillars(c, m, 1.0 if again else .8)


# ── 0:27 brass ────────────────────────────────────────────────────────────────────────────
SPOT = (-66, -176, 66, 176)                              # near left, far left, near right, far right


def brass_band(q, m, c, r, sea=False):
    """Black, and headlights that hit the glass, one chord each and gone with it: near left, far left, near right, far right. First a motorbike,
    then a car, then two cars, then a truck. The claps are the frame of the glass. While the melody climbs, a line does."""
    bar, s = int(q.bar) % 4, six(m)
    crossing(c, View(6), m, BLUE if sea else CORAL, .7 if sea else .9)
    pillars(c, m, .9, decay=.05, track=CLAPS)
    n, ago, x = chord(m)
    if x > 0:
        size, y0 = (17, 15, 14, 16)[bar], 11 if sea else 0
        lamps = (((0, 0, 1),), ((-31, 0, 1), (31, 0, 1)), ((-29, 0, 1), (29, 0, 1), (-84, 7, .6), (84, 7, .6)), ((-46, -9, 1), (46, -9, 1), *((x, 18, .3) for x in (-44, -22, 0, 22, 44))))[bar]
        for a, b, big in lamps:
            z = size * big * (1 + .25 * math.exp(-ago / .025))
            at = SPOT[n] * (.86 if bar > 1 else 1) + a
            headlight(c, at, y0 + (b if not sea else b * .5), z, x, halo=(.75, .6, .4, .45)[bar], glare=(1, .8, .5, .4)[bar] * (big == 1))
            if sea and big == 1:                          # it stands on water now
                for k in range(3):
                    swing = 8 * math.sin(m.beat * TAU + k * 1.9 + a)
                    put(c, .75 * x * np.clip(2.6 - np.abs(Y + 12 + 7 * k), 0, 1) * np.clip((size * (1.5 + .5 * k) - np.abs(X - at - swing)) / 4, 0, 1), GOLD * (1 - .22 * k))
    if bar % 2 == 1 and 1 < s < 13:                       # an octave in three beats
        up = float(ease(s, 1, 12.6))
        put(c, np.clip(2.6 - np.abs(Y + 27 - 54 * up), 0, 1) * np.clip((40 + 230 * up - np.abs(X)) / 30, 0, 1) * (.3 + .5 * up), BLUE if sea else CORAL)


def nassau_band(q, m, c, r):
    """The same headlights, but now they stand over water, and every one has a reflection that swims."""
    brass_band(q, m, c, r, True)


# ── 0:34 the first build ──────────────────────────────────────────────────────────────────
def jacks(q, m, c, r):
    """Every kick jacks the car up by one notch: the horizon falls, eight times, until there is no road left in the glass,
    only sky, and the sky has gone from ember to coral. The brass is still down there, and gets smaller."""
    n = min(7, int(q.beat))
    x = q.beat - n
    high = 26 - 7.4 * (n + float(spring(x * T.beat_s, .10, .40)))
    v = View(high, .012 * (-1) ** n * math.exp(-x / .4))
    up = -v.d
    sky = np.clip(up + .5, 0, 1) * np.clip(1.15 - up / 74, .2, 1)
    rows = np.clip(np.cos(up * TAU / 14.8) * 3 + .4, 0, 1)      # the sky keeps a line for every notch
    glow = (.16 + .40 * q.u) * (1 + .9 * math.exp(-x / .22))
    put(c, sky * (.25 + .75 * rows) * glow, EMBER * 1.4 * (1 - q.u) + CORAL * q.u)
    put(c, np.clip(3 - np.abs(v.d), 0, 1) * (.55 + .45 * math.exp(-x / .2)), rgb(1, .34, .07))
    n, ago, x = chord(m)
    if x > 0:                                             # the brass goes on between the kicks
        for side in (-1, 1):
            headlight(c, SPOT[n] + side * 26, max(-20.0, high - 15), 13 * (1 + .25 * math.exp(-ago / .025)), x, halo=.5)


def chevrons(m, way, wide=46.0, lean=15.0):
    return ((X * way + lean * (1 - np.abs(Y) / 16)) / wide) % 1


def pumps(q, m, c, r):
    """Sixteenths: the curve signs of a road that gets narrower and narrower, from both sides, one step a stroke, until all of it is one line."""
    n = q.beat * 4
    kick = float(ease((n % 1) / .5))
    x = np.abs(X)
    f = ((x + 17 * (1 - np.abs(Y) / 32)) / 52 + (int(n) + kick) * .5) % 1        # > > > | < < <
    wide = 256 * (1 - .93 * q.u ** 1.1) + 5
    shake = 7 * (1 if int(n) % 2 else -1) * (1 - kick) * (1 - .6 * q.u)
    on = np.clip((.52 - f) * 26, 0, 1) * np.clip(f * 26, 0, 1) * np.clip(wide - np.abs(X - shake) + .5, 0, 1)
    put(c, on * (.38 + .5 * q.u + .25 * (1 - kick)), CORAL + (rgb(1, .36, .08) - CORAL) * q.u ** 2)
    put(c, np.clip(2.8 - np.abs(np.abs(X - shake) - wide), 0, 1) * (.6 + .4 * q.u), GOLD)


# ── 0:41 the fake-out ─────────────────────────────────────────────────────────────────────
def dashboard(q, m, c, r):
    """41.03 s: everybody waits for the drop. It is dark, the ceiling too. The doll on the dashboard dances to the wobble, all alone,
    hips left, hips right, a sixteenth each; the first turquoise of the night. In the second bar she takes her two steps left and
    two steps right. In the third the indicator ticks for her."""
    k = m.pos - T.time(25)
    if k < .10:                                           # what is left of the road
        put(c, np.clip(3 - np.abs(X), 0, 1) * math.exp(-k / .06), GOLD)
    i, ago = since(WOBBLE, m)
    if i < 0:
        return
    b = q.beat - 4
    x, turn = 0.0, 1 if int(q.beat) % 2 else -1
    if b >= 0:                                            # the same steps the ceiling's dolls take
        n, f = int(b % 4), float(spring((b % 1) * T.beat_s, .08, .3))
        spots = (0, -.27, -.54, .27, .54)
        a = spots[n] if n else (0 if b < 4 else .54)
        x = a + (spots[n + 1] - a) * f
        turn = -1 if n < 2 else 1
    way = 1 if i % 2 else -1
    sway = way * (2 * S.snap(ago / .055, 2) - 1)
    on = float(ease(k, .05, .16))                         # with every note a lamp behind her, on the side her hips go to
    halo = np.clip(1 - np.sqrt(((X - x * 256 - 34 * way) / 92) ** 2 + ((Y + 2) / 40) ** 2), 0, 1) ** 1.2
    put(c, halo * .95 * math.exp(-ago / .045) * on, rgb(0, .30, .85) * (1 - tune(m)) + rgb(0, .55, .50) * tune(m))
    doll(c, x * 256, sway, (.5 + .65 * math.exp(-ago / .04)) * on, arms=turn, bob=1.6 * math.exp(-ago / .04))
    if b >= 4:
        tick = float(np.clip(1.4 - (b % 1) * 2.2, 0, 1))
        sign(c, "arrow", turn * 222, 0, 17, .9 * tick, GOLD, turn < 0)


# ── 0:46 the car says something ───────────────────────────────────────────────────────────
WIDTHS = (74, 128, 66, 140, 168)


def talks(q, m, c, r):
    """Five syllables, five shapes of one mouth, and black between them. It has a gold tooth."""
    w = car.says(m)
    if w:
        k, x, _ = w
        o = math.sin(math.pi * min(1, .15 + x * .95)) ** .7 * (.55, 1, .4, .9, .75)[k]
        lips(c, o, WIDTHS[k] * (1 + .06 * math.sin(math.pi * x)), .95 * (1 - .45 * x), CORAL, .9 * math.exp(-((x - .35) / .25) ** 2) * (k in (1, 4)))


# ── 0:48 drop 1: hydraulics ───────────────────────────────────────────────────────────────
def bounce(q, m, c, r):
    """The car dances. Kick: the nose goes down, the road fills the glass. Snare: it comes up, and there is only the neon of the
    street, bent over the glass, that every growl throws a step further."""
    v = hydraulics(m)
    arcs(c, v, m, "coral", .95)
    put(c, np.clip(2.6 - np.abs(v.d), 0, 1) * .75, rgb(1, .34, .07))
    road(c, v, m, rgb(1, .30, .06), .8, 2)
    crossing(c, v, m, GOLD, 1.0)
    eyes(c, v, m, light=.95)
    brass(c, m)
    riff(c, m)
    pillars(c, m, 1.0)
    ago = m.pos - T.time(29)
    if ago < .4:
        r.strobe = ago < .15                              # one flash; the lips before it have used up what is allowed without
        flash(c, math.exp(-ago / .07), rgb(1, .40, .14))


def brass_answer(q, m, c, r):
    """The horns hold a note: two huge headlights, first the left one, then the right, and nothing else moves."""
    s = six(m)
    v = hydraulics(m)
    for side, a in ((-1, 8), (1, 13)):
        ago = (s - a) * SIX
        if ago >= 0:
            x = 1.0 if side > 0 or s < 13 else max(.0, 1 - (s - 13) / .8)
            headlight(c, side * 128, 0, 25 * (1 + .15 * math.exp(-ago / .06)), x * (.72 + .28 * math.exp(-ago / .15)), glare=1.2)
    eyes(c, v, m, light=.7)
    pillars(c, m, .9)


def lean(q, m, c, r):
    """The same growls, and now the car only rolls: hard left, harder left, hard right, harder right. The horizon goes from corner to corner."""
    v = hydraulics(m, 40, .115)
    arcs(c, v, m, "coral", .95, 28)
    put(c, np.clip(3 - np.abs(v.d), 0, 1) * .85, rgb(1, .34, .07))
    road(c, v, m, rgb(1, .30, .06), .8, 2)
    crossing(c, v, m, GOLD, 1.0)
    eyes(c, v, m, light=.95)
    brass(c, m, y=3)
    riff(c, m)
    pillars(c, m, 1.0)


def dive(q, m, c, r, look="coral", line=GOLD):
    """Two kicks, then a siren falls: the nose goes up and up, the road drops out of the glass, and what is left is one line that falls."""
    s = six(m)
    if s < 8.2:
        v = hydraulics(m, 15)
        arcs(c, v, m, look, .8, kick=0)
        road(c, v, m, CORAL if look == "coral" else FLAMINGO, .8, 2)
        crossing(c, v, m, GOLD, .9)
        eyes(c, v, m, light=.9)
    else:
        x = (s - 8.2) / 7.8
        y = 26 - 56 * x ** 1.3
        v = View(y, .10 * math.sin(s * 1.3) * (1 - x))
        put(c, np.clip(3.4 - np.abs(v.d), 0, 1) * np.clip((1.05 - .6 * x) * 256 - np.abs(X), 0, 1), line)
        put(c, (1 - x) * .5 * np.clip(v.d + .5, 0, 1) * np.clip(1 - v.d / 34, 0, 1) ** 2, line)
        eyes(c, View(y), m, light=.6 * (1 - x))
    pillars(c, m, 1.0)


def three_wheels(q, m, c, r):
    """61.60 s. One held hit, and the car stands on three wheels: the glass is cut from corner to corner, and nothing moves but the creak in the springs."""
    way = 1 if m.bar < 39 else -1
    ago = q.beat * T.beat_s
    tilt = float(spring(ago, .10, .30))
    v = View(0, way * (.05 + .095 * tilt) + .004 * math.sin(ago * 60) * math.exp(-ago / .3))
    f = np.clip(v.d / 60, 0, 1)
    steps = .72 + .28 * (np.floor(v.d / 13) % 2)
    put(c, v.below() * (1 - .55 * f) * steps * (.78 + .22 * math.exp(-ago / .15)), FLAMINGO)
    put(c, np.clip(4.5 - np.abs(v.d), 0, 1), CHROME)
    s = six(m)
    if s > 3.9:                                           # the light of a passing car runs up the edge
        x = (s - 4) / 3.2
        a, b = v.at(way * (-250 + 500 * float(ease(x))), -2)
        headlight(c, a, b, 13, 1 - .5 * x)
    flash(c, .8 * math.exp(-ago / .06), rgb(1, .25, .20))


def interrupts(q, m, c, r):
    """The car has something to say about that: two vowels, all of the glass, and nothing else."""
    k, x = vowels(m)
    if x < 1:
        lips(c, math.sin(math.pi * x) ** .7, 190 if k else 110, .95, FLAMINGO, .9 * k * math.exp(-((x - .5) / .25) ** 2))


def slow_roll(q, m, c, r):
    """The wobble gets lazy: long pulls, then a run, then long ones. The arcs are twice as wide and flamingo now."""
    v = hydraulics(m, 15, .10)
    arcs(c, v, m, "flamingo", .95, 40, steep=1.4, kick=.18)
    put(c, np.clip(2.8 - np.abs(v.d), 0, 1) * .8, rgb(1, .35, .35))
    road(c, v, m, rgb(1, .10, .22), .8, 1)
    crossing(c, v, m, rgb(1, .40, .30), 1.0)
    eyes(c, v, m, light=.95)
    brass(c, m, .9)
    riff(c, m)
    pillars(c, m, 1.0)


def horns_hit(q, m, c, r, sea=False):
    """Everybody stops for the horns, and the bottom is cut out from under them: every light of a truck, wall to wall."""
    s = six(m)
    if s < 11:
        ago = max(0, (s - 8.4) * SIX)
        if s >= 8.2:                                      # the note before: two swells, left and right
            y = -40 + (58 + 14 * math.exp(-ago / .05)) * np.exp(-((np.abs(X[0]) - 128) / 58) ** 2)
            water(c, y, .9, WATER if sea else POOL, 60, 1, .35, 0, FOAM if sea else rgb(1, .45, .45))
    elif s < 13.6:
        ago = (s - 11) * SIX
        if sea:
            sun(c, m, ago)
        else:
            for x in (-192, -64, 64, 192):
                headlight(c, x, 0, 24 * (1 + .2 * math.exp(-ago / .05)), .8 + .2 * math.exp(-ago / .1), glare=.6)
    else:
        x = (s - 13.6) / 2.4                              # the sub comes back in from below
        y = 72 * x - 36 + 7 * np.sin(X[0] / 41 + 5 * x)
        water(c, y, .9, WATER if sea else POOL, 60, 1, .35, 0, FOAM if sea else rgb(1, .45, .45))
    if not sea and s >= 13:
        eyes(c, View(4), m, light=.5)
    pillars(c, m, 1.0, SPRAY if sea else CHROME, cold=TURQ if sea else GOLD)


# ── 1:15 the harbour ──────────────────────────────────────────────────────────────────────
def tail_lights(c, x, y, size, light, colour):
    for side in (-1, 1):
        d = S.box(x + side * size * 1.9, y, size * 1.7, size * .62, size * .25)
        put(c, light * (S.fill(d) + .4 * S.glow(d, size * .5) * (d > 0)), colour)


def harbour(q, m, c, r):
    """The groove comes back in gold, and it has found a partner: in front of us drives a car that does the two-step too, the other
    way round. In the last two bars the neon sign comes: where this road goes."""
    x, k, ago = two_step(m)
    n, on = since(NOTES, m)
    beat = math.exp(-on / .065)
    v = View(3 + 5 * hit(KICKS, m, .07) + 5 * beat, .055 * x)
    long = car.deep_bass(m)
    road(c, v, m, rgb(1, .45, .05), .55 + .45 * beat, 1, 3.2 * x, 1.2 + long * .9)
    asphalt(c, v, 3.2 * x, .24 * beat, GOLD)
    cone(c, v, .05 + .70 * beat, GOLD, .7 + .09 * long)
    crossing(c, v, m, GOLD, .8)
    eyes(c, v, m, light=.8, start=12)
    if q.bar < 2:
        a, b = v.at(-x * 118, 3)
        gone = float(ease(q.bar, 1.5, 2))
        tail_lights(c, a, b + 5 * math.exp(-ago / .08), 17 * (1 - .75 * gone), (.7 + .3 * math.exp(-ago / .15)) * (1 - gone), CORAL)
    else:
        neon_sign(c, m, q.bar - 2, x, beat)
    brass(c, m, .8, size=12)
    pillars(c, m, 1.0)


def _waves(x0, x1, y, n):
    x = np.linspace(x0, x1, 9 * n)
    return np.stack([x, y + .045 * np.sin((x - x0) / (x1 - x0) * TAU * n)], 1)


ISLAND = [                                                # twelve tubes, in the order in which they catch; the sign is 3 wide and 1.24 high
    (_arc(-.55, -.22, .62, .20, 172, 8), GOLD),
    (np.array([(-.66, -.03), (-.60, .10), (-.50, .20), (-.40, .27)]), GOLD),
    (np.array([(-.40, .27), (-.58, .38), (-.80, .34), (-.96, .14)]), CORAL),
    (np.array([(-.40, .27), (-.48, .44), (-.66, .53), (-.86, .50)]), FLAMINGO),
    (np.array([(-.40, .27), (-.36, .43), (-.24, .52), (-.06, .54)]), CORAL),
    (np.array([(-.40, .27), (-.22, .38), (-.02, .37), (.14, .24)]), FLAMINGO),
    (np.array([(-.40, .27), (-.26, .26), (-.14, .17), (-.08, .02)]), CORAL),
    (_waves(-1.34, -.06, -.33, 3), TURQ), (_waves(.06, 1.34, -.33, 3), TURQ), (_waves(-1.12, .02, -.50, 3), TURQ), (_waves(.14, 1.12, -.50, 2), TURQ),
    (np.concatenate([_arc(.76, -.20, .44, .52, 0, 180, 20), [(1.20, -.20)]]), GOLD),
]
FINE = 100                                                # samples for one unit of the sign


@lru_cache(maxsize=1)
def _island():
    """How far from each tube, in units of the sign: (12, 124, 300)."""
    px, py = np.meshgrid((np.arange(3 * FINE) + .5) / FINE - 1.5, .62 - (np.arange(int(1.24 * FINE)) + .5) / FINE)
    out = []
    for tube, _ in ISLAND:
        d = np.full(px.shape, 9.0)
        for a, b in zip(tube[:-1], tube[1:]):
            d = np.minimum(d, S.line(*a, *b, (px, py)))
        out.append(d.astype(np.float32))
    return np.stack(out)


def neon_sign(c, m, bar, x, beat):
    """Where this road goes, in neon, on two chains over the road: it comes to us for two bars. Its twelve tubes catch one after the other, a
    sixteenth each, the island, the palm, the sea and last the sun; it swings with every step of the car, and on the one of bar 49 it is over the glass and gone."""
    high = 12.9 * math.exp(.88 * min(bar, 1.74)) * math.exp(5.0 * max(0.0, bar - 1.74))
    wide = high * 2.5
    k, ago = since(STEP, m)
    side = -1 if k % 4 < 2 else 1
    swing = side * .075 * math.sin(ago * TAU / .86) * math.exp(-ago / .7)
    top = max(34.0, high)                                 # where the chains are fixed, over the glass
    drop = top - (4 + 2.5 * math.exp(-ago / .1) * math.sin(ago * 14)) - .73 * max(0.0, high - 53)
    if high > 56:                                         # and up it goes
        drop = top - 4 - (high - 56) * .97
    if top - drop - high / 2 > 33:
        return
    xy = S.turn(swing, -30 * x * min(1.0, high / 40), top)
    d = S.box(0, -drop, wide, high, high * .16, xy=xy)
    edge = max(1.6, high * .042)
    lit = float(ease(bar, 0, .12))
    c *= 1 - .94 * S.fill(d)[..., None] * lit
    for e in (-1, 1):
        put(c, np.clip(1.6 - S.line(e * wide * .36, 2, e * wide * .36, -drop + high / 2, xy=xy), 0, 1) * .5 * lit, GOLD)
    put(c, lit * (S.stroke(d + edge, edge) * (.55 + .25 * beat) + .22 * np.clip(1 - np.abs(d + edge) / (high * .22), 0, 1) ** 2), GOLD)
    unit = high / 1.24                                    # pixels for one unit of the picture
    rows, cols = np.nonzero(d < 0)
    if not len(rows):
        return
    at = slice(rows.min(), rows.max() + 1), slice(cols.min(), cols.max() + 1)
    i = np.clip((xy[0][at] / unit + 1.5) * FINE, 0, 3 * FINE - 1).astype(np.int32)
    j = np.clip((.62 - (xy[1][at] + drop) / unit) * FINE, 0, int(1.24 * FINE) - 1).astype(np.int32)
    where, within = j * (3 * FINE) + i, S.fill(d[at])
    s = bar * 16 - 3                                      # the first tube catches on the and of one
    thick = max(1.1, high * .032)
    for n, (_, colour) in enumerate(ISLAND):
        on = (s - n) * SIX
        glow = .10 if on < 0 else (1.0 if on > .13 or on < .03 or .06 < on < .09 else .25) * (.80 + .20 * beat + .5 * math.exp(-on / .06))
        e = _island()[n].ravel().take(where) * unit
        put(c, within * np.clip(thick - e + .5, 0, 1) * lit * min(1.2, glow), colour * .6 + CHROME * .4 if on >= 0 else colour, at)
        put(c, within * .55 * glow * lit * np.clip(1 - e / (thick * 5), 0, 1) ** 2, colour, at)


# ── 1:22 the road goes out over the sea ───────────────────────────────────────────────────
def off_the_pier(q, m, c, r):
    """On the one of bar 49 the gold is gone. The road is a pier now, and left and right of it is night sea, that leans slowly, as a
    boat does. The last gold is a lantern at its end."""
    p = float(glide(STEP, PLACE, m, .30, 1.2, .05)[0, 0])
    v = View(6 + 3 * math.sin(m.beat * TAU / 8) + 3 * hit(KICKS, m, .12), .07 * p)
    d = np.maximum(v.d, .6)
    s = v.u / d
    swell = np.sin(v.u / 41 + 38 / d * 2.2 - m.beat * TAU / 4) + .5 * np.sin(v.u / 23 - m.beat * TAU / 8 + d * .22)
    n, on = since(NOTES, m)
    put(c, v.below() * np.clip(np.abs(s) - 3.2, 0, 1) * np.clip(swell * 1.4 - .1, 0, 1) * (.55 + .45 * math.exp(-on / .2)) * np.clip((d - 5) / 9, 0, 1), BLUE * .75)
    f = (32 / d * .9 + m.beat * 1) % 1                    # planks
    put(c, v.below() * np.clip((3.1 - np.abs(s)) * d, 0, 1) * np.clip((.24 - np.abs(f - .5)) * d * d / 28 + .5, 0, 1) * np.clip((d - 4) / 10, 0, 1) * .42, rgb(.05, .32, .75))
    put(c, np.clip(1.9 - np.abs(v.d), 0, 1) * .5, rgb(0, .32, .85))
    a, b = v.at(0, -8)
    headlight(c, a, b, 7.5 + 2.5 * q.u, .65 + .35 * hit(SNARES, m, .3), glare=.7)
    put(c, v.below() * np.clip((.55 - np.abs(s)) * d, 0, 1) * np.clip((d - 3) / 8, 0, 1) * (.45 + .25 * np.sin(d * .9 - m.beat * TAU)), GOLD)
    crossing(c, v, m, rgb(0, .42, .95), .7)
    eyes(c, v, m, BLUE, .75, (5.2, 10), 12, rgb(.12, .55, 1))
    brass(c, m, .6, size=10, y=14)
    pillars(c, m, .9, rgb(.25, .62, 1), cold=BLUE)


# ── 1:29 under water ──────────────────────────────────────────────────────────────────────
def under_water(q, m, c, r):
    """The music goes dull because we are under the surface, and the car drives on. Its headlights reach three metres; the kicks, in
    pairs, are pressure; every knock is a bubble, that bursts at the top of the glass just then, and is a lamp on the ceiling."""
    up = .6 + .4 * q.u
    v = View(9 + 2 * math.sin(m.beat * TAU / 16), .03 * math.sin(m.beat * TAU / 12))
    d = np.maximum(v.d, .6)
    s = v.u / d
    n, on = since(NOTES, m)
    t = m.beat
    murk = .72 + .28 * np.sin(v.u / 47 + t * .5) * np.sin(d / 9 - t * .7)
    put(c, v.below() * np.clip(1.2 - np.abs(np.abs(s) - 3.0) / 3.4, 0, 1) ** 1.5 * np.clip(d / 26, 0, 1) * murk * up * (.26 + .80 * math.exp(-on / .08)), rgb(0, .42, .72))
    n, on = since(STROKES, m)                             # a hard stroke up there: light falls down to us through the surface
    if on < .5:
        mid = ((n * .382) % 1 - .5) * 330
        slant = X - mid - (Y - 32) * 1.3
        shaft = np.clip(1.2 - np.abs(slant) / 95, 0, 1) * np.clip(np.cos(slant * TAU / 47 + n) * 1.6 + .5, 0, 1)
        put(c, shaft * np.clip(.35 + (Y + 32) / 76, 0, 1) * math.exp(-on / .11) * (.7 + .3 * q.u), rgb(0, .62, .85))
    f = (32 / d * .8 + t * .5) % 1
    put(c, v.below() * np.clip((.6 - np.abs(s)) * d * .3, 0, 1) * np.clip(1.4 - np.abs(f - .5) * 5, 0, 1) * np.clip(d / 14, 0, 1) * .5 * up, rgb(0, .50, .80))
    k = int(np.searchsorted(KICKS, m.pos + 1e-4, "right"))
    dist = np.sqrt((X / 3.6) ** 2 + (Y - v.high) ** 2)
    for at in KICKS[max(0, k - 2):k]:
        ago = m.pos - at
        if ago < 1:
            put(c, .95 * math.exp(-ago / .32) * bump(dist - 6 - 95 * ago, 7 + 9 * ago), rgb(0, .32, .85))
    for i in range(*np.searchsorted(DRIPS, (m.pos - .14, m.pos + .70))):
        to = DRIPS[i] - m.pos
        x = drip_at(i) * 240 + 7 * math.sin(max(0, to) * 7 + i)
        y, size = 25 - 78 * max(0, to), 7 + (i * .37 % 1) * 5
        burst = max(0, -to) / .14
        p = patch(x, y, 60, 60)
        if p:
            at, px, py = p
            e = np.sqrt(px * px + py * py) - size * (1 + 3.2 * burst)
            put(c, (1 - burst) * (.40 + .60 * (to < 0)) * (S.stroke(e, 3 + 3 * (to < 0)) + (.15 + .3 * (to < 0)) * S.fill(e)), TURQ + (FOAM - TURQ) * (to < 0), at)


def surfacing(q, m, c, r):
    """Air comes back into the music: we rise. The surface comes down the glass, from the top to the bottom, faster and lighter."""
    if q.u > .97:
        return
    u = float(q.u ** 1.4)
    y = 37 - 66 * u + (4 + 4 * u) * np.sin(X[0] / 38 + m.beat * 2.2) + 3 * np.sin(X[0] / 17 - m.beat * 3.1)
    water(c, y, .55 + .3 * u, DARKWATER, 56, .8, .5, m.beat, rgb(.05, .70, .95))


# ── 1:46 the tide goes out ────────────────────────────────────────────────────────────────
def tide_out(q, m, c, r):
    """The glass is full to the brim with night blue, and every kick pulls the water down by a notch, eight times. What stands
    in the air above it are the headlights of the brass."""
    n, x = min(7, int(q.beat)), q.beat % 1
    left = 8 - n - float(ease(x / .45))
    y = -33 + 8.1 * left + 5 * math.exp(-x / .25) * np.sin(X[0] / 33 * (1 if n % 2 else -1) + x * 9) + 2 * np.sin(X[0] / 50 + m.beat)
    warm = q.u
    k, ago, light = chord(m)
    if light > 0:
        for side in (-1, 1):
            headlight(c, SPOT[k] + side * 28, max(float(y.mean()) + 9, 6), 13 * (1 + .25 * math.exp(-ago / .025)), light, halo=.5)
        c *= 1 - np.clip(y[None] - Y + .5, 0, 1)[..., None]     # the water stands before them
    water(c, y, (.62 + .25 * q.u) * (1 + .3 * math.exp(-x / .15)), DARKWATER, 50, .6 + .4 * math.exp(-x / .2), .45, m.beat, rgb(.05, .62 + .2 * warm, 1))


def tower(q, m, c, r):
    """Where the sea went: a wall of it comes up the road. Sixteenths; it trembles, it climbs, it has the whole glass."""
    n = q.beat * 4
    way = 1 if int(n) % 2 else -1
    kick = float(ease((n % 1) / .6))
    high = -24 + 60 * q.u ** 1.25
    y = high + (5 + 5 * q.u) * np.sin(X[0] / 21 + way * 1.3 * kick) * (1 - .5 * q.u) - (1 - q.u) * 16 * (np.abs(X[0]) / 256) ** 2
    d = y[None] - Y
    cells = .5 + .5 * np.sin(X * 15 / 256 * 1.6 + way * 1.2 * kick + .02 * d)
    put(c, np.clip(d + .5, 0, 1) * (.30 + .45 * q.u) * (.25 + .75 * cells ** 2), S.look_up(d / 90, WATER))
    put(c, np.clip(3.2 - np.abs(d - 2.5), 0, 1), FOAM)


def talks_again(q, m, c, r):
    """The car says it again, in turquoise. From the back of the room somebody answers."""
    k = q.beat * T.beat_s
    if k < .4:
        flash(c, .8 * math.exp(-k / .06), TURQ)
    w = car.says(m)
    if w and six(m) > .9:
        n, x, _ = w
        o = math.sin(math.pi * min(1, .15 + x * .95)) ** .7 * (.6, 1, .5, 1, .8)[n]
        here = 1.0 if n % 2 == 0 or n == 4 else .45
        lips(c, o, WIDTHS[n] * (1 + .06 * math.sin(math.pi * x)), here * (1 - .4 * x), TURQ, .9 * math.exp(-((x - .35) / .25) ** 2) * (n == 4))


def lights_out(q, m, c, r):
    """113.03 s. One kick: the last of the road, in gold, and in front of us it stops. Then nothing. Nothing at all."""
    k = q.beat * T.beat_s
    if k < .24:
        v = View(9)
        d = np.maximum(v.d, .6)
        edges = np.clip((.55 - np.abs(np.abs(v.u / d) - 5.6)) * d + .5, 0, 1) + np.clip((5.6 - np.abs(v.u / d)) * d, 0, 1) * np.clip(3 - np.abs(d - 12), 0, 1)
        put(c, edges * np.clip(d - 11, 0, 1) * math.exp(-k / .07) * (1 - k / .24), GOLD * 1.2)


# ── 1:54 drop 2: Nassau ───────────────────────────────────────────────────────────────────
def the_wave(q, m, c, r):
    """113.89 s. Through the same glass: the sea. A flat turquoise horizon from one side to the other, and it doesn't move. Three notes,
    each lower, and with each the horizon leans a little; under it lies the light on the water, in long still lines."""
    ago = m.pos - T.time(67.5)
    p = glide(*car.CAR, m, .35, 9.0)[0]
    v = View(1 - 50 * float(p[0] + .10), .06 * float(p[1]))
    d = np.maximum(v.d, .3)
    z = 30 / d
    f = np.sin(z * 5.5 + .35 * np.sin(v.u / 60 + z * 3)) * np.clip(d / 5, 0, 1)
    fine = .80 + .20 * np.clip(f * 1.6, -1, 1)
    put(c, v.below() * fine * .92, S.look_up(d / 62, WATER))
    put(c, np.clip(1 - np.maximum(-v.d, 0) / 30, 0, 1) ** 3 * (v.d <= 0) * .22, rgb(0, .5, .62))
    put(c, np.clip(3 - np.abs(v.d), 0, 1), FOAM)
    white = math.exp(-ago / .10)
    if white > .01:
        c *= 1 - white
        flash(c, white, rgb(.55, 1, .9))


def gull(c, x, y, size, flap, light):
    """Two wings. Gold, as all that sings here."""
    p = patch(x, y, size * 1.2, size * 1.1)
    if p:
        at, px, py = p
        a = np.minimum(np.abs(px) / size, 1)
        wing = size * (.80 * flap * np.sin(a * 2.0) - .42 * a * a * (1.2 - flap)) - .1 * size
        put(c, light * np.clip(3.4 * (1 - a ** 3) - np.abs(py - wing) * .72 + .3, 0, 1) * (np.abs(px) < size), GOLD * .85 + .15 * CHROME, at)


def hopping(q, m, c, r):
    """A kick on every beat, eight of them, and the car hops on the water, each time higher. The gulls have heard it: one more every bar half."""
    p = glide(*car.CAR, m)[0]
    v = float(np.clip(-p[0] * (13 + 9 * q.u), -20, 20))
    y = surface(m, v - 4, float(np.clip(p[1], -1, 1)) * .075, 4.5, 190, m.beat * .8)
    water(c, y, .9, foam=1, drift=m.beat * .5)
    splash(c, m, y, light=.6 + .4 * q.u)
    n = int(q.beat * 4)                                   # what chirps on the sixteenths: a light that runs along the crest
    a = ((n * .618) % 1) * 440 - 220
    put(c, np.clip(1 - np.abs(Y - y[None] - 3) / 8, 0, 1) * np.clip(1 - np.abs(X - a) / 70, 0, 1) * math.exp(-(q.beat * 4 - n) * SIX / .05) * (n > 2), FOAM)
    n = int(q.beat * 2)
    if n >= 2:
        f = q.beat * 2 - n
        for j in range(1 + n // 4):
            x = ((n * .382 + j * .31) % 1) * 420 - 210
            gull(c, x + 16 * f, min(25.0, max(17 - 9 * (j % 2), float(y[int(x) + 256]) + 13)), 19 + 4 * (j % 3), .9 - 1.1 * float(ease(f, 0, .5)), float(np.clip(1.5 - f, 0, 1)))
    glints(c, m, y)


def gasps(q, m, c, r):
    """Three times the bottom falls out: a breath in, the whole sea, and it shrinks to a line and is gone. The third one doesn't come
    back; what screams on is foam that jumps from place to place, six times a beat, and higher every time. One kick, one line of gold, and black."""
    s = q.bar * 16
    n = min(2, int(s // 8))
    x = s - 8 * n
    gone = float(np.clip(x / 5.0, 0, 1))
    if x < 5:
        wide = 1 - gone ** 1.6
        w = np.clip(wide * 262 - np.abs(X), 0, 1) if n != 1 else np.clip(wide * 34 - np.abs(Y), 0, 1)
        water(c, np.full(W, 44, np.float32) + 9 * np.sin(X[0] / 52 + n * 2 + s * .35), 1.0, WATER, 110, 0, .55, n * 2 + s * .4)
        c *= w[..., None] if w.shape == (H, W) else S.full(w)[..., None]
        put(c, S.full(w) * .75 * math.exp(-x / .8), FOAM)
        e = np.abs(np.abs(X) - wide * 258) if n != 1 else np.abs(np.abs(Y) - wide * 31)
        put(c, np.clip(3.4 - e, 0, 1) * .9, FOAM)
    elif n == 2 and s < 28:
        k = max(0.0, s - 21.3) * 1.5                      # six strokes a beat
        f, k = k % 1, int(k)
        x0 = ((k * .39) % 1 * 1.7 - .85) * 240
        y0 = -22 + 4.9 * k
        for x1, light, colour in ((x0, 1.0, FOAM), (-x0, .6, TURQ)):
            size = 15 + 2 * k
            put(c, light * (1 - .5 * f) * np.minimum(1, 2.4 * np.clip(1.25 - np.sqrt(np.abs(X - x1) / (size * 2.6)) - np.sqrt(np.abs(Y - y0) / size), 0, 1)), colour)
    elif n == 2 and s < 31.2:
        k = (s - 28) / 3.2
        put(c, np.clip(4 - np.abs(Y + 30 - 66 * k), 0, 1) * (1 - .4 * k), GOLD)


def slapping(c, m, pitch, lean, high, long, level=0.0, light=.95):
    """The waterline on the glass. The hydraulics tip it, and every growl throws the wave on it a step further.
    A second sea stands behind it, darker, and moves the other way."""
    p = glide(*car.CAR, m)[0]
    i, ago = since(WOBBLE, m)
    v = float(np.clip(-p[0] * pitch, -21, 22)) + level
    tip = float(np.clip(p[1], -1.4, 1.4)) * lean
    throw = high * (1 + .7 * math.exp(-ago / .10))
    back = surface(m, v * .4 + 5, tip * .5, high * .7, long * .62, 2.0, -1.1)
    water(c, back, .30, DARKWATER, 60, .30, 0, 0, rgb(0, .45, .85))
    y = surface(m, v - 5 + 7 * tune(m), tip, throw, long)      # the higher the note, the higher the sea, and the greener
    c *= 1 - np.clip(y[None] - Y + .5, 0, 1)[..., None]
    water(c, y, light * (.82 + .22 * math.exp(-ago / .05)), sung(WATERS, m), foam=1)
    gulls(c, m, y)
    put(c, np.clip(1 - np.abs(Y - y[None] - 1) / 7, 0, 1) * loud_hat(m), FOAM)
    return y


def big_sea(q, m, c, r):
    """123.32 s, the main drop. We are in it up to the windscreen: the waterline slaps up the glass on every kick and falls on every
    snare, and the growls throw it from side to side. While the bass holds, the wave holds."""
    y = slapping(c, m, 23, .055, 7.5, 250)
    splash(c, m, y)
    glints(c, m, y)
    pillars(c, m, 1.0, SPRAY, cold=TURQ)
    ago = m.pos - T.time(73)
    if ago < .43:
        r.strobe = True
        if (ago * 9.33) % 1 < .5:
            c[:] = np.maximum(c, rgb(.75, 1, .92) * (1 - ago))
        else:
            c *= .25


def horns_at_sea(q, m, c, r):
    """The horns stop the sea, and what used to be headlights is the sun: it stands in the water, half a bar, gold from side to side.
    Then the car has the last word."""
    s = six(m)
    if s < 12:
        sun(c, m, (s - 8) * SIX)
        glints(c, m, np.full(W, -10, np.float32), GOLD)
    else:
        k, x = vowels(m)
        if x < 1:
            lips(c, math.sin(math.pi * x) ** .6 * (.8 if k else 1), 100 if k else 170, .95, TURQ, .9 * (k == 0) * math.exp(-((x - .5) / .25) ** 2))
    pillars(c, m, 1.0, SPRAY, cold=TURQ)


def horns_and_hole(q, m, c, r):
    horns_hit(q, m, c, r, True)


def swell(q, m, c, r):
    """The sea comes from the side now: the waterline goes from corner to corner, left, left, right, right."""
    y = slapping(c, m, 26, .115, 10, 330)
    splash(c, m, y, light=.8)
    glints(c, m, y)
    brass(c, m, y=16, size=12)
    pillars(c, m, 1.0, SPRAY, cold=TURQ)


def slide(q, m, c, r):
    """The bass slides down a floor, and the water slides down the glass, in tongues."""
    x = float(q.u)
    tongues = 16 * np.sin(X[0] / 29) * np.sin(X[0] / 67 + 1) + 6 * np.sin(X[0] / 11)
    y = 40 - 88 * x ** 1.2 + tongues * min(1, 2.4 * x)
    water(c, y, .95, foam=1)
    splash(c, m, np.full(W, -20, np.float32), light=.8)
    glints(c, m, np.minimum(y, 10))
    pillars(c, m, 1.0, SPRAY, cold=TURQ)


def dancers(q, m, c, r):
    """The doll is back, and she isn't alone: two steps left, two steps right, and he goes the other way round. All around them it is dark.
    The breath before the last four bars."""
    x, k, ago = two_step(m)
    i, on = since(WOBBLE, m)
    sway = (1 if i % 2 else -1) * (2 * S.snap(on / .055, 2) - 1)
    hop = 4 * math.exp(-since(KICKS, m)[1] / .07)
    glow = .85 + .25 * math.exp(-ago / .15)
    turn = -1 if k % 4 < 2 else 1
    doll(c, -x * 190, -sway, glow * .85, BLUE * 1.1, GOLD * .8 + CORAL * .15, -turn, .94, hop * .5)
    doll(c, x * 190, sway, glow, arms=turn, bob=hop)
    y = surface(m, -27.5, 0, 2.6, 120)
    water(c, y, .55, foam=.6, stripes=0)
    glints(c, m, y + 3, light=.9)
    pillars(c, m, 1.0, SPRAY, cold=TURQ)


# ── 2:24 the last time around ─────────────────────────────────────────────────────────────
APART = 80                                               # pixels from one dancer to the next
OUTLINE = _profile((-25, 25), (-15, 21), (-4, 14.5), (2, 10.5), (4, 8.5), (7, 6.2), (11, 6.8), (15, 9.8), (17, 7), (18.5, 3), (21, 2.8))


REACH, TALL = 46, 40                                     # how much room one of them has: to each side, up and down, in her own pixels


@lru_cache(maxsize=32)
def dancer(sway):
    """The doll again, as one outline, her hands to the right: (how far from it; how light the straw of her skirt is), two samples a pixel.
    sway: where her hips are, -12 .. 12. She is drawn once for each and then only copied."""
    sway = sway / 12
    px, py = ((np.arange(4 * REACH) + .5) / 2 - REACH)[None], (TALL - (np.arange(4 * TALL) + .5) / 2)[:, None]
    y = py[:, 0]
    hips = 11 * sway * np.exp(-((y - 1) / 9.0) ** 2) + 9 * sway * np.clip((3 - y) / 25, 0, 1) - 2.2 * sway * np.clip((y - 12) / 16, 0, 1)
    wide = np.interp(y, *OUTLINE)
    q = px - hips[:, None]
    steep = np.sqrt(1 + np.clip(np.gradient(wide) * 2, -2, 2) ** 2)[:, None]
    beside = np.abs(q) - wide[:, None]
    d = np.maximum(np.where(beside < 3, beside / steep, beside - 3 + 3 / steep), np.maximum(-25 - py, py - 21))
    straw = .72 + .28 * np.where(py < 2, np.clip(np.cos(q / wide[:, None] * 13) * 2, -1, 1), 1)
    head = -2.2 * sway
    d = np.minimum(d, np.sqrt((px - head) ** 2 + (py - 25.5) ** 2) - 6.2)
    d = np.minimum(d, np.sqrt((px - head - 5.6) ** 2 + (py - 28.5) ** 2) - 3.4)
    wave = 4 * sway
    for hand in (((7.5, 15), (18, 11), (33, 17 + wave)), ((-7.5, 15), (-13, 7), (4, 10.5), (24, 5 + wave))):
        for a, e in zip(hand[:-1], hand[1:]):
            d = np.minimum(d, S.line(*a, *e, (px, py)) - 2.7)
    return d.astype(np.float32), straw.astype(np.float32)


def chorus(m):
    """The whole line, wider than the glass: (distance, straw, which dancer). All do the two-step of the car, two steps left, two steps right; the kick
    makes them squat, one after the other, and with every cut of the growl every second one hops, then the others. In bar 87 the line parts in the
    middle, and in the run the hops go from the middle to both ends."""
    p = glide(*car.CAR, m)[0]
    k, kick = since(KICKS, m)
    i, cut = since(WOBBLE, m)
    lean = float(np.clip(p[1], -1.2, 1.2))
    sway = (1 if i % 2 else -1) * (2 * S.snap(cut / .06, 2) - 1)
    up = 6.5 * math.sin(math.pi * min(1.0, cut / .15))
    parted = float(ease(m.bar, 86.97, 87.03) - ease(m.bar, 87.97, 88.03))
    run = 87.5 < m.bar < 88
    d, straw, who = S.field(99.0), S.field(1.0), np.full((H, W), -1, np.int8)
    for n in range(8):
        far = int(abs(n - 3.5))
        way = lean * (1 - 2 * parted) if n > 3 else lean
        t = kick - .02 * (n if k % 2 else 7 - n)
        squat = .16 * math.exp(-t / .07) if t > 0 else 0.0
        hop = up * (far == i % 4 if run else (n + i) % 2)
        big = 1.04 * (1 - squat)
        x, y = (n - 3.5) * APART + 30 * way, -4.5 + hop - 26 * squat
        a = patch(x, 0, REACH - 2, 40)
        if a:
            at, px, py = a
            side = -1 if way < 0 else 1                   # hands to the side they go to: to the left she is her own mirror image
            i_ = np.clip((side * px[0] / (1 + squat * .3) + REACH) * 2, 0, 4 * REACH - 1).astype(np.int32)
            j_ = np.clip((TALL - (py[:, 0] - y) / big) * 2, 0, 4 * TALL - 1).astype(np.int32)
            e, w = (f[j_][:, i_] for f in dancer(round(12 * sway * side)))
            e = e * big
            near = e < d[at]
            who[at] = np.where(near, n - 1, who[at])
            straw[at] = np.where(near, w, straw[at])
            d[at] = np.minimum(d[at], e)
    return d, straw, who


def nassau(q, m, c, r):
    """The doll was alone, then there were two: now it is a whole line, wall to wall and as high as the glass, and the sea is in them. The growls slap the
    waterline up and down inside them. Every snare is land, and turns it all inside out: the glass blazes coral and they are black against it, until the
    coral runs out at the bottom and the water rises in them again. When the horns play their six notes, each turns one dancer to gold."""
    p = glide(*car.CAR, m)[0]
    s, snare = since(SNARES, m)
    i, ago = since(WOBBLE, m)
    d, straw, who = chorus(m)
    inside, tube = S.fill(d), S.stroke(d - .5, 2.8)
    land = float(ease(snare, .13, .32)) if q.bar > .4 and snare < .5 else 1.0      # 0: coral, 1: the sea is back
    if land < 1:
        r.strobe = snare < .30
        y = np.full(W, 38 - 74 * land, np.float32) + 5 * land * np.sin(X[0] / 27 + 9 * land)
        coral = np.clip(y[None] - Y + .5, 0, 1) * (1 - inside)
        put(c, coral * (.80 + .20 * math.exp(-snare / .04)) * (1 - .35 * np.clip((y[None] - Y) / 80, 0, 1)), rgb(1, .15, .05))
        put(c, np.clip(3 - np.abs(Y - y[None]), 0, 1) * (1 - inside) * (land > 0), CHROME)
    y = surface(m, float(np.clip(-p[0] * 11, -11, 11)) - 4, float(np.clip(p[1], -1.2, 1.2)) * .045, 7 * (1 + .6 * math.exp(-ago / .1)), 210)
    y = y * land - 42 * (1 - land)
    sea = S.dark()
    water(sea, y, 1.0, sung(WATERS, m), foam=1.0)
    c += sea * (inside * straw)[..., None]
    put(c, tube * .95, FOAM * land + CHROME * (1 - land))
    put(c, S.glow(d, 3.5) * (d > 0) * land * (.18 + .3 * math.exp(-ago / .08)), TURQ)
    glints(c, m, np.full(W, -30, np.float32), light=.9)
    i, on = since(RIFF, m)
    if on < .16:
        gold = (inside * math.exp(-max(0, on - .05) / .05) * (who == i % 6))[..., None]
        c[:] = c * (1 - gold) + gold * straw[..., None] * (GOLD + (CHROME - GOLD) * .5 * math.exp(-on / .03))
    pillars(c, m, 1.0, SPRAY, cold=TURQ)
    first = m.pos - T.time(85)
    if first < .4:
        flash(c, .9 * math.exp(-first / .06), rgb(.5, 1, .9))


def last_dive(q, m, c, r):
    """The siren falls for the last time. The dancers take their last two steps while the water runs out of them, then the wipers come, once, and the glass is clean."""
    s = six(m)
    x = float(np.clip((s - 8) / 7.2, 0, 1))
    y = np.full(W, 6 - 44 * x, np.float32) + 3 * np.sin(X[0] / 30 + s)
    d, straw, _ = chorus(m)
    sea = S.dark()
    water(sea, y, 1.0, foam=1)
    c += sea * (S.fill(d) * straw)[..., None]
    put(c, S.stroke(d - .5, 3.0) * .9 * float(1 - ease(x, .55, .85)), FOAM)
    a = math.radians(174 - 88 * float(ease(x)))           # two wipers with their hinges in the middle, from the outside in: the line goes from both ends
    px, py = 12 - np.abs(X), Y + 58
    c *= (py * math.cos(a) < px * math.sin(a))[..., None]
    blade = np.clip(3.4 - np.abs(px * math.sin(a) - py * math.cos(a)), 0, 1) * (px * math.cos(a) + py * math.sin(a) > 30)
    put(c, blade * (x < 1), CHROME)
    if s > 15.2:
        c *= 0


def parked(q, m, c, r):
    """150.74 s. One last soft landing. The engine is off. The indicator still ticks, left, left, right, right, and the doll
    needs a moment longer than everybody else to stop dancing."""
    k = q.beat * T.beat_s
    put(c, np.clip(3 - np.abs(Y + 26), 0, 1) * np.clip(260 * min(1, k / .25) - np.abs(X), 0, 1) * .8 * math.exp(-k / .30), TURQ)
    out = float(1 - ease(k, 2.5, 3.3))
    if k > .3:
        sway = math.exp(-(k - .3) / .9) * math.sin((k - .3) * TAU / .857)
        doll(c, 0, sway, .85 * float(ease(k, .3, .5)) * out)
        if 1 <= q.beat < 5:
            side = -1 if q.beat < 3 else 1
            sign(c, "arrow", side * 222, 0, 15, .6 * float(np.clip(1.4 - (q.beat % 1) * 2.2, 0, 1)), GOLD, side < 0)


# ── into the show ─────────────────────────────────────────────────────────────────────────
def windscreen(scene, picture):
    """The scene of the room, and what is seen through the glass in it."""
    @wraps(scene)
    def both(q, m, r):
        if r.want != ("screen",):
            scene(q, m, r)
        if "screen" in r.want:
            c = np.zeros((H, W, 3), np.float32)
            picture(q, m, c, r)
            r.screen = S.add(c)
    return both


def through_the_glass(scenes):
    """The table of the show, by bar, with this screen in it: every scene there has one of the same name here."""
    for name in SIGNS:                                    # what takes long the first time is done before the song begins
        _tube(name)
    _island()
    for k in range(-12, 13):
        dancer(k)
    return [(b, windscreen(f, globals()[f.__name__])) for b, f in scenes]
