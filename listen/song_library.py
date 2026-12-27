"""The fingerprint index, seen three ways:

  peaks(sid)    where a song's spectral peaks lie, rebuilt from its hashes: each
                begins at a peak. This says what should be audible at a position.
  Votes         which (song, position) pairs the last seconds of audio point to.
  titles        which songs a music player's title and artist could mean.
"""
from __future__ import annotations

import json
import logging
from collections import deque
from pathlib import Path

import numpy as np

from songbrain import fp
from songbrain.match import DB

from .song_ear import FRAME
from .song_titles import Titles

log = logging.getLogger("listen")
NB, NDT = fp.NBANDS, fp.NDT
GAP = 1500                  # empty frames between songs on the common time line
MAXPOST = 200               # hashes more common than this say nothing
FAN = 16                    # live peaks are twice as dense as the library's
BIN = 2                     # frames per vote bin
VOTE_S = 2.0
STEP_S = 0.8                # s of audio counted in one go
ONE = np.uint16(1)          # a plain 1 makes ufunc.at twenty times slower

_of_bin = fp._band_of_bin.astype(np.int64)
_bins = [np.flatnonzero(_of_bin == b) for b in range(NB)]
# middle and half width of each band in spectrum bins; bands no bin falls into stay empty
MID = np.array([(b[0] + b[-1]) / 2 if len(b) else -99.0 for b in _bins])
HALF = np.array([(b[-1] - b[0]) / 2 if len(b) else 0.0 for b in _bins])


class Learned:
    """The songs in a folder that know/ has written, in the form of a songbrain index; `base` is one to add them to."""

    def __init__(self, folder, base=None):
        self.song_keys, self.files, durs, keys, sid, tim = [], [], [], [], [], []
        if base is not None and base.song_keys:
            self.song_keys, self.files, durs = list(base.song_keys), list(base.files), [float(d) for d in base.durs]
            keys, sid, tim = [np.repeat(np.arange(len(base.offs) - 1), np.diff(base.offs))], [base.sid.astype(np.int32)], [base.tim.astype(np.int32)]
        for p in sorted(Path(folder).glob("*.json")) if folder and Path(folder).is_dir() else ():
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                with np.load(p.with_suffix(".npz")) as z:
                    k, t = fp.make_hashes(z["peaks_t"].astype(np.int32), z["peaks_k"].astype(np.int32))
                if not len(k):
                    continue
                name, seconds = (f"{d['artist']} - " if d["artist"] else "") + d["title"], float(d["seconds"])
            except Exception as e:  # noqa: BLE001 - half written, or spoilt by hand: the others still count
                log.warning("%s: %s", p.name, e)
                continue
            keys.append(k.astype(np.int64))
            tim.append(t.astype(np.int32))
            sid.append(np.full(len(k), len(self.song_keys), np.int32))
            self.song_keys.append(f"known:{d['id']}")
            self.files.append(name)
            durs.append(seconds)
        self.durs = np.array(durs, float)
        keys, sid, tim = (np.concatenate(x) if x else np.zeros(0, np.int64) for x in (keys, sid, tim))
        order = np.argsort(keys, kind="stable")
        self.sid, self.tim = sid[order], tim[order]
        self.offs = np.r_[0, np.cumsum(np.bincount(keys.astype(np.int64), minlength=NB * NB * NDT))]


class Library:
    def __init__(self, path, learned=None):
        """path: songbrain's index, or "" for none. learned: a folder of songs that know/ has learned."""
        db = DB(str(path)) if path else None
        if db is not None and not db.song_keys:
            raise ValueError(f"{path} has no song keys; rebuild it with songbrain/build_db.py")
        if learned or db is None:
            db = Learned(learned, db)
        self.keys, self.files, self.durs = db.song_keys, db.files, np.asarray(db.durs, float)
        self.titles = Titles(self.files, self.durs)
        if not self.keys:
            return                      # nothing to recognise: SongTracker doesn't even listen
        self.offs, self.count = db.offs, np.diff(db.offs)
        frames = np.ceil(self.durs / FRAME).astype(np.int64) + GAP
        self.start = np.concatenate(([0], np.cumsum(frames)))     # song -> frame on the common line
        self.where = (self.start[db.sid] + db.tim).astype(np.int32)     # posting -> frame on that line
        self._collect(db)

    def _collect(self, db):
        key = np.repeat(np.arange(len(self.count), dtype=np.int32), self.count)
        u = np.sort(self.where * NB + key // (NB * NDT))
        u = u[np.concatenate(([True], u[1:] != u[:-1]))]
        self.pf, self.pb = u // NB, u % NB                              # every peak: frame, band
        self.first = np.searchsorted(self.pf, self.start)

    def begins(self, sid):
        """Seconds of silence before song `sid` starts."""
        return (self.pf[self.first[sid]] - self.start[sid]) * FRAME

    def peaks(self, sid, f0, f1):
        """(frame, band) of song `sid` with f0 <= frame < f1."""
        s = self.start[sid]
        a, b = np.searchsorted(self.pf, np.array((s + max(f0, 0), s + max(f1, 0)), self.pf.dtype))
        b = min(b, self.first[sid + 1])
        return self.pf[a:b] - s, self.pb[a:b]


def hashes(t, k, new, rate, keylock):
    """Hash keys whose second peak is one of the last `new`, and the first peak's time in
    library frames. The live frame grid never coincides with the library's, so each
    distance is looked up one frame to either side as well."""
    f = t * rate / FRAME
    k = np.rint(k if keylock else k / rate).astype(np.int64)
    band = _of_bin[np.clip(k, 0, len(_of_bin) - 1)]
    n = len(f)
    keys, first = [], []
    for j in range(1, min(FAN, n - 1) + 1):
        b = np.arange(max(n - new, j), n)
        a = b - j
        d = np.rint(f[b] - f[a]).astype(np.int64)
        for e in (-1, 0, 1):
            m = (d + e >= fp.DT_MIN) & (d + e < NDT)
            keys.append((band[a[m]] * NB + band[b[m]]) * NDT + d[m] + e)
            first.append(f[a[m]])
    if not keys:
        return np.zeros(0, np.int64), np.zeros(0)
    return np.concatenate(keys), np.concatenate(first)


class Votes:
    """A running histogram over all (song, position) pairs for one playing speed.
    A bin stands for library frame minus frames played, counted round the whole line."""

    def __init__(self, lib, rate, keylock):
        self.lib, self.rate, self.keylock = lib, rate, keylock
        self.n = None
        self.fresh = deque()            # (time, bins) still counted
        self.upto = -1e9

    def update(self, t, k, now, best, least):
        """Count the new ones of all recent peaks (t, k sorted by time), but at most STEP_S
        of them; return the best bins as (votes, song, library frame at `now`)."""
        lib = self.lib
        if self.n is None:
            self.n = np.zeros(int(lib.start[-1]) // BIN + 1, np.uint16)
        size = len(self.n)
        if now - self.upto > VOTE_S:
            self.n.fill(0)
            self.fresh.clear()
            self.upto = now - VOTE_S
        while self.fresh and self.fresh[0][0] < now - VOTE_S:
            np.subtract.at(self.n, self.fresh.popleft()[1], ONE)
        a, b = np.searchsorted(t, (self.upto, self.upto + STEP_S), "right")
        self.upto = min(self.upto + STEP_S, now)
        t, k, new = t[:b], k[:b], b - a
        if not new:
            return []
        key, f = hashes(t, k, new, self.rate, self.keylock)
        c = lib.count[key]
        m = (c > 0) & (c <= MAXPOST)
        key, f, c = key[m], f[m], c[m]
        at = np.repeat(lib.offs[key] - np.cumsum(c) + c, c) + np.arange(c.sum())
        o = lib.where[at] - np.repeat(np.rint(f).astype(np.int64), c)
        o = o // BIN % size
        np.add.at(self.n, o, ONE)
        self.fresh.append((self.upto, o))
        up, down = self.n[(o + 1) % size], self.n[o - 1]
        v = self.n[o] + np.maximum(up, down)
        ok = np.flatnonzero(v >= least)
        if len(ok) > 16 * best:
            ok = ok[np.argpartition(-v[ok], 16 * best)[:16 * best]]
        out, seen, played = [], set(), now * self.rate / FRAME
        for i in ok[np.argsort(-v[ok], kind="stable")]:
            b = int(o[i])
            if seen & {b - 1, b, b + 1}:
                continue
            seen.add(b)
            edge = b + (0.5 if up[i] >= down[i] else -0.5)
            g = (BIN * edge + 0.5 * BIN + played) % (BIN * size)
            sid = int(np.searchsorted(lib.start, g, "right")) - 1
            if 0 <= sid < len(lib.keys):
                out.append((int(v[i]), sid, float(g - lib.start[sid])))
            if len(out) == best:
                break
        return out
