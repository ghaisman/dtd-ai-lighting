"""INZO, "Angst", on the LED screen: the thin thing between inside and outside.

The room is a body, so the screen is its skin. It is seen three ways, and every scene is one of them:

    from the front     cold glass he breathes on. Ice narrows it, drops run down it, the last breath fades on it by itself
    from the side      a membrane: a flat line that can't rise; at the drops it is a chest, and a horizon
    from the inside    closed eyelids with a lamp behind them: red, veins, light through flesh. Nobody has seen that before
                       the last drop, and only there, at the very top of the song, the lids open

Alan Watts is never seen and never written: one warm glow goes by behind it, a step for each syllable. Each of his eight last
sentences but the last sets one drop running down the wet glass, and where it ran one sees the warm light behind, as his ribs stay warm. The
lines go out with the ribs. Same clock and same functions as the show in angst.py, and black in every hole of the record.
"""
import math
from functools import lru_cache

import numpy as np

from .. import screen as S
from .angst import (BLUE, BRUISE, COAL, DEEP, FLARE, GLOW, GOLD, GONE, ICE, LAMP, LAST, SENTENCES, SNOW, STANDS, T, TAU, VIOLET, WORDS,
                    beats, calm, caught, crest, ease, fade, mix, opening, pair, swell, voice)

W, H, X, Y = S.W, S.H, S.X, S.Y
XX = X[0]                                            # the columns, -256 at the crowd's left .. 256
SIDE = XX / 256                                      # -1 .. 1 as U on the ceiling: the end of a rib is the end of the screen
SPINE = np.abs(SIDE)
SOFT_SPINE = np.sqrt(SIDE ** 2 + 0.012) - 0.02          # the same without a kink in the middle
METRES = np.abs(XX) * 0.005                          # from the middle


def one_of(m):
    """Seconds since the one of this bar."""
    return (m.beat % 3) * T.beat_s


def bell(x, at=0.0, wide=1.0):
    return np.exp(-((x - at) / wide) ** 2)


# ── from the front: glass, breath, ice, drops ─────────────────────────────────────────────

@lru_cache(maxsize=1)
def pane():
    """What makes breath look like breath: (soft patches, round beads of water), about -0.5..0.5 and always in the same places."""
    soft = (S.clouds(X / 60, Y / 30, 0.0, 3, 2) - 0.5) * 1.5
    r = S.dice(9, 4, 1500)
    beads = np.minimum(1, S.dots((r[0] - 0.5) * 520, (r[1] - 0.5) * 70, 0.5 + 0.5 * r[2], 1.0 + 1.9 * r[3] ** 2))
    beads = S.blur(beads, 1)
    return soft.astype(np.float32), ((beads - beads.mean()) * 1.1).astype(np.float32)


def breath(x, rx, ry, y=0.0, wet=0.17):
    """Breath on cold glass, 0..1: dense in the middle, thin toward its edge, and there it falls apart into beads. It grows and dries with rx, ry."""
    if rx < 3:
        return S.field()
    soft, beads = pane()
    v = 1 - np.sqrt(((X - x) / rx) ** 2 + ((Y - y) / ry) ** 2) + 0.30 * soft
    thin = 1 - ease(v, 0.1, 0.55)
    return ease(v + wet * beads * thin, -0.02, 0.85) * (1 + 0.30 * beads * (0.35 + 0.65 * thin))


def _grown(roots, seed, wander, turn, every, longest, slower, thin):
    """Something that grows into free space, ice or vessels: every tip goes on until it meets another one. roots: (x, y, direction, radius).
    Returns points (x, y, radius, how long the way was to here)."""
    rng = np.random.default_rng(seed)
    taken = np.full((H + 60, W + 60), -1, np.int32)
    tips = [dict(x=x, y=y, a=a, r=r, s=0.0, own=0.0, deep=0, id=k, of=-1, next=rng.uniform(*every[0]), curl=rng.normal(0, wander[1]), way=a) for k, (x, y, a, r) in enumerate(roots)]
    out, count = [], len(tips)
    while tips:
        alive = []
        for t in tips:
            t["a"] += rng.normal(0, wander[0]) + t["curl"] - 0.03 * math.remainder(t["a"] - t["way"], TAU) - (0.0022 * t["y"] * math.cos(t["a"]) if wander[0] else 0)
            c, z = math.cos(t["a"]), math.sin(t["a"])
            t["x"], t["y"], t["s"], t["own"] = t["x"] + 1.4 * c, t["y"] + 1.4 * z, t["s"] + 1.4 * slower[t["deep"]], t["own"] + 1.4
            t["r"] *= thin[t["deep"]]
            i, j, gap = int(t["x"] + 286), int(t["y"] + 62), t["r"] + 2.6
            if not (3 < i < W + 56 and 3 < j < H + 56) or t["own"] > longest[t["deep"]] or t["r"] < 0.75:
                continue
            ahead = taken[int(min(H + 59, max(0, t["y"] + gap * z + 62))), int(min(W + 59, max(0, t["x"] + gap * c + 286)))]
            if ahead >= 0 and ahead != t["id"] and t["own"] > 9 and not (ahead == t["of"] and t["own"] < 14) and not (t["deep"] == 0 and ahead < len(roots) and t["own"] < 40):
                continue
            taken[j - 1:j + 2, i - 1:i + 2] = t["id"]
            out.append((t["x"], t["y"], t["r"], t["s"]))
            alive.append(t)
            if t["own"] > t["next"] and t["deep"] + 1 < len(longest):
                t["next"] = t["own"] + rng.uniform(*every[t["deep"]])
                for side in ((-1, 1) if wander[0] < 0.01 else (rng.choice((-1, 1)),)):
                    way = t["a"] + side * rng.uniform(*turn)
                    alive.append(dict(x=t["x"], y=t["y"], a=way, r=t["r"] * rng.uniform(0.62, 0.8), s=t["s"], own=0.0, deep=t["deep"] + 1, id=count, of=t["id"],
                                      next=rng.uniform(*every[min(len(every) - 1, t["deep"] + 1)]), curl=0.0 if wander[0] < 0.01 else rng.normal(0, wander[1]), way=(way + t["way"]) / 2 if wander[0] > 0.01 else way))
                    count += 1
        tips = alive
    return out


def _stamp(points, reach, start=1e3):
    """Points (x, y, radius, path) as fields: (distance from their edge, the path of the nearest)."""
    d, p = np.full((H, W), start, np.float32), np.full((H, W), 1e4, np.float32)
    for x, y, r, s in points:
        i0, i1 = int(max(0, x + 256 - r - reach)), int(min(W, x + 257 + r + reach))
        j0, j1 = int(max(0, 32 - y - r - reach)), int(min(H, 33 - y + r + reach))
        if i0 >= i1 or j0 >= j1:
            continue
        e = np.hypot(X[:, i0:i1] - x, Y[j0:j1] - y) - r
        near = e < d[j0:j1, i0:i1]
        d[j0:j1, i0:i1] = np.where(near, e, d[j0:j1, i0:i1])
        p[j0:j1, i0:i1] = np.where(near, s, p[j0:j1, i0:i1])
    return d, p


@lru_cache(maxsize=2)
def ice(right):
    """Ice as it grows on a window, feathers with branches at 60 degrees, from one end of the screen: (how lit, how far the way was to here)."""
    roots = [(-262.0, y, a, 2.3) for y, a in (((-25, 0.10), (3, -0.03), (24, -0.16)) if right else ((-14, -0.08), (13, 0.05), (30, -0.2)))]
    d, p = _stamp(_grown(roots, 41 + right, (0.0, 0.0012), (1.02, 1.08), ((11, 19), (9, 15)), (330, 52, 13), (1.0, 1.5, 1.8), (0.9975, 0.985, 0.97)), 6)
    lit = S.fill(d, 1.3) + 0.16 * np.exp(-np.maximum(d, 0) / 3.5) * (d < 6)
    if right:
        lit, p = lit[:, ::-1], p[:, ::-1]
    return np.ascontiguousarray(np.minimum(lit, 1)), np.ascontiguousarray(p)


CLAPS = T.lanes["snare"][0][(T.lanes["snare"][0] > 60) & (T.lanes["snare"][0] < T.time(64, 3.9))]
ICE_AT = 208 * (np.arange(1, len(CLAPS) + 1) / len(CLAPS)) ** 0.62        # how far it has come after each of them, in pixels


def frost(m, light=1.0, more=0.0):
    """The claps of the build are the cold: with each one the ice on the glass jumps nearer from one side, then from the other."""
    age = m.pos - CLAPS
    k = np.arange(len(CLAPS))
    step = np.diff(ICE_AT, prepend=0.0) * 1.0
    v = S.field()
    for side in (0, 1):
        mine = k % 2 == side
        come = float((np.where(mine, 2 * step, 0) * (1 - np.exp(-np.maximum(age, 0) / 0.05)) * (age >= 0)).sum()) + more
        last = float(np.max(np.where(mine & (age >= 0), np.exp(-np.maximum(age, 0) / 0.11), 0), initial=0))
        if come < 2:
            continue
        lit, far = ice(side)
        there = ease((come - far) / 10)
        young = np.exp(-np.maximum(come - far, 0) / 60)
        v = np.maximum(v, lit * there * (0.10 + 0.13 * young + last * (0.22 + 0.7 * young)))
    return v * light


def cold(v):
    """Breath and ice in the light of the night."""
    return S.look_up(v, COLD)


COLD = S.ramp(S.full(X / W + 0.5), (0, (0, 0, 0)), (0.3, DEEP * 0.32), (0.6, mix(DEEP, BLUE, 0.7) * 0.75), (0.75, mix(BLUE, ICE, 0.18) * 0.9), (0.9, mix(BLUE, ICE, 0.6)), (1, SNOW))[0]


# ── from the side: the membrane ───────────────────────────────────────────────────────────

def dome(low, high, wide=0.62):
    """A chest: from `low` at the ends to `high` in the middle, pixels."""
    return low + (high - low) * bell(SIDE, 0, wide)


CHEST, BELLY_TO_HIP, SHOULDER = bell(SIDE, -0.09, 0.36), bell(SIDE, 0.63, 0.24), bell(SIDE, -0.60, 0.13)


def lying(low, high, wide=1.0):
    """The horizon is somebody who lies on their back: the chest in the middle is what rises, shoulder and hip stay where they are."""
    up = min(1.0, max(0.0, (high - low) / 26))
    return low + (high - low) * bell(SIDE, -0.07, 0.40 * wide) + up * (15 * BELLY_TO_HIP + 7 * SHOULDER)


def tremble(m, much):
    """The membrane shivers. Two slow strings, not a graph: it has no peaks."""
    t = m.pos
    return much * (np.sin(XX / 11 + 23 * t) * np.sin(XX / 47 - 5.1 * t) + 0.6 * np.sin(XX / 19 - 31 * t))


def twice(at, wide):
    """One bump on each side of the middle; where they meet they are one."""
    return 1 - (1 - bell(SIDE, at, wide)) * (1 - bell(SIDE, -at, wide))


def bumps(ago, v, height, speed=5.5, wide=0.13, tau=0.55, inward=False):
    """What a heartbeat sends along the membrane, at the speed at which the ceiling pumps it to the back."""
    out = np.zeros(W, np.float32)
    for a, s in zip(ago, v):
        at = (a * speed + 0.05) / 1.5
        out += height * s * math.exp(-a / tau) * twice(1 - at if inward else at, wide)
    return out


def edge(h):
    """How far every pixel is above the membrane, measured across it."""
    return (Y - h) / np.sqrt(1 + np.gradient(h) ** 2)


def horizon(h, rim, air, rim_color, air_color, wide=3.2, high=15.0):
    """A body in front of a light: the edge is bright, the more light the thicker, the air above it glows, the body itself is black.
    rim and air: for each column."""
    d = edge(np.asarray(h, np.float32)).astype(np.float32)
    half = (0.55 + 0.45 * np.minimum(1, rim)) * wide / 2
    out = S.tint((np.clip(0.5 + half - np.abs(d), 0, 1) + 0.30 * np.exp(-np.maximum(d, 0) / 3.5) * (d > 0)) * rim, rim_color)
    if np.max(air) > 0.003:
        out += S.tint(np.exp(-np.maximum(d, 0) / high) * np.clip(d + 0.5, 0, 1) * np.clip((3.0 * high - d) / (1.5 * high), 0, 1) * air, air_color)
    return out


def body(h):
    """The mask of what lies under the membrane."""
    return np.clip(0.5 - edge(np.asarray(h, np.float32)), 0, 1).astype(np.float32)


def reach(w, soft=0.10):
    """Lit from the middle out to w, as a rib is."""
    return ease((w - SPINE) / soft + 0.5) * (w > 0.005)


def bass_out(m, seconds=2.2):
    """The notes of the bass as they run from the spine to the ends of the ribs (notes_out in the show), here along the membrane."""
    out = np.zeros(W, np.float32)
    for a, v in zip(*m.recent("wub", seconds)[1:]):
        out = np.maximum(out, (0.45 + 0.55 * v) * math.exp(-a / 0.8) * crest(a * 0.95 * 1.4 - SOFT_SPINE, 0.16, 0.45))
    return out


# ── from the inside: veins, and light through closed lids ─────────────────────────────────

@lru_cache(maxsize=2)
def veins(lids_=False):
    """Vessels: (distance from the edge of the nearest one, its way to the heart in pixels). Under the skin they come from the middle, in
    the eyelids from the corners of the eye."""
    if lids_:
        roots = [(-262, 9, -0.12, 3.0), (-262, -17, 0.2, 2.6), (262, 14, math.pi + 0.15, 3.0), (262, -10, math.pi - 0.05, 2.6), (-118, 37, -1.0, 2.2), (139, 37, -2.2, 2.3), (62, -36, 2.0, 1.8), (-60, -36, 1.2, 1.7)]
        out = _grown(roots, 103, (0.075, 0.004), (0.5, 0.95), ((20, 42), (16, 34), (14, 30)), (270, 120, 60, 30), (1, 1, 1, 1), (0.9965, 0.99, 0.985, 0.98))
    else:
        roots = [(-6, 3, 0.30, 4.4), (6, 3, math.pi - 0.30, 4.4), (-3, -2, -0.42, 3.4), (3, -2, math.pi + 0.42, 3.4)]
        out = _grown(roots, 100, (0.07, 0.003), (0.65, 1.15), ((18, 34), (15, 30), (12, 24)), (320, 150, 70, 34), (1, 1, 1, 1), (0.998, 0.992, 0.988, 0.98))
    d, p = _stamp(out, 12)
    return d, np.minimum(p, 900)


FLESH = S.ramp(S.full(X / W + 0.5), (0, (0, 0, 0)), (0.16, (0.13, 0.004, 0.0)), (0.4, (0.62, 0.035, 0.0)), (0.62, (1.0, 0.15, 0.008)), (0.82, (1.0, 0.36, 0.05)),
                (1, (1.0, 0.62, 0.25)))[0]


def flesh(m, light, blood=0.0):
    """Light that comes through skin. light: how much falls on it from behind, a field; the vessels stay dark, and swell with blood."""
    d, _ = veins(True)
    t = m.pos
    skin = 0.80 + 0.55 * (S.clouds(X / 60 + 0.05 * t, Y / 30, 0.12 * t, 21, 2) - 0.5)
    vein = np.clip((1.6 + 1.4 * blood - d) / 3.6, 0, 1)
    return S.look_up(light * skin * (1 - 0.62 * vein), FLESH)


def round_light(x, y=0.0, r=40.0, flat=1.5):
    """A lamp behind something: no edge, no flame."""
    out = 0.0
    for much, wide in ((0.6, 1.16 * r), (0.4, 1.79 * r)):
        out = out + much * np.exp(-((X - x) / (flat * wide)) ** 2) * np.exp(-((Y - y) / wide) ** 2)
    return out


# ── the voice ─────────────────────────────────────────────────────────────────────────────

SAID = T.lanes["vocal"][0]
WALK = [(-150, -20), (150, 24), (-52, 0), (96, 10), (-60, 0)]          # the first five times, from where to where
DROP_X = np.array([214.0, -218.0, 146.0, -150.0, 82.0, -86.0, 38.0, 0.0])           # the eight sentences: from both ends to the breastbone, as on the ribs
WALK += [(x + (70 if k % 2 else -70) * (k < 7), x) for k, x in enumerate(DROP_X)]


def walking(m):
    """(how lit, the syllable, x, y): someone goes by behind it with a lamp. A step for each syllable, and between them he hardly moves."""
    on, say = voice(m)
    if on < 0.004:
        return 0.0, 0.0, 0.0, 0.0
    i = max(k for k, (a, b) in enumerate(T.phrases) if m.pos > a - 0.5 or k == 0)
    a, b = T.phrases[i]
    mine = SAID[(SAID > a - 0.1) & (SAID < b + 0.15)]
    if len(mine) < 2:
        mine = np.array([a, (a + b) / 2])
    gone = float(np.mean(ease(m.pos - mine, -0.16, 0.24)))
    gone = 0.72 * gone + 0.28 * min(1.0, max(0.0, (m.pos - a) / (b - a)))
    x0, x1 = WALK[i]
    return on, say, x0 + (x1 - x0) * gone, 2.6 * math.sin(math.pi * gone * len(mine))


WARM = S.ramp(S.full(X / W + 0.5), (0, (0, 0, 0)), (0.12, COAL * 0.10), (0.42, mix(COAL, GLOW, 0.6) * 0.5), (0.75, GLOW), (1, LAMP))[0]


def lamplight(m, much=1.0, glass=0.35, r=19.0):
    """His lamp behind the glass, a mask for WARM: a glow the size of a head and shoulders that opens with every syllable."""
    on, say, x, y = walking(m)
    if on < 0.004:
        return S.field()
    soft, beads = pane()
    v = round_light(x, y, r + 12 * say, 1.7) * (0.30 + 0.62 * say)
    return v * on * much * (1 + glass * (0.9 * beads + 0.8 * soft))


def warm(v):
    return S.look_up(v, WARM)


# ══ I. A chest that can't ═════════════════════════════════════════════════════════════════

def nothing(q, m, r):
    pass


def first_breath(q, m, r):
    """The first thing one sees is a breath on cold glass, no bigger than a hand: three small sips, then it dries. The second gets further."""
    late = m.bar >= 6
    air = float(caught(m.beat - 3 - 0.36, 12))
    much = min(1.0, q.bar / 1.2)
    r.screen = cold(breath(-6, (6 + 60 * air) * (1.5 if late else 0.85), (5 + 34 * air) * (1.15 if late else 0.85)) * much * (0.12 + (0.54 if late else 0.46) * air))


def far_heart(q, m, r):
    """The same breath, wider. Behind it, far away, a heart: with each pair of notes the fog is lit from behind, da-dum, in violet."""
    k = 0 if m.bar < 14 else 1
    air = float(caught(m.beat - 27 - 0.36, 12))
    fog = breath(-6, 30 + (110 + 50 * k) * air, 18 + 30 * air)
    r.screen = cold(fog * (0.14 + 0.46 * air))
    beat = pair(m, 0.3) * (0.45 + 0.4 * q.u)
    r.screen += S.tint(fog * round_light(-6, 0, 22, 2.0) * beat * (0.15 + 0.85 * air), VIOLET * 0.9)


def membrane(m, w, high, much, rim_color, air_color, shake=0.5, low=-13.0, high_air=11.0, air=0.35):
    """The builds: the skin from the side, as wide as the ribs are open. It is fixed at both ends and somebody tries to lift it."""
    h = dome(low, low + high, 0.30 + 0.35 * min(1.0, w)) + tremble(m, shake) * reach(w, 0.5)
    lit = reach(w, 0.22) * much
    return horizon(h, lit, reach(w * 0.72, 0.55) * much * air, rim_color, air_color, 3.6, high_air)


def shallow(q, m, r):
    """The bass comes in and we see the skin from the side: a line that wants to rise. Three small lifts, then it falls back. It never gets
    higher than half of what it could be."""
    slow = q.bar < 4
    air = float(caught(q.beat - 0.2, 12 if slow else 6))
    land = float(fade(q.bar, 0.35))
    w = 0.16 + (0.36 if slow else 0.42) * air
    r.screen = membrane(m, w, 21 * air, 0.22 + 0.6 * air + 0.5 * land, mix(BLUE, ICE, 0.25 + 0.6 * land), VIOLET, 0.5 + 0.5 * pair(m))


def in_front_of_you(q, m, r):
    """He speaks for the first time. The line holds still and almost goes out; behind it somebody walks by with a lamp, and where he
    is, the edge of the skin is warm."""
    on, say, x, y = walking(m)
    air = max(0.5 * on, float(caught(q.beat, 3)))
    h = dome(-15, -15 + 16 * air, 0.5) + tremble(m, 0.7 * (1 - on))
    lit = reach(0.16 + 0.4 * air, 0.22) * (0.2 + 0.55 * air) * (1 - 0.88 * on)
    r.screen = horizon(h, lit, lit * 0.35, mix(BLUE, ICE, 0.25), VIOLET, 3.4, 11)
    behind(m, r, h)


def behind(m, r, h):
    """The lamp behind a body: only what is above the membrane is seen, and the edge catches it."""
    on, say, x, y = walking(m)
    if on > 0.004:
        near = bell(XX, x, 46 + 26 * say) * on * (0.30 + 0.7 * say)
        r.screen += warm(lamplight(m, 1.0, 0.2) * (1 - body(h))) + horizon(h, near * 0.75, near * 0.0, GLOW, GLOW, 3.4)


def too_fast(q, m, r):
    """A gasp in every bar, then two, and it bruises. The skin shakes more than it rises."""
    air = float(caught(m.beat - 0.1, 3 if m.bar < 30 else 1.5))
    r.screen = membrane(m, 0.15 + 0.42 * air, 15 * air, 0.28 + 0.6 * air, mix(BLUE, BRUISE, 0.45 + 0.55 * q.u), mix(VIOLET, BRUISE, q.u), 1.3 + 0.8 * q.u)


def inside_your_head(q, m, r):
    """"... inside your head": the lamp comes back from the other side."""
    on = voice(m)[0]
    h = dome(-15, -9, 0.5) + tremble(m, 1.6 * (1 - 0.8 * on))
    lit = reach(0.42, 0.22) * 0.35 * (1 - 0.85 * on)
    r.screen = horizon(h, lit, lit * 0.3, BRUISE, VIOLET, 3.4, 11)
    behind(m, r, h)


def squeezed(q, m, r):
    """The riser takes the rest: the line shrinks to a hand's breadth and gets whiter and whiter."""
    x = float(ease(q.u))
    r.screen = membrane(m, 0.42 * (1 - x) + 0.055, 6 * (1 - x), 0.4 + 0.5 * x, mix(BRUISE, SNOW, x), BRUISE, 1.6 * (1 - x) + 0.3, -14 + 4 * x)


# ══ II. The first drop is a breath ════════════════════════════════════════════════════════

def sky(m, h, rim, air, shine=0.0, bass=0.0, rim_color=ICE, high=17.0):
    """The horizon of the first drop: violet over the middle, blue toward the ends."""
    rim = np.asarray(rim, np.float32) * np.ones(W, np.float32)
    r = horizon(h, rim, 0.0, mix(mix(BLUE, VIOLET, 0.25), rim_color, 0.25 + 0.9 * rim), BLUE, 4.0)
    d = np.maximum(Y - h, 0)
    up = np.exp(-d / high) * (Y > h) * np.clip((62 - d) / 24, 0, 1)
    return r + mix(VIOLET, BLUE, SPINE * 1.1)[None] * (up * air)[..., None]


def air(q, m, r):
    """The bass swells up for two thirds of a second, and exactly that long the line needs to open to both ends and to rise."""
    x = float(ease(q.u)) ** 1.3
    h = lying(-10 - 18 * x, -10 + 24 * x, 0.6 + 0.4 * x)
    lit = reach(0.055 + 1.1 * x, 0.15)
    r.screen = sky(m, h, lit * (0.9 - 0.1 * x), reach(1.35 * x - 0.1, 0.5) * x * 0.65)


def first_air(q, m, r):
    """The membrane is a horizon. It takes four bars to rise and to sink, there is light behind it, and every note of the bass runs along
    its edge from the middle to both ends, where the ribs go on with it."""
    top = float(fade(q.bar, 0.9))
    lung = float(calm((q.bar + 0.05) / 4 + 0.42))
    run = bass_out(m)
    h = lying(-28, -4 + 19 * lung) + 4.5 * run * (1 - 0.5 * SPINE)
    r.screen = sky(m, h, 0.28 + 0.75 * run + 0.4 * top, (0.16 + 0.26 * lung + 0.35 * top) + 0.55 * run)


def waltz(q, m, r):
    """The bass found its rhythm and the horizon sways with it like a boat, left for one bar, right for the next."""
    lean = math.sin(TAU * q.bar / 2) * float(ease(q.bar, 0, 1.5))
    ago, v = m.recent("wub", 1.8)[1:]
    out = 1 - float(ease(q.bar, 7.5, 8))
    wave = bumps(ago, 0.4 + 0.6 * v, 9, 4.6, 0.16, 0.8)
    glow = np.minimum(1, bumps(ago, 0.4 + 0.6 * v, 1.0, 4.6, 0.2, 0.7))
    side = np.exp(-((SIDE - 0.45 * lean) / 0.75) ** 2)
    h = lying(-25, 5) + 13 * lean * SIDE + wave
    r.screen = sky(m, h, (0.30 + 0.7 * glow) * (0.4 + 0.6 * side) * out, (0.34 + 0.5 * glow) * side * out, rim_color=mix(ICE, BRUISE, 0.35 * np.minimum(1, glow))[:, None][:, 0])


# ══ III. And it goes again ════════════════════════════════════════════════════════════════

def hollow(q, m, r):
    """The bass is gone, and with it the light behind the horizon: only its two ends are left. Then it is glass again, and at the first
    claps ice shoots in from the sides."""
    close = float(ease(q.bar, 0.3, 2.4))
    out = 1 - float(ease(q.bar, 1.2, 2.6))
    h = lying(-25 - 3 * close, 5 - 30 * close)
    lit = ease(SPINE, 0.55 + 0.1 * close, 0.95) * out
    r.screen = horizon(h, lit * 0.6, lit * 0.10, BLUE, DEEP, 3.4) + cold(frost(m))


def freezing(m, rx, ry, light, color=None):
    """Breath between two fields of ice. What is frozen can't be breathed on: the ice cuts into it."""
    v = np.maximum(breath(0, rx, ry) * light, frost(m))
    return cold(v)


def shivers(q, m, r):
    """The glass freezes over: every clap throws the ice further in, left and right in turn. In the middle he breathes against it."""
    air = float(caught(q.beat - 0.2, 6))
    r.screen = freezing(m, 30 + 120 * air, 14 + 26 * air, 0.16 + 0.42 * air)


def tighter(q, m, r):
    """A gasp a bar and every bar less glass. The breath goes from blue to bruised."""
    fill = m.hit("wub", 0.12) if q.bar < 1.05 else 0.0
    air = float(caught(q.beat - 0.1, 3))
    fog = breath(0, 26 + (96 - 34 * q.u) * air + 20 * fill, 14 + 24 * air)
    r.screen = cold(frost(m)) + S.tint(fog * (0.10 + 0.42 * air + 0.3 * fill), mix(BLUE, BRUISE, 0.25 + 0.75 * q.u))


def panting(q, m, r):
    """Two gasps a bar, no bigger than a face. Then the ice closes over it and everything trembles."""
    hold = float(ease(q.bar, 1.75, 2.9))
    air = float(caught(q.beat, 1.5)) * (1 - hold)
    fog = breath(0, (30 + 50 * air) * (1 - 0.55 * hold), (20 + 24 * air) * (1 - 0.4 * hold))
    shake = 1.6 * hold * math.sin(m.pos * 71)
    r.screen = cold(frost(m, 1 + 1.5 * hold, 46 * hold)) + S.tint(fog * (0.2 + 0.5 * air + 0.7 * hold), mix(BRUISE, SNOW, 0.7 * hold))
    if hold > 0.05:
        r.screen = S.slide(r.screen, 0, shake)


def held(q, m, r):
    """One clap: all the ice is lit once, and it is dark. Nothing until the drop, not even a spark: the heart above has that."""
    shut = float(fade(m.pos - T.time(65), 0.07))
    if shut > 0.02:
        r.screen = cold(frost(m, 1, 46) * 3.5 * shut)


# ══ IV. "DUM" ═════════════════════════════════════════════════════════════════════════════

def release(q, m, r):
    """The drop. The ice is blown off the glass to both sides, and behind it is the horizon, thrown up to the top edge on every one and
    sinking until the next. Every heartbeat, da and DUM, runs along it to the ends."""
    one, t = one_of(m), q.bar * T.bar_s
    kick = float(fade(one, 0.42))
    w = opening(one, 0.0 if q.bar < 1 else 0.40)
    ago, v = beats(m, 1.2)
    run = bumps(ago, v, 1.0)
    h = lying(-30, -29 + 51 * w) + 8 * run * (1 - bell(SIDE, 0, 0.3))
    lit = reach(0.1 + 1.2 * float(ease(t, -0.03, 0.2)), 0.12)
    r.screen = sky(m, h, lit * (0.35 + 0.65 * np.maximum(kick, run)), lit * (0.16 + 0.62 * kick + 0.25 * run), rim_color=mix(ICE, SNOW, kick))
    r.screen += S.tint(np.exp(-np.maximum(Y - h, 0) / 30) * (Y > h) * lit * 0.75 * float(fade(t, 0.16)), SNOW)
    if t < 0.26:
        blown = S.zoom(np.maximum(ice(0)[0], ice(1)[0]), 1 + 14 * t, 0, 0, 1 + 5 * t)
        r.screen += S.tint(blown * (1 - t / 0.26) ** 1.5 * 0.9, ICE)


SHEETS = 5


def sheets(m, heights, lights, colors):
    """Membranes one behind the other, the first in front and the thickest: each body hides what is behind it."""
    out = S.dark()
    for k, (h, much, color) in reversed(list(enumerate(zip(heights, lights, colors)))):
        d = edge(h).astype(np.float32)
        half = (4.6 - 0.55 * k) / 2
        out *= np.clip(d - half + 0.5, 0, 1)[..., None]
        out += S.tint((np.clip(0.5 + half - np.abs(d), 0, 1) + 0.38 * np.exp(-np.maximum(d, 0) / 4.5) * (d > 0)) * much, color)
    return out


def rib_by_rib(q, m, r):
    """The same breath, and now one sees how deep the body is: rib behind rib behind rib, lifted one after the other from the front to the
    back. The bass answers in magenta from the last one forward."""
    ago, v = m.recent("wub", 1.2)[1:]
    hs, ls, cs = [], [], []
    for k in range(SHEETS):
        one = one_of(m) - k * 0.088                               # two of the eight ribs for each but the last
        kick = float(fade(one, 0.36)) if one >= 0 else 0.0
        w = 0.35 + 0.68 * float(ease(one, -0.02, 0.2)) ** 0.7 - 0.45 * float(ease(one, 0.4, 1.0)) if one >= 0 else 0.35
        back = float(max((s * crest(a * 5.0 - (SHEETS - 1 - k) * 0.65, 0.14, 0.45) * math.exp(-a / 0.75) for a, s in zip(ago, v)), default=0.0))
        hs.append(dome(-40 + 13.5 * k - 0.8 * k * k, -30 + 11.5 * k - 0.9 * k * k + (23 - 2.5 * k) * w, 0.50 + 0.07 * k))
        ls.append((0.07 + 0.93 * max(kick, 0.8 * back)) * (1 - 0.09 * k))
        cs.append(mix(mix(BLUE, ICE, 0.75 * kick), BRUISE, back * (1 - 0.6 * kick)))
    r.screen = sheets(m, hs, ls, cs)


def in_veins(ago, v, speed=5.5, tail=0.35, tau=0.75):
    """Where the blood is: it leaves the middle with the heartbeat and goes out through every vessel. (the light, the vessels)"""
    d, way = veins()
    far = np.arange(901, dtype=np.float32) / 256 * 1.5
    out = np.zeros(901, np.float32)
    for a, s in zip(ago, v):
        if a * speed > 0.05:
            out = np.maximum(out, s * math.exp(-a / tau) * crest(a * speed + 0.1 - far, 0.10, tail))
    return out.astype(np.float32).take(way.astype(np.int32)), d


def pumping(q, m, r):
    """Under the skin. It is dark, and what one sees is the blood: with every heartbeat it shoots from the middle into every vessel
    and out over both ends, onto the ribs."""
    ago, v = beats(m, 1.8)
    blood, d = in_veins(ago, v, 6.0, 0.42)
    bass, much = m.recent("wub", 1.2)[1:]
    slow = in_veins(bass, much, 3.6, 0.5)[0]
    inside = np.clip(1.0 - d / 1.4, 0, 1)
    haze = np.exp(-np.maximum(d, 0) / 5) * (d < 14)
    r.screen = S.tint(inside * blood + 0.22 * haze * blood, BRUISE) + S.tint(inside * blood ** 3 * 0.55, SNOW) + S.tint(inside * (0.03 + 0.30 * slow), VIOLET)


HUMPS = np.array([-0.74, -0.25, 0.25, 0.74])


def stumbles(q, m, r):
    """Bar 77, four against three: the horizon trips over itself, four times, from the crowd's left to the right."""
    x = q.beat / 0.75
    k = min(3, int(x))
    hit = float(fade((x - k) * 0.3, 0.13))
    hump = bell(SIDE, HUMPS[k], 0.17)
    h = -24 + 48 * hump * float(ease((x - k) * 0.3, -0.02, 0.05)) * (0.45 + 0.55 * hit)
    near = bell(SIDE, HUMPS[k], 0.34)
    r.screen = horizon(h, 0.10 + 0.9 * near * hit, 0.75 * near * hit, mix(ICE, SNOW, hit), mix(VIOLET, BRUISE, k / 3), 4, 13)


def skips(q, m, r):
    """The heart misses. One hit, then the line lies there, flat, lit only at its two ends; in the middle of the bar it lifts again."""
    one = float(fade(q.beat * T.beat_s, 0.13))
    back = m.pos - 93.37
    again = float(ease(back, -0.05, 0.15))
    hot = float(fade(back, 0.3))
    h = lying(-24, -23 + 36 * max(one, again * (0.55 + 0.45 * hot))) + 7 * bumps([max(back, 0)], [again], 1.0)
    ends = ease(SPINE, 0.7, 0.95)
    r.screen = horizon(h, one + 0.3 * ends * (1 - again) + again * (0.3 + 0.6 * hot), 0.6 * one + again * (0.15 + 0.5 * hot), mix(ICE, BRUISE, again * 0.5), BRUISE, 3.4, 15)


def from_outside(q, m, r):
    """The air comes in from the walls: on the one two waves start at the ends, and where they meet the horizon is thrown up."""
    one = one_of(m)
    kick, inn = float(fade(one, 0.45)), float(ease(one, -0.02, 0.38))
    dip = float(ease(m.pos, 96.62, 96.8)) * (1 - float(ease(m.pos, 97.15, 97.36)))
    wave = twice(1.1 - inn * 1.1, 0.16) * (1 - float(ease(one, 0.36, 0.5)))
    met = float(fade(one - 0.27, 0.32)) * float(ease(one, 0.25, 0.36))
    h = lying(-24, -6 + 24 * met) + 22 * wave * (1 - 0.5 * met) + 3 * bass_out(m, 1.4)
    lit = ease((SPINE - 1 + inn * 1.05) / 0.1 + 0.5)
    r.screen = sky(m, h, 0.12 + lit * (0.2 + 0.5 * kick) + 0.7 * wave + 0.6 * met * bell(SIDE, 0, 0.3), lit * (0.12 + 0.4 * kick) + 0.35 * wave + 0.4 * met * bell(SIDE, 0, 0.3)) * (1 - 0.95 * dip)


def two_lungs(q, m, r):
    """Fewer notes, more room, and the glass is back: one breathes with both lungs, two with the one, three with the other, blue and
    magenta, and between the breaths it dries."""
    bar, beat = divmod(m.beat, 3)
    t = [(beat - n) * T.beat_s for n in range(3)]
    order = (1, 2) if int(bar) % 2 == 0 else (2, 1)                 # which beat is the right side's, which the left's: as on the ribs
    for x, n, color in ((126, order[0], BLUE), (-126, order[1], BRUISE)):
        mine = t[n] if t[n] >= 0 else t[0]
        lit = max(float(fade(t[0], 0.5)), 0.85 * float(fade(t[n], 0.45)))
        open_ = 0.40 + 0.62 * float(ease(mine, -0.03, 0.28)) - 0.30 * float(ease(mine, 0.35, 0.85))
        fog = breath(x, 132 * open_, 50 * open_)
        r.screen += S.tint(fog * (0.05 + 0.75 * lit), color) + S.tint(fog ** 3 * round_light(x, 0, 24, 2.2) * 0.5 * lit ** 2, ICE)


def racing(q, m, r):
    """Bars full of kicks. The horizon can't come down any more: every kick lifts another skin off it, they chase each other to the top."""
    ago, v = beats(m, 1.0)
    up = q.u if q.bars > 1.5 else 0.3
    out = S.dark()
    for a, s in zip(ago, v):
        x = a / 0.62
        if x > 1:
            continue
        h = lying(-38 + 66 * x, -18 + 66 * x)
        d = edge(h).astype(np.float32)
        thick = 5.5 - 2.5 * x
        out += S.tint((np.clip(0.5 + thick / 2 - np.abs(d), 0, 1) + 0.35 * np.exp(-np.abs(d) / 6)) * s * (1 - x) ** 0.7, mix(SNOW, BRUISE, 0.15 + 1.4 * x - 0.3 * up))
    floor = lying(-32, -14 + 8 * up)
    r.screen = out + horizon(floor, 0.35 + 0.4 * up, 0.2 + 0.3 * up, mix(BRUISE, SNOW, 0.4 * up), VIOLET, 3.4, 12)


def heart_stops(q, m, r):
    """One bar of nothing. Black."""


def release_again(q, m, r):
    """Air again, and more than before: over the horizon the light, and under it, in the body, the blood that runs with it."""
    one, t = one_of(m), q.bar * T.bar_s
    kick, first = float(fade(one, 0.45)), float(fade(t, 0.4))
    ago, v = beats(m, 1.5)
    w = opening(one, 0.0 if q.bar < 1 else 0.45)
    h = lying(-26, -26 + 47 * w) + 6 * bumps(ago, v, 1.0) * (1 - bell(SIDE, 0, 0.3))
    blood, d = in_veins(ago, v, 6.0, 0.35)
    r.screen = horizon(h, 0.4 + 0.6 * kick, 0.15 + 0.6 * kick + 0.3 * first, mix(ICE, SNOW, first), mix(VIOLET, ICE, 0.45 * first), 3.8, 16)
    r.screen += S.tint(np.clip(1.0 - d / 1.4, 0, 1) * (0.06 + 0.9 * blood) * body(h + 3) * np.clip((h - 3 - Y) / 6, 0, 1), BRUISE)


# ══ V. Full stop ══════════════════════════════════════════════════════════════════════════

def runs_down(q, m, r):
    """The tape stops: the horizon sinks, slower and slower, and goes under before it is dark."""
    x = q.u
    slow, dim = 1 - (1 - x) ** 2.2, (1 - x) ** 1.8
    h = lying(-26 - 9 * slow, 22 - 57 * slow)
    lit = reach(1.1 - 0.7 * slow, 0.3)
    r.screen = horizon(h, lit * dim, lit * bell(SIDE, 0, 0.8 - 0.5 * slow) * dim * 0.6, mix(BRUISE, SNOW, dim * dim), VIOLET, 3.6, 15)


def full_stop(q, m, r):
    """Absolutely nothing."""


def one_lamp(q, m, r):
    """In the dark somebody goes by with a lamp and stops in the middle. Nothing else in the picture. Then that is gone too."""
    x = -52 + 52 * float(ease(m.pos, 114.85, 115.9))
    on = voice(m)[0] * (1 - float(ease(m.pos, 116.05, 116.4)))
    say = 0.35 + 0.65 * float(ease(m.pos, 115.2, 115.42)) * (1 - 0.6 * float(ease(m.pos, 115.55, 116.1)))
    r.screen = warm(round_light(x, 0, 16 + 12 * say, 1.7) * on * (0.25 + 0.6 * say) * (1 + 0.22 * pane()[1]))


# ══ VI. The lamp catches ══════════════════════════════════════════════════════════════════

def rings(m, seconds, speed=7.5, tau=0.7, tail=0.9):
    """The rings of fire of the ceiling, as they start behind the screen."""
    out = np.zeros(W, np.float32)
    for a, s in zip(*beats(m, seconds)):
        out += s * math.exp(-a / tau) * crest(a * speed - METRES, 0.2, tail)
    return np.minimum(out, 1.2)


def catches(q, m, r):
    """The last drop, and we have been looking at our own closed eyes. Where his lamp stood, the light comes through: red, orange, full of
    veins, wider with every heartbeat."""
    t = q.bar * T.bar_s
    first, grow = float(fade(t, 0.55)), min(q.bar, 5) / 5
    seen = ease((t * 6.0 + 0.45 - METRES) / 0.4)
    lamp = round_light(0, 2, 30 + 22 * grow + 30 * first, 2.6 + 1.4 * grow)
    beat = rings(m, 1.6)
    v = seen * (lamp * (0.30 + 0.12 * grow + 0.42 * swell(m, 0.3) + 0.45 * first) + 0.42 * beat * (0.35 + 0.65 * lamp))
    r.screen = flesh(m, np.minimum(v, 1.05), swell(m, 0.25))


def missed_again(q, m, r):
    """The heart is stopped, and nobody is afraid: three notes, three warm drops that fall through the dark."""
    n, ago, v = m.recent("lead", 0.8)
    mask = S.field()
    for i, a, s in zip(n, ago, v):
        if m.pos - a > T.time(103) + 0.1:
            x = (0.5, -0.45, 0.05)[int(i) % 3] * 256
            y = 25 - 40 * a - 330 * a * a
            k = min(1.0, a / 0.12)
            up = Y - y
            tail = np.clip(3.4 * (1 - up / (6 + 34 * k)) - np.abs(X - x) + 0.5, 0, 1) * (up > 0) * np.exp(-np.maximum(up, 0) / 12) * 0.7
            mask = np.maximum(mask, np.maximum(S.fill(S.disc(x, y, 4.6), 2.0), tail) * s)
    r.screen = warm(mask * 0.95)


def dawn(m, h, rim, air_, hot=0.0, high=20.0):
    """The horizon in gold: the light over it, and under it the body with that light in its flesh."""
    d = np.maximum(Y - h, 0)
    up = np.exp(-d / high) * (Y > h) * np.clip((58 - d) / 24, 0, 1)
    out = horizon(h, rim, 0.0, mix(LAMP, FLARE, 0.4 + 0.6 * hot), GOLD, 4.2) + S.look_up(up * np.minimum(1.0, air_ * 1.25), FLESH)
    depth = np.clip((h - Y) / 40, 0, 1)
    return out + flesh(m, body(h - 2) * (0.42 - 0.34 * depth) * np.minimum(1.0, 0.25 + rim), swell(m, 0.25))


def warm_ribs(q, m, r):
    """The breath of the second drop in gold: a sun behind the chest, thrown open on every one. The body isn't black any more, the light goes
    through it."""
    one, t = one_of(m), q.bar * T.bar_s
    kick, first = float(fade(one, 0.45)), float(fade(t, 0.4))
    w = opening(one, 0.05 if q.bar < 1 else 0.45)
    ago, v = beats(m, 1.2)
    run = bass_out(m, 1.4)
    h = lying(-22, -20 + 42 * w) + 5 * bumps(ago, v, 1.0) + 3 * run
    sun = bell(SIDE, 0, 0.5)
    r.screen = dawn(m, h, (0.3 + 0.7 * kick) * (0.5 + 0.5 * sun) + 0.3 * run, (0.10 + 0.55 * kick + 0.3 * first) * (0.35 + 0.65 * sun) + 0.2 * run, max(first, 0.5 * kick))


def aside(q, m, r):
    """The drums step back, he says a word: a lamp behind the lying body, and that is all."""
    hit = float(fade(q.beat * T.beat_s, 0.2))
    h = lying(-24, -8 + 24 * hit)
    r.screen = dawn(m, h, np.full(W, hit, np.float32), np.full(W, 0.6 * hit, np.float32)) if hit > 0.02 else r.screen
    behind(m, r, h)


def lashes(top, gap):
    """The lashes of the upper lid against the light: far too near to be sharp, so long soft strands, close together
    and bent outward. (Short, sharp and evenly spaced they are a row of teeth.)"""
    out = S.field()
    a, b = max(0, int(31 - top.max())), min(H, int(63 - top.min()))              # only the rows they reach
    y = Y[a:b]
    deep = np.maximum(top - y, 0).astype(np.float32)
    root = X - (0.17 * SIDE + 0.04 * np.sin(XX / 23)) * deep * np.sqrt(deep)
    u = root / 11 + 0.42 * np.sin(root / 31) + 0.22 * np.sin(root / 8.3)
    k = np.floor(u)
    long = np.minimum(31 + 9 * np.sin(2.4 * k) + 5 * np.sin(1.1 * k), 0.95 * gap)
    fade = np.clip(1.25 * (1 - deep / np.maximum(long, 1)), 0, 1)
    out[a:b] = np.exp(-(np.abs(u - k - 0.5) * 11 / 2.3) ** 2) * fade * np.clip(top + 1 - y, 0, 1)
    return out


def lids(m, gap, light, lid=0.4, mid=1.0, hair=1.0, view=None):
    """The eyes, from inside, `gap` pixels open: two warm lids, the light between them, and lashes in front of it."""
    curve = 9 * SIDE ** 2 * min(1.0, gap / 30)
    top, low = mid + gap / 2 - curve, mid - gap / 2 + curve * 0.6
    up, down = Y - top, low - Y                                                   # above the upper edge, under the lower one
    slit = np.clip(0.5 - np.maximum(up, down) / 1.6, 0, 1) * float(ease(gap, 1.5, 5))
    skin = np.exp(-np.maximum(np.maximum(up, down), 0) / 12)
    out = flesh(m, (skin * 0.7 * min(1.0, gap / 14) + 0.20) * lid * 1.6 * min(1.2, 0.3 + light), swell(m, 0.25)) * (1 - slit)[..., None]
    hair *= float(ease(gap, 20, 38))                       # nearly closed they would be a row of teeth
    if hair > 0.01:
        slit = slit * (1 - 0.62 * hair * lashes(top, gap))
    if view is None:
        y = np.clip((Y - low) / max(gap, 12), 0, 1)
        sun = np.exp(-((X / 150) ** 2 + ((Y - low) / 44) ** 2))
        view = S.look_up((0.40 + 0.62 * sun - 0.12 * y) * (0.60 + 0.40 * light), SUNRISE) * (0.35 + 0.65 * light)
    return out + view * slit[..., None]


SUNRISE = S.ramp(S.full(X / W + 0.5), (0, COAL * 0.5), (0.35, mix(COAL, GLOW, 0.55)), (0.62, GOLD), (0.85, FLARE), (1, (1.0, 0.82, 0.52)))[0]


def everything(q, m, r):
    """The top of the song: the eyes open. On every one the lids fly apart and the light comes in, for a beat it shudders, and before the next
    they have almost closed again."""
    one = one_of(m)
    dip = float(ease(m.pos, 131.02, 131.2)) * (1 - float(ease(m.pos, 131.62, 131.72)))
    kick = float(fade(one, 0.45))
    shudder = 1.0 if one >= 0.4 or int(one * 10 + 1e-6) % 2 == 0 else 0.4
    ago, v = beats(m, 0.8)
    more = float(max((s * math.exp(-a / 0.22) for a, s in zip(ago, v)), default=0.0))
    gap = (6 + 58 * float(ease(one, -0.02, 0.16)) ** 0.7 * (1 - 0.86 * float(ease(one, 0.35, 1.12))) + 10 * more * (one > 0.3)) * (1 - 0.97 * dip)
    r.screen = lids(m, gap, (0.45 + 0.55 * kick) * shudder * (1 - 0.8 * dip), (0.30 + 0.35 * kick) * (1 - 0.8 * dip))


def only_him(q, m, r):
    """They close, and behind them somebody goes by with his lamp."""
    end = float(fade(m.pos - T.time(111), 0.08))
    if end > 0.02:
        r.screen = lids(m, 40 * end, end, 0.4 * end)
    on = lamplight(m, 1.0, 0.15, 24)
    if on.max() > 0.01:
        r.screen = r.screen + flesh(m, on * 0.95)


def evening(m, bright, gone):
    """What one sees with open eyes: a gold sky over the edge of the body. gone: how far the gold has left it, for each column (0..1)."""
    h = lying(-33, -14)
    y = np.clip((Y - h) / 60, 0, 1)
    a, b = ease(gone, 0.0, 0.62)[None, :], ease(gone, 0.45, 1.0)[None, :]
    gold = S.look_up((0.97 - 0.85 * y ** 0.62) * (0.62 + 0.38 * bright) * (1 - 0.6 * a), SUNRISE) * (0.45 + 0.55 * bright)
    night_ = mix(VIOLET, DEEP, y + 0.15) * (0.32 * (1 - y) ** 1.6 * a * (1 - 0.72 * b))[..., None]
    over = np.clip(edge(h) + 0.5, 0, 1)[..., None]
    return (gold * (1 - a)[..., None] + night_) * over, h


def last_opening(q, m, r):
    """A moment early, with him, they open for the last time and stay open: a gold sky, as wide as the screen, over the edge of a body that lies
    still."""
    t = q.bar * T.bar_s
    first = float(fade(t, 0.5))
    wide = float(ease(t, -0.02, 0.36)) ** 0.7
    sky_, h = evening(m, 0.5 + 0.5 * first + 0.15 * swell(m, 0.35) * (1 - first), np.zeros(W, np.float32))
    r.screen = lids(m, 4 + 100 * wide, 1.0, 0.5 * (1 - wide), 0, 1 - wide, sky_) if wide < 0.98 else sky_


def cools(q, m, r):
    """The low-pass closes over it, and the gold drains out of the sky from both ends, over violet into night."""
    x = float(ease(q.u))
    hit = float(fade(m.pos - T.time(113), 0.3))
    here = ease(1.7 * x + 0.55 * SPINE - 0.55, 0, 1.15)                # as on the ribs
    r.screen = evening(m, 0.5 - 0.15 * x + 0.35 * hit, here)[0]


# ══ VII. Acceptance ═══════════════════════════════════════════════════════════════════════

RUN = np.array([a + 0.45 * (b - a) for a, b in SENTENCES])         # when the drop of each sentence lets go
OUT = GONE[STANDS]                                                # when its line goes out: with the rib he said it on


def mist(m, much=1.0):
    """The room has been breathing for two minutes: the glass is wet. It takes the light of the night for as long as the breath of the ribs, and
    is almost black between."""
    lung = float(calm((m.bar - 114 + 0.05) / 8))
    soft, beads = pane()
    v = (0.42 + 0.9 * soft + 0.40 * beads) * bell(SIDE, 0, 0.62 + 0.25 * lung)
    return np.maximum(v, 0) * (0.03 + 0.30 * lung) * much


def lower(age, k):
    """How far drop k has come `age` seconds after it let go, in pixels from the top: it hangs, slips, hangs. Water, not rain."""
    d = S.dice(300 + k, 5)
    y, at = 0.0, 0.0
    for i, z in enumerate(d):
        y += (11 + 9 * float(z)) * float(ease(age, at, at + 0.55 + 0.5 * float(d[(i + 2) % 5])))
        at += 0.9 + 1.1 * float(d[(i + 1) % 5])
    return y + 14 * float(ease(age, at, at + 1.2))


def drops(m, fog):
    """(the fog without what the drops wiped off, the drops and their tracks as a warm light, 0..1). Behind the glass it is getting light: where
    a drop ran one can see it. Seven of them: the eighth sentence is said in the middle, and there his lamp stays."""
    full = float(ease(m.pos, LAST[0], LAST[1]))
    lung = float(calm((m.bar - 114 - 0.36) / 8))
    light = S.field()
    for k, x in enumerate(DROP_X[:7]):
        age, off = m.pos - RUN[k], m.pos - OUT[k]
        if age <= -0.8 or off > 1.6:
            continue
        i0, i1 = max(0, int(x + 256 - 26)), min(W, int(x + 256 + 27))
        px, at = XX[None, i0:i1] - x, slice(i0, i1)
        head = 28 - lower(age, k)
        path = lambda y: 1.5 * np.sin(y / 15 + k * 2.1) + 0.5 * np.sin(y / 6.1 + k)      # noqa: E731
        n = S.noise(np.zeros(1), Y / 5 + 9 * k, 0, 31)
        away = np.abs(px - path(Y))
        ran = np.clip(Y - head, 0, 1)
        if off > 0:                                                              # the line runs out, from the top down
            ran = ran * np.clip((34 - 74 * float(ease(off, 0, 1.4)) - Y) / 10 + 0.5, 0, 1)
        track = np.clip(1.8 + 0.9 * n - away + 0.5, 0, 1) * ran
        big = 4.6 * float(ease(age, -0.8, 0.1))
        bead = np.clip(big - np.sqrt((px - path(head)) ** 2 + ((Y - head) * np.where(Y > head, 0.7, 1.0)) ** 2) + 0.5, 0, 1)
        fog[:, at] *= 1 - np.maximum(np.clip(3.4 - away, 0, 1) * ran, bead) * 0.95
        level = (0.52 + 0.14 * lung + 0.26 * full) * (1 - math.exp(-max(age, 0) / 1.2)) * (0.70 + 0.5 * n)
        halo = 0.30 * np.exp(-away / 6.5) * np.clip((24 - away) / 10, 0, 1) * ran * np.clip((Y - head) / 16, 0, 1)
        light[:, at] = np.maximum(light[:, at], np.maximum(np.maximum(track, halo) * level, bead * (0.62 + 0.3 * float(fade(age, 1.5)))))
    return fog, light


def open_night(q, m, r):
    """Quiet. Wet glass at night, and it takes its time."""
    r.screen = S.look_up(mist(m, float(ease(q.bar, 0.2, 2.5))), NIGHT) + evening(m, 0.35, np.ones(W, np.float32))[0] * (1 - float(ease(q.bar, 0, 2.2)))


NIGHT = S.ramp(S.full(X / W + 0.5), (0, (0, 0, 0)), (0.25, DEEP * 0.22), (0.6, mix(DEEP, VIOLET, 0.6) * 0.6), (1, mix(VIOLET, ICE, 0.5)))[0]


def acceptance(q, m, r):
    """He speaks, and behind the wet glass his lamp goes by, nearer to the middle each time. With each sentence one drop lets go and runs
    down, and leaves a line through which one sees that it is getting light."""
    on = voice(m)[0]
    fog, light = drops(m, mist(m, 1 - 0.55 * on))
    r.screen = S.look_up(fog, NIGHT) + warm(np.maximum(light * (1 - 0.35 * on), lamplight(m, 0.88, 0.42, 17)))


def last_sentence(q, m, r):
    """The loudest thing he says and the last. He has reached the middle; with every word it gets lighter behind the glass, from there to
    both ends, until the lines stand in a morning."""
    said = m.pos - WORDS
    fill = float(sum(ease(x, 0, 0.5) for x in said)) / len(WORDS)
    fog, light = drops(m, mist(m, 1 - float(ease(q.u, 0, 0.8))))
    r.screen = S.look_up(fog, NIGHT) + warm(np.maximum(light, np.maximum(lamplight(m, 1.0, 0.42, 20), morning(m, fill))))


def morning(m, fill, much=1.0):
    """First light behind condensation, from below."""
    if fill < 0.01 or much < 0.01:
        return S.field()
    soft, beads = pane()
    up = np.exp(-(Y + 32) / (7 + 17 * fill)) * (1 + 0.5 * soft + 0.35 * beads)
    return up * reach(0.12 + 1.1 * fill, 0.4) * (0.25 + 0.40 * fill) * much


def one_by_one(q, m, r):
    """Nothing more is said. The morning goes back to where it came from, and with each of the last notes one line runs out. In the middle
    his lamp stays, and somebody breathes on the glass in front of it."""
    fog, light = drops(m, S.field())
    left = float(np.mean([1 - ease(m.pos - g, 0, 1.4) for g in GONE if g < 190]))
    r.screen = warm(np.maximum(np.maximum(light, last_breath(m)), np.maximum(morning(m, left, left), lamplight(m, 1.0, 0.42, 20))))


def last_breath(m):
    """The picture of the beginning, in his light: a breath on glass. This one is in no hurry."""
    come, burn = float(ease(m.pos, 180.0, 190.0)), float(ease(m.pos, 179.1, 184.0))         # the breath, his lamp
    t = m.pos - T.time(160)
    dry = float(ease(t, 1.2, 9.4))
    size = (0.55 + 0.45 * come) * (1 - 0.86 * dry)
    say = 0.60 * burn * (1 - float(ease(t, 2.0, 9.6))) ** 1.1
    return breath(0, 92 * size, 44 * size, 0, 0.30) ** 1.3 * (0.35 + 0.65 * round_light(0, 0, 15, 2.0)) * say * 1.25


def one_light(q, m, r):
    """The music has ended. The last breath dries, from its edge inward, and nobody has to do anything about it."""
    r.screen = warm(last_breath(m))


PICTURES = {f.__name__: f for f in (
    nothing, first_breath, far_heart, shallow, in_front_of_you, too_fast, inside_your_head, squeezed, air, first_air, waltz, hollow, shivers, tighter, panting, held,
    release, rib_by_rib, pumping, stumbles, skips, from_outside, two_lungs, racing, heart_stops, release_again, runs_down, full_stop, one_lamp, catches, missed_again,
    warm_ribs, aside, everything, only_him, last_opening, cools, open_night, acceptance, last_sentence, one_by_one, one_light)}


def draw(name, q, m, r):
    """The picture of a scene. A lamp has only 255 steps and this show lives in the lowest twenty: a fixed grain of less than one step
    keeps a soft light from falling into rings."""
    PICTURES[name](q, m, r)
    if r.screen.any():
        r.screen = r.screen + GRAIN * (r.screen.sum(2, keepdims=True) > 0.004)


GRAIN = (S.dice(77, H, W, 1) - 0.5) / 255
