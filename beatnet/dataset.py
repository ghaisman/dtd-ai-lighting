"""
beatnet.dataset — turn the library into training tensors + scoring helpers.

Targets are *smeared*: an onset at frame f also softly activates a couple of
neighbouring frames (triangular, weight tapering to 0). Hand labels are never
sample-accurate even after snapping, and frame quantization adds ±1 of slop, so
a hard one-hot target would punish the net for being one frame early/late on an
essentially correct prediction. Smearing makes the loss tolerant of that.

torch is imported here (this module is trainer-side only).
"""
from __future__ import annotations

import numpy as np
import torch

from .features import MelExtractor
from .library import Library


def make_target(n_frames: int, frames: list[int], smear: int = 2,
                strengths: list[float] | None = None) -> np.ndarray:
    """
    One soft target row [n_frames] with triangular peaks at onsets.

    `strengths` (parallel to `frames`, default 1.0) scales each peak: a
    salience-weighted target teaches the net to output ~salience, so the
    runtime threshold cleanly separates committed hits from ghost notes.
    """
    y = np.zeros(n_frames, dtype=np.float32)
    for j, f in enumerate(frames):
        s = strengths[j] if strengths and j < len(strengths) else 1.0
        for d in range(-smear, smear + 1):
            i = f + d
            if 0 <= i < n_frames:
                w = s * (1.0 - abs(d) / (smear + 1))
                if w > y[i]:
                    y[i] = w
    return y


def make_drop_target(n_frames: int, frames: list[int],
                     frame_rate: float) -> np.ndarray:
    """
    Drop targets are a trapezoid "drop zone", not a narrow peak: the user's
    tap marks the riser crest, and the slam lands up to several seconds
    later — so the positive region runs from 0.5 s before the label through
    a 3 s plateau, decaying over 1.5 s. Any confident prediction inside the
    transition counts.
    """
    y = np.zeros(n_frames, dtype=np.float32)
    pre = int(0.5 * frame_rate)
    plateau = int(3.0 * frame_rate)
    fall = int(1.5 * frame_rate)
    for f in frames:
        for d in range(-pre, plateau + fall + 1):
            i = f + d
            if not (0 <= i < n_frames):
                continue
            if d < 0:
                w = 1.0 + d / (pre + 1)              # ramp up
            elif d <= plateau:
                w = 1.0                              # the drop zone
            else:
                w = 1.0 - (d - plateau) / (fall + 1)  # decay
            if w > y[i]:
                y[i] = w
    return y


class Sequence:
    """One session as model-ready arrays."""

    def __init__(self, sid: str, mel: np.ndarray, target: np.ndarray,
                 mask: np.ndarray, source: str = "hand",
                 truth: dict[int, list[int]] | None = None) -> None:
        self.sid = sid
        self.mel = mel            # [n_mels, T]
        self.target = target      # [n_out, T]
        # Per-class loss mask [n_out]: 1.0 only for classes the user labeled
        # in this session. A kicks-only pass must not teach hat-negatives —
        # unlabeled real hats would otherwise poison the training signal.
        self.mask = mask
        # "auto" = teacher-labeled (demucs stem, sample-accurate) vs
        # "hand" = tapped (noisy timing, possibly incomplete).
        self.source = source
        # Evaluation ground truth per class index: the SALIENT onsets
        # (strength >= 0.5) — engines are judged on the hits that matter,
        # not on ghost notes that carry fractional training weight.
        self.truth = truth or {}


def build_sequences(library: Library, extractor: MelExtractor,
                    classes: tuple[str, ...] = ("kick", "hat"),
                    smear: int = 2) -> list[Sequence]:
    """
    Recompute log-mel from each session's WAV (with the *current* extractor, so
    features always match inference) and pair it with smeared targets.
    """
    sequences: list[Sequence] = []
    for info in library.list_sessions():
        meta = library.load_meta(info.id)
        audio = library.load_audio(info.id)
        if meta is None or audio is None:
            continue
        mel = extractor.melgram_from_audio(audio)          # [T, n_mels]
        n_frames = mel.shape[0]
        if n_frames == 0:
            continue
        labels = meta.get("labels", {})
        # Salience is only trustworthy when derived from the demucs drum stem
        # (teacher.salience is True). The mix-proxy variant ("mix-proxy")
        # measured median strength 0.25 with bass contamination — using it
        # collapsed training targets to mush (val F1 0.59 vs 0.77). Ignore it.
        stem_salience = meta.get("teacher", {}).get("salience") is True
        all_strengths = meta.get("label_strengths", {}) if stem_salience else {}
        # Migration heuristic for sessions saved before labeled_classes
        # existed: a class counts as labeled if it has any events.
        labeled = set(meta.get("labeled_classes")
                      or [c for c, v in labels.items() if v])
        frame_rate = extractor.sr / extractor.hop
        rows, truth = [], {}
        for ci, c in enumerate(classes):
            frames = labels.get(c, [])
            if c == "drop":
                rows.append(make_drop_target(n_frames, frames, frame_rate))
                truth[ci] = list(frames)
                continue
            strengths = all_strengths.get(c) or [1.0] * len(frames)
            rows.append(make_target(n_frames, frames, smear, strengths))
            truth[ci] = [f for f, s in zip(frames, strengths) if s >= 0.5]
        target = np.stack(rows, axis=0)                    # [n_out, T]
        mask = np.array([1.0 if c in labeled else 0.0 for c in classes],
                        dtype=np.float32)
        sequences.append(Sequence(info.id, mel.T.copy(), target, mask,
                                  source=meta.get("source", "hand"),
                                  truth=truth))
    return sequences


def augment_mel(x: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """
    Cheap train-time augmentation on a normalized melgram [n_mels, T]:
    overall gain offset, linear EQ tilt across the mel axis, Gaussian noise.
    All loudness/EQ-shaped — the distortions a different playback chain or
    mix would produce — so the net stops keying on absolute levels.
    """
    n_mels = x.shape[0]
    gain = rng.uniform(-0.4, 0.4)
    tilt = rng.uniform(-0.3, 0.3) * np.linspace(-1.0, 1.0, n_mels,
                                                dtype=np.float32)[:, None]
    noise = rng.normal(0.0, rng.uniform(0.02, 0.12), size=x.shape)
    return (x + gain + tilt + noise).astype(np.float32)


def compute_norm(sequences: list[Sequence]) -> tuple[np.ndarray, np.ndarray]:
    """Per-mel-bin mean/std over all training frames (std floored to avoid /0)."""
    if not sequences:
        raise ValueError("no training sequences")
    allm = np.concatenate([s.mel for s in sequences], axis=1)  # [n_mels, totalT]
    mean = allm.mean(axis=1).astype(np.float32)
    std = allm.std(axis=1).astype(np.float32)
    std[std < 1e-5] = 1e-5
    return mean, std


def to_tensors(seq: Sequence, mean: np.ndarray, std: np.ndarray,
               device: str = "cpu",
               rng: np.random.Generator | None = None
               ) -> tuple[torch.Tensor, torch.Tensor]:
    """Normalize (and optionally augment) → x [1, n_mels, T], y [1, n_out, T]."""
    x = (seq.mel - mean[:, None]) / std[:, None]
    if rng is not None:
        x = augment_mel(x, rng)
    xt = torch.from_numpy(np.ascontiguousarray(x, dtype=np.float32))[None].to(device)
    yt = torch.from_numpy(np.ascontiguousarray(seq.target, dtype=np.float32))[None].to(device)
    return xt, yt


# ── Evaluation: peak-pick then match against ground truth ─────────────
def peak_pick(prob: np.ndarray, threshold: float, refractory: int) -> list[int]:
    """
    Frames where `prob` crosses `threshold` at a local maximum, with a
    refractory gap (frames) — mirrors the runtime decoder closely enough to be
    a faithful proxy for live performance.
    """
    picks: list[int] = []
    last = -10 ** 9
    n = prob.shape[0]
    for t in range(n):
        if prob[t] < threshold:
            continue
        left = prob[t - 1] if t > 0 else -1.0
        right = prob[t + 1] if t + 1 < n else -1.0
        if prob[t] >= left and prob[t] >= right and (t - last) >= refractory:
            picks.append(t)
            last = t
    return picks


def f_measure(pred: list[int], truth: list[int], tol: int) -> dict:
    """Greedy 1-1 match within ±tol frames → precision/recall/F1 + counts."""
    truth_sorted = sorted(truth)
    used = [False] * len(truth_sorted)
    tp = 0
    for p in sorted(pred):
        best_j, best_d = -1, tol + 1
        for j, t in enumerate(truth_sorted):
            if used[j]:
                continue
            d = abs(p - t)
            if d <= tol and d < best_d:
                best_j, best_d = j, d
        if best_j >= 0:
            used[best_j] = True
            tp += 1
    fp = len(pred) - tp
    fn = len(truth_sorted) - tp
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {"precision": prec, "recall": rec, "f1": f1,
            "tp": tp, "fp": fp, "fn": fn}
