"""
train_model.py — train the BeatNet TCN from the collected library.

Reads every session under training_data/, recomputes log-mel features with the
*current* config front-end (so training features match what soundserver feeds
at runtime), trains a small causal TCN to predict kick + hat onsets, scores it
by peak-picked F-measure on a held-out split, and writes a self-describing
checkpoint to models/beatnet.pt.

Usage:
    python train_model.py                 # sensible defaults
    python train_model.py --epochs 120 --channels 48 --val-split 0.25
    python train_model.py --out models/beatnet_v2.pt

Then set BEAT_ENGINE = "nn" in config.py and run soundserver.py.

Each session is trained as one whole sequence (batch size 1). The causal TCN
predicts every frame from past context only, so a full session is a single
forward/backward — simple and exact, and fine for the modest data sizes a hand-
labeling workflow produces.
"""
from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

import numpy as np

import config as cfg
from beatnet.features import MelExtractor
from beatnet.library import Library

try:
    import torch
    import torch.nn as nn
except ImportError:
    print("PyTorch is required to train. Install it:  pip install torch")
    sys.exit(1)

from beatnet.dataset import (build_sequences, compute_norm, to_tensors,
                             peak_pick, f_measure)
from beatnet.model import BeatTCN

# Windows consoles/redirects default to cp1252; song filenames are UTF-8
# (artist names with any non-Latin-1 char crash bare print()). Force UTF-8.
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

CLASSES = ("kick", "hat")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Train the BeatNet kick/hat TCN.")
    p.add_argument("--data-dir", default=cfg.TRAINING_DATA_DIR)
    p.add_argument("--out", default=cfg.NN_MODEL_PATH)
    p.add_argument("--epochs", type=int, default=80)
    p.add_argument("--lr", type=float, default=2e-3)
    p.add_argument("--channels", type=int, default=32)
    p.add_argument("--blocks", type=int, default=4)
    p.add_argument("--dropout", type=float, default=0.1)
    p.add_argument("--smear", type=int, default=2,
                   help="target half-width in frames around each onset")
    p.add_argument("--val-split", type=float, default=0.2)
    p.add_argument("--tol-ms", type=float, default=50.0,
                   help="match tolerance for F-measure")
    p.add_argument("--no-augment", action="store_true",
                   help="disable train-time gain/EQ/noise augmentation")
    p.add_argument("--crop-s", type=float, default=30.0,
                   help="train on one random crop of this many seconds per "
                        "song per epoch (0 = whole songs). Keeps epochs fast "
                        "on large libraries and acts as regularization.")
    p.add_argument("--sources", choices=["auto", "hand", "all"], default=None,
                   help="which sessions to train on (default: auto if any "
                        "teacher-labeled sessions exist, else all). Hand taps "
                        "have noisy timing; teacher labels are stem-accurate.")
    p.add_argument("--no-drop-head", action="store_true",
                   help="disable the drop head even if drop labels exist")
    p.add_argument("--force-drop-head", action="store_true",
                   help="train the drop head even below "
                        "cfg.DROP_HEAD_MIN_LABELS labels (default: refuse). "
                        "The resulting head is a probe, never a trigger — "
                        "keep NN_DROP_THRESHOLD = None")
    p.add_argument("--seed", type=int, default=0)
    return p.parse_args()


def split_sequences(seqs, val_split, seed):
    """Hold out whole sessions for validation (never split a song across both)."""
    rng = random.Random(seed)
    order = list(range(len(seqs)))
    rng.shuffle(order)
    n_val = max(1, int(round(len(seqs) * val_split))) if len(seqs) > 1 else 0
    val_idx = set(order[:n_val])
    train = [seqs[i] for i in order[n_val:]]
    val = [seqs[i] for i in order[:n_val]]
    if not train:                       # tiny library — train on everything
        train, val = seqs, []
    return train, val


def pos_weights(seqs, device):
    """
    BCE positive weights = neg/pos per class — onsets are rare, so up-weight.
    Only sessions where the class is actually labeled (mask=1) count.

    A frame is POSITIVE if the teacher put an onset there at all, i.e. its
    target reaches the salience floor — NOT `> 0.5`. The old `> 0.5` test
    counted only the top ~23% of kick labels as positive while the BCE target
    contained all of them, so the imbalance ratio was overstated ~4x: the
    Jun-12 run trained at pos_weight [29.5 22.5 16.1] against the sane
    [4.5 3.3 19.9] of the run before it, and could only be rescued by
    calibrating every threshold to 0.9 — a fragile operating point (R5).
    The salience VALUE stays the BCE target amplitude; it is a weight, not a
    gate. cfg.SALIENCE_TRUTH_MIN separately decides what gets SCORED
    (beatnet/dataset.py, TRAINING.md "Salience semantics").
    """
    floor = float(getattr(cfg, "SALIENCE_FLOOR", 0.05)) - 1e-6
    pos = np.zeros(len(CLASSES), dtype=np.float64)
    total = np.zeros(len(CLASSES), dtype=np.float64)
    for s in seqs:
        pos += (s.target >= floor).sum(axis=1) * s.mask
        total += s.target.shape[1] * s.mask
    neg = np.maximum(total - pos, 1.0)
    w = np.clip(neg / np.maximum(pos, 1.0), 1.0, 100.0)
    # Shape [n_out, 1] so it broadcasts against targets shaped [B, n_out, T]
    # (a bare [n_out] would try to align with the time axis and error out).
    return torch.tensor(w, dtype=torch.float32, device=device).view(-1, 1)


def session_probs(model, s, mean, std, device):
    """Sigmoid output [n_out, T] for one sequence (eval mode, no grad)."""
    with torch.no_grad():
        x, _ = to_tensors(s, mean, std, device)
        return torch.sigmoid(model(x))[0].cpu().numpy()


def evaluate(model, seqs, mean, std, device, tol, refractory,
             thresholds, per_session=False):
    """
    Per-class peak-picked F-measure (per-class tolerance: drops are slow
    events and match within seconds, onsets within ms). Sessions where a
    class is unlabeled (mask=0) are skipped for that class — we can't score
    against labels that were never made.
    """
    model.eval()
    agg = {c: {"tp": 0, "fp": 0, "fn": 0} for c in CLASSES}
    details = []
    for s in seqs:
        prob = session_probs(model, s, mean, std, device)
        row = {"sid": s.sid}
        for ci, c in enumerate(CLASSES):
            if s.mask[ci] < 0.5:
                row[c] = None
                continue
            pred = peak_pick(prob[ci], thresholds[c], refractory[ci])
            m = f_measure(pred, s.truth.get(ci, []), tol[ci],
                          s.ignore.get(ci))
            for k in ("tp", "fp", "fn"):
                agg[c][k] += m[k]
            row[c] = m["f1"]
        details.append(row)
    out = {}
    for c in CLASSES:
        tp, fp, fn = agg[c]["tp"], agg[c]["fp"], agg[c]["fn"]
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        out[c] = {"precision": prec, "recall": rec, "f1": f1}
    return (out, details) if per_session else out


def calibrate_thresholds(model, seqs, mean, std, device, tol,
                         refractory) -> dict:
    """
    Sweep each class's decision threshold on the scoring set and keep the F1
    maximizer. With heavy pos_weight in the loss, 0.5 is almost never the
    right operating point — calibration alone is worth several F1 points.
    """
    probs = [(s, session_probs(model, s, mean, std, device)) for s in seqs]
    best = {}
    for ci, c in enumerate(CLASSES):
        best_thr, best_f1 = 0.5, -1.0
        for thr in np.arange(0.10, 0.91, 0.05):
            tp = fp = fn = 0
            for s, prob in probs:
                if s.mask[ci] < 0.5:
                    continue
                pred = peak_pick(prob[ci], float(thr), refractory[ci])
                m = f_measure(pred, s.truth.get(ci, []), tol[ci],
                              s.ignore.get(ci))
                tp += m["tp"]; fp += m["fp"]; fn += m["fn"]
            prec = tp / (tp + fp) if (tp + fp) else 0.0
            rec = tp / (tp + fn) if (tp + fn) else 0.0
            f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
            if f1 > best_f1:
                best_thr, best_f1 = float(thr), f1
        best[c] = round(best_thr, 2)
    return best


def main() -> int:
    global CLASSES
    args = parse_args()
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    extractor = MelExtractor.from_config()
    library = Library(args.data_dir)

    # ── Drop head: enabled only once the library has enough drop labels ──
    # Training reads meta['labels']['drop'] and nothing else. SongBrain's
    # slam-anchored auto labels land exactly there (which flips the session's
    # per-class mask on by itself — R3 verified the whole flow end to end with
    # zero code changes in library.py / dataset.py). The hand taps live under
    # a SEPARATE 'hand_drop' key and are therefore invisible to the trainer by
    # construction: they are an eval-only sanity set (measured slam-offset sd
    # 3.83 s, three taps collapsing onto one slam, one negative offset).
    n_drop_labels = 0
    n_hand_drop = 0
    drop_sessions = 0
    drop_provenance: dict[str, int] = {}
    for s in library.list_sessions():
        meta = library.load_meta(s.id) or {}
        n = len(meta.get("labels", {}).get("drop", []))
        n_hand_drop += len(meta.get("hand_drop", []))
        if not n:
            continue
        n_drop_labels += n
        drop_sessions += 1
        prov = str(meta.get("teacher", {}).get("drops")
                   or ("hand-tap" if meta.get("source") != "auto" else
                       "unknown"))
        drop_provenance[prov] = drop_provenance.get(prov, 0) + n

    min_labels = int(getattr(cfg, "DROP_HEAD_MIN_LABELS", 100))
    drop_head = n_drop_labels > 0 and not args.no_drop_head
    if drop_head and n_drop_labels < min_labels and not args.force_drop_head:
        # REFUSE, don't just warn. The shipped checkpoint's drop F1 of 0.56 was
        # scored IN-SAMPLE over 15 labels (the trainer logged that warning
        # itself and it was shipped anyway). Kick/hat training continues.
        print(f"Drop head REFUSED: only {n_drop_labels} drop label(s), need "
              f"{min_labels} (cfg.DROP_HEAD_MIN_LABELS).")
        print(f"  Run the SongBrain drop-label job (auto/bass-slam-v1, ~570 "
              f"expected) or pass --force-drop-head to train it anyway.")
        print(f"  Training kick/hat only; the checkpoint will carry no drop "
              f"head.")
        drop_head = False
    if drop_head:
        CLASSES = ("kick", "hat", "drop")
        prov = ", ".join(f"{k}={v}" for k, v in sorted(drop_provenance.items()))
        print(f"Drop head ENABLED ({n_drop_labels} drop labels across "
              f"{drop_sessions} session(s))")
        print(f"  drop-label provenance: {prov or 'none'}")
        print(f"  hand_drop taps held out of training (eval-only): "
              f"{n_hand_drop}")
        if n_drop_labels < min_labels:
            print(f"  WARNING: --force-drop-head with only {n_drop_labels} "
                  f"labels (< {min_labels}) — the head will train but is NOT "
                  f"trustworthy. Keep NN_DROP_THRESHOLD = None (probe only) "
                  f"until eval_drops beats the heuristic on held-out songs.")

    print(f"Loading library from {args.data_dir} ...")
    seqs = build_sequences(library, extractor, classes=CLASSES, smear=args.smear)
    if not seqs:
        print("No sessions found. Record some with:  python collector.py")
        return 1

    n_auto = sum(1 for s in seqs if s.source == "auto")
    sources = args.sources or ("auto" if n_auto else "all")
    if sources != "all":
        kept = [s for s in seqs if s.source == sources]
        if drop_head and sources == "auto":
            # Legacy path from when hand taps were the ONLY source of drop
            # labels: a hand session that still carries labels['drop'] joins
            # the train set for the drop class alone, its noisy tapped kick/hat
            # masked out of the loss. Once SongBrain has moved the taps to
            # 'hand_drop' (eval-only) this selects nothing, by construction.
            di = CLASSES.index("drop")
            for s in seqs:
                if s.source == "hand" and s.mask[di] > 0.5:
                    s.mask[:di] = 0.0
                    s.mask[di + 1:] = 0.0
                    kept.append(s)
        seqs = kept
    print(f"  sources={sources} ({n_auto} auto, "
          f"{len([s for s in seqs if s.source == 'hand'])} hand in training set)")
    if not seqs:
        print(f"No sessions with source={sources}.")
        return 1

    total_frames = sum(s.mel.shape[1] for s in seqs)
    # Scoreable = the salient onsets the F1 truth set is built from; the
    # remainder are the don't-care band (still trained, at their salience).
    total_kick = sum(len(s.truth.get(0, [])) for s in seqs)
    total_hat = sum(len(s.truth.get(1, [])) for s in seqs)
    total_ign = sum(len(s.ignore.get(0, [])) + len(s.ignore.get(1, []))
                    for s in seqs)
    print(f"  {len(seqs)} sessions | {total_frames} frames "
          f"(~{total_frames * cfg.HOP_SIZE / cfg.SAMPLE_RATE / 60:.1f} min) | "
          f"{total_kick} salient kicks | {total_hat} salient hats | "
          f"{total_ign} sub-salient (trained, not scored)")

    masked_out = sum(1 for s in seqs for ci in range(len(CLASSES))
                     if s.mask[ci] < 0.5)
    if masked_out:
        print(f"  per-class masking: {masked_out} session-class pairs excluded "
              f"(unlabeled classes no longer train as negatives)")

    train, val = split_sequences(seqs, args.val_split, args.seed)
    mean, std = compute_norm(train)
    pw = pos_weights(train, device)
    print(f"  train={len(train)} sessions, val={len(val)} sessions, "
          f"pos_weight={pw.cpu().numpy().round(1).ravel()}")

    # n_out stays 2 (kick/hat from the trunk); the drop logit is produced by
    # the long-context branch and concatenated as a third row by forward().
    model = BeatTCN(n_mels=extractor.n_mels, channels=args.channels,
                    n_blocks=args.blocks, dropout=args.dropout,
                    n_out=2, drop_head=drop_head).to(device)
    rf = model.receptive_field
    n_params = sum(p.numel() for p in model.parameters())
    print(f"  model: {n_params} params, receptive field {rf} frames "
          f"(~{rf * cfg.HOP_SIZE / cfg.SAMPLE_RATE:.1f} s)")

    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    # reduction="none" so per-class session masks can zero out classes the
    # user never labeled in that session.
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pw, reduction="none")
    frame_rate = cfg.SAMPLE_RATE / cfg.HOP_SIZE
    tol_frames = max(1, int(round(args.tol_ms / 1000.0 * frame_rate)))
    # Per-class matching tolerance + peak-pick refractory. Drops are slow
    # events → ±4 s tolerance, 6 s refractory. These stay valid unchanged
    # under the v3 slam-anchored anticipatory target window (R3): the window
    # spans slam−4 s .. slam+4 s, so a peak anywhere inside it still matches
    # the slam label, and 6 s still separates consecutive drops.
    tol = [tol_frames, tol_frames, int(4.0 * frame_rate)][:len(CLASSES)]
    refractory = [
        max(1, int(round(cfg.NN_KICK_REFRACTORY_S * frame_rate))),
        max(1, int(round(cfg.NN_HAT_REFRACTORY_S * frame_rate))),
        int(6.0 * frame_rate),
    ][:len(CLASSES)]
    neutral_thr = {c: 0.5 for c in CLASSES}
    aug_rng = np.random.default_rng(args.seed) if not args.no_augment else None
    crop_frames = int(args.crop_s * cfg.SAMPLE_RATE / cfg.HOP_SIZE)
    crop_rng = random.Random(args.seed + 1)
    # Cosine decay to ~0 over the run — with per-song gradients a fixed LR
    # bounces around the optimum instead of settling (the observed plateau).
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.epochs)

    best_f1 = -1.0
    best_state = None
    t0 = time.time()
    for epoch in range(1, args.epochs + 1):
        model.train()
        random.shuffle(train)
        epoch_loss = 0.0
        for s in train:
            x, y = to_tensors(s, mean, std, device, rng=aug_rng)
            if crop_frames and x.shape[-1] > crop_frames:
                start = crop_rng.randint(0, x.shape[-1] - crop_frames)
                x = x[..., start:start + crop_frames]
                y = y[..., start:start + crop_frames]
            mt = torch.from_numpy(s.mask).to(device).view(1, -1, 1)
            opt.zero_grad()
            logits = model(x)
            raw = loss_fn(logits, y) * mt
            denom = mt.sum() * y.shape[-1]
            if denom <= 0:
                continue
            loss = raw.sum() / denom
            loss.backward()
            opt.step()
            epoch_loss += loss.item()
        epoch_loss /= max(1, len(train))
        sched.step()

        if epoch % 5 == 0 or epoch == args.epochs:
            scoreset = val if val else train
            scores = evaluate(model, scoreset, mean, std, device,
                              tol, refractory, neutral_thr)
            # Model selection uses kick/hat ONLY — with few drop labels the
            # drop F1 is noise and must not pick the checkpoint.
            mean_f1 = float(np.mean([scores[c]["f1"] for c in ("kick", "hat")]))
            tag = "val" if val else "train"
            extra = (f" drop={scores['drop']['f1']:.2f}"
                     if "drop" in scores else "")
            print(f"  epoch {epoch:3d}  loss {epoch_loss:.4f}  "
                  f"{tag} F1 kick={scores['kick']['f1']:.2f} "
                  f"hat={scores['hat']['f1']:.2f}{extra} (k/h mean {mean_f1:.2f})")
            if mean_f1 >= best_f1:
                best_f1 = mean_f1
                best_state = {k: v.detach().cpu().clone()
                              for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)
    print(f"Done in {time.time() - t0:.1f}s. Best mean F1 (thr 0.5) = {best_f1:.3f}")

    # ── Threshold calibration + final report ─────────────────────────
    scoreset = val if val else train
    # Rare classes (drop) may have NO labeled session in the val split —
    # then their threshold would calibrate on nothing and the report would
    # show a meaningless 0.00. Fall back to train-set sessions for any class
    # absent from the scoring set (their other-class masks are 0, so they
    # can't pollute kick/hat numbers).
    for ci, c in enumerate(CLASSES):
        if not any(s.mask[ci] > 0.5 for s in scoreset):
            fallback = [s for s in train if s.mask[ci] > 0.5]
            if fallback:
                print(f"  note: no {c}-labeled session in val — scoring {c} "
                      f"on {len(fallback)} TRAIN session(s) (in-sample!)")
                scoreset = scoreset + fallback
    thresholds = calibrate_thresholds(model, scoreset, mean, std, device,
                                      tol, refractory)
    final, details = evaluate(model, scoreset, mean, std, device,
                              tol, refractory, thresholds,
                              per_session=True)
    final_f1 = float(np.mean([final[c]["f1"] for c in ("kick", "hat")]))
    print(f"Calibrated thresholds: {thresholds}")
    drop_line = ""
    if "drop" in final:
        drop_line = (f"  drop={final['drop']['f1']:.2f} "
                     f"(P{final['drop']['precision']:.2f}/"
                     f"R{final['drop']['recall']:.2f}, +/-4s)")
    print(f"Final {'val' if val else 'train'} F1: "
          f"kick={final['kick']['f1']:.2f} (P{final['kick']['precision']:.2f}/"
          f"R{final['kick']['recall']:.2f})  "
          f"hat={final['hat']['f1']:.2f} (P{final['hat']['precision']:.2f}/"
          f"R{final['hat']['recall']:.2f}){drop_line}  k/h mean={final_f1:.3f}")
    print("Per-session F1 (blank = class not labeled there):")
    for row in details:
        cells = "  ".join(
            f"{c}={row[c]:.2f}" if row[c] is not None else f"{c}= -- "
            for c in CLASSES)
        print(f"    {row['sid'][-24:]:>24}  {cells}")
    best_f1 = final_f1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ckpt = {
        "model_state": model.state_dict(),
        "hparams": model.hparams(),
        "feature": extractor.params(),
        "norm": {"mean": mean.tolist(), "std": std.tolist()},
        "classes": list(CLASSES),
        "receptive_field": rf,
        # Validation-calibrated operating points; inference inherits these
        # when config NN_*_THRESHOLD is None.
        "thresholds": thresholds,
        "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "n_sessions": len(seqs),
        "best_f1": best_f1,
        # Held-out sessions — eval_engines.py scores engines on exactly these
        # so the flux-vs-NN comparison is never on training data.
        "val_sessions": [s.sid for s in val],
        "train_sources": sources,
        # The label semantics this checkpoint was trained and scored under, so
        # any eval harness can assert it is comparing like with like (the
        # pre-v3 numbers were measured against a different truth set).
        "label_semantics": {
            "salience_floor": float(getattr(cfg, "SALIENCE_FLOOR", 0.05)),
            "salience_truth_min": float(getattr(cfg, "SALIENCE_TRUTH_MIN",
                                                0.5)),
            "drop_target": "anticipatory/slam-anchored-v3",
            "n_drop_labels": n_drop_labels,
            "drop_provenance": drop_provenance,
        },
    }
    torch.save(ckpt, out_path)
    print(f"Saved checkpoint -> {out_path}")
    print('Set BEAT_ENGINE = "nn" in config.py, then run: python soundserver.py')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
