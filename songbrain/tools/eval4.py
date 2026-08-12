"""Tolerance curves: how fast do votes decay with residual scale error?

Two correction families:
  RESAMPLE  - undo varispeed by resampling the query by 1/s  (exact inverse)
  DTSCALE   - undo key-locked time-stretch by scaling hash dt by s (freq untouched)
Both are also what a multi-scale OFFLINE index would do, so the decay curve sets
the grid step for either design.
"""
import os, sys, time
import numpy as np, soxr
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [_HERE, os.path.dirname(_HERE)]   # tools/, then songbrain/
import fp, match, degrade, eval3 as E

db = E.db
FR = fp.SR / fp.HOP

def votes_resample(y, s_grid, sid):
    """Correct varispeed by resampling query by 1/s_grid, then plain match."""
    z = soxr.resample(y, fp.SR, fp.SR * s_grid, quality='HQ') if s_grid != 1.0 else y
    S = fp.logspec(z); ti, fi = fp.peaks(S)
    k, qt = fp.make_hashes(ti, fi)
    if k.size == 0: return 0
    res, _ = db.lookup2(k, qt, 1.0)
    return next((v for ss, o, v in res if ss == sid), 0)

def votes_dtscale(y, s_grid, sid):
    S = fp.logspec(y); ti, fi = fp.peaks(S)
    k, qt = fp.make_hashes(ti, fi, tscale=s_grid)
    if k.size == 0: return 0
    res, _ = db.lookup2(k, qt, s_grid)
    return next((v for ss, o, v in res if ss == sid), 0)

if __name__ == '__main__':
    L = 8.0
    s_true_list = [1.06]
    resid = [0.0, 0.005, 0.01, 0.015, 0.02, 0.03, 0.04]
    songs = E.SONGS[:14]
    for fam, deg, corr in (('VARISPEED->resample', degrade.varispeed, votes_resample),
                           ('TIMESTRETCH->dtscale', degrade.timestretch, votes_dtscale)):
        for s_true in s_true_list:
            acc = {r: [] for r in resid}
            base = []
            for sid in songs:
                D = db.durs[sid]
                for j in range(2):
                    off = 20 + (D - 45) * (j + 0.5) / 2
                    x = E.load_clip(sid, off, L + 3)
                    y = deg(x, s_true)[:int(L * fp.SR)]
                    b = corr(y, s_true, sid)          # perfect correction
                    base.append(b)
                    for r in resid:
                        acc[r].append(corr(y, s_true * (1 + r), sid))
            base = np.array(base, float)
            print(f'\n{fam}  s_true={s_true}  L={L}s  n={len(base)}')
            print(f'  perfect-correction votes: med={np.median(base):.0f} p10={np.percentile(base,10):.0f}')
            for r in resid:
                v = np.array(acc[r], float)
                frac = v / np.maximum(base, 1)
                print(f'   residual {r*100:4.1f}%: votes med={np.median(v):6.1f} '
                      f'p10={np.percentile(v,10):5.1f}  retained med={np.median(frac)*100:5.1f}%')
