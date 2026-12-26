"""From live audio to spectral peaks: the same picture songbrain.fp draws of a
library file, but built as the audio arrives.

fp keeps the 3 strongest peaks per half second and frequency group. Live we keep
every local maximum: the blocks of a stream never line up with the blocks of a
file, and a denser live set still contains the file's peaks.
"""
from __future__ import annotations

import numpy as np
import scipy.ndimage as ndi
import soxr

from songbrain import fp

from .types import SR

FRAME = fp.HOP / fp.SR              # seconds per spectrogram frame
CENTRE = fp.NFFT / fp.SR / 2        # a frame describes the audio around its middle
T_RAD, F_RAD = 7, 9                 # fp.peaks' neighbourhood
BATCH = 8                           # frames handled at once
KEEP = 12.0                         # seconds of peaks remembered

_group = fp._groups(fp.NFFT // 2 + 1)
_edge = np.searchsorted(_group, np.arange(fp.NGRP))


def _vertex(a, b, c):
    """Where between its neighbours a peak b really tops out, -0.5..0.5."""
    d = a - 2 * b + c
    return np.where(d < -1e-6, 0.5 * (a - c) / np.where(d < -1e-6, d, 1), 0.0).clip(-0.5, 0.5)


class Ear:
    """After push() returns True there are new peaks:
      t, k      time (middle of the analysis window) and spectrum bin of each peak
      level     loudest log magnitude per frame and frequency group; frame i is at `at(i)`
      heard     peaks are complete up to this time, about 0.2 s behind the audio
    """

    def __init__(self):
        # The stream resampler holds audio back (tens of ms, varying), so time comes
        # from counting its output, never from when that output arrived.
        self.rs = soxr.ResampleStream(SR, fp.SR, 1, dtype="float32", quality="LQ")
        self.t0 = None                                  # audio time of the first sample
        self.x = np.zeros(0, np.float32)                # samples not yet framed
        self.n = 0                                      # frames made so far
        self.S = np.zeros((0, fp.NFFT // 2 + 1), np.float32)     # the last frames
        self.t, self.k = np.zeros(0), np.zeros(0)
        self.level = np.zeros((0, fp.NGRP), np.float32)
        self.heard = -1.0

    def push(self, x, t):
        if self.t0 is None:
            self.t0 = t - len(x) / SR
        self.x = np.concatenate((self.x, self.rs.resample_chunk(x)))
        if len(self.x) < fp.NFFT + (BATCH - 1) * fp.HOP:
            return False
        S = fp.logspec(self.x)
        self.x = self.x[len(S) * fp.HOP:]
        self.S = np.concatenate((self.S, S))
        self.n += len(S)
        first = self.n - len(self.S)                    # frame number of S[0]
        lo, hi = T_RAD if first else 1, len(self.S) - T_RAD
        if hi <= lo:
            return False
        S = self.S
        top = ndi.maximum_filter(S, size=(2 * T_RAD + 1, 2 * F_RAD + 1), mode="nearest")
        i, k = np.nonzero((S[lo:hi] == top[lo:hi]) & (S[lo:hi] > 0.35))
        i, k = (i + lo)[k > 0], k[k > 0]
        i, k = i[k < S.shape[1] - 1], k[k < S.shape[1] - 1]
        v = S[i, k]
        ti = self._time(first + i + _vertex(S[i - 1, k], v, S[i + 1, k]))
        ki = k + _vertex(S[i, k - 1], v, S[i, k + 1])
        o = np.argsort(ti, kind="stable")
        self.heard = self._time(first + hi - 1)
        old = np.searchsorted(self.t, self.heard - KEEP)
        self.t = np.concatenate((self.t[old:], ti[o]))
        self.k = np.concatenate((self.k[old:], ki[o]))
        rows = np.maximum.reduceat(S[lo:hi], _edge, axis=1)
        self.level = np.concatenate((self.level, rows))[-int(KEEP / FRAME):]
        self.S = S[hi - T_RAD:]
        return True

    def _time(self, frame):
        return self.t0 + frame * FRAME + CENTRE

    def row(self, t):
        """Rows of `level` for times t."""
        r = np.rint((np.asarray(t) - self.heard) / FRAME).astype(int) + len(self.level) - 1
        return np.clip(r, 0, len(self.level) - 1)
