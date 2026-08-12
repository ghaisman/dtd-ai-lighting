"""
tests/test_timeline.py — the SongBrain timeline layer's flight test (TEAM S3,
SONGBRAIN.md section 3; annexes R2 + R4).

Plain stdlib script, same doctrine as tests/test_show_sim.py: no pytest, no
sockets, no realtime sleeps. A fake SongLock provider + fake per-song
artifacts drive the REAL Director through _tick() with an injected clock, and
the published ShowFrames are audited:

  group 1  the full ceremony: lock -> trench(-16 bars) -> strip(-8) ->
           convergence(-4) -> blinks(-1 bar) -> THE GASP(-1 beat) -> slam at
           the scheduled instant -> SUSTAIN plateau -> tail. Stage timings
           asserted in BEATS/BARS, the slam in wall milliseconds.
  group 2  gasp gating: timeline_conf 0.8 arms only a level-2 ceremony and
           the gasp NEVER fires; the scheduled slam still lands.
  group 3  abort easing: the lock dies mid-trench; room_dim eases back to
           1.0 over ~one bar (monotonic, rate-bounded, never a snap) and no
           slam ever fires.
  group 4  v2 identity: with no provider — and with a provider stuck at
           timeline_conf 0 — every published frame is FIELD-FOR-FIELD equal,
           including through a reactive drop. v2 is the fallback layer.
  group 5  budget depletion: six planned level-3 drops; the ceremony-3
           budget (4/h at night_arc 0.5) degrades the 5th and 6th to level
           2, and the gasp (1/song) fires exactly once.
  group 6  wled_builtin gate: no ceremony of any kind (and no scheduled
           slam) while the ceiling runs WLED's own effects.
  group 7  operator drop vs ceremony: a manual drop ABSORBS an armed
           ceremony (full-bright hit, no re-fired slam); an abort between
           slam scheduling and firing RELEASES the analyzer-drop
           suppression window; a fired slam suppresses late reactive
           echoes for its whole envelope, and no longer.
  group 8  per-song state: the moment spacing mark, a latched sustain
           plateau, artifact-less locks (inert, conf 0) and the title
           fallback all reset/behave per song.
  group 9  octave reconciliation: a half-time live grid is folded onto the
           artifact's octave before it schedules slams or sizes the gasp.

Run:  .venv\\Scripts\\python.exe tests\\test_timeline.py
"""
from __future__ import annotations

import logging
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg                                              # noqa: E402
from effects.base import AudioState                               # noqa: E402
from show.director import Director, SongLockView                  # noqa: E402

logging.disable(logging.CRITICAL)     # the Director narrates; the test audits

BPM = 120.0
BEAT_S = 60.0 / BPM                   # 0.5 s
BAR_S = 4.0 * BEAT_S
DT = 0.02                             # 50 Hz director stepping
SONG = "fakesong01"
TITLE = "Fake Song"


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

    def report(self) -> bool:
        tag = "PASS" if not self.fails else "FAIL"
        print("%s  group %d: %s (%d checks)" % (tag, self.num, self.title,
                                                self.checks))
        for msg in self.fails[:6]:
            print("        %s" % msg)
        if len(self.fails) > 6:
            print("        ... and %d more" % (len(self.fails) - 6))
        return not self.fails


class StubShared:
    def __init__(self) -> None:
        self.state = None

    def snapshot(self):
        return self.state


def audio(now: float, t0: float, *, bpm: float = BPM, level: float = 120.0,
          mag: float = 400.0, drop_t: float = 0.0, grid: float = 0.9,
          section: str = "steady") -> AudioState:
    """One analyzer frame with a live, trusted beat grid (eta valid so
    beat_lead_ok holds — the gasp's beat-error gate)."""
    t = max(0.0, now - t0)
    beats = t * bpm / 60.0
    phase = beats % 1.0
    return AudioState(
        sample_raw=level, sample_smth=level, fft_magnitude=mag,
        beat_phase=phase, bpm=bpm, grid_confidence=grid,
        next_beat_eta_s=(1.0 - phase) * 60.0 / bpm,
        beat_in_bar=int(beats) % 4, section=section,
        last_drop_t=drop_t,
        energy_low=0.6 * level, energy_mid=0.5 * level,
        energy_high=0.4 * level,
    )


# ── Fake artifacts ─────────────────────────────────────────────────────
def fake_artifacts(drop_beats, *, profile: str = "dubstep_bass",
                   section_after: int = 64, n_beats: int = 1400,
                   ceremony: int = 3, moments=()):
    """songbrain.json + showplan.json shaped like the real ones (see
    training_data/*/): a linear 120 BPM grid (beat = 2*t), one drop section
    boundary `section_after` beats after each slam (the sustain's known end),
    and every drop planned at the given ceremony level."""
    dur = n_beats / 2.0
    songbrain = {
        "schema_version": 1, "name": TITLE, "song_key": SONG,
        "duration_s": dur,
        "bpm": {"global": BPM, "variable": False},
        "segments": [{"start": 0.0, "end": dur, "start_beat": 0,
                      "end_beat": n_beats, "label": "verse",
                      "section": "steady", "look": "groove",
                      "palette": "ultra"}],
        "drops": [{"t": b / 2.0, "beat": b, "confidence": "high"}
                  for b in drop_beats],
        "vibe": {"profile": profile},
        "palette": {"primary": "ultra", "secondary": "ocean",
                    "family": ["ultra", "ocean", "bloodmoon"]},
    }
    sections = [{"start_beat": 0, "section": "steady", "label": "intro",
                 "palette": "ultra"}]
    for b in drop_beats:
        sections.append({"start_beat": b + section_after, "section": "steady",
                         "label": "verse", "palette": ""})
    showplan = {
        "schema_version": 1, "profile": profile, "beats_per_bar": 4,
        "palette": {"primary": "ultra", "secondary": "ocean",
                    "family": ["ultra", "ocean", "bloodmoon"]},
        "opening_look": "groove",
        "cast": {"mover_programs": ["line_wave"], "laser_cues": ["beat_step"],
                 "led_programs": ["embers"]},
        "sections": sections,
        "drops": [{"beat": b, "ceremony": ceremony, "reveal": "unison_pop",
                   "gasp_planned": ceremony >= 3} for b in drop_beats],
        "moments": [{"name": n, "beat": b, "bars": bars}
                    for n, b, bars in moments],
        "budgets": {"strobe_budget_s": 10.0, "gasp_max_per_song": 1,
                    "moment_min_beats": 32},
    }
    return songbrain, showplan


class FakeLock:
    """The Director-facing SongLock protocol: view(now) -> SongLockView.
    Position advances linearly with the injected clock (scale 1.0)."""

    def __init__(self, songbrain, showplan, t0_wall: float, pos0_s: float,
                 song: str = SONG, title: str = TITLE):
        self.sb, self.sp = songbrain, showplan
        self.t0, self.pos0 = t0_wall, pos0_s
        self.song, self.title = song, title
        self.state = "LOCKED"
        self.conf = 0.95
        self.confirm_age = 0.5

    def view(self, now: float):
        if self.state in ("SEARCHING", "LOST"):
            return SongLockView(state=self.state)
        return SongLockView(
            state=self.state, song_id=self.song, title=self.title,
            conf=self.conf,
            pos_s=self.pos0 + (now - self.t0), scale=1.0,
            confirm_age_s=self.confirm_age,
            songbrain=self.sb, showplan=self.sp)


def make_director(provider=None) -> Director:
    d = Director(StubShared())
    d.set_night_arc(0.5)              # decouple from the real wall clock
    if provider is not None:
        d.attach_songlock(provider)
    return d


def run(d: Director, t0: float, seconds: float, *, state_fn=None,
        on_tick=None) -> list:
    """Step the REAL _tick over an injected clock; collect (now, frame,
    stage) rows. state_fn(now) -> AudioState overrides the default groove."""
    rows = []
    n = int(seconds / DT)
    for i in range(n):
        now = t0 + i * DT
        st = state_fn(now) if state_fn else audio(now, t0)
        d._tick(st, now, DT)
        rows.append((now, d.snapshot(), d._cer_stage))
        if on_tick is not None:
            on_tick(now, rows[-1])
    return rows


def first_with_stage(rows, stage):
    for now, f, s in rows:
        if s == stage:
            return now, f
    return None, None


# ══════════════════════════════════════════════════════════════════════
# group 1 — the full ceremony on a confident lock
# ══════════════════════════════════════════════════════════════════════
def group_1(g: Group) -> None:
    t0 = time.perf_counter()
    drop_beat = 256
    sb, sp = fake_artifacts([drop_beat])          # dubstep: sustain 0.8
    lock = FakeLock(sb, sp, t0, pos0_s=88.0)      # beat 176 = 20 bars out
    d = make_director(lock)
    slam_wall = t0 + (drop_beat / 2.0 - 88.0)     # pos hits 128 s -> beat 256

    rows = run(d, t0, 90.0)

    # identity + position
    f_locked = rows[10][1]
    g.check(f_locked.song_id == SONG and f_locked.song_title == TITLE,
            "locked frame carries song_id/title (%r/%r)"
            % (f_locked.song_id, f_locked.song_title))
    g.check(f_locked.profile == "dubstep_bass",
            "profile from the locked vibe (got %r)" % f_locked.profile)
    g.check(abs(f_locked.timeline_conf - 0.95) < 1e-6,
            "timeline_conf published (got %.3f)" % f_locked.timeline_conf)
    pb = [r[1].song_pos_beats for r in rows[5:50]]
    g.check(all(b2 > b1 for b1, b2 in zip(pb, pb[1:])),
            "song_pos_beats advances monotonically")
    g.check(abs(f_locked.song_pos_beats - 2.0 * (rows[10][0] - t0) - 176.0) < 0.5,
            "position in beats matches the artifact grid (got %.1f)"
            % f_locked.song_pos_beats)
    g.check(rows[10][1].next_event == "drop"
            and abs(rows[10][1].next_event_beats
                    - (drop_beat - rows[10][1].song_pos_beats)) < 0.5,
            "next_event = drop, %.0f beats out" % rows[10][1].next_event_beats)

    # stage timings, in bars-to-drop
    expect = {"trench": (15.5, 16.001), "strip": (7.7, 8.001),
              "converge": (3.7, 4.001), "blinks": (0.8, 1.001)}
    for stage, (lo, hi) in expect.items():
        now, f = first_with_stage(rows, stage)
        if not g.check(f is not None, "stage %r never happened" % stage):
            continue
        g.check(lo < f.bars_to_drop <= hi,
                "stage %r entered at %.2f bars (expected (%.2f, %.2f])"
                % (stage, f.bars_to_drop, lo, hi))
        g.check(f.drop_ceremony == 3,
                "drop_ceremony during %r = %d" % (stage, f.drop_ceremony))
    gnow, gf = first_with_stage(rows, "gasp")
    if g.check(gf is not None, "THE GASP never happened"):
        g.check(0.0 <= slam_wall - gnow <= BEAT_S + 2 * DT,
                "gasp entered %.0f ms before the slam (expected <= 1 beat)"
                % ((slam_wall - gnow) * 1000.0))
        g.check(gf.room_dim == 0.0 and gf.grand_master == 0.0,
                "gasp = all dark (room_dim %.2f, master %.2f)"
                % (gf.room_dim, gf.grand_master))

    # trench actually dims, and to the profile ratio by -8 bars
    ratio = 0.12 / 0.55
    _, f_strip = first_with_stage(rows, "strip")
    if f_strip is not None:
        g.check(abs(f_strip.room_dim - ratio) < 0.06,
                "trench floor at -8 bars: room_dim %.3f (expected ~%.3f)"
                % (f_strip.room_dim, ratio))
        g.check(abs(f_strip.grand_master - f_strip.room_dim) < 1e-6,
                "trench rides the published grand_master")
    dims = [r[1].room_dim for r in rows if r[2] == "trench"]
    g.check(bool(dims) and all(b <= a + 1e-9 for a, b in zip(dims, dims[1:])),
            "the trench is a monotonic dim slide")

    # THE SLAM: exactly one drop, at the scheduled instant
    slams = [r for a, r in zip(rows, rows[1:])
             if r[1].drop_count != a[1].drop_count]
    if g.check(len(slams) == 1, "expected exactly 1 slam, saw %d" % len(slams)):
        f = slams[0][1]
        g.check(abs(f.last_drop_t - slam_wall) <= 2 * DT,
                "last_drop_t %.3f vs scheduled slam %.3f (err %.0f ms)"
                % (f.last_drop_t, slam_wall, (f.last_drop_t - slam_wall) * 1e3))
        g.check(f.drop_phase == "hit" and f.room_dim == 1.0,
                "the hit is FULL (phase %r, room_dim %.2f)"
                % (f.drop_phase, f.room_dim))
        g.check(f.drop_ceremony == 0 and f.bars_to_drop == -1.0,
                "ceremony cleared at the slam")

    # SUSTAIN plateau -> tail (section end 64 beats = 32 s after the slam)
    def frame_at(dt_s):
        target = slam_wall + dt_s
        return min(rows, key=lambda r: abs(r[0] - target))[1]
    f5 = frame_at(5.0)
    g.check(f5.drop_phase == "sustain" and abs(f5.drop_env - 0.8) < 1e-6,
            "sustain plateau at +5 s (phase %r env %.2f)"
            % (f5.drop_phase, f5.drop_env))
    f33 = frame_at(33.0)
    g.check(f33.drop_phase == "tail" and f33.drop_env < 0.8,
            "tail after the known section end (+33 s: phase %r env %.2f)"
            % (f33.drop_phase, f33.drop_env))
    f41 = frame_at(41.0)
    g.check(f41.drop_phase == "none" and f41.drop_env == 0.0,
            "envelope over by +41 s (phase %r)" % f41.drop_phase)


# ══════════════════════════════════════════════════════════════════════
# group 2 — gasp gating: conf 0.8 = level 2, NO gasp, slam still exact
# ══════════════════════════════════════════════════════════════════════
def group_2(g: Group) -> None:
    t0 = time.perf_counter()
    drop_beat = 256
    sb, sp = fake_artifacts([drop_beat])
    lock = FakeLock(sb, sp, t0, pos0_s=88.0)
    lock.conf = 0.8                                  # below the 0.9 gasp gate
    d = make_director(lock)
    slam_wall = t0 + (drop_beat / 2.0 - 88.0)

    rows = run(d, t0, 50.0)

    levels = {r[1].drop_ceremony for r in rows}
    g.check(max(levels) == 2, "conf 0.8 caps the ceremony at level 2 "
            "(saw levels %s)" % sorted(levels))
    g.check(first_with_stage(rows, "gasp")[1] is None,
            "conf 0.8 = NO gasp")
    g.check(first_with_stage(rows, "trench")[1] is None,
            "level 2 skips the trench")
    g.check(first_with_stage(rows, "converge")[1] is not None
            and first_with_stage(rows, "blinks")[1] is not None,
            "level 2 keeps convergence + blinks")
    g.check(min(r[1].room_dim for r in rows) > 0.99,
            "no gasp = the room never goes dark (min dim %.3f)"
            % min(r[1].room_dim for r in rows))
    slams = [r for a, r in zip(rows, rows[1:])
             if r[1].drop_count != a[1].drop_count]
    if g.check(len(slams) == 1, "slam still fires once (saw %d)" % len(slams)):
        g.check(abs(slams[0][1].last_drop_t - slam_wall) <= 2 * DT,
                "slam still lands on schedule (err %.0f ms)"
                % ((slams[0][1].last_drop_t - slam_wall) * 1e3))


# ══════════════════════════════════════════════════════════════════════
# group 3 — abort: lock dies mid-trench, ease to cruise over one bar
# ══════════════════════════════════════════════════════════════════════
def group_3(g: Group) -> None:
    t0 = time.perf_counter()
    sb, sp = fake_artifacts([256])
    lock = FakeLock(sb, sp, t0, pos0_s=88.0)
    d = make_director(lock)

    lost_at = [0.0]

    def kill(now, row):
        _, f, stage = row
        if lost_at[0] == 0.0 and stage == "strip":
            lock.state = "LOST"                     # the DJ cut the phrase
            lost_at[0] = now

    rows = run(d, t0, 40.0, on_tick=kill)
    if not g.check(lost_at[0] > 0.0, "never reached the strip stage"):
        return
    after = [(now, f) for now, f, _ in rows if now > lost_at[0]]
    dims = [f.room_dim for _, f in after]
    g.check(all(b >= a - 1e-9 for a, b in zip(dims, dims[1:])),
            "abort easing is monotonic (never re-dims)")
    steps = [b - a for a, b in zip(dims, dims[1:])]
    g.check(max(steps, default=0.0) <= DT / BAR_S + 1e-6,
            "abort easing is rate-bounded (max step %.4f/tick, snap would "
            "be %.2f)" % (max(steps, default=0.0), 1.0 - dims[0]))
    t_back = next((now for now, f in after if f.room_dim >= 0.999), None)
    if g.check(t_back is not None, "room_dim never recovered to 1.0"):
        g.check(t_back - lost_at[0] <= 1.25 * BAR_S,
                "recovered in %.2f s (expected <= ~1 bar = %.2f s)"
                % (t_back - lost_at[0], BAR_S))
    g.check(all(f.drop_count == 0 for _, f in after),
            "no slam fires after an abort")
    g.check(after[-1][1].drop_ceremony == 0
            and after[-1][1].bars_to_drop == -1.0
            and after[-1][1].timeline_conf == 0.0,
            "timeline fields return to their inert defaults")


# ══════════════════════════════════════════════════════════════════════
# group 4 — v2 identity: unlocked == no provider, field for field
# ══════════════════════════════════════════════════════════════════════
def group_4(g: Group) -> None:
    t0 = time.perf_counter()

    class Searching:
        def view(self, now):
            return SongLockView(state="SEARCHING", conf=0.0)

    d_none = make_director(None)
    d_zero = make_director(Searching())

    drop_at = t0 + 20.0                       # a plain v2 reactive drop
    n = int(60.0 / DT)
    mismatch = None
    for i in range(n):
        now = t0 + i * DT
        st = audio(now, t0, drop_t=(drop_at if now >= drop_at else 0.0))
        d_none._tick(st, now, DT)
        d_zero._tick(st, now, DT)
        fa, fb = d_none.snapshot(), d_zero.snapshot()
        if fa != fb and mismatch is None:
            diff = [k for k in fa.__dataclass_fields__
                    if getattr(fa, k) != getattr(fb, k)]
            mismatch = "tick %d (t=%.2f): fields differ: %s" % (i, now - t0,
                                                                diff)
    g.check(mismatch is None,
            "timeline_conf==0 renders identical to no-provider — %s"
            % (mismatch or "ok"))
    f = d_zero.snapshot()
    g.check(f.timeline_conf == 0.0 and f.room_dim == 1.0
            and f.grand_master == 1.0 and f.drop_ceremony == 0
            and f.bars_to_drop == -1.0 and f.song_id is None
            and f.moment == "" and f.next_event == "",
            "every v3 field sits at its inert default when unlocked")
    g.check(f.drop_count == 1 and f.drop_phase in ("sustain", "tail", "none"),
            "the reactive drop still fired the v2 way (count %d, phase %r)"
            % (f.drop_count, f.drop_phase))


# ══════════════════════════════════════════════════════════════════════
# group 5 — budgets: ceremony-3 <= 4/h, gasp <= 1/song
# ══════════════════════════════════════════════════════════════════════
def group_5(g: Group) -> None:
    t0 = time.perf_counter()
    drops = [256, 416, 576, 736, 896, 1056]
    sb, sp = fake_artifacts(drops, section_after=32, n_beats=1200)
    lock = FakeLock(sb, sp, t0, pos0_s=88.0)
    d = make_director(lock)

    rows = run(d, t0, (1056 / 2.0 - 88.0) + 10.0)

    # per-drop peak ceremony level
    peak = {b: 0 for b in drops}
    for _, f, _ in rows:
        if f.drop_ceremony > 0 and f.bars_to_drop >= 0:
            b = round(f.song_pos_beats + f.bars_to_drop * 4.0)
            key = min(drops, key=lambda x: abs(x - b))
            peak[key] = max(peak[key], f.drop_ceremony)
    got = [peak[b] for b in drops]
    g.check(got[:4] == [3, 3, 3, 3],
            "first four drops run the full level-3 ceremony (got %s)" % got)
    g.check(got[4] == 2 and got[5] == 2,
            "ceremony-3 budget (4/h) degrades drops 5+6 to level 2 (got %s)"
            % got)

    # the gasp is 1/song: count dark episodes
    episodes, dark = 0, False
    for _, f, stage in rows:
        if stage == "gasp" and not dark:
            episodes += 1
        dark = stage == "gasp"
    g.check(episodes == 1, "gasp fired %d time(s), budget is 1/song" % episodes)
    g.check(rows[-1][1].drop_count == 6,
            "all six slams still landed (count %d)" % rows[-1][1].drop_count)


# ══════════════════════════════════════════════════════════════════════
# group 6 — no ceremony while wled_builtin owns the ceiling
# ══════════════════════════════════════════════════════════════════════
def group_6(g: Group) -> None:
    t0 = time.perf_counter()
    sb, sp = fake_artifacts([256])
    lock = FakeLock(sb, sp, t0, pos0_s=88.0)
    d = make_director(lock)
    d.set_active_effect("wled_builtin")

    rows = run(d, t0, 45.0)
    g.check(all(f.drop_ceremony == 0 for _, f, _ in rows),
            "no ceremony arms while wled_builtin is active")
    g.check(all(f.room_dim == 1.0 for _, f, _ in rows),
            "no trench/gasp dim while wled_builtin is active")
    g.check(all(s in ("", "abort") for _, _, s in rows),
            "no ceremony stage while wled_builtin is active")
    g.check(rows[-1][1].drop_count == 0,
            "no scheduled slam either — the drop stays v2-reactive")


# ══════════════════════════════════════════════════════════════════════
# group 7 — operator drop vs ceremony; suppression-window lifecycle
# ══════════════════════════════════════════════════════════════════════
def group_7(g: Group) -> None:
    # 7a: the manual drop ABSORBS an armed ceremony — the gasp/trench must
    # not dim or black out the drop the operator just fired, and the
    # scheduled slam must not re-trigger the envelope afterwards.
    t0 = time.perf_counter()
    drop_beat = 256
    sb, sp = fake_artifacts([drop_beat])
    lock = FakeLock(sb, sp, t0, pos0_s=88.0)
    d = make_director(lock)
    slam_wall = t0 + (drop_beat / 2.0 - 88.0)

    fired = [0.0]

    def punch(now, row):
        _, f, stage = row
        if fired[0] == 0.0 and stage == "gasp":
            with d._lock:
                d._manual_drop_t = now     # the operator hits D mid-gasp
            fired[0] = now

    rows = run(d, t0, 55.0, on_tick=punch)
    if g.check(fired[0] > 0.0, "the gasp never happened (harness broken)"):
        after = [(now, f, s) for now, f, s in rows if now > fired[0]]
        f1 = after[0][1]
        g.check(f1.drop_count == 1 and f1.drop_phase == "hit",
                "manual drop fired the envelope (count %d, phase %r)"
                % (f1.drop_count, f1.drop_phase))
        g.check(f1.room_dim == 1.0 and f1.grand_master == 1.0,
                "manual hit is FULL, not gasped (dim %.2f, master %.2f)"
                % (f1.room_dim, f1.grand_master))
        g.check(f1.drop_ceremony == 0 and after[0][2] == "",
                "ceremony absorbed (level %d, stage %r)"
                % (f1.drop_ceremony, after[0][2]))
        g.check(all(f.drop_count == 1 for _, f, _ in after),
                "the scheduled slam never re-fires the absorbed drop "
                "(final count %d)" % after[-1][1].drop_count)

    # 7b: an abort BETWEEN slam scheduling and firing releases the analyzer-
    # drop suppression window — the real drop's late reactive echo must
    # still drive the room instead of being swallowed for 8 s.
    t0 = time.perf_counter() + 1000.0
    sb, sp = fake_artifacts([drop_beat])
    lock = FakeLock(sb, sp, t0, pos0_s=88.0)
    d = make_director(lock)
    slam_wall = t0 + (drop_beat / 2.0 - 88.0)
    aborted = [0.0]
    echo_at = slam_wall + 4.0            # inside R5's 3-10 s late-fire range

    def kill_late(now):
        if aborted[0] == 0.0 and d._cer_slam_t > 0.0:
            lock.conf = 0.4              # DJ blend sags under ABORT_CONF
            aborted[0] = now
        return audio(now, t0,
                     drop_t=(echo_at if now >= echo_at else 0.0))

    rows = run(d, t0, 60.0, state_fn=kill_late)
    if g.check(0.0 < aborted[0] < slam_wall,
               "abort landed before the slam (harness)"):
        g.check(rows[-1][1].drop_count == 1,
                "aborted ceremony releases the suppression window: the "
                "analyzer echo still fires the drop (count %d)"
                % rows[-1][1].drop_count)
        g.check(max(f.drop_env for _, f, _ in rows) > 0.9,
                "the echoed drop drives a full envelope")

    # 7c: a slam that DID fire owns its whole envelope — a late reactive
    # echo mid-sustain must not re-latch it, but one after the envelope ends
    # is a new drop again.
    t0 = time.perf_counter() + 2000.0
    sb, sp = fake_artifacts([drop_beat])          # sustain ends slam + 32 s
    lock = FakeLock(sb, sp, t0, pos0_s=88.0)
    d = make_director(lock)
    slam_wall = t0 + (drop_beat / 2.0 - 88.0)
    echo1, echo2 = slam_wall + 12.0, slam_wall + 46.0

    def echoes(now):
        drop_t = 0.0
        if now >= echo2:
            drop_t = echo2
        elif now >= echo1:
            drop_t = echo1
        return audio(now, t0, drop_t=drop_t)

    rows = run(d, t0, 90.0, state_fn=echoes)
    at_echo1 = min(rows, key=lambda r: abs(r[0] - (echo1 + 0.1)))[1]
    g.check(at_echo1.drop_count == 1 and at_echo1.drop_phase == "sustain",
            "mid-sustain echo suppressed past the fixed 8 s window "
            "(count %d, phase %r)"
            % (at_echo1.drop_count, at_echo1.drop_phase))
    g.check(rows[-1][1].drop_count == 2,
            "an echo after the envelope ended is a new drop (count %d)"
            % rows[-1][1].drop_count)


# ══════════════════════════════════════════════════════════════════════
# group 8 — per-song state: moments, sustain, artifact-less locks, titles
# ══════════════════════════════════════════════════════════════════════
def group_8(g: Group) -> None:
    # 8a: the moment spacing mark resets on a song change — song B's early
    # moment must fire even though song A's fired at a higher beat index.
    t0 = time.perf_counter()
    sbA, spA = fake_artifacts([1200], moments=[("heartbeat", 306, 2)])
    lock = FakeLock(sbA, spA, t0, pos0_s=145.0)   # beat 290, mark at 306
    d = make_director(lock)
    rows = run(d, t0, 15.0)
    g.check(any(f.moment == "heartbeat" for _, f, _ in rows),
            "song A's moment fired (harness)")

    sbB, spB = fake_artifacts([1200], moments=[("room_wave", 41, 2)])
    sbB["song_key"] = "fakesong02"
    now = rows[-1][0] + DT
    lock.sb, lock.sp = sbB, spB
    lock.song = "fakesong02"
    lock.t0, lock.pos0 = now, 12.0                # beat 24, mark at 41
    rows = run(d, now, 15.0)
    g.check(any(f.moment == "room_wave" for _, f, _ in rows),
            "song B's early moment fires — the spacing mark reset with the "
            "song instead of ratcheting across the set")
    g.check(rows[0][1].moment == "",
            "song A's running moment does not bleed into song B")

    # 8b: a sustain plateau latched for song A's section end ENDS when song
    # B locks — the plateau must not run on under the next track.
    t0 = time.perf_counter() + 1000.0
    sbA, spA = fake_artifacts([256])              # sustain ends slam + 32 s
    lock = FakeLock(sbA, spA, t0, pos0_s=88.0)
    d = make_director(lock)
    slam_wall = t0 + (256 / 2.0 - 88.0)
    rows = run(d, t0, 50.0)                       # slam + 10 s, mid-plateau
    g.check(rows[-1][1].drop_phase == "sustain",
            "mid-plateau at slam+10 s (harness; phase %r)"
            % rows[-1][1].drop_phase)
    now = rows[-1][0] + DT
    sbB, spB = fake_artifacts([1200])
    sbB["song_key"] = "fakesong02"
    lock.sb, lock.sp, lock.song = sbB, spB, "fakesong02"
    lock.t0, lock.pos0 = now, 5.0
    rows = run(d, now, 2.0)
    g.check(all(f.drop_phase != "sustain" for _, f, _ in rows[5:]),
            "song A's plateau ends when song B locks (still %r at +%.1f s)"
            % (rows[-1][1].drop_phase, rows[-1][0] - slam_wall))

    # 8c: a lock with NO artifacts publishes an inert timeline (conf 0), not
    # LOCKED/0.95 over a layer that can never arm anything.
    t0 = time.perf_counter() + 2000.0
    lock = FakeLock(None, None, t0, pos0_s=10.0)
    d = make_director(lock)
    rows = run(d, t0, 5.0)
    f = rows[-1][1]
    g.check(all(r[1].timeline_conf == 0.0 for r in rows),
            "artifact-less lock keeps timeline_conf at 0 (got %.2f)"
            % f.timeline_conf)
    g.check(f.song_id is None and f.song_title == ""
            and f.drop_ceremony == 0 and f.bars_to_drop == -1.0,
            "artifact-less lock renders the inert v2 defaults")

    # 8d: with artifacts that carry no name, the frame's title falls back to
    # the SongLockView title (the WAV stem), never the 16-hex content key.
    t0 = time.perf_counter() + 3000.0
    sb, sp = fake_artifacts([256])
    sb.pop("name", None)
    sp.pop("name", None)
    lock = FakeLock(sb, sp, t0, pos0_s=88.0)
    d = make_director(lock)
    rows = run(d, t0, 2.0)
    g.check(rows[-1][1].song_title == TITLE,
            "song_title falls back to the lock's resolved title (got %r)"
            % rows[-1][1].song_title)


# ══════════════════════════════════════════════════════════════════════
# group 9 — octave reconciliation: half-time live grid, library-beat slam
# ══════════════════════════════════════════════════════════════════════
def group_9(g: Group) -> None:
    """The live BeatClock locks the HALF-TIME pulse (60 BPM against the
    artifact's 120): slam scheduling multiplies LIBRARY beats by the beat
    period, so the period must be folded onto the artifact's octave or the
    slam lands ~half a live beat late and the gasp runs two real beats."""
    t0 = time.perf_counter()
    drop_beat = 256
    sb, sp = fake_artifacts([drop_beat])
    lock = FakeLock(sb, sp, t0, pos0_s=88.0)
    d = make_director(lock)
    slam_wall = t0 + (drop_beat / 2.0 - 88.0)

    rows = run(d, t0, 50.0, state_fn=lambda now: audio(now, t0, bpm=60.0))

    slams = [r for a, r in zip(rows, rows[1:])
             if r[1].drop_count != a[1].drop_count]
    if g.check(len(slams) == 1, "expected exactly 1 slam, saw %d" % len(slams)):
        err_ms = (slams[0][1].last_drop_t - slam_wall) * 1e3
        g.check(abs(err_ms) <= 2 * DT * 1e3 + 1.0,
                "slam on the LIBRARY grid despite the half-time live lock "
                "(err %.0f ms; unreconciled would be ~+625 ms)" % err_ms)
    gnow, gf = first_with_stage(rows, "gasp")
    if g.check(gf is not None, "THE GASP never happened"):
        g.check(0.0 <= slam_wall - gnow <= BEAT_S + 2 * DT,
                "gasp lasts one LIBRARY beat, not two live-lock beats "
                "(%.0f ms early)" % ((slam_wall - gnow) * 1000.0))


def main() -> int:
    groups = [Group(1, "full ceremony: trench -> gasp -> slam -> sustain"),
              Group(2, "gasp gate: conf 0.8 = level 2, no gasp"),
              Group(3, "abort: 1-bar ease back to cruise"),
              Group(4, "v2 identity at timeline_conf 0"),
              Group(5, "novelty budgets degrade ceremony"),
              Group(6, "wled_builtin refuses ceremonies"),
              Group(7, "operator drop absorbs ceremony; suppression window"),
              Group(8, "per-song resets: moments, sustain, artifacts, title"),
              Group(9, "octave reconciliation (half-time live grid)")]
    group_1(groups[0])
    group_2(groups[1])
    group_3(groups[2])
    group_4(groups[3])
    group_5(groups[4])
    group_6(groups[5])
    group_7(groups[6])
    group_8(groups[7])
    group_9(groups[8])
    ok = True
    for grp in groups:
        ok = grp.report() and ok
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
