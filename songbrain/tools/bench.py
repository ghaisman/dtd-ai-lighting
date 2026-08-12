"""CPU cost of the live query paths, on this machine."""
import os, sys, time
import numpy as np, soxr
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [_HERE, os.path.dirname(_HERE)]   # tools/, then songbrain/
import fp, match
fp.set_dt(63, 1)
db = match.DB('db.npz')
MUSIC = 'C:/Users/gmhai/Downloads/files/music'
x0 = fp.load_wav_mono(os.path.join(MUSIC, str(db.files[3])), offset=60, dur=12)

def timeit(f, n=20):
    f(); t0 = time.perf_counter()
    for _ in range(n): f()
    return (time.perf_counter() - t0) / n * 1e3

GRID = [0.92, 0.96, 1.00, 1.04, 1.08]

for L in (4.0, 6.0):
    y = x0[:int(L * fp.SR)]
    print(f'\n--- query window {L}s ---')
    t_rs = timeit(lambda: soxr.resample(y, fp.SR, fp.SR * 1.04, quality='HQ'))
    t_sp = timeit(lambda: fp.logspec(y))
    S = fp.logspec(y)
    t_pk = timeit(lambda: fp.peaks(S))
    ti, fi = fp.peaks(S)
    t_hs = timeit(lambda: fp.make_hashes(ti, fi))
    k, qt = fp.make_hashes(ti, fi)
    t_lk = timeit(lambda: db.lookup2(k, qt, 1.0))
    print(f'  resample {t_rs:5.2f}ms  logspec {t_sp:5.2f}ms  peaks {t_pk:5.2f}ms '
          f'hash {t_hs:5.2f}ms  lookup {t_lk:5.2f}ms   (nhash={k.size})')

    def track():
        z = soxr.resample(y, fp.SR, fp.SR * 1.037, quality='HQ')
        S = fp.logspec(z); ti, fi = fp.peaks(S)
        k, qt = fp.make_hashes(ti, fi)
        return db.lookup2(k, qt, 1.0, ncand=4)

    def search():
        out = []
        S0 = fp.logspec(y); t0, f0 = fp.peaks(S0)
        for s in GRID:                      # varispeed family
            z = soxr.resample(y, fp.SR, fp.SR * s, quality='HQ') if s != 1.0 else y
            S = fp.logspec(z); ti, fi = fp.peaks(S)
            k, qt = fp.make_hashes(ti, fi)
            out.append(db.lookup2(k, qt, 1.0))
        for s in GRID:                      # key-lock family (reuses peaks)
            if s == 1.0: continue
            k, qt = fp.make_hashes(t0, f0, tscale=s)
            out.append(db.lookup2(k, qt, s))
        return out

    print(f'  TRACK  (1 scale)          : {timeit(track, 20):6.1f} ms')
    print(f'  SEARCH (5 vari + 4 keylock): {timeit(search, 10):6.1f} ms')

print('\nindex RAM:', (db.sid.nbytes + db.tim.nbytes + db.offs.nbytes) / 1e6, 'MB',
      f'({db.sid.size:,} postings, {db.nsongs} songs)')
