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


class SurfaceRig:
    """The four consuming surfaces run off Director frames the way DMXShow /
    EffectRunner run them (mandated order: reset_defaults -> set_gate ->
    render -> finalize -> blit), with byte-level capture.

    Lifted from the wave-2 ceremony smoke rig; this is the same code path the
    gate signed off on, now driven by real songs end to end.
    """

    def __init__(self, clock) -> None:
        from dmx.fixtures import load_moving_heads, tilt_band, zones_of
        from dmx.laser import LASER_CUES, load_lasers, render_cue
        from dmx.mover_programs import MOVER_PROGRAMS
        from dmx.show import ShowContext
        import effects.led_show as led_show_mod
        import effects.triangle as triangle_mod
        from effects.led_show import LedShow
        from effects.triangle import TriangleRenderer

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
        for h in self.heads:
            h.reset_defaults()
        for las in self.lasers:
            las.reset_defaults()
            las.set_gate(frame.laser_armed, blackout, master)

        mname = frame.mover_program
        if mname in self._MOVER_PROGRAMS:
            prog = self._mprogs.get(mname)
            if prog is None:
                prog = self._mprogs[mname] = self._MOVER_PROGRAMS[mname]()
            if mname != self._mname:
                prog.enter(ctx)
                self._mname = mname
            prog.render(ctx)

        cname = frame.laser_cue if (frame.laser_armed and not blackout) \
            else "off"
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
            h.finalize(ctx.dt, master=master, blackout=blackout)
            h.blit(self._buffers)
        for las in self.lasers:
            las.blit(self._buffers)

        self.led.set_show_frame(frame)
        self.led.update(state)
        self.tri.update(state, frame)
        gain = 0.0 if blackout else master
        led_buf, tri_buf = self.led.wled.last, self.tri.wled.last
        led_max = int((led_buf.max() * gain)) if led_buf is not None else 0
        tri_max = int((tri_buf.max() * gain)) if tri_buf is not None else 0

        ch1 = max((las.ch[las.SWITCH] for las in self.lasers), default=0)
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
             surface_hz: float, capture_surfaces: bool = True) -> dict:
    """Drive the real Director (and the real surfaces) over one song."""
    t0 = 500000.0
    director_dt = 1.0 / float(getattr(cfg, "DIRECTOR_FPS", 100))
    surf_every = max(1, int(round((1.0 / surface_hz) / director_dt)))

    clock = _SongClock(t0)
    d = Director(_StubShared())
    d.set_night_arc(0.5)
    d.arm_lasers(True)
    d.attach_songlock(PerfectLock(song, t0, conf) if locked else NoLock())

    rig = SurfaceRig(clock) if capture_surfaces else None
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
