"""Compare dt-quantisation configs: specificity vs scale tolerance."""
import os, sys, time
import numpy as np, soxr
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [_HERE, os.path.dirname(_HERE)]   # tools/, then songbrain/
import fp, match, degrade

MUSIC = 'C:/Users/gmhai/Downloads/files/music'
CONFIGS = [('A dt<=63 q=1', 'db.npz', 63, 1),
           ('B dt<=63 q=2', 'dbB.npz', 63, 2),
           ('C dt<=31 q=1', 'dbC.npz', 31, 1)]
L = 8.0

def clip(db, sid, off, dur):
    return fp.load_wav_mono(os.path.join(MUSIC, str(db.files[sid])), offset=off, dur=dur)

def votes(db, y, sid, s_corr):
    z = soxr.resample(y, fp.SR, fp.SR * s_corr, quality='HQ') if s_corr != 1.0 else y
    S = fp.logspec(z); ti, fi = fp.peaks(S)
    k, qt = fp.make_hashes(ti, fi)
    if k.size == 0: return 0, 0
    res, _ = db.lookup2(k, qt, 1.0)
    v = next((v for ss, o, v in res if ss == sid), 0)
    imp = max([v for ss, o, v in res if ss != sid] + [0])
    return v, imp

if __name__ == '__main__':
    rng = np.random.default_rng(11)
    resid = [0.0, 0.01, 0.02, 0.03, 0.04]
    for name, path, dtmax, dtq in CONFIGS:
        fp.set_dt(dtmax, dtq)
        db = match.DB(os.path.join(os.path.dirname(os.path.abspath(__file__)), path))
        valid = [i for i in range(db.nsongs) if db.durs[i] > 60]
        songs = [int(s) for s in rng.choice(valid, 16, replace=False)]
        cl, im, tol = [], [], {r: [] for r in resid}
        for sid in songs:
            D = db.durs[sid]
            for j in range(2):
                off = 20 + (D - 45) * (j + 0.5) / 2
                x = clip(db, sid, off, L + 3)
                v, i2 = votes(db, x[:int(L * fp.SR)], sid, 1.0)
                cl.append(v); im.append(i2)
                y = degrade.varispeed(x, 1.06)[:int(L * fp.SR)]
                for r in resid:
                    vv, _ = votes(db, y, sid, 1.06 * (1 + r))
                    tol[r].append(vv)
        cl = np.array(cl, float)
        print(f'\n=== {name} ===')
        print(f'  clean votes med={np.median(cl):5.0f} p10={np.percentile(cl,10):5.0f} | '
              f'best-impostor-in-top3 med={np.median(im):.0f} max={max(im)}')
        for r in resid:
            v = np.array(tol[r], float)
            print(f'   varispeed 1.06, residual {r*100:4.1f}%: votes med={np.median(v):6.1f} '
                  f'p10={np.percentile(v,10):5.1f}  retained={np.median(v/np.maximum(cl,1))*100:5.1f}%')
