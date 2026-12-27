"""Tide: the room is under water, and the music is the weather.

A calm passage is deep water with one slow crest. A groove sends waves over people's heads that
stand above them ON the beat. A build is an undertow: the sea is pulled back to the booth until
the floor is dark, and the drop is that wave breaking, from the booth over everybody to the back
wall. After it: a storm. The triangle is what one sees from a beach, horizon, moon and lightning;
the heads are searchlights along the walls and reflections above the booth.

Every pattern is a small function of (m, s). Time is counted in beats from the bar line, `q`,
so whatever is written as "at a whole q" happens on a beat.
"""
import numpy as np

from .. import screen as S
from ..colors import WHITE
from ..room import BOOTH, HEADS, LEDS, MID, STRIPS, TRI, TRI_RING, TRI_SIDE, TRI_TIP, TRI_X, U, V, X

NAME = "Tide"
ABOUT = "Waves roll over the crowd on the beat, the sea draws back before the drop, and the drop is the wave breaking into a storm."

TAU = 2 * np.pi
R = V * (STRIPS - 1)                               # rows from the booth: 0..7
CHANCE = np.random.default_rng(7).random((997, 8), np.float32)      # by beat number, so a song looks the same twice
_rng = np.random.default_rng(11)
TRI_SPARK = _rng.random((2, TRI), np.float32)
SPARK, SPARK_T = (_rng.random((2, STRIPS, LEDS), np.float32) for _ in range(2))
FROM_TIP = np.minimum((TRI_RING - 2 / 3) % 1, (2 / 3 - TRI_RING) % 1) * 2      # 0 at the tip .. 1 in the middle of the booth edge


# ── water ─────────────────────────────────────────────────────────────────────────────────

def glide(q, hang=0.75):
    """Time that lingers on every beat and hurries between them: a crest moved by it stands
    still over a row on the beat, yet never stops looking like water."""
    return q - hang * np.sin(TAU * q) / TAU


def wash(d, front=0.7, back=1.6):
    """A wave seen from the side: d is how far the crest is past this place. Steep in front,
    a long tail behind: that is what makes eight rows read as a direction."""
    return np.where(d > 0, np.exp(-np.maximum(d, 0) / back), np.exp(-(d / front) ** 2))


def every(d, length, ahead=1.5):
    """The same distance for a train of waves, `length` apart."""
    return (d + ahead) % length - ahead


def bump(d, w):
    return np.exp(-(d / w) ** 2)


def step(x, a=0.0, b=1.0):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def foam(q, much=0.4):
    """Flecks along the strips, each living its own beat. Multiply it with a crest."""
    return np.maximum(0, np.sin(TAU * (SPARK[0] + q * (0.25 + np.round(SPARK_T[0] * 3) / 4)))) ** (2 / max(much, 0.05))


def net(q):
    """Sunlight on the bottom of a pool: bright seams that wander."""
    a = X * 2.1 + 0.9 * np.sin(R * 1.3 + q * 0.13 * TAU / 4) + q * 0.07
    b = X * 1.3 - 1.1 * np.sin(R * 0.9 - q * 0.09 * TAU / 4) - q * 0.05
    return (1 - np.abs(np.sin(a + np.sin(b * 1.7)))) ** 3 + 0.7 * (1 - np.abs(np.sin(b * 1.9 + R))) ** 4


def dye(s, light, shade, white=None, tint=None):
    """Light (8,200) in the colours between main and second, plus foam in the accent. The way
    from one colour to the other is short: half green and half purple is grey."""
    out = s.colors.mix(step(shade, 0.2, 0.8)) * light[..., None]
    if white is not None:
        out = out + (s.colors.accent if tint is None else tint) * white[..., None]
    return out


def quick(m):
    """What "every beat" means while waves speed up: no more than two and a half pulses a second."""
    return 1 if m.bpm < 150 else 2


def flicker(m, q):
    """On and off for a strobe, in time, and never above ten a second."""
    n = 4 if m.bpm <= 148 else 3 if m.bpm <= 195 else 2
    return float((q * n) % 1 < 0.45)


def pull(m, s, ago=0.0):
    """0..1: how far the sea has drawn back. The conductor's tension jumps up as soon as a build is
    heard; this takes the whole build for it, and is through a bar before a drop that is known."""
    if m.to_drop < 64:
        return min(1.0, max(0.0, s.since - ago) / max(1.0, s.since + m.to_drop - 4))
    return s.tension * min(1.0, 0.3 + max(0.0, s.since - ago) / 32)


def chance(q, k=0):
    return CHANCE[int(q) * 7 % 997, k]


class Reel:
    """Hands out patterns: the next one at every turn, faded in, at a drop at once."""
    BOOK = dict(rest="calm", calm="calm", groove="flow", peak="flow", build="build", drop="drop")

    def __init__(self, first=0, **books):
        self.books, self.at = books, dict.fromkeys(books, first - 1)
        self.turn, self.kind, self.now, self.old, self.age = None, None, None, None, 99.0

    def read(self, m, s):
        """[(pattern, weight)], newest first."""
        kind = self.BOOK[s.mood]
        self.age += m.dt * m.bpm / 60
        if kind != self.kind or s.turn != self.turn:
            self.at[kind] += 1
            book = self.books[kind]
            if kind == "drop" and 100 < m.bpm < 132:                # house: from the other end, where every beat hits
                book = book[::-1]
            self.old, self.now = self.now, book[self.at[kind] % len(book)]
            self.age = 99.0 if kind == "drop" and s.since < 1 or self.old is None else 0.0
            self.kind, self.turn = kind, s.turn
        w = step(self.age, 0, 2)
        return [(self.now, w)] + ([(self.old, 1 - w)] if w < 1 and self.old is not self.now else [])


# ── ceiling: grooves ──────────────────────────────────────────────────────────────────────

def roller(m, s, q):
    """One long wave a bar, from the booth to the back wall, above row 0, 2, 4, 6 on the beats.
    In the second half of the phrase a fainter one comes back from the wall."""
    p, bow = 2 * glide(q), 0.9 * U ** 2
    d = every(p - R - bow, 8)
    light = wash(d) * (0.55 + 0.45 * m.pulse(0.5))
    if s.turned > 16:
        light = light + 0.35 * wash(every(p - (7 - R) - bow, 8), 0.6, 0.8) * step(s.turned, 16, 20)
    return dye(s, light * 0.8, step(d, 0, 4.5), wash(d, 0.35, 0.3) * foam(q) * m.pulse(0.8))


def river(m, s, q):
    """A bright river winds from the booth to the back and swings from side to side on the beat."""
    out = 0
    for sign in (1, -1) if s.turned > 16 else (1,):
        d = U - sign * 0.66 * np.sin(TAU * (R * 0.105 - glide(q) / 4))
        k = 1 if sign > 0 else 0.6 * step(s.turned, 16, 20)
        light = bump(d, 0.2 + 0.14 * m.pulse(0.4)) * (0.55 + 0.6 * m.pulse(0.5))
        out = out + k * dye(s, light * 0.95, np.full_like(U, 0.0 if sign > 0 else 1.0), bump(d, 0.045) * (0.3 + 0.7 * m.pulse(0.5)))
    return out + s.colors.second * (0.035 * step(np.abs(U), 0.2, 1))[..., None]


def ripples(m, s, q):
    """A drop falls into black water on every beat; its ring runs out over the ceiling."""
    light, white = np.zeros_like(U), np.zeros_like(U)
    for j in range(5):
        b = np.floor(q) - j
        age, back = q - b, b % 2
        z, x = 0.5 + 6 * chance(b), (chance(b, 1) * 1.6 - 0.8) * (1 if b % 4 < 2 else -1)
        r = np.hypot((R - z) * 0.94, X - x)
        light += (0.55 + 0.45 * back) * bump(r - 1.7 * age ** 0.85, 0.22 + 0.1 * age) * np.exp(-age / 1.5)
        white += (0.4 + 0.6 * back) * bump(r, 0.42) * np.exp(-age / 0.3)
    return dye(s, light * 0.9, 0.5 + 0.5 * np.sin(R * 0.7 + q * TAU / 32), white)


def ebb(m, s, q):
    """The other way and twice as fast: short waves run to the booth and reach it on 1 and 3."""
    p = 4 * glide(q, 0.5)
    d = every(p - (7 - R) + 1 - 0.8 * U ** 2, 8)
    strong = 1.0 if (q - 0.5) % 4 < 2 or s.turned > 16 else 0.55
    light = wash(d, 0.5, 1.1) * strong
    return dye(s, light * 0.85, 1 - step(d, 0, 3), wash(d, 0.4, 0.25) * (0.15 + foam(q, 0.7)) * 0.7 * strong)


def wake(m, s, q):
    """The wake of a ship that has just left the booth: arrowheads down the room, one every other beat."""
    p = glide(q) / 2
    a, b = (np.abs((R * 0.2 + side * U * 0.62 - p + 0.5) % 1 - 0.5) for side in (1, -1))
    a, b = bump(a, 0.1) * step(U, -0.75, 0.15), bump(b, 0.1) * step(-U, -0.75, 0.15)
    beat = 0.5 + 0.5 * m.pulse(0.45)
    return s.colors.main * (a * beat)[..., None] + s.colors.mix(0.55) * (b * beat)[..., None] + s.colors.accent * (a * b * m.pulse(0.6))[..., None]


def currents(m, s, q):
    """Every strip flows along itself, its neighbour the other way; all of them pass the middle on the one."""
    way = np.where(R % 2 < 1, 1.0, -1.0)
    lag = np.where(R % 4 < 2, 0.0, 0.5) if s.turned > 16 else 0.0
    d = every(glide(q) / 4 * 2.6 + lag * 2.6 - way * U, 2.6, 0.4)
    light = wash(d, 0.09, 0.5) * (0.6 + 0.4 * m.pulse(0.4))
    return dye(s, light * 0.9, (way + 1) / 2 * 0.9, wash(d, 0.03, 0.05) * (0.5 + 0.5 * m.pulse(0.5)))


def glitter(m, s, q):
    """Phosphorescence: black water, thousands of sparks, and a glow under them that moves with the kick."""
    b = np.floor(q)
    glow = sum(np.exp(-(q - b + j) / 0.55) * bump(np.hypot((R - 1.2 - 4.6 * ((b - j) * 3 % 4) / 3) / 1.5, U - (0.55 if (b - j) % 2 else -0.55)), 0.75) for j in (0, 1))
    spark = 0.7 * foam(q, 0.07) * (0.25 + 0.5 * m.pulse(0.6, 2, 1) + 0.6 * m.high)
    return dye(s, glow * 0.8, V * 0.8, spark, 0.5 * (s.colors.accent + s.colors.main))


def shore(m, s, q):
    """Water runs up the ceiling from one wall, highest on the 3, and drains; next bar from the other wall."""
    side = 1 if q % 8 < 4 else -1
    t = np.clip(glide(q) % 4 - 0.1 * np.abs(R - 3.5), 0, 4)
    line = 1.05 - 1.75 * np.sin(np.pi * t / 4) ** 0.8 + 0.07 * np.sin(R * 2.1 + q)
    d = U * side - line                                      # inside the water when positive
    light = step(d, -0.02, 0.06) * (0.2 + 0.8 * step(d, 0.9, 0)) * (0.6 + 0.4 * m.pulse(0.5))
    return dye(s, light * 0.6, step(d, 0, 1.4), bump(d, 0.045) * (0.45 + 0.55 * m.pulse(0.5)) * (t > 0.05))


# ── ceiling: calm, build ──────────────────────────────────────────────────────────────────

def deep(m, s, q):
    """The bottom of a pool, and once in two bars the shadow of a swell passes over it."""
    swell = 0.35 + 0.65 * (0.5 + 0.5 * np.cos(TAU * (q / 8 - V * 0.8)))
    return dye(s, net(q) * swell * (0.8 + 0.35 * m.pulse(0.6)) * 0.55, 0.5 + 0.5 * np.sin(V * 3 - q * TAU / 48))


def moonlit(m, s, q):
    """One line of moonlight crosses the room in four bars and comes back; around it almost nothing."""
    p = 3.5 - 3.9 * np.cos(TAU * q / 32)
    d = R - p - 0.5 * np.sin(U * 2.2 + q * TAU / 16)
    cloud = 0.5 + 0.5 * np.sin(U * 2 + V * 3 - q * TAU / 32)
    return dye(s, 0.09 * cloud + 0.5 * bump(d, 1.2) * (0.75 + 0.25 * m.pulse(0.7)), cloud, 0.5 * bump(d, 0.55) * bump(U, 0.75) * net(q))


def undertow(m, s, q):
    """The sea is pulled back to the booth. Waves run home faster and faster, each leaves less water
    behind, and in the end there is one bright line over the booth and nothing over the crowd."""
    far = pull(m, s)
    left = 7.6 * (1 - far ** 1.5) + 0.35
    then = pull(m, s, q % 4)                                  # the pace changes only on a one
    beats = 4 if then < 0.25 else 2 if then < 0.6 else quick(m)
    d = every(8 / beats * glide(q, 0.4) - (7 - R) + 1, 8)
    here = step(left + 0.7 - R, 0, 1.4) * step(1.25 - 0.85 * far + 0.1 - np.abs(U), -0.1, 0.15)
    light = here * (0.12 + wash(d, 0.7, 1.5)) * (0.6 + 0.6 * far)
    return dye(s, light, 1 - step(d, 0, 3), here * wash(d, 0.5, 0.5) * (0.2 + 0.8 * far) * (0.3 + foam(q, 0.8)))


# ── ceiling: drops ────────────────────────────────────────────────────────────────────────

def breaker(m, s, q):
    """Two bars, the same at every drop so that people learn to wait for them. The wave breaks from
    booth to back, white, and boils while strobing is allowed; what is left runs back to the booth
    and is thrown forward again on the third beat of the second bar."""
    a = m.since_drop
    if a < 4:
        d = a / 0.4 * 8 - R - 0.6 * U ** 2                       # over everybody in 0.4 beats
        body = step(d, -0.4, 0.4)
        age = np.maximum(0, a - R * 0.05)
        torn = (R + 2 * np.floor(a * 4)) % 4 < 2                  # pairs of strips take turns
        boil = np.maximum(np.exp(-age / 0.4), (a > 0.9) * flicker(m, a) * torn * np.exp(-a / 5))
        return dye(s, body * (0.1 + 0.8 * np.exp(-(a % 1) / 0.35)), np.zeros_like(U), body * boil, WHITE)
    if a < 6:
        d = every((a - 4) / 2 * 8 - (7 - R), 16, 4)
        return dye(s, wash(d, 0.8, 1.6), 1 - step(d, 0, 3), wash(d, 0.4, 0.4) * 0.8)
    age = (a - 6) - R * 0.07
    return dye(s, (age > 0) * np.exp(-np.maximum(age, 0) / 0.8), step(age, 0, 1.2), (age > 0) * np.exp(-np.maximum(age, 0) / 0.18), WHITE * 0.8)


def surge(m, s, q):
    """Walls of water: on 1 one slams from booth to back, on 3 one from the back in the other colour."""
    t, home = q % 2, (q % 4) >= 2
    age = t - 0.085 * ((7 - R) if home else R) - 0.12 * U ** 2
    on, a = age > 0, np.maximum(age, 0)
    chop = 0.75 + 0.5 * m.bass * np.sin(X * 5 + R * 2 + q * TAU)
    return dye(s, on * (np.exp(-a / 0.75) + 0.08) * chop, np.full_like(U, float(home)), on * np.exp(-a / 0.1) * (0.9 if home else 0.7))


def collision(m, s, q):
    """Two waves from both ends meet in the middle on the beat, and it bursts there."""
    t = q % 2
    c = np.abs(R - 3.5)
    burst = np.hypot(c / 3.5, U * 0.7)
    d = burst - 1.5 * t ** 0.7
    out = (bump(d, 0.22) + 0.6 * bump(burst, 0.5) * np.exp(-t / 0.3)) * np.exp(-t / 0.7)
    come = bump(c - 3.9 * (1 - step(t, 0.9, 2)), 0.75) * step(t, 0.9, 1.4)
    light = np.maximum(np.maximum(out, 0.85 * come), 0.4 * np.exp(-t / 0.8))
    return dye(s, light, np.where(t < 1, step(burst, 0.2, 1), 1.0), bump(burst, 0.45) * np.exp(-t / 0.16) + 0.5 * come * foam(q, 0.6))


def squall(m, s, q):
    """Rain driven across the ceiling, turning with the bar; lightning over two strips on the 3."""
    way = 1 if q % 8 < 4 else -1
    d = every(3 * q - R * 0.55 + way * U * 2.2, 3, 0.25)
    light = wash(d, 0.12, 0.8) * (0.4 + 0.75 * m.pulse(0.5))
    t, b = (q - 2) % 4, np.floor((q - 2) / 4)
    bolt = np.isin(R.round(), [int(chance(b, 2) * 4), 4 + int(chance(b, 3) * 4)]) * np.exp(-t / 0.35) * (0.4 + 0.6 * step(np.sin(X * 9 + 7 * chance(b, 4)), -0.6, 0.2))
    return dye(s, light * 0.9 * (1 - 0.7 * np.exp(-t / 0.4)), np.full_like(U, float(way < 0)), bolt, 0.5 * WHITE + 0.5 * s.colors.accent)


def mountains(m, s, q):
    """A heavy sea from above: every strip swells from its middle, as wide as the bass is loud,
    and the swell travels down the room."""
    lift = 0.5 + 0.5 * np.cos(TAU * (glide(q, 0.9) / 2 - R / 5.5))
    wide = lift ** 1.3 * (0.6 + 0.6 * m.bass) + 0.14 * m.pulse(0.25)
    d = wide - np.abs(U)
    light = step(d, 0, 0.05) * (0.45 + 0.55 * m.pulse(0.4))
    return dye(s, light * (0.5 + 0.5 * step(d, 0.8, 0)), step(np.abs(U), 0.1, 0.9), bump(d, 0.035) * (wide > 0.08) * (0.4 + 0.6 * m.pulse(0.4)))


def whitecaps(m, s, q):
    """Three strips a beat tear open from the middle, somewhere else each time."""
    out, white = np.zeros_like(U), np.zeros_like(U)
    for j in (0, 1):
        b = np.floor(q) - j
        t = q - b
        k = int(b % 4)
        rows = np.isin(R.round(), [[0, 3, 6], [1, 4, 7], [2, 3, 4, 5], [0, 1, 6, 7]][k])
        d = 1.5 * t ** 0.6 - np.abs(U)
        out += (0.1 + rows) * step(d, 0, 0.1) * np.exp(-t / 0.65)
        white += rows * bump(d, 0.08) * np.exp(-t / 0.4) + rows * (k == 2) * np.exp(-t / 0.12)
    return dye(s, out, (np.floor(q) % 2) * np.ones_like(U) * 0.9, white * 0.8)


class Ceiling:
    def __init__(self):
        self.reel = Reel(flow=(roller, river, ebb, ripples, shore, wake, glitter, currents), calm=(deep, moonlit),
                         build=(undertow,), drop=(surge, squall, collision, mountains, whitecaps))

    def draw(self, m, s):
        q = m.bar * 4
        x = sum(w * f(m, s, q) for f, w in self.reel.read(m, s))
        if s.mood == "drop":
            if m.since_drop < 8:
                return breaker(m, s, q)
            if s.strobe:                                          # the end of eight bars: the storm flares up
                x = x * 0.4 + WHITE * (0.7 * flicker(m, q) * step(foam(np.floor(q * 4) / 4, 1.5), 0.1, 0.4))[..., None]
            return x
        x = x * (1.4 * s.level if s.mood != "build" else 0.95)
        if s.mood == "build" and m.to_drop < 4:                   # it holds its breath: a line over the booth closes on every beat
            left = np.ceil(m.to_drop) / 4
            x = dye(s, np.zeros_like(U), V, bump(R, 0.5) * step(left - np.abs(U), -0.02, 0.05) * (0.25 + 0.75 * m.pulse(0.3)))
        return x


# ── triangle: horizon, moon, lightning ────────────────────────────────────────────────────

def line(s, light, shade=0.0, white=None):
    out = s.colors.mix(np.broadcast_to(np.asarray(shade, np.float32), (TRI,))) * np.broadcast_to(light, (TRI,))[:, None]
    return out if white is None else out + s.colors.accent * white[:, None]


HORIZON = (TRI_SIDE == 0).astype(np.float32)


def twinkle(q, much):
    return np.maximum(0, np.sin(TAU * (TRI_SPARK[0] + q * (0.25 + np.round(TRI_SPARK[1] * 3) / 4)))) ** (2 / much)


def moonrise(m, s, q):
    """A moon creeps along the horizon; its light glitters down both sides."""
    at = -0.1 + 0.8 * np.sin(TAU * q / 64)
    moon = HORIZON * bump(TRI_X - at, 0.16)
    path = (1 - HORIZON) * twinkle(q, 0.25) * (1 - TRI_TIP) * bump(TRI_X - at, 0.9)
    return line(s, 0.12 * HORIZON + 0.5 * path, 0.7, moon * (0.8 + 0.2 * m.pulse(0.6)) + 0.3 * path)


def waterline(m, s, q):
    """The water climbs from the horizon to the tip, one step a beat, and falls back on the one."""
    t = q % 4
    top = 0.12 + 0.9 * step(glide(q, 0.95) % 4 / 3)
    top = top if t < 3.4 else top * (1 - step(t, 3.4, 4)) + 0.12
    d = top - TRI_TIP
    return line(s, step(d, 0, 0.05) * (0.25 + 0.3 * m.pulse(0.4)), 1 - TRI_TIP, bump(d, 0.05) * (0.5 + 0.5 * m.pulse(0.5)) + 0.7 * HORIZON * m.pulse(0.3, 4))


def halo(m, s, q):
    """A drop hits the tip on 2 and 4 and rings run up both sides until they meet over the booth."""
    t = (q - 1) % 2
    d = every(1.1 * t / 1.4 - FROM_TIP, 9, 1)
    return line(s, wash(d, 0.05, 0.22) * np.exp(-t / 1.3) * 0.9, FROM_TIP, wash(d, 0.03, 0.03) * np.exp(-t) + bump(FROM_TIP, 0.12) * np.exp(-t / 0.2))


def horizon(m, s, q):
    """A clear horizon that dips on the kick; the two sides answer, left on 2, right on 4."""
    side = np.where(q % 4 < 2.5, TRI_SIDE == 1, TRI_SIDE == 2)
    return line(s, HORIZON * (0.4 + 0.35 * m.pulse(0.35)), step(np.abs(TRI_X), 0, 1.2), side * (0.2 + 0.6 * TRI_TIP) * m.pulse(0.45, 2, 1))


def glint(m, s, q):
    """Moonlight broken by small waves: sparks all round, thickest on the beat."""
    return line(s, twinkle(q, 0.7) * (0.12 + 0.5 * m.pulse(0.5)), TRI_SPARK[1], twinkle(q + 0.4, 0.15) * (0.4 + 0.6 * m.high))


def standing(m, s, q):
    """A standing wave: six bellies of light that swap places with the dark between them on every beat."""
    a, w = np.cos(TAU * 3 * TRI_RING + np.pi), 0.5 + 0.5 * np.cos(np.pi * glide(q, 0.95))
    a = np.maximum(0, a) ** 2 * w + np.maximum(0, -a) ** 2 * (1 - w)
    return line(s, a * 0.8, TRI_RING * 2 % 1, a ** 6 * m.pulse(0.5) * 0.6)


def drain(m, s, q):
    """What is left before a drop: the sides empty toward the horizon, the horizon grows bright and short."""
    far = pull(m, s)
    edge = 1.05 - 1.1 * far
    light = step(edge - TRI_TIP, 0, 0.08) * (0.45 + 0.5 * m.pulse(0.5, quick(m))) * (1 - HORIZON)
    short = step(1.3 - 1.05 * far ** 1.5 - np.abs(TRI_X + 0.1), 0, 0.06) * HORIZON
    return line(s, light * 0.7, 0.8 * TRI_TIP, short * (0.25 + 0.5 * far + 0.3 * m.pulse(0.3, quick(m))))


def bolts(m, s, q):
    """Lightning: on 1 the whole triangle, on 3 a torn white bolt, afterglow between them."""
    t, b = (q - 2) % 4, np.floor((q - 2) / 4)
    torn = np.repeat(CHANCE[int(b) * 6 % 990:][:6], TRI // 48 + 1)[:TRI]             # 48 pieces of the ring
    glow = m.pulse(0.7, 4) + 0.45 * m.pulse(0.3)
    return line(s, 0.9 * glow, TRI_TIP) + WHITE * (step(torn, 0.45, 0.55) * np.exp(-t / 0.3))[:, None]


def slam(m, s, q):
    """Every beat a wave breaks from the horizon over the tip, toward the crowd."""
    t = q % 1
    d = t / 0.45 * 1.2 - TRI_TIP
    return line(s, wash(d, 0.05, 0.6) * np.exp(-t / 0.6), float(np.floor(q) % 2), wash(d, 0.05, 0.12) * np.exp(-t / 0.5))


def eddies(m, s, q):
    """Two currents race round both ways and crash at the tip on 1 and 3."""
    t = q % 2
    d = every(glide(q, 0.4) / 2 - (1 - FROM_TIP) * 1.0, 1, 0.1)
    return line(s, wash(d, 0.05, 0.25), FROM_TIP, wash(d, 0.03, 0.04)) + s.colors.accent * (bump(FROM_TIP, 0.35) * np.exp(-t / 0.25))[:, None]


def heave(m, s, q):
    """The sides take turns, as hard as the bass, over a horizon that shakes."""
    k = int(np.floor(q)) % 4
    on = np.where(TRI_SIDE == (0, 1, 0, 2)[k], 1.0, 0.0)
    return line(s, on * m.pulse(0.5) + 0.25 * m.bass * (0.5 + 0.5 * np.sin(TRI_X * 9 + q * TAU)), k / 3.0, on * m.pulse(0.14))


class Triangle:
    def __init__(self):
        self.reel = Reel(flow=(waterline, halo, horizon, standing, glint), calm=(moonrise,), build=(drain,), drop=(bolts, eddies, heave, slam))

    def draw(self, m, s):
        q = m.bar * 4
        x = sum(w * f(m, s, q) for f, w in self.reel.read(m, s))
        if s.mood == "drop":
            a = m.since_drop
            if a < 4:
                flash = max(np.exp(-a / 0.5), 0.9 * flicker(m, a) * np.exp(-a / 3))
                return np.tile(s.colors.main * (0.3 + 0.5 * np.exp(-(a % 1) / 0.4)) + WHITE * flash, (TRI, 1))
            if a < 8:                                              # the backwash arrives at 6 and lights it up
                hit = step(a, 5, 6) if a < 6 else np.exp(-(a - 6) / 0.7)
                return line(s, np.maximum(0.12, step(hit * 1.2 - TRI_TIP, 0, 0.1) * hit), TRI_TIP, hit * HORIZON * 0.8)
            if s.strobe:
                x = x * 0.4 + WHITE * (0.9 * flicker(m, q))
            return x
        return x * (0.35 + 0.9 * s.level if s.mood != "build" else 1.0)


# ── screen: the sea from the side ─────────────────────────────────────────────────────────

SEA = np.arange(S.W, dtype=np.float32)
SPRAY = np.random.default_rng(23).random((4, 160), np.float32)


def surface(q, bass, high, seed=0, way=1):
    """The height of the water along the screen: swells that stand on the beat, a chop on top of them."""
    x = SEA * way
    a = 0.5 + 0.5 * np.sin(TAU * (x / 190 - glide(q) / 4 + seed * 0.37))
    b = np.sin(TAU * (x / 83 - q / 8 - seed * 0.21))
    return (a ** 2.4 * (0.75 + 0.5 * bass) + 0.16 * b) * high


def water(s, top, depth=20.0, crest=1.0, body=0.55, shade=0.0):
    """Light under a surface: strongest just below it, and a line of foam on it."""
    deep = top - S.Y
    light = np.where(deep > 0, np.exp(-np.maximum(deep, 0) / depth), 0) * np.clip(deep + 0.5, 0, 1) * body
    foam_ = np.clip(1.6 - np.abs(deep - 1.2), 0, 1) * crest
    return dye(s, S.full(light), S.full(np.clip(deep / 50 + shade, 0, 1)), S.full(foam_))


def spray(age, x, seed, much=1.0):
    r = np.roll(SPRAY, seed * 37, 1)
    far = age * (0.5 + r[1])
    return S.dots(x + (r[0] - 0.35) * 330 * far, -14 + 95 * far * (0.4 + r[2]) - 95 * far * far, np.clip(1 - far / 1.1, 0, 1) * (r[3] < much), 1.4)


class Screen:
    """The same sea as over the crowd, seen from the beach."""
    card = None

    def draw(self, m, s):
        q, storm = m.bar * 4, s.mood == "drop"
        gain = 0.3 + 0.8 * s.level
        if self.card and not storm:
            return self.name(self.card, m, s)
        if s.mood in ("calm", "rest"):
            return self.moon(m, s, q)
        if s.mood == "build":                                    # the sea is pulled away, and at last there is only sand
            low = 1 - min(1.0, s.tension * 1.15)
            top = -33 + 36 * low * (0.55 + 0.45 * surface(q, 0.4, 1.0, s.turn)) + 2.5 * low
            shiver = 0.4 + 0.6 * m.pulse(0.3, every=1 if s.tension > 0.5 else 2)
            return water(s, top, 14, crest=0.35 + 0.5 * shiver, body=0.4) * (0 if m.to_drop < 2 else 1)
        if not storm:
            way = 1 if s.turn % 2 else -1
            if s.turn % 3 == 1:
                return self.roller(m, s, q, way) * gain
            if s.turn % 3 == 2:
                return self.lines(m, s, q, way) * gain
            back = water(s, -20 + surface(q * 0.5 + 3, 0.3, 26, 1, way), 12, crest=0.12, body=0.16, shade=0.5)
            front = -27 + surface(q, m.bass, 34, 0, way)
            hide = S.fill(S.full(S.Y - front))[..., None]
            return (back * (1 - hide) + water(s, front, 15, crest=0.45 + 0.4 * m.hit("snare", 0.12), body=0.5)) * gain
        a = m.since_drop
        if a < 4:                                                # one wall of water from side to side, white where it breaks
            x = -300 + 640 * S.snap(a / 2.6, 1.7)
            wall = x - SEA + 256
            top = np.where(wall > 0, 33 * np.exp(-wall / 900) + 5 * np.sin(wall / 17), 38 * np.exp(-(wall / 70) ** 2) - 34 * (1 - np.exp(-(wall / 70) ** 2)))
            out = water(s, top.astype(np.float32), 34, body=0.75)
            churn = S.smoke(S.X / 34 - a * 2.4, S.Y / 13 + a * 1.6, a * 2, 5) * np.where(wall > 0, np.exp(-np.maximum(wall, 0) / 170), np.exp(-(wall / 60) ** 2))
            return S.add(out, S.tint(np.clip(churn * 3.4 - 1.05, 0, 1) * np.clip(top - S.Y, 0, 1) * np.exp(-a / 4), WHITE), S.tint(spray(a / 1.5, x, 1), WHITE * 0.8))
        top = -20 + surface(q * 2, m.bass, 30 + 14 * m.bass, 0, 1 if int(m.bar / 2) % 2 else -1)
        out = water(s, top, 24, crest=0.9, body=0.8)
        hit = q % 4                                              # the biggest one breaks on the "one"
        out = S.add(out, S.tint(spray(hit * 0.8, 190 * np.sin(int(m.bar) * 2.4), int(m.bar) % 4, 0.7), s.colors.accent)) if hit < 1.4 else out
        if s.strobe:                                             # lightning far out
            k = int(q * 2)
            jag = 150 * np.sin(k * 5.1) + np.cumsum((S.dice(600 + k % 40, S.H) - 0.5) * 11)
            out = S.add(out, S.tint(S.fill(np.abs(S.X - jag[:, None]) - 1.6) * (S.full(S.Y) > top) * flicker(m, q), WHITE))
        return out

    @staticmethod
    def roller(m, s, q, way):
        """One big wave a bar crosses a flat sea and throws its foam over."""
        d = way * (S.X[0] + way * 330 - way * 660 * ((glide(q) + 0.6) % 4) / 4)                # how far in front of the crest
        tall = np.where(d > 0, np.exp(-(d / 44) ** 2), np.exp(-(np.sqrt(d * d + 900) - 30) / 120)) * (44 + 10 * m.bass)
        top = (-28 + tall + 1.5 * np.sin(SEA / 14 + q)).astype(np.float32)
        curl = S.stripes(S.full((S.Y - top) / 11 + d / 60), 0.35) * np.clip(1 + d / 110, 0, 1) * np.clip(-d / 40, 0, 1) * np.clip(top - S.Y - 3, 0, 1)
        return water(s, top, 22, crest=0.75, body=0.6) + S.tint(curl * 0.4, s.colors.accent)

    @staticmethod
    def lines(m, s, q, way):
        """The swell as a drawing: six lines lifted by the same wave, one behind the other."""
        hill = np.exp(-(((S.X[0] * way + 300 - 600 * ((glide(q) / 2 + 0.4) % 4) / 4)) / 95) ** 2) + 0.12
        out = 0
        for k in range(6):
            rag = S.noise(S.X / 21 + 9.7 * k, S.Y[:1] * 0, q * 0.35 + k, 40)[0]
            y = -27 + 8 * k + hill * (34 - 4 * k) * (rag - 0.12) * (0.55 + 0.6 * m.bass)
            line_ = np.clip(1.7 - np.abs(S.Y - y) / np.maximum(1, np.sqrt(1 + np.gradient(y) ** 2)), 0, 1)
            out = out + s.colors.mix(k / 5) * (line_ * (0.18 + 0.75 * hill))[..., None]
        return S.add(out, S.dark())

    @staticmethod
    def moon(m, s, q):
        """Calm: the moon stands over still water and lies broken in it."""
        x, line = 90 * (-1 if s.turn % 2 else 1), -8.0
        disc = S.fill(S.disc(x, 9, 13)) * (S.full(S.Y) > line)
        near = np.exp(-((S.X - x + 5 * np.sin(S.Y * 0.9 + q * 0.5)) / (10 + 1.1 * (line - S.Y))) ** 2)
        broken = np.clip(S.noise(S.X / 26 + q * 0.03, S.Y / 2.6 + q * 0.22, q * 0.1, 9) * 3.2 - 1.45, 0, 1) * near * (S.Y < line)
        edge = np.clip(1 - np.abs(S.Y - line), 0, 1) * (0.05 + 0.3 * np.exp(-((S.X - x) / 60) ** 2))
        return S.tint(disc * 0.5 + S.full(broken) * 0.45, s.colors.accent) * (0.4 + 0.9 * s.level) + S.tint(edge, s.colors.main) * (0.4 + s.level)

    @staticmethod
    def name(card, m, s):
        """The name comes up out of the water, floats, and goes down again."""
        b, lines = (card.beat, S.set_name(card.title, 46)) if card.beat < 14 else (card.beat - 14, card.artist and S.set_name(card.artist, 28))
        if not lines:
            return S.dark()
        end = 13 if card.beat < 14 else 9
        up = S.snap(b / 4, 3) * (1 - S.ease(b, end - 2.5, end))
        out = S.field(99.0)
        for text, h, w, y in lines:
            out = np.minimum(out, S.letters(text, h, 0, y - 66 * (1 - up), w, each=lambda l, n: S.Move(dy=2.2 * np.sin(TAU * (b / 8 - l.x / 260)))))
        top = -25 + surface(m.bar * 4 * 0.5, 0.2, 9)
        wet = S.Y < top
        ink = np.where(wet, S.fill(S.slide(out - 99, 3 * np.sin(np.arange(S.H) * 0.8 + b)) + 99) * 0.3, S.fill(out))
        return S.tint(ink * (0.55 + 0.2 * m.pulse(0.5)), s.colors.accent * 0.7 + s.colors.main * 0.3) + water(s, top, 9, crest=0.4, body=0.3)


# ── heads: searchlights on the walls, reflections above the booth ─────────────────────────

SIDE = np.array([1, 1, 1, 1, -1, -1, -1, -1.0])                    # which wall a booth head is nearer to
DEPTH = np.array([0, 1, 2, 3, 3, 2, 1, 0])                         # 0: lands nearest to the booth
FAN = np.linspace(-1, 1, 8)
FRONT = np.array([2.15, 0.7, -1.0, -2.65])                         # four places on the wall behind the booth
TURN = 170.0                                                       # degrees/s the heads really manage


def along_walls(h):
    """Four spots down each side wall, evenly from the booth to the back."""
    z = 4.4 + 1.35 * DEPTH
    h.aim(BOOTH, np.stack([np.where(SIDE > 0, 2.95, -3.4), np.full(8, 2.3), z], 1))


def back_wall(h, wide=1.0, y=2.25):
    h.aim(BOOTH, np.stack([-0.22 - FAN * 2.85 * wide, np.broadcast_to(y, 8), np.full(8, 9.0)], 1))


def reflections(h, q, spread=1.0, gobo="dots"):
    """Moonlight on the wall behind the booth: four spots that rise and sink a little, the two in
    the middle higher, because there the beam has to pass over the DJ."""
    x = -0.15 + (FRONT + 0.15) * spread
    y = np.where(np.abs(x + 0.15) > 2.1, 2.1, 2.47) + 0.05 * np.sin(TAU * (q / 8 + np.arange(4) / 4))
    h.aim(MID, np.stack([x, y, np.full(4, -0.3)], 1))
    h.gobo[MID] = [gobo] * 4


def lighthouse(m, s, h, q):
    """One searchlight crosses the back wall in eight bars, a second follows far behind; the wall over the booth glimmers."""
    h.az[BOOTH] = 58 * np.sin(TAU * (q / 64 - np.where(FAN < 0, 0, 0.18)))
    h.dip[BOOTH] = 4
    h.dim[[3, 4]] = 0.8, 0.4
    reflections(h, q)
    h.dim[MID] = 0.25 + 0.35 * np.cos(TAU * (q / 16 - np.arange(4) / 4))
    return "main", "moon"


def harbour(m, s, h, q):
    """Lights along both side walls: the wave passes them from booth to back, one pair a beat."""
    along_walls(h)
    h.dim[BOOTH] = wash(every(glide(q) - DEPTH, 4, 0.8), 0.35, 0.6)
    reflections(h, q)
    h.dim[MID] = 0.5 * m.pulse(0.7, 4)
    return "main", "moon"


def swell_line(m, s, h, q):
    """Eight spots on the back wall; the swell runs through them from the middle outward, and they lift with it."""
    lift = wash(every(glide(q) * 1.0 - np.abs(FAN) * 3, 4, 0.8), 0.6, 1.0)
    back_wall(h, 1.0, 2.2 + 0.12 * np.sin(TAU * q / 16 + FAN * 3))
    h.dim[BOOTH] = 0.65 * lift
    return "main", "moon"


def pools(m, s, h, q):
    """Moonlight falls through the water: the middle heads look straight down, four pools drift
    over the crowd and swell on 2 and 4. The booth heads rest."""
    h.az[MID] = np.array([-60, 40, -40, 60]) + 35 * np.sin(TAU * q / 64)
    h.dip[MID] = 74
    h.gobo[MID] = ["break"] * 4
    on = np.array([1, 0, 1, 0]) if q % 4 < 2 else np.array([0, 1, 0, 1])
    h.dim[MID] = on * m.pulse(0.9, 2, 1)
    back_wall(h, 0.35)
    h.dim[[3, 4]] = 0.35 * m.pulse(0.8, 4)
    return "main", "white"


def searchlights(m, s, h, q):
    """Two pairs sweep the walls against each other, slowly, and cross at the back on a one."""
    a = 60 * np.sin(TAU * q / 32)
    h.az[BOOTH] = np.where(SIDE > 0, a, -a) + FAN * 12
    h.dip[BOOTH] = 4
    h.dim[[1, 2, 5, 6]] = 0.45 + 0.45 * m.pulse(0.6, 2)
    reflections(h, q, 1.0, "lines")
    h.dim[MID] = 0.4 * m.pulse(0.6, 2, 1)
    return "main", "moon"


def breath(m, s, h, q):
    """A fan that opens and closes like lungs, four bars in, four out; it is lit by the backbeat."""
    h.az[BOOTH] = FAN * (34 + 30 * np.cos(TAU * q / 32))
    h.dip[BOOTH] = 3 + 2 * np.abs(FAN)
    h.dim[BOOTH] = 0.8 * m.pulse(0.7, 2, 1)
    reflections(h, q, 0.8)
    h.dim[MID] = 0.5 * m.pulse(0.7, 2)
    return "main", "moon"


def draw_in(m, s, h, q):
    """Before the drop: spots walk in from the walls to the middle of the back wall, where they wait in the dark."""
    far = pull(m, s)
    k = 1 - far
    back_wall(h, 0.12 + 0.95 * k)
    h.dim[BOOTH] = (0.35 + 0.4 * m.pulse(0.5, 2 if far < 0.5 else quick(m))) * step(np.abs(FAN) - 0.7 * far, -0.25, 0.05)
    reflections(h, q, 1 - 0.6 * far, "open")
    h.dim[MID] = 0.2 + 0.6 * far * m.pulse(0.4, quick(m))
    return "main", "moon"


def storm(m, s, h, q):
    """Searchlights in a storm: both halves are thrown from wall to wall, there on every one, and burn on each beat."""
    a = 62 * np.cos(np.pi * glide(q / 4, 0.9))
    h.az[BOOTH] = np.where(SIDE > 0, a, -a) * (0.55 + 0.45 * DEPTH / 3)
    h.dip[BOOTH] = 4
    h.dim[BOOTH] = 0.25 + 0.75 * m.pulse(0.4)
    reflections(h, q, 1.0, "break")
    h.dim[MID] = m.pulse(0.45, 4, 2)
    return "main", "white"


def strikes(m, s, h, q):
    """Lightning: on 1 the side walls, on 3 the back wall. Between them the heads travel unseen."""
    if (q + 1.2) % 4 < 2:
        along_walls(h)
        h.dim[BOOTH] = m.pulse(0.45, 4) * (q % 4 < 2)
    else:
        back_wall(h, 0.9)
        h.dim[BOOTH] = m.pulse(0.45, 4, 2)
    reflections(h, q, 1.0, "star")
    h.dim[MID] = m.pulse(0.5, 2, 1) * 0.9
    return "main", "white"


def surf(m, s, h, q):
    """The wave down the side walls again, now a whole one every beat, hard."""
    along_walls(h)
    h.dim[BOOTH] = wash(every(4.4 * (q % 1) - DEPTH, 9, 1), 0.3, 0.8)
    reflections(h, q, 0.9, "lines")
    h.dim[MID] = np.where(np.arange(4) % 2 == int(q) % 2, m.pulse(0.4), 0)
    return "main", "second"


def spouts(m, s, h, q):
    """A still, wide fan that bursts through the prisms on the one and on the 3."""
    h.az[BOOTH] = FAN * (62 if q % 16 < 8 else 40)
    h.dip[BOOTH] = 4
    h.prism[BOOTH], h.spin[BOOTH] = True, 0.25
    h.dim[BOOTH] = np.where(np.arange(8) % 2 == (q % 4 >= 2), 1, 0.15) * m.pulse(0.6, 2) + 0.12
    reflections(h, q, 1.0, "star")
    h.dim[MID] = m.pulse(0.35, 2, 1)
    return "second", "main"


class Movers:
    def __init__(self):
        self.reel = Reel(flow=(harbour, searchlights, swell_line, pools, breath), calm=(lighthouse,), build=(draw_in,),
                         drop=(strikes, storm, spouts, surf))
        self.az, self.dip = np.zeros(HEADS), np.zeros(HEADS)
        self.gel = ["white"] * HEADS

    def draw(self, m, s, heads):
        h, q, a = heads, m.bar * 4, m.since_drop
        play = self.reel.read(m, s)
        old = len(play) > 1 and self.reel.age < 0.8                 # first the old picture fades, then the new one comes
        f = play[1][0] if old else play[0][0]
        fade = 1 - step(self.reel.age, 0, 0.8) if old else step(self.reel.age, 0.8, 2)
        names = f(m, s, h, q)
        gels = dict(main=s.colors.heads[0], second=s.colors.heads[1], white="white")
        gels["moon"] = "white" if "blue" in s.colors.heads else gels["second"]      # blue dies on these orange walls
        h.paint(BOOTH, gels[names[0]])
        h.paint(MID, gels[names[1]])
        if s.mood == "drop" and a < 8:
            fade = 1.0
            h.prism[:] = False
            h.gobo[:] = ["open"] * HEADS
            if a < 4:                                               # all eyes: the whole line looks at the crowd, white
                back_wall(h, 0.12 + 0.9 * step(a, 0.5, 4))
                reflections(h, q, 1.0, "open")
                h.dim[:] = max(np.exp(-a / 0.4), flicker(m, a)) * (1 - 0.12 * a)
                h.paint(slice(None), "white" if a < 2 else gels["main"])
            else:
                along_walls(h)
                h.dim[BOOTH] = wash((a - 4) * 2 - (3 - DEPTH), 0.5, 0.7) if a < 6 else np.exp(-(a - 6) / 0.8)
                h.dim[MID] = np.exp(-(a - 6) / 0.6) if a >= 6 else 0
        elif s.strobe:
            h.dim[:] = flicker(m, q)
        elif m.to_drop < 4:
            back_wall(h, 0.12)                                      # in place for the drop, in the dark
            h.dim[BOOTH] = 0
            h.dim[MID] *= 0.5
            if m.to_drop < 1.1:
                h.paint(slice(None), "white")                       # the wheels too
        elif s.mood != "drop":
            h.dim *= min(1.0, 0.2 + s.level)
        h.dim *= fade
        self._arrive(h, m.dt)

    def _arrive(self, h, dt):
        """A head is lit only where it was meant to be: while it still travels it stays dark."""
        for have, want in ((self.az, h.az), (self.dip, h.dip)):
            have += np.clip(want - have, -TURN * dt, TURN * dt)
        off = np.maximum(np.abs(self.az - h.az), np.where(np.arange(HEADS) < 8, 0, np.abs(self.dip - h.dip)))
        h.dim *= 1 - step(off, 3, 12)
