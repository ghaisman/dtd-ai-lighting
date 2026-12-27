"""TYPE SH*T on the LED screen: the place where the metal hits.

The ceiling is the paper, so the screen is the one spot of the machine where a letter happens: we stand inside the
paper and the type hammers come at us. For half the song one sees only what they leave, ink. Drop 1 tears the paper away
and there is the metal itself. Then the type breaks, one drop at a time:

    1  cut in half: the carriage slices the letters, and only the backbeat puts the halves together again
    2  one key jams until it bursts, the red ribbon flies past full of the holes of its letters, X X X
    3  glass: every hit shows other pieces; the drums spell the title, each round more broken; the last hit is shrapnel

Metal has no light of its own here. The strikes are the lamps, and what they hit lights up the edges of the letters
around it. Letters are never words, except the title where the ceiling types it too. Same clock, same functions, same
places as the show (sx() is where a lamp of the ceiling lies on the screen), and black in every hole of the record.
"""
import math
from functools import lru_cache
from typing import NamedTuple

import numpy as np

from .. import screen as S
from . import type_shit as show
from .type_shit import EMBER, STEP, WHITE, ease, fade, moved, sec, since, thrown, void

W, H, X, Y = S.W, S.H, S.X, S.Y

# One number for each lamp, 0..1, is a drawing; these make it light: dull metal, then hot, then white.
GREEN = S.ramp(S.full(X / W + 0.5), (0, (0, 0, 0)), (0.62, (0.0, 0.80, 0.066)), (0.82, (0.5, 1.0, 0.03)), (1, WHITE))[0]
RED = S.ramp(S.full(X / W + 0.5), (0, (0, 0, 0)), (0.66, (0.95, 0.011, 0.0)), (0.84, (1.0, 0.17, 0.02)), (1, WHITE))[0]


def sx(px):
    """Where the lamp px of the ceiling (0 at the crowd's left .. 199) lies on the screen."""
    return (px - 99.5) * 2.56


def light(r, v, table=GREEN):
    r.screen = S.look_up(v, table)


def top(v, at, more):
    v[at] = np.maximum(v[at], more)


# ── the typeface: typewriter slabs, drawn here because they have to survive being pulled to any width ─────────────

PAD = 24                                             # pixels around a letter for its light


def _glyph(c, w, h, bx, by, gx, gy):
    """How far each point is from the edge of a letter. bx: how thick upright strokes are, by: level ones."""
    l, r, t, b = -w / 2, w / 2, h / 2, -h / 2
    thin, foot = max(3.0, by * 0.72), min(bx * 0.5, w * 0.11)
    if c in "HNMUXVKY":                                   # two feet side by side: they either stand well apart or are short
        foot = max(2.0, min(foot, (w * 0.88 - 2 * bx) / 4))
    xy = (gx, gy)

    def bar(x0, x1, y0, y1):
        return S.box((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, 0.0, xy)

    def stem(x, y0=b, y1=t, head=True, sole=True, out=foot):          # x: its left side
        d = bar(x, x + bx, y0, y1)
        if sole:
            d = np.minimum(d, bar(x - out, x + bx + out, y0, y0 + thin))
        if head:
            d = np.minimum(d, bar(x - out, x + bx + out, y1 - thin, y1))
        return d

    def slant(x0, y0, x1, y1, k=1.0):                                 # x: the middle of its ends
        q = bx * k / 2
        return S.poly([(x0 - q, y0), (x0 + q, y0), (x1 + q, y1), (x1 - q, y1)], xy)

    def bowl(x0, x1, y0, y1):                                         # a ring with round corners
        e = min(x1 - x0, y1 - y0) * 0.42
        a = S.box((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, e, xy)
        i = S.box((x0 + x1) / 2, (y0 + y1) / 2, max(1, x1 - x0 - 2 * bx), max(1, y1 - y0 - 2 * by), max(0.5, e - (bx + by) / 2.6), xy)
        return np.maximum(a, -i)

    def cap(x, y):                                                    # a serif over the end of a slant
        q = bx / 2 + foot
        return bar(max(l, x - q), min(r, x + q), y - thin / 2, y + thin / 2)
    li, ri, s = l + foot, r - foot - bx, thin / 2                      # where stems stand; middles of serifs
    both = lambda *d: np.minimum.reduce(np.broadcast_arrays(*d))      # noqa: E731
    if c == "T":
        return both(bar(l, r, t - by, t), stem(-bx / 2, head=False, out=foot * 1.3), bar(l, l + thin, t - by * 2, t), bar(r - thin, r, t - by * 2, t))
    if c == "Y":
        a = w / 2 - bx / 2 - foot
        return both(slant(-a, t, 0, -0.10 * h, 0.9), slant(a, t, 0, -0.10 * h, 0.9), stem(-bx / 2, y1=-0.02 * h, head=False, out=foot * 1.3), cap(-a, t - s), cap(a, t - s))
    if c == "P":
        return both(stem(li, head=False), bar(l, 0, t - thin, t), np.maximum(bowl(li - bx, r, -0.10 * h, t), li - gx))
    if c == "R":
        return both(stem(li, head=False), bar(l, 0, t - thin, t), np.maximum(bowl(li - bx, r - 0.05 * w, -0.06 * h, t), li - gx), slant(0.02 * w, -0.02 * h, r - bx / 2 - foot, b), cap(r - bx / 2 - foot, b + s))
    if c == "D":
        return both(stem(li, head=False, sole=False), bar(l, 0, t - thin, t), bar(l, 0, b, b + thin), np.maximum(bowl(li - bx, r, b, t), li - gx))
    if c == "B":
        return both(stem(li, head=False, sole=False), bar(l, 0, t - thin, t), bar(l, 0, b, b + thin), np.maximum(both(bowl(li - bx, r - 0.06 * w, -by / 2, t), bowl(li - bx, r, b, by / 2)), li - gx))
    if c in "EFZL":
        up = bar(l, l + thin, t - by * 2, t) if c == "Z" else bar(r - thin, r, t - by * 2, t)
        down = bar(r - thin, r, b, b + by * 2)
        if c == "Z":
            return both(bar(l, r, t - by, t), bar(l, r, b, b + by), up, down, slant(r - bx / 2, t, l + bx / 2, b))
        if c == "L":
            return both(stem(li, sole=False), bar(l, r, b, b + by), bar(r - thin, r, b, b + by * 2.2))
        mid = both(bar(li, 0.18 * w, -by / 2, by / 2), bar(0.18 * w - thin, 0.18 * w, -by, by))
        d = both(bar(li, li + bx, b, t), bar(l, r, t - by, t), up, mid)
        return both(d, bar(l, r, b, b + by), down) if c == "E" else both(d, bar(l, li + bx + foot, b, b + thin))
    if c in "HNMU":
        if c == "H":
            return both(stem(li), stem(ri), bar(li, ri, -by / 2, by / 2))
        if c == "N":
            return both(stem(li, out=foot), stem(ri, sole=False), slant(li + bx / 2, t, ri + bx / 2, b))
        if c == "M":
            return both(stem(li), stem(ri), slant(li + bx / 2, t, 0, -0.12 * h, 0.8), slant(ri + bx / 2, t, 0, -0.12 * h, 0.8))
        return both(stem(li, y0=0, sole=False), stem(ri, y0=0, sole=False), np.maximum(bowl(li, ri + bx, b, t + h), gy - 2))
    if c in "XVKW":
        a = w / 2 - bx / 2 - foot
        if c == "X":
            return both(slant(-a, t, a, b), slant(a, t, -a, b), cap(-a, t - s), cap(a, t - s), cap(-a, b + s), cap(a, b + s))
        if c == "V":
            return both(slant(-a, t, 0, b), slant(a, t, 0, b), cap(-a, t - s), cap(a, t - s))
        if c == "W":
            return both(slant(-a, t, -a * 0.5, b, 0.8), slant(0, t * 0.6, -a * 0.5, b, 0.8), slant(0, t * 0.6, a * 0.5, b, 0.8), slant(a, t, a * 0.5, b, 0.8), cap(-a, t - s), cap(a, t - s))
        return both(stem(li), slant(a, t, li + bx, 0.0), slant(li + bx * 1.3, 0.08 * h, a, b), cap(a, t - s), cap(a, b + s))
    if c == "S":
        a, z = bowl(l, r, -by / 2, t), bowl(l, r, b, by / 2)
        a = np.maximum(a, -both(bar(0, r + 9, by / 2, t - by - h * 0.07), bar(r - bx, r + 9, -by, by * 1.1)))        # open on the right above,
        z = np.maximum(z, -both(bar(l - 9, 0, b + by + h * 0.07, -by / 2), bar(l - 9, l + bx, -by * 1.1, by)))      # on the left below
        return both(a, z, bar(r - thin, r, t - by - h * 0.09, t), bar(l, l + thin, b, b + by + h * 0.09))
    if c in "OQ":
        d = bowl(l, r, b, t)
        return both(d, slant(0, b + 0.3 * h, r - bx / 2, b)) if c == "Q" else d
    if c == "8":
        return both(bowl(l + 0.05 * w, r - 0.05 * w, -by / 2, t), bowl(l, r, b, by / 2))
    if c == "*":                                                       # six arms, wider toward their ends
        out = None
        for k in range(6):
            ca, sa = math.cos(k * math.pi / 3 + math.pi / 2), math.sin(k * math.pi / 3 + math.pi / 2)
            n, f = min(bx * 0.24, h * 0.07), min(bx * 0.62, h * 0.17)
            d = S.poly([(-sa * n, ca * n), (ca * w / 2 - sa * f, sa * h / 2 + ca * f), (ca * w / 2 + sa * f, sa * h / 2 - ca * f), (sa * n, -ca * n)], xy)
            out = d if out is None else np.minimum(out, d)
        return np.minimum(out, S.disc(0, 0, min(bx * 0.5, h * 0.2), xy))
    if c == "+":
        return both(bar(l, r, -by / 2, by / 2), bar(-bx / 2, bx / 2, b * 0.8, t * 0.8))
    if c == "=":
        return both(bar(l, r, h * 0.12, h * 0.12 + by), bar(l, r, -h * 0.12 - by, -h * 0.12))
    if c == "#":
        return both(slant(-w * 0.12, t, -w * 0.28, b, 0.8), slant(w * 0.28, t, w * 0.12, b, 0.8), bar(l, r, h * 0.12, h * 0.12 + by * 0.8), bar(l, r, -h * 0.12 - by * 0.8, -h * 0.12))
    if c == "7":
        return both(bar(l, r, t - by, t), bar(l, l + thin, t - by * 2, t), slant(r - bx / 2, t, -0.1 * w, b))
    if c == "4":
        return both(bar(0.12 * w, 0.12 * w + bx, b, t), bar(l, r, b + 0.24 * h, b + 0.24 * h + by), slant(0.12 * w + bx / 2, t, l + bx / 2, b + 0.24 * h), bar(-0.05 * w, 0.29 * w + bx, b, b + thin))
    return bar(l, r, b, b + by)


class Cut(NamedTuple):
    """A letter as it lies in the case: its distances and which way its edges look."""
    d: np.ndarray
    nx: np.ndarray
    ny: np.ndarray


@lru_cache(maxsize=1200)
def cut(c, w, h, bx=None, by=None, round_=3) -> Cut:
    """w and h in whole pixels; the canvas is PAD larger on each side. The slope of the metal is round_ pixels wide."""
    bx = bx or max(5, w * 0.25)
    by = by or max(4, min(h * 0.2, bx * 0.9))
    gx = np.arange(w + 2 * PAD, dtype=np.float32)[None, :] - (w + 2 * PAD - 1) / 2
    gy = (h + 2 * PAD - 1) / 2 - np.arange(h + 2 * PAD, dtype=np.float32)[:, None]
    d = np.asarray(_glyph(c, w, h, bx, by, gx, gy), np.float32) - 0.5      # half a pixel fatter: no seams where parts meet
    hill = S.blur(np.clip(0.5 - d, 0, 1), round_)
    ny, nx = np.gradient(hill)
    k = 2.2 * round_
    return Cut(d, -nx * k, ny * k)


class Placed(NamedTuple):
    at: tuple                                        # which part of the screen
    x: np.ndarray
    y: np.ndarray
    d: np.ndarray
    nx: np.ndarray
    ny: np.ndarray


def place(t: Cut, x=0.0, y=0.0, s=1.0, turn=0.0, sy=None, edges=True):
    """The letter with its middle at (x, y), larger by s, turned. None when it is outside."""
    h, w = t.d.shape
    sy = s if sy is None else sy
    if s == 1 and sy == 1 and not turn:
        i, j = round(x + (W - w) / 2), round((H - h) / 2 - y)
        i0, i1, j0, j1 = max(0, i), min(W, i + w), max(0, j), min(H, j + h)
        if i0 >= i1 or j0 >= j1:
            return None
        at, cell = (slice(j0, j1), slice(i0, i1)), (slice(j0 - j, j1 - j), slice(i0 - i, i1 - i))
        return Placed(at, X[:, i0:i1], Y[j0:j1], t.d[cell], t.nx[cell], t.ny[cell])
    c, q = math.cos(turn), math.sin(turn)
    rx, ry = (abs(c) * w * s + abs(q) * h * sy) / 2, (abs(q) * w * s + abs(c) * h * sy) / 2
    i0, i1 = max(0, int(x - rx + W / 2)), min(W, int(x + rx + W / 2) + 1)
    j0, j1 = max(0, int(H / 2 - y - ry)), min(H, int(H / 2 - y + ry) + 1)
    if i0 >= i1 or j0 >= j1:
        return None
    px, py = X[:, i0:i1], Y[j0:j1]
    gx, gy = px - x, py - y
    if turn:
        gx, gy = gx * c + gy * q, gy * c - gx * q
        u, v = gx / s + (w - 1) / 2, (h - 1) / 2 - gy / sy
        a, b = np.clip(u, 0, w - 1.001), np.clip(v, 0, h - 1.001)
        far = np.hypot(u - a, v - b)
        i, j = a.astype(np.int32), b.astype(np.int32)
        k, fu, fv = j * w + i, a - i, b - j

        def read(z):
            z = z.ravel()
            return (z[k] * (1 - fu) + z[k + 1] * fu) * (1 - fv) + (z[k + w] * (1 - fu) + z[k + w + 1] * fu) * fv
    else:
        u, v = gx[0] / s + (w - 1) / 2, (h - 1) / 2 - gy[:, 0] / sy
        a, b = np.clip(u, 0, w - 1.001), np.clip(v, 0, h - 1.001)
        far = np.hypot((u - a)[None, :], (v - b)[:, None])
        i, j = a.astype(np.int32), b.astype(np.int32)
        fu, fv = (a - i).astype(np.float32), (b - j).astype(np.float32)[:, None]

        def read(z):
            rows = z[j] * (1 - fv) + z[j + 1] * fv
            return rows[:, i] * (1 - fu) + rows[:, i + 1] * fu
    d = (read(t.d) + far * 3) * min(s, sy)
    if not edges:
        return Placed((slice(j0, j1), slice(i0, i1)), px, py, d, None, None)
    nx, ny = read(t.nx), read(t.ny)
    if turn:
        nx, ny = nx * c - ny * q, ny * c + nx * q
    return Placed((slice(j0, j1), slice(i0, i1)), px, py, d, nx, ny)


def metal(p: Placed, lx, ly=20.0, power=1.0, face=0.25, reach=170.0):
    """Cast metal in the dark, with one lamp at (lx, ly): the edges that look toward it shine, the ones that look away are black."""
    dx, dy = lx - p.x, ly - p.y
    far = np.sqrt(dx * dx + dy * dy + 500.0)
    edge = (p.nx * dx + p.ny * dy) / far
    return np.clip(0.5 - p.d, 0, 1) * np.clip(face + edge * 1.5, 0.04, 1.6) * (power * np.exp(-far / reach))


def ink(p: Placed):
    return np.clip(0.5 - p.d, 0, 1)


GRIT = S.noise(X / 2.3, Y / 2.3, seed=9)
INKED = (0.70 + 0.30 * S.ease(S.noise(X / 2.6 + 3, Y / 9, seed=4) * 0.7 + GRIT * 0.3, 0.25, 0.6)).astype(np.float32)       # a ribbon never inks evenly


def rows_of(n, much):
    """The broken type of the ceiling, strip by strip: here in eight bands."""
    return np.repeat(show.GLITCH * much * 2.56, H // 8)


def torn(v, shift):
    """Every row moved by its own whole number of pixels."""
    shift = np.round(np.asarray(shift)).astype(int)
    out = np.zeros_like(v)
    for a in range(0, H, 8):
        k = int(shift[a])
        if k >= 0:
            out[a:a + 8, k:] = v[a:a + 8, :W - k]
        else:
            out[a:a + 8, :k] = v[a:a + 8, -k:]
    return out


# ── what the scenes share ─────────────────────────────────────────────────────────────────

CASE = "KXNRHZ#VD8+BUL4F"                            # the letters that are not in the title: they never make a word


@lru_cache(maxsize=256)
def mark(k, w, h, big=2.2):
    """A printed cell seen from too close: some corner of some letter. Never readable, always type."""
    r = np.random.default_rng(100 + k)
    for _ in range(20):
        t = cut(CASE[r.integers(len(CASE))], int(w * big), int(h * big * 0.8), int(w * big * 0.26))
        d = np.rot90(t.d, r.integers(4)) if w == h else t.d
        j, i = r.integers(PAD, d.shape[0] - PAD - h + 1), r.integers(PAD, d.shape[1] - PAD - w + 1)
        m = np.clip(0.5 - d[j:j + h, i:i + w], 0, 1)
        if 0.38 < m.mean() < 0.62:
            break
    return m


def stick(v, patch, x, y, gain=1.0):
    """A small drawing onto the screen, its middle at (x, y)."""
    h, w = patch.shape
    i, j = round(x + (W - w) / 2), round((H - h) / 2 - y)
    i0, i1, j0, j1 = max(0, i), min(W, i + w), max(0, j), min(H, j + h)
    if i0 < i1 and j0 < j1:
        top(v, (slice(j0, j1), slice(i0, i1)), patch[j0 - j:j1 - j, i0 - i:i1 - i] * gain)


def blink(ago, tau):
    """A flash that stays full for a moment: the lamps are dull to the eye when it only ever falls."""
    return min(1.0, 1.7 * math.exp(-ago / tau)) if ago >= -1e-4 else 0.0


def block(v, x, w, gain, y=0.0, h=64.0):
    """What a strike looks like in its first moment: the whole face of the hammer."""
    if gain > 0.01:
        i0, i1 = max(0, int(x - w / 2 + W / 2)), min(W, int(x + w / 2 + W / 2))
        j0, j1 = max(0, int(H / 2 - y - h / 2)), min(H, int(H / 2 - y + h / 2))
        v[j0:j1, i0:i1] = np.maximum(v[j0:j1, i0:i1], gain)


def coming(v, c, x, w, h, until, lead=0.09, y=0.0, y0=0.0, power=0.55):
    """A type hammer on its way to the glass: small and dark, then there. until: seconds to the strike."""
    if 0 < until < lead:
        k = 1 - until / lead
        s = 0.16 + 0.84 * k ** 2.2
        p = place(cut(c, w, h), x, y0 + (y - y0) * k, s)
        if p:
            top(v, p.at, metal(p, x, 60, power * (0.4 + 0.6 * k), 0.12, 400))


def following(times, pos):
    """(number, seconds until) of the next of these moments."""
    i = int(np.searchsorted(times, pos + 1e-4, "right"))
    return (i, times[i] - pos) if i < len(times) else (-1, 1e3)


def printed(v, sheet, pos, h, keep, takes=0.16, up=1, seed=0, half=None, lamp=1.0):
    """The line being typed, and the one before it on its way out of the picture: up is where the ceiling takes it over.
    half: only the cells left (-1) or right (1) of the tear."""
    k, ago = since(sheet.feeds, pos)
    wide = sheet.wide * 2.56
    n, hit = since(sheet.times, pos)
    where = sx(4 + (sheet.at[round(float(sheet.times[n]), 4)] + 0.5) * sheet.wide - 0.5) if n >= 0 else 0
    flash = float(fade(hit, 0.09)) * lamp
    e = float(thrown(ago / takes))
    for line, y in ((k, 0.0), (k - 1, 64.0 * e * up)):
        if line < 0 or abs(y) >= 63:
            continue
        for col in np.flatnonzero(sheet.when[line + 9] <= pos + 1e-4):
            x = sx(4 + (col + 0.5) * sheet.wide - 0.5)
            if half and (x > TORN) != (half > 0):
                continue
            near = math.exp(-abs(x - where) / 55) * flash
            wet = 0.42 + 0.58 * float(fade(pos - sheet.when[line + 9, col], 0.5))
            stick(v, mark(seed + line * 31 + int(col) * 7, int(wide - 5), h), x, y, min(0.84, keep * wet * (1 + 2.2 * near)))
    return where, hit


def struck(v, where, hit, wide, h=64, tau=0.03, gain=1.0):
    if hit < 0.2:
        block(v, where, wide, gain * 0.84 * blink(hit, tau), 0, h)


def strike(v, p, x, wide, ago, tau=0.04):
    """The first moment of a big letter: the face of the hammer hot, and the letter in it white."""
    if 0 <= ago < 0.3:
        block(v, x, wide, 0.8 * blink(ago, tau * 0.6))
        top(v, p.at, ink(p) * blink(ago, tau * 1.4))


def kicked(v, dx, dy):
    """The glass jumps under a blow."""
    dx, dy = round(dx), round(dy)
    return np.roll(v, (dy, dx), (0, 1)) if dx or dy else v


@lru_cache(maxsize=8)
def _pieces(n, seed, flat):
    which, edge, mid = S.shards(n, seed, flat)
    boxes = []
    for k in range(n):
        j, i = np.nonzero(which == k)
        boxes.append((j.min(), j.max() + 1, i.min(), i.max() + 1) if len(j) else None)
    return which, edge, mid, boxes


def shrapnel(v, age, n=26, seed=5, heart=0.0, speed=520.0, grow=1.2, fall=0.0, spin=5.0, flat=1.2, slow=2.5):
    """What was drawn, broken into pieces that fly: away from `heart`, turning, and toward us. They glint as they turn."""
    which, edge, mid, boxes = _pieces(n, seed, flat)
    dice, out = S.dice(300 + seed, 5, n), S.field()
    way = (1 - math.exp(-slow * age)) / slow
    for k in range(n):
        if boxes[k] is None:
            continue
        j0, j1, i0, i1 = boxes[k]
        crop = v[j0:j1, i0:i1]
        if crop.max() < 0.02:
            continue
        dx, dy = mid[k, 0] - heart, mid[k, 1] + 30 * (dice[0, k] - 0.5)
        far = math.hypot(dx, dy * 3) + 20
        x = (i0 + i1 - W) / 2 + dx / far * speed * way * (0.4 + dice[1, k]) + dx * way * 1.5
        y = (H - j0 - j1) / 2 + dy / far * speed * 0.6 * way * (0.3 + dice[2, k]) - fall * age * age / 2
        turn, s = spin * (dice[3, k] - 0.5) * 2 * way * 1.6, 1 + grow * way * (0.3 + 1.4 * dice[4, k])
        c, q = math.cos(turn), math.sin(turn)
        h, w = j1 - j0 + 2, i1 - i0 + 2
        rx, ry = (abs(c) * w + abs(q) * h) * s / 2, (abs(q) * w + abs(c) * h) * s / 2
        a0, a1 = max(0, int(x - rx + W / 2)), min(W, int(x + rx + W / 2) + 1)
        b0, b1 = max(0, int(H / 2 - y - ry)), min(H, int(H / 2 - y + ry) + 1)
        if a0 >= a1 or b0 >= b1:
            continue
        crop = np.pad(crop * ((which[j0:j1, i0:i1] == k) & 1) * np.clip(edge[j0:j1, i0:i1] - 0.4, 0, 1), 1)
        gx, gy = (X[:, a0:a1] - x) / s, (Y[b0:b1] - y) / s
        a, b = gx * c + gy * q + (w - 1) / 2, (h - 1) / 2 - gy * c + gx * q
        ok = (a >= 0) & (b >= 0) & (a < w - 1) & (b < h - 1)
        a, b = np.clip(a, 0, w - 1.001), np.clip(b, 0, h - 1.001)
        i, j = a.astype(np.int32), b.astype(np.int32)
        fu, fv, m, z = a - i, b - j, j * w + i, crop.ravel()
        val = ((z[m] * (1 - fu) + z[m + 1] * fu) * (1 - fv) + (z[m + w] * (1 - fu) + z[m + w + 1] * fu) * fv) * ok
        top(out, (slice(b0, b1), slice(a0, a1)), val * (0.62 + 0.38 * math.cos(turn * 3 + 6 * dice[2, k] * way)))
    return out


def mirror(d, n, seed, much, only=1.0, flat=1.2):
    """A letter in a broken mirror: every piece of the glass shows it from somewhere else, some show nothing."""
    which, edge, _, _ = _pieces(n, 11, flat)
    r = S.dice(700 + seed, 3, n)
    dx, dy = np.round((r[0] - 0.5) * 2 * much).astype(np.int32)[which], np.round((r[1] - 0.5) * much * 0.35).astype(np.int32)[which]
    j, i = np.clip(ROWS + dy, 0, H - 1), np.clip(COLS + dx, 0, W - 1)
    return d.ravel()[j * W + i] * ((edge > 1.3) & (r[2][which] < only)), edge


ROWS, COLS = np.mgrid[0:H, 0:W].astype(np.int32)


# ══ INTRO ══════════════════════════════════════════════════════════════════════════════════

def first_words(q, m, r):
    """Somebody presses a key in the dark, without a ribbon: one sees a hammer for a moment, and nothing stays."""
    v = S.field()
    for i, t in enumerate(show.INTRO.times):
        ago = m.pos - t
        x = sx(4 + (show.INTRO.at[round(float(t), 4)] + 0.5) * 12 - 0.5)
        if 0 <= ago < 0.5:
            p = place(cut(CASE[i * 5 % len(CASE)], 30, 44), x, 0, 1 - 0.25 * float(ease(ago / 0.35)))
            top(v, p.at, metal(p, x - 26, 30, 1.5 * float(fade(ago, 0.12)), 0.1))
    light(r, v)


@lru_cache(maxsize=2)
def basket_wall(shift=0):
    """All the type of the machine, side by side: (distances, nx, ny) of the whole screen."""
    d, nx, ny = S.field(99), S.field(), S.field()
    for i in range(10):
        p = place(cut(CASE[(i * 3 + shift) % 14], 46, 78, 14), (i - 4.5) * 57, -4 if i % 2 else 5)
        if p:
            near = p.d < d[p.at]
            d[p.at], nx[p.at], ny[p.at] = np.where(near, p.d, d[p.at]), np.where(near, p.nx, nx[p.at]), np.where(near, p.ny, ny[p.at])
    return Placed((slice(0, H), slice(0, W)), X, Y, d, nx, ny)


def power(q, m, r):
    """The stab: a lamp flares behind the wall of type. Then the fill walks along it, piece by piece, and all of it, and out."""
    n, ago = since(show.POWER, m.pos)
    x = (0, -190, 0, 190, 0)[max(0, n)]
    v = metal(basket_wall(), x, 60 if n == 0 else -70, (1.1, 1.3, 1.3, 1.3, 1.6)[max(0, n)] * float(fade(ago, 0.13 if n < 4 else 0.2)), 0.08, (90, 110, 110, 110, 600)[max(0, n)])
    light(r, v)


def the_cursor(v, m, x, w=16, level=0.62):
    if m.phase(1) < 0.5:
        block(v, x, w, level, -2, 48)


def waiting(q, m, r):
    """A cursor waits in the dark."""
    v = S.field()
    if m.pos > 5.8:
        the_cursor(v, m, sx(4 + 5.5))
    light(r, v)


TITLE_X = [sx(3 + 21.6 * (i + (i > 3)) + 8.5) for i in range(8)]
TITLE = "TYPESH*T"


def title(q, m, r):
    """The title, a cry of the voice for each letter. A hammer comes, strikes, and its flash is the lamp for the ones that
    already stand there. The fill takes them away again, two with each hit."""
    v = S.field()
    n, ago = since(show.TITLE_T, m.pos)
    back, hit = since(show.FILL_T, m.pos)
    left = 8 - 2 * (back + 1)
    flash = float(fade(ago, 0.16))
    lx, power_ = (TITLE_X[n], 0.42 + 1.3 * flash) if n >= 0 else (0, 0)
    for i in range(min(n + 1, left)):
        p = place(cut(TITLE[i], 45, 58, 13), TITLE_X[i], 0)
        top(v, p.at, metal(p, lx, 26 + 30 * (i == n), power_, 0.42, 330))
    if 0 <= n and back < 0:
        strike(v, place(cut(TITLE[n], 45, 58, 13), TITLE_X[n], 0), TITLE_X[n], 52, ago)
    if back >= 0:                                      # the backspace: they flare up and are gone
        for i in (left, left + 1):
            p = place(cut(TITLE[i], 45, 58, 13), TITLE_X[i], 0)
            top(v, p.at, ink(p) * float(fade(hit, 0.07)))
    elif n < 7:
        k, until = following(show.TITLE_T, m.pos)
        coming(v, TITLE[k], TITLE_X[k], 45, 58, until)
        if until > 0.09 and ago > 0.2:
            the_cursor(v, m, TITLE_X[k] - 14, 12, 0.4)
    light(r, kicked(v, 0, 2 * (ago < 0.05)))


# ══ VERSE A: ink ═══════════════════════════════════════════════════════════════════════════

def typing(q, m, r):
    """One mark for each syllable, too close to read. At the bar line the line goes up, and the ceiling takes it over."""
    v = S.field()
    where, hit = printed(v, show.VERSE, m.pos, 46, 0.5)
    v *= INKED
    struck(v, where, hit, 28, 50)
    light(r, v)


def typing_loud(q, m, r):
    """The same hands, angry: twice as wide, as high as the glass, and one sees each hammer come down from the ceiling. The last
    half bar rips the sheet out, a jerk upward with each hit."""
    v = S.field()
    sheet = show.VERSE_BIG
    where, hit = printed(v, sheet, m.pos, 62, 0.55, 0.2, seed=400)
    v *= INKED
    out = m.pos - sec(17, 8)
    if out > 0:
        n, ago = since(np.array([sec(17, 8), sec(17, 12), sec(17, 14), sec(17, 15)]), m.pos)
        v = S.slide(v, 0, 17 * n + 17 * float(thrown(ago / 0.12))) * (1 + 1.2 * float(fade(ago, 0.08)))
    else:
        struck(v, where, hit, 58)
        n, until = following(sheet.times, m.pos)
        if 0 < until < 0.085:
            coming(v, CASE[n * 7 % 16], sx(4 + (sheet.at[round(float(sheet.times[n]), 4)] + 0.5) * 24 - 0.5), 50, 60, until, 0.085, 0, 44, 0.8)
    light(r, v)


# ══ BUILD A: into the letter ═══════════════════════════════════════════════════════════════

PAGE_LINES, PAGE_W = 20, 32


@lru_cache(maxsize=1)
def page():
    """A sheet full of nonsense: distances, 16 columns of 32 and 20 lines of 56 pixels. It repeats at its ends."""
    rng = np.random.default_rng(21)
    d = np.full((PAGE_LINES * 56, 512), 60, np.float32)
    for line in range(PAGE_LINES):
        for col in range(16):
            t = cut(CASE[rng.integers(16)], 26, 42, 8).d[PAD - 7:-PAD + 7, PAD - 3:-PAD + 3]
            d[line * 56:(line + 1) * 56, col * 32:(col + 1) * 32] = t
    return d


def lens(x, y, z):
    """The page through a lens over (x, y) of it that enlarges z times: (ink 0..1, line of the page, place in the line 0..1). The
    fibres of the paper grow with it."""
    d = page()
    px, py = X[0] / z + x, y - Y[:, 0] / z
    u, v = px % 512, py % len(d)
    i, j = u.astype(np.int32), v.astype(np.int32)
    fu, fv = (u - i).astype(np.float32), (v - j).astype(np.float32)[:, None]
    i1, j1 = (i + 1) % 512, (j + 1) % len(d)
    a = d[j] * (1 - fv) + d[j1] * fv
    grain = 0.66 + 0.34 * S.noise(px[None, :] / 5, py[:, None] / 1.3, seed=6) + 0.22 * (S.noise(px[None, :] / 1.1, py[:, None] / 0.5, seed=7) - 0.5)
    return np.clip(0.5 - (a[:, i] * (1 - fu) + a[:, i1] * fu) * z, 0, 1) * grain, np.floor(py / 56)[:, None], px[None, :] / 512


@lru_cache(maxsize=1)
def deepest():
    """The place of the page that is nothing but ink for as far as the lens sees at the end: (x, y)."""
    d = page()
    long = np.max([np.roll(d, k, 1) for k in range(-11, 12, 2)], 0)
    deep = np.max([np.roll(long, k, 0) for k in (-2, -1, 0, 1, 2)], 0)
    j, i = np.unravel_index(deep.argmin(), deep.shape)
    return float(i), float(j)




def _zoom(u):
    return math.exp(2.9 * float(ease(u, 0.15, 1.05)) ** 1.2)


@lru_cache(maxsize=1)
def stems():
    """Where the lens stands over each line: always about as much ink as paper, never the same column twice in a row. The picture
    then stays equally bright while it jumps, or it would only flicker."""
    feeds, d, out = show.MACHINE.feeds, page() < 0, []
    for k, t in enumerate(feeds):
        half = 256 / _zoom((t - feeds[0]) / (4 * BAR) + 0.01)
        band = d[k * 56 + 28 - min(28, max(2, int(half / 8))):k * 56 + 28 + max(2, int(half / 8))].mean(0)
        cost = [abs(np.take(band, np.arange(int(x - half), int(x + half)), mode="wrap").mean() - 0.5) + 0.3 * (k > 0 and abs(x - out[-1]) < 40) for x in range(40, 472, 8)]
        out.append(40 + 8 * int(np.argmin(cost)))
    return out


def runaway(q, m, r):
    """The machine types by itself, and a lens goes down to the page: 1, 2, 4, 8 lines a bar, and each time closer, until the
    letters are too big to be letters and the last one is only ink. Then the white of the hit."""
    feeds = show.MACHINE.feeds
    k, ago = since(feeds, m.pos)
    n, knock = since(show.PULSE, m.pos)
    bar = min(3, int(q.bar))
    e = float(thrown(ago / 0.13))
    typed = min(1.0, (m.pos - feeds[k]) / (BAR / (1, 2, 4, 8)[bar]))                       # how far this line is written
    z = _zoom(q.u)
    follow = 512 * (typed if e >= 1 or k == 0 else typed + (1 - typed) * (1 - e))
    x = 256 + (follow - 256) * float(ease(q.bar, 0.7, 1.7)) * 0.9
    y = (k + e - 0.5) * 56
    if bar >= 2:                                       # too fast to follow: another place of the page with each line
        x = stems()[k - 1] + (stems()[k] - stems()[k - 1]) * e
    if k == len(feeds) - 1:                            # the last one goes to the bottom of a letter
        dx, dy = deepest()
        x, y, z = x + (dx - x) * e, dy - 14 * (1 - e), z * (1 + 0.5 * typed)
    x += (4 + 8 * q.u) / z * float(fade(knock, 0.07)) * (1 if n % 2 else -1)
    v, line, u = lens(x, y, z)
    if bar < 2:
        cell = math.floor(typed * 16)
        now = line == k
        v = v * np.where(line < k, 0.30, now * (u < (cell + 1) / 16) * (0.42 + 0.6 * np.exp(-np.abs(u - (cell + 0.5) / 16) * 22) * float(fade((typed * 16) % 1, 0.6))))
    else:
        v = v * (0.44 + 0.18 * q.u)
    light(r, np.minimum(v, 0.66 if bar >= 2 else 0.84))


BAR = show.BAR


def kill_a(q, m, r):
    """White, nothing. Then the cursor, on the glass and over the crowd at once; it takes a step at each lonely note."""
    s, v = q.bar * BAR, S.field()
    if s < 0.4:
        v[:] = blink(s, 0.06)
    n, ago = since(np.array([59.349, 60.121]), m.pos)
    if s > 0.6:
        x = sx(4 + (7 + n + 1) * 12 + 5.5)
        if m.phase(1) < 0.5 or 0 <= ago < 0.2:
            block(v, x, 22, 0.62 + 0.38 * float(fade(ago, 0.08)) * (n >= 0), -1, 54)
    light(r, v)


# ══ THE PAPER ══════════════════════════════════════════════════════════════════════════════

TORN = sx(show.TEAR[0])                               # where the tear of the ceiling begins, over the booth
_zig = np.interp(-Y[:, 0], np.linspace(-32, 32, 9), TORN + np.array([0, 13, -7, 16, 3, -14, 9, -10, 4]))[:, None].astype(np.float32)
TEAR = np.abs(X - _zig)
PULP = (0.72 + 0.28 * S.noise(X / 26, Y / 4, seed=3) + 0.18 * (GRIT - 0.5)).astype(np.float32)
_place = np.random.default_rng(8)
PRESS = [((-1) ** k * (18 + 11 * k) * (0.6 + 0.7 * _place.random()) + TORN * 0.6, 9 * (_place.random() - 0.5), 34 + 2 * k, 50 + int(1.6 * k)) for k in range(len(show.PUNCH))]


@lru_cache(maxsize=24)
def dents(n):
    """What the first n blows left in the paper."""
    if n <= 0:
        return S.field()
    x, y, w, h = PRESS[n - 1]
    out, p = dents(n - 1).copy(), place(cut(CASE[(n - 1) * 5 % 16], w, h), x, y)
    top(out, p.at, S.stroke(p.d, 2.5, 1.5) * 0.55)
    return out


def new_paper(q, m, r):
    """A blank sheet with a light behind it. The voice comes back and hammers against it from the other side: one sees the
    shadow of each letter come close, get sharp, and leave a dent. In the middle the paper begins to give."""
    fed = min(1.0, 8.6 * float(ease(q.bar, 0, 1.6)) / 0.9)
    n = int(np.searchsorted(show.PUNCH, m.pos + 1e-4))
    glow = (0.10 + 0.34 * q.u ** 1.3) * PULP
    shade = dents(n)
    for k in range(max(0, n - 3), min(len(PRESS), n + 1)):
        ago = m.pos - show.PUNCH[k]
        if -0.14 < ago < 0.45:
            away = (-ago / 0.14) ** 1.3 if ago < 0 else float(ease(ago / 0.45)) ** 1.2         # how far from the paper it is
            x, y, w, h = PRESS[k]
            p = place(cut(CASE[k * 5 % 16], w, h), x, y, 1 + 0.35 * away, edges=False)
            if p:
                shade = shade.copy() if shade is dents(n) else shade
                top(shade, p.at, S.fill(p.d, 1 + 26 * away) * (1 - 0.9 * away))
    ago = m.pos - show.PUNCH[n - 1] if n else 9
    v = glow * (1 - 0.94 * shade) * (1 + 0.22 * float(fade(ago, 0.09)))
    if n:
        half = 0.8 + 3.2 * n / len(PRESS)
        v = np.where(TEAR < half, 0.0, v)
        v = np.maximum(v, np.exp(-np.maximum(0, TEAR - half) / 2) * (0.3 + 0.5 * float(fade(ago, 0.12))) * (n / len(PRESS)))
    edge = 32 - 64 * (1 - fed) - Y                     # it comes up from below, and goes on over the crowd
    v = v * (edge > 0) + 0.7 * np.exp(-np.abs(edge) / 1.6) * (fed < 1)
    light(r, v)


def breath_1(q, m, r):
    """The paper is dark. Only the crack glows; then it is white."""
    hot = m.pos >= 68.764
    light(r, np.clip((9 if hot else 5) - TEAR, 0, 1) * (1.0 if hot else 0.5))


# ══ DROP 1: the metal behind it ════════════════════════════════════════════════════════════

RIP_C = "KXHNRZ"


def rip(q, m, r):
    """The paper tears open where the ceiling does, a jerk with each hit, and behind it there it is: the metal, one letter
    in the hole, wider each time, until it is as wide as the glass."""
    if void(m.pos):
        return
    n, ago = since(show.RIP_T, m.pos)
    w0, w1 = show.RIP_W[n] * 2.56, show.RIP_W[n + 1] * 2.56
    half = w0 + (w1 - w0) * float(thrown(ago / 0.14))
    white = float(fade(ago, 0.09 if n < 2 else 0.05))
    d = TEAR - half
    v = S.field()
    mid = TORN * (1 - min(1, half / 200))
    if n:
        wide = int(max(16, min(430, 2 * w1 - 26)))
        p = place(cut(RIP_C[n], wide, 60, int(max(6, min(70, wide * 0.24)))), mid, 0)
        top(v, p.at, metal(p, mid + (-1) ** n * wide * 0.4, 26, 0.75 + 0.9 * float(fade(ago, 0.13)), 0.30, 400) * (d[p.at] < -3))
        v = kicked(v, 0, 2 * (ago < 0.05))
    paper = (d > 0) * (PULP * 0.36 * (1 - white) + min(1.0, 1.3 * white))
    v = np.maximum(v, np.maximum(paper, np.exp(-np.abs(d - 1) / 2.2) * 0.95))
    light(r, v)


PACK = "KXNRHZDVB"


def face(i):
    return PACK[i % len(PACK)]


def basket(q, m, r):
    """Every kick is one enormous letter against the glass, where the arm over the crowd points to; one sees it come. The
    bass throws the light from one side of it to the other. Every backbeat all the type of the machine at once, white."""
    if void(m.pos):
        return
    v = S.field()
    i, kick = since(show.KICKS, m.pos)
    _, back = since(show.BACKS, m.pos)
    k, until = following(show.KICKS, m.pos)
    w = m.last("wub")
    spot = lambda n: float(show.ARMS[n % len(show.ARMS)]) * 6.2      # noqa: E731
    x = spot(i)
    p = place(cut(face(i), 124, 104, 34), x, 0, 1.06 - 0.12 * float(ease(kick / 0.3)))
    if p and until > 0.03:
        lamp = x + (130 if w[0] % 2 else -130)
        top(v, p.at, metal(p, lamp, 20, 0.62 + 0.25 * float(fade(w[1], 0.1)) + 0.9 * float(fade(kick, 0.08)), 0.34, 420))
    coming(v, face(k), spot(k), 124, 104, until, 0.075, power=0.9)
    b = blink(back, 0.055)
    if b > 0.03:
        wall = basket_wall(1)
        v = np.maximum(v * (1 - b), ink(wall) * b)
    light(r, kicked(v, 0, 3 * (kick < 0.04)))


@lru_cache(maxsize=16)
def case(shift, w=112, h=62, pitch=128, bx=30):
    """A row of big letters, 1024 wide, that repeats: its light on metal, lit from the upper left."""
    out = np.zeros((H, 1024), np.float32)
    d = np.full((H, 1024), 99, np.float32)
    n = 1024 // pitch
    for i in range(n):
        t = cut(PACK[(i * 2 + shift) % 9], w, h, bx)
        a, b = i * pitch + (pitch - w) // 2, PAD - (H - h) // 2
        s = slice(max(0, b), max(0, b) + H)
        z = np.clip(0.5 - t.d[s], 0, 1) * np.clip(0.42 - 0.75 * t.nx[s] + 0.55 * t.ny[s], 0.05, 1.5)
        cols = np.arange(a - PAD, a + w + PAD) % 1024
        out[:, cols] = np.maximum(out[:, cols], z)
        d[:, cols] = np.minimum(d[:, cols], t.d[s])
    return out, np.clip(0.5 - d, 0, 1)


def window(strip, dx, dy=0):
    """The part of a long strip that the screen shows, moved by dx (and dy, wrapped)."""
    i = (np.arange(W) + 256 - round(dx)) % 1024
    out = strip[:, i]
    return np.roll(out, round(dy), 0) if dy else out


def thrown_carriage(q, m, r):
    """The carriage: half the glass, thrown from wall to wall with the one on the ceiling. What it runs over is cut through
    the middle and turned inside out. The backbeat shows in white what is on the other side."""
    if void(m.pos):
        return
    n, kick = since(show.KICKS, m.pos)
    there = np.array([50.0, 150.0])
    c = sx(float(moved(show.KICKS, there, m.pos, 0.12)))
    _, back = since(show.BACKS, m.pos)
    w = m.last("wub")
    lit, solid = case(0)
    on = np.abs(X - c) < 128
    out = window(lit, 0) * 0.42
    out = np.maximum(out, window(solid, 0) * float(fade(back, 0.09)))
    inside = 1 - window(solid, 6 * (w[0] % 3 - 1), 32)
    v = np.where(on, inside * (0.60 + 0.16 * float(fade(w[1], 0.1))), out)
    v = np.where(on & (np.abs(Y) < 1.5), 0, v)          # the cut
    side = 1 if c > sx(float(moved(show.KICKS, there, m.pos - 0.03, 0.12))) else -1
    v = np.where((np.abs(X - c - 126 * side) < 5) & (kick < 0.13), 1.0, v)
    light(r, v)


WORD_X = [sx(3 + 50 * i + 21.5) for i in range(4)]


def word(v, i, c, age, lamp, hold=0.35, push=0.0, slug=True):
    """One letter of the title at its largest, the way it is struck."""
    p = place(cut(c, 112, 62, 30), WORD_X[i], 0)
    hot = float(fade(age, 0.35))
    top(v, p.at, metal(p, lamp, 24, hold + 0.95 * hot + push, 0.5, 330))
    strike(v, p, WORD_X[i], 116 if slug else 0, age)


def type_in_the_void(q, m, r):
    """The longest hole of the song. The voice, and four letters as big as they get."""
    if m.pos > 81.42:
        return
    v, age = S.field(), m.pos - np.array(show.TYPE_1)
    n, ago = since(np.array(show.TYPE_1), m.pos)
    push = float(fade(m.pos - 80.105, 0.12))
    for i in range(n + 1):
        word(v, i, "TYPE"[i], age[i], WORD_X[n], push=0.6 * push + 0.7 * float(fade(ago, 0.12)) * (i < n))
    k, until = following(np.array(show.TYPE_1), m.pos)
    if k >= 0:
        coming(v, "TYPE"[k], WORD_X[k], 112, 62, until, 0.08)
    light(r, v)


def answer(q, m, r):
    """And the band: SH*T, white with the ceiling. On the backbeat it is stamped out of the light instead."""
    s, neg = m.pos - 81.48, m.pos - sec(30, 12)
    on = 1.0 if s > 0.4 else float((s % 0.13) < 0.075)
    v, cold = S.field(), S.field()
    for i in range(4):
        p = place(cut("SH*T"[i], 112, 62, 30), WORD_X[i], 0)
        top(v, p.at, ink(p))
        top(cold, p.at, metal(p, -300 + 1500 * max(0.0, s), 30, 1.3, 0.55, 420))
    if neg < 0:
        k = float(fade(s, 0.12))
        light(r, (v * k + cold * (1 - k)) * on)
    else:
        light(r, (1 - v) * (0.42 + 0.4 * float(fade(neg, 0.07))))


def two_carriages(q, m, r):
    """Cut in half for good: the upper halves and the lower halves of the letters are thrown against each other, one letter
    further with each kick, so that the wrong halves meet. Only the backbeat puts them together, white, for a blink. In the
    last bar the light is squeezed out of them."""
    if void(m.pos):
        return
    n, kick = since(show.KICKS, m.pos)
    _, back = since(show.BACKS, m.pos)
    w = m.last("wub")
    lit, solid = case(3)
    o = 64.0 * float(moved(show.KICKS, np.array([-1.0, 1.0]), m.pos, 0.12))
    whole = float(fade(back, 0.10))
    if back < 0.12 and q.bar < 2.3:
        v = window(solid, 0) * max(whole, 0.5)
    else:
        a, b = window(lit, o), window(lit, -o)
        v = np.concatenate([a[:H // 2], b[H // 2:]]) * (0.78 + 0.22 * float(fade(kick, 0.12)) + 0.15 * float(fade(w[1], 0.08)))
        v[H // 2 - 1:H // 2 + 1] = blink(kick, 0.05)     # sparks along the cut
    if q.bar > 2:
        wide = 256 * (1 - 0.9 * float(ease(q.bar, 2, 2.8)))
        v = v * (np.abs(X) < wide)
        v = np.maximum(v, 0.9 * np.exp(-np.abs(np.abs(X) - wide) / 2.5) * float(fade(kick, 0.12)))
    light(r, v)


# ══ BREAK ══════════════════════════════════════════════════════════════════════════════════

def torn_page(q, m, r):
    """The voice types on over the tear: what is left of it goes up, what is right of it goes down. The sub pumps through."""
    _, pulse = since(show.PULSE, m.pos)
    v = S.field()
    where, hit = printed(v, show.BREAK, m.pos, 62, 0.55, 0.2, 1, 800, -1)
    printed(v, show.BREAK, m.pos, 62, 0.55, 0.2, -1, 800, 1)
    v *= INKED
    struck(v, where, hit, 58)
    gap = 5 + 9 * q.u
    v = np.where(TEAR < gap, 0, v)
    v = np.maximum(v, (TEAR < gap) * np.clip(1.4 - TEAR / gap, 0, 1) * (0.2 + (0.35 + 0.4 * q.u) * float(fade(pulse, 0.1))))
    light(r, v)


def alone(q, m, r):
    """Nothing on the glass while the voice is alone over the crowd. Then, three times, something red, and closer each time."""
    n, ago = since(show.CLOSING, m.pos)
    if n < 0 or m.pos > 101.78:
        return
    v = S.field()
    p = place(cut("T", 116, 62, 32), JAM_X[0], 0, (0.24, 0.42, 0.70)[n] * (1 + 0.15 * float(ease(ago / 0.3))))
    top(v, p.at, metal(p, JAM_X[0] - 60, 50, 0.5 + 1.0 * float(fade(ago, 0.1)), 0.3, 500))
    light(r, v, RED)


# ══ DROP 2: red ════════════════════════════════════════════════════════════════════════════

JAM_X = [sx(62 + 25 * k) for k in range(4)]


@lru_cache(maxsize=8)
def stuck(n):
    """The T, struck n times on nearly the same spot."""
    v = S.field()
    for k in range(n):
        p = place(cut("T", 116, 62, 32), JAM_X[k], (-1, 2, -2, 1)[k])
        v[p.at] = np.where(p.d < 3.5, 0, v[p.at])
        top(v, p.at, metal(p, JAM_X[k] - 50, 40, 1.2, 0.5, 420) * (0.45 if k < n - 1 else 1.0))
    return v


def jam(q, m, r):
    """The same T again and again, a little off each time, over what it printed before. The fourth time it bursts."""
    n, ago = since(show.JAM_T, m.pos)
    if void(m.pos) or n < 0:
        return
    if n < 3:
        v = stuck(n + 1) * (0.55 + 0.45 * float(fade(ago, 0.2)))
        p = place(cut("T", 116, 62, 32), JAM_X[n], (-1, 2, -2)[n])
        if n == 0:
            v = np.maximum(v, 0.66 * blink(ago, 0.05))
        strike(v, p, JAM_X[n], 124, ago, 0.045)
    else:
        v = shrapnel(np.minimum(1, stuck(4) * 1.4), ago + 0.012, 34, 6, JAM_X[3] - 60, 800, 1.6, 0, 7)
        v = np.maximum(v, blink(ago, 0.018))
    light(r, v, RED)


WHIP_BACK = show.BACKS[(show.BACKS > 103.2) & (show.BACKS < 113)]
PIERCED = [(-150, "K"), (96, "H"), (-40, "N"), (190, "X"), (-215, "R"), (30, "Z"), (140, "K"), (-95, "H")]
CROSS_X = [sx(4 + 66 * i + 29.5) for i in range(3)]


def whip(q, m, r):
    """The ribbon flies past the glass, red, and every kick cracks it. The backbeat strikes a letter through it, white, and the
    letter is missing in it from then on. At the end the voice strikes it out: X, X, X."""
    if void(m.pos):
        return
    n, kick = since(show.KICKS, m.pos)
    turn = float(moved(show.KICKS, np.arange(256) * 1.35, m.pos, 0.16)) + 0.25 * math.sin(m.beat * 0.8)
    spoken = since(show.STRUCK, m.pos)[0]
    v = S.field()
    if spoken >= 0:
        for k in range(spoken + 1):
            ago = m.pos - show.STRUCK[k]
            p = place(cut("X", 150, 62, 38), CROSS_X[k], 0)
            top(v, p.at, np.maximum(metal(p, CROSS_X[k] + 60 * math.sin(turn), 30, 0.95 + 0.4 * float(fade(kick, 0.1)), 0.45, 400), ink(p) * float(fade(ago, 0.09))))
        return light(r, v)
    x = X[0]
    crack = float(fade(kick, 0.22))
    yc = (7 + 11 * crack) * np.sin(x / 78 + turn * 1.7) + 4 * np.sin(x / 31 - turn * 2.3) * crack
    twist = np.cos(x / 150 + turn * 0.9)
    hw = 5 + 19 * np.abs(twist)
    t = (Y - yc) / hw                                  # -1..1 across the ribbon
    weave = 0.86 + 0.14 * ((COLS // 2 + ROWS // 2) % 2)
    v = np.clip((1 - np.abs(t)) * hw + 0.5, 0, 1) * (0.40 + 0.26 * twist + 0.16 * t * np.sign(twist)) * weave
    v = np.where(np.abs(np.abs(t) - 0.88) < 0.07, v * 1.35, v)
    b, back = since(WHIP_BACK, m.pos)
    for k in range(max(0, b - 7), b + 1):
        xk, c = PIERCED[k % 8]
        z = cut(c, 74, 40, 19).d
        i0, i1 = int(xk + W / 2 - 40), int(xk + W / 2 + 40)
        i0, i1 = max(0, i0), min(W, i1)
        u = np.arange(i0, i1) - (xk + W / 2) + (z.shape[1] - 1) / 2
        rows = np.clip((z.shape[0] - 1) / 2 - t[:, i0:i1] * 24, 0, z.shape[0] - 1).astype(np.int32)
        v[:, i0:i1] *= np.clip(0.5 + z[rows, u.astype(np.int32)[None, :]], 0, 1)
        if k == b and back < 0.4:
            p = place(cut(c, 92, 62, 26), xk, 0)
            top(v, p.at, ink(p) * blink(back, 0.07))
    if q.bar < 0.5:
        v = np.maximum(v, v * 0 + 0.5 * float(fade(q.bar * BAR, 0.05)))
    light(r, v, RED)


def spools(q, m, r):
    """The star of the title is the hub of the ribbon spools: two of them, taller than the glass, a sixth of a turn with each
    kick, against each other. The backbeat strikes between them. Bar 43 blows them white, then they are green, and run down."""
    n, kick = since(show.KICKS, m.pos)
    b, back = since(show.BACKS, m.pos)
    hard = m.pos - 115.578
    if void(m.pos):
        return
    turn = float(moved(show.KICKS, np.arange(256) * np.pi / 3, m.pos, 0.17))
    gone = 1.0 - float(ease(q.bar, 3.45, 3.95))
    if gone <= 0.02:
        return
    v = S.field()
    s = (0.42 + 0.58 * gone)
    far = np.hypot(X + 150, Y)
    disc = far < 98 * s
    p = place(cut("*", 176, 176, 30), -150, 0, s, turn)
    a = metal(p, 0, 24, 0.9 + 0.7 * float(fade(kick, 0.12)), 0.42, 300)
    gap = disc * (far > 52 * s)
    v = np.maximum(v, gap * (far % 7 < 3.5) * 0.10)               # what is wound on it
    if back < 0.5:
        v = np.maximum(v, gap * blink(back, 0.07))
    v[p.at] = np.where(p.d < 2, 0, v[p.at])
    top(v, p.at, a)
    if 0 <= hard < 0.5:
        v = np.maximum(v, disc * float(fade(hard if hard < 0.265 else hard - 0.265, 0.07)))
    v = S.mirror(v)                                    # the other one turns against it: the same picture from the other side
    if back < 0.5:
        p = place(cut(face(b), 72, 60, 20), 0, 0, gone)
        v[p.at] = np.where(p.d < 5, 0, v[p.at])
        top(v, p.at, ink(p) * blink(back, 0.09))
    light(r, v * min(1.0, gone * 3), GREEN if hard > 0.265 else RED)


# ══ VERSE B: the keys ══════════════════════════════════════════════════════════════════════

KEY_C = "KXNRHZ#VD8+BUL4FQ7=KVN" + "RZXHD8BU#+"
KEY_X = [sx(16.0 + 24 * k) for k in range(8)]         # eight round keys, under the eight columns of the ceiling


@lru_cache(maxsize=1)
def _keys():
    ring, inside = np.full((8, H, W), 0, np.float32), np.zeros((8, H, W), np.float32)
    for k, x in enumerate(KEY_X):
        d = S.disc(x, 0, 26)
        ring[k], inside[k] = S.stroke(d, 4.5), S.fill(d + 5)
    return ring, inside, ring.max(0)


def keyboard(q, m, r):
    """In the dark, the keys: round, glass, a ring of metal. The one that is hit lights up with its letter, acid, and cools down
    red. From bar 50 the rings of all of them glow, and swell with the bass."""
    ring, inside, rings = _keys()
    age = m.pos - show.SPEECH_B
    now = np.flatnonzero((age >= 0) & (age < 1.6))
    lamps = float(ease(m.bar, 49.9, 50.1))
    red = rings * (lamps * (0.16 + 0.34 * m.hit("wub", 0.15)))
    acid = S.field()
    seen = set()
    for k in now[::-1]:
        key = int(show.FINGER[k])
        col = key % 8
        if col in seen:
            continue
        seen.add(col)
        hot, fresh = float(fade(age[k], 0.45)), float(fade(age[k], 0.09))
        p = place(cut(KEY_C[key], 28, 35, 7), KEY_X[col], 0, 1 - 0.10 * fresh)
        i = slice(max(0, int(KEY_X[col] + 226)), min(W, int(KEY_X[col] + 287)))
        red[:, i] = np.maximum(red[:, i], ring[col][:, i] * hot * 0.62)
        top(red, p.at, ink(p) * hot * 0.72)
        acid[:, i] = np.maximum(acid[:, i], np.maximum(ring[col][:, i], inside[col][:, i] * 0.28) * fresh)
        top(acid, p.at, ink(p) * fresh)
    b = np.clip(acid * 1.4, 0, 1)
    r.screen = S.over(S.look_up(red, RED), S.look_up(acid * 0.84, GREEN), b)


# ══ BUILD B: the pile ══════════════════════════════════════════════════════════════════════

def _lies(i):
    """Where the letter of the i-th stuck key lies: over its place on the ceiling, more or less."""
    key, d = int(show.STUCK[i]), S.dice(900 + i, 4)
    c = "T" if key == 13 else KEY_C[key]
    x = sx(4 + 24 * (key % 8) + 9.5 + 5 * (key // 8))
    if key == 13:
        return c, STUCK_X, 0.0, 0.0, 76, 60
    return c, x + 24 * (d[0] - 0.5), 16 * (d[1] - 0.5), 0.5 * (d[2] - 0.5), 62 + int(16 * d[3]) // 4 * 4, 56 + int(20 * d[3]) // 4 * 4


STUCK_X = sx(133.0)                                    # the key that will not come up again: number 13 of the ceiling


@lru_cache(maxsize=72)
def pile(n):
    """The first n letters that got stuck, one on top of the other: (green light, red light)."""
    if n <= 0:
        return S.field(), S.field()
    a, b = pile(n - 1)
    a, b = a.copy(), b.copy()
    c, x, y, turn, w, h = _lies(n - 1)
    p = place(cut(c, w, h, w // 4), x, y, 1, turn)
    z = metal(p, x - 60, 50, 1.0, 0.45, 420)
    mine, other = (a, b) if n <= 32 else (b, a)
    for f in (mine, other):
        f[p.at] = np.where(p.d < 2.5, 0, f[p.at])
    top(mine, p.at, z)
    return a, b


def sticking(q, m, r):
    """Every sixteenth one more hammer goes to the glass and stays there. After two bars there is no gap left between the green
    ones; then they come down red. Nothing moves, it only gets fuller and throbs."""
    x = q.bar * 16
    n = min(64, int(x + 0.02) + 1)
    _, ago = since(show.PULSE, m.pos)
    throb = 0.7 + 0.3 * float(fade(ago, 0.1))
    a, b = pile(n)
    second = float(ease(q.u, 0.5, 0.56))
    a = a * ((0.72 - 0.38 * second) * throb)
    b = b * ((0.62 + 0.42 * q.u) * throb)
    c, px, py, turn, w, h = _lies(n - 1)
    p = place(cut(c, w, h, w // 4), px, py, 1, turn, edges=False)
    hit = ink(p) * blink((x - n + 1) * STEP, 0.028)
    out = S.look_up(a, GREEN) + S.look_up(b, RED)
    warm = blink((x - n + 1) * STEP, 0.04)
    out[p.at] += (np.asarray(show.mix(show.ACID if x < 32 else EMBER, WHITE, warm), np.float32) - out[p.at]) * hit[..., None]
    r.screen = out


NOTES_B = np.array([156.807, 157.292, 158.092, 158.264, 158.864])


def ember_t(m, power_=1.0):
    p = place(cut("T", 76, 60, 19), STUCK_X, 0)
    return p, metal(p, STUCK_X + 50 * math.sin(m.pos * 1.3), 34, power_ * (0.95 + 0.2 * math.sin(m.pos * 5) + 0.14 * math.sin(m.pos * 13.7)), 0.5, 260)


def kill_b(q, m, r):
    """White, nothing. No cursor this time: one T does not come off the glass. Sparks fall from it at the lonely notes."""
    s, v = q.bar * BAR, S.field()
    p, t = ember_t(m)
    top(v, p.at, t)
    for k, at_ in enumerate(NOTES_B):
        v = np.maximum(v, S.sparks(m.pos - at_, 26, 40 + k, STUCK_X, -8, 330, 90, 72, 620, 0.8, 1.6) * 0.9)
    if s < 0.4:
        v = np.maximum(v, blink(s, 0.06))
    light(r, v, RED)


# the glass as it will break, and how far each point is from the stuck key: the same measure as on the ceiling
N_GLASS = 44
FROM_T = np.sqrt(((X - STUCK_X) / (37.5 * 2.56 * 5.6)) ** 2 + (Y / 300) ** 2).astype(np.float32)


def cracking(q, m, r):
    """The glass cracks from the T outward, a jump with every syllable. Behind it one sees what is stuck there, all of it."""
    n, ago = since(show.CRACKING, m.pos)
    total = len(show.CRACKING)
    old, new = 0.12 + 0.95 * max(n, 0) / total, 0.12 + 0.95 * (n + 1) / total
    reach = old + (new - old) * float(thrown(ago / 0.09)) if n >= 0 else 0.03 + 0.09 * float(ease(q.bar))
    which, edge, _, _ = _pieces(N_GLASS, 11, 1.2)
    a, b = pile(64)
    inside = np.clip((reach - FROM_T) / 0.02, 0, 1)
    shade = (0.3 + 0.7 * S.dice(55, N_GLASS)[which])
    v = b * shade * inside * (0.10 + 0.34 * q.u)
    wide = 1.2 + 2.0 * q.u + 1.2 * float(fade(ago, 0.1))
    v = np.maximum(v, np.clip(wide - edge, 0, 1) * inside * (0.55 + 0.22 * q.u + 0.2 * float(fade(ago, 0.1))))
    p, t = ember_t(m, 1 - 0.55 * q.u)
    v[p.at] = np.where(p.d < 3, 0, v[p.at])
    top(v, p.at, t)
    front = np.exp(-((FROM_T - reach) / 0.03) ** 2) * float(fade(ago, 0.11)) * (np.clip(4 - edge, 0, 1) + 0.25)
    r.screen = S.over(S.look_up(v, RED), S.look_up(np.minimum(front, 0.84), GREEN), np.clip(front * 1.3, 0, 1))


# ══ DROP 3: glass ══════════════════════════════════════════════════════════════════════════

FIRST = since(show.HIT_T, show.SLAM3)[0]


@lru_cache(maxsize=64)
def poster(c, w, h=62, bx=None):
    """One letter in the middle of the glass, metal: (light, ink), whole screen."""
    p = place(cut(c, w, h, bx), 0, 0)
    a, b = S.field(), S.field()
    a[p.at], b[p.at] = metal(p, -w * 0.3, 60, 1.3, 0.5, 700), ink(p)
    return a, b


def shatter(q, m, r):
    """It bursts. The slam throws the whole pile at the people in pieces; the sub hits twice more out of the black. After that
    every hit is a letter as wide as the glass in the broken glass: other pieces each time, and fewer."""
    if void(m.pos):
        return
    n, ago = since(show.HIT_T, m.pos)
    k = n - FIRST
    if k < 3:
        s = m.pos - show.SLAM3
        a, b = pile(64)
        v = shrapnel(np.minimum(1, np.maximum(a, b) * 1.5), 0.03 + s * 0.8, 30, 11, STUCK_X, 700, 3.0, 0, 6)
        v = np.maximum(v * (0.6 + 0.6 * float(fade(ago, 0.12))), blink(ago, 0.03) if k == 0 else v * min(3.0, 3 * float(fade(ago, 0.06))))
        v = np.minimum(v, 1)
        return light(r, v, RED)
    much = 1.0 - 0.032 * k
    lit, solid = poster(face(k), 470, 84, 96)
    white = float(fade(ago, 0.06))
    v, edge = mirror(lit * (0.75 + 0.2 * white) * (1 - white) + solid * white, N_GLASS, k, 26 + 3 * k, much)
    v = np.maximum(v, np.clip(1.8 - edge, 0, 1) * 0.2)
    light(r, v, RED)


BANDS = ((44, 150, 42), (160, 60, 38), (70, 158, 34), (166, 36, 32))


def four_slabs(q, m, r):
    """Not two halves now: one letter as big as the carriage was, in four slices, and each is thrown its own way with the four
    slabs on the ceiling. Even the backbeat doesn't get it together any more."""
    if void(m.pos):
        return
    n, kick = since(show.KICKS, m.pos)
    _, back = since(show.BACKS, m.pos)
    v = S.field()
    white, wrong = float(fade(kick, 0.05)), back < 0.13
    white = max(white, float(fade(m.pos - 174.776, 0.06)), float(fade(m.pos - 174.949, 0.09)))
    lit, solid = poster(face(n), 236, 62, 62)
    for k, (a, b, half) in enumerate(BANDS):
        c = sx(float(moved(show.KICKS, np.array([a, b], float), m.pos, 0.1 + 0.03 * k)))
        rows = slice(k * 16, k * 16 + 15)
        i = np.arange(W) - round(c if not wrong else (-22, 14, -8, 26)[(k + n) % 4])
        ok = (i >= 0) & (i < W)
        i = np.clip(i, 0, W - 1)
        v[rows] = (lit[rows][:, i] * (0.75 + 0.5 * white) * (1 - white) + solid[rows][:, i] * white if not wrong else solid[rows][:, i] * blink(back, 0.07)) * ok
    light(r, v, RED)


def type_broken(q, m, r):
    """The hole and the word again, but the type is bent: its strips print beside each other, as on the ceiling."""
    if m.pos > 180.375:
        return
    times = np.array(show.TYPE_3)
    v, age = S.field(), m.pos - times
    n, ago = since(times, m.pos)
    push = float(fade(m.pos - 179.072, 0.12))
    for i in range(n + 1):
        one = S.field()
        word(one, i, "TYPE"[i], age[i], WORD_X[n], 0.42, slug=False, push=0.6 * push + 0.7 * float(fade(ago, 0.12)) * (i < n))
        v = np.maximum(v, torn(one, rows_of(8, 0.30 + 0.40 * float(fade(age[i], 0.10)))))
    k, until = following(times, m.pos)
    if k >= 0:
        coming(v, "TYPE"[k], WORD_X[k], 112, 62, until, 0.08)
    light(r, v, RED)


def answer_broken(q, m, r):
    """SH*T, torn sideways, and it goes on tearing."""
    s = m.pos - 180.447
    on = 1.0 if s > 0.5 else float((s % 0.12) < 0.07)
    if not on:
        return
    v, cold, k = S.field(), S.field(), float(fade(s, 0.12))
    for i in range(4):
        p = place(cut("SH*T"[i], 112, 62, 30), WORD_X[i], 0)
        top(v, p.at, ink(p))
        top(cold, p.at, metal(p, 300 - 900 * s, 30, 1.35, 0.55, 420))
    light(r, torn(v * k + cold * (1 - k), rows_of(8, 0.5 * float(fade(s, 0.10)) + 0.25 + 1.0 * float(ease(s, 0.45, 0.96)))), RED)


WIDEST = {"S": 192, "E": 216, "P": 228, "*": 216}                  # how far a blow pulls a letter: from the back of the room more would only be bars


@lru_cache(maxsize=1)
def whole_title():
    v = S.field()
    for i, c in enumerate(TITLE):
        p = place(cut(c, 52, 62, 15), TITLE_X[i], 0)
        top(v, p.at, np.clip(metal(p, TITLE_X[i] - 60, 50, 1.5, 0.65, 500), 0, 1))
    return v


def spelled(q, m, r):
    """The drums spell it, one letter a hit, and each blow pulls the letter wide. The first round is whole. The
    second round hits broken glass, and every letter leaves more of it. The last hit of the record throws all of it at us."""
    if void(m.pos) or m.pos > 189.381:
        return
    n, ago = since(show.SPELL_T, m.pos)
    if n < 0:
        return
    last = m.pos - 188.945
    if last >= 0:
        v = shrapnel(whole_title(), 0.012 + last, 46, 9, 0, 560, 3.6, 0, 8, 1.0, 1.6)
        return light(r, np.maximum(np.minimum(1, v * (1 + float(fade(last, 0.12)))), blink(last, 0.022)), RED)
    if m.pos >= 185.945:
        ago = min(ago, m.pos - 185.945)
    k = n % 8
    c, table = TITLE[k], RED if k < 4 else GREEN
    w = int(round((84 + (WIDEST.get(c, 252) - 84) * float(thrown(ago / 0.13))) / 12)) * 12
    lit, solid = poster(c, w, 62, int(24 + 30 * (w - 84) / 168))
    white = blink(ago, 0.05)
    v = lit * (1 - white) + solid * white
    if n >= 8:
        j = n - 8
        v, edge = mirror(v, N_GLASS, n, 8 + 7 * j, 1.0 - 0.05 * j)
        v = np.maximum(v, np.clip(1.6 - edge, 0, 1) * 0.2)
    if ago < 0.3:                                      # its outline goes on to the ends of the glass, and over the crowd
        p = place(cut(c, int(w + (520 - w) * float(thrown(ago / 0.3))) // 20 * 20, 62, 40), 0, 0)
        v[p.at] = np.maximum(v[p.at], S.stroke(p.d + 3, 4) * 0.7 * float(fade(ago, 0.10)))
    if k % 4 == 0:                                     # a new word lights the whole page
        v = np.maximum(v, (1 - solid) * 0.8 * float(fade(ago, 0.03)))
    light(r, v, table)


# ══ OUTRO ══════════════════════════════════════════════════════════════════════════════════

def epitaph(q, m, r):
    """The title once more, bent, red hot, and the voice takes it apart: the first syllable breaks a letter, the second one
    lets its pieces fall."""
    s = m.pos - 190.076
    if s < 0:
        return
    age, v = m.pos - show.EPITAPH, S.field()
    glow = float(ease(s, 0, 0.8)) * (0.85 + 0.15 * math.sin(m.pos * 2.1))
    for i in range(8):
        a, b = age[2 * i], age[2 * i + 1]
        if b >= 0.9:
            continue
        p = place(cut(TITLE[i], 45, 58, 13), TITLE_X[i], 0)
        one = S.field()
        hot = float(fade(a, 0.16)) if b < 0 else float(fade(b, 0.2))
        one[p.at] = metal(p, 190 * math.sin(m.pos * 0.5), 36, (0.72 + 0.5 * hot) * glow, 0.5, 420)
        if a < 0:
            one = torn(one, rows_of(8, 0.10))
        else:
            t = 0.10 * float(thrown(a / 0.12)) if b < 0 else 0.10 + b
            one = shrapnel(one, t, 60, 21, TITLE_X[i], 90, 0.25, 0 if b < 0 else 330 * (b / t) ** 2, 2.6, 0.8, 1.5)
            if b >= 0:
                one *= 1 - b / 0.9
        v = np.maximum(v, one)
    light(r, v, RED)


def cursor_out(q, m, r):
    """The cursor from the beginning, broken in two. With the last sound of the record it stops."""
    v = S.field()
    if m.pos < 208.93 and m.phase(1) < 0.5:
        x = sx(4 + 5.5)
        block(v, x - 3, 16, 0.55, 11, 23)
        block(v, x + 4, 16, 0.55, -15, 23)
    light(r, v)


# ══ THE SONG ═══════════════════════════════════════════════════════════════════════════════
# The same scenes at the same bars as the room, by name.                                     bar, seconds
PICTURES = {f.__name__: f for f in (
    first_words,                                     # -0    0.0  hammers in the dark, no ink
    power,                                           #  1    2.4  a lamp behind the wall of type
    waiting,                                         #  2    3.9  the cursor
    title,                                           #  5   13.0  T Y P E S H * T
    typing, typing_loud,                             # 10   25.1  ink, too close to read
    runaway,                                         # 18   47.0  the lens goes into a letter
    kill_a,                                          # 22   58.0  black, the cursor
    new_paper, breath_1,                             # 23   60.7  shadows behind the paper
    rip,                                             # 26   68.9  DROP 1: torn open, the metal
    basket,                                          # 27   71.7  letters against the glass
    thrown_carriage,                                 # 28   75.8  cut by the carriage
    type_in_the_void, answer,                        # 29   79.5  T Y P E - SH*T
    two_carriages,                                   # 31   82.7  halves
    torn_page, alone,                                # 34   90.9  up on the left, down on the right; black
    jam,                                             # 38  101.9  DROP 2: the T that bursts
    whip,                                            # 38  103.2  the ribbon; X X X
    spools,                                          # 42  112.8  two stars
    keyboard,                                        # 45  123.4  round keys
    sticking,                                        # 54  145.7  the pile
    kill_b, cracking,                                # 58  156.7  one T; the glass cracks
    shatter,                                         # 62  167.7  DROP 3: it bursts
    four_slabs,                                      # 64  173.2  slices
    type_broken, answer_broken,                      # 65  178.3  the word, bent
    spelled,                                         # 67  181.4  one letter a hit, and shrapnel
    epitaph,                                         # 69  189.4  it falls apart
    cursor_out,                                      # 76  206.1  a broken cursor
)}


def _warm():
    """What takes long is made once, when the show is loaded, and not in the middle of a drop."""
    for n, seed, flat in ((30, 11, 1.2), (N_GLASS, 11, 1.2), (34, 6, 1.2), (46, 9, 1.0), (60, 21, 0.8)):
        _pieces(n, seed, flat)
    pile(64), stuck(4), _keys(), deepest(), stems(), basket_wall(), basket_wall(1), whole_title(), dents(len(PRESS))
    for k in (0, 3):
        case(k)
    for c in "TYPESH*":                                # its letters, as they are when they are struck and when they rest
        for w in (84, 96, WIDEST.get(c, 252)):
            poster(c, w, 62, int(24 + 30 * (w - 84) / 168))


_warm()
