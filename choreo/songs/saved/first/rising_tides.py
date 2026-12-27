"""Levity & Lhasa Petik, "Rising Tides": the sea comes into the room, and her voice is the only warm light in it.

The eight strips are a tide gauge. The song starts dry, with one cold gleam on the last strip behind the
crowd; from then on there is a water line in the room, and it creeps over their heads toward the booth.
She is a lamp over the booth: amber, single, moving across with her melody. In drop 1 the sea is a violet
wave that stands still over the crowd, and the booth in front of it is still dry land. Then the tide goes
out and comes again, higher. While the tempo bends, the chord changes eight times, and there are eight strips: every
chord pulls the sea back by one and packs the light of the lost strip into those that are left, until all of
it is one white line at the back wall. In the last drop there is no dry land any more. We are on the
bottom and look up at the surface; and the light that comes through it, rose and then gold, is hers.

Who is who, everywhere:
    sub, bass   the body of the water: how far it reaches, how much it glows
    kick        a breaker: runs from the back over the crowd and splashes on the booth edge of the triangle
    snare       hard white: foam on the water line in the grooves, lightning in the storm, the surface torn open from below in drop 2
    voice       amber, always at the place her note has across the room; also the chopped "hey" on the snares of the drops
Rows count from the booth (0) to the back (7), beats of a drop from its first kick. SCENES below is the whole song.
"""
from __future__ import annotations

from functools import lru_cache
from math import cos, exp, floor, pi, sin

import numpy as np

from choreo.room import BOOTH, LEDS, MID, STRIPS, TRI_RING, TRI_SIDE, TRI_TIP, TRI_X, X as _X
from choreo.songs.tune import Tune

ABOUT = "The sea rises strip by strip over your heads, draws back, and comes for good; her voice is the only warm light, and in the end it is the sun."

T = Tune("rising_tides", "first")
TAU = 2 * pi

# ── colours: one sea at a time ────────────────────────────────────────────────────────────
c3 = lambda *x: np.array(x, np.float32)  # noqa: E731
AMBER, CANDLE = c3(1, .30, .03), c3(1, .58, .2)            # her light, and the heart of it
FOAM, GLARE = c3(.70, .90, 1), c3(1, .74, .42)             # what breaks: by night, and in the sun


def _ramp(*stops):
    """The colours of one sea, by height: 0 black, 1 as bright as it is colourful, 1.3 foam."""
    at = [s[0] for s in stops]
    return np.stack([np.interp(np.linspace(0, 1.3, 256), at, [s[1][i] for s in stops]) for i in range(3)], 1).astype(np.float32)


JADE = _ramp((0, (0, 0, 0)), (.2, (0, .02, .022)), (.45, (0, .14, .11)), (.75, (0, .55, .36)), (1, (.0, .95, .56)), (1.13, (.3, 1, .7)), (1.3, FOAM))
NIGHT = _ramp((0, (0, 0, 0)), (.2, (0, .003, .035)), (.45, (0, .02, .25)), (.75, (0, .08, .8)), (1, (0, .22, 1)), (1.13, (.3, .55, 1)), (1.3, FOAM))
STORM = _ramp((0, (0, 0, 0)), (.2, (.012, 0, .035)), (.45, (.07, 0, .26)), (.75, (.21, 0, .85)), (1, (.30, 0, 1)), (1.13, (.5, .3, 1)), (1.3, FOAM))
DEEP = _ramp((0, (0, 0, 0)), (.2, (0, .008, .05)), (.45, (0, .05, .28)), (.75, (0, .27, .78)), (1, (0, .54, 1)), (1.13, (.12, .78, 1)), (1.3, FOAM))
ROSE = _ramp((0, (0, 0, 0)), (.2, (.04, 0, .015)), (.45, (.28, 0, .09)), (.75, (.85, .01, .26)), (1, (1, .04, .30)), (1.13, (1, .3, .35)), (1.3, c3(1, .85, .66)))
GOLD = _ramp((0, (0, 0, 0)), (.2, (.04, .004, .002)), (.45, (.3, .045, .012)), (.75, (.9, .17, .035)), (1, (1, .30, .055)), (1.13, (1, .5, .2)), (1.3, c3(1, .85, .6)))


def dye(h, sea, other=None, u=0.0):
    """Height to light, in the colours of a sea, or part of the way from it to another."""
    if other is not None and u > 0:
        sea = sea + (other - sea) * min(u, 1.0)
    return sea[(np.clip(h, 0, 1.3) * (255 / 1.3)).astype(np.int32)]


# ── places ────────────────────────────────────────────────────────────────────────────────
ROW = np.arange(STRIPS, dtype=np.float32)[:, None]
X = _X[0].astype(np.float32)[None]                        # metres across; + is the crowd's right when they face the booth
W = X / X.max()
VEE = TRI_SIDE != 0                                        # the two sides that reach over the crowd; side 0 is the booth edge
RNG = np.random.default_rng(143)
CHANCE = RNG.random((8, 256)).astype(np.float32)
GRAIN = np.stack([np.convolve(RNG.random(LEDS + 8), np.ones(9) / 9, "valid") for _ in range(STRIPS * 2)]).astype(np.float32)
GRAIN = ((GRAIN - GRAIN.min()) / np.ptp(GRAIN)).reshape(2, STRIPS, LEDS)          # soft flecks, a hand wide
FAR_OUT = np.hypot(W * 1.05, (ROW - 3.4) / 3.9)            # from the middle of the ceiling: 1 at the walls


def ease(x, a=0.0, b=1.0):
    x = min(1.0, max(0.0, (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


def soft(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# ── her: where the lamp is and how bright ─────────────────────────────────────────────────

def _voice():
    """Her melody, 50 times a second, folded into one octave (the measurement jumps between a note and its overtones), D left, C right; and how loud she is."""
    p, mid = T.curves["pitch"] / 2.0, T.curves["mid"] / 255.0
    n = len(p)
    ok = np.flatnonzero(p > 0)
    p = np.where(p > 0, (p - 61.5) % 12, 0)[ok[np.clip(np.searchsorted(ok, np.arange(n)), 0, len(ok) - 1)]]
    p = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(p, 9, "edge"), 19), 1)
    k = np.exp(-np.linspace(-2, 2, 21) ** 2)
    smooth = lambda a: np.convolve(np.pad(a, 10, "edge"), k / k.sum(), "valid")  # noqa: E731
    return smooth((p - 5.5) / 5.5 * 1.15), smooth(np.clip((mid - 0.45) / 0.45, 0, 1))


LAMP_X, LAMP_ON = _voice()


def at50(curve, t):
    x = t * 50
    i = int(x)
    return float(curve[i] + (curve[i + 1] - curve[i]) * (x - i)) if 0 <= x < len(curve) - 1 else 0.0


def lamp(m, r, gain=1.0, size=1.0, pool=0.0, still=False):
    """Her light on the triangle, and a pool of it on the first two strips behind. still: at the tip, where the drops leave it."""
    t, on = m.pos, at50(LAMP_ON, m.pos)
    x, g = (0.0 if still else at50(LAMP_X, t)), gain * (0.3 + 0.7 * on)
    if "triangle" in r.want:
        d = np.abs(TRI_X - x)
        halo = np.where(VEE, np.exp(-d / (0.16 * size)), 0.0)
        old = np.where(VEE, np.exp(-np.abs(TRI_X - (x if still else at50(LAMP_X, t - 0.3))) / (0.2 * size)), 0.0)
        core = np.where(VEE, np.exp(-(d / (0.09 * size)) ** 2), 0.0)
        put(r.triangle, np.maximum(halo, 0.45 * old) * 0.75 * g, AMBER)
        r.triangle += (CANDLE - AMBER) * (core * g)[:, None]
    if pool and "ceiling" in r.want:
        k = np.exp(-((X - x) / (0.3 * size)) ** 2) * np.exp(-ROW / 0.9) * pool * g
        put(r.ceiling, k, AMBER)


def put(canvas, k, color):
    """Lay light over what is there instead of adding to it: amber and jade together would be mud."""
    k = np.clip(k, 0, 1)[..., None]
    canvas *= 1 - k
    canvas += k * color


def road(m, r, gain, first=0, last=7, width=0.2, late=0.09):
    """Her light on the water, a moonlit road over everybody's heads. The far end hears each note later, so the melody runs down it."""
    if "ceiling" not in r.want:
        return
    t = m.pos
    k = np.zeros((STRIPS, LEDS), np.float32)
    for i in range(first, last + 1):
        x = at50(LAMP_X, t - i * late) + 0.09 * sin(t * 1.9 + i * 2.1)
        w = width * (1 + 0.13 * i)
        k[i] = np.exp(-((X[0] - x) / w) ** 2) * (0.3 + 0.7 * at50(LAMP_ON, t - i * late))
    glint = 0.55 + 0.45 * np.sin(X * 17 + ROW * 2.4 + 0.8 * np.sin(t * 1.3 + ROW))
    put(r.ceiling, k * glint * gain, AMBER)
    r.ceiling += (CANDLE - AMBER) * (np.maximum(0, k * glint - 0.72) * 2.2 * gain)[..., None]


# ── the sea ───────────────────────────────────────────────────────────────────────────────

def depth(wet, t, rough=0.35):
    """How far each place is behind the water line, in rows, with that many rows under water. The line comes in tongues, like on a beach."""
    tongue = rough * (np.sin(W * 3.1 + t * 0.7) + 0.6 * np.sin(W * 7.3 - t * 1.1))
    return ROW - (7.5 - wet) + tongue


def body(d, near=0.85, far=0.3, reach=3.0):
    """Water by depth: bright and shallow at the line, darker further out."""
    return np.clip(d + 0.5, 0, 1) * (far + (near - far) * np.exp(-np.maximum(d, 0) / reach))


def lip(d, width=0.55):
    return np.exp(-(d / width) ** 2)


def net(t, k=1.0):
    """Sunlight on the bottom of the sea, and the surface from below: bright seams that wander."""
    a = W * 3.3 * k + 0.9 * np.sin(ROW * 0.9 + t * 0.5)
    b = ROW * 1.05 + 1.2 * np.sin(W * 2.6 * k - t * 0.4)
    return (1 - np.abs(np.sin(a + 0.7 * np.sin(b)))) ** 2 * 0.6 + (1 - np.abs(np.sin(b - 0.6 * np.sin(a * 1.3)))) ** 2 * 0.4


def ridges(shift=0.0, n=8.0):
    """The face of a tall wave: strands that run up it, from the back to the crest."""
    return 0.5 + 0.5 * np.sin(W * n + 0.5 * np.sin(W * 2.3) + shift - 0.1 * ROW * np.sign(W))


def breaker(age, run=0.26, tail=2.6, fade=0.22):
    """A wave `age` seconds after it left the back wall; it is over the booth after `run`."""
    if age < 0 or age > run + 6 * fade:
        return 0.0
    d = ROW - (7.5 - 8.5 * age / run) - 0.8 * W ** 2
    return np.where(d < 0, np.exp(-(d / 0.6) ** 2), np.exp(-np.maximum(d, 0) / tail)) * (exp(-max(0.0, age - run) / fade) * 1.3)


def splash(m, r, age, gain=1.0, color=FOAM, run=0.26):
    """... and there it hits the booth edge of the triangle and runs up its sides."""
    a = age - run
    if "triangle" in r.want and 0 <= a < 0.9:
        up = np.where(VEE, soft((0.2 + a * 3.0 - TRI_TIP) * 4) * exp(-a / 0.12) * 0.7, exp(-a / 0.2))
        put(r.triangle, up * gain, color)


@lru_cache(64)
def _bolt(n):
    """One lightning: a zigzag through all strips, with a branch. Core and glow."""
    rng = np.random.default_rng(1000 + n)
    core, glow = np.zeros((STRIPS, LEDS), np.float32), np.zeros((STRIPS, LEDS), np.float32)
    fork = 0.0
    for part, start in ((0, 0), (1, int(rng.integers(2, 5)))):
        x = rng.uniform(-0.75, 0.75) if part == 0 else fork
        for k in range(start, STRIPS):
            y = float(np.clip(x + rng.choice([-1, 1]) * rng.uniform(0.18, 0.62), -0.95, 0.95))
            if part == 0 and k == start + 2:
                fork = x
            d = np.maximum(np.maximum(min(x, y) - W[0], W[0] - max(x, y)), 0)
            core[k] = np.maximum(core[k], np.exp(-(d / 0.03) ** 2) * (1 if part == 0 else 0.6))
            glow[k] = np.maximum(glow[k], np.exp(-d / 0.16))
            x = y
    return core, glow


def bolt(m, r, n, age, gain=1.0, color=STORM):
    """Lightning strikes, and once more a moment later."""
    if "ceiling" in r.want and 0 <= age < 0.6:
        core, glow = _bolt(n % 64)
        r.ceiling *= 1 - 0.85 * exp(-(age / 0.10) ** 2)                                        # it needs a dark sky
        a = max(exp(-age / 0.07), 0.8 * exp(-(age - 0.1) / 0.13) if age > 0.1 else 0.0) * gain
        r.ceiling = np.maximum(r.ceiling, dye(glow * 1.0 * a, color))
        put(r.ceiling, core * a, FOAM)


def hey(m, r, age, gain=1.0, width=2.0):
    """The scrap of her voice that they put on the snares: the lamp flares up."""
    if "triangle" in r.want and 0 <= age < 1.0:
        k = np.where(VEE, np.exp(-((1 - TRI_TIP) / (0.35 * width)) ** 2), 0.25 * (width > 2)) * exp(-age / 0.22) * gain
        put(r.triangle, k, CANDLE)


# ── heads: the lighthouse, the moon, and spray on the walls ───────────────────────────────

def lighthouse(m, r, beats=8.0, gain=0.7, reach=64.0):
    """One white beam that goes round the walls over people's heads, always the same way: two heads take turns, and swing back in the dark."""
    h = r.heads
    turn = m.beat / beats
    for k, one in enumerate((3, 4)):
        u = (turn + k) % 2
        a = u if u < 1 else 1 - ease(u, 1.05, 1.9)
        h.az[one] = -reach + 2 * reach * a
        h.dim[one] = gain * min(1.0, 8 * u, 8 * (1 - u)) if u < 1 else 0
    h.dip[BOOTH] = 3.0


def moon(m, r, gain, y=2.62, color="orange"):
    """One warm spot on the wall behind the booth, over the triangle, that leans with her melody."""
    h = r.heads
    x = 0.35 * at50(LAMP_X, m.pos - 0.2)
    h.aim(MID, [(x + d, y, -0.3) for d in (0.9, 0.0, 0.0, -0.9)])
    h.dim[9] = gain
    h.paint(MID, color)


FAN = np.array([-66, -48, -30, -11, 11, 30, 48, 66.0])


def spray(m, r, kick, snare, colors, spread=1.0, dip=3.0, both=0.0):
    """Drops: the outer and inner halves of the fan answer kick and snare; each head keeps its colour for a phrase."""
    h = r.heads
    h.az[BOOTH], h.dip[BOOTH] = FAN * spread, dip
    h.dim[[0, 2, 5, 7]], h.dim[[1, 3, 4, 6]] = max(kick, both), max(snare, both)
    h.paint([0, 2, 5, 7], colors[0])
    h.paint([1, 3, 4, 6], colors[1])
    h.aim(MID, [(x, 2.62, -0.3) for x in (1.5, 0.55, -0.5, -1.5)])
    h.dim[[8, 11]], h.dim[[9, 10]] = max(kick, both), max(snare, both)
    h.paint([8, 11], colors[0])
    h.paint([9, 10], colors[1])


# ── the drops, note by note (beats from the first kick; read off the spectrum) ────────────
KICKS = (0, 6.5, 8, 12.5, 13, 16, 21, 24, 28.5, 29, 32, 37, 40, 44.5, 45, 48, 49.5, 52.5, 53, 56, 60.5, 61)
SNARES = (6, 7, 10, 14, 22, 26, 30, 34, 38, 42, 46, 50, 54, 58, 62)
KICKS2 = (0, 6.5, 8, 12.5, 13, 16, 19, 21, 24, 28.5, 29, 32, 37, 40, 44.5, 45, 48, 49.5, 52.5, 53, 56, 60.5, 61,
          64, 64.75, 65.5, 66, 66.75, 67.5, 68, 68.75, 69.5, 72, 76.5, 77, 80, 82, 83, 84, 88, 91.5, 92.5, 93, 96, 101, 104, 108.5, 109, 112, 113.5, 116.5, 117, 120, 124.5, 125)
SNARES2 = (6, 7, 10, 14, 18, 22, 26, 30, 34, 38, 42, 46, 50, 54, 58, 62, 70, 71, 74, 78, 86, 90, 94, 98, 102, 106, 110, 114, 118, 122, 126)
DROP1, DROP2 = 49, 107                                     # bars


def since(beat, hits):
    """(number, seconds since) of the last hit at or before this beat."""
    i = int(np.searchsorted(hits, beat + 1e-4, "right")) - 1
    return (i, (beat - hits[i]) * T.beat_s) if i >= 0 else (-1, 99.0)


def drop(m):
    """Where we are in a drop: beat, last kick, last snare."""
    second = m.bar >= DROP2 - 0.01
    b = m.beat - ((DROP2 if second else DROP1) - 1) * 4
    return b, since(b, KICKS2 if second else KICKS), since(b, SNARES2 if second else SNARES)


def white(r, age, gain=1.0, fall=0.05, color=FOAM):
    """Impact: everything at once, for a blink."""
    k = gain * exp(-age / fall)
    if k > 0.02:
        r.ceiling = r.ceiling * (1 - k) + color * k
        r.triangle = r.triangle * (1 - k) + color * k


# ══ 1. dry land ═══════════════════════════════════════════════════════════════════════════

def gleam(q, m, r):
    """0:00. Black, her lamp, and far behind the crowd one cold line, a finger wide. With each chord (every two bars) it widens and thinks about coming in."""
    t, u = m.pos, max(0.0, q.beat - 1) / 32
    if "ceiling" in r.want:
        chord = (q.beat - 0.8) % 8
        breath = ease(chord, 0, 1.5) * exp(-chord / 5)
        wide = 0.25 + 0.75 * u + 0.15 * breath
        line = np.exp(-(W / wide) ** 4) * (0.45 + 0.35 * np.sin(W * 9 + t * 0.6) * np.sin(W * 4 - t * 0.35))
        h = np.zeros((STRIPS, LEDS), np.float32)
        h[7] = line[0] * (0.5 + 0.4 * u + 0.5 * breath) * ease(t, 0.3, 2.5)
        h[6] = line[0] * 0.55 * breath * u
        r.ceiling = dye(h, JADE)
    away = 1 - 0.8 * ease(t, 13.6, 14.9)                       # the riser: she steps back for what comes
    lamp(m, r, 1.0 * ease(t, 1.45, 1.75) * away, 0.9, pool=0.8)
    moon(m, r, 0.35 * ease(t, 3, 8) * away)


def laps(q, m, r):
    """0:15. The sub enters, four notes of two bars. Each is a wave on the beach: it runs up in half a second, a strip further than the one before, and drains as the note dies."""
    i, b = int(q.beat // 8), q.beat % 8
    rest, high = (0.7, 1.3, 1.8, 2.3, 2.3)[i], (2.6, 3.4, 4.0, 4.6, 4.6)[i]
    rush = ease(b, 0, 1.3)
    if "ceiling" in r.want:
        sub = m.level("sub") / 0.75
        up = rush * ease(sub, 0.1, 1.0)
        old = (0.7, 0.7, 1.3, 1.8, 2.3)[i]
        wet = old + (rest - old) * rush + (high - rest) * up + 1.6 * ease(q.beat, 30.6, 32)      # the last note glides up
        d = depth(wet, m.pos)
        h = body(d, 0.45 + 0.42 * up, 0.16, 2.2) * (0.8 + 0.35 * net(m.pos, 0.8))
        h += lip(d - 0.2) * (0.55 * (1 - ease(b, 0.6, 3)) + 0.1) * (0.4 + 0.9 * GRAIN[0])        # foam only while it runs
        r.ceiling = dye(h, JADE)
    lamp(m, r, 0.9, 0.9, pool=0.75)
    moon(m, r, 0.4)


def mirror(q, m, r):
    """0:28. She is alone. The water stops dead, two dark strips of it, and shows her: a road of light from the booth to the back wall."""
    if "ceiling" in r.want:
        d = depth(2 + 0.5 * ease(q.beat, 24, 31), m.pos * 0.4, 0.12)
        rise = ease(m.pos, 39.4, 41.75)
        h = body(d, 0.34 + 0.3 * rise, 0.24, 3) + lip(d, 0.4) * (0.12 + 0.8 * rise ** 2) * (0.5 + 0.7 * GRAIN[1])
        r.ceiling = dye(h, JADE)
        road(m, r, 0.62 * ease(q.beat, 0, 3) * (1 - 0.7 * rise), width=0.17)
    lamp(m, r, 1.0, 1.0, pool=0.5)
    moon(m, r, 0.5)


# ══ 2. the water comes in ═════════════════════════════════════════════════════════════════

def shallows(q, m, r):
    """0:42. Jade water to the knees. The bass ripples through it from the line outward, each clap is hard foam on the line: left, right, left, right.
    With every second bar another half strip is gone."""
    b = q.beat
    wet = 3.0 + 0.55 * (b // 8) + 0.55 * ease(b % 8, 0, 1)
    if "ceiling" in r.want:
        d = depth(wet, m.pos, 0.28)
        ripple = np.array([m.level("bass", 0.055 * k) for k in range(8)], np.float32)            # by rows behind the line
        glow = np.interp(np.clip(d, 0, 7), np.arange(8), ripple)
        h = body(d, 1.05, 0.58, 3.5) * (0.42 + 0.62 * glow ** 1.5) * (0.82 + 0.4 * net(m.pos))
        side = 1 if int(b) % 2 else -1
        clap = exp(-(b % 1) * T.beat_s / 0.11)
        h += lip(d, 0.5) * (0.12 + 1.2 * clap * soft(W * side * 2.5 + 0.4) * (0.55 + 0.6 * GRAIN[int(b) % 2]))
        h += 0.8 * exp(-m.pos + 41.87) ** 3 * (m.pos > 41.8) * (d > 0) if b < 4 else 0
        r.ceiling = dye(h, JADE)
    lamp(m, r, 0.9, 0.9, pool=0.7)
    moon(m, r, 0.45)


def breakers(q, m, r):
    """0:55. A kick on every second beat: a wave leaves the back wall a whole beat earlier, passes over the heads and breaks at the booth exactly on the kick."""
    b = q.beat
    wet = 5.2 + 0.9 * q.u
    if "ceiling" in r.want:
        d = depth(wet, m.pos, 0.3)
        glow = 0.5 + 0.5 * m.level("bass")
        h = body(d, 0.92, 0.5, 4) * glow * (0.82 + 0.4 * net(m.pos))
        side = 1 if int(b) % 2 else -1
        h += lip(d, 0.5) * exp(-(b % 1) * T.beat_s / 0.1) * soft(W * side * 2.5 + 0.4) * (0.5 + 0.6 * GRAIN[int(b) % 2])
        u = (b % 2) - 1                                        # 0..1: the wave on its way to the next kick
        front = 8.0 - 8.2 * max(0.0, u) ** 1.2
        e = ROW - front - 0.7 * W ** 2
        h += (u > 0) * np.where(e < 0, np.exp(-(e / 0.5) ** 2), np.exp(-np.maximum(e, 0) / 1.1)) * 0.75
        h += exp(-(b % 2) * T.beat_s / 0.16) * np.exp(-ROW / 1.7) * 1.2                        # broken
        r.ceiling = dye(h, JADE)
    lamp(m, r, 0.9, 0.9)
    splash(m, r, (b % 2) * T.beat_s, 1.0, JADE[215], run=0.0)
    moon(m, r, 0.45)


def nothing(q, m, r):
    """1:01.6. One beat of nothing: the sea is gone, and she breathes in."""
    lamp(m, r, 1.0 * ease(m.pos, 61.70, 61.80), 1.0)


def swell(q, m, r):
    """1:02. A kick on every beat, and every kick pumps the water up: six strips, seven, the last one. It turns from jade to violet: weather is coming."""
    b, u = q.beat, q.u
    kick, dark = exp(-(b % 1) * T.beat_s / 0.15), ease(u, 0.35, 1)
    if "ceiling" in r.want:
        wet = 6.0 + 1.9 * u + 0.35 * kick
        d = depth(wet, m.pos * 1.4, 0.3)
        h = body(d, 0.95, 0.52 + 0.2 * u, 4) * (0.85 + 0.35 * net(m.pos * 1.5))
        p = 7.5 - 8 * ((b / 1) % 1)                              # one crest a beat, twice from bar 39 on
        for k in (0, 1) if b >= 8 else (0,):
            h += 0.42 * np.exp(-((((ROW - p + 4 * k) + 4) % 8 - 4) / 0.8) ** 2)
        h *= 0.5 + 0.12 * u + 0.3 * kick
        h += lip(d, 0.5) * kick * (0.6 + 0.6 * GRAIN[int(b) % 2])
        r.ceiling = dye(h, JADE, NIGHT, dark * 2) if dark < 0.5 else dye(h, NIGHT, STORM, dark * 2 - 1)      # by way of blue: green and violet make grey
    lamp(m, r, 0.9, 0.9 + 0.5 * u)
    splash(m, r, (b % 1) * T.beat_s, 0.45 + 0.4 * u, JADE[190] * (1 - dark) + STORM[190] * dark, run=0.0)
    moon(m, r, 0.45)


def soar(q, m, r):
    """1:08.7. The bass leaves and she goes up. The sea is still there, all eight strips of it, but black: only she is on it, wall to wall, at her widest so far."""
    b = q.beat
    if "ceiling" in r.want:
        far = exp(-b / 6)
        beat = 0.5 * exp(-(b % 2 if b < 6 else (b - 1) % 2) * T.beat_s / 0.25) * far            # the kicks, already under water
        h = (0.2 + 0.4 * far * m.level("sub") + beat) * (0.5 + 0.7 * net(m.pos * 0.5)) + 0.05
        r.ceiling = dye(h, STORM)
        road(m, r, 0.95 * ease(b, 0, 5), width=0.17 + 0.17 * ease(b, 0, 14), late=0.11)
    lamp(m, r, 1.0, 1.4)
    moon(m, r, 0.6)


def gather(q, m, r):
    """1:15.4. The wave gathers. Rolls in eighths, then sixteenths: a crest jumps one strip nearer with each note, never on the same place twice. Far out there is lightning without thunder.
    The last bar is the trough before it: the dark spreads from the booth to the back, and everything that shines is behind them."""
    b = q.beat
    if "ceiling" in r.want:
        fast = b >= 8
        n = floor((b - 8) * 4 if fast else b * 2)
        f = ((b * 4) if fast else b * 2) % 1
        h = 0.2 + 0.18 * q.u + 0.16 * net(m.pos * 2)
        for k in range(2):
            e = (ROW - 7 + n + 4 * k + ease(f, 0.55, 1)) % 8
            e = np.where(e > 4, e - 8, e)
            h = h + (0.6 + 0.35 * q.u) * np.where(e < 0, np.exp(-(e / 0.5) ** 2), np.exp(-e / 0.9))
        trough = ease(b, 11.8, 15.2)
        dry = soft((7.6 - 8.2 * (1 - trough) - ROW) * 1.2 + 0.5) if trough > 0 else 0.0
        h = h * (1 - dry) * (0.75 + 0.25 * ease(b, 0, 8))
        h = h + (ROW == 7) * trough * (0.6 + 0.65 * trough) * (0.75 + 0.35 * GRAIN[0])
        r.ceiling = dye(h, STORM)
        for k, w in enumerate((3.0, 6.5, 9.0, 10.5)):                 # silent and far away: the back half only
            if 0 <= b - w < 1:
                core, glow = _bolt(40 + k)
                r.ceiling = np.maximum(r.ceiling, dye(glow * (ROW > 3.5) * 1.1 * exp(-(b - w) * T.beat_s / 0.12), STORM))
    if b > 15.7:
        r.ceiling *= 0
    lamp(m, r, 1 - 0.55 * ease(b, 8, 15.5), 1.4 - 0.8 * ease(b, 4, 15))
    moon(m, r, 0.5 * (1 - ease(b, 10, 14)))


# ══ 3. drop 1: the storm ══════════════════════════════════════════════════════════════════

def standing(m, crest, sea=STORM, comb=0.0, glow=1.0):
    """A wave that stands still over the crowd: strands up its face, hard foam along the crest, fingers of it hanging over the dry strips in front."""
    d = ROW - crest
    h = np.clip(d + 0.5, 0, 1) * (0.98 - 0.05 * np.maximum(d, 0) - 0.30 * ridges(comb + 0.25 * m.pos)) * glow
    h = np.maximum(h, lip(d, 0.6) * (1.12 + 0.2 * GRAIN[0]))
    h = np.maximum(h, lip(d + 1, 0.4) * soft((np.sin(W * 13 + 1) + np.sin(W * 21)) * 0.8 - 0.3) * 1.05)
    return dye(h, sea)


def rim(r, gain, sea=STORM):
    if "triangle" in r.want:
        r.triangle += sea[190] * gain


def wall(q, m, r):
    """1:22.15. One held wall. The wave stands still over their heads for two and a half seconds and does not fall. The booth is still dry, her lamp is still lit.
    The snare is the first crack in it; then black; and on the next kick (scene `falls`) it comes down."""
    b, (_, kick), (n, crack) = drop(m)
    if b < 6.0:
        if "ceiling" in r.want:
            r.ceiling = standing(m, 2.0)
        rim(r, 0.55)
        lamp(m, r, 1.0, 0.7, still=True)
        white(r, kick, 1.0, 0.06)
    elif b < 6.22:
        bolt(m, r, 3, crack, 1.2)
        hey(m, r, crack)
    r.strobe = b < 0.3 or b > 5.9
    spray(m, r, 0.8 if b < 6 else 0, 0, ("magenta", "white"))


def falls(q, m, r):
    """1:24.9. It falls. Kicks are breakers from the back wall, snares lightning, and between them the wave stands again, each time a strip nearer to the booth. The chopped chord
    shifts its strands from side to side, so it stutters without going dark. No bass, no water: then only the crest is left."""
    b, (k, kick), (n, crack) = drop(m)
    crest = 2.0 if b < 16 else 1.0 if b < 24 else 0.0
    sub, chop = m.level("sub"), floor(b * 2 + 0.05)
    void = m.level("mid") < 0.12 and sub < 0.3 and crack > 0.12
    if "ceiling" in r.want:
        if not void:
            glow = 0.52 + 0.48 * min(1.0, sub * 1.3)
            c = standing(m, crest, comb=pi * (chop % 2) + chop * 0.4, glow=glow)
            c *= 1 - 0.75 * exp(-max(0.0, kick - 0.03) / 0.1) * (b > 6.4)                         # the wave needs dark in front of it
            r.ceiling = np.maximum(c, dye(breaker(kick), STORM))
        bolt(m, r, n, crack, 1.1)
    if not void:
        rim(r, 0.3 + 0.3 * sub)
        lamp(m, r, 0.6, 0.6, still=True)
    splash(m, r, kick)
    hey(m, r, crack)
    white(r, kick, 0.75 if b in (6.5, 16, 24) or KICKS[k] in (6.5, 16, 24) else 0.4, 0.04)
    if 22.95 < b < 24:                                            # a tom, and one high siren: a line that comes at them
        r.ceiling *= 0.15
        siren(m, r, (b - 23) / 1.0, STORM)
    r.strobe = kick < 0.1 or crack < 0.14
    spray(m, r, exp(-kick / 0.2), exp(-crack / 0.16), ("magenta", "white"))


def siren(m, r, u, sea):
    """A high note alone: one white line from the booth to the back, the way nothing else goes."""
    if "ceiling" in r.want and 0 <= u <= 1:
        d = ROW - (-0.5 + 8 * u)
        r.ceiling = np.maximum(r.ceiling, dye(np.exp(-(d / 0.55) ** 2) * 1.3 + 0 * W, sea))


def thunder(q, m, r):
    """1:35.6. The bottom drops out: the room is black, and each sound is one thing in it. A boom rolls slowly in from the sea; stabs tear single strips; the snare is a lightning that stutters."""
    b, (k, kick), (n, crack) = drop(m)
    b -= 32
    r.strobe = kick < 0.1 or 2 <= b < 3 or b >= 6
    if "ceiling" in r.want:
        h = 0 * ROW * W + breaker(kick, run=0.75, tail=1.6, fade=0.2) * 0.9
        for at, rows in ((1, (1, 2)), (3, (5, 6)), (4, (0, 3))):                               # the stabs
            a = (b - at) * T.beat_s
            if 0 <= a < 0.4 - 0.15 * (at == 3):
                h = np.maximum(h, np.isin(ROW, rows) * (0.75 + 0.55 * exp(-a / 0.05)) * soft((1.1 - np.abs(W)) * 4))
        r.ceiling = dye(h, STORM)
        if 2 <= b < 3:                                                                       # stuttered, and dying
            n16 = floor((b - 2) * 4)
            bolt(m, r, 20 + n16, ((b - 2) % 0.25) * T.beat_s, 1.25 - 0.28 * n16)
        elif b >= 6:
            bolt(m, r, n, crack, 1.2)
        for at, row in ((6.5, 4), (7.25, 1)):                                                 # two toms, down the stairs
            a = (b - at) * T.beat_s
            if 0 <= a < 0.2:
                r.ceiling = np.maximum(r.ceiling, dye(np.isin(ROW, (row, row + 1)) * 1.3 * exp(-a / 0.09) + 0 * W, STORM))
    splash(m, r, kick, 0.8, STORM[200], run=0.7)
    hey(m, r, crack)
    white(r, kick, 0.8, 0.05)
    spray(m, r, exp(-kick / 0.25), exp(-crack / 0.2), ("magenta", "white"))


def rolling(q, m, r):
    """1:39. The room is a ship. The sea leans over to one wall and slams against it on the kick, over to the other for the snare: heavy, two beats a side.
    In its third bar the bass trembles in eighths, and the slope breaks into steps."""
    b, (k, kick), (n, crack) = drop(m)
    lean = cos(TAU * (b % 4) / 4)
    lean = np.sign(lean) * abs(lean) ** 0.6
    sub = m.level("sub")
    if "ceiling" in r.want:
        slope = W * (1.35 * lean) + 0.28 * lean * (ROW - 3.5) / 3.5
        if 48 <= b < 54:
            slope = slope + 0.3 * np.where((ROW + floor(b * 2)) % 2 > 0.5, 1, -1)
        d = (slope + 0.12) * 3
        full = np.clip(d + 0.5, 0, 1)
        h = full * (0.5 + 0.45 * sub - 0.12 * ridges(0.8 * m.pos, 5)) * (1 if sub > 0.25 else 0.7)
        h = np.maximum(h, lip(d, 0.42) * (0.95 + 0.35 * GRAIN[1]))                                 # the edge of it, white
        h = np.maximum(h, breaker(kick) * (0.55 if b > 41 else 0.95))
        r.ceiling = dye(h, STORM)
        if m.level("mid") < 0.33 and crack > 0.1 and kick > 0.1 and b < 46:                     # holes in the chord: only the edge
            r.ceiling *= 0.25 + 0.75 * lip(d, 0.42)[..., None]
        bolt(m, r, n + 7, crack, 1.1)
    rim(r, 0.1 + 0.3 * sub)
    lamp(m, r, 0.75, 0.7, still=True)
    splash(m, r, kick)
    hey(m, r, crack, 1.0, 2.6)
    white(r, kick, 0.7 if KICKS[k] in (40, 48) else 0.35, 0.04)
    if 55 <= b < 56:
        r.ceiling *= 0.12
        siren(m, r, b - 55, STORM)
    r.strobe = kick < 0.1 or crack < 0.14
    spray(m, r, exp(-kick / 0.2), exp(-crack / 0.16), ("magenta", "white"))


def brink(q, m, r):
    """1:45.6. A kick, and the bottom is cut away while the chord opens like an eye; the bass is back on beat four. Then the sub climbs, and the water with it, over the booth, up the triangle ..."""
    b, (k, kick), (n, crack) = drop(m)
    sub = m.level("sub")
    rise = ease(b, 62.2, 64)
    if "ceiling" in r.want:
        if b < 59:
            wide = 0.12 + 0.95 * ease(b, 56.3, 58.9)
            h = soft((wide - np.abs(W)) * 5 + 0.5) * (0.62 + 0.3 * ridges(m.pos * 2, 14)) + np.exp(-((np.abs(W) - wide) / 0.06) ** 2) * 0.6
        else:
            chop = floor(b * 2)
            h = (0.98 - 0.3 * ridges(pi * (chop % 2) + 0.4 * chop)) * (0.45 + 0.55 * sub) * (1 - 0.3 * rise)
            p = 7.8 - 9 * ((b - 62.2) / 1.8) if rise else 9
            h = h * (1 - 0.6 * rise) + 1.1 * np.exp(-np.maximum(ROW - p, 0) / 1.5) * (ROW > p) * (rise > 0)
        h = np.maximum(h, breaker(kick))
        r.ceiling = dye(h, STORM)
        bolt(m, r, n + 9, crack, 1.1)
    rim(r, 0.1 + 0.4 * sub)
    if "triangle" in r.want and rise:
        put(r.triangle, soft((rise * 1.3 - TRI_TIP) * 5) * 0.8, STORM[205])
    lamp(m, r, 0.75, 0.7, still=True)
    splash(m, r, kick)
    hey(m, r, crack, 1.0, 2.6)
    white(r, kick, 0.5, 0.04)
    r.strobe = kick < 0.1 or crack < 0.14
    spray(m, r, exp(-kick / 0.2), exp(-crack / 0.16), ("magenta", "white"))


# ══ 4. low water ══════════════════════════════════════════════════════════════════════════

def tide_out(m, r, u, sea):
    """The falling sub: the sea runs off the way it came, booth first, and the last foam stays on the sand for a moment."""
    if "ceiling" in r.want:
        wet = 8.3 - 8.0 * u
        d = depth(wet, m.pos, 0.45)
        sand = (d < 0) * np.exp(np.minimum(d, 0) / 1.3) * np.maximum(0, GRAIN[1] - 0.45) * 0.9          # just uncovered: glints
        h = body(d, 0.85, 0.5, 4) * (0.75 + 0.4 * net(m.pos)) * (1 - 0.35 * u) + lip(d, 0.5) * 0.35 * GRAIN[0] + sand
        r.ceiling = np.maximum(r.ceiling, dye(h, sea))


def puddles(m, r, gain=1.0, live=1.5, rows=(5, 2, 6, 3, 1, 4, 7, 0)):
    """The sea left pools on the sand, and in each of them stands her light: every chopped note one pool, never where the last one was."""
    if "ceiling" not in r.want:
        return
    n, ago, v = m.recent("lead", live)
    k = np.zeros((STRIPS, LEDS), np.float32)
    for i, a, s in zip(n, ago, v):
        row, x = rows[int(i) % 8], (CHANCE[0, int(i) % 256] - 0.5) * 2.3
        w = 0.16 + 0.22 * ease(a, 0, 0.6)
        k[row] = np.maximum(k[row], np.exp(-((X[0] - x) / w) ** 4) * (0.45 + 0.55 * s) * min(1.0, a / 0.03) * (1 - a / live) ** 1.5)
    put(r.ceiling, k * gain * 0.95, AMBER)


def ebb(q, m, r):
    """1:49. The tide goes out with the falling sub. What stays is a wet black floor, her voice in pieces, and her light in every pool. Far out the first kicks of the next tide."""
    b = q.beat
    tide_out(m, r, ease(m.pos, 109.1, 113.2) ** 0.8, STORM)
    puddles(m, r, 0.9 * ease(b, 1, 6))
    if "ceiling" in r.want and b > 16:
        far = 0.0
        for at in (22.5, 24, 26.5, 28, 30.5):                                            # filtered kicks: something moves out there
            a = (b - at) * T.beat_s
            if 0 <= a < 1:
                far = max(far, exp(-a / 0.3) * (0.3 + 0.7 * ease(at, 20, 31)))
        r.ceiling = np.maximum(r.ceiling, dye(np.exp((ROW - 7) / 1.0) * far * 0.85 + 0 * W, NIGHT))
    lamp(m, r, 0.9, 1.0)
    moon(m, r, 0.55 * ease(b, 3, 8))


VERSE_KICKS = tuple(8 * n + k for n in range(4) for k in (0, 2.5, 4, 6.5))


def tidewater(q, m, r):
    """2:02. The same shore, at night and with a big slow beat. The water is deep blue now. Kicks are breakers that stop at the line and push it on, claps are foam, and a lighthouse
    goes round: someone out there is looking for us. From bar 81 the sea is over the booth strips and the road of her light lies on it."""
    b = m.beat - 72 * 4                                     # both halves count on
    fuller = b >= 32
    k, kick = since(b % 32, VERSE_KICKS)
    clap = exp(-((b - 1) % 2) * T.beat_s / 0.13)
    sub = m.level("sub")
    if "ceiling" in r.want:
        wet = 3.0 + 4.6 * ease(b / 64, 0, 0.92) + 0.45 * exp(-kick / 0.3)
        d = depth(wet, m.pos, 0.3)
        h = body(d, 0.9, 0.42, 3.5) * (0.52 + 0.55 * sub) * (0.8 + 0.45 * net(m.pos))
        h = np.maximum(h, breaker(kick, run=0.42, tail=1.6, fade=0.18) * soft(d + 0.8) * (0.85 if fuller else 0.75))
        side = 1 if int((b + 1) // 2) % 2 else -1
        h += lip(d, 0.55) * clap * 1.15 * soft(W * side * 1.6 + 0.65) * (0.5 + 0.7 * GRAIN[int(b) % 2])
        r.ceiling = dye(h, NIGHT)
        if fuller:
            road(m, r, 0.75, width=0.15)
    lamp(m, r, 0.95, 1.1, pool=0.0 if fuller else 0.8)
    splash(m, r, kick, 0.5 + 0.4 * fuller, NIGHT[200], run=0.36)
    lighthouse(m, r, 8, 0.7)
    moon(m, r, 0.0)


# ══ 5. the sea draws back ═════════════════════════════════════════════════════════════════

def drawback(q, m, r):
    """2:29. The tempo itself bends, 143 down to 133, up to 160, and the sea does what it does before the worst wave. Eight chords, eight strips: each chord takes one strip away from the booth side,
    and its light goes into the ones that are left, so the edge gets brighter, whiter and further away. Dead weed is dragged after it once a beat, sand runs in sixteenths, and the beam goes round with
    the bar: all of it hangs on the bent grid, so the room itself slows down and then can't stop. On the naked ground: her."""
    b = q.beat
    i, c = min(7, int(b // 8)), b % 8
    pack = (i + ease(c, 0, 1.2)) / 8                          # 0..1: how much is gone
    speed = ease(m.bpm, 134, 158)
    if "ceiling" in r.want:
        front = i - 1.5 + ease(c, 0, 1.6) + 0.5
        d = ROW - front + 0.18 * np.sin(W * 5 + m.pos)
        full = np.clip(d + 0.5, 0, 1)
        pull = exp(-(b % 1) / 0.45)
        tick = np.sin(W * 26 + (pi / 2) * floor(b * 4) * np.where(ROW % 2 > 0, 1, -1))
        h = full * (0.42 + 0.62 * pack ** 1.2 + 0.20 * pull + (0.05 + 0.09 * speed) * tick) * (0.7 + 0.4 * m.level("sub") * (i < 7) + (0.4 + 0.35 * ease(c, 0, 8)) * (i == 7))
        h = h * (0.75 + 0.35 * net(m.pos * 0.7)) if i < 4 else h
        h += lip(d, 0.4) * full * 0.35 * exp(-c / 1.5)
        n = int(b)                                              # what the undertow drags along, once a beat
        e = ROW - (-1.5 + 10 * (b % 1) ** 0.8)
        weed = np.where(e > 0, np.exp(-(e / 0.5) ** 2), np.exp(e / 1.3)) * (np.roll(GRAIN[n % 2], 37 * n, 1) > 0.52)
        h = np.maximum(h, weed * (0.5 + 0.25 * speed) * (1 - full))
        r.ceiling = dye(h, NIGHT, STORM, ease(pack, 0.3, 0.75))
        road(m, r, 0.35 + 0.5 * ease(b, 8, 40), 0, max(0, i - 1), width=0.2 + 0.12 * pack) if i else None
    lamp(m, r, 0.8 + 0.2 * pack, 1.0 + 0.8 * ease(b, 24, 56))
    lighthouse(m, r, 8 if b < 32 else 4, 0.6 + 0.4 * speed)
    if b > 60:                                                # the last bar: the beam is gone too
        r.heads.dim[:] = 0
    moon(m, r, 0.0)


def silence(q, m, r):
    """2:56. The boom: the line at the back wall bursts, takes her with it, and dies away with the sound to nothing. Half a second of real black."""
    a, left = m.pos - 175.962, m.level("mid")
    if "ceiling" in r.want:
        h = (np.exp((ROW - 7) / (0.7 + 3 * exp(-a / 0.35))) * (1.25 * exp(-a / 0.5) + 0.65 * left)) * (0.6 + 0.6 * net(m.pos)) * min(1.0, left * 3)
        r.ceiling = dye(h, STORM)
    if "triangle" in r.want:
        r.triangle += STORM[170] * (left * exp(-a / 0.6))
    white(r, a, 0.9, 0.07)
    if m.pos > 178.45:
        r.ceiling, r.triangle = r.ceiling * 0, r.triangle * 0
    spray(m, r, 0, 0, ("cyan", "white"))


def comes(q, m, r):
    """2:58.95. It comes: one white line from the back wall over all of them, faster and faster, and behind it there is only water."""
    u = min(1.0, max(0.0, (m.pos - 178.94) / 0.375))
    if "ceiling" in r.want:
        front = 7.6 - 8.6 * u ** 1.5
        d = ROW - front - 0.5 * W ** 2 * (1 - u)
        r.ceiling = dye(np.where(d < 0, np.exp(-(d / 0.5) ** 2), 0.35 + 0.95 * np.exp(-np.maximum(d, 0) / 1.2)) * (u > 0), DEEP)
    spray(m, r, 0, 0, ("cyan", "white"))


# ══ 6. drop 2: under water ════════════════════════════════════════════════════════════════

def surface(m, sea, open_=0.0, glow=1.0, comb=0.0, ring=9.0, floor_=0.72):
    """The surface from below: every strip is full, seams of light wander over it, and in the middle is the round window through which one sees the sky.
    open_ how wide it is, ring: how far the last blow has run outward from it."""
    h = floor_ + 0.36 * net(m.pos * 0.8 + comb) - 0.10 * FAR_OUT
    h = h + 0.2 * soft((open_ - FAR_OUT) * 4 + 0.5) * (open_ > 0)
    if ring < 2:
        h = h + 0.55 * np.exp(-((FAR_OUT - ring) / 0.16) ** 2) - 0.45 * soft((ring - FAR_OUT) * 3) * exp(-ring)
    return h * glow


def drown(r, m, sea, gain):
    """The triangle has gone under as well."""
    if "triangle" in r.want:
        r.triangle += sea[(np.clip((0.75 + 0.35 * np.sin(TRI_RING * TAU * 6 + 1.5 * np.sin(TRI_RING * TAU * 2 - m.pos)) * np.sin(m.pos * 0.9 + TRI_RING * 20)) * gain, 0, 1.3) * 196).astype(int)]


def sun(m, r, age, size, gain=1.0):
    """The torn "hey" on the snares, seen from below: her light through the window. It is wider every time the song comes back to it."""
    if "ceiling" in r.want and 0 <= age < 0.37:
        k = soft((size * 1.2 * (1 - ease(age, 0.12, 0.36)) - FAR_OUT) * 6 + 0.3)                # it closes, it doesn't fade: half amber on blue is mud
        r.ceiling *= 1 - 0.92 * gain * (1 - ease(age, 0.15, 0.36))
        put(r.ceiling, k, AMBER * gain)
        r.ceiling += ((CANDLE - AMBER) * exp(-age / 0.1)) * k[..., None]
    hey(m, r, age, gain, 3.0)


def under(q, m, r):
    """2:59.32. No dry land left: all eight strips, the triangle, the walls. Again one held wall, but this time we are inside it: everything is light, and nothing moves.
    Then the kicks are blows on the surface, rings that run out from the window to the walls, and on the snares she shines through."""
    b, (k, kick), (n, crack) = drop(m)
    sub, mid, chop = m.level("sub"), m.level("mid"), floor(b * 2 + 0.05)
    held = b < 6
    void = mid < 0.12 and sub < 0.3 and crack > 0.12 and kick > 0.1
    if "ceiling" in r.want and not void:
        ring = 9 if held else kick / 0.24
        glow = 1.0 if held else 0.62 + 0.38 * min(1.0, sub * 1.25)
        h = surface(m, DEEP, 0.35 if held else 0.25, glow, 0 if held else chop * 1.7, ring, 0.90 + 0.14 * ease(b, 0, 6) if held else 0.72)       # it presses down
        if 14 <= b < 16 or 22.2 <= b < 23 or 30.2 <= b < 32:                                  # sixteenths: bubbles, two strips at a time
            j = int(floor(b * 4))
            h = h * 0.25 + 1.2 * np.isin(ROW, (j * 5 % 8, (j * 5 + 1) % 8)) * soft((GRAIN[j % 2] - 0.25) * 4)
        elif 16.3 <= b < 18:                                                                # the chord alone, muffled: we sink
            h = h * 0.0 + (0.35 + 0.5 * net(m.pos * 2)) * soft((1.15 - FAR_OUT) * 2) + (0.3 * GRAIN[1] * (floor(b * 2) % 2))
        elif 27.1 <= b < 28:                                                                # a rising note: the window opens
            h = 0.25 + 0.95 * soft((ease(b, 27, 28) * 1.3 - FAR_OUT) * 4)
        r.ceiling = dye(h, DEEP)
    if not void:
        drown(r, m, DEEP, 1.12 + 0.12 * ease(b, 0, 6) if held else 0.35 + 0.5 * sub)
        lamp(m, r, 0.6, 0.8, still=True) if held else None
    if 22.95 < b < 24:
        r.ceiling *= 0.2
        siren(m, r, b - 23, DEEP)
    splash(m, r, kick, 1.0, run=0.1)
    sun(m, r, crack, 0.42)
    white(r, kick, 1.0 if k in (0, 2, 8) else 0.55, 0.065 if k == 0 else 0.05)
    r.strobe = kick < 0.1 or crack < 0.14 or 14 <= b < 16 or 30.2 <= b < 32
    spray(m, r, exp(-kick / 0.22), exp(-crack / 0.18), ("cyan", "white"))
    if held:
        r.heads.dim[[0, 2, 5, 7, 8, 11]] = 1


def pressure(q, m, r):
    """3:12.7. The stutters again, at the bottom of the sea. A boom closes the ring instead of opening it: from the walls to the middle, until it is a point. Her torn voice is a sun that flickers and goes out."""
    b, (k, kick), (n, crack) = drop(m)
    b -= 32
    r.strobe = kick < 0.1 or 2 <= b < 3 or b >= 6
    if "ceiling" in r.want:
        close = 1.35 - 1.25 * ease(kick, 0, 0.62)
        h = np.exp(-((FAR_OUT - close) / 0.2) ** 2) * 1.2 * exp(-max(0.0, kick - 0.5) / 0.12) + 0.45 * soft((close - FAR_OUT) * 3) * exp(-kick / 0.3)
        for at, x in ((1, -0.6), (3, 0.6), (4, 0.0)):
            a = (b - at) * T.beat_s
            if 0 <= a < 0.42:
                h = np.maximum(h, soft((0.38 - np.abs(W - x)) * 7) * (0.8 + 0.5 * exp(-a / 0.06)))             # columns of light, wall to wall
        if b >= 6.25:                                                                       # bubbles in sixteenths
            j = int(floor(b * 4))
            h = np.maximum(h, 1.15 * np.isin(ROW, (j * 3 % 8, (j * 3 + 4) % 8)) * soft((np.roll(GRAIN[j % 2], 31 * j, 1) - 0.3) * 4))
        r.ceiling = dye(h, DEEP)
    if 2 <= b < 3:
        n16 = floor((b - 2) * 4)
        sun(m, r, ((b - 2) % 0.25) * T.beat_s, 0.75 - 0.17 * n16, 1.0 - 0.2 * n16)
    elif b >= 6:
        sun(m, r, crack, 0.6)
    white(r, kick, 0.8, 0.06)
    spray(m, r, exp(-kick / 0.25), exp(-crack / 0.2), ("cyan", "white"))


def undertow(q, m, r):
    """3:16. The current takes hold: arrows of jade and turquoise as wide as the room stream from the back wall to the booth, a strip on every eighth. The chord has holes in it; there the arrows stand alone in the black."""
    b, (k, kick), (n, crack) = drop(m)
    sub = m.level("sub")
    if "ceiling" in r.want:
        go = b * 2 if b >= 48 else b + 0.35 * sin(TAU * b)
        e = (ROW + go - 3.0 * np.abs(W)) % 4
        arrow = np.where(e < 1.7, 1.0, 0.0) * (1.0 - 0.12 * e) + np.exp(-(np.minimum(e, 4 - e) / 0.3) ** 2) * 0.12
        base = 0.62 * (0.5 + 0.5 * sub)
        if 57 <= b < 59:                                         # the filter opens: they come out of the depth, one strip more each time
            arrow = arrow * soft((ROW - 7 + 8 * ease(b, 56.8, 59)) + 0.5)
            base = 0.1
        hole = m.level("mid") < 0.34 and kick > 0.1 and crack > 0.1 and b < 46
        h = np.maximum(base * (0 if hole else 1), arrow * (0.74 + 0.24 * sub))
        if kick < 0.6:
            f = kick / 0.24
            h = h + 0.5 * np.exp(-((FAR_OUT - f) / 0.18) ** 2)
        r.ceiling = dye(h, JADE)
    drown(r, m, JADE, 0.3 + 0.5 * sub)
    if 55 <= b < 56:
        r.ceiling *= 0.12
        siren(m, r, b - 55, JADE)
    splash(m, r, kick, 1.0, run=0.1)
    sun(m, r, crack, 0.6)
    white(r, kick, 0.8 if k in (13, 16) else 0.45, 0.05)
    r.strobe = kick < 0.1 or crack < 0.14
    spray(m, r, exp(-kick / 0.22), exp(-crack / 0.18), ("cyan", "white"))


def nine(q, m, r):
    """3:26.2. The whole song in three seconds. Nine kicks, three, three, two: the first eight are the eight strips, one after the other from the back to the booth, and they stay; the ninth is the triangle.
    Then her voice, twice, through all of it."""
    b, (k, kick), (n, crack) = drop(m)
    b -= 64
    done = k - KICKS2.index(64) + 1
    r.strobe = kick < 0.1 or crack < 0.14
    if "ceiling" in r.want:
        full = ROW > 7.5 - min(done, 8)
        fresh = (ROW == 8 - done) * exp(-kick / 0.12)
        h = full * (0.86 + 0.2 * net(m.pos)) + 0.5 * fresh + full * 0.25 * exp(-kick / 0.08)
        if b > 6:
            h = h * (0.55 - 0.35 * ease(b, 7, 8))                  # and it all sinks away before the next wall
        r.ceiling = dye(h, DEEP, ROSE, ease(b, 6, 7.2))
    if done >= 9:
        drown(r, m, DEEP, 1.1 * (b < 6))
        splash(m, r, kick, 1.0, run=0.0)
    if b >= 6:
        sun(m, r, crack, 0.8)
    spray(m, r, 0, exp(-crack / 0.2), ("cyan", "white"))
    h = r.heads
    h.dim[BOOTH] = np.maximum(h.dim[BOOTH], (np.arange(8) == (done - 1) % 8) * exp(-kick / 0.2) * (b < 6))


def daybreak(q, m, r):
    """3:29.5. The second held wall, and the water has changed: there is a day up there. Rose, all of it. The window stands open and wider with every blow, and the lightning of drop 1 has become its cracks."""
    b, (k, kick), (n, crack) = drop(m)
    b -= 72
    sub, chop = m.level("sub"), floor(b * 2 + 0.05)
    held = b < 4.2
    void = m.level("mid") < 0.1 and sub < 0.3 and crack > 0.1 and kick > 0.1
    wide = 0.3 + 0.35 * min(1.0, b / 22)
    if "ceiling" in r.want and not void:
        glow = 1.05 if held else 0.62 + 0.42 * min(1.0, sub * 1.25)
        h = surface(m, ROSE, wide, glow, 0 if held else chop * 1.7, 9 if held else kick / 0.24)
        if 22.3 <= b < 24:                                                                # the lead alone
            h = 0.2 + 0.95 * np.exp(-((FAR_OUT - 1.3 * ((b - 22.3) % 0.5) * 2) / 0.2) ** 2) + 0.1 * net(m.pos)
        r.ceiling = dye(h, ROSE)
    if not void:
        drown(r, m, ROSE, 1.0 if held else 0.35 + 0.5 * sub)
    splash(m, r, kick, 1.0, ROSE[250], run=0.1)
    sun(m, r, crack, wide + 0.2)
    white(r, kick, 1.0 if b < 1 else 0.5, 0.08 if b < 1 else 0.05, GLARE)
    r.strobe = kick < 0.1 or crack < 0.14
    spray(m, r, exp(-kick / 0.22), exp(-crack / 0.18), ("magenta", "white"))
    if held:
        r.heads.dim[[0, 2, 5, 7, 8, 11]] = 1


def breath(q, m, r):
    """3:39.6. The last stutters. A boom, and in the hole after it she sings a line alone: one amber window in a black sea. Then the siren falls down the whole room."""
    b, (k, kick), (n, crack) = drop(m)
    b -= 96
    r.strobe = kick < 0.1 or crack < 0.14
    if "ceiling" in r.want:
        close = 1.35 - 1.25 * ease(kick, 0, 0.62)
        h = np.exp(-((FAR_OUT - close) / 0.22) ** 2) * 1.2 * exp(-max(0.0, kick - 0.5) / 0.1) + 0.5 * soft((close - FAR_OUT) * 3) * exp(-kick / 0.25)
        if 3 <= b < 5:
            h = np.maximum(h, soft((0.2 + 1.2 * ease(b, 3, 5) - np.abs(W)) * 4) * (0.45 + 0.5 * net(m.pos * 2)) * (0.4 + 0.6 * ease(b, 3, 5)))
        if b >= 6.3:                                                                      # sixteen steps down, from the booth over their heads to the back
            p = floor((b - 6.3) / 1.7 * 16) / 2
            h = np.maximum(h, np.exp(-((ROW - p) / 0.8) ** 2) * 1.2)
        r.ceiling = dye(h, ROSE, GOLD, ease(b, 4, 7))
    if 1 <= b < 2:
        road(m, r, 0.9 * ease(b, 1, 1.3), 1, 6, width=0.35)
        lamp(m, r, 1.0, 1.6)
    sun(m, r, crack, 0.7)
    white(r, kick, 0.8, 0.06, GLARE)
    spray(m, r, exp(-kick / 0.25), exp(-crack / 0.2), ("magenta", "white"))


def sunrise(q, m, r):
    """3:43. The last push, and it is all hers: the sea is gold from wall to wall. Now the light comes the other way, from the booth over the crowd to the back, in broad beams through the water;
    every kick throws them, every snare opens the sky."""
    b, (k, kick), (n, crack) = drop(m)
    b -= 104
    sub = m.level("sub")
    if "ceiling" in r.want:
        step = b if b < 8 else b * 2
        beams = 0.5 + 0.5 * np.sin(np.arctan2(W, (ROW + 2.2) / 5.5) * 11 + 0.9 * np.sin(step * pi / 2) + 0.3 * m.pos)       # from a sun behind the booth
        glow = 0.84 + 0.18 * sub
        h = (0.58 + 0.42 * beams + 0.10 * net(m.pos)) * glow
        if kick < 0.8:
            d = ROW - (-0.8 + 9 * kick / 0.3)
            h = h * (1 - 0.35 * exp(-kick / 0.2)) + 0.7 * np.exp(-(d / 0.9) ** 2)
        if 14.2 <= b < 16:
            h = h * 0.3
        elif 16.3 <= b < 18:                                      # no bottom: only the beams, and they open
            h = beams * soft((ROW + 1.0) - 8 * (1 - ease(b, 16, 18)) + 1) * 1.05
        rise = ease(b, 22.2, 24)
        h = h + 0.2 * rise
        r.ceiling = dye(h, GOLD)
    if 15 <= b < 16:
        siren(m, r, b - 15, GOLD)
    drown(r, m, GOLD, 0.6 + 0.5 * sub)
    lamp(m, r, 1.0, 1.5)
    splash(m, r, kick, 1.0, GOLD[250], run=0.0)
    sun(m, r, crack, 1.0)
    white(r, kick, 1.0 if b < 1 else 0.5, 0.08 if b < 1 else 0.05, GLARE)
    r.strobe = kick < 0.1 or crack < 0.14
    spray(m, r, exp(-kick / 0.22), exp(-crack / 0.18), ("orange", "white"))
    r.heads.dim[[0, 2, 5, 7]] = np.maximum(r.heads.dim[[0, 2, 5, 7]], 0.6)


# ══ 7. her ════════════════════════════════════════════════════════════════════════════════

def last_ebb(q, m, r):
    """3:53. The same falling sub as after the storm, and the same tide going out; but the water is gold, and nobody is afraid of it."""
    b = q.beat
    tide_out(m, r, ease(m.pos, 233.1, 237.6) ** 0.8, GOLD)
    puddles(m, r, 0.85 * ease(b, 4, 9), 1.8)
    drown(r, m, GOLD, 0.8 * (1 - ease(b, 0, 6)))
    lamp(m, r, 1.0, 1.3)
    moon(m, r, 0.6 * ease(b, 2, 8))


def pools(q, m, r):
    """4:00. Wet sand in the first light. Her notes stand in pools, and slowly the pools become the road again, wall to wall as in the middle of the song, only now there is no black sea
    around it. Around bar 147 one more swell lifts the back strips, rose, and lets them down."""
    if "ceiling" in r.want:
        air = ease(m.pos, 243.5, 248) * (1 - ease(m.pos, 249.5, 252))
        h = np.exp((ROW - 7) / (0.6 + 2.2 * air)) * (0.32 + 0.5 * air) * (0.55 + 0.7 * net(m.pos * 0.5))
        r.ceiling = dye(h, ROSE, GOLD, 0.35)
        puddles(m, r, 1.0, 2.4)
        road(m, r, 0.35 + 0.6 * ease(m.pos, 240, 248), width=0.18 + 0.14 * ease(m.pos, 243, 249), late=0.11)
    lamp(m, r, 1.0, 1.4)
    moon(m, r, 0.6)


def alone(q, m, r):
    """4:13. As it began: a line on the last strip, and her. But the line is warm. It goes first; then the light over the booth closes to a point, and with her last note that is gone too."""
    t = m.pos
    if "ceiling" in r.want:
        going = 1 - ease(t, 253.5, 257.2)
        h = np.zeros((STRIPS, LEDS), np.float32)
        h[7] = np.exp(-(W[0] / (0.25 + 0.8 * going)) ** 4) * (0.5 + 0.3 * np.sin(W[0] * 9 + t * 0.6)) * going * 1.1
        r.ceiling = dye(h, GOLD)
        road(m, r, 0.95 * (1 - ease(t, 251.5, 255.5)), 0, 6, width=0.3, late=0.11)
    end = ease(t, 255.5, 258.7)
    lamp(m, r, (1 - end ** 2) * (t < 258.7), 1.1 - 0.75 * end, pool=0.6 * (1 - ease(t, 254, 257.5)))
    moon(m, r, 0.6 * (1 - ease(t, 252.5, 256)))


# ── the whole song ────────────────────────────────────────────────────────────────────────
SCENES = [
    (0, gleam),              # 0:00     her voice; one cold line on the last strip
    (9, laps),               # 0:15     sub: four waves on a beach, each a strip further
    (17, mirror),            # 0:28     her alone, and her light on still water
    (25, shallows),          # 0:42     claps are foam, the bass ripples; three strips, four ...
    (33, breakers),          # 0:55     waves that break at the booth on the kick
    (36.75, nothing),        # 1:01.6   a beat of nothing
    (37, swell),             # 1:02     every kick lifts the water; jade turns violet
    (41, soar),              # 1:08.7   the bass leaves: a road of light on a black sea
    (45, gather),            # 1:15.4   rolls: crests strip by strip, far lightning, the trough
    (49, wall),              # 1:22.15  DROP 1: the wave stands still
    (50.625, falls),         # 1:24.9   and falls
    (57, thunder),           # 1:35.6   black, with one thing at a time in it
    (59, rolling),           # 1:39     the room is a ship
    (63, brink),             # 1:45.6   the chord opens, the sub climbs
    (65, ebb),               # 1:49     the tide goes out; her voice in pools
    (73, tidewater),         # 2:02     night, deep blue, lighthouse; the water climbs again
    (89, drawback),          # 2:29     eight chords take eight strips; the tempo bends
    (105, silence),          # 2:56     boom, and nothing
    (106.77, comes),         # 2:58.95  it comes
    (107, under),            # 2:59.3   DROP 2: we are under water
    (115, pressure),         # 3:12.7   stutters at the bottom
    (117, undertow),         # 3:16     arrows of current
    (123, nine),             # 3:26.2   nine kicks: eight strips and the triangle
    (125, daybreak),         # 3:29.5   rose
    (131, breath),           # 3:39.6   she sings in the hole
    (133, sunrise),          # 3:43     gold
    (139, last_ebb),         # 3:53     the tide goes out again
    (143, pools),            # 4:00     her light on wet sand
    (151, alone),            # 4:13     the line, and her
]
