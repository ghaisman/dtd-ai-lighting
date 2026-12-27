"""Stands in for the real lights: listens for the packets they would receive.

The lighting software sends DDP (LED pixels) and Art-Net (DMX) over UDP. This
module binds loopback addresses and keeps the newest complete frame of each,
so whatever sends the packets needs no knowledge of the visualizer.
"""
from __future__ import annotations

import json
import socket
import struct
import threading
import time
from pathlib import Path

ROOM_PATH = Path(__file__).with_name("room.json")
HOST = "127.0.0.1"                     # the only loopback address a Mac has
DDP_PORT, TRIANGLE_PORT, SCREEN_PORT, ARTNET_PORT = 4048, 4050, 4052, 6454
LINE_PORT, SECOND_SCREEN_PORT, GHOST_PORT = 4054, 4056, 4058          # the second room, when two versions of a show are compared: see second.py
CONTROL = ("127.0.0.1", 4049)          # render uses this to mark "audio starts now"
STALE_S = 2.0                          # WLED also drops realtime mode after 2 s


def load_room() -> dict:
    return json.loads(ROOM_PATH.read_text(encoding="utf-8"))


class DDPFrame:
    """Reassembles DDP packets; a frame counts only once PUSH arrives."""

    def __init__(self, leds: int) -> None:
        self.size = leds * 3
        self._work = bytearray(self.size)
        self.data = bytes(self.size)
        self.count = 0
        self.last = 0.0

    def feed(self, pkt: bytes) -> bool:
        if len(pkt) < 10 or pkt[0] & 0xC0 != 0x40:
            return False
        offset, length = struct.unpack(">IH", pkt[4:10])
        head = 14 if pkt[0] & 0x10 else 10      # some senders add a timecode
        body = pkt[head:head + length]
        if len(body) != length or offset + length > self.size:
            return False
        self._work[offset:offset + length] = body
        if pkt[0] & 0x01:
            self.data = bytes(self._work)
            self.count += 1
            self.last = time.perf_counter()
            return True
        return False


class DMXFrame:
    """Keeps one window of Art-Net universe 0 (channel numbers are 1-based)."""

    def __init__(self, first: int, count: int) -> None:
        self.first, self.size = first, count
        self.data = bytes(count)
        self.count = 0
        self.last = 0.0

    def feed(self, pkt: bytes) -> bool:
        if len(pkt) < 18 or pkt[:8] != b"Art-Net\x00" or pkt[8:10] != b"\x00\x50":
            return False
        if pkt[14] != 0 or pkt[15] != 0:
            return False
        length = struct.unpack(">H", pkt[16:18])[0]
        body = pkt[18:18 + length][self.first - 1:self.first - 1 + self.size]
        self.data = body.ljust(self.size, b"\x00")
        self.count += 1
        self.last = time.perf_counter()
        return True


class Line:
    """What the lighting software says besides light: what plays and in which versions, and the lights of the second room."""

    def __init__(self, size: int) -> None:
        self.size, self.data = size, bytes(size)
        self.count, self.last = 0, 0.0
        self.said, self.said_t = {}, 0.0
        self.sock = self.peer = None

    def loop(self, sock: socket.socket, stop: threading.Event) -> None:
        self.sock = sock
        while not stop.is_set():
            try:
                self.feed(*sock.recvfrom(65535))
            except (socket.timeout, ConnectionResetError):       # Windows says so when the other side is gone
                continue
            except OSError:
                return

    def feed(self, pkt: bytes, peer=None) -> bool:
        now = time.perf_counter()
        if pkt[:1] == b"L" and len(pkt) == self.size + 1:
            self.data, self.last = pkt[1:], now
            self.count += 1
        elif pkt[:1] == b"{":
            try:
                self.said, self.said_t = json.loads(pkt), now
            except ValueError:
                return False
        else:
            return False
        self.peer = peer
        return True

    def say(self, what: dict) -> bool:
        """To the lighting software. False if there is none."""
        if self.peer is None or self.state() is None:
            return False
        try:
            self.sock.sendto(json.dumps(what).encode(), self.peer)
        except OSError:
            return False
        return True

    def state(self) -> dict | None:
        return self.said if self.said_t and time.perf_counter() - self.said_t < STALE_S else None

    def lights(self) -> bytes | None:
        """The second room like Receiver.snapshot, None while nobody draws it."""
        return self.data if self.count and time.perf_counter() - self.last < STALE_S / 2 else None


class Receiver:
    def __init__(self, room: dict | None = None) -> None:
        room = room or load_room()
        c, w = room["ceiling"], room["dmx_window"]
        self.ceiling = DDPFrame(c["strips"] * c["leds_per_strip"])
        self.triangle = DDPFrame(room["triangle"]["leds"])
        self.dmx = DMXFrame(w["first"], w["count"])
        self.screen = DDPFrame(room["screen"]["rows"] * room["screen"]["cols"])     # RGB, row by row from the top left
        self.line = Line(self.ceiling.size + self.triangle.size + self.dmx.size)
        self.second_screen = DDPFrame(self.screen.size // 3)
        self.ghost = DDPFrame(room["ghost"]["rows"] * room["ghost"]["cols"])              # an idea for a new light, only here: see second.py
        self.started = threading.Event()       # set when render's audio begins
        self.start_time = 0.0
        self._stop = threading.Event()
        self._socks: list[socket.socket] = []

    def start(self) -> None:
        for name, addr, sink in (
            ("ceiling", (HOST, DDP_PORT), self.ceiling.feed),
            ("triangle", (HOST, TRIANGLE_PORT), self.triangle.feed),
            ("screen", (HOST, SCREEN_PORT), self.screen.feed),
            ("dmx", (HOST, ARTNET_PORT), self.dmx.feed),
            ("line", (HOST, LINE_PORT), None),
            ("second-screen", (HOST, SECOND_SCREEN_PORT), self.second_screen.feed),
            ("ghost", (HOST, GHOST_PORT), self.ghost.feed),
            ("control", CONTROL, self._control),
        ):
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            # A picture for the screen arrives as 70 packets at once: they must fit while Python is busy.
            for room_for in (1 << 22, 1 << 20, 1 << 18):
                try:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, room_for)
                    break
                except OSError:             # more than this system allows
                    continue
            try:
                s.bind(addr)
            except OSError as e:
                self.stop()
                raise RuntimeError(
                    f"Can't listen on {addr[0]}:{addr[1]} ({e.strerror}). "
                    "Is another visualizer already running?") from e
            s.settimeout(0.25)
            self._socks.append(s)
            threading.Thread(target=self._loop if sink else self.line.loop, args=(s, sink or self._stop), daemon=True,
                             name=f"viz-{name}").start()

    def _control(self, pkt: bytes) -> None:
        if pkt == b"start" and not self.started.is_set():
            self.start_time = time.perf_counter()
            self.started.set()

    def _loop(self, sock: socket.socket, sink) -> None:
        while not self._stop.is_set():
            try:
                sink(sock.recv(65535))
            except socket.timeout:
                continue
            except OSError:
                return

    def snapshot(self) -> bytes:
        """ceiling RGB + triangle RGB + DMX window. A silent source goes dark."""
        now = time.perf_counter()
        return b"".join(
            s.data if now - s.last < STALE_S else bytes(s.size)
            for s in (self.ceiling, self.triangle, self.dmx))

    def picture(self, screen: DDPFrame | None = None) -> bytes | None:
        """What is on the LED screen (or on the second room's), None if nobody sends anything."""
        s = screen or self.screen
        return s.data if s.count and time.perf_counter() - s.last < STALE_S else None

    def counts(self) -> tuple[int, int, int, int]:
        return self.ceiling.count, self.triangle.count, self.dmx.count, self.screen.count

    def stop(self) -> None:
        self._stop.set()
        for s in self._socks:
            s.close()
