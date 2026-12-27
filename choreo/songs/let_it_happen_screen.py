"""What the LED screen shows while "Let It Happen" plays: the pane of glass itself, from this side, and what is behind it.

    the cloth     cloth(): long folded sheets with a lamp from the upper left; its colour is that of a thin film and slides with the slope. The kick pulls it on
    the glass     ribbed(): every rib is a lens that shows its own small piece of the cloth, the wrong way round; at each clap the seams between the ribs light up
    clear glass   pane(): a thick slab that shifts, shrinks and splits what is behind it. The voice carries it
    fine lines    two combs or two sets of rings; what one sees is where they agree (moire), and that is large and slow
    contact       touched(): where something leans on two panes, rings of colour jump out (Newton's rings)
    the world     sheets(): one hem before the other, each throws its shadow on the next. Only when the strings play
    the flow      rush(): folds that are born in the middle and grow past everybody. Only after 5:06

There are no words here. Same clock, tables and colours as let_it_happen.py. Colours are mixed last: everything before is (phase, light, shine), three
plain fields, and glass is nothing but looking them up in another column: that is why it costs so little.
"""
from __future__ import annotations

from functools import lru_cache
from math import exp, pi, sin

import numpy as np

from .. import screen as S
from . import let_it_happen as R
from .let_it_happen import CLAP, CREAM, KICK, T, bass, bent, family, hit, look, ramp, since, stream, sung, wander, warm

X, Y, W, H = S.X, S.Y, S.W, S.H
XH, YH = X[:, ::2], Y[::2]                               # half as many both ways, for what is soft anyway
TAU = 2 * pi
LAMP = (-.45, .75)                                       # where the light comes from, across and up


# ── cloth ─────────────────────────────────────────────────────────────────────────────────
def _double(a, axis):
    """Twice as many pixels along an axis, the new ones between the old ones."""
    a = np.moveaxis(a, axis, 0)
    out = np.empty((2 * len(a),) + a.shape[1:], np.float32)
    out[::2] = a
    out[1:-1:2] = (a[:-1] + a[1:]) * .5
    out[-1] = a[-1] * 1.5 - a[-2] * .5
    return np.moveaxis(out, 0, axis)


def up(a):
    return _double(_double(a, 0), 1)


def fold(p, a=0.0, fine=.20):
    """A fold: steep on one side, and finer ones lie in it."""
    q = TAU * p
    return np.sin(q + 1.1 * np.sin(q + 1.2)) * .5 + (fine * np.sin(2.3 * q + 1.9 * a + 1) if fine else 0)


def lit(p, h, steep=9.0, film=.55, lamp=LAMP, dark=1.5):
    """A surface of height h (half as many pixels) with the phase p of its film: (phase, light, shine), full size."""
    h, p = up(h), up(p)
    gx, gy = np.empty_like(h), np.empty_like(h)
    gx[:, 1:-1] = (h[:, 2:] - h[:, :-2]) * (.5 * steep)
    gx[:, 0], gx[:, -1] = gx[:, 1], gx[:, -2]
    gy[1:-1] = (h[:-2] - h[2:]) * (.5 * steep)
    gy[0], gy[-1] = gy[1], gy[-2]
    n = 1 / np.sqrt(1 + gx * gx + gy * gy)
    to = -(gx * lamp[0] + gy * lamp[1]) * n
    s = np.clip(to * .8 + n * .45, 0, 1)
    s *= s
    s *= s
    s *= s
    return p * film + .30 * h + .35 * (1 - n), np.clip(.55 * n + to * .6 + .23, 0, 1.25) ** dark, s * s * .5


def cloth(m, run, long=170.0, high=46.0, lean=.5, folds=1.1, bend=1.0, seed=0, zoom=1.0, x=0.0, slow=1.0, **how):
    """Long folded sheets. long, high: how large the soft hills are that bend it; lean: how steep the folds run; run: how far it has moved."""
    t = m.pos * slow
    px, py = (XH - x) / (long * zoom), YH / (high * zoom)
    a = S.noise(px * .9 + .05 * t, py * .55, .10 * t, seed) - .5
    b = S.noise(px * .7 - .04 * t + 9, py * .8 + 3, .13 * t + 5, seed + 1) - .5
    f = folds * (py + lean * px) + 2.2 * bend * a - run
    g = f + bend * b
    return lit(f, fold(g, f), **how)


def rush(m, run, seed=5, stretch=2.4, folds=1.0, bend=1.0, x0=0.0, y0=0.0, inward=False, steep=9.0, film=.24, dark=1.5):
    """The flow, seen from where it comes from: every fold is born in one place (x0, y0) and grows out past everybody, for ever."""
    x, y = XH - x0, (YH - y0) * stretch
    r2 = x * x + y * y + 260
    z = np.log2(r2) * .5 - 5.0
    r = np.sqrt(r2)
    cx, cy = x / r, y / r
    go = run * (-1 if inward else 1)
    t = m.pos
    calm = bend * np.clip(r2 / 9000, .10, 1) ** .5           # round where it is born the folds are still smooth
    a = (bent(cx * 1.25 + 7 + .55 * (z - go), cy * 1.25 + 7 - .2 * z, .12 * t, seed) - .5) * calm
    b = (bent(cx * 1.9 + 3 - .4 * z, cy * 1.9 + 9 + .6 * (z - go), .12 * t + 3, seed + 1) - .5) * calm
    f = folds * (z - go) + 2.1 * a + .5 * b
    out = lit(f, fold(f, 2 * b, .16), steep, film, dark=dark)
    if abs(x0) < 256 and abs(y0) < 40:
        out[1][:] *= .25 + .75 * np.clip(((X - x0) ** 2 + (Y - y0) ** 2 * 6) / 3600, 0, 1)         # it comes out of the dark
    return out


def paint(pic, f, lut, light=1.0, shine=1.0):
    """Adds (phase, light, shine) to the picture. light: a number or a mask."""
    p, a, s = f
    c = look(p, lut)
    c *= (a * light)[..., None]
    pic += c
    if shine:
        pic += (s * (light * shine))[..., None] * CREAM


# ── glass ─────────────────────────────────────────────────────────────────────────────────
class Ribs:
    """Ribbed glass, seen from the front. w: how wide a rib is; lens: how much of the world each rib shows, the wrong way round; bow: 0..1, bent away from the middle."""

    def __init__(self, w=16.0, lens=1.7, x0=0.0, bow=0.0):
        x = X[0]
        if bow:
            x = x * (1 - bow * (1 - (x / 256) ** 2))
        u = (x - x0) / w
        k = np.floor(u)
        self.f = f = u - k - .5
        self.k = k
        self.at = np.clip(np.round((k + .5) * w + x0 - f * w * lens * (1 + 1.2 * f * f) + W / 2 - .5), 0, W - 1).astype(np.int32)
        self.through = np.sqrt(np.clip(1 - 3.75 * f * f, 0, 1))[None]            # thick at the seams, nothing gets through there
        self.gleam = np.exp(-((f + .27) / .045) ** 2)[None]                      # the lamp on each rib
        self.seam = np.clip((np.abs(f) - .5) * w * (1 - .6 * bow) + 1.9, 0, 1)[None]

    def __call__(self, f, gleam=.30):
        p, a, s = f
        a = a[:, self.at] * self.through
        return p[:, self.at], a * (1 + 3.2 * gleam * self.gleam), s[:, self.at] * self.through + self.gleam * a * (.22 * gleam)


def seams(pic, m, g, light=.8, rest=0.0, tau=.12):
    """The clap: the seams of the glass."""
    k = hit(CLAP, m, tau) * light + rest
    if k > .015:
        pic += (g.seam * (.55 + .45 * np.abs(Y) / 32))[..., None] * warm(k)


def pane(pic, f, lut, x, wide, light=1.0, lean=.22, shrink=.45, split=.05, rim=.6, shade=1.0):
    """A thick piece of clear glass: behind it the cloth is smaller and shifted, its bevels show yet another place of it, at its edges the colours come apart, the edge to the lamp shines, and it throws a shadow."""
    half = wide / 2
    lo, hi = max(0, int(x + W / 2 - half - abs(lean) * 32 - 20)), min(W, int(x + W / 2 + half + abs(lean) * 32 + 21))
    if hi - lo < 2 or light < .01:
        return
    e = X[:, lo:hi] - x - lean * Y
    k = np.abs(e) * (1 / half)
    d = np.abs(e) - half
    inside = np.clip(.5 - d, 0, 1)
    side = np.sign(e)
    bevel = k > 1 - 9 / half                                 # the bevel looks far to the side
    i = np.clip(X[:, lo:hi] - e * shrink * (1 + .5 * k * k) - side * bevel * 34 + W / 2, 0, W - 1).astype(np.int32) + (np.arange(H) * W)[:, None]
    p, a, s = f
    q = (p.take(i) * 1024 + 4096).astype(np.int32)
    o = (split * 1024 * np.clip(k, 0, 1) ** 3).astype(np.int32)
    bright = a.take(i) * np.where(bevel, 1.25, 1.12 - .30 * k ** 4) * inside * light
    dark = 1 - shade * .8 * np.exp(-np.maximum(d, 0) / 6) * (1 - inside) - inside
    lamp = -side * (1 if lean >= 0 else .8) * .5 + .5        # the lamp is on the left: that edge is bright, the other only just
    edge = np.clip(1.3 - np.abs(d + .7), 0, 1) * (.22 + .78 * lamp) * (.45 + .55 * np.abs(np.sin(Y / 21 + .02 * x))) * rim * light + s.take(i) * inside * light
    part = pic[:, lo:hi]
    for c, shift in enumerate((o, 0, -o)):                   # red one way, blue the other
        part[..., c] *= dark
        part[..., c] += lut[:, c].take((q + shift) & 1023) * bright + edge * CREAM[c]


# ── lines ─────────────────────────────────────────────────────────────────────────────────
def comb(u, duty=.5):
    """Clean lines wherever u, any field, goes through a whole number; even grey where they'd be finer than the pixels."""
    gx = np.abs(np.diff(u, axis=1, append=u[:, -1:])) if u.shape[1] > 1 else 0
    gy = np.abs(np.diff(u, axis=0, append=u[-1:])) if u.shape[0] > 1 else 0
    per = np.maximum(gx, gy) + 1e-4
    f = np.abs(u - np.round(u))
    k = np.clip(per * 2.2 - .8, 0, 1)
    return np.clip((duty / 2 - f) / per + .5, 0, 1) * (1 - k) + duty * k


def agree(pic, a, b, lut, tone=0.0, much=.33, light=1.0, rest=.22):
    """Two sets of lines before one light. Where they agree it comes through, and the colour is that of the difference."""
    d = b - a
    k = .5 + .5 * np.cos(TAU * d)
    c = look(d * much + tone, lut)
    c *= (comb(a) * comb(b) * 1.9 * (rest + (1 - rest) * k) * light)[..., None]
    pic += c


def threads(pic, m, n, light, still=1.0):
    """Hair-lines in warm air. The same as over the dance floor (R.hair), only that they lie here."""
    if light < .01:
        return
    v = m.level("voice")
    t = m.pos
    out = np.zeros((H, W), np.float32)
    x = X[0]
    for k in range(7):
        on = 1.0 if k % 2 == 1 else n
        if on < .01:
            continue
        y = -27 + 9 * k + 5.5 * np.sin(x / 95 + .5 * t + .45 * k) + 7 * np.sin(x / 230 - .31 * t) + 5 * (S.noise(X / 48 + 3 * k, 0 * Y[:1], .4 * t, 3)[0] - .5)
        y = y + v * 1.5 * np.sin(x / 7 + 40 * t + k) * np.exp(-((x - 230 * sin(.5 * t + k)) / 80) ** 2)          # the voice plucks at them
        rows = slice(max(0, int(31 - y.max()) - 9), max(0, min(H, int(33 - y.min()) + 9)))
        d = np.abs(Y[rows] - y[None]) * (1 / np.sqrt(1 + np.gradient(y) ** 2))[None]
        g = np.clip(S.noise(X / 62 - .6 * t + 3 * k, 0 * Y[:1], .3 * t, 8)[0] * 2.4 - .7, 0, 1.2)
        out[rows] += np.clip(1.35 - d, 0, 1) * ((.10 + 1.0 * g) * on) + np.clip(1 - d / 9, 0, 1) ** 3 * (.10 * on * g)
    pic += (out * light)[..., None] * CREAM


# ── the world outside ─────────────────────────────────────────────────────────────────────
@lru_cache(64)
def _sheet(soft, near):
    """What a sheet does d pixels below its hem (d = i / 8 - 40): what is left of the one behind, its own light, its hem, the phase of its colour."""
    d, u = (np.arange(1024) - 320) / 8, near / 8
    inside, deep = np.clip(d + .5, 0, 1), np.clip(d / soft, 0, 2.4)
    fall = np.exp(-deep)
    return [z.astype(np.float32) for z in ((1 - inside) * (1 - .80 * np.exp(np.minimum(d, 0) / 6)), (.20 + .85 * fall) * (.38 + .62 * u) * inside, np.clip(1.25 - np.abs(d - .6), 0, 1) * (.18 + .50 * u),
                                           .585 - .50 * (1 - fall) + .03 * np.sin(6 * deep))]


def sheets(pic, m, lut, n=7, rise=0.0, amp=13.0, wide=300.0, soft=20.0, run=0.0, seed=3, light=1.0, tone=0.0, gap=11.0, both=0.0, rim=1.0, f=None):
    """Sheets that hang one before the other. Each has a bright hem and falls away into its own dark, and the one in front throws a shadow on it. rise: how high they stand, in pixels. f: cloth() that they are made of."""
    t = m.pos
    x0 = XH[0]                                               # half as many columns; it is all rather flat
    x = np.abs(x0) * 1.3 if both else x0
    ph, bright, hem = (np.zeros((H, W // 2), np.float32) for _ in range(3))
    for k in range(n):
        u = k / max(1, n - 1)
        z = .60 + .85 * u                                    # the nearer, the larger and faster
        a = x / (wide * z)
        y = 33 - gap * k + rise * (.55 + .6 * u) + amp * z * (.55 * np.sin(TAU * (a * .85 + .30 * run * z) + 1.9 * k) + .32 * np.sin(TAU * (a * 1.7 - .22 * run) + 2.7 * k)
                                                               + .9 * (S.noise(XH / (85 * z) + 7 * k + .15 * t, 0 * Y[:1], .16 * t, seed)[0] - .5))
        top = max(0, int(31 - y.max()) - 14)                 # only the rows it reaches, and its shadow
        if top >= H:
            continue
        i = ((y[None] - Y[top:]) * (8 / np.sqrt(1 + np.gradient(y, 2.0) ** 2))[None] + 320.5).clip(0, 1023).astype(np.int32)      # how far below its hem each pixel is, in eighths
        t_ = _sheet(round(soft * z), round(8 * u))
        keep = t_[0].take(i)
        bright[top:] = bright[top:] * keep + t_[1].take(i)
        hem[top:] = hem[top:] * keep + t_[2].take(i)
        mine = t_[3].take(i) + (.035 * np.sin(x0 / 34 + 1.3 * k + .6 * t) + .05 * sin(k * 2.2 + run) + tone).astype(np.float32)
        ph[top:] = np.where(i > 320, mine, ph[top:])
    ph, bright, hem = np.repeat(ph, 2, 1), _double(bright, 1), _double(hem, 1)
    if f is not None:                                        # made of the same cloth as everything else
        ph = .55 * ph + .8 * f[0] + .10
        bright = bright * (.18 + 1.0 * f[1])
        hem = hem * (.08 + .95 * f[1] ** 1.5) + f[2] * bright
    paint(pic, (ph, bright, hem), lut, light, rim)


@lru_cache(2)
def _ice(seed):
    """What frost looks like: how thick it is, 0..1, and its needles."""
    a = np.abs(S.smoke(X / 40 + 3, Y / 14 + seed, .3, seed, 1.2) - .5)
    b = np.abs(S.smoke(X / 17 + 9, Y / 9 + seed, .6, seed + 3, 1.8) - .5)
    needles = np.clip(1 - a * 16, 0, 1) * .8 + np.clip(1 - b * 11, 0, 1) * .5
    far = np.minimum(1, (np.abs(X) / 256) ** 1.5 * .8 + np.abs(Y) / 32 * .35 + .5 * (S.clouds(X / 60, Y / 25, .5, seed + 7) - .5))
    return np.broadcast_to(far, (H, W)).astype(np.float32), (needles * (.6 + .8 * S.dice(91, H, W) * .5)).astype(np.float32)


# ── the scenes: same names as in let_it_happen.py ─────────────────────────────────────────
def slit(q, m, pic):
    """A gap in the dark, as wide as the filter is open. Behind ribbed glass there is light."""
    u = m.level("music") * ramp(m.pos, .9, 4.0)
    g = Ribs(24)
    f = g(cloth(m, stream(m), seed=1))
    open_ = 4 + 250 * ramp(u, .10, .75)
    k = np.clip((open_ - np.abs((g.k + .5) * 24)) / 24 + .5, 0, 1)[None]          # rib by rib
    paint(pic, f, R.AMBER, k * (.15 + .75 * u) * np.exp(-(Y / (8 + 26 * u)) ** 4))


def riff1(q, m, pic):
    """Sunlight behind ribbed glass. Until bar 9 only a gap of it, as under a blind."""
    all_ = ramp(m.bar, 8.92, 9.02)
    g = Ribs(24 if all_ < .5 else 20 if m.bar < 12 else 28, 1.6)
    b, k = bass(m), hit(KICK, m, .15)
    f = g(cloth(m, stream(m, .05, .085), seed=1, lean=.62, high=40, folds=1.25))
    tall = 13 + 3 * k + 60 * all_
    paint(pic, f, R.AMBER, np.exp(-(Y / tall) ** 6) * (.52 + .22 * b + .30 * k))
    seams(pic, m, g, .75)
    if m.bar >= 14.5:
        pic *= 1 - .8 * ramp(q.bar, 11.6, 12)


def verse(q, m, pic):
    """The room is dark and the ribs only just show. The voice carries a slab of clear glass over them, and under it the cloth is there, bright, whole and in all its folds. From 21 on there are two."""
    v, b = m.level("voice") * (.65 + .4 * m.hit("vocal", .13)), bass(m)
    f = cloth(m, stream(m, .04, .05), seed=2, lean=.42, high=42, long=150)
    g = Ribs(24, 1.5)
    dark = g(f, .2)
    low = m.level("sub") * (1 - ramp(m.bar, 15.8, 16)) if m.bar < 16 else 0
    paint(pic, dark, R.SEA, .05 + .08 * b + .28 * low + .10 * hit(KICK, m, .2))
    seams(pic, m, g, .34)
    # what the panes show is another place of the same cloth, larger
    if m.bar >= 21:
        pane(pic, f, R.SEA, 235 * wander(m, 1), 58 + 24 * v, (.30 + .75 * v) * ramp(m.bar, 21, 21.4), -.20, .55, rim=.45)
    y = 5 * sung(m)
    pane(pic, f, R.SEA, 235 * wander(m), 92 + 46 * v, .34 + .80 * v, .22 + .012 * y, .40, rim=.30 + .45 * v)


def frost(q, m, pic):
    """The filter closes and the glass freezes over, from its edges in. Behind the ice each stroke of the drum is one weak glow, and it gets smaller."""
    u = q.u
    far, needles = _ice(4)
    ice = np.clip((far + 1.5 * ramp(q.bar, -.1, 2.6) - 1.0) * 3, 0, 1)
    g = Ribs(24, 1.5)
    f = g(cloth(m, stream(m, .04, .05), seed=2, lean=.42, high=42, long=150), .4)
    paint(pic, f, R.SEA, (1 - ice) * (.62 - .35 * u) * (.4 + .6 * bass(m)))
    seams(pic, m, g, .4)
    k = hit(KICK, m, .15)
    r = (X / (150 - 90 * u)) ** 2 + (Y / (46 - 18 * u)) ** 2
    glow = np.exp(-r) * k
    pic += look(.12 + .34 * glow * (.55 + .9 * needles), R.AMBER) * (ice * glow * (.35 + .9 * needles))[..., None]
    pic += (ice * needles * (.018 + .10 * np.clip(1.2 - np.abs(far - .8 + 1.2 * ramp(q.bar, 0, 2.6)) * 5, 0, 1)))[..., None] * np.float32([.55, .75, .60])
    if m.bar > 28.8:                                         # the air rises: it thaws from the middle
        a = ramp(m.bar, 28.8, 30)
        pic += look(.20 + .35 * needles, R.ROSE) * (a * .55 * needles * np.clip(1.3 * a - np.abs(X) / 256, 0, 1))[..., None]


def silk1(q, m, pic):
    """The chorus. It has got in: no ribs, the cloth itself, close, rose, with slow long folds. From 36 on three thick slabs stand in it. 42 and 43: so close that two folds fill everything."""
    b, k, v = bass(m), hit(KICK, m, .3), m.level("voice")
    light = .62 + .22 * b + .20 * k
    run = stream(m, .07, .055)
    if q.bar < 6:
        f = cloth(m, run, 250, 60, -.55, 1.05, 1.1, seed=3)
        paint(pic, f, R.ROSE, light)
    elif q.bar < 12:
        f = cloth(m, run, 230, 52, .60, 1.1, 1.0, seed=6)
        paint(pic, f, R.ROSE, light * .55)
        for j in range(3):
            x = -170 + 170 * j + 30 * sin(.33 * m.pos + 2.1 * j)
            pane(pic, f, R.ROSE, x, 84 + 26 * sin(.41 * m.pos + j) + 20 * v, light * (.9 + .35 * v), (.25, -.18, .22)[j], (.35, 1.75, .45)[j], .04, .35 + .35 * v)
    else:
        paint(pic, cloth(m, run, 300, 70, .35, .9, .9, seed=9, steep=13), R.ROSE, light * 1.05)


def closing(q, m, pic):
    """The bass goes and the glass comes back, rib after rib, from both ends."""
    u = ramp(q.u, 0, .92)
    f = cloth(m, stream(m, .07, .055), 300, 70, .35, .9, .9, seed=9, steep=13)
    g = Ribs(16, 1.6)
    shut = np.abs((g.k + .5) * 16) > 262 * (1 - u)
    paint(pic, f, R.ROSE, np.where(shut, 0, .85 - .3 * u)[None])
    paint(pic, g(f), family("rose", "amber", u), np.where(shut, .30 - .12 * u, 0)[None])
    new = np.abs(np.abs((g.k + .5) * 16) - 262 * (1 - u)) < 10
    pic += (g.seam * new * .7 * np.ones((H, 1), np.float32))[..., None] * CREAM
    seams(pic, m, g, .4)


def combed(q, m, pic):
    """Two combs of fine lines, one before the other. Neither moves much; where they agree the light comes through, in huge bows that travel. 52 to 54 it goes the other way."""
    late = m.bar >= 52
    run = stream(m, .10, .16) * (-1 if late else 1)
    b, k = bass(m), hit(KICK, m, .15)
    hill = (7.0 if not late else 4.5) * S.noise(X / 150 + .06 * m.pos, Y / (60 if not late else 90), .12 * m.pos, 4)
    a = np.broadcast_to(X / (5.0 if not late else 6.0), (H, W))
    agree(pic, a, a + hill + (.035 if not late else -.07) * Y + run, R.AMBER, .05 * m.pos, .33, .80 + .25 * b + .35 * k)
    c = hit(CLAP, m, .12)
    if c > .02:                                              # the clap: every eighth tooth of the comb
        n = np.round(a)
        pic += ((np.abs(a - n) < .22) * (n % 8 == 0) * c * .8)[..., None] * CREAM


def air(q, m, pic):
    """No floor: threads of light in warm air, and the voice plucks at them."""
    threads(pic, m, ramp(m.bar, 56.8, 57.6), .55 + .55 * m.level("voice"))


def under(q, m, pic):
    """The bass comes back from below, ultraviolet: a slow swell of cloth that rises under the threads. At 64 the drums stand on it."""
    b = bass(m)
    here = ramp(q.bar, 0, .3)
    k = hit(KICK, m, .2)
    f = cloth(m, stream(m, .05, .05), 260, 46, .3, 1.1, 1.0, seed=6)
    sheets(pic, m, R.ULTRA, 4, -30 + 26 * here + 8 * b + 3 * k, 9, 330, 26, stream(m, .10, .10), 11, .42 + .45 * b + .25 * k, gap=9, rim=.7, f=f)
    threads(pic, m, 1.0, (.50 + .3 * m.level("voice")) * (1 - ramp(m.bar, 61.4, 63)))
    if m.bar >= 64:
        seams(pic, m, Ribs(32), .7)


def lonely(q, m, pic):
    """Drums, and holes. Each stroke lights one rib of the glass."""
    i, ago = since(KICK[0], m.pos)
    if m.bar < 66.25:
        sheets(pic, m, R.ULTRA, 4, -20, 9, 330, 26, stream(m), 11, .45 * (1 - ramp(q.bar, 0, .25)))
    k = exp(-ago / .11) * (ago < .40)
    if k > .02:
        x0 = (-.625, .375, -.125, .625, -.375, .125)[i % 6] * 256
        g = Ribs(64, 1.4)
        f = g(cloth(m, 1.7 * i, seed=7, lean=.8, high=34, long=90))
        on = (np.abs((g.k + .5) * 64 - x0) < 33)[None]
        paint(pic, f, R.AMBER if m.bar < 67 else R.ROSE, on * k * 1.15, 1.5)
        pic += (g.seam * on * k * .7 * np.ones((H, 1), np.float32))[..., None] * CREAM
    if m.bar > 67.3:
        a = ramp(m.bar, 67.3, 68)
        pic += look(np.full((H, W), .45, np.float32), R.SEA) * (a * .5 * (S.dice(int(m.pos * 14), H, W) > 1 - .03 * a) * (Y < -30 + 62 * a))[..., None]


def silk2(q, m, pic):
    """The second chorus: sheet behind sheet of sea green, each with a cream hem, and they pass each other. From 74 it is one cloth again, on edge; 80 and 81 it comes close."""
    b, k = bass(m), hit(KICK, m, .3)
    run = stream(m, .07, .06) + .4 * (q.bar >= 12)
    light = .66 + .22 * b + .18 * k
    if q.bar < 6:
        sheets(pic, m, R.SEA, 5, 6 + 5 * b, 17, 360, 22, run * 1.3, 5, light * 1.25, gap=14, rim=.8, f=cloth(m, run, 200, 44, -.5, 1.2, 1.1, seed=5))
    elif q.bar < 12:
        f = cloth(m, run, 120, 80, 1.15, 1.25, 1.0, seed=8)
        paint(pic, f, R.SEA, light)
        v = m.level("voice")
        pane(pic, f, R.SEA, 210 * sin(TAU * (m.bar - 74) / 8), 120 + 40 * v, light * (.8 + .5 * v), .3, 1.7, .05, .35 + .3 * v)
    else:
        paint(pic, cloth(m, run, 270, 64, -.4, .95, 1.0, seed=10, steep=13), R.SEA, light)


def drain(q, m, pic):
    """The low end runs out: the dark rises from the bottom of the glass and takes the cloth with it. What is left is a line along the upper edge."""
    u = q.u
    f = cloth(m, stream(m, .07, .06) + .4 - 1.2 * u * u, 270 - 110 * u, 64 - 20 * u, -.4, .95, 1.0, seed=10, steep=13)
    line = -34 + 65 * ramp(u, 0, .84) + 3.0 * (1 - u) * np.sin(X / 37 + 2 * m.pos)
    d = Y - line
    wide = np.clip((256 * (1.05 - ramp(u, .62, .93)) - np.abs(X)) / 6, 0, 1)
    paint(pic, f, R.SEA, np.clip(d + .5, 0, 1) * (.78 - .25 * u + .2 * hit(KICK, m, .15)) * wide)
    pic += (np.clip(1.5 - np.abs(d), 0, 1) * wide * (.35 + .55 * u))[..., None] * CREAM


# ── 84 to 119 ─────────────────────────────────────────────────────────────────────────────
def pressed(q, m, pic):
    """Wide ribs, and with every kick all of them slip by half and catch themselves."""
    i, ago = since(KICK[0], m.pos)
    b, k = bass(m), hit(KICK, m, .14)
    g = Ribs(44, 1.7, 22 * (i % 2 + (1 if i % 2 == 0 else -1) * exp(-ago / .05)))
    f = g(cloth(m, stream(m, .06, .10) + .35 * R.riff(m), seed=1, lean=.75, high=40, folds=1.35))
    paint(pic, f, R.AMBER, .72 + .20 * b + .25 * k)
    seams(pic, m, g, .9, .05)


def ringed(q, m, pic):
    """Two sets of fine rings round two places that move apart and together. Where they cross, large bows swing over the screen."""
    s = 150 * sin(TAU * q.bar / 6 - .6)
    run = stream(m, .10, .16)
    b, k = bass(m), hit(KICK, m, .15)
    a = np.sqrt((X - s) ** 2 + (Y * 1.4 + 26) ** 2) / 6.6 - run
    e = np.sqrt((X + s) ** 2 + (Y * 1.4 - 30) ** 2) / 6.6 + .8 * R.riff(m)
    agree(pic, a, e, R.SEA, .05 * m.pos, .13, 1.10 + .30 * b + .35 * k, .22)
    c = hit(CLAP, m, .12)
    if c > .02:
        pic += ((np.abs(a - np.round(a)) < .2) * (np.round(a + run) % 7 == 0) * c * .8)[..., None] * CREAM


def touched(q, m, pic):
    """Something leans on the glass from the other side: one place for each kick, and round it rings of colour jump out and close again."""
    i, _ = since(KICK[0], m.pos)
    b = bass(m)
    gap = 1.45 + .35 * S.noise(X / 70, Y / 30, .25 * m.pos, 4)
    for j in range(max(0, i - 3), i + 1):
        ago = m.pos - KICK[0][j]
        x, y = R.SPOTS[j % 8]
        k = (1 - exp(-ago / .05)) * exp(-(ago / 1.5) ** 2) * (.7 + .5 * KICK[1][j])
        gap = gap - 1.30 * k * np.exp(-((X - 300 * x) / (62 + 24 * ago)) ** 2) * np.exp(-((Y - 10 * ((j % 3) - 1)) / (27 + 12 * ago)) ** 2)
    g = (.5 * (gap + np.sqrt(gap * gap + .10))) ** .8 * 3.6
    near = np.clip(1.40 - gap, 0, 1.2)
    edge = np.abs(g * 2 - np.round(g * 2))                   # where the film just goes out, a thin dark line
    paint(pic, (g - .12 * stream(m) + .12 * R.riff(m), (.05 + 1.0 * near ** 1.2) * (.45 + .55 * np.clip(edge * 5, 0, 1)) * (.75 + .25 * b), .25 * near ** 4 * np.clip(1 - np.abs(edge - .30) * 7, 0, 1)), R.ROSE)
    seams(pic, m, Ribs(64), .6)


def slabs(q, m, pic):
    """Five slabs of thick glass, one before the other, slide against each other; the cloth behind them breaks at each edge and has embers there."""
    run = stream(m, .06, .06)
    b, k, c = bass(m), hit(KICK, m, .18), hit(CLAP, m, .14)
    f = cloth(m, run * 1.4 + .3 * R.riff(m), 150, 44, .6, 1.2, 1.0, seed=14)
    light = .70 + .25 * b + .25 * k
    paint(pic, f, R.ULTRA, light * .40)
    for j in range(5):
        way = 1 if j % 2 else -1
        x = ((-256 + 128 * j + way * 95 * run + 350) % 700) - 350
        pane(pic, f, R.ULTRA, x, 104 - 10 * j, light, .30 * way, (.30, 1.8, .55, -.6, 1.5)[j], .05, .35 + .85 * c)


def woven(q, m, pic):
    """Ribs across ribs: the cloth in thick squares, every second one the wrong way round. 113: four plain blows."""
    run = stream(m, .07, .11)
    b, k = bass(m), hit(KICK, m, .14)
    p, a, s = cloth(m, run + .3 * R.riff(m), 150, 44, .8, 1.3, 1.0, seed=15)
    g = Ribs(36.57, 1.7)
    p, a, s = g((p, a, s))
    v = (Y[:, 0] + 32) / 32                                  # two rows of squares
    n = np.floor(v)
    e = v - n - .5
    at = np.clip(np.round(31.5 - ((n + .5) * 32 - 32 - e * 32 * 1.5)), 0, H - 1).astype(np.int32)
    lid = np.sqrt(np.clip(1 - 3.75 * e * e, 0, 1))[:, None]
    p, a, s = p[at], a[at] * lid * (1 + .5 * np.exp(-((e - .27) / .07) ** 2))[:, None], s[at] * lid
    other = ((g.k[None] + n[:, None]) % 2) > .5
    light = (.80 + .22 * b + .25 * k) * (.55 + .6 * exp(-(q.beat % 1) / .35) if m.bar >= 113 else 1)
    paint(pic, (p, a, s), R.SEA, np.where(other, 0, light))
    paint(pic, (1.1 - p, a, s), R.SEA, np.where(other, light * .62, 0))
    c = hit(CLAP, m, .12)
    if c > .02:
        pic += (np.maximum(np.broadcast_to(g.seam, (H, W)), np.clip((np.abs(e) - .5) * 32 + 1.5, 0, 1)[:, None]))[..., None] * warm(c * .8)


def bulge(q, m, pic):
    """All the glass can take. Every push bends the ribs outward and shoves the cloth by a third of a fold."""
    i, ago = since(KICK[0], m.pos)
    k = KICK[1][i] * exp(-ago / .16)
    g = Ribs(30, 1.9, 0, .26 * k)
    f = g(cloth(m, stream(m, .08, .34) + (.3 * R.riff(m) if m.bar < 119.9 else 0), 150, 38, .85, 1.35, 1.0, seed=21), .4)
    paint(pic, f, R.AMBER, .78 + .15 * bass(m) + .30 * k)
    if m.bar < 119.9:
        seams(pic, m, g, 1.0, .06)
    else:
        pic += np.broadcast_to(g.seam, (H, W))[..., None] * warm(.05 + .85 * exp(-ago / .07))


@lru_cache(R.STEPS)
def _beat(k):
    """One of the 20 pictures of the beat that sticks. They come back 80 times, so they are drawn once. Don't write into them."""
    pic = np.zeros((H, W, 3), np.float32)
    bulge(None, R.beat_of(k), pic)
    pic.flags.writeable = False
    return pic


RIB = 30.0
WRONG = ((5, 20), (-7, 24), (2, 26), (-3, 28))               # the ribs that don't stick: which, and from which beat


def stuck(q, m, pic):
    """The record sticks. The same beat again and again, to the pixel. After twenty of them one rib goes on by itself: calmly, another colour, the other way. Later three more. Then the ribs at the ends go out, one with each beat."""
    pic += _beat(R.step(m))
    n = m.beat - T.at(R.STUCK).beat
    if n >= 20:
        g = Ribs(RIB, 1.0)
        f = cloth(m, -.16 * m.pos, 120, 40, .3, 1.0, 1.0, seed=17)
        for rib, since_ in WRONG:
            if n >= since_:
                on = (g.k == rib)
                k = ramp(n, since_, since_ + 1.2)
                pic[:, on] *= 1 - k
                p, a, s = (z[:, on] for z in f)
                u = ramp(n, since_ + 3, since_ + 6) if since_ == 20 else 1.0             # the first one has still the right colour; it only doesn't stick
                pic[:, on] += ((look(p, R.SEA) * u + look(p, R.AMBER) * (1 - u)) * (a * .95 * k)[..., None] + (s * k)[..., None] * CREAM) * g.through[..., None][:, on]
    if n > 24:                                               # it shrinks to a pane in the middle
        left = 262 - 182 * ramp(n, 24, 32)
        far = np.abs((Ribs(RIB).k + .5) * RIB)
        pic *= np.clip((left - far) / 6, 0, 1)[None, :, None]
        tall = 34 - 10 * ramp(n, 28, 32)
        pic *= S.fill(np.abs(Y) - tall)[..., None]


def ticking(pic, m, wide=150.0, tall=22.0, light=1.0):
    """The stuck piece, a small pane now. It goes on, whatever is behind it."""
    at = slice(int(W / 2 - wide / 2 - 34), int(W / 2 + wide / 2 + 34))          # it and its shadow
    x, part = X[:, at], pic[:, at]
    e, v = np.abs(x) - wide / 2, np.abs(Y) - tall
    d = np.maximum(e, v)
    out = np.sqrt(np.maximum(e, 0) ** 2 + np.maximum(v, 0) ** 2)
    inside = np.clip(.5 - d, 0, 1)
    part *= ((1 - .92 * np.exp(out / -11)) * (1 - inside))[..., None]
    part += _beat(R.step(m))[:, at] * (light * (1 - .6 * np.clip(1 + d / 5, 0, 1) ** 2) * inside)[..., None]
    shine = np.clip(1.2 - np.abs(v + .8), 0, 1) * (Y > 0) * (e < 0) * (.25 + .75 * np.exp(-((x + .22 * wide) / (.25 * wide)) ** 2)) + np.clip(1.2 - np.abs(e + .8), 0, 1) * (x < 0) * (v < 0) * (.3 + .7 * np.clip(Y / tall, 0, 1))
    part += (shine * light * .9)[..., None] * CREAM


def outside(q, m, pic):
    """Strings: and behind the little pane that ticks there is a whole world. Sheet behind sheet, as wide as the screen and wider, ultraviolet; it rises as the strings climb and sinks as they fall. The second time, from 136, it is
    rose, and it comes from both sides."""
    s, second = R.strings(m), ramp(m.bar, 135.8, 136.6)
    here = ramp(q.bar, 0, .10)
    s = max(s, .9 * exp(-q.bar / .45))                       # it comes in at once, and draws back
    lut = R.ULTRA if m.bar < 135.9 else R.ROSE
    f = cloth(m, .05 * m.pos + .25 * s, 330, 60, .45 - .9 * second, 1.15, 1.1, seed=22, slow=.7)
    sheets(pic, m, lut, 5, -44 + 52 * s - 30 * (1 - here), 19 + 5 * second, 560, 26, .20 * m.pos + .5 * s, 23, here * (.70 + .55 * m.level("music") * (.4 + .6 * s)), gap=13, both=second > .5, rim=.8, f=f)
    ticking(pic, m)


def small(q, m, pic):
    """The world outside sinks. The little pane ticks, alone, and gets smaller. It is dark and tidy round it, and one bar goes round and round."""
    away = 1 - ramp(q.bar, 0, 2.5)
    loop = T.at(R.when(141) + (m.pos - R.when(141)) % T.bar_s)
    if away > .01:
        f = cloth(m, .05 * m.pos + .25, 330, 60, -.45, 1.15, 1.1, seed=22, slow=.7)
        sheets(pic, m, R.ROSE, 5, 8 - 60 * (1 - away), 24, 560, 26, .20 * m.pos + .5, 23, 1.2 * away, gap=13, both=True, rim=.8, f=f)
    x = -270 + 540 * loop.phase(4)                           # one light goes round it, once a bar
    pic += (np.clip(1.2 - np.abs(Y + 28), 0, 1) * np.exp(-((X - x) / 40) ** 2) * (X < x + 4) * .5 * (1 - away))[..., None] * CREAM
    ticking(pic, m, 150 - 60 * (q.bar > 3) - 30 * (q.bar > 5), 22 - 5 * (q.bar > 3) - 3 * (q.bar > 5), .85)


def fringes(q, m, pic):
    """The climb is drawn as it sounds: light and dark bands that crowd together. They start as a few in the middle, and get finer and more until they are nearly a white sheet, and are cut off."""
    u = q.u
    k, c = hit(KICK, m, .22), hit(CLAP, m, .13)
    squeeze = ramp(q.bar, 11, 11.8)
    wide = 24 + 260 * u ** 1.25 + 14 * k
    n = .010 + .085 * u ** 1.8
    x = X * (1 + 1.6 * squeeze)
    r = np.sqrt(x * x + (Y * (2.6 - 1.4 * u)) ** 2 + 60)
    push = 1.1 * q.bar + .30 * R._PUSHED[max(0, since(KICK[0], m.pos)[0]) + 1] * .5
    a = r * n * 1.6 - push + 1.2 * S.noise(X / 130, Y / 50, .2 * m.pos, 33)
    b = np.sqrt((x - 60 - 90 * u) ** 2 + (Y * 2 - 30) ** 2) * n * .55 + .5 * q.bar
    one, two = .5 + .5 * np.cos(TAU * a), .5 + .5 * np.cos(TAU * b)
    v = one ** (1.7 - .8 * u) * (.22 + .78 * two)
    d = r - wide * (1 + 1.6 * squeeze)
    edge = np.clip(.5 - d / 2, 0, 1)
    pic += look(.14 + (.32 + .14 * u) * v, R.AMBER) * (np.minimum(1, 1.3 * v) * edge * (.62 + .45 * u + .30 * k))[..., None]
    pic += (np.clip(1.4 - np.abs(d) / (1 + 1.6 * squeeze), 0, 1))[..., None] * warm(.35 + .65 * c)
    pic += (.70 * u ** 3 * edge * v ** 2)[..., None] * CREAM


# ── 5:06 ──────────────────────────────────────────────────────────────────────────────────
def letgo(q, m, pic):
    """No glass. Out of the middle of the screen it comes, past everybody, all colours, for ever. From 166 on two of them, one through the other."""
    ago = max(0.0, m.pos - R.when(160))
    b, k = bass(m), hit(KICK, m, .22)
    late = m.bar >= 166
    light = .92 + .22 * b + .28 * k
    if not late:                                             # one colour after the other, and very large
        p, a, s = rush(m, R.flow_out(m), 5, 2.0, 1.0, .9, film=R.HUES, steep=12)
        f = p + R.HUE, a, s
    else:                                                    # all of them at once, and the place it comes from wanders
        f = rush(m, R.flow_out(m), 5, 2.2, 1.0, 1.25, 130 * sin(TAU * (m.bar - 166) / 6), film=.30, steep=10)
    open_ = 1.0
    if ago < .8:                                             # first it tears open from the middle
        d = np.abs(X) + 2 * np.abs(Y) - 1500 * ago
        open_ = np.clip(-d / 30, 0, 1)
        pic += warm(1.1 * np.clip(1 - np.abs(d + 20) / 70, 0, 1) ** .7)
    paint(pic, f, R.FILM, open_ * light, 1.0 + 1.6 * hit(CLAP, m, .14))


def adrift(q, m, pic):
    """The robot voice. The panes that held it for so long are single pieces now, and the flow carries them along; the voice lights what they show. Four times six bars, four colours, four ways to move."""
    k = min(3, int(q.bar // 6))
    x = q.bar - 6 * k
    b, v, push = bass(m), m.level("voice") * (.55 + .5 * m.hit("vocal", .13)), hit(KICK, m, .2)
    names = ("sea", "rose", "ultra", "amber")
    lut = family(names[k], names[min(3, k + 1)], ramp(x, 5.6, 6))
    run = stream(m, .10, .10)
    if k == 0:
        f = rush(m, run * 1.3, 24, 2.0, .9, 1.0, film=.36)
    elif k == 1:
        f = cloth(m, -run, 260, 70, -.7, 1.1, 1.1, seed=25)
    elif k == 2:
        f = rush(m, run * 1.3, 26, 3.4, 1.2, .8, inward=True, film=.36)
    else:
        f = cloth(m, run, 330, 105, .45, .9, .9, seed=27, steep=16)
    paint(pic, f, lut, .30 + .18 * b + .14 * push, .6 + 1.6 * hit(CLAP, m, .14))
    for j in range(3):
        u = (q.bar * (.17 + .05 * j) * (1 if k != 1 else -1) + .37 * j) % 1
        s = .5 + .9 * abs(u - .5) if k in (0, 2) else 1.0
        px = (-340 + 680 * u)
        pane(pic, f, lut, px, (70 + 26 * j) * s + 24 * v, .40 + .75 * v, (.35, -.25, .15)[j] * (1.4 - u), (.40, 1.7, -.5)[j], .05, .25 + .5 * v)


def chopped(q, m, pic):
    """Dry, in pieces: black, and in it a hard-edged piece of cut glass that opens with each chop at another place, as long as the chord lasts. From 202 larger, rose. Then only a line that slides down with the bass."""
    x, bar = R.six(m), int(m.bar)
    late = m.bar >= 202
    lut = family("amber", "rose", .8 * late)
    if m.bar >= 207.80:
        u = (m.bar - 207.80) / .20
        pic += (np.clip(2.2 - np.abs(Y - 30 + 62 * u), 0, 1) * np.clip((200 * (1 - .7 * u) - np.abs(X)) / 4, 0, 1))[..., None] * lut[430] * 1.2
        return
    part = int(x // 4) if x < 8 else 2 if x < 10 else 3 if x < 12 else 4 if x < 14 else 5
    g = R.gate(m)
    n = bar * 6 + part
    f = cloth(m, stream(m, .05, .16) + .37 * n, 130, 40, .7 * (1 if n % 2 else -1), 1.25, 1.0, seed=30 + n % 5)
    c = hit(CLAP, m, .11)
    if part == 0:                                            # the low chord: broad, behind ribs again, for a moment
        rib = Ribs(34, 1.6)
        f = rib(f)
        light = (.30 + .75 * max(bass(m), g)) * (1 + .2 * hit(KICK, m, .1))
        paint(pic, f, lut, S.fill(S.box(0, 0, 420, 58)) * light)
    else:
        r = S.dice(700 + n, 4)
        wide, lean = 84 + 90 * r[0] + 50 * late, (.9 * r[1] - .45)
        at = (-150, 130, 10, -80, 180, 60)[(part * 2 + bar) % 6] + 30 * (r[2] - .5)
        if g > .02:
            pane(pic, f, lut, at, wide, 1.05 * g, lean, (.4, 1.6, -.6)[n % 3], .05, .55, 0)
            if late:
                pane(pic, f, lut, -at * 1.1, wide * .55, .85 * g, -lean, 1.5, .05, .45, .6)
    if c > .02:                                              # the clap: both ends of the glass
        pic += (np.clip((np.abs(X) - 236) / 1.5, 0, 1) * np.clip((254 - np.abs(X)) / 1.5, 0, 1) * np.ones((H, 1), np.float32))[..., None] * warm(c)


def all_of_it(q, m, pic):
    """Everything together. Six bars from the left, orange to rose; six bars from the right, sea green; six bars where both halves fold into the middle, all colours."""
    k = min(2, int(q.bar // 6))
    x = q.bar - 6 * k
    b, push, v, c = bass(m), hit(KICK, m, .2), m.level("voice"), hit(CLAP, m, .14)
    light = .80 + .20 * b + .24 * push
    if k == 0:
        f = rush(m, stream(m, .24, .20), 32, 1.6, 1.0, 1.0, -330, film=.36, steep=12)
        lut = family("amber", "rose", .5 + .5 * sin(TAU * x / 6))
        paint(pic, f, lut, light, 1 + 1.4 * c)
        pane(pic, f, lut, 200 * sin(TAU * x / 6), 90 + 50 * v, light * (.6 + .6 * v), .3, 1.8, .06, .3 + .4 * v)
    elif k == 1:
        paint(pic, rush(m, stream(m, .24, .20), 36, 1.6, 1.1, 1.1, 330, film=.36, steep=12), R.SEA, light, 1 + 1.4 * c)
    else:
        f = cloth(m, stream(m, .12, .16), 190, 60, .9, 1.2, 1.1, seed=38)
        half = np.abs(np.arange(W) - (W - 1) / 2).astype(np.int32) + 128
        f = tuple(z[:, np.clip(half, 0, W - 1)] for z in f)
        paint(pic, (f[0] * .8 + .25, f[1], f[2]), R.FILM, light, 1 + 1.4 * c)
    if x < .5 and k == 0:
        pic *= 1 + 1.2 * exp(-x * T.bar_s / .15)


def gone(q, m, pic):
    """The last climb. Six bars from below, huge bows that rise; six bars out of the middle, faster than ever. The brightest the screen gets."""
    b, push, c = bass(m), hit(KICK, m, .2), hit(CLAP, m, .14)
    fade = 1 - .45 * ramp(m.bar, 236.5, 238)
    light = (1.0 + .22 * b + .28 * push) * fade
    first = m.bar < 232                                      # from below, as something that rises; then out of the middle, faster than ever
    p, a, s = rush(m, stream(m, .34, .26), 41, 1.4 if first else 1.7, 1.0 if first else .85, 1.35, 40 * sin(TAU * q.bar / 6), -62 if first else 0, film=.30 if first else .38, steep=11, dark=1.25)
    paint(pic, (p + .10 * q.bar, a, s), R.FILM, light * (1 + 1.2 * exp(-q.bar * T.bar_s / .15)), 1.2 + 1.8 * c)


def onward(q, m, pic):
    """It goes on without us: the same flow, but it goes away now, back into the middle, smaller and quieter, and the last of it is a thread of orange light, far away and still moving."""
    v = max(m.level("music"), m.level("voice"))
    u = ramp(q.bar, 0, 3.6)
    p, a, s = rush(m, stream(m, .30, .2) - .8 * q.bar, 41, 1.7 + 4 * u, .85, 1.2, film=.34, dark=1.1)
    d = np.sqrt((X / (300 * (1 - u) + 60)) ** 2 + (Y / (46 * (1 - u) ** 1.5 + 1.6)) ** 2)
    k = np.clip((1 - d) * (3 + 6 * (1 - u)), 0, 1) * (1 - ramp(q.bar, 3.45, 3.95))
    f, light = (p, a * (1 - .6 * u) + u * .5, s * (1 - u)), k * (.35 + .75 * v)
    home = np.clip((np.sqrt((X / 256) ** 2 + (Y / 60) ** 2) - 1.25 + .95 * q.bar) * 5, 0, 1)      # the orange it began with closes in on the other colours
    paint(pic, (p + 1.2, f[1], f[2]), R.FILM, light * (1 - home))
    paint(pic, f, R.AMBER, light * home)


HERE = {f.__name__: f for f in (slit, riff1, verse, frost, silk1, closing, combed, air, under, lonely, silk2, drain, pressed, ringed, touched, slabs, woven, bulge, stuck, outside, small, fringes, letgo, adrift, chopped, all_of_it, gone, onward)}


def draw(name, q, m, r):
    """The scene of that name on r.screen."""
    pic = np.zeros((H, W, 3), np.float32)
    HERE[name](q, m, pic)
    g = R.glide(m)
    if g is not None:                                        # the bass slides: a broad light goes down over the glass with it, or up
        pic *= (.82 + .75 * np.exp(-((Y - 34 + 68 * g) / 15) ** 2))[..., None]
    k = R.swish(m)
    if k > .01:                                              # the open hat: a glint that runs over the glass into the next bar
        d = X - (-290 + 600 * (1 - k) / .6) - .5 * Y
        pic += (pic * 2.2 + .10 * CREAM) * (np.where(d > 0, np.clip(1 - d / 6, 0, 1), np.exp(d / 34)) * k)[..., None]
    r.screen = pic
