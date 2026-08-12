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

import config as cfg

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
    ANTICIPATORY, SLAM-ANCHORED drop zone (v3). Drop labels are now the
    objective bass-slam instant (auto/bass-slam-v1, ~570 of them) instead of
    ~15 hand taps at the riser crest, so the target window had to move with
    them — and it had to move EARLY.

    The v2 window was [label-0.5 s .. label+3 s plateau .. +4.5 s decay], built
    on the assumption that the label marks the crest and the slam arrives
    later. Feeding slam instants into that window puts the entire positive
    region AT and AFTER the slam, which trains the head to fire late (R3) —
    precisely the "reactions late" complaint v3 exists to fix.

    v3 window, all four edges config-tunable:

        0 ──ramp──► 1 ────plateau──── 1 ──fall──► 0
        |           |                 |           |
      slam-4 s    slam-1 s         slam+2 s    slam+4 s

    The head is therefore already confident through the final bar of the build,
    which is what lets the Director pre-arm the ceremony (SONGBRAIN section 3)
    instead of reacting to the hit. Eval semantics are unchanged: train_model's
    +/-4 s match tolerance and 6 s peak-pick refractory both still bracket this
    window (R3 confirmed they stay valid).
    """
    y = np.zeros(n_frames, dtype=np.float32)
    ramp = max(1, int(getattr(cfg, "DROP_TARGET_RAMP_S", 4.0) * frame_rate))
    pre = int(getattr(cfg, "DROP_TARGET_PLATEAU_PRE_S", 1.0) * frame_rate)
    post = int(getattr(cfg, "DROP_TARGET_PLATEAU_POST_S", 2.0) * frame_rate)
    fall = max(1, int(getattr(cfg, "DROP_TARGET_FALL_S", 2.0) * frame_rate))
    rise = max(1, ramp - pre)                    # frames spent going 0 -> 1
    for f in frames:
        for d in range(-ramp, post + fall + 1):
            i = f + d
            if not (0 <= i < n_frames):
                continue
            if d < -pre:
                w = (d + ramp) / rise            # anticipatory ramp
            elif d <= post:
                w = 1.0                          # the drop zone
            else:
                w = 1.0 - (d - post) / fall      # decay
            if w > y[i]:
                y[i] = float(w)
    return y


class Sequence:
    """One session as model-ready arrays."""

    def __init__(self, sid: str, mel: np.ndarray, target: np.ndarray,
                 mask: np.ndarray, source: str = "hand",
                 truth: dict[int, list[int]] | None = None,
                 ignore: dict[int, list[int]] | None = None) -> None:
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
        # (strength >= cfg.SALIENCE_TRUTH_MIN) — engines are judged on the
        # hits that matter, not on ghost notes that carry fractional weight.
        self.truth = truth or {}
        # DON'T-CARE band per class index: real teacher onsets below the
        # salience truth line. A prediction landing on one of these is neither
        # a hit nor a miss — see f_measure(). Without this the trainer scored
        # the model as a FALSE POSITIVE for firing on onsets its own target
        # told it to fire on, on 77% of kick labels (R5).
        self.ignore = ignore or {}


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
        # ONE definition of "positive" across the pipeline (SONGBRAIN 6.1):
        #   positive  = strength >= SALIENCE_FLOOR   -> trains, counts in
        #               train_model.pos_weights, amplitude = the strength;
        #   scoreable = strength >= SALIENCE_TRUTH_MIN -> counts in the F1
        #               truth set (the hits the show must commit light to);
        #   between   = don't-care (self.ignore).
        # Note that no label is ever DROPPED: the salience continuum is the
        # signal, and the runtime threshold picks the operating point.
        truth_min = float(getattr(cfg, "SALIENCE_TRUTH_MIN", 0.5))
        floor = float(getattr(cfg, "SALIENCE_FLOOR", 0.05))
        rows, truth, ignore = [], {}, {}
        for ci, c in enumerate(classes):
            frames = labels.get(c, [])
            if c == "drop":
                rows.append(make_drop_target(n_frames, frames, frame_rate))
                truth[ci] = list(frames)
                ignore[ci] = []
                continue
            strengths = all_strengths.get(c) or [1.0] * len(frames)
            rows.append(make_target(n_frames, frames, smear, strengths))
            pairs = list(zip(frames, strengths))
            truth[ci] = [f for f, s in pairs if s >= truth_min]
            ignore[ci] = [f for f, s in pairs if floor <= s < truth_min]
        target = np.stack(rows, axis=0)                    # [n_out, T]
        mask = np.array([1.0 if c in labeled else 0.0 for c in classes],
                        dtype=np.float32)
        sequences.append(Sequence(info.id, mel.T.copy(), target, mask,
                                  source=meta.get("source", "hand"),
                                  truth=truth, ignore=ignore))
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


def f_measure(pred: list[int], truth: list[int], tol: int,
              ignore: list[int] | None = None) -> dict:
    """
    Greedy 1-1 match within ±tol frames → precision/recall/F1 + counts.

    `ignore` is the DON'T-CARE band: frames where the teacher found a real
    onset that is below the salience truth line (cfg.SALIENCE_TRUTH_MIN). An
    unmatched prediction within ±tol of one of those is discarded — neither TP
    nor FP — because the model is not wrong there, it is merely firing on a
    hit the show would not have committed light to. Scoring those as false
    positives (the pre-v3 behaviour, on 77% of kick labels) is a structural
    precision tax on every engine measured in this project (R5).

    Left optional and last so existing 3-arg callers keep their exact
    semantics.
    """
    truth_sorted = sorted(truth)
    used = [False] * len(truth_sorted)
    tp = 0
    unmatched: list[int] = []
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
        else:
            unmatched.append(p)
    ignored = 0
    if ignore and unmatched:
        ign = np.asarray(sorted(ignore))
        for p in unmatched:
            j = int(np.searchsorted(ign, p))
            near = [ign[k] for k in (j - 1, j) if 0 <= k < ign.shape[0]]
            if any(abs(p - int(t)) <= tol for t in near):
                ignored += 1
    fp = len(unmatched) - ignored
    fn = len(truth_sorted) - tp
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {"precision": prec, "recall": rec, "f1": f1,
            "tp": tp, "fp": fp, "fn": fn, "ignored": ignored}
