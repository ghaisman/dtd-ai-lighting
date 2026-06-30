"""
eval_engines.py — the BEAT_ENGINE decision metric.

Streams the checkpoint's held-out sessions through BOTH live engines exactly
as soundserver runs them — causally, frame by frame:

  • spectral-flux detectors (the current BEAT_ENGINE="spectralflux"), and
  • the trained BeatNet student (BEAT_ENGINE="nn"),

then scores each against the teacher labels (demucs drum-stem ground truth).
Same audio, same labels, same tolerance — whichever wins should drive
is_kick / is_hat.

Usage:
    python eval_engines.py                  # held-out sessions from checkpoint
    python eval_engines.py --all-auto       # every auto session (incl. train)
"""
from __future__ import annotations

import sys
import argparse

import numpy as np

import config as cfg
from beatnet.dataset import f_measure
from beatnet.infer import RealTimeBeatNet
from beatnet.library import Library
from soundserver import SpectralFluxOnsetDetector

# Windows consoles/redirects default to cp1252; song filenames are UTF-8
# (artist names with any non-Latin-1 char crash bare print()). Force UTF-8.
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def stream_engines(audio: np.ndarray, net: RealTimeBeatNet
                   ) -> tuple[dict, dict]:
    """Run both engines causally; return ({'kick': frames, 'hat': frames}, …)."""
    sr, hop, nfft = cfg.SAMPLE_RATE, cfg.HOP_SIZE, cfg.FFT_CHUNK
    frame_rate = sr / hop
    history = max(15, int(frame_rate * cfg.ONSET_HISTORY_S))
    kick_det = SpectralFluxOnsetDetector(
        cfg.KICK_FREQ_LO, cfg.KICK_FREQ_HI, sr, nfft,
        cfg.KICK_REFRACTORY_S, cfg.KICK_SENSITIVITY, cfg.KICK_MIN_FLUX, history)
    hat_det = SpectralFluxOnsetDetector(
        cfg.HAT_FREQ_LO, cfg.HAT_FREQ_HI, sr, nfft,
        cfg.HAT_REFRACTORY_S, cfg.HAT_SENSITIVITY, cfg.HAT_MIN_FLUX, history)
    net.reset()

    hann = np.hanning(nfft).astype(np.float32)
    buf = np.zeros(nfft, dtype=np.float32)
    flux = {"kick": [], "hat": []}
    nn = {"kick": [], "hat": []}
    for i in range(len(audio) // hop):
        now = (i + 1) * hop / sr
        buf = np.roll(buf, -hop)
        buf[-hop:] = audio[i * hop:(i + 1) * hop]
        spec = np.abs(np.fft.rfft(buf * hann, n=nfft))
        log_spec = np.log1p(spec).astype(np.float32)
        if kick_det.update(log_spec, now):
            flux["kick"].append(i)
        if hat_det.update(log_spec, now):
            flux["hat"].append(i)
        r = net.update(spec, now)
        # The net's causal peak-picker reports the previous frame's peak.
        if r.is_kick:
            nn["kick"].append(i - 1)
        if r.is_hat:
            nn["hat"].append(i - 1)
    return flux, nn


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=cfg.TRAINING_DATA_DIR)
    ap.add_argument("--model", default=cfg.NN_MODEL_PATH)
    ap.add_argument("--all-auto", action="store_true",
                    help="evaluate every auto session, not just held-out ones")
    ap.add_argument("--tol-ms", type=float, default=50.0)
    args = ap.parse_args()

    lib = Library(args.data_dir)
    net = RealTimeBeatNet(args.model,
                          kick_threshold=cfg.NN_KICK_THRESHOLD,
                          hat_threshold=cfg.NN_HAT_THRESHOLD,
                          kick_refractory_s=cfg.NN_KICK_REFRACTORY_S,
                          hat_refractory_s=cfg.NN_HAT_REFRACTORY_S)
    import torch
    ckpt = torch.load(args.model, map_location="cpu")
    val_ids = set(ckpt.get("val_sessions", []))

    sessions = []
    for s in lib.list_sessions():
        meta = lib.load_meta(s.id) or {}
        if meta.get("source") != "auto":
            continue
        if args.all_auto or s.id in val_ids:
            sessions.append((s, meta))
    if not sessions:
        print("No matching auto sessions. Train first (python train_model.py) "
              "or pass --all-auto.")
        return 1
    tag = "ALL auto" if args.all_auto else "HELD-OUT"
    print(f"Engine A/B on {len(sessions)} {tag} sessions, "
          f"tolerance +/-{args.tol_ms:.0f} ms")

    tol = max(1, int(round(args.tol_ms / 1000.0 * cfg.SAMPLE_RATE / cfg.HOP_SIZE)))
    agg = {e: {c: {"tp": 0, "fp": 0, "fn": 0} for c in ("kick", "hat")}
           for e in ("flux", "nn")}
    for s, meta in sessions:
        audio = lib.load_audio(s.id)
        if audio is None:
            continue
        flux_ev, nn_ev = stream_engines(audio, net)
        labels = meta.get("labels", {})
        strengths = meta.get("label_strengths", {})
        # Judge on the salient onsets (strength >= 0.5) — same truth the
        # trainer reports on. Ghost notes carry partial training weight but
        # neither engine is penalized for skipping them.
        truth = {}
        for c in ("kick", "hat"):
            fr = labels.get(c, [])
            st = strengths.get(c) or [1.0] * len(fr)
            truth[c] = [f for f, v in zip(fr, st) if v >= 0.5]
        line = f"  {s.name[:34]:>34}:"
        for ename, ev in (("flux", flux_ev), ("nn", nn_ev)):
            for c in ("kick", "hat"):
                m = f_measure(ev[c], truth.get(c, []), tol)
                for k in ("tp", "fp", "fn"):
                    agg[ename][c][k] += m[k]
                line += f"  {ename}.{c[0]}={m['f1']:.2f}"
        print(line)

    print("\nTOTALS (causal, vs teacher labels):")
    verdict = {}
    for ename in ("flux", "nn"):
        for c in ("kick", "hat"):
            a = agg[ename][c]
            prec = a["tp"] / (a["tp"] + a["fp"]) if (a["tp"] + a["fp"]) else 0.0
            rec = a["tp"] / (a["tp"] + a["fn"]) if (a["tp"] + a["fn"]) else 0.0
            f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
            verdict[(ename, c)] = f1
            print(f"  {ename:>4} {c:<4}  P={prec:.2f} R={rec:.2f} F1={f1:.2f}")
    nn_wins = sum(verdict[("nn", c)] > verdict[("flux", c)]
                  for c in ("kick", "hat"))
    rec = "nn" if nn_wins == 2 else "spectralflux"
    print(f"\nVERDICT: NN wins {nn_wins}/2 classes "
          f"-> recommended BEAT_ENGINE = \"{rec}\" (set in config.py)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
