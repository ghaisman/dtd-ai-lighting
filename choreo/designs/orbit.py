"""Orbit: one big shape in real metres turns over the crowd, and everything shares its centre.

All geometry is measured from HUB, a point on the ceiling above the dance floor. A pattern is a function
of (p, m, s, g): the lamps' places, the music, the score, and g, its own take (clock, direction, variant).
It returns light. Shapes have soft edges of about half a metre: the strips are 0.94 m apart, and anything
finer falls between them. When the pattern changes, the new one opens in a circle that grows from HUB.
"""
import numpy as np

from .. import screen as S
from ..colors import WHITE
from ..room import (AZ_MAX, BOOTH, HEAD_XYZ, HEADS, LED_X, MID, TRI_RING, TRI_X, TRI_XYZ, X, Z, landing, rays)

NAME = "Orbit"
ABOUT = "Geometry in motion: one huge slow shape turns above the crowd, closes to a point, and tears open at the drop."

HUB = 0.0, 5.0                     # half way between two strips, so that shapes are symmetric
TAU = 2 * np.pi
REACH = 3.7                        # metres from HUB to the farthest LED
FAMILY = dict(rest="calm", calm="calm", groove="move", peak="move", build="build", drop="drop")
OPEN = dict(calm=6.0, move=1.5, build=1.0, drop=0.0)      # beats a new pattern takes to open
HOLD = dict(calm=32, move=32, build=1e9, drop=16)         # beats before the next one, if the score doesn't turn earlier


class Points:
    """Where lamps are, as seen from HUB: x, z, distance r, angle th; `box` is a distance whose circles are
    rectangles in the proportions of the ceiling."""

    def __init__(self, x, z):
        self.x, self.z = np.asarray(x - HUB[0], np.float32), np.asarray(z - HUB[1], np.float32)
        self.r, self.th = np.hypot(self.x, self.z), np.arctan2(self.z, self.x)
        self.box = np.maximum(np.abs(self.x) * 3.3 / LED_X[0], np.abs(self.z))

    def line(self, a):
        """Distance along and across a line through HUB with angle a."""
        c, n = np.cos(a), np.sin(a)
        return self.x * c + self.z * n, self.z * c - self.x * n


def glow(d, w):
    return np.exp(-(d / w) ** 2)


def soft(d, w=0.6):
    """0 outside, 1 inside a shape; d is how far inside in metres, w the width of the edge."""
    u = np.clip(0.5 + d / w, 0, 1)
    return u * u * (3 - 2 * u)


def ease(u):
    return u * u * (3 - 2 * u)


def step(x, move=0.6):
    """Turns a steady count into one that glides to the next whole number, then rests there."""
    k = np.floor(x)
    return k + ease(min(1.0, (x - k) / move))


def train(d, phase, gap, tail):
    """Fronts that run outward along d, one leaves at each whole `phase`, `gap` metres apart. Behind each
    a tail. Returns the light and which front it belongs to (even or odd)."""
    behind = phase * gap - d
    e = behind % gap
    return np.maximum(np.exp(-e / tail), glow(gap - e, 0.65)), np.floor((behind + 0.6) / gap) % 2


def paint(s, body, hue=0.0, edge=0.0):
    """body in the two main colours, edge in the accent."""
    return s.colors.mix(np.broadcast_to(hue, np.shape(body))) * body[..., None] + s.colors.accent * np.asarray(edge)[..., None]


def beat(g, low=0.35, decay=0.4, **k):
    """A beat that never lets the shape vanish."""
    return low + (1 - low) * g.pulse(decay, **k)


# ── ceiling shapes ──────────────────────────────────────────────────────────────────────────
def halo(p, m, s, g):
    """One ring that breathes in and out over four bars, its two colours turning slowly."""
    size = 1.5 - 0.8 * np.cos(TAU * g.bar / 4)
    return paint(s, glow(p.r - size, 0.75) * 0.8, 0.5 + 0.5 * np.cos(p.th - TAU * g.bar / 8))


def eclipse(p, m, s, g):
    """A glowing disc; a dark one slides across it, so that a crescent waxes and wanes."""
    a = TAU * g.bar / 8 * g.dir
    x, z = 1.3 * np.cos(a), 1.9 * np.sin(a)
    shade = soft(np.hypot(p.x - x, p.z - z) - 1.7, 1.2)
    return paint(s, soft(2.5 - p.r, 1.6) * shade * 0.75, p.r / 2.5)


def suns(p, m, s, g):
    """Two suns opposite each other on one orbit. They swell in turn, one beat each."""
    calm = g.family == "calm"
    a, out = TAU * g.bar / (8 if calm else 4) * g.dir, 0
    for k in (0, 1):
        b = a + np.pi * k
        d = np.hypot(p.x - 1.0 * np.cos(b), p.z - 2.2 * np.sin(b))
        swell = 1.0 if calm else beat(g, 0.45, 0.6, every=2, at=k)
        out = out + paint(s, glow(d, 0.95 if calm else 0.8 + 0.4 * swell) * swell, k, 0 if calm else glow(d, 0.4) * swell * 0.6)
    return out


def galaxy(p, m, s, g):
    """A spiral with one wide arm that runs outward as it turns: once in eight bars when calm, else in two."""
    calm = g.family == "calm"
    wave = np.cos(p.th * g.dir + TAU * (p.r / 4.4 - g.bar * (0.125 if calm else 0.5)))
    if calm:
        return paint(s, (0.5 + 0.5 * wave) ** 3 * soft(3.2 - p.r, 2), p.r / 3) * 0.7
    return paint(s, np.clip(0.4 + 0.7 * wave, 0, 1) ** 2 * beat(g), p.r / 3.3, np.clip(wave - 0.8, 0, 1) * 2.5 * g.pulse(0.3))


def rings(p, m, s, g):
    """A ring leaves the centre on every beat (or every other) and is gone before the next; the colours alternate."""
    light, odd = train(p.r, g.bar * (2 if g.alt or g.fast else 4), 3.9, 1.2)
    return paint(s, light, odd, glow(light - 1, 0.15) * 0.2)


def radar(p, m, s, g):
    """An arm sweeps round once in four bars and leaves an afterglow."""
    a = TAU * g.bar / 4 * g.dir
    along, across = p.line(a)
    arm = glow(across, 0.42) * soft(along + 0.2)
    behind = ((a - p.th) * g.dir % TAU) / TAU
    trail = np.exp(-behind * 5) * soft(p.r - 0.35, 0.6) * (1 - glow(across, 0.4) * (behind > 0.7))
    return paint(s, np.maximum(trail * 0.8, arm) * beat(g, 0.5), np.clip(behind * 2.5, 0, 1), arm * beat(g, 0.3) * 0.8)


def cross(p, m, s, g):
    """A great cross: a quarter turn each bar that lands on the "one"; a bar of each colour."""
    a = np.pi / 2 * (step(g.bar * (2 if g.alt else 1), 0.75) * g.dir * (0.5 if g.alt else 1)) + np.pi / 4
    one, two = (np.abs(p.line(a + q)[1]) for q in (0, np.pi / 2))
    w = 0.38 + 0.3 * g.pulse(0.4)
    return paint(s, glow(one, w) * beat(g, every=2), 0) + paint(s, glow(two, w) * beat(g, every=2, at=1), 1, glow(p.r, 0.7) * g.pulse(0.3))


def tunnel(p, m, s, g):
    """Rectangles rush out of the centre and grow as they come nearer; or the other way round."""
    depth = np.log2(np.maximum(p.box, 0.3) / 3.6) / 1.5
    x = g.bar * (2 if g.alt else 4) * g.dir * 0.5 - depth
    e = x % 1 if g.dir > 0 else -x % 1
    odd = np.floor(x) % 2
    light = np.exp(-e * 3.5) * np.clip(np.minimum(e, 1 - e) / 0.2, 0, 1) * 1.5
    return paint(s, light * beat(g, 0.9), odd, np.clip(light - 0.75, 0, 1) * 1.6)


def horizon(p, m, s, g):
    """Half the room is lit, half is dark, and the line between them turns: a quarter a bar, then it rests."""
    a = np.pi / 2 * step(g.bar, 0.95 if g.alt else 0.5) * g.dir
    _, d = p.line(a)
    return paint(s, soft(d, 0.8) * beat(g, 0.4) * np.clip(1 - d / 5, 0, 1), np.clip(d / 3, 0, 1), glow(d, 0.38) * beat(g, 0.4) * 0.9)


def prism(p, m, s, g):
    """A big triangle, like the one above the booth. It points away from the centre and turns by one corner a
    bar, so that its tip goes round the room; it swells on the beat."""
    a = TAU / 3 * step(g.bar * (0.5 if g.alt else 1), 0.7) * g.dir
    x, z = p.x - 0.5 * np.cos(a), p.z - 0.9 * np.sin(a)
    d = np.hypot(x, z) * np.cos((np.arctan2(z, x) - a) % (TAU / 3) - np.pi / 3)
    size = 0.75 + 0.35 * g.pulse(0.5)
    return paint(s, soft(size - d, 0.7) * beat(g, 0.4), np.clip(p.r / 2.5, 0, 1), glow(size - d, 0.25) * g.pulse(0.4) * 0.6)


def collide(p, m, s, g):
    """Moons fall into the centre and meet on the "one"; a ring leaves from there."""
    u = g.bar % 1
    far, a = np.sin(np.pi * u) ** 0.8, np.pi * step(g.bar, 1) * 0.5 * g.dir
    out = 0
    for k in range(3 if g.alt else 2):
        b = a + TAU * k / (3 if g.alt else 2) + np.pi / 2
        d = np.hypot(p.x - 1.2 * far * np.cos(b), p.z - 2.7 * far * np.sin(b))
        out = out + paint(s, glow(d, 0.85) * beat(g, 0.6), k % 2, glow(d, 0.4) * 0.5)
    wave = glow(p.r - u * 4 * 2.2, 0.5) * np.exp(-u * 3)
    return out + paint(s, wave, 0.0, wave)


def kaleido(p, m, s, g):
    """Two lights wander over a quarter of the ceiling that is mirrored to the other three: they meet in the
    middle, split, and gather at the ends."""
    x, z = np.abs(p.x), np.abs(p.z)
    q = np.pi * g.bar / (1 if g.family == "drop" else 2)
    d1 = np.hypot(x - 1.5 * np.sin(q) ** 2, z - 3.0 * np.abs(np.cos(q)))
    d2 = np.hypot(x - 1.5 * np.cos(q) ** 2, z - 3.0 * np.abs(np.sin(q)))
    return (paint(s, glow(d1, 0.95) * beat(g, 0.15, 0.6, every=2), 0, glow(d1, 0.5) * g.pulse(0.3, every=2))
            + paint(s, glow(d2, 0.95) * beat(g, 0.15, 0.6, every=2, at=1), 1, glow(d2, 0.5) * g.pulse(0.3, every=2, at=1)))


# the build: the same thing every time, so that people learn what it means
def collapse(p, m, s, g):
    """Rings fall inward, ever faster, and a dark iris closes until only a white-hot point is left."""
    light, odd = train(REACH - p.r, g.gear, 3.0, 0.6 + 1.2 * g.rise)
    iris = soft(4.4 - 4.0 * g.rise ** 1.3 - p.r, 0.9)
    core = glow(p.r, 0.9) * g.rise ** 2 * beat(g, 0.3)
    return paint(s, light * iris * (0.55 + 0.45 * g.rise), odd) + (WHITE + s.colors.accent * 0.4) * core[..., None]


# drops: the whole room, always
def portal(p, m, s, g):
    """The first two bars. White, all of it. Then an opening tears outward in steps, a white flash each, with
    the new colour turning inside. In the second bar a shock wave on every beat, out of darkness."""
    b = m.since_drop
    if s.strobe:
        k, on = flicker(m)
        r = 0.5 + k % 8 * 0.48
        inside = 0.15 + 0.5 * soft(p.r * np.cos(p.th * 2 - TAU * g.bar), 1.2) * soft(r - p.r)
        x = paint(s, inside, p.r / REACH) + WHITE * (glow(p.r - r, 0.5) * on)[..., None]
    else:
        wave, _ = train(p.r, b, 4.2, 0.9)
        x = (paint(s, wave, int(b) % 2) + WHITE * (glow(wave - 1, 0.25) * 0.5)[..., None]) * beat(g, 0.12, 0.5)
    return x + WHITE * float(np.exp(-b / 0.3))


def turbine(p, m, s, g):
    """Two great blades that jump an eighth of a turn on every beat; on the snare the gaps answer."""
    a = np.pi / 4 * step(g.bar * 4, 0.6) * g.dir
    blade = soft(p.r * np.cos(2 * (p.th - a)) + 0.15, 1.0)
    return (paint(s, blade * beat(g, 0.2, 0.5), 0, glow(p.r, 0.9) * g.pulse(0.25) * 0.7)
            + paint(s, (1 - blade) * 0.8 * g.pulse(0.45, every=4, at=2), 1))


def vortex(p, m, s, g):
    """One arm of light spirals out at a turn a bar, with a white-hot crest."""
    wave = np.cos(p.th * g.dir + TAU * (p.r / 4.2 - g.bar))
    return (paint(s, np.clip(0.35 + 0.75 * wave, 0, 1) ** 2 * beat(g, 0.3, 0.5), 0, np.clip(wave - 0.7, 0, 1) * 2.5 * beat(g, 0.3))
            + paint(s, np.clip(-0.2 - wave, 0, 1) * 0.6 * g.pulse(0.4, every=2, at=1), 1))


def shock(p, m, s, g):
    """A shock wave a beat out of the dark. On the third, where the snare is, the whole room takes the other colour."""
    light, _ = train(p.r, g.bar * 4, 4.2, 1.0)
    snare = g.pulse(0.5, every=4, at=2)
    return paint(s, light * 0.9 * (1 - 0.7 * snare), 0, glow(light - 1, 0.2) * 0.8) + paint(s, np.full_like(p.r, 0.8 * snare), 1)


def slam(p, m, s, g):
    """Doors: the light closes to the middle strip by strip on one beat, and is thrown open on the next."""
    u = g.bar * 4 % 2
    size = 3.9 * (1 - ease(min(1, u))) if u < 1 else 3.9 * min(1.0, (u - 1) * 3)
    inside = soft(size + 0.4 - p.box, 0.9)
    return (paint(s, inside * (0.5 + 0.5 * g.pulse(0.5, every=2, at=1)), p.box / 4, glow(p.box - size - 0.2, 0.45) * 0.9)
            + paint(s, (1 - inside) * 0.16, 1))


CEILING = dict(calm=(eclipse, halo, suns, galaxy), build=(collapse,), drop=(turbine, shock, vortex, kaleido, slam),
               move=(rings, horizon, suns, tunnel, radar, prism, cross, galaxy, collide, kaleido))


# ── triangle: w runs round it from the tip, 0..1; half way is the middle of the booth edge ──
W = (TRI_RING - 2 / 3) % 1
D = 1 - np.abs(W * 2 - 1)                   # 0 at the tip .. 1 at the middle of the booth edge
SIDE = np.floor(W * 3).astype(int) % 3      # right of the tip, booth edge, left
ALONG = W * 3 % 1


def comets(w, at, n, tail):
    """n lights evenly spaced on the ring, the first at `at`, tails behind them (at runs up)."""
    e = ((at - w) * n) % 1
    return np.exp(-e / tail) * np.clip((1 - e) / 0.015, 0, 1)


def tri_halo(p, m, s, g):
    """Two colours chase each other round the triangle, once in eight bars."""
    v = 0.5 + 0.5 * np.cos(TAU * (W - g.bar / 8 * g.dir))
    return paint(s, 0.12 + 0.6 * v ** 3, W * 0 + 1 - v)


def tri_tide(p, m, s, g):
    """Light climbs from the tip to the booth and sinks back over four bars."""
    fill = 0.5 - 0.45 * np.cos(TAU * g.bar / 4)
    return paint(s, soft(fill - D, 0.25) * 0.5, D, glow(D - fill, 0.05) * 0.5)


def tri_lap(p, m, s, g):
    """One comet, a lap a bar: it passes the tip on the "one"."""
    n, w = (3, W) if g.alt else (1, W)
    c = comets(w if g.dir > 0 else 1 - w, g.bar / n, n, 0.3)
    return paint(s, c * 0.9 + 0.05 * g.pulse(), 1 - c, c ** 8)


def tri_split(p, m, s, g):
    """Born at the tip, split in two, meet at the booth on the third beat, which flashes; and back."""
    u = g.bar * 2 % 2
    at = ease(u) if u < 1 else 1 - ease(u - 1)
    trail = (np.clip(1 - np.abs(D - at) / 0.35, 0, 1) ** 2) * ((D < at + 0.01) if u < 1 else (D > at - 0.01))
    hit = glow(D - round(at), 0.3) * g.pulse(0.4, every=2)
    return paint(s, np.maximum(trail, hit), D, glow(D - at, 0.03) + hit * 0.5)


def tri_sides(p, m, s, g):
    """One side a beat, filling along the way; the fourth beat all three."""
    k = int(g.bar * 4) % 4
    u = g.bar * 4 % 1
    order = SIDE if g.dir > 0 else 2 - SIDE
    along = ALONG if g.dir > 0 else 1 - ALONG
    on = soft(min(1.0, u * 3) * 1.1 - along, 0.1) * (order == k) if k < 3 else np.full_like(W, 0.65)
    old = (order < k) * 0.35 if k < 3 else 0
    return paint(s, np.maximum(on * max(0.35, np.exp(-u * 1.2)), old), (order == 1) * 1.0, on * np.exp(-u * 5) * 0.6)


def tri_corners(p, m, s, g):
    """Light bursts from the corners along the sides and meets half way."""
    e = np.minimum(ALONG, 1 - ALONG) * 2          # 0 in a corner, 1 half way along a side
    u = g.bar * 2 % 1
    front = ease(min(1.0, u * 1.4))
    return paint(s, np.exp(-np.maximum(0, front - e) * 3) * (e < front + 0.02) * (1 - u) ** 0.7, (SIDE + int(g.bar)) % 3 / 2, glow(e - front, 0.06) * (1 - u))


def tri_window(p, m, s, g):
    """The ceiling's rings pass through the triangle on their way out."""
    light, odd = train(p.r, g.bar * 4, 3.9, 1.3)
    return paint(s, light, odd, glow(light - 1, 0.15))


def tri_wind(p, m, s, g):
    """Build: three comets go round ever faster, their tails grow until the ring is full; it drains to the tip."""
    c = comets(W, g.gear / 3, 3, 0.08 + 0.7 * g.rise ** 2)
    c = c * soft((1 - g.rise) * 8 - D, 0.25)
    return paint(s, c * (0.25 + 0.5 * g.rise), 1 - c) + (s.colors.accent * (1 - g.rise) + WHITE * g.rise) * (c ** 4)[:, None] * (0.3 + 0.5 * g.rise)


def tri_portal(p, m, s, g):
    """Drop, first two bars: white, then a side a flash; then the whole triangle on every beat, a gap racing round."""
    b = m.since_drop
    if s.strobe:
        k, on = flicker(m)
        x = paint(s, 0.3 * comets(W, g.bar * 2, 3, 0.4)) + WHITE * ((SIDE + k) % 3 == 0)[:, None] * on
    else:
        x = paint(s, beat(g, 0.1) * (1 - comets(W, g.bar, 1, 0.15)), int(b) % 2)
    return x + WHITE * float(np.exp(-b / 0.4))


def tri_spin(p, m, s, g):
    """Drop: three comets, each a side a beat, so one passes every corner on every beat."""
    c = comets(W if g.dir > 0 else 1 - W, g.bar * 4 / 3, 3, 0.25)
    return paint(s, c, 0, c ** 5) * beat(g, 0.5, 0.5) + paint(s, np.full_like(W, 0.5 * g.pulse(0.4, every=4, at=2)), 1)


def tri_gap(p, m, s, g):
    """Drop: the ring is full and three dark gaps run round it; they stretch until the beat fills them again."""
    u = g.bar * 4 % 1
    c = comets(W if g.dir > 0 else 1 - W, g.bar * 2 / 3, 3, 0.1 + 0.5 * u)
    return paint(s, (1 - c) * (1 - 0.35 * u), (SIDE + int(g.bar * 2)) % 3 == 0, glow(c - 0.5, 0.2) * 0.5)


def tri_gears(p, m, s, g):
    """Drop: two sets of comets against each other; they cross at the corners and half way."""
    a, b = comets(W, g.bar * 2 / 3, 3, 0.2), comets(1 - W, g.bar * 2 / 3, 3, 0.2)
    return paint(s, a, 0, a ** 8) + paint(s, b, 1, b ** 8)


def tri_slam(p, m, s, g):
    """Drop: all of it on the beat, one side in the other colour, and that side moves on."""
    odd = SIDE == int(g.bar * 4) % 3
    return paint(s, np.full_like(W, beat(g, 0.12, 0.35)), odd * 1.0, g.pulse(0.18) * np.where(odd, 1, 0.5))


TRIANGLE = dict(calm=(tri_halo, tri_tide), build=(tri_wind,), drop=(tri_spin, tri_slam, tri_gears, tri_gap),
                move=(tri_lap, tri_split, tri_sides, tri_window, tri_corners))


# ── heads ───────────────────────────────────────────────────────────────────────────────────
FAN = np.linspace(-1, 1, 8)                  # times degrees: beams spread to their own side ...
CROSS = -FAN                                 # ... or cross and reach the wall opposite
K8, K4 = np.arange(8), np.arange(4)


def walls(h, which, az, up):
    """Aim by direction, and by height within the band where a spot can be seen: above people's eyes, and
    below the rim of the ceiling tray, which stops flat beams. up is -1..1. Where the rim can't be cleared
    the spot becomes a bright streak that runs along it."""
    i = np.arange(HEADS)[which]
    h.az[i] = az
    flat = np.zeros(HEADS)
    way, at, wall = rays(h.az, flat)[i], HEAD_XYZ[i], np.linalg.norm(landing(h.az, flat)[i] - HEAD_XYZ[i], axis=1)
    with np.errstate(divide="ignore"):
        side = (np.where(way[:, 0] > 0, 1.66, -1.66) - at[:, 0]) / way[:, 0]
        end = (np.where(way[:, 2] > 0, 8.6, 0.95) - at[:, 2]) / way[:, 2]
    rim = np.minimum(np.abs(side), np.abs(end))
    top, low = np.arctan2(at[:, 1] - 2.45, rim), np.arctan2(at[:, 1] - np.where(i < 8, 2.05, 2.3), wall)
    h.dip[i] = np.degrees(np.where(top < low, low + (top - low) * (1 + np.asarray(up)) / 2, low))


def front(h, x, up=0.0):
    """The middle heads' spots at these places along the wall behind the booth, metres from the middle."""
    walls(h, MID, np.degrees(np.arctan2(np.asarray(x) - HEAD_XYZ[MID, 0], 6.0)), up)


def loop(h, turn, wide=62.0, spread=1.0, flip=None):
    """The eight booth spots on one flat ring that turns on the walls."""
    a = TAU * (turn + K8 / 8 * spread) * (1 if flip is None else flip)
    walls(h, BOOTH, wide * np.sin(a), np.cos(a))
    return np.cos(a)


def beacon(h, g, bars=2):
    """The middle heads as a cross of lighthouse beams, level, all round the room. Each does its quarter and
    slips back to the start in the dark, so the cross seems to turn for ever."""
    u = g.bar / bars % 1
    walls(h, MID, 90 * K4 + (90 * min(1.0, u / 0.88) - 45) * g.dir, 0.2)
    return float(np.clip((0.88 - u) / 0.06, 0, 1) * np.clip(u / 0.05, 0, 1))


def hd_moons(h, m, s, g):
    """Calm: two pairs of spots on one slow orbit."""
    c = loop(h, g.bar / 16 * g.dir, 55)
    h.dim[BOOTH] = np.where(K8 % 4 == 0, 0.55 + 0.25 * c, 0)
    front(h, [2.3, 0.8, -0.8, -2.3])
    h.dim[MID] = 0.3 * (0.5 - 0.5 * np.cos(TAU * (g.bar / 4 + np.array([0, 0.5, 0.5, 0]))))


def hd_ring(h, m, s, g):
    """All eight on the ring, a turn in eight bars, the lit ones going round against it."""
    loop(h, g.bar / 8 * g.dir)
    h.dim[BOOTH] = comets(K8 / 8, (g.bar / 2 * g.dir) % 1, 2, 0.4) * beat(g, 0.5)
    h.dim[MID] = beacon(h, g, 4) * 0.8


def hd_clock(h, m, s, g):
    """Heads stand still, light goes round: one pair a beat, a lap a bar. The middle answers on the off beat."""
    walls(h, BOOTH, CROSS * 64, np.where(K8 % 2, 0.6, -0.6))
    pair = np.minimum(K8, 7 - K8) if g.dir > 0 else np.abs(K8 - 3.5).astype(int)
    h.dim[BOOTH] = (pair == int(g.bar * 4) % 4) * g.pulse(0.6)
    front(h, [2.4, 0.9, -0.9, -2.4])
    h.dim[MID] = g.pulse(0.3, every=2, at=1) * 0.9
    h.gobo[8:] = ["star"] * 4


def hd_iris(h, m, s, g):
    """The fan opens over a bar and closes over the next."""
    wide = 8 + 58 * (0.5 - 0.5 * np.cos(np.pi * g.bar))
    walls(h, BOOTH, CROSS * wide, 1 - 2 * np.abs(FAN))
    h.dim[BOOTH] = beat(g, 0.25, 0.5)
    front(h, np.linspace(1, -1, 4) * (2.7 - wide * 0.035))
    h.dim[MID] = beat(g, 0.1, 0.4, every=2, at=1)


def hd_floor(h, m, s, g):
    """The middle heads look down: a wheel of four white spots turns on the floor among the people. Each keeps
    to its own quarter and slips back in the dark. The booth heads mark the beat, a pair at a time."""
    u = g.bar / 2 % 1
    a = np.radians(np.array([0, 90, -90, 180]) + (90 * min(1.0, u / 0.88) - 45) * g.dir)
    h.aim(MID, np.stack([0.2 + 1.05 * np.cos(a), 0 * a, 5.78 + 1.05 * np.sin(a)], 1))
    h.dim[MID] = float(np.clip((0.88 - u) / 0.06, 0, 1)) * beat(g, 0.6)
    h.paint(MID, "white")
    walls(h, BOOTH, CROSS * 66, 0)
    h.dim[BOOTH] = np.where(np.minimum(K8, 7 - K8) == int(g.bar) % 4, 1, 0) * g.pulse(0.7, every=2, at=1)
    return 40.0


def hd_gather(h, m, s, g):
    """Build: the ring turns and shrinks to one point on the back wall."""
    near = 1 - 0.95 * g.rise
    loop(h, g.bar / 4 * g.dir, 62 * near)
    h.dim[BOOTH] = beat(g, 0.15, 0.4) * (0.15 + 0.85 * g.rise)
    front(h, np.linspace(2.7, -2.7, 4) * near)
    h.dim[MID] = g.pulse(0.4) * g.rise


def hd_burst(h, m, s, g):
    """The drop: from the point they gathered in, all of them fly out, white and flashing; then the ring turns fast."""
    b = m.since_drop
    wide = min(1.0, b / 1.0) if b < 4 else 1.0
    walls(h, BOOTH, FAN * 68 * ease(wide), 0.5 * np.cos(TAU * FAN))
    front(h, np.linspace(2.7, -2.7, 4) * ease(wide))
    h.dim[:] = 1 if s.strobe else beat(g, 0.15, 0.4)
    if s.strobe:
        h.color[:] = ["white"] * HEADS
    return 90.0


def hd_wheel(h, m, s, g):
    """Drop: the ring at a turn in two bars, a lighthouse cross in the middle."""
    loop(h, g.bar / 2 * g.dir, 60)
    h.dim[BOOTH] = beat(g, 0.12, 0.45)
    h.dim[MID] = beacon(h, g, 2) * beat(g, 0.2, 0.5, every=2)
    return 25.0


def hd_scissors(h, m, s, g):
    """Drop: two rings against each other, even heads and odd."""
    flip = np.where(K8 % 2, 1, -1)
    loop(h, g.bar / 4 * g.dir, 64, flip=flip)
    h.dim[BOOTH] = np.where((K8 + int(g.bar * 4)) % 2, 1, 0.15) * g.pulse(0.7)
    front(h, [2.5, 0.9, -0.9, -2.5])
    h.prism[8:], h.spin[8:] = True, 0.6
    h.dim[MID] = g.pulse(0.5, every=2, at=1)
    return 20.0


def hd_stab(h, m, s, g):
    """Drop: no movement you can see: a new still picture on every other beat, moved to in the dark."""
    k = int(g.bar * 2)
    walls(h, BOOTH, FAN * (68, -62, 30, -20)[k % 4], (-1) ** k * np.cos(TAU * FAN))
    front(h, np.linspace(1, -1, 4) * (2.7, 1.2, -2.7, 2.0)[k % 4])
    u = g.bar * 2 % 1
    h.dim[:] = np.exp(-u * 1.6) * (u < 0.75)


def hd_blade(h, m, s, g):
    """Drop: all eight beams side by side, one blade that swings across the room in a bar and back in the next."""
    walls(h, BOOTH, 58 * np.cos(np.pi * g.bar) * g.dir + FAN * 6, 0.3)
    h.dim[BOOTH] = beat(g, 0.3, 0.5)
    front(h, 2.6 * np.cos(np.pi * g.bar + K4 * np.pi / 4))
    h.dim[MID] = g.pulse(0.6, every=2, at=1)
    return 25.0


HEAD = dict(calm=(hd_moons,), build=(hd_gather,), drop=(hd_wheel, hd_stab, hd_scissors, hd_blade),
            move=(hd_ring, hd_floor, hd_clock, hd_iris))


# ── who plays when ──────────────────────────────────────────────────────────────────────────
def flicker(m):
    """A flash number since the drop and its light: as many to a beat as fit under ten a second."""
    n = max(1, int(9.6 * 60 / m.bpm))
    x = m.bar * 4 * n
    return int(x), float(x % 1 < 0.45)


class Clock:
    """The bars and beats that shapes run on. Nothing big may jump: when the music's bar line is moved this
    one gently catches up or waits. While no beat is known it drifts at half speed, and the kicks give the pulse."""

    def __init__(self):
        self.bar = self.gear = self.rise = self.kick = self.far = self.beats = 0.0
        self.known, self.since, self.heard, self.drops, self.m = False, 9.0, 9.0, 0, None

    def read(self, m, s):
        self.m, self.beats = m, m.dt * m.bpm / 60
        self.known = m.lock > (0.2 if self.known else 0.7)
        self.fast = m.bpm > 165                                   # then every beat would be a strobe: go in halves
        step = self.beats / 4
        behind = (m.bar - self.bar - step + 0.5) % 1 - 0.5        # which bar it is doesn't matter, so go the short way
        if m.drops != self.drops or not self.bar:
            self.bar, self.drops = m.bar, m.drops
        else:
            self.bar += step + max(-0.3 * step, min(0.2 * step, behind)) if self.known else step / 2
        # How far into a build: by the known distance to the drop if there is one, else by its tension.
        self.far = max(self.far, min(32.0, m.to_drop)) if s.mood == "build" and m.to_drop < 1e3 else 0.0
        near = 1 - m.to_drop / self.far if self.far else s.tension * min(1.0, 0.3 + s.since / 16)
        self.rise = min(1.0, max(0.0, near)) if s.mood == "build" else 0.0
        self.gear += self.beats * (0.5 if self.rise < 0.4 else 1.0 if self.rise < 0.75 else 2.0)      # rings per beat
        self.since += m.dt
        new, self.heard = m.since["kick"] < self.heard, m.since["kick"]
        if new and self.since > 0.4:                              # a roll of kicks is not a strobe
            self.since, self.kick = 0.0, m.strength["kick"]

    def pulse(self, decay=0.35, every=1.0, at=0.0):
        """As Music.pulse, but either the beat or the kicks: a mixture of both would flash twice a beat."""
        if self.fast and every == 1:
            every = 2
        if self.known:
            return float(np.exp(-((self.m.bar * 4 - at) % every) / decay))
        return float(self.kick * np.exp(-self.since * self.m.bpm / 60 / decay))


class Take:
    """One pattern being played: what it needs to know besides the music."""
    bar, gear, rise, fast = (property(lambda self, k=k: getattr(self.clock, k)) for k in ("bar", "gear", "rise", "fast"))

    def __init__(self, f, family, n, size, clock):
        self.f, self.family, self.clock, self.pulse, self.age = f, family, clock, clock.pulse, 0.0
        self.alt = n // size % 2                                  # every other time round, the variant
        self.dir = 1 if (n + n // size) % 2 == 0 else -1


class Deck:
    """Chooses patterns for a surface. In each mood it goes through a list in order: no two in a row are alike."""

    def __init__(self, plan, first=None):
        self.plan, self.first = plan, first                       # first: plays the opening two bars of a drop
        self.count = dict.fromkeys(plan, 0)
        self.now = self.old = None
        self.turn, self.drops, self.clock = None, 0, Clock()

    def _next(self, family, m, s):
        if family == "drop" and self.first and m.since_drop < 7.5:
            take = Take(self.first, family, 0, 1, self.clock)
        else:
            n = self.count[family]
            self.count[family] += 1
            take = Take(self.plan[family][n % len(self.plan[family])], family, n, len(self.plan[family]), self.clock)
        self.old, self.now, self.turn = self.now, take, s.turn

    def read(self, m, s):
        """Moves on; afterwards .now and .old are the takes to draw and .open is 0..1, how far .now has opened."""
        family = FAMILY[s.mood]
        self.clock.read(m, s)
        fresh, self.drops = m.drops != self.drops, m.drops
        n = self.now
        if n:
            n.age += self.clock.beats
        portal = n and n.f is self.first
        due = n and n.age >= HOLD[family] - 0.05 and self.clock.pulse(0.1) > 0.6
        if not n or fresh or n.family != family or (s.turn != self.turn and not portal and family != "build") or (portal and m.since_drop >= 8) or due:
            self._next(family, m, s)
        after = self.old.family if self.old else None             # inside a drop, and right after one, cut on the beat
        wait = 0 if after == family == "drop" else 0.5 if after == "drop" and family != "calm" else OPEN[family]
        self.open = min(1.0, self.now.age / wait) if wait and self.old else 1.0
        return self.open


class Surface:
    points = plan = first = None
    rim = 0.3
    gain = dict(calm=1.2, move=1.3, build=1.0, drop=1.25)

    def __init__(self):
        self.deck = Deck(self.plan, self.first)

    def draw(self, m, s):
        d, p = self.deck, self.points
        u = d.read(m, s)
        x = d.now.f(p, m, s, d.now) * self.gain[d.now.family]
        if u < 1:                                                 # it opens from the centre, with a bright rim
            r = u * (REACH + 0.8) - 0.4
            inside = soft(r - p.r, 0.8)[..., None]
            x = x * inside + d.old.f(p, m, s, d.old) * self.gain[d.old.family] * (1 - inside)
            if d.now.family != "calm":
                x = x + s.colors.accent * (glow(r - p.r, 0.35) * self.rim)[..., None]
        if s.strobe and d.now.f is not self.first:                # the last beat of a phrase: it all snaps shut
            k, on = flicker(m)
            x = x * 0.35 + WHITE * (glow(p.r - 3.2 + k % 4, 0.6) * on)[..., None]
        return x * s.level


class Ceiling(Surface):
    points, plan, first = Points(X, Z), CEILING, staticmethod(portal)


class Triangle(Surface):
    points, plan, first = Points(TRI_X, TRI_XYZ[:, 2]), TRIANGLE, staticmethod(tri_portal)
    rim = 0.15                                                    # so near the eye a bright one is a flash


class Screen(Surface):
    """A slit through the very shape that turns over the crowd, on the same beat, drawn as a map: lines of equal light."""
    points = Points(HUB[0] - S.full(S.X) * 3.5 / 256, HUB[1] - S.full(S.Y) * 1.5 / 32)
    plan, first, card = CEILING, staticmethod(portal), None
    STEPS = 4

    def draw(self, m, s):
        light = super().draw(m, s)
        if self.card and s.mood != "drop":
            return self.name(self.card, m, s)
        peak = np.clip(np.maximum(np.maximum(light[..., 0], light[..., 1]), light[..., 2]), 0, 1)
        x = np.sqrt(peak) * self.STEPS - 0.4
        slope = np.maximum(np.maximum(np.abs(np.gradient(x, axis=1)), np.abs(np.gradient(x, axis=0))), 0.012)
        k = np.round(x)
        line = np.clip(1.9 - np.abs(x - k) / slope, 0, 1) * (k >= 0) * np.minimum(1, 0.3 + k / self.STEPS)
        core = np.clip((x - self.STEPS + 1.2) / slope, 0, 1)                   # the hottest part is solid, the darker the larger it is
        core *= 0.55 * min(1.0, 0.2 / max(1e-3, float(core.mean()))) if s.mood != "drop" or m.since_drop > 0.6 else 1.0
        return light * (np.maximum(line, core) / np.maximum(peak, 0.02))[..., None]

    @staticmethod
    def name(card, m, s):
        """The letters come in on an orbit of their own and line up."""
        b, lines = (card.beat, S.set_name(card.title, 46)) if card.beat < 14 else (card.beat - 14, card.artist and S.set_name(card.artist, 28))
        if not lines:
            return S.dark()
        end = 13 if card.beat < 14 else 9
        out = S.dark()
        for text, h, w, y in lines:
            def fly(l, n):
                u = S.snap((b - 0.12 * l.i) / 3.5, 3) - float(S.ease(b, end - 2.5 + 0.06 * l.i, end))
                a = (1 - u) * 2.6 * (1 if l.i % 2 else -1)
                return S.Move(dy=np.sin(a) * 60, sx=max(0.0, np.cos(a)), sy=1.0) if np.cos(a) > 0.03 and b > 0.12 * l.i else None
            d = S.letters(text, h, 0, y, w, each=fly)
            out = out + S.ramp(S.fill(d) * (0.6 + 0.4 * np.cos(TAU * (S.X / 512 - b / 8))), (0, 0, 0), s.colors.main, s.colors.accent) * 0.8
        return out


class Movers:
    def __init__(self):
        self.deck = Deck(HEAD, hd_burst)
        self.az, self.dip = np.zeros(HEADS), np.zeros(HEADS)

    def draw(self, m, s, h):
        d = self.deck
        d.read(m, s)
        h.paint(BOOTH, s.colors.heads[0])
        c = s.colors.heads[1]
        h.paint(MID, "blue" if c == "magenta" else c)             # their wheel has no magenta
        off = d.now.f(h, m, s, d.now) or 8.0
        h.az[BOOTH] = np.clip(h.az[BOOTH], -AZ_MAX, AZ_MAX)
        # Follow in thought where the heads really are, and keep them dark until they have arrived.
        self.az += np.clip((h.az - self.az + 180) % 360 - 180, -185 * m.dt, 185 * m.dt)
        tilt = np.where(np.arange(HEADS) < 8, 12, 90) * m.dt
        self.dip += np.clip(h.dip - self.dip, -tilt, tilt)
        lost = np.maximum(np.abs((h.az - self.az + 180) % 360 - 180), np.abs(h.dip - self.dip) * 2)
        h.dim *= np.clip(1.5 - lost / off, 0, 1) * min(1.0, 0.35 + 0.8 * s.level)
        if s.strobe:
            h.strobe[:] = 0.4
