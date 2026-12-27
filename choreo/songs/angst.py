"""INZO, "Angst": a chest that can't breathe, and then can.

The room is one body. The eight ceiling rows are its ribs, they open and close from the spine in
the middle; the triangle is its heart. The song is a fast waltz (three beats a bar) whose drums hit
on the one with a pickup half a beat before it: da-DUM. That is a heartbeat, and it is drawn as one.

    ribs          the bass, as breath        blue and violet, bruised magenta when it hurts
    rib ends      snares and claps           ice
    triangle      the kick, as heartbeat     magenta; in the quiet parts the two-note lead beats it
    heads         the lead                   one spot a note, another place each time
    one lamp      Alan Watts, word by word   the only warm light in the room, until it catches

He speaks eight sentences in the third act and there are eight ribs: each sentence warms one, from
both ends of the body to the breastbone, where the first breath got stuck. When the last one is said the whole body is warm; then the ribs
go out with the last notes, one at a time, and his lamp is the light that is left.
"""
import math

import numpy as np

from ..room import BOOTH, HEADS, LEDS, MID, STRIPS, TRI_RING, U, X, Z, Heads
from .tune import Tune

ABOUT = "A chest that can't breathe, and then can: eight ribs, one heart, and a single warm lamp that speaks when he speaks."

T = Tune("angst")
TAU = 2 * math.pi


def rgb(*c):
    return np.array(c, np.float32)


# ── the colours of a cold night, and one lamp ─────────────────────────────────────────────
DEEP, BLUE = rgb(0.0, 0.035, 0.62), rgb(0.0, 0.12, 1.0)
VIOLET, BRUISE = rgb(0.26, 0.0, 0.95), rgb(0.85, 0.0, 0.26)
ICE, SNOW = rgb(0.5, 0.78, 1.0), rgb(0.72, 0.87, 1.0)
LAMP, GLOW, GOLD = rgb(1.0, 0.50, 0.14), rgb(1.0, 0.27, 0.025), rgb(1.0, 0.40, 0.05)
COAL, FLARE = rgb(0.75, 0.07, 0.0), rgb(1.0, 0.70, 0.34)              # a lamp going out, a lamp bursting

# ── the body ──────────────────────────────────────────────────────────────────────────────
ROW = np.arange(STRIPS, dtype=np.float32)[:, None]            # 0 at the booth .. 7 at the back
SPINE = np.abs(U)                                             # 0 in the middle .. 1 at the end of a rib
SIDE = (U < 0).astype(int)                                    # 0 the DJ's left lung, 1 the right one
CAGE = 1 - 0.55 * ((ROW - 3.3) / 4.3) ** 2                    # ribs are longest in the middle of a chest
TIP = np.minimum((TRI_RING - 2 / 3) % 1, (2 / 3 - TRI_RING) % 1) * 2      # the heart: 0 at its tip .. 1 at the booth
_rng = np.random.default_rng(150)
FIBRE, FIBRE_AT = _rng.uniform(1.6, 3.4, (STRIPS, 1)), _rng.random((STRIPS, 1))
SHAKE, SHAKE_AT = _rng.uniform(4.5, 8.5, (2, STRIPS, 2)), _rng.random((2, STRIPS, 2))
DUST, DUST_AT = _rng.uniform(0.12, 0.3, (STRIPS, LEDS)), _rng.random((STRIPS, LEDS))


def ease(x, a=0.0, b=1.0):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def fade(ago, tau):
    """1 when it happens, then dying away; nothing before."""
    return np.where(np.asarray(ago) >= 0, np.exp(-np.maximum(ago, 0) / tau), 0.0)


def mix(a, b, u):
    u = np.clip(np.asarray(u, np.float32), 0, 1)[..., None]
    return a * (1 - u) + b * u


def ribs(w, spine, ends, light, rim=ICE, edge=0.0, drift=0.0, grain=0.65, soft=0.06):
    """Eight ribs lit from the spine out to w (0..1). Their fibres stretch as they open, so one
    sees them being pulled apart. edge: how bright the very end of each is."""
    w = np.broadcast_to(w, (STRIPS, LEDS))
    s = SPINE / np.maximum(w, 0.02)
    body = ease((w - SPINE) / soft + 0.5) * (w > 0.005)
    fibre = 1 - grain + grain * (0.5 + 0.5 * np.sin(TAU * (s * FIBRE + FIBRE_AT - drift))) ** 2
    out = mix(spine, ends, s) * (body * fibre * light)[..., None]
    if np.max(edge) > 0.003:
        out = out + rim * (np.exp(-((SPINE - w + 0.02) / 0.022) ** 2) * (w > 0.01) * edge)[..., None]
    return out


def shiver(m, much):
    """The ends of the ribs tremble, each for itself: they move a hand's breadth, they don't blink."""
    x = np.sin(TAU * (SHAKE[0] * m.pos + SHAKE_AT[0])) + 0.7 * np.sin(TAU * (SHAKE[1] * 1.7 * m.pos + SHAKE_AT[1]))
    return much * x[np.arange(STRIPS)[:, None], SIDE]


# ── breath ────────────────────────────────────────────────────────────────────────────────

def calm(x):
    """A breath that is allowed to happen: in, a moment full, out, a moment empty. x in breaths."""
    x = np.asarray(x) % 1
    return ease(x, 0.02, 0.42) * (1 - ease(x, 0.52, 0.96))


def caught(beat, beats):
    """A breath that catches: three sips of air on the three beats of the waltz, each smaller than
    the last, and then it falls out of him. Breaths of three beats or less are only one gasp."""
    x = np.asarray(beat, float) % beats
    if beats <= 3:
        return ease(x, 0, 0.3 * beats) * (1 - ease(x, 0.4 * beats, 0.98 * beats))
    sips = 0.5 * ease(x, 0, 0.5) + 0.3 * ease(x, 1, 1.5) + 0.2 * ease(x, 2, 2.5)
    return sips * (1 - ease(x, 3.4, beats - 0.3))


# ── the heart ─────────────────────────────────────────────────────────────────────────────

def _heartbeats():
    """da-DUM: the one of every bar with drums and its pickup half a beat before, when a drum plays
    it, plus every other strong kick. Not in the bars where the music stops the heart."""
    kick, snare = T.lanes["kick"], T.lanes["snare"]
    near = lambda lane, t, least: bool(((np.abs(lane[0] - t) < 0.06) & (lane[1] > least)).any())  # noqa: E731
    out = []
    for bar in range(66, 114):
        if bar in (89, 95, 96, 97, 103, 111):
            continue
        out.append((T.time(bar), 1.0))
        up = T.time(bar, 3.5)
        if near(kick, up, 0.1) or near(snare, up, 0.35):
            out.append((up, 0.6))
    out += [(T.time(65, 3.5), 0.5)]
    known = np.array([t for t, _ in out])
    out += [(t, 0.8 * v) for t, v in kick.T if v > 0.7 and t > 78 and np.abs(known - t).min() > 0.12]
    return np.array(sorted(out)).T


BEATS = _heartbeats()


def beats(m, seconds):
    """Seconds ago and strengths of the last heartbeats."""
    a, b = np.searchsorted(BEATS[0], (m.pos - seconds, m.pos + 1e-4), "right")
    return m.pos - BEATS[0][a:b], BEATS[1][a:b]


def swell(m, tau=0.22):
    ago, v = beats(m, 1.5)
    return float((v * np.exp(-np.maximum(ago, 0) / tau)).max()) if len(ago) else 0.0


def pair(m, tau=0.2):
    """In the quiet parts the lead plays two notes at the top of the bar: the same heart, far away."""
    ago, v = m.recent("lead", 1.5)[1:]
    return float((v * np.exp(-ago / tau)).max()) if len(ago) else 0.0


def heart(level, skin=VIOLET, flesh=BRUISE, rest=0.06, still=0.0):
    """The triangle swells from its tip to its full size with a beat and shrinks back to the tip."""
    reach = rest + (1.08 - rest) * level ** 0.6
    light = ease((reach - TIP) / 0.14 + 0.5) * (still + (1 - still) * level)
    return mix(flesh, skin, TIP / max(reach, 0.05) - 0.15) * light[:, None]


# ── the voice ─────────────────────────────────────────────────────────────────────────────

def voice(m):
    """(is he speaking 0..1, the word 0..1). The lamp warms up just before he opens his mouth."""
    on = max((float(ease(m.pos, a - 0.4, a + 0.05)) * float(fade(max(0.0, m.pos - b), 0.3))
              for a, b in T.phrases if a - 0.5 < m.pos < b + 2), default=0.0)
    ago, v = m.recent("vocal", 1.2)[1:]
    return on, float((v * np.exp(-ago / 0.2)).max()) if len(ago) else 0.0


def lamp(m, row, x=0.0, level=None, word=None, color=LAMP, glow=GLOW):
    """His lamp: a filament as long as a hand that opens with every word, and its glow on the ribs."""
    on, say = voice(m)
    on, say = on if level is None else level, say if word is None else word
    d, k = np.abs(U - x), np.abs(ROW - row)
    core = np.exp(-(d / (0.055 + 0.075 * say)) ** 4) * (k < 0.5) * (0.35 + 0.65 * say)
    halo = np.exp(-(d / (0.2 + 0.16 * say)) ** 2) * np.where(k < 0.5, 0.4, 0.13 * (k < 1.5)) * (0.45 + 0.55 * say)
    return on * (color * core[..., None] + glow * halo[..., None])


# ── what the drums and the bass send through the body ─────────────────────────────────────

def cracks(m, size=0.3, tau=0.09, ends=1.0, ones=True):
    """Snares: ice at the ends of the ribs, another pair of ribs each time. The snare on the one is all of them."""
    n, ago, v = m.recent("snare", 5 * tau)
    out = np.zeros((STRIPS, LEDS), np.float32)
    for i, a, s in zip(n, ago, v):
        one = ((m.beat - a / T.beat_s + 0.1) % 3) < 0.2
        if one and not ones:
            continue
        k = (int(i) * 3) % 8
        rows = np.ones((STRIPS, 1)) if one else ((ROW == k) | (ROW == (k + 4) % 8)) * 1.0
        long = size * (0.5 + 0.5 * s) * (0.5 + 0.5 * math.exp(-a / tau))
        out = np.maximum(out, rows * ease((SPINE - ends + long) / 0.05) * (SPINE < ends + 0.01) * s * math.exp(-a / tau))
    return ICE * out[..., None]


def crest(d, front=0.12, tail=0.5):
    """A wave seen from the side: d is how far it is past this place."""
    return np.where(d > 0, np.exp(-np.maximum(d, 0) / tail), np.exp(-(d / front) ** 2))


def blood(ago, v, speed=5.5, tail=0.5, lean=0.42):
    """What the heart pumps: from the booth down the spine and out along every rib."""
    out = np.zeros((STRIPS, LEDS), np.float32)
    for a, s in zip(ago, v):
        out = np.maximum(out, s * math.exp(-a / 0.75) * crest(a * speed - ROW * lean - SPINE * 1.5, 0.14, tail))
    return out


def ring(ago, row, x=0.0, speed=8.0, tail=1.2):
    """A round wave from one place in the ceiling, in metres."""
    d = np.hypot(X - x * 1.66, Z - (1.7 + 0.943 * row))
    return crest(ago * speed - d, 0.25, tail)


# ── the heads: where they stand and when they may walk ────────────────────────────────────

def stand(booth, mid):
    h = Heads()
    h.aim(BOOTH, booth)
    h.aim(MID, mid)
    return np.array(h.az), np.array(h.dip)


def _walls(zs, y=2.25):
    return [(2.95, y, z) for z in zs] + [(-3.4, y, z) for z in zs[::-1]]


def _back(xs, y=2.25):
    return [(x, y, 9.0) for x in xs]


FULL = [(2.0, 2.4, -0.3), (0.75, 2.4, -0.3), (-0.95, 2.4, -0.3), (-2.2, 2.4, -0.3)]       # on the wall over the booth
WIDE = [(2.6, 2.4, -0.3), (1.1, 2.4, -0.3), (-1.15, 2.4, -0.3), (-2.9, 2.4, -0.3)]
LUNGS = stand(_walls((4.6, 5.6, 6.7, 7.9)), FULL)
OPEN = stand(_walls((4.6, 5.6, 6.7, 7.9)), WIDE)
FAN = stand(_back(np.linspace(2.5, -3.0, 8)), FULL)
NEAR = stand(_walls((4.2, 4.8, 5.4, 6.0), 2.4), WIDE)

# (from this bar, where, color over the booth, color in the middle). Heads never travel while they are lit:
# every line begins at a moment when all are dark. What moves on the walls is the light, not the lamps.
STAGE = [(0, LUNGS, "blue", "orange"), (33, LUNGS, "blue", "blue"), (50, OPEN, "magenta", "cyan"), (77.9, FAN, "blue", "cyan"), (89, OPEN, "magenta", "cyan"),
         (95.2, NEAR, "orange", "orange"), (103, LUNGS, "orange", "orange"), (112.9, LUNGS, "blue", "blue"), (146, OPEN, "orange", "orange")]
ORDER = np.array([8, 11, 9, 10, 0, 7, 9, 10, 3, 4, 8, 11, 1, 6, 2, 5])       # who plays which note of the lead


def heads(m, r, booth=0.0, mid=0.0):
    """Heads as the stage says, with these dimmers. Someone who has to walk first stays dark for a second."""
    if "movers" not in r.want:
        return
    bar, (az, dip), over, middle = next(x for x in reversed(STAGE) if m.bar >= x[0] or x[0] == 0)
    r.heads.az[:], r.heads.dip[:] = az, dip
    r.heads.paint(BOOTH, over)
    r.heads.paint(MID, middle)
    ready = 1.0 if bar == 0 or m.pos - T.time(bar) > 0.95 else 0.0
    r.heads.dim[BOOTH], r.heads.dim[MID] = np.asarray(booth) * ready, np.asarray(mid) * ready


def apart(x):
    """The four spots over the booth, from the inner two (0) to the outer two (1): they part without moving."""
    return np.array([x, 1 - x, 1 - x, x])


def claps(m, tau=0.1):
    """Dimmers for the middle: every clap is a spot on the wall over the booth, another one each time."""
    out = np.zeros(4)
    for i, a, v in zip(*m.recent("snare", 5 * tau)):
        k = (0, 2, 1, 3)[int(i) % 4]
        out[k] = max(out[k], v * math.exp(-a / tau))
    return out


def melody(m, tau=0.35, much=1.0):
    """(booth, middle) dimmers: every note of the lead is one spot."""
    out = np.zeros(HEADS)
    for i, a, v in zip(*m.recent("lead", 4 * tau)):
        k = ORDER[int(i) % len(ORDER)]
        out[k] = max(out[k], much * v * math.exp(-a / tau))
    return out[BOOTH], out[MID]


# ══ I. A chest that can't ═════════════════════════════════════════════════════════════════

def nothing(q, m, r):
    pass


def first_breath(q, m, r):
    """A pad, no pulse, black room. Somewhere in the middle something tries to breathe: three small
    sips of air every four bars, only at the breastbone. The second try gets a little further."""
    beat = m.beat - 3
    for_real = min(1.0, q.bar / 1.2)
    air = caught(beat - ROW * 0.12, 12) * (0.16 if m.bar < 6 else 0.26)
    where = np.exp(-((ROW - 3) / (1.0 if m.bar < 6 else 1.5)) ** 2)
    r.ceiling = ribs(air * where + shiver(m, 0.008), BLUE, DEEP, for_real * where * (0.2 + 3.4 * air), BLUE, 0.4 * where * for_real, m.bar * 0.2)


def far_heart(q, m, r):
    """The first notes come in pairs, da-dum: the heart is there, far away, at the tip of the
    triangle. The breath reaches for five ribs and still catches."""
    k = 0 if m.bar < 14 else 1
    air = caught(m.beat - 27 - ROW * 0.12, 12) * (0.36 + 0.08 * k)
    where = np.exp(-((ROW - 3) / (1.9 + 0.7 * k)) ** 2)
    r.ceiling = ribs(air * where + shiver(m, 0.012), BLUE, DEEP, where * (0.18 + 2.0 * air), BLUE, 0.5 * where, m.bar * 0.2)
    r.triangle = heart(pair(m, 0.4) * (0.14 + 0.2 * q.u), VIOLET, VIOLET, 0.05)


def shallow(q, m, r):
    """The bass comes in under him and now it is a whole chest, eight ribs, violet at the spine.
    Four bars for the first breath, two for the next ones: never more than half of what it could be."""
    slow = q.bar < 4
    beat = q.beat - ROW * 0.12
    air = caught(beat, 12 if slow else 6)
    land = float(fade(q.bar, 0.35))
    w = (0.12 + (0.36 if slow else 0.40) * air) * CAGE + shiver(m, 0.014)
    r.ceiling = ribs(w, mix(VIOLET, ICE, land * 0.5), BLUE, 0.2 + 0.7 * air + 0.5 * land, BLUE, 0.6, m.bar * 0.25)
    r.triangle = heart(pair(m) * 0.6, VIOLET, BRUISE, 0.06)
    heads(m, r)


def in_front_of_you(q, m, r):
    """"All that you see in front of you": everything holds still while he says it, and his lamp
    burns in front of everybody, behind the skin on the screen. Here only its glow is left, on the ribs before it."""
    on = voice(m)[0]
    hold = 1 - 0.75 * on
    air = max(0.6 * on, float(caught(q.beat, 3)))
    w = (0.12 + 0.34 * air) * CAGE + shiver(m, 0.016)
    r.ceiling = ribs(w, VIOLET, BLUE, (0.12 + 0.45 * air) * hold, BRUISE, 0.55 * hold, m.bar * 0.25) + lamp(m, 2)
    r.triangle = heart(pair(m) * 0.6 * hold, VIOLET, BRUISE, 0.06)
    heads(m, r)


def too_fast(q, m, r):
    """What he said didn't help. A gasp in every bar, the ends of the ribs bruise, the heart doubles."""
    air = caught(m.beat - ROW * 0.06, 3 if m.bar < 30 else 1.5)
    w = (0.10 + 0.40 * air) * CAGE + shiver(m, 0.028)
    r.ceiling = ribs(w, VIOLET, mix(BLUE, BRUISE, 0.5 + 0.5 * q.u), 0.18 + 0.55 * air, BRUISE, 0.8, m.bar * 0.3)
    r.triangle = heart(pair(m) * 0.8, BRUISE, BRUISE, 0.06)
    heads(m, r)


def inside_your_head(q, m, r):
    """"... is how you feel inside your head": the lamp is over their heads now, in the middle of the crowd."""
    on, say = voice(m)
    w = 0.30 * CAGE + shiver(m, 0.03)
    away = 1 - np.exp(-(((U * 1.66) ** 2 + ((ROW - 4) * 0.94) ** 2) / 1.3))          # they make room for it
    r.ceiling = ribs(w, VIOLET, BRUISE, 0.3 * (1 - 0.6 * on) * away, BRUISE, 0.8 * (1 - 0.65 * on) * away, m.bar * 0.3) + lamp(m, 4)
    r.triangle = heart(pair(m) * 0.7 * (1 - 0.6 * on), BRUISE, BRUISE, 0.06)
    heads(m, r)


def squeezed(q, m, r):
    """The riser presses the air out of him: ribs shut to a thin bright line down the spine."""
    x = float(ease(q.u))
    w = 0.30 * CAGE * (1 - x) + 0.022 + shiver(m, 0.016 * (1 - 0.5 * x))
    r.ceiling = ribs(w, mix(BRUISE, ICE, x), BRUISE, 0.3 + 0.5 * x, BRUISE, 0.8 * (1 - x), grain=0.3)
    r.triangle = heart(0.10 + 0.25 * x, BRUISE, BRUISE, 0.05)
    heads(m, r)


# ══ II. The first drop is a breath ════════════════════════════════════════════════════════

def air(q, m, r):
    """No drum announces this drop, the bass swells up over two thirds of a second. So the ribs open
    exactly that long, from a line to the whole width of the room."""
    x = float(ease(q.u)) ** 1.3
    w = 0.022 + 1.02 * x * (1 - 0.12 * (1 - CAGE)) + shiver(m, 0.01 * (1 - x))
    r.ceiling = ribs(w, mix(ICE, VIOLET, x), BLUE, 0.5 + 0.35 * x, ICE, 0.9, x, 0.3 + 0.35 * x)
    r.triangle = heart(0.3 + 0.7 * x, VIOLET, BRUISE)
    heads(m, r)


def notes_out(m, seconds=2.2, speed=0.95):
    """Every bass note swells out of the spine and runs to the ends of the ribs."""
    out = np.zeros((STRIPS, LEDS), np.float32)
    for a, v in zip(*m.recent("wub", seconds)[1:]):
        out = np.maximum(out, (0.45 + 0.55 * v) * math.exp(-a / 0.8) * crest(a * speed * 1.4 - SPINE - 0.03 * ROW, 0.16, 0.45))
    return out


def first_air(q, m, r):
    """Eight bars of being able to. The chest is wide open, only the bass moves in it: each note
    swells out of the spine. On the wall over the booth the light wanders from the two inner spots
    to the two outer ones and back, with the breath."""
    top = float(fade(q.bar, 0.9))
    breath = calm((q.bar - ROW * 0.08) / 4 + 0.42)
    w = 0.80 + 0.22 * breath
    r.ceiling = ribs(w, VIOLET, BLUE, 0.20 + 0.24 * breath + 0.5 * top, ICE, 0.3 * breath, m.bar * 0.3)
    r.ceiling = r.ceiling + mix(VIOLET, BLUE, SPINE) * (notes_out(m) * 0.95)[..., None] + ICE * (0.25 * top)
    r.triangle = heart(max(top, 0.55 * m.hit("wub", 0.5)), VIOLET, BRUISE, 0.1, 0.05)
    up = float(ease(q.bar, 0.2, 2.0)) * (1 - float(ease(q.bar, 7.2, 7.9)))
    heads(m, r, 0.3 * up * breath.mean(), 0.9 * up * apart(breath.mean()))


def waltz(q, m, r):
    """The bass finds a rhythm and the chest begins to sway with it, left for one bar, right for
    the next. The notes run from the heart to the back of the room and turn the blue violet."""
    lean = 0.38 * math.sin(TAU * q.bar / 2) * float(ease(q.bar, 0, 1.5))
    ago, v = m.recent("wub", 1.8)[1:]
    wave = blood(ago, 0.4 + 0.6 * v, 4.6, 0.8)
    side = np.exp(-((U - lean) / 0.75) ** 2)
    out = 1 - float(ease(q.bar, 7.5, 8))
    r.ceiling = ribs(1.0, VIOLET, BLUE, 0.42 * side * out, drift=m.bar * 0.3) + mix(BRUISE, VIOLET, SPINE * 1.3) * (1.15 * wave * (0.4 + 0.6 * side))[..., None]
    r.triangle = heart(0.6 * m.hit("wub", 0.5), VIOLET, BRUISE, 0.08, 0.04)
    b, c = melody(m, 0.6)
    up = 0.3 * float(ease(q.bar, 0.8, 2)) * (1 - float(ease(q.bar, 7, 7.8)))
    heads(m, r, b, np.maximum(c, up * (1 + np.array([1, 1, -1, -1]) * lean / 0.38)))


# ══ III. And it goes again ════════════════════════════════════════════════════════════════

def hollow(q, m, r):
    """The bass is gone from one moment to the next. The ribs stand open and empty, only their ends
    are lit; then they begin to close. The first claps crack like ice."""
    close = float(ease(q.bar, 0.6, 3))
    w = 1.0 - 0.5 * close * (1.2 - 0.2 * CAGE) + shiver(m, 0.004 + 0.01 * close)
    r.ceiling = ribs(w, DEEP, BLUE, 0.4 * (1 - 0.3 * close), BLUE, 1.0, grain=0.85) + cracks(m, 0.25, 0.14, ones=False)
    r.triangle = heart(0.3 * pair(m), VIOLET, VIOLET, 0.05)
    heads(m, r)


def shivers(q, m, r):
    """Claps on the eighths: each one somewhere else at the ends of the ribs, never the whole room.
    On the wall over the booth another spot for each. Underneath, the breath starts catching again."""
    air_ = caught(q.beat - ROW * 0.08, 6)
    w = (0.16 + 0.36 * air_) * CAGE + shiver(m, 0.022)
    r.ceiling = ribs(w, VIOLET, BLUE, 0.35 + 0.15 * q.u + 0.65 * air_, BLUE, 1.0, m.bar * 0.3) + 0.8 * cracks(m, 0.22, 0.09)
    r.triangle = heart(0.45 * pair(m), VIOLET, BRUISE, 0.05)
    heads(m, r, 0, 0.8 * claps(m))


def tighter(q, m, r):
    """A stumbling bass fill, then a gasp in every bar, and every bar a little less air. The claps
    don't stay at the walls any more, they follow the ribs inward."""
    fill = m.hit("wub", 0.12) if q.bar < 1.05 else 0.0
    air_ = caught(q.beat - ROW * 0.05, 3)
    room = 0.42 - 0.18 * q.u
    w = (0.14 + room * air_) * CAGE + 0.10 * fill + shiver(m, 0.03)
    ends = 1.0 - 0.45 * float(ease(q.u, 0.15, 1))
    r.ceiling = ribs(w, mix(VIOLET, BRUISE, 0.6 * q.u), BRUISE, 0.32 + 0.2 * q.u + 0.5 * air_ + 0.4 * fill, BRUISE, 1.0, m.bar * 0.4) + 0.9 * cracks(m, 0.2, 0.08, ends)
    r.triangle = heart(0.5 * float(caught(q.beat, 3)) + 0.12 * pair(m), BRUISE, BRUISE, 0.06)
    heads(m, r, 0, claps(m))


def panting(q, m, r):
    """Two gasps a bar. Then no more room: in the last bar everything is pressed against the spine and shakes."""
    hold = float(ease(q.bar, 1.75, 2.9))
    air_ = caught(q.beat, 1.5) * (1 - hold)
    w = (0.12 + 0.26 * air_) * CAGE * (1 - 0.8 * hold) + 0.02 * hold + shiver(m, 0.032 - 0.016 * hold)
    r.ceiling = ribs(w, mix(BRUISE, ICE, 0.7 * hold), BRUISE, 0.5 + 0.45 * air_ + 0.4 * hold, BRUISE, 0.9 * (1 - 0.5 * hold), m.bar * 0.5, 0.65 - 0.4 * hold) + 0.8 * cracks(m, 0.2, 0.08, 0.5) * (1 - hold)
    r.triangle = heart(max(0.5 * air_ + 0.35 * hold, 0.6 * m.hit("wub", 0.3)), BRUISE, BRUISE, 0.06)
    heads(m, r, 0, claps(m) * (1 - hold))


def held(q, m, r):
    """One bar with nothing under it: he holds his breath. One clap puts the room out, a spark is left
    at the tip of the heart. On the last eighth it goes "da" ..."""
    shut = float(fade(m.pos - T.time(65), 0.07))
    r.ceiling = ribs(0.35 * shut, ICE, ICE, shut, grain=0.2) if shut > 0.02 else r.ceiling
    da = float(fade(m.pos - T.time(65, 3.5), 0.12))
    r.triangle = heart(max(0.8 * shut, 0.45 * da), BRUISE, BRUISE, 0.02, 0.0) + BRUISE * (0.22 * (TIP < 0.02))[:, None]
    heads(m, r)


# ══ IV. "DUM": the ribs open ══════════════════════════════════════════════════════════════

def opening(ago, start=0.3):
    """How wide the ribs are after a hit on the one: open at once, sink a little until the next."""
    return start + (1.03 - start) * float(ease(ago, -0.02, 0.24)) ** 0.7 - 0.30 * float(ease(ago, 0.45, 1.15))


def release(q, m, r):
    """The drop. White, once, out of the spine to the walls, and then he breathes: on every one the
    whole chest is thrown open, by the end of the bar it sinks. The heart beats da-DUM above the booth."""
    one = (m.beat % 3) * T.beat_s
    first = float(fade(q.bar * T.bar_s, 0.55))
    kick = float(fade(one, 0.4))
    w = opening(one, 0.02 if q.bar < 1 else 0.45)
    bass = notes_out(m, 1.4)
    r.ceiling = ribs(w, mix(VIOLET, SNOW, first), mix(BLUE, ICE, first), 0.2 + 0.8 * kick + 0.5 * first, ICE, 0.35 + 0.65 * kick, m.bar * 0.5, 0.5 * (1 - first))
    r.ceiling = r.ceiling + VIOLET * (bass * 0.6 * (1 - first) * (SPINE < w))[..., None] + cracks(m, 0.25, 0.09, ones=False)
    r.triangle = heart(max(0.8 * swell(m), first), mix(VIOLET, SNOW, first), mix(BRUISE, SNOW, first), 0.08)
    b, c = melody(m, 0.3)
    heads(m, r, np.maximum(b * 0.8, float(fade(q.bar * T.bar_s, 0.12))), np.maximum(c, max(first, 0.7 * kick)))        # the lamps over the booth hang before the screen: short


def rib_by_rib(q, m, r):
    """The same breath, but one feels how long the body is: the opening runs from the first rib to the
    last, and the bass answers in magenta from the back."""
    one = ((m.beat % 3) * T.beat_s - ROW * 0.055)
    kick = fade(one, 0.4)
    w = np.where(one >= 0, 0.35 + 0.68 * ease(one, -0.02, 0.2) ** 0.7 - 0.45 * ease(one, 0.4, 1.0), 0.35)
    ago, v = m.recent("wub", 1.2)[1:]
    back = blood(ago, v, 5.0, 0.45)[::-1]
    r.ceiling = ribs(w, BLUE, DEEP, 0.16 + 0.95 * kick, ICE, 0.25 + 0.75 * kick, m.bar * 0.5, 0.5) + BRUISE * (0.75 * back)[..., None] + cracks(m, 0.25, 0.09, ones=False)
    r.triangle = heart(0.8 * swell(m), BRUISE, BRUISE, 0.08)
    b, c = melody(m, 0.3)
    heads(m, r, b, c)


def pumping(q, m, r):
    """The chest is dark and what one sees is the blood: every heartbeat leaves the triangle, runs down
    the spine and out along the ribs to the walls."""
    ago, v = beats(m, 1.8)
    bass, much = m.recent("wub", 1.2)[1:]
    r.ceiling = mix(SNOW, BRUISE, 0.6 + SPINE) * blood(ago, v, 6.0, 0.5)[..., None] + VIOLET * (blood(bass, much, 3.6, 0.6) * 0.35)[..., None]
    r.ceiling = r.ceiling + cracks(m, 0.22, 0.09, ones=False)
    r.triangle = heart(swell(m), BRUISE, BRUISE, 0.08)
    b, c = melody(m, 0.3)
    heads(m, r, b, c)


def stumbles(q, m, r):
    """Bar 77: four hits against the three beats. The body trips over itself, two ribs at a time,
    from the booth to the back wall."""
    r.strobe = True
    x = q.beat / 0.75
    k = np.floor(ROW / 2)
    hit = fade((x - k) * 0.3, 0.13) * (x >= k)
    r.ceiling = ribs(1.0, mix(VIOLET, SNOW, hit), mix(BRUISE, ICE, hit), hit, grain=0.2) + ICE * (cracks(m, 0.2, 0.07).max(2) * 0.6)[..., None]
    r.triangle = heart(0.7 * float(fade((x % 1) * 0.3, 0.12)), VIOLET, BRUISE, 0.08)
    turn = int(x) % 4
    heads(m, r, (np.arange(8) // 2 == turn) * float(fade((x % 1) * 0.3, 0.2)), (np.arange(4) == turn) * 1.0)


def skips(q, m, r):
    """... and the heart misses: the bass is out for a beat and a half. One hit, then only the ends of
    the ribs, holding on; it comes back in the middle of the bar, and so does the light."""
    one = float(fade(q.beat * T.beat_s, 0.13))
    back = m.pos - 93.37
    again = float(ease(back, -0.05, 0.15))
    out = 1 - again
    r.ceiling = ribs(1.0, VIOLET, BRUISE, 0.8 * one + again * (0.15 + 0.5 * float(fade(back, 0.3))), ICE, 0.25 * out + 0.5 * again, m.bar * 0.5) + cracks(m, 0.2, 0.1, ones=False)
    r.triangle = heart(max(one, 0.7 * float(fade(back, 0.25))), BRUISE, BRUISE, 0.03)
    heads(m, r)


def from_outside(q, m, r):
    """The air comes in from the walls: on the one the light starts at the ends of the ribs and falls
    to the spine. Bar 81 thins out and dips, he is getting ready to float."""
    one = (m.beat % 3) * T.beat_s
    kick = float(fade(one, 0.45))
    inn = float(ease(one, -0.02, 0.38))
    dip = float(ease(m.pos, 96.62, 96.8)) * (1 - float(ease(m.pos, 97.15, 97.36)))
    lit = ease((SPINE - 1 + inn * 1.05) / 0.08 + 0.5)
    wave = crest(inn * 1.05 - (1 - SPINE), 0.05, 0.35)
    r.ceiling = (mix(VIOLET, BLUE, SPINE) * (lit * (0.18 + 0.55 * kick))[..., None] + ICE * (wave * kick * 0.9 * (inn < 0.999))[..., None]
                 + BLUE * (0.6 * notes_out(m, 1.4))[..., None] + cracks(m, 0.2, 0.09, ones=False)) * (1 - 0.88 * dip)
    r.triangle = heart(0.8 * swell(m) * (1 - 0.6 * dip), VIOLET, VIOLET, 0.08)
    b, c = melody(m, 0.35)
    heads(m, r, b, c)


def two_lungs(q, m, r):
    """Fewer notes, more room: he waltzes. One: both lungs. Two: the left one, three: the right one,
    blue and magenta, and dust hangs in the light."""
    bar, beat = divmod(m.beat, 3)
    late = 0.07 * ROW * (q.bar >= 4)                  # from the fifth bar on it also runs down the room
    t = lambda n: (beat - n) * T.beat_s - late  # noqa: E731
    both, left, right = (fade(t(n), tau) for n, tau in ((0, 0.5), (1, 0.45), (2, 0.45)))
    if int(bar) % 2:
        left, right = right, left
    lung = np.where(U > 0, np.maximum(both, 0.8 * left), np.maximum(both, 0.8 * right))
    first, second = (1, 2) if int(bar) % 2 == 0 else (2, 1)
    since = np.where(U > 0, np.where(t(first) >= 0, t(first), t(0)), np.where(t(second) >= 0, t(second), t(0)))
    w = 0.45 + 0.58 * ease(since, -0.03, 0.28) - 0.18 * ease(t(0), 0.6, 1.2)
    side = np.where((U > 0)[..., None], BLUE, BRUISE)
    dust = np.maximum(0, np.sin(TAU * (DUST_AT + DUST * m.pos))) ** 60
    r.ceiling = ribs(w, 0.4 * VIOLET + 0.6 * side, side, 0.05 + 0.9 * lung, ICE, 0.15 + 0.6 * lung, m.bar * 0.35) + ICE * (0.45 * dust * (SPINE < w))[..., None]
    r.ceiling = r.ceiling + 0.8 * cracks(m, 0.16, 0.09, ones=False)
    r.triangle = heart(0.6 * swell(m, 0.3), VIOLET, BRUISE, 0.08)
    b, c = melody(m, 0.5)
    heads(m, r, b, np.maximum(c, 0.7 * lung[0, [0, 0, -1, -1]]))


def racing(q, m, r):
    """Bars that fill up with kicks: every one a wave of blood, they chase each other to the back wall,
    and the claps race along the walls."""
    if m.bar >= 93.4:
        r.strobe = True
    ago, v = beats(m, 1.4)
    up = q.u if q.bars > 1.5 else 0.3
    r.ceiling = mix(SNOW, BRUISE, 0.5 - 0.3 * up + SPINE) * blood(ago, v, 7.0, 0.35 + 0.35 * up)[..., None] + VIOLET * (0.12 + 0.12 * up) + cracks(m, 0.3 + 0.3 * up, 0.075, ones=False)
    r.triangle = heart(swell(m, 0.14), BRUISE, mix(BRUISE, SNOW, 0.3), 0.08)
    n, a, s = m.recent("snare", 0.4)
    booth = np.zeros(8)
    for i, x, y in zip(n, a, s):
        booth[(int(i) * 3) % 8] = y * math.exp(-x / 0.09)
    heads(m, r, booth, melody(m, 0.25)[1])


def heart_stops(q, m, r):
    """Bar 89, one bar of nothing. Two claps and one note in the dark, at two far ends of the room."""
    n, ago, v = m.recent("snare", 0.6)
    for i, a, s in zip(n, ago, v):
        k = 1 if (m.beat - a / T.beat_s + 0.1) % 3 < 0.5 else 6
        r.ceiling[k] += ICE * (ease((SPINE[k] - 0.75) / 0.05) * s * math.exp(-a / 0.1))[:, None]
    heads(m, r, 0, 0)


def release_again(q, m, r):
    """Air again, all of it, and more than before: the ribs open and the blood runs with them."""
    one = (m.beat % 3) * T.beat_s
    kick, first = float(fade(one, 0.45)), float(fade(q.bar * T.bar_s, 0.4))
    ago, v = beats(m, 1.5)
    w = opening(one, 0.02 if q.bar < 1 else 0.5)
    r.ceiling = ribs(w, mix(BRUISE, ICE, first), mix(VIOLET, ICE, first), 0.15 + 0.6 * kick + 0.4 * first, ICE, 0.4 + 0.6 * kick, m.bar * 0.5) + ICE * (0.6 * blood(ago, v, 6.0, 0.35))[..., None]
    r.ceiling = r.ceiling + cracks(m, 0.28, 0.09, ones=False)
    r.triangle = heart(max(swell(m), first), BRUISE, mix(BRUISE, ICE, first), 0.08)
    b, c = melody(m, 0.35)
    heads(m, r, np.maximum(b, 0.8 * kick * (np.arange(8) % 2 == int(m.bar) % 2)), np.maximum(c, 0.8 * kick))


# ══ V. Full stop ══════════════════════════════════════════════════════════════════════════

def runs_down(q, m, r):
    """The tape stops, and the body with it: what was wide open sinks shut, slower and slower, darker
    and darker, and the last blood never gets to the back."""
    x = q.u
    slow = 1 - (1 - x) ** 2.2
    dim = (1 - x) ** 1.8
    w = 1.0 - 0.96 * slow * (0.7 + 0.3 * ROW / 7)
    wave = crest(slow * 3.0 - ROW * 0.42 - SPINE * 1.5, 0.2, 0.5)
    r.ceiling = ribs(np.maximum(w, 0.03), mix(VIOLET, SNOW, dim * dim), BRUISE, dim * 0.8, ICE, dim * 0.8, slow) + SNOW * (0.6 * wave * dim)[..., None]
    r.triangle = heart(dim * (1 - 0.5 * slow), BRUISE, mix(BRUISE, SNOW, dim), 0.03)
    heads(m, r)


def full_stop(q, m, r):
    """Absolutely nothing. (The heads walk to where the warm part needs them.)"""
    heads(m, r)


def one_lamp(q, m, r):
    """In the dark, in the middle of the crowd, he says something. Then that is gone too."""
    r.ceiling = lamp(m, 4, word=0.25 + 0.75 * float(ease(m.pos, 115.2, 115.42)) * (1 - 0.6 * float(ease(m.pos, 115.55, 116.1)))) * (1 - float(ease(m.pos, 116.05, 116.4)))
    heads(m, r)


# ══ VI. The lamp catches ══════════════════════════════════════════════════════════════════

def catches(q, m, r):
    """The last drop starts where he spoke: his lamp bursts and the whole ceiling catches, in rings, from
    the middle of the crowd to all four walls. For the first time the body is warm. Every heartbeat
    is another ring, and every bar more of the gold stays."""
    ago, v = beats(m, 2.2)
    first = float(fade(q.bar * T.bar_s, 0.6))
    stay = 0.10 + 0.05 * min(q.bar, 5)
    light = sum((s * math.exp(-a / 0.7) * ring(a, 4, 0, 7.5, 1.1) for a, s in zip(ago, v)), np.zeros((STRIPS, LEDS)))
    d = np.hypot(X, (ROW - 4) * 0.943)
    seen = ease((q.bar * T.bar_s * 7.5 - d) / 0.4)
    light = np.minimum(light, 1.2) * seen
    hot = first * seen
    gold = mix(LAMP, COAL, d / 3.4)
    r.ceiling = gold * light[..., None] + FLARE * (0.75 * hot)[..., None] + mix(GOLD, VIOLET, (d - 0.4 - 0.75 * q.bar) / 0.5) * (stay * seen * (1 - 0.35 * np.sin(TAU * (SPINE * FIBRE + FIBRE_AT - m.bar * 0.4)) ** 2))[..., None]
    r.ceiling = r.ceiling + cracks(m, 0.22, 0.09, ones=False)
    r.triangle = heart(max(swell(m, 0.28), first), COAL, mix(GOLD, FLARE, 0.2 + 0.8 * first), 0.1)
    b, c = melody(m, 0.4)
    kick = float(fade((m.beat % 3) * T.beat_s, 0.35))
    heads(m, r, np.maximum(0.4 * b, 0.8 * float(fade(q.bar * T.bar_s, 0.12))), np.maximum(c, max(first, 0.9 * kick)))        # over the booth: out of the way of the lids


def missed_again(q, m, r):
    """The second time the heart is stopped nobody is afraid: three notes fall through the dark, warm."""
    n, ago, v = m.recent("lead", 0.8)
    for i, a, s in zip(n, ago, v):
        if m.pos - a > T.time(103) + 0.1:
            k = (int(i) * 2 + 1) % 7
            d = np.abs(U - (0.5, -0.45, 0.05)[int(i) % 3])
            r.ceiling[k] += GOLD * (np.exp(-(d[k] / 0.09) ** 2) * s * math.exp(-a / 0.18))[:, None]
    n, ago, v = m.recent("snare", 0.5)
    for a, s in zip(ago, v):
        r.ceiling += ICE * (ease((SPINE - 0.8) / 0.05) * s * math.exp(-a / 0.09) * 0.8)[..., None]
    heads(m, r, 0, 0)


def warm_ribs(q, m, r):
    """The breath of the first drop, in gold: ribs thrown open on every one, glowing red at their ends, the
    bass running through them like embers when somebody blows."""
    one = (m.beat % 3) * T.beat_s
    kick, first = float(fade(one, 0.45)), float(fade(q.bar * T.bar_s, 0.4))
    w = opening(one, 0.05 if q.bar < 1 else 0.5)
    r.ceiling = ribs(w, mix(GOLD, FLARE, first), COAL, 0.12 + 0.5 * kick + 0.5 * first, LAMP, 0.4 + 0.6 * kick, m.bar * 0.5) + GOLD * (0.6 * notes_out(m, 1.4) * (SPINE < w + 0.05))[..., None]
    r.ceiling = r.ceiling + cracks(m, 0.25, 0.09, ones=False)
    r.triangle = heart(max(swell(m), first), COAL, mix(GOLD, FLARE, 0.4), 0.1)
    b, c = melody(m, 0.4)
    heads(m, r, b, np.maximum(c, 0.8 * kick))


def aside(q, m, r):
    """The drums step back for one bar, he says a word, and everything listens."""
    hit = float(fade(q.beat * T.beat_s, 0.2))
    on, say = voice(m)
    say = max(say, float(fade(m.pos - 127.55, 0.3)))
    r.ceiling = ribs(1.0, GOLD, COAL, (0.06 + 0.7 * hit) * (1 - 0.6 * on), LAMP, 0.35 * (1 - on), m.bar * 0.3) + lamp(m, 2, word=say)
    r.triangle = heart(hit, COAL, GOLD, 0.08)
    heads(m, r, 0, 0.6 * hit)


def everything(q, m, r):
    """The top of the song. All of it at once, for three bars: ribs, blood, ring, heart, every spot. On each
    one the ribs shudder, every other one in turn, ten times a second, for as long as a beat."""
    one = (m.beat % 3) * T.beat_s
    dip = float(ease(m.pos, 131.02, 131.2)) * (1 - float(ease(m.pos, 131.62, 131.72)))
    kick, first = float(fade(one, 0.45)), float(fade(q.bar * T.bar_s, 0.4))
    r.strobe = q.bar < 2.35
    ago, v = beats(m, 1.8)
    shudder = ((ROW + int(one * 10 + 1e-6)) % 2 == 0) * float(fade(one, 0.3)) * (one < 0.4)
    burst = sum((s * math.exp(-a / 0.6) * ring(a, 4, 0, 8, 0.9) for a, s in zip(ago, v)), np.zeros((STRIPS, LEDS)))
    w = opening(one, 0.6)
    bass, much = m.recent("wub", 1.2)[1:]
    r.ceiling = (ribs(w, mix(GOLD, FLARE, 0.7 * kick), COAL, 0.2 + 0.7 * kick, LAMP, 0.5 + 0.5 * kick, m.bar * 0.5) + GOLD * (0.6 * np.minimum(burst, 1))[..., None]
                 + BRUISE * (0.6 * blood(bass, much, 4.5, 0.4))[..., None] + FLARE * (0.8 * shudder * (1 - 0.4 * SPINE))[..., None] + cracks(m, 0.35, 0.09, ones=False)) * (1 - 0.8 * dip)
    r.triangle = heart(max(swell(m, 0.28), first), COAL, mix(GOLD, FLARE, 0.6), 0.12) * (1 - 0.7 * dip)
    b, c = melody(m, 0.3)
    lead = np.where(np.arange(8) % 2 == int(m.beat) % 2, float(m.pulse(0.22)), 0.0)                      # short: the eyes open behind them
    heads(m, r, np.maximum(0.4 * b, lead) * (1 - dip), np.maximum(c, 0.4 + 0.6 * kick) * (1 - dip))


def only_him(q, m, r):
    """Third time the heart stops, and this time somebody is there: a few words, one lamp."""
    end = float(fade(m.pos - T.time(111), 0.08))
    r.ceiling = lamp(m, 4) + ribs(1.0, GOLD, COAL, 0.7 * end, grain=0.4)
    r.triangle = heart(end, COAL, GOLD, 0.03)
    heads(m, r)


def last_opening(q, m, r):
    """It comes back a moment early, and he with it: the ribs open for the last time, and they stay open."""
    t = q.bar * T.bar_s
    first = float(fade(t, 0.5))
    ago, v = beats(m, 1.2)
    r.strobe = t < 0.5
    w = 0.02 + 1.02 * float(ease(t, -0.02, 0.3)) ** 0.7
    r.ceiling = ribs(w, mix(GOLD, FLARE, first), mix(COAL, GOLD, 0.3 + 0.5 * first), 0.42 + 0.6 * first, LAMP, 0.6, m.bar * 0.4) + GOLD * (0.6 * blood(ago, v, 6, 0.6))[..., None] + cracks(m, 0.25, 0.09, ones=False)
    r.triangle = heart(max(swell(m, 0.35), first), GOLD, mix(GOLD, FLARE, 0.4 + 0.6 * first), 0.1)
    out = 1 - float(ease(q.u, 0.7, 0.98))
    heads(m, r, 0.8 * float(fade(t, 0.12)), (0.4 + 0.6 * first) * out)


def cools(q, m, r):
    """A low-pass closes over the music like water over a head. The gold drains to violet and to night, from
    the ends inward. But the ribs don't shut any more."""
    x = float(ease(q.u))
    hit = float(fade(m.pos - T.time(113), 0.3))
    here = ease(1.5 * x + 0.6 * SPINE - 0.5, 0, 0.9)
    color = mix(GOLD, VIOLET, np.clip(here * 2, 0, 1)) * (1 - np.clip(here * 2 - 1, 0, 1))[..., None] + DEEP * np.clip(here * 2 - 1, 0, 1)[..., None]
    fibre = 0.45 + 0.55 * (0.5 + 0.5 * np.sin(TAU * (SPINE * FIBRE + FIBRE_AT - m.bar * 0.3))) ** 2
    r.ceiling = color * (fibre * (0.40 - 0.24 * x + 0.3 * hit))[..., None]
    r.triangle = heart(0.7 * hit + 0.25 * (1 - x), VIOLET, mix(VIOLET, GOLD, 1 - x), 0.05)
    heads(m, r)


# ══ VII. Acceptance ═══════════════════════════════════════════════════════════════════════
SENTENCES = T.phrases[5:]                      # eight of them, for eight ribs
STANDS = np.array([7, 0, 6, 1, 5, 2, 4, 3])    # from both ends of the body to the breastbone, where it all began
PLACE = np.array([-0.30, 0.28, -0.16, 0.34, -0.36, 0.18, -0.10, 0.0])         # where on the rib he stands
LAST = SENTENCES[7]
GONE = np.zeros(STRIPS)                        # when each rib goes out: with the last notes, in the same order
GONE[STANDS] = 180.2, 182.12, 185.97, 186.4, 187.36, 188.56, 189.76, 190.96
WORDS = T.lanes["vocal"][0][T.lanes["vocal"][0] > LAST[0] - 0.1]


def night(m, level=1.0):
    """The open chest asleep: full width, deep blue, one breath that takes four bars in and four bars out."""
    breath = calm((m.bar - 114 - ROW * 0.12) / 8)
    low = m.recent("wub", 2.5)[1:]
    hum = sum((v * a * math.exp(1 - a / 0.35) / 0.35 * math.exp(-a / 0.8) for a, v in zip(*low)), 0.0)
    fibre = 0.35 + 0.65 * (0.5 + 0.5 * np.sin(TAU * (SPINE * FIBRE * (1.15 - 0.3 * breath) + FIBRE_AT))) ** 2
    return level * (mix(VIOLET, DEEP, 0.35 + SPINE) * (fibre * (0.07 + 0.30 * breath))[..., None] + VIOLET * (0.22 * min(hum, 1.0) * ease(SPINE, 0.35, 1.0))[..., None])


def warmed(m):
    """(8, 200, 3): what his sentences left behind. Each warms the rib it was said on, outward from where
    he stood, and it goes on glowing and breathing with the rest."""
    out = np.zeros((STRIPS, LEDS, 3), np.float32)
    full = float(ease(m.pos, LAST[0], LAST[1]))
    for (a, b), row, x in zip(SENTENCES, STANDS, PLACE):
        t = m.pos - a
        if t <= 0:
            continue
        off = m.pos - GONE[row]
        if off > 1.6:
            continue
        reach = 0.12 + 1.5 * float(ease(t, 0.3, 7.0 if row else 3.5))
        reach *= 1 - float(ease(off, 0, 1.4))
        d = np.abs(U[row] - x)
        breath = float(calm((m.bar - 114 - row * 0.12) / 8))
        level = (0.15 + 0.16 * breath + 0.30 * full) * (1 - math.exp(-t / 2.0))
        fibre = 0.55 + 0.45 * (0.5 + 0.5 * np.sin(TAU * (SPINE[row] * FIBRE[row] + FIBRE_AT[row] - m.bar * 0.04))) ** 2
        s = np.clip(d / max(reach, 0.01), 0, 1)
        out[row] = mix(GOLD, GLOW, s) * (ease((reach - d) / 0.35) * fibre * level)[:, None]
    return out


def standing(m):
    """Which sentence he is at: the one he says, or said last."""
    return max(0, sum(m.pos > a - 0.6 for a, _ in SENTENCES) - 1)


def open_night(q, m, r):
    """It is quiet, and the chest stays open. The first breath that takes as long as it takes, and the
    spots on the wall over the booth part with it."""
    r.ceiling = night(m)
    r.triangle = VIOLET * (0.10 * float(calm((m.bar - 114) / 8)) * ease(0.35 - TIP, 0, 0.3))[:, None]
    up = float(ease(q.bar, 1.5, 4))
    heads(m, r, 0, 0.35 * up * apart(float(calm((m.bar - 114) / 8))))


def acceptance(q, m, r):
    """He speaks, and doesn't have to fight the room for it. Each sentence stands on another rib, nearer
    and nearer to the breastbone, and that rib stays warm. The heart is slow and small and learns the colour."""
    j = standing(m)
    on = voice(m)[0]
    r.ceiling = night(m, 1 - 0.35 * on) + warmed(m) + lamp(m, STANDS[j], PLACE[j])
    warm = j / 7 + 0.1
    slow = math.exp(-((m.beat - 5.5) % 6) / 0.7) * 0.5 + math.exp(-(m.beat % 6) / 1.1)
    r.triangle = heart(0.22 * min(slow, 1.0), mix(VIOLET, GLOW, warm), mix(VIOLET, GOLD, warm), 0.05) * (1 - 0.5 * on)
    b, c = melody(m, 0.9, 0.35)
    away = 1 - float(ease(m.bar, 144.8, 145.8))
    heads(m, r, 0, np.maximum(c, 0.35 * apart(float(calm((m.bar - 114) / 8)))) * away)


def last_sentence(q, m, r):
    """"No amount of anxiety makes any difference to anything that is going to happen." The filter opens and
    he stands on the breastbone, where the first breath got stuck. With every word one more lamp in the
    room is lit, and stays."""
    r.ceiling = night(m, 1 - float(ease(q.u, 0, 0.8))) + warmed(m) + lamp(m, 3)
    said = m.pos - WORDS
    fill = float(sum(ease(x, 0, 0.5) for x in said)) / len(WORDS)
    word = voice(m)[1]
    r.triangle = heart(0.12 + 0.88 * fill, GLOW, GOLD, 0.05) * (0.25 + 0.35 * fill + 0.2 * word)
    lit = np.array([float(ease(said[min(k + 2, len(said) - 1)], 0, 0.25)) for k in range(HEADS)])
    lit = lit[np.argsort(np.array([8, 11, 9, 10, 0, 7, 1, 6, 2, 5, 3, 4]))]
    heads(m, r, 0.22 * lit[BOOTH], 0.8 * lit[MID])


def one_by_one(q, m, r):
    """Nothing more is said. With each of the last notes one rib closes its eyes, from the ends of the
    body inward, and the spots go with them. His lamp stays on."""
    t = m.pos
    r.ceiling = warmed(m) + lamp(m, 3, level=1.0, word=0.6 + 0.4 * voice(m)[1])
    left = float(np.mean([1 - ease(t - g, 0, 1.4) for g in GONE if g < 190]))
    r.triangle = heart(left, GLOW, GOLD, 0.03) * (0.6 * left)
    order = np.array([3, 4, 2, 5, 1, 6, 0, 7, 10, 9, 11, 8])
    off = np.zeros(HEADS)
    off[order] = np.linspace(180.3, 189.6, HEADS)
    dim = 1 - ease(t, off, off + 1.3)
    heads(m, r, 0.22 * dim[BOOTH], 0.8 * dim[MID])


def one_light(q, m, r):
    """The music has ended, the room still rings. One lamp, nothing else, cooling down, and out."""
    t = m.pos - T.time(160)
    level = (1 - float(ease(t, 2.0, 9.6))) ** 1.4
    cool = float(ease(t, 2, 9))
    r.ceiling = warmed(m) + lamp(m, 3, level=level, word=0.6 * (1 - 0.8 * cool), color=mix(LAMP, COAL, cool), glow=mix(GLOW, COAL, cool))
    heads(m, r)


# ══ The song ══════════════════════════════════════════════════════════════════════════════
SCENES = [
    (0, nothing),
    # intro: a pad, then a lead in pairs
    (2.23, first_breath), (10, far_heart),
    # build A: the bass, and two half sentences
    (18, shallow), (26, in_front_of_you), (29, too_fast), (31.1, inside_your_head), (32.94, squeezed), (33.44, air),
    # drop 1: bass, no drums
    (34, first_air), (42, waltz),
    # breakdown and build B
    (50, hollow), (53, shivers), (57, tighter), (62, panting), (65, held),
    # drop 2
    (66, release), (70, rib_by_rib), (74, pumping), (77, stumbles), (78, skips), (79, from_outside),
    (82, two_lungs), (88, racing), (89, heart_stops), (90, release_again), (92, racing),
    # full stop
    (95, runs_down), (95.45, full_stop), (96.3, one_lamp),
    # drop 2 again
    (98, catches), (103, missed_again), (104, warm_ribs), (107, aside), (108, everything), (111, only_him), (111.84, last_opening), (112.86, cools),
    # act 3: the monologue
    (114, open_night), (118.4, acceptance), (147.25, last_sentence), (150.3, one_by_one), (160, one_light),
]


# ══ The LED screen ════════════════════════════════════════════════════════════════════════
SCREEN = True                                        # drawn in angst_screen.py: the same scenes, seen on the skin of this body


def with_screen(scene):
    def both(q, m, r):
        scene(q, m, r)
        if "screen" in r.want:
            angst_screen.draw(scene.__name__, q, m, r)
    return both


SCENES = [(bar, with_screen(scene)) for bar, scene in SCENES]
from . import angst_screen  # noqa: E402 - it draws with the tools of this file, so it comes last
