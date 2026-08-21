"""
eval_show.py — the "does it feel pro" scoreboard (SONGBRAIN.md section 8, TEAM S7).

Not a unit test. tests/test_show_sim.py, test_sync.py, test_timeline.py,
test_led_programs.py and test_surfaces_v3.py answer "is any invariant broken?"
on synthetic timelines. This answers a different question, on REAL material:

    given a song the library has studied, does the room actually anticipate it
    — does the hit land on the slam, does the gasp happen, do the looks change
    where the music changes, is the colour the plan's colour, is there variety,
    is the strobe inside its budget?

and it answers the same question with the timeline switched OFF (`--unknown`,
timeline_conf = 0 = exactly-v2 reactive), so the anticipation advantage is a
NUMBER instead of a claim.

──────────────────────────────────────────────────────────────────────
How real is this?
──────────────────────────────────────────────────────────────────────
Everything downstream of the microphone is the shipped code:

  audio      each session's real audio.wav, streamed hop-by-hop through the
             REAL soundserver.AudioAnalyzer (beat engine, BeatClock, pulse
             follower, wub follower, StructureTracker — the v2 reactive drop
             detector included). The analyzer's `time.perf_counter` is swapped
             for a SONG clock during the sweep, so its beat grid, etas and
             timestamp latches see exactly the spacing they would see live
             instead of the (slower than realtime) offline streaming rate.
             Result cached to logs/eval_cache/<session>.npz — building it is
             the only expensive part, and it is done once per song, ever.
  lock       a simulated PERFECT lock: the artifact timeline replayed exactly
             like tests/test_timeline.py's FakeLock (pos_s = pos0 + (now-t0),
             scale 1.0, LOCKED, conf from --conf), carrying the real
             songbrain.json + showplan.json. `--unknown` swaps it for a
             provider stuck in SEARCHING, which is test_timeline group 4's
             definition of "v2 exactly".
  director   the REAL show.director.Director, stepped through _tick() at
             DIRECTOR_FPS on an injected clock.
  surfaces   the REAL render paths, byte-captured: one mover program through
             real MovingHead/MidMovingHead fixtures, one laser cue through
             real ZQ03251Laser fixtures, the LedShow host ("show") through a
             fake WLED, and TriangleRenderer — all four scaled by the
             published grand_master exactly as WLEDController.set_pixels does
             via set_output_gain.

So the only fiction in the pipeline is "the fingerprinter is perfect", which
is the point: this measures the SHOW, given the lock, not the lock.

──────────────────────────────────────────────────────────────────────
Scores
──────────────────────────────────────────────────────────────────────
  drop        median |published last_drop_t - the artifact's slam instant|
              over matched drops, plus misses and unscheduled extras.
              HARD TARGET (locked): median <= 30 ms  (SONGBRAIN 8)
  gasp        for every drop whose ceremony actually reached 3 (the level that
              licenses a gasp): did one beat of full dark happen, and how long
              was it? Also counted for ceremony >= 2 as context — a level-2
              ceremony is REQUIRED not to gasp (test_timeline group 2), so
              presence is scored against what the ceremony licensed, never
              against the plan's wish.
  looks       % of look changes landing within +-1 bar of a plan section
              boundary.
  palette     % of the run whose palette is inside the plan's family
              (primary/secondary/family[] + the section palettes).
  variety     normalised Shannon entropy of the mover- and LED-program time
              share, and the shortest gap between two uses of the same
              program.
  strobe      measured strobe seconds (mover STROBE bytes, laser CH1 gate
              chopping, strobe_wall on the ceiling) vs the song's budget.
              HARD TARGET: never over budget.
  sustain     for profiles whose drop envelope has a sustain plateau
              (dnb/dubstep hold 0.75-0.8, house bloom 0.5): did a "sustain"
              phase actually get published after a drop?
              HARD TARGET: yes, for those profiles.
  v4 (CHOREOGRAPHY 8.7 / RD): sustain coverage — fraction of the artifact's
              REAL drop section spent in a drop-grade phase (HARD: >= 0.9
              locked, >= 0.6 unknown); switch-up count = floor(bars/8)-1
              (HARD, locked); and the RD variety targets as SOFT gates:
              any-head-moving >= 90% in sustain / >= 95% on lit looks,
              accents/min in band, median program run >= 15 s,
              (program,palette) first-repeat >= 120 s, strobe budget spend
              20-100%.
  apron       v4.3 (CHOREOGRAPHY 10): APPEARANCES of the down-tilt zone —
              rising edges of "a lit booth beam is inside the calibrated
              apron strip", measured on the WIRE (so the fixture's dwell
              auto-lift and its dark transits are included) and reported
              per 30 min. SOFT target: >= 1 per 30 min on sessions at
              night_arc >= 0.5. A rig with no armed zone reports 0 and is
              excluded from the gate.
  gap         v4.4 (CHOREOGRAPHY 8.6, the TWO-BAND TILT MODEL): lit
              head-frames whose beam was in the DERIVED forbidden region
              between the show band and the apron — the crowd's faces.
              HARD TARGET: 0, on every song and both fixture classes.
  laser       v4.4: occupancy of the laser surface, on CH1 (the emission
              fact) — the busiest cue's share of laser-ON wire time (SOFT:
              no cue over 40 %, after scratchpad/occ_probe.py) and the
              gesture duty, laser-ON over ARMED time (SOFT band). A
              published cue that never emits looks like a healthy rotation
              in the Director's fields and like a dead surface in the room;
              only the wire tells them apart.

Hard targets exit non-zero. The rest are scored and flagged (a "%" of looks
on boundaries is a taste number, and this file refuses to fail a build over
taste). `--strict` promotes every soft target to a hard one.

──────────────────────────────────────────────────────────────────────
Usage
──────────────────────────────────────────────────────────────────────
    .venv\\Scripts\\python.exe eval_show.py                 # 10 songs, locked
    .venv\\Scripts\\python.exe eval_show.py --unknown       # + the v2 baseline
    .venv\\Scripts\\python.exe eval_show.py -n 27 --unknown # everything
    .venv\\Scripts\\python.exe eval_show.py --build-cache   # analyzer sweep only
    .venv\\Scripts\\python.exe eval_show.py --list          # what would run

JSON goes to logs/eval_show.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import os
import sys
import time
from collections import Counter

# Thread budget, set BEFORE numpy/torch bind their pools. The analyzer sweep
# is the only expensive thing here and it runs beside the overnight data jobs;
# left alone, torch+MKL grab every core on the box. EVAL_SHOW_THREADS overrides.
_THREADS = os.environ.get("EVAL_SHOW_THREADS", "2")
for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
           "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, _THREADS)

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config as cfg                                              # noqa: E402
from effects.base import AudioState                               # noqa: E402
from show import profiles                                         # noqa: E402
from show.director import Director, SongLockView                  # noqa: E402

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

DATA_DIR = getattr(cfg, "TRAINING_DATA_DIR", "training_data")
CACHE_DIR = os.path.join("logs", "eval_cache")
OUT_JSON = os.path.join("logs", "eval_show.json")

DROP_TARGET_MS = 30.0          # SONGBRAIN 8, locked
DROP_MATCH_S = 12.0            # a fire this far from a slam is still "that drop"
BOUNDARY_BARS = 1.0            # look-change tolerance
LASER_CHOP_MIN_HZ = 5          # CH1 gate edges/s that count as a strobe.
#                                5, per the detector's own rule below ("one
#                                on/off is a cue starting, five in a second is
#                                a strobe"): the real gate strobes run 8 Hz =
#                                8 rises/s, while beat_step's per-beat accents
#                                peak at ~3/s on a fast grid — beat-rate cue
#                                language must not bill the strobe budget.
LOOK_SOFT_PCT = 60.0
PAL_SOFT_PCT = 90.0
ENTROPY_SOFT = 0.45

# ── v4 (CHOREOGRAPHY 8.7 / RD) scored columns and their gates ─────────
# Sustain coverage and the switch-up count are the 8.7 HARD gates; the RD
# steady-state-variety numbers ship as SOFT gates initially (targets, not
# taste — they harden once the v4 surfaces have a few nights of tuning).
SUSTAIN_COV_LOCKED = 0.90      # fraction of the real drop section in a
SUSTAIN_COV_UNKNOWN = 0.60     #   drop-grade phase (hit/burst/sustain)
MOVE_SUSTAIN_PCT = 90.0        # RD R1: any-head-moving during sustain
MOVE_LIT_PCT = 95.0            # RD R3: any-head-moving on every lit look
ACCENTS_MIN_BAND = (6.0, 20.0)  # accents/min in groove+peak (RD R4 band)
RUN_MEDIAN_S = 15.0            # RD R2: median mover-program run
PAIR_REPEAT_S = 120.0          # RD R5: (program, palette) first-repeat
SPEND_BAND_PCT = (20.0, 100.0)  # strobe budget spend (RD R1; cap is hard)
MOVE_RATE_ARC_S = 0.01         # "moving" = >= this, in arc/s (RD's meter)
# v4.3 (CHOREOGRAPHY 10): the APRON deployment target. An appearance is one
# rising edge of "a lit booth beam is inside the calibrated strip".
APRON_PER_30MIN = 1.0          # target rate at a declared night
APRON_ARC_MIN = 0.5            # night_arc below this is warm-up: no dive
# v4.4 (CHOREOGRAPHY 8.6): the laser occupancy column. The cue-share gate
# is occ_probe.py's own (no single cue may own more than 40 % of the
# laser-ON wire time); the duty band is taste — beams that never rest read
# as wallpaper, beams that never fire read as a broken surface.
LASER_CUE_SHARE_MAX = 40.0
# The ceiling is not taste: these cues legitimately draw continuously, and
# 90-95 % is what a healthy armed night measures. It is here to catch a
# surface whose gate never closes at all (a stuck CH1 reads 100 %).
LASER_DUTY_BAND = (15.0, 98.0)
_PHASE_CODE = {"none": 0, "hit": 1, "burst": 2, "sustain": 3, "tail": 4}
_DROP_GRADE = (1, 2, 3)        # hit/burst/sustain count toward coverage

# The cached analyzer sweep's field set. Timestamps (last_drop_t, last_pulse_t)
# are stored in SONG seconds, 0 = never, and re-based onto the injected wall
# clock at replay.
_F32 = ("sample_raw", "sample_smth", "fft_magnitude", "fft_major_peak",
        "melody_freq", "melody_mag", "beat_phase", "bpm", "confidence",
        "grid_confidence", "next_beat_eta_s", "build_intensity",
        "last_drop_t", "last_pulse_t", "pulse_level", "pulse_rate",
        "wub", "wub_rate_hz", "energy_low", "energy_mid", "energy_high",
        "bar_phase", "kick_prob", "hat_prob", "drop_prob",
        # The trained drop head's confidence in the last drop. Without it the
        # replay hands the Director 0.0 for every fire, which is "no NN
        # opinion" — the graduated response would never be exercised here and
        # the unknown-path sustain gate would be measuring the old machine.
        "last_drop_conf")
_BOOL = ("sample_peak", "is_beat", "is_aubio_beat", "is_kick", "is_snare",
         "is_hat", "is_energy_beat", "is_predicted_beat", "is_drop")
_SECTIONS = ("steady", "build", "drop", "breakdown")


# ══════════════════════════════════════════════════════════════════════
# Song discovery + stratification
# ══════════════════════════════════════════════════════════════════════
def discover(root: str = DATA_DIR) -> list:
    """Every session carrying the full set this eval needs: a studied song
    (songbrain.json), a compiled show (showplan.json) and the audio to drive
    the real analyzer with."""
    songs = []
    if not os.path.isdir(root):
        return songs
    for sid in sorted(os.listdir(root)):
        base = os.path.join(root, sid)
        sb_p = os.path.join(base, "songbrain.json")
        sp_p = os.path.join(base, "showplan.json")
        au_p = os.path.join(base, "audio.wav")
        if not (os.path.isfile(sb_p) and os.path.isfile(sp_p)
                and os.path.isfile(au_p)):
            continue
        try:
            with open(sb_p, encoding="utf-8") as fh:
                sb = json.load(fh)
            with open(sp_p, encoding="utf-8") as fh:
                sp = json.load(fh)
        except Exception as e:                                # noqa: BLE001
            print("  skip %s: unreadable artifacts (%s)" % (sid, e))
            continue
        prof = str(sp.get("profile")
                   or (sb.get("vibe") or {}).get("profile") or "default")
        songs.append({
            "session": sid, "dir": base, "audio": au_p, "sb": sb, "sp": sp,
            "profile": prof,
            "n_plan_drops": len([d for d in (sp.get("drops") or [])
                                 if isinstance(d.get("beat"), int)]),
            "title": str(sb.get("name") or sp.get("name") or sid),
            "song_key": str(sb.get("song_key") or sid),
            "duration_s": float(sb.get("duration_s") or 0.0),
        })
    return songs


def stratify(songs: list, n: int) -> list:
    """Round-robin across vibe classes, largest class first, deterministic
    inside a class. 10 songs of which 9 are house_melodic would measure the
    house profile, not the show."""
    by = {}
    for s in songs:
        by.setdefault(s["profile"], []).append(s)
    order = sorted(by, key=lambda k: (-len(by[k]), k))
    picked, i = [], 0
    while len(picked) < min(n, len(songs)):
        took = False
        for k in order:
            if i < len(by[k]):
                picked.append(by[k][i])
                took = True
                if len(picked) >= n:
                    break
        if not took:
            break
        i += 1
    return picked


# ══════════════════════════════════════════════════════════════════════
# The analyzer sweep (cached)
# ══════════════════════════════════════════════════════════════════════
class _SongClock:
    """Stands in for the `time` module inside soundserver during an offline
    sweep. perf_counter() returns SONG time, so every timestamp latch, EMA
    horizon and beat eta the analyzer computes is the one it would compute
    live — an offline stream runs slower than realtime, and without this the
    BeatClock would infer a BPM stretched by exactly that factor."""

    def __init__(self, t0: float = 1000.0) -> None:
        self.t = t0

    def perf_counter(self) -> float:
        return self.t

    def time(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:      # never called on this path
        return None

    def monotonic(self) -> float:
        return self.t


def cache_path(session: str) -> str:
    return os.path.join(CACHE_DIR, session + ".npz")


def build_cache(song: dict, force: bool = False, quiet: bool = False) -> str:
    """Stream one song's real audio through the real analyzer and cache every
    field the Director and the surfaces read. Idempotent."""
    path = cache_path(song["session"])
    if os.path.isfile(path) and not force:
        return path
    os.makedirs(CACHE_DIR, exist_ok=True)

    import queue
    import soundfile as sf                 # never `wave` (SONGBRAIN 2)
    import soundserver as ss
    try:                                   # the env vars above are advisory
        import torch                       # for some builds; this is not
        torch.set_num_threads(int(_THREADS))
    except Exception:                      # noqa: BLE001 - torch optional
        pass

    audio, sr = sf.read(song["audio"], dtype="float32", always_2d=False)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if sr != cfg.SAMPLE_RATE:
        raise RuntimeError("%s: audio is %d Hz, analyzer expects %d"
                           % (song["session"], sr, cfg.SAMPLE_RATE))

    hop = int(cfg.HOP_SIZE)
    n_frames = len(audio) // hop
    clock = _SongClock()
    real_time = ss.time
    ss.time = clock                          # the analyzer's whole time base
    t_wall = time.perf_counter()
    try:
        analyzer = ss.AudioAnalyzer(queue.Queue(), ss.SharedState())
        cols = {k: np.zeros(n_frames, dtype=np.float32) for k in _F32}
        for k in _BOOL:
            cols[k] = np.zeros(n_frames, dtype=bool)
        cols["section"] = np.zeros(n_frames, dtype=np.uint8)
        bands = np.zeros((n_frames, 16), dtype=np.uint8)
        for i in range(n_frames):
            clock.t = 1000.0 + i * hop / float(sr)
            analyzer._process(audio[i * hop:(i + 1) * hop].astype(np.float32))
            st = analyzer.shared.snapshot()
            for k in _F32:
                cols[k][i] = getattr(st, k, 0.0)
            for k in _BOOL:
                cols[k][i] = bool(getattr(st, k, False))
            cols["section"][i] = (_SECTIONS.index(st.section)
                                  if st.section in _SECTIONS else 0)
            bands[i] = st.fft_bands[:16]
    finally:
        ss.time = real_time

    # perf_counter latches -> song seconds (0 = never)
    for k in ("last_drop_t", "last_pulse_t"):
        v = cols[k]
        cols[k] = np.where(v > 0.0, v - 1000.0, 0.0).astype(np.float32)

    np.savez_compressed(path, fps=np.float32(sr / hop), n=np.int32(n_frames),
                        fft_bands=bands, **cols)
    if not quiet:
        print("  cached %-58s %6.1f s audio in %5.1f s"
              % (song["session"][:58], n_frames * hop / sr,
                 time.perf_counter() - t_wall))
    return path


class CachedAudio:
    """The analyzer sweep, replayable at any rate onto an injected clock."""

    def __init__(self, path: str) -> None:
        z = np.load(path)
        self.fps = float(z["fps"])
        self.n = int(z["n"])
        # Caches built before a field existed simply read as zeros — which is
        # that field's own "absent" value — so an old sweep still replays.
        self.cols = {k: (z[k] if k in z.files
                         else np.zeros(int(z["n"]), np.float32))
                     for k in _F32}
        self.bools = {k: z[k] for k in _BOOL}
        self.section = z["section"]
        self.bands = z["fft_bands"]
        self.duration_s = self.n / self.fps
        # reactive drop instants (song seconds) = the v2 detector's own firing
        d = self.cols["last_drop_t"]
        self.reactive_drops = [float(x) for x in np.unique(d[d > 0.0])]
        bp = self.cols["bpm"]
        bp = bp[bp > 0.0]
        self.live_bpm = float(np.median(bp)) if bp.size else 0.0

    def state_at(self, song_t: float, t0_wall: float,
                 prev_idx: int = -1) -> tuple:
        """One AudioState as the Director would have snapshot()ed it at
        `song_t`. Edge flags (is_kick, is_drop, ...) are OR-ed over every
        analyzer frame since the previous call, because a 100 Hz consumer of
        an 86 Hz producer must not silently drop a one-frame flag."""
        idx = int(song_t * self.fps)
        idx = max(0, min(self.n - 1, idx))
        lo = idx if prev_idx < 0 else min(prev_idx + 1, idx)
        sl = slice(lo, idx + 1)
        kw = {k: float(v[idx]) for k, v in self.cols.items()}
        for k, v in self.bools.items():
            kw[k] = bool(v[sl].any()) if idx >= lo else bool(v[idx])
        kw["section"] = _SECTIONS[int(self.section[idx])]
        kw["fft_bands"] = self.bands[idx].astype(np.uint8)
        # The analyzer's rolling counter, replayed. Only ONE consumer reads it
        # (Director._update_timecode's band-ring dedupe, which drops a push
        # whose counter repeats), so for the auto path this field is inert and
        # the sweep is byte-identical with or without it. For a TIMECODED
        # session it is load-bearing: left at the dataclass default of 0 every
        # push after the first is deduped away, the anchor ring never fills,
        # and the show can never reach LOCKED_HARD — i.e. the wire gate could
        # not have rendered an authored show at all.
        kw["frame_counter"] = idx & 0xFF
        for k in ("last_drop_t", "last_pulse_t"):
            kw[k] = (t0_wall + kw[k]) if kw[k] > 0.0 else 0.0
        return AudioState(**kw), idx


# ══════════════════════════════════════════════════════════════════════
# The lock providers
# ══════════════════════════════════════════════════════════════════════
class PerfectLock:
    """A simulated perfect lock: the artifact timeline replayed exactly like
    tests/test_timeline.py's FakeLock — library position advancing 1:1 with
    the injected clock from pos0, carrying the real artifacts."""

    def __init__(self, song: dict, t0: float, conf: float) -> None:
        self.sb, self.sp = song["sb"], song["sp"]
        self.song_id = song["song_key"]
        self.title = song["title"]
        self.t0 = t0
        self.conf = float(conf)

    def view(self, now: float) -> SongLockView:
        return SongLockView(
            state="LOCKED", song_id=self.song_id, title=self.title,
            conf=self.conf, pos_s=now - self.t0, scale=1.0,
            confirm_age_s=0.5, songbrain=self.sb, showplan=self.sp)


class NoLock:
    """timeline_conf 0 — test_timeline group 4's definition of exactly-v2."""

    def view(self, now: float) -> SongLockView:
        return SongLockView(state="SEARCHING", conf=0.0)


# ══════════════════════════════════════════════════════════════════════
# The surfaces (real render paths, byte capture)
# ══════════════════════════════════════════════════════════════════════
class FakeWLED:
    def __init__(self) -> None:
        self.last = None

    def set_pixels(self, pixels) -> None:
        self.last = np.array(pixels, copy=True)

    def set_all_segments_solid(self, colors) -> None:
        pass

    def set_power(self, on) -> None:
        pass


# ══════════════════════════════════════════════════════════════════════
# THE WIRE LOG  (RL-BRIEF §4.9 + §5; RL-diagnosis root cause #4)
# ══════════════════════════════════════════════════════════════════════
# Why this exists, in one sentence: the release gates certified two shows
# "end to end" while Overthinker's lasers sat on ONE pinned `ambient_lines`
# for 88 seconds — because `SurfaceRig` rendered `frame.laser_cue` while
# `DMXShow._resolve_cue` renders `frame.laser_override`. The gate measured
# a show that was never on the wire, and scored the CUE LIST instead of the
# room. A gate that does not look at the wire cannot see the room.
#
# Three rules, none negotiable:
#
#   1. NOTHING here re-implements a decision the show layer makes. The cue
#      name comes from `DMXShow._resolve_cue`, the real method, called with
#      the real frame. If that policy changes tomorrow this changes with
#      it, because it IS it.
#   2. Bytes are read from the UNIVERSE BUFFER, after `blit()`. `blit` is
#      where the laser's final emission gate, the Y band, the x-flip band,
#      the speed caps and the extent rule are re-asserted; reading `las.ch`
#      would measure what a cue ASKED for — the same class of mistake as
#      reading `frame.laser_cue`.
#   3. Logging is LAZY: a fixed number of numpy stores per frame and
#      nothing else. Every metric is computed afterwards, vectorised. A
#      4.5-minute song at 40 Hz is ~10 700 rows / ~1.5 MB.
#
# The metric names in `wire_metrics()` are the ones RL-BRIEF §5.2-§5.7 asks
# for, so the validator can threshold this JSON without a translation
# table; each carries the brief row it answers in its own `spec` field.

WIRE_LASER_CH = 16               # ZQ03251 footprint (config LASER_CHANNELS)
_WIRE_BLOCK = 4096               # rows per allocation step

# Statement quantisation, RL-BRIEF §5.1: "(CH2, CH4, CH5, symmetry, size
# quantised to 0.1, y quantised to 0.1)". 0.1 of a byte range is 25.5.
_STMT_Q = 25.5

# L12's bed: movers ride a DIMMER BYTE, ceiling/triangle ride an output
# GAIN. 0.25 x 255 = 63.75, and the brief writes the mover test as "max
# mover dimmer byte <= 64", so the byte ceiling is inclusive.
BED_LEVEL = 0.25
BED_DIM_BYTE_MAX = 64
BED_GAIN_TOL = 0.005             # float slack on a published gain

# The ONE exemption the user granted: strobe-class WLED ceiling events may
# flash full. Anything not named here is not strobe-class, and every
# exceedance is itemised either way — the exemption annotates a window, it
# never deletes it.
STROBE_CLASS_LED = ("strobe_wall", "white_strobe", "blinder", "strobe")
STROBE_CLASS_MOMENT = ("white_pop", "unison_hit", "flash", "blinder",
                       "strobe", "gasp", "crowd_dip")

# Resolved laser-cue names that are CONTAINERS, not looks: `authored` plays
# the show's own schedule and is pinned once at bar 0, so it is resolved for
# the whole show by construction and cannot be "held too long".
# `laser_cue_hold_bars_max` exempts these; `laser_statement_hold_bars_max`
# (the statement underneath, measured on the wire) is what carries the row.
AUTHORED_CUE_NAMES = ("authored",)


def _wclip01(v, default: float = 1.0) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return 0.0 if f < 0.0 else 1.0 if f > 1.0 else f


class _Names:
    """Intern strings to small ints so a per-frame name is one array store.

    A show publishes maybe 40 distinct names over 4 minutes. Storing them
    as objects would make the log a list of dicts, which is exactly the
    thing that would put this on a test suite's critical path."""

    def __init__(self) -> None:
        self._ids: dict = {"": 0}
        self.names: list = [""]

    def id(self, s) -> int:
        s = "" if s is None else str(s)
        i = self._ids.get(s)
        if i is None:
            i = self._ids[s] = len(self.names)
            self.names.append(s)
        return i


class WireLog:
    """Per-DMX-frame capture of what the room actually received.

    Both laser units' 16 bytes, every head's dimmer + strobe + pan + tilt,
    the ceiling and triangle OUTPUT GAINS (master x that surface's dim —
    the scalar `WLEDController.set_output_gain` multiplies every pixel by,
    so it is the level L12 is written against), the resolved names, and the
    published accent / schedule state.
    """

    _COLS_F32 = ("gain_ceiling", "gain_triangle", "master", "dim_lasers",
                 "dim_movers", "dim_ceiling", "dim_triangle", "drop_bar",
                 "drop_env")
    _COLS_I32 = ("cue", "mover_render", "mover_program", "led", "look",
                 "palette", "moment", "pose", "phase", "arc", "drop_block",
                 "ceremony", "gate_refused", "beat_count", "bar_count")

    def __init__(self, heads, lasers, *, hz: float = 0.0,
                 label: str = "") -> None:
        self.label = label
        self.hz = float(hz)
        self.n = 0
        self.names = _Names()
        self.head_names = [str(getattr(h, "name", "head%d" % i))
                           for i, h in enumerate(heads)]
        self.laser_names = [str(getattr(l, "name", "laser%d" % i))
                            for i, l in enumerate(lasers)]
        self.n_heads = len(heads)
        self.n_lasers = len(lasers)
        # Where each fixture's bytes live in its universe buffer, resolved
        # once. `mid` heads are 8-bit pan/tilt, booth heads 16-bit; the log
        # stores both in RAW 16-bit units and records which is which, so a
        # metric never has to guess a fixture class.
        self._head_map = []
        for h in heads:
            mid = not hasattr(h, "PAN_FINE")
            self._head_map.append((h.universe, h.addr - 1, int(h.DIMMER),
                                   int(h.PAN if mid else h._pan_ch()),
                                   int(h.TILT if mid else h._tilt_ch()),
                                   int(h.STROBE), mid))
        self.head_mid = [m[-1] for m in self._head_map]
        self._las_map = [(l.universe, l.addr - 1,
                          bool(getattr(l, "mirror", False))) for l in lasers]
        self.laser_mirror = [m for _u, _a, m in self._las_map]
        cap = _WIRE_BLOCK
        self.t = np.zeros(cap, np.float64)
        self.las = np.zeros((cap, max(1, self.n_lasers), WIRE_LASER_CH),
                            np.uint8)
        self.mdim = np.zeros((cap, max(1, self.n_heads)), np.uint8)
        self.mstrobe = np.zeros((cap, max(1, self.n_heads)), np.uint8)
        self.mpan = np.zeros((cap, max(1, self.n_heads)), np.uint16)
        self.mtilt = np.zeros((cap, max(1, self.n_heads)), np.uint16)
        self.flags = np.zeros(cap, np.uint8)        # bit0 armed, bit1 blackout
        for k in self._COLS_F32:
            setattr(self, k, np.zeros(cap, np.float32))
        for k in self._COLS_I32:
            setattr(self, k, np.zeros(cap, np.int32))
        # Edge-triggered side channels (tiny; plain lists are right here).
        self.accents: list = []       # (surface, name, t0, dur_s, wire_t)
        self.dispatches: list = []    # one row per authored cue dispatch
        self.faults = 0

    # ── capture ───────────────────────────────────────────────────────
    def _grow(self) -> None:
        cap = self.t.shape[0] * 2
        self.t = np.resize(self.t, cap)
        self.las = np.resize(self.las, (cap, self.las.shape[1],
                                        self.las.shape[2]))
        for k in ("mdim", "mstrobe", "mpan", "mtilt"):
            a = getattr(self, k)
            setattr(self, k, np.resize(a, (cap, a.shape[1])))
        self.flags = np.resize(self.flags, cap)
        for k in self._COLS_F32 + self._COLS_I32:
            setattr(self, k, np.resize(getattr(self, k), cap))

    def add(self, t: float, buffers: dict, frame, *, cue_name: str,
            mover_render: str = "", faulted: bool = False) -> None:
        """One DMX frame, straight off the universe buffers."""
        i = self.n
        if i >= self.t.shape[0]:
            self._grow()
        self.t[i] = t
        for j, (u, a, _m) in enumerate(self._las_map):
            buf = buffers.get(u)
            if buf is not None:
                self.las[i, j] = np.frombuffer(buf, np.uint8,
                                               WIRE_LASER_CH, a)
        for j, (u, a, d, p, tl, s, mid) in enumerate(self._head_map):
            buf = buffers.get(u)
            if buf is None:
                continue
            self.mdim[i, j] = buf[a + d]
            self.mstrobe[i, j] = buf[a + s]
            if mid:
                self.mpan[i, j] = buf[a + p] << 8
                self.mtilt[i, j] = buf[a + tl] << 8
            else:
                self.mpan[i, j] = (buf[a + p] << 8) | buf[a + p + 1]
                self.mtilt[i, j] = (buf[a + tl] << 8) | buf[a + tl + 1]
        f = frame
        armed = bool(getattr(f, "laser_armed", False))
        black = bool(getattr(f, "blackout", False))
        self.flags[i] = (1 if armed else 0) | (2 if black else 0)
        master = _wclip01(getattr(f, "grand_master", 1.0))
        d_ceil = _wclip01(getattr(f, "dim_ceiling", 1.0))
        # `dim_triangle` is RL-BRIEF §4.6's new field. Reading it through
        # getattr means this measures the triangle correctly both before
        # and after that lands, and reports the honest 1.0 (= no triangle
        # dim exists yet) instead of pretending the bed is compliant.
        d_tri = _wclip01(getattr(f, "dim_triangle", 1.0))
        self.master[i] = master
        self.dim_lasers[i] = _wclip01(getattr(f, "dim_lasers", 1.0))
        self.dim_movers[i] = _wclip01(getattr(f, "dim_movers", 1.0))
        self.dim_ceiling[i] = d_ceil
        self.dim_triangle[i] = d_tri
        # `EffectRunner._apply_output_gain`, verbatim: the ceiling gets
        # master x its busk dim, the triangle master x the triangle dim,
        # and panic zeroes both at the controller.
        self.gain_ceiling[i] = 0.0 if black else master * d_ceil
        self.gain_triangle[i] = 0.0 if black else master * d_tri
        self.drop_bar[i] = float(getattr(f, "drop_bar", -1.0))
        self.drop_env[i] = float(getattr(f, "drop_env", 0.0))
        nid = self.names.id
        self.cue[i] = nid(cue_name)
        self.mover_render[i] = nid(mover_render)
        self.mover_program[i] = nid(getattr(f, "mover_program", ""))
        self.led[i] = nid(getattr(f, "led_override", None)
                          or getattr(f, "led_program", ""))
        self.look[i] = nid(getattr(f, "look", ""))
        self.palette[i] = nid(getattr(f, "palette", ""))
        self.moment[i] = nid(getattr(f, "moment", ""))
        self.pose[i] = nid(getattr(f, "pose", ""))
        self.phase[i] = nid(getattr(f, "drop_phase", ""))
        self.arc[i] = nid(getattr(f, "drop_arc", ""))
        self.drop_block[i] = int(getattr(f, "drop_block", -1) or -1)
        self.ceremony[i] = int(getattr(f, "drop_ceremony", 0) or 0)
        self.gate_refused[i] = int(getattr(f, "laser_gate_refused", 0) or 0)
        self.beat_count[i] = int(getattr(f, "beat_count", 0) or 0)
        self.bar_count[i] = int(getattr(f, "bar_count", 0) or 0)
        # RL-BRIEF §4.5.2's per-surface accent lanes when the engine has
        # them; the single `moment` slot is the pre-§4.5 vocabulary, taken
        # on its rising edge, so both shapes read the same downstream.
        acc = getattr(f, "accents", None)
        if acc:
            for row in acc:
                try:
                    surf, name, t0, dur = (list(row) + [0.0, 0.0])[:4]
                except (TypeError, ValueError):
                    continue
                key = (str(surf), str(name), round(float(t0), 4))
                if not self.accents or self.accents[-1][:3] != key:
                    self.accents.append(key + (float(dur), float(t)))
        else:
            m = str(getattr(f, "moment", "") or "")
            t0 = round(float(getattr(f, "moment_t0", 0.0) or 0.0), 4)
            if m and (not self.accents or self.accents[-1][1] != m
                      or self.accents[-1][2] != t0):
                self.accents.append(
                    ("room", m, t0,
                     float(getattr(f, "moment_until", 0.0) or 0.0) - t0,
                     float(t)))
        if faulted:
            self.faults += 1
        self.n = i + 1

    # ── views ─────────────────────────────────────────────────────────
    def trim(self) -> "WireLog":
        """Cut every block down to the rows actually written. Called once
        after the run; every metric assumes it has happened."""
        n = self.n
        self.t = self.t[:n]
        self.las = self.las[:n]
        for k in ("mdim", "mstrobe", "mpan", "mtilt"):
            setattr(self, k, getattr(self, k)[:n])
        self.flags = self.flags[:n]
        for k in self._COLS_F32 + self._COLS_I32:
            setattr(self, k, getattr(self, k)[:n])
        if self.hz <= 0.0 and n > 2:
            self.hz = 1.0 / float(np.median(np.diff(self.t)))
        return self

    @property
    def dt(self) -> float:
        return (1.0 / self.hz) if self.hz > 0 else 0.025

    def name(self, arr, i=None) -> str:
        v = arr if i is None else arr[i]
        return self.names.names[int(v)]

    def runs(self, key: np.ndarray) -> list:
        """[(value, i0, i1, t0, dur_s)] for each maximal run of `key`.

        `key` is one value per frame (an interned id, or a packed state).
        The last run is closed at the last frame + one frame period, which
        is what the wire actually held."""
        n = self.n
        if n == 0:
            return []
        edges = np.flatnonzero(key[1:] != key[:-1]) + 1
        starts = np.concatenate(([0], edges))
        ends = np.concatenate((edges, [n]))
        dt = self.dt
        out = []
        for a, b in zip(starts, ends):
            t0 = float(self.t[a])
            t1 = float(self.t[b - 1]) + dt
            out.append((key[a], int(a), int(b), t0, t1 - t0))
        return out

    def wire_sha(self) -> str:
        """A stable content hash of everything that reached the wire.

        The byte-identity handle: two runs of one session must produce the
        same string, and any render-path change that claims to be a no-op
        must leave it untouched. Only WIRE bytes and published levels go
        in — never names, never timings — so a rename cannot make an
        identical room look different, and a re-timed identical room can.
        """
        h = hashlib.blake2b(digest_size=20)
        for a in (self.las, self.mdim, self.mstrobe, self.mpan, self.mtilt,
                  self.flags):
            h.update(np.ascontiguousarray(a).tobytes())
        for k in ("gain_ceiling", "gain_triangle", "master", "dim_lasers",
                  "dim_movers", "dim_ceiling", "dim_triangle"):
            h.update(np.ascontiguousarray(
                np.round(getattr(self, k), 6).astype(np.float64)).tobytes())
        return h.hexdigest()

    def surface_sha(self) -> dict:
        """Per-surface hashes, so a diff can say WHICH surface moved."""
        def _h(*arrs):
            h = hashlib.blake2b(digest_size=12)
            for a in arrs:
                h.update(np.ascontiguousarray(a).tobytes())
            return h.hexdigest()
        return {
            "lasers": _h(self.las),
            "movers": _h(self.mdim, self.mstrobe, self.mpan, self.mtilt),
            "ceiling": _h(np.round(self.gain_ceiling, 6).astype(np.float64)),
            "triangle": _h(np.round(self.gain_triangle, 6).astype(np.float64)),
        }

# ── ZQ03251 channel indices, 0-based inside the fixture's 16 bytes ────
# CH1..CH16 in the envelope's numbering are these + 1. Named here rather
# than imported so a metric reads like the brief's prose.
(LX_SWITCH, LX_COLOR, LX_FLOW, LX_GROUP, LX_PATTERN, LX_DYN, LX_DYNSPD,
 LX_SIZE, LX_SCALE, LX_ROT, LX_XFLIP, LX_YFLIP, LX_X, LX_Y, LX_WAVE,
 LX_DRAW) = range(16)

# The moment names that are LASER language. RL-diagnosis's list, written
# here rather than derived from the renderer — deriving it from what
# `dmx/laser.py` implements would assume the answer the probe is asking.
LASER_GESTURE_NAMES = ("beam_whip", "triple_pop", "laser_dark", "scissor_arm",
                       "sheet_drop", "fan_wipe", "laser_statement",
                       "scissor_hero")

LASER_ON_VALUE = 235             # ZQ03251Laser.ON_VALUE — CH1 is BINARY
WHITE_CH2 = 5                    # dmx.laser.FIXED_COLORS["white"]


def _m(value, *, spec: str, floor=None, cap=None, unit: str = "",
       note: str = "", detail=None) -> dict:
    """One metric row: the number, the brief row it answers, and whether it
    passes. `pass` is None when the row could not be evaluated (no section
    map, no authored event list) — an un-evaluated row must never read as a
    pass, which is how the shipped gate certified a dead surface."""
    ok = None
    if value is not None and (floor is not None or cap is not None):
        ok = True
        if floor is not None and not (value >= floor):
            ok = False
        if cap is not None and not (value <= cap):
            ok = False
    row = {"value": value, "spec": spec, "pass": ok}
    if floor is not None:
        row["floor"] = floor
    if cap is not None:
        row["cap"] = cap
    if unit:
        row["unit"] = unit
    if note:
        row["note"] = note
    if detail is not None:
        row["detail"] = detail
    return row


def _run_bounds(chg: np.ndarray, n: int) -> tuple:
    """(starts, ends) of maximal runs, given a per-gap change mask."""
    if n <= 0:
        return np.zeros(0, int), np.zeros(0, int)
    edges = np.flatnonzero(chg) + 1
    starts = np.concatenate(([0], edges)).astype(int)
    ends = np.concatenate((edges, [n])).astype(int)
    return starts, ends


def _longest(starts, ends, t, dt) -> tuple:
    """(dur_s, i0, i1) of the longest run, in wire time."""
    if len(starts) == 0:
        return 0.0, 0, 0
    durs = (t[ends - 1] - t[starts]) + dt
    k = int(np.argmax(durs))
    return float(durs[k]), int(starts[k]), int(ends[k])


def _sym_code(las: np.ndarray, mirror) -> np.ndarray:
    """Per-frame symmetry mode, DERIVED FROM THE WIRE (RL-BRIEF L10/S9).

    0 dark · 1 solo · 2 unison · 3 mirror · 4 crossed · 5 opposed.

    Room space, because that is the space L10 is written in: a mirrored
    unit's x_room is 1 - x_wire. MIRROR and CROSSED are both symmetric
    about centre — what separates them is which side each head is on, so
    the sign of the left unit's offset decides, exactly as §3.2's "L x 0.75
    / R x 0.25" crossed slam does.
    """
    n = las.shape[0]
    if las.shape[1] < 2:
        return np.zeros(n, np.int8)
    lit = las[:, :, LX_SWITCH] > 0
    x = las[:, :, LX_X].astype(np.float32) / 255.0
    for j, mir in enumerate(mirror[:las.shape[1]]):
        if mir:
            x[:, j] = 1.0 - x[:, j]
    dl, dr = x[:, 0] - 0.5, x[:, 1] - 0.5
    code = np.full(n, 5, np.int8)                       # opposed
    sym = np.abs(dl + dr) < 0.05
    code[sym & (dl <= 0)] = 3                           # mirror
    code[sym & (dl > 0)] = 4                            # crossed
    code[np.abs(dl - dr) < 0.03] = 2                    # unison
    both = lit[:, 0] & lit[:, 1]
    code[lit[:, 0] ^ lit[:, 1]] = 1                     # solo
    code[~(lit[:, 0] | lit[:, 1])] = 0                  # dark
    code[both & (np.abs(dl - dr) < 0.03)] = 2
    return code


SYM_NAMES = ("dark", "solo", "unison", "mirror", "crossed", "opposed")


def _debounce(codes: np.ndarray, min_run: int = 2) -> np.ndarray:
    """Collapse runs shorter than `min_run` into the mode before them.

    A symmetry mode is a STATEMENT variable (L10) — it changes on phrase
    boundaries. One frame of `opposed` while an x sweep crosses centre is
    the meter twitching, not the show changing its mind, and counting it
    would make an honest show fail §5.5's 2-4 changes per drop."""
    n = codes.size
    if n < 2 or min_run < 2:
        return codes
    out = codes.copy()
    edges = np.flatnonzero(out[1:] != out[:-1]) + 1
    starts = np.concatenate(([0], edges))
    ends = np.concatenate((edges, [n]))
    for a, b in zip(starts, ends):
        if a > 0 and (b - a) < min_run:
            out[a:b] = out[a - 1]
    return out


def _bars_of(t: np.ndarray, grid: dict) -> np.ndarray:
    bar_s = float(grid["beats_per_bar"]) * 60.0 / float(grid["bpm"])
    return np.floor((t - float(grid.get("downbeat0_s", 0.0))) / bar_s
                    ).astype(np.int64)


def _slot_of(t: np.ndarray, grid: dict) -> np.ndarray:
    """Sixteenth slot inside the bar (16 slots in 4/4, 12 in 3/4)."""
    beat_s = 60.0 / float(grid["bpm"])
    bpb = int(grid["beats_per_bar"])
    beats = (t - float(grid.get("downbeat0_s", 0.0))) / beat_s
    return np.floor((beats % bpb) * 4.0).astype(np.int64)


def _windows(mask: np.ndarray, t: np.ndarray, dt: float, minlen: int = 1):
    """[(t0, t1, i0, i1)] for every True run in `mask`."""
    out = []
    if mask.size == 0:
        return out
    d = np.diff(mask.astype(np.int8))
    starts = list(np.flatnonzero(d == 1) + 1)
    ends = list(np.flatnonzero(d == -1) + 1)
    if mask[0]:
        starts.insert(0, 0)
    if mask[-1]:
        ends.append(mask.size)
    for a, b in zip(starts, ends):
        if b - a >= minlen:
            out.append((float(t[a]), float(t[b - 1]) + dt, int(a), int(b)))
    return out


def _sec_mask(log, kinds, sections) -> np.ndarray:
    """Frame mask for every section whose `kind` is in `kinds`."""
    m = np.zeros(log.n, bool)
    for s in sections or ():
        if str(s.get("kind", "")) in kinds:
            m |= (log.t >= float(s["t0"])) & (log.t < float(s["t1"]))
    return m


def _wire_lock_span(log: "WireLog") -> tuple:
    """(t0, t1) of the LOCKED_HARD window this log carries, or None.

    A driver that knows the transitions can stamp `log.locked_hard_t`. When
    it has not, the AUTHORED DISPATCHES are the evidence already in the
    log: nothing authored may fire on an unproven position, so the Director
    dispatches its first cue at the hard lock (it seeks with
    `reassert=True` there) and never before. An auto render has no
    dispatches at all and therefore no window — which is right, because a
    generative room has no show to scope to."""
    if log.n <= 1:
        return None
    t_end = float(log.t[-1]) + log.dt
    lock = getattr(log, "locked_hard_t", None)
    if lock is None and log.dispatches:
        try:
            lock = min(float(d[0]) for d in log.dispatches)
        except (TypeError, ValueError, IndexError):
            lock = None
    if lock is None:
        return None
    lock = max(float(log.t[0]), float(lock))
    return (lock, t_end) if t_end - lock > 1e-9 else None


def _wire_view(log: "WireLog", t0: float, t1: float) -> "WireLog":
    """A read-only slice of a log, shaped exactly like a log.

    Deliberately a shallow copy with sliced columns rather than a new
    capture: every metric below reads the same attributes, so windowing is
    one function instead of a mask threaded through four hundred lines."""
    import copy                                          # noqa: WPS433
    i0 = int(np.searchsorted(log.t[:log.n], t0, "left"))
    i1 = int(np.searchsorted(log.t[:log.n], t1, "right"))
    sub = copy.copy(log)
    sub.t = log.t[i0:i1]
    sub.las = log.las[i0:i1]
    for k in ("mdim", "mstrobe", "mpan", "mtilt"):
        setattr(sub, k, getattr(log, k)[i0:i1])
    sub.flags = log.flags[i0:i1]
    for k in WireLog._COLS_F32 + WireLog._COLS_I32:
        setattr(sub, k, getattr(log, k)[i0:i1])
    sub.n = max(0, i1 - i0)
    sub.accents = [a for a in log.accents
                   if t0 - 1e-9 <= float(a[-1]) < t1]
    sub.dispatches = [d for d in log.dispatches
                      if t0 - 1e-9 <= float(d[0]) < t1]
    return sub


def wire_metrics(log: "WireLog", *, grid: dict, sections=(), events=(),
                 regime: str = "A", label: str = "",
                 authored_rests=(), y_band: tuple = None,
                 speed_cap: int = None, window=None) -> dict:
    """Every RL-BRIEF §5 row the WIRE can answer, over the window the SHOW
    owns — with the whole render reported beside it.

    `window`:
      * omitted — the LOCKED_HARD span when the log carries the evidence
        (`locked_hard_t`, or the first authored dispatch), else the whole
        render. This is the fix for engine_integration.json open issue 5:
        unscoped, the integration probe reported 43 unrequested state
        changes, mover dimmer byte 255, triangle gain 1.0 and a ceiling
        exceedance window of 0.000-69.900 s. Scoped to its LOCKED_HARD
        window the SAME render reports 0, 63, 0.25 and one 0.4 s exempt
        window. Every one of those pre-lock numbers is the generative room
        behaving correctly before the show takes over — `exclusive` binds
        from LOCKED_HARD to show end, and the probe locks at 69.9 s
        because its first anchor is at 69.335. Reported unscoped they are
        an upper bound on the show, not the show's own number.
      * `(t0, t1)` — measure exactly that span (`None` on either end means
        "from the first frame" / "to the last").
      * `"all"` / `False` — the whole render, the pre-v2.0 behaviour.

    `metrics` and `detail` are the WINDOW's. `whole_render.metrics` carries
    the unscoped numbers so nothing is hidden, and `wire_sha` /
    `surface_sha` stay the WHOLE render's — they are the byte-identity
    handle and must not move because a report was scoped.
    """
    kw = dict(grid=grid, sections=sections, events=events, regime=regime,
              label=label, authored_rests=authored_rests, y_band=y_band,
              speed_cap=speed_cap)
    if window is None:
        span = _wire_lock_span(log)
        source = "LOCKED_HARD (from the log's own transitions)"
    elif window is False or (isinstance(window, str)
                             and str(window).lower() == "all"):
        span, source = None, "whole render (requested)"
    else:
        a, b = (list(window) + [None, None])[:2]
        span = (float(log.t[0]) if a is None else float(a),
                (float(log.t[-1]) + log.dt) if b is None else float(b))
        source = "caller"
    t_all = (round(float(log.t[0]), 3),
             round(float(log.t[-1]) + log.dt, 3)) if log.n else (0.0, 0.0)
    if span is not None:
        held = int(np.count_nonzero((log.t[:log.n] >= span[0])
                                    & (log.t[:log.n] <= span[1])))
        if held < 2 or held == log.n:
            # an empty window measures nothing, and a window that IS the
            # render must not pay for a second pass
            source = ("whole render (the requested window holds %d frame(s))"
                      % held) if held < 2 else source + " = the whole render"
            span = None
    if span is None:
        rep = _wire_metrics_span(log, **kw)
        rep["window"] = {"t0": t_all[0], "t1": t_all[1], "source": source,
                         "frames": rep["frames"], "scoped": False,
                         "render_t0": t_all[0], "render_t1": t_all[1]}
        return rep
    rep = _wire_metrics_span(_wire_view(log, span[0], span[1]), **kw)
    whole = _wire_metrics_span(log, **kw)
    rep["window"] = {"t0": round(span[0], 3), "t1": round(span[1], 3),
                     "source": source, "frames": rep["frames"],
                     "scoped": True,
                     "render_t0": t_all[0], "render_t1": t_all[1]}
    rep["whole_render"] = {"frames": whole["frames"],
                           "dur_s": whole["dur_s"],
                           "metrics": whole["metrics"]}
    # identity is the RENDER's, never the window's
    rep["wire_sha"] = log.wire_sha()
    rep["surface_sha"] = log.surface_sha()
    return rep


def _wire_metrics_span(log: "WireLog", *, grid: dict, sections=(), events=(),
                       regime: str = "A", label: str = "",
                       authored_rests=(), y_band: tuple = None,
                       speed_cap: int = None) -> dict:
    """Every RL-BRIEF §5 row the WIRE can answer, from one trimmed log.

    What this deliberately does NOT do: anything that needs the EXPANDED
    AUTHORED LIST rather than the wire (L4's events-per-bar on authored
    events, L7's authored-slot histogram, L15's escalation score, L16's
    name whitelist). Those are the validator's half of §5 and they are
    listed by name in `not_computed_here`, because a metric that silently
    does not exist is how "15 of 18 gestures render nothing" shipped
    twice.
    """
    n = log.n
    dt = log.dt
    t = log.t
    las = log.las
    out_metrics: dict = {}
    detail: dict = {}
    bar_s = float(grid["beats_per_bar"]) * 60.0 / float(grid["bpm"])
    beat_s = 60.0 / float(grid["bpm"])
    bars = _bars_of(t, grid)
    if y_band is None:
        y_band = (int(getattr(cfg, "LASER_Y_MIN", 0)),
                  int(getattr(cfg, "LASER_Y_MAX", 255)))
    if speed_cap is None:
        # dmx.laser._speed_cap(): config may only LOWER 220, never raise it.
        speed_cap = min(220, int(getattr(cfg, "LASER_MAX_SPEED_VAL", 220)))
    drop_m = _sec_mask(log, ("drop",), sections)
    build_m = _sec_mask(log, ("build",), sections)
    has_sections = bool(sections)

    # ══ 1. Distinct-state duration + max static stretch (§5.3) ═══════
    flat = las.reshape(n, -1)
    chg_las = np.any(flat[1:] != flat[:-1], axis=1) if n > 1 \
        else np.zeros(0, bool)
    st, en = _run_bounds(chg_las, n)
    dur_las, i0, i1 = _longest(st, en, t, dt)
    detail["laser_wire_static_stretch"] = {
        "dur_s": round(dur_las, 3), "t0": round(float(t[i0]), 3),
        "t1": round(float(t[i1 - 1]) + dt, 3),
        "bytes": [[int(v) for v in las[i0, j]] for j in range(las.shape[1])],
    }
    out_metrics["laser_wire_static_stretch_s_max"] = _m(
        round(dur_las, 3), spec="§5.3 laser any-change gap (whole song)",
        cap=None, unit="s",
        note="the longest run of 32 IDENTICAL laser bytes on the wire")

    # STATEMENT state, §5.1: (CH2, CH4, CH5, symmetry, size q0.1, y q0.1).
    sym = _debounce(_sym_code(las, log.laser_mirror), 2)
    q = lambda a: (a.astype(np.int32) // 26)          # noqa: E731  (0.1 of 255)
    stmt = sym.astype(np.int64)
    for j in range(las.shape[1]):
        for arr in (las[:, j, LX_COLOR].astype(np.int64),
                    las[:, j, LX_GROUP].astype(np.int64),
                    las[:, j, LX_PATTERN].astype(np.int64),
                    q(las[:, j, LX_SIZE]).astype(np.int64),
                    q(las[:, j, LX_Y]).astype(np.int64)):
            stmt = stmt * 257 + arr
    chg_stmt = (stmt[1:] != stmt[:-1]) if n > 1 else np.zeros(0, bool)
    st_s, en_s = _run_bounds(chg_stmt, n)
    dur_stmt, s0, s1 = _longest(st_s, en_s, t, dt)
    detail["laser_statement_hold"] = {
        "dur_s": round(dur_stmt, 3), "bars": round(dur_stmt / bar_s, 2),
        "t0": round(float(t[s0]), 3), "t1": round(float(t[s1 - 1]) + dt, 3),
        "symmetry": SYM_NAMES[int(sym[s0])],
        "cue": log.name(log.cue, s0),
    }
    out_metrics["laser_statement_hold_bars_max"] = _m(
        round(dur_stmt / bar_s, 2),
        spec="§5.3 laser statement hold anywhere", cap=16.0, unit="bars")
    out_metrics["laser_statement_hold_s_max"] = _m(
        round(dur_stmt, 3), spec="§5.3 laser statement hold anywhere",
        unit="s")

    # The RESOLVED cue hold — the pin the shipped gate could not see,
    # because `frame.laser_cue` said something else the whole time.
    cue_runs = log.runs(log.cue)
    cue_rows = [{"cue": log.names.names[int(v)], "t0": round(t0, 3),
                 "dur_s": round(d, 3), "bars": round(d / bar_s, 2)}
                for v, _a, _b, t0, d in cue_runs]
    cue_rows.sort(key=lambda r: -r["dur_s"])
    detail["laser_cue_holds"] = cue_rows[:12]
    worst_cue = cue_rows[0] if cue_rows else {"cue": "", "dur_s": 0.0}
    # `authored` is EXEMPT from the capped row. It is not a look held too
    # long — it is the CONTAINER that plays the schedule, pinned once at
    # bar 0 and resolved for the whole show by construction, so the row
    # that catches the diagnosis's 88-second `ambient_lines` pin would be a
    # guaranteed false failure on exactly the shows the rebuild is for
    # (the integration probe holds it 149.1 s / 55.9 bars). The hold that
    # matters underneath it is `laser_statement_hold_bars_max`, which the
    # same probe clears at 2.1 bars — and T2's L6 measures the authored
    # statement list the same way. The seconds row keeps the raw number.
    gated = [r for r in cue_rows if r["cue"] not in AUTHORED_CUE_NAMES]
    worst_gated = gated[0] if gated else {"cue": "", "dur_s": 0.0}
    out_metrics["laser_cue_hold_s_max"] = _m(
        worst_cue["dur_s"],
        spec="§5.3 laser statement hold (resolved cue on the wire)",
        unit="s", note="cue %r" % worst_cue["cue"])
    out_metrics["laser_cue_hold_bars_max"] = _m(
        round(worst_gated["dur_s"] / bar_s, 2),
        spec="§5.3 laser statement hold anywhere", cap=16.0, unit="bars",
        note="cue %r (the %s container is exempt: it is the schedule "
             "player, not a look — laser_statement_hold_bars_max carries "
             "the hold underneath it)"
             % (worst_gated["cue"], "/".join(sorted(AUTHORED_CUE_NAMES))))

    # Per-surface distinct-state durations + static stretch.
    def _surface_stats(key_chg, name):
        s_, e_ = _run_bounds(key_chg, n)
        d_, a_, b_ = _longest(s_, e_, t, dt)
        durs = (t[e_ - 1] - t[s_]) + dt
        detail.setdefault("surface_states", {})[name] = {
            "distinct_runs": int(len(s_)),
            "static_stretch_s_max": round(float(d_), 3),
            "static_stretch_t0": round(float(t[a_]), 3),
            "median_run_s": round(float(np.median(durs)), 3) if len(s_) else 0.0,
        }
        return float(d_)

    mov_flat = np.concatenate(
        (log.mdim, log.mstrobe, (log.mpan >> 6).astype(np.uint16),
         (log.mtilt >> 6).astype(np.uint16)), axis=1)
    chg_mov = np.any(mov_flat[1:] != mov_flat[:-1], axis=1) if n > 1 \
        else np.zeros(0, bool)
    mov_static = _surface_stats(chg_mov, "movers")
    _surface_stats(chg_las, "lasers")
    gc = np.round(log.gain_ceiling, 4)
    gt = np.round(log.gain_triangle, 4)
    led_key = log.led.astype(np.int64) * 100003 + (gc * 1000).astype(np.int64)
    tri_key = (gt * 1000).astype(np.int64)
    _surface_stats((led_key[1:] != led_key[:-1]) if n > 1
                   else np.zeros(0, bool), "ceiling")
    _surface_stats((tri_key[1:] != tri_key[:-1]) if n > 1
                   else np.zeros(0, bool), "triangle")
    out_metrics["mover_wire_static_stretch_s_max"] = _m(
        round(mov_static, 3), spec="§5.3 mover wire-state change gap",
        unit="s")
    # The task's headline row, per surface: the longest run of IDENTICAL
    # wire on each of the four surfaces, and how many distinct states each
    # one visited. A surface with 5 distinct states over 4 minutes is
    # wallpaper however busy its published program name looks.
    # What each surface's "wire state" IS, said out loud, because two of
    # these four are levels rather than pixels and a reader who assumes
    # otherwise will misread a long stretch as a dead surface.
    _WHAT = {
        "lasers": "all 32 DMX bytes (2 units x 16)",
        "movers": "every head's dimmer + strobe + pan + tilt bytes",
        "ceiling": "the published LED PROGRAM and the ceiling OUTPUT GAIN "
                   "(master x dim_ceiling) — not the pixels: the pixel "
                   "content comes from the LedShow host, which is not on "
                   "the DMX thread",
        "triangle": "the triangle OUTPUT GAIN (master x dim_triangle) — "
                    "not the pixels, same reason",
    }
    for _sk, _sv in (detail.get("surface_states") or {}).items():
        out_metrics["%s_static_stretch_s_max" % _sk] = _m(
            _sv["static_stretch_s_max"],
            spec="§5.3 per-surface max static stretch (wire)", unit="s",
            note="from t=%.3f; state = %s"
                 % (_sv["static_stretch_t0"], _WHAT.get(_sk, "the wire")))
        out_metrics["%s_distinct_wire_states" % _sk] = _m(
            _sv["distinct_runs"],
            spec="§5.1 distinct-state durations (wire runs)", unit="runs",
            note="state = %s" % _WHAT.get(_sk, "the wire"))
    led_runs = log.runs(log.led)
    led_hold = max([d for _v, _a, _b, _t0, d in led_runs] or [0.0])
    out_metrics["led_program_hold_bars_max"] = _m(
        round(led_hold / bar_s, 2), spec="§5.3 LED program hold", unit="bars")

    # Section-scoped versions of the same rows.
    def _gap_in(mask, chg):
        if not mask.any():
            return None
        idx = np.flatnonzero(mask)
        sub_chg = np.zeros(len(idx) - 1, bool) if len(idx) > 1 \
            else np.zeros(0, bool)
        for k in range(len(idx) - 1):
            a, b = idx[k], idx[k + 1]
            sub_chg[k] = bool(chg[a:b].any()) if b > a else False
        s_, e_ = _run_bounds(sub_chg, len(idx))
        if not len(s_):
            return None
        durs = (t[idx[e_ - 1]] - t[idx[s_]]) + dt
        return float(durs.max())

    if has_sections:
        g_drop = _gap_in(drop_m, chg_las)
        g_build = _gap_in(build_m, chg_las)
        out_metrics["laser_any_change_gap_s_max_drop"] = _m(
            None if g_drop is None else round(g_drop, 3),
            spec="§5.3 laser any-change gap inside a drop",
            cap=round(beat_s, 4), unit="s")
        out_metrics["laser_any_change_gap_s_max_build"] = _m(
            None if g_build is None else round(g_build, 3),
            spec="§5.3 laser any-change gap inside a build (last 16 bars)",
            cap=round(2.0 * beat_s, 4), unit="s")
        s_drop = _gap_in(drop_m, chg_stmt)
        out_metrics["laser_statement_hold_bars_max_drop"] = _m(
            None if s_drop is None else round(s_drop / bar_s, 2),
            spec="§5.3 laser statement hold inside a drop", cap=8.0,
            unit="bars")
        m_drop = _gap_in(drop_m, chg_mov)
        out_metrics["mover_change_gap_bars_max_drop"] = _m(
            None if m_drop is None else round(m_drop / bar_s, 2),
            spec="§5.3 mover wire-state change gap inside a drop", cap=1.0,
            unit="bars")
        led_chg = ((led_key[1:] != led_key[:-1]) if n > 1
                   else np.zeros(0, bool))
        l_drop = _gap_in(drop_m, led_chg)
        out_metrics["led_any_change_gap_s_max_drop"] = _m(
            None if l_drop is None else round(l_drop, 3),
            spec="§5.3 LED any-change gap inside a drop",
            cap=round(beat_s, 4), unit="s")
        led_hold_drop = _gap_in(drop_m, (log.led[1:] != log.led[:-1])
                                if n > 1 else np.zeros(0, bool))
        out_metrics["led_program_hold_bars_max_drop"] = _m(
            None if led_hold_drop is None else round(led_hold_drop / bar_s, 2),
            spec="§5.3 LED program hold inside a drop", cap=4.0, unit="bars")

    # Bars whose laser wire / statement differs from the previous bar.
    def _bar_diff_pct(key, mask):
        sel = np.flatnonzero(mask) if mask is not None else np.arange(n)
        if sel.size == 0:
            return None, 0
        bb = bars[sel]
        ub = np.unique(bb)
        if ub.size < 2:
            return None, int(ub.size)
        sigs = [hash(key[sel][bb == b].tobytes()) for b in ub]
        diff = sum(1 for k in range(1, len(sigs)) if sigs[k] != sigs[k - 1])
        return 100.0 * diff / float(len(sigs) - 1), int(ub.size)

    pct_song, nb = _bar_diff_pct(flat, None)
    out_metrics["laser_wire_bar_diff_pct_song"] = _m(
        None if pct_song is None else round(pct_song, 1),
        spec="§5.3 bars whose laser wire state differs from the previous bar",
        floor=50.0, unit="%", note="%d bars" % nb)
    if has_sections:
        pct_drop, nbd = _bar_diff_pct(stmt.reshape(-1, 1), drop_m)
        out_metrics["laser_statement_bar_diff_pct_drop"] = _m(
            None if pct_drop is None else round(pct_drop, 1),
            spec="§5.3 bars whose laser statement differs, drops",
            floor=80.0, unit="%", note="%d drop bars" % nbd)

    # ══ 2. Laser change rate per bar (§5.5) ══════════════════════════
    chg_idx = np.flatnonzero(chg_las) + 1
    per_bar = np.bincount(bars[chg_idx] - bars.min(),
                          minlength=int(bars.max() - bars.min() + 1)) \
        if chg_idx.size else np.zeros(int(bars.max() - bars.min() + 1), int)
    detail["laser_changes_per_bar"] = [int(v) for v in per_bar]
    out_metrics["laser_byte_change_events_per_bar_median"] = _m(
        float(np.median(per_bar)) if per_bar.size else 0.0,
        spec="§5.5 laser byte-change events per bar (wire)", unit="ev/bar")
    if has_sections and drop_m.any():
        dbars = np.unique(bars[drop_m])
        vals = per_bar[dbars - bars.min()]
        out_metrics["laser_byte_change_events_per_bar_drop_min"] = _m(
            int(vals.min()) if vals.size else 0,
            spec="§5.5 laser byte-change events per bar, drop body",
            floor=6.0, unit="ev/bar")
        out_metrics["laser_byte_change_events_per_bar_drop_median"] = _m(
            float(np.median(vals)) if vals.size else 0.0,
            spec="§5.5 laser byte-change events per bar, drop body",
            floor=6.0, unit="ev/bar")

    # ══ 3. Anti-periodicity on the WIRE (§5.4 / L7a,b) ═══════════════
    slots = _slot_of(t, grid)
    nslot = 16 if int(grid["beats_per_bar"]) == 4 else 12
    ent_floor = 0.75 if nslot == 16 else 0.70
    slot_floor = 8 if nslot == 16 else 6
    win_rows = []
    if chg_idx.size:
        b0, b1 = int(bars.min()), int(bars.max())
        for wb in range(b0, b1 + 1, 8):
            sel = chg_idx[(bars[chg_idx] >= wb) & (bars[chg_idx] < wb + 8)]
            if sel.size < 8:
                continue
            h = np.bincount(slots[sel], minlength=nslot).astype(float)
            p = h / h.sum()
            nz = p[p > 0]
            ent = float(-(nz * np.log(nz)).sum() / np.log(nslot))
            gaps = np.round(np.diff(t[sel]) / (beat_s / 4.0)).astype(int)
            gh = np.bincount(np.clip(gaps, 0, 64))
            kind = "drop" if drop_m[sel].mean() > 0.5 else (
                "build" if build_m[sel].mean() > 0.5 else "other")
            win_rows.append({
                "bar0": wb, "kind": kind, "events": int(sel.size),
                "slot_entropy": round(ent, 3),
                "slot_max_share": round(float(p.max()), 3),
                "distinct_slots": int((h > 0).sum()),
                "modal_gap_share": round(float(gh.max() / max(1, gh.sum())), 3),
                "distinct_gaps": int((gh > 0).sum()),
            })
    detail["antiperiodicity_windows"] = win_rows
    prio = [w for w in win_rows if w["kind"] in ("drop", "build")] or win_rows
    if prio:
        out_metrics["laser_slot_entropy_min"] = _m(
            min(w["slot_entropy"] for w in prio),
            spec="§5.4 normalised slot entropy per 8-bar window",
            floor=ent_floor)
        out_metrics["laser_slot_max_share_max"] = _m(
            max(w["slot_max_share"] for w in prio),
            spec="§5.4 max single-slot share", cap=0.25)
        out_metrics["laser_distinct_slots_min"] = _m(
            min(w["distinct_slots"] for w in prio),
            spec="§5.4 distinct slots used", floor=float(slot_floor))
        out_metrics["laser_modal_gap_share_max"] = _m(
            max(w["modal_gap_share"] for w in prio),
            spec="§5.4 modal inter-event gap share", cap=0.35)
        out_metrics["laser_distinct_gap_values_min"] = _m(
            min(w["distinct_gaps"] for w in prio),
            spec="§5.4 distinct gap values per window", floor=4.0)

    # ══ 4. Pin, colour and emission (§5.5 / L3 / L9) ═════════════════
    dl = log.dim_lasers
    out_metrics["dim_lasers_min"] = _m(
        round(float(dl.min()), 4) if n else None,
        spec="§5.5 dim_lasers on every frame = 1.0", floor=1.0)
    out_metrics["dim_lasers_below_1_frames"] = _m(
        int((dl < 0.999).sum()),
        spec="§5.5 dim_lasers on every frame = 1.0", cap=0.0, unit="frames")
    ch1 = las[:, :, LX_SWITCH]
    bad_ch1 = (ch1 != 0) & (ch1 != LASER_ON_VALUE)
    out_metrics["ch1_non_binary_frames"] = _m(
        int(bad_ch1.any(axis=1).sum()),
        spec="§5.5 CH1 in {0, 235}; L3 the pin is a gate, not a level",
        cap=0.0, unit="frames")
    armed = (log.flags & 1).astype(bool) & ~((log.flags & 2).astype(bool))
    lit_any = (ch1 > 0).any(axis=1)
    dark_armed = armed & ~lit_any
    out_metrics["laser_dark_pct_armed"] = _m(
        round(100.0 * float(dark_armed.sum()) / max(1, int(armed.sum())), 2),
        spec="§5.7 laser dark share (armed time)", unit="%")
    if has_sections and drop_m.any():
        out_metrics["laser_dark_pct_drop"] = _m(
            round(100.0 * float((dark_armed & drop_m).sum())
                  / max(1, int(drop_m.sum())), 2),
            spec="§5.7 total laser-dark time inside a drop <= 15 %",
            cap=15.0, unit="%")
    # "never dark outside authored rests" (L3). Two of the three ways a show
    # takes the beams away ARE visible here: the resolved cue is `off`, or
    # the laser dim sits under the fixture's emission threshold
    # (dmx.laser._MASTER_MIN = 0.05). The third — a gate event / `lit:false`
    # inside an authored state — lives in the EXPANDED LIST, so pass those
    # windows in as `authored_rests` and this becomes a hard row; without
    # them it stays ADVISORY, because a cue's own legitimate gate chop is
    # indistinguishable from an unauthored blackout when all you have is the
    # wire. Reporting it as a failure either way would be the same sin as
    # reporting a pass either way.
    cue_off = np.array([log.names.names[int(v)] in ("off", "")
                        for v in log.cue])
    emit_min = float(getattr(cfg, "LASER_MASTER_MIN", 0.05))
    authored_rest = cue_off | (dl < emit_min)
    for r0, r1 in (authored_rests or ()):
        authored_rest |= (t >= float(r0)) & (t < float(r1))
    unauthored_dark = dark_armed & ~authored_rest
    out_metrics["laser_dark_outside_authored_rest_frames"] = _m(
        int(unauthored_dark.sum()),
        spec="§5.5 every lit-state frame with no gate event has CH1 = 235",
        cap=(0.0 if authored_rests else None), unit="frames",
        note=("frames armed + cue live + dim up, yet CH1 = 0 on both units"
              if authored_rests else
              "ADVISORY until the expanded list supplies authored_rests: a "
              "cue's own gate chop reads the same as an unauthored blackout "
              "on the wire alone"))
    detail["laser_dark_windows"] = [
        {"t0": round(a, 3), "t1": round(b, 3), "cue": log.name(log.cue, i)}
        for a, b, i, _j in _windows(unauthored_dark, t, dt, minlen=2)][:24]

    hues = np.zeros(n, np.int32)
    c2 = las[:, :, LX_COLOR].astype(np.int32)
    lit = ch1 > 0
    for k in range(n):
        vals = c2[k][lit[k]]
        hues[k] = len(np.unique(vals)) if vals.size else 0
    out_metrics["laser_hues_per_frame_max"] = _m(
        int(hues.max()) if n else 0,
        spec="§5.5 distinct CH2 hues across both units per frame", cap=2.0)
    white = ((c2 == WHITE_CH2) & lit).any(axis=1)
    wruns = _windows(white, t, dt)
    out_metrics["laser_white_run_frames_max"] = _m(
        max([int(round((b - a) / dt)) for a, b, _i, _j in wruns] or [0]),
        spec="§5.5 white run length (CH2 = 5)", cap=4.0, unit="frames")
    c2key = c2[:, 0].astype(np.int64) * 257 + (
        c2[:, 1].astype(np.int64) if c2.shape[1] > 1 else 0)
    c2chg = np.flatnonzero(c2key[1:] != c2key[:-1]) + 1 if n > 1 \
        else np.zeros(0, int)
    if c2chg.size:
        pb = np.bincount(bars[c2chg] - bars.min())
        out_metrics["laser_ch2_changes_per_bar_max"] = _m(
            int(pb.max()),
            spec="§5.5 CH2 changes per bar outside build bar -1 / split lane",
            cap=None, unit="/bar",
            note="raw count; the licensed-lane exemption is the validator's")

    sym_runs = log.runs(sym.astype(np.int32))
    detail["symmetry_runs"] = [
        {"mode": SYM_NAMES[int(v)], "t0": round(t0, 3), "dur_s": round(d, 3)}
        for v, _a, _b, t0, d in sym_runs][:40]
    if has_sections:
        for s in sections or ():
            if str(s.get("kind")) != "drop":
                continue
            mm = (t >= float(s["t0"])) & (t < float(s["t1"]))
            k = sym[mm]
            nch = int((k[1:] != k[:-1]).sum()) if k.size > 1 else 0
            detail.setdefault("symmetry_changes_per_drop", []).append(
                {"section": s.get("name", ""), "changes": nch})
        vals = [r["changes"] for r
                in detail.get("symmetry_changes_per_drop", [])]
        if vals:
            # ADVISORY, deliberately ungated. §5.5's "2-4 changes per drop"
            # is about the STATEMENT variable an author writes
            # (`lasers.state.symmetry`), and the wire cannot tell that apart
            # from a T5 x-step lane crossing the centre every sixteenth —
            # which is exactly what `dot_scan` does, and what makes this
            # read 26 on a show with no authored symmetry at all. The
            # validator owns this row off the expanded list; the number
            # here is context, and gating on it would be a fake failure.
            out_metrics["laser_symmetry_changes_per_drop_min"] = _m(
                min(vals), spec="§5.5 symmetry-mode changes per drop "
                                "(WIRE-DERIVED, advisory - validator owns "
                                "the authored row)")
            out_metrics["laser_symmetry_changes_per_drop_max"] = _m(
                max(vals), spec="§5.5 symmetry-mode changes per drop "
                                "(WIRE-DERIVED, advisory - validator owns "
                                "the authored row)")

    out_metrics["laser_gate_refused"] = _m(
        int(log.gate_refused.max()) if n else 0,
        spec="§5.5 laser_gate_refused count", cap=0.0,
        note="0 until dmx/laser.py publishes the counter (RL-BRIEF §4.4.5)")

    # ══ 5. Bed level compliance (§5.7 / L12) ═════════════════════════
    mdim_max = int(log.mdim.max()) if n else 0
    over_mov = (log.mdim > BED_DIM_BYTE_MAX).any(axis=1)
    gceil_max = float(gc.max()) if n else 0.0
    gtri_max = float(gt.max()) if n else 0.0
    over_ceil = gc > (BED_LEVEL + BED_GAIN_TOL)
    over_tri = gt > (BED_LEVEL + BED_GAIN_TOL)
    led_names = np.array([log.names.names[int(v)] for v in log.led])
    mom_names = np.array([log.names.names[int(v)] for v in log.moment])
    exempt = np.array([(a in STROBE_CLASS_LED) or (b in STROBE_CLASS_MOMENT)
                       for a, b in zip(led_names, mom_names)])
    ceil_windows = []
    for a, b, i, j in _windows(over_ceil, t, dt):
        ex = bool(exempt[i:j].all())
        ceil_windows.append({
            "t0": round(a, 3), "t1": round(b, 3), "dur_s": round(b - a, 3),
            "beats": round((b - a) / beat_s, 2),
            "gain_max": round(float(gc[i:j].max()), 3),
            "led": sorted(set(led_names[i:j].tolist()))[:3],
            "moment": sorted(set(x for x in mom_names[i:j].tolist() if x))[:3],
            "strobe_class_exempt": ex,
        })
    detail["ceiling_bed_exceed_windows"] = ceil_windows[:40]
    detail["triangle_bed_exceed_windows"] = [
        {"t0": round(a, 3), "t1": round(b, 3), "dur_s": round(b - a, 3),
         "gain_max": round(float(gt[i:j].max()), 3)}
        for a, b, i, j in _windows(over_tri, t, dt)][:40]
    detail["mover_bed_exceed_windows"] = [
        {"t0": round(a, 3), "t1": round(b, 3), "dur_s": round(b - a, 3),
         "byte_max": int(log.mdim[i:j].max())}
        for a, b, i, j in _windows(over_mov, t, dt)][:40]
    n_ceil_unexempt = sum(1 for w in ceil_windows
                          if not w["strobe_class_exempt"])
    out_metrics["mover_dimmer_byte_max"] = _m(
        mdim_max, spec="§5.7 Regime A: max mover dimmer byte", cap=64.0,
        unit="byte")
    out_metrics["mover_bed_exceed_frames"] = _m(
        int(over_mov.sum()), spec="§5.7 Regime A: max mover dimmer byte",
        cap=0.0, unit="frames")
    out_metrics["ceiling_gain_max"] = _m(
        round(gceil_max, 4), spec="§5.7 Regime A: ceiling output gain",
        cap=BED_LEVEL + BED_GAIN_TOL)
    out_metrics["ceiling_bed_exceed_windows_unexempt"] = _m(
        n_ceil_unexempt,
        spec="§5.7 ceiling gain <= 0.25 (strobe-class WLED events exempt)",
        cap=0.0, unit="windows",
        note="%d exceedance windows total, %d strobe-class exempt"
             % (len(ceil_windows), len(ceil_windows) - n_ceil_unexempt))
    out_metrics["triangle_gain_max"] = _m(
        round(gtri_max, 4), spec="§5.7 Regime A: triangle output gain",
        cap=BED_LEVEL + BED_GAIN_TOL)
    out_metrics["triangle_bed_exceed_frames"] = _m(
        int(over_tri.sum()), spec="§5.7 Regime A: triangle output gain",
        cap=0.0, unit="frames",
        note="dim_triangle is RL-BRIEF §4.6 new engine work; before it "
             "lands the triangle rides the master alone and this is the "
             "measurement that says so")

    # ══ 6. Safety (§5.7 / L13 / the envelope's hard limits) ══════════
    y = las[:, :, LX_Y]
    oob = {
        "ch14_outside_y_band": int((((y < y_band[0]) | (y > y_band[1]))
                                    & (ch1 > 0)).any(axis=1).sum()),
        "ch11_nonzero": int((las[:, :, LX_XFLIP] != 0).any(axis=1).sum()),
        "ch4_ge_192": int((las[:, :, LX_GROUP] >= 192).any(axis=1).sum()),
        "ch6_gt_1": int((las[:, :, LX_DYN] > 1).any(axis=1).sum()),
        "ch9_nonzero": int((las[:, :, LX_SCALE] != 0).any(axis=1).sum()),
        "speed_over_cap": int(np.any(
            las[:, :, [LX_FLOW, LX_DYNSPD, LX_SCALE, LX_WAVE]] > speed_cap,
            axis=(1, 2)).sum()),
    }
    detail["out_of_band"] = oob
    out_metrics["laser_out_of_band_frames"] = _m(
        int(sum(oob.values())),
        spec="§5.7 CH14 in band; CH11 = 0; CH4 < 192; CH6 <= 1; CH9 = 0; "
             "speed bytes <= cap", cap=0.0, unit="frames")

    # CH1 edges in any sliding 1 s window, per unit (L13 / §5.7).
    win = max(1, int(round(1.0 / dt)))
    edge_max, edge_at, edge_by_unit = 0, 0.0, []
    for j in range(ch1.shape[1]):
        e = (ch1[1:, j] != ch1[:-1, j]).astype(np.int32)
        if e.size < win:
            edge_by_unit.append(int(e.sum()))
            continue
        cs = np.concatenate(([0], np.cumsum(e)))
        roll = cs[win:] - cs[:-win]
        k = int(np.argmax(roll)) if roll.size else 0
        edge_by_unit.append(int(roll.max()) if roll.size else int(e.sum()))
        if edge_by_unit[-1] > edge_max:
            edge_max, edge_at = edge_by_unit[-1], float(t[k])
    detail["ch1_edges_per_unit"] = edge_by_unit
    detail["ch1_edge_peak_t"] = round(edge_at, 3)
    out_metrics["ch1_edges_1s_max"] = _m(
        edge_max, spec="§5.7 / L13 CH1 edges in any sliding 1 s window",
        cap=16.0, unit="edges/s")
    out_metrics["ch1_gate_hz_max"] = _m(
        round(edge_max / 2.0, 2),
        spec="L13 all CH1 modulation <= 8 Hz; envelope G1 hard ceiling 10 Hz",
        cap=10.0, unit="Hz",
        note="edges/2 = on-off cycles per second")

    # Gate bursts: a burst is a run of >= 3 CH1 edges inside half a second.
    gate_dark = armed & ~lit_any
    bursts = _windows(gate_dark, t, dt)
    burst_len = max([b - a for a, b, _i, _j in bursts] or [0.0])
    out_metrics["gate_dark_window_s_max"] = _m(
        round(float(burst_len), 3), spec="§5.7 burst length", cap=None,
        unit="s")

    size = las[:, :, LX_SIZE]
    small_lit = (size < 21) & (ch1 > 0)
    out_metrics["rendered_size_below_min_frames"] = _m(
        int(small_lit.any(axis=1).sum()),
        spec="§5.7 rendered size >= 0.08 on every frame", cap=0.0,
        unit="frames")
    # Parked hot beam: size < 0.20 with CH13/CH14 unchanged for > 1 beat.
    beat_fr = max(2, int(round(beat_s / dt)))
    parked = 0
    for j in range(las.shape[1]):
        if n <= 1:
            continue
        same = ((las[1:, j, LX_X] == las[:-1, j, LX_X])
                & (las[1:, j, LX_Y] == las[:-1, j, LX_Y]))
        hot = (las[:, j, LX_SIZE] < 51) & (ch1[:, j] > 0)
        # Run length of "position has not moved", frame by frame; a hot
        # small beam that has been still for more than a beat is a parked
        # burn risk, which is why the envelope forbids it.
        run = np.zeros(n, np.int32)
        for k in range(1, n):
            run[k] = run[k - 1] + 1 if same[k - 1] else 0
        parked += int(((run > beat_fr) & hot).sum())
    out_metrics["parked_hot_beam_frames"] = _m(
        parked, spec="§5.7 no size < 0.20 with static CH13/CH14 for > 1 beat",
        cap=0.0, unit="frames")

    # ══ 7. Dead events + L1 authority (§5.5 / L11 / L1) ══════════════
    ev_rows = [dict(e) for e in (events or ())]
    dead = [e for e in ev_rows if e.get("dead") is True]
    live = [e for e in ev_rows if e.get("dead") is False]
    unknown = [e for e in ev_rows if e.get("dead") is None]
    laser_ev = [e for e in ev_rows if "lasers" in (e.get("surfaces") or ())]
    laser_dead = [e for e in laser_ev if e.get("dead") is True]
    # Two denominators, because they answer two questions and conflating
    # them is how "15 of 18" turns into an argument. ADDRESSED = every
    # one-shot whose surface list reaches the lasers, including a room-wide
    # accent that also lights the movers. VOCABULARY = the gestures written
    # AT the beams: a laser-only accent, or a moment whose NAME is laser
    # language. RL-diagnosis counts the second (11 in Overthinker, 7 in
    # Angst, 15 of 18 dead).
    voc_ev = [e for e in ev_rows
              if (str(e.get("name", "")) in LASER_GESTURE_NAMES
                  or tuple(e.get("surfaces") or ()) == ("lasers",))]
    voc_dead = [e for e in voc_ev if e.get("dead") is True]
    detail["dead_events"] = [
        {k: e.get(k) for k in ("i", "t_s", "track", "action", "name",
                               "label", "surfaces", "moved_surfaces")}
        for e in dead]
    detail["event_totals"] = {
        "authored_one_shots": len(ev_rows), "live": len(live),
        "dead": len(dead), "undetermined": len(unknown),
        "laser_addressed_one_shots": len(laser_ev),
        "laser_addressed_dead": len(laser_dead),
        "laser_vocabulary_one_shots": len(voc_ev),
        "laser_vocabulary_dead": len(voc_dead),
        "laser_vocabulary_names": sorted({str(e.get("name", ""))
                                          for e in voc_ev if e.get("name")})}
    out_metrics["events_producing_zero_byte_change"] = _m(
        len(dead) if ev_rows else None,
        spec="§5.5 every expanded event matched to a wire byte delta "
             "(unmatched = 0); L11 a name with no renderer is an error",
        cap=0.0, unit="events",
        note="counterfactual: the same render with that one cue removed")
    out_metrics["laser_one_shots_dead"] = _m(
        len(laser_dead) if laser_ev else None,
        spec="§5.5 unmatched laser events = 0 (every one-shot ADDRESSING "
             "the laser surface)", cap=0.0, unit="events")
    out_metrics["laser_vocabulary_one_shots_dead"] = _m(
        len(voc_dead) if voc_ev else None,
        spec="§5.5 unmatched laser events = 0; L11 no `beam_whip` (gestures "
             "written AT the beams — RL-diagnosis's own denominator)",
        cap=0.0, unit="events",
        note="%d authored, %d rendered nothing" % (len(voc_ev), len(voc_dead)))

    # L1: unrequested published state changes. Every change of a published
    # room dial that has no authored dispatch within +-1 wire frame.
    disp_t = np.array(sorted(float(d[0]) for d in log.dispatches)) \
        if log.dispatches else np.zeros(0)
    unreq = []
    for field in ("look", "palette", "mover_program", "led", "cue", "pose"):
        arr = getattr(log, field)
        ch = np.flatnonzero(arr[1:] != arr[:-1]) + 1
        for k in ch:
            tk = float(t[k])
            if disp_t.size:
                near = np.abs(disp_t - tk).min()
                if near <= 1.5 * dt:
                    continue
            unreq.append({"t": round(tk, 3), "field": field,
                          "from": log.name(arr, k - 1),
                          "to": log.name(arr, k)})
    detail["unrequested_state_changes"] = unreq[:60]
    out_metrics["unrequested_state_changes"] = _m(
        len(unreq) if log.dispatches else None,
        spec="L1 unrequested generative state changes under LOCKED_HARD",
        cap=0.0, unit="changes",
        note="published-dial changes with no authored dispatch within "
             "+-1 wire frame")

    not_here = [
        "L4 authored events per bar (needs the expanded cue list)",
        "L5 onsets answered within +-1/32 (needs the transcribed lanes)",
        "L6 gesture counts (needs the expanded list)",
        "L7c/d/e bar vectors, odd cycle, LFO tracking (expanded list)",
        "L14 |authored - rendered| size (needs preview_state)",
        "L15 escalation score (needs the expanded list)",
        "L16 name whitelist + keeper instants (static validation)",
        "L10 symmetry-mode changes per drop (authored `symmetry`; the "
        "wire-derived row here is advisory context only)",
    ]
    return {
        "label": label or log.label,
        "frames": n,
        "hz": round(log.hz, 4),
        "dur_s": round(float(t[-1] - t[0]) + dt, 3) if n else 0.0,
        "grid": dict(grid),
        "regime": regime,
        "sections": [dict(s) for s in (sections or ())],
        "wire_sha": log.wire_sha(),
        "surface_sha": log.surface_sha(),
        "render_faults": int(log.faults),
        "metrics": out_metrics,
        "detail": detail,
        "not_computed_here": not_here,
    }


def wire_summary(rep: dict) -> str:
    """The human half of the report: what the room did, and what failed."""
    L = []
    m = rep["metrics"]
    d = rep["detail"]
    L.append("WIRE REPORT  %s" % rep.get("label", ""))
    L.append("  %d frames @ %.1f Hz  (%.1f s)   faults %d   sha %s"
             % (rep["frames"], rep["hz"], rep["dur_s"],
                rep["render_faults"], rep["wire_sha"][:16]))
    st = d.get("laser_cue_holds") or []
    if st:
        L.append("  longest resolved laser cue holds (what the WIRE ran):")
        for r in st[:5]:
            L.append("      %-16s %7.1f s  %6.1f bars  from %8.3f"
                     % (r["cue"] or "(none)", r["dur_s"], r["bars"], r["t0"]))
    sh = d.get("laser_statement_hold")
    if sh:
        L.append("  longest laser STATEMENT hold: %.1f s (%.1f bars) from "
                 "%.3f  [%s, cue %s]"
                 % (sh["dur_s"], sh["bars"], sh["t0"], sh["symmetry"],
                    sh["cue"] or "-"))
    tot = d.get("event_totals") or {}
    if tot:
        L.append("  authored one-shots: %d   live %d   DEAD %d"
                 % (tot.get("authored_one_shots", 0), tot.get("live", 0),
                    tot.get("dead", 0)))
        L.append("      laser-ADDRESSED   %2d authored, %2d dead"
                 % (tot.get("laser_addressed_one_shots", 0),
                    tot.get("laser_addressed_dead", 0)))
        L.append("      laser-VOCABULARY  %2d authored, %2d dead   %s"
                 % (tot.get("laser_vocabulary_one_shots", 0),
                    tot.get("laser_vocabulary_dead", 0),
                    ",".join(tot.get("laser_vocabulary_names", []))))
        for e in (d.get("dead_events") or [])[:20]:
            L.append("      DEAD  %8.3f s  %-7s %-6s %-12s %s"
                     % (e.get("t_s", 0.0), e.get("track", ""),
                        e.get("action", ""), e.get("name", "") or "-",
                        (e.get("label", "") or "")[:52]))
    ss = d.get("surface_states") or {}
    if ss:
        L.append("  per-surface static stretch (max run of identical wire):")
        for k in ("lasers", "movers", "ceiling", "triangle"):
            r = ss.get(k)
            if r:
                L.append("      %-9s %7.2f s   %5d distinct runs   median "
                         "%5.2f s" % (k, r["static_stretch_s_max"],
                                      r["distinct_runs"], r["median_run_s"]))
    fails = [(k, v) for k, v in m.items() if v.get("pass") is False]
    unev = [k for k, v in m.items() if v.get("pass") is None]
    L.append("  gate rows: %d pass, %d FAIL, %d un-evaluated"
             % (sum(1 for v in m.values() if v.get("pass") is True),
                len(fails), len(unev)))
    for k, v in fails:
        lim = ("floor %s" % v["floor"]) if "floor" in v else ""
        lim = lim or (("cap %s" % v["cap"]) if "cap" in v else "")
        L.append("      FAIL  %-46s %-12s  %s   [%s]"
                 % (k, v.get("value"), lim, v.get("spec", "")))
    if rep.get("not_computed_here"):
        L.append("  NOT computed from the wire (validator's half of §5):")
        for s in rep["not_computed_here"]:
            L.append("      - %s" % s)
    return "\n".join(L)


def reset_render_state() -> dict:
    """Put the render path's MODULE-LEVEL room state back to cold.

    `dmx/laser.py` keeps three deliberately global things: the duty ledger
    `DUTY` ("the night is one night however many cue instances render it"),
    the flyover latch `_FLY` ("the gesture belongs to the ROOM") and the
    one-fast-voice watcher `_MOVER_WATCH`, keyed on id(head). All three are
    right for a live process, which renders one night and exits.

    They are wrong for THIS process, which renders many songs and replays
    each of them from the SAME injected t0. `DUTY.elapsed()` is
    `last - t0`, so it never grows past one song's length, while
    `gesture_s` accumulates across every song rendered before it — so
    `gesture_duty()` climbs run over run and `allow_gesture()` starts
    refusing gestures that the first song was granted. Song 1 gets a
    different room from song 8, and the difference is the ORDER, not the
    show. `_FLY["seen"]` is the same trap in miniature: with two runs on
    one clock, the fan_wipe flyover launches on the first and is refused on
    the second (measured on Overthinker: 2 laser frames at 89.275-89.300,
    lit on run 1, dark on run 2).

    Returns what was cleared, for the record.
    """
    from dmx import laser as _laser
    before = {"duty_elapsed_s": round(_laser.DUTY.elapsed(), 3),
              "duty_gesture_s": round(_laser.DUTY.gesture_s, 3),
              "fly_t0": float(_laser._FLY.get("t0", 0.0)),
              "mover_watch": len(_laser._MOVER_WATCH)}
    _laser.DUTY.reset()
    _laser._FLY.update({"t0": -1e9, "seen": -1.0, "dark": False})
    _laser._MOVER_WATCH.clear()
    return before


class SurfaceRig:
    """The four consuming surfaces run off Director frames the way DMXShow /
    EffectRunner run them (mandated order: reset_defaults -> set_gate ->
    render -> finalize -> blit), with byte-level capture.

    Lifted from the wave-2 ceremony smoke rig; this is the same code path the
    gate signed off on, now driven by real songs end to end.

    ── The laser path is NOT a copy any more (RL-diagnosis root cause #4) ──
    This rig used to pick the laser cue itself:

        cname = frame.laser_cue if (frame.laser_armed and not blackout) \\
            else "off"

    which is a re-implementation of `DMXShow._resolve_cue` that had drifted
    from it: the real method returns `frame.laser_override` FIRST, and
    returns `off` in manual mode. Every timecoded show pins the lasers with
    an override, so the gate rendered the Director's auto suggestion while
    the room ran the pin — that is how `ambient_lines`, held 88 s across two
    Overthinker drops, was certified as a healthy cue rotation. The fix is
    not a better copy: the real method is CALLED, unbound, with the real
    frame, so this rig cannot drift from the wire again.

    The gate also used to hand the fixtures `master` where the show hands
    them `master * dim_lasers`, and multiply the LED surfaces by `master`
    where `EffectRunner._apply_output_gain` multiplies by `master *
    dim_ceiling` / `master * dim_triangle`. Both are corrected here. For an
    AUTO session all three dims are frozen at 1.0 and no override exists,
    so every one of these corrections is a no-op and the wire is byte-
    identical — which `--wire-hash` exists to prove.
    """

    def __init__(self, clock, wire: "WireLog | None" = None) -> None:
        from dmx.fixtures import load_moving_heads, tilt_band, zones_of
        from dmx.laser import LASER_CUES, load_lasers, render_cue
        from dmx.mover_programs import MOVER_PROGRAMS
        from dmx.show import DMXShow, ShowContext
        import effects.led_show as led_show_mod
        import effects.triangle as triangle_mod
        from effects.led_show import LedShow
        from effects.triangle import TriangleRenderer

        # The production policy itself, not a description of it. `_resolve_cue`
        # reads only `frame`, so calling it unbound is calling the shipped
        # decision — and a future edit to it lands here with no code change.
        self._resolve_cue = DMXShow._resolve_cue
        self._LASER_CUES, self._render_cue = LASER_CUES, render_cue
        self._MOVER_PROGRAMS = MOVER_PROGRAMS
        self.heads = load_moving_heads()
        self.lasers = load_lasers()
        self.ctx = ShowContext(self.heads, zones_of(self.heads), self.lasers)
        self._buffers = {u: bytearray(512)
                         for u in ({h.universe for h in self.heads}
                                   | {las.universe for las in self.lasers})}
        self._mprogs, self._mname = {}, None
        self._cues, self._cname = {}, None
        led_show_mod.time = clock            # the hosts' wall clock
        triangle_mod.time = clock
        self.led = LedShow(FakeWLED(), cfg)
        self.led.on_enter()
        self.tri = TriangleRenderer(FakeWLED(), cfg)
        self._prev_now = None
        self._prev_ch1 = None
        # v4 movement meter (RD): per-head calibrated spans, so "moving"
        # means arc/s the way the choreography counts it, on both fixture
        # classes (16-bit booth beam, 8-bit mid head).
        self._spans = []
        for h in self.heads:
            mid = len(h.ch) == 11
            units = 255.0 if mid else 65535.0
            pre = "MID_" if mid else "MH_"
            spans = []
            for axis in ("PAN", "TILT"):
                lo = float(getattr(cfg, pre + axis + "_MIN", 0.0))
                hi = float(getattr(cfg, pre + axis + "_MAX", 1.0))
                s = abs(hi - lo)
                spans.append((s if s > 1e-6 else 1.0) * units)
            self._spans.append((spans[0], spans[1], mid))
        self._prev_pts = None
        self._prev_dims = None
        # The wire log (RL-BRIEF §4.9). None = not asked for and not paid
        # for: with no log this rig does exactly the work it did before.
        self.wire = wire
        # v4.3 (CHOREOGRAPHY 10): the APRON meter, and its v4.4 safety
        # twin. Both read the WIRE in RAW mechanical fractions — what the
        # room SAW, never what a program asked for, which is the only
        # reading that survives finalize()'s dwell auto-lift and its dark
        # transits. tilt_band is the fixtures' OWN predicate, so the eval
        # cannot drift from the geometry it is auditing (and an unarmed
        # zone reports as forbidden there, which is what it is).
        self._band_of = tilt_band

    def _wire_pt(self, i: int, h) -> tuple:
        if self._spans[i][2]:
            return float(h.ch[h.PAN]), float(h.ch[h.TILT])
        return (float(h._read16(h._pan_ch())),
                float(h._read16(h._tilt_ch())))

    def step(self, state, frame, now: float) -> dict:
        ctx = self.ctx
        ctx.state, ctx.show = state, frame
        ctx.dt = 0.0 if self._prev_now is None else (now - self._prev_now)
        ctx.now = now
        self._prev_now = now
        ctx.drop_age = ((now - frame.last_drop_t)
                        if frame.last_drop_t > 0 else 1e9)

        master = float(frame.grand_master)
        blackout = bool(frame.blackout)
        # v4 BUSKING §1.8, as DMXShow._render_frame folds them: the
        # per-surface dims ride multiplicatively UNDER the master. Frozen at
        # 1.0 they are byte-identical to the pre-busk show, which is why the
        # auto path is unchanged by reading them.
        dim_lasers = _wclip01(getattr(frame, "dim_lasers", 1.0))
        dim_movers = _wclip01(getattr(frame, "dim_movers", 1.0))
        for h in self.heads:
            h.reset_defaults()
        for las in self.lasers:
            las.reset_defaults()
            las.set_gate(frame.laser_armed, blackout, master * dim_lasers)

        mname = frame.mover_program
        if mname in self._MOVER_PROGRAMS:
            prog = self._mprogs.get(mname)
            if prog is None:
                prog = self._mprogs[mname] = self._MOVER_PROGRAMS[mname]()
            if mname != self._mname:
                prog.enter(ctx)
                self._mname = mname
            prog.render(ctx)

        # THE FIX. `_resolve_cue` is a plain function of `frame` — it never
        # touches `self` — so calling it unbound runs the shipped policy
        # (override first, manual = off, disarmed/blacked out = off) instead
        # of a copy of it that had already drifted.
        cname = self._resolve_cue(None, frame)
        if cname not in self._LASER_CUES:
            cname = "off"
        cue = self._cues.get(cname)
        if cue is None:
            cue = self._cues[cname] = self._LASER_CUES[cname]()
        if cname != self._cname:
            if hasattr(cue, "enter"):
                cue.enter(ctx)
            self._cname = cname
        self._render_cue(cue, ctx)

        for h in self.heads:
            h.finalize(ctx.dt, master=master * dim_movers, blackout=blackout)
            h.blit(self._buffers)
        for las in self.lasers:
            # Called EXACTLY as `DMXShow._render_frame` calls it — one
            # argument — because matching the shipped frame body is the
            # whole point of this rig. CONTRACT NOTE for dmx/laser.py's
            # owner: if `blit` regains its `now` parameter (it had one
            # briefly during this wave), the `gate_pulse()` dark window is
            # judged against `time.perf_counter()` unless the caller passes
            # the frame clock — and every offline harness runs on an
            # injected song clock hundreds of kiloseconds from wall time.
            # DMXShow must pass `now` first; this line follows it.
            las.blit(self._buffers)

        self.led.set_show_frame(frame)
        self.led.update(state)
        self.tri.update(state, frame)
        # `EffectRunner._apply_output_gain`: the ceiling rides master x its
        # own busk dim, the triangle master x the triangle dim. `dim_triangle`
        # is RL-BRIEF §4.6's new field — read through getattr so this reports
        # the honest 1.0 before it exists instead of assuming compliance.
        g_ceiling = 0.0 if blackout else master * _wclip01(
            getattr(frame, "dim_ceiling", 1.0))
        g_triangle = 0.0 if blackout else master * _wclip01(
            getattr(frame, "dim_triangle", 1.0))
        led_buf, tri_buf = self.led.wled.last, self.tri.wled.last
        led_max = int((led_buf.max() * g_ceiling)) if led_buf is not None else 0
        tri_max = int((tri_buf.max() * g_triangle)) if tri_buf is not None else 0

        # The WIRE, not the request: blit() is where the laser's emission
        # gate, Y band, x-flip band, speed caps and extent rule are all
        # re-asserted, so the buffer is the only honest reading.
        if self.wire is not None:
            self.wire.add(now, self._buffers, frame, cue_name=self._cname,
                          mover_render=str(self._mname or ""))
        ch1 = max((int(self._buffers[las.universe][las.addr - 1 + las.SWITCH])
                   for las in self.lasers), default=0)
        # A laser "strobe" is the CH1 gate CHOPPING, which is only visible as a
        # rate: one on/off is a cue starting, five in a second is a strobe. The
        # rising edge is recorded here and the rate is measured downstream.
        rise = bool(self._prev_ch1 is not None and self._prev_ch1 == 0
                    and ch1 > 0)
        self._prev_ch1 = ch1

        # v4: any-head-moving + the sharpest dimmer attack this frame
        pts = [self._wire_pt(i, h) for i, h in enumerate(self.heads)]
        dims = [int(h.ch[h.DIMMER]) for h in self.heads]
        any_move = False
        dim_rise = 0
        if self._prev_pts is not None and ctx.dt > 1e-6:
            for i, (p, t) in enumerate(pts):
                sp, st_, _mid = self._spans[i]
                rate = max(abs(p - self._prev_pts[i][0]) / sp,
                           abs(t - self._prev_pts[i][1]) / st_) / ctx.dt
                if rate >= MOVE_RATE_ARC_S:
                    any_move = True
                    break
            dim_rise = max((d - pd) for d, pd
                           in zip(dims, self._prev_dims)) if dims else 0
        self._prev_pts, self._prev_dims = pts, dims

        # v4.3: is any BOOTH beam lit inside the calibrated apron strip?
        # Mid heads are excluded by construction — the strip is the floor
        # in front of the booth, only the 16-bit booth line can reach it.
        # v4.4: and the safety twin — is ANY head lit with its beam in the
        # DERIVED forbidden region (the face band between the two)? That
        # number must be 0 on every song, on both fixture classes; it is
        # measured here rather than trusted because this is the only place
        # in the tree where real programs, real busk layers and real
        # fixtures meet over real songs.
        apron = False
        gap_lit = 0
        for i, (p, t) in enumerate(pts):
            mid = self._spans[i][2]
            units = 255.0 if mid else 65535.0
            pf, tf = p / units, t / units
            band = self._band_of(pf, tf, mid=mid)
            if dims[i] <= 12:
                continue
            if band == "gap":
                gap_lit += 1
            elif band == "apron" and not mid:
                apron = True
        return {
            "any_move": any_move, "dim_rise": dim_rise, "apron": apron,
            "gap_lit": gap_lit,
            "mover_dim": max((h.ch[h.DIMMER] for h in self.heads), default=0),
            "mover_strobe": max((h.ch[h.STROBE] for h in self.heads),
                                default=0),
            "laser_ch1": ch1, "laser_rise": rise,
            "led_max": led_max, "tri_max": tri_max,
            "mover": self._mname, "cue": self._cname,
        }


# ══════════════════════════════════════════════════════════════════════
# One song, one mode
# ══════════════════════════════════════════════════════════════════════
def _beats_map(song: dict):
    """Library seconds -> beat index, using the Director's own anchor logic so
    the eval measures beats the way the show does."""
    from show.director import _SongModel
    return _SongModel(song["song_key"], song["sb"], song["sp"])


def run_song(song: dict, cached: CachedAudio, *, locked: bool, conf: float,
             surface_hz: float, capture_surfaces: bool = True,
             wire: bool = False) -> dict:
    """Drive the real Director (and the real surfaces) over one song."""
    t0 = 500000.0
    director_dt = 1.0 / float(getattr(cfg, "DIRECTOR_FPS", 100))
    surf_every = max(1, int(round((1.0 / surface_hz) / director_dt)))

    # Every song is its own night: see reset_render_state(). Without this
    # the eval measures the ORDER the songs happened to be stratified in.
    reset_render_state()
    clock = _SongClock(t0)
    d = Director(_StubShared())
    d.set_night_arc(0.5)
    d.arm_lasers(True)
    d.attach_songlock(PerfectLock(song, t0, conf) if locked else NoLock())

    rig = None
    if capture_surfaces:
        rig = SurfaceRig(clock)
        if wire:
            rig.wire = WireLog(rig.heads, rig.lasers,
                               hz=float(surface_hz),
                               label=str(song.get("session", "")))
    model = _beats_map(song)
    fam = _family(song)

    dur = min(cached.duration_s, float(song["duration_s"] or 1e9))
    n = int(dur / director_dt)
    prev_idx = -1

    look_changes, palette_hits, palette_n = [], 0, 0
    mover_time, led_time = Counter(), Counter()
    mover_seq, led_seq = [], []
    drops = []                 # (wall_t, ceremony_at_arm)
    gasps = []                 # (start_wall, end_wall)
    stage_prev, gasp_start = "", None
    peak_ceremony = {}         # slam beat -> highest ceremony seen
    strobing, laser_rise = [], []
    surf_ticks = 0
    palettes_seen = []
    sustain_seen = False
    phases = []
    prev = None
    # ── v4 (8.7 / RD) per-tick logs ────────────────────────────────────
    phase_codes = []               # one uint code per director tick
    blocks = []                    # (song_t, new_block, old_block) changes
    prev_block = None
    pair_seq = []                  # (song_t, (mover_program, palette))
    look_move = {}                 # look -> [lit_ticks, moving_ticks]
    sus_move = [0, 0]              # sustain-phase [lit, moving]
    accents, last_acc, act_ticks = 0, -9.9, 0
    arc_seen = False
    arc_flags = bytearray()        # per-tick: 1 while drop_arc is published
    frz_flags = bytearray()        # per-tick: 1 while a ceremony stage holds
    #                                the block clock frozen (RC rec 6)
    rehits = []                    # song_t of each re_hit accent (RD R2c)
    moment_prev = ""
    # v4.3 (CHOREOGRAPHY 10): APRON appearances — the song_t of each RISING
    # edge of "a lit booth beam is on the strip". Edges, not ticks: one dive
    # held for two bars is ONE appearance, which is what the target counts.
    apron_hits = []
    apron_prev = False
    night_arc_max = 0.0
    gap_lit = 0                    # head-frames LIT in the forbidden region
    # v4.4 (the twice-deferred laser column; reference implementation:
    # scratchpad/occ_probe.py, the laser-v2 occupancy gate): per-cue share
    # of laser-ON WIRE time, plus the gesture duty — how much of the armed
    # night the beams are actually drawing. Both are occupancy questions,
    # both read CH1 on the wire, and neither can be answered from the
    # Director's cue field alone (a published cue that never emits is
    # exactly the failure worth catching).
    laser_lit = Counter()          # cue -> surface ticks with CH1 > 0
    laser_lit_total = 0
    laser_armed_ticks = 0

    for i in range(n):
        now = t0 + i * director_dt
        clock.t = now
        song_t = i * director_dt
        st, prev_idx = cached.state_at(song_t, t0, prev_idx)
        d._tick(st, now, director_dt)
        f = d.snapshot()
        stage = d._cer_stage

        if prev is not None:
            if f.look != prev.look:
                look_changes.append((song_t, model.beats_at(song_t), f.look))
            if f.drop_count > prev.drop_count:
                drops.append((f.last_drop_t, prev.drop_ceremony))
        if stage == "gasp" and stage_prev != "gasp":
            gasp_start = now
        elif stage != "gasp" and stage_prev == "gasp" and gasp_start is not None:
            gasps.append((gasp_start, now))
            gasp_start = None
        stage_prev = stage

        if f.drop_ceremony > 0 and f.bars_to_drop >= 0:
            key = int(round(f.song_pos_beats + f.bars_to_drop * 4.0)) \
                if f.song_pos_beats >= 0 else -1
            peak_ceremony[key] = max(peak_ceremony.get(key, 0),
                                     f.drop_ceremony)
        if f.drop_phase == "sustain":
            sustain_seen = True
        if not phases or phases[-1] != f.drop_phase:
            phases.append(f.drop_phase)
        phase_codes.append(_PHASE_CODE.get(f.drop_phase, 0))
        blk = getattr(f, "drop_block", None)
        blk = -1 if blk is None else int(blk)
        if prev_block is not None and blk != prev_block:
            blocks.append((song_t, blk, prev_block))
        prev_block = blk
        arc_now = bool(str(getattr(f, "drop_arc", "") or ""))
        arc_flags.append(1 if arc_now else 0)
        frz_flags.append(1 if stage in ("trench", "strip", "converge",
                                        "blinks", "gasp") else 0)
        if arc_now:
            arc_seen = True
        mom = str(getattr(f, "moment", "") or "")
        if mom == "re_hit" and moment_prev != "re_hit":
            rehits.append(song_t)
        moment_prev = mom
        pr = (f.mover_program, f.palette)
        if not pair_seq or pair_seq[-1][1] != pr:
            pair_seq.append((song_t, pr))

        palette_n += 1
        if f.palette in fam:
            palette_hits += 1
        if not palettes_seen or palettes_seen[-1] != f.palette:
            palettes_seen.append(f.palette)
        mover_time[f.mover_program] += 1
        led_time[f.led_program] += 1
        if not mover_seq or mover_seq[-1][1] != f.mover_program:
            mover_seq.append((song_t, f.mover_program))
        if not led_seq or led_seq[-1][1] != f.led_program:
            led_seq.append((song_t, f.led_program))

        if rig is not None and i % surf_every == 0:
            cap = rig.step(st, f, now)
            surf_ticks += 1
            strobing.append(cap["mover_strobe"] > 0
                            or f.led_program == "strobe_wall")
            laser_rise.append(bool(cap["laser_rise"]))
            # v4: movement per look / per sustain, dimmer-attack accents.
            # The hit/burst are excluded from the per-look meter: drop_slam
            # holds PERFECTLY still by design (CHOREOGRAPHY 3) — stillness
            # sells the hit, and RD R3's >= 95% target starts after bar 1.
            lit = cap["mover_dim"] > 12          # dimmer > 0.05
            if lit:
                if f.drop_phase not in ("hit", "burst"):
                    lm = look_move.setdefault(f.look, [0, 0])
                    lm[0] += 1
                    if cap["any_move"]:
                        lm[1] += 1
                if f.drop_phase == "sustain":
                    sus_move[0] += 1
                    if cap["any_move"]:
                        sus_move[1] += 1
            if cap["apron"] and not apron_prev:
                apron_hits.append(song_t)
            apron_prev = bool(cap["apron"])
            gap_lit += int(cap.get("gap_lit", 0))
            if f.laser_armed and not f.blackout:
                laser_armed_ticks += 1
                if cap["laser_ch1"] > 0:
                    laser_lit[str(cap["cue"] or "off")] += 1
                    laser_lit_total += 1
            if f.look in ("groove", "peak"):
                act_ticks += 1
                if cap["dim_rise"] >= 64 and (song_t - last_acc) > 0.35:
                    accents += 1
                    last_acc = song_t
        night_arc_max = max(night_arc_max,
                            float(getattr(f, "night_arc", 0.0) or 0.0))
        prev = f

    if gasp_start is not None:
        gasps.append((gasp_start, t0 + n * director_dt))

    # Laser strobe = the CH1 gate chopping at >= LASER_CHOP_MIN_HZ inside a
    # one-second window. One on/off is a cue arriving; five is a strobe.
    if laser_rise:
        w = max(1, int(round(surface_hz)))
        rise_idx = [i for i, r in enumerate(laser_rise) if r]
        for i in range(len(strobing)):
            if strobing[i]:
                continue
            lo, hi = i - w // 2, i + w // 2
            if sum(1 for j in rise_idx if lo <= j < hi) >= LASER_CHOP_MIN_HZ:
                strobing[i] = True
    strobe_s = (sum(strobing) / float(surf_ticks) * dur) if surf_ticks else 0.0
    return {
        "palettes_seen": palettes_seen,
        "live_bpm": cached.live_bpm,
        "t0": t0, "dur": dur, "director_dt": director_dt,
        "look_changes": look_changes,
        "palette_pct": 100.0 * palette_hits / max(1, palette_n),
        "mover_time": mover_time, "led_time": led_time,
        "mover_seq": mover_seq, "led_seq": led_seq,
        "drops": drops, "gasps": gasps, "peak_ceremony": peak_ceremony,
        "strobe_s": strobe_s, "sustain_seen": sustain_seen,
        "phases": phases,
        # v4 (8.7 / RD) logs
        "phase_codes": phase_codes, "phase_dt": director_dt,
        "blocks": blocks, "pair_seq": pair_seq,
        "arc_flags": arc_flags, "frz_flags": frz_flags, "rehits": rehits,
        "look_move": look_move, "sus_move": sus_move,
        "accents": accents, "act_ticks": act_ticks,
        "apron_hits": apron_hits, "night_arc_max": night_arc_max,
        "gap_lit": gap_lit,
        "laser_lit": laser_lit, "laser_lit_total": laser_lit_total,
        "laser_armed_ticks": laser_armed_ticks,
        "surface_hz": surface_hz if rig is not None else 0.0,
        "arc_seen": arc_seen,
        # RL-BRIEF §4.9: the wire, when it was asked for. Not serialised
        # into the scoreboard — `--wire-hash` and the gate harnesses are
        # what consume it.
        "wire": (rig.wire.trim() if (rig is not None and rig.wire is not None)
                 else None),
    }


class _StubShared:
    def snapshot(self):
        return None


def _family(song: dict) -> set:
    fam = set()
    pal = song["sp"].get("palette") or song["sb"].get("palette") or {}
    for k in ("primary", "secondary"):
        if pal.get(k):
            fam.add(str(pal[k]))
    for p in (pal.get("family") or []):
        fam.add(str(p))
    for s in (song["sp"].get("sections") or []):
        if s.get("palette"):
            fam.add(str(s["palette"]))
    return fam


# ══════════════════════════════════════════════════════════════════════
# Scoring
# ══════════════════════════════════════════════════════════════════════
def laser_occupancy(run: dict) -> dict:
    """The laser CUE-SHARE / GESTURE-DUTY column, from one run's wire log.

    Two numbers, both about occupancy and both measured on CH1 (the
    emission fact), after scratchpad/occ_probe.py — the laser-v2 gate that
    first asked these questions:

      cue share   what fraction of the laser-ON time each cue held, and the
                  worst of them. One cue owning the night is the failure
                  mode the rotation exists to prevent; occ_probe gates it
                  at 40 %.
      gesture     what fraction of the ARMED time the beams were drawing at
      duty        all. A published cue that never emits reads as a perfect
                  rotation in the Director's own fields and as a dead
                  surface in the room, which is exactly why this is
                  measured off the wire.

    Separated from score() so the columns can be smoke-tested without an
    audio sweep (tests/test_show_sim.py group 19)."""
    lit = run.get("laser_lit") or {}
    total = int(run.get("laser_lit_total") or 0)
    armed = int(run.get("laser_armed_ticks") or 0)
    shares = {str(c): round(100.0 * v / total, 2)
              for c, v in lit.items()} if total > 0 else {}
    top_cue, top_pct = None, None
    if shares:
        top_cue = max(shares, key=lambda k: shares[k])
        top_pct = shares[top_cue]
    return {
        "cues": sorted(shares),
        "shares": dict(sorted(shares.items())),
        "top_cue": top_cue,
        "top_pct": top_pct,
        "duty_pct": (round(100.0 * total / armed, 1) if armed > 0 else None),
        "armed_ticks": armed,
        "lit_ticks": total,
    }


def _median(xs: list) -> float:
    if not xs:
        return float("nan")
    s = sorted(xs)
    m = len(s) // 2
    return s[m] if len(s) % 2 else 0.5 * (s[m - 1] + s[m])


def _entropy(counts: Counter) -> float:
    tot = sum(counts.values())
    if tot <= 0 or len(counts) <= 1:
        return 0.0
    h = -sum((c / tot) * math.log2(c / tot) for c in counts.values() if c > 0)
    return h / math.log2(len(counts))


def _min_repeat_gap(seq: list) -> float:
    """Shortest wall gap between two uses of the SAME program with something
    else in between — the variety engine's no-repeat distance, measured."""
    best = float("inf")
    last = {}
    for t, name in seq:
        if name in last:
            best = min(best, t - last[name])
        last[name] = t
    return best


def score(song: dict, run: dict, *, locked: bool) -> dict:
    sb, sp = song["sb"], song["sp"]
    prof = profiles.get(song["profile"])
    t0, dur = run["t0"], run["dur"]

    # ── drop timing ───────────────────────────────────────────────────
    plan_beats = {int(d["beat"]) for d in (sp.get("drops") or [])
                  if isinstance(d.get("beat"), int)}
    slams = []                       # (wall instant, beat) inside the window
    for dd in (sb.get("drops") or []):
        b, t = dd.get("beat"), dd.get("t")
        if not isinstance(b, int) or not isinstance(t, (int, float)):
            continue
        if plan_beats and b not in plan_beats:
            continue
        if 0.0 <= float(t) <= dur:
            slams.append((t0 + float(t), b))

    fired = [w for w, _ in run["drops"]]
    errs, matched, used = [], 0, set()
    rehit_credit = 0
    fired_beats = set()            # slam beats that fired as OWN envelopes
    for w, b in slams:
        best, bi = None, None
        for i, ft in enumerate(fired):
            if i in used:
                continue
            if abs(ft - w) <= DROP_MATCH_S and (best is None
                                                or abs(ft - w) < abs(best - w)):
                best, bi = ft, i
        if best is not None:
            used.add(bi)
            matched += 1
            fired_beats.add(b)
            errs.append((best - w) * 1000.0)
        elif any(abs(rt - (w - t0)) <= DROP_MATCH_S
                 for rt in (run.get("rehits") or [])):
            # RD R2c / CHOREOGRAPHY 8.3: a plan drop re-firing into a live
            # envelope (env > 0.3, tier below the re-slam licence) becomes a
            # 1-bar re-hit ACCENT by contract — the room answered the slam,
            # it just (correctly) refused a full impact re-entry. Credited
            # as fired for the every-slam gate; excluded from timing stats.
            rehit_credit += 1
    extras = len(fired) - len(used)

    # ── gasp ──────────────────────────────────────────────────────────
    gasp_durs = [(b - a) for a, b in run["gasps"]]
    bpm = float((sb.get("bpm") or {}).get("global") or sp.get("bpm_hint") or 0)
    beat_s = 60.0 / bpm if bpm > 0 else 0.5
    peaks = run["peak_ceremony"]
    n_cer3 = sum(1 for v in peaks.values() if v >= 3)
    n_cer2 = sum(1 for v in peaks.values() if v >= 2)

    # ── looks on section boundaries ───────────────────────────────────
    bpb = int(sp.get("beats_per_bar", 4) or 4)
    bounds = sorted({int(s["start_beat"]) for s in (sp.get("sections") or [])
                     if isinstance(s.get("start_beat"), int)})
    on, tot = 0, 0
    for _, beat, _ in run["look_changes"]:
        tot += 1
        if bounds and min(abs(beat - b) for b in bounds) <= bpb * BOUNDARY_BARS:
            on += 1
    look_pct = 100.0 * on / tot if tot else float("nan")

    # ── strobe budget ─────────────────────────────────────────────────
    budget = float((sp.get("budgets") or {}).get("strobe_budget_s")
                   or prof.strobe_budget_s)

    # Does the ARTIFACT agree with the ROOM about what a beat is? A song whose
    # cached grid is half-time-wrong (R3 measured 16% of the library) cannot be
    # scored for beat-accurate drop timing: the Director is hitting the beat it
    # was given, and the eval is measuring against a different one. Detected,
    # not tuned — a ratio near 2.0 or 0.5 is an octave error, and +-6% around
    # 1.0 is the DJ-warp band the whole timeline layer is built to track.
    grid = sb.get("grid") or {}
    live_bpm = float(run.get("live_bpm") or 0.0)
    ratio = (live_bpm / bpm) if (bpm > 0 and live_bpm > 0) else 0.0
    mismatch = bool(ratio > 0.0 and abs(ratio - 1.0) > 0.06)

    # ── v4 (CHOREOGRAPHY 8.7): sustain coverage + switch-up count ─────
    # Coverage = fraction of the ARTIFACT's real drop section (slam beat to
    # the plan's next section boundary) the room spent in a drop-grade
    # phase. Switch-ups = drop_block increments inside that window (an
    # increment landing on the section end is the clock rolling into
    # RESOLVE, not a switch the crowd saw — same rule as the sim's).
    model = _beats_map(song)
    codes = run.get("phase_codes") or []
    dtick = float(run.get("phase_dt") or 0.01)
    sec_starts = sorted(int(s["start_beat"]) for s in (sp.get("sections")
                                                       or [])
                        if isinstance(s.get("start_beat"), int))
    bar_s_lib = (60.0 / bpm) * bpb if bpm > 0 else 2.0
    covs, sw_meas, sw_exp = [], 0, 0
    sw_rows = []
    fired_s = sorted(ft - t0 for ft in fired)  # every envelope-opening fire
    arcf = run.get("arc_flags") or b""
    for w, b in slams:
        end_beat = next((s for s in sec_starts if s > b), None)
        if end_beat is None:
            continue
        t_a = w - t0                          # song seconds of the slam
        t_b = float(model.seconds_at(float(end_beat)))
        i_a = max(0, int(t_a / dtick))
        i_b = min(len(codes), int(t_b / dtick))
        if i_b - i_a >= 10:
            grade = sum(1 for c in codes[i_a:i_b] if c in _DROP_GRADE)
            # UNKNOWN pass: coverage scores 8.3's EXTENSION machinery, which
            # can only extend an envelope the reactive detector opened —
            # a section whose slam never fired is not scoreable here
            # (detection has its own columns: drops_fired / err ms).
            if locked or any(abs(fs - t_a) <= DROP_MATCH_S
                             for fs in fired_s):
                covs.append(grade / float(i_b - i_a))
        # Switch-ups belong to THIS drop's OWN envelope. A planned slam
        # that never fired one (missed, or contract-converted to a re-hit
        # accent riding the live envelope — RD R2c) owns no switch-ups:
        # counting the running envelope's blocks in its window double-books
        # them against the envelope that made them.
        if b not in fired_beats:
            sw_rows.append((b, 0, 0))
            continue
        # The window ends at the section end, at the envelope's own RESOLVE
        # (first departure from a drop-grade phase — the block clock stops
        # switching at the tail), or at the next FIRED envelope (a re-slam
        # or reactive re-fire resets the block clock and owns its own
        # switch-ups) — whichever comes first. The scan starts at the first
        # drop-grade tick, not the artifact instant: a slam a few ms late
        # must not collapse the whole window.
        t_end = t_b
        j0 = next((j for j in range(i_a, i_b) if codes[j] in _DROP_GRADE),
                  None)
        if j0 is not None:
            jn = next((j for j in range(j0, i_b)
                       if codes[j] not in _DROP_GRADE), None)
            if jn is not None:
                t_end = min(t_end, jn * dtick)
        nxt = next((ts2 for ts2 in fired_s if ts2 > t_a + 1.0), None)
        if nxt is not None:
            t_end = min(t_end, nxt)
        # Expected count from the window the room actually owned, on the
        # 8.7 formula (floor(bars/8)-1 == 8-bar boundaries strictly inside,
        # excluding one landing in the last half-bar = the RESOLVE roll).
        # Ceremony-frozen spans are subtracted: trench-from-sustain STOPS
        # the block clock by contract (RC rec 6 — the strip-down is the
        # exit ramp), so a boundary the freeze swallowed was never owed.
        # No arc in the window (tech_house plans none) = no block clock.
        i_e = min(len(codes), max(0, int(t_end / dtick)))
        arc_live = any(arcf[j] for j in range(i_a, min(len(arcf), i_e)))
        frzf = run.get("frz_flags") or b""
        frozen_s = dtick * sum(frzf[j] for j in range(i_a,
                                                      min(len(frzf), i_e)))
        end_beat_w = min(float(end_beat), float(model.beats_at(t_end)))
        bars_w = max(0.0, (end_beat_w - float(b)) / float(bpb)
                     - frozen_s / bar_s_lib)
        exp = max(0, int((bars_w - 0.5) // 8)) if arc_live else 0
        meas = sum(1 for (ts, new, old) in (run.get("blocks") or [])
                   if old >= 0 and new == old + 1
                   and t_a <= ts <= t_end - 0.5 * bar_s_lib)
        sw_exp += exp
        sw_meas += meas
        sw_rows.append((b, meas, exp))
    # Per-song aggregate = MEAN over the song's drop sections: a missed drop
    # scores its section 0 (the room wasn't in a drop-grade state), but one
    # miss must not zero a three-drop song the way a median would.
    sustain_cov = (round(sum(covs) / len(covs), 3) if covs else None)

    # ── v4 (RD): steady-state variety columns ──────────────────────────
    lm = run.get("look_move") or {}
    lit_pcts = {k: 100.0 * v[1] / v[0] for k, v in lm.items()
                if v[0] >= 40 and k not in ("idle", "deep")}
    move_lit_min = round(min(lit_pcts.values()), 1) if lit_pcts else None
    move_lit_worst = (min(lit_pcts, key=lit_pcts.get) if lit_pcts else None)
    sm = run.get("sus_move") or [0, 0]
    move_sus = round(100.0 * sm[1] / sm[0], 1) if sm[0] >= 40 else None
    hz = float(run.get("surface_hz") or 0.0)
    act_s = (run.get("act_ticks") or 0) / hz if hz > 0 else 0.0
    acc_min = (round(run.get("accents", 0) / (act_s / 60.0), 1)
               if act_s >= 30.0 else None)
    seq = run.get("mover_seq") or []
    runs_s = [b2 - a2 for (a2, _), (b2, _) in zip(seq, seq[1:])]
    if seq:
        runs_s.append(dur - seq[-1][0])
    run_med = round(_median(runs_s), 1) if runs_s else None
    last_seen, gaps = {}, []
    for ts, pr2 in (run.get("pair_seq") or []):
        if pr2 in last_seen:
            gaps.append(ts - last_seen[pr2])
        last_seen[pr2] = ts
    pair_rpt = round(_median(gaps), 1) if gaps else None
    budget = float((sp.get("budgets") or {}).get("strobe_budget_s")
                   or prof.strobe_budget_s)
    spend_pct = (round(100.0 * run["strobe_s"] / budget, 1)
                 if budget > 0 else None)

    # v4.3 (CHOREOGRAPHY 10): apron appearances, normalised to the target's
    # own unit (per 30 min). A single song is far shorter than the window,
    # so the per-song number is a RATE, not a count — the gate reads the
    # rate exactly as the contract writes it, and the raw count travels
    # beside it so nobody has to reverse the arithmetic.
    ap_hits = run.get("apron_hits") or []
    apron_per30 = (round(len(ap_hits) * 1800.0 / dur, 2) if dur > 0 else None)
    las = laser_occupancy(run)

    return {
        "session": song["session"], "title": song["title"],
        "profile": song["profile"], "locked": locked,
        "duration_s": round(dur, 1), "bpm": round(bpm, 1),
        "live_bpm": round(live_bpm, 1),
        "bpm_ratio": round(ratio, 3),
        "grid_mismatch": mismatch,
        "grid_source": str(grid.get("source", "?")),
        "grid_confidence": grid.get("grid_confidence"),
        "bpm_octave_confidence": grid.get("bpm_octave_confidence"),
        "drops_planned": len(slams), "drops_fired": len(fired),
        "drops_matched": matched, "drops_rehit": rehit_credit,
        "drops_missed": len(slams) - matched - rehit_credit,
        "drops_extra": extras,
        "drop_err_ms_median": (round(_median([abs(e) for e in errs]), 1)
                               if errs else None),
        "drop_err_ms_signed_median": (round(_median(errs), 1) if errs
                                      else None),
        "drop_err_ms_max": (round(max(abs(e) for e in errs), 1) if errs
                            else None),
        "ceremony3_drops": n_cer3, "ceremony2plus_drops": n_cer2,
        "gasps": len(gasp_durs),
        "gasp_ms_median": (round(1000.0 * _median(gasp_durs), 1)
                           if gasp_durs else None),
        "beat_ms": round(1000.0 * beat_s, 1),
        "look_changes": tot, "look_on_boundary_pct": (round(look_pct, 1)
                                                      if tot else None),
        "palette_in_family_pct": round(run["palette_pct"], 1),
        "mover_entropy": round(_entropy(run["mover_time"]), 3),
        "led_entropy": round(_entropy(run["led_time"]), 3),
        "mover_programs": len(run["mover_time"]),
        "led_programs": len(run["led_time"]),
        "min_repeat_gap_s": (round(_min_repeat_gap(run["mover_seq"]), 1)
                             if len(run["mover_seq"]) > 1 else None),
        "strobe_s": round(run["strobe_s"], 2),
        "strobe_budget_s": round(budget, 2),
        "palettes_seen": run["palettes_seen"],
        "palette_family": sorted(_family(song)),
        "sustain_profile": prof.drop_sustain_level > 0.0,
        "arc_capable": bool(getattr(prof, "arc_cycle", ())),
        "sustain_seen": bool(run["sustain_seen"]),
        "drop_phases": run["phases"][:8],
        # ── v4 scored columns (CHOREOGRAPHY 8.7 / RD) ──────────────────
        "sustain_coverage": sustain_cov,
        "switchups": sw_meas,
        "switchups_expected": (sw_exp if sw_rows else None),
        "switchup_rows": sw_rows,
        "arc_seen": bool(run.get("arc_seen")),
        # ── v4.3 (CHOREOGRAPHY 10) ──
        "apron_appearances": len(ap_hits),
        "apron_per_30min": apron_per30,
        "night_arc_max": round(float(run.get("night_arc_max") or 0.0), 2),
        # ── v4.4: the two-band safety meter + the laser occupancy column ──
        "forbidden_lit_frames": int(run.get("gap_lit") or 0),
        "laser_top_cue": las["top_cue"],
        "laser_top_cue_pct": las["top_pct"],
        "laser_duty_pct": las["duty_pct"],
        "laser_cues_lit": las["cues"],
        "laser_share_pct": las["shares"],
        "move_sustain_pct": move_sus,
        "move_lit_min_pct": move_lit_min,
        "move_lit_worst_look": move_lit_worst,
        "accents_per_min": acc_min,
        "mover_run_median_s": run_med,
        "pair_repeat_median_s": pair_rpt,
        "strobe_spend_pct": spend_pct,
    }


def gates(rows: list, *, strict: bool, unknown_rows: list = None) -> list:
    """(name, ok, hard, detail). Hard failures exit non-zero."""
    out = []
    all_locked = [r for r in rows if r["locked"]]
    if not all_locked:
        return out
    # Hard timing gates run on songs whose artifact grid and the room agree on
    # the beat. The rest stay in the table, are named here, and are the data
    # jobs' problem, not the show's.
    locked = [r for r in all_locked if not r["grid_mismatch"]]
    skipped = [r for r in all_locked if r["grid_mismatch"]]
    if skipped:
        out.append(("artifact grid agrees with the room", False, False,
                    "%d/%d song(s) excluded from the timing gates: %s"
                    % (len(skipped), len(all_locked),
                       ", ".join("%s (artifact %.0f vs live %.0f BPM, %s)"
                                 % (r["session"][:24], r["bpm"], r["live_bpm"],
                                    r["grid_source"]) for r in skipped))))
    if not locked:
        return out

    errs = [r["drop_err_ms_median"] for r in locked
            if r["drop_err_ms_median"] is not None]
    med = _median(errs) if errs else float("nan")
    out.append(("drop timing (locked median)", bool(errs) and med <= DROP_TARGET_MS,
                True, "%.1f ms vs target <= %.0f ms over %d song(s)"
                % (med, DROP_TARGET_MS, len(errs))))

    missed = sum(r["drops_missed"] for r in locked)
    planned = sum(r["drops_planned"] for r in locked)
    rehit = sum(r.get("drops_rehit", 0) for r in locked)
    out.append(("every planned slam fired", missed == 0, True,
                "%d/%d planned slams missed%s"
                % (missed, planned,
                   " (%d re-hit conversion(s) credited)" % rehit
                   if rehit else "")))

    outliers = [(r["session"], r["drop_err_ms_median"]) for r in locked
                if r["drop_err_ms_median"] is not None
                and r["drop_err_ms_median"] > DROP_TARGET_MS]
    out.append(("no per-song timing outlier", not outliers, strict,
                "%d/%d song(s) over %.0f ms%s"
                % (len(outliers), len(locked), DROP_TARGET_MS,
                   (": " + ", ".join("%s %.0f ms" % (s[:22], e)
                                     for s, e in outliers)) if outliers
                   else "")))

    bad = [r["session"] for r in locked
           if r["gasps"] > int(r.get("sp_gasp_max", 1))]
    out.append(("gasp <= 1 per song", not bad, True,
                "over budget: %s" % (", ".join(s[:28] for s in bad) or "none")))

    bad = [(r["session"], r["gasp_ms_median"], r["beat_ms"]) for r in locked
           if r["gasp_ms_median"] is not None
           and not (0.6 * r["beat_ms"] <= r["gasp_ms_median"]
                    <= 1.4 * r["beat_ms"])]
    out.append(("gasp lasts one beat", not bad, True,
                "off-length: %s" % (", ".join("%s %.0f/%.0f ms"
                                              % (s[:20], g, b)
                                              for s, g, b in bad) or "none")))

    # Strobe budget is a SCARCITY budget, not the safety cap (the house 10 Hz
    # rule stays structural in the fixtures, gated hard by the sim). The
    # Director now publishes the shared room budget as strobe_budget_left
    # (deviation 28 closed — SHOW_ARCHITECTURE 11.1 #32) and every surface
    # soft-stops on it, so the ROOM total is enforceable — and enforced: a
    # locked song over its plan budget is a hard failure again.
    bad = [(r["session"], r["strobe_s"], r["strobe_budget_s"]) for r in locked
           if r["strobe_s"] > r["strobe_budget_s"] + 1e-6]
    out.append(("strobe inside budget", not bad, True,
                "over on %d/%d song(s)%s" % (
                    len(bad), len(locked),
                    (": " + ", ".join("%s %.1f/%.0f s" % (s[:20], g, b)
                                      for s, g, b in bad[:3])) if bad else "")))

    sus = [r for r in locked if r["sustain_profile"]]
    bad = [r["session"] for r in sus
           if r["drops_matched"] > 0 and not r["sustain_seen"]]
    out.append(("sustain phase on sustain profiles", not bad, True,
                "%d/%d sustain-profile song(s) missing it%s"
                % (len(bad), len(sus),
                   (": " + ", ".join(s[:24] for s in bad)) if bad else "")))

    lk = [r["look_on_boundary_pct"] for r in locked
          if r["look_on_boundary_pct"] is not None]
    v = _median(lk) if lk else float("nan")
    out.append(("look changes on section boundaries", bool(lk)
                and v >= LOOK_SOFT_PCT, strict,
                "%.0f%% median vs soft target >= %.0f%%" % (v, LOOK_SOFT_PCT)))

    pal = [r["palette_in_family_pct"] for r in locked]
    v = _median(pal) if pal else float("nan")
    out.append(("palette inside the plan's family", bool(pal)
                and v >= PAL_SOFT_PCT, strict,
                "%.0f%% median vs soft target >= %.0f%%" % (v, PAL_SOFT_PCT)))

    ent = [r["mover_entropy"] for r in locked]
    v = _median(ent) if ent else float("nan")
    out.append(("program variety (mover entropy)", bool(ent)
                and v >= ENTROPY_SOFT, strict,
                "%.2f median vs soft target >= %.2f" % (v, ENTROPY_SOFT)))

    # ── v4 HARD gates (CHOREOGRAPHY 8.7) ──────────────────────────────
    # Scope: profiles that hold a locked plateau (7.5 sustain profiles +
    # big_room's v4 gain). tech_house/default keep the v2 envelope on the
    # locked path BY CONTRACT (no arc, no plateau — 8.3 extends only via
    # the unlocked loudness-hold/promotion), so 0.9 coverage cannot apply.
    cov = [(r["session"], r["sustain_coverage"]) for r in locked
           if r["sustain_coverage"] is not None and r["drops_planned"] > 0
           and r.get("sustain_profile")]
    n_skip = sum(1 for r in locked if r["sustain_coverage"] is not None
                 and r["drops_planned"] > 0 and not r.get("sustain_profile"))
    bad = [(s, c) for s, c in cov if c < SUSTAIN_COV_LOCKED]
    out.append(("sustain coverage >= %.1f (locked)" % SUSTAIN_COV_LOCKED,
                bool(cov) and not bad, True,
                ("no scoreable drop section" if not cov else
                 "%d/%d sustain-profile song(s) under%s%s"
                 % (len(bad), len(cov),
                    (": " + ", ".join("%s %.2f" % (s[:22], c)
                                      for s, c in bad[:3])) if bad else "",
                    ("; %d non-plateau profile song(s) out of scope"
                     % n_skip) if n_skip else ""))))
    if unknown_rows:
        # Scope: profiles with an arc cycle. 8.3's unlocked lane (loudness-
        # hold + promotion "with the arc starting there") never engages on
        # an arc-less profile — tech_house's 1-bar accent grammar stands by
        # contract (RC: tech_house -> no arc), so 0.6 cannot apply to it.
        # Coverage itself is already scoped to sections whose slam FIRED
        # (detection is the analyzer's scoreboard, not 8.3's).
        cov_u = [(r["session"], r["sustain_coverage"]) for r in unknown_rows
                 if r["sustain_coverage"] is not None
                 and r["drops_planned"] > 0 and not r["grid_mismatch"]
                 and r.get("arc_capable", True)]
        bad = [(s, c) for s, c in cov_u if c < SUSTAIN_COV_UNKNOWN]
        out.append(("sustain coverage >= %.1f (unknown)"
                    % SUSTAIN_COV_UNKNOWN, bool(cov_u) and not bad, True,
                    ("no scoreable drop section" if not cov_u else
                     "%d/%d arc-capable song(s) under%s"
                     % (len(bad), len(cov_u),
                        (": " + ", ".join("%s %.2f" % (s[:22], c)
                                          for s, c in bad[:3]))
                        if bad else ""))))

    sw = [r for r in locked if r["switchups_expected"] is not None]
    bad = [r for r in sw if r["switchups"] != r["switchups_expected"]]
    out.append(("switch-ups = floor(bars/8)-1 (locked)", bool(sw) and not bad,
                True,
                ("no scoreable section" if not sw else
                 "%d/%d song(s) off%s"
                 % (len(bad), len(sw),
                    (": " + ", ".join("%s %d/%d" % (r["session"][:22],
                                                    r["switchups"],
                                                    r["switchups_expected"])
                                      for r in bad[:3])) if bad else ""))))

    # ── v4 SOFT gates (RD targets — harden after live tuning) ─────────
    def _soft(name, vals, ok_fn, fmt):
        have = [(s, x) for s, x in vals if x is not None]
        if not have:
            out.append((name, True, False, "no surface capture"))
            return
        bad = [(s, x) for s, x in have if not ok_fn(x)]
        out.append((name, not bad, strict,
                    "%d/%d song(s) off%s"
                    % (len(bad), len(have),
                       (": " + ", ".join(fmt % (s[:20], x)
                                         for s, x in bad[:3]))
                       if bad else "")))

    _soft("sustain any-head-moving >= %.0f%%" % MOVE_SUSTAIN_PCT,
          [(r["session"], r["move_sustain_pct"]) for r in locked],
          lambda x: x >= MOVE_SUSTAIN_PCT, "%s %.0f%%")
    _soft("lit looks any-head-moving >= %.0f%%" % MOVE_LIT_PCT,
          [(r["session"], r["move_lit_min_pct"]) for r in locked],
          lambda x: x >= MOVE_LIT_PCT, "%s %.0f%%")
    # v4.3 (CHOREOGRAPHY 10): apron appearances per 30 min, at night_arc
    # >= 0.5. SOFT by design and gated on the night arc, because the whole
    # point of the pricing is that the warm-up does NOT get the dive: a
    # song replayed at a low arc legitimately shows zero, and failing a
    # build over that would be measuring the budget, not the deployment.
    # Sessions on a rig with no calibrated zone drop out of the row too —
    # their number is a fact about the patch.
    _soft("apron appearances >= %.0f/30min (night_arc >= %.1f)"
          % (APRON_PER_30MIN, APRON_ARC_MIN),
          [(r["session"], r["apron_per_30min"]) for r in locked
           if (r.get("night_arc_max") or 0.0) >= APRON_ARC_MIN
           and r.get("apron_per_30min") is not None],
          lambda x: x >= APRON_PER_30MIN, "%s %.1f")
    # v4.4 (CHOREOGRAPHY 8.6): the TWO-BAND TILT MODEL, measured on the
    # wire over real songs. Not a taste number and not a soft one: a lit
    # frame with a beam in the forbidden region is the failure the whole
    # model exists to make impossible, so it is HARD and it is counted in
    # head-frames, not songs.
    gap_bad = [(r["session"], r.get("forbidden_lit_frames", 0))
               for r in locked if r.get("forbidden_lit_frames", 0) > 0]
    out.append(("no lit frame in the forbidden tilt region", not gap_bad,
                True,
                "%d/%d song(s) lit a beam between the show band and the "
                "apron%s" % (len(gap_bad), len(locked),
                             (": " + ", ".join("%s %d head-frames"
                                               % (s[:20], n)
                                               for s, n in gap_bad[:3]))
                             if gap_bad else "")))
    _soft("no laser cue over %.0f%% of lit time" % LASER_CUE_SHARE_MAX,
          [(r["session"], r.get("laser_top_cue_pct")) for r in locked],
          lambda x: x <= LASER_CUE_SHARE_MAX, "%s %.0f%%")
    _soft("laser gesture duty in [%.0f%%, %.0f%%]" % LASER_DUTY_BAND,
          [(r["session"], r.get("laser_duty_pct")) for r in locked],
          lambda x: LASER_DUTY_BAND[0] <= x <= LASER_DUTY_BAND[1],
          "%s %.0f%%")
    _soft("accents/min in [%.0f, %.0f]" % ACCENTS_MIN_BAND,
          [(r["session"], r["accents_per_min"]) for r in locked],
          lambda x: ACCENTS_MIN_BAND[0] <= x <= ACCENTS_MIN_BAND[1],
          "%s %.1f")
    _soft("median program run >= %.0f s" % RUN_MEDIAN_S,
          [(r["session"], r["mover_run_median_s"]) for r in locked],
          lambda x: x >= RUN_MEDIAN_S, "%s %.1f s")
    _soft("(program,palette) repeat >= %.0f s" % PAIR_REPEAT_S,
          [(r["session"], r["pair_repeat_median_s"]) for r in locked],
          lambda x: x >= PAIR_REPEAT_S, "%s %.0f s")
    _soft("strobe budget spend in [%.0f%%, %.0f%%]" % SPEND_BAND_PCT,
          [(r["session"], r["strobe_spend_pct"]) for r in locked
           if r["drops_matched"] > 0],
          lambda x: SPEND_BAND_PCT[0] <= x <= SPEND_BAND_PCT[1],
          "%s %.0f%%")
    return out


# ══════════════════════════════════════════════════════════════════════
# Report
# ══════════════════════════════════════════════════════════════════════
def _fmt(v, spec="%s", dash="-"):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return dash
    return spec % v


COLS = [("song", 30), ("profile", 13), ("grid", 4), ("drop", 5), ("err ms", 7),
        ("miss", 4), ("cer3", 4), ("gasp", 9), ("look%", 6), ("pal%", 5),
        ("Hmv", 5), ("Hled", 5), ("rpt s", 6), ("strobe", 10), ("sus", 4)]


def table(rows: list, title: str) -> None:
    print("")
    print(title)
    print("  " + "  ".join(h.ljust(w) for h, w in COLS))
    print("  " + "  ".join("-" * w for _, w in COLS))
    for r in rows:
        gasp = ("%d @%s ms" % (r["gasps"], _fmt(r["gasp_ms_median"], "%.0f"))
                if r["gasps"] else ("0" if r["ceremony3_drops"] == 0
                                    else "0 MISSING"))
        cells = [
            r["title"][-30:] if len(r["title"]) > 30 else r["title"],
            r["profile"],
            ("mm" if "madmom" in r["grid_source"] else "bt")
            + ("!" if r["grid_mismatch"] else ""),
            "%d/%d" % (r["drops_matched"], r["drops_planned"]),
            _fmt(r["drop_err_ms_median"], "%.1f"),
            "%d" % r["drops_missed"],
            "%d" % r["ceremony3_drops"],
            gasp,
            _fmt(r["look_on_boundary_pct"], "%.0f"),
            "%.0f" % r["palette_in_family_pct"],
            "%.2f" % r["mover_entropy"],
            "%.2f" % r["led_entropy"],
            _fmt(r["min_repeat_gap_s"], "%.0f"),
            "%.1f/%.0f" % (r["strobe_s"], r["strobe_budget_s"]),
            ("yes" if r["sustain_seen"] else
             ("MISS" if r["sustain_profile"] else "n/a")),
        ]
        print("  " + "  ".join(str(c)[:w].ljust(w)
                               for c, (_, w) in zip(cells, COLS)))


V4_COLS = [("song", 26), ("arc", 4), ("suscov", 6), ("swup", 7),
           ("mv sus%", 7), ("mv lit%", 8), ("acc/m", 6), ("run s", 6),
           ("rpt s", 6), ("spend%", 6), ("apron/30", 8), ("gap!", 5),
           ("laser cue", 16), ("duty%", 5)]


def v4_table(rows: list, title: str) -> None:
    """The v4 scoreboard (CHOREOGRAPHY 8.7 / RD): sustain coverage,
    switch-ups vs floor(bars/8)-1, movement, accents, run/repeat cadence,
    strobe spend — plus the two v4.3/v4.4 columns this file kept deferring:
    APRON appearances per 30 min beside the two-band safety count ("gap!",
    lit head-frames in the forbidden region, which must read 0), and the
    LASER occupancy pair (the busiest cue with its share of laser-ON wire
    time, and the gesture duty over armed time)."""
    print("")
    print(title)
    print("  " + "  ".join(h.ljust(w) for h, w in V4_COLS))
    print("  " + "  ".join("-" * w for _, w in V4_COLS))
    for r in rows:
        cells = [
            r["title"][-30:] if len(r["title"]) > 30 else r["title"],
            "yes" if r.get("arc_seen") else "no",
            _fmt(r.get("sustain_coverage"), "%.2f"),
            ("%d/%s" % (r.get("switchups", 0),
                        _fmt(r.get("switchups_expected"), "%d"))),
            _fmt(r.get("move_sustain_pct"), "%.0f"),
            ("%s@%s" % (_fmt(r.get("move_lit_min_pct"), "%.0f"),
                        (r.get("move_lit_worst_look") or "-")[:4])),
            _fmt(r.get("accents_per_min"), "%.1f"),
            _fmt(r.get("mover_run_median_s"), "%.1f"),
            _fmt(r.get("pair_repeat_median_s"), "%.0f"),
            _fmt(r.get("strobe_spend_pct"), "%.0f"),
            # v4.3: the rate, with the raw count in brackets — "0 (0)" on a
            # rig with no calibrated zone, which is a fact about the rig
            # and not a regression in the show.
            ("%s (%d)" % (_fmt(r.get("apron_per_30min"), "%.1f"),
                          r.get("apron_appearances", 0))),
            # v4.4: lit head-frames in the DERIVED forbidden region. Any
            # number but 0 is a hard failure, so it prints as a shout.
            ("0" if not r.get("forbidden_lit_frames")
             else "!!%d" % r["forbidden_lit_frames"]),
            ("%s %s%%" % ((r.get("laser_top_cue") or "-")[:10],
                          _fmt(r.get("laser_top_cue_pct"), "%.0f"))),
            _fmt(r.get("laser_duty_pct"), "%.0f"),
        ]
        print("  " + "  ".join(str(c)[:w].ljust(w)
                               for c, (_, w) in zip(cells, V4_COLS)))


def summarise(rows: list, label: str) -> dict:
    trusted = [r for r in rows if not r["grid_mismatch"]]
    errs = [r["drop_err_ms_median"] for r in trusted
            if r["drop_err_ms_median"] is not None]
    lk = [r["look_on_boundary_pct"] for r in rows
          if r["look_on_boundary_pct"] is not None]
    return {
        "mode": label, "songs": len(rows),
        "songs_grid_trusted": len(trusted),
        "drop_err_ms_median": round(_median(errs), 1) if errs else None,
        "drop_err_ms_worst": round(max(errs), 1) if errs else None,
        "drops_planned": sum(r["drops_planned"] for r in trusted),
        "drops_matched": sum(r["drops_matched"] for r in trusted),
        "drops_missed": sum(r["drops_missed"] for r in trusted),
        "drops_extra": sum(r["drops_extra"] for r in rows),
        "gasps": sum(r["gasps"] for r in rows),
        "ceremony3_drops": sum(r["ceremony3_drops"] for r in rows),
        "look_on_boundary_pct": round(_median(lk), 1) if lk else None,
        "palette_in_family_pct": round(
            _median([r["palette_in_family_pct"] for r in rows]), 1),
        "mover_entropy": round(_median([r["mover_entropy"] for r in rows]), 3),
        "led_entropy": round(_median([r["led_entropy"] for r in rows]), 3),
        "strobe_s": round(sum(r["strobe_s"] for r in rows), 1),
    }


# ══════════════════════════════════════════════════════════════════════
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("-n", "--songs", type=int, default=10,
                    help="how many songs (stratified across vibe classes)")
    ap.add_argument("--unknown", action="store_true",
                    help="also run every song with timeline_conf 0 (v2 "
                         "reactive) and print the anticipation delta")
    ap.add_argument("--unknown-only", action="store_true")
    ap.add_argument("--conf", type=float, default=0.95,
                    help="lock confidence for the locked pass (the gasp gate "
                         "is 0.9)")
    ap.add_argument("--surface-hz", type=float, default=40.0,
                    help="rate the real surfaces are rendered at (DMX_FPS)")
    ap.add_argument("--no-surfaces", action="store_true",
                    help="Director only — no DMX/LED/triangle render (fast)")
    ap.add_argument("--build-cache", action="store_true",
                    help="only run the analyzer sweep + cache it")
    ap.add_argument("--rebuild-cache", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--min-duration", type=float, default=60.0,
                    help="ignore sessions shorter than this (soundcheck clips)")
    ap.add_argument("--allow-dropless", action="store_true",
                    help="keep songs whose plan has no drop at all")
    ap.add_argument("--strict", action="store_true",
                    help="soft targets become hard ones")
    ap.add_argument("--json", default=OUT_JSON)
    ap.add_argument("--data-dir", default=DATA_DIR)
    ap.add_argument("--wire-hash", metavar="PATH", default=None,
                    help="run the selected sessions with the WIRE LOG on and "
                         "write {session: sha} to PATH instead of scoring. "
                         "This is the byte-identity handle for the AUTO show: "
                         "any render-path change that claims to be a no-op "
                         "must leave every hash untouched.")
    args = ap.parse_args()

    logging.disable(logging.CRITICAL)      # the Director narrates; we audit

    all_songs = discover(args.data_dir)
    if not all_songs:
        print("eval_show: no session in %s has songbrain.json + showplan.json "
              "+ audio.wav. Run `python -m songbrain.ingest` first." % args.data_dir)
        return 2
    # A capture with no planned drop and 40 seconds of audio is a soundcheck
    # clip, not a song: it can score neither drop timing nor a ceremony, and
    # it would silently eat one of the ten stratified slots. This is the only
    # filter — no cherry-picking on ceremony level or on how well anything
    # scored (see --min-duration / --allow-dropless to widen it back out).
    pool = [s for s in all_songs
            if s["duration_s"] >= args.min_duration
            and (args.allow_dropless or s["n_plan_drops"] > 0)]
    dropped = len(all_songs) - len(pool)
    songs = stratify(pool, args.songs)

    print("eval_show — %d of %d studied songs (%d clip(s) below %.0f s or with "
          "no planned drop excluded), stratified across %s"
          % (len(songs), len(all_songs), dropped, args.min_duration,
             ", ".join("%s x%d" % (k, v) for k, v in
                       sorted(Counter(s["profile"] for s in songs).items()))))
    if args.list:
        for s in songs:
            print("  %-13s %-58s %5.0f s  cache %s"
                  % (s["profile"], s["session"][:58], s["duration_s"],
                     "yes" if os.path.isfile(cache_path(s["session"]))
                     else "NO"))
        return 0

    missing = [s for s in songs
               if args.rebuild_cache or not os.path.isfile(
                   cache_path(s["session"]))]
    if missing:
        print("\nanalyzer sweep (real AudioAnalyzer on a song clock) — %d song(s), "
              "cached to %s" % (len(missing), CACHE_DIR))
        for s in missing:
            build_cache(s, force=args.rebuild_cache)
    if args.build_cache:
        return 0

    if args.wire_hash:
        # Byte identity for the non-timecoded (AUTO) show. One locked run per
        # session with the wire log on; the hash covers laser bytes, mover
        # bytes, the published dims and the two LED output gains — the whole
        # of what the room received — and nothing else, so a comment, a
        # rename or a re-ordered metric cannot move it.
        out = {}
        for s in songs:
            cached = CachedAudio(cache_path(s["session"]))
            run = run_song(s, cached, locked=True, conf=args.conf,
                           surface_hz=args.surface_hz, wire=True)
            w = run["wire"]
            out[s["session"]] = {
                "sha": w.wire_sha(), "surfaces": w.surface_sha(),
                "frames": int(w.n), "hz": round(w.hz, 3),
                "title": s["title"], "profile": s["profile"],
            }
            print("  %-58s %s  %5d frames" % (s["session"][:58],
                                              out[s["session"]]["sha"],
                                              w.n))
        os.makedirs(os.path.dirname(os.path.abspath(args.wire_hash)) or ".",
                    exist_ok=True)
        with open(args.wire_hash, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=1, sort_keys=True)
        print("\nwire hashes -> %s" % args.wire_hash)
        return 0

    modes = []
    if not args.unknown_only:
        modes.append(("locked", True))
    if args.unknown or args.unknown_only:
        modes.append(("unknown", False))

    results, t_start = {}, time.perf_counter()
    for label, locked in modes:
        rows = []
        for s in songs:
            cached = CachedAudio(cache_path(s["session"]))
            run = run_song(s, cached, locked=locked, conf=args.conf,
                           surface_hz=args.surface_hz,
                           capture_surfaces=not args.no_surfaces)
            r = score(s, run, locked=locked)
            r["sp_gasp_max"] = int((s["sp"].get("budgets") or {})
                                   .get("gasp_max_per_song", 1))
            rows.append(r)
            print("  %s %-46s drop %s ms" % (
                "L" if locked else "U", s["title"][-46:],
                _fmt(r["drop_err_ms_median"], "%.1f")))
        results[label] = rows

    for label, _ in modes:
        table(results[label], "── %s ─────────────────────────────────────"
              % ("LOCKED (SongBrain timeline)" if label == "locked"
                 else "UNKNOWN (timeline_conf 0 — v2 reactive)"))
        v4_table(results[label],
                 "── v4 drop arcs + variety (%s, CHOREOGRAPHY 8.7/RD) ──"
                 % label)

    print("")
    aggs = {}
    for label, _ in modes:
        a = summarise(results[label], label)
        aggs[label] = a
        print("  %-8s median drop err %8s ms | slams %d/%d (%d extra) | "
              "gasps %d | looks %s%% | palette %s%% | Hmv %.2f   [%d/%d songs "
              "with a grid the room agrees with]"
              % (label, _fmt(a["drop_err_ms_median"], "%.1f"),
                 a["drops_matched"], a["drops_planned"], a["drops_extra"],
                 a["gasps"], _fmt(a["look_on_boundary_pct"], "%.0f"),
                 _fmt(a["palette_in_family_pct"], "%.0f"), a["mover_entropy"],
                 a["songs_grid_trusted"], a["songs"]))

    if "locked" in aggs and "unknown" in aggs:
        kl, ku = aggs["locked"], aggs["unknown"]
        print("")
        print("  ANTICIPATION ADVANTAGE")
        if kl["drop_err_ms_median"] is not None \
                and ku["drop_err_ms_median"] is not None:
            print("    drop-hit timing   %8.1f ms locked   vs %9.1f ms "
                  "unknown   (%.0fx tighter)"
                  % (kl["drop_err_ms_median"], ku["drop_err_ms_median"],
                     ku["drop_err_ms_median"]
                     / max(1e-6, kl["drop_err_ms_median"])))
        print("    slams landed      %8d/%d locked   vs %9d/%d unknown"
              % (kl["drops_matched"], kl["drops_planned"],
                 ku["drops_matched"], ku["drops_planned"]))
        print("    gasps             %8d locked      vs %9d unknown"
              % (kl["gasps"], ku["gasps"]))
        print("    looks on boundary %8s%% locked     vs %9s%% unknown"
              % (_fmt(kl["look_on_boundary_pct"], "%.0f"),
                 _fmt(ku["look_on_boundary_pct"], "%.0f")))

    gs = gates(results.get("locked", []), strict=args.strict,
               unknown_rows=results.get("unknown"))
    print("")
    print("── gates ────────────────────────────────────────────────────")
    hard_fail = False
    for name, ok, hard, detail in gs:
        tag = "PASS" if ok else ("FAIL" if hard else "warn")
        if not ok and hard:
            hard_fail = True
        print("  %-4s %-38s %s" % (tag, name, detail))

    payload = {
        "tool": "eval_show", "version": 2,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "config": {"songs": len(songs), "conf": args.conf,
                   "surface_hz": args.surface_hz,
                   "surfaces": not args.no_surfaces,
                   "director_fps": getattr(cfg, "DIRECTOR_FPS", 100),
                   "beat_engine": getattr(cfg, "BEAT_ENGINE", "?"),
                   "strict": args.strict},
        "targets": {"drop_err_ms": DROP_TARGET_MS,
                    "look_on_boundary_pct": LOOK_SOFT_PCT,
                    "palette_in_family_pct": PAL_SOFT_PCT,
                    "mover_entropy": ENTROPY_SOFT,
                    # v4 (CHOREOGRAPHY 8.7 / RD)
                    "sustain_coverage_locked": SUSTAIN_COV_LOCKED,
                    "sustain_coverage_unknown": SUSTAIN_COV_UNKNOWN,
                    "move_sustain_pct": MOVE_SUSTAIN_PCT,
                    "move_lit_pct": MOVE_LIT_PCT,
                    "accents_per_min_band": list(ACCENTS_MIN_BAND),
                    "mover_run_median_s": RUN_MEDIAN_S,
                    "pair_repeat_s": PAIR_REPEAT_S,
                    "strobe_spend_band_pct": list(SPEND_BAND_PCT),
                    # v4.3 (CHOREOGRAPHY 10)
                    "apron_per_30min": APRON_PER_30MIN,
                    "apron_night_arc_min": APRON_ARC_MIN,
                    # v4.4 (CHOREOGRAPHY 8.6, the two-band tilt model)
                    "forbidden_lit_frames": 0,
                    "laser_cue_share_max_pct": LASER_CUE_SHARE_MAX,
                    "laser_duty_band_pct": list(LASER_DUTY_BAND)},
        "aggregate": aggs,
        "songs": {k: v for k, v in results.items()},
        "gates": [{"name": n, "ok": bool(o), "hard": bool(h), "detail": dt}
                  for n, o, h, dt in gs],
        "result": "FAIL" if hard_fail else "PASS",
        "wall_s": round(time.perf_counter() - t_start, 1),
    }
    os.makedirs(os.path.dirname(args.json) or ".", exist_ok=True)
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, default=str)
    print("")
    print("  JSON -> %s   (%.1f s)" % (args.json, payload["wall_s"]))
    print("RESULT: %s" % payload["result"])
    return 1 if hard_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
