"""it's murph, "Down Low - YDG Remix": down, where no light comes, something is waiting for a grain of it.

THE GRAIN    One grain of the last daylight, amber. It falls through the leaves, through the floor of the forest, past stones and roots, and lies at the bottom,
             alone. It is the voice, all night, and what the snare throws: spores, as warm as the grain they came from.
THE GROWTH   What it wakes: roots and threads that carry every bass note as light, and caps of mushrooms as large as a room, seen from below, whose gills open and
             close. It shines from within, green when the bass is high, blue when it is low.
DOWN         The bass is a place. A high note is near: over the booth, the top of the picture. A low one is far: at the back wall, deep down. The fourth bar of each
             phrase has the lowest note of the song, and there the light goes, down the walls, down the screen, and the room is dark above it.
The first drop shows the ground alive; the break is the forest at night, breathing; and in the last drop what we have seen has grown into a cathedral.

WHO IS WHO
    bass      where the light is (Deep), and its colour: 40 leaf green, 37 and 35 emerald, 30 blue, 28 a blue that is nearly violet
    kick      the gills snap open; on the ceiling a front that runs from the middle to both side walls, and the heads on the walls take it over
    snare     spores: a cloud of amber that bursts and then drifts for two beats
    voice     the grain: amber over the screen (the front side of the triangle), a warm patch on the ceiling
    chords    how far the gills stand open (gate): once a beat in 43, 44 and 91-98, twice as fast in 45-50, and in 99, 100, 103, 104 like a mouth
    hats      the thin threads and the brims light up for a blink, and points of cold light on the ceiling: on 2 and 4 of the drops

THE SCORE, read off the pictures (bar:sixteenth; a bar is 1.655 s)
    1-16      a chord behind a wall; the voice from 8:8; a soft bass (42, 40) in 5-8 and 13-16
    17-24     a sustained bass under it all (35, from 21 on 30, from 23 on 28), at 23:14 it begins to slide up
    25        a hit, the bass sinks away.  26, 27, 28 one kick each and nothing under it, 28:8 and 10 two more.  29, 30 eighths, 31 sixteenths
    32-34     everything has fallen away; from 32:9 a tone comes gliding up, it stands from 33 on, 34:6 a turn; from 34:12 NOTHING below, a breath of voice
    35-42     DROP 1. 35 | 35 37 40 | 30 | 28: up two steps, and then down, and further down. 38:12 the bass stops; 42:8 as well
    43-50     the same line, the chord over it opens and closes; 50 has no kick, 50:8 no bass
    51        one hit that dies away.  53-58 chord and voice.  59-65 a bass that breathes once a beat.  65:14 it slides up
    67-82     the bass is held and warm, voice; filtered kicks from 75 on; 81:12 it slides up
    83-90     like 25-32, but 90 is a whole bar without a bottom
    91-106    DROP 2, like 35-50, with a chopped chord; 99, 100, 103 and 104 the sound opens and closes like a mouth; 106:8 no bass
    107       the last hit; it rings until 111
"""
from __future__ import annotations

from math import cos, exp, pi, sin

import numpy as np

from .. import screen as S
from ..room import LEDS, MID, STRIPS, TRI_RING, TRI_SIDE, TRI_TIP, TRI_X, U
from .tune import Tune

ABOUT = "One grain of daylight falls through the leaves and down into the earth, and wakes what lives there: roots that carry every bass note as light, and mushrooms as high as a cathedral. When the bass goes down, the light goes down."
SCREEN = True

T = Tune("down_low")
SIX = T.bar_s / 16
TAU = 2 * pi

# ── colours ───────────────────────────────────────────────────────────────────────────────
rgb = lambda *c: np.array(c, np.float32)  # noqa: E731
LEAF, EMERALD, AZURE, ABYSS = rgb(.16, 1, .10), rgb(0, .92, .36), rgb(0, .36, 1), rgb(.13, .06, 1)
MINT = rgb(.62, 1, .80)
AMBER, GOLD, CREAM = rgb(1, .38, .02), rgb(1, .60, .12), rgb(1, .86, .55)


def table(*stops):
    """(place, colour) ... from 0 to 1 as 512 colours."""
    x = np.linspace(0, 1, 512)
    return np.stack([np.interp(x, [s[0] for s in stops], [s[1][k] for s in stops]) for k in range(3)], 1).astype(np.float32)


# light from within, dark to blazing. What is faint is always bluer than what is bright, as in everything that shines by itself
GLOW = np.stack([
    table((0, rgb(0, 0, 0)), (.16, rgb(0, .045, .030)), (.42, rgb(.010, .33, .10)), (.70, LEAF * .95), (.88, rgb(.44, 1, .34)), (1, rgb(.86, 1, .74))),
    table((0, rgb(0, 0, 0)), (.16, rgb(0, .030, .045)), (.42, rgb(0, .26, .19)), (.70, EMERALD), (.88, rgb(.30, 1, .64)), (1, rgb(.80, 1, .90))),
    table((0, rgb(0, 0, 0)), (.16, rgb(.002, .012, .070)), (.42, rgb(0, .10, .42)), (.70, AZURE), (.88, rgb(.12, .74, 1)), (1, rgb(.74, .96, 1))),
    table((0, rgb(0, 0, 0)), (.16, rgb(.010, .004, .080)), (.42, rgb(.040, .020, .46)), (.70, ABYSS), (.88, rgb(.24, .34, 1)), (1, rgb(.74, .80, 1)))])
SUN = table((0, rgb(0, 0, 0)), (.16, rgb(.050, .009, 0)), (.42, rgb(.40, .105, .002)), (.70, AMBER), (.88, GOLD), (1, CREAM))
DAY = table((0, rgb(0, 0, 0)), (.18, rgb(.010, .045, .004)), (.45, rgb(.075, .28, .012)), (.72, rgb(.42, .76, .05)), (.90, rgb(.95, .84, .26)), (1, rgb(1, .92, .62)))
EARTH = table((0, rgb(0, 0, 0)), (.20, rgb(.040, .012, .002)), (.50, rgb(.26, .090, .012)), (.80, rgb(.86, .38, .06)), (1, rgb(1, .74, .34)))


FULL = .80                                               # as bright as a colour gets without turning pale: what goes over it is for impacts


def paint(v, colours):
    return colours.take((np.clip(v, 0, 1) * 511).astype(np.int32), 0)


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
    17,25-27,32,51,83-85,90,107               X...............
    28,86                                     X.......X.x.....
    29,30,87,88                               X.X.X.X.X.X.X.X.
    31,89                                     XxXxXxXxXxXxXxXx
    35,38,41,42,43,48,94,97,98,99,104         X...............
    36,44,46,92,100,102                       X.....X.........
    37,40,45,47,49,93,96,101,103,105          X.........X.....
    39,95                                     X.....X...X.....
    91                                        X...............
""")
SNARE = score("""
    35-41,43-49,91-97,99-105                  ........X.......
""")
CLAP = score("""
    38,94                                     ............x...
    96                                        ............x...
""")                                                     # where the drums hit once more before the bar is over
HAT = score("""
    22,23                                     ....x...x...x...
    24,25                                     x...x...x...x...
    26,27,84-86                               X...x...x...x...
    28                                        X...x...x.....x.
    35-41                                     ....X.......X...
    42                                        ....X.x...x.....
    43-49,91-97,99-105                        ..x.X.x...x.X.x.
    98                                        ..x.X.x.........
    50,106                                    xxxxxxxxxxxxxxxx
""")
CHORD = score("""
    1,3,5,7,9,11,13,15                        X...............
    2,4,6,10,12,14,16                         ..........x.....
    8                                         ............X...
    18-24,52-58,60-65,68-81                   X.....x.........
""")                                                     # where the chord is struck again, very softly
CHOP = score("""
    24-28,82-86                               ..X...X...X...X.
    32                                        ....x...X..x...x
    34                                        .........X......
    89                                        .............X.X
""")                                                     # the voice, cut into pieces: always between the beats
PLUCK = score("""
    51                                        ..x........x..x.
    52                                        ........x.X...X.
    53                                        ..x....x......x.
    54                                        ..x.....X.x.X.X.
    55                                        ..X.......X...X.
    56-58                                     .......X..X...X.
""")                                                     # what still sounds when the bass has gone
HOLE = (when(34, 12.1), when(35))                        # nothing below, a breath of voice above
HOLES = [HOLE]

# the bass by hand: bar -> [(from, to, MIDI)]
_low = {35: [(0, 16, 35)], 36: [(0, 2, 35), (2, 6, 37), (6, 16, 40)], 37: [(0, 16, 30)], 38: [(0, 12, 28)], 39: [(0, 16, 35)], 40: [(0, 2, 35), (2, 6, 37), (6, 16, 40)], 41: [(0, 16, 30)],
        42: [(0, 8, 28)], 43: [(0, 16, 35)], 44: [(0, 4, 37), (4, 16, 40)], 45: [(0, 16, 30)], 46: [(0, 16, 28)], 47: [(0, 16, 35)], 48: [(0, 2, 35), (2, 6, 37), (6, 16, 40)], 49: [(0, 16, 30)], 50: [(0, 8, 28)]}
BASS = _low | {b + 56: n for b, n in _low.items()} | {94: [(0, 16, 28)], 96: [(0, 6, 37), (6, 16, 40)], 100: [(0, 6, 37), (6, 16, 40)], 104: [(0, 2, 35), (2, 8, 37), (8, 16, 40)]}
BASS |= {b: [(0, 16, 35)] for b in (*range(17, 21), *range(59, 63), *range(67, 71), *range(75, 79))} | {b: [(0, 16, 30)] for b in (21, 22, 63, 64)} | {b: [(0, 16, 28)] for b in (23, 65, 74)}
BASS |= {b: [(0, 8.2, 35), (8.2, 12, 34), (12, 16, 33)] for b in (70, 78)} | {b: [(0, 12.4, 30), (12.4, 16, 33)] for b in (71, 73, 79)} | {b: [(0, 12.8, 28), (12.8, 16, 33)] for b in (72, 80)}
BASS |= {5: [(1, 16, 42)], 6: [(0, 16, 42)], 7: [(2, 16, 40)], 8: [(2, 16, 40)], 13: [(4, 16, 42)], 14: [(0, 16, 42)], 15: [(3, 15, 40)], 16: [(1, 16, 40)], 24: [(0, 16, 28)], 66: [(0, 16, 28)], 81: [(0, 16, 30)], 82: [(0, 6, 30)],
         33: [(0, 16, 35)], 34: [(0, 5, 37), (5, 8.5, 44), (8.5, 12, 40)]}
NOTES = [(when(b, a), when(b, c), n) for b in sorted(BASS) for a, c, n in BASS[b]]
NOTE_T = np.array([n[0] for n in NOTES])
DEPTH = [(28, 1.0), (30, .70), (33, .50), (34, .42), (35, .36), (37, .19), (40, .04), (44, 0)]      # a note, and how far down it is
LOWEST = (38, 42, 46, 50, 94, 98, 102, 106)              # the bars it all goes down to

# the chord over the drops, and how fast it opens and closes, in sixteenths
GATE = {43: 4, 44: 4, 45: 2, 46: 2, 47: 2, 48: 2, 49: 2, 50: 2} | {b: 4 for b in range(91, 99)} | {101: 2, 102: 2, 105: 2, 106: 2}


def since(track, pos):
    """(number, seconds ago) of the last of these times; (-1, 99) before the first."""
    i = int(np.searchsorted(track, pos + 1e-4, "right")) - 1
    return (i, float(pos - track[i])) if i >= 0 else (-1, 99.0)


def hit(track, m, tau=.12):
    i, ago = since(track[0], m.pos)
    return float(track[1][i]) * exp(-ago / tau) if i >= 0 else 0.0


BEATS = np.unique(np.round(np.concatenate([KICK[0], SNARE[0], HAT[0], NOTE_T]), 2))


def pace(m):
    """How far the light has run in the roots: one step with every stroke of the drums and every new note, and then nearly a rest. So what runs there is this song's rhythm, not a flow of its own."""
    i, ago = since(BEATS, m.pos)
    return i + 1 - exp(-ago / .045) + .5 * m.pos


def hush(m):
    """0 in a hole of the sound, else 1."""
    return min((1.0 - float(ease(m.pos - a, -.02, .02) * ease(b - m.pos, -.010, .003)) for a, b in HOLES), default=1.0)


def gate(m):
    """How far the sound over the bass stands open, 0..1."""
    b, x = int(m.bar), six(m)
    if b in (99, 100, 103, 104):                                       # like a mouth: the measured loudness itself
        return float(ease(m.level("mid"), .55, .97) if b < 101 else ease(m.level("mid"), .46, .84))
    if b not in GATE:
        return .75
    n = GATE[b]
    return sin(pi * ((x + .15) % n) / n) ** 2


class Deep:
    """The bass now: how loud (on), how far down (y: 0 at the top and over the booth .. 1 at the bottom and the back wall; it falls like something heavy), and what of it is new (hit)."""

    def __init__(self, m):
        i, ago = since(NOTE_T, m.pos)
        self.n, self.ago, self.on, self.y, self.note, self.fall = i, ago, 0.0, .36, 35, 0.0
        if i < 0:
            return
        a, b, note = NOTES[i]
        tied = i > 0 and a - NOTES[i - 1][1] < .02           # one note slides into the next: the light doesn't let go in between
        held = i + 1 < len(NOTES) and NOTES[i + 1][0] - b < .02
        self.on = (1.0 if tied else float(ease(ago, -.004, .03))) * (1.0 if held else float(ease(b - m.pos, -.05, .02))) if ago < b - a + .06 else 0.0
        at = lambda n: along(DEPTH, n)  # noqa: E731
        new = at(note)
        was = at(NOTES[i - 1][2]) if i and a - NOTES[i - 1][1] < .5 else new             # after a silence it is simply there
        k = 1 - exp(-11 * ago) * cos(7 * ago)                # it goes a little too far and comes back
        self.note, self.y, self.fall = note, was + (new - was) * k, (new - was) * exp(-ago / .16)

    @property
    def colour(self):
        """The table of colours for this depth, between two of GLOW."""
        x = float(np.clip(self.y * 3.0, 0, 3))
        k = min(2, int(x))
        return GLOW[k] + (GLOW[k + 1] - GLOW[k]) * np.float32(x - k)


def night_colour(m):
    """In the wood the bass is only a shade: emerald, and blue-green where it goes down."""
    x = .75 * float(np.clip((Deep(m).y - .36) / .5, 0, 1)) if m.bar >= 58.9 else 0.0
    return GLOW[1] + (GLOW[2] - GLOW[1]) * np.float32(x)


def breath(m):
    """The voice, as the grain has it: 0..1."""
    v = m.level("voice")
    return 0.0 if v < .08 else min(1.0, v ** 1.5 * (.36 + .72 * m.hit("vocal", .13)))


def calm(m):
    """The same, but slower: whole surfaces must not flicker with every syllable."""
    return min(1.0, 1.05 * float(np.mean([m.level("voice", .05 * k) for k in range(9)])) ** 1.5)


# what the screen and the room share ───────────────────────────────────────────────────────
CLIMB = [(36, 10, 16), (38, 12, 16), (40, 14, 16), (42, 8, 16), (46, 10, 16), (92, 10, 16), (94, 12, 16), (98, 8, 16), (102, 9, 16),
         (20, 13, 27), (68, 10, 24), (71, 12, 24), (78, 11, 23)]                    # where the voice goes up: in the drops while the bass goes down, and in the quiet parts on its own
SOFT = score("""
    75-81                                     X.x.X.x.X.x.X.x.
""")                                                     # kicks behind a wall, in the last bars of the break
FOLD = lambda m: 6 if m.bar < 103 else 10  # noqa: E731     so many mirrors has the kaleidoscope of the last drop
PAN = lambda m: sin(.055 * (m.pos - 90))  # noqa: E731      how far to the side we have gone in the wood


def _drops(first, last, steps):
    """Seconds and pixels of what the kicks do on the way down."""
    t, v = KICK
    at = (t >= when(first) - .01) & (t < when(last) - .01)
    return t[at], np.array([along(steps, T.at(x).bar) for x in t[at]]) * v[at] ** .5


FIRST = [since(KICK[0], when(b) + .01)[0] for b in (29, 87)]         # the kicks that begin the eighths
FALLS = {1: _drops(25, 33, [(25, 330), (25.9, 330), (26, 150), (28.4, 150), (28.45, 80), (29, 54), (30.9, 62), (31, 60), (32, 150)]),
         2: _drops(83, 91, [(83, 330), (83.9, 330), (84, 150), (86.4, 150), (86.45, 80), (87, 54), (88.9, 62), (89, 60), (90, 170)])}


def depth(which, t):
    """How far down we have come, in pixels of the screen. Every kick is one drop; before the first ones we sink."""
    at, step = FALLS[which]
    d = float((step * ease(t - at, -.004, .30 if t < when(29 if which == 1 else 87) else .20) ** .6).sum())
    if which == 1:
        a = max(0.0, t - when(17))
        d += 9 * a + 1.05 * min(a, 11) ** 2 + 60 * float(ease(t, when(21), when(21) + .7)) + 90 * float(ease(t, when(23), when(23) + .7)) - 170 * float(ease(t, when(23, 13), when(25)))
        return d + 26 * max(0.0, t - when(25))
    return d + 40 * max(0.0, t - when(83)) + 250


# ── who does what on the ceiling ──────────────────────────────────────────────────────────
def noise(x, y, z, seed):
    return S.noise(np.asarray(x, np.float32), np.asarray(y, np.float32), z, seed)


def _veins():
    """Roots overhead: ten that run from the booth to the back wall, and from each, on every strip, one that leaves it to the side. For each light: how much of it is root, how far along, which one."""
    r = S.dice(4100, 6, 10)
    core, s, own = np.zeros((3, STRIPS, LEDS), np.float32)
    for k in range(10):
        x = (k + .5) / 5 - 1 + .10 * np.sin(.75 * ROW + TAU * r[0, k]) + .05 * np.sin(1.9 * ROW + TAU * r[1, k])
        side = np.where(np.sin(ROW * 2.4 + 9 * r[2, k]) > 0, 1, -1)
        long = .10 + .22 * (.5 + .5 * np.sin(ROW * 3.7 + 17 * r[3, k]))
        d = (AX - x) * side
        v = np.maximum(bump(AX - x, .018 + .022 * r[4, k]), np.where((d > 0) & (d < long), .60 * np.sqrt(np.maximum(0, 1 - d / long)), 0))
        on = v > core
        core, s, own = np.where(on, v, core), np.where(on, ROW + 4 * np.abs(AX - x), s), np.where(on, r[5, k], own)
    return core.astype(np.float32), s.astype(np.float32), own.astype(np.float32)


VEIN, VEIN_S, VEIN_OWN = _veins()
FAN = np.arctan2(AX * 3.6, ROW + 1.3).astype(np.float32) / pi + .5              # the ceiling as one cap, its stem is the booth: 0 .. 1 from side to side
FAR = np.sqrt((AX * 3.6) ** 2 + (ROW + 1.3) ** 2).astype(np.float32)            # and how far from the stem


def place(d, wide=2.3, least=.05):
    """Where the bass is: over the booth when it is high, at the back wall when it is low. The lowest note has only the last rows."""
    w = wide - .9 * float(ease(d.y, .72, 1.0))
    return least * (1 - float(ease(d.y, .7, .95))) + np.exp(-((ROW - .6 - 6.4 * d.y) / w) ** 2)


def veins(c, m, d, light=1.0, run=1.0, reach=None):
    """The roots, and the bass that runs in them, away from the booth."""
    w = .5 + .5 * np.sin(1.5 * VEIN_S - 1.7 * run * pace(m) + 6 * VEIN_OWN)
    v = VEIN * (.25 + .85 * w) + .20 + .16 * w
    v = v * 1.25 * place(d, 2.7) * light * (.06 + .94 * d.on)
    if reach is not None:
        v = v * reach
    c += paint(np.minimum(v, FULL), d.colour)


def gills(c, m, d, light=1.0, n=9, twist=0.0, fold=0):
    """The gills overhead: wide wedges of light that go out from the booth over everybody. The kick snaps them open, the chord opens and closes them, and with each note they turn."""
    k = hit(KICK, m, .11)
    g = gate(m)
    if GATE.get(int(m.bar)) == 2:                            # too fast for a whole ceiling: it only trembles
        g = .60 + .28 * g
    step = d.n + 1 - exp(-d.ago / .09)
    a = FAN + .037 * step + twist * FAR
    if fold:
        a = a + .022 * np.sin(TAU * (np.abs((FAN * fold) % 1 - .5) * 2 + .16 * FAR - .5 * m.pos))
    f = np.abs((a * n) % 1 - .5) * 2                         # 0 .. 1 .. 0 between two gills
    open_ = min(1.0, .16 + .52 * g + .4 * k)
    v = np.clip((open_ - f) * 5 + .5, 0, 1) * (1 - .35 * f) + .10
    v = v * (.62 + .38 * np.sin(1.2 * FAR - 1.5 * pace(m))) * 1.25 * place(d, 3.3, .14) * light * (.08 + .92 * d.on) * (.70 + .30 * g)
    c += paint(np.minimum(v, FULL), d.colour)


def front(c, m, d, light=1.0, speed=5.5):
    """The kick: it begins in the middle, and in a fifth of a second it is at both side walls, where the heads take it over."""
    i, ago = since(KICK[0], m.pos)
    if 0 <= i and ago < .30:
        e = np.abs(AX) - speed * ago
        k = np.where(e > 0, np.exp(-np.abs(e) / .05), np.exp(-np.abs(e) / .30)) * exp(-ago / .14) * (1 - float(ease(ago, .2, .3)))
        k = np.maximum(k, .9 * exp(-ago / .04) * bump(AX, .35))
        c += paint(np.minimum(k * KICK[1][i] * light * (.35 + .65 * place(d, 3.2)), 1), d.colour)


def shower(c, ago, seed, x0, row0, light=1.0, reach=1.0, tau=.5, n=70):
    """A cloud of spores: a warm burst, and then single warm points that drift over the ceiling and go out one by one."""
    if ago < 0 or ago > 4 * tau:
        return
    r = S.dice(4300 + seed % 9, 5, n)
    a, far = r[0] * TAU, reach * (.15 + .85 * r[1]) * (1 - .7 * exp(-ago / .10)) + .12 * ago
    x, y = x0 + np.cos(a) * far, row0 + np.sin(a) * far * 4.2
    row, col = np.round(y).astype(int), ((x + 1) * .5 * (LEDS - 1)).astype(int)
    ok = (row >= 0) & (row < STRIPS) & (col > 1) & (col < LEDS - 2)
    k = (light * np.exp(-ago / (tau * (.4 + 1.2 * r[2]))) * (.5 + .5 * r[3]))[ok]
    v = np.zeros((STRIPS, LEDS), np.float32)
    for o, much in ((0, 1), (-1, .8), (1, .8), (-2, .35), (2, .35)):
        np.maximum.at(v, (row[ok], col[ok] + o), k * much)
    v += light * (.95 * exp(-ago / .06) + .30 * exp(-ago / .13)) * bump(AX - x0, .30 + 1.2 * ago) * bump(ROW - row0, 1.8 + 5 * ago)
    keep = np.clip(1 - 1.4 * v, .12, 1)
    c *= keep[..., None]                                     # where it is warm it is only warm
    c += paint(np.minimum(v, 1), SUN)


SIDE = (-.47, .51, .04, -.74, .72, -.23, .29)            # as on the screen


def spores(c, m, light=1.0):
    """The snare. For a moment the whole room is amber: green under it would only make mud."""
    ago = since(SNARE[0], m.pos)[1]
    c *= 1 - .92 * exp(-ago / .16)
    c += paint(exp(-ago / .13) * (.55 + .35 * noise(AX * 3, ROW * .7, since(SNARE[0], m.pos)[0], 41)), SUN) * light if ago < .8 else 0
    for back in (1, 0):
        i = since(SNARE[0], m.pos)[0] - back
        if i >= 0:
            shower(c, float(m.pos - SNARE[0][i]), i, SIDE[i % 7], (2.0, 4.6, 3.2)[i % 3], light, 1.0, .30)
    i, ago = since(CLAP[0], m.pos)
    if i >= 0:
        shower(c, ago, i + 3, .4, 1.5, .7 * light, .5, .25, 36)


def warm(c, m, x=0.0, row=1.2, light=.8, wide=.34):
    """The voice on the ceiling: one warm place, as large as it is loud."""
    b = calm(m)
    if b * light > .02:
        k = bump(AX - x, wide * (.45 + .55 * b)) * bump(ROW - row, 1.1 + .7 * b) * b * light
        c *= (1 - .85 * np.minimum(1, 1.6 * k))[..., None]
        c += paint(np.minimum(1, k * (.8 + .4 * noise(AX * 6 + m.pos, ROW, m.pos, 9))), SUN)


def climbing(c, m, light=1.0):
    """The voice between two phrases: it leaves the screen on top and goes on over everybody."""
    for n, (bar, a, b) in enumerate(CLIMB):
        t0, t1 = when(bar, a), when(bar, b)
        if t0 <= m.pos < t1 + .2:
            u = (m.pos - t0) / (t1 - t0)
            x = (.45 if n % 2 else -.45) * (1 - .6 * u) + .25 * np.sin(5 * u + ROW * .5)
            at = .5 + 6 * min(u, 1)
            k = (bump(AX - x, .06 + .05 * u) + .55 * bump(AX - x, .60)) * np.exp(-np.clip(at - 1 - ROW, 0, 9) / 1.6) * np.clip(at + .5 - ROW, 0, 1) * (.6 + .4 * m.level("voice")) * (1 - float(ease(u, 1, 1.15)))
            c *= (1 - .7 * np.minimum(1, 2 * k))[..., None]
            c += paint(k * light, SUN)


def tips(c, m, light=1.0, colour=MINT, n=24):
    """The hats: cold points, each time others."""
    i, ago = since(HAT[0], m.pos)
    if i >= 0 and ago < .22:
        r = S.dice(6000 + i, 2, n)
        k = light * float(HAT[1][i]) * exp(-ago / .06)
        row, col = (r[0] * 7.99).astype(int), (3 + r[1] * (LEDS - 7)).astype(int)
        for o, much in ((0, 1), (-1, .7), (1, .7), (2, .25), (-2, .25)):
            c[row, col + o] += k * much * colour
        c += (1.05 * k * (HAT[1][i] > .9) * np.clip((np.abs(AX) - .86) * 14, 0, 1) * (.35 + .65 * (np.sin(AX * 140) > -.2)))[..., None] * colour           # and the brim: both ends of every strip


def syllables(c, m, light=1.0, colours=None, x0=0.0, wide=.85, low=0.0, high=7.0):
    """The words, where nothing else is loud: the light of the voice touches one place after the other, a new one with every syllable."""
    loud = m.level("voice")
    for i, ago, v in zip(*m.recent("vocal", .7)):
        r = S.dice(3300 + int(i), 2)
        x, row = x0 + (r[0] * 2 - 1) * wide, low + r[1] * (high - low)
        k = light * (.45 + .55 * v) * (.4 + .6 * loud) * exp(-ago / .17) * bump(AX - x, .16 + .20 * ago) * bump(ROW - row, .85)
        c *= (1 - .7 * np.minimum(1, 1.6 * k))[..., None]
        c += paint(k, SUN if colours is None else colours)


def struck(c, m, light, colours):
    """The chord: a wave of soft light from the booth to the back wall, as wind goes through leaves."""
    i, ago = since(CHORD[0], m.pos)
    if i >= 0 and ago < 1.2:
        k = light * float(CHORD[1][i]) * np.exp(-np.maximum(np.abs(ROW - 11 * ago) - .5, 0) / .9) * exp(-ago / .35)
        c += paint(k * (.35 + .65 * noise(AX * 3, ROW * .8, i, 43)), colours)


def chops(c, r, m, light=.85):
    """The voice in pieces, between the kicks: left, right, left, right over the booth, and on that side of the triangle."""
    i, ago = since(CHOP[0], m.pos)
    if i >= 0 and ago < .6:
        side = 1 if i % 2 else -1
        k = light * float(CHOP[1][i]) * exp(-ago / .13)
        v = k * np.exp(-((AX - .50 * side) / (.30 + .5 * ago)) ** 2) * np.exp(-ROW / 2.6)
        c *= (1 - .8 * np.minimum(1, 1.5 * v))[..., None]
        c += paint(v, SUN)
        r.triangle += paint(.60 * k * (TRI_SIDE == (1 if side > 0 else 2)) * np.exp(-TIP * 1.6), SUN)


def plucks(c, r, m, light=.8):
    """Single notes in the night: here and there something lights up in the wood, and goes out slowly."""
    n = since(PLUCK[0], m.pos)[0]
    for i in range(max(0, n - 3), n + 1):
        ago = m.pos - PLUCK[0][i]
        if ago < 1.6:
            q = S.dice(8800 + i, 2)
            k = light * float(PLUCK[1][i]) * exp(-ago / .34)
            c += paint(k * bump(AX - (q[0] * 1.5 - .75), .22 + .1 * ago) * bump(ROW - (1 + 5.5 * q[1]), 1.0), GLOW[1])
            r.triangle += paint(.7 * k * bump(TIP - q[0], .10) * (TRI_SIDE == 1 + i % 2), GLOW[1])


def steps(c, m, light, colours, track=KICK):
    """Kicks that come so fast that a room which flashed with each would only flicker: each lights one strip, the next one the next, from the booth to the back."""
    n, _ = since(track[0], m.pos)
    for i in range(max(0, n - 5), n + 1):
        ago = m.pos - track[0][i]
        c[i % 8] += paint(light * track[1][i] * exp(-ago / (.13 if m.bar % 58 < 31 else .26)) * (.45 + .55 * np.clip(np.sin(AX[0] * 9 + 2.4 * i) * 2 + .6, 0, 1)), colours)


# ── the triangle: its front side, over the screen, is the voice; the other two are the bass ──
def halo(r, m, light=1.0, least=0.0):
    """The voice: amber that opens from the middle of the front side."""
    b, w = breath(m), calm(m)
    k = np.clip((least + (1.05 - least) * w - np.abs(TRI_U)) * 9, 0, 1) * (.30 + .45 * w + .25 * b) * FRONT * light
    r.triangle *= (1 - np.minimum(1, 1.5 * k))[:, None]
    r.triangle += paint(k * (1 - .35 * np.abs(TRI_U)), SUN)


def sap(r, m, d, light=1.0, kick=.6):
    """The bass: it runs along both sides away from the booth, and it is as far out as the note is low."""
    k = hit(KICK, m, .10) * kick
    w = .5 + .5 * np.sin(9 * TIP - 1.9 * pace(m))
    v = (.16 + .30 * w + .55 * bump(TIP - (.08 + .86 * d.y), .20)) * d.on * light + k * np.clip(1.2 - np.abs(TIP - .5), 0, 1) * .8
    v = v * (1 - .55 * float(ease(d.y, .8, 1)) * (TIP < .6))
    v = v + .75 * hit(HAT, m, .05) * np.clip((np.abs(TRI_U) - .80) * 8, 0, 1)             # the hats: its corners
    r.triangle += paint(np.minimum(v * (SIDES + .35 * FRONT), FULL + .1 * k), d.colour)


def sparkle(r, m, light=1.0):
    """The snare on the triangle: amber points everywhere, for a moment."""
    i, ago = since(SNARE[0], m.pos)
    if 0 <= i and ago < .8:
        v = S.dice(4500 + i % 8, 170).repeat(6)[:len(TRI_X)]
        r.triangle *= 1 - .9 * exp(-ago / .14)
        k = (np.clip((v - .62) * 6, 0, 1) * np.exp(-ago / (.05 + .35 * v)) + .8 * exp(-ago / .09)) * light
        r.triangle *= (1 - .9 * np.minimum(1, k))[:, None]
        r.triangle += paint(np.minimum(k, 1), SUN)


# ── the heads. They hang close to the side walls: what they light there is what falls down them ──
GREEN, BLUE, WARM = (1, 6), (0, 7, 2, 5), (3, 4)


def walls(r, m, d, light=1.0):
    """The bass on the walls. High notes: two green spots, high up. When it goes down the blue ones take over, and they slide down the wall with it."""
    h = r.heads
    k = .62 + .38 * hit(KICK, m, .2)
    below = float(ease(d.y, .5, .64))
    for i, s in zip(GREEN, (1, -1)):
        h.az[i], h.dip[i], h.color[i], h.gobo[i], h.prism[i], h.spin[i] = s * (46 + 4 * sin(.4 * m.pos)), 1.5 + 3 * d.y, "green", "break", True, .2
        h.dim[i] = light * d.on * (1 - below) * k
    for i, s, az in zip(BLUE, (1, -1, 1, -1), (60, 60, 30, 30)):
        h.az[i], h.dip[i], h.color[i], h.gobo[i] = s * az, 0 + 9 * float(ease(d.y, .55, 1.0)), "blue", "open"
        h.dim[i] = light * d.on * below * k


def flashes(r, m, light=.9):
    """The snare on the walls: yellow, broken into points. It finds its next place in the dark."""
    h = r.heads
    i, ago = since(SNARE[0], m.pos)
    n = i if ago < .7 else i + 1
    for j, s in zip(WARM, (1, -1)):
        h.az[j], h.dip[j], h.color[j], h.gobo[j], h.prism[j], h.spin[j] = s * (20, 36, 14, 50, 27)[n % 5], (3, 5, 2, 4)[n % 4], "yellow", "dots", True, .1
        h.dim[j] = light * exp(-ago / .16) * (ago < .7)


def beside(r, m, light=.7):
    """The voice: a warm spot on each side of the screen."""
    h = r.heads
    h.aim(slice(9, 11), [(1.75 + .1 * sin(.31 * m.pos), 2.5, -.3), (-1.85 - .1 * sin(.27 * m.pos), 2.5, -.3)])
    h.paint(MID, "orange")
    h.dim[9:11] = light * float(ease(breath(m), .12, .8))


def ready(r):
    """In the dark before a drop the heads find their places."""
    h = r.heads
    for i, s in zip(GREEN, (1, -1)):
        h.az[i], h.dip[i], h.color[i], h.gobo[i], h.prism[i] = s * 46, 2.5, "green", "break", True
    for i, s, az in zip(BLUE, (1, -1, 1, -1), (60, 60, 30, 30)):
        h.az[i], h.color[i] = s * az, "blue"
    for j, s in zip(WARM, (1, -1)):
        h.az[j], h.dip[j], h.color[j], h.gobo[j], h.prism[j] = s * 20, 3, "yellow", "dots", True


# ── the scenes ────────────────────────────────────────────────────────────────────────────
def dapple(c, m, light, warmth=0.0):
    """Daylight that has come through leaves: soft patches that wander, never still, never fast."""
    t = m.pos
    v = noise(AX * 1.9 - .10 * t, ROW * .42 + .05 * t, .22 * t, 4) * .75 + .25 * noise(AX * 6 + .2 * t, ROW * .9, .4 * t, 5)
    c += paint(np.clip((v - .40) * 2.6 + .30 * warmth, 0, 1) * (.80 + .35 * warmth) * light, DAY)


def daylight(q, m, r):
    """1-16. The room lies under trees, in the last sun: patches of green gold wander over the ceiling and over everybody. The first bass is a shadow under them. With the voice the sun reaches further in."""
    b, d = calm(m), Deep(m)
    up = float(ease(m.pos, .5, 3.2)) * (.50 + .25 * float(ease(m.bar, 4.7, 5.1)) + .25 * float(ease(m.bar, 8.3, 9.0)))
    dapple(r.ceiling, m, up * (.62 + .12 * d.on), .75 * b)
    syllables(r.ceiling, m, .85 * up, DAY)
    struck(r.ceiling, m, .85, DAY)
    v = noise(TRI_U[None] * 2 + .2 * m.pos, np.zeros((1, 1)), .3 * m.pos, 14)[0]
    r.triangle += paint(np.clip(v * 2 - .55, 0, 1) * .7 * up * SIDES, DAY)
    halo(r, m, .9)
    h = r.heads
    for i, s in ((1, 1), (6, -1)):                           # two patches of sun on the side walls
        h.az[i], h.dip[i], h.color[i], h.gobo[i] = s * (44 + 6 * sin(.17 * m.pos + i)), 3 + 1.5 * sin(.23 * m.pos), "yellow", "break"
        h.dim[i] = .30 * up * (.7 + .3 * sin(.9 * m.pos + 2 * i))
    beside(r, m, .5)


def descend(q, m, r):
    """17-31, 83-89. We sink. What leaves the screen on top goes on over our heads from the booth to the back wall: roots, earth, stones, lit by the grain. Every kick is a drop: everything jumps on one step. It gets
    darker and faster until there is only streaming. The second time there is something green in it that wakes with every kick."""
    c = r.ceiling
    which = 1 if m.bar < 60 else 2
    D = depth(which, m.pos)
    b, k = calm(m), hit(KICK, m, .14)
    speed = (D - depth(which, m.pos - .02)) / .02
    fast = float(ease(speed, 200, 1100))
    y = ROW * 30 - D
    v = noise(AX * (3.2 - 1.6 * fast), y / (30 + 40 * fast), .1 * int(m.bar > 60), 21) * .7 + .3 * noise(AX * 9, y / 13, 0, 22)
    v = v + (.3 + .6 * noise(AX * 4.5, ROW * .8, 3 * m.pos, 23) - v) * .75 * fast                                     # so fast that it is only streaks
    many = 29 <= m.bar < 32 or m.bar >= 87                   # so many kicks that they only move it on, they don't flash
    k = k * (1 if since(KICK[0], m.pos)[0] in FIRST else .30 if many else 1)
    near = np.exp(-(((AX - .22 * sin(.43 * m.pos)) / .75) ** 2)) * np.exp(-ROW / (2.6 + 3 * fast))                       # the grain is in the booth, there is the light
    lone = 26 <= m.bar < 29 or 84 <= m.bar < 87
    light = (.40 + .45 * b) * (.35 if lone else 1) * (.35 if lone and which == 2 else 1) * (1 + .25 * d_on(m)) + (.85 if lone else .35 + .3 * fast) * k
    c += paint(np.clip((v - .40) * 3.2, 0, 1) * (near + .10 + .25 * fast + .35 * k) * light, EARTH if which == 1 else GLOW[1])
    if int(m.bar) in (31, 89):                               # sixteenths: it streams, evenly brighter and brighter, it doesn't flicker
        c *= (.10 + .14 * (m.bar % 1)) / max(.04, float(c.max(2).mean()))
    if which == 1 and m.bar < 25.4:                          # what is left of the day
        day = along([(17, .8), (20, .5), (23, .25), (24, .35), (25, .3), (25.4, 0)], m.bar)
        dapple(c, m, day * .7, .5 * b)
        if m.pos < when(17) + .6:                            # and it goes off to the back at once when the ground opens
            go = np.clip((ROW - 13 * (m.pos - when(17))) + 1, 0, 1)
            c *= (.45 + .55 * go)[..., None]
    if which == 2:
        w = along([(83, .30), (86, .5), (89, .85), (90, 1)], m.bar)
        c += paint(VEIN * (.5 + .5 * np.sin(1.5 * VEIN_S - D * .05)) * w * (.35 + .75 * k), GLOW[1])
    push = np.exp(-np.abs(ROW - 9 * ((D / 150) % 1)) / .7) if lone else 0
    c += paint(.8 * push * k * bump(AX, .7), EARTH if which == 1 else GLOW[1])
    if lone:                                                 # one kick, alone: from the middle to both walls, and down them (the heads)
        ago = since(KICK[0], m.pos)[1]
        e = np.abs(AX) - 4.5 * ago
        c += paint(np.where(e > 0, np.exp(-np.abs(e) / .06), np.exp(-np.abs(e) / .35)) * exp(-ago / .16) * (.45 + .55 * v) * np.exp(-ROW / 9), EARTH if which == 1 else GLOW[1])
    if many:
        steps(c, m, .70 if m.bar % 58 < 31 else .52, SUN if which == 1 else GLOW[1])
    tips(c, m, .5, GOLD if which == 1 else MINT)
    struck(c, m, .5, DAY) if which == 1 and m.bar < 25 else 0
    syllables(c, m, (.75 if m.bar % 58 < 31 else .4) if many else 1.15, None, .22 * sin(.43 * m.pos), .45, 0, 4)
    ring = noise(TRI_RING[None] * 14, np.full((1, 1), -D / 60), 0, 25)[0]
    r.triangle += paint(np.clip((ring - .35) * 2, 0, 1) * (.18 + .55 * k + .3 * fast) * SIDES * (1 if not lone else .45 if which == 1 else .15 + .85 * k), EARTH if which == 1 else GLOW[1])
    chops(c, r, m)
    halo(r, m, 1.0, .06)
    climbing(c, m)
    h = r.heads
    if many:                                                 # and on the triangle one piece after the other
        n, late_ = since(KICK[0], m.pos)
        r.triangle += paint(.62 * np.exp(-(((n - np.floor(TRI_RING * 6)) % 6) * .8 + late_ / .12) * .8) * SIDES, EARTH if which == 1 else GLOW[1])
    i, ago = since(KICK[0], m.pos)
    if lone or 25 <= m.bar < 26 or 83 <= m.bar < 84:         # one drop: the light falls down both walls
        for j, s in ((0, 1), (7, -1)):
            h.az[j], h.color[j] = s * 58, "orange"
            h.dip[j] = 9 * float(ease(ago, .02, .34)) if ago < .9 else 0
            h.dim[j] = .9 * exp(-ago / .20) * (ago < .7)
    elif many:                                               # eighths: left wall, right wall
        ready(r)
        for j, s, odd in ((0, 1, 0), (7, -1, 1)):
            h.az[j], h.dip[j], h.color[j] = s * 58, 4, "orange"
            h.dim[j] = .9 * exp(-ago / .09) * (i % 2 == odd) * (KICK[1][i] > 0) if m.bar % 58 < 31 else .5
    beside(r, m, .6)


def d_on(m):
    return Deep(m).on


def bottom(q, m, r):
    """32-34, 90. One last kick, and there is no light in the room any more but one: the grain, over the screen. In 33 it has reached the ground. Around it, over the booth, the first threads come, thin and green, and grow over the first
    rows. Then black. 90: only the voice, amber, and high up, hardly to be seen, how large it is in here."""
    c = r.ceiling
    ago = m.pos - when(32 if m.bar < 60 else 90)
    ready(r)
    if ago < .5:                                             # the end of the wall goes over us
        c += paint(np.exp(-np.abs(ROW - 26 * ago) / .8) * exp(-ago / .2) * bump(AX, .9), EARTH)
    b = breath(m)
    if m.bar < 60:
        g = float(ease(m.pos, when(33) - .3, when(34, 6))) * 1.4 + 1.6 * float(ease(m.pos, when(34, 5), when(34, 12)))
        d = Deep(m)
        out = np.clip(g + .3 - ROW - 1.6 * np.abs(AX), 0, 1)
        w = .5 + .5 * np.sin(1.5 * VEIN_S - 6 * m.pos + 6 * VEIN_OWN)
        c += paint(VEIN * out * (.30 + .45 * w), d.colour)
        r.triangle += paint(bump(TRI_U, .035) * FRONT * (.55 + .45 * b), SUN)
        r.triangle += paint(np.clip((g * .30 - TIP) * 9, 0, 1) * SIDES * (.20 + .25 * np.sin(TIP * 20 - 7 * m.pos) ** 2), d.colour)
        if ago > .3:
            c += paint(.30 * b * bump(AX, .14) * bump(ROW, .7), SUN)
        chops(c, r, m, .5)
    else:
        u = ago / T.bar_s
        out = 1 - float(ease(m.pos, when(90, 15.0), when(90, 15.7)))
        f = np.abs((FAN * 9) % 1 - .5) * 2
        c += paint(np.clip((.30 - f) * 5, 0, 1) * float(ease(u, .1, .7)) * (.12 + .42 * b) * np.exp(-FAR / 4) * out, SUN)
        halo(r, m, 1.0 * out, .08)
        beside(r, m, .8 * out)


def boom(c, m, r, bar, long=.30):
    """The first moment of a drop: out of the one place where the grain lies the light runs through the whole room."""
    ago = m.pos - when(bar)
    if 0 <= ago < .55:
        e = np.sqrt((AX * 3.4) ** 2 + ROW ** 2) - 42 * ago
        c *= np.clip(.5 - e, 0, 1)[..., None]
        c += paint(np.exp(-np.maximum(np.abs(e) - .3, 0) / .8) * exp(-ago / .2) + .75 * exp(-ago / .10) * (e < 0), GLOW[1])
        r.triangle += paint(np.full(TRI_X.shape, exp(-ago / .16), np.float32), GLOW[1])
        for i in (0, 1, 2, 5, 6, 7):
            r.heads.dim[i] = exp(-ago / .2)
        if ago < long:
            r.strobe = True


def under(c, m, d, light):
    """The lowest note: the room sinks. All that is left is at the back wall, and at both ends of the strips, where the walls begin; it trembles."""
    low = float(ease(d.y, .78, 1.0)) * d.on
    if low > .02:
        shake = .82 + .18 * np.sin(40 * m.pos + 5 * AX * np.sign(AX))
        edge = np.exp(-(1.02 - np.abs(AX)) / .07) * np.clip(ROW / 5, .15, 1)
        last = np.clip(ROW - 5.2, 0, 1) * (.72 + .28 * np.sin(6 * AX - 9 * m.pos))
        c += paint(np.maximum(.75 * edge, .92 * last) * low * light * shake, d.colour)


def drop(c, m, r, d, how, light=1.0, fold=0):
    """What both drops share. how: roots or gills overhead."""
    if how == "roots":
        veins(c, m, d, light)
    else:
        gills(c, m, d, light, 9 if fold == 0 else 7, 0, fold)
    under(c, m, d, light)
    front(c, m, d, .95 * light)
    spores(c, m, light)
    climbing(c, m)
    tips(c, m)
    sap(r, m, d, light)
    sparkle(r, m, light)
    walls(r, m, d)
    flashes(r, m)


def drop1(q, m, r):
    """35-50. DROP 1. The roots over us carry the bass: it stands near the booth, two steps closer, and then it goes down, away, to the back wall, and there is no light behind it. The snare lets go of a cloud of amber.
    From 43 on the ceiling is one cap: its gills open and close with the chord."""
    c, d = r.ceiling, Deep(m)
    drop(c, m, r, d, "roots" if m.bar < 39 or d.y > .6 else "gills", .90)
    halo(r, m, .8)
    beside(r, m, .5)
    boom(c, m, r, 35)
    if m.bar >= 50.5:                                        # the bass has gone, only the chord still flickers
        k = float(ease(m.bar, 50.5, 51))
        f = np.abs((FAN * 9 + 3 * k) % 1 - .5) * 2
        c += paint(np.clip((.55 - f) * 4, 0, 1) * (.18 + .32 * m.level("air")) * np.exp(-FAR / (3 + 3 * k)), GLOW[1])
        r.triangle += paint(.35 * m.level("air") * SIDES, GLOW[1])


def rise(q, m, r):
    """51-58. One hit runs away to the back wall, and what was alive goes to sleep. We float up. Night: hardly more light than one needs to see that there is a wood."""
    c = r.ceiling
    ago = m.pos - when(51)
    d = Deep(m)
    d.on, d.y = 1.0, .36
    last = 1.0 if m.bar < 52 else .3                         # there the last of the bass goes
    k = np.exp(-np.abs(ROW - 10 * ago) / (.8 + ago)) * exp(-ago / .35)
    c += paint(np.minimum(1, k + .6 * exp(-ago / .12)), GLOW[1])
    v = VEIN * (.4 + .6 * np.sin(1.5 * VEIN_S - 5 * m.pos) ** 2) * .8 * exp(-ago / 1.5) * last
    c += paint(v, GLOW[1])
    shower(c, ago, 2, 0, 3.5, 1.0, 1.4, 1.0, 110)
    r.triangle += paint(np.full(TRI_X.shape, exp(-ago / .5), np.float32) * (.5 + .5 * np.sin(20 * TIP - 9 * ago) ** 2), GLOW[1])
    see = float(ease(m.bar, 52.8, 56))
    mist(c, r, m, .30 * see, GLOW[1])
    struck(c, m, .62, GLOW[1])
    plucks(c, r, m)
    for i, s in zip(GREEN, (1, -1)):
        r.heads.az[i], r.heads.dip[i], r.heads.color[i], r.heads.gobo[i] = s * 46, 2.5, "green", "break"
        r.heads.dim[i] = exp(-ago / .3) * (ago < 1.2)
    halo(r, m, .55 * see)


def mist(c, r, m, light, colours, back=0.0):
    """Night in the wood: soft light that stands between the trunks, the trunks are the gaps in it."""
    t = m.pos
    v = noise(AX * 1.4 - .07 * t, ROW * .38 + .04 * t, .16 * t, 31)
    trunk = .35 + .65 * np.clip(np.abs(np.sin(AX * 7.5 + .8 * np.sin(ROW * .5) + .08 * t)) * 2.2 - .5, 0, 1)
    c += paint(np.clip(v * 1.9 - .45, 0, 1) * trunk * light, colours)
    v = noise(TRI_U[None] * 2.2 + .15 * t, np.zeros((1, 1)), .3 * t, 33)[0]
    r.triangle += paint(np.clip(v * 2 - .5, 0, 1) * light * SIDES, colours)


def forest(q, m, r):
    """59-82. The wood breathes: one breath with every beat of the bass. From 67 on it holds its breath, and the voice goes about in it with a light: a warm place that wanders over us. 66 and 82: the bass slides up,
    and the light comes from the back wall over everybody to the booth."""
    c = r.ceiling
    late = m.bar >= 67
    b = calm(m)
    bass = m.level("bassline")
    a = .26 + .62 * bass ** 2 if not late else (.62 + .16 * hit(SOFT, m, .10)) * (1 - .80 * b)          # they take turns: either the wood or the voice
    mist(c, r, m, a, night_colour(m))
    x = .70 * sin(.23 * m.pos + .4) + .12 * sin(.61 * m.pos)                    # where it is on the screen it is overhead too
    row = 2.2 + 1.6 * sin(.31 * m.pos)
    if late:
        k = 1.1 * bump(AX - x, .20 + .42 * b) * bump(ROW - row, 1.1 + 1.9 * b) * (.12 + .88 * b)
        trunk = .30 + .70 * np.clip(np.abs(np.sin(AX * 7.5 + .8 * np.sin(ROW * .5) + .08 * m.pos)) * 2.2 - .5, 0, 1)
        c *= (1 - .9 * np.minimum(1, 1.8 * k))[..., None]
        c += paint(k * trunk, SUN)
    else:
        warm(c, m, x, row, .6)
    struck(c, m, .5 if late else .62, night_colour(m))
    if late:
        syllables(c, m, 1.1, None, .6 * x, .5, max(0, row - 2), row + 2)
        ago = since(NOTE_T, m.pos)[1]                         # the bass moves on: a wave of blue-green goes through the wood, from the back to the booth
        c += paint(.75 * np.exp(-np.abs(ROW - 7.5 + 13 * ago) / 1.1) * exp(-ago / .35) * (.5 + .5 * np.sin(AX * 7.5) ** 2), night_colour(m)) if ago < 1.2 else 0
        if m.bar >= 75:                                       # kicks behind a wall
            steps(c, m, .55, night_colour(m), SOFT)
    for bar in (66, 82):
        if bar <= m.bar < bar + 1:
            u = float(ease(m.pos, when(bar), when(bar + 1)))
            at = 7.5 - 8.5 * u
            c *= (.30 + .70 * np.clip(at - ROW + 1, 0, 1))[..., None]
            c += paint((.95 * np.exp(-np.abs(ROW - at) / .9) * (.55 + .45 * np.sin(AX * 7.5) ** 2)), GLOW[1])
            r.triangle += paint(np.exp(-np.abs(TIP - 1 + 1.1 * u) / .10) * .8 * SIDES, GLOW[1])
    halo(r, m, .95)
    climbing(c, m, .9)
    h = r.heads
    for i, s in zip(GREEN, (1, -1)):                         # moss on the walls
        h.az[i], h.dip[i], h.color[i], h.gobo[i] = s * (44 + 8 * sin(.13 * m.pos)), 4, "green", "break"
        h.dim[i] = .30 * a * (1 - b * late * .5)
    beside(r, m, .8 if late else .4)


def drop2(q, m, r):
    """91-106. DROP 2, in the cathedral. Vaults of gills from the first hit on; light runs down the nave from the booth to the back with every kick. When the bass goes down, the roots carry it, and there is amber in them now.
    From 99 on the gills are folded into each other and open and close like a mouth."""
    c, d = r.ceiling, Deep(m)
    late = m.bar >= 99
    r.strobe = late and m.bar < 106.5 or 95.3 < m.bar < 97
    drop(c, m, r, d, "roots" if d.y > .6 else "gills", 1.18, FOLD(m) if late else 0)
    if d.y > .6:                                             # beads of amber in the roots
        b = np.exp(-((((VEIN_S * .30 - 1.6 * m.pos + 3 * VEIN_OWN) % 1) - .5) * 15) ** 2) * np.clip(VEIN * 2, 0, 1) * place(d, 3.4) * d.on
        c *= (1 - .9 * np.minimum(1, 1.5 * b))[..., None]
        c += paint(.9 * b, SUN)
    i, ago = since(KICK[0], m.pos)
    if not late and ago < .5 and d.y < .6:                   # down the nave
        c += paint(.8 * np.exp(-np.abs(ROW - 20 * ago) / 1.0) * exp(-ago / .25) * (.4 + .6 * np.sin(AX * 6) ** 2), d.colour)
    halo(r, m, .95)
    beside(r, m, .8)
    boom(c, m, r, 91, .4)
    if m.bar >= 106.5:                                       # nothing below: all light is drawn to the booth, into one place
        u = float(ease(m.bar, 106.5, 106.95))
        e = np.sqrt((AX * 3.4) ** 2 + ROW ** 2)
        c += paint(np.exp(-np.abs(e - 9 * (1 - u)) / 1.2) * (.35 + .4 * u), GLOW[1])
        c *= 1 - float(ease(m.bar, 106.90, 106.97))
        r.triangle += paint(np.exp(-np.abs(TIP - 1 + u) / .12) * SIDES * .7, GLOW[1])


def ending(q, m, r):
    """107-112. The last hit. The whole room is one open cap, and it lets go of everything it has: spores over everybody. The gills close, blue, then nothing; a few warm points sink. The grain over the screen goes last."""
    c = r.ceiling
    ago = m.pos - when(107)
    if ago < .4:
        r.strobe = True
    d = Deep(m)
    d.y = .36 + .5 * float(ease(ago, .3, 3))
    f = np.abs((FAN * 9 + .15 * ago) % 1 - .5) * 2
    v = np.clip((.95 * exp(-ago / 1.0) - f) * 5 + .5, 0, 1) * exp(-ago / 1.1) + .9 * exp(-ago / .16)
    c += paint(np.minimum(1, v) * (1 - .4 * float(ease(ago, 0, 3)) * ROW / 7), d.colour)
    for k, (x, row) in enumerate(((0, 3.5), (-.6, 1.5), (.6, 5.5))):
        shower(c, ago - .03 * k, 5 + k, x, row, 1.0, 1.5, 1.7, 120)
    r.triangle += paint(np.full(TRI_X.shape, min(1.0, exp(-ago / .6)), np.float32) * (.6 + .4 * np.sin(20 * TIP - 6 * ago) ** 2) * exp(-ago / 1.5), d.colour)
    left = float(ease(ago, .8, 2)) * (1 - float(ease(m.pos, when(110, 8), when(111, 12))))
    r.triangle += paint(bump(TRI_U, .035) * FRONT * left, SUN)
    walls(r, m, d, exp(-ago / .7) * (ago < 2.5))
    flashes(r, m, 0)
    for j, s in zip(WARM, (1, -1)):
        r.heads.az[j], r.heads.dip[j] = s * 24, 4
        r.heads.dim[j] = .9 * exp(-ago / .5) * (ago < 2)


def with_screen(scene):
    """Every scene has its other half in down_low_screen.py, under the same clock."""
    def both(q, m, r):
        if len(r.want) > 1 or "screen" not in r.want:
            scene(q, m, r)
        if "screen" in r.want:
            from . import down_low_screen as screen
            screen.SCENES[scene.__name__](q, m, r.screen)
            r.strobe = r.strobe or 99 <= m.bar < 106.5 or 95.3 < m.bar < 97 or 0 <= m.pos - when(35) < .3 or 0 <= m.pos - when(91) < .4 or 0 <= m.pos - when(107) < .4
        r.strobe = r.strobe or 89 <= m.bar < 90              # the peak of the last build
        k = hush(m)
        if k < 1:                                            # the hole before the first drop: one point over the screen, and that is all
            r.ceiling *= k
            r.triangle *= k + (1 - k) * .25 * (np.abs(TRI_U) < .03)[:, None] * FRONT[:, None]
            r.heads.dim *= k
    return both


SCENES = [(bar, with_screen(scene)) for bar, scene in [
    (0, daylight),           # 0:00     under the leaves, last sun; from 0:13 on the voice, and with it a grain of light comes down
    (17, descend),           # 0:27.3   the ground opens: roots, earth, stones; 0:40.5 we fall, every kick is a drop
    (32, bottom),            # 0:52.1   nothing. The grain lies in the dark and grows threads; 0:56.7 black
    (35, drop1),             # 0:57.1   DROP 1: every root lights up; the fourth bar goes down to the very bottom; from 1:10 gills
    (51, rise),              # 1:23.6   one hit, it dies away; up, out of the ground
    (59, forest),            # 1:36.8   the wood at night breathes with the bass; 1:50 the voice walks through it with a light
    (83, descend),           # 2:16.6   down again, and now the roots shine
    (90, bottom),            # 2:28.1   one bar of voice in the dark, and high over it something very large
    (91, drop2),             # 2:29.8   DROP 2: the cathedral; from 2:43 straight up into a thousand gills
    (107, ending),           # 2:56.3   the last hit, spores, and the grain goes out
]]

from . import down_low_screen  # noqa: E402,F401     its pictures are made when the show is loaded, not in the middle of the song
