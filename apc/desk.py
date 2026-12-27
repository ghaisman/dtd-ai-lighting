"""The APC mini mk2 as an instrument for the desk (choreo/desk.py).

Everything goes out as {"type": "desk", "do": ...}, the same commands the dashboard sends, and
every lamp shows what the desk's state says, not what this module believes. `MAP` below is the
layout as it lies in front of you; `python -m apc.desk map apc/desk_map.svg` draws it for print.

Laid out for a hand that can't see. The bottom corners can be felt: BUILD in one, DARK in the
other, so that missing DARK never fires the drop. Above BUILD and DROP lie the strobes: hold,
add, let go. Left, front, right and back lie like the arrow keys. ONLY and the hits for triangle
and heads share their columns. Things for later (energy, designs, colours) are further away.

Lamps: dim = can be pressed, a little brighter = the show chose it, bright = you chose it,
white = being held. Only time moves: the beat, a build, a countdown, a blackout. An unlit pad does
nothing. SHIFT + DARK is the blackout and turns the whole grid red; DARK alone ends it. SHIFT
while letting go of BUILD lets go without the drop.

The scene buttons are a column of eight lamps, one for each bar: burning down to a drop we know
is coming, filling up while a build is held. While a fader moves they show its level.

Faders don't move by themselves, so one can disagree with the level it stands for (at the
start, or after a change on the dashboard). Then nothing happens until it is moved, and from
there the level goes the same way as the hand, faster or slower so that both arrive at the
end together: see `follow`. No jump, no dead stretch, and one stroke to an end sets it right.
"""
from __future__ import annotations

import logging
import math
import sys
import time
from dataclasses import dataclass

from choreo.colors import PALETTES
from choreo.desk import BUILD_BARS

from . import mapping as M
from .bridge import ApcBridge, ApcBridgeThread
from .leds import SYSEX_INTRO, LedSurface

log = logging.getLogger(__name__)

# The eight rows as you see them, the last one nearest to you. "." is a dark pad.
MAP = """
palette:blood  palette:ember  palette:dusk     palette:toxic     palette:aurora  palette:ocean      palette:voltage     palette:ultra
next           next           .                .                 room:forge      room:tide          room:orbit          room:duet
next           next           .                .                 ceiling:forge   ceiling:tide       ceiling:orbit       ceiling:duet
mood:calm      mood:groove    mood:peak        mood:auto         triangle:forge  triangle:tide      triangle:orbit      triangle:duet
.              hit:to_back    hit:out          .                 movers:forge    movers:tide        movers:orbit        movers:duet
hit:left       hit:to_front   hit:right        hit:flash         hit:flash       hit:white          hit:triangle        hit:heads
hold:strobe    hold:strobe    hold:strobe_fast hold:strobe_fast  hold:freeze     hold:only_ceiling  hold:only_triangle  hold:only_heads
hold:build     hold:build     drop             drop              hold:white      hold:white         hold:dark           hold:dark
"""
FADERS = ("ceiling", "triangle", "booth", "mid", "energy", "screen", None, None, "master")
TRACKS = ("ceiling", "triangle", "booth", "mid", "energy", "tap", "one", None)      # the buttons above the faders

# velocity in the device's own table, and what that looks like
RED, ORANGE, YELLOW, GREEN, TEAL = (5, "#ff0000"), (9, "#ff5400"), (13, "#ffff00"), (21, "#00ff00"), (33, "#00ff99")
SKY, BLUE, VIOLET, MAGENTA, WHITE = (37, "#00a9ff"), (45, "#0000ff"), (49, "#5400ff"), (53, "#ff00ff"), (3, "#ffffff")
COLOR = {"hold:build": ORANGE, "drop": RED, "hold:white": WHITE, "hold:dark": BLUE,
         "hold:strobe": YELLOW, "hold:strobe_fast": YELLOW, "hold:freeze": SKY, "hold": VIOLET,
         "hit:white": WHITE, "hit": GREEN, "next": MAGENTA,
         "mood:calm": BLUE, "mood:groove": YELLOW, "mood:peak": RED, "mood:auto": TEAL,
         "forge": ORANGE, "tide": SKY, "orbit": VIOLET, "duet": MAGENTA}
# how bright the note channels 0..6 are
STEPS = (0.1, 0.25, 0.5, 0.65, 0.75, 0.9, 1.0)
DIM, AUTO, FULL = 0.1, 0.35, 1.0

REPEAT_S = 0.1                # holds are repeated this often; the desk lets go after half a second without
FADER_S = 1 / 30
OWN_S = 0.4                   # the state may lag this far behind a level we sent
NEAR = 0.02                   # a fader this close to its level has it in hand
REACH = 4.0                   # a level moves at most this much faster than its fader
CENTRE = 0.04                 # half the stretch in the middle of the energy fader that means "as the music wants"
ECHO_S = 0.15
METER_S = 1.2
BURST = 32                    # messages in one round of lamps; the rest waits for the next


@dataclass(frozen=True)
class Pad:
    do: str                   # "hold", "hit", "drop", "next", "mood", "palette" or "design"
    value: object = None
    where: str = ""           # design: "room" or a surface
    color: tuple = WHITE      # (velocity, css); palettes: linear r, g, b
    twin: int = 0             # which of the pads with this meaning, counted from the left

    def css(self) -> str:
        if self.do != "palette":
            return self.color[1]
        return "#%02x%02x%02x" % tuple(int(255 * v ** (1 / 2.2)) for v in self.color)


def _pads() -> dict[int, Pad]:
    out: dict[int, Pad] = {}
    for y, line in enumerate(MAP.split("\n")[1:9]):
        row = line.split()
        for x, word in enumerate(row):
            if word == ".":
                continue
            do, _, value = word.partition(":")
            if do == "palette":
                p = PALETTES[value]
                rgb = (p.main + p.second) / 2 if value == "dusk" else p.main        # dusk's orange alone looks like ember's
                pad = Pad(do, value, color=tuple(float(v) for v in rgb))
            elif do in ("room", "ceiling", "triangle", "movers"):
                pad = Pad("design", value, do, COLOR[value])
            else:
                pad = Pad(do, None if value in ("", "auto") else value, color=COLOR.get(word) or COLOR[do], twin=row[:x].count(word))
            out[M.pad_note(7 - y, x)] = pad
    return out


PADS = _pads()


def follow(level: float, was: float, now: float) -> float:
    """Where a level goes when its fader moves from `was` to `now`. In hand, it is the fader.
    Otherwise it moves the same way, so that both reach the end together. Close to an end a short
    push would then be a jump (a fader left at zero, brushed while the level is full), so the
    level is never more than REACH times as fast; another stroke does the rest."""
    if abs(level - was) <= NEAR:
        return now
    room, way = (1 - level, 1 - was) if now > was else (level, was)
    return min(1.0, max(0.0, level + (now - was) * min(REACH, room / way if way > 0 else 0.0)))


def position(name: str, raw: int) -> float:
    """0..127 from the device as 0..1. The energy fader has a flat middle: nobody finds its centre in the dark."""
    x = raw / 127
    if name == "energy":
        side = x - 0.5
        x = 0.5 + math.copysign(max(0.0, abs(side) - CENTRE) / (0.5 - CENTRE) / 2, side)
    return x


class Lamps(LedSurface):
    """LedSurface plus true colours that are only sent when they change, and no bursts."""

    def __init__(self, port, led_hz: float = 20.0):
        super().__init__(port, led_hz)
        self._true: dict[int, tuple] = {}
        self.left = BURST

    def glow(self, note: int, color: int, level: float) -> None:
        self._true.pop(note, None)
        if level <= 0:
            return self.pad(note, 0, 0)
        self.pad(note, color, min(range(7), key=lambda c: abs(STEPS[c] - level)))

    def true(self, note: int, color, level: float) -> None:
        rgb = tuple(int(255 * v * level + 0.5) for v in color)
        if self._true.get(note) != rgb and self.left > 0:
            self.left -= 1
            self.rgb(note, note, *rgb)
            self._true[note] = rgb

    def _write(self, note, status, val):
        if self._shadow.get(note) != (status, val) and self.left > 0:
            self.left -= 1
            super()._write(note, status, val)

    def on_connect(self):
        self._port.send(list(SYSEX_INTRO))      # the device answers with where its faders are
        super().on_connect()

    def invalidate(self):
        super().invalidate()
        self._true.clear()

    def all_dark(self, notes):
        self.left = 1000
        super().all_dark([*notes, *range(M.TRACK_LO, M.TRACK_HI + 1), *range(M.SCENE_LO, M.SCENE_HI + 1)])


class DeskBridge(ApcBridge):
    """Hot plug, reading and the loop come from ApcBridge; what things mean is here."""

    def __init__(self, port_in, port_out, dispatch, state, cfg=None, clock=time.monotonic):
        super().__init__(port_in, port_out, dispatch, state, cfg, clock)
        self.leds = Lamps(port_out, 1 / self.leds._period)
        self.holding: dict[int, str] = {}           # pad -> what it holds
        self.at: dict[int, float] = {}              # fader -> where it is, once known
        self.waiting: dict[int, float] = {}         # fader -> where it went, not yet passed on
        self.passed: dict[int, float] = {}          # fader -> when we last did
        self.sent: dict[str, tuple[float, float]] = {}       # level -> (when, value) from us
        self.echo: dict[Pad, float] = {}            # one-shots just pressed -> until when they show it
        self.meter = (0.0, 0.0)                     # level to show, until when

    # ── talking to the desk ───────────────────────────────────────────
    def _do(self, do: str, value=None, on: bool = True) -> bool:
        try:
            r = self.dispatch_fn({"type": "desk", "do": do, "value": value, "on": on}) or {}
        except Exception:                           # noqa: BLE001 - a button must not stop the loop
            log.exception("APC: %s %r failed", do, value)
            return False
        if not r.get("ok"):
            self.last_refusal = str(r.get("error", ""))
            log.info("APC: %s %r refused (%s)", do, value, self.last_refusal)
        return bool(r.get("ok"))

    def _state(self) -> dict:
        try:
            st = self.state_fn() or {}
            return st if st.get("running") else {}
        except Exception:                           # noqa: BLE001
            log.debug("APC: no state", exc_info=True)
            return {}

    def view(self) -> dict:
        """For the old dashboard."""
        return {"midi_connected": self.midi_connected, "bank": 0, "held": [], "arm_pending": False, "shift": self.shift}

    # ── hands ─────────────────────────────────────────────────────────
    def _on_midi(self, m, now):
        if m and m[0] == 0xF0:
            if len(m) >= 17 and m[1] == 0x47 and m[4] == 0x61:       # where the faders are
                self.at.update({i: position(name, v) for i, (name, v) in enumerate(zip(FADERS, m[7:16]))})
            return
        super()._on_midi(m, now)

    def _press(self, note, now):
        st = self._state()
        self.leds.force_next()
        if M.is_track(note):
            return self._track(TRACKS[note - M.TRACK_LO], st)
        pad = PADS.get(note)
        if pad is None or not st:
            return
        if pad.value == "dark" and (self.shift or st.get("blackout")):
            self._do("blackout", on=not st.get("blackout"))
        elif st.get("blackout") or not st.get("on") and pad.do != "design":
            return                                  # these pads are dark: nothing they do would be seen
        elif pad.do == "hold":
            self.holding[note] = pad.value
            self._do("hold", pad.value)
        elif pad.do == "design":
            self._do("design", pad.value if pad.where == "room" else {pad.where: pad.value})
        elif pad.do in ("palette", "mood"):         # again = automatic
            self._do(pad.do, None if st.get(pad.do + "_pin") == pad.value else pad.value)
        elif self._do(pad.do, pad.value) and pad.do != "drop":
            self.echo[pad] = now + ECHO_S

    def _release(self, note, now):
        what = self.holding.pop(note, None)
        if what is None or what in self.holding.values():        # the other pad still holds it
            return
        self.leds.force_next()
        if what == "build" and self.shift:
            return                                  # no word is no drop: the desk lets go by itself
        self._do("hold", what, on=False)

    def _track(self, what, st):
        if what in ("tap", "one"):
            self._do(what)
        elif what == "energy" and st.get("on"):
            self._do("energy", 0.5)
            self.sent.pop("energy", None)
        elif what and st.get("on"):
            self._do("off", what, on=what not in st.get("off", ()))

    def _keepalive(self, now):
        if self.holding and now >= self._ka_next:
            self._ka_next = now + REPEAT_S
            for what in sorted(set(self.holding.values())):
                self._do("hold", what)

    def _release_all_held(self):
        self.holding.clear()                        # unplugged: silence, not a release, so a build is no drop

    def _drop(self, now):
        self.holding.clear()
        for x in (self.at, self.waiting, self.echo):
            x.clear()                               # they may be moved while unplugged
        super()._drop(now)

    # ── faders ────────────────────────────────────────────────────────
    def _fader(self, cc, val, now):
        i = cc - M.FADER_CC[0]
        if FADERS[i]:
            self.waiting[i] = position(FADERS[i], val)
            self.at.setdefault(i, self.waiting[i])  # first sign of it, unless the device told us

    def _flush_faders(self, now):
        for i in [i for i in self.waiting if now - self.passed.get(i, -1.0) >= FADER_S]:
            name, to, st = FADERS[i], self.waiting.pop(i), self._state()
            was, self.at[i] = self.at[i], to
            level = st.get("master") if name == "master" else st.get("levels", {}).get(name)
            if level is None:
                continue
            when, mine = self.sent.get(name, (-1.0, -1.0))
            if now - when < OWN_S or abs(mine - level) < 0.006:      # the state is late, or rounded
                level = mine
            new = follow(level, was, to)
            self.passed[i] = now
            if new != level and self._do(name, round(new, 4)):
                self.sent[name] = now, new
            self.meter = new, now + METER_S

    # ── lamps ─────────────────────────────────────────────────────────
    def render(self):
        st, now, leds = self._state(), self.clock(), self.leds
        leds.left = BURST
        self.echo = {p: t for p, t in self.echo.items() if t > now}
        for note, pad in PADS.items():
            level, color = self._pad(pad, st, now)
            if pad.do == "palette":
                leds.true(note, color, level)
            else:
                leds.glow(note, color[0], level)
        for note in range(M.PAD_LO, M.PAD_HI + 1):
            if note not in PADS:
                leds.glow(note, 0, 0)
        for i, what in enumerate(TRACKS):
            leds.button(M.TRACK_LO + i, self._button(what, st))
        n, flash = self._column(st, now)
        for i in range(8):                          # from the bottom
            leds.button(M.SCENE_HI - i, M.SINGLE_ON if i < n and not flash else M.SINGLE_OFF)

    def _pad(self, pad, st, now):
        """(how bright, colour) for one pad."""
        color, idle = pad.color, 0.25 if pad.value == "strobe_fast" else DIM
        if st.get("blackout"):
            if pad.value == "dark":
                return FULL, WHITE if now % 0.5 < 0.25 else RED
            return DIM, (1.0, 0.0, 0.0) if pad.do == "palette" else RED
        if pad.do == "design":
            parts = st.get("designs", {})
            mine = set(parts.values()) if pad.where == "room" else {parts.get(pad.where)}
            return (0 if not st else FULL if st.get("on") and mine == {pad.value} else DIM), color
        if pad.value == "dark" and self.shift and st:
            return FULL, RED
        if not st.get("on"):
            return 0, color
        beat = math.exp(-(st["beat"] % 1) / 0.3) if st["lock"] >= 0.5 else 0.0       # 1 on the beat, then fading
        held = pad.do == "hold" and pad.value in st["held"]
        if pad.value == "build" and (held or st["section"] == "build"):
            full = min(1.0, max(0.0, st["build"] * 2 - pad.twin))                    # the left pad fills first
            return (0.4 + 0.6 * full) * (0.5 + 0.5 * beat if held else 1.0), color
        if held or pad in self.echo:
            return FULL, WHITE
        if pad.do == "drop":
            soon = st["to_drop"]
            if st["since_drop"] < 1:
                return FULL, WHITE
            if soon is not None and soon <= 4:
                return (FULL if st["beat"] % 1 < 0.5 else 0), color                  # the last bar
            top = FULL if soon is not None and soon <= 32 else 0.75 if st["bar"] % 1 < 0.25 else 0.4
            return max(DIM, top * beat), color
        if pad.do in ("palette", "mood"):
            if st[pad.do + "_pin"] == pad.value:
                return FULL, color                  # also "automatic", when no energy is pinned
            return (AUTO if st["colors" if pad.do == "palette" else "mood"] == pad.value else DIM), color
        return idle, color

    def _button(self, what, st):
        if not st or not what or st.get("blackout"):
            return M.SINGLE_OFF
        locked = st.get("lock", 0) >= 0.5
        if what == "tap":                           # the beat as we hear it; blinking when we don't
            if locked:
                return M.SINGLE_ON if st["beat"] % 1 < 0.3 else M.SINGLE_OFF
            return M.SINGLE_ON if st.get("silent", True) else M.SINGLE_BLINK
        if what == "one":
            return M.SINGLE_ON if locked and st["bar"] % 1 < 0.25 else M.SINGLE_OFF
        if not st.get("on"):
            return M.SINGLE_OFF
        if what == "energy":                        # lit = there is something to undo
            return M.SINGLE_ON if st["levels"]["energy"] != 0.5 else M.SINGLE_OFF
        return M.SINGLE_BLINK if what in st["off"] else M.SINGLE_ON

    def _column(self, st, now):
        """(lamps from the bottom, off for a moment?)"""
        level, until = self.meter
        if now < until:
            return math.ceil(level * 8 - 0.01), False
        if not st.get("on") or st.get("blackout"):
            return 0, False
        if "build" in st["held"]:
            return 1 + int(st["build"] * BUILD_BARS), False
        soon = st["to_drop"]
        if soon is None or soon > 32:
            return 0, False
        return math.ceil(soon / 4), soon <= 4 and st["beat"] % 1 >= 0.5


class DeskThread(ApcBridgeThread):
    def __init__(self, dispatch, state, cfg=None, port_in=None, port_out=None, clock=time.monotonic):
        super().__init__(dispatch, state, cfg, port_in, port_out, clock)
        if self.bridge is not None:
            self.bridge = DeskBridge(self.bridge.i, self.bridge.o, dispatch, state, cfg, clock)


# ── the picture ───────────────────────────────────────────────────────
NAMES = {"hold:build": ("BUILD", "hold · let go = drop"), "drop": ("DROP", "now"), "hold:white": ("WHITE", "hold"), "hold:dark": ("DARK", "hold"),
         "hold:strobe": ("STROBE", "hold"), "hold:strobe_fast": ("FASTER", "hold"), "hold:freeze": ("FREEZE", "hold"),
         "hold:only_ceiling": ("ONLY", "ceiling"), "hold:only_triangle": ("ONLY", "triangle"), "hold:only_heads": ("ONLY", "heads"),
         "hit:to_back": ("▲ BACK", "wave"), "hit:to_front": ("▼ FRONT", "wave"), "hit:left": ("◀ LEFT", "hit"), "hit:right": ("RIGHT ▶", "hit"),
         "hit:out": ("◀ OUT ▶", "wave"), "hit:flash": ("FLASH", "hit"), "hit:white": ("WHITE", "hit"),
         "hit:triangle": ("TRIANGLE", "hit"), "hit:heads": ("HEADS", "hit"),
         "next": ("NEXT", "another look, now"), "mood:auto": ("AUTO", "energy"), "movers": "heads", "room": "whole room"}
ROW_NAMES = ("COLOURS", "", "", "ENERGY", "", "HITS", "HOLDS", "BIG ONES")
TRACK_NAMES = {"energy": ("NEUTRAL", "energy"), "tap": ("TAP", "tempo"), "one": ("ONE", "bar starts")}
NOTES = (("Colours and energy", "tap = keep it, tap again = automatic"),
         ("SHIFT + DARK", "blackout: the grid turns red. DARK ends it"),
         ("SHIFT + let go of BUILD", "no drop"),
         ("Dim · brighter · bright · white", "can be pressed · the show chose it · you chose it · held"),
         ("Lamps at the right", "one for each bar until a known drop, or of your build; the level while a fader moves"),
         ("Fader and level disagree?", "nothing jumps, and it still answers. A long push to either end makes them agree"))


def picture() -> str:
    """The controller as an SVG on white paper, A4 across."""
    p, gap, left, top = 92, 10, 150, 92
    step = p + gap
    out = []

    def text(x, y, s, size=15, color="#111", weight=400, anchor="middle"):
        out.append(f'<text x="{x:.0f}" y="{y:.0f}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{s}</text>')

    def rect(x, y, w, h, fill, line="#333", r=8, extra=""):
        out.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h:.0f}" rx="{r}" fill="{fill}" stroke="{line}" stroke-width="1.5" {extra}/>')

    def tint(css):                                  # toward white, so that ink and labels stay cheap and readable
        return "#%02x%02x%02x" % tuple(int(255 - (255 - int(css[i:i + 2], 16)) * 0.5) for i in (1, 3, 5))

    text(left, 44, "The desk on the APC mini mk2", 26, weight=700, anchor="start")
    text(left, 68, "Your side is at the bottom. Left and right are yours, facing the room.", 15, "#555", anchor="start")
    blocks: dict[str, list] = {}
    for y, line in enumerate(MAP.split("\n")[1:9]):
        text(left - 16, top + y * step + p / 2 + 5, ROW_NAMES[y], 13, "#555", 700, "end")
        for x, word in enumerate(line.split()):
            px, py = left + x * step, top + y * step
            pad = PADS.get(M.pad_note(7 - y, x))
            if pad is None:
                rect(px, py, p, p, "#fff", "#bbb", extra='stroke-dasharray="4 4"')
                continue
            blocks.setdefault(word, []).append((px, py))
    for word, at in blocks.items():                 # pads that mean the same share one label
        x0, y0 = (min(a[k] for a in at) for k in (0, 1))
        x1, y1 = (max(a[k] for a in at) + p for k in (0, 1))
        rect(x0, y0, x1 - x0, y1 - y0, tint(BY_WORD[word].css()))
        cuts = [f"M{a - gap / 2:.0f} {y} v{d}" for a in sorted({a[0] for a in at} - {x0}) for y, d in ((y0, 12), (y1, -12))]
        cuts += [f"M{x} {a - gap / 2:.0f} h{d}" for a in sorted({a[1] for a in at} - {y0}) for x, d in ((x0, 12), (x1, -12))]
        if cuts:                                    # where one pad ends and the next begins
            out.append(f'<path d="{" ".join(cuts)}" stroke="#333" stroke-width="1.5"/>')
        kind, _, value = word.partition(":")
        big, small = NAMES.get(word) or (value.upper(), {"palette": "", "mood": "energy"}.get(kind, NAMES.get(kind, kind)))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        text(cx, cy + (0 if small else 5), big, 24 if len(at) > 1 else 15, weight=700)
        if small:
            text(cx, cy + (24 if len(at) > 1 else 19), small, 13)
    sx, by = left + 8 * step + 14, top + 8 * step + 8
    for y in range(8):
        rect(sx, top + y * step + 30, 44, 32, "#e9f7e9", r=5)
        text(sx + 22, top + y * step + 51, f"{8 - y}", 14, "#555")
    text(sx + 22, top - 8, "BARS", 13, "#555", 700)
    text(left - 16, by + 22, "SWITCH", 13, "#555", 700, "end")
    for x, what in enumerate(TRACKS):
        cx = left + x * step + p / 2
        rect(cx - 41, by, 82, 40, "#e9f7e9" if what else "#fff", "#333" if what else "#bbb", 5, "" if what else 'stroke-dasharray="4 4"')
        if what:
            big, small = TRACK_NAMES.get(what, ("ON / OFF", {"booth": "booth heads", "mid": "middle heads"}.get(what, what)))
            text(cx, by + 17, big, 12, weight=700)
            text(cx, by + 33, small, 12)
    rect(sx - 6, by, 56, 40, "#ddd", r=5)
    text(sx + 22, by + 25, "SHIFT", 13, weight=700)
    fy = by + 58
    text(left - 16, fy + 50, "FADERS", 13, "#555", 700, "end")
    for x, what in enumerate(FADERS):
        cx = left + x * step + p / 2 if x < 8 else sx + 22
        rect(cx - 3, fy, 6, 92, "#ccc" if what else "#eee", "none", 3)
        if what:
            rect(cx - 19, fy + (38 if what == "energy" else 8), 38, 16, "#444", "none", 4)
            text(cx, fy + 112, {"booth": "BOOTH HEADS", "mid": "MIDDLE HEADS"}.get(what, what.upper()), 12, weight=700)
            if what == "energy":
                text(cx, fy + 128, "middle = the music's own", 11, "#555")
    ny = fy + 160
    for i, (a, b) in enumerate(NOTES):
        text(left, ny + i * 23, a, 14, weight=700, anchor="start")
        text(left + 250, ny + i * 23, b, 14, "#333", anchor="start")
    w, h = sx + 80, ny + len(NOTES) * 23 + 6
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Helvetica, Arial, sans-serif">'
            f'<rect width="{w}" height="{h}" fill="#fff"/>\n' + "\n".join(out) + "\n</svg>\n")


BY_WORD = {word: PADS[M.pad_note(7 - y, x)] for y, line in enumerate(MAP.split("\n")[1:9]) for x, word in enumerate(line.split()) if word != "."}


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "map":
        sys.exit("python -m apc.desk map out.svg")
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write(picture())
