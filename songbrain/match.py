import os, sys, time
import numpy as np
if __package__ in (None, ''):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import fp
else:
    from . import fp

HERE = os.path.dirname(os.path.abspath(__file__))

MAXPOST = 200        # stop-list: ignore query hashes hitting hotter keys than this

class DB:
    def __init__(self, path=os.path.join(HERE, 'db.npz')):
        z = np.load(path, allow_pickle=False)
        self.offs = z['offs']; self.sid = z['sid']; self.tim = z['tim']
        self.durs = z['durs']; self.files = [str(s) for s in z['files']]
        self.nsongs = len(self.files)
        self.cnt = np.diff(self.offs)
        # Stable content-hash ids. `sid` is only this build's row number: the
        # library grows, and a positional id would renumber every song after an
        # insert, silently repointing any stored reference (R2).
        self.song_keys = ([str(s) for s in z['song_keys']]
                          if 'song_keys' in z.files else [])
        self.built_at = (str(z['built_at']) if 'built_at' in z.files else '?')
        # Index and query MUST agree on every fingerprint parameter. A mismatch
        # builds a valid-looking index that never matches, with no error — so
        # the parameters are baked in at build time and asserted here.
        if 'params_k' in z.files:
            stored = {str(k): float(v)
                      for k, v in zip(z['params_k'], z['params_v'])}
            fp.assert_params(stored, where=os.path.basename(path))
        else:
            import warnings
            warnings.warn(
                f'{path} carries no baked fingerprint parameters (built by an '
                f'older build_db). It cannot be verified against the live '
                f'settings; rebuild with songbrain/build_db.py.', stacklevel=2)
        z.close()

    def key_of(self, sid: int) -> str:
        """Stable content-hash id of a row, or '' for a legacy index."""
        return self.song_keys[sid] if 0 <= sid < len(self.song_keys) else ''

    def lookup2(self, keys, qtimes, tscale, maxpost=MAXPOST, ncand=8,
                off_bin=4, topk=3):
        """Stop-listed, two-pass scoring. Returns [(sid, off_frames, votes)]."""
        c = self.cnt[keys]
        m = (c > 0) & (c <= maxpost)
        if not m.any():
            return [], 0
        st = self.offs[keys[m]]; cnt = c[m]
        qt = qtimes[m] * tscale
        total = int(cnt.sum())
        idx = np.repeat(st, cnt) + (np.arange(total) - np.repeat(np.cumsum(cnt) - cnt, cnt))
        sids = self.sid[idx]
        qrep = np.repeat(qt, cnt)
        # pass 1: which songs are even plausible
        hist = np.bincount(sids, minlength=self.nsongs)
        cand = np.argpartition(-hist, min(ncand, self.nsongs - 1))[:ncand]
        cand = cand[hist[cand] > 0]
        if cand.size == 0:
            return [], total
        # pass 2: offset histogram, candidates only
        sel = np.isin(sids, cand)
        offs = self.tim[idx[sel]].astype(np.int64) - np.rint(qrep[sel]).astype(np.int64)
        ss = sids[sel]
        NB = 1 << 14                       # 16384 bins * off_bin frames
        ob = np.clip((offs + 4096) // off_bin, 0, NB - 2)
        remap = np.zeros(self.nsongs, np.int64); remap[cand] = np.arange(cand.size)
        comb = remap[ss] * NB + ob
        h = np.bincount(comb, minlength=cand.size * NB)
        h = h.reshape(cand.size, NB)
        h2 = h[:, :-1] + h[:, 1:]          # 2-bin sliding window
        flat = np.argmax(h2.reshape(cand.size, -1), axis=1)
        vals = h2[np.arange(cand.size), flat]
        order = np.argsort(-vals)[:topk]
        out = []
        for i in order:
            coarse = int(flat[i] * off_bin - 4096)
            s = int(cand[i])
            # refine to 1-frame resolution within the winning window
            mm = (ss == s) & (offs >= coarse - off_bin) & (offs < coarse + 2 * off_bin)
            if mm.any():
                oo = offs[mm]
                lo = oo.min()
                hh = np.bincount(oo - lo)
                fine = int(lo + np.argmax(hh))
            else:
                fine = coarse
            out.append((s, fine, int(vals[i])))
        self._last = dict(sids=ss, offs=offs, qt=qrep[sel])
        return out, total

    def refine(self, sid, off, tol=3):
        """Least-squares fit lib_frame = a + b*query_frame over inliers of the
        winning (song, offset) hypothesis. b is the exact tempo ratio."""
        d = getattr(self, '_last', None)
        if not d:
            return None
        m = (d['sids'] == sid) & (np.abs(d['offs'] - off) <= tol)
        n = int(m.sum())
        if n < 8:
            return None
        q = d['qt'][m]; L = d['offs'][m] + q      # library frame of each vote
        A = np.vstack([np.ones_like(q), q]).T
        coef, *_ = np.linalg.lstsq(A, L, rcond=None)
        resid = L - A @ coef
        return dict(a=float(coef[0]), b=float(coef[1]), n=n,
                    rms=float(np.sqrt((resid ** 2).mean())))

    def lookup(self, keys, qtimes, tscale):
        """Return (sid, offset) arrays for all postings of the query hashes.
        offset = lib_frame - query_frame*tscale  (library timeline anchor)."""
        st = self.offs[keys]; en = self.offs[keys.astype(np.int64) + 1]
        cnt = (en - st).astype(np.int64)
        m = cnt > 0
        if not m.any():
            return np.zeros(0, np.uint16), np.zeros(0, np.int32), 0
        st = st[m]; cnt = cnt[m]; qt = (qtimes[m] * tscale)
        total = int(cnt.sum())
        # expand CSR ranges
        idx = np.repeat(st, cnt) + (np.arange(total) - np.repeat(np.cumsum(cnt) - cnt, cnt))
        sids = self.sid[idx]
        offs = self.tim[idx].astype(np.int32) - np.rint(np.repeat(qt, cnt)).astype(np.int32)
        return sids, offs, total


OFF_BIN = 2      # frames per offset bin (32 ms) -- absorbs tempo-estimate residual
_OFF_SHIFT = 8192   # keeps binned offsets non-negative
_NB = 1 << 17       # bins per song in the combined key

def score(db, sids, offs, off_bin=OFF_BIN, topk=3):
    """Histogram (song, offset) votes. Fully vectorised.

    Each vote is counted in its bin AND the next one, so a peak straddling a bin
    edge is never split (equivalent to a 2-bin sliding window)."""
    if sids.size == 0:
        return []
    ob = (offs.astype(np.int64) + _OFF_SHIFT) // off_bin
    s64 = sids.astype(np.int64) * _NB
    comb = np.concatenate((s64 + ob, s64 + ob + 1))     # vote in bin and bin+1
    u, c = np.unique(comb, return_counts=True)
    if u.size == 0:
        return []
    songs = (u // _NB).astype(np.int64)
    bins = (u % _NB)
    # best bin per song: sort by (song, -count) and take the first of each song
    order = np.lexsort((-c, songs))
    songs_o, bins_o, c_o = songs[order], bins[order], c[order]
    first = np.ones(songs_o.size, bool)
    first[1:] = songs_o[1:] != songs_o[:-1]
    ss, bb, vv = songs_o[first], bins_o[first], c_o[first]
    top = np.argsort(-vv)[:topk]
    return [(int(ss[i]), int(bb[i] * off_bin - _OFF_SHIFT), int(vv[i])) for i in top]


def query(db, x, tscales=(1.0,), boffs=(0,), return_peaks=False, **pk):
    """Fingerprint audio x and match at each (tscale, boff). Returns best result."""
    S = fp.logspec(x)
    ti, fi = fp.peaks(S, **pk)
    results = []
    for ts in tscales:
        for bo in boffs:
            k, qt = fp.make_hashes(ti, fi, tscale=ts, boff=bo)
            if k.size == 0:
                continue
            sids, offs, tot = db.lookup(k, qt, ts)
            for s, o, v in score(db, sids, offs):
                results.append(dict(sid=s, off=o, votes=v, tscale=ts, boff=bo,
                                    nhash=k.size, npost=tot))
    results.sort(key=lambda r: -r['votes'])
    if return_peaks:
        return results, ti, fi
    return results
