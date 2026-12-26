"""Scores a beat tracker the way the lights use it: on what it PREDICTS.

    python -m listen.bench.beats CORPUS [--engine new|old|module:Class]
           [--split dev|holdout] [--limit N] [--switches] [--jobs 2]

CORPUS holds audio/*.flac plus refs.json: {name: {split, genre, beats, downbeats}}.
Times are seconds. The reference comes from the full offline Beat This! model, so
a disagreement is not always the live tracker's mistake; clips where the offline
model itself is unsteady are left out when the corpus is made.

For every reference beat r we ask where the grid, as it stood LEAD seconds before
r, said the nearest beat would be. Lights have to be sent early, so a tracker that
only recognises beats after they happen scores nothing.
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from ..types import HOP, SR, Grid

LEAD = 0.08          # how far ahead the lights need to know
TOL = 0.05           # closer than this looks on the beat
SETTLE = 4.0         # clips are also scored from here on, after settling


class Old:
    """The current engine: soundserver's own AudioAnalyzer, stepped by hand on audio time."""

    def __init__(self):
        import logging
        import queue
        import types

        logging.disable(logging.WARNING)
        import soundserver
        self.now = 100.0                      # the old code treats t = 0 as "never"
        soundserver.time = types.SimpleNamespace(perf_counter=lambda: self.now, sleep=time.sleep,
                                                 time=time.time, monotonic=time.monotonic)
        self.a = soundserver.AudioAnalyzer(queue.Queue(), soundserver.SharedState())
        self.n, bars = 0, self.a._structure.on_beat
        self.a._structure.on_beat = lambda kick: (bars(kick), setattr(self, "n", self.n + 1))

    def push(self, x, t):
        self.now = t + 100.0
        self.a._process(np.asarray(x, np.float32))

    def grid(self, t):
        c = self.a._clock
        if c.period <= 0:
            return Grid()
        return Grid(t=t - c.beat_phase(t + 100.0) * c.period, period=c.period, index=self.n,
                    beat_in_bar=int(self.a._structure.beat_in_bar), confidence=float(c.confidence))


def engine(name: str):
    if name == "old":
        return Old()
    if name == "new":
        name = "listen.beats:BeatTracker"
    mod, cls = name.split(":")
    return getattr(importlib.import_module(mod), cls)()


def track(eng, audio, told=None):
    """Runs a tracker over audio. Returns one row per push and the CPU it used."""
    rows, cpu = np.zeros((len(audio) // HOP, 7)), 0.0
    for i in range(len(rows)):
        t = (i + 1) * HOP / SR
        c = time.process_time()
        eng.push(audio[i * HOP:(i + 1) * HOP], t)
        if told is not None and t > told:
            told = eng.next_song()
        g = eng.grid(t)
        cpu += time.process_time() - c
        rows[i] = t, g.t, g.period, g.beat_in_bar, g.beats_per_bar, g.confidence, g.bar_confidence
    return rows, cpu / (len(audio) / SR)


def judge(rows, beats, downs, start=0.0):
    """Per reference beat: (time, error s, tempo ratio, right bar place?, confidence, is downbeat)."""
    out = []
    period = np.gradient(beats)
    isdown = np.array([np.min(np.abs(downs - b)) < 0.03 if len(downs) else False for b in beats])
    for b, p, d in zip(beats, period, isdown):
        i = int((b - LEAD) * SR / HOP) - 1
        if b < start + LEAD + 0.05 or i < 0 or i >= len(rows):
            continue
        _, gt, gp, bib, bpb, conf, _ = rows[i]
        if gp <= 0:
            out.append((b, 9.0, 0.0, 0, 0.0, d))
            continue
        k = round((b - gt) / gp)
        out.append((b, gt + k * gp - b, p / gp, int((bib + k) % max(1, bpb) == 0), conf, d))
    return np.array(out, dtype=float).reshape(-1, 6)


def summarise(j, t0=0.0):
    """j: judge() rows. Times to lock are measured from t0."""
    ok = np.abs(j[:, 1]) < TOL
    tempo = np.abs(j[:, 2] - 1) < 0.04
    good = ok & tempo                         # right tempo AND on the beat
    r = {}
    run = [i for i in range(len(good) - 3) if good[i:i + 4].all()]
    r["lock_s"] = float(j[run[0], 0] - t0) if run else None
    late = j[:, 0] > t0 + SETTLE
    r["on_beat"] = float(good[late].mean()) if late.any() else 0.0
    r["octave"] = float((np.minimum(np.abs(j[:, 2] - 2), np.abs(j[:, 2] - 0.5)) < 0.08)[late].mean()) if late.any() else 0.0
    dn = j[:, 5] > 0
    bar = good & (j[:, 3] > 0)
    r["on_bar"] = float(bar[late & dn].mean()) if (late & dn).any() else None
    di = np.flatnonzero(dn)
    runs = [k for k in range(len(di) - 1) if bar[di[k]] and bar[di[k + 1]]]
    r["bar_lock_s"] = float(j[di[runs[0]], 0] - t0) if runs else None
    sure = late & (j[:, 4] > 0.6)
    r["sure"] = float(sure.sum() / max(1, late.sum()))
    r["sure_right"] = float(ok[sure].mean()) if sure.any() else None
    e = j[good & late, 1] * 1000
    r["late_ms"] = float(np.median(e)) if len(e) else None
    r["jitter_ms"] = float(np.percentile(np.abs(e - np.median(e)), 90)) if len(e) else None
    return r


def _load(corpus, name):
    import soundfile as sf
    x, sr = sf.read(Path(corpus) / "audio" / f"{name}.flac", dtype="float32")
    assert sr == SR
    return x


def _clip(job):
    corpus, eng, name, ref, other, ref2, told = job
    import torch
    torch.set_num_threads(1)
    x = _load(corpus, name)
    beats, downs, t0 = np.array(ref["beats"]), np.array(ref["downbeats"]), 0.0
    if other:                                 # 30 s of this, then a hard cut to the other
        t0 = 30.0
        x = np.concatenate([x[:int(t0 * SR)], _load(corpus, other)[:int(45 * SR)]])
        beats, downs = np.array(ref2["beats"]) + t0, np.array(ref2["downbeats"]) + t0
        ref = ref2
    beats = beats[beats < len(x) / SR]
    rows, cpu = track(engine(eng), x, None if told is None else t0 + told)
    return {"name": name + (f" > {other}" if other else ""), "genre": ref["genre"], "cpu": cpu,
            "bpm": 60 / float(np.median(np.diff(beats))), **summarise(judge(rows, beats, downs, t0), t0)}


def table(rs):
    med = lambda k, q=50: (np.percentile([r[k] if r[k] is not None else 99 for r in rs], q))  # noqa: E731
    mean = lambda k: np.mean([r[k] for r in rs if r[k] is not None]) if any(r[k] is not None for r in rs) else float("nan")  # noqa: E731
    return (f"n {len(rs):3d} | on beat {mean('on_beat'):.0%} (worst quarter {np.mean(sorted(r['on_beat'] for r in rs)[:max(1, len(rs)//4)]):.0%}), "
            f"half/double tempo {mean('octave'):.0%} | bar right {mean('on_bar'):.0%} | "
            f"beat lock s: median {med('lock_s'):.1f} p90 {med('lock_s', 90):.1f} | bar lock s: median {med('bar_lock_s'):.1f} p90 {med('bar_lock_s', 90):.1f} | "
            f"sure {mean('sure'):.0%} of the time, then right {mean('sure_right'):.0%} | late {mean('late_ms'):+.0f} ms jitter {mean('jitter_ms'):.0f} ms | cpu {mean('cpu'):.0%} of a core")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--engine", default="new")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--switches", action="store_true", help="hard cuts from one song to the next")
    ap.add_argument("--told", type=float, help="with --switches: seconds after the cut at which a player reports it")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--each", action="store_true", help="print every clip")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    refs = json.loads((Path(a.corpus) / "refs.json").read_text())
    names = [n for n, r in sorted(refs.items()) if r["split"] == a.split]
    if a.limit:
        names = names[::max(1, len(names) // a.limit)][:a.limit]
    step = max(1, len(names) // 3)
    jobs = [(a.corpus, a.engine, n, refs[n], m, refs.get(m), a.told) for i, n in enumerate(names)
            for m in [names[(i + step) % len(names)] if a.switches else None]]
    with ProcessPoolExecutor(a.jobs) as ex:
        rs = list(ex.map(_clip, jobs))
    if a.each:
        for r in sorted(rs, key=lambda r: r["on_beat"]):
            print({k: round(v, 2) if isinstance(v, float) else v for k, v in r.items()})
    for g in sorted({r["genre"] for r in rs}):
        print(f"{g:12s}", table([r for r in rs if r["genre"] == g]))
    print(f"{'ALL':12s}", table(rs))
    if a.json:
        a.json.write_text(json.dumps(rs))


if __name__ == "__main__":
    sys.exit(main())
