"""
songbrain.analyze — per-song offline study.

Writes two artifacts beside the audio that produced them:

    training_data/<session>/songbrain.json        structure / drops / vibe / palette
    training_data/<session>/songbrain_curves.npz  float16 energy + band curves

Pure function of (audio, grid). Idempotent and incremental keyed on
`source_file` + the audio content hash + the grid that was current when it ran,
so re-running the whole library after a regrid is the NORMAL operation, not a
patch — it costs ~1.5 s/song on cached grids (R3 measured 147x realtime on 8
workers).

Three things in here are load-bearing and were measured, not guessed:

1. THE DROP IS THE BASS SLAM, evaluated in dB with a FLOOR. The v1 detector
   worked in raw energy ratios and a silent intro produced riser=5.7e14 and a
   false drop at 5.57 s. Flooring at P95 x 1e-4 (-40 dB below the track's own
   loud level) fixed it. Yield on R3's 40-song sample: 121 drops, 72% high
   confidence, and a jazz control track correctly demoted to low.
2. THE TIER RULE is `high = slam >= 8 dB AND (riser >= 1.5 dB OR starve >= 4 dB)`.
   Build evidence is what separates an arranged drop from any loud entry — the
   jazz climax scores on slam alone with riser -0.1 dB.
3. NO MID/SIDE VOCAL PROXY. It was validated against real demucs vocals stems
   and it does not work (AUC 0.839 / 0.706 / 0.389; at or below the trivial
   always-positive baseline on 2 of 3 tracks). The vocal curve is emitted ONLY
   when a real vocals stem exists; otherwise the field is absent and every
   consumer treats vocal evidence as unknown. Shipping the proxy would put a
   number that means nothing into the show.

Seconds in this file are for humans and for the offline jobs. The Director must
resolve cues through the live-locked grid — every drop and segment therefore
also carries a BEAT and BAR index, because DJ playback warps time by +-8%.

CLI:
    python -m songbrain.analyze --limit 3 --workers 4
    python -m songbrain.analyze --match innerbloom --force --print
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Optional

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from songbrain import paths, grids
else:
    from . import paths, grids

# ── analysis rate: 22.05 kHz / hop 512 = 43.07 Hz ────────────────────
# Stamp of the ANALYSIS CODE, distinct from the artifact schema version.
# The incremental key is (audio content, grid, analyzer) — data alone is not
# enough, because a change in here also invalidates every stored artifact. BUMP
# THIS whenever the output shape or any measured constant changes; forgetting
# leaves stale artifacts that validate against an older schema and silently
# feed the Director yesterday's answer.
ANALYZER_VERSION = 2

SR = int(paths.cv("SONGBRAIN_ANALYSIS_SR", 22050))
HOP = int(paths.cv("SONGBRAIN_ANALYSIS_HOP", 512))
NFFT = 2048
FPS = SR / HOP

# ── band edges (Hz) ──────────────────────────────────────────────────
B_SUB = (20.0, 60.0)
B_LOW = (20.0, 120.0)
B_LMID = (120.0, 500.0)
B_MID = (500.0, 2000.0)
B_HIGH = (4000.0, 11000.0)

# ── drop detector, R3-calibrated (config may override, defaults measured) ──
DROP_MIN_SLAM_DB = float(paths.cv("SONGBRAIN_DROP_MIN_SLAM_DB", 4.0))
DROP_MIN_SCORE = float(paths.cv("SONGBRAIN_DROP_MIN_SCORE", 0.60))
DROP_MIN_GAP_S = float(paths.cv("SONGBRAIN_DROP_MIN_GAP_S", 16.0))
DROP_HIGH_SLAM_DB = float(paths.cv("SONGBRAIN_DROP_HIGH_SLAM_DB", 8.0))
DROP_RISER_DB = float(paths.cv("SONGBRAIN_DROP_RISER_DB", 1.5))
DROP_STARVE_DB = float(paths.cv("SONGBRAIN_DROP_STARVE_DB", 4.0))
DROP_MED_SLAM_DB = float(paths.cv("SONGBRAIN_DROP_MED_SLAM_DB", 12.0))
SEG_SECONDS = float(paths.cv("SONGBRAIN_SEG_SECONDS", 20.0))
SEG_MIN, SEG_MAX = 4, int(paths.cv("SONGBRAIN_SEG_MAX", 18))

# ── the Director's own vocabulary (show/director.py) ─────────────────
# Rich label -> (section published in ShowFrame, the Look it wants).
DIRECTOR_VOCAB = {
    "intro":      ("steady", "groove"),
    "verse":      ("steady", "groove"),
    "verse_high": ("steady", "peak"),
    "chorus":     ("steady", "peak"),
    "build":      ("build",  "lift"),
    "drop":       ("steady", "peak"),      # the hit itself is the drop envelope
    "breakdown":  ("breakdown", "deep"),
    "outro":      ("steady", "groove"),
}
RICH_LABELS = tuple(DIRECTOR_VOCAB)

# ── palette families by profile, as NAMES (show/palettes.py keys) ────
# R4 rank 5 adds candy/aurora/ember/toxic/voltage; they are listed here so the
# families are already right when S5 lands them, and filtered against what the
# palette module actually defines so a not-yet-added name can never ship.
PALETTE_FAMILY = {
    "party_pop":     ("dusk", "ultra", "ocean", "candy"),
    "house_melodic": ("dusk", "ocean", "aurora", "ember"),
    "dnb":           ("ocean", "ultra", "mono"),
    "dubstep_bass":  ("bloodmoon", "mono", "toxic", "voltage"),
    "big_room":      ("ultra", "bloodmoon", "ocean"),
    "tech_house":    ("mono", "ocean", "jungle"),
    "default":       ("dusk", "ocean", "ultra"),
}


def available_palettes() -> list[str]:
    """Palette names the room can actually resolve today."""
    try:
        from show import palettes as _p
        return list(_p.PALETTE_ORDER)
    except Exception:                                   # noqa: BLE001
        return ["dusk", "ocean", "bloodmoon", "ultra", "mono", "jungle"]


def family_for(profile: str) -> list[str]:
    avail = available_palettes()
    fam = [p for p in PALETTE_FAMILY.get(profile, PALETTE_FAMILY["default"])
           if p in avail]
    return fam or [avail[0]]


# ── small helpers ────────────────────────────────────────────────────
def _band(P: np.ndarray, freqs: np.ndarray, lo: float, hi: float) -> np.ndarray:
    m = (freqs >= lo) & (freqs < hi)
    return P[m].sum(axis=0) if m.any() else np.zeros(P.shape[1], np.float32)


def _smooth(x: np.ndarray, sec: float, fps: float = FPS) -> np.ndarray:
    n = max(1, int(sec * fps))
    return np.convolve(x, np.ones(n) / n, mode="same")


def _db(power: np.ndarray) -> np.ndarray:
    """Power -> dB with a hard floor, for storage. Absolute (not normalized),
    so two songs' curves stay comparable."""
    return (10.0 * np.log10(np.maximum(np.asarray(power, np.float64), 1e-12))
            ).astype(np.float32)


def _to_db(x: np.ndarray) -> np.ndarray:
    """dB with a floor tied to the track's OWN loud level.

    Without the floor, silence produces unbounded ratios and a quiet intro
    scores as the biggest riser in the song (the measured v1 bug). -40 dB below
    P95 is quiet enough to be inaudible and loud enough to be finite.
    """
    floor = float(np.percentile(x, 95)) * 1e-4
    return 10.0 * np.log10(np.maximum(x, floor) + 1e-20)


def _win_mean(x: np.ndarray, t: float, a: float, b: float,
              fps: float = FPS) -> float:
    i0 = max(0, int((t + a) * fps))
    i1 = min(len(x), int((t + b) * fps))
    return float(x[i0:i1].mean()) if i1 > i0 else 0.0


def _idx_of(times: np.ndarray, t: float) -> int:
    """Index of the grid line at or before t (beat/bar index of an instant)."""
    if not len(times):
        return -1
    return int(np.clip(np.searchsorted(times, t, side="right") - 1, 0, len(times) - 1))


def _vocal_curve(session: paths.Session, n: int) -> Optional[np.ndarray]:
    """Real vocal-presence curve, or None.

    Only a demucs vocals stem counts. The cheap mid/side centre-channel proxy
    was measured against real stems and lands at or below the trivial
    always-positive baseline (R3) — it is deliberately not implemented here.
    """
    for cand in ("stems/vocals.wav", "vocals.wav"):
        p = session.path(*cand.split("/"))
        if not p.exists():
            continue
        try:
            import soundfile as sf
            import librosa
            y, sr = sf.read(str(p), dtype="float32", always_2d=True)
            y = y.mean(axis=1)
            if sr != SR:
                y = librosa.resample(y, orig_sr=sr, target_sr=SR)
            S = np.abs(librosa.stft(y, n_fft=NFFT, hop_length=HOP)) ** 2
            e = S.sum(axis=0)
            e = _smooth(e, 1.0)
            db = 10 * np.log10(e + 1e-12)
            v = np.clip((db - np.percentile(db, 20)) /
                        max(np.percentile(db, 90) - np.percentile(db, 20), 1e-6),
                        0.0, 1.0)
            return np.interp(np.arange(n), np.linspace(0, n - 1, len(v)), v)
        except Exception:                               # noqa: BLE001
            return None
    return None


# ── the analysis ─────────────────────────────────────────────────────
def analyze_session(session: paths.Session, force: bool = False) -> dict:
    """Analyze one session. Returns the songbrain dict (also written to disk).

    Raises on unrecoverable input problems; the callers log and continue.
    """
    import librosa
    import soundfile as sf

    t_start = time.time()
    audio_path = session.path("audio.wav")
    audio_key = paths.content_key(audio_path)
    grid_stamp = str((session.meta.get("grid_meta") or {}).get("computed_at", ""))

    prev = session.songbrain()
    if (not force and prev
            and prev.get("schema_version") == paths.SCHEMA_VERSION
            and prev.get("analyzer_version") == ANALYZER_VERSION
            and prev.get("audio_key") == audio_key
            and prev.get("grid_stamp") == grid_stamp
            and session.path(paths.CURVES_NPZ).exists()):
        prev["_skipped"] = True
        return prev

    y, sr_native = sf.read(str(audio_path), dtype="float32", always_2d=True)
    y = y.mean(axis=1)
    if sr_native != SR:
        y = librosa.resample(y, orig_sr=sr_native, target_sr=SR)
    dur = len(y) / SR
    if dur < 20.0:
        raise ValueError(f"too short to analyze ({dur:.1f}s)")

    # ── spectra + bands ──────────────────────────────────────────────
    S = np.abs(librosa.stft(y, n_fft=NFFT, hop_length=HOP))
    P = S ** 2
    freqs = librosa.fft_frequencies(sr=SR, n_fft=NFFT)
    n_t = P.shape[1]
    t_ax = librosa.frames_to_time(np.arange(n_t), sr=SR, hop_length=HOP)

    e_sub = _band(P, freqs, *B_SUB)
    e_low = _band(P, freqs, *B_LOW)
    e_lmid = _band(P, freqs, *B_LMID)
    e_mid = _band(P, freqs, *B_MID)
    e_high = _band(P, freqs, *B_HIGH)
    rms = np.sqrt(P.sum(axis=0) / P.shape[0] + 1e-12)
    loud_db = 20 * np.log10(rms + 1e-9)
    onset_env = librosa.onset.onset_strength(S=librosa.power_to_db(P), sr=SR,
                                             hop_length=HOP)
    vocal = _vocal_curve(session, n_t)

    # ── grid (madmom-reconciled when available) ──────────────────────
    g = grids.best_grid(session)
    beats, downbeats = g["beats"], g["downbeats"]
    if len(beats) < 8:
        raise ValueError(f"no usable beat grid ({len(beats)} beats)")
    beats = beats[beats <= dur + 1.0]
    downbeats = downbeats[downbeats <= dur + 1.0]
    curve_t, curve_bpm = grids.bpm_curve(beats)
    bpm_sd = float(np.std(curve_bpm)) if curve_bpm else 0.0
    # `variable` drives whether the live side may trust a single tempo, so it
    # uses a ROBUST spread: an ambiguous rubato intro (Innerbloom's first 80 s
    # tracks at 86-107 against a 123 body) must not be able to brand an
    # otherwise rock-steady track as tempo-variable through sd alone.
    bpm_spread = (float(np.percentile(curve_bpm, 90) - np.percentile(curve_bpm, 10))
                  / max(float(g["bpm"]), 1e-6)) if len(curve_bpm) > 4 else 0.0

    # ── DROPS: the bass slam, in floored dB ──────────────────────────
    low_s = _smooth(e_low, 0.25)
    high_s = _smooth(e_high, 0.25)
    low_db, high_db, rms_db = _to_db(low_s), _to_db(high_s), _to_db(rms ** 2)
    low_loud = float(np.percentile(low_db, 75))     # "the lows are really playing"

    cand = []
    for db_t in downbeats:
        if db_t < 6.0 or db_t > dur - 5.0:
            continue
        pre_low = _win_mean(low_db, db_t, -2.0, -0.1)
        post_low = _win_mean(low_db, db_t, 0.1, 3.0)
        sust_low = _win_mean(low_db, db_t, 0.0, 8.0)
        pre_high = _win_mean(high_db, db_t, -4.0, -0.2)
        base_low = _win_mean(low_db, db_t, -16.0, -8.0)
        base_high = _win_mean(high_db, db_t, -16.0, -8.0)
        pre_rms = _win_mean(rms_db, db_t, -2.0, -0.1)
        post_rms = _win_mean(rms_db, db_t, 0.1, 3.0)

        slam_db = post_low - pre_low          # the slam itself
        riser_db = pre_high - base_high       # highs swelled into it
        starve_db = base_low - pre_low        # lows were pulled out first
        rms_jump = post_rms - pre_rms
        # HARD GATE: after the slam the lows must be genuinely loud and STAY
        # loud. A drop sustains; a one-off hit does not.
        absolute_ok = (post_low >= low_loud - 3.0) and (sust_low >= low_loud - 5.0)
        score = (np.clip(slam_db, 0, 24) / 12.0 * 1.0
                 + np.clip(riser_db, 0, 12) / 12.0 * 0.6
                 + np.clip(starve_db, 0, 18) / 12.0 * 0.5
                 + np.clip(rms_jump, 0, 12) / 12.0 * 0.5)
        cand.append(dict(t=float(db_t), slam_db=float(slam_db),
                         riser_db=float(riser_db), starve_db=float(starve_db),
                         rms_jump_db=float(rms_jump),
                         sustain_db=float(sust_low - pre_low),
                         post_low_db=float(post_low - low_loud),
                         ok=bool(absolute_ok), score=float(score)))

    cand.sort(key=lambda c: -c["score"])
    drops, used = [], []
    for c in cand:
        if not c["ok"] or c["score"] < DROP_MIN_SCORE or c["slam_db"] < DROP_MIN_SLAM_DB:
            continue
        if any(abs(c["t"] - u) < DROP_MIN_GAP_S for u in used):
            continue
        used.append(c["t"])
        drops.append(c)
    drops.sort(key=lambda c: c["t"])

    for d in drops:
        i0 = max(0, int((d["t"] - 8.0) * FPS))
        i1 = int(d["t"] * FPS)
        d["crest_t"] = (float(t_ax[i0 + int(np.argmax(high_s[i0:i1]))])
                        if i1 > i0 else d["t"])
        d["lead_s"] = round(d["t"] - d["crest_t"], 2)
        build_ev = (d["riser_db"] >= DROP_RISER_DB or d["starve_db"] >= DROP_STARVE_DB)
        d["confidence"] = ("high" if (d["slam_db"] >= DROP_HIGH_SLAM_DB and build_ev)
                           else "medium" if (build_ev or d["slam_db"] >= DROP_MED_SLAM_DB)
                           else "low")
        d["beat"] = _idx_of(beats, d["t"])
        d["bar"] = _idx_of(downbeats, d["t"])
        d["crest_beat"] = _idx_of(beats, d["crest_t"])
        d["label_frame"] = int(paths.time_to_frames(d["t"]))
        d.pop("ok", None)

    # ── structure segmentation, snapped to downbeats ─────────────────
    mfcc = librosa.feature.mfcc(S=librosa.power_to_db(P), n_mfcc=20)
    chroma = librosa.feature.chroma_stft(S=S, sr=SR)
    beat_frames = np.clip(librosa.time_to_frames(beats, sr=SR, hop_length=HOP),
                          0, n_t - 1)
    Msync = librosa.util.sync(mfcc, beat_frames, aggregate=np.mean)
    Csync = librosa.util.sync(chroma, beat_frames, aggregate=np.median)
    Esync = librosa.util.sync(np.vstack([np.log1p(e_low), np.log1p(e_high),
                                         np.log1p(rms)]), beat_frames,
                              aggregate=np.mean)
    F = np.vstack([librosa.util.normalize(Msync, axis=0),
                   librosa.util.normalize(Csync, axis=0),
                   librosa.util.normalize(Esync, axis=0) * 2.0])
    # R3 flagged the fixed dur/25 rule as mis-segmenting long tracks; the cap is
    # raised to 18 so a 10-minute RUFUS track still gets a section per ~30 s.
    n_seg = int(np.clip(round(dur / SEG_SECONDS), SEG_MIN, SEG_MAX))
    n_seg = min(n_seg, max(2, F.shape[1] - 1))
    bidx = librosa.segment.agglomerative(F, n_seg)
    bounds = np.unique(np.concatenate([[0], bidx, [len(beats) - 1]]))
    seg_times = beats[np.clip(bounds, 0, len(beats) - 1)]
    if len(downbeats):
        seg_times = np.array([downbeats[int(np.argmin(np.abs(downbeats - t)))]
                              for t in seg_times])
    seg_times = np.unique(np.concatenate([[0.0], seg_times, [dur]]))

    p90_rms = float(np.percentile(rms, 90))
    p90_low = float(np.percentile(low_s, 90))
    p90_high = float(np.percentile(high_s, 90))
    segs = []
    for i in range(len(seg_times) - 1):
        a, b = float(seg_times[i]), float(seg_times[i + 1])
        if b - a < 4.0:
            continue
        ia, ib = int(a * FPS), min(n_t, int(b * FPS))
        if ib <= ia + 1:
            continue
        sl = slice(ia, ib)
        seg = dict(
            start=round(a, 2), end=round(b, 2),
            start_beat=_idx_of(beats, a), end_beat=_idx_of(beats, b),
            start_bar=_idx_of(downbeats, a),
            rms=float(rms[sl].mean() / (p90_rms + 1e-12)),
            low=float(low_s[sl].mean() / (p90_low + 1e-12)),
            high=float(high_s[sl].mean() / (p90_high + 1e-12)),
            onset=float(onset_env[sl].mean() / (onset_env.mean() + 1e-12)),
            low_slope=float(np.polyfit(np.arange(ib - ia),
                                       np.log1p(low_s[sl]), 1)[0] * FPS),
            high_slope=float(np.polyfit(np.arange(ib - ia),
                                        np.log1p(high_s[sl]), 1)[0] * FPS),
        )
        if vocal is not None:
            seg["vocal"] = float(vocal[sl].mean())
        segs.append(seg)

    drop_ts = [d["t"] for d in drops]
    for i, s in enumerate(segs):
        first, last = i == 0, i == len(segs) - 1
        has_drop = any(s["start"] - 1.0 <= t < s["end"] for t in drop_ts)
        pre_drop = any(s["end"] - 2.0 <= t <= s["end"] + 3.0 for t in drop_ts)
        voc = s.get("vocal")
        if has_drop and s["low"] > 0.55:
            lab = "drop"
        elif pre_drop and s["high_slope"] > 0 and s["low"] < 0.75:
            lab = "build"
        elif first and s["rms"] < 0.75:
            lab = "intro"
        elif last and s["rms"] < 0.85:
            lab = "outro"
        elif s["rms"] < 0.55 and s["low"] < 0.5:
            lab = "breakdown"
        elif voc is not None and voc > 0.45 and s["rms"] > 0.7:
            lab = "chorus"
        elif s["rms"] > 0.75:
            lab = "verse_high"
        else:
            lab = "verse"
        s["label"] = lab
        s["section"], s["look"] = DIRECTOR_VOCAB[lab]

    # ── vibe features (vibe.py turns these into a profile) ───────────
    cent = float(librosa.feature.spectral_centroid(S=S, sr=SR).mean())
    roll = float(librosa.feature.spectral_rolloff(S=S, sr=SR,
                                                  roll_percent=0.85).mean())
    flat = librosa.feature.spectral_flatness(S=S)[0]
    contrast = librosa.feature.spectral_contrast(S=S, sr=SR).mean(axis=1)
    total = float(P.sum(axis=0).mean() + 1e-12)
    feats = {
        "bpm": round(float(g["bpm"]), 2),
        "centroid_hz": round(cent, 1),
        "rolloff_hz": round(roll, 1),
        "flatness": round(float(flat.mean()), 6),
        "bass_ratio": round(float(e_low.mean() / total), 5),
        "sub_ratio": round(float(e_sub.mean() / total), 5),
        "hi_ratio": round(float(e_high.mean() / total), 5),
        "mid_ratio": round(float(e_mid.mean() / total), 5),
        "lmid_ratio": round(float(e_lmid.mean() / total), 5),
        "dynamics_db": round(float(np.percentile(loud_db, 95)
                                   - np.percentile(loud_db, 20)), 2),
        "onset_rate": round(float((onset_env > np.percentile(onset_env, 80)).mean()
                                  * FPS), 3),
        "drop_rate_per_min": round(len(drops) / max(dur / 60.0, 1e-6), 3),
    }
    for i, v in enumerate(mfcc.mean(axis=1)[:13]):
        feats[f"mfcc_{i}"] = round(float(v), 4)
    for i, v in enumerate(contrast[:7]):
        feats[f"contrast_{i}"] = round(float(v), 4)
    feats["vocal_frac"] = (round(float((vocal > 0.35).mean()), 4)
                           if vocal is not None else None)

    # ── curves npz (float16, ~43 Hz) ─────────────────────────────────
    # Band energies are POWER SUMS reaching ~1e8, which overflow float16
    # (max 65504) straight to inf. Every energy curve is therefore stored in
    # dB, which is both in range and the domain every consumer actually wants
    # — and it sidesteps the normalization trap R3 flagged, where min-max
    # scaling let one spike crush a whole curve.
    curves = {
        "rms": _db(rms ** 2), "sub": _db(e_sub), "low": _db(e_low),
        "lmid": _db(e_lmid), "mid": _db(e_mid), "high": _db(e_high),
        "onset": onset_env.astype(np.float32),
    }
    units = {k: "dB" for k in ("rms", "sub", "low", "lmid", "mid", "high")}
    units["onset"] = "linear"
    if vocal is not None:
        curves["vocal"] = vocal.astype(np.float32)
        units["vocal"] = "unit"
    npz_path = session.path(paths.CURVES_NPZ)
    tmp_npz = Path(str(npz_path) + ".tmp.npz")
    np.savez_compressed(
        tmp_npz, fps=np.float32(FPS),
        **{k: np.asarray(v, dtype=np.float16) for k, v in curves.items()})
    os.replace(tmp_npz, npz_path)
    if not np.all([np.isfinite(np.asarray(v, np.float16)).all()
                   for v in curves.values()]):
        raise ValueError("curve overflowed float16 — check the dB encoding")

    profile = (prev or {}).get("vibe", {}).get("profile") or "default"
    fam = family_for(profile)
    primary = fam[0]
    secondary = fam[1] if len(fam) > 1 else fam[0]
    for s in segs:
        s["palette"] = (secondary if s["label"] in ("intro", "breakdown", "outro")
                        else primary)

    out = {
        "schema_version": paths.SCHEMA_VERSION,
        "analyzer_version": ANALYZER_VERSION,
        "session_id": session.sid,
        "name": session.name,
        "source_file": session.source_file,
        "audio_key": audio_key,
        "grid_stamp": grid_stamp,
        "song_key": _song_key(session),
        "duration_s": round(dur, 2),
        "analyzed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "grid": {
            "source": g["source"],
            "n_beats": int(len(beats)), "n_downbeats": int(len(downbeats)),
            "beats_per_bar": 4,
            "fault_rate": round(float(g["fault_rate"]), 4),
            "gap_rate": round(float(g["gap_rate"]), 4),
            "grid_confidence": round(float(g["grid_confidence"]), 3),
            "bpm_octave_confidence": round(float(g["bpm_octave_confidence"]), 3),
            "octave_ratio": round(float(g["octave_ratio"]), 4),
            "disputed": bool(g["disputed"]),
            "beat_reliable": bool(g["grid_confidence"] >= 0.4),
        },
        "bpm": {
            "global": round(float(g["bpm"]), 2),
            "sd": round(bpm_sd, 3),
            "spread": round(bpm_spread, 4),
            "variable": bool(bpm_spread > 0.06),
            "curve_t": curve_t, "curve_bpm": curve_bpm,
        },
        "curves": {
            "file": paths.CURVES_NPZ, "fps": round(FPS, 4),
            "keys": sorted(curves), "units": units, "dtype": "float16",
            "n": int(n_t),
        },
        "segments": [_round(s) for s in segs],
        "drops": [_round(d) for d in drops],
        "vibe": {
            "profile": profile,
            "source": (prev or {}).get("vibe", {}).get("source", "unset"),
            "vocal_available": vocal is not None,
            "features": feats,
        },
        "palette": {"primary": primary, "secondary": secondary, "family": fam},
        "timing_s": round(time.time() - t_start, 2),
    }
    paths.write_json(session.path(paths.SONGBRAIN_JSON), out)
    return out


def _song_key(session: paths.Session) -> str:
    """Content hash of the ORIGINAL music/ file when it still exists (that is
    what the fingerprint index is keyed by), else of the session copy."""
    try:
        return paths.content_key(session.audio)
    except OSError:
        try:
            return paths.content_key(session.path("audio.wav"))
        except OSError:
            return ""


def _round(d: dict) -> dict:
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()}


def load_curves(session: paths.Session) -> Optional[dict]:
    """Read songbrain_curves.npz back as float32 curves + fps."""
    p = session.path(paths.CURVES_NPZ)
    if not p.exists():
        return None
    with np.load(p) as z:
        out = {k: np.asarray(z[k], dtype=np.float32) for k in z.files if k != "fps"}
        out["fps"] = float(z["fps"]) if "fps" in z.files else FPS
    return out


# ── batch ─────────────────────────────────────────────────────────────
def _worker(args):
    """One song in a pool process.

    Takes the session DIRECTORY, not just the id: resolving an id would mean
    re-listing (and re-parsing) every session.json in the library once per
    song, which is 337 x 294 file reads on a full pass.
    """
    sid, sdir, force = args
    try:
        meta = paths.read_json(Path(sdir) / "session.json")
        if meta is None:
            return sid, None, "session.json vanished or unreadable"
        s = paths.Session(sid, Path(sdir), meta)
        r = analyze_session(s, force=force)
        return sid, {"skipped": bool(r.get("_skipped")),
                     "drops": len(r.get("drops", [])),
                     "high": sum(1 for d in r.get("drops", [])
                                 if d.get("confidence") == "high"),
                     "segments": len(r.get("segments", [])),
                     "bpm": r.get("bpm", {}).get("global", 0.0),
                     "grid": r.get("grid", {}).get("source", "")}, None
    except Exception as exc:                            # noqa: BLE001
        return sid, None, f"{type(exc).__name__}: {exc}\n{traceback.format_exc()[-800:]}"


def analyze_all(sessions=None, workers: int = 0, force: bool = False,
                limit: int = 0, progress=print) -> dict:
    sessions = list(sessions if sessions is not None else paths.iter_sessions())
    if limit:
        sessions = sessions[:limit]
    workers = workers or default_workers()
    progress(f"analyze: {len(sessions)} session(s) on {workers} worker(s)")
    t0 = time.time()
    done = skipped = failed = drops_hi = 0
    jobs = [(s.sid, str(s.dir), force) for s in sessions]
    if workers <= 1:
        results = [_worker(j) for j in jobs]
    else:
        from multiprocessing import Pool
        with Pool(workers) as pool:
            results = list(pool.imap_unordered(_worker, jobs, chunksize=1))
    for sid, r, err in results:
        if err:
            failed += 1
            paths.log_line("songbrain_analyze", f"FAIL {sid}: {err}")
            progress(f"  FAIL {sid}: {err.splitlines()[0]}")
            continue
        done += 1
        drops_hi += r["high"]
        if r["skipped"]:
            skipped += 1
    dt = time.time() - t0
    progress(f"analyze done: {done} ok ({skipped} unchanged), {failed} failed, "
             f"{drops_hi} high-confidence drops, {dt:.1f}s")
    return {"n": len(sessions), "ok": done, "skipped": skipped,
            "failed": failed, "high_drops": drops_hi, "secs": round(dt, 1)}


def default_workers() -> int:
    """RAM-aware default. Each librosa worker peaks around 1.2 GB on a 10-minute
    track; the box has 15.4 GiB and other jobs run tonight."""
    n = os.cpu_count() or 4
    return int(paths.cv("SONGBRAIN_WORKERS", max(1, min(n - 2, 6))))


# ── CLI ───────────────────────────────────────────────────────────────
def _print_song(r: dict) -> None:
    print("=" * 78)
    print(f"{r['name']}   {r['duration_s']}s   grid={r['grid']['source']} "
          f"gconf={r['grid']['grid_confidence']} oconf={r['grid']['bpm_octave_confidence']}")
    print(f"  BPM {r['bpm']['global']} (sd {r['bpm']['sd']}, "
          f"variable={r['bpm']['variable']})  beats={r['grid']['n_beats']} "
          f"bars={r['grid']['n_downbeats']}")
    print(f"  profile={r['vibe']['profile']} palette={r['palette']['primary']}/"
          f"{r['palette']['secondary']} vocal={r['vibe']['vocal_available']}")
    print(f"  DROPS ({len(r['drops'])}):")
    for d in r["drops"]:
        print(f"     t={d['t']:7.2f}s beat={d['beat']:5d} bar={d['bar']:4d} "
              f"crest={d['crest_t']:7.2f} lead={d['lead_s']:5.2f} "
              f"slam={d['slam_db']:6.1f}dB riser={d['riser_db']:+5.1f} "
              f"starve={d['starve_db']:+5.1f} {d['confidence']}")
    print(f"  SEGMENTS ({len(r['segments'])}):")
    for s in r["segments"]:
        print(f"     {s['start']:7.2f}-{s['end']:7.2f} b{s['start_beat']:<5d} "
              f"{s['label']:<11} -> {s['section']:<10} {s['look']:<9} "
              f"pal={s['palette']:<10} rms={s['rms']:.2f} low={s['low']:.2f} "
              f"hs={s['high_slope']:+.3f}")
    print(f"  analyzed in {r['timing_s']}s "
          f"({r['duration_s'] / max(r['timing_s'], 1e-6):.0f}x realtime)")


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="per-song offline analysis")
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--match", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--print", dest="show", action="store_true",
                    help="print the full analysis of each song")
    args = ap.parse_args(argv)

    sessions = list(paths.iter_sessions())
    if args.match:
        m = args.match.lower()
        sessions = [s for s in sessions if m in s.name.lower()]
    if args.limit:
        sessions = sessions[:args.limit]
    if args.show:
        for s in sessions:
            try:
                _print_song(analyze_session(s, force=args.force))
            except Exception as exc:                    # noqa: BLE001
                print(f"FAIL {s.name}: {type(exc).__name__}: {exc}")
        return 0
    analyze_all(sessions, workers=args.workers, force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
