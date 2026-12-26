"""Forge: the room is a machine made of hot metal.

Patterns don't draw light, they *strike* metal: they return how hot each LED is hit right now
(a sharp mask), and how many beats it takes to cool. `Metal` keeps the heat, so every hit snaps on
in one frame and then cools by itself: white hot, accent, the palette's main colour, embers, black.
That one rule gives all patterns the same material and makes every change of pattern seamless.

    heat 0.2 ember   0.75 main colour, full   1.0 accent   1.4 white hot (drops only)

A pattern is a function of (q, m, s): q says where in the machine's cycle we are. To add one, write it
and put its name into a deck at the end of its section.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..colors import WHITE
from ..room import BOOTH, HEAD_XYZ, HEADS, LEDS, MID, STRIPS, TRI, TRI_RING, TRI_SIDE, U, Heads

NAME = "Forge"
ABOUT = "A machine: blocks and bars of light slam on with the beat and cool down like hot metal, with real darkness between."

MAIN, HOT, WHITE_HOT = 0.75, 1.0, 1.4


# ── the machine's clock ───────────────────────────────────────────────────────────────

@dataclass(slots=True)
class Step:
    k: int = 0            # strokes since this pattern began: one a beat, or one in two beats while it is heavy
    f: float = 0.0        # 0..1 through this stroke
    v: int = 0            # 0 in the first four bars of a phrase, 1 in the last four: the pattern's second gear
    n: int = 0            # how often this pattern has come round: lets it start the other way next time
    bar: float = 0.0      # bars since the pattern began
    beat: float = 0.0     # 0..4 in the bar
    b: float = 0.0        # beats per frame
    p: float = 0.0        # pressure, 0..1: how far this build has come


class Deck:
    """Deals patterns: the next one in the deck for this mood at every turn, so none comes twice in a row."""
    KIND = dict(rest="calm", calm="calm", groove="work", peak="work", build="build", drop="drop")

    def __init__(self, **decks):
        self.decks, self.dealt = decks, dict.fromkeys(decks, -1)
        self.now, self.start, self.q = (None, 0), 0.0, Step()
        self.road = self.built = 0.0             # beats from the start of the build to a drop we know, and in it so far

    def deal(self, m, s):
        kind = self.KIND[s.mood]
        if (kind, s.turn) != self.now:
            if kind == "build" != self.now[0]:
                self.road, self.built = m.to_drop, 0.0
            self.now, self.start = (kind, s.turn), float(round(m.bar))
            self.dealt[kind] += 1
        deck, i, q = self.decks[kind], self.dealt[kind], self.q
        q.n, q.bar = i // len(deck), max(0.0, m.bar - self.start)
        q.v, q.beat, q.b = int(q.bar % 8 >= 4), m.bar * 4 % 4, m.dt * m.bpm / 60
        # Tension is often high from the first beat of a build. A press that is shut at once has nothing left to do,
        # so count the way to a drop we know, and never close faster than in eight bars otherwise.
        self.built += q.b
        known = max(self.road, m.to_drop) < 200
        q.p = min(1.0, max(0.0, 1 - m.to_drop / max(self.road, 1))) if known else min(s.tension, self.built / 32)
        # Dubstep tempo walks in half time and picks up in second gear; a beat counted at 80 or 90 is half time already.
        rate = 0.5 if m.bpm > 160 else (0.5, 1)[q.v] if m.bpm > 131 else (1, 2)[q.v] if m.bpm < 100 else 1
        x = q.bar * 4 * rate
        q.k, q.f = int(x), x % 1
        return deck[i % len(deck)], q

    def coming(self, kind):
        """What will be dealt next for that mood."""
        return self.decks[kind][(self.dealt[kind] + 1) % len(self.decks[kind])]


class Metal:
    """Heat that stays in the LEDs after a strike."""

    def __init__(self, shape):
        self.h = np.zeros(shape, np.float32)

    def strike(self, hit, cool, q):
        self.h = np.maximum(hit, self.h * math.exp(-q.b / max(cool, 1e-3))).astype(np.float32)
        return self.h


def glow(h, c):
    """The colour of metal this hot, linear light."""
    warm, hot, white = (np.clip(x, 0, 1)[..., None] for x in (h / 0.45, (h - MAIN) / (HOT - MAIN), (h - HOT) / (WHITE_HOT - HOT)))
    ember = 0.6 * c.main + 0.4 * c.second
    col = ember + (c.main - ember) * warm
    col = col + (c.accent - col) * hot
    col = col + (WHITE - col) * white
    return col * np.clip(h / MAIN, 0, 1)[..., None] ** 2.2


class Slam:
    """The first bar of a drop, and the last beat of every eight bars of it."""

    def __init__(self):
        self.drops, self.late = 0, 0.0

    def beats(self, m):
        """Beats since the drop. One that was noticed late still gets its flash."""
        if m.drops != self.drops:
            self.drops, self.late = m.drops, m.since_drop if m.since_drop > 0.4 else 0.0
        return m.since_drop - self.late if m.since_drop < self.late + 0.4 else m.since_drop


def stutter(m):
    """Fast flashes, on the grid, never above ten a second: which one, and is it on."""
    n = next(n for n in (4, 3, 2, 1) if n * m.bpm / 60 < 9.6)
    x = m.bar * 4 * n
    return int(x), x % 1 < 0.45


def heavy(m):
    """Half time: dubstep and trap, and anything so fast that it is counted at half its speed."""
    return m.bpm > 131 or m.bpm < 100


def clang(m, q):
    """The snare: the third beat in half time, else two and four; harder when one is really heard."""
    on = (q.beat - 2) % 4 < 0.22 if heavy(m) else (q.beat - 1) % 2 < 0.22
    return on * (0.8 + 0.2 * m.hit("snare", 0.2))


def tap(m):
    """Any drum on top of the beat, for small parts only."""
    return HOT * (m.hit("snare", 0.08) > 0.35)


def ratchet(x, move=0.22):
    """Moves like a machine: a quick push into the next notch, then stands."""
    return math.floor(x) + min(1.0, (x % 1) / move) ** 0.6


# ── ceiling ───────────────────────────────────────────────────────────────────────────

ROW = np.arange(STRIPS)[:, None]
DEEP = np.minimum(ROW, 7 - ROW)                  # 0 first and last row .. 3 the two in the middle
A = np.abs(U)
CELL = np.arange(LEDS)[None, :] // 25            # eight plates in each row
SLOT = np.minimum(CELL, 7 - CELL)                # the same from the sides inward, 0..3
SEAM = (np.arange(LEDS)[None, :] % 25 > 1) & (np.arange(LEDS)[None, :] % 25 < 23)      # plates don't touch
DARK = np.zeros((STRIPS, LEDS), np.float32)


def pistons(q, m, s):
    """Rods shoot out of the middle to both walls, even rows, then odd rows. Second gear: from the walls inward."""
    out = min(1.0, q.f / 0.1) ** 0.7 * (1 - np.clip((q.f - 0.18) / 0.5, 0, 1) ** 1.5)
    a = 1 - A if q.v else A
    mine = ROW % 2 == (q.k + q.n) % 2
    reach = np.where(mine, 0.1 + 0.9 * out, 0.1)
    return np.where(a < reach, np.where(a > reach - 0.07, HOT, 0.6), 0), 0.1


def stack(q, m, s):
    """Loads the room two rows at a time, four strokes to full, then lets go."""
    n = q.k % 4
    pair = ROW // 2 if (q.v + q.n) % 2 == 0 else 3 - ROW // 2
    new = (pair == n) * (q.f < 0.25) * (HOT if n == 3 else MAIN)
    return SEAM * np.maximum(new, (pair < n) * 0.42), 0.8


def conveyor(q, m, s):
    """Two plates a row on belts that push on by one notch a stroke, neighbours against each other."""
    x = ratchet(q.k + q.f) / 4
    way = np.where(ROW % 2 == q.n % 2, 1, -1)
    size = 0.5 if q.v == 0 else 0.25
    on = (A * way * 0.5 - x * (1 + q.v)) % (size * 2 - (0 if q.v else 0.25)) < size * 0.62
    return on * (MAIN if q.f < 0.2 else 0.4), 0.45


def hammer(q, m, s):
    """One block over the crowd falls on the one. The snare clangs on the rim."""
    block = (DEEP >= 2) & (A < 0.62) if q.v == 0 else (DEEP == 3) | (DEEP == 2) & (A < 0.3)
    rim = (A > 0.8) if q.v == 0 else (DEEP == 0)
    one = (q.beat < 0.25) * (HOT if q.bar % 2 < 1 else MAIN)
    return np.maximum(block * one, rim * clang(m, q)), 0.9


def press(q, m, s):
    """The first and the last row march at each other and meet over the crowd."""
    n = q.k % 4
    inward = (q.v + q.n) % 2 == 0
    row = DEEP == n if inward and n < 3 else DEEP >= 2 if inward else DEEP == 3 - n
    return row * (q.f < 0.3) * (HOT if n == 3 else MAIN), 0.7 if q.v else 0.45


def rails(q, m, s):
    """Lines down the whole length of the room jump from the walls to the middle, notch by notch."""
    n = q.k % 4
    n = n if (q.k // 4 + q.n) % 2 == 0 else 3 - n
    line = SLOT == n if q.v else np.abs(A - (0.96 - 0.3 * n)) < 0.045
    return np.maximum(line * (0.7 if q.f > 0.2 else HOT), (A > 0.97) * 0.4), 0.3


def tread(q, m, s):
    """A chessboard of plates turns over on every stroke; big plates first, then small ones."""
    a, b = (SLOT, DEEP) if q.v else (SLOT // 2, DEEP // 2)
    return SEAM * ((a + b) % 2 == (q.k + q.n) % 2) * (q.f < 0.25) * MAIN, 0.6


def vault(q, m, s):
    """Four frames, one inside the other, down the room: a door opens, or shuts."""
    frame = np.minimum(DEEP, ((1 - A) * 4).astype(int).clip(0, 3))
    n = q.k % 4 if (q.v + q.n) % 2 else 3 - q.k % 4
    return np.maximum((frame == n) * (q.f < 0.3) * MAIN, (frame == n) * (A > 0.9) * tap(m)), 0.4


def scanner(q, m, s):
    """One bar of light marches through the room twice a stroke and leaves embers behind."""
    n = int((q.k + q.f) * 2) % 14
    n = n if n < 8 else 14 - n
    row = ROW == n if q.v == 0 else (ROW == n) & (U > 0) | (ROW == 7 - n) & (U <= 0)
    return row * (HOT if q.f < 0.2 else 0.72), 0.8


def anvil(q, m, s):
    """Half time, full weight: all plates down on the one, the outer frame on the snare."""
    x = q.beat % (4 if heavy(m) else 2)          # house gets its weight on one and three
    down = (x < 0.3) * np.where((SLOT + DEEP) % 2 == int(q.bar) % 2, 1.25 if q.bar % 4 < 1 and q.beat < 1 else 0.84, 0.65)
    frame = ((DEEP == 0) & heavy(m) | (SLOT == 0)) * clang(m, q) * 1.1
    if int(q.bar) % 4 == 3 and q.beat >= 2:      # picks itself up for the next four: frames close in eighths
        return (np.minimum(DEEP, SLOT) == int(q.beat * 2) - 4) * HOT, 0.12
    return SEAM * np.maximum(down, frame), 0.6


MASKS = [np.isin(SLOT, x) for x in ((0, 3), (1, 2), (0, 1), (2, 3), (0, 2), (1, 3), (0, 1, 2, 3), ())]
SHUTTERS = ((6, 1, 0, 1, 2, 3, 7, 7), (6, 7, 4, 5, 6, 2, 3, 7))


def shutters(q, m, s):
    """Columns as long as the room open and shut on eighths. All open on the one, all shut before the next."""
    x = m.bar * 8 % 8
    on = MASKS[SHUTTERS[q.v][int(x)]]            # half the room each time: it moves, it doesn't flicker
    return SEAM * on * (1.15 if x < 0.5 else 0.75), 0.06


def pump(q, m):
    """0 shut .. 1 wide open: runs on the grid and changes gear within the bar, as wobbles do; the bass sets the stroke."""
    x = q.beat * ((0.5, 0.5, 1, 1), (1, 1, 0.5, 0.5))[q.v][int(q.beat)] % 1
    return min(1.0, x / 0.2) ** 0.7 * (1 - max(0.0, x - 0.4) / 0.6) * (0.45 + 0.55 * m.bass)


def bellows(q, m, s):
    """Wobble bass: the whole ceiling is pumped open from the middle, or from the walls, as far as the bass is strong.
    Shut means black."""
    w = pump(q, m)
    a = A if (q.bar % 2 < 1) == (q.n % 2 == 0) else 1 - A
    return (a < w) * np.where(a > w - 0.09, HOT, 0.66), 0.07


def crusher(q, m, s):
    """Rows race at each other in eighths and hit in the middle on one and three."""
    n = int(m.bar * 8) % 4
    hit = m.bar * 8 % 4 < 0.5
    if q.v:                                      # sideways: walls crush the crowd
        return np.maximum(SEAM * (SLOT == (n - 1) % 4) * MAIN, hit * (A < 0.12) * 1.25), 0.1
    return np.maximum((DEEP == (n - 1) % 4) * MAIN, hit * (DEEP == 3) * 1.25), 0.1


def gears(q, m, s):
    """Quarters of the ceiling bang crosswise on the beat; two teeth bite once more on the eighth."""
    x = q.beat
    on = ((U > 0) ^ (ROW > 3)) == int(x) % 2
    if x % 1 >= 0.5:
        return SEAM * on * (SLOT == 3 - 3 * q.v) * (x % 1 < 0.7) * 0.6, 0.2
    return SEAM * on * (x % 1 < 0.25) * (HOT if x < 1 else 0.85), 0.35


def push(q, m):
    """The pulse of a build: every other bar half, then on every beat."""
    return m.pulse(0.3, every=4 if q.p < 0.25 else 2 if q.p < 0.6 else 1)


def doors(q, m, s):
    """Build: two doors close on the middle, a notch at a time; what is left gets hotter."""
    w = 1 - 0.92 * math.floor(q.p * 16) / 16
    fresh = np.abs(A - w - 0.03) < 0.03
    return np.where(A < w, 0.25 + 0.2 * q.p + 0.35 * push(q, m), 0) + fresh * HOT, 0.3


def crush(q, m, s):
    """Build: rows go out from both ends of the room until two are left, then those shrink."""
    n = min(3, int(q.p * 4.5))
    w = 1.0 if q.p < 0.7 else 1 - 0.9 * math.floor((q.p - 0.7) / 0.3 * 8) / 8
    beat = push(q, m)
    return (A < w) * np.where(DEEP == n, 0.5 + 0.45 * beat, (DEEP > n) * (0.2 + 0.25 * beat)), 0.4


def retreat(q, m, s):
    """Build: the room empties toward the booth. A runner knocks out one row after the other."""
    x = q.p * 7.99
    last = 7 - int(x)
    run = int(m.bar * 4 * (1 if q.p < 0.5 else 2)) % (last + 1)          # from the booth to the last row, again and again
    return np.maximum((ROW <= last) * (0.22 + 0.25 * q.p), np.maximum((ROW == run) * MAIN, (ROW == last) * (0.6 + 0.4 * push(q, m)))), 0.5


EMBERS = np.random.default_rng(7).random((2, STRIPS, 4))[:, :, np.minimum(np.arange(LEDS) // 25, 7 - np.arange(LEDS) // 25)]


def embers(m, much=0.16, seed=0):
    """A few plates glow and die down, each at its own pace, never on the beat."""
    x = (EMBERS[0] * 9 + m.t * (0.05 + 0.06 * EMBERS[1])) % 1
    return SEAM * (0.5 * much / 0.16) * np.sin(np.pi * np.clip(x / 0.35, 0, 1))


def scan(x, half=0.75):
    """One bar across the room at row x, sliding smoothly between the strips."""
    return np.sqrt(np.clip(1 - np.abs(ROW - x) / (half * 2), 0, 1)) * np.ones(LEDS)


def idle_bar(q, m, s):
    """Calm: one bar crosses the room and comes back, four bars each way."""
    x = (1 - math.cos(2 * math.pi * m.phase(32))) / 2 * 7
    return np.maximum(embers(m, 0.18), 0.76 * scan(x)), 0.4


def idle_line(q, m, s):
    """Calm: one thin line down the whole room, slowly from wall to wall."""
    x = -math.cos(2 * math.pi * m.phase(32)) * 0.95
    return np.maximum(embers(m, 0.16), 0.9 * (np.abs(U - x) < 0.06)), 0.8


def pilots(q, m, s):
    """Calm: only the ends of the rows are lit, one pair after the other wakes up."""
    n = int(m.bar * 2) % 8
    return (A > 0.88) * np.where(ROW == n, 0.88, 0.3) + (ROW == n) * (A <= 0.88) * 0.34, 1.6


class Ceiling:
    def __init__(self):
        self.deck = Deck(calm=(idle_bar, idle_line, pilots),
                         work=(pistons, press, tread, rails, hammer, scanner, stack, vault, conveyor),
                         build=(doors, retreat, crush),
                         drop=(anvil, bellows, shutters, crusher, gears))
        self.metal, self.slam = Metal((STRIPS, LEDS)), Slam()

    def draw(self, m, s):
        pattern, q = self.deck.deal(m, s)
        hit, cool = pattern(q, m, s)
        b = self.slam.beats(m)
        if s.mood == "drop":
            if b < 4:
                hit, cool = self.first_bar(b, m)
            elif s.strobe:                       # last beat of eight bars: the flashes close in
                i, on = stutter(m)
                hit, cool = on * (DEEP >= i % 4) * 1.25, 0.06
        elif s.mood == "build" and m.to_drop < 4:
            hit, cool = self.last_bar(m)
        elif s.mood in ("groove", "peak"):
            hit = self.fault(hit, q)
        gain = min(1.0, 0.3 + 0.75 * s.level)
        return glow(self.metal.strike(hit, cool, q), s.colors) * gain

    @staticmethod
    def first_bar(b, m):
        """Everything at once, white, and it cools for two beats. Then rows flash against each other."""
        if b < 0.35:
            return DARK + WHITE_HOT, 1.3
        if b < 2:
            return DARK, 1.3
        i, on = stutter(m)
        return on * (ROW % 2 == i % 2) * (1.2 if b < 3 else WHITE_HOT), 0.07

    @staticmethod
    def last_bar(m):
        """Before a drop we know: only a spine is left, and each beat takes a piece of it. Then the conductor turns us off."""
        left = math.ceil(m.to_drop - 1)          # 3, 2, 1
        return (A < 0.05) * (DEEP >= 3 - left) * (HOT if m.bar * 4 % 1 < 0.5 else 0.8), 0.1

    @staticmethod
    def fault(hit, q):
        """The symmetry breaks on purpose: for the last beat of four bars half the machine fails, for the last of eight nearly all."""
        n = int(q.bar)
        if n % 4 == 3 and q.beat >= 3:
            return hit * (U > 0 if (n // 4) % 2 == q.n % 2 else U < 0) if n % 8 < 4 else (DEEP == 0) * (q.beat < 3.2) * HOT
        return hit


# ── triangle: the warning sign ────────────────────────────────────────────────────────

FROM_BACK = np.abs((TRI_RING - 1 / 6 + 0.5) % 1 - 0.5) * 2         # 0 middle of the booth edge, 1/3 its corners, 1 the tip
CORNER = np.abs((TRI_RING * 3 + 0.5) % 1 - 0.5) * 2                # 0 at a corner, 1 in the middle of a side
RUN = TRI_RING * 3 % 1                                             # along each side


def sign(q, m, s):
    """The whole sign on the one; its corners on the snare."""
    return np.maximum((q.beat < 0.25) * MAIN, (CORNER < 0.35) * clang(m, q)), 0.9


def hazard(q, m, s):
    """Warning tape: hard dashes that push toward the tip."""
    return np.where((FROM_BACK * 5 - ratchet(q.k + q.f) / 2) % 1 < 0.5, 0.62 if q.f > 0.2 else HOT, 0), 0.1


def ram(q, m, s):
    """Fills from the booth to the tip in four strokes and hits the tip."""
    n = q.k % 4
    full = FROM_BACK < (n + min(1, q.f / 0.15)) / 3
    return np.where(full, 0.55, 0) + (FROM_BACK > 0.8) * (n == 3) * (q.f < 0.3) * 0.5, 0.25


def sides(q, m, s):
    """Side after side, then all three."""
    n = q.k % 4
    return ((TRI_SIDE == n % 3) | (n == 3)) * (q.f < 0.3) * (HOT if n == 3 else MAIN), 0.45


def bolts(q, m, s):
    """Corners against middles."""
    on = (CORNER < 0.4) if q.k % 2 == q.v else (CORNER > 0.7)
    return on * (HOT if q.f < 0.2 else 0.62), 0.12


def notch(q, m, s):
    """All lit but one black gap that jumps on."""
    gap = np.abs((TRI_RING - (q.k * (1 if q.v == 0 else 4) % 12 + 0.5) / 12 + 0.5) % 1 - 0.5) < 0.07
    return ~gap * (0.72 if q.f < 0.2 else 0.5), 0.1


def drop_sign(q, m, s):
    """The sign with full weight: white hot on the one, corners on the snare, quiet eighths along the edges."""
    tick = (CORNER > 0.88) * (m.bar * 8 % 1 < 0.4) * 0.6
    return np.maximum(np.maximum((q.beat < 0.3) * 1.2, (CORNER < 0.5) * clang(m, q) * 1.2), tick), 0.6


def drop_rotor(q, m, s):
    """One side at a time, in eighths."""
    n = int(m.bar * 8) * (1 if q.v == 0 else 2)
    return ((TRI_SIDE == n % 3) | (q.beat < 0.3)) * (HOT if q.beat < 0.3 else 0.85), 0.05


def drop_gauge(q, m, s):
    """The wobble drives the light from the booth to the tip."""
    w = pump(q, m)
    return np.where(FROM_BACK < w, np.where(FROM_BACK > w - 0.1, HOT, MAIN), 0), 0.07


def drop_hazard(q, m, s):
    x = ratchet(m.bar * 8, 0.4) * (1 if int(q.bar) % 2 == 0 else -1)
    return np.where((FROM_BACK * 6 - x / 2) % 1 < 0.5, HOT if q.beat % 2 < 0.3 else MAIN, 0), 0.06


def furnace(q, m, s):
    """Build: glows from the booth forward as the pressure rises, the front edge burns."""
    x = q.p * 1.02
    return np.where(FROM_BACK < x, 0.3 + 0.2 * q.p + 0.25 * push(q, m), 0) + (np.abs(FROM_BACK - x) < 0.03) * 0.5, 0.15


def pilot(q, m, s):
    """Calm: the tip glows like a standby lamp."""
    return np.clip(1 - (1 - FROM_BACK) / 0.35, 0, 1) * (0.62 + 0.2 * math.sin(2 * math.pi * m.phase(16))), 0.5


def patrol(q, m, s):
    """Calm: a short bar walks round the sign, eight bars a round."""
    d = np.abs((TRI_RING - m.phase(32) + 0.5) % 1 - 0.5)
    return np.maximum((d < 0.05) * 0.85, (CORNER < 0.1) * 0.45), 1.0


class Triangle:
    def __init__(self):
        self.deck = Deck(calm=(pilot, patrol), work=(hazard, sign, bolts, ram, sides, notch), build=(furnace,),
                         drop=(drop_sign, drop_gauge, drop_rotor, drop_hazard))
        self.metal, self.slam = Metal(TRI), Slam()

    def draw(self, m, s):
        pattern, q = self.deck.deal(m, s)
        hit, cool = pattern(q, m, s)
        b = self.slam.beats(m)
        if s.mood == "drop" and (b < 4 or s.strobe):
            i, on = stutter(m)
            hit, cool = ((b < 0.35) * WHITE_HOT, 0.8) if b < 2 else (on * (TRI_SIDE == i % 3) * 1.3, 0.06)
        elif m.to_drop < 4 and s.mood == "build":
            hit, cool = (FROM_BACK > 0.7 + 0.075 * (4 - m.to_drop)) * (HOT if m.bar * 4 % 1 < 0.5 else MAIN), 0.1
        hit = np.broadcast_to(np.asarray(hit, np.float32), TRI)
        return glow(self.metal.strike(hit, cool, q), s.colors) * min(1.0, 0.35 + 0.7 * s.level)


# ── heads: formations ─────────────────────────────────────────────────────────────────
# A formation is where all twelve point. It stands still. Changing it happens in the dark.
# The booth heads cross the middle of the room: straight out to their own side the edge of the raised ceiling cuts them.

def formation(booth, front):
    h = Heads()
    h.aim(BOOTH, booth)
    h.aim(MID, front)
    return h.az, h.dip


def wall_z(z, y=2.05):
    """Heads cross over: each half of the bar lights the opposite side wall, a ladder of spots at these z."""
    return [(-3.4, y, a) for a in z] + [(2.95, y, a) for a in z[::-1]]


def back(xs, y=2.0):
    return [(x, y, 9.0) for x in xs]


FRONT = dict(four=[(2.7, 1.75, 0), (1.0, 2.37, -0.3), (-1.0, 2.37, -0.3), (-3.1, 1.75, -0.3)],
             two=[(1.0, 2.37, -0.3), (1.0, 2.37, -0.3), (-1.0, 2.37, -0.3), (-1.0, 2.37, -0.3)],
             wide=[(2.7, 2.0, 0), (2.7, 1.5, 0), (-3.1, 1.5, -0.3), (-3.1, 2.0, -0.3)],
             floor=[(x, 0, z) for x, z in ((1.5, 5.4), (0.6, 5.0), (-0.7, 5.0), (-1.6, 5.4))])
PHALANX = formation(back(HEAD_XYZ[BOOTH, 0]), FRONT["four"])
LADDER = formation(wall_z((5.0, 6.0, 7.0, 8.0)), FRONT["two"])
FANNED = formation(back(np.linspace(-3.1, 2.7, 8)), FRONT["wide"])
VISE = formation(back([-3.0] * 4 + [2.6] * 4), FRONT["four"])
WELD = formation(back([-0.2] * 8), FRONT["two"])
GATE = formation(wall_z((5.2, 5.2, 7.4, 7.4)), FRONT["wide"])
PITS = formation(back((-2.6, -2.6, -1.2, -1.2, 0.8, 0.8, 2.2, 2.2)), FRONT["floor"])

PAIR = np.array([0, 1, 2, 3, 3, 2, 1, 0])        # booth heads from the outside inward
MPAIR = np.array([0, 1, 1, 0])


def shut(f, hold=0.3, cool=0.2):
    """A shutter: open for a while, then the lamp dies away."""
    return 1.0 if f < hold else math.exp(-(f - hold) / cool)


def lock_on(q, m, s):
    """Only the four in the middle: spots locked on the front wall, one more each stroke."""
    n = q.k % 4
    return np.zeros(8), np.where(np.array([0, 2, 3, 1]) <= n, 0.8, 0) * (1 if n < 3 else shut(q.f, 0.6))


def pairs(q, m, s):
    n = q.k % 4 if (q.k // 4) % 2 == 0 else 3 - q.k % 4
    return (PAIR == n) * shut(q.f), (q.k % 2 == 1) * shut(q.f) * np.ones(4) * 0.8


def odds(q, m, s):
    x = np.arange(8) % 2 == q.k % 2
    return x * shut(q.f, 0.2) * 0.8, (MPAIR == q.k % 2) * 0.9


def one_shot(q, m, s):
    """All of them, once a bar. The front wall answers on the snare."""
    c = (q.beat - 2) % 4
    return np.full(8, shut(q.beat, 0.5, 0.35)), np.full(4, shut(c, 0.5, 0.35))


def halves(q, m, s):
    left = np.arange(8) < 4
    return (left == (q.k % 2 == 0)) * shut(q.f, 0.5), ((np.arange(4) < 2) != (q.k % 2 == 0)) * shut(q.f, 0.5)


def eighths(q, m, s):
    x = m.bar * 8
    order = (0, 2, 1, 3)[int(x) % 4]
    return (PAIR == order) * 0.9, (MPAIR == int(x / 2) % 2) * 0.9


def slams(q, m, s):
    """On one and three, all; the front wall holds in between."""
    f = q.beat % 2
    return np.full(8, shut(f, 0.35, 0.3)), np.full(4, 0.9 * (f > 1))


def steady(q, m, s):
    """Calm: two spots stand on the front wall, almost asleep."""
    return np.zeros(8), np.array([0, 1, 1, 0]) * (0.4 + 0.12 * math.sin(2 * math.pi * m.phase(16)))


def closing(q, m, s):
    """Build: the outer heads give up first, the rest beats faster."""
    return (PAIR >= int(q.p * 4)) * push(q, m) * (0.3 + 0.6 * q.p), np.full(4, 0.2 + 0.5 * q.p)


class Movers:
    def __init__(self):
        self.deck = Deck(calm=((PHALANX, steady), (LADDER, steady)),
                         work=((PHALANX, lock_on), (LADDER, pairs), (FANNED, one_shot), (PITS, odds), (VISE, halves), (GATE, pairs)),
                         build=((VISE, closing), (PHALANX, closing)),
                         drop=((PHALANX, slams), (WELD, one_shot), (LADDER, eighths), (GATE, halves), (FANNED, eighths)))
        self.slam, self.at = Slam(), None

    def draw(self, m, s, heads):
        ((az, dip), shutter), q = self.deck.deal(m, s)
        b = self.slam.beats(m)
        booth, mid = shutter(q, m, s)
        gain = min(1.0, 0.2 + 0.8 * s.level)
        heads.dim[BOOTH], heads.dim[MID] = np.asarray(booth) * gain, np.asarray(mid) * gain
        heads.az[:], heads.dip[:] = az, dip
        heads.paint(BOOTH, s.colors.heads[0])
        heads.paint(MID, s.colors.heads[1])
        if s.mood == "drop" and b < 4:
            heads.dim[:] = shut(b, 0.5, 0.5) if b < 2 else 1
        if s.strobe and b > 2:
            heads.dim[:], heads.strobe[:] = 1, 0.38
        if s.mood == "build" and m.to_drop < 4:              # get into place for the drop while nobody sees it
            heads.dim[BOOTH] = 0
            move = np.arange(HEADS) < (8 if m.to_drop > 1 else HEADS)
            heads.az[move], heads.dip[move] = (x[move] for x in self.deck.coming("drop")[0])
        heads.dim *= self.arrived(heads.az, heads.dip, m.dt)

    def arrived(self, az, dip, dt):
        """1 for each head that stands where it should, 0 while it is on its way: nobody sees them move."""
        want = np.stack([az, dip])
        if self.at is None:
            self.at = want.copy()
        speed = np.array([[185.0] * 8 + [220.0] * 4, [11.5] * 8 + [170.0] * 4]) * dt
        self.at += np.clip(want - self.at, -speed, speed)
        return (np.abs(want - self.at).max(0) < 0.8).astype(float)
