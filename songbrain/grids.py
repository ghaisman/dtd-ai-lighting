"""
songbrain.grids — the beat-grid truth layer.

R3's measured verdict: the grid the whole show rests on is octave-wrong on
~16% of the library and irregular on ~29%, because autolabel.py builds
`Audio2Beats(..., dbn=False)` — beat_this's DBN post-processor is a madmom
wrapper and madmom was believed uninstallable. It is installable in a sidecar
venv, so this module runs madmom as the REFEREE:

    beat_this stays the tracker for new songs; madmom is the fixer.
    Run BOTH and reconcile — do NOT swap wholesale.

That last line is normative (R3 risk: madmom halves 'Dissonant' 114.8 -> 78.9,
and calls 127.66 where beat_this says exactly 125.00). So this module never
destroys anything: madmom's answer lands in NEW session keys `beats_dbn` /
`downbeats_dbn` beside the untouched `beats` / `downbeats`, and two separate
confidences are published:

    grid_confidence        is this grid REGULAR (no dropped/inserted beats)
    bpm_octave_confidence  is it at the RIGHT OCTAVE

They are independent failure modes and must not be collapsed into one number:
Womp Portal's half-time grid has a fault rate of 0.061 — it is a perfectly
regular grid at exactly the wrong tempo, and any confidence built on inter-beat
regularity alone rates it as trustworthy.

Everything here works on the SESSION audio timeline (training_data/<s>/audio.wav,
mono 44.1 kHz), which is the timeline the cached grid and every training label
already live on. Running madmom against music/*.wav instead would introduce an
alignment question nobody needs.

CLI:
    python -m songbrain.grids                     # regrid everything missing
    python -m songbrain.grids --limit 3           # smoke test
    python -m songbrain.grids --workers 4 --force
    python -m songbrain.grids --report            # audit, runs no madmom
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Optional

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from songbrain import paths
else:
    from . import paths

FR_LABEL = paths.FR_LABEL

# ── tunables (config overrides, defaults are R3's measured settings) ──
MADMOM_WORKERS = int(paths.cv("SONGBRAIN_MADMOM_WORKERS", 3))
FAULT_TOL = float(paths.cv("SONGBRAIN_GRID_FAULT_TOL", 0.25))
FAULT_SCALE = float(paths.cv("SONGBRAIN_GRID_FAULT_SCALE", 0.10))
GAP_SCALE = float(paths.cv("SONGBRAIN_GRID_GAP_SCALE", 0.25))
BPM_PRIOR_CENTER = float(paths.cv("SONGBRAIN_BPM_PRIOR_CENTER", 132.0))
BPM_PRIOR_SIGMA = float(paths.cv("SONGBRAIN_BPM_PRIOR_SIGMA_OCT", 0.32))
BPM_WINDOW = (float(paths.cv("SONGBRAIN_BPM_WINDOW_LO", 88.0)),
              float(paths.cv("SONGBRAIN_BPM_WINDOW_HI", 190.0)))
OCTAVE_TOL = float(paths.cv("SONGBRAIN_OCTAVE_TOL", 0.03))
BEAT_MATCH_S = float(paths.cv("SONGBRAIN_BEAT_MATCH_S", 0.07))


# ── grid readers ──────────────────────────────────────────────────────
def _times(meta: dict, key: str) -> np.ndarray:
    """Label frame indices -> seconds, the (f+1)*HOP/SR convention."""
    v = meta.get(key) or []
    if not len(v):
        return np.zeros(0, float)
    return np.asarray(paths.frames_to_time(np.asarray(v, dtype=float)), dtype=float)


def cached_grid(meta: dict) -> tuple[np.ndarray, np.ndarray]:
    """The beat_this (dbn=False) grid autolabel.py cached, in seconds."""
    return _times(meta, "beats"), _times(meta, "downbeats")


def dbn_grid(meta: dict) -> tuple[np.ndarray, np.ndarray]:
    """The madmom DBN grid, in seconds (empty if this song was never regridded)."""
    return _times(meta, "beats_dbn"), _times(meta, "downbeats_dbn")


def bpm_of(beats: np.ndarray) -> float:
    """Median-of-local-median tempo — immune to a handful of dropped beats."""
    if len(beats) < 4:
        return 0.0
    ibi = np.diff(beats)
    ibi = ibi[(ibi > 0.05) & (ibi < 4.0)]
    if not len(ibi):
        return 0.0
    return float(60.0 / np.median(ibi))


def fault_rate(beats: np.ndarray) -> float:
    """Fraction of inter-beat intervals that are a real FAULT (a dropped or
    inserted beat), as opposed to benign tempo drift.

    Comparing each IBI to the GLOBAL median flags every drifting song; comparing
    it to a local median (17-wide) separates the two, which is what makes this
    number usable as a confidence (R3 measured: median 2.58%, p90 8.88%).
    """
    if len(beats) < 8:
        return 1.0
    from scipy.ndimage import median_filter
    ibi = np.diff(beats)
    loc = median_filter(ibi, size=min(17, len(ibi)), mode="nearest")
    return float(np.mean(np.abs(ibi / np.maximum(loc, 1e-6) - 1.0) > FAULT_TOL))


def dominant_period(beats: np.ndarray) -> float:
    """The song's beat period, robust to missing beats."""
    if len(beats) < 4:
        return 0.0
    ibi = np.diff(beats)
    ibi = ibi[(ibi > 0.05) & (ibi < 4.0)]
    return float(np.median(ibi)) if len(ibi) else 0.0


def gap_rate(beats: np.ndarray) -> float:
    """Fraction of inter-beat intervals that are MISSING at least one beat.

    `fault_rate` compares each interval to a LOCAL median, which is exactly
    what makes it robust to tempo drift — and exactly what makes it blind to a
    SUSTAINED half-time stretch, because a long run of doubled intervals
    becomes its own local median. Measured on 'Womp Portal': 66 of 595
    intervals are exactly 2x the beat period (madmom followed the half-time
    feel through the breakdown) and fault_rate reports 0.0000.

    This is the same class of blindness R3 documented for octave errors at the
    SONG level, one level down: regularity does not imply completeness, so it
    gets its own term in the confidence.
    """
    p = dominant_period(beats)
    if p <= 0 or len(beats) < 4:
        return 1.0
    ibi = np.diff(beats)
    return float(np.mean(ibi / p > 1.5))


def _agreement(a: np.ndarray, b: np.ndarray, tol: float = BEAT_MATCH_S) -> float:
    """Fraction of `a` beats that have a `b` beat within `tol`."""
    if not len(a) or not len(b):
        return 0.0
    idx = np.searchsorted(b, a)
    lo = b[np.clip(idx - 1, 0, len(b) - 1)]
    hi = b[np.clip(idx, 0, len(b) - 1)]
    d = np.minimum(np.abs(a - lo), np.abs(a - hi))
    return float(np.mean(d <= tol))


# ── octave reconciliation ─────────────────────────────────────────────
def _kick_envelope(session: paths.Session) -> tuple[np.ndarray, float]:
    """The cached drum-stem kick salience curve (teacher_flux.npz), 86.13 Hz.

    This is free evidence — demucs already ran, and the curve is derived from
    the isolated drum stem rather than the mix, so it is a real kick signal.
    """
    p = session.path("teacher_flux.npz")
    if not p.exists():
        return np.zeros(0, np.float32), FR_LABEL
    try:
        with np.load(p) as z:
            if "kick" not in z.files:
                return np.zeros(0, np.float32), FR_LABEL
            return np.asarray(z["kick"], dtype=np.float32), FR_LABEL
    except (OSError, ValueError):
        return np.zeros(0, np.float32), FR_LABEL


def pulse_support(env: np.ndarray, fr: float, period: float,
                  nharm: int = 4) -> float:
    """Comb CONTRAST of the kick envelope at a candidate beat period.

    Autocorrelation energy at {p, 2p, ... nharm*p} minus the energy at the
    interleaved half-lags {p/2, 3p/2, ...}. The contrast (not the raw peak) is
    what carries octave information: for a four-on-the-floor track the true
    period scores high because the half-beat lags are empty, while the
    half-time candidate scores ~0 because its "off" lags land on real kicks.

    HONEST LIMIT: for a half-time drum pattern (dubstep kick on 1 and 3) the
    argument runs the other way and this term supports the half-time reading.
    It is therefore weighted as SUPPORTING evidence under a tempo prior, never
    as the decider — and both grids are kept on disk so the call is auditable.
    """
    n = len(env)
    if n < int(8 * fr) or period <= 0:
        return 0.0
    x = env.astype(np.float64)
    x = x - x.mean()
    if not np.any(x):
        return 0.0
    nfft = 1 << int(math.ceil(math.log2(2 * n)))
    F = np.fft.rfft(x, nfft)
    ac = np.fft.irfft(F * np.conj(F), nfft)[:n]
    if ac[0] <= 0:
        return 0.0
    ac = ac / ac[0]

    def at(lag_s: float) -> float:
        i = lag_s * fr
        i0 = int(i)
        if i0 < 1 or i0 + 1 >= n:
            return 0.0
        f = i - i0
        return float(ac[i0] * (1 - f) + ac[i0 + 1] * f)

    on = [at(k * period) for k in range(1, nharm + 1)]
    off = [at((k - 0.5) * period) for k in range(1, nharm + 1)]
    on = [v for v in on if v != 0.0]
    off = [v for v in off if v != 0.0]
    if not on or not off:
        return 0.0
    return float(np.mean(on) - np.mean(off))


def _prior(bpm: float) -> float:
    """Log-normal tempo prior. Dance music clusters around 130; this is what
    actually breaks an octave tie, and it is deliberately explicit rather than
    hidden inside a tracker's min/max bpm."""
    if bpm <= 0:
        return 0.0
    z = math.log2(bpm / BPM_PRIOR_CENTER) / BPM_PRIOR_SIGMA
    return math.exp(-0.5 * z * z)


def reconcile_octave(bpm_cached: float, bpm_dbn: float,
                     kick_env: np.ndarray, fr: float = FR_LABEL) -> dict:
    """Decide which tracker's tempo octave to believe.

    Returns {source, bpm, octave_ratio, disputed, bpm_octave_confidence,
             score_cached, score_dbn, support_cached, support_dbn}.
    `source` is 'dbn', 'cached' or 'agree'.
    """
    out = dict(bpm_cached=round(bpm_cached, 3), bpm_dbn=round(bpm_dbn, 3),
               octave_ratio=0.0, disputed=False, source="cached",
               bpm=bpm_cached, bpm_octave_confidence=0.3,
               score_cached=0.0, score_dbn=0.0,
               support_cached=0.0, support_dbn=0.0)
    if bpm_cached <= 0 and bpm_dbn <= 0:
        return out
    if bpm_dbn <= 0:                       # no referee — cached is all we have
        out["source"] = "cached"
        out["bpm"] = bpm_cached
        out["bpm_octave_confidence"] = 0.5 if _in_window(bpm_cached) else 0.25
        return out
    if bpm_cached <= 0:
        out.update(source="dbn", bpm=bpm_dbn,
                   bpm_octave_confidence=0.7 if _in_window(bpm_dbn) else 0.4)
        return out

    ratio = bpm_dbn / bpm_cached
    out["octave_ratio"] = round(ratio, 4)
    if abs(ratio - 1.0) <= OCTAVE_TOL:     # the trackers agree outright
        out.update(source="agree", bpm=0.5 * (bpm_cached + bpm_dbn),
                   bpm_octave_confidence=0.95 if _in_window(bpm_dbn) else 0.7)
        return out

    sup_c = pulse_support(kick_env, fr, 60.0 / bpm_cached) if bpm_cached > 0 else 0.0
    sup_d = pulse_support(kick_env, fr, 60.0 / bpm_dbn) if bpm_dbn > 0 else 0.0
    out["support_cached"], out["support_dbn"] = round(sup_c, 4), round(sup_d, 4)

    # Prior dominates (weight 1.0); kick-comb contrast supports (0.35); the
    # referee gets a small edge because it is the model with a tempo/phase
    # state and the cached grid demonstrably has none.
    s_c = _prior(bpm_cached) + 0.35 * max(sup_c, 0.0)
    s_d = _prior(bpm_dbn) + 0.35 * max(sup_d, 0.0) + 0.10
    out["score_cached"], out["score_dbn"] = round(s_c, 4), round(s_d, 4)

    octave = (abs(ratio - 2.0) <= 2 * OCTAVE_TOL or
              abs(ratio - 0.5) <= OCTAVE_TOL)
    out["disputed"] = True
    win_dbn = s_d >= s_c
    out["source"] = "dbn" if win_dbn else "cached"
    out["bpm"] = bpm_dbn if win_dbn else bpm_cached
    margin = abs(s_d - s_c) / max(s_d, s_c, 1e-6)
    if octave:
        # A clean 2x dispute with a clear winner is a CONFIDENT fix, not a
        # doubt: this is the 45-song half-time cluster R3 measured.
        conf = 0.55 + 0.40 * min(margin / 0.35, 1.0)
    else:
        # Wholesale disagreement (e.g. 90.7 vs 146.3) — the two trackers are
        # not even describing the same pulse. Trust nothing much.
        conf = 0.30 + 0.25 * min(margin / 0.35, 1.0)
    if not _in_window(out["bpm"]):
        conf *= 0.7
    out["bpm_octave_confidence"] = round(float(np.clip(conf, 0.0, 1.0)), 3)
    return out


def _in_window(bpm: float) -> bool:
    return BPM_WINDOW[0] <= bpm <= BPM_WINDOW[1]


# ── madmom sidecar runner ─────────────────────────────────────────────
class SidecarUnavailable(RuntimeError):
    pass


def sidecar_ok() -> tuple[bool, str]:
    py = paths.madmom_python()
    if not py.exists():
        return False, (f"madmom sidecar missing at {py} — run "
                       f"python scripts/setup_madmom_sidecar.py")
    return True, str(py)


def run_madmom(audio_paths: list[Path], workers: int = MADMOM_WORKERS,
               progress=print) -> dict:
    """Beat-track a list of WAVs in the sidecar venv. Returns {path: result}.

    Jobs are dealt round-robin to `workers` processes and each process handles
    its whole slice in one interpreter: madmom's model construction is several
    seconds and must be amortised, not paid per song. RAM-aware by caller —
    madmom is ~0.5 GB/process, so the default of 3 leaves headroom.
    """
    ok, py = sidecar_ok()
    if not ok:
        raise SidecarUnavailable(py)
    audio_paths = [Path(p) for p in audio_paths]
    if not audio_paths:
        return {}
    workers = max(1, min(int(workers), len(audio_paths)))
    tmp = Path(tempfile.mkdtemp(prefix="songbrain_mm_"))
    worker_py = Path(__file__).resolve().parent / "madmom_worker.py"
    try:
        slices: list[list[dict]] = [[] for _ in range(workers)]
        outs: dict[str, Path] = {}
        for i, a in enumerate(audio_paths):
            out = tmp / f"res_{i:05d}.json"
            outs[paths.norm(a)] = out
            slices[i % workers].append({"audio": str(a), "out": str(out)})
        procs = []
        for w, jobs in enumerate(slices):
            if not jobs:
                continue
            jf = tmp / f"jobs_{w}.json"
            jf.write_text(json.dumps(jobs), encoding="utf-8")
            procs.append(subprocess.Popen(
                [str(py), str(worker_py), str(jf)],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace"))
        for p in procs:
            for line in p.stdout:
                line = line.rstrip()
                if line:
                    progress(f"    [mm] {line}")
            p.wait()
        results = {}
        for key, out in outs.items():
            if out.exists():
                results[key] = paths.read_json(out) or {
                    "ok": False, "error": "unreadable result"}
            else:
                results[key] = {"ok": False, "error": "no result written"}
        return results
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _grid_from_madmom(res: dict) -> tuple[np.ndarray, np.ndarray]:
    """(beats, downbeats) in seconds from a worker result."""
    arr = np.asarray(res.get("beats") or [], dtype=float)
    if arr.ndim != 2 or arr.shape[0] == 0:
        return np.zeros(0, float), np.zeros(0, float)
    beats = arr[:, 0]
    downbeats = arr[arr[:, 1] == 1, 0]
    return beats, downbeats


# ── per-session regrid ────────────────────────────────────────────────
def needs_regrid(session: paths.Session, force: bool = False) -> bool:
    """Incremental key: the audio's content hash. Re-runs only when the audio
    actually changed (or the keys were never written)."""
    if force:
        return True
    meta = session.meta
    if not meta.get("beats_dbn"):
        return True
    gm = meta.get("grid_meta") or {}
    if gm.get("schema_version") != paths.SCHEMA_VERSION:
        return True
    try:
        return gm.get("audio_key") != paths.content_key(session.path("audio.wav"))
    except OSError:
        return True


def apply_result(session: paths.Session, res: Optional[dict]) -> dict:
    """Fold one madmom result into a session, non-destructively.

    Writes NEW keys only (beats_dbn/downbeats_dbn/grid_confidence/
    bpm_octave_confidence/grid_meta). `beats`, `downbeats`, `labels` and every
    other existing key are left exactly as they were, so the old grid stays
    available for A/B (R3: do not destroy the grid you are second-guessing).
    """
    meta = session.meta
    beats_c, _ = cached_grid(meta)
    kick, fr = _kick_envelope(session)
    beats_d = np.zeros(0, float)
    downs_d = np.zeros(0, float)
    err = None
    if res is None:
        err = "not run"
    elif not res.get("ok"):
        err = str(res.get("error") or "unknown madmom failure")
    else:
        beats_d, downs_d = _grid_from_madmom(res)
        if len(beats_d) < 8:
            err = f"madmom returned {len(beats_d)} beats"

    bpm_c, bpm_d = bpm_of(beats_c), bpm_of(beats_d)
    rec = reconcile_octave(bpm_c, bpm_d, kick, fr)

    fault_c = fault_rate(beats_c)
    fault_d = fault_rate(beats_d) if len(beats_d) else 1.0
    gap_c = gap_rate(beats_c)
    gap_d = gap_rate(beats_d) if len(beats_d) else 1.0
    use_dbn = rec["source"] in ("dbn", "agree") and len(beats_d) >= 8
    fault = fault_d if use_dbn else fault_c
    gap = gap_d if use_dbn else gap_c
    # Three independent things can be wrong with a grid, so three terms:
    # regularity (dropped/inserted beats), completeness (sustained half-time
    # stretches) and corroboration (do two trackers agree).
    reg_conf = float(np.clip(1.0 - fault / max(FAULT_SCALE, 1e-6), 0.0, 1.0))
    gap_conf = float(np.clip(1.0 - gap / max(GAP_SCALE, 1e-6), 0.0, 1.0))
    agree = _agreement(beats_d, beats_c) if len(beats_d) and len(beats_c) else 0.0
    grid_conf = float(np.clip(reg_conf * gap_conf
                              * (0.75 + 0.25 * min(agree * 2.0, 1.0)), 0.0, 1.0))
    if err:
        grid_conf = float(np.clip(reg_conf * gap_conf * 0.75, 0.0, 1.0))

    gm = {
        "schema_version": paths.SCHEMA_VERSION,
        "computed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "madmom": (res or {}).get("madmom", ""),
        "fps": (res or {}).get("fps", 0),
        "secs": (res or {}).get("secs", 0.0),
        "error": err,
        "n_beats_cached": int(len(beats_c)), "n_beats_dbn": int(len(beats_d)),
        "fault_rate_cached": round(fault_c, 4),
        "fault_rate_dbn": round(fault_d, 4),
        "gap_rate_cached": round(gap_c, 4),
        "gap_rate_dbn": round(gap_d, 4),
        "beat_agreement": round(agree, 4),
        "chosen": "dbn" if use_dbn else "cached",
        "kick_evidence": bool(len(kick) > 0),
    }
    gm.update(rec)
    try:
        gm["audio_key"] = paths.content_key(session.path("audio.wav"))
    except OSError:
        gm["audio_key"] = ""

    if len(beats_d):
        meta["beats_dbn"] = [int(v) for v in paths.time_to_frames(beats_d)]
        meta["downbeats_dbn"] = [int(v) for v in paths.time_to_frames(downs_d)]
    meta["grid_confidence"] = round(grid_conf, 3)
    meta["bpm_octave_confidence"] = rec["bpm_octave_confidence"]
    meta["grid_meta"] = gm
    session.save_meta()
    return gm


def regrid(sessions: Optional[list] = None, workers: int = MADMOM_WORKERS,
           force: bool = False, limit: int = 0, progress=print) -> dict:
    """Regrid every session that needs it. Idempotent + incremental."""
    sessions = list(sessions if sessions is not None else paths.iter_sessions())
    todo = [s for s in sessions if needs_regrid(s, force)]
    if limit:
        todo = todo[:limit]
    progress(f"regrid: {len(todo)} of {len(sessions)} session(s) need madmom")
    if not todo:
        return {"n": 0, "ok": 0, "failed": 0, "disputed": 0}
    ok, failed, disputed = 0, 0, 0
    t0 = time.time()
    audio = [s.path("audio.wav") for s in todo]
    results = run_madmom(audio, workers=workers, progress=progress)
    for s in todo:
        res = results.get(paths.norm(s.path("audio.wav")))
        gm = apply_result(s, res)
        if gm.get("error"):
            failed += 1
            paths.log_line("songbrain_regrid",
                           f"FAIL {s.sid} {s.name}: {gm['error']}")
            progress(f"  FAIL {s.name}: {gm['error']}")
        else:
            ok += 1
            if gm.get("disputed"):
                disputed += 1
            progress(f"  ok   {s.name[:46]:<46} "
                     f"cached {gm['bpm_cached']:6.1f} dbn {gm['bpm_dbn']:6.1f} "
                     f"-> {gm['chosen']:<6} {gm['bpm']:6.1f} "
                     f"gconf {s.meta['grid_confidence']:.2f} "
                     f"oconf {gm['bpm_octave_confidence']:.2f}")
    dt = time.time() - t0
    progress(f"regrid done: {ok} ok, {failed} failed, {disputed} octave-disputed "
             f"in {dt:.0f}s")
    return {"n": len(todo), "ok": ok, "failed": failed, "disputed": disputed,
            "secs": round(dt, 1)}


# ── the grid analyze.py and plan.py consume ───────────────────────────
def best_grid(session: paths.Session) -> dict:
    """The grid to build the show on, plus its provenance and confidences.

    Falls back cleanly: dbn when it exists and won reconciliation, else the
    cached beat_this grid, else nothing (analyze.py then declines the song
    rather than inventing a tempo).
    """
    meta = session.meta
    beats_c, downs_c = cached_grid(meta)
    beats_d, downs_d = dbn_grid(meta)
    gm = meta.get("grid_meta") or {}
    chosen = gm.get("chosen") or ("dbn" if len(beats_d) >= 8 else "cached")
    if chosen == "dbn" and len(beats_d) >= 8:
        beats, downs, src = beats_d, downs_d, "madmom_dbn"
    else:
        beats, downs, src = beats_c, downs_c, "beat_this_cached"
    if len(downs) < 2 and len(beats) >= 4:
        downs = beats[::4]                 # no downbeat track: assume 4/4 from 1
    return dict(
        beats=beats, downbeats=downs, source=src,
        bpm=bpm_of(beats),
        fault_rate=fault_rate(beats) if len(beats) else 1.0,
        gap_rate=gap_rate(beats) if len(beats) else 1.0,
        grid_confidence=float(meta.get("grid_confidence",
                                       1.0 - min(fault_rate(beats) / FAULT_SCALE, 1.0))
                              if len(beats) else 0.0),
        bpm_octave_confidence=float(meta.get("bpm_octave_confidence", 0.3)),
        octave_ratio=float(gm.get("octave_ratio", 0.0)),
        disputed=bool(gm.get("disputed", False)),
    )


def bpm_curve(beats: np.ndarray, win: int = 16, step: int = 4) -> tuple[list, list]:
    """Local tempo over the song (seconds, bpm).

    Each interval is first divided by how many beats it actually spans, so a
    stretch where the tracker dropped every other beat reports the song's real
    tempo instead of half of it. Without this, 'Womp Portal' published a tempo
    curve swinging 69.8..143.6 with sd 19.9 and a `variable: true` flag on a
    track whose tempo never moves — the sd was measuring grid gaps, not music.
    """
    if len(beats) < win + 2:
        b = bpm_of(beats)
        return ([round(float(beats[0]), 2)] if len(beats) else [0.0],
                [round(b, 2)])
    from scipy.ndimage import median_filter
    ibi = np.diff(beats)
    p0 = dominant_period(beats)
    if p0 > 0:
        mult = np.clip(np.rint(ibi / p0), 1.0, 4.0)
        ibi = ibi / mult
    loc = median_filter(ibi, size=min(17, len(ibi)), mode="nearest")
    ts, vs = [], []
    for i in range(0, len(loc) - win, step):
        ts.append(round(float(beats[i]), 2))
        vs.append(round(float(60.0 / max(np.median(loc[i:i + win]), 1e-6)), 2))
    if not ts:
        ts, vs = [round(float(beats[0]), 2)], [round(bpm_of(beats), 2)]
    return ts, vs


# ── CLI ───────────────────────────────────────────────────────────────
def _report(sessions) -> None:
    rows = []
    for s in sessions:
        g = best_grid(s)
        rows.append((s.name[:44], g["bpm"], g["source"], g["fault_rate"],
                     g["grid_confidence"], g["bpm_octave_confidence"],
                     g["disputed"]))
    if not rows:
        print("no sessions")
        return
    f = np.array([r[3] for r in rows])
    o = np.array([r[5] for r in rows])
    print(f"{len(rows)} session(s)")
    print(f"  fault rate      median {np.median(f):.4f}  p90 {np.percentile(f, 90):.4f}")
    print(f"  octave conf     median {np.median(o):.3f}  "
          f"below 0.6: {int((o < 0.6).sum())}")
    print(f"  regridded (dbn) {sum(1 for r in rows if r[2] == 'madmom_dbn')}")
    print(f"  octave-disputed {sum(1 for r in rows if r[6])}")
    print(f"  {'track':<44} {'bpm':>7} {'src':<16} {'fault':>7} {'gconf':>6} {'oconf':>6}")
    for r in sorted(rows, key=lambda r: r[5])[:15]:
        print(f"  {r[0]:<44} {r[1]:7.1f} {r[2]:<16} {r[3]:7.3f} {r[4]:6.2f} {r[5]:6.2f}")


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="beat-grid truth layer (madmom referee)")
    ap.add_argument("--workers", type=int, default=MADMOM_WORKERS)
    ap.add_argument("--limit", type=int, default=0, help="only N sessions")
    ap.add_argument("--force", action="store_true", help="regrid even if cached")
    ap.add_argument("--match", default="", help="only sessions whose name contains this")
    ap.add_argument("--report", action="store_true", help="audit only, run no madmom")
    args = ap.parse_args(argv)

    sessions = list(paths.iter_sessions())
    if args.match:
        m = args.match.lower()
        sessions = [s for s in sessions if m in s.name.lower()]
    if args.report:
        _report(sessions)
        return 0
    ok, msg = sidecar_ok()
    if not ok:
        print("ERROR:", msg)
        return 1
    print(f"sidecar: {msg}")
    regrid(sessions, workers=args.workers, force=args.force, limit=args.limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
