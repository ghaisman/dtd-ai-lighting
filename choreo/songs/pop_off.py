"""GRiZ x Levity, "Pop Off": brass and velvet, the inside of the instruments.

The room is as close to the instruments as one can get: so close that there is nothing but material and light. Horns are polished brass that mirrors
lamps racing along it, the bass is a speaker in blue lacquer that is struck, the snare tears a slit into it all, and it is molten in there; the voice is a ribbon of vermilion silk. That is
what the LED screen shows (pop_off_screen.py), and the ceiling is the same metal over everybody's heads: eight ribs from wall to wall on which the light stands in folds.

How it moves is popping, which is a dance: a muscle is hit on the beat and lets go again, locks, sends a wave through, freezes. Nothing here fades and nothing
drifts: light contracts, springs open, stands still, or goes through the room as a wave, and it does so on the kick, the snare, the chord and the syllable.

Three colours. COBALT is the machine: the kick and the sub. VERMILION is the heat: the snare and the voice.
BRASS is the funk: the horns, the edges, the glints. White is only what a blow does to them.

THE SCORE, as the listening desk hears it (places are bar:beat, the first beat is 1, .5 an eighth, .25 a sixteenth; a bar is 1.69 s)

    pad stabs     1-8, on one and three, each dies in 0.6 s and leaves a hole. From 4 on they run together, a line climbs from C#4 to D9 (6:1.75, 4.3 s)
    the kick      drop 1: 1 2.5 4 | 1.5 2 4.5. Drops 2, 2b, 3: 1 4 | 2, and with the snare on three of every bar that makes five steps in two bars
    the body      THE sound of this song: bass and horns are one block that ducks for a tenth of a second under every drum and then stands like a
                  wall until the next one cuts it off. Hit, spring, hold: no light here holds longer or shorter than this sound
    long holds    4 to the next 2: nearly two beats. There is time for a wave in it. 51 and 59 hold for six beats, 93 for four
    horns         a riff of four short chords, 27 31 35 39: 1.25 1.5 2 2.5, answered 34 38: 3.5 4 4.5. Alone in the dark 25:1.5 to 26:2, where the last one dives (E5 to F#3)
    four falls    26:3 3.5 4 4.5, how drop 2 really begins, half a bar early: each stab falls. They come back as 98:3.25 3.5 4 4.5
    eighths       17-20: the bass as a machine, 8 to the bar, up a third in 19. 94: eight steps that fall and climb again. 105-108: the body is cut in eighths
    drum rolls    20:3, 21-23 sixteenths under chopped vowels, 47-49 kicks in eighths, 50 in sixteenths, 83-90 snares 1 1.75 2 2.5 3 3.75 4 4.5, 89 and 95 all sixteen
    falling bass  42:4.5 to 43:3.5 (E3 to F1), 47:1.25 to 4, 66:4.5 to 70, 91:1 (and everything goes down with it)
    the voice     raps 8:3 to 17:3; chops on every beat 21 22 43-46; alone in the dark at 12:3 24 46:3 50:3 52:3 60:3 92:3 96 104:3.5 112:3. Long notes 70 74 78 82
    chords        69:1 69:4 71:1 73:1 73:4, the only thing that moves in the breakdown
    clicks        75-82 on every beat, with a double at 1.75 and 2.5 from 80 on
    what is new   when a loop comes back: 97-104 is 27-34 with a voice that falls through it (97:2), a line that jumps up (97:3.25, 102:3.5) and dives (101:3.25, 103:2.75)
    black         the stops between the stabs of 1-3, 24:4 to 4.5, 42.9 s to the drop, 46:3.8, 50:4.6, 91 (2:32) and 96 (2:40.6) but for what the voice says

THE SHOW
    1-8 a curtain of blue velvet in the dark, one fold after the other gets light  |  9-16 drop 1: it is thrown open; the ribbon, and brass behind it  |  17-20 the valves,
    one strip at a time  |  25 the horns alone, one bell a chord
    26:3 drop 2: the kick strikes the blue cone, the snare tears it open and it burns in there; the next kick slams it shut  |  43 slides: chevrons overhead
    51 drop 2b: an iris of brass around the crowd, that shuts and springs open  |  67 the wave through the cloth  |  75 a lamp a click, until one big instrument stands there
    83 all valves  |  91 the curtain falls  |  93 a sun of brass  |  96 black, and the voice in it  |  97 drop 3: a wall of plates, blue and red, that a wave turns over, from
    the screen through all eight strips; then everything between mirrors; then cut in half; then all of it at once  |  113 the curtain closes, and the last light is where the first one was
"""
from __future__ import annotations

import re
from math import cos, exp, pi
from typing import NamedTuple

import numpy as np

from ..room import BOOTH, LEDS, MID, STRIPS, TRI, TRI_ON, TRI_SIDE, TRI_X, U, Z
from .show import Room, Scene
from .tune import Tune

ABOUT = "Brass and velvet, seen from inside the instruments: every kick strikes the metal, every snare tears it open, and the voice is a ribbon of silk that locks into a new shape with every syllable."
SCREEN = True                                              # the instruments themselves: pop_off_screen.py
T = Tune("pop_off")
BAR, BEAT = T.bar_s, T.beat_s

# ── three colours and a flash ─────────────────────────────────────────────────────────────
c3 = lambda *x: np.array(x, np.float32)  # noqa: E731
COBALT, VERMILION, BRASS, WHITE = c3(0, .07, 1), c3(1, .085, .008), c3(1, .47, .06), c3(1, .92, .78)
SHEEN = c3(.05, .34, 1)                                    # cobalt where it is hit
HOT = {"b": c3(.20, .48, 1), "r": c3(1, .55, .13), "g": WHITE, "w": WHITE}                    # and what a blow adds: never pink
INK = {"b": COBALT, "r": VERMILION, "g": BRASS, "w": WHITE}
EDGE = {"b": SHEEN, "r": BRASS, "g": WHITE, "w": WHITE}    # where it catches the light
WHEEL = {"b": "blue", "r": "red", "g": "yellow", "w": "white"}

# ── places. Left and right are the crowd's, who face the booth: -1 left .. 1 right ────────
ACROSS = U.astype(np.float32)                              # (8, 200)
ROWS = np.arange(STRIPS, dtype=np.float32)[:, None]        # 0 at the booth .. 7 at the back
TRI_U = np.clip((TRI_X + .1) / 1.22, -1, 1).astype(np.float32)
SIDES = [(TRI_SIDE == k).astype(np.float32) for k in (2, 0, 1)]      # three tubes: left, over the booth, right (seen by the crowd)
_LONG = np.array([2.44, 2.44, 2.42], np.float32)[TRI_SIDE]
CORNER = np.exp(-(np.minimum(TRI_ON, 1 - TRI_ON) * _LONG / .16) ** 2).astype(np.float32)      # and three corners
AZ = np.linspace(-64, 64, 8)                               # the eight booth heads stand still, in a half circle on the walls around the crowd
WALL = [(x, 2.43, -.3) for x in (2.2, .85, -.85, -2.2)]    # the four in the middle: on the wall behind the booth, beside the screen
CIRCLE = [0, 1, 2, 3, 4, 5, 6, 7, 11, 10, 9, 8]            # all twelve, once around the room


# ── time ──────────────────────────────────────────────────────────────────────────────────
def places(text):
    """Seconds of "bar bar: beat beat | bar: beat"."""
    out = []
    for part in text.replace("\n", "|").split("|"):
        if ":" in part:
            bars, beats = part.split(":")
            out += [T.time(int(b), float(x)) for b in bars.split() for x in beats.split()]
    return np.array(sorted(out))


def since(times, pos):
    """(number, seconds ago) of the latest of these, (-1, 1000) before the first."""
    i = int(np.searchsorted(times, pos + 1e-4, "right")) - 1
    return (i, pos - times[i]) if i >= 0 else (-1, 1e3)


def ease(x, a=0.0, b=1.0):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def snap(x, k=3.0):
    return 1 - (1 - min(1.0, max(0.0, x))) ** k


def fade(age, tau):
    return exp(-age / tau) if age >= 0 else 0.0


def pop(age):
    """How big something is after a hit: contracted at once, open again after a tenth of a second, a little too far, and still."""
    return 1 - .40 * exp(-age / .075) * cos(age * 15) if 0 <= age < .6 else 1.0


HORNS = places("25: 1.5 2 2.5 3 4.5 | 26: 1 1.5 2 | 27 35 39: 1.25 1.5 2 2.5 | 31: 1.25 1.5 2 2.5 | 34 38: 3.5 4 4.5 | 113: 1 2 3 4 | 114: 1")
FALLS = places("26: 3 3.5 4 4.5 | 98: 3.25 3.5 4 4.5")
CHORDS = places("67 69 71 73 75: 1 | 69 73 76 77: 4")
CHOPS = places("105 107: 1.25 1.5 2 2.5 3.25 3.5 4.25 4.5 | 106 108: 1 1.5 2.25 2.5")
STABS = places("1 2 3 4 5 6: 1 3 | 7: 1 3 4 | 8: 1 2")
CALL = places("8: 3 3.5 4 4.5")                            # four cuts through the voice, right before drop 1
SPOKEN, SPOKEN_FOR = T.lanes["vocal"][0], np.array(T.lengths["vocal"])


def said(m, near=1e9):
    """The latest syllable: (number, seconds ago, how long it is)."""
    i, ago = since(SPOKEN, m.pos)
    return (i, ago, float(SPOKEN_FOR[i])) if i >= 0 and ago < near else (-1, 1e3, 0.0)


def body(m):
    """The block of bass and horns, 0..1: how much light there is. It ducks under the drums by itself."""
    return min(1.0, max(m.level("bassline"), .85 * m.level("music")) * 1.25)


# ── the ribs ──────────────────────────────────────────────────────────────────────────────
# Light on fluted metal: it lies in ridges, and a form says how they run. (how much both halves are alike 0..1, ridges across, slant from strip to strip, bend toward booth and back wall,
# how wide the light on a ridge is 0..1, where the first ridge is). A name written backwards is the same form mirrored.
FORMS = {k: np.array(v, np.float32) for k, v in dict(
    rib=(1, 1.5, 0, 0, .42, 0), fan=(1, 1.9, .55, 0, .46, 0), naf=(1, 1.9, -.55, 0, .46, 0), slash=(0, 1.15, .62, 0, .44, .4), hsals=(0, 1.15, -.62, 0, .44, -.4),
    cup=(1, 1.35, 0, 2.2, .46, 0), puc=(1, 1.35, 0, -2.2, .46, 0), vee=(1, 1.1, .95, 0, .40, 0), eev=(1, 1.1, -.95, 0, .40, 0), band=(1, .25, 1.35, 0, .42, .5), dnab=(1, .25, -1.35, 0, .42, .5),
    knot=(1, .95, 0, 0, .36, 0), tight=(1, 2.6, 0, .9, .44, 0), steep=(0, .7, 1.05, .6, .44, 0), peets=(0, .7, -1.05, .6, .44, 0), wide=(1, .6, .2, 1.2, .52, 0),
).items()}


def relief(mv, over=False):
    """(the light on the ribs, the glints on their crests) for the form of this moment. over: seen from the back wall, for the one who answers."""
    f = mv.p
    s = max(.3, mv.size())
    row = (3.5 - ROWS if over else ROWS - 3.5)
    x = (ACROSS * (1 - f[0]) + np.abs(ACROSS) * f[0]) / s
    c = np.cos(f[1] * pi * x + f[2] * row + f[3] * (row / 3.5) ** 2 + f[5])
    lit = np.clip((c - np.cos(pi * f[4])) / .22 + .5, 0, 1) * (.55 + .45 * np.clip(c, 0, 1)) * (np.abs(ACROSS) < s * 1.02)
    lit = lit * float(np.clip(.36 / max(.05, lit.mean()), .5, 1.7))              # every form gives the room about as much light as the next
    glint = np.clip((c - .93) / .05, 0, 1) * (lit > 0)
    if mv.wave is not None:                                 # the wave: a crest of light, from the crowd's left to the right
        w = np.exp(-(((ACROSS + 1) / 2 - mv.wave) / .13) ** 2)
        lit, glint = lit * (.72 + .5 * w), np.maximum(glint * .6, w * np.clip(lit * 1.5, 0, 1))
    return np.clip(lit, 0, 1).astype(np.float32), np.clip(glint, 0, 1).astype(np.float32)


# ── the choreography: whose it is (b the kick's, r the snare's, g the horns'), which form, ~ a wave goes through it while it stands, ! a big one ──
class Move(NamedTuple):
    i: int                  # which one, -1 before the first
    who: str
    age: float              # seconds since the hit
    long: float             # seconds until the next
    wave: float | None      # where the wave is
    big: bool
    p: np.ndarray           # the form now
    old: str                # whose it was before
    soft: float             # 1, or less where they come so fast that every one of them can't be a flash: then they only move

    def blow(self, tau):
        return self.soft * fade(self.age, tau)

    def size(self):
        return 1 + (pop(self.age) - 1) * (.35 + .65 * self.soft)


class Steps:
    def __init__(self, text):
        self.t, self.who, self.form, self.wave, self.big = [], [], [], [], []
        for line in text.strip().split("\n"):
            bar, *steps = line.split()
            for s in steps:
                at, who, form, wave, big = re.fullmatch(r"([\d.]+)([brgw])\.(\w+)(~?)(!?)", s).groups()
                self.t.append(T.time(int(bar), float(at)))
                self.who.append(who)
                self.form.append(FORMS[form])
                self.wave.append(bool(wave))
                self.big.append(bool(big))
        self.t = np.array(self.t)

    def at(self, pos, start="rib", tick=0.0) -> Move:
        i, age = since(self.t, pos)
        if i < 0:
            return Move(-1, "b", 1e3, 1e3, None, False, FORMS[start], "b", 1.0)
        long = float(self.t[i + 1] - self.t[i]) if i + 1 < len(self.t) else 2 * BAR
        a, b = self.form[i - 1] if i else FORMS[start], self.form[i]
        p = a + (b - a) * snap(age / .07)
        if tick:
            p = p + np.array([0, 0, 0, 0, 0, tick], np.float32)
        w = (age - .22) / max(.3, long - .30) if self.wave[i] and age > .22 else None
        return Move(i, self.who[i], age, long, w if w is not None and w < 1.15 else None, self.big[i], p, self.who[i - 1] if i else self.who[i],
                    1.0 if self.big[i] else (1, 1, 1, .85, .1, 0)[min(5, int(i + 1 - np.searchsorted(self.t, self.t[i] - 1)))])


def ticks(m):
    """On every hat the ridges jump a hand's breadth aside and stand again: this is called ticking."""
    i, ago, v = m.last("hat")
    return (.16 if i % 2 else -.16) if i >= 0 and ago < .6 else 0.0


SOLO = Steps("""
     9 1r.fan! 2.5r.slash 3r.knot 4r.hsals~
    10 1.5r.steep 2r.peets 3r.knot~ 4.5r.wide
    11 1r.band 2.5r.cup 3r.knot 4r.puc~
    12 1.5r.steep 2r.peets 3r.knot 4.5r.naf
    13 1r.fan 2.5r.tight 3r.knot 4r.dnab~
    14 1.5r.vee 2r.eev 2.5r.wide 3r.knot~
    15 1r.band 2.5r.slash 3r.knot 4r.hsals~
    16 1.5r.steep 2r.peets 3r.tight 3.5r.dnab 4r.cup 4.5r.puc
    17 1r.fan 3b.rib
    20 3r.steep 3.5r.peets 4r.steep 4.5r.peets
    21 1r.fan 2r.knot 3r.slash 4r.knot
    22 1r.band 2r.knot 3r.hsals 4r.knot
    23 1r.cup 2r.puc 3r.cup 4r.puc 4.5r.wide""")
BATTLE = Steps("""
    26 3b.fan! 3.5r.fan! 4b.fan! 4.5r.fan!
    27 1b.band! 3r.knot 4b.slash~
    28 2b.hsals 3r.slash~
    29 1b.cup 3r.wide 4b.steep~
    30 2b.peets 3r.steep~
    31 1b.tight 3r.fan 4b.puc
    32 1b.wide 2b.naf 3r.knot~
    33 1b.vee 3r.peets 4b.eev~
    34 2b.wide 3r.puc~
    35 1b.dnab! 3r.hsals 4b.cup~
    36 1b.wide 2b.puc 3r.fan~
    37 1b.steep 3r.peets 4b.slash~
    38 2b.hsals 3r.wide~
    39 1b.puc 3r.fan 4b.band~
    40 2b.naf 3r.steep~
    41 1b.fan 3r.knot 4b.tight~
    42 2b.dnab 3r.knot""")
CYPHER = Steps("""
    51 1g.fan!
    52 3r.knot
    53 1b.tight 3r.knot 4b.cup~
    54 2b.wide 3r.fan
    55 1b.naf 3r.steep 4b.tight~
    56 2b.slash 3r.peets
    57 1b.cup 3r.knot 4b.hsals~
    58 2b.wide 3r.tight
    59 1g.fan! 4g.slash 4.5g.hsals
    60 1g.slash 1.5g.hsals 2g.cup 3r.knot
    61 1b.tight 3r.knot 4b.puc~
    62 2b.naf 3r.fan
    63 1b.cup 3r.peets 4b.tight~
    64 2b.wide 3r.steep
    65 1b.slash 3r.band 4b.hsals~
    66 2b.fan 3r.knot""")
CLIMB = Steps("""
    75 1b.rib 2b.steep 3b.rib 4b.peets
    76 1b.slash 2b.hsals 3b.rib 4b.cup
    77 1b.puc 2b.tight 3b.puc 4b.dnab
    78 1b.rib 2b.band 3b.knot 4b.band~
    79 1b.slash 3b.hsals 4b.knot
    80 1b.steep 2b.peets 2.5b.knot 3b.cup 4b.puc
    81 1b.vee 2b.knot 2.5b.eev 3b.tight 4b.dnab
    82 1b.band 2b.fan 3b.knot 4b.fan~
    83 1r.cup 1.75r.puc 2r.cup 2.5r.puc 3r.steep 3.75r.peets 4r.steep 4.5r.peets
    84 1r.slash 1.75r.hsals 2r.slash 2.5r.hsals 3r.tight 3.75r.dnab 4r.tight 4.5r.dnab
    85 1r.cup 1.75r.puc 2r.cup 2.5r.puc 3r.steep 3.75r.peets 4r.steep 4.5r.peets
    86 1r.vee 1.75r.eev 2r.vee 2.5r.eev 3r.wide 3.5r.fan 4r.wide 4.25r.fan 4.5r.wide 4.75r.fan
    87 1r.cup 1.5r.puc 2r.cup 2.5r.puc 3r.slash 3.5r.hsals 4r.slash 4.5r.hsals
    88 1r.steep 1.5r.peets 2r.steep 2.5r.peets 3r.vee 3.5r.eev 4r.vee 4.5r.eev
    89 1r.cup 1.5r.puc 2r.cup 2.5r.puc 3r.cup 3.5r.puc 4r.cup 4.5r.puc
    90 1r.fan~""")
GOLDEN = Steps("""
    93 1g.fan~!
    94 1g.band 1.5g.puc 2g.wide 2.5g.steep 3g.peets 3.5g.puc 4g.cup 4.5g.vee
    95 1g.eev 2g.vee 3g.fan 4g.naf""")
CREW = Steps("""
    97 1b.fan! 3r.knot 4b.band~
    98 2b.cup 3r.wide 3.5g.slash 4g.hsals 4.5g.slash
    99 1b.steep! 3r.peets 4b.vee~
   100 2b.eev 3r.knot 3.5r.fan 4r.cup 4.5r.puc
   101 1b.fan! 3r.knot 4b.cup~
   102 2b.puc 3r.knot 3.5b.naf 4g.fan
   103 1b.band! 3r.wide 4b.tight~
   104 2b.dnab 3r.knot 3.25r.fan 3.75r.cup 4r.puc 4.5r.band
   105 1b.slash! 1.5b.hsals 2b.slash 2.5b.hsals 3r.knot 3.5r.fan 4b.cup 4.5b.puc
   106 1b.cup 1.5b.puc 2b.wide 2.5b.naf 3r.fan~
   107 1b.steep! 1.5b.peets 2b.steep 2.5b.peets 3r.knot 3.5r.fan 4b.vee 4.5b.eev
   108 1b.vee 1.5b.eev 2b.wide 2.5b.naf 3r.knot 3.5r.fan 4r.cup 4.5r.puc
   109 1b.fan! 1.75g.puc 2.25b.fan 2.75g.puc 3r.slash 4b.band~
   110 2b.hsals 3r.knot 3.5b.naf 4g.fan
   111 1b.band! 3r.knot 4b.fan~
   112 2b.naf 3r.fan
   113 1w.fan!""")



# ── light on the ceiling ──────────────────────────────────────────────────────────────────
def lay(r, mask, colour):
    """Paper on paper: where it is, what was there is gone. Added light would turn blue and brass into pink."""
    mask = np.broadcast_to(mask, (STRIPS, LEDS))[..., None]
    r.ceiling = r.ceiling * (1 - mask) + mask * colour


def metal(mask, glints, who, light, blow=0.0):
    """Lit: the ridges in their colour, the crests brighter, and hot for as long as a blow takes."""
    out = (mask * (1 - glints))[..., None] * (INK[who] * light) + glints[..., None] * (EDGE[who] * light)
    return out + mask[..., None] * (HOT[who] * blow) if blow > .01 else out


def ends(width=.14):
    """The last hand's breadth of every strip, at the walls."""
    return np.clip((np.abs(ACROSS) - 1 + width) / .03, 0, 1)


def snake(front, tail=None, soft=.10):
    """A line that goes through all eight strips, to the right in the first, back in the second: one rib after the other. front: how far it is, in strips.
    What lies behind it is 1 (or, with a tail, only the last piece of it)."""
    along = np.where(ROWS % 2 == 0, ACROSS + 1, 1 - ACROSS) / 2 + ROWS
    d = front - along
    lit = np.clip(d / soft + .5, 0, 1)
    return lit if tail is None else lit * np.clip(1 - d / tail, 0, 1)


def elbow(at, way, thick=.62, slope=2.6):
    """A right angle across all strips, its corner over the middle of the room at strip `at`, pointing to the booth (way -1) or the back wall (1)."""
    d = ROWS - at - way * (-np.abs(ACROSS) * slope)
    return np.clip((thick - np.abs(d)) / .25 + .5, 0, 1)


def ring(size, wide=.2):
    """The circle around the crowd, from a spot over the middle of them to beyond the walls (size 1: it fits the room)."""
    r = np.hypot(ACROSS / .92, (Z - 5.3) / 2.75)
    return np.exp(-((r - size) / wide) ** 2) if wide else r


RING_AT = np.arctan2(ACROSS, (Z - 5.3) / 2.75).astype(np.float32)        # which way it is from the middle of the crowd


# ── the triangle: three tubes and three corners ──────────────────────────────────
def talk(r, m, ink=VERMILION, light=1.0):
    """Every syllable is one side of the triangle, the next syllable the next one: it opens from its middle while the last one shuts, and the voice never leaves its place dark
    before it has finished."""
    i, ago, long = said(m)
    if i < 0 or ago > long + .24:
        return
    open_, out = snap(ago / .06), fade(max(0, ago - long - .10), .05)
    x = np.abs(TRI_ON - .5) * 2
    bone = SIDES[(i * 2) % 3] * np.clip((open_ - x) / .06 + .5, 0, 1)
    if i and SPOKEN[i] - SPOKEN[i - 1] < .45:
        bone = np.maximum(bone, SIDES[(i * 2 - 2) % 3] * np.clip((1 - open_ - x) / .06, 0, 1))
    bone = (bone * out)[:, None]
    r.triangle = r.triangle * (1 - bone) + bone * ink * light


def nod(r, who, age, light=1.0, tau=.16):
    """A hit, on all of it: the tubes in its colour, the corners brighter."""
    x = light * fade(age, tau)
    r.triangle += x * INK[who] * .8 + (CORNER * x * 1.2)[:, None] * EDGE[who]


# ── the heads: people around the circle ───────────────────────────────────────────────────
def crowd(r, dims, colours):
    """Twelve spots around the room that stand still, once around; colours: one for all or one each, letters of WHEEL."""
    h = r.heads
    h.az[BOOTH], h.dip[BOOTH] = AZ, 3.0
    h.aim(MID, WALL)
    dims = np.broadcast_to(np.asarray(dims, float), 12)
    for k, i in enumerate(CIRCLE):
        h.dim[i] = dims[k] * (.5 if i >= 8 else .4 if 2 <= i <= 5 else 1.0)              # 2 to 5 look over the crowd at the back wall, and hang right over the screen: softly
        h.color[i] = WHEEL[colours if len(colours) == 1 else colours[k]]


CORNERS = "bbbbrrrrrrbb"                                   # the kick's side is the crowd's right, the snare's the left


def corners(r, mv, light=1.0):
    """Blue on one side of the room, red on the other."""
    if "movers" in r.want:
        blue = np.array([c == "b" for c in CORNERS])
        x = light * (.25 + .75 * max(mv.blow(.25), .5 * (1 - mv.soft)))
        crowd(r, np.where(blue == (mv.who == "b"), x, .0), CORNERS)


# ── 1-8: a curtain in the dark ────────────────────────────────────────────────────────────
def asleep(q, m, r):
    """One place a stab, from the crowd's left over the booth to the right at the back wall: a strip flares and shrinks to one spot. From bar 5 on there are folds in the
    dark, all through the room, and with the line that climbs (6 to 8) the light goes up in them from the back wall to the booth."""
    i, ago = since(STABS, m.pos)
    if i < 0:
        return
    light = min(1.0, m.level("music") * 1.5) ** 1.5
    if m.bar < 5:
        x = np.clip((.20 + 1.8 * fade(ago, .035) - np.abs(ACROSS + 1 - .286 * i)) / .02 + .5, 0, 1)
        r.ceiling += (x * (ROWS == min(i, 7)))[..., None] * (COBALT * light + WHITE * .5 * fade(ago, .05))
        if "triangle" in r.want:
            r.triangle += (CORNER * SIDES[[0, 1, 2][i % 3]] * light * .5)[:, None] * COBALT
        return
    up = float(ease(m.bar, 5.6, 8.2))
    c = np.cos(7.5 * ACROSS / pop(ago) + .35 * np.sin(2.1 * ACROSS + .8 * ROWS) + .3 * ROWS)
    lit = np.clip((c - .1) / .5, 0, 1) ** 1.5
    climb = np.exp(-((ROWS - 7.5 + 7.5 * up) / 1.1) ** 2)
    r.ceiling += lit[..., None] * COBALT * (.10 + .34 * light * ease(m.bar, 4.6, 7.5)) + (lit * climb * light)[..., None] * SHEEN * .8
    r.triangle += (.12 + .5 * light * up) * COBALT + (CORNER * light * up)[:, None] * SHEEN * .6


def called(q, m, r):
    """The voice cuts in, four times: a slit over the middle of the room, wider every time, and it burns behind it."""
    i, ago = since(CALL, m.pos)
    x = fade(ago, .09)
    r.ceiling += np.clip((.03 + .055 * i ** 1.4 - np.abs(ACROSS)) / .02 + .5, 0, 1)[..., None] * (VERMILION * (.25 + .75 * x) + HOT["r"] * .4 * fade(ago, .04))
    r.triangle += (SIDES[(2 * i) % 3] * x)[:, None] * VERMILION


# ── 9-16, drop 1: the curtain is open ──────────────────────────────────────────────────────────────
def solo(q, m, r):
    """The kick throws the light on the ribs into another form, the snare locks it into a knot over the middle, and there is brass at the walls.
    On the hats it ticks. In the long holds a wave goes through it. The voice is the triangle."""
    mv = SOLO.at(m.pos, "knot", ticks(m))
    if "ceiling" in r.want:
        mask, glints = relief(mv)
        light = .50 + .50 * body(m) if mv.age > .1 or mv.soft < .5 else 1.0
        r.ceiling += metal(mask, glints, "r", light, (.55 if mv.i == 0 else .42) * mv.blow(.05) + .6 * fade(m.last("snare")[1], .07) * (m.bar < 16.6))
        if mv.i == 0:                                      # the drop: all of the ceiling, before the forms are there
            r.ceiling += VERMILION * (.9 * mv.blow(.10))
        n, ago, _ = m.last("snare")
        lay(r, ends() * fade(ago, .11) * (.4 if m.bar > 16.6 else 1), BRASS)
    r.strobe = mv.i == 0 and mv.age < .4
    if "triangle" in r.want:
        talk(r, m)
        n, ago, _ = m.last("snare")
        r.triangle += (CORNER * fade(ago, .12))[:, None] * BRASS
    if "movers" in r.want:
        n, ago, _ = m.last("snare")
        crowd(r, np.array([0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1]) * fade(ago, .2) * .8 + np.array([0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0]) * .5 * mv.blow(.3), "r")


# ── 17-20: the robot ──────────────────────────────────────────────────────────────────────
def robot(q, m, r):
    """The bass is a machine that takes one step an eighth: one valve at a time, one strip further, first to the back wall and home again, then (it has
    gone up a third) from both ends at once."""
    if m.bar < 17.12:                                      # the last blow of drop 1 still stands
        solo(q, m, r)
        return
    n = int((m.beat - 64) * 2)
    age = ((m.beat - 64) * 2 - n) * BEAT / 2
    gate = body(m)
    for back in range(3):
        k = n - back
        if k < 1:
            break
        strips = (k % 16 if k % 16 < 8 else 15 - k % 16,) if k < 16 else (k % 8, 7 - k % 8)
        for s in strips:
            side = 1 if (k + s) % 2 else -1
            reach = (.35 + .75 * snap(age / .05)) if back == 0 else 1.1
            x = np.clip((ACROSS[s] * side + 1) / .02, 0, 1) * np.clip((reach - .3 - ACROSS[s] * -side) / .02 + .5, 0, 1)
            light = (gate, .22, .07)[back]
            r.ceiling[s] += x[:, None] * (COBALT if k < 16 else SHEEN * .8 + COBALT * .2) * light
            if back == 0:
                hand = np.clip((.08 - np.abs(ACROSS[s] * -side - reach + .38)) / .02 + .5, 0, 1)
                r.ceiling[s] = r.ceiling[s] * (1 - hand[:, None]) + hand[:, None] * (SHEEN if k < 16 else BRASS) * gate
    if "triangle" in r.want:
        r.triangle += (SIDES[n % 3] * .6)[:, None] * COBALT + (CORNER * .7 * (np.arange(TRI) * 3 // TRI == n % 3))[:, None] * SHEEN
        if m.bar < 17.7:
            talk(r, m)
    if "movers" in r.want:
        k = n % 8
        crowd(r, [.5 * gate * (j in (k, 7 - k)) for j in range(12)], "b")


# ── 20:3-24: the drums begin to roll ───────────────────────────────────────
def roll(q, m, r):
    """Chopped vowels on every beat and sixteenths on the drums: the forms come twice as fast, and what rolls runs along the walls."""
    mv = SOLO.at(m.pos)
    n, ago, v = m.last("snare")
    if "ceiling" in r.want:
        mask, glints = relief(mv)
        r.ceiling += metal(mask, glints, "r", .55 + .45 * body(m) if mv.age > .1 or mv.soft < .5 else 1.0, .15 * mv.blow(.05))
        k = int((m.beat - 78) * 4)
        side = 1 if k % 2 else -1
        if m.bar >= 21:
            r.ceiling += (ends(.22) * (ACROSS * side > 0) * (ROWS == k % 8))[..., None] * BRASS * min(1, .3 + m.level("snares") * 1.4)
        else:
            r.ceiling += (ends(.22) * fade(ago, .08) * (np.sign(ACROSS) == (1 if n % 2 else -1)))[..., None] * BRASS
    if "triangle" in r.want:
        talk(r, m)
        r.triangle += (CORNER * .35 * mv.blow(.2))[:, None] * BRASS
    if "movers" in r.want:
        crowd(r, [(.35 + .25 * mv.blow(.2)) * (j % 2 == mv.i % 2) for j in range(12)], "r")


def confession(q, m, r):
    """The band stops and he goes on talking. Only the triangle is lit. Something low comes up from the back wall and is cut off."""
    talk(r, m)
    x = ease(m.beat, 94, 95) * (m.beat < 95.1)
    if x > 0:
        r.ceiling += np.clip((ROWS - 7.6 + 1.7 * x) / .7, 0, 1)[..., None] * VERMILION * (.35 * x) * m.level("bassline")
    _, ago, _ = m.last("kick")
    if ago < .2:
        r.ceiling += (ends(.3) * (np.abs(ROWS - 3.5) < 1) * fade(ago, .08))[..., None] * VERMILION


# ── 25-26: the horns alone ────────────────────────────────────────────────────────────────
BLOWN = [(1.2, -.62), (4.4, .62), (1.2, -.2), (2.6, .5), (1.2, .62), (.4, -.62), (1.2, .2), (3.2, 0)]        # strip and place of each chord: high is at the booth


def brass(q, m, r):
    """Funk in the dark. Every chord is one block of brass with nothing around it; the last one slides out from under itself, over all heads and out at the back."""
    i, ago = since(HORNS, m.pos)
    kick = m.pos - T.time(25)
    if i < 0 or kick < BEAT * .4:                          # the blow that shuts everybody up
        size = 1 - snap(kick / .2)
        r.ceiling += np.clip((.04 + size - np.hypot(ACROSS, (ROWS - 3.5) * .3)) / .05 + .5, 0, 1)[..., None] * WHITE * fade(kick, .1)
        r.triangle += CORNER[:, None] * WHITE * fade(kick, .12)
        return
    strip, x0 = BLOWN[i]
    light = min(1.0, m.level("music") * 1.4)
    wide = {3: .5, 7: .42}.get(i, .30)
    if i == 7:
        dive = ease(ago, .10, .40) ** 1.5
        strip, wide, light = strip + 6.5 * dive, wide * (1 - .5 * dive), light * (m.pos < 42.86)
    x = np.clip((wide * pop(ago) - np.abs(ACROSS - x0)) / .02 + .5, 0, 1) * np.clip(1.15 - np.abs(ROWS - strip), 0, 1)
    r.ceiling += x[..., None] * (BRASS * light + WHITE * .4 * fade(ago, .05))
    r.triangle += (SIDES[1 if abs(x0) < .3 else 0 if x0 < 0 else 2] * light + CORNER * .8 * light)[:, None] * BRASS
    if "movers" in r.want:
        at = {True: (8, 9), False: (10, 11)}[x0 < 0]       # on the wall behind the booth, on the side where it blows
        crowd(r, [.7 * light * (j in at) for j in range(12)], "g")


# ── 26:3-42, drop 2: the battle ───────────────────────────────────────────────────────────
RIFF = [(5.5, -.55), (4.2, .1), (2.8, -.2), (1.4, .55)]


def horns(r, m, last=3 * BEAT):
    """The riff: four blocks that climb toward the booth, between the two of them."""
    i, ago = since(HORNS, m.pos)
    if i < 8 or ago > .5:
        return 0.0
    first = HORNS[HORNS > HORNS[i] - 1.6 * BEAT]
    n = int(np.searchsorted(first, HORNS[i]))
    strip, x0 = RIFF[n % 4]
    light = min(1.0, m.level("music") * 1.3) * (ago < .23)
    x = np.clip((.36 * pop(ago) - np.abs(ACROSS - x0)) / .02 + .5, 0, 1) * np.clip(1.25 - np.abs(ROWS - strip), 0, 1)
    x = (x * light)[..., None]
    r.ceiling = r.ceiling * (1 - x) + x * (BRASS + WHITE * .3 * fade(ago, .05))
    t = (SIDES[(n + 1) % 3] * .42 * (ago < .23))[:, None]
    r.triangle = r.triangle * (1 - t) + t * BRASS
    return light


def battle(q, m, r):
    """Every kick strikes the metal and it is blue; every snare tears it open and it is red, seen from the other end of the room. What was there before is still there underneath,
    nearly dark, as it was struck. Each stands as long as the bass stands."""
    mv = BATTLE.at(m.pos, "knot", ticks(m) * .7)
    falling = m.pos < T.time(27)
    n, ago = since(FALLS, m.pos)
    light = .22 + .78 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    if m.pos > T.time(42, 3.6):
        light *= .5
    if "ceiling" in r.want:
        blow = min(1.0, m.level("music") * 1.3) * (not falling and since(HORNS, m.pos)[1] < .23)
        mask, glints = relief(mv, mv.who == "r")
        lit = metal(mask, glints, mv.who, light * (1 - .88 * blow), (.75 if mv.big else .4) * mv.blow(.05))
        if falling:                                        # the stab falls: from the booth to the back wall
            front = 8.5 * ease(ago, .02, .19)
            lit = lit * (.25 + .75 * np.exp(-((ROWS - front) / 2.2) ** 2))[..., None] + (np.exp(-((ROWS - front) / .7) ** 2) * (ago < .2))[..., None] * INK[mv.who] * .8
        r.ceiling += lit
        if mv.i > 0 and not blow and not falling:
            other, _ = relief(mv._replace(p=BATTLE.form[mv.i - 1], age=9.0, wave=None), mv.who != "r")
            r.ceiling += (other * (1 - mask))[..., None] * INK[mv.old] * (.10 if mv.old != mv.who else 0)
    if "triangle" in r.want:
        nod(r, mv.who, mv.age, .06 + .94 * mv.soft)
        r.triangle += (.12 * light) * INK[mv.who]
        talk(r, m, BRASS, .9)
    if not falling:
        horns(r, m)
    r.strobe = falling or (mv.big and mv.age < .25 and mv.i > 3)
    corners(r, mv)


# ── 43-50: right angles ─────────────────────────────────────────────────────────────────────────
def elbows(q, m, r):
    """Slides, and all of them in right angles. Kick: the corner over us points to the back wall, snare: to the booth. From 47 on the angles
    march, two steps a beat; in 50 every sixteenth switches one strip off."""
    n = int(m.beat)
    age = (m.beat - n) * BEAT
    if 46.5 <= m.bar < 47:                                 # the band stops, he says something
        x = fade(m.pos - T.time(46, 3), .13)
        r.ceiling += (ends(.5) * x)[..., None] * BRASS
        r.triangle += (CORNER * x)[:, None] * BRASS
        talk(r, m)
        if "movers" in r.want:
            crowd(r, .8 * x, "r")
        return
    kick = n % 2 == 0
    way = 1 if kick else -1
    ink = VERMILION if kick else BRASS
    if m.bar < 47:
        d = 3.5 + way * (2.2 - .9 * fade(age, .08))
        x = elbow(d, way, .75, 3.1 * (2 - pop(age)))
        light = .55 + .45 * fade(age, .25)
        r.ceiling += x[..., None] * (ink * light + HOT["r"] * .35 * fade(age, .05))
        low = m.pos - T.time(43)
        if low < 2.5 * BEAT:                               # the bass that has fallen since 42:4.5 goes out at the back
            r.ceiling += (np.exp(-((ROWS - 2 - 7 * low / (2.5 * BEAT)) / 1.0) ** 2) * (1 - x))[..., None] * COBALT * .5
    elif m.bar < 50:
        k = int(m.beat * 2)
        a = (m.beat * 2 - k) * BEAT / 2
        on = m.bar < 49
        d = (ROWS - (1 if on else -1) * (-np.abs(ACROSS) * 2.6) - (1 if on else -1) * (k - 1 + snap(a / .07))) % 4
        x = np.clip((np.minimum(d, 4 - d) * -1 + .85) / .25 + .5, 0, 1)
        r.ceiling += x[..., None] * (ink * (.70 + .30 * fade(age, .10)) + HOT["r"] * .3 * fade(age, .04))
        low = m.pos - T.time(47, 1.25)
        if 0 < low < 1.25:                                 # once more the bass goes down, under the angles
            r.ceiling += (np.exp(-((ROWS - 7.5 * low / 1.2) / .9) ** 2) * (1 - x))[..., None] * COBALT * .7
    else:
        k = int((m.beat - 196) * 4)                        # which of the eight blows
        a = ((m.beat - 196) * 4 - k) * BEAT / 4
        if k < 8:
            left = 8 - k
            r.ceiling += np.where(ROWS < left, 1, 0)[..., None] * (VERMILION * .75 + (BRASS - VERMILION) * .08 * k) + (ROWS == left)[..., None] * WHITE * .5 * fade(a, .04)
        else:
            x = fade(m.pos - T.time(50, 3), .14)
            r.ceiling += (ends(.3) * x)[..., None] * WHITE
            r.triangle += (CORNER * x)[:, None] * WHITE
            talk(r, m)
            return
    if "triangle" in r.want:
        nod(r, "r" if kick else "g", age, .9, .14)
        r.triangle += .10 * ink
    if "movers" in r.want:
        on = [j in ((0, 1, 6, 7) if kick else (2, 3, 4, 5)) for j in range(12)]
        crowd(r, np.array(on) * .7 * fade(age, .2), "r")


# ── 51-66, drop 2b: the iris ────────────────────────────────────────────────────────────
def cypher(q, m, r):
    """The iris on the screen is as big as the room up here: the kick throws a ring open from the spot over the crowd to the walls, the snare pulls it shut.
    In between it holds, as long as the bass holds, and turns by one blade. 51 and 59: one blow, and for six beats it opens."""
    mv = CYPHER.at(m.pos, "knot")
    who = mv.who
    alone = (52.5 <= m.bar < 53) or (60.5 <= m.bar < 61) or (66.5 <= m.bar)
    light = .15 + .85 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    slow = mv.big and who == "g"
    if who == "g" and not slow:
        light = max(light, .75)
    if slow and mv.age < 5 * BEAT:
        size, wide = .18 + 1.05 * (mv.age / (5.2 * BEAT)) ** .8, .24
        turn = mv.age * .9
    elif who == "g":                                       # 59:4: it stutters round
        size, wide, turn = 1.0 + .12 * (mv.i % 2), .26, mv.i * pi / 5
    elif who == "b":
        size, wide, turn = .12 + .86 * snap(mv.age / .30), .25, mv.i * pi / 4
    else:
        size, wide, turn = 1.35 - .95 * snap(mv.age / .16), .30, mv.i * pi / 4
        n, ago, _ = said(m)
        if ago < min(.4, mv.age - .05) and m.bar < 66.5:   # the voice, when it gets a word in, opens and shuts it, syllable by syllable
            size = .40 + (.42 if n % 2 else 0) + .1 * fade(ago, .05)
            light = max(light, .75) + .5 * fade(ago, .06)
    if mv.wave is not None:
        turn += (pi / 4) * ease(mv.wave)
    if "ceiling" in r.want:
        x = np.clip((wide - np.abs(ring(0, 0) - size)) / .07 + .5, 0, 1)
        men = .22 + .78 * np.clip(np.cos((4 if who != "r" else 2) * (RING_AT - turn)) * 6 + 1.6, 0, 1)
        x = x * (men if size > .3 else 1)
        if alone:
            light = min(light, .8) * mv.blow(.16)
        r.ceiling += x[..., None] * (INK[who] * light + HOT[who] * (.8 if mv.big else .4) * mv.blow(.06))
        core = np.clip((.30 - ring(0, 0)) / .07 + .5, 0, 1)            # and what is behind it
        if who != "r" and not alone:
            lay(r, core * (size > .62), EDGE[who] * light * (.8 if who == "b" else 1))
        lay(r, ends(.12) * (who == "r") * mv.blow(.12), BRASS)
    if "triangle" in r.want:
        nod(r, who, mv.age, .06 + .94 * mv.soft * (who != "g" or slow))
        if alone:
            talk(r, m, VERMILION)
        else:
            r.triangle += .16 * light * INK[who]
            talk(r, m, BRASS, .9)
    r.strobe = mv.big and mv.age < .35
    if "movers" in r.want:                                 # the spots go round with it
        if who == "g":
            at = (mv.age / BEAT * 2) % 12 if slow else (mv.i * 3) % 12
            d = np.abs((np.arange(12) - at + 6) % 12 - 6)
            crowd(r, np.clip(1.6 - d, 0, 1) * .9 * light, "g")
        else:
            corners(r, mv, 0 if alone else light)


# ── 67-74: the wave ───────────────────────────────────────────────────────────────────────
def liquid(q, m, r):
    """No drums. Every new chord is a wave through the cloth, that goes in at one end over the booth and through one strip after the other;
    the next one comes back the other way. The bass that falls for four bars is a last warm glow at the back wall."""
    i, ago = since(CHORDS, m.pos)
    i = max(i, 0)
    ago = m.pos - CHORDS[i]
    long = (CHORDS[i + 1] if i + 1 < len(CHORDS) else CHORDS[i] + 2 * BAR) - CHORDS[i]
    w = ago / max(1.6, long) * 1.9 - ROWS * .115 - .05
    u = (ACROSS + 1) / 2 if i % 2 == 0 else (1 - ACROSS) / 2
    crest = np.exp(-((u - w) / .13) ** 2)
    trail = np.where(u < w, np.exp(-(w - u) / .55), 0) * (w < 2)
    soft = .75 + .5 * m.level("music")
    r.ceiling += crest[..., None] * SHEEN * .85 * soft + trail[..., None] * COBALT * .32 * soft + .035 * COBALT
    if m.bar < 69:                                         # what is left of the drop, until the first wave has washed it away
        lay(r, np.clip((u - w - .10) / .04, 0, 1), VERMILION * (.10 + .55 * m.level("bassline") * ease(ROWS, -1, 6)[..., None]))
    if "triangle" in r.want:
        x = .5 + .5 * np.cos((TRI_U - 2.4 * ago / max(1.6, long) + 1.2) * 2.4)
        r.triangle += (x ** 3 * .4 + .05)[:, None] * COBALT
        long_words(r, m)
    if "movers" in r.want:
        k = 7 * min(1.0, ago / long)
        k = k if i % 2 else 7 - k
        crowd(r, [.45 * max(0.0, 1 - abs(j - k) / 1.4) for j in range(8)] + [0] * 4, "b")


def long_words(r, m):
    """What is sung long is the whole triangle in brass, for as long as it is held, as loud as it is."""
    if m.sings():
        i, ago, long = said(m)
        x = min(1.0, m.level("voice", .05) * .8 + .45) * (ago < long + .3)
        r.triangle = r.triangle * (1 - x) + x * (.5 + .5 * SIDES[i % 3])[:, None] * BRASS


# ── 75-82: lamp by lamp ───────────────────────────────────────────────────────────────────
CLICKS = np.array(sorted([T.time(b, x) for b in range(75, 79) for x in (1, 2, 3, 4)]))
def rebuilt(q, m, r):
    """A click on every beat, and each lights one more piece of the ribs, from the back wall to the booth. When all of it is there (79) the kick comes, and it is played: one form a beat."""
    n, ago = since(CLICKS, m.pos)
    chord = m.pos - T.time(75)
    if m.bar < 79:
        have = n + 1
        if "ceiling" in r.want:
            place = (7 - ROWS) * 2 + (ACROSS > 0)           # sixteen pieces, two a strip
            piece = np.clip((.40 - np.abs(np.abs(ACROSS) - .5)) / .02 + .5, 0, 1)
            fresh = place == have - 1
            r.ceiling += (piece * (place < have - 1))[..., None] * COBALT * (.30 + .12 * fade(ago, .15))
            wide = np.clip((.40 + .12 * fade(ago, .05) - np.abs(np.abs(ACROSS) - .5)) / .02 + .5, 0, 1)
            r.ceiling += (wide * fresh)[..., None] * (SHEEN * .7 + WHITE * .5 * fade(ago, .08))
            if chord < BAR:                                # 75:1, the only big chord: all of it is there for a moment
                r.ceiling += COBALT * (.40 * fade(chord, .5))
        mv = None
    else:
        mv = CLIMB.at(m.pos, "band")
        if "ceiling" in r.want:
            mask, glints = relief(mv)
            heavy = int(m.beat) % 2 == 0
            r.ceiling += metal(mask, glints, "b", .5 + .3 * ease(m.bar, 79, 83) + (.35 if heavy else .12) * mv.blow(.12), .35 * mv.blow(.05))
            r.ceiling += (ends(.12) * (not heavy) * mv.blow(.1))[..., None] * BRASS * .8
    if "triangle" in r.want:
        a = ago if mv is None else mv.age
        r.triangle += (CORNER * (.15 + .7 * fade(a, .12)))[:, None] * SHEEN + .06 * COBALT
        long_words(r, m)
    if "movers" in r.want:
        k = n if mv is None else mv.i
        a = ago if mv is None else mv.age
        crowd(r, [.6 * fade(a, .22) * (j == (k * 5) % 8) for j in range(12)], "b")


# ── 83-90: all valves ─────────────────────────────────────────────────────────────────
def crew(q, m, r):
    """Every strip is a valve now. Each snare throws all of them to the other side, the odd ones left, the even ones right; the kick goes through the middle.
    They reach further every two bars, blue, then red, then brass, and in 90 everything is drawn to the booth."""
    mv = CLIMB.at(m.pos)
    k, ago, _ = m.last("kick")
    if m.bar >= 90:
        up = (m.bar - 90)
        x = np.clip((8.4 * (1 - up ** 1.6) - ROWS) / 1.2 + .5, 0, 1)
        trem = .8 + .2 * np.sign(np.sin(m.beat * 4 * pi + ROWS * 1.7))
        arm = np.clip((1.02 - .5 * up - np.abs(ACROSS)) / .02 + .5, 0, 1)
        c = VERMILION + (BRASS - VERMILION) * ease(up, 0, .5) + (WHITE - BRASS) * ease(up, .55, 1)
        r.ceiling += (x * trem * arm)[..., None] * c * (.55 + .45 * up)
        r.triangle += ((.2 + .8 * up ** 2) * (.7 + .3 * CORNER))[:, None] * c
        if "movers" in r.want:
            crowd(r, 0, "r")
        return
    reach = .45 + .5 * ease(m.bar, 83, 89)
    side = 1 if mv.i % 2 else -1
    x = ACROSS * side * np.where(ROWS % 2 == 0, 1, -1)     # 1 is where this one is going
    long = reach * (.8 + .2 * snap(mv.age / .06))
    arm = np.clip(x / .02 + .5, 0, 1) * np.clip((long - x) / .02 + .5, 0, 1)
    hand = np.clip((.07 - np.abs(x - long + .07)) / .02 + .5, 0, 1)
    two = int(m.bar - 83) // 2
    ink = (COBALT, COBALT * .35 + VERMILION * .65, VERMILION)[min(two, 2)] if two < 3 else VERMILION * .5 + BRASS * .5
    if two == 1:
        ink = np.where((ROWS % 2 == 0)[..., None], COBALT, VERMILION)
    light = .55 + .25 * ease(m.bar, 83, 90)
    r.ceiling += arm[..., None] * ink * light
    lay(r, hand, BRASS * .9)
    heart = np.clip((.13 + .10 * fade(ago, .08) - np.abs(ACROSS)) / .02 + .5, 0, 1)
    lay(r, heart, (VERMILION if two else SHEEN) * (.35 + .65 * fade(ago, .16)) + HOT["r" if two else "b"] * .3 * fade(ago, .04))
    if m.bar >= 89:                                        # sixteen blows: one strip each
        n = int((m.beat - 352) * 4)
        lay(r, ROWS == 7 - n % 8, BRASS)
    if "triangle" in r.want:
        r.triangle += ((SIDES[mv.i % 3] * .45 if m.bar < 89 else .25) + CORNER * .6 * fade(ago, .2) * (m.bar < 89))[:, None] * (VERMILION if two else SHEEN)
        talk(r, m, BRASS, .8)
    if "movers" in r.want:
        crowd(r, [.45 * (j % 2 == mv.i % 2) for j in range(8)] + [0] * 4, "b" if two < 2 else "r")


# ── 91-92 (2:32): the curtain falls ────────────────────────────────────────────────────────────────
def fallen(q, m, r):
    """The floor is gone. What was lit goes down with the bass, out over the back wall, and then there is nothing but the voice."""
    age = m.pos - T.time(91)
    if age < .85:
        front = 9.5 * (age / .8) ** 1.4
        x = np.clip((ROWS - front) / 1.5 + .5, 0, 1)
        r.ceiling += x[..., None] * COBALT * .8 * (1 - age / .9)
        r.triangle += COBALT * .7 * fade(age, .1)
    if m.bar >= 92.45:
        talk(r, m)


# ── 93-95: brass ──────────────────────────────────────────────────────────────────────────
def golden(q, m, r):
    """The horns stand up. One blow, and it stands there in brass for a whole bar; then the line falls down eight steps and climbs again, and
    the kicks begin to run: sixteen to the bar, and from the back wall to the booth the room fills up."""
    mv = GOLDEN.at(m.pos, "knot")
    light = .30 + .70 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    if "ceiling" in r.want:
        mask, glints = relief(mv)
        r.ceiling += mask[..., None] * (BRASS * light + WHITE * (.9 if mv.big else .35) * mv.blow(.07)) + glints[..., None] * WHITE * .4 * light
        if mv.i == 0:
            r.ceiling += BRASS * .8 * mv.blow(.12) + (snake(9 * (mv.age / (4 * BEAT)), 1.2) * light * .5)[..., None] * VERMILION
        if 94 <= m.bar < 95:                               # the line, in eight steps: G6 is at the booth, D4 at the back wall
            r.ceiling += ((1 - mask) * (ROWS == (0, 2, 4, 6, 7, 5, 3, 1)[int(m.beat * 2) % 8]))[..., None] * VERMILION
        if m.bar >= 95:
            n = (m.beat - 376) * 4
            k = int(n)
            fill = np.clip((ROWS - 7.5 + 8 * (k + 1) / 16) / .2, 0, 1)
            r.ceiling += (fill * (1 - mask) * (.35 + .25 * fade((n - k) * BEAT / 4, .05)))[..., None] * VERMILION
    if "triangle" in r.want:
        nod(r, "g", mv.age, .06 + .94 * mv.soft)
        r.triangle += .25 * light * BRASS
        i, ago = since(STEPS16, m.pos)
        r.triangle += (SIDES[i % 3] * .6 * (ago < .11))[:, None] * WHITE
    r.strobe = (mv.big and mv.age < .4) or m.bar >= 95.5
    if "movers" in r.want:
        crowd(r, np.array([1, 0, 1, 0, 0, 1, 0, 1, 0, 0, 0, 0]) * (.5 + .5 * mv.blow(.3)) * max(light, 1 - mv.soft), "g")


STEPS16 = places("95: 1 1.25 1.5 1.75 2 2.25 2.5 2.75 3 3.25 3.5 3.75 4 4.25 4.5 4.75")


# ── 96 (2:40.6): black, and somebody says it ──────────────────────────────────────────────
def says_it(q, m, r):
    """One last kick, as small as a coin. Then nothing, and what the voice says is all there is to see."""
    age = m.pos - T.time(96)
    if age < .3:
        spot = np.clip((.10 + .5 * (1 - snap(age / .1)) - np.hypot(ACROSS, (ROWS - 3.5) * .35)) / .05 + .5, 0, 1)
        r.ceiling += (spot * fade(age, .07))[..., None] * WHITE
    if age > .2:
        talk(r, m)


# ── 97-112, drop 3 ────────────────────────────────────────────────────────────────────────
LINES = [(T.time(97, 2), .42, 1), (T.time(101, 1.25), .85, 1), (T.time(97, 3.25), .48, -1), (T.time(101, 3.25), .34, 1), (T.time(102, 3.5), .52, -1), (T.time(103, 2.75), .76, 1),
         (T.time(110, 3.5), .5, -1)]                       # single lines that dive (over us to the back wall) or shoot up (to the booth)


def lines(r, m, ink=WHITE):
    for t, long, way in LINES:
        u = (m.pos - t) / long
        if 0 <= u < 1.15:
            at = 8.2 * u - .6 if way > 0 else 7.6 - 8.2 * u
            lay(r, np.exp(-((ROWS - at) / .55) ** 2) * (u < 1.1), ink)


GAPS = np.ones_like(ACROSS)
for _x in (.24, .52, .80):
    GAPS = GAPS * (1 - .75 * np.exp(-((np.abs(ACROSS) - _x) / .022) ** 2))                  # thin dark lines, where the plates meet
GAPS = GAPS.astype(np.float32)


def through(mv):
    """How far the wave is that starts at the left edge of the screen (-2 .. 0) and then goes through all eight strips (0 .. 8), and beyond."""
    if mv.soft < .5:                                       # no time for it: it is there at once
        return 9.0
    return -2 + 11 * min(1.0, mv.age / min(.65 * mv.long, 1.1 * BEAT))


def spine(r, mv, light=1.0):
    """The moment of the blow: all light in the middle, from the booth to the back wall."""
    x = mv.blow(.055) * light
    if x > .02:
        lay(r, np.clip((.20 + .25 * (1 - snap(mv.age / .1)) - np.abs(ACROSS)) / .05 + .5, 0, 1) * x, WHITE)


def finale(q, m, r):
    """Four times four bars, each a bigger idea than the last.
      97  the wave. It starts at the left edge of the screen, leaves it on the right, and runs through all eight strips. Behind it the room is in the
          colour of whoever has just been hit, before it still in that of the other one
     101  the room is light, and the forms are cut out of it, dark
     105  the song is cut into eighths, and so is the ceiling: one half light on black, the other black on light, and every cut turns it round
     109  all of it: the wave comes from both ends, and the forms stand in it
    At 100:3.2 and 104:3.2 the band stops for the voice, and for those few beats it is light on black again."""
    part = min(3, int((m.bar - 97) // 4))
    mv = CREW.at(m.pos, "knot", ticks(m) * .7)
    light = .20 + .80 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    ink, was = INK[mv.who], INK[mv.who if mv.big else mv.old]                    # what the wave has not reached yet is still in the old colour
    alone = 100.55 <= m.bar < 101 or 104.55 <= m.bar < 105                          # the band stops: light on black again
    if "ceiling" in r.want:
        if alone:
            r.ceiling += metal(*relief(mv), "r", .85, .2 * mv.blow(.05))
        elif mv.who == "g" and part != 2 and m.bar < 109 or m.bar >= 110.8 and mv.who == "g":                    # what falls or shouts between the steps: brass, on black
            front = 8.5 * ease(mv.age, .02, .19)
            x = np.exp(-((ROWS - front) / 1.3) ** 2) if m.bar < 99 else ends(.72) * 1.0
            r.ceiling += np.broadcast_to(x, (STRIPS, LEDS))[..., None] * BRASS * max(.3, light)
        elif part == 0:
            f = through(mv)
            r.ceiling += GAPS[..., None] * was * light * .3
            lay(r, snake(f), GAPS[..., None] * ink * (.66 * light))
            lay(r, snake(f + .25, .9, .06), HOT[mv.who] * max(.4, light))
        elif part == 1:
            mask, glints = relief(mv, mv.who == "r")
            r.ceiling += ((1 - mask) * GAPS)[..., None] * (ink * light * .72 + HOT[mv.who] * .35 * mv.blow(.06) * (mv.long > .6 * BEAT))
            lay(r, glints, EDGE[mv.who] * light)
        elif part == 2:
            mask, glints = relief(mv)
            cut, ago = since(CHOPS, m.pos)
            right = (ACROSS > 0) == (cut % 2 == 0)
            one, two = (COBALT, VERMILION) if mv.who == "b" else (VERMILION, COBALT)
            r.ceiling += (mask * ~right * light * .6)[..., None] * two + ((1 - mask) * right * GAPS * light * .7)[..., None] * one
            lay(r, glints, BRASS * light)
        else:
            f = through(mv) * .55 + .5
            mask, glints = relief(mv, mv.who == "r")
            r.ceiling += ink * light * .42
            lay(r, np.maximum(snake(f), snake(f)[::-1, ::-1]), ink * (.9 * light))
            lay(r, np.maximum(snake(f + .1, .8, .06), snake(f + .1, .8, .06)[::-1, ::-1]), HOT[mv.who] * max(.4, light))
            r.ceiling *= (1 - .85 * mask)[..., None]
            lay(r, glints, EDGE[mv.who] * light)
        if mv.big:
            lay(r, .95 * mv.blow(.05), WHITE * .9)
            spine(r, mv)
        lines(r, m, HOT[mv.who])
    if "triangle" in r.want:
        nod(r, mv.who, mv.age, .06 + .94 * mv.soft, .2)
        r.triangle += .30 * (light if part != 2 else .8) * ink
        w = np.exp(-((TRI_U - (through(mv) * 1.0 + 1.0)) / .3) ** 2)
        r.triangle += (w * light * (part != 2))[:, None] * WHITE * .5
        talk(r, m, BRASS, .75)
    r.strobe = (mv.big and mv.age < .30) or (m.bar >= 98.6 and m.bar < 99 and part == 0) or (part == 3 and mv.age < .12)
    if "movers" in r.want:
        corners(r, mv) if part < 3 else crowd(r, (.4 + .6 * max(mv.blow(.25), .6 * (1 - mv.soft))) * np.array([1, 1, 1, 1, 1, 1, 1, 1, .6, .6, .6, .6]) * light, "g")


# ── 112:3-114: the last word, the last blow, the last fold ───────────────────────────
def last_word(q, m, r):
    """The band is gone. The voice has the room to itself."""
    x = fade(m.pos - T.time(112, 3), .13)
    r.ceiling += (ends(.4) * x)[..., None] * BRASS
    talk(r, m)


def statue(q, m, r):
    """The last blow, and it stands. With every chord the curtain closes a piece further, from the walls and from the back, until there is only one spot, where it began."""
    age = m.pos - T.time(113)
    n = max(0, since(HORNS, m.pos)[0] - (len(HORNS) - 5))
    light = min(1.0, m.level("music") * 1.6 + .1) * ease(m.pos, T.seconds - .1, T.seconds - 1.0)
    if n < 4:
        f = Move(0, "g", age, 9.0, None, False, FORMS["fan"], "g", 1.0)
        mask, glints = relief(f)
        left = np.clip((1.05 - .27 * n - np.abs(ACROSS)) / .02 + .5, 0, 1) * (ROWS < 8 - 1.6 * n)
        r.ceiling += metal(mask * left, glints * left, "g", max(light, fade(age, .3)) * .8)
        r.ceiling += ((1 - left) * light * .30 * (.5 + .5 * np.cos(9 * ACROSS + .3 * ROWS)) ** 2)[..., None] * COBALT
        r.ceiling += (WHITE * .9) * fade(age, .10)
    spot = np.clip((.22 - np.abs(ACROSS + 1)) / .03 + .5, 0, 1) * (ROWS == 0)
    lay(r, spot, SHEEN * light)
    r.triangle += (.5 * fade(age, .5) + (.12 * light if n < 4 else 0)) * (BRASS if n < 3 else COBALT) + CORNER[:, None] * WHITE * fade(age, .15)
    talk(r, m, VERMILION, .7 * ease(m.bar, 115, 113))
    r.strobe = age < .3
    if "movers" in r.want:
        crowd(r, .9 * fade(age, .5), "g")


HOLES = [(T.time(a, x), T.time(b, y)) for a, x, b, y in ((24, 4.02, 24, 4.45), (31, 3.80, 31, 3.97), (46, 3.86, 46, 3.97), (50, 4.62, 51, .97), (96, 2.72, 96, 2.86), (96, 3.22, 96, 3.52))]

SCENES = [
    (0, asleep), (8.5, called),                            # 0:00
    (9, solo),                                             # 0:13.5  drop 1
    (17, robot), (20.5, roll), (24, confession),           # 0:27
    (25, brass),                                           # 0:40.6
    (26.5, battle),                                        # 0:43.1  drop 2
    (43, elbows),                                          # 1:11
    (51, cypher),                                          # 1:24.5  drop 2b
    (67, liquid),                                          # 1:51.6
    (75, rebuilt), (83, crew),                             # 2:05
    (91, fallen),                                          # 2:32
    (93, golden),                                          # 2:35.5
    (96, says_it),                                         # 2:40.6
    (97, finale),                                          # 2:42.3  drop 3
    (112.5, last_word), (113, statue),                     # 3:08.5
]


from . import pop_off_screen  # noqa: E402 - it uses everything above


def _whole(scene, then, starts):
    """What holds everywhere: a stop is black; the screen goes with the room; heads that are dark already turn to the next colour."""
    def play(q, m, r):
        scene(q, m, r)
        if "screen" in r.want:
            pop_off_screen.draw(scene.__name__, q, m, r)
        if any(a <= m.pos < b for a, b in HOLES):
            r.ceiling, r.triangle = r.ceiling * 0, r.triangle * 0
            r.heads.dim[:] = 0
            if r.screen is not None:
                r.screen = r.screen * 0
        if "movers" in r.want and (q.bars - q.bar) * BAR < .5:
            ahead = Room(("movers",))
            then(Scene(0.0, 0.0, 1.0, 0.0), T.at(starts + 1e-3), ahead)
            for i in np.flatnonzero(r.heads.dim < .01):
                r.heads.az[i], r.heads.dip[i], r.heads.color[i] = ahead.heads.az[i], ahead.heads.dip[i], ahead.heads.color[i]
    play.__name__, play.__doc__ = scene.__name__, scene.__doc__
    return play


SCENES = [(bar, _whole(scene, *((SCENES[i + 1][1], T.time(SCENES[i + 1][0])) if i + 1 < len(SCENES) else (scene, T.time(bar)))))
          for i, (bar, scene) in enumerate(SCENES)]
