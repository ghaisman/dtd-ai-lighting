"""wire_drive.py — drive the REAL room and log the REAL wire.

RL-BRIEF §4.9 / §5.1 procedure step (3): "full render through the real
Director + DMXShow, LOCKED_HARD, against the cached analyzer sweep, with
the wire logger".

What is real here, and what is not:

  audio      the CACHED sweep of the song's own WAV through the real
             `soundserver.AudioAnalyzer` on a song clock (eval_show's
             `build_cache`, `logs/eval_cache/gate_<stem>.npz`). Beat grid,
             wub, kick/snare, sections, published FFT bands — the analyzer's
             own, replayed frame for frame.
  lock       a perfect SongLock view carrying the show's content key, which
             is what puts the TIMECODE layer into REFINING; LOCKED_HARD is
             then reached the ONLY way it can be — by the anchor tracker
             confirming the show's own anchors against those published
             bands. Nothing here forces the state.
  director   the real `show.director.Director`, stepped at DIRECTOR_FPS.
  wire       the real `dmx.show.DMXShow`, stepped through `_frame()` — the
             shipped frame body, with the real `_resolve_cue`, the real
             mover programs, the real laser cues, the real busk overlay,
             real `finalize()` and real `blit()` — at DMX_FPS, off a fake
             Art-Net link. The bytes are read back out of the universe
             buffers, which is the last thing before the socket.

The two clocks run on ONE injected 200 Hz master so the 100 Hz Director and
the 40 Hz DMX thread keep their real 2.5:1 relationship exactly instead of
beating against each other differently on every run.

Determinism is load-bearing: the dead-event probe below is a counterfactual
diff, and it is only sound if two renders of one show are byte-identical.
Nothing in `show/director.py`, `dmx/laser.py` or `dmx/mover_programs.py`
imports `random` and every clock is injected — but that is not sufficient
on its own, because `dmx/laser.py` keeps three deliberately MODULE-LEVEL
pieces of room state. `reset_room_state()` below documents the measurement
and puts them back to cold before every render; without it, run 2 of a show
is a different room from run 1.
"""
from __future__ import annotations

import dataclasses
import logging
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import numpy as np                                            # noqa: E402

import config as cfg                                          # noqa: E402
import dmx.show as dmx_show                                   # noqa: E402
import eval_show as ev                                        # noqa: E402
import show.timecode as tc                                    # noqa: E402
from dmx.show import DMXShow                                  # noqa: E402
from show.director import Director, SongLockView              # noqa: E402

MASTER_HZ = 200.0                # LCM of DIRECTOR_FPS (100) and DMX_FPS (40)
ONE_SHOT_TRACKS = ("moment", "accent", "triangle")


class FakeLink:
    """Art-Net stand-in. Counts datagrams so a dead frame loop is visible."""

    def __init__(self, ip=None, port=0) -> None:
        self.sent = 0

    def send(self, universe: int, data: bytes) -> None:
        self.sent += 1

    def close(self) -> None:
        pass


class _Shared:
    """SharedState stand-in: DMXShow.run() polls it; _frame() takes the
    state directly, so this only has to exist."""

    def __init__(self) -> None:
        self.state = None

    def snapshot(self):
        return self.state


class _Lock:
    """A perfect lock carrying the show's CONTENT KEY.

    The key, not the title: v1.3 made identity a content hash, and a
    harness that hands the Director a friendly name proves nothing about
    the path the live server takes."""

    def __init__(self, t0: float, key: str, title: str, conf: float = 0.99,
                 offset: float = 0.0) -> None:
        self.t0, self.key, self.title = t0, str(key), str(title)
        self.conf, self.offset = float(conf), float(offset)

    def view(self, now: float) -> SongLockView:
        return SongLockView(state="LOCKED", song_id=self.key, title=self.title,
                            conf=self.conf, pos_s=(now - self.t0) + self.offset,
                            scale=1.0, confirm_age_s=0.5)


def gate_cache_path(show) -> str:
    stem = os.path.splitext(os.path.basename(show.source_file))[0]
    stem = stem.lower().replace(" ", "_").replace("-", "_")
    while "__" in stem:
        stem = stem.replace("__", "_")
    return os.path.join(ROOT, "logs", "eval_cache", "gate_%s.npz" % stem)


def load_cached(show):
    """The cached analyzer sweep for this show's own WAV, built if absent."""
    path = gate_cache_path(show)
    if not os.path.isfile(path):
        wav = os.path.join(ROOT, show.source_file.replace("/", os.sep))
        if not os.path.isfile(wav):
            raise SystemExit("no audio for %s at %s" % (show.song, wav))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        song = {"session": os.path.splitext(os.path.basename(path))[0],
                "audio": wav}
        # build_cache writes to cache_path(session); point it at ours.
        ev.build_cache(song, force=False)
    return ev.CachedAudio(path)


def reset_room_state() -> dict:
    """Put the render path's MODULE-LEVEL room state back to cold.

    `dmx/laser.py` keeps three deliberately global things — the duty ledger
    `DUTY` (the night is one night however many cue instances render it),
    the flyover latch `_FLY` (the gesture belongs to the room, not to a
    cue) and the one-fast-voice watcher `_MOVER_WATCH` (keyed on id(head)).
    All three are right for a live process, which renders exactly one night
    and then exits. They are a trap for any harness that renders twice:
    with the SAME injected clock both times, run 2 starts with run 1's
    elapsed time on the ledger and run 1's `_FLY['seen']` already set, so
    the fan_wipe flyover launches on the first render and is refused on the
    second — two runs of one show, two different rooms. Measured here on
    Overthinker: 2 laser frames at 89.275-89.300 differ between run 1 and
    run 2 of the same show in one process (lit vs dark), and every run
    after the second matches run 2.

    Every render in this harness starts cold, which is the state a live
    show starts in, so the wire it logs is the wire the room would get.
    Returns what was cleared, for the record.
    """
    from dmx import laser as _laser
    before = {"duty_elapsed_s": round(_laser.DUTY.elapsed(), 3),
              "fly_t0": _laser._FLY.get("t0"),
              "mover_watch": len(_laser._MOVER_WATCH)}
    _laser.DUTY.reset()
    _laser._FLY.update({"t0": -1e9, "seen": -1.0, "dark": False})
    _laser._MOVER_WATCH.clear()
    return before


def render(show, cached, *, dur_s: float = None, drop_cue: int = None,
           timecode: bool = True, arm: bool = True, night_arc: float = 0.5,
           label: str = "", collect_dispatch: bool = True):
    """One full render. Returns (WireLog, info).

    `drop_cue` removes ONE authored cue by its index and changes nothing
    else — the leave-one-out counterfactual the dead-event probe needs.
    `timecode=False` renders the same audio with NO show file attached,
    which is the generative (auto) room and the byte-identity control.
    """
    reset_room_state()          # every render starts cold — see above
    dmx_show.ArtNetLink = FakeLink
    t0 = 500000.0
    clock = ev._SongClock(t0)
    shared = _Shared()
    d = Director(shared)
    d.set_night_arc(night_arc)
    if arm:
        d.arm_lasers(True)
    if timecode:
        d.attach_songlock(_Lock(t0, show.key, show.song))
        use = show
        if drop_cue is not None:
            use = dataclasses.replace(
                show, cues=tuple(c for c in show.cues if c.i != drop_cue))
        d.attach_timecode([use])
    else:
        d.attach_songlock(_Lock(t0, "", ""))
    dm = DMXShow(shared, director=d)

    ddt = 1.0 / float(getattr(cfg, "DIRECTOR_FPS", 100))
    mdt = 1.0 / float(getattr(cfg, "DMX_FPS", 40))
    base = 1.0 / MASTER_HZ
    d_every = max(1, int(round(ddt / base)))
    m_every = max(1, int(round(mdt / base)))
    dur = float(dur_s if dur_s else min(cached.duration_s, show.duration_s
                                        or cached.duration_s))
    n = int(dur / base)
    wire = ev.WireLog(dm.heads, dm.lasers, hz=1.0 / mdt,
                      label=label or show.song)

    prev_idx, st = -1, None
    seen_disp = 0
    tc_states = []
    for i in range(n):
        now = t0 + i * base
        clock.t = now
        song_t = i * base
        if i % d_every == 0:
            st, prev_idx = cached.state_at(song_t, t0, prev_idx)
            shared.state = st
            d._tick(st, now, ddt)
            if collect_dispatch and d._tc_player is not None:
                lg = d._tc_player.log
                while seen_disp < len(lg):
                    r = lg[seen_disp]
                    seen_disp += 1
                    wire.dispatches.append(
                        (song_t, int(r.i), r.track, r.action, r.label,
                         bool(r.reasserted), bool(r.ok), r.detail,
                         float(r.t_s)))
        if i % m_every == 0 and st is not None:
            f = d.snapshot()
            before = dm.faults
            dm._frame(st, f, now)
            wire.add(song_t, dm._buffers, f,
                     cue_name=str(dm._active_cue_name or "off"),
                     mover_render=str(dm._render_mover_name or ""),
                     faulted=(dm.faults != before))
            if not tc_states or tc_states[-1][1] != d._tc_state:
                tc_states.append((round(song_t, 3), d._tc_state))
    wire.trim()
    info = {
        "tc_states": tc_states,
        "tc_final": d._tc_state,
        "dmx_faults": int(dm.faults),
        "packets": int(dm._link.sent),
        "dispatched": len(wire.dispatches),
        "dur_s": dur,
    }
    return wire, info


# ══════════════════════════════════════════════════════════════════════
# Dead-event detection: the NAME-NULL counterfactual
# ══════════════════════════════════════════════════════════════════════
# RL-BRIEF L11: "Every expanded event must produce >= 1 byte change on the
# wire within lead +- 1 frame. A name with no renderer is a validator
# ERROR, not a warning — no more `beam_whip`."
#
# A LOCAL test cannot answer this, and it is worth saying plainly why: the
# carrier cue is animating every frame anyway (a wave, a flow, a spin), so
# "did a byte change at the event's instant" is True for a dead gesture and
# a live one alike. That is the blindness that let 15 of 18 authored laser
# gestures ship — `beam_whip` is in `MOMENT_BARS`, so the Director
# publishes it; `dmx/laser.py` never reads the name, so nothing renders;
# and every question the old gates asked, both answers satisfy.
#
# The first counterfactual to try is LEAVE-ONE-OUT — re-render with the cue
# deleted and diff. It is WRONG, and measurably so: deleting a moment frees
# the Director's single `_moment` slot, so the NEXT moment runs its full
# length instead of being preempted, and the wire differs 4 seconds later
# for a reason that has nothing to do with the deleted gesture. Probing
# `beam_whip @ 85.001` that way "moves the lasers" — at 89.275 s, inside
# `fan_wipe`. Every one of the 11 shipped laser gestures passes a
# leave-one-out probe, which is how a wrong instrument certifies a dead
# surface a second time.
#
# So the probe here changes the NAME and nothing else: the cue keeps its
# instant, its surfaces, its `white` flag, and — pinned explicitly, from
# `MOMENT_BARS` — its exact duration, so the moment slot is occupied for
# precisely as long either way. The only difference between the two rooms
# is the six characters a renderer would have to recognise. Diffed over the
# gesture's OWN lifetime (dispatch minus lead, to the moment's expiry),
# that isolates the one question L11 asks, and downstream perturbation is
# reported separately rather than smuggled into the verdict.
#
# An accent that carries no moment name at all (a bare mover flash) has no
# name to null; those are probed by removal, which is sound for them
# precisely because they never touch the moment slot.
PROBE_NULL = "__wire_probe_null__"


def _win_equal(a, b, i0: int, i1: int) -> bool:
    return bool(np.array_equal(a[i0:i1], b[i0:i1]))


def _moment_name_key(c) -> str:
    """Which param carries the moment name for this cue ('' = none)."""
    if c.track in ("moment", "triangle") and c.params.get("name"):
        return "name"
    if c.track == "accent" and c.params.get("moment"):
        return "moment"
    return ""


def _probe_show(show, c, key: str, bars: int):
    """The show with ONE cue's moment name replaced by a null name."""
    p = dict(c.params)
    p[key] = PROBE_NULL
    p["bars"] = int(bars)          # pin the duration the name would have set
    probe = dataclasses.replace(c, params=p)
    return dataclasses.replace(
        show, cues=tuple(probe if x.i == c.i else x for x in show.cues))


def dead_event_probe(show, cached, base_wire, cues, *, horizon_s: float = 24.0,
                     verbose: bool = True) -> list:
    """One counterfactual render per cue. Returns a row per cue."""
    from show.director import MOMENT_BARS

    rows = []
    dt = base_wire.dt
    beat_s = 60.0 / float(show.bpm)
    t_end = float(base_wire.t[-1]) + dt
    for c in cues:
        key = _moment_name_key(c)
        name = str(c.params.get(key, "")) if key else ""
        bars = int(c.params.get("bars") or 0)
        if not bars:
            # `_tc_moment`'s own fallback, resolved HERE so the probe can
            # pin it: with `bars` explicit both arms run the moment slot
            # for the same length, and the name is the only variable.
            bars = int(MOMENT_BARS.get(name, 1)) if key else 1
        lead = float(c.lead_s())
        # The gesture's OWN lifetime. `_fire_busk_moment` runs a moment for
        # bars * 4 beats from `wall_t - lead`, so that is the window in
        # which it is entitled to move a byte.
        w0 = float(c.t_s) - lead - dt
        w1 = float(c.t_s) - lead + bars * 4.0 * beat_s + dt
        stop = min(t_end, max(w1, float(c.t_s)) + horizon_s)
        if key:
            use = _probe_show(show, c, key, bars)
            mode = "name-null"
            drop = None
        else:
            use, drop, mode = show, c.i, "removal"
        w, _info = render(use, cached, dur_s=stop + 2.0 * dt,
                          drop_cue=drop, label="probe-%d" % c.i,
                          collect_dispatch=False)
        i0 = int(np.searchsorted(base_wire.t, w0))
        i1 = min(int(np.searchsorted(base_wire.t, w1)) + 1,
                 base_wire.n, w.n)
        i0 = max(0, min(i0, i1 - 1))
        k_all = min(base_wire.n, w.n,
                    int(np.searchsorted(base_wire.t, stop)) + 1)

        def _surfaces(a, b):
            out = []
            if not _win_equal(base_wire.las, w.las, a, b):
                out.append("lasers")
            if not (_win_equal(base_wire.mdim, w.mdim, a, b)
                    and _win_equal(base_wire.mstrobe, w.mstrobe, a, b)
                    and _win_equal(base_wire.mpan, w.mpan, a, b)
                    and _win_equal(base_wire.mtilt, w.mtilt, a, b)):
                out.append("movers")
            if not _win_equal(np.round(base_wire.gain_ceiling, 6),
                              np.round(w.gain_ceiling, 6), a, b):
                out.append("ceiling_gain")
            if not _win_equal(np.round(base_wire.gain_triangle, 6),
                              np.round(w.gain_triangle, 6), a, b):
                out.append("triangle_gain")
            return out

        moved = _surfaces(i0, i1)
        downstream = [s for s in _surfaces(i1, k_all) if s not in moved]
        surfs = tuple(c.params.get("surfaces")
                      or (("triangle",) if c.track == "triangle"
                          else tc.ACCENT_SURFACES if c.track == "accent"
                          else ("movers", "ceiling", "lasers", "triangle")))
        row = {
            "i": int(c.i), "t_s": round(float(c.t_s), 3),
            "bar": round(float(c.bar), 2), "beat16": round(float(c.beat16), 3),
            "track": c.track, "action": c.action, "name": name,
            "label": c.label, "surfaces": list(surfs),
            "probe": mode, "bars": int(bars), "lead_s": round(lead, 4),
            "window_s": [round(w0, 3), round(w1, 3)],
            "moved_surfaces": moved,
            "moved_downstream_only": downstream,
            "dead": not moved,
        }
        rows.append(row)
        if verbose:
            print("    %-6s %-6s %-12s @%8.3f  %-9s %s%s"
                  % (c.track, c.action, name or "-", c.t_s, mode,
                     "DEAD" if row["dead"] else "moved " + ",".join(moved),
                     ("   (downstream: %s)" % ",".join(downstream))
                     if downstream else ""))
    return rows


def one_shot_cues(show, *, lasers_only: bool = False) -> list:
    """Every authored ONE-SHOT (a cue that is not a state pin).

    `lasers_only` narrows to the gestures addressed at the laser surface,
    which is the set RL-diagnosis counted: 11 in Overthinker, 7 in Angst,
    of which 15 render nothing.
    """
    out = []
    for c in show.cues:
        if c.track not in ONE_SHOT_TRACKS or c.is_state:
            continue
        if lasers_only:
            surfs = c.params.get("surfaces")
            if surfs is not None:
                if "lasers" not in surfs:
                    continue
            else:
                # No `surfaces` key: a bare `moment.fire` addresses the whole
                # room, so it counts as a laser gesture only when its NAME is
                # laser vocabulary. This is the diagnosis's own list.
                if str(c.params.get("name", "")) not in _LASER_MOMENTS:
                    continue
        out.append(c)
    return out


# The laser gesture vocabulary the two shipped shows author (RL-diagnosis
# §"the dead gestures"). Named here rather than inferred, because the point
# of the probe is to test whether the RENDERER speaks them — inferring the
# list from the renderer would assume the answer.
_LASER_MOMENTS = ("beam_whip", "triple_pop", "laser_dark", "scissor_arm",
                  "sheet_drop", "fan_wipe", "laser_statement", "scissor_hero")


def quiet_logs() -> None:
    logging.disable(logging.CRITICAL)


def load_show(name: str):
    shows, errs = tc.load_registry(expectations="cache")
    if errs:
        print("registry errors: %s" % errs)
    for s in shows:
        if s.song == name or name.lower() in s.song.lower():
            return s
    raise SystemExit("no show file for %r (have %s)"
                     % (name, [s.song for s in shows]))
