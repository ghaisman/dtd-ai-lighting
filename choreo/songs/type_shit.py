"""TYPE SH*T: a typewriter the size of the room.

The booth is the platen, the ceiling is the paper: a line is printed over the booth from the
crowd's left to their right, one cell for each syllable, and at the bar line the carriage comes
back and the whole page moves one strip further over people's heads. Typed small at first, by
the voice; the drums only ever move the heavy parts. Three drops break it:

    1  the voice punches a perforation down the paper, the drop tears the paper along it
    2  the red ribbon comes loose and whips through the room
    3  the machine cracks from one stuck key outward; at the end every drum hit is a letter as
       big as the room, spelling the title

Green and acid are the voice and the working machine, red is heat and damage (none before drop 2), white is
what metal does to paper: hits only. The voids of the record are black, with one thing in them.
"""
import numpy as np

from ..room import BOOTH, LEDS, MID, STRIPS, TRI, TRI_ON, TRI_RING, TRI_SIDE, TRI_TIP, TRI_X, X, Z
from .tune import Tune

ABOUT = ("The ceiling is a page in a giant typewriter: every syllable strikes a key, every bar the carriage slams back, and each of the "
         "three drops breaks the machine a little more, until the drums themselves spell the title across the whole room.")

INK, ACID, PALE = (0.0, 0.85, 0.07), (0.5, 1.0, 0.0), (0.75, 1.0, 0.45)
BLOOD, EMBER, WHITE = (1.0, 0.012, 0.0), (1.0, 0.16, 0.0), (1.0, 1.0, 1.0)

SONG = Tune("type_shit")
BAR, STEP = SONG.bar_s, SONG.bar_s / 16
VOCAL = SONG.lanes["vocal"][0]

# ── what the lanes don't have: the 39 Hz sub, measured on the waveform ──
SLAM1, SLAM3 = 68.936, 167.731                      # drop 1 comes 13 ms early, drop 3 drags 39 ms
VOIDS = np.array([(69.0, 69.109), (75.348, 75.809), (75.9, 75.982), (80.242, 81.48), (86.344, 86.457), (90.5, 90.892),
                  (102.711, 103.022), (108.338, 108.449), (115.70, 115.843),
                  (167.80, 167.907), (167.97, 168.076), (174.316, 174.776), (174.87, 174.949), (179.21, 180.447), (185.40, 185.773), (185.87, 185.945)])
SUB_HITS = (SLAM1, 69.109, 75.809, 75.982, 80.105, 81.48, 86.457, 103.22, 108.449, 115.843, SLAM3, 167.907, 168.076, 174.776, 174.949, 179.072, 180.447, 185.773, 185.945)
PULSE = np.r_[46.945 + 0.34358 * np.arange(25), 91.113 + 0.34366 * np.arange(24), 145.737 + 0.34366 * np.arange(25)]     # builds and break: a free-running pulse, not eighths


def at(second: float) -> float:
    """Bar number of a moment, for the table of scenes."""
    return (second - SONG.bar1) / BAR + 1


def sec(bar: float, step: float = 0) -> float:
    return SONG.bar1 + (bar - 1) * BAR + step * STEP


def _drums():
    """The kicks and the backbeats of the drops, sorted: what is in a void is an artefact of the
    edit, and where the sub enters off the grid, the sub is what one hears."""
    kick, kv = SONG.lanes["kick"]
    snare, sv = SONG.lanes["snare"]
    k, s = kick[kv > 0.8], snare[sv > 0.8]
    b = (s - SONG.bar1) / SONG.beat_s
    s = s[(np.abs(b - np.round(b)) < 0.1) & (np.round(b) % 2 == 1)]
    out = [(t, 1) for t in s] + [(t, 0) for t in k] + [(t, 0) for t in SUB_HITS]
    out = [(t, w) for t, w in out if not ((VOIDS[:, 0] - 0.01 < t) & (t < VOIDS[:, 1] - 0.02)).any()]
    out = [(t, w) for t, w in out if t in SUB_HITS or min(abs(t - h) for h in SUB_HITS) > 0.075]
    return np.array(sorted(out)).T


HIT_T, HIT_BACK = _drums()                           # time; 1 = backbeat ("snare"), 0 = kick
KICKS, BACKS = HIT_T[HIT_BACK == 0], HIT_T[HIT_BACK == 1]


# ── small tools ───────────────────────────────────────────────────────────────────────────

def since(times, pos):
    """(number, seconds ago) of the latest of these moments; (-1, 1000) before the first."""
    i = int(np.searchsorted(times, pos + 1e-4, "right")) - 1
    return (i, pos - times[i]) if i >= 0 else (-1, 1e3)


def fade(ago, s):
    """1 at once, then falling; 0 before it begins. For numbers and arrays."""
    ago = np.asarray(ago, float)
    return np.where(ago < -1e-4, 0.0, np.exp(-np.maximum(ago, 0) / s))


def ease(x, a=0.0, b=1.0):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def thrown(x):
    """0..1 the way iron moves when it is thrown: off at once, stops dead."""
    return 1 - (1 - np.clip(x, 0, 1)) ** 3


def moved(times, places, pos, takes=0.13):
    """Where a heavy thing is that each of these moments throws to its next place."""
    i, ago = since(times, pos)
    here, there = places[(i - 1) % len(places)] if i > 0 else places[-1], places[i % len(places)]
    return here + (there - here) * thrown(ago / takes)


def void(pos):
    return bool(((VOIDS[:, 0] <= pos) & (pos < VOIDS[:, 1] - 0.004)).any())


def put(surface, light, color):
    surface += np.asarray(light, np.float32)[..., None] * np.asarray(color, np.float32)


def mix(a, b, k):
    return tuple(np.asarray(a) * (1 - k) + np.asarray(b) * k)


# ── ceiling: paper, cells, letters ────────────────────────────────────────────────────────
PX = np.broadcast_to(np.arange(LEDS)[::-1], (STRIPS, LEDS)).astype(np.float32)      # 0 at the crowd's left .. 199
ROW = np.broadcast_to(np.arange(STRIPS)[:, None], (STRIPS, LEDS)).astype(np.float32)
_rng = np.random.default_rng(1874)                   # the year of the first Remington
FIBRE = 0.7 + 0.3 * _rng.random((STRIPS, LEDS), np.float32)
_run = np.repeat(_rng.random((40, 6)) < 0.62, 2, 1)  # 40 characters as seen from the edge of the paper: strokes and gaps
_run[:, [0, 9]] = True
_run[:, 10:] = False
GLYPH = _run.astype(np.float32)


PLATEN = 3                                           # the strip the machine prints on: just in front of the first row of the crowd


class Sheet:
    """Lines of typed cells. keys: (time, line, column), feeds: when each line begins. The line
    being typed is on the platen; every feed pushes the older ones one strip toward the back."""

    def __init__(self, keys, feeds, cols=16):
        self.feeds, n = np.asarray(feeds, float), len(feeds) + 9
        self.when, self.char = np.full((n, cols), 1e6), np.zeros((n, cols), int)
        for k, (t, line, col) in enumerate(keys):
            while col < cols - 1 and self.when[line + 9, col] < 1e5:
                col += 1
            self.when[line + 9, col], self.char[line + 9, col] = t, (k * 17 + line * 5) % len(GLYPH)
        self.times = np.sort(np.array([k[0] for k in keys]))
        self.at = {round(k[0], 4): k[2] for k in keys}
        self.wide = wide = 192 // cols
        self.cell = np.clip((PX[0] - 4) // wide, 0, cols - 1).astype(int)
        inside = (PX[0] >= 4) & (PX[0] < 196)
        self.part = ((PX[0] - 4) % wide * 12 / wide).astype(int) % 12
        self.solid = inside & (self.part < 10)

    def draw(self, pos, keep=0.4, takes=0.16, worn=0.86, both=False, gap=1.0):
        """What is on the paper. both: the paper runs out at both ends of the platen; gap: every other line this much weaker."""
        k, ago = since(self.feeds, pos)
        lines = np.maximum(k - np.arange(9), -9) + 9
        age = pos - self.when[lines][:, self.cell]
        char = GLYPH[self.char[lines][:, self.cell], self.part]
        ink = np.where(age >= 0, (char * keep + fade(age, 0.06) * 0.6) * (worn ** np.arange(9) * np.where(lines % 2, 1, gap))[:, None], 0) * self.solid
        e = thrown(ago / takes)
        ink = np.concatenate([ink[:1], ink[1:8] * e]) + np.concatenate([ink[1:2] * 0, ink[2:9] * (1 - e)])
        out = np.zeros((STRIPS, LEDS))
        out[PLATEN:] = ink[:STRIPS - PLATEN]
        if both:
            out[:PLATEN] = ink[PLATEN:0:-1]
        return out

    def slug(self, pos, hot=0.12, half=12.0):
        """The strike itself is bigger than the letter it leaves: three strips deep, so that it is seen from everywhere."""
        out = np.zeros((STRIPS, LEDS))
        for i in range(int(np.searchsorted(self.times, pos + 1e-4)) - 1, -1, -1):
            ago = pos - self.times[i]
            if ago > 5 * hot:
                break
            x = 4 + (self.at[round(self.times[i], 4)] + 0.5) * self.wide
            out = np.maximum(out, fade(ago, hot) * (np.abs(PX - x) < half) * np.maximum(0, 1 - 0.45 * np.abs(ROW - PLATEN)) * (np.abs(ROW - PLATEN) < 2))
        return out

    def typebar(self, pos, lead=0.085):
        """The arm of the next key on its way: from the back of the room to the paper, there on the syllable."""
        i = int(np.searchsorted(self.times, pos))
        if i >= len(self.times) or self.times[i] - pos > lead:
            return 0.0
        y = PLATEN + (7 - PLATEN) * (self.times[i] - pos) / lead
        return np.exp(-((ROW - y) / 0.9) ** 2) * (self.cell == self.at[round(self.times[i], 4)])


def _syllables(first, last, per_line, cols):
    """The voice between two bars as keys: the column is the place in the line, so the page is the rhythm written down."""
    b = (VOCAL - sec(first)) / BAR + 1 / 64
    k = (b >= 0) & (b < last - first)
    line = np.floor(b[k] * per_line).astype(int)
    col = np.minimum((b[k] * per_line - line) * cols, cols - 1).astype(int)
    return Sheet(list(zip(VOCAL[k], line, col)), sec(first) + np.arange(round((last - first) * per_line)) * BAR / per_line, cols)


def _automatic(first, rates):
    """The machine typing by itself: so many lines in each bar."""
    keys, feeds = [], []
    for i, n in enumerate(rates):
        for j in range(n):
            t = sec(first + i + j / n)
            keys += [(t + c * BAR / n / 16, len(feeds), c) for c in range(16)]
            feeds.append(t)
    return Sheet(keys, feeds)


INTRO = _syllables(0, 2, 1, 16)
VERSE = _syllables(10, 14, 1, 16)                    # a line is a bar
VERSE_BIG = _syllables(14, 18, 2, 8)                 # a line is half a bar, the type twice as wide
MACHINE = _automatic(18, (1, 2, 4, 8))
BREAK = _syllables(34, 38, 2, 8)

FONT = {"T": "11111 00100 00100 00100 00100 00100 00100", "Y": "10001 10001 01010 00100 00100 00100 00100", "P": "11110 10001 10001 11110 10000 10000 10000",
        "E": "11111 10000 10000 11110 10000 10000 11111", "S": "01111 10000 10000 01110 00001 00001 11110", "H": "10001 10001 10001 11111 10001 10001 10001",
        "*": "00000 10101 01110 11111 01110 10101 00000", "X": "10001 10001 01010 00100 01010 10001 10001"}


def letter(c, left, width, shift=0.0):
    """A letter as (8, 200) of 0 and 1. The crowd looks at the booth and then up: the foot of the letter
    is over the booth, its top over their heads. Seven strips; the first one hides behind the triangle."""
    bits = np.array([[int(b) for b in row] for row in FONT[c].split()], np.float32)[::-1]
    x = (PX - left - shift) / width * 5
    rows = np.clip(ROW.astype(int) - 1, 0, 6)
    return bits[rows, np.clip(x.astype(int), 0, 4)] * ((x >= 0) & (x < 5) & (ROW >= 1))


TITLE = np.stack([letter(c, 3 + 21.6 * (i + (i > 3)), 18) for i, c in enumerate("TYPESH*T")])
TYPE, SHT = (np.stack([letter(c, 3 + 50 * i, 44) for i, c in enumerate(w)]) for w in ("TYPE", "SH*T"))
HUGE = {c: np.maximum(np.maximum(letter(c, 16, 168), letter(c, 4, 168)), letter(c, 28, 168)) for c in "TYPESH*"}      # set in bold
CROSS = np.stack([letter("X", 4 + 66 * i, 60) for i in range(3)])


def cell(row, col, color, r, light=1.0, rows=1, wide=12):
    """One key alone in the room."""
    put(r.ceiling, light * ((ROW >= row) & (ROW < row + rows) & (PX >= 4 + col * 12) & (PX < 2 + col * 12 + wide)), color)


# ── triangle: the type basket ─────────────────────────────────────────────────────────────
EDGE = TRI_SIDE == 0                                 # over the booth: the scale the carriage runs along
RIGHT = TRI_SIDE == 1                                # the side toward -x, which is the crowd's left
GRAIN = _rng.random(TRI).astype(np.float32)


def bell(r, ago, color=ACID, light=1.0):
    """Rings at the tip, where everyone looks, and runs along both sides to the booth."""
    if 0 <= ago < 0.6:
        d = 1 - TRI_TIP - ago * 3.2
        put(r.triangle, light * np.exp(-ago * 4) * np.where(d < 0, np.exp(d / 0.12), np.exp(-d / 0.03)) * ~EDGE, color)


def bars_to_tip(r, sheet, pos, color=INK, light=0.8):
    """Each syllable swings an arm along a side to the tip, there on the syllable; the hands alternate."""
    i, ago = since(sheet.times, pos)
    n = i + 1
    if n < len(sheet.times) and sheet.times[n] - pos < 0.09:
        y = 1 - (sheet.times[n] - pos) / 0.09
        put(r.triangle, light * np.exp(-((TRI_TIP - y) / 0.13) ** 2) * (RIGHT if n % 2 else TRI_SIDE == 2), color)
    if ago < 0.6:
        put(r.triangle, light * fade(ago, 0.13) * (TRI_TIP > 0.9) * ~EDGE, ACID)


def scale(r, phase, light=0.5, color=INK):
    """Ticks along the booth edge, and the place of the carriage on it."""
    x = -1.32 + 2.44 * phase
    put(r.triangle, EDGE * (0.05 * ((TRI_ON * 16) % 1 < 0.25) + light * np.exp(-((TRI_X - x) / 0.07) ** 2)), color)


def gear(r, turn, light, color, teeth=15, duty=0.5):
    """The escapement wheel: it only ever jumps by a tooth."""
    put(r.triangle, light * ((TRI_RING * teeth + turn) % 1 < duty), color)


def ring(r, light, color=WHITE):
    if light > 0.004:
        put(r.triangle, np.full(TRI, light), color)


# ── heads ─────────────────────────────────────────────────────────────────────────────────

def wall(r, xs, dim, color="green", y=2.43):
    """The four middle heads as spots over the DJ, xs from the crowd's left to right."""
    r.heads.aim(MID, [(x, y, -0.3) for x in np.broadcast_to(xs, 4)[::-1]])
    r.heads.dim[MID] = np.broadcast_to(dim, 4)[::-1]
    r.heads.paint(MID, color)


def lenses(r, dim, color="green", fan=0.0):
    """The eight booth heads look over the crowd at the back wall: eight eyes above the DJ, from the crowd's left."""
    r.heads.az[BOOTH] = np.linspace(-fan, fan, 8)
    r.heads.dip[BOOTH] = 3
    r.heads.dim[BOOTH] = np.broadcast_to(dim, 8)[::-1]
    r.heads.paint(BOOTH, color)


def ready(r, booth, middle, fan=0.0):
    """In the dark before a hit: wheels turned and heads in place, so that they are there on the hit itself."""
    lenses(r, 0, booth, fan)
    wall(r, (-2.2, -0.75, 0.75, 2.2), 0, middle)


def margins(r, left, right, color="green"):
    """Booth heads as the margins of the page: four spots on each side wall, above the people."""
    r.heads.az[BOOTH] = (-66, -61, -56, -50, 50, 56, 61, 66)
    r.heads.dip[BOOTH] = 3
    r.heads.dim[:4], r.heads.dim[4:8] = right, left
    r.heads.paint(BOOTH, color)


def carriage(r, phase, dim, color="green"):
    """Dim, because the DJ looks into these lamps. The four spots close together ride along the wall with the typing, and come back in the dark."""
    go = min(1.0, phase / 0.9)
    x = -2.3 + 4.3 * go if phase < 0.91 else -2.3
    wall(r, x + np.array([-0.42, -0.14, 0.14, 0.42]), dim if phase < 0.91 else 0, color)


# ══ INTRO: somebody finds the machine ══════════════════════════════════════════════════════

def first_words(q, m, r):
    """The record starts with a voice: six keys fall one by one into a black room."""
    put(r.ceiling, INTRO.draw(m.pos), INK)
    put(r.ceiling, INTRO.slug(m.pos), ACID)
    bars_to_tip(r, INTRO, m.pos)


POWER = (2.435, 2.692, 2.864, 3.007, 3.121)


def power(q, m, r):
    """The stab and the fill switch the machine on: ring, then the paper table strip pair by strip pair, then all of it, and out."""
    n, ago = since(POWER, m.pos)
    if n == 0:
        ring(r, 0.9 * fade(ago, 0.16), INK)
        lenses(r, 0.6 * fade(ago, 0.1))
    elif n < 4:
        put(r.ceiling, fade(ago, 0.12) * ((ROW // 2) == 3 - n), ACID)
    else:
        put(r.ceiling, fade(ago, 0.22) * 0.9 * FIBRE, mix(INK, WHITE, 0.7 * float(fade(ago, 0.05))))
        ring(r, 0.8 * fade(ago, 0.4), INK)
        wall(r, (-1.8, -0.6, 0.6, 1.8), fade(ago, 0.5))


TITLE_T = np.r_[13.775, VOCAL[(VOCAL > 14.9) & (VOCAL < 23.5)]]       # eight single cries: T Y P E S H * T
FILL_T = np.array([sec(9, 8), sec(9, 10), sec(9, 12), sec(9, 14)])


def hum(r, m, light, color=INK):
    """The motor, a 39 Hz drone: a dim ring that is never quite even."""
    put(r.triangle, light * (0.55 + 0.45 * np.sin(2 * np.pi * (TRI_RING * 2 - m.pos * 0.11))) * (0.7 + 0.3 * GRAIN), color)


def cursor(r, m, col, row=PLATEN, color=INK, light=0.9):
    cell(row, col, color, r, light * (m.phase(1) < 0.5))


def waiting(q, m, r):
    """A motor hums and a cursor blinks over the booth. Nobody types yet: ten seconds of dark, and it is meant."""
    hum(r, m, 0.10 + 0.05 * m.hit("kick", 0.09))
    if m.pos > 5.8:
        cursor(r, m, 0)


def title(q, m, r):
    """Each lonely cry of the voice types one letter of the title, as tall as the room, and one spot appears on the wall
    under it. Then the fill hammers the backspace: two letters a hit, and the page is empty for the verse."""
    hum(r, m, 0.10)
    margins(r, 0, 0)                                   # where the verse wants them
    n, ago = since(TITLE_T, m.pos)
    back, hit = since(FILL_T, m.pos)
    left = 8 - 2 * (back + 1)
    age = m.pos - TITLE_T
    for i in np.flatnonzero((age >= 0) & (np.arange(8) < left)):
        put(r.ceiling, TITLE[i] * (0.13 + 0.12 * fade(age[i], 1.2)), INK)
        put(r.ceiling, TITLE[i] * 0.9 * fade(age[i], 0.11), ACID)
    if back >= 0:
        put(r.ceiling, TITLE[left:left + 2].sum(0) * fade(hit, 0.07), PALE)
        put(r.triangle, 0.7 * fade(hit, 0.1) * EDGE, ACID)
    elif n < 7:
        cursor(r, m, min(15, round(1.8 * (n + 1 + (n > 2)))), light=0.5)
    if n >= 0:
        bell(r, ago, INK, 0.8)
        spots = np.where(np.arange(4) == n % 4, 0.75 * fade(ago, 0.45), 0)
        wall(r, np.array([-2.0, -0.9, 0.2, 1.3]) + 0.5 * (n > 3), spots if back < 0 else 0)


# ══ VERSE A: the machine works ═════════════════════════════════════════════════════════════

def typing(q, m, r):
    """Bars 10 to 13. One key a syllable, one line a bar; bell on the last eighth, carriage back on the one.
    Everything else stays dark so that every key is an event."""
    p = m.phase(4)
    put(r.ceiling, VERSE.draw(m.pos), INK)
    put(r.ceiling, VERSE.slug(m.pos), ACID)
    scale(r, p)
    bars_to_tip(r, VERSE, m.pos)
    bell(r, m.pos - sec(np.floor(m.bar), 14))
    carriage(r, p, 0.4)
    margins(r, 0.7 * m.pulse(0.6, 4), 0)


def typing_loud(q, m, r):
    """Bars 14 to 17. The same hands, angry: the type is twice as wide, the page is thrown twice a bar (the half-time
    stomp), and one sees the arm of each key fly over the crowd to the paper. The last half bar the sheet is pulled out."""
    p = m.phase(2)
    ink, glow = VERSE_BIG.draw(m.pos, keep=0.5, takes=0.2), VERSE_BIG.slug(m.pos, half=18)
    out = m.pos - sec(17, 8)
    if out > 0:                                       # pulled out: up and over the crowd with each hit of the fill
        n, ago = since(np.array([sec(17, 8), sec(17, 12), sec(17, 14), sec(17, 15)]), m.pos)
        y = PLATEN - 2 + 2 * n + 2 * thrown(ago / 0.12)
        keep = ROW > y - 1
        ink, glow = ink * keep, glow * keep + 0.9 * fade(ago, 0.1) * (np.abs(ROW - y) < 0.7)
    put(r.ceiling, ink, INK)
    put(r.ceiling, glow, ACID)
    if out < 0:
        put(r.ceiling, 0.55 * VERSE_BIG.typebar(m.pos), INK)
    scale(r, p)
    put(r.triangle, 0.35 * m.hit("wub", 0.12) * EDGE, INK)          # the bass sits under the scale
    bars_to_tip(r, VERSE_BIG, m.pos)
    bell(r, m.pos - sec(np.floor(m.bar * 2) / 2, 7))
    carriage(r, p, 0.5)
    side = int(m.beat // 2) % 2
    margins(r, 0.8 * m.pulse(0.5, 2) * (side == 0), 0.8 * m.pulse(0.5, 2) * (side == 1))


# ══ BUILD A: it types by itself ════════════════════════════════════════════════════════════

def runaway(q, m, r):
    """Nobody's hands are on the keys: every sixteenth types, one line in the first bar, then two, four, eight. The page
    runs away over the crowd. The slow sub pulse of the record knocks the whole sheet sideways."""
    n, ago = since(PULSE, m.pos)
    ink = MACHINE.draw(m.pos, keep=0.4 + 0.45 * q.u, takes=0.13, worn=0.93, both=True, gap=1 - 0.92 * ease(q.bar, 1.8, 2.5))
    knock = round((3 + 7 * q.u) * float(fade(ago, 0.07)) * (1 if n % 2 else -1))
    warm = mix(INK, ACID, 0.4 * ease(q.u, 0.4, 1))
    put(r.ceiling, np.roll(ink, knock, 1), warm)
    if q.bar < 2:
        put(r.ceiling, np.roll(MACHINE.slug(m.pos, 0.09), knock, 1), ACID)
    full = ease(q.u, 0, 0.97)                          # pressure: the ring fills from the booth to the tip
    put(r.triangle, (TRI_TIP < 1.02 * full) * (0.16 + 0.3 * q.u) * (0.75 + 0.25 * fade(ago, 0.1)), warm)
    put(r.triangle, np.exp(-((TRI_TIP - full) / 0.03) ** 2) * ~EDGE, PALE)
    lines = (1, 2, 4, 8)[min(3, int(q.bar))]
    if lines <= 2:
        carriage(r, (q.bar * lines) % 1, 0.5)
    else:                                              # too fast for iron: the spots stand and take turns
        k = int(q.bar * 16) % 4
        wall(r, (-1.8, -0.6, 0.6, 1.8), np.where(np.arange(4) == k, 0.7, 0.1))
    margins(r, 0.5 * full * (int(m.beat) % 2 == 0), 0.5 * full * (int(m.beat) % 2 == 1))


def kill_a(q, m, r):
    """One hit, white, and everything below the voice is gone. A bar of black with a cursor in it, over the middle of the
    crowd. Two lonely notes ring the bell; each time the cursor takes a step. It is waiting for you."""
    s = q.bar * BAR
    put(r.ceiling, fade(s, 0.075) * (s < 0.4), WHITE)
    ring(r, fade(s, 0.06) * (s < 0.4))
    notes = np.array([59.349, 60.121])
    n, ago = since(notes, m.pos)
    if s > 0.6:
        cell(4, 7 + n + 1, INK, r, 0.9 * (m.phase(1) < 0.5 or 0 <= ago < 0.2))
        bell(r, ago, INK, 0.55)


TEAR = 100 + np.array([-16, 12, -8, 24, 4, -22, 10, -12], np.float32)          # where the paper will tear, strip by strip
PUNCH = VOCAL[(VOCAL > 63.4) & (VOCAL < 68.6)]


def new_paper(q, m, r):
    """The riser feeds a fresh sheet over the crowd, blank and glowing: paper seen for the first time. Then the voice comes
    back and punches it, syllable by syllable, from the booth to the back: it is making the perforation."""
    fed = 8.6 * ease(q.bar, 0, 1.6)
    edge = ROW - fed
    light = (0.05 + 0.30 * q.u ** 1.5) * FIBRE * np.clip(-edge, 0, 1)
    n = np.searchsorted(PUNCH, m.pos + 1e-4)
    reach = np.arange(len(PUNCH)) * 8 / len(PUNCH)
    age = m.pos - PUNCH
    for row in range(8):
        mine = np.flatnonzero(reach.astype(int) == row)
        done = mine[mine < n]
        if len(done):
            d = np.abs(PX[row] - TEAR[row])
            half = 5 + 5 * len(done)
            light[row] *= d > half
            put(r.ceiling[row], fade(age[done[-1]], 0.12) * (d < half + 22), ACID)            # the punch, wider than its hole
    roll = fade(m.last("lead")[1], 0.1) if q.bar < 1 else 0
    put(r.ceiling, light, mix(INK, PALE, 0.35 * q.u))
    put(r.ceiling, np.exp(-(edge / 0.6) ** 2) * (fed < 8.4) * (0.4 + 0.5 * roll), PALE)
    p = min(1.0, max(0.0, (n - 0.5) / len(PUNCH)))
    put(r.triangle, (np.abs(TRI_X + 0.1) < 1.25 * p) * EDGE * 0.8 + (TRI_TIP < q.u) * 0.12, INK)
    if n:
        bell(r, age[n - 1], ACID, 0.7)
    x = np.array([-2.4, -0.8, 0.8, 2.4]) * (1 - 0.85 * ease(q.u))                 # four spots close in on the middle
    wall(r, x, 0.15 + 0.6 * q.u)


def breath_1(q, m, r):
    """The last eighth. The paper is dark, only the perforation glows; the pickup, a sixteenth early, strikes it white."""
    struck = m.pos - 68.764
    d = np.abs(PX - TEAR[:, None])
    put(r.ceiling, (d < 5) * (0.35 if struck < 0 else 1.0), INK if struck < 0 else WHITE)
    ready(r, "white", "white", 20)


# ══ DROP 1: the paper tears ════════════════════════════════════════════════════════════════

RIP_T = np.array([SLAM1, 69.109, sec(26, 4), sec(26, 8), sec(26, 10), sec(26, 12)])
RIP_W = np.array([0, 4, 14, 30, 48, 64, 80], np.float32)


def rip(q, m, r):
    """The sheet over the whole room is torn along the perforation; every hit of the bar pulls the halves further apart,
    until only two strips of it hang at the walls. The room is as bright as it will be before the last drop."""
    r.strobe = True
    n, ago = since(RIP_T, m.pos)
    half = RIP_W[n] + (RIP_W[n + 1] - RIP_W[n]) * thrown(ago / 0.14)
    d = np.abs(PX - TEAR[:, None]) - half
    if not void(m.pos):
        white = float(fade(ago, 0.09 if n < 2 else 0.05))
        put(r.ceiling, (d > 0) * FIBRE * (0.42 + 0.58 * white), mix(mix(INK, ACID, 0.15), WHITE, white))
        put(r.ceiling, np.exp(-np.abs(d - 1) / 2.5) * 0.9, WHITE)
        ring(r, fade(ago, 0.12) if n < 3 else 0.0)
    if n >= 3:
        gear(r, 0.5 * n, 0.5, INK)
    lenses(r, fade(q.bar * BAR, 0.3) if not void(m.pos) else 0, "white", 20)
    w = 0.5 + 0.55 * n                                                           # on the wall the torn edges fly apart too
    wall(r, (-w, -w + 0.3, w - 0.3, w), (0.25 + 0.75 * fade(ago, 0.2)) if n > 0 else 0, "white")


# the type basket: arms from a point over the DJ out to the back of the room
REACH = np.hypot(X, Z - 0.9)
ANGLE = np.degrees(np.arctan2(-X, Z - 0.9))          # + toward the crowd's right
ARMS = np.array([-13.0, 9.0, -30.0, 24.0, 2.0, -20.0, 14.0, -6.0])


def arm(angle, half=0.42):
    """One arm of iron, as wide as a door."""
    return np.abs(REACH * np.sin(np.radians(ANGLE - angle))) < half


def basket(q, m, r):
    """The type basket, seen from inside: every kick throws one huge arm to another place, every backbeat all arms strike
    at once in white, the wobble bass ticks through the thin ones."""
    if void(m.pos):
        i, ago = since(VOCAL, m.pos)                  # the voice alone in the hole: one key as big as a table
        put(r.ceiling, fade(ago, 0.2) * (np.abs(ROW - 3.5) < 1) * (np.abs(PX - 100) < 28), ACID)
        ready(r, "white", "green")
        return
    a = moved(KICKS, ARMS, m.pos, 0.1)
    _, kick = since(KICKS, m.pos)
    _, back = since(BACKS, m.pos)
    w = m.last("wub")
    thin = np.abs(((ANGLE + 3.0 * (w[0] % 3)) % 9) - 4.5) * REACH * 0.0175 < 0.05
    big = arm(a)
    put(r.ceiling, (0.18 + 0.4 * fade(w[1], 0.1)) * thin * ~big, INK)
    put(r.ceiling, thin * 0.9 * fade(back, 0.1), WHITE)
    put(r.ceiling, big * (0.75 + 0.25 * fade(kick, 0.1)), mix(ACID, PALE, float(fade(kick, 0.1))))
    gear(r, 0.5 * since(KICKS, m.pos)[0], 0.45, INK)
    ring(r, 0.9 * fade(back, 0.13))
    lenses(r, 0.55 * (np.arange(8) // 4 == (a > 0)), "green")                  # four eyes look from where the arm went
    wall(r, (-1.8, -0.6, 0.6, 1.8), 1.0 * fade(back, 0.16), "white")


def slab(centre, half):
    return np.abs(PX - centre) < half


def teeth(offset, period=16.0, duty=0.62):
    return ((PX + offset) % period) < period * duty


def thrown_carriage(q, m, r):
    """The carriage itself, half the ceiling and as deep as the room, thrown from wall to wall by the kicks. The backbeat
    answers in white where it is not. The bass rattles its teeth."""
    if void(m.pos):
        return
    n, kick = since(KICKS, m.pos)
    c = moved(KICKS, np.array([50.0, 150.0]), m.pos, 0.12)
    _, back = since(BACKS, m.pos)
    w = m.last("wub")
    on = slab(c, 50)
    put(r.ceiling, on * teeth(4.0 * (w[0] % 4)) * (0.55 + 0.3 * fade(w[1], 0.1)), mix(INK, ACID, float(fade(kick, 0.15))))
    lead = 50 if c > moved(KICKS, np.array([50.0, 150.0]), m.pos - 0.03, 0.12) else -50
    put(r.ceiling, np.exp(-((PX - c - lead) / 5) ** 2) * (kick < 0.13), WHITE)
    put(r.ceiling, ~on * 0.75 * fade(back, 0.09), WHITE)
    gear(r, 0.5 * n, 0.5, INK)
    ring(r, 0.9 * fade(back, 0.13))
    x = (c - 100) / 50
    wall(r, x * 1.6 + np.array([-0.75, -0.25, 0.25, 0.75]), 0.9, "green")
    lenses(r, 0.9 * fade(back, 0.14), "white")


TYPE_1, TYPE_3 = (79.578, 79.921, 80.924, 81.121), (178.294, 178.664, 179.659, 179.864)


def type_in_the_void(q, m, r):
    """The music falls into its longest hole and the voice types T - Y - P - E, letters as big as the ceiling, one a
    syllable, into a black room. Whoever films, films this."""
    ready(r, "white", "white", 20)
    age = m.pos - np.array(TYPE_1)
    push = fade(m.pos - 80.105, 0.12)                 # the sub comes back for a moment under the Y
    if m.pos > 81.42:                                 # and out: 60 ms of nothing
        return
    for i in range(4):
        if age[i] >= 0:
            put(r.ceiling, TYPE[i] * (0.2 + 0.6 * fade(age[i], 0.35) + (0.5 * push if i < 2 else 0)), INK)
            put(r.ceiling, np.maximum(TYPE[i], 0.8 * slab(25 + 50 * i, 22)) * fade(age[i], 0.06), PALE)       # the block, then the letter it leaves
    put(r.triangle, 0.5 * fade(since(np.array(TYPE_1), m.pos)[1], 0.12) * (TRI_TIP > 0.85), INK)


def answer(q, m, r):
    """... and the band answers: SH*T, white, on the hit out of the hole. On the backbeat it turns inside out."""
    r.strobe = True
    s, neg = m.pos - 81.48, m.pos - sec(30, 12)
    word = SHT.sum(0)
    on = 1.0 if s > 0.4 else float((s % 0.13) < 0.075)
    if neg < 0:
        put(r.ceiling, word * on, mix(ACID, WHITE, float(fade(s, 0.25))))
        ring(r, on * fade(s, 0.25))
    else:
        put(r.ceiling, (1 - word) * (0.35 + 0.5 * fade(neg, 0.08)), mix(INK, WHITE, float(fade(neg, 0.05))))
        ring(r, 0.7 * fade(neg, 0.12))
    lenses(r, fade(s, 0.08), "white", 20)              # out of the way of the word on the screen
    wall(r, (-2.2, -0.75, 0.75, 2.2), 0.3 + 0.7 * fade(s, 0.4), "white")


def two_carriages(q, m, r):
    """Bars 31 to 33: torn in two, the front half and the back half of the carriage are thrown against each other. In the
    last bar they get narrower with every hit until the light is squeezed out."""
    r.strobe = 86.0 < m.pos < 87.3                    # the short hole of bar 32, and the double hit out of it
    if void(m.pos):
        return
    n, kick = since(KICKS, m.pos)
    _, back = since(BACKS, m.pos)
    w = m.last("wub")
    half = 46 if q.bar < 2 else 46 * (1 - 0.85 * ease(q.bar, 2, 2.8))
    c = moved(KICKS, np.array([half + 2, 198 - half]), m.pos, 0.12)
    front = ROW < 4
    on = np.where(front, slab(c, half), slab(200 - c, half))
    put(r.ceiling, on * teeth(np.where(front, 1, -1) * 4.0 * (w[0] % 4)) * (0.55 + 0.3 * fade(w[1], 0.1)), mix(INK, ACID, 0.6 * float(fade(kick, 0.15))))
    put(r.ceiling, on * 0.2 * fade(kick, 0.045), WHITE)
    if q.bar < 2.3:
        put(r.ceiling, ~on * 0.6 * fade(back, 0.08), WHITE)
    gear(r, 0.5 * n, 0.5, INK, 9)
    ring(r, 0.9 * fade(back, 0.13))
    x = (c - 100) / 50
    wall(r, np.array([x * 1.6 - 0.25, x * 1.6 + 0.25, -x * 1.6 - 0.25, -x * 1.6 + 0.25]), 0.9, "green")
    lenses(r, 0.9 * fade(back, 0.14), "white")


# ══ BREAK: typing on a torn page ═══════════════════════════════════════════════════════════

def torn_page(q, m, r):
    """The voice goes on as if nothing had happened, but the page is in two halves now: left of the tear it feeds to the
    back, right of it toward the booth. The sub pulse pumps light through the crack."""
    _, ago = since(PULSE, m.pos)
    ink, glow = BREAK.draw(m.pos, keep=0.5, takes=0.2), BREAK.slug(m.pos, half=18)
    d = PX - TEAR[:, None]
    right = d > 0
    for light, color in ((ink, INK), (glow, ACID)):
        put(r.ceiling, np.where(right, light[::-1], light) * (np.abs(d) > 5), color)
    put(r.ceiling, np.exp(-(d / (2.5 + 3 * q.u)) ** 2) * (0.2 + (0.4 + 0.4 * q.u) * fade(ago, 0.1)), ACID)
    bars_to_tip(r, BREAK, m.pos)
    put(r.triangle, EDGE * np.exp(-((TRI_X + 0.1) / (0.1 + 0.9 * q.u)) ** 2) * (0.1 + 0.6 * fade(ago, 0.1)), INK)
    x = 0.5 + 0.5 * q.bar                              # the spots on the wall drift apart with the crack
    wall(r, (-x - 0.3, -x, x, x + 0.3), 0.15 + 0.3 * fade(ago, 0.12))


HOLE = VOCAL[(VOCAL > 99.1) & (VOCAL < 101.4)]
HOLE_SPOT = ((0, 1), (0, 4), (0, 7), (2, 12), (3, 9), (4, 5), (5, 11), (6, 3), (3, 7))
CLOSING = np.array([sec(37, 10), sec(37, 12), sec(37, 14)])


def alone(q, m, r):
    """The deepest hole of the record, bar 37. A hit takes the machine away and the voice is alone: each syllable one key
    somewhere over the crowd, nothing else in the room. The last three pulses close it like a lid, red for the first time."""
    ready(r, "red", "red")
    s = q.bar * BAR
    put(r.ceiling, 0.8 * fade(s, 0.06) * (s < 0.4), WHITE)
    for k, t in enumerate(HOLE):
        ago = m.pos - t
        if 0 <= ago < 1.2:
            row, col = HOLE_SPOT[k]
            cell(row, col, mix(INK, ACID, float(fade(ago, 0.1))), r, 0.12 + 0.88 * fade(ago, 0.12), 2, 24)
    n, ago = since(CLOSING, m.pos)
    if n >= 0 and m.pos < 101.78:
        put(r.triangle, (0.25 + 0.75 * fade(ago, 0.1)) * (TRI_SIDE <= n), BLOOD)


# ══ DROP 2: the ribbon ═════════════════════════════════════════════════════════════════════

JAM_T = np.array([101.864, sec(38, 4), sec(38, 5), 103.022])


def jam(q, m, r):
    """Drop 2 doesn't arrive, it stutters: the same key, red, hits the same spot again and again, each time a little
    off, black in between. Then, half a bar late, the ribbon."""
    r.strobe = True
    ready(r, "red", "red")
    n, ago = since(JAM_T, m.pos)
    if void(m.pos) or n < 0:
        return
    for k in range(n + 1):
        put(r.ceiling, (1.0 if k == n else 0.3) * fade(ago, 0.2) * (np.abs(ROW - 3.5) < 2.2) * slab(62 + 25 * k, 42), BLOOD)
    put(r.ceiling, fade(ago, 0.045) * (np.abs(ROW - 3.5) < 2.2) * slab(62 + 25 * n, 42), WHITE)
    if n == 0:                                         # the first one takes the whole room with it
        put(r.ceiling, np.full((STRIPS, LEDS), 0.8 * fade(ago, 0.16)), BLOOD)
        ring(r, fade(ago, 0.07))
    put(r.triangle, fade(ago, 0.2) * ((TRI_SIDE == n % 3) | (n == 0)), BLOOD)
    lenses(r, fade(ago, 0.2) * ((np.arange(8) // 2 == n) | (n == 0)), "red")


STRUCK = VOCAL[(VOCAL > 109.6) & (VOCAL < 111.5)]


def ribbon_at(turn, wave=0.85, wide=44.0):
    """The ribbon: (how far across it, inside): it snakes from the booth to the back."""
    d = (PX - 100 - 62 * np.sin(ROW * wave + turn)) / wide
    return d, np.abs(d) < 1


def whip(q, m, r):
    """The ribbon is loose: red, as wide as an arm span, from the booth to the back wall. It hangs still, and every kick
    cracks it like a whip. The backbeat strikes through it in white, on another line each time."""
    n, kick = since(KICKS, m.pos)
    b, back = since(BACKS, m.pos)
    r.strobe = q.bar < 0.5
    if void(m.pos):
        return
    turn = moved(KICKS, np.arange(256) * 1.35, m.pos, 0.16) + 0.25 * np.sin(m.beat * 0.8)
    d, on = ribbon_at(turn)
    weave = 0.75 + 0.25 * ((PX + ROW * 3) % 4 < 2)
    spoken = since(STRUCK, m.pos)[0] >= 0
    put(r.ceiling, on * (np.abs(d) > 0.12) * (0.75 + 0.25 * fade(kick, 0.12)) * weave * (not spoken), BLOOD)
    put(r.ceiling, on * fade(kick, 0.04) * (0 if spoken else 0.3), WHITE)
    put(r.ceiling, fade(back, 0.12) * (np.abs(ROW - (b * 3) % 8) < 1.6) * (np.abs(d) < 1.6), WHITE)
    for k, t in enumerate(STRUCK):                     # three more words, bars 40 and 41: X, X, X, and the ribbon is struck out. The voice is still green
        if m.pos >= t:
            r.ceiling *= 1 - CROSS[k][..., None]
            put(r.ceiling, CROSS[k] * (0.5 + 0.5 * fade(m.pos - t, 0.2)), mix(INK, WHITE, float(fade(m.pos - t, 0.08))))
    put(r.triangle, (0.6 + 0.15 * fade(kick, 0.14)) * (((TRI_RING * 2 - turn / 6.283) % 1) < 0.5), INK if spoken else BLOOD)
    ring(r, 0.9 * fade(back, 0.12))
    wall(r, 0.35 * np.sin(turn + np.arange(4) * 0.9) + np.array([-1.8, -0.6, 0.6, 1.8]), 0.95, "green" if spoken else "red")
    lenses(r, fade(back, 0.15), "white", 12)


SPOOLS = [(np.hypot(X, (Z - z) * 0.85), np.arctan2(-X, Z - z)) for z in (3.1, 6.9)]


def spools(q, m, r):
    """The two spools of the ribbon, front and back, each as big as half the ceiling. A kick turns them
    a sixth of a turn, against each other. Bar 43, the hardest hit of this drop, blows both white,
    and after it they are green again."""
    n, kick = since(KICKS, m.pos)
    b, back = since(BACKS, m.pos)
    hard = m.pos - 115.578
    r.strobe = 0 <= hard < 0.75
    if void(m.pos):
        return
    turn = moved(KICKS, np.arange(256) * np.pi / 3, m.pos, 0.17)
    gone = 1.0 - ease(q.bar, 3.45, 3.95)               # the filter closes: they run empty
    size = 1.75 * (0.35 + 0.65 * gone)
    color = INK if hard > 0.265 else BLOOD
    for k, (dist, angle) in enumerate(SPOOLS):
        spoke = np.cos(3 * (angle - (turn if k else -turn))) > 0.0
        disc = (dist < size) * gone
        put(r.ceiling, disc * spoke * (0.6 + 0.4 * fade(kick, 0.12)), color)
        put(r.ceiling, disc * ~spoke * (dist > size * 0.55) * 0.95 * fade(back, 0.11), WHITE)
        if 0 <= hard < 0.5:
            put(r.ceiling, disc * fade(hard if hard < 0.265 else hard - 0.265, 0.07), WHITE)
    put(r.triangle, gone * (0.6 + 0.15 * fade(kick, 0.12)) * (((TRI_RING * 3 + turn / 2.094) % 1) < 0.5), color)
    ring(r, 0.9 * fade(back, 0.12))
    lenses(r, 0.5 * gone * (np.arange(8) % 2 == n % 2), "red" if color is BLOOD else "green", 12)
    wall(r, (-2.2, -0.75, 0.75, 2.2), fade(back, 0.18), "white")


# ══ VERSE B: inside the keyboard ═══════════════════════════════════════════════════════════
# Not the page this time but the keys themselves: four rows of eight, each two strips deep, over the crowd.
KEY_ROW = (ROW // 2).astype(int)
_kx = PX + 1 - 5 * KEY_ROW                        # the rows are staggered as on a real one
KEY = KEY_ROW * 8 + np.clip(_kx // 24, 0, 7).astype(int)
CAP = (_kx % 24 < 19) & (_kx >= 0) & (_kx < 192)
RIM = CAP & ((_kx % 24 < 2) | (_kx % 24 >= 17))
SPEECH_B = VOCAL[(VOCAL > 123.3) & (VOCAL < 145.6)]


def _fingers():
    """Which key each syllable of verse B hits: the hands alternate, no key twice in a row."""
    rng, out = np.random.default_rng(87), []
    for k in range(len(SPEECH_B)):
        while True:
            key = rng.integers(4) * 8 + rng.integers(4) + 4 * (k % 2)
            if key not in out[-6:]:
                break
        out.append(int(key))
    return np.array(out)


FINGER = _fingers()


def keyboard(q, m, r):
    """The drums are filtered away and one sees the keyboard from inside, in the dark: only the key that is being hit,
    acid, and the ones still hot from before, cooling to red. One of the eight eyes over the booth blinks with each. From
    bar 50 the edges of all keys glow and the bass makes them swell."""
    age = m.pos - SPEECH_B
    now = np.flatnonzero((age >= 0) & (age < 1.6))
    hot, fresh = np.zeros(32), np.zeros(32)
    for k in now:
        hot[FINGER[k]] = max(hot[FINGER[k]], fade(age[k], 0.45))
        fresh[FINGER[k]] = max(fresh[FINGER[k]], fade(age[k], 0.09))
    lamps = ease(m.bar, 49.9, 50.1)
    put(r.ceiling, CAP * hot[KEY] * (1 - fresh[KEY]) * 0.85, BLOOD)
    put(r.ceiling, CAP * fresh[KEY], ACID)
    if lamps:
        put(r.ceiling, lamps * RIM * (0.22 + 0.5 * m.hit("wub", 0.15)), BLOOD)
    hum(r, m, 0.10 + 0.05 * lamps, BLOOD)
    if len(now):
        k = now[-1]
        side = TRI_SIDE == (1 if k % 2 == 0 else 2)
        put(r.triangle, 0.8 * fade(age[k], 0.12) * side * (np.abs(TRI_TIP - 0.15 - 0.23 * (FINGER[k] % 4)) < 0.1), ACID)
        lenses(r, np.where(np.arange(8) == FINGER[k] % 8, 0.7 * fade(age[k], 0.1), 0))
    else:
        lenses(r, 0)
    side = int(m.beat // 2) % 2                        # two red spots change sides at half time, in the dark
    wall(r, np.array([-2.3, -1.9, 1.9, 2.3]), 0.6 * lamps * m.pulse(0.7, 2) * (np.arange(4) // 2 == side), "red")


# ══ BUILD B: the keys stick ════════════════════════════════════════════════════════════════

STUCK = np.r_[np.random.default_rng(3).permutation([k for k in range(32) if k != 13]), 13]
STUCK = np.r_[STUCK, np.random.default_rng(5).permutation([k for k in range(32) if k != 13]), 13]
FALL = np.zeros((2, 32))
for _i, _k in enumerate(STUCK):
    FALL[_i // 32, _k] = _i


def sticking(q, m, r):
    """The second build is the opposite of the first: nothing moves. Every sixteenth one more key goes down and doesn't come
    up again. After two bars all of them glow green; after four all are red hot and the whole ceiling throbs with the sub."""
    x = q.bar * 16
    _, ago = since(PULSE, m.pos)
    second = ease(q.u, 0.5, 0.56)
    a, b = x - FALL[0][KEY], x - FALL[1][KEY]
    throb = 0.7 + 0.3 * fade(ago, 0.1)
    put(r.ceiling, CAP * (a >= 0) * (b < 0) * (0.3 - 0.2 * second) * throb, INK)
    put(r.ceiling, CAP * (b >= 0) * (0.35 + 0.4 * q.u) * throb, BLOOD)
    put(r.ceiling, CAP * (fade(a, 0.7) + fade(b, 0.7)), ACID if x < 32 else PALE)
    put(r.ceiling, CAP * 0.9 * fade(q.bar * BAR, 0.16), INK)          # the build comes in with a blow
    down = 1.03 * ease(q.u, 0, 0.98)                   # the ring fills too, from the tip to the booth this time
    put(r.triangle, (1 - TRI_TIP < down) * (0.15 + 0.45 * q.u) * throb, mix(INK, BLOOD, second))
    wall(r, (-1.8, -0.6, 0.6, 1.8), 0.9 * (np.arange(4) < (x % 32) / 7) * throb, "green" if x < 32 else "red")
    lenses(r, 0)


def kill_b(q, m, r):
    """The same void as before drop 1, but no cursor waits: one key is stuck, red, and does not go out. Sparks fall off it on
    the lonely notes."""
    s = q.bar * BAR
    put(r.ceiling, fade(s, 0.075) * (s < 0.4), WHITE)
    ring(r, fade(s, 0.06) * (s < 0.4))
    put(r.ceiling, CAP * (KEY == 13) * (0.55 + 0.12 * np.sin(m.pos * 5) + 0.08 * np.sin(m.pos * 13.7)), BLOOD)
    notes = np.array([156.807, 157.292, 158.092, 158.264, 158.864])
    n, ago = since(notes, m.pos)
    if n > 0:
        corner = np.exp(-((((TRI_RING - (0, 1 / 3, 2 / 3)[n % 3] + 0.5) % 1) - 0.5) / (0.02 + 0.1 * ago)) ** 2)
        put(r.triangle, corner * 0.8 * fade(ago, 0.25), BLOOD)


# the ceiling as cracked glass: pieces around these points, cracks between them
_seed = np.array([(1.2, 2.0), (-0.3, 1.7), (-1.4, 2.6), (0.5, 3.0), (-0.6, 3.6), (1.4, 4.1), (-1.5, 4.6), (0.2, 4.9), (0.9, 5.9), (-0.7, 6.1), (-1.5, 7.2), (1.4, 7.4), (0.1, 7.3), (-0.6, 8.4)])
_far = np.hypot(X[None] - _seed[:, :1, None], Z[None] - _seed[:, 1:, None])
SHARD = _far.argmin(0)
_two = np.sort(_far, 0)[:2]
CRACK = np.clip(1 - (_two[1] - _two[0]) / 0.16, 0, 1)
FROM_HEART = np.hypot((PX - PX[CAP & (KEY == 13)].mean()) / 37.5, ROW - 2.5) / 5.6       # 0 at the stuck key, 1 in the corners
CRACKING = VOCAL[(VOCAL > 162.1) & (VOCAL < 167.6)]


def cracking(q, m, r):
    """The machine breaks from the stuck key outward. Each syllable drives the cracks a jump further; the riser heats what is
    behind them. This time there is no breath and no pickup: it runs straight into the wall."""
    n, ago = since(CRACKING, m.pos)
    old, new = 0.12 + 0.95 * max(n, 0) / len(CRACKING), 0.12 + 0.95 * (n + 1) / len(CRACKING)
    reach = old + (new - old) * thrown(ago / 0.09) if n >= 0 else 0.03 + 0.09 * ease(q.bar)
    behind = np.clip((reach - FROM_HEART) / 0.03, 0, 1)
    put(r.ceiling, CAP * (KEY == 13) * 0.6 * (1 - ease(q.u, 0.5, 0.8)), BLOOD)
    put(r.ceiling, behind * (0.02 + 0.10 * q.u) * (0.5 + 0.5 * ((SHARD * 5) % 7) / 6), BLOOD)
    put(r.ceiling, CRACK ** 0.6 * behind * (0.4 + 0.35 * q.u + 0.25 * fade(ago, 0.1)), EMBER)
    front = 0.8 * np.exp(-((FROM_HEART - reach) / 0.055) ** 2) * fade(ago, 0.11)
    r.ceiling *= (1 - front)[..., None]
    put(r.ceiling, front, ACID)
    broken = GRAIN[(TRI_RING * 40).astype(int)] < reach * 0.9
    put(r.triangle, broken * (0.12 + 0.4 * q.u), BLOOD)
    put(r.triangle, 0.8 * fade(ago, 0.1) * (TRI_TIP > 0.9), ACID)
    x = 2.4 * np.array([-1, -0.3, 0.3, 1]) * (0.12 + 0.88 * ease(q.u))           # as before drop 1, but outward
    wall(r, x, 0.2 + 0.5 * q.u, "red")
    lenses(r, 0, "white", 20)


# ══ DROP 3: the machine breaks ═════════════════════════════════════════════════════════════

LIT = _rng.random((64, len(_seed)))


def shatter(q, m, r):
    """The ceiling is broken glass. All of it at once, white, on the slam that comes 39 ms late; the sub hits twice more
    out of the black; then every hit shows other pieces, fewer each time."""
    r.strobe = q.bar < 0.75
    if void(m.pos):
        return
    n, ago = since(HIT_T, m.pos)
    k = n - since(HIT_T, SLAM3)[0]
    much = 1.0 if k < 3 else 0.72 - 0.028 * k
    on = LIT[k % 64][SHARD] < much
    edge = CRACK < 0.25
    white = float(fade(ago, 0.12 if k < 3 else 0.06))
    put(r.ceiling, on * edge * (0.65 + 0.35 * white), mix(BLOOD, WHITE, white))
    put(r.ceiling, ~on * CRACK ** 0.7 * 0.35, BLOOD)
    b = HIT_BACK[n] and k > 2
    ring(r, 0.95 * fade(ago, 0.13) * (b or k < 3))
    put(r.triangle, 0.6 * (TRI_SIDE == k % 3), BLOOD)
    eyes = np.argsort(np.argsort(LIT[k % 64][:8])) < 3   # and of the eight eyes only three still answer
    lenses(r, fade(m.pos - SLAM3, 0.3) if k < 4 else 0.6 * eyes, "white", 20)
    wall(r, (-2.4, -0.72, 0.72, 2.4), (0.6 + 0.2 * fade(ago, 0.15)) if k > 2 else 0, "red")


def four_slabs(q, m, r):
    """Drop 1's carriage, in four pieces: each kick throws them past each other, red, with green sparks where the bass was.
    The holes are black, and out of each one comes the double hit."""
    if void(m.pos):
        i, ago = since(VOCAL, m.pos)
        put(r.ceiling, fade(ago, 0.25) * CAP * (KEY == 13), BLOOD)
        return
    n, kick = since(KICKS, m.pos)
    _, back = since(BACKS, m.pos)
    on = np.zeros((STRIPS, LEDS), bool)
    for k, (a, b, half) in enumerate(((44, 150, 42), (160, 60, 38), (70, 158, 34), (166, 36, 32))):
        c = moved(KICKS, np.array([a, b], float), m.pos, 0.1 + 0.03 * k)
        on |= slab(c, half) & (KEY_ROW == k)
    double = float(max(fade(m.pos - 174.776, 0.06), fade(m.pos - 174.949, 0.09)))
    put(r.ceiling, on * (0.6 + 0.4 * fade(kick, 0.12)) * (CRACK < 0.3), mix(BLOOD, WHITE, max(double, 0.9 * float(fade(kick, 0.04)))))
    put(r.ceiling, ~on * (CRACK < 0.3) * 0.6 * fade(back, 0.09), WHITE)
    put(r.triangle, 0.75 * (TRI_SIDE == n % 3), BLOOD)
    ring(r, 0.9 * fade(back, 0.12))
    lenses(r, 0.6 * (np.arange(8) // 4 == n % 2), "red", 12)
    wall(r, (-1.8, -0.6, 0.6, 1.8), fade(back, 0.18), "white")


GLITCH = np.array([0, -9, 7, 0, 14, -6, 0, 10])        # broken type: some strips print beside the others


def broken(mask, amount):
    return np.stack([np.roll(mask[row], int(GLITCH[row] * amount)) for row in range(8)])


def type_broken(q, m, r):
    """The hole again, and the same four letters, but the type is bent: strips print beside each other, and even the voice
    is red now."""
    ready(r, "white", "red", 20)
    age = m.pos - np.array(TYPE_3)
    push = fade(m.pos - 179.072, 0.12)
    if m.pos > 180.375:
        return
    for i in range(4):
        if age[i] >= 0:
            bend = 1.0 + 1.5 * float(fade(age[i], 0.12))
            put(r.ceiling, broken(TYPE[i], bend) * (0.25 + 0.6 * fade(age[i], 0.4) + (0.5 * push if i < 2 else 0)), BLOOD)
            put(r.ceiling, np.maximum(broken(TYPE[i], bend), 0.8 * slab(25 + 50 * i, 22)) * fade(age[i], 0.06), WHITE)
    put(r.triangle, 0.7 * fade(since(np.array(TYPE_3), m.pos)[1], 0.12) * (TRI_TIP > 0.85), BLOOD)


def answer_broken(q, m, r):
    """SH*T for the second time, 69 ms late as the record plays it: white, then blood red, tearing sideways."""
    r.strobe = True
    s = m.pos - 180.447
    word = SHT.sum(0)
    on = 1.0 if s > 0.5 else float((s % 0.12) < 0.07)
    bend = 2.5 * float(fade(s, 0.2)) + 1.0
    put(r.ceiling, broken(word, bend) * on, mix(BLOOD, WHITE, float(fade(s, 0.2))))
    ring(r, on * fade(s, 0.3))
    put(r.triangle, np.full(TRI, 0.4) * (s > 0.5), BLOOD)
    lenses(r, fade(s, 0.08), "white", 20)
    wall(r, (-2.2, -0.75, 0.75, 2.2), 0.3 + 0.7 * fade(s, 0.4), "red")


SPELL_T = HIT_T[(HIT_T > 181.3) & (HIT_T < 189.2)]
SPELL_T = SPELL_T[~np.isclose(SPELL_T, 185.945)]        # the double hit strikes the same letter twice


def spelled(q, m, r):
    """The best is last. Bars 67 to 69: each hit of the drums is one letter, as wide and as deep as the whole room:
    T, Y, P, E in red, S, H, *, T in acid, over and over, until the last hit of the record fills everything."""
    r.strobe = True
    if void(m.pos) or m.pos > 189.381:
        return
    n, ago = since(SPELL_T, m.pos)
    if n < 0:
        return
    last = m.pos - 188.945                             # the last drum of the song: the whole page, black on red
    if last >= 0:
        put(r.ceiling, 0.55 + 0.45 * fade(np.full((STRIPS, LEDS), last), 0.1), mix(BLOOD, WHITE, float(fade(last, 0.12))))
        ring(r, fade(last, 0.15))
        put(r.triangle, np.full(TRI, 0.8), BLOOD)
        lenses(r, fade(last, 0.06), "white", 12)       # a blink, then the screen has it
        return
    if m.pos >= 185.945:
        ago = min(ago, m.pos - 185.945)
    k = n % 8
    shape = HUGE["TYPESH*T"[k]]
    white = float(fade(ago, 0.07))
    body = BLOOD if k < 4 else mix(INK, ACID, 0.35)
    put(r.ceiling, broken(shape, 3.0 * float(fade(ago, 0.06))) * (0.75 + 0.25 * white), mix(body, WHITE, white))
    put(r.ceiling, (1 - shape) * white * (1.0 if k % 4 == 0 else 0.25), WHITE)          # a new word lights the whole page
    if n:                                              # the letter before, burnt into the eye
        put(r.ceiling, (1 - shape) * HUGE["TYPESH*T"[(n - 1) % 8]] * 0.12 * fade(ago, 0.25), BLOOD if (n - 1) % 8 < 4 else INK)
    back = HIT_BACK[since(HIT_T, m.pos)[0]]
    put(r.triangle, (TRI_SIDE == n % 3) * 0.8, body)
    ring(r, 0.9 * back * fade(ago, 0.12))
    lenses(r, 0.8 * fade(ago, 0.05) * (k % 4 == 0), "white", 12)          # only for a new word: they hang over the screen, and the letter is there
    wall(r, (-2.2, -0.75, 0.75, 2.2), np.where(np.arange(4) == k % 4, 1.0, 0.0) * (0.5 + 0.5 * white), "red")


# ══ OUTRO: what is left ════════════════════════════════════════════════════════════════════

EPITAPH = VOCAL[(VOCAL > 190.3) & (VOCAL < 204)]        # sixteen syllables: two for each letter
_dead = _rng.random((STRIPS, LEDS // 5 + 1))
HOLES = _dead[:, (PX[0] // 5).astype(int)]


def epitaph(q, m, r):
    """The sub is cut on an odd 1/32 and the room with it. Then the title from the intro is back, bent and red, and the voice
    takes it apart: a syllable breaks a letter, the next one puts it out. When the last bass dies, so does the motor."""
    s = m.pos - 190.076
    if s < 0:
        return
    age = m.pos - EPITAPH
    glow = ease(s, 0, 0.8) * (0.85 + 0.15 * np.sin(m.pos * 2.1))
    for i in range(8):
        a, b = age[2 * i], age[2 * i + 1]
        if b >= 0.7:
            continue
        mask = broken(TITLE[i], 0.35)
        if a >= 0:
            mask = mask * (HOLES < 0.5)
        level = (0.34 if a < 0 else 0.24) * glow
        put(r.ceiling, mask * (level if b < 0 else 0), BLOOD)
        put(r.ceiling, mask * max(float(fade(a, 0.16)) * (b < 0), float(fade(b, 0.16))), EMBER)
    hum(r, m, 0.12 * float(ease(195.12 - m.pos, 0, 0.12)), BLOOD)
    n, ago = since(EPITAPH, m.pos)
    if n >= 0:
        bell(r, ago, BLOOD, 0.45)
    x = -2.3 + 4.4 * min(1.0, s / 14)                  # one spot crosses the wall for the last line, very slowly
    wall(r, (x, x, x, x), (0.45 * ease(s, 0, 1) * (1 - ease(s, 13, 14.5)), 0, 0, 0), "red")


def cursor_out(q, m, r):
    """An empty page. The cursor blinks where the first key fell, and with the last sound of the record it stops."""
    click = m.pos - 206.521
    if m.pos < 208.93:
        cell(PLATEN, 0, INK, r, 0.8 * (m.phase(1) < 0.5))
        bell(r, click, INK, 0.4)


# ══ THE SONG ═══════════════════════════════════════════════════════════════════════════════
SCENES = [
    (0, first_words),                                # a voice before the music
    (at(2.435), power),                              # the stab, the fill
    (at(3.9), waiting),
    (5.6, title),                                    # eight cries, then the fill backspaces them
    (10, typing),                                    # verse A
    (14, typing_loud),
    (18, runaway),                                   # build A
    (22, kill_a),
    (23, new_paper),                                 # riser
    (at(68.6), breath_1),
    (at(SLAM1), rip),                                # DROP 1
    (27, basket),
    (at(75.809), thrown_carriage),
    (at(79.473), type_in_the_void),
    (at(81.48), answer),
    (31, two_carriages),
    (34, torn_page),                                 # break
    (37, alone),
    (38, jam),                                       # DROP 2
    (at(103.22), whip),
    (42, spools),
    (at(123.37), keyboard),                          # verse B, from the pickup of the voice
    (54, sticking),                                  # build B
    (58, kill_b),
    (59, cracking),                                  # riser
    (at(SLAM3), shatter),                            # DROP 3
    (64, four_slabs),
    (at(178.25), type_broken),
    (at(180.447), answer_broken),
    (67, spelled),
    (at(189.381), epitaph),                          # outro
    (76, cursor_out),
]


# ══ THE LED SCREEN ═════════════════════════════════════════════════════════════════════════
SCREEN = True                                        # drawn in type_shit_screen.py: the same scenes, seen from where the metal hits


def with_screen(scene):
    def both(q, m, r):
        scene(q, m, r)
        if "screen" in r.want:
            type_shit_screen.PICTURES[scene.__name__](q, m, r)
    return both


SCENES = [(bar, with_screen(scene)) for bar, scene in SCENES]
from . import type_shit_screen  # noqa: E402 - it draws with the tools of this file, so it comes last
