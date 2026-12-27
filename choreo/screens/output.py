"""From a drawn picture to the LED screen: the limits nobody gets around, and the way out.

How the real screen (a Raspberry Pi) gets its pictures is still open. Today a finished picture goes to send(), which
speaks DDP to the visualizer; another way out only needs another send(). config.MATRIX_IP = "" switches it all off.
"""
from __future__ import annotations

import logging
import socket
import struct
import sys
import threading
import time
from collections import deque

import numpy as np

import config as cfg

log = logging.getLogger("choreo")
FLASHES = 3               # whole-screen flashes a second while no strobe is allowed
STEP = 0.1                # that much more light on the whole screen is a flash
WHITE, WHITE_S = 0.42, 0.3           # a screen this white on average hangs over the DJ like a lamp: allowed this long
CALM = 0.16               # and then it goes down to that


def level(light) -> float:
    """How much light the whole screen gives, 0..1."""
    return float(np.maximum(np.maximum(light[..., 0], light[..., 1]), light[..., 2]).mean())


class Guard:
    """Watches the pictures go by, in order. Everything passes through here: designs, premade shows, the desk."""

    def __init__(self):
        self.ups = deque()
        self.low = self.high = 0.0
        self.rising = False
        self.t = None
        self.white, self.gain = 0.0, 1.0

    def __call__(self, light, t: float, strobe: bool = False):
        dt = 0.0 if self.t is None else min(0.1, max(0.0, t - self.t))
        self.t = t
        g = 1.0
        white = float(np.minimum(np.minimum(light[..., 0], light[..., 1]), light[..., 2]).mean())
        self.white = min(2 * WHITE_S, max(0.0, self.white + (dt if white > WHITE else -dt)))
        want = CALM / white if self.white > WHITE_S and white > WHITE else 1.0
        self.gain += np.clip(want - self.gain, -dt * 8, dt * 4)
        if self.gain < 1:
            g = float(self.gain)
        y = level(light) * g
        while self.ups and self.ups[0] < t - 1:
            self.ups.popleft()
        if not self.rising and not strobe and len(self.ups) >= FLASHES and y > min(self.low, y) + STEP:
            g *= (self.low + 0.9 * STEP) / y
            y = self.low + 0.9 * STEP
        if self.rising:
            self.high = max(self.high, y)
            if y < self.high - STEP:
                self.rising, self.low = False, y
        else:
            self.low = min(self.low, y)
            if y > self.low + STEP:
                self.rising, self.high = True, y
                if not strobe:
                    self.ups.append(t)
        return light if g >= 1 else light * np.float32(g)


def wire(light, gain: float = 1.0):
    """Linear light to bytes. What is too faint for a lamp's first two steps is left out: it would only flicker there."""
    x = light * np.float32(255 * gain)
    return ((x + 0.5) * (x > 1.4)).astype(np.uint8)


_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
_count = 0
PIECE = 8640              # bytes in a packet: what a Mac lets through to itself in one go. For a real network: 1440


def send(picture, to: tuple[str, int]) -> None:
    """One picture, uint8 (64, 512, 3), as DDP: RGB row by row from the top left, the last packet says "show it"."""
    global _count
    _count = _count % 15 + 1
    data = picture.tobytes()
    for at in range(0, len(data), PIECE):
        body = data[at:at + PIECE]
        _socket.sendto(struct.pack(">BBBBIH", 0x41 if at + PIECE >= len(data) else 0x40, _count, 1, 1, at, len(body)) + body, to)


class Screen(threading.Thread):
    """Draws and sends at its own pace, so that a slow picture costs a picture and never the rhythm of the other lights."""

    def __init__(self, picture):
        super().__init__(daemon=True, name="choreo-screen")
        self.picture, self.to, self.fps = picture, (cfg.MATRIX_IP, cfg.MATRIX_PORT), max(1, cfg.MATRIX_FPS)
        self.halt = threading.Event()
        self.sent = 0

    def run(self) -> None:
        sys.setswitchinterval(min(0.001, sys.getswitchinterval()))        # Python's threads take turns: short turns keep the others on time
        log.info("LED screen: %d x %d to %s:%d, %d a second", cfg.MATRIX_COLS, cfg.MATRIX_ROWS, *self.to, self.fps)
        due, last, last_t, trouble = time.perf_counter(), None, 0.0, 0.0
        while not self.halt.is_set():
            due = max(due + 1 / self.fps, time.perf_counter() - 0.5 / self.fps)
            try:
                p = self.picture(time.perf_counter())
                now = time.perf_counter()
                if last is None or now - last_t > 0.5 or not np.array_equal(p, last):       # a dark screen costs nothing
                    send(p, self.to)
                    last, last_t = p, now
                    self.sent += 1
            except OSError:
                pass                                 # nobody listens: keep trying
            except Exception:  # noqa: BLE001 - a broken picture must not end the show
                if time.perf_counter() - trouble > 10:
                    trouble = time.perf_counter()
                    log.exception("The LED screen's picture failed.")
            self.halt.wait(max(0.001, due - time.perf_counter()))

    def stop(self) -> None:
        """Leaves it dark: it would go on showing the last picture."""
        self.halt.set()
        self.join(0.5)
        try:
            send(np.zeros((cfg.MATRIX_ROWS, cfg.MATRIX_COLS, 3), np.uint8), self.to)
        except OSError:
            pass
