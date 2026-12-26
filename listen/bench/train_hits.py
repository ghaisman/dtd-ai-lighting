"""Trains listen/hits.npz: the network that hears kicks, snares and hats.

    python -m listen.bench.train_hits DRUMS PASSAGES WORKDIR --out first.npz
    python -m listen.bench.train_hits DRUMS PASSAGES WORKDIR --songs SONGS --out a.npz
    python -m listen.bench.train_hits DRUMS PASSAGES WORKDIR --songs SONGS --first first.npz --out b.npz
    python -m listen.bench.train_hits DRUMS PASSAGES WORKDIR --join a.npz b.npz

a is better at kicks that share a beat with a clap, b at telling snares from kicks. The
last step makes one network of them that says the average of what they say.

DRUMS holds <kind>/*.flac one-shots (kick, snare, clap, hat, openhat, cymbal, 808, tom),
PASSAGES holds *.flac of music without drums. SONGS is a json file {path of a song: passages
to take from it}; teacher.py labels those.
Needs torch; running the result does not.
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from ..hits import AGE, HISTORY, INPUTS, REFRACTORY, Reference, scaled, spectra
from ..types import HOP, SR
from .mixes import Samples, mix

YOUNGEST = (0.008, 0.007, 0.004)     # a hit must be recognised once it is this old
OPEN = 2 * HOP / SR                  # and stays "new" for two pushes
SECONDS = 20.0
THRESHOLD = (0.7, 0.7, 0.75)         # of the joined network, for kick, snare, hat


def example(samples, rng):
    """Inputs and targets of one made-up clip."""
    kind, n = rng.random(), int(SECONDS * SR)
    if kind < 0.03:                              # hiss and hum
        x = 0.1 * rng.standard_normal(n) + rng.uniform(0, 0.5) * np.sin(2 * np.pi * rng.choice([50, 60]) * np.arange(n) / SR)
        hits = np.zeros((0, 4))
    elif kind < 0.1:
        x, hits = samples.passage(n, rng) * 0.1, np.zeros((0, 4))
    else:
        m = mix(samples, rng, SECONDS)
        x, hits = m.audio, m.hits
    return targets(x, hits, rng)


def targets(x, hits, rng):
    """Inputs and targets at a random volume: [n, INPUTS], [n, 3 kinds, (new, counts, age, level)]."""
    gain = np.full(len(x), rng.uniform(-45, 0), np.float32)
    if rng.random() < 0.2:
        gain[int(rng.uniform(0.2, 0.8) * len(x)):] += rng.uniform(-20, 20)
    x = x * 10 ** (gain / 20) + 10 ** (rng.uniform(-90, -65) / 20) * rng.standard_normal(len(x))
    db, loud = spectra(np.concatenate([np.zeros(HISTORY), x]).astype(np.float32))
    ref, follow = np.zeros(len(db)), Reference()
    for i, v in enumerate(loud):
        ref[i] = follow.step(v)
    y = np.zeros((len(db), 3, 4), np.float32)
    y[:, :, 1] = 1
    ends = (np.arange(len(db)) + 1) * HOP / SR
    for t, k, level, sure in hits[np.argsort(hits[:, 3])]:        # audible ones last, they win
        k, first = int(k), int(t * SR / HOP)
        for i in range(max(0, first - (0 if sure else 1)), min(len(db), first + 5)):
            age = ends[i] - t
            if not sure:
                y[i, k] = 0, 0, 0, 0
            elif age < YOUNGEST[k]:
                y[i, k, 1] = 0
            elif age <= YOUNGEST[k] + OPEN:
                y[i, k] = 1, 1, age / AGE, (level + gain[min(len(x) - 1, int(t * SR))] - ref[i]) / 15
            elif age < YOUNGEST[k] + OPEN + 0.012 and y[i, k, 0] == 0:
                y[i, k, 1] = 0
    return scaled(db, ref[:, None]).astype(np.float32), y


def _song(job):
    """Passages of one real song. How loud its drums are is not known (nan)."""
    import soundfile as sf
    import torch
    from .teacher import Teacher
    torch.set_num_threads(1)
    path, count, first, seed = job
    x, rate = sf.read(path, dtype="float32", always_2d=True)
    x, n, rng, out = x.mean(1), int(SECONDS * SR), np.random.default_rng(seed), []
    if rate != SR or len(x) < 2 * n:
        return out
    for a in rng.integers(0, len(x) - 2 * n + 1, count):
        z = x[a:a + 2 * n]
        if z.std() < 0.01:
            continue
        z = z * 0.1 / z.std()
        h = Teacher(first).hits(z)
        h = np.stack([h[:, 0], h[:, 1], np.full(len(h), np.nan), h[:, 2]], 1)
        for part in (0, 1):
            mine = h[(h[:, 0] >= part * SECONDS) & (h[:, 0] < (part + 1) * SECONDS)] - [part * SECONDS, 0, 0, 0]
            f, y = targets(z[part * n:(part + 1) * n], mine, rng)
            if not first:
                y[:, 1, 1] = 0                   # snares were not labelled
            out.append((f.astype(np.float16), y.astype(np.float16)))
    return out


def _chunk(job):
    drums, passages, seed, count = job
    s, rng = Samples(drums, passages), np.random.default_rng(seed)
    xs, ys = zip(*(example(s, rng) for _ in range(count)))
    return np.stack(xs).astype(np.float16), np.stack(ys).astype(np.float16)


def make(drums, passages, clips, seed):
    jobs = [(drums, passages, seed + i, 25) for i in range(clips // 25)]
    with ProcessPoolExecutor(2) as ex:
        parts = list(ex.map(_chunk, jobs))
    return np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts])


def make_real(songs, first):
    jobs = [(p, c, first, i) for i, (p, c) in enumerate(json.loads(Path(songs).read_text()).items())]
    with ProcessPoolExecutor(2) as ex:
        got = [z for part in ex.map(_song, jobs) for z in part]
    return np.stack([g[0] for g in got]), np.stack([g[1] for g in got])


def build(units):
    import torch

    class Net(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.inp = torch.nn.Linear(INPUTS, units)
            self.gru = torch.nn.GRU(units, units, batch_first=True)
            self.out = torch.nn.Linear(units, 9)

        def forward(self, x, h=None):
            y, h = self.gru(torch.relu(self.inp(x)), h)
            return self.out(y), h
    return Net()


def loss_of(y, want):
    import torch
    import torch.nn.functional as F
    y = y.view(*y.shape[:2], 3, 3)               # (new, age, level) x kind
    new, counts, age, level = want.unbind(-1)
    hit = F.binary_cross_entropy_with_logits(y[:, :, 0], new, weight=counts * (1 + new), reduction="sum") / counts.sum()
    known = new * ~level.isnan()
    rest = (F.smooth_l1_loss(y[:, :, 1], age, reduction="none", beta=0.1) * new).sum() / (new.sum() + 1) \
        + (F.smooth_l1_loss(y[:, :, 2], level.nan_to_num(), reduction="none", beta=0.1) * known).sum() / (known.sum() + 1)
    return hit + 0.1 * rest, torch.stack([hit, rest]).detach()


def save(net, path, threshold):
    s = {k: v.detach().numpy() for k, v in net.state_dict().items()}
    np.savez(path, threshold=np.array(threshold), **{new: s[old].astype(np.float32) for new, old in {
        "in": "inp.weight", "in_b": "inp.bias", "gz": "gru.weight_ih_l0", "gh": "gru.weight_hh_l0",
        "gx_b": "gru.bias_ih_l0", "gh_b": "gru.bias_hh_l0", "out": "out.weight", "out_b": "out.bias"}.items()})


def thresholds(p, y):
    """Per kind, the threshold with the best F1. p: [clips, n, 3] likelihoods, y: targets."""
    out = []
    for k, rest in enumerate(REFRACTORY):
        best = (0.0, 0.5)
        gap = round(rest * SR / HOP)
        for thr in np.arange(0.3, 0.98, 0.04):
            found = false = must = 0
            for a, new, counts in zip(p[:, :, k], y[:, :, k, 0] > 0, y[:, :, k, 1] > 0):
                start = np.flatnonzero(new & ~np.r_[False, new[:-1]])
                fired, last = np.zeros(len(a) + 4, bool), -99
                for i in np.flatnonzero(a > thr):
                    if i - last >= gap:
                        fired[i], last = True, i
                must += len(start)
                found += sum(fired[i:i + 4].any() for i in start)
                false += (fired[:len(a)] & counts & ~new).sum()
            best = max(best, (2 * found / (found + false + must + 1e-9), float(thr)))
        out.append(best[1])
        print(f"threshold {best[1]:.2f}, F1 {best[0]:.3f}")
    return out


def join(paths, out):
    """Two networks side by side in one, their outputs averaged. Thresholds as the
    `real` and `hits` benches like them."""
    a, b = (np.load(p) for p in paths)
    n, m = len(a["in_b"]), len(b["in_b"])
    gate = lambda k: np.concatenate([np.block([[a[k][i * n:i * n + n], np.zeros((n, m))],  # noqa: E731
                                               [np.zeros((m, n)), b[k][i * m:i * m + m]]]) for i in range(3)])
    both = {k: gate(k) for k in ("gz", "gh")}
    both |= {k: np.concatenate([np.r_[a[k][i * n:i * n + n], b[k][i * m:i * m + m]] for i in range(3)]) for k in ("gx_b", "gh_b")}
    both |= {k: np.concatenate([a[k], b[k]]) for k in ("in", "in_b")}
    both |= {"out": np.concatenate([a["out"], b["out"]], 1) / 2, "out_b": (a["out_b"] + b["out_b"]) / 2}
    np.savez(out, threshold=np.array(THRESHOLD), **{k: v.astype(np.float32) for k, v in both.items()})


def main():
    import torch
    ap = argparse.ArgumentParser()
    ap.add_argument("drums")
    ap.add_argument("passages")
    ap.add_argument("workdir", type=Path)
    ap.add_argument("--songs")
    ap.add_argument("--first")
    ap.add_argument("--join", nargs=2)
    ap.add_argument("--clips", type=int, default=3000)
    ap.add_argument("--epochs", type=int, default=24)
    ap.add_argument("--units", type=int, default=96)
    ap.add_argument("--out", type=Path, default=Path(__file__).parents[1] / "hits.npz")
    a = ap.parse_args()
    if a.join:
        return join(a.join, a.out)
    data = a.workdir / f"hits_{a.clips}.npz"
    if not data.exists():
        x, y = make(a.drums, a.passages, a.clips, 1000)
        np.savez(data, x=x, y=y)
    made = np.load(data)
    sets = [(made["x"], made["y"])]
    if a.songs:
        data = a.workdir / ("real_snares.npz" if a.first else "real.npz")
        if not data.exists():
            x, y = make_real(a.songs, a.first)
            np.savez(data, x=x, y=y)
        real = np.load(data)
        sets.append((real["x"], real["y"]))
    x, y = (torch.from_numpy(np.concatenate(z)) for z in zip(*sets))
    torch.set_num_threads(1)
    torch.manual_seed(0)
    keep, songs = a.clips // 20, len(sets[0][0])  # clips held back to watch progress; where real songs start
    net, size, span = build(a.units), 64, 215
    opt = torch.optim.AdamW(net.parameters(), 5e-3, weight_decay=1e-3)
    use = torch.cat([torch.arange(keep, songs), torch.arange(songs, len(x)).repeat(2)])     # real ones twice
    steps = a.epochs * (len(use) // size) * (x.shape[1] // span)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, 4e-3, steps + 1)
    for e in range(a.epochs):
        order, total = use[torch.randperm(len(use))], torch.zeros(2)
        for b in range(0, len(order) - size + 1, size):
            bx, by, h = x[order[b:b + size]].float(), y[order[b:b + size]].float(), None
            for s in range(0, x.shape[1] - span + 1, span):
                out, h = net(bx[:, s:s + span], h)
                h = h.detach()
                loss, parts = loss_of(out, by[:, s:s + span])
                opt.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
                opt.step()
                plan.step()
                total += parts
        with torch.no_grad():
            check = loss_of(net(x[:keep].float())[0], y[:keep].float())[1]
        print(e, (total / (steps / a.epochs)).numpy().round(4), "held back", check.numpy().round(4), flush=True)
        save(net, a.out, (0.8, 0.8, 0.8))        # in case it is stopped
    with torch.no_grad():
        p = torch.sigmoid(net(x[:keep].float())[0][:, :, :3]).numpy()
    save(net, a.out, thresholds(p, sets[0][1][:keep]))


if __name__ == "__main__":
    main()
