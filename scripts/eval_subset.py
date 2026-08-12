"""
scripts/eval_subset.py — build a small data-dir of the checkpoint's held-out
sessions so eval_engines.py can run as a SUBSET.

eval_engines.py scores every session baked into the checkpoint's
`val_sessions` list. At --val-split 0.1 over ~294 sessions that is ~29 songs
and R5 measured a full pass at roughly 3 hours — far too long for a retrain
chain that is supposed to finish in half an hour. eval_engines has no --limit
flag, but it does have --data-dir, so the cheap way to subset it without
touching another team's file is to hand it a directory that contains only the
first N held-out sessions.

The subset entries are Windows directory JUNCTIONS (mklink /J — no admin
rights needed, no data copied), so the ~40 MB WAV of each session is never
duplicated. The directory is rebuilt from scratch on every run.

Usage:
    python scripts/eval_subset.py --limit 8
    python scripts/eval_subset.py --model models/beatnet.pt --out logs/ab_subset
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg  # noqa: E402

# Windows consoles/redirects default to cp1252; song filenames are UTF-8.
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def link_dir(src: Path, dst: Path) -> bool:
    """Directory junction (no admin, no copy). Falls back to a symlink."""
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(dst), str(src)],
                       capture_output=True, text=True)
    if r.returncode == 0:
        return True
    try:
        dst.symlink_to(src, target_is_directory=True)
        return True
    except OSError as e:  # noqa: BLE001 — report and keep going
        print(f"  cannot link {src.name}: {r.stdout.strip() or e}")
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--model", default=cfg.NN_MODEL_PATH)
    ap.add_argument("--data-dir", default=cfg.TRAINING_DATA_DIR)
    ap.add_argument("--out", default="logs/ab_subset",
                    help="directory to (re)build with the subset")
    ap.add_argument("--limit", type=int, default=8,
                    help="how many held-out sessions to include (0 = all)")
    args = ap.parse_args()

    import torch
    ckpt = torch.load(args.model, map_location="cpu", weights_only=False)
    val_ids = list(ckpt.get("val_sessions", []))
    if not val_ids:
        print("Checkpoint carries no val_sessions - nothing to subset.")
        return 1

    root = Path(args.data_dir)
    out = Path(args.out)
    if out.exists():
        # Junctions: rmtree removes the links, never the linked-to sessions.
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    made = 0
    for sid in val_ids:
        if args.limit and made >= args.limit:
            break
        src = (root / sid).resolve()
        if not (src / "session.json").exists():
            print(f"  skip {sid} (session gone)")
            continue
        if link_dir(src, out / sid):
            made += 1
    print(f"Subset ready: {made} of {len(val_ids)} held-out session(s) -> {out}")
    if not made:
        return 1
    print(f"Next: python eval_engines.py --data-dir {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
