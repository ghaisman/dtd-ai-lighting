"""GRiZ, "2-step Nassau": a night drive to the Bahamas in a lowrider, and the car can dance.

The ceiling is the car's bonnet, from the booth (its nose) to the back, and there is light lying on it like water in a tray. Hydraulics
tip the tray: the light runs to the nose, to the back, two steps left, two steps right. The LED screen is the windscreen: the same car,
the same tilt, and the road that comes at us (two_step_nassau_screen.py). On land the light is coral neon and the brass is gold. Then the
car drives out over the sea (bar 49), under it (the muffled part), and at the big silence the road ends: from there on everything is turquoise.

The score, as the listening desk hears it (places are bar:beat, a bar is 1.714 s)

    kick     one, and the and of two in every second bar. A line of light from the booth to the back, that comes down the road before
    snare    three, always. Chrome: both long sides of the car, and the frame of the windscreen
    clap     two, three and four in the brass breaks: the same chrome, short
    hats     sixteenths with holes in them. Cat's eyes: on the road, and a spark on each side of the triangle, that is as far down as the bar is
    hey      two and four, all through the grooves and drops: an open hat with a shout in it, that opens a tenth of a second later. The two sides of the triangle
    brass    1-7 a chord on every beat that opens like a mouth, a quarter second long. 17-20 and 59-62: chords between the claps, short, short,
             short, always in pairs round a clap: so two steps left, two steps right. 21, 22, 63, 64 the same between the kicks. Gold, one lamp a chord
    growl    chords cut into sixteenths (25-35, 37-43). It has three heights: high in the first half of a phrase, then middle, then low, middle again.
             In the second half of the drop it is lazy: long, long, then a run. Every cut throws the light over to the other four strips; its height is its colour
    drone    from 67:3 one long low growl that plays a tune: D, B, A, B, G sharp. The higher, the brighter the sea. Its cuts throw the light from side to side
    riff     a bright horn line in the second half of every second bar of both drops (30, 34, 38, 42, 74, 78, 82, 86): a gold spark round the triangle, up and down with it
    voice    28 and 66 five syllables; 41:2 two, 76:4 and 84:4 two: the neon lips on the screen
    drips    53-58: under water somebody knocks, twelve times a bar, with silence around each knock. One lamp each
    shriek   72:2.3: six strokes a beat, not four
    glides   18, 20, 60, 62 a line climbs an octave in three beats; 81 the drone slides down one; 36, 44, 88 a siren falls
    holes    in the brass breaks between all chords (0.09 s) and before every third bar (0.33 s); 67:1.25 to 67:3, 0.73 s; before 73: 0.1 s

Swagger is a number here: LATE. Each strip does everything a few hundredths after the one before it, so whatever crosses the room leans
back like a driver with one hand on the wheel. The hits themselves are on time.
"""
from __future__ import annotations

import math

import numpy as np

from choreo.room import BOOTH, MID, STRIPS, TRI, TRI_SIDE, TRI_TIP, TRI_X, U, V
from choreo.songs.tune import Tune

ABOUT = "A night drive to the Bahamas in a lowrider: the ceiling is its bonnet, the bass is its hydraulics, and at the big silence the road ends and the sea begins."

T = Tune("two_step_nassau", "second")
SIX = T.bar_s / 16
TAU = 2 * math.pi
LATE = 0.017                                             # seconds from one strip to the next

# ── colours: gold and coral on land, turquoise when we arrive ─────────────────────────────
rgb = lambda *c: np.array(c, np.float32)  # noqa: E731
GOLD, CHROME = rgb(1, .43, .03), rgb(1, .80, .52)        # brass; what it does when it is hit
CORAL, EMBER, FLAMINGO = rgb(1, .15, .055), rgb(.62, .03, .012), rgb(1, .035, .20)
TURQ, FOAM, DEEP, SPRAY = rgb(0, .86, .74), rgb(.16, 1, .92), rgb(0, .12, .60), rgb(.62, 1, .93)

# ── places ────────────────────────────────────────────────────────────────────────────────
# Left and right are the crowd's, who face the booth: -1 left .. 1 right.
ROW = np.arange(STRIPS, dtype=np.float32)[:, None]
ACROSS = U[0].astype(np.float32)[None]                   # (1, 200)
BACK = V.astype(np.float32)                              # 0 the nose of the car .. 1 the back wall
TRI_U = np.clip((TRI_X + .1) / 1.22, -1, 1).astype(np.float32)
TIP = TRI_TIP.astype(np.float32)
EDGE = TRI_SIDE == 0                                     # the side of the triangle along the booth
TUBES = [np.where((~EDGE) & (TRI_U < 0), 1, 0), np.where(EDGE & (TRI_U < 0), 1, 0),
         np.where(EDGE & (TRI_U >= 0), 1, 0), np.where((~EDGE) & (TRI_U >= 0), 1, 0)]      # four straight tubes: left, left, right, right
TUBES = [t.astype(np.float32) for t in TUBES]
KEYS = [(EDGE & (np.abs(TRI_U - x) < .23)).astype(np.float32) for x in (-.27, -.77, .27, .77)]      # and the one over the booth in four: near left, far left, near right, far right


# ── the score ─────────────────────────────────────────────────────────────────────────────
def score(text):
    """{letter: seconds of all its hits} from lines "bar[,bar] sixteen-letters"."""
    hits = {}
    for line in text.split("\n"):
        if line.strip():
            bars, notes = line.split()
            for bar in map(int, bars.split(",")):
                for i, c in enumerate(notes):
                    if c not in ".-":
                        hits.setdefault(c, []).append(T.time(bar) + i * SIX)
    return {c: np.sort(np.array(t)) for c, t in hits.items()}


DRUMS = score("""
    8                        ..........K.....
    9,13,45,49               K.....K.S.......
    10,14,46,50              K.......S.......
    11,15,47,51              K.......S...B...
    12,16,48,52              K.....K.S.......
    17,18,19,20,59,60,61,62  K...............
    21,22,63,64              K...K...K...K...
    25,66,67                 K...............
    29,31,33,35,39,43        K.......S.......
    30,32,34,38,42           K.....K.S.......
    36,44,88                 K.....K.S.......
    37,41                    K.......S.......
    40,80                    K.....K.S..K....
    53,55,57                 K.....K.........
    54,56,58                 ...K..K.........
    69,70                    K...K...K...K...
    71                       K.......K.......
    72                       K...........K...
    73,74,75,76,77,78,79     K.....K.S.......
    81,82,83,84,85,86,87     K.....K.S.......
    89                       K...............
""")
WOBBLE = score("""
    25                       .wwwwwwwwwwwwwww
    26,27                    wwwwwwwwwwwwwwww
    29,31,33,35              .wwwwwww.wwwwwww
    30,34                    .wwwww.w.wwwwwww
    32                       .wwwww.w........
    37,41                    .........wwwwwww
    38,42                    .ww.w..w.ww.w.w.
    39                       .w..w....wwwwwww
    40                       .ww.w..w........
    43                       .w..w....ww.w.w.
    73,81                    w........w......
    74,82                    .w.....w.w......
    75,83                    .ww.w..w.w..w...
    76,84                    .w..w..w........
    77,85                    .w.......ww.w.w.
    78,86                    .ww.w..w.ww.w.w.
    79,87                    .w..w..w.wwwwwww
    80,88                    .ww.w..w........
""")["w"]
STABS = score("""
    1,3                      B...B...B..BB...
    2,4                      B...B...B...B...
    5,7                      B...B...B..BB...
    6                        B...B...B...B...
    17,19,59,61              B...B...B...B...
    18,20,60,62              B...B...B.......
    21,22,63,64              ....B...B...B...
""")["B"]
BRASS = score("""
    17,19,59,61              ...B.B.B.B.B.B.B
    18,20,60,62              ...B.B.B.B.B....
    21,22,63,64              ...B.B.B...B.B.B
""")["B"]
CLAPS = score("""
    17,18,19,20,59,60,61,62  ....C...C...C...
""")["C"]
_h = score("""
    1                                                       ...hh.h.h..hh.h.
    2,4                                                     h..hh.h.h..hh...
    3                                                       h..hh.h.h..hh.h.
    5                                                       h.hh..h.h.hh..h.
    6                                                       h.hhh.h.h.......
    7                                                       ..hh..h.h..hh.h.
    9,13,45,49                                              ....h.hh...hH.hh
    10                                                      ..hhH.hh.hhhH..h
    11,15,47,51                                             ..hhH.hh...hH.hh
    12,14,16,46,48,50,52                                    ..hhH.hh..hhH..h
    27                                                      h...h...h...h...
    28,66                                                   ........H..h..h.
    29,30,31,32,33,34,35,38,39,42,43,73,75,76,78,79,84,86   ..hhH.hh..hhH.hh
    40,80                                                   ..hhH.h..hhhH.hh
    36                                                      ....H.....hh..hh
    37                                                      ....h.....hhH.hh
    41                                                      .hhh......hhH.hh
    44                                                      ..hhH.....hh..hh
    70                                                      ......h...H...H.
    74,82,83                                                ..hhH.h...hhH.h.
    77,81,85,87                                             ..hhH.h...HhH.hh
    88                                                      ..hhH......hH.h.
""")
HATS = np.sort(np.r_[_h["h"], _h["H"]])                  # every hat; LOUD: which of them are open
LOUD = np.isin(HATS, _h["H"])
HEYS = _h["H"]
RIFF = score("""
    30,34,38,42,74,78,82,86  .........1.23425
""")
_r = np.array(sorted((t, int(c)) for c, ts in RIFF.items() for t in ts))
RIFF, HIGH = _r[:, 0], (_r[:, 1] - 1) / 4                # when, and how high (0..1)
NOTES = score("""
    9,13,45,49               n...n....n..n...
    11,15,47,51              nn..n....n..n...
    10,12,14,16,46,48,50,52  nn.......n......
""")["n"]
DRIPS = score("""
    53                       ....d...d.ddDdD.
    54                       ddd..d..d.dd.dd.
    55                       ....dd..d.d.Ddd.
    56                       d....d..d.dd.dd.
    57                       ...dDd..ddd.Ddd.
    58                       d.d.....d.dd.Dd.
""")
DRIPS = np.sort(np.r_[DRIPS["d"], DRIPS["D"]])
COUGHS = score("""
    8                        c.c.cc.cc.......
""")["c"]
PLUCKS = score("""
    5,7                      p.....p.p.....p.
    6                        p.....p.p...p...
""")["p"]
KICKS, SNARES = DRUMS["K"], DRUMS["S"]
SYLLABLES = ((0.4, 3.6, .55), (4.1, 7.8, .95), (8.4, 10.4, .7), (11.0, 13.0, .95), (14.2, 15.8, .6))      # talking fills: from, to (sixteenths), width


def since(track, m, late=0.0):
    """(number, seconds ago) of the last of these times; (-1, 99) before the first."""
    i = int(np.searchsorted(track, m.pos - late + 1e-4, "right")) - 1
    return (i, m.pos - late - track[i]) if i >= 0 else (-1, 99.0)


def hit(track, m, decay=.15):
    return math.exp(-since(track, m)[1] / decay)


def six(m):
    """Sixteenths into this bar."""
    return (m.bar % 1) * 16


def ease(x, a=0.0, b=1.0):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def bump(d, w):
    return np.exp(-(d / w) ** 2)


# ── hydraulics ────────────────────────────────────────────────────────────────────────────
def spring(t, soft=.11, bounce=.36):
    """0 to 1 as a car on air suspension does it: there at once, too far, back, still."""
    t = np.maximum(t, 0)
    return 1 - np.exp(-t / soft) * np.cos(t * TAU / bounce)


def glide(track, values, m, soft=.11, bounce=.36, late=LATE):
    """Where a thing is that jumps to values[i] at track[i], strip by strip: (8, 1) or (8, k)."""
    t = m.pos - late * ROW[:, 0]
    i = np.clip(np.searchsorted(track, t + 1e-4, "right") - 1, 0, len(track) - 1)
    a, b = values[np.maximum(i - 1, 0)], values[i]
    return (a + (b - a) * spring(t - track[i], soft, bounce)[:, None]).astype(np.float32)


def poses(*rows):
    """(bar, sixteenth, nose down -1 .. nose up 1, left -1 .. right 1) as a track."""
    a = np.array(sorted(rows, key=lambda p: p[0] * 16 + p[1]), float)
    return T.time(1) + ((a[:, 0] - 1) * 16 + a[:, 1]) * SIX, a[:, 2:].astype(np.float32)


def steps(first, last, front, back, lean, wide, hop=()):
    """Two steps left, two steps right: kick and snare of one bar go left, those of the next right."""
    out = []
    for bar in range(first, last + 1):
        side = -1 if (bar - first) % 2 == 0 else 1
        out += [(bar, 0, front, side * lean), (bar, 8, back, side * wide)]
        if bar in hop:
            out.append((bar, 6, front * .45, side * (lean + wide) / 2))
    return out


CAR = poses(
    (28, 0, 0, 0), *steps(29, 32, -.95, .95, .30, .62, (30, 32)), *steps(33, 35, -.12, .12, .42, 1.2, (34,)),
    (32, 8.4, 0, 0), (36, 0, -1.0, 0), (36, 6, -.3, 0), (36, 8, .3, 0),
    (37, 0, .85, 1.15), *[p for p in steps(38, 40, -.7, .9, .55, .9, (38, 40))], (37, 8, -.6, -.9),
    (41, 0, .85, -1.15), (41, 8, -.6, .9), *steps(42, 43, .7, -.9, .55, .9, (42,)), (44, 0, -1.0, 0), (44, 6, -.3, 0), (44, 8, .3, 0),
    # drop 2: the sea is under the car now
    (67, 8, -.10, 0), (67, 14.7, -.25, -.12), (68, 8.2, -.42, .10),
    *[(69 + k // 4, 4 * (k % 4), (-.75, .75)[k % 2], (-1, -1, 1, 1)[k % 4] * (.3 + .05 * k)) for k in range(8)],
    *steps(73, 76, -.9, .8, .35, .75, (74, 75, 76)), *steps(77, 80, -.35, .35, .5, 1.3, (78, 79, 80)),
    *steps(85, 88, -.8, .8, .8, 1.1, (86, 87, 88)))


def tray(m, fill, tip=1.0, roll=1.0, wave=0.0, along=1.0, across=0.0):
    """How deep the light lies on the bonnet, (8, 200): 0 is its edge, below that it is dry.
    wave: how high the waves are that the wobble pushes; along, across: how many fit in the room."""
    p = glide(*CAR, m)
    h = fill + tip * p[:, :1] * (2 * BACK - 1) + roll * p[:, 1:] * ACROSS
    if wave:
        h = h + wave * np.cos(TAU * (along * BACK + across * ACROSS) - pushed(m))
    return h


def tri_tray(m, fill, tip=1.0, roll=1.0):
    """The same on the triangle, but it tips the other way: what runs off the bonnet ends up here."""
    p = glide(*CAR, m)[0]
    return fill + tip * p[0] * (1 - 2 * TIP) + roll * p[1] * TRI_U


def pushed(m, step=math.pi / 2):
    """The phase of the waves: each wobble is a push of a quarter wave, done in a sixteenth."""
    i, ago = since(WOBBLE, m)
    return step * (i + float(ease(ago / .11)))


def thrown(m, step=math.pi / 2):
    """The same for what is stiffer than water: a push is over in 50 ms, and then it stands until the next."""
    i, ago = since(WOBBLE, m)
    return step * (i + 1 - (1 - min(1.0, ago / .05)) ** 2)


# the tune of the growl and of the drone: (bar, sixteenth, height 0..1, seconds it takes to get there)
_tune = [(25, 1, 1, .02), (25, 7, .5, .22), (26, 10, 0, .22), (27, 3, .5, .03)]
for _b in (29, 33):
    _tune += [(_b, 1, 1, .02), (_b, 7, .75, .1), (_b, 9, .5, .02), (_b + 1, 10, 0, .1), (_b + 2, 3, .5, .02)]
for _b in (37, 41):
    _tune += [(_b, 0, .3, .02), (_b, 9, 1, .02), (_b, 15, .75, .1), (_b + 1, 0, .5, .02), (_b + 1, 10, 0, .1), (_b + 2, 4, .5, .02)]
_tune += [(67, 8, 1, .01), (67, 14, .62, .3), (68, 7, .4, .3), (69, 0, .62, .1)]
for _b in (73, 81):
    _tune += [(_b, 0, .25, .01), (_b, 9, 1, .02), (_b, 13, .62, .4), (_b + 1, 9, .4, .1), (_b + 2, 1, .62, .15), (_b + 2, 9, .22, .02), (_b + 4, 0, .22, .02), (_b + 4, 9, 1, .02), (_b + 4, 14, .62, .2), (_b + 5, 9, .4, .1), (_b + 6, 1, .62, .15)]
_tune = np.array(sorted(_tune, key=lambda x: x[0] * 16 + x[1]), float)
TUNE_T, TUNE_V, TUNE_S = T.time(1) + ((_tune[:, 0] - 1) * 16 + _tune[:, 1]) * SIX, _tune[:, 2], _tune[:, 3]


def tune(m):
    """How high the growl sings right now, 0..1."""
    i = int(np.searchsorted(TUNE_T, m.pos + 1e-4, "right")) - 1
    if i < 1:
        return .5
    return float(TUNE_V[i - 1] + (TUNE_V[i] - TUNE_V[i - 1]) * ease((m.pos - TUNE_T[i]) / TUNE_S[i]))


def shaken(m, much=.5):
    """The growl on the strips: every cut throws the light over to the other four, and as long as it rings it comes to rest. The room stays as bright as it is."""
    i, ago = since(WOBBLE, m)
    return 1 + much * math.exp(-ago / .30) * np.where((ROW.astype(int) + i) % 2 == 0, 1.0, -1.0).astype(np.float32)


def swung(m, much=.45):
    """The same for the drone, which is as wide as the sea: from side to side."""
    i, ago = since(WOBBLE, m)
    return 1 + much * math.exp(-ago / .45) * (1 if i % 2 else -1) * np.clip(ACROSS * 2.5, -1, 1)


def thrown_over(light, much):
    """Light with shaken() or swung() on it, and exactly as much of it as before: the growl moves the light, it doesn't blink it."""
    out = light * much[..., None]
    return out * np.float32(light.sum() / max(1e-6, float(out.sum())))


def ramp(*stops):
    """Depth 0..1.6 to colour, as a table."""
    x = np.linspace(0, 1.6, 400)
    table = np.stack([np.interp(x, [s[0] for s in stops], [s[1][i] for s in stops]) for i in range(3)], 1).astype(np.float32)
    table[0] = 0
    return lambda h: table[(np.clip(h, 0, 1.6) * (399 / 1.6)).astype(np.int32)]


# light on a car: the edge of the pool shines, the depth has the colour
NEON = ramp((0, 0 * CORAL), (.10, .85 * rgb(1, .30, .05)), (.28, CORAL), (.8, .62 * CORAL), (1.6, .8 * EMBER))
NEONS = (ramp((0, 0 * CORAL), (.10, .9 * rgb(1, .06, .02)), (.28, rgb(1, .05, .025)), (.8, .7 * rgb(1, .03, .02)), (1.6, .8 * EMBER)), NEON,      # low, middle, high
         ramp((0, 0 * CORAL), (.10, rgb(1, .52, .10)), (.28, rgb(1, .30, .06)), (.8, .7 * rgb(1, .22, .05)), (1.6, .8 * CORAL)))
PINK = ramp((0, 0 * CORAL), (.10, .8 * rgb(1, .10, .10)), (.28, rgb(1, .05, .16)), (.8, .75 * FLAMINGO), (1.6, .5 * FLAMINGO))
PINKS = (ramp((0, 0 * CORAL), (.10, .8 * rgb(1, .02, .16)), (.28, rgb(.90, 0, .24)), (.8, rgb(.62, 0, .24)), (1.6, .5 * FLAMINGO)), PINK,
         ramp((0, 0 * CORAL), (.10, rgb(1, .24, .12)), (.28, rgb(1, .12, .15)), (.8, .8 * rgb(1, .06, .16)), (1.6, .5 * FLAMINGO)))
SEA = ramp((0, 0 * TURQ), (.10, FOAM), (.26, TURQ), (.8, rgb(0, .66, .80)), (1.6, rgb(0, .32, .80)))
SEAS = (ramp((0, 0 * TURQ), (.10, rgb(.05, .75, 1)), (.26, rgb(0, .46, .95)), (.8, rgb(0, .30, .95)), (1.6, rgb(0, .13, .75))), SEA,
        ramp((0, 0 * TURQ), (.10, rgb(.40, 1, .92)), (.26, rgb(.08, 1, .72)), (.8, rgb(0, .92, .74)), (1.6, rgb(0, .62, .86))))


def by_tune(looks, m, h):
    """Depth to colour, the colour of the note that sounds."""
    n = 2 * tune(m)
    low, high, x = (looks[0], looks[1], n) if n <= 1 else (looks[1], looks[2], n - 1)
    return low(h) if x < .02 else high(h) if x > .98 else low(h) * np.float32(1 - x) + high(h) * np.float32(x)


NIGHTSEA = ramp((0, 0 * TURQ), (.12, rgb(0, .17, .48)), (.35, rgb(0, .075, .42)), (1.0, rgb(0, .03, .32)), (1.6, rgb(.02, .01, .22)))


# ── hits ──────────────────────────────────────────────────────────────────────────────────
def bumper(r, m, light, colour=GOLD, run=.34):
    """The kick: the nose hits the road, and the line of light runs to the back."""
    i, ago = since(KICKS, m)
    if ago < .45:
        x = ago / run
        r.ceiling += (light * math.exp(-ago / .13) * bump(BACK - x * .9, .13 + .10 * x))[..., None] * colour


def chrome(r, m, light, colour=CHROME, wide=.12, decay=.09, track=None):
    """The snare: the two long sides of the car, all of them at once."""
    s = hit(SNARES if track is None else track, m, decay)
    if s > .02:
        r.ceiling += (light * s * np.clip((np.abs(ACROSS) - (1 - wide - .10 * s)) * 14, 0, 1))[..., None] * colour


def lamp(c, row, u, light, colour, wide=.24, deep=.95):
    """A round light on the ceiling, half a metre and more."""
    c += (light * np.clip(1.5 - 1.5 * np.sqrt(((ACROSS - u) / wide) ** 2 + ((ROW - row) / deep) ** 2), 0, 1))[..., None] * colour


def cats_eyes(r, m, light=.8, colour=GOLD, wide=.035):
    """The hats: a spark on each side of the triangle, one place further down with every sixteenth, at the tip when the bar is over."""
    i, ago = since(HATS, m)
    if ago < .11 and not LOUD[i]:
        at = ((HATS[i] - T.time(1)) / SIX + .5) % 16 // 1 / 16
        r.triangle += (light * math.exp(-ago / .045) * bump(TIP - .05 - .9 * at, wide) * ~EDGE)[:, None] * (colour + (CHROME - colour) * math.exp(-ago / .02))


def hey(r, m, light=1.0, colour=GOLD):
    """Two and four: the open hat, a stroke down both sides of the triangle, and the shout in it, which opens a tenth of a second later."""
    i, ago = since(HEYS, m)
    if ago < .30:
        shout = float(ease(ago, .05, .13) * (1 - ease(ago, .17, .27)))
        r.triangle += (light * ~EDGE * (math.exp(-ago / .045) + .6 * shout * bump(TIP - .5, .02 + .10 * shout)))[:, None] * colour


def riff(r, m, light=1.0, colour=GOLD):
    """The horn line: one gold spark, high at the booth corners, low at the tip, and a spot over the booth for each note."""
    i, ago = since(RIFF, m)
    if ago < .22:
        x = light * math.exp(-ago / .09)
        side = 1 if i % 2 else -1
        r.triangle += (x * bump(TIP - (1 - HIGH[i]) * .8 - .08, .13) * (TRI_U * side > 0) * ~EDGE)[:, None] * (colour + (CHROME - colour) * math.exp(-ago / .03))
        r.triangle += (x * .8 * bump(TRI_U - side * (.2 + .6 * HIGH[i]), .10) * EDGE)[:, None] * colour
        r.heads.aim(MID, [[z * .7, 2.43, -.3] for z in (2.4, .9, -.9, -2.4)])
        r.heads.dim[8 + i % 4] = x
        r.heads.paint(MID, "orange")


def indicator(t, side, x, light, colour=GOLD):
    """The turn signal of this car, on the edge over the booth: it fills from the middle to one side. x: 0..1 how far"""
    s = TRI_U * side
    t += (light * np.clip((x * 1.15 - s) * 9, 0, 1) * (s > .03) * (.35 + .65 * np.clip(s, 0, 1)) * EDGE)[:, None] * colour


# ── heads: where they point is decided once, and changed only while they are dark ─────────
AIMS = {
    "lamps": (np.array([-4, -2, -1, 0, 0, 1, 2, 4.0]), 3.2),                      # straight at the back wall, over the crowd: headlights
    "sides": (np.array([-67, -58, -50, -43, 43, 50, 58, 67.0]), 3.0),             # four spots on each side wall
    "fan": (np.array([-66, -47, -28, -9, 9, 28, 47, 66.0]), 3.0),
}
AIMED = [(1, "lamps"), (9.02, "sides"), (16.95, "lamps"), (28.05, "sides"), (44.7, "fan"), (58.5, "sides"), (62.9, "lamps"), (72.4, "fan"), (80.6, "sides"), (84.6, "fan"), (89.5, "lamps")]
LEFT, RIGHT = [7, 6, 5, 4], [0, 1, 2, 3]                 # from the far end of each side to the middle


def heads(r, m, light, colour, turn=0.0):
    """light: one number or eight, from the crowd's right to their left."""
    az, dip = AIMS[[n for b, n in AIMED if m.bar >= b][-1] if m.bar >= 1 else "lamps"]
    h = r.heads
    h.az[BOOTH], h.dip[BOOTH], h.dim[BOOTH] = az + turn, dip, light
    h.paint(BOOTH, colour)


def shelf(r, light, colour="orange", wide=.7):
    """The middle heads: four spots in a row on the wall over the booth. Nothing depends on them."""
    r.heads.aim(MID, [[x * wide, 2.43, -.3] for x in (2.4, .9, -.9, -2.4)])
    r.heads.dim[MID] = light
    r.heads.paint(MID, colour)


def walls(r, m, side, light, colour, rest=0.0):
    """One spot on the side the car leans to, that hops on with every wobble."""
    d = np.full(8, rest)
    i, ago = since(WOBBLE, m)
    who = LEFT if side < 0 else RIGHT
    d[who[(i % 6) if i % 6 < 4 else 6 - i % 6]] = light * (1 if ago < .5 else max(.4, 1.5 - ago))
    heads(r, m, d, colour)


def side_of(bar, first):
    return -1 if int(bar - first) % 2 == 0 else 1


# ── 0:00 on the curb ──────────────────────────────────────────────────────────────────────
def switched_on(ago):
    """A lamp for a brass stab: on, and it opens as the chord does, a quarter second, off; then the chord's quiet echo."""
    return float(np.clip(ago / .012, 0, 1) * (1 - .25 * ease(ago, .02, .06) + .25 * ease(ago, .08, .16)) * np.clip(1 - (ago - .19) / .05, 0, 1) + .12 * np.clip((ago - .26) / .02, 0, 1) * np.clip(1 - (ago - .36) / .05, 0, 1))


CURB = [("tube", 0), ("tube", 1), ("tube", 2), ("tube", 2), ("tube", 3),                                            # the car
        ("lamp", 4.6, -.30), ("lamp", 4.6, -.78), ("lamp", 4.6, .30), ("lamp", 4.6, .78),                              # the street
        ("lamp", 1.8, -.30), ("lamp", 1.8, -.76), ("lamp", 1.8, .30), ("lamp", 1.8, .53), ("lamp", 1.8, .76),          # and closer
        ("head", 7, 6), ("head", 5, 4), ("head", 3, 2), ("head", 1, 0)]                                                # its lights


def on_the_curb(q, m, r):
    """A black garage. Every stab switches on one piece of chrome, and only that: left, left, right, right.
    First the trim on the triangle, then lamps over the street, then closer, then two and two its own headlights. The yelp is a coral spark."""
    i, ago = since(STABS, m)
    beams = np.zeros(8)
    if i >= 0:
        what, *at = CURB[min(i, len(CURB) - 1)]
        x = switched_on(ago)
        if what == "tube":
            r.triangle += (x * TUBES[at[0]])[:, None] * (GOLD + (CHROME - GOLD) * math.exp(-ago / .05))
        elif what == "lamp":
            lamp(r.ceiling, *at, x, GOLD + (CHROME - GOLD) * math.exp(-ago / .05), .38, 1.9)
        else:
            beams[at] = .9 * x
    cats_eyes(r, m, .30, CORAL)
    if int(m.bar) in (2, 4) and six(m) > 13.6:           # the yelp
        x = (six(m) - 13.6) / 2.4
        r.triangle += (bump(TRI_U - (1.8 * x - .9), .13) * EDGE * (1 - x) ** .5)[:, None] * CORAL
    heads(r, m, beams, "orange")


def frame(c, row, u, light, colour, high=1.0, wide=.33):
    """A neon sign: a box of glass tube, three strips deep."""
    y, x = np.abs(ROW - row), np.abs(ACROSS - u)
    c += (light * ((np.abs(y - high) < .5) * (x < wide) + (y < high - .4) * (.22 * (x < wide) + (np.abs(x - wide + .03) < .035))))[..., None] * colour


def neon_street(q, m, r):
    """The plucked line comes in: coral signs left and right, that the car passes. A high note is a sign on the
    left, a low one on the right; every bar they are further back. The stabs stay gold, on the trim."""
    ks = np.searchsorted(PLUCKS, m.pos + 1e-4, "right") - 1
    for k in (ks, ks - 1):
        if k >= 0:
            ago = m.pos - PLUCKS[k]
            strike = 1.0 if ago > .11 or ago < .035 or .06 < ago < .085 else .6          # neon stutters as it starts
            left = k % 2 == 0
            row = (1.0, 3.5, 6.0)[min(2, k // 4)] + (.5 if k % 4 > 1 else 0) * (k // 4 < 2)
            frame(r.ceiling, row, -.52 if left else .52, strike * math.exp(-max(0, ago - .32) / .25), CORAL if left else FLAMINGO, 1.0, .42)
    i, ago = since(STABS, m)
    r.triangle += (switched_on(ago) * TUBES[int((m.beat + .1) % 4)])[:, None] * GOLD
    cats_eyes(r, m, .45, CORAL)
    if q.bar > 1.5:                                       # a truck comes the other way, loud and only air
        x = float((q.bar - 1.5) / .75)
        r.ceiling += (.30 * bump(BACK - 1.5 * x + .25, .20) * bump(ACROSS - .5, .5) * (x < 1.2))[..., None] * CHROME


def ignition(q, m, r):
    """The starter: a light that can't get round the triangle, the needles come up along the first strip.
    On the kick (12.96 s) the engine catches: headlights. Two pumps on the gas, and dark for one breath."""
    s = six(m)
    if s < 10:
        i, ago = since(COUGHS, m)                        # six coughs, and each gets it a bit further round
        turn = .16 * (i + 1 - math.exp(-ago / .07))
        d = (np.arange(TRI) / TRI - turn) % 1
        r.triangle += ((.12 + .75 * math.exp(-ago / .09)) * np.exp(-d * 7) * (.8 + .2 * np.sin(d * 40)))[:, None] * GOLD
        r.ceiling[0] += (.45 * np.clip((s / 9 * 2.0 - (ACROSS[0] + 1)) * 12, 0, 1) * (np.abs((ACROSS[0] * 8) % 1 - .5) < .33))[:, None] * CORAL
    elif s < 15.2:
        ago = (s - 10) * SIX
        rev = max(math.exp(-(s - a) * SIX / .10) if s >= a else 0 for a in (10, 12, 14))
        r.ceiling += ((.75 * math.exp(-ago / .25) + .22 * rev) * bump(BACK, .35) * (.3 + .7 * bump(np.abs(ACROSS) - .62, .28)))[..., None] * GOLD
        r.triangle += (.45 + .45 * math.exp(-ago / .2)) * GOLD * (1 - .6 * TIP[:, None])
        heads(r, m, np.array([1, 1, 0, 0, 0, 0, 1, 1]) * (.35 + .5 * rev), "orange")
        return
    heads(r, m, 0, "orange")


# ── 0:14 cruising ─────────────────────────────────────────────────────────────────────────
STEP = np.sort(np.r_[KICKS[[abs((k - T.time(1)) / T.bar_s % 1) < .01 or abs((k - T.time(1)) / T.bar_s % 1) > .99 for k in KICKS]], SNARES])
STEP = STEP[((STEP > T.time(9) - .01) & (STEP < T.time(17) - .1)) | ((STEP > T.time(45) - .01) & (STEP < T.time(53) - .1)) | ((STEP > T.time(81) - .01) & (STEP < T.time(85) - .1))]
PLACE = np.tile([-.27, -.73, .27, .73], len(STEP) // 4).astype(np.float32)[:, None]      # two steps left, two steps right


def panel(m, wide, front=None, mirror=False):
    """The dancer: a pane of light a quarter of the room wide, from the nose to the back, that does the two-step.
    front: how many strips of it are lit, from the nose."""
    x = glide(STEP, PLACE, m, .09, .34, .022)
    if mirror:                                           # the back half of the room is the partner
        x = np.where(ROW > 3.5, -x, x)
    p = np.clip((wide - np.abs(ACROSS - x)) * 16, 0, 1)
    return p if front is None else p * np.clip(front - ROW, 0, 1)


def deep_bass(m):
    """How many strips the bass is long: the high note (82 Hz) is short, the low one fills the car."""
    s, bar = six(m), (int(m.bar) - 9) % 4
    up = (bar == 0 and s < 12.4) or (bar == 2 and s >= 12)
    edge = 12.4 if bar == 0 else (12 if bar == 2 else 0)
    x = float(ease((s - edge) * SIX / .10)) if (bar == 0 and s >= edge) or (bar == 2 and s >= edge) or (bar == 3) else 1.0
    if bar == 3:
        x = float(ease(s * SIX / .10))
    return (8 - 4 * x if bar == 2 else 4.2) if up else (4.2 + 3.8 * x if bar in (0, 3) else 8.0)


def cruise(q, m, r):
    """The two-step, as plain as it can be: one pane of coral, kick and snare to the left, kick and snare to the right,
    leaning back. When the bass goes up it draws in to the nose. The indicators do the same dance.
    The second time around it leaves footprints, and the snares throw spots on the wall it steps to."""
    again = q.bar >= 4
    k, ago = since(STEP, m)
    hop = hit(KICKS, m, .12) if since(KICKS, m)[1] < ago - .1 else 0.0         # the extra kick on two-and: a hop on the spot
    long = deep_bass(m)
    p = panel(m, .27 + .07 * hop, long)
    glow = .52 + .24 * math.exp(-ago / .12) + .2 * hop + .48 * hit(NOTES, m, .08)
    r.ceiling += (glow * p)[..., None] * CORAL
    if again:
        for n in (1, 2):                                 # where it stood before
            if k - n >= 0:
                r.ceiling += (.24 / n * np.clip((.25 - np.abs(ACROSS - PLACE[k - n, 0])) * 16, 0, 1) * np.clip(long - ROW, 0, 1) * math.exp(-ago / .8))[..., None] * EMBER * 1.6
    x = m.phase(4)                                       # a street lamp passes over us, once a bar, on the free side
    side = -np.sign(PLACE[k, 0])
    r.ceiling += (.20 * bump(BACK - 1.3 * x + .15, .10) * np.clip((ACROSS * side - .15) * 5, 0, 1))[..., None] * GOLD
    chrome(r, m, .85 if again else .7)
    hey(r, m, .75 if again else .6, CORAL)
    cats_eyes(r, m, .7 if again else .55)
    s = -1 if k % 4 < 2 else 1
    indicator(r.triangle, s, min(1, ago / .22), (.8 if again else .6) * max(.12, 1 - max(0, ago - .3) / .35))
    d = np.zeros(8)
    if k % 2:
        d[LEFT if s < 0 else RIGHT] = (.8 if again else .35) * math.exp(-ago / .45)
    heads(r, m, d, "orange")


# ── 0:27 brass ────────────────────────────────────────────────────────────────────────────
def chevron(u, way, x):
    """An arrow over the whole ceiling, to the left or right."""
    return np.clip(1.4 - np.abs((ACROSS - u) * way - x + np.abs(ROW - 3.5) * .17) * 11, 0, 1)


def sign(bar, n, x):
    """The gold of the brass, one for each chord, (8, 200): n 0..3 is near left, far left, near right, far right. They change shape every bar."""
    side = -1 if n < 2 else 1
    far = n in (1, 3)
    if bar == 0:                                         # a lamp
        return np.clip(1.6 - 1.6 * np.sqrt(((ACROSS - side * (.70 if far else .26)) / .30) ** 2 + ((ROW - (4.6 if far else 1.6)) / 2.2) ** 2), 0, 1)
    if bar == 1:                                         # an arrow
        return chevron(side * (.45 if far else .05), side, .2)
    if bar == 2:                                         # two lamps, front and back
        return np.clip(1.5 - 1.5 * np.sqrt(((ACROSS - side * (.74 if far else .30)) / .22) ** 2 + ((np.abs(ROW - 3.5) - 2.4) / 1.4) ** 2), 0, 1)
    return np.clip((.095 - np.abs(ACROSS - (-.28, -.78, .28, .78)[n])) * 26, 0, 1)      # pillars from the nose to the back


WALK = {3: 0, 5: 1, 7: 2, 9: 3, 11: 0, 13: 1, 15: 2}     # the chords are pairs round a clap: two steps left, two steps right


def chord(m):
    """(where in WALK, seconds ago, how much light) of the brass chord that sounds. Two of them are twice as long, and between all of them is nothing."""
    i, ago = since(BRASS, m)
    s = round((BRASS[i] - T.time(1)) / SIX) % 16 if i >= 0 else 0
    long = .17 if s in (5, 13) else .085
    return WALK.get(s, 3), ago, float(np.clip(1 - (ago - long) / .03, 0, 1)) if i >= 0 else 0.0


def headlights(r, m, n, x):
    """Two of the eight heads for each chord, on the side where it is."""
    d = np.zeros(8)
    d[[[5, 4], [7, 6], [3, 2], [1, 0]][n]] = .55 * x
    heads(r, m, d, "orange")


def brass_band(q, m, r, home=0):
    """One kick a bar, three claps, and gold: every chord switches on one lamp, near left, far left, near right, far right, and when it
    is over it is black. The claps are chrome. In every second bar a line climbs from the booth to the back under all that, and then
    the band breathes in: nothing at all, but for one pilot light."""
    bar, s = int(q.bar) % 4, six(m)
    n, ago, x = chord(m)
    if x > 0 and s < 15.99:
        light = GOLD + (CHROME - GOLD) * math.exp(-ago / .03)
        r.ceiling += (.95 * x * sign((bar + home) % 4, n, x))[..., None] * light
        r.triangle += (.95 * x * KEYS[n])[:, None] * light
    headlights(r, m, n, x)
    chrome(r, m, .9, CHROME, .16, .05, CLAPS)
    if bar % 2 == 1:
        if 1 < s < 12.6:                                 # an octave in three beats
            y = 7.4 * float(ease(s, 1, 12.6)) ** 1.2
            r.ceiling += ((.16 + .20 * y / 7) * np.clip(1.1 - np.abs(ROW - y), 0, 1) * (np.abs(ACROSS) < .16 + .10 * y))[..., None] * (CORAL if not home else rgb(0, .35, 1))
        if s >= 13.1:
            r.triangle += (.35 * bump(1 - TIP, .06))[:, None] * CORAL
    k = m.pos - T.time(int(m.bar))                       # the kick on the one: the nose comes down
    if k < .5:
        colour = CORAL if not home else rgb(0, .25, .9)
        r.ceiling += ((.25 if home else .8) * math.exp(-k / .13) * bump(BACK - .9 * k, .16 + .2 * k))[..., None] * colour
        r.triangle += (.9 * math.exp(-k / .10)) * colour


def nassau_band(q, m, r):
    """The brass again, but now it stands on the water: every lamp has a reflection that swims, and the kick is blue."""
    brass_band(q, m, r, 2)
    if chord(m)[2] > 0:
        gold = r.ceiling.max(2)
        swim = np.roll(gold[::-1], int(6 * math.sin(m.beat * TAU / 2)), 1) * (.5 + .5 * np.sin(ROW * 2.4 + m.beat * TAU))
        r.ceiling += (.22 * swim)[..., None] * rgb(0, .14, .75) * (1 - np.clip(gold, 0, 1)[..., None])


# ── 0:34 the first build ──────────────────────────────────────────────────────────────────
def jacks(q, m, r):
    """A kick on every beat, and every kick jacks the car up by one strip, from the nose to the back: one comes in from
    the left, the next too, then two from the right. The whole bonnet creeps from red to coral with the rising sub."""
    n, x = int(q.beat), q.beat % 1
    for k in range(min(n + 1, 8)):
        side = -1 if k % 4 < 2 else 1
        came = float(spring((q.beat - k) * T.beat_s, .10, .40)) if k == n else 1.0
        on = np.clip((came * 2 - (1 + side * ACROSS[0]) + .02) * 12, 0, 1)
        light = (.20 + .30 * q.u) * (1 + (1.6 * math.exp(-x / .16) if k == n else .25 * math.exp(-x / .10)))
        r.ceiling[k] += (light * on)[:, None] * (EMBER * 1.4 * (1 - q.u) + CORAL * q.u)
    c, ago, light = chord(m)                             # between the kicks the brass goes on
    if light:
        r.triangle += (.95 * light * KEYS[c])[:, None] * (GOLD + (CHROME - GOLD) * math.exp(-ago / .03))
    r.triangle += (.28 * math.exp(-x / .1) * EDGE)[:, None] * CORAL
    headlights(r, m, c, light)


def pumps(q, m, r):
    """Sixteenths: the pumps run hot. Every strip shakes left and right against its neighbour, and all of it is
    squeezed from the walls to one thin line down the middle, brighter and brighter. Then the sub reaches the top."""
    n = q.beat * 4
    way = np.where((ROW.astype(int) + int(n)) % 2 == 0, 1, -1)
    kick = float(1 - ease((n % 1) / .55))
    wide = 1.0 - .90 * q.u ** .8
    x = way * (.05 + .10 * wide) * (.35 + .65 * kick)
    c = np.clip((wide - np.abs(ACROSS - x)) * 14, 0, 1)
    glow = .50 + .5 * q.u
    r.ceiling += (glow * c * (.55 + .45 * (way > 0)))[..., None] * (CORAL + (rgb(1, .30, .06) - CORAL) * q.u ** 2)
    d = np.abs(TRI_U)
    r.triangle += ((.35 + .5 * q.u) * np.clip((1 - q.u * .9 - d) * 8, 0, 1) * (.6 + .4 * (((TIP * 6).astype(int) + int(n)) % 2)))[:, None] * CORAL
    heads(r, m, 0, "orange")


# ── 0:41 the fake-out ─────────────────────────────────────────────────────────────────────
def hula(c, u, sway, light, row=1):
    """The hula girl on the dashboard: a base, hips, a head. Hand-sized, on three strips."""
    for k, (x, wide, colour) in enumerate(((0, .11, TURQ), (1.0, .15, TURQ), (-.35, .06, GOLD))):
        c[row + k] += (light * np.clip((wide - np.abs(ACROSS[0] - u - x * sway)) * 40, 0, 1))[:, None] * colour


def dashboard(q, m, r):
    """41.03 s: everybody waits for the drop, and all that is left of the room is the doll on the dashboard,
    dancing to the wobble, hips left and right with every sixteenth. It is the first turquoise of the night.
    In the second bar it takes two steps left and two right. In the third the indicator ticks along with the hats,
    left, left, right, right, and two more dolls have heard about it."""
    k = m.pos - T.time(25)
    if k < .30:                                          # what is left of the kick
        r.triangle += (.8 * math.exp(-k / .06)) * CORAL
    i, ago = since(WOBBLE, m)
    if i < 0:
        return heads(r, m, 0, "orange")
    way = 1 if i % 2 else -1
    sway = way * .13 * (2 * float(ease(ago / .085)) - 1)
    b = q.beat - 4
    x = 0.0
    if b >= 0:
        k, f = int(b % 4), float(spring((b % 1) * T.beat_s, .08, .3))
        spots = (0, -.27, -.54, .27, .54)
        a = spots[k] if k else (0 if b < 4 else .54)
        x = a + (spots[k + 1] - a) * f
    if b >= 0:                                           # in the first bar she is alone, down on the dashboard: that is the screen
        hula(r.ceiling, x, sway, .45 + .55 * math.exp(-ago / .05))
    if b >= 4:
        for n, side in enumerate((-1, 1)):
            hula(r.ceiling, x + side * .42, -sway, (.25 + .5 * math.exp(-ago / .05)) * float(ease(b - 4 - n, 0, .3)), 4)
        s = -1 if b % 4 < 2 else 1
        indicator(r.triangle, s, min(1, (b % 1) * T.beat_s / .2), .7 * float(np.clip(1.5 - (b % 1) * 2.2, 0, 1)))
    heads(r, m, 0, "orange")


def mouth(c, open_, wide, light, colour, inside=.12):
    """Two lips across the whole ceiling."""
    arc = np.sqrt(np.clip(1 - (ACROSS / wide) ** 2, 0, 1))
    y = np.abs(ROW - 3.5)
    lip = np.clip(1.25 - np.abs(y - .45 - 2.9 * open_ * arc) / .75, 0, 1) * (np.abs(ACROSS) < wide)
    c += (light * np.maximum(lip, inside * (y < 2.9 * open_ * arc) * (arc > 0)))[..., None] * colour


def says(m, first=0):
    """(number, 0..1 how far, width) of the syllable that sounds, None between them."""
    s = six(m)
    for k, (a, b, wide) in enumerate(SYLLABLES):
        if k >= first and a <= s < b:
            return k, (s - a) / (b - a), wide
    return None


def talks(q, m, r):
    """The car says something. Five syllables, five shapes of one mouth, coral, and black between them."""
    w = says(m)
    if w:
        k, x, wide = w
        o = math.sin(math.pi * min(1, .15 + x * .95)) ** .7 * (.55, 1, .5, .9, .7)[k]
        mouth(r.ceiling, o, wide, .25 * (1 - .4 * x) * (1, 1, .5, 1, .5)[k], CORAL)      # the lips themselves are on the screen
        r.triangle += (.8 * (1, 1, 0, 1, 0)[k] * np.clip((o * 1.1 - (1 - TIP)) * 8, 0, 1))[:, None] * CORAL
    heads(r, m, 0, "orange")


# ── 0:48 drop 1: hydraulics ───────────────────────────────────────────────────────────────
def first_beat(r, m, at, colour, light=1.0):
    """The first moment of a drop: everything, once."""
    ago = m.pos - T.time(at)
    if 0 <= ago < .5:
        r.ceiling += light * math.exp(-ago / .09) * colour
        r.triangle += light * math.exp(-ago / .12) * colour


def bounce(q, m, r):
    """The tray. Kick: the nose goes down and all the light runs to the booth. Snare: it comes up and the light runs over our heads to
    the back; two hits leaning left, two leaning right. Every cut of the growl throws the light over to the other four strips, and its
    colour is its note: gold at the start of a phrase, coral, red at the end. In every second bar the horns answer, round the triangle."""
    h = tray(m, .26, 1.0, .55, .12, .9, .35)
    r.ceiling += 1.15 * thrown_over(by_tune(NEONS, m, h), shaken(m, .42))
    drums_and_horns(r, m, .7 if six(m) < 6 else .4, GOLD)
    first_beat(r, m, 29, rgb(1, .34, .12))
    walls(r, m, side_of(m.bar, 29), .8, "orange")


def drums_and_horns(r, m, kick, colour, hats=.8, horns=1.0):
    """What is the same in all drops: who plays what. At sea all of it has the colour of the sea, and only the horns are gold."""
    sea = m.bar > 67
    bumper(r, m, kick, colour)
    chrome(r, m, 1.0, SPRAY if sea else CHROME)
    if not (m.bar % 4 >= 1.99 and m.bar % 1 >= .56 and since(RIFF, m)[1] < .3):
        cats_eyes(r, m, hats, FOAM if sea else GOLD)      # while the horns play the hats are on the road only
    hey(r, m, .9, FOAM if sea else GOLD)
    riff(r, m, horns)


def brass_answer(q, m, r):
    """Half a bar in which the bass is one long note with brass on it: the light lies still and turns to gold,
    first the left half of the car, then, on beat four, the right."""
    s = six(m)
    side = -1 if s < 13 else 1
    ago = (s - (8 if side < 0 else 13)) * SIX
    p = np.clip((ACROSS * side - .06) * 9, 0, 1) * (.55 + .45 * (ROW % 2 == 0))
    r.ceiling += (p * (.62 + .38 * math.exp(-ago / .12)))[..., None] * (GOLD + (CHROME - GOLD) * math.exp(-ago / .08))
    r.triangle += ((TRI_U * side > .03) * (.6 + .4 * math.exp(-ago / .1)))[:, None] * GOLD
    chrome(r, m, .8)
    heads(r, m, 0, "orange")


def lean(q, m, r):
    """The same riff, and now the car only rolls: hard left, harder left, hard right, harder right.
    From the floor half of the room is coral and the other half is night, and they change places."""
    h = tray(m, .20, 1.0, 1.15, .14, .5, 1.0)
    r.ceiling += 1.15 * thrown_over(by_tune(NEONS, m, h), shaken(m, .45))
    drums_and_horns(r, m, .7, GOLD)
    walls(r, m, side_of(m.bar, 29), 1, "orange")


def dive(q, m, r, look=NEON, colour=GOLD, wheel="orange"):
    """Two kicks, and then a siren falls and the bass is gone: the tray tips over the back, all light runs out of the
    room, and one line of gold goes slowly down the car after it."""
    s = six(m)
    if s < 8.2:
        r.ceiling += .85 * look(tray(m, .20, .8, .4, .15, .9))
        hey(r, m, .8, colour)
        cats_eyes(r, m, .7, colour)
        bumper(r, m, .8)
    else:
        x = (s - 8.2) / 7.8
        r.ceiling += .8 * (1 - x) * look(.35 - 2.6 * x + 1.9 * (BACK - .35) + .12 * np.cos(TAU * ACROSS * 1.5 + s * 1.6))
        y = .02 + .95 * x ** 1.4
        r.ceiling += (.9 * np.clip(1 - np.abs(BACK - y) / .11, 0, 1) * np.clip((1.02 - .75 * x - np.abs(ACROSS)) * 10, 0, 1))[..., None] * colour
        r.triangle += (.8 * (1 - x) * bump(TIP - x, .15))[:, None] * colour
    chrome(r, m, .9)
    heads(r, m, 0, wheel)


def three_wheels(q, m, r):
    """61.60 s. One held hit, and the car stands on three wheels: the room cut from corner to corner, light on one side,
    night on the other, and nothing moves but the creak in the springs. At bar 41 it does it again on the other corner, for one beat only."""
    way = 1 if m.bar < 39 else -1
    ago = q.beat * T.beat_s
    tilt = float(spring(ago, .10, .30))
    d = (BACK - .5) * 1.15 + ACROSS * way * (.25 + .75 * tilt) * .8 + .012 * math.sin(ago * 60) * math.exp(-ago / .3)
    r.ceiling += (.80 + .20 * math.exp(-ago / .15)) * PINK(d * 1.3 + .12)
    glint = hit(HATS, m, .08) if ago > .3 else 0.0
    r.ceiling += (np.clip(1 - np.abs(d) / (.085 + .05 * glint), 0, 1) * (.75 + .25 * math.exp(-ago / .1)))[..., None] * CHROME
    t = TRI_U * way + .5 * (TIP - .5)
    r.triangle += (.95 * np.clip(t * 9, 0, 1))[:, None] * FLAMINGO + (np.clip(1 - np.abs(t) / .10, 0, 1))[:, None] * CHROME
    first_beat(r, m, m.bar - q.bar, rgb(1, .20, .12), .9)
    d = np.zeros(8)
    d[RIGHT if way > 0 else LEFT] = 1
    heads(r, m, d, "magenta")


def vowels(m):
    """(which, 0..1 how far) of the two vowels on this beat: open, shut, open, shut. (41:2, 76:4, 84:4)"""
    x = (m.beat % 1) * 2
    return int(x), max(0.0, (x % 1 - .14) / .80)


def interrupts(q, m, r):
    """68.9 s. The car says something: two vowels, and the room holds its breath for them."""
    k, x = vowels(m)
    if x < 1:
        o = math.sin(math.pi * x) ** .7
        r.triangle += (.9 * np.clip((o * 1.15 - (1 - TIP)) * 8, 0, 1))[:, None] * FLAMINGO
        mouth(r.ceiling, o, .9 if k else .6, .3, FLAMINGO)
    heads(r, m, 0, "magenta")


def slow_roll(q, m, r):
    """The growl gets lazy: long pulls, then a run, then long ones. So the waves get big, two across the room, and roll
    from side to side under the two-step. The night has turned from coral to flamingo."""
    h = tray(m, .22, .62, .75, .28, .35, .8)
    r.ceiling += .95 * thrown_over(by_tune(PINKS, m, h * 1.15), shaken(m, .5))
    drums_and_horns(r, m, .75, rgb(1, .30, .16))
    walls(r, m, (side_of(m.bar, 38) if m.bar < 41 else side_of(m.bar, 42)) if m.bar % 41 > .99 else (1 if m.bar > 41 else -1), 1, "magenta")


def horns_hit(q, m, r, sea=False):
    """Everybody stops for the horns: a high bass note, then a brass stab with the bottom cut out from
    under it (gold, wall to wall), and the sub comes back in from the nose like a wave."""
    s = six(m)
    main = TURQ if sea else FLAMINGO
    chrome(r, m, 1.0)
    if s < 11:
        ago = (s - 8.4) * SIX
        p = np.clip((.20 + .1 * math.exp(-max(0, ago) / .1) - np.abs(np.abs(ACROSS) - .5)) * 12, 0, 1) * (ROW < 4)
        r.ceiling += (.7 * p)[..., None] * main
        r.triangle += .4 * main
    elif s < 13.6:
        ago = (s - 11) * SIX
        light = GOLD + (CHROME - GOLD) * math.exp(-ago / .07)
        r.ceiling += (np.clip((np.abs(((ACROSS + 1) * 2) % 1 - .5) - .16) * 12, 0, 1) * (.8 + .2 * math.exp(-ago / .1)))[..., None] * light
        r.triangle += light
        heads(r, m, 0, "orange")
        return
    else:
        x = (s - 13.6) / 2.4
        r.ceiling += (.9 * np.clip((1.3 * x - BACK) * 5, 0, 1) * (1 - .3 * x))[..., None] * main
        r.triangle += .5 * main
    heads(r, m, 0, "orange")


# ── 1:15 the pier ─────────────────────────────────────────────────────────────────────────
def harbour(q, m, r):
    """The groove comes back in gold, and it has found a partner: the front of the room steps left while the back
    steps right, and they pass each other in the middle. Harbour lights: the indicators are both on when they meet."""
    k, ago = since(STEP, m)
    hop = hit(KICKS, m, .12) if since(KICKS, m)[1] < ago - .1 else 0.0
    p = panel(m, .29 + .07 * hop, None, True)
    lit = np.where(ROW < deep_bass(m), 1, .4)
    hey(r, m, .8)
    cats_eyes(r, m, .75)
    r.ceiling += ((.56 + .26 * math.exp(-ago / .12) + .2 * hop + .46 * hit(NOTES, m, .08)) * p * lit)[..., None] * np.where(ROW[..., None] > 3.5, rgb(1, .30, .02), rgb(1, .47, .03))
    chrome(r, m, .95)
    s = -1 if k % 4 < 2 else 1
    x, fade = min(1, ago / .22), max(.12, 1 - max(0, ago - .3) / .35)
    indicator(r.triangle, s, x, .85 * fade)
    if k % 2:
        indicator(r.triangle, -s, x, .5 * fade, CORAL)
    d = np.zeros(8)
    d[[7, 3] if s < 0 else [0, 4]] = .8 * math.exp(-ago / .5)
    heads(r, m, d, "orange")


def off_the_pier(q, m, r):
    """The road ends. On the one of bar 49 the gold is gone and the same groove floats: night sea, blue and dim, that
    leans left for two steps and right for two, slowly, as a boat does. The last gold is the lantern at the tip."""
    x = glide(STEP, PLACE, m, .30, 1.2, .05)
    sea = .10 + .10 * math.sin(m.beat * TAU / 8)
    h = sea + 1.0 * x * ACROSS + .22 * np.cos(TAU * (1.2 * BACK + .5 * ACROSS) - m.beat * TAU / 4) + .10 * np.cos(TAU * (2.1 * ACROSS - .7 * BACK) + m.beat * TAU / 8)
    r.ceiling += (1.15 - .25 * q.u) * NIGHTSEA(h + .12)
    bumper(r, m, .35, rgb(0, .32, .8), .7)
    chrome(r, m, .8, rgb(.15, .50, 1))
    chrome(r, m, .45, rgb(0, .32, .9), .10, .06, NOTES)
    hey(r, m, .7, rgb(0, .40, 1))
    cats_eyes(r, m, .7, rgb(0, .40, 1))
    r.triangle += (.55 * bump(1 - TIP, .10) * (.7 + .3 * hit(SNARES, m, .3)))[:, None] * GOLD + .16 * NIGHTSEA(.3 + TRI_U * float(x[0, 0]))
    k, ago = since(STEP, m)
    d = np.zeros(8)
    d[[4, 5, 3, 2][k % 4]] = .45 * math.exp(-ago / .8)
    heads(r, m, d, "blue")


# ── 1:29 under water ──────────────────────────────────────────────────────────────────────
def drip_at(n):
    """Where the n-th knock lands, -1 .. 1: the screen has it at the same place."""
    return ((n * .618) % 1) * 1.6 - .8


def under_water(q, m, r):
    """The music goes dull because we are under the surface. Light from above, in slow nets; the kicks, in pairs, are
    pressure: a ring from the middle that takes its time. And somebody knocks on the hull, twelve times a bar, each time a lamp somewhere else."""
    t = m.beat
    a = np.sin(3.1 * ACROSS + 2.2 * BACK + t * .35) + np.sin(5.3 * ACROSS - 3.0 * BACK - t * .28) + np.sin(2.0 * ACROSS + 6.0 * BACK + t * .21)
    net = np.exp(-(a / .42) ** 2)
    up = .6 + .4 * q.u
    r.ceiling += ((.06 + .13 * net) * up)[..., None] * (DEEP + (rgb(0, .50, .62) - DEEP) * (.15 + .55 * q.u))
    k = np.searchsorted(KICKS, m.pos + 1e-4, "right")
    dist = np.sqrt((ACROSS * 1.65) ** 2 + ((ROW - 3.5) * .94 / 2) ** 2)
    for at in KICKS[max(0, k - 3):k]:
        ago = m.pos - at
        r.ceiling += (1.0 * math.exp(-ago / .28) * bump(dist - .1 - ago * 2.1, .34 + .25 * ago))[..., None] * rgb(0, .34, .80)
    i = int(np.searchsorted(DRIPS, m.pos + 1e-4, "right"))
    for n in range(max(0, i - 3), i):                    # somebody knocks: a lamp each, from the booth to the back in five knocks
        ago = m.pos - DRIPS[n]
        if ago < .5:
            lamp(r.ceiling, (n * 2) % 7 + .5, drip_at(n), 1.0 * math.exp(-ago / .08), FOAM * up + TURQ * (1 - up), .34 + .5 * ago, 1.7)
    r.triangle += (.7 * hit(DRIPS, m, .06) * bump(TIP - (m.beat * .19) % 1, .10) * ~EDGE)[:, None] * TURQ
    r.triangle += (.06 + .12 * np.exp(-((np.sin(9 * np.arange(TRI) / TRI * TAU / 3 + t * .5) + np.sin(5 * np.arange(TRI) / TRI * TAU - t * .37)) / .4) ** 2))[:, None] * DEEP
    r.triangle += (.8 * math.exp(-(m.pos - KICKS[k - 1]) / .16)) * rgb(0, .20, .6)
    d = np.zeros(8)                                      # one lamp up there, looking for us
    x = 3.5 + 3.5 * math.sin(m.beat * TAU / 24)
    for i in range(8):
        d[i] = .40 * max(0, 1 - abs(i - x))
    heads(r, m, d, "blue")


def surfacing(q, m, r):
    """Air comes back into the music: we rise. The nets run together, faster and lighter, and break into foam."""
    a = np.sin(3.1 * ACROSS + 2.2 * BACK + m.beat * .35) + np.sin(5.3 * ACROSS - 3.0 * BACK - m.beat * .28)
    up = float(q.u ** 1.5)
    net = np.exp(-(a / (.42 + 1.6 * up)) ** 2)
    r.ceiling += ((.14 + .30 * net + .32 * up * net) * (q.u < .97))[..., None] * (DEEP * (1 - up) + rgb(0, .45, .8) * up)
    lift = np.clip((q.u * 1.2 - (1 - BACK)) * 4, 0, 1)
    r.ceiling += (.2 * lift * up)[..., None] * rgb(0, .6, .9)
    r.triangle += ((.12 + .5 * up) * np.clip((q.u * 1.2 - (1 - TIP)) * 5, 0, 1) * (q.u < .97))[:, None] * TURQ
    heads(r, m, 0, "orange")


# ── 1:46 the second build: the tide goes out ──────────────────────────────────────────────
def tide_out(q, m, r):
    """The sea draws back before the big wave, still in its night blue. Every kick pulls it off one more strip, from the back wall towards the booth,
    and what leaves the back piles up in front: over us it gets dark, over the booth it gets high."""
    n, x = int(q.beat), q.beat % 1
    left = 8 - n + (1 - float(ease(x / .45)))            # strips under water
    high = .26 + .60 * q.u ** 1.3
    on = np.clip(left - ROW, 0, 1)
    ripple = .72 + .28 * np.cos(TAU * (1.5 * ACROSS * (-1) ** n + .4 * ROW) + q.beat * TAU / 2)
    r.ceiling += (high * on * ripple * (.55 + .45 * np.exp(-ROW / 3)) * (1 + .5 * math.exp(-x / .2)))[..., None] * (rgb(0, .22, .85) * (1 - q.u) + rgb(0, .62, .82) * q.u)
    r.ceiling += (.8 * np.clip(1 - np.abs(ROW - left + .5) / .8, 0, 1) * math.exp(-x / .35))[..., None] * rgb(.05, .7, 1)     # its edge as it pulls
    c, ago, light = chord(m)
    if light:
        r.triangle += (.95 * light * KEYS[c])[:, None] * (GOLD + (CHROME - GOLD) * math.exp(-ago / .03))
    r.triangle += (.35 * q.u * EDGE)[:, None] * TURQ
    headlights(r, m, c, light)


def tower(q, m, r):
    """Sixteenths: a wall of water on the first strip that trembles left and right, and climbs down the triangle to its
    tip, over the heads of the first row. Behind it the room is empty."""
    n = q.beat * 4
    way = 1 if int(n) % 2 else -1
    cells = .5 + .5 * np.sin(ACROSS[0] * 15 + way * 1.2 * float(ease((n % 1) / .6)))
    for row, k in ((0, 1.0), (1, .55 - .3 * q.u)):
        r.ceiling[row] += (k * (.45 + .5 * q.u) * (.35 + .65 * cells))[:, None] * (TURQ + (FOAM - TURQ) * q.u)
    wet = np.clip((q.u * 1.1 - TIP) * 7, 0, 1)
    r.triangle += ((.35 + .6 * q.u) * wet * (.55 + .45 * np.sin(TRI_U * 12 + way * 1.4)))[:, None] * (TURQ + (FOAM - TURQ) * bump(TIP - q.u * 1.05, .12)[:, None])
    heads(r, m, 0, "cyan")


def talks_again(q, m, r):
    """The car says it again, in turquoise, and somebody at the back answers: one mouth in front, one behind us."""
    k = q.beat * T.beat_s
    if k < .4:
        r.ceiling += (.9 * math.exp(-k / .10) * bump(BACK - k, .25))[..., None] * TURQ
        r.triangle += (.9 * math.exp(-k / .10)) * FOAM
    w = says(m)
    if w and six(m) > .9:
        n, x, wide = w
        o = math.sin(math.pi * min(1, .15 + x * .95)) ** .7 * (.6, 1, .6, 1, .8)[n]
        arc = np.sqrt(np.clip(1 - (ACROSS / wide) ** 2, 0, 1))
        for middle, on in ((1.5, .2 * (n % 2 == 0 or n == 4)), (5.5, n % 2 == 1 or n == 4)):      # in front the screen speaks
            y = np.abs(ROW - middle)
            r.ceiling += (.9 * (1 - .35 * x) * on * np.clip(1.2 - np.abs(y - .3 - 1.3 * o * arc) / .6, 0, 1) * (arc > 0))[..., None] * TURQ
        r.triangle += (.8 * np.clip((o * 1.1 - (1 - TIP)) * 8, 0, 1) * (n % 2 == 0))[:, None] * TURQ
    heads(r, m, 0, "cyan")


def lights_out(q, m, r):
    """113.03 s. One kick: a last flash of gold round the triangle. Then nothing, 0.6 s of black. Nothing at all."""
    k = q.beat * T.beat_s
    if k < .24:
        r.triangle += (math.exp(-k / .07) * (1 - k / .24)) * GOLD
    heads(r, m, 0, "cyan")


# ── 1:54 drop 2: Nassau ───────────────────────────────────────────────────────────────────
def the_wave(q, m, r):
    """113.89 s. The sea stands over us: the whole ceiling, wall to wall, the first time tonight, and it doesn't move.
    No drums; three notes, each lower, and with each the wave leans further over. Every headlight of the car is on."""
    ago = m.pos - T.time(67.5)
    p = glide(*CAR, m, .35, 9.0)
    h = .52 + .55 * p[:, :1] * (2 * BACK - 1) + .8 * p[:, 1:] * ACROSS
    fine = .90 + .10 * np.sin(ACROSS * 38 + 3 * np.sin(BACK * 5) + m.pos * 9)
    c = SEA(h) * (fine * (.90 + .10 * math.exp(-ago / .5)))[..., None]
    white = math.exp(-ago / .16)
    r.ceiling += c * (1 - white) + white * rgb(.55, 1, .9)
    r.triangle += (.95 * TURQ) * (1 - white) + white * rgb(.8, 1, .95)
    heads(r, m, .55 + .45 * math.exp(-ago / .4), "cyan")
    shelf(r, .8, "cyan")


def hopping(q, m, r):
    """A kick on every beat, eight of them, and the car hops on the water: nose, tail, nose, tail; two leaning left, two
    right, each higher than the last. The gulls (the chirps, on eighths) are gold sparks along the triangle, more each beat."""
    h = tray(m, .34 - .08 * q.u, .9 + .5 * q.u, .8, .12, 1.0, .3)
    r.ceiling += .85 * by_tune(SEAS, m, h) * (1 + .14 * math.exp(-((m.beat * 2) % 1) / .3) * np.where((ROW.astype(int) + int(m.beat * 2)) % 2 == 0, 1.0, -1.0))[..., None].astype(np.float32)
    bumper(r, m, .7 + .3 * q.u, FOAM, .30)
    r.triangle += (.35 * EDGE)[:, None] * SEA(tri_tray(m, .25, .5, .6))
    n = int(q.beat * 2)
    if n >= 2:
        for j in range(1 + n // 9):
            x = ((n * .382 + j * .31) % 1) * 1.8 - .9
            r.triangle += (bump(TRI_U - x, .07) * math.exp(-(q.beat * 2 - n) / .4))[:, None] * GOLD * 1.1
    k = int(q.beat)
    d = np.full(8, .12)
    d[LEFT if k % 4 < 2 else RIGHT] = math.exp(-(q.beat % 1) / .35)
    heads(r, m, d, "cyan")


def gasps(q, m, r):
    """Three times the bottom falls out: a breath in, the whole sea, that shrinks to a line in the middle and is gone.
    The third one doesn't come back; what screams on is a thread of light over the booth that runs up, six strokes a beat.
    One kick, one line of gold down the car, and black before the one."""
    s = q.bar * 16
    n = min(2, int(s // 8))
    x = s - 8 * n
    gone = float(np.clip(x / 5.0, 0, 1))
    if x < 5:
        wide = 1.05 * (1 - gone ** 1.6)
        p = np.clip((wide - np.abs(ACROSS)) * 8, 0, 1) if n != 1 else np.clip((wide - np.abs(2 * BACK - 1)) * 4, 0, 1) * np.ones_like(ACROSS)
        r.ceiling += (p * (.95 - .35 * gone))[..., None] * (TURQ + (FOAM - TURQ) * math.exp(-x / .8))
        r.triangle += (np.clip((wide - np.abs(TRI_U)) * 8, 0, 1) * (1 - .5 * gone))[:, None] * TURQ
        heads(r, m, .9 * (1 - gone) ** 2, "cyan")
    else:
        heads(r, m, 0, "cyan")
        if n < 2:
            r.triangle += (.25 * bump(1 - TIP, .05))[:, None] * TURQ
        elif s < 28:
            k = max(0.0, s - 21.3)
            where = (int(k * 1.5) * .39) % 1 * 1.7 - .85      # the shriek: six strokes a beat, another place each
            size = .05 + .02 * k
            r.ceiling[0] += (.9 * bump(ACROSS[0] - where, size))[:, None] * FOAM
            r.ceiling[1] += (.5 * bump(ACROSS[0] + where, size))[:, None] * TURQ
            r.triangle += (.9 * np.clip((k / 7 * 1.1 - TIP) * 8, 0, 1) * (.4 + .6 * bump(TRI_U - where, .3)))[:, None] * TURQ
        elif s < 31.2:
            k = (s - 28) / 3.2
            r.ceiling += (.95 * np.clip(1 - np.abs(BACK - k * 1.05) / .13, 0, 1) * (1 - .4 * k))[..., None] * GOLD
            r.triangle += (math.exp(-k / .2)) * GOLD


def big_sea(q, m, r):
    """123.32 s, the main drop. The tray of drop 1 is an ocean now: the light goes from wall to wall, twice as deep, and runs
    booth to back and back again under every kick and snare. While the bass holds, the wave holds, over your head."""
    h = tray(m, .32, 1.45, .70, .24, .8, .15)
    r.ceiling += thrown_over(by_tune(SEAS, m, h * .95), swung(m))
    r.triangle += (.5 * EDGE)[:, None] * by_tune(SEAS, m, tri_tray(m, .35, .7, .6))
    drums_and_horns(r, m, .9, FOAM, .7)
    ago = m.pos - T.time(73)
    if ago < .43:                                        # the first beat: four white flashes, the only ones so far
        r.strobe = True
        r.ceiling = np.maximum(r.ceiling, (1.0 if (ago * 9.33) % 1 < .5 else .12) * rgb(.75, 1, .92) * (1 - ago))
        r.triangle = r.triangle * 0 + (1 if (ago * 9.33) % 1 < .5 else .1) * FOAM
    i, w = since(WOBBLE, m)
    d = np.full(8, .30)
    d[np.arange(8) % 2 == i % 2] = .95
    heads(r, m, np.maximum(d, hit(SNARES, m, .2)), "cyan", 5 * math.sin(m.beat * TAU / 32))


def horns_at_sea(q, m, r):
    """The horns stop the sea: half a bar of gold, wall to wall, in turquoise water. Then the car has the last word."""
    s = six(m)
    ago = (s - 8) * SIX
    if s < 12:
        light = GOLD + (CHROME - GOLD) * math.exp(-ago / .10)
        p = .30 + .70 * np.clip((np.abs(((ACROSS + 1) * 2) % 1 - .5) - .14) * 12, 0, 1)
        r.ceiling += (p * (.85 + .15 * math.exp(-ago / .1)))[..., None] * light
        r.triangle += light
        heads(r, m, 0, "cyan")
    else:
        k, x = vowels(m)
        o = math.sin(math.pi * min(1, x)) ** .6 * (1 if k == 0 else .75)
        if x < 1:
            mouth(r.ceiling, o, .95 if k == 0 else .7, .5, TURQ, .3)
        heads(r, m, 0, "cyan")
    chrome(r, m, 1.0)


def horns_and_hole(q, m, r):
    """The same place eight bars on, where the sub is cut out under the stab (136.5 s)."""
    horns_hit(q, m, r, True)


def swell(q, m, r):
    """Now the wobble pulls in eighths, and the sea comes from the side: the car rolls as far as it goes, left, left,
    right, right, and with every pull a swell as wide as half the room moves on under it."""
    h = tray(m, .32, .5, 1.15, .34, .25, .55)
    r.ceiling += thrown_over(by_tune(SEAS, m, h * .95), swung(m, .4))
    r.triangle += (.5 * EDGE)[:, None] * by_tune(SEAS, m, tri_tray(m, .30, .4, 1.1))
    drums_and_horns(r, m, .9, FOAM, .7)
    side = side_of(m.bar, 77)
    d = np.full(8, .15)
    i, ago = since(WOBBLE, m)
    who = LEFT if side < 0 else RIGHT
    d[who] = .35
    d[who[i % 4]] = 1
    heads(r, m, d, "cyan", 4 * math.sin(m.beat * TAU / 32))


def slide(q, m, r):
    """Bar 81 starts with a bass that slides down a floor, and the sea goes down with it: off the back wall, off us, to the nose."""
    x = float(q.u)
    h = 1.15 - 1.75 * x + 1.5 * x * (1 - 2 * BACK) + .16 * np.cos(TAU * (1.5 * BACK + .3 * ACROSS) + q.beat * TAU)
    r.ceiling += SEA(h)
    r.triangle += (.95 * np.clip((1.1 - x - TIP) * 6 + .4, 0, 1))[:, None] * TURQ
    bumper(r, m, .9, FOAM)
    heads(r, m, .9 * (1 - x), "cyan")


def dancers(q, m, r):
    """The two-step from the first groove comes back, made of sea, and dark all around it: over the front of the room the
    turquoise pane, two steps left, two steps right; over the back its partner in blue, the other way round. The wobble
    runs through them from the nose to the tail. This is the breath before the last four bars."""
    k, ago = since(STEP, m)
    hop = hit(KICKS, m, .12) if since(KICKS, m)[1] < ago - .1 else 0.0
    p = panel(m, .44 + .07 * hop, None, True)
    run = (.70 + .22 * np.cos(TAU * .5 * BACK - thrown(m))) * shaken(m, .35)
    r.ceiling += ((1 + .3 * math.exp(-ago / .12)) * p * run)[..., None] * np.where(ROW[..., None] > 3.5, rgb(0, .30, 1), (1 - tune(m)) * TURQ + tune(m) * rgb(.12, 1, .74))
    drums_and_horns(r, m, 0, TURQ, .7)
    s = -1 if k % 4 < 2 else 1
    indicator(r.triangle, s, min(1, ago / .2), .95 * max(.25, 1 - max(0, ago - .3) / .35), TURQ)
    d = np.zeros(8)
    who = LEFT if s < 0 else RIGHT
    d[who] = .4 + .6 * math.exp(-ago / .3)
    heads(r, m, d, "cyan")


def nassau(q, m, r):
    """The last time around, all of it. The deepest water of the night leans as far as it can on every kick, and every snare
    throws the whole room back to the coral of the first drop for a moment: land and sea, land and sea. All heads flicker with it."""
    h = tray(m, .68, .70, .75, .34, .6, .45)
    s, snare = since(SNARES, m)
    i, ago = since(WOBBLE, m)
    gone = float(ease(snare, .12, .34)) * 1.25 if q.bar > .4 else 9.0          # the sea comes back in from the nose
    r.ceiling += thrown_over(by_tune(SEAS, m, h * .9), swung(m, .35))
    r.triangle += (.6 * EDGE)[:, None] * by_tune(SEAS, m, tri_tray(m, .50, .6, .9))
    bumper(r, m, 1.0, FOAM)
    hey(r, m, 1.0, FOAM)
    riff(r, m, 1.0)
    if gone < 1.25:
        r.ceiling = np.where((BACK >= gone - .1)[..., None], rgb(1, .13, .05), r.ceiling)
        r.triangle = np.where((TIP >= gone * 1.6)[:, None], rgb(1, .13, .05), r.triangle)
        chrome(r, m, 1.0, SPRAY, .16, .08)
    d = np.full(8, .35)
    d[(np.arange(8) + i) % 4 < 2] = 1
    if snare < .30 and q.bar > .4:
        r.strobe = True
        d[:] = 1
        r.heads.strobe[BOOTH] = .5
    heads(r, m, d, "cyan", 6 * math.sin(m.beat * TAU / 32))


def last_dive(q, m, r):
    """The siren falls for the last time, and the sea runs out of the room behind it."""
    dive(q, m, r, SEA, FOAM, "cyan")


def parked(q, m, r):
    """150.74 s. One last soft landing: a ring of turquoise from the nose to the back. The engine is off. The indicator still
    ticks, left, left, right, right, and the doll on the dashboard needs a moment longer than everybody else to stop dancing."""
    k = q.beat * T.beat_s
    r.ceiling += (.65 * math.exp(-k / .30) * bump(BACK - .8 * k, .18 + .25 * k))[..., None] * TURQ
    r.triangle += (.6 * math.exp(-k / .22)) * TURQ
    out = float(1 - ease(k, 2.5, 3.3))
    if k > .3:
        sway = .15 * math.exp(-(k - .3) / .9) * math.sin((k - .3) * TAU / .857)
        hula(r.ceiling, 0, sway, .8 * float(ease(k, .3, .5)) * out)
        b = q.beat
        if 1 <= b < 5:
            indicator(r.triangle, -1 if b < 3 else 1, min(1, (b % 1) * T.beat_s / .2), .5 * float(np.clip(1.5 - (b % 1) * 2.2, 0, 1)))
    heads(r, m, 0, "orange")


SCENES = [
    (0, on_the_curb),            # 0:00  brass stabs in the dark, one piece of chrome each
    (5, neon_street),            # 0:07  the plucked line: coral signs pass by
    (8, ignition),               # 0:12  starter, engine, headlights
    (9, cruise),                 # 0:14  groove: the two-step, one pane of coral
    (17, brass_band),            # 0:27  brass and one kick a bar: gold signs
    (21, jacks),                 # 0:34  build: eight kicks lift eight strips
    (23, pumps),                 # 0:38  build: sixteenths, squeezed into a line
    (25, dashboard),             # 0:41  FAKE-OUT: the hula girl
    (28, talks),                 # 0:46  the car says something
    (29, bounce),                # 0:48  DROP 1: hydraulics, nose and tail
    (32.5, brass_answer),        # 0:54  held brass, left half, right half
    (33, lean),                  # 0:55  only left and right now
    (36, dive),                  # 1:00  siren: the light runs out
    (37, three_wheels),          # 1:02  HELD HIT: on three wheels
    (37.5, slow_roll),           # 1:02  second half: lazy wobble, big waves, flamingo
    (40.5, horns_hit),           # 1:08  horns, a hole, the sub comes back
    (41, three_wheels),          # 1:08  the other corner
    (41.25, interrupts),         # 1:09  the car interrupts itself: two vowels
    (41.5, slow_roll),
    (44, dive),                  # 1:14
    (45, harbour),               # 1:15  groove in gold, with a partner
    (49, off_the_pier),          # 1:22  the road ends: night sea
    (53, under_water),           # 1:29  muffled: under the surface
    (58.5, surfacing),           # 1:38
    (59, nassau_band),           # 1:39  the brass stands on water
    (63, tide_out),              # 1:46  build: eight kicks pull the sea off eight strips
    (65, tower),                 # 1:50  a wall of water over the booth
    (66, talks_again),           # 1:51  the car says it again
    (67, lights_out),            # 1:53  THE SILENCE
    (67.5, the_wave),            # 1:54  DROP 2: the held drone
    (69, hopping),               # 1:56  a kick on every beat
    (71, gasps),                 # 2:00  three breaths
    (73, big_sea),               # 2:03  THE MAIN DROP
    (76.5, horns_at_sea),        # 2:09
    (77, swell),                 # 2:10  eighths, from the side
    (80.5, horns_and_hole),      # 2:16
    (81, slide),                 # 2:17  the bass slides down, and the sea with it
    (81.5, dancers),             # 2:18  the two-step again, as a couple, in the dark
    (84.5, horns_at_sea),        # 2:23
    (85, nassau),                # 2:24  everything
    (88.5, last_dive),           # 2:30
    (89, parked),                # 2:31  engine off
]

SCREEN = True                                            # what is seen through the windscreen: two_step_nassau_screen.py
from .two_step_nassau_screen import through_the_glass  # noqa: E402 - it uses the hydraulics and the score from above

SCENES = through_the_glass(SCENES)
