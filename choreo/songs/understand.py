"""From what learn.py wrote to what a show is drawn from (data/<song>.json, see tune.py).

    python -m choreo.songs.understand learned/rising-tides.zip rising_tides "Levity, Blanke" "Rising Tides"

Finds the steady grid, the bars, the parts and the notes. It prints what it is unsure of: read that,
look at the curves, and correct by hand (--bpm, --bar1) before a show is made.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from listen.beat_net import FPS
from listen.types import SR

from .measure import EDGES, FINE, KINDS, NOTES, load

RATE = SR / FINE                                # of the fine spectrum
MIDS = EDGES[1:-1]


def rises(db, back=3):
    """How much louder each band got within 15 ms, 0 when it didn't."""
    up = np.zeros_like(db)
    up[back:] = np.maximum(0, db[back:] - db[:-back])
    return up


def attacks(d):
    """One curve: how much starts at each moment (at RATE)."""
    fine = np.maximum(d["fine"], d["fine"].max() - 60)
    return rises(fine).mean(1)


def _line(curve, rate, period, seconds):
    """The best phase of beats with that period on the curve, and how much of it they catch."""
    t = np.arange(0, seconds - period, period)
    phases = np.arange(0, period, max(0.004, 1 / rate))
    at = ((t[None] + phases[:, None]) * rate)
    v = np.interp(at.ravel(), np.arange(len(curve)), curve).reshape(at.shape).mean(1)
    i = int(v.argmax())
    return v[i], phases[i]


def grid(d, bpm=None):
    """(bpm, time of a beat, score per tempo): one steady tempo for the whole song."""
    seconds = d["about"]["seconds"]
    beat = 1 / (1 + np.exp(-d["beat"][:, 0]))
    if bpm is None:
        tries = np.arange(64, 186, 0.1)
        got = np.array([_line(beat, FPS, 60 / b, seconds)[0] for b in tries])
        got *= np.exp(-0.5 * (np.log2(tries / 135) / 0.9) ** 2)            # of tempos in 2:1, the usual one
        bpm = tries[got.argmax()]
    fine = attacks(d)
    fine = np.minimum(fine, np.quantile(fine, 0.995))
    hear = np.interp(np.arange(len(fine)) / RATE * FPS, np.arange(len(beat)), beat)
    curve = fine * (0.05 + np.convolve(hear, np.ones(9) / 9, "same"))      # attacks where beats were heard
    tries = np.arange(bpm - 0.3, bpm + 0.3, 0.005)
    got = [_line(curve, RATE, 60 / b, seconds) for b in tries]
    i = int(np.argmax([g[0] for g in got]))
    return round(float(tries[i]), 3), got[i][1]


def bar(d, bpm, beat0, beats=4):
    """Seconds of the first downbeat at or after 0, and how clear it is (1 = no other beat comes close)."""
    down = 1 / (1 + np.exp(-d["beat"][:, 1]))
    p = 60 / bpm
    score = [_at(down, np.arange(beat0 + k * p, d["about"]["seconds"] - 0.1, beats * p)) for k in range(beats)]
    k = int(np.argmax(score))
    rest = sorted(score)[-2]
    return (beat0 + k * p) % (beats * p), 1 - rest / max(score[k], 1e-9)


def _at(curve, t):
    return float(np.interp(t * FPS, np.arange(len(curve)), curve).mean())


def peaks(curve, rate, least, apart):
    """Times of the peaks above `least`, no two closer than `apart` seconds (the stronger stays)."""
    i = np.flatnonzero((curve[1:-1] > curve[:-2]) & (curve[1:-1] >= curve[2:]) & (curve[1:-1] > least)) + 1
    keep, taken = [], np.zeros(len(curve) + 1, bool)
    w = int(apart * rate)
    for k in i[np.argsort(-curve[i])]:
        if not taken[max(0, k - w):k + w + 1].any():
            keep.append(k)
            taken[k] = True
    return np.array(sorted(keep), int)


def notes(d, bpm, bar1):
    """{lane: [[seconds, strength], ...]}"""
    fine, step = d["fine"], 60 / bpm / 4
    up = rises(np.maximum(fine, fine.max() - 60))
    out = {}
    for lane, kind, band in (("kick", 0, MIDS < 160), ("snare", 1, MIDS > 1500)):
        h = d["hits"][d["hits"][:, 1] == kind]
        curve = d["kick"][:, 0] if lane == "kick" else None
        curve = rises(np.maximum(curve, curve.max() - 50)[:, None])[:, 0] if lane == "kick" else up[:, band].mean(1)
        t = []
        for a, _, v in h:                                   # the attack itself, within 30 ms of what the ear said
            i = int(a * RATE)
            lo = max(0, i - 6)
            t.append([(lo + int(curve[lo:i + 7].argmax()) - 1.5) / RATE if len(curve[lo:i + 7]) else a, float(v)])
        out[lane] = t
    kicks = np.array([t for t, _ in out["kick"]] or [-9.0])
    drums = np.array(sorted([t for k in ("kick", "snare") for t, _ in out[k]]) or [-9.0])
    # bass that isn't a drum: the low notes' own rise, kicks taken out
    low = up[:, (MIDS > 45) & (MIDS < 420)].mean(1)
    out["wub"] = _lane(low, 2.2, 0.09, kicks)
    # everything that sings or plays: new notes in the pitch picture, drums taken out
    n = d["notes"]
    n = np.maximum(n, n.max() - 55)
    new = np.maximum(0, n[2:] - n[:-2])
    tone = np.sort(new[:, (NOTES > 52) & (NOTES < 100)], 1)[:, -6:].mean(1)          # a few notes, not all of them
    fast = np.interp(np.arange(len(fine)) / RATE * FPS - 1, np.arange(len(tone)), tone)
    mid = up[:, (MIDS > 280) & (MIDS < 4200)].mean(1)
    out["lead"] = _lane(np.sqrt(mid * fast), 2.6, 0.09, drums)
    grid_ = lambda t: bar1 + round((t - bar1) / (step / 6)) * step / 6      # noqa: E731 - sixteenths, triplets and their halves
    for lane, v in out.items():
        out[lane] = sorted([round(grid_(t) if abs(grid_(t) - t) < 0.012 else t, 4), round(min(1.0, s), 2)] for t, s in v if t >= 0)
    return out | {"vocal": []}


def _lane(curve, least, apart, without):
    smooth = np.convolve(curve, [0.25, 0.5, 0.25], "same")
    local = np.convolve(smooth, np.ones(int(RATE)) / int(RATE), "same")
    i = peaks(smooth, RATE, 0, apart)
    i = i[smooth[i] > np.maximum(least, 1.8 * local[i])]
    t = (i - 1.5) / RATE
    ok = np.array([np.abs(without - x).min() > 0.035 for x in t], bool) if len(t) else np.zeros(0, bool)
    top = np.quantile(smooth[i], 0.95) if len(i) else 1.0
    return [[float(a), float(v / top)] for a, v in zip(t[ok], smooth[i][ok])]


def parts(d, bpm, bar1, beats=4):
    """[(seconds, name)]: where the sound changes at a bar line, named by what is heard."""
    b = 60 / bpm * beats
    fine = d["fine"]
    starts = np.arange(bar1, d["about"]["seconds"] - b * 0.6, b)
    look = np.array([fine[int(s * RATE):int((s + b) * RATE)].mean(0) for s in starts])
    low, all_ = look[:, MIDS < 120].mean(1), look.mean(1)
    top_low, top = np.quantile(low, 0.9), np.quantile(all_, 0.9)
    novelty = np.zeros(len(look))
    for i in range(2, len(look) - 1):
        a, c = look[max(0, i - 4):i].mean(0), look[i:i + 4].mean(0)
        novelty[i] = np.sqrt(((a - c) ** 2).mean()) * (1.15 if i % 4 == 0 else 1)
    cut = [0] + [int(i) for i in peaks(novelty, 1, max(3.0, np.quantile(novelty, 0.7)), 3)]
    out = []
    for i, j in zip(cut, cut[1:] + [len(look)]):
        bass, loud = low[i:j].mean() > top_low - 7, all_[i:j].mean() > top - 5
        rising = j - i > 2 and all_[j - 2:j].mean() - all_[i:i + 2].mean() > 3
        out.append([round(float(starts[i]), 3), "drop" if bass and loud else "groove" if bass else "build" if loud or rising else "calm"])
    return out


def understand(d, title, artists, bpm=None, bar1=None):
    bpm, beat0 = grid(d, bpm)
    first, clear = bar(d, bpm, beat0) if bar1 is None else (bar1, 1.0)
    return {"title": title, "artists": artists, "seconds": round(d["about"].get("duration") or d["about"]["seconds"], 3), "bpm": bpm, "beat": 60 / bpm, "bar1": round(float(first), 4),
            "beats": 4, "parts": parts(d, bpm, first), "marks": [], "phrases": [], "wobble": [], "lanes": notes(d, bpm, first)}, clear


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("slug")
    ap.add_argument("artists")
    ap.add_argument("title")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--bar1", type=float)
    a = ap.parse_args()
    out, clear = understand(load(a.file), a.title, [x.strip() for x in a.artists.split(",")], a.bpm, a.bar1)
    to = Path(__file__).with_name("data") / f"{a.slug}.json"
    to.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{to}\n{out['bpm']} bpm, bar 1 at {out['bar1']} s" + ("" if clear > 0.25 else "   ! which beat starts the bar is unclear"))
    print("notes:", {k: len(v) for k, v in out["lanes"].items()})
    print("parts:", *[f"{t:.1f} {n}" for t, n in out["parts"]], sep="\n  ")


if __name__ == "__main__":
    main()
