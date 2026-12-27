"""Tools for drawing on the LED screen over the booth: 512 x 64 pixels, 2.56 x 0.32 m, everybody looks at it.

    from .. import screen as S
    d = S.letters("RISING", height=58, width=480)              how far every pixel is from the edge of the letters, in pixels
    r.screen = S.tint(S.fill(d), PINK) + S.tint(S.glow(d, 9), PINK * 0.3)

Everything is a plain function of what is passed in: no memory, no clock, so a show looks the same wherever one starts it.
Lengths are pixels (5 mm). x runs from -256 at the crowd's left to 256, y from -32 at the bottom to 32; X and Y hold them
for every pixel. A drawing is a mask, (64, 512) and mostly 0..1, until tint() or ramp() makes it light, (64, 512, 3), linear 0..1.

What works up there, seen from 3 to 6 metres in the dark:
  * One thing at a time, big. Letters under 12 pixels can't be read, 40 and more look like a poster. Lines need 2 pixels,
    better 3; fine texture melts into grey.
  * It is the brightest thing in the room and hangs right over the DJ. A quarter of the pixels lit is a lot, black is what
    makes the rest shine. Full white for more than a blink is taken away by the program (see screens/output.py).
  * Faint fades end in visible steps (the lamps have 255 of them): let things end at an edge instead of trailing off.
  * It is eight times as wide as high. Movement across reads as speed, movement up and down as a beat.
A frame has to be drawn in 6 ms. One operation on all pixels takes 0.01 to 0.1 ms, warp() and noise with bent coordinates about 1.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import numpy as np

W, H = 512, 64
X = (np.arange(W, dtype=np.float32) - (W - 1) / 2)[None, :]          # (1, 512) and (64, 1): they broadcast, which is much
Y = ((H - 1) / 2 - np.arange(H, dtype=np.float32))[:, None]          # faster than two full fields
TAU = 2 * math.pi


def field(v=0.0):
    return np.full((H, W), v, np.float32)


def dark():
    return np.zeros((H, W, 3), np.float32)


def full(mask):
    return np.broadcast_to(np.asarray(mask, np.float32), (H, W))


# ── numbers ───────────────────────────────────────────────────────────────────────────────

def ease(x, a=0.0, b=1.0):
    """0 before a, 1 after b, smooth between. Arrays or numbers."""
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def snap(x, k=4.0):
    """0..1 that leaves fast and arrives slowly: how things move when they are thrown."""
    return 1 - (1 - min(1.0, max(0.0, x))) ** k


def fade(age, tau):
    return math.exp(-age / tau) if age >= 0 else 0.0


@lru_cache(maxsize=256)
def dice(seed, *shape):
    """Random numbers 0..1 that belong to `seed`: the same every night. Don't write into them."""
    x = np.random.default_rng(seed).random(shape or (1,), np.float32)
    x.flags.writeable = False
    return x


# ── shapes: signed distances in pixels, negative inside. They combine: np.minimum is both, np.maximum what they share,
#    np.maximum(a, -b) a without b. xy: other coordinates, from turn() or bend ────────────

def turn(angle, x=0.0, y=0.0, scale=1.0):
    """Coordinates turned by `angle` (radians) round (x, y): pass them to a shape."""
    c, s = math.cos(angle) / scale, math.sin(angle) / scale
    return (X - x) * c + (Y - y) * s, (Y - y) * c - (X - x) * s


def box(x, y, w, h, round=0.0, xy=None):
    """A block with its middle at (x, y), w wide and h high."""
    px, py = xy or (X, Y)
    dx, dy = np.abs(px - x) - (w / 2 - round), np.abs(py - y) - (h / 2 - round)
    return np.minimum(np.maximum(dx, dy), 0) + np.sqrt(np.maximum(dx, 0) ** 2 + np.maximum(dy, 0) ** 2) - round


def disc(x, y, r, xy=None):
    px, py = xy or (X, Y)
    return np.sqrt((px - x) ** 2 + (py - y) ** 2) - r


def line(x0, y0, x1, y1, xy=None):
    """Distance from a line between two points; stroke() makes it as thick as you like."""
    px, py = xy or (X, Y)
    dx, dy = x1 - x0, y1 - y0
    u = np.clip(((px - x0) * dx + (py - y0) * dy) / max(1e-6, dx * dx + dy * dy), 0, 1)
    return np.sqrt((px - x0 - u * dx) ** 2 + (py - y0 - u * dy) ** 2)


def poly(points, xy=None):
    """Any shape with straight sides, [(x, y), ...]."""
    px, py = xy or (X, Y)
    p = np.asarray(points, float)
    d, inside = None, None
    for (ax, ay), (bx, by) in zip(p, np.roll(p, -1, 0)):
        e = line(ax, ay, bx, by, (px, py))
        d = e if d is None else np.minimum(d, e)
        if ay != by:
            cross = ((py >= ay) != (py >= by)) & (px < (bx - ax) * (py - ay) / (by - ay) + ax)
            inside = cross if inside is None else inside ^ cross
    return np.where(inside, -d, d).astype(np.float32)


def fill(d, soft=1.0):
    """The inside, with a clean edge. soft: how many pixels the edge takes."""
    return np.clip(0.5 - d / soft, 0, 1)


def stroke(d, w=3.0, soft=1.0):
    """Only the edge, w pixels wide."""
    return np.clip(0.5 + (w / 2 - np.abs(d)) / soft, 0, 1)


def glow(d, r=8.0):
    """Light that spills over the edge: 1 inside, falling off over about r pixels, and really black after three times that."""
    return np.exp(np.maximum(d, 0) * (-1 / r)) * np.clip((3 * r - d) / r, 0, 1)


def between(low, high, soft=1.0):
    """What lies between two curves (height for each column, or numbers): waves, water, spectra."""
    low, high = np.asarray(low, np.float32), np.asarray(high, np.float32)
    return full(np.clip(0.5 + (high - Y) / soft, 0, 1) * np.clip(0.5 + (Y - low) / soft, 0, 1))


def stripes(u, duty=0.5, soft=1.0):
    """Bars wherever u, any field, goes through a whole number: 1 for the first `duty` of each step. The edges stay clean at
    any width; where bars get finer than two pixels they turn into even grey instead of shimmering."""
    u = np.asarray(u, np.float32)
    per = np.zeros((1, 1), np.float32)
    for axis in (0, 1):
        if u.shape[axis] > 1:
            g = np.abs(np.diff(u, axis=axis))
            per = np.maximum(per, np.concatenate([g, g[-1:] if axis == 0 else g[:, -1:]], axis))
    per = np.clip(per * soft, 1e-5, None)
    f = u - np.floor(u)
    edge = np.minimum(np.minimum(f, duty - f), 1e9) if duty >= 1 else np.where(f < duty, np.minimum(f, duty - f), -np.minimum(f - duty, 1 - f))
    on = np.clip(0.5 + edge / per, 0, 1)
    return full(on + (duty - on) * np.clip(per * 2.5 - 1, 0, 1))


# ── letters ───────────────────────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _type():
    from PIL import Image
    here = Path(__file__).with_name("screens")
    t = json.loads((here / "type.json").read_text(encoding="utf-8"))
    px = np.asarray(Image.open(here / "type.png"), np.float32).reshape(4, t["above"] + t["cap"] + t["below"], -1)
    t["d"] = (px - 128) * (t["far"] / 127)
    return t


def can_spell(text) -> bool:
    return all(c in _type()["where"] or c == " " for c in text.upper())


@lru_cache(maxsize=512)
def _cut(c, wide, weight):
    """One letter between the four cuts, in steps of 1/32."""
    t, w, b = _type(), wide / 32, weight / 32
    x, n = t["where"][c]
    k = (np.array([(1 - w) * b, w * b, (1 - w) * (1 - b), w * (1 - b)], np.float32))
    return np.tensordot(k, t["d"][:, :, x:x + n], 1), float(k @ np.array(t["wide"][c]))


class Letter(NamedTuple):
    i: int                  # which one, spaces not counted
    char: str
    x: float                # its left edge and its width in pixels
    wide: float


class Move(NamedTuple):
    """What `each` returns for a letter: moved, scaled round its middle, leaning, turned (radians)."""
    dx: float = 0.0
    dy: float = 0.0
    sx: float = 1.0
    sy: float = 1.0
    lean: float = 0.0
    turn: float = 0.0


def layout(text, height=44.0, x=0.0, width=None, wide=0.0, weight=1.0, track=0.02, align=0.5):
    """Where the letters go: ([Letter, ...], wide, stretch). See letters()."""
    t, text = _type(), text.upper()

    def run(w):
        kern, k = [t["kern"][0], t["kern"][1]], np.array([(1 - w) * weight, w * weight, (1 - w) * (1 - weight), w * (1 - weight)])
        at, out = 0.0, []
        for a, b in zip(text, text[1:] + " "):
            n = max(0.27, float(k @ np.array(t["space"]))) if a == " " else float(k @ np.array(t["wide"][a]))
            out.append((a, at * height, n * height))
            at += n + (track if b != " " and a != " " else 0) + (1 - w) * kern[0].get(a + b, 0) + w * kern[1].get(a + b, 0)
        return out, (out[-1][1] + out[-1][2] if out else 0.0)
    stretch = 1.0
    if width:                                       # first the cut of the letters gives way, then they are stretched
        a, b = run(0.0)[1], run(1.0)[1]
        wide = min(1.0, max(0.0, (width - a) / max(1e-6, b - a)))
    out, n = run(wide)
    if width:
        stretch = width / max(1e-6, n)
    left = x - align * n * stretch
    spots = [(c, at, w) for c, at, w in out if c != " "]
    return [Letter(i, c, left + at * stretch, w * stretch) for i, (c, at, w) in enumerate(spots)], wide, stretch


def spell(text, height=44.0, x=0.0, y=0.0, width=None, wide=0.0, weight=1.0, track=0.02, align=0.5, each=None):
    """The letters one by one, for those that each get their own light: yields (Letter, part of the screen, distances there):

        for l, at, d in S.spell("POP", 60): light[at] = np.maximum(light[at], S.fill(d) * hot[l.i])
    """
    t = _type()
    spots, wide, _ = layout(text, height, x, width, wide, weight, track, align)
    px, S = height / t["cap"], t["side"]                                       # pixels per texel
    for l in spots:
        cell, adv = _cut(l.char, round(wide * 32), round(weight * 32))
        m = each(l, len(spots)) if each else Move()
        if m is None or m.sx <= 0.01 or m.sy <= 0.01:
            continue
        cx, w, cols = l.x + l.wide / 2 + m.dx, l.wide * m.sx, cell.shape[1] - 2 * S
        cy = y + m.dy                                                         # the middle of a capital
        rx, ry = w / 2 + S * px * m.sx, max(t["above"], t["below"]) * px * m.sy + height * m.sy / 2
        plain = not m.turn and not m.lean
        if not plain:
            rx, ry = abs(math.cos(m.turn)) * rx + abs(math.sin(m.turn)) * ry + abs(m.lean) * ry, abs(math.sin(m.turn)) * rx + abs(math.cos(m.turn)) * ry
        x0, x1 = max(0, int(cx - rx + W / 2)), min(W, int(cx + rx + W / 2) + 2)
        y0, y1 = max(0, int(H / 2 - cy - ry)), min(H, int(H / 2 - cy + ry) + 2)
        if x0 >= x1 or y0 >= y1:
            continue
        gx, gy = X[:, x0:x1] - cx, Y[y0:y1] - cy
        if not plain:
            c, s = math.cos(m.turn), math.sin(m.turn)
            gx, gy = gx * c + gy * s, gy * c - gx * s
            gx = gx - gy * m.lean
        half, k = w / 2, 1 / (px * m.sx)
        u = np.where(gx < -half, S + (gx + half) * k, np.where(gx > half, S + cols + (gx - half) * k, S + (gx + half) * cols / w)) - 0.5
        v = t["above"] + t["cap"] / 2 - gy / (px * m.sy) - 0.5
        d = _read(cell, u, v, plain) * px * min(m.sx, m.sy)
        if not 0.75 < m.sx * w / m.sx / (adv * height) * m.sy < 1.35:         # stretched: the edges must stay sharp all the same
            g0, g1 = np.gradient(d) if min(d.shape) > 1 else (d * 0 + 1, d * 0)
            d = d / np.clip(np.sqrt(g0 * g0 + g1 * g1), 0.3, 3)
        end = 0.75 * t["far"] * px                                            # no distances beyond that: let them run away, or glows end in a box
        d = d + np.maximum(0, d - end) * 8
        yield l, (slice(y0, y1), slice(x0, x1)), d


def _read(cell, u, v, separable):
    """The cell at (u, v), between its texels."""
    rows, cols = cell.shape
    out = 0
    if separable:
        u, v = np.clip(u[0], 0, cols - 1.001), np.clip(v[:, 0], 0, rows - 1.001)
        i, j = u.astype(np.int32), v.astype(np.int32)
        a = cell[j] + (cell[j + 1] - cell[j]) * (v - j)[:, None]
        return a[:, i] + (a[:, i + 1] - a[:, i]) * (u - i)
    away = np.maximum(np.maximum(-u, u - cols), np.maximum(-v, v - rows)).clip(0)
    u, v = np.clip(u, 0, cols - 1.001), np.clip(v, 0, rows - 1.001)
    i, j = u.astype(np.int32), v.astype(np.int32)
    k, fu, fv, flat = j * cols + i, u - i, v - j, cell.ravel()
    out = (flat[k] * (1 - fu) + flat[k + 1] * fu) * (1 - fv) + (flat[k + cols] * (1 - fu) + flat[k + cols + 1] * fu) * fv
    return out + away


def letters(text, height=44.0, x=0.0, y=0.0, width=None, wide=0.0, weight=1.0, track=0.02, align=0.5, each=None):
    """A line of capitals as distances: fill() them, stroke() them, let them glow(), or subtract to make them fatter.

    height  of a capital; 64 fills the screen, more is cut off (a poster)
    y       the middle of the letters
    width   make the line this long: the font itself gets wider, which keeps the stems right, and stretches only beyond that
    wide    0..1 narrow to wide letters, weight 0..1 light to black, track the gaps (in letter heights)
    align   0 = x is the left end, 0.5 the middle, 1 the right end
    each    f(Letter, how many) -> Move, or None to leave the letter out
    They know distances up to a fifth of their height: glow() a letter by at most that, and use bloom() for more.
    """
    out = field(99.0)
    for _, at, d in spell(text, height, x, y, width, wide, weight, track, align, each):
        out[at] = np.minimum(out[at], d)
    return out


def set_name(text, most=54.0):
    """How a song's name is set: [(line, height, width, y)] for letters(), one line if that can be tall, else two.
    None: too long to be read from the floor."""
    def wide(t):                                          # in letter heights, with the narrowest letters
        last = layout(t, 1.0, align=0)[0][-1]
        return last.x + last.wide

    def line(t, h, y):
        return t, h, min(492.0, 1.55 * h * wide(t)), y         # short names get wide letters
    h = min(most, 492 / wide(text))
    words = text.split()
    if h < 34 and len(words) > 1:
        two = min(((" ".join(words[:k]), " ".join(words[k:])) for k in range(1, len(words))), key=lambda c: max(map(wide, c)))
        h2 = min(28.0, 492 / max(map(wide, two)))
        if h2 >= 18:
            return [line(two[0], h2, h2 / 2 + 2), line(two[1], h2, -h2 / 2 - 2)]
    return [line(text, h, 0)] if h >= 18 else None


# ── bending what is drawn: masks and light alike. What comes from outside the screen is dark ──

def warp(img, x, y):
    """The picture as seen through other coordinates: warp(img, X + 4 * wave, Y)."""
    u, v = np.asarray(x, np.float32) + (W - 1) / 2, (H - 1) / 2 - np.asarray(y, np.float32)
    u, v = np.clip(u, -1, W), np.clip(v, -1, H)
    i, j = np.floor(u).astype(np.int32), np.floor(v).astype(np.int32)
    fu, fv, i, j = u - i, v - j, i + 1, j + 1
    pad = np.zeros((H + 3, W + 3) + img.shape[2:], np.float32)
    pad[1:H + 1, 1:W + 1] = img
    flat, k = pad.reshape((-1,) + img.shape[2:]), full_int(j * (W + 3) + i)
    if img.ndim == 3:
        fu, fv = np.asarray(fu)[..., None], np.asarray(fv)[..., None]
    a, b = flat.take(k, 0), flat.take(k + 1, 0)
    c, d = flat.take(k + W + 3, 0), flat.take(k + W + 4, 0)
    top = a + (b - a) * fu
    return top + (c + (d - c) * fu - top) * fv


def full_int(k):
    return np.broadcast_to(k, (H, W)) if k.shape != (H, W) else k


def slide(img, dx=0.0, dy=0.0):
    """Moved. dx may be one number for each row, dy one for each column: slices, shears, waves, tape that slips."""
    dx, dy = np.asarray(dx, np.float32), np.asarray(dy, np.float32)
    return warp(img, X - (dx[:, None] if dx.ndim else dx), Y - (dy[None, :] if dy.ndim else dy))


def slices(n, much, seed=0, axis=0):
    """Numbers for slide(): the screen cut into n uneven bands that jump by up to `much` pixels. axis 1: into columns."""
    size, r = (H, W)[axis], dice(1000 + seed, 2, n)
    cut = np.cumsum(0.3 + r[0])
    return ((r[1] * 2 - 1) * much)[np.minimum(n - 1, np.searchsorted(cut / cut[-1], (np.arange(size) + 0.5) / size))]


def zoom(img, s=1.1, x=0.0, y=0.0, sy=None):
    """Larger by s round (x, y)."""
    sy = s if sy is None else sy
    u, v = (X[0] - x) / s + x + (W - 1) / 2, (H - 1) / 2 - ((Y[:, 0] - y) / sy + y)
    a = _along(img, v, 0)
    return _along(a, u, 1)


def _along(img, u, axis):
    n = img.shape[axis]
    i = np.floor(u).astype(np.int32)
    f = (u - i).astype(np.float32)
    ok0, ok1 = (i >= 0) & (i < n), (i >= -1) & (i < n - 1)
    shape = [1] * img.ndim
    shape[axis] = -1
    a, b = img.take(np.clip(i, 0, n - 1), axis), img.take(np.clip(i + 1, 0, n - 1), axis)
    return a * ((1 - f) * ok0).reshape(shape) + b * (f * ok1).reshape(shape)


def echo(img, s=1.15, keep=0.7, n=3, x=0.0, y=0.0, dx=0.0, dy=0.0):
    """A camera pointed at its own picture: 2**n copies, each `s` larger than the last, moved by (dx, dy) and `keep` as bright.
    The copies are doubled n times instead of drawn one by one, so eight cost as much as three."""
    out = img
    for _ in range(n):
        z = zoom(out, s, x, y)
        if dx or dy:
            z = slide(z, dx, dy)
        out = np.maximum(out, z * keep)
        s, keep, dx, dy = s * s, keep * keep, dx * (1 + s), dy * (1 + s)
    return out


def trail(draw, ages, keep=0.6):
    """What was drawn moments ago still glows: draw(age) for each age, each `keep` as bright as the one before."""
    out = None
    for k, age in enumerate(ages):
        x = draw(age) * keep ** k
        out = x if out is None else np.maximum(out, x)
    return out


def mirror(img, axis=1, second=False):
    """One half copied onto the other: left to right, or with axis=0 top to bottom. second: the other way."""
    n = img.shape[axis] // 2
    half = np.take(img, range(n, 2 * n) if second else range(n), axis)
    other = np.flip(half, axis)
    return np.concatenate([other, half] if second else [half, other], axis)


def blur(img, rx=4, ry=None):
    """Soft, by about this many pixels to each side."""
    for axis, r in ((1, rx), (0, rx if ry is None else ry)):
        r = int(r)
        if r < 1:
            continue
        for _ in range(2):
            pad = [(0, 0)] * img.ndim
            pad[axis] = (r + 1, r)
            c = np.cumsum(np.pad(img, pad), axis, dtype=np.float32)
            n = img.shape[axis]
            img = (np.take(c, range(2 * r + 1, 2 * r + 1 + n), axis) - np.take(c, range(n), axis)) / (2 * r + 1)
    return img


@lru_cache(maxsize=16)
def _halo(r, step):
    def side(n):
        d = (np.arange(n) + 0.5)[:, None] - (np.arange(n // step) + 0.5) * step
        g = np.exp(-0.5 * (d / max(r, 0.6 * step)) ** 2)
        return (g / g.sum(1, keepdims=True)).astype(np.float32)
    return side(H), side(W).T


def bloom(light, r=10, much=0.35):
    """Bright things light the air around them, r pixels far. Works on few pixels, so it is cheap."""
    step = 8 if r >= 7 else 4
    down, across = _halo(r, step)
    rows = light.reshape(H // step, step, -1).mean(1)
    if light.ndim == 2:
        return light + down @ rows.reshape(H // step, -1, step).mean(2) @ across * much
    small = rows.reshape(H // step, -1, step, 3).mean(2).transpose(2, 0, 1)
    halo = down @ np.ascontiguousarray(small) @ (across * much)
    out = np.empty_like(light)
    for k in range(3):
        np.add(light[..., k], halo[k], out=out[..., k])
    return out


# ── noise and what flows ──────────────────────────────────────────────────────────────────

def noise(x, y, z=0.0, seed=0):
    """Soft hills and valleys, 0..1; one hill is about one unit wide. noise(X / 60 + t, Y / 20, t) drifts and changes.
    With coordinates made of X alone and Y alone it costs next to nothing, with bent ones about a millisecond."""
    k = int(math.floor(z))
    f = z - k
    f = f * f * (3 - 2 * f)
    lattice = dice(77 + seed, 16, 64, 64)
    grid = lattice[k % 16] * (1 - f) + lattice[(k + 1) % 16] * f
    x, y = np.atleast_2d(np.asarray(x, np.float32)), np.atleast_2d(np.asarray(y, np.float32))
    i, j = np.floor(x), np.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    i, j = i.astype(np.int32) & 63, j.astype(np.int32) & 63
    if x.shape[0] == 1 and y.shape[1] == 1:
        i, j, u = i[0], j[:, 0], u[0]
        a = grid[j] * (1 - v) + grid[(j + 1) & 63] * v
        return a[:, i] * (1 - u) + a[:, (i + 1) & 63] * u
    i, j, flat = np.broadcast_to(i, (H, W)), np.broadcast_to(j, (H, W)), grid.ravel()
    i1, j0, j1 = (i + 1) & 63, j * 64, ((j + 1) & 63) * 64
    top = flat.take(j0 + i) * (1 - u) + flat.take(j0 + i1) * u
    return top * (1 - v) + (flat.take(j1 + i) * (1 - u) + flat.take(j1 + i1) * u) * v


def clouds(x, y, z=0.0, seed=0, octaves=3):
    """noise() with finer noise in it, still 0..1 and about 0.5 on average."""
    out, much, total = 0.0, 1.0, 0.0
    for k in range(octaves):
        out = out + noise(x * 2 ** k + 7.3 * k, y * 2 ** k + 3.1 * k, z * (1 + 0.5 * k), seed + k) * much
        total += much
        much *= 0.5
    return out / total


def smoke(x, y, z=0.0, seed=0, bend=1.4):
    """Noise bent by noise: marble, ink in water, lava. About 1.5 ms."""
    a, b = noise(x + 5.2, y + 1.3, z, seed + 5), noise(x + 1.7, y + 9.2, z + 4, seed + 6)
    return noise(x + bend * (a - 0.5) * 2, y + bend * (b - 0.5) * 2, z * 0.6, seed) * 0.72 + noise(x * 2.1 + bend * a, y * 2.1, z, seed + 1) * 0.28


@lru_cache(maxsize=16)
def shards(n=60, seed=0, flat=1.0):
    """The screen as a broken plate: (which piece, distance to the nearest crack in pixels, middle of each piece (n, 2)).
    flat > 1: pieces wider than high."""
    r = np.random.default_rng(seed)
    at = np.stack([(r.random(n) - 0.5) * (W + 40), (r.random(n) - 0.5) * (H + 30)], 1)
    for _ in range(3):                                          # apart from each other, so that no piece is a splinter
        d = np.hypot(at[:, None, 0] - at[None, :, 0], (at[:, None, 1] - at[None, :, 1]) * flat) + np.eye(n) * 1e9
        j = d.argmin(1)
        at += (at - at[j]) * np.clip(18 / d.min(1) - 0.6, 0, 0.5)[:, None]
    d = np.sqrt((X[..., None] - at[:, 0]) ** 2 + ((Y[..., None] - at[:, 1]) * flat) ** 2)
    two = np.argpartition(d, 1, 2)[..., :2]
    a, b = np.take_along_axis(d, two, 2).transpose(2, 0, 1)
    first = np.where(a <= b, two[..., 0], two[..., 1])
    apart = np.hypot(*(at[two[..., 0]] - at[two[..., 1]]).transpose(2, 0, 1))
    edge = np.abs(b * b - a * a) / (2 * np.maximum(apart, 1))
    for x in (first, edge, at):
        x.flags.writeable = False
    return first, edge.astype(np.float32), at.astype(np.float32)


# ── depth ─────────────────────────────────────────────────────────────────────────────────

@lru_cache(maxsize=16)
def depth(sides=4, wide=3.0, twist=0.0):
    """How far away each pixel of the wall of a tunnel is; one unit is twice as deep. sides 0: round, 4: a corridor, 3: a triangle
    with its tip down. wide: how much wider than high it is. stripes(S.depth() + t) flies through it."""
    x, y = X / wide, Y
    if sides == 0:
        r = np.sqrt(x * x + y * y)
    elif sides == 4:
        r = np.maximum(np.abs(x), np.abs(y))
    else:
        a = -math.pi / 2 + np.arange(sides) * TAU / sides + math.pi / sides
        r = np.max([x * math.cos(q) + y * math.sin(q) for q in a], 0)
    out = -np.log2(np.maximum(full(r), 0.35) / 32) + twist * np.arctan2(full(y), full(x)) / TAU
    out.flags.writeable = False
    return out


# ── small bright things ───────────────────────────────────────────────────────────────────

def dots(x, y, light=1.0, size=1.6, out=None):
    """Points of light at (x, y), arrays; light and size may be arrays too. They add up. Returns a mask that may exceed 1."""
    x, y, light, size = (np.atleast_1d(v).ravel() for v in np.broadcast_arrays(*(np.asarray(v, np.float32) for v in (x, y, light, size))))
    r = min(6, max(1, int(np.ceil(float(size.max(initial=1)) + 0.5))))
    keep = (light > 0.003) & (np.abs(x) < W / 2 + r) & (np.abs(y) < H / 2 + r)
    x, y, light, size = x[keep] + (W - 1) / 2, (H - 1) / 2 - y[keep], light[keep], size[keep]
    o = np.arange(-r, r + 1)
    i, j = np.round(x).astype(np.int32), np.round(y).astype(np.int32)
    dx, dy = i[:, None] + o - x[:, None], j[:, None] + o - y[:, None]
    w = np.clip(size[:, None, None] + 0.5 - np.sqrt(dx[:, None, :] ** 2 + dy[:, :, None] ** 2), 0, 1) * light[:, None, None]
    k = (np.clip(j[:, None] + o, -r, H + r - 1) + r)[:, :, None] * (W + 2 * r) + (np.clip(i[:, None] + o, -r, W + r - 1) + r)[:, None, :]
    big = np.bincount(k.ravel(), w.ravel(), (H + 2 * r) * (W + 2 * r)).reshape(H + 2 * r, W + 2 * r)[r:-r, r:-r].astype(np.float32)
    return big if out is None else out + big


def streaks(x0, y0, x1, y1, light=1.0, size=1.2, n=8):
    """Short bright lines, arrays of ends; they are brightest at the second end."""
    u = np.linspace(0, 1, n, dtype=np.float32)
    x0, y0, x1, y1 = (np.asarray(v, np.float32).reshape(-1, 1) for v in (x0, y0, x1, y1))
    light = np.broadcast_to(np.asarray(light, np.float32).reshape(-1, 1), x0.shape)
    return np.minimum(dots(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, light * (0.15 + 0.85 * u * u), size), 1.6)


def sparks(age, n=80, seed=0, x=0.0, y=0.0, speed=420.0, angle=90.0, spread=70.0, fall=500.0, life=0.7, size=1.2, tail=0.03, wide=0.0, both=False):
    """n glowing bits thrown from (x, y) `age` seconds ago: speed in pixels a second, angle and spread in degrees (90 is up),
    fall how fast they are pulled down, wide: from anywhere on a line that long, both: half of them the other way. Every seed is another throw. Returns heat: 1 at first, cooling."""
    if not 0 <= age < life:
        return field()
    r = dice(5000 + seed, 5, n)
    x = x + (r[4] - 0.5) * wide
    a = np.radians(angle + spread * (r[0] - 0.5) * 2 + (180 * (np.arange(n) % 2) if both else 0))
    v, end = speed * (0.3 + 0.7 * r[1]), life * (0.35 + 0.65 * r[2])
    drag = 2.2

    def at(t):
        far = v * (1 - np.exp(-drag * t)) / drag
        return x + np.cos(a) * far, y + np.sin(a) * far - 0.5 * fall * t * t
    heat = np.clip(1 - age / end, 0, 1) ** 0.7 * (0.55 + 0.45 * r[3])
    age += 0.03                                                  # never seen still in a heap
    return streaks(*at(age - min(tail, age * 0.6)), *at(age), heat, size)


# ── the sound ─────────────────────────────────────────────────────────────────────────────

def spectrum(m, n=32):
    """How loud it is from the lowest (0) to the highest (n - 1) of n bars right now, 0..1. Works with music.Music (three
    measured bands) and with tune.Now (five): what lies between them is a smooth guess."""
    if hasattr(m, "level"):
        at, v = (0.04, 0.22, 0.5, 0.75, 0.95), [m.level(k) for k in ("sub", "bass", "mid", "high", "air")]
    else:
        at, v = (0.1, 0.5, 0.88), [m.bass, m.mid, m.high]
    return np.interp((np.arange(n) + 0.5) / n, at, v).astype(np.float32)


def history(m, curve="bass", seconds=2.0, n=W):
    """A song's loudness curve (tune.Now.level) over the last so many seconds, newest last: a picture of the sound itself."""
    c = m.tune.curves.get(curve)
    if c is None:
        return np.zeros(n, np.float32)
    t = (m.pos - np.linspace(seconds, 0, n)) * 50
    return (np.interp(t, np.arange(len(c)), c, 0, 0) / 255).astype(np.float32)


# ── colour ────────────────────────────────────────────────────────────────────────────────

def tint(mask, color):
    """A mask in one colour."""
    return full(mask)[..., None] * np.asarray(color, np.float32)


def ramp(v, *stops):
    """Colours along a scale: stops are colours at equal distances from 0 to 1, or (place, colour)."""
    if len(stops[0]) != 2:
        stops = [(k / (len(stops) - 1), c) for k, c in enumerate(stops)]
    at, col = [s[0] for s in stops], np.array([s[1] for s in stops], np.float32)
    u = np.linspace(0, 1, 512)
    lut = np.stack([np.interp(u, at, col[:, k]) for k in range(3)], 1).astype(np.float32)
    return look_up(v, lut)


def look_up(v, lut):
    """A table of colours for 0..1, (n, 3)."""
    return lut.take((np.clip(full(v), 0, 1) * (len(lut) - 1) + 0.5).astype(np.int32), 0, mode="clip")


def over(below, above, mask):
    """`above` where the mask is, `below` elsewhere."""
    return below + (above - below) * full(mask)[..., None]


def add(*lights):
    """Light on light, never beyond full: bright parts bend toward white instead of being cut off."""
    x = lights[0]
    for more in lights[1:]:
        x = x + more
    peak = np.maximum(np.maximum(x[..., 0], x[..., 1]), x[..., 2])
    if peak.max() <= 1:
        return x
    peak = np.maximum(peak, 1)[..., None]
    return np.minimum(1, x / peak + (peak - 1) * 0.25)


# ── from where people stand ───────────────────────────────────────────────────────────────

def seen(light, metres=4.0):
    """The screen as the eye gets it in a dark room from that far: each lamp glares into its neighbours. Look at this too."""
    x = blur(np.asarray(light, np.float32), max(1, round(metres / 2.7)))
    return np.clip(bloom(x * 0.8, 14, 0.4), 0, 1)
