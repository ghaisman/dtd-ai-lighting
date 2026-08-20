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
  group 10 v1.1 look semantics: `auto` releases a look/palette pin, and
           the drop envelope's structural promotion overlays a pinned look
           under a hard lock — and only under one.

Run:  .venv\\Scripts\\python.exe tests\\test_timecode.py
"""
from __future__ import annotations

import json
import logging
import os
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
# ══════════════════════════════════════════════════════════════════════
ANNEXES = ("inzo_overthinker_timeline.json", "inzo_angst_timeline.json")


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
                g.check(pslope < min_slope or abs(ppk) <= SKEW_BAR,
                        "%s anchor %d (%.3f s): live-PUBLISH evidence peaks "
                        "on the calibrated instant (%+.1f ms off it, slope "
                        "%.4f, sidecar cal %+.1f ms; bar %.0f ms)"
                        % (song, ai, a.t, ppk * 1000.0, pslope, cal * 1000.0,
                           SKEW_BAR * 1000.0))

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
                gr = m.confirm(ai, gring, wall_true)
                g.check(gr.outcome == tc.CONFIRM
                        and abs(gr.offset_s) <= SKEW_BAR
                        and abs(gr.score - r.score) <= 0.02,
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
