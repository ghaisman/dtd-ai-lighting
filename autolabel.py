r"""
autolabel.py — offline teacher pipeline: turn any audio into training data.

Solves the label-quality ceiling of hand tapping. Instead of trusting human
timing (±30-80 ms jitter, wrong-transient snaps on full mixes), this pipeline:

  1. separates the DRUM STEM with demucs (htdemucs) — on an isolated drum
     track the kick band contains only kicks, the high band only hats/cymbals;
  2. extracts kick/hat onsets from the stem with non-causal peak-picking
     (offline = we may look at future frames; labels land sample-accurate);
  3. runs beat_this (near-SOTA transformer) on the full mix for a beat +
     downbeat grid — stored for BeatClock evaluation and bar training;
  4. writes each file as an auto-session into training_data/ — the FULL MIX
     as audio (the student must learn from mixes, not stems) with the
     stem-derived labels. train_model.py consumes them unchanged.

Usage:
    python autolabel.py path\to\music\folder            # batch a folder
    python autolabel.py song1.mp3 song2.wav             # specific files
    python autolabel.py --sessions                      # teacher-label the
                                                        #   already-recorded
                                                        #   collector sessions
    python autolabel.py --no-beats <...>                # skip beat_this
    python autolabel.py --resalience                    # re-clip salience from
                                                        #   the cached stem flux
                                                        #   (no demucs, seconds)

CPU-only is fine: htdemucs runs ~1-3 min per song; it's a batch job, not live.
First run downloads model weights (~80 MB demucs, ~80 MB beat_this).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
from scipy.ndimage import median_filter

import config as cfg
from beatnet.align import band_flux
from beatnet.features import MelExtractor
from beatnet.library import Library

# Windows consoles/redirects default to cp1252; song filenames are UTF-8
# (artist names with any non-Latin-1 char crash bare print()). Force UTF-8.
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

AUDIO_EXTS = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aiff", ".aif", ".opus"}
MIN_DURATION_S = 30.0


# ──────────────────────────────────────────────────────────────────────
# Offline (non-causal) onset extraction from a clean drum stem
# ──────────────────────────────────────────────────────────────────────
def offline_peaks(flux: np.ndarray, frame_rate: float,
                  refractory_s: float, sensitivity: float = 2.0,
                  win_s: float = 2.0) -> list[int]:
    """
    Peak-pick a flux curve with future context (offline only!).

    threshold = rolling_median + sensitivity × rolling_MAD over ±win_s.
    A frame is an onset if it's above threshold, a local max over ±2 frames,
    and clears the refractory gap (enforced left-to-right; stems are clean
    enough that greedy ordering is fine).
    """
    n = flux.shape[0]
    if n == 0:
        return []
    win = max(5, int(win_s * frame_rate) | 1)        # odd-sized window
    med = median_filter(flux, size=win, mode="nearest")
    mad = median_filter(np.abs(flux - med), size=win, mode="nearest")
    thr = med + sensitivity * np.maximum(mad, 1e-6)

    refr = max(1, int(round(refractory_s * frame_rate)))
    peaks: list[int] = []
    last = -10 ** 9
    for t in range(n):
        if flux[t] <= thr[t]:
            continue
        lo, hi = max(0, t - 2), min(n, t + 3)
        if flux[t] < np.max(flux[lo:hi]):
            continue
        if t - last < refr:
            # Keep the stronger of the colliding peaks.
            if peaks and flux[t] > flux[peaks[-1]]:
                peaks[-1] = t
                last = t
            continue
        peaks.append(t)
        last = t
    return peaks


def salience(flux: np.ndarray, peaks: list[int]) -> list[float]:
    """
    Per-onset salience in [SALIENCE_FLOOR, 1.0]: peak flux relative to the
    song's P95 peak flux. Strong hits (the ones lights should commit to) get
    ~1.0; ghost notes and feathered jazz kicks get fractional weight. There is
    no clean noise floor in the flux continuum (measured), so instead of
    *dropping* weak onsets we *weight* them — the student learns a
    salience-shaped probability and the runtime threshold picks the operating
    point.

    The floor was 0.25 until v3. R5 measured that it pinned 65.5% of kick and
    56.4% of hat labels EXACTLY at 0.25 — two thirds of the library's labels
    had their gradation destroyed, and the flat plateau then collided with the
    trainer's `> 0.5` positive test (see cfg.SALIENCE_TRUTH_MIN and TRAINING.md
    "Salience semantics"). 0.05 restores the continuum; nothing is dropped.
    """
    if not peaks:
        return []
    floor = float(getattr(cfg, "SALIENCE_FLOOR", 0.05))
    vals = flux[np.asarray(peaks)]
    ref = float(np.percentile(vals, 95)) + 1e-9
    return [float(np.clip(v / ref, floor, 1.0)) for v in vals]


def teacher_labels(drums_mono: np.ndarray, extractor: MelExtractor
                   ) -> tuple[dict[str, list[int]], dict[str, list[float]],
                              dict[str, np.ndarray]]:
    """Labels + per-onset strengths + raw flux curves from a drum stem."""
    mel = extractor.melgram_from_audio(drums_mono)
    frame_rate = extractor.sr / extractor.hop
    flux = {
        "kick": band_flux(mel, extractor.band_bins(cfg.KICK_FREQ_LO,
                                                   cfg.KICK_FREQ_HI)),
        "hat": band_flux(mel, extractor.band_bins(cfg.HAT_FREQ_LO,
                                                  cfg.HAT_FREQ_HI)),
    }
    labels = {
        "kick": offline_peaks(flux["kick"], frame_rate, cfg.KICK_REFRACTORY_S),
        "hat": offline_peaks(flux["hat"], frame_rate, cfg.HAT_REFRACTORY_S),
        "drop": [],
        "strobe": [],
    }
    strengths = {
        "kick": salience(flux["kick"], labels["kick"]),
        "hat": salience(flux["hat"], labels["hat"]),
    }
    return labels, strengths, flux


# ──────────────────────────────────────────────────────────────────────
# Teachers (loaded lazily — heavy)
# ──────────────────────────────────────────────────────────────────────
class Teachers:
    def __init__(self, use_beats: bool = True) -> None:
        print("Loading demucs (htdemucs)...")
        import torch
        from demucs.pretrained import get_model
        self._torch = torch
        self.model = get_model("htdemucs")
        self.model.cpu().eval()
        self.a2b = None
        if use_beats:
            try:
                print("Loading beat_this (final0)...")
                from beat_this.inference import Audio2Beats
                self.a2b = Audio2Beats(checkpoint_path="final0", device="cpu",
                                       dbn=False)
            except Exception as e:  # noqa: BLE001 — beats are optional extras
                print(f"  beat_this unavailable ({e}) — continuing without "
                      f"beat/downbeat grid.")

    def separate(self, path: Path) -> tuple[np.ndarray, np.ndarray, int]:
        """Return (mix_mono, drums_mono, sr) as float32 arrays."""
        from demucs.apply import apply_model
        from demucs.separate import load_track
        torch = self._torch
        wav = load_track(path, self.model.audio_channels, self.model.samplerate)
        # Standard demucs normalization recipe (separate.py does the same).
        ref = wav.mean(0)
        norm = (wav - ref.mean()) / (ref.std() + 1e-8)
        with torch.no_grad():
            sources = apply_model(self.model, norm[None], device="cpu",
                                  progress=False)[0]
        sources = sources * (ref.std() + 1e-8) + ref.mean()
        drums = sources[self.model.sources.index("drums")]
        mix = wav.mean(dim=0).cpu().numpy().astype(np.float32)
        drums_mono = drums.mean(dim=0).cpu().numpy().astype(np.float32)
        return mix, drums_mono, int(self.model.samplerate)

    def beats(self, mix_mono: np.ndarray, sr: int) -> tuple[list, list]:
        if self.a2b is None:
            return [], []
        beats, downbeats = self.a2b(mix_mono, sr)
        return [float(b) for b in beats], [float(d) for d in downbeats]


def resample_to(audio: np.ndarray, sr: int, target_sr: int) -> np.ndarray:
    if sr == target_sr:
        return audio
    import torch
    import torchaudio.functional as AF
    t = torch.from_numpy(audio)[None]
    return AF.resample(t, sr, target_sr)[0].numpy().astype(np.float32)


# ──────────────────────────────────────────────────────────────────────
# Per-file processing
# ──────────────────────────────────────────────────────────────────────
def process_file(path: Path, teachers: Teachers, library: Library,
                 extractor: MelExtractor,
                 relabel_sid: str | None = None) -> bool:
    """Label one file. If relabel_sid is given, update that session in place
    (labels/strengths/flux refresh; the stored audio is untouched)."""
    t0 = time.time()
    print(f"\n-> {path.name if path.name != 'audio.wav' else path.parent.name}")
    try:
        mix, drums, sr = teachers.separate(path)
    except Exception as e:  # noqa: BLE001 — bad/unreadable file, keep batching
        print(f"  SKIP (decode/separate failed: {e})")
        return False

    mix = resample_to(mix, sr, cfg.SAMPLE_RATE)
    drums = resample_to(drums, sr, cfg.SAMPLE_RATE)
    dur = len(mix) / cfg.SAMPLE_RATE
    if dur < MIN_DURATION_S:
        print(f"  SKIP (only {dur:.0f}s, need {MIN_DURATION_S:.0f}s)")
        return False

    # One shared scalar keeps the stem/mix level relationship intact.
    peak = float(np.max(np.abs(mix)) + 1e-9)
    mix = mix * (0.9 / peak)
    drums = drums * (0.9 / peak)

    labels, strengths, flux = teacher_labels(drums, extractor)
    beat_times, downbeat_times = teachers.beats(mix, cfg.SAMPLE_RATE)
    to_frame = extractor.time_to_frame
    extras = {
        "source": "auto",
        "source_file": str(path),
        # salience_floor is provenance: --resalience uses it to tell which
        # sessions still carry the old 0.25 clip (absent = pre-v3 = 0.25).
        "teacher": {"stems": "htdemucs", "salience": True,
                    "salience_floor": float(getattr(cfg, "SALIENCE_FLOOR",
                                                    0.05)),
                    "beats": "beat_this/final0" if beat_times else None},
        "label_strengths": strengths,
        "beats": [to_frame(t) for t in beat_times],
        "downbeats": [to_frame(t) for t in downbeat_times],
    }

    if relabel_sid is not None:
        old_meta = library.load_meta(relabel_sid) or {}
        # PRESERVE HUMAN CUES: the teacher only produces kick/hat — drop and
        # strobe labels are hand-made (overdubbed) and must survive a relabel.
        # (A relabel on 2026-06-12 wiped overdubbed drops before this guard.)
        old_labels = old_meta.get("labels", {})
        for cls in ("drop", "strobe"):
            if old_labels.get(cls):
                labels[cls] = old_labels[cls]
        old_raw = old_meta.get("raw_events", [])
        if not beat_times:
            # Relabel without beat_this: keep the session's existing grid
            # rather than overwriting it with empties.
            for k in ("beats", "downbeats"):
                extras.pop(k, None)
            extras["teacher"].pop("beats", None)
        info = library.update_labels(relabel_sid, labels, old_raw,
                                     extras=extras)
        if info is None:
            print("  SKIP (session vanished)")
            return False
    else:
        # Session WAVs are all named audio.wav — use the folder name instead.
        stem = path.parent.name if path.name == "audio.wav" else path.stem
        info = library.save_session(
            name=f"auto {stem}"[:60],
            audio=mix, sr=cfg.SAMPLE_RATE, hop=cfg.HOP_SIZE,
            raw_events=[], labels=labels,
            feature_params=extractor.params(), extra_meta=extras,
        )

    # Cache the stem flux curves so future threshold/salience experiments can
    # re-pick labels in seconds instead of re-running demucs for ~30 s/song.
    np.savez_compressed(
        library.root / info.id / "teacher_flux.npz",
        kick=flux["kick"].astype(np.float16),
        hat=flux["hat"].astype(np.float16),
    )
    print(f"  {'relabeled' if relabel_sid else 'saved'} {info.id}: {dur:.0f}s, "
          f"{info.counts['kick']} kicks, {info.counts['hat']} hats, "
          f"{len(beat_times)} beats ({time.time() - t0:.0f}s)")
    return True


def rescore_sessions(library: Library, extractor: MelExtractor) -> int:
    """
    Fast salience pass with NO demucs: weight each existing label by the MIX
    audio's band flux at that frame (relative to the P95 across the session's
    label frames). A proxy for true stem salience — on sidechained mixes the
    kick dominates its own attack frame — at ~3 s/song instead of ~4 min/song.
    Sessions that already carry stem-derived salience are left untouched.
    """
    bands = {"kick": extractor.band_bins(cfg.KICK_FREQ_LO, cfg.KICK_FREQ_HI),
             "hat": extractor.band_bins(cfg.HAT_FREQ_LO, cfg.HAT_FREQ_HI)}
    done = 0
    for s in library.list_sessions():
        meta = library.load_meta(s.id) or {}
        if meta.get("source") != "auto":
            continue
        if meta.get("teacher", {}).get("salience"):     # true stem salience
            continue
        audio = library.load_audio(s.id)
        if audio is None:
            continue
        mel = extractor.melgram_from_audio(audio)
        n = mel.shape[0]
        labels = meta.get("labels", {})
        strengths = {}
        for cls in ("kick", "hat"):
            frames = [f for f in labels.get(cls, []) if 0 <= f < n]
            flux = band_flux(mel, bands[cls])
            strengths[cls] = salience(flux, frames)
        library.update_labels(
            s.id, labels, meta.get("raw_events", []),
            extras={"label_strengths": strengths,
                    "teacher": {**meta.get("teacher", {}),
                                "salience": "mix-proxy"}})
        done += 1
        if done % 25 == 0:
            print(f"  rescored {done} sessions...")
    return done


def resalience_sessions(library: Library, limit: int = 0,
                        force: bool = False) -> tuple[int, int]:
    """
    Recompute ONLY label_strengths from the cached teacher_flux.npz — no
    demucs, no beat_this, no audio decode. Seconds for the whole library
    instead of ~3.2 min/song (R5: a full --relabel re-pass is ~15 h).

    VERIFIED SUFFICIENT: teacher_flux.npz stores the full-length float16 kick
    and hat stem-flux curves (one value per melgram frame, same frame grid as
    session.json's label frames), which is precisely and only what salience()
    consumes — it indexes the curve at the label frames and normalizes by the
    P95 of those samples. Recomputing from the cache therefore reproduces the
    original call exactly, up to float16 quantization of the curve (~1e-3
    relative), so a floor change is a pure re-clip of the same ratios.

    FALLBACK when the cache is absent (16 of 294 sessions — the hand-recorded
    ones, which never ran the stem teacher): the session is skipped and
    reported. Its labels carry no trustworthy stem salience for the trainer to
    read anyway (dataset.py gates on teacher.salience is True), so the only
    way to give one real salience is a full `--relabel` pass on that session.
    """
    done = skipped = missing = 0
    for s in library.list_sessions():
        if limit and done >= limit:
            break
        meta = library.load_meta(s.id) or {}
        teacher = meta.get("teacher", {})
        # Only stem-derived salience is trusted by the trainer; mix-proxy and
        # hand sessions are left exactly as they are.
        if meta.get("source") != "auto" or teacher.get("salience") is not True:
            continue
        floor = float(getattr(cfg, "SALIENCE_FLOOR", 0.05))
        if not force and float(teacher.get("salience_floor", 0.25)) == floor:
            skipped += 1
            continue
        cache = library.root / s.id / "teacher_flux.npz"
        if not cache.exists():
            print(f"  no teacher_flux.npz for {s.id} — needs --relabel")
            missing += 1
            continue
        try:
            with np.load(cache) as z:
                flux = {c: z[c].astype(np.float32) for c in ("kick", "hat")}
        except (OSError, ValueError, KeyError) as e:  # noqa: BLE001
            print(f"  unreadable flux cache for {s.id} ({e}) — needs --relabel")
            missing += 1
            continue
        labels = meta.get("labels", {})
        strengths = {}
        for cls in ("kick", "hat"):
            n = flux[cls].shape[0]
            frames = [f for f in labels.get(cls, []) if 0 <= f < n]
            strengths[cls] = salience(flux[cls], frames)
        library.update_labels(
            s.id, labels, meta.get("raw_events", []),
            extras={"label_strengths": strengths,
                    "teacher": {**teacher, "salience_floor": floor}})
        done += 1
        if done % 25 == 0:
            print(f"  resalienced {done} sessions...")
    if skipped:
        print(f"  {skipped} session(s) already at floor "
              f"{getattr(cfg, 'SALIENCE_FLOOR', 0.05)} (use --force to redo)")
    return done, missing


def collect_targets(args, library: Library) -> list[tuple[Path, str | None]]:
    """Resolve work items as (path, relabel_session_id_or_None)."""
    auto_by_src: dict[str, str] = {}
    for s in library.list_sessions():
        meta = library.load_meta(s.id) or {}
        if meta.get("source") == "auto" and meta.get("source_file"):
            auto_by_src[str(Path(meta["source_file"]).resolve())] = s.id

    if args.relabel:
        # Re-run the (improved) teacher over existing auto sessions, updating
        # labels in place. Resumable: sessions that already carry stem-derived
        # salience are skipped, so an interrupted overnight batch picks up
        # where it left off instead of starting over (--force redoes all).
        work, skipped = [], 0
        for src, sid in sorted(auto_by_src.items()):
            meta = library.load_meta(sid) or {}
            if (not args.force
                    and meta.get("teacher", {}).get("salience") is True):
                skipped += 1
                continue
            p = Path(src)
            if p.exists():
                work.append((p, sid))
            else:
                print(f"skip {sid} (source file gone: {p.name})")
        if skipped:
            print(f"resuming: {skipped} session(s) already stem-relabeled, "
                  f"{len(work)} to go")
        return work

    targets: list[Path] = []
    if args.sessions:
        # Teacher-label the audio of existing hand-recorded sessions.
        for s in library.list_sessions():
            meta = library.load_meta(s.id) or {}
            if meta.get("source") == "auto":
                continue
            wav = library.audio_path(s.id)
            if wav.exists():
                targets.append(wav)
    for raw in args.paths:
        p = Path(raw)
        if p.is_dir():
            targets.extend(sorted(
                f for f in p.rglob("*") if f.suffix.lower() in AUDIO_EXTS))
        elif p.exists() and p.suffix.lower() in AUDIO_EXTS:
            targets.append(p)
        else:
            print(f"ignoring {raw} (not found / unsupported extension)")

    work = []
    for t in targets:
        if str(t.resolve()) in auto_by_src:
            print(f"skip {t.parent.name if t.name == 'audio.wav' else t.name} "
                  f"(already auto-labeled)")
        else:
            work.append((t, None))
    return work


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("paths", nargs="*", help="audio files and/or folders")
    ap.add_argument("--sessions", action="store_true",
                    help="teacher-label the recorded collector sessions")
    ap.add_argument("--relabel", action="store_true",
                    help="re-run the teacher over all existing auto sessions "
                         "(after teacher improvements), updating in place. "
                         "SLOW: full demucs pass (~4 min/song on CPU)")
    ap.add_argument("--rescore", action="store_true",
                    help="fast salience pass over existing auto sessions "
                         "using mix-proxy flux (no demucs, ~3 s/song). NOTE: "
                         "proxy salience is ignored by the trainer (measured "
                         "too noisy); use --relabel for trusted stem salience")
    ap.add_argument("--resalience", action="store_true",
                    help="recompute ONLY label_strengths from the cached "
                         "teacher_flux.npz (no demucs, no audio decode) after "
                         "a SALIENCE_FLOOR change. Seconds per session; the "
                         "v3 way to re-floor the whole library")
    ap.add_argument("--force", action="store_true",
                    help="with --relabel: redo sessions even if they already "
                         "have stem salience (default skips them = resumable). "
                         "With --resalience: redo sessions already at the "
                         "current floor")
    ap.add_argument("--limit", type=int, default=0,
                    help="process at most N files this run (0 = all). Lets an "
                         "overnight chain budget its hours; combined with the "
                         "resumable --relabel, the rest continues next run")
    ap.add_argument("--no-beats", action="store_true",
                    help="skip beat_this (drum-stem labels only)")
    ap.add_argument("--data-dir", default=cfg.TRAINING_DATA_DIR)
    args = ap.parse_args()
    if not (args.paths or args.sessions or args.relabel or args.rescore
            or args.resalience):
        ap.error("give audio paths, --sessions, --relabel, --rescore, "
                 "or --resalience")

    library = Library(args.data_dir)
    extractor = MelExtractor.from_config()

    if args.resalience:
        floor = getattr(cfg, "SALIENCE_FLOOR", 0.05)
        print(f"Resalience pass (floor {floor}) from cached teacher flux — "
              f"no demucs.")
        n, missing = resalience_sessions(library, limit=args.limit,
                                         force=args.force)
        print(f"Resalienced {n} session(s) at floor {floor}"
              + (f"; {missing} without a usable flux cache (need --relabel)"
                 if missing else "."))
        if not (args.paths or args.sessions or args.relabel or args.rescore):
            print("Next: python train_model.py   (positives now = every "
                  "teacher onset; see TRAINING.md)")
            return 0

    if args.rescore:
        n = rescore_sessions(library, extractor)
        print(f"Rescored {n} sessions with mix-proxy salience.")
        if not (args.paths or args.sessions or args.relabel):
            return 0
    work = collect_targets(args, library)
    if not work:
        print("Nothing to do.")
        return 0
    if args.limit and len(work) > args.limit:
        print(f"limiting to {args.limit} of {len(work)} file(s) this run")
        work = work[:args.limit]
    print(f"{len(work)} file(s) to label.")

    teachers = Teachers(use_beats=not args.no_beats)
    ok = 0
    for path, relabel_sid in work:
        ok += process_file(path, teachers, library, extractor,
                           relabel_sid=relabel_sid)
    print(f"\nDone: {ok}/{len(work)} labeled. "
          f"Library now: {library.totals()}")
    print("Next: python train_model.py   (auto sessions train the student)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
