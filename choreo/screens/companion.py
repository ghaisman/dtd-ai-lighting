"""What the LED screen shows while a premade show plays that has no pictures for it: the room, looked at through glass.

It invents nothing. Every pixel is an LED of the ceiling or the triangle at this very moment, put where a mirror, a slit or a
kaleidoscope would put it, so colours, rhythm, movement and darkness are always the show's own. Which glass changes with the scene.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from ..room import LEDS, STRIPS, TRI_ON, TRI_SIDE
from ..screen import H, W, X, Y, fill, full

XX, YY = full(X), full(Y)
CEILING = STRIPS * LEDS                 # an LED is a number: the ceiling row by row, then the triangle


def _led(row, u):
    """The LED of a row at u, -1 the crowd's left .. 1 right. Rows begin at the DJ's left, which is the crowd's right."""
    return row * LEDS + np.clip(((1 - u) / 2 * LEDS), 0, LEDS - 1).astype(int)


def _tri(x, y, w, h):
    """The triangle seen from the floor, edge up and tip down: (number of the nearest LED, distance from its line in pixels)."""
    p = np.array([(x + w / 2, y + h / 2), (x - w / 2, y + h / 2), (x, y - h / 2)])       # DJ's left corner, right corner, tip
    best, led = np.full((H, W), 1e9), np.zeros((H, W), int)
    for side in range(3):
        a, b = p[side], p[(side + 1) % 3]
        u = np.clip(((XX - a[0]) * (b - a)[0] + (YY - a[1]) * (b - a)[1]) / ((b - a) ** 2).sum(), 0, 1)
        d = np.hypot(XX - a[0] - u * (b - a)[0], YY - a[1] - u * (b - a)[1])
        mine = np.flatnonzero(TRI_SIDE == side)
        n = CEILING + mine[np.clip(np.searchsorted(TRI_ON[mine], u), 0, len(mine) - 1)]
        led, best = np.where(d < best, n, led), np.minimum(best, d)
    return led, best


def _stack(layers):
    """[(LED, brightness), ...]: the brightest wins."""
    led, much = np.zeros((H, W), int), np.zeros((H, W), np.float32)
    for n, on in layers:
        led, much = np.where(on > much, n, led), np.maximum(much, on).astype(np.float32)
    return led, much


@lru_cache(maxsize=None)
def corridor():
    """The ceiling goes on behind the screen, strip after strip toward the horizon, over a wet floor."""
    out = []
    for r in range(STRIPS):
        far = 0.79 ** r
        wide = 256 * far ** 0.62
        for up, dim in ((1, 1.0), (-1, 0.3)):
            on = fill(np.abs(YY - up * 28.5 * far) - max(0.75, 2.4 * far)) * fill(np.abs(XX) - wide) * dim * (0.35 + 0.65 * far)
            out.append((_led(r, XX / wide), on))
    return _stack(out)


@lru_cache(maxsize=None)
def plan():
    """The ceiling as a drawing: eight lines, the one at the booth on top."""
    r = np.clip(((H / 2 - YY) / 8), 0, 7).astype(int)
    return _led(r, XX / 252), fill(np.abs((H / 2 - YY) % 8 - 4) - 1.6) * fill(np.abs(XX) - 252)


@lru_cache(maxsize=None)
def blades():
    """From the booth to the back becomes from the middle outward: eight blades to each side."""
    a = np.abs(XX) + np.abs(YY) * 0.9
    r = np.clip(a / 34, 0, 7).astype(int)
    u = np.where(r == 0, XX / 60, np.sign(XX) * (0.15 + 0.8 * (0.5 + YY / 64)))
    return _led(r, u), fill(a - 30) * (r == 0) + fill(np.abs(a % 34 - 16) - 12) * (r > 0) * (a < 272)


@lru_cache(maxsize=None)
def sign():
    """The triangle, and the triangle in the triangle. The ceiling runs along its sides."""
    out = []
    for k in range(5):
        s = 0.56 ** k
        n, d = _tri(0, 3 - 8 * (1 - s), 470 * s, 52 * s)
        out.append((n, fill(d - max(0.8, 1.9 * s)) * 0.72 ** k))
    down = (np.abs(XX) * 52 / 235 - 26) - YY                # how far below its lower sides
    for r in range(STRIPS):
        out.append((_led(r, XX / 256), fill(np.abs(down - 9 - 6.2 * r) - 1.3) * 0.6))
    return _stack(out)


@lru_cache(maxsize=None)
def slats():
    """A blind in front of the ceiling: from the booth, on top, to the back."""
    r = (H / 2 - YY) / H * STRIPS
    n = np.floor(XX / 16) * 16 + 8
    return _led(np.clip(r, 0, 7).astype(int), n / 256), fill(np.abs(XX - n) - 4.5) * fill(np.abs(YY) - 31)


@lru_cache(maxsize=None)
def iris():
    """The strips bent into rings, the booth inside."""
    wide = 5.0
    r = np.hypot(XX / wide, YY)
    k = np.clip((r - 5) / 5.6, 0, 7).astype(int)
    turn = XX / wide / np.maximum(r, 1)                     # left stays left, over the top and under the bottom
    edge = np.abs((r - 5) % 5.6 - 2.8) * np.hypot(XX / wide, YY) / np.maximum(1, np.hypot(XX / wide ** 2, YY))
    return _led(k, turn), fill(edge - 1.3 * np.hypot(XX / wide, YY) / np.maximum(1, np.hypot(XX / wide ** 2, YY))) * (r > 5) * (r < 5 + 5.6 * 8)


GLASS = (plan, blades, sign, corridor, slats, iris)
MOST = 0.3                              # of its light: this screen hangs in front of everybody and must not outshine the room


def companion(ceiling, triangle, k: int = 0):
    """ceiling (8, 200, 3), triangle (1014, 3), k: which glass."""
    if ceiling is None or triangle is None:
        return np.zeros((H, W, 3), np.float32)
    led, much = GLASS[k % len(GLASS)]()
    light = np.concatenate([ceiling.reshape(-1, 3), triangle])
    x = light.take(led, 0) * much[..., None]
    y = float(np.maximum(np.maximum(x[..., 0], x[..., 1]), x[..., 2]).mean())
    return x * np.float32(1 / np.hypot(1, y / MOST))
