"""Simulate a DJ set and run SongLock over it as a stream."""
import os, sys, time
import numpy as np, soxr
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [_HERE, os.path.dirname(_HERE)]   # tools/, then songbrain/
import fp, match, degrade, songlock
from songlock import SongLock

fp.set_dt(63, 1)
MUSIC = 'C:/Users/gmhai/Downloads/files/music'
db = match.DB('db.npz')
SR = fp.SR
indexed = set(str(f) for f in db.files)
allf = sorted(os.listdir(MUSIC))
UNKNOWN = [f for f in allf if f.endswith('.wav') and f not in indexed]

def load(sid, off, dur):
    return fp.load_wav_mono(os.path.join(MUSIC, str(db.files[sid])), offset=off, dur=dur)

def build_set(segs, xfade=12.0):
    """segs: list of dicts(kind,sid|path,start,dur,scale). Returns audio + truth fn."""
    parts = []
    for s in segs:
        if s['kind'] == 'lib':
            x = load(s['sid'], s['start'], s['dur'] + 4)
        else:
            x = fp.load_wav_mono(os.path.join(MUSIC, s['path']), offset=s['start'], dur=s['dur'] + 4)
        if s.get('scale', 1.0) != 1.0:
            x = degrade.varispeed(x, s['scale'])
        parts.append(x[:int(s['dur'] * SR)])
    n_x = int(xfade * SR)
    out = parts[0].copy()
    marks = [(0.0, segs[0])]
    for p, sg in zip(parts[1:], segs[1:]):
        w = np.linspace(0, 1, n_x, dtype=np.float32)
        tail = out[-n_x:] * (1 - w)
        head = p[:n_x] * w
        marks.append((len(out) / SR - xfade, sg))
        out = np.concatenate([out[:-n_x], tail + head, p[n_x:]])
    return out, marks

def truth_at(t, marks, xfade):
    """Which segment dominates at stream time t, and its library position."""
    cur = None
    for t0, sg in marks:
        if t >= t0 + xfade * 0.5:
            cur = (t0, sg)
    if cur is None:
        cur = marks[0]
    t0, sg = cur
    if sg['kind'] != 'lib':
        return None, None
    # stream time since this segment's own start
    el = t - (t0 if t0 == 0.0 else t0)
    return sg['sid'], sg['start'] + el * sg.get('scale', 1.0)

if __name__ == '__main__':
    rng = np.random.default_rng(int(sys.argv[1]) if len(sys.argv) > 1 else 2)
    valid = [i for i in range(db.nsongs) if db.durs[i] > 150]
    a, b, c = [int(v) for v in rng.choice(valid, 3, replace=False)]
    unk = str(rng.choice(UNKNOWN)) if UNKNOWN else None
    XF = 12.0
    segs = [dict(kind='lib', sid=a, start=30, dur=70, scale=1.00),
            dict(kind='lib', sid=b, start=40, dur=70, scale=1.06),
            dict(kind='unk', path=unk, start=30, dur=50, scale=1.00),
            dict(kind='lib', sid=c, start=25, dur=70, scale=0.94)]
    print('SET:', str(db.files[a])[:32], '->', str(db.files[b])[:32], '(+6%) ->',
          (unk or 'NONE')[:32], '(UNKNOWN) ->', str(db.files[c])[:32], '(-6%)')
    print(f'{len(UNKNOWN)} unindexed files available as true impostors')
    audio, marks = build_set(segs, XF)
    print('set length %.0fs' % (len(audio) / SR))

    lock = SongLock(db)
    HOP = int(0.25 * SR)
    rows = []; cpu = 0.0
    for i in range(0, len(audio) - HOP, HOP):
        t = (i + HOP) / SR
        lock.push(audio[i:i + HOP], t)
        t0 = time.perf_counter(); r = lock.tick(); cpu += time.perf_counter() - t0
        ts, tp = truth_at(t, marks, XF)
        rows.append((t, r['state'], r['sid'], r['pos'], r['scale'], ts, tp))
    dur = len(audio) / SR
    print('CPU %.1fs for %.0fs of audio = %.1f%% of one core' % (cpu, dur, 100 * cpu / dur))

    # --- metrics ---
    seg_bounds = [(m[0] + XF * 0.5, m[1]) for m in marks]
    print('\n t     state      sid  pos      truth_sid truth_pos  poserr')
    for t, st, sid, pos, sc, ts, tp in rows[::12]:
        e = '' if (pos is None or tp is None or sid != ts) else '%+.3fs' % (pos - tp)
        print('%6.1f %-9s %4s %8s %9s %9s  %s' % (
            t, st, sid, '%.1f' % pos if pos else '-', ts, '%.1f' % tp if tp else '-', e))
    # lock latency after each transition
    print('\nLOCK LATENCY per segment:')
    for k, (t0, sg) in enumerate(marks):
        if sg['kind'] != 'lib': continue
        want = sg['sid']; t_dom = t0 + XF * 0.5 if k else 0.0
        lat = None
        for t, st, sid, pos, sc, ts, tp in rows:
            if t < t_dom: continue
            if st == 'LOCKED' and sid == want:
                _, tp2 = truth_at(t, marks, XF)
                if tp2 and abs(pos - tp2) < 0.5:
                    lat = t - t_dom; break
        print('  seg%d %-34s scale=%.2f  locked %s after dominance' % (
            k, str(db.files[want])[:34], sg.get('scale', 1.0),
            '%.1fs' % lat if lat is not None else 'NEVER'))
    # false locks during the unknown segment
    for k, (t0, sg) in enumerate(marks):
        if sg['kind'] != 'unk': continue
        w = [r for r in rows if t0 + XF <= r[0] <= t0 + sg['dur']]
        fl = [r for r in w if r[1] == 'LOCKED']
        print('\nUNKNOWN segment (%.0fs..%.0fs): %d/%d ticks LOCKED (false) ; states=%s' % (
            t0 + XF, t0 + sg['dur'], len(fl), len(w), sorted(set(r[1] for r in w))))
    ok = [(r[3] - r[6]) for r in rows if r[2] is not None and r[5] == r[2] and r[6] is not None and r[1] == 'LOCKED']
    if ok:
        e = np.abs(ok)
        print('\nPOSITION ERROR while correctly LOCKED: n=%d med=%.0fms p90=%.0fms '
              'p99=%.0fms max=%.0fms | ticks with |err|>1s: %d (%.2f%%)' % (
            len(e), np.median(e) * 1000, np.percentile(e, 90) * 1000,
            np.percentile(e, 99) * 1000, e.max() * 1000,
            int((e > 1.0).sum()), 100 * float((e > 1.0).mean())))
