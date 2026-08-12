"""Constellation fingerprinter — custom reimplementation (Shazam/audfprint style).

Design targets:
  * cheap enough to run live at 86 Hz alongside the analyzer
  * tempo-shift robust via QUERY-SIDE time-scale sweep (and optional log-freq offset
    for varispeed, where pitch moves with tempo)
  * pure numpy/scipy/soxr/soundfile — no new runtime deps

Every constant here is MEASURED (R2), not guessed. The index and every query
MUST use identical parameters — a mismatch builds a valid-looking index that
simply never matches, with no error anywhere. `params()` exists so build_db.py
can bake them into the .npz and match.DB can assert them on load.
"""
from __future__ import annotations
import numpy as np
import scipy.ndimage as ndi
import time, os

# ---------------------------------------------------------------- audio io
SR = 8000

def load_wav_mono(path, sr=SR, offset=0.0, dur=None):
    """Mono float32 at `sr`, via soundfile (never the stdlib `wave` module —
    it mis-reads odd-frame-count files, which is how 'HAARPER - The Alchemist'
    presented as 'cannot reshape array of size 4718553 into shape (2)')."""
    import soundfile as sf
    import soxr
    info = sf.info(str(path))
    fr = info.samplerate
    start = max(0, int(offset * fr))
    frames = -1 if dur is None else max(0, int(dur * fr))
    x, fr = sf.read(str(path), dtype='float32', start=start, frames=frames,
                    always_2d=True)
    x = x.mean(axis=1) if x.shape[1] > 1 else x[:, 0]
    x = np.ascontiguousarray(x, dtype=np.float32)
    if fr != sr:
        x = soxr.resample(x, fr, sr, quality='HQ')
    return np.asarray(x, dtype=np.float32)

# ---------------------------------------------------------------- spectrogram
NFFT = 512          # 64 ms @ 8 kHz
HOP  = 128          # 16 ms  -> 62.5 fps
_WIN = np.hanning(NFFT).astype(np.float32)

def logspec(x, nfft=NFFT, hop=HOP):
    n = 1 + (len(x) - nfft) // hop
    if n <= 0:
        return np.zeros((0, nfft // 2 + 1), np.float32)
    idx = np.arange(nfft)[None, :] + hop * np.arange(n)[:, None]
    fr = x[idx] * _WIN
    S = np.abs(np.fft.rfft(fr, n=nfft, axis=1)).astype(np.float32)
    return np.log1p(S * 1000.0)     # log compression -> EQ becomes ~additive

# ---------------------------------------------------------------- peaks
BLOCK = 32       # frames per selection block (~0.5 s)
NGRP  = 4        # frequency groups
PER_CELL = 3     # peaks kept per (block, group)  -> ~24 peaks/s

_grp_of_bin = None
def _groups(nbin):
    """Split rfft bins into NGRP log-spaced groups."""
    global _grp_of_bin
    if _grp_of_bin is None or _grp_of_bin.size != nbin:
        f = np.fft.rfftfreq(NFFT, 1.0 / SR)
        e = np.geomspace(100.0, 3800.0, NGRP + 1)
        g = np.searchsorted(e, np.maximum(f, 1.0)) - 1
        _grp_of_bin = np.clip(g, 0, NGRP - 1).astype(np.int32)
    return _grp_of_bin

def peaks(S, t_rad=7, f_rad=9, min_db=0.35, per_cell=PER_CELL,
          block=BLOCK, hop=HOP, sr=SR):
    """Local maxima, selected with a LOCAL density budget.

    Peaks are kept top-`per_cell` within each (time-block x frequency-group)
    cell. This is essential: a global top-N budget starves quiet passages in a
    full-song index while a short query of that same passage keeps its full
    quota, so the two never agree. Local selection also survives EQ moves,
    because each frequency group keeps its own peaks independently.
    """
    if S.shape[0] == 0:
        return np.zeros(0, np.int32), np.zeros(0, np.int32)
    mx = ndi.maximum_filter(S, size=(2 * t_rad + 1, 2 * f_rad + 1), mode='nearest')
    m = (S == mx) & (S > min_db)
    ti, fi = np.nonzero(m)
    if ti.size == 0:
        return ti.astype(np.int32), fi.astype(np.int32)
    v = S[ti, fi]
    g = _groups(S.shape[1])[fi]
    cell = (ti // block).astype(np.int64) * NGRP + g
    # rank within cell: sort by (cell, -value) then take first per_cell of each
    order = np.lexsort((-v, cell))
    c_o = cell[order]
    rank = np.arange(c_o.size) - np.repeat(
        np.flatnonzero(np.concatenate(([True], c_o[1:] != c_o[:-1]))),
        np.diff(np.concatenate((np.flatnonzero(
            np.concatenate(([True], c_o[1:] != c_o[:-1]))), [c_o.size]))))
    keep = order[rank < per_cell]
    ti, fi = ti[keep], fi[keep]
    o = np.argsort(ti, kind='stable')
    return ti[o].astype(np.int32), fi[o].astype(np.int32)

# ---------------------------------------------------------------- hashing
# frequency quantisation: log-spaced bands so a varispeed pitch shift is a
# constant additive offset in band index.
NBANDS = 64
_FMIN, _FMAX = 100.0, 3800.0
_freqs = np.fft.rfftfreq(NFFT, 1.0 / SR)
_band_of_bin = np.clip(
    np.floor(NBANDS * np.log(np.maximum(_freqs, 1.0) / _FMIN) / np.log(_FMAX / _FMIN)),
    0, NBANDS - 1).astype(np.int16)
# bands/octave: NBANDS / log2(FMAX/FMIN)
BANDS_PER_OCT = NBANDS / np.log2(_FMAX / _FMIN)

FANOUT = 8
DT_MIN, DT_MAX = 2, 63          # frames (32 ms .. 1.0 s)
DT_Q = 1                        # frames per dt bucket (coarser = wider scale tol)
NDT = 64                        # dt buckets in the key packing

def set_dt(dt_max=63, dt_q=1):
    """Reconfigure dt range/quantisation. Index and query MUST agree."""
    global DT_MAX, DT_Q, NDT
    DT_MAX, DT_Q = dt_max, dt_q
    NDT = dt_max // dt_q + 1

def make_hashes(ti, fi, fanout=FANOUT, dt_min=DT_MIN, dt_max=None,
                tscale=1.0, boff=0):
    """Pair each anchor with the next `fanout` peaks.

    tscale: multiply observed dt by this before quantising (query-side tempo fix;
            tscale = live_bpm/lib_bpm ... i.e. >1 if the live copy is SLOWER).
    boff:   additive band offset (query-side varispeed pitch fix).
    Returns (keys uint32, times int32) where time = anchor frame (query timeline).
    """
    if dt_max is None:
        dt_max = DT_MAX
    if ti.size == 0:
        return np.zeros(0, np.uint32), np.zeros(0, np.int32)
    b = _band_of_bin[fi].astype(np.int32) + boff
    keys, times = [], []
    n = ti.size
    for k in range(1, fanout + 1):
        a = np.arange(0, n - k)
        dt = (ti[a + k] - ti[a]).astype(np.float64) * tscale
        dtq = np.rint(dt / DT_Q).astype(np.int32)
        ok = (dtq >= max(1, dt_min // DT_Q)) & (dtq < NDT) & (b[a] >= 0) \
             & (b[a] < NBANDS) & (b[a + k] >= 0) & (b[a + k] < NBANDS)
        if not ok.any():
            continue
        a = a[ok]
        key = (b[a].astype(np.uint32) * NBANDS + b[a + k].astype(np.uint32)) \
              * np.uint32(NDT) + dtq[ok].astype(np.uint32)
        keys.append(key)
        times.append(ti[a])
    if not keys:
        return np.zeros(0, np.uint32), np.zeros(0, np.int32)
    return np.concatenate(keys), np.concatenate(times).astype(np.int32)


def fingerprint_audio(x, **kw):
    S = logspec(x)
    ti, fi = peaks(S, **kw)
    return ti, fi


# ---------------------------------------------------------------- params
# The silent footgun (R2): fp.set_dt() must be called identically before
# building and before querying. Bake these into the index, assert on load.
PARAM_KEYS = ('SR', 'NFFT', 'HOP', 'NBANDS', 'FMIN', 'FMAX', 'FANOUT',
              'DT_MIN', 'DT_MAX', 'DT_Q', 'NDT', 'BLOCK', 'NGRP', 'PER_CELL')


def params() -> dict:
    """Current fingerprint parameters, as a flat dict of numbers."""
    return dict(SR=SR, NFFT=NFFT, HOP=HOP, NBANDS=NBANDS, FMIN=_FMIN,
                FMAX=_FMAX, FANOUT=FANOUT, DT_MIN=DT_MIN, DT_MAX=DT_MAX,
                DT_Q=DT_Q, NDT=NDT, BLOCK=BLOCK, NGRP=NGRP, PER_CELL=PER_CELL)


def assert_params(other: dict, where: str = 'index') -> None:
    """Raise unless `other` matches the live parameters exactly."""
    cur = params()
    bad = {k: (other.get(k), cur[k]) for k in PARAM_KEYS
           if not np.isclose(float(other.get(k, np.nan)), float(cur[k]))}
    if bad:
        detail = ', '.join(f'{k}: {where}={a!r} live={b!r}' for k, (a, b) in bad.items())
        raise ValueError(
            f'fingerprint parameter mismatch ({detail}). The {where} was built '
            f'with different settings and would silently never match; rebuild '
            f'it with songbrain/build_db.py.')
