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

from .design import SURFACES, Look, load
from .music import Reader
from .room import ROOM, Rig
from .score import Conductor
from .trace import Trace

FPS = 40


def draw(trace: Trace, pick: str, start=0.0, end=None, fps=FPS, seed=0):
    """Returns the frames as bytes and what the check needs to know."""
    from dmx.fixtures import load_moving_heads
    look, reader, conductor, rig, fixtures = Look(pick), Reader(), Conductor(seed), Rig(), load_moving_heads()
    first, count = ROOM["dmx_window"]["first"], ROOM["dmx_window"]["count"]
    end = min(end or trace.seconds, trace.seconds)
    ceiling, triangle, dmx, log, cost = [], [], [], [], dict.fromkeys(SURFACES, 0.0)
    for k in range(int(end * fps)):
        t = (k + 1) / fps
        m = reader.read(t, trace.at(t))
        s = conductor.read(m)
        out = {}
        for name in SURFACES:
            c = time.perf_counter()
            out[name] = look.draw(name, m, s)
            cost[name] += time.perf_counter() - c
        rig.apply(out["movers"], fixtures, s.strobe, m.dt)
        buf = {0: bytearray(512)}
        for f in fixtures:
            f.finalize(m.dt)
            f.blit(buf)
        if t < start:
            continue
        ceiling.append((out["ceiling"] * 255 + 0.5).astype(np.uint8))
        triangle.append((out["triangle"] * 255 + 0.5).astype(np.uint8))
        dmx.append(np.frombuffer(bytes(buf[0][first - 1:first - 1 + count]), np.uint8))
        log.append((t, m.beat, m.bar, m.lock, m.bpm, s.mood, s.level, s.strobe, s.turn, s.colors.name, m.since_drop))
    n = max(1, int(end * fps))
    return {"ceiling": np.array(ceiling), "triangle": np.array(triangle), "dmx": np.array(dmx), "log": log, "fps": fps,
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
    ap.add_argument("--no-save", action="store_true")
    a = ap.parse_args()
    from visualizer import recording

    from .check import report
    r = draw(Trace(a.trace), a.design, a.start, a.end, seed=a.seed)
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
                                      note="" if "," in a.design else f"{load(a.design).NAME}: {load(a.design).ABOUT}"))
    report(r)


if __name__ == "__main__":
    main()
