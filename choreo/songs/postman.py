"""Levity, "Postman": a letter crosses the room.

The eight strips are the lines of a page and the triangle over the booth is the flap of its envelope.
The letter is written (intro), stamped and sealed (verse), torn open and carried over people's heads
(drop 1), sent on by night train (breakdown), refused and returned to sender (drop 1B), written again and
crossed out (breakdown 2), franked by the sheet (build), dropped (void), and then the mail gets angry:
a storm of letters, one huge envelope, ripped, burned (drop 2). The outro puts it together and signs it.

Who is who, in every part:
    voice   ink: words along a strip, or strokes on the flap
    clap    a stamp that slams down somewhere
    kick    airmail stripes that jump on by one
    bass    the colour of the ground; when the sub is cut there is no ground, only the letter in the air
    lead    small lights on the flap
Blue mail goes out, from the booth to the back. Red mail comes home.

The song's signature is that hole in the sub: cut just after beat 3, back on beat 4 (or on the one).
HOLES lists them all. In each the room goes black but for the letter, and where it lands, the sub lands.
Seconds in this file are measured; bars start at 1.
"""
from __future__ import annotations

from functools import lru_cache, wraps
from math import cos, exp, floor, pi, sin

import numpy as np

from ..room import BOOTH, LEDS, MID, STRIPS, TRI, TRI_ON, TRI_RING, TRI_SIDE, TRI_TIP, U as _U

ABOUT = "A letter crosses the room: written line by line on the ceiling, stamped, sealed, carried over your heads, returned to sender, torn up, and signed."

# ── palette ───────────────────────────────────────────────────────────────────────────
c3 = lambda *x: np.array(x, np.float32)  # noqa: E731
LAMP, PAPER, WHITE = c3(1, .30, .03), c3(1, .60, .28), c3(1, .84, .66)      # lamplight, paper in it, impacts
RED, BLUE, BLACK = c3(1, .012, .006), c3(0, .07, 1), c3(0, 0, 0)               # airmail
FIRE, SNOW = c3(1, .12, 0), c3(.72, .82, 1)

# ── places ────────────────────────────────────────────────────────────────────────────
ROW = np.arange(STRIPS, dtype=np.float32)[:, None]      # 0 over the booth .. 7 at the back
U = _U[0].astype(np.float32)                            # -1..1 across; people who face the booth read along it
S, A, DOT = (U + 1) / 2, np.abs(U), np.arange(LEDS)
ALL, LINE = np.ones((STRIPS, LEDS), np.float32), np.ones(LEDS, np.float32)
RNG = np.random.default_rng(145)
CHANCE = RNG.random((4, 512)).astype(np.float32)        # by note number: the song looks the same every time
BITS = RNG.random((3, STRIPS, LEDS // 5)).astype(np.float32).repeat(5, 2)               # scraps of five LEDs
RIP = c3(-.12, .10, -.02, .16, -.08, .12, -.16, .04)[:, None] + .03 * np.sin(np.arange(LEDS) * 1.7)      # where it tears
FOLD = np.where(TRI_SIDE == 0, np.abs(TRI_ON - .5), .5 + TRI_TIP) / 1.5      # flap: 0 middle of the booth edge, 1/3 corners, 1 tip
SEAL = np.clip((TRI_TIP - .84) / .03, 0, 1)
ACROSS = -np.where(TRI_SIDE == 0, TRI_ON * 2 - 1, np.where(TRI_SIDE == 1, 1 - TRI_ON, -TRI_ON))      # -1..1 across it
LEFT = np.where(TRI_SIDE == 0, TRI_ON > .5, TRI_SIDE == 1)      # as people see it

BAR1, BEAT = 1.036872, .41379213
at = lambda t: 1 + (t - BAR1) / BEAT / 4  # noqa: E731    seconds -> bar

#        sub out    sub back   from row, to row, how hard   colours of the heads from then on
HOLES = [(26.6840, 27.1029, 0, 0, 1.0, "wwwwwwww"),           # DROP 1, on beat 4
         (38.3530, 38.6911, 3, 7, .8, "rwrwrwrw"), (44.9730, 45.3115, 5, 0, .8, "bwbwrwrw"), (51.5930, 51.9070, 2, 7, .9, "bwbwbwbw"),
         (53.2490, 54.0013, 7, 4, .0, "cbbbbbbc"),            # into the night train
         (66.4790, 67.2422, 3, 7, 1.0, "rrrrrrrr"),           # DROP 1B: it comes back
         (79.7190, 80.4926, 3, 1, .0, "oooooooo"),
         (106.1563, 108.2076, -.6, 7, 1.0, "wwwwwwww"),       # the void, and DROP 2 on beat 4
         (117.8013, 118.1390, 1, 7, .9, "bwbwrwrw"), (124.4220, 124.7595, 6, 0, .9, "rwbwrwbw"), (129.7950, 130.0155, 1, 7, .9, "wwwwwwww"),
         (133.4617, 134.6615, 0, 0, .8, "bbbbrrrr"),          # the kill bar
         (136.4550, 136.7602, 6, 0, .7, "bbbbrrrr"), (144.2820, 144.6133, 1, 7, .9, "bbbbrrrr"), (150.9020, 151.2423, 0, 7, 1.0, "oroorooo"),
         (156.3150, 156.5003, 6, 0, 1.0, "rwbwrwbw"),
         (159.1780, 159.4870, 1, 3, .6, "oooooooo"), (159.5320, 159.9325, 3, 6, .4, "oooooooo"),
         (172.4080, 173.1729, 6, 3, .4, "oooooooo"), (179.0330, 179.7939, 7, 0, .8, "oroorooo")]
NICKS = ((50.036, 50.181), (50.381, 50.560), (136.106, 136.250))      # the sub only stumbles
OUT, BACK = np.array([h[0] for h in HOLES]), np.array([h[1] for h in HOLES])


# ── time ──────────────────────────────────────────────────────────────────────────────

def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def notch(x, move=.3):
    """Goes on by one in the first part of every unit, then stands."""
    return floor(x) + float(ease((x % 1) / move))


def hole(m):
    """(0..1 through the hole in the sub, which one), or None while the sub plays."""
    i = int(np.searchsorted(OUT, m.pos, "right")) - 1
    return ((m.pos - OUT[i]) / (BACK[i] - OUT[i]), i) if i >= 0 and m.pos < BACK[i] else None


def landed(m):
    """(beats since the sub came back, where the letter came down, how hard, the colours of the heads)."""
    i = int(np.searchsorted(BACK, m.pos, "right")) - 1
    return ((m.pos - BACK[i]) / BEAT, *HOLES[i][3:]) if i >= 0 else (99.0, 0, 0.0, "oooooooo")


def throb(m, low=.4, decay=.55):
    """The bass: its wobble is a quarter note from the first drop to the last bar."""
    return .1 if any(a <= m.pos < b for a, b in NICKS) else low + (1 - low) * m.pulse(decay)


def kicks(m, least=.5):
    """How many kicks so far; moves on with a push."""
    n, ago, _ = m.last("kick", least)
    return n - 1 + float(ease(ago / .11))


@lru_cache(4)
def _claps(tune):
    """The backbeat. Beats one and four are heard as snares too, but there it is the click of the kick."""
    t, v = tune.lanes["snare"]
    k = tune.lanes["kick"][0][tune.lanes["kick"][1] > .4]
    slot = np.round((t - BAR1) / BEAT * 4) % 16
    return np.stack([t, np.maximum(v, .6)])[:, (slot == 8) | (v > .45) & (np.abs(t[:, None] - k).min(1) > .05)]


@lru_cache(4)
def _ink(tune):
    """What is sung in each bar, as a line of handwriting: a place on the line is a moment in the bar."""
    t, _ = tune.lanes["vocal"]
    long = np.minimum(np.diff(t, append=t[-1] + 1) * .8, .46)
    when = BAR1 + (np.arange(118)[:, None] - 1 + S) * BEAT * 4
    i = np.clip(np.searchsorted(t, when, "right") - 1, 0, None)
    x = when - t[i]
    hand = .35 + .65 * np.abs(np.sin(x * 34 + np.sin(x * 61 + i) * 1.3))      # up and down strokes
    return np.where((x >= 0) & (x < long[i]), hand * (1 - .4 * x / long[i]), 0).astype(np.float32)


def clap(m, seconds=.5):
    """Recent claps: (numbers, seconds ago, strengths)."""
    m.tune.lanes.setdefault("clap", _claps(m.tune))
    return m.recent("clap", seconds)


def clapped(m, decay):
    _, ago, v = clap(m, 2.0)
    return float(v[-1] * exp(-ago[-1] / decay)) if len(v) else 0.0


# ── drawing ───────────────────────────────────────────────────────────────────────────

def lay(c, mask, colour):
    """Covers what is below, like paper."""
    c += (colour - c) * np.clip(mask, 0, 1)[..., None]


def shine(c, mask, colour):
    c += np.asarray(mask, np.float32)[..., None] * colour


def box(row, u, h, w):
    """A rectangle with its middle at (row, u), h rows and w of the width to each side."""
    return np.clip(h + .5 - np.abs(ROW - row), 0, 1) * np.clip((w - np.abs(U - u)) / .012 + .5, 0, 1)


def airmail(x):
    """Red, gap, blue, gap: two masks along x, one period per unit."""
    x = x % 1
    return x < .32, (x >= .5) & (x < .82)


def letter(c, row, u=0.0, w=.3, h=.35, light=1.0, turn=0.0, colour=PAPER):
    """The letter: paper with an airmail edge. turn: how far it has tumbled over, in half turns."""
    w = w * (.2 + .8 * abs(cos(turn * pi)))
    paper = box(row, u, h, w)
    edge = np.abs(U - u) > w - .12
    red, blue = airmail((U - u) * 12.5 + .1)
    lay(c, paper * ~edge, colour * light)
    lay(c, paper * edge, np.where(red[:, None], RED, np.where(blue[:, None], BLUE, 0)) * light)


def stamp(c, row, u, ago, colour, w=.2, h=1.0, keep=.0, cool=.35, force=1.0):
    """Comes down from above: too big and white for an instant, then its own size and colour, with a perforated edge."""
    big = 1 + .6 * exp(-ago / .03)
    m = box(row, u, h * big, w * big)
    rim = (np.abs(U - u) > w - .04) & (DOT % 4 < 2)
    white = exp(-ago / .06) * force
    lay(c, m * ~rim * min(1.0, 2.5 * max(keep, force * exp(-ago / cool))), (WHITE - colour) * white + colour * max(keep, force * exp(-ago / cool)))


def field(c, m, x, main, accent, where=1.0, light=1.0):
    """Airmail stripes for the ground: a broad one in the colour of the way it goes, a narrow one in the other."""
    x = x % 1
    lit = np.broadcast_to(where * light * throb(m), (STRIPS, LEDS))
    lay(c, lit * (x < .64), main)
    lay(c, lit * (x > .74) * (x < .85), accent)


def slam(c, m, colour=WHITE, reach=2.2):
    """The sub comes back where the letter came down, and runs through the room from there."""
    b, row, force, _ = landed(m)
    if b < 5 and force:
        d, front = np.abs(ROW - row), 2.6 + 9 * b
        lay(c, (d < front) * np.exp(-np.maximum(front - d - 2.6, 0) / reach) * exp(-b * .7) * force * LINE, colour)


def flare(t, m):
    """The same on the flap, when the letter comes home to the booth."""
    b, row, force, _ = landed(m)
    if row < 4:
        lay(t, np.full(TRI, force * exp(-b * 1.2)), WHITE)


def in_the_air(r, m, colour=RED):
    """The hole: black, but for the letter that tumbles over people's heads, and the seal. True while it lasts."""
    gap = hole(m)
    if gap is None:
        return False
    x, (_, _, a, b, _, colours) = gap[0], HOLES[gap[1]]
    letter(r.ceiling, a + (b - a) * ease(x), .15 * sin(x * 5), .34, .35, .8, 2 * x if b - a > 3 else x)
    shine(r.triangle, SEAL * .3, colour)
    (address if b > 3 else fan)(r, 0, colours)                    # the heads are where it will land before it does
    wall(r, 0, colours)
    return True


def stripes(t, x, light, gap=.0):
    """Airmail stripes round the flap."""
    red, blue = airmail(x)
    t += (red[:, None] * RED + blue[:, None] * BLUE + (~red & ~blue)[:, None] * PAPER * gap) * light


def words_on_flap(t, m, colour, light=1.0, seconds=.5):
    """Each sung note is a stroke of the pen on the flap, on the left and on the right in turn."""
    for n, ago, v in zip(*m.recent("vocal", seconds)):
        a = .1 + .72 * CHANCE[0, n % 512]
        lay(t, (np.abs(TRI_TIP - a) < .11) * (TRI_SIDE == 1 + n % 2) * min(1, 1.5 * v * exp(-ago / (seconds * .5))), colour * light)


def glints(t, m, colour, light=1.0):
    """The lead: glints on the flap, another place for every note."""
    for n, ago, v in zip(*m.recent("lead", .3)):
        lay(t, (np.abs((TRI_RING - CHANCE[1, n % 512] + .5) % 1 - .5) < .022) * v * exp(-ago / .12), colour * light)


# ── heads: what the crowd sees of them is spots on the side walls, and lenses when they point to the back ──
GEL = dict(r="red", b="blue", w="white", o="orange", c="cyan")
WALLS = ((2.93, 2.2, 3.4), (2.93, 2.2, 4.9), (-3.38, 2.2, 4.9), (-2.93, 2.2, 3.4))      # the four in the middle: two spots on each side wall
FAN = [(sx * w, 2.2, z) for sx, w, zs in ((1, 2.93, (4.2, 5.3, 6.4, 7.5)), (-1, 3.38, (7.5, 6.4, 5.3, 4.2))) for z in zs]


def paint(r, first, colours):
    for i, c in enumerate(colours):
        r.heads.color[first + i] = GEL[c]


def wall(r, dim, colours):
    r.heads.aim(MID, WALLS)
    r.heads.dim[MID] = dim
    paint(r, 8, colours[::2])


def address(r, dim, colours):
    """The eight over the booth in a row on the back wall: straight over people's heads, so everybody looks into them."""
    r.heads.aim(BOOTH, [(x, 2.15, 8.95) for x in np.linspace(2.4, -2.4, 8)])
    r.heads.dim[BOOTH] = dim
    paint(r, 0, colours)


def fan(r, dim, colours):
    """The same eight as spots along both side walls."""
    r.heads.aim(BOOTH, FAN)
    r.heads.dim[BOOTH] = dim
    paint(r, 0, colours)


def lamp(r, dim, left=True):
    """One warm spot on a side wall, and nothing else from the heads."""
    wall(r, 0, "oooooooo")
    r.heads.dim[11 if left else 8] = dim


def post(r, m):
    """Heads in the drops: where the letter lands a row of spots flares, at the back or along the sides; on the clap the middle
    heads strike the side walls."""
    b, row, force, colours = landed(m)
    (address if row > 3 else fan)(r, (.7 if row > 3 else 1) * force * exp(-b * .7) * (b < 3.5), colours)
    wall(r, max(.2, clapped(m, .2)), colours)
    t = m.tune.lanes["kick"][0]
    for n, ago, v in zip(*m.recent("kick", .3)):                  # a roll of kicks runs through the row in pairs, from the middle out
        if n and t[n] - t[n - 1] < .3:
            pair = [3 - n % 4, 4 + n % 4]
            r.heads.dim[pair] = np.maximum(r.heads.dim[pair], .8 * v * exp(-ago / .1))


# ── bars 0..16: it is written, stamped, sealed ────────────────────────────────────────

def page(m, bar, x, pen=1.0):
    """The lines so far, the newest over the booth; while x goes through the last tenth of the bar the paper moves on by a strip."""
    lines = np.stack([_ink(m.tune)[bar - k] if bar >= k else 0 * S for k in range(STRIPS)])
    lines[0] *= S < x
    up = float(ease((x - .9) / .1)) * pen
    return lines * (1 - up) + np.roll(lines, 1, 0) * (ROW > 0) * up


def writing(q, m, r):
    """Every bar is a line of the letter. The pen is over the booth, where everybody looks; at the end of the line the page
    moves on over the people, like paper out of a typewriter. By bar 9 the whole ceiling is written. One lamp."""
    bar, x = floor(m.bar), m.bar % 1
    if "ceiling" in r.want:
        ink = page(m, bar, x)
        shine(r.ceiling, ink * (.85 - .05 * ROW), LAMP)
        near = np.exp(-np.clip(x - S, 0, 1) * 6) * (S < x) * (x < .92)
        shine(r.ceiling, ink * (ROW == 0) * near, PAPER)
        shine(r.ceiling, (ROW == 0) * (np.abs(S - x) < .012) * .8, PAPER)                                   # the pen
        shine(r.ceiling, (.07 * m.hit("lead", .8, .5) + .012) * np.exp(-ROW / 2.5) * (1 - A * A), LAMP)      # stabs warm the paper
    if "triangle" in r.want:
        shine(r.triangle, (TRI_SIDE == 0) * (.35 * m.hit("lead", .7, .5)) * (1 - 2 * np.abs(TRI_ON - .5)), LAMP)
    lamp(r, .45 + .4 * min(1, m.hit("vocal", .45)))


CORNER = [(2, .60, RED), (4, -.55, BLUE), (1, -.62, RED), (3, .22, BLUE), (5, .62, RED), (2, -.12, BLUE), (3, -.66, RED), (4, .1, BLUE)]


def stamping(q, m, r):
    """The sub comes in: the page turns over and is an envelope, plain warm paper. One clap a bar: one stamp a bar, and it stays.
    The voice moves on to the flap."""
    if "ceiling" in r.want:
        turned = np.clip(q.beat * 3 - ROW, 0, 1)                                      # the page turns, from the booth
        shine(r.ceiling, page(m, 8, 1.0, 0) * (1 - turned) * (.85 - .05 * ROW), LAMP)
        breath = .8 + .2 * sin(pi * m.beat / 4) + .6 * m.hit("wub", .5)
        lay(r.ceiling, turned * LINE, LAMP * .17 * breath)
        shine(r.ceiling, np.exp(-np.abs(ROW - q.beat * 3 + 1.2) / .8) * .55 * LINE, PAPER)      # the first sub lifts it, a bright edge
        red, blue = airmail(U * 7 + ROW * .33)                                        # its border shows more and more
        lay(r.ceiling, turned * (A > .8) * red * q.u, RED * .45)
        lay(r.ceiling, turned * (A > .8) * blue * q.u, BLUE * .45)
        _, ago, _ = clap(m, q.bar * BEAT * 4)
        for k, a in enumerate(ago):
            row, u, colour = CORNER[k % 8]
            stamp(r.ceiling, row, u, a, colour, w=.17, h=.5 + exp(-a / .1), keep=.45, cool=.5)
    if "triangle" in r.want:
        shine(r.triangle, (.03 + .10 * m.hit("wub", .5)) * (1 - FOLD), LAMP)
        words_on_flap(r.triangle, m, PAPER, .8, .9)
        shine(r.triangle, (TRI_SIDE == 0) * clapped(m, .2) * .5, PAPER)
    lamp(r, .45 + .4 * min(1, m.hit("vocal", .45)))


def sealing(q, m, r):
    """No clap in bar 16: the envelope closes. The paper draws in to the booth, the flap comes down, and in the hole before the drop
    there is only the seal, on the word that is sung there."""
    x = min(1.0, q.beat / 2)
    if hole(m) is None and x < 1:
        lay(r.ceiling, np.clip(8 * (1 - x) - ROW, 0, 1) * (A < 1 - .6 * x), LAMP * (.17 + .5 * x))
        shine(r.triangle, (FOLD < x) * .25 + (np.abs(FOLD - x) < .03) * .75, PAPER)
        lamp(r, .5 * (1 - x))
    else:
        shine(r.triangle, SEAL * (.35 + .65 * m.hit("vocal", .3)), RED)
        address(r, 0, "wwwwwwww")
        wall(r, 0, "wwwwwwww")


# ── bars 16.4..33: drop 1, it is carried ──────────────────────────────────────────────

def opened(q, m, r):
    """DROP 1. The sub is one beat early and the kick is on the bar line, and so is the letter: on beat 4 the flap bursts over
    the booth, the front runs over people's heads for exactly one beat, and on the one it hits the wall at the back."""
    b = q.beat
    if b >= 1:
        delivery(q, m, r)
    p = 1.6 + b * 6
    if "ceiling" in r.want:
        if b < 1:
            field(r.ceiling, m, U * 1.5 + ROW * .25, BLUE, RED, (ROW < p) * (A > .4), 1.0)
            lay(r.ceiling, np.exp(-np.maximum(p - 1.6 - ROW, 0) / 1.6) * np.clip(p - ROW, 0, 1) * LINE, WHITE)
        else:
            lay(r.ceiling, np.exp(-(7 - ROW) / 3) * exp(-(b - 1) * 1.3) * LINE, WHITE)
    lay(r.triangle, np.full(TRI, exp(-b * .8)), WHITE)
    wall(r, exp(-b * .7), "wwwwwwww")
    address(r, .8 * exp(-(b - 1) * 3) if b >= 1 else 0, "wwwwwwww")               # one flash: then the eyes are free for the screen


def delivery(q, m, r):
    """Bars 17..20: one letter, handed on from strip to strip every two beats, down the aisle to the back.
    The stripes push it along with every kick, the clap stamps it where it is."""
    if "ceiling" in r.want:
        field(r.ceiling, m, U * 1.5 + ROW * .25 - kicks(m) / 4, BLUE, RED * .6, A > .42)
        carry(r.ceiling, m, notch((m.bar - 16.75) * 2, .25))
    if "triangle" in r.want:
        stripes(r.triangle, TRI_RING * 9 - kicks(m) / 4, .4 + .6 * m.hit("kick", .3, .5))
        words_on_flap(r.triangle, m, WHITE)
    post(r, m)


def carry(c, m, row, u=0.0, w=.34):
    """The letter on its way, a trace of where it was, and the stamp that hits it on the clap."""
    way = np.exp(-np.abs(ROW - row) / 1.2) * (np.abs(U - u) < w) * (DOT % 6 < 1)
    shine(c, way * .5, PAPER)
    letter(c, row, u, w)
    for n, ago, v in zip(*clap(m, .9)):
        stamp(c, row, u + (.2 if n % 2 else -.2), ago, RED if n % 2 else BLUE, w=.17, h=1.4, force=v)


def crossing(q, m, r):
    """Bars 21..23: two letters now on two lanes, a blue one out and a red one home; the stripes meet as arrowheads."""
    if in_the_air(r, m):
        return
    if "ceiling" in r.want:
        c, x, home = r.ceiling, notch(q.beat / 2, .25), U > 0
        k = kicks(m) / 4
        field(c, m, ROW * .25 - k + A * 1.2, BLUE, PAPER * .5, (A > .08) & ~home)
        field(c, m, ROW * .25 + k - A * 1.2, RED, PAPER * .5, (A > .08) & home)
        lay(c, box(1 + x, -.5, .5, .38) + box(6 - x, .5, .5, .38), BLACK)
        carry(c, m, 1 + x, -.5, .3)
        letter(c, 6 - x, .5, .3)
    if "triangle" in r.want:
        shine(r.triangle, (np.where(LEFT, TRI_TIP * 3 - kicks(m) / 3, TRI_TIP * 3 + kicks(m) / 3) % 1 < .5) * (.45 + .35 * m.hit("kick", .3, .5)), np.where(LEFT[:, None], BLUE, RED))
        words_on_flap(r.triangle, m, WHITE)
    post(r, m)


def postmark(q, m, r):
    """Bars 24..27: the way home, red. The stripes bend into the wavy lines of a cancelling machine, deeper with every wobble of
    the bass, and each clap strikes a round postmark that rolls out over the ceiling."""
    if in_the_air(r, m):
        return
    if "ceiling" in r.want:
        c, x = r.ceiling, notch(q.beat / 2, .25)
        bend = .22 * np.sin(ROW * 1.15 + m.beat * pi / 2) * throb(m, .5)
        field(c, m, (U + bend) * 1.8, RED, BLUE * .8, (np.abs(U + bend) > .36))
        carry(c, m, 7 - x)
        for n, ago, v in zip(*clap(m, 1.0)):
            d = np.hypot((ROW - 3) * .94, (U - (.5 if n % 2 else -.5)) * 1.67)
            for k in (0, .55):
                lay(c, np.clip(1.2 - np.abs(d - 6 * ago + k * 2) / .3, 0, 1) * v * exp(-ago / .35), WHITE)
        slam(c, m)
    if "triangle" in r.want:
        ring = np.abs((TRI_RING - 2 / 3 + .5) % 1 - .5) * 2                          # 0 at the tip
        _, ago, v = clap(m, 1.0)
        shine(r.triangle, (np.sin(TRI_RING * 60 + 2 * np.sin(m.beat * pi / 2)) > .0) * (.55 + .3 * m.hit("kick", .3, .5)), RED)
        for a, s in zip(ago, v):
            lay(r.triangle, np.clip(1.5 - np.abs(ring - a * 2) / .06, 0, 1) * s, WHITE)
        words_on_flap(r.triangle, m, WHITE)
        flare(r.triangle, m)
    post(r, m)


def sorting(q, m, r):
    """Bars 28..32: the sorting office. Pigeonholes as deep as the room, and every note of the lead throws a letter into one.
    The clap shuts a whole rank of them. In the last hole the letter leaves for the night train."""
    if in_the_air(r, m):
        return
    if "ceiling" in r.want:
        c = r.ceiling
        posts = np.abs((A * 2 + .5) % 1 - .5) < .056
        shine(c, (.64 * throb(m, .2, .5) + posts * .8) * ALL, BLUE)
        for n, ago, v in zip(*m.recent("lead", 1.7)):
            i = int(CHANCE[2, n % 512] * 16)
            col, rank = i % 4, i // 4
            x = ease(ago / .12)
            colour = (RED, PAPER, BLUE)[n % 3]
            lay(c, box(rank * 2 + .5, (col - 1.5) * .5 * x, .5, .2) * min(1.0, 3 * exp(-ago / .7)), colour * (.15 + v * exp(-ago / .5)))
        for n, ago, v in zip(*clap(m, .8)):
            lay(c, box((n * 3 % 4) * 2 + .5, 0, .6, 1.1) * v * exp(-ago / .22), WHITE + (RED - WHITE) * min(1, ago / .12))
        slam(c, m)
    if "triangle" in r.want:
        side = (int(kicks(m) + .5)) % 3
        lay(r.triangle, np.full(TRI, .28), BLUE)
        lay(r.triangle, (TRI_SIDE == side) * (.5 + .5 * m.hit("kick", .3, .5)), RED if side % 2 else BLUE)
        glints(r.triangle, m, WHITE)
        words_on_flap(r.triangle, m, WHITE)
        flare(r.triangle, m)
    post(r, m)


# ── bars 33..41: breakdown 1, the night train ─────────────────────────────────────────

def night_mail(q, m, r):
    """The letter travels by night. Deep blue: a sleeper passes under the train with every quarter of the bass, the hats are lamps
    that rush by on both sides. One window is lit: the voice, in amber. Two headlights slide along the side walls."""
    if in_the_air(r, m, BLUE):
        return
    if "ceiling" in r.want:
        c, gap = r.ceiling, 4 if q.bar < 4 else 2                                    # it picks up speed: twice as many sleepers
        ties = np.exp(-(((ROW - notch(m.beat, .4) + gap / 2) % gap - gap / 2) / .55) ** 2)
        shine(c, ties * (.10 + .60 * m.pulse(.6)) * (1 - .5 * A), BLUE)
        shine(c, .07 * ALL, BLUE)
        for n, ago, v in zip(*m.recent("snare", .9)):
            u = .93 if n % 2 else -.93
            lay(c, box(ago * 10 - .5, u, .4, .07), (PAPER * .6 + BLUE) * (.6 + .4 * v))
        bar, x = floor(m.bar), m.bar % 1
        ink = _ink(m.tune)
        inside = A < .74
        lay(c, ((ROW == 2) | (ROW == 3)) * (A < .78), BLACK)
        shine(c, (ROW == 2) * ink[bar] * (S < x) * inside * (.35 + .65 * np.exp(-np.clip(x - S, 0, 1) * 4)), PAPER * .5 + LAMP * .5)
        shine(c, (ROW == 3) * ink[bar - 1] * inside * .35 * (1 - x) * (q.bar >= 1), LAMP)
        thump = m.hit("kick", .5, .5)
        lay(c, (ROW > 5) * LINE * thump * .8, BLUE)
    if "triangle" in r.want:
        run = (TRI_RING * 12 - m.beat / 2) % 1
        shine(r.triangle, (run < .14) * (.35 + .4 * m.pulse(.4)), BLUE)
        words_on_flap(r.triangle, m, LAMP, .8, .8)
    x = (q.bar % 2) / 2
    fan(r, 0, "cbbbbbbc")
    wall(r, 0, "oooooooo")
    r.heads.dim[11] = .3 + .4 * min(1, m.hit("vocal", .5))
    r.heads.dip[BOOTH] = 3.0
    r.heads.az[[0, 7]] = -(68 - 24 * x), 68 - 24 * x
    r.heads.dim[[0, 7]] = .8 * min(1, x / .1, (.88 - x) / .12) if x < .88 else 0


# ── bars 41..49: drop 1B, returned to sender ──────────────────────────────────────────

def returned(q, m, r):
    """It is refused. The sub lands on the one and at the back, and everything now points the other way: red arrowheads march to
    the booth, the clap crosses the ceiling out. In the second half the arrows double and the letter runs home with them."""
    if in_the_air(r, m):
        return
    late = q.bar >= 4
    if "ceiling" in r.want:
        c = r.ceiling
        arrow = (ROW - A * 2.6 + kicks(m)) / (2 if late else 4)
        field(c, m, -arrow, RED, RED * .12, A < (.98 if late else .8), .85)
        if late:
            letter(c, 7 - notch(q.beat % 8, .3), 0, .22, .3)
        for n, ago, v in zip(*clap(m, 1.2)):
            cross = np.abs(A - np.abs(ROW - 3.5) / 3.5 * .92) < .09
            shut = cross * v * min(1.0, 2.5 * exp(-ago / .3))
            lay(c, ALL * v * exp(-ago / .12) * .9, BLACK)              # the ground ducks under it
            lay(c, shut, WHITE + (RED - WHITE) * float(ease(ago / .25)))
        for n, ago, v in zip(*m.recent("snare", .25)):                               # the hats perforate the dark margin
            shine(c, box(CHANCE[2, n % 512] * 7, .92 if n % 2 else -.92, .3, .03) * exp(-ago / .08) * (.4 + v), WHITE)
        slam(c, m, WHITE + (RED - WHITE) * min(1.0, landed(m)[0] * .7))
    if "triangle" in r.want:
        away = np.where(TRI_SIDE == 0, .0, TRI_TIP)
        shine(r.triangle, ((away * (4 if late else 2.5) + kicks(m) / 2) % 1 < .6) * (.5 + .5 * m.hit("kick", .3, .5)), RED)
        words_on_flap(r.triangle, m, PAPER)
        lay(r.triangle, (TRI_SIDE == 0) * clapped(m, .15), WHITE)
    post(r, m)
    if q.bar < 2:                                                                     # nothing shines into the eyes while the hand on the screen points back
        r.heads.dim[BOOTH] *= exp(-q.beat * 2)


# ── bars 49..57: breakdown 2, written again and crossed out ───────────────────────────

def rewriting(q, m, r):
    """The melody of the intro, and the same pen, but now the lamp stands on the other side and each clap crosses the page out:
    a red line runs through what was written, and it is gone. Every time the pen presses deeper, one more line of the old page
    burns through in red, until the last clap goes through all of it. Nothing stays; the ceiling is empty when the build begins."""
    bar, x = floor(m.bar), m.bar % 1
    if "ceiling" in r.want:
        c, ink = r.ceiling, page(m, bar, x)
        ink = ink * (ROW <= q.bar + .9)
        _, ago, _ = clap(m, 1.7)
        gone = ago[-1] / BEAT if len(ago) and q.bar > 1 else 99.0                    # beats since the last strike
        half = (m.beat - gone) / 4 % 1 if gone < 99 else 0.0                          # where in the bar it fell
        kept = np.ones((STRIPS, LEDS), np.float32)
        if gone < 4:                                                                  # struck out: everything written before
            since = floor(m.bar) - floor(m.bar - gone / 4)
            kept = np.where((ROW < since) | (ROW == since) & (S > half), 1.0, .0)
            struck = ink * (1 - kept)
            shine(c, struck * exp(-gone / .5) * .8, RED)
            line = (S < gone * 3) * (S > gone * 1.2 - .4) * (ROW <= since + 1) * (ROW >= since)
            shine(c, line * exp(-gone / .5), RED)
        near = np.exp(-np.clip(x - S, 0, 1) * 3) * (ROW == 0) * (x < .92)
        shine(c, ink * kept * (.4 + .6 * near), LAMP * .6 + RED * .3 * q.u + PAPER * .25)
        shine(c, (ROW == 0) * (np.abs(S - x) < .012) * .7, PAPER)
    if "triangle" in r.want:
        shine(r.triangle, SEAL * (.04 + .25 * m.hit("wub", .6)), RED)
        shine(r.triangle, (TRI_SIDE == 0) * clapped(m, .3) * .5, RED)
    lamp(r, .4 + .3 * min(1, m.hit("vocal", .45)), False)


# ── bars 57..65: the build, a sheet of stamps, and the void ───────────────────────────
ORDER = np.array([0, 3, 1, 2, 4, 7, 5, 6, 8, 11, 9, 10, 12, 15, 13, 14])      # from the booth over the crowd to the back, outside in


def sheet(q, m, r):
    """No riser in this song: it builds by counting, and so do we. Sixteen quarters stick sixteen stamps to the ceiling. Sixteen
    eighths cancel each of them: the room goes from amber to red. Then sixteenths run over it, and in the last two beats it is hit whole."""
    step = q.beat if q.beat < 16 else (q.beat - 16) * 2 if q.beat < 24 else (q.beat - 24) * 4
    act, n = (0 if q.beat < 16 else 1 if q.beat < 24 else 2), int(step)
    ago = (step - n) * (BEAT, BEAT / 2, BEAT / 4)[act]
    last = act == 2 and n >= 16
    if last:                                                                          # here the drums break up: exactly their rhythm
        r.strobe, ago = True, m.last("snare", .5)[1]
    if "ceiling" in r.want:
        c = r.ceiling
        for k in range(16):
            i = ORDER[k]
            row, u = i // 4 * 2 + .5, (i % 4 - 1.5) * .5
            age = (n - k) if act < 2 else (n - k) % 16
            here = age == 0
            mine = PAPER if (i + i // 4) % 2 else LAMP
            franked = act == 2 or act == 1 and age >= 0
            colour = RED if franked else mine
            if act == 0 and age < 0:
                continue
            hit = 1.0 if last else float(here)
            keep = (.30, .42, .50)[act] + (.15 * m.pulse(.4) if act else 0)
            stamp(c, row, u, ago if hit else 9, colour, w=.21, h=.5, keep=keep, cool=.10, force=hit)
            if here and act == 2 and not last:
                stamp(c, 7 - row, -u, ago, WHITE, w=.21, h=.5, keep=.0, cool=.06)
        if last:
            c *= .25 + .75 * exp(-ago / .05)
    if "triangle" in r.want:
        full = min(1.0, (q.beat + 1) / 31)
        t = r.triangle
        shine(t, (FOLD < full) * (.15 + .25 * full + (.3, .05, 0)[act] * exp(-ago / .08)), PAPER * (1 - full * .5) + RED * full * .5)
        shine(t, (np.abs(FOLD - full) < .02) * .8, WHITE)
        words_on_flap(t, m, WHITE)
        if last:
            lay(t, np.full(TRI, exp(-ago / .05)), WHITE)
    lit = min(4, 1 + int(q.bar / 2)) if q.bar < 6 else 4
    wall(r, 0, "oooooooo" if act == 0 else "bbbbrrrr")
    r.heads.dim[[11, 8, 10, 9][:lit]] = .25 + .7 * exp(-(q.beat % 1) / .3)
    address(r, 0, "wwwwwwww")                                                         # dark: over the booth the screen counts


def falling(q, m, r):
    """THE VOID. Five beats without a floor. The room is black and one letter falls through it, out of the flap, swinging from side
    to side like paper does, over everybody to the back wall. The voice makes it flare. For the last moment there is nothing."""
    x = q.beat / 5
    row = -.6 + 7.4 * x ** 1.15
    sung = min(1.0, m.hit("vocal", .22))
    if x < .955:
        letter(r.ceiling, row, .62 * sin(x * 13) * (1 - .5 * x), .42, .42, .45 + .55 * sung, x * 3)
        shine(r.triangle, SEAL * exp(-q.beat * .8) + (np.abs(FOLD - .333 - .667 * x * 4) < .05) * (x < .25), PAPER)
    address(r, 0, "wwwwwwww")
    wall(r, 0, "wwwwwwww")


# ── bars 65.4..81: drop 2, angry mail ─────────────────────────────────────────────────

def burst(q, m, r):
    """DROP 2. The biggest step in the song, on beat 4: the whole room at once, white, and again on the one with the crash.
    Between them it tears itself up in flashes. This is the only time everything is on together."""
    b = q.beat
    r.strobe = b < 4
    s = b * 4
    flash = exp(-(s % 1) / .3)
    storm(q, m, r)
    if b < 1:
        n = int(s)
        rows = ALL if n == 0 else ((ROW + n) % 2 == 0) * LINE
        lay(r.ceiling, ALL, BLACK)
        lay(r.ceiling, rows * (exp(-b * 1.2) if n == 0 else flash), WHITE)
        lay(r.triangle, np.full(TRI, 1.0 if n == 0 else flash), WHITE)
        wall(r, 1, "wwwwwwww")
        address(r, 1 if n == 0 else 0, "wwwwwwww")
    else:
        lay(r.ceiling, exp(-(b - 1) * 1.1) * ALL, WHITE)
        lay(r.triangle, np.full(TRI, exp(-(b - 1) * .9)), WHITE)
        wall(r, exp(-(b - 1) * .5), "wwwwwwww")
        address(r, exp(-(b - 1) * 2.8), "wwwwwwww")               # they strike with the crash and leave the letters to the screen
        r.heads.strobe[:] = .4


def flying(c, n, ago, way, seed=0):
    """One letter of many: thrown from one end of the room to the other in a second and a half."""
    u = CHANCE[seed, n % 512] * 1.5 - .75
    row = -.6 + ago * 5.8
    letter(c, row if way > 0 else 7 - row, u + .1 * sin(ago * 7 + n), .17, .3, 1.0 - .35 * ago, ago * 1.1)


def storm(q, m, r):
    """Bars 66..71: a storm of letters. Every kick throws three from the booth, every clap throws one back and stamps the room.
    Underneath, the blue ground beats with the bass."""
    if in_the_air(r, m):
        return
    if "ceiling" in r.want:
        c = r.ceiling
        shine(c, (.34 + .66 * m.pulse(.6)) * (.45 + .55 * np.exp(-np.abs(ROW - (m.beat % 4) * 2) / 1.5)) * LINE, BLUE)
        for n, ago, v in zip(*m.recent("kick", 1.3)):
            if v > .4:
                for j in range(3):
                    flying(c, n * 3 + j, ago - j * .07, 1, j)
        for n, ago, v in zip(*clap(m, 1.2)):
            flying(c, n, ago, -1, 3)
            stamp(c, 3.2, 0, ago, RED, w=.42, h=1.3, cool=.2, force=v)
        slam(c, m)
    if "triangle" in r.want:
        lay(r.triangle, np.full(TRI, .3 + .5 * m.hit("kick", .3, .5)), BLUE)
        lay(r.triangle, (TRI_SIDE == 0) * clapped(m, .3), RED)
        glints(r.triangle, m, WHITE)
        words_on_flap(r.triangle, m, WHITE)
    post(r, m)


def franking(q, m, r):
    """Bars 72..75: the franking machine. No letters, only weight: each kick prints one half of the room, blue or red, which stays
    until the next kick takes the other, and the clap comes down on the seam between them."""
    if in_the_air(r, m):
        return
    if "ceiling" in r.want:
        c = r.ceiling
        ribs = np.where(DOT % 25 < 22, 1.0, .0)
        n, ago, _ = m.last("kick", .4)
        half = (U < 0) if n % 2 else (U >= 0)
        lay(c, half * ribs * (np.abs(ROW - 3.5) < 1 + 30 * ago) * (.4 + .6 * exp(-ago / .35)), (BLUE if n % 2 else RED) + WHITE * .6 * exp(-ago / .06))
        shine(c, (A > .93) * (.15 + .6 * m.pulse(.4)) * ALL, np.where(U[:, None] < 0, BLUE, RED))
        for n, ago, v in zip(*clap(m, 1.0)):
            stamp(c, 3.5, 0, ago, PAPER * .8, w=.3, h=4, cool=.22, force=v)
        slam(c, m)
    if "triangle" in r.want:
        n, ago, v = m.last("kick", .4)
        shine(r.triangle, (LEFT if n % 2 else ~LEFT) * (.35 + .65 * v * exp(-ago / .3)), BLUE if n % 2 else RED)
        lay(r.triangle, SEAL * (clapped(m, .2) > .3), WHITE)
        words_on_flap(r.triangle, m, WHITE)
    post(r, m)


def rolling(q, m, r):
    """Bars 76..78: the whole ceiling is one airmail border, red, white and blue, and it rolls over the crowd on every kick. With every
    bar it turns round and changes from red to blue. Then the sub comes back late, off the grid, and so do we."""
    if in_the_air(r, m):
        return
    if "ceiling" in r.want:
        c = r.ceiling
        blue = int(m.bar) % 2
        x = (U * 1.1 * (1 if blue else -1) + ROW * .3 - kicks(m) / 3 - m.beat * .125) % 1
        main, other = (BLUE, RED) if blue else (RED, BLUE)
        lay(c, (x < .66) * throb(m), main)
        lay(c, ((x > .72) & (x < .77) | (x > .93) & (x < .98)) * (.3 + .7 * m.hit("lead", .2)), WHITE)
        lay(c, ((x > .80) & (x < .90)) * throb(m), other)
        for n, ago, v in zip(*clap(m, .8)):
            stamp(c, 3.5, .5 if n % 2 else -.5, ago, WHITE * .8, w=.3, h=1.6, cool=.12, force=v)
        slam(c, m)
    if "triangle" in r.want:
        stripes(r.triangle, TRI_RING * 6 + kicks(m) / 3 + m.beat * .125, .5 + .4 * m.hit("kick", .3, .5), .3)
        words_on_flap(r.triangle, m, WHITE)
        flare(r.triangle, m)
    post(r, m)


def jamming(q, m, r):
    """Bars 79..80: the machine jams. One letter is stuck over the crowd and jerks on the eighths, and with every beat it is bigger,
    until the whole room is that one blue letter."""
    x = floor(q.beat * 2) / (q.bars * 8 - 1)
    jerk = m.pulse(.4)                                             # it jumps on eighths, but it only flares on the beat
    if "ceiling" in r.want:
        c = r.ceiling
        w, h = .36 + .64 * x, .5 + 3.3 * x ** 1.2
        lay(c, box(3.5, 0, h + .8, w + .1), BLACK)
        letter(c, 3.5 + (.5 if int(q.beat * 2) % 2 else -.5) * (1 - x), .1 * jerk * (1 - x) * (1 if int(q.beat) % 2 else -1), w, h, .45 + .55 * jerk, 0, BLUE)
        for n, ago, v in zip(*clap(m, .8)):
            stamp(c, 3.5, .5 if n % 2 else -.5, ago, RED, w=.3, h=1.6, cool=.2, force=v)
        slam(c, m)
    if "triangle" in r.want:
        shine(r.triangle, (FOLD < .3 + .7 * x) * (.45 + .4 * jerk), BLUE)
        words_on_flap(r.triangle, m, WHITE)
    post(r, m)


def envelope(c, light, open_=0.0):
    """One envelope as large as the ceiling: its outline, and the flap as a V whose tip hangs over the crowd."""
    outline = (A > .965) | (ROW == 0) | (ROW == 7)
    flap = np.abs(A - (1 - ROW / 5)) < .06
    lay(c, (outline | flap & (ROW < 5.5)) * (np.abs(U - RIP) > open_ * .3) * light, WHITE)


def frozen(q, m, r):
    """THE KILL BAR. The sub is cut on the one and everything stands still: a huge white envelope over the crowd, the flap over the
    booth. Only the voice moves it. On the third beat a crack runs through it."""
    sung = min(1.0, m.hit("vocal", .25) + .5 * m.hit("lead", .2))
    crack = float(ease((q.beat - 2) / 1))
    envelope(r.ceiling, .45 + .55 * sung, crack * .6)
    shine(r.ceiling, (np.abs(U - RIP) < .012 + .10 * crack) * (ROW > 7 - 8 * crack) * (crack > 0) * (1 - .3 * crack), RED)
    lay(r.triangle, np.full(TRI, .6 + .4 * sung), WHITE)
    wall(r, .5, "wwwwwwww")
    address(r, 0, "wwwwwwww")


# ── bars 81.4..97: drop 2B, torn, scattered, burned ───────────────────────────────────

def torn(q, m, r):
    """Bars 82..88: it is ripped down the middle, red to the left, blue to the right. Each kick pulls the halves apart, they swing
    back, and their stripes run in opposite directions. The clap is the sound of the tear: the edges flare white."""
    if in_the_air(r, m):
        return
    if "ceiling" in r.want:
        c = r.ceiling
        gap = .05 + .28 * m.hit("kick", .35, .5) + .10 * min(1, q.u)
        d = U - RIP
        left, right = d < -gap, d > gap
        k = kicks(m) / 3
        lay(c, left * ((ROW * .25 + U * .8 + k) % 1 < .84) * throb(m, .45), RED)
        lay(c, right * ((ROW * .25 - U * .8 - k) % 1 < .84) * throb(m, .45), BLUE)
        rip = np.abs(np.abs(d) - gap - .025) < .03 + .22 * clapped(m, .07)
        lay(c, rip * (.45 + .55 * clapped(m, .3)), WHITE)
        for n, ago, v in zip(*clap(m, .9)):                                          # shreds fly off the edge
            for j in range(3):
                a = CHANCE[j, n * 5 % 512]
                lay(c, box(a * 7, (.2 + ago * 1.4) * (1 if j % 2 else -1), .3, .05) * exp(-ago / .4) * v, WHITE)
        slam(c, m)
    if "triangle" in r.want:
        g = .04 + .2 * m.hit("kick", .3, .5)
        side = np.where(LEFT[:, None], RED, BLUE)
        shine(r.triangle, (np.abs(ACROSS) > g) * (.45 + .4 * m.hit("kick", .3, .5)), side)
        lay(r.triangle, (np.abs(np.abs(ACROSS) - g) < .03) * (.4 + .6 * clapped(m, .3)), WHITE)
        words_on_flap(r.triangle, m, WHITE)
        flare(r.triangle, m)
    post(r, m)


def scraps(q, m, r):
    """Bars 89..91: only the top of the sound opens here, so only the top of the light does: a snow of white paper, falling through
    the torn halves. The bass goes on below it, nearly dark."""
    if in_the_air(r, m):
        return
    r.strobe = q.beat < 3
    lift = exp(-q.beat / 1.5)
    if "ceiling" in r.want:
        c = r.ceiling
        d = U - RIP
        g = .05 + .35 * m.pulse(.4)
        shine(c, (d < -.5) * g, RED)
        shine(c, (d > .5) * g, BLUE)
        fall = (BITS[0] + m.beat * (.35 + .4 * BITS[1])) % 1                         # each scrap turns at its own pace
        snow = np.clip(1 - fall / .22, 0, 1) * (BITS[2] < .55 + .45 * lift)
        lay(c, snow * (.65 + .35 * m.hit("snare", .1)), SNOW)
        for n, ago, v in zip(*clap(m, .8)):
            stamp(c, 3.5, .5 if n % 2 else -.5, ago, RED, w=.3, h=1.0, cool=.2, force=v)
        if q.beat < 2:
            lay(c, exp(-q.beat * 2.5) * ALL, WHITE)
    if "triangle" in r.want:
        i = (TRI_RING * 1014 // 13).astype(int) % 512
        tw = (CHANCE[0, i] + m.beat * (.4 + .5 * CHANCE[1, i])) % 1 < .25
        shine(r.triangle, .1 + .4 * m.hit("kick", .3, .5) * np.ones(TRI), np.where(LEFT[:, None], RED, BLUE))
        lay(r.triangle, tw * .9, SNOW)
    post(r, m)


def flames(m, t):
    """0..1: fire that climbs along the strips."""
    n = np.sin(U * 9 + ROW * 2.1 + t * 5.3) + np.sin(U * 21 - ROW * 4.7 - t * 8.1) + np.sin(U * 5 + ROW * 1.3 - t * 3.7)
    return np.clip(.5 + n / 4, 0, 1)


def burning(q, m, r):
    """Bars 92..94: somebody puts a match to it. The fire starts at the back where the letter fell and eats its way to the booth,
    line by line; behind it only embers. Kicks feed it, claps throw sparks. The amber of the first bars, gone wrong."""
    if in_the_air(r, m, FIRE):
        return
    front = 7.8 - 8.2 * ease(q.u * 1.05)
    if "ceiling" in r.want:
        c, f = r.ceiling, flames(m, m.pos)
        d = ROW - front + (f - .5) * 1.4
        paper = np.clip(-d, 0, 1)
        k = kicks(m) / 4
        red, blue = airmail(U * 1.5 + ROW * .25 + k)
        lay(c, paper * red * throb(m), RED)
        lay(c, paper * blue * throb(m), BLUE)
        fire = np.exp(-np.maximum(d, 0) / (1.2 + 1.8 * m.hit("kick", .3, .5))) * (d > -.3)
        heat = fire * (.35 + .65 * f)
        lay(c, np.clip(heat * 1.6, 0, 1), FIRE)
        lay(c, np.clip(heat * 2.2 - 1.2, 0, 1), PAPER)
        shine(c, (d > .5) * f ** 3 * (.12 + .25 * m.pulse(.5)), RED)
        for _, ago, v in zip(*clap(m, .8)):
            spark = (np.abs(ROW - front + ago * 7) < .8) * (BITS[1] > .55) * v * exp(-ago / .3)
            lay(c, spark, WHITE)
            lay(c, (ago < .05) * (np.abs(ROW - front) < .6) * LINE, WHITE)
        slam(c, m)
    if "triangle" in r.want:
        climb = TRI_TIP * 1.2 - q.u * 1.3 - .3 * m.hit("kick", .25, .5) + .15 * np.sin(TRI_RING * 80 + m.pos * 9)
        shine(r.triangle, np.clip(-climb * 4, 0, 1) * .7 + .05, FIRE)
        words_on_flap(r.triangle, m, PAPER)
    post(r, m)


def last_stand(q, m, r):
    """Bars 95 and 96: everything the letter was, at once, for six beats: stripes, stamps, fire. The sub returns off the grid. Then
    it is cut twice, with one tick on beat 4 in between, and only the letter is left, coming down."""
    if in_the_air(r, m):
        return
    b = q.beat
    if m.pos > 159.4:                                                                # the tick
        letter(r.ceiling, 3, 0, .5, 1.4)
        lay(r.triangle, np.full(TRI, 1.0), WHITE)
        return wall(r, 1, "wwwwwwww")
    r.strobe = True
    n = int(m.beat * 4)
    flash = exp(-(m.beat * 4 % 1) / .35)
    if "ceiling" in r.want:
        c = r.ceiling
        x = (U * 1.1 + ROW * .3 - m.beat * .5) % 1
        lay(c, (x < .8) * (.6 + .4 * m.pulse(.5)), BLUE if int(m.beat) % 2 else RED)             # the room is red, is blue, is red
        lay(c, ((ROW + n) % 2 == 0) * flash * (.25 + .75 * min(1, b / 5)) * LINE, WHITE)
        lay(c, clapped(m, .12) * LINE * (A < .6) * ALL, WHITE)
        slam(c, m)
    if "triangle" in r.want:
        stripes(r.triangle, TRI_RING * 6 - m.beat, .8)
        lay(r.triangle, (TRI_SIDE == n % 3) * flash, WHITE)
    wall(r, 1, "rrbbrrbb")
    fan(r, .3 + .7 * exp(-(b % 1) / .4), "rwbwrwbw")


# ── bars 97..116: the outro, put together again and signed ────────────────────────────
APART = c3(.62, -.45, .30, -.66, .52, -.25, .70, -.58)[:, None]


def pieces(c, m, near, light, edge):
    """The letter in eight pieces, one on every strip. near: 0 scattered .. 1 one page."""
    u = U - APART * (1 - near)
    mine = np.abs(u) < .34
    lay(c, mine * light, PAPER * .35 + LAMP * .65)
    red, blue = airmail(u * 12.5 + .1)
    rim = mine & (np.abs(u) > .22)
    lay(c, rim * red * edge, RED * .8)
    lay(c, rim * blue * edge, BLUE * .8)


def mending(q, m, r):
    """Bars 97..108: after the fire. Embers breathe with the bass, and on every strip lies a piece of the letter. With each clap the
    pieces slide a little closer; after twelve bars they are one page again, with its airmail edge. The voice is amber once more."""
    if in_the_air(r, m, LAMP):
        return
    _, ago, _ = clap(m, 2.0)
    done = (q.bar - .5) / 11.2
    whole = floor(max(0, q.bar + .5))                                                 # one step on each beat three
    near = float(ease((whole - 1 + ease(ago[-1] / .25 if len(ago) and (q.bar + .5) % 1 < .9 else 1)) / 11.5)) if whole else 0.0
    if "ceiling" in r.want:
        c = r.ceiling
        f = flames(m, m.pos * .35)
        shine(c, f ** 3 * (.08 + .40 * m.pulse(.7) + .5 * m.hit("kick", .25, .4)) * (1 - .6 * q.u), LAMP * .7 + FIRE * .3)
        pieces(c, m, near, .30 + .30 * m.pulse(.5), .2 + .8 * q.u)
        bar, x = floor(m.bar), m.bar % 1
        shine(c, (ROW == 0) * _ink(m.tune)[bar] * (S < x) * np.exp(-np.clip(x - S, 0, 1) * 2), PAPER)
        for k, a, v in zip(*m.recent("snare", .35)):                                 # hats: ash in the air
            shine(c, box(CHANCE[2, k % 512] * 7, CHANCE[3, k % 512] * 1.9 - .95, .3, .02) * exp(-a / .12) * (.3 + v), LAMP)
        for k, a, v in zip(*clap(m, .9)):
            lay(c, (np.abs(U - APART * (1 - near)) < .34) * exp(-a / .18) * .8, PAPER)
        slam(c, m, PAPER)
    if "triangle" in r.want:
        shine(r.triangle, (.05 + .2 * m.pulse(.7)) * (1 - FOLD * .6), FIRE)
        shine(r.triangle, np.clip(1 - np.abs(FOLD - (1 - done)) / .04, 0, 1) * .5 * (.4 + .6 * m.pulse(.5)), PAPER)
        glints(r.triangle, m, PAPER, .7)
        words_on_flap(r.triangle, m, PAPER, .8, .8)
    lamp(r, .35 + .35 * clapped(m, .3))


def delivered(q, m, r):
    """Bars 109..112: the last time the sub comes in, and the envelope is whole: lamplight on paper from wall to wall, the airmail border
    round it moving on with the kick. The last hit of the song is a red stamp in the middle of it, and that is what stays."""
    end = m.pos - 185.3503
    if "ceiling" in r.want:
        c = r.ceiling
        left = exp(-end / .5) if end > 0 else 1.0
        inside = (A < .80) & (ROW > .5)
        lay(c, inside * left, LAMP * (.30 + .40 * m.pulse(.6)))
        red, blue = airmail(U * 3 + ROW * .5 - kicks(m) / 4)
        rim = ~inside * left * (.25 + .5 * m.pulse(.6))
        lay(c, rim * red, RED)
        lay(c, rim * blue, BLUE * .5)
        if end < 0:
            for n, ago, v in zip(*clap(m, 1.2)):
                stamp(c, 2 + 3 * (n % 2), .4 if n % 3 else -.4, ago, LAMP, w=.2, h=.9, cool=.4, force=v)
            slam(c, m, PAPER)
        else:
            stamp(c, 3, 0, end, RED, w=.26, h=1.4, keep=.7 * exp(-max(0, end - .5) / .5), cool=.6)
    if "triangle" in r.want:
        left = exp(-max(0, end) / .4)
        stripes(r.triangle, TRI_RING * 9 - kicks(m) / 4, left * (.15 + .35 * m.pulse(.5)), .15)
        glints(r.triangle, m, PAPER)
        lay(r.triangle, SEAL, RED * (.7 if end > 0 else .4 + .4 * m.pulse(.5)))
    b, _, _, colours = landed(m)
    fan(r, .8 * exp(-b * .3) if end < 0 else 0, colours)
    wall(r, .25 + .5 * clapped(m, .25) if end < 0 else 0, "oooooooo")


def signing(q, m, r):
    """The tail: the last three notes of the voice are the signature, one line over the booth. The seal, and the lamp of the first bar.
    It goes out with the last sound."""
    left = float(np.clip((190.0 - m.pos) / 3.2, 0, 1)) ** 1.5
    shine(r.ceiling, ((ROW == 0) + (ROW == 1) * .5) * _ink(m.tune)[113] * (S < q.bar) * left, PAPER * .5 + LAMP * .5)
    shine(r.ceiling, (ROW == 0) * (np.abs(S - q.bar) < .012) * .8, PAPER)
    shine(r.triangle, SEAL * .6 * left, RED)
    lamp(r, .5 * left)


SCENES = [
    # bar            scene          what the song does                                  what the room does
    (-1, writing),              # intro, no sub, a voice and a few stabs         written line by line, amber, one lamp
    (9, stamping),              # verse, sub enters, one clap a bar              an envelope; one stamp a bar
    (16, sealing),              # no clap, sub out on beat 3                     it closes; the red seal alone
    (at(27.1029), opened),      # DROP 1: sub on beat 4, kick on the one         bursts over the booth, reaches the back on the one
    (18, delivery),             #                                                blue, one letter handed to the back
    (20.75, crossing),          # hole at 23.5                                   two letters, out and home
    (at(38.6911), postmark),    # hole at 27.5                                   red, wavy lines and round postmarks
    (at(45.3115), sorting),     # holes at 31.5 and 32.5                         pigeonholes, a letter for every lead note
    (at(54.0013), night_mail),  # breakdown: voice over hats and a soft sub      deep blue rails, one amber window
    (at(67.2422), returned),    # DROP 1B, darker                                red arrows back to the booth, crossed out
    (at(80.4926), rewriting),   # breakdown 2, the melody of the intro           written again, struck out on each clap
    (57, sheet),                # build: quarters, eighths, sixteenths           16 stamps, 16 cancelled, the sheet is hit
    (at(106.1563), falling),    # VOID, five beats                               one letter falls through the dark
    (at(108.2076), burst),      # DROP 2: sub on beat 4, crash on the one        everything, twice
    (66.75, storm),             # hole at 71.5                                   letters everywhere
    (at(118.1390), franking),   # hole at 75.5                                   half rooms in red and blue
    (at(124.7595), rolling),    # hole at 78.8, off the grid                     one airmail border as large as the ceiling
    (at(130.0155), jamming),    #                                                a letter stuck, bigger with every beat
    (at(133.4617), frozen),     # KILL BAR                                       a huge envelope, still; it cracks
    (at(134.6615), torn),       # DROP 2B, holes at 82.8 and 87.5                ripped in two
    (89, scraps),               # the top opens, hole at 91.5                    a snow of paper
    (at(151.2423), burning),    # hole at 94.8, off the grid                     fire from the back to the booth
    (at(156.5003), last_stand),  # sub cut twice before 97                       all of it, six beats
    (at(159.9325), mending),    # outro, half time, holes at 104.5 and 108.5     pieces slide together
    (at(179.7939), delivered),  # the last re-entry; last hit at 112.4           the envelope, whole; a red stamp
    (113, signing),             # the voice alone, fading                        a signature, the seal, the lamp goes out
]


# ── the LED screen over the booth: its pictures are in postman_screen.py ──────────────
SCREEN = True


def with_screen(scene):
    @wraps(scene)
    def both(q, m, r):
        scene(q, m, r)
        if "screen" in r.want:
            from .postman_screen import picture
            picture(m, r)
    return both


SCENES = [(bar, with_screen(scene)) for bar, scene in SCENES]
