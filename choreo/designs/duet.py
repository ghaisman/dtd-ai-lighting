"""Duet: the room is a band whose members talk to each other.

Everything hangs on `Talk`: from the bar count and the turn alone it says which of two voices
speaks now, what it says (a riff of a few notes) and when the other one answers. Ceiling,
triangle and heads each keep one, so they agree without knowing each other. Eight bars are one
conversation: three bars of call and answer, one of bickering, three with the roles swapped,
and in the last everybody shouts together and stops dead. A note moves or grows a shape and
seldom flashes one: that is what makes it talk instead of blink.
"""
import numpy as np

from .. import screen as S
from ..colors import WHITE
from ..room import BOOTH, LEDS, MID, STRIPS, TRI, TRI_RING, TRI_SIDE, TRI_TIP, TRI_X, U

NAME, ABOUT = "Duet", "Call and answer: triangle, ceiling and heads talk, copy and interrupt each other, and battle in the drop."

ROW = np.repeat(np.arange(STRIPS, dtype=np.float32)[:, None], LEDS, 1)
FRONT, EVEN = ROW < 4, ROW % 2 == 0
TX = TRI_X / np.abs(TRI_X).max()                          # the triangle's own left and right, about -1..1
CELL = (TRI_RING * 18).astype(int) % 18                   # six dashes on every side of it

RIFFS = (0, 1, 1.5), (0, 1), (0, .75, 1), (0, .75, 1.5), (0, .5, 1)         # beats, in a turn of two
SHOUTS = (0, 1, 2), (0, 1, 2), (0, .75, 1.5)                                  # in a bar of four, then silence
OPEN = 0.55, 0.8, 1.05                                                     # how far a voice opens on each note


# ── who speaks ──────────────────────────────────────────────────────────────────
class Voice:
    """One side of the conversation, at this moment. Times in beats."""
    n, age, start, end, next = 0, 99.0, 99.0, 99.0, 0      # note, since it, since the turn began, since it ended, bar of its next turn
    size, hard = 2, 1.0                                    # length of its turn; how hard the note is hit (between the beats they only move the shape)

    def say(self, decay=0.4, hold=0.5, tail=0.16):
        """Its light: bright on every note, held between them, gone soon after its turn."""
        return (hold + (1 - hold) * self.hard * np.exp(-self.age / decay)) * np.exp(-self.end / tail)

    def tick(self, decay):
        """The attack alone, for bright edges."""
        return self.hard * np.exp(-self.age / decay)

    def stab(self):
        """A long tone, for the horns: one attack for the whole turn."""
        if self.size < 2:                                  # words this short pass from hand to hand without a gap
            return 0.8 * (self.end == 0)
        return (0.6 + 0.4 * np.exp(-self.start / 0.5)) * np.exp(-self.end / 0.06)

    def reach(self, sizes=OPEN):
        """Its size: every note goes to the next one with a bounce."""
        old = sizes[self.n - 1] if self.n else 0.0
        return old + (sizes[self.n] - old) * spring(self.age)


class Talk:
    turn = start = None
    drum = 99.0                                            # beats since a kick, no more than three a second

    def read(self, m, s):
        if s.turn != self.turn:
            self.turn, self.start = s.turn, round(m.bar)
        self.beat = max(0.0, (m.bar - self.start) * 4)     # in this conversation
        self.bar, self.x = int(self.beat // 4), self.beat % 4
        self.swap = self.bar % 8 > 3                       # second half: roles and sides are swapped
        self.drum += m.dt * m.bpm / 60
        if m.since["kick"] < 0.05 and self.drum > 0.42 * m.bpm / 60:
            self.drum = 0.0
        self.shout = self._bar(self.bar, m, s)[0][2] == 2
        turns = [t for k in range(max(0, self.bar - 2), self.bar + 3) for t in self._bar(k, m, s)]
        self.a, self.b = (self._voice(turns, v, m) for v in (0, 1))
        for v in (self.a, self.b):
            if m.lock < 0.6 and v.end == 0 and s.mood not in ("calm", "rest"):      # nobody knows the beat: speak with the drums
                v.age, v.hard = min(self.drum, 9.0), 0.3
        return self

    def _bar(self, k, m, s):
        """The turns in bar k: (first beat, beats, voice, notes); voice 2 is everybody."""
        at, k8, riff = 4 * k, k % 8, RIFFS[self.turn % 5]
        if s.mood == "build":                              # shorter and shorter words
            q = nearing(m, s)
            size = 2 if q < 0.6 else 1 if q < 0.8 or m.bpm > 150 else 0.5
            return [(at + size * i, size, i % 2, (0,)) for i in range(int(4 / size))]
        if s.mood in ("calm", "rest"):                     # one long line, and its echo
            return [(at - k % 2 * 4, 8, k // 2 % 2, (0, 1.5, 3, 4, 5.5))]
        if k8 == 7:
            return [(at, 3, 2, SHOUTS[self.turn % 3])]
        swap = k8 > 3
        if k8 == 3:
            return [(at + i, 1, i % 2, (0,)) for i in range(4)]
        if self.turn % 8 in (5, 7) and s.mood != "drop" or m.lock < 0.4:      # a whole bar each, twice as slow
            return [(at, 4, k8 % 2, tuple(2 * r for r in riff))]
        return [(at, 2, int(swap), riff), (at + 2, 2, int(not swap), riff)]

    def _voice(self, turns, v, m):
        o = Voice()
        mine = [t for t in turns if t[2] in (v, 2)]
        done = [t for t in mine if t[0] <= self.beat]
        if done:
            at, size, _, notes = done[-1]
            o.start, o.size = self.beat - at, size
            o.n = sum(r <= o.start for r in notes) - 1
            o.age, o.end = o.start - notes[o.n], max(0.0, o.start - size + (0.12 if size > 1 and m.lock > 0.6 else 0))
            o.next = at // 4
            o.hard = 1.0 if notes[o.n] % 1 == 0 or done[-1][2] == 2 else 0.1
        if o.end > 0.45:                                   # dark by now: get ready for the next one
            o.next = next((t[0] // 4 for t in mine if t[0] > self.beat), self.bar + 1)
        return o


# ── small tools ─────────────────────────────────────────────────────────────────
def spring(x):
    """0 to 1 with one bounce, in about half a beat."""
    return 1 - np.exp(-4.5 * x) * np.cos(7.5 * x)


def block(d, w, edge=0.05):
    """1 where |d| < w, with a soft edge."""
    return np.clip((w - np.abs(d)) / edge + 0.5, 0, 1)


def glow(d, w):
    return np.exp(-(d / w) ** 2)


def duo(s):
    """The two voices' colours. Where a palette's colours are close (red and orange) the lighter
    one leans toward the accent, so you always see who speaks. They trade places every turn."""
    p = s.colors
    gold = p.accent - 0.9 * p.accent.min()                 # the accent's hue without its white
    gold = gold / gold.max()
    cos = lambda x, y: float(x @ y / np.sqrt((x @ x) * (y @ y) + 1e-9))  # noqa: E731
    lean = np.clip((cos(p.main, p.second) - 0.88) / 0.08, 0, 1) * 0.55
    k = np.clip(0.5 + 8 * (cos(p.main, p.accent) - cos(p.second, p.accent)), 0, 1)
    a, b = p.main + (gold - p.main) * lean * k, p.second + (gold - p.second) * lean * (1 - k)
    dark = lambda c: np.clip((0.2 - c @ (0.21, 0.72, 0.07)) / 0.05, 0, 1) * (cos(c, p.accent) > 0.6)  # noqa: E731
    a, b = (c + (p.accent - c) * 0.22 * dark(c) for c in (a, b))      # violet and deep blue look dim: help them with a relative
    return (b, a) if s.turn % 2 else (a, b)


def gels(s):
    """The same two for the wheels. White is kept for the drop: next to red use orange, next to blue cyan."""
    a, b = ({"white": "orange" if s.colors.warm else "cyan"}.get(c, c) for c in s.colors.heads)
    return (b, a) if s.turn % 2 else (a, b)


def nearing(m, s):
    """0..1 through a build. A known drop is counted down; otherwise a build that lasts closes in slower."""
    return max(0.0, 1 - m.to_drop / 32) if m.to_drop < 40 else s.tension * (1 - 0.35 * np.exp(-s.since / 14))


def chop(m):
    """A strobe on the beat's own grid, never above ten a second: 1 or 0."""
    n = 4 if m.bpm <= 150 else 2
    return float((m.bar * 4 * n) % 1 < 0.5), int(m.bar * 4 * n)


def growl(m):
    """How wide the bass opens a mouth: a wobble moves it."""
    return 0.7 + 0.4 * np.clip((0.6 * m.bass + 0.4 * m.mid - 0.25) / 0.6, 0, 1)


def words(turn, bar, cells):
    """A word as light and dark pieces, the same for everyone who repeats it."""
    w = np.random.default_rng(turn * 31 + bar).random(cells) < 0.7
    w[::3] ^= not w.any()
    return w


class Surface:
    """Keeps the conversation and lets light die away instead of cutting it."""

    def __init__(self, shape):
        self.talk, self.last = Talk(), np.zeros((*shape, 3), np.float32)

    def draw(self, m, s):
        t = self.talk.read(m, s)
        a, b, w = self.look(m, s, t)
        A, B = duo(s)
        w = w * (1 + 0.8 * m.hit("snare", 0.08))
        fade = 0.03 if s.strobe else 0.4 if s.mood in ("calm", "rest") else 0.07 if m.lock > 0.4 else 0.25
        self.last *= np.exp(-m.dt / fade)
        x = np.multiply.outer(a, A) + np.multiply.outer(b, B) + np.multiply.outer(w, self.hot(m, s))
        self.last = np.maximum(self.last, np.clip(x, 0, 1).astype(np.float32))
        return self.last

    def hot(self, m, s):
        """The bright extra: the accent, and white for the first beat of a drop."""
        u = np.exp(-m.since_drop / 0.8) if s.mood == "drop" else 0.0
        return s.colors.accent * (1 - u) + WHITE * u

    def look(self, m, s, t):
        if s.mood == "drop":
            if m.since_drop < 4:
                return self.bang(m, s, t)
            if t.shout and s.strobe:
                return self.strobe(m, s, t)
            scenes = self.battles
            return self.shout(m, s, t) if t.shout else scenes[(2 * m.drops - 2 + (m.since_drop >= 32)) % len(scenes)](m, s, t)
        if s.mood == "build":
            return self.build(m, s, t)
        if s.mood == "calm":
            return self.solo(m, s, t)
        if s.mood == "rest":
            return self.rest(m, s, t)
        f = self.shout if t.shout else self.scenes[s.turn % len(self.scenes)]
        return tuple(s.level ** 0.6 * x for x in f(m, s, t))


# ── ceiling ─────────────────────────────────────────────────────────────────────
def mouths(m, s, t):
    """Front and back: two mouths open and close. The front opens from the middle, the back from the walls."""
    lips = 1 - 0.16 * np.abs(ROW % 4 - 1.5)
    wa, wb = t.a.reach() * lips, t.b.reach() * lips
    a, b = FRONT * t.a.say(), ~FRONT * t.b.say()
    mid, wall = np.abs(U), 1 - np.abs(U)
    da, db = (wall, mid) if t.swap else (mid, wall)        # later each tries the other's way
    tips = a * block(da - wa, 0.02) + b * block(db - wb, 0.02)
    return a * block(da, wa) * 0.95, b * block(db, wb) * 0.75, tips


def pingpong(m, s, t):
    """Left and right throw a ball across the whole ceiling; it slams into the far wall."""
    out = []
    ball = 0
    for v, side in ((t.a, 1), (t.b, -1)):
        fly = np.clip(v.start / 0.9, 0, 1)
        head = side * (1 - 2 * fly ** 0.8) - side * 0.05 * np.abs(ROW - 3.5) * (1 - fly)
        behind = (U - head) * side
        trail = np.exp(-np.clip(behind, 0, None) / 0.5) * (behind > 0) * np.exp(-np.clip(v.start - 0.9, 0, None) / 0.12)
        slam = np.exp(-np.clip(v.start - 0.9, 0, None) / 0.45) * (fly >= 1) * glow(1 + side * U, 0.5)
        out.append(0.7 * trail + slam)
        ball = ball + block(U - head, 0.05) * (fly < 1)
    return *out, ball


def band(m, s, t):
    """The triangle sings, the whole ceiling answers: every note takes in more strips from the middle out."""
    v = t.b
    ring = np.abs(ROW - 3.5)
    lit = block(ring, 4.2 * v.reach((0.3, 0.6, 1.0)), 0.5)
    new = ring > 4.2 * (0, 0.3, 0.6)[v.n]
    return 0.10 * t.a.say() * glow(1 - np.abs(U), 0.2), v.say() * lit * (0.45 + 0.55 * new), 0.5 * v.say(0.15, 0) * lit * new


def pass_on(m, s, t):
    """One word goes through the room, a beat for each: triangle, front, back, back wall. Later it comes home."""
    home = t.swap
    x = 3 - (t.x // 1) + t.x % 1 if home else t.x
    word = words(s.turn, t.bar, 9)[np.clip((U + 1) * 4.5, 0, 8).astype(int)]
    at = (7 - ROW if home else ROW) / 4 + 1                # the beat at which each strip hears it
    age = t.x - at
    light = np.where(age >= 0, np.exp(-np.clip(age, 0, 9) / 0.7), 0) * word
    fresh = np.where(age >= 0, np.exp(-np.clip(age, 0, 9) / 0.12), 0) * word
    return (0 * light, light, fresh * 0.6) if home else (light, 0 * light, fresh * 0.6)


def pull(t):
    """Where the rope is in the tug of war, -1..1: each note pulls it a bit further to the one who speaks."""
    a, b = t.a, t.b
    me, side = (a, -1) if a.start <= b.start else (b, 1)
    far = (0.3, 0.5, 0.7)
    return side * (-0.55 + (0.55 + far[me.n - 1] if me.n else 0) + (far[me.n] - far[me.n - 1] if me.n else 0.55 + far[0]) * spring(me.age))


def tug(m, s, t):
    """Tug of war: two colours push the line between them from wall to wall."""
    d = U - pull(t) - 0.07 * np.where(EVEN, 1, -1)
    la, lb = 0.3 + 0.7 * t.a.say(), 0.3 + 0.7 * t.b.say()
    return (d > 0) * np.exp(-np.abs(d) / 0.45) * la * 0.8, (d < 0) * np.exp(-np.abs(d) / 0.45) * lb * 0.8, block(d, 0.03)


HOPS = np.random.default_rng(5).permutation([(r, u) for r in (0, 2, 4, 6) for u in (-0.7, -0.25, 0.25, 0.7)])


def hop(m, s, t):
    """Hopscotch: a tile jumps through the dark, the other voice repeats the jumps in the mirror."""
    out = []
    for v, mirror in ((t.a, 1), (t.b, -1)):
        x = 0
        for n in range(v.n + 1):
            r, u = HOPS[(v.next * 3 + n) % 16] if v.end < 0.45 else HOPS[0]
            tile = block(ROW - (r + 0.5 if mirror > 0 else 6.5 - r), 1.4, 0.4) * block(U - u * mirror, 0.36 * (spring(v.age) if n == v.n else 1))
            x = np.maximum(x, tile * (v.say(0.8, 0.6) if n == v.n else 0.35 * v.say(9, 1)))
        out.append(x)
    return *out, 0.4 * (out[0] * t.a.tick(0.15) + out[1] * t.b.tick(0.15))


def zipper(m, s, t):
    """Fingers of two hands: even strips shoot in from the left, odd ones from the right."""
    la, lb = (v.reach((0.7, 1.2, 1.9)) * np.exp(-v.end / 0.5) for v in (t.a, t.b))
    da, db = 1 - U, 1 + U                                  # from each wall
    a, b = EVEN * (0.2 + 0.8 * t.a.say(tail=0.5)), ~EVEN * (0.2 + 0.8 * t.b.say(tail=0.5))
    fade = lambda d, l: block(d, l) * (0.25 + 0.75 * np.clip(d / max(l, 0.1), 0, 1) ** 2)  # noqa: E731
    return a * fade(da, la) * 0.8, b * fade(db, lb) * 0.8, a * block(da - la, 0.04) + b * block(db - lb, 0.04)


def quartet(m, s, t):
    """Four players in the corners. Each voice owns two that lie crosswise and hands its notes between them."""
    out = []
    for v, side in ((t.a, 1), (t.b, -1)):
        k = 1 if v.n % 2 == 0 else -1
        mine = (np.where(FRONT, 1, -1) == k) & (U * side * k > 0)
        d = np.maximum(np.abs(np.abs(U) - 0.5) / 0.5, np.abs(ROW % 4 - 1.5) / 2)
        r = 1.1 * spring(v.age)
        out.append(mine * v.say(0.5) * block(d, r, 0.1) * (0.35 + 0.65 * block(d - r, 0.35, 0.3)))
    return *out, 0 * out[0]


def slam(m, s, t):
    """Triangle against ceiling: the ceiling is one drum skin, hit from the middle strips outward."""
    v = t.b
    ring = np.abs(ROW - 3.5) / 3.5
    wave = np.exp(-np.clip(v.age - ring * 0.35, 0, None) / 0.5) * (v.age >= ring * 0.35)
    wave = np.maximum(wave * (0.5 + 0.5 * v.hard), 0.5 * (v.end == 0)) * block(U, np.maximum(growl(m), 1.1 * np.exp(-v.age / 0.6)), 0.1)
    return 0.10 * t.a.say() * EVEN, wave * np.exp(-v.end / 0.2), 0.25 * wave ** 5 * (v.end < 0.1)


def halves(m, s, t):
    """Front against back: each hit floods one half and a bright line flies over to the other."""
    a, b = (half * v.say(0.5, 0.5) * block(U, np.maximum(growl(m), 1.1 * np.exp(-v.age / 0.6)), 0.1) for half, v in ((FRONT, t.a), (~FRONT, t.b)))
    line = glow(ROW - (8 * t.a.age / 0.6), 0.7) * (t.a.end == 0) * t.a.hard + glow(ROW - (7 - 8 * t.b.age / 0.6), 0.7) * (t.b.end == 0) * t.b.hard
    return a, b, 0.4 * line


def throw(m, s, t):
    """Hits thrown from wall to wall: a fat wave of light crosses and bursts on the other side."""
    a, b, ball = pingpong(m, s, t)
    grit = np.random.default_rng(int(m.bar * 8)).random((STRIPS, LEDS // 5)).repeat(5, 1) > 0.7
    back = 0.18 * (np.exp(-t.a.start) + np.exp(-t.b.start))
    return a * 1.2 + back * (U > 0), b * 1.2 + back * (U < 0), ball + 0.7 * grit * (a ** 2 * (U < 0) + b ** 2 * (U > 0))


def crossfire(m, s, t):
    """Both sides shoot dashes along the strips, through each other; whoever speaks shoots brighter."""
    x = m.bar * 4
    fire = lambda d: np.clip(1 - (d % 1) / 0.45, 0, 1) ** 1.5  # noqa: E731
    lane = (ROW * 0.382) % 1
    a, b = fire(U * 1.1 + x + lane) * EVEN, fire(-U * 1.1 + x + lane) * ~EVEN
    la, lb = 0.12 + t.a.say(0.8, 0.5), 0.12 + t.b.say(0.8, 0.5)
    return a * la, b * lb, 0.5 * (a ** 4 * la + b ** 4 * lb)


class Ceiling(Surface):
    scenes = [staticmethod(f) for f in (band, pingpong, mouths, tug, pass_on, zipper, hop, quartet)]
    battles = [staticmethod(f) for f in (slam, halves, throw, crossfire)]

    def __init__(self):
        super().__init__((STRIPS, LEDS))

    def shout(self, m, s, t):
        v = t.a
        d = (np.abs(ROW - 3.5) / 4, np.abs(U), 1 - np.abs(U))[s.turn % 3]
        x = block(d, 1.1 * spring(v.age), 0.12) * v.say(0.5, 0.05)
        left = (U > 0, FRONT, EVEN)[s.turn % 3] if v.n == 2 else np.full_like(EVEN, v.n == 0)
        return x * left, x * ~left, 0.5 * x * v.tick(0.1)

    def bang(self, m, s, t):
        """All at once in white; then front and back flash against each other."""
        on, k = chop(m)
        hit = np.exp(-m.since_drop / 0.45)
        half = FRONT == (k % 2 == 0)
        return half * FRONT * (1 - hit), half * ~FRONT * (1 - hit), np.full(U.shape, hit) + 0.12 * on * half * (1 - hit)

    def strobe(self, m, s, t):
        on, k = chop(m)
        side = U > 0 if k % 2 else U < 0
        return side * FRONT * on, side * ~FRONT * on, 0.6 * side * on

    def build(self, m, s, t):
        """The two walk toward each other, talking faster, until they stand nose to nose."""
        q = nearing(m, s)
        gap, wide = 3.0 * (1 - q) + 0.5, 1.05 - 0.75 * q ** 2
        shape = block(U, wide, 0.1) * (0.35 + 0.65 * q)
        a, b = (shape * block(ROW - 3.5 + k * gap, 0.55 + 0.6 * (1 - q), 0.5) * (0.25 + 0.75 * v.say(0.5, 0.4)) for v, k in ((t.a, 1), (t.b, -1)))
        if m.to_drop < 4:                                  # the last bar belongs to the triangle
            a, b = 0.15 * a, 0.15 * b
        return a, b, np.clip((q - 0.7) / 0.3, 0, 1) * (a + b) * 0.5

    def solo(self, m, s, t):
        """One strip hums at a time, a slow tune; when another surface sings, only its echo."""
        v, mine = (t.a, 1.0) if s.turn % 3 == 1 else (t.b, 0.7)
        x = 0
        for n in range(max(0, v.n - 1), v.n + 1):
            r = (2, 4, 3, 5, 1)[(n + v.next) % 5]
            hum = (1 - np.exp(-v.age / 0.5)) * np.exp(-v.age / 4) if n == v.n else np.exp(-v.age / 0.8)
            x = x + hum * glow(ROW - r, 0.6) * glow(U - 0.35 * np.cos(2.4 * n + v.next), 0.45)
        x = x * mine * np.exp(-v.end / 1.0) * (0.35 + 0.35 * m.mid)
        air = 0.035 * (1 - np.abs(U) * 0.6)
        return (x, air + 0 * x, 0 * x) if mine == 1 else (air + 0 * x, x, 0 * x)

    def rest(self, m, s, t):
        a, b = (0.05 * np.clip(np.sin(m.t * 0.7 + k), 0, 1) ** 2 for k in (0, np.pi))
        return a * glow(U - 0.6, 0.5) * FRONT, b * glow(U + 0.6, 0.5) * ~FRONT, 0 * U


# ── screen: the two of them, face to face ───────────────────────────────────────
SX, SY = S.full(S.X), S.full(S.Y)
SHUT = S.dark()[..., 0]


def print_of(v, x0, wide, seed, tall=29.0):
    """What a voice looks like: bars around a middle line, another word for every note."""
    n = np.floor((SX - x0) / 10)
    u = (n + 0.5) * 10 / (wide / 2)
    word = S.noise(u[:1] * 3.4 + 40, np.zeros((1, 1)), 0, 100 + (seed * 7 + v.next * 5 + v.n * 3) % 40)
    high = tall * v.reach() * np.clip(1 - u ** 2, 0, 1) ** 0.6 * (0.12 + 1.25 * np.clip(word - 0.18, 0, 1))
    return S.fill(np.abs((SX - x0) % 10 - 5) - 3.4) * S.fill(np.abs(SY) - np.maximum(high, 1.2 * (np.abs(u) < 1))) * (np.abs(u) < 1)


def face(t):
    """Who stands on the left."""
    return (1, -1) if t.swap else (-1, 1)


def sc_speak(m, s, t):
    """Each has a half of the screen and speaks in bars."""
    a, b = (print_of(v, 128 * k, 236, i) * v.say(0.45, 0.45) for i, (v, k) in enumerate(zip((t.a, t.b), face(t))))
    return a, b, 0.25 * (a * t.a.tick(0.1) + b * t.b.tick(0.1))


def sc_mouths(m, s, t):
    """Two mouths. Lips stay lit while they listen."""
    out = []
    for v, k in zip((t.a, t.b), face(t)):
        d = np.abs(SY) / (4 + 26 * v.reach()) + ((SX - 128 * k) / 112) ** 2 - 1
        g = np.abs(d) / np.maximum(0.02, np.hypot(1 / (4 + 26 * v.reach()), 2 * (SX - 128 * k) / 112 ** 2))
        out.append(np.maximum(S.fill(d * 24) * 0.42 * v.say(0.5, 0.3), np.clip(2.6 - g, 0, 1) * (0.16 + 0.84 * v.say(0.5, 0.5))))
    return out[0], out[1], SHUT


def sc_catch(m, s, t):
    """They throw a ball. It leaves on the first note and is caught by the other."""
    v, k = (t.a, face(t)[0]) if t.a.start < t.b.start else (t.b, face(t)[1])
    u = min(1.0, v.start / max(0.5, v.size))
    x, y = 200 * k * (1 - 2 * u), -14 + 34 * 4 * u * (1 - u)
    ball = S.fill(S.disc(x, y, 9))
    hand = lambda q, w: S.fill(S.box(228 * q, -4, 10, 26 + 26 * w.tick(0.3), 4)) * (0.2 + 0.8 * w.say(0.4, 0.3))      # noqa: E731
    tail = sum(S.fill(S.disc(200 * k * (1 - 2 * w), -14 + 136 * w * (1 - w), 9 - 1.7 * i)) * 0.5 ** i for i, w in enumerate(max(0.0, u - 0.05 * j) for j in range(1, 5)))
    mine = np.maximum(ball * 0, tail) * 0.6
    fa, fb = face(t)
    return hand(fa, t.a) + (mine if v is t.a else 0), hand(fb, t.b) + (mine if v is t.b else 0), ball * 0.9


def sc_tug(m, s, t):
    """One border, and whoever speaks pushes it."""
    k = face(t)[0]
    at = 150 * k * (t.b.reach() * (t.b.end < 0.3) - t.a.reach() * (t.a.end < 0.3)) + 14 * (np.abs((SY / 21 + 0.5) % 1 - 0.5) * 2 - 0.5)
    d = (SX - at) * k
    lines = S.stripes((SX - at + SY * 0) / 22, 0.36)
    near = np.exp(-np.abs(d) / 120)
    return (d > 5) * lines * near * (0.25 + 0.75 * t.a.say()), (d < -5) * lines * near * (0.25 + 0.75 * t.b.say()), np.clip(3 - np.abs(d), 0, 1)


class Screen(Surface):
    scenes = [staticmethod(f) for f in (sc_speak, sc_catch, sc_mouths, sc_tug)]
    battles = [staticmethod(f) for f in (sc_tug, sc_speak, sc_mouths)]
    card = None

    def __init__(self):
        super().__init__((S.H, S.W))

    def draw(self, m, s):
        x = super().draw(m, s)
        return self.name(self.card, m, s) if self.card and s.mood != "drop" else x

    def shout(self, m, s, t):
        """Both together, over the whole width."""
        x = print_of(t.a, 0, 500, 9, 31) * t.a.say(0.5, 0.1)
        return x * (SX < 0), x * (SX >= 0), 0.6 * x * t.a.tick(0.12)

    def bang(self, m, s, t):
        """All white for a moment, then the halves flash against each other."""
        on, k = chop(m)
        hit = np.exp(-m.since_drop / 0.3)
        half = (SX < 0) == (k % 2 == 0)
        lines = S.stripes(SY / 16, 0.6)
        return half * lines * (SX < 0) * (1 - hit), half * lines * (SX >= 0) * (1 - hit), hit + 0.15 * on * half * lines * (1 - hit)

    def strobe(self, m, s, t):
        on, k = chop(m)
        half = ((SX < 0) == (k % 2 == 0)) * on * S.stripes(SX / 32, 0.5)
        return half * (SX < 0), half * (SX >= 0), 0.3 * half

    def build(self, m, s, t):
        """They come closer, and talk faster, until they stand nose to nose."""
        q, out = nearing(m, s), []
        for v, k in ((t.a, -1), (t.b, 1)):
            x = k * (22 + 200 * (1 - q))
            tip = S.poly([(x - k * 16, 0), (x + k * (10 + 26 * q), 26), (x + k * (10 + 26 * q), -26)])
            out.append(np.maximum(S.stroke(tip, 3), S.fill(tip) * v.say(0.4, 0.3)) * (0.35 + 0.65 * v.say(0.4, 0.3)) * (0.5 + 0.5 * q))
        return out[0], out[1], SHUT

    def solo(self, m, s, t):
        """A string hums."""
        v, mine = (t.a, 1.0) if s.turn % 3 == 1 else (t.b, 0.7)
        hum = np.exp(-v.age / 3) * np.exp(-v.end)
        y = 15 * hum * np.cos(np.pi * S.X[0] / 512) * np.sin(2 * np.pi * (S.X[0] * (2 + (v.n + v.next) % 3) / 512 + m.t * 0.9))
        x = np.clip(1.9 - np.abs(SY - y) / np.sqrt(1 + np.gradient(y) ** 2), 0, 1) * (0.2 + 0.6 * hum) * mine
        return (x, SHUT, SHUT) if mine == 1 else (SHUT, x, SHUT)

    def rest(self, m, s, t):
        return SHUT + 0.12 * S.fill(np.abs(SY) - 1.5) * (np.abs(SX + 128) < 30), SHUT + 0.12 * S.fill(np.abs(SY) - 1.5) * (np.abs(SX - 128) < 30), SHUT

    @staticmethod
    def name(card, m, s):
        """Said in turns: one says the title, the other the artist, letter after letter as one speaks."""
        first = card.beat < 14
        b, lines = (card.beat, S.set_name(card.title, 50)) if first else (card.beat - 14, card.artist and S.set_name(card.artist, 34))
        out, end, i = S.field(99.0), 12.5 if first else 9, 0
        for text, h, w, y in lines or ():
            for l, at, d in S.spell(text, h, 0, y, w, each=lambda l, n, k=i: S.Move(sy=float(max(0.0, spring(max(0.0, b - 0.22 * (l.i + k))) * (1 - S.ease(b, end - 0.6 + 0.03 * l.i, end)))))):
                out[at] = np.minimum(out[at], d)
            i += len(text.replace(" ", ""))
        return S.tint(S.fill(out) * (0.62 + 0.38 * m.pulse(0.4)), duo(s)[0 if first else 1])


# ── triangle: the singer ────────────────────────────────────────────────────────
def sing(m, s, t):
    """Opens from the tip like a mouth, note by note, and closes when the band answers."""
    v = t.a
    d = 1 - TRI_TIP
    w = v.reach((0.4, 0.7, 1.05))
    return v.say(0.5, 0.5) * block(d, w), 0.05 * t.b.say() * np.ones(TRI), v.say(0.3, 0.3) * block(d - w, 0.05)


def toss(m, s, t):
    """The ball runs along the edge above the booth and lands on the other side's arm."""
    out, ball = [], 0
    for v, side in ((t.a, 1), (t.b, -1)):
        fly = np.clip(v.start / 0.9, 0, 1)
        head = side * (1 - 2 * fly ** 0.8)
        behind = (TX - head) * side
        arm = (TRI_SIDE == (1 if side > 0 else 2)) * np.exp(-np.clip(v.start - 0.9, 0, None) / 0.5) * (fly >= 1)
        out.append(arm + np.exp(-np.clip(behind, 0, None) / 0.5) * (behind > 0) * (fly < 1))
        ball = ball + block(TX - head, 0.08) * (fly < 1)
    return *out, ball


def lips(m, s, t):
    """With the front: the edge over the booth speaks, the two arms answer with the back."""
    edge = TRI_SIDE == 0
    a = t.a.say() * np.where(edge, block(TX, t.a.reach()), 0.8 * block(TRI_TIP, 0.35 * t.a.reach()))
    b = ~edge * t.b.say() * block(1 - TRI_TIP, 0.75 * t.b.reach())
    return a, b, 0.6 * (a * t.a.tick(0.15) + b * t.b.tick(0.15))


def tug_ring(m, s, t):
    d = TX - pull(t)
    return (d > 0) * (0.25 + 0.6 * t.a.say()), (d < 0) * (0.25 + 0.6 * t.b.say()), block(d, 0.06)


def first_word(m, s, t):
    """Says the word that then travels; on the way back it hears it last."""
    home = t.swap
    age = (t.x - 3 if home else t.x) % 4
    word = words(s.turn, t.bar, 9)[np.clip((TX + 1) * 4.5, 0, 8).astype(int)]
    x = (0.25 + 0.75 * word) * np.exp(-age / 0.7) * (TRI_TIP <= 1.2 * spring(age))
    return (0.04 * word, x, 0.6 * x * np.exp(-age / 0.15)) if home else (x, 0.04 * word, 0.6 * x * np.exp(-age / 0.15))


def dashes(m, s, t):
    """Dashes of two colours, tooth by tooth like the strips."""
    ev = CELL % 2 == 0
    d = np.abs((TRI_RING * 18) % 1 - 0.5) * 2
    a, b = ev * block(d, t.a.reach(), 0.2) * t.a.say(tail=0.4), ~ev * block(d, t.b.reach(), 0.2) * t.b.say(tail=0.4)
    return a, b, 0.4 * (a * t.a.tick(0.15) + b * t.b.tick(0.15))


def corners(m, s, t):
    """One corner per note; the answer takes the middles of the sides."""
    a, b = (v.say(0.5, 0.5) * glow((TRI_RING * 3 - (v.n + v.next) - k + 1.5) % 3 - 1.5, 0.45 * spring(v.age) + 0.02) for v, k in ((t.a, 0), (t.b, 0.5)))
    return a, b, 0.5 * (a * t.a.tick(0.15) + b * t.b.tick(0.15))


def arms(m, s, t):
    """Left arm and right arm, the notes run down them to the tip."""
    out = []
    for v, side in ((t.a, 2), (t.b, 1)):
        out.append((TRI_SIDE == side) * v.say() * block(TRI_TIP, v.reach()) + 0.35 * (TRI_SIDE == 0) * v.say() * (TX > 0 if side == 2 else TX < 0))
    return *out, 0.7 * (out[0] * glow(TRI_TIP - t.a.reach(), 0.1) + out[1] * glow(TRI_TIP - t.b.reach(), 0.1))


def roar(m, s, t):
    """All of it at once, hot at every note, while the ceiling holds its breath."""
    v = t.a
    x = v.say(0.6, 0.5)
    return np.full(TRI, x), np.full(TRI, 0.06), 0.9 * v.tick(0.25) * np.exp(-v.end / 0.1) * (0.5 + 0.5 * TRI_TIP)


def bite(m, s, t):
    a, b, w = lips(m, s, t)
    return a + 0.06, b, 1.6 * w


def sling(m, s, t):
    a, b, w = toss(m, s, t)
    return a + 0.06 * (TX > 0), b + 0.06 * (TX < 0), w + 0.5 * (a ** 2 + b ** 2)


def volley(m, s, t):
    """Dashes run down both arms toward the crowd, the speaker's brighter."""
    d = np.where(TRI_SIDE == 0, np.abs(TX) * 1.5, TRI_TIP * 2)
    x = np.clip(1 - ((m.bar * 4 - d) % 1) / 0.5, 0, 1) ** 1.5
    a, b = (TX > 0) * x * (0.2 + t.a.say(0.8, 0.5)), (TX <= 0) * x * (0.2 + t.b.say(0.8, 0.5))
    return a, b, 0.7 * (a ** 3 + b ** 3)


class Triangle(Surface):
    scenes = [staticmethod(f) for f in (sing, toss, lips, tug_ring, first_word, dashes, corners, arms)]
    battles = [staticmethod(f) for f in (roar, bite, sling, volley)]

    def __init__(self):
        super().__init__((TRI,))

    def shout(self, m, s, t):
        v = t.a
        x = np.full(TRI, v.say(0.6, 0.05))
        left = TX > 0 if v.n == 2 else np.full(TRI, v.n == 0)
        return x * left, x * ~left, 0.7 * x * v.tick(0.15)

    def bang(self, m, s, t):
        on, k = chop(m)
        hit = np.exp(-m.since_drop / 0.6)
        side = TRI_SIDE == k % 3
        return side * (1 - hit), 0.15 * ~side * (1 - hit), hit + 0.8 * on * side * (1 - hit)

    def strobe(self, m, s, t):
        on, k = chop(m)
        return 0 * TX, 0 * TX, np.full(TRI, on)

    def build(self, m, s, t):
        """The song shrinks to the tip, over the heads of the crowd: a question nobody answers."""
        q = nearing(m, s)
        near = block(1 - TRI_TIP, 1.05 - 0.9 * q, 0.15) * (0.4 + 0.6 * q)
        a, b = near * (TX > -0.08) * (0.25 + 0.75 * t.a.say(0.5)), near * (TX <= -0.08) * (0.25 + 0.75 * t.b.say(0.5))
        return a, b, near * np.clip((q - 0.6) / 0.4, 0, 1) * block(1 - TRI_TIP, 0.25, 0.2)

    def solo(self, m, s, t):
        """Alone in the dark: a glow wanders from corner to corner with the tune."""
        v, mine = (t.a, 1.0) if s.turn % 3 == 0 else (t.b, 0.3)
        x = 0
        for n in range(max(0, v.n - 1), v.n + 1):
            hum = (1 - np.exp(-v.age / 0.5)) * np.exp(-v.age / 5) if n == v.n else np.exp(-v.age / 0.9)
            x = x + hum * glow((TRI_RING * 3 - (2, 2.6, 3.2, 2, 1.4)[n] + 1.5) % 3 - 1.5, 0.45)
        x = x * mine * np.exp(-v.end / 1.2) * (0.4 + 0.5 * m.mid)
        return (x, 0.02 + 0 * x, 0.3 * x ** 2) if mine == 1 else (0.02 + 0 * x, x, 0 * x)

    def rest(self, m, s, t):
        a, b = (0.15 * np.clip(np.sin(m.t * 0.7 + k), 0, 1) ** 2 for k in (0, np.pi))
        return a * glow(TX - 0.6, 0.5), b * glow(TX + 0.6, 0.5), 0 * TX


# ── heads: the horns ────────────────────────────────────────────────────────────
# Booth heads by angle: minus is the DJ's left. Beyond 45 they hit the side walls beside the crowd.
WALLS = np.array([-68, -61, -54, -46, 46, 54, 61, 68.0])
FAN = np.linspace(-64, 64, 8)
CROSS = np.array([58, 50, 42, 34, -34, -42, -50, -58.0])
BACK = np.array([-9, -6, -3, -1, 1, 3, 6, 9.0])             # straight rows on the back wall
PAIRS = np.array([-60, -64, -30, -33, 33, 30, 64, 60.0])    # neighbours land on one spot
POSES = WALLS, CROSS, FAN, PAIRS
LEFT = np.arange(8) < 4                                    # of the DJ
EYES = np.array([2.3, 1.5, -1.9, -2.7])                    # x on the wall behind the booth: two pairs of eyes
ROWX = np.array([2.2, 0.8, -0.9, -2.5])
WIDE = np.array([2.6, 2.0, -2.4, -3.0])
NOSE = np.array([0.5, 0.15, -0.2, -0.55])
FACES4 = EYES, ROWX, WIDE


def look_at(h, x, y=2.0):
    """Middle heads on the wall behind the booth. Above the DJ they must stay high."""
    y = np.where((x > -2.45) & (x < 1.75), np.maximum(y, 2.36), y)
    h.aim(MID, np.stack([x, y, np.full(4, -0.3)], 1))


class Movers:
    """Poses are still while lit; a voice moves to its next one while the other speaks."""

    def __init__(self):
        self.talk = Talk()
        self.white = False                                 # wheels were turned to white in the dark before a drop

    def draw(self, m, s, h):
        t = self.talk.read(m, s)
        a, b = gels(s)
        voice = np.zeros(12, int)
        voice[BOOTH] = 1
        h.dip[BOOTH] = 3
        level = s.level ** 0.6
        if s.mood == "rest":
            return
        if s.mood == "calm":
            return self.solo(m, s, t, h, a)
        if s.mood == "build":
            return self.build(m, s, t, h, a, b)
        scene = s.turn % 8
        if s.mood == "drop":
            scene = (0, 2, 1, 5)[(2 * m.drops - 2 + (m.since_drop >= 32)) % 4]
        pose = [POSES[(v.next + s.turn) % 4] for v in (t.a, t.b)]
        face = [FACES4[(v.next + s.turn) % 3] for v in (t.a, t.b)]
        gate = np.ones(12)
        if scene in (0, 2):                                # the wall in front asks, the horns answer
            h.az[BOOTH] = pose[1] if scene == 0 else BACK * (1 + t.b.next % 3)
            look_at(h, face[0])
        elif scene in (1, 3, 7):                           # left against right
            voice[BOOTH], voice[MID] = np.where(LEFT, 0, 1), (0, 0, 1, 1)
            h.az[BOOTH] = np.where(LEFT, pose[0], pose[1])
            look_at(h, np.r_[face[0][:2], face[1][2:]])
        elif scene == 4:                                   # the word starts in front and ends on the back wall
            home = t.swap
            h.az[BOOTH] = BACK * (1 + t.bar % 3)
            look_at(h, EYES)
            age = np.where(np.arange(12) < 8, t.x - (0 if home else 3), t.x - (3 if home else 0))
            gate = np.where(age >= 0, np.exp(-np.clip(age, 0, 9) / 0.5), 0)
        elif scene == 5:                                   # every other one, crossing
            voice[:] = np.arange(12) % 2
            h.az[BOOTH] = np.where(voice[BOOTH] == 0, FAN, -FAN)
            look_at(h, ROWX)
        elif scene == 6:                                   # a single spot hops
            voice[:] = np.where(np.isin(np.arange(12), (0, 1, 2, 3, 8, 9)), 0, 1)
            h.az[BOOTH] = WALLS
            look_at(h, EYES)
            for v, who in ((t.a, (0, 8, 2, 9, 1, 3)), (t.b, (7, 11, 5, 10, 6, 4))):
                gate[list(who)] = np.isin(np.arange(6), ((v.n + v.next) % 6, (v.n + v.next + 3) % 6))
        say = np.array([v.stab() for v in (t.a, t.b)])
        h.dim[:] = level * gate * (say[voice] if scene != 4 or t.shout else 1)
        for i in range(12):
            h.color[i] = (a, b)[voice[i]]
        h.gobo[MID] = ["open" if s.mood == "drop" else ("open", "dots", "open", "break")[s.turn % 4]] * 4
        if t.shout or s.mood == "drop" and m.since_drop < 4:
            self.all(m, s, t, h)

    def all(self, m, s, t, h):
        """Everybody: a wide fan on all walls, on the shared rhythm."""
        h.az[BOOTH] = FAN
        look_at(h, ROWX)
        h.dim[:] = s.level ** 0.6 * t.a.say(0.6, 0.1, 0.1)
        if s.strobe:
            h.dim[:], h.strobe[:] = 1, 0.42
        if self.white and m.since_drop < 4:
            h.color[:] = ["white"] * 12
        if s.mood == "drop":
            h.prism[MID] = True

    def build(self, m, s, t, h, a, b):
        """The spots close in: horns to the middle of the back wall, front ones over the DJ."""
        q = nearing(m, s)
        h.az[BOOTH] = WALLS * (1 - q) + BACK * 0.3 * q
        look_at(h, EYES * (1 - q) + NOSE * q)
        say = np.array([v.stab() for v in (t.a, t.b)])
        side = np.r_[np.where(LEFT, 0, 1), 0, 0, 1, 1]
        h.dim[:] = (0.25 + 0.75 * q) * say[side] * np.where(np.arange(12) < 8, m.to_drop > 4, 1)
        self.white = m.to_drop < 1.1
        if self.white:                                     # and be in place
            h.az[BOOTH] = FAN
            look_at(h, ROWX)
        for i in range(12):
            h.color[i] = "white" if self.white else (a, b)[side[i]]

    def solo(self, m, s, t, h, a):
        """One spot, slowly, over the wall behind the booth; or a far echo of it at the side."""
        v, mine = (t.a, 1.0) if s.turn % 3 == 2 else (t.b, 0.5)
        x = np.sin(2 * np.pi * m.bar / 16)
        look_at(h, np.full(4, 0.0) + np.array([2.3, 1.2, -0.9, -2.4]) - 0.5 * x, 2.1)
        h.az[BOOTH] = WALLS + 4 * x
        breath = (1 - np.exp(-v.start / 1.5)) * np.exp(-v.end / 1.0)
        h.dim[8 + (v.next // 2 + 1) % 4 if mine == 1 else (0, 7)[v.next // 2 % 2]] = mine * breath * 0.8
        h.color[:] = [a] * 12
        h.gobo[MID] = ["star"] * 4
