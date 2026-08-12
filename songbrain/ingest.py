"""
songbrain.ingest — the one CLI that takes a growing music/ folder to a
show-ready library.

    scan -> autolabel -> regrid -> analyze -> vibe -> plan -> labels -> fingerprint

Run it after every fetch. Every stage is idempotent and incremental keyed on
`source_file`, so the normal steady-state cost of a new song is one demucs pass
plus a few seconds — and re-running the whole thing changes nothing.

The library is a MOVING TARGET (it grew 263 -> 284 -> 337 files across these
sessions) and one file fails to load entirely. So: per-file failures are logged
and skipped, never fatal, and every stage reports what it excluded. A song that
silently falls out of the pipeline is unidentifiable at show time and looks
exactly like a fingerprinting bug.

RAM: 15.4 GiB total, other jobs run alongside. demucs is the hog (~2-3 GB per
process) and it already saturates 8 threads internally, so extra processes buy
little — the default is 2 and the ceiling is 4, per SONGBRAIN.md section 7.

CLI:
    python -m songbrain.ingest --scan-only
    python -m songbrain.ingest --steps regrid,analyze,vibe,plan
    python -m songbrain.ingest --limit 3 --skip-autolabel
    python -m songbrain.ingest                       # everything
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from songbrain import paths
else:
    from . import paths

STEPS = ("scan", "autolabel", "regrid", "analyze", "vibe", "plan", "labels",
         "fingerprint")

DEMUCS_WORKERS_MAX = 4          # SONGBRAIN.md section 7 RAM guard
DEMUCS_WORKERS_DEFAULT = int(paths.cv("SONGBRAIN_DEMUCS_WORKERS", 2))


def _log(msg: str) -> None:
    print(msg, flush=True)
    paths.log_line("songbrain_ingest", f"{time.strftime('%H:%M:%S')} {msg}")


def _rule(title: str) -> None:
    _log("")
    _log("=" * 72)
    _log(f"== {title}")
    _log("=" * 72)


# ── stage 1: scan ─────────────────────────────────────────────────────
def scan(music_dir=None) -> dict:
    """Which music files have no auto session yet (i.e. need autolabel)."""
    music_dir = Path(music_dir or paths.MUSIC_DIR)
    have = paths.sessions_by_source()
    files = sorted(music_dir.glob("*.wav"))
    missing = [p for p in files if paths.norm(p) not in have]
    _log(f"scan: {len(files)} file(s) in {music_dir}, {len(have)} auto "
         f"session(s), {len(missing)} unlabeled")
    for p in missing[:20]:
        _log(f"    new: {p.name}")
    if len(missing) > 20:
        _log(f"    ... and {len(missing) - 20} more")
    return {"files": files, "missing": missing, "sessions": len(have)}


# ── stage 2: autolabel ────────────────────────────────────────────────
def autolabel(missing: list, workers: int = DEMUCS_WORKERS_DEFAULT,
              limit: int = 0) -> dict:
    """Run autolabel.py over the unlabeled files, in at most 4 processes.

    Shelling out rather than importing: autolabel pulls torch + demucs +
    beat_this into the process, and a crash in one file's stem separation must
    not take the whole ingest run with it.
    """
    if limit:
        missing = missing[:limit]
    if not missing:
        _log("autolabel: nothing to do")
        return {"n": 0, "ok": 0, "failed": 0}
    workers = max(1, min(int(workers), DEMUCS_WORKERS_MAX, len(missing)))
    _log(f"autolabel: {len(missing)} file(s) on {workers} process(es) "
         f"(~3.2 min/file)")
    slices = [missing[i::workers] for i in range(workers)]
    procs = []
    for sl in slices:
        if not sl:
            continue
        cmd = [sys.executable, str(paths.ROOT / "autolabel.py")] + [str(p) for p in sl]
        procs.append((sl, subprocess.Popen(cmd, cwd=str(paths.ROOT))))
    failed = 0
    for sl, p in procs:
        if p.wait() != 0:
            failed += len(sl)
            for f in sl:
                paths.log_line("songbrain_ingest",
                               f"AUTOLABEL FAIL (exit {p.returncode}): {f}")
    # The truth is on disk, not in the exit code: re-scan and report.
    after = paths.sessions_by_source()
    landed = [p for p in missing if paths.norm(p) in after]
    lost = [p for p in missing if paths.norm(p) not in after]
    for p in lost:
        _log(f"  WARNING not labeled: {p.name}")
        paths.log_line("songbrain_ingest", f"AUTOLABEL MISSING: {p}")
    _log(f"autolabel: {len(landed)} labeled, {len(lost)} still missing")
    return {"n": len(missing), "ok": len(landed), "failed": len(lost)}


# ── the run ───────────────────────────────────────────────────────────
def run(steps=STEPS, limit: int = 0, force: bool = False,
        workers: int = 0, madmom_workers: int = 0,
        demucs_workers: int = DEMUCS_WORKERS_DEFAULT,
        match: str = "", refit_vibe: bool = False) -> dict:
    t0 = time.time()
    out: dict = {}
    steps = tuple(steps)
    _log(f"ingest start: steps={','.join(steps)} limit={limit} force={force}")

    def _sessions(source: str | None = "auto"):
        ss = list(paths.iter_sessions(source=source))
        if match:
            m = match.lower()
            ss = [s for s in ss if m in s.name.lower()]
        if limit:
            ss = ss[:limit]
        return ss

    if "scan" in steps:
        _rule("scan")
        out["scan"] = scan()
    if "autolabel" in steps:
        _rule("autolabel")
        miss = out.get("scan", {}).get("missing")
        if miss is None:
            miss = scan()["missing"]
        out["autolabel"] = autolabel(miss, workers=demucs_workers, limit=limit)

    if "regrid" in steps:
        _rule("regrid (madmom sidecar)")
        grids = _mod("grids")
        ok, msg = grids.sidecar_ok()
        if not ok:
            # Missing sidecar is a SKIP, not a failure: everything downstream
            # still works on the cached beat_this grids, just less well.
            _log(f"regrid SKIPPED: {msg}")
            out["regrid"] = {"skipped": msg}
        else:
            out["regrid"] = grids.regrid(
                _sessions(), workers=madmom_workers or grids.MADMOM_WORKERS,
                force=force, progress=_log)

    if "analyze" in steps:
        _rule("analyze")
        analyze = _mod("analyze")
        out["analyze"] = analyze.analyze_all(_sessions(), workers=workers,
                                             force=force, progress=_log)

    if "vibe" in steps:
        _rule("vibe")
        vibe = _mod("vibe")
        if refit_vibe or vibe.load_centroids() is None:
            try:
                # Fit on the WHOLE analyzed library, never on --limit's slice:
                # clustering a handful of songs would name clusters from noise.
                vibe.fit(progress=_log)
            except RuntimeError as exc:
                _log(f"vibe fit skipped: {exc}")
        out["vibe"] = vibe.assign(_sessions(), progress=_log)

    if "plan" in steps:
        _rule("plan")
        plan = _mod("plan")
        out["plan"] = plan.plan_all(_sessions(), force=force, progress=_log)

    if "labels" in steps:
        _rule("labels")
        labels = _mod("labels")
        # source=None on purpose: the hand taps to be migrated out of the way
        # live on the COLLECTOR sessions too, and scanning only auto sessions
        # would leave them sitting in labels['drop'] where the trainer reads.
        out["labels"] = labels.run(_sessions(source=None), progress=_log)

    if "fingerprint" in steps:
        _rule("fingerprint index")
        build_db = _mod("build_db")
        out["fingerprint"] = build_db.build(force=force, progress=_log)
        out["fingerprint_check"] = build_db.check(progress=_log)

    dt = time.time() - t0
    _rule(f"ingest done in {dt:.0f}s")
    for k, v in out.items():
        if isinstance(v, dict):
            brief = {kk: vv for kk, vv in v.items()
                     if not isinstance(vv, (list, dict))}
            _log(f"  {k}: {brief}")
    return out


def _mod(name: str):
    """Import a songbrain submodule late, so a stage that is not selected never
    pays for (or fails on) its dependencies — `analyze` alone costs a librosa
    import plus ~60 s of one-time numba JIT."""
    import importlib
    if __package__ in (None, ""):
        return importlib.import_module(f"songbrain.{name}")
    return importlib.import_module(f".{name}", __package__)


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        description="SongBrain ingest: scan -> autolabel -> regrid -> analyze "
                    "-> vibe -> plan -> labels -> fingerprint")
    ap.add_argument("--steps", default=",".join(STEPS),
                    help=f"comma-separated subset of {','.join(STEPS)}")
    ap.add_argument("--scan-only", action="store_true")
    ap.add_argument("--skip-autolabel", action="store_true",
                    help="do everything except the ~3.2 min/file demucs pass")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--match", default="", help="only sessions matching this")
    ap.add_argument("--force", action="store_true",
                    help="recompute even when nothing changed")
    ap.add_argument("--workers", type=int, default=0, help="analyze workers")
    ap.add_argument("--madmom-workers", type=int, default=0)
    ap.add_argument("--demucs-workers", type=int, default=DEMUCS_WORKERS_DEFAULT,
                    help=f"autolabel processes (hard cap {DEMUCS_WORKERS_MAX})")
    ap.add_argument("--refit-vibe", action="store_true",
                    help="re-cluster the library even if centroids exist")
    args = ap.parse_args(argv)

    if args.scan_only:
        scan()
        return 0
    steps = [s.strip() for s in args.steps.split(",") if s.strip()]
    bad = [s for s in steps if s not in STEPS]
    if bad:
        ap.error(f"unknown step(s): {', '.join(bad)}; valid: {', '.join(STEPS)}")
    if args.skip_autolabel:
        steps = [s for s in steps if s != "autolabel"]
    run(steps, limit=args.limit, force=args.force, workers=args.workers,
        madmom_workers=args.madmom_workers, demucs_workers=args.demucs_workers,
        match=args.match, refit_vibe=args.refit_vibe)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
