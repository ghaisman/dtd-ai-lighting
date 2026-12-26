"""Finds drum hits: kick, snare/clap and hat, about 15 ms after they start.

Short spectra go into a small recurrent network (weights in hits.npz, trained by
bench/train_hits.py on drum samples mixed over real music). For each kind it says
how likely a hit started within the last few hundredths of a second, how long ago,
and how loud the drum itself is, apart from whatever else is playing.
"""
from __future__ import annotations

from collections import deque
from pathlib import Path

import numpy as np

from .levels import SHAPE, Ring, fine_bands, volume_step
from .types import HOP, SR, Hit

KINDS = ("kick", "snare", "hat")
SHORT, STEP, LONG = 512, 128, 2048          # window, spacing of the short spectra, bass window
REFRACTORY = (0.085, 0.07, 0.042)           # seconds between hits of one kind
FAINT = 0.04                                # weaker than this is hiss after the music stopped
CONTRAST = (1.0, 1.5, 1.0)                  # snares: the backbeat has to stand out from busy breaks
AFTER_LOSS = 0.05                           # seconds without hits after missing audio
AGE = 0.03                                  # the network's age output is in these units


def _bands(edges, size):
    """Triangular bands between the given frequencies, as a bins x bands matrix."""
    f = np.fft.rfftfreq(size, 1 / SR)
    out = np.zeros((len(f), len(edges) - 2), np.float32)
    for i, (lo, mid, hi) in enumerate(zip(edges, edges[1:], edges[2:])):
        out[:, i] = np.clip(np.minimum((f - lo) / (mid - lo), (hi - f) / (hi - mid)), 0, None)
    return out / size


SHORT_BANDS = _bands(np.array([0, 90, 180, 280, 420, 650, 1000, 1500, 2200, 3200, 4600, 6500, 9000, 12000, 16000]), SHORT)
LONG_BANDS = _bands(np.array([10, 32, 48, 64, 82, 105, 130, 165, 210, 270, 350, 450, 600]), LONG)
SHORT_WIN = np.hanning(SHORT + 1)[:-1].astype(np.float32)
LONG_WIN = np.concatenate([np.hanning(2 * 1536)[:1536], np.hanning(2 * 512)[512:]]).astype(np.float32)  # peaks 12 ms ago
INPUTS = SHORT_BANDS.shape[1] * (HOP // STEP) + LONG_BANDS.shape[1]
HISTORY = LONG - HOP


def spectra(x):
    """x: HISTORY samples and then n pushes. Returns band power in dB [n, INPUTS] and loudness [n]."""
    slide = np.lib.stride_tricks.sliding_window_view
    n = (len(x) - HISTORY) // HOP
    tail = x[HISTORY + STEP - SHORT:]
    a = np.fft.rfft(slide(tail, SHORT)[::STEP][:n * (HOP // STEP)] * SHORT_WIN)
    b = np.fft.rfft(slide(x, LONG)[::HOP][:n] * LONG_WIN)
    a = (a.real ** 2 + a.imag ** 2) @ SHORT_BANDS
    b = (b.real ** 2 + b.imag ** 2) @ LONG_BANDS
    power = np.concatenate([a.reshape(n, -1), b], 1)
    return 10 * np.log10(power + 1e-9), 10 * np.log10(a.reshape(n, -1).sum(1) + b.sum(1) + 1e-9)


class Reference:
    """The level the spectra are measured against: rises within 0.3 s, falls over 4 s."""

    def __init__(self):
        self.db = -45.0

    def step(self, loud):
        self.db += (loud - self.db) * (HOP / SR) / (0.3 if loud > self.db else 4.0)
        self.db = max(self.db, -45.0)
        return self.db


def scaled(db, ref):
    return np.clip((db - ref) / 15 + 1.5, -1.5, 3)


class HitDetector:
    def __init__(self, weights=Path(__file__).with_name("hits.npz")):
        w = np.load(weights)
        self.w = {k: w[k].astype(np.float32) for k in w.files}
        self.h = np.zeros(self.w["gz"].shape[1], np.float32)
        self.x = np.zeros(HISTORY + HOP, np.float32)
        self.ref = Reference()
        self.last = [-1.0] * 3
        self.recent = [deque(maxlen=12) for _ in KINDS]     # loudness in dB of the latest hits
        self.shape = Ring(SHAPE, 16, 0.0)
        self.lost = -1.0                                    # when samples were last missing

    def push(self, x, t):
        self.x[:-HOP] = self.x[HOP:]
        self.x[-HOP:] = x
        if np.count_nonzero(x) < HOP - 32:                  # zeros in place of lost audio: the sound
            self.lost = t                                   # coming back is not a drum
        self._volume()
        db, loud = spectra(self.x)
        ref = self.ref.step(float(loud[0]))
        p, age, level = self._net(scaled(db[0], ref))
        out = []
        for k, kind in enumerate(KINDS):
            at = t - float(np.clip(age[k], 0, 1.5)) * AGE
            if p[k] > self.w["threshold"][k] and at - self.last[k] > REFRACTORY[k]:
                self.last[k] = at
                if at < self.lost + AFTER_LOSS:
                    continue
                strength = self._strength(k, float(level[k]) * 15 + ref)
                if strength > FAINT:
                    out.append(Hit(at, kind, strength))
        return out

    def _volume(self):
        self.shape.add(fine_bands(self.x))
        step = volume_step(self.shape) if self.shape.n % 8 == 0 else 0.0
        if step:
            self.ref.db += step
            self.recent = [deque((v + step for v in r), 12) for r in self.recent]

    def _net(self, x):
        w, h = self.w, self.h
        x = np.maximum(w["in"] @ x + w["in_b"], 0)
        gx, gh = w["gz"], w["gh"]           # torch's GRU layout: reset, update, new
        n = len(h)
        a = (gx.reshape(3, n, -1) @ x) + w["gx_b"].reshape(3, n)
        b = (gh.reshape(3, n, n) @ h) + w["gh_b"].reshape(3, n)
        r, z = 1 / (1 + np.exp(-(a[:2] + b[:2])))
        self.h = (1 - z) * np.tanh(a[2] + r * b[2]) + z * h
        y = w["out"] @ self.h + w["out_b"]
        return 1 / (1 + np.exp(-y[:3])), y[3:6], y[6:9]

    def _strength(self, k, level):
        """Against the loudest of the last dozen, where one freak hit does not count."""
        self.recent[k].append(level)
        loud = sorted(self.recent[k])
        return float(min(1.0, 10 ** (CONTRAST[k] * (level - loud[-2 if len(loud) > 4 else -1]) / 20)))
