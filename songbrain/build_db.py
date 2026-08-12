"""Build the constellation index over the whole library, multiprocess."""
import os, sys, glob, time, pickle
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fp

MUSIC = 'C:/Users/gmhai/Downloads/files/music'
OUT = os.environ.get('DBOUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'db.npz'))


DTMAX = int(os.environ.get('DTMAX', 63))
DTQ = int(os.environ.get('DTQ', 1))
fp.set_dt(DTMAX, DTQ)


def one(args):
    i, path = args
    fp.set_dt(DTMAX, DTQ)
    t0 = time.perf_counter()
    try:
        x = fp.load_wav_mono(path)
    except Exception as e:
        return i, None, None, 0.0, 0.0, str(e)
    tload = time.perf_counter() - t0
    t0 = time.perf_counter()
    S = fp.logspec(x)
    ti, fi = fp.peaks(S)
    k, tt = fp.make_hashes(ti, fi)
    tfp = time.perf_counter() - t0
    return i, k, tt.astype(np.uint16), len(x) / fp.SR, tload + tfp, None


if __name__ == '__main__':
    from multiprocessing import Pool
    files = sorted(glob.glob(os.path.join(MUSIC, '*.wav')))
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else len(files)
    files = files[:limit]
    print(f'{len(files)} files', flush=True)
    t_wall = time.perf_counter()
    keys_all, sid_all, tim_all = [], [], []
    durs = np.zeros(len(files)); cpu = 0.0
    with Pool(6) as pool:
        for n, (i, k, tt, dur, tsec, err) in enumerate(
                pool.imap_unordered(one, list(enumerate(files)), chunksize=2)):
            if err:
                print('ERR', files[i], err, flush=True); continue
            keys_all.append(k); tim_all.append(tt)
            sid_all.append(np.full(k.size, i, np.uint16))
            durs[i] = dur; cpu += tsec
            if n % 50 == 0:
                print(f'  {n}/{len(files)} {time.perf_counter()-t_wall:.0f}s', flush=True)
    wall = time.perf_counter() - t_wall
    keys = np.concatenate(keys_all); sids = np.concatenate(sid_all); tims = np.concatenate(tim_all)
    print(f'wall {wall:.1f}s  cpu {cpu:.1f}s  audio {durs.sum():.0f}s '
          f'(cpu realtime x{durs.sum()/cpu:.0f})  hashes {keys.size:,}', flush=True)

    # CSR index over the 18-bit key space
    NKEY = fp.NBANDS * fp.NBANDS * fp.NDT
    order = np.argsort(keys, kind='stable')
    keys_s = keys[order]; sids_s = sids[order]; tims_s = tims[order]
    counts = np.bincount(keys_s.astype(np.int64), minlength=NKEY)
    offs = np.zeros(NKEY + 1, np.int64); np.cumsum(counts, out=offs[1:])
    np.savez(OUT, offs=offs, sid=sids_s, tim=tims_s, durs=durs,
             files=np.array([os.path.basename(f) for f in files]))
    print('saved', OUT, os.path.getsize(OUT) / 1e6, 'MB')
    nz = counts[counts > 0]
    print(f'keys used {nz.size:,}/{NKEY:,}  postings/key mean {nz.mean():.1f} '
          f'median {np.median(nz):.0f} p99 {np.percentile(nz,99):.0f} max {nz.max():,}')
