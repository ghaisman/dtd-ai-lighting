"""Britney Spears, "Toxic" (Levity Remix): a beautiful poison.

One drop falls into clear water, and the colour spreads and can't be taken back. The eight strips are the surface of that water, seen from
below. At first it is clear: thin silver light that wanders. The poison comes in at the booth, blood red with a bright skin, and with every
verse its front stands a strip or two further over the crowd; it never goes back. The triangle is the vial it comes from: its two long
sides fill up from the tip. The LED screen (toxic_screen.py) looks into the glass from the side.
One thing tells how far it is: the EDGE of everything, of the pool, of a ring, of a drop. Clean silver in the beginning, acid at the end.
White belongs to the strings alone, and they are a blade.

THE SCORE, as the listening desk hears it (bar:sixteenth, a bar is 1.69 s)

    strings   the famous slide: high, falls, a small rise, falls again. Alone in 2, 4, 6, 8; over the verse in 16, 24, 70; in 36 and 82 without
              any drums, in four octaves at once; at half speed in 111-112 and 115-116. Bars 1, 3, 5, 7: a trembling bow, cut off at 1:9 for 0.22 s
              -> razor lines through all strips and across the screen, exactly where the bow is; what they cut bleeds
    bass      verse: 0-4 and 6-10, a low D under everything, then a tune (12-16; the whole bar in 12, 20, 58, 66); drops: one long note a chord,
              A flat, G, D, E flat, C; 89-90 it beats twelve times a bar; 98 it falls, climbs, falls for a bar and a half
              -> the poison itself: how far the pool stands, how it glows
    voice     nearly everywhere from 9:4 on; one long note in 38, 84 and 98-100 -> breath: the side of the triangle over the screen, the
              body of mercury on the screen, two red spots on the front wall
    kick      verse 0 and 6; drops 0, sometimes 12 -> a drop falls in: a ring
    snare     verse 4 and 12; drops 8; 27-34 and 73-80 a drum roll, X.xxX.xxX.xxX.xx -> steel, the ends of all strips; the roll is pearls that
              run along the strips
    strokes   verse: short bright chords between everything, no two bars alike -> one bead of mercury that jumps
    rise      10, 18, 56, 64: from 8 to the bar line something climbs two octaves -> the bead runs from the booth to the back
    chords    drops: a wall of sound that is cut: 39 at 4, 8; 40 at 8, 12, off at 14; 41 three stabs and one long ... then 43 and 44 are ONE chord
              that falls apart at the end; the second drop cuts more, from 103 there is a chord on every beat, from 111 all of them breathe
              (soft on the beat, loudest behind it) -> the whole ceiling: rings that spread from where the drop fell, another place for every chord
    holes     1:9-11 and 9:0-4 (0.42 s, the drop falls here); 25 and 71 nothing for a bar and a half but a hiss; 110:7 the bass goes; 119:3 the end

THE STORY  clear (1-9), a pool at the booth (10-24), a held breath (25), pearls (27-34), the blade (36), drop 1: half the room (39-52), verse 2 with
the pool over the dance floor (55-70), again (71-84), drop 2: no clear water left (85-96), the whole room hangs under the surface (97-102), a
chord a beat (103-110), and from 111 everything has turned: light is dark and dark is light, what fell now rises, and even the blade is acid.
"""
from __future__ import annotations

from functools import lru_cache
from math import exp, pi, sin

import numpy as np

from .. import screen as S
from ..room import BOOTH, MID, STRIPS, TRI_SIDE, TRI_TIP, TRI_X, U
from .tune import Tune

ABOUT = "A beautiful poison: one drop falls into clear water, the strings are the blade, and with every verse the room is a little more infected, until everything has turned."
SCREEN = True

T = Tune("toxic")
SIX = T.bar_s / 16
TAU = 2 * pi

# ── colours ───────────────────────────────────────────────────────────────────────────────
rgb = lambda *c: np.array(c, np.float32)  # noqa: E731
BLADE = rgb(1, .93, .84)                                 # the strings, and nobody else until bar 111
STEEL = rgb(.30, .47, .72)                               # mercury, chrome, clear water
BLOOD, WINE = rgb(.88, .004, .03), rgb(.24, 0, .045)     # desire
VIOLET = rgb(.17, 0, .33)                                # the depth of the poison
SKIN = rgb(1, .17, .10)                                  # the voice
VENOM = rgb(.70, 1, 0)                                    # the end of it

# ── places: left and right are the crowd's, who face the booth ────────────────────────────
ROW = np.arange(STRIPS, dtype=np.float32)[:, None]       # 0 over the booth .. 7 at the back wall
AX = U[0].astype(np.float32)[None]                       # -1 .. 1, one light is .01
TIP = TRI_TIP.astype(np.float32)                         # 0 at the booth .. 1 at the tip over the crowd
MOUTH = TRI_SIDE == 0                                    # the side of the triangle over the screen
TRI_U = np.clip((TRI_X + .1) / 1.22, -1, 1).astype(np.float32)
SIDES = (~MOUTH).astype(np.float32)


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
    1-8                                            x.....x.........
    9                                              ..............X.
    10-18,20,22-24,27-33,35,53,56-61,63-70,73-79,81 X.....X.........
    19,21,34,80                                    X.....X.x.......
    37,55,83                                       X...............
    54                                             X...............
    62                                             X...X...X...X...
    39,42,43,45,46,47,51,52,85,88,89,91,92,93,97   X...............
    40                                             X...........X...
    41,49,50,86,87,95,96,103-106,108,109           X...........X...
    48                                             X...........X...
    94                                             X...............
    99,107                                         X...............
    110                                            X...........X...
    111-116                                        X.......X.......
    117                                            X...............
""")
SNARE = score("""
    1-7                                            ....x.......x...
    8                                              ....x...........
    9,55,64                                        ............X...
    10-24,35,53,56-61,63,65-70,81                  ....X.......X...
    39-42,45-50,85-88,91-93,96,103-106,108-110     ........X.......
    52                                             .........x..xx.x
    90                                             ........X...X.X.
    94                                             ........X...X.X.
    95                                             ....x...X.......
    107                                            ........Xx......
    111-116                                        ....X...X...x...
""")
ROLL = score("""
    27,73                                          ....X.xxX.xxX.xx
    28-32,74-78                                    X.xxX.xxX.xxX.xx
    33,79                                          XxxxXxxxXxXxXxXx
    34,80                                          xxxxXxxXXxXXXxXx
""")
STROKE = score("""
    9                                              .............X..
    10,18,56,64                                    X..........X....
    11,19,57,65                                    X..........X..X.
    12,20,58,66                                    ...........XX...
    13,21,59,67                                    X..........X..X.
    14,22,60,68                                    X...x...X...X...
    15,23,35,53,61,69,81                           X.x.x.x....XX...
    16,24,70                                       X.............X.
    17,63                                          ..X.....X..x..X.
    27-32,73-78                                    X.........X...x.
    33,34,79,80                                    X.x.x.x.x.x.x.x.
""")
HAT = T.lanes["hat"]
RISES = [when(b, 8) for b in (10, 18, 56, 64)]           # two octaves until the bar line
ZAPS = [(when(54, a), when(54, b)) for a, b in ((.2, 3.5), (4.3, 7.5), (8.2, 9.8), (10.2, 11.8))]

# the chords of the drops: from-to in sixteenths, the letter is the bass note under it, low to high d e g a b c
_chords = """
    39  a0-3.4 a4-7.2 a8-16        40  g0-8 g8-12 g12-14        41  d0-2.7 d4-6.2 d8-10.6 g12-16      42  e0-8 e8-16
    43  a0-32                      45  c0-8 c8-16               46  e0-8 e8-16
    47  a0-3.6 a4-8 a8-16          48  g0-8 g8-11 g12-14.5      49  d0-2.8 d4-6.6 d8-10.6 g12-16        50  e0-8 e8-12 e12-16
    51  a0-16                      52  a0-16
    85  a0-3.6 a4-7.4 a8-16        86  g0-8 b8-12 b12-16        87  d0-3 d4-5 d6-7 d8-11 g12-16   88  e0-8 e8-16
    89  a0-16                      90  g1-8 g8-11 g12-13.5 g14-15.4      91  c1-8 c8-16           92  e0-8 e8-16
    93  a0-3.6 a4-7.4 a8-16        94  g0-8 g8-11 g12-13.5 g14-15.4      95  d0-2.8 d4-6.6 d8-10.6 g12-16      96  e0-8 e8-12 e12-16
    103 c0-4 c4-8 c8-12 c12-14.6   104 e0-4 e4-8 e8-12 e12-16   105 a0-3 a4-7.4 a8-12 a12-14 b14-16      106 g0-4 g4-8 a8-10 b10-12 a12-14 b14-16
    107 c0-8 c8-11.8 a12-16        108 e0-4 e4-8 e8-12 e12-16   109 a0-4 a4-8 a8-12 a12-14 b14-16        110 g0-7.4 g8-16
"""
NOTE = {"d": 0.0, "e": .15, "g": .42, "a": .5, "b": .75, "c": 1.0}
CHORDS, _bar = [], 0
for _w in _chords.split():
    if _w.isdigit():
        _bar = int(_w)
    else:
        _a, _b = map(float, _w[1:].split("-"))
        CHORDS.append((when(_bar, _a), when(_bar, _b), NOTE[_w[0]]))
CHORD_T = np.array([c[0] for c in CHORDS])
# where each chord's drop falls in: across, strip
PLACES = [(0, .6), (-.7, 2.4), (.7, 2.4), (0, 4.6), (.62, .8), (-.62, .8), (0, 6.2), (-.8, 4.8), (.8, 4.8)]
WOBBLE = [when(b, i * 4 / 3) for b in (89, 90) for i in range(12) if (b == 89 and i > 2) or (b == 90 and .5 < i < 6)]      # twelve a bar

# the slide of the strings: (sixteenth, height), 1 the top note, 0 the last one
SLIDE = [(0, 1.0), (.8, .90), (3.7, .87), (4.7, .35), (8, .34), (9.4, .46), (10.3, .44), (11.7, 0), (16, 0)]
SWOOP = [(0, .55), (.9, 1.0), (3.8, 1.0), (4.9, .33), (7.6, .33), (9, .52), (10.5, .34), (11.8, .30), (12.8, 0), (16, 0)]
HALF = [(6, 1.0), (16, 1.0), (17, .88), (24, .87), (26, .35), (32, .34)]                      # over two bars
STRINGS = [(when(b), when(b, 16), SLIDE, 1) for b in (2, 4, 6, 8, 16, 24, 70)] + [(when(b), when(b, 16), SWOOP, 4) for b in (36, 82)] + \
    [(when(b, 6), when(b, 32), HALF, 2) for b in (111, 115)]
STRINGS.sort(key=lambda s: s[0])
# holes in the sound between the notes: (from, seconds). Everything goes dark in them
GAPS = [(when(b, s), long) for b, s, long in ((1, 9.05, .22), (10, 5, .09), (11, 5, .09), (41, 7, .09), (49, 7, .11), (55, 4.5, .14), (55, 7.3, .06), (56, 5, .09), (57, 5, .10), (95, 7, .12))]
# where the drops stutter: chords faster than the eye should be hit with, so here, and at the first blow of a drop, strobing is allowed
STUTTER = [(when(b, a), when(b, c)) for b, a, c in ((87, 0, 9), (90, 7.6, 16), (94, 7.6, 17), (105, 11.6, 16), (106, 7.6, 17), (109, 11.6, 16.4))]
BOW = [(when(b, a), when(b, c)) for b in (1, 3, 5, 7) for a, c in ((-.2, 2.4), (3.7, 9.1), (11.1, 16))]        # the trembling bow

# how far the poison is. Nothing in this show ever makes these smaller
FRONT = [(9.25, -1.2), (10, .5), (13, 1.1), (17, 1.7), (24, 2.5), (27, 2.6), (35, 3.4), (39, 4.0), (53, 4.5), (55, 4.6), (62, 5.4), (70, 6.2), (80, 6.9), (85, 8.6), (120, 9)]
INFECTED = [(10, 0), (24, .10), (35, .22), (39, .30), (53, .42), (62, .55), (70, .64), (85, .80), (97, .88), (103, .93), (111, 1.0)]
VIAL = [(9.2, .02), (10, .10), (24, .22), (39, .36), (53, .46), (70, .62), (85, .80), (97, .90), (111, 1.05)]


def since(track, pos):
    """(number, seconds ago) of the last of these times; (-1, 99) before the first."""
    i = int(np.searchsorted(track, pos + 1e-4, "right")) - 1
    return (i, pos - track[i]) if i >= 0 else (-1, 99.0)


def hit(track, m, tau=.12):
    i, ago = since(track[0], m.pos)
    return float(track[1][i]) * exp(-ago / tau) if i >= 0 else 0.0


def hush(m):
    """0 in a hole of the sound, else 1."""
    return min(1.0 - .94 * float(ease(m.pos - a, -.02, .012) * ease(a + long - m.pos, -.01, .012)) for a, long in GAPS)


def infected(m):
    return along(INFECTED, m.bar)


@lru_cache(64)
def _edge(k):
    u = k / 48
    pale = rgb(.62, .80, .42)
    return STEEL + (pale - STEEL) * min(1, 2 * u) if u < .5 else pale + (VENOM - pale) * (2 * u - 1)


def edge(m):
    """The colour of every edge right now: silver, pale, acid."""
    return _edge(round(48 * float(ease(infected(m), .05, .95))))


class Chord:
    """The chord of a drop that sounds now: its number, seconds since it began and until it is cut, its bass note 0..1 and where its drop fell."""

    def __init__(self, m):
        i = int(np.searchsorted(CHORD_T, m.pos + 1e-4, "right")) - 1
        self.n, self.on = i, i >= 0 and m.pos < CHORDS[i][1]
        self.age, self.left, self.note = (m.pos - CHORDS[i][0], CHORDS[i][1] - m.pos, CHORDS[i][2]) if i >= 0 else (99.0, -99.0, .5)
        self.long = self.age + self.left
        self.at = PLACES[(i * 4 + i // 9) % 9]
        # the kick eats the first bit of every chord; then it is there at once and stays
        self.level = float(ease(self.age, .012, .06) * ease(self.left, -.012, .03)) * (.62 + .38 * exp(-self.age / .20)) if self.on else 0.0


def blade(pos):
    """Where the bow is: (height 0..1, how fast it slides, how many octaves, seconds since it began, seconds left), or None."""
    for a, b, curve, many in STRINGS:
        if a - .001 <= pos < b:
            x = (pos - a) / SIX + (6 if curve is HALF else 0)
            p, q = along(curve, x), along(curve, x - .35)
            return p, (p - q) / .35, many, pos - a, b - pos
    return None


def bow(pos):
    """How loud the trembling bow is, 0..1."""
    for a, b in BOW:
        if a <= pos < b:
            u = (pos - a) / (b - a)
            return float(ease(pos - a, -.01, .03)) * (1 - .6 * u if b - a < .4 else 1 - .25 * u) * (.75 if b - a < .4 else 1)
    return 0.0


# ── the liquid ────────────────────────────────────────────────────────────────────────────
@lru_cache(256)
def _film(e, n, hot):
    """What poison looks like from its skin inward, as a table for 0..1.6: a bright edge, blood, and in the depth violet and blood again.
    e: how acid the edge is, 0..48. n: the bass note, 0..8: low is violet, high is hot. hot: 0..8, the acid goes deeper in."""
    skin, note, h = _edge(e), n / 8, hot / 8
    body = BLOOD * (.75 + .35 * note) + rgb(.10, .10, 0) * note * (e / 48)
    deep = VIOLET * (1.1 - .5 * note) + WINE * .8
    glow = body + (rgb(1, .20, 0) - body) * h
    stops = [(0, 0 * skin), (.03, skin), (.085, skin * .9), (.13, glow), (.36, body), (.62, body * .35 + deep * .6), (.76, deep), (.92, body * .5), (1.0, body * .85), (1.22, deep), (1.6, WINE)]
    x = np.linspace(0, 1.6, 400)
    t = np.stack([np.interp(x, [s[0] for s in stops], [s[1][k] for s in stops]) for k in range(3)], 1).astype(np.float32)
    t[0] = 0
    return np.clip(t, 0, 1)


def film(v, m, note=.5, hot=0.0):
    return _film(round(48 * float(ease(infected(m), .05, .95))), round(8 * min(1, max(0, note))), round(8 * min(1, max(0, hot))))[
        (np.clip(v, 0, 1.6) * (399 / 1.6)).astype(np.int32)]


def coast(m, swell=0.0):
    """How deep each light of the ceiling lies in the poison, in strips; negative is clear water. The front has tongues, and they crawl."""
    t = m.pos
    tongues = 2.6 * (S.noise(AX * 1.9 + 4, ROW * .8 + .05 * t, .12 * t, 3) - .5) + .35 * np.sin(AX * 9 + ROW * 2.1 + .5 * t)
    return along(FRONT, m.bar) + swell - ROW + tongues


def pool(c, m, light, swell=0.0, note=.5, hot=0.0, flow=1.0):
    """The poison on the ceiling."""
    d = coast(m, swell)
    slow = .16 * np.sin(AX * 2.3 + .9 * ROW - .8 * m.pos * flow) + .10 * np.sin(AX * -4.1 + 1.7 * ROW + .5 * m.pos * flow)
    v = np.where(d > 0, np.minimum(d * .22, .9 + .05 * d) + slow * np.clip(d, 0, 1), 0)
    c += film(v, m, note, hot) * light


def clear(c, m, light, colour=None, fine=1.0):
    """Clear water: thin light that wanders over the strips the poison hasn't reached."""
    if light < .01:
        return
    n = S.noise(AX * 3.1 * fine + .17 * m.pos, ROW * .85 - .11 * m.pos, .3 * m.pos, 8)
    k = np.clip(1 - np.abs(n - .5) * 17, 0, 1) ** 2 * np.clip(.4 - coast(m), 0, 1)
    c += (k * light)[..., None] * (STEEL if colour is None else colour)


def far(at, wide=.95, deep=2.7):
    """How far each light is from a place, in rings."""
    return np.sqrt(((AX - at[0]) / wide) ** 2 + ((ROW - at[1]) / deep) ** 2)


def drop_in(c, m, light=.8, track=KICK, colour=None, at=None, speed=6.0, tau=.2):
    """The kick: something falls in, and the ring runs outward."""
    i, ago = since(track[0], m.pos)
    if 0 <= i and ago < .6:
        where = at or ((0, .5), (.35, 1.2), (-.35, 1.2))[i % 3]
        k = bump(far(where) - speed * ago - .15, .15 + .5 * ago) * exp(-ago / tau) * light * track[1][i]
        c += k[..., None] * (edge(m) if colour is None else colour)


def ends(c, m, light=.8, track=SNARE, colour=None, tau=.085):
    """The snare: steel, both ends of all eight strips at once."""
    k = hit(track, m, tau) * light
    if k > .02:
        c += (k * np.clip((np.abs(AX) - 1 + .10 + .13 * k) * 16, 0, 1))[..., None] * (STEEL * 1.25 if colour is None else colour)


BEAD = [(.45, 3), (-.55, 5), (.7, 6), (-.2, 4), (-.75, 7), (.2, 5), (.6, 4), (-.4, 6), (0, 3), (.78, 5), (-.65, 4), (.3, 7)]


def bead(c, m, light=1.15, colour=None):
    """The strokes between the beats: one bead of mercury that jumps to another place with each, and is smaller when it stays. It stays on the water that is still clear, as long as there is any."""
    i, ago = since(STROKE[0], m.pos)
    if i < 0 or ago > .5:
        return
    x, row = BEAD[i % 12]
    row = min(7, max(row, round(along(FRONT, m.bar)) + (i % 2)))
    k = exp(-ago / .17) * light * (.6 + .4 * STROKE[1][i])
    w = .20 * (.55 + .45 * exp(-ago / .08))
    d = np.abs(AX - x) / w
    c[int(row)] += ((np.clip(1.15 - d, 0, 1) * .45 + bump(AX - x + .3 * w, .025))[0] * k)[:, None] * (STEEL * 1.3 if colour is None else colour)


def runner(c, m, light=1.0):
    """The rise: the bead runs from the booth to the back wall, faster and faster, and leaves a wet line."""
    for a in RISES:
        u = (m.pos - a) / (8 * SIX)
        if 0 <= u < 1.12:
            at = 7.6 * u ** 1.5
            k = np.where(ROW <= at, np.exp((ROW - at) / 1.6), np.clip(1 + (at - ROW) * 1.2, 0, 1)) * (1 - ease(u, 1, 1.12))
            c += (k * light * bump(AX - .55 * sin(2.4 * u), .035 + .05 * u))[..., None] * STEEL * 1.3


def hats(c, m, light=.5, colour=None):
    """The hats: a glint, three lights wide, each time somewhere else."""
    for i, ago, v in zip(*m.recent("hat", .12)):
        r = S.dice(int(i), 2)
        k = light * v * exp(-ago / .045)
        c[int(r[0] * 7.99)] += (k * bump(AX[0] - (r[1] * 1.9 - .95), .018))[:, None] * (edge(m) if colour is None else colour)


# ── the blade ─────────────────────────────────────────────────────────────────────────────
def cut_line(p, many, k, tilt):
    """Across-position of the blade on every strip, for one of its octaves."""
    if many == 4:
        return -1.32 + .62 * k + .62 * p + tilt * (ROW / 3.5 - 1)
    if many == 2:
        return (1 if k else -1) * (.12 + .75 * p) + (tilt if k else -tilt) * (ROW / 3.5 - 1)
    return -.72 + 1.44 * p + tilt * (ROW / 3.5 - 1)


def slice_room(c, m, light=1.0, colour=BLADE, ghosts=5):
    """The strings: a line as thin as a razor through all eight strips. It slides as the bow slides and leans into the slide; what it has just left still gleams."""
    now = blade(m.pos)
    if now is None:
        return
    p, speed, many, ago, left = now
    k = light * float(ease(ago, -.02, .02) * ease(left, 0, .05))
    for g in range(ghosts, -1, -1):
        b = blade(m.pos - .028 * g) if g else now
        if b is None or b[2] != many:
            continue
        tilt = .22 + float(np.clip(b[1], -.5, .5)) * .9
        for o in range(many):
            d = np.abs(AX - cut_line(b[0], many, o, tilt))
            if g:
                c += (np.clip(1.6 - d / .009, 0, 1) * k * .30 * .72 ** g)[..., None] * STEEL
            else:
                c += (np.clip(2.1 - d / .010, 0, 1) * k)[..., None] * colour


def bleed(c, m, light=.8, wide=1.0):
    """Where the blade stood, the cut opens, and closes again over a bar."""
    for a, b, curve, many in STRINGS:
        if a < m.pos < b + 1.6 and curve is not HALF:
            for at in (4.0, 11.4):
                ago = m.pos - a - at * SIX
                if ago > 0:
                    w = (.012 + .05 * (1 - exp(-ago / .5))) * wide
                    k = light * exp(-ago / .8) * float(ease(ago, 0, .12))
                    for o in range(many):
                        c += (k * bump(AX - cut_line(along(curve, at), many, o, .22), w))[..., None] * BLOOD


def tremble(c, m, light=.5):
    """The trembling bow: a handful of hairlines that shiver, sixteen times a second, round the place where the blade will come down."""
    k = bow(m.pos)
    if k < .02:
        return
    t = int(m.pos * 16)
    r = S.dice(900 + t, 6)
    for i in range(6):
        x = (i - 2.5) * .22 + .17 * (r[i] - .5) + .22 * (ROW / 3.5 - 1)
        c += (np.clip(1.5 - np.abs(AX - x) / .010, 0, 1) * k * light * (.35 + .65 * r[(i + 2) % 6]))[..., None] * BLADE


# ── the triangle ──────────────────────────────────────────────────────────────────────────
def vial(r, m, light=.5, swell=0.0, note=.5, hot=0.0):
    """The two long sides: how much poison is in the glass, from the tip up. Its surface is the brightest thing in it, and the bass lifts it."""
    if light < .01:
        return
    level = along(VIAL, m.bar) + swell
    d = level - (1 - TIP) + .012 * np.sin(TRI_X * 14 + 3 * m.pos)
    r.triangle += film(np.where(d > 0, .02 + d * 1.1, 0), m, note, hot) * (light * SIDES)[:, None]


def breath(r, m, light=.8, colour=SKIN):
    """The voice: on the side of the triangle over the screen, as wide as it is loud, soft at its ends, and it leans to where the melody goes."""
    v = m.level("voice")
    if v < .05:
        return
    v = min(1.0, v * (.80 + .35 * m.hit("vocal", .10)))
    p = np.mean([m.pitch(d, "voice.pitch") or 66 for d in (0, .04, .08, .12)])
    x = float(np.clip((p - 66) / 16, -.45, .45))
    w = .10 + .52 * v ** 1.4
    r.triangle += (light * v ** 1.6 * MOUTH * np.exp(-(np.abs(TRI_U - x) / w) ** 2.6))[:, None] * colour


def corners(r, m, light=.9, track=SNARE, colour=None):
    k = hit(track, m, .08) * light
    if k > .02:
        r.triangle += (k * np.clip((np.abs(TRI_U) - 1 + .20 * k + .03) * 14, 0, 1))[:, None] * (STEEL * 1.3 if colour is None else colour)


def razor(r, m, light=1.0, colour=BLADE):
    """The blade on the triangle: one bright point on each side that slides with the bow."""
    b = blade(m.pos)
    if b:
        r.triangle += (light * float(ease(b[4], 0, .05)) * bump(TIP - (.92 - .84 * b[0]), .010) * SIDES)[:, None] * colour


def hanging(r, size, colour, light=1.0):
    """A drop that hangs from the tip of the vial."""
    r.triangle += (light * np.clip((TIP - 1 + size) / .012 + .5, 0, 1) * (.25 + .75 * bump(TIP - 1 + size, .012)))[:, None] * colour


# ── the heads: they only move in the dark ─────────────────────────────────────────────────
PAIRS = ((0, 7), (2, 5), (1, 6), (3, 4))
SPREAD = (58, 24, 42, 10, 50, 32, 64, 18, 38)            # degrees to the side


def whisper(r, m, light=.55, color="red"):
    """The voice again: two spots left and right of the screen, that come and go with it."""
    v = m.level("voice")
    h, y = r.heads, 2.5 + .1 * sin(.7 * m.pos)
    h.aim(slice(9, 11), [(1.75 + .1 * sin(.31 * m.pos), y, -.3), (-1.85 - .1 * sin(.27 * m.pos), y, -.3)])
    h.paint(MID, color)
    h.dim[9:11] = light * float(ease(v, .3, .8))


def thrown(r, ch, colors, light=1.0, tau=.35, pairs=1):
    """A chord: one pair of heads finds a new place on the walls; the other pairs are on their way in the dark."""
    h = r.heads
    for j, pair in enumerate(PAIRS):
        k = ch.n - (ch.n - j) % 4                       # the last chord that was theirs
        mine = ch.n - k < pairs
        n = k if mine and ch.on else k + 4
        for i, side in zip(pair, (-1, 1)):
            h.az[i], h.dip[i] = side * SPREAD[n % 9], 2.0 + 3 * (n % 2)
            h.color[i] = colors[n % len(colors)]
        if k == ch.n and ch.on:
            h.dim[list(pair)] = light * ch.level * (.35 + .65 * exp(-ch.age / tau))
        elif mine and ch.on and k >= 0:                 # the pair before rings on
            h.dim[list(pair)] = light * .8 * exp(-(ch.age + CHORD_T[ch.n] - CHORD_T[k]) / .5)


def heads_blade(r, m, light=1.0, color="white", which=(0, 7)):
    """The strings on the side walls: two small spots that slide with the bow. The lenses look away from the people, or their glare would swallow the thin lines."""
    b = blade(m.pos)
    h = r.heads
    for i in which:
        h.az[i], h.dip[i], h.color[i] = (-1 if i > 3 else 1) * (48 + 20 * (b[0] if b else 1)), 4.5, color
        if b:
            h.dim[i] = light * float(ease(b[3], 0, .04) * ease(b[4], 0, .06))


# ── the scenes ────────────────────────────────────────────────────────────────────────────
def intro(q, m, r):
    """1-8. A black room and the strings. Bars 1, 3, 5, 7 the bow trembles, 2, 4, 6, 8 it slides, and slices the room. From 5 on there is water under it, clear."""
    c = r.ceiling
    tremble(c, m, .42 + .15 * (m.bar > 5))
    slice_room(c, m)
    razor(r, m)
    k = bow(m.pos)
    r.triangle += (k * .5 * MOUTH * (S.dice(int(m.pos * 16), 1014) > .90))[:, None] * BLADE
    heads_blade(r, m, .8 * (m.bar >= 4))
    corners(r, m, .5)
    if m.bar >= 5:
        clear(c, m, .34 * float(ease(m.bar, 5, 6.5)) * (.45 + .55 * m.level("music")))
        ends(c, m, .3)
        hats(c, m, .35, STEEL)


def fallen(q, m, r):
    """9. Silence for 0.42 s, and in it the drop falls. It lands where the voice begins: the first colour in the room."""
    x = six(m)
    if x < 4:
        r.triangle += (bump(TIP - .02 - .98 * (x / 4) ** 2, .02) * SIDES)[:, None] * _edge(48) * .9      # down both sides of the vial, to the tip
        return
    ago = (x - 4) * SIX
    k = bump(far((0, 1.2)) - .9 * ago ** .7, .10 + .10 * ago) * exp(-ago / .55)
    r.ceiling += k[..., None] * BLOOD + (k ** 6)[..., None] * _edge(48) * .5
    ends(r.ceiling, m, .8)
    bead(r.ceiling, m)
    breath(r, m)
    vial(r, m, .5 * float(ease(ago, 0, .6)))
    whisper(r, m)


def verse(q, m, r):
    """10-24, 56-61, 63-70. The bass is the poison working: as long as it sounds the pool glows and stands higher, in its holes only the skin is left. Everything else happens on the
    water that is still clear, and there is less of it in every bar."""
    c, b = r.ceiling, m.level("bassline")
    note = float(np.clip((m.pitch(0, "bassline.pitch") - 24) / 22, 0, 1))
    late = float(ease(m.bar, 55, 58))
    pool(c, m, .16 + (.60 - .02 * late) * b ** 1.3 + .30 * hit(KICK, m, .08), .55 * b, note)
    clear(c, m, .40)
    drop_in(c, m, 1.1)
    ends(c, m, .8)
    bead(c, m)
    runner(c, m)
    hats(c, m, .30)
    bleed(c, m, .9)
    if m.bar % 1 > .2 or b < .3:
        slice_room(c, m)
    vial(r, m, .35 + .5 * b, .07 * b, note)
    corners(r, m, .8)
    breath(r, m)
    razor(r, m)
    whisper(r, m)
    heads_blade(r, m, 1.0)


def held(q, m, r):
    """25, 71. Nothing but a hiss. The vial is black, and a drop hangs from its tip. It grows for a bar and a half, and nothing else in the room moves. When the voice comes in and the bass slides up, it lets go."""
    x = q.bar * 16
    again = m.bar > 50
    colour = _edge(48) if again else BLOOD + .15 * _edge(48)
    if x < 28:
        hanging(r, .035 + .15 * (x / 28) ** 1.5, colour, .9)
        c = r.ceiling
        if again:
            c += (np.clip(coast(m), 0, 1) * bump(coast(m) - .35, .25))[..., None] * edge(m) * .10           # the skin of the pool, asleep
        return
    k = (x - 28) / 4
    r.triangle += (bump(TIP - 1 + 1.0 * k * k, .03) * SIDES)[:, None] * colour
    b = m.level("bassline")
    pool(r.ceiling, m, .75 * b, -2.2 + 2.4 * k, .3 + .6 * k)
    breath(r, m)
    whisper(r, m)


def pearls(q, m, r):
    """27-34, 73-80. The roll of the snare: pearls that run from the booth to the back, twice a bar, one for each stroke; the loud ones are big. Under them the pool climbs with the bass, and
    with every bar more pearls have the skin of the poison."""
    c, b = r.ceiling, m.level("bassline")
    late = m.bar > 60
    u = q.u
    note = float(np.clip((m.pitch(0, "bassline.pitch") - 30) / 26, 0, 1))
    pool(c, m, .32 + .26 * b, .45 * b, note)
    clear(c, m, .12)
    drop_in(c, m, .85)
    i, _ = since(ROLL[0], m.pos)
    for j in range(max(0, i - 7), i + 1):
        ago, big = m.pos - ROLL[0][j], ROLL[1][j]
        if ago > .55:
            continue
        s = round((ROLL[0][j] - when(1)) / SIX) % 16
        row = s % 8
        x = (.16 + .085 * row) if s < 8 else (.76 - .085 * row)
        w = (.055 + .075 * big) * (.75 + .25 * exp(-ago / .06))
        turned = S.dice(400 + s, 1)[0] < (u + .35 * late) * .95
        k = (.20 + .80 * exp(-ago / .05)) * exp(-ago / .20) * (.55 + .55 * big)
        for side in (-1, 1):
            d = np.abs(AX[0] - side * x)
            c[row] *= (1 - .9 * np.clip(2.2 - d / w, 0, 1) * exp(-ago / .16))[:, None]                 # black round it: it lies on the poison, not in it
            c[row] += (k * (np.clip(1.3 - d / w, 0, 1) * .70 + bump(d - .2 * w, .014) * .8))[:, None] * (edge(m) if turned else STEEL * 1.2)
    vial(r, m, .50 + .22 * b, .05 * b, note)
    k = hit(ROLL, m, .05)
    r.triangle += (.8 * k * bump(TIP - (((m.beat * 4) % 16) // 1 % 8) / 8 - .06, .035) * SIDES)[:, None] * STEEL * 1.2
    breath(r, m)
    whisper(r, m)


def octaves(q, m, r):
    """36, 82. No drums, no bass worth the name: only the slide, in four octaves at once. Four blades, side by side, through the whole room, and every wall has one. Then they bleed."""
    c = r.ceiling
    bleed(c, m, .95 if m.bar < 60 else 1.0, 1.0 if m.bar < 60 else 1.7)
    if m.bar > 60:
        pool(c, m, .10 + .25 * m.level("bassline"), 0, .2)
        c *= 1 - .6 * exp(-q.beat / .7)
    slice_room(c, m, ghosts=6)
    razor(r, m)
    b = blade(m.pos)
    if b:
        r.triangle += (.55 * MOUTH * sum(bump(TRI_U + .95 - .5 * k - .45 * b[0], .014) for k in range(4)))[:, None] * BLADE
        h = r.heads
        heads_blade(r, m, .8)
        h.aim(MID, [(x + .5 * (b[0] - .5), 2.45, -.3) for x in (2.2, 1.65, -1.75, -2.4)])
        h.paint(MID, "white")
        h.dim[MID] = float(ease(b[3], .0, .05) * ease(b[4], 0, .1))
    breath(r, m)


def riser(q, m, r):
    """37-38, 83-84. The voice goes up and stays there, and everything that lies on the water starts to rise: from strip to strip toward the booth, more and faster. The last beat pulls it all into one drop at the tip."""
    c, u = r.ceiling, q.u
    late = m.bar > 60
    grip = float(ease(q.beat, 7.0, 7.9))
    swell = 2.6 * u ** 2
    pool(c, m, (.10 + .30 * u * u) * (1 - grip), swell, .3 + .7 * u, .2 * u, 3)
    n = 10 + int(46 * u)
    r1 = S.dice(77 + late, 3, 64)
    speed = 2.0 + 5.0 * r1[2, :n]
    where = (r1[0, :n] * 9 - (q.beat * T.beat_s) * speed * (.6 + 1.6 * u)) % 9 - .8
    x = (r1[1, :n] * 1.9 - .95) * (1 - .9 * grip)
    k = np.zeros((STRIPS, AX.shape[1]), np.float32)
    for row in range(STRIPS):
        near = np.clip(1 - np.abs(where - row) * 1.1, 0, 1)
        for i in np.nonzero(near > .02)[0]:
            k[row] = np.maximum(k[row], near[i] * bump(AX[0] - x[i], .016 + .012 * r1[2, i]))
    c += (k * (.35 + .65 * u) * (1 - .8 * grip))[..., None] * (edge(m) * .6 + STEEL * .5)
    if grip > 0:
        c += (grip * bump(far((0, -.3)), .75 - .45 * grip) * (1 - ease(q.beat, 7.85, 7.98)))[..., None] * (BLOOD + .3 * edge(m))
    drop_in(c, m, 1.0, tau=.4)
    vial(r, m, .35 + .3 * u, (1.05 - along(VIAL, m.bar)) * u * u, .4 + .5 * u, .3 * u)
    breath(r, m, 1.0)
    hanging(r, .06 + .3 * grip, edge(m), grip * (1 - float(ease(q.beat, 7.85, 7.98))))
    r.triangle *= 1 - .75 * grip * (TIP < .55)[:, None]
    whisper(r, m, .8)


def sheet(c, m, ch, light=1.0, hot=0.0, two=False, slow=1.0, back=False):
    """A chord: from where its drop fell the rings run out over the whole ceiling, and as long as it sounds they roll on, slow and heavy. Low notes are violet and wide, high ones hot.
    The first one opens like a splash; at the cut it is gone."""
    if ch.level < .01:
        return
    d = far(ch.at)
    if two:                                                  # from both sides at once
        d = np.minimum(d, far((-ch.at[0], 7 - ch.at[1])))
    a = ch.age
    open_ = d - 8.5 * a - .25
    roll = d * (.92 - .18 * ch.note) + (1 if back else -1) * (.62 * slow * a + .35 * (1 - exp(-a / .12)))
    wave = .5 + .5 * np.cos(TAU * roll + .7 * np.sin(AX * 2.2 + ch.n))
    v = .15 + .95 * (1 - wave) ** 1.2
    c += film(v, m, ch.note, hot) * (np.clip(-open_ * 9, 0, 1) * ch.level * light * (.55 + .70 * wave))[..., None]
    k = (np.clip((wave - .965) * 34, 0, 1) * (open_ < 0) * ch.level)[..., None]                             # each ring has a thin bright skin
    c *= 1 - k
    c += k * edge(m) * light * .95
    c += (np.clip(1 - np.abs(open_) * 6, 0, 1) * exp(-a / .09) * light)[..., None] * edge(m)


def room_of(c, m, ch, light):
    """Drop 1: the clear half of the room doesn't take the colour yet. There the same rings are steel, and thin, on black."""
    d = np.clip(.8 - coast(m, .8), 0, 1)[..., None]
    grey = c.max(2, keepdims=True)
    c += (grey ** 3 * STEEL * light - c) * d


def boom(m, r, bar, long=.3):
    """The first moment of a drop: the only strobe, and short."""
    ago = m.pos - when(bar)
    if 0 <= ago < long:
        r.strobe = True
        on = (ago * 10) % 1 < .5
        r.ceiling *= 1.0 if on else .15
        r.triangle *= 1.0 if on else .15
        if on:
            k = .8 * exp(-ago / .10)
            r.ceiling *= 1 - k
            r.ceiling += edge(m) * k


def drop1(q, m, r):
    """39-52. The drop falls. Every chord is a splash at another place and a sheet of rings that rolls out from there, blood over the booth and steel where the water is still clear. Bars 43 and 44 are one chord:
    one single splash that takes two bars to get across the room, and then sinks."""
    c, ch = r.ceiling, Chord(m)
    long = 43 <= m.bar < 45
    sink = float(ease(m.bar, 44.2, 45)) if long else 0.0
    sheet(c, m, ch, 1.2 - .85 * sink, .15 * (m.bar >= 47), slow=.7 if long else 1.0 + .5 * (m.bar >= 51))
    if long:
        c *= np.clip(1.3 - 1.25 * sink - .12 * ROW * sink, 0, 1)[..., None]
    room_of(c, m, ch, .85)
    drop_in(c, m, 1.4, at=ch.at, speed=6)
    ends(c, m, 1.0)
    hats(c, m, .35)
    if m.bar >= 51:
        arps(c, m, .8 * float(ease(m.bar, 51, 52)))
    drop_triangle(r, m, ch)
    thrown(r, ch, ("red", "red", "magenta"), 1.0)
    whisper(r, m, .7)
    boom(m, r, 39)


def drop_triangle(r, m, ch, hot=0.0):
    b = m.level("bassline")
    vial(r, m, .66 + .17 * ch.level, .16 * ch.level * exp(-ch.age / .18) + .03 * sin(9 * m.pos) * b, ch.note, hot)
    corners(r, m, 1.0)
    breath(r, m, .62)


def arps(c, m, light):
    """52: the chord comes apart into quick notes: glints that run outward."""
    s = int(m.beat * 4)
    for j in range(5):
        ago = (m.beat * 4 - s + j) * SIX
        row, x = (s - j) * 3 % 8, ((s - j) * 5 % 16) / 16
        for side in (-1, 1):
            c[row] += (light * exp(-ago / .10) * bump(AX[0] - side * x, .03))[:, None] * edge(m)


def zaps(q, m, r):
    """54. Four zaps that shoot upward, and a crash: four strokes from the back to the booth, each one an arrow of acid into the vial."""
    c = r.ceiling
    pool(c, m, .10 + .45 * m.level("bassline"), 0, .8)
    drop_in(c, m, 1.0)
    x = six(m)
    for i, (a, b) in enumerate(ZAPS):
        u = (m.pos - a) / (b - a)
        if 0 <= u < 1.15:
            at = 7.5 - 8.5 * u
            k = np.where(ROW >= at, np.exp((at - ROW) / 1.3), np.clip(1 - (at - ROW) * .9, 0, 1)) * (1 - ease(u, 1, 1.15))
            side = (-.45, .45, -.2, .2)[i]
            c += (k * bump(AX - side * (1 - .8 * u), .05 + .10 * (1 - u)))[..., None] * edge(m)
            r.triangle += (bump(TIP - 1 + u, .05) * SIDES * (TRI_U * side > 0))[:, None] * edge(m)
    if x > 11:
        ends(c, m, .8)
        k = float(ease(x, 11, 15.5))
        c += (k * .5 * (S.dice(int(m.pos * 14), 8, 200) > .94 - .05 * k))[..., None] * STEEL
    vial(r, m, .4)


def again(q, m, r):
    """55. A boom, and only the voice; the pool has come to rest a good deal further."""
    ago = m.pos - when(55)
    b = exp(-ago / .5)
    pool(r.ceiling, m, .10 + .75 * b, .8 * b, .1)
    drop_in(r.ceiling, m, 1.0, tau=.5, speed=3)
    clear(r.ceiling, m, .3 * float(ease(q.u, .2, .8)))
    ends(r.ceiling, m, .8)
    bead(r.ceiling, m)
    vial(r, m, .3 + .5 * b, .1 * b, .2)
    corners(r, m, .8)
    breath(r, m)
    whisper(r, m)


def four(q, m, r):
    """62. Four blows without a voice: four times the pool jumps a strip further, and doesn't go back."""
    c, x = r.ceiling, six(m)
    n, ago = int(x // 4), (x % 4) * SIX
    pool(c, m, .05 + .90 * exp(-ago / .14), -.9 + .4 * n + .9 * exp(-ago / .14), .1 + .2 * n)
    drop_in(c, m, 1.0, at=((-.7, 2), (.7, 3), (-.5, 4.5), (.5, 6))[n], speed=6)
    clear(c, m, .06)
    vial(r, m, .3 + .6 * exp(-ago / .16), .15 * exp(-ago / .12))
    pair = PAIRS[n]
    for i, side in zip(pair, (-1, 1)):
        r.heads.az[i], r.heads.dip[i], r.heads.color[i] = side * SPREAD[n], 4, "red"
    r.heads.dim[list(pair)] = exp(-ago / .16)
    if q.u > .9:
        r.heads.dim[:] = 0


def drop2(q, m, r):
    """85-96. No clear water left. Each chord falls in at two places at once, its skin is nearly acid, and where the bass beats in triplets (89) the rings shiver twelve times a bar."""
    c, ch = r.ceiling, Chord(m)
    i, ago = since(WOBBLE, m.pos)
    shiver = 89.2 < m.bar < 90.5
    sheet(c, m, ch, 1.0, .30 + .15 * (m.bar >= 91), two=True, slow=1.15, back=shiver and i % 2 == 1)
    if shiver and ago < .3:                                  # every beat of the wobble throws the light over to the other half of the strips; the room stays as bright as it is
        full = float(c.sum())
        c *= 1 + (.35 + .6 * exp(-ago / .09)) * np.sign(np.sin(AX * 4 + ROW * pi * .5 + .8 + i * pi))[..., None]
        c *= min(1.6, full / max(1e-3, float(c.sum())))
    if 87 <= m.bar < 87.5:
        pings(c, m, r)
    drop_in(c, m, 1.4, at=ch.at, speed=6)
    ends(c, m, 1.1)
    hats(c, m, .45)
    drop_triangle(r, m, ch, .3)
    thrown(r, ch, ("red", "magenta", "red", "yellow"), 1.0, pairs=2)
    whisper(r, m, .7)
    boom(m, r, 85)


def pings(c, m, r):
    """87: two small, high, odd sounds in the gap, where the first drop had a hole: two drops of acid, alone."""
    for s, x, row in ((4.2, -.5, 2), (6.0, .5, 4)):
        ago = m.pos - when(87, s)
        if 0 <= ago < .35:
            c += (bump(far((x, row), .5, 1.2) - 2.4 * ago, .10 + .2 * ago) * exp(-ago / .10))[..., None] * edge(m)


HANG = [(97, .5), (98.15, .5), (98.35, .30), (98.5, .72), (99.02, 1.35), (100.35, .30), (100.5, 1.0), (102, 1.0)]
TUNE = [(0, .5), (2, .75), (4, .5), (6, .75), (8, .5), (12, .75)]              # bar 102, by sixteenths


def hang(q, m, r):
    """97-102. We are under the surface now, and everything hangs. One long swell of light, as far down the room as the bass is high: it sinks, climbs, and takes a bar and a half to fall. Above it
    the light on the water comes back, but it is acid now, and there is more and more of it. In 102 the bass plays six notes: six steps to the next drop."""
    c, b = r.ceiling, m.level("bassline")
    if m.bar < 102:
        h = along(HANG, m.bar)
    else:
        h = [v for s, v in TUNE if s <= six(m) + .01][-1]
    at = 7.2 * h / 1.4
    d = np.abs(ROW - at + .5 * np.sin(AX * 2.1 + .8 * m.pos)) / 2.3
    v = .05 + .8 * d
    grow = float(ease(m.bar, 98.5, 102.5))
    start = exp(-q.beat / 2.2)
    c += film(v, m, h * .8, .25 + .35 * grow) * (np.clip(1.25 - d, 0, 1) * (.25 + .75 * b) * (.75 + .25 * start))[..., None]
    n = S.noise(AX * 2.7 + .3 * m.pos, ROW * .8 - .5 * m.pos, .5 * m.pos, 8)
    c += (np.clip(1 - np.abs(n - .5) * (15 - 6 * grow), 0, 1) ** 2 * (.12 + .75 * grow * m.level("music")))[..., None] * edge(m)
    drop_in(c, m, 1.2, speed=3.2, tau=.5)                    # the blow at 99 comes when the bass is highest
    if m.bar >= 102:
        s, ago = max((s, six(m) - s) for s, _ in TUNE if s <= six(m) + .01)
        c += (bump(ROW - at, .5) * exp(-ago * SIX / .10))[..., None] * edge(m) * .8
    vial(r, m, .35 + .5 * b, .04 * sin(2 * m.pos), h * .8, .3)
    breath(r, m, 1.1)
    h_ = r.heads
    for i in range(8):                                       # slow, wide, two reds and two yellows
        h_.az[i], h_.dip[i] = (i - 3.5) * 15 + 9 * sin(.35 * m.pos + i), 3.5
        h_.color[i] = "red" if i in (1, 3, 4, 6) else "yellow"
    lit = float(ease(m.bar, 98, 99) * (1 - ease(m.bar, 101.9, 102)))
    h_.dim[[1, 3, 4, 6]] = .55 * lit * b
    h_.dim[[0, 2, 5, 7]] = .5 * lit * float(ease(m.bar, 100, 101.5))
    whisper(r, m, .8)


def drop3(q, m, r):
    """103-110. A chord on every beat now, and the acid goes deep into it. At 107 the bass dives in from far above; at 110 it stops, and one boom is left, that rolls up to the next bar line."""
    c, ch = r.ceiling, Chord(m)
    sheet(c, m, ch, 1.05, .55, two=ch.n % 2 == 0, slow=1.5)
    if 107 <= m.bar < 107.5:
        x = (m.bar - 107) * 16
        at = 7.5 * (1 - (1 - min(1, x / 4)) ** 2.5)
        c *= np.clip(1.2 - np.abs(ROW - at) * .25, .25, 1.2)[..., None]
    drop_in(c, m, 1.4, at=ch.at, speed=7)
    ends(c, m, 1.2)
    hats(c, m, .45)
    drop_triangle(r, m, ch, .55)
    thrown(r, ch, ("red", "yellow", "magenta", "yellow"), 1.0, pairs=2)
    whisper(r, m, .7)
    boom(m, r, 103)
    if m.bar >= 110.45:                                      # the floor is gone: only rings of skin; then the boom, and it all runs back to the booth
        x = (m.bar - 110) * 16
        c *= .35
        r.heads.dim[BOOTH] *= .3
        if x >= 12:
            u = (x - 12) / 4
            c *= 1 - .8 * u
            c += (bump(ROW - 7.5 * (1 - u) ** 1.3, 1.0) * (.5 + .5 * u))[..., None] * (BLOOD + (VENOM - BLOOD) * u)


@lru_cache(8)
def _turned(n):
    """The same poison, turned inside out: blood at its skin, a dark seam, and in the depth, where it was black, acid that shines. n: the bass note, 0..7."""
    hot = BLOOD + rgb(.12, .05, 0) * (n / 7)
    stops = [(0, 0 * hot), (.08, WINE), (.20, hot), (.42, hot), (.50, WINE * .6), (.55, VENOM * .35), (.64, VENOM), (.86, rgb(.80, 1, 0)), (1.0, rgb(.88, 1, .06))]
    x = np.linspace(0, 1, 400)
    return np.stack([np.interp(x, [s[0] for s in stops], [s[1][k] for s in stops]) for k in range(3)], 1).astype(np.float32)


def turned_film(v, note):
    return _turned(round(7 * min(1, max(0, note))))[(np.clip(v, 0, 1) * 399).astype(np.int32)]


LAST = {111: 1.0, 112: .15, 113: 0.0, 114: 0.0, 115: 1.0, 116: .15}


def inhale(m):
    """From 111 on nothing is held any more, everything breathes: dark just before the beat, and right behind the drum the light comes."""
    u = m.beat % 1
    return float((.25 * ease(u, .02, .12) + .75 * ease(u, .10, .24)) * (1 - ease(u, .84, .98)))


def turned(q, m, r):
    """111-116. Everything has turned. The room is full of light and what moves in it is dark: rings that come in from the walls and close over the booth, one for every beat, and with every one the whole
    room breathes in. The strings come back at half speed, two blades that open and close, and they are acid too."""
    c, u, n = r.ceiling, m.beat % 1, int(m.beat)
    air = inhale(m)
    note = LAST[min(116, int(m.bar))]
    d = far((0, .2), 1.05, 2.5)
    roll = d * .55 + .5 * (n % 2) + .42 * float(ease(u, 0, .9)) + .06 * np.sin(AX * 3 + n * 1.7)       # inward, and it rests at the end of each beat
    wave = .5 + .5 * np.cos(TAU * roll)
    c += turned_film(.12 + (.60 + .30 * air) * wave * (.55 + .45 * air) + .12 * air, note) * (.10 + .95 * air)
    dark = bump(d - 3.0 * (1 - u) - .1, .22)                 # the black drop on its way in
    c *= (1 - .9 * dark)[..., None]
    ends(c, m, 1.1, colour=VENOM)
    drop_in(c, m, 1.4, speed=9, colour=VENOM, tau=.08)
    b = blade(m.pos)
    if b:
        c *= .72
        slice_room(c, m, 1.0, rgb(.93, 1, .45), 3)
        razor(r, m, 1.0, rgb(.93, 1, .45))
    r.triangle += turned_film(.25 + .7 * air * (.5 + .5 * np.cos(TAU * (TIP * 1.5 - u + .5 * (n % 2)))), note) * ((.30 + .70 * air) * SIDES)[:, None]
    corners(r, m, .45, colour=VENOM)
    breath(r, m, .6)
    h = r.heads
    half = n % 2
    for i in range(8):
        h.az[i], h.dip[i] = (i - 3.5) * (19 if (n // 8) % 2 else 15), 3 + 2 * (i % 2)
        h.color[i] = "yellow" if i % 2 else "red"
        h.dim[i] = air * (i % 2 == half) * (i not in (3, 4))              # those two would blind whoever looks at the screen
    h.aim(MID, [(x, 2.45, -.3) for x in (2.3, 1.7, -1.8, -2.4)])
    h.paint(MID, "yellow")
    h.dim[MID] = .9 * air
    boom(m, r, 111, .4)


def drained(q, m, r):
    """117-118. The drums are gone. Eight beats, eight strips: from the back wall on they go out one after another, and what was in them rises into the vial. Then only the voice, the drop at the tip, and nothing."""
    c, u, n = r.ceiling, m.beat % 1, q.beat
    air = inhale(m)
    left = 8 - n
    here = np.clip(left - ROW, 0, 1)
    wave = .5 + .5 * np.cos(TAU * (.12 * ROW + .5 * AX * AX + .25 * n))
    if m.bar < 119:
        c += turned_film(.10 + .55 * wave * (.4 + .6 * air), .5) * (here * (.12 + .75 * air) * (1 - .3 * n / 8))[..., None]
        going = np.clip(1 - np.abs(left - ROW - .5) * 2, 0, 1)
        c += (going * bump(np.abs(AX) - .9 * (1 - u), .05) * (1 - u))[..., None] * VENOM
        d = (1 - n / 8) * 1.05 - TIP
        r.triangle += film(np.where(d > 0, .03 + .9 * d, 0), m, .5, .6) * ((.55 + .12 * air) * SIDES)[:, None]
    breath(r, m, .5)
    if m.bar < 119.12 and n > 6:
        hanging(r, .05, VENOM, .9 * (1 - float(ease(m.bar, 119, 119.12))))
    whisper(r, m, .7)


def with_screen(scene):
    """Every scene has its other half in toxic_screen.py, under the same clock."""
    def both(q, m, r):
        if len(r.want) > 1 or "screen" not in r.want:
            scene(q, m, r)
        if "screen" in r.want:
            from . import toxic_screen as screen
            screen.SCENES[scene](q, m, r.screen)
        r.strobe = r.strobe or any(a <= m.pos < b for a, b in STUTTER)
        k = hush(m)
        if k < 1:
            r.ceiling *= k
            r.triangle *= k
            r.heads.dim *= k
            if r.screen is not None:
                r.screen *= k
    return both


SCENES = [(bar, with_screen(scene)) for bar, scene in [
    (0, intro),              # 0:00     the blade, alone in a black room
    (9, fallen),             # 0:13.6   silence: one drop falls. Then the voice
    (10, verse),             # 0:15.3   the poison at the booth, clear water behind it
    (25, held),              # 0:40.7   a drop hangs from the vial, and nothing moves
    (27, pearls),            # 0:44.0   pearls run over the strips, one for each stroke of the roll
    (35, verse),             # 0:57.6   a bar of the verse
    (36, octaves),           # 0:59.2   four blades
    (37, riser),             # 1:00.9   it rises, all into one drop
    (39, drop1),             # 1:04.3   DROP 1: a splash for every chord, half the room blood, half steel
    (53, verse),             # 1:28.0   a bar of the verse
    (54, zaps),              # 1:29.7   four zaps into the vial
    (55, again),             # 1:31.4   a boom, the voice
    (56, verse),             # 1:33.1   the verse again, and less clear water
    (62, four),              # 1:43.2   four blows
    (63, verse),             # 1:44.9
    (71, held),              # 1:58.4   the drop is acid now
    (73, pearls),            # 2:01.8
    (81, verse),             # 2:15.3
    (82, octaves),           # 2:17.0   four blades, and they bleed more
    (83, riser),             # 2:18.7
    (85, drop2),             # 2:22.1   DROP 2: no clear water left
    (97, hang),              # 2:42.3   under the surface
    (103, drop3),            # 2:52.5   DROP 3: a chord on every beat
    (111, turned),           # 3:06.0   everything has turned
    (117, drained),          # 3:16.2   eight beats, eight strips
]]
