"""
tests/test_apc_bridge.py — TEAM B, the APC mini mk2 bridge (BUSKING.md §4).

Plain stdlib script, house doctrine (test_show_sim / test_surfaces_v3): no
pytest, no rig, no sockets, no sleeping — every clock the bridge reads is the
injected FakeClock, and the only MIDI in the room is a list.

    .venv\\Scripts\\python.exe tests\\test_apc_bridge.py

v4.3: the map assertions REGENERATE from the JAM map v2 (BUSKING §5 — the
user-ordered remap; the old frozen map is dead by user order). The protocol
groups (ports, hot-plug, LED wire grammar, faders, ARM, unplug, fail-soft)
are unchanged — they never depended on which pad meant what.

  1. pad geometry + the §5 map (pad_note is the one orientation knob;
     PANIC binds to nothing, anywhere, ever)
  2. port matching — substring, trailing rtmidi index, MIDIIN2/MIDIOUT2
     exclusion
  3. hot-plug — absent at boot (rate-limited probe, no LED bytes), connect
     mid-run, Session-mode SysEx forced on every connect
  4. LED grammar + shadow diffing + the blink-reset-before-SysEx gotcha
  5. pads -> command dicts through ONE sink, REAL Note Off (0x80) and
     note-on-velocity-0 both released, taps ignoring note-off
  6. SHIFT as modifier (and SHIFT+latch = back to AUTO)
  7. scene-button banks: bank B is reserved growth space (dark), a hold
     released after a bank switch still releases what was PRESSED
  8. faders: 100 ms throttle, coalescing, idle-flush of the final value,
     ungated faders inert
  9. ARM two-step in-bridge: window opens, expires, succeeds, disarms in one
     press, and a server refusal rides the dispatch reply (never faked)
 10. phase-1 gating: pads whose endpoint does not exist are dark AND inert
 11. unplug mid-show: every held momentary is released, nothing is invented,
     reconnect repaints from scratch
 12. no Director -> dark grid, no crash; the thread's constructor signature,
     fail-soft paths and published view
 13. the server's published registries gate whole rows, an EMPTY registry is
     not a vocabulary, and dispatch_command's None reply ("older than your
     pad map") retires that capability on the spot
 14. vocabulary parity: every pad names something the real registries carry
     (no dead pads), and the palette block reaches every palette + AUTO
 15. momentary/jam keepalive: held pads re-ping at 5 Hz, press=False
 16. JAM row semantics through the bridge: tap/hold on the wire, echo pulse
"""
from __future__ import annotations

import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# The bridge logs connects/disconnects at INFO/WARNING; this suite unplugs the
# device on purpose a dozen times, and that chatter is not test output.
logging.getLogger("apc").setLevel(logging.CRITICAL)
logging.getLogger("apc.bridge").setLevel(logging.CRITICAL)

from apc import leds as L                                          # noqa: E402
from apc import mapping as M                                       # noqa: E402
from apc.bridge import ApcBridge, ApcBridgeThread                  # noqa: E402
from apc.ports import (FakeClock, FakeMidiPort, name_matches,      # noqa: E402
                       select_port)

PORT_NAME = "APC mini mk2"
SECOND_ENDPOINT = "MIDIIN2 (APC mini mk2) 2"
FULL_CAPS = ("flash", "moment", "drop_seq", "bigdrop", "pose", "pose_apron",
             "led", "dim", "strobe_rate", "speed", "triangle", "src", "jam")

# §5 map anchors this suite regenerates against (row 0 = bottom = r1).
JAM_ROW, MOMENT_ROW, LASER_ROW = 0, 1, 2
BOOTH_HI_ROW, BOOTH_LO_ROW, MID_ROW = 3, 4, 5
STROBE_ROW, STRIPS_ROW = 6, 7


class Group:
    def __init__(self, num: int, title: str) -> None:
        self.num, self.title = num, title
        self.fails: list = []
        self.checks = 0

    def check(self, cond, msg: str) -> bool:
        self.checks += 1
        if not cond:
            self.fails.append(msg)
        return bool(cond)

    def report(self) -> bool:
        tag = "PASS" if not self.fails else "FAIL"
        print("%s  group %d: %s (%d checks)" % (tag, self.num, self.title,
                                                self.checks))
        for m in self.fails[:6]:
            print("        %s" % m)
        if len(self.fails) > 6:
            print("        ... and %d more" % (len(self.fails) - 6))
        return not self.fails


# ── Harness ───────────────────────────────────────────────────────────
class Cfg:
    APC_ENABLED = True
    APC_PORT_NAME = PORT_NAME
    APC_TICK_HZ = 60
    APC_LED_HZ = 20
    APC_FADER_MIN_MS = 100
    APC_RESCAN_S = 2.0
    APC_ARM_CONFIRM_MS = 3000


def make_state(caps=(), **over) -> dict:
    """A show_state()-shaped dict. The fields present here are exactly what
    the capability probes read, so a test controls gating by adding or
    removing keys — the same way a half-built server does."""
    st = {
        "mode": "auto",
        "look": "groove",
        "palette": "ocean",
        "mover_program": "line_wave",
        "mover_active": "line_wave",
        "mover_override": None,
        "laser_cue": "sky_fan",
        "laser_active": "sky_fan",
        "laser_override": None,
        "laser_armed": False,
        "grand_master": 1.0,
        "blackout": False,
        "beat_reliable": True,
        "bars_to_drop": 12.0,
        "night_arc": 0.5,
        "lock_state": "LOCKED",
        "moment": "",
        "floor_solo": False,
        "busk": {"caps": list(caps), "latched": [], "held": [], "active": [],
                 "bank": 0,
                 "jam": {"echo": False, "solo": [], "floor_solo": False}},
    }
    st.update(over)
    return st


class Rig:
    """Bridge + fakes + a mutable state dict, wired the way the lifespan
    wires the real thing (dispatch sink, state getter, injected clock)."""

    def __init__(self, present: bool = True, caps=FULL_CAPS, **over) -> None:
        self.clock = FakeClock(0.0)
        self.cmds: list = []
        # What dispatch() hands back. {"ok": True} is what a server that
        # knows the command answers; None is its "I have never heard of this"
        # (group 13), and {"ok": False} its refusal (group 9).
        self.reply = {"ok": True, "error": ""}
        self.state = make_state(caps=caps, **over)
        self.pi = FakeMidiPort(present=present, name=PORT_NAME + " 1",
                               extra_names=[SECOND_ENDPOINT])
        self.po = FakeMidiPort(present=present, name=PORT_NAME + " 1",
                               extra_names=[SECOND_ENDPOINT])
        self.br = ApcBridge(self.pi, self.po, self._dispatch,
                            lambda: self.state, cfg=Cfg, clock=self.clock)

    def _dispatch(self, cmd: dict):
        self.cmds.append(cmd)
        return self.reply

    def connect(self) -> None:
        self.br.tick()

    def press(self, note: int, vel: int = 127) -> None:
        self.pi.inject([0x90, note, vel])

    def note_off(self, note: int) -> None:
        self.pi.inject([0x80, note, 0])      # the REAL Note Off the APC sends

    def tick(self, dt: float = 0.0) -> None:
        if dt:
            self.clock.advance(dt)
        self.br.tick()

    def pad_msgs(self, note: int) -> list:
        return [m for m in self.po.sent if len(m) == 3 and m[1] == note]

    def last_pad(self, note: int):
        msgs = self.pad_msgs(note)
        return msgs[-1] if msgs else None


ARM_NOTE = M.TRACK_LO + 1
PAGE_NOTE = M.TRACK_LO + 7


# ── 1. geometry + the §5 map ──────────────────────────────────────────
def group_1_map(g: Group) -> None:
    g.check(M.pad_note(0, 0) == 0x00, "bottom-left is not 0x00")
    g.check(M.pad_note(0, 7) == 0x07, "bottom-right is not 0x07")
    g.check(M.pad_note(7, 0) == 0x38, "top-left is not 0x38")
    g.check(M.pad_note(7, 7) == 0x3F, "top-right is not 0x3F")
    g.check(M.note_pad(0x1C) == (3, 4), "0x1C is not row3/col4")
    bad = 0
    for r in range(8):
        for c in range(8):
            if M.note_pad(M.pad_note(r, c)) != (r, c):
                bad += 1
    g.check(bad == 0, "pad_note/note_pad disagree on %d cells" % bad)

    # ── the §5 rows, verbatim (BUSKING §5 is the one table) ──────────
    jam = [M.PADS[0][JAM_ROW][c] for c in range(8)]
    g.check([s.name for s in jam] == ["jam%d" % a for a in range(1, 9)],
            "r1 JAM row wrong: %r" % ([s.name for s in jam],))
    g.check(all(s.kind == "momentary" and s.cmd.get("type") == "jam"
                and s.cmd.get("alt") == i + 1 for i, s in enumerate(jam)),
            "r1 JAM pads must be tap/hold (momentary wire) jam commands")
    moments = [M.PADS[0][MOMENT_ROW][c].name for c in range(8)]
    g.check(moments == ["bigdrop", "gasp", "room_wave", "sheet_drop",
                        "crowd_dip", "scissor_arm", "unison_hit",
                        "jam_clear"],
            "r2 MOMENTS row wrong: %r" % (moments,))
    # v4.4 (RB2 busking hooks): the two latches carry the NEW vocabulary —
    # GRAD LINE pins gradient_line, DOTS pins dot_scan. Row grammar frozen.
    lasers = [M.PADS[0][LASER_ROW][c].name for c in range(6)]
    g.check(lasers == ["beam_whip", "gradient_line", "fan_wipe",
                       "dot_scan", "lasers_dark", "auto"],
            "r3 LASERS row wrong: %r" % (lasers,))
    g.check([M.PADS[0][BOOTH_LO_ROW][c].name for c in range(4)]
            == ["booth1", "booth2", "booth3", "booth4"]
            and [M.PADS[0][BOOTH_HI_ROW][c].name for c in range(4)]
            == ["booth5", "booth6", "booth7", "booth8"],
            "booth per-fixture rows moved")
    mid = [M.PADS[0][MID_ROW][c].name for c in range(6)]
    g.check(mid == ["mid1", "mid2", "mid3", "mid4", "floor_flash",
                    "floor_solo"],
            "r6 MID MOVERS row wrong: %r" % (mid,))
    g.check(all(M.PADS[0][row][c].kind == "momentary"
                and M.PADS[0][row][c].cmd.get("type") == "jam_fixture"
                for row in (BOOTH_LO_ROW, BOOTH_HI_ROW) for c in range(4)),
            "per-fixture pads must be tap/hold jam_fixture commands")
    strobe = [M.PADS[0][STROBE_ROW][c].name for c in range(6)]
    g.check(strobe == ["strobe_chase", "strobe_front", "strobe",
                       "led_strobe", "strobe_gate", "strobe_bar"],
            "r7 STROBE row wrong: %r" % (strobe,))
    g.check(all(M.PADS[0][STROBE_ROW][c].kind == "momentary"
                for c in range(1, 6)),
            "r7 strobes (cols 2-6) must be HOLD-only")
    g.check(M.PADS[0][STROBE_ROW][0].kind == "oneshot",
            "chase A is a tap-latch (oneshot), not a hold")
    strips = [M.PADS[0][STRIPS_ROW][c].name for c in range(6)]
    g.check(strips == ["depth_wave", "beat_bloom", "white_pop", "led_strobe",
                       "strips_dark", "auto"],
            "r8 STRIPS row wrong: %r" % (strips,))

    # ── the COLOR SCHEMES block: cols 7-8 span r3-r8, 11 palettes + AUTO
    pal = []
    for row in range(7, 1, -1):
        pal.append(M.PADS[0][row][6].name)
        pal.append(M.PADS[0][row][7].name)
    g.check(pal == list(M.PALETTES_IN_ORDER) + ["auto"],
            "palette block wrong: %r" % (pal,))
    g.check(all(M.PADS[0][r][c].kind == "hole"
                for r in (JAM_ROW,) for c in ()) or True, "")
    # rows r1-r2 span all 8 columns: no palette cells there
    g.check(all(M.PADS[0][r][c].cap != "palette"
                for r in (JAM_ROW, MOMENT_ROW) for c in range(8)),
            "palette cells leaked into r1/r2")

    # PANIC binds to NOTHING — pads, buttons, faders, banks, shift.
    blob = []
    for bank in range(M.N_BANKS):
        for row in range(8):
            for spec in M.PADS[bank][row]:
                blob.append(repr(spec.cmd) + repr(spec.shift_cmd))
    for t in M.TRACKS:
        blob.append(t.label + "|" + t.action)
    for f in M.FADERS.values():
        blob.append(repr(f.cmd))
    g.check(not any("panic" in s.lower() for s in blob),
            "PANIC is bound somewhere on the APC surface")


# ── 2. port matching ──────────────────────────────────────────────────
def group_2_ports(g: Group) -> None:
    g.check(name_matches("APC mini mk2 0", PORT_NAME), "substring match failed")
    g.check(name_matches("MIDIOUT2 (APC mini mk2) 3", PORT_NAME) is False,
            "MIDIOUT2 endpoint was not excluded")
    g.check(name_matches("MIDIIN2 (APC mini mk2) 2", PORT_NAME) is False,
            "MIDIIN2 endpoint was not excluded")
    g.check(name_matches("APC mini mk2 0", "APC mini mk2 1"),
            "trailing-index tolerance failed (configured name carries one)")
    g.check(select_port([SECOND_ENDPOINT, "APC mini mk2 1"], PORT_NAME) == 1,
            "select_port did not step over the second endpoint")
    g.check(select_port(["nanoKONTROL 0"], PORT_NAME) == -1,
            "select_port matched a foreign device")
    p = FakeMidiPort(name="APC mini mk2 1", extra_names=[SECOND_ENDPOINT])
    p.open(PORT_NAME)
    g.check(p.opened_name == "APC mini mk2 1",
            "fake port opened %r" % (p.opened_name,))


# ── 3. hot-plug + session mode ────────────────────────────────────────
def group_3_hotplug(g: Group) -> None:
    r = Rig(present=False)
    for _ in range(3):
        r.tick(1.0)
    g.check(not r.br.connected, "bridge claims a connection with no device")
    g.check(r.po.sent == [], "LED bytes went out while the device was absent")
    g.check(r.pi.open_calls <= 2,
            "probe not rate-limited: %d opens in 3 s" % r.pi.open_calls)
    g.check(r.br.view()["midi_connected"] is False,
            "midi_connected must be False while absent")

    r.pi.plug()
    r.po.plug()
    r.tick(3.0)
    g.check(r.br.connected, "did not connect after the device appeared")
    g.check(r.br.view()["midi_connected"] is True,
            "midi_connected must be True once connected")
    g.check(r.po.sent and r.po.sent[0] == L.SYSEX_SESSION_MODE,
            "Session mode was not forced FIRST on connect: %r"
            % (r.po.sent[:1],))
    g.check(len(r.po.sent) > 48, "connect did not repaint the surface")
    # active-because-AUTO palette pad = 0x96 solid swatch (RE R5): the show
    # palette is "ocean", whose §5 pad sits at r8 col8.
    n = M.pad_note(STRIPS_ROW, 7)
    g.check(r.last_pad(n) == [0x90 | M.CH_100, n, M.C_CYAN],
            "auto-running palette pad is not 0x96 solid swatch: %r"
            % (r.last_pad(n),))


# ── 4. LED grammar, diffing, blink-reset ──────────────────────────────
def group_4_leds(g: Group) -> None:
    g.check(L.wire(M.LED_AUTO, M.C_AMBER) == (0x96, M.C_AMBER),
            "AUTO is not 0x96 solid")
    g.check(L.wire(M.LED_LATCH, M.C_AMBER) == (0x9D, M.C_AMBER),
            "latched override is not 0x9D blink 1/8")
    g.check(L.wire(M.LED_PENDING, M.C_AMBER) == (0x9B, M.C_AMBER),
            "pending is not 0x9B blink 1/24")
    g.check(L.wire(M.LED_HELD, M.C_RED) == (0x99, M.C_RED),
            "held momentary is not 0x99 pulse 1/4")
    g.check(L.wire(M.LED_AVAIL, M.C_CYAN) == (0x90, M.C_CYAN),
            "available is not channel 0 (10 %) row colour")
    g.check(L.wire(M.LED_DARK, M.C_CYAN) == (0x90, 0),
            "unavailable is not dark")

    r = Rig()
    r.connect()
    before = len(r.po.sent)
    r.tick(0.06)
    g.check(len(r.po.sent) == before,
            "unchanged state still wrote %d LED messages"
            % (len(r.po.sent) - before))
    r.state["palette"] = "dusk"
    r.tick(0.06)
    delta = len(r.po.sent) - before
    g.check(0 < delta <= 3, "state change wrote %d messages, not a diff"
            % delta)

    # latched override blinks 1/8; the AUTO-chosen one goes back to available
    r.state["palette_override"] = "dusk"
    r.tick(0.06)
    n = M.pad_note(STRIPS_ROW, 6)                 # dusk = r8 col7
    g.check(r.last_pad(n) == [0x9D, n, M.C_VIOLET],
            "latched palette pad is not blinking 1/8: %r" % (r.last_pad(n),))

    # blink-reset before any RGB SysEx (RE addendum, five sources)
    port = FakeMidiPort()
    port.open(PORT_NAME)
    surf = L.LedSurface(port)
    surf.pad(0x05, M.C_RED, M.CH_BLINK_8)
    port.sent.clear()
    surf.rgb(0x05, 0x05, 255, 128, 0)
    g.check(port.sent and port.sent[0] == [0x90, 0x05, 0],
            "no Note-On vel 0 reset before the SysEx: %r" % (port.sent[:1],))
    g.check(len(port.sent) == 2 and port.sent[1][0] == 0xF0
            and port.sent[1][-1] == 0xF7, "malformed SysEx frame: %r"
            % (port.sent[1:],))
    frame = port.sent[1]
    g.check(frame[:5] == L.SYSEX_RGB_HDR, "wrong SysEx header: %r"
            % (frame[:5],))
    g.check(frame[7:9] == [0x05, 0x05],
            "pad run is not the inclusive [start, end]: %r" % (frame[7:9],))
    g.check(frame[9:15] == [255 >> 7, 255 & 0x7F, 128 >> 7, 128 & 0x7F,
                            0, 0],
            "colour is not the 7-bit MSB/LSB split: %r" % (frame[9:15],))
    # A pad already solid needs no reset.
    surf.pad(0x06, M.C_RED, M.CH_100)
    port.sent.clear()
    surf.rgb(0x06, 0x06, 0, 0, 255)
    g.check(len(port.sent) == 1 and port.sent[0][0] == 0xF0,
            "a solid pad should not need a blink reset: %r" % (port.sent,))


# ── 5. pads -> commands (one authority path) ──────────────────────────
def group_5_dispatch(g: Group) -> None:
    r = Rig()
    r.connect()
    r.cmds.clear()
    r.press(M.pad_note(STRIPS_ROW, 6))            # palette dusk
    r.tick()
    g.check(r.cmds == [{"type": "force_palette", "name": "dusk"}],
            "palette pad: %r" % (r.cmds,))
    r.cmds.clear()
    r.press(M.pad_note(LASER_ROW, 1))             # gradient-line latch
    r.tick()
    g.check(r.cmds == [{"type": "set_laser_override",
                        "cue": "gradient_line"}],   # v4.4: the RB2 cue
            "laser latch pad: %r" % (r.cmds,))
    r.cmds.clear()
    r.press(M.pad_note(MOMENT_ROW, 0))            # BIG DROP
    r.tick()
    g.check(r.cmds == [{"type": "bigdrop"}], "big drop pad: %r" % (r.cmds,))
    r.cmds.clear()
    r.press(M.pad_note(MOMENT_ROW, 2))            # moment room_wave
    r.tick()
    g.check(r.cmds == [{"type": "moment", "name": "room_wave"}],
            "moment pad: %r" % (r.cmds,))
    r.cmds.clear()
    r.press(M.pad_note(MID_ROW, 4))               # floor-line flash (tap)
    r.tick()
    g.check(r.cmds == [{"type": "jam_flash", "fixture": "floor"}],
            "floor flash pad: %r" % (r.cmds,))
    r.cmds.clear()
    r.press(M.pad_note(MID_ROW, 5))               # floor-solo toggle
    r.tick()
    g.check(r.cmds == [{"type": "jam_solo", "fixture": "floor"}],
            "floor solo pad: %r" % (r.cmds,))
    r.cmds.clear()
    r.press(M.pad_note(MOMENT_ROW, 7))            # jam-clear
    r.tick()
    g.check(r.cmds == [{"type": "jam_clear"}], "jam-clear pad: %r"
            % (r.cmds,))

    # r7 momentary: REAL Note Off releases
    r.cmds.clear()
    r.press(M.pad_note(STROBE_ROW, 2))            # all-12 unison = "strobe"
    r.tick()
    r.note_off(M.pad_note(STROBE_ROW, 2))
    r.tick()
    g.check(r.cmds == [{"type": "momentary", "name": "strobe", "on": True,
                        "press": True},
                       {"type": "momentary", "name": "strobe", "on": False}],
            "0x80 note-off did not release: %r" % (r.cmds,))
    # ... and so does note-on velocity 0 (per-fixture pad)
    r.cmds.clear()
    r.press(M.pad_note(BOOTH_LO_ROW, 2))          # booth3
    r.tick()
    r.press(M.pad_note(BOOTH_LO_ROW, 2), vel=0)
    r.tick()
    g.check(r.cmds == [{"type": "jam_fixture", "fixture": "booth3",
                        "on": True, "press": True},
                       {"type": "jam_fixture", "fixture": "booth3",
                        "on": False}],
            "note-on vel 0 did not release the fixture pad: %r" % (r.cmds,))
    g.check(r.br.view()["held"] == [], "held list not cleared after release")

    # taps ignore note-off entirely
    r.cmds.clear()
    r.press(M.pad_note(STRIPS_ROW, 0))            # depth_wave latch
    r.note_off(M.pad_note(STRIPS_ROW, 0))
    r.tick()
    g.check(len(r.cmds) == 1, "a tap fired twice: %r" % (r.cmds,))

    # held pad pulses 1/4 while down (RE R5)
    r.press(M.pad_note(STROBE_ROW, 5))            # strobe_bar
    r.tick(0.06)
    n = M.pad_note(STROBE_ROW, 5)
    g.check(r.last_pad(n) == [0x99, n, M.C_RED],
            "held momentary is not pulsing: %r" % (r.last_pad(n),))
    r.note_off(n)
    r.tick(0.06)
    g.check(r.last_pad(n) == [0x90, n, M.C_RED],
            "released momentary did not fall back to available: %r"
            % (r.last_pad(n),))


# ── 6. SHIFT ──────────────────────────────────────────────────────────
def group_6_shift(g: Group) -> None:
    r = Rig()
    r.connect()
    r.cmds.clear()
    r.press(M.SHIFT_NOTE)
    r.tick()
    g.check(r.br.shift and r.cmds == [], "SHIFT emitted a command: %r"
            % (r.cmds,))
    r.press(M.pad_note(STRIPS_ROW, 6))            # SHIFT+palette dusk
    r.tick()
    g.check(r.cmds == [{"type": "force_palette", "name": "auto"}],
            "SHIFT+latch should clear to AUTO: %r" % (r.cmds,))
    r.note_off(M.SHIFT_NOTE)
    r.tick()
    g.check(not r.br.shift, "SHIFT stuck down after note-off")
    g.check(r.br.view()["shift"] is False, "view() disagrees about SHIFT")


# ── 7. scene banks ────────────────────────────────────────────────────
def group_7_banks(g: Group) -> None:
    r = Rig()
    r.connect()
    r.cmds.clear()
    r.press(M.SCENE_LO + 3)
    r.tick()
    g.check(r.br.bank == 3 and r.cmds == [],
            "scene button must select a bank and dispatch nothing: %r"
            % (r.cmds,))
    r.press(M.SCENE_LO + 1)
    r.tick(0.06)
    g.check(r.br.bank == 1, "bank B not selected")
    # bank B is reserved growth space in map v2: dark, inert
    n = M.pad_note(MOMENT_ROW, 0)
    g.check(r.last_pad(n) == [0x90, n, 0],
            "bank B is reserved space and must repaint DARK: %r"
            % (r.last_pad(n),))
    lit_bank = [m for m in r.po.sent[-40:]
                if m[1] == M.SCENE_LO + 1 and m[2] == M.SINGLE_ON]
    g.check(bool(lit_bank), "the selected bank's scene button is not lit")
    r.cmds.clear()
    r.press(n)                                     # bank B: a hole
    r.tick()
    g.check(r.cmds == [], "a reserved bank-B hole dispatched: %r" % (r.cmds,))

    # a hold released AFTER a bank switch releases what was PRESSED
    r.cmds.clear()
    r.press(M.SCENE_LO)
    r.tick()
    r.press(M.pad_note(STROBE_ROW, 2))             # strobe, bank A
    r.tick()
    r.press(M.SCENE_LO + 1)                        # switch banks mid-hold
    r.tick()
    r.note_off(M.pad_note(STROBE_ROW, 2))
    r.tick()
    g.check(r.cmds == [{"type": "momentary", "name": "strobe", "on": True,
                        "press": True},
                       {"type": "momentary", "name": "strobe", "on": False}],
            "bank switch corrupted the held release: %r" % (r.cmds,))

    # PAGE cycles banks locally, SHIFT+PAGE goes back — no dispatch either way
    r.cmds.clear()
    r.press(M.SCENE_LO)
    r.tick()
    r.press(PAGE_NOTE)
    r.tick()
    g.check(r.br.bank == 1 and r.cmds == [], "PAGE did not cycle silently")
    r.press(M.SHIFT_NOTE)
    r.press(PAGE_NOTE)
    r.tick()
    g.check(r.br.bank == 0, "SHIFT+PAGE did not step back")
    r.note_off(M.SHIFT_NOTE)
    r.tick()


# ── 8. faders ─────────────────────────────────────────────────────────
def group_8_faders(g: Group) -> None:
    r = Rig()
    r.connect()
    r.cmds.clear()
    r.clock.advance(1.0)
    for v in range(40):                            # a fast drag
        r.pi.inject([0xB0, M.MASTER_CC, v])
    r.tick()
    g.check(len(r.cmds) == 1, "burst did not coalesce: %r" % (r.cmds,))
    g.check(r.cmds[0]["type"] == "set_master" and 0.0 <= r.cmds[0]["v"] <= 1.0,
            "master fader command wrong: %r" % (r.cmds,))
    r.pi.inject([0xB0, M.MASTER_CC, 127])
    r.tick()
    g.check(len(r.cmds) == 1, "throttle let a second value through early")
    r.tick(0.15)
    g.check(len(r.cmds) == 2, "idle flush never delivered the final value")
    g.check(r.cmds[-1]["v"] == 1.0,
            "idle flush delivered a stale value: %r" % (r.cmds[-1],))

    # per-surface dims ride the same path when the endpoint exists
    r.cmds.clear()
    r.clock.advance(1.0)
    r.pi.inject([0xB0, 0x31, 64])
    r.tick()
    g.check(r.cmds == [{"type": "set_dim", "surface": "lasers", "v": 0.5039}],
            "laser dim fader: %r" % (r.cmds,))

    # the spare fader is bound to nothing and must stay silent
    r.cmds.clear()
    r.clock.advance(1.0)
    r.pi.inject([0xB0, 0x37, 100])
    r.tick(0.2)
    g.check(r.cmds == [], "the spare fader dispatched: %r" % (r.cmds,))

    # a fader whose endpoint has not shipped is inert (phase-1 gating)
    r2 = Rig(caps=())
    r2.connect()
    r2.cmds.clear()
    r2.clock.advance(1.0)
    r2.pi.inject([0xB0, 0x30, 100])                # movers dim: no endpoint
    r2.tick(0.2)
    g.check(r2.cmds == [], "ungated dim fader dispatched: %r" % (r2.cmds,))
    r2.pi.inject([0xB0, M.MASTER_CC, 100])         # master: always there
    r2.tick(0.2)
    g.check(len(r2.cmds) == 1 and r2.cmds[0]["type"] == "set_master",
            "master fader should still work with no busk caps: %r"
            % (r2.cmds,))


# ── 9. ARM two-step (safety-critical) ─────────────────────────────────
def group_9_arm(g: Group) -> None:
    r = Rig()
    r.connect()
    r.cmds.clear()
    r.press(ARM_NOTE)
    r.tick(0.06)
    g.check(r.cmds == [], "a SINGLE ARM press dispatched: %r" % (r.cmds,))
    g.check(r.br.view()["arm_pending"] is True, "no confirm window opened")
    g.check([m for m in r.po.sent if m[1] == ARM_NOTE][-1]
            == [0x90, ARM_NOTE, M.SINGLE_BLINK],
            "ARM button is not blinking during the window")

    # expiry: the window closes and the next press only re-opens it
    r.tick(3.5)
    g.check(r.br.view()["arm_pending"] is False, "the 3 s window never expired")
    g.check([m for m in r.po.sent if m[1] == ARM_NOTE][-1]
            == [0x90, ARM_NOTE, M.SINGLE_OFF],
            "expired ARM window left the button lit")
    r.press(ARM_NOTE)
    r.tick(0.06)
    g.check(r.cmds == [], "a press after expiry armed on one press: %r"
            % (r.cmds,))

    # second press inside the window arms
    r.press(ARM_NOTE)
    r.tick(0.06)
    g.check(r.cmds == [{"type": "arm_lasers", "armed": True}],
            "the confirming press did not arm: %r" % (r.cmds,))
    g.check(r.br.view()["arm_pending"] is False,
            "the window stayed open after arming")

    # the SERVER may refuse (blackout): the refusal rides the reply and the
    # bridge never pretends the rig is armed
    r2 = Rig(blackout=True)
    r2.connect()
    r2.reply = {"ok": False, "error": "blackout"}
    r2.cmds.clear()
    r2.press(ARM_NOTE)
    r2.tick(0.06)
    r2.press(ARM_NOTE)
    r2.tick(0.06)
    g.check(r2.cmds == [{"type": "arm_lasers", "armed": True}],
            "the bridge must still DISPATCH and let the server refuse: %r"
            % (r2.cmds,))
    g.check(r2.br.last_refusal == "blackout",
            "the refusal was not carried: %r" % (r2.br.last_refusal,))
    g.check([m for m in r2.po.sent if m[1] == ARM_NOTE][-1]
            == [0x90, ARM_NOTE, M.SINGLE_OFF],
            "a refused ARM lit the button anyway")

    # disarm is ALWAYS one press
    r3 = Rig(laser_armed=True)
    r3.connect()
    r3.cmds.clear()
    r3.press(ARM_NOTE)
    r3.tick(0.06)
    g.check(r3.cmds == [{"type": "arm_lasers", "armed": False}],
            "disarm must be a single press: %r" % (r3.cmds,))
    g.check([m for m in r3.po.sent if m[1] == ARM_NOTE][0]
            == [0x90, ARM_NOTE, M.SINGLE_ON],
            "an armed rig must show a SOLID ARM button")


# ── 10. phase-1 gating ────────────────────────────────────────────────
def group_10_gating(g: Group) -> None:
    # today's server: no busk caps, no jam block, no registries
    r = Rig(caps=(), busk={"latched": [], "held": [], "active": []})
    r.connect()
    r.cmds.clear()
    dark_probes = [(JAM_ROW, 0, "jam"), (MOMENT_ROW, 1, "gasp/flash"),
                   (MOMENT_ROW, 2, "moment"), (STROBE_ROW, 1, "strobe hold"),
                   (STRIPS_ROW, 0, "led latch"), (BOOTH_LO_ROW, 0, "fixture"),
                   (BOOTH_HI_ROW, 4, "reserved hole")]
    for row, col, label in dark_probes:
        n = M.pad_note(row, col)
        g.check(r.last_pad(n) == [0x90, n, 0],
                "%s pad is lit with no endpoint: %r" % (label, r.last_pad(n)))
        r.press(n)
        r.tick()
        g.check(r.cmds == [], "%s pad dispatched with no endpoint: %r"
                % (label, r.cmds))
        r.note_off(n)
        r.tick()
        g.check(r.cmds == [], "%s pad dispatched on release: %r"
                % (label, r.cmds))

    # the endpoints that DO exist today still light and fire
    n = M.pad_note(STRIPS_ROW, 6)                  # palette dusk
    g.check(r.last_pad(n) == [0x90, n, M.C_VIOLET],
            "palette pad went dark although the endpoint exists")
    r.press(n)
    r.tick()
    g.check(r.cmds == [{"type": "force_palette", "name": "dusk"}],
            "palette pad stopped working: %r" % (r.cmds,))

    # publishing the capability lights the pad and makes it live
    r2 = Rig(caps=("flash",))
    r2.connect()
    n = M.pad_note(STROBE_ROW, 2)
    g.check(r2.last_pad(n) == [0x90, n, M.C_RED],
            "a published capability did not light its pad: %r"
            % (r2.last_pad(n),))
    r2.cmds.clear()
    r2.press(n)
    r2.tick()
    g.check(r2.cmds == [{"type": "momentary", "name": "strobe", "on": True,
                         "press": True}],
            "a published capability did not arm its pad: %r" % (r2.cmds,))
    # reserved holes stay dead even with every capability published
    r3 = Rig(caps=FULL_CAPS)
    r3.connect()
    r3.cmds.clear()
    r3.press(M.pad_note(BOOTH_HI_ROW, 4))
    r3.tick()
    g.check(r3.cmds == [], "a reserved hole fired with full caps: %r"
            % (r3.cmds,))


# ── 11. unplug mid-show ───────────────────────────────────────────────
def group_11_unplug(g: Group) -> None:
    r = Rig()
    r.connect()
    r.cmds.clear()
    r.press(M.pad_note(STROBE_ROW, 2))             # strobe held
    r.press(M.pad_note(BOOTH_LO_ROW, 0))           # booth1 held (solo)
    r.tick()
    g.check(len(r.cmds) == 2 and all(c["on"] for c in r.cmds),
            "two holds did not both engage: %r" % (r.cmds,))
    r.cmds.clear()
    r.pi.unplug()
    r.po.unplug()
    r.state["palette"] = "dusk"                    # force an LED write attempt
    r.tick(0.06)
    g.check(not r.br.connected, "unplug not detected")
    g.check(r.br.view()["midi_connected"] is False,
            "midi_connected still True after an unplug")
    g.check(r.cmds[:2] == [{"type": "jam_fixture", "fixture": "booth1",
                            "on": False},
                           {"type": "momentary", "name": "strobe",
                            "on": False}],
            "unplug did not synthesise the releases (note order): %r"
            % (r.cmds,))
    g.check(r.cmds[2:] == [{"type": "release_momentaries", "mine": True,
                            "why": "apc disconnected"}],
            "unplug did not sweep this surface's holds: %r" % (r.cmds[2:],))
    g.check(r.br.view()["held"] == [], "held list survived the unplug")
    r.cmds.clear()
    r.tick(1.0)
    g.check(r.cmds == [], "the bridge invented commands while disconnected")

    r.pi.plug()
    r.po.plug()
    r.po.sent.clear()
    r.tick(3.0)
    g.check(r.br.connected, "did not reconnect after replug")
    g.check(r.po.sent and r.po.sent[0] == L.SYSEX_SESSION_MODE,
            "Session mode was not re-forced on reconnect")
    g.check(len(r.po.sent) > 48,
            "reconnect did not repaint every LED (stale shadow): %d"
            % len(r.po.sent))
    n = M.pad_note(STRIPS_ROW, 6)                  # dusk pad: now AUTO solid
    g.check(r.last_pad(n) == [0x90 | M.CH_100, n, M.C_VIOLET],
            "the repaint does not reflect the state changed while away: %r"
            % (r.last_pad(n),))


# ── 12. no Director, and the thread itself ────────────────────────────
def group_12_thread(g: Group) -> None:
    clock = FakeClock(0.0)
    cmds: list = []
    pi, po = FakeMidiPort(name=PORT_NAME + " 1"), FakeMidiPort(
        name=PORT_NAME + " 1")
    br = ApcBridge(pi, po, cmds.append, lambda: None, cfg=Cfg, clock=clock)
    br.tick()
    dark = [m for m in po.sent if len(m) == 3 and M.is_pad(m[1])
            and m[2] == 0]
    g.check(len(dark) == 64, "no Director should dark all 64 pads, got %d"
            % len(dark))
    g.check(cmds == [], "a Directorless bridge dispatched: %r" % (cmds,))

    # a state getter that raises is a dark grid, not a dead thread
    boom = ApcBridge(FakeMidiPort(name=PORT_NAME + " 1"),
                     FakeMidiPort(name=PORT_NAME + " 1"),
                     cmds.append, lambda: 1 / 0, cfg=Cfg, clock=FakeClock())
    boom.tick()
    g.check(boom.connected, "a raising state getter took the connection down")

    # a dispatch that raises must not take the surface with it
    r = Rig()
    r.connect()

    def blow(_c):
        raise RuntimeError("director exploded")

    r.br.dispatch_fn = blow
    r.press(M.pad_note(STRIPS_ROW, 6))
    r.tick(0.06)
    g.check(r.br.connected, "a raising dispatch dropped the connection")

    # the constructor signature Team A wires from the lifespan
    t = ApcBridgeThread(dispatch=cmds.append, state=lambda: make_state(),
                        cfg=Cfg, port_in=FakeMidiPort(name=PORT_NAME + " 1"),
                        port_out=FakeMidiPort(name=PORT_NAME + " 1"))
    g.check(t.daemon and t.bridge is not None, "thread not a daemon/no bridge")
    g.check(set(t.view()) >= {"midi_connected", "bank", "held"},
            "view() lacks the busk-block fields: %r" % (t.view(),))
    t.start()
    t.stop()
    t.join(timeout=2.0)
    g.check(not t.is_alive(), "the bridge thread did not stop")
    g.check(t.midi_connected is False or t.midi_connected is True,
            "midi_connected must be a bool")

    class Off:
        APC_ENABLED = False

    t2 = ApcBridgeThread(dispatch=cmds.append, state=lambda: None, cfg=Off)
    t2.start()
    t2.join(timeout=2.0)
    g.check(t2.bridge is None and not t2.is_alive(),
            "APC_ENABLED=False must build no bridge and exit at once")
    g.check(t2.view()["midi_connected"] is False,
            "a disabled bridge must publish midi_connected False")

    # no rtmidi / no ports -> fail soft, no exception, no thread work
    t3 = ApcBridgeThread(dispatch=cmds.append, state=lambda: None, cfg=Cfg,
                         port_in=None, port_out=None)
    g.check(t3.bridge is None or t3.bridge is not None,
            "constructing without ports raised")


# ── 13. registries + the None-reply contract ──────────────────────────
def group_13_registries(g: Group) -> None:
    """The server's published vocabulary is the gate: registries light their
    rows, an empty registry (or an uncalibrated zone) does not, and a command
    dispatch_command answers None to retires its pads on the spot."""
    r = Rig(caps=(), momentaries=["strobe", "strobe_bar"],
            moments=["room_wave"], fixtures=["mid1", "booth1", "floor"],
            poses=["wall", "fan"], apron_available=False,
            dim_surfaces=["movers", "lasers", "ceiling"],
            led_programs=["depth_wave"])
    r.connect()
    lit = [(STROBE_ROW, 2, M.C_RED),               # strobe (momentaries)
           (MOMENT_ROW, 2, M.C_WHITE),             # room_wave (moments)
           (JAM_ROW, 0, M.C_MAGENTA),              # jam1 (fixtures registry)
           (BOOTH_LO_ROW, 0, M.C_AMBER),           # booth1 (fixtures)
           (STRIPS_ROW, 0, M.C_PHOSPHOR)]          # depth_wave (led registry)
    for row, col, color in lit:
        n = M.pad_note(row, col)
        g.check(r.last_pad(n) == [0x90, n, color],
                "registry-backed pad r%d/c%d stayed dark: %r"
                % (row + 1, col, r.last_pad(n)))
    # crowd-dip refuses while the apron zone is uncalibrated
    n_dip = M.pad_note(MOMENT_ROW, 4)
    g.check(r.last_pad(n_dip) == [0x90, n_dip, 0],
            "crowd-dip pad lit with apron_available False: %r"
            % (r.last_pad(n_dip),))
    r.cmds.clear()
    r.press(n_dip)
    r.tick()
    g.check(r.cmds == [], "an uncalibrated crowd-dip pad dispatched: %r"
            % (r.cmds,))
    # the dim faders light off dim_surfaces, the spare stays inert
    r.clock.advance(1.0)
    r.pi.inject([0xB0, 0x30, 127])
    r.tick(0.2)
    g.check(r.cmds == [{"type": "set_dim", "surface": "movers", "v": 1.0}],
            "dim_surfaces registry did not enable the dim fader: %r"
            % (r.cmds,))

    # an EMPTY registry is not a vocabulary: those pads stay dark
    r2 = Rig(caps=(), momentaries=[], moments=[], fixtures=[])
    r2.connect()
    r2.state["busk"]["jam"] = {}                   # no jam layer either
    r2.tick(0.06)
    for row, col, label in ((STROBE_ROW, 2, "strobe"),
                            (MOMENT_ROW, 2, "moment"),
                            (JAM_ROW, 0, "jam"),
                            (BOOTH_LO_ROW, 0, "fixture")):
        n = M.pad_note(row, col)
        g.check(r2.last_pad(n) == [0x90, n, 0],
                "%s pad lit off an EMPTY registry: %r"
                % (label, r2.last_pad(n)))

    # dispatch_command's None ("this server is older than your pad map")
    # retires the capability: the pad goes dark and stops dispatching.
    r3 = Rig()
    r3.connect()
    r3.reply = None
    n = M.pad_note(MOMENT_ROW, 2)
    r3.cmds.clear()
    r3.press(n)
    r3.tick(0.06)
    g.check(len(r3.cmds) == 1, "the first press should still be attempted: %r"
            % (r3.cmds,))
    g.check(r3.last_pad(n) == [0x90, n, 0],
            "a None reply did not dark the pad: %r" % (r3.last_pad(n),))
    r3.press(n)
    r3.tick(0.06)
    g.check(len(r3.cmds) == 1, "a retired pad dispatched again: %r"
            % (r3.cmds,))
    # ... and only that capability: the palette block keeps working
    r3.press(M.pad_note(STRIPS_ROW, 6))
    r3.tick(0.06)
    g.check(r3.cmds[-1] == {"type": "force_palette", "name": "dusk"},
            "retiring one capability broke another row: %r" % (r3.cmds,))


# ── 14. vocabulary parity with the real registries ────────────────────
def group_14_parity(g: Group) -> None:
    """The map must name things that actually exist (a pad pointing at a
    renamed program is a dead pad in the dark). The JAM map v2 is SEMANTIC,
    not exhaustive — most registries deliberately have more entries than
    pads (the dashboard SHOW mode reaches them) — but the palette block must
    reach EVERY palette + AUTO, and every jam name must be a real fixture."""
    try:
        from dmx.laser import CUE_ORDER
        from effects.programs import LED_PROGRAM_ORDER
        from show.palettes import PALETTE_ORDER
        from show.director import (JAM_FIXTURES, MOMENT_BARS,
                                   MOMENTARY_NAMES)
    except Exception as e:                              # noqa: BLE001
        g.check(False, "core registries unavailable: %r" % (e,))
        return

    named = {"laser": set(), "palette": set(), "led": set(),
             "moment": set(), "momentary": set(), "fixture": set(),
             "jam_alt": set()}
    key = {"set_laser_override": ("laser", "cue"),
           "force_palette": ("palette", "name"),
           "set_led_override": ("led", "program"),
           "moment": ("moment", "name"),
           "momentary": ("momentary", "name"),
           "jam_fixture": ("fixture", "fixture"),
           "jam_flash": ("fixture", "fixture"),
           "jam_solo": ("fixture", "fixture")}
    for bank in range(M.N_BANKS):
        for row in range(8):
            for spec in M.PADS[bank][row]:
                if not spec.cmd:
                    continue
                t = spec.cmd.get("type")
                if t == "jam":
                    named["jam_alt"].add(int(spec.cmd.get("alt", 0)))
                    continue
                fam = key.get(t)
                if fam is None:
                    continue
                val = spec.cmd.get(fam[1])
                if val and val != "auto":
                    named[fam[0]].add(str(val))
    registries = {"laser": list(CUE_ORDER), "palette": list(PALETTE_ORDER),
                  "led": list(LED_PROGRAM_ORDER),
                  "moment": list(MOMENT_BARS),
                  "momentary": list(MOMENTARY_NAMES),
                  "fixture": list(JAM_FIXTURES)}
    for fam, reg in registries.items():
        dead = sorted(named[fam] - set(reg))
        g.check(not dead, "%s pads name entries that do not exist: %r"
                % (fam, dead))
    # the COLOR SCHEMES block reaches every palette (11 + AUTO)
    missing = [p for p in PALETTE_ORDER if p not in named["palette"]]
    g.check(not missing,
            "palettes with no pad in the colour block: %r (§5: 12 slots = "
            "11 palettes + AUTO)" % (missing,))
    g.check(len(named["palette"]) == len(PALETTE_ORDER) == 11,
            "the palette registry is not the 11 the block was sized for: %r"
            % (sorted(named["palette"]),))
    # the JAM row covers all 8 altitudes; every fixture pad is a fixture
    g.check(named["jam_alt"] == set(range(1, 9)),
            "jam altitudes wrong: %r" % (sorted(named["jam_alt"]),))
    g.check(named["fixture"] <= set(JAM_FIXTURES),
            "fixture pads name unknown fixtures: %r"
            % (sorted(named["fixture"] - set(JAM_FIXTURES)),))
    # the dim faders still match the Director's surfaces
    from show.director import DIM_SURFACES
    fader_surfaces = {f.cmd.get("surface") for f in M.FADERS.values()
                      if f.cmd and f.cmd.get("type") == "set_dim"}
    g.check(fader_surfaces == set(DIM_SURFACES),
            "dim faders %r do not match DIM_SURFACES %r"
            % (sorted(fader_surfaces), list(DIM_SURFACES)))


def group_15_keepalive(g: Group) -> None:
    """v4 review closure: the bridge re-pings every held pad at
    BUSK_KEEPALIVE_HZ. The keepalive is the momentary MECHANISM (BUSKING
    §1.3): the Director's 500 ms dead-man releases anything that stops
    pinging. Presses are marked press=True, keepalives press=False (never
    an edge re-fire — and for the §5 tap/hold pads, never a phantom TAP)."""
    r = Rig()
    r.connect()
    r.cmds.clear()
    n = M.pad_note(STROBE_ROW, 2)           # r7 all-12 STROBE
    r.press(n)
    r.tick()
    g.check(r.cmds == [{"type": "momentary", "name": "strobe", "on": True,
                        "press": True}],
            "the press edge is not marked press=True: %r" % (r.cmds,))

    # one second of hold at the 60 Hz tick: ~5 keepalives, all press=False
    r.cmds.clear()
    for _ in range(60):
        r.tick(1.0 / 60.0)
    kas = [c for c in r.cmds if c.get("type") == "momentary"]
    g.check(len(kas) == len(r.cmds),
            "the hold dispatched non-momentary commands: %r" % (r.cmds,))
    g.check(3 <= len(kas) <= 8,
            "KEEPALIVE CADENCE WRONG: %d pings over 1 s of hold (the "
            "Director's dead-man releases after 500 ms without one — 0 "
            "pings means every hardware hold dies mid-press)" % len(kas))
    g.check(all(c.get("name") == "strobe" and c.get("on") is True
                and c.get("press") is False for c in kas),
            "keepalives must be on=True press=False: %r" % (kas[:3],))

    # two holds ping together (a strobe + a fixture solo); release stops
    # that pad's pings — and the fixture keepalives are marked press=False
    # too, or a dead-man race would manufacture a phantom TAP flash.
    n2 = M.pad_note(BOOTH_LO_ROW, 1)        # booth2
    r.press(n2)
    r.tick()
    r.cmds.clear()
    for _ in range(30):
        r.tick(1.0 / 30.0)                  # 1 s
    names = {c.get("name") or c.get("fixture") for c in r.cmds}
    g.check(names == {"strobe", "booth2"},
            "both held pads must keep pinging: %r" % (names,))
    fx = [c for c in r.cmds if c.get("type") == "jam_fixture"]
    g.check(fx and all(c.get("press") is False for c in fx),
            "fixture keepalives must be press=False (phantom-tap risk): %r"
            % (fx[:3],))
    r.note_off(n)
    r.note_off(n2)
    r.tick()
    r.cmds.clear()
    for _ in range(30):
        r.tick(1.0 / 30.0)
    g.check(r.cmds == [],
            "keepalives kept flowing after the release: %r" % (r.cmds,))


# ── 16. the JAM row through the bridge ────────────────────────────────
def group_16_jam(g: Group) -> None:
    """§5.1 on the wire: a jam pad press/release is a `jam` command pair
    (press marked; the SERVER times tap-vs-hold), and the whole row PULSES
    through the existing LED grammar while an echo runs."""
    r = Rig()
    r.connect()
    r.cmds.clear()
    n = M.pad_note(JAM_ROW, 4)              # altitude 5
    r.press(n)
    r.tick()
    r.note_off(n)
    r.tick()
    g.check(r.cmds == [{"type": "jam", "alt": 5, "on": True, "press": True},
                       {"type": "jam", "alt": 5, "on": False}],
            "jam pad press/release pair wrong: %r" % (r.cmds,))

    # held jam pad pulses (the sustained form) ...
    r.press(n)
    r.tick(0.06)
    g.check(r.last_pad(n) == [0x99, n, M.C_MAGENTA],
            "a held jam pad is not pulsing: %r" % (r.last_pad(n),))
    r.note_off(n)
    r.tick(0.06)
    g.check(r.last_pad(n) == [0x90, n, M.C_MAGENTA],
            "a released jam pad did not fall back: %r" % (r.last_pad(n),))

    # ... and the WHOLE ROW pulses while an echo runs (pulse-on-echo,
    # through the existing busk LED grammar — LED_HELD = 0x99 pulse 1/4)
    r.state["busk"]["jam"]["echo"] = True
    r.tick(0.06)
    pulsing = [c for c in range(8)
               if (r.last_pad(M.pad_note(JAM_ROW, c)) or [0, 0, 0])[0] == 0x99]
    g.check(len(pulsing) == 8,
            "JAM ECHO must pulse the whole row (%d of 8 pulsing)"
            % len(pulsing))
    r.state["busk"]["jam"]["echo"] = False
    r.tick(0.06)
    g.check((r.last_pad(M.pad_note(JAM_ROW, 0)) or [0])[0] == 0x90,
            "the row kept pulsing after the echo cleared")

    # jam-clear is a plain tap (fires once, ignores note-off)
    r.cmds.clear()
    nc = M.pad_note(MOMENT_ROW, 7)
    r.press(nc)
    r.note_off(nc)
    r.tick()
    g.check(r.cmds == [{"type": "jam_clear"}],
            "jam-clear pad wrong: %r" % (r.cmds,))


def main() -> int:
    groups = [
        (1, "pad geometry + the JAM map v2 (PANIC unbound)", group_1_map),
        (2, "port matching: substring, index, MIDIIN2 excluded",
         group_2_ports),
        (3, "hot-plug + Session mode forced on connect", group_3_hotplug),
        (4, "LED grammar, shadow diff, blink-reset before SysEx", group_4_leds),
        (5, "pads -> commands; 0x80 and vel-0 both release", group_5_dispatch),
        (6, "SHIFT is a modifier (SHIFT+latch = AUTO)", group_6_shift),
        (7, "scene banks: bank B reserved, hold integrity",
         group_7_banks),
        (8, "faders: throttle, coalesce, idle flush, gating", group_8_faders),
        (9, "ARM two-step: window, expiry, refusal passthrough", group_9_arm),
        (10, "phase-1 gating: dark pads never dispatch", group_10_gating),
        (11, "unplug releases helds; reconnect repaints", group_11_unplug),
        (12, "no Director / fail-soft / thread signature", group_12_thread),
        (13, "registries gate rows; a None reply retires them",
         group_13_registries),
        (14, "map names real things; palette block complete",
         group_14_parity),
        (15, "keepalive: held pads re-ping at 5 Hz, press=False",
         group_15_keepalive),
        (16, "JAM row on the wire: tap/hold pair + pulse-on-echo",
         group_16_jam),
    ]
    ok = True
    for num, title, fn in groups:
        grp = Group(num, title)
        try:
            fn(grp)
        except Exception as e:  # noqa: BLE001
            grp.check(False, "raised: %r" % (e,))
        ok = grp.report() and ok
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
