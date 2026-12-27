"""Chase & Status feat. ArrDee, "Liquor & Cigarettes": four in the morning, and two things on the table, seen from so close that they fill the room.

THE SMOKE  Verses. One cold beam, and in it smoke that hangs, turns and folds; every hit tears it. The one warm thing is the ember, and it glows up with
           every breath of the rap. It is lit in the first bar, burns its way across the screen all night, and goes out in the last one.
THE GLASS  Drops. Heavy cut glass, full to the brim: light falls through it and burns on the ceiling, as lines that gather, cross and come apart. The bass
           is the liquor, the whole ceiling leans with it. The snare is ice: it cracks.
They are kept apart until the last drop. There the glass is thrown, and what was smoke hangs in the air as liquor: the same folds, but they are gold.

WHO IS WHO
    kick      a blow under the glass: one bright ridge that runs from the booth to the back wall; in the verses the same blow goes through the smoke
    snare     ice: a crack through all eight strips, white and cold, never at the same place; the corners of the triangle
    bass      how much light there is in the liquor, how it leans (every new note tips it to the other side) and how deep its colour is: low is dark
    rap       the ember: the tip of the triangle, on the screen a coal; two spots beside the screen
    hats      glints on the edges of the cuts
    stabs     THE CALL, three in a row on 5, 7 and 9 of every second bar: everything goes black and three pieces of cut glass light up, one, two, three:
              booth, middle, back; left side, right side, front of the triangle; three rosettes on the screen. See STAGE for how it grows
    singing   a tone that slides up where the bass stops (bars 73, 105, 113, 121, 129, 135): a wet finger on the rim of a glass

THE SCORE, read off the pictures (bar:sixteenth; a bar is 1.371 s)
    1-8       one held chord, voice; a low scoop from 1:8, a hiss at 1:13; 7:4 a long breath of noise; a gap before 9
    9-28      kick on 0 and 10, rap; claps from 22 on; the chord gets thick from 27
    29-32     toms: every eighth in 29 and 30, every sixteenth in 31 and 32; at 32:13 they stop
    33        ONE hit, then it dies away for a second; the chord comes back in pieces at 33:12, 34:0, 4, 8, 10; two bare syllables at 34:13 and 15
    35-40     DROP. low E in the odd bars, F and then C in the even ones; 40 goes A, D, C, B flat.  41 a hit, a tail; six blows at 41:12, 14, 42:0, 4, 8, 10; a hole
    43-48     the drop goes on; 48 slides down from E
    49-58     the rap over full drums and bass (G, G#, A, A, G, G#, E flat, E flat ...); 59 the bass is filtered away, 61 kicks on 0 and 8, 63 on every beat, 64 toms
    65-66     like 33 and 34            67-72 DROP.   73-80 the same with the rap, and in the odd bars the bass is gone from 5 to 10
    81-88     voice and chord, no drums at all        89-100 kicks again        101-104 toms, louder and louder
    105-106   one hit, the finger on the rim, a hole at 105:7; pieces, one snare at 106:12
    107-132   LAST DROP. 113, 121, 129: the bass stops at 5, the rim sings, a hole at 7, a hit at 8, a kick at 10
    133-135   drums and stabs, no bass; toms in 135      136 one hit, half a bar of voice, the end
"""
from __future__ import annotations

from math import cos, exp, pi, sin

import numpy as np

from .. import screen as S
from ..room import LEDS, MID, STRIPS, TRI_RING, TRI_SIDE, TRI_TIP, TRI_X, U
from .tune import Tune

ABOUT = "Four in the morning, a glass and an ember, from very close: cold smoke and one glowing point in the verses, burning amber cut glass in the drops, and at the end the smoke itself turns to liquor."
SCREEN = True

T = Tune("liquor_cigarettes")
SIX = T.bar_s / 16
TAU = 2 * pi

# ── colours ───────────────────────────────────────────────────────────────────────────────
rgb = lambda *c: np.array(c, np.float32)  # noqa: E731
SWALLOW = rgb(.10, .86, 3.6)                             # how much of red, green and blue a finger of liquor takes away
AMBER, GOLD, CHAMPAGNE = rgb(1, .36, .02), rgb(1, .60, .10), rgb(1, .84, .50)
SMOKE, ICE = rgb(.20, .38, .84), rgb(.66, .86, 1)
EMBER, CINDER = rgb(1, .13, .01), rgb(1, .24, .02)


def table(*stops):
    """(place, colour) ... from 0 to 1 as 512 colours."""
    x = np.linspace(0, 1, 512)
    return np.stack([np.interp(x, [s[0] for s in stops], [s[1][k] for s in stops]) for k in range(3)], 1).astype(np.float32)


# what falls through the full glass, through the empty one, and smoke: dark to blazing
LIQUOR = table((0, rgb(0, 0, 0)), (.10, rgb(.10, .016, 0)), (.24, rgb(.38, .085, 0)), (.44, AMBER * .82), (.64, rgb(1, .50, .05)), (.82, rgb(1, .70, .20)), (1, rgb(1, .88, .58)))
EMPTY = table((0, rgb(0, 0, 0)), (.14, rgb(.006, .016, .05)), (.36, rgb(.03, .10, .32)), (.64, rgb(.12, .34, .84)), (.86, rgb(.44, .72, 1)), (1, rgb(.86, .95, 1)))
HAZE = table((0, rgb(0, 0, 0)), (.2, rgb(.012, .026, .07)), (.55, rgb(.06, .14, .38)), (.85, rgb(.20, .38, .78)), (1, rgb(.42, .64, .98)))

# ── places: left and right are the crowd's, who face the booth ────────────────────────────
ROW = np.arange(STRIPS, dtype=np.float32)[:, None]       # 0 over the booth .. 7 at the back wall
AX = U[0].astype(np.float32)[None]                       # -1 .. 1, one light is .01
TIP = TRI_TIP.astype(np.float32)                         # 0 at the booth .. 1 at the tip over the crowd
FRONT = TRI_SIDE == 0                                    # the side of the triangle over the screen
TRI_U = np.clip((TRI_X + .1) / 1.22, -1, 1).astype(np.float32)
SIDES = (~FRONT).astype(np.float32)


# ── numbers ───────────────────────────────────────────────────────────────────────────────
def ease(x, a=0.0, b=1.0):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def bump(d, w):
    return np.exp(-(d / w) ** 2)


def along(points, x):
    """A curve through [(x, y), ...]."""
    p = np.asarray(points, float)
    return float(np.interp(x, p[:, 0], p[:, 1]))


def when(bar, six=0.0):
    return T.time(bar) + six * SIX


def six(m):
    """Sixteenths into this bar."""
    return (m.bar % 1) * 16


# ── the score ─────────────────────────────────────────────────────────────────────────────
def score(text):
    """Seconds of all hits, from lines "bar[,bar or bar-bar] sixteen letters"; and how strong: X 1, x .55."""
    hits = []
    for line in text.split("\n"):
        if line.strip():
            bars, notes = line.split()
            for part in bars.split(","):
                a, _, b = part.partition("-")
                for bar in range(int(a), int(b or a) + 1):
                    hits += [(when(bar, i), 1.0 if c == "X" else .55) for i, c in enumerate(notes) if c != "."]
    hits.sort()
    return np.array([h[0] for h in hits]), np.array([h[1] for h in hits])


KICK = score("""
    9-23,25-32,35-40,43-60,67-80,89-95,97-103,107-135     X.........X.....
    24,96                                                 X.X.......X.....
    33,64,65,81,104,105,136                               X...............
    41                                                    X...........X.X.
    42                                                    X...X...X.X.....
    61,62                                                 X.......X.......
    63                                                    X...X...X...X...
""")
SNARE = score("""
    19-21                                                 ....x.......x...
    22-28,30,35-40,43-62,67-79,102,107-135                ....X.......X...
    29                                                    ....X...X...X...
    64,99,103,106                                         ............X...
    80,100,104                                            ....X...........
    101                                                   ....X...X.......
""")
TOM = score("""
    29,30                                                 ..x.x.x.x...x.x.
    31                                                    .xxxxxxxxx.xxxxx
    32                                                    xxxxxxxxxx.xX...
    63                                                    .xxx.xxx.xxx.xxx
    64                                                    .xxxxxxxxxxxX...
    101-103                                               .xxxxxxxxx.xxxxx
    104                                                   ......xxxxxxxXXX
    135                                                   ....xxxxxx.xxxxx
""")
CHOP = score("""
    33,65                                                 ............X...
    34,66                                                 X...X...X.X.....
    105                                                   ............X...
    106                                                   X...X...X.......
""")
BLOWS = [when(41, 12), when(41, 14), when(42, 0), when(42, 4), when(42, 8), when(42, 10)]      # the stop in the first drop
FILLED = [1, 2, 3, 5, 6, 8]                              # and how many strips are full after each
HAT = T.lanes["hat"]

# the call. The bars it sounds in, and how far it has grown
STAGE = {35: 0, 37: 0, 39: 0, 43: 1, 45: 1, 47: 1, 67: 2, 69: 2, 71: 2, 107: 3, 109: 3, 111: 3, 115: 4, 117: 4, 119: 4, 123: 5, 125: 5, 127: 5, 131: 1, 133: 0}
STAB = [5, 7, 9]                                         # sixteenths; each swells in from a tenth of a second before
SHUT = 10                                                # the kick that ends it
SING = {73: 7.6, 105: 7.3, 113: 7.3, 121: 7.3, 129: 7.3, 135: 7.3}       # the finger on the rim: from the 5th sixteenth of these bars to there
HOLES = [(when(b, a), when(b, c)) for b, a, c in ((8, 15.2, 16), (34, 11.7, 12.9), (34, 14.0, 14.8), (42, 12.05, 13), (42, 15, 16), (66, 11.9, 12.9), (66, 14, 14.8), (105, 7.2, 8), (113, 7.2, 8), (121, 7.2, 8))]

# the bass by hand: bar -> [(from, to, MIDI)]. The odd bars of a drop hold one low E, the even ones F and then C; every fourth or eighth has a turn
_odd, _even = [(0, 16, 28)], [(0, 8, 29), (8, 16, 24)]
_turn, _fall = [(0, 8, 33), (8, 10, 38), (10, 12, 36), (12, 16, 34)], [(0, 8, 40), (8, 10, 39), (10, 12, 36), (12, 16, 34)]
_gone = [(0, 5, 28), (10, 16, 28)]
BASS = {b: (_odd if b % 2 else _even) for b in (*range(35, 40), *range(43, 48), *range(67, 80), *range(107, 133))}
BASS |= {b: _turn for b in (40, 72, 112, 128)} | {b: _fall for b in (48, 80, 120)} | {b: _gone for b in (73, 75, 77, 79, 113, 121, 129)}
BASS |= {49 + i: [(0, 16, n)] for i, n in enumerate((35, 36, 33, 33, 35, 36, 31, 31, 35, 36, 33))} | {133: [(0, 2, 28)]}
SLIDES = (40, 48, 72, 80, 112, 120, 128)
NOTES = [(when(b, a), when(b, c), n) for b in sorted(BASS) for a, c, n in BASS[b]]
NOTE_T = np.array([n[0] for n in NOTES])


def since(track, pos):
    """(number, seconds ago) of the last of these times; (-1, 99) before the first."""
    i = int(np.searchsorted(track, pos + 1e-4, "right")) - 1
    return (i, pos - track[i]) if i >= 0 else (-1, 99.0)


def hit(track, m, tau=.12):
    i, ago = since(track[0], m.pos)
    return float(track[1][i]) * exp(-ago / tau) if i >= 0 else 0.0


def hush(m):
    """0 in a hole of the sound, else 1."""
    return min((1.0 - float(ease(m.pos - a, -.025, .015) * ease(b - m.pos, -.012, .004)) for a, b in HOLES), default=1.0)


class Pour:
    """The liquor now: how full of light it is (0..1), how deep its colour (0 light gold .. 1 dark), and which way it leans (-1..1, and it rocks)."""

    def __init__(self, m):
        i, ago = since(NOTE_T, m.pos)
        self.n, self.ago = i, ago
        self.on, self.deep, self.lean = 0.0, .5, 0.0
        if i < 0:
            return
        a, b, note = NOTES[i]
        tied = i > 0 and a - NOTES[i - 1][1] < .02           # one note slides into the next: the light doesn't let go in between
        held = i + 1 < len(NOTES) and NOTES[i + 1][0] - b < .02
        self.on = (1.0 if tied else float(ease(ago, -.004, .03))) * (1.0 if held else float(ease(b - m.pos, -.03, .03))) if ago < b - a + .05 else 0.0
        if self.on:
            self.on *= 1 - .20 * exp(-since(KICK[0], m.pos)[1] / .09)
        low = lambda n: float(np.clip((36 - n) / 12, 0, 1))  # noqa: E731
        was = NOTES[i - 1][2] if i else note
        k = 1 - exp(-10 * ago) * cos(10 * ago)
        self.deep = low(was) + (low(note) - low(was)) * min(1, k)
        side = 1 if i % 2 else -1
        self.lean = side * (2 * k - 1) * (.75 + .25 * exp(-ago))
        x = six(m)
        if int(m.bar) in SLIDES and x > 8:                   # the bass runs down, and the liquor runs with it, from the back wall over everybody to the booth
            self.lean = 1.15 - 2.3 * float(ease(x, 7.5, 15.5))


def breath(m):
    """The rap, as the ember has it: 0..1."""
    v = m.level("voice")
    return 0.0 if v < .06 else min(1.0, v ** 1.6 * (.36 + .72 * m.hit("vocal", .10)))


def sings(m):
    """The finger on the rim: (0..1 through it, how loud), or None."""
    b = int(m.bar)
    x = six(m)
    if b in SING and 4.4 <= x < SING[b]:
        u = (x - 4.4) / (SING[b] - 4.4)
        return u, float(ease(u, 0, .15) * ease(1 - u, 0, .06))
    return None


def call(m):
    """The three stabs: (stage, how many have come, seconds since the latest), or None."""
    b, x = int(m.bar), six(m)
    if b not in STAGE or not STAB[0] - .55 <= x < SHUT:
        return None
    n = sum(x >= s - .55 for s in STAB)
    return STAGE[b], n, (x - STAB[n - 1] + .55) * SIX


# ── light that has gone through something: photons, counted where they land ───────────────
_P = 2400
_X0 = ((np.arange(_P, dtype=np.float32) + S.dice(41, STRIPS, _P)) / _P * 3.2 - 1.6).astype(np.float32)
_AT = (np.arange(STRIPS)[:, None] * (LEDS + 40)).astype(np.int32)


def turns(x):
    return np.sin(x * np.float32(TAU))


def land(x):
    """How much light each LED of the ceiling gets when photons land at x, (8, n): 1 is as much as without a glass."""
    k = np.clip((x + 1) * (LEDS / 2) + 20, 0, LEDS + 39).astype(np.int32) + _AT
    n = np.bincount(k.ravel(), minlength=STRIPS * (LEDS + 40)).reshape(STRIPS, LEDS + 40).astype(np.float32)
    n = (n[:, 17:-23] + 2 * n[:, 18:-22] + 3 * n[:, 19:-21] + 4 * n[:, 20:-20] + 3 * n[:, 21:-19] + 2 * n[:, 22:-18] + n[:, 23:-17]) / 16
    return n * (3.2 / 2 * LEDS / _P)


def glass(t, lean=0.0, gather=.5, wide=.30, slant=.17, slide=0.0, rough=1.0):
    """Light through cut glass: every cut gathers its light into a bar (gather 0..1: from none to a burning line), the liquor behind the cuts bends the bars, and they run
    slantwise from strip to strip. lean tips it all."""
    s = slide + slant * ROW + .16 * lean * (ROW - 3.5)
    x = _X0 / wide + s
    i = np.floor(x)
    f = x - i - .5
    size = .75 + .5 * np.take(S.dice(77, 64), (i.astype(np.int32) * 7) & 63)                  # cut by hand: no two are alike
    x = (i + .5 + f * (1 - gather * size) - s) * wide
    return land(x + rough * (.070 * turns(.62 * _X0 + .11 * ROW + .10 * t + .22 * lean) + .034 * turns(1.7 * _X0 - .23 * ROW - .17 * t)) + .10 * lean * turns(.25 * _X0 + .06 * ROW))


def smoke(t, wild=1.0, tears=()):
    """Smoke in the beam, seen from below: a sheet that folds; where it lies double it is bright. tears: [(across, seconds ago, strength)], the blows that went through it."""
    x = _X0 + wild * (.26 * turns(.42 * _X0 + .083 * ROW + .055 * t) + .13 * turns(1.1 * _X0 - .13 * ROW - .083 * t + .3 * turns(.05 * t + .09 * ROW)) + .05 * turns(2.9 * _X0 + .31 * ROW + .13 * t))
    for at, ago, much in tears:
        late = ago - ROW * .022                          # the blow runs from the booth to the back
        push = much * np.where(late > 0, (1 - np.exp(-late / .035)) * np.exp(-late / .30), 0)
        d = x - at
        x = x + push * .42 * np.sign(d) * np.exp(-np.abs(d) / .55)
    return land(x)


def paint(v, colours):
    return colours.take((np.clip(v, 0, 1) * 511).astype(np.int32), 0)


def liquor(dens, light, deep=.5):
    """Density to light: dark amber where little falls, gold and champagne where it burns."""
    v = (1 - np.exp(-dens * (.62 - .18 * deep))) * (1.0 - .12 * deep)
    return paint(v * min(1, .35 + light), LIQUOR) * light


# ── who does what on the ceiling ──────────────────────────────────────────────────────────
def ridge(c, m, light=1.0, colour=CHAMPAGNE, speed=30.0, tau=.16, track=KICK):
    """The kick: one bright ridge from the booth to the back wall in a quarter of a second."""
    i, ago = since(track[0], m.pos)
    if 0 <= i and ago < .34:
        d = ROW - speed * ago + .3
        k = np.where(d > 0, np.exp(-d * 2.2), np.exp(d / 1.5)) * exp(-ago / tau) * (1 - ease(ago, .22, .34)) * light * track[1][i]
        k = np.maximum(k, .9 * light * track[1][i] * exp(-ago / .045) * np.exp(-ROW / 2.2))          # it is there at once, over the booth, and then it runs
        k = k * (.35 + .65 * np.clip(1.25 - np.abs(AX) * .8 + .35 * np.sin(AX * 21 + i + ROW), 0, 1))
        c += paint(k, LIQUOR) if colour is CHAMPAGNE else k[..., None] * colour          # gold cools down through amber


def crack(c, m, light=1.0, colour=ICE, track=SNARE, tau=.13):
    """The snare: ice. A jagged line through all eight strips, from the middle outward, with short side cracks; it stays as a hair of light."""
    i, ago = since(track[0], m.pos)
    if i < 0 or ago > .7:
        return
    r = S.dice(620 + i, 5, STRIPS + 1)
    x = (r[0, 0] * 1.1 - .55) + np.cumsum((r[1] - .5) * .85) * .55
    x = np.clip(x - x.mean() + (.38 if i % 2 else -.38), -1.05, 1.05)
    lo, hi = np.minimum(x[:-1], x[1:])[:, None], np.maximum(x[:-1], x[1:])[:, None]
    there = np.clip(.5 + ago * 260 - np.abs(ROW - 3.5) * 1.2, 0, 1)
    d = np.maximum(np.maximum(lo - AX, AX - hi), 0)                                  # along each strip it runs from one bend to the next
    k = np.clip(1.4 - d / .012, 0, 1) * (.55 + .45 * np.maximum(bump(AX - lo, .03), bump(AX - hi, .03)))
    side = (r[2, :8] * .5 + .12)[:, None] * np.sign(r[3, :8] - .5)[:, None]
    e = np.clip((AX - x[1:, None]) / side, -1, 2)
    k = np.maximum(k, np.where((e > 0) & (e < 1), (1 - e) * .7, 0))
    much = there * light * track[1][i] * (exp(-ago / tau) + .22 * exp(-ago / .28))
    c *= (1 - .85 * np.clip(bump(d, .07) * min(1, 2.2 * exp(-ago / tau)), 0, 1) * there)[..., None]           # black round it, or gold would swallow it
    c += (k * much * 1.15)[..., None] * colour
    here = (np.arange(8) * 3 + i) % 8 < 4                    # and four strips have a plate that comes loose and catches the cold light: wide, and at once gone
    x1 = (x[:-1] + side[:, 0] * .8)[:, None]
    plate = np.clip(1.15 - np.abs(AX - x1) / (.34 + .24 * r[4, :8])[:, None], 0, 1) * (.45 + .55 * np.clip((AX - x1) * 4 * np.sign(side) + .5, 0, 1)) * here[:, None]
    plate = plate * track[1][i] * exp(-ago / .085)
    c *= (1 - .8 * np.minimum(1, 1.5 * plate))[..., None]
    c += (plate * light * .72)[..., None] * colour


def glints(c, m, light=.7, colour=CHAMPAGNE, tau=.045):
    """The hats: two, three lights on an edge, each time somewhere else."""
    for i, ago, v in zip(*m.recent("hat", .13)):
        r = S.dice(int(i), 4)
        k = light * v * exp(-ago / tau)
        for j in (0, 2):
            c[int(r[j] * 7.99)] += (k * np.clip(2 - np.abs(AX[0] - (r[j + 1] * 1.9 - .95)) / .012, 0, 1))[:, None] * colour


def cinders(c, m, light=1.0, glow=.75):
    """The words: with every syllable a cinder leaves the ember and flies out over the heads, each time another way. Fast words are many cinders, never a flicker."""
    loud = m.level("voice")
    for i, ago, v in zip(*m.recent("vocal", .22)):
        r = S.dice(3300 + int(i), 3)
        u = 1 - exp(-ago / .10)
        x, row = (r[0] * 1.8 - .9) * (.25 + .75 * u), 1.2 + (r[1] * 5.6) * (.35 + .65 * u)
        k = light * (.45 + .55 * v) * exp(-ago / .07) * min(1.0, .4 + loud)
        d = (AX - x) * np.sign(x + 1e-3)
        c += (k * np.clip(1 - np.abs(ROW - row), 0, 1) * (np.where(d > 0, np.exp(-np.maximum(d, 0) / .015), np.exp(np.minimum(d, 0) / (.07 + .10 * (1 - u)))) + glow * bump(AX - x, .34)))[..., None] * CINDER


def snapped(c, r, m, light=1.0):
    """Where the finger leaves the rim (SING), half a bar in: one hard syllable, and the line it has drawn breaks outward."""
    b = int(m.bar)
    ago = m.pos - when(b, 8)
    if b in SING and b != 73 and 0 <= ago < .3:
        k = np.exp(-np.abs(np.abs(AX) - .55 - 3.2 * ago) / (.05 + .2 * ago)) * exp(-ago / .07) * light
        c += paint(np.clip(k, 0, 1), LIQUOR)
        r.triangle += (FRONT * exp(-ago / .09) * light)[:, None] * CHAMPAGNE


def rim(c, r, m, light=1.0):
    """The finger on the rim: one thin line that opens over the ceiling, and a light that runs round the triangle, faster and faster."""
    now = sings(m)
    if now is None:
        return
    u, k = now
    at = 1.02 * u ** .8 * np.sqrt(np.clip(1 - ((ROW - 3.5) / 4.2) ** 2, 0, 1))
    line = np.clip(1.8 - np.abs(np.abs(AX) - at) / .011, 0, 1) + .22 * bump(np.abs(AX) - at, .07)
    run = .5 + .5 * np.sin(np.arctan2(ROW - 3.5, AX * 4) + 9 * u * u * TAU / 2)
    c += (line * k * light * (.30 + .85 * run))[..., None] * CHAMPAGNE
    round_ = ((TRI_RING - 2.6 * u * u + .5) % 1) - .5
    r.triangle += (k * light * (np.exp(-np.clip(-round_, 0, 1) / .10) * (round_ <= 0) + bump(round_, .01) + .06))[:, None] * CHAMPAGNE


# ── the triangle ──────────────────────────────────────────────────────────────────────────
def ember(r, m, light=1.0, base=.10):
    """The tip of the triangle is the ember. With each breath it brightens and eats a little way up both sides; it never stands still."""
    b = breath(m)
    flicker = .88 + .12 * sin(m.pos * 23) * sin(m.pos * 7.3 + 1)
    far = .035 + .16 * b
    d = 1 - TIP
    core = np.clip((far - d) / .02 + .5, 0, 1) * (.35 + .65 * np.exp(-d / (.05 + .10 * b)))
    k = (base + (1 - base) * b) * flicker * light
    ash = .9 + .1 * np.repeat(S.dice(int(m.pos * 9) + 50, 170), 6)[:1014]
    r.triangle += (core * k * ash * SIDES)[:, None] * EMBER
    r.triangle += (bump(d, .025 + .02 * b) * k * b * SIDES)[:, None] * rgb(1, .42, .08)


def beam(r, m, light=.25):
    """The cold beam on the triangle: the side over the screen, smoke drifts through it."""
    v = S.noise(TRI_U[None] * 2.6 + .35 * m.pos, np.zeros((1, 1)), .3 * m.pos, 31)[0]
    r.triangle += (light * FRONT * np.clip(v * 2.2 - .55, 0, 1) * np.clip(1.2 - np.abs(TRI_U + .2 * sin(.3 * m.pos)), 0, 1))[:, None] * SMOKE


def brim(r, m, p, light=1.0, turn=.35):
    """In the drops the triangle is the brim of the glass: liquor runs round it, and it stands higher on the side it leans to."""
    a = TRI_RING * 3 - turn * m.beat * .2
    v = .52 + .30 * turns(a + .10 * turns(TRI_RING * 7 + .4 * m.pos)) + .18 * turns(TRI_RING * 11 + .8 * m.pos)
    v = v * (.72 + .28 * p.lean * TRI_U)
    v = v * (.80 - .22 * p.deep)
    i, ago = since(KICK[0], m.pos)
    if ago < .4:                                             # each kick throws a swell round it, from the tip along both sides to the booth
        at = np.exp(-np.abs((1 - TIP) - 4.5 * ago) / .16) * exp(-ago / .14)
        v = v * (1 - .22 * exp(-ago / .14)) + .62 * at
    r.triangle += paint(np.clip(v, 0, 1), LIQUOR) * light * (.30 + .70 * p.on)


def corners(r, m, light=1.0, track=SNARE):
    k = hit(track, m, .075) * light
    if k > .02:
        r.triangle += (k * np.clip((np.maximum(np.abs(TRI_U) - 1, (TIP - 1) * .8) + .11 * k + .03) * 14, 0, 1))[:, None] * ICE


# ── the heads: they only move in the dark, or very slowly ─────────────────────────────────
PAIRS = ((0, 7), (2, 5), (1, 6), (3, 4))
SPREAD = (58, 26, 44, 14, 52, 34, 62, 20, 38)            # degrees to the side


def cold(r, m, light=.35):
    """The beam's own spots: one on each side wall, white and dim, and they drift like the smoke."""
    h = r.heads
    for i, s in ((1, 1), (6, -1)):
        h.az[i], h.dip[i], h.color[i] = s * (46 + 7 * sin(.21 * m.pos + i)), 3.5, "white"
        h.dim[i] = light


def glowing(r, m, light=.7, color="orange"):
    """The rap again: two spots beside the screen, and the words go from one to the other."""
    h, b = r.heads, breath(m)
    h.aim(slice(9, 11), [(1.75 + .1 * sin(.31 * m.pos), 2.5, -.3), (-1.85 - .1 * sin(.27 * m.pos), 2.5, -.3)])
    h.paint(MID, color)
    lit_ = light * .75 * float(ease(b, .15, .7))
    i = m.last("vocal")[0]
    h.dim[9:11] = (lit_, lit_ * .35) if i % 2 else (lit_ * .35, lit_)              # from one to the other with every syllable


def prisms(r, m, p, light=1.0, colors=("yellow", "orange")):
    """In the drops: burning splinters on the side walls. Two pairs, one bar each; while one shines the other finds its place in the dark."""
    h, n = r.heads, int(m.bar)
    for j, pair in enumerate(PAIRS[:2]):
        mine = n % 2 == j
        k = n if mine else n + 1
        for i, side in zip(pair, (-1, 1)):
            h.az[i] = side * (SPREAD[(k * 2 + j) % 9] + (5 * (m.bar % 1) if mine else 0))
            h.dip[i], h.color[i], h.gobo[i], h.prism[i], h.spin[i] = 3 + 2 * (k % 2), colors[(k // 2) % len(colors)], "break", True, .25
        h.dim[list(pair)] = light * mine * p.on * (.62 + .38 * exp(-since(KICK[0], m.pos)[1] / .2)) * float(ease(16 - six(m), 0, 1.2))


# ── the call ──────────────────────────────────────────────────────────────────────────────
THIRDS = {0: ((0, 1, 2), (3, 4), (5, 6, 7)), 1: ((0, 1, 2), (3, 4), (5, 6, 7)), 2: ((5, 6, 7), (3, 4), (0, 1, 2)), 3: ((0, 7), (1, 6), (2, 3, 4, 5))}


def three(m, r):
    """THE CALL. All the rest goes black, and three pieces of cut glass light up, one after the other. How it grows:
    0  one third of the room each, booth, middle, back; the next one takes the light from the one before
    1  they stay: after the third the whole ceiling stands in gold
    2  it comes from the back and lands on the booth, and three pairs of heads throw it on the walls
    3  from both ends of the room at once, and it closes over the crowd
    4  each one is the whole room, cut another way: leaning left, leaning right, and then a star
    5  the glass breaks: three pictures of one burst, each further out"""
    now = call(m)
    if now is None:
        return
    stage, n, ago = now
    x = six(m)
    start = when(int(m.bar), STAB[0] - .55)
    dark = 1 - .96 * float(ease(m.pos - start, -.03, .01))
    c = r.ceiling
    c *= dark
    r.triangle *= dark
    r.heads.dim *= dark
    r.strobe = True
    full = m.bar < 133
    colours = LIQUOR if full else EMPTY
    for k in range(n):
        a = (x - STAB[k] + .55) * SIX
        open_ = 1 - (1 - min(1.0, a / .085)) ** 3
        latest = k == n - 1
        stay = 1.0 if latest else (exp(-(a - 2 * SIX) / .03) if stage == 0 else .50 + .12 * stage if stage < 4 else 0.0)
        if stay < .02:
            continue
        flash = exp(-a / .075)
        if stage >= 5:
            burst(c, k, a, stay)
        else:
            if stage == 4:
                rows = range(8)
                v = glass(m.pos, (-1.6, 1.6, 0)[k], .62, (.36, .36, .5)[k], (.32, -.32, 0)[k], .3 * k, .4)
                if k == 2:
                    v = v * .25 + 1.9 * np.clip(np.cos(7 * np.arctan2((ROW - 3.5) / 3.6, AX) + .3) * 3 - 1.2, 0, 1)
                shape = np.clip((open_ * 1.12 - np.abs(AX)) * 14, 0, 1)
            else:
                rows = THIRDS[stage][k]
                mid = np.mean(rows) if stage != 3 else 3.5
                v = glass(m.pos * .3 + k, 0, .50 + .3 * flash, .21, .5 * (1 if k % 2 else -1), .2 * k, .3)
                lean = .16 * np.abs(ROW - mid) if stage != 3 else .05 * k
                shape = np.clip((open_ * 1.06 - lean - np.abs(AX)) * 16, 0, 1)      # each piece is cut to a point at its sides
            on = np.zeros((STRIPS, 1), np.float32)
            on[list(rows)] = 1
            v = np.clip(.50 + .13 * np.minimum(v, 2) + .42 * flash, 0, 1)
            edge = np.clip(1.5 - np.abs(shape - .5) * 3, 0, 1)
            lit = paint(v, colours) * (shape * on * stay)[..., None]
            c += lit + (edge * on * stay * .9)[..., None] * (CHAMPAGNE if full else ICE)
        # the triangle has three sides, and so has this
        side = TRI_SIDE == (2, 1, 0)[k]
        up = np.clip((open_ * 1.05 - (TIP if k < 2 else np.abs(TRI_U))) * 12, 0, 1)
        glow = paint(.62 + .38 * flash + .10 * turns(TRI_RING * 23 + k), colours)
        r.triangle += (side * up * stay)[:, None] * glow
        if stage >= 2 and full:
            for i, s in zip(PAIRS[k], (-1, 1)):
                r.heads.dim[i] = stay * (.4 + .6 * flash)


def burst(c, k, a, stay):
    """The last way: splinters that fly from the middle of the room. Each of the three pictures shows them further out, and there they hang."""
    r = S.dice(2500, 4, 90)
    far = (.30, .72, 1.12)[k] + .10 * (1 - exp(-a / .12))
    ang = r[0] * TAU
    d = far * (.35 + .65 * r[1] ** .5)
    x, y = np.cos(ang) * d * 1.05, 3.5 + np.sin(ang) * d * 4.2
    long = .03 + .10 * r[2] * d
    row = np.round(y).astype(int)
    ok = (row >= 0) & (row < 8)
    v = np.zeros((STRIPS, LEDS), np.float32)
    for i in np.nonzero(ok)[0]:
        e = np.abs(AX[0] - x[i]) / long[i]
        v[row[i]] = np.maximum(v[row[i]], np.clip(1.25 - e, 0, 1) * (.55 + .45 * r[3, i]))
    core = bump(np.sqrt(AX ** 2 + ((ROW - 3.5) / 4) ** 2) - far * .8, .16) * (.75 - .15 * k)
    v = np.maximum(v, core)
    c += paint(np.clip(v * (.80 + .35 * exp(-a / .05)), 0, 1), LIQUOR) * stay


def aim_call(m, r):
    """The heads of the call wait at their places all through the bars before it, in the dark."""
    b = int(m.bar)
    if STAGE.get(b, 0) >= 2 or STAGE.get(b + 1, 0) >= 2:
        h = r.heads
        for k, deg in enumerate((60, 40, 22)):
            for i, s in zip(PAIRS[k], (-1, 1)):
                h.az[i], h.dip[i], h.color[i], h.gobo[i], h.prism[i], h.spin[i] = s * deg, 4, "yellow" if k < 2 else "white", "star", True, .1
                h.dim[i] = 0


# ── the scenes ────────────────────────────────────────────────────────────────────────────
TEAR_AT = (-.35, .45, .1, -.6, .6, -.1)


def tears(m, much=1.0):
    out = []
    for back in range(2):
        i, ago = since(KICK[0], m.pos)
        i -= back
        if i >= 0:
            ago = m.pos - KICK[0][i]
            if ago < .9:
                out.append((TEAR_AT[i % 6], ago, much * KICK[1][i]))
    return out


def hang(c, m, light=.5, wild=1.0, tear=1.0):
    """The smoke on the ceiling: dim, slow, never even. The beam goes across the room slantwise, only there it can be seen."""
    d = smoke(m.pos, wild, tears(m, tear))
    v = (1 - np.exp(-d * .55)) ** 1.6 * 1.5
    lamp = .22 + .78 * bump(AX - .55 * np.sin(.23 * m.pos + ROW * .42), .62)
    c += paint(np.clip(v, 0, 1) * lamp * min(1, .4 + light), HAZE) * light


def warm(c, m, light=.5, glow=.75):
    """What the ember throws on the smoke next to it: a low red patch over the tip of the triangle, only while there is breath in it."""
    cinders(c, m, 1.5 * light, glow)
    b = breath(m)
    if b > .03:
        d = smoke(m.pos)
        k = 1.25 * bump(ROW - 2.0, 1.0) * bump(AX + .05 * np.sin(m.pos), .16 + .22 * b) * np.clip(.35 + .45 * d, 0, 1.3) * b * light
        c += k[..., None] * EMBER


def lit(q, m, r):
    """1-8. Black. At 1:8 something is lit: the ember grows out of nothing, and with the first line there is a beam, and smoke in it. 7:4 is one long breath out: it blows the smoke through the whole room."""
    c = r.ceiling
    fire = float(ease(m.pos, .72, 1.25)) * (.35 + .65 * exp(-max(0, m.pos - 1.3) / .8))
    if m.pos < 2.2:
        k = fire * (.7 + .3 * sin(m.pos * 60))
        r.triangle += (k * bump(1 - TIP, .03 + .20 * fire) * SIDES)[:, None] * rgb(1, .30, .04)
        c += (k * .5 * bump(ROW - 2, .8) * bump(AX, .20))[..., None] * EMBER
        crack(c, m, .5, SMOKE)
    see = float(ease(m.bar, 1.9, 4.5))
    blow = float(ease(m.pos, when(7, 4), when(7, 10)))
    away = float(ease(m.pos, when(8, 5), when(8, 15)))
    hang(c, m, .42 * see * (1 - .85 * blow) + .10 * see, .8)
    if blow > 0:
        front = ROW - 9.5 * float(ease(m.pos, when(7, 4), when(8, 1))) + .5
        d = land(_X0 + .22 * turns(1.4 * _X0 + 1.7 * m.pos + .3 * ROW) + .10 * turns(3.3 * _X0 - 2.3 * m.pos + .7 * ROW))
        v = (1 - np.exp(-.7 * d)) * np.where(front < 0, 1, np.exp(-front)) * (1 - .92 * away)
        c += paint(v * .8, HAZE) * .85
    ember(r, m, 1.0 * float(ease(m.pos, .9, 1.6)))
    beam(r, m, .30 * see * (1 - away))
    warm(c, m, .5)
    cold(r, m, .25 * see * (1 - away))
    glowing(r, m, .6)


LOUDER = [(9, .36), (17, .46), (25, .56), (29, .60), (89, .40), (97, .56), (101, .66), (105, .7)]
SEEP = [(9, 0), (22, 0), (27, .16), (29, .22), (89, .05), (96, .20), (100, .42), (101, .42)]       # the glass is on the table already, one sees it before one knows it


def verse(q, m, r):
    """9-28, 89-100. The smoke hangs in the beam, the rap is the ember. Each kick goes through the smoke from the booth to the back and tears it open. Later in the verse something golden stands behind it."""
    c = r.ceiling
    hang(c, m, along(LOUDER, m.bar), 1.0, 1.25)
    seep = along(SEEP, m.bar)
    if seep > .01:
        d = glass(m.pos * .5, .4 * sin(m.pos * .7), .62, .34)
        c += liquor(d * bump(ROW - 6.6, 2.6), seep, .8)
    ridge(c, m, .90, (SMOKE + ICE) * .55, 34, .12)
    crack(c, m, .55)
    glints(c, m, .40, ICE)
    warm(c, m, .70, .55)
    ember(r, m)
    beam(r, m, .34)
    corners(r, m, .8)
    cold(r, m, .20)
    glowing(r, m)


def roll(q, m, r):
    """29-32, 63-64, 101-104. The glass is lifted: the toms are its cuts, one after the other flashes, and they come closer. Where there was smoke there is more and more gold; the last sixteenths are black."""
    c, u = r.ceiling, q.u
    first = 1 if m.bar < 40 else 2 if m.bar < 70 else 3
    hang(c, m, .66 * (1 - u) + .06, 1 + u, 1.2)
    shake = hit(TOM, m, .05)
    s8 = m.beat * 2                                          # the bars step with the toms, two at a time, and stand still in between
    step = np.floor(s8) + float(ease(s8 % 1, 0, .25))
    d = glass(when(int(m.bar)), 1.1 * sin(step * 1.9), .35 + .45 * u, .42 - .16 * u, .17 + .2 * u, .31 * step)
    c += liquor(d, (.10 + .50 * u ** 1.5) * (.85 + .15 * shake), 1 - u)
    i, _ = since(TOM[0], m.pos)
    for j in range(max(0, i - 5), i + 1):                    # each tom: one cut, one strip further, first to the back and then to the booth again
        ago = m.pos - TOM[0][j]
        if ago < .32:
            s = round((TOM[0][j] - when(1)) / SIX)
            row = s % 14
            row = row if row < 8 else 14 - row
            x = .78 * sin(s * 2.4)
            k = exp(-ago / .06) * (.55 + .45 * TOM[1][j]) * (.55 + .45 * u)
            c[row] += (k * np.clip(1.3 - np.abs(AX[0] - x) / (.10 + .10 * u), 0, 1))[:, None] * (GOLD * 1.1 if S.dice(700 + s, 1)[0] < .25 + u else ICE)
    ridge(c, m, .85, CHAMPAGNE if u > .5 else (SMOKE + ICE) * .55, 34, .12)
    crack(c, m, .7)
    warm(c, m, .5)
    ember(r, m, 1 - .5 * u)
    p = Pour(m)
    p.on, p.lean, p.deep = 1, sin(step * 1.9), .8 - .6 * u
    brim(r, m, p, .55 * u ** 1.6, .3)
    corners(r, m, .7)
    cold(r, m, .3 * (1 - u))
    glowing(r, m, .6)
    if first < 3 and m.pos > when(int(m.bar), 13) and q.bars - q.bar < .2:     # the toms stop, three sixteenths of voice
        k = 1 - .9 * float(ease(m.pos, when(int(m.bar), 13), when(int(m.bar), 13.6)))
        c *= k
        r.triangle *= k + (1 - k) * (TIP > .8)[:, None]


def fake(q, m, r):
    """33-34, 65-66, 105-106. The glass is set down: ONE hit, a ring of gold runs away under the ceiling, and that was it. For a second nothing lives but the last curl of smoke, on the screen. Then the chord comes
    back in pieces: each piece the beam finds another strip. Two breaths of the ember, a black hole. And then."""
    c, x = r.ceiling, q.bar * 16
    third = m.bar > 100
    ago = q.beat * T.beat_s
    if x < 12:
        k = exp(-ago / .22)
        d = ROW - 11 * ago + .2
        c += ((np.exp(-np.abs(d) * (1.2 + .3 * ago)) * exp(-ago / .33)) * (.5 + .5 * np.sin(AX * 13 + 3 * ROW) ** 2))[..., None] * GOLD
        c += (k * bump(ROW, 1.0) * bump(AX, .75))[..., None] * CHAMPAGNE
        r.triangle += (exp(-ago / .16) * .95 + .10 * exp(-ago / .5)) * paint(.75 + .25 * turns(TRI_RING * 9 - ago), LIQUOR)
        for i, s in ((0, 1), (7, -1)):
            r.heads.az[i], r.heads.dip[i], r.heads.color[i] = s * 52, 4, "yellow"
            r.heads.dim[i] = exp(-ago / .15)
        if x > 4:                                            # the beam comes back, on one strip over the booth, hardly to be seen
            c += (bump(ROW - .5, .5) * np.clip(S.noise(AX * 3 + .4 * m.pos, ROW * 0, .4 * m.pos, 9) - .42, 0, 1) * .8 * float(ease(x, 4, 9)) * (1 - float(third)))[..., None] * SMOKE
    else:
        i, a = since(CHOP[0], m.pos)
        if 0 <= i and a < .6 and x < 28.2:
            n = i % 5
            d = smoke(m.pos + 7 * n, 1.2)
            row = (1.5, 5.5, 3, 6.5, 0.5)[n]
            v = np.clip((1 - np.exp(-d * .8)) * bump(ROW - row - 2.5 * a, 1.1) * exp(-a / .20) * 1.25, 0, 1)
            c += paint(v, EMPTY) * .9
            r.triangle += (exp(-a / .12) * .6 * FRONT * np.clip(S.noise(TRI_U[None] * 4 + n * 3, np.zeros((1, 1)), 0, 9)[0] * 2 - .6, 0, 1))[:, None] * ICE
        if third:                                            # the third time the air is sucked back into the glass
            u = float(ease(x, 16, 31))
            r2 = S.dice(910, 3, 70)
            pos = ((r2[0] * 9 - (x * SIX) * (3 + 9 * u) * (.5 + r2[1])) % 9) - .7
            for j in range(int(70 * u)):
                k = np.clip(1 - np.abs(ROW[:, 0] - pos[j]) * 1.1, 0, 1)
                row = int(np.argmax(k))
                c[row] += (k[row] * .8 * bump(AX[0] - (r2[2, j] * 1.8 - .9) * (.25 + .75 * pos[j] / 8), .02))[:, None] * (GOLD if j % 2 else ICE)
            crack(c, m, 1.0)
            corners(r, m, 1.0)
        if x > 14:
            ready(r)
    rim(c, r, m, .8)
    snapped(c, r, m)
    ember(r, m, .9 * float(ease(x, 6, 10)), .18)
    warm(c, m, .4 * float(x > 12))
    if x > 12:
        glowing(r, m, .8)


def ready(r):
    """In the dark before a drop all eight heads find their places, high on the side walls and the back wall."""
    h = r.heads
    for i in range(8):
        h.az[i], h.dip[i], h.color[i] = (i - 3.5) * 18, 3 + 2 * (i % 2), "yellow" if i % 2 else "orange"


def boom(m, r, bar, long=.30):
    """The first moment of a drop: the room is poured full, from the booth to the back in a fifth of a second."""
    ago = m.pos - when(bar)
    if 0 <= ago < .62:
        front = 9 * (ago / .20) ** 1.3 - ROW
        r.ceiling *= np.clip(front + .5, 0, 1)[..., None]
        r.ceiling += paint(np.clip(1 - np.abs(front - .3) * .8, 0, 1) * (ago < .3) + .9 * exp(-ago / .16) * np.clip(front, 0, 1), LIQUOR)
        r.triangle += paint(np.full(TRI_X.shape, exp(-ago / .2), np.float32), LIQUOR)
        ready(r)
        r.heads.dim[[0, 1, 2, 5, 6, 7]] = exp(-ago / .25) * (ago < .55)          # the two in the middle would blind whoever looks at the screen
        if ago < long:
            r.strobe = True


def tide(p, low=.10, deep=2.5):
    """Where the liquor is: it swings over the crowd, from the booth to the back wall and back again, once with every bass note, and it swings past and comes back like something heavy."""
    at = 3.5 + 3.3 * p.lean
    return low + (1 - low) * np.exp(-((ROW - at + .5 * np.sin(AX * 2.2 + p.n)) / deep) ** 2)


def full(c, m, p, light=1.0, wide=.30, slide=0.0, slant=.17, low=.10):
    """The full glass over everybody: burning bars that lean with every bass note, and gather to lines when the kick comes."""
    k = since(KICK[0], m.pos)[1]
    d = glass(m.pos, p.lean, .42 + .42 * exp(-k / .11) + .10 * p.lean * p.lean, wide, slant, slide)
    c += liquor(d, light * (.20 + .80 * p.on), p.deep) * tide(p, low)[..., None]


def drop1(q, m, r):
    """35-40, 43-48. The glass, full. Kick, ice, kick, ice, the ceiling rocks from side to side with the bass, and in every second bar the call."""
    c, p = r.ceiling, Pour(m)
    aim_call(m, r)
    prisms(r, m, p, .9)
    full(c, m, p, .80 + .08 * (m.bar >= 43), .30, .12 * int((m.bar - 35) // 2))
    ridge(c, m, 1.1, speed=34, tau=.13)
    crack(c, m, 1.1)
    glints(c, m, .7)
    brim(r, m, p, .85)
    corners(r, m, 1.0)
    if m.level("voice") > .5 and m.bar < 41:                 # 39 and 40: a line of rap over the drop
        warm(c, m, .8)
    glowing(r, m, .6)
    three(m, r)
    boom(m, r, 35 if m.bar < 41 else 43, .30 if m.bar < 41 else .2)


def stop(q, m, r):
    """41-42. It stops. One line of liquor trembles where the glass was. Then six blows, and with each it is poured fuller: one strip, two, three, five, six, eight. And it is gone."""
    c, x = r.ceiling, q.bar * 16
    if x < 11.9:
        ago = q.beat * T.beat_s
        c += (np.exp(-np.abs(ROW - 9 * ago) * .9) * exp(-ago / .25))[..., None] * GOLD
        still = float(ease(ago, .2, .5))
        wave = .10 * exp(-ago / .5) * np.sin(ROW * 2.2 + 13 * ago)
        c += (np.clip(1.6 - np.abs(AX - wave) / .012, 0, 1) * still * (.55 + .2 * sin(TAU * 7 * ago)))[..., None] * AMBER
        r.triangle += exp(-ago / .2) * GOLD + (still * .5 * bump(TRI_U, .05) * FRONT)[:, None] * AMBER
        ember(r, m, .8)
        return
    i, ago = since(np.array(BLOWS), m.pos)
    ready(r)
    if x < 28:
        rows = np.clip(FILLED[i] - ROW, 0, 1)
        new = rows - np.clip((FILLED[i - 1] if i else 0) - ROW, 0, 1)
        d = glass(m.pos, .9 * (-1) ** i, .4 + .4 * exp(-ago / .1), .30, .17, .3 * i)
        c += liquor(d, .72, .7 - .12 * i) * rows[..., None] + (new * exp(-ago / .09))[..., None] * CHAMPAGNE
        level = (i + 1) / 6
        r.triangle += paint(.55 + .45 * exp(-ago / .1) + .1 * turns(TRI_RING * 13 + m.pos), LIQUOR) * np.clip((level - (1 - TIP) * .999) * 14, 0, 1)[:, None] * .9
    ember(r, m, 1.0)


def empty(q, m, r):
    """49-62. The glass is empty. The same light falls through it, but there is nothing in it that could make it warm: ice blue bars, thin, that lean with the bass. Under them the rap, the only fire in the room.
    From 59 on the bass is filtered away, and the bars with it, one strip after the other from the back."""
    c, p = r.ceiling, Pour(m)
    fade = 1 - float(ease(m.bar, 58.9, 60.4))
    k = since(KICK[0], m.pos)[1]
    d = glass(m.pos, p.lean * 1.2, .72 + .2 * exp(-k / .1), .36, -.17, .3 * int(m.bar // 2))
    v = 1 - np.exp(-d * .34)
    rows = np.clip(8.4 * fade + .3 - ROW, 0, 1)
    c += paint(v * (.42 + .52 * p.on) * rows, EMPTY) * .95 * tide(p, .06, 2.2)[..., None]
    hang(c, m, .16 + .34 * (1 - fade), 1.2, 1.3)
    ridge(c, m, .60, ICE * .8)
    crack(c, m, .9)
    glints(c, m, .45, ICE)
    warm(c, m, .9)
    ember(r, m)
    beam(r, m, .34)
    corners(r, m, .8)
    cold(r, m, .35)
    glowing(r, m, .85)


def drop2(q, m, r):
    """67-80. Full again, and now there is ice in it. Until 72 as before, but the cuts are finer and the call comes from the back. From 73 the rap is in it: the ember glows through the liquor, and in every second
    bar the glass is empty for a moment, the voice alone holds the room."""
    c, p = r.ceiling, Pour(m)
    aim_call(m, r)
    prisms(r, m, p, .95, ("orange", "yellow"))
    rap = m.bar >= 73
    full(c, m, p, .88, .24, -.17 * int((m.bar - 67) // 2), -.22)
    ridge(c, m, 1.0, speed=34, tau=.13)
    crack(c, m, 1.0)
    glints(c, m, .8)
    brim(r, m, p, .85 * (1 - .45 * rap * (TIP > .7)[:, None]))
    corners(r, m, 1.0)
    if rap:
        warm(c, m, .8, .15)
        ember(r, m, 1.0, .05)
        glowing(r, m, .8, "red")
        hang(c, m, .30 * (1 - p.on), 1.2)
        rim(c, r, m)
    three(m, r)
    boom(m, r, 67)


def alone(q, m, r):
    """81-88. No drums. The table is dark, and we are nearer than ever: smoke, one beam, and the ember that lives from the voice. Nothing in this room moves faster than breath."""
    c, u = r.ceiling, q.u
    ago = q.beat * T.beat_s
    if ago < 1.2:
        c += (np.exp(-np.abs(ROW - 7 * ago)) * exp(-ago / .3))[..., None] * GOLD * .8
    hang(c, m, (.50 + .25 * u) * float(ease(ago, .2, 2.0)), 1.5, 0)
    b = float(np.mean([m.level("voice", x) for x in (.02, .12, .22, .32, .42, .52)])) ** 1.5              # slowly, the way one breathes
    d = smoke(m.pos, 1.5)
    k = np.exp(-np.sqrt((AX / .55) ** 2 + ((ROW - 1.5) / 1.8) ** 2) * (2.4 - 1.0 * b)) * np.clip(.2 + .5 * d, 0, 1.4) * b
    c += k[..., None] * EMBER * .75
    cinders(c, m, .9, .35)
    ember(r, m, 1.0, .16)
    beam(r, m, .45)
    cold(r, m, .34 * float(ease(u, .05, .3)))
    glowing(r, m, .9)


def folds(m, wild, tear=0.0, flow=1.0):
    """Liquor that hangs in the air: the smoke of the verses, the same folds, only thicker, and it streams over everybody to the back."""
    x = _X0 + wild * (.30 * turns(.42 * _X0 + .19 * ROW - .24 * flow * m.pos) + .15 * turns(1.1 * _X0 - .24 * ROW + .30 * flow * m.pos + .3 * turns(.2 * m.pos + .09 * ROW)) + .06 * turns(2.9 * _X0 + .41 * ROW - .4 * m.pos))
    if tear:
        for at, ago, much in tears(m, tear):
            late = ago - ROW * .022
            push = much * np.where(late > 0, (1 - np.exp(-late / .03)) * np.exp(-late / .22), 0)
            x = x + push * .45 * np.sign(x - at) * np.exp(-np.abs(x - at) / .5)
    return land(x)


def thrown(q, m, r):
    """107-132, the last drop. The glass is thrown and there is no glass any more: what was smoke all night hangs in the air as liquor, the same folds, but they burn. The kick tears them, the ice flies. The call
    closes over the crowd (107), then takes the whole room each time (115), and from 123 it is three pictures of the glass as it bursts. Where the bass stops (113, 121, 129) only the rim sings on."""
    c, p = r.ceiling, Pour(m)
    aim_call(m, r)
    prisms(r, m, p, 1.0, ("yellow", "orange"))
    top = 121 <= m.bar < 129
    going = float(ease(m.bar, 129, 133))
    d = folds(m, 1.0 + .5 * top, 1.0, 1.0 + .5 * (m.bar >= 115))
    cuts = glass(m.pos, p.lean, .55, .30, .2, .2 * int(m.bar // 2))
    d = d * (.75 + .25 * cuts) if m.bar >= 115 else d
    much = (1.0 - .3 * going) * (.16 + .84 * p.on)
    crest = .5 + .5 * np.sin(TAU * (ROW * .155 - m.beat * .25) + .5 * np.sin(AX * 2 + m.beat * .4))                 # it streams: one crest after the other, from the booth over everybody to the back
    c += liquor(d * (1.15 + .35 * top), much, p.deep * .8) * (.30 + .12 * top + .70 * crest * crest)[..., None]
    ridge(c, m, 1.05, CHAMPAGNE, 34, .13)
    crack(c, m, 1.1)
    glints(c, m, 1.0)
    brim(r, m, p, 1.0, .7)
    corners(r, m, 1.0)
    rim(c, r, m, 1.1)
    snapped(c, r, m)
    if m.level("voice") > .3 and call(m) is None:
        ember(r, m, .8, 0)
        warm(c, m, .6, .15)
    glowing(r, m, .8, "red")
    three(m, r)
    boom(m, r, 107, .4)
    if 122.65 < m.bar < 123:                                 # 122:10 the bass takes a breath before the glass bursts
        c *= .45


def dregs(q, m, r):
    """133-135. The bass is gone and so is the liquor. The empty glass once more, cold, its call in ice, one third after the other as in the beginning; then smoke, and the toms run out."""
    c, u = r.ceiling, q.u
    hang(c, m, .30 + .35 * u, 1.2, 1.3)
    p = Pour(m)
    d = glass(m.pos, .8 * sin(m.pos * 1.4), .8, .36, -.17, .3 * int(m.bar))
    c += paint((1 - np.exp(-d * .34)) * (.75 - .5 * u), EMPTY) * .6
    c += liquor(d, .35 * p.on, .5)
    ridge(c, m, .7, ICE * .8)
    crack(c, m, 1.0)
    glints(c, m, .5, ICE)
    i, ago = since(TOM[0], m.pos)
    if i >= 0 and ago < .3 and m.bar >= 135:
        s = round((TOM[0][i] - when(135)) / SIX)
        c[7 - s // 2] += (exp(-ago / .09) * np.clip(1.4 - np.abs(AX[0] - .7 * sin(s * 2.4)) / .12, 0, 1))[:, None] * ICE * .8
    rim(c, r, m, .8)
    snapped(c, r, m, .8)
    warm(c, m, .8)
    ember(r, m)
    beam(r, m, .4)
    corners(r, m, .8)
    cold(r, m, .35)
    glowing(r, m, .8)
    three(m, r)


def out(q, m, r):
    """136. One hit, and what is left is smoke. The last words let the ember glow once more; it goes out with them."""
    c, x = r.ceiling, q.bar * 16
    ago = x * SIX
    left = 1 - float(ease(x, 7, 10))
    ridge(c, m, .8, CHAMPAGNE, 14, .3)
    hang(c, m, .5 * left * (1 - .4 * x / 11), 1.2, 1.0)
    warm(c, m, .8 * left)
    r.triangle += exp(-ago / .12) * .7 * GOLD
    ember(r, m, left, .2)
    beam(r, m, .3 * left)
    glowing(r, m, .8 * left)
    if x > 9.6:                                              # one red point, and then not even that
        k = exp(-(x - 9.6) * SIX / .12)
        r.triangle += (k * .5 * (1 - TIP < .012))[:, None] * EMBER if k > .05 else 0


def with_screen(scene):
    """Every scene has its other half in liquor_cigarettes_screen.py, under the same clock."""
    def both(q, m, r):
        if len(r.want) > 1 or "screen" not in r.want:
            scene(q, m, r)
        if "screen" in r.want:
            from . import liquor_cigarettes_screen as screen
            screen.SCENES[scene](q, m, r.screen)
            r.screen += (r.screen > .003) * screen.GRAIN                # what fades would end in steps else
            r.strobe = r.strobe or call(m) is not None
        r.strobe = r.strobe or (int(m.bar) in (113, 121, 129) and 7 < six(m) < 12.6)      # tone, hole, word, kick, snare: five things in half a second
        k = hush(m)
        if k < 1:
            r.ceiling *= k
            r.triangle *= k
            r.heads.dim *= k
            if r.screen is not None:
                r.screen *= k
    return both


SCENES = [(bar, with_screen(scene)) for bar, scene in [
    (0, lit),                # 0:00     black; something is lit; the first smoke
    (9, verse),              # 0:11.0   smoke in a cold beam, the kick tears it, the rap is the ember
    (29, roll),              # 0:38.4   the glass is lifted, its cuts flash with the toms
    (33, fake),              # 0:43.9   it is set down. ONE hit, and only a curl of smoke
    (35, drop1),             # 0:46.6   DROP 1: the full glass. The call: booth, middle, back
    (41, stop),              # 0:54.9   a trembling line; six blows, each pours it fuller
    (43, drop1),             # 0:57.6   it goes on, and now the call stays
    (49, empty),             # 1:05.8   the empty glass: ice blue, and the rap over it
    (63, roll),              # 1:25.0   lifted again
    (65, fake),              # 1:27.8   set down again
    (67, drop2),             # 1:30.5   DROP 2: ice in it, the call comes from the back; from 73 the ember glows in the liquor
    (81, alone),             # 1:49.7   no drums: smoke, a beam, the ember
    (89, verse),             # 2:00.7   the kick is back, something golden behind the smoke
    (101, roll),             # 2:17.1   lifted for the last time
    (105, fake),             # 2:22.6   one hit, the rim sings, the air is sucked back
    (107, thrown),           # 2:25.4   LAST DROP: the glass is thrown, the smoke is liquor; from 2:47.3 it bursts, three pictures at a time
    (133, dregs),            # 3:01.0   empty and cold
    (136, out),              # 3:05.1   one hit, a last breath, out
]]

from . import liquor_cigarettes_screen  # noqa: E402,F401     its glass is cut when the show is loaded, not in the middle of the first drop
