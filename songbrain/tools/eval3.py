"""Comprehensive eval with the fast matcher: all degradations + impostors."""
import os, sys, time, json
import numpy as np
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [_HERE, os.path.dirname(_HERE)]   # tools/, then songbrain/
import fp, match, degrade

MUSIC = 'C:/Users/gmhai/Downloads/files/music'
db = match.DB()
FR = fp.SR / fp.HOP
rng = np.random.default_rng(7)
valid = [i for i in range(db.nsongs) if db.durs[i] > 30]
SONGS = [int(s) for s in rng.choice(valid, 30, replace=False)]
BPO = fp.BANDS_PER_OCT

def load_clip(sid, off, dur):
    return fp.load_wav_mono(os.path.join(MUSIC, str(db.files[sid])), offset=off, dur=dur)

def sweep(step=0.025, lo=0.92, hi=1.08, mode='both'):
    ss = [1.0]; v = 1.0
    while v < hi: v *= (1+step); ss.append(min(v,hi))
    v = 1.0
    while v > lo: v /= (1+step); ss.append(max(v,lo))
    ss = sorted(set(round(s,5) for s in ss))
    g = []
    for s in ss:
        if mode in ('time','both'): g.append((s,0))
        if mode in ('vari','both'):
            bo = int(round(-np.log2(s)*BPO))
            if (s,bo) not in g: g.append((s,bo))
    return sorted(set(g))

GRID1 = [(1.0,0)]
GRIDF = sweep()

def probe(seg, grid, exclude=None):
    t0 = time.perf_counter()
    S = fp.logspec(seg); ti, fi = fp.peaks(S)
    t_fp = time.perf_counter()-t0
    best = None; second = 0
    for ts, bo in grid:
        k, qt = fp.make_hashes(ti, fi, tscale=ts, boff=bo)
        if k.size == 0: continue
        res, _ = db.lookup2(k, qt, ts)
        for s, o, v in res:
            if exclude is not None and s == exclude: continue
            if best is None or v > best[2]:
                if best is not None and best[0] != s: second = max(second, best[2])
                best = (s, o, v, ts, bo)
            elif s != best[0]: second = max(second, v)
    return best, second, t_fp, time.perf_counter()-t0

def run(name, tf, grid, qlens=(2,3,4,6,8), nclip=3, exclude_self=False, dur=10.0):
    rows=[]
    for sid in SONGS:
        D = db.durs[sid]
        for j in range(nclip):
            off = 20 + (D-45)*(j+0.5)/nclip
            x = load_clip(sid, off, dur+2)
            y, s_true = tf(x, sid)
            for L in qlens:
                seg = y[:int(L*fp.SR)]
                if len(seg) < fp.NFFT*4: continue
                ex = sid if exclude_self else None
                best, second, t_fp, t_tot = probe(seg, grid, exclude=ex)
                if best is None:
                    rows.append((L, False, 0, 0, None, t_tot, None)); continue
                s1,o1,v1,ts1,bo1 = best
                ok = (s1==sid) and not exclude_self
                err = (o1 - off*FR*1.0)/FR if ok else None
                rows.append((L, ok, v1, second, err, t_tot, ts1))
    print(f'\n--- {name} (grid={len(grid)}) ---')
    for L in qlens:
        r=[x for x in rows if x[0]==L]
        if not r: continue
        acc=np.mean([x[1] for x in r]); v1=np.array([x[2] for x in r]); v2=np.array([x[3] for x in r])
        ms=np.mean([x[5] for x in r])*1e3
        e=np.array([abs(x[4]) for x in r if x[1] and x[4] is not None])
        s=(f'  L={L}s acc={acc*100:5.1f}% v1 med={np.median(v1):5.0f} p10={np.percentile(v1,10):4.0f} '
           f'max={v1.max():5.0f} v1/v2 med={np.median(v1/np.maximum(v2,1)):6.1f} {ms:5.1f}ms')
        if e.size: s+=f' |err| med={np.median(e)*1000:5.0f}ms p95={np.percentile(e,95)*1000:6.0f}ms'
        print(s)
    return rows

ID = lambda x, sid: (x, 1.0)

if __name__=='__main__':
    w=sys.argv[1]
    out={}
    if w=='a':
        out['clean']=run('CLEAN tscale=1', ID, GRID1)
        out['clean_sweep']=run('CLEAN full sweep', ID, GRIDF)
        out['imp']=run('IMPOSTOR (self excluded) tscale=1', ID, GRID1, exclude_self=True)
        out['imp_sweep']=run('IMPOSTOR full sweep', ID, GRIDF, exclude_self=True)
    if w=='b':
        for s in (1.08,0.92):
            out[f'ts{s}']=run(f'TIMESTRETCH {s} full sweep',
                lambda x,sid,s=s:(degrade.timestretch(x,s),s), GRIDF, qlens=(3,4,6,8))
            out[f'vs{s}']=run(f'VARISPEED {s} full sweep',
                lambda x,sid,s=s:(degrade.varispeed(x,s),s), GRIDF, qlens=(3,4,6,8))
            # BPM-guided: exact scale known (what BeatClock would give)
            out[f'ts{s}g']=run(f'TIMESTRETCH {s} BPM-guided (1 scale)',
                lambda x,sid,s=s:(degrade.timestretch(x,s),s), [(s,0)], qlens=(3,4,6,8))
            out[f'vs{s}g']=run(f'VARISPEED {s} BPM-guided (1 scale)',
                lambda x,sid,s=s:(degrade.varispeed(x,s),s),
                [(s,int(round(-np.log2(s)*BPO)))], qlens=(3,4,6,8))
    if w=='c':
        out['lp800']=run('LOWPASS 800Hz (bass-only)', lambda x,sid:(degrade.lowpass(x,800),1.0), GRID1, qlens=(3,4,6,8))
        out['lp2k']=run('LOWPASS 2kHz', lambda x,sid:(degrade.lowpass(x,2000),1.0), GRID1, qlens=(3,4,6,8))
        out['hp300']=run('HIGHPASS 300Hz (bass kill)', lambda x,sid:(degrade.highpass(x,300),1.0), GRID1, qlens=(3,4,6,8))
        out['lim']=run('LIMITER/clip', lambda x,sid:(degrade.limiter(x,0.3),1.0), GRID1, qlens=(3,4,6,8))
        out['quiet']=run('-20 dB', lambda x,sid:(degrade.gain(x,-20),1.0), GRID1, qlens=(3,4,6,8))
    if w=='d':
        others = [s for s in valid if s not in SONGS]
        def mk(w_):
            def tf(x, sid):
                o = int(rng.choice(others))
                b = load_clip(o, 40, len(x)/fp.SR)
                return degrade.blend(x, b, w_), 1.0
            return tf
        for w_ in (0.3,0.5,0.7):
            out[f'blend{w_}']=run(f'BLEND with other song, other weight={w_}', mk(w_), GRID1, qlens=(3,4,6,8))
    json.dump({k:[[r[0],r[1],r[2],r[3],r[4],r[5]] for r in v] for k,v in out.items()},
              open(f'res_{w}.json','w'))
