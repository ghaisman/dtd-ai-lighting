"""What the LED screen shows while "Pop Off" plays: the crew, cut out of coloured paper, and the one who does the talking. There is no text.

The crew has the bones and the steps of the dancer on the ceiling (pop_off.py), to the frame. What is light and what is dark changes sides: at first
they are light on black, in the battle whoever has just been hit is a hole in a field of his own colour. The screen is eight times as wide as high,
like two arms spread out, and so the wave that goes through the room in the last drop begins here, at the left fingertip.

The voice is one of them, seen from close: a head, a chest, and two arms from one end of the screen to the other. He talks with his hands. Every syllable
is a new shape, hit and locked; a high note lifts his arms; a long one sends a wave through them; the kick draws all of him together.
When the band stops he is all there is.
"""
from __future__ import annotations

from math import cos, pi, sin

import numpy as np

from choreo import screen as S
from choreo.screen import H, W, X, Y
from . import pop_off as P
from .pop_off import (BAR, BATTLE, BEAT, BLOWN, BRASS, CALL, CHOPS, CHORDS, CLICKS, CLIMB, COBALT, CREW, CYPHER, EDGE, FALLS, GOLDEN, HORNS, HOT, INK, ORDER, POSES, SHEEN, SOLO, STABS, T, THICK, VERMILION,
                      WHITE, body, bones, ease, fade, pop, said, since, snap, squeezed, through, ticks)

FLOOR = -30.5                                              # where they stand
TALL = 57.0                                                # how high one of them is
XS, YS = X[0].astype(np.float32), Y[:, 0].astype(np.float32)


# ── the crew ──────────────────────────────────────────────────────────────────────────────
def shape(b, thick, x=0.0, floor=FLOOR, sx=TALL, sy=TALL, fat=TALL, soft=1.1):
    """(part of the screen, how much of it the bones cover). sx, sy: pixels for one of his heights, across and up; fat: the same for how thick he is."""
    q = b * np.array([sx, sy, sx, sy], np.float32) + np.array([x, floor, x, floor], np.float32)
    t = np.asarray(thick, np.float32) * fat
    lo, hi = np.minimum(q[:, :2], q[:, 2:]) - t[:, None] - 1, np.maximum(q[:, :2], q[:, 2:]) + t[:, None] + 1
    x0, x1 = int(max(0, lo[:, 0].min() + 256)), int(min(W, hi[:, 0].max() + 257))
    y0, y1 = int(max(0, 32 - hi[:, 1].max())), int(min(H, 33 - lo[:, 1].min()))
    if x0 >= x1 or y0 >= y1:
        return None
    best = np.full((y1 - y0, x1 - x0), 99.0, np.float32)
    for (ax, ay, bx, by), r, l, h in zip(q, t, lo, hi):    # each bone only where it can reach
        a, z = max(x0, int(l[0] + 256)), min(x1, int(h[0] + 257))
        c, e = max(y0, int(32 - h[1])), min(y1, int(33 - l[1]))
        if a >= z or c >= e:
            continue
        px, py = XS[a:z][None] - ax, YS[c:e][:, None] - ay
        dx, dy = bx - ax, by - ay
        n = dx * dx + dy * dy
        if n > .01:
            u = np.clip((px * dx + py * dy) / n, 0, 1)
            d = np.sqrt((px - u * dx) ** 2 + (py - u * dy) ** 2) - r
        else:
            d = np.sqrt(px * px + py * py) - r
        part = best[c - y0:e - y0, a - x0:z - x0]
        np.minimum(part, d, out=part)
    return (slice(y0, y1), slice(x0, x1)), np.clip(.5 - best / soft, 0, 1)


def man(c, b, x, ink=None, light=1.0, hands=None, scale=1.0, floor=FLOOR, thick=THICK, fat=1.0):
    """One of them. ink None: he is a hole in what is there."""
    got = shape(b, thick, x, floor, TALL * scale, TALL * scale, TALL * scale * fat)
    if got is None:
        return
    at, mask = got
    c[at] *= 1 - mask[..., None]
    if ink is not None:
        c[at] += mask[..., None] * (ink * light)
    if hands is not None:
        got = shape(P.fists(b), (.072, .072), x, floor, TALL * scale, TALL * scale, TALL * scale)
        if got:
            at, mask = got
            c[at] += (hands - c[at]) * mask[..., None]


def near(c, b, ink=None, light=1.0, hands=None, scale=1.75, x=0.0):
    """The same, close: from the hips up."""
    man(c, b, x, ink, light, hands, scale, 31 - .99 * TALL * scale, fat=.92)


def field(c, ink, light, part=None):
    c += (ink * light) if part is None else part[..., None] * (ink * light)


# ── the voice ─────────────────────────────────────────────────────────────────────────────
# Where the elbow and the fist of an arm can be, in pixels from the middle: out, high, low, fist to the chest, forearm up, forearm down, wide and high, over the head
ARMS = np.array([(132, -2, 236, -2), (126, -14, 196, 20), (120, 12, 192, -20), (136, -12, 62, -16), (146, -14, 150, 22), (146, 12, 150, -22), (112, 2, 230, 20), (118, 8, 56, 24)], np.float32)
LEFT, RIGHT = (0, 3, 4, 6, 5, 1, 3, 2, 7, 4, 0, 5), (3, 0, 4, 2, 4, 6, 3, 1, 7, 5, 0, 4)          # which one each syllable takes: sometimes both the same, mostly not


def voice(c, m, ink=VERMILION, light=1.0, fist=BRASS, cut=False, draw_in=1.0, after=.22):
    """He says it. False if nobody is talking. cut: he is a hole in the field. draw_in: how contracted he is by something else, the kick."""
    i, ago, long = said(m)
    if i < 0 or ago > long + after:
        return False
    k = snap(ago / .065)
    p = m.pitch(of="voice.pitch")
    lift = min(7.0, max(-7.0, (p - 57) * .7)) if p else 0.0
    s = 1 + (pop(ago) - 1) * .55
    u = ago / long if long > .2 else None                  # a long one waves: from his left fist to his right
    size = 8 + 4 * m.level("voice")

    def bump(at):
        return 0.0 if u is None else 13 * np.exp(-((at - u * 1.3 + .15) / .16) ** 2)
    q, hands = [(-30, -8, 30, -8), (0, -14, 0, -44)], []
    for way, table, at in ((-1, LEFT, (.22, 0)), (1, RIGHT, (.78, 1))):
        ex, ey, hx, hy = (ARMS[table[(i - 1) % 12]] * (1 - k) + ARMS[table[i % 12]] * k) * np.array([s, 1, s, 1]) * np.array([draw_in, 1, draw_in, 1])
        ey, hy = ey + lift + bump(at[0]), hy + lift + bump(at[1])
        q += [(way * 30, -8, way * ex, ey), (way * ex, ey, way * hx, hy)]
        hands.append((way * hx, hy, way * hx, hy))
    nod = 5 * fade(ago, .07)
    side = 7 * (1 if i % 2 else -1) * k
    got = shape(np.array(q + [(side, 17 - nod + .4 * lift) * 2], np.float32), [11, 24, size, size, size, size, 13.5], 0, 0, 1, 1, 1)
    at, mask = got
    c[at] *= 1 - mask[..., None]
    if not cut:
        c[at] += mask[..., None] * ((ink + (HOT["r"] - ink) * .7 * fade(ago, .05)) * light)
    for h in hands:
        got = shape(np.array([h], np.float32), [size + 4 + 3 * fade(ago, .06)], 0, 0, 1, 1, 1)
        if got:
            c[got[0]] += (fist * light - c[got[0]]) * got[1][..., None]
    return True


def linked(k, wave):
    """Number k of six who hold each other by the hand: all of them are one line from one end of the screen to the other. wave: how far through it a wave is, 0..1."""
    b = bones(POSES["tee"]).copy()
    y = b[2, 1]
    b[2], b[3], b[4], b[5] = (-.10, y, -.40, y), (-.40, y, -.72, y), (.10, y, .40, y), (.40, y, .72, y)
    lift = .17 * np.exp(-(((k + .5 + b[:, [0, 2]] / 1.44) / 6 - wave) / .09) ** 2)
    b[1:6, [1, 3]] += lift[1:6]
    b[0, 3] += lift[0, 1]                                  # his spine gives; he stands where he stands
    b[10, [1, 3]] += lift[10]
    return b.astype(np.float32)


def partner(c, m, ink=VERMILION):
    """The voice as the one in the middle of the circle: a new step for every syllable."""
    i, ago, long = said(m)
    names = ("robot", "lock", "left", "king", "right", "crane", "sky", "tobor", "lock", "yks", "wings", "frame")
    a, b = POSES[names[(i - 1) % 12]], POSES[names[i % 12]]
    near(c, squeezed(bones(a + (b - a) * snap(ago / .06), (ago / long) if long > .24 else None), pop(ago)), ink, 1.0, BRASS)


SIX = -205.0 + 82 * np.arange(6)                           # where they stand


# ── two arms from one end of the screen to the other ──────────────────────────────────────
JOINTS = np.array([-240, -176, -96, -26, 26, 96, 176, 240], np.float32)


def arms(c, ys, ink, light, joint=None, thick=7.5, only=None, dot=10.0, bone=True):
    """Fingertip, wrist, elbow, shoulder, and the same again. ys: the height of each joint."""
    if bone:
        q = np.array([(JOINTS[k], ys[k], JOINTS[k + 1], ys[k + 1]) for k in range(7) if only is None or (only[k] and only[k + 1])], np.float32)
        if len(q):
            got = shape(q, np.full(len(q), thick), 0, 0, 1, 1, 1)
            if got:
                at, mask = got
                c[at] += mask[..., None] * (ink * light)
    if joint is not None:
        for k in range(8):
            if only is None or only[k]:
                size = dot if np.isscalar(dot) else dot[k]
                got = shape(np.array([(JOINTS[k], ys[k], JOINTS[k], ys[k])], np.float32), [size + 2.6], 0, 0, 1, 1, 1)
                if got:
                    at, mask = got
                    c[at] *= 1 - mask[..., None]
                got = shape(np.array([(JOINTS[k], ys[k], JOINTS[k], ys[k])], np.float32), [size], 0, 0, 1, 1, 1)
                if got:
                    at, mask = got
                    c[at] += mask[..., None] * joint


def edges(c, light, ink=BRASS, wide=12):
    """The blow at the walls, seen on the screen: its two ends."""
    if light > .02:
        c[:, :wide] += ink * light
        c[:, -wide:] += ink * light


# ── the scenes, with the names they have on the ceiling ───────────────────────────────────
def asleep(q, m, c):
    """One joint a stab. From bar 5 on the arms between them, and with the line that climbs they are lifted."""
    i, ago = since(STABS, m.pos)
    light = min(1.0, m.level("music") * 1.5) ** 1.5
    if i < 0:
        return
    if m.bar < 5:
        only = np.arange(8) == min(i, 7)
        arms(c, np.zeros(8), COBALT, 0, SHEEN * light + (WHITE - SHEEN) * .7 * fade(ago, .06), only=only, dot=13 * pop(ago) + 3 * (1 - pop(ago)), bone=False)
        return
    up = ease(m.bar, 5.8, 8.3)
    a = np.abs(JOINTS) / 240
    ys = -20 + up * (6 + 34 * a) + 4 * fade(ago, .1) * (np.arange(8) % 2 * 2 - 1)
    arms(c, ys, COBALT, .25 + .6 * light * up, SHEEN * (.4 + .6 * light), thick=6 + 2 * up, dot=9 + 2 * fade(ago, .08))


def called(q, m, c):
    """Four cuts: the fists come together, one step with every cut."""
    i, ago = since(CALL, m.pos)
    x = (206, 146, 86, 30)[i]
    light = max(.25, fade(ago, .12))
    for side in (-1, 1):
        got = shape(np.array([(side * 262, 0, side * x, 0)], np.float32), [11], 0, 0, 1, 1, 1)
        c[got[0]] += got[1][..., None] * VERMILION * light * .6
        got = shape(np.array([(side * x, 0, side * x, 0)], np.float32), [21 * pop(ago)], 0, 0, 1, 1, 1)
        c[got[0]] = c[got[0]] * (1 - got[1][..., None]) + got[1][..., None] * (VERMILION + (HOT["r"] - VERMILION) * .6 * fade(ago, .04))


def solo(q, m, c):
    """He raps: the arms go with the syllables, and what the kick does to the dancer on the ceiling it does to him too. Where he is quiet, it is the dancer."""
    mv = SOLO.at(m.pos, "lock", ticks(m))
    sn = m.last("snare")[1]
    if not voice(c, m, draw_in=.4 + .6 * mv.size()):
        near(c, squeezed(bones(mv.p, mv.wave), mv.size()), VERMILION, .35 + .65 * max(body(m), mv.blow(.1)), BRASS)
    if mv.i == 0 and mv.age < .12:
        field(c, VERMILION, .8 * mv.blow(.05))
    edges(c, fade(sn, .10))


ROBOTS = ("robot", "king", "tobor", "crane", "robot", "frame", "tobor", "emarf")


def robot(q, m, c):
    """The machine: one step an eighth, and the next in line one step later. One of them, then three, then five."""
    if m.bar < 17.12:
        solo(q, m, c)
        return
    if m.bar >= 20.25 and voice(c, m):
        return
    n = int((m.beat - 64) * 2)
    age = ((m.beat - 64) * 2 - n) * BEAT / 2
    many = 1 if m.bar < 18 else 3 if m.bar < 19 else 5
    gate = max(.12, body(m))
    ink = COBALT if n < 16 else COBALT * .35 + SHEEN * .65
    for j in range(many):
        off = j - many // 2
        k = n - abs(off)
        a, b = (POSES[ROBOTS[((k - s) // 2) % 8]] for s in (1, 0))
        half = .5 * (k % 2) + .5 * snap(age / .05)         # two notches to a pose: half way, and there
        half = .5 * snap(age / .05) if k % 2 == 0 else .5 + .5 * snap(age / .05)
        p = a + (b - a) * half if k % 2 else a + (POSES[ROBOTS[(k // 2) % 8]] - a) * half
        man(c, squeezed(bones(p), 1 - .10 * fade(age, .04)), off * 98, ink, gate * (1 if off == 0 else .55), SHEEN * gate if n < 16 else BRASS * gate, 1.0)


def roll(q, m, c):
    mv = SOLO.at(m.pos)
    k = int((m.beat - 78) * 4)
    if not ((m.bar < 21 or m.bar >= 23) and voice(c, m, draw_in=.4 + .6 * mv.size())):
        many = 0 if m.bar < 22 else 1
        for off in range(-many, many + 1):
            man(c, squeezed(bones(mv.p if off == 0 else _mirror(mv.p)), mv.size()), off * 120, VERMILION, (.4 + .6 * max(body(m), mv.blow(.1))) * (1 if off == 0 else .5), BRASS)
    if m.bar >= 21:
        side = slice(0, 12) if k % 2 else slice(W - 12, W)
        c[8 * (k % 8):8 * (k % 8) + 8, side] += BRASS * .9
    else:
        edges(c, fade(m.last("snare")[1], .07))


def confession(q, m, c):
    """Only the voice."""
    voice(c, m)


def brass(q, m, c):
    """Every chord throws a man of brass to another place. The last one slides down out of the picture."""
    i, ago = since(HORNS, m.pos)
    kick = m.pos - T.time(25)
    if i < 0 or kick < BEAT * .4:
        x = fade(kick, .1)
        got = shape(np.array([(-250 * x, 0, 250 * x, 0)], np.float32), [7 * x + 1], 0, 0, 1, 1, 1)
        c[got[0]] += got[1][..., None] * WHITE
        return
    names = ("left", "low", "right", "wings", "sky", "jump", "yks", "star")
    light = min(1.0, m.level("music") * 1.4)
    drop = ease(ago, .10, .42) ** 1.5 if i == 7 else 0
    if m.pos > 42.88:                                      # he breathes in: two fists that come together in the black
        u = (m.pos - 42.88) / (T.time(26, 3) - 42.88)
        for side in (-1, 1):
            got = shape(np.array([(side * (16 + 190 * (1 - ease(u))), 0) * 2], np.float32), [9 + 5 * u], 0, 0, 1, 1, 1)
            c[got[0]] += got[1][..., None] * VERMILION * (.35 + .5 * u)
        return
    q_ = squeezed(bones(POSES[names[i]], (ago - .15) / .75 if i == 3 else None), pop(ago))
    x = BLOWN[i][1] * 280
    man(c, q_, x, BRASS + (WHITE - BRASS) * .7 * fade(ago, .05), light, None, 1.45, 31 - 1.0 * TALL * 1.45 - 90 * drop)
    if i < 7 and i != 3:                                   # and his shadow in the last place
        man(c, bones(POSES[names[i - 1]]), BLOWN[i - 1][1] * 280, BRASS, .10 * light, None, 1.45, 31 - 1.0 * TALL * 1.45) if i else None


def _mirror(p):
    return np.array([p[2], p[3], p[0], p[1], p[6], p[7], p[4], p[5], -p[8], -p[9], -p[10], p[11]], np.float32)


def last_of(steps, i, who):
    """The last step of this one, up to number i."""
    while i >= 0 and steps.who[i] != who:
        i -= 1
    return steps.pose[i] if i >= 0 else POSES["lock"]


def battle(q, m, c):
    """Two corners and a border. Whoever is hit gets the light and pushes the border away from himself; he is the hole in it, the other one stands in the dark.
    When the voice has something to say both step aside, and he is the hole in the whole field."""
    mv = BATTLE.at(m.pos, "lock", ticks(m) * .7)
    light = .30 + .70 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    if m.pos > T.time(42, 3.6):
        light *= .35
    n, ago = since(FALLS, m.pos)
    blue = mv.who == "b"
    if m.pos < T.time(27):                                 # four stabs that fall, before anybody has taken his place
        top = 32 - 70 * ease(ago, .03, .20)
        field(c, INK[mv.who], .62, S.full(np.clip(top - Y + .5, 0, 1)))
        field(c, WHITE, .35 * fade(ago, .035))
        if not voice(c, m, WHITE, 1.0, WHITE):
            man(c, squeezed(bones(mv.p), mv.size()), -128 if not blue else 128, WHITE, .9)
        return
    i, played = since(HORNS, m.pos)
    riff = played < .24 and i >= 8
    push = 1 - 1.12 * mv.blow(.05) + .12 * mv.blow(.02)
    was = 1 if mv.old == "b" else -1
    now = 1 if blue else -1
    at = -52 * (was + (now - was) * push)                  # the border: the blue one, on the right, pushes it to the left
    side = np.clip((X - at - Y * .55) * (1 if blue else -1) + .5, 0, 1)
    talking = any(a <= m.bar < b for a, b in ((30.3, 31), (33.1, 34.6), (37, 38.55), (42.2, 43))) and said(m)[1] < said(m)[2] + .25
    if talking:
        side = np.clip((X - at * 0 - Y * .55) * (1 if blue else -1) + 320 * snap(mv.age / .12) + .5, 0, 1)
    dimmed = .22 if riff else 1.0
    field(c, INK[mv.who], (.50 * light + .3 * mv.blow(.07)) * dimmed, S.full(side))
    if talking:                                            # what isn't his yet is still the other one's
        field(c, INK[mv.old], .5 * light, 1 - S.full(side))
        voice(c, m, light=max(.6, light), fist=EDGE[mv.who], cut=True, after=.26)
        return
    other = "r" if blue else "b"
    his, mine = bones(last_of(BATTLE, mv.i, other)), squeezed(bones(mv.p, mv.wave), mv.size())
    back = 14 * now * mv.blow(.05)
    if 31 <= m.bar < 39:                                   # one against one, and from 35 on they have brought friends
        man(c, his, -132 * now, INK[other], .16)
        man(c, mine, 132 * now + back, None, 1, EDGE[mv.who] * light)
        if m.bar >= 35:
            for off in (-1, 1):
                man(c, bones(_mirror(last_of(BATTLE, mv.i, other))), (-132 + 62 * off) * now, INK[other], .08, None, .82)
                man(c, squeezed(bones(_mirror(mv.p)), mv.size()), (132 + 62 * off) * now + back, None, 1, None, .82)
    else:                                                  # at first and at last eye to eye
        near(c, his, INK[other], .16, None, 1.9, -138 * now)
        near(c, mine, None, 1, EDGE[mv.who] * light, 1.9, 138 * now + back)
    if riff:
        k = i % 4 if i < 24 else 0
        man(c, squeezed(bones(POSES[("left", "king", "right", "jump")[k]]), pop(played)), (-66, 22, -22, 66)[k], BRASS + (WHITE - BRASS) * .6 * fade(played, .05), min(1, m.level("music") * 1.3))


def _elbows(c, turn, light, ink, joint, on=8, reach=34.0):
    """Eight bent arms, one beside the other, as thick as arms: where a hand meets the next one's hand they are one line, a meander from end to end. turn: quarter turns of each."""
    for k in range(on):
        x, a = -224 + 64 * k, turn[k] * pi / 2
        u, v = (cos(a) * reach, sin(a) * reach), (-sin(a) * reach, cos(a) * reach)
        got = shape(np.array([(x, 0, x + u[0], u[1]), (x, 0, x + v[0], v[1])], np.float32), [8.5, 8.5], 0, 0, 1, 1, 1)
        if got:
            c[got[0]] = np.maximum(c[got[0]], got[1][..., None] * (ink * light))
    for k in range(on):
        x = -224 + 64 * k
        for size, col in ((12.5, None), (9.5, joint)):
            at, mask = shape(np.array([(x, 0, x, 0)], np.float32), [size], 0, 0, 1, 1, 1)
            c[at] = c[at] * (1 - mask[..., None]) + (0 if col is None else mask[..., None] * col)


def elbows(q, m, c):
    """Tutting: hands and forearms make right angles. With every beat all of them turn by a quarter, every other one the other way round, and so each
    finds the hand of a neighbour, the left one, the right one, the left one."""
    if 46.5 <= m.bar < 47 or m.bar >= 50.5:
        voice(c, m)
        edges(c, fade(m.pos - T.time(int(m.bar), 3), .1))
        return
    rate = 1 if m.bar < 47 else 2
    n = int(m.beat * rate)
    age = (m.beat * rate - n) * BEAT / rate
    kick = int(m.beat) % 2 == 0

    def stand(n):
        return np.array([n if k % 2 == 0 else 1 - n for k in range(8)], float)
    a, b = stand(n - 1), stand(n)
    d = (b - a + 2) % 4 - 2                                # the short way
    turn = a + d * snap(age / .07)
    ink = VERMILION if kick else BRASS
    on = 8
    if m.bar >= 50:
        on = max(0, 7 - int((m.beat - 196) * 4))
        turn, ink, age = stand(n), VERMILION, 0
    _elbows(c, turn, .72 + .28 * fade(age, .06), ink + (HOT["r"] - ink) * .5 * fade(age, .04), BRASS if kick else VERMILION, on, 35 * (1 - .3 * fade(age, .05)))


def _ring_of_men(c, turn, step, ink, light, front=None, skip=False):
    """Eight of them in a circle around whoever looks: the near ones big, the far ones small and dark. Each is one step further in the same dance."""
    names = ("hand", "low", "jump", "kick", "baby", "kcik", "wings", "star")
    spots = sorted((cos(turn + k * pi / 4), k) for k in range(8))
    for depth, k in spots:
        a = turn + k * pi / 4
        size = .62 + .19 * (1 + depth)
        near = .10 + .90 * ((1 + depth) / 2) ** 2.2
        first = front is not None and depth > .92
        man(c, bones(POSES[names[(k + step) % 8]]), 226 * sin(a), front if first else ink, light * near, None, size, FLOOR + 9 * (1 - size))


def cypher(q, m, c):
    """The circle, seen from the middle of it. It turns by one man with every kick, and stops; on the snare the one in front of us locks and all others are gone."""
    mv = CYPHER.at(m.pos, "lock")
    if (52.5 <= m.bar < 53) or (60.5 <= m.bar < 61) or m.bar >= 66.5:
        voice(c, m)
        edges(c, mv.blow(.1))
        return
    light = .25 + .75 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    if mv.big and mv.who == "g":                           # six beats: from one contracted man in white to the whole circle
        u = min(1.0, mv.age / (5 * BEAT))
        _ring_of_men(c, mv.age * .9, 0, COBALT, light * ease(u, .05, .55))
        p = POSES["lock"] + (POSES["star"] - POSES["lock"]) * ease(u, 0, .8)
        man(c, squeezed(bones(p, (u * 2.2) % 1.1), mv.size()), 0, BRASS + (WHITE - BRASS) * mv.blow(.12), light, None)
    elif mv.who == "r" and said(m)[1] < .3 and mv.age > .1:
        partner(c, m)
    elif mv.who == "r":
        near(c, squeezed(bones(mv.p, mv.wave), mv.size()), VERMILION + (HOT["r"] - VERMILION) * .6 * mv.blow(.05), light, BRASS * light)
        edges(c, mv.blow(.1))
    else:
        turn = -(mv.i + snap(mv.age / .09)) * pi / 4 - (pi / 4 * ease(mv.wave) if mv.wave is not None else 0)
        _ring_of_men(c, turn, mv.i, COBALT, light, SHEEN if mv.who == "b" else BRASS)


def liquid(q, m, c):
    """One pair of arms, and the wave that the ceiling gets from it. Where somebody sings there are two: the voice is a second pair, of brass, that rests on the first
    and gets a wave of its own with every syllable, from the middle outward."""
    i, ago = since(CHORDS, m.pos)
    i = max(i, 0)
    ago = m.pos - CHORDS[i]
    long = (CHORDS[i + 1] if i + 1 < len(CHORDS) else CHORDS[i] + 2 * BAR) - CHORDS[i]
    w = ago / max(1.6, long) * 1.9 + .06
    way = 1 if i % 2 == 0 else -1

    def height(x):
        u = (np.asarray(x, np.float32) * way / 240 + 1) / 2
        return np.exp(-((u - w) / .15) ** 2) - .35 * np.exp(-((u - w + .27) / .15) ** 2)
    n, since_, held = said(m)
    low = 70.2 <= m.bar and since_ < held + .5
    soft = .7 + .5 * m.level("music")
    ys = (-14 if not low else -18) + (32 if not low else 16) * height(JOINTS)
    hot = np.clip(height(JOINTS), 0, 1)
    ink = COBALT
    at = (JOINTS * way / 240 + 1) / 2                      # in 67 the wave washes the red of the drop away
    old = (at[:7] + at[1:]) / 2 > w if m.bar < 69 else np.zeros(7, bool)
    for part, col in ((~old, COBALT), (old, VERMILION)):
        for k in np.flatnonzero(part):
            arms(c, ys, col, .55 * soft * (.6 if low else 1), None, thick=8 if not low else 6, only=(np.arange(8) == k) | (np.arange(8) == k + 1))
    for k in range(8):
        arms(c, ys, ink, 0, (SHEEN * (.35 + .65 * hot[k]) + WHITE * .35 * hot[k]) * (.6 if low else 1), only=np.arange(8) == k, dot=(9.5 + 4 * hot[k]) if not low else 7, bone=False)
    if low:
        x = np.abs(JOINTS) / 240
        up = 15 * np.exp(-((x - since_ / max(.3, held) * 1.1) / .28) ** 2) * (1 if n % 2 else -.6)
        quiet = ease(since_, held + .5, held + .1)
        arms(c, 7 + 10 * height(JOINTS) + up, BRASS, .9 * quiet, BRASS * quiet + (WHITE - BRASS) * .6 * fade(since_, .1) * quiet, thick=7, dot=9 + 2 * fade(since_, .1))


def _lying(c, b, thick, ink, light, fat=1.0):
    """Him as he lies over the crowd: head at the right, feet at the left, as long as the screen."""
    q = np.stack([b[:, 1] * 478 - 239, b[:, 0] * 52, b[:, 3] * 478 - 239, b[:, 2] * 52], 1).astype(np.float32)
    got = shape(q, np.asarray(thick) * 105 * fat, 0, 0, 1, 1, 1)
    if got:
        c[got[0]] = np.maximum(c[got[0]], got[1][..., None] * (ink * light))


def rebuilt(q, m, c):
    """Bone by bone, a click each. When he is whole he gets up, and with every bar there are more of him."""
    n, ago = since(CLICKS, m.pos)
    if m.bar < 79:
        if m.bar >= 78.3 and voice(c, m, BRASS, fist=WHITE):
            return
        b, have = bones(POSES["tee"]), min(11, n + 1)
        old = ORDER[:have - 1] if n < 11 else ORDER
        if old:
            _lying(c, b[old], THICK[old], COBALT, .6)
        if n < 11:
            new = [ORDER[have - 1]]
            _lying(c, b[new], THICK[new], SHEEN + (WHITE - SHEEN) * fade(ago, .1), 1.0, 1 + .6 * fade(ago, .05))
        else:
            _lying(c, P.fists(b), (.09, .09), BRASS, fade(ago, .2))
        return
    if (79.5 <= m.bar < 80 or m.bar >= 82.3) and voice(c, m, BRASS, fist=WHITE):
        return
    mv = CLIMB.at(m.pos, "tee")
    many = min(3, int(m.bar - 79))
    for off in range(-many, many + 1):
        p = mv.p if off % 2 == 0 else _mirror(mv.p)
        man(c, squeezed(bones(p), mv.size()), off * 74, COBALT, (.55 + .45 * mv.blow(.12)) * (1 if off == 0 else .7), SHEEN)


def crew(q, m, c):
    """Seven in a row, every other one mirrored, a step on every snare. In 90 the camera goes into the one in the middle until there is nothing but his chest."""
    mv = CLIMB.at(m.pos)
    k, ago, _ = m.last("kick")
    if 89 <= m.bar < 90.25 and voice(c, m, BRASS, fist=WHITE, draw_in=.85 + .15 * mv.size()):
        if m.bar >= 89:
            edges(c, .7 * fade(((m.beat * 4) % 1) * BEAT / 4, .05), VERMILION)
        return
    if m.bar >= 90:
        u = min(1.0, max(0.0, (m.bar - 90.3) / .6)) ** 1.3
        s = 60.0 ** u
        p = POSES["star"]
        ink = BRASS + (WHITE - BRASS) * ease(u, .7, 1) * .35
        man(c, bones(p), 0, ink, .95 - .3 * ease(u, .5, 1), None, s, FLOOR * (1 - ease(u, 0, .3)) - .60 * TALL * s * ease(u, 0, .3))
        return
    two = int(m.bar - 83) // 2
    for off in range(-3, 4):
        odd = off % 2 != 0
        ink = COBALT if two == 0 else VERMILION if two >= 2 else (VERMILION if odd else COBALT)
        man(c, squeezed(bones(_mirror(mv.p) if odd else mv.p), mv.size()), off * 73, ink + (HOT["b" if ink is COBALT else "r"] - ink) * .4 * fade(ago, .05), .72 + .28 * mv.blow(.06), BRASS, 1 - .04 * fade(ago, .08))


def fallen(q, m, c):
    """What was there falls out of the picture. Then a voice that swells: one line, from the middle to both ends."""
    age = m.pos - T.time(91)
    if age < .6:
        top = 34 - 72 * (age / .5) ** 2
        field(c, COBALT, .8, S.full(np.clip(top - Y + .5, 0, 1)))
        return
    if m.bar < 92.5:
        x = m.level("voice")
        long = 250 * ease(m.bar, 91.6, 92.5)
        if x > .03 and long > 2:
            got = shape(np.array([(-long, 0, long, 0)], np.float32), [1.5 + 5 * x], 0, 0, 1, 1, 1)
            c[got[0]] += got[1][..., None] * VERMILION * min(1, 1.5 * x)
    else:                                                  # and the line was his arms
        voice(c, m)


def golden(q, m, c):
    """Black on brass. One man for a bar; then he goes down and up with the line; then with every sixteenth there is one more."""
    mv = GOLDEN.at(m.pos, "lock")
    light = .35 + .65 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    lift = {1: 0, 2: -5, 3: -12, 4: -16, 5: -16, 6: -10, 7: -4, 8: 0}.get(mv.i, 0) * (m.bar < 95)
    top = 32 + 2 * lift
    field(c, BRASS, .40 * light + .2 * mv.blow(.06), S.full(np.clip(top - Y + .5, 0, 1)))
    field(c, WHITE, .35 * mv.blow(.04) * mv.big)
    if m.bar < 95:
        zoom = 1.0 if mv.i else 1.7 + .5 * ease(mv.age, 0, 4 * BEAT)
        man(c, squeezed(bones(mv.p, mv.wave), mv.size()), 0, None, scale=zoom, floor=FLOOR + lift * .4 if mv.i else 31 - .99 * TALL * zoom)
        return
    k = int((m.beat - 376) * 4)
    order = (0, 1, -1, 2, -2, 3, -3)
    for j in range(min(7, 1 + k // 2)):
        off = order[j]
        man(c, squeezed(bones(_mirror(mv.p) if off % 2 else mv.p), mv.size()), off * 73, None)
    if k % 2:
        edges(c, .4, VERMILION, 24)


def says_it(q, m, c):
    """Black, and the voice. First only his fists, open as long as the syllable; then all of him, hit by hit, higher every time."""
    i, ago, long = said(m)
    if m.pos < T.time(96, 1.4) or m.pos > T.time(96, 4.94):
        return
    if m.pos < T.time(96, 2.8):
        if ago < long + .05:
            for side in (-1, 1):
                got = shape(np.array([(side * (40 + 110 * (i % 2)), 0) * 2], np.float32), [21 * pop(ago)], 0, 0, 1, 1, 1)
                c[got[0]] += got[1][..., None] * (VERMILION + (HOT["r"] - VERMILION) * .5 * fade(ago, .05))
        return
    voice(c, m, VERMILION, fist=HOT["r"] + (WHITE - HOT["r"]) * ease(m.bar, 96.4, 96.95), after=.12)


def finale(q, m, c):
    """97: a field of light that comes from the left fingertip, six men in it, and out on the right it goes on over the ceiling. With the four stabs of 98 they jump up
    two by two. 101: close. 105: every cut turns light into dark, one half against the other. 109: whenever the bass holds they take each other by the hand, all six are one
    line from end to end, and the wave goes through it; every blow tears them apart."""
    mv = CREW.at(m.pos, "lock", ticks(m) * .7)
    part = min(3, int((m.bar - 97) // 4))
    light = .28 + .72 * body(m) if mv.age > .09 or mv.soft < .5 else 1.0
    ink = INK[mv.who]
    f = through(mv)
    sweep = S.full(np.clip((-256 + 270 * (f + 2) - X - Y * .4) / 3 + .5, 0, 1))
    if mv.big or part == 3:
        field(c, WHITE if mv.big else HOT[mv.who], .45 * mv.blow(.035))
    if 100.55 <= m.bar < 101 or 104.55 <= m.bar < 105:
        voice(c, m, after=.4)
        return
    if m.bar >= 98.5 and m.bar < 99:                       # four stabs: two more in the air with each, then all of them
        n, ago = since(FALLS, m.pos)
        n -= 4
        have = max(0, n + 1) * 2 if m.pos > T.time(98, 3.24) else 0
        for k in range(6):
            new = have - 2 <= k < have or n == 3
            b = bones(POSES["low"] + (POSES["star"] - POSES["low"]) * (0 if k >= have else snap(ago / .07) if new else 1))
            man(c, squeezed(b, pop(ago) if new else 1.0), SIX[k], BRASS + (WHITE - BRASS) * (.8 * fade(ago, .06) if new else 0), 1.0 if k < have else .30)
        return
    if part == 0:
        field(c, INK[mv.old], .26 * light, 1 - sweep)
        field(c, ink, .50 * light, sweep)
        for k in range(6):
            w = (f + 2) * .8 - k * .16
            b = bones(mv.p if k % 2 == 0 else _mirror(mv.p), w if mv.long > BEAT * 1.2 else None)
            man(c, squeezed(b, mv.size()), SIX[k], None, fat=1.05)
    elif part == 1:                                        # the camera is among them
        side = 1 if mv.who == "b" else -1
        size = (2.3, 1.7, 3.0, 2.0)[mv.i % 4]
        field(c, ink, .52 * light + .2 * mv.blow(.06))
        b = squeezed(bones(mv.p, mv.wave), mv.size())
        man(c, b, side * 62, None, 1, EDGE[mv.who] * light, size, 31 - .99 * TALL * size, fat=.9)
        man(c, b if mv.who == "b" else squeezed(bones(_mirror(mv.p)), mv.size()), -side * 150, None, 1, EDGE[mv.who] * light, 1.0)
    elif part == 2:
        cut, ago = since(CHOPS, m.pos)
        right = S.full(np.clip(X * (1 if cut % 2 == 0 else -1) + .5, 0, 1))
        one, two = (COBALT, VERMILION) if mv.who == "b" else (VERMILION, COBALT)
        dark = S.dark()
        for off in range(-2, 3):
            man(dark, squeezed(bones(mv.p if off % 2 == 0 else _mirror(mv.p)), mv.size()), off * 100, WHITE, 1.0)
        mask = dark[..., 0]
        c += ((1 - mask) * right * .55 * light)[..., None] * one + (mask * (1 - right) * light)[..., None] * two
        field(c, WHITE, .12 * fade(ago, .02) * (ago < .06))
    else:
        hold = mv.long > .7 * BEAT and mv.age > .15        # a blow, a step, and then hand in hand for as long as the bass holds
        field(c, INK[mv.old], .26 * light, 1 - sweep)
        field(c, ink, (.42 if hold else .52) * light, sweep)
        w = (mv.age - .22) / max(.3, mv.long - .30) * 1.3 - .15
        if hold:
            u = snap((mv.age - .15) / .08)
            col = WHITE if m.bar >= 111 or mv.who == "g" else BRASS
            for k in range(6):
                b = bones(mv.p if k % 2 == 0 else _mirror(mv.p))
                man(c, b + (linked(k, w) - b) * u, SIX[k], col, max(.5, light))
        else:
            for k in range(6):
                man(c, squeezed(bones(mv.p if k % 2 == 0 else _mirror(mv.p)), mv.size()), SIX[k], None)


def last_word(q, m, c):
    voice(c, m, after=.3)


def statue(q, m, c):
    """The last blow: all six hand in hand, in white. Then only the arms, from one end to the other, and with every chord a joint goes out, until there is one: the first."""
    age = m.pos - T.time(113)
    light = min(1.0, m.level("music") * 1.6 + .1) * ease(m.pos, T.seconds - .1, T.seconds - 1.0)
    if age < BEAT * .98:
        field(c, WHITE, .35 * fade(age, .05))
        for k in range(6):
            man(c, squeezed(linked(k, age / (BEAT * .9)), 1 + (pop(age) - 1) * .4), SIX[k], BRASS + (WHITE - BRASS) * fade(age, .25), max(light, fade(age, .4)))
        return
    n = max(0, since(HORNS, m.pos)[0] - (len(HORNS) - 5))
    ago = since(HORNS, m.pos)[1]
    only = np.arange(8) < (8, 6, 4, 2, 1)[min(n, 4)]
    if m.bar >= 114:
        only = np.arange(8) < 1
    ys = 14 * np.exp(-((np.arange(8) / 7 - (1 - ago / .5)) / .2) ** 2) * (ago < .8)
    arms(c, ys, BRASS, .6 * light, SHEEN * light + (WHITE - SHEEN) * .6 * fade(ago, .06), only=only)


def draw(name, q, m, r):
    c = S.dark()
    globals()[name](q, m, c)
    r.screen = np.clip(c, 0, 1)
