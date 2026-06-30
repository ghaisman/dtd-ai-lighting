"""
eval_drops.py — score the structure tracker's drop detection against the
hand-labeled drops (ENTER cues from the collector).

Streams every session that has drop labels through the full analyzer offline,
collects fired drops, and matches them to labels within ±tolerance.

Usage:
    python eval_drops.py                    # current config
    python eval_drops.py --engine spectralflux   # faster sweep runs
    python eval_drops.py --tol 3.0

Labels within one cooldown of each other count as one drop moment (rapid
multi-taps around a single drop collapse), and labels inside the tracker's
EMA warm-up window are excluded — a clip that starts mid-song can't have
built the baselines a drop decision needs.
"""
from __future__ import annotations

import sys
import argparse

import numpy as np

import config as cfg

# Windows consoles/redirects default to cp1252; song filenames are UTF-8
# (artist names with any non-Latin-1 char crash bare print()). Force UTF-8.
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def cluster_labels(times: list[float], gap_s: float = 6.0) -> list[float]:
    """Collapse rapid multi-taps into one drop moment (keep the first tap)."""
    out: list[float] = []
    for t in sorted(times):
        if not out or t - out[-1] > gap_s:
            out.append(t)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=cfg.TRAINING_DATA_DIR)
    ap.add_argument("--engine", choices=["nn", "spectralflux"], default=None,
                    help="override BEAT_ENGINE for the run (flux is ~4x faster)")
    ap.add_argument("--early", type=float, default=1.0,
                    help="a fire may precede the label by up to this (tap lag)")
    ap.add_argument("--late", type=float, default=6.0,
                    help="a fire may follow the label by up to this — labels "
                         "mark the riser crest / gap start; the burst should "
                         "land at the bass slam inside the transition")
    ap.add_argument("--warmup", type=float, default=12.0,
                    help="ignore labels earlier than this (EMA warm-up)")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    if args.engine:
        cfg.BEAT_ENGINE = args.engine
    import logging
    logging.disable(logging.INFO)        # silence per-drop analyzer logs
    import queue
    import soundserver as ss
    from beatnet.library import Library

    lib = Library(args.data_dir)
    sessions = []
    for s in lib.list_sessions():
        meta = lib.load_meta(s.id) or {}
        frames = meta.get("labels", {}).get("drop", [])
        if not frames:
            continue
        sr, hop = meta.get("sr", cfg.SAMPLE_RATE), meta.get("hop", cfg.HOP_SIZE)
        raw = [(f + 1) * hop / sr for f in frames]
        labels = [t for t in cluster_labels(raw) if t >= args.warmup]
        skipped = len(cluster_labels(raw)) - len(labels)
        if labels or skipped:
            sessions.append((s, labels, skipped))
    if not sessions:
        print("No sessions with drop labels.")
        return 1

    tp = fp = fn = 0
    for s, labels, skipped in sessions:
        audio = lib.load_audio(s.id)
        if audio is None:
            continue
        analyzer = ss.AudioAnalyzer(queue.Queue(), ss.SharedState())
        hop = cfg.HOP_SIZE
        fired: list[float] = []
        for i in range(len(audio) // hop):
            analyzer._process(audio[i * hop:(i + 1) * hop].astype(np.float32))
            if analyzer.shared.snapshot().is_drop:
                fired.append((i + 1) * hop / cfg.SAMPLE_RATE)

        matched_labels = set()
        matched_fired = set()
        for fi, ft in enumerate(fired):
            best, best_d = None, 1e9
            for li, lt in enumerate(labels):
                if li in matched_labels:
                    continue
                delta = ft - lt          # + = fire after the labeled crest
                if -args.early <= delta <= args.late and abs(delta) < best_d:
                    best, best_d = li, abs(delta)
            if best is not None:
                matched_labels.add(best)
                matched_fired.add(fi)
        s_tp = len(matched_labels)
        s_fp = len(fired) - len(matched_fired)
        s_fn = len(labels) - s_tp
        tp += s_tp; fp += s_fp; fn += s_fn
        if not args.quiet:
            note = f" ({skipped} label(s) inside warm-up, excluded)" if skipped else ""
            print(f"  {s.name[:30]:>30}: labels={len(labels)} fired={len(fired)} "
                  f"TP={s_tp} FP={s_fp} FN={s_fn}"
                  f"  fired@{[round(t,1) for t in fired]}"
                  f" labels@{[round(t,1) for t in labels]}{note}")

    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    print(f"\nDROPS: precision={prec:.2f} recall={rec:.2f} F1={f1:.2f} "
          f"(TP={tp} FP={fp} FN={fn}, window -{args.early:.0f}s/+{args.late:.0f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
