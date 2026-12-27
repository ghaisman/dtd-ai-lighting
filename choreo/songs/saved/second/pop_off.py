"""GRiZ x Levity, "Pop Off": everything in this room is blown up until it pops.

The whole song is one bottle of pink soda and one piece of bubblegum. A sung word is a bubble that
swells before it and bursts exactly on it. The kick is a big round ball that lands on the floor of the
beat, the snare is an ice cold splash of cyan, and yellow is only ever the colour of something popping.
Drop 1 pops the gum. Drop 2 shoots the cork out of the triangle over everybody's head. After the
breakdown the bottle is filled again, beat by beat, from the back wall to the booth, shaken until it can't
hold, and drop 3 is all of it at once, plus the thing nobody has seen until then: confetti.

Three drops, three sizes of joy: one ball, then two and three, then the room.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from choreo.colors import WHITE
from choreo.room import BOOTH, LEDS, MID, STRIPS, TRI, TRI_ON, TRI_RING, TRI_SIDE, TRI_TIP, X, Z
from choreo.songs.show import Room, Scene
from choreo.songs.tune import Tune

SCREEN = True                                             # its picture is in pop_off_screen.py: we are in the bottle
ABOUT = "Bubblegum, soda and confetti: every word is a bubble that bursts on the word, and three times someone shakes the bottle."

# ── the candy box ─────────────────────────────────────────────────────────────────────────
c3 = lambda *rgb: np.array(rgb, np.float32)  # noqa: E731
PINK, CYAN, YELLOW = c3(1.0, 0.01, 0.46), c3(0.0, 0.62, 1.0), c3(1.0, 0.55, 0.0)      # gum, soda, pop
GRAPE, LIME = c3(0.26, 0.0, 1.0), c3(0.35, 1.0, 0.0)                                 # the breakdown's; drop 3's
CANDY = np.stack([PINK, CYAN, YELLOW, GRAPE, LIME, PINK, CYAN, YELLOW])

TAU = 2 * math.pi
NECK = (-0.1, 3.83)                                       # the triangle's tip: the neck of the bottle
ROWS = np.arange(STRIPS)[:, None]
FRONT, BACK = 1.7, 8.3                                    # first and last strip, metres from the booth
FROM_TIP = np.minimum((TRI_RING - 2 / 3) % 1, (2 / 3 - TRI_RING) % 1) * 2      # along the triangle: 0 at the tip .. 1 middle of the booth edge
TRI_XN = np.interp(TRI_RING, [0, 1 / 3, 2 / 3, 1], [1, -1, 0, 1])      # across: 1 the DJ's left .. -1 right
_rng = np.random.default_rng(142)
NOISE = _rng.random((STRIPS, LEDS), np.float32)
TRI_NOISE = _rng.random(TRI, np.float32)
SPECKS = np.where(_rng.random((STRIPS, LEDS)) < 0.055, _rng.random((STRIPS, LEDS)) * 0.7 + 0.3, 0).astype(np.float32)
SPECKS = np.maximum(SPECKS, 0.6 * np.roll(SPECKS, 1, 1))
FLY = _rng.random((16, 70, 6), np.float32)                # sixteen different throws of seventy pieces of paper


# ── time ──────────────────────────────────────────────────────────────────────────────────
@lru_cache(maxsize=None)
def _notes(what):
    """Note times. kick: the ones that carry the groove; snare: the big one on the third beat;
    hits: both; clap: every tick of the percussion; the rest as they are."""
    tune = Tune("pop_off", "second")
    t, v = tune.lanes["snare" if what in ("snare", "clap") else "kick" if what in ("kick", "hits") else what]
    if what in ("kick", "hits"):
        t = t[v >= 0.55]
    elif what == "snare":
        slot = (t - tune.bar1) / tune.beat_s % 4
        t = t[(v >= 0.6) & (np.abs(slot - 2) < 0.12)]
    elif what == "clap":
        t = t[v >= 0.3]
    return np.unique(np.r_[t, _notes("snare")]) if what == "hits" else t


def now(m, what, start=-1e9):
    """(number, seconds ago, seconds to the next) of the latest note since `start`; before it (-1, 99, ..)."""
    t = _notes(what)
    i = int(np.searchsorted(t, m.pos, "right")) - 1
    to = t[i + 1] - m.pos if i + 1 < len(t) else 99.0
    return (i, m.pos - t[i], to) if i >= 0 and t[i] >= start - 0.03 else (-1, 99.0, to)


def around(m, what, before, after, start=-1e9, end=1e9):
    """[(number, age)] of the notes from `after` seconds ago to `before` seconds ahead: age < 0 is still to come."""
    t = _notes(what)
    a, b = np.searchsorted(t, (max(m.pos - after, start - 0.03), min(m.pos + before, end - 0.03)))
    return [(k, m.pos - t[k]) for k in range(a, b)]


def fade(age, tau):
    return math.exp(-age / tau) if age >= 0 else 0.0


def ramp(x, a=0.0, b=1.0):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def blink(m):
    """On and off in sixteenths, nine and a half times a second. Only while the strobe is allowed."""
    return (m.beat * 4) % 1 < 0.5


def dice(k, n=0):
    """A number 0..1 that belongs to note k: the same every night."""
    return (k * 0.6180340 + n * 0.3819660 + 0.137 * n * n) % 1


# ── round things for the ceiling. Everything returns light (8, 200); x and z in metres ─────
def ball(x, z, r, squash=0.0):
    """Gum: bright at its skin, darker inside, with a shine. squash > 0: flattened on landing."""
    d = np.hypot((X - x) / (1 + squash), (Z - z) * (1 + 0.8 * squash)) / max(r, 1e-3)
    return np.clip((1 - d) * r / 0.09, 0, 1) * (0.3 + 0.7 * np.minimum(d, 1) ** 3)


def hoop(x, z, r, w=0.14):
    return np.exp(-((np.hypot(X - x, Z - z) - r) / w) ** 2)


def burst(x, z, age, size, seed=0.0):
    """A bubble at the moment it pops: (flash in the middle, torn skin flying outwards)."""
    dx, dz = X - x, Z - z
    d = np.hypot(dx, dz)
    torn = 0.35 + 0.65 * (np.sin(7 * np.arctan2(dz, dx) + TAU * seed) > -0.2)
    skin = np.exp(-((d - size * (1 + 1.5 * (1 - math.exp(-age / 0.13)))) / (0.12 + 0.15 * size)) ** 2)
    return np.exp(-(d / (0.75 * size)) ** 2) * fade(age, 0.07), skin * torn * fade(age, 0.12)


def fizz(t, much=1.0, speed=0.25):
    """Tiny bubbles climbing along the strips, every strip at its own pace."""
    s = t * speed * 60 * (0.6 + 0.8 * dice(3))
    a, f = int(s), s - int(s)
    drift = SPECKS[:, (np.arange(LEDS) + a) % LEDS] * (1 - f) + SPECKS[:, (np.arange(LEDS) + a + 1) % LEDS] * f
    drift[1::2] = drift[1::2, ::-1]
    return drift * (NOISE[:, :1] * 0.5 + 0.5) * much


def foam(m, much=0.5):
    """White water: other flakes in every sixteenth. For strobing moments."""
    n = int(m.beat * 4)
    cell = np.repeat(np.random.default_rng(n).random((STRIPS, LEDS // 5), np.float32), 5, 1)
    return (cell < much) * (0.4 + 0.6 * (cell / much))


def confetti(m, throws, life=1.5, thin=0.0, pieces=24, color=None):
    """Paper. throws: [(age, x, z, spread to the side, to the back, seed)]. It is shot out, hangs in the air and
    flutters down: each piece blinks as it turns. Few pieces in five colours over a room that has one: mixed evenly
    they would only add up to grey. color: all of it in this one."""
    out = np.zeros((STRIPS, LEDS + 8, 3), np.float32)
    for age, x, z, side, back, seed in throws:
        f = FLY[seed % 16, :pieces]
        go = 1 - math.exp(-age / 0.22)
        px = x + side * (0.15 + f[:, 0]) * go + (f[:, 1] - 0.5) * (0.6 + 1.6 * go) + 0.08 * np.sin(5 * age + TAU * f[:, 2])
        pz = z + back * (0.1 + f[:, 3]) * go + (f[:, 4] - 0.5) * 1.2
        light = np.abs(np.sin(TAU * (f[:, 5] + age * (0.8 + 1.4 * f[:, 2])))) ** 2 * math.exp(-age / life * 1.6) * (age < 2.5 * life) * (f[:, 5] * 0.9 + 0.1 > thin)
        row = np.rint((pz - FRONT) / (BACK - FRONT) * (STRIPS - 1)).astype(int)
        led = np.rint((1.665 - px) / 3.33 * (LEDS - 1)).astype(int) + 2
        ok = (row >= 0) & (row < STRIPS) & (led >= 2) & (led < LEDS + 2)
        hue = CANDY[(f[:, 1] * 97).astype(int) % 5] if color is None else np.broadcast_to(color, (pieces, 3))
        hue = hue * (1.7 * light)[:, None]
        for o in range(-2, 3):
            np.add.at(out, (row[ok], led[ok] + o), hue[ok])
    return out[:, 2:LEDS + 2]


def lay(r, paper):
    """Paper lies ON the light: it covers what is behind it."""
    r.ceiling *= 1 - np.minimum(1, 2 * paper.max(-1, keepdims=True))
    r.ceiling += paper


def put(r, light, color):
    r.ceiling += light[..., None] * color


def ink(r, light, color):
    r.triangle += light[..., None] * color


# ── the voice: bubbles that burst on the word ─────────────────────────────────────────────
def anywhere(k):
    """Where word k comes up: all over the ceiling, never twice in a row at the same place."""
    return (dice(k) - 0.5) * 2.5, FRONT + 0.9428 * (1 + (k * 3) % 6)


def words(r, m, start, end=1e9, place=anywhere, size=0.45, swell=0.4, skin=CYAN, core=YELLOW, much=1.0):
    """Each word from start to end (seconds) is a bubble: it swells for `swell` seconds, floating up to its
    place, and pops ON the word. Whatever shone there makes room, or yellow on cyan would be grey."""
    for k, age in around(m, "vocal", swell, 0.7, start, end):
        x, z = place(k)
        if age < 0:
            u = 1 + age / swell
            put(r, ball(x + 0.25 * (1 - u) * math.cos(9 * dice(k)), z, size * u ** 0.6), skin * (0.45 * u * much))
        else:
            r.ceiling *= 1 - (0.85 * fade(age, 0.2) * np.exp(-(((X - x) ** 2 + (Z - z) ** 2) / (1.9 * size) ** 2)))[..., None]
            flash, torn = burst(x, z, age, size, dice(k, 1))
            put(r, flash, (0.5 * core + 0.5 * WHITE) * (1.1 * much))
            put(r, torn, core * much)


# ── the ball: it knows where the next hit is and lands there on time ───────────────────────
def hop(m, what, spots, start=-1e9, flight=0.75, step=1, first=0):
    """(x, z, height 0..1, seconds since it landed, number of the landing). It stays where it fell until it is
    time to jump. With step=3 it lands on every third hit only (three balls: a juggler)."""
    t = _notes(what)
    base = int(np.searchsorted(t, start - 0.03)) + first
    i = (int(np.searchsorted(t, m.pos, "right")) - 1 - base) // step
    a, b = (t[min(max(base + j * step, 0), len(t) - 1)] for j in (i, i + 1))
    (x0, z0), (x1, z1) = spots(i), spots(i + 1)
    air = min(flight, b - a, 1.6)
    u = min(1.0, max(0.0, 1 - (b - m.pos) / max(air, 1e-3)))
    return x0 + (x1 - x0) * u, z0 + (z1 - z0) * u, 4 * u * (1 - u), m.pos - a, i


def bounce(r, at, size, color, stain=0.55, air=0.3):
    """Draws a ball that hop() has placed: flat and bright as it lands, big and dim in the air; stain is the ring
    it leaves where it fell."""
    x, z, high, age, _ = at
    squash = 0.55 * fade(age, 0.09) * math.cos(min(age, 0.3) * 18)
    put(r, ball(x, z, size * (1 + 0.28 * high), squash), color * (air + (1 - air) * fade(age, 0.18)))
    if stain and age < 0.8:
        put(r, hoop(x, z, size + 5.5 * age, 0.16 + 0.5 * age), color * (stain * fade(age, 0.1 + 0.15 * stain)))


# ── the triangle: a mouth, a neck, a bubble ───────────────────────────────────────────────
def gum(size, light=1.0):
    """A bubble blown from the tip: 0 nothing, 1 the whole triangle. Its two ends are brightest."""
    return np.clip((size - FROM_TIP) / 0.02, 0, 1) * (0.28 + 0.72 * np.exp(-((FROM_TIP - size) / 0.05) ** 2)) * light if size > 0 else np.zeros(TRI, np.float32)


def bead(at, w=0.028):
    """One round light on the ring; at 0..1 all the way round from the DJ's left corner."""
    return np.exp(-(((TRI_RING - at + 0.5) % 1 - 0.5) / w) ** 2)


def jet(r, m, start):
    """Drop faces, one per picture. The kick runs from the booth's edge into the tip: that is what comes out as spray.
    The bass is the gum at the tip."""
    _, age, _ = now(m, "kick", start)
    ink(r, (FROM_TIP > 1 - age / 0.12) * (0.25 + 0.75 * np.exp(-((FROM_TIP - 1 + age / 0.12) / 0.15) ** 2)), PINK * fade(age, 0.25))
    ink(r, gum(0.1 + 0.22 * m.hit("wub", 0.13), 0.9), PINK)


def cloth(r, m, start):
    """The trampoline: both sides bulge from their middle in the colour of the hit. The bass climbs in from the corners."""
    _, age, _ = now(m, "hits", start)
    color = CYAN if now(m, "snare", start)[1] < now(m, "kick", start)[1] else PINK
    ink(r, (TRI_SIDE > 0) * np.exp(-((TRI_ON - 0.5) / (0.1 + 0.9 * min(age, 1))) ** 2), color * fade(age, 0.3) + WHITE * 0.5 * fade(age, 0.06))
    top = 0.06 + 0.3 * m.hit("wub", 0.13)
    ink(r, (TRI_SIDE > 0) * np.exp(-((TRI_TIP - top) / 0.06) ** 2), YELLOW * 0.7)


def cane(r, m, start):
    """Candy cane: pink and white stripes that turn one step with every bass note."""
    i, age, _ = now(m, "wub")
    stripe = ((TRI_RING * 15 + 0.5 * (i + float(ramp(age, 0, 0.1)))) % 1) < 0.5
    glow = 0.42 + 0.13 * fade(age, 0.12)
    ink(r, stripe * glow, PINK)
    ink(r, ~stripe * glow * 0.3, WHITE)


def buttons(r, m, start):
    """Polka dots on the ring: fifteen, taking turns with the ones above the crowd."""
    slot, off = np.floor(TRI_RING * 16), np.abs(TRI_RING * 16 % 1 - 0.5)
    for n, (what, color) in enumerate((("kick", PINK), ("snare", CYAN))):
        age = now(m, what, start)[1]
        ink(r, (slot % 2 == n) * np.clip((0.16 + 0.26 * fade(age, 0.25) - off) / 0.05, 0, 1), color * (0.2 + 0.8 * fade(age, 0.2)))


def ripples(r, m, start):
    """Rings: pink runs out from the tip with the kick, cyan comes back from the booth's edge with the snare."""
    for k, age in around(m, "kick", 0, 0.7, start):
        ink(r, np.exp(-((FROM_TIP - 2.4 * age) / 0.09) ** 2) * fade(age, 0.35), PINK * 1.3)
    for k, age in around(m, "snare", 0, 0.7, start):
        ink(r, np.exp(-((1 - FROM_TIP - 2.4 * age) / 0.09) ** 2) * fade(age, 0.35), CYAN * 1.3)
    ink(r, gum(0.06 + 0.15 * m.hit("wub", 0.13), 0.9), PINK)


def three_beads(r, m, start):
    """The juggler's balls once more, each jumps to the next third of the ring with every hit."""
    n, age, _ = now(m, "hits", start)
    for b, color in enumerate((PINK, CYAN, YELLOW)):
        ink(r, bead((n + b * 1.0 + float(ramp(age, 0, 0.16))) / 3 % 1 + 0.02, 0.05), color * (0.75 + 0.25 * fade(age, 0.2)))
    ink(r, np.full(TRI, 0.07 * m.hit("wub", 0.13), np.float32), PINK)


def glitter(r, m, start, much=0.5):
    """Paper has landed on the triangle and glints; under it the ring has the colour of the room, and the bass keeps
    blowing its bubble."""
    front, _, age, _ = flavour(m)
    piece = (TRI_RING * 128).astype(int)
    tw = np.abs(np.sin(TAU * (dice(piece) + m.pos * (0.25 + 0.35 * dice(piece, 2))))) ** 10
    r.triangle += CANDY[(dice(piece, 1) * 7.99).astype(int)] * (tw * much)[:, None]
    ink(r, np.full(TRI, 0.15 + 0.45 * fade(age, 0.3), np.float32), front)
    ink(r, gum(0.12 + 0.3 * m.hit("wub", 0.13), 0.9), front)


def taps(r, m, color=YELLOW, light=1.0):
    """The lead: left side, right side, booth edge, a different one for every note."""
    for k, age in around(m, "lead", 0, 0.35):
        ink(r, (TRI_SIDE == (1, 2, 0)[k % 3]) * np.exp(-((TRI_ON - 0.5) / 0.1) ** 2), color * (light * fade(age, 0.12)))


# ── heads. There is no haze: a spot on a wall, or a lens like a light bulb over the booth ─────
def lenses(r, light, color, spread=14.0, dip=4.0):
    """The eight over the booth look at the people: a row of eight round lights."""
    h = r.heads
    h.az[BOOTH], h.dip[BOOTH], h.dim[BOOTH] = np.linspace(-spread, spread, 8), dip, light
    h.paint(BOOTH, color)


def sides(r, light, color, y=2.25, z=(3.9, 4.7, 5.6, 6.6)):
    """The same eight, four on each side wall."""
    h = r.heads
    h.aim(slice(0, 4), [(2.95, y, a) for a in z])
    h.aim(slice(4, 8), [(-3.4, y, a) for a in z[::-1]])
    h.dim[BOOTH] = light
    h.paint(BOOTH, color)


def wall(r, light, color, gobo="open", x=(1.9, 0.62, -0.72, -2.2), y=2.47, spin=None):
    """The four in the middle on the wall behind the booth, where everybody looks."""
    h = r.heads
    h.aim(MID, [(a, y, -0.3) for a in x])
    h.dim[MID] = light
    h.paint(MID, color)
    for i in range(8, 12):
        h.gobo[i] = gobo
        if spin is not None:
            h.prism[i], h.spin[i] = True, spin


def one(n, i, light=1.0):
    """n lamps, only number i lit."""
    x = np.zeros(n)
    if 0 <= i < n:
        x[i] = light
    return x


# ══ the song ══════════════════════════════════════════════════════════════════════════════
# Times of the impacts, as measured in the recording. Drop 2 comes half a bar before the phrase, on the third beat.
BAR = 4 * 60 / 142
DROP_1, DROP_2, DROP_2B, REPRISE, DROP_3, CUT, LAST_HIT = 13.5587, 43.1556, 84.5441, 155.5304, 162.2910, 188.4900, 189.3328
at = lambda bar: 0.0374 + (bar - 1) * BAR                 # seconds of a bar  # noqa: E731


def bar_of(seconds):
    return 1 + (seconds - 0.0374) / BAR


# ── 1-8: the first bubbles ────────────────────────────────────────────────────────────────
def hanging(r, m, pull=0.0):
    """The bubbles of the intro. pull 0..1: breathed in by whoever is about to blow the big one."""
    for k, age in around(m, "lead", 0, 5.2, 0, at(8)):
        size = (0.32 + 0.035 * k) * (1 - math.exp(-age / 0.12)) * (1 + 0.04 * math.sin(2.2 * age)) * (1 - 0.7 * pull)
        x = (dice(k) - 0.5) * 2.3 + 0.12 * math.sin(1.1 * age + k)
        z = 2.3 + 0.55 * (k * 3 % 5) + 0.38 * age
        light = 0.85 * fade(age, 0.22) + 0.34 * float(ramp(5.2 - age, 0, 3)) * (1 - pull)
        put(r, ball(x + (NECK[0] - x) * pull, z + (FRONT - z) * pull, size), (CYAN if k >= 6 and k % 2 else PINK) * light)


def first_bubbles(q, m, r):
    """A black room. Every stab of the synth lets one bubble go; it hangs over the crowd, drifts to the back
    and thins out. From bar 4 every other one is cyan. Nothing pops yet."""
    if "ceiling" in r.want:
        hanging(r, m)
    if "triangle" in r.want:                              # somebody is chewing: the gum shows at the lips on every stab, a bit more each bar
        k, age, _ = now(m, "lead")
        ink(r, gum(0.05 + 0.02 * k, 0.12 + 0.88 * fade(age, 0.35)), PINK)
    if "movers" in r.want:                                # bubbles rise on the wall behind the booth
        x = 0.35 * math.sin(m.beat * TAU / 32)
        wall(r, 0.5 * ramp(m.bar, 4, 5.5) * np.array([1, 0, 0, 1]), "cyan", "dots", (1.7 + x, 0.6, -0.7, -2.0 + x))


def the_big_bubble(q, m, r):
    """Bar 8, the riser: all bubbles are breathed in, and the gum is blown up on the triangle, wider and wider, trembling. The first three words
    pop small and yellow. A blink of nothing, then the drop."""
    left = DROP_1 - m.pos
    if "ceiling" in r.want:
        if q.beat < 1.6:
            hanging(r, m, float(ramp(q.beat, 0, 1.6)))
        words(r, m, at(8), DROP_1 - 0.2, lambda k: ((-0.9, 0.9, 0.0)[k % 3], 3.59), 0.4, 0.3, PINK)
    if "triangle" in r.want and left > 0.07:
        u = q.u ** 1.5
        ink(r, gum(1.02 * u + 0.012 * u * math.sin(m.pos * 60)), PINK * (0.5 + 0.5 * u) + WHITE * (0.35 * u ** 4))


# ── 9-24: drop 1, small joy. One ball, one splash, and a pop for every word ────────────────
def hook_floor(k):
    """The ball's four landing places, in the zigzag that makes the two bar groove readable."""
    return ((-0.55, 3.6), (0.75, 4.9), (-0.75, 6.0), (0.55, 4.3))[k % 4]


def splash(r, m, start, much=1.0, color=CYAN):
    """The snare in the hook: cold light along both side walls, the middle stays dark."""
    _, age, _ = now(m, "snare", start)
    put(r, np.exp(-((np.abs(X) - 1.66) / (0.12 + 1.2 * min(age, 0.5))) ** 2), color * (0.9 * much * fade(age, 0.13)))


def gum_pops(q, m, r):
    """9-16. The gum bursts on the one: white, then its torn skin flies over everybody. Then a single pink ball
    lands on every kick, and the rapper blows bubbles around it. In the second half the ball leaves rings."""
    grown = m.bar >= 13
    if "ceiling" in r.want:
        flash, torn = burst(NECK[0], NECK[1], q.beat * m.tune.beat_s, 1.6)
        put(r, flash + 0.9 * fade(q.beat, 0.2), WHITE)
        put(r, torn, YELLOW * 1.4)
        if m.bar < 16.65:
            bounce(r, hop(m, "kick", hook_floor, DROP_1), 1.25 + 0.2 * grown, PINK, 0.8 * grown)
        splash(r, m, DROP_1)
        words(r, m, DROP_1, at(17) - 0.05, size=0.42 + 0.06 * grown)
    if "triangle" in r.want:                              # it chews on the bass; the splash runs along the booth's edge
        ink(r, gum(0.16 + 0.5 * m.hit("wub", 0.13), 0.9), PINK)
        ink(r, (TRI_SIDE == 0) * 1.0, CYAN * (0.9 * fade(now(m, "snare", DROP_1)[1], 0.12)))
        ink(r, np.ones(TRI), WHITE * fade(q.beat, 0.25))
    if "movers" in r.want:
        k, age, _ = now(m, "snare", DROP_1)
        wall(r, fade(age, 0.16) * np.array([1, 1, 1, 1] if grown else [1, 0, 0, 1]), "cyan")
        k, age, _ = now(m, "kick", DROP_1)
        sides(r, one(8, (0, 7, 1, 6)[k % 4], fade(age, 0.2)) + one(8, (3, 4, 2, 5)[k % 4], fade(age, 0.2)) if grown else np.zeros(8), "magenta")


def balloon(q, m, r):
    """17-20: the drums are gone, bass and synth walk in eighths. Eight eighths, eight strips: step by step they
    draw one giant bubble over the crowd. Bar 17 blows it up pink, 18 turns it cyan from the back, 19 closes it from
    both ends, 20 lets the air out in four steps, and the snare roll picks it up."""
    n, step, since = int(q.beat // 4), int(q.beat % 4 * 2), (q.beat * 2 % 1) * m.tune.beat_s / 2
    wide = 1.62 * np.sqrt(np.clip(1 - ((ROWS - 3.5) / 4.1) ** 2, 0, 1))      # the bubble's half width in every strip
    edge = np.clip((wide - np.abs(X)) / 0.04, 0, 1)
    skin = 0.12 + 0.88 * np.exp(-((np.abs(X) - wide) / 0.13) ** 2)
    if "ceiling" in r.want:
        order = [ROWS, 7 - ROWS, np.minimum(ROWS, 7 - ROWS) * 2, np.zeros_like(ROWS)][min(n, 3)]
        done, fresh = order <= step, (order == step) | (n == 2) * (order == step - 1)
        old, new = ((GRAPE, PINK), (PINK, CYAN), (CYAN, PINK), (PINK, PINK))[min(n, 3)]
        if n < 3:
            put(r, edge * skin * done * 0.42, new)
            put(r, edge * skin * ~done * 0.42 * (n > 0), old)
            put(r, edge * fresh * fade(since, 0.16), new * (0.9 if n < 2 else 0.45))
        elif step < 4:                                    # pfff: smaller with each step
            w = wide * (0.8 - 0.2 * step)
            put(r, np.clip((w - np.abs(X)) / 0.04, 0, 1) * (0.42 + 0.2 * fade(since, 0.1)), PINK)
        words(r, m, at(20), at(21), size=0.55)
        put(r, hoop(0, 5, 3.5 - 2.6 * ramp(m.bar, 20.72, 20.99), 0.3) * (m.bar > 20.72), CYAN * (0.35 + 0.5 * fade(m.beat * 4 % 1, 0.4)))
    if "triangle" in r.want:                              # the same walk along both sides, tip to booth, and back
        p = (step + 0.5) / 8
        p = p if n % 2 == 0 else 1 - p
        if n < 3 or step < 4:
            ink(r, np.exp(-((FROM_TIP - p) / 0.07) ** 2), (CYAN if n % 2 else PINK) * (0.25 + 0.75 * fade(since, 0.12)))
        i, age, _ = now(m, "snare" if m.bar < 20.7 else "clap", at(20.7))
        ink(r, gum(ramp(m.bar, 20.72, 21) * 0.9, 1.0), CYAN * (0.4 + 0.6 * fade(age, 0.06)))
    if "movers" in r.want:                                # one lamp a step on the wall behind the booth
        wall(r, one(4, step // 2 if n % 2 == 0 else 3 - step // 2, 0.9 * (step < 4 or n < 3)), "cyan")
        r.heads.paint(BOOTH, "yellow")


def two_balls(q, m, r):
    """21-23: the drums are back with claps in eighths. Now there are two balls, pink and cyan, one lands while
    the other flies; the claps run round the triangle and the words take over the lamps over the booth."""
    if "ceiling" in r.want:
        for b, color in enumerate((PINK, CYAN)):
            s = 1 - 2 * b                                 # each has its own side and its own beats: 1 and 3
            t = q.beat - 2 * b
            u, k = (t % 4) / 4, t // 4
            z = (4.0, 5.9, 3.2)[int(k) % 3] + ((4.0, 5.9, 3.2)[int(k + 1) % 3] - (4.0, 5.9, 3.2)[int(k) % 3]) * ramp(u)
            high = abs(math.sin(math.pi * u)) ** 0.8
            bounce(r, (s * (0.85 - 0.35 * high), z, high, u * 4 * m.tune.beat_s, k), 1.2, color, 0.8, 0.2)
        words(r, m, at(21), at(24) - 0.05, lambda k: ((dice(k) - 0.5) * 2.6, FRONT + 0.9428 * (1 + k * 2 % 5)), 0.55, skin=PINK)
    if "triangle" in r.want:
        k, age, _ = now(m, "clap", at(21) - 0.05)
        for s in range(3):
            ink(r, bead(k * 0.125 + s / 3, 0.032), CYAN * (0.55 + 0.45 * fade(age, 0.1)))
        ink(r, gum(0.12 + 0.3 * m.hit("wub", 0.13), 0.8), PINK)
    if "movers" in r.want:
        k, age, _ = now(m, "vocal", at(21))
        lenses(r, one(8, k * 3 % 8, 0.75 * fade(age, 0.16)), "yellow")
        b = int(q.beat) % 4
        wall(r, one(4, (0, 2, 1, 3)[b], 0.9 * fade(m.beat % 1, 0.5)), "cyan")


def three_words(q, m, r):
    """24: the band stops. Three words on three beats, three bubbles left, right, in the middle, each bigger, each
    alone in the dark. Then one bass burp."""
    if "ceiling" in r.want:
        first = int(np.searchsorted(_notes("vocal"), at(24) - 0.05))
        words(r, m, at(24), at(25), lambda k: ((-0.9, 6.4), (0.9, 5.0), (0.0, 3.6))[(k - first) % 3], 0.7, 0.4, PINK)
        _, age, _ = now(m, "wub", at(24.5))
        put(r, ball(0, FRONT, 1.5), GRAPE * (0.8 * fade(age, 0.15)))
    if "triangle" in r.want:
        k, age, _ = now(m, "vocal", at(24))
        ink(r, np.ones(TRI), YELLOW * (0.7 * fade(age, 0.12)))
        ink(r, gum(0.5 * ramp(m.bar, 24.6, 25), 0.6), CYAN)


# ── 25-26.5: somebody shakes the bottle ───────────────────────────────────────────────────
def shake(q, m, r):
    """No bass, white noise rising. The room is dark but for the fizz, and it all rushes to the booth. On the
    triangle the pressure climbs to the tip, thrown from side to side by the synth. The last quarter second:
    only the cork, one white dot."""
    left, u = DROP_2 - m.pos, q.u
    if left < 0.22:
        if "triangle" in r.want:
            ink(r, gum(0.03), WHITE)
    else:
        if "ceiling" in r.want:
            near = np.clip(1.25 - (Z - FRONT) / (7.2 - 5.6 * u), 0, 1)
            put(r, fizz(m.pos, 1.0, 0.4 + 1.6 * u) * near ** 1.5 * (0.35 + 0.65 * u), 0.6 * CYAN + 0.4 * WHITE)
            put(r, near ** 3 * (0.03 + 0.22 * u * u), CYAN)
            put(r, ball(0, 5, 3.4) * fade(q.beat, 0.5), CYAN)               # the last bass note rolls away
        if "triangle" in r.want:
            k, age, _ = now(m, "lead", at(25) - 0.05)
            level = 1 - 0.96 * u                          # from the booth's edge to the tip
            side = np.where(TRI_XN * (1 if k % 2 else -1) > 0, 1.0, 0.22)
            ink(r, (FROM_TIP > level) * side * (0.4 + 0.6 * fade(age, 0.12)), CYAN * (1 - u) + (0.5 * CYAN + 0.5 * WHITE) * u)
    if "movers" in r.want:
        lenses(r, 0.0, "white")
        wall(r, 0.0, "yellow")


# ── 26.5-42: drop 2, big joy ──────────────────────────────────────────────────────────────
def cork(r, age):
    """It flies from the tip of the triangle over everybody to the back wall."""
    z = NECK[1] + 16 * age
    tail = np.where(Z < z, np.exp(-(z - Z) / 1.6), np.exp(-((Z - z) / 0.35) ** 2)) * (Z > FRONT + 1.2)
    put(r, tail * np.exp(-((X - NECK[0]) / (0.13 + 0.05 * (z - Z).clip(0, 6))) ** 2) * (age < 0.8), WHITE * 1.4)


def spray(r, age, color, wide=0.36, k=0):
    """Soda out of the neck: a cone from the booth down the room, full of streaks."""
    if age > 1.3:
        return
    front = FRONT + 7.6 * (1 - math.exp(-age / 0.09))
    half = 0.2 + wide * (Z - FRONT)
    a = (X - NECK[0]) / half
    streak = 0.45 + 0.55 * np.sin(a * 9 + 5 * dice(k) + 2 * np.sin(a * 4 + k)) ** 2
    light = (Z < front) * np.clip((1 - np.abs(a)) * 5, 0, 1) * streak
    put(r, light * (0.85 * fade(age, 0.22) + 0.2 * fade(age, 0.6)), color)
    put(r, np.exp(-((Z - front) / 0.5) ** 2) * np.clip((1.05 - np.abs(a)) * 5, 0, 1), WHITE * (0.8 * fade(age, 0.08)))


def splashback(r, age, color):
    """It hits the back wall and comes home as a wave: the big snare."""
    if age > 1.2:
        return
    d = np.hypot(X * 0.8, 10.0 - Z)
    front = 1.0 + 8.0 * (1 - math.exp(-age / 0.13))
    put(r, (d < front) * np.exp(-(front - d) / 1.4) * fade(age, 0.3), color)
    put(r, np.exp(-((d - front) / 0.4) ** 2), WHITE * (0.6 * fade(age, 0.1)))


def warm(m, start):
    """How much pink the snare leaves: cyan on top of pink would be grey, so for a moment the snare has the room alone."""
    return 1 - 0.8 * fade(now(m, "snare", start)[1], 0.3)


def cork_flies(q, m, r):
    """The drop, on the third beat, half a bar before anybody counts it: the cork shoots over the crowd, foam boils
    after it, all lamps blink. Then two beats of white water."""
    r.strobe = True
    age = q.beat * m.tune.beat_s
    if "ceiling" in r.want:
        behind = NECK[1] + 16 * age - Z                   # the soda follows the cork down the room and fills it
        put(r, np.clip(behind * 2, 0, 1) * (0.75 - 0.35 * blink(m) * (age > 0.4)), PINK)
        put(r, foam(m, 0.4) * np.clip(behind * 2, 0, 1) * (age > 0.3), WHITE * (0.8 * blink(m)))
        cork(r, age)
    if "triangle" in r.want:
        ink(r, np.ones(TRI), WHITE * (1.0 if age < 0.1 else 0.9 * blink(m)) + PINK * 0.3)
    if "movers" in r.want:
        lenses(r, 1.0 if age < 0.08 or blink(m) else 0.0, "white")
        wall(r, 1.0, "yellow", "open", spin=0.6)


def drop_face(r, m, start, body):
    """The triangle in the drops: a picture for kick and bass, yellow taps for the synth, and the snare freezes it."""
    body(r, m, start)
    taps(r, m)
    ink(r, np.ones(TRI), (0.6 * CYAN + 0.4 * WHITE) * fade(now(m, "snare", start)[1], 0.07))


def drop_lamps(r, m, start):
    """Lamps in the drops: all eight blink cyan with the snare; the kick is two spots behind the booth."""
    k, age, _ = now(m, "snare", start)
    lenses(r, 0.9 * fade(age, 0.12), "cyan")
    k, age, _ = now(m, "kick", start)
    wall(r, fade(age, 0.2) * np.array([1, 0, 0, 1] if k % 2 else [0, 1, 1, 0]), "yellow")


def shaken(q, m, r):
    """27-30: every kick sprays pink soda from the booth, every snare splashes back cyan from the far wall."""
    if "ceiling" in r.want:
        k, age, _ = now(m, "kick", at(27))
        spray(r, age, PINK * warm(m, at(27)), 0.3 if k % 3 else 0.42, k)
        splashback(r, now(m, "snare", at(27))[1], CYAN)
        words(r, m, at(30), at(31), lambda k: ((-0.85, 0.85)[k % 2], 4.53), 0.7)
    if "triangle" in r.want:
        drop_face(r, m, at(27), jet)
    if "movers" in r.want:
        drop_lamps(r, m, at(27))


def trampoline(q, m, r):
    """31-34: the ball is back, twice as big, and it lands on kick AND snare: pink at the front, cyan at the back.
    When the band chokes at the end of 34 only the three words are left."""
    stop = m.bar >= 34.62
    if "ceiling" in r.want:
        if not stop:
            here = lambda k: ((-0.5, 3.4), (0.4, 6.2), (0.6, 4.2), (-0.4, 3.0), (0.5, 6.6))[k % 5]  # noqa: E731
            h = hop(m, "hits", here, at(31), 0.85)
            cold = now(m, "snare", at(31))[1] < now(m, "kick", at(31))[1]
            bounce(r, h, 1.6, CYAN if cold else PINK, 1.0)
        words(r, m, at(32), at(35) - 0.03, lambda k: ((dice(k) - 0.5) * 2.4, FRONT + 0.9428 * (2 + k * 2 % 5)), 0.6, skin=PINK, core=YELLOW if stop else PINK)
    if "triangle" in r.want:
        if not stop:
            drop_face(r, m, at(31), cloth)
        else:
            taps(r, m)
    if "movers" in r.want:
        k, age, _ = now(m, "vocal", at(32))
        k2, hit, _ = now(m, "snare", at(31))
        if hit < 0.4 or stop:
            lenses(r, 0.9 * fade(hit, 0.12) + one(8, k * 3 % 8, 0.8 * fade(age, 0.15)) * stop, "yellow" if stop else "cyan")
        else:
            lenses(r, 0, "yellow" if m.bar > 34.5 else "cyan")
        wall(r, 0 if stop else fade(now(m, "kick", at(31))[1], 0.2), "yellow", "star")


def straws(q, m, r):
    """35-38: eight straws. The kick sucks pink through the odd ones, the snare blows cyan through the even ones the
    other way: candy stripes that shoot across, stop dead and empty again."""
    stop = m.bar >= 38.62
    if "ceiling" in r.want and not stop:
        for what, odd, color, way in (("kick", 0, PINK, 1), ("snare", 1, CYAN, -1)):
            k, age, _ = now(m, what, at(35))
            way = way if k % 4 < 2 else -way
            along = X * way / 1.665                       # -1 where it enters .. 1
            front = -1 + 2.2 * (1 - math.exp(-age / 0.07))
            run = 0.9 * (1 - math.exp(-age / 0.25))
            stripe = (np.abs(((X * way - run) * 2.4 + 0.35 * ROWS) % 1 - 0.5) < 0.27)
            in_it = (ROWS % 2 == odd) * (along < front)
            light = in_it * (fade(age, 0.22) + 0.1 * fade(age, 0.8))
            light = light * (warm(m, at(35)) if what == "kick" else 1.0)
            put(r, light * stripe, color * 1.2)
            put(r, light * ~stripe * 0.35, YELLOW if what == "kick" else CYAN)
            put(r, (ROWS % 2 == odd) * np.exp(-((along - front) / 0.08) ** 2) * (age < 0.25), WHITE * 0.7)
    if "ceiling" in r.want:
        words(r, m, at(36), at(39) - 0.03, lambda k: ((-0.8, 0.8, 0)[k % 3], 4.53), 0.65, skin=PINK)
    if "triangle" in r.want:
        if stop:
            taps(r, m)
        else:
            drop_face(r, m, at(35), cane)
    if "movers" in r.want:
        k, age, _ = now(m, "snare", at(35))
        kk, kick, _ = now(m, "kick", at(35))
        if not stop:
            sides(r, (np.arange(8) < 4 if kk % 4 < 2 else np.arange(8) >= 4) * fade(kick, 0.2) * (kick < age), "magenta")
        wall(r, 0 if stop else fade(age, 0.15), "cyan")


def dots(r, m, start, colors, step=0, big=0.25, rest=0.14):
    """Pop art: a ceiling of polka dots, two sets that take turns. The kick blows up one, the snare the other."""
    pitch = 0.832
    shift = X - pitch / 2 * (ROWS % 2)
    col = np.rint(shift / pitch)
    which = (col + ROWS // 2 + step) % 2
    for n, what in enumerate(("kick", "snare")):
        age = now(m, what, start)[1]
        size = 0.09 + big * fade(age, 0.25) * (1 + 0.5 * math.sin(min(age, 0.4) * 26) * fade(age, 0.09))
        put(r, (which == n) * np.clip((size - np.abs(shift - col * pitch)) / 0.025, 0, 1) * (rest + (1 - rest) * fade(age, 0.2)), colors[n])


def polka(q, m, r):
    """39-42: polka dots over the whole room. They change places every bar; in the last bar they thin out."""
    if "ceiling" in r.want:
        dots(r, m, at(39), (PINK, CYAN), int(q.bar))
        words(r, m, at(40), at(43) - 0.05, lambda k: ((-0.8, 0.8)[k % 2], 3.6 + 0.9428 * (k % 3)), 0.6, skin=WHITE * 0.5)
    if "triangle" in r.want:
        drop_face(r, m, at(39), buttons)
    if "movers" in r.want:
        k, age, _ = now(m, "hits", at(39))
        lenses(r, (np.arange(8) % 2 == k % 2) * 0.9 * fade(age, 0.13), "cyan" if q.bar < 2 else "yellow", 10)
        wall(r, 0.9 * fade(now(m, "kick", at(39))[1], 0.25), "yellow", "dots", spin=0.3)


# ── 43-50: the glass ──────────────────────────────────────────────────────────────────────
def slosh(r, m, swing, light=0.3):
    """A glass of cyan soda seen from above: it leans to the other side with every beat, its edge is bright."""
    lean = math.cos(math.pi * m.beat)
    lean = math.copysign(abs(lean) ** 0.6, lean)
    line = swing * lean * (1 - 0.08 * (ROWS - 2)) + 0.05 * np.sin(4 * m.beat + ROWS * 1.4)
    d = X - line
    body = np.clip(d / 0.05, 0, 1)
    put(r, body * light * (0.55 + 0.45 * np.exp(-d.clip(0) / 0.8)), CYAN)
    put(r, body * fizz(m.pos, 0.7), CYAN * 0.5 + WHITE * 0.3)
    put(r, np.exp(-(d / 0.05) ** 2), 0.5 * WHITE + 0.5 * CYAN)


def ice(q, m, r):
    """43-46: the bass runs dry and the voice is back. The room is a cold glass leaning left and right with the beat,
    the words are pink bubbles in it, and ice clinks: one spot a beat behind the booth."""
    b, since = int(q.beat), m.beat % 1
    if "ceiling" in r.want:
        slosh(r, m, 0.75, 0.3 * ramp(q.beat, -0.5, 0.6))
        words(r, m, at(43), at(47) - 0.03, size=0.55, skin=PINK, core=PINK)
    if "triangle" in r.want:
        k, age, _ = now(m, "vocal", at(43))
        ink(r, np.exp(-((TRI_XN - 0.8 * math.cos(math.pi * m.beat)) / 0.35) ** 2), CYAN * 0.55)
        ink(r, gum(0.35, fade(age, 0.2)), PINK)
    if "movers" in r.want:
        wall(r, one(4, (0, 2, 1, 3)[b % 4], fade(since, 0.45)), "cyan")
        lenses(r, 0, "yellow")


def ice_shaken(q, m, r):
    """47-49: the busiest drums of the song, eighths everywhere. The glass leans further, every tick throws drops over
    the edge, and the eight lamps over the booth are the eight ticks of a bar, one after the other."""
    n = int(q.beat * 2)
    if "ceiling" in r.want:
        slosh(r, m, 1.05, 0.3)
        for k, age in around(m, "clap", 0, 0.5, at(47)):  # drops: they fly on where the edge turned back
            s = 1 if k % 4 < 2 else -1
            z = FRONT + 0.9428 * ((k * 3) % 8)
            put(r, ball(s * (0.3 + 2.6 * age), z, 0.3 * (1 - age)), CYAN * fade(age, 0.22))
        words(r, m, at(47), at(50) - 0.03, size=0.5, skin=PINK, core=PINK)
    if "triangle" in r.want:
        k, age, _ = now(m, "clap", at(47))
        ink(r, bead(k * 0.3333 + 0.08 * (k // 3), 0.06), CYAN * (0.2 + 0.8 * fade(age, 0.09)))
        ink(r, np.exp(-((TRI_XN - 0.9 * math.cos(math.pi * m.beat)) / 0.3) ** 2), CYAN * 0.35)
    if "movers" in r.want:
        i = n % 16
        lenses(r, one(8, i if i < 8 else 15 - i, 0.75 * fade((q.beat * 2) % 1, 0.6)), "yellow", 16)
        wall(r, 0.8 * fade(m.beat % 1, 0.3), "cyan", "dots")


def six_words(q, m, r):
    """50: six words in eighths. Six bubbles in a line from the back of the room to the booth, each closer: everybody
    turns to the triangle. There the gum is blown up in a silence of a beat and a half, and..."""
    if "ceiling" in r.want:
        first = int(np.searchsorted(_notes("vocal"), at(50) - 0.05))
        words(r, m, at(50), at(51), lambda k: (0.35 * (-1) ** k, BACK - 0.9428 * (k - first)), 0.6, 0.35, PINK, much=1.6)
    if "triangle" in r.want:
        u = ramp(q.beat, 2.4, 3.75)
        if DROP_2B - m.pos > 0.1:
            ink(r, gum(u * 1.02), PINK * (0.5 + 0.5 * u))
    if "movers" in r.want:
        lenses(r, 0, "white")
        wall(r, 0, "yellow")


# ── 51-66: drop 2b. The funk is in the holes ──────────────────────────────────────────────
def one_pop(q, m, r):
    """51-52 and again 59-60: the track has only one hit, and then holds it. A bubble as big as the ceiling bursts; what
    is left is one long note, one soft pink glow that swells and swells, until the band is choked and it is DARK. Little
    rings from the bass, one snare, two words."""
    start = m.pos - q.beat * m.tune.beat_s
    age, again = m.pos - start, m.bar > 55
    if q.beat < 1:
        r.strobe = True
    if "ceiling" in r.want:
        for s in ((-0.8, 3.6), (0.8, 6.0)) if again else (NECK,):
            flash, torn = burst(s[0], s[1], age, 1.5)
            put(r, flash, WHITE * 1.3)
            put(r, torn, YELLOW)
            put(r, hoop(s[0], s[1], 0.5 + 6.5 * age, 0.3 + 0.8 * age), PINK * fade(age, 0.45))
        put(r, np.ones_like(X), WHITE * (0.6 * fade(age, 0.05)))
        choke = 2.0 if again else 2.5
        if 0.15 < age < choke:
            u = age / choke
            put(r, ball(0.0, 5.0, 0.8 + 2.4 * u), PINK * (0.1 + 0.3 * u) + GRAPE * 0.12)
        for k, a in around(m, "wub", 0, 0.5, start + 0.1):
            put(r, hoop((dice(k) - 0.5) * 2, 3.0 + 4 * dice(k, 1), 0.3 + 1.6 * a, 0.12), GRAPE * fade(a, 0.16) + PINK * (0.6 * fade(a, 0.16)))
        splashback(r, now(m, "snare", start + 1)[1], CYAN)
        words(r, m, start + 0.2, start + 2 * BAR - 0.05, lambda k: ((-0.7, 0.7)[k % 2], 4.53), 0.75, skin=PINK)
    if "triangle" in r.want:
        ink(r, np.ones(TRI), WHITE * fade(age, 0.09))
        ink(r, (FROM_TIP > 1.2 * (1 - math.exp(-age / 0.1))) * 1.0 + (TRI_NOISE > 0.7) * fade(age, 0.25), PINK)
        for k, a in around(m, "wub", 0, 0.5, start + 0.1):
            ink(r, bead(dice(k), 0.03 + 0.12 * a), GRAPE * fade(a, 0.16) + PINK * (0.5 * fade(a, 0.16)))
        ink(r, np.ones(TRI), CYAN * (0.8 * fade(now(m, "snare", start + 1)[1], 0.1)))
    if "movers" in r.want:
        k, word, _ = now(m, "vocal", start + 0.2)
        snare = now(m, "snare", start + 1)[1]
        if q.bar < 1.4:
            lenses(r, fade(age, 0.12), "white")
        else:
            lenses(r, fade(snare, 0.12), "cyan")
        wall(r, one(4, (0, 3, 1, 2)[k % 4], 0.9 * fade(word, 0.2)), "yellow")


def bullseye(q, m, r):
    """53-58: rings. The kick drops a stone into pink, the snare one into cyan; each hit somewhere else, and where the
    rings run over each other the ceiling dances. The syncopation moves the whole room."""
    if "ceiling" in r.want:
        for what, color, spots in (("kick", PINK, ((0.7, 3.2), (-0.9, 5.6), (0.0, 4.2))), ("snare", CYAN, ((-0.4, 7.4), (0.6, 6.4)))):
            for k, age in around(m, what, 0, 1.0, at(53), at(59)):
                d = np.hypot(X - spots[k % len(spots)][0], Z - spots[k % len(spots)][1])
                reach = 0.5 + 7 * age
                rings = (0.5 + 0.5 * np.cos(TAU * (d - reach) / 1.5)) ** 1.5
                put(r, rings * (d < reach) * np.exp(-(reach - d) / 3.0) * fade(age, 0.4), color * 1.4 * (warm(m, at(53)) if what == "kick" else 1.0))
                put(r, np.exp(-(d / 0.7) ** 2), WHITE * (0.9 * fade(age, 0.07)))
        words(r, m, at(53), at(59) - 0.05, size=0.6, skin=PINK, core=PINK)
    if "triangle" in r.want:
        drop_face(r, m, at(53), ripples)
    if "movers" in r.want:
        _, kick, _ = now(m, "kick", at(53))
        n, snare, _ = now(m, "snare", at(53))
        lenses(r, np.exp(-((np.abs(np.arange(8) - 3.5) - 0.5 - 14 * snare) / 0.8) ** 2) * fade(snare, 0.25), "cyan", 20)
        wall(r, fade(kick, 0.2), "yellow", "open", spin=0.4)


def juggler(q, m, r):
    """61-66: three balls, pink, cyan and yellow. One lands on every hit, two are in the air. The tricks of the second
    drop end here: from the middle of 66 they are let go one by one."""
    if "ceiling" in r.want:
        n = now(m, "hits", at(61))[0]
        for b, color in enumerate((PINK, CYAN, YELLOW)):
            home = lambda i, b=b: ((-0.95, 0.0, 0.95)[(b + i) % 3], (3.2, 4.8, 6.4)[(b * 2 + i) % 3])  # noqa: E731
            h = hop(m, "hits", home, at(61), 1.5, 3, b)
            if m.pos > at(61) + 0.2 or b == 0:
                bounce(r, h, 1.35, color * (1 if m.bar < 66.6 else max(0.0, 1 - (m.bar - 66.6) * (4 - b))), 1.0, 0.04)
        words(r, m, at(61), at(67) - 0.05, size=0.5, skin=PINK, core=PINK)
    if "triangle" in r.want:
        drop_face(r, m, at(61), three_beads)
    if "movers" in r.want:
        n, age, _ = now(m, "hits", at(61))
        lenses(r, (np.abs(np.arange(8) - (0.5, 3.5, 6.5)[n % 3]) < 1) * 0.9 * fade(age, 0.15), "cyan", 12)
        wall(r, fade(now(m, "kick", at(61))[1], 0.2), "yellow", "star")


# ── 67-74: flat ───────────────────────────────────────────────────────────────────────────
def flat(q, m, r):
    """The soda has gone flat. Violet dusk, and one big bubble, the only one left, floats from the back of the room to
    the booth in eight bars. When somebody sings it glows; it never pops."""
    if "ceiling" in r.want:
        out = 1 - ramp(q.bar, 0, 3)
        put(r, (0.02 + 0.05 * np.exp(-((Z - BACK) / 2.5) ** 2)) * (1 - 0.7 * ramp(q.bar, 2, 5)), GRAPE)
        for k, age in around(m, "wub", 0, 1.5, at(67) - 0.1):                # the last drops fall
            put(r, hoop((dice(k) - 0.5) * 2, 3 + 4 * dice(k, 1), 0.2 + 0.9 * age, 0.12), GRAPE * (0.7 * fade(age, 0.5) * (0.3 + 0.7 * out)))
        _, sung, _ = now(m, "vocal", at(67))
        voice = float(any(a - 0.2 < m.pos < b for a, b in m.tune.phrases))
        z = BACK - 0.4 - 5.2 * ramp(q.u, 0.08, 1)
        x = 0.5 * math.sin(q.beat * TAU / 22)
        breath = 1 + 0.06 * math.sin(q.beat * TAU / 8)
        put(r, ball(x, z, 0.95 * breath) * ramp(q.bar, 0.8, 2), PINK * (0.16 + 0.12 * voice + 0.5 * fade(sung, 0.5)) + GRAPE * 0.12)
        put(r, hoop(x, z, 1.0 + 0.9 * min(sung, 3), 0.15), PINK * (0.35 * fade(sung, 0.6)))
    if "triangle" in r.want:
        for k, age in around(m, "wub", 0, 1.0, at(67) - 0.1):
            ink(r, bead(dice(k), 0.03 + 0.06 * age), GRAPE * fade(age, 0.4))
        _, age, _ = now(m, "lead", at(67) - 0.1)
        ink(r, gum(0.04 + 0.01 * math.sin(q.beat * TAU / 8), 0.35 + 0.65 * fade(age, 0.8)), PINK)
    if "movers" in r.want:                                # bubbles on the wall, very slow
        x = 0.5 * math.sin(q.beat * TAU / 64)
        wall(r, np.array([0, 0.45, 0.45, 0]) * ramp(q.bar, 1, 3), "blue", "dots", (1.9, 0.75 + x, -0.85 + x, -2.2))


# ── 75-90: the bottle is filled, then shaken ──────────────────────────────────────────────
def filled(m, r, level, light, color, top=1.0):
    """Soda in the bottle: the back wall is its bottom, the triangle its neck. level 0..8 strips, filled from the
    back; the strip that is being filled opens from its middle."""
    full = 7 - ROWS < math.floor(level)
    part = (7 - ROWS == math.floor(level)) * np.clip((1.7 * (level % 1) - np.abs(X)) / 0.05, 0, 1)
    put(r, (full + part) * light, color)
    put(r, (full + part) * fizz(m.pos, 0.55), 0.5 * color + 0.35 * WHITE)
    put(r, part * np.exp(-((np.abs(X) - 1.7 * (level % 1)) / 0.09) ** 2), WHITE * top)


def refill(q, m, r):
    """75-82: one clap a beat, and with every clap a quarter of a strip is filled: 32 beats, eight strips, from the back
    wall over everybody's heads to the booth. From 79 on, with the first soft kicks, it turns from violet to pink."""
    b, since = math.floor(q.beat), q.beat % 1
    level = (b + min(1.0, since / 0.3)) / 4
    warm = float(ramp(q.bar, 2.5, 6.5))
    color = GRAPE * (1 - warm) + PINK * warm
    k, age, _ = now(m, "clap", at(75) - 0.05)
    if "ceiling" in r.want:
        filled(m, r, level, 0.16 + 0.12 * q.u + 0.1 * fade(age, 0.15), color, 0.5 + 0.5 * fade(age, 0.12))
        words(r, m, at(75), at(83), lambda k: ((-0.9, -0.3, 0.3, 0.9)[k % 4], 3.59), 0.4, skin=PINK)
        put(r, ball(0, FRONT, 0.9), PINK * (0.5 * fade(q.beat, 0.6)))       # bar 75: the first pour
    if "triangle" in r.want:                              # the neck is still empty; claps run up to it
        ink(r, np.exp(-((FROM_TIP - (0.95 - 0.3 * (k % 4) * (k >= 0))) / 0.06) ** 2), CYAN * (0.8 * fade(age, 0.16)))
        ink(r, gum(0.04, 0.5), PINK)
        if m.pos > 137.4:                                 # the held note at the end of 82
            ink(r, gum(0.9 * ramp(m.pos, 137.4, at(83)), 0.7), PINK)
    if "movers" in r.want:
        wall(r, one(4, k % 4, 0.8 * fade(age, 0.25)) if k >= 0 else 0, "cyan")
        lenses(r, 0, "cyan")


def full_bottle(q, m, r):
    """83-90: full. The whole room is pink soda and it is shaken front to back on every beat, harder every two bars.
    The pressure climbs into the triangle, an eighth of it a bar, and one more lamp over the booth lights up. In 89 the kick rolls and it boils; in 90 the drums
    fall away, the soda sinks back, and only the pressure stays."""
    late = m.bar >= 89
    if "ceiling" in r.want:
        lean = math.cos(math.pi * m.beat)
        lean = math.copysign(abs(lean) ** 0.6, lean)
        hard = 0.6 + 0.4 * q.u
        along, across = 2 * (ROWS / 7) - 1, X / 1.665
        turn = math.pi / 2 * m.beat
        tilt = (lean * along, lean * across, math.cos(turn) * along + math.sin(turn) * across)[min(2, int(q.bar / 2)) if m.bar < 89 else 0]
        depth = np.clip(0.5 + 0.5 * tilt * hard, 0, 1)     # where it is deep: front and back, then left and right, then round and round
        drop = 1 - 0.75 * float(ramp(m.bar, 90, 90.9))
        put(r, np.broadcast_to(depth ** 1.8, X.shape) * (0.5 + 0.2 * q.u) * drop, PINK)
        put(r, np.broadcast_to((1 - depth) ** 3, X.shape) * (0.32 + 0.2 * q.u) * drop, CYAN)
        put(r, fizz(m.pos, 0.8, 0.3 + q.u), (0.4 * WHITE + 0.6 * PINK) * (0.4 + 0.6 * q.u) * drop)
        crest = np.clip((depth - 0.8 + 0.1 * q.u) * 5, 0, 1) * (NOISE * 0.6 + 0.4)
        put(r, np.broadcast_to(crest, X.shape) * 0.35 * q.u * drop, WHITE)
        for k, age in around(m, "clap", 0, 0.3, at(83), at(89)):             # claps: bubbles at the glass
            put(r, ball(1.45 * (-1) ** k, FRONT + 0.9428 * (k * 3 % 8), 0.35), CYAN * (0.9 * fade(age, 0.09)))
        words(r, m, at(85), at(91) - 0.02, size=0.6, skin=YELLOW * 0.6)
    if "triangle" in r.want:
        size = min(1.0, (math.floor(q.bar) + min(1.0, (q.bar % 1) * 8)) / 8 + 0.02)
        tremble = 0.012 * q.u * math.sin(m.pos * 55)
        ink(r, gum(size + tremble, 0.55 + 0.45 * fade(m.beat % 1, 0.4)), PINK * (1 - 0.5 * q.u) + WHITE * (0.5 * q.u) + YELLOW * 0.2 * q.u)
        ink(r, gum(size) * (TRI_NOISE < 0.3 * q.u), WHITE)
    if "movers" in r.want:
        n, age, _ = now(m, "vocal", at(89))
        if late:
            r.strobe = m.bar < 90
            lenses(r, np.maximum(0.12, one(8, (0, 7, 1, 6, 2, 5, 3, 4)[n % 8] if n >= 0 else -1, fade(age, 0.2))), "yellow")
        else:                                             # the gauge: one more lamp every bar, from outside in
            on = np.isin(np.arange(8), (0, 7, 1, 6, 2, 5, 3, 4)[:int(q.bar) + 1])
            lenses(r, on * (0.12 + 0.4 * fade(m.beat % 1, 0.3)), "yellow")
        wall(r, 0.9 * fade(m.beat % 1, 0.35) * (m.bar < 90) * np.array([1, 0, 0, 1] if int(m.beat) % 2 else [0, 1, 1, 0]), "cyan")
    if late and m.bar < 90:
        r.strobe = True
        if "ceiling" in r.want:
            u = q.bar - 6
            put(r, foam(m, 0.12 + 0.25 * u) * (0.3 + 0.7 * blink(m)), WHITE * (0.4 + 0.4 * u))


def lid(q, m, r):
    """91-92: the lid is slammed on, the song goes on under it: a violet glow at the back that throbs in eighths and
    sinks. A voice comes in from far away, one bubble that swells in the dark; then its four words, four bubbles, back
    to front, up to the triangle, which blows one last one..."""
    if "ceiling" in r.want:
        glow = 0.45 * fade(q.beat, 0.8) + 0.3 * (0.5 + 0.5 * fade(q.beat * 2 % 1, 0.35)) * float(1 - ramp(q.beat, 2.2, 4))
        put(r, np.exp(-((Z - BACK) / (4.2 - 0.6 * min(q.beat, 4))) ** 2) * glow, 0.7 * GRAPE + 0.5 * PINK)
        swell = ramp(m.pos, 153.1, 154.5) * (1 - ramp(m.pos, 154.55, 154.7))
        put(r, ball(0.0, 5.0, 0.3 + 0.9 * swell) * swell, PINK * 0.4)
        first = int(np.searchsorted(_notes("vocal"), at(92)))
        words(r, m, at(92), at(93) - 0.03, lambda k: ((-0.9, 0.9, -0.5, 0.0)[(k - first) % 4], (6.4, 5.5, 4.5, 3.6)[(k - first) % 4]), 0.6, 0.4, PINK, much=1.6)
    if "triangle" in r.want:
        ink(r, gum(1.0 - 0.96 * ramp(q.beat, 0, 1.2), 0.6 * fade(q.beat, 1.2)), PINK)
        ink(r, gum(ramp(q.beat, 6, 7.75), 0.9), PINK) if REPRISE - m.pos > 0.07 else None
    if "movers" in r.want:
        lenses(r, 0, "white")
        wall(r, 0, "yellow")


def false_joy(q, m, r):
    """93-95: is it here? One slam and a ring through the whole room; the bass comes back in eighths, two dots, four;
    and in 95 kick and snare roll in sixteenths: dots jump all over the ceiling, faster than anybody can look."""
    age, bar = m.pos - REPRISE, int(q.bar)
    if "ceiling" in r.want:
        put(r, np.ones_like(X), WHITE * fade(age, 0.09))
        for color, late in ((PINK, 0.0), (CYAN, 0.16)):
            put(r, hoop(NECK[0], NECK[1], 0.4 + 5.5 * (age - late), 0.5), color * fade(age - late, 0.5))
        eighth = fade(q.beat * 2 % 1, 0.4)
        if bar == 0:                                      # the slam leaves a bubble as wide as the room, it shivers in eighths
            put(r, ball(0, 5, 3.6 - 0.35 * q.beat + 0.1 * eighth), PINK * (float(ramp(age, 0.1, 0.5)) * (0.42 + 0.12 * eighth)))
        if bar == 1:                                      # and falls to pieces: two balls an eighth
            for k in (int(q.beat * 2), int(q.beat * 2) - 1):
                a = (q.beat * 2 - k) * m.tune.beat_s / 2
                for side in (-1, 1):
                    put(r, ball(side * (0.35 + 0.8 * dice(k)), (4.9 - side * (k * 3 % 8 - 3.5) * 0.9), 1.15), (PINK if (k + (side > 0)) % 2 else CYAN) * (0.12 + 0.75 * fade(a, 0.16)))
        if bar == 2:
            for k, a in around(m, "kick", 0, 0.32, at(95) - 0.03):
                put(r, ball((dice(k) - 0.5) * 2.6, FRONT + 0.9428 * (k * 5 % 8), 1.3), CANDY[k % 3] * (1.2 * fade(a, 0.1)))
            put(r, foam(m, 0.35 * (q.bar - 2)), WHITE * (0.6 * (q.bar - 2) * blink(m)))
    if "triangle" in r.want:
        ink(r, np.ones(TRI), WHITE * fade(age, 0.12))
        k, a, _ = now(m, "wub", at(93) - 0.05)
        ink(r, bead(k * 0.375, 0.06) + bead(k * 0.375 + 0.5, 0.06), (PINK if k % 2 else CYAN) * (0.45 + 0.35 * fade(a, 0.15)) * (bar > 0))
        if bar == 2:
            ink(r, gum(q.bar - 2), WHITE * (0.4 + 0.6 * blink(m)))
    if "movers" in r.want:
        n = int(m.beat * 4)
        lenses(r, fade(age, 0.12) if bar < 1 else one(8, n * 3 % 8, 0.9) if bar == 2 else 0, "white" if bar < 1 else "yellow")
        wall(r, 0.9 * fade(age, 0.3) if bar < 1 else fade(m.beat * (1 if bar == 1 else 2) % 1, 0.3), "yellow", "open", spin=0.8)
    r.strobe = bar == 2 or age < 0.3


def held_breath(q, m, r):
    """96: silence. Five words, each a single light in a black room, each a little nearer to the bottle. After the last
    one there is a third of a second of nothing at all."""
    first = int(np.searchsorted(_notes("vocal"), at(96)))
    if "ceiling" in r.want:
        put(r, np.ones_like(X), PINK * (0.3 * fade(q.beat, 0.1)))
        words(r, m, at(96), DROP_3 - 0.1, lambda k: ((-1.1, 1.1, -0.7, 0.6, NECK[0])[(k - first) % 5], (7.4, 6.4, 5.5, 4.5, 3.6)[(k - first) % 5]), 0.55, 0.3, PINK, much=1.7)
    if "triangle" in r.want:
        k, age, _ = now(m, "vocal", at(96))
        if k - first == 4:
            ink(r, gum(0.1), YELLOW * fade(age, 0.12))
    if "movers" in r.want:
        lenses(r, 0, "white")
        wall(r, 0, "yellow")


# ── 97-112: drop 3, everything ────────────────────────────────────────────────────────────
# The finale has five colours, but one at a time: every hit of kick and snare changes the whole room. One letter a hit,
# two for front and back; the snare keeps its cyan as long as it can. P pink, C cyan, Y yellow, V grape, L lime.
SCORE = """P Y  P C   P C Y  P   V C P  Y C   P C P  P
           P C Y  V L   P C Y  V L   PV CV PY  VP C   P C Y  P C""".split()
FLAVOUR = dict(P=PINK, C=CYAN, Y=YELLOW, V=GRAPE, L=LIME)


def flavour(m):
    """(colour of the front half, of the back half, seconds since the hit, its number) at this moment of drop 3."""
    n, age, _ = now(m, "hits", DROP_3)
    n -= int(np.searchsorted(_notes("hits"), DROP_3 - 0.05))
    if n < 0:
        return PINK, PINK, 99.0, 0
    who = SCORE[min(n, len(SCORE) - 1)]
    return FLAVOUR[who[0]], FLAVOUR[who[-1]], age, n


def flood(r, m, light=0.55, rest=0.22, slow=0.28):
    """The ground of the finale: all eight strips in the colour of the last hit, bright, then glowing on."""
    front, back, age, _ = flavour(m)
    glow = light * (rest + (1 - rest) * fade(age, slow))
    r.ceiling[:4] += glow * front
    r.ceiling[4:] += glow * back


def cannons(m, start, end=1e9, life=1.5):
    """The kick fires confetti from the booth's corners, the snare from the back."""
    out = []
    for k, age in around(m, "kick", 0, 2.6, start, end):
        s = 1 if k % 2 else -1
        out.append((age, 1.5 * s, FRONT, -1.9 * s, 4.6, k))
    for k, age in around(m, "snare", 0, 2.6, start, end):
        out.append((age, 0.0, BACK, (-1) ** k * 0.8, -4.4, k + 7))
    return confetti(m, out, life)


def bottle_bursts(q, m, r):
    """97-98: the cork again, and this time the whole bottle goes with it. A blink of white, in four tenths of a second it
    is pink from wall to wall, boiling; and out of the foam comes, for the first time tonight, confetti."""
    r.strobe = q.beat < 4
    age = m.pos - DROP_3
    front, back, hit, n = flavour(m)
    if "ceiling" in r.want:
        white = float(1 - ramp(age, 0.08, 0.4))
        boil = 0.5 + 0.5 * blink(m) if q.beat < 4 else 1.0
        flood(r, m, 0.95 * boil, 0.45, 0.5)
        put(r, np.ones_like(X), WHITE * white ** 2)
        if q.beat < 4:
            put(r, foam(m, 0.4) * (Z < NECK[1] + 16 * age), (WHITE * white + front * (1 - white)) * (0.8 * blink(m)))
        else:
            spray(r, hit, front, 0.45, n) if n != 3 else splashback(r, hit, front)
        cork(r, age)
        lay(r, confetti(m, [(age - 0.05 * j, NECK[0], 3.0 + 0.8 * j, (-1) ** j * 1.5, 1.2 * j - 1.5, j) for j in range(5) if age > 0.05 * j], 2.2, pieces=20))
    if "triangle" in r.want:
        ink(r, np.ones(TRI), WHITE * (fade(age, 0.15) + 0.8 * blink(m) * r.strobe))
        if q.beat >= 4:
            glitter(r, m, DROP_3)
            taps(r, m)
    if "movers" in r.want:
        i = np.arange(8)
        if q.beat < 4:
            lenses(r, 1.0 if age < 0.08 else (i % 2 == int(m.beat * 4) % 2) * 1.0, "white", 18)
        else:
            sides(r, fade(now(m, "hits", at(98) - 0.05)[1], 0.2), "magenta")
        wall(r, 1.0 if q.beat < 4 else fade(now(m, "kick", DROP_3)[1], 0.3), "yellow", "open", spin=0.8)


def cannonade(q, m, r):
    """99-102: confetti cannons. The kick shoots from the booth's corners, left, right, left, the snare from the back, and
    the paper of the last shots is always in the air. Under it the big ball, on kick and snare, and with each landing
    the whole room is another colour."""
    front, back, hit, n = flavour(m)
    if "ceiling" in r.want:
        here = lambda k: ((-0.4, 3.4), (0.4, 6.2), (0.5, 4.2), (-0.5, 3.0), (0.4, 6.6))[k % 5]  # noqa: E731
        flood(r, m)
        bounce(r, hop(m, "hits", here, at(99), 0.85), 1.6, front, 1.0, 0.25)
        lay(r, cannons(m, DROP_3))
        words(r, m, at(99), at(103) - 0.05, size=0.65, skin=front, core=front)
    if "triangle" in r.want:
        drop_face(r, m, at(99), glitter)
    if "movers" in r.want:
        k, kick, _ = now(m, "kick", at(99))
        n, snare, _ = now(m, "snare", at(99))
        half = np.arange(8) < 4 if k % 2 else np.arange(8) >= 4
        sides(r, half * fade(kick, 0.2) * (kick < snare), "magenta")
        wall(r, fade(snare, 0.2), "cyan", "star")


def breather(q, m, r):
    """103-104: the snare leaves for a bar. One pop, then the last paper falls through the dark and three words get the room."""
    if "ceiling" in r.want:
        front, _, hit, n = flavour(m)
        flood(r, m, 0.45, 0.1 if m.bar < 104.4 else 0.0, 0.25)
        splashback(r, hit, front) if n == 12 else spray(r, hit, front, 0.42, n)
        lay(r, cannons(m, at(101), at(103)))
        words(r, m, at(104) - 0.03, at(105) - 0.05, lambda k: ((-0.8, 0.8, 0)[k % 3], 4.53), 0.8, skin=PINK)
    if "triangle" in r.want:
        drop_face(r, m, at(103), jet)
    if "movers" in r.want:
        k, age, _ = now(m, "vocal", at(104) - 0.03)
        if m.bar < 103.9:
            sides(r, fade(now(m, "hits", at(103))[1], 0.18), "magenta")
        else:
            lenses(r, one(8, k * 3 % 8, 0.9 * fade(age, 0.2)), "yellow")
        wall(r, fade(now(m, "kick", at(103))[1], 0.2), "yellow")


def candy_shop(q, m, r):
    """105-108: the polka dots are back, twice as fat, on a glowing ground, and every hit dips the whole room in another
    flavour: pink, cyan, yellow, grape, lime. The synth, now in eighths, moves the dots on with every note, in their
    middle sit the other colours. The lamps over the booth do the same steps. This is the picture to take home."""
    n, lead, _ = now(m, "lead", at(105) - 0.05)
    if "ceiling" in r.want:
        front, _, hit, _ = flavour(m)
        flood(r, m, 0.45, 0.22)
        dots(r, m, at(105), (front, front), n, 0.42, 0.5)
        off = X - 0.416 * (ROWS % 2)
        col = np.rint(off / 0.832)
        heart = ((col + ROWS // 2 + n) % 2 == 0) * (np.abs(off - col * 0.832) < 0.04)
        lay(r, heart[..., None] * CANDY[(col * 2 + ROWS * 3 + n).astype(int) % 5] * 0.9)
        words(r, m, at(106), at(109) - 0.05, size=0.6, skin=front, core=front)
    if "triangle" in r.want:                              # five colours round the ring, one place further on every note
        slot = ((TRI_RING * 15).astype(int) + n) % 15
        gap = np.abs(TRI_RING * 15 % 1 - 0.5) < 0.36
        r.triangle += CANDY[slot % 5] * (gap * (0.42 + 0.12 * fade(lead, 0.12)))[:, None]
        ink(r, np.ones(TRI), WHITE * (0.8 * fade(now(m, "snare", at(105))[1], 0.06)))
    if "movers" in r.want:
        hit = now(m, "hits", at(105))[1]
        lenses(r, (np.arange(8) % 2 == n % 2) * (0.25 + 0.65 * fade(hit, 0.15)), "yellow" if q.bar < 2 else "cyan", 14)
        wall(r, 0.9 * fade(hit, 0.25), "cyan", "dots", spin=0.5)


def everything(q, m, r):
    """109-112.5: the last one. Three balls are juggled, the cannons fire, the soda sprays, all in one air; from 111,
    the last time the band comes in, the lamps blink as well. Cut off in the middle of the bar, on the third beat."""
    r.strobe = m.bar >= 111
    if "ceiling" in r.want:
        front, back, hit, n = flavour(m)
        flood(r, m, 0.7 if m.bar < 111 else 0.9, 0.25)
        if r.strobe:                                      # the foam comes once more, in the colours of the room
            put(r, foam(m, 0.3 + 0.2 * (m.bar - 111)) * blink(m) * (ROWS < 4), front)
            put(r, foam(m, 0.3 + 0.2 * (m.bar - 111)) * blink(m) * (ROWS >= 4), back)
        for b in range(3):                                # each ball has the colour of the half it is over
            home = lambda i, b=b: ((-0.95, 0.0, 0.95)[(b + i) % 3], (3.2, 4.8, 6.4)[(b * 2 + i) % 3])  # noqa: E731
            h = hop(m, "hits", home, at(109), 1.5, 3, b)
            bounce(r, h, 1.35, front if h[1] < 4.9 else back, 0.0, 0.15)
        lay(r, cannons(m, at(108.8)))
        words(r, m, at(109), CUT - 0.03, size=0.65, skin=front, core=front)
    if "triangle" in r.want:
        drop_face(r, m, at(109), glitter)
        if r.strobe:
            ink(r, np.ones(TRI), flavour(m)[0] * (0.8 * blink(m)))
    if "movers" in r.want:
        n, age, _ = now(m, "hits", at(109))
        i = np.arange(8)
        if m.bar < 111:
            lenses(r, (np.abs(i - (0.5, 3.5, 6.5)[n % 3]) < 1) * fade(age, 0.17), "yellow", 14)
        else:
            lenses(r, (i % 2 == int(m.beat * 4) % 2) * 1.0, "magenta", 18)
        wall(r, fade(age, 0.25), "yellow", "open", spin=0.8)


# ── 112.5-116: what is left in the glass ──────────────────────────────────────────────────
def last_paper(r, m):
    """What came out of the last bubble, falling, in one colour after the other."""
    age = m.pos - LAST_HIT
    b = min(3.0, age / m.tune.beat_s / 2)
    i, u = int(b), float(ramp(b % 1, 0.75, 1))
    order = (YELLOW, CYAN, GRAPE, PINK, PINK)
    color = order[i] * (1 - u) + order[i + 1] * u
    throws = [(age, 0, 4.6, (1.3, -1.3, 0.4, -0.4)[j], (2.5, -2.5, -1.8, 1.8)[j], j + 3) for j in range(4)]
    lay(r, confetti(m, throws, 3.2, float(ramp(m.bar, 113.3, 116.2)), 60, color))
    return color


def last_pop(q, m, r):
    """The bass is cut, the voice keeps talking: dark, small words. On 113 the last bubble of the drop bursts, and its
    confetti takes three bars to come down, all of it yellow, then all cyan, then grape, and pink in the end."""
    age = m.pos - LAST_HIT
    if "ceiling" in r.want:
        tint = YELLOW
        if age >= 0:
            flash, torn = burst(0, 4.6, age, 1.5)
            put(r, flash + 0.5 * fade(age, 0.06), WHITE)
            put(r, torn, YELLOW)
            put(r, hoop(0, 4.6, 0.5 + 5 * age, 0.5 + age), YELLOW * fade(age, 0.4))
            tint = last_paper(r, m)
        else:
            put(r, np.ones_like(X), PINK * (0.3 * fade(q.beat, 0.5)))
        words(r, m, CUT - 0.02, at(114) - 0.05, size=0.42, skin=tint, core=tint)
    if "triangle" in r.want:
        ink(r, np.ones(TRI), WHITE * fade(age, 0.12))
        ink(r, np.ones(TRI), PINK * (0.6 * fade(age, 0.6)))
        taps(r, m, PINK, 0.6 * (age > 0.3))
    if "movers" in r.want:
        lenses(r, fade(age, 0.15), "white")
        wall(r, fade(age, 0.5), "yellow", "open", spin=0.2)


def last_gum(q, m, r):
    """114-116: the voice walks away, each word a smaller bubble closer to the booth. At the end somebody blows one more
    on the triangle, all alone, for three beats. The recording is cut off sharp on bar 117: pop."""
    n0 = int(np.searchsorted(_notes("vocal"), at(114) - 0.05))
    if "ceiling" in r.want:
        tint = last_paper(r, m)
        where = lambda k: (0.9 * math.cos(2.4 * (k - n0)) * (1 - (k - n0) / 14), 7.0 - 0.33 * (k - n0))  # noqa: E731
        words(r, m, at(114), at(117), where, 0.42 - 0.054 * q.bar, 0.4, tint, tint, much=1 - 0.5 * q.u)
    if "triangle" in r.want:
        end = at(117) - 0.14
        taps(r, m, PINK, 0.4)
        if m.pos < end:
            ink(r, gum(0.55 * ramp(m.pos, at(115.9), end), 0.7), PINK)
        else:
            ink(r, (FROM_TIP < 0.6) * 1.0, (0.5 * YELLOW + 0.5 * WHITE) * fade(m.pos - end, 0.04))
    if "movers" in r.want:
        wall(r, 0.0, "cyan")


# ── the whole song ────────────────────────────────────────────────────────────────────────
SCENES = [
    (1, first_bubbles),                 # one bubble per stab
    (8, the_big_bubble),                # the gum is blown up
    (9, gum_pops),                      # DROP 1: one ball, one splash, a pop per word
    (17, balloon),                      # eight eighths, eight strips
    (21, two_balls),
    (24, three_words),                  # stop: one, two, three
    (25, shake),                        # the pressure climbs
    (bar_of(DROP_2), cork_flies),       # DROP 2, on the third beat
    (27, shaken),                       # spray and splash
    (31, trampoline),
    (35, straws),
    (39, polka),
    (43, ice),                          # the glass leans
    (47, ice_shaken),
    (50, six_words),                    # from the back to the booth
    (51, one_pop),                      # DROP 2b: a hit, and air
    (53, bullseye),
    (59, one_pop),                      # two bubbles this time
    (61, juggler),
    (67, flat),                         # one bubble left
    (75, refill),                       # 32 claps fill eight strips
    (83, full_bottle),
    (91, lid),                          # the lid slams
    (93, false_joy),
    (96, held_breath),                  # five words in the dark
    (97, bottle_bursts),                # DROP 3: cork, foam, confetti
    (99, cannonade),
    (103, breather),
    (105, candy_shop),
    (109, everything),
    (bar_of(CUT), last_pop),            # cut on the third beat, one last hit
    (114, last_gum),
]


from . import pop_off_screen  # noqa: E402 - it uses everything above


def _ready(scene, then, starts):
    """Lamps are slow and their colours sit on a wheel: whatever is dark at the end of a scene already turns to where
    the next one needs it."""
    def play(q, m, r):
        scene(q, m, r)
        if "movers" in r.want:
            pop_off_screen.give_way(scene.__name__, r.heads)
        if "screen" in r.want:
            pop_off_screen.draw(scene.__name__, q, m, r)
        left = (q.bars - q.bar) * BAR
        if "movers" in r.want and left < 0.8:
            ahead = Room(("movers",))
            then(Scene(0.0, 0.0, 1.0, 0.0), m.tune.at(starts + 1e-3), ahead)
            other = np.array([a != b for a, b in zip(r.heads.color, ahead.heads.color)])
            r.heads.dim[other & (left < 0.13)] = 0             # taken away a moment early, to change colour in time
            for i in np.flatnonzero(r.heads.dim < 0.01):
                for part in ("az", "dip", "color", "gobo", "prism", "spin"):
                    getattr(r.heads, part)[i] = getattr(ahead.heads, part)[i]
    play.__name__, play.__doc__ = scene.__name__, scene.__doc__
    return play


SCENES = [(bar, _ready(scene, *((SCENES[i + 1][1], at(SCENES[i + 1][0])) if i + 1 < len(SCENES) else (scene, at(bar)))))
          for i, (bar, scene) in enumerate(SCENES)]
