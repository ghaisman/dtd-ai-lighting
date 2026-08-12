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

# The cached analyzer sweep's field set. Timestamps (last_drop_t, last_pulse_t)
# are stored in SONG seconds, 0 = never, and re-based onto the injected wall
# clock at replay.
_F32 = ("sample_raw", "sample_smth", "fft_magnitude", "fft_major_peak",
        "melody_freq", "melody_mag", "beat_phase", "bpm", "confidence",
        "grid_confidence", "next_beat_eta_s", "build_intensity",
        "last_drop_t", "last_pulse_t", "pulse_level", "pulse_rate",
        "wub", "wub_rate_hz", "energy_low", "energy_mid", "energy_high",
        "bar_phase", "kick_prob", "hat_prob", "drop_prob")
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
        self.cols = {k: z[k] for k in _F32}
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
        from dmx.fixtures import load_moving_heads, zones_of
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
        return {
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
            errs.append((best - w) * 1000.0)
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
        "drops_matched": matched, "drops_missed": len(slams) - matched,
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
        "sustain_seen": bool(run["sustain_seen"]),
        "drop_phases": run["phases"][:8],
    }


def gates(rows: list, *, strict: bool) -> list:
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
    out.append(("every planned slam fired", missed == 0, True,
                "%d/%d planned slams missed" % (missed, planned)))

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

    gs = gates(results.get("locked", []), strict=args.strict)
    print("")
    print("── gates ────────────────────────────────────────────────────")
    hard_fail = False
    for name, ok, hard, detail in gs:
        tag = "PASS" if ok else ("FAIL" if hard else "warn")
        if not ok and hard:
            hard_fail = True
        print("  %-4s %-38s %s" % (tag, name, detail))

    payload = {
        "tool": "eval_show", "version": 1,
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
                    "mover_entropy": ENTROPY_SOFT},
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
