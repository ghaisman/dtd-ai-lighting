"""Overthinker (INZO, words by Alan Watts): the inside of a head that won't stop.

Every syllable he speaks strikes one small light. It is born coral, cools to teal and sinks into indigo:
now, a thought, a memory. Alone in the dark at first; then linked, echoed, mirrored, looped and multiplied
until the room is one roar, and in the drops all of it falls into one huge simple figure over the crowd:

    drop 1   an eye that opens with every note of the hook        drop 1b  a double helix that turns overhead
    drop 2   the eye again, now a tunnel, in violet               drop 2b  the room cut in half, and turning

Around them the opposite: he writes the triangle in the dark, he puts the thoughts out again one by one,
and the last thing in the room is light without any thought in it.

Who is who: coral at the tip of the triangle is his voice. In the drops the kick lights the figure, the
snare everything around it, in coral; the hook is its size and the bass how much it glows. So the room has
one colour at a time. Runs in triplets always go round the three sides of the triangle.

The bars here count from 1 (the evidence counts from 0). Drop 2b is no syncopation at 90 bpm, as the
evidence has it: its drums run at 85, 32 beats from 202.721 to 225.309 s. `slow` is that clock.
"""
from __future__ import annotations

import math
from functools import partial

import numpy as np

from ..colors import WHITE
from ..room import BOOTH, LED_X, LEDS, MID, STRIPS, TRI_RING, TRI_SIDE, U, V
from .tune import Tune

ABOUT = "Every word he speaks is one small light; they link, loop and multiply until the room roars, and the drops pull them into one huge figure."

T = Tune("overthinker")
CORAL, TEAL, INDIGO, VIOLET = (np.array(c, np.float32) for c in ((1, .2, .06), (0, .72, .5), (.1, 0, .8), (.45, 0, .8)))
ICE = np.array((.12, 1, .74), np.float32)                # teal at its brightest
ORCHID = np.array((.75, .12, 1), np.float32)              # and violet
TAU = 2 * math.pi

# ── the room as a figure sees it ──
ROWS, LED_U = np.arange(STRIPS, dtype=np.float32), LED_X / LED_X[0]
W = 2 * V - 1                                            # -1 at the booth .. 1 at the back
TIP = (np.minimum((TRI_RING - 2 / 3) % 1, (2 / 3 - TRI_RING) % 1) * 2).astype(np.float32)      # 0 at the tip .. 1 in the middle of the booth edge
TIP_AT = 2 / 3
SIDE_MID = np.abs((TRI_RING * 3) % 1 - .5) * 2           # 0 in the middle of a side .. 1 at the corners, about
FOLD = {1: np.hypot(U, W), 2: np.hypot(U, np.abs(W) * 2 - 1), 4: np.hypot(np.abs(U) * 2 - 1, np.abs(W) * 2 - 1)}


# ── time ──────────────────────────────────────────────────────────────────────────────────

def at(seconds):
    """That second as a bar, for the table at the end."""
    return (seconds - T.bar1) / T.bar_s + 1


def pick(lane, a, b, beats=None, least=0.0, off=False, near=.1):
    """The times of a lane's notes between bars a and b; only those on these beats of the bar
    (give or take `near`), or (off) all others."""
    t, v = T.lanes[lane]
    x = (t - T.bar1) / T.bar_s + 1
    keep = (x >= a - .01) & (x < b - .01) & (v >= least)
    if beats is not None:
        beat = ((x - 1) % 1) * 4 + 1
        on = np.any([np.abs((beat - n + 2) % 4 - 2) < near for n in beats], 0)
        keep &= ~on if off else on
    return t[keep]


def merge(*tracks):
    """Several instruments that play one line."""
    t = np.sort(np.concatenate(tracks))
    return t[np.r_[True, np.diff(t) > .06]]


def since(track, m):
    """(number, seconds ago) of the last of these times; (-1, long ago) before the first."""
    i = int(np.searchsorted(track, m.pos, "right")) - 1
    return (i, m.pos - track[i]) if i >= 0 else (-1, 99.0)


def hit(track, m, decay=.15):
    return math.exp(-since(track, m)[1] / decay)


def slow(m):
    """The clock of drop 2b, in its own beats."""
    return (m.pos - 202.721) / .70588


def ease(x, a=0.0, b=1.0):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def bump(d, w):
    return np.exp(-(d / w) ** 2)


VOICE = T.lanes["vocal"][0]
KICKS = pick("kick", 27, 77, (1, 3), .5)                                                 # the straight drops: kick on 1 and 3,
SNARES = merge(pick("snare", 27, 77, (2, 4), .8, near=.18), pick("snare", 27, 77, (1, 2, 3, 4), .99, off=True))     # snare on 2 and 4 and in the fills
HOOK = merge(pick("lead", 27, 77, least=.45), pick("wub", 27, 77, least=.45))            # lead and bass sing it together
WRITTEN = VOICE[(VOICE > 118) & (VOICE < 138.6)]
GOODBYE = VOICE[(VOICE > 228) & (VOICE < 245.6)]


# ── thoughts ──────────────────────────────────────────────────────────────────────────────

def _wander(n, rng):
    """Where each thought lives: never far from the one before, never at the same place."""
    u, row = np.zeros(n), np.zeros(n)
    u[0], row[0] = .1, 3
    for k in range(1, n):
        a, b = u[k - 1] + rng.choice((-1, 1)) * rng.uniform(.3, .8), row[k - 1] + rng.choice((-2, -1, 1, 2))
        u[k], row[k] = a if abs(a) < .93 else 2 * u[k - 1] - a, b if 0 <= b <= 7 else 2 * row[k - 1] - b
    return u, row


_rng = np.random.default_rng(85)
HOME_U, HOME_R = _wander(420, _rng)
STAR = _rng.random((4, 96))                              # a crowd of thoughts: angle, orbit, moment, size


def cool(ago, life, full=1.0):
    """The colour of thoughts that old: coral, teal, indigo."""
    a = np.asarray(ago, np.float32)[:, None]
    return full * (CORAL * np.exp(-a / .16) + TEAL * .7 * (1 - np.exp(-a / .12)) * np.exp(-a / life) + INDIGO * .35 * (1 - np.exp(-a / life)) * np.exp(-a / (2.5 * life)))


def dots(c, u, row, light, size=.03):
    """Small round lights on the ceiling; between two rows they are in both. light: (n, 3)"""
    g = np.exp(-((LED_U[None] - np.asarray(u)[:, None]) / np.reshape(size, (-1, 1))) ** 2)
    w = np.maximum(0, 1 - np.abs(ROWS[None] - np.asarray(row)[:, None]))
    c += ((w[:, :, None] * g[:, None]).reshape(len(g), STRIPS * LEDS).T @ np.asarray(light)).reshape(STRIPS, LEDS, 3)


def synapses(c, a, b, light, grown=1.0, spark=None, wide=.02):
    """Lines from thoughts a to thoughts b, each (u, row) arrays. grown: how far they reach yet;
    spark: where a bright signal is on the way, 0..1 (outside: none). light: (n, 3)"""
    u0, r0, u1, r1 = (np.asarray(x, np.float32)[:, None] for x in (*a, *b))
    du, dr = u1 - u0, r1 - r0
    dr = np.where(np.abs(dr) < .3, .3, dr)
    s = (ROWS[None] - r0) / dr
    mid, half = u0 + s * du, np.abs(du / dr) / 2 + wide
    x = LED_U[None, None] - mid[..., None]
    on = np.clip(1.5 - np.abs(x) / half[..., None], 0, 1) * ((s > -.01) & (s < 1.01))[..., None]
    way = np.where(np.abs(du) > .05, (LED_U[None] - u0) / np.where(np.abs(du) > .05, du, 1), 0)[:, None] + np.where(np.abs(du) > .05, 0, s)[..., None]
    on = on * (way < np.reshape(grown, (-1, 1, 1)))
    if spark is not None:
        on = on * (.16 + 1.8 * bump(way - np.reshape(spark, (-1, 1, 1)), .16))
    c += (on.reshape(len(on), STRIPS * LEDS).T @ np.asarray(light)).reshape(STRIPS, LEDS, 3)


def mirrored(c):
    """The same thoughts in four corners."""
    return c + c[:, ::-1] + c[::-1] + c[::-1, ::-1]


def runners(t, where, light, size=.012, tail=0.0, way=1):
    """Lights on the ring of the triangle, with a tail behind them. where: 0..1 round it"""
    d = (np.asarray(where)[:, None] - TRI_RING[None] + .5) % 1 - .5
    d = d * np.reshape(way, (-1, 1))
    g = np.exp(-(d / size) ** 2)
    if tail:
        g = np.maximum(g, np.exp(-np.maximum(d, 0) / tail) * (d > 0) * .5)
    t += g.T.astype(np.float32) @ np.asarray(light, np.float32)


def voice(r, m, rest=0.0, wide=.09, light=1.0):
    """He speaks from the tip of the triangle."""
    h = m.hit("vocal", .2)
    r.triangle += (bump(TIP, .018 + wide * h) * (rest + (1 - rest) * h) * light)[:, None] * CORAL


def night(m, level, speed=.05):
    """The dark that thoughts live in: indigo that breathes from the booth to the back."""
    x = .5 + .5 * np.sin(TAU * (V * .8 - m.beat * speed) + 1.3 * U)
    return (level * (.35 + .65 * x * x))[..., None] * INDIGO


def swell(m, last=.9, rise=.12):
    """The bass as one slow breath per note."""
    _, ago, v = m.last("wub", .15)
    return float(v * ease(ago, 0, rise) * math.exp(-ago / last)) if ago < 9 else 0.0


# ── heads ─────────────────────────────────────────────────────────────────────────────────

def pool(h, level, which=9, x=0.0, z=5.6, color="white"):
    """One middle head straight down: one light on the floor, in the middle of the people."""
    h.aim([which], [[x, 0, z]])
    h.dim[which], h.color[which] = level, color


def shelf(h, xs, level, color="cyan", y=2.38):
    """The four middle heads side by side on the wall over the booth."""
    h.aim(MID, [[x, y, -.3] for x in xs])
    h.dim[MID] = level
    h.paint(MID, color)


def sway(h, m, level, close=.6):
    """The same, two and two, slowly apart and together again: once in eight bars."""
    x = close + 1.5 * float(ease(math.sin(m.beat * TAU / 32) * .5 + .5))
    shelf(h, (x + .5, x, -x, -x - .5), level)


def fan(h, spread, dip=2.0, turn=0.0):
    """The booth heads along the back and side walls. spread < 0: they cross."""
    h.az[BOOTH] = np.linspace(-spread, spread, 8) + turn
    h.dip[BOOTH] = dip


# ── 0:00 one light ────────────────────────────────────────────────────────────────────────

def one_light(q, m, r):
    """A man speaks in the dark. One light on the floor among the people, one ember at the tip of the triangle."""
    up = float(ease(m.pos, .1, 3))
    pool(r.heads, .32 * up)
    talk = .5 + .5 * math.sin(m.pos * 5.1) * math.sin(m.pos * 2.3)
    r.triangle += (bump(TIP, .012 + .012 * talk) * up * (.35 + .4 * talk))[:, None] * CORAL


def first_thoughts(q, m, r):
    """5.33 s, the pad: a wave of indigo runs from the booth to the back and shows how large the dark is.
    Then every syllable is one light, alone, and gone before it knew another."""
    wave = bump(V - ease(q.beat, 0, 5) * 1.4 + .2, .22) * math.exp(-q.beat / 5)
    r.ceiling += night(m, .10 * ease(q.beat, 0, 6)) + (wave * .55)[..., None] * INDIGO
    k, ago, v = m.recent("vocal", 3)
    dots(r.ceiling, HOME_U[k], HOME_R[k], cool(ago, 1.0, 1.7), .055 + .10 * np.exp(-ago / .15))
    voice(r, m, .12)
    pool(r.heads, .32 * (1 - float(ease(q.bar, 1, 4))))


def _train(c, m, seconds, life, grow=.14, full=1.0):
    """Each thought reaches for the next one: a line shoots over to it as it is spoken."""
    k, ago, v = m.recent("vocal", seconds)
    dots(c, HOME_U[k], HOME_R[k], cool(ago, life, 1.4 * full), .045 + .07 * np.exp(-ago / .15))
    k, ago = k[k > 0], ago[k > 0]
    if len(k):
        fade = np.exp(-ago / (.6 * life))[:, None]
        synapses(c, (HOME_U[k - 1], HOME_R[k - 1]), (HOME_U[k], HOME_R[k]), full * fade * (.45 * TEAL + .3 * INDIGO), ago / grow, ago / grow)


def first_synapses(q, m, r):
    """The thoughts stay a little longer, and each one shoots a thread to the next."""
    r.ceiling += night(m, .11)
    _train(r.ceiling, m, 5, 1.2 + q.u)
    voice(r, m, .12)
    k, ago, v = m.recent("lead", 2.6)                    # the pad's notes run away from the tip on both sides
    runners(r.triangle, np.r_[TIP_AT + ago * .19, TIP_AT - ago * .19], np.r_[v * np.exp(-ago / .9), v * np.exp(-ago / .9)][:, None] * TEAL, .008, .05, np.r_[np.ones(len(k)), -np.ones(len(k))])


# ── 0:27 loops ────────────────────────────────────────────────────────────────────────────

def _orbit(r, m, bars, full=.8):
    """What he said goes round the triangle and is back at the tip exactly one bar later, and again."""
    k, ago, v = m.recent("vocal", bars * T.bar_s)
    way = np.where(k % 2, 1, -1)
    light = full * np.exp(-ago / (.45 * bars * T.bar_s))[:, None] * (TEAL + (INDIGO - TEAL) * np.clip(ago / 5, 0, 1)[:, None])
    runners(r.triangle, TIP_AT + way * ago / T.bar_s, light, .007, .035, way)


def loops(q, m, r):
    """The sub comes in under him, and words start to repeat: each comes back three times, on the other side,
    one row on, a dotted eighth later and paler. On the triangle they go in circles."""
    s = swell(m)
    r.ceiling += night(m, .09) + (.34 * s * bump(W, .55 + .5 * (1 - s)))[..., None] * INDIGO
    k, ago, v = m.recent("vocal", 3.4)
    for n in range(4):
        a, side = ago - n * .5, 1 - 2 * (n % 2)
        on = a >= 0
        dots(r.ceiling, side * HOME_U[k[on]], (HOME_R[k[on]] + n) % 8, .62 ** n * cool(a[on], .55, 1.5), .045 + .07 * np.exp(-a[on] / .15))
    _orbit(r, m, 1 + 2 * q.u)
    voice(r, m, .12)
    sway(r.heads, m, .3)


def nobody_speaks(q, m, r):
    """34.67 s: a bar without a word. The last sentence plays again by itself, mirrored and all in indigo."""
    then = T.at(m.pos - T.bar_s)
    r.ceiling += night(m, .09)
    k, ago, v = then.recent("vocal", 2.4)
    dots(r.ceiling, -HOME_U[k], 7 - HOME_R[k], np.exp(-ago / .6)[:, None] * (VIOLET * .9), .03 + .03 * np.exp(-ago / .2))
    k = k[k > 0]
    if len(k):
        a = ago[-len(k):]
        synapses(r.ceiling, (-HOME_U[k - 1], 7 - HOME_R[k - 1]), (-HOME_U[k], 7 - HOME_R[k]), np.exp(-a / .5)[:, None] * INDIGO * .8, a / .14, a / .14)
    _orbit(r, m, 4, .7)


# ── 0:48 build 1 ──────────────────────────────────────────────────────────────────────────

def _tumble(r, m):
    """Both builds begin with seven soft drums that fall over each other: a ripple from the middle for each."""
    k, ago, v = m.recent("kick", 1.4)
    for a, x in zip(ago, v):
        r.ceiling += ((.09 + .25 * x) * bump(FOLD[1] - a * 1.6, .13) * math.exp(-a / .35))[..., None] * VIOLET


def _home(k):
    return HOME_U[k], HOME_R[k]


def _chain(c, m, count, beats, place=_home):
    """The last so many thoughts, all linked, with one signal running down the line in so many beats."""
    i = m.last("vocal")[0]
    k = np.arange(max(1, i - count + 1), i + 1)
    ago, n = m.pos - VOICE[k], np.arange(len(k))
    p = len(k) * (m.beat / beats % 1)                    # how far the signal is, from the oldest to the newest
    near = np.exp(-np.abs(n - p) / .8)
    light = (.3 + .7 * (n + 1) / len(k))[:, None]
    synapses(c, place(k - 1), place(k), light * (.3 * TEAL + .25 * INDIGO), ago / .14, p - n)
    dots(c, *place(k), cool(ago, 9, .9) + near[:, None] * ICE * .6, .024 + .02 * near + .05 * np.exp(-ago / .15))


def the_net(q, m, r):
    """The drums tumble in: seven ripples. From here nothing is forgotten any more: every word stays, tied to
    the last, and one signal runs through all of it, a train of thought, faster every other bar."""
    _tumble(r, m)
    r.ceiling += night(m, .08) + (.3 * swell(m) * bump(W, .7))[..., None] * INDIGO
    _chain(r.ceiling, m, 7 + int(q.bar) * 3, 4 if q.bar < 2 else 2)
    _orbit(r, m, 4)
    voice(r, m, .12)
    x = .5 + .25 * q.bar
    shelf(r.heads, (x + .7, x, -x, -x - .7), .3)


def _swarm(c, count, turns, close=0.0, full=1.0, coral=0.0):
    """A crowd of thoughts circling over the room; close: how far they are drawn into the middle."""
    a, o, _, z = STAR[:, :count]
    way = np.where(np.arange(count) % 3 == 2, -1, 1)
    ang, rad = TAU * (a + way * turns * (.7 + .6 * z)), (.35 + .75 * o) * (1 - close)
    col = np.where((np.arange(count) % 5 == 4)[:, None], CORAL * (.3 + coral), TEAL * (.45 + .55 * z[:, None]) + INDIGO * (.5 - .3 * z[:, None]))
    dots(c, np.clip(rad * np.sin(ang), -.99, .99), np.clip(3.5 + 3.5 * rad * np.cos(ang), 0, 7), full * col, .035 + .03 * z)


def multiply(q, m, r):
    """Every bar twice as many, and faster. The lead ticks round the triangle in steps, the snare roll throws
    sparks in from the walls."""
    b = q.bar
    count = int(min(96, 7 * 2 ** (b * 1.05)))
    r.ceiling += night(m, .1 + .08 * b, .125) + .3 * swell(m) * INDIGO
    _swarm(r.ceiling, count, .12 * b + .16 * b * b, 0, .9 + .35 * b, .1 * b)
    k, ago, v = m.recent("snare", .5)
    side = np.where(k % 2, 1, -1)
    dots(r.ceiling, side * (1 - ago * 1.6), (k * 3) % 8, (v * np.exp(-ago / .13))[:, None] * CORAL * 1.3, .035)
    k, ago, v = m.recent("lead", .9)
    n = 3 * 2 ** min(2, int(b))
    if len(k):                                           # one note, one step for all of them
        i, a, x = k[-1], ago[-1], v[-1]
        at_ = (np.arange(n) + (i % 6) / 6) / n
        runners(r.triangle, at_, np.full((n, 1), x * _step(a)) * ICE, .3 / n * .35)
    voice(r, m, .12)
    x = 2.4 * (1 - ease(q.u, 0, 1)) + .15
    shelf(r.heads, (x + .15, x * .4 + .1, -x * .4 - .1, -x - .15), .3 + .3 * q.u)


def last_roll(q, m, r):
    """66.67 s, nine snares in half a bar: with each of them the whole swarm is drawn closer to one point."""
    n, ago = since(pick("snare", 26, 26.7), m)
    close = float((n + ease(ago, 0, .1)) / 9)
    r.ceiling += (bump(FOLD[1], 1.3 - close) * (.18 + .12 * math.exp(-ago / .08)))[..., None] * INDIGO
    _swarm(r.ceiling, 96, 2.0 + .9 * q.bar, .9 * close, 1.3, -.3)
    edge = 1.02 - .9 * close
    r.triangle += ((TIP < edge) * .5)[:, None] * TEAL + (bump(TIP - edge, .06) * .9)[:, None] * CORAL
    shelf(r.heads, (.3, .1, -.1, -.3), .8)


def nothing_but_him(q, m, r):
    """68.0 s: the last hit falls into the tip of the triangle, and the room is black. Three syllables. Drop."""
    r.ceiling += (bump(FOLD[1], .18 + .1 * math.exp(-q.beat * 9)) * math.exp(-q.beat * 6))[..., None] * ICE
    r.triangle += (bump(TIP, .02 + .9 * math.exp(-q.beat * 6)) * math.exp(-q.beat * 3))[:, None] * ICE * .8
    if m.pos > 68.4:
        voice(r, m, .1, .16)
        r.triangle *= 1 - float(ease(m.pos, 69.24, 69.31))


# ── 1:09 drop 1: the eye ──────────────────────────────────────────────────────────────────

SIZES = np.array((.55, .95, .4, 1.1, .5, .8, .6, 1.0, .5, .7, .9, 1.15, .5, .4, .75, 1.05))      # by the sixteenth it is on, so a loop looks like a loop


def _fill(m):
    """The snare fills inside a drop are faster than the beat, and may be."""
    return np.sum(np.abs(SNARES - m.pos) < .6) > 2


def _tones(m):
    """The hook as a size: which one now, gliding there in a tenth of a second, and how fresh it is."""
    i, ago = since(HOOK, m)
    size = lambda j: SIZES[int(round((HOOK[j] - T.bar1) / T.beat_s * 4)) % 16] if j >= 0 else .8  # noqa: E731
    return float(size(i - 1) + (size(i) - size(i - 1)) * ease(ago, 0, .11)), math.exp(-ago / .3)


def _slam(q, r, colour=WHITE, beats=1.0):
    """The first moment of a drop: everything, once, then let go."""
    x = math.exp(-q.beat / (.28 * beats))
    r.ceiling += x * colour
    r.triangle += x * colour
    if q.beat < beats:                                   # the lamps hang before the screen: a blow, then it has the moment
        r.heads.dim[:] = x ** 2
    r.strobe = r.strobe or q.beat < beats


def _inside(d, size, edge=.05):
    return 1 / (1 + np.exp(np.clip((d - size) / edge, -30, 30)))


def _eye_figure(c, m, fold, edge=.05):
    """In the eye: kick and bass, teal that cools to indigo. Its lid: the hook. When the snare hits, the eye goes
    dark and everything around it is coral: the same picture, turned inside out."""
    size, fresh = _tones(m)
    d = FOLD[fold]
    k, s, b = hit(KICKS, m, .22), hit(SNARES, m, .17), m.hit("wub", .4)
    eye, duck = _inside(d, size, edge), 1 - .9 * min(1, s * 1.3)
    c += (eye * duck * (.12 + .75 * k + .1 * b))[..., None] * TEAL + (eye * duck * (.24 + .16 * b))[..., None] * INDIGO
    c += (bump(d - size, 1.8 * edge) * (.35 + .65 * fresh) * duck)[..., None] * ICE
    c += ((1 - eye) * s)[..., None] * CORAL


def _eye_face(t, m):
    """The triangle says the same: the hook opens it from the tip."""
    size, fresh = _tones(m)
    reach = size / 1.2
    s, k, b = hit(SNARES, m, .17), hit(KICKS, m, .22), m.hit("wub", .4)
    eye, duck = TIP < reach, 1 - .9 * min(1, s * 1.3)
    t += (eye * duck)[:, None] * ((.1 + .8 * k + .2 * b) * TEAL + (.25 + .35 * b) * INDIGO)
    t += (bump(TIP - reach, .05) * (.6 + .4 * fresh) * duck)[:, None] * ICE
    t += (~eye * s)[:, None] * CORAL


def _eye_heads(h, m, wide=60.0):
    """Four in the middle for the kick, two and two outside for the snare, and four spots over the booth that open like the eye."""
    fan(h, wide)
    h.paint(BOOTH, "cyan")
    h.paint([0, 1, 6, 7], "orange")
    h.dim[2:6], h.dim[[0, 1, 6, 7]] = .7 * hit(KICKS, m, .06), .7 * hit(SNARES, m, .06)            # blinks: the screen is right behind them
    x = 1.3 + .9 * math.sin(m.beat * TAU / 16)
    shelf(h, (x + .45, x * .4, -x * .4, -x - .45), .7)
    h.prism[MID] = True


def the_eye(q, m, r, fold=1, first=False):
    """All thoughts fall into one figure, an eye that opens and closes with the hook."""
    if first:                                            # they really fall: a swarm from the walls that lands on the ring
        a, o, z, _ = STAR
        size, _ = _tones(m)
        x = ease(q.beat - z * 1.2, 0, 1.6)
        rad, ang = 1.5 + (size - 1.5) * x, TAU * (a + .3 * x)
        dots(r.ceiling, np.clip(rad * np.sin(ang), -1.1, 1.1), 3.5 + 3.5 * rad * np.cos(ang), np.full((96, 1), 1.0 - .75 * ease(q.beat, 4, 7)) * TEAL, .04)
    _eye_figure(r.ceiling, m, fold, .05 if fold == 1 else .09)
    _eye_face(r.triangle, m)
    _eye_heads(r.heads, m)
    r.strobe = _fill(m)
    if first:
        _slam(q, r)


def _side(t, i, x, colour):
    """Triplets: one side of the triangle after the other."""
    t += ((TRI_SIDE == (i % 3)) * x)[:, None] * colour


def _step(ago):
    """Light that stays on until the next note has taken it over: a run moves, it doesn't blink."""
    return .65 * math.exp(-(ago / .55) ** 4) + .35 * math.exp(-ago / .12)


def _run(q, m, r, notes, sizes, colour):
    """A run in triplets, alone in the dark: one side of the triangle and one size of the eye per note."""
    i, ago = since(notes, m)
    if i < 0:
        return
    x = _step(ago)
    _side(r.triangle, i, x, colour)
    d = FOLD[1] - sizes[min(i, len(sizes) - 1)]
    r.ceiling += (bump(d, .17) * x)[..., None] * colour + (_inside(d, 0) * .10 * x)[..., None] * INDIGO
    h = r.heads
    fan(h, 60)
    h.paint(BOOTH, "cyan" if colour is TEAL else "orange")
    j = i % 4
    h.dim[[j, 7 - j]] = x


BASS_RUN = pick("wub", 32.2, 33, least=.5)
LEAD_RUN = pick("lead", 33.3, 34, least=.5)


def bass_alone(q, m, r):
    """82.67 s: one kick, then the drums are gone and the bass runs nine triplets: the eye closes in nine steps."""
    k = hit(KICKS, m, .2)
    r.ceiling += (bump(FOLD[1] - 1.1, .3) * k)[..., None] * ICE
    r.triangle += k * ICE
    _run(q, m, r, BASS_RUN, np.linspace(1.15, .05, len(BASS_RUN)), TEAL)
    s = hit(SNARES, m, .12) * (q.beat > 2.9)
    r.ceiling += ((np.abs(U) > .9) * s)[..., None] * CORAL


def lead_answers(q, m, r):
    """85.33 s: two kicks, then the lead answers with seven, and the eye opens again, in coral."""
    if q.beat < 1.45:
        return the_eye(q, m, r)
    _run(q, m, r, LEAD_RUN, np.linspace(.1, 1.3, len(LEAD_RUN)), CORAL)


ROLL = {bar: pick("snare", bar + .2, bar + 1, least=.4) for bar in (34, 42, 76)}


def he_cuts_in(q, m, r, bar=34, mirror=False):
    """88.0 / 200.0 s: he speaks in the middle of the drop. The figure is gone, his words are back as single lights;
    the snare rolls triplets round the triangle until the kick throws the door shut."""
    k = hit(KICKS, m, .25) * (q.beat < 1)
    r.ceiling += (k * (.3 + .7 * bump(FOLD[1], .5)))[..., None] * ICE
    c = np.zeros_like(r.ceiling)
    _train(c, m, min(3.0, m.pos - T.time(bar)), 1.0, full=1.2)
    r.ceiling += mirrored(c) if mirror else c
    i, ago = since(ROLL[bar], m)
    if i >= 0:
        x = _step(ago)
        _side(r.triangle, i, x, CORAL)
        row = 3 - i % 4
        r.ceiling[[row, 7 - row]] += ((np.abs(LED_U) > .8) * x)[..., None] * CORAL
        fan(r.heads, 64)
        r.heads.paint(BOOTH, "orange")
        r.heads.dim[[i % 4, 7 - i % 4]] = x
    r.triangle += (k * bump(TIP, .8))[:, None] * ICE


# ── 1:31 drop 1b: the helix ───────────────────────────────────────────────────────────────

KICKS_B = pick("kick", 35, 43.5, (2, 4), .5, off=True)
LEADS_B = pick("lead", 35, 43, least=.45)


def _helix(c, m, turn, wide, strands=2, winding=.9, full=1.0):
    """Strands wound around the long axis of the room, seen from below: the near half is bright and wide, the far one dim.
    The kick runs along them from the booth to the back; the snare lights the rungs between them and nothing else."""
    ang = turn + ROWS[None] * winding + np.arange(strands)[:, None] * TAU / strands
    x, near = wide * np.sin(ang), .5 + .5 * np.cos(ang)
    push = bump(ROWS - since(KICKS_B, m)[1] * 22, 1.6)
    i, snare = since(SNARES, m)
    s = math.exp(-snare / .2)
    full = full * (1 - .8 * min(1, 1.3 * s)) * (1 + .8 * hit(KICKS, m, .25))
    inside = (LED_U[None] > x.min(0)[:, None]) & (LED_U[None] < x.max(0)[:, None])
    c += (inside * ((ROWS % 2 == i % 2) * s)[:, None])[..., None] * ORCHID
    for n in range(strands):
        g = np.exp(-((LED_U[None] - x[n][:, None]) / (.06 + .13 * near[n][:, None])) ** 2)
        light = full * (.14 + near[n] ** 2)[:, None]
        c += (g * light)[..., None] * (TEAL if n % 2 == 0 else INDIGO) + (g * full * push[:, None] * .7)[..., None] * ICE
    return x


def the_helix(q, m, r, strands=2):
    """No bass now, only the kick: the eye has come apart into two strands that wind around each other over the
    crowd, a turn every two bars. Lead notes chase each other round the triangle. Halfway it doubles.
    The cool one of the drops: not a spark of coral in it, the snare is orchid."""
    b = q.beat
    turn = TAU * (b - .7 * math.sin(TAU * b) / TAU) / (8 if strands == 2 else -8)
    x = _helix(r.ceiling, m, turn, .9 * float(ease(b, -.2, 1.2)), strands)
    i, ago = since(LEADS_B, m)
    if i >= 0:                                           # the lead: one bright knot on the first strand
        row = (i * 3) % 8
        dots(r.ceiling, [x[i % strands][row]], [row], (math.exp(-ago / .2) * ICE * 1.2)[None], .09)
    k, a, v = m.recent("lead", 1.2)
    k, a = k[v > .45], a[v > .45]
    way = np.where(k % 2, 1, -1)
    runners(r.triangle, (k % 3) / 3 + way * a * .45, np.exp(-a / .5)[:, None] * ICE, .012, .06, way)
    r.triangle += (bump(1 - SIDE_MID, .28) * hit(KICKS, m, .2))[:, None] * TEAL * 1.2              # corners: kick
    r.triangle += (bump(SIDE_MID, .3) * hit(SNARES, m, .17))[:, None] * ORCHID                         # sides: snare
    h = r.heads
    n = np.arange(8)
    h.az[BOOTH] = np.linspace(-20, 20, 8) + 38 * np.sin(turn + n * .8)
    if strands == 2:                                     # from where they were
        h.az[BOOTH] += (np.linspace(-64, 64, 8) - h.az[BOOTH]) * (1 - ease(b, .5, 5))
    h.dip[BOOTH] = 2.5
    h.dim[BOOTH] = (.04 + .5 * hit(KICKS, m, .08)) * (.5 + .5 * np.cos(turn + n * .8)) ** 1.5
    for j in n:
        h.color[j] = "cyan" if j % 2 else "blue"
    shelf(h, (2.2, .7, -.7, -2.2), hit(SNARES, m, .2), "white")
    r.strobe = _fill(m)
    if b < 1 and strands == 2:
        _slam(q, r, ICE, .7)


def it_tears(q, m, r):
    """109.33 s: snares in triplets. The helix stands still and each hit tears one row out of it."""
    i, ago = since(ROLL[42], m)
    c = np.zeros_like(r.ceiling)
    _helix(c, m, 1.2, .9, 4)
    keep = np.ones(8)
    keep[np.array((3, 4, 2, 5, 1, 6, 0, 7))[:max(0, i + 1)]] = 0
    r.ceiling += c * keep[:, None, None]
    if i >= 0:
        x = math.exp(-ago / .14)
        r.ceiling[(3, 4, 2, 5, 1, 6, 0, 7)[min(i, 7)]] += x * CORAL
        _side(r.triangle, i, _step(ago), CORAL)
    fan(r.heads, 60)
    r.heads.paint(BOOTH, "orange")
    if i >= 0:
        r.heads.dim[[i % 4, 7 - i % 4]] = math.exp(-ago / .2)


def one_line(q, m, r):
    """112.0 s: the last kick. All that was wound up is one straight line over the heads, and it goes out from
    the booth to the back. Then black: almost two seconds of nothing, on purpose."""
    k = math.exp(-q.beat / .5)
    r.ceiling += k * .5 * INDIGO
    left = 1 - ease(q.beat - ROWS * .45, .6, 2.2)
    r.ceiling += (bump(LED_U, .02 + .5 * math.exp(-q.beat / .35))[None] * left[:, None])[..., None] * (TEAL + (ICE - TEAL) * k)
    r.triangle += (bump(TIP, .02 + k) * (1 - ease(q.beat, .5, 3)))[:, None] * TEAL
    fan(r.heads, 60)
    r.heads.paint(BOOTH, "cyan")
    r.heads.dim[BOOTH] = k


# ── 1:55 he writes ────────────────────────────────────────────────────────────────────────

def nothing(q, m, r):
    """The room holds its breath. One light on the floor comes back very slowly."""
    pool(r.heads, .3 * float(ease(m.pos, 116.4, 118.4)))


def _sky(c, k, ago, full=1.0):
    dots(c, HOME_U[k], HOME_R[k], full * (CORAL * np.exp(-ago / .18)[:, None] * .8 + TEAL * .16 + INDIGO * .1), .016 + .03 * np.exp(-ago / .15))


def he_writes(q, m, r):
    """No music at all. He speaks for twenty seconds and writes the triangle with it, a stroke for each syllable,
    once round from the tip to the tip. Over the crowd each word leaves one faint star that stays."""
    n, ago = since(WRITTEN, m)
    pen = (n + ease(ago, 0, .12)) / len(WRITTEN)
    way = (TRI_RING - TIP_AT) % 1
    r.triangle += ((way < pen) * (.10 + .25 * np.exp(-(pen - way) / .12)))[:, None] * (TEAL * .8 + INDIGO * .3)
    x = m.hit("vocal", .22)
    r.triangle += (bump((way - pen + .5) % 1 - .5, .008 + .014 * x) * (.3 + .7 * x))[:, None] * CORAL
    first = int(np.searchsorted(VOICE, WRITTEN[0]))
    k = np.arange(first, first + n + 1)
    _sky(r.ceiling, k, m.pos - VOICE[k])
    pool(r.heads, .3)


# ── 2:19 build 2: mirrors ─────────────────────────────────────────────────────────────────

def mirrors(q, m, r):
    """The bass returns and the finished triangle pours out over the ceiling. The loops from before come back
    changed: whatever he says now happens in all four corners at once."""
    pour = math.exp(-q.beat / 2.5)
    s = swell(m)
    r.ceiling += night(m, .1) + (.5 * s * bump(FOLD[4] - .2, .5))[..., None] * INDIGO
    r.ceiling += (bump(V - .05 - q.beat * .3, .25) * pour)[..., None] * TEAL * .8
    c = np.zeros_like(r.ceiling)
    k, ago, v = m.recent("vocal", 3)
    u, row = np.abs(HOME_U[k]) * .85 + .08, HOME_R[k] % 4
    for n in range(3):
        a = ago - n * .5
        on = a >= 0
        dots(c, np.abs(u[on] - .12 * n), row[on], .6 ** n * cool(a[on], .6), .02 + .04 * np.exp(-a[on] / .15))
    k0 = np.arange(int(np.searchsorted(VOICE, WRITTEN[0])), int(np.searchsorted(VOICE, WRITTEN[-1])) + 1)
    if pour > .02:
        _sky(r.ceiling, k0, np.full(len(k0), 9.0), pour)
    r.ceiling += mirrored(c)
    r.triangle += (.08 + .8 * pour) * TEAL + (.3 * s) * INDIGO
    _orbit(r, m, 3)
    voice(r, m, .1)
    sway(r.heads, m, .35)


def halls_of_mirrors(q, m, r):
    """The links are back too, folded: a lattice of thoughts, one signal running through each corner of it."""
    r.ceiling += night(m, .1) + (.4 * swell(m, .5) * bump(FOLD[2], .8))[..., None] * INDIGO
    c = np.zeros_like(r.ceiling)
    _chain(c, m, 5 + int(q.bar), 2, lambda k: (np.abs(HOME_U[k]) * .9 + .05, HOME_R[k] % 4))
    r.ceiling += mirrored(c)
    _orbit(r, m, 4)
    voice(r, m, .12)
    sway(r.heads, m, .35)


def _round_room(p):
    """A place on the way round the edge of the ceiling, 0..1, as (u, row)."""
    p = np.asarray(p) % 1 * 6                            # one across, two along, one across, two along
    u = np.interp(p, (0, 1, 3, 4, 6), (.96, -.96, -.96, .96, .96))
    return u, np.interp(p, (0, 1, 3, 4, 6), (0, 0, 7, 7, 0))


def _pursuit(r, count, laps, full=1.0):
    """Thoughts that chase each other round the ceiling, one of them coral, and the other way round the triangle."""
    n = np.arange(count)
    head = laps + n / count
    tail = np.arange(12)
    u, row = _round_room((head[:, None] - tail[None] * .011).ravel())
    col = np.where((n == 1)[:, None], CORAL, np.where((n % 3 == 2)[:, None], INDIGO * 1.3, TEAL * 1.2))
    dots(r.ceiling, u, row, full * (col[:, None] * np.exp(-tail / 4)[None, :, None]).reshape(-1, 3), .04)
    runners(r.triangle, TIP_AT - 2 * laps - n / count, full * col, .012, .06, -1)


def the_chase(q, m, r):
    """160.0 s: the tumble again, and with it one thought starts to run round the room. Then two. Four. Eight."""
    _tumble(r, m)
    b = q.bar
    r.ceiling += night(m, .08 + .02 * b)
    _pursuit(r, 2 ** min(3, int(b)), .25 * b + .09 * b * b)
    c = np.zeros_like(r.ceiling)
    _train(c, m, 3, .8, full=.8)
    r.ceiling += c + c[::-1, ::-1]
    voice(r, m, .12)


def _torrent(density, turns):
    """Every row a line of racing beads, neighbours in opposite directions."""
    way = np.where(ROWS % 2, 1, -1)[:, None]
    x = (U * (1.5 + (ROWS[:, None] * 2) % 3) * .5 + way * turns + ROWS[:, None] * .37)
    f = (x * (2 + density * 2)) % 1
    f = np.where(way > 0, 1 - f, f)                      # the tail behind each bead
    return np.exp(-f / (.10 + .12 * density)) * (.35 + .65 * density)


def the_roar(q, m, r):
    """The snare comes in, the lead ticks: every row fills with thoughts that race past each other."""
    b = q.bar
    i, ago, v = m.last("snare")
    x = v * math.exp(-ago / .1) * (ago < 1)
    r.ceiling += night(m, .1 + .06 * b, .25)
    r.ceiling += (.6 + 1.5 * q.u) * _torrent(.2 + .5 * q.u, .5 * b + .3 * b * b)[..., None] * (TEAL * (1 - .5 * x) + INDIGO * .5)
    dots(r.ceiling, [-.8 + .4 * (i * 2 % 5), .8 - .4 * (i * 2 % 5)], [i * 3 % 8, 7 - i * 3 % 8], np.full((2, 1), 1.3 * x) * CORAL, .2)
    _pursuit(r, 8, .25 * (b + 4) + .09 * (b + 4) ** 2, .7)
    k, ago, v = m.recent("lead", .4)
    for i, a, x in zip(k, ago, v):
        _side(r.triangle, i, .5 * x * math.exp(-a / .18), TEAL)
    voice(r, m, .12)
    x = 2.4 * (1 - q.u) + .3
    shelf(r.heads, (x + .15, x * .4, -x * .4, -x - .15), .3 + .4 * q.u)


def one_roaring_mind(q, m, r):
    """176.0 s: a full bar of sixteenths. The whole room at once: every hit in other rows, every beat in another
    colour, and all of it drawn into the middle."""
    r.strobe = True
    i, ago, v = m.last("snare")
    x, b = math.exp(-ago / .09), q.bar
    colour = (TEAL, VIOLET, CORAL, ICE)[min(3, int(q.beat))]
    room = bump(FOLD[1], 2.2 - 1.75 * float(ease(b, .35, 1)))
    c = .8 * _torrent(.7 + .3 * b, 5.8 + 2 * b + b * b)
    c[(np.arange(8) * 5 + i * 3) % 8 < 4] += 1.2 * x
    r.ceiling += (c * room)[..., None] * colour
    _side(r.triangle, i, .6 + .4 * x, colour)
    _side(r.triangle, i + 1, .2, colour)
    fan(r.heads, 60 - 50 * float(ease(b)), 3)
    r.heads.dim[[i * 3 % 8, (i * 3 + 4) % 8]] = x * (.3 + .7 * b)
    shelf(r.heads, (.45, .15, -.15, -.45), .8)


LAST_LINE = VOICE[(VOICE > 179.5) & (VOICE < 181.1)]


def wake_up(q, m, r):
    """178.66 s: one hit, and all of it is gone. One light on the floor. He says one short line, and with each of its
    five syllables the triangle opens its eyes further. 0.3 s of black. Then."""
    k = math.exp(-q.beat / .3)
    r.ceiling += (bump(FOLD[1], .3 + .5 * k) * k)[..., None] * ICE
    r.triangle += k * ICE * (1 - ease(q.beat, .3, 1.2))
    pool(r.heads, .45 * float(ease(q.beat, .6, 1.4)))
    n, ago = since(LAST_LINE, m)
    if n >= 0:
        reach = (n + ease(ago, 0, .08)) / len(LAST_LINE) * 1.02
        r.triangle += ((TIP < reach) * (.3 + .7 * math.exp(-ago / .2)))[:, None] * CORAL
        r.ceiling += (bump(V, .1 + .1 * n) * bump(U, .7) * .25 * math.exp(-ago / .25))[..., None] * CORAL
    if m.pos > 181.015:                                  # the gate
        r.ceiling[:], r.triangle[:], r.heads.dim[:] = 0, 0, 0


# ── 3:01 drop 2 ───────────────────────────────────────────────────────────────────────────

def weightless(q, m, r):
    """181.33 s, the biggest slam of the song, and then no drums for two bars. The whole ceiling hangs there,
    glowing, and the hook turns the eye by itself: nobody touches the ground until the snare on the last beat."""
    size, fresh = _tones(m)
    hang = math.exp(-q.beat / 3.2)
    r.ceiling += (.55 * hang * (1 - .5 * bump(FOLD[1] - size, .5)))[..., None] * INDIGO + .22 * hang * TEAL
    out = bump(FOLD[1] - q.beat * 1.1, .2) * math.exp(-q.beat / 1.2)          # the shock runs out to the walls
    r.ceiling += out[..., None] * ICE
    for n in range(3):                                   # the ring and two echoes of the sizes it had
        j = since(HOOK, m)[0] - n
        old = SIZES[int(round((HOOK[j] - T.bar1) / T.beat_s * 4)) % 16]
        r.ceiling += (bump(FOLD[1] - (size if n == 0 else old), .11) * (.35 + .65 * fresh) * (1, .3, .12)[n] * ease(q.beat, .8, 1.4))[..., None] * (ICE if n == 0 else TEAL)
    if q.beat > 1:
        i, ago = since(HOOK, m)
        _side(r.triangle, i, _step(ago), ICE)
        r.triangle += .12 * TEAL
    voice(r, m, 0, .2)
    s = hit(pick("snare", 70.6, 70.9), m, .2)
    r.ceiling += ((np.abs(U) > .75) * s)[..., None] * CORAL
    r.triangle += s * CORAL
    h = r.heads
    fan(h, 64 - 4 * q.beat, 1.5)
    h.paint(BOOTH, "white" if q.beat < 1.2 else "cyan")
    h.dim[BOOTH] = .5 * math.exp(-q.beat / .3)           # then dark: what hangs there is on the screen
    shelf(h, (2.3, .8, -.8, -2.3), .8 * hang)
    _slam(q, r, WHITE, 1.3)


def the_tunnel(q, m, r, fold=1, tight=.7):
    """The groove is back and the eye has become a tunnel: eye within eye from the middle to the walls, one a beat.
    It burns violet now; the snare is what lies between the rings. Every bar the room is folded once more and opened again."""
    d = FOLD[fold]
    b = m.beat - .6 * math.sin(TAU * m.beat) / TAU       # rings hurry between the beats and stand on them
    size, fresh = _tones(m)
    k, s, w = hit(KICKS, m, .22), hit(SNARES, m, .17), m.hit("wub", .35)
    wave = .5 + .5 * np.cos(TAU * (d / tight - b))
    ring, duck = wave ** 2, 1 - .9 * min(1, 1.3 * s)
    r.ceiling += (ring * duck * (.28 + .72 * k + .1 * w))[..., None] * VIOLET + ((.10 + .2 * w) * duck * (1 - ring))[..., None] * INDIGO
    r.ceiling += (bump(d - size, .1 if fold == 1 else .16) * .5 * fresh * duck)[..., None] * ORCHID
    r.ceiling += ((1 - wave) ** 2 * s)[..., None] * CORAL
    lap = .5 + .5 * np.cos(TAU * (TIP * 2.5 - b))
    r.triangle += (lap ** 2 * duck * (.25 + .75 * k))[:, None] * VIOLET + (bump(TIP - size / 1.2, .05) * fresh * duck)[:, None] * ORCHID
    r.triangle += ((1 - lap) ** 2 * s)[:, None] * CORAL + (.12 + .3 * w) * duck * INDIGO
    _eye_heads(r.heads, m, 64)
    r.heads.paint(slice(2, 6), "magenta")
    r.heads.dim[BOOTH] *= .8
    r.strobe = _fill(m)


def it_stumbles(q, m, r):
    """197.33 s: half a bar of groove, then the beat trips over itself: a moment of black, then five rings fall out of the tunnel."""
    if m.pos < 198.8:
        return the_tunnel(q, m, r, 1)
    i, ago = since(pick("lead", 75.5, 76, least=.5), m)
    r.strobe, x = True, _step(ago)
    r.ceiling += (bump(FOLD[1] - (1.2 - .25 * i), .12) * x)[..., None] * (CORAL if i % 2 else ICE)
    _side(r.triangle, i, x, ICE)


def _half(ang, bend=0.0, edge=.16):
    """The room cut in two by a line through its middle at this angle: +1 on one side, -1 on the other, and how far
    the line is, in metres. bend winds the line into a spiral."""
    x, z = 1.65 * U, 3.3 * W
    a = ang + bend * np.hypot(x, z)
    off = x * np.cos(a) - z * np.sin(a)
    return np.tanh(off / edge), off


SPIN = np.cumsum((0,) + (1,) * 15 + (-1,) * 8 + (2, 2, 2, 2, 2, 3, 3, 3, 4))      # eighths of a turn: on, back, and then it lets go
HOOK_B = merge(pick("lead", 77, 85.6, least=.45), pick("wub", 77, 85.6, least=.45))


def the_room_turns(q, m, r):
    """202.75 s, late, and slower than anything before: 85 beats a minute. The last figure is the simplest there is:
    one half of the room is light, the other is not, and every heavy beat turns the whole of it by an eighth.
    On the kick the light half burns, on the snare the dark half answers in coral. Two bars each: in halves; in quarters;
    wound into a spiral, violet, turning back; and at last both halves burn, wall to wall, cold on the kick and hot on
    the snare, and it doesn't stop."""
    s = slow(m)
    i, f = min(32, max(0, int(s + 1e-3))), max(0.0, s - int(s + 1e-3))
    before = SPIN[max(0, i - 1)]
    ang = math.pi / 4 * float(before + (SPIN[i] - before) * ease(f, 0, .35 if i < 24 else .8))
    knock, snare, act = math.exp(-f / .3), i % 2 == 1, min(3, i // 8)
    fresh, bass = math.exp(-since(HOOK_B, m)[1] / .22), m.hit("wub", .3)
    side, line = _half(ang, .3 * float(ease(s, 16, 17.5) * (1 - ease(s, 23, 24))))
    if act == 1:
        cross, line2 = _half(ang + math.pi / 2)
        side, line = side * cross, np.minimum(np.abs(line), np.abs(line2))
    light, dark = np.clip(side, 0, 1), np.clip(-side, 0, 1)
    body = VIOLET * 1.25 if act == 2 else TEAL
    glow, answer = (.12 * (1 - knock), knock) if snare else (.25 + .75 * knock, 0.0)
    other = CORAL
    if act == 3:                                         # everything
        glow = answer = .45 + .55 * knock
        body, other = (VIOLET * 1.25, CORAL) if snare else (TEAL * 1.3, INDIGO * 1.2)
    c = r.ceiling
    c += (light * glow)[..., None] * body + (dark * answer)[..., None] * other
    c += ((light * .08 + dark * (.05 + .25 * bass)) * (1 - max(answer, snare * knock)))[..., None] * INDIGO
    c += (bump(line, .16) * (.3 + .6 * fresh))[..., None] * (ORCHID if act == 2 else ICE)
    # the triangle turns with it: the same light and dark, and the hook where they meet
    n = (1, 2, 2, 1)[act]
    w = np.tanh(3 * np.cos(n * (TAU * (TRI_RING - TIP_AT) - ang)))
    lit, not_ = np.clip(w, 0, 1), np.clip(-w, 0, 1)
    r.triangle += (lit * glow)[:, None] * body + (not_ * answer)[:, None] * other + (bump(w, .4) * .7 * fresh)[:, None] * ICE
    r.triangle += (not_ * (1 - answer) * (.12 + .4 * bass))[:, None] * INDIGO
    h, turn = r.heads, np.arange(8)
    fan(h, 62)
    h.paint(BOOTH, "magenta" if act == 2 else "cyan")
    h.paint([1, 3, 5, 7], "orange")
    h.dim[BOOTH] = ((turn - i) % 4 == 0) * math.exp(-f / .1) * (act < 3)
    x = 1.6 * math.sin(ang)
    shelf(h, (x + .25, x - .25, -x + .25, -x - .25), .7 * (i < 24))
    h.prism[MID] = True
    if s < 1.2:
        _slam(q, r, WHITE, .9)
    r.strobe = r.strobe or s > 28


def last_hit(q, m, r):
    """225.33 s: the slow clock strikes 33. White, and while it dies away it turns out that the light was
    made of single thoughts all along: they are still there."""
    x = math.exp(-q.beat / .55)
    tail = math.exp(-q.beat / 1.6) * (1 - float(ease(q.beat, 2, 3.9)))
    r.ceiling += x * WHITE + .35 * tail * INDIGO
    r.triangle += x * WHITE + .3 * tail * INDIGO
    r.strobe = q.beat < .8
    _stars(r, m, float(ease(q.beat, .5, 3)))
    fan(r.heads, 62)
    r.heads.dim[BOOTH] = x
    shelf(r.heads, (2.3, .7, -.7, -2.3), x, "white")


# ── 3:48 he puts them out ─────────────────────────────────────────────────────────────────

LEFT = _wander(3 * len(GOODBYE), np.random.default_rng(12))


def _stars(r, m, full=1.0):
    """The thoughts that are left. Each syllable puts three of them out: a last coral flare, and dark."""
    n = len(GOODBYE)
    end = np.tile(GOODBYE, 3)
    ago = m.pos - end
    live = ago < .9
    twinkle = .75 + .25 * np.sin(m.pos * 1.3 + np.arange(3 * n) * 2.4)
    light = np.where((ago < 0)[:, None], (twinkle * full)[:, None] * (TEAL * .5 + INDIGO * .3), np.exp(-np.maximum(ago, 0) / .18)[:, None] * CORAL)
    dots(r.ceiling, LEFT[0][live], LEFT[1][live], light[live], np.where(ago < 0, .02, .02 + .04 * np.exp(-np.maximum(ago, 0) / .1))[live])


def he_puts_them_out(q, m, r):
    """Only his voice. With every syllable there is less in the room, until nothing is left to think."""
    r.ceiling += night(m, .07 * (1 - q.u))
    _stars(r, m)
    voice(r, m, .1)
    pool(r.heads, .3 * float(ease(q.bar, 2, 6)))


def silence(q, m, r):
    """245.3 s: he has stopped. One light on the floor, one ember, eight seconds. Leave it alone."""
    pool(r.heads, .3)
    r.triangle += (bump(TIP, .014) * (.16 + .08 * math.sin(m.pos * 1.1)) + .10 * bump(TIP, .2) * m.hit("lead", .8))[:, None] * CORAL


def only_light(q, m, r):
    """The last swell, from nothing to everything: no dots, no lines, no figure for the first time tonight. Dawn over the booth.
    It ends as it began, and the last two notes are his ember, once more, and out."""
    up = float(ease(m.pos, 254, 264.2)) ** 1.6 * (1 - float(ease(m.pos, 264.8, 267.6)))
    sun = ease(m.pos, 257, 264) * np.clip(1.15 - 1.25 * V, 0, 1) ** 1.3
    r.ceiling += (up * .75) * (INDIGO * (1 - .75 * sun[..., None]) + TEAL * .10 * (1 - sun[..., None]) + CORAL * .95 * sun[..., None])
    r.triangle += up * .8 * (CORAL * .9 + INDIGO * .25)
    ember = .16 * (1 - float(ease(m.pos, 256, 260))) + .9 * m.hit("lead", .12) * (m.pos > 267)
    r.triangle += (bump(TIP, .016 + .05 * (m.pos > 267)) * ember)[:, None] * CORAL
    for j, x in enumerate((1.0, .4, -.4, -1.0)):         # and the one light on the floor is four
        pool(r.heads, .3 * (1 - up) * (j == 1) * (m.pos < 266.7) + .5 * up * float(ease(m.pos, 258 + j, 262 + j)), 8 + j, x * .9, 5.6 + .5 * (j % 2))


SCENES = [
    (1, one_light),                                      # 0:00  he speaks, nothing else
    (3, first_thoughts),                                 # 0:05  pad
    (7, first_synapses),
    (11, loops),                                         # 0:27  sub
    (14, nobody_speaks),
    (15, loops),
    (19, the_net),                                       # 0:48  build 1
    (23, multiply),
    (26, last_roll),
    (26.5, nothing_but_him),
    (27, partial(the_eye, first=True)),                  # 1:09  DROP 1
    (29, partial(the_eye, fold=2)),
    (31, partial(the_eye, fold=4)),
    (32, bass_alone),
    (33, lead_answers),
    (34, he_cuts_in),
    (35, the_helix),                                     # 1:31  DROP 1b
    (39, partial(the_helix, strands=4)),
    (42, it_tears),
    (43, one_line),
    (44, nothing),                                       # 1:55  breakdown
    (45.25, he_writes),
    (53, mirrors),                                       # 2:19  the music returns
    (57, halls_of_mirrors),
    (61, the_chase),                                     # 2:40  build 2
    (65, the_roar),
    (67, one_roaring_mind),
    (68, wake_up),
    (69, weightless),                                    # 3:01  DROP 2
    (71, the_tunnel),
    (72, partial(the_tunnel, fold=2)),
    (73, the_tunnel),
    (74, partial(the_tunnel, fold=4)),
    (75, it_stumbles),
    (76, partial(he_cuts_in, bar=76, mirror=True)),
    (at(202.72), the_room_turns),                        # 3:23  DROP 2b, at its own 85 bpm
    (at(225.325), last_hit),
    (at(227.95), he_puts_them_out),                      # 3:48  outro
    (93, silence),                                       # 4:05
    (96, only_light),                                    # 4:13
]


# ── the LED screen over the booth: its pictures are in overthinker_screen.py ──────────────
SCREEN = True


def with_screen(scene):
    def both(q, m, r):
        if len(r.want) > ("screen" in r.want):
            scene(q, m, r)
        if "screen" in r.want:
            from .overthinker_screen import draw
            draw(scene, q, m, r)
    return both


SCENES = [(bar, with_screen(scene)) for bar, scene in SCENES]
