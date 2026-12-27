"""Learns songs in a process of its own, so that it can never disturb the lights: `Work` starts it and tells it when to
rest; the rest of the file runs in there. One process for one song: what it needed is free again afterwards.
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np

from listen.types import SR
from listen.worker import _read, _write

log = logging.getLogger("know")
ROOT = Path(__file__).resolve().parents[1]
LOOKS = 8.0                 # seconds compared to find where a stretch belongs
FITS, STRANGE = 0.55, 0.45  # so well it fits when it is the same recording; and when it is another
LONGEST_S = 20 * 60         # it can't take longer: something hangs


# ── the lights' side ──────────────────────────────────────────────────
class Work:
    """One job in its process. job: see `learn` below."""

    def __init__(self, folder, job, done):
        """done(result): the id of the song that was learned or "", from a thread of this object's."""
        self.job, self.done, self.resting, self.lock = job, done, False, threading.Lock()
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "IDLE_PRIORITY_CLASS", 0)
        env = os.environ | {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1"}
        self.p = subprocess.Popen([sys.executable, "-m", "know.work", str(folder)], cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, creationflags=flags)
        threading.Thread(target=self._wait, daemon=True, name="know-work").start()
        self.watch = threading.Timer(LONGEST_S, self.stop)
        self.watch.daemon = True
        self.watch.start()

    def _wait(self):
        got = ""
        try:
            with self.lock:
                _write(self.p.stdin, self.job)
            self.job = None                                         # its sound is no longer needed here
            got = _read(self.p.stdout) or ""
        except (OSError, ValueError, EOFError) as e:
            log.warning("learning a song failed: %s", e)
        self.job = None
        self.watch.cancel()
        self.stop()
        self.p.wait()
        self.done(got)

    def rest(self, on: bool):
        """The lights need the computer: do nothing for now."""
        if on != self.resting and self.job is None:
            self.resting = on
            try:
                with self.lock:
                    _write(self.p.stdin, "rest" if on else "go")
            except (OSError, ValueError):
                pass

    def stop(self):
        try:
            self.p.kill()
        except OSError:
            pass


# ── in the process ────────────────────────────────────────────────────
def learn(book, job, rest=lambda: None) -> str:
    """job: {"zip": path}, {"again": id} to understand a song anew, or {"title", "artist", "seconds", "from", "id" ("" = nothing is known of it yet), "parts": [(seconds in
    the song where it begins, sound as int16), ...]}. Returns the id of the song."""
    from . import hear
    from .whole import understand
    if "again" in job:
        old = book.songs[job["again"]]
        raw = old.raw()
        book.write(old.id, old.d, raw, understand(hear.whole(raw)))
        return old.id
    if "zip" in job:
        from choreo.songs.measure import load
        d = load(job["zip"])
        a = d["about"]
        about = {"title": a.get("title", ""), "artist": a.get("artist", ""), "seconds": a.get("duration") or a["seconds"], "from": Path(job["zip"]).name}
        same = next(iter(book.find(about["title"], about["artist"], about["seconds"])), None)
        raw = hear.of_zip(d)
        if same and same.full and not same.d.get("from", "").endswith(".zip"):
            return same.id                                          # heard here already, with all that the zip lacks
        i = same.id if same else _id(about)
        book.write(i, about, raw, understand(hear.whole(raw)))
        return i
    old = book.songs.get(job.get("id") or "")
    raw = old.raw() if old else hear.blank(job["seconds"])
    strange = False
    for at, x in sorted(job["parts"], key=lambda p: -len(p[1])):
        x = x.astype(np.float32) / 32768
        if len(raw["heard"]):
            fit, shift = _belongs(raw, x, at)
            if fit is not None and fit < STRANGE and old:
                strange = True                                      # the same name, but another recording
                break
            at = at + shift
        if old and old.full:                                        # known from a zip: only what the ear needs is missing
            t, k = hear.prints(x)
            raw["peaks_t"], raw["peaks_k"] = np.clip(t + round(at * hear.FP_FPS), 0, 65535).astype(np.uint16), k
            break
        hear.add(raw, x, at, rest)
    if strange:
        return learn(book, job | {"id": ""}, rest)
    i = old.id if old else _id(job, book)
    book.write(i, old.d | {"from": job.get("from", "")} if old else job, raw, {k: v for k, v in old.d.items() if k not in ("by_ear", "from", "version", "heard")} if old and old.full else understand(hear.whole(raw)))
    return i


def _id(about, book=None):
    from .book import key
    i, n = key(about["title"], about["artist"], about["seconds"]), 1
    while book and i in book.songs:                                 # another version of the same name and length
        n += 1
        i = key(about["title"] + f" {n}", about["artist"], about["seconds"])
    return i


def _belongs(raw, x, at):
    """(how well it fits what is known already, None: nothing in common; seconds to add to `at`)"""
    from . import hear, trace
    finder, seconds, got = trace.Finder(trace.of(hear.whole(raw)), raw["heard"]), len(x) / SR, []
    for a, b in raw["heard"]:
        a, b = max(a, at), min(b, at + seconds)
        for t in np.linspace(a, b - LOOKS, 5) if b - a > LOOKS + 1 else ():
            i = int((t - at) * SR)
            got.append(finder.place(trace.look(x[i:i + int(LOOKS * SR)]), t, 2.0))
            if got[-1]:
                got[-1] = got[-1][1], got[-1][0] - t
    got = [g for g in got if g]
    if got:
        good = [s for f, s in got if f > FITS]
        return float(np.median([f for f, _ in got])), float(np.median(good)) if good else 0.0
    return None, _on_beat(raw, x, at)


def _on_beat(raw, x, at):
    """No part in common: move the new one by less than half a beat, so that its beats go on where the others were."""
    from choreo.songs.understand import attacks

    from . import hear, trace
    from .beats import track
    d = hear.whole(raw)
    beats, _, sure = track(d["beat"][:, 0], d["beat"][:, 1], attacks(d), d["about"]["seconds"])
    near = [b for b in beats if any(u <= b < v for u, v in raw["heard"])]
    if len(near) < 16 or sure < 0.5:
        return 0.0
    k = np.arange(len(near))
    period, zero = np.polyfit(k, near, 1)
    if np.abs(np.polyval([period, zero], k) - near).max() > 0.05:
        return 0.0                                                  # no steady beat, or it was heard in two places
    jump = trace.jumps(trace.look(x[:60 * SR])).sum(1)
    first = int(np.ceil((at + 0.5 - zero) / period))
    grid = zero + period * np.arange(first, int((at + min(60, len(x) / SR) - 0.5 - zero) / period)) - at
    shifts = np.arange(-0.45 * period, 0.45 * period, 0.005)
    fit = np.array([np.interp((grid + s) * trace.FPS, np.arange(len(jump)), jump).mean() for s in shifts])
    s = shifts[int(fit.argmax())]
    return float(-s) if fit.max() > 1.6 * np.median(fit) else 0.0


def _step_back():
    """Everybody else first. On a Mac that means background work, which an Apple chip keeps on its small cores."""
    try:
        os.nice(19)
        if sys.platform == "darwin":
            import ctypes
            ctypes.CDLL(None).setpriority(4, 0, 0x1000)             # PRIO_DARWIN_PROCESS, this one, PRIO_DARWIN_BG
    except Exception:  # noqa: BLE001 - Windows has it from its parent already
        pass


def main(argv):
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)                           # stray prints must not land in the pipe
    inp = sys.stdin.buffer
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s know | %(message)s", datefmt="%H:%M:%S")
    _step_back()
    job = _read(inp)
    if job is None:
        return
    go = threading.Event()
    go.set()

    def listen():
        while (word := _read(inp)) is not None:
            (go.clear if word == "rest" else go.set)()
        os._exit(1)                         # the lights are gone

    threading.Thread(target=listen, daemon=True).start()
    from .book import Book
    got = ""
    try:
        got = learn(Book(argv[0]), job, go.wait)
    except Exception:  # noqa: BLE001 - a song less, nothing more
        log.exception("this song can't be learned")
    _write(out, got)


if __name__ == "__main__":
    main(sys.argv[1:])
