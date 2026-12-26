"""Scores hits, levels and sections, old engine and new side by side.

    python -m listen.bench.reactive hits DRUMS PASSAGES [--engine new|old] [--clips 40]
    python -m listen.bench.reactive real CORPUS [--engine new|old]
    python -m listen.bench.reactive levels CORPUS [--engine new|old]
    python -m listen.bench.reactive sections CORPUS DROPS PASSAGES [--engine new|old] [--split dev|holdout]
    python -m listen.bench.reactive fit CORPUS DROPS PASSAGES GRIDS
    python -m listen.bench.reactive cpu CORPUS

hits: drum patterns over real passages (see mixes.py), every hit known.
real: how many beats of real house and techno get a kick.
levels: real tracks turned up and down, silence with hiss and hum, quiet passages.
sections: DROPS is a json file of drops marked by hand, {track: {"drops": [[seconds, ...]],
"maybe": [seconds]}} (several times for one drop: its pickup and its first full beat), and
then arrangements cut together from the 60 s clips that must or must not count as a drop.
"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from ..types import HOP, SR, Grid
from .mixes import KINDS, Samples, mix

JOBS = 2


class New:
    def __init__(self):
        from ..hits import HitDetector
        from ..levels import LevelMeter
        from ..sections import SectionTracker
        self.hits, self.meter, self.sections = HitDetector(), LevelMeter(), SectionTracker()

    def hear(self, x, t):
        return [(h.t, KINDS.index(h.kind), h.strength) for h in self.hits.push(x, t)]


class Old:
    """soundserver's AudioAnalyzer on audio time, as listen.bench.beats steps it."""

    def __init__(self):
        from .beats import Old as Stepper
        self.old = Stepper()

    def hear(self, x, t):
        self.old.push(x, t)
        s = self.old.a.shared.snapshot()
        return [(t, k, 1.0) for k, on in enumerate((s.is_kick, s.is_snare, s.is_hat)) if on]


def engine(name):
    return Old() if name == "old" else New()


def blocks(x):
    for i in range(len(x) // HOP):
        yield x[i * HOP:(i + 1) * HOP], (i + 1) * HOP / SR


# ── hits ──────────────────────────────────────────────────────────────
WINDOW = 0.05           # a report this close to when it was due (hit + usual lateness) is right


def match(want, got, lag):
    """Pairs hits with reports, nearest first, each used once."""
    d = np.abs(want[:, None] + lag - got[None])
    pairs = []
    while d.size and d.min() <= WINDOW:
        i, j = np.unravel_index(np.argmin(d), d.shape)
        pairs.append((i, j))
        d[i], d[:, j] = 9, 9
    return pairs


def _hits_clip(job):
    drums, passages, name, seed, over = job
    rng = np.random.default_rng(seed)
    m = mix(Samples(drums, passages), rng, 24.0, over=over)
    eng, got = engine(name), []
    for x, t in blocks(m.audio * 10 ** (rng.uniform(-25, 0) / 20)):
        got += [(t, *h) for h in eng.hear(x, t)]
    return m.hits, np.array(got, float).reshape(-1, 4), over         # reported at, t, kind, strength


def hits(a):
    """One line per kind. The usual lateness of each engine is allowed for before
    pairing, so a detector that is late but regular still gets its hits counted."""
    jobs = [(a.drums, a.passages, a.engine, 7000 + i, (-6, 0, 6, 12)[i % 4]) for i in range(a.clips)]
    with ProcessPoolExecutor(JOBS) as ex:
        clips = list(ex.map(_hits_clip, jobs))
    settle = 4.0
    for k, kind in enumerate(KINDS):
        lag = max(np.arange(0, 0.1, 0.01), key=lambda g: sum(len(match(w[w[:, 1] == k, 0], r[r[:, 2] == k, 0], g)) for w, r, _ in clips))
        for part in (None, -6, 0, 6, 12):
            must = found = false = 0
            late, off, strength = [], [], []
            for want, got, over in clips:
                if part is not None and over != part:
                    continue
                w, r = want[(want[:, 1] == k) & (want[:, 0] > settle)], got[(got[:, 2] == k) & (got[:, 0] > settle)]
                pairs = match(w[:, 0], r[:, 0], lag)
                hit = [(i, j) for i, j in pairs if w[i, 3]]
                must += int(w[:, 3].sum())
                found += len(hit)
                extra = set(range(len(r))) - {j for _, j in pairs}
                if kind == "hat":                                   # a snare is full of highs too
                    s = want[want[:, 1] < 2, 0]
                    extra = {j for j in extra if not len(s) or np.min(np.abs(s + lag - r[j, 0])) > WINDOW}
                false += len(extra)
                late += [r[j, 0] - w[i, 0] for i, j in hit]
                off += [r[j, 1] - w[i, 0] for i, j in hit]
                if len(hit) > 8 and np.std([w[i, 2] for i, _ in hit]) > 1:
                    x, y = [10 ** (w[i, 2] / 20) for i, _ in hit], [r[j, 3] for _, j in hit]
                    strength.append(np.corrcoef(x, y)[0, 1] if np.std(y) > 0 else 0.0)
            rec, prec = found / max(1, must), found / max(1, found + false)
            f1 = 2 * rec * prec / max(1e-9, rec + prec)
            where = "all mixes" if part is None else f"drums {part:+d} dB"
            line = f"{a.engine} {kind:5s} {where:12s} F1 {f1:.2f} (found {rec:.0%}, right {prec:.0%})"
            if part is None:
                late, off = np.array(late) * 1000, np.array(off) * 1000
                line += (f" | reported after {np.median(late):.0f} ms, p95 {np.percentile(late, 95):.0f}"
                         f" | Hit.t off by {np.median(off):+.1f} ms, p90 {np.percentile(np.abs(off - np.median(off)), 90):.1f}"
                         f" | strength follows loudness r = {np.mean(strength):.2f}")
            print(line)


def _real_clip(job):
    path, name = job
    import soundfile as sf
    eng, got = engine(name), []
    for x, t in blocks(sf.read(path, dtype="float32")[0]):
        got += [(h[0], h[1]) for h in eng.hear(x, t)]
    return np.array(got, float).reshape(-1, 2)


def real(a):
    """House and techno have a kick on nearly every beat, and the beats of the clips are known.
    Not every beat has one, so 100 % is not the goal; it is the same for both engines."""
    refs = json.loads((a.corpus / "refs.json").read_text())
    names = [n for n, r in sorted(refs.items()) if r["split"] == a.split and r["genre"] in ("house", "techno")]
    with ProcessPoolExecutor(JOBS) as ex:
        got = list(ex.map(_real_clip, [(a.corpus / "audio" / f"{n}.flac", a.engine) for n in names]))
    rows = []
    for n, g in zip(names, got):
        beats, kicks = np.array(refs[n]["beats"]), g[g[:, 1] == 0, 0]
        beats, kicks = beats[beats > 4], kicks[kicks > 4]
        pairs = max((match(beats, kicks, lag) for lag in np.arange(-0.05, 0.1, 0.01)), key=len)
        rows.append((len(pairs) / len(beats), len(pairs) / max(1, len(kicks))))
        print(f"  {n} {refs[n]['genre']:7s} beats with a kick {rows[-1][0]:4.0%}, kicks on a beat {rows[-1][1]:4.0%}"
              f", per minute: {', '.join(f'{(g[:, 1] == k).sum()} {kind}s' for k, kind in enumerate(KINDS))}")
    print(f"{a.engine}, {len(rows)} house and techno clips: beats with a kick {np.mean(rows, 0)[0]:.0%}, kicks on a beat {np.mean(rows, 0)[1]:.0%}")


# ── levels ────────────────────────────────────────────────────────────
def _levels(name, x):
    """[blocks, (bass, mid, high, silent)] as the engine shows them."""
    out = []
    if name == "old":
        old = Old()
        for b, t in blocks(x):
            old.old.push(b, t)
            s = old.old.a.shared.snapshot()
            low, mid, high = s.energy_low / 255, s.energy_mid / 255, s.energy_high / 255
            out.append((low, mid, high, max(low, mid, high) == 0))
    else:
        from ..levels import LevelMeter
        m = LevelMeter()
        for b, t in blocks(x):
            m.push(b, t)
            out.append((m.levels.bass, m.levels.mid, m.levels.high, m.levels.silent))
    return np.array(out, float)


def _true_bands(x):
    """Level in dB of the three bands in 23 ms steps around each block's end."""
    from scipy.signal import butter, sosfiltfilt
    out = []
    for lo, hi in ((25, 150), (150, 4000), (4000, 16000)):
        p = sosfiltfilt(butter(2, [lo, hi], "bp", fs=SR, output="sos"), x) ** 2
        c = np.concatenate([[0], np.cumsum(p, dtype=float)])
        e = (np.arange(len(x) // HOP) + 1) * HOP
        out.append(10 * np.log10((c[np.minimum(e + HOP, len(p))] - c[e - HOP]) / (2 * HOP) + 1e-9))
    return np.stack(out, 1)


def _levels_clip(job):
    path, name, seed = job
    import soundfile as sf
    rng = np.random.default_rng(seed)
    x = sf.read(path, dtype="float32", start=60 * SR, stop=100 * SR)[0]
    base, r, sec = _levels(name, x), {}, SR // HOP
    v, true = base[8 * sec:, :3], _true_bands(x)[8 * sec:]
    r["mean"], r["spread"] = v.mean(0), np.percentile(v, 90, 0) - np.percentile(v, 10, 0)
    fit = [[np.corrcoef(v[lag:, k], true[:len(v) - lag, k])[0, 1] if v[:, k].std() > 0 else 0 for lag in range(12)] for k in range(3)]
    r["fit"], r["lag"] = np.max(fit, 1), np.argmax(fit, 1) * HOP / SR * 1000
    d = np.diff(v, axis=0)
    r["flicker"] = ((np.abs(d[1:]) > 0.08) & (np.abs(d[:-1]) > 0.08) & (d[1:] * d[:-1] < 0)).sum(0) / (len(v) / sec)
    low = _levels(name, x * 0.01)                                   # 40 dB down
    r["quiet copy"] = np.abs(low - base)[8 * sec:, :3].mean()
    for step in (-20, -40, 20):
        g = 0.1 if step > 0 else 1.0
        y = x * g
        y[20 * SR:] *= 10 ** (step / 20)
        diff = np.abs(_levels(name, y) - base)[20 * sec:, :3].mean(1)
        diff = np.convolve(diff, np.ones(sec) / sec, "valid")       # one second averages
        bad = np.flatnonzero(diff > 0.1)
        r[f"step {step:+d}"] = 0.0 if not len(bad) else (bad[-1] + 1) / sec
    t = np.arange(20 * SR) / SR
    for hiss, hum in ((-70, -60), (-60, -50)):
        noise = (rng.standard_normal(len(t)) * 10 ** (hiss / 20) + 2 ** .5 * 10 ** (hum / 20) * (np.sin(2 * np.pi * 50 * t) + 0.4 * np.sin(2 * np.pi * 150 * t))).astype(np.float32)
        for label, y in (("after music", np.concatenate([x[:20 * SR], noise])), ("cold", np.concatenate([noise, noise]))):
            z = _levels(name, y)[23 * sec:]
            r[f"noise {hiss} {label}"] = (z[:, :3].max(), z[:, 3].mean())
    back = np.concatenate([noise, x[:5 * SR] * 0.1])                # music starts again over noise
    z = _levels(name, back)[20 * sec - 5:]
    first = np.flatnonzero(_true_bands(back)[20 * sec - 5:].max(1) > -45)
    lit = np.flatnonzero(z[:, :3].max(1) > 0.3)
    r["wakes"] = (lit[0] - first[0]) * HOP / SR if len(lit) and len(first) else 9.0
    pad = np.sin(2 * np.pi * 220 * t[:12 * SR]) * (1 + 0.3 * np.sin(2 * np.pi * 0.4 * t[:12 * SR])) + 0.3 * rng.standard_normal(12 * SR)
    y = np.concatenate([x[:20 * SR], (pad * 0.01 * np.abs(x).max()).astype(np.float32)])
    r["faint pad"] = _levels(name, y)[26 * sec:, :3].max(0)
    return r


def levels(a):
    songs = json.loads((a.corpus / "songs.json").read_text())
    names = [n for n, s in sorted(songs.items()) if s["split"] == a.split][::max(1, 36 // a.tracks)][:a.tracks]
    with ProcessPoolExecutor(JOBS) as ex:
        rs = list(ex.map(_levels_clip, [(a.corpus / "queries" / f"{n}.flac", a.engine, i) for i, n in enumerate(names)]))
    three = lambda k, f=np.mean: "/".join(f"{v:.2f}" for v in f([r[k] for r in rs], axis=0))  # noqa: E731
    print(f"{a.engine}, {len(rs)} tracks, bass/mid/high")
    print(f"  average level {three('mean')}, usual swing (p10 to p90) {three('spread')}")
    print(f"  follows the band's real level r = {three('fit')}, behind it by {'/'.join(f'{v:.0f}' for v in np.mean([r['lag'] for r in rs], 0))} ms")
    print(f"  flicker (jumps that reverse at once) per second {three('flicker')}")
    print(f"  same track 40 dB quieter: levels differ by {np.mean([r['quiet copy'] for r in rs]):.3f}")
    for s in ("step -20", "step -40", "step +20"):
        v = [r[s] for r in rs]
        print(f"  volume {s} dB mid-song: back to normal after median {np.median(v):.1f} s, worst {np.max(v):.1f} s")
    for k in [k for k in rs[0] if k.startswith("noise")]:
        print(f"  {k}: brightest {np.max([r[k][0] for r in rs]):.2f}, called silent {np.mean([r[k][1] for r in rs]):.0%} of the time")
    print(f"  music after noise lights up within median {np.median([r['wakes'] for r in rs]) * 1000:.0f} ms, worst {np.max([r['wakes'] for r in rs]) * 1000:.0f}")
    print(f"  faint pad 40 dB below the track: brightest {three('faint pad')}")


# ── sections ──────────────────────────────────────────────────────────
EARLY, LATE = 0.08, 0.3         # a drop reported this close to the marked time is right
TOO_LATE = 2.5                  # up to here it is the right drop, but useless for a flash on it


def _sections(name, x, grid=None):
    """Drops as [(reported at)], and the section kind after every block."""
    drops, kinds, last = [], [], None
    if name == "old":
        old = Old().old
        for b, t in blocks(x):
            old.push(b, t)
            if old.a._last_drop_t != last and last is not None:
                drops.append(t)
            last = old.a._last_drop_t
            kinds.append(old.a._structure.section)
    else:
        from ..sections import SectionTracker
        s = SectionTracker()
        for b, t in blocks(x):
            s.push(b, t, grid(t) if grid else Grid())
            if s.section.drop_t != last and last is not None:
                drops.append(t)
            last = s.section.drop_t
            kinds.append(s.section.kind)
    return drops, kinds


def _track(job):
    corpus, track, name, grids = job
    x = _audio(corpus, track)
    grid = _grids((corpus, track, grids)) if grids else None
    return _sections(name, x, grid and (lambda t: grid[min(len(grid), round(t * SR / HOP)) - 1]))[0], len(x) / SR


def _steady_bars(x, downs):
    """Longest run of bars that all have about the same amount of bass, as [first, last + 1]."""
    from scipy.signal import butter, sosfilt
    low = sosfilt(butter(4, 130, "lp", fs=SR, output="sos"), x) ** 2
    db = np.array([10 * np.log10(low[int(a * SR):int(b * SR)].mean() + 1e-9) for a, b in zip(downs, downs[1:])])
    ok = np.abs(db - np.percentile(db, 70)) < 4
    best = run = (0, 0)
    for i, good in enumerate(ok):
        run = (run[0], i + 1) if good and run[1] == i else (i, i + 1) if good else (0, 0)
        best = max(best, run, key=lambda r: r[1] - r[0])
    return best


def _riser(n, bars, beat, rng):
    """Noise sweeping up and a snare roll that doubles its speed twice."""
    from scipy.signal import butter, sosfilt
    from .mixes import synth
    y, noise = np.zeros(n, np.float32), rng.standard_normal(n)
    for i in range(16):                                            # band-passed noise, opening step by step
        a, b = i * n // 16, (i + 1) * n // 16
        f = 400 * 2 ** (i / 4)
        y[a:b] = sosfilt(butter(2, [f, 4 * f if 4 * f < 20000 else 20000], "bp", fs=SR, output="sos"), noise)[a:b] * 0.4 * (i + 1) / 16
    snare, t = synth("snare", rng), 0.0
    while t * SR < n - len(snare):
        a, done = int(t * SR), t * SR / n
        y[a:a + len(snare)] += snare * (0.2 + 0.6 * done)
        t += beat * (0.5 if done < 0.5 else 0.25 if done < 0.75 else 0.125)
    return y


ARRANGED = ("breakdown, build, drop", "breakdown, build, one beat of silence, drop", "real passage, build, drop",
            "one bar without bass", "two bars without bass", "volume +15 dB", "3 s pause", "cut to another track",
            "one boom in a breakdown", "mids return without bass", "bass fades in over 8 bars")
DROPS = 3                       # the first few of these have a drop, the others must not


def arrange(which, x, y, passage, bars, beat, rng):
    """Cuts track x into an arrangement. Returns audio and when it breaks down, builds and drops (seconds)."""
    from scipy.signal import butter, sosfilt
    from .mixes import synth
    bar = lambda a, n: x[int(bars[a] * SR):int(bars[a + n] * SR)]  # noqa: E731
    thin = sosfilt(butter(4, 250, "hp", fs=SR, output="sos"), x).astype(np.float32)
    top = lambda a, n: thin[int(bars[a] * SR):int(bars[a + n] * SR)]  # noqa: E731
    full, peak, end = bar(0, 8), np.abs(x).max(), bar(4, 6)
    if which < DROPS:
        quiet = 0.7 * top(0, 8)
        if which == 2:
            quiet = passage[:len(quiet)] / np.abs(passage).max() * 0.4 * peak
            quiet = sosfilt(butter(4, 200, "hp", fs=SR, output="sos"), quiet)
        rise = 0.7 * top(4, 4)
        rise = rise + _riser(len(rise), 4, beat, rng) * peak * 0.7
        if which == 1:
            rise[-int(beat * SR):] = 0
        parts, marks = [full, quiet, rise, end], (1, 2, 3)
    elif which in (3, 4):
        parts, marks = [full, top(0, which - 2), bar(which - 2, 6)], ()
    elif which == 5:
        parts, marks = [0.15 * full, 0.85 * full], ()
    elif which == 6:
        parts, marks = [full, np.zeros(3 * SR), end], ()
    elif which == 7:
        parts, marks = [full, y], ()
    elif which == 8:
        quiet = 0.7 * top(0, 8)
        boom = synth("808", rng) * peak
        a = len(quiet) // 2
        quiet[a:a + len(boom)] += boom[:len(quiet) - a]
        parts, marks = [full, quiet], (1,)
    elif which == 9:
        parts, marks = [full, 0.3 * top(0, 8), top(0, 8)], (1,)
    else:
        fade = np.linspace(0, 1, len(full)) ** 2
        parts, marks = [full, 0.8 * top(0, 4), 0.8 * top(0, 8) + fade * (full - 0.8 * top(0, 8)), end], (1,)
    starts = np.cumsum([0] + [len(p) for p in parts]) / SR
    return np.concatenate(parts).astype(np.float32), [starts[m] for m in marks]


def _arranged(job):
    corpus, name, track, other, known, seed = job
    import soundfile as sf
    refs = json.loads((corpus / "refs.json").read_text())
    rng, out = np.random.default_rng(seed), []
    x, y = (sf.read(corpus / "audio" / f"{n}.flac", dtype="float32")[0] for n in (track, other))
    downs = np.array(refs[track]["downbeats"])
    a, b = _steady_bars(x, downs)
    if b - a < 10:
        return []
    beat = float(np.median(np.diff(refs[track]["beats"])))
    c = _steady_bars(y, np.array(refs[other]["downbeats"]))
    y = y[int(refs[other]["downbeats"][c[0]] * SR):][:12 * SR]
    passage = sf.read(known[rng.integers(len(known))], dtype="float32")[0]
    while len(passage) < 20 * SR:
        passage = np.concatenate([passage, passage])
    for which in range(len(ARRANGED)):
        z, marks = arrange(which, x, y, passage, downs[a:b + 1], beat, rng)
        out.append((which, marks, len(z) / SR, *_sections(name, z)))
    return out


def sections(a):
    marked = json.loads(a.drops.read_text())
    songs = json.loads((a.corpus / "meta.json").read_text()) | json.loads((a.corpus / "songs.json").read_text())
    names = [n for n in sorted(marked) if songs[n].get("split", a.split) == a.split]
    names = names[::max(1, len(names) // a.tracks)]
    with ProcessPoolExecutor(JOBS) as ex:
        got = list(ex.map(_track, [(a.corpus, n, a.engine, a.grids) for n in names]))
    must = found = false = either = slow = 0
    late, hours = [], sum(s for _, s in got) / 3600
    for n, (drops, _) in zip(names, got):
        line, right = [], set()
        for times in marked[n]["drops"]:                           # a pickup and the first full beat both count
            hits = [(d - z, d) for d in drops for z in times if -EARLY <= d - z <= LATE]
            must += 1
            right |= {d for _, d in hits}
            if hits:
                found += 1
                late.append(hits[0][0])
            line.append(f"{times[-1]:.1f} {'found' if hits else 'missed'}")
        for d in set(drops) - right:
            behind = min((d - z for times in marked[n]["drops"] for z in times if d > z), default=99)
            if behind < TOO_LATE:
                slow += 1
                line.append(f"{d:.1f} too late by {behind:.1f} s")
                continue
            maybe = any(abs(d - z) < 3 for z in marked[n]["maybe"])
            either, false = either + maybe, false + (not maybe)
            line.append(f"{d:.1f} {'either way' if maybe else 'FALSE'}")
        print(f"  {songs[n]['title'][:30]:30s} {songs[n]['genre']:8s} {', '.join(line) or '-'}")
    print(f"{a.engine}, {len(names)} tracks, {hours:.1f} h: {found} of {must} drops found, {slow} found too late, {false} false ({false / hours:.1f} per hour), {either} where either answer is fine"
          + (f"; reported after median {np.median(late) * 1000:.0f} ms, p90 {np.percentile(late, 90) * 1000:.0f}" if late else ""))

    refs = json.loads((a.corpus / "refs.json").read_text())
    clips = [n for n, r in sorted(refs.items()) if r["split"] == a.split]
    clips = clips[::max(1, len(clips) // a.clips)]
    known = sorted(a.passages.glob("*.flac"))
    jobs = [(a.corpus, a.engine, n, clips[i - 1], known, i) for i, n in enumerate(clips)]
    with ProcessPoolExecutor(JOBS) as ex:
        rows = [r for clip in ex.map(_arranged, jobs) for r in clip]
    shown = {"breakdown": [], "build": [], "neither": []}
    for which, label in enumerate(ARRANGED):
        mine = [r for r in rows if r[0] == which]
        if which < DROPS:
            hit = [[d - r[1][2] for d in r[3] if -EARLY <= d - r[1][2] <= LATE] for r in mine]
            extra = sum(len(r[3]) for r in mine) - sum(map(len, hit))
            ms = [h[0] * 1000 for h in hit if h]
            print(f"  {label:45s} drop found in {sum(map(bool, hit))} of {len(mine)}, other drops {extra}"
                  + (f", after median {np.median(ms):.0f} ms, p90 {np.percentile(ms, 90):.0f}" if ms else ""))
            for r in mine:
                k, at = np.array(r[4]), lambda t: int(t * SR / HOP)  # noqa: E731
                shown["neither"] += [np.isin(k[at(8):at(r[1][0])], ("steady", "drop")).mean()]
                shown["breakdown"] += [(k[at(r[1][0] + 3):at(r[1][1])] == "breakdown").mean()]
                shown["build"] += [(k[at(r[1][1] + 3):at(r[1][2])] == "build").mean()]
        else:
            print(f"  {label:45s} false drop in {sum(bool(r[3]) for r in mine)} of {len(mine)}")
    print(f"  in those with a drop: full beat shown as such {np.mean(shown['neither']):.0%} of the time, "
          f"breakdown (3 s in) {np.mean(shown['breakdown']):.0%}, build (3 s in) {np.mean(shown['build']):.0%}")


# ── what the weights in sections.py come from ─────────────────────────
def _audio(corpus, name):
    import soundfile as sf
    path = corpus / "queries" / f"{name}.flac"
    return sf.read(path if path.exists() else corpus / "library" / f"{name}.wav", dtype="float32")[0]


def _grids(job):
    """The live beat grid at every block of a track, kept in a folder because it takes a while."""
    corpus, name, folder = job
    path = folder / f"{name}.npy"
    if not path.exists():
        from ..beats import BeatTracker
        b, rows = BeatTracker(), []
        for x, t in blocks(_audio(corpus, name)):
            g = b.grid(t)
            rows.append((g.t, g.period, g.index, g.beat_in_bar, g.beats_per_bar, g.confidence, g.bar_confidence))
            b.push(x, t)
        np.save(path, rows)
    return [Grid(r[0], r[1], *(int(v) for v in r[2:5]), *r[5:7]) for r in np.load(path)]


def _evidence_of(fine, grid):
    """(times, evidence) wherever four blocks in a row could be the start of a drop."""
    from .. import sections
    s, seen = sections.SectionTracker(), []
    weigh, now = s._evidence, [0.0]

    def note(*a):
        e = weigh(*a)
        if e is not None:
            seen.append((now[0], e))
        return e
    s._evidence, sections.FIRE = note, 1e9
    for i, row in enumerate(fine):
        now[0] = (i + 1) * HOP / SR
        s.feed(row, now[0], grid[i] if grid else Grid())
    if len(seen) < 4:
        return np.zeros(0), np.zeros((0, len(sections.WEIGHTS)))
    t, x = np.array([a for a, _ in seen]), np.array([b for _, b in seen])
    ok = t[3:] - t[:-3] < 3.5 * HOP / SR
    return t[3:][ok], (x[3:] + x[2:-1] + x[1:-2] + x[:-3])[ok] / 4


def _fine(x):
    from ..levels import SIZE, fine_bands
    x = np.pad(x, (SIZE - HOP, 0))
    return np.array([fine_bands(x[i:i + SIZE]) for i in range(0, len(x) - SIZE + 1, HOP)])


def _candidates(job):
    """A track's evidence, and that of things made from it that are no drops: volume up,
    a short dropout, a bar or two without bass."""
    corpus, name, folder = job
    fine = _fine(_audio(corpus, name))
    grid = _grids(job)
    n, rng = min(len(fine), len(grid)), np.random.default_rng(int(name, 16) % 2 ** 31)
    fakes = []
    for a in rng.integers(1700, max(1701, len(fine) - 900), 2):
        y, kind, at = fine[a - 1500:a + 500].copy(), rng.integers(3), 1300
        if kind == 0:
            y[:at] *= 10 ** (-rng.uniform(8, 20) / 10)
        elif kind == 1:
            hole = int(rng.uniform(0.8, 2.4) * SR / HOP)
            y, at = np.concatenate([y[:at], np.zeros((hole, y.shape[1])), y[at:]]), at + hole
        else:
            y[at - int(rng.uniform(1.4, 3.5) * SR / HOP):at, :3] *= 1e-3
        t, e = _evidence_of(y, None)
        at *= HOP / SR
        fakes.append(e[(t > at - 0.05) & (t < at + 0.3)])
    return *_evidence_of(fine[:n], grid[:n]), np.concatenate(fakes), n * HOP / SR


def _made(job):
    """The same of the arrangements made from a clip, those with a drop also with a perfect
    beat grid: [(times, evidence, when it drops or None)]"""
    corpus, name, other, known, seed = job
    global _sections
    real, _sections = _sections, lambda _, z: (z, None)        # only the audio is wanted
    rows = _arranged((corpus, "new", name, other, known, seed))
    _sections = real
    beat = float(np.median(np.diff(json.loads((corpus / "refs.json").read_text())[name]["beats"])))
    out = []
    for which, marks, _, z, _ in rows:
        fine = _fine(z * 0.1 / z.std())
        out.append((*_evidence_of(fine, None), marks[2] if which < DROPS else None))
        if which < DROPS:
            k = [int((i + 1) * HOP / SR / beat) for i in range(len(fine))]
            out.append((*_evidence_of(fine, [Grid(i * beat, beat, i, i % 4, 4, 0.9, 0.9) for i in k]), marks[2]))
    return out


def _fit(tracks, marks, made, keep=10.0):
    """Weights and bias: every marked drop counts once, one in an arrangement a third,
    everything else by its number."""
    from scipy.optimize import minimize
    pos, weight, neg = [], [], []
    for t, x, at in made:
        i = (t > at + 0.02) & (t < at + 0.13) if at else np.zeros(len(t), bool)
        pos.append(x[i])
        weight.append(np.full(i.sum(), 0.3 / max(1, i.sum())))
        neg.append(x[np.abs(t - at) > 2] if at else x)
    for n, (t, x, fakes, _) in tracks.items():
        free = np.ones(len(t), bool)
        for times in marks[n]["drops"]:
            for z in times:
                free &= (t < z - 1) | (t > z + 2.5)
                i = (t > z + 0.02) & (t < z + 0.13)
                pos.append(x[i])
                weight.append(np.full(i.sum(), 1 / max(1, i.sum()) / len(times)))
        for z in marks[n]["maybe"]:
            free &= np.abs(t - z) > 3
        neg += [x[free], fakes]
    pos, weight, neg = np.concatenate(pos), np.concatenate(weight), np.concatenate(neg)
    mid, spread = neg.mean(0), np.concatenate([neg[::15], pos]).std(0) + 1e-6
    v = np.zeros(pos.shape[1] + 1)
    for hard in (False, True, True):                       # first a sample, then the ones most like a drop
        i = np.argsort(-((neg - mid) / spread @ v[:-1]))[:30000] if hard else np.arange(0, len(neg), 10)
        z = (np.concatenate([pos, neg[i]]) - mid) / spread
        y = np.concatenate([np.ones(len(pos)), -np.ones(len(i))])
        w = np.concatenate([weight, np.full(len(i), 0.12 * 0.35 * (1 if hard else 10))])

        def loss(v):
            u = y * (z @ v[:-1] + v[-1])
            g = -y * w / (1 + np.exp(np.clip(u, -40, 40)))
            return (w * np.logaddexp(0, -u)).sum() + keep / 2 * v[:-1] @ v[:-1], np.append(z.T @ g + keep * v[:-1], g.sum())
        v = minimize(loss, v, jac=True, method="L-BFGS-B", options={"maxiter": 200}).x
    return v[:-1] / spread, (v[:-1] * mid / spread).sum() - v[-1]


def fit(a):
    """Prints WEIGHTS and BIAS for sections.py, and how many drops are found for how many
    false ones on artists the weights were not fitted to."""
    from ..sections import AGAIN_S
    marks, meta = json.loads(a.drops.read_text()), json.loads((a.corpus / "meta.json").read_text())
    meta |= json.loads((a.corpus / "songs.json").read_text())
    a.grids.mkdir(exist_ok=True)
    with ProcessPoolExecutor(JOBS) as ex:
        tracks = dict(zip(marks, ex.map(_candidates, [(a.corpus, n, a.grids) for n in marks])))
    refs = json.loads((a.corpus / "refs.json").read_text())
    clips, known = [n for n, r in sorted(refs.items()) if r["split"] == "dev"], sorted(a.passages.glob("*.flac"))
    with ProcessPoolExecutor(JOBS) as ex:
        made = dict(zip(clips, ex.map(_made, [(a.corpus, n, clips[i - 1], known, 1000 + i) for i, n in enumerate(clips)])))
    artist = {n: meta[n]["artist"].split(" vs")[0] for n in marks}
    others = lambda out: [row for n in clips for row in made[n] if refs[n]["artist"].split(" vs")[0] not in out]  # noqa: E731
    order = sorted(sorted(set(artist.values())), key=lambda k: -sum(len(marks[n]["drops"]) for n in marks if artist[n] == k))
    scores = {}
    for part in range(8):
        out = {n for n in marks if order.index(artist[n]) % 8 == part}
        w, bias = _fit({n: v for n, v in tracks.items() if n not in out}, marks, others({artist[n] for n in out}))
        scores |= {n: tracks[n][1] @ w - bias for n in out}
    hours, fired = sum(v[3] for v in tracks.values()) / 3600, []
    for level in np.arange(-1, 4, 0.1):
        found = false = 0
        for n, s in scores.items():
            t, drops, last, best = tracks[n][0], [], -99.0, 0.0
            for i in np.flatnonzero(s > level):
                if t[i] > last + AGAIN_S or (t[i] > last + 0.7 and s[i] > best):
                    drops.append(t[i])
                    last, best = t[i], s[i] + 1
            right = [[d for d in drops for z in times if -EARLY <= d - z <= LATE] for times in marks[n]["drops"]]
            found += sum(map(bool, right))
            false += sum(not any(abs(d - z) < 3 for z in marks[n]["maybe"]) and not any(-1 < d - z < TOO_LATE for times in marks[n]["drops"] for z in times)
                         for d in drops)
        fired.append((level, found, false))
    total = sum(len(m["drops"]) for m in marks.values())
    print(f"{len(marks)} tracks, {hours:.1f} h, {total} drops")
    for level, found, false in fired[::2]:
        print(f"  FIRE {level:4.1f}: found {found} ({found / total:.0%}), {false / hours:.2f} false per hour")
    w, bias = _fit(tracks, marks, others(()))
    print("WEIGHTS = np.array([" + ", ".join(f"{v:.3f}" for v in w) + f"])\nBIAS = {bias:.2f}")


# ── cpu ───────────────────────────────────────────────────────────────
def cpu(a):
    import soundfile as sf
    path = sorted((a.corpus / "audio").glob("*.flac"))[0]
    x, eng = sf.read(path, dtype="float32")[0], engine(a.engine)
    parts = {"old analyzer": eng.old.push} if a.engine == "old" else {
        "hits": eng.hits.push, "levels": eng.meter.push, "sections": lambda b, t: eng.sections.push(b, t, Grid())}
    took = {k: [] for k in parts}
    for b, t in blocks(x):
        for k, f in parts.items():
            t0 = time.thread_time()                 # not the clock: other programs run here too
            f(b, t)
            took[k].append(time.thread_time() - t0)
    for k, v in took.items():
        v = np.array(v[50:]) * 1000
        print(f"{k}: {v.mean() * SR / HOP / 10:.2f} % of a core, CPU per push median {np.median(v):.3f} ms, p99.9 {np.percentile(v, 99.9):.2f}, longest {v.max():.2f}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="what", required=True)
    p = sub.add_parser("hits")
    p.add_argument("drums", type=Path)
    p.add_argument("passages", type=Path)
    p.add_argument("--clips", type=int, default=40)
    p = sub.add_parser("real")
    p.add_argument("corpus", type=Path)
    p.add_argument("--split", default="dev")
    p = sub.add_parser("levels")
    p.add_argument("corpus", type=Path)
    p.add_argument("--split", default="dev")
    p.add_argument("--tracks", type=int, default=12)
    p = sub.add_parser("sections")
    p.add_argument("corpus", type=Path)
    p.add_argument("drops", type=Path)
    p.add_argument("passages", type=Path)
    p.add_argument("--split", default="dev")
    p.add_argument("--tracks", type=int, default=99)
    p.add_argument("--clips", type=int, default=99)
    p.add_argument("--grids", type=Path)
    p = sub.add_parser("fit")
    p.add_argument("corpus", type=Path)
    p.add_argument("drops", type=Path)
    p.add_argument("passages", type=Path)
    p.add_argument("grids", type=Path)
    p = sub.add_parser("cpu")
    p.add_argument("corpus", type=Path)
    for p in sub.choices.values():
        p.add_argument("--engine", default="new", choices=("new", "old"))
    a = ap.parse_args()
    {"hits": hits, "real": real, "levels": levels, "sections": sections, "fit": fit, "cpu": cpu}[a.what](a)


if __name__ == "__main__":
    main()
