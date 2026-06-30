"""
eval_clock.py — offline regression harness for the BeatClock.

Replays each recorded session in training_data/ (real music with hand-labeled,
onset-snapped kicks) through the exact analyzer front-end (same FFT, same
SpectralFluxOnsetDetector instances) feeding a BeatClock, then scores:

  • BPM accuracy — clock BPM vs "true" BPM derived from the median inter-kick
    interval of the hand labels (4-on-floor assumption; sessions with <20
    kicks are skipped for BPM truth). Octave hits (2× / 0.5×) reported
    separately from exact hits.
  • Grid phase error — for every labeled kick (after a warm-up), distance to
    the nearest grid line of the clock's *then-current* grid, in ms. This
    measures predictive quality: a clock that merely reacts scores poorly here.
  • aubio cross-check — the same audio through aubio.tempo; label→nearest
    aubio-beat distance and aubio BPM vs truth, as the baseline to beat.

Usage:
    python eval_clock.py            # all sessions
    python eval_clock.py --warmup 8 # ignore the first N seconds of each clip
"""
from __future__ import annotations

import argparse

import numpy as np

import config as cfg
from beatclock import BeatClock
from beatnet.library import Library
from soundserver import SpectralFluxOnsetDetector

try:
    import aubio
except ImportError:
    aubio = None


def make_detectors(history_frames: int):
    kick = SpectralFluxOnsetDetector(
        cfg.KICK_FREQ_LO, cfg.KICK_FREQ_HI, cfg.SAMPLE_RATE, cfg.FFT_CHUNK,
        cfg.KICK_REFRACTORY_S, cfg.KICK_SENSITIVITY, cfg.KICK_MIN_FLUX,
        history_frames)
    snare = SpectralFluxOnsetDetector(
        cfg.SNARE_FREQ_LO, cfg.SNARE_FREQ_HI, cfg.SAMPLE_RATE, cfg.FFT_CHUNK,
        cfg.SNARE_REFRACTORY_S, cfg.SNARE_SENSITIVITY, cfg.SNARE_MIN_FLUX,
        history_frames)
    return kick, snare


def run_clock(audio: np.ndarray, label_times: list[float],
              warmup_s: float) -> dict:
    """Stream audio through detectors + BeatClock; collect metrics."""
    sr, hop, nfft = cfg.SAMPLE_RATE, cfg.HOP_SIZE, cfg.FFT_CHUNK
    frame_rate = sr / hop
    history = max(15, int(frame_rate * cfg.ONSET_HISTORY_S))
    kick_det, snare_det = make_detectors(history)
    clock = BeatClock(frame_rate)

    hann = np.hanning(nfft).astype(np.float32)
    buf = np.zeros(nfft, dtype=np.float32)
    n_frames = len(audio) // hop

    labels = sorted(t for t in label_times)
    li = 0
    phase_errs_ms: list[float] = []
    bpm_trace: list[float] = []
    conf_trace: list[float] = []
    grid_fills = 0

    for i in range(n_frames):
        now = (i + 1) * hop / sr
        buf = np.roll(buf, -hop)
        buf[-hop:] = audio[i * hop:(i + 1) * hop]
        spec = np.abs(np.fft.rfft(buf * hann, n=nfft))
        log_spec = np.log1p(spec).astype(np.float32)

        is_kick = kick_det.update(log_spec, now)
        is_snare = snare_det.update(log_spec, now)
        env = kick_det.last_flux + 0.5 * snare_det.last_flux
        clock.feed_frame(env, now)
        if is_kick:
            clock.on_onset(now, 1.0)
        elif is_snare:
            clock.on_onset(now, 0.5)
        if clock.maybe_grid_beat(now):
            grid_fills += 1

        if now >= warmup_s:
            bpm_trace.append(clock.bpm)
            conf_trace.append(clock.confidence)
            # Score every label that falls inside this hop against the grid
            # as it existed at that moment (predictive, not retrospective).
            hop_start = now - hop / sr
            while li < len(labels) and labels[li] < now:
                t = labels[li]
                li += 1
                if t < hop_start or t < warmup_s or clock.period <= 0:
                    continue
                err = (t - clock.anchor) % clock.period
                err = min(err, clock.period - err)
                phase_errs_ms.append(err * 1000.0)
        else:
            # Consume labels inside warm-up without scoring.
            while li < len(labels) and labels[li] < now:
                li += 1

    return {
        "bpm_trace": np.array(bpm_trace),
        "conf_trace": np.array(conf_trace),
        "phase_errs_ms": np.array(phase_errs_ms),
        "grid_fills": grid_fills,
    }


def run_aubio(audio: np.ndarray, label_times: list[float],
              warmup_s: float) -> dict:
    if aubio is None:
        return {"bpm_trace": np.array([]), "beat_times": np.array([])}
    sr, hop = cfg.SAMPLE_RATE, cfg.HOP_SIZE
    tempo = aubio.tempo("default", cfg.WIN_SIZE, hop, sr)
    try:
        tempo.set_silence(cfg.AUBIO_SILENCE_DB)
        tempo.set_threshold(cfg.AUBIO_TEMPO_THRESHOLD)
    except AttributeError:
        pass
    n_frames = len(audio) // hop
    bpm_trace, beat_times = [], []
    for i in range(n_frames):
        now = (i + 1) * hop / sr
        chunk = np.ascontiguousarray(audio[i * hop:(i + 1) * hop],
                                     dtype=np.float32)
        beat = tempo(chunk)
        if beat[0]:
            beat_times.append(now)
        if now >= warmup_s:
            bpm_trace.append(float(tempo.get_bpm()))
    beats = np.array(beat_times)
    errs = []
    for t in label_times:
        if t < warmup_s or beats.size == 0:
            continue
        errs.append(float(np.min(np.abs(beats - t))) * 1000.0)
    return {"bpm_trace": np.array(bpm_trace),
            "beat_errs_ms": np.array(errs)}


def bpm_verdict(estimate: float, truth: float) -> str:
    if truth <= 0 or estimate <= 0:
        return "n/a"
    for mult, tag in ((1.0, "EXACT"), (2.0, "2x"), (0.5, "0.5x")):
        if abs(estimate - truth * mult) / (truth * mult) < 0.04:
            return tag
    return "WRONG"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=cfg.TRAINING_DATA_DIR)
    ap.add_argument("--warmup", type=float, default=8.0)
    args = ap.parse_args()

    lib = Library(args.data_dir)
    sessions = lib.list_sessions()
    if not sessions:
        print("No sessions in", args.data_dir)
        return 1

    rows = []
    for info in sessions:
        meta = lib.load_meta(info.id)
        audio = lib.load_audio(info.id)
        if meta is None or audio is None:
            continue
        sr, hop = meta.get("sr", cfg.SAMPLE_RATE), meta.get("hop", cfg.HOP_SIZE)
        kick_frames = meta.get("labels", {}).get("kick", [])
        label_times = [(f + 1) * hop / sr for f in kick_frames]

        # Truth BPM from median inter-kick interval (needs dense labels).
        truth_bpm = 0.0
        if len(label_times) >= 20:
            iv = np.diff(sorted(label_times))
            iv = iv[(iv > 0.2) & (iv < 2.0)]
            if iv.size >= 10:
                truth_bpm = 60.0 / float(np.median(iv))

        clock_r = run_clock(audio, label_times, args.warmup)
        aubio_r = run_aubio(audio, label_times, args.warmup)

        cb = float(np.median(clock_r["bpm_trace"])) if clock_r["bpm_trace"].size else 0.0
        ab = float(np.median(aubio_r["bpm_trace"])) if aubio_r["bpm_trace"].size else 0.0
        pe = clock_r["phase_errs_ms"]
        ae = aubio_r.get("beat_errs_ms", np.array([]))
        rows.append({
            "name": info.name[:14], "truth": truth_bpm,
            "clock_bpm": cb, "clock_v": bpm_verdict(cb, truth_bpm),
            "aubio_bpm": ab, "aubio_v": bpm_verdict(ab, truth_bpm),
            "phase_med": float(np.median(pe)) if pe.size else -1,
            "phase_p90": float(np.percentile(pe, 90)) if pe.size else -1,
            "aubio_med": float(np.median(ae)) if ae.size else -1,
            "conf": float(np.median(clock_r["conf_trace"])) if clock_r["conf_trace"].size else 0,
            "fills": clock_r["grid_fills"],
        })

    print(f"{'session':>14} | {'truth':>6} | {'clock':>6} {'':>5} | "
          f"{'aubio':>6} {'':>5} | {'phs med':>7} {'p90':>6} | "
          f"{'aubio med':>9} | {'conf':>4} | fills")
    for r in rows:
        print(f"{r['name']:>14} | {r['truth']:6.1f} | {r['clock_bpm']:6.1f} "
              f"{r['clock_v']:>5} | {r['aubio_bpm']:6.1f} {r['aubio_v']:>5} | "
              f"{r['phase_med']:7.0f} {r['phase_p90']:6.0f} | "
              f"{r['aubio_med']:9.0f} | {r['conf']:4.2f} | {r['fills']}")

    scored = [r for r in rows if r["truth"] > 0]
    if scored:
        c_ok = sum(1 for r in scored if r["clock_v"] in ("EXACT",))
        c_oct = sum(1 for r in scored if r["clock_v"] in ("2x", "0.5x"))
        a_ok = sum(1 for r in scored if r["aubio_v"] in ("EXACT",))
        a_oct = sum(1 for r in scored if r["aubio_v"] in ("2x", "0.5x"))
        pm = [r["phase_med"] for r in scored if r["phase_med"] >= 0]
        am = [r["aubio_med"] for r in scored if r["aubio_med"] >= 0]
        print(f"\nBPM   — clock: {c_ok}/{len(scored)} exact, {c_oct} octave | "
              f"aubio: {a_ok}/{len(scored)} exact, {a_oct} octave")
        if pm and am:
            print(f"PHASE — clock median-of-medians {np.median(pm):.0f} ms | "
                  f"aubio {np.median(am):.0f} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
