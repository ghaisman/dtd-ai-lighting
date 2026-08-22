"""
tests/test_timecode.py — the TIMECODE engine's flight test (TIMECODE.md,
normative; annexes docs/shows/inzo_*_timeline.json).

Plain stdlib script, same doctrine as tests/test_timeline.py: no pytest, no
sockets, no realtime sleeps. A synthetic 40 s WAV with four engineered
spectral edges stands in for the source file; the REAL loader measures its
anchors, the REAL Director runs on an injected clock, and the live audio it
sees is that same WAV replayed through the analyzer's 16-band aggregation
under a WANDERING GAIN — so every anchor match in here is also a proof that
the signature is level-invariant, which is the one property the AGC makes
non-negotiable.

  group 1  the show file: schema refusals (each with its own reason), grid
           precompute (bar/beat16 -> seconds, fractional bars, 3/4 meter),
           off-grid `at.t_s` passing through UNSNAPPED, cue ordering,
           state-cue lookup, the cue sheet, the registry's '_' skip and the
           `python -m show.timecode validate` CLI.
  group 2  anchor evidence: expectations measured from the WAV, the sidecar
           npz round-trip and its staleness key, the live ring buffer, and
           the matcher's three answers (confirm / inconclusive / miss).
  group 3  REFINING -> LOCKED_HARD: confirms accumulate on real audio, and
           NOT ONE CUE fires before the lock arms.
  group 4  a deliberately mis-seeded position (+3 s and -3 s) is corrected
           by the anchors BEFORE any cue fires (TIMECODE.md §4).
  group 5  LOCKED_HARD invariants: a rival song injected into the tracker
           is ignored, a total evidence famine is survived, timeline_conf
           stays pinned and the position keeps advancing on the grid clock.
  group 6  the four exits, and only the four: manual release, panic, song
           end + grace, total silence > 10 s — plus the authored pins being
           handed back to auto on the way out.
  group 7  cue timing: every cue within +-1 frame of its authored instant,
           the off-grid cue exact, and the ACCENT's per-surface transport
           leads applied to the right carriers.
  group 8  missed-cue policy: nothing retroactive after a late lock, state
           cues re-asserted from the latest one <= position, a backward
           nudge that cannot re-fire, and the bench preview.
  group 9  the verified annexes on the real WAVs, over the stream the
           analyzer actually PUBLISHES — post-AGC, truncated to uint8 — at
           two room levels: steady, and with the front-of-house fader
           wandering +-6 dB before the AGC. Anchors confirm on the authored
           instant, the sidecar's per-anchor skew calibration lands the
           published evidence within one Director frame of it, the engine
           moves a correct position by NOTHING (v1.2's gate2 residual), the
           fader changes no answer, and ambiguous anchors refuse to re-seed.
           Both timestamp bugs — v1's window-START index and v1.1's round()
           — fail this group loudly if put back.
           v4 adds THE ROOM, because everything above this line and all
           three release gates were measured DIGITALLY — the library file
           against a replay of itself — while the rig plays songs through
           SPEAKERS into a MIC. A static per-band room EQ is proved
           EXACTLY invisible to the v4 patch (and demonstrably visible to
           the v3 one); then the WAV is played through a modelled
           speaker/room/mic chain (±4 dB tilt, three modes to ±5.3 dB,
           25 dB SNR pink noise), recorded, and read back through the same
           publish path — every anchor must still confirm a correct
           position, without bias, while the SHIPPED v3 engine misses on
           the same audio.
  group 10 v1.1 look semantics: `auto` releases a look/palette pin, and
           the drop envelope's structural promotion overlays a pinned look
           under a hard lock — and only under one.
  group 11 v1.3 IDENTITY, with nothing made up. The real registry, the
           real db.npz content keys, the real songbrain artifact name
           ("auto INZO - Overthinker"), and the view built by the real
           SongLockThread._publish — which is where the live failure
           lived: groups 1-10 all match a synthetic title against a show
           file built from that same string, so the identity question was
           a tautology in every one of them and in all three gates.
           Asserts the resolved song_key for both shows, that the v1
           exact-name rule still REJECTS the artifact title (so the
           regression stays reproducible), that _tc_maybe_enter enters
           REFINING on both live views, that tolerant matching refuses
           fragments and ambiguity, that the WHY-NOT is recorded once per
           song, and that a wrapped frame_counter of 0 is deduped.
  group 13 v2.0 THE PATTERN LANGUAGE (RL-BRIEF 4.1/4.3). The step grammar
           one character at a time, the expansion's DETERMINISM (two
           loads, byte-identical lists -- "no randomness anywhere" is the
           language's own rule), `vary.cycle` / `cycle_beats`, onset lanes
           read from the timeline annex, the `size_follow` lane changing
           RATE with the transcribed bass, the expanded json, and the rule
           that a pattern or gesture cue is a CONTAINER which never
           dispatches itself.
  group 14 v2.0 `lasers.state` / `lasers.gesture`: all fifteen macros in
           the registry expand to real events, `beam_whip` is refused at
           LOAD (it was 4 of the 15 dead gestures the diagnosis found), a
           parameter the macro ignores is refused, and the LaserSchedule
           the DMX thread reads answers window / active / state_at /
           index_at with its own lead and its palette.
  group 15 v2.0 L1: under `authority: exclusive` a full-length show
           renders ZERO generative state changes -- with the SAME show at
           `shared` as the control, so the result means something. The
           hero scheduler, the ceremony machine and the three rings are
           each proved inert, and all of it comes back on exit.
  group 16 v2.0 the user's 25 %: the triangle's authorable dim end to end
           (Director -> ShowFrame -> EffectRunner), the movers held HARD
           with no exemption at all, and the one exemption -- strobe-class
           ceiling events flashing full -- firing, capped, and never
           landing on some third value. Plus the per-surface accent lanes
           that let two accents in one bar coexist.
  group 17 v2.0 THE LAW GATE. The reference show clears every L1-L16 row
           the validator computes; then eleven deliberately broken
           variants, one per regression the diagnosis named, each caught
           by its own law with numbers. Ends on the shipped v1.x shows:
           they must still LOAD, and the gate must still NAME their
           measured faults.
  group 18 v2.0 end to end: the reference show expands, validates, plays
           through the real Director, every expanded event lands within
           one frame of its authored instant, the schedule reaches the
           ShowFrame, and the state cues at an impact dispatch AFTER it.
  group 20 v2.4 THE FAN BOUNCE and DYNAMIC RANGE. Every macro in the
           registry `reads` exactly the parameters its ops consume; the
           bounce moves a CH14 byte on every step of a 24-byte band, is
           room space per unit under all seven symmetry modes, and is
           refused when it leaves the band; and L17 prices the contrast
           between the drops and everything else on the three shipped
           shows without un-gating them.

Run:  .venv\\Scripts\\python.exe tests\\test_timecode.py
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg                                              # noqa: E402
from effects.base import AudioState                               # noqa: E402
from show import timecode as tc                                   # noqa: E402
from show.director import Director, SongLockView                  # noqa: E402

logging.disable(logging.CRITICAL)     # the Director narrates; the test audits

DT = 0.01                             # 100 Hz director stepping (its own fps)
SR = 44100
SONG_ID = "tcsong01"
TITLE = "TIMECODE Test Song"
BPM = 120.0
BEAT_S = 60.0 / BPM
BAR_S = 4.0 * BEAT_S
# The WAV cycles four distinct spectral shapes on a 4 s grid, so an edge
# happens every 4 s and the same PAIR of shapes only recurs 16 s later —
# far outside the +-3.5 s re-seed window, which is what keeps every anchor
# unambiguous where it matters.
ANCHORS = (4.0, 8.0, 12.0, 16.0, 20.0, 24.0, 28.0, 32.0, 36.0)
WAV_S = 40.0

# ── the analyzer's timestamp convention (gate blocker 1, v1.1) ────────
#
# Derived from config HERE, and deliberately NOT imported from
# show.timecode: a test that reads the constant it is auditing cannot
# catch that constant being wrong. Read AudioAnalyzer._process
# (soundserver.py): `now = time.perf_counter()` is taken when the
# HOP_SIZE chunk has finished arriving, and the FFT that follows covers
# self._fft_buf — the FFT_CHUNK samples ENDING at that instant. So the
# live frame published at song position `pos` is the offline window that
# ENDS at `pos`, i.e. FFT_CHUNK/SAMPLE_RATE later than the index
# band_frames_from_wav gives that same window.
#
# Every synthetic live feed in this file is built with THIS number, and
# the expectations under test are built with show.timecode's. They have
# to agree, and until v1.1 they did not: the live side was synthesised
# from the same offline frame matrix by the same index, so both halves
# shared the WRONG convention by construction and this suite certified an
# 80-90 ms lateness it could not see.
LIVE_LAG_S = float(cfg.FFT_CHUNK) / float(cfg.SAMPLE_RATE)


# ══════════════════════════════════════════════════════════════════════
# Harness
# ══════════════════════════════════════════════════════════════════════
class Group:
    def __init__(self, num: int, title: str) -> None:
        self.num, self.title = num, title
        self.fails: list = []
        self.checks = 0

    def check(self, cond, msg: str) -> bool:
        self.checks += 1
        if not cond:
            self.fails.append(msg)
            return False
        return True

    def raises(self, fn, needle: str, msg: str) -> bool:
        try:
            fn()
        except tc.TimecodeError as e:
            return self.check(needle.lower() in str(e).lower(),
                              "%s: refused, but for the wrong reason (%s)"
                              % (msg, e))
        except Exception as e:      # noqa: BLE001
            return self.check(False, "%s: raised %s, not TimecodeError (%s)"
                              % (msg, type(e).__name__, e))
        return self.check(False, "%s: was ACCEPTED" % msg)

    def report(self) -> bool:
        tag = "PASS" if not self.fails else "FAIL"
        print("%s  group %d: %s (%d checks)" % (tag, self.num, self.title,
                                                self.checks))
        for m in self.fails[:8]:
            print("        %s" % m)
        if len(self.fails) > 8:
            print("        ... and %d more" % (len(self.fails) - 8))
        return not self.fails


class StubShared:
    def __init__(self) -> None:
        self.state = None

    def snapshot(self):
        return self.state


# ── the synthetic source file ─────────────────────────────────────────
SHAPES = (
    # A: low pad        B: full band                     C: air only
    ((55, .45), (82, .30), (124, .18)),
    ((55, .30), (110, .22), (740, .20), (1580, .16), (5200, .10)),
    ((4300, .30), (6700, .26), (9900, .20), (13500, .12)),
    # D: low + mid
    ((70, .40), (300, .28), (610, .22)),
)


def synth_wav(path: str) -> None:
    """40 s of four spectral shapes cycling on a 4 s grid.

    Each section is a different SHAPE (where the energy sits), never a
    different level: an anchor the matcher could find by loudness would be
    a test of the AGC, not of the signature. The cycle means every 4 s
    boundary is an edge with a distinct before/after pair inside any 3.5 s
    neighbourhood — the property the annexes' real anchors were CHOSEN for.
    """
    import soundfile as sf
    n = int(WAV_S * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7)
    x = np.zeros(n, np.float64)

    def tone(f, a, lo, hi):
        m = (t >= lo) & (t < hi)
        x[m] += a * np.sin(2.0 * np.pi * f * t[m])

    seg = 4.0
    for k in range(int(WAV_S / seg)):
        for f, a in SHAPES[k % len(SHAPES)]:
            tone(f, a, k * seg, (k + 1) * seg)
    # a slow tremolo so no section is a frozen frame, plus a noise floor
    x *= 0.85 + 0.15 * np.sin(2.0 * np.pi * 0.37 * t)
    x += 0.0015 * rng.standard_normal(n)
    sf.write(path, np.clip(x, -1.0, 1.0).astype(np.float32), SR, subtype="PCM_16")


# bar = 2.0 s at 120 BPM, beat16 counts SIXTEENTHS (8 = two beats = 1.0 s).
SHOW_CUES = [
    # (at, label, track, action, params, dur)
    ({"bar": 1, "beat16": 0}, "intro look", "look", "look",
     {"name": "deep"}, 0),                               # 2.0
    ({"bar": 1, "beat16": 8}, "intro palette", "look", "palette",
     {"name": "dusk"}, 0),                               # 3.0
    ({"bar": 3, "beat16": 0}, "movers up", "movers", "program",
     {"name": "line_wave"}, 0),                          # 6.0
    ({"bar": 5, "beat16": 0}, "lasers in", "lasers", "cue",
     {"name": "beat_step"}, 0),                          # 10.0
    ({"bar": 6, "beat16": 8}, "ceiling program", "ceiling", "program",
     {"name": "embers"}, 0),                             # 13.0
    ({"t_s": 17.5}, "post-lock moment", "moment", "fire",
     {"name": "room_wave", "bars": 2}, 0),
    ({"t_s": 19.123}, "OFF-GRID accent", "accent", "hit",
     {"moment": "white_pop", "keys": ["all"], "white": True}, 0),
    ({"bar": 11, "beat16": 0}, "the slam", "ceremony", "drop",
     {"arc": "chase", "escalation": 1, "hit": "wall"}, 0),   # 22.0
    ({"t_s": 26.0}, "gate", "room", "hold", {"carrier": "blackout"}, 0.5),
    ({"bar": 14, "beat16": 0}, "peak look", "look", "look",
     {"name": "peak"}, 0),                               # 28.0
    ({"t_s": 31.0}, "strobe rate down", "room", "strobe_rate",
     {"level": 0.5}, 0),
]


def show_dict(wav: str, *, anchors=ANCHORS, confirm_n: int = 3,
              cues=None, bpm: float = BPM, bpb: int = 4,
              downbeat0: float = 0.0) -> dict:
    return {
        "song": TITLE,
        "song_key": SONG_ID,
        "source_file": wav,
        "duration_s": WAV_S,
        "grid": {"bpm": bpm, "downbeat0_s": downbeat0, "constant": True,
                 "beats_per_bar": bpb},
        "hard_lock": {"confirm_n": confirm_n, "tol_ms": 60,
                      "anchors": [{"t": a, "feature_note": "edge %d" % i}
                                  for i, a in enumerate(anchors)]},
        "cues": [{"at": at, "label": lb, "track": tr, "action": ac,
                  "params": pr, **({"dur": du} if du else {})}
                 for at, lb, tr, ac, pr, du in (cues if cues is not None
                                                else SHOW_CUES)],
    }


def write_show(d: str, name: str, body: dict) -> str:
    p = os.path.join(d, name)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(body, fh, indent=1)
    return p


class Fixture:
    """One temp directory holding the WAV, the show file and its sidecar."""

    def __init__(self) -> None:
        self.dir = tempfile.mkdtemp(prefix="timecode_test_")
        self.wav = os.path.join(self.dir, "tc_test_song.wav")
        synth_wav(self.wav)
        self.path = write_show(self.dir, "tc_test.timecode.json",
                               show_dict(self.wav))
        self.show = tc.load_show(self.path, expectations="build")
        # The same 16-band matrix the Director will see live, measured once.
        self.frames, self.fr = tc.band_frames_from_wav(self.wav)

    def close(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)

    def frame_index(self, pos: float) -> int:
        """Which analyzer frame the LIVE chain has just published at song
        position `pos`: the one whose FFT_CHUNK window ENDED there.

        band_frames_from_wav's frame j is x[j*HOP : j*HOP+NFFT], so its
        audio ends at j/fr + LIVE_LAG_S — which means the frame published
        at `pos` is j = (pos - LIVE_LAG_S) * fr. Getting this one line
        wrong is gate blocker 1.
        """
        i = int(round((pos - LIVE_LAG_S) * self.fr))
        return max(0, min(self.frames.shape[0] - 1, i))

    def bands_at(self, pos: float, gain: float) -> np.ndarray:
        """The analyzer's 0-255 bands at song position `pos`, under a gain
        the test wanders on purpose (the AGC's job, in one line)."""
        v = self.frames[self.frame_index(pos)]
        m = float(v.max())
        if m <= 0.0:
            return np.zeros(16, np.uint8)
        return np.clip(v / m * gain, 0, 255).astype(np.uint8)


FIX: "Fixture | None" = None


def audio(now: float, pos: float, counter: int, *, level: float = 120.0,
          bpm: float = BPM, grid: float = 0.9) -> AudioState:
    """One analyzer frame: a trusted live grid, plus THIS position's real
    band shape under a wandering gain."""
    gain = 150.0 + 90.0 * np.sin(2.0 * np.pi * 0.11 * now)
    beats = max(0.0, pos) * bpm / 60.0
    phase = beats % 1.0
    return AudioState(
        sample_raw=level, sample_smth=level, fft_magnitude=400.0,
        fft_bands=FIX.bands_at(pos, float(gain)), frame_counter=counter,
        beat_phase=phase, bpm=bpm, grid_confidence=grid,
        next_beat_eta_s=(1.0 - phase) * 60.0 / bpm,
        beat_in_bar=int(beats) % 4, section="steady",
        energy_low=0.6 * level, energy_mid=0.5 * level,
        energy_high=0.4 * level)


class FakeLock:
    """The Director-facing SongLock protocol, with the knobs §2 cares about:
    a position ERROR (the mis-seed), a rival song and a famine."""

    def __init__(self, t0: float, pos0: float, *, err: float = 0.0) -> None:
        self.t0, self.pos0, self.err = t0, pos0, err
        self.state = "LOCKED"
        self.conf = 0.9
        self.song = SONG_ID
        self.title = TITLE
        self.confirm_age = 0.5

    def true_pos(self, now: float) -> float:
        return self.pos0 + (now - self.t0)

    def view(self, now: float):
        if self.state in ("SEARCHING", "LOST"):
            return SongLockView(state=self.state)
        return SongLockView(state=self.state, song_id=self.song,
                            title=self.title, conf=self.conf,
                            pos_s=self.true_pos(now) + self.err, scale=1.0,
                            confirm_age_s=self.confirm_age)


def make_director(lock=None, shows=()) -> Director:
    d = Director(StubShared())
    d.set_night_arc(0.5)
    if lock is not None:
        d.attach_songlock(lock)
    if shows:
        d.attach_timecode(list(shows))
    return d


def run(d: Director, lock: FakeLock, t0: float, seconds: float, *,
        on_tick=None, silent_from: float = -1.0) -> list:
    """Step the REAL _tick over an injected clock, feeding the REAL audio
    for wherever the song actually is. Returns (now, pos, frame) rows."""
    rows = []
    n = int(seconds / DT)
    for i in range(n):
        now = t0 + i * DT
        pos = lock.true_pos(now)
        if 0.0 <= silent_from <= now - t0:
            st = audio(now, pos, i, level=0.5)      # below SILENCE_LEVEL
            st = AudioState(**{**st.__dict__, "sample_smth": 0.5,
                               "sample_raw": 0.5})
        else:
            st = audio(now, pos, i)
        d._tick(st, now, DT)
        rows.append((now, pos, d.snapshot()))
        if on_tick is not None:
            on_tick(i, now, pos, d)
    return rows


def fired(d: Director) -> list:
    p = d._tc_player
    return list(p.log) if p is not None else []


def real_cues(d: Director) -> list:
    return [r for r in fired(d) if not r.reasserted]


# ══════════════════════════════════════════════════════════════════════
# group 1 — the show file
# ══════════════════════════════════════════════════════════════════════
def group_1(g: Group) -> None:
    d = FIX.dir
    show = FIX.show

    # ── the grid precompute ──────────────────────────────────────────
    g.check(abs(show.beat_s - 0.5) < 1e-9 and abs(show.bar_s - 2.0) < 1e-9,
            "grid: 120 BPM -> 0.5 s beat, 2.0 s bar (got %.4f/%.4f)"
            % (show.beat_s, show.bar_s))
    g.check(abs(show.t_of(14, 0) - 28.0) < 1e-9,
            "bar 14 beat16 0 -> 28.000 s (got %.4f)" % show.t_of(14, 0))
    g.check(abs(show.t_of(6, 8) - 13.0) < 1e-9,
            "bar 6 beat16 8 = bar 6 + TWO BEATS -> 13.000 s (got %.4f)"
            % show.t_of(6, 8))
    g.check(abs(show.t_of(0, 1) - 0.125) < 1e-9,
            "beat16 1 is a SIXTEENTH (0.125 s at 120 BPM, got %.4f)"
            % show.t_of(0, 1))
    g.check(abs(show.t_of(3.5, 0) - 7.0) < 1e-9,
            "FRACTIONAL bars are legal: bar 3.5 -> 7.000 s (got %.4f)"
            % show.t_of(3.5, 0))
    off = [c for c in show.cues if c.off_grid]
    g.check(len(off) == 4, "4 cues authored off-grid (got %d)" % len(off))
    acc = [c for c in show.cues if c.label == "OFF-GRID accent"][0]
    g.check(acc.t_s == 19.123,
            "at.t_s passes through UNSNAPPED: 19.123 (got %r)" % acc.t_s)
    g.check(abs(acc.bar - 9) < 1e-9 and abs(acc.beat16 - 8.984) < 1e-3,
            "an off-grid cue still REPORTS its grid position (bar %.3f, "
            "16th %.3f)" % (acc.bar, acc.beat16))
    g.check([c.t_s for c in show.cues] == sorted(c.t_s for c in show.cues),
            "cues are sorted by instant regardless of authored order")
    g.check(all(show.cues[i].i != show.cues[j].i
                for i in range(len(show.cues))
                for j in range(i + 1, len(show.cues))),
            "every cue keeps a stable authored index")

    # 3/4 (INZO - Angst is 150.01 BPM in 3): a bar is THREE beats
    three = tc.load_show(write_show(d, "three.timecode.json",
                                    show_dict(FIX.wav, bpb=3, bpm=150.01,
                                              downbeat0=0.176, cues=[])),
                         expectations="off")
    g.check(abs(three.bar_s - 3.0 * 60.0 / 150.01) < 1e-9,
            "3 beats/bar: bar = 3 beats (got %.5f)" % three.bar_s)
    g.check(abs(three.t_of(1, 0) - (0.176 + 3.0 * 60.0 / 150.01)) < 1e-9,
            "downbeat0 offsets every grid instant")

    # ── state-cue lookup (§3's mid-song scene) ───────────────────────
    at16 = {c.key: c for c in show.state_cues_at(16.5)}
    g.check(("look", "look") in at16 and at16[("look", "look")].t_s == 2.0,
            "state_cues_at picks the LATEST look <= pos")
    g.check(("look", "palette") in at16 and ("movers", "program") in at16
            and ("lasers", "cue") in at16 and ("ceiling", "program") in at16,
            "state_cues_at covers every dial the show has pinned (got %s)"
            % sorted(k for k in at16))
    at30 = {c.key: c for c in show.state_cues_at(30.0)}
    g.check(at30[("look", "look")].label == "peak look",
            "a later look SUPERSEDES the earlier one (got %r)"
            % at30[("look", "look")].label)
    g.check(all(c.is_state for c in show.state_cues_at(40.0)),
            "state_cues_at returns ONLY state cues")
    g.check(not any(c.track == "accent" for c in show.state_cues_at(40.0)),
            "an accent is never a state cue")
    g.check(show.next_index(19.0) == [c.t_s for c in show.cues].index(19.123),
            "next_index finds the first cue >= a position")

    # ── the refusals, each for its own reason ────────────────────────
    def bad(mutate, name="bad.timecode.json"):
        body = show_dict(FIX.wav)
        mutate(body)
        p = write_show(d, name, body)
        return lambda: tc.load_show(p, expectations="off")

    g.raises(bad(lambda b: b.pop("grid")), "missing 'grid'",
             "a file with no grid")
    g.raises(bad(lambda b: b["grid"].update(constant=False)), "constant",
             "a non-constant grid")
    g.raises(bad(lambda b: b["grid"].update(bpm=0)), "bpm",
             "a zero BPM")
    g.raises(bad(lambda b: b["grid"].update(beats_per_bar=0)), "beats_per_bar",
             "0 beats per bar")
    g.raises(bad(lambda b: b["hard_lock"].update(anchors=[])), "anchors is empty",
             "a hard_lock with no anchors")
    g.raises(bad(lambda b: b["hard_lock"].update(confirm_n=12)), "anchors",
             "confirm_n above the anchor count")
    g.raises(bad(lambda b: b["hard_lock"]["anchors"].reverse()), "increase",
             "anchors out of order")
    g.raises(bad(lambda b: b["cues"].append(
        {"at": {"bar": 1, "beat16": 0, "t_s": 3.0}, "label": "x",
         "track": "look", "action": "look", "params": {"name": "deep"}})),
        "both", "a cue with both a grid instant and an absolute one")
    g.raises(bad(lambda b: b["cues"].append(
        {"at": {}, "label": "x", "track": "look", "action": "look",
         "params": {"name": "deep"}})), "needs", "a cue with no instant")
    g.raises(bad(lambda b: b["cues"].append(
        {"at": {"t_s": 1.0}, "track": "look", "action": "look",
         "params": {"name": "deep"}})), "label", "a cue with no label")
    g.raises(bad(lambda b: b["cues"].append(
        {"at": {"t_s": 1.0}, "label": "x", "track": "smoke", "action": "on",
         "params": {}})), "unknown track", "an unknown track")
    g.raises(bad(lambda b: b["cues"].append(
        {"at": {"t_s": 1.0}, "label": "x", "track": "look", "action": "spin",
         "params": {}})), "no action", "an unknown action")
    g.raises(bad(lambda b: b["cues"].append(
        {"at": {"t_s": 1.0}, "label": "x", "track": "look", "action": "look",
         "params": {}})), "needs params.name", "a cue missing a required param")
    g.raises(bad(lambda b: b["cues"].append(
        {"at": {"t_s": 1.0}, "label": "x", "track": "look", "action": "look",
         "params": {"name": "deep", "colour": "red"}})), "no parameter",
        "a cue with an invented param")
    g.raises(bad(lambda b: b["cues"].append(
        {"at": {"t_s": 1.0}, "label": "x", "track": "movers", "action": "dim",
         "params": {"level": 4.0}})), "level", "a dim above 1.0")
    g.raises(bad(lambda b: b["cues"].append(
        {"at": {"t_s": 1.0}, "label": "x", "track": "room", "action": "hold",
         "params": {"carrier": "blackout"}})), "dur",
        "a carrier hold with no duration (a latch)")
    g.raises(bad(lambda b: b["cues"].append(
        {"at": {"t_s": 900.0}, "label": "x", "track": "look", "action": "look",
         "params": {"name": "deep"}})), "duration",
        "a cue past the file's own end")
    g.raises(bad(lambda b: b["hard_lock"]["anchors"].append({"t": 999.0})),
             "duration", "an anchor past the file's own end")
    g.raises(bad(lambda b: b["cues"].append(
        {"at": {"t_s": 1.0}, "label": "x", "track": "accent", "action": "hit",
         "params": {"surfaces": ["smoke"]}})), "accent surface",
        "an accent addressing a surface that does not exist")
    g.raises(lambda: tc.load_show(os.path.join(d, "nope.json")), "no such",
             "a file that is not there")

    # ── registry + cue sheet + CLI ───────────────────────────────────
    write_show(d, "_reference.timecode.json", show_dict(FIX.wav))
    shows, errors = tc.load_registry(d, expectations="off")
    names = sorted(os.path.basename(s.path) for s in shows)
    g.check("_reference.timecode.json" not in names,
            "the registry SKIPS _-prefixed reference files (got %s)" % names)
    g.check("tc_test.timecode.json" in names,
            "the registry loads real show files (got %s)" % names)
    g.check(any("bad.timecode.json" in e for e in errors),
            "a broken file is reported, not raised (%d errors)" % len(errors))
    g.check(all("bad" not in os.path.basename(s.path) for s in shows),
            "a broken file never reaches the Director")

    md = tc.cue_sheet_md(show, ["a warning"])
    g.check("| 19.123 |" in md and "OFF-GRID" in md.upper(),
            "the cue sheet shows the off-grid instant and says so")
    g.check(md.count("|") > 60 and "## Anchors" in md and "## Cues" in md,
            "the cue sheet has both tables")

    r = subprocess.run([sys.executable, "-m", "show.timecode", "validate",
                        FIX.path], capture_output=True, text=True,
                       cwd=os.path.dirname(os.path.dirname(
                           os.path.abspath(__file__))))
    g.check(r.returncode == 0 and "OK" in r.stdout,
            "CLI `validate` accepts a good file (rc=%d)" % r.returncode)
    r2 = subprocess.run([sys.executable, "-m", "show.timecode", "validate",
                         os.path.join(d, "bad.timecode.json")],
                        capture_output=True, text=True,
                        cwd=os.path.dirname(os.path.dirname(
                            os.path.abspath(__file__))))
    g.check(r2.returncode == 1 and "FAIL" in r2.stdout,
            "CLI `validate` fails a bad file with a non-zero exit (rc=%d)"
            % r2.returncode)


# ══════════════════════════════════════════════════════════════════════
# group 2 — anchor evidence
# ══════════════════════════════════════════════════════════════════════
def group_2(g: Group) -> None:
    show, exp = FIX.show, FIX.show.expectations
    g.check(exp is not None and len(exp) == len(ANCHORS),
            "expectations measured for every anchor")
    g.check(exp.sig.shape == (len(ANCHORS), tc.SIG_DIM),
            "one patch per anchor, %d wide (got %s)" % (tc.SIG_DIM,
                                                        exp.sig.shape))
    g.check(all(abs(np.linalg.norm(exp.sig[i]) - 1.0) < 1e-4
                for i in range(len(exp))),
            "every patch is unit-norm (so a score IS a cosine)")
    g.check(all(float(exp.rival[i]) < 0.97 for i in range(len(exp))),
            "the engineered edges are unambiguous in their own source "
            "(rivals %s)" % np.round(exp.rival, 3).tolist())

    # the sidecar round-trip + its staleness key
    p = show.sidecar_path()
    g.check(os.path.exists(p), "the sidecar npz was written (%s)" % p.name)
    again = tc.load_show(show.path, expectations="cache")
    g.check(again.expectations is not None
            and np.allclose(again.expectations.sig, exp.sig),
            "the sidecar reloads the same patches (no recompute)")
    moved = write_show(FIX.dir, "shifted.timecode.json",
                       show_dict(FIX.wav,
                                 anchors=tuple(ANCHORS[:-1]) + (36.5,)))
    shifted = tc.load_show(moved, expectations="off")
    shutil.copyfile(str(p), str(shifted.sidecar_path()))
    g.check(tc.load_expectations(shifted) is None,
            "a sidecar whose ANCHORS have moved is rejected as stale")

    # level invariance: the shape is the measurement, not the volume
    a = tc.band_shape(np.array([1.0, 2.0, 4.0] + [0.5] * 13))
    b = tc.band_shape(np.array([1.0, 2.0, 4.0] + [0.5] * 13) * 137.0)
    g.check(float(np.dot(a, b)) > 0.9999,
            "band_shape is gain-invariant (a 137x louder room scores %.5f)"
            % float(np.dot(a, b)))

    # the live ring
    ring = tc.LiveBands(seconds=4.0, rate_hz=100.0)
    g.check(ring.signature_at(1.0) is None, "an empty ring scores nothing")
    for i in range(400):
        ring.push(100.0 + i * 0.01, FIX.bands_at(20.0 + i * 0.01, 200.0), i)
    g.check(ring.push(105.0, FIX.bands_at(25.0, 200.0), 399) is False,
            "a repeated analyzer frame is dropped (counter dedupe)")
    lo, hi = ring.span
    g.check(abs(lo - 100.0) < 0.02 and abs(hi - 103.99) < 0.02,
            "the ring reports the span it holds (%.2f..%.2f)" % (lo, hi))
    g.check(ring.signature_at(100.05) is None,
            "a window that reaches before the ring returns nothing at all "
            "(never a mean over a shorter span)")

    # the matcher's answers, on real audio replayed at a known offset. The
    # gain wanders across the ring: every match below is also a proof that
    # the signature does not care how loud the room is.
    m = tc.AnchorMatcher(show, exp)
    for ai in (1, 3, 5, 7):                    # anchors well inside the file
        at = ANCHORS[ai]
        ring = tc.LiveBands(seconds=20.0, rate_hz=100.0)
        base = 1000.0 + ai * 100.0
        # -7 .. +8 s: enough either side of a 2.5 s error for the re-seed's
        # own +-3.5 s window to exist. A window that is not there is not a
        # miss, it is a WAIT (group 4 proves that end to end).
        for i in range(1500):
            pos = at - 7.0 + i * 0.01
            gain = 80.0 + 120.0 * abs(np.sin(0.013 * i))
            ring.push(base + i * 0.01, FIX.bands_at(pos, gain), i)
        wall_true = base + 7.0                 # when `at` really happened
        r = m.confirm(ai, ring, wall_true)
        g.check(r.outcome == tc.CONFIRM and abs(r.offset_s) <= 0.02,
                "anchor %d on a correct position: CONFIRM at %+.0f ms "
                "(score %.3f, outcome %s)"
                % (ai, r.offset_s * 1000.0, r.score, r.outcome))
        # ... the same audio, believing we are 2.5 s further along than we are
        r2 = m.confirm(ai, ring, wall_true + 2.5)
        g.check(r2.outcome == tc.MISS,
                "anchor %d, position 2.5 s wrong: MISS (got %s, score %.3f)"
                % (ai, r2.outcome, r2.score))
        r3 = m.reseed(ai, ring, wall_true + 2.5)
        g.check(r3.reseed and abs(r3.offset_s + 2.5) < 0.06,
                "anchor %d re-seeds by %+.3f s (wanted -2.500)"
                % (ai, r3.offset_s))
        r4 = m.reseed(ai, ring, wall_true - 2.5)
        g.check(r4.reseed and abs(r4.offset_s - 2.5) < 0.06,
                "anchor %d re-seeds the OTHER way by %+.3f s (wanted +2.500)"
                % (ai, r4.offset_s))
    # an anchor scored before its evidence exists is UNREADY, never a miss
    thin = tc.LiveBands(seconds=4.0, rate_hz=100.0)
    for i in range(50):
        thin.push(2000.0 + i * 0.01, FIX.bands_at(8.0 + i * 0.01, 150.0), i)
    g.check(m.confirm(1, thin, 2000.4).outcome == tc.UNREADY,
            "not enough audio yet = UNREADY (a miss would reset the confirms)")
    g.check(not m.reseed_ready(thin, 2000.4),
            "and the re-seed window is honestly reported as not ready — a "
            "position running EARLY has to wait for its own audio")


# ══════════════════════════════════════════════════════════════════════
# group 3 — REFINING -> LOCKED_HARD, and no cue before it
# ══════════════════════════════════════════════════════════════════════
def group_3(g: Group) -> None:
    t0 = time.perf_counter()
    lock = FakeLock(t0, pos0=1.0)
    d = make_director(lock, [FIX.show])
    seen = {"refining": None, "hard": None, "fired_before_hard": []}

    def on_tick(i, now, pos, dd):
        if dd._tc_state == "REFINING" and seen["refining"] is None:
            seen["refining"] = pos
        if dd._tc_state == "LOCKED_HARD":
            if seen["hard"] is None:
                seen["hard"] = pos
        elif dd._tc_player is not None and dd._tc_player.fired_count:
            seen["fired_before_hard"].append(pos)

    run(d, lock, t0, 16.0, on_tick=on_tick)

    g.check(seen["refining"] is not None and seen["refining"] < 1.2,
            "REFINING starts as soon as the tracker names a timecoded song "
            "(at %s)" % seen["refining"])
    g.check(d._tc_state == "LOCKED_HARD", "LOCKED_HARD reached (state %r)"
            % d._tc_state)
    g.check(seen["hard"] is not None and abs(seen["hard"] - 12.6) < 0.4,
            "the lock arms on the 3rd anchor's evidence (~12.6 s, got %s)"
            % (round(seen["hard"], 3) if seen["hard"] else None))
    g.check(not seen["fired_before_hard"],
            "NOT ONE cue fired before LOCKED_HARD (%d did)"
            % len(seen["fired_before_hard"]))
    g.check(d._tc_confirms >= FIX.show.confirm_n,
            "confirm_n consecutive confirms recorded (%d)" % d._tc_confirms)
    g.check(abs(d._tc_position(t0 + 15.0) - lock.true_pos(t0 + 15.0)) < 0.06,
            "the hard clock agrees with the truth to within tol")
    st = d.timecode_state()
    g.check(st["state"] == "HARD" and st["song"] == TITLE
            and st["confirms"] >= 3,
            "timecode_state() publishes HARD for the dashboard (%s)" % st)
    f = d.snapshot()
    g.check(f.timecode == "HARD" and abs(f.timecode_pos - 17.0) < 1.2,
            "the frame carries the state and the position (%r/%.2f)"
            % (f.timecode, f.timecode_pos))
    g.check(f.timeline_conf >= 0.98,
            "timeline_conf pinned high under the hard lock (%.3f)"
            % f.timeline_conf)

    # the re-asserted scene: the show's state cues up to 24.6 s
    ra = [r for r in fired(d) if r.reasserted]
    g.check({r.label for r in ra} >= {"intro look", "intro palette",
                                      "movers up", "lasers in"},
            "the mid-song lock re-asserted the authored scene (%s)"
            % sorted(r.label for r in ra))
    g.check(f.look == "deep" and f.palette == "dusk"
            and f.mover_override == "line_wave"
            and f.laser_override == "beat_step",
            "the room IS in the authored scene (look %r, palette %r, "
            "movers %r, lasers %r)" % (f.look, f.palette, f.mover_override,
                                       f.laser_override))


# ══════════════════════════════════════════════════════════════════════
# group 4 — a mis-seeded position, corrected before any cue fires
# ══════════════════════════════════════════════════════════════════════
def group_4(g: Group) -> None:
    for err in (3.0, -3.0):
        t0 = time.perf_counter()
        lock = FakeLock(t0, pos0=1.0, err=err)
        d = make_director(lock, [FIX.show])
        state = {"reseeded": False, "cue_before_fix": 0, "err_at_lock": None}

        def on_tick(i, now, pos, dd, _err=err, _lock=lock):
            if dd._tc_reseeds and not state["reseeded"]:
                state["reseeded"] = True
            if dd._tc_state == "LOCKED_HARD" and state["err_at_lock"] is None:
                state["err_at_lock"] = dd._tc_position(now) - _lock.true_pos(now)
            if (dd._tc_player is not None and dd._tc_player.fired_count
                    and not state["reseeded"]):
                state["cue_before_fix"] += 1

        run(d, lock, t0, 25.0, on_tick=on_tick)

        g.check(state["reseeded"],
                "%+.0f s mis-seed: an anchor re-seeded the position" % err)
        g.check(d._tc_reseeds >= 1 and d._tc_state == "LOCKED_HARD",
                "%+.0f s mis-seed: LOCKED_HARD reached anyway (state %r, "
                "%d re-seeds)" % (err, d._tc_state, d._tc_reseeds))
        g.check(state["cue_before_fix"] == 0,
                "%+.0f s mis-seed: no cue fired on the wrong position" % err)
        g.check(state["err_at_lock"] is not None
                and abs(state["err_at_lock"]) < 0.06,
                "%+.0f s mis-seed: position corrected to %s s of truth before "
                "the lock armed"
                % (err, None if state["err_at_lock"] is None
                   else round(state["err_at_lock"], 4)))
        for r in real_cues(d):
            g.check(abs(r.error_s) <= DT + 1e-6,
                    "%+.0f s mis-seed: cue %r still landed within a frame "
                    "(%+.1f ms)" % (err, r.label, r.error_s * 1000.0))


# ══════════════════════════════════════════════════════════════════════
# group 5 — LOCKED_HARD invariants
# ══════════════════════════════════════════════════════════════════════
def group_5(g: Group) -> None:
    t0 = time.perf_counter()
    lock = FakeLock(t0, pos0=1.0)           # arms on the 3rd anchor (12 s)
    d = make_director(lock, [FIX.show])
    run(d, lock, t0, 14.0)
    if not g.check(d._tc_state == "LOCKED_HARD",
                   "hard lock armed before the invariants (state %r)"
                   % d._tc_state):
        return
    t1 = t0 + 14.0
    pos_at_lock = d._tc_position(t1)

    # ── RIVAL INJECTION: the tracker changes its mind ────────────────
    lock.song, lock.title = "someothersong", "Some Other Song"
    lock.conf = 0.99
    rows = run(d, lock, t1, 3.0)
    f = rows[-1][2]
    g.check(d._tc_state == "LOCKED_HARD",
            "a rival song does NOT break the hard lock (state %r)"
            % d._tc_state)
    g.check(f.song_id == SONG_ID and f.song_title == TITLE,
            "the room still says it is playing the hard-locked song "
            "(%r/%r)" % (f.song_id, f.song_title))
    g.check(f.timeline_conf >= 0.98,
            "timeline_conf still pinned through the rival (%.3f)"
            % f.timeline_conf)
    drift = d._tc_position(t1 + 3.0) - (pos_at_lock + 3.0)
    g.check(abs(drift) < 0.03,
            "the position kept advancing on the grid clock through the "
            "rival (%+.3f s of drift)" % drift)

    # ── FAMINE: no evidence at all, for longer than any coast ────────
    lock.song, lock.title = SONG_ID, TITLE
    lock.state = "SEARCHING"
    lock.conf = 0.0
    rows = run(d, lock, t1 + 3.0, 6.0)
    f = rows[-1][2]
    g.check(d._tc_state == "LOCKED_HARD",
            "a total tracker famine does NOT demote the hard lock (state %r)"
            % d._tc_state)
    g.check(f.timeline_conf >= 0.98 and f.song_id == SONG_ID,
            "conf pinned and identity held through the famine (%.3f, %r)"
            % (f.timeline_conf, f.song_id))
    drift = d._tc_position(t1 + 9.0) - (pos_at_lock + 9.0)
    g.check(abs(drift) < 0.05,
            "the grid clock carried the show through the famine (%+.3f s)"
            % drift)
    g.check(d.snapshot().timecode == "HARD",
            "the published frame still says HARD")

    # ── the nudge cap: an anchor may only move the clock 20 ms ───────
    cap = float(getattr(cfg, "TIMECODE_NUDGE_MAX_MS", 20.0)) / 1000.0
    g.check(d._tc_nudge_total <= cap * len(ANCHORS) + 1e-9,
            "no anchor moved the clock more than the %d ms cap (total %.1f "
            "ms over the run)" % (cap * 1000.0, d._tc_nudge_total * 1000.0))


# ══════════════════════════════════════════════════════════════════════
# group 6 — the four exits, and only the four
# ══════════════════════════════════════════════════════════════════════
def group_6(g: Group) -> None:
    def armed(pos0: float = 1.0, seconds: float = 14.0):
        t0 = time.perf_counter()
        lock = FakeLock(t0, pos0=pos0)
        d = make_director(lock, [FIX.show])
        run(d, lock, t0, seconds)
        return d, lock, t0 + seconds

    # 1. manual release (the operator, or /show/relock)
    d, lock, t1 = armed()
    ok = g.check(d._tc_state == "LOCKED_HARD", "exit 1: armed first")
    if ok:
        d.timecode_release("manual relock")
        run(d, lock, t1, 0.1)
        g.check(d._tc_state == "" and d._tc_show is None,
                "exit 1: manual relock releases the hard lock (state %r)"
                % d._tc_state)
        f = d.snapshot()
        g.check(f.timecode == "" and f.timecode_pos < 0.0,
                "exit 1: the frame goes inert again")
        g.check(f.look_override is None if hasattr(f, "look_override")
                else True, "exit 1: frame has no stale pin")
        g.check(d._forced_look is None and d._forced_palette is None
                and d._mover_override is None and d._laser_override is None
                and d._led_override is None,
                "exit 1: EVERY authored pin was handed back to auto "
                "(look %r, palette %r, movers %r, lasers %r, ceiling %r)"
                % (d._forced_look, d._forced_palette, d._mover_override,
                   d._laser_override, d._led_override))
        g.check(not d._held, "exit 1: no carrier left held (%s)"
                % sorted(d._held))

    # 2. panic
    d, lock, t1 = armed()
    if g.check(d._tc_state == "LOCKED_HARD", "exit 2: armed first"):
        d.panic()
        run(d, lock, t1, 0.1)
        g.check(d._tc_state == "", "exit 2: PANIC releases the hard lock "
                                   "(state %r)" % d._tc_state)

    # 3. song end + grace
    end_grace = float(getattr(cfg, "TIMECODE_END_GRACE_S", 8.0))
    d, lock, t1 = armed(pos0=25.0, seconds=16.0)
    if g.check(d._tc_state == "LOCKED_HARD", "exit 3: armed first (%r, pos "
               "%.1f)" % (d._tc_state, d._tc_position(t1))):
        g.check(d._tc_position(t1) > WAV_S,
                "exit 3: the clock ran past the end of the file and the lock "
                "HELD through the grace (%.2f s)" % d._tc_position(t1))
        run(d, lock, t1, end_grace + 1.5)
        g.check(d._tc_state == "",
                "exit 3: the show ends %.0f s past its own end (state %r)"
                % (end_grace, d._tc_state))

    # 4. total silence
    sil = float(getattr(cfg, "TIMECODE_SILENCE_EXIT_S", 10.0))
    d, lock, t1 = armed()
    if g.check(d._tc_state == "LOCKED_HARD", "exit 4: armed first"):
        run(d, lock, t1, sil - 2.0, silent_from=0.0)
        g.check(d._tc_state == "LOCKED_HARD",
                "exit 4: %.0f s of silence is NOT enough (state %r)"
                % (sil - 2.0, d._tc_state))
        run(d, lock, t1 + sil - 2.0, 3.0, silent_from=0.0)
        g.check(d._tc_state == "",
                "exit 4: silence past %.0f s releases the lock (state %r)"
                % (sil, d._tc_state))

    # and NOT a fifth: a low-confidence, coasting tracker is not an exit
    d, lock, t1 = armed()
    if g.check(d._tc_state == "LOCKED_HARD", "no-fifth-exit: armed first"):
        lock.state, lock.conf, lock.confirm_age = "HOLDING", 0.6, 30.0
        run(d, lock, t1, 4.0)
        g.check(d._tc_state == "LOCKED_HARD",
                "a sticky COAST is not an exit (state %r)" % d._tc_state)


# ══════════════════════════════════════════════════════════════════════
# group 7 — cue timing and the accent's transport leads
# ══════════════════════════════════════════════════════════════════════
def group_7(g: Group) -> None:
    t0 = time.perf_counter()
    lock = FakeLock(t0, pos0=1.0)
    d = make_director(lock, [FIX.show])
    moments: list = []
    flashes: list = []
    at_slam: dict = {}

    def on_tick(i, now, pos, dd):
        if dd._moment and (not moments or moments[-1][0] != dd._moment
                           or abs(moments[-1][1] - dd._moment_t0) > 1e-9):
            moments.append((dd._moment, dd._moment_t0, now))
        while len(flashes) < len(dd._jam_flashes):
            flashes.append(dd._jam_flashes[len(flashes)])
        if dd._drop_count and not at_slam:
            at_slam.update(arc=dd._arc_id, hit=dd._hit_cur,
                           t=dd._last_drop_t, esc=dd._arc_escalation)

    run(d, lock, t0, 32.0, on_tick=on_tick)
    if not g.check(d._tc_state == "LOCKED_HARD",
                   "group 7 needs the hard lock (state %r)" % d._tc_state):
        return

    recs = {r.label: r for r in real_cues(d)}
    want = {"post-lock moment", "OFF-GRID accent", "the slam", "gate",
            "peak look", "strobe rate down"}
    g.check(want <= set(recs), "every post-lock cue fired (missing %s)"
            % sorted(want - set(recs)))
    for r in real_cues(d):
        g.check(abs(r.error_s) <= DT + 1e-6,
                "cue %r fired within +-1 frame of its authored instant "
                "(%+.2f ms)" % (r.label, r.error_s * 1000.0))
        g.check(r.ok, "cue %r was accepted by the machinery (%s)"
                % (r.label, r.detail))

    acc = recs.get("OFF-GRID accent")
    if g.check(acc is not None, "the off-grid accent fired"):
        g.check(abs(acc.t_s - 19.123) < 1e-9,
                "the accent kept its off-grid instant (%.4f)" % acc.t_s)
        g.check(abs(acc.lead_s - max(tc.surface_lead_s(s)
                                     for s in tc.ACCENT_SURFACES)) < 1e-9,
                "the accent is dispatched on the LARGEST lead it needs "
                "(%.3f s)" % acc.lead_s)
        # the mover flash rides the exact instant minus the mover lead
        mlead = tc.surface_lead_s("movers")
        target = acc.wall_t - mlead
        hit = [f for f in flashes if abs(f[0] - target) < 1.5 * DT]
        g.check(hit, "the mover flash was scheduled at the instant minus "
                     "MOVER_BEAT_LEAD_S (%.3f s)" % mlead)
        if hit:
            qt, keys, white = hit[0]
            g.check(abs(qt - target) < 1e-9,
                    "the flash instant is EXACT, not quantized (%+.3f ms)"
                    % ((qt - target) * 1000.0))
            g.check(len(keys) >= 12 and white,
                    "keys=['all'] flashes the whole room, white (%d keys, "
                    "white %s)" % (len(keys), white))
        # ... and the moment rides the non-mover surfaces' lead
        olead = max(tc.surface_lead_s(s) for s in tc.ACCENT_SURFACES
                    if s != "movers")
        m = [x for x in moments if x[0] == "white_pop"]
        g.check(m, "the accent's room moment fired")
        if m:
            g.check(abs(m[0][1] - (acc.wall_t - olead)) < 1e-6,
                    "the moment's t0 is the authored instant minus the "
                    "surfaces' own lead (%+.2f ms)"
                    % ((m[0][1] - (acc.wall_t - olead)) * 1000.0))
            g.check(m[0][1] > m[0][2] - 2 * DT,
                    "the moment is published BEFORE its own t0 — the "
                    "surfaces get the lead, not a late frame")

    slam = recs.get("the slam")
    if g.check(slam is not None, "the authored slam fired"):
        g.check(abs(at_slam.get("t", 0.0) - slam.wall_t) < 1e-9,
                "the drop envelope opens at the AUTHORED instant "
                "(%+.2f ms)" % ((at_slam.get("t", 0.0) - slam.wall_t) * 1000.0))
        g.check(at_slam.get("arc") == "chase",
                "the authored arc rode the existing arc machinery (%r)"
                % at_slam.get("arc"))
        g.check(at_slam.get("hit") == "wall",
                "the authored hit variant beat the variety ring (%r)"
                % at_slam.get("hit"))
        g.check(at_slam.get("esc") == 1,
                "the authored escalation was taken (%r)" % at_slam.get("esc"))
        g.check(d._drop_count == 1, "exactly one drop envelope (got %d)"
                % d._drop_count)

    # the carrier hold: pinged for its dur, then released
    g.check(not d._held or "blackout" not in d._held,
            "the authored carrier was released at the end of its dur (%s)"
            % sorted(d._held))
    g.check(abs(d._strobe_rate - 0.5) < 1e-9,
            "the authored strobe rate is live (%.2f)" % d._strobe_rate)


# ══════════════════════════════════════════════════════════════════════
# group 8 — the missed-cue policy and the bench preview
# ══════════════════════════════════════════════════════════════════════
def group_8(g: Group) -> None:
    # A LATE lock: the show is already at 26 s when the room recognises it.
    t0 = time.perf_counter()
    lock = FakeLock(t0, pos0=22.0)
    d = make_director(lock, [FIX.show])
    run(d, lock, t0, 11.5)
    if not g.check(d._tc_state == "LOCKED_HARD", "group 8 needs the lock"):
        return
    recs = fired(d)
    ra = [r for r in recs if r.reasserted]
    one_shot_before = [r for r in recs
                       if not r.reasserted and r.t_s < 32.0]
    g.check(not one_shot_before,
            "nothing was fired retroactively for the 24 s we missed (%s)"
            % [r.label for r in one_shot_before])
    g.check({r.label for r in ra} == {"intro palette", "movers up",
                                      "lasers in", "ceiling program",
                                      "peak look", "strobe rate down"},
            "exactly the LATEST state cue per dial was re-asserted — 'peak "
            "look' supersedes 'intro look' (%s)" % sorted(r.label for r in ra))
    keys = [r.track + "." + r.action for r in ra]
    g.check(len(keys) == len(set(keys)),
            "no dial was re-asserted twice (%s)" % keys)

    # a state cue re-asserted at the lock still fires again at its own
    # instant later — the re-assert is a scene, not a consumed event
    p = d._tc_player
    g.check(all(r.i not in p._fired for r in ra),
            "a re-asserted cue is not marked fired (it keeps its instant)")

    # the 20 ms nudge cannot re-fire a cue it walks back over
    before = len(real_cues(d))
    d._tc_pos0 -= 0.02                       # a backward micro nudge
    run(d, lock, t0 + 11.5, 0.5)
    after = [r for r in real_cues(d)]
    g.check(len(after) >= before, "the show carried on through the nudge")
    labels = [r.label for r in after]
    g.check(len(labels) == len(set(labels)),
            "a backward nudge re-fired nothing (%s)" % labels)

    # ── the bench preview ────────────────────────────────────────────
    d2 = make_director(None, [FIX.show])
    r = d2.timecode_preview(TITLE, 26.5)
    g.check(r.get("ok"), "preview accepted (%s)" % r.get("error"))
    got = {c["label"] for c in r.get("cues", ())}
    g.check({"intro look", "intro palette", "movers up", "lasers in",
             "ceiling program"} <= got,
            "preview names the whole scene at 26.5 s (%s)" % sorted(got))
    t1 = time.perf_counter()
    d2._tick(audio(t1, 26.5, 1), t1, DT)
    f = d2.snapshot()
    g.check(f.look == "deep" and f.palette == "dusk"
            and f.mover_override == "line_wave",
            "preview put the room in the authored scene (look %r, palette "
            "%r, movers %r)" % (f.look, f.palette, f.mover_override))
    g.check(d2._tc_state == "",
            "preview did NOT arm a lock (state %r)" % d2._tc_state)
    r2 = d2.timecode_preview("no such song", 1.0)
    g.check(not r2.get("ok"), "preview of an unknown song is refused")
    r3 = d2.timecode_preview(TITLE, -5.0)
    g.check(not r3.get("ok"), "preview outside the show is refused")

    # one-shots inside the preview window fire; the rest do not
    r4 = d2.timecode_preview(TITLE, 19.123)
    labels = {c["label"] for c in r4["cues"] if not c["state"]}
    g.check(labels == {"OFF-GRID accent"},
            "preview fires the one-shot AT the instant, alone (%s)" % labels)


# ══════════════════════════════════════════════════════════════════════
# group 9 — the VERIFIED ANNEXES, on the real WAVs
#
# TIMECODE.md §4 wants both shows rendered end to end against the actual
# audio. No show file exists for either song yet (the designers author
# those against this schema), but the half of §4 that does not need one is
# the half everything else rests on: do the annexes' own
# fingerprint_landmarks confirm, at the authored times, from the real
# audio, through the analyzer's AGC? That is measurable today, so it is
# measured here. Skipped — not failed — when music/ is absent, which is
# the normal state of a checkout (music/ is gitignored).
#
# v4 adds THE ROOM. Everything above this line, and every one of the three
# release gates, was measured in the DIGITAL domain: the library file
# against a replay of itself. The rig does not work that way — the songs
# come out of SPEAKERS and go into a MIC. The two blocks at the end of this
# group put a modelled speaker/room/mic chain between the WAV and the
# analyzer and demand the anchors still confirm; and they prove the SHIPPED
# v3 engine does not, on the same audio, so the v4 feature is not being
# certified by a test it could have passed without.
# ══════════════════════════════════════════════════════════════════════
ANNEXES = ("inzo_overthinker_timeline.json", "inzo_angst_timeline.json")


# ── the v3 patch, for the sensitivity proof ───────────────────────────
#
# Five per-window shapes concatenated and unit-normed — SIG v1..v3, spelled
# out here from the SHIPPED `tc.band_shape` so this stays the real old
# feature and not a caricature of it. Its one missing step is the local-mean
# subtraction, which is exactly the thing under test.
def sig_v3_patch(sample):
    parts = []
    for a, b in tc.SIG_WINDOWS:
        v = sample(a, b)
        if v is None:
            return None
        parts.append(tc.band_shape(v))
    out = np.concatenate(parts)
    n = float(np.linalg.norm(out))
    return (out / n).astype(np.float32) if n > 1e-9 else out.astype(np.float32)


# ── the room, as a filter you can read ────────────────────────────────
#
# A moderate, entirely ordinary small-room PA chain, and deliberately NOT
# the worst one measured:
#
#   * a broad TILT, +-4 dB end to end — a bright PA and a dull microphone
#     disagreeing about the top octave;
#   * three ROOM MODES / mic colorations, high-Q peaks and notches to
#     +-5.3 dB in the 110 Hz .. 1.2 kHz range where small rooms ring;
#   * PINK NOISE at 25 dB SNR — a room with people in it.
#
# No reverb: this case exists to isolate the STATIC transfer function plus
# a noise floor, which is the mechanism v4 addresses. (Reverb was measured
# separately and is the mildest of the three — see the room-chain report.)
#
# Minimum-phase biquads, not a zero-phase FFT mask: a real speaker and a
# real room have group delay, and the anchor patch has to survive it.
ROOM_TILT_DB = 8.0                     # peak to peak, so +-4 dB
ROOM_MODES = ((112.0, 5.0, -5.3), (330.0, 4.0, +3.7), (1150.0, 6.0, -3.2))
ROOM_SNR_DB = 25.0


def _peak_sos(f0, q, gain_db, sr):
    """RBJ peaking EQ -> one second-order section."""
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * f0 / sr
    al = np.sin(w0) / (2.0 * q)
    a0 = 1 + al / A
    return np.array([(1 + al * A) / a0, (-2 * np.cos(w0)) / a0,
                     (1 - al * A) / a0, 1.0, (-2 * np.cos(w0)) / a0,
                     (1 - al / A) / a0])


def _shelf_sos(f0, gain_db, sr, kind):
    """RBJ low/high shelf, S = 1."""
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * f0 / sr
    c, s = np.cos(w0), np.sin(w0)
    tw = 2.0 * np.sqrt(A) * (s / 2.0 * np.sqrt(2.0))
    if kind == "low":
        b = [A * ((A + 1) - (A - 1) * c + tw), 2 * A * ((A - 1) - (A + 1) * c),
             A * ((A + 1) - (A - 1) * c - tw)]
        a = [(A + 1) + (A - 1) * c + tw, -2 * ((A - 1) + (A + 1) * c),
             (A + 1) + (A - 1) * c - tw]
    else:
        b = [A * ((A + 1) + (A - 1) * c + tw), -2 * A * ((A - 1) + (A + 1) * c),
             A * ((A + 1) + (A - 1) * c - tw)]
        a = [(A + 1) - (A - 1) * c + tw, 2 * ((A - 1) - (A + 1) * c),
             (A + 1) - (A - 1) * c - tw]
    return np.array([b[0] / a[0], b[1] / a[0], b[2] / a[0], 1.0,
                     a[1] / a[0], a[2] / a[0]])


def _pink(n, sr, seed):
    """1/f noise, unit RMS, deterministic."""
    rng = np.random.default_rng(seed)
    m = 1
    while m < n + 1:
        m <<= 1
    W = np.fft.rfft(rng.standard_normal(m))
    f = np.fft.rfftfreq(m, 1.0 / sr)
    f[0] = f[1] if len(f) > 1 else 1.0
    p = np.fft.irfft(W / np.sqrt(f), n=m)[:n]
    r = float(np.sqrt(np.mean(p ** 2)))
    return (p / r).astype(np.float32) if r > 0 else p.astype(np.float32)


def room_wav(src, dst, *, seed=17):
    """Play `src` through the room and record it to `dst`. Same rate, same
    length, so `tc.band_frames_from_wav` reads it exactly as it reads the
    library file — the ONLY difference between the two sides of the
    comparison below is the room."""
    import scipy.signal as ssig
    import soundfile as sf
    x, sr = sf.read(str(src), dtype="float32", always_2d=True)
    x = x.mean(axis=1).astype(np.float32)
    sos = [_shelf_sos(160.0, -ROOM_TILT_DB / 2.0, sr, "low"),
           _shelf_sos(4000.0, +ROOM_TILT_DB / 2.0, sr, "high")]
    sos += [_peak_sos(f0, q, gdb, sr) for f0, q, gdb in ROOM_MODES]
    y = ssig.sosfilt(np.array(sos), x).astype(np.float32)
    rms = float(np.sqrt(np.mean(y.astype(np.float64) ** 2)))
    if rms > 0:
        y = y + _pink(len(y), sr, seed) * np.float32(
            rms * 10.0 ** (-ROOM_SNR_DB / 20.0))
    p = float(np.max(np.abs(y)))
    if p > 0.99:
        y = (y * np.float32(0.99 / p)).astype(np.float32)
    sf.write(str(dst), y, sr, subtype="FLOAT")
    return sr


def group_9(g: Group) -> None:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    shows_dir = os.path.join(root, "docs", "shows")
    tested = 0
    for name in ANNEXES:
        p = os.path.join(shows_dir, name)
        if not os.path.exists(p):
            continue
        with open(p, "r", encoding="utf-8") as fh:
            tl = json.load(fh)
        wav = os.path.join(root, str(tl.get("source_file", "")).replace("/",
                                                                       os.sep))
        if not os.path.exists(wav):
            continue
        tested += 1
        b = tl["bpm"]
        marks = [m for m in tl["fingerprint_landmarks"]]
        body = {
            "song": tl["song"], "source_file": wav,
            "duration_s": float(tl.get("duration_s") or 0.0),
            "grid": {"bpm": float(b["value"]),
                     "downbeat0_s": float(b["downbeat0_s"]),
                     "beats_per_bar": int(b.get("beats_per_bar", 4)),
                     "constant": True},
            "hard_lock": {"confirm_n": 3, "tol_ms": 60,
                          "anchors": [{"t": float(m["t"]),
                                       "feature_note": str(m.get("note", ""))}
                                      for m in marks]},
            "cues": [{"at": {"t_s": float(m["t"])},
                      "label": "annex landmark %d" % i,
                      "track": "accent", "action": "hit",
                      "params": {"moment": "unison_hit"}}
                     for i, m in enumerate(marks[:3])],
        }
        d = tempfile.mkdtemp(prefix="timecode_annex_")
        try:
            show = tc.load_show(write_show(d, "annex.timecode.json", body),
                                expectations="off")
            frames, fr = tc.band_frames_from_wav(wav)
            show.expectations = tc.build_expectations(show, write=False,
                                                      frames=frames,
                                                      frame_rate=fr)
            exp = show.expectations
            m = tc.AnchorMatcher(show, exp)
            song = os.path.basename(wav)

            # ── the LIVE half, on the live chain's own clock ───────────
            #
            # frame_i(pos) is the analyzer frame the room HAS BY song
            # position `pos`: the newest one whose 4096-sample window has
            # already ENDED (LIVE_LAG_S, derived above from config, not
            # from show.timecode). Three ways to get this line wrong, and
            # this suite has shipped two of them:
            #
            #   int(round(pos * fr))            -- the v1 bug: the OFFLINE
            #     index, the same one the expectations were built with, so
            #     both sides of every check shared one convention by
            #     construction and an 80-90 ms bias was invisible. Put it
            #     back and the wide scan below reports +85 ms and fails.
            #   int(round((pos - LIVE_LAG_S) * fr))  -- v1.1: the right
            #     frame to within half a hop, which is not good enough.
            #     round() serves the frame NEAREST pos, and half the time
            #     that frame's window has not finished yet — the ring gets
            #     up to 5.8 ms of the future, and every skew this group
            #     measures reads that much early. It is why the published
            #     feed below had to be checked against floor(), not round().
            #   floor(...)                      -- what the analyzer does.
            def frame_i(pos: float) -> int:
                return max(0, min(frames.shape[0] - 1,
                                  int(np.floor((pos - LIVE_LAG_S) * fr))))

            # What the room is HANDED is not `frames`. `frames` is the
            # analyzer's raw band magnitudes, which is what the expectation
            # is measured from; `fft_bands` is those magnitudes after the
            # AGC envelope and a uint8 truncation
            # (show.timecode.analyzer_published_bands — verified bit-for-bit
            # against a real AudioAnalyzer sweep of both these WAVs). Until
            # v1.2 every live feed in this group was synthesised from
            # `frames` by re-gaining each row to its own peak, which is not
            # the room and is not even a fair caricature of it: a per-frame
            # peak normalisation is an infinitely fast AGC, and it flattens
            # exactly the level step across an attack that the real AGC's
            # 1.4 s envelope preserves. So the group could not see the gate2
            # residual, and did not: Angst's 105.769 one-bar kill peaks
            # +20 ms on the published stream and +0 ms on a re-gained raw
            # copy, and that +20 ms walked the hard lock through 43
            # late-song cues under a green suite.
            #
            # Both feeds below are therefore the PUBLISH path. They differ
            # only in what the front-of-house fader is doing.
            #
            #   `published`  — the room at a steady level.
            #   `published_g`— the same room with the fader wandering +-6 dB
            #                  on a 25 s cycle. LEVEL INVARIANCE, measured
            #                  where it actually has to hold: the gain goes
            #                  in BEFORE the AGC (a louder room is louder
            #                  bands), the AGC divides its own rolling max
            #                  back out, and only 8% of the published rows
            #                  survive bit-identical — so if the patch were
            #                  not a pure shape, this feed would say so.
            published = tc.analyzer_published_bands(frames)
            _t = np.arange(frames.shape[0], dtype=np.float64) / fr
            _fader = np.power(10.0, (6.0 * np.sin(2.0 * np.pi * _t / 25.0))
                              / 20.0).astype(np.float32)
            published_g = tc.analyzer_published_bands(frames * _fader[:, None])

            g.check(abs(tc.LIVE_FRAME_LAG_S - LIVE_LAG_S) < 1e-9,
                    "%s: the engine's LIVE_FRAME_LAG_S (%.1f ms) is the "
                    "analyzer's own FFT_CHUNK/SAMPLE_RATE (%.1f ms)"
                    % (song, tc.LIVE_FRAME_LAG_S * 1000.0,
                       LIVE_LAG_S * 1000.0))
            g.check(published.shape == frames.shape
                    and published.dtype == np.uint8
                    and int(published.max()) <= 255,
                    "%s: the published-band model is one uint8 row per "
                    "analyzer frame (%s %s)"
                    % (song, published.shape, published.dtype))
            _same = float((np.abs(published.astype(np.int16)
                                  - published_g.astype(np.int16)).max(axis=1)
                           == 0).mean())
            g.check(_same < 0.5,
                    "%s: the +-6 dB fader really does perturb the published "
                    "stream (only %.0f%% of rows survive bit-identical) — a "
                    "level-invariance feed that changed nothing would prove "
                    "nothing" % (song, 100.0 * _same))

            weak = float(getattr(cfg, "TIMECODE_ANCHOR_WEAK_RIVAL", 0.97))
            min_slope = tc.cal_min_slope()
            # THE BAR: one Director frame (10 ms) — the same "+-1 frame of
            # its authored instant" the gate holds every fired cue to. The
            # old bar here was two ANALYZER frames (23.2 ms), and a +20 ms
            # skew walked under it while the full render failed.
            SKEW_BAR = 0.010
            caught_uncalibrated = []
            fader_d = []
            for ai, a in enumerate(show.anchors):
                lo = max(0.0, a.t - 7.0)
                ring = tc.LiveBands(seconds=20.0, rate_hz=100.0)
                gring = tc.LiveBands(seconds=20.0, rate_hz=100.0)
                n = int(min(15.0, show.duration_s - lo) * 100.0)
                base = 5000.0
                # 100 Hz pushes over an 86 Hz producer, deduped by the
                # ANALYZER's frame counter — the Director's own feed, not a
                # resampled copy of the offline matrix.
                for i in range(n):
                    j = frame_i(lo + i * 0.01)
                    ring.push(base + i * 0.01, published[j], j)
                    gring.push(base + i * 0.01, published_g[j], j)
                wall_true = base + (a.t - lo)
                cal = float(exp.skew[ai])

                # ── (1) THE MEASUREMENT: WHEN and WHAT, in one scan ───────
                #
                # Scan far outside the confirm window and demand the
                # alignment peak sit on the instant the sidecar says this
                # anchor's evidence will peak — the authored instant plus
                # its measured calibration.
                #
                # This one check carries both timestamp bugs. Put the v1
                # OFFLINE index back in frame_i and the peak moves to
                # +80..+95 ms: outside +-tol_ms, which is why anchors used
                # to confirm at the scan edge, drag the position ~80 ms late
                # and, through a real mic chain, never confirm at all. Zero
                # the v3 calibration and Angst's 105.769 moves to +20 ms and
                # 113.500 to +11 ms: inside the confirm window, sloped
                # enough to clear the move threshold, and therefore a nudge
                # the room wears for the rest of the song.
                #
                # An anchor that cannot resolve 10 ms in the first place is
                # exempt from the peak POSITION, and that is not a loophole:
                # its argmax is the top of a plateau and means nothing
                # (Overthinker's t=5.335 pad wanders to +50 ms across a
                # curve flat to 0.0023). It is the same `cal_min_slope()`
                # bar build_expectations used to refuse to calibrate it, and
                # confirm()'s own move threshold refuses to act on it. Such
                # an anchor is still held to (2) below, with no exemption.
                pd = np.arange(-0.25, 0.25 + 1e-9, 0.005)
                ps = np.array([tc.sig_score(exp.sig[ai], ring.signature_at(
                    wall_true + cal + float(x))) for x in pd])
                ptop = float(ps.max())
                win = pd[ps >= ptop - 1e-9]
                ppk = float(0.5 * (float(win.min()) + float(win.max())))
                pslope = ptop - float(ps[int(np.argmin(np.abs(pd)))])
                # An anchor whose measured skew was REFUSED as over-cap is
                # exempt from the peak POSITION — the engine deliberately
                # did not move its search, and says so loudly through the
                # validator, because calibrating a 50 ms disagreement away
                # would hide a mis-authored anchor behind a plausible
                # constant (v1.2). It is NOT exempt from being measured
                # correctly: the peak this scan finds has to be the peak
                # `measure_skew` recorded and refused, or the refusal is
                # about a different number than the one the room produces.
                # (Under v3 this anchor hid behind the flatness exemption
                # by luck; v4's steeper curve makes the contract explicit.)
                raw = float(exp.skew_raw[ai])
                refused = abs(raw) > tc.CAL_MAX_S and abs(cal) == 0.0
                if refused:
                    g.check(abs(ppk - raw) <= 0.020,
                            "%s anchor %d (%.3f s): its %+.0f ms skew is past "
                            "the %.0f ms cap and REFUSED, and the live-PUBLISH "
                            "peak agrees with the refused measurement "
                            "(%+.1f ms, slope %.4f)"
                            % (song, ai, a.t, raw * 1000.0,
                               tc.CAL_MAX_S * 1000.0, ppk * 1000.0, pslope))
                else:
                    g.check(pslope < min_slope or abs(ppk) <= SKEW_BAR,
                            "%s anchor %d (%.3f s): live-PUBLISH evidence "
                            "peaks on the calibrated instant (%+.1f ms off "
                            "it, slope %.4f, sidecar cal %+.1f ms; bar "
                            "%.0f ms)"
                            % (song, ai, a.t, ppk * 1000.0, pslope,
                               cal * 1000.0, SKEW_BAR * 1000.0))

                # ── (2) THE OPERATION: what the ENGINE does with it ───────
                #
                # At a position that is exactly right, on the feed the room
                # actually produces. Any answer but "nothing" is a nudge the
                # hard lock keeps: 43 of Angst's 92 live cues wore +20.0 ms
                # of one. There is no exemption from this check.
                r = m.confirm(ai, ring, wall_true)
                g.check(r.outcome == tc.CONFIRM
                        and abs(r.offset_s) <= SKEW_BAR,
                        "%s anchor %d (%.3f s): on the live PUBLISH feed the "
                        "engine does NOT move a correct position (%s, "
                        "%+.1f ms, score %.3f; bar %.0f ms)"
                        % (song, ai, a.t, r.outcome, r.offset_s * 1000.0,
                           r.score, SKEW_BAR * 1000.0))

                # ── (3) LEVEL INVARIANCE, through the real AGC ────────────
                #
                # Same anchor, same instant, front-of-house fader wandering
                # +-6 dB underneath. The patch is a SHAPE, so the answer has
                # to be the same answer — not merely a confirm, the SAME
                # offset and the same score.
                #
                # FADER_BAR is 0.04 and not 0.02, and the reason is the
                # uint8 truncation, not the feature. The ALGEBRA is proved
                # exactly, with no tolerance at all, in the EQ-invariance
                # block below: a gain is a constant in dB and mean-removal
                # deletes constants. What the fader actually perturbs is the
                # analyzer's 0-255 quantisation UNDERNEATH that gain, and at
                # the two anchors that need the extra room — Angst's
                # near-silent 113.500 and Overthinker's lowpassed 250.000
                # tail — the bands carrying the shape sit at one or two LSB,
                # where one count IS several dB. v4's patch is a DIFFERENCE
                # of windows, so it sees that quantisation noise at full
                # size where v3's absolute shape buried it. The median
                # across the annex is asserted separately and holds at 0.005
                # — if the feature stopped being level-invariant in general,
                # that is what would move, and 0.04 would not hide it.
                FADER_BAR = 0.04
                gr = m.confirm(ai, gring, wall_true)
                fader_d.append(abs(gr.score - r.score))
                g.check(gr.outcome == tc.CONFIRM
                        and abs(gr.offset_s) <= SKEW_BAR
                        and abs(gr.score - r.score) <= FADER_BAR,
                        "%s anchor %d (%.3f s): a +-6 dB fader move changes "
                        "nothing (%s, %+.1f ms vs %+.1f, score %.3f vs %.3f)"
                        % (song, ai, a.t, gr.outcome, gr.offset_s * 1000.0,
                           r.offset_s * 1000.0, gr.score, r.score))

                # ... and (1) and (2) are only worth their runtime if this
                # audio can still trip them. Re-run the same confirm through
                # a matcher whose calibration has been zeroed — the v2
                # engine, exactly — and remember whether it moved.
                if abs(cal) > 0.0:
                    flat_exp = tc.AnchorExpectations(
                        t=exp.t, sig=exp.sig, rival=exp.rival,
                        skew=np.zeros(len(exp)), skew_raw=exp.skew_raw,
                        skew_slope=exp.skew_slope)
                    ur = tc.AnchorMatcher(show, flat_exp).confirm(
                        ai, ring, wall_true)
                    if abs(ur.offset_s) > SKEW_BAR:
                        caught_uncalibrated.append(
                            "%s@%.3f %+.0f ms" % (song, a.t,
                                                  ur.offset_s * 1000.0))
                if float(exp.rival[ai]) > weak:
                    g.check(not m.reseed(ai, ring, wall_true + 2.5).reseed,
                            "%s anchor %d is AMBIGUOUS in its own source "
                            "(rival %.3f) and correctly REFUSES to re-seed"
                            % (song, ai, float(exp.rival[ai])))
                    continue
                if wall_true + 2.5 + tc.SIG_POST_S <= base + n * 0.01 - 3.5:
                    r2 = m.reseed(ai, ring, wall_true + 2.5)
                    g.check(r2.reseed and abs(r2.offset_s + 2.5) < 0.08,
                            "%s anchor %d re-seeds a 2.5 s error to %+.3f s "
                            "(score %.3f)"
                            % (song, ai, r2.offset_s, r2.score))
            # THE SENSITIVITY PROOF. Every calibrated anchor in this annex
            # was just re-run through a matcher with the calibration taken
            # back out. At least one of them has to have moved the position
            # further than the bar — otherwise the two feed-B checks above
            # are passing on audio that could not have failed them, and a
            # green group 9 would mean nothing again. (Angst carries this:
            # 105.769 moves +20 ms uncalibrated. Overthinker has no
            # attack-sensitive anchor, so it is exempt by having no
            # calibration to remove.)
            n_cal = int(np.count_nonzero(exp.skew))
            g.check(n_cal == 0 or caught_uncalibrated,
                    "%s: with the calibration removed the live-PUBLISH check "
                    "FAILS on %d calibrated anchor(s) — the guard has teeth "
                    "on this audio (%s)"
                    % (song, n_cal, ", ".join(caught_uncalibrated) or "NONE"))
            if n_cal:
                print("        %s: %d anchor(s) calibrated, %d trip the "
                      "guard when it is removed (%s)"
                      % (song, n_cal, len(caught_uncalibrated),
                         ", ".join(caught_uncalibrated)))
            g.check(float(np.median(fader_d)) <= 0.005,
                    "%s: the +-6 dB fader is invisible to the TYPICAL anchor "
                    "(median score change %.4f over %d anchors, worst %.4f) "
                    "— the wider per-anchor bar covers uint8 truncation at "
                    "one or two LSB, not a feature that leaks level"
                    % (song, float(np.median(fader_d)), len(fader_d),
                       max(fader_d)))

            # ══════════════════════════════════════════════════════════
            # (4) EQ INVARIANCE — the v4 claim, proved as ALGEBRA
            #
            # A speaker + a room + a microphone apply a static per-BAND
            # gain. In dB that is one offset vector added to every window of
            # the patch. v4 subtracts the mean of its own five windows, so
            # the offset is in the subtrahend by construction and cancels
            # EXACTLY — not approximately, not on average.
            #
            # Proved on band vectors taken from THIS annex's own audio (so
            # the shapes are real music, not a fixture) with their dynamic
            # range compressed to 30 dB first. That compression is the
            # honest part of the statement: the only thing that breaks the
            # cancellation is `SIG_FLOOR_DB`, which clips a band more than
            # 48 dB under the window peak, and a +-6 dB EQ can push a band
            # across that line. Keep every band inside 30 dB and a +-6 dB
            # move cannot reach the floor, and the residual is float noise.
            #
            # The same vectors through the v3 patch are the control: it has
            # every step v4 has except the local mean, and it moves by 2000x
            # more. That number is the whole reason this session happened.
            # ══════════════════════════════════════════════════════════
            rng = np.random.default_rng(4)
            G = np.power(10.0, rng.uniform(-6.0, 6.0, tc.NBANDS) / 20.0)
            worst4, worst3 = 0.0, 0.0
            for a in show.anchors:
                smp = tc._frames_sampler(frames, fr, a.t)
                rows = []
                for w0, w1 in tc.SIG_WINDOWS:
                    v = np.asarray(smp(w0, w1), dtype=np.float64)
                    rows.append(np.maximum(v, v.max() * 10.0 ** (-30.0 / 20.0)))

                def feed(rs):
                    it = iter(rs)
                    return lambda w0, w1: next(it)

                eq = [v * G for v in rows]
                worst4 = max(worst4, 1.0 - tc.sig_score(
                    tc.signature(feed(rows)), tc.signature(feed(eq))))
                worst3 = max(worst3, 1.0 - tc.sig_score(
                    sig_v3_patch(feed(rows)), sig_v3_patch(feed(eq))))
            g.check(worst4 < 1e-6,
                    "%s: a static +-6 dB per-band room EQ is EXACTLY "
                    "invisible to the v4 patch (worst 1-cos %.2e over %d "
                    "anchors)" % (song, worst4, len(show.anchors)))
            g.check(worst3 > 100.0 * max(worst4, 1e-9) and worst3 > 0.01,
                    "%s: ... and it is NOT invisible to the v3 patch "
                    "(worst 1-cos %.4f) — the invariance is the local mean, "
                    "not the audio" % (song, worst3))

            # ══════════════════════════════════════════════════════════
            # (5) THE ROOM — the whole chain, end to end, through the
            #     REAL matcher and the REAL sidecar bars
            #
            # The WAV is played through the room (tilt + modes + 25 dB SNR
            # pink noise, no reverb) and recorded to a temp file, which is
            # then read by the SAME `band_frames_from_wav` the clean side
            # uses and pushed through the SAME publish path. The stored
            # patches are the ones on disk, measured from the CLEAN library
            # file — which is what a sidecar IS, and why this is the real
            # question and not a self-comparison.
            #
            # Every anchor must CONFIRM at a position that is exactly right.
            # And the shipped v3 engine — its own patches, its own rivals,
            # its own bars, constructed here so there is nothing to argue
            # about — must MISS at least one, or this case is not a test of
            # the invariance at all.
            # ══════════════════════════════════════════════════════════
            rd = tempfile.mkdtemp(prefix="timecode_room_")
            try:
                rwav = os.path.join(rd, "room.wav")
                room_wav(wav, rwav)
                rframes, rfr = tc.band_frames_from_wav(rwav)
                rpub = tc.analyzer_published_bands(rframes)

                def room_frame_i(pos):
                    return max(0, min(rframes.shape[0] - 1,
                                      int(np.floor((pos - LIVE_LAG_S) * rfr))))

                # the v3 engine, built the way v3 built it: v3 patches, v3
                # rivals, v3 bars. `tc.signature` is the one thing that
                # changed between the engines, so it is the one thing
                # swapped — `build_expectations`, `LiveBands.signature_at`
                # and `AnchorMatcher._scan` all reach it through the module
                # global, so this really does run the old feature through
                # the current machinery.
                _real_sig = tc.signature
                try:
                    tc.signature = sig_v3_patch
                    exp3 = tc.build_expectations(show, write=False,
                                                 frames=frames, frame_rate=fr)
                finally:
                    tc.signature = _real_sig
                m3 = tc.AnchorMatcher(show, exp3, confirm_min=0.86,
                                      confirm_max=0.97, confirm_margin=0.02)

                miss4, miss3, roff = [], [], []
                for ai, a in enumerate(show.anchors):
                    lo = max(0.0, a.t - 7.0)
                    nn = int(min(15.0, show.duration_s - lo) * 100.0)
                    rring = tc.LiveBands(seconds=20.0, rate_hz=100.0)
                    for i in range(nn):
                        j = room_frame_i(lo + i * 0.01)
                        rring.push(5000.0 + i * 0.01, rpub[j], j)
                    wt = 5000.0 + (a.t - lo)
                    rr = m.confirm(ai, rring, wt)
                    roff.append(abs(rr.offset_s))
                    if rr.outcome != tc.CONFIRM:
                        miss4.append("a%d(%.3f) %s %.3f<%.3f"
                                     % (ai, a.t, rr.outcome, rr.score,
                                        m.floor_for(ai)))
                    _real_sig = tc.signature
                    try:
                        tc.signature = sig_v3_patch
                        r3 = m3.confirm(ai, rring, wt)
                    finally:
                        tc.signature = _real_sig
                    if r3.outcome != tc.CONFIRM:
                        miss3.append("a%d(%.3f) %.3f<%.3f"
                                     % (ai, a.t, r3.score, m3.floor_for(ai)))
                g.check(not miss4,
                        "%s: through the ROOM (+-4 dB tilt, 3 modes to "
                        "+-5.3 dB, 25 dB SNR pink noise) every anchor still "
                        "CONFIRMS a correct position (%s)"
                        % (song, "; ".join(miss4) or "all %d"
                           % len(show.anchors)))
                # ... and does not move it. The MEDIAN is the assertion,
                # not the worst: a room is a noise process, so a couple of
                # anchors will find their peak a frame or four off, and the
                # Director already caps any single nudge at
                # TIMECODE_NUDGE_MAX_MS (director.py:4896). What must not
                # happen is a BIAS — every anchor pulling the same way,
                # which is what the two timestamp bugs did and what a
                # systematic feature error would do.
                g.check(float(np.median(roff)) <= 0.010,
                        "%s: ... and does not systematically move it "
                        "(median |offset| %.0f ms, worst %.0f ms, over %d "
                        "anchors; Director nudge cap %.0f ms)"
                        % (song, float(np.median(roff)) * 1000.0,
                           max(roff) * 1000.0, len(roff),
                           float(getattr(cfg, "TIMECODE_NUDGE_MAX_MS", 20.0))))
                g.check(miss3,
                        "%s: ... and the v3 engine does NOT — it misses %d "
                        "anchor(s) on this exact audio, so the room case has "
                        "teeth (%s)"
                        % (song, len(miss3), "; ".join(miss3) or "NONE"))
                print("        %s room chain: v4 %d/%d confirm, v3 %d/%d "
                      "(v3 misses %s)"
                      % (song, len(show.anchors) - len(miss4),
                         len(show.anchors), len(show.anchors) - len(miss3),
                         len(show.anchors), "; ".join(miss3) or "none"))
            finally:
                shutil.rmtree(rd, ignore_errors=True)

            # the cross-check the designers will lean on
            _, warns = tc.validate_file(show.path, timeline=tl)
            bad = [w for w in warns if "does not match" in w
                   or "not one of the timeline" in w]
            g.check(not bad,
                    "%s: a show file authored ON the annex cross-checks "
                    "clean (%s)" % (song, bad))
        finally:
            shutil.rmtree(d, ignore_errors=True)
    if not tested:
        print("        (skipped: music/ not present in this checkout)")
    g.check(True, "annexes available: %d" % tested)


# ══════════════════════════════════════════════════════════════════════
# group 10 — v1.1 look semantics (TIMECODE.md §1 `auto`, §3 slam overlay)
#
# Gate blocker 2: both authored shows pinned a look and never released it,
# and _update_look short-circuited on _forced_look — so on the real WAVs
# every authored ceremony.drop rendered as the BUILD (mover=build_rise,
# led=charge, laser=build_spin) and drop_slam / drop_burst / shockwave
# never appeared in a four-minute render. Two things fix it and both are
# contract, so both are audited here: `auto` releases a pin, and while a
# drop envelope is live under a HARD LOCK the structural promotion
# overlays the pin and hands it back at the tail.
# ══════════════════════════════════════════════════════════════════════
def group_10(g: Group) -> None:
    # ── (a) `auto` releases the pin, on look AND palette ──────────────
    body = show_dict(FIX.wav, cues=[
        ({"bar": 1, "beat16": 0}, "pin the scene", "look", "look",
         {"name": "deep"}, 0),
        ({"bar": 1, "beat16": 4}, "pin the colour", "look", "palette",
         {"name": "dusk"}, 0),
        ({"bar": 2, "beat16": 0}, "hand the look back", "look", "look",
         {"name": "auto"}, 0),
        ({"bar": 2, "beat16": 4}, "hand the colour back", "look", "palette",
         {"name": "auto"}, 0),
    ])
    show = tc.load_show(write_show(FIX.dir, "auto.timecode.json", body),
                        expectations="off")
    d = make_director()
    now = time.perf_counter()
    seen = []
    for c in show.cues:
        ok, why = d.timecode_dispatch(c, wall_t=now, now=now, pos=c.t_s)
        seen.append((c.label, ok, why, d._forced_look, d._forced_palette))
    g.check(all(row[1] for row in seen),
            "every look/palette cue was accepted (%s)"
            % [(r[0], r[2]) for r in seen if not r[1]])
    g.check(seen[0][3] == "deep" and seen[1][4] == "dusk",
            "a named look/palette cue PINS (%r/%r)" % (seen[1][3], seen[1][4]))
    g.check(seen[2][3] is None,
            "`look: auto` RELEASES the look pin (%r)" % (seen[2][3],))
    g.check(seen[3][4] is None,
            "`palette: auto` RELEASES the palette pin (%r)" % (seen[3][4],))
    bad = tc.Cue(i=99, t_s=0.0, label="nonsense", track="look", action="look",
                 params={"name": "no_such_look"})
    ok, why = d.timecode_dispatch(bad, wall_t=now, now=now, pos=0.0)
    g.check(not ok and "unknown look" in why,
            "an unknown look name is still refused, not silently released "
            "(%s / %r)" % (ok, why))

    # ── (b) the slam OVERLAYS a pinned look, then hands it back ───────
    # FIX.show pins `deep` at 2.0 s and fires ceremony.drop at 22.0 s. The
    # room must reach `impact` on that slam even though the pin is held.
    t0 = time.perf_counter()
    lock = FakeLock(t0, pos0=1.0)
    dd = make_director(lock, [FIX.show])
    rows = run(dd, lock, t0, 26.0)
    trace = []
    for _now, pos, f in rows:
        if not trace or trace[-1][1] != f.look:
            trace.append((round(pos, 2), f.look, f.drop_phase))
    if not g.check(dd._tc_state == "LOCKED_HARD",
                   "hard lock armed before the overlay check (state %r)"
                   % dd._tc_state):
        return
    slam = [x for x in trace if x[1] == "impact"]
    g.check(slam and 21.5 <= slam[0][0] <= 24.0,
            "the authored slam reaches `impact` THROUGH the pinned look "
            "(%s)" % (trace,))
    g.check(bool(slam) and any(x[1] == "deep" for x in trace
                               if x[0] > slam[0][0]),
            "... and the authored pin is handed back after the slam (%s)"
            % (trace,))
    g.check(dd._forced_look == "deep",
            "the overlay never touched the PIN itself — it is still %r"
            % dd._forced_look)

    # ── (c) unreachable without a hard lock (the byte-identity gate) ──
    d3 = make_director()
    d3.force_look("deep")
    d3._cur_drop_phase = "hit"
    g.check(d3._tc_slam_overlay("impact") is False,
            "with no timecode lock the promotion NEVER overlays a pin — "
            "which is what keeps a non-timecoded session byte-identical")
    d3._tc_state = "LOCKED_HARD"
    g.check(d3._tc_slam_overlay("impact") is True,
            "under a hard lock, hit/burst promotes to impact over the pin")
    g.check(d3._tc_slam_overlay("groove") is False,
            "only the DROP promotion overlays: a steady want does not")
    d3._cur_drop_phase = "sustain"
    g.check(d3._tc_slam_overlay("peak") is True,
            "a sustained drop promotes to peak over the pin")
    d3._cur_drop_phase = "tail"
    g.check(d3._tc_slam_overlay("afterglow") is False,
            "the tail hands the pin back — the author owns the aftermath")
    d3._cur_drop_phase = "none"
    g.check(d3._tc_slam_overlay("peak") is False,
            "outside the envelope the pin is the scene, full stop")


# ══════════════════════════════════════════════════════════════════════
# group 11 — v1.3 IDENTITY, on this disk's real strings
#
# THE GAP THIS GROUP CLOSES. Groups 1-10 all hand the Director a title
# they made up — TITLE = "TIMECODE Test Song", or the annex's own `song`
# field — matched against a show file built from that same string. Every
# one of them is therefore a tautology on the identity question, and all
# three release gates inherited it. The live rig does not do that: it
# publishes the songbrain artifact's DISPLAY NAME when a song has been
# studied (soundserver._artifacts_for), and Overthinker's artifact is
# named "auto INZO - Overthinker" while its show file is authored "INZO -
# Overthinker". _norm_name gives 'autoinzooverthinker' vs
# 'inzooverthinker', matches() said no on every tick, and the hard lock
# was structurally unreachable for the one song the rig knows best.
#
# So this group makes up NOTHING. It reads:
#   * the real registry (docs/shows/*.timecode.json),
#   * the real fingerprint index (songbrain/db.npz) for row, file and key,
#   * the real artifact (training_data/session_*/songbrain.json) for the
#     name the server will actually publish,
# and drives the REAL SongLockThread._publish to build the view, so the
# string under test is produced by the same code that produces it live.
# Nothing here can drift from the server without this group saying so.
# ══════════════════════════════════════════════════════════════════════
def group_11(g: Group) -> None:
    import threading
    from pathlib import Path

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # The v1.3 identity surface, probed rather than called, so a pre-fix
    # engine FAILS THE ASSERTION IT IS ABOUT — "the Director did not enter
    # REFINING on the live view" — instead of dying with an AttributeError
    # three lines in and telling a reader nothing about the room.
    def api(name: str) -> bool:
        return g.check(hasattr(tc, name),
                       "show.timecode publishes %s() — the v1.3 identity "
                       "contract" % name)

    api("resolve_song_keys")
    have_resolve = api("resolve_show")

    # ── (a) the REAL registry, with the REAL sidecars ─────────────────
    shows, errors = tc.load_registry(expectations="cache")
    if not g.check(not errors, "the real registry loads clean (%s)" % errors):
        return
    by_song = {s.song: s for s in shows}
    if not g.check({"INZO - Angst", "INZO - Overthinker"} <= set(by_song),
                   "both authored shows are registered (%s)"
                   % sorted(by_song)):
        return

    # ── (b) song_key resolved from the real db.npz, by FILE ───────────
    #
    # The DB path is read from songbrain, NOT from show.timecode: the
    # same doctrine as LIVE_LAG_S above — a test that asks the module
    # under test where the truth lives cannot catch it pointing at the
    # wrong place.
    try:
        from songbrain import paths as _sb
        db_path = Path(str(_sb.FP_DB_PATH))
    except Exception as e:      # noqa: BLE001
        g.check(False, "songbrain.paths must resolve the index (%s)" % e)
        return
    if not g.check(db_path.exists(),
                   "the fingerprint index exists at %s — identity is "
                   "resolved against it" % db_path):
        return
    g.check(not hasattr(tc, "fp_db_path")
            or Path(tc.fp_db_path()) == db_path,
            "the engine resolves identity against THAT index, not another "
            "one (%s)" % (getattr(tc, "fp_db_path", lambda: "-")(),))
    with np.load(str(db_path), allow_pickle=False) as z:
        db_files = [str(x) for x in z["files"]]
        db_keys = [str(x) for x in z["song_keys"]]
    want_key = {}
    for s in shows:
        base = os.path.basename(str(s.source_file).replace("\\", "/")).lower()
        hits = {k for f, k in zip(db_files, db_keys)
                if os.path.basename(f.replace("\\", "/")).lower() == base}
        want_key[s.song] = next(iter(hits)) if len(hits) == 1 else ""
    for s in shows:
        g.check(bool(want_key[s.song]),
                "%s: %s is indexed exactly once in db.npz (identity has "
                "something to resolve to)"
                % (s.song, os.path.basename(s.source_file)))
        g.check(getattr(s, "resolved_key", "") == want_key[s.song],
                "%s: registry load resolved song_key %r from the DB, not %r"
                % (s.song, want_key[s.song],
                   getattr(s, "resolved_key", "<no such field>")))
        g.check(getattr(s, "key", "") == want_key[s.song]
                and getattr(s, "key_source", "") == "db",
                "%s: the effective key is the resolved one (%r/%r)"
                % (s.song, getattr(s, "key", "<none>"),
                   getattr(s, "key_source", "<none>")))
        g.check(not s.song_key,
                "%s: the show file authors NO song_key — so the pre-fix "
                "code had nothing but the title, which is the bug"
                % s.song)
    ang = by_song["INZO - Angst"]
    over = by_song["INZO - Overthinker"]
    ang_key = want_key["INZO - Angst"]
    over_key = want_key["INZO - Overthinker"]
    g.check(ang_key and over_key and ang_key != over_key,
            "the two shows resolve to DIFFERENT content keys (%s / %s)"
            % (ang_key, over_key))

    # ── (c) the REAL artifact name the server will publish ────────────
    art = os.path.join(root, "training_data",
                       "session_20260611_024652_auto-inzo-overthinker",
                       "songbrain.json")
    if not g.check(os.path.exists(art),
                   "Overthinker's songbrain artifact is on disk (%s)" % art):
        return
    with open(art, "r", encoding="utf-8") as fh:
        art_name = str(json.load(fh).get("name") or "")
    stem = Path(over.source_file).stem
    g.check(art_name and tc._norm_name(art_name) != tc._norm_name(stem),
            "the artifact's display name (%r) really does differ from the "
            "WAV stem (%r) — if these ever become equal this group has "
            "stopped reproducing the live bug and must be re-pointed"
            % (art_name, stem))

    # THE PRE-FIX RULE, spelled out and asserted to FAIL. This is the
    # check that makes the rest of the group meaningful: it proves the
    # title under test is one the v1 exact-membership rule rejects.
    v1_rule = tc._norm_name(art_name) in (tc._norm_name(over.song),
                                          tc._norm_name(stem))
    g.check(not v1_rule,
            "the v1 EXACT-name rule rejects %r — the regression this group "
            "guards is still reproducible" % art_name)

    # ── (d) the view, built by the REAL server code ───────────────────
    #
    # object.__new__ + the three fields _artifacts_for/_publish read: no
    # audio tap, no thread, no sockets — but the title override and the
    # SongLockView construction are the shipped ones, byte for byte.
    try:
        import soundserver as ss
        from songbrain import paths as sb_paths
        from songbrain.match import DB
    except Exception as e:      # noqa: BLE001
        g.check(False, "the live server chain must be importable for this "
                       "group to mean anything (%s)" % e)
        return

    slt = object.__new__(ss.SongLockThread)
    slt._lock = threading.Lock()
    slt._sl = None                       # last_good falls back to -1e9
    slt._db = DB(str(db_path))
    slt._sessions_by_key, slt._sessions_by_path = {}, {}
    for sess in sb_paths.iter_sessions():
        sb = sess.songbrain()
        if sb and sb.get("song_key"):
            slt._sessions_by_key[str(sb["song_key"])] = sess
        if sess.source_file:
            slt._sessions_by_path[sb_paths.norm(sess.source_file)] = sess
    slt._cur_sid, slt._cur_artifacts = None, (None, None, "")

    def live_view(sid: int, pos: float = 90.0, conf: float = 1.0,
                  state: str = "LOCKED"):
        slt._cur_sid = None               # force the artifact resolve
        slt._publish({"sid": int(sid), "state": state, "conf": conf,
                      "pos": pos, "scale": 1.0}, time.perf_counter())
        with slt._lock:
            return slt._view

    row = {os.path.basename(f.replace("\\", "/")).lower(): i
           for i, f in enumerate(db_files)}
    sid_over = row.get(os.path.basename(over.source_file).lower(), -1)
    sid_ang = row.get(os.path.basename(ang.source_file).lower(), -1)
    if not g.check(sid_over >= 0 and sid_ang >= 0,
                   "both WAVs have a db row (%d / %d)" % (sid_over, sid_ang)):
        return

    v_over = live_view(sid_over)
    v_ang = live_view(sid_ang)
    g.check(v_over.title == art_name,
            "the server publishes the ARTIFACT name for Overthinker "
            "(%r), not the stem" % v_over.title)
    g.check(v_over.song_id == over_key,
            "... and song_id IS the DB content key the show resolves to "
            "(%r/%r)" % (v_over.song_id, over_key))
    g.check(v_ang.title == Path(ang.source_file).stem,
            "Angst has no artifact, so the server publishes the WAV STEM "
            "(%r)" % v_ang.title)
    g.check(v_ang.song_id == ang_key,
            "... and its song_id is Angst's DB key (%r/%r)"
            % (v_ang.song_id, ang_key))

    # ── (e) _tc_maybe_enter ENTERS REFINING on those exact views ──────
    #
    # THE CHECK THE LIVE TEST WOULD HAVE FAILED. Same Director, same
    # registry, same SongLockView object the server hands it. Before v1.3
    # the Overthinker row of this loop reports state '' — REFINING never
    # entered, so LOCKED_HARD was unreachable and not one authored cue
    # could ever fire.
    for name, view, show, key in (
            ("Overthinker (artifact title)", v_over, over, over_key),
            ("Angst (stem title)", v_ang, ang, ang_key)):
        if not g.check(show.expectations is not None,
                       "%s: the anchor sidecar is fresh (a stale one would "
                       "block the arm for an unrelated reason — run "
                       "`python -m show.timecode precompute`)" % name):
            continue
        d = make_director(shows=shows)
        d._tc_maybe_enter(view, time.perf_counter())
        g.check(d._tc_state == "REFINING",
                "%s: the Director ENTERS REFINING on the live view "
                "(state %r, why_not %s)"
                % (name, d._tc_state, d.timecode_state().get("why_not")))
        g.check(d._tc_show is show,
                "%s: ... on the right show file (%r)"
                % (name, None if d._tc_show is None else d._tc_show.song))
        g.check(d.timecode_state().get("song_key") == key,
                "%s: timecode_state publishes the content key it armed on "
                "(%r/%r)" % (name, d.timecode_state().get("song_key"), key))
        g.check("why_not" not in d.timecode_state(),
                "%s: a successful arm publishes NO why-not" % name)

    # ── (f) the ring dedupe: counter 0 is a counter ───────────────────
    #
    # The analyzer wraps its frame counter (& 0xFF), so counter 0 comes
    # round every 256 frames. `int(getattr(...) or -1)` turned it into
    # -1, which LiveBands reads as "no counter" and never dedupes — so
    # one analyzer frame in every 256 was pushed twice at 100 Hz and
    # double-weighted whatever window it fell in.
    d3 = make_director(shows=shows)
    n0 = d3._tc_bands._n
    zero = audio(1000.0, 5.0, 0)
    d3._update_timecode(zero, 1000.00, DT, None)
    d3._update_timecode(zero, 1000.01, DT, None)
    g.check(d3._tc_bands._n - n0 == 1,
            "frame_counter 0 is deduped like any other counter (%d pushes "
            "for one analyzer frame)" % (d3._tc_bands._n - n0))
    d3._update_timecode(audio(1000.02, 5.02, 1), 1000.02, DT, None)
    g.check(d3._tc_bands._n - n0 == 2,
            "... while a genuinely new frame still pushes (%d)"
            % (d3._tc_bands._n - n0))
    none_ctr = AudioState(**{**zero.__dict__, "frame_counter": None})
    d3._update_timecode(none_ctr, 1000.03, DT, None)
    d3._update_timecode(none_ctr, 1000.04, DT, None)
    g.check(d3._tc_bands._n - n0 == 4,
            "... and a MISSING counter is the only thing that opts out of "
            "the dedupe (%d)" % (d3._tc_bands._n - n0))

    if not have_resolve:
        return              # the rest is the ladder's own API surface

    # the title alone, with no song_id, still finds it (layer 2 fallback)
    s2, how2, _m = tc.resolve_show(shows, art_name, "")
    g.check(s2 is over and how2 == "title~",
            "with no content key at all, the TOLERANT title rule still "
            "finds %r for %r (got %r/%r)"
            % (over.song, art_name, None if s2 is None else s2.song, how2))
    s3, how3, _m = tc.resolve_show(shows, Path(ang.source_file).stem, "")
    g.check(s3 is ang and how3 == "title",
            "and an exact stem title is still an EXACT match (%r/%r)"
            % (None if s3 is None else s3.song, how3))

    # ── (g) tolerant does not mean loose ──────────────────────────────
    for junk in ("INZO", "zo - O", "Overthink", "", "auto"):
        s4, how4, _m = tc.resolve_show(shows, junk, "")
        g.check(s4 is None,
                "a %d-char fragment %r matches NOTHING (got %r via %s)"
                % (len(junk), junk, None if s4 is None else s4.song, how4))
    # ... and a title that fits two shows takes neither
    twin = tc.load_show(over.path, expectations="off")
    twin.song = "auto INZO - Overthinker (club edit)"
    twin.resolved_key = ""
    s5, how5, m5 = tc.resolve_show(list(shows) + [twin], art_name, "")
    g.check(s5 is None and how5 == "ambiguous",
            "a tolerant title that fits TWO registered shows takes neither "
            "(%r/%r)" % (None if s5 is None else s5.song, how5))
    g.check(len(m5) == len(shows) + 1,
            "... and reports every candidate as a near-miss (%d)" % len(m5))
    # the content key still decides even when the names are ambiguous
    s6, how6, _m = tc.resolve_show(list(shows) + [twin], art_name, over_key)
    g.check(s6 is over and how6 == "key",
            "... while the CONTENT KEY cuts straight through that "
            "ambiguity (%r/%r)" % (None if s6 is None else s6.song, how6))

    # ── (h) the WHY-NOT: this bug is never silent again ───────────────
    d = make_director(shows=shows)
    ghost = SongLockView(state="LOCKED", song_id="ffffffffffffffff",
                         title="Some Song Nobody Authored", conf=0.95,
                         pos_s=42.0, scale=1.0, confirm_age_s=0.5)
    d._tc_maybe_enter(ghost, time.perf_counter())
    st = d.timecode_state()
    wn = st.get("why_not")
    if not g.check(isinstance(wn, dict),
                   "a confident lock with no show file RECORDS a why-not "
                   "(got %r)" % (wn,)):
        return
    g.check(wn.get("title") == ghost.title
            and wn.get("song_id") == ghost.song_id
            and wn.get("state") == "LOCKED",
            "the why-not carries the live title, song_id and state (%s)" % wn)
    g.check(wn.get("how") == "none" and wn.get("shows") == len(shows),
            "... plus the reason and the registry size (%r/%r)"
            % (wn.get("how"), wn.get("shows")))
    near = wn.get("near") or []
    g.check(len(near) == len(shows)
            and all(n.get("key") and n.get("why") for n in near),
            "... and EVERY registered show's near-miss, with its key and "
            "why (%s)" % near)
    g.check(all(not n.get("title_near") for n in near),
            "... which for this ghost is 'no tolerant match either' (%s)"
            % [(n["show"], n["title_near"]) for n in near])
    first = d._tc_whynot
    d._tc_maybe_enter(ghost, time.perf_counter())
    g.check(d._tc_whynot is first,
            "the why-not is recorded ONCE PER SONG, not once per tick")
    ghost2 = SongLockView(state="HOLDING", song_id="eeeeeeeeeeeeeeee",
                          title="Another Unauthored Song", conf=0.9,
                          pos_s=7.0, scale=1.0, confirm_age_s=0.5)
    d._tc_maybe_enter(ghost2, time.perf_counter())
    g.check(d._tc_whynot is not first
            and d.timecode_state()["why_not"]["song_id"] == ghost2.song_id,
            "a DIFFERENT song records its own why-not")
    # a lock too weak to arm is not a mystery, and must not cry wolf
    d2 = make_director(shows=shows)
    d2._tc_maybe_enter(SongLockView(state="LOCKED", song_id="ffffffffffffffff",
                                    title="Too Unsure", conf=0.1, pos_s=5.0,
                                    scale=1.0, confirm_age_s=0.5),
                       time.perf_counter())
    g.check("why_not" not in d2.timecode_state(),
            "a lock below the REFINING confidence floor records NO why-not "
            "— it is a normal state, not a failure")


# ══════════════════════════════════════════════════════════════════════
# group 12 — v1.5: the arm-time cliff, and the tracker's dissent
#
# THE FAILURE THIS GROUP CLOSES (gate 4, logs/timecode_gate4.json). Six
# fresh boots of the REAL server on Overthinker. Three locked at 3.63 /
# 4.12 / 5.38 s and armed the hard lock at 6.03 / 5.98 / 6.18 s. Three
# locked at 6.51 / 6.56 / 7.40 s and armed at 27.02 / 27.06 / 27.55 s.
# Nothing else differed. The engine asked for "the first anchor still
# AHEAD of us", Overthinker's first anchor is at 5.335 s, and a lock
# landing more than SIG_POST_S past it skipped straight to 26.667 s —
# while the 5.335 s anchor's audio was still sitting in the band ring,
# recorded, unasked. To the user that is not a distribution, it is "it
# still isn't hard locking", and they are testing tonight.
#
# Every group above locks at a position where the first anchor is still
# in the future, so not one of them could see this: groups 3-8 start at
# pos0 = 1.0 with an anchor at 4.0, and the annex renders start the song
# at t = 0. The lock's ARRIVAL TIME was never a variable. Here it is the
# variable.
#
# Second half: under LOCKED_HARD the tracker is allowed to name a
# different song and be ignored (§2 — rivals disabled). The operator is
# not allowed to be unable to SEE that.
# ══════════════════════════════════════════════════════════════════════
class LateLock(FakeLock):
    """A tracker that SEARCHES until song position `at`, then locks.

    The one knob every group above holds fixed. The song is playing the
    whole time — the room hears it, the ring records it — the tracker just
    has not named it yet, which is exactly what a fingerprinter does."""

    def __init__(self, t0: float, pos0: float, at: float, **kw) -> None:
        super().__init__(t0, pos0, **kw)
        self.at = at

    def view(self, now: float):
        if self.true_pos(now) < self.at:
            return SongLockView(state="SEARCHING")
        return super().view(now)


# Shaped like Overthinker on purpose: one early anchor, then a 20 s gap.
# That gap IS the bug — it is what the old rule made the operator wait out.
CLIFF_ANCHORS = (4.0, 24.0, 36.0)


def group_12(g: Group) -> None:
    band_s = float(getattr(cfg, "TIMECODE_BAND_BUFFER_S", 10.0))
    show = tc.load_show(
        write_show(FIX.dir, "cliff.timecode.json",
                   show_dict(FIX.wav, anchors=CLIFF_ANCHORS, confirm_n=1,
                             cues=[({"t_s": 30.0}, "well after every lock",
                                    "accent", "hit",
                                    {"moment": "unison_hit"}, 0)])),
        expectations="build")
    a0 = CLIFF_ANCHORS[0]

    def arm(at: float, seconds: float, t0=None, retro=True):
        """Lock at song position `at`; return (armed_pos, result, first_i,
        cues_before_hard)."""
        t0 = time.perf_counter() if t0 is None else t0
        lock = LateLock(t0, pos0=0.0, at=at)
        d = make_director(lock, [show])
        d._tc_retro = retro
        seen = {"armed": None, "res": None, "first": None, "early": 0}

        def on_tick(i, now, pos, dd):
            if dd._tc_state and seen["first"] is None:
                seen["first"] = dd._tc_anchor_i
            if dd._tc_state == "LOCKED_HARD":
                if seen["armed"] is None:
                    seen["armed"] = pos
                    seen["res"] = dd._tc_last_result
            elif dd._tc_player is not None and dd._tc_player.fired_count:
                seen["early"] += 1

        run(d, lock, t0, seconds, on_tick=on_tick)
        return d, seen

    # ── (a) THE CLIFF, measured ──────────────────────────────────────
    #
    # A lock that lands BEFORE the anchor arms on it live (~a0 + 0.56, the
    # instant its own patch has finished arriving). A lock that lands AFTER
    # it must now arm on the SAME anchor, retrospectively, within a tick.
    late = {}
    for at in (2.0, 4.6, 5.0, 6.0, 8.0, 10.0, 12.0):
        d, seen = arm(at, seconds=at + 6.0)
        late[at] = seen
        if not g.check(seen["armed"] is not None,
                       "lock at %.1f s: the hard lock armed at all (state %r)"
                       % (at, d._tc_state)):
            continue
        g.check(seen["res"] is not None and seen["res"].anchor_i == 0
                and seen["res"].outcome == tc.CONFIRM,
                "lock at %.1f s: armed on anchor 0 (%.1f s) — the one whose "
                "evidence the ring still holds (anchor %s, %s)"
                % (at, a0, None if seen["res"] is None else seen["res"].anchor_i,
                   None if seen["res"] is None else seen["res"].outcome))
        want = max(a0 + 0.56, at) + 0.06
        g.check(seen["armed"] <= want,
                "lock at %.1f s: armed at %.3f s, not the %.1f s anchor "
                "(bar %.2f s)" % (at, seen["armed"], CLIFF_ANCHORS[1], want))
        g.check(seen["early"] == 0,
                "lock at %.1f s: NOT ONE cue fired before LOCKED_HARD (%d "
                "did) — a retro-confirm is still a confirm, and nothing "
                "fires on an unproven position" % (at, seen["early"]))
    # the headline the user is testing tonight, in one number
    worst = max((s["armed"] - at for at, s in late.items()
                 if at >= 4.6 and s["armed"] is not None), default=1e9)
    g.check(worst <= 0.1,
            "every lock landing PAST the first anchor arms within %.0f ms "
            "of itself (worst %.3f s) — the 20 s cliff is gone"
            % (100.0, worst))

    # ── (b) A RETRO CONFIRM IS A LIVE CONFIRM ────────────────────────
    #
    # Same wall clock, same t0, so the ring holds bit-identical rows in
    # every run below and the ONLY difference is when the tracker spoke.
    # The claim is not "close enough": it is the same function, on the same
    # bytes, so the answer is the same answer.
    T0 = time.perf_counter()
    ref = arm(2.0, seconds=8.0, t0=T0)[1]["res"]
    if g.check(ref is not None and ref.anchor_i == 0,
               "the live reference confirm was recorded (%r)" % (ref,)):
        for at in (5.0, 7.0, 9.0, 11.0, 13.0):
            r = arm(at, seconds=at + 3.0, t0=T0)[1]["res"]
            ok = (r is not None and r.anchor_i == ref.anchor_i
                  and r.outcome == ref.outcome
                  and float(r.score) == float(ref.score)
                  and float(r.offset_s) == float(ref.offset_s))
            g.check(ok,
                    "anchor 0 retro-confirmed after a %.1f s lock scores "
                    "EXACTLY what it scored live: %s/%.9f/%+.1f ms vs "
                    "%s/%.9f/%+.1f ms"
                    % (at,
                       "-" if r is None else r.outcome,
                       -1.0 if r is None else r.score,
                       0.0 if r is None else r.offset_s * 1000.0,
                       ref.outcome, ref.score, ref.offset_s * 1000.0))

    # ── (c) `resident` is STRICTLY stronger than `ready` ─────────────
    m = tc.AnchorMatcher(show, show.expectations)
    ring = tc.LiveBands(seconds=band_s, rate_hz=100.0)
    base = 900.0
    for i in range(int(band_s * 100.0)):
        ring.push(base + i * 0.01, FIX.bands_at(i * 0.01, 170.0), i)
    lo, hi = ring.span
    tol = show.tol_ms / 1000.0
    sweep = [lo - 1.0 + k * 0.05 for k in range(int((hi - lo + 2.0) / 0.05))]
    g.check(all(m.ready(ring, w) for w in sweep if m.resident(0, ring, w)),
            "resident() implies ready(): a retro-confirm is never scored on "
            "LESS evidence than a live one")
    edge = hi - tc.SIG_POST_S            # the newest instant `ready` accepts
    g.check(m.ready(ring, edge) and not m.resident(0, ring, edge),
            "... and strictly more: at the ring's leading edge a live "
            "confirm is ready (its +-tol scan runs off the end, as it always "
            "has) and a RETRO one is refused (%s/%s)"
            % (m.ready(ring, edge), m.resident(0, ring, edge)))
    s0, s1 = m.scan_span(0, edge)
    g.check(s1 > hi and abs((s1 - s0) - (2 * tol + tc.SIG_PRE_S
                                         + tc.SIG_POST_S)) < 1e-9,
            "scan_span is the confirm's OWN window — +-tol plus the patch "
            "(%.3f s wide, needs up to %.3f, ring ends %.3f)"
            % (s1 - s0, s1, hi))

    # ── (d) RING EXHAUSTED: the old behaviour, and no false confirm ──
    #
    # Once the anchor's audio has actually rolled out of the ring there is
    # nothing to ask, and the engine must go back to waiting for the next
    # anchor. The failure mode to rule out is not "slow" — it is confirming
    # a position from a truncated or absent patch.
    # `run()` above pushes one row per Director tick, so this harness's ring
    # spans exactly TIMECODE_BAND_BUFFER_S. A real rig's analyzer publishes
    # slower than the Director ticks, so the same row budget spans LONGER
    # (~11.6 s at 86 Hz) and the reach is correspondingly further back. The
    # engine never has to know which: it reads LiveBands.span. The +3 s here
    # is margin over the harness's own, shortest, case.
    reach = a0 + band_s - tc.SIG_PRE_S - tc.SIG_POST_S
    d, gone = arm(reach + 3.0, seconds=reach + 25.0)
    g.check(gone["first"] == 1,
            "a lock %.1f s after the anchor finds its evidence GONE and "
            "selects the next anchor, exactly as before v1.5 (picked %s)"
            % (reach + 3.0 - a0, gone["first"]))
    g.check(gone["armed"] is not None and gone["armed"] > CLIFF_ANCHORS[1],
            "... and arms on the %.1f s anchor, late but honest (%s)"
            % (CLIFF_ANCHORS[1], None if gone["armed"] is None
               else round(gone["armed"], 3)))
    g.check(gone["res"] is not None and gone["res"].anchor_i == 1,
            "... and NOT on a scrap of anchor 0 (armed on anchor %s)"
            % (None if gone["res"] is None else gone["res"].anchor_i))
    g.check(gone["early"] == 0,
            "... with no cue fired before it (%d)" % gone["early"])

    # the switch, and the proof this group is measuring the fix
    _d, off = arm(8.0, seconds=30.0, retro=False)
    g.check(off["first"] == 1 and off["armed"] is not None
            and off["armed"] > CLIFF_ANCHORS[1],
            "TIMECODE_RETRO_CONFIRM = False restores the pre-v1.5 rule "
            "exactly — the same 8.0 s lock waits for the %.1f s anchor and "
            "arms at %s (anchor %s). Without this the checks above could "
            "pass on an engine that never had the bug."
            % (CLIFF_ANCHORS[1],
               None if off["armed"] is None else round(off["armed"], 3),
               off["first"]))

    # ── (e) ONE ANCHOR IS ONE WITNESS ────────────────────────────────
    #
    # A re-seed MOVES the position using an anchor's evidence, and that
    # evidence stays in the ring afterwards. Re-selecting the same anchor
    # would confirm it — by construction, since the position was just
    # fitted to it — and `confirm_n` would be counting one witness twice.
    for err in (3.0, -3.0):
        t0 = time.perf_counter()
        lock = FakeLock(t0, pos0=1.0, err=err)
        dd = make_director(lock, [FIX.show])
        asked = []

        def on_tick(i, now, pos, d3, _a=asked):
            r = d3._tc_last_result
            if r is not None and (not _a or _a[-1] is not r):
                _a.append(r)

        run(dd, lock, t0, 25.0, on_tick=on_tick)
        idx = [r.anchor_i for r in asked]
        g.check(idx == sorted(set(idx)),
                "%+.0f s mis-seed: every anchor was asked AT MOST ONCE and "
                "in order (%s) — a re-seed does not leave its own anchor "
                "lying in the ring to be counted again" % (err, idx))
        g.check(dd._tc_anchor_done >= max(idx or [0]) + 1,
                "%+.0f s mis-seed: the spent-anchor mark keeps up (%d, last "
                "asked %s)" % (err, dd._tc_anchor_done, max(idx or [0])))

    # ── (f) THE TRACKER'S DISSENT, under a healthy hard lock ─────────
    hold = float(getattr(cfg, "TIMECODE_DISAGREE_S", 3.0))
    t0 = time.perf_counter()
    lock = FakeLock(t0, pos0=1.0)
    d = make_director(lock, [FIX.show])
    run(d, lock, t0, 14.0)
    if not g.check(d._tc_state == "LOCKED_HARD",
                   "dissent: armed first (state %r)" % d._tc_state):
        return
    t1 = t0 + 14.0
    g.check("tracker_disagrees" not in d.timecode_state(),
            "a hard lock the tracker AGREES with says nothing")

    # the stream moves on: the tracker finds the next song
    lock.song, lock.title, lock.conf = "nextsong99", "The Next Song", 0.97
    run(d, lock, t1, hold - 1.0)
    g.check("tracker_disagrees" not in d.timecode_state(),
            "%.0f s of disagreement is not yet an advisory — a song change "
            "takes a moment and a chip that flickers is a chip nobody reads"
            % (hold - 1.0))
    run(d, lock, t1 + hold - 1.0, 2.0)
    st = d.timecode_state()
    dis = st.get("tracker_disagrees")
    if not g.check(isinstance(dis, dict),
                   "past %.0f s the Director publishes tracker_disagrees "
                   "(got %r)" % (hold, dis)):
        return
    g.check(dis.get("song_id") == "nextsong99"
            and dis.get("title") == "The Next Song"
            and abs(float(dis.get("conf", 0)) - 0.97) < 1e-6
            and dis.get("state") == "LOCKED",
            "... carrying what the TRACKER hears: title, song_id, conf, "
            "state (%s)" % {k: dis.get(k) for k in ("title", "song_id",
                                                    "conf", "state")})
    g.check(float(dis.get("for_s", 0)) >= hold
            and abs(float(dis.get("after_s", 0)) - hold) < 1e-6,
            "... and for HOW LONG, against the threshold it had to clear "
            "(%s s / %s s)" % (dis.get("for_s"), dis.get("after_s")))
    g.check(dis.get("locked_song") == TITLE
            and dis.get("locked_song_id") == SONG_ID
            and dis.get("show") == TITLE,
            "... and what the ROOM is conducting, so the operator reads the "
            "whole disagreement in one line (%s)"
            % {k: dis.get(k) for k in ("locked_song", "locked_song_id",
                                       "show")})
    g.check(dis.get("code") == "TRACKER DISAGREES"
            and dis.get("source") == "director"
            and dis.get("severity") == "warn"
            and "RE-SEARCH" in str(dis.get("detail", "")),
            "... in the chip's own vocabulary, with the remedy in the "
            "detail (%s/%s/%s)" % (dis.get("code"), dis.get("severity"),
                                   dis.get("source")))
    g.check(TITLE in str(dis.get("text", ""))
            and "The Next Song" in str(dis.get("text", "")),
            "... and one line naming BOTH songs (%r)" % dis.get("text"))

    # §2 is not being changed: the lock holds, and no WHY-NOT is invented
    g.check(d._tc_state == "LOCKED_HARD" and st["state"] == "HARD"
            and st["song"] == TITLE and st["song_key"] == FIX.show.key,
            "the advisory does NOT exit the lock — the authored show is "
            "still conducting %r (state %r)" % (st["song"], st["state"]))
    g.check("why_not" not in st,
            "... and it is NOT a why-not: guarantee 4 says none is recorded "
            "while REFINING or HARD, and the show here IS driving the room")
    g.check(d.snapshot().song_title == TITLE,
            "... and the published frame still names the hard-locked song "
            "(%r)" % d.snapshot().song_title)

    # a weak rival is not dissent
    lock.conf = 0.1
    run(d, lock, t1 + hold + 1.0, 1.0)
    g.check("tracker_disagrees" not in d.timecode_state(),
            "a tracker below the REFINING confidence floor is not dissent — "
            "it is the tracker having a quiet moment")

    # ... and the advisory CLEARS when they agree again
    lock.song, lock.title, lock.conf = SONG_ID, TITLE, 0.95
    run(d, lock, t1 + hold + 2.0, 1.0)
    g.check("tracker_disagrees" not in d.timecode_state()
            and not d._tc_dis_song,
            "the advisory clears the moment the tracker agrees again — it "
            "is a live reading, not a strike on a record")
    # and a fresh disagreement starts its own clock, not the old one
    lock.song, lock.title, lock.conf = "thirdsong7", "A Third Song", 0.99
    run(d, lock, t1 + hold + 3.0, 1.0)
    g.check("tracker_disagrees" not in d.timecode_state(),
            "a NEW disagreement serves its own %.0f s, rather than "
            "inheriting the last one's" % hold)

    # REFINING is not the place for it either: nothing is conducting yet
    t2 = time.perf_counter()
    lk = LateLock(t2, pos0=0.0, at=0.0)
    d2 = make_director(lk, [show])
    run(d2, lk, t2, 0.5)
    if g.check(d2._tc_state == "REFINING",
               "REFINING reached for the last check (%r)" % d2._tc_state):
        lk.song, lk.title = "somethingelse", "Something Else"
        run(d2, lk, t2 + 0.5, hold + 2.0)
        g.check("tracker_disagrees" not in d2.timecode_state(),
                "under REFINING there is no advisory: nothing is being "
                "conducted, so there is nothing to disagree WITH (the layer "
                "just exits, as it always did — state %r)" % d2._tc_state)


# ══════════════════════════════════════════════════════════════════════


# ══════════════════════════════════════════════════════════════════════
# THE v2.0 REFERENCE SHOW  (RL-BRIEF §3, in miniature)
#
# 19 bars at 120 BPM = 38 s, inside the synthetic WAV, and built to CLEAR
# every L1-L16 row the validator can compute on the expanded list — so the
# end-to-end group proves the whole path rather than a fragment of it.
#
# Read it as the drop template at 1:4 scale: the approach subtracts, the
# void is authored and long enough to hide the CH4/CH5 change the impact
# makes, bar 1 is a SEQUENCE (white hit, colour snap, uncross, snare stab,
# and-of-4 black), the ride changes statement every two bars and symmetry
# twice, bar 6 is the FILL, and the bed answers on its own three surfaces
# at 25 % while the lasers carry the rhythm.
# ══════════════════════════════════════════════════════════════════════
X_BAR = 4 * 60.0 / BPM            # 2.0 s
X_S16 = BEAT_S / 4.0              # 0.125 s

# One bar of tick lanes per named variant, cycled S A B C D over the five
# tick bars of a drop (bar 6 is the fill). `S` keeps the first beat clear —
# the impact owns it. The strings are chosen so the sixteenth histogram
# spreads (L7a) and the merged inter-event gap histogram does not collapse
# onto one value (L7b): the modal gap under them is 34 %, against the 35 %
# cap. They are literals on purpose — "no randomness anywhere" is the
# pattern language's own rule, and a fixture that re-derived them would be
# testing a search instead of the engine.
X_TICKS = {
    "S": {"size": "....6...6x...9..", "gate": "............x...",
          "color": ".......a.......b"},
    "A": {"size": ".....9.7..8..6..", "gate": ".........x......",
          "color": "......a.b......."},
    "B": {"size": "x....6...x....9.", "gate": "............x...",
          "color": "...a..b........."},
    "C": {"size": "......x...68...x", "gate": "....x...........",
          "color": "a...........b..."},
    "D": {"size": ".....6x.6......x", "gate": ".............x..",
          "color": "..........ab...."},
}


def x_cue(at, label, track, action, params, **kw):
    d = {"at": at, "label": label, "track": track, "action": action,
         "params": params}
    d.update(kw)
    return d


def x_sec(name, kind, b0, b1, rank=0):
    return {"name": name, "kind": kind, "from": {"bar": b0},
            "to": {"bar": b1}, "rank": rank}


def x_ticks(c_a, c_b):
    def lanes(v):
        t = X_TICKS[v]
        return {"size": {"unit": "both", "steps": t["size"], "hit": 0.55,
                         "env": [0, 2, 4]},
                "gate": {"unit": "both", "steps": t["gate"], "ms": 50},
                "color": {"unit": "L", "steps": t["color"],
                          "tokens": {"a": c_a, "b": c_b}}}
    order = ["S", "A", "B", "C", "D"]
    vary = {"cycle": order, "cycle_beats": 3, "cycle_lane": "size"}
    for v in order:
        if v != "A":                  # "A" IS the base; the rest override it
            vary[v] = {"lanes": lanes(v)}
    # Five repetitions, not six: bar 6 is the FILL. A tick lane running into
    # the next impact would leave a size envelope still ringing when the
    # white hit lands — a same-dimension overlap, and a validator error.
    return {"len_bars": 1, "repeat": 5, "grid": 16, "lanes": lanes("A"),
            "vary": vary}


def x_drop(b0, rank, c_a, c_b, tag):
    out = []
    imp = b0 * X_BAR
    # the VOID: one beat of dark ENDING on the impact instant. Long enough
    # to hide the CH4/CH5 change (L8), inside the 2-beat cap.
    out.append(x_cue({"t_s": imp - 0.5}, "%s void" % tag, "lasers", "gesture",
                     {"kind": "black_stab", "frames": 20}))
    out.append(x_cue({"bar": b0}, "%s geometry out of the void" % tag,
                     "lasers", "state",
                     {"unit": "both", "lit": True, "pattern": "fan",
                      "symmetry": "mirror", "y": 0.65, "size": 0.9},
                     section=tag, rank=rank))
    out.append(x_cue({"bar": b0}, "%s white hit" % tag, "lasers", "gesture",
                     {"kind": "white_hit", "frames": 4, "crossed": True},
                     section=tag, rank=rank))
    out.append(x_cue({"t_s": imp + 0.100}, "%s colour snap" % tag, "lasers",
                     "state", {"unit": "both", "color": c_a, "x": 0.25},
                     section=tag, rank=rank))
    out.append(x_cue({"bar": b0, "beat16": 4}, "%s uncross" % tag, "lasers",
                     "gesture", {"kind": "uncross", "beats": 1, "span": 0.4},
                     section=tag, rank=rank))
    out.append(x_cue({"bar": b0, "beat16": 8}, "%s snare stab" % tag,
                     "lasers", "gesture",
                     {"kind": "strobe_burst", "hz": 6.0, "ms": 250.0},
                     section=tag, rank=rank))
    out.append(x_cue({"bar": b0, "beat16": 14}, "%s and-of-4 black" % tag,
                     "lasers", "gesture", {"kind": "black_stab", "frames": 3},
                     section=tag, rank=rank))
    for b16, surf, name in ((0, "movers", "unison_hit"),
                            (0, "ceiling", "strobe_wall"),
                            (0, "triangle", "white_pop"),
                            (6, "ceiling", "white_pop"),
                            (8, "movers", "unison_hit"),
                            (10, "triangle", "white_pop"),
                            (12, "ceiling", "white_pop"),
                            (14, "movers", "unison_hit")):
        out.append(x_cue({"bar": b0, "beat16": b16},
                         "%s bed %s %s" % (tag, surf, name), "accent", "hit",
                         {"moment": name, "surfaces": [surf], "dur_ms": 120},
                         section=tag, rank=rank))
    out.append(x_cue({"bar": b0 + 2}, "%s carrier B" % tag, "lasers", "state",
                     {"unit": "both", "color": c_b, "size": 0.55, "y": 0.5,
                      "symmetry": "unison"}, section=tag, rank=rank))
    out.append(x_cue({"bar": b0 + 4}, "%s carrier A-prime" % tag, "lasers",
                     "state", {"unit": "both", "color": c_a, "size": 0.75,
                               "x": 0.3, "symmetry": "opposed"},
                     section=tag, rank=rank))
    out.append(x_cue({"bar": b0 + 5}, "%s callback" % tag, "lasers", "state",
                     {"unit": "both", "size": 0.65}, section=tag, rank=rank))
    out.append(x_cue({"bar": b0}, "%s tick" % tag, "lasers", "pattern",
                     x_ticks(c_a, c_b), section=tag, rank=rank))
    out.append(x_cue({"bar": b0}, "%s ceiling chase" % tag, "ceiling",
                     "pattern",
                     {"len_bars": 2, "repeat": 3, "grid": 8,
                      "lanes": {"flash": {"unit": "both",
                                          "steps": ["x...x...", "..x...x."],
                                          "tokens": {"x": "white_pop"}}}},
                     section=tag, rank=rank))
    out.append(x_cue({"bar": b0}, "%s mover breath" % tag, "movers",
                     "pattern",
                     {"len_bars": 6, "repeat": 1, "grid": 2,
                      "lanes": {"flash": {"unit": "both",
                                          "steps": ".x.x.x.x.x.x",
                                          "tokens": {"x": "unison_hit"}}}},
                     section=tag, rank=rank))
    out.append(x_cue({"bar": b0}, "%s triangle sub" % tag, "triangle",
                     "pattern",
                     {"len_bars": 3, "repeat": 2, "grid": 2,
                      "lanes": {"flash": {"unit": "both", "steps": ".x...x",
                                          "tokens": {"x": "white_pop"}}}},
                     section=tag, rank=rank))
    for b in (b0 + 1, b0 + 3):
        out.append(x_cue({"bar": b, "beat16": 15}, "%s rest" % tag, "lasers",
                         "gesture", {"kind": "black_stab", "frames": 10},
                         section=tag, rank=rank))
    out.append(x_cue({"bar": b0 + 1, "beat16": 12}, "%s wipe" % tag, "lasers",
                     "gesture", {"kind": "wipe_through", "beats": 1,
                                 "span": 0.3}, section=tag, rank=rank))
    out.append(x_cue({"bar": b0 + 3, "beat16": 12}, "%s stairs" % tag,
                     "lasers", "gesture",
                     {"kind": "stairs", "beats": 1, "steps": 6, "from": 0.25,
                      "to": 0.75}, section=tag, rank=rank))
    out.append(x_cue({"bar": b0 + 4, "beat16": 8}, "%s flyover" % tag,
                     "lasers", "gesture",
                     {"kind": "flyover", "beats": 2, "to": 0.4},
                     section=tag, rank=rank))
    out.append(x_cue({"bar": b0 + 5}, "%s fill stairs" % tag, "lasers",
                     "gesture", {"kind": "stairs", "beats": 2, "steps": 8,
                                 "from": 0.2, "to": 0.8},
                     section=tag, rank=rank))
    out.append(x_cue({"bar": b0 + 5, "beat16": 8}, "%s fill burst" % tag,
                     "lasers", "gesture",
                     {"kind": "strobe_burst", "hz": 7.0, "ms": 300.0},
                     section=tag, rank=rank))
    # beat16 10, not 14: the NEXT drop's approach void owns the last half
    # beat of this bar, and a chop inside a void has no byte to move (the
    # L11 darkness row names exactly that).
    out.append(x_cue({"bar": b0 + 5, "beat16": 10}, "%s fill black" % tag,
                     "lasers", "gesture", {"kind": "black_stab", "frames": 4},
                     section=tag, rank=rank))
    if rank >= 2:
        # §3.5: a later drop exceeds an earlier one by adding RESERVED
        # WORDS — never by starving the first. `write_on` (CH16) and
        # `rehit` are deliberately absent: the draw band is bench-
        # unverified, and a re-hit is an internal re-entry, which needs its
        # own void and a six-bar drop has nowhere to put one.
        out.append(x_cue({"bar": b0, "beat16": 6}, "%s canon" % tag, "lasers",
                         "gesture", {"kind": "canon", "offset": "1/8",
                                     "bars": 2.0}, section=tag, rank=rank))
        out.append(x_cue({"bar": b0, "beat16": 12}, "%s split flip" % tag,
                         "lasers", "gesture",
                         {"kind": "color_snap", "color": c_b},
                         section=tag, rank=rank))
        # beat16 6: the tick lanes put their gate chops on slots 4/9/12/13,
        # and a solo is per-unit DARKNESS — a chop landing inside it on the
        # soloed unit moves nothing.
        out.append(x_cue({"bar": b0 + 2, "beat16": 6}, "%s solo" % tag,
                         "lasers", "gesture",
                         {"kind": "solo", "unit": "L", "beats": 0.5},
                         section=tag, rank=rank))
        out.append(x_cue({"bar": b0 + 4, "beat16": 12}, "%s angle" % tag,
                         "lasers", "gesture",
                         {"kind": "angle_sweep", "bars": 0.5, "to": 0.3},
                         section=tag, rank=rank))
        out.append(x_cue({"bar": b0 + 1, "beat16": 4}, "%s wipe two" % tag,
                         "lasers", "gesture",
                         {"kind": "wipe_through", "beats": 1, "span": 0.25},
                         section=tag, rank=rank))
        out.append(x_cue({"bar": b0 + 3, "beat16": 8}, "%s second stab" % tag,
                         "lasers", "gesture",
                         {"kind": "strobe_burst", "hz": 7.0, "ms": 200.0},
                         section=tag, rank=rank))
        # revise_ot_v22 P0-1: `wipe_through`, `white_hit`, `cross` and
        # `uncross` are ONE `both` op each now (the symmetry derives the
        # pair; a per-unit x op was re-mapped by it), so every macro counts
        # one event instead of two and the rank-2 drop needs one more
        # reserved word to clear the 1.15x escalation: a bar-4 black on an
        # off-grid 16th (the template's own `black_stab` vocabulary; slot 11
        # keeps the bar-grid lanes' modal gap under L7b's 35 %).
        out.append(x_cue({"bar": b0 + 3, "beat16": 11}, "%s bar-4 black" % tag,
                         "lasers", "gesture", {"kind": "black_stab", "frames": 3},
                         section=tag, rank=rank))
    return out


def excl_show(wav: str, *, authority="exclusive", anchors=(4.0, 8.0, 12.0),
              confirm_n=1, strobe_budget_s=12.0) -> dict:
    cues = [
        # bar 0: the SETUP, deliberately outside every section — arming the
        # rig is not choreography and must not be metered as it.
        x_cue({"bar": 0}, "lasers armed", "lasers", "arm", {"on": True}),
        x_cue({"bar": 0}, "laser pin: 100 %, all night", "lasers", "dim",
              {"level": 1.0}),
        x_cue({"bar": 0}, "the authored laser cue takes the pair", "lasers",
              "cue", {"name": "authored"}),
        x_cue({"bar": 0}, "movers held at 25 %", "movers", "dim",
              {"level": 0.25}),
        x_cue({"bar": 0}, "ceiling held at 25 %", "ceiling", "dim",
              {"level": 0.25}),
        x_cue({"bar": 0}, "triangle held at 25 %", "triangle", "dim",
              {"level": 0.25}),
        # intro: one line materialises, and holds
        x_cue({"bar": 1}, "intro line", "lasers", "state",
              {"unit": "both", "lit": True, "pattern": "line", "color": "c1",
               "size": 0.25, "x": 0.5, "y": 0.7, "wave": 0.10,
               "symmetry": "mirror", "palette": "test"}, section="intro"),
        x_cue({"bar": 1, "beat16": 8}, "intro bed", "accent", "hit",
              {"moment": "heartbeat", "surfaces": ["ceiling"], "dur_ms": 200},
              section="intro"),
        x_cue({"bar": 2, "beat16": 8}, "intro bed 2", "accent", "hit",
              {"moment": "heartbeat", "surfaces": ["triangle"], "dur_ms": 200},
              section="intro"),
        # build: the sheet descends and the rate doubles. No pattern change
        # here, so nothing has to hide behind a dark window.
        x_cue({"bar": 3}, "build statement", "lasers", "state",
              {"unit": "both", "size": 0.8, "y": 0.85, "wave": 0.0,
               "color": "c2"}, section="build"),
        x_cue({"bar": 3}, "build ticks", "lasers", "pattern",
              {"len_bars": 2, "repeat": 1, "grid": 16,
               "lanes": {"size": {"unit": "both",
                                  "steps": ["x...6..x..7.x...",
                                            "x..6.x..7.x.6..."],
                                  "hit": 0.5, "env": [0, 2, 4]}}},
              section="build"),
        x_cue({"bar": 3, "beat16": 8}, "build lift", "lasers", "gesture",
              {"kind": "flyover", "beats": 2, "to": 0.55}, section="build"),
        x_cue({"bar": 4, "beat16": 8}, "build converge", "lasers", "gesture",
              {"kind": "wipe_through", "beats": 1, "span": 0.2},
              section="build"),
        x_cue({"bar": 3}, "build bed", "ceiling", "pattern",
              {"len_bars": 2, "repeat": 1, "grid": 4,
               "lanes": {"flash": {"unit": "both", "steps": "x...x.xx",
                                   "tokens": {"x": "white_pop"}}}},
              section="build"),
        x_cue({"bar": 4}, "build movers", "movers", "pattern",
              {"len_bars": 1, "repeat": 1, "grid": 2,
               "lanes": {"flash": {"unit": "both", "steps": "x.",
                                   "tokens": {"x": "unison_hit"}}}},
              section="build"),
    ]
    cues += x_drop(5, 1, "c1", "c2", "D1")
    cues += x_drop(11, 2, "c2", "c1", "D2")
    cues += [
        # the EXIT belongs to the drop (§3.6), so the outro is empty
        x_cue({"bar": 16, "beat16": 15}, "exit: cut to black", "lasers",
              "state", {"unit": "both", "lit": False}, section="D2", rank=2),
        x_cue({"bar": 17, "beat16": 8}, "outro bed", "accent", "hit",
              {"moment": "heartbeat", "surfaces": ["ceiling"], "dur_ms": 400},
              section="outro"),
    ]
    return {
        "song": TITLE, "song_key": SONG_ID, "source_file": wav,
        "duration_s": WAV_S,
        "authority": authority,
        "bed": {"regime": "A", "level": 0.25},
        "laser_palettes": {"test": {"c1": "red", "c2": "blue",
                                    "bed_hue_deg": 345}},
        "lane_map": {"D1": {"kick": "size", "snare": "gate",
                            "wub": "size_follow", "vocal": "yflip"},
                     "D2": {"kick": "size", "snare": "gate",
                            "wub": "size_follow", "vocal": "yflip"}},
        "strobe_budget_s": float(strobe_budget_s),
        "grid": {"bpm": BPM, "downbeat0_s": 0.0, "constant": True,
                 "beats_per_bar": 4},
        "hard_lock": {"confirm_n": confirm_n, "tol_ms": 60,
                      "anchors": [{"t": a, "feature_note": "edge %d" % i}
                                  for i, a in enumerate(anchors)]},
        "sections": [
            x_sec("intro", "intro", 1, 3),
            x_sec("build", "build", 3, 5),
            x_sec("D1", "drop", 5, 11, rank=1),
            x_sec("D2", "drop", 11, 17, rank=2),
            x_sec("outro", "outro", 17, 19),
        ],
        "cues": cues,
    }


_EXCL_ARMED: dict = {}


def load_excl(name="excl.timecode.json", *, armed=False, **kw):
    """The reference show, loaded through the REAL loader.

    `armed=True` measures the anchor expectations from the WAV so the show
    can actually reach LOCKED_HARD — cached per (name, kwargs) because the
    measurement is a four-second pass over 40 s of audio and the groups
    that need a lock all want the same file.
    """
    if not armed:
        p = write_show(FIX.dir, name, excl_show(FIX.wav, **kw))
        return tc.load_show(p, expectations="off")
    key = (name, tuple(sorted(kw.items())))
    if key not in _EXCL_ARMED:
        p = write_show(FIX.dir, name, excl_show(FIX.wav, **kw))
        _EXCL_ARMED[key] = tc.load_show(p, expectations="build")
    return _EXCL_ARMED[key]


# ══════════════════════════════════════════════════════════════════════
# group 13 — the PATTERN language (RL-BRIEF §4.1/§4.3)
# ══════════════════════════════════════════════════════════════════════
def group_13(g: Group) -> None:
    d = FIX.dir

    def mk(cues, **hdr):
        body = show_dict(FIX.wav, cues=[], confirm_n=1, anchors=(4.0,))
        body.update(hdr)
        body["cues"] = cues
        return write_show(d, "pat_%d.timecode.json" % len(cues), body)

    # ── the step grammar, one character at a time ────────────────────
    p = mk([{"at": {"bar": 1}, "label": "grammar", "track": "lasers",
             "action": "pattern",
             "params": {"len_bars": 1, "repeat": 1, "grid": 16,
                        "lanes": {"size": {"unit": "both",
                                           "steps": "x.5-_.x.........",
                                           "hit": 0.8, "base": 0.2,
                                           "env": [0, 2, 6]}}}}])
    show = tc.load_show(p, expectations="off")
    steps = [e for e in show.expanded if e.dim == "size"]
    g.check(len(steps) == 4,
            "the step string 'x.5-_.x' should expand to 4 events (x, 5, _, "
            "x — '.' rests and '-' sustains), got %d" % len(steps))
    vals = [round(float(e.value), 3) for e in steps]
    g.check(vals[0] == 0.8, "'x' must hit the lane's `hit`, got %r" % vals[0])
    g.check(abs(vals[1] - (0.2 + 0.6 * 5 / 9.0)) < 1e-3,
            "'5' must land at base + (hit-base)*5/9, got %r" % vals[1])
    g.check(vals[2] == 0.2, "'_' must return to base, got %r" % vals[2])
    g.check(abs(steps[1].dur_s - (0.2 + X_S16)) < 1e-6,
            "'-' must EXTEND the previous event rather than make a new one "
            "(dur %.3f, wanted %.3f)" % (steps[1].dur_s, 0.2 + X_S16))
    # a miscounted step string is a rhythm the author did not write
    g.raises(lambda: tc.load_show(
        mk([{"at": {"bar": 1}, "label": "short", "track": "lasers",
             "action": "pattern",
             "params": {"len_bars": 1, "grid": 16,
                        "lanes": {"size": {"steps": "x..."}}}}]),
        expectations="off"), "has 4 steps but grid 16",
        "a step string that does not fill its window")
    # position lanes take 16 places across `range`
    p = mk([{"at": {"bar": 1}, "label": "pos", "track": "lasers",
             "action": "pattern",
             "params": {"len_bars": 1, "grid": 4,
                        "lanes": {"x": {"unit": "both", "steps": "0.f.",
                                        "range": [0.2, 0.8]}}}}])
    xs = [round(float(e.value), 4)
          for e in tc.load_show(p, expectations="off").expanded
          if e.dim == "x"]
    g.check(xs == [0.2, 0.8],
            "'0' and 'f' must be the ends of `range`, got %r" % (xs,))

    # ── determinism: two loads, byte-identical expansions ────────────
    a = load_excl("det_a.timecode.json")
    b = load_excl("det_b.timecode.json")
    g.check([e.as_json() for e in a.expanded] == [e.as_json()
                                                  for e in b.expanded],
            "the expander must be DETERMINISTIC — two loads of the same file "
            "produced different lists (%d vs %d events)"
            % (len(a.expanded), len(b.expanded)))
    g.check(len(a.expanded) > 300,
            "the reference show should expand to a note-resolution list, got "
            "%d events" % len(a.expanded))

    # ── vary.cycle / cycle_beats ─────────────────────────────────────
    base = {"len_bars": 1, "repeat": 4, "grid": 16,
            "lanes": {"size": {"unit": "both", "steps": "x.......x.......",
                               "hit": 0.9}}}
    plain = tc.load_show(mk([{"at": {"bar": 1}, "label": "plain",
                              "track": "lasers", "action": "pattern",
                              "params": base}]), expectations="off")
    slots = [e.slot for e in plain.expanded if e.dim == "size"]
    g.check(set(slots) == {0, 8},
            "an un-varied pattern must repeat exactly, got slots %r"
            % sorted(set(slots)))
    odd = dict(base)
    odd["vary"] = {"cycle_beats": 3, "cycle_lane": "size"}
    rot = tc.load_show(mk([{"at": {"bar": 1}, "label": "odd", "track":
                            "lasers", "action": "pattern", "params": odd},
                           {"at": {"bar": 9}, "label": "pad", "track":
                            "lasers", "action": "arm", "params":
                            {"on": True}}]), expectations="off")
    rslots = sorted({e.slot for e in rot.expanded if e.dim == "size"})
    g.check(len(rslots) > 2,
            "`cycle_beats: 3` must RE-PHASE the lane every repetition on a "
            "cycle coprime with the 4-beat bar (L7d) — slots stayed %r"
            % rslots)
    # a variant the cycle names but nobody wrote is a silent hole
    g.raises(lambda: tc.load_show(mk([
        {"at": {"bar": 1}, "label": "hole", "track": "lasers",
         "action": "pattern",
         "params": {"len_bars": 1, "grid": 4,
                    "lanes": {"size": {"steps": "x..."}},
                    "vary": {"cycle": ["A", "Q"]}}}]), expectations="off"),
        "no 'Q' variant", "a vary.cycle naming a variant that is not there")

    # ── the container never dispatches; its steps do ─────────────────
    show = load_excl("cont.timecode.json")
    g.check(not any(c.action in ("pattern", "gesture") for c in show.cues),
            "pattern and gesture cues are CONTAINERS — the loader expands "
            "them and they must not survive into the dispatch list")
    g.check(any(c.action == "pattern" for c in show.source_cues),
            "the source list must still carry the containers, so the cue "
            "sheet reads as the author wrote it")
    g.check(all(c.expanded for c in show.cues if c.action == "step"),
            "every step cue must be marked as machine-expanded")
    ids = [c.i for c in show.cues]
    g.check(len(ids) == len(set(ids)),
            "expanded cue ids must be unique (the fired-set is keyed on them)")

    # ── the expanded file ────────────────────────────────────────────
    out = tc.write_expanded(show, os.path.join(d, "exp.json"))
    with open(out, "r", encoding="utf-8") as fh:
        blob = json.load(fh)
    g.check(blob["counts"]["events"] == len(show.expanded)
            and blob["events"][0]["t_s"] <= blob["events"][-1]["t_s"],
            "the expanded json must carry every event, in time order")
    g.check(blob["authority"] == "exclusive"
            and blob["bed"]["level"] == 0.25
            and len(blob["sections"]) == 5,
            "the expanded json must carry the header the metrics are "
            "computed against")

    # ── onset lanes, from the timeline annex ─────────────────────────
    body = show_dict(FIX.wav, cues=[], confirm_n=1, anchors=(4.0,))
    body["lanes_file"] = "tl_lanes.json"
    body["cues"] = [{"at": {"bar": 2}, "label": "onsets", "track": "lasers",
                     "action": "pattern",
                     "params": {"len_bars": 4, "repeat": 1,
                                "grid": {"onsets": "wub", "quantize": 32},
                                "lanes": {"size": {"unit": "both",
                                                   "steps": "x6",
                                                   "hit": 0.9,
                                                   "base": 0.3}}}}]
    with open(os.path.join(d, "tl_lanes.json"), "w", encoding="utf-8") as fh:
        json.dump({"song": TITLE, "source_file": FIX.wav,
                   "lanes": {"wub": [4.05, 4.37, 4.91, 5.55, 6.02]}}, fh)
    show = tc.load_show(write_show(d, "ons.timecode.json", body),
                        expectations="off")
    ev = [e for e in show.expanded if e.dim == "size"]
    g.check(len(ev) == 5 and abs(ev[0].t_s - 4.05) < 1e-6
            and abs(ev[3].t_s - 5.55) < 1e-6,
            "an onset lane must land its steps on the TRANSCRIBED onsets, "
            "not on grid slots (got %r)"
            % [round(e.t_s, 3) for e in ev][:5])
    g.check(abs(float(ev[0].value) - 0.9) < 1e-6
            and abs(float(ev[1].value) - (0.3 + 0.6 * 6 / 9.0)) < 1e-6,
            "the step string must cycle over successive onsets")

    # ── size_follow tracks the transcribed LFO, and switches with it ──
    with open(os.path.join(d, "tl_lfo.json"), "w", encoding="utf-8") as fh:
        json.dump({"song": TITLE, "source_file": FIX.wav,
                   "lanes": {"wub_lfo": [
                       {"t0": 4.0, "t1": 6.0, "rate": "1/4"},
                       {"t0": 6.0, "t1": 8.0, "rate": "1/16"}]}}, fh)
    body["lanes_file"] = "tl_lfo.json"
    body["cues"] = [{"at": {"bar": 2}, "label": "wub", "track": "lasers",
                     "action": "pattern",
                     "params": {"len_bars": 4, "repeat": 1, "grid": 16,
                                "lanes": {"size_follow": {
                                    "unit": "both", "base": 0.5,
                                    "follow": {"lane": "wub_lfo",
                                               "amp": 0.25}}}}}]
    show = tc.load_show(write_show(d, "lfo.timecode.json", body),
                        expectations="off")
    slow = [e for e in show.expanded if 4.0 <= e.t_s < 6.0]
    fast = [e for e in show.expanded if 6.0 <= e.t_s < 8.0]
    g.check(len(fast) == 4 * len(slow) and len(slow) == 8,
            "the size lane must change RATE with the bass (L7e): 1/4 gave %d "
            "extrema and 1/16 gave %d over the same 2 s"
            % (len(slow), len(fast)))
    g.check(abs(float(slow[0].value) - 0.75) < 1e-6
            and abs(float(slow[1].value) - 0.25) < 1e-6,
            "a follow lane alternates base +- amp, one event per extremum")


# ══════════════════════════════════════════════════════════════════════
# group 14 — lasers.state / gesture, and the SCHEDULE contract
# ══════════════════════════════════════════════════════════════════════
def group_14(g: Group) -> None:
    show = load_excl("sched.timecode.json")

    # ── the 15 macros are DATA, and every one of them expands ────────
    reg = tc.gesture_registry()
    want = {"wipe_through", "flyover", "stairs", "strobe_burst", "black_stab",
            "color_snap", "white_hit", "cross", "uncross", "write_on",
            "angle_sweep", "solo", "canon", "freeze", "rehit"}
    g.check(want <= set(reg),
            "the registry is missing macros: %s" % sorted(want - set(reg)))
    for kind in sorted(want):
        body = show_dict(FIX.wav, confirm_n=1, anchors=(4.0,), cues=[])
        body["laser_palettes"] = {"p": {"c1": "red", "c2": "blue"}}
        body["cues"] = [
            {"at": {"bar": 1}, "label": "base", "track": "lasers",
             "action": "state",
             "params": {"unit": "both", "lit": True, "pattern": "fan",
                        "color": "c1", "size": 0.5, "x": 0.5, "y": 0.6,
                        "palette": "p"}},
            {"at": {"bar": 2}, "label": kind, "track": "lasers",
             "action": "gesture", "params": {"kind": kind}}]
        s = tc.load_show(write_show(FIX.dir, "g_%s.timecode.json" % kind,
                                    body), expectations="off")
        ev = [e for e in s.expanded if e.source == "gesture"]
        g.check(bool(ev), "gesture %r expands to NOTHING — a macro with no "
                          "expansion is `beam_whip` again" % kind)
    # a name nobody wrote is refused at LOAD, not shrugged at
    body = show_dict(FIX.wav, confirm_n=1, anchors=(4.0,), cues=[
        ({"bar": 1}, "ghost", "lasers", "gesture", {"kind": "beam_whip"}, 0)])
    g.raises(lambda: tc.load_show(
        write_show(FIX.dir, "ghost.timecode.json", body), expectations="off"),
        "not in the registry",
        "`beam_whip` — the diagnosis's dead gesture — as a v2.0 cue")
    # a parameter the macro ignores is a note that never lands
    body = show_dict(FIX.wav, confirm_n=1, anchors=(4.0,), cues=[
        ({"bar": 1}, "typo", "lasers", "gesture",
         {"kind": "black_stab", "hz": 6.0}, 0)])
    g.raises(lambda: tc.load_show(
        write_show(FIX.dir, "typo.timecode.json", body), expectations="off"),
        "does not read", "a gesture parameter the macro never reads")

    # ── the schedule the DMX thread reads ────────────────────────────
    sch = show.schedule
    g.check(sch is not None and len(sch) > 200,
            "the show must publish a LaserSchedule (got %r)" % (sch,))
    g.check(abs(sch.lead_s - float(cfg.LASER_SCHEDULE_LEAD_S)) < 1e-9,
            "the schedule must carry the laser path's own lead")
    g.check(list(sch.events) == sorted(sch.events, key=lambda e: e.t_s),
            "schedule events must be sorted by instant")
    g.check(all(e.track == "lasers" for e in sch.events),
            "the laser schedule must carry laser events only")
    w = sch.window(10.0, 11.0)
    g.check(w and all(10.0 <= e.t_s < 11.0 for e in w),
            "window(t0, t1) must return exactly the half-open span")
    g.check(sch.index_at(10.0) == len(sch.window(0.0, 10.0)),
            "index_at must be the bisect cursor window() agrees with")
    st = sch.state_at(12.0)
    g.check(st["L"].get("pattern") == "fan"
            and st["L"].get("color") == "c1",
            "state_at must compose the statement in force (got %r)"
            % (st["L"],))
    g.check(sch.palettes.get("test", {}).get("c1") == "red",
            "the schedule must carry the palette, so `c1` resolves inside "
            "the DMX thread without reaching back for the show")
    act = sch.active(10.05)
    g.check(any(e.dim == "size" for e in act),
            "active(t) must return the excursions still sounding at t")
    # a statement is per UNIT, and both survive a seek
    keys = {c.key for c in show.cues if c.is_state}
    g.check(("lasers", "state", "both") in keys,
            "a laser statement's state key must carry its unit, or a seek "
            "re-asserts only whichever was written last")


# ══════════════════════════════════════════════════════════════════════
# group 15 — L1: authority `exclusive` (the show owns the clock)
# ══════════════════════════════════════════════════════════════════════
GEN_FIELDS = ("look", "palette", "mover_program", "laser_cue", "led_program",
              "drop_phase", "drop_arc", "room_dim", "moment")


def _untraced(rows, d, from_t, tol=0.06):
    """Every change of published room state that traces to NO authored cue.

    L1, stated exactly: "from LOCKED_HARD to song end, every change of
    published room state traces to an authored cue". So the test is not
    "nothing moves" — the show is meant to move the room — it is "nothing
    moves that nobody asked for". A change is traced when a cue dispatched
    within `tol` of it.
    """
    fired = sorted(r.wall_t for r in fired_list(d))
    out, prev = [], None
    for now, _pos, f in rows:
        cur = tuple(getattr(f, k) for k in GEN_FIELDS)
        if prev is not None and cur != prev and now >= from_t:
            # A moment turning "" is an authored accent EXPIRING, which
            # traces to the cue that started it — just not within `tol` of
            # it. Everything else has to be asked for.
            expiry = (prev[GEN_FIELDS.index("moment")]
                      and not cur[GEN_FIELDS.index("moment")]
                      and prev[:-1] == cur[:-1])
            near = expiry or any(abs(w - now) <= tol for w in fired)
            if not near:
                out.append((now, [k for k, a, b in zip(GEN_FIELDS, prev, cur)
                                  if a != b]))
        prev = cur
    return out


def fired_list(d):
    p = d._tc_player
    return list(p.log) if p is not None else []


# The fields NOTHING in the reference show authors — the three rings, the
# look engine, the palette rotator, the drop envelope and the hero dim.
GENERATIVE_ONLY = ("look", "palette", "mover_program", "laser_cue",
                   "led_program", "drop_phase", "drop_arc", "room_dim")


def _field_changes(rows, from_t, fields) -> dict:
    out, prev = {}, None
    for now, _pos, f in rows:
        cur = tuple(getattr(f, k) for k in fields)
        if prev is not None and now >= from_t:
            for k, a, b in zip(fields, prev, cur):
                if a != b:
                    out[k] = out.get(k, 0) + 1
        prev = cur
    return out


def group_15(g: Group) -> None:
    for authority in ("exclusive", "shared"):
        show = load_excl("auth_%s.timecode.json" % authority,
                         armed=True, authority=authority)
        lock = FakeLock(1000.0, 0.0)
        d = make_director(lock, [show])
        rows = run(d, lock, 1000.0, 30.0)
        hard = [r for r in rows if r[2].timecode == "HARD"]
        g.check(bool(hard), "%s: the show never reached LOCKED_HARD"
                % authority)
        if not hard:
            continue
        t0 = hard[0][0] + 0.05
        untraced = _untraced(rows, d, t0)
        # The show authors NO look, NO palette and NO program: every one of
        # these fields is the generative layer's own. Under exclusive
        # authority they must be frozen; under shared they are free, and
        # that difference is the whole measurement.
        gen = _field_changes(rows, t0, GENERATIVE_ONLY)
        if authority == "exclusive":
            g.check(not gen,
                    "L1: the generative layer must be INERT — the rings, the "
                    "look engine and the palette rotator moved %d time(s) "
                    "(%s). The diagnosis measured 4 heroes + 3 rotations "
                    "inside Angst's main drop alone."
                    % (sum(gen.values()),
                       ", ".join("%s x%d" % kv for kv in sorted(gen.items()))))
            g.check(not untraced,
                    "L1: every change of published room state must trace to "
                    "an authored cue — %d did not (%s)"
                    % (len(untraced),
                       "; ".join("%.2f %s" % (t, ",".join(k))
                                 for t, k in untraced[:5])))
            f = rows[-1][2]
            g.check(f.authority == "exclusive",
                    "the frame must publish the authority the room is under")
            g.check(d._tc_exclusive(),
                    "the Director must know it is conducting exclusively")
        else:
            g.check(bool(gen),
                    "the CONTROL failed: under `shared` authority the SAME "
                    "show must still let the rings and the look engine move "
                    "on their own clock, or the exclusive result proves "
                    "nothing")
    # ── the guards are individually reachable ────────────────────────
    show = load_excl("auth_exclusive.timecode.json", armed=True)
    lock = FakeLock(2000.0, 0.0)
    d = make_director(lock, [show])
    run(d, lock, 2000.0, 12.0)
    g.check(d._tc_exclusive(), "exclusive did not arm")
    g.check(d._hero_cue == "" and d._hero_room == 1.0,
            "the hero scheduler must be inert (it dimmed Angst's main drop "
            "to 40 %% four times, for 9.4 s of its loudest 35 s)")
    g.check(d._cer_stage in ("", "abort"),
            "the ceremony state machine must be inert, got %r" % d._cer_stage)
    cast = d._excl_cast
    g.check(len(cast) == 3 and d._frame.mover_program == cast[0]
            and d._frame.laser_cue == cast[1],
            "the three rings must be FROZEN to what the room was wearing "
            "when the author took the clock")
    # ── and it all comes back on the way out ─────────────────────────
    d._tc_exit("test release", 2100.0)
    g.check(not d._tc_exclusive() and d._excl_cast == (),
            "a show that ends must leave the room exactly as generative as "
            "it found it")

    # ── gate 7: a MOMENT IN FLIGHT does not survive the lock ─────────
    # THE FAILURE. The gate-7 panic run: PANIC released the lock at 190 s,
    # the generative room came back and fired a `heartbeat`, the operator
    # re-armed — and at 230.809 s, deep inside a re-established
    # LOCKED_HARD, the moment hit its own expiry and published
    # `moment heartbeat -> ""`. One unrequested state change under the
    # lock, from a clock started before the lock existed. Every guard was
    # already right and blind to it: they decide whether to START
    # something, and this had already started. So the BOUNDARY clears it.
    t_arm = None
    for authority in ("exclusive", "shared"):
        show = load_excl("auth_%s.timecode.json" % authority,
                         armed=True, authority=authority)
        base = 3000.0 if authority == "exclusive" else 4000.0
        # pass 1: when does this show arm? (deterministic fixture)
        lock0 = FakeLock(base, 0.0)
        probe = run(make_director(lock0, [show]), lock0, base, 30.0)
        hard = [r for r in probe if r[2].timecode == "HARD"]
        if not g.check(bool(hard), "%s: the re-lock probe never armed"
                       % authority):
            continue
        t_arm = hard[0][0]

        # pass 2: the same run, with a generative moment fired ONE SECOND
        # before the lock arms and still running when it does.
        lock = FakeLock(base, 0.0)
        d2 = make_director(lock, [show])
        shot = {}

        def poke(_i, now, _pos, dd, _t=t_arm, _shot=shot):
            if _shot or now < _t - 1.0 or dd._tc_state == "LOCKED_HARD":
                return
            # `call_response` is the injected FALLBACK moment - a real
            # generative name, and (unlike gate 7's `heartbeat`) one the
            # reference show never authors, so seeing it under the lock can
            # only mean the pre-lock clock survived.
            dd._moment = "call_response"
            dd._moment_t0 = now
            dd._moment_until = now + 40.0      # outlives the whole run
            _shot["t"] = now

        rows = run(d2, lock, base, 30.0, on_tick=poke)
        g.check(bool(shot), "%s: the moment was never injected" % authority)
        hard2 = [r for r in rows if r[2].timecode == "HARD"]
        if not g.check(bool(hard2), "%s: the injected run never armed"
                       % authority):
            continue
        first, moment0 = hard2[0][0], hard2[0][2].moment
        g.check(abs(first - shot.get("t", first) - 1.0) < 0.15,
                "%s: the moment was not fired ~1 s before the lock (%.3f s "
                "before)" % (authority, first - shot.get("t", first)))
        if authority == "exclusive":
            g.check(moment0 == "",
                    "L1: a generative moment (%r) was still on the wire on "
                    "the FIRST LOCKED_HARD frame. Under exclusive authority "
                    "the author owns the room from that frame, and this one "
                    "would have published its own expiry seconds later as an "
                    "unrequested change (gate 7: heartbeat -> none at 230.8 "
                    "after a panic + re-arm)." % (moment0,))
            g.check(d2._moment != "call_response",
                    "the Director is still holding the pre-lock moment %r"
                    % (d2._moment,))
            names = {r[2].moment for r in hard2}
            g.check("call_response" not in names,
                    "the pre-lock moment came back under the lock (%s)"
                    % sorted(n for n in names if n))
            g.check(not [t for t, k in _untraced(rows, d2, first + 0.05)
                         if "moment" in k],
                    "an unrequested `moment` change survived the lock")
        else:
            # the CONTROL: under `shared` the generative room is still a
            # room, so its moment keeps running and the exclusive result
            # is about authority, not about clearing state for its own sake
            g.check(moment0 == "call_response",
                    "the control failed: under `shared` authority a "
                    "generative moment must NOT be cancelled by the lock "
                    "(got %r)" % (moment0,))

    # every generative one-shot WITH A CLOCK, not just the moment
    show = load_excl("auth_exclusive.timecode.json", armed=True)
    d3 = make_director(FakeLock(5000.0, 0.0), [show])
    d3._moment, d3._moment_t0, d3._moment_until = "call_response", 1.0, 1e9
    d3._busk_moment_q = ("room_wave", 2, 1.0)
    d3._busk_gasp_arm = 1.0
    d3._hero_cue, d3._hero_room, d3._hero_phrase = "scissor", 0.4, 7
    d3._fallback_mark = 12.0
    d3._excl_cancel_generative(5000.0)
    for field, want in (("_moment", ""), ("_moment_t0", 0.0),
                        ("_moment_until", 0.0), ("_busk_moment_q", None),
                        ("_busk_gasp_arm", 0.0), ("_hero_cue", ""),
                        ("_hero_room", 1.0), ("_hero_phrase", -1),
                        ("_fallback_mark", None)):
        g.check(getattr(d3, field) == want,
                "the lock boundary left %s = %r, not %r (a generative "
                "one-shot with a clock of its own survives into the "
                "author's show)" % (field, getattr(d3, field), want))


# ══════════════════════════════════════════════════════════════════════
# group 16 — the 25 % bed, the triangle's dim, and the strobe exemption
# ══════════════════════════════════════════════════════════════════════
def group_16(g: Group) -> None:
    from show.director import DIM_SURFACES, SHOW_DIM_SURFACES
    g.check(tuple(DIM_SURFACES) == ("movers", "lasers", "ceiling"),
            "the OPERATOR's dim vocabulary is a frozen busk contract and "
            "must not grow: %r" % (DIM_SURFACES,))
    g.check("triangle" in SHOW_DIM_SURFACES,
            "the SHOW's dim surfaces must include the triangle")
    g.check("dim" in tc.TRACK_ACTIONS["triangle"]
            and tc.TRACK_ACTIONS["triangle"]["dim"]["state"],
            "`triangle.dim` must exist and be a STATE action, so it is "
            "re-asserted after a seek and handed back at show end")

    show = load_excl("auth_exclusive.timecode.json", armed=True)
    lock = FakeLock(3000.0, 0.0)
    d = make_director(lock, [show])
    rows = run(d, lock, 3000.0, 30.0)
    hard = [r for r in rows if r[2].timecode == "HARD"]
    g.check(bool(hard), "no hard lock")
    after = [r for r in rows if hard and r[0] > hard[0][0] + 0.2]
    g.check(all(abs(r[2].dim_movers - 0.25) < 1e-6 for r in after),
            "the movers must be held at 0.25 for the WHOLE show — they have "
            "no strobe exemption at all")
    g.check(all(abs(r[2].dim_triangle - 0.25) < 1e-6
                or r[2].dim_triangle == 1.0 for r in after),
            "the triangle must sit at the bed level except inside a "
            "strobe-class window")
    exempt = [r for r in after if r[2].dim_ceiling > 0.26]
    g.check(bool(exempt),
            "THE STROBE EXEMPTION never fired: a strobe-class ceiling event "
            "(strobe_wall / white_pop) must flash full out of the 25 % bed")
    cap = float(cfg.TIMECODE_STROBE_EXEMPT_MAX_S)
    span = sum(DT for r in after if r[2].dim_ceiling > 0.26)
    g.check(span <= cap * 40.0,
            "the exemption is time-capped so a 'strobe' held for a bar "
            "cannot become a dim excursion wearing a strobe's name "
            "(%.2f s over the show)" % span)
    g.check(all(abs(r[2].dim_ceiling - 0.25) < 1e-6 or r[2].dim_ceiling == 1.0
                for r in after),
            "the ceiling is either at the bed level or fully exempt — never "
            "at some third value nobody authored")

    # ── the accent LANES: two surfaces, one bar, coexisting ──────────
    lanes = [r[2].accents for r in after if len(r[2].accents) > 1]
    g.check(bool(lanes),
            "two accents on two surfaces must COEXIST — the diagnosis's root "
            "cause 7 was one `frame.moment` slot held for MOMENT_BARS")
    surf = {a[0] for row in lanes for a in row}
    g.check({"ceiling", "triangle"} & surf,
            "the accent lanes must name their own surfaces, got %r"
            % sorted(surf))

    # ── the soundserver wire ─────────────────────────────────────────
    import inspect
    import soundserver as ss
    src = inspect.getsource(ss.EffectRunner._apply_output_gain)
    g.check("_clip_gain(triangle)" in src and "self._triangle_dim" in src,
            "EffectRunner._apply_output_gain must fold the SHOW's "
            "dim_triangle in beside the operator's own slider")
    src2 = inspect.getsource(ss.EffectRunner.run)
    g.check("dim_triangle" in src2,
            "the effect loop must read ShowFrame.dim_triangle")

    # ── the pin is handed back at the end ────────────────────────────
    d._tc_exit("test release", 3100.0)
    g.check(abs(d._dims["triangle"] - 1.0) < 1e-6,
            "the triangle dim must be released with every other pin")


# ══════════════════════════════════════════════════════════════════════
# group 17 — THE LAW GATE (RL-BRIEF §1 L1-L16, §4.8)
# ══════════════════════════════════════════════════════════════════════
def _break(g, name, mutate, law, needle):
    """Load a deliberately broken variant and demand exactly that law fail."""
    body = excl_show(FIX.wav)
    mutate(body)
    try:
        show = tc.load_show(write_show(FIX.dir, "brk_%s.timecode.json" % name,
                                       body), expectations="off")
    except tc.TimecodeError as e:
        return g.check(needle.lower() in str(e).lower(),
                       "%s: refused at LOAD but for the wrong reason (%s)"
                       % (name, e))
    rep = tc.check_laws(show)
    hits = [r for r in rep.failures if r.law.startswith(law)
            and needle.lower() in r.detail.lower()]
    return g.check(bool(hits),
                   "%s: the gate did not catch it. %s rows: %s"
                   % (name, law, " | ".join(r.detail[:90]
                                            for r in rep.failures) or "none"))


def group_17(g: Group) -> None:
    show = load_excl("laws.timecode.json")
    rep = tc.check_laws(show)
    g.check(rep.ok,
            "the reference show must CLEAR every computable law row; it "
            "failed %d: %s" % (len(rep.failures),
                               " | ".join("%s %s" % (r.law, r.detail[:100])
                                          for r in rep.failures)))
    laws = {r.law for r in rep.rows}
    for want in ("L1", "L2", "L3", "L4", "L5", "L6", "L7a", "L7b", "L7c",
                 "L7d", "L8", "L9", "L10", "L11", "L12", "L13", "L14",
                 "L15"):
        g.check(want in laws, "the report never computes %s" % want)
    g.check(all(r.detail for r in rep.rows),
            "every law row must report the NUMBER that decided it")

    # ── each regression the diagnosis named, made impossible ─────────
    def dim_low(b):
        b["cues"].append({"at": {"bar": 2}, "label": "half", "track":
                          "lasers", "action": "dim", "params": {"level": 0.5}})
    _break(g, "laser_dim", dim_low, "L3", "below 1.0")

    def ceremony(b):
        b["cues"].append({"at": {"bar": 6}, "label": "slam", "track":
                          "ceremony", "action": "drop", "params":
                          {"arc": "chase"}})
    _break(g, "ceremony", ceremony, "L1", "ceremony.drop")

    def registry_cue(b):
        b["cues"].append({"at": {"bar": 6}, "label": "pin", "track": "lasers",
                          "action": "cue", "params": {"name": "ambient_lines"}})
    _break(g, "registry_cue", registry_cue, "L1", "registry cue name")

    def dead_moment(b):
        b["cues"].append({"at": {"bar": 6, "beat16": 4}, "label": "whip",
                          "track": "accent", "action": "hit",
                          "params": {"moment": "beam_whip",
                                     "surfaces": ["lasers"], "dur_ms": 100},
                          "section": "D1", "rank": 1})
    _break(g, "dead_moment", dead_moment, "L11", "does not read")

    def unverified(b):
        b["cues"].append({"at": {"bar": 6, "beat16": 8}, "label": "cone",
                          "track": "lasers", "action": "state",
                          "params": {"unit": "both", "pattern": "cone"},
                          "section": "D1", "rank": 1})
    # WHICH names are unverified is a fact about the room's bench session,
    # not about the gate: the 2026-08-21 bench measured the circle, so the
    # cone is legitimately unlocked here and a show may author it. The row
    # under test is "does L11 refuse an UNVERIFIED byte", so it locks one
    # name for the duration through LASER_BENCH_VERIFIED — the documented
    # data door, highest precedence — and puts the room back afterwards.
    _old_ov = getattr(cfg, "LASER_BENCH_VERIFIED", {})
    _ov = dict(_old_ov or {})
    _ov["patterns"] = dict(_ov.get("patterns") or {}, cone=False)
    cfg.LASER_BENCH_VERIFIED = _ov
    try:
        _break(g, "unverified", unverified, "L11", "unverified")
    finally:
        cfg.LASER_BENCH_VERIFIED = _old_ov

    def bed_over(b):
        b["cues"].append({"at": {"bar": 6}, "label": "bright", "track":
                          "movers", "action": "dim", "params": {"level": 1.0},
                          "section": "D1", "rank": 1})
    _break(g, "bed", bed_over, "L12", "above 0.25")

    def hold_forever(b):
        b["cues"] = [c for c in b["cues"]
                     if not (c["track"] == "lasers" and c["action"] == "state"
                             and c["at"].get("bar", -1) in (11, 13, 15, 16))]
    _break(g, "statement_hold", hold_forever, "L6", "bars at")

    def short_event(b):
        b["cues"].append({"at": {"bar": 6}, "label": "flicker", "track":
                          "lasers", "action": "step",
                          "params": {"dim": "size", "value": 0.5,
                                     "dur_ms": 20},
                          "section": "D1", "rank": 1})
    _break(g, "min_event", short_event, "L13", "below 50 ms")

    def no_void(b):
        b["cues"] = [c for c in b["cues"] if "void" not in c["label"]]
    _break(g, "void", no_void, "L8", "void")

    def overlap(b):
        b["cues"].append({"at": {"bar": 6}, "label": "second size", "track":
                          "lasers", "action": "step",
                          "params": {"dim": "size", "value": 0.4,
                                     "dur_ms": 400},
                          "section": "D1", "rank": 1})
    _break(g, "overlap", overlap, "L5", "overlap")

    def budget(b):
        b["strobe_budget_s"] = 0.2
    _break(g, "strobe_budget", budget, "L13", "budget")

    # ── whatever is SHIPPED still loads, and the registry still works ──
    #
    # This used to also assert `all(s.authority == "shared")` and then run
    # the gate over the shipped Overthinker file, expecting the v1.x
    # faults. Both were hostages to a directory the CHOREOGRAPHERS own: the
    # moment an authored v2.0 show lands there, a green engine reports a
    # red suite for a reason that has nothing to do with the engine. What
    # the check MEANT — "the gate still names the diagnosis's own
    # regressions on a v1.x-shaped show" — is now asserted against a frozen
    # fixture written right here, which no other team can move.
    shows, errors = tc.load_registry(tc.shows_dir())
    g.check(not errors,
            "every shipped show must keep loading under v2.0: %s"
            % "; ".join(errors))
    v1 = excl_show(FIX.wav, authority="shared")
    for k, c in enumerate(v1["cues"]):
        # the pin the diagnosis measured: `lasers.dim` used as a level
        if c.get("track") == "lasers" and c.get("action") == "dim":
            c["params"]["level"] = 0.5
    # ... and one statement pinned across the whole show with no release
    v1["cues"] = [c for c in v1["cues"]
                  if not (c.get("track") == "lasers"
                          and c.get("action") == "state"
                          and float(c["at"].get("bar", 0)) > 1)]
    r = tc.check_laws(tc.load_show(
        write_show(FIX.dir, "v1x.timecode.json", v1), expectations="off"))
    names = {x.law + " " + x.name for x in r.failures}
    g.check(any(n.startswith("L3") for n in names)
            and any(n.startswith("L6") for n in names),
            "the gate must NAME the v1.x regressions the diagnosis measured "
            "(the laser dims below 1.0, the statement held with no release): "
            "%r" % sorted(names))


# ══════════════════════════════════════════════════════════════════════
# group 18 — end to end: expand -> validate -> the real Director -> the
#            ShowFrame schedule, with the timing to prove it
# ══════════════════════════════════════════════════════════════════════
def group_18(g: Group) -> None:
    show = load_excl("auth_exclusive.timecode.json", armed=True)
    show, warns = tc.validate_file(show.path)
    g.check(show.laws is not None and show.laws.ok,
            "validate_file must run the gate and pass: %s"
            % " | ".join(r.detail[:90] for r in (show.laws.failures
                                                 if show.laws else [])))
    lock = FakeLock(4000.0, 0.0)
    d = make_director(lock, [show])
    rows = run(d, lock, 4000.0, 36.5)
    hard = [r for r in rows if r[2].timecode == "HARD"]
    g.check(bool(hard), "the exclusive show never armed")
    if not hard:
        return
    t_arm = hard[0][0]

    # ── every expanded event after the arm was dispatched, on time ───
    fired_rec = {r.i: r for r in real_cues(d)}
    due = [c for c in show.cues if c.t_s >= (hard[0][1] + 0.30)]
    missed = [c for c in due if c.i not in fired_rec]
    g.check(not missed,
            "%d of %d expanded events after the lock never dispatched (first: "
            "%s at %.3f s)" % (len(missed), len(due),
                               missed[0].label if missed else "",
                               missed[0].t_s if missed else -1))
    err = [abs(fired_rec[c.i].error_s - c.delay_s) for c in due
           if c.i in fired_rec]
    g.check(err and max(err) <= DT + 1e-6,
            "every expanded event must land within one Director frame of its "
            "authored instant (worst %.4f s)" % (max(err) if err else -1))

    # ── the schedule reached the frame, and it is the right one ──────
    live = [r for r in rows if r[0] > t_arm + 0.1]
    g.check(all(r[2].laser_schedule is show.schedule for r in live),
            "the ShowFrame must publish the show's LaserSchedule while the "
            "lock is hard")
    g.check(all(r[2].song_pos_s >= 0.0 for r in live),
            "song_pos_s must be published every tick under LOCKED_HARD — it "
            "is what lets a 40 Hz surface evaluate the schedule at frame "
            "precision")
    worst = max(abs(r[2].song_pos_s - r[1]) for r in live)
    g.check(worst < 0.05,
            "the published position must track the real one (worst %.4f s)"
            % worst)
    # a laser step is reachable FROM the frame, at the instant it is due
    row = next(r for r in live if r[1] > 10.5)
    sch = row[2].laser_schedule
    at = row[2].song_pos_s + sch.lead_s
    g.check(sch.index_at(at) > 0 and sch.window(at, at + 0.5),
            "the schedule must resolve events ahead of the published "
            "position plus its own lead")

    # ── nothing fired before the lock ────────────────────────────────
    early = [r for r in real_cues(d) if r.pos < hard[0][1] - 0.05]
    g.check(not early,
            "%d cue(s) fired on an unproven position" % len(early))

    # ── the impact ordering fix (RL-diagnosis §4) ────────────────────
    imp = [c for c in show.cues if c.impact]
    g.check(bool(imp), "the show authors no impact instant")
    for c in imp[:2]:
        same = [o for o in show.cues
                if o.is_state and abs(o.t_s - c.t_s) <= 0.030]
        g.check(all(o.delay_s > 0.0 for o in same),
                "a state cue sharing an instant with an impact must dispatch "
                "AFTER it (the one-frame glitch at 181.32 / 78.17): %r"
                % [(o.label, o.delay_s) for o in same if o.delay_s <= 0.0])
        for o in same:
            rec = fired_rec.get(o.i)
            imp_rec = fired_rec.get(c.i)
            if rec and imp_rec:
                g.check(rec.pos >= imp_rec.pos,
                        "%r landed before the impact it should follow"
                        % o.label)

    # ── the gate budget was priced correctly: no degradations ────────
    g.check(rows[-1][2].laser_gate_refused == 0,
            "a show whose strobe budget the validator priced must render 0 "
            "refused gate steps, got %d" % rows[-1][2].laser_gate_refused)

    # ── and the cue sheet still reads as a human wrote it ────────────
    md = tc.cue_sheet_md(show, warns)
    g.check("authority | exclusive" in md and "## Sections" in md
            and "The law gate" in md,
            "the cue sheet must carry the v2.0 header, the sections and the "
            "law verdict")
    g.check(md.count("| lasers | pattern |") >= 2,
            "the cue sheet prints the AUTHORED list, containers and all")


# ══════════════════════════════════════════════════════════════════════
# group 19 — v2.0 the STROBE METER the gate actually reads, the counter
#            that actually degrades, and L7b re-priced
#            (logs/gate/engine_integration.json open issues 1, 2, 3, 4, 7, 8)
# ══════════════════════════════════════════════════════════════════════
def _run_budget(name: str, budget: float):
    """The reference show at one header budget, through the REAL Director."""
    show = load_excl(name, armed=True, strobe_budget_s=budget)
    lock = FakeLock(4000.0, 0.0)
    d = make_director(lock, [show])
    rows = run(d, lock, 4000.0, 36.5)
    return show, d, rows


def group_19(g: Group) -> None:
    # ══ the METER: priced == metered ═════════════════════════════════
    #
    # The integration probe measured the defect: the meter took its budget
    # from the genre profile (8 s) instead of the header, and kept billing
    # GENERATIVE licensed windows while the generative layer was inert, so
    # `_strobe_used` climbed ~1 s/s, hit the budget five seconds into DROP
    # 2 and refused 55 of 61 authored gate steps.
    show, d, rows = _run_budget("meter_ok.timecode.json", 12.0)
    gate_s = sum(e.dur_s for e in show.expanded
                 if e.track == "lasers" and e.dim == "gate")
    g.check(d._tc_state == "LOCKED_HARD" and d._tc_excl,
            "the exclusive show never took the clock")
    g.check(gate_s > 1.0, "the reference show authors no gate time to meter")
    g.check(abs(d._strobe_used - gate_s) < 1e-6,
            "under exclusive authority the meter must bill EXACTLY the "
            "authored gate windows L13 prices — priced %.4f s, metered "
            "%.4f s" % (gate_s, d._strobe_used))
    g.check(abs(d._strobe_left - (12.0 - gate_s)) < 1e-6,
            "the published remaining budget must be the HEADER's budget "
            "minus what the show spent (%.4f, expected %.4f)"
            % (d._strobe_left, 12.0 - gate_s))
    g.check(d._profile.strobe_budget_s != 12.0,
            "this check is only meaningful while the profile's budget "
            "differs from the header's (profile %.2f)"
            % d._profile.strobe_budget_s)
    g.check(abs(rows[-1][2].strobe_budget_left - d._strobe_left) < 1e-6,
            "the frame must publish the meter the DMX layer reads")
    g.check(d._tc_gate_refused == 0 and rows[-1][2].laser_gate_refused == 0,
            "a show INSIDE its priced budget must render 0 refusals, got "
            "%d dispatch / %d published"
            % (d._tc_gate_refused, rows[-1][2].laser_gate_refused))

    # ── ... and one OVER budget still degrades, on the same path ─────
    tiny = 0.5
    show2, d2, rows2 = _run_budget("meter_tight.timecode.json", tiny)
    g.check(d2._tc_gate_refused > 0,
            "a show priced over its budget (%.2f s authored against %.2f s) "
            "must still be refused and degraded — the meter is not a "
            "rubber stamp" % (gate_s, tiny))
    g.check(d2._strobe_used <= tiny + 1e-6,
            "the meter must stop billing at the budget (%.4f > %.2f)"
            % (d2._strobe_used, tiny))
    g.check(rows2[-1][2].strobe_budget_left == 0.0,
            "an exhausted budget publishes 0.0, which is what "
            "dmx.laser._strobe_grant reads to refuse")
    steps2 = [r for r in real_cues(d2) if r.track == "lasers"]
    g.check(len(steps2) >= len([r for r in real_cues(d) if r.track ==
                                "lasers"]) - 1,
            "a refused gate DEGRADES, it never silences: the same number of "
            "laser steps must still dispatch (%d vs %d)"
            % (len(steps2), len([r for r in real_cues(d)
                                 if r.track == "lasers"])))
    rep2 = tc.check_laws(show2)
    g.check(any(r.law == "L13" and "budget" in r.name for r in rep2.failures),
            "the validator must FAIL the same show it made the room refuse "
            "— pricing and metering are one number")

    # ── the generative windows are not billed while the layer is inert ─
    #    with the control: the same tick under `shared` DOES bill. Without
    #    the control a zero proves nothing.
    st_audio = audio(4000.0, 20.0, 0)
    d._look, d._beat_reliable = "lift", True
    d._tl_level, d._tl_bars_to_drop = 2, 0.25
    d._bar_in_phrase, d._phrase_bars = 3, 4
    for excl, want in ((True, 0.0), (False, DT)):
        d._tc_excl = excl
        d._update_strobe_budget(st_audio, 4040.0, DT, "hit")   # settle the key
        before = d._strobe_used
        d._update_strobe_budget(st_audio, 4040.0 + DT, DT, "hit")
        moved = d._strobe_used - before
        g.check(abs(moved - want) < 1e-6,
                "a licensed GENERATIVE window (drop `hit`, look `lift`, "
                "bars_to_drop 0.25) must bill %.4f s under %s authority, "
                "billed %.4f"
                % (want, "exclusive" if excl else "shared", moved))
    d._tc_excl = True

    # ══ the two counters (open issue 7) ══════════════════════════════
    #
    # The Director's branch refuses at DISPATCH and renders nothing; the
    # size stab is produced in the DMX thread by
    # AuthoredLaserCue._bill_refusal. The frame publishes THAT layer's
    # number whenever that layer is running, and falls back to the
    # dispatcher's when it is not — a counter that is structurally 0
    # would make "a valid show renders 0" a statement about nothing.
    from dmx import laser_authored as la
    st = la.STATS
    keep = dict(st)
    try:
        st["frames"] += 100
        st["gate_refused"] += 7
        d2._tc_gate_stat0 = (keep["gate_refused"], keep["frames"])
        g.check(d2._tc_gate_refused_rendered() == 7,
                "the frame must publish the RENDERING layer's refusal count "
                "(got %d, expected 7)" % d2._tc_gate_refused_rendered())
        st["frames"] = keep["frames"]
        g.check(d2._tc_gate_refused_rendered() == d2._tc_gate_refused,
                "with the DMX layer not rendering, the frame must fall back "
                "to the dispatch count instead of a structural 0")
    finally:
        st.clear()
        st.update(keep)
    ts = d2.timecode_state()
    g.check("gate_refused" in ts and "gate_refused_dispatch" in ts,
            "timecode_state must carry BOTH numbers, named for what they "
            "are: %r" % sorted(ts))

    # ══ the HARD ceilings are untouched by any of this ═══════════════
    #
    # The budget prices how much of a rate a show may spend. It can never
    # raise one. Driven here the way the G1 attack drives it — on() toggled
    # every frame — with an enormous header budget published.
    from dmx.laser import ZQ03251Laser
    las = ZQ03251Laser(name="ceil", universe=0, addr=1, mirror=False)
    buf = {0: bytearray(512)}
    rises, prev = 0, 0
    for i in range(80):                       # 2 s at 40 fps
        las.set_gate(True, False, 1.0)
        las.on(i % 2 == 0)
        las.blit(buf)
        cur = int(buf[0][las.addr - 1 + las.SWITCH])
        if cur > 9 >= prev:
            rises += 1
        prev = cur
    # the 10 Hz house rule, hard-coded in dmx.laser (config may only LOWER
    # it): <= 10 RISES per second is what "10 Hz" names.
    hz = min(10.0, float(getattr(cfg, "LASER_EDGE_MAX_HZ", 10.0)))
    g.check(0 < rises <= 2.0 * hz + 1,
            "the CH1 gate-cycle ceiling lives in the FIXTURE and must bind "
            "whatever the show's budget says: %d rises in 2 s against a "
            "%.0f Hz house rule" % (rises, hz))

    # ══ L7b RE-PRICED (open issue 2) ═════════════════════════════════
    #
    # L5 (>= 90 % of onsets answered within 1/32) and L7b as written
    # (modal gap <= 35 % on the MERGED 1/16 timeline) are arithmetically
    # unsatisfiable together on music at 18.6 onsets/bar. L7b now measures
    # each ONSET-DERIVED lane against the onset lane it answers.
    laws = tc.check_laws(load_excl("laws.timecode.json"))
    rows7 = {r.name: r for r in laws.rows if r.law.startswith("L7b")}
    g.check(any("per lane" in n for n in rows7),
            "L7b must be the per-lane row now: %r" % sorted(rows7))
    g.check(any("one rhythm" in n for n in rows7),
            "L7b2 (no two lanes running one rhythm) is missing")
    g.check(all(r.ok for r in rows7.values()),
            "the reference show has NO onset annex, so L7b must run the "
            "v1.x law verbatim and pass: %s"
            % " | ".join(r.detail[:80] for r in rows7.values() if not r.ok))

    # a metronome lane still fails, exactly as before — the re-pricing
    # relaxed the reference, not the rule
    def metronome(b):
        b["cues"].append({
            "at": {"bar": 5}, "label": "metronome", "track": "lasers",
            "action": "pattern", "section": "D1", "rank": 1,
            "params": {"len_bars": 1, "repeat": 6, "grid": 16,
                       "lanes": {"y": {"unit": "both", "range": [0.4, 0.7],
                                       "steps": "8...8...8...8..."}}}})
    _break(g, "metronome", metronome, "L7b", "modal gap")

    # ══ the dry-render sees the STATEMENT IN FORCE (open issue 3) ════
    #
    # `spin` owns CH10. An `angle` step authored AFTER a spin statement has
    # no byte to move — and the old dedupe, keyed on (dim, value-class),
    # rendered only the FIRST angle event of the whole show, so the gate
    # never asked.
    def captured_angle(b):
        b["cues"].append({
            "at": {"bar": 5}, "label": "spin owns CH10", "track": "lasers",
            "action": "state", "section": "D1", "rank": 1,
            "params": {"unit": "both", "spin": {"v": 0.2, "ccw": False}}})
        b["cues"].append({
            "at": {"bar": 7, "beat16": 4}, "label": "angle under the spin",
            "track": "lasers", "action": "step", "section": "D1", "rank": 1,
            "params": {"dim": "angle", "value": 0.22, "dur_ms": 200}})
    _break(g, "captured_angle", captured_angle, "L11", "angle")

    # ══ a chop inside authored darkness is NAMED (open issue 4) ══════
    dark = excl_show(FIX.wav)
    dark["cues"].append({
        "at": {"bar": 6}, "label": "void", "track": "lasers",
        "action": "step", "section": "D1", "rank": 1,
        "params": {"dim": "lit", "value": 0, "dur_ms": 600}})
    dark["cues"].append({
        "at": {"bar": 6, "beat16": 2}, "label": "chop inside the void",
        "track": "lasers", "action": "step", "section": "D1", "rank": 1,
        "params": {"dim": "gate", "value": "chop", "dur_ms": 60}})
    rep = tc.check_laws(tc.load_show(
        write_show(FIX.dir, "dark.timecode.json", dark), expectations="off"))
    lost = [r for r in rep.rows if "authored darkness" in r.name]
    g.check(len(lost) == 1 and not lost[0].ok
            and lost[0].severity == "warn",
            "a gate chop inside an authored dark window must be a WARNING "
            "row: %r" % [(r.name, r.ok, r.severity) for r in lost])
    g.check(lost and "chop" in lost[0].detail
            and re.search(r"at \d+\.\d{3} s inside", lost[0].detail),
            "... reported WITH its instant: %r"
            % (lost[0].detail if lost else ""))
    clean = tc.check_laws(load_excl("laws.timecode.json"))
    g.check(all(r.ok for r in clean.rows if "authored darkness" in r.name),
            "... and silent on a show whose chops all land on a lit unit")

    # ══ the CANON boundary, measured on the integration probe ════════
    #
    # Under `symmetry: canon` the delayed unit evaluates the schedule at
    # `pos - canon_offset`; when the statement ends, that position jumps
    # the offset in one frame and steps over everything authored into it.
    # The probe's R chop at 213.194 s put no byte on the wire although
    # dmx.laser_authored refused nothing.
    canon = excl_show(FIX.wav)
    canon["cues"].append({
        "at": {"bar": 6}, "label": "canon opens", "track": "lasers",
        "action": "state", "section": "D1", "rank": 1,
        "params": {"unit": "both", "symmetry": "canon",
                   "canon_offset": "1/8"}})
    canon["cues"].append({
        "at": {"bar": 8}, "label": "canon closes", "track": "lasers",
        "action": "state", "section": "D1", "rank": 1,
        "params": {"unit": "both", "symmetry": "mirror"}})
    # The template's own `carrier B` (unison, bar 7) closes the canon window
    # at bar 7, not at `canon closes` (bar 8): the R chop must sit in the
    # last offset BEFORE bar 7. (Until revise_ot_v22 the row was tripped by
    # the old two-op `wipe_through`'s R ramp steps at bar 6.75-7.0 instead,
    # and the chop authored at bar 7.94 was never inside any window.)
    canon["cues"].append({
        "at": {"bar": 6, "beat16": 15}, "label": "into the jump",
        "track": "lasers", "action": "step", "unit": "R",
        "section": "D1", "rank": 1,
        "params": {"dim": "gate", "value": "chop", "unit": "R",
                   "dur_ms": 60}})
    rep = tc.check_laws(tc.load_show(
        write_show(FIX.dir, "canon.timecode.json", canon), expectations="off"))
    jump = [r for r in rep.rows if "canon boundary" in r.name]
    g.check(len(jump) == 1 and not jump[0].ok and jump[0].severity == "warn",
            "an excursion authored into the canon jump must be a WARNING "
            "row: %r" % [(r.name, r.ok) for r in jump])
    g.check(jump and "on R at" in jump[0].detail,
            "... naming the unit and the instant: %r"
            % (jump[0].detail if jump else ""))
    g.check(all(r.ok for r in clean.rows if "canon boundary" in r.name),
            "... and silent on the reference show, which authors nothing "
            "into a canon jump")

    # ══ `cross` reads the parameter it declares (open issue 8) ═══════
    for frames, want in ((4, 4), (9, 9)):
        p = write_show(FIX.dir, "cross_%d.timecode.json" % frames, {
            **show_dict(FIX.wav, cues=[], confirm_n=1, anchors=(4.0,)),
            "cues": [x_cue({"bar": 1}, "cross", "lasers", "gesture",
                           {"kind": "cross", "frames": frames})]})
        evs = [e for e in tc.load_show(p, expectations="off").expanded
               if e.dim == "x"]
        g.check(evs and all(abs(e.dur_s - want * tc.frame_s()) < 1e-9
                            for e in evs),
                "`cross` declares `frames` in `reads`, so both ops must use "
                "it: frames=%d should give %.3f s events, got %r"
                % (frames, want * tc.frame_s(),
                   sorted({round(e.dur_s, 4) for e in evs})))



# ══════════════════════════════════════════════════════════════════════
# group 20 — the FAN BOUNCE (G13) and the DYNAMIC-RANGE rows (L17/L18)
# ══════════════════════════════════════════════════════════════════════
#
# The user, 2026-08-22: "try experimenting with bouncing fans up and down
# quickly for pulsations/beats for edm", and — the half this group exists
# to MEASURE — "the lasers should be somewhat de-emphasized during other
# parts of the show ... then the bright fans, beams, chops and scanning
# come during the drops."
#
# So: the bounce must put a BYTE on CH14 on every step of a 24-byte band
# (the failure mode `beam_whip` had, one dimension over), it must survive
# every symmetry mode per unit (Y is the one dimension the pair rule does
# NOT touch — proved here, not assumed), and the contrast between the
# drops and everything else must be a number the gate prints.
def _fb_show(name, gestures, *, y=0.60, pattern="fan", symmetry="mirror",
             size=0.5, sections=None, extra=(), bpm=None):
    """A minimal exclusive show: arm, pin, ONE statement, then gestures."""
    kw = {"bpm": bpm} if bpm else {}
    body = show_dict(FIX.wav, confirm_n=1, anchors=(4.0,), cues=[], **kw)
    body["laser_palettes"] = {"p": {"c1": "red", "c2": "blue"}}
    cues = [
        x_cue({"bar": 0}, "arm", "lasers", "arm", {"on": True}),
        x_cue({"bar": 0}, "pin", "lasers", "dim", {"level": 1.0}),
        x_cue({"bar": 1}, "statement", "lasers", "state",
              {"unit": "both", "lit": True, "pattern": pattern,
               "color": "c1", "size": size, "x": 0.5, "y": y, "angle": 0.0,
               "symmetry": symmetry, "palette": "p"}),
    ]
    for k, params in enumerate(gestures):
        cues.append(x_cue({"bar": 3 + k}, "bounce %d" % k, "lasers",
                          "gesture", dict(params)))
    cues.extend(extra)
    body["cues"] = cues
    if sections is not None:
        body["sections"] = sections
    return tc.load_show(write_show(FIX.dir, name, body), expectations="off")


def _row(rep, law, needle):
    for r in rep.rows:
        if r.law == law and needle in r.name:
            return r
    return None


def _params_used(spec) -> set:
    """Every `$param` an op actually consumes ($state.* is the STATEMENT,
    not a parameter)."""
    out = set()

    def walk(v):
        if isinstance(v, str):
            s = v
            if s[:1] in "+-" and s[1:2] == "$":
                s = s[1:]
            if s.startswith("$") and not s.startswith("$state."):
                out.add(s[1:])
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, (list, tuple)):
            for x in v:
                walk(x)

    walk(spec.get("ops"))
    return out


def group_20(g: Group) -> None:
    reg = tc.gesture_registry()
    band = (int(cfg.LASER_Y_MIN), int(cfg.LASER_Y_MAX))
    span = band[1] - band[0]

    # ══ 1. `reads` is EXACTLY what the ops consume, for every macro ══
    # The `cross` bug (open issue 8) was a declared parameter no op read;
    # its mirror image is an op reading a parameter `reads` never names,
    # which _check_gesture then refuses at LOAD. Both are one property.
    for kind in sorted(reg):
        spec = reg[kind] or {}
        reads, used = set(spec.get("reads") or ()), _params_used(spec)
        g.check(used <= reads,
                "gesture %r: its ops read %s, which `reads` does not "
                "declare — the cue would be refused at load"
                % (kind, sorted(used - reads)))
        g.check(reads <= used,
                "gesture %r: `reads` declares %s that no op consumes — that "
                "is the `cross` bug (a parameter the macro ignores is a note "
                "that never lands)" % (kind, sorted(reads - used)))
        g.check(set(spec.get("defaults") or ()) == reads,
                "gesture %r: `defaults` %s must cover exactly `reads` %s"
                % (kind, sorted(spec.get("defaults") or ()), sorted(reads)))
    for kind in ("fan_bounce", "fan_bounce_x4"):
        g.check(kind in reg, "the registry is missing %r" % kind)

    # ══ 2. the bounce RENDERS BYTES on a real ZQ03251Laser ═══════════
    from dmx.laser import ZQ03251Laser
    las = ZQ03251Laser(name="g20", universe=0, addr=1)

    def ch14(y):
        las.pos(0.5, float(y))
        return las.ch[las.POS_Y]

    show = _fb_show("g20_default.timecode.json", [{"kind": "fan_bounce"}])
    ys = [e for e in show.expanded if e.dim == "y"]
    ys.sort(key=lambda e: e.t_s)
    g.check(len(ys) >= 4, "fan_bounce must expand to its `steps` y events "
                          "(got %d)" % len(ys))
    bytes_ = [ch14(e.value) for e in ys]
    moved = [abs(bytes_[k] - bytes_[k - 1]) for k in range(1, len(bytes_))]
    g.check(moved and min(moved) >= 1,
            "every step of the bounce must move >= 1 byte of CH14 on the "
            "real fixture — the whole band is %d bytes, so a `steps` above "
            "the amplitude renders nothing: %r" % (span, bytes_))
    g.check(bytes_[0] == ch14(0.20) and bytes_[-1] == ch14(0.60),
            "the bounce SNAPS to `to` and climbs back to the statement's "
            "own y: CH14 %d..%d, wanted %d..%d"
            % (bytes_[0], bytes_[-1], ch14(0.20), ch14(0.60)))
    g.check(len([e for e in ys if e.counts]) == 1,
            "one bounce is ONE counted event (RL-BRIEF §5.1: a sweep counts "
            "once) — got %d" % len([e for e in ys if e.counts]))
    gaps = [ys[k].t_s - ys[k - 1].t_s for k in range(1, len(ys))]
    g.check(min(gaps) >= tc.frame_s() - 1e-9,
            "two y steps inside one DMX frame: one of them never reaches "
            "the wire (%.1f ms apart, a frame is %.1f ms)"
            % (1000.0 * min(gaps), 1000.0 * tc.frame_s()))
    rep = tc.check_laws(show)
    for needle in ("stays in the CH14 band", "excursion moves CH14",
                   "y step moves a byte", "one DMX frame apart",
                   "measured ladder", "pump the extent cap"):
        r = _row(rep, "L18", needle)
        g.check(r is not None and r.ok,
                "the default bounce must clear L18 %r: %s"
                % (needle, "missing" if r is None else r.detail[:120]))

    # ══ 3. AMPLITUDE is a parameter, and it is monotone in bytes ═════
    amps, floors = [], []
    for to in (0.45, 0.20, 0.00):
        s = _fb_show("g20_amp_%d.timecode.json" % int(100 * to),
                     [{"kind": "fan_bounce", "to": to, "beats": 0.5,
                       "steps": 4}])
        bs = [ch14(e.value) for e in sorted(
            (e for e in s.expanded if e.dim == "y"), key=lambda e: e.t_s)]
        amps.append(max(bs) - min(bs))
        floors.append(min(bs))
    g.check(amps == sorted(amps) and amps[0] < amps[-1],
            "a deeper `to` must be a bigger bounce in BYTES: %r" % (amps,))
    g.check(floors[-1] == band[0],
            "to: 0.0 must aim at the very bottom of the calibrated band "
            "(CH14 %d, wanted %d) - `0 = down` is the whole point of the "
            "user's two floor edits on 2026-08-21"
            % (floors[-1], band[0]))

    # ══ 4. BAND SAFETY: a bounce out of the band is an ERROR ═════════
    s = _fb_show("g20_band.timecode.json",
                 [{"kind": "fan_bounce", "to": -0.35, "beats": 0.5}])
    r = _row(tc.check_laws(s), "L18", "stays in the CH14 band")
    g.check(r is not None and not r.ok and r.severity == "error",
            "a bounce reaching y -0.35 must FAIL the band row (CH14 is "
            "clamped at the setter and again at blit(), so it is a flat "
            "spot at the rail, not a bigger bounce): %r"
            % ((None if r is None else (r.ok, r.severity)),))

    # ══ 5. a bounce with more steps than bytes is caught ═════════════
    s = _fb_show("g20_dead.timecode.json",
                 [{"kind": "fan_bounce", "to": 0.55, "beats": 0.5,
                   "steps": 12}])
    r = _row(tc.check_laws(s), "L18", "y step moves a byte")
    g.check(r is not None and not r.ok,
            "12 steps across a 1-byte amplitude must be reported: %s"
            % ("missing" if r is None else r.detail[:120]))
    s = _fb_show("g20_slow.timecode.json",
                 [{"kind": "fan_bounce", "to": 0.50, "beats": 8.0,
                   "steps": 3}])
    r = _row(tc.check_laws(s), "L18", "measured ladder")
    g.check(r is not None and not r.ok and "usable from" in r.detail,
            "a slow y drift must be reported against the recal ladder — Y "
            "is CHOPPY at the slow end, which is the whole argument for the "
            "bounce: %s" % ("missing" if r is None else r.detail[:120]))

    # ══ 6. per unit, under EVERY symmetry — Y has no pair rule ═══════
    # dmx.laser_authored._render_unit passes x through sym_pair_x and angle
    # through sym_pair_angle and writes y straight into pos_room. So the
    # revise_ot_v22 P0-1 refusal does not apply to y, and a `unit: "L"`
    # bounce is room space everywhere. The contrast case proves the
    # refusal is still armed on the dimensions that DO need it.
    for sym in ("mirror", "unison", "opposed", "crossed", "canon",
                "solo_L", "solo_R"):
        s = _fb_show("g20_sym.timecode.json",
                     [{"kind": "fan_bounce", "unit": "L"}], symmetry=sym)
        got = [e for e in s.expanded if e.dim == "y"]
        g.check(got and {e.unit for e in got} == {"L"},
                "a per-unit fan_bounce must expand under symmetry %r (Y is "
                "not passed through the pair rule): %r"
                % (sym, sorted({e.unit for e in got})))
    body = show_dict(FIX.wav, confirm_n=1, anchors=(4.0,), cues=[])
    body["cues"] = [
        x_cue({"bar": 1}, "st", "lasers", "state",
              {"unit": "both", "lit": True, "pattern": "fan", "x": 0.5,
               "y": 0.6, "symmetry": "mirror"}),
        x_cue({"bar": 2}, "split", "lasers", "gesture",
              {"kind": "split", "beats": 1.0, "span": 0.3})]
    g.raises(lambda: tc.load_show(
        write_show(FIX.dir, "g20_splitref.timecode.json", body),
        expectations="off"),
        "room space", "a per-unit X op under `mirror` (the trap Y does "
                      "NOT have) must still be refused")

    # ══ 7. fan_bounce_x4 is four bounces, priced one run at a time ═══
    s = _fb_show("g20_x4.timecode.json", [{"kind": "fan_bounce_x4"}])
    ev = sorted((e for e in s.expanded if e.dim == "y"), key=lambda e: e.t_s)
    g.check(len([e for e in ev if e.counts]) == 4,
            "fan_bounce_x4 must be FOUR counted events, one per beat (got "
            "%d)" % len([e for e in ev if e.counts]))
    starts = [e.t_s for e in ev if e.counts]
    g.check(all(abs((starts[k] - starts[k - 1]) - s.beat_s) < 1e-6
                for k in range(1, len(starts))),
            "... on four CONSECUTIVE beats: %r" % [round(t, 4)
                                                   for t in starts])
    r = _row(tc.check_laws(s), "L18", "measured ladder")
    g.check(r is not None and r.ok and "4 y excursion" in r.detail,
            "L18 must split one cue into RUNS, or a repeated pulse is "
            "priced on the average across the stillness between its "
            "bounces: %s" % ("missing" if r is None else r.detail[:120]))

    # ══ 8. the extent PUMP under a tall statement ════════════════════
    s = _fb_show("g20_tall.timecode.json",
                 [{"kind": "fan_bounce", "to": 0.10, "beats": 0.5}],
                 y=0.85, pattern="star", size=0.4)
    r = _row(tc.check_laws(s), "L18", "pump the extent cap")
    g.check(r is not None and not r.ok and "swings" in r.detail,
            "a bounce under a TALL statement drives CH8 with CH14 (the cap "
            "is y / half_span) and must be reported: %s"
            % ("missing" if r is None else r.detail[:140]))

    # ══ 9. L17 — the contrast the direction asks for ═════════════════
    #  bar 1..5 = a groove, bar 5..9 = the drop. Same cue count in both
    #  is a FAILED contrast; a quiet groove is a passing one.
    def dyn(name, groove_ticks, drop_ticks, mover=0.10):
        secs = [x_sec("groove", "groove", 1, 5),
                x_sec("D1", "drop", 5, 9, rank=1)]
        extra = [x_cue({"bar": 0}, "movers", "movers", "dim",
                       {"level": mover})]
        for bar, n, tag in ((1, groove_ticks, "groove"), (5, drop_ticks,
                                                          "drop")):
            for k in range(n):
                extra.append(x_cue(
                    {"bar": bar + k // 16, "beat16": k % 16},
                    "%s tick %d" % (tag, k), "lasers", "step",
                    {"dim": "size", "value": 0.4 + 0.01 * (k % 5),
                     "dur_ms": 60}))
        return tc.check_laws(_fb_show(name, [], sections=secs, extra=extra))

    rep = dyn("g20_dyn_bad.timecode.json", 40, 40)
    r = _row(rep, "L17", "contrast ratio (floor")
    g.check(r is not None and not r.ok and r.severity == "error",
            "a groove as busy as the drop must FAIL the contrast floor: %s"
            % ("missing" if r is None else "%s %r" % (r.ok, r.detail[:110])))
    r = _row(rep, "L17", "non-drop laser event rate")
    g.check(r is not None and not r.ok and r.severity == "warn",
            "... and the groove's own rate must be reported as a warning: "
            "%s" % ("missing" if r is None else r.detail[:110]))

    rep = dyn("g20_dyn_ok.timecode.json", 8, 40, mover=0.04)
    for needle, want in (("contrast ratio (floor", True),
                         ("contrast ratio (target", True),
                         ("non-drop laser event rate", True),
                         ("movers in a drop", True)):
        r = _row(rep, "L17", needle)
        g.check(r is not None and r.ok is want,
                "a quiet groove + a 0.04 silhouette must clear L17 %r: %s"
                % (needle, "missing" if r is None else r.detail[:110]))
    r = _row(rep, "L17", "movers in a drop")
    g.check(r is not None and "silhouette" in r.detail,
            "... and the mover row must RECORD which choice each drop made "
            "(off vs silhouette): %s"
            % ("missing" if r is None else r.detail[:110]))

    rep = dyn("g20_dyn_bed.timecode.json", 8, 40, mover=0.10)
    r = _row(rep, "L17", "movers in a drop")
    g.check(r is not None and not r.ok and r.severity == "warn"
            and "0.100" in r.detail,
            "a drop riding the 0.10 bed must be reported with its number: "
            "%s" % ("missing" if r is None else r.detail[:110]))

    # ══ 10. the three shipped shows PASS OR WARN, never fail ═════════
    for stem in ("inzo_overthinker", "inzo_angst", "levity_pop_off"):
        p = os.path.join("docs", "shows", "%s.timecode.json" % stem)
        if not os.path.exists(p):
            continue
        rp = tc.check_laws(tc.load_show(p, expectations="off"))
        bad = [r for r in rp.failures if r.law in ("L17", "L18")]
        g.check(not bad,
                "%s: the dynamic-range rows must MEASURE the shipped shows, "
                "not un-gate them — %s"
                % (stem, " | ".join("%s %s" % (r.law, r.detail[:80])
                                    for r in bad)))
        g.check(_row(rp, "L17", "contrast ratio (floor") is not None,
                "%s: the contrast ratio must be reported on every show "
                "with sections" % stem)


def main() -> int:
    global FIX
    print("=" * 70)
    print("TIMECODE engine — TIMECODE.md flight test")
    print("=" * 70)
    t_start = time.perf_counter()
    FIX = Fixture()
    try:
        groups = [
            (1, "the show file: schema, grid precompute, off-grid, CLI",
             group_1),
            (2, "anchor evidence: expectations, sidecar, matcher", group_2),
            (3, "REFINING -> LOCKED_HARD (and no cue before it)", group_3),
            (4, "a +-3 s mis-seed corrected before any cue fires", group_4),
            (5, "LOCKED_HARD invariants: rivals, famine, grid clock", group_5),
            (6, "the four exits, and only the four", group_6),
            (7, "cue timing +-1 frame and the accent's leads", group_7),
            (8, "missed-cue policy, re-assert, preview", group_8),
            (9, "the verified annexes, on the real WAVs (§4)", group_9),
            (10, "v1.1 look semantics: `auto` releases, the slam overlays",
             group_10),
            (11, "v1.3 identity: the REAL registry, artifact name and db "
                 "keys arm the REAL view", group_11),
            (12, "v1.5 the arm-time cliff: a late lock confirms the anchor "
                 "the ring still holds; the tracker's dissent", group_12),
            (13, "v2.0 the PATTERN language: grammar, determinism, vary, "
                 "onset lanes, the LFO follow, the expanded file", group_13),
            (14, "v2.0 lasers.state / gesture and the ShowFrame SCHEDULE "
                 "the DMX thread reads", group_14),
            (15, "v2.0 L1 authority `exclusive`: ZERO generative state "
                 "changes, and everything back on the way out", group_15),
            (16, "v2.0 the 25 % bed, the triangle's own dim, the strobe "
                 "exemption and the per-surface accent lanes", group_16),
            (17, "v2.0 THE LAW GATE: the reference show clears L1-L16, and "
                 "every regression the diagnosis named is refused", group_17),
            (18, "v2.0 end to end: expand -> validate -> the real Director "
                 "-> the schedule, +-1 frame", group_18),
            (19, "v2.0 the STROBE METER the gate reads, the counter that "
                 "degrades, L7b re-priced and the statement-aware dry "
                 "render", group_19),
            (20, "v2.4 the FAN BOUNCE (G13) on the measured Y ladder, and "
                 "the DYNAMIC-RANGE rows L17/L18", group_20),
        ]
        ok = True
        for num, title, fn in groups:
            gr = Group(num, title)
            try:
                fn(gr)
            except Exception as e:      # noqa: BLE001 - a crash is a failure
                import traceback
                gr.fails.append("EXCEPTION: %s\n%s" % (e, traceback.format_exc()))
            ok = gr.report() and ok
    finally:
        FIX.close()
    print("-" * 70)
    print("%s  (%.1f s)" % ("ALL GREEN" if ok else "FAILURES ABOVE",
                            time.perf_counter() - t_start))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
