"""Levity, "Ignition": a launch, seen from inside. You are not watching the rocket, you are in it, and the booth is the engine.

What burns here is gas, not wood: ice in the core, blue, violet, and only where the flame ends a rim of magenta and
gold. Everything the engine does, it does from the booth to the back wall, and what you see is what real engines do:

    a flame at full thrust has knots in it, bright discs that stand still in the stream (shock diamonds)
    when you accelerate, everything is pressed to the back wall
    when the engine cuts, a flame has no up any more: it becomes a ball, blue and slow, and floats
    in space there is no smoke and no glow, only black with a few hard stars

Drop 1 is ONE flame in a black room, and we look at it. Drop 2 is inside the fire: the whole ceiling burns and what
moves in it are the shock waves; between them the ship rolls on short bursts of its steering jets. After the one
look at the planet it falls home, and the fire comes the other way, from the back to the booth, in magenta.

This is the second version. The first one knew the drums. This one has heard that a single tone goes through the whole
song: a siren that steps down when the stage falls away (59 s), that hangs over both drops, that climbs while everything
burns (162, 171 s), and that is all that is left when the recording is cut off (184.5 s). That tone is a LINE. It lives on the
screen over the booth, which is the window of the capsule and its last instrument in one (ignition_screen.py): a glow wire
at first, then the core of the flame, the trace of the siren, the edge of the planet, and in the end one long line and two short ones.

THE SCORE, read off the listening desk. Places are bar:beat, the first beat is 1, a sixteenth is .25, a triplet .17.

  Who speaks                    where                                      its light
  kick, 200 to 45 Hz in 90 ms   all drops, 9-12, 29-36, 41-44              a bulge pushed down the flame, piles up at the back wall
  snare                         2 and 4; fills 15:2.5 20:4.5 32:4.5        the gold and magenta rim comes loose and flies to the walls
  hats, the "and" of the beat   14-17 19-22 25-36 48-65                    a glint at the walls, another strip each time; in space a star
  low notes and thumps          1-4, 6-8 (F#2 low, C#3 high), never seen   valves over the booth: the low note on one side, the high one on the
                                in the first version                       other, as long as they last; a thump is a puff in the middle
  whistle, up before beat 2     1-8                                        the burner catches one more flame, the wire glows longer
  bass that dives               5:1 9:1 37:1 41:1, 46:1                    a wave to the back wall; on the screen the line sinks
  stutter, triplets, THREE ways only the top is cut: 13:4-14 16 22:2 25:3-27:2    the white core is chopped, the blue stays
                                only the bass is cut: 20:1 27:3                    the blue is chopped into rungs, the core stays
                                all of it: 17:1 22:3                               black between them
  the siren                     23 24 25-27 55-56 58 60 62-65 68-70        the line, on the screen and on both sides of the triangle
  talking, one mouth            12:3 13:2 15:2 18:2 45 49-53 at 1 and 4.5  the line opens; the triangle carries it out into the room
  a shout, the loudest single   47:4.52 50:1.51 60:1.52                    a fireball that bursts out of the booth, and it is out
  the bass opens its mouth      48 54 60 64, beat 3.9                      the fire is torn open from the middle: black inside, white lips
  many voices                   57, ten stabs, answered by nobody before   curtains of light, one here, one there, call and answer
  laser, 131 Hz to 2.6 kHz      54:1.25 and 64:1.25, 0.5 s                 leaves the screen at the top and climbs over all heads to the back
  five zips                     59:1.34 1.52 1.66 1.79 1.9                 five single strips
  bass that slides up           61:1.5, 53 to 110 Hz                       the slab that is pulled to the booth
  two last steps of the bass    65:1, 65:3 with the siren going up         the straight line begins to swing: a white river over the whole room
  comb filter falling           55:3 and 65:3                              dark bands that run through the fire
  mic keyed, beeps              70:1.8 long (E flat), 3.46 and 3.92 short  one long line; two short ones, and the pilot flame is lit again

  Silence, black everywhere: 12:3.19 13:2.2 15:3.2 15:3.68 45:3.42 47:4.3 49:2.44 49:3.44 51:2.42 53:3.42 57:1.42 57:2.31 59:2.44 59:3.44 61:1.42 61:2.44 61:3.44 63:2.46
  Loops: 19-20 is 13-14, but the talk is gone, the bass stutters and the flame has learned to steer. 25-28 is 13-16 with half of its bass bitten out: two engines instead
  of one. 58-64 is 48-54 with the siren on top and triplets in the fire: gold teeth at the walls. 28 is the turn: the bass is gone at once.

For three minutes you are inside. In the last four seconds you stand on the ground and see a small light climb away,
from the window over everybody to the back wall: it is the pilot flame that went. It calls once, long; a new one answers, twice, short.
"""
from __future__ import annotations

from math import exp, log2, pi, sin

import numpy as np

from ..room import LEDS, MID, STRIPS, TRI_RING, TRI_SIDE, TRI_TIP, TRI_X, U
from .show import Room, Scene
from .tune import CURVE_FPS, Tune

ABOUT = "A launch seen from inside: blue gas flames with knots of light, weightless fire that turns into floating balls, a fall home, and one line of light that is there from the first second to the last."
SCREEN = True                                              # the window: ignition_screen.py
T = Tune("ignition")

# ── colours ───────────────────────────────────────────────────────────────────────────────
c3 = lambda *x: np.array(x, np.float32)  # noqa: E731
ICE, BLUE, VIOLET = c3(.62, .88, 1), c3(0, .13, 1), c3(.30, 0, 1)
MAGENTA, GOLD = c3(1, 0, .34), c3(1, .42, .04)
SIGNAL = c3(.02, .36, 1)                                   # voices: any whiter and the walls turn grey
GLARE = c3(.86, .93, 1)                                    # impacts only


def _ramp(*stops):
    """The colours of one fire by heat: 0 black, 1 the brightest colour it has, 1.3 the core."""
    at = [s[0] for s in stops]
    return np.stack([np.interp(np.linspace(0, 1.3, 256), at, [s[1][i] for s in stops]) for i in range(3)], 1).astype(np.float32)


K0 = (0, (0, 0, 0))
GAS = _ramp(K0, (.2, (.020, 0, .055)), (.42, (.07, 0, .36)), (.70, (.01, .07, .86)), (1, (0, .26, 1)), (1.12, (.25, .68, 1)), (1.3, GLARE))
PLASMA = _ramp(K0, (.2, (.018, 0, .06)), (.42, (.07, 0, .42)), (.70, (.11, 0, .95)), (1, (.15, .07, 1)), (1.12, (.38, .5, 1)), (1.3, GLARE))
HEAT = _ramp(K0, (.2, (.045, 0, .05)), (.42, (.23, 0, .30)), (.70, (.60, 0, .76)), (1, (.78, 0, .92)), (1.12, (.95, .36, 1)), (1.3, GLARE))
AIR = _ramp(K0, (.2, (0, .008, .05)), (.42, (0, .04, .28)), (.70, (0, .14, .75)), (1, (0, .36, 1)), (1.12, (.2, .7, 1)), (1.3, GLARE))


def dye(h, fire, other=None, u=0.0):
    if other is not None and u > 0:
        fire = fire + (other - fire) * min(u, 1.0)
    h = np.asarray(h)
    if h.shape == (STRIPS, 1):
        h = np.broadcast_to(h, (STRIPS, LEDS))
    return fire.take((np.clip(h, 0, 1.3) * (255 / 1.3)).astype(np.int32), 0)


def put(canvas, k, color):
    """Lay light over what is there instead of adding to it: gold on blue would be grey."""
    k = np.clip(k, 0, 1)[..., None]
    canvas *= 1 - k
    canvas += k * color


# ── places ────────────────────────────────────────────────────────────────────────────────
ROW = np.arange(STRIPS, dtype=np.float32)[:, None]         # 0 over the booth .. 7 at the back wall
W = U[0].astype(np.float32)[None]                          # -1..1 across
RNG = np.random.default_rng(90)
TIP = np.abs((TRI_RING - 2 / 3 + .5) % 1 - .5) * 2         # along the triangle: 0 at its tip, 1 in the middle of the booth edge
SIDES = TRI_SIDE != 0
STARS = [(int(s), float(x), float(b)) for s, x, b in zip(
    (0, 1, 1, 2, 3, 3, 4, 5, 5, 6, 7, 7), (.55, -.62, .2, .82, -.25, .48, -.85, .1, -.5, .7, -.12, .93), RNG.uniform(.35, 1, 12))]
DICE = RNG.uniform(0, 1, (64, 3))


def ease(x, a=0.0, b=1.0):
    x = min(1.0, max(0.0, (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


def soft(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# ── the song, by hand: {bar: beats}, the first beat is 1 ──────────────────────────────────
def beat_(bar, beat=1.0):
    """Beats since the song began."""
    return (bar - 1) * 4 + beat - 1


def _beats(table):
    return np.array(sorted(beat_(bar, b) for bar, bs in table.items() for b in bs))


_all = lambda a, b, bs: {k: bs for k in range(a, b)}  # noqa: E731
KICKS = _beats(_all(9, 11, (1, 2, 3, 4)) | _all(13, 15, (1, 3)) | {15: (1, 3, 3.5, 3.82), 16: (1, 3), 17: (1, 3), 18: (3, 4), 19: (1, 2.83, 3, 3.5, 4.84), 20: (1, 3, 4.3)} | _all(21, 26, (1, 3)) | {23: (1,)}
               | {26: (1, 3, 4.3)} | _all(27, 33, (1, 3)) | {33: (1, 3, 3.5), 34: (1, 3), 35: (1, 3, 3.5), 36: (1, 3)} | _all(41, 45, (1, 2, 3, 4)) | {45: (1,), 46: (1,), 47: (4.52,)}
               | {48: (1, 3, 3.9), 49: (1, 3, 3.86), 50: (1, 2, 2.96), 51: (1, 3, 4), 52: (1, 2, 3), 53: (1, 3), 54: (1, 3, 3.9), 55: (1, 3), 56: (1,), 57: (1,)}
               | {58: (1, 3), 59: (1, 3, 3.86), 60: (1, 2, 3, 3.9), 61: (1, 3, 4), 62: (1, 3), 63: (1, 3), 64: (1, 3), 65: (1, 3), 66: (1,)})
SNARES = _beats(_all(1, 9, (2, 4)) | {13: (4,), 14: (2, 4), 15: (2, 2.5, 3.98), 16: (2, 4), 17: (2,), 19: (2, 4), 20: (2, 4, 4.5), 21: (2, 4), 22: (2, 4)} | _all(25, 32, (2, 4))
                | {32: (2, 4, 4.5)} | _all(33, 37, (2, 4)) | {47: (4,)} | _all(48, 56, (2, 4)) | _all(58, 65, (2, 4)) | {65: (2,)})
_and = (1.5, 2.5, 3.5, 4.5)
HATS = _beats({13: (4.5,), 14: (1.5, 2.5, 4.5), 15: (1.5, 4.5), 16: (1.5, 2.5, 4.5), 19: (1.5, 2.5), 21: (1.5, 2.5, 3.5, 4.5), 22: (1.5, 2.5), 25: (3.5, 4.5), 26: (1.5, 2.5, 3.5), 27: _and, 28: (1.5, 2.5, 3.5, 4.5)} | _all(29, 37, _and)
              | {48: (2.5, 3.5, 4.5), 50: (2.5, 3.5, 4.5), 52: (2.5, 3.5, 4.5), 54: (2.5, 3.5, 4.5), 55: (1.5, 2.5, 3.5, 4.5), 58: _and, 60: (2.5, 3.5, 4.5), 62: _and, 64: (2.5, 3.5, 4.5), 65: (1.5, 2.5)})
# low notes of the intro: (beat, how long, -1 the low one, 1 the high one, 0 a thump without a note)
_v1 = ((1, .5, -1), (1.5, .3, 1), (2.5, .12, 0), (2.77, .2, 1), (3, 1, -1), (3.5, .2, 0), (4.51, .15, 0), (4.77, .23, -1))
_v2 = ((1, .25, 1), (2.51, .15, 0), (2.77, .23, -1), (3.01, .3, 1), (3.53, .15, 0), (3.78, .65, 1), (4.51, .15, 0), (4.76, .15, 0))
_v7 = ((1, .5, -1), (1.5, .3, 1), (2.24, .1, 0), (2.77, .2, 1), (3, 1, -1), (3.5, .2, 0), (4.51, .15, 0), (4.77, .23, -1))
VALVES = {1: _v1, 2: _v2, 3: _v1, 4: _v2, 5: ((2.25, .1, 0), (2.75, .1, 0), (3.49, .1, 0), (4.99, .2, 0)), 6: _v2[1:], 7: _v7, 8: _v2}
VALVES = np.array([(beat_(bar, b), long, side) for bar, v in VALVES.items() for b, long, side in v])
# the stutter: triplets of sixteenths from .. to, and what it cuts
STUTTER = [(beat_(bar, a), beat_(bar, z), what) for bar, a, z, what in (
    (13, 4.17, 5, "core"), (14, 1.17, 3, "core"), (16, 1.33, 3, "core"), (16, 4.17, 5, "core"), (17, 1.17, 3, "all"), (20, 1.17, 3, "body"), (22, 2.17, 3, "core"), (22, 3.17, 5, "all"),
    (25, 3.17, 5, "core"), (27, 2.17, 3, "core"), (27, 3.17, 5, "body"), (28, 2.17, 3, "core"),
    (58, 2.33, 5, "core"), (60, 2.33, 5, "core"), (62, 2.33, 5, "core"), (64, 2.33, 4.85, "core"))]
STAIRS = [(beat_(14, 2.3), beat_(14, 3)), (beat_(19, 4.5), beat_(19, 4.85))]          # a scale of dots runs up
TALK = _beats({12: (3, 3.5, 4, 4.5), 13: (2, 2.29, 2.54), 15: (2, 2.33, 2.5), 18: (2, 2.34, 3.24, 3.4, 3.79), 45: (1.27, 2.27, 2.54, 3.17), 47: (4.1,), 49: (4.5, 4.88), 51: (4.4, 4.52, 4.82), 53: (4.29, 4.48, 4.66), 59: (4.56, 4.8), 63: (1.55, 1.8, 4.13, 4.33, 4.49, 4.75)})
CHIRPS = _beats({31: (3.52, 3.62), 32: (1.9,)})                          # a bird, or a satellite
SPARKS = _beats({45: (4.35, 4.52, 4.64, 4.84)})
CLOUDS = _beats({37: (2, 2.31, 2.79, 3.49, 3.75, 4), 38: (1, 1.76, 2, 3.02, 3.52, 4, 4.74), 39: (1, 1.74, 2, 2.75, 3, 3.5, 4, 4.6), 40: (1, 1.81, 2, 3, 3.89, 4)})   # noise far away: lightning
STABS = _beats({57: (1.26, 1.51, 1.78, 2, 2.48, 2.85, 3.03, 3.51, 3.82, 4.09)})
SYLLABLES = _beats({66: (1.65, 2.05, 2.4, 2.82, 3.16, 3.63, 4.19, 4.61), 67: (1.03, 1.44, 1.74, 2.55, 2.75, 3.13, 3.85, 4.21), 68: (1.65, 2.41, 2.79, 3.21, 3.68, 3.92, 4.41, 4.75),
                    69: (1.36, 1.5, 2.07, 2.5, 2.81, 3.27, 3.53, 4.28, 4.72), 70: (1.04, 1.22, 1.39, 1.68)})
# the chopped bars, note by note: (from, to, what, Hz). jet: a bass note. zip: a short one that sweeps up (1) or down (-1). shout: the loudest syllables of the song. high: only top, no bass
CHOPS = {
    49: ((1, 1.31, "jet", 42), (1.33, 1.43, "zip", 1), (1.51, 1.66, "zip", -1), (1.68, 1.96, "zip", 1), (2, 2.42, "jet", 53), (2.53, 2.94, "jet", 53), (3, 3.42, "jet", 62), (3.5, 3.83, "jet", 62), (3.86, 3.97, "jet", 45), (4, 4.47, "jet", 62), (4.5, 4.92, "high", 0)),
    50: ((1, 1.46, "zip", -1), (1.51, 1.86, "shout", 0)),
    51: ((1, 1.31, "jet", 42), (1.33, 1.46, "zip", 1), (1.54, 1.93, "jet", 53), (2, 2.41, "jet", 53), (2.52, 2.97, "jet", 75), (3, 3.5, "jet", 70), (3.55, 3.62, "jet", 70), (3.66, 3.73, "jet", 70), (3.76, 3.95, "jet", 70), (4, 4.35, "jet", 45), (4.4, 5, "high", 0)),
    52: ((1, 1.62, "zip", -1), (1.66, 1.76, "zip", 1), (1.78, 1.95, "zip", -1)),
    53: ((1, 1.31, "jet", 42), (1.33, 1.46, "zip", 1), (1.52, 1.66, "zip", -1), (1.68, 1.96, "zip", 1), (2, 2.48, "jet", 53), (2.53, 2.97, "jet", 53), (3, 3.41, "jet", 62), (3.51, 3.92, "jet", 62), (4, 4.12, "jet", 80), (4.12, 5, "high", 0)),
    59: ((1, 1.3, "jet", 45), (1.34, 1.46, "zip", 1), (1.52, 1.62, "zip", 1), (1.66, 1.75, "zip", 1), (1.79, 1.87, "zip", 1), (1.9, 1.98, "zip", 1), (2, 2.42, "jet", 53), (2.52, 2.94, "jet", 53), (3, 3.42, "jet", 62), (3.52, 3.83, "jet", 62), (3.86, 3.97, "jet", 45), (4, 4.54, "jet", 62), (4.56, 5, "high", 0)),
    60: ((1, 1.46, "zip", -1), (1.52, 1.88, "shout", 0)),
    61: ((1, 1.4, "jet", 53), (1.51, 1.87, "slide", 0), (1.98, 2.42, "jet", 53), (2.52, 2.92, "jet", 53), (3, 3.42, "jet", 62), (3.55, 3.93, "jet", 62), (4, 4.33, "jet", 45), (4.33, 5, "high", 0)),
    63: ((1, 1.53, "jet", 53), (1.55, 1.97, "high", 0), (2, 2.45, "jet", 53), (2.52, 2.93, "jet", 75), (3, 3.45, "jet", 65), (3.52, 3.92, "jet", 70), (4, 4.12, "jet", 80), (4.12, 4.47, "high", 0), (4.49, 5, "high", 0))}
# silence to the hundredth, in seconds
HOLES = np.array(((30.78, 30.985), (32.80, 32.835), (38.80, 38.99), (39.13, 39.205), (118.93, 119.29), (124.86, 125.0), (128.95, 129.005), (129.625, 129.66), (134.255, 134.34), (140.255, 140.335),
                  (149.6, 149.665), (150.2, 150.31), (155.61, 155.67), (156.265, 156.34), (160.26, 160.34), (160.945, 161.0), (161.595, 161.67), (166.285, 166.325), (184.52, 184.53)))


# ── the lines, by hand: strokes of (bar, beat, Hz) ────────────────────────────────────────
SIREN = (
    ((13, 1.05, 490), (13, 1.2, 640), (13, 1.35, 735), (13, 1.7, 765), (13, 1.85, 1150), (13, 2, 2000)),                                                            # the yowl of the first beat
    ((23, 1.3, 1113), (23, 3, 1113), (23, 3.15, 989), (24, 1, 989), (24, 1.13, 882), (24, 3, 882), (24, 3.2, 833), (24, 4.1, 833), (24, 4.5, 600), (24, 4.85, 250)),      # the stage falls away
    ((25, 3.3, 1113), (26, 1.65, 1113)), ((26, 2.05, 1113), (26, 3.95, 1113)), ((27, 1.05, 700), (27, 1.12, 880), (28, 1, 880)),
    ((55, 1.1, 550), (55, 1.4, 790), (55, 1.5, 880), (55, 3, 880), (55, 3.25, 940), (55, 3.5, 988), (56, 1, 988), (56, 1.25, 1107), (56, 4.6, 1107), (57, 1, 980)),
    ((57, 1.5, 418), (57, 3.2, 1120)), ((57, 4.35, 316), (57, 4.6, 398), (57, 4.75, 442), (58, 1, 510), (58, 1.5, 548), (58, 4, 555), (58, 4.2, 620), (58, 4.5, 725), (59, 1.3, 740)),
    ((59, 4.25, 486), (59, 4.5, 510), (59, 4.75, 661), (60, 1, 890), (60, 1.8, 918), (60, 2.1, 870), (60, 2.6, 830), (60, 3, 770), (60, 3.5, 742), (61, 1, 740)),
    ((61, 4.1, 690), (61, 4.3, 743), (62, 1, 745), (62, 1.5, 879), (62, 2, 1050), (62, 2.3, 1107), (63, 1, 1107)),
    ((63, 3.6, 1300), (63, 3.7, 1660), (64, 1, 1665)),
    ((64, 2.05, 872), (64, 2.5, 850), (64, 2.75, 790), (64, 3, 750), (64, 3.3, 739), (65, 1, 739)),
    ((65, 1.1, 518), (65, 1.25, 600), (65, 1.5, 770), (65, 1.7, 880), (65, 3, 882), (65, 3.3, 930), (65, 3.5, 986), (66, 1, 986)),
    ((66, 1.3, 1107), (68, 1, 1107), (68, 3, 622), (70, 1.25, 622), (70, 1.3, 500), (70, 1.4, 490), (70, 1.45, 622), (70, 1.5, 743), (70, 1.56, 640), (70, 1.6, 489), (70, 1.65, 352), (70, 1.7, 482), (70, 1.76, 600), (70, 1.79, 622), (70, 2.81, 622)),
    ((70, 3.46, 1480), (70, 3.67, 1480)), ((70, 3.92, 1480), (70, 4.13, 1480)))
LASER = (
    ((54, 1.2, 131), (54, 1.25, 210), (54, 1.4, 500), (54, 1.5, 800), (54, 1.6, 1200), (54, 1.75, 1800), (54, 1.9, 2350), (54, 2, 2600)),
    ((64, 1.2, 131), (64, 1.24, 232), (64, 1.4, 320), (64, 1.48, 450), (64, 1.56, 665), (64, 1.64, 1109), (64, 1.72, 1558), (64, 1.8, 1897), (64, 1.88, 2223), (64, 1.98, 2600)))
_dive = lambda bar: ((bar, 1, 133), (bar, 1.5, 89), (bar, 2, 65), (bar, 2.5, 52), (bar, 3, 42), (bar + 1, 1, 42))  # noqa: E731
_sink = lambda bar, top: ((bar, 1, top), (bar, 1.5, .77 * top), (bar, 2, .7 * top), (bar, 3, .55 * top), (bar, 4, .44 * top), (bar, 4.75, 42), (bar + 1, 2, 34))  # noqa: E731
BASS = (
    _sink(5, 121), _dive(9), ((10, 1, 62), (10, 3, 62)), ((10, 3.02, 69), (11, 1, 69)),
    ((11, 1.02, 47), (11, 3, 60), (11, 3.5, 63), (11, 4, 73), (11, 4.5, 97), (12, 1, 133), (12, 1.5, 199), (12, 2, 291), (12, 2.5, 419), (12, 3, 580)),       # everything glides upward
    ((25, 1.2, 60), (25, 1.35, 80), (25, 1.5, 92), (25, 1.75, 91), (25, 1.85, 80), (25, 1.97, 58)),                                                                  # the starter turns over once
    ((28, 3.15, 51), (28, 3.7, 61), (28, 4.2, 72), (28, 4.7, 88), (29, 1, 97)),
    _sink(37, 114), _dive(41), ((42, 1, 62), (42, 3, 62)), ((42, 3.02, 69), (43, 1, 69)), ((43, 1.02, 42), (44, 1, 42)), ((44, 1.02, 62), (44, 3, 62)), ((44, 3.02, 69), (45, 1, 69)),
    ((46, 1, 103), (46, 1.5, 84), (46, 2, 71), (46, 2.5, 62), (46, 3, 53), (46, 3.5, 47), (46, 4, 42), (47, 2.5, 42)),
    ((61, 1.5, 53), (61, 1.6, 62), (61, 1.7, 75), (61, 1.8, 93), (61, 1.88, 110)),
    ((69, 1, 42), (69, 2.5, 47), (69, 3, 53), (69, 4, 62), (69, 4.5, 70), (70, 1, 86), (70, 1.5, 114), (70, 1.7, 135)))
MELODY = (                                                                                                                                                           # 33 to 36, half a voice, half a bell
    *(((b, 1, 352), (b, 1.25, 367), (b, 1.5, 334), (b, 1.95, 326)) for b in (33, 35)), *(((b, 2.15, 480), (b, 2.3, 500), (b, 3, 543), (b, 3.45, 553)) for b in (33, 35)),
    *(((b, 4, 293), (b, 4.25, 333), (b, 4.42, 345), (b, 4.5, 502), (b, 4.8, 546), (b + 1, 1, 448)) for b in (33, 35)), *(((b, 1.15, 250), (b, 1.7, 249), (b, 2, 224), (b, 2.5, 223), (b, 2.75, 266), (b, 3.05, 277)) for b in (34, 36)),
    *(((b, 3.2, 248), (b, 4, 246), (b, 4.25, 222), (b, 4.5, 245), (b, 4.8, 268)) for b in (34, 36)))
CLIMB = (((46, 1.2, 330), (46, 1.5, 400), (46, 2, 600), (46, 2.25, 720), (46, 3, 1100), (46, 4, 1490), (47, 1, 1840), (47, 1.6, 1840)), ((47, 2.5, 138), (47, 3, 154), (47, 3.25, 176), (47, 3.5, 231), (47, 3.75, 338), (47, 3.95, 420)))
LINE_FPS = 200


def _drawn(strokes):
    """(pitch as log2 of Hz, sounding 0..1), 200 times a second: what the hand wrote as something a pen can follow."""
    n = int(T.seconds * LINE_FPS) + 400
    t = np.arange(n) / LINE_FPS
    p, on = np.full(n, 9.0, np.float32), np.zeros(n, np.float32)
    for s in strokes:
        at = [T.time(b, x) for b, x, _ in s]
        i, j = int(at[0] * LINE_FPS), int(at[-1] * LINE_FPS) + 1
        p[i:j] = np.interp(t[i:j], at, [log2(f) for _, _, f in s])
        p[j:] = p[j - 1]                                   # it stays where it ended, and waits where it will begin
        k = i - 1
        while k >= max(0, i - 160) and not on[k]:
            p[k] = p[i]
            k -= 1
        on[i:j] = 1
    return p, on


SIREN, LASER, BASS, MELODY, CLIMB = map(_drawn, (SIREN, LASER, BASS, MELODY, CLIMB))


def line_at(m, line, low, high, delay=0.0):
    """(how high 0..1 between two pitches, sounding) `delay` seconds ago; delay may be an array: then it is a trace."""
    p, on = line
    x = np.clip((m.pos - np.asarray(delay)) * LINE_FPS, 0, len(p) - 2)
    i = x.astype(np.int32)
    return (p[i] + (p[i + 1] - p[i]) * (x - i) - log2(low)) / (log2(high) - log2(low)), on[i]


def since(m, hits):
    """(number, seconds since) of the last hit."""
    i = int(np.searchsorted(hits, m.beat + 1e-4, "right")) - 1
    return (i, (m.beat - hits[i]) * T.beat_s) if i >= 0 else (-1, 99.0)


def hits(m):
    return since(m, KICKS)[1], since(m, SNARES)[1]


def recent(m, table, seconds):
    """[(number, seconds since)] of all in the last so many seconds."""
    i, j = np.searchsorted(table, (m.beat - seconds / T.beat_s, m.beat + 1e-4), "right")
    return [(k, (m.beat - table[k]) * T.beat_s) for k in range(i, j)]


def stutter(m):
    """(what is cut, number of the triplet, 0..1 through it) or (None, 0, 0)."""
    for a, z, what in STUTTER:
        if a - 1e-4 <= m.beat < z:
            n = (m.beat - beat_(1)) * 6 + 1e-3
            return what, int(n), n % 1
    return None, 0, 0.0


def chop(m):
    """(bar, number, seconds into it, how long, what, Hz) of the note in a chopped bar, or None between them."""
    bar = int(m.bar + 1e-6)
    b = m.beat - beat_(bar) + 1
    for n, (a, z, what, hz) in enumerate(CHOPS.get(bar, ())):
        if a <= b < z:
            return bar, n, (b - a) * T.beat_s, (z - a) * T.beat_s, what, hz
    return None


def hole(m):
    return bool(((HOLES[:, 0] <= m.pos) & (m.pos < HOLES[:, 1])).any())


def flow(m, delay, curve="mid", low=.45, high=.95):
    """The sound itself as it travels: loudness `delay` seconds ago (an array of places gives a stream). A wobble becomes
    pulses that run through the room instead of a room that blinks."""
    c = T.curves[curve]
    x = np.interp((m.pos - np.asarray(delay, np.float32)) * CURVE_FPS, np.arange(len(c)), c) / 255
    return soft((x - low) / (high - low)).astype(np.float32)


# ── the flame. Every shape takes places, `row` from the booth to the back and `w` across: the screen draws the same flame from the side ──

def plume(m, width=.5, cell=2.7, shift=0.0, bend=0.0, length=8.0, x0=0.0, kick=99.0, power=1.0, shake=1.0, white=.62, cut=1.0, core=1.0, row=ROW, w=W):
    """One flame out of the booth: (heat, distance outside its rim). It bellies out and is squeezed again, every `cell` strips; in each squeeze
    stands a knot, white hot. The kick is a bulge that is pushed through it. cut, core: what is left of the body and of the knots, by place."""
    t, z = m.pos, row + .5
    belly = np.abs(np.sin(pi * (z - shift) / cell))
    front = -1 + 9.5 * kick / .30
    bulge = np.exp(-((row - front) / 1.1) ** 2) * (1 if kick < .4 else 0)
    half = width * (.34 + .8 * belly) * (.8 + .045 * z) + .42 * bulge
    half = half * (1 + shake * (.05 * np.sin(t * 31 + z * 2.1) + .04 * np.sin(t * 19 - z * 3.3)))
    d = np.abs(w - x0 - bend * (z / 7.5) ** 1.5)
    body = soft((half - d) / .22 + .3)
    knot = np.exp(-(d / .20) ** 2) * (1 - belly) ** 1.5
    stream = flow(m, row * .038)
    heat = body * (.60 + .28 * stream + .22 * bulge) * cut + (knot * (.75 + .25 * stream) + .25 * np.exp(-(d / .06) ** 2) * body) * white * core
    return heat * power * np.clip(length - row, 0, 1), d - half


def rungs(n, row=ROW, every=2, least=.12):
    """A ladder that jumps one step down the stream with each triplet: something is cut nine times a second and the room doesn't blink."""
    return np.where((np.floor(row + .5) - n) % every < 1, 1.0, least)


def chopped(m, r, row=ROW):
    """(cut, core, factor for all) for plume(): the stutter as this bar has it."""
    what, n, u = stutter(m)
    cut = core = every = 1.0
    if what == "core":
        core = rungs(n, row, 2, 0) * 1.7
    elif what == "body":
        cut = rungs(n, row, 2, .10)
    elif what == "all":
        r.strobe = True
        every = 1.15 if u < .52 else 0.0
    return cut, core, every


def pressed(m, kick, gain=1.0):
    """G-force: what the kick pushed arrives at the back wall, piles up over the full width and creeps back a little."""
    a = kick - .24
    if a < 0 or a > 1.2:
        return 0.0
    return np.exp(-(7 - ROW) / (.7 + 1.3 * a)) * exp(-a / .22) * gain * (.75 + .25 * np.sin(W * 9 + m.pos * 7))


def rim(r, out, age, gain=1.0, reach=1.5):
    """The snare: the rim of the flame comes loose, gold in front and magenta behind, and flies to the walls."""
    if not 0 <= age < .5:
        return
    x = out - reach * age / .32
    k = exp(-(age / .24) ** 2) * gain
    put(r.ceiling, np.exp(-((x + .10) / .13) ** 2) * k, MAGENTA)
    put(r.ceiling, np.exp(-(x / .055) ** 2) * k, GOLD)


def glint(m, r, gain=1.0, color=ICE):
    """The hats: a short bright line at both walls, on another strip each time."""
    i, a = since(m, HATS)
    if a < .16:
        row = (i * 3) % 8
        for s, side in ((row, 1), ((row + 4) % 8, -1)):
            put(r.ceiling[s], np.exp(-((W[0] - .85 * side) / .12) ** 2) * exp(-a / .06) * gain, color)


def stairs(m, r):
    """14:2.3 and 19:4.5, a scale runs up in no time: eight dots, one strip each."""
    for a, z in STAIRS:
        u = (m.beat - a) / (z - a)
        if 0 <= u < 1.3:
            for n in range(8):
                v = u * 8 - n
                if 0 <= v < 3.5:
                    put(r.ceiling[n], np.exp(-((W[0] - (.75 if n % 2 else -.75)) / .07) ** 2) * exp(-v / 1.1), ICE)


def stars(m, r, gain=1.0, roll=0.0, count=12, front=8.0):
    """A few, hard, and they don't twinkle: there is no air. front: only strips before this one."""
    for s, x, b in STARS[:count]:
        if s < front:
            x = (x + roll + 1.05) % 2.1 - 1.05
            r.ceiling[s] += (np.clip(1.4 - np.abs(W[0] - x) * 99.5, 0, 1) * gain * b)[:, None] * ICE


def ball(x, z, size, width=1.0):
    """A flame without gravity: a round shell with a dim heart. size in strips."""
    rho = np.hypot((W - x) / (.30 * size * width), (ROW - z) / size)
    return soft(1.5 - rho) * (.42 + .5 * np.exp(-((rho - .75) / .35) ** 2))


def flash(r, age, gain=1.0, fall=.05, color=GLARE):
    """White for a blink; what is left of it is blue: a dim white would be grey."""
    k = gain * exp(-age / fall) if age >= 0 else 0
    if k > .02:
        color = color * k ** .5 + VIOLET * .6 * (1 - k ** .5)
        r.ceiling = r.ceiling * (1 - k) + color * k
        r.triangle = r.triangle * (1 - k) + color * k


def laser(m, r, bar):
    """54 and 64: 131 Hz to 2.6 kHz in half a second. The lower half of it is on the screen; at the top it leaves the screen and climbs over all heads to the back wall, as fast as it sounds."""
    p, _ = line_at(m, LASER, 131, 2600)
    a = m.beat - beat_(bar, 1.2)
    if "ceiling" in r.want and 0 <= a < 1.1:
        front = -1.2 + 9.4 * (p - .38) / .62
        back = front - ROW
        gone = 1 - ease(a, .8, 1.05)
        put(r.ceiling, np.exp(-(W / (.10 + .05 * np.maximum(back, 0))) ** 2) * (back > -.6) * np.exp(-np.maximum(back, 0) / 2.6) * gone, BLUE)
        put(r.ceiling, np.exp(-(W / .045) ** 2) * (back > -.6) * np.exp(-np.maximum(back, 0) / 4) * gone, GLARE)
    if "triangle" in r.want and 0 <= a < 1.1 and p > .3:
        put(r.triangle, np.exp(-((TIP - 1 + ease(p, .3, .6)) / .08) ** 2) * (1 - ease(p, .6, .9)), GLARE)


# ── the triangle: a burner, a nozzle, a radio ─────────────────────────────────────────────

def pilot(m, r, gain=1.0, color=GOLD, size=.022):
    """The small light at the tip."""
    if "triangle" in r.want:
        put(r.triangle, np.exp(-(TIP / size) ** 2) * gain, color)


def burner(m, r, lit=3.0, gain=1.0, fire=GAS, teeth=45):
    """The triangle as the ring of a gas stove: little flames all along it; `lit` of its three sides burn, from the DJ's left corner."""
    if "triangle" in r.want:
        n = TRI_RING * teeth
        lick = np.abs(np.sin(pi * n)) ** 1.5 * (.75 + .25 * np.sin(np.floor(n) * 2.4 + m.pos * 11) * np.sin(np.floor(n) * 1.7 - m.pos * 7))
        r.triangle = np.maximum(r.triangle, dye(lick * gain * soft((lit / 3 - TRI_RING) * 12), fire))


def nozzle(m, r, kick, snare, gain=1.0, fire=GAS, speed=.8):
    """The engine: the ring glows with the bass as it sounds, the knots of the stream circle in it, the kick makes it white and the snare lights its rim at the tip."""
    if "triangle" not in r.want:
        return
    run = np.cos(2 * pi * (TRI_RING * 3 - m.beat * speed)) * .5 + .5
    what, n, u = stutter(m)
    if what in ("core", "body"):
        run = rungs(n, TRI_RING * 24, 2, .1)                 # the triplets jump around the ring
    h = (.28 + .5 * flow(m, TIP * .35)) * (.35 + .65 * run ** 2) + .95 * exp(-kick / .13)
    r.triangle = np.maximum(r.triangle, dye(h * gain * (what != "all" or u < .52), fire))
    if snare < .6:
        k = exp(-snare / .16) * gain
        put(r.triangle, soft((.62 - TIP) * 3 + .3) * k, MAGENTA)
        put(r.triangle, np.exp(-((TIP - .1 - snare * 1.6) / .07) ** 2) * k, GOLD)


def tone(m, r, low=480, high=1200, gain=1.0, color=GLARE):
    """The siren on the triangle: two lights, one on each side, as high (near the tip) as it sounds. The rest of the line is on the screen."""
    if "triangle" in r.want:
        p, on = line_at(m, SIREN, low, high)
        if on > 0:
            d = TIP - (.80 - .72 * p)
            put(r.triangle, np.exp(-(d / .10) ** 4) * .9 * gain * on, c3(0, 0, 0))
            put(r.triangle, np.exp(-(d / .035) ** 4) * gain * on, color)


def radio(m, r, gain=1.0, color=SIGNAL, curve="mid", low=.6, high=1.0, speed=.45):
    """A voice from far away: it comes out of the tip and runs along both sides, syllable by syllable."""
    if "triangle" in r.want:
        k = flow(m, TIP * speed, curve, low, high) * (1 - .55 * TIP) * (.55 + .45 * np.sin(TIP * 130) ** 2)
        put(r.triangle, k * gain, color)


def speak(m, r, table, gain=1.0, color=SIGNAL, reach=1.4):
    """What the ear picks out of the talking: each syllable is one short stroke that leaves the tip and runs out along both sides."""
    if "triangle" in r.want:
        for _, a in recent(m, table, .5):
            x = reach * a / .4
            put(r.triangle, np.exp(-((TIP - x + .12) / .16) ** 2) * exp(-a / .22) * gain, color)


# ── heads: what the acceleration does to a handful of spots on the walls ──────────────────
INNER, OUTER = [2, 3, 4, 5], [0, 1, 6, 7]


def spots(r, spread=1.0, y=2.36, side=52.0, sway=0.0):
    """The inner four on the back wall, `spread` apart; the outer four on the side walls."""
    h = r.heads
    h.aim(INNER, [(x * spread + sway, y, 9.0) for x in (1.5, .5, -.5, -1.5)])
    h.az[OUTER], h.dip[OUTER] = (-side - 12, -side, side, side + 12), 2.6
    h.aim(MID, [(x, 2.66, -.3) for x in (1.45, .5, -.5, -1.45)])


def fire_spots(r, kick, snare, a="blue", b="magenta", gain=1.0, spread=.5, side=52.0):
    """Kick: four spots pressed together on the back wall. Snare: the side walls."""
    if "movers" in r.want:
        spots(r, spread, side=side)
        h = r.heads
        h.dim[INNER], h.dim[OUTER] = .7 * gain * exp(-max(0, kick - .16) / .2) * (kick > .1), gain * exp(-snare / .2)
        h.dim[MID] = .7 * gain * exp(-kick / .16)
        h.paint(INNER, a)
        h.paint(OUTER, b)
        h.paint(MID, a)


def drift_spots(m, r, since_cut, gain=.22, color="blue"):
    """Weightless: the four that were pressed together let go of each other and float."""
    if "movers" in r.want:
        s = since_cut
        spots(r, .5 + .38 * ease(s, 0, 3.0), 2.36 + .12 * ease(s, 0, 2.6))
        r.heads.dim[INNER] = gain * ease(s, .1, .8)
        r.heads.paint(slice(0, 12), color)


# ══ 1. on the pad ═════════════════════════════════════════════════════════════════════════

def valves(m, r, gain=1.0):
    """The low notes under the intro: gas in the pipes over the booth. The low note (F sharp) opens the left valve, the high one (C sharp) the right one, each for as long as it
    lasts; a thump is a puff in the middle."""
    h = np.zeros((STRIPS, LEDS), np.float32)
    i = int(np.searchsorted(VALVES[:, 0], m.beat + 1e-4, "right"))
    for b, long, side in VALVES[max(0, i - 3):i]:
        a, long = (m.beat - b) * T.beat_s, long * T.beat_s
        k = exp(-a / .10) * 1.3 if side == 0 else (.70 + .55 * exp(-a / .06)) * (1 if a < long else exp(-(a - long) / .05))
        if k > .02:
            deep = 1.0 + 1.4 * ease(a, 0, .10) if side == 0 else 1.0 + 1.3 * ease(a, 0, .4)
            wide = .22 if side == 0 else .34
            if "triangle" in r.want:                             # the corner of the triangle over that pipe takes fire with it
                there = np.exp(-(TIP - (0 if side == 0 else 1)) ** 2 / .03) if side == 0 else (TRI_SIDE == 0) * soft(TRI_X * side * 1.6)
                r.triangle = np.maximum(r.triangle, dye(there * k * .62, GAS))
            h = np.maximum(h, np.exp(-(ROW / deep) ** 1.5) * np.exp(-((W - .52 * side) / wide) ** 4) * k)
    if "ceiling" in r.want:
        r.ceiling = np.maximum(r.ceiling, dye(h * gain, GAS))


def spark(m, r, gain=1.0):
    """The snare of the intro is the igniter: it jumps over a gap somewhere on the triangle and over the first strip."""
    i, a = since(m, SNARES)
    if a > .5:
        return
    if "triangle" in r.want:
        d = np.abs((TRI_RING - (i * .382 + .16) % 1 + .5) % 1 - .5)
        crackle = np.sin(TRI_RING * 900 + i) * np.sin(TRI_RING * 340 + m.pos * 60) > -.2
        put(r.triangle, (d < .075) * crackle * exp(-a / .07) * gain, GLARE)
    if "ceiling" in r.want:
        x = (i * .77) % 1.4 - .7
        put(r.ceiling, np.exp(-ROW / .55) * np.exp(-((W - x) / .16) ** 2) * exp(-a / .07) * gain, ICE)


def pilot_light(q, m, r):
    """0:00. Black, and one small light at the tip. Under it the valves open and close, low left, high right. The snare is the igniter: a spark; and every time the whistle goes
    up one more side of the burner catches."""
    t = m.pos
    lit = sum(ease(m.beat, beat_(bar, 1.5), beat_(bar, 2)) for bar in (2, 3, 4)) + .35 * ease(m.beat, beat_(1, 1.5), beat_(1, 2)) * (m.bar < 2)
    burner(m, r, lit, .55 + .25 * exp(-since(m, SNARES)[1] / .15))
    valves(m, r)
    spark(m, r)
    pilot(m, r, ease(t, .0, .5) * (.75 + .25 * sin(t * 9) * sin(t * 5.3)))
    if "movers" in r.want:
        spots(r, 1.0)


def gantry(q, m, r):
    """0:11. The sub sinks from the booth to the back and is gone: cold vapour rolling through the hall. On every snare the next pair of gantry lamps goes on at the
    walls, strip by strip toward the back: a street of small gold lights that shows where this will go. The valves go on working."""
    i, s = since(m, SNARES)
    n = int((q.beat + 1.001) // 2)                                         # lamps lit so far
    if "ceiling" in r.want:
        low = max(0.0, m.level("sub") - .1) if q.beat < 5 else 0
        fall = np.exp(-((ROW - q.beat * 1.55) / (1.0 + q.beat * .3)) ** 2) * low * 1.25 * (.75 + .25 * np.sin(W * 4 + m.pos))
        curl = np.sin(W * 3 + ROW * .8 - m.pos * .9) * np.sin(W * 1.7 - ROW * 1.1 + m.pos * .6)
        vapour = soft(curl * .8 + .1) * (.16 + .26 * flow(m, ROW * .06, "air", .35, .7)) * soft((n + .5 - ROW) * .8) * ease(q.beat, 3, 7)
        r.ceiling = dye(np.maximum(fall, vapour), GAS)
        lamps = np.exp(-((np.abs(W) - .955) / .022) ** 2)
        new = np.where(ROW == n - 1, exp(-s / .3), 0)
        put(r.ceiling, lamps * np.where(ROW < n, .5 + .5 * new, 0), GOLD)
        put(r.ceiling, np.exp(-((np.abs(W) - .9) / .16) ** 2) * new * .8 * exp(-s / .1), GOLD)
    valves(m, r)
    burner(m, r, 3, .55 + .35 * exp(-s / .12))
    pilot(m, r, .9)
    if "movers" in r.want:
        spots(r, .5)


def engine_start(q, m, r):
    """0:21. Ignition sequence. The sub dives and the first gas with it, all the way to the back; as it climbs again a flame stands in the nozzle, longer with
    every note of the bass (22.7 24.0 25.3), and each kick pumps it."""
    k, s = hits(m)
    if "ceiling" in r.want:
        b = q.beat
        dive = np.exp(-((ROW - 8 * ease(b, 0, 3.4) ** .7) / 1.3) ** 2) * (1 - ease(b, 2.4, 4.2)) * np.exp(-(W / (.4 + .15 * b)) ** 2)
        length = 1.0 + 1.4 * ease(b, 2, 2.4) + 1.4 * ease(b, 4, 4.3) + 1.6 * ease(b, 6, 6.3)
        h, out = plume(m, .30 + .012 * b, 2.4, length=length + .9 * exp(-k / .16), kick=99, power=.55 + .45 * exp(-k / .16) + .01 * b)
        r.ceiling = dye(np.maximum(h, dive * 1.05), GAS)
        rim(r, out, s, .45 * (ROW < length), .7)
        put(r.ceiling, np.exp(-((np.abs(W) - .955) / .022) ** 2) * (.5 * (ROW > length)), GOLD)
    nozzle(m, r, k, 99, .8, speed=.5)
    pilot(m, r, .8)
    if "movers" in r.want:
        spots(r, .5)


def clamps_hold(q, m, r):
    """0:27. Full thrust and it isn't allowed to go. Everything glides upward for four seconds: the flame reaches the back wall and is squeezed the higher the note goes, more knots, thinner,
    hotter, until it is a white wire over the whole room. The roll of the kick shakes it."""
    b = q.beat
    u = min(1.0, b / 6)
    if "ceiling" in r.want:
        up = ease(u, .15, 1) ** 1.3
        roll = (b * 4) % 1
        h, _ = plume(m, .62 * (1 - up) + .035, 3.4 - 1.35 * up, shift=b * .35, length=3.5 + 5 * ease(u, 0, .45), power=.72 + .5 * up, shake=1 + 2.5 * u, white=.62 + .4 * up)
        x = .05 * u * np.sin(np.floor(b * 4) * 2.4 + ROW * 1.7) * exp(-roll * 1.2)              # it rattles sideways, it doesn't blink
        if u > .3:
            h = np.maximum(h, np.exp(-((W - x) / (.12 - .085 * up)) ** 2) * (1.3 * up))
        r.ceiling = dye(h, GAS)
        put(r.ceiling, np.exp(-((np.abs(W) - .955 + .9 * up) / .03) ** 2) * (1 - up) * .8, GOLD)      # the gantry closes in on it
    if "triangle" in r.want:
        turn = b + .22 * b * b                                                                   # faster and faster
        spin = soft(np.cos(2 * pi * (TRI_RING * 3 - turn)) * 1.4 - .4 + .9 * u ** 3)
        r.triangle = dye(spin * (.55 + .65 * u), GAS)
    if "movers" in r.want:
        spots(r, .5)
        r.heads.dim[INNER] = .4 * ease(u, .5, 1)
        r.heads.paint(INNER, "blue")


def hold_breath(q, m, r):
    """0:30.7. The wire snaps. Black. A voice, very far away; a real hole; the voice again, nearer (31.0), nearer (31.3), right here (31.7)."""
    b = q.beat
    i, a = since(m, TALK)
    near = min(3, i)                                                       # 0 .. 3: which of the four calls
    radio(m, r, .35 + .18 * near, low=.5)
    speak(m, r, TALK, .45 + .18 * near)
    if "ceiling" in r.want:
        put(r.ceiling, np.exp(-(W / .012) ** 2) * exp(-b / .10), VIOLET)       # afterimage
        if near > 0:                                                         # and each lights a little more of the first strips
            h = np.exp(-ROW / (.35 + .5 * near)) * np.exp(-(W / (.12 + .17 * near)) ** 2) * exp(-a / .20) * (.6 + .15 * near)
            r.ceiling = np.maximum(r.ceiling, dye(h, AIR))
    if "movers" in r.want:
        spots(r, .5)
        for h, c in ((INNER, "blue"), (OUTER, "magenta"), (MID, "blue")):
            r.heads.paint(h, c)


# ══ 2. drop 1: one flame ══════════════════════════════════════════════════════════════════

def torn(m, a):
    """What is left of the flame when the bass stops at `a` (seconds): it is cut off at the nozzle and the rest flies out."""
    return np.clip(ROW - (m.pos - a) * 40 + .5, 0, 1)


def spits(m, r, table=TALK, color=VIOLET, gain=1.6):
    """Talking inside a drop, where the engine coughs: every syllable spits one ball of gas, each on another place."""
    if "ceiling" in r.want:
        for i, a in recent(m, table, .4):
            x, z = ((-.5, 1.5), (.45, 4), (-.2, 6), (.5, 1.5), (-.4, 4.5), (.1, 6.3))[i % 6]
            put(r.ceiling, ball(x, z, 1.2 + 4 * a) * exp(-a / .11) * gain, color)


def lift_off(q, m, r):
    """0:32. LIFT-OFF. White, then one flame through the whole room, knots standing in it. On the second beat it coughs (somebody talks: 32.66), at 38.7 it stops dead for a fifth
    of a second. From 34.1 the record stutters in triplets, but only on top: the white core of the flame is chopped, the blue stays."""
    k, s = hits(m)
    b, t = m.beat, m.pos
    first = q.beat * T.beat_s
    left = 1.0
    for a, z in ((beat_(13, 2.02), beat_(13, 2.99)), (beat_(15, 2.05), beat_(15, 2.99)), (beat_(15, 3.05), beat_(15, 3.5)), (beat_(15, 3.68), beat_(15, 3.82))):
        if a <= b < z:
            left = torn(m, T.clock.pos(a))
    burning = np.ndim(left) == 0
    r.strobe = first < 1.0 or 38.6 < t < 39.4
    cut, core, every = chopped(m, r)
    if "ceiling" in r.want:
        high = b >= beat_(16, 3)                                           # 41.3: the bass goes up a step, and the knots move together
        h, out = plume(m, .54 + .24 * q.u, 3.0 - .6 * high, length=8.5 * ease(first, -.02, .2) if first < .3 else 9, kick=k, cut=cut, core=core)
        r.ceiling = dye(np.maximum(h, pressed(m, k, 1.0)) * left, GAS)
        rim(r, out, s)
        glint(m, r)
        stairs(m, r)
    if not burning or b < beat_(13, 3.4):
        spits(m, r)
    nozzle(m, r, k, s, 1.0 if burning else .12)
    if not burning:
        speak(m, r, TALK, .8)
    if first < .64:
        tone(m, r, 480, 2000)
    if burning:
        fire_spots(r, k, s, "blue", "magenta")
    else:
        fire_spots(r, 99, s)
    flash(r, first, 1.0, .07)


def shivers(q, m, r):
    """0:42.7. A step up, and now everything is cut, bass and all, nine times a second: discs of blue fire with black between them, each time one place further down the stream."""
    k, s = hits(m)
    what, n, u = stutter(m)
    r.strobe = what is not None
    if "ceiling" in r.want:
        gate = 1.0 if what is None else (1.2 - .5 * u) * (u < .56)
        h, out = plume(m, .62, 2.2, shift=n * .74, length=9, kick=k, cut=np.where((ROW + n) % 3 < 2, 1.15, .0) if what else 1.0)
        r.ceiling = dye(np.maximum(h, pressed(m, k)) * gate, GAS, PLASMA, .5)
        rim(r, out, s)
    nozzle(m, r, k, s, speed=2)
    fire_spots(r, k, s, "blue", "magenta")


BALLS = ((-.50, 1.1, .85, .10, .16), (.42, 2.8, 1.15, -.07, -.12), (-.22, 4.6, .9, .10, .16), (.64, 5.8, .7, -.10, .10), (-.62, 6.5, .75, .05, -.12))


def cut_off(q, m, r):
    """0:44. ENGINE CUT-OFF, and only the bass hangs. The flame comes apart and, with nothing that pulls at it, turns into round blue balls that float. Nothing in the
    room moves fast. Behind them, for the first time, stars. At 46.0 somebody talks, and with each syllable one of the balls lights up from inside."""
    t = q.beat * T.beat_s
    if "ceiling" in r.want:
        loose = ease(t, 0, .9)
        i, a = since(m, TALK)
        h = np.zeros((STRIPS, LEDS), np.float32)
        for j, (x, z, size, vx, vz) in enumerate(BALLS):
            said = exp(-a / .16) * .55 if m.pos > 45.9 and j in ((i * 2) % 5, (i * 2 + 1) % 5) else 0
            h = np.maximum(h, ball(x * loose + vx * t, 3.5 + (z - 3.5) * (.75 + .25 * loose) + vz * t, size * (.8 + .3 * loose), .85) * (1.0 - .12 * t + said))
        last, _ = plume(m, .56 * (1 - .8 * loose), 3.0, power=1 - ease(t, 0, .6), kick=t, length=9)
        r.ceiling = dye(np.maximum(h * ease(t, .1, .7), last), GAS)
        stars(m, r, .9 * ease(t, .5, 1.3), roll=.02 * t)
    if "triangle" in r.want:
        put(r.triangle, np.full(TRI_RING.shape, .8 * exp(-t / .35)), BLUE)
    if m.pos > 45.95:
        radio(m, r, .5)
        speak(m, r, TALK, .9)
    pilot(m, r, .8 * ease(t, .8, 1.5))
    drift_spots(m, r, t)


def cough(q, m, r):
    """0:46.7. The kick wants to start the engine: a fireball, and it is out. In the hole the voice is alone."""
    t = q.beat * T.beat_s
    if "ceiling" in r.want:
        r.ceiling = dye(ball(0, .8 + t * 9, 1.6 + 2 * t, 1.4) * 1.5 * exp(-t / .09), GAS)
        stars(m, r, .9, roll=.053)
    if t > .12:
        radio(m, r, .5, low=.5)
        speak(m, r, TALK, 1.0)
    if "triangle" in r.want:
        put(r.triangle, np.full(TRI_RING.shape, exp(-t / .06)), ICE)
    if "movers" in r.want:
        spots(r, .5)


def gimbal(q, m, r):
    """0:47.3. It burns again, and now it steers: the flame leans to one wall on the kick and is thrown to the other on the snare. In bar 20 the bass alone is cut, in triplets: the blue
    is a ladder that runs to the back, the white core holds. Then a fifth of a second without bass (52.1)."""
    k, s = hits(m)
    b, t = m.beat, m.pos
    first = q.beat * T.beat_s
    r.strobe = 49.35 < t < 49.75 or 52.65 < t < 53                        # the kick rolls, the snare rolls
    cut, core, _ = chopped(m, r)
    if "ceiling" in r.want:
        n = np.floor(b)                                                     # a new direction with each beat, reached in a third of it
        side = lambda j: (.0, .62, -.62)[0 if j < 0 else 1 + int(j) % 2]  # noqa: E731
        lean = side(n - 1) + (side(n) - side(n - 1)) * ease(b % 1, 0, .38)
        high = b >= beat_(22)
        h, out = plume(m, .50 + .1 * high, 3.1 - .6 * high, bend=lean, length=9, kick=k, cut=cut, core=core * (1.3 if np.ndim(cut) else 1))
        h = np.maximum(h, pressed(m, k, .9) * (np.ndim(cut) == 0))
        if beat_(20, 3.24) <= b < beat_(20, 3.5) or beat_(19, 4.86) < b < beat_(20):
            h = h * torn(m, T.clock.pos(beat_(20, 3.24) if b > beat_(20) else beat_(19, 4.86)))
        r.ceiling = dye(h, GAS, PLASMA, .25)
        rim(r, out, s)
        glint(m, r)
        stairs(m, r)
    nozzle(m, r, k, s)
    if "movers" in r.want:
        fire_spots(r, k, s, "blue", "magenta", side=48)
    flash(r, first, .8, .05)


def shudder(q, m, r):
    """0:57.3. Something is about to tear. Twelve cuts, black between them, and the flame is a row of discs that jump, wider every time."""
    k, s = hits(m)
    r.strobe = True
    n, u = divmod(q.beat * 6 + 1e-3, 1)
    if "ceiling" in r.want:
        on = (ROW + n) % 3 == 0
        wide = .45 + .06 * n
        h = soft((wide - np.abs(W)) / .2 + .5) * np.where(on, 1.2 - .3 * u, .42) * (u < .56)
        r.ceiling = dye(h, GAS, PLASMA, .6)
        rim(r, np.abs(W) - wide, s)
    nozzle(m, r, k, s, 1.0, speed=3)
    fire_spots(r, k, s, "white", "magenta")



def separation(q, m, r):
    """0:58.7. STAGE SEPARATION, and it lasts five seconds. A ring of light bursts from the booth. Then the burning stage lets go of us and sinks away toward the back. The siren tells how far: C sharp,
    B (60.0), A (61.3), G sharp (62.7), and then it falls (63.4). With each step the stage is one place deeper, wider, slower, blue to violet to magenta. Where it was, there are stars."""
    b = q.beat
    t = b * T.beat_s
    if "ceiling" in r.want:
        c = 1.4 + .12 * b + 1.5 * ease(b, 2.0, 2.3) + 1.5 * ease(b, 4.0, 4.3) + 1.4 * ease(b, 6.1, 6.4) + 2.2 * ease(b, 7.1, 8)
        melt = b / 8
        tall = 1.6 + 2.6 * (1 - ease(b, 0, 3)) - .1 * melt
        edge = (.42 + .75 * melt + .6 * exp(-b / 1.2)) * (1 + .05 * np.sin(m.pos * 3 + ROW))
        body = np.exp(-((ROW - c - .5 * W ** 2 * melt) / tall) ** 2) * soft((edge - np.abs(W)) / .3 + .5)
        lava = .8 + .2 * np.sin(W * 5 + 1.5 * np.sin(m.pos * .9 + ROW) + ROW * 1.2)
        near = np.where(ROW < c, soft((ROW - c + 2.4) / 1.8), 1)                                 # a clean cut on our side
        new = max((exp(-(b - a) / .35) for a in (2.0, 4.0, 6.1) if b >= a), default=0)             # it flares as it drops
        h = body * lava * near * (1.30 - .55 * melt + .3 * new) * (1 - ease(b, 7.2, 8)) + .30 * exp(-b / .9) * np.exp(-ROW / 5)
        r.ceiling = dye(h, PLASMA, HEAT, ease(melt, .3, .95)) if melt > .28 else dye(h, GAS, PLASMA, ease(melt, 0, .28))
        rho = np.hypot(W * 1.2, (ROW + .5) / 5.5)
        put(r.ceiling, np.exp(-((rho - t * 1.9) / .12) ** 2) * exp(-t / .28), ICE)
        stars(m, r, .9, front=c - 1.6)
    if "triangle" in r.want:
        bolts = min((b - a for a in (0, 2, 4, 6.1) if b >= a), default=9)
        k = np.exp(-((TRI_RING * 3 + .5) % 1 - .5) ** 2 / .0025)                                  # three bolts, one in each corner
        put(r.triangle, k * exp(-bolts / .5), ICE)
        r.triangle = np.maximum(r.triangle, dye(np.full(len(TRI_RING), .95 * exp(-t / .5)), GAS))
        tone(m, r, 780, 1160, 1.0, ICE if b < 3 else MAGENTA * .5 + GLARE * .5)
    pilot(m, r, .8 * ease(b, 3, 5))
    if "movers" in r.want:
        spots(r, .4 + .55 * ease(b, 0, 7), 2.40 - .25 * ease(b, 1, 8))
        r.heads.dim[INNER] = .6 * (1 - ease(b, 5, 7.6)) * ease(t, .1, .3) * min(1.0, 5 * abs(b - 4))
        r.heads.paint(INNER, "blue" if b < 4 else "magenta")
    flash(r, t, 1.0, .06)


def second_engine(q, m, r):
    """1:04. A kick, the bass turns over once like a starter motor (60, 92, 60 Hz), and half a bar without any ground: a spark on one side, a spark on the other."""
    b = q.beat
    t = b * T.beat_s
    if "ceiling" in r.want:
        p, on = line_at(m, BASS, 45, 95)
        glow = np.exp(-ROW / (.4 + 4.2 * max(0, p) * on)) * np.exp(-((np.abs(W) - .62) / .2) ** 2) * on
        r.ceiling = dye(glow * .95 + ball(0, .3, 1.6, 1.4) * exp(-t / .1) * 1.4, PLASMA)
        s = b - 1
        if s >= 0:
            x = np.where(np.sin(np.arange(LEDS) * 1.3 + int(b * 9)) > .1, 1, .1)
            for k, side in enumerate((-1, 1)):
                a = s - .5 * k
                if a >= 0:
                    put(r.ceiling, np.exp(-((W - .62 * side) / (.05 + .12 * a)) ** 2) * np.exp(-ROW / .8) * exp(-a / .22) * x, ICE)
        stars(m, r, .9)
    if "triangle" in r.want:
        k = .8 * exp(-t / .12) + (exp(-(b - 1) / .2) if b > 1 else 0)
        put(r.triangle, np.where(TRI_SIDE == (1 if b < 1.5 else 2), k, 0), ICE)
    pilot(m, r, .8)
    if "movers" in r.want:
        spots(r, .5, side=44)


def twin_burn(q, m, r):
    """1:05. The second stage has two engines, and they burn along the walls: the crowd stands in a black street between two fires, violet now, and in the street hangs the siren. The core is
    chopped again (65.5), the bass is bitten out for half a second (68.1), and from 70.7 the bass itself stutters."""
    k, s = hits(m)
    t, first = m.pos, q.beat * T.beat_s
    if "ceiling" in r.want:
        cut, core, _ = chopped(m, r)
        c = .80 - .16 * exp(-k / .15)
        a, oa = plume(m, .42, 2.5, length=9, kick=k, x0=c, cut=cut, core=core)
        z, oz = plume(m, .42, 2.5, length=9, kick=k, x0=-c, cut=cut, core=core)
        h = np.maximum(np.maximum(a, z), pressed(m, k, .8) * (np.ndim(cut) == 0))
        gone = 68.13 < t < 68.88
        if gone:
            h = h * torn(m, 68.13) if t < 68.6 else ball(0, .5 + (t - 68.86) * 9, 1.8, 1.6) * (t > 68.86) * 1.4
        r.ceiling = dye(h, PLASMA, GAS, .15)
        rim(r, np.minimum(oa, oz), s, reach=1.1)
        glint(m, r)
        if gone:
            stars(m, r, 1)
    nozzle(m, r, k, s, .15 if 68.13 < t < 68.6 else 1.0, fire=PLASMA)
    tone(m, r, 780, 1160)
    fire_spots(r, k, s, "blue", "magenta", side=44, gain=0 if 68.15 < t < 68.6 else 1)
    flash(r, first, .9, .05)


def engines_out(q, m, r):
    """1:12. THE TURN. The bass is gone at once, and so are the engines: the last kick runs through both flames and takes them along. Black street. Then, out of the black, two notes that climb
    side by side (from 73.4): two thin lines of light from the booth to the back wall, and the whole weight of the room is gone."""
    b = q.beat
    t = b * T.beat_s
    k, s = hits(m)
    if "ceiling" in r.want:
        a, _ = plume(m, .42, 2.5, length=9, x0=.8, kick=t, white=.4)
        z, _ = plume(m, .42, 2.5, length=9, x0=-.8, kick=t, white=.4)
        again = ball(0, .3 + 9 * k, 1.8, 1.4) * exp(-k / .12) * 1.3 * (b > 1.5)                   # the kick alone, a ball of gas that nothing holds
        r.ceiling = dye(np.maximum(np.maximum(np.maximum(a, z) * torn(m, 72.03), pressed(m, k, 1.05)), again), PLASMA)
        rim(r, np.abs(W) - .1, s, .8, 1.3)
        p, on = line_at(m, BASS, 50, 97)
        if on:
            front = 8.4 * p
            back = front - ROW
            wire = np.exp(-((np.abs(W) - .30 * (1 - p)) / .035) ** 2) * soft(back + .5)
            r.ceiling = np.maximum(r.ceiling, dye(np.exp(-((np.abs(W) - .30 * (1 - p)) / .16) ** 2) * soft(back + .5) * np.exp(-np.maximum(back, 0) / 3) * .55, PLASMA))
            put(r.ceiling, wire * .8, BLUE)
            put(r.ceiling, wire * np.exp(-np.maximum(back, 0) / 1.2), ICE)
        what, n, _ = stutter(m)
        if what:                                                                                  # the last of the stutter, far away at the walls
            put(r.ceiling, np.exp(-((np.abs(W) - .955) / .025) ** 2) * rungs(n, ROW, 3, 0) * .8, VIOLET)
        glint(m, r, .8)
        stars(m, r, .9 * ease(b, .8, 1.6))
    if "triangle" in r.want:
        r.triangle = dye(np.full(len(TRI_RING), exp(-t / .16)), PLASMA)
        put(r.triangle, soft((.62 - TIP) * 3 + .3) * exp(-s / .14) * .9, MAGENTA)
        p, on = line_at(m, BASS, 50, 97)
        put(r.triangle, soft((TIP - 1 + p) * 8) * SIDES * on * .5, BLUE)
    pilot(m, r, .8 * ease(b, .6, 1.4))
    fire_spots(r, k, s, "blue", "magenta", gain=.7 * (1 - ease(b, 3, 3.9)))
    flash(r, t, .7, .04)


# ══ 3. in orbit ═══════════════════════════════════════════════════════════════════════════

PUFFS = ((-.5, 1.5), (.45, 4.2), (.1, 2.2), (-.6, 5.4), (.6, 1.2), (-.2, 3.8), (.35, 6.2), (-.4, 2.8))


def star(r, i, a, roll, gain=1.0, size=.30, fall=.22):
    """One star flares up, a cross like in a lens."""
    st, x, _ = STARS[i % 12]
    x = (x + roll + 1.05) % 2.1 - 1.05
    g = exp(-a / fall) * gain
    put(r.ceiling, (ROW == st) * np.exp(-np.abs(W - x) / (.05 + size * g)) * g, BLUE)
    put(r.ceiling, (ROW == st) * np.exp(-np.abs(W - x) / (.03 + .3 * size * g)) * g, ICE)
    put(r.ceiling, (np.abs(ROW - st) == 1) * np.exp(-((W - x) / .05) ** 2) * g * .8, ICE)


def orbit(q, m, r):
    """1:15. No bass, chords, a kick and a snare. Black and stars. Every kick lets go one ball of fire that floats and burns out; every snare one star flares up, every hat a small one. The
    chords breathe on the triangle. In the first beat something glitters down from 9 to 5 kHz: what is left of the engines, dust that falls behind."""
    (ik, k), (is_, s), (ih, h_) = since(m, KICKS), since(m, SNARES), since(m, HATS)
    if "ceiling" in r.want:
        h = np.zeros((STRIPS, LEDS), np.float32)
        for j in range(3):
            a = (m.beat - KICKS[ik - j]) * T.beat_s
            if a < 3.4 and KICKS[ik - j] >= 112:
                x, z = PUFFS[(ik - j) % 8]
                h = np.maximum(h, ball(x + .06 * a * (-1) ** (ik - j), z + .28 * a, (.8 + 1.3 * ease(a, 0, .5) + .1 * a), 1.2) * (1.35 * ease(a, -.03, .04) * (.35 * exp(-a / .12) + .8 * exp(-a / 1.1))))
        shine = soft((np.abs(W) - .62) / .4) * (.30 + .30 * flow(m, ROW * .07, "mid", .5, .95)) * ease(q.beat, 0, .3) + soft((np.abs(W) - .5) / .5) * .55 * exp(-s / .14)      # earthshine on the walls, and the chords move in it
        r.ceiling = np.maximum(dye(h, GAS, PLASMA, .5 * q.u), dye(shine, AIR))
        roll = .012 * q.beat
        stars(m, r, .8, roll)
        star(r, is_ * 5, s, roll)
        star(r, ih * 7 + 2, h_, roll, .75, .06, .07)
        for i, a in recent(m, CHIRPS, .3):
            for j in range(6):
                put(r.ceiling[(i * 3 + j) % 8], np.exp(-((W[0] - .3 * (2.5 - j) - .1 * i) / .06) ** 2) * exp(-a / .07), GLARE * exp(-a / .05) + BLUE * (1 - exp(-a / .05)))
        if q.beat < 1.2:                                                                          # dust
            n = int(m.pos * 24)
            for j in range(14):
                rx, rz, _ = DICE[(n * 5 + j * 11) % 64]
                row = int(np.clip(q.beat * 6.5 + rz * 2 - 1, 0, 7))
                put(r.ceiling[row], np.exp(-((W[0] - 1.8 * rx + .9) / .02) ** 2) * (1.1 - q.beat * .8), ICE)
    if "triangle" in r.want:
        wave = flow(m, TIP * .5, "mid", .55, .95) * (.5 + .5 * np.sin(TIP * 9 - m.beat * pi / 2))
        r.triangle = dye(wave * .75 + .10 + .5 * exp(-k / .1) * soft((TIP - .55) * 4), AIR, PLASMA, .5 * q.u)
    pilot(m, r, .8)
    if "movers" in r.want:
        spots(r, .95, 2.46, side=50)
        r.heads.dim[INNER] = [.35 * exp(-k / .5) * (j == ik % 4) for j in range(4)]
        r.heads.paint(INNER, "blue")


PORTS = ((-.45, 5.2), (.45, 4.6), (.1, 1.9), (-.55, 2.3), (.5, 2.6), (.2, 5.4), (-.5, 4.4), (.55, 3.6), (0, 1.8), (-.35, 2.4))


def sun(m):
    """(x, row, in the light 0..1) of the patch the sun throws through the window. It is pushed on with every kick; where the bass is missing we are in the shadow."""
    ik, k = since(m, KICKS)
    n = ik - int(np.searchsorted(KICKS, 128 - .01))
    (x0, z0), (x1, z1) = PORTS[max(0, n - 1) % 10], PORTS[max(0, n) % 10]
    u = 1 - exp(-k / .14)
    return x0 + (x1 - x0) * u + .05 * k, z0 + (z1 - z0) * u + .12 * k, ease(m.level("sub"), .25, .7)


def porthole(q, m, r):
    """1:25. The bass is back, warm and round. The ship rolls slowly and the sun comes in through the window: one big round patch of light that wanders over the ceiling, a push with every kick, with a gold
    rim. When the sub stops (87.7, 90.1, 91.7, 93.0, 95.5) we are in the shadow, and what thumps in it is the valves."""
    k, s = hits(m)
    if "ceiling" in r.want:
        x, z, light = sun(m)
        rho = np.hypot((W - x) / .56, (ROW - z) / 2.35)
        glass = soft((1 - rho) / .1 + .5)
        shade = .62 + .16 * flow(m, rho * .1) + .22 * (W - x) / .56 * -.6 + .45 * exp(-k / .14)
        r.ceiling = dye(glass * shade * light, AIR)
        put(r.ceiling, np.exp(-((rho - 1.03) / .06) ** 2) * light * (.35 + .65 * exp(-min(s, since(m, HATS)[1]) / .16)), GOLD)
        put(r.ceiling, np.exp(-((rho - 1.05 - 1.4 * s) / .09) ** 2) * exp(-s / .18), MAGENTA)
        stars(m, r, .7 * (1 - .5 * light), .012 * 16 + .02 * q.beat)
        for bar, beat in ((34, 4.76), (35, 2.77), (36, 4.76)):                                      # the thumps in the shadow
            a = (m.beat - beat_(bar, beat)) * T.beat_s
            if 0 <= a < .3:
                r.ceiling = np.maximum(r.ceiling, dye(np.exp(-(ROW / 1.2) ** 1.5) * np.exp(-(W / .25) ** 4) * exp(-a / .09) * 1.2, GAS))
    if "triangle" in r.want:
        wave = flow(m, TIP * .3, "mid", .55, .95)
        spin = .5 + .5 * np.cos(2 * pi * (TRI_RING - m.beat / 8))
        r.triangle = dye((.25 + .5 * wave) * (.3 + .7 * spin) + .5 * exp(-k / .12), AIR)
        put(r.triangle, np.exp(-(TIP / .16) ** 2) * exp(-s / .2) * .9, MAGENTA)
    pilot(m, r, .8)
    if "movers" in r.want:
        spots(r, .8, 2.36, side=46)
        r.heads.dim[INNER], r.heads.dim[OUTER] = .4 * exp(-k / .35), .55 * exp(-s / .25)
        r.heads.paint(INNER, "cyan")
        r.heads.paint(OUTER, "magenta")


def storms(m, seconds=1.6):
    """[(x -1..1, depth 0..1, how bright, which)]: lightning far below, one for each burst of noise in 37 to 40."""
    out = []
    for i, a in recent(m, CLOUDS, seconds):
        rx, rz, ra = DICE[i % 64]
        out.append((1.7 * rx - .85, rz, (exp(-a / .10) + .55 * exp(-a / .45)) * (1 if ra < .5 else .85 + .15 * np.cos(a * 20)), i))
    return out


def night_side(q, m, r):
    """1:36. The bass falls off the edge of the world and the drums stop. We fly over the night: thunderstorms far below, violet light without a sound of its own, but every bloom is one of
    the bursts of noise in the record; and a satellite (one spot of light) that crosses the back wall. The darkest ten seconds; the pilot flame is still on."""
    b = q.beat
    if "ceiling" in r.want:
        fall = np.exp(-((ROW - b * 1.75) / (1.1 + .25 * b)) ** 2) * m.level("sub") * 1.35 * np.exp(-(W / (.5 + .12 * b)) ** 2) if b < 5 else 0
        h = np.zeros((STRIPS, LEDS), np.float32) + fall
        for x, z, k, i in storms(m):
            wide = .34 + .36 * DICE[i % 64][2]
            h = np.maximum(h, np.exp(-((W - x) / wide) ** 2 - ((ROW - 7 * z) / (3.4 * wide)) ** 2) * (.8 + .2 * np.sin(W * 23 + i)) * k * (.95 + .3 * q.u))
        r.ceiling = dye(h, PLASMA)
        stars(m, r, .55, .5)
    if "triangle" in r.want:
        k = flow(m, TIP * .6, "mid", .6, .95) * soft((.9 - TIP) * 1.2)
        r.triangle = dye(k * (.55 + .25 * q.u) * ease(b, 1, 5), PLASMA)
    pilot(m, r, .85)
    if "movers" in r.want:
        spots(r, .5)
        u = ease(b, 4.5, 15)
        r.heads.aim([3], [(2.4 - 4.9 * u, 2.3 + .25 * sin(pi * u), 9.0)])
        r.heads.dim[3] = .12 * ease(b, 4.5, 5.5) * (1 - ease(b, 14, 15))


LANES = ((0.0,), (0.0, .55), (0.0, .55, -.55), (0.0, .5, -.5, .95, -.95))


def light_the_cluster(q, m, r):
    """1:47. The sub dives a second time. Now the kick is on every beat, and every bar more engines burn: one, two, three, five thin flames, and each beat pushes a bulge through all of them. When the
    bass goes up a step (110.7, 116.0) their knots move together."""
    b = q.beat
    k, _ = hits(m)
    n = min(3, int(b // 4))
    if "ceiling" in r.want:
        dive = np.exp(-((ROW - 8 * ease(b, 0, 3.2) ** .7) / 1.3) ** 2) * (1 - ease(b, 2.4, 4)) * np.exp(-(W / (.4 + .15 * b)) ** 2)
        h = dive * 1.05
        high = 6 <= b < 8 or b >= 14
        for j, x in enumerate(LANES[n]):
            new = n > 0 and j >= len(LANES[n - 1])
            grow = ease(b - 4 * n, 0, .35) if new or n == 0 else 1.0
            f, _ = plume(m, .13 + .05 * (n == 0) + .006 * b, 2.4 - .1 * n - .5 * high, shift=b * .5 * (1 if j % 2 else -1), x0=x, length=(4 + .35 * b) * grow + (n == 3) * 4, kick=k,
                         power=.66 + .022 * b + .18 * exp(-k / .09), white=.35)
            h = np.maximum(h, f)
        r.ceiling = dye(h, PLASMA, GAS, .6 * (1 - q.u))
        heat = ease(b, 9, 16)                                                                    # the walls begin to glow
        put(r.ceiling, soft((np.abs(W) - 1.1 + .22 * heat) / .15) * heat * .8 * (.4 + .6 * flow(m, ROW * .05, "air", .4, .8)), MAGENTA)
    if "triangle" in r.want:
        turn = b * .5 + .06 * b * b
        r.triangle = dye(soft(np.cos(2 * pi * (TRI_RING * (n + 1) - turn)) * 1.2 + .1) * (.45 + .04 * b) + .5 * exp(-k / .12), PLASMA)
    pilot(m, r, .8 * (1 - q.u))
    if "movers" in r.want:
        spots(r, .5)
        r.heads.dim[INNER] = np.where(np.arange(4) <= n, .2 + .35 * exp(-k / .2), 0) * ease(b, 1, 4)
        r.heads.paint(INNER, "blue")


def go_no_go(q, m, r):
    """1:57. All of it off at once. Mission control: a voice in the triangle, one long word that hangs on its note (117.5), one that falls (118.4), each with a hiss at its end; then a third of a second of
    nothing. One enormous hit (119.3), four sparks, and the gas begins to hiss."""
    b = q.beat
    t = b * T.beat_s
    if m.pos < 119.2:
        radio(m, r, .55, low=.5)
        speak(m, r, TALK, 1.0)
    if "ceiling" in r.want:
        h = np.exp(-(7 - ROW) / 1.0) * exp(-t / .2) * 1.1                                       # what was in the pipes is thrown on the back wall
        a = b - 3
        if a >= -.01:                                                                             # 119.33: the hit, then the hiss grows out of the nozzle
            h = h + np.exp(-ROW / (.5 + 3 * max(a, 0))) * soft((.25 + .6 * a - np.abs(W)) / .3 + .4) * (.25 * exp(-a / .12) + .35 * a * (.7 + .3 * np.sin(W * 40 + np.floor(m.pos * 24) * 2.4 + ROW)))
            h = h + ball(0, .2 + 8 * a, 2.4, 1.5) * exp(-a / .16) * 1.5
        r.ceiling = dye(h, PLASMA)
        for i, c in recent(m, SPARKS, .3):
            put(r.ceiling, np.exp(-ROW / .7) * np.exp(-((W - (.6, -.5, .3, -.2)[i % 4]) / .07) ** 2) * exp(-c / .07), GLARE)
        if m.pos < 119.33:
            stars(m, r, .8 * ease(t, .2, .6), .3)
    if "triangle" in r.want and b >= 3:
        put(r.triangle, np.full(len(TRI_RING), exp(-(b - 3) / .2)), VIOLET)
    if "movers" in r.want:
        spots(r, .5)


def false_start(q, m, r):
    """2:00. It lights! Five flames, full length ... and the sub sinks and takes them along to the back wall, while a second tone climbs away from it. Then, over nothing but noise, tracer lights: one on another
    strip with every sixteenth, faster and hotter, all of them toward the middle. A snare. A hole of 0.14 s. At 125.0 the loudest thing so far, one beat too early: a fireball, and it is out."""
    b = q.beat
    t = b * T.beat_s
    if "ceiling" in r.want:
        h = np.zeros((STRIPS, LEDS), np.float32)
        if b < 4.4:
            p, _ = line_at(m, BASS, 103, 42)                                                     # 0 .. 1 as it sinks
            for x in LANES[3]:
                f, _ = plume(m, .16, 2.2, x0=x, length=9, power=1.12 - .5 * p, kick=t, white=.35)
                h = np.maximum(h, f)
            h = h * soft((ROW - 7.8 * p + 1) / 1.4) * (1 - ease(b, 3.2, 4.2))
        r.ceiling = dye(h, PLASMA, HEAT, .7 * ease(b, 1, 4))
        if b < 4.8:                                                                              # and the window opens overhead too: two edges, from the middle to the walls
            u, _ = line_at(m, CLIMB, 330, 1840)
            u = max(0.0, u) * ease(b, .2, .5)
            k = 1 - ease(b, 4.0, 4.8)
            r.ceiling = np.maximum(r.ceiling, dye(soft((u - np.abs(W)) / .1) * (.24 + .30 * u) * (.75 + .25 * np.sin(W * 22 - m.pos * 30)) * k, PLASMA, HEAT, u))
            put(r.ceiling, np.exp(-((np.abs(W) - u) / .03) ** 2) * k * ease(b, .2, .4), ICE)
        up = ease(b, 1.5, 7)
        for n in range(max(8, int(b * 4) - 5), int(b * 4) + 1):                                 # tracers
            a = b - n / 4
            if a < .9 and b < 7.02:
                side, row = (-1) ** n, (n * 5 + n // 8) % 8
                head = side * (1.05 - a * (1.3 + .9 * up))
                tail = (W[0] - head) * side
                k = np.where(tail >= 0, np.exp(-tail / (.10 + .16 * up)), 0) * (1 - a) * (.45 + .55 * up) * (head * side > -.1)
                put(r.ceiling[row], k, ICE if n % 4 else GOLD)
        glow = np.exp(-(W / (.05 + .5 * ease(b, 5.5, 7))) ** 2) * ease(b, 4.5, 7) ** 2 * (b < 7)      # and where they meet it gets hot
        r.ceiling = np.maximum(r.ceiling, dye(glow * (.7 + .3 * flow(m, ROW * .03, "high", .5, 1)), PLASMA))
    if "triangle" in r.want and b < 7:
        spin = soft(np.cos(2 * pi * (TRI_RING * 3 - b - .28 * b * b)) * 1.3 - .3 + ease(b, 5, 7))
        r.triangle = dye(spin * (.95 * exp(-t / .4) + .2 + .95 * ease(b, 2, 7)), PLASMA)
    if "movers" in r.want:
        spots(r, .5)
        n = int(b * 2)
        if 4 <= b < 7:
            r.heads.dim[INNER] = [.3 * (n % 4 == j) * exp(-(b * 2 % 1)) for j in range(4)]
    a = (b - 7) * T.beat_s
    if a >= 0:
        r.ceiling[:], r.triangle[:] = 0, 0
        flash(r, a, .95 if a < .2 else 0, .06)
    c = m.pos - T.time(47, 4.52)
    if c >= 0:                                                                                    # one beat too early, and it dies
        shout(m, r, c)
        pilot(m, r, .9 * ease(c, .1, .2))


# ══ 4. drop 2: inside the fire ════════════════════════════════════════════════════════════

def shock(m, kick, cx=0.0, cell=3.4, speed=1.0, back=False, heat=1.0, floor=.44, row=ROW, w=W):
    """Heat of a room that burns all over. What you see in it are shock waves, arcs around the engine that open to the back and run there (back=True: around our nose, from the
    back wall to the booth: we fall). The bass runs through them as it sounds, the kick is a white front."""
    x = w - cx
    row = 7 - row if back else row
    s = row - 2.6 * x ** 2 / (1 + abs(cx))                                                        # the same s = the same arc
    stream = flow(m, np.maximum(0, s + 3) * .034)
    arc = (.5 + .5 * np.cos(2 * pi * (s / cell - m.beat * speed))) ** 2
    grain = .07 * np.sin(w * 26 + row * 2.2 - m.pos * 9) * np.sin(w * 11 - row + m.pos * 6)
    h = (floor + (.86 - floor) * arc + .18 * stream + grain) * heat
    front = -4 + 12.5 * kick / .30
    return h + .75 * np.exp(-((s - front) / .8) ** 2) * (kick < .45)


def comb(m, row=ROW, w=W):
    """55:3 and 65:3: a comb filter falls through everything, six dark bands that run toward us, slower and slower. 1 outside of them."""
    for bar in (55, 65):
        a = m.beat - beat_(bar, 3.05)
        if 0 <= a < 2:
            s = (7 - row) - 1.2 * np.abs(w) - 9 * a ** .8
            return 1 - .72 * soft(np.cos(2 * pi * s / 2.6) * 2 - .8) * ease(a, 0, .25) * (1 - ease(a, 1.5, 2))
    return 1.0


def inside(m, r, kick, snare, fire=PLASMA, cx=0.0, cell=3.4, speed=1.0, back=False, rims=.2, heat=1.0, other=None, mix=0.0, cover=9.0, glow=.0, floor=.44):
    """The whole ceiling burns: shock(), and the snare comes from the walls. Where the record stutters in triplets, gold teeth jump along both walls."""
    if "ceiling" not in r.want:
        return
    row = 7 - ROW if back else ROW
    duck = 1 - .55 * exp(-(kick / .05) ** 2)                                                       # the room draws in its breath for a blink before the front comes
    h = shock(m, kick, cx, cell, speed, back, heat, floor) * duck * soft(cover - row) * comb(m)
    r.ceiling = dye(h, fire, other, mix)
    wall = np.abs(W) - 1 + rims + .05 * np.sin(ROW * 1.9 + m.pos * 5) + .03 * np.sin(ROW * 4.1 - m.pos * 8)
    hot = exp(-snare / .20)
    put(r.ceiling, soft(wall / .16 + .25 + .9 * hot) * (glow + (1 - glow) * hot) * duck, MAGENTA)
    if fire is HEAT:                                                                               # falling, the very edge is gold
        put(r.ceiling, soft((wall - .55 * rims) / .08 + .3 * hot) * (.8 + .2 * hot) * duck, GOLD)
    put(r.ceiling, np.exp(-((np.abs(W) - 1 + rims + .55 * min(1, snare / .25)) / .06) ** 2) * hot * (snare < .5), GOLD if fire is not HEAT else GLARE)
    what, n, _ = stutter(m)
    if what:
        teeth = rungs(-n if back else n, ROW, 2, 0)
        put(r.ceiling, soft((np.abs(W) - .62) / .05) * teeth * .85, c3(0, 0, 0))
        put(r.ceiling, soft((np.abs(W) - .70) / .05) * teeth, GOLD if fire is HEAT else ICE)
    else:
        glint(m, r, .9, GLARE)


def wide_spots(r, kick, snare, a, b, gain=1.0):
    """Drop 2: eight spots all round the room, no longer pressed together: the kick has the back wall, the snare the sides."""
    fire_spots(r, kick, snare, a, b, gain, 1.25, 40)


def growl(m, r, at, gain=1.0):
    """48, 54, 60 on beat 3.9: the bass opens its mouth once more: from the middle outward the fire is torn open, black inside, and closes again."""
    a = (m.beat - at) * T.beat_s
    if "ceiling" in r.want and 0 <= a < .55:
        wide = .62 * exp(-((a - .16) / .16) ** 2)
        d = np.abs(W) - wide * np.exp(-((ROW - 3.5) / 3.4) ** 2)
        put(r.ceiling, soft(-d / .06) * gain, c3(0, 0, 0))
        put(r.ceiling, np.exp(-((d - .03) / .045) ** 2) * (wide > .05) * gain, GLARE)


def second_ignition(q, m, r):
    """2:05. DROP 2. Not a flame over us any more: we are in it. From the booth it takes the whole ceiling in a fifth of a second. On the fourth beat (127.3) the bass opens its mouth, and the
    fire is torn open."""
    k, s = hits(m)
    t = q.beat * T.beat_s
    r.strobe = t < .7
    inside(m, r, k, s, cover=9 * ease(t, -.05, .2) if t < .25 else 9)
    growl(m, r, beat_(48, 3.9))
    if q.beat > 3.86:
        r.ceiling[:] = 0
    nozzle(m, r, k, s, fire=PLASMA, speed=1.5)
    wide_spots(r, k, s, "white", "magenta")
    flash(r, t, 1.0, .08)


def side_of(c):
    """1 or -1: which way the ship rolls with this note."""
    return 1 if (c[1] + c[0] // 2) % 2 else -1


def zip_(m, r, c, fire=PLASMA):
    """A short sound that sweeps: one thin bolt from wall to wall, over all strips one after the other, to the back if it goes up, to the booth if it goes down."""
    bar, n, t, long, _, up = c
    side = side_of(c)
    if "ceiling" in r.want:
        at = ROW / 7 if up > 0 else 1 - ROW / 7                                                    # when it passes this strip, 0..1
        age = t / max(.06, min(long, .28)) - at * .8
        x = side * (1.6 * at - .8)
        k = np.where(age >= 0, np.exp(-age / .35), 0)
        r.ceiling = np.maximum(r.ceiling, dye(np.exp(-((W - x) / (.30 + .2 * np.maximum(age, 0))) ** 2) * k * 1.12, fire))
        start = np.exp(-((W + .8 * side) / .22) ** 2) * np.exp(-((ROW - (0.5 if up > 0 else 6.5)) / 1.3) ** 2) * exp(-t / .05)          # struck at one wall
        r.ceiling = np.maximum(r.ceiling, dye(start * 1.25, fire))
        put(r.ceiling, np.exp(-((W - x) / .07) ** 2) * k, ICE if fire is not HEAT else GOLD)
    if "triangle" in r.want:
        u = min(1.0, t / max(.06, min(long, .28)))
        put(r.triangle, (.35 + .65 * np.exp(-((TIP - (1 - u if up > 0 else u)) / .12) ** 2)) * exp(-t / .12) * (TRI_SIDE == (2 if side > 0 else 1)), ICE)


def shout(m, r, a, fire=PLASMA):
    """47:4.52, 50:1.51, 60:1.52: always the same: a fireball that bursts out of the booth, and it is out."""
    if "ceiling" in r.want:
        r.ceiling = np.maximum(r.ceiling, dye(ball(0, .4 + 9 * a, 2.2 + 6 * a, 1.5) * exp(-a / .11) * 1.7, fire))
    if "triangle" in r.want:
        r.triangle = np.maximum(r.triangle, dye(np.full(len(TRI_RING), 1.25 * exp(-a / .09)), fire))


def steering_jets(q, m, r):
    """2:08, 2:13, 2:18. The chopped bars. The engine is off and the ship rolls: every note of the bass is one burst of two jets, opposite each other (left front and right back, then right front and
    left back); the higher the note, the closer together. What only sweeps up or down is one thin bolt over all strips. Between the bursts it is black, to the hundredth. The last beat has no
    bass: somebody shouts on the radio."""
    _, s = since(m, SNARES)
    r.strobe = q.beat < 1.6 or 2.45 < q.beat < 2.9
    c = chop(m)
    if "ceiling" in r.want:
        stars(m, r, .8, .1)
        if c and c[4] == "jet":
            bar, n, t, long, _, hz = c
            side = side_of(c)
            reach = 1.6 * ease(t, -.03, .10)
            fade = 1 - .3 * t / long
            apart = np.interp(hz, (42, 53, 62, 75), (2.6, 2.0, 1.3, .6))
            h, lip = np.zeros((2, STRIPS, LEDS), np.float32)
            for sx, zc in ((side, 3.5 - apart), (-side, 3.5 + apart)):
                far = 1 - W * sx                                                                  # 0 at its wall .. 2 at the other
                jet = soft((reach - far) / .35) * np.exp(-((ROW - zc) / (1.15 + 1.1 * far)) ** 4)
                disc = .5 + .5 * np.cos(2 * pi * (far / .42 - t * 5))
                h = np.maximum(h, jet * (.86 + .26 * disc * np.exp(-far) + .15 * np.exp(-far / .22) + .4 * exp(-t / .04)) * fade)
                lip = np.maximum(lip, np.exp(-((far - reach + .05) / .07) ** 2) * (np.abs(ROW - zc) < 2.1))
            r.ceiling = np.maximum(r.ceiling, dye(h, PLASMA, GAS, .7 if hz >= 62 else 0))
            put(r.ceiling, lip * (.5 + .5 * exp(-s / .2)), MAGENTA)
        elif c and c[4] == "high":
            put(r.ceiling, np.exp(-((np.abs(W) - .97) / .05) ** 2) * (.25 + .75 * flow(m, ROW * .02, "high", .5, .95)) * .8, VIOLET)
    if c and c[4] == "zip":
        zip_(m, r, c)
    if c and c[4] == "shout":
        shout(m, r, c[2])
    if "triangle" in r.want:
        if c and c[4] == "jet":
            side = side_of(c)
            k1 = np.where(TRI_SIDE == (2 if side > 0 else 1), 1.0, np.where(TRI_SIDE == 0, .5 * (TRI_X * side < 0), 0))
            r.triangle = dye(k1 * (.8 + .4 * exp(-c[2] / .08)) * (1 - .4 * c[2] / c[3]), PLASMA)
        elif c and c[4] == "high":
            radio(m, r, .6, curve="high", low=.4)
            speak(m, r, TALK, 1.0)
    if "movers" in r.want:
        spots(r, 1.25, side=40)
        if c and c[4] == "jet":
            r.heads.dim[[0, 1, 4, 5] if side_of(c) > 0 else [2, 3, 6, 7]] = .8 * exp(-c[2] / .2)
        r.heads.paint(slice(0, 12), "magenta")
    if q.beat < 1:
        flash(r, q.beat * T.beat_s, .6, .05, VIOLET * .6 + GLARE * .4)                             # the kick on the one


def _held(q, m, r, cx, **kw):
    """A held bar starts with a beat of growling, then the engine is on."""
    k, s = hits(m)
    if q.beat < .985:
        return steering_jets(q, m, r)
    t = (q.beat - 1) * T.beat_s
    inside(m, r, min(k, max(t, 0)), s if q.beat > 1.3 else 9, cx=cx, **kw)
    nozzle(m, r, min(k, max(t, 0)), s, fire=PLASMA, speed=1.5)
    wide_spots(r, min(k, max(t, 0)), s, "cyan", "magenta")
    flash(r, t, .75, .05)


def burn_left(q, m, r):
    """2:11. Two hoarse shouts, one bolt down, one up (131.0 is one of the loudest things in the song); the roll ends, engine on: the fire comes from the left corner."""
    _held(q, m, r, .8, cell=3.2)


def burn_right(q, m, r):
    """2:16. ... and now from the right, closer together."""
    _held(q, m, r, -.8, cell=2.7, speed=1.0, rims=.25)


def full_burn(q, m, r):
    """2:21. The third time it lasts two bars, from the middle, and a laser climbs through it (141.5 to 142.0): out of the screen, over all heads, to the back wall. The bass opens its mouth (143.3).
    At 144.0 and 145.3 it goes up, and it gets hotter each time; the siren hangs over it; at 145.4 a comb filter falls, dark bands that run toward us."""
    k, s = hits(m)
    b = q.beat
    step = (b >= 4) + (b >= 6)
    dim = 1 - .6 * ease(b, .2, .35) * (1 - ease(b, .95, 1.02))                                   # it leaves the laser alone in the room
    inside(m, r, k, s, cell=2.9 - .3 * step, speed=1 + .25 * step, rims=.25 + .12 * step, heat=(1 + .05 * step) * dim, other=GAS, mix=.25 * step, glow=.3 * step)
    laser(m, r, 54)
    growl(m, r, beat_(54, 3.9))
    nozzle(m, r, k, s, fire=PLASMA, speed=2)
    tone(m, r)
    wide_spots(r, k, s, "white" if step else "cyan", "magenta")
    r.strobe = b < .5
    flash(r, b * T.beat_s, .9, .05)
    for a in (4, 6):
        if b >= a:
            flash(r, (b - a) * T.beat_s, .6, .05)


def planet(m, r, at, gain=1.0, day=1.0):
    """The edge of the planet, from the back wall: a thin line of air, white and blue, and below it the sea."""
    if "ceiling" in r.want:
        s = ROW - at - 1.9 * W ** 2                                                               # > 0: ground
        air = np.where(s < 0, np.exp(s / .55), 0)
        ground = soft(s + .6) * (.30 + .30 * np.exp(-np.maximum(s, 0) / 1.6) + .09 * np.sin(W * 7 + 2 * np.sin(ROW * 1.3 + W * 3) + m.pos * .25)) * day
        edge = np.exp(-(s / .55) ** 2)
        r.ceiling = np.maximum(r.ceiling, dye((np.maximum(ground, air * .75) + edge * .55) * gain, AIR))


def the_view(q, m, r):
    """2:27. CUT-OFF, the second. The bass hangs, and we are as high as we will ever be. Black, stars, and from behind the crowd the planet comes up over the whole width of the room,
    without a sound of drums. The only pure blue in the second half."""
    t = q.beat * T.beat_s
    if "ceiling" in r.want:
        stars(m, r, ease(t, .3, .9), .05 * t, front=7.6 - 1.2 * t)
        planet(m, r, 8.6 - 6.2 * ease(t, .05, 2.6), ease(t, .1, .7))
        front = np.exp(-((ROW - 9 * t / .35) / 1.2) ** 2) * (t < .5)
        r.ceiling = np.maximum(r.ceiling, dye(front * 1.2 * np.ones_like(W), PLASMA))
    if "triangle" in r.want:
        r.triangle = dye(np.full(len(TRI_RING), 1.0) * exp(-t / .25), PLASMA)
        put(r.triangle, soft((.9 * ease(t, .8, 2.6) - TIP) * 6) * .55 * SIDES, BLUE)
        tone(m, r, gain=ease(t, .3, .8), color=ICE)
    pilot(m, r, ease(t, .8, 1.4))
    drift_spots(m, r, t, .25)
    flash(r, t, .8, .05)


# where each of the ten voices of bar 57 lights up: x, strip, how wide, and how much magenta is in it already
CURTAINS = ((-.55, 1, .13, 0), (.45, 2, .20, 0), (-.15, 4, .11, .1), (.75, 5, .15, .1), (-.70, 5, .22, .25), (.15, 1, .11, .35), (.60, 3, .24, .5), (-.35, 3, .24, .7), (.30, 6, .16, .85), (-.05, 4, .40, 1))


def last_words(q, m, r):
    """2:29. No bass. Many voices at once, ten stabs in two seconds, and for the first time somebody answers: each lights a curtain of light in the sky somewhere else, left, right, near, far; the call is on
    the triangle, the answer overhead. Between the third and the fourth and again at 150.2 there is a hole. What begins blue is magenta at the end: at 151.4 it tips over, and we begin to fall."""
    b = q.beat
    t = b * T.beat_s
    if "ceiling" in r.want:
        stars(m, r, .8, .13)
        s = ROW - (2.4 - 1.2 * ease(b, 0, 3)) - 1.9 * W ** 2                                      # the edge of the planet, a last thin line of day
        put(r.ceiling, np.exp(-(s / .5) ** 2) * (.30 * (1 - ease(b, 1, 3.5)) + .5 * exp(-t / .1)), BLUE)
        for i, a in recent(m, STABS, .9):
            x, z, wide, red = CURTAINS[i % 10]
            k = (.35 * exp(-a / .05) + .9 * exp(-a / .20)) * (1.15 if i in (1, 4, 6, 7) else 1.1)
            fold = .55 + .45 * np.sin((W - x) * 60 + 2.2 * np.sin(ROW * .9 + a * 5) + i) ** 2
            shape = np.exp(-(np.abs(W - x - .06 * np.sin(ROW + a * 6)) / wide) ** 3) * np.exp(-((ROW - z) / (1.3 + 2.5 * a)) ** 2)
            r.ceiling = np.maximum(r.ceiling, dye(shape * fold * k * 1.15, AIR, HEAT, red))
        fall = ease(b, 3.3, 4.0)
        r.ceiling = np.maximum(r.ceiling, dye(soft((ROW - 7 + 6 * fall) / 5) * fall * .75 * np.ones_like(W), HEAT))
        r.ceiling = np.maximum(r.ceiling, dye(np.exp(-(7 - ROW) / .8) * np.ones_like(W) * exp(-t / .12), PLASMA))
    if "triangle" in r.want:
        radio(m, r, .35, low=.6, speed=.4)
        tone(m, r, 380, 1200, .9, ICE)
        for i, a in recent(m, STABS, .4):
            side = TRI_SIDE == (1 if i % 2 else 2)
            put(r.triangle, side * np.exp(-((TIP - 1.5 * a / .3 + .1) / .22) ** 2) * exp(-a / .2), SIGNAL * (1 - q.u) + MAGENTA * q.u)
    if "movers" in r.want:
        spots(r, .88, 2.48)
        for i, a in recent(m, STABS, .4):
            r.heads.dim[INNER[(i * 3) % 4]] = max(r.heads.dim[INNER[(i * 3) % 4]], .45 * exp(-a / .12))
        r.heads.paint(slice(0, 12), "blue" if b < 2.2 else "magenta")
        r.heads.dim[:] *= abs(b - 2.2) > .15


# ══ 5. re-entry ═══════════════════════════════════════════════════════════════════════════

def _fall(q, m, r, late=False, **kw):
    """The fire from the other side: magenta, gold at the walls, from the back over the crowd to the booth."""
    k, s = hits(m)
    t = max(0.0, (q.beat - late) * T.beat_s)
    inside(m, r, min(k, t) if late else k, s if t > .2 or not late else 9, HEAT, back=True, glow=.7, **kw)
    nozzle(m, r, k, s, fire=HEAT, speed=-1.5)
    tone(m, r)
    wide_spots(r, k, s, "magenta", "yellow")


def re_entry(q, m, r):
    """2:32. RE-ENTRY. We fall, and the air itself burns. Bar 48 comes back, but now the siren hangs in it (F, then up to F sharp) and from the second beat on triplets run through the fire: gold teeth that
    jump along the walls toward the booth."""
    _fall(q, m, r, cell=3.4, speed=1.0, rims=.12)
    if q.beat > 3.86:
        r.ceiling[:] = 0
    r.strobe = q.beat < 1
    flash(r, q.beat * T.beat_s, 1.0, .07)


def _place(c):
    """The strip a slab lands on: the higher the note, the nearer to the booth; the same note again is one strip nearer."""
    bar, n, _, _, _, hz = c
    notes = CHOPS[bar]
    again = n > 0 and notes[n - 1][3] == hz
    return int(max(0, np.interp(hz, (42, 53, 62, 70, 75), (6, 5, 3, 1, 0)) - again))


def skipping(q, m, r):
    """2:35, 2:40, 2:45. The chopped bars again, and it has got rougher: we skip over the air like a stone. Every note is a slab, two strips from wall to wall; how high it sounds is how near it lands. At
    154.9 five zips in a row, one strip each. At 160.4 the bass slides up an octave and pulls its slab all the way to the booth. Holes of 55 to 80 ms, and they are black."""
    _, s = since(m, SNARES)
    r.strobe = q.beat < 1.6 or 2.45 < q.beat < 2.9
    c = chop(m)
    if "ceiling" in r.want:
        stars(m, r, .8, .1)
    if c and c[4] in ("jet", "slide"):
        bar, n, t, long, what, hz = c
        z = _place(c) if what == "jet" else 6 - 6 * line_at(m, BASS, 53, 110)[0]
        if "ceiling" in r.want:
            on = np.clip(1.5 - np.abs(ROW - z - .5), 0, 1)
            ripple = .5 + .5 * np.cos(2 * pi * (np.abs(W) / .5 - t * 4))
            h = on * (.80 + .22 * ripple + .5 * exp(-t / .05)) * (1 - .3 * t / long)
            wake = np.exp(-np.maximum(ROW - z - 1, 0) / 1.1) * (ROW > z + 1) * .5 * (1 - t / long)
            h = np.maximum(h, wake)
            if what == "jet" and hz == 45 and n > 5:                                              # 162.0: this one sinks
                h = np.exp(-((ROW - 1 - 7 * t / .27) / 1.6) ** 2) * 1.1
            r.ceiling = np.maximum(r.ceiling, dye(h * np.ones_like(W), HEAT))
            hot = exp(-s / .2)
            put(r.ceiling, on * soft((np.abs(W) - .84 + .3 * hot) / .1), GOLD)
        if "triangle" in r.want:
            r.triangle = dye(np.exp(-((TRI_TIP - z / 6) / .3) ** 2) * (1.0 - .4 * t / long) + .15, HEAT)
    elif c and c[4] == "zip" and c[0] == 59:
        n, t = c[1], c[2]
        z = 7 - n                                                                                 # 6 5 4 3 2
        if "ceiling" in r.want:
            tail = np.abs(W) - 1.2 * t / .10
            r.ceiling = np.maximum(r.ceiling, dye((ROW == z) * (soft(-tail / .2 + .5) * 1.0 + .35 * np.exp(-(tail / .1) ** 2)) * np.ones_like(W), HEAT))
        if "triangle" in r.want:
            r.triangle = dye(np.exp(-((TRI_TIP - z / 6) / .12) ** 2) * 1.2, HEAT)
    elif c and c[4] == "zip":
        zip_(m, r, c, HEAT)
    elif c and c[4] == "shout":
        shout(m, r, c[2], HEAT)
    elif c and c[4] == "high":
        if "ceiling" in r.want:                                                                   # only top: the walls sizzle
            put(r.ceiling, np.exp(-((np.abs(W) - .97) / .06) ** 2) * (.25 + .75 * flow(m, (7 - ROW) * .02, "high", .5, .95)), GOLD)
        radio(m, r, .5, MAGENTA, low=.5)
        speak(m, r, TALK, 1.0, MAGENTA)
        tone(m, r, 480, 1700)
    if "movers" in r.want:
        spots(r, 1.25, side=40)
        if c and c[4] in ("jet", "slide"):
            r.heads.dim[[[3, 4], [3, 4], [2, 5], [2, 5], [1, 6], [1, 6], [0, 7]][_place(c) if c[4] == "jet" else 3]] = .8 * exp(-c[2] / .2)
        r.heads.paint(slice(0, 12), "magenta")
    if q.beat < 1:
        flash(r, q.beat * T.beat_s, .6, .05, VIOLET * .6 + GLARE * .4)                             # the kick on the one


def heat_shield(q, m, r):
    """2:37. Two shouts, then held; the siren slides down over it, the triplets jump along the walls, and at 159.9 the bass opens its mouth in the fire. The gold comes in from the walls."""
    if q.beat < .985:
        return skipping(q, m, r)
    _fall(q, m, r, True, cell=2.8, speed=1.0, rims=.22)
    growl(m, r, beat_(60, 3.9))
    flash(r, (q.beat - 1) * T.beat_s, .75, .05)


def blackout_phase(q, m, r):
    """2:43. No radio gets through this; only the siren does, and it climbs to C sharp. Hotter, narrower, and we no longer fly straight: the nose swings from wall to wall."""
    k, s = hits(m)
    inside(m, r, k, s, HEAT, cx=.55 * sin(pi * q.beat / 2), cell=2.6, speed=1.25, back=True, rims=.24, glow=.75)
    nozzle(m, r, k, s, fire=HEAT, speed=-2)
    tone(m, r)
    wide_spots(r, k, s, "magenta", "yellow")
    flash(r, q.beat * T.beat_s, .85, .05)


def river(m, place, waves):
    """65: the line that was straight for three minutes begins to swing. How far to the side -1..1 at each place; waves: (how many between two places at first, how many more at the top note):
    the higher the siren, the shorter the waves."""
    p, _ = line_at(m, SIREN, 518, 986)
    a = m.beat - beat_(65)
    return np.sin(2 * pi * place * (waves[0] + waves[1] * max(0.0, p)) + 1.2 + a * pi * .5) * (.25 + .45 * ease(a, 0, 1.0))


def everything(q, m, r):
    """2:48. The last eight beats of drums. The laser climbs out of the screen against the fire (168.1). Then, with the two last steps of the bass (170.7, 172.0), what nobody has seen before: the line,
    straight since the first second, begins to swing. It leaves the screen and is a white river over the whole room, from the booth to the back wall, and as the siren climbs its waves get shorter."""
    k, s = hits(m)
    b = q.beat
    step = (b >= 4) + (b >= 6)
    dim = 1 - .72 * ease(b, .2, .32) * (1 - ease(b, .95, 1.02))
    inside(m, r, k, s, HEAT, cell=2.7 - .2 * step, speed=1.25 + .25 * step, back=True, rims=.22 + .02 * step, heat=(1 - .015 * step) * dim, glow=.8, floor=.68 + .06 * step)
    laser(m, r, 64)
    growl(m, r, beat_(64, 3.9))
    if "ceiling" in r.want and step:
        a = (b - 4) * T.beat_s
        d = np.abs(W - river(m, ROW, (.075, .07)))
        there = soft(9 * a / .22 - ROW) * comb(m)
        put(r.ceiling, soft((.17 - d) / .05) * there * .9, c3(.10, 0, .16))                       # the fire keeps away from it
        put(r.ceiling, np.exp(-(d / .12) ** 4) * there * .9, GOLD)
        put(r.ceiling, np.exp(-(d / .06) ** 4) * there, GLARE)
        n = int(b * 4)
        for j in range(2 * step):                                                             # sparks torn off the shield, on every sixteenth somewhere else
            rx, rz, _ = DICE[(n * 7 + j * 11) % 64]
            put(r.ceiling[int(rz * 7.99)], np.exp(-((W[0] - 1.9 * rx + .95) / (.03 + .10 * (b * 4 % 1))) ** 2) * (1 - b * 4 % 1) ** 2, GLARE)
    nozzle(m, r, k, s, fire=HEAT, speed=-2)
    tone(m, r)
    wide_spots(r, k, s, "white" if step else "magenta", "yellow")
    r.strobe = b < .5
    flash(r, b * T.beat_s, 1.0, .06)
    for a in (4, 6):
        if b >= a:
            flash(r, (b - a) * T.beat_s, .8, .05)


# ══ 6. down ═══════════════════════════════════════════════════════════════════════════════

def parachute(q, m, r):
    """2:53. One last kick, and no drums any more. A parachute opens: one big soft glow that swings from wall to wall, less each time, and sinks through its colours: magenta, violet, night blue. The voices are
    still there, on the triangle, and every syllable that stands out lights one of its folds."""
    b = q.beat
    t = b * T.beat_s
    if "ceiling" in r.want:
        swing = .62 * exp(-t / 5.5) * np.cos(2 * pi * b / 5.33 + .02) * ease(t, 0, .8)
        open_ = ease(t, 0, 1.1)
        c = 3.2 + 1.6 * q.u
        x = (W - swing * (1.15 - .06 * ROW)) / (.35 + .42 * open_)
        rho = np.hypot(x, (ROW - c) / (1.6 + 1.9 * open_))
        gore = .82 + .18 * np.cos((W - swing) * 14 / (1 + .12 * ROW))
        said = 0.0
        for i, a in recent(m, SYLLABLES, .7):
            said = said + np.exp(-((x - (-.6, .5, 0, .8, -.25)[i % 5]) / .22) ** 2) * exp(-a / .15) * .5
        h = soft(1.35 - rho) * (gore * (.80 - .22 * q.u + .14 * flow(m, rho * .25)) + said) * (1 - ease(q.beat, 7.6, 10.3))
        h = h + .85 * exp(-t / .45)                                         # the last of the fire
        r.ceiling = dye(h, HEAT, PLASMA, ease(t, .4, 3.0)) if t < 3 else dye(h, PLASMA, AIR, ease(t, 3.0, 5.6))
        put(r.ceiling, np.exp(-((rho - 1.12) / .05) ** 2) * .55 * exp(-t / 1.6), GOLD)
    radio(m, r, .40 - .15 * q.u, VIOLET, low=.6, speed=.7)
    speak(m, r, SYLLABLES, .7, VIOLET * .7 + BLUE * .3, .9)
    pilot(m, r, .8 * ease(t, 1, 2))
    if "movers" in r.want:
        spots(r, .9, 2.30 + .1 * exp(-t), sway=.5 * exp(-t / 5.5) * np.cos(2 * pi * b / 5.33) * ease(t, 0, .8))
        r.heads.dim[INNER] = .4 * (1 - ease(t, 3, 6)) * ease(t, .2, .8)
        r.heads.paint(INNER, "magenta")
    flash(r, t, 1.0, .08)


LIFT, GONE = 180.2, 184.5                                                   # the small light starts, and is cut off


def flight(m):
    """Where the small light is: 0..1 up the screen, then 0..1 up the triangle, then 2..7.3 over the strips."""
    way = min(1.0, max(0.0, (m.pos - LIFT) / (GONE - LIFT)))
    return way, ease(way, 0, .24), max(0.0, (way - .24) / .18), 2.0 + 5.3 * max(0.0, (way - .42) / .58) ** 1.3


def from_the_ground(q, m, r):
    """3:00. Quite dark. And then we are outside, on the ground, and look up. The sub climbs one last time, and it is the pilot flame that goes: up through the window, up both sides of the triangle to the tip, and
    off it, over all heads, faster and faster to the back wall, pushed by a small blue flame that lights our faces more and more. Cut."""
    way, _, up, z = flight(m)
    if "ceiling" in r.want:
        stars(m, r, .5 * ease(m.pos, 180, 182), .13)
        for i, a in recent(m, SYLLABLES, .4):                                                      # voices on the ground
            if m.pos < 183.9:
                put(r.ceiling, (ROW == 0) * np.exp(-((W - (-.7, .4, -.2, .75, .1)[i % 5]) / .10) ** 2) * exp(-a / .12) * .6, VIOLET)
        if up > 1:
            x = -.16 * sin(pi * (z - 2) / 5.3)
            fly = ease(up, 1, 1.4)
            back = z - ROW                                                                         # how far behind it
            cone = .04 + .20 * np.maximum(back, 0) * (.4 + way)
            fire = np.where(back > -.3, np.exp(-((W + .16 * np.sin(pi * np.clip(ROW - 2, 0, 5.3) / 5.3)) / cone) ** 2) * np.exp(-np.maximum(back, 0) / (1 + 5 * way)), 0)
            r.ceiling = np.maximum(r.ceiling, dye(fire * (.60 + .58 * way) * fly, AIR))
            near = np.exp(-((ROW - z) / .5) ** 2)
            put(r.ceiling, near / near.max() * np.exp(-((W - x) / .05) ** 4) * fly, GOLD * .45 + GLARE * .55)
    if "triangle" in r.want:
        speak(m, r, SYLLABLES, .5 * (1 - ease(m.pos, 180, 181)), VIOLET, .9)
        if 0 < up < 1.4:                                                                           # two lights that meet at the tip
            put(r.triangle, np.exp(-((TIP - 1 + min(1.0, up) ** 1.4) / .03) ** 2) * ease(up, 0, .1) * (1 - ease(up, 1, 1.4)), GOLD * .6 + GLARE * .4)
            put(r.triangle, soft((TIP - 1 + min(1.0, up) ** 1.4) * 4) * .35 * ease(up, 0, .2) * (1 - ease(up, .9, 1.4)), BLUE)
    pilot(m, r, .8 * (1 - ease(m.pos, 179.4, 180.2)))


def answer(q, m, r):
    """3:04.5. One long tone, the one that was there all the time: a line in the window, and very far away, on the last strip, a point of light. A key clicks, twice. Silence. Two short ones: at the tip of the
    triangle somebody has lit a new pilot flame. Then nothing."""
    t = m.pos
    if "ceiling" in r.want and GONE + .03 <= t < 185.21:
        put(r.ceiling, (ROW == 7) * np.exp(-(W / .016) ** 2), GLARE)
    if T.time(70, 3.46) <= t < T.time(70, 3.67) or T.time(70, 3.92) <= t < T.time(70, 4.13):
        pilot(m, r, 1.0, GOLD, .026)


SCENES = [
    (1, pilot_light),            # 0:00  one small light, valves, sparks, and the burner catches side by side
    (5, gantry),                 # 0:11  vapour, and a street of gold lamps
    (9, engine_start),           # 0:21  the sub dives; the flame grows
    (11, clamps_hold),           # 0:27  everything rises: from a flame to a white wire
    (12.5, hold_breath),         # 0:31  black, a voice, four times nearer
    (13, lift_off),              # 0:32  DROP 1: one flame with knots in it
    (17, shivers),               # 0:43  all of it cut in triplets
    (17.5, cut_off),             # 0:44  weightless: balls of fire
    (18.5, cough),               # 0:47  the tiny hole
    (18.75, gimbal),             # 0:47  the flame leans left, right
    (22.5, shudder),             # 0:57
    (23, separation),            # 0:59  the stage falls away for five seconds, step by step with the siren
    (25, second_engine),         # 1:04  the starter turns, two sparks
    (25.5, twin_burn),           # 1:05  two fires along the walls
    (28, engines_out),           # 1:12  THE TURN: out at once; two thin lines climb
    (29, orbit),                 # 1:15  black, stars, floating fire
    (33, porthole),              # 1:25  the sun through a round window
    (37, night_side),            # 1:36  thunderstorms far below
    (41, light_the_cluster),     # 1:47  one, two, three, five engines
    (45, go_no_go),              # 1:57  a voice, and nothing
    (46, false_start),           # 2:00  it lights, it fails, tracers
    (48, second_ignition),       # 2:05  DROP 2: inside the fire
    (49, steering_jets),         # 2:08  chopped: the ship rolls
    (50, burn_left),             # 2:11  held
    (51, steering_jets),         # 2:13
    (52, burn_right),            # 2:16
    (53, steering_jets),         # 2:19
    (54, full_burn),             # 2:21  the laser; held for two bars
    (56, the_view),              # 2:27  weightless: the planet comes up
    (57, last_words),            # 2:29  ten voices, ten curtains
    (58, re_entry),              # 2:32  the fire comes from the other side
    (59, skipping),              # 2:35  chopped: slabs that fall
    (60, heat_shield),           # 2:37
    (61, skipping),              # 2:40
    (62, blackout_phase),        # 2:43
    (63, skipping),              # 2:45
    (64, everything),            # 2:48  the laser again, and the line begins to swing: the brightest five seconds
    (66, parachute),             # 2:53  a glow that swings
    (68.5, from_the_ground),     # 3:00  outside: a small light climbs away
    (T.at(GONE + .03).bar, answer),   # 3:04.5  a long tone; two short ones
]


from . import ignition_screen  # noqa: E402 - it uses everything above


def _whole(scene, then, starts):
    """What holds everywhere: silence is black; the window goes with the room; a lamp that is dark at the end of a scene already turns to where the next one needs it."""
    def play(q, m, r):
        quiet = hole(m)
        if not quiet:
            scene(q, m, r)
            if "screen" in r.want:
                ignition_screen.draw(scene.__name__, q, m, r)
        elif "movers" in r.want:
            scene(q, m, r)
            r.heads.dim[:] = 0
        if "movers" in r.want:                             # the four that point at the back wall look into everybody's eyes right over the window: softly, white even more so
            r.heads.dim[INNER] *= [.16 if r.heads.color[i] == "white" else .45 for i in INNER]
        left = (q.bars - q.bar) * T.bar_s
        if "movers" in r.want and left < .5:
            ahead = Room(("movers",))
            then(Scene(0.0, 0.0, 1.0, 0.0), T.at(starts + 1e-3), ahead)
            for i in np.flatnonzero(r.heads.dim < .01):
                for part in ("az", "dip", "color"):
                    getattr(r.heads, part)[i] = getattr(ahead.heads, part)[i]
        if quiet:
            r.ceiling, r.triangle = r.ceiling * 0, r.triangle * 0
    play.__name__, play.__doc__ = scene.__name__, scene.__doc__
    return play


SCENES = [(bar, _whole(scene, *((SCENES[i + 1][1], T.time(SCENES[i + 1][0])) if i + 1 < len(SCENES) else (scene, T.time(bar)))))
          for i, (bar, scene) in enumerate(SCENES)]
