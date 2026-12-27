"""The LED screen of "Overthinker": a thought looking at itself.

One point of light. When it moves it leaves a line, the line curls back and closes, and the closed line is a screen: what
happens on it happens on a smaller one inside it too, one beat later, and on the one inside that. Five of them, so what he
says on the first has arrived in the last after a bar (LATE, SMALLER). The mirrors and the falling are the same thing seen
from other places: folded, and from the inside.
In the drops the delay is gone. All copies agree and are one figure:

    drop 1   a line that opens to a loop with every note of the hook; then three, then five of them
    drop 1b  the loop wound up: a double helix, from the side
    drop 2   loops that hang and turn in space round one point; then a tunnel out of loops, each as high as the hook was when it was born
    drop 2b  half light, half dark: the copies turn one after the other like the tumblers of a lock, and fall in line

Then everything he says puts out a piece of a loop, from the outermost to the innermost, until one point is left. No words.

The colours, the clock and the notes are the show's own: coral is what is said now, teal what was, indigo what is long ago.
Lengths are pixels, x from the middle, y up, as in choreo/screen.py.
"""
from __future__ import annotations

import math

import numpy as np

from .. import screen as S
from ..colors import WHITE
from . import overthinker as show
from .overthinker import (BASS_RUN, CORAL, GOODBYE, HOME_R, HOME_U, HOOK, HOOK_B, ICE, INDIGO, KICKS, KICKS_B, LAST_LINE, LEAD_RUN, LEADS_B, ORCHID, ROLL,
                          SIZES, SNARES, SPIN, TAU, TEAL, VIOLET, VOICE, T, bump, ease, hit, pick, since, slow, swell)

X, Y, W, H = S.X, S.Y, S.W, S.H
SMALLER, LATE = .57, T.beat_s                             # each screen in the screen: this much smaller, that much later
A, B = 248.0, 28.5                                       # half the width and height of the outermost loop
COLOURS = dict(coral=CORAL, teal=TEAL, indigo=INDIGO, violet=VIOLET, ice=ICE, orchid=ORCHID, white=WHITE * np.ones(3, np.float32))


class Ink:
    """Collects masks by colour and mixes them once."""

    def __init__(self):
        self.m = {}

    def put(self, colour, mask):
        have = self.m.get(colour)
        self.m[colour] = np.array(S.full(mask)) if have is None else have + mask

    def at(self, colour, where, mask):
        """The same for a part of the screen."""
        if colour not in self.m:
            self.m[colour] = np.zeros((H, W), np.float32)
        self.m[colour][where] += mask

    def cut(self, mask):
        """Takes away what is there: for light that replaces and does not mix."""
        for k in self.m:
            self.m[k] = self.m[k] * (1 - mask)

    def light(self):
        if not self.m:
            return S.dark()
        out = np.stack([v.ravel() for v in self.m.values()], 1) @ np.stack([COLOURS[k] for k in self.m])
        peak = np.maximum(out.max(1, keepdims=True), 1)
        return (out / peak).reshape(H, W, 3)


# ── the loop ──────────────────────────────────────────────────────────────────────────────

def loop(a, b, x=X, y=Y):
    """How far every pixel is from a loop, a long and b high from the middle, negative inside. b small: a line."""
    c = max(0.0, a - b)
    return np.sqrt(np.maximum(np.abs(x) - c, 0) ** 2 + y * y) - b


def ring(d, w):
    return np.clip(.5 + w / 2 - np.abs(d), 0, 1)


def inside(d):
    return np.clip(.5 - d, 0, 1)


def around(a, b, more):
    """The part of the screen a loop needs: small ones cost little."""
    i, j = min(W // 2, int(a + more) + 2), min(H // 2, int(b + more) + 2)
    return slice(H // 2 - j, H // 2 + j), slice(W // 2 - i, W // 2 + i)


def draw_loop(ink, a, b, w, **light):
    """One loop, w wide: colour = how much."""
    at_ = around(a, b, w / 2)
    x = ring(loop(a, b, X[:, at_[1]], Y[at_[0]]), w)
    for colour, much in light.items():
        if much > .01:
            ink.at(colour, at_, x * np.float32(much))


def point(ink, colour, x, y, r, light=1.0):
    i, j, n = int(x + W / 2), int(H / 2 - y), int(r) + 3
    at_ = slice(max(0, j - n), max(0, j + n)), slice(max(0, i - n), max(0, i + n))
    ink.at(colour, at_, light * np.clip(r + .5 - np.sqrt((X[:, at_[1]] - x) ** 2 + (Y[at_[0]] - y) ** 2), 0, 1))


def struck(ago):
    """The colours of a thought that old: (coral, teal, indigo). They take over from one another and hardly mix."""
    ago = np.asarray(ago, np.float32)
    c, i = 1 - ease(ago, .2, .32), ease(ago, .7, 1.7)
    return c, (1 - c) * (1 - i) * .95, i * np.exp(-np.maximum(ago - 1, 0) / 1.4)


def _round(a, b, at_):
    """Where on the loop these pixels are, 0..1, clockwise from the middle of its upper side."""
    x, y, c, arc = X[0][at_[1]], Y[:, 0][at_[0]], max(0.0, a - b), math.pi * b
    p = np.where(np.abs(x) <= c, np.where(y > 0, x, 2 * c + arc - x), np.where(x > 0, c + b * np.arctan2(x - c, y), 3 * c + arc + b * np.arctan2(-x - c, -y)))
    return p / (4 * c + 2 * arc) % 1


GRID = np.arange(1024, dtype=np.float32) / 1024


def run(ink, a, b, w, heads, way=1, tail=.05, light=None, full=1.0, bulge=1.0):
    """The loop a, b as a road, w wide, and lights that run on it with a tail. heads: where they are, 0..1 round it; way: +1 or -1 for
    each; light: {colour: how much, for each of them}."""
    heads = np.atleast_1d(heads).astype(np.float32)
    if not len(heads):
        return
    thick = 3.2 * bulge * min(1.0, b / 14)
    rows, cols = around(a, b, w / 2 + thick)
    d = loop(a, b, X[:, cols], Y[rows])
    at_ = np.nonzero(np.abs(d) < w / 2 + thick + 1)
    near = np.abs(d[at_])
    at_ = at_[0] + rows.start, at_[1] + cols.start
    if not len(at_[0]):
        return
    dist, whole = near, 4 * max(0.0, a - b) + TAU * b
    p = (_round(a, b, at_) * 1024).astype(np.int32) & 1023
    way = np.broadcast_to(way, heads.shape)[:, None]
    behind = (way * (heads[:, None] - GRID[None]) + .5) % 1 - .5
    shape = np.where(behind > 0, np.exp(-behind / tail) * np.clip((.5 - behind) * 8, 0, 1), 0)
    r = w / 2 + thick
    front = np.sqrt(np.clip(1 - np.clip(1 - behind * whole / r, 0, None) ** 2, 0, 1))                       # a round head
    wide = ((w / 2 + thick * np.exp(-np.maximum(behind, 0) / tail * 1.6)) * front * (shape > .02)).max(0)
    on = np.clip(.5 + wide[p] - dist, 0, 1) * full
    amount = sum(np.broadcast_to(v, heads.shape) for v in light.values()).astype(np.float32)
    under = on * np.minimum(1, (shape * amount[:, None]).max(0) * 1.5)[p]
    for v in ink.m.values():                                 # it covers the road
        v[at_] *= 1 - under
    first = (shape * amount[:, None]).argmax(0)              # where two are at the same place, the brighter one has it
    mine = shape[first, np.arange(1024)]
    for colour, much in light.items():
        lane = mine * np.broadcast_to(much, heads.shape)[first]
        if lane.max() > .02:
            ink.at(colour, at_, on * lane[p])


def beads(ink, a, b, m, w, bars=1.0, full=1.0, after=0.0):
    """What he said goes round this loop and is back exactly one bar later."""
    k, ago, _ = m.recent("vocal", min(bars * T.bar_s, max(0.0, m.pos - after)))
    c = 1 - ease(ago, .3, .42)
    i = ease(ago, .9, 2.2)
    way = np.where(k % 2, 1, -1)
    end = 1 - .85 * ease(ago, .5, 2.4)
    run(ink, a, b, w, way * ago / T.bar_s, way, .035 + .02 * (ago.mean() if len(ago) else 0), dict(coral=c, teal=(1 - c) * end, ice=.35 * (1 - c) * (1 - i)), full)


# ── 0:00 one light ────────────────────────────────────────────────────────────────────────

def one_light(q, m, ink):
    """One point. It breathes with him, as the ember over it does."""
    up = float(ease(m.pos, .1, 3))
    talk = .5 + .5 * math.sin(m.pos * 5.1) * math.sin(m.pos * 2.3)
    point(ink, "coral", 0, 0, 4 + 2 * talk, up * (.45 + .4 * talk))


def place(k):
    """Where a thought is on the screen: under the same thought on the ceiling."""
    return HOME_U[k] * 226, (3.5 - HOME_R[k]) * 5.6


def first_thoughts(q, m, ink):
    """Every syllable moves it. For a moment one still sees where it was."""
    k, ago, _ = m.recent("vocal", 2.2)
    for k, a in zip(k, ago):
        for colour, x in zip(("coral", "teal", "indigo"), struck(a)):
            if x > .03:
                point(ink, colour, *_p[k], 5.5 + 7 * math.exp(-a / .09) - 2 * float(ease(a, .5, 2.2)), x)
    first = VOICE[VOICE > T.time(3)][0]
    if m.pos < first:
        point(ink, "coral", 0, 0, 5, .5)


# the way through all the thoughts, a smooth curve
_n = np.arange(len(HOME_U))
_p = np.stack([place(_n)[0], np.where(_n % 2, 1, -1) * (12 + 11 * S.dice(3, len(_n)))], 1)      # a thought up, a thought down
_v = np.zeros_like(_p)
_v[1:-1, 0] = np.clip((_p[2:, 0] - _p[:-2, 0]) * .5, -130, 130)
_v[1:-1, 0] += np.where(np.abs(_v[1:-1, 0]) < 60, np.where(_v[1:-1, 0] < 0, -60, 60), 0)            # it never stops at a corner, it goes round it


def _curve(k, u):
    """Between thought k-1 and thought k."""
    u = u[:, None]
    a, b, va, vb = _p[k - 1], _p[k], _v[k - 1], _v[k]
    return (2 * u ** 3 - 3 * u ** 2 + 1) * a + (u ** 3 - 2 * u ** 2 + u) * va + (3 * u ** 2 - 2 * u ** 3) * b + (u ** 3 - u ** 2) * vb


def thread(ink, m, since_=0.0, life=1.6, size=2.2, full=1.0):
    """The point draws a line from thought to thought, and the line forgets."""
    k, ago, _ = m.recent("vocal", 2.4 * life)
    keep = (k > 0) & (m.pos - ago >= since_)
    k, ago = k[keep], ago[keep]
    if not len(k):
        return
    xy, old = [], []
    for j, a in zip(k, ago):
        n = max(8, int(np.hypot(*(_p[j] - _p[j - 1])) / 1.05))
        u = np.linspace(0, 1, n, endpoint=False)
        u = u[u <= float(S.snap(a / .16, 2))]
        xy.append(_curve(j, u))
        old.append(np.full(len(u), a) + (1 - u) * .22)
    xy, old = np.concatenate(xy), np.concatenate(old)
    c, t, i = struck(old)
    thin = size * (1 - .35 * ease(old, .4, 2.4 * life))
    fade = np.clip((2.4 * life - old) / (.9 * life), 0, 1)
    for colour, x in (("coral", c), ("teal", t), ("indigo", i)):
        ink.put(colour, np.minimum(S.dots(xy[:, 0], xy[:, 1], x * fade * full * .5, thin), 1.0))
    head = _curve(k[-1], np.array([float(S.snap(ago[-1] / .16, 2))]))[0]
    x = math.exp(-ago[-1] / .5)
    point(ink, "coral", *head, 5 + 5 * math.exp(-ago[-1] / .09), (.35 + .65 * x) * full)


def first_synapses(q, m, ink):
    """The point leaves a line."""
    thread(ink, m, T.time(6.9), 1.0 + .5 * q.u)


# ── 0:27 loops ────────────────────────────────────────────────────────────────────────────

def nest(ink, m, levels, z=0.0, glow=.5):
    """The screens in the screen, each a beat later than the one around it. z: how far we have fallen in."""
    n0 = int(math.floor(z)) - 1
    for n in range(max(0, n0) if z else 0, int(math.floor(z)) + levels):
        s = SMALLER ** (n - z)
        if s > 5 or s * B < 2.4:
            continue
        then = T.at(m.pos - max(0.0, n - z) * LATE)
        edge = float(ease(n - z, levels, levels - 1)) if z else 1.0
        w = max(2.6, min(9.0, 5 * s))
        draw_loop(ink, A * s, B * s, w, indigo=glow * edge)
        beads(ink, A * s, B * s, then, w, 1, edge)


def loops(q, m, ink):
    """27 s, the sub: the line grows along the lower side, curls round both ends and closes above, one bar later: a loop.
    What he says goes round it. From 37 s on there is a smaller one in it, which is a beat late, and in that one more."""
    s = swell(m)
    if q.bars > 3.5 or q.bar >= 1:
        levels = 1 if q.bars < 3.5 else 2 + int(min(3, q.bar))
        nest(ink, m, levels, glow=.35 + .5 * s)
        return
    if q.beat < 2:                                       # what he wrote before has time to go
        thread(ink, m, T.time(6.9), 1.5, full=1 - float(ease(q.beat, 0, 2)))
    grown = float(ease(q.bar, 0, 1))
    d = loop(A, B)
    c = A - B
    way = np.where(Y < 0, np.minimum(np.abs(X), c), 2 * c + math.pi * B - np.minimum(np.abs(X), c))
    way = np.where(np.abs(X) > c, c + B * (math.pi / 2 + np.arctan2(Y, np.maximum(np.abs(X) - c, 1e-3))), way)
    end = grown * (2 * c + math.pi * B)
    ink.put("indigo", ring(d, 5) * np.clip(end - way, 0, 1) * (.35 + .5 * s))
    ink.put("teal", ring(d, 5) * np.clip(end - way, 0, 1) * np.exp(-np.maximum(end - way, 0) / 60) * (1 - grown) ** .5)
    beads(ink, A, B, m, 5, 1, 1.0, 28.4)


def nobody_speaks(q, m, ink):
    """34.67 s: he says nothing, and it is said again: the loop inside repeats the last bar, in violet."""
    ink.put("indigo", ring(loop(A, B), 5) * .3)
    a, b = A * SMALLER, B * SMALLER
    ink.put("violet", ring(loop(a, b), 4) * .8)
    then = T.at(m.pos - T.bar_s)
    k, ago, _ = then.recent("vocal", T.bar_s)
    way = np.where(k % 2, 1, -1)
    run(ink, a, b, 4, -way * ago / T.bar_s, -way, .06, dict(orchid=1 - .6 * ago / T.bar_s))


# ── 0:48 build 1 ──────────────────────────────────────────────────────────────────────────

def _fall(bar, start, speed=.5):
    """How many screens deep we have fallen: twice as fast every bar."""
    return speed * (2 ** (bar - start) - 1) if bar > start else 0.0


def _bands(ink, z, levels, light, m):
    """What lies between one loop and the next, lit."""
    for n in range(max(0, int(math.floor(z)) - 1), int(math.floor(z)) + levels):
        s, t = SMALLER ** (n - z), SMALLER ** (n + 1 - z)
        for colour, x in light(T.at(m.pos - max(0.0, n - z) * LATE), n):
            if x > .03:
                at_ = around(A * s, B * s, 0)
                xy = X[:, at_[1]], Y[at_[0]]
                ink.at(colour, at_, inside(loop(A * s, B * s, *xy)) * (1 - inside(loop(A * t, B * t, *xy))) * x)


def the_net(q, m, ink):
    """Five screens in each other. A soft drum lights the first, a beat later the second, and it is still on its way when
    the next one falls. In the last bars the whole of it begins to come nearer."""
    z = _fall(m.bar, 21, .22)
    _bands(ink, z, 5, lambda t, n: (("violet", .75 * t.last("kick")[2] * float(ease(t.hit("kick", .3) / max(.01, t.last("kick")[2]), .02, 1))),), m)
    nest(ink, m, 5, z, glow=.5)


def multiply(q, m, ink):
    """We fall in, twice as fast every bar. On the loops run two thoughts, four, eight, sixteen; the snares are coral."""
    z, b = _fall(m.bar, 21, .22), q.bar
    snare, lead = float(ease(m.hit("snare", .12), .2, .5)), m.hit("lead", .10)
    for n in range(max(0, int(z) - 1), int(z) + 5):
        s = SMALLER ** (n - z)
        if s * B > 60:
            continue
        w, edge = max(2.6, min(10.0, 5 * s)), float(ease(n - z, 5, 4))
        hot = snare * (n % 2 == m.last("snare")[0] % 2)
        draw_loop(ink, A * s, B * s, w + 3 * hot, indigo=(.6 + .3 * lead) * edge * (1 - hot), coral=hot * edge)
        count = 2 ** min(4, 1 + int(b))
        way = 1 if n % 2 else -1
        run(ink, A * s, B * s, w, way * (.5 * b + .2 * b * b) + np.arange(count) / count, way, .32 / count, dict(teal=.9, ice=.4), edge * (1 - .8 * hot))


NINE = pick("snare", 26, 26.7)


def last_roll(q, m, ink):
    """Nine snares, and each pulls all the screens closer into the one point they came from."""
    n, ago = since(NINE, m)
    close = float((n + ease(ago, 0, .07)) / 9)
    s = (1 - close) ** 1.25
    flash = math.exp(-ago / .07)
    for j in range(5):
        k = s * (1 - .17 * j)
        if k * A > 8:
            d = loop(k * A, max(2.0, k * B))
            ink.put("teal", ring(d, 4) * .8 * (1 - flash))
            ink.put("coral", ring(d, 4) * flash)
    point(ink, "ice", 0, 0, 3 + 5 * close, close)


def nothing_but_him(q, m, ink):
    """The point. Three syllables. Nothing."""
    x = math.exp(-q.beat / .5)
    if m.pos < 68.4:
        point(ink, "ice", 0, 0, 3 + 7 * x, x)
    elif m.pos < 69.27:
        h = m.hit("vocal", .2)
        point(ink, "coral", 0, 0, 4 + 8 * h, (.35 + .65 * h) * (1 - float(ease(m.pos, 69.2, 69.27))))


# ── 1:09 drop 1: all of them agree ────────────────────────────────────────────────────────

FOLDED = {1: (X, A + 2), 2: ((X + 256) % (W / 3) - W / 6, 81.0), 4: ((X + 256) % (W / 5) - W / 10, 47.0)}      # where the room folds in two and four, here are three and five: two look like eyes


def nested(a, b, x=X, y=Y):
    """All loops of this shape round the middle as one field: 1 on the loop a, b itself, .5 on the one half as large. The lines of
    it lie close together above and below and far apart at the ends, as in a corridor."""
    x, y = np.abs(x), np.abs(y)
    if a < b:
        a, b, x, y = b, a, y, x
    c, r = a - b, x * x + y * y
    end = r / np.maximum(c * x + np.sqrt(np.maximum(0, b * b * r - c * c * y * y)), 1e-3)
    return np.where(b * x <= c * y, y / b, end)


def slam(ink, q, beats=1.0):
    ink.put("white", math.exp(-q.beat / (.2 * beats)))


def _open(size):
    """The hook as how far the loop is open, 0..1; shut, it is a line."""
    return float(np.clip((size - .36) / .74, 0, 1))


def the_eye(q, m, ink, fold=1, first=False):
    """A line, upright, that opens to a loop as wide as the screen and shuts again with every note of the hook. All its copies do the same at
    once, one inside the other, and each kick pushes them out by one and fills them with light. At the snare it is black,
    and all around it is coral."""
    size, fresh = show._tones(m)
    x, most = FOLDED[fold]
    wide = _open(size) * (1 - .4 * float(ease(since(HOOK, m)[1], .3, 2)))                                     # a long note slowly lets go
    a, b = 5 + (most - 5) * wide ** 1.15, 30.0
    k, s = hit(KICKS, m, .2), max(0.0, hit(SNARES, m, .14) * 1.12 - .12)
    duck = 1 - min(1, s * 1.5)
    d = loop(a, b, x) if a >= b else loop(b, a, Y, x)
    in_, deep = inside(d), np.minimum(nested(a, b, x), 1)
    i, ago = since(KICKS, m)
    f = (deep * 4 - i - float(S.snap(ago / .45, 3))) % 1     # 1 at the outer edge of each, falling to 0 toward the next one inside
    step = f ** 1.6 * np.clip((1 - f) * 8, 0, 1)
    ink.put("teal", in_ * duck * step * (.5 + .7 * k))
    ink.put("indigo", in_ * duck * (1 - step) * (.10 + .3 * m.hit("wub", .4) + .5 * k))
    lid = np.clip(3.2 - np.abs(d + 2.5), 0, 1)
    ink.cut(lid)
    ink.put("ice", lid * duck * (.5 + .5 * fresh))
    ink.put("coral", (1 - in_) * s)
    if first:
        slam(ink, q)


def _steps(ink, i, x, edges, colour):
    """A run: one loop for each note, and the last three are still there."""
    for j in range(4):
        if i - j < 0:
            break
        a, b = edges(i - j)
        ink.put(colour if j == 0 else "indigo", ring(loop(a, b), 6 if j == 0 else 3) * (x if j == 0 else .7 * .6 ** j))


def bass_alone(q, m, ink):
    """82.67 s: nine notes of bass, and the loop closes in nine steps to a line, and the line to a point."""
    i, ago = since(BASS_RUN, m)
    k = hit(KICKS, m, .2) * (q.beat < .9)
    if i < 0:
        ink.put("ice", ring(loop(A, B), 6) * k)
        return
    n = len(BASS_RUN) - 1
    _steps(ink, i, show._step(ago), lambda j: (A * (1 - (j / n) ** 2) + 7, max(2.5, B * (1 - j / (n - 1.0))) if j < n - 1 else 3 + 4 * (j == n)), "teal")


def lead_answers(q, m, ink):
    """85.33 s: the lead opens it again from the point, in coral."""
    if q.beat < 1.45:
        return the_eye(q, m, ink)
    i, ago = since(LEAD_RUN, m)
    if i >= 0:
        n = len(LEAD_RUN) - 1
        _steps(ink, i, show._step(ago), lambda j: (12 + (A - 12) * (j / n) ** 1.3, 8 + (B + 2 - 8) * j / n), "coral")


def he_cuts_in(q, m, ink, bar=34, mirror=False):
    """He speaks into the drop: only the point and its line. The second time in a mirror."""
    k = hit(KICKS, m, .12) * (q.beat < 1)
    if k > .02:
        ink.put("ice", ring(loop(A, B), 6) * k)
    thread(ink, m, T.time(bar), .7, 2.4)
    if mirror:
        for c, x in ink.m.items():
            ink.m[c] = np.minimum(1, x + x[:, ::-1])


# ── 1:31 drop 1b: the helix ───────────────────────────────────────────────────────────────

RUNGS = np.arange(-240, 241, 32.0)


def _helix(ink, m, turn, strands=2, waves=2.25, high=25.0, full=1.0):
    """Strands wound round the long axis of the screen, from the side; what is near is wide and bright and hides what is far."""
    x = X[0]
    s = hit(SNARES, m, .2)
    push = bump(np.abs(x) - since(KICKS_B, m)[1] * 1100, 46)
    full = full * (1 - .75 * min(1, 1.3 * s)) * (.62 + .38 * hit(KICKS_B, m, .25))
    ang = (turn + x[None] * TAU * waves / W + np.arange(strands)[:, None] * TAU / strands).astype(np.float32)
    y, near = high * np.sin(ang), .5 + .5 * np.cos(ang)
    slope = np.sqrt(1 + (high * TAU * waves / W * np.cos(ang)) ** 2)
    off = np.abs(Y[None] - y[:, None]) / slope[:, None]
    wide = (1.6 + 5.2 * near)[:, None]
    body, gap = np.clip(wide + .5 - off, 0, 1), np.clip(wide + 3.5 - off, 0, 1)
    see = [body[n] * np.prod([1 - gap[j] * (near[j] > near[n]) for j in range(strands) if j != n], 0) for n in range(strands)]
    free = 1 - gap.max(0)
    for g in RUNGS:                                      # what holds them together
        i = int(np.clip(g + W / 2, 0, W - 1))
        c = slice(max(0, i - 3), i + 4)
        for n in range(strands // 2):
            lo, hi = sorted((y[n, i], y[n + strands // 2, i]))
            bar = np.clip(3 - np.abs(X[:, c] - g), 0, 1) * np.clip(Y - lo, 0, 1) * np.clip(hi - Y, 0, 1) * free[:, c]
            for colour, v in (("indigo", .45 * full), ("orchid", s)):
                if v > .02:
                    ink.m.setdefault(colour, np.zeros((H, W), np.float32))[:, c] += bar * v
    for n in range(strands):
        light = see[n]
        ink.put("teal" if n % 2 == 0 else "indigo", light * full * (.16 + 1.0 * near[n] ** 1.5))
        ink.put("ice" if n % 2 == 0 else "orchid", light * full * (push * .8 * near[n]))
        if n % 2:
            ink.put("violet", light * full * .5 * near[n] ** 2)
    return y, near


def the_helix(q, m, ink, strands=2):
    """The loop is wound up: two strands round each other, over the whole width. The kick runs through them from the middle to
    the ends, the snare is what holds them together. The lead: a bright knot on a strand. From 101.3 s there are four, and back."""
    b = q.beat
    turn = TAU * (b - .7 * math.sin(TAU * b) / TAU) / (8 if strands == 2 else -8)
    wound = 2.25 if strands == 4 else .5 + 1.75 * float(ease(b, .1, 3.5))
    y, near = _helix(ink, m, turn, strands, wound)
    i, ago = since(LEADS_B, m)
    if i >= 0 and ago < .8:
        c = (i * 173 + 60) % 440 + 36
        n = int(near[:, c].argmax())
        point(ink, "ice", c - 255.5, y[n, c], 6 + 5 * math.exp(-ago / .08), math.exp(-ago / .22))
    if b < 1 and strands == 2:
        ink.put("ice", math.exp(-b / .14))


ORDER = (3, 4, 2, 5, 1, 6, 0, 7)


def it_tears(q, m, ink):
    """It stands still, and each snare tears a piece out, from the middle to the ends: it glows and falls."""
    i, ago = since(ROLL[42], m)
    _helix(ink, m, 1.2, 4)
    piece = np.max(list(ink.m.values()), 0)
    keep = np.ones(W, np.float32)
    for g in ORDER[:max(0, i + 1)]:
        keep[g * 64:g * 64 + 64] = 0
    ink.cut(1 - keep[None])
    if i >= 0 and ago < .4:
        g = slice(ORDER[min(i, 7)] * 64, ORDER[min(i, 7)] * 64 + 64)
        down = min(H - 1, int(420 * ago * ago + 20 * ago))
        ink.at("coral", (slice(down, H), g), np.minimum(1, piece[:H - down, g] * 2.2) * math.exp(-ago / .16))


def one_line(q, m, ink):
    """112 s: the last kick, and all of it is one straight line. It draws back into the point, and the point goes out."""
    k = math.exp(-q.beat / .25)
    a = 256 * (1 - float(ease(q.beat, .5, 2.0))) + 4
    x = 1 - float(ease(q.beat, 2.1, 2.7))
    d = loop(a, 2.5 + 26 * k)
    ink.put("ice", inside(d) * k)
    ink.put("teal", inside(d) * (1 - k) * x)


def nothing(q, m, ink):
    """Nothing."""


# ── 1:55 he writes ────────────────────────────────────────────────────────────────────────

class Hand:
    """Handwriting nobody can read: each syllable is one loop of the pen, tall ones and small ones; where he breathes the
    line runs on. Built for a stretch of the song, so that it always writes the same."""

    def __init__(self, a, b, seed):
        self.t = VOICE[(VOICE > a) & (VOICE < b)]
        n, r = len(self.t), np.random.default_rng(seed)
        gap = np.diff(self.t, prepend=self.t[0] - 1)
        self.tall = np.where(r.random(n) < .30, 1.0, .42 + .12 * r.random(n)) * np.where(r.random(n) < .12, -.75, 1)
        self.rest = np.where(gap > .42, 26.0, 0.0)       # the way to the next word
        self.step = np.where(np.abs(self.tall) > .6, 30.0, 26.0)
        self.x = np.r_[0, np.cumsum(self.rest + self.step)]
        u = np.linspace(0, 1, 56, endpoint=False)
        self.xy = []
        for k in range(n):
            turn = 10.5 * np.sin(TAU * u) * (1.15 if abs(self.tall[k]) > .6 else 1)
            loop_ = np.stack([self.x[k] + self.rest[k] + self.step[k] * u + turn, self.tall[k] * (1 - np.cos(TAU * u)) / 2], 1)
            if self.rest[k]:
                v = np.linspace(0, 1, 16, endpoint=False)
                loop_ = np.concatenate([np.stack([self.x[k] + self.rest[k] * v, .06 * np.sin(math.pi * v)], 1), loop_])
            self.xy.append(loop_)

    def ink(self, pos, seconds=99.0, speed=.17):
        """(x, height 0..1, age) of the line so far, newest last, and where the pen is."""
        a, b = np.searchsorted(self.t, (pos - seconds, pos), "right")
        if b == 0:
            return None
        out, age = [], []
        for k in range(min(a, b - 1), b):
            ago = pos - self.t[k]
            u = np.arange(len(self.xy[k])) / len(self.xy[k])
            on = u <= S.snap(ago / speed, 1.6)
            out.append(self.xy[k][on])
            age.append(ago - u[on] * speed)
        out = np.concatenate(out)
        return out[:, 0], out[:, 1], np.concatenate(age), out[-1]

    def pen(self, pos):
        k = int(np.searchsorted(self.t, pos, "right"))
        if k == 0:
            return 0.0
        return self.x[k - 1] + (self.x[k] - self.x[k - 1]) * S.snap((pos - self.t[k - 1]) / .3, 2)


SPEECH = Hand(118, 138.6, 5)


def he_writes(q, m, ink):
    """He speaks alone, and it is written down, a loop for every syllable. One can see that it is writing, and there is no word in it."""
    got = SPEECH.ink(m.pos, 7)
    if got is None:
        return
    x, y, age, tip = got
    cam = np.mean([SPEECH.pen(m.pos - .12 * j) for j in range(8)])
    left = min(-210.0, 120 - cam)
    base = -10.0
    px, py = x + left, base + y * 32
    c, gone = 1 - ease(age, .2, .6), ease(px, 40, -190)
    ink.put("coral", np.minimum(S.dots(px, py, c * .6, 2.3), 1))
    ink.put("teal", np.minimum(S.dots(px, py, (1 - c) * (1 - gone) * .45, 2.2), .9))
    ink.put("indigo", np.minimum(S.dots(px, py, (1 - c) * gone * np.clip((px + 256) / 40, 0, 1) * .5, 2.0), .8))
    h = m.hit("vocal", .22)
    point(ink, "coral", tip[0] + left, base + tip[1] * 32, 4 + 4 * h, .4 + .6 * h)


# ── 2:19 mirrors ──────────────────────────────────────────────────────────────────────────

TALK = Hand(141, 160, 8)


def _folded(m, high, s=1.0, wide=2.1):
    """The writing in four corners: it is born in the middle and runs out to both sides, over and under itself."""
    got = TALK.ink(m.pos, 6)
    if got is None:
        return None
    x, y, age, tip = got
    every = 1 if s > .5 else 2 if s > .3 else 3
    x, y, age = x[::every], y[::every], age[::every]
    pen = TALK.pen(m.pos)
    px, py = (6 + np.abs(pen - x)) * s, (1 + np.abs(y) * high) * s
    c, gone = 1 - ease(age, .15, .45), ease(age, .6, 2.6)
    size, more = max(1.1, wide * s ** .6), every * (1 + .3 * (1 - s))
    out = {}
    for colour, v in (("coral", c * .6), ("teal", (1 - c) * (1 - gone) * .6), ("indigo", (1 - c) * .7 * gone)):
        q = S.dots(px, py, v * more * np.clip((250 * s - px) / (60 * s), 0, 1), size)
        q = q + q[::-1]
        out[colour] = np.minimum(q + q[:, ::-1], 1)
    return out


def mirrors(q, m, ink):
    """138.66 s: the bass is back. What was written folds in the middle: whatever he says now happens on both sides, above and
    below, and runs away from itself. Every note of the bass opens it."""
    pour = math.exp(-q.beat / 1.6)
    s = swell(m)
    if pour > .02:                                       # the fold: the old line, pulled to both sides
        ink.put("teal", ring(Y, 4) * pour * np.clip((q.beat * 260 - np.abs(X)) / 10, 0, 1))
    got = _folded(m, 20 + 9 * s)
    for c, x in (got or {}).items():
        ink.put(c, x)
    ink.put("indigo", bump(np.abs(X) * .14 + np.abs(Y), 16) * .5 * s)


def halls_of_mirrors(q, m, ink):
    """Two mirrors that face each other: the picture is in the picture, a beat late each time."""
    s = swell(m, .5)
    for n in range(4):
        k = .56 ** n
        then = T.at(m.pos - n * LATE)
        d = loop(A * k, B * k)
        w = max(2.4, 4.5 * k)
        hole = np.clip(A * k * .56 + 3.5 - np.abs(X), 0, 1) if n < 3 else 0
        v = float(ease(then.hit("vocal", .2), .35, .6))
        draw_loop(ink, A * k, B * k, w, indigo=(.55 + .4 * s) * (1 - v), coral=v)
        for c, x in (_folded(then, 22, k) or {}).items():
            ink.put(c, x * (1 - hole) * inside(d + 3 * k))


# ── 2:40 build 2 ──────────────────────────────────────────────────────────────────────────

def _racers(ink, a, b, w, laps, count, full=1.0, tail=.16):
    """Thoughts that chase each other round a loop; one of them is coral, as on the ceiling."""
    n = np.arange(count)
    coral = n == min(1, count - 1)
    run(ink, a, b, w, laps * np.ones(count) + n / count, 1 if laps >= 0 else -1, tail / max(1, count / 3), dict(coral=1.0 * coral, teal=.8 * ~coral, ice=.5 * ~coral), full, 1.4)


def the_chase(q, m, ink):
    """160 s: one thought starts to run round the loop. Then two, four, eight; and in the loop inside they run the other way, later."""
    b = q.bar
    _bands(ink, 0, 1 + int(min(3, b)), lambda t, n: (("violet", .7 * t.hit("kick", .22)),), m)
    for n in range(1 + int(min(3, b))):
        s = SMALLER ** n
        then = max(0.0, b - n * .25)
        draw_loop(ink, A * s, B * s, max(2.5, 5 * s), indigo=.5)
        _racers(ink, A * s, B * s, max(2.5, 5 * s), (1 if n % 2 == 0 else -1) * (.25 * then + .09 * then * then), 2 ** min(3, int(b)))


def the_roar(q, m, ink):
    """And we fall in again. The snare is a wall that comes at us, one loop after the other."""
    b = q.bar
    z = _fall(m.bar, 65, .9)
    laps = .25 * (b + 4) + .09 * (b + 4) ** 2
    s_ = float(ease(m.hit("snare", .14), .1, .6))
    for n in range(max(0, int(z) - 1), int(z) + 5):
        s = SMALLER ** (n - z)
        if s > 3 or s * B < 2.2:
            continue
        edge = float(ease(n - z, 5, 4))
        w = min(12, max(2.4, 5 * s))
        near = float(bump((n - z) - 4 * (1 - s_), 1.2))
        draw_loop(ink, A * s, B * s, w, indigo=(.5 + .4 * q.u) * edge * (1 - min(1, s_ * near)))
        draw_loop(ink, A * s, B * s, w + 2, coral=s_ * near)
        if s < 1.5:
            _racers(ink, A * s, B * s, w, (1 if n % 2 == 0 else -1) * laps * 1.5, 4, edge * (1 - .7 * s_ * near), .3)


def one_roaring_mind(q, m, ink):
    """176 s: every sixteenth another loop, every beat another colour, and all of it closes in on the middle."""
    i, ago, _ = m.last("snare")
    x, b = math.exp(-ago / .07), q.bar
    colour = ("teal", "violet", "coral", "ice")[min(3, int(q.beat))]
    s = 1.25 - 1.12 * float(ease(b, .2, 1))
    z = _fall(m.bar, 65, .9)
    for n in range(6):
        k = s * SMALLER ** (n - z % 1)
        if k * B < 2:
            break
        on = (n + i) % 3 == 0
        d = loop(A * k, max(2.5, B * k))
        ink.put(colour, ring(d, min(16, 3 + 9 * k)) * (.25 + (.75 * x + .2) * on))
    point(ink, colour, 0, 0, 3 + 6 * b, .5 + .5 * x)


def wake_up(q, m, ink):
    """178.66 s: gone. Five syllables pull the point apart to a line, as wide as the screen. A third of a second of nothing. Then."""
    if m.pos > 181.015:
        return
    k = math.exp(-q.beat / .25)
    ink.put("ice", inside(loop(4 + 252 * k, 3 + 20 * k)) * k)
    n, ago = since(LAST_LINE, m)
    if n < 0:
        point(ink, "coral", 0, 0, 5, .5 * float(ease(q.beat, .8, 1.5)))
        return
    a = 6 + 250 * (n + float(ease(ago, 0, .08))) / len(LAST_LINE)
    ink.put("coral", inside(loop(a, 3 + 2.5 * math.exp(-ago / .1))) * (.45 + .55 * math.exp(-ago / .25)))


# ── 3:01 drop 2 ───────────────────────────────────────────────────────────────────────────

TILT = np.cumsum(np.r_[0, .16 + .22 * SIZES[(np.round((HOOK - T.bar1) / T.beat_s * 4).astype(int)) % 16]])


def weightless(q, m, ink):
    """181.33 s, the biggest sound of the song, and then no ground for two bars. The line was a loop seen from its edge all along: now it
    turns in space, and the ones inside it with it, each a little later. Every note of the hook gives them a push; nothing falls."""
    out = float(S.snap(q.beat / 2.2, 2.5))
    hang = .65 + .35 * math.exp(-q.beat / 3)
    s = hit(pick("snare", 70.6, 70.9), m, .2)
    start = TILT[int(np.searchsorted(HOOK, T.time(69) - .05))]
    for n in range(4):
        then = T.at(max(T.time(69), m.pos - n * .14))
        i, ago = since(HOOK, then)
        i = max(0, i)
        a = 1.5 * (TILT[i] + (TILT[i + 1] - TILT[i]) * float(S.snap(ago / .5, 3)) - start) + .15 * q.beat + .35 + n * .75 * out
        fresh, k = math.exp(-ago / .3), .74 ** n
        high = 27.0 * k ** .8 * abs(math.sin(a))
        near = np.clip(.5 + Y * (1 if math.sin(a) * math.cos(a) > 0 else -1) / (.8 * high + 7), 0, 1)       # the side that is nearer is wider and brighter
        w = (2.4 + 7.2 * near) * (1 - .1 * n) * np.sqrt(np.clip((248 * k - np.abs(X)) / 14, 0, 1))
        d = _ellipse(245 * k, high + 2.6)
        x = np.clip(.5 + w / 2 - np.abs(d), 0, 1) * np.minimum(1, w)
        ink.cut(np.clip(2.5 + w / 2 - np.abs(d), 0, 1) * near * (w > 1))
        ink.put("ice", x * near * hang * (.5 + .5 * fresh))
        ink.put("teal", x * near * hang * .4 * (1 - fresh))
        ink.put("violet", x * (1 - near) ** 2 * hang)
    if (h := m.hit("vocal", .3)) > .03 and q.beat > 1:       # and in the middle of it he
        ink.cut(np.clip(12 - np.hypot(X, Y), 0, 1))
        point(ink, "coral", 0, 0, 5 + 4 * h, .25 + .75 * h)
    ink.cut(min(1, 1.3 * s) * (np.abs(X) > 160))
    ink.put("coral", max(0.0, 1.12 * s - .12) * (np.abs(X) > 160))
    slam(ink, q, 1.2)


def _ellipse(a, b):
    k0 = np.sqrt((X / a) ** 2 + (Y / b) ** 2)
    k1 = np.sqrt((X / (a * a)) ** 2 + (Y / (b * b)) ** 2)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def _size_at(beat):
    j = int(np.searchsorted(HOOK, T.clock.pos(beat) + .02, "right")) - 1
    return SIZES[int(round((HOOK[j] - T.bar1) / T.beat_s * 4)) % 16]


def the_tunnel(q, m, ink, fold=1):
    """The groove is back, and we look along the loops: one is born in the middle on every beat, as high as the hook was then, and grows
    past us, so what one sees is the last bar, from inside. It leaves over the edge and goes on over the ceiling.
    The kick burns in the rings, the snare is what lies between them."""
    b = m.beat - .6 * math.sin(TAU * m.beat) / TAU       # the ceiling's clock: hurry between the beats, stand on them
    x, a0 = FOLDED[fold]
    k, s, w = hit(KICKS, m, .22), hit(SNARES, m, .17), m.hit("wub", .35)
    duck = 1 - .92 * min(1, 1.3 * s)
    _, fresh = show._tones(m)
    grow, small = (1.72, 14.0) if fold == 1 else (1.55, 9.0) if fold == 2 else (1.45, 7.0)
    lit = np.zeros((H, W), np.float32)
    n = int(math.floor(b))
    for j in range(7):
        age = b - (n - j)
        a = small * grow ** age
        high = min(a, a * (.12 + .30 * _size_at(n - j)) + 1.5)
        d = loop(a, high, x)
        wide = min(26.0, 2.2 + .085 * a)
        r = np.clip(.5 + wide / 2 - np.abs(d), 0, 1)
        lit = np.maximum(lit, r * (1.0 if j else fresh))
        if j == 0:
            ink.put("orchid", r * fresh * duck)
    ink.put("violet", lit * duck * (.30 + .85 * k))
    ink.put("indigo", (1 - lit) * duck * (.10 + .22 * w))
    ink.put("coral", (1 - lit) * max(0.0, s * 1.12 - .12))


FIVE = pick("lead", 75.5, 76, least=.5)


def it_stumbles(q, m, ink):
    """197.33 s: the beat trips, and five loops fall in, one after the other."""
    if m.pos < 198.8:
        return the_tunnel(q, m, ink, 1)
    i, ago = since(FIVE, m)
    if i >= 0:
        _steps(ink, i, show._step(ago), lambda j: (A * (1 - .19 * j), max(5, B * (1.05 - .19 * j))), "coral" if i % 2 else "ice")


# ── 3:23 drop 2b: the tumblers ────────────────────────────────────────────────────────────

def _angle(s):
    """How far the room has turned at this slow beat (the show's own turn, at any time)."""
    i, f = min(32, max(0, int(s + 1e-3))), max(0.0, s - int(s + 1e-3))
    before = SPIN[max(0, i - 1)]
    return math.pi / 4 * float(before + (SPIN[i] - before) * ease(f, 0, .35 if i < 24 else .8))


def the_room_turns(q, m, ink):
    """202.72 s. One half is light, the other is not, and every heavy beat turns it by an eighth: but the five screens turn one after the other,
    from the outermost to the innermost, and fall in line like the tumblers of a lock. Then in quarters. Then, in violet and backwards, they
    are a whole beat apart and never agree. At last we fall into it: every screen the opposite of the one around it, cold on the kick, hot
    on the snare, and it doesn't stop."""
    s = slow(m)
    i, f = min(32, max(0, int(s + 1e-3))), max(0.0, s - int(s + 1e-3))
    knock, snare, act = max(0.0, math.exp(-f / .32) * 1.1 - .1), i % 2 == 1, min(3, i // 8)
    fresh, bass = math.exp(-since(HOOK_B, m)[1] / .22), m.hit("wub", .3)
    late = .075 + .925 * float(ease(s, 16, 17.5) * (1 - ease(s, 23, 24)))
    apart = float(ease(late, .2, .8))                        # when they don't agree, one sees that there are five
    ratio = .7 - .1 * apart
    z = .16 * max(0.0, s - 24) ** 1.6
    body = "violet" if act == 2 else "teal"
    other = "coral"
    glow, answer = (.10 * (1 - knock), knock) if snare else (.28 + .72 * knock, 0.0)
    if act == 3:
        glow = answer = .42 + .58 * knock
        body, other = ("violet", "coral") if snare else ("ice", "indigo")
    light = dark = line = 0.0
    n0 = int(math.floor(z))
    x, y = X / 8, Y                                      # so that an eighth of a turn goes from corner to corner, on every one of them
    for n in range(max(0, n0 - 1), n0 + 6):
        rel = n - z
        k = ratio ** rel
        in_ = 1.0 if n == max(0, n0 - 1) else inside(loop(A * k, B * k))
        a = _angle(s - max(0.0, rel) * late)
        c1, s1 = math.cos(a), math.sin(a)
        off = (x * c1 - y * s1) / math.hypot(c1 / 8, s1)
        side = np.clip(off / .8, -1, 1)
        far = np.abs(off)
        if act == 1:
            off2 = (x * s1 + y * c1) / math.hypot(s1 / 8, c1)
            side, far = side * np.clip(off2 / .8, -1, 1), np.minimum(far, np.abs(off2))
        if act == 3 and n % 2:
            side = -side
        cut = np.clip(max(1.2, 2.6 * min(1.2, k ** .5)) + .5 - far, 0, 1)
        light = light + (np.clip(side, 0, 1) - light) * in_
        dark = dark + (np.clip(-side, 0, 1) - dark) * in_
        line = line + (cut - line) * in_
        if apart and n > max(0, n0 - 1) and k * B > 7:
            line = np.maximum(line, ring(loop(A * k, B * k), max(2.4, 4.5 * k)) * apart)
    ink.put(body, light * glow)
    ink.put(other, dark * answer ** (1.3 if act < 3 else 1))
    if act < 3:
        ink.put("indigo", dark * (.08 + .27 * bass) * (not snare))
    ink.cut(line)
    ink.put("orchid" if act == 2 else "ice", line * (.35 + .65 * fresh) * (1 if act < 3 else .5))
    if s < 1.2:
        slam(ink, q, .8)


# ── 3:45 to the end ───────────────────────────────────────────────────────────────────────

PIECES = (8, 8, 6, 4, 2)                                 # the five loops that are left, in as many pieces: with the point, one for every syllable


def _left(ink, m, full=1.0):
    j = 0
    for n, count in enumerate(PIECES):
        k = SMALLER ** n
        ends = GOODBYE[j:j + count]
        j += count
        if m.pos > ends[-1] + 1:
            continue
        ago = m.pos - ends
        piece = 1.0 / count
        for colour, x in (("teal", np.where(ago < 0, .75 * full, 0)), ("coral", np.where((ago >= 0) & (ago < 1), np.exp(-np.maximum(ago, 0) / .22), 0))):
            if x.max() > .02:
                _arcs(ink, colour, A * k, B * k, max(2.4, 5 * k), x, piece)
    h = math.exp(-max(0.0, m.pos - GOODBYE[-1]) / .5) * (m.pos > GOODBYE[-1])
    point(ink, "coral", 0, 0, 3.5 + 3 * h, full * (.4 + .6 * h))


def _arcs(ink, colour, a, b, w, light, piece):
    """A loop in equal pieces, each with its own light, clockwise from the middle of the upper side."""
    d = loop(a, b)
    at_ = np.nonzero(np.abs(d) < w / 2 + 1)
    p = _round(a, b, at_)
    v = np.zeros((H, W), np.float32)
    v[at_] = np.clip(.5 + w / 2 - np.abs(d[at_]), 0, 1) * np.asarray(light)[np.minimum(len(light) - 1, (p / piece).astype(int))]
    ink.put(colour, v)


def last_hit(q, m, ink):
    """225.33 s: white, and while it fades the loops are still there, all of them, small and quiet."""
    slam(ink, q, 1.3)
    _left(ink, m, float(ease(q.beat, .5, 2.5)))


def he_puts_them_out(q, m, ink):
    """With every syllable a piece of a loop goes out, the outermost first, the innermost last."""
    _left(ink, m)


def silence(q, m, ink):
    """He has stopped. The point is still there, as at the beginning; then it isn't."""
    x = 1 - float(ease(m.pos, 249.6, 251.6))
    point(ink, "coral", 0, 0, 3.5 + 1.2 * x, x * (.42 + .10 * math.sin(m.pos * 1.1)))


def only_light(q, m, ink):
    """Soft light, and nothing in it. After it has gone the last two notes are the point, twice, and out."""
    up = float(ease(m.pos, 255, 264.2)) ** 1.6 * (1 - float(ease(m.pos, 264.8, 267.4)))
    sun = float(ease(m.pos, 257, 264))
    ink.put("indigo", .55 * up * (1 - .72 * sun))
    ink.put("coral", .55 * up * sun)
    if m.pos > 267.5:
        point(ink, "coral", 0, 0, 5, m.hit("lead", .07))


PICTURES = {f.__name__: f for f in (one_light, first_thoughts, first_synapses, loops, nobody_speaks, the_net, multiply, last_roll, nothing_but_him, the_eye, bass_alone, lead_answers,
                                    he_cuts_in, the_helix, it_tears, one_line, nothing, he_writes, mirrors, halls_of_mirrors, the_chase, the_roar, one_roaring_mind, wake_up,
                                    weightless, the_tunnel, it_stumbles, the_room_turns, last_hit, he_puts_them_out, silence, only_light)}


def draw(scene, q, m, r):
    """The picture that belongs to a scene of the show."""
    ink, how = Ink(), getattr(scene, "keywords", {})
    PICTURES[getattr(scene, "func", scene).__name__](q, m, ink, **how)
    r.screen = ink.light()
