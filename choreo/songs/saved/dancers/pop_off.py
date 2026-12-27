"""GRiZ x Levity, "Pop Off": the room is a body, and it dances.

Popping is a dance: a muscle is hit on the beat and lets go again. Arms lock, joints move one at a time, a wave runs from
one fingertip to the other, and where the music stops everybody is a statue. So here nothing fades and nothing
drifts: light contracts, springs open, stands still, or goes through the room as a wave. Each strip of the ceiling is a pair
of spread arms from wall to wall, all eight together are ONE dancer as big as the room, who lies over the crowd with his feet at the
back wall and the triangle for a head. On the LED screen (pop_off_screen.py) are his crew, cut out of coloured paper with the same
bones and the same steps, and the voice is one of them: he talks with his hands. There is not a word of text.

Three colours. COBALT is the machine: the kick and the sub. VERMILION is the mouth: the snare and the voice.
BRASS is the funk: the horns, the joints, the fists. White is only what a blow does to them.

THE SCORE, as the listening desk hears it (places are bar:beat, the first beat is 1, .5 an eighth, .25 a sixteenth; a bar is 1.69 s)

    pad stabs     1-8, on one and three, each dies in 0.6 s and leaves a hole. From 4 on they run together, a line climbs from C#4 to D9 (6:1.75, 4.3 s)
    the kick      drop 1: 1 2.5 4 | 1.5 2 4.5. Drops 2, 2b, 3: 1 4 | 2, and with the snare on three of every bar that makes five steps in two bars
    the body      THE sound of this song: bass and horns are one block that ducks for a tenth of a second under every drum and then stands like a
                  wall until the next one cuts it off. Hit, spring, hold. That is what the dancer does: nobody holds a pose longer or shorter than this sound
    long holds    4 to the next 2: nearly two beats. There is time for a wave through the arms in it. 51 and 59 hold for six beats, 93 for four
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
    1-8 the fingertip, then joint after joint  |  9-16 drop 1: the dancer lies down over the crowd, vermilion  |  17-20 the robot, one strip at a time  |  25 brass, alone
    26:3 drop 2: a battle. Every kick is the blue one's step, every snare the red one's answer, head to feet over our heads  |  43 elbows: chevrons
    51 drop 2b: the circle around the crowd, that contracts and springs open  |  67 the wave  |  75 bone by bone he is put together again  |  83 the whole crew
    91 he falls  |  93 brass  |  96 black, and the voice in it  |  97 drop 3: the wave runs from the screen through all eight strips and leaves the
    room lit behind it; then the room is light and he is the only thing that is dark; then he is cut in half; then all of it  |  113 the last fingertip
"""
from __future__ import annotations

import re
from math import cos, exp, pi, radians, sin
from typing import NamedTuple

import numpy as np

from choreo.room import BOOTH, LEDS, MID, STRIPS, TRI, TRI_ON, TRI_SIDE, TRI_X, U, Z
from choreo.songs.show import Room, Scene
from choreo.songs.tune import Tune

ABOUT = "The room is a body that dances: a dancer as big as the ceiling hits, locks and waves over your heads, his crew is on the screen, and the voice talks with its hands."
SCREEN = True                                              # the crew and the voice: pop_off_screen.py
T = Tune("pop_off", "dancers")
BAR, BEAT = T.bar_s, T.beat_s

# ── three colours and a flash ─────────────────────────────────────────────────────────────
c3 = lambda *x: np.array(x, np.float32)  # noqa: E731
COBALT, VERMILION, BRASS, WHITE = c3(0, .07, 1), c3(1, .085, .008), c3(1, .47, .06), c3(1, .92, .78)
SHEEN = c3(.05, .34, 1)                                    # cobalt where it is hit
HOT = {"b": c3(.20, .48, 1), "r": c3(1, .55, .13), "g": WHITE, "w": WHITE}                    # and what a blow adds: never pink
INK = {"b": COBALT, "r": VERMILION, "g": BRASS, "w": WHITE}
EDGE = {"b": SHEEN, "r": BRASS, "g": WHITE, "w": WHITE}    # their fists and joints
WHEEL = {"b": "blue", "r": "red", "g": "yellow", "w": "white"}

# ── places. Left and right are the crowd's, who face the booth: -1 left .. 1 right ────────
ACROSS = U.astype(np.float32)                              # (8, 200)
ROWS = np.arange(STRIPS, dtype=np.float32)[:, None]        # 0 at the booth .. 7 at the back
TRI_U = np.clip((TRI_X + .1) / 1.22, -1, 1).astype(np.float32)
SIDES = [(TRI_SIDE == k).astype(np.float32) for k in (2, 0, 1)]      # three bones: left, over the booth, right (seen by the crowd)
_LONG = np.array([2.44, 2.44, 2.42], np.float32)[TRI_SIDE]
CORNER = np.exp(-(np.minimum(TRI_ON, 1 - TRI_ON) * _LONG / .16) ** 2).astype(np.float32)      # and three joints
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
    """How big a body is after a hit: contracted at once, open again after a tenth of a second, a little too far, and still."""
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
    """The block of bass and horns, 0..1: how much of him is lit. It ducks under the drums by itself."""
    return min(1.0, max(m.level("bassline"), .85 * m.level("music")) * 1.25)


# ── the dancer ────────────────────────────────────────────────────────────────────────────
# Angles from hanging down, outward positive: left arm (upper, fore), right arm, left leg (thigh, shin), right leg; the spine leans, he steps
# aside, he is turned round, he is off the floor. The left is the crowd's left. A name written backwards is the same step mirrored.
POSES = {k: np.array(v, np.float32) for k, v in dict(
    stand=(14, 8, 14, 8, 9, 5, 9, 5, 0, 0, 0, 0), tee=(90, 90, 90, 90, 16, 8, 16, 8, 0, 0, 0, 0), star=(128, 128, 128, 128, 30, 30, 30, 30, 0, 0, 0, 0),
    robot=(88, 178, 88, 2, 14, 6, 14, 6, 0, 0, 0, 0), tobor=(88, 2, 88, 178, 14, 6, 14, 6, 0, 0, 0, 0),
    king=(90, 180, 90, 180, 40, 2, 40, 2, 0, 0, 0, 0), crane=(90, 0, 90, 0, 40, 2, 40, 2, 0, 0, 0, 0), lock=(52, -88, 52, -88, 22, 2, 22, 2, 0, 0, 0, 0),
    left=(100, 100, 50, -60, 30, 6, 6, 30, 16, 0, 0, 0), right=(50, -60, 100, 100, 6, 30, 30, 6, -16, 0, 0, 0),
    sky=(40, -50, 158, 158, 8, 34, 26, 4, -10, 0, 0, 0), yks=(158, 158, 40, -50, 26, 4, 8, 34, 10, 0, 0, 0),
    frame=(150, 235, 95, 185, 26, 0, 26, 0, 0, 0, 0, 0), emarf=(95, 185, 150, 235, 26, 0, 26, 0, 0, 0, 0, 0),
    low=(72, 8, 72, 8, 82, -6, 82, -6, 0, 0, 0, 0), knee=(105, 60, 60, 120, 84, 2, 24, -70, 0, 0, 0, 0), eenk=(60, 120, 105, 60, 24, -70, 84, 2, 0, 0, 0, 0),
    jump=(150, 170, 150, 170, 62, -40, 62, -40, 0, 0, 0, .1), kick=(80, 120, 120, 60, 4, 2, 100, 92, -18, -.05, 0, 0), kcik=(120, 60, 80, 120, 100, 92, 4, 2, 18, .05, 0, 0),
    hand=(172, 176, 172, 176, 40, 70, 40, -60, 0, 0, 180, 0), baby=(150, 176, 40, 100, 70, -20, 100, 20, 20, 0, 150, 0), wings=(140, 60, 140, 60, 45, -20, 45, -20, 0, 0, 0, 0),
).items()}
# the bones: torso, shoulders, left upper arm and forearm, right, left thigh and shin, right, head. How thick each is; he is one unit high
THICK = np.array([.092, .058, .056, .050, .056, .050, .068, .056, .068, .056, .088], np.float32)
THICK_UP = np.maximum(THICK * 1.25, .082).astype(np.float32)            # on the ceiling no arm may be thinner than the gap between two strips
_ALONG = np.array([.5, .5, .38, .62, .38, .2, .2, 0, .62, .8, .8, 1, 9, 9, 9, 9, 9, 9, 9, 9, .5, .5], np.float32)       # how far from the left fingertip


def bones(p, wave=None, height=.13):
    """The ends of his bones, (11, 4), standing on y 0. wave: where between the fingertips (0 left .. 1 right) a wave is that goes through the arms."""
    lu, lf, ru, rf, lt, ls, rt, rs, lean, hx, turned, up = (float(v) for v in p)

    def limb(at, angle, side, long):
        a = radians(angle)
        return at[0] + side * sin(a) * long, at[1] - cos(a) * long
    sx, sy = sin(radians(lean)), cos(radians(lean))
    chest, head = (sx * .27, sy * .27), (sx * .435, sy * .435)
    L, R = (chest[0] - sy * .10, chest[1] + sx * .10), (chest[0] + sy * .10, chest[1] - sx * .10)
    hl, hr = (-sy * .055, sx * .055), (sy * .055, -sx * .055)
    el, er = limb(L, lu, -1, .185), limb(R, ru, 1, .185)
    kl, kr = limb(hl, lt, -1, .235), limb(hr, rt, 1, .235)
    q = np.array([(0, 0), chest, L, R, L, el, el, limb(el, lf, -1, .2), R, er, er, limb(er, rf, 1, .2),
                  hl, kl, kl, limb(kl, ls, -1, .235), hr, kr, kr, limb(kr, rs, 1, .235), head, head], np.float32)
    if turned:
        c, s, mid = cos(radians(turned)), sin(radians(turned)), q.mean(0)
        q = q - mid
        q = np.stack([q[:, 0] * c - q[:, 1] * s, q[:, 0] * s + q[:, 1] * c], 1)
    q[:, 1] += .055 + up - q[:, 1].min()
    q[:, 0] += hx
    if wave is not None:
        q[:, 1] += height * np.exp(-((_ALONG - wave) / .17) ** 2)
    return q.reshape(-1, 4)


def squeezed(b, s):
    """All of him drawn together toward his chest."""
    c = np.array([b[0, 0], .56, b[0, 0], .56], np.float32)
    return c + (b - c) * s


def cover(px, py, b, thick, soft=.05):
    """How much of these points he covers, 0..1, and how far along his bones it is (0..1, 1 = a joint)."""
    q = np.stack([px.ravel(), py.ravel()], 1)[None]
    a = b[:, None, :2]
    e = b[:, None, 2:] - a
    v = q - a
    u = np.clip((v * e).sum(2) / np.maximum(1e-6, (e * e).sum(2)), 0, 1)
    d = np.sqrt(((v - e * u[..., None]) ** 2).sum(2)) - thick[:, None]
    return np.clip(.5 - d.min(0) / soft, 0, 1).reshape(px.shape)


HANDS = [3, 5]                                             # the two bones that end in a fist


def fists(b):
    """The two hands as bones without length."""
    e = b[HANDS, 2:]
    return np.concatenate([e, e], 1)


# ── the choreography: who (b the blue one, r the red one, g the brass one), which step, ~ a wave goes through him while he holds it, ! a big one ──
class Move(NamedTuple):
    i: int                  # which one, -1 before the first
    who: str
    age: float              # seconds since the hit
    long: float             # seconds until the next
    wave: float | None      # where the wave is
    big: bool
    p: np.ndarray           # the pose now
    old: str                # who had it before
    soft: float             # 1, or less where they come so fast that every one of them can't be a flash: then they only move

    def blow(self, tau):
        return self.soft * fade(self.age, tau)

    def size(self):
        return 1 + (pop(self.age) - 1) * (.35 + .65 * self.soft)


class Steps:
    def __init__(self, text):
        self.t, self.who, self.pose, self.wave, self.big = [], [], [], [], []
        for line in text.strip().split("\n"):
            bar, *steps = line.split()
            for s in steps:
                at, who, pose, wave, big = re.fullmatch(r"([\d.]+)([brgw])\.(\w+)(~?)(!?)", s).groups()
                self.t.append(T.time(int(bar), float(at)))
                self.who.append(who)
                self.pose.append(POSES[pose])
                self.wave.append(bool(wave))
                self.big.append(bool(big))
        self.t = np.array(self.t)

    def at(self, pos, start="stand", tick=0.0) -> Move:
        i, age = since(self.t, pos)
        if i < 0:
            return Move(-1, "b", 1e3, 1e3, None, False, POSES[start], "b", 1.0)
        long = float(self.t[i + 1] - self.t[i]) if i + 1 < len(self.t) else 2 * BAR
        a, b = self.pose[i - 1] if i else POSES[start], self.pose[i]
        p = a + (b - a) * snap(age / .07)
        if tick:
            p = p + np.array([0, tick, 0, -tick, 0, 0, 0, 0, tick * .3, 0, 0, 0], np.float32)
        w = (age - .22) / max(.3, long - .30) if self.wave[i] and age > .22 else None
        return Move(i, self.who[i], age, long, w if w is not None and w < 1.15 else None, self.big[i], p, self.who[i - 1] if i else self.who[i],
                    1.0 if self.big[i] else (1, 1, 1, .85, .1, 0)[min(5, int(i + 1 - np.searchsorted(self.t, self.t[i] - 1)))])


def ticks(m):
    """On every hat the hands jump by a few degrees and stand again: this is called ticking."""
    i, ago, v = m.last("hat")
    return (5 if i % 2 else -5) if i >= 0 and ago < .6 else 0.0


SOLO = Steps("""
     9 1r.star! 2.5r.robot 3r.lock 4r.tobor~
    10 1.5r.left 2r.right 3r.lock~ 4.5r.low
    11 1r.tee 2.5r.king 3r.lock 4r.crane~
    12 1.5r.knee 2r.eenk 3r.lock 4.5r.jump
    13 1r.star 2.5r.frame 3r.lock 4r.emarf~
    14 1.5r.sky 2r.yks 2.5r.low 3r.lock~
    15 1r.tee 2.5r.kick 3r.lock 4r.kcik~
    16 1.5r.left 2r.right 3r.frame 3.5r.emarf 4r.king 4.5r.crane
    17 1r.star 3b.stand
    20 3r.left 3.5r.right 4r.left 4.5r.right
    21 1r.star 2r.lock 3r.robot 4r.lock
    22 1r.tee 2r.lock 3r.tobor 4r.lock
    23 1r.king 2r.crane 3r.king 4r.crane 4.5r.low""")
BATTLE = Steps("""
    26 3b.star! 3.5r.star! 4b.star! 4.5r.star!
    27 1b.tee! 3r.lock 4b.robot~
    28 2b.tobor 3r.kick~
    29 1b.king 3r.low 4b.left~
    30 2b.right 3r.knee~
    31 1b.frame 3r.star 4b.crane
    32 1b.low 2b.jump 3r.lock~
    33 1b.sky 3r.eenk 4b.yks~
    34 2b.low 3r.wings~
    35 1b.emarf! 3r.kcik 4b.king~
    36 1b.low 2b.crane 3r.star~
    37 1b.left 3r.right 4b.robot~
    38 2b.tobor 3r.low~
    39 1b.wings 3r.star 4b.tee~
    40 2b.jump 3r.knee~
    41 1b.star 3r.lock 4b.frame~
    42 2b.emarf 3r.lock""")
CYPHER = Steps("""
    51 1g.star!
    52 3r.lock
    53 1b.hand 3r.lock 4b.baby~
    54 2b.low 3r.star
    55 1b.jump 3r.knee 4b.hand~
    56 2b.kick 3r.eenk
    57 1b.baby 3r.lock 4b.kcik~
    58 2b.low 3r.frame
    59 1g.star! 4g.robot 4.5g.tobor
    60 1g.robot 1.5g.tobor 2g.king 3r.lock
    61 1b.hand 3r.lock 4b.wings~
    62 2b.jump 3r.star
    63 1b.baby 3r.eenk 4b.hand~
    64 2b.low 3r.knee
    65 1b.kick 3r.tee 4b.kcik~
    66 2b.star 3r.lock""")
CLIMB = Steps("""
    75 1b.stand 2b.left 3b.stand 4b.right
    76 1b.robot 2b.tobor 3b.stand 4b.king
    77 1b.crane 2b.frame 3b.crane 4b.emarf
    78 1b.stand 2b.tee 3b.lock 4b.tee~
    79 1b.robot 3b.tobor 4b.lock
    80 1b.left 2b.right 2.5b.lock 3b.king 4b.crane
    81 1b.sky 2b.lock 2.5b.yks 3b.frame 4b.emarf
    82 1b.tee 2b.star 3b.lock 4b.star~
    83 1r.king 1.75r.crane 2r.king 2.5r.crane 3r.left 3.75r.right 4r.left 4.5r.right
    84 1r.robot 1.75r.tobor 2r.robot 2.5r.tobor 3r.frame 3.75r.emarf 4r.frame 4.5r.emarf
    85 1r.king 1.75r.crane 2r.king 2.5r.crane 3r.left 3.75r.right 4r.left 4.5r.right
    86 1r.sky 1.75r.yks 2r.sky 2.5r.yks 3r.low 3.5r.star 4r.low 4.25r.star 4.5r.low 4.75r.star
    87 1r.king 1.5r.crane 2r.king 2.5r.crane 3r.robot 3.5r.tobor 4r.robot 4.5r.tobor
    88 1r.left 1.5r.right 2r.left 2.5r.right 3r.sky 3.5r.yks 4r.sky 4.5r.yks
    89 1r.king 1.5r.crane 2r.king 2.5r.crane 3r.king 3.5r.crane 4r.king 4.5r.crane
    90 1r.star~""")
GOLDEN = Steps("""
    93 1g.star~!
    94 1g.tee 1.5g.crane 2g.low 2.5g.knee 3g.eenk 3.5g.crane 4g.king 4.5g.sky
    95 1g.yks 2g.sky 3g.star 4g.jump""")
CREW = Steps("""
    97 1b.star! 3r.lock 4b.tee~
    98 2b.king 3r.low 3.5g.robot 4g.tobor 4.5g.robot
    99 1b.left! 3r.right 4b.sky~
   100 2b.yks 3r.lock 3.5r.star 4r.king 4.5r.crane
   101 1b.star! 3r.lock 4b.king~
   102 2b.crane 3r.lock 3.5b.jump 4g.star
   103 1b.tee! 3r.low 4b.frame~
   104 2b.emarf 3r.lock 3.25r.star 3.75r.king 4r.crane 4.5r.tee
   105 1b.robot! 1.5b.tobor 2b.robot 2.5b.tobor 3r.lock 3.5r.star 4b.king 4.5b.crane
   106 1b.king 1.5b.crane 2b.low 2.5b.jump 3r.star~
   107 1b.left! 1.5b.right 2b.left 2.5b.right 3r.lock 3.5r.star 4b.sky 4.5b.yks
   108 1b.sky 1.5b.yks 2b.low 2.5b.jump 3r.lock 3.5r.star 4r.king 4.5r.crane
   109 1b.star! 1.75g.wings 2.25b.star 2.75g.wings 3r.kick 4b.tee~
   110 2b.kcik 3r.lock 3.5b.jump 4g.star
   111 1b.tee! 3r.lock 4b.star~
   112 2b.jump 3r.star
   113 1w.star!""")

# ── him, over our heads ───────────────────────────────────────────────────────────────────
UPX = (ACROSS * .5).astype(np.float32)                     # his arms reach from wall to wall
UPY = np.broadcast_to(((8.45 - Z) / 6.9).astype(np.float32), UPX.shape)              # his head is at the booth, his feet at the back wall


def giant(mv: Move, over=False):
    """(where he is, where his fists are) on the ceiling. over: the other way round, head at the back wall: the one who dances against him."""
    b = squeezed(bones(mv.p, mv.wave), mv.size())
    y = 1 - UPY if over else UPY
    grow = THICK_UP * (1 + .5 * mv.blow(.07))
    return cover(UPX, y, b, grow), cover(UPX, y, fists(b), np.full(2, .085, np.float32))


def lay(r, mask, colour):
    """Paper on paper: where it is, what was there is gone. Added light would turn blue and brass into pink."""
    mask = np.broadcast_to(mask, (STRIPS, LEDS))[..., None]
    r.ceiling = r.ceiling * (1 - mask) + mask * colour


def flesh(mask, hands, who, light, blow=0.0):
    """Lit: the body in its colour, the fists in brass (the blue one's in a paler blue), and white for as long as a blow takes."""
    out = (mask * (1 - hands))[..., None] * (INK[who] * light) + hands[..., None] * (EDGE[who] * light)
    return out + mask[..., None] * (HOT[who] * blow) if blow > .01 else out


def ends(width=.14):
    """The last hand's breadth of every strip: where the arms touch the walls."""
    return np.clip((np.abs(ACROSS) - 1 + width) / .03, 0, 1)


def snake(front, tail=None, soft=.10):
    """A line that goes through all eight strips, to the right in the first, back in the second: one arm after the other. front: how far it is, in strips.
    What lies behind it is 1 (or, with a tail, only the last piece of it)."""
    along = np.where(ROWS % 2 == 0, ACROSS + 1, 1 - ACROSS) / 2 + ROWS
    d = front - along
    lit = np.clip(d / soft + .5, 0, 1)
    return lit if tail is None else lit * np.clip(1 - d / tail, 0, 1)


def elbow(at, way, thick=.62, slope=2.6):
    """A bent arm across all strips, its elbow over the middle of the room at strip `at`, pointing to the booth (way -1) or the back wall (1)."""
    d = ROWS - at - way * (-np.abs(ACROSS) * slope)
    return np.clip((thick - np.abs(d)) / .25 + .5, 0, 1)


def ring(size, wide=.2):
    """The circle around the crowd, from a spot over the middle of them to beyond the walls (size 1: it fits the room)."""
    r = np.hypot(ACROSS / .92, (Z - 5.3) / 2.75)
    return np.exp(-((r - size) / wide) ** 2) if wide else r


RING_AT = np.arctan2(ACROSS, (Z - 5.3) / 2.75).astype(np.float32)        # which way it is from the middle of the crowd


# ── the triangle: his head, three bones and three joints ──────────────────────────────────
def talk(r, m, ink=VERMILION, light=1.0):
    """Every syllable is one bone of the triangle, the next syllable the next one: it opens from its middle while the last one shuts, and the voice never leaves its place dark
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
    """A hit, on all of it: the bones in his colour, the joints brighter."""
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


CORNERS = "bbbbrrrrrrbb"                                   # the blue one's corner is the crowd's right, the red one's the left


def corners(r, mv, light=1.0):
    """In a battle everybody stands behind his man."""
    if "movers" in r.want:
        blue = np.array([c == "b" for c in CORNERS])
        x = light * (.25 + .75 * max(mv.blow(.25), .5 * (1 - mv.soft)))
        crowd(r, np.where(blue == (mv.who == "b"), x, .0), CORNERS)


# ── 1-8: somebody is lying in the dark ────────────────────────────────────────────────────
def asleep(q, m, r):
    """One joint a stab, from the left fingertip over the booth to the right one at the back wall. From bar 5 on one can guess who it is, and with
    the line that climbs (6 to 8) he lifts his arms."""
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
    up = ease(m.bar, 5.6, 8.2)
    p = POSES["stand"] + (POSES["star"] - POSES["stand"]) * up
    b = squeezed(bones(p), pop(ago))
    mask = cover(UPX, UPY, b, THICK_UP, .08)
    r.ceiling += mask[..., None] * COBALT * (.10 + .38 * light * ease(m.bar, 4.6, 7.5)) + cover(UPX, UPY, fists(b), np.full(2, .08, np.float32))[..., None] * SHEEN * light * .6
    r.triangle += (.12 + .5 * light * up) * COBALT + (CORNER * light * up)[:, None] * SHEEN * .6


def called(q, m, r):
    """The voice cuts in, four times, in the dark; with every cut his fists close."""
    i, ago = since(CALL, m.pos)
    x = fade(ago, .09)
    b = bones(POSES["lock"])
    r.ceiling += cover(UPX, UPY, fists(b), np.full(2, .11, np.float32))[..., None] * VERMILION * x
    r.triangle += (SIDES[(2 * i) % 3] * x)[:, None] * VERMILION


# ── 9-16, drop 1: one dancer ──────────────────────────────────────────────────────────────
def solo(q, m, r):
    """The kick puts him into another shape, the snare locks him: elbows out, fists together, and brass where the arms meet the walls.
    On the hats his hands tick. In the long holds a wave goes through him. The voice is the triangle, his head."""
    mv = SOLO.at(m.pos, "lock", ticks(m))
    if "ceiling" in r.want:
        mask, hands = giant(mv)
        light = .30 + .70 * body(m) if mv.age > .1 or mv.soft < .5 else 1.0
        r.ceiling += flesh(mask, hands, "r", light, .55 * mv.blow(.05))
        if mv.i == 0:                                      # the drop: before he opens, all of the ceiling is his chest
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
    """The bass is a machine that takes one step an eighth: one arm at a time, one strip further, first to the back wall and home again, then (it has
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


# ── 20:3-24: he comes back, the drums begin to roll ───────────────────────────────────────
def roll(q, m, r):
    """Chopped vowels on every beat and sixteenths on the drums: his steps come twice as fast, and what rolls runs along the walls."""
    mv = SOLO.at(m.pos)
    n, ago, v = m.last("snare")
    if "ceiling" in r.want:
        mask, hands = giant(mv)
        r.ceiling += flesh(mask, hands, "r", .35 + .65 * body(m) if mv.age > .1 or mv.soft < .5 else 1.0, .4 * mv.blow(.05))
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
    """The band stops and he goes on talking. Only his head is lit. Something low comes up from the back wall and is cut off."""
    talk(r, m)
    x = ease(m.beat, 94, 95) * (m.beat < 95.1)
    if x > 0:
        r.ceiling += np.clip((ROWS - 7.6 + 1.7 * x) / .7, 0, 1)[..., None] * VERMILION * (.35 * x) * m.level("bassline")
    _, ago, _ = m.last("kick")
    if ago < .2:
        r.ceiling += (cover(UPX, UPY, fists(bones(POSES["crane"])), np.full(2, .1, np.float32)) * fade(ago, .08))[..., None] * VERMILION


# ── 25-26: the horns alone ────────────────────────────────────────────────────────────────
BLOWN = [(1.2, -.62), (4.4, .62), (1.2, -.2), (2.6, .5), (1.2, .62), (.4, -.62), (1.2, .2), (3.2, 0)]        # strip and place of each chord: high is at the booth


def brass(q, m, r):
    """Funk in the dark. Every chord is one block of brass with nothing around it; the last one slides out from under itself, over all heads and out at the back."""
    i, ago = since(HORNS, m.pos)
    kick = m.pos - T.time(25)
    if i < 0 or kick < BEAT * .4:                          # the blow that shuts everybody up
        b = squeezed(bones(POSES["star"]), .75 * (1 - snap(kick / .2)) + .02)
        r.ceiling += cover(UPX, UPY, b, THICK_UP)[..., None] * WHITE * fade(kick, .1)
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
    """Every kick is a step of the blue one, with his head at the booth; every snare the answer of the red one, who dances with his head at the back wall. Whoever
    is not dancing stands there, nearly dark, as he was hit. He holds as long as the bass holds."""
    mv = BATTLE.at(m.pos, "lock", ticks(m) * .7)
    falling = m.pos < T.time(27)
    n, ago = since(FALLS, m.pos)
    light = .22 + .78 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    if m.pos > T.time(42, 3.6):
        light *= .5
    if "ceiling" in r.want:
        blow = min(1.0, m.level("music") * 1.3) * (not falling and since(HORNS, m.pos)[1] < .23)
        mask, hands = giant(mv, mv.who == "r")
        lit = flesh(mask, hands, mv.who, light * (1 - .88 * blow), (.75 if mv.big else .4) * mv.blow(.05))
        if falling:                                        # the stab falls: down his whole length to the feet
            front = 8.5 * ease(ago, .02, .19)
            lit = lit * (.25 + .75 * np.exp(-((ROWS - front) / 2.2) ** 2))[..., None] + (np.exp(-((ROWS - front) / .7) ** 2) * (ago < .2))[..., None] * INK[mv.who] * .8
        r.ceiling += lit
        if mv.i > 0 and not blow and not falling:
            other = cover(UPX, UPY if mv.who == "r" else 1 - UPY, bones(BATTLE.pose[mv.i - 1]), THICK_UP)
            r.ceiling += (other * (1 - mask))[..., None] * INK[mv.old] * (.10 if mv.old != mv.who else 0)
    if "triangle" in r.want:
        nod(r, mv.who, mv.age, .06 + .94 * mv.soft)
        r.triangle += (.12 * light) * INK[mv.who]
        talk(r, m, BRASS, .9)
    if not falling:
        horns(r, m)
    r.strobe = falling or (mv.big and mv.age < .25 and mv.i > 3)
    corners(r, mv)


# ── 43-50: elbows ─────────────────────────────────────────────────────────────────────────
def elbows(q, m, r):
    """The whole room does what hands do in tutting: right angles. Kick: the elbow over us points to the back wall, snare: to the booth. From 47 on the angles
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


# ── 51-66, drop 2b: the circle ────────────────────────────────────────────────────────────
def cypher(q, m, r):
    """When it gets serious people make a circle, and the one who can do something goes into the middle. The kick throws the circle open from the spot over the
    crowd to the walls, the snare pulls it shut. In between it holds, as long as the bass holds, and turns by one man. 51 and 59: one blow, and for six beats it opens."""
    mv = CYPHER.at(m.pos, "lock")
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
        if ago < min(.4, mv.age - .05) and m.bar < 66.5:   # the voice, when it gets a word in, throws it wider and closer, syllable by syllable
            size = .40 + (.34 if n % 2 else 0) + .1 * fade(ago, .05)
    if mv.wave is not None:
        turn += (pi / 4) * ease(mv.wave)
    if "ceiling" in r.want:
        x = np.clip((wide - np.abs(ring(0, 0) - size)) / .07 + .5, 0, 1)
        men = .22 + .78 * np.clip(np.cos((4 if who != "r" else 2) * (RING_AT - turn)) * 6 + 1.6, 0, 1)
        x = x * (men if size > .3 else 1)
        if alone:
            light = min(light, .8) * mv.blow(.16)
        r.ceiling += x[..., None] * (INK[who] * light + HOT[who] * (.8 if mv.big else .4) * mv.blow(.06))
        core = np.clip((.30 - ring(0, 0)) / .07 + .5, 0, 1)            # and who is in the middle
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
    if "movers" in r.want:                                 # the spots go round with it, man by man
        if who == "g":
            at = (mv.age / BEAT * 2) % 12 if slow else (mv.i * 3) % 12
            d = np.abs((np.arange(12) - at + 6) % 12 - 6)
            crowd(r, np.clip(1.6 - d, 0, 1) * .9 * light, "g")
        else:
            corners(r, mv, 0 if alone else light)


# ── 67-74: the wave ───────────────────────────────────────────────────────────────────────
def liquid(q, m, r):
    """No drums. Every new chord is a wave that goes in at the fingertip over the booth and through one pair of arms after the other, slower the further it gets;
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
    """A word that is held is his whole head in brass, for as long as it is held, as loud as it is."""
    if m.sings():
        i, ago, long = said(m)
        x = min(1.0, m.level("voice", .05) * .8 + .45) * (ago < long + .3)
        r.triangle = r.triangle * (1 - x) + x * (.5 + .5 * SIDES[i % 3])[:, None] * BRASS


# ── 75-82: bone by bone ───────────────────────────────────────────────────────────────────
CLICKS = np.array(sorted([T.time(b, x) for b in range(75, 79) for x in (1, 2, 3, 4)]))
ORDER = [7, 9, 6, 8, 0, 1, 2, 4, 3, 5, 10]                 # from the feet to the head


def rebuilt(q, m, r):
    """A click on every beat, and each puts one more bone in its place, from the feet at the back wall to the head. When he is whole (79) the kick comes, and he moves:
    only on the beat, only one shape at a time, like somebody who tries out his arms."""
    n, ago = since(CLICKS, m.pos)
    chord = m.pos - T.time(75)
    if m.bar < 79:
        b, have = bones(POSES["tee"]), min(11, n + 1)
        shut = max(0, n - 11)
        light = .34 + .10 * shut * fade(ago, .15)
        if "ceiling" in r.want:
            old = ORDER[:have - 1] if n < 11 else ORDER
            if old:
                r.ceiling += cover(UPX, UPY, b[old], THICK_UP[old])[..., None] * COBALT * light
            if n < 11:
                new = [ORDER[have - 1]]
                r.ceiling += cover(UPX, UPY, squeezed(b[new], 1.0), THICK_UP[new] * (1.8 - .8 * snap(ago / .12)))[..., None] * (SHEEN * .7 + WHITE * .5 * fade(ago, .08))
            else:
                lay(r, cover(UPX, UPY, fists(b), np.full(2, .09, np.float32)) * fade(ago, .2), BRASS)
            if chord < BAR:                                # 75:1, the only big chord: he is there for a moment, all of him
                r.ceiling += COBALT * (.40 * fade(chord, .5))
        mv = None
    else:
        mv = CLIMB.at(m.pos, "tee")
        if "ceiling" in r.want:
            mask, hands = giant(mv)
            heavy = int(m.beat) % 2 == 0
            r.ceiling += flesh(mask, hands, "b", .5 + .3 * ease(m.bar, 79, 83) + (.35 if heavy else .12) * mv.blow(.12), .35 * mv.blow(.05))
            r.ceiling += (ends(.12) * (not heavy) * mv.blow(.1))[..., None] * BRASS * .8
    if "triangle" in r.want:
        a = ago if mv is None else mv.age
        r.triangle += (CORNER * (.15 + .7 * fade(a, .12)))[:, None] * SHEEN + .06 * COBALT
        long_words(r, m)
    if "movers" in r.want:
        k = n if mv is None else mv.i
        a = ago if mv is None else mv.age
        crowd(r, [.6 * fade(a, .22) * (j == (k * 5) % 8) for j in range(12)], "b")


# ── 83-90: the whole crew ─────────────────────────────────────────────────────────────────
def crew(q, m, r):
    """Now every strip is one of them. Each snare throws all arms to the other side, the odd ones left, the even ones right; the kick goes through the middle, where
    all of them have their hearts. They reach further every two bars, blue, then red, then brass, and in 90 they pull everything to the booth."""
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
    x = ACROSS * side * np.where(ROWS % 2 == 0, 1, -1)     # 1 is where this one's hand is going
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


# ── 91-92 (2:32): he falls ────────────────────────────────────────────────────────────────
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
    """The horns stand up. One blow, and he stands there in brass for a whole bar; then the line falls down eight steps and he with it, and climbs again, and
    the kicks begin to run: sixteen to the bar, and from the back wall to the booth the room fills up behind him."""
    mv = GOLDEN.at(m.pos, "lock")
    light = .30 + .70 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    if "ceiling" in r.want:
        mask, hands = giant(mv)
        r.ceiling += mask[..., None] * (BRASS * light + WHITE * (.9 if mv.big else .35) * mv.blow(.07)) + hands[..., None] * WHITE * .4 * light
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
    GAPS = GAPS * (1 - .75 * np.exp(-((np.abs(ACROSS) - _x) / .022) ** 2))                  # where the joints are: thin dark lines
GAPS = GAPS.astype(np.float32)


def through(mv):
    """How far the wave is that starts at the left fingertip on the screen (-2 .. 0) and then goes through all eight strips (0 .. 8), and beyond."""
    if mv.soft < .5:                                       # no time for it: it is there at once
        return 9.0
    return -2 + 11 * min(1.0, mv.age / min(.65 * mv.long, 1.1 * BEAT))


def spine(r, mv, light=1.0):
    """The moment of the blow: everybody is drawn together in the middle, from the booth to the back wall."""
    x = mv.blow(.055) * light
    if x > .02:
        lay(r, np.clip((.20 + .25 * (1 - snap(mv.age / .1)) - np.abs(ACROSS)) / .05 + .5, 0, 1) * x, WHITE)


def finale(q, m, r):
    """Four times four bars, each a bigger idea than the last.
      97  the wave. It starts at the left fingertip on the screen, leaves it on the right, and runs through all eight strips. Behind it the room is in the
          colour of whoever has just been hit, before it still in that of the other one
     101  the room is light, and he is the only thing that is dark
     105  the body of the song is cut into eighths, and so is he: one half of him light on black, the other black on light, and every cut turns it round
     109  all of it: the wave comes from both ends, and he stands in it
    At 100:3.2 and 104:3.2 the band stops for the voice, and for those few beats he is what he was in the beginning: light on black."""
    part = min(3, int((m.bar - 97) // 4))
    mv = CREW.at(m.pos, "lock", ticks(m) * .7)
    light = .20 + .80 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    ink, was = INK[mv.who], INK[mv.who if mv.big else mv.old]                    # what the wave has not reached yet is still in the old colour
    alone = 100.55 <= m.bar < 101 or 104.55 <= m.bar < 105                          # the band stops for him: light on black again
    if "ceiling" in r.want:
        if alone:
            r.ceiling += flesh(*giant(mv), "r", .85, .4 * mv.blow(.05))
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
            mask, hands = giant(mv, mv.who == "r")
            r.ceiling += ((1 - mask) * GAPS)[..., None] * (ink * light * .72 + HOT[mv.who] * .35 * mv.blow(.06) * (mv.long > .6 * BEAT))
            lay(r, hands, EDGE[mv.who] * light)
        elif part == 2:
            mask, hands = giant(mv)
            cut, ago = since(CHOPS, m.pos)
            right = (ACROSS > 0) == (cut % 2 == 0)
            one, two = (COBALT, VERMILION) if mv.who == "b" else (VERMILION, COBALT)
            r.ceiling += (mask * ~right * light * .6)[..., None] * two + ((1 - mask) * right * GAPS * light * .7)[..., None] * one
            lay(r, hands, BRASS * light)
        else:
            f = through(mv) * .55 + .5
            mask, hands = giant(mv, mv.who == "r")
            r.ceiling += was * light * .35
            lay(r, np.maximum(snake(f), snake(f)[::-1, ::-1]), ink * (.9 * light))
            lay(r, np.maximum(snake(f + .1, .8, .06), snake(f + .1, .8, .06)[::-1, ::-1]), HOT[mv.who] * max(.4, light))
            r.ceiling *= (1 - mask)[..., None]
            lay(r, hands, BRASS * light)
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


# ── 112:3-114: the last word, the last blow, the last fingertip ───────────────────────────
def last_word(q, m, r):
    """The band is gone. The voice has the room to itself."""
    x = fade(m.pos - T.time(112, 3), .13)
    r.ceiling += (ends(.4) * x)[..., None] * BRASS
    talk(r, m)


LEAVE = [[10], [5, 9], [4, 8], [1, 7], [0, 6], [2]]        # which bones go with each chord; the left forearm stays


def statue(q, m, r):
    """The last blow, and he stands. With every chord a piece of him goes dark, until only a fingertip is left, there where it began."""
    age = m.pos - T.time(113)
    b = squeezed(bones(POSES["star"]), pop(age))
    n = max(0, since(HORNS, m.pos)[0] - (len(HORNS) - 5))
    gone = [k for part in LEAVE[:n] for k in part]
    stay = [k for k in range(11) if k not in gone]
    light = min(1.0, m.level("music") * 1.6 + .1) * ease(m.pos, T.seconds - .1, T.seconds - 1.0)
    if n < 4:
        r.ceiling += cover(UPX, UPY, b[stay], THICK_UP[stay])[..., None] * BRASS * max(light, fade(age, .3)) * .8
        r.ceiling += (WHITE * .9) * fade(age, .10)
    hand = np.concatenate([b[3, 2:], b[3, 2:]])[None]
    lay(r, cover(UPX, UPY, hand, np.full(1, .10, np.float32)), SHEEN * light)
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
