"""
tools/transcribe_lanes.py — onset LANE transcription for the note-resolution
laser rebuild (RL-BRIEF section 4.7).

WHAT THIS PRODUCES
    docs/shows/<song>_timeline.json  ["lanes"]     additive, NORMATIVE
    docs/shows/<song>_lanes.md                     human lane sheet (16-step
                                                   strings, bar by bar)
    logs/gate/lanes_<tag>_click.wav                audition proof
    logs/gate/lanes_<tag>_metrics.json             every number in the report

WHY IT IS BUILT THE WAY IT IS
    The user distrusts automated analysis. Transcription is the one place it is
    unavoidable, so nothing here is allowed to be a single detector's opinion:

      * EVERY lane is detected by at least three methods, two of which share no
        code and no pre-processing:
            M1 flux-mix    band-limited superflux on the RAW MIX.  No source
                           separation, no third-party detector.  Fully
                           independent of M3.
            M2 flux-stem   the same detector on the demucs (htdemucs) stem for
                           that lane.  Shares the detector with M1, not the
                           audio.
            M3 mm-stem     madmom's CNNOnsetProcessor (in the .venv-mm sidecar)
                           on the same stem.  Shares the audio with M2, not the
                           detector.  Shares NOTHING with M1.
            M4 mm-mix      madmom on the raw mix — lane-agnostic. Used as the
                           global timing/density referee, never as a lane vote.
      * an onset is PUBLISHED only when >= 2 of {M1,M2,M3} agree inside
        AGREE_TOL_S. 3/3 = "high", 2/3 = "med".  A single-method peak is
        published only when it is very strong, and is flagged "low" so a
        choreographer can see exactly which hits are one detector's word.
      * every published onset keeps its RAW time.  The grid snap (bar, beat16)
        and the residual are recorded beside it; residual > OFFGRID_MS is
        flagged, because RL-BRIEF L11 wants those hits authored to `at.t_s`,
        not to the grid.
      * the result is cross-checked against the annex's VERIFIED landmarks.
        A lane that disagrees with a landmark is wrong, not the landmark, so
        those checks are reported as PASS/FAIL, not silently reconciled.

GRID
    Taken verbatim from the annex (`bpm` block).  Never re-estimated here.

USAGE
    .venv/Scripts/python.exe tools/transcribe_lanes.py --song overthinker
    .venv/Scripts/python.exe tools/transcribe_lanes.py --song overthinker --no-write
    optional: --no-demucs (M2/M3 unavailable -> lanes degrade to M1-only and
    every onset is flagged "low"), --no-madmom, --force (ignore caches).

The stem cache lives under logs/cache/stems/<tag>/ (logs/ is gitignored); it is
rebuildable in ~3 min of CPU by deleting it and re-running.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# ── analysis constants ────────────────────────────────────────────────
SR = 44100                 # the annex analysed at 44.1 kHz mono; match it
# MULTI-RESOLUTION, and for a measured reason.  A 2048-point (46 ms) window
# smears a sharp high-band transient ~20 ms EARLY in the flux: with 2048
# everywhere, the crack lane sat at a -14.9 ms systematic residual against the
# grid while the kick lane sat at +1.8 ms.  With 1024 everywhere the crack
# comes right (-3.5 ms) but the 30-110 Hz kick band loses resolution and the
# kick drifts to +9.9 ms.  So each lane names the window its band needs:
# LOW bands take 2048 (frequency), MID/HIGH bands take 1024 (time).
N_FFTS = (1024, 2048)
HOP = 128                  # 2.90 ms -> 344.53 frames/s.  The publishable
                           # precision of every onset time below.
FPS = SR / HOP
RISE_FRAC = 0.60           # attack time = flux crosses this fraction of the
                           # peak, searching back 30 ms (see pick_peaks).
                           # CALIBRATED, not chosen: swept 0.3 / 0.5 / 0.6 /
                           # 0.7 against the annex's five verified instants
                           # (the four impacts + the 202.501 pickup).  0.3 put
                           # the lanes 6.0 ms early on average, 0.6 and 0.7
                           # both 4.4 ms; 0.6 also gives the smallest
                           # song-wide signed residual against the grid
                           # (-2.6 .. +5.0 ms across the five lanes).

AGREE_TOL_S = 0.040        # method-to-method agreement window.  madmom's CNN
                           # runs at 100 fps (10 ms quantisation) and carries a
                           # small systematic offset, so a tighter window would
                           # measure madmom's frame rate, not disagreement.
OFFGRID_MS = 25.0          # RL-BRIEF: flag residual > 25 ms (author to t_s)
SOLO_Z = 6.0               # in DEGRADED mode only (fewer than three
                           # methods available), a lone peak this strong is
                           # published and flagged "low".  With all three
                           # methods live a 1-of-3 detection is NOT
                           # published: M1 sees the raw mix, so its low band
                           # is kick AND bass and it alone cannot tell them
                           # apart (measured: 976 M1 "kicks" against 242 on
                           # the drum stem).
CLICK_SONG_DB = -12.0      # the song sits at -12 dB under the clicks

# ── per-song configuration ────────────────────────────────────────────
SONGS = {
    "overthinker": {
        "tag": "ot",
        "wav": "music/INZO - Overthinker.wav",
        "timeline": "docs/shows/inzo_overthinker_timeline.json",
        "sheet": "docs/shows/inzo_overthinker_lanes.md",
        "steps_per_bar": 16,
        # sections are the annex landmarks, in order
        "sections": [
            ("intro_speech",   0.000,   5.334),
            ("pad_speech",     5.334,  26.667),
            ("groove_speech", 26.667,  48.000),
            ("build1",        48.000,  69.335),
            ("drop1",         69.335,  90.668),
            ("drop1b",        90.668, 114.665),
            ("breakdown",    114.665, 138.664),
            ("return",       138.664, 159.997),
            ("build2",       159.997, 181.335),
            ("drop2",        181.335, 202.728),
            ("drop2b",       202.728, 227.950),
            ("outro",        227.950, 245.328),
            ("tail",         245.328, 268.000),
        ],
        # instants the lanes MUST agree with (RL-BRIEF L16 / the annex)
        "impacts": [69.335, 90.668, 181.335, 202.728],
        "pickups": [202.501],
        # the music's own gap: nothing may be transcribed inside it
        "silences": [(181.020, 181.322)],
        # every speech landmark in the annex, with its kind.  The tool
        # does NOT assume where the monologue ends -- it MEASURES the
        # phrases and then proves each landmark lands inside one.
        "speech_landmarks": [(0.05, "speech_start"), (86.29, "speech"),
                             (118.372, "speech_start"),
                             (138.295, "speech_end"),
                             (179.850, "speech_start"),
                             (181.013, "speech_end"), (200.477, "speech"),
                             (226.662, "speech_start"),
                             (245.306, "speech_end")],
        "drop_sections": ["drop1", "drop1b", "drop2", "drop2b"],
    },
    # Angst is transcribed in a later pass; the table is here so the tool is
    # song-generic and the 3/4 grid is not a special case bolted on later.
    "angst": {
        "tag": "angst",
        "wav": "music/INZO - Angst.wav",
        "timeline": "docs/shows/inzo_angst_timeline.json",
        "sheet": "docs/shows/inzo_angst_lanes.md",
        "steps_per_bar": 12,
        "sections": [],
        "impacts": [39.773, 78.171, 116.568],
        "pickups": [],
        "silences": [],
        "speech_landmarks": [],
        "drop_sections": [],
    },
}

# ── lane definitions ──────────────────────────────────────────────────
#   stem        demucs source that carries the lane
#   mix_bands   bands used by M1 (raw mix, no separation)
#   stem_bands  bands used by M2 (the stem)
#   min_sep_s   refractory period — below it two "onsets" are one event on a
#               25 ms DMX frame anyway (RL-fixture-envelope 3.5)
#   z_abs/z_rel flux thresholds in local-MAD units: an absolute floor, and a
#               floor above the causal running mean
#   level_drop  THE LEVEL GATE.  A flux peak only counts when the band is
#               actually PLAYING: its level must sit within `level_drop` dB of
#               that band's own 98th percentile over the whole track.  Without
#               it a MAD-normalised flux finds "kicks" in a drumless breakdown,
#               because the normaliser has nothing else to measure.
#   dominance   optional: the stem must also be within N dB of the mix (used
#               to keep the vocal lane on the actual voice and off the bleed)
#
# NOTE ON THE TWO DRUM LANES.  `kick` is the LOW-band drum transient and
# `snare` is the MID/HIGH-band (crack) transient — band roles, not a drum-kit
# taxonomy.  A layered kick+clap appears in BOTH lanes, which is what the lane
# map wants: the low hit takes the size stab (T1), the crack takes the gate
# chop (T3), and a hit that is both is the biggest event in the bar.
# THE A CAPPELLA CARRIER.  Measured, not assumed: htdemucs routes INZO's dry
# spoken-word intro (0 - 5.3 s, no music at all) to the "other" stem, not to
# "vocals" — the vocals stem sits 37 dB below the mix there, and a +20 dB
# pre-gain does not change it (a bare voice is out of the model's training
# distribution).  The annex says the same thing from the other side: "Vocal
# stem IS the mix".  So where the rhythm section is absent AND the vocals stem
# has nothing, the MIX is the voice, and the vocal lane's stem methods run on
# a spliced VOICE signal instead.  Onsets found inside such a window are
# capped at "med" confidence and must carry madmom's vote, because there M1
# and M2 are reading the same audio and are no longer independent.
ACAP_STEM_DROP_DB = 25.0    # drums AND bass this far under the mix
ACAP_VOCAL_DROP_DB = 12.0   # ... while the vocals stem is this far under it

LANES = {
    "kick":  {"stem": "drums",  "mix_bands": [(30, 110)],
              "stem_bands": [(30, 110)], "min_sep_s": 0.090, "nfft": 2048,
              "z_abs": 4.5, "z_rel": 3.0, "level_drop": 14.0,
              "role": "T1 aperture stab (RL-BRIEF L5)"},
    "snare": {"stem": "drums",  "mix_bands": [(180, 450), (2000, 8000)],
              "stem_bands": [(180, 450), (2000, 8000)], "min_sep_s": 0.090,
              "nfft": 1024, "z_abs": 4.5, "z_rel": 3.0, "level_drop": 18.0,
              "role": "T3 gate chop"},
    "wub":   {"stem": "bass",   "mix_bands": [(90, 300)],
              "stem_bands": [(45, 300)], "min_sep_s": 0.075, "nfft": 2048,
              "z_abs": 4.0, "z_rel": 2.6, "level_drop": 18.0,
              "role": "T2 size_follow / T1 stab"},
    "vocal": {"stem": "voice", "mix_bands": [(300, 3500)],
              "stem_bands": [(200, 4000)], "min_sep_s": 0.110, "nfft": 1024,
              # the dominance gate already isolates this lane, so the level
              # gate is deliberately loose — the a cappella intro sits 25 dB
              # under the drops and a tight gate would silence Alan Watts
              "z_abs": 4.0, "z_rel": 2.6, "level_drop": 34.0,
              "dominance": -12.0,
              "role": "T6 yflip cut / freeze boundary"},
    "lead":  {"stem": "other",  "mix_bands": [(1200, 6000)],
              "stem_bands": [(400, 5000)], "min_sep_s": 0.090, "nfft": 1024,
              "z_abs": 4.5, "z_rel": 3.0, "level_drop": 18.0,
              "role": "T4 colour stab / T5 x-step"},
}
LANE_ORDER = ["kick", "snare", "wub", "vocal", "lead"]

# LFO note values the wub lane may report, as a multiple of the BEAT period.
# 1/4 note = 1.0 beat, 1/8 = 0.5, 1/8T = 1/3, 1/16 = 0.25, 1/16T = 1/6.
# The wobble rates a `size_follow` lane may be told to run at, as a multiple
# of the BEAT period.  1/2 is deliberately absent — a half-note breath is not
# an LFO, and including it let the estimator answer "1/2" wherever there was
# nothing to measure.
LFO_NOTES = [("1/4", 1.0), ("1/4T", 1.0 / 1.5), ("1/8", 0.5),
             ("1/8T", 1.0 / 3.0), ("1/16", 0.25), ("1/16T", 1.0 / 6.0)]
LFO_LEVEL_DROP = 25.0      # bass must be within this of its own p98 to count
LFO_MIN_REL = 0.40         # candidate vs the strongest 0.5-12 Hz component
LFO_MIN_MARGIN = 1.20      # best candidate vs runner-up

def dump_compact(obj, indent: int = 1, level: int = 0) -> str:
    """json.dumps with one difference: a list whose items are all scalars is
    written on ONE line.  The lane detail is a dozen parallel columns of a
    thousand numbers each; one number per line makes the annex unreadable and
    undiffable."""
    pad, pad2 = " " * (indent * level), " " * (indent * (level + 1))
    if isinstance(obj, dict):
        if not obj:
            return "{}"
        items = ['%s%s: %s' % (pad2, json.dumps(str(k)),
                               dump_compact(v, indent, level + 1))
                 for k, v in obj.items()]
        return "{\n" + ",\n".join(items) + "\n" + pad + "}"
    if isinstance(obj, (list, tuple)):
        if not obj:
            return "[]"
        if all(not isinstance(v, (dict, list, tuple)) for v in obj):
            return json.dumps(list(obj), default=_jsonable)
        items = [pad2 + dump_compact(v, indent, level + 1) for v in obj]
        return "[\n" + ",\n".join(items) + "\n" + pad + "]"
    return json.dumps(obj, ensure_ascii=False, default=_jsonable)


def _jsonable(o):
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(repr(o))


STEMS = ("drums", "bass", "vocals", "other")


# ══════════════════════════════════════════════════════════════════════
# grid
# ══════════════════════════════════════════════════════════════════════
class Grid:
    """The annex's verified grid.  Never re-estimated, only read."""

    def __init__(self, bpm_block: dict, steps_per_bar: int):
        self.bpm = float(bpm_block["value"])
        self.t0 = float(bpm_block["downbeat0_s"])
        self.beat_s = float(bpm_block["beat_period_s"])
        self.bar_s = float(bpm_block["bar_s"])
        self.bpb = int(bpm_block.get("beats_per_bar", 4))
        self.steps_per_bar = int(steps_per_bar)
        self.step_s = self.bar_s / self.steps_per_bar

    def step_of(self, t: float) -> int:
        return int(round((t - self.t0) / self.step_s))

    def t_of_step(self, s: int) -> float:
        return self.t0 + s * self.step_s

    def snap(self, t: float):
        """(step, bar, beat16, residual_s).  residual = raw - grid."""
        s = self.step_of(t)
        return (s, s // self.steps_per_bar, s % self.steps_per_bar,
                t - self.t_of_step(s))

    def subdivision(self, t: float):
        """(name, residual_s) for the FINEST authorable subdivision this onset
        actually sits on.  A hit on a 32nd is 42 ms off the 1/16 grid by
        construction — that is a subdivision, not sloppiness, and the
        choreographer needs to see the difference.  1/64 is deliberately not a
        candidate: RL-fixture-envelope 3.6 says it is not authorable."""
        best = ("off", 9.9)
        for name, per_bar in (("1/16", self.steps_per_bar),
                              ("1/12", self.bpb * 3),
                              ("1/24", self.bpb * 6),
                              ("1/32", self.steps_per_bar * 2)):
            step = self.bar_s / per_bar
            k = round((t - self.t0) / step)
            r = t - (self.t0 + k * step)
            if abs(r) < abs(best[1]):
                best = (name, r)
        if abs(best[1]) * 1000.0 > OFFGRID_MS:
            return ("off", best[1])
        return best

    def bar_of(self, t: float) -> float:
        return (t - self.t0) / self.bar_s


# ══════════════════════════════════════════════════════════════════════
# audio
# ══════════════════════════════════════════════════════════════════════
def load_mono(path: Path, sr: int = SR):
    import soundfile as sf
    x, in_sr = sf.read(str(path), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if in_sr != sr:
        import librosa
        x = librosa.resample(x, orig_sr=in_sr, target_sr=sr,
                             res_type="soxr_hq")
    return np.ascontiguousarray(x.astype(np.float32)), sr


def write_wav(path: Path, x: np.ndarray, sr: int = SR):
    import soundfile as sf
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), x, sr, subtype="PCM_16")


# ══════════════════════════════════════════════════════════════════════
# demucs stems (cached)
# ══════════════════════════════════════════════════════════════════════
def separate(wav: Path, cache: Path, force: bool = False) -> dict:
    """{name: mono float32 @ SR} for the four htdemucs sources, cached."""
    cache.mkdir(parents=True, exist_ok=True)
    want = {s: cache / (s + ".npy") for s in STEMS}
    if not force and all(p.exists() for p in want.values()):
        return {s: np.load(p).astype(np.float32) for s, p in want.items()}

    print("  demucs htdemucs (CPU, ~2-4 min) ...", flush=True)
    t0 = time.time()
    import torch
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    from demucs.separate import load_track

    model = get_model("htdemucs")
    model.cpu().eval()
    raw = load_track(wav, model.audio_channels, model.samplerate)
    ref = raw.mean(0)
    norm = (raw - ref.mean()) / (ref.std() + 1e-8)
    with torch.no_grad():
        src = apply_model(model, norm[None], device="cpu", progress=False)[0]
    src = src * (ref.std() + 1e-8) + ref.mean()

    out = {}
    for name in STEMS:
        mono = src[model.sources.index(name)].mean(dim=0).cpu().numpy()
        mono = mono.astype(np.float32)
        if int(model.samplerate) != SR:
            import librosa
            mono = librosa.resample(mono, orig_sr=int(model.samplerate),
                                    target_sr=SR, res_type="soxr_hq")
        out[name] = np.ascontiguousarray(mono.astype(np.float32))
        np.save(want[name], out[name])
    print("  demucs done in %.0f s" % (time.time() - t0), flush=True)
    return out


# ══════════════════════════════════════════════════════════════════════
# M1 / M2 — band-limited superflux (this file's own detector)
# ══════════════════════════════════════════════════════════════════════
def logspec(x: np.ndarray, n_fft: int = 2048):
    """(log-magnitude spectrogram [bins, frames], bin centre frequencies)."""
    import librosa
    S = np.abs(librosa.stft(x, n_fft=n_fft, hop_length=HOP,
                            window="hann", center=True)).astype(np.float32)
    freqs = librosa.fft_frequencies(sr=SR, n_fft=n_fft)
    return np.log1p(200.0 * S), freqs


def band_flux(L: np.ndarray, freqs: np.ndarray, bands, mu: int = 2,
              maxfilt: int = 3) -> np.ndarray:
    """Superflux (Boeck): half-wave rectified difference against a
    frequency-max-filtered frame `mu` frames back, summed over the band."""
    from scipy.ndimage import maximum_filter1d
    idx = np.zeros(L.shape[0], dtype=bool)
    for lo, hi in bands:
        idx |= (freqs >= lo) & (freqs < hi)
    B = L[idx]
    ref = maximum_filter1d(B, size=maxfilt, axis=0, mode="nearest")
    d = np.zeros_like(B)
    d[:, mu:] = B[:, mu:] - ref[:, :-mu]
    np.maximum(d, 0.0, out=d)
    return d.sum(axis=0).astype(np.float32)


def band_level_db(L: np.ndarray, freqs: np.ndarray, bands) -> np.ndarray:
    """Level of the band, in dB, on the same frame grid as the flux.

    `L` is log1p(200*|X|); undo it so the sum is an energy, not a log."""
    idx = np.zeros(L.shape[0], dtype=bool)
    for lo, hi in bands:
        idx |= (freqs >= lo) & (freqs < hi)
    mag = (np.expm1(L[idx]) / 200.0)
    return (10.0 * np.log10((mag ** 2).sum(axis=0) + 1e-12)).astype(np.float32)


def rms_db(x: np.ndarray, win_s: float = 0.100) -> np.ndarray:
    """Broadband short-term level on the flux frame grid (for dominance)."""
    from scipy.ndimage import uniform_filter1d
    n = int(math.ceil(x.size / HOP))
    p = np.zeros(n, dtype=np.float64)
    sq = (x.astype(np.float64) ** 2)
    for i in range(n):
        a = i * HOP
        p[i] = sq[a:a + HOP].mean() if a < sq.size else 0.0
    w = max(3, int(round(win_s * FPS)) | 1)
    p = uniform_filter1d(p, size=w, mode="nearest")
    return (10.0 * np.log10(p + 1e-12)).astype(np.float32)


def mask_windows(mask, gap_s: float, min_s: float, t_end: float):
    """Contiguous True runs of `mask`, gaps under `gap_s` bridged, runs
    under `min_s` dropped.  Turns the vocal-dominance mask into PHRASES."""
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return []
    out, s0, prev = [], idx[0], idx[0]
    for i in idx[1:]:
        if (i - prev) / FPS > gap_s:
            out.append((s0 / FPS, prev / FPS))
            s0 = i
        prev = i
    out.append((s0 / FPS, prev / FPS))
    return [(round(float(a), 3), round(float(min(b, t_end)), 3))
            for (a, b) in out if b - a >= min_s]


def normalise(flux: np.ndarray, win_s: float = 1.5) -> np.ndarray:
    """Local z-like score: (flux - running median) / running scale."""
    from scipy.ndimage import median_filter
    w = max(3, int(round(win_s * FPS)) | 1)
    med = median_filter(flux, size=w, mode="nearest")
    dev = np.abs(flux - med)
    scale = median_filter(dev, size=w, mode="nearest") * 1.4826
    floor = max(1e-6, float(np.median(scale)) * 0.25)
    return (flux - med) / np.maximum(scale, floor)


def pick_peaks(z: np.ndarray, z_abs: float, z_rel: float, min_sep_s: float,
               level: np.ndarray = None, level_floor: float = None,
               mask: np.ndarray = None, pre_avg_s: float = 0.12):
    """Local maxima above an adaptive threshold, with a refractory period.

    Returns (times, z-values).  The TIME is the ATTACK RISE, not the flux
    peak: the frame at which the flux first exceeds 30 % of the peak inside
    the 30 ms before it.  This convention was chosen because a sub kick's
    energy peaks ~70 ms after its transient — landing a laser on the peak
    lands it visibly late — and it is the convention that reproduces the
    annex's verified impact instants to within +-14 ms (see the report).

    `level`/`level_floor` are THE LEVEL GATE: the band must be playing at
    the onset (max level in the following 60 ms >= level_floor).
    `mask` is an optional per-frame veto (the vocal dominance gate)."""
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    w = max(1, int(round(0.009 * FPS)))              # +-9 ms local max
    loc = maximum_filter1d(z, size=2 * w + 1, mode="nearest")
    pw = max(3, int(round(pre_avg_s * FPS)) | 1)      # odd, so the causal
    pre = uniform_filter1d(np.maximum(z, 0.0), size=pw,  # origin is legal
                           origin=pw // 2, mode="nearest")
    ok = (z >= loc - 1e-9) & (z >= np.maximum(z_abs, pre + z_rel))
    if level is not None and level_floor is not None:
        fw = max(3, int(round(0.060 * FPS)) | 1)      # odd -> legal origin
        fwd = maximum_filter1d(level, size=fw, origin=-(fw // 2),
                               mode="nearest")
        ok &= (fwd[:ok.size] >= level_floor)
    if mask is not None:
        ok &= mask[:ok.size]
    cand = np.flatnonzero(ok)

    back = int(round(0.030 * FPS))
    sep = int(round(min_sep_s * FPS))

    def rise_time(i):
        j = max(0, i - back)
        seg = z[j:i + 1]
        thr30 = RISE_FRAC * z[i]
        for m in range(seg.size - 1, -1, -1):
            if seg[m] < thr30:
                return (j + m + 1) / FPS
        return j / FPS

    out_t, out_z, last = [], [], -10 ** 9
    for i in cand:
        if i - last < sep:
            if out_z and z[i] > out_z[-1]:           # keep the stronger twin
                out_z[-1] = float(z[i])
                out_t[-1] = rise_time(i)
                last = i
            continue
        out_t.append(rise_time(i))
        out_z.append(float(z[i]))
        last = i
    return np.asarray(out_t, dtype=np.float64), np.asarray(out_z,
                                                           dtype=np.float64)


# ══════════════════════════════════════════════════════════════════════
# M3 / M4 — madmom in the .venv-mm sidecar
# ══════════════════════════════════════════════════════════════════════
_MM_WORKER = r'''
import json, sys
import numpy as np
from madmom.features.onsets import CNNOnsetProcessor, OnsetPeakPickingProcessor

jobs = json.load(open(sys.argv[1], "r", encoding="utf-8"))
cnn = CNNOnsetProcessor()
for job in jobs:
    try:
        act = cnn(job["audio"])
        pp = OnsetPeakPickingProcessor(threshold=float(job.get("threshold", 0.30)),
                                       smooth=0.0, pre_max=0.01, post_max=0.01,
                                       pre_avg=0.10, post_avg=0.0,
                                       combine=float(job.get("combine", 0.03)),
                                       fps=100)
        ons = pp(act)
        res = {"ok": True, "onsets": [round(float(t), 4) for t in ons],
               "act_fps": 100}
    except Exception as exc:
        res = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    with open(job["out"], "w", encoding="utf-8") as fh:
        json.dump(res, fh)
    print("JOB %s %s" % (job["name"], "ok" if res["ok"] else "err"), flush=True)
'''


def madmom_onsets(tracks: dict, workdir: Path, force: bool = False) -> dict:
    """{name: np.ndarray of onset times} via the madmom sidecar.

    `tracks` is {name: mono float32}.  Each is written to a temporary WAV
    because the sidecar is deliberately dependency-free and talks in files.
    Results are cached in workdir so a re-run costs nothing."""
    from songbrain import paths
    py = paths.madmom_python()
    if not Path(py).exists():
        raise RuntimeError("madmom sidecar missing at %s" % py)

    workdir.mkdir(parents=True, exist_ok=True)
    worker = workdir / "_mm_onset_worker.py"
    worker.write_text(_MM_WORKER, encoding="utf-8")

    jobs, out = [], {}
    for name, x in tracks.items():
        res_p = workdir / ("mm_%s.json" % name)
        if res_p.exists() and not force:
            d = json.loads(res_p.read_text(encoding="utf-8"))
            if d.get("ok"):
                out[name] = np.asarray(d["onsets"], dtype=np.float64)
                continue
        wav_p = workdir / ("mm_%s.wav" % name)
        if not wav_p.exists() or force:
            write_wav(wav_p, x, SR)
        jobs.append({"name": name, "audio": str(wav_p), "out": str(res_p)})

    if jobs:
        jf = workdir / "mm_jobs.json"
        jf.write_text(json.dumps(jobs), encoding="utf-8")
        print("  madmom sidecar: %d job(s) ..." % len(jobs), flush=True)
        p = subprocess.run([str(py), str(worker), str(jf)],
                           capture_output=True, text=True)
        if p.returncode != 0:
            raise RuntimeError("madmom worker failed: %s"
                               % (p.stderr or p.stdout)[-800:])
        for job in jobs:
            d = json.loads(Path(job["out"]).read_text(encoding="utf-8"))
            if not d.get("ok"):
                raise RuntimeError("madmom job %s: %s"
                                   % (job["name"], d.get("error")))
            out[job["name"]] = np.asarray(d["onsets"], dtype=np.float64)
        # the sidecar talks in files; the WAVs are ~130 MB and the JSON
        # results are the cache, so the WAVs go once they have been read
        for job in jobs:
            try:
                Path(job["audio"]).unlink()
            except OSError:
                pass
    return out


# ══════════════════════════════════════════════════════════════════════
# agreement / fusion
# ══════════════════════════════════════════════════════════════════════
def fuse(method_hits: dict, order, tol: float = AGREE_TOL_S,
         min_sep_s: float = 0.070, solo_z: float = SOLO_Z,
         allow_solo: bool = False):
    """Cluster {method: (times, z)} into published onsets.

    Canonical time comes from the highest-priority method present in the
    cluster (`order`), because M1/M2 run at 344 fps and madmom at 100 fps.
    Returns a list of dicts."""
    events = []
    for m in order:
        t, z = method_hits.get(m, (np.empty(0), np.empty(0)))
        for i in range(len(t)):
            events.append((float(t[i]), m, float(z[i]) if len(z) else 0.0))
    events.sort(key=lambda e: e[0])

    clusters, cur = [], []
    for ev in events:
        if cur and ev[0] - cur[-1][0] > tol:
            clusters.append(cur)
            cur = []
        cur.append(ev)
    if cur:
        clusters.append(cur)

    prio = {m: i for i, m in enumerate(order)}
    out = []
    for cl in clusters:
        methods = sorted({e[1] for e in cl}, key=lambda m: prio[m])
        best = min(cl, key=lambda e: (prio[e[1]], -e[2]))
        strength = max(e[2] for e in cl)
        times = [e[0] for e in cl]
        out.append({
            "t": round(float(best[0]), 4),
            "methods": methods,
            "agree": len(methods),
            "z": round(float(strength), 2),
            "spread_ms": round(1000.0 * (max(times) - min(times)), 1),
        })

    # refractory pass — two clusters closer than min_sep are one visible event
    merged = []
    for e in out:
        if merged and e["t"] - merged[-1]["t"] < min_sep_s:
            a = merged[-1]
            if e["z"] > a["z"]:
                e["methods"] = sorted(set(a["methods"]) | set(e["methods"]),
                                      key=lambda m: prio[m])
                e["agree"] = len(e["methods"])
                merged[-1] = e
            else:
                a["methods"] = sorted(set(a["methods"]) | set(e["methods"]),
                                      key=lambda m: prio[m])
                a["agree"] = len(a["methods"])
            continue
        merged.append(e)

    published, rejected = [], []
    for e in merged:
        if e["agree"] >= 3:
            e["conf"] = "high"
        elif e["agree"] == 2:
            e["conf"] = "med"
        elif allow_solo and e["z"] >= solo_z:
            e["conf"] = "low"
        else:
            e["why"] = e.get("why") or ("only %s fired" % e["methods"][0])
            rejected.append(e)
            continue
        published.append(e)
    return published, rejected


# ══════════════════════════════════════════════════════════════════════
# wub LFO rate segmentation
# ══════════════════════════════════════════════════════════════════════
def lfo_segments(bass: np.ndarray, grid: Grid, wub_times: np.ndarray,
                 t_end: float, sections):
    """Per-bar bass LFO rate, by TWO methods, published only when it is CLEAR.

        A) envelope spectrum — the 40-300 Hz bass envelope over a 2-bar Hann
           window, evaluated (Goertzel-style) at exactly the candidate note
           rates and scored against the strongest component anywhere in
           0.5-12 Hz.  `rel` = that ratio, `margin` = best / runner-up.
        B) onset count — published `wub` onsets in the bar.

    A bar is published only when the bass is actually PLAYING (its band level
    is within LFO_LEVEL_DROP dB of the track's own p98) and the spectral
    answer is unambiguous (rel >= LFO_MIN_REL and margin >= LFO_MIN_MARGIN).
    Everything else is deliberately left blank: a `size_follow` lane with no
    segment over it must fall back to the `wub` ONSET lane
    (`grid: {"onsets": "wub"}`, RL-BRIEF 4.3) rather than follow a number this
    tool is not sure of.  Consecutive equal-rate bars merge into a segment."""
    L, freqs = logspec(bass, 2048)
    lvl = band_level_db(L, freqs, [(40, 300)])
    from scipy.ndimage import uniform_filter1d
    env = uniform_filter1d(lvl.astype(np.float64),
                           size=max(3, int(0.015 * FPS) | 1), mode="nearest")
    env = env - uniform_filter1d(env, size=max(3, int(grid.bar_s * FPS) | 1),
                                 mode="nearest")
    present_floor = float(np.percentile(lvl, 98)) - LFO_LEVEL_DROP
    beat = grid.beat_s
    cands = [(name, 1.0 / (mult * beat)) for name, mult in LFO_NOTES]
    probe_hz = np.linspace(0.5, 12.0, 120)

    nbars = int(math.floor((t_end - grid.t0) / grid.bar_s))
    per_bar = {}
    for b in range(nbars):
        b0 = grid.t0 + b * grid.bar_s
        i0, i1 = int(round(b0 * FPS)), int(round((b0 + grid.bar_s) * FPS))
        if i1 > lvl.size:
            continue
        bar_lvl = float(np.percentile(lvl[i0:i1], 60))
        c = b0 + 0.5 * grid.bar_s
        a0 = int(round((c - grid.bar_s) * FPS))
        a1 = int(round((c + grid.bar_s) * FPS))
        if a0 < 0 or a1 > env.size:
            continue
        seg = env[a0:a1]
        w = np.hanning(seg.size)
        sw = (seg - seg.mean()) * w
        n = np.arange(seg.size) / FPS
        sc = np.array([abs(complex(np.dot(sw, np.exp(-2j * np.pi * hz * n))))
                       for _nm, hz in cands])
        tot = max(float(max(abs(complex(np.dot(sw, np.exp(-2j * np.pi * h * n))))
                            for h in probe_hz)), 1e-9)
        order = np.argsort(-sc)
        rel = float(sc[order[0]] / tot)
        margin = float(sc[order[0]] / (sc[order[1]] + 1e-9))
        rate_a = cands[int(order[0])][0]

        k = int(np.sum((wub_times >= b0) & (wub_times < b0 + grid.bar_s)))
        per_beat = k / float(grid.bpb or 4)
        rate_b = None
        if k >= 2:
            rate_b = min(LFO_NOTES,
                         key=lambda nm: abs(1.0 / nm[1] - per_beat))[0]

        per_bar[b] = {"bar": b, "rate": rate_a, "rate_onsets": rate_b,
                      "onsets": k, "rel": round(rel, 3),
                      "margin": round(margin, 2), "level_db": round(bar_lvl, 1),
                      "present": bool(bar_lvl >= present_floor),
                      "clear": bool(rel >= LFO_MIN_REL
                                    and margin >= LFO_MIN_MARGIN)}

    segs = []
    for b in sorted(per_bar):
        d = per_bar[b]
        if not (d["present"] and d["clear"]):
            continue
        if d["rate_onsets"] == d["rate"]:
            conf = "high"
        elif d["rate_onsets"] is None:
            conf = "low"
        else:
            names = [nm for nm, _m in LFO_NOTES]
            adj = abs(names.index(d["rate_onsets"]) - names.index(d["rate"]))
            conf = "med" if adj <= 1 else "low"
        row = {"t0": round(grid.t0 + b * grid.bar_s, 4),
               "t1": round(grid.t0 + (b + 1) * grid.bar_s, 4),
               "rate": d["rate"], "onsets": d["onsets"],
               "rel": d["rel"], "margin": d["margin"], "confidence": conf}
        rank = {"high": 0, "med": 1, "low": 2}
        if segs and segs[-1]["rate"] == row["rate"] \
                and abs(segs[-1]["t1"] - row["t0"]) < 1e-6:
            segs[-1]["t1"] = row["t1"]
            segs[-1]["bars"][1] = b
            segs[-1]["onsets"] += row["onsets"]
            segs[-1]["rel"] = round(min(segs[-1]["rel"], row["rel"]), 3)
            segs[-1]["margin"] = round(min(segs[-1]["margin"],
                                           row["margin"]), 2)
            if rank[conf] > rank[segs[-1]["confidence"]]:
                segs[-1]["confidence"] = conf
        else:
            row["bars"] = [b, b]
            segs.append(row)
    return segs, per_bar


# ══════════════════════════════════════════════════════════════════════
# step strings
# ══════════════════════════════════════════════════════════════════════
def step_string(onsets, grid: Grid, bar: int, _unused: float = 1.0):
    """One PATTERN-grammar step string for one bar of one lane.

    Grammar (RL-BRIEF 4.3): '.' rest, 'x' hit at the lane's `hit` value,
    '1'-'9' hit scaled n/9 toward `hit`.  A hit whose detected strength is in
    the lane's top decile gets 'x'; everything else gets its strength as a
    digit, so a weak kick authors a smaller stab than a slam.  '+' marks a
    slot that carries TWO onsets (32nd-note activity the 16-step grid cannot
    hold); those bars are listed in the sheet's off-grid table."""
    cells = ["."] * grid.steps_per_bar
    extra = []
    lo = bar * grid.steps_per_bar
    for o in onsets:
        s, b, st, res = grid.snap(o["t"])
        if b != bar:
            continue
        if cells[st] != ".":
            extra.append((st, o))
            cells[st] = "+"
            continue
        v = float(o.get("lvl", 1.0))
        cells[st] = "x" if v >= 0.85 else str(int(np.clip(round(9.0 * v),
                                                          1, 9)))
    return "".join(cells), extra


# ══════════════════════════════════════════════════════════════════════
# click track
# ══════════════════════════════════════════════════════════════════════
CLICK_HZ = {"kick": 1200.0, "snare": 1800.0, "wub": 600.0,
            "vocal": 2600.0, "lead": 3400.0}
CLICK_DB = {"kick": -8.0, "snare": -9.0, "wub": -11.0,
            "vocal": -13.0, "lead": -13.0}


def render_click(mix: np.ndarray, lanes: dict, grid: Grid, out: Path,
                 t_end: float):
    n = mix.size
    bus = np.zeros(n, dtype=np.float32)

    def blip(t, hz, amp, ms=14.0):
        i0 = int(round(t * SR))
        ln = int(round(ms * SR / 1000.0))
        if i0 < 0 or i0 + ln > n:
            return
        k = np.arange(ln) / SR
        env = np.exp(-k * (4000.0 / ms))
        bus[i0:i0 + ln] += (amp * env * np.sin(2 * np.pi * hz * k)
                            ).astype(np.float32)

    for name in LANE_ORDER:
        hz = CLICK_HZ[name]
        amp = 10.0 ** (CLICK_DB[name] / 20.0)
        for o in lanes.get(name, []):
            blip(o["t"], hz, amp)
    # bar line reference so a listener can hear the GRID as well as the lanes
    b = 0
    while True:
        t = grid.t0 + b * grid.bar_s
        if t > t_end:
            break
        blip(t, 320.0, 10.0 ** (-20.0 / 20.0), ms=25.0)
        b += 1

    song = mix * (10.0 ** (CLICK_SONG_DB / 20.0))
    y = np.stack([song + bus, song + bus], axis=1)
    peak = float(np.max(np.abs(y)) + 1e-9)
    if peak > 0.99:
        y = y * (0.99 / peak)
    write_wav(out, y.astype(np.float32), SR)
    return float(peak)


# ══════════════════════════════════════════════════════════════════════
# main
# ══════════════════════════════════════════════════════════════════════
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--song", default="overthinker", choices=sorted(SONGS))
    ap.add_argument("--no-demucs", action="store_true")
    ap.add_argument("--no-madmom", action="store_true")
    ap.add_argument("--no-write", action="store_true",
                    help="analyse and report; do not touch the annex/sheet")
    ap.add_argument("--no-click", action="store_true")
    ap.add_argument("--force", action="store_true", help="ignore caches")
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--rise", type=float, default=None)
    ap.add_argument("--dump-bars", default=None,
                    help="A:B — print every lane event in bars A..B and the "
                         "per-lane 16th-slot histogram (spot-check aid)")
    args = ap.parse_args(argv)
    global RISE_FRAC
    if args.rise:
        RISE_FRAC = float(args.rise)

    cfg = SONGS[args.song]
    tag = cfg["tag"]
    wav = ROOT / cfg["wav"]
    tlp = ROOT / cfg["timeline"]
    if not wav.exists():
        print("no audio at %s" % wav)
        return 2
    tl = json.loads(tlp.read_text(encoding="utf-8"))
    grid = Grid(tl["bpm"], cfg["steps_per_bar"])
    workdir = Path(args.workdir) if args.workdir else (ROOT / "logs" / "cache"
                                                      / ("lanes_" + tag))
    workdir.mkdir(parents=True, exist_ok=True)

    print("== %s : %.3f BPM, bar %.4f s, step %.4f s, downbeat0 %.4f s"
          % (tl["song"], grid.bpm, grid.bar_s, grid.step_s, grid.t0))

    mix, _ = load_mono(wav)
    t_end = min(float(tl.get("duration_s") or 0.0) or mix.size / SR,
                mix.size / SR)

    stems = {}
    if not args.no_demucs:
        stems = separate(wav, ROOT / "logs" / "cache" / "stems" / tag,
                         force=args.force)

    acap_win = []
    if stems:
        mlv = rms_db(mix, 0.150)
        dlv = rms_db(stems["drums"], 0.150)
        blv = rms_db(stems["bass"], 0.150)
        vlv0 = rms_db(stems["vocals"], 0.150)
        n = min(mlv.size, dlv.size, blv.size, vlv0.size)
        acap = ((dlv[:n] <= mlv[:n] - ACAP_STEM_DROP_DB)
                & (blv[:n] <= mlv[:n] - ACAP_STEM_DROP_DB)
                & (vlv0[:n] < mlv[:n] - ACAP_VOCAL_DROP_DB)
                & (mlv[:n] > np.percentile(mlv, 98) - 40.0))
        acap_win = mask_windows(acap, gap_s=0.50, min_s=0.50, t_end=t_end)
        voice = stems["vocals"].copy()
        xf = int(0.050 * SR)
        for (a, b) in acap_win:                     # splice the mix in
            i0, i1 = int(a * SR), min(int(b * SR), voice.size, mix.size)
            if i1 - i0 < 2 * xf:
                continue
            r = np.linspace(0.0, 1.0, xf, dtype=np.float32)
            voice[i0:i0 + xf] = (voice[i0:i0 + xf] * (1 - r)
                                 + mix[i0:i0 + xf] * r)
            voice[i0 + xf:i1 - xf] = mix[i0 + xf:i1 - xf]
            voice[i1 - xf:i1] = (voice[i1 - xf:i1] * r
                                 + mix[i1 - xf:i1] * (1 - r))
        stems["voice"] = voice
        if acap_win:
            print("  a cappella windows (mix used as the voice carrier): %s"
                  % [(round(a, 2), round(b, 2)) for a, b in acap_win])

    mm = {}
    if not args.no_madmom:
        tracks = {"mix": mix}
        tracks.update({s: stems[s] for s in tuple(STEMS) + ("voice",)
                       if s in stems})
        try:
            mm = madmom_onsets(tracks, workdir, force=args.force)
        except Exception as exc:                        # noqa: BLE001
            print("  !! madmom unavailable: %s" % exc)
            mm = {}

    # ── per-lane detection ────────────────────────────────────────────
    print("  flux detectors ...", flush=True)
    spec_cache = {}

    def SP(sig_name, n_fft):
        """log-spectrogram + freqs for (signal, window), computed once."""
        key = (sig_name, n_fft)
        if key not in spec_cache:
            x = mix if sig_name == "mix" else stems[sig_name]
            spec_cache[key] = logspec(x, n_fft)
        return spec_cache[key]

    # the vocal-dominance mask: measured, then cross-checked against the
    # annex's speech landmarks in the report.
    dom_mask, dom_db, vocal_phrases = None, None, []
    if "vocals" in stems:
        vlv = rms_db(stems["vocals"], 0.150)
        dom_db = vlv - rms_db(mix, 0.150)
        dom_db[vlv < np.percentile(vlv, 98) - 30.0] = -99.0
        for (a, b) in acap_win:                     # the mix IS the voice here
            dom_db[int(a * FPS):int(b * FPS)] = 0.0

    lanes, detail, rejects, meth_counts, gates = {}, {}, {}, {}, {}
    zmaxes = {}
    for name in LANE_ORDER:
        spec = LANES[name]
        hits = {}
        mask = None
        if spec.get("dominance") is not None and dom_db is not None:
            mask = dom_db >= float(spec["dominance"])
            dom_mask = mask
            vocal_phrases = mask_windows(mask, gap_s=0.60, min_s=0.50,
                                         t_end=t_end)

        nf = int(spec.get("nfft", 2048))
        Lmix, freqs = SP("mix", nf)
        lv1 = band_level_db(Lmix, freqs, spec["mix_bands"])
        f1 = float(np.percentile(lv1, 98)) - spec["level_drop"]
        z1 = normalise(band_flux(Lmix, freqs, spec["mix_bands"]))
        t1, v1 = pick_peaks(z1, spec["z_abs"], spec["z_rel"],
                            spec["min_sep_s"], level=lv1, level_floor=f1,
                            mask=mask)
        hits["M1"] = (t1, v1)
        gates[name] = {"mix_floor_db": round(f1, 1)}

        if spec["stem"] in stems:
            Lst, _ = SP(spec["stem"], nf)
            lv2 = band_level_db(Lst, freqs, spec["stem_bands"])
            f2 = float(np.percentile(lv2, 98)) - spec["level_drop"]
            z2 = normalise(band_flux(Lst, freqs, spec["stem_bands"]))
            t2, v2 = pick_peaks(z2, spec["z_abs"], spec["z_rel"],
                                spec["min_sep_s"], level=lv2, level_floor=f2,
                                mask=mask)
            hits["M2"] = (t2, v2)
            gates[name]["stem_floor_db"] = round(f2, 1)
        else:
            z2 = None

        if spec["stem"] in mm:
            t3 = mm[spec["stem"]]
            if spec["stem"] in stems:
                # M3 gets the SAME level / dominance gates as M1 and M2 — a
                # vote only counts where the lane's band is actually playing.
                keep = []
                for t in t3:
                    i = int(round(t * FPS))
                    a, b = i, min(lv2.size, i + int(0.060 * FPS))
                    if b <= a or float(lv2[a:b].max()) < f2:
                        continue
                    if mask is not None and (i >= mask.size or not mask[i]):
                        continue
                    keep.append(float(t))
                t3 = np.asarray(keep, dtype=np.float64)
            hits["M3"] = (t3, np.full(t3.shape, 3.0))

        # the drums stem carries kick AND snare; split the madmom drums list
        # by which band actually steps at that instant, so M3 is a real vote
        # for the lane rather than "a drum happened".
        if name in ("kick", "snare") and "M3" in hits and z2 is not None:
            Ld2, fd2 = SP("drums", 2048)
            Ld1, fd1 = SP("drums", 1024)
            zlo = normalise(band_flux(Ld2, fd2, [(30, 110)]))
            zhi = normalise(band_flux(Ld1, fd1, [(180, 450), (2000, 8000)]))
            keep_t, keep_z = [], []
            for t in hits["M3"][0]:
                i = int(round(t * FPS))
                a = int(max(0, i - int(0.020 * FPS)))
                b = int(min(zlo.size, i + int(0.030 * FPS)))
                if b <= a:
                    continue
                lo_z, hi_z = float(zlo[a:b].max()), float(zhi[a:b].max())
                want_lo = (name == "kick")
                if (lo_z >= hi_z) == want_lo:
                    keep_t.append(t)
                    keep_z.append(3.0)
            hits["M3"] = (np.asarray(keep_t), np.asarray(keep_z))

        order = [m for m in ("M2", "M1", "M3") if m in hits]
        pub, rej = fuse(hits, order, min_sep_s=spec["min_sep_s"],
                        allow_solo=(len(order) < 3))

        # kick bleed guard on the snare lane: a kick transient reaches
        # 2-8 kHz.  If the low band steps twice as hard as the snare bands at
        # the same instant, it is the kick, not a layered clap.
        if name == "snare" and "drums" in stems:
            Ld2, fd2 = SP("drums", 2048)
            zlo = normalise(band_flux(Ld2, fd2, [(30, 110)]))
            zhi = normalise(band_flux(Lst, freqs, spec["stem_bands"]))
            # The guard exists because a kick's beater click reaches 2-8 kHz.
            # It must NOT fire on a genuine layered kick+clap, which is most
            # of DROP 1B ("kick-driven slam", annex) — an early 2.0x ratio
            # threw away the real claps on bars 34.0 and 34.4, both of which a
            # hand read of the spectrogram finds at 43-44 dB peak with a
            # 27-31 dB rise.  So the guard now needs the crack band to be
            # BOTH relatively and absolutely feeble.
            lvhi = band_level_db(Lst, freqs, spec["stem_bands"])
            hi_floor = float(np.percentile(lvhi, 98)) - 22.0
            kept, dropped = [], []
            for e in pub:
                i = int(round(e["t"] * FPS))
                a = int(max(0, i - int(0.015 * FPS)))
                b = int(min(zlo.size, i + int(0.030 * FPS)))
                lo_z = float(zlo[a:b].max()) if b > a else 0.0
                hi_z = float(zhi[a:b].max()) if b > a else 0.0
                pk = float(lvhi[i:min(lvhi.size,
                                      i + int(0.060 * FPS))].max()) \
                    if i < lvhi.size else -99.0
                if lo_z > 4.0 * max(hi_z, 0.5) and pk < hi_floor:
                    e["why"] = "kick-bleed"
                    dropped.append(e)
                else:
                    kept.append(e)
            rej.extend(dropped)
            pub = kept

        # inside an a cappella window M1 and M2 read the same audio, so the
        # two of them are ONE vote: madmom must agree, and the onset can never
        # be called "high".
        if name == "vocal" and acap_win:
            kept, dropped = [], []
            for e in pub:
                if any(a <= e["t"] < b for (a, b) in acap_win):
                    e["carrier"] = "mix"
                    if "M3" not in e["methods"]:
                        e["why"] = "a cappella window without madmom's vote"
                        dropped.append(e)
                        continue
                    if e["conf"] == "high":
                        e["conf"] = "med"
                        e["agree"] = 2
                kept.append(e)
            rej.extend(dropped)
            pub = kept

        # the music's own gaps are gaps: nothing is transcribed inside them
        for (s0, s1) in cfg["silences"]:
            drop = [e for e in pub if s0 <= e["t"] < s1]
            for e in drop:
                e["why"] = "inside verified silence"
            rejects.setdefault(name, []).extend(drop)
            pub = [e for e in pub if not (s0 <= e["t"] < s1)]

        pub = [e for e in pub if 0.0 <= e["t"] <= t_end]

        # LOUDNESS, not detector excitement, drives the step-string digit.
        # `z` is a local-MAD score: a hi-hat in a quiet bar can out-score a
        # slam.  The band's peak LEVEL over the 60 ms after the attack is what
        # a choreographer means by "how big is this hit", so it is measured
        # here, published as `db`, normalised between the lane's own level
        # gate and its p98, and it is what the sheet and the annex quantise
        # into `1`-`9` / `x`.
        lvl_for = lv2 if spec["stem"] in stems else lv1
        top = float(np.percentile(lvl_for, 98))
        flo = f2 if spec["stem"] in stems else f1
        span = max(top - flo, 6.0)
        fw = max(3, int(round(0.060 * FPS)) | 1)
        for e in pub:
            i = int(round(e["t"] * FPS))
            j = min(lvl_for.size, i + fw)
            e["db"] = round(float(lvl_for[i:j].max()) if j > i else -99.0, 1)
            e["lvl"] = round(float(np.clip((e["db"] - flo) / span, 0.0, 1.0)),
                             3)
        zmaxes[name] = 1.0
        lanes[name] = pub
        rejects.setdefault(name, []).extend(rej)
        meth_counts[name] = {m: int(len(hits[m][0])) for m in hits}
        print("    %-6s %4d published (%d high / %d med / %d low), %d rejected"
              % (name, len(pub),
                 sum(1 for e in pub if e["conf"] == "high"),
                 sum(1 for e in pub if e["conf"] == "med"),
                 sum(1 for e in pub if e["conf"] == "low"),
                 len(rejects[name])), flush=True)

    # ── grid snap ─────────────────────────────────────────────────────
    for name in LANE_ORDER:
        for e in lanes[name]:
            s, bar, st, res = grid.snap(e["t"])
            sub, subres = grid.subdivision(e["t"])
            e["step"] = int(s)
            e["bar"] = int(bar)
            e["beat16"] = int(st)
            e["res_ms"] = round(1000.0 * res, 1)
            e["sub"] = sub
            e["sub_res_ms"] = round(1000.0 * subres, 1)
            # "off-grid" in the L11 sense = off EVERY authorable subdivision.
            # A hit that is merely on a 32nd or a triplet is on-grid musically
            # but still needs `at.t_s` against the 1/16 step string, so both
            # facts are published.
            e["offgrid"] = bool(abs(subres) * 1000.0 > OFFGRID_MS)
            e["off16"] = bool(abs(res) * 1000.0 > OFFGRID_MS)

    # Section boundaries are landmark times; the drops land ON bar lines and
    # a 1.3 ms difference must not push the impact bar into the build.  Snap
    # any boundary within 100 ms of a bar line onto it (the 202.728 slam drags
    # 64 ms behind bar 76 by design, and its SECTION still starts at bar 76).
    def _snap_sec(t):
        b = round((t - grid.t0) / grid.bar_s)
        tb = grid.t0 + b * grid.bar_s
        return tb if abs(tb - t) <= 0.100 else t

    sections = [(nm, _snap_sec(a0), _snap_sec(a1))
                for (nm, a0, a1) in cfg["sections"]]         or [("song", 0.0, t_end)]

    for name in LANE_ORDER:
        r = [e["res_ms"] for e in lanes[name] if e["conf"] in ("high", "med")]
        print("    %-6s signed median residual %+6.1f ms (n=%d hi+med)"
              % (name, float(np.median(r)) if r else 0.0, len(r)))

    if args.dump_bars:
        a, b = [int(v) for v in args.dump_bars.split(":")]
        for name in LANE_ORDER:
            sel = [e for e in lanes[name] if a <= e["bar"] <= b]
            print("  -- %s (%d in bars %d..%d)" % (name, len(sel), a, b))
            for e in sel:
                print("     %8.3f  bar%3d.%02d  res %+6.1f ms  z %5.1f  "
                      "%s %s" % (e["t"], e["bar"], e["beat16"], e["res_ms"],
                                 e["z"], "".join(e["methods"]), e["conf"]))
        for name in LANE_ORDER:
            for lab, want in (("all", None), ("hi+med", ("high", "med"))):
                h = np.zeros(grid.steps_per_bar, dtype=int)
                for e in lanes[name]:
                    if want and e["conf"] not in want:
                        continue
                    if any(x <= e["t"] < y for (nm, x, y) in sections
                           if nm in cfg["drop_sections"]):
                        h[e["beat16"]] += 1
                print("  hist %-6s %-6s %s" % (name, lab, list(h)))

    # ── wub LFO ───────────────────────────────────────────────────────
    if "bass" in stems:
        wub_t = np.asarray([e["t"] for e in lanes["wub"]])
        lfo, lfo_bars = lfo_segments(stems["bass"], grid, wub_t, t_end,
                                     cfg["sections"])
    else:
        lfo, lfo_bars = [], {}

    # ── sections / coverage / density ─────────────────────────────────
    coverage = []
    for (nm, a, b) in sections:
        bars = (b - a) / grid.bar_s
        row = {"section": nm, "t0": a, "t1": b, "bars": round(bars, 2),
               "beats": round((b - a) / grid.beat_s, 1), "lanes": {}}
        tot = 0
        for name in LANE_ORDER:
            sel = [e for e in lanes[name] if a <= e["t"] < b]
            tot += len(sel)
            hi = sum(1 for e in sel if e["conf"] == "high")
            md = sum(1 for e in sel if e["conf"] == "med")
            row["lanes"][name] = {
                "n": len(sel),
                "per_bar": round(len(sel) / bars, 2) if bars > 0 else 0.0,
                "high": hi, "med": md, "low": len(sel) - hi - md,
                "offgrid": sum(1 for e in sel if e["offgrid"]),
                "off16": sum(1 for e in sel if e["off16"]),
                "mean_agree": round(
                    float(np.mean([e["agree"] for e in sel])), 2) if sel else 0.0,
                "strong": sum(1 for e in sel if e["lvl"] >= 0.6),
            }
        row["onsets_total"] = tot
        row["onsets_per_bar"] = round(tot / bars, 2) if bars > 0 else 0.0
        # beats touched by any lane — what L4 prices against
        first = int(math.floor((a - grid.t0) / grid.beat_s))
        last = int(math.ceil((b - grid.t0) / grid.beat_s))
        beats = set(range(first, last))
        touched = set()
        for name in LANE_ORDER:
            for e in lanes[name]:
                if a <= e["t"] < b:
                    touched.add(int(math.floor((e["t"] - grid.t0)
                                               / grid.beat_s)))
        touched &= beats
        row["beats_touched_pct"] = round(100.0 * len(touched)
                                         / max(1, len(beats)), 1)
        if "mix" in mm:
            row["madmom_mix_onsets"] = int(np.sum((mm["mix"] >= a)
                                                  & (mm["mix"] < b)))
        coverage.append(row)

    # ── landmark cross-checks ─────────────────────────────────────────
    checks = []

    def near(name, t, tol):
        arr = [e["t"] for e in lanes[name]]
        if not arr:
            return None
        d = min(arr, key=lambda x: abs(x - t))
        return d if abs(d - t) <= tol else None

    for t in cfg["impacts"]:
        best, who = None, None
        for name in ("kick", "wub", "snare", "lead"):
            d = near(name, t, 0.060)
            if d is not None and (best is None or abs(d - t) < abs(best - t)):
                best, who = d, name
        checks.append({
            "check": "impact %.3f s answered" % t,
            "pass": best is not None,
            "detail": ("%s at %.3f s (%+.0f ms)" % (who, best,
                                                    1000.0 * (best - t)))
            if best is not None else "no lane onset within 60 ms",
        })
    for t in cfg["pickups"]:
        best, who = None, None
        for name in LANE_ORDER:
            d = near(name, t, 0.060)
            if d is not None and (best is None or abs(d - t) < abs(best - t)):
                best, who = d, name
        checks.append({
            "check": "pickup %.3f s present" % t,
            "pass": best is not None,
            "detail": ("%s at %.3f s (%+.0f ms)" % (who, best,
                                                    1000.0 * (best - t)))
            if best is not None else "no lane onset within 60 ms",
        })
    for (s0, s1) in cfg["silences"]:
        inside = [(n, e["t"]) for n in LANE_ORDER for e in lanes[n]
                  if s0 <= e["t"] < s1]
        checks.append({
            "check": "verified gap %.3f-%.3f s stays empty" % (s0, s1),
            "pass": not inside,
            "detail": "clear" if not inside else str(inside[:5]),
        })
    if vocal_phrases and cfg["speech_landmarks"]:
        # 2.0 s tolerance because the annex itself documents one landmark
        # (226.662) as "the speech starts BEFORE the music falls away" — a
        # dominance measure cannot see a voice that is not yet dominant, and
        # the annex's own evidence puts dominance at 228.65 s.
        missed = [(t, k) for (t, k) in cfg["speech_landmarks"]
                  if not any(a - 2.0 <= t <= b + 2.0
                             for (a, b) in vocal_phrases)]
        checks.append({
            "check": "every verified speech landmark is covered by a "
                     "measured vocal-dominant phrase",
            "pass": not missed,
            "detail": ("all %d covered by %d measured phrases (%.1f s of "
                       "vocal-dominant audio)"
                       % (len(cfg["speech_landmarks"]), len(vocal_phrases),
                          sum(b - a for a, b in vocal_phrases)))
            if not missed else "uncovered: %s" % missed,
        })
        edge = []
        for (t, kind) in cfg["speech_landmarks"]:
            if kind not in ("speech_start", "speech_end"):
                continue
            d = min((min(abs(t - a), abs(t - b))
                     for (a, b) in vocal_phrases), default=99.0)
            edge.append((kind, t, round(d, 3)))
        worst = max((d for (_k, _t, d) in edge), default=0.0)
        checks.append({
            "check": "measured phrase edges land on the annex's "
                     "speech_start / speech_end landmarks",
            "pass": worst <= 2.0,
            "detail": "worst edge error %.3f s; %s" % (worst, edge),
        })
    # half-time law: beat 1 and beat 3 must be the busiest slots of the drop
    # bar in the drum lanes.  Stated as a MODAL-SLOT test, not an exclusivity
    # test — this track cracks on every beat, and the check must measure the
    # music rather than assume a textbook pattern.
    for lane in ("kick", "snare"):
        drops = [e for e in lanes[lane]
                 if any(a <= e["t"] < b for (nm, a, b) in sections
                        if nm in cfg["drop_sections"])]
        if drops:
            hist = np.zeros(grid.steps_per_bar, dtype=int)
            for e in drops:
                hist[e["beat16"]] += 1
            top = [int(v) for v in np.argsort(-hist)[:4]]
            checks.append({
                "check": "%s lane's busiest drop slots are the beats" % lane,
                "pass": bool(int(np.argmax(hist)) % 4 == 0),
                "detail": "modal slot %d; top 4 slots %s; on-beat share %.0f %%"
                          % (int(np.argmax(hist)), top,
                             100.0 * sum(hist[0::4]) / max(1, hist.sum())),
            })

    # ── the numbers the report is made of ─────────────────────────────
    # THE GROOVE MAP.  Median residual per 16th slot inside the drops: proof
    # that this is a transcription and not a grid generator, and a working
    # tool — an author who puts a tick on slot 9 needs to know the music sits
    # ~50 ms behind it there (8th-triplet territory) while slot 0 is exact.
    groove = {}
    for lane in LANE_ORDER:
        rows = {}
        for e in lanes[lane]:
            if not any(a <= e["t"] < b for (nm, a, b) in sections
                       if nm in cfg["drop_sections"]):
                continue
            rows.setdefault(e["beat16"], []).append(e["res_ms"])
        groove[lane] = {str(k): {"n": len(v),
                                 "median_res_ms": round(float(np.median(v)), 1)}
                        for k, v in sorted(rows.items())}

    metrics = {
        "song": tl["song"], "tag": tag,
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "grid": {"bpm": grid.bpm, "downbeat0_s": grid.t0,
                 "beat_period_s": grid.beat_s, "bar_s": grid.bar_s,
                 "steps_per_bar": grid.steps_per_bar, "step_s": grid.step_s},
        "methods": {
            "M1": ("band superflux on the raw mix (this file, %g fps, "
                   "per-lane 1024/2048 window)" % FPS),
            "M2": ("band superflux on the htdemucs stem (this file, %g fps)"
                   % FPS) if stems else "UNAVAILABLE (--no-demucs)",
            "M3": ("madmom CNNOnsetProcessor on the htdemucs stem "
                   "(.venv-mm, 100 fps)") if mm else "UNAVAILABLE",
            "M4": ("madmom CNNOnsetProcessor on the raw mix — referee only")
                  if "mix" in mm else "UNAVAILABLE",
        },
        "method_raw_counts": meth_counts,
        "level_gates_db": gates,
        "thresholds": {n: {k: LANES[n][k] for k in
                           ("z_abs", "z_rel", "level_drop", "min_sep_s",
                            "nfft")}
                       for n in LANE_ORDER},
        "lane_totals": {n: len(lanes[n]) for n in LANE_ORDER},
        "lane_confidence": {
            n: {
                "high": sum(1 for e in lanes[n] if e["conf"] == "high"),
                "med": sum(1 for e in lanes[n] if e["conf"] == "med"),
                "low": sum(1 for e in lanes[n] if e["conf"] == "low"),
                "mean_agree": round(float(np.mean([e["agree"]
                                                   for e in lanes[n]])), 3)
                if lanes[n] else 0.0,
                "agree3_pct": round(100.0 * sum(1 for e in lanes[n]
                                                if e["agree"] >= 3)
                                    / max(1, len(lanes[n])), 1),
                "offgrid": sum(1 for e in lanes[n] if e["offgrid"]),
                "offgrid_pct": round(100.0 * sum(1 for e in lanes[n]
                                                 if e["offgrid"])
                                     / max(1, len(lanes[n])), 1),
                "off16": sum(1 for e in lanes[n] if e["off16"]),
                "off16_pct": round(100.0 * sum(1 for e in lanes[n]
                                               if e["off16"])
                                   / max(1, len(lanes[n])), 1),
                "subdivisions": {k: sum(1 for e in lanes[n] if e["sub"] == k)
                                 for k in ("1/16", "1/12", "1/24", "1/32",
                                           "off")},
                "median_abs_sub_res_ms": round(float(np.median(
                    [abs(e["sub_res_ms"]) for e in lanes[n]])), 1)
                if lanes[n] else 0.0,
                "median_abs_res_ms": round(float(np.median(
                    [abs(e["res_ms"]) for e in lanes[n]])), 1)
                if lanes[n] else 0.0,
                "median_spread_ms": round(float(np.median(
                    [e["spread_ms"] for e in lanes[n]])), 1)
                if lanes[n] else 0.0,
                "rejected": len(rejects.get(n, [])),
            } for n in LANE_ORDER},
        "coverage": coverage,
        "landmark_checks": checks,
        "lfo_segments": lfo,
        "groove_map_drops": groove,
        "vocal_phrases": [{"t0": a, "t1": b} for (a, b) in vocal_phrases],
        "acappella_windows": [{"t0": a, "t1": b} for (a, b) in acap_win],
        "madmom_mix_total": int(len(mm.get("mix", []))),
    }

    outdir = ROOT / "logs" / "gate"
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / ("lanes_%s_metrics.json" % tag)).write_text(
        json.dumps(metrics, indent=1, default=_jsonable), encoding="utf-8")

    # ── click proof ───────────────────────────────────────────────────
    if not args.no_click:
        p = outdir / ("lanes_%s_click.wav" % tag)
        render_click(mix, lanes, grid, p, t_end)
        print("  click track -> %s" % p)

    # ── write the annex + the lane sheet ──────────────────────────────
    if not args.no_write:
        write_lanes(tl, tlp, lanes, lfo, grid, metrics, cfg)
        write_sheet(ROOT / cfg["sheet"], tl, lanes, lfo, grid, metrics,
                    sections, lfo_bars)
        print("  annex   -> %s" % tlp)
        print("  sheet   -> %s" % (ROOT / cfg["sheet"]))
    print("  metrics -> %s" % (outdir / ("lanes_%s_metrics.json" % tag)))

    bad = [c for c in checks if not c["pass"]]
    print("  landmark checks: %d/%d pass" % (len(checks) - len(bad),
                                             len(checks)))
    for c in bad:
        print("    FAIL %s — %s" % (c["check"], c["detail"]))
    return 0 if not bad else 1


# ══════════════════════════════════════════════════════════════════════
# writers
# ══════════════════════════════════════════════════════════════════════
def write_lanes(tl: dict, path: Path, lanes: dict, lfo, grid: Grid,
                metrics: dict, cfg: dict):
    """Additive: only tl['lanes'] is touched.  Landmarks are never altered."""
    nbars = int(math.ceil(grid.bar_of(float(tl["duration_s"]))))
    steps = {}
    for name in LANE_ORDER:
        rows = []
        for b in range(nbars):
            s, _extra = step_string(lanes[name], grid, b)
            rows.append(s)
        steps[name] = rows

    detail = {}
    for name in LANE_ORDER:
        ev = lanes[name]
        detail[name] = {
            "t":       [e["t"] for e in ev],
            "step":    [e["step"] for e in ev],
            "res_ms":  [e["res_ms"] for e in ev],
            "agree":   [e["agree"] for e in ev],
            "sub":     [e["sub"] for e in ev],
            "sub_res_ms": [e["sub_res_ms"] for e in ev],
            "conf":    ["hml".index(e["conf"][0]) for e in ev],
            "methods": ["".join(m[1] for m in e["methods"]) for e in ev],
            "z":       [e["z"] for e in ev],
            "db":      [e["db"] for e in ev],
            "lvl":     [e["lvl"] for e in ev],
            "offgrid": [1 if e["offgrid"] else 0 for e in ev],
            "off16":   [1 if e["off16"] else 0 for e in ev],
        }

    tl["lanes"] = {
        "schema": 1,
        "generated": metrics["generated"],
        "tool": "tools/transcribe_lanes.py",
        "normative": ("onset LANES for RL-BRIEF 4.7 / L5.  Times are RAW "
                      "onsets — author every hit to its t_s when `offgrid` "
                      "is set; the grid snap is beside it for the PATTERN "
                      "grammar."),
        "grid": metrics["grid"],
        "methods": metrics["methods"],
        "kick":  [e["t"] for e in lanes["kick"]],
        "snare": [e["t"] for e in lanes["snare"]],
        "wub":   [e["t"] for e in lanes["wub"]],
        "wub_lfo": lfo,
        "vocal": [e["t"] for e in lanes["vocal"]],
        "vocal_phrases": metrics["vocal_phrases"],
        "lead":  [e["t"] for e in lanes["lead"]],
        "detail": detail,
        "detail_key": {
            "t": "raw onset time (s) — the authored instant",
            "step": "grid step index from downbeat0 (16 per bar)",
            "res_ms": "raw - the 1/16 AUTHORING grid, ms",
            "sub": "finest authorable subdivision the onset sits on: "
                   "1/16 | 1/12 (8th triplet) | 1/24 (16th triplet) | "
                   "1/32 | off",
            "sub_res_ms": "raw - that subdivision, ms",
            "off16": "1 = more than %g ms off the 1/16 step, so the step "
                     "string places it approximately and the cue needs t_s"
                     % OFFGRID_MS,
            "agree": "how many of M1/M2/M3 detected it",
            "conf": "0 high (3/3), 1 med (2/3), 2 low (1 strong method)",
            "methods": "digits of the methods that fired, e.g. '123'",
            "z": "detector strength in local-MAD units (diagnostic only)",
            "db": "peak level of the lane's band in the 60 ms after the "
                  "attack — HOW BIG the hit is",
            "lvl": "db mapped 0..1 between the lane's level gate and its p98; "
                   "this is what the step string quantises into 1-9 / x",
            "offgrid": "1 = more than %g ms off EVERY authorable "
                       "subdivision — a genuinely dragged / pushed hit "
                       "(RL-BRIEF L11: author it to t_s)" % OFFGRID_MS,
        },
        "steps": steps,
        "steps_key": ("one 16-char PATTERN step-string per bar per lane, bar 0 "
                      "first. '.' rest; 'x' hit at the lane's `hit` value; "
                      "'1'-'9' scaled hit (the onset's `lvl`, i.e. its "
                      "measured loudness inside the lane); "
                      "'+' two onsets in one slot (32nd activity — see the "
                      "lane sheet's off-grid table)."),
        "coverage": metrics["coverage"],
        "confidence": metrics["lane_confidence"],
        "landmark_checks": metrics["landmark_checks"],
        "groove_map_drops": metrics["groove_map_drops"],
        "density_for_L4": {
            r["section"]: {"bars": r["bars"],
                           "onsets_per_bar": r["onsets_per_bar"],
                           "beats_touched_pct": r["beats_touched_pct"],
                           "kick_per_bar": r["lanes"]["kick"]["per_bar"],
                           "snare_per_bar": r["lanes"]["snare"]["per_bar"],
                           "wub_per_bar": r["lanes"]["wub"]["per_bar"]}
            for r in metrics["coverage"]},
    }
    # ADDITIVE, byte-for-byte: the annex's existing keys are re-dumped with
    # the indent they were written with, and the lanes block is spliced on as
    # the last key.  A diff of this file must show insertions ONLY — the
    # landmarks are verified evidence and nothing here may touch them.
    # It is a TEXT splice, not a re-serialisation: re-dumping the annex would
    # rewrite "t": 179.850 as 179.85 and put a formatting change on a line of
    # verified evidence.  Splicing keeps every pre-existing byte, and cutting
    # at the same marker makes a re-run idempotent.
    marker = ',\n  "lanes": '
    body = dump_compact(tl["lanes"], indent=2, level=1)
    raw = path.read_text(encoding="utf-8")
    i = raw.find(marker)
    if i >= 0:
        head = raw[:i]
    else:
        head = raw.rstrip()
        if not head.endswith("}"):
            raise ValueError("%s: not a JSON object" % path)
        head = head[:-1].rstrip().rstrip(",")
    path.write_text(head + marker + body + "\n}\n", encoding="utf-8")


def write_sheet(path: Path, tl: dict, lanes: dict, lfo, grid: Grid,
                metrics: dict, sections, lfo_bars: dict):
    nbars = int(math.ceil(grid.bar_of(float(tl["duration_s"]))))
    sec_of = {}
    for (nm, a, b) in sections:
        for bb in range(nbars):
            t = grid.t_of_step(bb * grid.steps_per_bar) + 0.030
            if a <= t < b:
                sec_of[bb] = nm
    lfo_of = {}
    for seg in lfo:
        for bb in range(seg["bars"][0], seg["bars"][1] + 1):
            lfo_of[bb] = seg["rate"]

    L = []
    A = L.append
    A("# INZO — %s · LANE SHEET" % tl["song"])
    A("")
    A("**Generated** %s by `tools/transcribe_lanes.py` · **grid** %.4f BPM, "
      "bar %.4f s, 1/16 %.4f s, downbeat0 %.4f s (verbatim from the annex, "
      "never re-estimated)."
      % (metrics["generated"], grid.bpm, grid.bar_s, grid.step_s, grid.t0))
    A("")
    A("This is the note-resolution transcription the choreography is authored "
      "against (RL-BRIEF §4.7, L5). Every step string below is directly "
      "copy-pasteable into a `lasers.pattern` cue's `steps` field.")
    A("")
    A("## How to read it")
    A("")
    A("| symbol | meaning |")
    A("|---|---|")
    A("| `.` | rest |")
    A("| `x` | full hit at the lane's `hit` value (`lvl` >= 0.85) |")
    A("| `1`–`9` | scaled hit — `base + (hit − base)·n/9`, n = the onset's "
      "measured LOUDNESS `lvl` (its band level between the lane's gate and "
      "its p98), not the detector's excitement |")
    A("| `+` | **two onsets in one 16th slot** — 32nd activity; the exact "
      "times are in §4 |")
    A("")
    A("A bar row is 16 characters = one bar of 4/4 at 90 BPM. Column 0 is the "
      "downbeat, column 8 is beat 3 (the half-time snare).")
    A("")
    A("**Off-grid law (RL-BRIEF L11).** Any onset whose residual exceeds "
      "%g ms is authored to `at.t_s`, not to the step. Those are listed per "
      "bar in §4 and flagged `offgrid` in the annex." % OFFGRID_MS)
    A("")

    A("## 1. Method agreement — what you are trusting")
    A("")
    for k in ("M1", "M2", "M3", "M4"):
        A("* **%s** — %s" % (k, metrics["methods"][k]))
    A("")
    A("An onset is published only when ≥ 2 of M1/M2/M3 fire within %d ms. "
      "M1 and M3 share no code and no pre-processing." % int(AGREE_TOL_S * 1000))
    A("")
    A("| lane | published | 3/3 high | 2/3 med | 1 strong (low) | mean agree | "
      "3/3 % | median inter-method spread | median &#124;res&#124; vs 1/16 | "
      "off the 1/16 step | truly off-grid | rejected |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for n in LANE_ORDER:
        c = metrics["lane_confidence"][n]
        A("| **%s** | %d | %d | %d | %d | %.2f | %.1f | %.1f ms | %.1f ms | "
          "%d (%.1f %%) | %d (%.1f %%) | %d |"
          % (n, metrics["lane_totals"][n], c["high"], c["med"], c["low"],
             c["mean_agree"], c["agree3_pct"], c["median_spread_ms"],
             c["median_abs_res_ms"], c["off16"], c["off16_pct"],
             c["offgrid"], c["offgrid_pct"], c["rejected"]))
    A("")
    A("**Where the notes actually sit.** A hit on a 32nd is 42 ms off the 1/16 "
      "grid by construction — that is a subdivision, not sloppiness. The "
      "`sub` column below is the finest authorable position each onset "
      "matches (1/64 is never a candidate: RL-fixture-envelope §3.6). "
      "\"Truly off-grid\" above means off EVERY one of them — those are the "
      "hits RL-BRIEF L11 wants authored to `at.t_s`.")
    A("")
    A("| lane | on 1/16 | on 1/12 (8th T) | on 1/24 (16th T) | on 1/32 | "
      "off everything | median &#124;res&#124; vs its own subdivision |")
    A("|---|---|---|---|---|---|---|")
    for n in LANE_ORDER:
        c = metrics["lane_confidence"][n]
        sd = c["subdivisions"]
        A("| %s | %d | %d | %d | %d | %d | %.1f ms |"
          % (n, sd["1/16"], sd["1/12"], sd["1/24"], sd["1/32"], sd["off"],
             c["median_abs_sub_res_ms"]))
    A("")
    A("| lane | role in the lane map (RL-BRIEF L5) | raw detections M1 / M2 / M3 |")
    A("|---|---|---|")
    for n in LANE_ORDER:
        mc = metrics["method_raw_counts"].get(n, {})
        A("| %s | %s | %d / %d / %d |"
          % (n, LANES[n]["role"], mc.get("M1", 0), mc.get("M2", 0),
             mc.get("M3", 0)))
    A("")

    A("## 2. Landmark cross-checks (the annex wins, always)")
    A("")
    A("| check | result | detail |")
    A("|---|---|---|")
    for c in metrics["landmark_checks"]:
        A("| %s | %s | %s |" % (c["check"], "PASS" if c["pass"] else "**FAIL**",
                                c["detail"]))
    A("")

    A("## 3. Coverage and density per section (what L4 is priced against)")
    A("")
    A("| section | t0 | bars | onsets | onsets/bar | beats touched | kick/bar | "
      "snare/bar | wub/bar | vocal/bar | lead/bar | mean agree |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in metrics["coverage"]:
        ag = [r["lanes"][n]["mean_agree"] for n in LANE_ORDER
              if r["lanes"][n]["n"]]
        A("| %s | %.3f | %.1f | %d | %.2f | %.1f %% | %.2f | %.2f | %.2f | "
          "%.2f | %.2f | %.2f |"
          % (r["section"], r["t0"], r["bars"], r["onsets_total"],
             r["onsets_per_bar"], r["beats_touched_pct"],
             r["lanes"]["kick"]["per_bar"], r["lanes"]["snare"]["per_bar"],
             r["lanes"]["wub"]["per_bar"], r["lanes"]["vocal"]["per_bar"],
             r["lanes"]["lead"]["per_bar"],
             float(np.mean(ag)) if ag else 0.0))
    A("")
    A("### 3.1 wub LFO rate segments (RL-BRIEF L7e — the size lane must follow "
      "these)")
    A("")
    A("| bars | t0 | t1 | rate | onsets | confidence |")
    A("|---|---|---|---|---|---|")
    for s in lfo:
        A("| %d–%d | %.3f | %.3f | **%s** | %d | %s |"
          % (s["bars"][0], s["bars"][1], s["t0"], s["t1"], s["rate"],
             s["onsets"], s["confidence"]))
    A("")

    A("## 4. The groove map — where the notes actually sit")
    A("")
    A("Median residual (raw − 1/16 step) per 16th slot, drops only. Slot 0/4/"
      "8/12 are the beats. A large residual on an off-slot is the track's own "
      "feel, not detector noise: this drop leans on 8th triplets (the 1/12 "
      "column in §1) and the odd slots pull tens of milliseconds. **Author a "
      "tick on one of those slots to `t_s`, not to the step.**")
    A("")
    A("| lane | " + " | ".join(str(i) for i in range(grid.steps_per_bar))
      + " |")
    A("|---" * (grid.steps_per_bar + 1) + "|")
    for lane in LANE_ORDER:
        row = metrics["groove_map_drops"].get(lane, {})
        cells = []
        for i in range(grid.steps_per_bar):
            d = row.get(str(i))
            cells.append("%+d<br>n=%d" % (round(d["median_res_ms"]), d["n"])
                         if d else "·")
        A("| %s | %s |" % (lane, " | ".join(cells)))
    A("")

    A("## 5. The bars")
    A("")
    A("Bars are numbered from the annex's downbeat0. `LFO` is the wub rate in "
      "force for that bar.")
    A("")
    cur = None
    for b in range(nbars):
        nm = sec_of.get(b, "-")
        if nm != cur:
            cur = nm
            A("")
            A("### %s" % nm)
            A("")
            A("```")
            A("bar    t0       lane   0123456789abcdef   LFO")
            A("```")
            A("")
        rows, extras = [], []
        any_hit = False
        for n in LANE_ORDER:
            s, ex = step_string(lanes[n], grid, b)
            rows.append((n, s))
            extras.extend([(n, st, o) for (st, o) in ex])
            if s.strip("."):
                any_hit = True
        offg = [(n, e) for n in LANE_ORDER for e in lanes[n]
                if e["bar"] == b and e["off16"]]
        if not any_hit and not offg:
            continue
        A("```")
        t0 = grid.t_of_step(b * grid.steps_per_bar)
        for i, (n, s) in enumerate(rows):
            head = ("%-6d %-8.3f" % (b, t0)) if i == 0 else (" " * 15)
            lfo_tag = ("  %s" % lfo_of.get(b, "")) if i == 0 else ""
            A("%s %-6s %s%s" % (head, n, s, lfo_tag))
        A("```")
        if offg or extras:
            bits = []
            for (n, e) in offg:
                bits.append("%s@%.3f s (step %d, %+.0f ms vs 1/16; sits on "
                            "%s %+.0f ms) — author to t_s"
                            % (n, e["t"], e["beat16"], e["res_ms"],
                               e["sub"], e["sub_res_ms"]))
            for (n, st, o) in extras:
                bits.append("%s 2nd onset in slot %d @%.3f s" % (n, st, o["t"]))
            A("")
            A("> " + "; ".join(bits))
        A("")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
