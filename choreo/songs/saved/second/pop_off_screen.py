"""What the LED screen shows while "Pop Off" plays: we are in the bottle, and very close to the gum.

It begins with bubbles that leave the screen and arrive on the ceiling exactly on the note, and grows from there: a bubble that
doesn't fit any more, gum that is chewed on the kick, a cork from below, soda, foam, and in the last drop paper falling out of
the ceiling through the picture and one bubble in which the whole room is mirrored. Two words, once each: POP is blown up in the
last silence and torn by the drop; OFF is all that is left when the band is cut, and the last hit tears it to confetti.

The scenes have the names of those in pop_off.py and use its clock and its places: a ball lands here and overhead in the same
frame. A metre in the room is 200 pixels here, and the DJ's left is the crowd's right: x is the same number with the same sign.
Everything is drawn as shade, 0 dark .. 1 light on something wet, and coloured at the end: see candy().
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from choreo import screen as S
from choreo.colors import WHITE
from choreo.room import BOOTH
from choreo.screen import H, W, X, Y
from . import pop_off as P
from .pop_off import BAR, CYAN, DROP_1, DROP_2, DROP_3, GRAPE, LAST_HIT, LIME, NECK, PINK, YELLOW, around, at, blink, dice, fade, now
from choreo.songs.show import Room

PX = 200.0                              # pixels in a metre
MOUTH = NECK[0] * PX                    # the triangle's tip, straight above
FIVE = (PINK, CYAN, YELLOW, GRAPE, LIME)
XX, YY = S.full(X), S.full(Y)
y1, x1 = Y[:, 0], X[0]


def ease(x, a=0.0, b=1.0):
    x = min(1.0, max(0.0, (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


# ── what everything is made of ────────────────────────────────────────────────────────────
@lru_cache(maxsize=64)
def _candy(color):
    c = np.array(color, np.float32)
    at_, col = (0, 0.12, 0.5, 0.74, 0.88, 1), np.stack([0 * c, 0.05 * c, 0.5 * c, c, 0.55 * c + 0.45 * WHITE, WHITE])
    u = np.linspace(0, 1, 256)
    return np.stack([np.interp(u, at_, col[:, k]) for k in range(3)], 1).astype(np.float32)


def candy(shade, color):
    """Shade becomes light: black, deep colour, full colour, and white where it is wet."""
    return _candy(tuple(np.round(np.asarray(color, float), 2))).take((np.clip(shade, 0, 1) * 255).astype(np.uint8), 0)


def paint(img, win, shade, cover, color, light=1.0):
    """Lays something on the picture: it hides what is behind it."""
    a = cover[..., None]
    part = img[win]
    part *= 1 - a
    part += candy(shade * light, color) * a                                  # dim means deep in colour: a dimmed white would be grey


def window(x, y, rx, ry):
    """The part of the screen around (x, y), or None."""
    x0, x1_ = max(0, int(x - rx + W / 2) - 1), min(W, int(x + rx + W / 2) + 2)
    y0, y1_ = max(0, int(H / 2 - y - ry) - 1), min(H, int(H / 2 - y + ry) + 2)
    return (slice(y0, y1_), slice(x0, x1_)) if x0 < x1_ and y0 < y1_ else None


def gloss(nx, ny, slide=0.0, thin=0.0):
    """Shade of something round and wet. nx, ny: how it is turned, -1..1. A window is mirrored in it; slide moves the window.
    thin 0..1: gum stretched so far that the dark shows through."""
    rr = nx * nx + ny * ny
    nz = np.sqrt(np.maximum(0, 1 - rr))
    rim = (1 - nz) ** 2
    body = 0.2 + 0.5 * np.clip(0.72 * nz + 0.55 * ny - 0.3 * nx, 0, 1)
    if thin:
        body = body * (1 - thin) + thin * (0.13 + 0.5 * rim)
    mx, my = 2 * nz * nx - slide, 2 * nz * ny
    pane = np.clip((0.3 - np.abs(mx + 0.55)) * 9, 0, 1) * np.clip((0.25 - np.abs(my - 0.6)) * 9, 0, 1) * np.clip((0.52 - rr) * 14, 0, 1)
    low = np.clip((0.1 - np.abs(rr - 0.74)) * 9, 0, 1) * np.clip((nx - ny - 0.95) * 4, 0, 1)
    return np.maximum(body + 0.16 * rim, np.maximum(pane * 0.98, 0.72 * low))


def ball(img, x, y, rx, ry, color, light=1.0, slide=0.0, thin=0.0):
    win = window(x, y, rx, ry)
    if win is None or rx < 1.5:
        return
    nx, ny = (X[:, win[1]] - x) / rx, (Y[win[0]] - y) / ry
    r = np.sqrt(nx * nx + ny * ny)
    cover = np.clip((1 - r) * min(rx, ry) + 0.5, 0, 1)
    paint(img, win, gloss(nx, ny, slide, thin), cover, color, light)


def bubble(img, x, y, r, color, light=1.0, w=3.0):
    """Air in soda: only its skin shines, most where the light comes from."""
    win = window(x, y, r + 2, r + 2)
    if win is None or r < 2:
        return
    dx, dy = X[:, win[1]] - x, Y[win[0]] - y
    d = np.sqrt(dx * dx + dy * dy)
    skin = np.clip(0.5 + w / 2 - np.abs(d - r + w / 2), 0, 1)
    side = 0.62 + 0.38 * (dy - dx) / (1.414 * np.maximum(d, 1))
    glint = np.clip(2.2 - np.abs(d - 0.66 * r), 0, 1) * np.clip((dy - dx) / np.maximum(d, 1) * 4 - 4.4, 0, 1)
    inside = np.clip(r - d, 0, 1) * 0.16 * (d / r) ** 2
    shade = np.maximum(np.maximum(skin * side * 0.85, glint), inside)
    img[win] += candy(shade * light, color)


def giant(img, x, y, r, color, t, thin=0.0, light=1.0, cover=None):
    """The bubble that doesn't fit: we see a piece of its skin. A window slides over it. thin 0..1: the gum gets pale where it is
    stretched most, around the middle, and there are clouds in it, drawn out sideways, through which one sees the dark."""
    if r < 1.5:
        return
    if r < 60 and cover is None:
        return ball(img, x, y, r, r, color, light, 0.3 * math.sin(0.9 * t))
    nx, ny = (X - x) / r, (Y - y) / r
    rr = nx * nx + ny * ny
    nz = np.sqrt(np.maximum(0, 1 - rr))
    rim = np.minimum((1 - nz) ** 2, 0.55)
    body = 0.4 + 0.2 * Y / 32 * min(1.0, 60 / r + 0.4)
    if thin:
        cloud = S.noise(X / 90 + 0.35 * t, Y / 26 - 0.5 * t, 0.8 * t, 3)
        weak = np.exp(-((X - x) / (0.42 * r)) ** 2)
        body = body * (1 - thin) + thin * (0.1 + 0.5 * cloud * cloud + weak * (0.34 + 0.2 * thin) * (0.45 + 0.8 * cloud))
    mx = 2 * nz * nx
    s = 0.62 * math.sin(0.9 * t) - 0.25
    lean = mx - 0.1 * ny * r / 60 - 0.1 * (Y / 32) ** 2
    pane = np.clip((0.16 - np.abs(lean - s)) * 16, 0, 1) + 0.55 * np.clip((0.03 - np.abs(lean - s - 0.25)) * 40, 0, 1)
    pane = pane * np.clip((26 - np.abs(Y - 1)) / 2.5, 0, 1)                    # its frame: a bar of dark above and below
    shade = np.maximum(body + 0.55 * rim, pane * (0.93 - 0.08 * thin))
    a = np.clip((1 - np.sqrt(rr)) * r + 0.5, 0, 1)
    paint(img, slice(None), shade, a if cover is None else a * cover, color, light)


def strand(shade, x, lean=0.0, neck=4.0, foot=12.0, cut=-1.0, sway=0.0, top=32.0, low=-32.0):
    """One string of gum from the upper to the lower edge, thin in the middle. cut >= 0: seconds since it broke; both ends snap back."""
    mid, half = (top + low) / 2, max(1.0, (top - low) / 2)
    v = (y1 - mid) / half
    a = np.abs(v)
    w = neck + (foot - neck) * a ** 3
    c = x + lean * v
    gone = 0.0
    if cut >= 0:
        gone = 1 - math.exp(-cut / 0.09)
        c = c + 7 * np.sin(5 * a + 34 * cut) * (1 - a) * math.exp(-cut / 0.15) * np.sign(v)
        w = w * (1 - 0.35 * gone) + 3.6 * np.exp(-((a - gone - 0.05) / 0.12) ** 2)
        if gone > 0.93:
            return
    c = c + sway * (1 - v * v)
    n = int(abs(lean) + abs(sway) + foot + 14)
    i, j = max(0, int(x + W / 2) - n), min(W, int(x + W / 2) + n)
    if i >= j:
        return
    if gone:
        w = w * np.sqrt(np.clip((a - gone) * half / 6 + 0.02, 0, 1))
    w = np.maximum(w, 1.2)[:, None]
    s = (X[:, i:j] - c[:, None]) / w
    on = np.clip((1 - np.abs(s)) * w + 0.5, 0, 1) * (np.clip((a - gone) * half + 0.5, 0, 1) if gone else 1.0 * (a >= 0))[:, None] * (a <= 1)[:, None]
    lit = 0.3 + 0.5 * np.sqrt(np.maximum(0, 1 - s * s)) * (0.9 - 0.45 * s)
    lit = np.maximum(lit, np.clip(1.4 - np.abs(s + 0.35) * w * 0.9, 0, 1) * 0.97)
    part = shade[:, i:j]
    np.copyto(part, on * lit, where=on > 0.5)
    np.maximum(part, on * lit, out=part)


def flesh(shade, edge, up):
    """A mass of gum above (up) or below the line `edge` (one height for each column): wet along its lip."""
    d = (Y - edge) if up else (edge - Y)
    on = np.clip(d + 0.5, 0, 1)
    shine = np.clip(1.6 - np.abs(d - 5), 0, 1) * np.clip(S.noise(X / 34, 0.5 + up, 0, 9) * 6 - 2.4, 0, 1)
    np.maximum(shade, on * np.maximum(0.3 + 0.42 * np.exp(-d.clip(0) / 6), shine), out=shade)


STRINGS = [(-236, 9, .55), (-201, -14, .9), (-168, 6, .4), (-131, 18, .75), (-97, -8, .3), (-66, 12, .62), (-30, -16, .22), (4, 5, .5),
           (37, 14, .26), (72, -10, .68), (104, 17, .36), (139, -6, .8), (171, 10, .46), (206, -15, 1.0), (240, 7, .6)]


def snap_back(img, x, age, color, t, thin=1.0, seed=0, long=1.0, cutter=-1.0, light=1.0):
    """The big bubble has burst at x: a hole opens to both sides, its lip rolls up thick, and behind it the gum hangs in strings
    until they break, from the hole outwards. cutter >= 0: seconds since something cut all that were left."""
    reach = 330 + abs(x)
    away = 14 + reach * (1 - math.exp(-age / 0.11))
    lip = away * (1 + 0.1 * np.sin(Y / 9 + seed) + 0.05 * np.sin(Y / 4.1 + 2 * seed))
    d = np.abs(X - x) - lip                                                  # beyond the lip there still is film
    if away < reach:
        giant(img, x, 0, reach, color, t, thin, light, np.clip(d, 0, 1))
        roll = np.clip(1 - np.abs(d - 5) / 7, 0, 1)
        paint(img, slice(None), 0.45 + 0.55 * roll, np.clip(roll * 4, 0, 1), color, light)
    shade = np.zeros((H, W), np.float32)
    left = 15 * math.exp(-age / (0.4 * long))
    if left > 1:                                                            # what sticks to the edges of the screen
        drip = left * (0.35 + 1.3 * S.noise(X / 21 + 5 * seed, 0.5, 0, 4)[0] ** 2)
        open_ = np.abs(x1 - x) < away - 12
        flesh(shade, np.where(open_, 32 - drip, 40), True)
        flesh(shade, np.where(open_, -32 + drip[::-1], -40), False)
    for k, (sx, lean, brk) in enumerate(STRINGS):
        sx = sx + 14 * (dice(k, seed) - 0.5)
        born = -0.11 * math.log(max(1e-3, 1 - min(0.999, max(0.0, abs(sx - x) - 14) / reach)))
        if age < born:
            continue
        cut = age - born - long * brk * (0.8 + 0.4 * dice(k, seed + 3))
        if cutter >= 0:
            cut = max(cut, cutter)
        a = age - born
        strand(shade, sx, lean, 1.4 + 8 * math.exp(-a / (0.22 * long)), 13 * math.exp(-a / (1.1 * long)) + 2, cut,
               5 * math.sin(26 * a + k) * math.exp(-a / 0.3))
    paint(img, slice(None), shade, np.clip(shade * 6, 0, 1), color, light)


def flash(img, age, much=1.0, color=PINK):
    """The blink of an impact: white, then a breath of colour, then really nothing."""
    if 0 <= age < 0.16:
        u = min(1.0, age / 0.05)
        img += ((1 - u) * WHITE + u * color) * (much * (1 - age / 0.16) ** 2.5)


def comet(img, x0, y0, x1_, y1_, fat, color, light=1.0):
    """A drop of gum with its string behind it: thick at the second end."""
    win = window((x0 + x1_) / 2, (y0 + y1_) / 2, abs(x1_ - x0) / 2 + fat + 2, abs(y1_ - y0) / 2 + fat + 2)
    if win is None:
        return
    dx, dy = x1_ - x0, y1_ - y0
    px, py = X[:, win[1]] - x0, Y[win[0]] - y0
    u = np.clip((px * dx + py * dy) / max(1e-3, dx * dx + dy * dy), 0, 1)
    ox, oy = px - u * dx, py - u * dy
    w = 1.2 + (fat - 1.2) * u ** 5
    d = np.sqrt(ox * ox + oy * oy) / w
    lit = 0.45 + 0.4 * np.sqrt(np.maximum(0, 1 - d * d)) + np.clip(1.3 - np.hypot(ox + 0.35 * w, oy - 0.35 * w) / (0.22 * w + 0.8), 0, 1) * 0.6 * (u > 0.8)
    paint(img, win, lit, np.clip((1 - d) * w + 0.5, 0, 1), color, light)


def pop(img, x, y, r, age, color, core=YELLOW, seed=0, light=1.0):
    """A bubble of radius r bursts: a blink, a ring, and its skin flies off in drops that pull strings behind them."""
    if age > 0.42:
        return
    go = 1 - math.exp(-age / 0.1)
    out = r * (0.8 + 1.5 * go)
    win = window(x, y, out + 6, out + 6)
    if win is not None:
        d = np.sqrt((X[:, win[1]] - x) ** 2 + (Y[win[0]] - y) ** 2)
        w = 2 + 0.2 * r * (1 - go)
        img[win] += (np.clip((w - np.abs(d - out + w)) / 2, 0, 1) * max(0.0, 1 - age / 0.2) ** 1.5)[..., None] * (core * light)
        if age < 0.1:                                                       # hot in the middle, and gone before it could turn grey
            np.maximum(img[win], candy(np.clip((r * (1.05 - 10 * age) - d) / 5, 0, 1), core) * np.float32(light), out=img[win])
    late = max(0.0, age - 0.05)
    for k in range(7):
        a = math.tau * (k + 0.6 * dice(k, seed)) / 7
        far = r * (0.75 + (0.9 + 0.9 * dice(k, seed + 1)) * go)
        back = r * 0.5 + (far - r * 0.5) * min(1.0, late / 0.17) ** 1.5
        fat = r * (0.24 + 0.14 * dice(k, seed + 2)) * (1 - (age / 0.42) ** 2)
        if fat > 1.3:
            c, s_ = math.cos(a), math.sin(a) * 0.8
            comet(img, x + c * back, y + s_ * back, x + c * far, y + s_ * far - 60 * age * age, fat, color, light)


def voice(img, m, start, end=1e9, place=P.anywhere, r=24.0, skin=PINK, core=YELLOW, y=0.0, swell=0.4, light=1.0):
    """The words, the same bubbles as overhead: each swells before its word and bursts on it."""
    for k, age in around(m, "vocal", swell, 0.45, start, end):
        x = place(k)[0] * PX
        h = y + 12 * (dice(k, 2) - 0.5)
        if age < 0:
            u = 1 + age / swell
            n = r * u ** 0.6
            ball(img, x, h - 10 * (1 - u), n, n, skin, min(1.2, light * (0.45 + 0.5 * u)), 0.3 * u)
        else:
            pop(img, x, h, r, age, skin, core, k, min(1, light))


HX, HY = XX[::2, ::2] + 0.5, YY[::2, ::2] - 0.5


def _twice(a):
    """From half the size to the full one, soft."""
    a = np.repeat(np.repeat(a, 2, 0), 2, 1)
    a[:, 1:-1] = 0.5 * (a[:, 1:-1] + 0.5 * (a[:, :-2] + a[:, 2:]))
    a[1:-1] = 0.5 * (a[1:-1] + 0.5 * (a[:-2] + a[2:]))
    return a


def packed(t, size, x=0.0, y=0.0, seed=0, tight=14.0):
    """Foam: bubbles so close that they press each other flat. x, y: where its middle is. tight: how sharp the corners are.
    (shade of the wet walls and glints, number of the bubble), half as many pixels each way: see _twice()."""
    gx, gy = (HX - x) / size + 40, (HY - y) / size + 40
    i, j = np.floor(gx).astype(np.int32), np.floor(gy).astype(np.int32)
    fx, fy = gx - i, gy - j
    h = S.dice(900 + seed, 3, 4096)
    a = near = nx = ny = None
    crowd = np.zeros_like(fx)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            n = ((i + ox) * 57 + (j + oy) * 113) & 4095
            px, py = h[0].take(n), h[1].take(n)
            dx = fx - (ox + 0.5 + 0.3 * np.sin(math.tau * px + t * (0.5 + px)))
            dy = fy - (oy + 0.5 + 0.3 * np.sin(math.tau * py + t * (0.5 + py)))
            d = np.sqrt(dx * dx + dy * dy)
            crowd += np.exp(-tight * d)
            if a is None:
                a, near, nx, ny = d, n, dx, dy
            else:
                c = d < a
                near, nx, ny, a = np.where(c, n, near), np.where(c, dx, nx), np.where(c, dy, ny), np.where(c, d, a)
    wall = (-np.log(np.maximum(crowd - np.exp(-tight * a), 1e-9)) / tight - a) * size * 0.6      # 0 between two bubbles
    up = (ny - nx) / np.maximum(a, 0.05) * 0.707                                               # 1 where the light comes from
    skin = np.clip(1.25 - np.abs(wall - 0.6) / (1.1 + size / 34), 0, 1) * (0.62 + 0.3 * up)
    glint = np.clip(1.4 - np.abs(wall - 0.13 * size - 1.5) / (0.5 + size / 40), 0, 1) * np.clip(up * 5 - 3.7, 0, 1)
    return np.maximum(np.maximum(skin, glint), 0.1 + 0.16 * a), h[2].take(near), wall


def liquid(img, surface, color, m, deep=0.3, line=1.0, light=1.0):
    """Soda below a line (one height for each column): bright under its surface, slow light in the depth."""
    d = surface - Y
    on = np.clip(d + 0.5, 0, 1)
    wave = S.noise(X / 70 + 0.3 * m.pos, Y / 17 + 0.25 * m.pos, 0.5 * m.pos, 5)
    shade = deep * (0.55 + 0.9 * wave) + 0.28 * np.exp(-d.clip(0) / 7)
    shade = np.maximum(shade, np.clip(2.1 - np.abs(d - 1.5), 0, 1) * 0.92 * line)
    paint(img, slice(None), shade, on, color, light)


def rising(img, t, color, n=9, speed=60.0, big=9.0, light=0.8, seed=0, floor=-32.0, top=None, spread=250.0):
    """Bubbles on their way up, n at a time; they leave at the top (or burst at the surface, top: a function of x)."""
    for k in range(n):
        r = big * (0.55 + 0.9 * dice(k, seed))
        trip = (H + 2 * r + 20) / (speed * (0.7 + 0.6 * dice(k, seed + 2)))
        life = t / trip + dice(k, seed + 1)
        j, u = int(life), life % 1
        x = (dice(k * 7 + j * 3, seed) - 0.5) * 2 * spread + 5 * math.sin(9 * u + k)
        y = floor - r + (H + 2 * r + 20) * u
        if top is None or y + r < top(x):
            bubble(img, x, y, r, color, light)


# ── paper ─────────────────────────────────────────────────────────────────────────────────
def sheet(img, x, y, a, b, angle, tip, color, light=1.0):
    """One piece of confetti, a x b pixels (half sizes), turned by `angle`; tip: how far it is tumbled over, its other side is darker."""
    c = math.cos(tip)
    b2 = max(1.0, abs(c) * b)
    n = math.hypot(a, b2) + 1
    win = window(x, y, n, n)
    if win is None:
        return
    ca, sa = math.cos(angle), math.sin(angle)
    dx, dy = X[:, win[1]] - x, Y[win[0]] - y
    u, v = dx * ca + dy * sa, dy * ca - dx * sa
    on = np.clip(a - np.abs(u) + 0.5, 0, 1) * np.clip(b2 - np.abs(v) + 0.5, 0, 1)
    bend = np.clip(0.5 + 0.55 * np.cos(1.7 * u / a + 2.2 * tip), 0, 1)           # it isn't flat: a soft light runs along it
    gloss_ = max(0.0, math.cos(tip - 0.6)) ** 8 if c > 0 else 0.0
    shade = (0.3 + (0.42 if c > 0 else 0.16) * bend + 0.3 * gloss_ * bend) * light
    paint(img, win, shade, on, color)


def falling(img, t, n=16, colors=FIVE, speed=70.0, size=11.0, seed=0, light=1.0, since=1e9):
    """Confetti on its way down from the ceiling, through the picture. since: only what set out that many seconds ago or later."""
    for k in range(n):
        s = size * (0.7 + 0.7 * dice(k, seed))
        way = H + 4 * s
        trip = way / (speed * (0.7 + 0.6 * dice(k, seed + 1)))
        life = t / trip + dice(k, seed + 2)
        j, u = math.floor(life), life % 1
        if u * trip > since:
            continue
        g = k * 5 + j * 3
        x = (dice(g, seed + 3) - 0.5) * 540 + 16 * math.sin(5 * u + g)
        y = H / 2 + 2 * s - way * u
        sheet(img, x, y, s * 1.25, s * 0.8, 2.6 * dice(g) + 1.5 * math.sin(4 * u + g), 11 * u * (0.6 + 0.6 * dice(g, 1)) + g, colors[g % len(colors)], light)


# ══ the song ══════════════════════════════════════════════════════════════════════════════
def first_bubbles(q, m, r):
    """Black. A bubble rises at the bottom of the screen, passes its upper edge on the stab, and there it is on the ceiling.
    Every one is a bit bigger; the last don't quite fit any more."""
    img = S.dark()
    for k, age in around(m, "lead", 1.15, 0.3, 0, at(8)):
        size = 11 + 1.9 * k
        u = 1 + age / 1.15
        x = ((dice(k) - 0.5) * 2.3 + 0.12 * math.sin(k)) * PX + 6 * math.sin(6 * u) * (1 - u)
        y = -32 - size + (64 + size) * max(0.0, u) ** 1.25
        bubble(img, x, y, size * (0.75 + 0.25 * u), CYAN if k >= 6 and k % 2 else PINK, 0.35 + 0.65 * u, 3 + size / 12)
    return img


def the_big_bubble(q, m, r):
    """Bar 8. The gum is blown up: it fills the screen, doesn't fit any more, and gets thin; light slides over it."""
    img = S.dark()
    left = DROP_1 - m.pos
    if left < 0.07:
        return img
    puff = sum(fade(a, 0.12) for _, a in around(m, "vocal", 0, 0.5, at(8), DROP_1))
    u = q.u
    size = 5 + 400 * u ** 2.6 + 6 * puff * u
    y = -40 + min(40, size * 1.15) if size < 40 else 0
    giant(img, MOUTH + 3 * u * math.sin(m.pos * 60) * (u > 0.6), min(0, y), size, PINK, 3.2 * u, ease(u, 0.45, 1.0) * 0.95)
    return img


def chew(m, start, wide, seed=0):
    """The gum between the teeth: shut on the kick, then it opens and the strings hold on, until the snare cuts them."""
    k, age, to = now(m, "kick", start)
    snare = now(m, "snare", start)[1]
    shade = np.zeros((H, W), np.float32)
    if k < 0:
        return shade
    gap = 54 * (1 - math.exp(-age / 0.15)) * min(1.0, to / 0.1)
    bend = (np.abs(x1) / wide) ** 4 * 60
    bump = 5 * S.noise(X / 44 + 9 * dice(k), 0.5, 0, 6)[0] + bend
    top, low = gap / 2 + bump - 2, -gap / 2 - bump[::-1] + 2
    flesh(shade, top, True)
    flesh(shade, low, False)
    n = max(3, int(wide / 26))
    for i in range(n):
        x = (i + 0.5 + 0.5 * (dice(i, k % 7) - 0.5)) / n * 1.2 * wide - 0.6 * wide
        brk = 0.25 + 0.7 * dice(i, k % 5 + 2)
        cut = max(age - brk, snare if snare < age else -1)
        j = int(np.clip(x + W / 2, 0, W - 1))
        strand(shade, x, 12 * (dice(i, 4) - 0.5), 1.6 + 6 * math.exp(-age / 0.2), 11, cut, 3 * math.sin(30 * age + i) * math.exp(-age / 0.2), top[j] + 3, low[j] - 3)
    return shade


def gum_pops(q, m, r):
    """9-16. It bursts on the one, and hangs in strings until the first snare. Then somebody chews: shut on the kick, open, strings,
    snap. First only in the middle of the screen, from 13 on from side to side."""
    img = S.dark()
    age = q.beat * m.tune.beat_s
    hit, snare = now(m, "kick", DROP_1)[1], now(m, "snare", DROP_1)[1]
    if m.bar < 9.74:
        snap_back(img, MOUTH, age, PINK, 3.2 + age, 0.95, 1, 1.0, m.pos - at(9.5))
        flash(img, age)
    else:
        shade = chew(m, at(9.7), 130 + 200 * ease(m.bar, 12.9, 13.05))
        paint(img, slice(None), shade, np.clip(shade * 6, 0, 1), PINK, 0.75 + 0.25 * fade(hit, 0.12))
    img += (np.exp((np.abs(X) - 256) / (26 + 60 * min(snare, 0.4))) * (0.9 * fade(snare, 0.12)))[..., None] * CYAN
    return img


def balloon(q, m, r):
    """17-20: eight puffs and it is as big as the screen; cyan runs in from the ends, pink comes back, and it goes pfff."""
    img = S.dark()
    n, step, since = int(q.beat // 4), int(q.beat % 4 * 2), (q.beat * 2 % 1) * m.tune.beat_s / 2
    puff = 1 - math.exp(-since / 0.05)
    sizes = (0, 14, 22, 34, 50, 74, 110, 170, 300)
    if n == 0:
        size = sizes[step] + (sizes[step + 1] - sizes[step]) * puff
        giant(img, MOUTH, min(0, -36 + size), size, PINK, 0.4 * q.beat, 0.0)
    elif n < 3:
        old, new = (PINK, CYAN) if n == 1 else (CYAN, PINK)
        edge = 256 * (1 - (step + puff) / 8)
        size = 300 + 14 * math.exp(-since / 0.08)
        giant(img, MOUTH, 0, size, old, 0.4 * q.beat, 0.5 * (n == 2))
        d = np.abs(X - MOUTH * (n == 1)) - edge + 5 * np.sin(Y / 8 + step)
        giant(img, MOUTH, 0, size, new, 0.4 * q.beat, 0.5, 1.0, np.clip(d, 0, 1))
        img += (np.exp(-(d / 5) ** 2) * fade(since, 0.12) * 0.7)[..., None] * WHITE
    elif step < 4:
        size = (200, 90, 42, 18, 6)[step] * (1 - puff) + (90, 42, 18, 6)[step] * puff
        x = MOUTH + (0, 60, -50, 40, 0)[step + 1] * puff + (0, 60, -50, 40)[step] * (1 - puff)
        giant(img, x, 0, size, PINK, 3.0, 0.4)
    else:
        voice(img, m, at(20), at(21), r=26)
    if m.bar > 20.72:                                                       # the roll picks it up: cyan closes in from both ends
        reach = 256 * (1 - ease(m.bar, 20.72, 20.99))
        a = now(m, "clap", at(20.7))[1]
        shade = np.clip(np.abs(X) - reach, 0, 1) * (0.35 + 0.35 * fade(a, 0.05) + 0.4 * np.exp((reach - np.abs(X)) / 12))
        img += candy(shade, CYAN)
    return img


def juggle(img, balls, floor=-32.0, size=40.0, lift=80.0):
    """The balls that fly over the ceiling, seen from the side. balls: [((x, z, height, seconds since it landed, n), colour, light)]"""
    for (x, _, high, age, n), color, light in sorted(balls, key=lambda b: b[0][2]):
        s = 0.42 * fade(age, 0.08) * math.cos(min(age, 0.3) * 18) if high < 0.5 else 0
        ry = size * (1 - s)
        y = floor + ry + lift * high
        ball(img, x * PX, y, size * (1 + 0.8 * s), ry, color, light, 0.25 * math.sin(3 * age + n))
        if age < 0.5:                                                       # where it fell the floor lights up
            d = np.abs(X - x * PX) - size - 340 * age
            img += (np.clip(1 - np.abs(d) / 16, 0, 1) * np.clip((floor + 7 - Y) / 3, 0, 1) * fade(age, 0.16) * light)[..., None] * color


def two_balls(q, m, r):
    """21-23: the pink and the cyan ball from overhead, from the side: they leave through the upper edge."""
    img = S.dark()
    both = []
    for b, color in enumerate((PINK, CYAN)):
        t = q.beat - 2 * b
        u = (t % 4) / 4
        high = abs(math.sin(math.pi * u)) ** 0.8
        both.append((((1 - 2 * b) * (0.85 - 0.35 * high), 0, high, u * 4 * m.tune.beat_s, t // 4), color, 1.0))
    juggle(img, both, size=44, lift=50)
    return img


def three_words(q, m, r):
    """24: stop. Left, right, middle: three bubbles, each bigger, each bursts on its word."""
    img = S.dark()
    first = int(np.searchsorted(P._notes("vocal"), at(24) - 0.05))
    for k, age in around(m, "vocal", 0.4, 0.5, at(24), at(25)):
        j = (k - first) % 3
        x, size = (-180, 180, 0)[j], (34, 46, 70)[j]
        if age < 0:
            n = size * (1 + age / 0.4) ** 0.6
            ball(img, x, 0, n, n, PINK, 1.0, 0.5 * age)
        else:
            pop(img, x, 0, size, age, PINK, YELLOW, k)
    return img


# ── the cork ──────────────────────────────────────────────────────────────────────────────
@lru_cache(maxsize=1)
def _cork():
    """Its underside: grain, and how far every pixel is from its middle."""
    d = np.hypot(XX - MOUTH, YY)
    a = np.arctan2(YY, XX - MOUTH)
    _, who, wall = (_twice(v) for v in packed(0.0, 9.0, 0, 0, 3))                          # pressed from crumbs, each another brown
    grain = (0.45 + 0.55 * who) * np.clip(0.55 + wall / 2.5, 0, 1) * (0.8 + 0.4 * S.noise(XX / 3, YY / 3, 0, 21))
    return d.astype(np.float32), a.astype(np.float32), grain.astype(np.float32)


CORK = np.array([0.75, 0.27, 0.05], np.float32)


def shake(q, m, r):
    """25-26.5: we look up from inside: the cork, black, and a hair of light around it. Everything that bubbles rushes toward it,
    the light gets wider, it rattles with the synth. The last quarter of a second: black."""
    img = S.dark()
    left, u = DROP_2 - m.pos, q.u
    if left < 0.22:
        return img
    k, age, _ = now(m, "lead", at(25) - 0.05)
    d, a, grain = _cork()
    size = 104 - 4 * u
    dx = (5 if k % 2 else -5) * fade(age, 0.05) * (0.4 + u) + 1.2 * u * math.sin(m.pos * 70)
    rim = np.sqrt((X - MOUTH - dx) ** 2 + Y ** 2) - size
    leak = (0.8 + 3.6 * u * u) * (0.75 + 0.5 * np.sin(3 * a + 1.3 * k))
    ring = np.exp(-np.clip(rim, 0, None) / (2 + 26 * u * u + 5 * fade(age, 0.1))) * (rim > 0) * (0.3 + 0.6 * u + 0.3 * fade(age, 0.1))
    ring = np.maximum(ring, np.clip(leak + 1 - np.abs(rim - leak), 0, 1) * (0.5 + 0.5 * u))
    img += candy(ring, CYAN)
    img += (np.clip(-rim, 0, 1) * grain * (0.05 + 0.3 * u * u * np.exp(rim.clip(None, 0) / 34)))[..., None] * CORK
    t = m.pos * (0.5 + 0.9 * u)
    for i in range(int(6 + 16 * u)):
        life = t * (0.7 + 0.6 * dice(i, 3)) + dice(i, 5)
        j, w = int(life), life % 1
        g = math.tau * dice(i * 3 + j, 1)
        far = size + 8 + 190 * (1 - w) ** 1.6
        x, y = MOUTH + math.cos(g) * far * 1.4, math.sin(g) * far * 0.35
        if abs(x - MOUTH) > size:
            bubble(img, x, y, 3 + 5 * dice(i), CYAN, 0.3 + 0.5 * w)
    return img


def rush(m, age, white=0.0, start=0.6, seed=5):
    """Foam that comes out of the neck and flies at us: small and far at first, then as big as heads."""
    z = start + 1.5 * (1 - math.exp(-age / 0.28)) + 0.7 * age
    shade, who, wall = packed(m.beat, 34 * z, MOUTH, 0, seed)
    if white:
        shade = np.maximum(shade, (who < white) * np.clip(wall / (5 * z), 0, 1) ** 0.5)
    return _twice(shade)


def cork_flies(q, m, r):
    """The drop: there it goes, small in an instant; light where it was, and the soda comes."""
    age = q.beat * m.tune.beat_s
    d, a, grain = _cork()
    on = blink(m) if age > 0.3 else 1.0
    hole = 104 / (1 + 11 * age)
    shade = (0.15 + rush(m, age, 0.3 * on)) * (0.6 + 0.4 * on) + np.exp(-np.clip(d - hole, 0, None) / (24 + 700 * max(0, 0.15 - age))) * (0.3 + 0.8 * fade(age, 0.15)) * (age < 0.7)
    img = candy(shade, PINK)
    if age < 0.6:
        dd = np.sqrt((X - MOUTH) ** 2 + (Y - 40 * age) ** 2)
        paint(img, slice(None), S.field(0.0), np.clip(hole * 0.98 - dd, 0, 1), CYAN)
        img += (np.clip(hole * 0.98 - dd, 0, 1) * grain * 0.5)[..., None] * CORK
    return img


# ── drop 2 ────────────────────────────────────────────────────────────────────────────────
def shaken(q, m, r):
    """27-30: the kick shoots pink soda up out of the picture and over the ceiling. The snare's wave comes back over the ceiling
    from the far wall; when it gets here it runs down the screen."""
    img = S.dark()
    k, age, _ = now(m, "kick", at(27))
    n, snare, _ = now(m, "snare", at(27))
    x0 = MOUTH + 70 * (dice(k) - 0.5)
    ray = (X - x0) / (Y + 62)
    fan = (1.3 if k % 3 else 2.0) * (0.5 + 1.1 * (1 - math.exp(-age / 0.08)))
    streak = S.noise(ray * 7 + 3 * k, np.sqrt((X - x0) ** 2 + (Y + 62) ** 2) / 36 - 7 * age, 0, 50)
    foot = -34 + 80 * ease(age, 0.3, 0.8)                                   # it tears off below and follows
    on = np.clip((fan * (0.8 + 0.4 * streak) - np.abs(ray)) * 30, 0, 1) * np.clip((Y - foot) / 5 + 6 * (streak - 0.3), 0, 1)
    on = on * (Y < -32 + 1100 * age)
    paint(img, slice(None), 0.18 + 0.75 * streak + 0.35 * fade(age, 0.08), on, PINK, P.warm(m, at(27)) if snare < age else 1.0)
    back = snare - 0.2                                                      # how long the wave is over the ceiling
    img += (np.clip(1 - np.abs(Y - 30) / 4, 0, 1) * fade(snare, 0.1))[..., None] * (0.8 * CYAN + 0.2 * WHITE)
    if 0 < back < 1.2:
        edge = 34 - 74 * (1 - math.exp(-back / 0.13)) * (0.55 + 0.75 * S.noise(X / 30 + 7 * n, 0.5, 0, 8)[0])
        d = Y - edge
        shade = np.clip(d + 0.5, 0, 1) * np.maximum(0.25 + 0.5 * np.exp(-d.clip(0) / 9), np.clip(1.8 - np.abs(d - 3), 0, 1))
        paint(img, slice(None), shade * min(1, 1.3 * fade(back, 0.3)), np.clip(d + 0.5, 0, 1) * min(1, 4 * fade(back, 0.25)), CYAN)
    voice(img, m, at(30), at(31), lambda k: ((-0.85, 0.85)[k % 2], 4.53), 34, CYAN)
    return img


def trampoline(q, m, r):
    """31-34: a sheet of gum from side to side, and the ball falls into it on every hit. Kick pink, snare cyan."""
    img = S.dark()
    if m.bar < 34.62:
        here = lambda k: ((-0.5, 3.4), (0.4, 6.2), (0.6, 4.2), (-0.4, 3.0), (0.5, 6.6))[k % 5]  # noqa: E731
        x, z, high, age, n = P.hop(m, "hits", here, at(31), 0.85)
        color = CYAN if now(m, "snare", at(31))[1] < now(m, "kick", at(31))[1] else PINK
        landed = here(n)[0] * PX
        dent = 24 * fade(age, 0.16) * math.cos(min(age, 0.6) * 21)
        far = np.abs(x1 - landed)
        line = -15 - dent * np.exp(-(far / 85) ** 2) + 6 * fade(age, 0.3) * np.sin(far / 17 - 34 * age) * np.clip((900 * age - far) / 90, 0, 1)
        thick = 7 + 5 * m.hit("wub", 0.13)
        d = (Y - line[None, :]) / thick
        s = np.clip(1 - np.abs(d), 0, 1)
        shade = np.clip(0.35 + 0.45 * d + 0.3 * s, 0, 0.8)
        shade = np.maximum(shade, np.clip(2 - np.abs(d * thick - 3), 0, 1))
        paint(img, slice(None), shade, np.clip(s * thick, 0, 1), color)
        size = 31
        low = np.interp(x * PX, x1, line)
        s = 0.25 * fade(age, 0.09)
        ball(img, x * PX, low + thick * 0.6 + size * (1 - s) + 42 * high, size * (1 + s), size * (1 - s), color, 1.0, 0.3 * math.sin(4 * age + n))
    voice(img, m, at(32) if m.bar < 34.4 else at(34.6), at(35) - 0.03, lambda k: ((dice(k) - 0.5) * 2.2, 0), 26, PINK, YELLOW, 6)
    return img


def straws(q, m, r):
    """35-38: the screen is one fat straw. The kick sucks pink through it, the snare blows cyan back."""
    img = S.dark()
    if m.bar < 38.62:
        kick, snare = now(m, "kick", at(35)), now(m, "snare", at(35))
        for (k, age, _), color, turn, other in ((kick, PINK, 1, snare), (snare, CYAN, -1, kick)):
            if k < 0 or (other[1] < age and age > 0.9):
                continue
            way = turn if k % 4 < 2 else -turn
            along = X * way / 256
            front = -1.05 + 2.3 * (1 - math.exp(-age / 0.07))
            tail = -1.05 + 2.3 * ease(age, 0.25, 0.75)
            run = 0.9 * (1 - math.exp(-age / 0.25))
            bulge = 0.1 * (1 - (Y / 32) ** 2)
            stripe = S.stripes((X * way / 256 - run) * 3.2 + Y / 110, 0.52, 1.5)
            tube = 0.25 + 0.42 * np.sqrt(1 - (Y / 33) ** 2)
            on = np.clip((front + bulge - along) * 256, 0, 1) * np.clip((along - tail - bulge) * 256, 0, 1)
            lip = np.exp(-((along - front - bulge) / 0.035) ** 2) * (age < 0.3)
            shade = np.maximum(tube * (0.35 + 0.8 * stripe), np.maximum(lip, np.clip(2.5 - np.abs(Y - 17), 0, 1) * 0.95 * stripe))
            paint(img, slice(None), shade, np.maximum(on, lip), color, 0.35 if other[1] < age else 1.0)
        img += (np.clip(1.5 - np.abs(np.abs(Y) - 30.5), 0, 1) * 0.16)[..., None] * (0.5 * CYAN + 0.5 * WHITE)
    voice(img, m, at(36), at(39) - 0.03, lambda k: ((-0.8, 0.8, 0)[k % 3], 4.53), 28, PINK)
    return img


def polka(q, m, r):
    """39-42: eight gum balls, eight lamps above them. The kick blows up every other one, the snare the rest."""
    img = S.dark()
    order = []
    for i in range(8):
        n = (i + int(q.bar)) % 2
        age = now(m, ("kick", "snare")[n], at(39))[1]
        size = 17 + 25 * fade(age, 0.22) * (1 + 0.5 * math.sin(min(age, 0.4) * 26) * fade(age, 0.09))
        gone = ease(m.bar, 42.0 + 0.1 * ((i * 5) % 8), 42.2 + 0.1 * ((i * 5) % 8))
        order.append((size * (1 - gone), i, n, age))
    for size, i, n, age in sorted(order):
        ball(img, (i - 3.5) * 64, 0, size, size, (PINK, CYAN)[n], 0.4 + 0.6 * fade(age, 0.3), 0.3 * math.sin(0.4 * m.beat + i))
    voice(img, m, at(40), at(43) - 0.05, lambda k: ((-0.8, 0.8)[k % 2], 0), 28, YELLOW)
    return img


# ── the glass ─────────────────────────────────────────────────────────────────────────────
def _leaning(m, much, level=-4.0):
    lean = math.cos(math.pi * m.beat)
    lean = math.copysign(abs(lean) ** 0.6, lean)
    return level + much * lean * x1 / 256 + 2.4 * np.sin(x1 / 31 + 4 * m.beat) + 1.5 * np.sin(x1 / 13 - 6 * m.beat)


def ice(q, m, r):
    """43-46: cold soda in the glass, seen through its side. It leans with the beat; the words are pink and come up from below."""
    img = S.dark()
    s = _leaning(m, 17, -6 - 40 * (1 - ease(q.beat, -0.3, 0.8)))
    liquid(img, s, CYAN, m, 0.2, 0.9)
    rising(img, m.pos, CYAN, 7, 34, 7, 0.55, 2, top=lambda x: np.interp(x, x1, s))
    voice(img, m, at(43), at(47) - 0.03, r=27, skin=PINK, core=PINK)
    return img


def ice_shaken(q, m, r):
    """47-49: it leans until it spills; every tick of the drums throws a drop."""
    img = S.dark()
    s = _leaning(m, 30, -4)
    liquid(img, s, CYAN, m, 0.24, 1.0)
    for k, age in around(m, "clap", 0, 0.5, at(47)):
        side = 1 if k % 4 < 2 else -1
        x = side * (60 + 150 * dice(k)) + side * 190 * age
        y = np.interp(x - side * 190 * age, x1, s) + 170 * age - 420 * age * age
        n = 7 + 6 * dice(k, 1)
        ball(img, x, y, n, n * (1 + 0.25 * math.cos(18 * age)), CYAN, 1.0)
    voice(img, m, at(47), at(50) - 0.03, r=26, skin=PINK, core=PINK)
    return img


def six_words(q, m, r):
    """50: the six bubbles come down the room towards us, and when they are here it is silent, and the gum is blown up, further than
    ever before."""
    img = S.dark()
    u = (q.beat - 2.3) / 1.45
    if u < 0 or P.DROP_2B - m.pos < 0.1:
        return img
    u = min(1.0, u)
    giant(img, MOUTH + 4 * u * math.sin(m.pos * 66), min(0, -38 + 420 * u ** 1.9), 5 + 470 * u ** 1.9, PINK, 1.5 + 1.8 * u, 0.95 * ease(u, 0.35, 0.9))
    return img


def one_pop(q, m, r):
    """51 and 59: the hit. The skin tears, both halves fly off to the sides, and the strings hang there as long as the note is held,
    each bass note plucks them. Then the band is choked: black."""
    start = m.pos - q.beat * m.tune.beat_s
    age, again = m.pos - start, m.bar > 55
    img = S.dark()
    choke = 2.0 if again else 2.5
    if age < choke:
        glow = 0.1 + 0.22 * age / choke
        img += candy(np.exp(-(X / 150) ** 2 - (Y / 26) ** 2) * glow * (age > 0.1), PINK)
        snap_back(img, -150 if again else MOUTH, age, PINK, 3.3 + age, 0.95, 5 if again else 2, 2.0)
    flash(img, age)
    snare = now(m, "snare", start + 1)[1]
    img += (np.exp((np.abs(X) - 256) / (40 + 300 * min(snare, 0.3))) * fade(snare, 0.1))[..., None] * CYAN
    voice(img, m, start + 0.2, start + 2 * BAR - 0.05, lambda k: ((-0.7, 0.7)[k % 2], 4.53), 34)
    return img


def bullseye(q, m, r):
    """53-58: from above: the kick drops a stone into pink, the snare one into cyan. Where the rings meet they cut each other."""
    rings = []
    for what, spots in (("kick", (0.7, -0.9, 0.0)), ("snare", (-0.4, 0.6))):
        best = np.zeros((H, W), np.float32)
        for k, age in around(m, what, 0, 1.0, at(53), at(59)):
            x = spots[k % len(spots)] * PX
            d = np.sqrt((X - x) ** 2 + (1.5 * Y) ** 2)
            reach = 26 + 560 * (1 - math.exp(-age / 0.5))
            edge = np.clip((reach - d) / 3, 0, 1)
            ring = S.stripes((d - reach) / 52, 0.45, 2.0) * edge * np.exp((d - reach) / 260)
            head = np.clip(1 - np.abs(reach - d - 5) / 5, 0, 1)
            shade = ring * (0.5 + 0.3 * fade(age, 0.15)) + 0.6 * head + 0.9 * np.exp(-(d / 30) ** 2) * fade(age, 0.09)
            best = np.maximum(best, shade * (fade(age, 0.6) * (P.warm(m, at(53)) if what == "kick" else 1.0)))
        rings.append(best)
    img = np.where((rings[0] > rings[1])[..., None], candy(rings[0], PINK), candy(rings[1], CYAN))
    voice(img, m, at(53), at(59) - 0.05, r=22, skin=PINK, core=PINK)
    return img


def juggler(q, m, r):
    """61-66: the three balls overhead, from the side."""
    img = S.dark()
    balls = []
    for b, color in enumerate((PINK, CYAN, YELLOW)):
        home = lambda i, b=b: ((-0.95, 0.0, 0.95)[(b + i) % 3], (3.2, 4.8, 6.4)[(b * 2 + i) % 3])  # noqa: E731
        if m.pos > at(61) + 0.2 or b == 0:
            balls.append((P.hop(m, "hits", home, at(61), 1.5, 3, b), color, 1.0 if m.bar < 66.6 else max(0.0, 1 - (m.bar - 66.6) * (4 - b))))
    juggle(img, balls, size=38, lift=88)
    return img


# ── flat ──────────────────────────────────────────────────────────────────────────────────
def flat(q, m, r):
    """67-74: no bubbles left. A flat line of violet, that shivers when somebody sings. The last bubble comes over from the back
    of the room; in 73 it is here, comes down out of the ceiling and settles on the line. It doesn't pop."""
    img = S.dark()
    sung = now(m, "vocal", at(67))[1]
    drop = now(m, "wub", at(67) - 0.1)
    line = -22 + 5 * fade(sung, 0.35) * np.sin(x1 / 15 - 16 * sung) * np.exp(-(x1 / 150) ** 2)
    line = line + 6 * fade(drop[1], 0.3) * np.exp(-((np.abs(x1 - (dice(drop[0]) - 0.5) * 400) - 150 * min(drop[1], 9)) / 14) ** 2)
    d = np.abs(Y - line)
    img += candy(np.clip(2.2 - d, 0, 1) * 0.6 + 0.16 * np.clip(line - Y, 0, 1) * np.exp((Y - line).clip(None, 0) / 9), GRAPE) * np.float32(0.55 + 0.45 * ease(q.bar, 0, 1))
    _lonely(img, q.beat, ease(q.bar, 5.3, 7.9), fade(sung, 0.5))
    return img


def _lonely(img, beat, down, sung=0.0, floor=-22.0):
    r = 25 * (1 + 0.03 * math.sin(beat * math.tau / 8))
    x = 100 * math.sin(beat * math.tau / 22)
    ball(img, x, 32 + 1.6 * r + (floor + 0.86 * r - 32 - 1.6 * r) * down, r, r, PINK, 0.4 + 0.5 * sung, 0.4 * math.sin(beat / 5), 0.5)


def refill(q, m, r):
    """75-82: 32 claps, 64 rows: every clap fills two of them. The bubble floats on top, up to the ceiling."""
    img = S.dark()
    b, since = math.floor(q.beat), q.beat % 1
    level = -32 + 2 * (b + min(1.0, since / 0.3))
    warm = ease(q.bar, 2.5, 6.5)
    k, age, _ = now(m, "clap", at(75) - 0.05)
    s = level + 3 * fade(age, 0.2) * np.sin(x1 / 19 + 1.7 * k) + 1.2 * np.sin(x1 / 40 + 2 * m.beat)
    old = -22 * (1 - ease(q.beat, 0, 4)) - 34 * ease(q.beat, 0, 4)
    _lonely(img, q.beat + 32, 1.0, 0.2, max(level, old))
    liquid(img, s, GRAPE * (1 - warm) + PINK * warm, m, 0.14 + 0.1 * q.u, 0.55 + 0.4 * fade(age, 0.12), 0.8)
    rising(img, m.pos, GRAPE * (1 - warm) + PINK * warm, int(3 + 7 * q.u), 40, 6, 0.6, 4, top=lambda x: level)
    return img


def full_bottle(q, m, r):
    """83-90: full, and it is shaken. The bubbles have no room any more, they press each other flat, smaller and tighter every bar, and
    the whole of it is thrown about on every beat. 89 boils. In 90 it sinks."""
    img = S.dark()
    hard = 0.6 + 0.4 * q.u
    lean = math.cos(math.pi * m.beat)
    lean = math.copysign(abs(lean) ** 0.6, lean)
    size = 56 - 27 * q.u
    kick = fade(m.beat % 1, 0.2)
    turn = math.pi / 2 * m.beat
    way = min(2, int(q.bar / 2)) if m.bar < 89 else 0                         # as overhead: to and fro, left and right, round and round
    dx, dy = ((0, 15 * lean), (34 * lean, 0), (30 * math.cos(turn), 12 * math.sin(turn)))[way]
    foam, who, wall = packed(m.beat * 0.8, size * (1 + 0.07 * kick), dx * hard, dy * hard, 1, 9 + 9 * q.u)
    if 89 <= m.bar < 90:
        foam = np.maximum(foam, (who < 0.25 + 0.3 * (q.bar - 6)) * blink(m) * np.clip(wall / 2.5, 0, 1))
    drop = 1 - 0.8 * ease(m.bar, 90, 90.9)
    deep = np.clip(0.5 + 0.5 * hard * (lean * Y / 24, lean * X / 230, math.cos(turn) * X / 230 + math.sin(turn) * Y / 40)[way], 0, 1)
    foam = _twice(foam) * (0.8 + 0.2 * q.u + 0.2 * kick) * drop
    warm = S.ease(deep, 0.2, 0.42)
    img += candy(foam * (0.35 + 0.65 * deep) * warm, PINK) + candy(foam * 0.7 * (1 - warm), CYAN)
    voice(img, m, at(85), at(91) - 0.02, r=30, skin=YELLOW, light=1.6)
    return img


def lid(q, m, r):
    """91-92: a lid falls from above and one comes from below; a crack of violet is left, it closes. Dark. Then somebody
    blows again, once on each of the four words..."""
    img = S.dark()
    gap = 30 * math.exp(-q.beat / 0.35) + 2.2 * (1 - ease(q.beat, 2.2, 4))
    if q.beat < 4 and gap > 0.4:
        glow = 0.5 + 0.5 * fade(q.beat * 2 % 1, 0.35)
        shade = np.clip(gap - np.abs(Y) + 0.5, 0, 1) * np.exp(-(X / (240 - 40 * q.beat)) ** 2) * (0.25 + 0.3 * glow)
        img += candy(shade, 0.7 * GRAPE + 0.5 * PINK)
    t = P._notes("vocal")
    words = t[np.searchsorted(t, at(92)):][:4]
    if m.pos > words[0] - 0.02 and P.REPRISE - m.pos > 0.07:                  # a puff on each of the four
        n = _puffs(m.pos, words, (16, 31, 58, 120))
        giant(img, MOUTH + 2 * math.sin(m.pos * 60) * (n > 80), min(0, -36 + n), n, PINK, 0.8 * (m.pos - words[0]), 0.2 * (n > 80))
    return img


def _puffs(pos, times, sizes):
    """Blown up in puffs, one at each time; after each it gives in a little."""
    size = 0.0
    for t, big in zip(times, sizes):
        a = pos - t + 0.02
        if a >= 0:
            size += (big - size) * (1 - math.exp(-a / 0.045)) * (1 + 0.25 * fade(a, 0.05))
    return size


def false_joy(q, m, r):
    """93-95: it bursts... and it isn't the drop. A shiver of one bubble; two balls an eighth; then they jump faster than one can look."""
    img = S.dark()
    age, bar = m.pos - P.REPRISE, int(q.bar)
    if bar == 0:
        size = 300 - 26 * q.beat + 9 * fade(q.beat * 2 % 1, 0.3)
        giant(img, MOUTH, 0, size, PINK, 2 + q.beat * 0.3, 0.85, ease(age, 0.12, 0.5) * 0.7)
        snap_back(img, MOUTH, age, PINK, 1, 0.3, 7, 0.45)
        flash(img, age)
    if bar == 1:
        for k in (int(q.beat * 2) - 1, int(q.beat * 2)):
            a = (q.beat * 2 - k) * m.tune.beat_s / 2
            for side in (-1, 1):
                n = 46 * (1 - math.exp(-a / 0.03)) * (1 - 0.5 * ease(a, 0.15, 0.42))
                ball(img, side * (70 + 150 * dice(k)), 0, n, n, PINK if (k + (side > 0)) % 2 else CYAN, 0.1 + 0.9 * fade(a, 0.16), 0.3 * side)
    if bar == 2:
        for k, a in around(m, "kick", 0, 0.32, at(95) - 0.03):
            n = 32 + 100 * (q.bar - 2) ** 2
            ball(img, (dice(k) - 0.5) * 420, 0, n * (1 + a), n * (1 + a), P.CANDY[k % 3], min(1, 1.3 * fade(a, 0.16)), 0.0)
    return img


# ── POP ───────────────────────────────────────────────────────────────────────────────────
def puffed(text, height, width, much, slide=0.0, thin=0.0, x=0.0, y=0.0, each=None):
    """Letters blown up like balloons: (shade, cover)."""
    d = S.letters(text, height, x, y, width=width, weight=1.0, each=each) - much
    fat = max(4.0, height * 0.17 + much)
    t = np.clip(-d / fat, 0, 1)
    h = S.blur(np.sqrt(1 - (1 - t) ** 2), 2) * fat
    gy, gx = np.gradient(h)
    n = 1 / np.sqrt(1 + gx * gx + gy * gy)
    nx, ny = -gx * n, gy * n
    shade = 0.32 + 0.4 * np.clip(0.75 * n + 0.6 * ny - 0.3 * nx, 0, 1) + 0.35 * thin * t * t
    spot = np.clip((ny - 0.52 - 0.25 * nx) * 7, 0, 1) * np.clip((0.93 - ny) * 8, 0, 1) * np.clip(1.5 - np.abs((X - slide) / 300), 0, 1)
    shade = np.maximum(shade + 0.25 * np.clip(-ny - 0.5, 0, 1), spot)
    return shade, np.clip(0.5 - d, 0, 1)


def _pop_size(m):
    """How big POP is: a puff on each of the five words, and between them it gives a little."""
    t = P._notes("vocal")
    return _puffs(m.pos, t[np.searchsorted(t, at(96)):][:5], (0.2, 0.38, 0.58, 0.8, 1.12))


def held_breath(q, m, r):
    """96: silence, and one word. Five times somebody blows, on the five words of the song: POP gets bigger, too big, thin... nothing."""
    img = S.dark()
    s = _pop_size(m)
    if s > 0.02 and DROP_3 - m.pos > 0.08:
        shade, cover = puffed("POP", 62 * s, 440 * s ** 0.85, 5 * s * s, 60 * math.sin(3 * m.pos), max(0, s - 0.7))
        shake_ = 2.0 * max(0, s - 0.75) * math.sin(m.pos * 75)
        if shake_:
            shade, cover = np.roll(shade, int(round(shake_)), 1), np.roll(cover, int(round(shake_)), 1)
        paint(img, slice(None), shade, cover, PINK, 0.75 + 0.25 * min(1, s))
    return img


@lru_cache(maxsize=1)
def _last_pop_word():
    return puffed("POP", 62 * 1.12, 440 * 1.12 ** 0.85, 6.3, 0, 0.4)


def bottle_bursts(q, m, r):
    """97-98: the drop tears it: every letter from its middle, white, then rags, then strings. Behind it the bottle empties itself, and
    out of the foam comes paper."""
    age = m.pos - DROP_3
    front, back, hit, n = P.flavour(m)
    boil = q.beat < 4
    on = blink(m) if boil else 0.0
    img = S.dark() if age < 0.1 else candy(rush(m, age if boil else hit, 0.3 * on) * ease(age, 0.1, 0.3) * (0.7 + 0.3 * on if boil else 0.3 + 0.75 * fade(hit, 0.3)), front)
    if age < 0.34:                                                          # the letters
        word, cover = _last_pop_word()
        z = 1 + 2.2 * age
        away = 330 * (1 - math.exp(-age / 0.13))
        w2, c2 = S.zoom(word, z, 0, 0, 1 + 5 * age), S.zoom(cover, z, 0, 0, 1 + 5 * age)
        for cx in (-168, 0, 168):
            hole = np.sqrt((X - cx * z) ** 2 + (1.2 * Y) ** 2) - away * 0.36 * (1 + 0.25 * np.sin(5 * np.arctan2(YY, XX - cx * z) + cx))
            c2 = c2 * np.clip(hole / 2, 0, 1)
        paint(img, slice(None), w2 + 0.4 * fade(age, 0.06), c2, PINK)
        flash(img, age)
    if 0.1 < age < 1.3:
        strings = np.zeros((H, W), np.float32)
        for k, (sx, lean, brk) in enumerate(STRINGS):
            strand(strings, sx, 1.3 * lean, 1.5 + 7 * math.exp(-age / 0.2), 12, age - 0.12 - 0.45 * brk, 6 * math.sin(28 * age + k) * fade(age, 0.3))
        paint(img, slice(None), strings, np.clip(strings * 6, 0, 1), PINK)
    if age > 0.25:
        shot(img, [(age - 0.22 - 0.07 * j, MOUTH, -34, 0, j) for j in range(5)], FIVE, 7, 13, 3000)
    if q.beat > 4:
        falling(img, m.pos, 9, FIVE, 80, 13, 2, since=age - 1.6)
    return img


def shot(img, throws, colors, pieces=9, size=12.0, wide=900):
    """Confetti on its way up, out of the picture, to the ceiling. throws: [(age, x, y, how far to the side, seed)]"""
    for age, x, y, side, seed in throws:
        if not 0 <= age < 0.7:
            continue
        for i in range(pieces):
            g = seed * 11 + i
            go = (1 - math.exp(-age / 0.3)) * 0.3
            vx, vy = side + (dice(g) - 0.5) * wide, 160 + 460 * dice(g, 1)
            s = size * (0.7 + 0.7 * dice(g, 2))
            sheet(img, x + vx * go, y + vy * go, s * 1.25, s * 0.8, 6 * dice(g, 3) + 5 * age, 14 * age + g, colors[g % len(colors)])


# ── drop 3 ────────────────────────────────────────────────────────────────────────────────
def cannonade(q, m, r):
    """99-102: the cannons stand left and right below the screen: up it goes, and what was shot before comes down again, out of the
    ceiling through the picture. Between it the big ball in the colour of the hit."""
    front, back, hit, n = P.flavour(m)
    img = S.dark()
    glow = 0.35 + 0.65 * fade(hit, 0.2)                                         # the room's colour stands in from below
    img += candy(S.full(np.exp(-(Y + 32) / (9 + 26 * glow)) * (0.25 + 0.55 * glow)), front)
    here = lambda k: ((-0.4, 3.4), (0.4, 6.2), (0.5, 4.2), (-0.5, 3.0), (0.4, 6.6))[k % 5]  # noqa: E731
    falling(img, m.pos, 9, FIVE, 62, 11, 1, 0.9)
    juggle(img, [(P.hop(m, "hits", here, at(99), 0.85), front, 1.0)], size=46, lift=84)
    falling(img, m.pos, 7, FIVE, 105, 16, 2)
    shot(img, [(a, 250 * (1 if k % 2 else -1), -30, -500 * (1 if k % 2 else -1), k) for k, a in around(m, "kick", 0, 0.7, at(99))], FIVE, 8)
    return img


def breather(q, m, r):
    """103-104: one more pop; then it is dark, big slow paper comes down, and three words."""
    img = S.dark()
    front, _, hit, n = P.flavour(m)
    if m.bar < 104.4:
        pop(img, (-60, 90, -150, 40, 0)[n % 5], 0, 50, hit, front, front, n)
    dim = 1 - 0.5 * ease(m.bar, 103.8, 104.4)
    falling(img, m.pos, 8, FIVE, 44, 17, 3, dim)
    voice(img, m, at(104) - 0.03, at(105) - 0.05, lambda k: ((-0.8, 0.8, 0)[k % 3], 4.53), 40)
    return img


def candy_shop(q, m, r):
    """105-108: the picture to take home: gum balls in five colours, shoulder to shoulder, one place on with every note of the synth."""
    img = S.dark()
    n, lead, _ = now(m, "lead", at(105) - 0.05)
    hit = P.flavour(m)[2]
    step = 1 - math.exp(-lead / 0.045)
    swell = 1 + 0.16 * fade(hit, 0.12)
    for i in range(-1, 11):
        x = (i - 4.5 - 1 + step) * 60
        jump = 9 * math.sin(math.pi * min(1, lead / 0.16)) * ((i + n) % 2 == 0)
        rx = 28.5 * swell
        ball(img, x, jump - 2, rx, 28.5 * swell, FIVE[(i - n) % 5], 0.6 + 0.4 * fade(hit, 0.25), 0.35 * math.sin(0.5 * m.beat + i))
    return img


def mirror(img, ceiling, x, y, r, t):
    """A bubble like a mirror: the ceiling of this room, as it is right now, eight strips from the booth to the back, bent round it."""
    nx, ny = (X - x) / r, (Y - y) / r
    rr = nx * nx + ny * ny
    nz = np.sqrt(np.maximum(0, 1 - rr))
    up = (Y + 32) / 64 + 0.5 * nx * nx - 0.06                                  # 0 the back wall, small and far .. 1 the strip right overhead
    row = 7.9 - 12.0 * (1 - np.exp(-1.2 * up.clip(0, None)))
    i = np.floor(row).astype(np.int32)
    f = row - i
    led = np.clip((0.5 - 0.5 * np.clip(nx * (1.25 - 0.25 * nz), -1, 1)) * (P.LEDS - 1), 0, P.LEDS - 1).astype(np.int32)
    strip = np.clip((0.37 - np.abs(f - 0.5)) * 8, 0, 1) * ((i >= 0) & (i < 8))
    look = ceiling.reshape(-1, 3).take(np.clip(i, 0, 7) * P.LEDS + np.broadcast_to(led, (H, W)), 0)
    a = np.clip((1 - np.sqrt(rr)) * r + 0.5, 0, 1)
    lean = 2 * nz * nx - 0.62 * math.sin(0.9 * t) + 0.25 - 0.1 * (Y / 32) ** 2
    pane = np.clip((0.1 - np.abs(lean)) * 16, 0, 1) * np.clip((26 - np.abs(Y - 1)) / 2.5, 0, 1)
    img *= 1 - a[..., None]
    img += look * (strip * a * (0.6 + 0.4 * nz))[..., None]
    img += candy(a * (0.1 + 0.6 * np.minimum((1 - nz) ** 1.5, 0.8)) + 0.3 * a * pane, PINK)


def everything(q, m, r):
    """109-112.5: one last bubble, as wide as the screen, and it is a mirror: in it is this room, now, with everything that flies
    and flashes overhead. It swells with every hit, until somebody switches it off."""
    if "ceiling" in r.want:
        above = r.ceiling
    else:
        room = Room(("ceiling",))
        P.everything(q, m, room)
        above = np.clip(room.ceiling, 0, 1)
    img = S.dark()
    front, _, hit, n = P.flavour(m)
    mirror(img, above.astype(np.float32), 0, 0, 200 + 80 * q.u + 26 * fade(hit, 0.12), m.pos)
    falling(img, m.pos, 6, FIVE, 105, 15, 2)
    return img


# ── OFF ───────────────────────────────────────────────────────────────────────────────────
@lru_cache(maxsize=1)
def _off():
    """OFF as paper, and torn: the picture, and its pieces [(rows, columns, cover, middle x, y)]."""
    d = S.letters("OFF", 62, 0, 0, width=486, weight=1.0)
    cover = np.clip(0.5 - d, 0, 1)
    who, crack, mid = S.shards(64, 11, 1.4)
    out = []
    for k in range(len(mid)):
        c = cover * (who == k)
        if c.sum() < 60:
            continue
        ys, xs = np.nonzero(c > 0.02)
        win = slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1)
        out.append((c[win].astype(np.float32), float(x1[xs].mean()), float(y1[ys].mean())))
    return cover, out


def off(img, age, m, color=WHITE, light=1.0):
    """age < 0: the word. After that its pieces fly, turn over and flutter down."""
    cover, pieces = _off()
    if age < 0:
        img += cover[..., None] * (color * light)
        return
    for k, (c, x, y) in enumerate(pieces):
        color = _paper_color(m, dice(k, 5))
        go = 1 - math.exp(-age / 0.2)
        px = x + (x * 0.35 + 90 * (dice(k) - 0.5)) * go + 10 * math.sin(3 * age + k)
        py = y + (55 * (dice(k, 1) - 0.25)) * go - (26 + 34 * dice(k, 2)) * max(0, age - 0.15)
        tip = age * (5 + 6 * dice(k, 3)) * (1 if k % 2 else -1)
        s = math.cos(tip)
        h, w = c.shape
        h2 = max(2, int(round(h * abs(s))))
        part = c[np.minimum(h - 1, ((np.arange(h2) + 0.5) / h2 * h).astype(int))]
        i, j = int(round(H / 2 - py - h2 / 2)), int(round(px + W / 2 - w / 2))
        a, b, e, f = max(0, i), min(H, i + h2), max(0, j), min(W, j + w)
        if a >= b or e >= f:
            continue
        part = part[a - i:b - i, e - j:f - j, None]
        tone = color * (0.55 + 0.45 * abs(s)) + WHITE * 0.5 * max(0.0, math.cos(tip - 0.5)) ** 10 if s > 0 else color * 0.35
        img[a:b, e:f] *= 1 - part
        img[a:b, e:f] += part * (tone * light).astype(np.float32)


def last_pop(q, m, r):
    """The band is cut off, and that is what it says. The last hit tears the word; it comes down as confetti, in the colours it has overhead."""
    img = S.dark()
    age = m.pos - LAST_HIT
    if age < 0:
        off(img, -1, m, WHITE)
        return img
    off(img, age, m)
    flash(img, age, 1.0, YELLOW)
    return img


def _paper_color(m, turn):
    """The colour of the last paper, as overhead; each piece changes at its own moment."""
    b = min(3.0, max(0.0, m.pos - LAST_HIT) / m.tune.beat_s / 2)
    return (YELLOW, CYAN, GRAPE, PINK, PINK)[int(b) + (b % 1 > 0.72 + 0.28 * turn)]


def last_gum(q, m, r):
    """114-116: empty. And then somebody blows one more, a small one, all alone, and takes their time. The recording ends: pop."""
    img = S.dark()
    age = m.pos - LAST_HIT
    if age < 4:
        off(img, age, m, light=1 - ease(age, 2.5, 4))
    falling(img, m.pos, 8, (_paper_color(m, 0.5),), 42, 12, 6, 1 - ease(m.bar, 114.6, 115.5), since=age - 1.5)
    end = at(117) - 0.14
    u = (m.pos - at(115.6)) / (end - at(115.6))
    if 0 < u < 1:
        n = 3 + 27 * u ** 0.8 + 0.7 * math.sin(m.pos * 40) * u ** 3
        ball(img, MOUTH, -32 + n * 1.02, n, n, PINK, 0.9, 0.5 - 0.7 * u, 0.55 * u)
    elif u >= 1:
        pop(img, MOUTH, -2, 30, m.pos - end, PINK, YELLOW, 3)
    return img


GLARE = dict(one_pop=0.5, bottle_bursts=0.5, everything=0.2, last_pop=0.3)     # scenes in which the picture needs the room's eyes


def give_way(name, heads):
    """The lamps over the booth hang right above the screen: where they look at the people while it has its best moments, they do it softly."""
    heads.dim[BOOTH] *= np.where(np.abs(heads.az[BOOTH]) < 24, GLARE.get(name, 1.0), 1.0)


def draw(name, q, m, r):
    """The picture for one frame, for the scene of that name in pop_off.py."""
    if name in ("first_bubbles", "flat"):                                     # calm ones: what takes a moment to cut out is done here
        _cork(), _last_pop_word(), _off()
    scene = globals().get(name)
    if scene is not None:
        r.screen = scene(q, m, r)
