"""Everything the listening engine heard in a song, saved once, so that designs can be
rendered over and over without listening again.

    python -m choreo.trace song.wav out.npz [--start S] [--seconds N] [--drops 54.2,120]

--drops marks drops as known in advance (seconds in the file), as they are for songs in the
library; without it the designs only learn of a drop when it is heard.
"""
from __future__ import annotations

import argparse
import dataclasses
import math
from pathlib import Path

import numpy as np

from listen.types import HOP, SR, Grid, Hit, Levels, Section

from .music import Heard

KINDS = ("kick", "snare", "hat")
SECTIONS = ("steady", "breakdown", "build", "drop")
GRID = ("t", "period", "index", "beat_in_bar", "beats_per_bar", "confidence", "bar_confidence")
LEVELS = ("bass", "mid", "high", "loudness", "energy", "silent")
SECTION = ("since", "build", "drop_t", "drop_confidence")


def listen(x, progress=None) -> dict:
    """x: mono 44.1 kHz. Runs the real listeners on it, a few times faster than real time."""
    from listen.beats import BeatTracker
    from listen.hits import HitDetector
    from listen.levels import LevelMeter
    from listen.sections import SectionTracker
    beats, hits, meter, sections = BeatTracker(), HitDetector(), LevelMeter(), SectionTracker()
    n = len(x) // HOP
    g, lv, sc, found = np.zeros((n, 7)), np.zeros((n, 6), np.float32), np.zeros((n, 5)), []
    for i in range(n):
        b, t = x[i * HOP:(i + 1) * HOP], (i + 1) * HOP / SR
        beats.push(b, t)
        grid = beats.grid(t)
        g[i] = [getattr(grid, k) for k in GRID]
        meter.push(b, t)
        lv[i] = [getattr(meter.levels, k) for k in LEVELS]
        found += [(i, KINDS.index(h.kind), h.t, h.strength) for h in hits.push(b, t)]
        sections.push(b, t, grid)
        s = sections.section
        sc[i] = [SECTIONS.index(s.kind)] + [getattr(s, k) for k in SECTION]
    return {"grid": g, "levels": lv, "section": sc, "hits": np.array(found, float).reshape(-1, 4)}


class Trace:
    def __init__(self, path):
        z = np.load(path)
        self.grid, self.levels, self.section, self.hits = (z[k] for k in ("grid", "levels", "section", "hits"))
        self.drops = z["drops"] if "drops" in z else np.zeros(0)
        self.seconds = len(self.grid) * HOP / SR
        self.next = 0

    def at(self, t: float, late: float = 0.0) -> Heard:
        """What was known at t - late, asked in order of time."""
        i = min(len(self.grid) - 1, int((t - late) * SR / HOP) - 1)
        if i < 0:
            return Heard()
        g = Grid(*self.grid[i, :2], int(self.grid[i, 2]), int(self.grid[i, 3]), int(self.grid[i, 4]), *self.grid[i, 5:], "live")
        lv = Levels(*(float(v) for v in self.levels[i, :5]), bool(self.levels[i, 5]))
        sc = self.section[i]
        new = []
        while self.next < len(self.hits) and self.hits[self.next, 0] <= i:
            _, k, at, strength = self.hits[self.next]
            new.append(Hit(float(at), KINDS[int(k)], float(strength)))
            self.next += 1
        to = min((d - t for d in self.drops if d > t), default=math.inf)
        return Heard(g, lv, Section(SECTIONS[int(sc[0])], *(float(v) for v in sc[1:])), tuple(new),
                     to / g.period if g.period > 0 else math.inf)


def known(trace: dict, drops) -> dict:
    """The trace of a song whose drops are on record: they arrive exactly on time."""
    trace = dict(trace, drops=np.array(sorted(drops), float))
    sc = trace["section"].copy()
    for d in trace["drops"]:
        i = int(d * SR / HOP)
        end = i + int(8 * SR / HOP)
        sc[i:, 3] = d
        sc[i:end, 0] = SECTIONS.index("drop")
    trace["section"] = sc
    return trace


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("song", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--start", type=float, default=0)
    ap.add_argument("--seconds", type=float, default=0)
    ap.add_argument("--drops", default="")
    a = ap.parse_args()
    import soundfile as sf
    import soxr
    x, sr = sf.read(a.song, dtype="float32", always_2d=True)
    x = x.mean(1)[int(a.start * sr):]
    x = x[:int(a.seconds * sr)] if a.seconds else x
    tr = listen(np.ascontiguousarray(x if sr == SR else soxr.resample(x, sr, SR), np.float32))
    if a.drops:
        tr = known(tr, [float(d) for d in a.drops.split(",")])
    a.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(a.out, **tr)
    print(f"{a.out}: {len(tr['grid']) * HOP / SR:.0f} s, {len(tr['hits'])} hits, "
          f"drops heard at {sorted({round(float(d), 1) for d in tr['section'][:, 3] if d >= 0})}")


if __name__ == "__main__":
    main()
