"""Labels the drums in real songs, for training only.

Drum samples laid over music are not enough: a network that has only heard those takes
bass notes for kicks in real tracks. beatnet.pt was trained on separated drum stems and
knows real kicks and hats, but is 40 ms late and takes snares for kicks. Snares come from
a first network trained on samples alone. Both opinions are averaged with the same place
in the bars around (loops repeat, mistakes less so), checked against what the spectrum
does after the hit, which the live detector cannot wait for, and hits that stay in doubt
are left out of the training. Without a first network no snares are labelled.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import find_peaks

from ..hits import AGE, HISTORY, SHORT_BANDS, STEP, HitDetector, Reference, scaled, spectra
from ..types import HOP, SR

LATE = 0.038                                    # beatnet's usual lateness
EARLY = {0: 0.003, 2: 0.001}                    # how far before its true start the steepest rise is found
BANDS = {0: slice(0, 8), 2: slice(10, 14)}      # where a kick's and a hat's start shows best
SURE, MAYBE = 0.55, 0.3                         # above: a hit. Between: may or may not be one
SNARE_SURE, SNARE_MAYBE = 0.6, 0.15


class Teacher:
    def __init__(self, first=None, model=Path(__file__).parents[2] / "models" / "beatnet.pt"):
        from beatnet.infer import RealTimeBeatNet
        self.old, self.first = RealTimeBeatNet(str(model)), first

    def _beatnet(self, x):
        """Likelihood of kick and hat at every push [n, 2]."""
        import torch
        e, size = self.old.extractor, self.old.extractor.n_fft
        y = np.concatenate([np.zeros(size - HOP), x / (np.sqrt(np.mean(x ** 2)) + 1e-9) * 0.12]).astype(np.float32)
        parts = np.lib.stride_tricks.sliding_window_view(y, size)[::HOP]
        mel = np.concatenate([np.log1p(np.abs(np.fft.rfft(parts[i:i + 1000] * e.window)) @ e.filterbank.T) for i in range(0, len(parts), 1000)])
        with torch.no_grad():
            out = self.old.model(torch.from_numpy(((mel.T - self.old._mean) / self.old._std)[None].astype(np.float32)))
        return torch.sigmoid(out)[0, :2].T.numpy()

    def _snares(self, db, loud):
        """The first network's likelihood of a snare at every push, and how long ago it was."""
        net, ref, out = HitDetector(self.first), Reference(), []
        for row, v in zip(db, loud):
            p, age, _ = net._net(scaled(row, ref.step(float(v))).astype(np.float32))
            out.append((p[1], age[1] * AGE))
        return np.array(out).T

    def hits(self, x):
        """[(time, kind, sure)] of a passage of at least 20 s."""
        said = self._beatnet(x)
        bar = _bar(said)
        db, loud = spectra(np.concatenate([np.zeros(HISTORY), x]).astype(np.float32))
        short = db[:, :SHORT_BANDS.shape[1] * (HOP // STEP)].reshape(-1, SHORT_BANDS.shape[1])
        rise = np.maximum(0, short[4:] - short[:-4])
        mid, low = _after(x, 1200, 6000), _after(x, 35, 110)
        top = np.percentile(mid[1][find_peaks(mid[0], height=3, distance=20)[0]], 92) if (mid[0] > 3).any() else 0

        out, snares = [], []
        snare, age = self._snares(db, loud) if self.first else np.zeros((2, len(db)))
        q = _with_bars(snare, bar)
        for i in find_peaks(q, height=SNARE_MAYBE, distance=6)[0]:
            t = (i + 1) * HOP / SR - age[i]
            sure = q[i] > SNARE_SURE and _near(mid[0], t) > 3 and _near(mid[1], t) > top - 10
            out.append((t, 1, float(sure)))
            snares.append((t, bool(sure)))
        for col, kind, gap in ((0, 0, 7), (1, 2, 4)):
            q, own = _with_bars(said[:, col], bar), rise[:, BANDS[kind]].sum(1)
            for i in find_peaks(q, height=MAYBE, distance=gap)[0]:
                t, sure = _start(own, (i + 1) * HOP / SR - LATE) + EARLY[kind], q[i] > SURE
                if kind == 0 and _near(low[0], t) < 2:              # nothing came in at the bottom
                    snare_here = [certain for s, certain in snares if abs(t - s) < 0.03]
                    if any(snare_here):
                        continue
                    sure = sure and not snare_here
                out.append((t, kind, float(sure)))
        return np.array(sorted(out), float).reshape(-1, 3)


def _bar(said):
    """The time, in pushes, after which the passage repeats itself best."""
    z, n = said - said.mean(0), len(said)
    a = np.fft.irfft(np.abs(np.fft.rfft(z, 2 * n, axis=0)) ** 2, axis=0).sum(1)[:n]
    return max(np.arange(100, 200, 0.1), key=lambda lag: np.interp(np.arange(1, 5) * lag, np.arange(n), a).mean())


def _with_bars(said, bar):
    """Half what was said here, half what was said at the same place four bars back and forth."""
    n, wide = len(said), maximum_filter1d(said, 5)
    total, count = np.zeros(n), np.zeros(n)
    for k in (-4, -3, -2, -1, 1, 2, 3, 4):
        i = np.round(np.arange(n) + k * bar).astype(int)
        ok = (i >= 0) & (i < n)
        total[ok] += wide[i[ok]]
        count[ok] += 1
    return 0.5 * said + 0.5 * total / np.maximum(count, 1) * (said > 0.05)


def _after(x, lo, hi):
    """For every STEP: how much louder (dB) the band is 12 to 75 ms later than just before, and what was added (dB)."""
    f = np.fft.rfftfreq(1024, 1 / SR)
    parts = np.lib.stride_tricks.sliding_window_view(np.pad(x, 512).astype(np.float32), 1024)[::STEP]
    use, win = (f >= lo) & (f < hi), np.hanning(1024).astype(np.float32)
    p = np.concatenate([(np.abs(np.fft.rfft(parts[i:i + 2000] * win)[:, use]) ** 2).sum(1) for i in range(0, len(parts), 2000)])
    c, n = np.concatenate([[0], np.cumsum(p + 1e-6, dtype=float)]), len(p)
    ms, i = SR / 1000 / STEP, np.arange(n)

    def mean(a, b):
        a, b = np.clip(i + int(a * ms), 0, n - 1), np.clip(i + int(b * ms), 1, n)
        return (c[np.maximum(b, a + 1)] - c[a]) / np.maximum(1, b - a)
    after, before = mean(12, 75), mean(-60, -12)
    return 10 * np.log10(after / before), 10 * np.log10(np.maximum(after - before, 1e-6))


def _near(v, t):
    i = int(t * SR / STEP)
    return v[max(0, i - 3):i + 7].max(initial=-99)


def _start(rise, about):
    """Time of the steepest rise within 25 ms of `about`."""
    a = max(0, int((about - 0.025) * SR / STEP))
    b = max(a + 1, int((about + 0.025) * SR / STEP))
    return (a + int(np.argmax(rise[a:b])) + 1) * STEP / SR if a < len(rise) else about
