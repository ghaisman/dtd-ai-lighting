"""
songbrain.build_db — build the constellation index over the library.

R2 measured this index end to end: 281 songs, 8.29M postings, 35 MB RAM, 66.5 s
wall on 6 processes (167x realtime including WAV load and the 48k->8k resample),
100% ID accuracy at >=4 s clean and 0/124 false locks on genuinely unindexed
audio. The fingerprint parameters are NOT tunables — they are that measurement.

Three things this version adds over the prototype, all of them failure modes R2
called out explicitly:

  * SONGS ARE KEYED BY CONTENT HASH, not by array position. The library grew
    263 -> 284 files during R2's own session; with positional ids every insert
    silently renumbers every song after it, so a stored song_id in a plan or a
    label would start pointing at a different track. `song_keys[sid]` is the
    stable id; `sid` is just this build's row number.
  * PARAMETERS ARE BAKED IN AND ASSERTED ON LOAD. A mismatch between index-time
    and query-time parameters produces a valid-looking index that simply never
    matches, with no error anywhere — R2 calls this the silent footgun. Now it
    raises.
  * UNLOADABLE FILES ARE EXCLUDED WITH A WARNING, not silently. A song missing
    from the index is unidentifiable at show time and looks exactly like a
    fingerprinting failure ('HAARPER - The Alchemist.wav' is the known case).
    Failures are logged to logs/songbrain_build_db.log and summarised.

Incremental: postings for songs whose content hash is unchanged are carried
over from the existing index, so a rebuild after a fetch only fingerprints the
new files. --force rebuilds everything.

CLI:
    python -m songbrain.build_db                 # incremental
    python -m songbrain.build_db --force --workers 6
    python -m songbrain.build_db --check         # verify only
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from songbrain import paths, fp
else:
    from . import paths, fp

DEFAULT_WORKERS = int(paths.cv("SONGBRAIN_FP_WORKERS", 6))


def _one(args):
    """Worker: fingerprint one file. Returns (i, keys, times, dur, secs, err)."""
    i, path = args
    t0 = time.perf_counter()
    try:
        x = fp.load_wav_mono(path)
        if x.size < fp.SR:
            raise ValueError(f"only {x.size} samples")
        S = fp.logspec(x)
        ti, fi = fp.peaks(S)
        k, tt = fp.make_hashes(ti, fi)
        if k.size == 0:
            raise ValueError("no hashes produced")
        # tim is uint16 frames: 65535 * 16 ms = ~17.5 min, comfortably past any
        # track length here, but truncate loudly rather than wrap silently.
        if tt.max() > np.iinfo(np.uint16).max:
            raise ValueError(f"track too long for uint16 frames ({tt.max()})")
        return i, k, tt.astype(np.uint16), len(x) / fp.SR, \
            time.perf_counter() - t0, None
    except Exception as exc:                            # noqa: BLE001
        return i, None, None, 0.0, time.perf_counter() - t0, \
            f"{type(exc).__name__}: {exc}"


def _existing(db_path: Path) -> dict:
    """{song_key: (keys, tims, dur, file)} from an existing index, or {}."""
    if not db_path.exists():
        return {}
    try:
        z = np.load(db_path, allow_pickle=False)
    except (OSError, ValueError):
        return {}
    try:
        if "song_keys" not in z.files or "params_k" not in z.files:
            return {}                       # pre-content-hash index: rebuild
        stored = {str(k): float(v) for k, v in zip(z["params_k"], z["params_v"])}
        try:
            fp.assert_params(stored, where="existing index")
        except ValueError:
            return {}                       # parameters changed: rebuild all
        offs, sid, tim = z["offs"], z["sid"], z["tim"]
        keys_per_posting = np.repeat(np.arange(len(offs) - 1, dtype=np.uint32),
                                     np.diff(offs))
        song_keys = [str(s) for s in z["song_keys"]]
        files = [str(s) for s in z["files"]]
        durs = z["durs"]
        out = {}
        order = np.argsort(sid, kind="stable")
        sid_s = sid[order]
        bounds = np.searchsorted(sid_s, np.arange(len(song_keys) + 1))
        for i, sk in enumerate(song_keys):
            sel = order[bounds[i]:bounds[i + 1]]
            if sel.size == 0:
                continue
            out[sk] = (keys_per_posting[sel], tim[sel], float(durs[i]), files[i])
        return out
    finally:
        z.close()


def build(music_dir=None, out_path=None, workers: int = DEFAULT_WORKERS,
          force: bool = False, limit: int = 0, progress=print) -> dict:
    music_dir = Path(music_dir or paths.MUSIC_DIR)
    out_path = Path(out_path or paths.FP_DB_PATH)
    files = sorted(music_dir.glob("*.wav"))
    if limit:
        files = files[:limit]
    if not files:
        progress(f"no .wav files under {music_dir}")
        return {"n": 0, "indexed": 0, "failed": 0}

    progress(f"build_db: {len(files)} file(s) in {music_dir}")
    t_wall = time.perf_counter()

    keyed = []
    for p in files:
        try:
            keyed.append((paths.content_key(p), p))
        except OSError as exc:
            paths.log_line("songbrain_build_db", f"UNREADABLE {p.name}: {exc}")
            progress(f"  WARNING unreadable, excluded: {p.name} ({exc})")
    cache = {} if force else _existing(out_path)
    reused = [(sk, p) for sk, p in keyed if sk in cache]
    todo = [(sk, p) for sk, p in keyed if sk not in cache]
    progress(f"  {len(reused)} unchanged (reused), {len(todo)} to fingerprint")

    results: dict[str, tuple] = {}
    failures: list[tuple[str, str]] = []
    cpu = 0.0
    if todo:
        jobs = list(enumerate(str(p) for _, p in todo))
        w = max(1, min(int(workers), len(jobs)))
        if w <= 1:
            it = (_one(j) for j in jobs)
        else:
            from multiprocessing import Pool
            pool = Pool(w)
            it = pool.imap_unordered(_one, jobs, chunksize=2)
        try:
            for n, (i, k, tt, dur, secs, err) in enumerate(it):
                sk, p = todo[i]
                cpu += secs
                if err:
                    failures.append((p.name, err))
                    paths.log_line("songbrain_build_db", f"FAIL {p.name}: {err}")
                    progress(f"  WARNING excluded from index: {p.name} -- {err}")
                    continue
                results[sk] = (k, tt, dur, p.name)
                if n and n % 50 == 0:
                    progress(f"  {n}/{len(jobs)} "
                             f"{time.perf_counter() - t_wall:.0f}s")
        finally:
            if todo and w > 1:
                pool.close()
                pool.join()

    for sk, p in reused:
        results[sk] = cache[sk]

    song_keys = [sk for sk, _ in keyed if sk in results]
    if not song_keys:
        progress("build_db: nothing indexable")
        return {"n": len(files), "indexed": 0, "failed": len(failures)}

    keys_all, sid_all, tim_all = [], [], []
    durs = np.zeros(len(song_keys))
    names = []
    for i, sk in enumerate(song_keys):
        k, tt, dur, name = results[sk]
        keys_all.append(np.asarray(k, dtype=np.uint32))
        tim_all.append(np.asarray(tt, dtype=np.uint16))
        sid_all.append(np.full(len(k), i, np.uint16))
        durs[i] = dur
        names.append(name)

    keys = np.concatenate(keys_all)
    sids = np.concatenate(sid_all)
    tims = np.concatenate(tim_all)
    audio_s = float(durs.sum())

    NKEY = fp.NBANDS * fp.NBANDS * fp.NDT
    order = np.argsort(keys, kind="stable")
    keys_s, sids_s, tims_s = keys[order], sids[order], tims[order]
    counts = np.bincount(keys_s.astype(np.int64), minlength=NKEY)
    offs = np.zeros(NKEY + 1, np.int64)
    np.cumsum(counts, out=offs[1:])

    pr = fp.params()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(out_path) + ".tmp.npz")
    np.savez(tmp, offs=offs, sid=sids_s, tim=tims_s, durs=durs,
             files=np.array(names), song_keys=np.array(song_keys),
             params_k=np.array(list(pr)),
             params_v=np.array([float(v) for v in pr.values()]),
             built_at=np.array(time.strftime("%Y-%m-%dT%H:%M:%S")),
             schema_version=np.array(paths.SCHEMA_VERSION))
    os.replace(tmp, out_path)

    wall = time.perf_counter() - t_wall
    nz = counts[counts > 0]
    progress(f"build_db: indexed {len(song_keys)} song(s), {keys.size:,} postings, "
             f"{out_path.stat().st_size / 1e6:.1f} MB in {wall:.1f}s "
             f"(cpu {cpu:.0f}s over {audio_s:.0f}s audio)")
    if nz.size:
        progress(f"  keys used {nz.size:,}/{NKEY:,}  postings/key mean "
                 f"{nz.mean():.1f} median {np.median(nz):.0f} max {nz.max():,}")
    if failures:
        progress(f"  {len(failures)} file(s) EXCLUDED (unidentifiable at show "
                 f"time — see logs/songbrain_build_db.log):")
        for name, err in failures[:10]:
            progress(f"    {name}: {err}")
    return {"n": len(files), "indexed": len(song_keys), "failed": len(failures),
            "postings": int(keys.size), "secs": round(wall, 1),
            "excluded": [f[0] for f in failures]}


def check(out_path=None, music_dir=None, progress=print) -> dict:
    """Verify the index loads, its parameters match, and every music file is in
    it. A song missing from the index is silently unidentifiable at show time,
    which is why this is a first-class check and not a comment."""
    out_path = Path(out_path or paths.FP_DB_PATH)
    music_dir = Path(music_dir or paths.MUSIC_DIR)
    if not out_path.exists():
        progress(f"no index at {out_path}")
        return {"ok": False, "missing": [], "reason": "no index"}
    if __package__ in (None, ""):
        from songbrain import match
    else:
        from . import match
    try:
        db = match.DB(out_path)
    except Exception as exc:                            # noqa: BLE001
        progress(f"index unusable: {type(exc).__name__}: {exc}")
        return {"ok": False, "missing": [], "reason": str(exc)}
    have = set(getattr(db, "song_keys", []) or [])
    missing = []
    for p in sorted(music_dir.glob("*.wav")):
        try:
            if paths.content_key(p) not in have:
                missing.append(p.name)
        except OSError:
            missing.append(p.name)
    progress(f"index {out_path.name}: {db.nsongs} song(s), built {db.built_at}")
    if missing:
        progress(f"  {len(missing)} music file(s) NOT in the index "
                 f"(unidentifiable live):")
        for m in missing[:10]:
            progress(f"    {m}")
    else:
        progress("  every music/*.wav is indexed")
    return {"ok": not missing, "missing": missing, "nsongs": db.nsongs}


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="build the fingerprint index")
    ap.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--out", default=str(paths.FP_DB_PATH))
    ap.add_argument("--music", default=str(paths.MUSIC_DIR))
    ap.add_argument("--check", action="store_true", help="verify only")
    args = ap.parse_args(argv)
    if args.check:
        return 0 if check(args.out, args.music)["ok"] else 1
    build(args.music, args.out, workers=args.workers, force=args.force,
          limit=args.limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
