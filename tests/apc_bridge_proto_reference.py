"""Prototype validating the APC mini mk2 bridge architecture + FakeMidiPort seam.

Proves, WITHOUT hardware:
  - the port abstraction (open/close/send/drain) has one impl for rtmidi and
    one fake, and the bridge never imports rtmidi directly;
  - pads/faders dispatch through ONE command sink (the same dict-shaped
    commands the WS loop already handles) -> no new authority path;
  - LED writes are diffed against a shadow so only changes hit the wire;
  - fader throttle mirrors MASTER_MIN_MS=100 with a release punch-through;
  - hot-plug: absent at boot, appears later, disappears mid-show.
"""
from __future__ import annotations
import time
from typing import Callable, Iterable, Optional, Protocol

# ── Protocol constants (Akai APC mini mk2 Communications Protocol v1.0) ──
PAD_LO, PAD_HI = 0x00, 0x3F              # 64 pads, 0x00 = BOTTOM-LEFT
TRACK_LO, TRACK_HI = 0x64, 0x6B          # 8 track buttons (below the grid)
SCENE_LO, SCENE_HI = 0x70, 0x77          # 8 scene buttons (right column)
SHIFT = 0x7A                             # no LED
FADER_CC = tuple(range(0x30, 0x39))      # 9 faders: 0x30..0x38

# RGB pad LED behaviour = MIDI channel (0-based on the wire)
CH_10, CH_25, CH_50, CH_65, CH_75, CH_90, CH_100 = 0, 1, 2, 3, 4, 5, 6
CH_PULSE_16, CH_PULSE_8, CH_PULSE_4, CH_PULSE_2 = 7, 8, 9, 10
CH_BLINK_24, CH_BLINK_16, CH_BLINK_8, CH_BLINK_4, CH_BLINK_2 = 11, 12, 13, 14, 15
# Single-colour UI buttons: always channel 0
SINGLE_OFF, SINGLE_ON, SINGLE_BLINK = 0x00, 0x01, 0x02

# Palette indices used by the busk map
C_OFF, C_WHITE, C_RED, C_AMBER, C_YELLOW = 0, 3, 5, 9, 13
C_GREEN, C_CYAN, C_BLUE, C_VIOLET, C_MAGENTA = 21, 37, 45, 49, 53
C_DIM_GREY = 1

def pad_note(row: int, col: int) -> int:
    """row 0 = BOTTOM row (RF's r1), col 0 = left. Canonical: note 0 bottom-left."""
    if not (0 <= row <= 7 and 0 <= col <= 7):
        raise ValueError(f"pad out of range: row={row} col={col}")
    return row * 8 + col

def note_pad(note: int) -> tuple[int, int]:
    return divmod(note, 8)          # (row_from_bottom, col_from_left)


# ── Port seam: the ONLY thing that differs between hardware and tests ────
class MidiPort(Protocol):
    def ports(self) -> list[str]: ...
    def open(self, name_substr: str) -> bool: ...
    def close(self) -> None: ...
    def is_open(self) -> bool: ...
    def send(self, msg: Iterable[int]) -> None: ...
    def drain(self) -> list[list[int]]: ...


class FakeMidiPort:
    """Test double. Feed inbound events with .inject(); assert on .sent."""
    def __init__(self, present: bool = True, name: str = "APC mini mk2 1"):
        self._present, self._name = present, name
        self._open = False
        self.sent: list[list[int]] = []
        self._inbox: list[list[int]] = []
        self.open_calls = 0

    # -- hot-plug simulation --
    def plug(self) -> None: self._present = True
    def unplug(self) -> None:
        self._present = False
        self._open = False          # WinMM: handle goes dead

    def ports(self) -> list[str]:
        return [self._name] if self._present else []

    def open(self, name_substr: str) -> bool:
        self.open_calls += 1
        if not self._present or name_substr.lower() not in self._name.lower():
            return False
        self._open = True
        return True

    def close(self) -> None: self._open = False
    def is_open(self) -> bool: return self._open

    def send(self, msg: Iterable[int]) -> None:
        if not self._open:
            raise OSError("port closed")
        self.sent.append(list(msg))

    def drain(self) -> list[list[int]]:
        out, self._inbox = self._inbox, []
        return out

    def inject(self, *msgs: list[int]) -> None:
        self._inbox.extend(msgs)


class RtMidiPort:
    """Real impl. Note: rtmidi is imported HERE and nowhere else."""
    def __init__(self, direction: str = "in"):
        import rtmidi
        self._rt = rtmidi.MidiIn() if direction == "in" else rtmidi.MidiOut()
        self._dir, self._open = direction, False
        if direction == "in":
            # SysEx must NOT be ignored: the device-inquiry reply arrives on it.
            self._rt.ignore_types(sysex=False, timing=True, active_sense=True)

    def ports(self) -> list[str]:
        # RtMidi WinMM calls midiInGetNumDevs() fresh every call -> hot-plug safe.
        return list(self._rt.get_ports())

    def open(self, name_substr: str) -> bool:
        for i, n in enumerate(self.ports()):
            if name_substr.lower() in n.lower():
                self._rt.open_port(i)
                self._open = True
                return True
        return False

    def close(self) -> None:
        try: self._rt.close_port()
        except Exception: pass
        self._open = False

    def is_open(self) -> bool: return self._open
    def send(self, msg): self._rt.send_message(list(msg))

    def drain(self) -> list[list[int]]:
        out = []
        while True:
            m = self._rt.get_message()
            if m is None: break
            out.append(m[0])
        return out


# ── LED writer: shadow-diffed, so only changes hit the wire ──────────────
class LedSurface:
    def __init__(self, port: MidiPort):
        self._port, self._shadow = port, {}

    def pad(self, note: int, colour: int, channel: int = CH_100) -> None:
        self._write(note, (0x90 | channel), colour)

    def button(self, note: int, value: int) -> None:
        self._write(note, 0x90, value)

    def _write(self, note: int, status: int, val: int) -> None:
        if self._shadow.get(note) == (status, val):
            return
        self._shadow[note] = (status, val)
        self._port.send([status, note, val])

    def invalidate(self) -> None:
        """After a reconnect the device is dark; forget the shadow so the next
        render repaints all 80 LEDs."""
        self._shadow.clear()


# ── The bridge ───────────────────────────────────────────────────────────
FADER_MIN_MS = 100          # == dashboard MASTER_MIN_MS

class ApcBridge:
    """Translates pads/faders -> command dicts; renders LEDs from show state.

    `sink` is the SAME dispatcher the WS loop calls. `state_fn` returns the
    published show/busk dict the dashboard reads. Neither is MIDI-aware.
    """
    def __init__(self, port_in: MidiPort, port_out: MidiPort,
                 sink: Callable[[dict], None],
                 state_fn: Callable[[], Optional[dict]],
                 clock: Callable[[], float] = time.monotonic,
                 name: str = "APC mini mk2"):
        self.i, self.o, self.sink, self.state_fn = port_in, port_out, sink, state_fn
        self.clock, self.name = clock, name
        self.leds = LedSurface(port_out)
        self.shift = False
        self.bank = 0
        self._connected = False
        self._next_probe = 0.0
        self._fader_last: dict[int, float] = {}
        self._fader_pend: dict[int, int] = {}

    # -- connection lifecycle (hot-plug) --
    def _probe(self) -> None:
        now = self.clock()
        if now < self._next_probe:
            return
        self._next_probe = now + 2.0            # 0.5 Hz rescan when absent
        if self.i.open(self.name) and self.o.open(self.name):
            self._connected = True
            self.leds.invalidate()              # repaint everything

    def _drop(self) -> None:
        self._connected = False
        self.i.close(); self.o.close()
        self.leds.invalidate()
        self._next_probe = self.clock() + 2.0

    def tick(self) -> None:
        if not self._connected:
            self._probe()
            if not self._connected:
                return
        try:
            for msg in self.i.drain():
                self._on_midi(msg)
            self._flush_faders()
            self.render()
        except OSError:
            self._drop()                        # unplugged mid-show

    # -- inbound --
    def _on_midi(self, m: list[int]) -> None:
        if len(m) < 3:
            return
        status, d1, d2 = m[0] & 0xF0, m[1], m[2]
        if status == 0xB0 and d1 in FADER_CC:
            self._fader(d1, d2); return
        down = (status == 0x90 and d2 > 0)
        up = (status == 0x80) or (status == 0x90 and d2 == 0)
        if d1 == SHIFT:
            self.shift = down; return
        if down: self._press(d1)
        elif up: self._release(d1)

    def _press(self, note: int) -> None:
        if SCENE_LO <= note <= SCENE_HI:
            self.bank = note - SCENE_LO
            return
        for c in self._commands(note, pressed=True):
            self.sink(c)

    def _release(self, note: int) -> None:
        for c in self._commands(note, pressed=False):
            self.sink(c)

    def _commands(self, note: int, pressed: bool) -> list[dict]:
        """The busk map. Returns WS-shaped command dicts -- never touches the
        Director itself, so there is exactly one authority path."""
        if PAD_LO <= note <= PAD_HI:
            row, col = note_pad(note)
            if row == 0:                                   # r1 FLASH: hold-only
                return [{"type": "momentary",
                         "name": ("strobe", "blinder", "gasp", "blackout",
                                  "sweep_l", "sweep_r", "canopy", "drop")[col],
                         "on": pressed}]
            if not pressed:
                return []                                  # rows 2-8 are TAP=latch
            if row == 5:                                   # r6 MOVER PRG
                return [{"type": "set_mover_override",
                         "scene": MOVER_PADS[col]}]
            if row == 4:                                   # r5 LASER CUE
                return [{"type": "set_laser_override", "cue": LASER_PADS[col]}]
            if row == 7:                                   # r8 DROP SEQ
                return [{"type": "manual_drop", "seq": col + 1}]
            return []
        if TRACK_LO <= note <= TRACK_HI and pressed:       # sys row
            return TRACK_CMDS[note - TRACK_LO]
        return []

    # -- faders: throttled, with release punch-through --
    def _fader(self, cc: int, val: int) -> None:
        self._fader_pend[cc] = val
        last = self._fader_last.get(cc, 0.0)
        if (self.clock() - last) * 1000.0 >= FADER_MIN_MS:
            self._emit_fader(cc)

    def _flush_faders(self) -> None:
        for cc in list(self._fader_pend):
            last = self._fader_last.get(cc, 0.0)
            if (self.clock() - last) * 1000.0 >= FADER_MIN_MS:
                self._emit_fader(cc)

    def _emit_fader(self, cc: int) -> None:
        val = self._fader_pend.pop(cc, None)
        if val is None:
            return
        self._fader_last[cc] = self.clock()
        if cc == 0x38:                                     # master fader
            self.sink({"type": "set_master", "v": round(val / 127.0, 4)})
        else:
            self.sink({"type": "set_dim", "surface": DIM_SURFACES[cc - 0x30],
                       "v": round(val / 127.0, 4)})

    # -- outbound LEDs, derived from published state only --
    def render(self) -> None:
        st = self.state_fn()
        if st is None:
            for n in range(PAD_LO, PAD_HI + 1):
                self.leds.pad(n, C_OFF)
            return
        active_mover = st.get("mover_active")
        wish_mover = st.get("mover_program")
        pinned = st.get("mover_override") is not None
        for col, name in enumerate(MOVER_PADS):
            n = pad_note(5, col)
            if name == active_mover:
                # latched override = blink; auto-chosen = solid
                self.leds.pad(n, C_AMBER,
                              CH_BLINK_8 if (pinned and name == wish_mover)
                              else CH_100)
            else:
                self.leds.pad(n, C_AMBER, CH_10)
        # sys row mirrors mode/arm
        self.leds.button(TRACK_LO, SINGLE_ON if st.get("mode") == "manual"
                         else SINGLE_OFF)
        self.leds.button(TRACK_LO + 1, SINGLE_BLINK if st.get("laser_armed")
                         else SINGLE_OFF)


MOVER_PADS = ("drift", "line_wave", "crossover", "phrase_fan",
              "center_bloom", "build_rise", "drop_slam", "breakdown_drift")
LASER_PADS = ("off", "ambient_lines", "sky_fan", "beat_step",
              "build_spin", "drop_burst", "breakdown_dots", None)
DIM_SURFACES = ("movers", "lasers", "ceiling", "triangle", "strobe_rate",
                "speed", "arc", "spare")
TRACK_CMDS = [
    [{"type": "toggle_dmx_mode"}], [{"type": "arm_lasers_toggle"}],
    [{"type": "tap_beat"}], [{"type": "cycle_audio_source"}],
    [{"type": "toggle_triangle"}], [{"type": "resume"}],
    [{"type": "relock"}], [{"type": "next_bank"}],
]


# ══════════════════════════ TESTS (no hardware) ══════════════════════════
def run_tests() -> None:
    fails = []
    def check(label, cond, extra=""):
        print(("  PASS  " if cond else "  FAIL  ") + label + (f"  {extra}" if extra and not cond else ""))
        if not cond: fails.append(label)

    # --- note math against the canonical diagram ---
    print("\n[1] pad note math (0x00 = bottom-left)")
    check("bottom-left  = 0x00", pad_note(0, 0) == 0x00)
    check("bottom-right = 0x07", pad_note(0, 7) == 0x07)
    check("top-left     = 0x38", pad_note(7, 0) == 0x38)
    check("top-right    = 0x3F", pad_note(7, 7) == 0x3F)
    check("0x1C -> row3 col4", note_pad(0x1C) == (3, 4), note_pad(0x1C))

    # --- boot with NO device present (hot-plug case 1) ---
    print("\n[2] device absent at boot")
    clock = [0.0]
    now = lambda: clock[0]
    cmds: list[dict] = []
    state = {"mode": "auto", "laser_armed": False, "mover_active": "line_wave",
             "mover_program": "line_wave", "mover_override": None}
    pi = FakeMidiPort(present=False); po = FakeMidiPort(present=False)
    br = ApcBridge(pi, po, cmds.append, lambda: state, clock=now)
    for _ in range(3):
        br.tick(); clock[0] += 1.0
    check("no crash, stays disconnected", not br._connected)
    check("no LED writes while absent", po.sent == [])
    check("probe is rate-limited (<=2 opens in 3s)", pi.open_calls <= 2,
          f"open_calls={pi.open_calls}")

    # --- plugged in later (hot-plug case 2) ---
    print("\n[3] plugged in mid-run -> auto-connect + full repaint")
    pi.plug(); po.plug()
    clock[0] += 3.0
    br.tick()
    check("connected", br._connected)
    check("LEDs painted on connect", len(po.sent) > 0, f"sent={len(po.sent)}")
    lit = [m for m in po.sent if m == [0x90 | CH_100, pad_note(5, 1), C_AMBER]]
    check("active mover line_wave solid 100% amber", len(lit) == 1, po.sent[:4])

    # --- shadow diffing ---
    print("\n[4] LED shadow diffing")
    before = len(po.sent)
    br.tick()
    check("unchanged state writes nothing", len(po.sent) == before,
          f"{len(po.sent)} vs {before}")
    state["mover_active"] = "crossover"
    br.tick()
    check("changed state writes only the deltas",
          0 < len(po.sent) - before <= 3, f"delta={len(po.sent)-before}")

    # --- pads dispatch as WS-shaped commands ---
    print("\n[5] pad -> command dispatch (single authority path)")
    cmds.clear()
    pi.inject([0x90, pad_note(5, 2), 127])            # mover pad "crossover"
    br.tick()
    check("mover pad emits set_mover_override",
          cmds == [{"type": "set_mover_override", "scene": "crossover"}], cmds)
    cmds.clear()
    pi.inject([0x90, pad_note(4, 3), 127])            # laser pad "beat_step"
    br.tick()
    check("laser pad emits set_laser_override",
          cmds == [{"type": "set_laser_override", "cue": "beat_step"}], cmds)
    cmds.clear()
    pi.inject([0x90, pad_note(7, 0), 127])            # drop seq 1
    br.tick()
    check("drop pad emits manual_drop seq=1",
          cmds == [{"type": "manual_drop", "seq": 1}], cmds)

    # --- momentary row: press AND release both fire ---
    print("\n[6] r1 momentary hold grammar")
    cmds.clear()
    pi.inject([0x90, pad_note(0, 0), 127]); br.tick()
    pi.inject([0x80, pad_note(0, 0), 0]);   br.tick()
    check("strobe on then off",
          cmds == [{"type": "momentary", "name": "strobe", "on": True},
                   {"type": "momentary", "name": "strobe", "on": False}], cmds)
    cmds.clear()
    pi.inject([0x90, pad_note(0, 3), 127]); br.tick()
    pi.inject([0x90, pad_note(0, 3), 0]);   br.tick()   # note-on vel 0 == off
    check("note-on vel 0 treated as release",
          cmds[-1] == {"type": "momentary", "name": "blackout", "on": False}, cmds)

    # --- taps do NOT fire on release ---
    print("\n[7] tap rows ignore note-off")
    cmds.clear()
    pi.inject([0x90, pad_note(5, 0), 127], [0x80, pad_note(5, 0), 0])
    br.tick()
    check("one command per tap, not two", len(cmds) == 1, cmds)

    # --- SHIFT tracked, emits nothing ---
    print("\n[8] SHIFT is a modifier, not a command")
    cmds.clear()
    pi.inject([0x90, SHIFT, 127]); br.tick()
    check("shift held", br.shift and cmds == [], cmds)
    pi.inject([0x80, SHIFT, 0]); br.tick()
    check("shift released", not br.shift)

    # --- scene buttons = bank select, no director call ---
    print("\n[9] scene column = page banks")
    cmds.clear()
    pi.inject([0x90, SCENE_LO + 3, 127]); br.tick()
    check("bank set, no command emitted", br.bank == 3 and cmds == [], cmds)

    # --- fader throttle == MASTER_MIN_MS ---
    print("\n[10] fader throttle (100 ms) + coalescing")
    cmds.clear()
    clock[0] += 1.0
    for v in range(0, 40):                       # a fast drag, 40 CC msgs
        pi.inject([0xB0, 0x38, v])
    br.tick()
    check("burst coalesces to 1 command", len(cmds) == 1, cmds)
    check("master normalised 0..1",
          cmds[0]["type"] == "set_master" and 0.0 <= cmds[0]["v"] <= 1.0, cmds)
    pi.inject([0xB0, 0x38, 127]); br.tick()
    check("second value held by throttle", len(cmds) == 1, cmds)
    clock[0] += 0.15                              # past 100 ms
    br.tick()
    check("final value flushed after throttle window", len(cmds) == 2, cmds)
    check("final value is the LAST one (127 -> 1.0)", cmds[-1]["v"] == 1.0, cmds)

    # --- unplug mid-show ---
    print("\n[11] unplug mid-show")
    cmds.clear()
    po.unplug(); pi.unplug()
    state["mover_active"] = "phrase_fan"          # force an LED write attempt
    br.tick()
    check("survives unplug, marks disconnected", not br._connected)
    check("no commands invented on unplug", cmds == [], cmds)
    clock[0] += 3.0
    pi.plug(); po.plug()
    br.tick()
    check("reconnects when replugged", br._connected)
    check("repaints after reconnect", len(po.sent) > 0)

    # --- no-director safety ---
    print("\n[12] director absent -> grid dark, no crash")
    br2 = ApcBridge(FakeMidiPort(), FakeMidiPort(), cmds.append,
                    lambda: None, clock=now)
    br2.tick()
    check("all 64 pads written dark", sum(1 for m in br2.o.sent
                                          if m[2] == C_OFF) == 64,
          sum(1 for m in br2.o.sent if m[2] == C_OFF))

    print("\n" + "="*58)
    print(f"RESULT: {'ALL PASS' if not fails else str(len(fails)) + ' FAILED: ' + ', '.join(fails)}")
    print("="*58)


if __name__ == "__main__":
    run_tests()
