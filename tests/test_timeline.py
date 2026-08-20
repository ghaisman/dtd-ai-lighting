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
           artifact's octave before it schedules slams or sizes the gasp —
           on an artifact whose own analysis will not vouch for its octave,
           so the live clock is still the authority there.
  group 10 TIMELINE BEAT AUTHORITY: with a locked, self-vouching artifact
           grid the beat comes from the TIMELINE, so a live BeatClock whose
           confidence square-waves (the user's "spotty beat lock") costs the
           room nothing: beat_reliable holds, bpm stays artifact x scale,
           next_beat_t is a computed grid instead of a sample. Includes the
           counterfactual (octave-suspect artifact -> the complaint
           reproduces), the one-tick fallback on unlock, and the live
           clock's remaining job as phase referee.

Run:  .venv\\Scripts\\python.exe tests\\test_timeline.py
"""
from __future__ import annotations

import logging
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg                                              # noqa: E402
from effects.base import AudioState                               # noqa: E402
from show import profiles                                          # noqa: E402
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
          section: str = "steady", drop_conf: float = 0.0) -> AudioState:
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
        last_drop_t=drop_t, last_drop_conf=drop_conf,
        energy_low=0.6 * level, energy_mid=0.5 * level,
        energy_high=0.4 * level,
    )


# ── Fake artifacts ─────────────────────────────────────────────────────
def fake_artifacts(drop_beats, *, profile: str = "dubstep_bass",
                   section_after: int = 64, n_beats: int = 1400,
                   ceremony: int = 3, moments=(), gconf: float = 1.0,
                   oconf: float = 0.95, disputed: bool = False):
    """songbrain.json + showplan.json shaped like the real ones (see
    training_data/*/): a linear 120 BPM grid (beat = 2*t), one drop section
    boundary `section_after` beats after each slam (the sustain's known end),
    and every drop planned at the given ceremony level.

    The `grid` block carries the same self-assessment every real artifact
    does; gconf/oconf/disputed are what the Director's beat authority reads
    (group 9 hands it an octave-suspect grid on purpose)."""
    dur = n_beats / 2.0
    songbrain = {
        "schema_version": 1, "name": TITLE, "song_key": SONG,
        "duration_s": dur,
        "grid": {"source": "madmom_dbn", "n_beats": n_beats,
                 "n_downbeats": n_beats // 4, "beats_per_bar": 4,
                 "fault_rate": 0.0, "gap_rate": 0.0,
                 "grid_confidence": gconf, "bpm_octave_confidence": oconf,
                 "octave_ratio": 1.0, "disputed": disputed,
                 "beat_reliable": gconf >= 0.4},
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
                 song: str = SONG, title: str = TITLE, scale: float = 1.0):
        self.sb, self.sp = songbrain, showplan
        self.t0, self.pos0 = t0_wall, pos0_s
        self.song, self.title = song, title
        self.state = "LOCKED"
        self.conf = 0.95
        self.confirm_age = 0.5
        self.scale = scale            # live/library tempo ratio (pitch fader)
        self.pos_noise = 0.0          # library-second error added to pos_s

    def view(self, now: float):
        if self.state in ("SEARCHING", "LOST"):
            return SongLockView(state=self.state)
        return SongLockView(
            state=self.state, song_id=self.song, title=self.title,
            conf=self.conf,
            pos_s=self.pos0 + self.scale * (now - self.t0) + self.pos_noise,
            scale=self.scale,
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

    # A sticky HOLD can coast with conf still ABOVE the 0.9 gasp gate for the
    # first seconds of a famine (decay is slow) — but its confirm is STALE,
    # and the -4-bar re-confirmation must veto the gasp on its own. The one
    # gesture that must never fire on an extrapolated guess (livefix gate,
    # ceremony-safety cross-check).
    lock2 = FakeLock(sb, sp, t0, pos0_s=88.0)
    lock2.state = "HOLDING"
    lock2.conf = 0.95                    # above GASP_MIN_CONF on purpose
    lock2.confirm_age = 10.0             # stale: > GASP_CONFIRM_MAX_AGE_S (3)
    d2 = make_director(lock2)
    rows2 = run(d2, t0, 50.0)
    g.check(first_with_stage(rows2, "gasp")[1] is None,
            "a HOLDING coast with a stale confirm must NOT gasp, however "
            "high the floored/decaying confidence sits")
    g.check(min(r[1].room_dim for r in rows2 if r[2] != "trench"
                and r[1].drop_phase != "hit") > 0.0,
            "the stale-confirm run never blacks the room out")
    slams2 = [r for a, r in zip(rows2, rows2[1:])
              if r[1].drop_count != a[1].drop_count]
    g.check(len(slams2) == 1,
            "the slam itself still fires on the coasted timeline (saw %d)"
            % len(slams2))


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

    # 8b: v4 AMENDMENT (CHOREOGRAPHY 8.3 / RC rec 7b — supersedes the v3
    # expectation that the plateau ENDS at song B's lock): with the arc
    # running, a SongLock song-switch mid-sustain is a SWITCH ARRIVAL, not
    # a tail-out — the blend keeps riding, handed to the loudness-hold,
    # which ends it when the room actually goes quiet.
    t0 = time.perf_counter() + 1000.0
    sbA, spA = fake_artifacts([256])              # sustain ends slam + 32 s
    lock = FakeLock(sbA, spA, t0, pos0_s=88.0)
    d = make_director(lock)
    rows = run(d, t0, 50.0)                       # slam + 10 s, mid-plateau
    g.check(rows[-1][1].drop_phase == "sustain",
            "mid-plateau at slam+10 s (harness; phase %r)"
            % rows[-1][1].drop_phase)
    block_before = rows[-1][1].drop_block
    now = rows[-1][0] + DT
    sbB, spB = fake_artifacts([1200])
    sbB["song_key"] = "fakesong02"
    lock.sb, lock.sp, lock.song = sbB, spB, "fakesong02"
    lock.t0, lock.pos0 = now, 5.0
    rows = run(d, now, 2.0)
    g.check(all(f.drop_phase == "sustain" for _, f, _ in rows[5:]),
            "the plateau keeps riding through the song switch (RC rec 7b; "
            "phase %r)" % rows[-1][1].drop_phase)
    g.check(rows[-1][1].drop_block > block_before,
            "the song switch reads as a SWITCH arrival (block %d -> %d)"
            % (block_before, rows[-1][1].drop_block))
    g.check(rows[-1][1].drop_section_bars == -1.0,
            "the plateau is handed to the loudness-hold (open-ended)")
    # ...and the loudness-hold ends it once the room actually goes quiet
    now = rows[-1][0] + DT
    rows = run(d, now, 5.0,
               state_fn=lambda n: audio(n, t0, mag=2.0))
    g.check(rows[-1][1].drop_phase in ("tail", "none"),
            "the loudness collapse releases the ridden plateau to RESOLVE "
            "(phase %r)" % rows[-1][1].drop_phase)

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
    slam lands ~half a live beat late and the gasp runs two real beats.

    The artifact here is OCTAVE-SUSPECT (bpm_octave_confidence 0.3), so the
    timeline beat authority declines it and this stays the live-clock path it
    was written for — the reconciliation still has to work for every artifact
    whose own analysis will not vouch for its octave."""
    t0 = time.perf_counter()
    drop_beat = 256
    sb, sp = fake_artifacts([drop_beat], oconf=0.3)
    lock = FakeLock(sb, sp, t0, pos0_s=88.0)
    d = make_director(lock)
    slam_wall = t0 + (drop_beat / 2.0 - 88.0)

    rows = run(d, t0, 50.0, state_fn=lambda now: audio(now, t0, bpm=60.0))

    g.check(not d._auth_on,
            "an octave-suspect artifact must not become the beat authority")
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


# ══════════════════════════════════════════════════════════════════════
# group 10 — TIMELINE BEAT AUTHORITY: the locked song knows its own grid
# ══════════════════════════════════════════════════════════════════════
def flapping(now: float, t0: float, *, bpm: float, period_s: float = 4.0,
             duty: float = 0.5, offset_s: float = 0.0, drop_t: float = 0.0):
    """A live BeatClock that keeps collapsing — the user's report. Inside the
    trusted half of the square wave it publishes a correct grid; inside the
    other half grid_confidence sits under GRID_TRUST, next_beat_eta_s goes to
    -1 (BeatClock.next_beat_eta does exactly that below min_confidence) and
    the BPM wanders to a wrong octave, which is what the cached eval traces
    show it doing for 22% of the frames it calls trusted."""
    t = max(0.0, now - t0)
    trusted = (t % period_s) < duty * period_s
    if not trusted:
        return AudioState(sample_raw=120.0, sample_smth=120.0,
                          fft_magnitude=400.0, beat_phase=0.0, bpm=0.75 * bpm,
                          grid_confidence=0.15, next_beat_eta_s=-1.0,
                          beat_in_bar=0, section="steady", last_drop_t=drop_t,
                          energy_low=72.0, energy_mid=60.0, energy_high=48.0)
    beats = (t - offset_s) * bpm / 60.0
    phase = beats % 1.0
    return AudioState(
        sample_raw=120.0, sample_smth=120.0, fft_magnitude=400.0,
        beat_phase=phase, bpm=bpm, grid_confidence=0.9,
        next_beat_eta_s=(1.0 - phase) * 60.0 / bpm,
        beat_in_bar=int(beats) % 4, section="steady", last_drop_t=drop_t,
        energy_low=72.0, energy_mid=60.0, energy_high=48.0)


def beat_lines(rows):
    """(distinct next_beat_t values in order, max spread WITHIN one beat).
    A grid that is recomputed from a noisy sample every tick shows up as
    spread; a grid that is KNOWN publishes one number per beat."""
    lines, spread, cur = [], 0.0, []
    for _, f, _ in rows:
        v = f.next_beat_t
        if v <= 0.0:
            continue
        if cur and abs(v - cur[0]) > 0.2:      # a new beat line
            lines.append(sum(cur) / len(cur))
            spread = max(spread, max(cur) - min(cur))
            cur = []
        cur.append(v)
    if cur:
        lines.append(sum(cur) / len(cur))
        spread = max(spread, max(cur) - min(cur))
    return lines, spread


def group_10(g: Group) -> None:
    t0 = time.perf_counter()
    SCALE = 1.03                          # the DJ is riding +3% on the fader
    live_bpm = BPM * SCALE                # a live clock that AGREES when awake
    sb, sp = fake_artifacts([])           # no drops: this group is the clock
    lock = FakeLock(sb, sp, t0, pos0_s=88.0, scale=SCALE)
    d = make_director(lock)

    rows = run(d, t0, 40.0,
               state_fn=lambda now: flapping(now, t0, bpm=live_bpm))
    body = rows[25:]                      # past the one-tick authority handover

    g.check(d._auth_on, "the locked artifact grid never took beat authority")

    # 1. beat_reliable through the collapses — the whole point
    unreliable = [now - t0 for now, f, _ in body if not f.beat_reliable]
    g.check(not unreliable,
            "beat_reliable dropped %d time(s) (first at t+%.2f s) while the "
            "song was locked" % (len(unreliable),
                                 unreliable[0] if unreliable else -1))

    # 2. bpm is the artifact's, warped by the live scale — never the live
    #    clock's wandering octave
    bpms = [f.bpm for _, f, _ in body]
    worst = max(abs(b - live_bpm) / live_bpm for b in bpms)
    g.check(worst <= 0.005,
            "published bpm drifted %.2f%% from artifact x scale (%.2f BPM); "
            "range %.2f..%.2f" % (100 * worst, live_bpm, min(bpms), max(bpms)))

    # 3. next_beat_t is a grid, not a sample: no jitter, exact spacing
    lines, spread = beat_lines(body)
    g.check(spread < 0.005,
            "next_beat_t wandered %.1f ms within a single beat" % (1e3 * spread))
    period = 60.0 / live_bpm
    gaps = [b - a for a, b in zip(lines, lines[1:])]
    if g.check(len(gaps) > 60, "expected a beat line every %.3f s, got %d"
               % (period, len(gaps))):
        worst_gap = max(abs(x - period) for x in gaps)
        g.check(worst_gap < 0.005,
                "beat spacing wandered %.1f ms (period %.3f s)"
                % (1e3 * worst_gap, period))
        g.check(all(f.beat_lead_ok for _, f, _ in body),
                "beat_lead_ok must hold whenever the grid is known")

    # 4. the phrase clock keeps counting through the collapses (it is the
    #    same authority — SONGBRAIN's no-double-clocking seam)
    beats = body[-1][1].beat_count - body[0][1].beat_count
    want = (body[-1][0] - body[0][0]) / period
    g.check(abs(beats - want) <= 1,
            "beat_count advanced %d over a stretch worth %.1f beats"
            % (beats, want))
    g.check(body[-1][1].phrase_count >= 2 and any(
        0.0 < f.phrase_pos < 1.0 for _, f, _ in body[-40:]),
        "the phrase clock froze (phrase %d)" % body[-1][1].phrase_count)

    # 5. THE COUNTERFACTUAL: the same flapping input, an artifact whose own
    #    analysis will not vouch for the octave -> BeatClock retained, and the
    #    user's complaint reproduces exactly.
    sb2, sp2 = fake_artifacts([], oconf=0.3)
    d2 = make_director(FakeLock(sb2, sp2, t0, pos0_s=88.0, scale=SCALE))
    rows2 = run(d2, t0, 40.0,
                state_fn=lambda now: flapping(now, t0, bpm=live_bpm))[25:]
    g.check(not d2._auth_on, "octave-suspect artifact must keep the BeatClock")
    duty = sum(1 for _, f, _ in rows2 if f.beat_reliable) / len(rows2)
    g.check(duty < 0.6,
            "the flapping clock was supposed to reproduce the complaint "
            "(beat_reliable %.0f%% of frames)" % (100 * duty))
    g.check(any(f.next_beat_t == 0.0 for _, f, _ in rows2),
            "the live path was supposed to blank next_beat_t in the outages")

    # 5b. the same, with a REALISTIC fingerprint: SongLock re-solves position
    #     about once a second and EMAs it, so pos_s arrives as steps. Reading
    #     it per tick would put every step straight into next_beat_t; the
    #     bounded slew is what keeps the grid a grid.
    rnd = random.Random(7)
    lock_n = FakeLock(sb, sp, t0, pos0_s=88.0, scale=SCALE)
    d_n = make_director(lock_n)
    step = {"k": -1}

    def stepping(now):
        k = int(now - t0)
        if k != step["k"]:                # a fresh fingerprint solution
            step["k"] = k
            lock_n.pos_noise = rnd.uniform(-0.04, 0.04)
        return flapping(now, t0, bpm=live_bpm)

    rows_n = run(d_n, t0, 40.0, state_fn=stepping)[25:]
    lines_n, spread_n = beat_lines(rows_n)
    gaps_n = [b - a for a, b in zip(lines_n, lines_n[1:])]
    g.check(spread_n < 0.005 and max(abs(x - period) for x in gaps_n) < 0.005,
            "a stepping fingerprint position leaked into the grid "
            "(spread %.1f ms, worst gap %.1f ms off)"
            % (1e3 * spread_n, 1e3 * max(abs(x - period) for x in gaps_n)))
    g.check(all(f.beat_reliable for _, f, _ in rows_n),
            "position steps must not cost beat_reliable")

    # 6. unlock -> the live clock again, within one tick
    t_unlock = t0 + 20.0

    def unlocking(now):
        if now >= t_unlock:
            lock.state = "LOST"
        return flapping(now, t0, bpm=live_bpm)

    d3 = make_director(lock)
    lock.state = "LOCKED"
    rows3 = run(d3, t0, 25.0, state_fn=unlocking)
    after = [(now, f) for now, f, _ in rows3 if now >= t_unlock]
    g.check(not d3._auth_on, "authority survived the unlock")
    first_now, first_f = after[0]
    st = flapping(first_now, t0, bpm=live_bpm)
    g.check(abs(first_f.bpm - st.bpm) < 1e-6
            and first_f.beat_reliable == (st.grid_confidence >= 0.4),
            "the first frame after the unlock is not the live clock's "
            "(bpm %.2f vs %.2f)" % (first_f.bpm, st.bpm))

    # 7. the live clock is still the PHASE REFEREE: a confident live grid that
    #    sits 120 ms off the artifact's grid pulls it in — slowly, never a snap
    d4 = make_director(FakeLock(sb, sp, t0, pos0_s=88.0, scale=SCALE))
    rows4 = run(d4, t0, 30.0,
                state_fn=lambda now: flapping(now, t0, bpm=live_bpm,
                                              duty=1.0, offset_s=-0.120))
    g.check(d4._auth_on, "the referee must not take the grid away")
    ph = [d4._auth_phase]
    lines4, _ = beat_lines(rows4[25:])
    gaps4 = [b - a for a, b in zip(lines4, lines4[1:])]
    g.check(0.005 <= abs(ph[0]) <= 0.130,
            "phase nudge %.1f ms: expected a partial pull toward the live "
            "evidence, not a snap and not nothing" % (1e3 * ph[0]))
    g.check(max(abs(x - period) for x in gaps4) < 0.02,
            "the nudge must never step the grid (worst beat gap %.1f ms off)"
            % (1e3 * max(abs(x - period) for x in gaps4)))
    g.check(all(f.beat_reliable for _, f, _ in rows4[25:]),
            "the referee must not cost us beat_reliable")

    # 8. a live clock confidently insisting on a NON-OCTAVE tempo does not get
    #    the beat back. It reads like the signal to hand it over, and the ten
    #    cached eval traces say it is not: the longest such run on a song whose
    #    grid is RIGHT is 59 s (vs 14 s on the one flagged as mismatched), and
    #    on the flagged song the kicks land on the ARTIFACT's grid anyway.
    #    Only the artifact's own offline self-assessment may decline the grid.
    d5 = make_director(FakeLock(sb, sp, t0, pos0_s=88.0))
    rows5 = run(d5, t0, 30.0,
                state_fn=lambda now: audio(now, t0, bpm=1.417 * BPM))
    body5 = rows5[25:]
    g.check(d5._auth_on, "a non-octave live tempo must not take the grid away")
    g.check(all(abs(f.bpm - BPM) < 0.01 for _, f, _ in body5),
            "the published bpm followed the live clock's 170 instead of the "
            "artifact's 120")
    lines5, spread5 = beat_lines(body5)
    g.check(spread5 < 0.005 and all(f.beat_reliable for _, f, _ in body5),
            "a disagreeing live clock destabilised the grid (%.1f ms spread)"
            % (1e3 * spread5))

    # 9. hysteresis (livefix gate): TAKE the beat at MIN_CONF (0.7), KEEP it
    #    down to KEEP_CONF (0.6). Measured on a real 20 s EQ-famine trace: the
    #    LAST confirm before a sticky coast is itself weak (conf 0.65), so the
    #    whole hold coasts below 0.7 — without hysteresis the authority handed
    #    a flapping live clock the beat mid-famine, which is the exact spotty
    #    behaviour it exists to remove.
    lock_h = FakeLock(sb, sp, t0, pos0_s=88.0, scale=SCALE)
    d6 = make_director(lock_h)
    t_hold = t0 + 10.0

    def famine(now):
        if now >= t_hold:                 # the coast: weak, stale, still held
            lock_h.state = "HOLDING"
            lock_h.conf = 0.63            # under MIN_CONF, over KEEP_CONF
            lock_h.confirm_age = 0.5 + (now - t_hold)
        return flapping(now, t0, bpm=live_bpm)

    rows6 = run(d6, t0, 30.0, state_fn=famine)
    hold = [(now, f) for now, f, _ in rows6 if now >= t_hold + 2 * DT]
    g.check(d6._auth_on,
            "authority abandoned a coasting hold at conf 0.63 (hysteresis)")
    g.check(all(f.beat_reliable for _, f in hold),
            "beat_reliable dropped during a held coast at conf 0.63")
    bpm6 = [f.bpm for _, f in hold]
    worst6 = max(abs(b - live_bpm) / live_bpm for b in bpm6)
    g.check(worst6 <= 0.005,
            "published bpm wobbled %.2f%% during the coast (must stay pinned "
            "to artifact x scale)" % (100 * worst6))
    # below the KEEP floor the grid lets go...
    lock_h.conf = 0.55
    d6._tick(flapping(rows6[-1][0] + DT, t0, bpm=live_bpm), rows6[-1][0] + DT, DT)
    g.check(not d6._auth_on,
            "conf under KEEP_CONF must release the beat authority")
    # ...and a FRESH lock below MIN_CONF never takes it in the first place
    lock_f = FakeLock(sb, sp, t0, pos0_s=88.0)
    lock_f.conf = 0.65
    d7 = make_director(lock_f)
    rows7 = run(d7, t0, 5.0)
    g.check(not d7._auth_on,
            "a fresh lock at conf 0.65 must NOT take beat authority "
            "(TAKE threshold is 0.7)")


# ══════════════════════════════════════════════════════════════════════
# v4 DROP ARCS (CHOREOGRAPHY 8.3; annexes RC + RD) — groups 11-15
# ══════════════════════════════════════════════════════════════════════
def arc_artifacts(bpm: float, drop_beats, *, profile: str = "dubstep_bass",
                  section_after: int = 128, n_beats: int = 6000,
                  ceremony: int = 0, arcs=None, escalations=None,
                  finales=None, song: str = SONG, name: str = TITLE):
    """fake_artifacts at an arbitrary BPM, with the v4 per-drop arc plan
    (arc / escalation / finale) when given. Ceremony defaults to 0 so the
    block clock is audited without a trench dimming the room around it."""
    bps = bpm / 60.0
    dur = n_beats / bps
    songbrain = {
        "schema_version": 1, "name": name, "song_key": song,
        "duration_s": dur,
        "grid": {"source": "madmom_dbn", "n_beats": n_beats,
                 "n_downbeats": n_beats // 4, "beats_per_bar": 4,
                 "fault_rate": 0.0, "gap_rate": 0.0,
                 "grid_confidence": 1.0, "bpm_octave_confidence": 0.95,
                 "octave_ratio": 1.0, "disputed": False,
                 "beat_reliable": True},
        "bpm": {"global": bpm, "variable": False},
        "segments": [{"start": 0.0, "end": dur, "start_beat": 0,
                      "end_beat": n_beats, "label": "verse",
                      "section": "steady", "look": "groove",
                      "palette": "ultra"}],
        "drops": [{"t": b / bps, "beat": b, "confidence": "high"}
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
    pdrops = []
    for i, b in enumerate(drop_beats):
        e = {"beat": b, "ceremony": ceremony, "reveal": "unison_pop",
             "gasp_planned": False, "confidence": "high"}
        if arcs is not None:
            e["arc"] = arcs[i]
        if escalations is not None:
            e["escalation"] = escalations[i]
        if finales is not None:
            e["finale"] = finales[i]
        pdrops.append(e)
    showplan = {
        "schema_version": 1, "profile": profile, "beats_per_bar": 4,
        "palette": {"primary": "ultra", "secondary": "ocean",
                    "family": ["ultra", "ocean", "bloodmoon"]},
        "opening_look": "groove",
        "cast": {"mover_programs": ["line_wave"], "laser_cues": ["beat_step"],
                 "led_programs": ["embers"]},
        "sections": sections,
        "drops": pdrops,
        "moments": [],
        "budgets": {"strobe_budget_s": 10.0, "gasp_max_per_song": 1,
                    "moment_min_beats": 32},
    }
    return songbrain, showplan


def phase_seq(rows):
    seq: list = []
    for _, f, _ in rows:
        if f.drop_count and (not seq or seq[-1] != f.drop_phase):
            seq.append(f.drop_phase)
    return seq


def group_11(g: Group) -> None:
    """The block clock: a 32-bar locked sustain at 124 and 174 BPM walks
    IMPACT -> RIDE blocks -> FILLs -> SWITCHes -> RESOLVE with every block
    boundary on an 8-bar mark (measured from the fired slam, +-1 tick), the
    fill occupying exactly the last bar of each block, the finale
    "everything" cell in the last block, and RESOLVE firing under lock-loss
    once the loudness-hold releases."""
    for bpm, profile, arc in ((124.0, "dubstep_bass", "wub"),
                              (174.0, "dnb", "chase")):
        tag = "%.0f BPM" % bpm
        bps = bpm / 60.0
        bar_s = 4.0 / bps
        t0 = time.perf_counter() + 5000.0
        drop_beat = 400
        sb, sp = arc_artifacts(bpm, [drop_beat], profile=profile,
                               section_after=128,
                               arcs=[arc], escalations=[1], finales=[True])
        lock = FakeLock(sb, sp, t0, pos0_s=(drop_beat - 40) / bps)
        d = make_director(lock)
        rows = run(d, t0, 40.0 / bps + 32.0 * bar_s + 12.0,
                   state_fn=lambda now, _b=bpm: audio(now, t0, bpm=_b))

        slams = [r for a, r in zip(rows, rows[1:])
                 if r[1].drop_count != a[1].drop_count]
        if not g.check(len(slams) == 1, "%s: %d slams" % (tag, len(slams))):
            continue
        slam_t = slams[0][1].last_drop_t
        arcrows = [(now, f) for now, f, _ in rows if f.drop_arc]
        g.check(bool(arcrows) and all(f.drop_arc == arc for _, f in arcrows),
                "%s: drop_arc is the plan's %r for the whole envelope" % (tag, arc))

        # IMPACT is bar 0, and the hit/burst envelope keeps the v2 shape
        hit = next((f for _, f, _ in rows if f.drop_phase == "hit"), None)
        if g.check(hit is not None, "%s: no hit frame" % tag):
            g.check(hit.drop_env == 1.0 and hit.drop_block == 0
                    and hit.drop_fill == 0.0 and hit.drop_bar < 1.0,
                    "%s: IMPACT = bar 0, env 1.0, no fill" % tag)
        bursts = [f for _, f, _ in rows if f.drop_phase == "burst"]
        g.check(bool(bursts) and all(0.65 - 1e-6 <= f.drop_env <= 1.0
                                     for f in bursts),
                "%s: burst keeps the v2 1.0->0.65 shape" % tag)
        g.check(all(abs(f.drop_section_bars - 32.0) < 0.1 for _, f in arcrows
                    if f.drop_phase in ("hit", "burst", "sustain")),
                "%s: drop_section_bars = 32 (known end)" % tag)

        # SWITCH boundaries on the 8-bar marks, +-1 tick from the slam
        for blk in (1, 2, 3):
            t_sw = next((now for now, f in arcrows if f.drop_block == blk),
                        None)
            if not g.check(t_sw is not None,
                           "%s: block %d never arrived" % (tag, blk)):
                continue
            err = t_sw - (slam_t + blk * 8.0 * bar_s)
            g.check(0.0 <= err <= DT + 1e-6,
                    "%s: block %d boundary off by %.1f ms"
                    % (tag, blk, 1e3 * err))

        # FILL: exactly the last bar of each block, 0 -> 1, sustain only
        bad = None
        for now, f in arcrows:
            if f.drop_phase == "sustain":
                want = max(0.0, (f.drop_bar % 8.0) - 7.0)
                if abs(want - f.drop_fill) > 1e-6:
                    bad = "fill %.3f at bar %.3f" % (f.drop_fill, f.drop_bar)
                    break
            elif f.drop_fill != 0.0:
                bad = "fill %.3f during %r" % (f.drop_fill, f.drop_phase)
                break
        g.check(bad is None, "%s: %s" % (tag, bad))

        # escalation rides at the plan's 1; the finale block publishes 3
        esc = {}
        for _, f in arcrows:
            if f.drop_phase == "sustain":
                esc.setdefault(int(f.drop_block), f.drop_escalation)
        g.check(esc.get(1) == 1 and esc.get(2) == 1,
                "%s: escalation 1 in the ride blocks (got %r)" % (tag, esc))
        g.check(esc.get(3) == 3,
                "%s: the last cell is the everything cell (got %r)"
                % (tag, esc.get(3)))

        # RESOLVE at the 32-bar section end; frozen defaults once it is over
        t_tail = next((now for now, f, _ in rows
                       if f.drop_phase == "tail"), None)
        if g.check(t_tail is not None, "%s: no RESOLVE" % tag):
            g.check(abs(t_tail - (slam_t + 32.0 * bar_s)) <= 2 * DT,
                    "%s: RESOLVE landed %.2f s off the section end"
                    % (tag, t_tail - (slam_t + 32.0 * bar_s)))
        f_end = rows[-1][1]
        g.check(f_end.drop_arc == "" and f_end.drop_bar == -1.0
                and f_end.drop_block == -1 and f_end.drop_fill == 0.0
                and f_end.drop_section_bars == -1.0
                and f_end.drop_escalation == 0,
                "%s: arc fields back to frozen defaults after the envelope"
                % tag)

    # lock-loss mid-sustain: blocks keep ticking on the wall/live clock and
    # RESOLVE still fires once the loudness-hold releases (no immortal drop)
    t0 = time.perf_counter() + 5500.0
    sb, sp = arc_artifacts(124.0, [400], profile="dubstep_bass",
                           section_after=128, arcs=["wub"])
    lock = FakeLock(sb, sp, t0, pos0_s=(400 - 40) / (124.0 / 60.0))
    d = make_director(lock)
    lost = {"t": 0.0}

    def losing(now):
        f = d.snapshot()
        if lost["t"] == 0.0 and f.drop_block >= 1:
            lock.state = "LOST"
            lost["t"] = now
        mag = 400.0 if (lost["t"] == 0.0 or now < lost["t"] + 18.0) else 2.0
        return audio(now, t0, bpm=124.0, mag=mag)

    rows = run(d, t0, 70.0, state_fn=losing)
    if g.check(lost["t"] > 0.0, "lock-loss case never reached block 1"):
        after = [(now, f) for now, f, _ in rows if now > lost["t"]]
        blocks = [f.drop_block for _, f in after if f.drop_arc]
        g.check(bool(blocks) and max(blocks) > blocks[0],
                "blocks keep advancing after lock-loss (wall timer)")
        g.check(after[-1][1].drop_phase == "none"
                and any(f.drop_phase == "tail" for _, f in after),
                "RESOLVE fired under lock-loss (final phase %r)"
                % after[-1][1].drop_phase)


def group_12(g: Group) -> None:
    """Unlocked auto-extend (RC rec 4): a default-profile reactive drop is
    PROMOTED back into sustain at 0.6 when its tail ends loud, rides the
    loudness-hold while loud >= 0.45, and collapses to RESOLVE within the
    grace once the room cools."""
    t0 = time.perf_counter() + 6000.0
    d = make_director(None)
    drop_at = t0 + 10.0
    quiet_at = t0 + 40.0

    def state(now):
        return audio(now, t0, mag=(400.0 if now < quiet_at else 160.0),
                     drop_t=(drop_at if now >= drop_at else 0.0))

    rows = run(d, t0, 55.0, state_fn=state)
    proms = [(now, f) for now, f, _ in rows if f.drop_phase == "sustain"]
    if not g.check(bool(proms), "the tail never promoted to sustain"):
        return
    t_prom, f_prom = proms[0]
    tail_end = drop_at + 2.6 + 5.4        # the default profile's v2 envelope
    g.check(tail_end - 0.8 <= t_prom <= tail_end + 2 * DT,
            "promotion lands as the tail ends (t+%.2f s, tail end %.2f)"
            % (t_prom - drop_at, tail_end - drop_at))
    g.check(abs(f_prom.drop_env - 0.6) < 1e-6,
            "promoted plateau rides at 0.6 (got %.2f)" % f_prom.drop_env)
    g.check(f_prom.drop_arc == "chase",
            "unplanned drop wears the vibe-default arc (got %r)"
            % f_prom.drop_arc)
    g.check(f_prom.drop_section_bars == -1.0,
            "promoted sustain is open-ended (the loudness-hold owns it)")
    at_hold = min(rows, key=lambda r: abs(r[0] - (quiet_at - 0.5)))[1]
    g.check(at_hold.drop_phase == "sustain",
            "the hold carries the plateau while loud >= 0.45 (phase %r "
            "21 s after promotion)" % at_hold.drop_phase)
    t_tail = next((now for now, f, _ in rows
                   if now > quiet_at and f.drop_phase == "tail"), None)
    if g.check(t_tail is not None, "the hold never released to RESOLVE"):
        g.check(t_tail - quiet_at <= 4.0,
                "RESOLVE within the grace of the loudness sag (%.1f s)"
                % (t_tail - quiet_at))
    g.check(rows[-1][1].drop_count == 1,
            "no re-fire during the plateau (count %d)"
            % rows[-1][1].drop_count)


def group_13(g: Group) -> None:
    """BIG DROP (RC rec 5): mid-sustain = +16 bars, escalation +1, an
    immediate SWITCH, debounced 2 s; outside a drop = the full drop path
    with escalation 1, the session-cycle arc and an open-ended sustain.
    Never a gasp, never a re-fired envelope."""
    t0 = time.perf_counter() + 7000.0
    sb, sp = arc_artifacts(120.0, [256], profile="dubstep_bass",
                           section_after=32, arcs=["wub"],
                           escalations=[0])
    lock = FakeLock(sb, sp, t0, pos0_s=120.0)     # 4 bars out, slam t0+8
    d = make_director(lock)
    press = {"r1": None, "r2": None}

    def punch(now, row):
        _, f, _ = row
        if press["r1"] is None and f.drop_phase == "sustain" \
                and f.drop_bar >= 4.0:
            press["r1"] = d.big_drop(now=now)
            press["r2"] = d.big_drop(now=now + 0.5)   # inside the debounce

    rows = run(d, t0, 65.0, on_tick=punch)
    if not g.check(press["r1"] is not None, "never reached sustain bar 4"):
        return
    g.check(press["r1"]["ok"] and press["r1"]["action"] == "extend",
            "mid-sustain press takes the extend path (%r)" % press["r1"])
    g.check(not press["r2"]["ok"],
            "second press inside 2 s is debounced (%r)" % press["r2"])
    ext = [f for _, f, _ in rows if f.drop_arc and f.drop_section_bars > 20.0]
    if g.check(bool(ext), "the section never extended"):
        g.check(abs(ext[0].drop_section_bars - 24.0) < 0.1,
                "extended 8 -> 24 bars (got %.1f)" % ext[0].drop_section_bars)
        g.check(ext[0].drop_escalation == 1,
                "escalation stepped 0 -> 1 (got %d)" % ext[0].drop_escalation)
        g.check(ext[0].drop_block >= 1,
                "immediate SWITCH: block advanced (got %d)" % ext[0].drop_block)
    late = min(rows, key=lambda r: abs(r[0] - (t0 + 8.0 + 16.0 * 2.0)))[1]
    g.check(late.drop_phase == "sustain",
            "the plateau outlives its original 8-bar end (phase %r at "
            "bar 16)" % late.drop_phase)
    g.check(rows[-1][1].drop_count == 1,
            "BIG DROP never re-fires a live envelope (count %d)"
            % rows[-1][1].drop_count)
    g.check(min(f.room_dim for _, f, _ in rows) >= 1.0 - 1e-9,
            "BIG DROP never dims or gasps the room")
    t_tail = next((now for now, f, _ in rows if f.drop_phase == "tail"), None)
    if g.check(t_tail is not None, "the extended plateau never resolved"):
        g.check(abs(t_tail - (t0 + 8.0 + 24.0 * 2.0)) <= 2 * DT,
                "RESOLVE lands at the EXTENDED end (err %.2f s)"
                % (t_tail - (t0 + 8.0 + 24.0 * 2.0)))

    # outside a drop: the full path
    t0b = time.perf_counter() + 8000.0
    d2 = make_director(None)
    fired = {"r": None}

    def fire_once(now, row):
        if fired["r"] is None and now - t0b > 2.0:
            fired["r"] = d2.big_drop(now=now)

    rows2 = run(d2, t0b, 20.0, on_tick=fire_once)
    g.check(fired["r"] is not None and fired["r"]["ok"]
            and fired["r"]["action"] == "fire",
            "outside a drop the press takes the fire path (%r)" % fired["r"])
    hits = [f for _, f, _ in rows2 if f.drop_phase == "hit"]
    if g.check(bool(hits) and rows2[-1][1].drop_count == 1,
               "the full drop path fired exactly once"):
        g.check(hits[0].room_dim == 1.0 and hits[0].grand_master == 1.0,
                "the hit is FULL — no gasp ever")
        g.check(hits[0].drop_arc == "chase" and hits[0].drop_escalation == 1,
                "session-cycle arc, escalation starts at 1 (%r/%d)"
                % (hits[0].drop_arc, hits[0].drop_escalation))
    sus = [f for _, f, _ in rows2 if f.drop_phase == "sustain"]
    g.check(bool(sus) and sus[0].drop_section_bars == -1.0
            and abs(sus[0].drop_env - 0.6) < 1e-6,
            "sustain latched open-ended at 0.6 under the loudness-hold")


def group_14(g: Group) -> None:
    """Second wind (RC rec 6): with the next planned drop within 32 bars,
    the room hands afterglow to PEAK — palette held, never groove — until
    the paired drop lands."""
    t0 = time.perf_counter() + 9000.0
    sb, sp = arc_artifacts(120.0, [256, 352], profile="dubstep_bass",
                           section_after=32)
    lock = FakeLock(sb, sp, t0, pos0_s=120.0)
    d = make_director(lock)
    slam1 = t0 + 8.0
    env_end = slam1 + 16.0 + 8.0          # 8-bar sustain + 8 s tail

    def state(now):
        # the DJ cools the room between the paired drops: energy sinks well
        # under the peak-exit threshold, so v3 would sink to groove here
        return audio(now, t0, mag=(400.0 if now < env_end + 1.0 else 150.0))

    rows = run(d, t0, 60.0, state_fn=state)
    gap = [(now, f) for now, f, _ in rows
           if f.drop_phase == "none" and f.drop_count == 1]
    if not g.check(bool(gap), "no inter-drop gap observed (harness)"):
        return
    g.check(all(f.look != "groove" for _, f in gap),
            "the room never sinks to groove between paired drops")
    late = [f for now, f in gap if now >= env_end + 4.0]
    g.check(bool(late) and all(f.look == "peak" for f in late),
            "second wind holds PEAK through the cooled-down gap")
    pals = {f.palette for _, f in gap}
    g.check(len(pals) == 1,
            "the palette is held through the gap (saw %r)" % sorted(pals))
    g.check(rows[-1][1].drop_count == 2, "the paired drop still fired")


def group_15(g: Group) -> None:
    """drop_arc == '' identity: a profile with no arc (tech_house) and the
    config kill switch both keep every arc field at its frozen default and
    render the exact v2 envelope — no promotion, no loudness-hold, no
    block clock — however loud the room stays."""
    t0 = time.perf_counter() + 11000.0
    sb, sp = arc_artifacts(120.0, [256], profile="tech_house",
                           section_after=64)
    lock = FakeLock(sb, sp, t0, pos0_s=120.0)
    d = make_director(lock)
    rows = run(d, t0, 30.0)
    g.check(rows[-1][1].drop_count == 1, "tech_house slam fired (harness)")
    g.check(all(f.drop_arc == "" and f.drop_bar == -1.0
                and f.drop_block == -1 and f.drop_fill == 0.0
                and f.drop_section_bars == -1.0 and f.drop_escalation == 0
                for _, f, _ in rows),
            "tech_house: every arc field stays at its frozen default")
    g.check(phase_seq(rows) == ["hit", "burst", "tail", "none"],
            "tech_house: the exact v2 envelope, loud room or not (%r)"
            % phase_seq(rows))

    # the config kill switch on a default-profile reactive drop
    t0b = time.perf_counter() + 12000.0
    d2 = make_director(None)
    d2._arc_enabled = False               # DROP_ARCS_ENABLED = False
    drop_at = t0b + 5.0
    rows2 = run(d2, t0b, 25.0,
                state_fn=lambda now: audio(now, t0b,
                                           drop_t=(drop_at
                                                   if now >= drop_at
                                                   else 0.0)))
    g.check(all(f.drop_arc == "" and f.drop_bar == -1.0
                and f.drop_block == -1 and f.drop_fill == 0.0
                and f.drop_section_bars == -1.0 and f.drop_escalation == 0
                for _, f, _ in rows2),
            "kill switch: every arc field stays at its frozen default")
    g.check(phase_seq(rows2) == ["hit", "burst", "tail", "none"],
            "kill switch: v2 envelope exactly — no promotion at a loud "
            "tail end (%r)" % phase_seq(rows2))


def group_16(g: Group) -> None:
    """GRADUATED RESPONSE (docs/DROP_DETECTION_PLAN.md option (e)).

    The trained drop head fires at 0.99 but only the >= 0.995 band is precise
    enough (0.77 held out) to be allowed to start a 48-bar sustain. Below it a
    reactive drop is a SOFT impact: hit + burst + tail, no plateau, and
    _update_sustain may not promote it — the same room state group 12 promotes
    at conf 0.0. Audited here:

      a) soft never promotes, in a room loud enough that group 12 does;
      b) conf 0.0 (heuristic / manual — no NN opinion) is byte-identical to
         group 12: the v3 fallback identity is untouched by this feature;
      c) a soft impact whose confidence RIPENS past the bar during its burst
         upgrades and promotes after all (the live head's probability crosses
         0.995 a beat or two after the fire, not at it);
      d) the same ripening AFTER the burst is too late — no resurrection
         under a decaying tail;
      e) a sustain-profile soft drop gets no plateau at the latch either.
    """
    arc_thr = float(getattr(cfg, "NN_DROP_ARC_THRESHOLD", 0.995) or 0.995)
    soft_conf = arc_thr - 0.005
    tail_end = 2.6 + 5.4                  # the default profile's v2 envelope

    def loud_run(conf, ripen_to=None, ripen_at=None, profile_lock=None,
                 seconds=55.0):
        t0 = time.perf_counter() + random.uniform(20000.0, 60000.0)
        d = make_director(profile_lock)
        drop_at = t0 + 10.0

        def state(now):
            c = conf
            if (ripen_to is not None and now >= drop_at + ripen_at):
                c = ripen_to
            return audio(now, t0, mag=400.0,
                         drop_t=(drop_at if now >= drop_at else 0.0),
                         drop_conf=(c if now >= drop_at else 0.0))
        return d, drop_at, run(d, t0, seconds, state_fn=state)

    # (a) soft impact: no plateau, no promotion, no arc — in a LOUD room
    _, drop_at, rows = loud_run(soft_conf)
    seq = phase_seq(rows)
    g.check(seq == ["hit", "burst", "tail", "none"],
            "soft impact keeps the v2 envelope in a loud room (%r)" % seq)
    g.check(all(f.drop_phase != "sustain" for _, f, _ in rows),
            "soft impact never reaches a sustain plateau")
    g.check(all(f.drop_arc == "" for _, f, _ in rows),
            "soft impact never starts an arc")
    g.check(rows[-1][1].drop_count == 1,
            "soft impact still counts as one drop (count %d)"
            % rows[-1][1].drop_count)

    # (b) identity: no NN opinion at all -> exactly the group-12 promotion
    _, drop_at, rows0 = loud_run(0.0)
    proms = [(now, f) for now, f, _ in rows0 if f.drop_phase == "sustain"]
    if g.check(bool(proms),
               "conf 0.0 must still promote — the v3 fallback identity"):
        t_prom, f_prom = proms[0]
        g.check(abs((t_prom - drop_at) - tail_end) <= 0.8 + 2 * DT,
                "conf 0.0 promotes at the tail end exactly as before "
                "(t+%.2f s)" % (t_prom - drop_at))
        g.check(abs(f_prom.drop_env - 0.6) < 1e-6,
                "conf 0.0 plateau still rides at 0.6 (got %.2f)"
                % f_prom.drop_env)

    # (c) the confidence ripens INSIDE the burst -> upgrade, then promote
    _, drop_at, rows_up = loud_run(soft_conf, ripen_to=arc_thr + 0.002,
                                   ripen_at=1.0)
    proms = [f for _, f, _ in rows_up if f.drop_phase == "sustain"]
    g.check(bool(proms),
            "a soft impact that clears the bar during its burst upgrades "
            "and promotes")

    # (d) ripening after the burst is too late
    _, drop_at, rows_late = loud_run(soft_conf, ripen_to=arc_thr + 0.002,
                                     ripen_at=4.0)
    g.check(all(f.drop_phase != "sustain" for _, f, _ in rows_late),
            "confidence arriving after the burst does NOT resurrect a "
            "plateau under a decaying tail")

    # (e) a sustain profile's soft drop is latched flat too
    t0 = time.perf_counter() + 90000.0
    sb, sp = arc_artifacts(120.0, [4000], profile="dubstep_bass",
                           section_after=128, arcs=["wub"])
    lock = FakeLock(sb, sp, t0, pos0_s=10.0)      # locked, but no slam near
    d = make_director(lock)
    drop_at = t0 + 6.0
    rows_p = run(d, t0, 30.0,
                 state_fn=lambda now: audio(
                     now, t0, mag=400.0,
                     drop_t=(drop_at if now >= drop_at else 0.0),
                     drop_conf=(soft_conf if now >= drop_at else 0.0)))
    g.check(all(f.drop_phase != "sustain" for _, f, _ in rows_p),
            "a sustain-profile soft drop gets no plateau at the latch "
            "(phases %r)" % phase_seq(rows_p))


def group_17(g: Group) -> None:
    """The DETECTOR side of the same plan: structure.AttackGate (Phase 2).

    The gate is what stops a third of the heuristic's false fires, and it is
    the one piece of this work that changes what `is_drop` means. Its contract:
    disabled it is the identity function (the pre-2026-08-18 detector, which is
    what the sim's synthetic timelines and the fallback path rely on); enabled
    it defers publication by exactly the confirm window and suppresses
    candidates whose low band did not actually jump. Also asserted: the
    breakdown -> drop branch is gone (zero fires in 130 min of held-out audio,
    2.2% state occupancy — it was untestable dead weight)."""
    import numpy as np
    from structure import AttackGate, StructureTracker

    fr = 86.13
    post = float(getattr(cfg, "STRUCT_DROP_ATTACK_POST_S", 0.5))
    lag = 0.05 + post

    def drive(gate, levels, cand_at):
        """Push `levels` (dB) one frame at a time, arming at frame cand_at.
        Returns the frame the gate published on, or -1."""
        for i, v in enumerate(levels):
            fired, _ = gate.update(v, i == cand_at)
            if fired:
                return i
        return -1

    n = int(20.0 * fr)
    cand = int(10.0 * fr)
    # a real slam: +12 dB from the frame after the candidate
    loud = np.full(n, 40.0)
    loud[cand + 1:] = 52.0
    # a fizzle: the level never moves
    flat = np.full(n, 40.0)

    off = AttackGate(fr, min_db=0.0)
    g.check(drive(off, loud, cand) == cand,
            "disabled gate is the identity function (same frame, no latency)")
    off2 = AttackGate(fr, min_db=0.0)
    g.check(drive(off2, flat, cand) == cand,
            "disabled gate passes a candidate with no jump at all")

    on = AttackGate(fr, min_db=6.0)
    fired_at = drive(on, loud, cand)
    g.check(fired_at > 0, "enabled gate never confirmed a real +12 dB slam")
    if fired_at > 0:
        g.check(abs((fired_at - cand) / fr - lag) <= 2.0 / fr,
                "confirm latency is the configured window (%.3f s, want "
                "%.3f s)" % ((fired_at - cand) / fr, lag))
    on2 = AttackGate(fr, min_db=6.0)
    g.check(drive(on2, flat, cand) == -1,
            "enabled gate suppresses a candidate the lows never followed")
    on3 = AttackGate(fr, min_db=6.0)
    g.check(drive(on3, loud, 0) == -1,
            "gate fails CLOSED with no trailing history (song start)")

    # ── tracker level: the gate filters publication, not belief ───────
    def synth():
        """steady -> a high-band build starving the lows -> a bass slam."""
        rows = []
        for i in range(int(30.0 * fr)):
            t = i / fr
            if t < 8.0:                       # steady
                lo, hi = 1.0, 1.0
            elif t < 16.0:                    # build: highs swell, lows starve
                lo, hi = 0.6, 1.0 + 1.6 * (t - 8.0) / 8.0
            else:                             # slam
                lo, hi = 9.0, 1.2
            rows.append((lo, hi))
        return rows

    def replay(attack_db, slam_scale=1.0):
        st = StructureTracker(fr, attack_db=attack_db)
        fires, sections = [], []
        for i, (lo, hi) in enumerate(synth()):
            t = i / fr
            lo = lo * slam_scale if t >= 16.0 else lo
            onset = (i % int(fr / 2)) == 0
            if st.update(lo, hi, 0.5 + 0.05 * lo, onset, onset, 1.0 / fr):
                fires.append(i / fr)
            sections.append(st.section)
        return fires, sections

    raw_fires, raw_sect = replay(0.0)
    gated_fires, gated_sect = replay(6.0)
    if g.check(bool(raw_fires), "the synthetic build/slam never fired at all"):
        g.check(raw_sect == gated_sect,
                "the gate changes what the room is TOLD, never what the "
                "tracker believes (section trajectories differ)")
        if g.check(bool(gated_fires),
                   "the gate swallowed an unambiguous synthetic slam"):
            g.check(abs((gated_fires[0] - raw_fires[0]) - lag) <= 3.0 / fr,
                    "the gated fire is the raw fire plus the confirm window "
                    "(%.3f s)" % (gated_fires[0] - raw_fires[0]))

    # ── the retired breakdown -> drop branch ──────────────────────────
    st = StructureTracker(fr, attack_db=0.0)
    fired = False
    for i in range(int(30.0 * fr)):
        t = i / fr
        if t < 6.0:
            lo, loud_v, onset = 1.0, 1.0, (i % int(fr / 2)) == 0
        elif t < 12.0:                        # breakdown: quiet, no onsets
            lo, loud_v, onset = 0.05, 0.05, False
        else:                                 # the lows come roaring back
            lo, loud_v, onset = 6.0, 1.4, (i % int(fr / 2)) == 0
        if st.update(lo, 1.0, loud_v, onset, onset, 1.0 / fr):
            fired = True
    g.check(not fired,
            "breakdown -> drop is retired: a bass slam out of a breakdown "
            "no longer fires is_drop")


# ══════════════════════════════════════════════════════════════════════
# group 18 — v4.3 APRON deployment, Director half (CHOREOGRAPHY 10)
# ══════════════════════════════════════════════════════════════════════
def group_18(g: Group) -> None:
    """The Director's three v4.3 jobs: the ceremony's FOCUS <-> apron reveal
    ring, crowd_dip in the PEAK moment-fallback rotation (priced, and it
    TAKES the slot rather than adding one), and arc C entering the big_room
    rotation through the config override."""
    saved = {k: getattr(cfg, k, None)
             for k in ("MH_APRON_AVAILABLE", "MH_APRON_TILT")}
    t_lo, t_hi = sorted((float(cfg.MH_TILT_MIN), float(cfg.MH_TILT_MAX)))
    a_lo, a_hi = sorted((float(getattr(cfg, "MH_APRON_TILT_LO", -1.0)),
                         float(getattr(cfg, "MH_APRON_TILT_HI", -1.0))))

    # ── (1) the reveal ring alternates, and only at level >= 2 ───────
    try:
        # The SHIPPED geometry, armed: under the two-band tilt model
        # (CHOREOGRAPHY 8.6) the recorded wash aim is reachable — it lives
        # in the APRON band, the second band, not in the show window. What
        # is unreachable is an aim in neither band, which is (2).
        cfg.MH_APRON_AVAILABLE = True
        cfg.MH_APRON_TILT = 0.5 * (a_lo + a_hi)
        t0 = time.perf_counter()
        drops = [256, 416, 576, 736]
        sb, sp = fake_artifacts(drops, section_after=32, n_beats=1200)
        lock = FakeLock(sb, sp, t0, pos0_s=88.0)
        d = make_director(lock)
        rows = run(d, t0, (736 / 2.0 - 88.0) + 10.0)

        poses, seen = [], None
        for _now, f, stage in rows:
            if stage in ("converge", "blinks") and f.drop_ceremony >= 2:
                if f.ceremony_pose != seen:
                    seen = f.ceremony_pose
                    poses.append(seen)
        uniq = [p for p in poses if p is not None]
        g.check("apron" in uniq,
                "no ceremony ever converged onto the apron across 4 planned "
                "drops (poses seen: %r)" % uniq)
        g.check("" in uniq,
                "every ceremony dived - the ring ALTERNATES FOCUS and the "
                "apron dip (poses seen: %r)" % uniq)
        g.check(all(f.ceremony_pose == "" for _n, f, _s in rows
                    if f.drop_ceremony < 2),
                "ceremony_pose published below level 2 - the convergence "
                "itself only exists at 2+")
        g.check(all(f.ceremony_pose in ("", "apron") for _n, f, _s in rows),
                "ceremony_pose published a value no surface knows")
        # the slam clears it, like every other ceremony field
        after = [f for _n, f, _s in rows
                 if f.drop_phase == "hit" and f.drop_ceremony == 0]
        g.check(after and all(f.ceremony_pose == "" for f in after),
                "ceremony_pose survived the slam")

        # ── (2) a rig that cannot AIM there never spends the alternate,
        # flag or no flag: a wash aim in NEITHER band (here: inside the
        # show window, which is the crowd airspace and not a strip anyone
        # surveyed) and an unarmed feature both have to read as "no dip".
        cfg.MH_APRON_TILT = t_lo + 0.85 * (t_hi - t_lo)
        t0 = time.perf_counter()
        lock2 = FakeLock(sb, sp, t0, pos0_s=88.0)
        d2 = make_director(lock2)
        rows2 = run(d2, t0, (416 / 2.0 - 88.0) + 10.0)
        g.check(all(f.ceremony_pose == "" for _n, f, _s in rows2),
                "the apron alternate was published against a wash aim that "
                "is in neither band - no gesture can reach it, so the ring "
                "must not spend itself on it")
        cfg.MH_APRON_AVAILABLE = False
        cfg.MH_APRON_TILT = 0.5 * (a_lo + a_hi)
        t0 = time.perf_counter()
        d3 = make_director(FakeLock(sb, sp, t0, pos0_s=88.0))
        rows3 = run(d3, t0, (416 / 2.0 - 88.0) + 10.0)
        g.check(all(f.ceremony_pose == "" for _n, f, _s in rows3),
                "the apron alternate was published with the feature off")
    finally:
        for k, v in saved.items():
            setattr(cfg, k, v)

    # ── (3) crowd_dip joins the PEAK fallback, priced ────────────────
    d = make_director()
    d.set_night_arc(1.0)                  # declared peak: the full allowance
    ok_n = 0
    for _ in range(40):
        if d._budget.ok("crowd_dip", 2, 8.0 * 3600.0, 0.0, 1.0):
            d._budget.spend("crowd_dip", 0.0)
            ok_n += 1
    g.check(ok_n <= 3,
            "the crowd dip is priced <= 3/night; the budget allowed %d"
            % ok_n)
    d2 = make_director()
    d2.set_night_arc(0.0)                 # warm-up: the rarest allowance
    warm = 0
    for _ in range(40):
        if d2._budget.ok("crowd_dip", 2, 8.0 * 3600.0, 0.0, 0.0):
            d2._budget.spend("crowd_dip", 0.0)
            warm += 1
    g.check(warm < ok_n,
            "the warm-up gets the same dive allowance as the declared peak "
            "(%d vs %d) - the night arc is supposed to price it" % (warm, ok_n))

    # ── (4) arc C enters the big_room rotation ───────────────────────
    d3 = make_director()
    d3._profile = profiles.get("big_room")
    cycle = d3._arc_cycle()
    g.check("canopy" in cycle,
            "arc C (canopy) is not in big_room's rotation: %r" % (cycle,))
    seen_arcs, last = set(), ""
    for _ in range(12):
        d3._arc_last = last
        a = d3._pick_arc()
        g.check(a != last or len(cycle) < 2,
                "the rotation repeated %r back to back" % a)
        seen_arcs.add(a)
        last = a
    g.check("canopy" in seen_arcs,
            "12 unplanned big_room drops never drew arc C (%r)"
            % sorted(seen_arcs))
    # a bad override cannot poison the rotation
    over = getattr(cfg, "ARC_CYCLE_OVERRIDE", {})
    try:
        cfg.ARC_CYCLE_OVERRIDE = {"big_room": ("nonsense", "alsobad")}
        g.check(d3._arc_cycle() == tuple(d3._profile.arc_cycle),
                "an override of unknown arc ids was trusted: %r"
                % (d3._arc_cycle(),))
        cfg.ARC_CYCLE_OVERRIDE = {"big_room": ("canopy",)}
        g.check(len(d3._arc_cycle()) >= 2,
                "a one-entry override survived - 'never the same arc twice' "
                "would stop holding by construction")
    finally:
        cfg.ARC_CYCLE_OVERRIDE = over


def main() -> int:
    groups = [Group(1, "full ceremony: trench -> gasp -> slam -> sustain"),
              Group(2, "gasp gate: conf 0.8 = level 2, no gasp"),
              Group(3, "abort: 1-bar ease back to cruise"),
              Group(4, "v2 identity at timeline_conf 0"),
              Group(5, "novelty budgets degrade ceremony"),
              Group(6, "wled_builtin refuses ceremonies"),
              Group(7, "operator drop absorbs ceremony; suppression window"),
              Group(8, "per-song resets: moments, sustain, artifacts, title"),
              Group(9, "octave reconciliation (half-time live grid)"),
              Group(10, "timeline beat authority vs a flapping BeatClock"),
              Group(11, "drop arc: block clock at 124 + 174 BPM (8.3)"),
              Group(12, "auto-extend: promotion + loudness-hold (unlocked)"),
              Group(13, "BIG DROP: extend/escalate/switch + full fire"),
              Group(14, "second wind: paired drops keep PEAK"),
              Group(15, "drop_arc=='' identity (no arc = v3 exactly)"),
              Group(16, "graduated response: soft impact never promotes"),
              Group(17, "drop detector: attack gate + retired breakdown "
                        "branch"),
              Group(18, "v4.3 apron: ceremony ring, crowd_dip price, arc C "
                        "rotation (10)")]
    group_1(groups[0])
    group_2(groups[1])
    group_3(groups[2])
    group_4(groups[3])
    group_5(groups[4])
    group_6(groups[5])
    group_7(groups[6])
    group_8(groups[7])
    group_9(groups[8])
    group_10(groups[9])
    group_11(groups[10])
    group_12(groups[11])
    group_13(groups[12])
    group_14(groups[13])
    group_15(groups[14])
    group_16(groups[15])
    group_17(groups[16])
    group_18(groups[17])
    ok = True
    for grp in groups:
        ok = grp.report() and ok
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
