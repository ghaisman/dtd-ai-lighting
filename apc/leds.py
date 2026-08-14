"""apc.leds — the LED surface: state grammar in, wire bytes out.

RE R5 is the spec:

  available = ch0 (10 %) row colour · AUTO-running = 0x96 solid ·
  latched override = 0x9D blink 1/8 · pending (<= 900 ms echo) = 0x9B blink
  1/24 · held momentary = 0x99 pulse 1/4 · unavailable = dark.

Three hardware facts shape this module, all from RE (the second and third from
the verified addendum):

  * **Shadow-diff every write.** An undiffed 30 Hz repaint of 80 LEDs is
    2400 messages/s down a WinMM pipe that also has to deliver pad presses;
    diffed, an idle surface costs about 12 bytes/s.
  * **A pad on a blink/pulse channel (>6) IGNORES RGB SysEx** until it is
    reset with Note-On velocity 0. The shadow therefore tracks the BEHAVIOUR
    CHANNEL of every pad, and any SysEx recolour emits the reset first.
  * **Session mode is forced on connect** (F0 47 7F 4F 62 00 01 00 F7): in
    Note or Drum mode the pad note mapping is a different instrument
    entirely, and the operator would be pressing the wrong holes.

The surface renders at 20 Hz (APC_LED_HZ) from the published state only —
never from bridge-local belief. Split-brain between the browser grid and the
hardware is RE risk 5, and the cure is that neither surface owns state.
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Tuple

from .mapping import (CH_10, CH_100, CH_BLINK_8, CH_BLINK_24, CH_PULSE_4,
                      C_OFF, LED_AUTO, LED_AVAIL, LED_DARK, LED_HELD,
                      LED_LATCH, LED_PENDING, SINGLE_OFF)

# RE R5's grammar -> (behaviour channel, "use the pad colour?").
GRAMMAR: Dict[str, Tuple[int, bool]] = {
    LED_DARK:    (CH_10, False),        # velocity 0 = off
    LED_AVAIL:   (CH_10, True),         # 10 % row colour
    LED_AUTO:    (CH_100, True),        # 0x96 solid
    LED_LATCH:   (CH_BLINK_8, True),    # 0x9D blink 1/8
    LED_PENDING: (CH_BLINK_24, True),   # 0x9B blink 1/24
    LED_HELD:    (CH_PULSE_4, True),    # 0x99 pulse 1/4
}

# Force Session mode — RE addendum. Note (0x01) and Drum (0x02) remap the pads.
SYSEX_SESSION_MODE = [0xF0, 0x47, 0x7F, 0x4F, 0x62, 0x00, 0x01, 0x00, 0xF7]
# Device inquiry / intro: only needed to elicit the 0x61 fader dump.
SYSEX_INTRO = [0xF0, 0x47, 0x7F, 0x4F, 0x60, 0x00, 0x04, 0x00, 0x00, 0x00,
               0x00, 0xF7]
SYSEX_RGB_HDR = [0xF0, 0x47, 0x7F, 0x4F, 0x24]
MAX_RGB_SPANS = 32                      # device buffer limit, both major libs


def wire(state: str, color: int) -> Tuple[int, int]:
    """(status, velocity) for a pad in a grammar state."""
    channel, use_color = GRAMMAR.get(state, GRAMMAR[LED_DARK])
    return (0x90 | channel), (int(color) if use_color else C_OFF)


class LedSurface:
    """Shadow-diffed writer over a six-method port.

    The shadow holds the LAST BYTES SENT per note, which is exactly what the
    device holds. invalidate() forgets it — after a reconnect the device is
    dark and every LED must be repainted, so a stale shadow would leave the
    grid black until the next state change.
    """

    def __init__(self, port, led_hz: float = 20.0) -> None:
        self._port = port
        self._shadow: Dict[int, Tuple[int, int]] = {}
        self._period = 1.0 / max(1.0, float(led_hz))
        self._next_render = 0.0

    # -- rate gate (20 Hz; the bridge itself ticks at 60) --
    def due(self, now: float) -> bool:
        return now >= self._next_render

    def mark_rendered(self, now: float) -> None:
        self._next_render = now + self._period

    def force_next(self) -> None:
        """Repaint on the very next tick (bank switch, reconnect)."""
        self._next_render = 0.0

    # -- primitives --
    def pad(self, note: int, color: int, channel: int = CH_100) -> None:
        self._write(note, 0x90 | (channel & 0x0F), color)

    def pad_state(self, note: int, state: str, color: int) -> None:
        status, vel = wire(state, color)
        self._write(note, status, vel)

    def button(self, note: int, value: int = SINGLE_OFF) -> None:
        # Single-colour buttons are always status 0x90; velocity is the state.
        self._write(note, 0x90, value)

    def channel_of(self, note: int) -> Optional[int]:
        """Behaviour channel currently held by a pad (None = never written)."""
        cur = self._shadow.get(note)
        return None if cur is None else (cur[0] & 0x0F)

    def _write(self, note: int, status: int, val: int) -> None:
        if self._shadow.get(note) == (status, val):
            return
        self._shadow[note] = (status, val)
        self._port.send([status, note, val])

    # -- RGB SysEx (RE addendum: inclusive run, 7-bit MSB/LSB split) --
    def rgb(self, pad_start: int, pad_end: int, r: int, g: int, b: int
            ) -> None:
        """Light an INCLUSIVE run of pads with a true 24-bit colour.

        Emits the blink-reset first for any pad in the run currently sitting
        on a behaviour channel > 6 — those pads ignore SysEx until reset with
        Note-On velocity 0 (verified, five sources).
        """
        for n in range(min(pad_start, pad_end), max(pad_start, pad_end) + 1):
            ch = self.channel_of(n)
            if ch is not None and ch > 6:
                self._write(n, 0x90, 0)          # blink reset BEFORE the SysEx
        payload: List[int] = []
        for v in (pad_start, pad_end):
            payload.append(int(v) & 0x7F)
        for v in (r, g, b):
            v = max(0, min(255, int(v)))
            payload.append((v >> 7) & 0x7F)      # 7-bit split, never >>8
            payload.append(v & 0x7F)
        msg = list(SYSEX_RGB_HDR)
        msg += [(len(payload) >> 7) & 0x7F, len(payload) & 0x7F]
        msg += payload
        msg.append(0xF7)
        self._port.send(msg)
        # The device now holds a solid colour on those pads; the shadow must
        # not claim to know the note-on bytes any more.
        for n in range(min(pad_start, pad_end), max(pad_start, pad_end) + 1):
            self._shadow.pop(n, None)

    # -- lifecycle --
    def on_connect(self) -> None:
        """Session mode + a forgotten shadow: the two things a freshly
        (re)connected device needs before any LED byte means anything."""
        self.invalidate()
        # An OSError here means the port died between open and first write:
        # the caller (ApcBridge._probe) treats that as a failed connect.
        self._port.send(list(SYSEX_SESSION_MODE))

    def invalidate(self) -> None:
        self._shadow.clear()
        self.force_next()

    def all_dark(self, notes: Iterable[int]) -> None:
        for n in notes:
            self._write(n, 0x90, C_OFF)

    @property
    def shadow(self) -> Dict[int, Tuple[int, int]]:
        return dict(self._shadow)
