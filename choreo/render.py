"""Draws a design over a trace, much faster than real time, and saves it for the visualizer.

    python -m choreo.render TRACE.npz DESIGN [--out FOLDER] [--audio song.mp3] [--from S] [--to S]
           [--title T] [--seed N] [--no-save]

DESIGN is a name from choreo/designs, or three of them for ceiling,triangle,movers.
Without --out it goes to visualizer/recordings. Then it runs choreo.check on the result.
"""
from __future__ import annotations

import argparse
import shutil
import time
from pathlib import Path

import numpy as np

import config as cfg

from .design import EVERY, Look, load
from .music import Reader
from .room import ROOM, Rig
from .score import Conductor
from .screens.output import Guard, level, wire
from .trace import Trace

FPS = 40


class Pictures:
    """What the LED screen shows, frame by frame, as it is really sent: what check and chart need of it, and the pictures
    themselves go to `keep` one by one (a whole song would be a gigabyte)."""

    def __init__(self, keep=None):
        self.guard, self.keep = Guard(), keep
        self.lane, self.level, self.white = [], [], []

    def add(self, light, t, strobe, shown=True):
        light = self.guard(light, t, strobe)
        if not shown:
            return
        self.lane.append(light.reshape(64, 128, 4, 3).mean((0, 2)))
        self.level.append(level(light))
        self.white.append(float(light.min(2).mean()))
        if self.keep:
            self.keep(t, wire(light, getattr(cfg, "MATRIX_BRIGHTNESS", 1.0)))

    def result(self) -> dict:
        return {"lane": np.array(self.lane), "level": np.array(self.level), "white": np.array(self.white)} if self.lane else {}


def screen_writer(skip=False):
    """Where a render puts the LED screen's pictures, None if they aren't wanted."""
    from visualizer import recording
    return None if skip or not hasattr(recording, "ScreenWriter") else recording.ScreenWriter(FPS)


def draw(trace: Trace, pick: str, start=0.0, end=None, fps=FPS, seed=0, surfaces=EVERY, keep=None, song=None):
    """Returns the frames as bytes and what the check needs to know. surfaces: leave "screen" out to be quicker.
    keep(t, picture): gets the LED screen's pictures. song: (title, artist), as if they were known."""
    from dmx.fixtures import load_moving_heads
    look, reader, conductor, rig, fixtures = Look(pick), Reader(), Conductor(seed), Rig(), load_moving_heads()
    first, count = ROOM["dmx_window"]["first"], ROOM["dmx_window"]["count"]
    end = min(end or trace.seconds, trace.seconds)
    ceiling, triangle, dmx, log, cost, pictures = [], [], [], [], dict.fromkeys(surfaces, 0.0), Pictures(keep)
    if song:
        look.song(*song)
    for k in range(int(end * fps)):
        t = (k + 1) / fps
        m = reader.read(t, trace.at(t))
        s = conductor.read(m)
        out = {}
        for name in surfaces:
            c = time.perf_counter()
            out[name] = look.draw(name, m, s)
            cost[name] += time.perf_counter() - c
        rig.apply(out["movers"], fixtures, s.strobe, m.dt)
        buf = {0: bytearray(512)}
        for f in fixtures:
            f.finalize(m.dt)
            f.blit(buf)
        if "screen" in out:
            pictures.add(out["screen"], t, s.strobe, t >= start)
        if t < start:
            continue
        ceiling.append((out["ceiling"] * 255 + 0.5).astype(np.uint8))
        triangle.append((out["triangle"] * 255 + 0.5).astype(np.uint8))
        dmx.append(np.frombuffer(bytes(buf[0][first - 1:first - 1 + count]), np.uint8))
        log.append((t, m.beat, m.bar, m.lock, m.bpm, s.mood, s.level, s.strobe, s.turn, s.colors.name, m.since_drop))
    n = max(1, int(end * fps))
    return {"ceiling": np.array(ceiling), "triangle": np.array(triangle), "dmx": np.array(dmx), "log": log, "fps": fps, "screen": pictures.result(),
            "ms": {k: 1000 * v / n for k, v in cost.items()}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trace", type=Path)
    ap.add_argument("design")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--audio", type=Path)
    ap.add_argument("--from", dest="start", type=float, default=0.0)
    ap.add_argument("--to", dest="end", type=float)
    ap.add_argument("--title")
    ap.add_argument("--song", default="", help="name of the song, to compare designs of it in the viewer")
    ap.add_argument("--seed", type=int, default=0, help="another order of colours")
    ap.add_argument("--name", default="", help='"Title - Artist": as if the song had been recognised, for the LED screen')
    ap.add_argument("--no-save", action="store_true")
    a = ap.parse_args()
    from visualizer import recording

    from .check import report
    pictures = screen_writer(a.no_save)
    r = draw(Trace(a.trace), a.design, a.start, a.end, seed=a.seed, song=a.name.partition(" - ")[::2] if a.name else None,
             keep=pictures and (lambda t, p: pictures.add(p)))
    if not a.no_save:
        n = len(r["dmx"])
        frames = [r["ceiling"][i].tobytes() + r["triangle"][i].tobytes() + r["dmx"][i].tobytes() for i in range(n)]
        marks, last = [], None
        for row in r["log"]:
            if row[5] != last:
                last = row[5]
                marks.append([round(row[0] - a.start, 2), last.capitalize()])
        long = [a for a, b in zip(marks, [*marks[1:], [1e9]]) if b[0] - a[0] > 4]       # what is worth a label
        marks = [m for m, before in zip(long, [[0, ""], *long]) if m[1] != before[1]]
        root = a.out or recording.RECORDINGS
        title = a.title or f"{a.trace.stem} {a.design.replace(',', ' ')}"
        shutil.rmtree(root / recording.slug(title), ignore_errors=True)        # the same render again replaces it
        print("saved", recording.save(frames, title, (r["ceiling"].shape[1] * r["ceiling"].shape[2], r["triangle"].shape[1]),
                                      audio=a.audio, sections=marks, root=root, song=a.song, design=a.design if a.song else "",
                                      **{"screen": pictures} if pictures else {}, note="" if "," in a.design else f"{load(a.design).NAME}: {load(a.design).ABOUT}"))
    report(r)


if __name__ == "__main__":
    main()
