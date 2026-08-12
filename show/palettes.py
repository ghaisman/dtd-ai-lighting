"""
show.palettes — the room's colour agreement.

Four renderers paint the same room (ceiling LEDs, triangle, movers, lasers). If
each one picks "a nice colour" on its own the result reads as four unrelated
light shows sharing a ceiling. A palette is the single colour contract they all
resolve: the LED effects take a gradient from `anchors`, the triangle eases its
hue toward one of those anchors, the movers pick the nearest colour-WHEEL slot
(`mover_color` — the 120 W beams are single-die white, colour is a wheel, not
RGB mixing) and the lasers get a matched CH2/CH3 pair.

The Director names one palette in every ShowFrame; consumers look it up here, so
a palette change is one string and the whole room turns together.

Laser CH2 note (ZQ03251, see SHOW_ARCHITECTURE §0.1): 0-69 is the fixed-colour
bank — white, red, blue, pink, cyan, yellow, green, ~10 values each — and 95-109
is 2-segment mixing. Which two hardware colours a segment bank pairs is NOT in
the manual and is unverified on the bench, so single-colour palettes name a
fixed slot (guaranteed correct) and only the deliberately two-tone palettes use
the segment bank. Re-check the two-tone ones after the first laser_test.py run.
"""
from __future__ import annotations

from dataclasses import dataclass

# ── ZQ03251 CH2 fixed-colour bank (centre of each ~10-wide slot) ──────
LASER_WHITE = 5
LASER_RED = 15
LASER_BLUE = 25
LASER_PINK = 35
LASER_CYAN = 45
LASER_YELLOW = 55
LASER_GREEN = 65
# 2-segment mixing bank (95-109) — two colours alternating along the pattern.
LASER_2SEG_WARM = 98
LASER_2SEG_COOL = 104
# CH3 colour-flow speed: 0-9 static, 10-127 forward slow->fast. Everything here
# stays in the slow end; the fixture-level clamp catches anything wilder.
FLOW_STATIC = 0
FLOW_SLOW = 16


def _clip01(v: float) -> float:
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


@dataclass(frozen=True)
class Palette:
    name: str
    label: str
    anchors: tuple            # 3+ RGB tuples, LED gradient anchors (booth -> back)
    accent: tuple             # RGB for hits / flashes / drop slams
    mover_color: str          # key into cfg.MH_COLORS ("white" = 0 = open)
    laser_color: int          # ZQ03251 CH2 value (fixed bank or segment mode)
    laser_color_flow: int     # CH3 value to pair with it

    def led_gradient(self, t: float) -> tuple[int, int, int]:
        """t in 0..1 mapped across the anchors, piecewise-linear."""
        anchors = self.anchors
        n = len(anchors)
        if n == 0:
            return (0, 0, 0)
        if n == 1:
            r, g, b = anchors[0]
            return (int(r), int(g), int(b))
        pos = _clip01(t) * (n - 1)
        i = int(pos)
        if i > n - 2:
            i = n - 2
        f = pos - i
        a, b = anchors[i], anchors[i + 1]
        return (
            int(round(a[0] + (b[0] - a[0]) * f)),
            int(round(a[1] + (b[1] - a[1]) * f)),
            int(round(a[2] + (b[2] - a[2]) * f)),
        )


# ── The curated set ───────────────────────────────────────────────────
# Reference aesthetic: RUFUS DU SOL / Levity — warm, saturated, never garish.
# Anchors go dark-ish -> hot -> cool so a gradient across the 8 ceiling rows
# has somewhere to travel; accents are the bright end for hits.
_PALETTES = (
    Palette(
        name="dusk", label="Dusk",
        anchors=((255, 108, 24), (255, 58, 92), (108, 40, 178)),
        accent=(255, 196, 120),
        mover_color="orange",
        laser_color=LASER_2SEG_WARM, laser_color_flow=FLOW_SLOW,
    ),
    Palette(
        name="ocean", label="Ocean",
        anchors=((0, 128, 140), (0, 200, 220), (10, 40, 160)),
        accent=(140, 240, 255),
        mover_color="cyan",
        laser_color=LASER_2SEG_COOL, laser_color_flow=FLOW_SLOW,
    ),
    Palette(
        name="bloodmoon", label="Blood Moon",
        anchors=((150, 0, 12), (255, 32, 24), (255, 128, 20)),
        accent=(255, 180, 90),
        mover_color="red",
        laser_color=LASER_RED, laser_color_flow=FLOW_STATIC,
    ),
    Palette(
        name="ultra", label="Ultra",
        anchors=((120, 20, 200), (230, 40, 190), (40, 60, 235)),
        accent=(255, 120, 245),
        mover_color="magenta",
        laser_color=LASER_PINK, laser_color_flow=FLOW_STATIC,
    ),
    Palette(
        name="mono", label="Mono",
        anchors=((255, 255, 255), (150, 165, 185), (120, 190, 255)),
        accent=(255, 255, 255),
        mover_color="white",          # MH_COLORS["white"] = 0 = open (wave 2)
        laser_color=LASER_WHITE, laser_color_flow=FLOW_STATIC,
    ),
    Palette(
        name="jungle", label="Jungle",
        anchors=((10, 150, 40), (140, 235, 40), (0, 170, 150)),
        accent=(200, 255, 140),
        mover_color="green",
        laser_color=LASER_GREEN, laser_color_flow=FLOW_STATIC,
    ),
    # ── v3 additions (SONGBRAIN §5 / R4 rank 5) ───────────────────────
    # Five more palettes so the genre families (show/profiles.py) have a
    # voice of their own. Every mover_color below is a CALIBRATED booth-wheel
    # slot (cfg.MH_COLORS — 8 slots, no pink-distinct-from-magenta, no UV);
    # two-tone reads come from the LED anchors and odd/even splits, never the
    # wheel. MID_COLORS is still a guess table and the laser 2-SEG pairings
    # are UNVERIFIED-UNTIL-BENCH (which two hardware colours a segment bank
    # pairs is not in the manual) — flagged per-palette below; re-check after
    # the laser_test.py / dmx_calibrate bench sessions.
    Palette(
        # party_pop's sugar rush: hot pink into gold into near-white.
        name="candy", label="Candy",
        anchors=((255, 24, 128), (255, 168, 40), (255, 236, 214)),
        accent=(255, 214, 235),
        mover_color="magenta",       # calibrated slot; the wheel has no pink
        laser_color=LASER_PINK, laser_color_flow=FLOW_STATIC,
    ),
    Palette(
        # house_melodic's northern sky: teal through violet to a rose edge.
        name="aurora", label="Aurora",
        anchors=((0, 175, 150), (110, 60, 205), (235, 105, 150)),
        accent=(160, 255, 220),
        mover_color="cyan",
        # UNVERIFIED-UNTIL-BENCH: 2-seg bank pairing unknown on hardware —
        # if the bench shows a clashing pair, fall back to LASER_CYAN/static.
        laser_color=LASER_2SEG_COOL, laser_color_flow=FLOW_SLOW,
    ),
    Palette(
        # the RUFUS live look: deep amber and rose sinking into smoke.
        name="ember", label="Ember",
        anchors=((188, 62, 8), (235, 92, 84), (96, 58, 72)),
        accent=(255, 168, 96),
        mover_color="orange",
        # UNVERIFIED-UNTIL-BENCH: 2-seg warm pairing unknown on hardware —
        # if the bench shows a clashing pair, fall back to LASER_RED/static.
        laser_color=LASER_2SEG_WARM, laser_color_flow=FLOW_SLOW,
    ),
    Palette(
        # dubstep_bass acid: poisonous green with a magenta bite.
        name="toxic", label="Toxic",
        anchors=((70, 220, 16), (178, 255, 0), (196, 24, 178)),
        accent=(208, 255, 64),
        mover_color="green",
        laser_color=LASER_GREEN, laser_color_flow=FLOW_STATIC,
    ),
    Palette(
        # dubstep_bass cold: electric blue arcing to white.
        name="voltage", label="Voltage",
        anchors=((0, 56, 255), (72, 156, 255), (214, 238, 255)),
        accent=(240, 250, 255),
        mover_color="blue",
        laser_color=LASER_BLUE, laser_color_flow=FLOW_STATIC,
    ),
)

PALETTES: dict[str, Palette] = {p.name: p for p in _PALETTES}
PALETTE_ORDER: list[str] = [p.name for p in _PALETTES]

DEFAULT_PALETTE = PALETTE_ORDER[0]


def get(name: str) -> Palette:
    """Palette by name, falling back to the default rather than raising —
    a bad name must never take the show down mid-song."""
    return PALETTES.get(name, PALETTES[DEFAULT_PALETTE])


def next_palette(name: str) -> str:
    """Name of the palette after `name` in PALETTE_ORDER (wraps)."""
    try:
        i = PALETTE_ORDER.index(name)
    except ValueError:
        return DEFAULT_PALETTE
    return PALETTE_ORDER[(i + 1) % len(PALETTE_ORDER)]
