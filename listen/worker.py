"""Runs one heavy listener in its own process, so it can never stall the lights.

Child side:   python -m listen.worker beats | song DB_PATH [LEARNED_FOLDER [told]]
Parent side:  Worker(["beats"], on_result) with .send(audio, t) and .call(name, args)

The child reads commands and writes results as length-prefixed pickles over its own
stdin/stdout. Both ends are this program, so the pickles are trusted.
"""
from __future__ import annotations

import logging
import os
import pickle
import queue
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

from .types import SR

log = logging.getLogger("listen")
ROOT = Path(__file__).resolve().parent.parent
BACKLOG_S = 15                  # this far behind it must be stuck. Being slow does little harm, as
BACKLOG = BACKLOG_S * SR // 512  # beats and positions are extended into the present; a restart does
ALIVE_S = 1.0                   # answer at least this often, also when nothing changed
RETRY_S = (1, 2, 5, 15, 30)


def _write(f, *objs):
    data = [pickle.dumps(o, protocol=5) for o in objs]
    f.write(b"".join(struct.pack("<I", len(d)) + d for d in data))
    f.flush()


def _read(f):
    head = f.read(4)
    if len(head) < 4:
        return None
    data = f.read(struct.unpack("<I", head)[0])
    return pickle.loads(data)


class Worker:
    def __init__(self, args, on_result):
        self.args, self.on_result = list(args), on_result
        self.name = self.args[0]
        self.ready = False              # the child has loaded and answered
        self.restarts = 0
        self._q: queue.Queue = queue.Queue(BACKLOG)
        self._stop = threading.Event()
        self._proc = None

    def start(self):
        threading.Thread(target=self._keep_running, daemon=True, name=f"listen-{self.name}").start()

    def stop(self):
        self._stop.set()
        if self._proc is not None:
            self._proc.kill()

    def send(self, audio, t):
        if self.ready:
            self._put(("push", np.asarray(audio, np.float32).tobytes(), t))

    def call(self, name, *args):
        if self.ready:
            self._put((name, *args))

    def _put(self, item):
        try:
            self._q.put_nowait(item)
        except queue.Full:
            log.error("%s listener fell %d s behind, restarting it", self.name, BACKLOG_S)
            self.ready = False
            self._proc.kill()

    def _keep_running(self):
        while not self._stop.is_set():
            began = time.monotonic()
            try:
                self._run_once()
            except Exception as e:  # noqa: BLE001 - keep the show running without it
                log.error("%s listener: %s", self.name, e)
            self.ready = False
            if self._stop.is_set():
                return
            if time.monotonic() - began > 60:
                self.restarts = 0
            wait = RETRY_S[min(self.restarts, len(RETRY_S) - 1)]
            self.restarts += 1
            log.error("%s listener stopped, starting it again in %d s", self.name, wait)
            self._stop.wait(wait)

    def _run_once(self):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "ABOVE_NORMAL_PRIORITY_CLASS", 0)
        p = subprocess.Popen([sys.executable, "-m", "listen.worker", *self.args], cwd=ROOT,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, creationflags=flags)
        self._proc = p
        while not self._q.empty():
            self._q.get_nowait()
        threading.Thread(target=self._feed, args=(p,), daemon=True).start()
        while (msg := _read(p.stdout)) is not None:
            if msg == "ready":
                self.ready, _ = True, log.info("%s listener ready", self.name)
            else:
                self.on_result(msg)
        p.kill()
        p.wait()

    def _feed(self, p):
        """Everything that waits goes in one write: between the show's threads this one
        may not get its turn often enough to send the blocks one by one."""
        try:
            while p.poll() is None:
                try:
                    waiting = [self._q.get(timeout=0.5)]
                    while not self._q.empty():
                        waiting.append(self._q.get_nowait())
                    _write(p.stdin, *waiting)
                except queue.Empty:
                    pass
        except (OSError, ValueError):       # the child is gone; _run_once notices
            pass


# ── child side ────────────────────────────────────────────────────────
def main(argv):
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)                           # stray prints must not land in the pipe
    inp, kind = sys.stdin.buffer, argv[0]
    logging.basicConfig(level=logging.INFO, format=f"%(asctime)s %(levelname)-7s listen {kind} | %(message)s", datefmt="%H:%M:%S")
    lock = threading.Lock()
    heard = [0.0, time.perf_counter()]      # audio time, and when we had it

    def say(obj):
        with lock:
            _write(out, obj)

    if kind == "beats":
        from .beats import BeatTracker
        engine = BeatTracker()
        answer = lambda t: engine.grid(t)  # noqa: E731
    else:
        import dataclasses

        from .player import PlayerWatcher
        from .song import SongTracker
        engine = SongTracker(argv[1], *argv[2:3])
        answer = lambda t: engine.song  # noqa: E731

        def news(info):                     # the player's clock is not the audio's
            say(info)                       # the beat tracker wants to know too
            engine.player(dataclasses.replace(info, t=heard[0] + time.perf_counter() - heard[1]))
        if "told" not in argv[3:]:          # else the parent hears it and passes it on
            PlayerWatcher(news).start()

    say("ready")
    last, said = None, 0.0
    while (msg := _read(inp)) is not None:
        name, *args = msg
        if name != "push":
            getattr(engine, name)(*args)
            continue
        x, t = np.frombuffer(args[0], np.float32), args[1]
        heard[:] = t, time.perf_counter()
        engine.push(x, t)
        now = answer(t)
        if now != last or t > said + ALIVE_S:
            say(now)
            last, said = now, t


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (BrokenPipeError, KeyboardInterrupt):
        pass
