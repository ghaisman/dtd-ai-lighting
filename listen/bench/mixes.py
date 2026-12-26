"""Drum tracks with a known answer: which hit starts when, and how loud it is.

mix() lays a random pattern of drum samples over a real passage without drums and a
synthetic bass line. The bench scores on it, train_hits.py learns from it; the two
use different samples and passages.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from ..types import SR

KINDS = ("kick", "snare", "hat")
STYLES = {  # 16 steps per bar: X loud, x normal, o ghost
    "house": (120, 130, "X...X...X...X...", "....X.......X...", "..x...x...x...x."),
    "techno": (126, 146, "X...X...X...X...", "............o...", "x.X.x.X.x.X.x.X."),
    "breaks": (124, 140, "X.x.......x.....", "....X..o.o..X..o", "x.x.x.x.x.x.x.x."),
    "breaks2": (126, 138, "X.....x..xx.....", "....X..o....X.o.", "xoxoxoxoxoxoxoxo"),
    "dnb": (165, 178, "X.........X.....", "....X..o.o..X...", "x.x.x.x.x.x.x.x."),
    "dnb2": (165, 178, "X..x......X.....", "....X.o..o..X..o", "xoXoxoXoxoXoxoXo"),
    "dubstep": (136, 150, "X.....x.........", "........X.......", "x..x..x.x..x..x."),
    "trap": (130, 160, "X..x......x..x..", "........X.......", "xxxxxxxxxxxxxxxx"),
    "hard": (145, 160, "X...X...X...X...", "....x.......x...", "..X...X...X...X."),
}
VELOCITY = {"X": (0.85, 1.0), "x": (0.45, 0.8), "o": (0.1, 0.3)}


@dataclass
class Mix:
    audio: np.ndarray
    # one row per hit: time, kind index, level in dB, 1 = must be found / 0 = may be found
    hits: np.ndarray
    style: str = ""


def _env(n, decay):
    return np.exp(-np.arange(n) / (decay * SR))


def synth(kind, rng):
    """One drum sample made from scratch, different every time."""
    if kind in ("kick", "808"):
        long = kind == "808"
        n = int(SR * (rng.uniform(0.6, 1.6) if long else rng.uniform(0.15, 0.5)))
        f0, sweep, fall = rng.uniform(38, 65), 10 ** rng.uniform(1.8, 3.2), rng.uniform(0.004, 0.035)
        t = np.arange(n) / SR
        y = np.sin(2 * np.pi * (f0 * t + sweep * fall * (1 - np.exp(-t / fall))))
        y = np.tanh(y * rng.uniform(1, 4)) * _env(n, n / SR / rng.uniform(2.5, 5))
        y += rng.uniform(0, 0.8) * rng.standard_normal(n) * _env(n, rng.uniform(0.001, 0.006))
    elif kind in ("snare", "clap"):
        n = int(SR * rng.uniform(0.12, 0.4))
        band = butter(2, [rng.uniform(300, 1200), rng.uniform(6000, 16000)], "bp", fs=SR, output="sos")
        y = sosfilt(band, rng.standard_normal(n)) * _env(n, rng.uniform(0.03, 0.1))
        if kind == "clap":
            for d in rng.uniform(0.006, 0.013, rng.integers(1, 4)).cumsum():   # the flutter before a clap
                k = int(d * SR)
                y[k:] += 0.8 * y[:-k] if k < n else 0
        else:
            t = np.arange(n) / SR
            y += rng.uniform(0.1, 0.8) * np.sin(2 * np.pi * rng.uniform(150, 260) * t) * _env(n, 0.05)
    else:
        n = int(SR * (rng.uniform(0.15, 0.5) if kind == "openhat" else rng.uniform(0.03, 0.12)))
        t, f = np.arange(n) / SR, rng.uniform(2500, 5500)
        metal = sum(np.sign(np.sin(2 * np.pi * f * r * t)) for r in (1, 1.34, 1.52, 1.87, 2.31))
        y = rng.standard_normal(n) + rng.uniform(0, 0.8) * metal
        y = sosfilt(butter(3, rng.uniform(5000, 9000), "hp", fs=SR, output="sos"), y) * _env(n, n / SR / 4)
    return (y / (np.abs(y).max() + 1e-9)).astype(np.float32)


def _stab(rng):
    """A plucked chord: as sudden as a drum, but not one."""
    n = int(SR * rng.uniform(0.08, 0.4))
    t, root = np.arange(n) / SR, rng.uniform(110, 440)
    y = sum(2 * (root * 2 ** (k / 12) * t % 1) - 1 for k in rng.choice([0, 3, 4, 7, 10, 12, 19], 3, replace=False))
    y = sosfilt(butter(2, rng.uniform(600, 6000), "lp", fs=SR, output="sos"), y) * _env(n, n / SR / 3)
    y[:44] *= np.linspace(0, 1, 44)
    return (y / np.abs(y).max()).astype(np.float32)


def _coloured(y, rng):
    """Random equaliser: one shelf and one bell, up to 9 dB either way."""
    lo, hi = rng.uniform(100, 400), rng.uniform(3000, 9000)
    bell = sosfilt(butter(1, [f := 10 ** rng.uniform(1.7, 3.8), 1.6 * f], "bp", fs=SR, output="sos"), y)
    side = sosfilt(butter(1, lo, "lp", fs=SR, output="sos") if rng.random() < 0.5 else butter(1, hi, "hp", fs=SR, output="sos"), y)
    gain = lambda: 10 ** (rng.uniform(-9, 9) / 20) - 1  # noqa: E731
    return (y + gain() * bell + gain() * side).astype(np.float32)


class Samples:
    """Drum one-shots from DIR/<kind>/*.flac plus synthesised ones; passages from another folder."""

    def __init__(self, drums, passages):
        self.drums = {d.name: sorted(d.glob("*.flac")) for d in sorted(Path(drums).iterdir())}
        self.passages = sorted(Path(passages).glob("*.flac"))
        self.cache = {}

    def _read(self, path):
        import soundfile as sf
        if path not in self.cache:
            self.cache[path] = sf.read(path, dtype="float32")[0]
        return self.cache[path]

    def drum(self, kind, rng):
        files = self.drums.get(kind)
        if not files or (rng.random() < 0.3 and kind not in ("tom", "cymbal")):
            return synth(kind, rng)
        y = self._read(files[rng.integers(len(files))])
        if rng.random() < 0.5:                                    # retune
            r = rng.uniform(0.8, 1.25)
            y = np.interp(np.arange(0, len(y) - 1, r), np.arange(len(y)), y).astype(np.float32)
        return y / (np.abs(y).max() + 1e-9)

    def passage(self, n, rng):
        out = []
        while sum(map(len, out)) < n:
            y = self._read(self.passages[rng.integers(len(self.passages))])
            out.append(y / (np.sqrt(np.mean(y ** 2)) + 1e-9))
        y = np.concatenate(out)[:n]
        return y.astype(np.float32)


def _attack(y):
    """Samples before the hit is there: 10 % of its peak."""
    return int(np.argmax(np.abs(y) > 0.1 * np.abs(y).max()))


def _level(y):
    """Loudest 20 ms, in dB."""
    k = int(0.02 * SR)
    p = np.convolve(y[:int(0.2 * SR)] ** 2, np.ones(k) / k)
    return 10 * np.log10(p.max() + 1e-12)


def _bassline(n, step, rng):
    """Eighth or longer notes: sub, saw, detuned saws or wobble, attack from plucky to slow."""
    y, t = np.zeros(n, np.float32), np.arange(n) / SR
    root = rng.uniform(36, 62)
    shape, notes = rng.integers(4), rng.choice([0, 0, 0, 3, 5, 7, 10, 12], 16)
    length = int(rng.choice([1, 2, 2, 4, 8, 16]) * step * SR)
    gate, attack = rng.uniform(0.4, 1.0), rng.uniform(0.002, 0.04)
    phase, amp = np.zeros(n), np.zeros(n)
    for i, a in enumerate(range(0, n, length)):
        if rng.random() < 0.15:
            continue
        k = int(min(n - a, length * gate))
        phase[a:a + length] = root * 2 ** (notes[i % 16] / 12)
        amp[a:a + k] = np.minimum(1, np.arange(k) / (attack * SR)) * np.minimum(1, np.arange(k, 0, -1) / (0.01 * SR))
    ph = np.cumsum(phase) / SR
    if shape == 0:
        y = np.sin(2 * np.pi * ph)
    else:
        y = 2 * (ph % 1) - 1
        if shape >= 2:
            y = y + 2 * (ph * 1.007 % 1) - 1
        dark = sosfilt(butter(2, rng.uniform(80, 250), "lp", fs=SR, output="sos"), y)
        light = sosfilt(butter(2, rng.uniform(500, 3000), "lp", fs=SR, output="sos"), y)
        rate = rng.choice([1, 2, 3, 4]) / (4 * step)
        lfo = 0.5 - 0.5 * np.cos(2 * np.pi * rate * t) if shape == 3 else rng.uniform(0, 0.6)
        y = dark + lfo * light
    y = y * amp
    return (y / (np.sqrt(np.mean(y ** 2)) + 1e-9)).astype(np.float32)


def _pattern(style, bars, rng):
    """(step, voice, velocity) for every hit; roll steps can be fractions."""
    lo, hi, *lines = STYLES[style]
    out = []
    extra = rng.random((3, 16)) < rng.uniform(0, 0.12)            # vary the basic bar
    roll_every, swing = rng.choice([4, 8, 99]), rng.choice([0, 0, rng.uniform(0, 0.3)])
    parts = [rng.random() > p for p in (0.05, 0.1, 0.12)]
    for b in range(bars):
        fill = b % roll_every == roll_every - 1
        for v, line in enumerate(lines):
            if not parts[v]:
                continue
            for s, c in enumerate(line):
                if c == "." and not extra[v, s] or (fill and s >= 12 and v < 2) or rng.random() < 0.02:
                    continue
                vel = rng.uniform(*VELOCITY["o" if c == "." else c])
                out.append((b * 16 + s + (swing if s % 2 else 0), v, vel))
        if fill:
            v, div = rng.choice([0, 1, 1, 2]), rng.choice([1, 2])   # a roll of 16ths or 32nds
            for i in range(4 * div):
                out.append((b * 16 + 12 + i / div, v, 0.3 + 0.7 * (i + 1) / (4 * div)))
    return rng.uniform(lo, hi), out


def mix(samples, rng, seconds=20.0, style=None, over=None):
    """`over`: how much louder the drums are than the passage in dB (None = random)."""
    style = style or rng.choice(list(STYLES))
    n = int(seconds * SR)
    bpm, notes = _pattern(style, int(seconds / 240 * STYLES[style][1]) + 1, rng)
    step = 15 / bpm
    stems = np.zeros((4, n), np.float32)                          # kick, snare, hat, everything else
    hits = []

    kick = [samples.drum("kick", rng)]
    if rng.random() < 0.25:
        kick.append(samples.drum("808", rng) * rng.uniform(0.5, 1))
    snare = [samples.drum("snare", rng)]
    if rng.random() < 0.4:
        snare = [samples.drum("clap", rng)] + (snare if rng.random() < 0.5 else [])
    ghost = [samples.drum("snare", rng)] if rng.random() < 0.3 else snare
    hat, opened = [samples.drum("hat", rng)], [samples.drum("openhat", rng)]
    open_steps = set(rng.choice(16, rng.integers(0, 4)))

    def layer(parts):
        m = max(map(len, parts))
        y = sum(np.pad(p[_attack(p):], (0, m - len(p) + _attack(p))) for p in parts)
        y = _coloured(y, rng) if rng.random() < 0.6 else y
        return y / np.abs(y).max()

    voices = {"kick": layer(kick), "snare": layer(snare), "ghost": layer(ghost),
              "hat": layer(hat), "openhat": layer(opened)}
    gain = {"kick": 1.0, "snare": 10 ** (rng.uniform(-9, 2) / 20), "hat": 10 ** (rng.uniform(-22, -6) / 20)}
    gain["ghost"], gain["openhat"] = gain["snare"], gain["hat"]
    level = {k: _level(y * gain[k]) for k, y in voices.items()}

    def put(row, y, at):
        a = int(at * SR)
        if 0 <= a < n:
            e = min(n, a + len(y))
            stems[row, a:e] += y[:e - a]
            return True

    duck, start = np.ones(n, np.float32), rng.uniform(0, 0.5)
    depth, back = rng.uniform(0, 0.8), int(rng.uniform(0.5, 0.95) * 4 * step * SR)
    dip = 1 - depth * (1 - np.linspace(0, 1, back) ** 2).astype(np.float32)
    human = rng.choice([0, 0, 0.004])
    for s, v, vel in sorted(notes):
        t = start + s * step + rng.normal(0, 1) * human
        kind = KINDS[v]
        voice = "ghost" if v == 1 and vel < 0.35 else "openhat" if v == 2 and s % 16 in open_steps else kind
        if put(v, voices[voice] * gain[voice] * vel, t):
            hits.append((t, v, level[voice] + 20 * np.log10(vel), 1))
            if v == 0:
                a = int(t * SR)
                duck[a:a + back] = np.minimum(duck[a:a + back], dip[:max(0, n - a)])
    for kind, p, may in (("tom", 0.15, (0, 1)), ("cymbal", 0.3, (1, 2)), ("808", 0.12, (0,))):
        if rng.random() < p:                                      # sounds that may count as a hit or not
            y = samples.drum(kind, rng) * 10 ** (rng.uniform(-14, -2) / 20)
            for s in rng.choice(np.arange(0, seconds / step), rng.integers(2, 14)):
                if put(3, y, start + s * step):
                    hits += [(start + s * step, k, _level(y), 0) for k in may]

    if rng.random() < 0.35:
        y, beats = _stab(rng) * 10 ** (rng.uniform(-14, -3) / 20), rng.random(16) < rng.uniform(0.1, 0.4)
        for s in range(int(seconds / step)):
            if beats[s % 16]:
                put(3, y, start + s * step)

    over = rng.uniform(-3, 16) if over is None else over
    drums_rms = np.sqrt(np.mean(stems[:3].sum(0) ** 2)) + 1e-9
    scale = drums_rms * 10 ** (-over / 20)
    if rng.random() < 0.9:
        stems[3] += samples.passage(n, rng) * scale * duck ** rng.integers(0, 2)
    if rng.random() < 0.7:
        stems[3] += _bassline(n, step, rng) * drums_rms * 10 ** (rng.uniform(-14, 2) / 20) * duck
    stems[3] += rng.standard_normal(n).astype(np.float32) * drums_rms * 10 ** (rng.uniform(-70, -25) / 20)

    if rng.random() < 0.4:                                        # what a stream's codec leaves
        stems = sosfilt(butter(6, rng.uniform(11000, 16500), "lp", fs=SR, output="sos"), stems).astype(np.float32)
    y = stems.sum(0)
    drive = rng.uniform(0.3, 2.0) / (np.percentile(np.abs(y), 99.9) + 1e-9)
    y = np.tanh(y * drive).astype(np.float32)
    hits = np.array(sorted(hits), float).reshape(-1, 4)
    hits[:, 2] += 20 * np.log10(drive * 0.9)
    _drop_inaudible(hits, stems)
    return Mix(y * 0.9, hits, style)


BANDS = ((30, 150), (250, 5000), (6000, 16000))                   # where each kind has to be heard


def _drop_inaudible(hits, stems):
    """A hit buried under everything else in its own band may be missed."""
    for k, band in enumerate(BANDS):
        sos = butter(2, band, "bp", fs=SR, output="sos")
        own = sosfilt(sos, stems[k]) ** 2
        rest = sosfilt(sos, stems.sum(0) - stems[k]) ** 2
        own, rest = (np.concatenate([[0], np.cumsum(z, dtype=float)]) for z in (own, rest))
        for i in np.flatnonzero(hits[:, 1] == k):
            a = int(hits[i, 0] * SR)
            b, c = min(len(own) - 1, a + int(0.03 * SR)), max(0, a - int(0.03 * SR))
            got = own[b] - own[a] - (own[a] - own[c])             # what this hit added to its band
            if got < 0.35 * (rest[b] - rest[a]):
                hits[i, 3] = 0
