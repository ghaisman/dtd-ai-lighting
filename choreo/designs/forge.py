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

from .. import screen as S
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


# ── screen: the work itself ───────────────────────────────────────────────────────────
# The ceiling is what the blows look like from far away; here one sees them fall. The decks have the same order as the
# ceiling's, so that a stroke up there and one here are the same stroke. Lengths in pixels, see choreo/screen.py.

SX, SY = S.full(S.X), S.full(S.Y)
SA = np.abs(SX)
PLATE = np.arange(S.W)[None, :] // 64                # eight plates, as in a row of the ceiling
PSLOT = np.minimum(PLATE, 7 - PLATE)
PSEAM = S.fill(np.abs(SX % 64 - 32) - 29)
CRUST = S.clouds(S.X / 13, S.Y / 9, 0.3, seed=11, octaves=2)         # metal doesn't cool evenly
FRAME = np.minimum(256 - SA, (32 - np.abs(SY)) * 1.0)               # how far inside the screen's border
NONE = np.zeros((S.H, S.W), np.float32)


def saw(x, step=64.0):
    """Teeth, 0..1."""
    return np.abs((x / step + 0.5) % 1 - 0.5) * 2


def rods(q, m, s):
    """Four rods shoot out of the middle, two and two."""
    out = min(1.0, q.f / 0.1) ** 0.7 * (1 - np.clip((q.f - 0.18) / 0.5, 0, 1) ** 1.5)
    a = 256 - SA if q.v else SA
    rod = ((S.H / 2 - SY) // 16).astype(int)
    mine = rod % 2 == (q.k + q.n) % 2
    reach = np.where(mine, 18 + 242 * out, 18)
    return S.fill(np.abs(SY % 16 - 8) - 4.5) * np.where(a < reach, np.where(mine & (out > 0.05) & (a > reach - 18 - 60 * (q.f < 0.1)), HOT, 0.3 + 0.28 * mine), 0), 0.1


def jaws(q, m, s):
    """Two rows of teeth come together, a notch a stroke, and bite."""
    n = q.k % 4
    gap = (26, 17, 8, 0)[n] * (1 - 0.12 * min(1, q.f * 6))
    tooth = (saw(S.X[0] + 16 * q.n) - 0.5) * 20
    d = np.minimum(np.abs(SY - tooth - gap), np.abs(SY - tooth + gap))
    return S.fill(d - (3.5 if n == 3 else 2)) * (q.f < 0.3) * (1.12 if n == 3 else 0.8), 0.7 if n == 3 else 0.45


def flips(q, m, s):
    """Plates turn over."""
    top = SY > 0
    on = ((PSLOT // (1 if q.v else 2)) + top + q.k + q.n) % 2 == 0
    return PSEAM * S.fill(np.abs(np.abs(SY) - 16) - 13) * on * (q.f < 0.25) * MAIN, 0.5


def posts(q, m, s):
    """Nearly dark: two posts walk in from the sides, and the drums tick between them."""
    n = q.k % 4
    n = n if (q.k // 4 + q.n) % 2 == 0 else 3 - n
    return np.maximum(S.fill(np.abs(SA - (232 - 64 * n)) - 5) * (0.7 if q.f > 0.2 else HOT), S.fill(np.maximum(SA - 40, np.abs(SY) - 1.5)) * tap(m)), 0.25


def billet(q, m, s):
    """A block of hot metal under the hammer: every stroke makes it flatter and longer."""
    n = q.k % 4
    push = min(1.0, q.f / 0.08)
    wide, high = (lambda a, b: (a[0] + (b[0] - a[0]) * push, a[1] + (b[1] - a[1]) * push))(*((90, 56), (140, 40), (230, 25), (350, 15), (500, 6))[n:n + 2])
    d = S.box(0, 0, wide, high, 4)
    new = HOT if q.f < 0.18 else MAIN - 0.18 * q.f
    return np.maximum(S.fill(d) * new, S.stroke(d + 1.5, 3) * (1.2 if q.f < 0.12 else 0.7)), 0.12


def cutter(q, m, s):
    """One blade of light goes through the metal from side to side; the cut stays hot behind it."""
    def at(k):
        x = ratchet(k * 2, 0.4) % 14
        return ((x if x < 7 else 14 - x) / 7 * 2 - 1) * 236
    x, was = at(q.k + q.f), at(max(0.0, q.k + q.f - 1.5 * q.b))
    return np.maximum(S.fill(np.maximum(min(x, was) - SX, SX - max(x, was)) - 6) * (HOT if q.f < 0.2 else 0.8), S.fill(np.maximum(np.abs(SX - x) - 20, np.abs(SY) - 2)) * 0.9), 0.9


def load(q, m, s):
    """Four slabs, one a stroke, then all of it goes."""
    n = q.k % 4
    x = SX + SY * 0.7
    slab = np.clip((x + 256) // 128, 0, 3).astype(int)
    slab = slab if (q.v + q.n) % 2 == 0 else 3 - slab
    face = S.fill(np.abs(np.clip(x, -255, 255) % 128 - 64) - 55) * S.fill(np.abs(SY) - 24)
    return face * np.maximum((slab == n) * (q.f < 0.25) * (HOT if n == 3 else MAIN), (slab < n) * 0.4), 0.7


def frames(q, m, s):
    """Four frames in each other: a door opens, or shuts."""
    n = q.k % 4 if (q.v + q.n) % 2 else 3 - q.k % 4
    d = S.box(0, 0, 500 - 112 * n, 60 - 14 * n)
    return S.stroke(d, 4.5) * (q.f < 0.3) * (HOT if q.f < 0.1 else MAIN), 0.4


def tape(q, m, s):
    """Warning tape pushes on by one notch a stroke."""
    way = 1 if q.n % 2 == 0 else -1
    x = ratchet(q.k + q.f) / 2 * way
    band = S.fill(np.abs(SY) - (12 if q.v == 0 else 26))
    return S.stripes((SX * np.sign(SX if q.v else 1) + SY * way) / 60 - x, 0.5) * band * (0.72 if q.f < 0.2 else 0.42), 0.12


def plate_glow(age, seed, spread=1.0):
    """A plate that was hit in the middle and breaks: (heat, how open the cracks are)."""
    which, edge, at = S.shards(46, seed, 1.3)
    late = np.abs(at[:, 0]) / 256 * 0.25 * spread
    own = 0.55 + 0.9 * S.dice(40 + seed, len(at))
    a = np.maximum(0, age - late)
    heat = np.exp(-a / own) * (age >= late)
    return heat[which] * S.fill(1.2 + 5 * min(1.0, age / 2.5) - edge), which


def broken(q, m, s):
    """Full weight on the one: the whole plate cracks and its pieces cool one by one. The snare hits its ends."""
    x = q.beat % (4 if heavy(m) else 2)
    heat, which = plate_glow(x, 3 + int(q.bar) % 4)
    rim = (SA > 150) * clang(m, q) * (0.75 + 0.3 * S.dice(9, 46)[which])
    return np.maximum(heat * (1.25 if q.beat < 1 and q.bar % 4 < 1 else 0.95), rim * S.fill(3 - S.shards(46, 3 + int(q.bar) % 4, 1.3)[1])), 0.12


def maw(q, m, s):
    """Wobble bass: the furnace door is pumped open as far as the bass is strong. Behind it frame after frame goes down."""
    w = pump(q, m)
    r = np.maximum(SA / 8, np.abs(SY)) / 32
    inside = S.stripes(S.depth(4, 8.0) * 2.2 - m.bar * 2, 0.45) * 0.62
    return np.where(r < w, np.where(r > w - 0.12, HOT, inside), 0), 0.07


def blinds(q, m, s):
    """The ceiling's shutters, plate for plate."""
    x = m.bar * 8 % 8
    return PSEAM * MASKS[SHUTTERS[q.v][int(x)]][:1, 12::25].repeat(64, 1) * (1.0 if x < 0.5 else 0.72), 0.06


def collide(q, m, s):
    """Two wedges race at each other in eighths and hit in the middle on one and three."""
    n = int(m.bar * 8) % 4
    hit = m.bar * 8 % 4 < 0.5
    tip = SA + np.abs(SY) * 1.1
    at = (0, 215, 150, 80)[n]
    return np.maximum((n > 0) * S.fill(np.abs(tip - at) - 22) * MAIN, hit * np.maximum(S.fill(SA + np.abs(SY) * 3 - 110) * 1.3, S.fill(np.abs(SY) - 2) * HOT)), 0.12


def _gear(x, y, r, teeth):
    a, d = np.arctan2(SY - y, SX - x) / (2 * math.pi) * teeth, np.hypot(SX - x, SY - y)
    return a, d, r


GEARS = _gear(-118, -58, 96, 18), _gear(118, 58, 96, 18)


def cogs(q, m, s):
    """Two wheels bigger than the screen turn by one tooth a beat, against each other."""
    x, out = ratchet(m.bar * 4, 0.18), NONE
    for i, (a, d, r) in enumerate(GEARS):
        tooth = S.stripes(a + (x + 0.25 if i else -x), 0.5)
        mine = int(m.bar * 4) % 2 == i
        rim = S.fill(np.abs(d - r + 7) - 5) + tooth * S.fill(np.abs(d - r - 7) - 8)
        spoke = S.stripes((a + (x if i else -x)) / 3, 0.22) * (d < r - 12) * (d > 22)
        out = np.maximum(out, np.minimum(rim, 1) * (HOT if mine and q.beat % 1 < 0.2 else 0.62) + spoke * 0.34)
    return out, 0.08


def gate(q, m, s):
    """Build: two doors with teeth close, a notch at a time, on metal that boils hotter and hotter."""
    x = SA - 256 * (1 - 0.92 * math.floor(q.p * 16) / 16) + 9 * np.sign(SX) * (saw(S.Y, 32.0) - 0.5)
    melt = S.smoke(S.X / 44 + m.t * 0.15, S.Y / 18 - m.t * 0.4, m.t * 0.5, 21)
    return S.fill(x) * (0.16 + 0.26 * q.p + 0.3 * push(q, m)) * np.clip(melt * 3.4 - 0.75, 0.25, 1.7) + S.fill(np.abs(x - 3) - 3) * HOT, 0.3


def shelves(q, m, s):
    """Build: eight lines, and one after the other goes out from the edges to the middle."""
    r = np.clip((32 - SY) / 8, 0, 7).astype(int)
    r = np.minimum(r, 7 - r)
    n = min(3, int(q.p * 4))
    run = int(m.bar * 4 * (1 if q.p < 0.5 else 2)) % (4 - n) + n
    line = S.fill(np.abs((32 - SY) % 8 - 4) - 2)
    return line * np.maximum((r >= n) * (0.24 + 0.25 * q.p), np.maximum((r == run) * 0.7, (r == n) * (0.5 + 0.45 * push(q, m)))), 0.4


def squeeze(q, m, s):
    """Build: everything is pressed into one white hot line."""
    high = 3 + 58 * (1 - math.floor(q.p * 12) / 12) ** 1.4
    wide = 500 if q.p < 0.75 else 500 - 380 * (q.p - 0.75) / 0.25
    d = S.box(0, 0, wide, high * (1 + 0.12 * push(q, m)))
    return S.fill(d) * (0.22 + 0.5 * q.p ** 2) + S.stroke(d + 1.5, 3) * (0.35 + 0.65 * push(q, m)), 0.25


def coals(q, m, s):
    """Calm: a bed of coals along the lower edge, breathing."""
    x = S.smoke(S.X / 46 + 0.02 * m.t, S.Y / 16 - m.t * 0.05, m.t * 0.12, 31)
    bed = np.clip((x - 0.42) * 3, 0, 1) * np.clip((-8 - SY + 26 * (S.noise(S.X / 90, S.Y * 0, m.t * 0.08, 33) - 0.4)) / 12, 0, 1)
    return bed * (0.72 + 0.14 * math.sin(2 * math.pi * m.phase(16))), 0.5


def wire_line(q, m, s):
    """Calm: a wire glows, and the heat wanders along it."""
    x = -math.cos(2 * math.pi * m.phase(32)) * 210
    return S.fill(np.abs(SY) - 2) * (0.26 + 0.7 * np.exp(-((SX - x) / 46) ** 2)), 0.4


def lamps(q, m, s):
    """Calm: standby lamps at both ends."""
    n = int(m.bar * 2) % 8
    return S.fill(np.maximum(np.abs(SA - 240) - 5, np.abs(SY) - 14)) * (0.4 if n % 4 else 0.8), 1.6


def struck(pattern, q):
    """Where sparks come from: (x, y, how wide, the angle they fly at, spread), or None."""
    n = q.k % 4
    if pattern is billet:
        return 0, (28, 20, 12, 7)[n] - 4, (100, 180, 300, 420)[n], 90, 70
    if pattern is jaws and n == 3:
        return 0, 0, 480, 90, 40
    if pattern is collide:
        return 0, 0, 30, 0, 75
    if pattern is broken:
        return 0, -8, 120, 90, 80
    return None


class Screen:
    def __init__(self):
        self.deck = Deck(calm=(coals, wire_line, lamps),
                         work=(rods, jaws, flips, posts, billet, cutter, load, frames, tape),
                         build=(gate, shelves, squeeze),
                         drop=(broken, maw, blinds, collide, cogs))
        self.metal, self.slam, self.card = np.zeros((S.H, S.W), np.float32), Slam(), None

    def draw(self, m, s):
        pattern, q = self.deck.deal(m, s)
        b = self.slam.beats(m)
        gain = min(1.0, 0.3 + 0.75 * s.level)
        if self.card and s.mood != "drop":
            hit, cool, gain = self.name(self.card, m), 0.05, 1.0
            pattern = None
        elif s.mood == "drop" and b < 4:
            hit, cool = self.first_bar(b, m)
        elif s.mood == "drop" and s.strobe:
            i, on = stutter(m)
            hit, cool = on * (FRAME >= (i % 4) * 8) * 1.2, 0.06
        elif s.mood == "build" and m.to_drop < 4:                 # what is left before a drop we know
            hit, cool = S.fill(S.box(0, 0, 46, 5)) * (HOT if m.bar * 4 % 1 < 0.5 else 0.8), 0.1
        else:
            hit, cool = pattern(q, m, s)
            if s.mood in ("groove", "peak"):
                hit = self.fault(hit, q)
        self.metal = np.maximum(hit, self.metal * np.exp(np.float32(-q.b) / np.maximum(cool, 1e-3))).astype(np.float32)
        h = self.metal - 0.34 * CRUST * np.clip(1.05 - self.metal, 0, 1) * (self.metal > 0.02)
        light = S.look_up(h / WHITE_HOT, glow(np.linspace(0, WHITE_HOT, 256, dtype=np.float32), s.colors).astype(np.float32)) * np.float32(gain)
        whole = s.mood == "drop" or int(q.bar) % 4 < 3 or q.beat < 3           # no sparks from a machine that fails
        bits = self.sparks(struck(pattern, q) if whole else None, m, s)
        return light if bits is None else np.maximum(light, S.tint(bits, s.colors.accent * 0.6 + WHITE * 0.4))

    @staticmethod
    def sparks(where, m, s):
        """They fly where the metal is struck, when it is really struck."""
        kind = "snare" if m.since["snare"] < m.since["thump"] else "thump"
        age, hard = m.since[kind], m.strength[kind]
        if where is None or s.mood not in ("peak", "drop") or age > 0.7 or hard < 0.35:
            return None
        x, y, wide, angle, spread = where
        return S.sparks(age, int(30 + 80 * hard * (1 if s.mood == "drop" else 0.5)), int(m.beat - age * m.bpm / 60 + 0.5) % 997,
                        x, y, 600, angle, spread, 420, 0.6, 1.3, wide=wide, both=y == 0)

    @staticmethod
    def first_bar(b, m):
        """The plate breaks: white, and every piece cools at its own pace. Then its halves flash against each other."""
        if b < 2:
            heat, which = plate_glow(b, 8, 0.15)
            return heat * WHITE_HOT if b > 0.3 else NONE + WHITE_HOT, 0.05
        i, on = stutter(m)
        which, edge, _ = S.shards(46, 8, 1.3)
        return on * (which % 2 == i % 2) * S.fill(3 - edge) * (1.15 if b < 3 else WHITE_HOT), 0.07

    @staticmethod
    def fault(hit, q):
        """As on the ceiling: half the machine fails for the last beat of four bars, nearly all of it for the last of eight."""
        n = int(q.bar)
        if n % 4 == 3 and q.beat >= 3:
            return hit * (SX > 0 if (n // 4) % 2 == q.n % 2 else SX < 0) if n % 8 < 4 else S.fill(FRAME - 4) * (q.beat < 3.2) * HOT
        return hit

    @staticmethod
    def name(card, m):
        """The song's name is struck into the plate, letter by letter, glows while it is read, and cools away."""
        out, b = NONE.copy(), card.beat
        if b < 14:
            lines, start, end = S.set_name(card.title), 0.0, 11.0
        else:
            lines, start, end = S.set_name(card.artist, 30.0) if card.artist else None, 14.0, 20.0
        if not lines:
            return out
        total, i = sum(len(t.replace(" ", "")) for t, *_ in lines), 0
        glint = 1.5 * (b - start) / 4 % 1.5 * 640 - 480                     # heat runs through the letters, once in a bar
        beat = 0.1 * m.pulse(0.3) + 0.3 * np.exp(-((S.X + S.Y * 0.5 - glint) / 34) ** 2)
        for text, height, width, y in lines:
            for l, at, d in S.spell(text, height, 0, y, width=width):
                on = start + math.floor(i / total * 12) / 4                # on sixteenths, all there after three beats
                off = end + float(S.dice(61, total)[i]) * 1.6
                i += 1
                if b < on:
                    continue
                heat = (0.6 + 0.8 * math.exp(-(b - on) / 0.35) + beat[at]) * (math.exp(-(b - off) / 0.7) if b > off else 1)
                fall = max(0.0, 1 - (b - on) / 0.12) * 0.07 * height
                out[at] = np.maximum(out[at], S.fill(d - fall) * heat)
        return out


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
