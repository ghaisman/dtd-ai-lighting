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

Who is who:
    kick     a bulge of gas that is pushed down the flame, and piles up on the back wall
    snare    the rim of the flame comes loose, gold and magenta, and flies to the walls
    bass     the thrust: how wide, how long, how many knots; its wobble runs down the stream as it sounds (flow)
    voices   the radio: only on the triangle, running outward from its tip
    a light, no bigger than a thumb   the pilot flame at the tip. The song starts with it and ends with it.

For three minutes you are inside. In the last four seconds you stand on the ground and see a small light climb away,
from the booth over everybody to the back wall: it is the pilot flame that went. It calls once, long; a new one answers, twice, short.

Drums, bass notes and holes below were read off the spectrum by hand. Beats in the tables count from 0 at the bar line.
"""
from __future__ import annotations

from math import exp, pi, sin

import numpy as np

from choreo.room import LEDS, MID, STRIPS, TRI_RING, TRI_SIDE, TRI_TIP, TRI_X, U
from choreo.songs.tune import CURVE_FPS, Tune

ABOUT = "A launch seen from inside: blue gas flames with knots of light, weightless fire that turns into floating balls, a fall home, and one small light that answers."
T = Tune("ignition", "first")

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
    return fire[(np.clip(h, 0, 1.3) * (255 / 1.3)).astype(np.int32)]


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


def ease(x, a=0.0, b=1.0):
    x = min(1.0, max(0.0, (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


def soft(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# ── the song, by hand: {bar: beats} ───────────────────────────────────────────────────────
def _beats(table):
    return np.array(sorted((bar - 1) * 4 + b for bar, bs in table.items() for b in bs))


_two = lambda a, b, bs: {k: bs for k in range(a, b)}  # noqa: E731
KICKS = _beats(_two(9, 11, (0, 1, 2, 3)) | _two(13, 17, (0, 2)) | {17: (0, 2), 18: (2, 3), 19: (0, 1.83, 2, 2.5), 20: (0, 2, 3.28), 21: (0, 2), 22: (0, 2), 23: (0,), 25: (0, 2)}
               | {26: (0, 2, 3.3)} | _two(27, 33, (0, 2)) | {33: (0, 2, 2.5), 34: (0, 2), 35: (0, 2, 2.5), 36: (0, 2)} | _two(41, 45, (0, 1, 2, 3)) | {45: (0, 3), 46: (0,), 47: (3.5,)}
               | {48: (0, 2.08, 2.88), 49: (0, 2, 2.95), 50: (0, 1.95), 51: (0, 2.05, 3), 52: (0, 2.05), 53: (0, 2), 54: (0, 2.03, 2.88), 55: (0, 2), 56: (0,), 57: (0,)}
               | {58: (0, 2.03), 59: (0, 2, 2.9), 60: (0, 2.03, 2.88), 61: (0, 2), 62: (0, 2), 63: (0, 2.05), 64: (0, 2.03), 65: (0, 2), 66: (0,)})
SNARES = _beats(_two(1, 9, (1, 3)) | {13: (3,), 14: (1, 3), 15: (1, 1.5, 3), 16: (1, 3), 17: (1,), 19: (1, 3), 20: (1, 3, 3.5), 21: (1, 3), 22: (1, 3)} | _two(25, 32, (1, 3))
                | {32: (1, 3, 3.5)} | _two(33, 37, (1, 3)) | {47: (3,)} | _two(48, 56, (1, 3)) | _two(58, 65, (1, 3)) | {65: (1,)})
# the bass of the chopped bars: (from, to) in beats
CHOPS = {49: ((0, .38), (.5, .95), (1, 1.45), (1.55, 1.92), (2, 2.42), (2.5, 2.92), (3, 3.5), (3.55, 3.95)),
         50: ((0, .4), (.58, .85)),
         51: ((0, .4), (.58, .95), (1.05, 1.45), (1.5, 2), (2.05, 2.95), (3, 3.4)),
         52: ((0, .3), (.36, .6), (.64, .92)),
         53: ((0, .36), (.42, .62), (.68, .97), (1.05, 1.43), (1.55, 1.95), (2, 2.42), (2.5, 2.95)),
         59: ((0, .3), (.35, .47), (.52, .64), (.68, .8), (.85, .97), (1.02, 1.45), (1.55, 1.95), (2, 2.45), (2.5, 2.87), (2.95, 3.55)),
         60: ((0, .36), (.42, .6), (.64, .85)),
         61: ((0, .45), (.6, .95), (1.02, 1.45), (1.52, 1.95), (2, 2.45), (2.52, 2.93), (3, 3.4)),
         63: ((0, .55), (1.05, 1.48), (1.54, 1.95), (2.02, 2.45), (2.52, 2.95), (3, 3.3), (3.4, 3.52), (3.6, 3.75))}


def since(m, hits):
    """(number, seconds since) of the last hit."""
    i = int(np.searchsorted(hits, m.beat + 1e-4, "right")) - 1
    return (i, (m.beat - hits[i]) * T.beat_s) if i >= 0 else (-1, 99.0)


def flow(m, delay, curve="mid", low=.45, high=.95):
    """The sound itself as it travels: loudness `delay` seconds ago (an array of places gives a stream). A wobble becomes
    pulses that run through the room instead of a room that blinks."""
    c = T.curves[curve]
    x = np.interp((m.pos - np.asarray(delay, np.float32)) * CURVE_FPS, np.arange(len(c)), c) / 255
    return soft((x - low) / (high - low)).astype(np.float32)


# ── the flame ─────────────────────────────────────────────────────────────────────────────

def plume(m, width=.5, cell=2.7, shift=0.0, bend=0.0, length=8.0, x0=0.0, kick=99.0, power=1.0, shake=1.0, white=1.0):
    """One flame out of the booth: (heat, distance outside its rim). It bellies out and is squeezed again, every `cell` strips; in each squeeze
    stands a knot, white hot. The kick is a bulge that is pushed through it."""
    t, z = m.pos, ROW + .5
    belly = np.abs(np.sin(pi * (z - shift) / cell))
    front = -1 + 9.5 * kick / .30
    bulge = np.exp(-((ROW - front) / 1.1) ** 2) * (1 if kick < .4 else 0)
    half = width * (.34 + .8 * belly) * (.8 + .045 * z) + .42 * bulge
    half = half * (1 + shake * (.05 * np.sin(t * 31 + z * 2.1) + .04 * np.sin(t * 19 - z * 3.3)))
    d = np.abs(W - x0 - bend * (z / 7.5) ** 1.5)
    body = soft((half - d) / .22 + .3)
    knot = np.exp(-(d / .20) ** 2) * (1 - belly) ** 1.5
    stream = flow(m, ROW * .038)
    heat = body * (.60 + .28 * stream + .22 * bulge) + (knot * (.75 + .25 * stream) + .25 * np.exp(-(d / .06) ** 2) * body) * white
    return heat * power * np.clip(length - ROW, 0, 1), d - half


def pressed(m, kick, gain=1.0):
    """G-force: what the kick pushed arrives at the back wall, piles up over the full width and creeps back a little."""
    a = kick - .24
    if a < 0 or a > 1.2:
        return 0.0
    return np.exp(-(7 - ROW) / (.7 + 1.3 * a)) * exp(-a / .22) * gain * (.75 + .25 * np.sin(W * 9 + m.pos * 7))


def rim(r, out, age, gain=1.0, reach=1.5, inward=False):
    """The snare: the rim of the flame comes loose, gold in front and magenta behind, and flies to the walls."""
    if not 0 <= age < .5:
        return
    x = out - (reach * age / .32) * (-1 if inward else 1)
    k = exp(-(age / .24) ** 2) * gain
    put(r.ceiling, np.exp(-((x + .10) / .13) ** 2) * k, MAGENTA)
    put(r.ceiling, np.exp(-(x / .055) ** 2) * k, GOLD)


def stars(m, r, gain=1.0, roll=0.0, count=12, front=8.0):
    """A few, hard, and they don't twinkle: there is no air. front: only strips before this one."""
    for i, (s, x, b) in enumerate(STARS[:count]):
        if s < front:
            x = (x + roll + 1.05) % 2.1 - 1.05
            r.ceiling[s] += (np.clip(1.4 - np.abs(W[0] - x) * 99.5, 0, 1) * gain * b)[:, None] * ICE


def ball(x, z, size, width=1.0):
    """A flame without gravity: a round shell with a dim heart. size in strips."""
    rho = np.hypot((W - x) / (.30 * size * width), (ROW - z) / size)
    return soft(1.5 - rho) * (.42 + .5 * np.exp(-((rho - .75) / .35) ** 2))


def flash(r, age, gain=1.0, fall=.05, color=GLARE):
    k = gain * exp(-age / fall) if age >= 0 else 0
    if k > .02:
        r.ceiling = r.ceiling * (1 - k) + color * k
        r.triangle = r.triangle * (1 - k) + color * k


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
    h = (.28 + .5 * flow(m, TIP * .35)) * (.35 + .65 * run ** 2) + .95 * exp(-kick / .13)
    r.triangle = np.maximum(r.triangle, dye(h * gain, fire))
    if snare < .6:
        k = exp(-snare / .16) * gain
        put(r.triangle, soft((.62 - TIP) * 3 + .3) * k, MAGENTA)
        put(r.triangle, np.exp(-((TIP - .1 - snare * 1.6) / .07) ** 2) * k, GOLD)


def radio(m, r, gain=1.0, color=SIGNAL, curve="mid", low=.6, high=1.0, speed=.45):
    """A voice from far away: it comes out of the tip and runs along both sides, syllable by syllable."""
    if "triangle" in r.want:
        k = flow(m, TIP * speed, curve, low, high) * (1 - .55 * TIP) * (.55 + .45 * np.sin(TIP * 130) ** 2)
        put(r.triangle, k * gain, color)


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
        h.dim[INNER], h.dim[OUTER] = gain * exp(-max(0, kick - .16) / .2) * (kick > .1), gain * exp(-snare / .2)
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

def pilot_light(q, m, r):
    """0:00. Black, and one small light at the tip. The snare is the igniter: a spark jumps over a gap somewhere on the triangle, and from the
    second bar on it catches: every bar one more side of the burner burns."""
    t = m.pos
    i, spark = since(m, SNARES)
    lit = sum(ease(q.beat, a, a + .8) for a in (5, 9, 13))                 # each time the whistle has gone up: 3.3, 6.0, 8.7 s
    burner(m, r, lit, .60 + .4 * flow(m, TIP * .4, "sub", .3, .8) + .25 * exp(-spark / .15))
    if "triangle" in r.want and i >= 0:
        a = (i * .382 + .16) % 1
        d = np.abs((TRI_RING - a + .5) % 1 - .5)
        crackle = np.sin(TRI_RING * 900 + i) * np.sin(TRI_RING * 340 + t * 60) > -.2
        put(r.triangle, (d < .075) * crackle * exp(-spark / .07), GLARE)
    pilot(m, r, ease(t, .0, .5) * (.75 + .25 * sin(t * 9) * sin(t * 5.3)))
    if "ceiling" in r.want:                                                # the hiss of gas under the bass notes, on the first strips only
        gas = flow(m, ROW * .05, "sub", .25, .75) * np.exp(-ROW / (.7 + .5 * lit)) * np.exp(-(W / (.35 + .15 * lit)) ** 2)
        r.ceiling = dye(gas * (.50 + .14 * lit), GAS)
        x = (i * .77) % 1.4 - .7
        put(r.ceiling, np.exp(-ROW / .55) * np.exp(-((W - x) / .16) ** 2) * exp(-spark / .06) * .8, ICE)
    if "movers" in r.want:
        spots(r, 1.0)


def gantry(q, m, r):
    """0:11. The sub sinks from the booth to the back and is gone: cold vapour rolling through the hall. On every snare the next pair of gantry lamps goes on at the
    walls, strip by strip toward the back: a street of small gold lights that shows where this will go."""
    i, s = since(m, SNARES)
    n = int((q.beat + 1.001) // 2)                                         # lamps lit so far
    if "ceiling" in r.want:
        low = max(0.0, m.level("sub") - .1) if q.beat < 5 else 0
        fall = np.exp(-((ROW - q.beat * 1.55) / (1.0 + q.beat * .3)) ** 2) * low * 1.05 * (.7 + .3 * np.sin(W * 4 + m.pos))
        curl = np.sin(W * 3 + ROW * .8 - m.pos * .9) * np.sin(W * 1.7 - ROW * 1.1 + m.pos * .6)
        vapour = soft(curl * .8 + .1) * (.24 + .30 * flow(m, ROW * .06, "air", .35, .7)) * soft((n + .5 - ROW) * .8) * ease(q.beat, 3, 7)
        r.ceiling = dye(np.maximum(fall, vapour), GAS)
        lamps = np.exp(-((np.abs(W) - .955) / .022) ** 2)
        new = np.where(ROW == n - 1, exp(-s / .3), 0)
        put(r.ceiling, lamps * np.where(ROW < n, .5 + .5 * new, 0), GOLD)
        put(r.ceiling, np.exp(-((np.abs(W) - .9) / .16) ** 2) * new * .5 * exp(-s / .1), GOLD)
    burner(m, r, 3, .58 + .4 * flow(m, TIP * .4, "sub", .3, .8) + .3 * exp(-s / .12))
    pilot(m, r, .9)
    if "movers" in r.want:
        spots(r, .5)


def engine_start(q, m, r):
    """0:21. Ignition sequence. The sub dives and the first gas with it, all the way to the back; as it climbs again a flame stands in the nozzle, longer with
    every note, and each kick pumps it."""
    _, k = since(m, KICKS)
    if "ceiling" in r.want:
        b = q.beat
        dive = np.exp(-((ROW - 8 * ease(b, 0, 3.4) ** .7) / 1.3) ** 2) * (1 - ease(b, 2.4, 4.2)) * np.exp(-(W / (.4 + .15 * b)) ** 2)
        length = 1.0 + 1.6 * ease(b, 2, 4) + 1.4 * ease(b, 4, 4.4) + 1.5 * ease(b, 6, 6.4)
        h, _ = plume(m, .30 + .012 * b, 2.4, length=length + .7 * exp(-k / .16), kick=99, power=.55 + .35 * exp(-k / .18) + .01 * b)
        r.ceiling = dye(np.maximum(h, dive * 1.0), GAS)
        put(r.ceiling, np.exp(-((np.abs(W) - .955) / .022) ** 2) * (.5 * (ROW > length)), GOLD)
    nozzle(m, r, k, 99, .8, speed=.5)
    pilot(m, r, .8)
    if "movers" in r.want:
        spots(r, .5)


def clamps_hold(q, m, r):
    """0:27. Full thrust and it isn't allowed to go. Everything glides upward for four seconds: the flame reaches the back wall and is squeezed the higher the note goes, more knots, thinner,
    hotter, until it is a white wire over the whole room. The roll of the kick shakes it."""
    b, end = q.beat, 6.0
    u = min(1.0, b / end)
    if "ceiling" in r.want:
        up = ease(u, .15, 1) ** 1.3
        roll = (b * 4) % 1
        h, out = plume(m, .62 * (1 - up) + .035, 3.4 - 1.35 * up, shift=b * .35, length=3.5 + 5 * ease(u, 0, .45), power=.72 + .5 * up, shake=1 + 2.5 * u)
        x = .05 * u * np.sin(np.floor(b * 4) * 2.4 + ROW * 1.7) * exp(-roll * 1.2)              # it rattles sideways, it doesn't blink
        if u > .3:
            wire = np.exp(-((W - x) / (.12 - .085 * up)) ** 2)
            h = np.maximum(h, wire * (1.3 * up))
        r.ceiling = dye(h, GAS)
        lamps = np.exp(-((np.abs(W) - .955 + .9 * up) / .03) ** 2) * (1 - up)                     # the gantry closes in on it
        put(r.ceiling, lamps * .8, GOLD)
    if "triangle" in r.want:
        turn = b + .22 * b * b                                                                   # faster and faster
        spin = soft(np.cos(2 * pi * (TRI_RING * 3 - turn)) * 1.4 - .4 + .9 * u ** 3)
        r.triangle = dye(spin * (.55 + .65 * u), GAS)
    if "movers" in r.want:
        spots(r, .5)
        r.heads.dim[INNER] = .5 * ease(u, .5, 1)
        r.heads.paint(INNER, "blue")


def hold_breath(q, m, r):
    """0:30.7. The wire snaps. Black. A voice, very far away, at the tip; and in the last beat the igniter: sparks, nearer and nearer to each other."""
    b = q.beat
    radio(m, r, .9, low=.5)
    if "ceiling" in r.want:
        put(r.ceiling, np.exp(-(W / .012) ** 2) * exp(-b / .10) * (ROW > -1), VIOLET)                # afterimage
        if b > 1:
            for n in range(6):                                                                     # six sparks between beats 1 and 2
                a = b - (1.0 + (1 - (1 - n / 6) ** 1.5))
                if 0 <= a < .3:
                    x = ((n * .618) % 1 - .5) * (1 - n / 7)
                    put(r.ceiling, (np.exp(-((W - x) / .05) ** 2) * np.exp(-((ROW - (n * 3) % 5 * (1 - n / 7)) / .4) ** 2)) * exp(-a / .10), GLARE)
    if "movers" in r.want:
        spots(r, .4)


# ══ 2. drop 1: one flame ══════════════════════════════════════════════════════════════════

def lift_off(q, m, r):
    """0:32. LIFT-OFF. White, then one flame through the whole room, knots standing in it. It coughs where the record does (32.7, 38.8 and 39.1: real holes)."""
    (_, k), (_, s) = since(m, KICKS), since(m, SNARES)
    b, t = q.beat, m.pos
    first = q.beat * T.beat_s
    hole = 1.0
    if t < 40:                                                             # a cough: the flame is cut off at the nozzle and what is left flies out
        for a, z in ((32.72, 33.30), (38.40, 38.64), (38.78, 38.99), (39.08, 39.31)):
            if a <= t < z:
                hole = ROW < -1
                hole = np.clip(ROW - (t - a) * 40 + .5, 0, 1) if a in (32.72, 38.40) else 0.0
    r.strobe = first < 1.0 or 38.6 < t < 39.4
    if "ceiling" in r.want:
        high = ease(b, 14, 14.15) * (b < 16)                               # 41.3: the bass goes up a step, and the knots move together
        h, out = plume(m, .54 + .24 * q.u, 3.0 - .6 * high, length=8.5 * ease(first, -.02, .2) if first < .3 else 9, kick=k)
        h = np.maximum(h, pressed(m, k, 1.0)) * hole
        r.ceiling = dye(h, GAS)
        rim(r, out, s)
        if 32.80 < t < 33.30:                                              # what is heard in the first cough: three spits of gas
            for a, x, z in ((32.84, -.5, 2), (33.02, .45, 4), (33.15, -.2, 6)):
                if t >= a:
                    put(r.ceiling, ball(x, z, .9) * exp(-(t - a) / .09) * 1.3, VIOLET)
    burning = np.all(hole == 1)
    if burning or t < 38:
        nozzle(m, r, k, s, 1.0 if burning else .25)
    if burning:
        fire_spots(r, k, s, "blue", "magenta")
    elif "movers" in r.want:
        spots(r, .5)
        r.heads.paint(INNER, "blue")
        r.heads.paint(OUTER, "magenta")
        r.heads.paint(MID, "blue")
    flash(r, first, 1.0, .07)


def shivers(q, m, r):
    """0:42.7. A step up, and the bass shivers in sixteenths: the knots jump one place further down the stream with each."""
    (_, k), (_, s) = since(m, KICKS), since(m, SNARES)
    if "ceiling" in r.want:
        n = q.beat * 6                                                      # sixteenth triplets
        h, out = plume(m, .62, 2.2, shift=np.floor(n) * .74 + .74 * ease(n % 1, 0, .5), length=9, kick=k)
        r.ceiling = dye(np.maximum(h, pressed(m, k)), GAS, PLASMA, .5)
        rim(r, out, s)
    nozzle(m, r, k, s, speed=2)
    fire_spots(r, k, s, "blue", "magenta")


BALLS = ((-.50, 1.1, .85, .10, .16), (.42, 2.8, 1.15, -.07, -.12), (-.22, 4.6, .9, .10, .16), (.64, 5.8, .7, -.10, .10), (-.62, 6.5, .75, .05, -.12))


def cut_off(q, m, r):
    """0:44. ENGINE CUT-OFF, and only the bass hangs. The flame comes apart and, with nothing that pulls at it, turns into round blue balls that float. Nothing in the
    room moves fast. Behind them, for the first time, stars. At 46.0 somebody talks."""
    t = q.beat * T.beat_s
    if "ceiling" in r.want:
        loose = ease(t, 0, .9)
        h = np.zeros((STRIPS, LEDS), np.float32)
        for x, z, size, vx, vz in BALLS:
            h = np.maximum(h, ball(x * loose + vx * t, 3.5 + (z - 3.5) * (.75 + .25 * loose) + vz * t, size * (.8 + .3 * loose), .85) * (1.0 - .09 * t))
        last, _ = plume(m, .56 * (1 - .8 * loose), 3.0, power=1 - ease(t, 0, .6), kick=t, length=9)
        r.ceiling = dye(np.maximum(h * ease(t, .1, .7), last), GAS)
        stars(m, r, .9 * ease(t, .5, 1.3), roll=.02 * t)
    if "triangle" in r.want:
        put(r.triangle, np.full(TRI_RING.shape, .8 * exp(-t / .35)), BLUE)
        if m.pos > 45.95:
            radio(m, r, .9)
    pilot(m, r, .8 * ease(t, .8, 1.5))
    drift_spots(m, r, t)


def cough(q, m, r):
    """0:46.7. The kick wants to start the engine: a fireball, and it is out. In the hole the voice is alone."""
    t = q.beat * T.beat_s
    if "ceiling" in r.want:
        r.ceiling = dye(ball(0, .8 + t * 9, 1.6 + 2 * t, 1.4) * 1.5 * exp(-t / .09), GAS)
        stars(m, r, .9, roll=.053)
    if t > .12:
        radio(m, r, 1.0, low=.5)
    if "triangle" in r.want:
        put(r.triangle, np.full(TRI_RING.shape, exp(-t / .06)), ICE)
    if "movers" in r.want:
        spots(r, .5)


def gimbal(q, m, r):
    """0:47.3. It burns again, and now it steers: the flame leans to one wall on the kick and is thrown to the other on the snare. In bar 20 the sound is gated, and the flame
    is cut in pieces that fly to the back."""
    (_, k), (_, s) = since(m, KICKS), since(m, SNARES)
    b, t = m.beat, m.pos
    first = q.beat * T.beat_s
    r.strobe = 49.15 < t < 49.75 or 52.6 < t < 53.1                       # fills
    if "ceiling" in r.want:
        n = np.floor(b)                                                     # a new direction with each beat, reached in a third of it
        side = lambda j: (.0, .62, -.62)[0 if j < 0 else 1 + int(j) % 2]  # noqa: E731
        lean = side(n - 1) + (side(n) - side(n - 1)) * ease(b % 1, 0, .38)
        h, out = plume(m, .50, 3.1, bend=lean, length=9, kick=k)
        if 50.66 < t < 52.67:                                               # the gates, as dark cuts running down the stream
            h = h * (.12 + .88 * flow(m, ROW * .045, "air", .35, .75))
        if 52.14 < t < 52.32 or 50.45 < t < 50.62:
            h = h * .1
        r.ceiling = dye(np.maximum(h, pressed(m, k, .9) * (t < 50.6 or t > 52.6)), GAS, PLASMA, .25)
        rim(r, out, s)
    nozzle(m, r, k, s)
    if "movers" in r.want:
        fire_spots(r, k, s, "blue", "magenta", side=48)
    flash(r, first, .8, .05)


def shudder(q, m, r):
    """0:57.3. Something is about to tear. Ten pulses, and the flame is a row of discs that jump."""
    (_, k), (_, s) = since(m, KICKS), since(m, SNARES)
    r.strobe = True
    if "ceiling" in r.want:
        n = q.beat * 6
        gate = max(0.0, 1 - (n % 1) * 1.05) ** .7
        on = ((ROW + np.floor(n)) % 3 == 0)
        wide = .45 + .06 * n
        h = soft((wide - np.abs(W)) / .2 + .5) * np.where(on, 1.15 * gate + .1, .30)
        r.ceiling = dye(h, GAS, PLASMA, .6)
        rim(r, np.abs(W) - wide, s)
    nozzle(m, r, k, s, .5 + .5 * flow(m, 0), speed=3)
    fire_spots(r, k, s, "white", "magenta")


def separation(q, m, r):
    """0:58.7. STAGE SEPARATION, and it lasts five seconds. A ring of light bursts from the booth. Then the burning stage lets go of us and sinks away toward the back, one step deeper at each
    chord (60.0, 61.3, 62.7), wider, slower, blue to violet to magenta. Where it was, there are stars."""
    b = q.beat
    t = b * T.beat_s
    if "ceiling" in r.want:
        c = 1.4 + .12 * b + 1.45 * ease(b, 1.8, 3.2) + 1.45 * ease(b, 3.8, 5.2) + 1.5 * ease(b, 5.8, 7.0) + 1.8 * ease(b, 7, 8)
        melt = b / 8
        tall = 1.6 + 2.6 * (1 - ease(b, 0, 3)) - .1 * melt
        edge = (.42 + .75 * melt + .6 * exp(-b / 1.2)) * (1 + .05 * np.sin(m.pos * 3 + ROW))
        body = np.exp(-((ROW - c - .5 * W ** 2 * melt) / tall) ** 2) * soft((edge - np.abs(W)) / .3 + .5)
        lava = .8 + .2 * np.sin(W * 5 + 1.5 * np.sin(m.pos * .9 + ROW) + ROW * 1.2)
        near = np.where(ROW < c, soft((ROW - c + 2.4) / 1.8), 1)                                 # a clean cut on our side
        h = body * lava * near * (1.30 - .55 * melt) * (1 - ease(b, 7.2, 8)) + .30 * exp(-b / .9) * np.exp(-ROW / 5)
        r.ceiling = dye(h, PLASMA, HEAT, ease(melt, .3, .95)) if melt > .28 else dye(h, GAS, PLASMA, ease(melt, 0, .28))
        rho = np.hypot(W * 1.2, (ROW + .5) / 5.5)
        put(r.ceiling, np.exp(-((rho - t * 1.9) / .12) ** 2) * exp(-t / .28), ICE)
        stars(m, r, .9, front=c - 1.6)
    if "triangle" in r.want:
        bolts = min((b - a for a in (0, 2, 4, 6) if b >= a), default=9)
        k = np.exp(-((TRI_RING * 3 + .5) % 1 - .5) ** 2 / .0025)                                  # three bolts, one in each corner
        put(r.triangle, k * exp(-bolts / .5), ICE)
        r.triangle = np.maximum(r.triangle, dye(np.full(len(TRI_RING), (.95 * exp(-t / .5)).__float__()), GAS))
    pilot(m, r, .8 * ease(b, 3, 5))
    if "movers" in r.want:
        spots(r, .4 + .55 * melt_(b), 2.40 - .25 * ease(b, 1, 8))
        r.heads.dim[INNER] = .8 * (1 - ease(b, 5, 7.6)) * ease(t, .1, .3)
        r.heads.paint(INNER, "blue" if b < 4 else "magenta")
        r.heads.dim[INNER] *= min(1.0, 5 * abs(b - 4))
    flash(r, t, 1.0, .06)


def melt_(b):
    return ease(b, 0, 7)


def second_engine(q, m, r):
    """1:04. A kick, the bass turns over once like a starter motor, and half a bar without any ground: two sparks, one on each side."""
    b = q.beat
    t = b * T.beat_s
    if "ceiling" in r.want:
        turn = ease(b, .1, .5) * (1 - ease(b, .6, 1))
        glow = np.exp(-ROW / (.8 + 2.4 * turn)) * (np.exp(-((np.abs(W) - .62) / .2) ** 2)) * (1 - ease(b, .9, 1.05))
        r.ceiling = dye(glow * (.55 + .6 * exp(-t / .1)), PLASMA)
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
        spots(r, .5)


def twin_burn(q, m, r):
    """1:05. The second stage has two engines, and they burn along the walls: the crowd stands in a black street between two fires, violet now. Where the sub is taken away (68.1), so are they."""
    (_, k), (_, s) = since(m, KICKS), since(m, SNARES)
    t, first = m.pos, q.beat * T.beat_s
    if "ceiling" in r.want:
        fast = t >= 70.66                                                   # shivering again: the knots run
        n = (m.beat % 4) * 6
        shift = np.floor(n) * .74 + .74 * ease(n % 1, 0, .5) if fast else 0
        c = .80 - .16 * exp(-k / .15)
        a, oa = plume(m, .42, 2.5, shift=shift, length=9, kick=k, x0=c)
        z, oz = plume(m, .42, 2.5, shift=shift, length=9, kick=k, x0=-c)
        gone = 0.0 if 68.15 < t < 68.85 else 1.0
        r.ceiling = dye(np.maximum(np.maximum(a, z), pressed(m, k, .8)) * gone, PLASMA, GAS, .15)
        rim(r, np.minimum(oa, oz), s, reach=1.1)
        if not gone:
            stars(m, r, 1)
    nozzle(m, r, k, s, fire=PLASMA)
    fire_spots(r, k, s, "blue", "magenta", side=44, gain=0 if 68.15 < t < 68.6 else 1)
    r.strobe = 68.6 < t < 69.1
    flash(r, first, .9, .05)


def climb_out(q, m, r):
    """1:12. The fires draw together, lift off the booth and climb; what they leave behind is black. The riser ends in a line on the last strip, and that goes out."""
    b = q.beat
    (_, k), (_, s) = since(m, KICKS), since(m, SNARES)
    if "ceiling" in r.want:
        u = ease(b, .3, 4)
        a, oa = plume(m, .36 * (1 - .5 * u), 2.5, length=9, x0=.8 * (1 - u), power=.95, kick=k)
        z, _ = plume(m, .36 * (1 - .5 * u), 2.5, length=9, x0=-.8 * (1 - u), power=.95, kick=k)
        gone = soft((ROW - 7.6 * u ** 1.4 + .9) / 1.2)
        h = np.maximum(a, z) * gone * .95 + pressed(m, k, .5)
        line = np.exp(-(W / (1.2 - .7 * u)) ** 4) * (ROW == 7) * u * 1.1
        r.ceiling = dye(np.maximum(h, line), PLASMA, GAS, u)
        rim(r, oa, s, .7)
        stars(m, r, .9, front=7.6 * u ** 1.4 - 1)
    nozzle(m, r, k, s, .9 * (1 - ease(b, 2.5, 4)), fire=PLASMA)
    pilot(m, r, .8 * ease(b, 3, 4))
    fire_spots(r, k, s, "blue", "magenta", gain=.8 * (1 - ease(b, 3, 3.9)))


# ══ 3. in orbit ═══════════════════════════════════════════════════════════════════════════

PUFFS = ((-.5, 1.5), (.45, 4.2), (.1, 2.2), (-.6, 5.4), (.6, 1.2), (-.2, 3.8), (.35, 6.2), (-.4, 2.8))


def orbit(q, m, r):
    """1:15. No bass, chords, a kick and a snare. Black and stars. Every kick lets go one ball of fire that floats and burns out; every snare one star flares up. The chords breathe on the triangle."""
    (ik, k), (is_, s) = since(m, KICKS), since(m, SNARES)
    if "ceiling" in r.want:
        h = np.zeros((STRIPS, LEDS), np.float32)
        for j in range(3):
            a = (m.beat - KICKS[ik - j]) * T.beat_s if ik - j >= 0 else 9
            if a < 3.4 and KICKS[ik - j] >= 112:
                x, z = PUFFS[(ik - j) % 8]
                h = np.maximum(h, ball(x + .06 * a * (-1) ** (ik - j), z + .28 * a, (.8 + 1.3 * ease(a, 0, .5) + .1 * a), 1.2) * (1.2 * ease(a, -.02, .1) * exp(-a / 1.25)))
        r.ceiling = dye(h, GAS, PLASMA, .5 * q.u)
        roll = .012 * q.beat
        stars(m, r, .8, roll)
        st, x, _ = STARS[(is_ * 5) % 12]
        x = (x + roll + 1.05) % 2.1 - 1.05
        g = exp(-s / .22)
        put(r.ceiling, (ROW == st) * np.exp(-np.abs(W - x) / (.05 + .30 * g)) * g, ICE)
        put(r.ceiling, (np.abs(ROW - st) == 1) * np.exp(-((W - x) / .05) ** 2) * g * .8, ICE)      # a cross, like in a lens
    if "triangle" in r.want:
        wave = flow(m, TIP * .5, "mid", .55, .95) * (.5 + .5 * np.sin(TIP * 9 - m.beat * pi / 2))
        r.triangle = dye(wave * .75 + .12, AIR, PLASMA, .5 * q.u)
    pilot(m, r, .8)
    if "movers" in r.want:
        spots(r, .95, 2.46, side=50)
        r.heads.dim[INNER] = [.35 * exp(-k / .5) * (j == ik % 4) for j in range(4)]
        r.heads.paint(INNER, "blue")


PORTS = ((-.45, 5.2), (.45, 4.6), (.1, 1.9), (-.55, 2.3), (.5, 2.6), (.2, 5.4), (-.5, 4.4), (.55, 3.6), (0, 1.8), (-.35, 2.4))


def porthole(q, m, r):
    """1:25. The bass is back, warm and round. The ship rolls slowly and the sun comes in through a porthole: one big round patch of light that wanders over the ceiling, a push with every kick, with a gold
    rim. Low notes at the back, high ones near the booth. When the sub stops (87.7, 91.7, 93.0) we are in the shadow."""
    (ik, k), (_, s) = since(m, KICKS), since(m, SNARES)
    n = ik - int(np.searchsorted(KICKS, 128 - .01))
    if "ceiling" in r.want:
        x0, z0 = PORTS[max(0, n - 1) % 10]
        x1, z1 = PORTS[n % 10]
        u = 1 - exp(-k / .14)
        x, z = x0 + (x1 - x0) * u + .05 * k, z0 + (z1 - z0) * u + .12 * k
        dark = ease(m.level("sub"), .25, .7)
        rho = np.hypot((W - x) / .56, (ROW - z) / 2.35)
        glass = soft((1 - rho) / .1 + .5)
        shade = .62 + .16 * flow(m, rho * .1) + .22 * (W - x) / .56 * -.6 + .35 * exp(-k / .2)
        r.ceiling = dye(glass * shade * dark, AIR)
        g = np.exp(-((rho - 1.03) / .06) ** 2) * dark
        put(r.ceiling, g * (.35 + .65 * exp(-s / .25)), GOLD)
        put(r.ceiling, np.exp(-((rho - 1.05 - 1.4 * s) / .09) ** 2) * exp(-s / .18), MAGENTA)
        stars(m, r, .7 * (1 - .5 * dark), .012 * 16 + .02 * q.beat)
    if "triangle" in r.want:
        wave = flow(m, TIP * .3, "mid", .55, .95)
        spin = .5 + .5 * np.cos(2 * pi * (TRI_RING - m.beat / 8))
        r.triangle = dye((.25 + .5 * wave) * (.3 + .7 * spin) + .35 * exp(-k / .15), AIR)
        put(r.triangle, np.exp(-(TIP / .16) ** 2) * exp(-s / .2) * .9, MAGENTA)
    pilot(m, r, .8)
    if "movers" in r.want:
        spots(r, .8, 2.36, side=46)
        r.heads.dim[INNER], r.heads.dim[OUTER] = .5 * exp(-k / .35), .55 * exp(-s / .25)
        r.heads.paint(INNER, "cyan")
        r.heads.paint(OUTER, "magenta")


STORMS = RNG.uniform(0, 1, (64, 3))


def night_side(q, m, r):
    """1:36. The bass falls off the edge of the world and the drums stop. We fly over the night: thunderstorms far below, violet light that blooms without a sound, one here, one there, and a
    satellite (one spot of light) that crosses the back wall. The darkest ten seconds; the pilot flame is still on."""
    b = q.beat
    if "ceiling" in r.want:
        fall = np.exp(-((ROW - b * 1.75) / (1.1 + .25 * b)) ** 2) * m.level("sub") * 1.35 * np.exp(-(W / (.5 + .12 * b)) ** 2) if b < 5 else 0
        h = np.zeros((STRIPS, LEDS), np.float32) + fall
        for n in range(int(b * 1.5) - 4, int(b * 1.5) + 1):                                      # a bloom every two thirds of a beat, each with its own rhythm
            if n >= 2:
                rx, rz, ra = STORMS[n % 64]
                a = b - (n + .5 * ra) / 1.5
                if 0 <= a < 2.4:
                    flick = 1 if ra < .5 else .6 + .4 * np.cos(a * 9)
                    k = ease(a, 0, .18) * exp(-a / .75) * flick
                    cloud = np.exp(-((W - 1.7 * rx + .85) / (.38 + .40 * ra)) ** 2 - ((ROW - 7 * rz) / (1.7 + 1.0 * ra)) ** 2) * (.8 + .2 * np.sin(W * 23 + n))
                    h = np.maximum(h, cloud * k * (1.0 + .35 * q.u))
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
    """1:47. The sub dives a second time. Now the kick is on every beat, and every bar more engines burn: one, two, three, five thin flames, and each beat pushes a bulge through all of them."""
    b = q.beat
    (_, k) = since(m, KICKS)
    n = min(3, int(b // 4))
    if "ceiling" in r.want:
        dive = np.exp(-((ROW - 8 * ease(b, 0, 3.2) ** .7) / 1.3) ** 2) * (1 - ease(b, 2.4, 4)) * np.exp(-(W / (.4 + .15 * b)) ** 2)
        h = dive * .95
        for j, x in enumerate(LANES[n]):
            new = n > 0 and j >= len(LANES[n - 1])
            grow = ease(b - 4 * n, 0, .5) if new or n == 0 else 1.0
            f, _ = plume(m, .13 + .05 * (n == 0) + .006 * b, 2.4 - .1 * n, shift=b * .5 * (1 if j % 2 else -1), x0=x, length=(4 + .35 * b) * grow + (n == 3) * 4, kick=k, power=.70 + .022 * b, white=.35)
            h = np.maximum(h, f)
        r.ceiling = dye(h, PLASMA, GAS, .6 * (1 - q.u))
        heat = ease(b, 9, 16)                                                                    # the walls begin to glow
        put(r.ceiling, soft((np.abs(W) - 1.1 + .22 * heat) / .15) * heat * .8 * (.4 + .6 * flow(m, ROW * .05, "air", .4, .8)), MAGENTA)
    if "triangle" in r.want:
        turn = b * .5 + .06 * b * b
        r.triangle = dye(soft(np.cos(2 * pi * (TRI_RING * (n + 1) - turn)) * 1.2 + .1) * (.45 + .04 * b) + .4 * exp(-k / .12), PLASMA)
    pilot(m, r, .8 * (1 - q.u))
    if "movers" in r.want:
        spots(r, .5)
        r.heads.dim[INNER] = np.where(np.arange(4) <= n, .35 + .4 * exp(-k / .2), 0) * ease(b, 1, 4)
        r.heads.paint(INNER, "blue")


def go_no_go(q, m, r):
    """1:57. All of it off at once. Mission control: a voice in the triangle, twice (117.5, 118.4), then a third of a second of nothing (119.0). One hit, and the gas begins to hiss."""
    b = q.beat
    t = b * T.beat_s
    radio(m, r, .95 if not 118.92 < m.pos < 119.33 else 0, low=.5)
    if "ceiling" in r.want:
        h = np.exp(-(7 - ROW) / 1.0) * exp(-t / .2) * 1.1                                       # what was in the pipes is thrown on the back wall
        a = b - 3
        if a >= 0:                                                                                # 119.33: the hit, then the hiss grows out of the nozzle
            h = h + np.exp(-ROW / (.5 + 3 * a)) * soft((.25 + .6 * a - np.abs(W)) / .3 + .4) * (.75 * exp(-a / .12) + .5 * a * (.7 + .3 * np.sin(W * 40 + np.floor(m.pos * 24) * 2.4 + ROW)))
        r.ceiling = dye(h, PLASMA)
        if m.pos < 119.33:
            stars(m, r, .8 * ease(t, .2, .6), .3)
    if "movers" in r.want:
        spots(r, .5)


def false_start(q, m, r):
    """2:00. It lights! Five flames, full length ... and the sub sinks and takes them along to the back wall. Then, over nothing but noise that climbs, tracer lights: one on another strip
    with every sixteenth, faster and hotter, all of them toward the middle. A snare. Black."""
    b = q.beat
    t = b * T.beat_s
    if "ceiling" in r.want:
        h = np.zeros((STRIPS, LEDS), np.float32)
        if b < 4.4:
            sink = ease(b, .4, 3.6)
            for j, x in enumerate(LANES[3]):
                f, _ = plume(m, .16, 2.2, x0=x, length=9, power=1.12 - .5 * sink, kick=t, white=.35)
                h = np.maximum(h, f)
            h = h * soft((ROW - 7.8 * sink + 1) / 1.4) * (1 - ease(b, 3.4, 4.4))
        r.ceiling = dye(h, PLASMA, HEAT, .7 * ease(b, 1, 4))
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
    if "triangle" in r.want:
        if b < 7:
            spin = soft(np.cos(2 * pi * (TRI_RING * 3 - b - .28 * b * b)) * 1.3 - .3 + ease(b, 5, 7))
            r.triangle = dye(spin * (.95 * exp(-t / .4) + .2 + .95 * ease(b, 2, 7)), PLASMA)
    if "movers" in r.want:
        spots(r, .5)
        n = int(b * 2)
        if 4 <= b < 7:
            r.heads.dim[INNER] = [.4 * (n % 4 == j) * exp(-(b * 2 % 1)) for j in range(4)]
    a = (b - 7) * T.beat_s
    if 0 <= a < .22:
        flash(r, a, .95, .06)
    elif a >= .22:
        r.ceiling[:] = 0
        r.triangle[:] = 0
        c = m.pos - 125.0                                                                         # 125.0: one kick too early, and it dies
        if c >= 0:
            put(r.ceiling, np.exp(-ROW / .9) * np.exp(-(W / .3) ** 2) * exp(-c / .06), VIOLET)
    if a > .3:
        pilot(m, r, .9)


# ══ 4. drop 2: inside the fire ════════════════════════════════════════════════════════════

def inside(m, r, kick, snare, fire=PLASMA, cx=0.0, cell=3.4, speed=1.0, back=False, rims=.2, heat=1.0, other=None, mix=0.0, cover=9.0, glow=.0, floor=.44):
    """The whole ceiling burns. What you see in it are shock waves, arcs around the engine that open to the back and run there (back=True: around our nose,
    from the back wall to the booth: we fall). The bass runs through them as it sounds, the kick is a white front, the snare comes from the walls."""
    if "ceiling" not in r.want:
        return
    x = W - cx
    row = 7 - ROW if back else ROW
    s = row - 2.6 * x ** 2 / (1 + abs(cx))                                                        # the same s = the same arc
    stream = flow(m, np.maximum(0, s + 3) * .034)
    arc = (.5 + .5 * np.cos(2 * pi * (s / cell - m.beat * speed))) ** 2
    grain = .07 * np.sin(W * 26 + ROW * 2.2 - m.pos * 9) * np.sin(W * 11 - ROW + m.pos * 6)
    h = (floor + (.86 - floor) * arc + .18 * stream + grain) * heat
    front = -4 + 12.5 * kick / .30
    h = h + .75 * np.exp(-((s - front) / .8) ** 2) * (kick < .45)
    duck = 1 - .55 * exp(-(kick / .05) ** 2)                                                       # the room draws in its breath for a blink before the front comes
    h = h * duck * soft(cover - row)
    r.ceiling = dye(h, fire, other, mix)
    wall = np.abs(W) - 1 + rims + .05 * np.sin(ROW * 1.9 + m.pos * 5) + .03 * np.sin(ROW * 4.1 - m.pos * 8)
    hot = exp(-snare / .20)
    put(r.ceiling, soft(wall / .16 + .25 + .9 * hot) * (glow + (1 - glow) * hot) * duck, MAGENTA)
    if fire is HEAT:                                                                               # falling, the very edge is gold
        put(r.ceiling, soft((wall - .55 * rims) / .08 + .3 * hot) * (.8 + .2 * hot) * duck, GOLD)
    put(r.ceiling, np.exp(-((np.abs(W) - 1 + rims + .55 * min(1, snare / .25)) / .06) ** 2) * hot * (snare < .5), GOLD if fire is not HEAT else GLARE)


def wide_spots(r, kick, snare, a, b, gain=1.0):
    """Drop 2: eight spots all round the room, no longer pressed together: the kick has the back wall, the snare the sides."""
    fire_spots(r, kick, snare, a, b, gain, 1.25, 40)


def second_ignition(q, m, r):
    """2:05. DROP 2. Not a flame over us any more: we are in it. From the booth it takes the whole ceiling in a fifth of a second."""
    (_, k), (_, s) = since(m, KICKS), since(m, SNARES)
    t = q.beat * T.beat_s
    r.strobe = t < 1.0
    inside(m, r, k, s, cover=9 * ease(t, -.05, .2) if t < .25 else 9)
    if q.beat > 3.93:
        r.ceiling[:] = 0
    nozzle(m, r, k, s, fire=PLASMA, speed=1.5)
    wide_spots(r, k, s, "white", "magenta")
    flash(r, t, 1.0, .08)


def _chop(q, m):
    """(which bass note, beats into it, how long it is) in a chopped bar, or None in a hole."""
    bar = int(m.bar + 1e-6)
    b = m.beat - (bar - 1) * 4
    for n, (a, z) in enumerate(CHOPS.get(bar, ())):
        if a <= b < z:
            return bar, n, b - a, z - a
    return None


def steering_jets(q, m, r):
    """2:08, 2:13, 2:18. The chopped bars. The engine is off and the ship rolls: every note of the bass is one burst of two jets, opposite each other (left front and right back, then right front and
    left back). Between the bursts it is black."""
    _, s = since(m, SNARES)
    r.strobe = q.beat < 1 or 1.8 < q.beat < 3
    c = _chop(q, m)
    if "ceiling" in r.want:
        stars(m, r, .8, .1)
        if c:
            bar, n, a, long = c
            side = 1 if (n + bar // 2) % 2 else -1
            t = a * T.beat_s
            reach = 1.6 * ease(t, -.03, .10)
            fade = 1 - .3 * a / long
            h = np.zeros((STRIPS, LEDS), np.float32)
            for sx, zc in ((side, 1.5), (-side, 5.5)):
                far = 1 - W * sx                                                                  # 0 at its wall .. 2 at the other
                spread = 1.15 + 1.1 * far
                jet = soft((reach - far) / .35) * np.exp(-((ROW - zc) / spread) ** 4)
                disc = .5 + .5 * np.cos(2 * pi * (far / .42 - t * 5))
                h = np.maximum(h, jet * (.86 + .26 * disc * np.exp(-far) + .15 * np.exp(-far / .22) + .4 * exp(-t / .04)) * fade)
            r.ceiling = np.maximum(r.ceiling, dye(h, PLASMA, GAS, .35 * (n % 4 == 3)))
            lip = np.zeros_like(h)
            for sx, zc in ((side, 1.5), (-side, 5.5)):
                far = 1 - W * sx
                lip = np.maximum(lip, np.exp(-((far - reach + .05) / .07) ** 2) * (np.abs(ROW - zc) < 2.1))
            put(r.ceiling, lip * (.5 + .5 * exp(-s / .2)), MAGENTA)
    if "triangle" in r.want:
        if c:
            side = 1 if (c[1] + c[0] // 2) % 2 else -1
            k1 = np.where(TRI_SIDE == (2 if side > 0 else 1), 1.0, np.where(TRI_SIDE == 0, .5 * (TRI_X * side < 0), 0))
            r.triangle = dye(k1 * (.8 + .4 * exp(-c[2] / .12)) * (1 - .4 * c[2] / c[3]), PLASMA)
        elif m.bar > 53.7:
            radio(m, r, .9, curve="high", low=.4)                                                # 141: birds in the radio
    if "movers" in r.want:
        spots(r, 1.25, side=40)
        if c:
            side = (c[1] + c[0] // 2) % 2
            on = [0, 1, 4, 5] if side else [2, 3, 6, 7]
            r.heads.dim[on] = exp(-c[2] / .35)
        r.heads.paint(slice(0, 12), "magenta")
    if q.beat < 1:
        flash(r, q.beat * T.beat_s, .6, .05)                                                      # the kick on the one


def _held(q, m, r, cx, **kw):
    """A held bar starts with a beat of growling, then the engine is on."""
    (_, k), (_, s) = since(m, KICKS), since(m, SNARES)
    if q.beat < 1:
        return steering_jets(q, m, r)
    t = (q.beat - 1) * T.beat_s
    inside(m, r, min(k, t), s if q.beat > 1.3 else 9, cx=cx, **kw)
    nozzle(m, r, min(k, t), s, fire=PLASMA, speed=1.5)
    wide_spots(r, min(k, t), s, "cyan", "magenta")
    flash(r, t, .75, .05)


def burn_left(q, m, r):
    """2:11. The roll ends, engine on: the fire comes from the left corner."""
    _held(q, m, r, .8, cell=3.2)


def burn_right(q, m, r):
    """2:16. ... and now from the right, closer together. Somebody shouts first."""
    _held(q, m, r, -.8, cell=2.7, speed=1.0, rims=.25)


def full_burn(q, m, r):
    """2:21. The third time it lasts two bars, from the middle, and a tone climbs through it (141.4): a tear of white that runs down the middle to the back.
    At 144.0 and 145.3 the bass goes up, and it gets hotter each time."""
    (_, k), (_, s) = since(m, KICKS), since(m, SNARES)
    b = q.beat
    step = (b >= 4) + (b >= 6)
    inside(m, r, k, s, cell=2.9 - .3 * step, speed=1 + .25 * step, rims=.25 + .12 * step, heat=1 + .05 * step, other=GAS, mix=.25 * step, glow=.3 * step)
    if "ceiling" in r.want and b < 1.1:
        put(r.ceiling, np.exp(-(W / (.03 + .10 * b)) ** 2) * soft(9 * b - ROW) * (1 - ease(b, .9, 1.1)), GLARE)
    nozzle(m, r, k, s, fire=PLASMA, speed=2)
    wide_spots(r, k, s, "white" if step else "cyan", "magenta")
    r.strobe = b < .5
    flash(r, b * T.beat_s, .9, .05)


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
    pilot(m, r, ease(t, .8, 1.4))
    drift_spots(m, r, t, .25)
    flash(r, t, .8, .05)


def last_words(q, m, r):
    """2:29. No bass. The sun goes down behind the planet: only its edge is left, a wire of light. Radio, many voices. At 151.4 it tips over: the wire turns magenta
    and slides toward us."""
    b = q.beat
    t = b * T.beat_s
    if "ceiling" in r.want:
        stars(m, r, .9, .13)
        fall = ease(b, 3.0, 4.0)
        s = ROW - (2.4 - 3.6 * fall) - 1.9 * W ** 2
        k = np.exp(-(s / .5) ** 2) * (.35 + .65 * np.exp(-((W - .9 + .42 * b) / .5) ** 2))           # the last sun wanders along it
        put(r.ceiling, k * (.85 if b > .1 else 1), BLUE * (1 - fall) + MAGENTA * fall)
        put(r.ceiling, np.exp(-(s / .5) ** 2) * np.exp(-((W - .9 + .42 * b) / .1) ** 2) * (1 - fall), ICE)
        glow = soft(s / 6 + .2 * fall) * fall * .7
        r.ceiling = np.maximum(r.ceiling, dye(glow * (s > 0), HEAT))
        r.ceiling = np.maximum(r.ceiling, dye(np.exp(-(7 - ROW) / .8) * np.ones_like(W) * exp(-t / .12), PLASMA))
    radio(m, r, .95, low=.55, speed=.4)
    if "movers" in r.want:
        spots(r, .88, 2.48)


# ══ 5. re-entry ═══════════════════════════════════════════════════════════════════════════

def _fall(q, m, r, late=False, **kw):
    """The fire from the other side: magenta, gold at the walls, from the back over the crowd to the booth."""
    (_, k), (_, s) = since(m, KICKS), since(m, SNARES)
    t = (q.beat - late) * T.beat_s
    inside(m, r, min(k, t) if late else k, s if t > .2 or not late else 9, HEAT, back=True, glow=.7, **kw)
    nozzle(m, r, k, s, fire=HEAT, speed=-1.5)
    wide_spots(r, k, s, "magenta", "yellow")


def re_entry(q, m, r):
    """2:32. RE-ENTRY. We fall, and the air itself burns."""
    _fall(q, m, r, cell=3.4, speed=1.0, rims=.12)
    if q.beat > 3.88:
        r.ceiling[:] = 0
    r.strobe = q.beat < 1
    flash(r, q.beat * T.beat_s, 1.0, .07)


STEPS_DOWN = {59: (6, 5, 4, 3, 2, 6, 4, 2, 0, 0), 60: (6, 3, 0), 61: (6, 4, 6, 4, 2, 0, 0), 63: (6, 6, 4, 2, 0, 4, 2, 0)}


def skipping(q, m, r):
    """2:35, 2:40, 2:45. The chopped bars again, and it has got rougher: we skip over the air like a stone. Every note is a slab, two strips from wall to wall, and each lands nearer to
    the booth. At 154.9 four in a row, one strip each."""
    _, s = since(m, SNARES)
    r.strobe = q.beat < 1 or 1.8 < q.beat < 3 or m.pos > 166.4
    c = _chop(q, m)
    if c:
        bar, n, a, long = c
        z = STEPS_DOWN[bar][n]
        t = a * T.beat_s
        if "ceiling" in r.want:
            thin = long < .2
            on = (ROW == z) | ((ROW == z + 1) & (not thin))
            ripple = .5 + .5 * np.cos(2 * pi * (np.abs(W) / .5 - t * 4))
            h = np.where(on, .80 + .22 * ripple + .5 * exp(-t / .05), 0) * (1 - .3 * a / long)
            wake = np.exp(-np.maximum(ROW - z - 1, 0) / 1.1) * (ROW > z + 1) * .5 * (1 - a / long)
            h = np.maximum(h, wake)
            if m.bar >= 61.75 and bar == 61:                                                      # 162.0: this one sinks
                h = np.exp(-((ROW - 1 - 7 * t / .27) / 1.6) ** 2) * 1.1
            r.ceiling = dye(h * np.ones_like(W), HEAT)
            hot = exp(-s / .2)
            put(r.ceiling, on * soft((np.abs(W) - .84 + .3 * hot) / .1), GOLD)
        if "triangle" in r.want:
            u = z / 6
            r.triangle = dye(np.exp(-((TRI_TIP - u) / .3) ** 2) * (1.0 - .4 * a / long) + .15, HEAT)
    elif "triangle" in r.want and q.beat > 3:
        radio(m, r, .8, MAGENTA, low=.5)
    if "ceiling" in r.want and not c:
        stars(m, r, .8, .1)
    if "movers" in r.want:
        spots(r, 1.25, side=40)
        if c:
            on = [[0, 7], [1, 6], [2, 5], [3, 4]][min(3, (6 - STEPS_DOWN[c[0]][c[1]]) // 2)]
            r.heads.dim[on] = exp(-c[2] / .35)
        r.heads.paint(slice(0, 12), "magenta")
    if q.beat < 1:
        flash(r, q.beat * T.beat_s, .6, .05)                                                      # the kick on the one


def heat_shield(q, m, r):
    """2:37. Growl first, then held, and the wobble runs through the arcs. The gold comes in from the walls."""
    if q.beat < 1:
        return skipping(q, m, r)
    _fall(q, m, r, True, cell=2.8, speed=1.0, rims=.22)
    flash(r, (q.beat - 1) * T.beat_s, .75, .05)


def blackout_phase(q, m, r):
    """2:43. No radio gets through this. Hotter, narrower, and we no longer fly straight: the nose swings from wall to wall."""
    (_, k), (_, s) = since(m, KICKS), since(m, SNARES)
    inside(m, r, k, s, HEAT, cx=.55 * sin(pi * q.beat / 2), cell=2.6, speed=1.25, back=True, rims=.24, glow=.75)
    nozzle(m, r, k, s, fire=HEAT, speed=-2)
    wide_spots(r, k, s, "magenta", "yellow")
    flash(r, q.beat * T.beat_s, .85, .05)


def everything(q, m, r):
    """2:48. The last eight beats of drums. A white tear climbs out of the booth against the fire (168.1), and with the two last steps of the bass (170.7, 172.0) the core turns white hot."""
    (_, k), (_, s) = since(m, KICKS), since(m, SNARES)
    b = q.beat
    step = (b >= 4) + (b >= 6)
    inside(m, r, k, s, HEAT, cell=2.7 - .2 * step, speed=1.25 + .25 * step, back=True, rims=.24 + .04 * step, heat=1 + .02 * step, glow=.8, floor=.64 + .06 * step)
    if "ceiling" in r.want:
        if b < 1.1:
            put(r.ceiling, np.exp(-(W / (.04 + .12 * b)) ** 2) * soft(9 * b - ROW) * (1 - ease(b, .9, 1.1)), GLARE)
        if step:                                                                                 # sparks torn off the shield, on every sixteenth somewhere else
            n = int(b * 4)
            for j in range(3 + 3 * step):
                a = (b * 4) % 1
                rx, rz, _ = STORMS[(n * 7 + j * 11) % 64]
                put(r.ceiling[int(rz * 7.99)], np.exp(-((W[0] - 1.9 * rx + .95) / (.03 + .10 * a)) ** 2) * (1 - a) ** 2, GLARE)
    nozzle(m, r, k, s, fire=HEAT, speed=-2)
    wide_spots(r, k, s, "white" if step else "magenta", "yellow")
    r.strobe = b < .5
    flash(r, b * T.beat_s, 1.0, .06)
    for a in (4, 6):
        if b >= a:
            flash(r, (b - a) * T.beat_s, .8, .05)


# ══ 6. down ═══════════════════════════════════════════════════════════════════════════════

def parachute(q, m, r):
    """2:53. One last kick, and no drums any more. A parachute opens: one big soft glow that swings from wall to wall, less each time, and sinks through its colours: magenta, violet, night blue. The voices are
    still there, on the triangle."""
    b = q.beat
    t = b * T.beat_s
    if "ceiling" in r.want:
        swing = .62 * exp(-t / 5.5) * np.cos(2 * pi * b / 5.33 + .02) * ease(t, 0, .8)
        open_ = ease(t, 0, 1.1)
        c = 3.2 + 1.6 * q.u
        rho = np.hypot((W - swing * (1.15 - .06 * ROW)) / (.35 + .42 * open_), (ROW - c) / (1.6 + 1.9 * open_))
        gore = .82 + .18 * np.cos((W - swing) * 14 / (1 + .12 * ROW))
        h = soft(1.35 - rho) * gore * (.86 - .22 * q.u + .14 * flow(m, rho * .25)) * (1 - ease(q.beat, 7.0, 10.3))
        h = h + .85 * exp(-t / .45)                                         # the last of the fire
        r.ceiling = dye(h, HEAT, PLASMA, ease(t, .4, 3.0)) if t < 3 else dye(h, PLASMA, AIR, ease(t, 3.0, 5.6))
        put(r.ceiling, np.exp(-((rho - 1.12) / .05) ** 2) * .55 * exp(-t / 1.6), GOLD)
    radio(m, r, .62 - .2 * q.u, VIOLET, low=.6, speed=.7)
    pilot(m, r, .8 * ease(t, 1, 2))
    if "movers" in r.want:
        spots(r, .9, 2.30 + .1 * exp(-t), sway=.5 * exp(-t / 5.5) * np.cos(2 * pi * b / 5.33) * ease(t, 0, .8))
        r.heads.dim[INNER] = .5 * (1 - ease(t, 3, 6)) * ease(t, .2, .8)
        r.heads.paint(INNER, "magenta")
    flash(r, t, 1.0, .08)


def from_the_ground(q, m, r):
    """3:00. Quite dark. And then we are outside, on the ground, and look up. The sub climbs one last time, and it is the pilot flame that goes: from the booth edge up both sides of the triangle to the tip, and
    off it, over all heads, faster and faster to the back wall, pushed by a small blue flame that lights our faces more and more. Cut."""
    way = min(1.0, max(0.0, (m.pos - 180.2) / 4.3))                        # 180.2 .. 184.5
    up = way / .34                                                         # 1: it leaves the triangle
    z = 2.0 + 5.3 * max(0.0, (way - .34) / .66) ** 1.35
    if "ceiling" in r.want:
        stars(m, r, .5 * ease(m.pos, 180, 182), .13)
        if up > 1:
            x = -.16 * sin(pi * (z - 2) / 5.3)
            fly = ease(up, 1, 1.25)
            back = z - ROW                                                                         # how far behind it
            cone = .04 + .15 * np.maximum(back, 0) * (.4 + way)
            fire = np.where(back > -.3, np.exp(-((W + .16 * np.sin(pi * np.clip(ROW - 2, 0, 5.3) / 5.3)) / cone) ** 2) * np.exp(-np.maximum(back, 0) / (1 + 5 * way)), 0)
            r.ceiling = np.maximum(r.ceiling, dye(fire * (.62 + .45 * way) * fly, AIR))
            near = np.exp(-((ROW - z) / .5) ** 2)
            put(r.ceiling, near / near.max() * np.exp(-((W - x) / .05) ** 4) * fly, GOLD * .45 + GLARE * .55)
    if "triangle" in r.want:
        radio(m, r, .40 * (1 - ease(m.pos, 178.7, 180.6)), VIOLET, low=.6, speed=.7)
        if way > 0 and up < 1.25:                                                                  # two lights that meet at the tip
            put(r.triangle, np.exp(-((TIP - 1 + min(1.0, up) ** 1.4) / .03) ** 2) * ease(up, 0, .1) * (1 - ease(up, 1, 1.25)), GOLD * .6 + GLARE * .4)
            put(r.triangle, soft((TIP - 1 + min(1.0, up) ** 1.4) * 4) * .35 * ease(up, 0, .2) * (1 - ease(up, .9, 1.25)), BLUE)
    pilot(m, r, .8 * (1 - ease(m.pos, 179.4, 180.2)))
    if m.pos >= 184.54:
        r.ceiling[:], r.triangle[:] = 0, 0


def answer(q, m, r):
    """3:04.5. One long tone: a point of light, very far away, on the last strip. Silence. Two short ones: at the tip of the triangle somebody has lit a new pilot flame. Then nothing."""
    t = m.pos
    if "ceiling" in r.want and 184.54 <= t < 185.23:
        put(r.ceiling, (ROW == 7) * np.exp(-(W / .016) ** 2), GLARE)
    if 185.64 <= t < 185.81 or 185.94 <= t < 186.11:
        pilot(m, r, 1.0, GOLD, .026)


SCENES = [
    (1, pilot_light),            # 0:00  one small light; sparks, and the burner catches side by side
    (5, gantry),                 # 0:11  vapour, and a street of gold lamps
    (9, engine_start),           # 0:21  the sub dives; the flame grows
    (11, clamps_hold),           # 0:27  everything rises: from a flame to a white wire
    (12.5, hold_breath),         # 0:31  black, a voice, sparks
    (13, lift_off),              # 0:32  DROP 1: one flame with knots in it
    (17, shivers),               # 0:43
    (17.5, cut_off),             # 0:44  weightless: balls of fire
    (18.5, cough),               # 0:47  the tiny hole
    (18.75, gimbal),             # 0:47  the flame leans left, right
    (22.5, shudder),             # 0:57
    (23, separation),            # 0:59  the stage falls away for five seconds
    (25, second_engine),         # 1:04  two sparks
    (25.5, twin_burn),           # 1:05  two fires along the walls
    (28, climb_out),             # 1:12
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
    (54, full_burn),             # 2:21  held for two bars
    (56, the_view),              # 2:27  weightless: the planet comes up
    (57, last_words),            # 2:29  sunset, radio
    (58, re_entry),              # 2:32  the fire comes from the other side
    (59, skipping),              # 2:35  chopped: slabs that fall
    (60, heat_shield),           # 2:37
    (61, skipping),              # 2:40
    (62, blackout_phase),        # 2:43
    (63, skipping),              # 2:45
    (64, everything),            # 2:48  the brightest five seconds
    (66, parachute),             # 2:53  a glow that swings
    (68.5, from_the_ground),     # 3:00  outside: a small light climbs away
    (70.206, answer),            # 3:04.5  a long tone; two short ones
]
