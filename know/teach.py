"""Teaches the judge in moments.py what a drop is, and says how good it is.

    python -m know.teach MEASURED MARKED.json [--test MARKED.json] [--save]

MEASURED: a folder with <song>.npz as measure.py writes them. MARKED: {song: {"drops": [[seconds, ...]], "maybe": [seconds]}},
several times for one drop where its pick-up and its first full beat both are right; what is under "maybe" counts neither way.
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from choreo.songs.measure import FLOOR, RATE, load

from .beats import track
from .moments import SURE, Judge, Song, attacks, choose

EXACT = 0.05            # s: a drop found this close to the marked time is found
FOLDS, SEEDS = 6, 4
TREES, DEPTH, RATE_, SOFT, SOME, FEW = 160, 3, 0.07, 3.0, 0.7, 0.3
WEIGHT = 8.0            # one drop counts as much as this many other moments


def read(path):
    try:
        return load(path)
    except KeyError:                    # only what is needed here
        with np.load(path) as z:
            return {k: z[k].astype(np.float32) * 0.4 + FLOOR if k in ("fine", "kick") else json.loads(str(z[k])) if k == "about" else z[k] for k in z.files}


def table(job):
    """(song, times, names, evidence) of everything in a song that could be a drop"""
    name, path = job
    d = read(path)
    s = Song(d, track(d["beat"][:, 0], d["beat"][:, 1], attacks(d), d["about"]["seconds"]))
    c = s.moments()
    e = s.evidence(c)
    return name, c / RATE, list(e), np.stack(list(e.values()), 1)


def marks(t, marked):
    """(is it a drop, may it teach that something isn't one) for each time"""
    near = lambda x, all_: min((abs(x - z) for z in all_), default=99)        # noqa: E731
    drops = [z for one in marked["drops"] for z in one]
    yes = np.array([near(x, drops) <= EXACT for x in t])
    return yes, np.array([near(x, drops) > 0.07 and near(x, marked["maybe"]) > 3 for x in t]) & ~yes


def grow(x, y, w, seed):
    """Gradient boosting for a yes or no."""
    rng = np.random.default_rng(seed)
    limits = [np.unique(np.quantile(x[:, j], np.linspace(0, 1, 33)[1:-1])) for j in range(x.shape[1])]
    bins = np.stack([np.searchsorted(q, x[:, j], "left") for j, q in enumerate(limits)], 1)
    start = float(np.log((w * y).sum() / (w * (1 - y)).sum()))
    f, trees = np.full(len(x), start), []
    for _ in range(TREES):
        p = 1 / (1 + np.exp(-f))
        g, h = w * (y - p), w * p * (1 - p)
        cols = rng.choice(x.shape[1], max(1, int(x.shape[1] * FEW)), False)
        tree = []

        def branch(rows, depth):
            me, a, b = len(tree), g[rows].sum(), h[rows].sum()
            tree.append([-1, 0, 0, 0, RATE_ * a / (b + SOFT)])
            best = (1e-3, 0, 0)
            for j in cols if depth < DEPTH else ():
                left, small = (np.cumsum(np.bincount(bins[rows, j], v[rows], len(limits[j]) + 1))[:-1] for v in (g, h))
                if len(left):
                    gain = left ** 2 / (small + SOFT) + (a - left) ** 2 / (b - small + SOFT) - a * a / (b + SOFT)
                    gain[(small < 0.2) | (b - small < 0.2)] = 0
                    if gain.max() > best[0]:
                        best = (gain.max(), j, int(gain.argmax()))
            if best[0] > 1e-3:
                _, j, k = best
                low = bins[rows, j] <= k
                tree[me][:4] = j, limits[j][k], branch(rows[low], depth + 1), branch(rows[~low], depth + 1)
            return me

        branch(np.flatnonzero(rng.random(len(x)) < SOME), 0)
        trees.append(tree)
        f += Judge([str(i) for i in range(x.shape[1])], np.array([tree]), 0.0).score({str(i): x[:, i] for i in range(x.shape[1])})
    return start, trees


def teach(tables, marked):
    x, y, use = [], [], []
    for name, t, _, e in tables:
        yes, no = marks(t, marked[name])
        x.append(e)
        y.append(yes)
        use.append(yes | no)
    x, y, use = np.concatenate(x), np.concatenate(y).astype(float), np.concatenate(use)
    got = [grow(x[use], y[use], np.where(y[use] > 0, WEIGHT, 1.0), s) for s in range(SEEDS)]
    size = max(len(t) for _, ts in got for t in ts)
    trees = np.array([t + [[-1, 0, 0, 0, 0]] * (size - len(t)) for _, ts in got for t in ts])
    trees[:, :, 4] /= SEEDS
    return Judge(tables[0][2], trees, float(np.mean([s for s, _ in got])))


def judged(results, marked, sure, say=False):
    """(found, how many there are, false ones, songs)"""
    found = must = false = 0
    for name, (t, score) in results.items():
        pick = [t[i] for i in choose(t, score, sure)]
        drops, maybe = marked[name]["drops"], marked[name]["maybe"]
        hit = [any(abs(p - z) <= EXACT for p in pick for z in one) for one in drops]
        wrong = [p for p in pick if not any(-0.7 < p - z < 2.5 for one in drops for z in one) and not any(abs(p - z) < 3 for z in maybe)]
        found, must, false = found + sum(hit), must + len(drops), false + len(wrong)
        if say and (wrong or not all(hit)):
            best = lambda one: max((float(s) for x, s in zip(t, score) if min(abs(x - z) for z in one) <= EXACT), default=-9.0)      # noqa: E731
            print(f"  {name}: missed {[(o[-1], round(best(o), 1)) for o, h in zip(drops, hit) if not h]}, false {[(round(float(p), 2), round(float(score[list(t).index(p)]), 1)) for p in wrong]}")
    return found, must, false, len(results)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("measured", type=Path)
    ap.add_argument("marked", type=Path)
    ap.add_argument("--test", type=Path)
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--say", action="store_true", help="name what is wrong")
    a = ap.parse_args()
    marked = json.loads(a.marked.read_text())
    test = json.loads(a.test.read_text()) if a.test else {}
    have = lambda m: [(n, a.measured / f"{n}.npz") for n in m if (a.measured / f"{n}.npz").exists()]          # noqa: E731
    with ProcessPoolExecutor(2) as ex:
        tables, tests = list(ex.map(table, have(marked))), list(ex.map(table, have(test)))
    ways = [[r for i, r in enumerate(tables) if i % FOLDS != f] for f in range(FOLDS)]
    with ProcessPoolExecutor(2) as ex:
        judges = list(ex.map(teach, [*ways, tables], [marked] * (FOLDS + 1)))
    show = lambda j, r: (r[1], j.score(dict(zip(r[2], r[3].T))))        # noqa: E731
    held_back = {r[0]: show(judges[i % FOLDS], r) for i, r in enumerate(tables)}
    for sure in (-2, -1.5, SURE, -0.5, 0, 1):
        print(f"score {sure}: found, of, false, songs, each song judged by one that never saw it:", *judged(held_back, marked, sure))
    judged(held_back, marked, SURE, a.say)
    if test:
        for sure in (-1.5, SURE, -0.5, 0):
            print(f"score {sure}, songs for the test only:", *judged({r[0]: show(judges[-1], r) for r in tests}, test, sure, a.say and sure == SURE))
    if a.save:
        judges[-1].save()


if __name__ == "__main__":
    main()
