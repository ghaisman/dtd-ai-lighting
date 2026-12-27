"""Freaks & Geeks, "Pressure": graphite becomes diamond.

Something black lies under a load. At first one only sees it where a light grazes it: layers, grain, thousands of small flakes. The load grows, and
what light there is gets squeezed into seams, ever thinner and brighter, until the whole room is one line as thin as a hair. Then the black gives
way and a crystal stands there, and it is a real one: every facet, on the screen as on the ceiling, is calculated from planes cut through one body,
with the light bent and thrown about inside as in a diamond. Drop 1 is the raw stone as it comes out of the ground, few huge faces with growth steps
on them. Before drop 2 the black closes over it again, and this time the drums cut it: with each of the heavy hits a plane goes through the lump, until
the finished brilliant turns there and throws its colours over the whole room.

WHO IS WHO, from the first drop to the end
    kick      the stone jerks round, and all its edges flash; on the ceiling a hard white line bursts from the middle to both sides
    snare     one plane, another one each time, catches the lamp, and with it the two long sides of the triangle
    bass      ELECTRIC BLUE, and nothing else is: light that comes through the stone from behind. Low note: from below, and the back of the room.
              The note an octave higher: from above, and over the booth. Held notes tremble
    voice     the lamp: it lights the black wall in the verses, and wanders through the clear stone in the middle of the song
    hats      glints
    colours   graphite, ice white, electric blue. The rainbow belongs to the finished stone alone, only at the edges of its light. And at the very end,
              when the lamp is off, the stone glows red for a while: some blue diamonds really do that

THE SCORE (bar:sixteenth; a bar is 1.38 s). Drums within 5 ms of the grid.
    1         a chord that is cut off at 1:4.5, then almost nothing
    2-15      a bass in eighths that climbs out of the dark; 5, 9, 13 new notes; 16 it all slides down; 17 a blow, and the voice is alone
    25-32     the bass comes back; 31 a big slide down
    33-38     33:0, 33:12, then a pulse on every beat, from 37 on every eighth; 39-40 no bass at all, something climbs; 40:12 snare, 40:14 kick
    41-44     DROP 1, first stage: one held sub, and a blow every six sixteenths; 44:10, 12, 14 kick, snare, kick with a hole between them
    45-84     the groove, kick 0 and 10, snare 4 and 12. Four bars of leaping bass (low, high, low; low) and four of held bass take turns
    55, 71    two bars of falling wails (as in 127, 143), each time with a hole at the end; 80:6 the bass is gone for a beat
    85-88     only the drums; 89-96 the voice, no drums; 97 bass; 104 slide; 105 the climb again, eighths from the start; 111-112 no bass
    113-156   DROP 2, the same in another order; 120:1.5 to 120:9.5 nothing under the voice
    157-160   only the drums; 161 a last blow; chords in 163, 165, 166; from 170 silence
"""
from __future__ import annotations

from functools import lru_cache
from math import cos, exp, pi, sin

import numpy as np

from .. import screen as S
from ..room import BOOTH, MID, STRIPS, TRI_SIDE, TRI_TIP, TRI_X, U
from .tune import Tune

ABOUT = "Graphite becomes diamond: black layers under a load that grows until all light is one thin line, and then a stone that turns, cuts the light and throws it over the room."
SCREEN = True

T = Tune("pressure")
SIX = T.bar_s / 16
TAU = 2 * pi
F = np.float32

# ── colours ───────────────────────────────────────────────────────────────────────────────
rgb = lambda *c: np.array(c, F)  # noqa: E731
ICE = rgb(.76, .91, 1)                    # the lamp, and what it lights
VOLT = rgb(.010, .030, 1)                 # the bass
STEEL = rgb(.26, .50, 1)                  # the same lamp where it is weak: dim white would only be grey
HOT = rgb(.10, .33, 1)                    # where the bass is strongest
EMBER = rgb(1, .045, .012)                # the afterglow

# ── places: left and right are the crowd's, who face the booth ────────────────────────────
ROW = np.arange(STRIPS, dtype=F)[:, None]                # 0 over the booth .. 7 at the back wall
AX = U[0].astype(F)[None]                                # -1 .. 1, one light is .01
TIP = TRI_TIP.astype(F)                                  # 0 at the booth .. 1 at the tip over the crowd
MOUTH = TRI_SIDE == 0                                    # the side of the triangle over the screen
TRI_U = np.clip((TRI_X + .1) / 1.22, -1, 1).astype(F)


# ── numbers ───────────────────────────────────────────────────────────────────────────────
def ease(x, a=0.0, b=1.0):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def bump(d, w):
    return np.exp(-(d / w) ** 2)


_k = np.linspace(0, 2, 1024, dtype=F)[:, None]
_cold = _k * (STEEL + (ICE - STEEL) * np.minimum(_k * 1.25, 1))


def cold(k):
    """The lamp's light, as strong as k: blue as steel where it is weak, white where it is strong."""
    return _cold.take((np.clip(k, 0, 2) * 511.5).astype(np.int32), 0, mode="clip")


def hotter(u):
    """The blue under load, 0..1: from electric blue over a glaring one to white, never through grey violet."""
    return VOLT + (HOT * 1.15 - VOLT) * min(1, 2 * u) if u < .5 else HOT * 1.15 + (ICE - HOT * 1.15) * (2 * u - 1)


def along(points, x):
    """A curve through [(x, y), ...]."""
    p = np.asarray(points, float)
    return float(np.interp(x, p[:, 0], p[:, 1]))


def when(bar, six=0.0):
    return T.time(bar) + six * SIX


# ── the score ─────────────────────────────────────────────────────────────────────────────
def score(text):
    """Seconds of all hits, from lines "bar[,bar or bar-bar] sixteen letters"."""
    hits = []
    for line in text.split("\n"):
        if line.strip():
            bars, notes = line.split()
            for part in bars.split(","):
                a, _, b = part.partition("-")
                hits += [when(bar, i) for bar in range(int(a), int(b or a) + 1) for i, c in enumerate(notes) if c != "."]
    return np.array(sorted(hits))


GROOVE = "45-47,49-54,57-63,65-70,73-79,81-88,117-119,121-126,129-135,137-142,145-151,153-160"
KICK = score(f"""
    40,112                          ..............X.
    41,113                          X...............
    44,116                          ..........X...X.
    {GROOVE}                        X.........X.....
    48                              X.....X...X...X.
    64,120                          X.........X...X.
    80,136,152                      X.........X.....
    55,71,72,127,143,144            X.....X.......X.
    56,128                          X.....X.........
    161                             X...............
""")
KICK_CALM = KICK[[round((k - T.bar1) / SIX) % 16 in (0, 6, 10) and round((k - T.bar1) / SIX) // 16 != 47 or round((k - T.bar1) / SIX) % 16 in (0, 10) for k in KICK]]       # without the extra ones of the fills: for lights that must not flicker
SNARE = score(f"""
    40,44,112,116                   ............X...
    {GROOVE}                        ....X.......X...
    48,64,80,120,136,152            ....X.......X...
    55,56,71,127,128,143            ....X.....X.....
    72,144                          ....X.....X.X...
""")
# the blows on the held sub: one every six sixteenths, two bars, then again
WEIGHT = score("""
    41,43,113,115                   X.....X.....X...
    42,114                          ..X.....X.....X.
    44,116                          ..X.....X.......
""")
# the pulse before a drop
PULSE = score("""
    33                              X...........X...
    34-36                           X...X...X...X...
    37,38,106-110                   X.X.X.X.X.X.X.X.
    105                             X.....X.X.X.X.X.
""")
EIGHTHS = score("2-15,28-30,97-104 X.X.X.X.X.X.X.X.")            # the bass of the verses
HAT = T.lanes["hat"]

# the bass of the drops: (from, to, height 0..1). A low note, the note above it, held notes
BASS = [(when(b, s), when(b, s + 16 * n), h) for b, s, n, h in ((41, .6, 1.96, .5), (43, 0, 1.77, .42), (113, .6, 1.96, .5), (115, 0, 1.77, .42))]
for _b in (45, 47, 53, 61, 63, 69, 73, 75, 77, 79, 117, 119, 125, 133, 135, 141, 145, 147, 149, 151):
    BASS += [(when(_b, 1.2), when(_b, 4.2), .08), (when(_b, 4.7), when(_b, 10), 1.0), (when(_b, 11.2), when(_b, 16), .08)]
    _end = {80: 6, 120: 1.4, 152: 6}.get(_b + 1, 16)
    BASS += [(when(_b + 1, .8 if _end > 2 else 0), when(_b + 1, _end), .08)]
for _b in (49, 57, 65, 81, 121, 129, 137, 153):
    BASS += [(when(_b, .8), when(_b + 1, 16), .5), (when(_b + 2), when(_b + 3, 16), .42)]
WAILS = [(when(b, s), when(b, e), hi, lo) for b in (55, 71, 127, 143) for s, e, hi, lo in ((0, 6, .75, .4), (6, 10, .75, .45), (10, 16, .8, .4), (16, 28, .75, 0))]
BASS += [(a, b, None) for a, b, _, _ in WAILS] + [(when(120, 10), when(121), .08)]
BASS.sort(key=lambda n: n[0])
BASS_T = np.array([n[0] for n in BASS])
# holes in the sound: (from, to, how much light is left)
HOLES = [(when(b, a), when(b, c), k) for b, a, c, k in (
    (40, 13.1, 14, 0), (112, 13.1, 14, 0), (40, 15.2, 16, 0), (112, 15.2, 16, 0), (44, 12.9, 14, 0), (116, 12.9, 14, 0), (44, 15.1, 16, 0), (116, 15.1, 16, 0),
    (72, 13.2, 14, 0), (144, 13.2, 14, 0))]


def since(track, pos):
    """(number, seconds ago) of the last of these times; (-1, 99) before the first."""
    i = int(np.searchsorted(track, pos + 1e-4, "right")) - 1
    return (i, pos - track[i]) if i >= 0 else (-1, 99.0)


def hit(track, m, tau=.12):
    return exp(-since(track, m.pos)[1] / tau)


def hush(m):
    k = 1.0
    for a, b, left in HOLES:
        if a - .02 < m.pos < b:
            k = min(k, 1 - (1 - left) * float(ease(m.pos - a, -.02, .015)))
    return k


def bass(m):
    """(how strong 0..1, how high 0..1, seconds since the note began)."""
    i = int(np.searchsorted(BASS_T, m.pos + 1e-4, "right")) - 1
    if i < 0 or m.pos > BASS[i][1] + .06:
        return 0.0, .5, 99.0
    a, b, h = BASS[i]
    u = (m.pos - a) / (b - a)
    if h is None:
        _, _, hi, lo = next(w for w in WAILS if w[0] == a)
        h = hi + (lo - hi) * u
    long = b - a
    held = .74 + .26 * exp(-(m.pos - a) / .16)
    return held * float(ease(m.pos - a, -.005, .025) * ease(b + .05 - m.pos, 0, .05)) * (1 if long < 1 else .95), h, m.pos - a


def steady(m):
    """The same for whole surfaces: where one note only makes room for a kick, the blue sinks, but it doesn't go out and on again."""
    strong, high, old = bass(m)
    i = int(np.searchsorted(BASS_T, m.pos + 1e-4, "right")) - 1
    if strong < .6 and i >= 0:
        before = m.pos - BASS[i][1] if m.pos > BASS[i][1] else m.pos - BASS[i - 1][1] if i else 9
        after = BASS_T[i + 1] - m.pos if m.pos > BASS[i][1] and i + 1 < len(BASS) else 0
        if before < 1.6 * SIX and after < 1.6 * SIX:
            return .6, high if high != .5 or i + 1 >= len(BASS) or BASS[i][2] == .5 else (BASS[i][2] or .3), old
    return strong, high, old


def voice(m):
    """How loud the voice is, without its shivers."""
    return sum(m.level("voice", .02 * k) for k in range(-1, 4)) / 5


# ── stones: a body is a list of planes, (direction, how far out) ──────────────────────────
def _unit(p):
    p = np.asarray(p, float)
    n = np.linalg.norm(p[:, :3], axis=1)
    return p / n[:, None]


def _raw():
    """As it comes out of the ground: eight big faces, a long one, a little crooked, with some of its corners gone."""
    p = [[sx * a, sy * b, sz * c, 1] for sx in (1, -1) for sy in (1, -1) for sz in (1, -1) for a, b, c in [(.145 + .012 * sy, .53 + .05 * sx, .60 - .06 * sx * sz)]]
    p += [[1, .12, .10, 5.9], [-1, .06, -.10, 6.2], [.10, 1, .22, 1.52], [-.09, -1, .28, 1.45], [.06, .25, 1, 1.42], [.05, -.2, -1, 1.35]]
    return _unit(p)


def _brilliant(long=1.0, table=.42):
    """The finished cut, 33 planes: the table first, then bezels, upper and lower facets. long: drawn out to the sides (a marquise)."""
    p = [[0, 0, 1, table]]
    for n, off, lean, far in ((8, 0, .60, .80), (8, .5, .37, .645)):
        p += [[sin(lean) * cos((i + off) * TAU / n), sin(lean) * sin((i + off) * TAU / n), cos(lean), far] for i in range(n)]
    for n, off, lean, far in ((8, 0, .73, .655), (8, .5, .86, .72)):
        p += [[sin(lean) * cos((i + off) * TAU / n), sin(lean) * sin((i + off) * TAU / n), -cos(lean), far] for i in range(n)]
    p = np.array(p)
    p[:, 0] /= long
    return _unit(p)


RAW, ROUND, LONG = _raw(), _brilliant(), _brilliant(5.2, .57)
# drop 2: which planes of LONG each blow cuts: first the ends, the table with the seventh (115:0), then all around
CUTS = [[1, 25], [5, 29], [3, 17], [7, 21], [9, 13, 18, 22], [11, 15, 20, 24], [0], [2, 6, 19, 23], [4, 8], [10, 14], [12, 16], [26, 30], [27, 31], [28, 32], []]
CUT_T = np.array(sorted([*WEIGHT[(WEIGHT > when(112)) & (WEIGHT < when(117))], *KICK[(KICK > when(116)) & (KICK < when(117, 1))], when(116, 12)]))
CUT_T = CUT_T[np.r_[True, np.diff(CUT_T) > .04]]


def _turn(axis, a):
    c, s = cos(a), sin(a)
    r = np.eye(3)
    i, j = ((1, 2), (2, 0), (0, 1))[axis]
    r[i, i] = r[j, j] = c
    r[i, j], r[j, i] = -s, s
    return r


def direction(x, y, z):
    v = np.array([x, y, z], F)
    return v / np.linalg.norm(v)


def add(light, at, what):
    """light[at] += what, where a place may come up more than once."""
    for k in range(3):
        light[:, k] += np.bincount(at, what[:, k], len(light))


class Stone:
    """The stone as it stands at this moment, the same for every surface of the room."""

    def __init__(self, planes, turn, lamps=(), bass=(0.0, .5), fire=0.0, rough=None, plane=None, behind=-.75, broad=.10):
        self.n = (planes[:, :3] @ turn.T).astype(F)          # where each plane looks: x right, y up, z toward us
        self.c = planes[:, 3].astype(F)
        self.lamps, self.bass, self.fire = list(lamps), bass, fire
        self.turn, self.tremble = turn, 0.0
        self.inner, self.dust = [], .10                      # for the screen: lights inside the stone, and how much its veils catch of the lamps
        self.broad = broad                                   # how far round the blue reaches
        self.rough = rough                                   # planes that are still black skin
        self.behind = behind                                 # where the blue comes from: below 0 from behind the stone. A finished one lets nothing through, there it has to come from the front
        if plane:                                            # (number, light): a lamp exactly where this plane throws it at us
            k, light = plane
            front = np.nonzero((self.n[:, 2] > .30) & (np.arange(len(self.n)) > (0 if behind > 0 else -1)))[0]        # never the table of a cut stone, it is too big
            if len(front) and light > .01:
                n = self.n[front[k % len(front)]]
                self.lamps.append((2 * n[2] * n - rgb(0, 0, 1), .985, light))

    def front(self, x, y, second=False):
        """For every place: the plane that faces us (-1: none), how high it lies there, and (second) how far behind it the next one is. x and y broadcast."""
        shape = np.broadcast_shapes(x.shape, y.shape)
        z, back, t = np.full(shape, 99, F), np.full(shape, -99, F), np.empty(shape, F)
        z2 = np.full(shape, 99, F) if second else None
        first, bits = z.view(np.int32), t.view(np.int32)
        hidden = self.hidden(x, y) if x.shape[0] == y.shape[1] == 1 and z.size > 20000 and not second else ()       # only for a grid: a row of x, a column of y
        for i, (a, b, c) in enumerate(self.n):
            if abs(c) < .02 or i in hidden:
                continue
            if c > 0:                                        # heights from 16 up, so that they are all positive, and the number of the plane in the last bits
                np.add((16 + (self.c[i] - a * x) / c), (-b / c) * y, out=t)
                np.maximum(t, 0, out=t)
                np.bitwise_and(bits, ~63, out=bits)
                np.bitwise_or(bits, i, out=bits)
                if second:
                    np.minimum(z2, np.maximum(t, z), out=z2)
                np.minimum(first, bits, out=first)
            else:
                np.maximum(back, np.add(((self.c[i] - a * x) / c), (-b / c) * y, out=t), out=back)
        who = (first & 63).astype(np.int16)
        behind = z2 - z if second else None
        z -= 16
        who[z <= back] = -1
        return who, z, behind

    def hidden(self, x, y):
        """Planes that surely can't be seen anywhere, found on a coarse grid: work saved."""
        n = self.n[:, 2] > .02
        k = np.nonzero(n)[0]
        gx, gy = -self.n[k, 0] / self.n[k, 2], -self.n[k, 1] / self.n[k, 2]
        px, py = x.ravel()[8::16], y.ravel()[4::8]
        z = (self.c[k] / self.n[k, 2] + (gx * px[:, None])[:, None] + (gy * py[:, None])[None]).reshape(-1, len(k))
        low = z.min(1)
        # inside a cell a plane can come closer to the lowest one by no more than their slopes differ
        top = z.argmin(1)
        reach = np.abs(gx - gx[top][:, None]) * abs(px[1] - px[0]) * .56 + np.abs(gy - gy[top][:, None]) * abs(py[1] - py[0]) * .56
        return set(k[(z - low[:, None] > reach).all(0)].tolist())

    def inside(self, who, x, y, z, bounces=3, dense=2.3):
        """The way of the light that we see at these places (flat arrays): bent where it enters through plane `who`, then thrown from plane to plane. Where it gets out,
        it sees a lamp, or the dark, or the blue behind the stone. Returns that light."""
        out = np.zeros((len(who), 3), F)
        room, seen = np.empty((2, len(self.n) * 2048), F), []
        for a in range(0, len(who), 2048):                   # in portions that stay in the fast memory
            s = slice(a, a + 2048)
            seen += self._inside(a, who[s], x[s], y[s], z[s], bounces, dense, room)
        self.sees(out, *(np.concatenate(v, -1) for v in zip(*seen)))
        k = out.max(1)
        out *= (k / (k + .05))[:, None]                      # what is hardly lit is black: no brown
        return out

    def _inside(self, first, who, x, y, z, bounces, dense, room):
        """What leaves the stone: [(number of the place, direction, from where, how much), ...]."""
        seen = []
        n, facing, number = self.n, self.n[:, 2], np.arange(len(self.n), dtype=np.int32)[:, None]
        enter = ((facing / dense - np.sqrt(np.maximum(1 - (1 - facing ** 2) / dense ** 2, 0)))[:, None] * n).astype(F)
        enter[:, 2] -= 1 / dense
        p, d = np.stack([x, y, z]).astype(F), enter.T[:, who]
        at, left = np.arange(first, first + len(who)), np.ones(len(who), F)                # which of them are still on their way, and how much light they carry
        for step in range(bounces):
            size = len(n) * len(at)
            quick, gap = room[0, :size].reshape(len(n), -1), room[1, :size].reshape(len(n), -1)
            np.matmul(n, p, out=gap)
            np.subtract(self.c[:, None] + 1e-4, gap, out=gap)
            np.maximum(gap, 1e-4, out=gap)
            np.divide(np.matmul(n, d, out=quick), gap, out=quick)           # how soon each plane is met: the largest is the first
            bits = quick.view(np.int32)                      # to know which one it was, its number goes into the last bits, where it doesn't matter
            bits &= ~63
            bits |= number
            bits = bits.max(0)
            who = bits & 63
            p += d / np.maximum(bits.view(F), 1e-3)
            k = n.T[:, who]
            c = np.einsum("ij,ij->j", k, d)
            out = 1 - (1 - c * c) * dense * dense            # below 0: it can't get out here
            go = np.nonzero(out > 0)[0]
            if len(go):
                o, cg = out[go], c[go]
                free = np.minimum(o * 5, 1)
                seen.append((at[go], dense * d[:, go] + (np.sqrt(o) - dense * cg) * k[:, go], p[:, go], left[go] * free))
                left[go] *= 1 - free
            left *= .94
            d -= 2 * c * k
            stay = np.nonzero(left > .06)[0]
            if len(stay) < .8 * len(at):
                at, left, p, d = at[stay], left[stay], p[:, stay], d[:, stay]
                if not len(at):
                    return seen
        return seen + [(at, d, p, left * .7)]

    def sees(self, light, at, d, p, much):
        """Adds to light[at] what comes from direction d (3, n), seen from p."""
        for number, (l, w, strong) in enumerate(self.lamps):
            c = l @ d
            i = np.nonzero(c > w - .22)[0]
            if strong < .01 or not len(i):
                continue
            q = p[:, i]
            u = c[i] - w + .045 * (l @ q)                    # the lamps are near, so a facet is never one flat colour
            if self.fire:
                u += .055 * np.sin(2.1 * q[0] + 1.3 * q[1])
            u *= 20
            k = much[i] * strong
            on = at[i]
            if not self.fire:
                v = np.clip(u, 0, 1)
                add(light, on, (v * v * (3 - 2 * v) * k)[:, None] * ICE)
                continue
            side = self.fire * (1 if number % 2 else -1)
            for ch in range(3):                              # the edge of a lamp is not where it is for the other colours: that is all a diamond's fire is
                v = np.clip(u + side * (1.0, -.30, -1.0)[ch], 0, 1)
                light[:, ch] += np.bincount(on, v * v * (3 - 2 * v) * k * ICE[ch], len(light))
        strong, high = self.bass[:2]
        if strong > .01:
            l = direction(0, 1.7 * high - .85, self.behind)
            c = l @ d * .86 + self.broad + .055 * l[2] * p[0] * np.sign(d[0]) + .16 * l[1] * p[1]
            i = np.nonzero(c > .36)[0]
            c = np.minimum(c[i], 1)
            c *= c
            c = c * c * strong
            if self.tremble:                                 # a held note stands in the stone as rings, and they shiver
                q = p[:, i]
                c *= .30 + .85 * (.5 + .5 * np.sin(self.tremble + 11 * np.sqrt(.12 * q[0] * q[0] + (q[1] - 1.6 * l[1]) ** 2 + q[2] * q[2]))) ** 1.5
            add(light, at[i], (much[i] * c)[:, None] * (1.25 * VOLT) + (much[i] * np.maximum(c - .45, 0) * 1.1)[:, None] * HOT)

    def skin(self, who, x, y):
        """What the planes that face us mirror from outside at these places: the lamps, brightest where they hit, and hardly anything else."""
        r = 2 * self.n[:, 2:3] * self.n
        r[:, 2] -= 1
        out = np.zeros(who.shape, F)
        v = np.empty(who.shape, F)
        for l, w, light in self.lamps:
            wide = min(.16, 1.06 - w)
            c = np.append((r @ l - w + .06) / wide, -99).astype(F)
            if light < .01 or c.max() < -2:
                continue
            u = c.take(who, mode="wrap")
            u += (.05 * l[0] / wide) * x
            u += (.16 * l[1] / wide) * y
            np.clip(u, 0, 1, out=u)
            np.multiply(u, u, out=v)
            u *= v
            u *= light
            out += u
        out *= (.66 + (.34 * np.sin(1.15 * x)) * np.cos(1.3 * y)) + (.34 * np.cos(1.15 * x)) * np.sin(1.3 * y)             # never quite even
        return out


# how the stone turns: with every kick a step round its long axis, with every snare another way
_lean = S.dice(5, len(SNARE), 2) * 2 - 1


def spin(m, step=.39, drift=.22, lean=.20):
    """The turning at this moment. Fast away, slow to arrive, never quite still; a held bass makes it tremble."""
    i, ago = since(KICK, m.pos)
    j, late = since(SNARE, m.pos)
    roll = step * (i + float(S.snap(ago / .26, 5))) + drift * m.pos
    a, b = _lean[max(0, j - 1)], _lean[max(0, j)]
    way = a + (b - a) * float(S.snap(late / .22, 5))
    strong, _, old = bass(m)
    shake = .012 * strong * sin(TAU * 13 * m.pos) * min(1, old / .3)
    return _turn(1, lean * way[0]) @ _turn(2, .30 * lean * way[1]) @ _turn(0, roll + shake)


KEY, RIM, LOW = direction(.30, .80, .55), direction(-.82, -.22, .50), direction(.92, .10, -.35)      # the lamps of the studio, everything else there is black


def lamps(k=1.0, cut=False):
    """cut: the finished stone gets two more, small ones, there it has something to do with them."""
    return [(KEY, .86, 1.0 * k), (RIM, .92, .85 * k), (LOW, .90, .75 * k)] + ([(direction(.10, -.75, .62), .93, .9 * k), (direction(-.55, .60, -.45), .92, .8 * k)] if cut and k else [])


# what the stone does in each phrase of the drops: first bar -> (which stone, how near, lamps, fire, step of the kick, slow turning)
PHRASES = [(45, "raw", 1.00, 1.0, .0, .39, .25), (49, "raw", 1.45, .9, .0, .52, .55), (53, "raw", 1.0, 1.0, .0, .39, .25), (57, "raw", 1.45, .9, .0, .39, .40),
           (61, "raw", 1.2, 1.0, .0, .39, .25), (65, "raw", 1.35, .22, .0, .30, .35), (73, "twin", 1.35, 1.0, .0, .39, .30), (81, "raw", 1.65, 1.0, .0, .52, .70),
           (85, "raw", 1.0, .55, .0, .39, .0), (117, "long", 1.30, 1.0, 1.0, .39, .25), (121, "long", 1.85, .9, 1.0, .52, .40), (125, "long", 1.30, 1.0, 1.0, .39, .25),
           (129, "four", 1.62, 1.0, 1.0, .30, .30), (133, "long", 1.6, 1.0, 1.0, .39, .30), (137, "long", 1.35, .30, .0, .30, .35), (145, "eight", .93, 1.0, 1.0, .39, .30),
           (153, "wall", .465, 1.0, 1.0, .52, .60), (157, "long", 1.30, .6, 1.0, .39, .0)]


def phrase(m):
    return next((p for p in reversed(PHRASES) if m.bar >= p[0] - 1e-6), PHRASES[0])


def turning(m, more=0.0, plane=0, whole=False):
    """The stone in the grooves. more: another one a little further round, plane: which of its planes the snare lights, whole: the long one also where the screen shows round ones."""
    _, kind, _, k, fire, step, drift = phrase(m)
    if whole and kind in ("four", "eight", "wall"):
        kind = "long"
    i, ago = since(SNARE, m.pos)
    turn = spin(m, step, drift, .20)
    if kind in ("four", "eight", "wall"):                            # these look at us: they turn like a wheel and nod
        turn = _turn(1, .16 * sin(.9 * m.pos) + .20 * float(_lean[max(0, i)][0])) @ _turn(0, .20 * cos(1.1 * m.pos)) @ _turn(2, .5 * step * (since(KICK, m.pos)[0] + float(S.snap(since(KICK, m.pos)[1] / .26, 5))) + .3 * m.pos)
    elif kind == "long":                                     # a marquise shows its face: it rocks instead of rolling
        j, a = since(KICK, m.pos)
        old, new = (j - 1) % 4 - 1.5, j % 4 - 1.5
        x = old + (new - old) * float(S.snap(a / .24, 5))
        turn = _turn(1, .11 * float(_lean[max(0, i)][0]) + .06 * sin(1.3 * m.pos)) @ _turn(0, .36 * x + .15 * sin(drift * 4 * m.pos))
    if more:
        turn = turn @ _turn(2, more)
    b = bass(m)
    s = Stone({"long": LONG, "four": ROUND, "eight": ROUND, "wall": ROUND}.get(kind, RAW), turn, lamps(k, kind == "long"), b, fire, plane=(i * 5 + plane, 1.25 * exp(-ago / .11)), behind=-.75 if kind in ("raw", "twin") else .45, broad={"long": .22, "eight": .18}.get(kind, .04))
    if kind not in ("four", "eight", "wall"):
        s.tremble = 40 - 5.5 * m.pos % TAU + .5 * sin(TAU * 12.5 * m.pos)
    return s


# ── graphite ──────────────────────────────────────────────────────────────────────────────
WIDE, HIGH = 1024, 256


def _hills(cx, cy, seed):
    """Soft noise, WIDE x HIGH; it closes from right to left."""
    g = np.random.default_rng(seed).random((cy + 2, cx), F)
    x, y = np.arange(WIDE) / WIDE * cx, np.arange(HIGH) / HIGH * cy
    i, j = x.astype(int), y.astype(int)
    u, v = x - i, (y - j)[:, None]
    u, v, i1 = u * u * (3 - 2 * u), v * v * (3 - 2 * v), (i + 1) % cx
    return ((g[j][:, i] * (1 - u) + g[j][:, i1] * u) * (1 - v) + (g[j + 1][:, i] * (1 - u) + g[j + 1][:, i1] * u) * v).astype(F)


@lru_cache(1)
def coal():
    """A wall of graphite, 1024 x 256, made once (a third of a second): which way each spot looks (3, h, w), how far the next seam is, how much it shines, and which layer it belongs to."""
    r = np.random.default_rng(3)
    v = np.arange(HIGH, dtype=F)[:, None] + 26 * (_hills(5, 2, 1) - .5) + 10 * (_hills(17, 4, 2) - .5) + 2.6 * (_hills(70, 9, 3) - .5)
    cut = np.cumsum(r.uniform(5, 15, 60)) - 30
    layer = np.clip(np.searchsorted(cut, v.ravel()).reshape(v.shape), 1, len(cut) - 1)
    top, low = cut[layer], cut[layer - 1]
    u = (v - low) / (top - low)
    h = r.uniform(-1.6, 1.6, len(cut) + 1)[layer] + 3.2 * np.sqrt(np.clip(u, 0, 1)) + 2.0 * (_hills(40, 24, 6) - .5) + 1.1 * (_hills(220, 100, 7) - .5) + .55 * (_hills(60, 200, 8) - .5)
    # flakes: small mirrors, longer than high, each with its own mind
    n, cell = 9000, 9.0
    fx, fy = r.random((2, n)).astype(F)
    fx, fy = fx * WIDE, fy * (HIGH + 80) * 2.9 - 100
    gx, gy = np.meshgrid(np.arange(WIDE, dtype=F), np.zeros(HIGH, F))
    gy = v * 2.9
    order = np.full((int((HIGH + 80) * 2.9 / cell) + 20, int(WIDE / cell) + 2, 4), -1, np.int32)
    for i in range(n):
        b = order[int((fy[i] + 100) / cell), int(fx[i] / cell)]
        k = np.nonzero(b < 0)[0]
        if len(k):
            b[k[0]] = i
    best, flake = np.full(v.shape, 1e9, F), np.zeros(v.shape, np.int32)
    cy, cx = ((gy + 100) / cell).astype(int), (gx / cell).astype(int)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            for k in range(4):
                i = order[np.clip(cy + dy, 0, order.shape[0] - 1), np.clip(cx + dx, 0, order.shape[1] - 1), k]
                d = np.where(i >= 0, (gx - fx[i]) ** 2 + (gy - fy[i]) ** 2, 1e9)
                near = d < best
                best, flake = np.where(near, d, best), np.where(near, i, flake)
    nx = -(np.gradient(h, axis=1) * .50 + r.normal(0, .20, n)[flake] * (.5 + _hills(20, 9, 11)))
    ny = np.gradient(h, axis=0) * .50 + r.normal(0, .26, n)[flake] * (.5 + _hills(20, 9, 12))
    size = 1 / np.sqrt(1 + nx * nx + ny * ny)
    shine = (.25 + .95 * r.random(n)[flake] ** 3 + .5 * (_hills(120, 200, 9) - .5)).clip(.05)
    return np.stack([nx * size, ny * size, size]).astype(F), np.minimum(v - low, top - v).astype(F), shine.astype(F), layer.astype(np.int16)


def grazed(rows, cols, x, y, lamp, reach=2.6):
    """How bright graphite looks: rows and cols say which part of the wall, x and y where that is, lamp = (x, y, how far in front of it)."""
    n, _, shine, _ = coal()
    if cols[-1] - cols[0] == len(cols) - 1:                  # side by side: no need to pick them one by one
        cols = slice(cols[0], cols[-1] + 1)
        n, shine = n[:, rows, cols], shine[rows, cols]
    else:
        n, shine = n[:, rows][:, :, cols], shine[rows][:, cols]
    lx, ly, lz = lamp[0] - x, lamp[1] - y, lamp[2]
    d2 = lx * lx + ly * ly + lz * lz
    near = 1 / np.sqrt(d2)
    hx, hy, hz = lx * near, ly * near, lz * near + 1
    s = np.clip((n[0] * hx + n[1] * hy + n[2] * hz) / np.sqrt(hx * hx + hy * hy + hz * hz), 0, 1)
    even = np.clip((n[0] * lx + n[1] * ly + n[2] * lz) * near, 0, 1)
    s = s * s
    s = s * s
    s = s * s
    s = s * s * s                                            # to the 24th
    far = d2 / reach ** 2
    return (.10 * even + 1.35 * s * shine) / (1 + far * np.sqrt(far))


# the load: how much room is left for the black between the jaws. Before a drop it never opens
LOAD = [(1, 1.0), (5, .93), (9, .84), (13, .76), (16, .70), (17, .58), (25, .48), (31, .40), (32.99, .37), (33, .27), (37, .19), (38.97, .12), (39, .025), (41, .02)]
LOAD2 = [(97, 1.0), (101, .82), (104, .66), (104.99, .60), (105, .42), (109, .22), (110.97, .12), (111, .025), (113, .02)]


def room_left(m):
    """The same with the pulse: each one is a push that gives back a little."""
    path = LOAD if m.bar < 60 else LOAD2
    now = along(path, m.bar)
    i, ago = since(PULSE, m.pos)
    if ago < .7:
        now *= 1 - .22 * exp(-ago / .09)
    return now


def lamp_at(m):
    """Where the lamp of the voice stands: it walks along the wall, four bars one way, four back, and up with the melody."""
    u = (m.bar - 1) / 8 % 1
    x = -6.2 + 12.4 * float(ease(1 - abs(2 * u - 1), .04, .96))
    p = m.pitch(.04, "voice.pitch")
    return x, (.55 * (np.clip((p - 66) / 12, -1, 1) if p > 40 else 0)), .42


# ── the ceiling ───────────────────────────────────────────────────────────────────────────
OVER = AX * 5.4, (3.5 - ROW) * .27                       # where the lights of the ceiling lie in the stone


def cast(r, stone, light=1.0, near=1.0, bounces=2):
    """The stone, as big as the room: each strip is a cut through it."""
    if "ceiling" not in r.want:
        return
    c, x, y = r.ceiling, OVER[0] / near, OVER[1] / near
    who, z, _ = stone.front(x, y)
    at = np.nonzero(who.ravel() >= 0)[0]
    if not len(at) or light < .01:
        return
    w = who.ravel()[at]
    if stone.rough is not None:
        at = at[~stone.rough[w]]
        if not len(at):
            return
        w = who.ravel()[at]
    out = np.zeros((c.shape[0] * c.shape[1], 3), F)
    out[at] = stone.inside(w, np.broadcast_to(x, who.shape).ravel()[at], np.broadcast_to(y, who.shape).ravel()[at], z.ravel()[at], bounces) + cold(stone.skin(who, x, y).ravel()[at] * .85)
    c += out.reshape(c.shape) * light


def wall(c, m, light, lamp=None):
    """The black layers up there, where the lamp grazes them: each strip is one of them."""
    if light < .01:
        return
    x, y, far = lamp or lamp_at(m)
    k = grazed((ROW[:, 0] * 29 + 20).astype(int), (np.arange(c.shape[1]) * 3 + 200) % WIDE, AX * 6, (3.5 - ROW) * .55, (x, y * 2, far * 1.6), 3.2)
    c += cold(np.minimum(k * light, .9))


def seams(c, m, light, w=None, white=0.0, step=True):
    """The load on the ceiling: the light in every strip is squeezed together toward the middle, the narrower the brighter. In the verses each eighth of the bass lights another strip."""
    w = room_left(m) if w is None else w
    half = max(.012, w * .92)
    k = np.clip((half - np.abs(AX)) / (.012 + .25 * half * (1 - white)), 0, 1) * min(1.0, .16 / half + .10)
    grain = .55 + .45 * S.noise(AX * 14 / max(.1, half) + 9, ROW * 3.7 + .6 * m.pos, 0, 31)
    rows = 1.0
    if step:
        n, ago = since(EIGHTHS, m.pos)
        rows = .30 + .70 * exp(-ago / .16) * ((ROW * 5 + 3 * n) % 8 < 3) if n >= 0 and ago < 1 else .30
    k = 1.5 * k * light * (grain + (1 - grain) * white) * rows
    c += k[..., None] * hotter(white)
    c += (np.clip(1 - np.abs(np.abs(AX) - half) / .02, 0, 1) * light * .5 * np.clip(1.2 - w, 0, 1) * rows)[..., None] * HOT       # the jaws


def burst(c, m, light=1.0, track=KICK, tau=.17):
    """The kick: a hard white line leaves the middle of the room to both sides."""
    i, ago = since(track, m.pos)
    if ago < .45:
        at = 1.25 * (1 - np.exp(-np.maximum(0, ago - .010 * ROW) / .075))
        k = np.clip(1.25 - np.abs(np.abs(AX) - at) / (.020 + .025 * exp(-ago / .03)), 0, 1) * exp(-ago / tau) * light
        c += k[..., None] * ICE


def glints(c, m, light=.6):
    """The hats: four lights each, always somewhere else."""
    for i, ago, v in zip(*m.recent("hat", .10)):
        a = S.dice(int(i), 2)
        x = a[1] * 1.9 - .95
        c[int(a[0] * 7.99)] += (light * v * exp(-ago / .04) * bump(AX[0] - x, .02))[:, None] * ICE
        if v > .85:                                          # an open one: both sides, wider, and it rings a little
            c[int(a[0] * 7.99)] += (1.4 * light * exp(-ago / .06) * bump(np.abs(AX[0]) - abs(x), .05))[:, None] * ICE


_rainbow = np.stack([np.interp(np.linspace(0, 1, 64), p, v) for p, v in (((0, .20, .32, .40, .86, 1), (1, 1, .45, 0, 0, .30)), ((0, .07, .26, .52, .70, .82), (0, .05, .62, .75, .25, 0)), ((0, .38, .54, 1), (0, 0, 1, 1)))], 1).astype(F)


def fire(r, m, light=1.0, n=54, step=.33, long=.13):
    """What a cut diamond throws on the walls when light falls on it: small rainbows, and because it is one stone they all run at once when the kick turns it."""
    if light < .01 or "ceiling" not in r.want:
        return
    a = S.dice(91, 6, n)
    i, ago = since(KICK, m.pos)
    turn = step * (i + float(S.snap(ago / .26, 5))) + .05 * m.pos
    way = np.where(a[2] < .5, -1, 1) * (.6 + .8 * a[3])
    x = ((a[0] * 2.8 + turn * way) % 2.8) - 1.4
    quick = 1 + 3.0 * exp(-ago / .05)                        # drawn out while they run
    w = long * (.6 + .9 * a[4]) * quick
    row = (a[1] * 8).astype(int) % 8
    k = light * (.45 + .55 * a[5]) * (.65 + .5 * hit(SNARE, m, .12)) / quick ** .4
    u = (AX - x[:, None]) / (w * np.sign(way))[:, None] + .5
    j, at = np.nonzero((u > 0) & (u < 1))
    u = u[j, at]
    add(r.ceiling.reshape(-1, 3), row[j] * AX.shape[1] + at, _rainbow[(u * 63).astype(int)] * (k[j] * np.minimum(1, 6 * np.minimum(u, 1 - u)))[:, None])


# ── the triangle: the edge the stone was cut on ───────────────────────────────────────────
def cut_edge(r, m, light=1.0, rainbow=0.0):
    """Blue as high as the bass is (low: over the booth, high: at the tip), white sides for the snare, the side over the screen for the kick."""
    t = r.triangle
    strong, high, old = steady(m)
    if strong > .01:
        grain = .75 + .25 * np.sin(TRI_U * 9 + TIP * 14 - 7 * m.pos)
        t += (bump(TIP - high, .34) * strong * grain * light * .85)[:, None] * VOLT + (bump(TIP - high, .10) * strong * exp(-old / .2) * light)[:, None] * HOT
    j, ago = since(SNARE, m.pos)
    if ago < .6:
        side = TRI_SIDE == 1 + j % 2
        t += ((side * .9 + (~MOUTH & ~side) * .12) * exp(-ago / .10) * light)[:, None] * ICE
    t += (MOUTH * np.clip(1.2 - np.abs(np.abs(TRI_U) - 1.2 * (1 - exp(-since(KICK_CALM, m.pos)[1] / .07))) / .07, 0, 1) * hit(KICK_CALM, m, .15) * light * .8)[:, None] * ICE
    t += (bump(TIP - 1, .07) * m.hit("vocal", .13) * .8 * light)[:, None] * ICE         # the voice: the tip
    if rainbow:
        i, ago = since(KICK, m.pos)
        u = (TIP * 1.3 + .33 * (i + float(S.snap(ago / .26, 5))) + .05 * m.pos) % 1 * 5
        t += (_rainbow[(np.clip(u, 0, .999) * 63).astype(int)] * ((u < 1) * ~MOUTH * rainbow)[:, None])


# ── the heads: spots on the walls, and lenses ─────────────────────────────────────────────
AZIMUTH = [62, 44, 26, 0, 0, -26, -44, -62]              # the heads over the booth never move: where they point, the light arrives on time


def thrown(r, m, light=1.0, prism=False):
    """Blue on the side walls while a bass note sounds, the outer two for the low ones, the inner two for the high ones; one white lens for each snare; the wall behind the booth for the kick."""
    h = r.heads
    strong, high, _ = bass(m)
    low = float(ease(high, .62, .52))
    h.dim[[0, 7]], h.dim[[1, 6]] = .55 * light * strong * low, .55 * light * strong * (1 - low if high > .35 and high != .5 else .6 * (high > .35))
    j, ago = since(SNARE, m.pos)
    h.dim[2 if j % 2 else 5] = .8 * light * exp(-ago / .07) * (ago < .3)
    wall_spots(r, m, .85 * light * hit(KICK_CALM, m, .13), prism=prism)


def wall_spots(r, m, dim, color="white", y=2.45, prism=False, wide=1.0):
    """The four in the middle of the room, on the wall behind the booth, beside the screen."""
    h = r.heads
    h.aim(MID, [(x * wide, y, -.3) for x in (2.35, 1.70, -1.80, -2.45)])
    h.paint(MID, color)
    h.dim[MID] = dim
    if prism:
        h.prism[MID], h.spin[MID] = True, .35


# ── the scenes ────────────────────────────────────────────────────────────────────────────
def blast(q, m, r):
    """1. The song begins with a chord that is cut off. For less than half a second one sees where one is: under a black mountain. Then nothing, and somewhere below something begins to hum."""
    c = r.ceiling
    k = float(ease(m.pos, .02, .06) * ease(.47 - m.pos, 0, .03))
    if k:
        wall(c, m, 2.4 * k, (6 * (1 - m.pos * 3.4), .2, 1.1))
        r.triangle += (np.clip(1.2 - np.abs(TIP - m.pos * 2.4) / .16, 0, 1) * k * .8)[:, None] * ICE
        wall_spots(r, m, .6 * k)
    seams(c, m, .5 * m.level("sub"))


def layers(q, m, r):
    """2-15. The bass climbs out of the dark in eighths, each of them glows in another layer. The voice is the lamp that grazes the black."""
    c = r.ceiling
    sub, v = m.level("sub"), voice(m)
    if m.bar >= 16:                                          # it all slides down, off to the back wall
        u = (m.bar - 16) / .97
        at = 8.6 * u ** 1.4 - .5
        c += (bump(ROW - at, .55 + .5 * u) * (.25 + .75 * S.noise(AX * 5, ROW, 3 * u, 4)) * .8 * ease(1 - u, 0, .06))[..., None] * VOLT
        r.triangle += (bump(TIP - 1.15 * u, .13) * ~MOUTH * .7 * (1 - u))[:, None] * VOLT
        return
    wall(c, m, 1.5 * v ** 1.3)
    seams(c, m, .95 * sub * float(ease(m.bar, 1.5, 5)))
    for b in (5, 9, 13):                                     # a new note
        ago = m.pos - when(b)
        if 0 <= ago < 1.5:
            c += (bump(ROW - 9 * ago, .7) * .45 * exp(-ago / .6))[..., None] * VOLT
    n, ago = since(EIGHTHS, m.pos)
    u = (n % 8) / 8 if (n // 8) % 2 else 1 - (n % 8) / 8
    r.triangle += (bump(TIP - u, .09) * ~MOUTH * exp(-ago / .16) * .75 * sub)[:, None] * VOLT
    grazing_heads(r, m, .55 * v)


def grazing_heads(r, m, dim):
    """One white spot walks along the wall behind the booth, where the lamp of the voice is."""
    h = r.heads
    x = lamp_at(m)[0] / 6.2
    h.aim(MID, [(2.1 * x + d, 2.5, -.3) for d in (.5, .1, -.1, -.5)])
    near = np.exp(-((np.array([.75, .25, -.25, -.75]) - x) / .35) ** 2)
    h.dim[MID] = dim * near


CHORDS = [when(b) for b in (17, 19, 21, 25, 27, 29, 32)] + [when(b) for b in (89, 91, 93, 99)]


def alone(q, m, r):
    """17-32. A blow, and the voice is alone with its lamp. From 25 the bass is back underneath, and there is less room. At 31 it slides down once more."""
    c, v = r.ceiling, voice(m)
    first = m.pos - when(17)
    if first < 1.2:
        burst(c, m, .9, np.array([when(17)]), .5)
        wall(c, m, 1.8 * exp(-first / .35), (0, 0, 1.4))
    wall(c, m, 1.75 * v ** 1.3)
    i, ago = since(np.array(CHORDS), m.pos)
    seams(c, m, .75 * (.30 * exp(-ago / 1.1) + m.level("sub") * float(ease(m.bar, 24.9, 25.1))), step=m.bar >= 28)
    if 31 <= m.bar < 32.2:
        u = (m.pos - when(31)) / 1.5
        c += (bump(ROW - 8.5 * max(0, u) ** 1.3, .6 + .5 * u) * .7 * float(ease(1.15 - u, 0, .3)) * (.3 + .7 * S.noise(AX * 5, ROW, 3 * u, 4)))[..., None] * VOLT
    r.triangle += ((.07 + .4 * bump(TIP - .5 - .5 * np.clip(TRI_U * 0 + lamp_at(m)[0] / 6.2, -1, 1), .2)) * ~MOUTH * v ** 1.2)[:, None] * ICE
    grazing_heads(r, m, .7 * v)


def press(q, m, r):
    """33-38 and 105-110. A pulse, first every beat, then every eighth. With each the black comes closer and the light in the seams is squeezed: narrower, brighter, whiter."""
    c, v = r.ceiling, voice(m)
    left = room_left(m)
    n, ago = since(PULSE, m.pos)
    k = exp(-ago / .13)
    grow = q.u
    seams(c, m, .10 + .40 * grow + (.62 - .30 * grow) * k * (ROW.astype(int) % 2 == n % 2 if m.bar > 36.9 else 1), white=.65 * grow, step=False)      # fast pulses take turns: every other strip
    wall(c, m, .9 * v ** 1.3 * (1 - .6 * grow) * float(ease(q.bar, .2, 1.4)))
    c *= np.where(np.abs(AX) < left * 1.1 + .03, 1, .35)[..., None]
    if q.beat < 1:                                           # from one moment to the next there is hardly anything left
        burst(c, m, .6, np.array([when(int(m.bar))]))
    t = r.triangle
    t += (np.clip((left * .9 - np.abs(TRI_U)) / .05, 0, 1) * MOUTH * (.35 + .6 * k))[:, None] * hotter(grow)
    t += (bump(TIP - (1 - (n % 8) / 8), .07) * ~MOUTH * k * (.4 + .4 * grow))[:, None] * VOLT
    grazing_heads(r, m, .5 * v * (1 - grow))


def line(q, m, r):
    """39-40 and 111-112. No bass at all, something climbs. One line as thin as a hair through the whole room, white, and it shivers; then it withdraws from the back to the booth.
    The second time it is drawn together until it is a single point."""
    c = r.ceiling
    second = m.bar > 100
    x = q.beat * 4
    u = min(1, x / 28)
    if x < 28:
        shiver = .02 * (1 - .6 * u) * np.sin(ROW * 2.4 + TAU * (3 + 6 * u) * m.pos)
        here = np.clip(9.5 - 9.0 * float(ease(u, .25, .97)) - ROW, 0, 1)
        k = np.clip(1.9 - np.abs(AX - shiver) / .010, 0, 1) * here * (.55 + .45 * u)
        c += k[..., None] * (HOT + (ICE - HOT) * u)
        wide = 1 - .985 * float(ease(u, .30, .98)) if second else 1.0
        r.triangle += (MOUTH * np.clip((wide - np.abs(TRI_U)) / .03, 0, 1) * (.35 + .55 * u))[:, None] * (HOT + (ICE - HOT) * u)
        wall(c, m, .35 * voice(m) * (1 - u))
        a = m.pos - when(int(m.bar - q.bar + .01))
        c += (np.clip(1.3 - np.abs(AX) / .02 / (1 + 40 * exp(-a / .05)), 0, 1) * exp(-a / .12) * .8)[..., None] * ICE          # it snaps shut
    if x >= 28:                                              # a snare, a kick: the line breaks, and it is black
        s, k = m.pos - when(int(m.bar), 12), m.pos - when(int(m.bar), 14)
        r.triangle += (~MOUTH * exp(-s / .05) * .9)[:, None] * ICE
        if k >= 0:
            burst(c, m, 1.2, tau=.10)


def held(m, w=1.06):
    """The held note on the ceiling: blue from wall to wall, or w wide, in ripples that tremble. Returns (how blue, how hot, where)."""
    strong = bass(m)[0]
    shake = .010 * sin(TAU * 11 * m.pos)
    ripple = np.sin(AX * 21 + ROW * 1.9 + shake * 60) * np.sin(AX * 8.3 - ROW * 1.1 - 9 * m.pos) + .6 * np.sin(AX * 47 + 17 * m.pos + ROW)
    on = np.clip((w - np.abs(AX + shake)) / .015, 0, 1)
    heavy = .55 + .45 * np.clip(1 - ROW / 7 * .8, 0, 1)
    return np.clip(.60 + .24 * ripple, .10, 1) * on * heavy * strong, np.clip(ripple - .62, 0, 1) * on * strong * .9, on, shake


def weight(q, m, r):
    """41-44, the drop, and still no drums: one enormous held note. The ceiling comes down: blue from wall to wall, it trembles, and with each of the eleven blows the black walls close in on it from both sides."""
    c = r.ceiling
    n, ago = since(WEIGHT, m.pos)
    n = n % 11 if n >= 0 else 0
    strong = bass(m)[0]
    left = lambda k: 1.06 - .072 * k  # noqa: E731
    w = left(n - 1) + (left(n) - left(n - 1)) * float(S.snap(ago / .10, 3)) if n else 1.06
    blue, hot, on, shake = held(m, w)
    c += (blue * (.80 + .20 * exp(-ago / .15)))[..., None] * VOLT + hot[..., None] * HOT
    c += (np.clip(1.6 - np.abs(np.abs(AX + shake) - w) / .014, 0, 1) * (.35 + .65 * exp(-ago / .12)))[..., None] * ICE
    if ago < .12 and q.beat < 15.8:
        c += (exp(-ago / .045) * (.95 if n == 0 else .5) * on)[..., None] * (ICE if n == 0 else HOT)
    t = r.triangle
    t += ((.35 + .45 * exp(-ago / .15)) * strong * (.7 + .3 * np.sin(TIP * 30 + 40 * m.pos)))[:, None] * VOLT
    t += ((np.abs(TIP - .5) < .02 + .5 * exp(-ago / .06)) * ~MOUTH * exp(-ago / .10) * .9)[:, None] * ICE
    h = r.heads
    h.dim[[0, 1, 6, 7]] = strong * (.45 + .5 * exp(-ago / .2))
    wall_spots(r, m, exp(-ago / .12) * .9)
    r.strobe = q.beat < 1.5
    drums_in(r, m, 44)


def drums_in(r, m, bar):
    """44:10-15 and 116: kick, snare, kick, with nothing in between."""
    x = (m.bar - bar) * 16
    if x >= 9.9:
        r.strobe = True
        r.ceiling *= .10
        r.triangle *= .10
        r.heads.dim *= .2
        burst(r.ceiling, m, 1.3)
        r.triangle += (~MOUTH * hit(SNARE, m, .06) * .95)[:, None] * ICE


def arrive(r, m, q):
    """45:0 and 117:0: the drums are there. For a blink everything is white, then blue rushes from the booth to the back wall."""
    if int(m.bar - q.bar + .01) in (45, 117) and q.beat < 2:
        ago = q.beat * T.beat_s
        r.strobe = True
        r.ceiling += (.95 * exp(-ago / .045)) * ICE
        at = 13 * ago - 1
        r.ceiling += (np.clip((at - ROW) * 1.2, 0, 1) * exp(-ago / .22) * .9)[..., None] * VOLT + (bump(ROW - at, .8) * exp(-ago / .3))[..., None] * HOT
        r.triangle += .9 * exp(-ago / .06) * ICE
        wall_spots(r, m, exp(-ago / .12))


def groove(q, m, r, rainbow=0.0):
    """The stone turns over the whole room, at 174: the kick throws it round, the snare lights one of its planes, the bass shines through it."""
    c = r.ceiling
    _, kind, near, k, *_ = phrase(m)
    stone = turning(m, whole=True)
    strong, high, old = steady(m)
    stone.bass = (strong, high)
    stone.lamps = [(l, w, s * (.55 if m.bar < 100 else .40 if m.bar < 145 else .30)) for l, w, s in stone.lamps[:-1]] + stone.lamps[-1:]           # up here the lamps are weaker: the room belongs to the blue, white cuts through it
    cast(r, stone, .95, min(1.9, .75 + .25 * near))
    if strong > .02:                                         # and it lies on all strips a little: a low note in the back, the high one over the booth
        lean = np.clip(.5 + 1.5 * (high - .5) * (1 - ROW / 3.5), 0, 1.25)
        c *= (.45 + 1.1 * lean)[..., None]
        flood = .20 if m.bar < 73 else .28 if m.bar < 100 else .45 if m.bar < 145 else .85          # more of it every time
        c += (lean * strong * (flood + .18 * exp(-old / .10)) * (.8 + .2 * np.sin(AX * 26 - 14 * m.pos)))[..., None] * VOLT
    if kind == "twin":                      # two stones grown together: left is right
        c[:] = np.maximum(c, c[:, ::-1])
    burst(c, m, .60)
    arrive(r, m, q)
    r.strobe = r.strobe or (m.bar % 1 < .25 and int(m.bar) in (73, 77, 141, 145))
    glints(c, m, .55)
    if rainbow:
        fire(r, m, rainbow)
    cut_edge(r, m, 1.0, .55 * rainbow)
    thrown(r, m, 1.0, prism=rainbow > .5)


def wail(q, m, r):
    """55-56, 71-72, 127-128, 143-144. The bass falls four times, each time a little lower: a plane of blue tips over and slides off to the back wall. Then a hole, and one light left in it."""
    c = r.ceiling
    i, ago = next(((i, m.pos - w[0]) for i, w in reversed(list(enumerate(WAILS))) if m.pos >= w[0] - 1e-3), (0, 0))
    a, b, hi, lo = WAILS[i]
    u = min(1.0, max(0.0, (m.pos - a) / (b - a)))
    strong = bass(m)[0]
    if strong > .01:
        lean = (1 if i % 2 else -1) * (.9 - .5 * u)
        at = -1 + 8.6 * u ** .8 + lean * AX * 1.6
        d = ROW - at
        k = np.where(d < 0, np.exp(d / 2.2), np.clip(1 - d * 1.6, 0, 1))
        c += (k * strong * (.55 + .45 * np.sin(AX * 13 + d * 2.2 + 5 * u)) * .95)[..., None] * VOLT
        c += (bump(d, .30) * strong)[..., None] * (HOT + (ICE - HOT) * .5)
    else:                                                    # the hole
        x = m.pos - b
        c += (np.clip(1.5 - np.abs(AX) / .012, 0, 1) * (ROW == 0) * exp(-x / .25))[..., None] * ICE
    burst(c, m, .85)
    cut_edge(r, m, .75, .4 * (m.bar > 100))
    thrown(r, m, .9)


def bare(q, m, r):
    """85-88 and 157-160. The bass is gone: the stone stands in the dark, and is only there when it is struck."""
    c = r.ceiling
    fade = 1 - .55 * q.u
    stone = turning(m)
    stone.lamps = stone.lamps[-1:]
    cast(r, stone, .9 * fade)
    burst(c, m, .9 * fade)
    if m.bar > 150:
        fire(r, m, .5 * fade)
    glints(c, m, .4 * fade)
    cut_edge(r, m, .8 * fade, .4 * fade * (m.bar > 150))
    thrown(r, m, .8 * fade, prism=m.bar > 150)


def walking_lamp(m):
    """The voice, now inside the clear stone: its lamp goes round it slowly."""
    a = .55 * m.pos
    return direction(.75 * sin(a), .45 + .3 * cos(.6 * a), .55 + .2 * cos(a))


def still(m):
    """The stone in the middle of the song: it hardly turns, and only the lamp of the voice moves."""
    v = voice(m)
    j, ago = since(np.array(CHORDS), m.pos)
    turn = _turn(1, .10 * sin(.21 * m.pos)) @ _turn(0, .16 * m.pos + 1.1)
    return Stone(RAW, turn, [(walking_lamp(m), .74, .22 + .85 * v), (RIM, .93, .20 + .35 * exp(-ago / .8))], (0.0, .5))


def clear(q, m, r):
    """89-96. No drums, no bass: the light of the voice walks through the clear stone."""
    cast(r, still(m), .60 * (1 - .35 * q.u), 1.2)
    v = voice(m)
    x = walking_lamp(m)
    r.triangle += ((.05 + .55 * bump(TRI_U - x[0] * 1.2, .3) * v) * ~MOUTH)[:, None] * ICE
    grazing_heads(r, m, .5 * v)


def closing(q, m, r):
    """97-104. The bass comes back, and with it the black: it grows over the stone from both sides, layer by layer."""
    c = r.ceiling
    cover = float(ease(m.bar, 97, 103.5))
    cast(r, still(m), .55 * (1 - cover), 1.2)
    c *= np.clip((1.15 * (1 - cover) - np.abs(AX)) * 8, 0, 1)[..., None]
    wall(c, m, 1.6 * voice(m) ** 1.3 * cover)
    seams(c, m, .95 * m.level("sub") * cover, max(.25, 1 - .5 * cover), step=m.bar >= 100)
    n, ago = since(EIGHTHS, m.pos)
    r.triangle += (bump(TIP - (n % 8) / 8, .09) * ~MOUTH * exp(-ago / .16) * .75 * m.level("sub") * cover)[:, None] * VOLT
    if m.bar >= 104.1:
        u = (m.bar - 104.1) / .9
        c += (bump(ROW - 8 * u, .8) * .6 * (1 - u))[..., None] * VOLT
    grazing_heads(r, m, .6 * voice(m))


def cutting(m):
    """113-116. How far the cut is: (the lump at this moment, how many blows, seconds since the last one)."""
    n, ago = since(CUT_T, m.pos)
    planes, rough = LONG.copy(), np.ones(len(LONG) + 6, bool)
    out = np.full(len(LONG), 1.75)                           # where a plane waits before it cuts: outside the lump
    out[0] = 3
    for k, group in enumerate(CUTS[:max(0, n + 1)]):
        for p in group:
            out[p] = 1 if k < n else 1 + .55 * (1 - float(S.snap(ago / .05, 3)))
            rough[p] = False
    planes[:, 3] *= out
    lump = np.r_[planes, [[.03, .62, .78, .80], [-.04, -.55, .82, .76], [.02, .9, -.4, .95], [-.02, -.9, -.4, .95], [.17, .05, .16, .92], [-.17, .08, .16, .90]]]      # the skin
    lump[len(LONG):, 3] *= 1 + .05 * max(0, n)               # what is left of it falls away
    lump[:, 3] /= np.linalg.norm(lump[:, :3], axis=1)
    lump[:, :3] /= np.linalg.norm(lump[:, :3], axis=1)[:, None]
    strong = bass(m)[0]
    shake = .010 * strong * sin(TAU * 13 * m.pos)
    turn = _turn(1, .10 * (_lean[(max(0, n)) % 20][0])) @ _turn(0, .30 * float(_lean[(max(0, n) * 3) % 20][1]) + shake)
    group = CUTS[min(max(n, 0), len(CUTS) - 1)]
    s = Stone(lump, turn, lamps(.75), (strong * .95, .5), .15 + .05 * n, rough, behind=.45)
    light = 1.5 * exp(-ago / .16)
    for p in group[:2]:                                      # the new plane shines
        q_ = s.n[p]
        if q_[2] > .15:
            s.lamps.append((2 * q_[2] * q_ - rgb(0, 0, 1), .97, light))
    return s, n, ago


def cut(q, m, r):
    """113-116, DROP 2: the same held note, but now it cuts. Fifteen blows, and each time a plane goes through the black lump, and light gets in. What is cut, on the screen and on the ceiling, stays."""
    c = r.ceiling
    s, n, ago = cutting(m)
    s.lamps = [(l, w, k * .6) for l, w, k in s.lamps[:3]] + s.lamps[3:]
    cast(r, s, 1.0, 1.0)
    strong = bass(m)[0]
    open_ = c.max(2) > .03
    blue, hot, _, _ = held(m)
    c += (blue * 1.2 * np.where(open_, .45, 1 - .3 * n / 14))[..., None] * VOLT + (hot * ~open_)[..., None] * HOT       # what isn't cut yet is still the held note
    k = exp(-ago / .13)
    side = (AX * (1 if n % 2 else -1) + (ROW - 3.5) * .22 * ((n % 3) - 1))
    at = -1.9 + 3.8 * min(1.0, ago / .11)                    # the blade: one straight white line right across the ceiling, another way each time
    c += (np.clip(1.5 - np.abs(side - at) / .035, 0, 1) * (ago < .16))[..., None] * ICE
    if n == 0:
        c += .85 * exp(-ago / .06) * ICE
    t = r.triangle
    t += ((.25 + .35 * k) * strong * (.7 + .3 * np.sin(TIP * 30 + 40 * m.pos)))[:, None] * VOLT
    done = (n + 1) / len(CUTS)
    t += ((np.arange(len(t)) / len(t) < done) * (.16 + .7 * k))[:, None] * ICE
    h = r.heads
    h.dim[[0, 1, 6, 7]] = strong * (.35 + .5 * k)
    wall_spots(r, m, k * .9)
    r.strobe = q.beat < 1.5
    x = (m.bar - 116) * 16
    if x >= 9.9:
        r.strobe = True
        c *= .45 + .55 * hit(CUT_T, m, .06)


def finished(q, m, r):
    """117-156, DROP 2, second stage: the brilliant. It does what the raw stone did, but now it also throws its fire: small rainbows all over the ceiling, and every kick makes all of them run at once."""
    x = (m.bar - 120) * 16
    if 1.5 <= x < 9.6:                                       # the longest hole of the song: only the voice, one spark
        r.ceiling += (np.clip(1.6 - np.abs(AX) / .012, 0, 1) * (ROW == 0) * .8 * voice(m))[..., None] * ICE
        r.triangle += (bump(TIP - 1, .10) * voice(m) + ~MOUTH * hit(SNARE, m, .07) * .8 * (x > 3.9))[:, None] * ICE
        return
    b = m.bar
    much = .85 if b < 121 else .7 if b < 137 else 1.0 if b < 145 else .9 if b < 153 else 1.25
    groove(q, m, r, much)


def afterglow(q, m, r):
    """161-end. The last blow, and the lamp is off. The stone goes on glowing by itself, red, a little stronger with each of the three last chords; then it is black again."""
    c = r.ceiling
    first = m.pos - when(161)
    burst(c, m, 1.1, tau=.4)
    c += (exp(-first / .10) * .5) * ICE
    k = glow_left(m)
    if k > .01:
        slow = S.noise(AX * 2.2 + .1 * m.pos, ROW * .7, .15 * m.pos, 41)
        c += (np.clip(slow * 1.5 - .45, 0, 1) * bump(AX, .75 * k + .25) * np.clip(8.5 * k - ROW * .8, 0, 1) * .55 * k)[..., None] * EMBER
        r.triangle += ((.12 + .45 * bump(TIP, .5)) * k * (.8 + .2 * np.sin(TRI_U * 4 + .8 * m.pos)))[:, None] * EMBER
        wall_spots(r, m, .45 * k * float(first > .8), "red")


LAST = [(when(161), .55, 1.8), (when(163), .8, 2.4), (when(165), .85, 1.9), (when(166), 1.0, 3.4)]


def glow_left(m):
    k = max(v * exp(-(m.pos - t) / tau) * float(ease(m.pos - t, 0, .25)) for t, v, tau in LAST if m.pos >= t) if m.pos >= LAST[0][0] else 0
    return k * float(ease(234.8 - m.pos, 0, 3))


def ready(r, m):
    """All heads already look where their next light will be, long before it comes: they travel in the dark."""
    r.heads.az[BOOTH], r.heads.dip[BOOTH] = AZIMUTH, 4.5
    r.heads.paint([0, 1, 6, 7], "blue")
    if m.bar < 39 or 87.5 < m.bar < 111:
        grazing_heads(r, m, 0)
    else:
        wall_spots(r, m, 0, "red" if m.bar > 161.1 else "white")


def with_screen(scene):
    """Every scene has its other half in pressure_screen.py, under the same clock."""
    def both(q, m, r):
        if len(r.want) > 1 or "screen" not in r.want:
            ready(r, m)
            scene(q, m, r)
        else:
            r.strobe = scene in (weight, cut) and not 1.5 <= q.beat < 14.475
        if "screen" in r.want:
            from . import pressure_screen as screen
            screen.SCENES[scene](q, m, r.screen)
        k = hush(m)
        if k < 1:
            r.ceiling *= k
            r.triangle *= k
            r.heads.dim *= k
            if r.screen is not None:
                r.screen *= k
    return both


SCENES = [(bar, with_screen(scene)) for bar, scene in [
    (0, blast),              # 0:00     a chord shows for a moment where we are
    (2, layers),             # 0:01.4   the hum in the seams, the lamp of the voice on the black
    (17, alone),             # 0:22.1   the voice alone; the load grows
    (33, press),             # 0:44.2   a pulse, and with each less room
    (39, line),              # 0:52.5   one line
    (41, weight),            # 0:55.2   DROP 1: the weight
    (45, groove),            # 1:00.8   the raw stone, turning
    (55, wail),              # 1:14.5   it tips over
    (57, groove),            # 1:17.3   nearer; 65 nearly without lamps
    (71, wail),              # 1:36.6
    (73, groove),            # 1:39.4   two grown together; 81 nearer again
    (85, bare),              # 1:55.9   only the blows
    (89, clear),             # 2:01.4   the voice walks through it
    (97, closing),           # 2:12.5   the black grows back
    (105, press),            # 2:23.5
    (111, line),             # 2:31.8   the line, and then a point
    (113, cut),              # 2:34.5   DROP 2: the drums cut the stone
    (117, finished),         # 2:40.1   the brilliant, and its fire
    (127, wail),             # 2:53.9
    (129, finished),         # 2:56.6   four round ones; 137 nearly without lamps
    (143, wail),             # 3:15.9
    (145, finished),         # 3:18.7   eight stones; 153: a wall of them, everything
    (157, bare),             # 3:35.2
    (161, afterglow),        # 3:40.8   it glows by itself
]]


coal()                       # a third of a second: when the shows are loaded, not when the song begins

from . import pressure_screen  # noqa: E402, F401 - it uses everything above, and its stone is cut now, not when the song begins
