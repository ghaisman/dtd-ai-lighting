"""apc.ports — the MIDI seam (the ONLY place rtmidi is ever imported).

RE §"Proven environment facts" is the spec for everything here:

  * only the WinMM API is compiled into python-rtmidi on this box, so virtual
    ports are impossible (NotImplementedError, proven) — FakeMidiPort is the
    test path, and it is the ONLY test path;
  * WinMM has no hot-plug callback; `get_ports()` re-queries the device list
    fresh on every call, so a poll is both necessary and sufficient;
  * RtMidi appends the port index to the device name ("APC mini mk2 0"), so
    port matching is substring-only, with the trailing index tolerated on
    BOTH sides (an operator who pastes the enumerated name into config must
    not end up with a bridge that never connects);
  * the APC exposes a SECOND USB endpoint named "MIDIIN2/MIDIOUT2 (...)" —
    it is not the control surface and must be excluded, or the bridge opens a
    port that never sends a pad and never lights an LED;
  * WinMM opens are exclusive per process: a failed open is a logged fact and
    a published `midi_connected: false`, never an exception that escapes.

The interface is six methods (ports/open/close/is_open/send/drain). Anything
that speaks those six is a port: the bridge is written against them and has no
idea whether it is driving hardware or a list.
"""
from __future__ import annotations

import re
from typing import Iterable, List

# The second USB endpoint the APC exposes. Substring test, lower-cased.
EXCLUDE_SUBSTRINGS = ("midiin2", "midiout2")

_TRAILING_INDEX = re.compile(r"\s+\d+\s*$")


def _norm(name: str) -> str:
    return str(name or "").strip().lower()


def _strip_index(name: str) -> str:
    """"APC mini mk2 0" -> "apc mini mk2" (RtMidi's index suffix)."""
    return _TRAILING_INDEX.sub("", _norm(name)).strip()


def excluded(name: str) -> bool:
    """True for the APC's secondary MIDIIN2/MIDIOUT2 endpoint."""
    n = _norm(name)
    return any(x in n for x in EXCLUDE_SUBSTRINGS)


def name_matches(port_name: str, want: str) -> bool:
    """Substring match, index-tolerant, MIDIIN2/MIDIOUT2 excluded."""
    if not want:
        return False
    if excluded(port_name) or port_name.rstrip().endswith("Notes"):      # a Mac's second port, for note mode
        return False
    n, w = _norm(port_name), _norm(want)
    if w in n:
        return True
    # Tolerate a configured name that itself carries an enumeration index.
    return _strip_index(w) in _strip_index(n) if _strip_index(w) else False


def select_port(names: Iterable[str], want: str) -> int:
    """Index of the first port that matches, or -1. Pure function so the
    matching rules are testable without a device or a fake."""
    for i, n in enumerate(names or ()):
        if name_matches(n, want):
            return i
    return -1


class MidiPort:
    """The six-method interface. Subclassing is optional (duck-typed)."""

    def ports(self) -> List[str]:
        raise NotImplementedError

    def open(self, name_substr: str) -> bool:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError

    def is_open(self) -> bool:
        raise NotImplementedError

    def send(self, msg: Iterable[int]) -> None:
        raise NotImplementedError

    def drain(self) -> List[List[int]]:
        raise NotImplementedError


# ── Hardware ──────────────────────────────────────────────────────────
class RtMidiPort(MidiPort):
    """The real port. `import rtmidi` happens HERE and nowhere else in the
    package, so a box without python-rtmidi still imports apc.* cleanly and
    the bridge simply reports itself disconnected forever."""

    def __init__(self, direction: str = "in") -> None:
        import rtmidi                                    # noqa: PLC0415
        self._rt = rtmidi.MidiIn() if direction == "in" else rtmidi.MidiOut()
        self._dir = direction
        self._open = False
        if direction == "in":
            # SysEx must NOT be ignored: the device-inquiry reply (and the
            # 0x61 fader dump) arrive on it. Clock/active-sense are noise.
            self._rt.ignore_types(sysex=False, timing=True, active_sense=True)

    def ports(self) -> List[str]:
        # WinMM re-queries midiInGetNumDevs() per call -> hot-plug safe.
        try:
            return list(self._rt.get_ports())
        except Exception:                                # noqa: BLE001
            return []

    def open(self, name_substr: str) -> bool:
        idx = select_port(self.ports(), name_substr)
        if idx < 0:
            return False
        try:
            self._rt.open_port(idx)
        except Exception:                                # noqa: BLE001
            # WinMM opens are exclusive per process: another app holding the
            # APC is a published fact, not a crash.
            self._open = False
            return False
        self._open = True
        return True

    def close(self) -> None:
        try:
            self._rt.close_port()
        except Exception:                                # noqa: BLE001
            pass
        self._open = False

    def is_open(self) -> bool:
        return self._open

    def send(self, msg: Iterable[int]) -> None:
        if not self._open:
            raise OSError("port closed")
        self._rt.send_message(list(msg))

    def drain(self) -> List[List[int]]:
        out: List[List[int]] = []
        while True:
            m = self._rt.get_message()
            if m is None:
                break
            out.append(list(m[0]))
        return out


def rtmidi_available() -> bool:
    try:
        import rtmidi                                    # noqa: F401,PLC0415
        return True
    except Exception:                                    # noqa: BLE001
        return False


def make_ports():
    """(in, out) real ports, or (None, None) when rtmidi is unavailable."""
    if not rtmidi_available():
        return None, None
    try:
        return RtMidiPort("in"), RtMidiPort("out")
    except Exception:                                    # noqa: BLE001
        return None, None


# ── Tests ─────────────────────────────────────────────────────────────
class FakeMidiPort(MidiPort):
    """Test double. Feed inbound bytes with .inject(); assert on .sent.

    plug()/unplug() model the WinMM reality: on unplug the handle goes dead
    (send raises OSError) AND the name disappears from ports().
    """

    def __init__(self, present: bool = True, name: str = "APC mini mk2 1",
                 extra_names: Iterable[str] = ()) -> None:
        self._present = bool(present)
        self._name = name
        self._extra = list(extra_names)
        self._open = False
        self.sent: List[List[int]] = []
        self._inbox: List[List[int]] = []
        self.open_calls = 0
        self.opened_name = ""

    # -- hot-plug simulation --
    def plug(self) -> None:
        self._present = True

    def unplug(self) -> None:
        self._present = False
        self._open = False

    def ports(self) -> List[str]:
        if not self._present:
            return []
        # The device's second endpoint is always there too — the matcher has
        # to step over it, in tests exactly as on the bench.
        return list(self._extra) + [self._name]

    def open(self, name_substr: str) -> bool:
        self.open_calls += 1
        idx = select_port(self.ports(), name_substr)
        if idx < 0:
            return False
        self.opened_name = self.ports()[idx]
        self._open = True
        return True

    def close(self) -> None:
        self._open = False

    def is_open(self) -> bool:
        return self._open

    def send(self, msg: Iterable[int]) -> None:
        if not self._open:
            raise OSError("port closed")
        self.sent.append(list(msg))

    def drain(self) -> List[List[int]]:
        out, self._inbox = self._inbox, []
        return out

    def inject(self, *msgs: Iterable[int]) -> None:
        self._inbox.extend(list(m) for m in msgs)


class FakeClock:
    """Monotonic clock under test control: `clock()` reads, `advance()` moves.

    Every timing rule in the bridge (rescan, fader throttle, ARM window, LED
    cadence) reads its time through the injected clock, so the whole suite
    runs in zero wall-clock seconds and never sleeps.
    """

    def __init__(self, t: float = 0.0) -> None:
        self.t = float(t)

    def __call__(self) -> float:
        return self.t

    def advance(self, dt: float) -> float:
        self.t += float(dt)
        return self.t
