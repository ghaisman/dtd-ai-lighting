"""Tame Impala, "Let It Happen": somebody holds a pane of glass against something that is much bigger than them.

Behind the glass there is one endless folded cloth of light, and it moves. All through the first five minutes it is kept in order: ribs of thick
glass cut it into tidy pieces, combs of fine lines comb it, and it may only pass from side to side. It presses, it leaks, once it breaks through for
a chorus and is shut out again; at 3:49 the hand that holds it cramps and the room sticks on one single beat. At 5:06 the glass is gone.

Two things are kept back until then, so that everybody feels it who couldn't say why:
    the way       before 5:06 nothing ever travels from the booth to the back. The flow goes across the strips. Then it comes, over everybody's head
    the colours   before 5:06 each part has one family: burnt orange, sea green, rose, ultraviolet. Then all of them follow each other in one film

WHO IS WHO
    the flow      bass and chords: a folded cloth. The kick pushes it on (stream()), the bass is how much of it is lit
    the glass     the backbeat: every clap lights the seams between the ribs, cream, in the whole room at once. After 5:06 there are no seams; the
                  clap is then the crest of the wave itself
    the voice     a thick piece of clear glass that wanders before the cloth, and what is under it is bright (screen), the booth side of the triangle,
                  two spots beside the screen
    strings       bars 128 to 141: the world outside, a slow swell that comes in over the room from the back wall

THE SCORE, read off the pictures (bar:sixteenth; a bar is 1.92 s; the song thinks in SIX bars, not in four)
    1       a filter opens on one chord          3-14    the riff, kick on 0 4 8 10, one clap on 12; the kick has its low end from 9 on
    15-25   verse, a sub note at 15              26-29   a filter closes, only the drum is left; 29 almost nothing; air rises
    30-43   chorus, low and wide                 44-45   thinner, no bass                      46-54   riff
    55-60   voice and high chords, NOTHING under 200 Hz      61-65   the bass comes back alone, drums at 64      66-67   lonely drums, holes between them
    68-81   chorus                               82-83   the low end drains away, a hole from 83:12
    84-119  the big riff, six times six bars; low notes in the first and fourth bar, the bass slides down at the end of each six (89, 95, ... 119)
    120-127 THE RECORD STICKS: one beat, 32 times, exactly the same; from 125 its bass fades
    128-140 it goes on, and strings rise and fall over it           141-147 one bar in a loop       148-159 low kicks, claps on 4 and 12, a climb
    159:13  silence, 0.35 s                      160-171 the riff at full size; 171:13 silence      172-195 the robot voice; 195:13 silence
    196-207 dry, chopped chords; the low chord 0-3, then air        207:13 only a bass that slides down
    208-225 everything; 219 is a bar in double time (claps on 2 and 8)      226-237 the last climb, 231 double time again      238-241 it fades while it plays

The LED screen (let_it_happen_screen.py) looks straight at the glass.
"""
from __future__ import annotations

from functools import lru_cache
from math import exp, floor, pi, sin

import numpy as np

from .. import screen as S
from ..room import MID, STRIPS, TRI_SIDE, TRI_TIP, TRI_X, U
from .tune import Tune

ABOUT = "Something much bigger than you wants in. For five minutes a pane of ribbed glass keeps it tidy, then the record sticks, then there is no glass any more."
SCREEN = True

T = Tune("let_it_happen")
SIX = T.bar_s / 16
TAU = 2 * pi


# ── colours: tables that run once round, from the dark over the main colour to a cream crest, through a neighbour and back into the dark ──
def table(*stops, n=1024):
    at, c, x = [s[0] for s in stops], np.array([s[1] for s in stops], float), (np.arange(n) + .5) / n
    return np.stack([np.interp(x, at, c[:, k]) for k in range(3)], 1).astype(np.float32)


CREAM, EMBER = np.array([1, .76, .42], np.float32), np.array([1, .17, .004], np.float32)
AMBER = table((0, (.012, .001, .001)), (.12, (.10, .008, .002)), (.27, (.50, .050, .002)), (.42, (1, .19, .004)), (.53, (1, .42, .03)), (.60, (1, .74, .34)), (.655, (1, .36, .08)), (.72, (.62, .04, .04)),
              (.80, (.16, .006, .04)), (.86, (0, .035, .045)), (.92, (.015, .006, .006)), (1, (.012, .001, .001)))
SEA = table((0, (0, .004, .010)), (.12, (0, .028, .055)), (.27, (0, .17, .18)), (.42, (0, .52, .37)), (.53, (.06, .88, .56)), (.60, (.74, 1, .60)), (.655, (.12, .80, .64)), (.72, (0, .28, .42)),
            (.80, (.01, .05, .26)), (.86, (.14, .03, .01)), (.92, (.01, .01, .02)), (1, (0, .004, .010)))
ROSE = table((0, (.012, 0, .006)), (.12, (.09, 0, .035)), (.27, (.46, 0, .095)), (.42, (1, .035, .16)), (.53, (1, .20, .20)), (.60, (1, .68, .42)), (.655, (1, .19, .30)), (.72, (.62, .015, .30)),
             (.80, (.16, 0, .28)), (.86, (.14, .04, 0)), (.92, (.02, 0, .02)), (1, (.012, 0, .006)))
ULTRA = table((0, (.002, 0, .016)), (.12, (.010, .001, .11)), (.27, (.045, .006, .42)), (.42, (.12, .03, .95)), (.53, (.30, .18, 1)), (.60, (1, .62, .40)), (.655, (1, .20, .24)), (.72, (.42, .015, .22)),
              (.80, (.08, 0, .24)), (.86, (0, .06, .10)), (.92, (.008, 0, .04)), (1, (.003, 0, .016)))
# all of them after each other, as on a soap bubble: only after 5:06
FILM = table((0, (.02, 0, .01)), (.08, (.40, .030, .002)), (.17, (1, .20, .005)), (.24, (1, .55, .09)), (.29, (1, .76, .40)), (.34, (1, .22, .14)), (.42, (.90, .02, .16)), (.50, (.38, 0, .42)),
             (.58, (.08, .01, .75)), (.66, (0, .10, .45)), (.73, (0, .45, .32)), (.80, (.06, .80, .30)), (.85, (.70, .95, .42)), (.90, (.95, .48, .06)), (.95, (.22, .03, .002)), (1, (.02, 0, .01)))
RAINBOW = table((0, (1, .07, .003)), (.10, (1, .13, .002)), (.17, (1, .24, .004)), (.24, (1, .33, .01)), (.31, (1, .10, .03)), (.38, (1, .01, .10)), (.46, (.62, 0, .36)), (.54, (.20, .01, .85)), (.61, (.02, .06, .95)),
                (.68, (0, .26, .62)), (.75, (0, .55, .36)), (.82, (.10, .80, .16)), (.88, (.80, .60, .03)), (.94, (1, .26, .004)), (1, (1, .07, .003)))
FAMILY = dict(amber=AMBER, sea=SEA, rose=ROSE, ultra=ULTRA, film=FILM)


@lru_cache(None)
def _mixed(a, b, k):
    return FAMILY[a] * (1 - k / 24) + FAMILY[b] * (k / 24)


def family(a, b=None, u=0.0):
    """A colour table, or one on its way to another."""
    k = round(24 * min(1.0, max(0.0, u))) if b else 0
    return FAMILY[a] if k == 0 else _mixed(a, b, k)


_DEEP = {}


def rich(lut):
    """The same table for the strips: more colour, less cream. On a ceiling pale colours are only white light."""
    if lut is FILM:                                          # here it has no dark place either: the folds are dark enough
        return RAINBOW
    if id(lut) not in _DEEP:
        c = np.clip(lut - .85 * lut.min(1, keepdims=True), 0, 1)
        _DEEP[id(lut)] = (lut, (c * (c / np.maximum(c.max(1, keepdims=True), 1e-4)) ** .35).astype(np.float32))
    return _DEEP[id(lut)][1]


def look(p, lut):
    """The colour of each phase; whole numbers don't matter."""
    return lut.take((p * len(lut) + 8 * len(lut)).astype(np.int32) & (len(lut) - 1), 0)


def warm(k):
    """Light that dies as a filament does: cream, and orange before it goes out. A number, or one for each light."""
    k = np.asarray(k, np.float32)[..., None]
    u = np.minimum(k, 1)
    return k * (u * CREAM + (1 - u) * EMBER)


# ── places: left and right are the crowd's, who face the booth ────────────────────────────
ROW = np.arange(STRIPS, dtype=np.float32)[:, None]       # 0 over the booth .. 7 at the back wall
AX = U[0].astype(np.float32)[None]                       # -1 .. 1, one light is .01
TIP = TRI_TIP.astype(np.float32)                         # 0 at the booth .. 1 at the tip over the crowd
MOUTH = TRI_SIDE == 0                                    # the side of the triangle over the screen
TRI_U = np.clip((TRI_X + .1) / 1.22, -1, 1).astype(np.float32)
WAY = np.where(MOUTH, np.abs(TRI_U), 1 + TIP * 1.4).astype(np.float32)       # from the middle of the screen round both corners to the tip: 0 .. 2.4


# ── numbers ───────────────────────────────────────────────────────────────────────────────
def ease(x, a=0.0, b=1.0):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def ramp(x, a, b):
    """ease() for one number, and one number back."""
    x = min(1.0, max(0.0, (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


def bump(d, w):
    return np.exp(-(d / w) ** 2)


def along(points, x):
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
    3-8                                            x...x...x.x.....
    9-26,46-54,64,65,84-112,114-118                X...x...X.X.....
    27                                             X.x.X...X.X.x...
    28                                             X.x.X...X.X.x...
    29                                             X...X...X.X.X...
    30-43,68-81                                    X...X...X.X.x...
    44,45                                          x...x...x.x.....
    66,67                                          X.X.X...X.X.X...
    82                                             X...x...x.x.x.x.
    83                                             x...x...x.......
    113,120-127                                    X...X...X...X...
    119                                            X...X...X.X...X.
    128-147                                        x...x...x...x...
    148-159                                        X.......X.......
    160-218,220-230,232-237                        X.......X.X.....
    219                                            X...X.X.........
    231                                            X...X.X.......X.
    238-241                                        x.......x.x.....
    4,7,10,13,16,19,22,25,47,50,53,65,88,91,94,100,103,106,112,115,118,164,167,170,179    ...............x
""")
CLAP = score("""
    3-26,46-54,64,65,84-112,114-118                ............X...
    119                                            ............x...
    148-158                                        ....X.......X...
    159                                            ....X.......X...
    160-218,220-230,232-238                        ....X.......X...
    219,231                                        ..X.....X...X...
    44                                             ....x...........
    45                                             ........x...X...
    5,8,11,14,17,20,23,48,51,54,86,89,92,95,98,101,104,107,110,162,165,168,171,174,177,180,183,186,189,192,198,201,204,210,213,216,222,225,228    .......x........
""")
SWISH = [when(b, 14) for b in (5, 8, 11, 14, 17, 20, 23, 48, 51, 54, 86, 89, 92, 95, 98, 101, 104, 107, 110, 113, 162, 165, 168, 174, 177, 180, 183, 186, 189, 192, 198, 201, 204, 210, 213, 216, 222, 225, 228)] + [when(30, 12.5)]
SWISH.sort()                                             # an open hat at the end of every third bar, that hisses into the next one
HOLES = [(when(29, 13), when(30)), (when(67, 5), when(67, 8)), (when(67, 14), when(68)), (when(159, 12.9), when(160)), (when(171, 12.9), when(172)), (when(195, 12.9), when(196))]        # nothing at all
SLIDES = [when(b, 8) for b in (89, 95, 101, 107, 119, 165, 183, 189, 213, 222, 225)]                                          # the bass falls for half a bar
RISES = [when(b, 13) for b in (213, 222)]                                                                 # and here it climbs, two octaves and more, for three seconds
# the strings over the stuck beat, as MIDI notes
STRINGS = [(127.99, 60), (128, 62), (128.5, 62), (128.6, 64), (128.9, 65), (129.15, 69), (130.0, 69), (130.05, 70), (130.4, 70), (130.5, 67), (130.75, 64), (131.9, 64), (132, 62), (132.45, 62), (132.6, 64),
           (132.9, 66), (133.15, 70), (135.7, 70), (135.9, 64), (136, 62), (136.45, 62), (136.6, 64), (136.9, 66), (137.1, 69), (138.05, 70), (138.45, 70), (138.6, 66), (138.85, 64), (139.9, 64), (140, 62),
           (140.45, 62), (140.55, 64), (140.9, 65), (141.1, 70), (142, 70)]
# the riff: how high its long note stands in each bar of the six (0 low .. 1 high)
RIFF = (.72, .50, .72, .95, .50, .15)


def since(track, pos):
    """(number, seconds ago) of the last of these times; (-1, 99) before the first."""
    i = int(np.searchsorted(track, pos + 1e-4, "right")) - 1
    return (i, max(0.0, pos - track[i])) if i >= 0 else (-1, 99.0)


def hit(track, m, tau=.12):
    i, ago = since(track[0], m.pos)
    return float(track[1][i]) * exp(-ago / tau) if i >= 0 else 0.0


_PUSHED = np.r_[0, np.cumsum(KICK[1])]


def dragged(m):
    """How often the bass has slid down by now: each time it drags the flow back a little."""
    i = int(np.searchsorted(SLIDES, m.pos, "right"))
    return i - 1 + ramp(m.pos - SLIDES[i - 1], 0, 1.6) if i else 0.0


def stream(m, drift=.045, push=.05):
    """How far the flow has got by now: it drifts, every kick pushes it on, and a bass that slides down drags it back."""
    i, ago = since(KICK[0], m.pos)
    return drift * m.pos + push * ((_PUSHED[i] + KICK[1][i] * (1 - exp(-ago / .10)) if i >= 0 else 0) - 5 * dragged(m))


def hole(m):
    return any(a <= m.pos < b for a, b in HOLES)


def bass(m):
    return min(1.0, 1.15 * m.level("bassline"))


def note(m):
    """The bass note, 0 the low ones .. 1 the high ones."""
    return min(1.0, max(0.0, (m.pitch(0, "bassline.pitch") - 32) / 15))


def riff(m):
    """How high the riff stands, gliding from bar to bar."""
    x = m.bar - 84 if m.bar < 160 else m.bar - 160
    k = int(floor(x))
    return RIFF[k % 6] + (RIFF[(k + 1) % 6] - RIFF[k % 6]) * ramp(x - k, .85, 1.0)


def swish(m):
    """An open cymbal that swells into the next bar, 0..1."""
    i = int(np.searchsorted(SWISH, m.pos, "right")) - 1
    u = (m.pos - SWISH[i]) / (2.2 * SIX) if i >= 0 else 9
    return 1 - .6 * u if u < 1 else 0.0


def glide(m):
    """The bass slides down (0 over the booth .. 1 at the back wall) or climbs (back to the booth): where the light is that goes with it, or None."""
    for track, long, up in ((SLIDES, 1.7, False), (RISES, 3.1, True)):
        i, ago = since(track, m.pos)
        if 0 <= ago < long and not 120 <= m.bar < 121:           # where the record sticks nothing may reach in from before
            return 1 - ago / long if up else ago / long
    return None


def strings(m):
    """0 the lowest note of the strings .. 1 the highest."""
    return (along(STRINGS, m.bar) - 62) / 8


def sung(m, before=0.0):
    """How high the voice is, -1..1, without its slips."""
    p = [x for x in (m.pitch(before + d, "voice.pitch") for d in (0, .06, .12, .18, .24)) if x]
    return min(1.0, max(-1.0, (float(np.median(p)) - 66) / 12)) if p else 0.0


# the record sticks: this beat, and no other
STUCK, STEPS = when(120), 20


def step(m):
    """Which of the 20 pictures of that beat it is now."""
    return floor((m.beat % 1) * STEPS + 1e-6) % STEPS


def beat_of(k):
    return T.at(STUCK + (k + .5) / STEPS * T.beat_s)


def again(m):
    """The song as it was in the first beat of bar 120, whatever time it is now: 20 pictures, always the same 20."""
    return beat_of(step(m))


# ── noise at any place, also bent ─────────────────────────────────────────────────────────
def bent(x, y, z, seed):
    """S.noise for coordinates that are bent, on a grid of any size."""
    k = int(np.floor(z))
    f = z - k
    f = f * f * (3 - 2 * f)
    lattice = S.dice(77 + seed, 16, 64, 64)
    grid = (lattice[k % 16] * (1 - f) + lattice[(k + 1) % 16] * f).ravel()
    i, j = np.floor(x), np.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    i, j = i.astype(np.int32) & 63, j.astype(np.int32) & 63
    i1, j0, j1 = (i + 1) & 63, j * 64, ((j + 1) & 63) * 64
    top = grid.take(j0 + i)
    top = top + (grid.take(j0 + i1) - top) * u
    low = grid.take(j1 + i)
    low = low + (grid.take(j1 + i1) - low) * u
    return top + (low - top) * v


# ── the flow on the ceiling ───────────────────────────────────────────────────────────────
def ribs(w, lens=1.5, x0=0.0):
    """The glass on the ceiling: ribs, each w wide (the strip is 2 long). Returns where each light looks to, how much comes through, and where the seams are."""
    u = (AX - x0) / w
    k = np.floor(u)
    f = u - k - .5
    return (k + .5) * w + x0 - f * w * lens, np.sqrt(np.clip(1 - 3.7 * f * f, 0, 1)), np.clip((np.abs(f) - .5 + .028 / w) * w / .012, 0, 1)


def veil(m, lut, run, across=.7, deep=.11, bend=.9, at=None, seed=0, crisp=1.5, fine=.16, tone=0.0):
    """The cloth as the ceiling sees it: broad folds with a bright crest and a black valley. across, deep: folds along a strip and from strip to strip."""
    x = AX if at is None else at
    t = m.pos
    a = S.noise(x * 1.2 + 5 + .03 * t, ROW * .30, .11 * t, 20 + seed) - .5
    f = across * x + deep * ROW + bend * a - run
    h = np.sin(TAU * f + 1.1 * np.sin(TAU * f + 1.2)) * .5
    if fine:
        h = h + fine * np.sin(TAU * (3.1 * f + 1.7 * a) + 1)
    light = np.clip(.5 + h, 0, 1.2) ** crisp
    return look(.33 + .27 * h + .13 * np.sin(2.4 * f + 1.5 * a) + tone, rich(lut)) * light[..., None]


def swell(m, wide=.30, speed=2.6, tau=.22):
    """The push of the kick, as it runs along the strips from the middle to both ends."""
    i, ago = since(KICK[0], m.pos)
    if i < 0 or ago > 1:
        return np.zeros((1, 1), np.float32)
    return KICK[1][i] * exp(-ago / tau) * (.18 + bump(np.abs(AX) - speed * ago ** .8, wide + .4 * ago))


def seams(c, m, seam, light=1.0, rest=.0, tau=.13):
    """The clap: all seams of the glass, in the whole room."""
    k = hit(CLAP, m, tau) * light + rest
    if k > .015:
        c += seam[..., None] * warm(k)


def comb(u, duty=.5, per=None):
    """Fine lines wherever u goes through a whole number; where they'd be finer than the lights they turn into even grey."""
    if per is None:
        per = np.abs(np.gradient(u, axis=1)) + 1e-4
    f = np.abs(u - np.round(u))
    k = np.clip(per * 2.2 - .8, 0, 1)
    return np.clip((duty / 2 - f) / per + .5, 0, 1) * (1 - k) + duty * k


def hiss(c, m):
    """The open hat: a glint that runs along all strips at once, from the crowd's left to the right, into the next bar."""
    k = swish(m)
    if k > .01:
        x = -1.05 + 2.1 * (1 - k) / .6
        d = AX - x
        c += warm(.95 * np.where(d > 0, np.clip(1 - d / .03, 0, 1), np.exp(d / .16)) * k)


def glints(c, m, light=.5, colour=CREAM):
    """The hats: a glint, three lights wide, each time somewhere else."""
    for i, ago, v in zip(*m.recent("hat", .12)):
        a = S.dice(int(i), 2)
        c[int(a[0] * 7.99)] += (light * v * exp(-ago / .045) * bump(AX[0] - (a[1] * 1.9 - .95), .016))[:, None] * colour


# ── the triangle ──────────────────────────────────────────────────────────────────────────
def frame(r, m, lut, run, light=.6, width=None, out=False, tone=0.0, film=.22):
    """The cloth on the triangle. Held, it lies there in pieces and goes across; out: it comes out of the screen, round both corners, to the tip."""
    if out:
        f = .55 * WAY - run + .10 * np.sin(3 * TRI_U + .4 * m.pos)
    else:
        a = TRI_U + .9 * TIP * np.sign(TRI_U)
        if width:
            k = np.floor(a / width)
            g = a / width - k - .5
            a = (k + .5) * width - 1.5 * g * width
        f = .62 * a - run + .12 * np.sin(5 * TIP + .3 * m.pos)
    h = np.sin(TAU * f + 1.1 * np.sin(TAU * f + 1.2)) * .5
    k = np.clip(.5 + h, 0, 1.2) ** 1.6
    if width and not out:
        k = k * np.sqrt(np.clip(1 - 3.8 * g * g, 0, 1))
    r.triangle += look((.33 + .27 * h + .13 * np.sin(2.4 * f) if lut is not FILM else film * (f + 3) + .10 * h) + tone, rich(lut)) * (light * k)[:, None]


def joints(r, m, width, light=.9, tau=.13, rest=0.0):
    """The clap on the triangle: the same seams."""
    k = hit(CLAP, m, tau) * light + rest
    if k > .015:
        a = (TRI_U + .9 * TIP * np.sign(TRI_U)) / width
        r.triangle += np.clip((np.abs(a - np.floor(a) - .5) - .5 + .06) / .03, 0, 1)[:, None] * warm(k)


def breath(r, m, light=.8, colour=CREAM):
    """The voice: on the side of the triangle over the screen, as wide as it is loud, and it leans where the melody goes."""
    v = m.level("voice")
    if v > .08:
        x, w = .45 * sung(m), .10 + .45 * v ** 1.4
        k = m.hit("vocal", .11)
        r.ceiling[:2] *= 1 + .8 * k                              # and what hangs right over the screen lights up with each syllable
        v = min(1.0, v * (.78 + .34 * k))
        r.triangle += (light * v ** 1.6 * MOUTH * np.exp(-(np.abs(TRI_U - x) / w) ** 2.6))[:, None] * colour


# ── the heads: they move slowly, or in the dark ───────────────────────────────────────────
PAIRS = ((0, 7), (2, 5), (1, 6), (3, 4))


def patch(r, m, pair, out, dip, color, light, sway=6.0, gobo="open"):
    """Two patches of light on the side walls (out: degrees to the side) that wander as sunlight wanders over a wall."""
    h = r.heads
    for i, side in zip(PAIRS[pair], (-1, 1)):
        h.az[i] = side * (out + sway * sin(.23 * m.pos + 1.7 * pair))
        h.dip[i] = dip + 1.0 * sin(.17 * m.pos + pair)
        h.color[i], h.gobo[i], h.dim[i] = color, gobo, light


def beside(r, m, color, light, gobo="open"):
    """Two spots on the front wall, left and right of the screen."""
    h, y = r.heads, 2.5 + .1 * sin(.5 * m.pos)
    h.aim(slice(9, 11), [(1.78 + .1 * sin(.31 * m.pos), y, -.3), (-1.88 - .1 * sin(.27 * m.pos), y, -.3)])
    h.aim([8, 11], [(2.45, y, -.3), (-2.5, y, -.3)])
    h.paint(MID, color)
    for i in range(8, 12):
        h.gobo[i] = gobo
    h.dim[9:11] = light


def voice_light(m, light):
    return light * ramp(m.level("voice"), .30, .85) * (.6 + .4 * m.hit("vocal", .16))


# ── the scenes ────────────────────────────────────────────────────────────────────────────
def slit(q, m, r):
    """1-2. A filter opens on one chord. A gap in the dark over the booth, as wide as the filter is open: there is light behind this."""
    u = m.level("music") * ramp(m.pos, .9, 4.0)
    x, through, _ = ribs(.25)
    c = veil(m, AMBER, stream(m), at=x, seed=1)
    c *= (through * np.clip((u * 1.25 - np.abs(AX)) / .05 + .5, 0, 1) * np.clip(1.2 + 2.6 * u - ROW, 0, 1))[..., None]
    r.ceiling += c * (.10 + .55 * u)
    frame(r, m, AMBER, stream(m), .5 * u, .22)
    r.triangle *= (np.clip((u * 2.2 - WAY) / .1, 0, 1))[:, None]
    patch(r, m, 0, 60, 5, "orange", .30 * u)


def riff1(q, m, r):
    """3-14. The riff: sunlight behind ribbed glass. The cloth goes past from side to side, the kick shoves it, and every clap shows how straight the glass stands. Until 8 there is no low end, and only the strips
    over the booth are lit; with the real kick in bar 9 it is the whole room."""
    c, b = r.ceiling, bass(m)
    all_ = ramp(m.bar, 8.92, 9.02)
    x, through, seam = ribs(.25)
    rows = np.clip(2.6 + 6 * all_ + 6 * exp(-q.beat / .5) - ROW, .0, 1)
    c += veil(m, AMBER, stream(m), .62, .06, .8, at=x, seed=1) * through[..., None] * (.44 + .45 * b + .72 * swell(m))[..., None] * rows[..., None] * (.62 + .25 * all_)
    seams(c, m, seam, .75 + .25 * all_)
    glints(c, m, .30)
    frame(r, m, AMBER, stream(m), .40 + .30 * b, .22)
    joints(r, m, .22)
    patch(r, m, 0, 58, 5, "orange", .35 + .35 * hit(KICK, m, .2))
    patch(r, m, 2, 34, 3, "orange", all_ * .8 * hit(CLAP, m, .25), 0)
    if m.bar >= 14.5:                                            # the bass climbs into the verse: the light goes up to the booth
        c *= (1 - .85 * ramp(q.bar, 11.55, 12) * ease(ROW, 0, 3))[..., None]


def lens(c, m, lut, x, wide, light, rows=(0, 8), run=0.0, seed=2, tone=0.0):
    """Under a thick piece of clear glass the cloth is bright; its rims are cream."""
    a = AX - x - .05 * (ROW - 3)
    f = np.abs(a) / wide
    on = np.clip((1 - f) * wide / .02, 0, 1) * np.clip(ROW - rows[0] + 1, 0, 1) * np.clip(rows[1] - ROW, 0, 1)
    c += veil(m, lut, run, .55, .08, .8, at=AX * .6 + .4 * x, seed=seed, tone=tone) * (on * light * (1 - .5 * f ** 4))[..., None]
    c += (on * np.clip(1 - np.abs(f - .97) * wide / .02, 0, 1) * light * .5)[..., None] * CREAM


def wander(m, k=0):
    """Where the piece of glass is that the voice moves: -1..1, slow, and it leans with the melody."""
    return (.62 - .18 * k) * sin(TAU * (m.bar - 15 + 3.1 * k) / (11.0 + 2.5 * k) - .9 + k * 2.4)


def verse(q, m, r):
    """15-25. The voice, and the room goes down to a third. Behind the ribs it is dark sea green; only the piece of thick glass that the voice carries shows how much is there. From 21 on it is two."""
    c, b, v = r.ceiling, bass(m), m.level("voice")
    low = m.level("sub") * (1 - ramp(m.bar, 15.8, 16)) if m.bar < 16 else 0
    x, through, seam = ribs(.25)
    c += veil(m, SEA, stream(m, .03, .03), .5, .10, .7, at=x, seed=2) * through[..., None] * (.09 + .13 * b + .35 * low + .30 * swell(m))[..., None]
    lens(c, m, SEA, wander(m), .22 + .10 * v, .20 + .75 * v, (0, 8), stream(m))
    if m.bar >= 21:
        lens(c, m, SEA, wander(m, 1), .16 + .06 * v, (.15 + .55 * v) * ramp(m.bar, 21, 21.5), (0, 8), stream(m) + .3)
    seams(c, m, seam, .55)
    glints(c, m, .18, np.array([.5, 1, .7], np.float32))
    frame(r, m, SEA, stream(m), .16 + .16 * b, .22)
    breath(r, m, .75, np.array([.75, 1, .55], np.float32))
    joints(r, m, .22, .6)
    beside(r, m, "cyan", voice_light(m, .55))
    patch(r, m, 0, 62, 5, "cyan", .25 * hit(KICK, m, .3))


def frost(q, m, r):
    """26-29. The filter closes: the glass freezes over, from the back to the booth and from the edges in. What is left is the drum, one weak orange glow behind the ice for each stroke. In 29 there is nothing else."""
    c, u = r.ceiling, q.u
    b = bass(m)
    x, through, seam = ribs(.25)
    soft = ramp(q.bar, 0, 2.2)
    lit = np.clip(8.2 * (1 - ramp(q.bar, .2, 2.9)) + .6 - ROW, 0, 1)
    c += veil(m, SEA, stream(m, .03, .03), .5, .08, .7 - .5 * soft, at=x, seed=2, crisp=1.5 + 2 * soft, fine=.16 * (1 - soft)) * (through * lit * (1 - ramp(q.bar, 1.2, 2.2)) * (.25 + .35 * b + .5 * swell(m)))[..., None]
    k = hit(KICK, m, .16) * ramp(q.bar, 1.0, 2.1)
    c += (k * bump(AX, .16 + .34 * (1 - u)) * np.exp(-ROW / (1.1 + 3 * (1 - u))) * .75)[..., None] * AMBER[430]
    seams(c, m, seam, .5)
    r.triangle += (k * .7 * MOUTH * bump(TRI_U, .25 + .4 * (1 - u)))[:, None] * AMBER[430]
    if m.bar > 28.8:                                             # air rises, and grains of light with it
        a = ramp(m.bar, 28.8, 30)
        c += (a * .35 * (S.dice(int(m.pos * 12), 8, 200) > 1 - .045 * a))[..., None] * ROSE[610]
    patch(r, m, 0, 60, 5, "orange", .35 * k * (1 - .5 * u))


def silk1(q, m, r):
    """30-43. The chorus: it has got in. No ribs; the cloth itself hangs over the room in broad slanting folds, rose, and passes slowly. From 36 on thick panes of glass stand in it, and it breaks at each of them;
    42 and 43 the folds are as wide as the room."""
    c, b = r.ceiling, bass(m)
    part = 0 if q.bar < 6 else 1 if q.bar < 12 else 2
    run = stream(m, .05, .035)
    at = AX
    if part == 1:                                                # three panes: what is behind them is shifted
        k = np.floor((AX + 1.5 + .25 * sin(.3 * m.pos)) / .62)
        at = AX * 1.0 + .23 * ((k % 2) * 2 - 1)
    c += veil(m, ROSE, run, (.42, .55, .24)[part], (.105, -.10, .06)[part], (.8, .9, .5)[part], at=at, seed=3 + part, crisp=1.35) * (.42 + .40 * b + .55 * swell(m, .45, 1.8, .3))[..., None]
    if part == 1:
        g = (AX + 1.5 + .25 * sin(.3 * m.pos)) / .62
        c += (np.clip(1 - np.abs(g - np.round(g)) * .62 / .014, 0, 1) * (.22 + .5 * m.level("voice")))[..., None] * CREAM
    frame(r, m, ROSE, run, .38 + .30 * b)
    breath(r, m, .60)
    beside(r, m, "red", voice_light(m, .75))
    patch(r, m, 0, 56, 4, "red", .30 + .40 * b, 10)
    patch(r, m, 1, 26, 2, "magenta", .45 * hit(KICK, m, .35), 8)


def closing(q, m, r):
    """44-45. The bass goes, and the glass comes back: ribs from both ends of every strip, closing over the last piece of cloth."""
    c, u = r.ceiling, ramp(q.u, 0, .92)
    run = stream(m, .05, .035)
    x, through, seam = ribs(.125)
    shut = np.clip((np.abs(AX) - 1.05 * (1 - u)) / .02, 0, 1)
    c += veil(m, ROSE, run, .4, .1, .7, seed=5) * ((1 - shut) * (.55 - .25 * u))[..., None]
    c += veil(m, family("rose", "amber", u), run, .4, .1, .7, at=x, seed=5) * (shut * through * .16)[..., None]
    c += (seam * bump(np.abs(AX) - 1.05 * (1 - u), .05) * .8)[..., None] * CREAM
    frame(r, m, family("rose", "amber", u), run, .28, .22 if u > .5 else None)
    breath(r, m, .5)
    beside(r, m, "red", voice_light(m, .6) * (1 - u))


def combed(q, m, r):
    """46-54. The riff again, and it is held harder: two combs of fine lines, one before the other. Neither moves much, but where they agree the light comes through, and that place is large and wanders through the room."""
    c, b = r.ceiling, bass(m)
    late = ramp(m.bar, 51.9, 52.1)
    slow = 2.2 * S.noise(AX * .9, ROW * .33, .12 * m.pos + .5 * late, 9) + .10 * ROW * (1 + late)
    u = AX * 14
    d = slow + stream(m, .10, .16) * (1 if late < .5 else -1)
    lines = comb(u, .55, .14) * comb(u + d, .55, .16)
    open_ = .5 + .5 * np.cos(TAU * d)
    c += look(.40 + .16 * np.sin(1.3 * d + 2 * late), rich(AMBER)) * (lines * (.12 + 1.5 * open_ ** 2) * (.45 + .45 * b + .8 * swell(m)))[..., None]
    _, _, seam = ribs(.25)
    seams(c, m, seam, .9)
    glints(c, m, .25)
    k = comb(((TRI_U + .9 * TIP * np.sign(TRI_U)) * 14)[None], .5, .10)[0]
    frame(r, m, AMBER, stream(m) * 1.4, .75)
    r.triangle *= (.15 + .85 * k)[:, None]
    joints(r, m, .22)
    patch(r, m, 0, 60, 5, "orange", .30 + .35 * hit(KICK, m, .2), gobo="lines")
    patch(r, m, 3, 14, 2, "yellow", .8 * hit(CLAP, m, .25), 0)


def hair(m, k, x):
    """The k-th thread of 55-65: its place across, at each strip (x) or anywhere."""
    t = m.pos
    return -.84 + .28 * k + .16 * np.sin(.5 * x + .4 * t + 1.3 * k) + .10 * np.sin(1.1 * x - .27 * t + 2.1 * k)


def air(q, m, r):
    """55-60. The floor is gone: no bass, no drums. Seven threads of cream light hang through the dark room, from the booth to the back wall, and tremble with the voice."""
    c, v = r.ceiling, m.level("voice")
    n = 3 if m.bar < 57 else 7
    for k in range(7):
        on = 1.0 if k % 2 == 1 else ramp(m.bar, 56.8 + .1 * k, 57.6 + .1 * k)
        if n == 3 and k % 2 == 0 and on < .01:
            continue
        shake = .010 * v * np.sin(23 * m.pos + 2.1 * ROW + k)
        g = S.noise(np.zeros((1, 1)) + k * 3.3, ROW * .45 - .55 * m.pos, .2 * m.pos, 8)
        c += (bump(AX - hair(m, k, ROW) - shake, .012 + .004 * v) * on * (.10 + .9 * np.clip(2.2 * g - .6, 0, 1)) * (.30 + .60 * v))[..., None] * CREAM
    breath(r, m, .70)
    r.triangle += (.22 * bump(TIP - (.5 + .5 * sin(.8 * m.pos)), .05) * ~MOUTH)[:, None] * CREAM
    beside(r, m, "yellow", voice_light(m, .35))


def under(q, m, r):
    """61-65. The bass comes back alone, and it comes from below: ultraviolet, very dark, very wide, a long swell under the threads. At 64 the drums stand on it."""
    c, b = r.ceiling, bass(m)
    here = ramp(q.bar, 0, .25)
    c += veil(m, ULTRA, stream(m, .05, .03), .26, .16, .5, seed=6, crisp=1.9, fine=.08) * (here * (.10 + .75 * b * (.45 + .55 * m.level("sub"))) + .18 * swell(m))[..., None]
    left = 1 - .75 * ramp(m.bar, 63.5, 64)
    for k in range(7):
        c += (bump(AX - hair(m, k, ROW), .011) * .30 * left * (.4 + .6 * m.level("voice")))[..., None] * CREAM
    _, _, seam = ribs(.25)
    seams(c, m, seam, .6)
    frame(r, m, ULTRA, stream(m), .15 + .45 * b)
    breath(r, m, .6)
    beside(r, m, "blue", voice_light(m, .6))
    patch(r, m, 0, 58, 5, "blue", .55 * b * here, 10)


def lonely(q, m, r):
    """66-67. Drums, and holes between them. Each stroke lights one rib of the glass for a moment, never the same one, and in the holes there is nothing at all."""
    i, ago = since(KICK[0], m.pos)
    if m.bar < 66.25:                                            # the last of the voice
        left = 1 - ramp(q.bar, 0, .25)
        r.ceiling += veil(m, ULTRA, stream(m), .26, .16, .5, seed=6, crisp=2) * .4 * left
        breath(r, m, .6)
    k = exp(-ago / .11) * (ago < .40)
    x0 = (-.625, .375, -.125, .625, -.375, .125)[i % 6]
    x, through, seam = ribs(.25)
    rib = np.clip((.125 - np.abs(AX - x0)) / .01, 0, 1)
    c = r.ceiling
    c += veil(m, ROSE if m.bar >= 67 else AMBER, stream(m), .5, .05, .8, at=x, seed=7, crisp=1) * (rib * through * k * 1.1)[..., None]
    c += (k * seam * rib)[..., None] * CREAM * .6
    r.triangle += (k * .8 * bump(TRI_U - x0, .12) * MOUTH)[:, None] * AMBER[470]
    if m.bar > 67.3:
        a = ramp(m.bar, 67.3, 68)
        c += (a * .30 * (S.dice(int(m.pos * 12), 8, 200) > 1 - .04 * a))[..., None] * SEA[610]


def silk2(q, m, r):
    """68-81. The second chorus is larger. Two cloths, sea green, one over the other, that go opposite ways, so that the bright folds meet and part; from 74 slanting the other way, 80 and 81 as one."""
    c, b = r.ceiling, bass(m)
    part = 0 if q.bar < 6 else 1 if q.bar < 12 else 2
    run = stream(m, .05, .040)
    s = (1, -1, 1)[part]
    one = veil(m, SEA, run, .40, .12 * s, .8, seed=8 + part, crisp=1.4)
    two = veil(m, SEA, -run * .8 + .4, .55 if part < 2 else .4, -.07 * s, .7, seed=12 + part, crisp=2.2, tone=.18)
    c += np.maximum(one, two) * (.40 + .45 * b + .55 * swell(m, .45, 1.8, .3))[..., None]
    frame(r, m, SEA, run, .40 + .32 * b)
    breath(r, m, .65, np.array([.85, 1, .55], np.float32))
    beside(r, m, "cyan", voice_light(m, .8))
    patch(r, m, 0, 56, 4, "cyan", .30 + .40 * b, 10)
    patch(r, m, 1, 28, 2, "cyan", .5 * hit(KICK, m, .35), 8)


def drain(q, m, r):
    """82-83. The low end runs out, and the light with it, from the back wall to the booth. In the last beat there is one line of light over the booth, and then not even that."""
    c, u = r.ceiling, q.u
    left = 8.4 * (1 - ramp(u, 0, .86))
    k = np.clip(left - ROW, 0, 1) * np.clip((1.02 - ramp(u, .6, .93) - np.abs(AX)) / .05, 0, 1)
    c += veil(m, SEA, stream(m, .05, .04) + .8 * u * u, .5, .12, .8, seed=10, crisp=1.4) * (k * (.62 - .30 * u))[..., None]
    c += (np.clip(1 - np.abs(left - ROW - .5) * 1.5, 0, 1) * k * .5)[..., None] * CREAM
    frame(r, m, SEA, stream(m), .45 * (1 - u))
    r.triangle *= (np.clip((2.5 * (1 - ramp(u, 0, .9)) - WAY) / .1, 0, 1))[:, None]
    breath(r, m, .5 * (1 - ramp(u, .8, .9)))
    patch(r, m, 0, 56, 4, "cyan", .5 * (1 - u) * (u < .6))


# ── 84 to 119: the glass is under pressure. The same riff six times, and each time it is held in another way ──
def pressed(q, m, r):
    """84-89. Full light behind wide ribs. With every kick all ribs slip by half and catch themselves."""
    c, b = r.ceiling, bass(m)
    i, ago = since(KICK[0], m.pos)
    slip = .17 * (i % 2 + (1 if i % 2 == 0 else -1) * exp(-ago / .05))
    x, through, seam = ribs(.34, 1.8, slip)
    c += veil(m, AMBER, stream(m, .06, .07) + .25 * riff(m), .60, .05, .9, at=x, seed=1, crisp=1.25) * (through * (.50 + .40 * b + .7 * swell(m)))[..., None]
    seams(c, m, seam, 1.0, .10)
    glints(c, m, .35)
    frame(r, m, AMBER, stream(m) * 1.4, .55 + .35 * b, .30)
    joints(r, m, .30)
    patch(r, m, 0, 58, 5, "orange", .45 + .45 * hit(KICK, m, .2))
    patch(r, m, 2, 36, 3, "yellow", .9 * hit(CLAP, m, .25), 0)


def ringed(q, m, r):
    """90-95. Rings of fine lines round two places that move apart: where they cross, large bows of light swing through the room. Sea green."""
    c, b = r.ceiling, bass(m)
    s = .55 * sin(TAU * q.bar / 6 - .6)
    d1 = np.sqrt((AX - s) ** 2 + ((ROW - 1) * .16) ** 2)
    d2 = np.sqrt((AX + s) ** 2 + ((ROW - 6) * .16) ** 2)
    run = stream(m, .10, .16)
    a, e = d1 * 7 - run, d2 * 7 + .35 * riff(m)
    d = a - e
    open_ = .5 + .5 * np.cos(TAU * d)
    c += look(.38 + .17 * np.sin(1.1 * d), rich(SEA)) * ((.10 + .90 * open_ ** 1.3) * (.66 + .34 * comb(a, .6, .15)) * (.62 + .45 * b + .6 * swell(m)))[..., None]
    k = hit(CLAP, m, .13)
    c += (np.maximum(bump(d1 - .55, .025), bump(d2 - .55, .025)))[..., None] * warm(k)
    glints(c, m, .25)
    frame(r, m, SEA, run * .5, .75)
    r.triangle *= (.12 + .88 * comb((WAY * 9 - run)[None], .5, .08)[0])[:, None]
    joints(r, m, .22)
    patch(r, m, 0, 62, 5, "cyan", .35 + .45 * hit(KICK, m, .2), 9)
    patch(r, m, 1, 24, 2, "yellow", .8 * hit(CLAP, m, .25), 0)


SPOTS = ((-.62, 1.2), (.58, 2.6), (-.08, 5.4), (.74, 6.4), (-.74, 4.4), (.20, 1.0), (-.38, 6.6), (.42, 4.2))         # where something presses against the glass: across, strip


def touched(q, m, r):
    """96-101. Something leans on the glass from the other side. Where it touches, rings of colour jump out, as they do when a finger presses on two panes: one place for each kick, and it stays for a bar."""
    c, b = r.ceiling, bass(m)
    i, _ = since(KICK[0], m.pos)
    gap = 1.5 + .25 * S.noise(AX * 1.7, ROW * .5, .2 * m.pos, 4)
    for j in range(max(0, i - 3), i + 1):
        ago = m.pos - KICK[0][j]
        x, y = SPOTS[j % 8]
        k = (1 - exp(-ago / .05)) * exp(-(ago / 1.5) ** 2) * (.7 + .5 * KICK[1][j])
        gap = gap - 1.25 * k * np.exp(-((AX - x) / (.36 + .10 * ago)) ** 2 - ((ROW - y) / (1.7 + .5 * ago)) ** 2)
    g = (.5 * (gap + np.sqrt(gap * gap + .10))) ** .8 * 2.3 - .10 * stream(m)
    near = np.clip(1.35 - gap, 0, 1.2)
    c += look(g + .12 * riff(m), rich(ROSE)) * ((.20 + 1.0 * near ** 1.1) * (.7 + .4 * b))[..., None]
    _, _, seam = ribs(.34)
    seams(c, m, seam, .9)
    glints(c, m, .25)
    frame(r, m, ROSE, stream(m) * 1.3, .40 + .30 * b + .35 * hit(KICK, m, .15))
    joints(r, m, .30)
    patch(r, m, 0, 60, 5, "red", .3 + .55 * hit(KICK, m, .25), 9)
    patch(r, m, 3, 16, 2, "white", .7 * hit(CLAP, m, .2), 0)


def slabs(q, m, r):
    """102-107. Four thick panes, one behind the other over the length of the room, slide against each other, and the cloth breaks at every edge. Ultraviolet, embers at the rims."""
    c, b = r.ceiling, bass(m)
    run = stream(m, .06, .06)
    for j in range(4):
        rows = slice(2 * j, 2 * j + 2)
        way = 1 if j % 2 else -1
        g = (AX + way * (.35 * run * 2 + .3 * j)) / .74
        k = np.floor(g)
        f = g - k - .5
        at = AX * .55 + .37 * ((k + j) % 2) + .10 * f
        part = veil(m, ULTRA, way * run + .22 * j + .2 * riff(m), .7, .10, .8, at=at, seed=14, crisp=1.25)[rows]
        c[rows] += part * ((1 - 6 * f ** 4) * (.50 + .40 * b) + .7 * swell(m, .4))[..., None]
        edge = np.clip(1 - (.5 - np.abs(f)) * .74 / .016, 0, 1)
        c[rows] += (edge * (.20 + .9 * hit(CLAP, m, .14)))[..., None] * AMBER[590]
    glints(c, m, .25, AMBER[590])
    frame(r, m, ULTRA, run * 1.3, .50 + .40 * b, .45)
    joints(r, m, .45, 1.0, rest=.06)
    patch(r, m, 0, 56, 5, "blue", .35 + .55 * hit(KICK, m, .25), 9)
    patch(r, m, 2, 34, 3, "orange", .9 * hit(CLAP, m, .25), 0)


def woven(q, m, r):
    """108-113. The voices of the riff double an octave up, and so does the glass: ribs across ribs. Small squares of sea green, and every second one runs the other way. 113 is four plain blows."""
    c, b = r.ceiling, bass(m)
    run = stream(m, .07, .08)
    x, through, seam = ribs(.20, 2.2)
    a = veil(m, SEA, run + .2 * riff(m), .75, .16, .9, at=x, seed=15, crisp=1.2)
    e = veil(m, SEA, -run - .2 * riff(m), .75, .16, .9, at=-x, seed=16, crisp=1.2, tone=.08)
    k = (ROW + np.floor((AX + 1) / .20)) % 2
    c += (a * (1 - k)[..., None] + e * k[..., None] * .70) * (through * (.80 + .45 * b + .6 * swell(m)))[..., None]
    seams(c, m, seam, 1.0, .06)
    glints(c, m, .3)
    frame(r, m, SEA, run * 1.4, .55 + .35 * b, .18)
    joints(r, m, .18)
    if m.bar >= 113:                                             # four blows, each with the whole room
        c *= .55 + .75 * exp(-(q.beat % 1) / .35)
    patch(r, m, 0, 60, 5, "cyan", .35 + .5 * hit(KICK, m, .2), 9)
    patch(r, m, 1, 26, 2, "cyan", .8 * hit(CLAP, m, .25), 0)


def bulge(q, m, r):
    """114-119, and with again() all of 120-140. As much as the glass can take: full orange and cream, the ribs bend outward with every push, all of it fast. This is where it will stick."""
    c, b = r.ceiling, bass(m)
    i, ago = since(KICK[0], m.pos)
    k = KICK[1][i] * exp(-ago / .16)
    run = stream(m, .08, .30)                                    # each kick shoves it by a third of a fold
    way = AX * (1 - .22 * k * (1 - AX * AX))                     # the ribs bend away from the middle
    u = way / .25
    n = np.floor(u)
    f = u - n - .5
    at = (n + .5) * .25 - f * .25 * 1.9
    a = S.noise(AX * 1.2 + 5, ROW * .30, .11 * m.pos, 21) - .5
    p = .62 * at + .055 * ROW + .8 * a - run + .2 * (riff(m) if m.bar < 119.9 else 0)
    h = np.sin(TAU * p + 1.1 * np.sin(TAU * p + 1.2)) * .5 + .14 * np.sin(TAU * 3.1 * p)
    c += look(.33 + .27 * h + .13 * np.sin(2.4 * p + 1.5 * a), rich(AMBER)) * (np.clip(.5 + h, 0, 1.2) ** 1.2 * np.sqrt(np.clip(1 - 3.7 * f * f, 0, 1)) * (.62 + .30 * b + .30 * k))[..., None]
    seam = np.clip((np.abs(f) - .5 + .11) / .05, 0, 1)
    clap = hit(CLAP, m, .13) if m.bar < 119.9 else .75 * exp(-ago / .07)
    c += seam[..., None] * warm(.05 + clap)
    glints(c, m, .3)
    a = TRI_U + .9 * TIP * np.sign(TRI_U)
    g = a / .30 - np.floor(a / .30) - .5
    p = .62 * (a - 2.4 * g * .30) - run
    h = np.sin(TAU * p + 1.1 * np.sin(TAU * p + 1.2)) * .5
    r.triangle += look(.33 + .27 * h + .13 * np.sin(2.4 * p), rich(AMBER)) * (np.clip(.5 + h, 0, 1.2) ** 1.3 * np.sqrt(np.clip(1 - 3.8 * g * g, 0, 1)) * (.65 + .35 * k))[:, None]
    r.triangle += ((.05 + clap) * np.clip((np.abs(g) - .5 + .06) / .03, 0, 1))[:, None] * CREAM
    patch(r, m, 0, 56, 5, "orange", .45 + .5 * k, 0)
    patch(r, m, 2, 34, 3, "orange", clap, 0)
    if m.bar >= 119.5 and m.bar < 120:                           # the slide: it slows down like a hand on a record
        c *= .55 + .45 * (1 - ramp(q.bar, 5.6, 5.98))


def heads_stuck(r, m, light=1.0):
    """The heads can't jump back; so they stand still, and one pair answers the other, the same way each beat."""
    a = m.beat % 1
    patch(r, m, 0, 56, 5, "orange", light * exp(-a / .30), 0)
    patch(r, m, 2, 34, 3, "orange", light * .22 * exp(-((a - .5) % 1) / .25), 0)
    r.heads.dip[:8] = (5, 3, 3, 3, 3, 3, 3, 5)


WRONG = (.31, 2)                                         # one place on the ceiling, and its strip


def stuck(q, m, r):
    """120-127. The record sticks. One beat, 32 times, the same to the frame, on every surface: the shove, and back. For twenty beats nothing else happens. Then one thing goes on that shouldn't: one rib on one strip, where the
    light moves calmly the other way. Two more. Then, as the bass of the beat fades, the ribs at the ends go out, one with each beat, and what still ticks is a small piece in the middle."""
    then = again(m)
    bulge(q, then, r)
    c = r.ceiling
    n = m.beat - (T.at(STUCK).beat)
    for j, (x, row, since_) in enumerate(((*WRONG, 20), (-.44, 5, 24), (.56, 6, 26))):
        if n >= since_:
            k = np.clip((.125 - np.abs(AX[0] - x - .0)) / .01, 0, 1)
            other = ramp(n, since_ + 3, since_ + 6) if j == 0 else 1.0
            calm = veil(m, AMBER, -.11 * m.pos, .9, .1, .5, seed=17)[row] * (1 - other) + (veil(m, SEA, -.11 * m.pos, .9, .1, .5, seed=17)[row] * .9 + SEA[250] * .5) * other
            c[row] = c[row] * (1 - k)[:, None] + calm * (k * ramp(n, since_, since_ + 1.5))[:, None]
    left = 1.0 - .75 * ramp(n, 24, 32) if n > 24 else 9
    if left < 2:
        step = np.floor((np.abs(AX) + .001) / .125) * .125
        c *= np.clip((left - step) / .06, 0, 1)[..., None]
        c *= np.clip(8.5 - 5.0 * ramp(n, 26, 32) - ROW, 0, 1)[..., None]
        r.triangle *= np.clip((2.5 - 2.0 * ramp(n, 24, 32) - WAY) / .1, 0, 1)[:, None]
    heads_stuck(r, m, .9 * (1 - .8 * ramp(n, 24, 32)))


def ticking(r, m, light=1.0, wide=.25, rows=3.5):
    """The stuck piece, small now: it goes on, whatever happens round it. Returns where it is."""
    old, tri = r.ceiling, r.triangle
    r.ceiling, r.triangle = np.zeros_like(old), np.zeros_like(tri)
    bulge(None, again(m), r)
    k = (np.clip((wide - np.abs(AX)) / .012, 0, 1) * np.clip(rows - ROW, 0, 1))[..., None]
    r.ceiling = old * (1 - k) + r.ceiling * k * light
    k = np.clip((.5 - WAY) / .02, 0, 1)[:, None]
    r.triangle = tri * (1 - k) + r.triangle * k * light
    for a in (r.heads.dim, r.heads.strobe):
        a[:] = 0


def outside(q, m, r):
    """128-140. Strings, and the pane in the middle is suddenly small: behind it there is a whole world, and it is enormous and slow. It comes in from the back wall; when the strings climb it stands over the whole room, when they
    fall it draws back. The stuck beat goes on ticking inside it, over the booth. The second time, from 136, it comes from both sides as well and is warmer."""
    s, second = strings(m), ramp(m.bar, 135.8, 136.6)
    c = r.ceiling
    lut = ULTRA if m.bar < 135.9 else ROSE
    slow = .035 * m.pos + .16 * s
    a = S.noise(AX * .5 + 3 + .02 * m.pos, ROW * .16, .05 * m.pos, 31)
    p = .10 * AX * (1 - second) + .16 * np.abs(AX) * second - .105 * ROW + 1.1 * (a - .5) - slow
    h = np.sin(TAU * p + 1.1 * np.sin(TAU * p + 1.2)) * .5 + .05 * np.sin(TAU * 5 * p + 3 * a)
    surge = exp(-q.bar / .45) * ramp(q.bar, 0, .06)
    s = max(s, .95 * surge)
    front = 7.6 - 8.8 * s - 1.2 * (a - .5) - 2.5 * second * np.abs(AX)        # it reaches from the back wall to here
    here = ease(ROW - front, -.9, 1.2) * ramp(q.bar, 0, .08)
    m_ = m.level("music")
    c += look(.31 + .20 * h + .10 * np.sin(2.4 * p + 3 * a) + .04 * s, rich(lut)) * (np.clip(.60 + h, 0, 1.3) ** 1.5 * here * (.40 + .45 * m_ * (.4 + .6 * s)))[..., None]
    c += (np.clip(1 - np.abs(ROW - front - .4) * 1.1, 0, 1) * (.10 + .25 * s) * ramp(q.bar, 0, .5))[..., None] * CREAM * [1, .8, .8]
    f = .26 * WAY - slow
    r.triangle += look(.36 + .12 * np.sin(TAU * f * .5), rich(lut)) * (ramp(q.bar, 0, .5) * (.15 + .75 * s) * np.clip((WAY - (2.4 - 2.4 * s)) / .5, 0, 1) * (.65 + .35 * np.sin(TAU * f)))[:, None]
    ticking(r, m, .95)
    h_ = r.heads                                                 # the walls answer: they open as the strings climb
    for k, pair in enumerate(PAIRS):
        for i, side in zip(pair, (-1, 1)):
            h_.az[i], h_.dip[i], h_.color[i] = side * (14 + 14 * k + 8 * s), 1.5 + 5 * s, ("blue", "blue", "magenta", "blue")[k] if second < .5 else ("red", "magenta", "orange", "red")[k]
            h_.dim[i] = max(0.0, .8 * s - .15 * k) * ramp(q.bar, 0, .5)


def small(q, m, r):
    """141-147. The strings are held, the world outside grows faint. One bar goes round and round, and in the dark room only the little pane over the booth ticks. It is tidy again. It could stay like this."""
    c, away = r.ceiling, 1 - ramp(q.bar, 0, 3)
    loop = T.at(when(141) + (m.pos - when(141)) % T.bar_s)       # the same bar again and again
    p = .10 * AX - .105 * ROW + .8 * S.noise(AX * .5, ROW * .16, .05 * loop.pos, 31) - .30 * loop.phase(4)
    c += look(.36 + .10 * np.sin(TAU * p), rich(ROSE)) * (.42 * away * (.5 + .5 * np.sin(TAU * p)))[..., None]
    ticking(r, m, .85 - .15 * q.u, .25 - .125 * (q.bar > 3), 3.5 - (q.bar > 3) - (q.bar > 5))
    r.triangle += (.25 * bump(WAY - .55 - 1.8 * loop.phase(4), .06))[:, None] * CREAM
    heads_stuck(r, m, .30)


def fringes(q, m, r):
    """148-159. Deep kicks under it, and something climbs. Fine fringes start in the middle, and they get finer and more, farther out with every bar; the sweep of the sound is drawn as it is, light and dark bands that crowd
    together. Orange, gold, cream. The last bar presses all of it together, and the clap of 159 cuts it off."""
    c, u = r.ceiling, q.u
    k, b = hit(KICK, m, .25), hit(CLAP, m, .14)
    wide = .14 + 1.0 * u ** 1.3 + .10 * k
    n = 2.0 + 13 * u ** 1.6
    squeeze = ramp(q.bar, 11, 11.8)
    y = (ROW - 1.5) * .15
    d = np.sqrt((AX * (1 + 2.0 * squeeze)) ** 2 + (y * (1 - .6 * u)) ** 2)
    ph = d * n - 1.2 * q.bar - .10 * _PUSHED[max(0, since(KICK[0], m.pos)[0])] * 3
    e = n * AX * .5 + .35 * ROW + .6 * q.bar
    band = (.5 + .5 * np.cos(TAU * ph)) ** (1.7 - .8 * u) * (.30 + .70 * np.cos(TAU * e * .25) ** 2)
    edge = np.clip((wide - d) / .05, 0, 1)
    lut = AMBER
    c += look(.16 + (.30 + .13 * u) * band, rich(lut)) * (np.minimum(1.0, 1.25 * band) * edge * (.55 + .55 * u + .35 * k))[..., None]
    c += np.clip(1 - np.abs(d - wide) / .02, 0, 1)[..., None] * warm(.35 + .65 * b) * (.5 + .5 * u)
    c += (.55 * u ** 3 * edge * band ** 2)[..., None] * CREAM
    f = .5 + .5 * np.cos(TAU * (WAY * n * .35 - q.bar * 1.2))
    r.triangle += look(.2 + .4 * f, lut) * (np.clip((.45 + 2.2 * u - WAY) / .06, 0, 1) * f * (.30 + .6 * u + .3 * k))[:, None]
    for j, pair in enumerate(PAIRS):                             # the walls close in, one pair after the other
        for i, side in zip(pair, (-1, 1)):
            r.heads.az[i], r.heads.dip[i], r.heads.color[i] = side * (62 - 13 * j - 8 * u), 5 - j, "orange" if j % 2 else "yellow"
            r.heads.dim[i] = ramp(u, .16 * j, .16 * j + .25) * (.25 + .55 * (k if j % 2 else b) + .2 * u)


# ── 5:06 ──────────────────────────────────────────────────────────────────────────────────
OVER = np.sqrt((ROW + 1.2) ** 2 + (2.9 * AX) ** 2).astype(np.float32) - 1.2       # how far each light is from the screen, in strips


def flood(m, lut, run, light=1.0, scale=.16, bend=.55, crisp=1.0, seed=40, tone=0.0, fine=.12):
    """The flow, and nothing holds it: out of the screen and over the whole room to the back wall, bent like a bow, fold after fold."""
    a = S.noise(AX * 1.1 + 2, ROW * .30 - .35 * run, .10 * m.pos, seed) - .5
    p = scale * OVER + bend * a - run
    h = np.sin(TAU * p + 1.1 * np.sin(TAU * p + 1.2)) * .5
    if fine:
        h = h + fine * np.sin(TAU * (3.1 * p + 1.2 * a) + 1)
    k = np.clip(.60 + h, 0, 1.25) ** crisp
    return look(.34 + .25 * h + .13 * np.sin(2.4 * p + 1.5 * a) + tone, rich(lut)) * (k * light)[..., None]


def flow_out(m):
    """How many folds have come out of the screen by now: a steady going, and a shove with every kick. The screen takes the same number."""
    return stream(m, .22, .20)


HUES = -.115                                             # how much of the film one fold is, in the first bars after 5:06; so all its colours go by in six bars, from orange on
HUE = .19 - HUES * (3 - flow_out(T.at(when(160))))


def outpour(m, run, light=1.0, scale=.125, film=HUES, bend=.35, back=False, tone=0.0, clock=None):
    """What the screen's rush() is once it has left the screen: the same folds, the same colours, over the whole room to the back wall. Every fold has a bright crest and a deep valley behind it.
    clock: the run of another one whose colours it shares, so that two of them never mix to grey."""
    a = S.noise(AX * 1.2 + 2, ROW * .30, .12 * m.pos, 60) - .5
    p = scale * (OVER if not back else 8.6 - OVER) + 3 + bend * a - run
    h = np.sin(TAU * p + 1.1 * np.sin(TAU * p + 1.2)) * .5
    return look(film * (p + run - (run if clock is None else clock)) + .12 * h + .02 + tone, rich(FILM)) * (np.clip(.58 + h, 0, 1.2) ** 1.25 * light)[..., None]


def crest(c, m, light=.9, speed=17.0, tau=.40):
    """The clap has no seams to light any more: a thin cream crest leaves the booth and runs over everybody."""
    i, ago = since(CLAP[0], m.pos)
    if 0 <= i and ago < .7:
        k = CLAP[1][i] * exp(-ago / tau) * light
        c += warm(k * np.clip(1.15 - np.abs(OVER - speed * ago) * .9, 0, 1))


def shove(m, speed=15.0):
    """The kick: a broad push that runs from the booth to the back."""
    i, ago = since(KICK[0], m.pos)
    return KICK[1][i] * exp(-ago / .30) * (.30 + bump(OVER - speed * ago, 2.4)) if 0 <= i and ago < 1.2 else np.zeros((1, 1), np.float32)


def fan(r, m, open_, color, light, dip=4.0):
    """All eight heads over the booth as one hand that opens: 0 straight ahead, 1 along the side walls to the booth."""
    h = r.heads
    for i in range(8):
        side = -1 if i < 4 else 1
        k = (3 - i if i < 4 else i - 4) / 3
        h.az[i], h.dip[i] = side * (8 + 60 * open_ * (.35 + .65 * k)), dip + 2 * k
        h.color[i], h.dim[i] = color, light


def letgo(q, m, r):
    """160-171. Black for a third of a second, and then there is no glass. What was held back for five minutes comes out of the screen, over everybody's head to the back wall: the first thing in this song that moves through the
    room, and the first time all its colours are there, one after the other. Each kick sends another wave; from 166 on they are wider and come from both ends."""
    c, b = r.ceiling, bass(m)
    if hole(m):
        return
    ago = max(0.0, m.pos - when(160))
    first = np.clip((ago * 22 - OVER) / 1.5, 0, 1)               # the front of the first one
    run = flow_out(m)
    late = m.bar >= 166
    if not late:
        c += outpour(m, run, .80 + .28 * b, tone=HUE - .02) * (first * (1 + .45 * shove(m)))[..., None]
    else:                                                        # and the same wave again, back from the wall
        u = ramp(m.bar, 166, 166.4)
        c += np.maximum(outpour(m, run, .80 + .28 * b, film=.22), u * .85 * outpour(m, run * .8 + .5, .8, film=.22, back=True, tone=.04, clock=run) ** 1.5) * (1 + .4 * shove(m))[..., None]
    if ago < 1:
        c += warm(1.1 * np.clip(1.6 - np.abs(OVER - 22 * ago) * .55, 0, 1))
    crest(c, m, .85)
    glints(c, m, .4)
    frame(r, m, FILM, run, .95, out=True, tone=0 if late else HUE - .02, film=.22 if late else HUES)
    r.triangle += (exp(-ago / .25) + .55 * hit(CLAP, m, .15)) * np.clip(1.2 - np.abs(WAY - min(2.4, 9 * ago if ago < .3 else 2.4)) * 1.2, 0, 1)[:, None] * CREAM
    if q.bar < .2:                                               # one white blow, and then they leave the picture to the flow
        fan(r, m, .6, "white", exp(-ago / .14))
    else:
        fan(r, m, .6 + .4 * ramp(q.bar, 0, 5) if not late else 1 - .4 * ramp(q.bar, 6, 11.5), ("orange", "magenta", "blue", "orange")[int(q.bar // 3) % 4], .30 + .45 * hit(KICK, m, .3))
    beside(r, m, "orange", .6 * hit(CLAP, m, .25))
    r.strobe = ago < .3


def adrift(q, m, r):
    """172-195. The robot voice. Whoever held the glass has let go of it, and now it drifts along: single panes, carried over the room by the flow, and what they show is bright. Quieter than before, four times six bars, each in its
    colour: sea green, rose, ultraviolet, amber. The flow comes from the booth, from the back, slantwise, and at last very wide."""
    if hole(m):
        return
    c, b, v = r.ceiling, bass(m), m.level("voice") * (.55 + .5 * m.hit("vocal", .13))
    k = min(3, int(q.bar // 6))
    x = q.bar - 6 * k
    names = ("sea", "rose", "ultra", "amber")
    lut = family(names[k], names[min(3, k + 1)], ramp(x, 5.6, 6))
    run = stream(m, .07, .07) * (1, -1, 1, 1)[k]
    c += flood(m, lut, run, .24 + .26 * b, (.13, .13, .15, .07)[k], .5, 1.4, seed=44 + k) * (1 + .45 * shove(m))[..., None]
    for j in range(3):                                           # the panes: they go with the flow and turn a little
        u = ((q.bar * (.21 + .04 * j) + .37 * j) % 1) * 11 - 1.5
        y = u if k != 1 else 7 - u
        at = (-.55, .5, 0)[j] + .15 * sin(.7 * q.bar + j)
        d = np.abs(ROW - y)
        on = np.clip((.26 - np.abs(AX - at - .04 * (ROW - y))) / .012, 0, 1) * np.clip(1.6 - d, 0, 1)
        g = np.abs(AX - at - .04 * (ROW - y)) / .26
        lit = flood(m, lut, run + .35 + .1 * j, 1.0, .10, .5, .9, seed=47 + j) * (.35 + .65 * v)
        c[:] = c * (1 - on)[..., None] + lit * on[..., None] + (on * np.clip(1 - np.abs(g - .95) / .05, 0, 1) * (.18 + .55 * v))[..., None] * CREAM
    crest(c, m, .34)
    glints(c, m, .22)
    frame(r, m, lut, run if k != 1 else -run, .30 + .25 * b, out=True)
    breath(r, m, .80)
    beside(r, m, ("cyan", "red", "blue", "orange")[k], voice_light(m, .75))
    patch(r, m, 0, 58, 5, ("cyan", "red", "blue", "orange")[k], .25 + .45 * hit(KICK, m, .3), 10)
    patch(r, m, 2, 36, 3, ("cyan", "magenta", "magenta", "yellow")[k], .7 * hit(CLAP, m, .25), 0)


CUTS = ((0, 3.5), (1, 2.5), (5, 3), (3, 2), (6, 2), (2, 4))      # which strips a chop lights: from, how many


def gate(m):
    """How far the chopped chords are open, 0..1: the sound itself says it."""
    return ramp(m.level("music") * .5 + m.level("mid") * .5, .50, .80)


def chopped(q, m, r):
    """196-207. Dry and close, and mostly black. The chords come in pieces, so the flow is seen in pieces: hard windows that open with each chop at another place, amber on black, the claps cream. From 202 the bass fills the low
    parts of the bar, the windows are larger and rose. Then all closes but one, and that slides down with the bass."""
    c = r.ceiling
    x, bar = six(m), int(m.bar)
    late = m.bar >= 202
    lut = family("amber", "rose", .8 * late)
    run = stream(m, .05, .12)
    if m.bar >= 207.80:                                          # only a bass that falls: from the back to the booth
        u = (m.bar - 207.80) / .20
        c += look(np.full((8, 200), .42, np.float32), lut) * (bump(ROW - 7 * (1 - u), .8) * bump(AX, .5 - .3 * u) * .9)[..., None]
        r.triangle += (bump(TIP - 1 + u, .08) * ~MOUTH)[:, None] * lut[430]
        return
    part = int(x // 4) if x < 8 else 2 if x < 10 else 3 if x < 12 else 4 if x < 14 else 5
    g = gate(m)
    full_ = flood(m, lut, run, 1.15, .14, .6, .55, seed=50)
    if part == 0:                                                # the low chord: a broad window over the booth
        k = np.clip((.82 - np.abs(AX)) / .012, 0, 1) * np.clip(3.4 + 1.5 * late - ROW, 0, 1)
        light = .35 + .6 * max(bass(m), g)
    else:
        a, n = CUTS[(part + bar * 2) % 6]
        at = (-.52, .48, .05, -.28, .62, .3)[(part * 2 + bar) % 6]
        k = np.clip((.30 + .14 * late - np.abs(AX - at)) / .012, 0, 1) * np.clip(ROW - a + 1, 0, 1) * np.clip(a + n - ROW, 0, 1)
        light = .95 * g
    c += full_ * (k * light * (1 + .5 * shove(m)))[..., None]
    k = hit(CLAP, m, .11)
    c += np.clip((np.abs(AX) - .90) / .02, 0, 1)[..., None] * warm(k)
    c += (hit(KICK, m, .10) * .55 * bump(AX, .14) * np.clip(1.6 - ROW, 0, 1))[..., None] * lut[440]
    glints(c, m, .35)
    frame(r, m, lut, run, .42 + .24 * g, .6)
    joints(r, m, .6, .55)
    h = r.heads
    for j, pair in enumerate(PAIRS):
        for i, side in zip(pair, (-1, 1)):
            h.az[i], h.dip[i], h.color[i] = side * (62, 24, 44, 10)[j], 4, "orange" if not late else "red"
            h.dim[i] = .85 * g * ((part + bar) % 4 == j)
    beside(r, m, "white", .6 * hit(CLAP, m, .15))


def all_of_it(q, m, r):
    """208-225. Everything together: the voice, the bass, the whole film of colour through the whole room. Six bars out of the booth in orange and rose; six bars from the back in sea green; six from the middle of the
    ceiling to both ends of the room. 219 is a bar in double time and here the room runs twice as fast."""
    c, b = r.ceiling, bass(m)
    k = min(2, int(q.bar // 6))
    x = q.bar - 6 * k
    run = stream(m, .10, .11)
    if k == 0:
        c += flood(m, family("amber", "rose", .5 + .5 * sin(TAU * x / 6)), run, .56 + .34 * b, .12, .55, .95, seed=52)
    elif k == 1:
        c += flood(m, SEA, -run, .52 + .34 * b, .12, .55, .95, seed=53)
    else:
        d = np.abs(ROW - 3.5) * 1.2 + .8 * np.abs(AX)
        a = S.noise(AX * 1.1, ROW * .3, .1 * m.pos, 55) - .5
        p = .14 * d + .5 * a - run
        h = np.sin(TAU * p + 1.1 * np.sin(TAU * p + 1.2)) * .5
        c += look(p * .15 + .12 * h + .3 + .08 * q.bar, rich(FILM)) * (np.clip(.6 + h, 0, 1.2) * (.62 + .36 * b))[..., None]
    c *= (1 + .42 * shove(m))[..., None] if k != 1 else (1 + .42 * hit(KICK, m, .25))
    crest(c, m, .58)
    glints(c, m, .35)
    lut = (family("amber", "rose", .5 + .5 * sin(TAU * x / 6)), SEA, FILM)[k]
    frame(r, m, lut, run if k != 1 else -run, .70 + .25 * b, out=True)
    breath(r, m, .75)
    beside(r, m, ("orange", "cyan", "white")[k], voice_light(m, .8))
    fan(r, m, .5 - .5 * np.cos(TAU * q.bar / 12), (("orange", "red"), ("cyan", "cyan"), ("magenta", "orange"))[k][int(x >= 3)], .40 + .55 * hit(KICK, m, .28))
    if x < .3 and k == 0:
        c += warm(.8 * np.exp(-x * T.bar_s / .12 - .15 * ROW))


def gone(q, m, r):
    """226-237. The last climb, the high lead over everything: the folds are as wide as the room and come one over the other, all colours, the brightest twelve bars of the song. Whoever stands here stands in it."""
    c, b = r.ceiling, bass(m)
    run = flow_out(m) * 1.25
    turn = ramp(q.bar, 5.8, 6.2)
    one = outpour(m, run, .92 + .20 * b, .10, .16, .5, tone=.10 * q.bar)
    two = outpour(m, run * 1.4 + .3, .9, .15, .16, .5, turn > .5, .05 + .10 * q.bar, run)
    c += np.maximum(one, two ** 1.4) * (1 + .30 * shove(m))[..., None]
    crest(c, m, .9)
    glints(c, m, .45)
    if q.bar < .3:
        c += warm(.7 * np.exp(-q.bar * T.bar_s / .14 - .15 * ROW))
    fade = 1 - .55 * ramp(m.bar, 236.5, 238)
    c *= fade
    frame(r, m, FILM, run, 1.0, out=True, tone=.1 * q.bar, film=.16)
    r.triangle *= fade
    fan(r, m, .5 + .5 * np.cos(TAU * q.bar / 6), ("orange", "magenta", "cyan", "red")[int(q.bar // 3) % 4], (.66 + .24 * hit(KICK, m, .28)) * fade)
    beside(r, m, "white", .5 * hit(CLAP, m, .25) * fade)


def onward(q, m, r):
    """238-242. The song doesn't end, it goes on without us. The flow leaves through the back wall, strip by strip, and gets quieter; over the booth it is dark already. The last light is the last strip."""
    c = r.ceiling
    v = max(m.level("music"), m.level("voice"))
    run = stream(m, .12, .10)
    gone_ = ramp(q.bar, 0, 3.7) * 7.3
    c += flood(m, AMBER, run, .60, .085, .7, 1.0, seed=56) * (np.clip(ROW - gone_ + 1, 0, 1) * (.25 + .75 * v))[..., None]
    c *= 1 - ramp(q.bar, 3.4, 3.95)
    frame(r, m, AMBER, run, .55 * v * (1 - ramp(q.bar, .6, 2.2)), out=True)
    r.triangle *= np.clip((WAY - 2.4 * ramp(q.bar, 0, 2)) / .2, 0, 1)[:, None]
    patch(r, m, 0, 66, 6, "orange", .4 * v * (1 - ramp(q.bar, 1, 3)))


def show(scene):
    """Draws ceiling, triangle and heads if they are wanted, and the screen beside them."""
    def draw(q, m, r):
        if hole(m):
            if m.bar > 159:                                      # the heads go to where the next bar needs them
                fan(r, m, .6, "white", 0)
            return
        if any(k in r.want for k in ("ceiling", "triangle", "movers")):
            scene(q, m, r)
            hiss(r.ceiling, m)
            g = glide(m)
            if g is not None:
                r.ceiling *= (.80 + 1.0 * bump(ROW - 7 * g, 1.3))[..., None]
            if scene not in (letgo, gone, stuck, small, onward):     # to their new places they go in the dark
                r.heads.dim[:8] *= ramp(q.bar * T.bar_s, .10, .40)
        if "screen" in r.want:
            from . import let_it_happen_screen as pictures
            pictures.draw(scene.__name__, q, m, r)
    draw.__name__, draw.__doc__ = scene.__name__, scene.__doc__
    return draw


SCENES = [(bar, show(scene)) for bar, scene in [
    (-1, slit),              # 0:00.0   a gap in the dark
    (3, riff1),              # 0:04.8   sunlight behind ribbed glass; the whole room at 0:16.3
    (15, verse),             # 0:27.8   the voice carries a piece of clear glass
    (26, frost),             # 0:49.0   it freezes over; only the drum behind it
    (30, silk1),             # 0:56.6   CHORUS: it gets in, rose
    (44, closing),           # 1:23.5   and is shut out
    (46, combed),            # 1:27.4   the riff behind two combs
    (55, air),               # 1:44.6   no floor: seven threads
    (61, under),             # 1:56.2   the bass alone, ultraviolet
    (66, lonely),            # 2:05.8   drums and holes
    (68, silk2),             # 2:09.6   CHORUS: two cloths, sea green
    (82, drain),             # 2:36.5   it runs out
    (84, pressed),           # 2:40.3   THE RIFF, six times six bars: ribs that slip
    (90, ringed),            # 2:51.9   two sets of rings
    (96, touched),           # 3:03.4   something leans on the glass
    (102, slabs),            # 3:14.9   four thick panes
    (108, woven),            # 3:26.4   ribs across ribs
    (114, bulge),            # 3:37.9   as much as it can take
    (120, stuck),            # 3:49.4   THE RECORD STICKS
    (128, outside),          # 4:04.8   the world outside, enormous
    (141, small),            # 4:29.8   one bar, round and round
    (148, fringes),          # 4:43.2   the climb
    (160, letgo),            # 5:06.3   LET GO
    (172, adrift),           # 5:29.3   the glass drifts along
    (196, chopped),          # 6:15.4   dry, in pieces
    (208, all_of_it),        # 6:38.4   everything
    (226, gone),             # 7:13.0   the brightest
    (238, onward),           # 7:36.0   it goes on without us
]]
