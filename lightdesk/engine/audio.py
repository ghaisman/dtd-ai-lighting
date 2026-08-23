"""
lightdesk/engine/audio.py — the audio service (LIGHTDESK.md §7.2 – §7.4).

Three products, all built once per song and cached:

  1. **The min/max peak pyramid.** Eight levels, finest bin 64 samples
     (1.45 ms at 44.1 kHz), coarsest 8192, derived level by level so level
     k+1 is exactly the min-of-mins and max-of-maxes of level k. The client
     fetches the level matching its zoom and draws it onto a BACKING canvas
     when the view range changes, never per frame (§7.4).

  2. **Per-band energy, for frequency-coloured drawing.** Not Serato's
     crossovers — the bands the LAW measures, read live from
     `tools.transcribe_lanes.LANES`: kick 30–110 Hz, snare 180–450 Hz +
     2–8 kHz, wub 90–300 Hz, vocal 300–3500 Hz, lead 1200–6000 Hz. The
     colour on screen must be the band the metric counts, or the picture
     teaches the wrong lesson — and because the lane colours and the
     waveform colours are the same colours, a designer sees the low-band
     spike and the kick lane tick in one glance.

  3. **The stem pyramids**, from the cache `tools/transcribe_lanes.py`
     already writes: `logs/cache/stems/<tag>/{bass,drums,other,vocals}.npy`,
     mono float32 at 44.1 kHz. MEMMAPPED, never decoded in the browser, and
     **never produced by a second separator** — the optional separation job
     calls `transcribe_lanes.separate()` itself, in a subprocess, writing
     the same cache. A second separator is a second truth (§4.3.7).

Everything is served as compact BINARY. A 268 s song at level 0 is 184 k
bins; as JSON that is ~4 MB of decimal digits, as Int16 pairs it is 736 kB.
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from lightdesk import paths
from lightdesk.engine import session
from lightdesk.errors import NotFound, Refused

session.setup()

import config as cfg                                          # noqa: E402

SR = int(getattr(cfg, "SAMPLE_RATE", 44100))

# The pyramid. `BASE_BIN` is the finest bin in samples; eight levels of
# doubling put the coarsest at 8192 (186 ms), which is one pixel per bin on
# a whole-song overview at 1440 px.
BASE_BIN = 64
LEVELS = 8
# Band energy is computed on an STFT, so its finest bin is the hop, not 64
# samples. 512 samples is 11.6 ms — far finer than a colour is legible, and
# the same hop `config.HOP_SIZE` publishes.
BAND_HOP = int(getattr(cfg, "HOP_SIZE", 512))
BAND_NFFT = 2048
BAND_LEVELS = 8

PEAK_CACHE_VERSION = 3
STEMS = ("drums", "bass", "vocals", "other")


# ══════════════════════════════════════════════════════════════════════
# The lane bands — read from the tool that owns them (§7.3)
# ══════════════════════════════════════════════════════════════════════
def lane_bands() -> dict:
    """`{lane: [(lo_hz, hi_hz), …]}` from `tools.transcribe_lanes.LANES`.

    Reading the table is not running the detector: the module's import is
    a table and some function definitions, measured at 0.12 s. If it cannot
    import, the waveform draws monochrome and says so — never with invented
    crossovers.
    """
    try:
        if str(paths.ROOT) not in sys.path:
            sys.path.insert(0, str(paths.ROOT))
        import tools.transcribe_lanes as tl                # noqa: WPS433
        out = {}
        for name in getattr(tl, "LANE_ORDER", ()) or sorted(tl.LANES):
            row = tl.LANES.get(name) or {}
            out[name] = [tuple(float(x) for x in b)
                         for b in (row.get("mix_bands") or [])]
        return out
    except Exception:                                      # noqa: BLE001
        return {}


def lane_roles() -> dict:
    try:
        if str(paths.ROOT) not in sys.path:
            sys.path.insert(0, str(paths.ROOT))
        import tools.transcribe_lanes as tl                # noqa: WPS433
        return {k: str(v.get("role", "")) for k, v in tl.LANES.items()}
    except Exception:                                      # noqa: BLE001
        return {}


# ══════════════════════════════════════════════════════════════════════
# Decode
# ══════════════════════════════════════════════════════════════════════
def wav_path(name) -> Path:
    p = paths.wav_path(name)
    if not p.exists():
        raise NotFound("%s is not in music/. The browser cannot browse disk "
                       "and must not: the pipeline requires the WAV to be in "
                       "music/ and indexed by songbrain.build_db (§7.1)."
                       % paths.rel(p))
    return p


def info(name) -> dict:
    import soundfile as sf
    p = wav_path(name)
    with sf.SoundFile(str(p)) as fh:
        n, sr, ch = len(fh), int(fh.samplerate), int(fh.channels)
        subtype = fh.subtype
    st = p.stat()
    return {"name": p.name, "path": paths.rel(p), "frames": n,
            "sample_rate": sr, "channels": ch, "subtype": subtype,
            "duration_s": round(n / float(sr), 6),
            "bytes": st.st_size, "mtime": st.st_mtime,
            "stamp": _stamp(p)}


def _stamp(p: Path) -> str:
    st = p.stat()
    return "%d:%d" % (int(st.st_size), int(st.st_mtime))


def read_mono(p: Path) -> tuple:
    """(float32 mono, sr). One decode, once, at build time — the browser
    decodes the mix itself for playback (§7.2) and never sees this array."""
    import soundfile as sf
    x, sr = sf.read(str(p), dtype="float32", always_2d=True)
    mono = x.mean(axis=1) if x.shape[1] > 1 else x[:, 0]
    return np.ascontiguousarray(mono, dtype=np.float32), int(sr)


# ══════════════════════════════════════════════════════════════════════
# The peak pyramid
# ══════════════════════════════════════════════════════════════════════
def build_peaks(x: np.ndarray) -> list:
    """Eight (min, max) int16 arrays. Level k+1 is derived from level k, so
    the pyramid is exactly consistent: a peak visible at any zoom is a peak
    that is really in the samples."""
    out = []
    lo, hi = None, None
    for lvl in range(LEVELS):
        if lvl == 0:
            n = len(x) // BASE_BIN
            if n == 0:
                blk = x.reshape(1, -1) if len(x) else np.zeros((1, 1), "f4")
                lo, hi = blk.min(axis=1), blk.max(axis=1)
            else:
                blk = x[: n * BASE_BIN].reshape(n, BASE_BIN)
                lo, hi = blk.min(axis=1), blk.max(axis=1)
                tail = x[n * BASE_BIN:]
                if len(tail):
                    lo = np.append(lo, tail.min())
                    hi = np.append(hi, tail.max())
        else:
            m = len(lo) // 2
            if m == 0:
                out.append((_i16(lo), _i16(hi)))
                for _ in range(lvl + 1, LEVELS):
                    out.append((_i16(lo), _i16(hi)))
                return out
            odd = len(lo) % 2
            a, b = lo[: m * 2].reshape(m, 2), hi[: m * 2].reshape(m, 2)
            nlo, nhi = a.min(axis=1), b.max(axis=1)
            if odd:
                nlo = np.append(nlo, lo[-1])
                nhi = np.append(nhi, hi[-1])
            lo, hi = nlo, nhi
        out.append((_i16(lo), _i16(hi)))
    return out


def _i16(v: np.ndarray) -> np.ndarray:
    return np.clip(np.asarray(v, np.float32) * 32767.0,
                   -32768, 32767).astype("<i2")


# ══════════════════════════════════════════════════════════════════════
# Per-band energy
# ══════════════════════════════════════════════════════════════════════
def build_bands(x: np.ndarray, sr: int, bands: dict) -> tuple:
    """(uint8 [n_frames, n_lanes], lane order).

    A chunked STFT: 2048-point Hann frames at a 512 hop, per-lane energy
    summed over the lane's own bins, then dB, then mapped onto 0..255 over
    an 80 dB window. Chunked because the whole spectrogram of a 268 s track
    is 190 MB of complex64 and there is no reason to hold it.
    """
    lanes = [k for k in bands if bands[k]]
    if not lanes or len(x) < BAND_NFFT:
        return np.zeros((0, len(lanes)), np.uint8), lanes
    win = np.hanning(BAND_NFFT).astype(np.float32)
    freqs = np.fft.rfftfreq(BAND_NFFT, 1.0 / float(sr))
    masks = []
    for k in lanes:
        m = np.zeros(len(freqs), bool)
        for lo, hi in bands[k]:
            m |= (freqs >= lo) & (freqs < hi)
        masks.append(m)
    n_frames = 1 + (len(x) - BAND_NFFT) // BAND_HOP
    out = np.zeros((n_frames, len(lanes)), np.float32)
    step = 4096
    for f0 in range(0, n_frames, step):
        f1 = min(n_frames, f0 + step)
        idx = (np.arange(f0, f1)[:, None] * BAND_HOP
               + np.arange(BAND_NFFT)[None, :])
        frames = x[idx] * win
        mag = np.abs(np.fft.rfft(frames, axis=1)).astype(np.float32)
        p = mag * mag
        for j, m in enumerate(masks):
            out[f0:f1, j] = p[:, m].sum(axis=1)
    db = 10.0 * np.log10(out + 1e-12)
    # 0..255 over an 80 dB window ending at the track's own loudest band —
    # a fixed absolute scale would make a quiet master invisible and a
    # per-frame normaliser would erase the dynamics the laws measure.
    top = float(np.percentile(db, 99.9)) if db.size else 0.0
    u8 = np.clip((db - (top - 80.0)) * (255.0 / 80.0), 0, 255).astype(np.uint8)
    return u8, lanes


def decimate_bands(u8: np.ndarray, level: int) -> np.ndarray:
    """Coarser band levels take the MAX, never the mean — a one-frame
    strobe pop must not be averaged away (the same reducer rule §8.2 sets
    for the frame packs)."""
    n = 1 << int(level)
    if n <= 1 or u8.shape[0] == 0:
        return u8
    m = u8.shape[0] // n
    if m == 0:
        return u8.max(axis=0, keepdims=True)
    head = u8[: m * n].reshape(m, n, u8.shape[1]).max(axis=1)
    tail = u8[m * n:]
    if tail.shape[0]:
        head = np.vstack([head, tail.max(axis=0, keepdims=True)])
    return head


# ══════════════════════════════════════════════════════════════════════
# The cache
# ══════════════════════════════════════════════════════════════════════
def cache_dir(tag: str) -> Path:
    return paths.STEM_CACHE / str(tag)


def peaks_path(tag: str) -> Path:
    return cache_dir(tag) / "peaks.npz"


def stem_paths(tag: str) -> dict:
    d = cache_dir(tag)
    return {s: d / (s + ".npy") for s in STEMS}


def have_stems(tag: str) -> dict:
    return {s: p.exists() for s, p in stem_paths(tag).items()}


def _npz_for(source: str, tag: str, x: np.ndarray, sr: int) -> dict:
    bands = lane_bands()
    pyr = build_peaks(x)
    u8, lanes = build_bands(x, sr, bands)
    out = {"%s_min_%d" % (source, i): a for i, (a, _b) in enumerate(pyr)}
    out.update({"%s_max_%d" % (source, i): b for i, (_a, b) in enumerate(pyr)})
    out["%s_bands" % source] = u8
    return {"arrays": out, "lanes": lanes, "n": len(x), "sr": sr}


def build_cache(name, tag: str, *, job=None, force: bool = False) -> dict:
    """Build (or reuse) `logs/cache/stems/<tag>/peaks.npz` for the mix and
    every stem that exists."""
    p = wav_path(name)
    out = peaks_path(tag)
    stamp = _stamp(p)
    if out.exists() and not force:
        try:
            with np.load(str(out), allow_pickle=False) as z:
                meta = json.loads(str(z["meta"][0]))
            if (meta.get("stamp") == stamp
                    and int(meta.get("version", 0)) == PEAK_CACHE_VERSION):
                return meta
        except (OSError, ValueError, KeyError):
            pass
    if job:
        job.progress(2, "decoding %s" % p.name)
    x, sr = read_mono(p)
    arrays: dict = {}
    meta = {"version": PEAK_CACHE_VERSION, "stamp": stamp, "tag": tag,
            "wav": paths.rel(p), "sr": sr, "frames": int(len(x)),
            "duration_s": round(len(x) / float(sr), 6),
            "base_bin": BASE_BIN, "levels": LEVELS,
            "band_hop": BAND_HOP, "band_nfft": BAND_NFFT,
            "band_levels": BAND_LEVELS,
            "bands": {k: [list(b) for b in v]
                      for k, v in lane_bands().items()},
            "roles": lane_roles(), "sources": {}, "built": time.time()}
    if job:
        job.progress(10, "mix: peaks + bands")
    built = _npz_for("mix", tag, x, sr)
    arrays.update(built["arrays"])
    meta["sources"]["mix"] = {"lanes": built["lanes"], "sr": sr,
                              "frames": int(len(x)),
                              "duration_s": round(len(x) / float(sr), 6),
                              "n_bins": [len(arrays["mix_min_%d" % i])
                                         for i in range(LEVELS)],
                              "n_band_frames":
                                  int(arrays["mix_bands"].shape[0])}
    stems = stem_paths(tag)
    live = [s for s in STEMS if stems[s].exists()]
    for i, s in enumerate(live):
        if job:
            job.progress(20 + 70.0 * i / max(1, len(live)), "stem %s" % s)
        try:
            y = np.load(str(stems[s]), mmap_mode="r")
            y = np.ascontiguousarray(np.asarray(y, np.float32))
        except (OSError, ValueError):
            continue
        # THE STEMS ARE NOT AT THE MIX'S RATE. `transcribe_lanes.separate`
        # resamples every htdemucs source to `config.SAMPLE_RATE` (44100)
        # and caches it there, while this WAV is 48 kHz. Recording one `sr`
        # for the whole cache would put every stem waveform 8.8 % off the
        # ruler — visible as drift, invisible as a bug.
        b = _npz_for(s, tag, y, SR)
        arrays.update(b["arrays"])
        meta["sources"][s] = {"lanes": b["lanes"], "sr": SR,
                              "frames": int(len(y)),
                              "duration_s": round(len(y) / float(SR), 6),
                              "n_bins": [len(arrays["%s_min_%d" % (s, k)])
                                         for k in range(LEVELS)],
                              "n_band_frames":
                                  int(arrays["%s_bands" % s].shape[0])}
    out.parent.mkdir(parents=True, exist_ok=True)
    arrays["meta"] = np.array([json.dumps(meta)])
    if job:
        job.progress(95, "writing %s" % paths.rel(out))
    np.savez_compressed(str(out), **arrays)
    return meta


def cache_meta(tag: str) -> dict:
    p = peaks_path(tag)
    if not p.exists():
        return {}
    try:
        with np.load(str(p), allow_pickle=False) as z:
            return json.loads(str(z["meta"][0]))
    except (OSError, ValueError, KeyError):
        return {}


# ══════════════════════════════════════════════════════════════════════
# Serving — compact binary
# ══════════════════════════════════════════════════════════════════════
PEAKS_MAGIC = b"LDPK"
BANDS_MAGIC = b"LDBD"


def peaks_blob(tag: str, source: str, level: int, i0: int = 0,
               i1: int = -1) -> bytes:
    """`LDPK` | u16 version | u16 level | u32 bin_samples | u32 sr |
    u32 i0 | u32 n | then n pairs of little-endian int16 (min, max).

    The header is 24 bytes and carries everything needed to place the bins
    on the ruler without a second request.
    """
    p = peaks_path(tag)
    if not p.exists():
        raise NotFound("no peak cache for %r — build it first "
                       "(POST /api/audio/build)" % tag)
    level = max(0, min(LEVELS - 1, int(level)))
    with np.load(str(p), allow_pickle=False) as z:
        key_lo, key_hi = "%s_min_%d" % (source, level), \
            "%s_max_%d" % (source, level)
        if key_lo not in z:
            raise NotFound("no source %r in the peak cache for %r "
                           "(have: %s)"
                           % (source, tag,
                              ", ".join(sorted({k.split("_")[0]
                                                for k in z.files
                                                if k != "meta"}))))
        lo = np.asarray(z[key_lo])
        hi = np.asarray(z[key_hi])
        meta = json.loads(str(z["meta"][0]))
    n_all = len(lo)
    i0 = max(0, min(n_all, int(i0)))
    i1 = n_all if int(i1) < 0 else max(i0, min(n_all, int(i1)))
    lo, hi = lo[i0:i1], hi[i0:i1]
    inter = np.empty(len(lo) * 2, "<i2")
    inter[0::2] = lo
    inter[1::2] = hi
    src_sr = int(((meta.get("sources") or {}).get(source)
                  or {}).get("sr", meta.get("sr", SR)))
    head = PEAKS_MAGIC + struct.pack("<HHIIII", 1, level,
                                     BASE_BIN << level, src_sr, i0, len(lo))
    return head + inter.tobytes()


def bands_blob(tag: str, source: str, level: int, i0: int = 0,
               i1: int = -1) -> bytes:
    """`LDBD` | u16 version | u16 level | u32 hop_samples | u32 sr |
    u32 i0 | u32 n | u16 n_lanes | then n * n_lanes uint8, lane-major per
    frame. The lane ORDER is in the cache meta (`sources.<src>.lanes`)."""
    p = peaks_path(tag)
    if not p.exists():
        raise NotFound("no peak cache for %r — build it first "
                       "(POST /api/audio/build)" % tag)
    with np.load(str(p), allow_pickle=False) as z:
        key = "%s_bands" % source
        if key not in z:
            raise NotFound("no band energy for source %r in %r"
                           % (source, tag))
        u8 = np.asarray(z[key])
        meta = json.loads(str(z["meta"][0]))
    level = max(0, min(BAND_LEVELS - 1, int(level)))
    dec = decimate_bands(u8, level)
    n_all = dec.shape[0]
    i0 = max(0, min(n_all, int(i0)))
    i1 = n_all if int(i1) < 0 else max(i0, min(n_all, int(i1)))
    dec = dec[i0:i1]
    src_sr = int(((meta.get("sources") or {}).get(source)
                  or {}).get("sr", meta.get("sr", SR)))
    head = BANDS_MAGIC + struct.pack("<HHIIIIH", 1, level,
                                     BAND_HOP << level, src_sr, i0,
                                     dec.shape[0],
                                     int(dec.shape[1] if dec.ndim > 1
                                         else 0))
    return head + np.ascontiguousarray(dec, np.uint8).tobytes()


# ══════════════════════════════════════════════════════════════════════
# The stem separation job (§7.4) — the SAME separator, in a subprocess
# ══════════════════════════════════════════════════════════════════════
_SEPARATE_DRIVER = r'''
import sys, json
sys.path.insert(0, %(root)r)
from pathlib import Path
import tools.transcribe_lanes as tl
wav = Path(%(wav)r)
cache = Path(%(cache)r)
print("separator: tools.transcribe_lanes.separate (htdemucs) ->", cache,
      flush=True)
out = tl.separate(wav, cache, force=%(force)r)
print(json.dumps({"stems": sorted(out), "cache": str(cache),
                  "samples": {k: int(len(v)) for k, v in out.items()}}),
      flush=True)
'''


def separate_command(name, tag: str, force: bool = False) -> list:
    """The command that produces the stems.

    It calls `tools.transcribe_lanes.separate()` — the tool's OWN function,
    in the repo's own `.venv` (demucs 4.0.1 + torch 2.12.0+cpu live there;
    `.venv-mm` is the madmom sidecar and is not involved), writing the same
    `logs/cache/stems/<tag>/` cache the tool reads back. That is not a
    second separator; it is literally the same code, run out of process so
    torch never lives in the desk.
    """
    from lightdesk.engine import annex as annex_mod
    p = wav_path(name)
    src = _SEPARATE_DRIVER % {"root": str(paths.ROOT), "wav": str(p),
                              "cache": str(cache_dir(tag)),
                              "force": bool(force)}
    return [annex_mod.python_exe(), "-c", src]


def run_separate(job, name, tag: str, force: bool = False) -> dict:
    """htdemucs on CPU, 2–4 minutes per song, cached forever after."""
    try:
        import demucs                                      # noqa: F401,WPS433
    except Exception as e:                                 # noqa: BLE001
        raise Refused("demucs is not importable in this venv (%s). Stem "
                      "lanes are OPTIONAL (§7.4) and the mix waveform is "
                      "unaffected." % e, kind="no_demucs") from None
    cmd = separate_command(name, tag, force)
    job.emit("$ %s -c <separate driver>  (htdemucs, CPU, ~2-4 min)"
             % cmd[0])
    job.progress(3, "htdemucs")
    t0 = time.time()
    proc = subprocess.Popen(cmd, cwd=str(paths.ROOT), stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", bufsize=1,
                            env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    last = ""
    try:
        for line in proc.stdout:                           # noqa: WPS440
            job.emit(line)
            last = line.strip() or last
            if job.cancelled():
                proc.terminate()
                break
    finally:
        rc = proc.wait()
    if rc != 0:
        raise Refused("htdemucs failed (rc %d): %s" % (rc, last[:200]),
                      kind="separate_failed")
    job.progress(70, "peak pyramids for the stems")
    meta = build_cache(name, tag, job=job, force=True)
    return {"ok": True, "elapsed_s": round(time.time() - t0, 1),
            "stems": have_stems(tag), "cache": meta}
