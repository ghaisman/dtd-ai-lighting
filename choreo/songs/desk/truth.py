"""A made-up song of which every sound is known: to measure how well the desk hears.

    python -m choreo.songs.desk truth      scores the catalogue, the loops and the glides against it
"""
from __future__ import annotations

import numpy as np

from ..measure import EDGES, FINE, FRAME, NOTES, SR
from ..tune import Time

BPM, BARS = 140.0, 40
BEAT = 60 / BPM


def _t(s):
    return np.arange(int(s * SR)) / SR


def _env(n, a=.003, r=.02):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.clip((n / SR - t) / r, 0, 1)


def _phase(f):
    return 2 * np.pi * np.cumsum(f) / SR


def _saw(f):
    p = np.cumsum(f) / SR
    return sum(np.sin(2 * np.pi * k * p) / k * (k * f < 16000) for k in range(1, 40))


def _band(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X * np.clip((f - lo * .8) / (lo * .2 + 1), 0, 1) * np.clip((hi * 1.2 - f) / (hi * .2), 0, 1), len(x))


def _sweep(x, center, width=.5):
    """A moving formant: pieces of x filtered around center (Hz over time)."""
    n, out = 1024, np.zeros(len(x) + 2048)
    w = np.hanning(n)
    f = np.fft.rfftfreq(n, 1 / SR)[1:]
    for i in range(0, len(x) - n, n // 4):
        X = np.fft.rfft(x[i:i + n] * w)
        X[1:] *= np.exp(-.5 * (np.log2(f / center[i + n // 2]) / width) ** 2)
        X[0] = 0
        out[i:i + n] += np.fft.irfft(X * 1.0, n) * w / 1.5
    return out[:len(x)]


def sounds():
    """{name: (stem, function(seconds, midi) -> sound)}"""
    rng = np.random.default_rng(1)
    noise = rng.standard_normal(SR * 12)
    f0 = lambda m, s: np.full(int(s * SR), 440 * 2 ** ((m - 69) / 12))      # noqa: E731

    def kick(s, m):
        t = _t(.28)
        return (np.sin(2 * np.pi * (46 * t + 9 * (1 - np.exp(-t * 30)))) * np.exp(-t * 11) + .25 * noise[:len(t)] * np.exp(-t * 300)) * _env(len(t), .001)

    def snare(s, m):
        t = _t(.25)
        return (.5 * _band(noise[5000:5000 + len(t)], 1200, 12000) * np.exp(-t * 17) + .7 * np.sin(2 * np.pi * 195 * t) * np.exp(-t * 22)) * _env(len(t), .001)

    def clap(s, m):
        t = _t(.22)
        e = sum(np.exp(-np.clip(t - d, 0, 9) * k) * (t >= d) for d, k in ((0, 160), (.012, 160), (.024, 24)))
        return .55 * _band(noise[40000:40000 + len(t)], 900, 3500) * e

    def hat(s, m):
        t = _t(.06)
        return .35 * _band(noise[70000:70000 + len(t)], 8000, 16000) * np.exp(-t * 70)

    def ride(s, m):
        t = _t(.3)
        return .28 * _band(noise[90000:90000 + len(t)], 6000, 15000) * np.exp(-t * 9)

    def sub(s, m):
        return .55 * np.sin(_phase(f0(m, s))) * _env(int(s * SR), .008, .03)

    def growl(s, m):                       # a wobble, triplets
        f = f0(m, s)
        t = np.arange(len(f)) / SR
        return 1.1 * _sweep(_saw(f), 250 * 2 ** (3.2 * (.5 - .5 * np.cos(2 * np.pi * t * BPM / 60 * 3)))) * _env(len(f), .004, .02)

    def yoy(s, m):                         # a formant that opens and closes once
        f = f0(m, s)
        u = np.arange(len(f)) / len(f)
        return 1.2 * _sweep(np.sign(_saw(f)) * .6, 400 * 2 ** (2.6 * np.sin(np.pi * u) ** 2), .35) * _env(len(f), .004, .03)

    def laser_up(s, m):
        u = np.arange(int(s * SR)) / (s * SR)
        return .22 * _saw(500 * 2 ** (3.2 * u)) * _env(len(u), .01, .02)

    def laser_down(s, m):
        t = _t(.35)
        return .4 * np.sin(_phase(5500 * np.exp(-t * 7) + 250)) * _env(len(t), .002, .05)

    def chop(s, m):                        # a sung vowel
        f = f0(m, s) * (1 + .012 * np.sin(2 * np.pi * 5.5 * np.arange(int(s * SR)) / SR))
        x = _saw(f)
        return .5 * (_sweep(x, np.full(len(x), 750.), .25) + .6 * _sweep(x, np.full(len(x), 1250.), .15) + .4 * _sweep(x, np.full(len(x), 2800.), .15)) * _env(len(x), .015, .05)

    def stab(s, m):                        # a brass chord
        x = sum(_saw(f0(m + k, s) * (1 + d)) for k in (0, 3, 7) for d in (0, .004))
        t = np.arange(len(x)) / SR
        return .16 * _band(x, 200, 5000) * np.exp(-t * 5) * _env(len(x), .006, .04)

    def lead(s, m):
        f = f0(m, s)
        return .2 * (np.sin(_phase(f)) + .4 * np.sin(_phase(2 * f)) + .25 * np.sin(_phase(3 * f))) * np.exp(-np.arange(len(f)) / SR * 4) * _env(len(f), .003, .03)

    def pad(s, m):
        x = sum(_saw(f0(m + k, s) * (1 + d)) for k in (0, 4, 7) for d in (-.003, .003))
        return .05 * _band(x, 200, 2500) * _env(len(x), .2, .2)

    def riser(s, m):
        n = int(s * SR)
        u = np.arange(n) / n
        return .5 * _sweep(np.resize(noise, n), 500 * 2 ** (4 * u), .5) * u ** 1.5 * _env(n, .01, .005)

    return {"kick": ("drums", kick), "snare": ("drums", snare), "clap": ("drums", clap), "hat": ("drums", hat), "ride": ("drums", ride), "sub": ("bass", sub), "growl": ("bass", growl),
            "yoy": ("bass", yoy), "laser up": ("other", laser_up), "laser down": ("other", laser_down), "chop": ("vocals", chop), "stab": ("other", stab), "lead": ("other", lead),
            "pad": ("other", pad), "riser": ("other", riser)}


def score():
    """[(bar from 1, beat from 1, name, length in beats, note, gain)]: calm 8, build 4, drop 12, break 4, drop 12."""
    s = []
    add = lambda bar, beat, name, n=1.0, m=60, g=1.0: s.append((bar, beat, name, n, m, g))      # noqa: E731
    tune = [(1, 74), (1.75, 77), (2.5, 72), (3.5, 69), (1, 74), (2, 79), (3, 77), (4, 72)]
    chords = (50, 46, 53, 48)
    for b in range(1, BARS + 1):
        root = chords[(b - 1) % 4]
        if b <= 12 or 25 <= b <= 28:
            add(b, 1, "pad", 4, root)
            for beat, m in tune[(b - 1) % 2 * 4:][:4]:
                add(b, beat, "lead", .7, m)
        if 5 <= b <= 8:
            for q in (1, 2, 3, 4):
                add(b, q, "kick")
                add(b, q + .5, "hat")
        if 9 <= b <= 12:
            for q in np.arange(1, 5, 1 if b < 11 else .5 if b < 12 else .25):
                add(b, q, "snare", g=.7)
        if b in (9, 25):
            add(b, 1, "riser", 16)
        if 13 <= b <= 24 or b >= 29:
            k = (b - 13) % 4 if b < 25 else (b - 29) % 4
            hole = b in (16, 24, 32)                                    # nothing in its last beat
            for q in (1, 2.5) if k != 1 else (1,):
                add(b, q, "kick")
            add(b, 3, "snare")
            if b >= 29:
                add(b, 3, "clap", g=.9)
            for q in np.arange(1, 4 if hole else 5, .5):
                add(b, q, "hat" if b < 29 else "ride", g=.9)
            low = 26 + (0, 0, 3, -2)[k]
            for beat, n, name in ((1, 1.4, "growl"), (2.5, .5, "yoy"), (3, .95 if hole else 1.4, "growl"), (4.5, .45, "yoy")) if k % 2 == 0 else ((1, .95, "yoy"), (2, .9, "yoy"), (3, .95 if hole else 1.9, "growl")):
                if not (hole and beat >= 4):
                    add(b, beat, name, n, low + 12)
                    add(b, beat, "sub", n, low + 12)
            if k == 3 and not hole:
                add(b, 4, "laser down")
            if b in (17, 21, 33, 37):
                add(b, 1, "stab", .9, 62)
                add(b, 1.75, "stab", .7, 62)
            if b in (18, 22, 30, 34, 35, 38):
                add(b, 2, "chop", .7, 64)
                add(b, 3.5, "chop", .4, 67)
            if b in (23, 39):                                           # new in an old loop
                add(b, 1.5, "laser up", 1.5)
    return s


def make(seed=0, only=None):
    """(sound, [(seconds, name, length, note, stem, gain in dB against the mix before)], clock). The gains vary a little, as played."""
    kit, rng, clock = sounds(), np.random.default_rng(seed), Time(.5, BEAT)
    y, out = np.zeros(int((clock.pos(BARS * 4) + 1.5) * SR), np.float32), []
    parts = {k: np.zeros_like(y) for k in ("drums", "bass", "vocals", "other")}
    done = {}
    for bar, beat, name, n, m, g in sorted(score(), key=lambda e: (e[0], e[1])):
        stem, f = kit[name]
        t, s = clock.pos((bar - 1) * 4 + beat - 1), n * BEAT
        if (name, n, m) not in done:
            done[name, n, m] = f(s, m)
        x = done[name, n, m] * g * 10 ** (rng.uniform(-1.5, 1.5) / 20)
        i = int(t * SR)
        parts[stem][i:i + len(x)] += x[:len(y) - i].astype(np.float32)
        out.append((t, name, len(x) / SR, m, stem))
    y = sum(v for k, v in parts.items() if only is None or k == only)
    return np.tanh(y * .8) if only is None else y * .8, sorted(out), clock


def _windows(x, size, hop):
    x = np.pad(np.asarray(x, np.float32), (size // 2, size))
    v = np.lib.stride_tricks.sliding_window_view(x, size)[::hop]
    return v[:(len(x) - size - size // 2) // hop + 1]


def _power(x, size, hop, edges):
    f = np.fft.rfftfreq(size, 1 / SR)
    lo, mid, hi = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    bank = np.maximum(0, np.minimum((f - lo) / (mid - lo), (hi - f) / (hi - mid)))
    for row, m in zip(bank, mid[:, 0]):
        if row.sum() < .5:
            row[np.abs(f - m).argmin()] = 1
    w = np.hanning(size + 1)[:-1].astype(np.float32)
    w /= w.sum() / 2
    v, bank = _windows(x, size, hop), bank.astype(np.float32)
    return np.concatenate([np.abs(np.fft.rfft(v[i:i + 2048] * w).astype(np.complex64)) ** 2 @ bank.T for i in range(0, len(v), 2048)])


def measured(x):
    """What choreo.songs.measure writes of a sound, without its neural parts: enough for the desk, and quick."""
    q = lambda p: np.clip(np.round((10 * np.log10(p + 1e-12) + 100) / .4), 0, 255).astype(np.uint8) * np.float32(.4) - 100      # noqa: E731
    high, low = _power(x, 1024, FINE, EDGES), _power(x, 4096, FINE, EDGES)
    n = min(len(high), len(low))
    return {"fine": q(np.where(EDGES[1:-1] < 200, low[:n], high[:n])), "kick": q(_power(x, 1024, FINE, np.array([0, 60, 150.])))[:n],
            "notes": q(_power(x, 8192, FRAME, 440 * 2 ** ((np.arange(NOTES[0] - 1, NOTES[-1] + 2) - 69) / 12)))}


def song(seed=0, stems=False):
    """(Song, truth)"""
    from .song import Song
    x, true, clock = make(seed)
    d = measured(x)
    if stems:
        d["stem"] = {k: measured(make(seed, k)[0]) for k in ("drums", "bass", "vocals", "other")}
    return Song(d, clock, {"title": "Truth", "seconds": len(x) / SR}), true


# ── how well the desk hears it ────────────────────────────────────────────────────────────────
LASTING = {"growl", "pad", "laser up", "laser down", "riser", "yoy", "sub", "chop", "stab"}


def score_sounds(sounds, true, near=.03):
    """{precision: share of the listed places where the sound a list stands for really begins, inside: lists that are a later stroke of a
    long sound, recall: per instrument, how many of its places are in a list that stands for it}"""
    names = sorted({x[1] for x in true})
    at = {n: np.array([x[0] for x in true if x[1] == n]) for n in names}
    every = np.array([x[0] for x in true])
    got, right, n_all, inside = {n: [] for n in names}, 0.0, 0, 0
    for f in sounds:
        if np.mean([np.abs(every - t).min() > near and any(x[0] < t < x[0] + x[2] + .05 for x in true if x[1] in LASTING) for t in f.t]) > .7:
            inside += 1
            continue
        hit = {n: float(np.mean([np.abs(at[n] - t).min() < near for t in f.t])) for n in names}
        n = max(names, key=lambda n: (hit[n] > .8) * 10 + hit[n] * 2 + 2 * hit[n] * len(f.t) / (len(f.t) + len(at[n])))
        got[n] += list(f.t)
        right += hit[n] * len(f.t)
        n_all += len(f.t)
    listed = np.array([t for f in sounds for t in f.t] or [-9.0])
    return {"precision": right / max(1, n_all), "sounds": len(sounds), "inside": inside, "found": {n: float(np.mean([np.abs(listed - t).min() < near for t in at[n]])) for n in names},
            "recall": {n: float(np.mean([np.abs(np.array(got[n] or [-9.0]) - t).min() < near for t in at[n]])) for n in names}}


def score_glides(lines, true):
    """(lasers found, lasers there are, false lines)"""
    real = [(x[0], x[0] + x[2], x[1].endswith("up")) for x in true if x[1].startswith("laser")]
    fits = lambda g, x: min(g["t1"], x[1]) - max(g["t0"], x[0]) > .1 and (g["to"] > g["from"]) == x[2]      # noqa: E731
    return sum(any(fits(g, x) for g in lines) for x in real), len(real), sum(not any(fits(g, x) for x in real) and not any(y[1] in ("riser", "yoy", "growl", "kick") and y[0] - .05 < g["t0"] < y[0] + y[2] for y in true) for g in lines)


def report() -> str:
    """What the README's numbers are from."""
    from . import loops
    from .sounds import catalogue
    out = ["A made-up song of 40 bars, 15 instruments, every note known."]
    for stems in (False, True):
        s, true = song(stems=stems)
        cat = catalogue(s)
        out.append("\n" + ("THE INSTRUMENTS APART (perfectly apart: better than any real separation)" if stems else "THE MIX ALONE, as in recordings of version 1"))
        rows = [(k, [f for f in cat.sounds if f.layer == k], [x for x in true if x[4] == k]) for k in ("drums", "bass", "vocals", "other")] if stems else [("mix", cat.sounds, true)]
        for k, f, t in rows:
            r = score_sounds(f, t)
            out.append(f"  {k:7} {r['sounds']:3} sounds; {100 * r['precision']:.0f}% of the listed places are right; places that are in the catalogue under some sound: " + ", ".join(f"{n} {100 * v:.0f}%" for n, v in r["found"].items()))
        a, b, c = score_glides(cat.glides, true)
        out.append(f"  gliding lines: {a} of {b} lasers, {c} false")
    news = loops.compared(s)["bars"]
    out += ["", "  planted in repeats, and what the loops say:"]
    for bar, what in ((17, "a brass stab"), (18, "a vocal chop"), (20, "a falling laser"), (23, "a rising laser"), (29, "a ride cymbal instead of the hat")):
        out.append(f"    bar {bar}, {what}: " + ("; ".join(loops.words(s, g) for g in news[bar - 1]["new"][:1]) or "MISSED"))
    return "\n".join(out)
