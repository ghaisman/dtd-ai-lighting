r"""
laser_recal_wizard.py — THE MORNING RECAL. Three things, then out.

    .venv\Scripts\python.exe laser_recal_wizard.py

The full bench session (laser_bench_wizard.py) is an hour. This is not
that. It is the SHORT guided session you run the morning after, when you
already know what you want to look at again:

    [1/3]  ycal      re-check the vertical band with today's question:
                     at CH14 = 127 (the fixture's LOWEST manual angle) is
                     the beam at the lowest point you would accept above
                     heads - or is the fixture simply OUT OF RANGE and you
                     would go lower if the channel let you?
    [2/3]  drawtest  the write-on effect (CH16): does the pattern draw
                     itself on progressively, like a pen, or just pop?
    [3/3]  ladder    the SMOOTHNESS LADDER. Not in the big wizard: a
                     per-axis RATE ladder for X, Y and rotation that asks
                     at EVERY rate instead of stopping at the first 'no',
                     so it can see a problem at the SLOW end - which is
                     exactly what you reported (X fine, Y choppy at the
                     slowest step, rotation choppy slow and better fast).

It reuses laser_bench_wizard.py wholesale - the step runner, the control
words, the session file, the backup/diff/confirm writer, --dry-run - and
laser_test.py for the measurements themselves. Nothing is re-implemented
except the ladder, which is a measurement neither tool has.

EVERY PROMPT accepts these four words, anywhere:
    skip    give up on this step, mark it skipped, move to the next
    redo    run this step again from the top
    back    go back to the previous step
    quit    save everything and exit (it prints how to resume)

WHERE THINGS ARE WRITTEN
    logs/bench/recal_session.json   this session, saved after every step.
                                    The big wizard's logs/bench/session.json
                                    is NEVER touched until step 5, which
                                    backs it up and shows you the diff first.
    config.py                       the Y band, LASER_PATTERN_TAGS (with the
                                    new ladder tags) and the draw unlock in
                                    LASER_BENCH_VERIFIED - step 4, after a
                                    backup and a diff you approve.

SAFETY - unchanged, because it is the same code:
    starts DARK, nothing emits until you type ARM, lasers are darkened
    between every step and on any error or Ctrl-C, the CH14 band is only
    opened inside ycal and re-locks afterwards. Close soundserver.py and
    QLC+ first: only ONE Art-Net source may drive the adapter.

Options:
    --dry-run              no hardware; scripted answers; sandbox writes
    --answers <file>       answer script (same format as the big wizard)
    --session-dir <dir>    where session.json / recal_session.json /
                           backup_* live (env: LASER_BENCH_DIR)
    --session <file>       this session's state file
    --main-session <file>  the big wizard's session to merge into
    --out-dir <dir>        dry-run sandbox directory
    --config <file>        config.py to write (tests only)
    --bench-json <file>    dmx/laser_bench.json to write (tests only)
    --fresh                ignore any saved recal session and start over
    --seed-config          a dry run starts from a BLANK tag sheet, like
                           the big wizard's, so a rehearsal never reports
                           measurements it did not make. This opts back in
                           to the live config's tags, which makes the
                           rehearsal's diff look like the real one.
"""
from __future__ import annotations

import ast
import copy
import datetime
import io
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import laser_bench_wizard as w                                  # noqa: E402
import laser_test                                               # noqa: E402

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_RULE = w._RULE
_Control = w._Control

RECAL_SESSION_NAME = "recal_session.json"
MAIN_SESSION_NAME = "session.json"

# The ladder's rungs. Slow -> fast, always, because the whole point of this
# tool is that the SLOW end is where the reported problem lives.
X_RATES = (1.0, 2.0, 4.0, 8.0, 16.0)        # CH13 bytes per frame
Y_RATES = (0.125, 0.25, 0.5, 1.0, 2.0)      # CH14 bytes per frame (the band
                                            # is ~12 bytes wide, so below 1
                                            # a byte is HELD for N frames)
ANGLE_BARS = (4.0, 2.0, 1.0, 0.5, 0.25)     # bars per half turn at 90 BPM
SPIN_SPEEDS = (0.15, 0.45, 0.80)            # CH10 128+ continuous, 0..1
BPM = 90.0
ANGLE_RATE_UNITS = "half_turns_per_bar_at_90bpm"

_JUDGE = {"s": "smooth", "a": "acceptable", "c": "choppy"}


# ══════════════════════════════════════════════════════════════════════
# Where the session files live — the same hatch the big wizard is getting
# ══════════════════════════════════════════════════════════════════════
def bench_dir(explicit: str = "") -> str:
    """logs/bench, or wherever this run was told to put it.

    ONE resolution shared with the big wizard: --session-dir, then
    $LASER_BENCH_DIR, then logs/bench. laser_bench_wizard.bench_dir() is
    the authority whenever it exists, so the two tools can never disagree
    about where the session and the backups live; the fallback is only for
    an older checkout of that file.
    """
    fn = getattr(w, "bench_dir", None)
    if callable(fn):
        return fn(explicit)
    d = (explicit or os.environ.get("LASER_BENCH_DIR", "") or "").strip()
    if not d:
        return os.path.join(ROOT, "logs", "bench")
    return d if os.path.isabs(d) else os.path.join(ROOT, d)


def recal_session_path_for(bdir: str = "", dry_run: bool = False,
                           out_dir: str = "") -> str:
    """Where THIS session lives - never logs/bench/session.json, which
    belongs to the big wizard and is only touched by the merge step. A dry
    run's copy lives in the sandbox, exactly like the big wizard's."""
    bdir = bdir or bench_dir()
    if dry_run:
        return os.path.join(out_dir or os.path.join(bdir, "recal_dryrun"),
                            RECAL_SESSION_NAME)
    return os.path.join(bdir, RECAL_SESSION_NAME)


def const_from_file(path: str, name: str, default=None):
    """Read one module-level constant out of a .py file WITHOUT importing
    it. The live config module is mutated by ycal (that is the point of
    apply_ycal_live), so 'what is on disk right now' has to come from the
    bytes, not from the import."""
    try:
        with io.open(path, "rb") as fh:
            src = fh.read().decode("utf-8")
    except OSError:
        return default
    found = None
    try:
        body = ast.parse(src).body
    except SyntaxError:
        return default
    for node in body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == name):
            found = node                             # LAST one wins
    if found is None:
        return default
    try:
        return ast.literal_eval(found.value)
    except (ValueError, SyntaxError):
        return default


def band_on_disk(config_path: str) -> dict:
    return {"lo": const_from_file(config_path, "LASER_Y_MIN"),
            "hi": const_from_file(config_path, "LASER_Y_MAX"),
            "invert": const_from_file(config_path, "LASER_Y_INVERT")}


# ══════════════════════════════════════════════════════════════════════
# The smoothness ladder — the one measurement neither tool has
# ══════════════════════════════════════════════════════════════════════
# laser_test.step_test() walks each axis slow -> fast and BREAKS at the
# first 'no'. That shape can only ever find a ceiling. The user's report is
# the opposite shape: the slowest rung is the bad one on Y and on rotation,
# and it gets BETTER as the rate rises (which is what quantisation looks
# like - 12 bytes of Y band, 127 bytes of angle: move slowly enough and you
# see the individual bytes land). So this ladder asks at EVERY rung and
# records both ends: the floor AND the ceiling.
def _fps() -> float:
    return float(getattr(laser_test, "_TX_FPS", 40) or 40)


def _sleep(s: float) -> None:
    """laser_test.time, not the time module: --dry-run swaps that name for
    a fake clock, and a ladder that slept for real would take 4 minutes in
    the test suite."""
    laser_test.time.sleep(s)


def _y_band_live() -> tuple:
    import config as _cfg
    lo = int(getattr(_cfg, "LASER_Y_MIN", 70))
    hi = int(getattr(_cfg, "LASER_Y_MAX", 127))
    if hi < lo:
        lo, hi = hi, lo
    return lo, hi


def _stage(bench, y: float = 0.70) -> None:
    for las in bench.selected:
        las.reset_defaults()
        las.color(laser_test.FIXED_COLORS["green"], 0)
        las.pattern("edge", 0.20)
        las.size(0.45)
        las.pos(0.5, y)
        las.on(True)


def _judge(label: str, echo=print) -> str:
    """s / a / c / abort. The default is the SAFE answer (choppy): a
    prompt answered by pressing Enter must never claim smoothness."""
    ans = laser_test._ask(
        "    %s - [s]mooth / [a]cceptable / [c]hoppy / abort" % label,
        "c").strip().lower()
    if ans.startswith("ab"):
        return "abort"
    ch = ans[:1]
    if ch not in _JUDGE:
        echo("    (not s/a/c - taking 'choppy', the safe answer)")
        return "c"
    return ch


def sweep_x(bench, bpf: float, lo: float = 0.15, hi: float = 0.85,
            reps: int = 2) -> None:
    """CH13 across the room at bpf bytes per frame (CH13's manual band is
    0-127, so 'bytes' means those 127)."""
    span_bytes = max(1.0, (hi - lo) * 127.0)
    steps = max(2, int(round(span_bytes / max(0.05, bpf))))
    frame = 1.0 / _fps()
    for _rep in range(reps):
        for i in range(steps + 1):
            t = i / float(steps)
            for las in bench.selected:
                las.pos(lo + (hi - lo) * t, 0.70)
            _sleep(frame)
        _sleep(0.25)
        for las in bench.selected:
            las.pos(lo, 0.70)
        _sleep(0.20)


def sweep_y(bench, bpf: float, reps: int = 2) -> None:
    """CH14 up and down INSIDE the safe band, at bpf bytes per frame.

    The band is about a dozen bytes wide, so a rate below 1 byte/frame is
    not a smaller step - there is no smaller step - it is the SAME step
    HELD for more frames. That is the whole reason Y can look choppy where
    X does not: X has 127 bytes to hide in and Y has twelve."""
    lo, hi = _y_band_live()
    frame = 1.0 / _fps()
    if bpf >= 1.0:
        stride, hold = max(1, int(round(bpf))), 1
    else:
        stride, hold = 1, max(1, int(round(1.0 / max(0.01, bpf))))
    for _rep in range(reps):
        for direction in (1, -1):
            v = lo if direction > 0 else hi
            while lo <= v <= hi:
                for las in bench.selected:
                    las.set_y_raw(int(v))
                for _f in range(hold):
                    _sleep(frame)
                v += stride * direction
            _sleep(0.15)


def sweep_angle(bench, bars: float, reps: int = 2) -> None:
    """CH10's 0-127 static-angle band, half a turn over `bars` bars at 90
    BPM - the software angle sweep (P8), the only rotation the show can
    phase-lock."""
    beat = 60.0 / BPM
    dur = max(0.1, bars * 4.0 * beat)
    frame = 1.0 / _fps()
    steps = max(2, int(round(dur / frame)))
    for _rep in range(reps):
        for i in range(steps + 1):
            for las in bench.selected:
                las.rotate_angle(i / float(steps))
            _sleep(frame)
        for las in bench.selected:
            las.rotate_angle(0.0)
        _sleep(0.25)


def sweep_spin(bench, speed: float, seconds: float = 3.5) -> None:
    """CH10 128+ continuous spin - fixture-driven, so nothing the show
    writes per frame can smooth it. Texture only, never a hit."""
    for las in bench.selected:
        las.rotate_speed(speed)
    _sleep(seconds)
    for las in bench.selected:
        las.rotate_speed(0.0)
    _sleep(0.2)


# ══════════════════════════════════════════════════════════════════════
# R-HEAD ORIENTATION (critic P1-1) — 30 seconds, and it decides whether
# every asymmetric shape in the show is upside down on one unit
# ══════════════════════════════════════════════════════════════════════
# `rotate_angle` mirrors an angle as 127 - raw. So a pair authored FLAT
# under `mirror` renders L CH10 0 and R CH10 127 — and 127 IS 180 degrees
# on that band. On a fan, a line, an ellipse, an X or a snowflake that is
# invisible (they are 180-symmetric). On an ARCH it is the difference
# between a U and an upside-down U, and the show has 600+ frames of
# arches, Vs, triangles, pentagons and stars under `mirror` — plus a heart
# and a spiral under `unison`, which takes the OTHER convention. Exactly
# one of the two is drawing the right unit inverted, and nothing in the
# original bench session ever looked: the wheel was named on ONE unit.
#
# The question is about the HANG, so the rig has to answer it. An arch, on
# both units, under each convention, and one word each time.
RHEAD_SHAPE = "arch"                   # asymmetric under 180 deg, unmissable
RHEAD_SECONDS = 6.0                    # per pose; 'skip' is always available


def _rhead_bytes(mode: str, mirror: bool) -> int:
    """The CH10 byte the ENGINE writes for this unit under `mode`.

    Written raw rather than through rotate_angle() on purpose: once the tag
    exists rotate_angle applies it, and a check that changes its own answer
    the second time you run it is not a check.
    """
    if not mirror:
        return 0                            # the left unit is 0 either way
    return 127 if mode == "mirror" else 0


def _rhead_pose(bench, mode: str) -> None:
    grp, sel = _rhead_select()
    for las in bench.selected:
        las.reset_defaults()
        las.color(laser_test.FIXED_COLORS["white"], 0)
        las.pattern(grp, sel)
        las.size(0.40)
        las.ch[las.ROTATE] = _rhead_bytes(mode, bool(getattr(las, "mirror",
                                                             False)))
        # pos() last: it re-runs the extent rule over the angle we just set,
        # so the shape is clamped by the same law the show obeys.
        las.pos(0.5, 0.85)
        las.on(True)


def _rhead_select() -> tuple:
    """(group, 0..1 select) for the arch, out of the bench table — never a
    literal, so a re-sweep that moves the byte moves this too."""
    try:
        import dmx.laser_authored as _la
        grp, sel, _ext, _ok, _why = _la.resolve_pattern(RHEAD_SHAPE, True)
        return grp, sel
    except Exception:                                # noqa: BLE001
        return "geo", 100 / 255.0


def run_rhead(bench, echo=print) -> dict:
    """Show the arch under each convention and ask which pair reads the
    same way up. Returns {'mirror': bool|None, 'unison': bool|None,
    'convention': str, 'consequence': str}."""
    res = {"mirror": None, "unison": None, "convention": "",
           "consequence": ""}
    if not bench.armed:
        return res
    units = list(getattr(bench, "selected", ()) or ())
    if len(units) < 2 or not any(getattr(u, "mirror", False) for u in units):
        echo("  This question is about the two units TOGETHER, and only "
             "%d %s selected (and the right one is the mirrored patch)."
             % (len(units), "is" if len(units) == 1 else "are"))
        echo("  Type 'sel both' at the bench prompt and run this step again.")
        res["consequence"] = ("not measured - both units have to be driven "
                              "for this one")
        return res
    for mode, blurb in (
            ("mirror", "MIRROR - the symmetry the drops, the builds and "
                       "every polygon use"),
            ("unison", "UNISON - the symmetry the spiral and the heart use")):
        echo("")
        echo("  %s" % blurb)
        echo("  Look at the two arches. Are they the SAME WAY UP as each")
        echo("  other - both a U, or both an upside-down U - or is the")
        echo("  RIGHT one flipped over?")
        _rhead_pose(bench, mode)
        _sleep(RHEAD_SECONDS)
        ans = laser_test._ask("    under %s: same way up? [y/n]" % mode.upper(),
                              "").strip().lower()
        for las in bench.selected:
            las.on(False)
        if ans[:1] not in ("y", "n"):
            echo("    (not y or n - leaving %s unanswered)" % mode)
            continue
        res[mode] = ans[:1] == "y"
        echo("    -> %s" % ("same way up" if res[mode] else "R is flipped"))
    res.update(**rhead_verdict(res["mirror"], res["unison"]))
    return res


def rhead_verdict(mirror_same, unison_same) -> dict:
    """The tag and the one-line engine consequence. Pure, so a test can
    check the reasoning without a fixture."""
    if mirror_same and not unison_same:
        return {"convention": "mirror",
                "consequence": "MIRROR is upright - the engine is already "
                               "right; nothing changes."}
    if unison_same and not mirror_same:
        return {"convention": "unison",
                "consequence": "UNISON is upright - dmx/laser.py mirrors the "
                               "angle as (127-raw) % 127, so a mirrored pair "
                               "at angle 0 renders R CH10 0 instead of 127. "
                               "Byte-neutral for fans, lines, ellipses and "
                               "every other 180-symmetric shape; it turns the "
                               "arches, Vs, triangles and stars the right way "
                               "up."}
    if mirror_same and unison_same:
        return {"convention": "",
                "consequence": "Both conventions read the same way up, which "
                               "an arch cannot do - re-run the step (or the "
                               "shape is not the arch). Nothing is tagged."}
    return {"convention": "",
            "consequence": "Neither convention read the same way up - one "
                           "unit may be hung rolled rather than mirrored. "
                           "Nothing is tagged; the engine keeps today's "
                           "behaviour."}


def _ladder(axis: str, rungs, describe, play, echo=print) -> tuple:
    """Walk one axis's rungs slow -> fast, judging every one.

    Returns ([(rate, verdict), ...], aborted). Nothing is thrown away on an
    abort: what was judged before it is kept."""
    out = []
    for rate in rungs:
        echo("  " + describe(rate))
        play(rate)
        v = _judge("%s %s" % (axis, describe(rate).split("  ")[0]), echo)
        if v == "abort":
            echo("  (leaving the ladder - the %d rung%s already judged are "
                 "kept)" % (len(out), "" if len(out) == 1 else "s"))
            return out, True
        out.append((rate, v))
        echo("    -> %s" % _JUDGE[v])
    return out, False


def _ok_rates(rungs) -> list:
    return [r for r, v in rungs if v in ("s", "a")]


def _smooth_rates(rungs) -> list:
    return [r for r, v in rungs if v == "s"]


def run_ladder(bench, echo=print, do_spin: bool = True) -> dict:
    """The whole ladder. Returns the raw rungs per axis; the tag derivation
    lives in ladder_tags() so a test can check the arithmetic without a
    fixture."""
    beat = 60.0 / BPM
    fps = _fps()
    res = {"x": [], "y": [], "angle": [], "spin": [], "aborted": False,
           "fps": fps, "bpm": BPM}
    ylo, yhi = _y_band_live()
    try:
        echo("")
        echo("X (CH13) - the sideways sweep. 0.15 -> 0.85 of the room, at")
        echo("five speeds. You said this one is fine; the ladder is looking")
        echo("for the SLOWEST rate that still reads as one movement.")
        _stage(bench)
        rungs, ab = _ladder(
            "X (CH13)", X_RATES,
            lambda r: "%g bytes/frame  (%.2f of the room per beat)"
            % (r, min(9.99, r * fps * beat / 127.0)),
            lambda r: sweep_x(bench, r), echo)
        res["x"] = rungs
        if ab:
            res["aborted"] = True
            return res

        echo("")
        echo("Y (CH14) - the same thing vertically, INSIDE the safe band")
        echo("(CH14 %d-%d, %d bytes wide). Below 1 byte/frame there is no"
             % (ylo, yhi, max(1, yhi - ylo)))
        echo("finer step to take - the same byte is simply HELD longer - so")
        echo("if the slow rungs look like a staircase that is the band's")
        echo("resolution, not a bug, and the answer is to author Y moves")
        echo("faster (or as cuts) rather than to slow them down.")
        _stage(bench)
        rungs, ab = _ladder(
            "Y (CH14)", Y_RATES,
            lambda r: "%g bytes/frame  (a byte held %d frame%s)"
            % (r, max(1, int(round(1.0 / r))) if r < 1 else 1,
               "s" if (r < 1 and round(1.0 / r) != 1) else ""),
            lambda r: sweep_y(bench, r), echo)
        res["y"] = rungs
        if ab:
            res["aborted"] = True
            return res

        echo("")
        echo("ANGLE (CH10 0-127) - the software angle sweep: half a turn")
        echo("over 4 bars, 2 bars, 1 bar, 2 beats, then 1 beat at 90 BPM.")
        echo("This is the one you said was choppy slow and better fast, so")
        echo("watch for the rate where it STOPS being a series of little")
        echo("jumps - that number becomes the show's slow-end floor.")
        _stage(bench)
        rungs, ab = _ladder(
            "ANGLE (CH10)", ANGLE_BARS,
            lambda r: "half turn over %g bar%s  (%.1f s, %.2f bytes/frame)"
            % (r, "" if r == 1 else "s", r * 4.0 * beat,
               127.0 / max(1.0, r * 4.0 * beat * fps)),
            lambda r: sweep_angle(bench, r,
                                  reps=1 if r * 4.0 * beat > 6.0 else 2),
            echo)
        res["angle"] = rungs
        if ab:
            res["aborted"] = True
            return res

        if do_spin:
            echo("")
            echo("SPIN (CH10 128+) - continuous rotation, three speeds. The")
            echo("FIXTURE drives this one, so nothing the show writes can")
            echo("smooth it; we are only finding out whether its slow gear")
            echo("is usable as texture.")
            _stage(bench)
            rungs, ab = _ladder(
                "SPIN (CH10 128+)", SPIN_SPEEDS,
                lambda r: "speed %.2f" % r,
                lambda r: sweep_spin(bench, r), echo)
            res["spin"] = rungs
            res["aborted"] = bool(ab)
    finally:
        for las in bench.lasers:
            try:
                las.rotate_angle(0.0)
                las.on(False)
            except Exception:                        # noqa: BLE001
                pass
    return res


def ladder_tags(res: dict, previous=None) -> dict:
    """Turn the rungs into the tags the engine reads. Pure arithmetic - no
    fixture, no prompts - so the tests can check it directly.

    THE KEYS, and what each one means:
      x_sweep_min_bytes_per_frame_smooth  slowest CH13 rate that still read
                                          as one movement (the FLOOR)
      x_sweep_max_bytes_per_frame_smooth  fastest that did (the ceiling)
      y_step_smooth                       bool: was ANY Y rate smooth
      y_step_min_bytes_per_frame_smooth   slowest Y rate that was
      angle_sweep_min_rate_smooth         slowest angle sweep that is not
                                          choppy, in half-turns per bar -
                                          the number the user's report is
                                          actually about
      angle_sweep_max_rate_smooth         fastest that is still clean
      angle_sweep_min_bars                kept for laser_test.step_test
                                          compatibility: bars per half turn
                                          at the FASTEST clean rate

    'smooth' means the user answered s. 'usable' means s OR a. Every key
    that an engine budget could be widened by is derived from s ONLY - an
    'I would use it' is not evidence of smoothness, and a morning session
    must not be able to loosen a limit on the weaker word. Nothing here
    ever LOWERS a value already in the tags either (see `previous`).
    """
    prev = dict(previous or {})
    fps = float(res.get("fps") or 40.0)
    beat = 60.0 / float(res.get("bpm") or BPM)
    tags: dict = {}

    xr = res.get("x") or []
    if xr:
        tags["x_sweep_ladder"] = [[r, v] for r, v in xr]
        sm, ok = _smooth_rates(xr), _ok_rates(xr)
        tags["x_sweep_min_bytes_per_frame_smooth"] = min(sm) if sm else None
        tags["x_sweep_max_bytes_per_frame_smooth"] = max(sm) if sm else None
        tags["x_sweep_min_bytes_per_frame_usable"] = min(ok) if ok else None
        if sm:
            tags["whiptest_verified"] = True
            span = min(1.0, max(sm) * fps * beat / 127.0)
            tags["x_travel_max_span_per_beat"] = max(
                float(prev.get("x_travel_max_span_per_beat") or 0.0),
                round(span, 2))
        elif "whiptest_verified" not in prev:
            tags["whiptest_verified"] = False

    yr = res.get("y") or []
    if yr:
        tags["y_step_ladder"] = [[r, v] for r, v in yr]
        sm, ok = _smooth_rates(yr), _ok_rates(yr)
        tags["y_step_smooth"] = bool(sm)
        tags["y_step_min_bytes_per_frame_smooth"] = min(sm) if sm else None
        tags["y_step_max_bytes_per_frame_smooth"] = max(sm) if sm else None
        tags["y_step_min_bytes_per_frame_usable"] = min(ok) if ok else None
        if sm:
            band = 12.0                              # ~the safe band's width
            tags["y_travel_max_span_per_beat"] = min(
                1.0, round(max(sm) * fps * beat / band, 2))

    ar = res.get("angle") or []
    if ar:
        # rate = half turns per bar = 1 / bars-per-half-turn
        rates = [(1.0 / bars, v) for bars, v in ar]
        tags["angle_sweep_ladder"] = [[round(r, 3), v] for r, v in rates]
        tags["angle_sweep_rate_units"] = ANGLE_RATE_UNITS
        sm, ok = _smooth_rates(rates), _ok_rates(rates)
        tags["angle_sweep_min_rate_smooth"] = round(min(sm), 3) if sm else None
        tags["angle_sweep_max_rate_smooth"] = round(max(sm), 3) if sm else None
        tags["angle_sweep_min_rate_usable"] = round(min(ok), 3) if ok else None
        tags["angle_sweep_max_rate_usable"] = round(max(ok), 3) if ok else None
        if sm:
            tags["angle_sweep_min_bars"] = round(1.0 / max(sm), 3)
            tags["angle_sweep_max_bars"] = round(1.0 / min(sm), 3)

    sr = res.get("spin") or []
    if sr:
        tags["spin_ladder"] = [[r, v] for r, v in sr]
        sm, ok = _smooth_rates(sr), _ok_rates(sr)
        tags["spin_min_speed_smooth"] = min(sm) if sm else None
        tags["spin_min_speed_usable"] = min(ok) if ok else None
    tags["ladder_measured"] = datetime.date.today().isoformat()
    return tags


def ladder_summary(tags: dict) -> list:
    """The human sentences the write step and the merge record print back."""
    out = []
    xmin = tags.get("x_sweep_min_bytes_per_frame_smooth")
    if xmin is not None:
        out.append("X sweeps read smooth from %g bytes/frame up (that is "
                   "%.2f of the room per beat)."
                   % (xmin, tags.get("x_travel_max_span_per_beat") or 0.0))
    elif "x_sweep_ladder" in tags:
        out.append("X was never smooth at any rate - wipes stay at the "
                   "cautious cap (usable from %s bytes/frame)."
                   % tags.get("x_sweep_min_bytes_per_frame_usable"))
    if "y_step_smooth" in tags:
        if tags["y_step_smooth"]:
            out.append("Y steps read smooth from %g bytes/frame up; slower "
                       "than that and the band's ~12 bytes show one at a "
                       "time." % (tags.get("y_step_min_bytes_per_frame_smooth")
                                  or 0))
        else:
            out.append("Y was NEVER smooth at any rate (usable from %s "
                       "bytes/frame). The safe band is only ~12 bytes wide, "
                       "so a slow Y glide is a staircase by construction: "
                       "author Y as a cut, or fast."
                       % tags.get("y_step_min_bytes_per_frame_usable"))
    lo = tags.get("angle_sweep_min_rate_smooth")
    hi = tags.get("angle_sweep_max_rate_smooth")
    if lo is not None and hi is not None:
        out.append("Angle sweeps are smooth between %g and %g half-turns per "
                   "bar (%g..%g bars per half turn). SLOWER than %g is the "
                   "choppy end you reported - that is the floor the engine "
                   "needs."
                   % (lo, hi, tags.get("angle_sweep_min_bars", 0),
                      tags.get("angle_sweep_max_bars", 0), lo))
    elif "angle_sweep_ladder" in tags:
        out.append("No angle sweep rate read smooth (usable from %s to %s "
                   "half-turns per bar) - keep rotation to spin texture or "
                   "to stepped angle jumps."
                   % (tags.get("angle_sweep_min_rate_usable"),
                      tags.get("angle_sweep_max_rate_usable")))
    spin = tags.get("spin_min_speed_smooth")
    if spin is not None:
        out.append("Spin is smooth from speed %g up." % spin)
    elif "spin_ladder" in tags:
        out.append("No spin speed read smooth (usable from %s up)."
                   % tags.get("spin_min_speed_usable"))
    return out


ENGINE_FOLLOWUPS = [
    ("LASER_ANGLE_SWEEP_MIN_RATE",
     "angle_sweep_min_rate_smooth",
     "the SLOW-END FLOOR for the software angle sweep (P8), in half-turns "
     "per bar at 90 BPM. An authored sweep slower than this is the choppy "
     "one the user saw; the show validator should WARN on it, and the "
     "engine should either speed the gesture up or render it as stepped "
     "angle jumps on purpose."),
    ("LASER_ANGLE_SWEEP_MAX_RATE",
     "angle_sweep_max_rate_smooth",
     "the fast-end ceiling of the same gesture (above it the sweep smears "
     "rather than reads)."),
    ("LASER_Y_STEP_MIN_BYTES_PER_FRAME",
     "y_step_min_bytes_per_frame_smooth",
     "the floor for a CONTINUOUS Y move. The safe band is only ~12 bytes "
     "wide, so a slow Y glide is a staircase by construction; below this "
     "rate the engine should author the move as a cut."),
    ("LASER_X_TRAVEL_MAX_SPAN_PER_BEAT",
     "x_travel_max_span_per_beat",
     "already exists in config.py and is still the cautious 0.4. The "
     "ladder measures what it could be; raising it is a deliberate hand "
     "edit after you have watched a show run."),
]


# ══════════════════════════════════════════════════════════════════════
# The three steps (plus arm, write, merge, verify, regen)
# ══════════════════════════════════════════════════════════════════════
def _run_safety(wiz):
    return w._run_safety(wiz)                        # the same gate, verbatim


def _run_ycal(wiz):
    band = wiz.band_before
    wiz.say(
        "TODAY'S QUESTION, and it is a different one from last time.\n"
        "\n"
        "The band on file right now is CH14 %s-%s, invert=%s. With invert\n"
        "on, CH14 = 127 is the fixture's LOWEST manual angle - there is no\n"
        "byte below it. So when the beam sits at 127, decide which of these\n"
        "two things you are looking at:\n"
        "\n"
        "  A. IT IS LOW ENOUGH. That is the lowest point you would accept\n"
        "     above every head in the room, with the whole fan's spread\n"
        "     still clearing them. Mark it 'lo' and carry on.\n"
        "  B. IT IS OUT OF RANGE. The fixture has run out of channel and you\n"
        "     would go LOWER if it let you - the beam is still higher on the\n"
        "     wall than you want the show's floor to be.\n"
        "\n"
        "IF IT IS B, THE FIX IS PHYSICAL, NOT SOFTWARE: switch off, loosen\n"
        "both yokes, TILT BOTH HEADS DOWN a few degrees, lock them, and run\n"
        "this step again (type 'redo' at the next prompt). No byte in\n"
        "config.py can buy you an angle the fixture does not have, and\n"
        "widening the band downward when the fixture is already at its stop\n"
        "just moves the same beam around inside the same range.\n"
        "\n"
        "Today's band is %s-%s invert %s; whatever you mark now replaces it,\n"
        "and step 4 shows you the old-vs-new diff before anything is\n"
        "written." % (band.get("lo"), band.get("hi"), band.get("invert"),
                      band.get("lo"), band.get("hi"), band.get("invert")))
    wiz.say("")
    status, note = w._run_ycal(wiz)                  # the SAME measurement
    if status != "done":
        return status, note
    out = wiz.ask_yn(
        "At CH14=127 was the fixture OUT OF RANGE (you would have gone "
        "lower if it allowed)?", "n")
    ycal = wiz.session.get("ycal") or {}
    ycal["out_of_range"] = bool(out)
    wiz.session["ycal"] = ycal
    wiz.bench.tags["y_fixture_out_of_range"] = bool(out)
    wiz.bench.tags["y_band_recal_date"] = datetime.date.today().isoformat()
    if out:
        wiz.say("")
        wiz.say("OUT OF RANGE, then. The band you just marked is honest - it")
        wiz.say("is the lowest this hang can point - but it is not the floor")
        wiz.say("you want. TILT BOTH HEADS DOWN a few degrees on their yokes")
        wiz.say("and run this step again ('redo' at the next prompt). Until")
        wiz.say("you do, the show's lowest cue is the fixture's stop, not a")
        wiz.say("choice you made.")
        note += " - OUT OF RANGE: tilt both heads down and redo"
    return status, note


def _run_drawtest(wiz):
    wiz.say(
        "WHAT CLEAN LOOKS LIKE: at the low CH16 bytes the shape should\n"
        "appear a PIECE AT A TIME - a line growing from one end, an arc\n"
        "closing - and hold each partial state steady while the byte holds.\n"
        "Walk the byte up and more of the shape is there; at the top of the\n"
        "band the whole shape is drawn. That is the write-on the show wants.\n"
        "\n"
        "WHAT NOT-CLEAN LOOKS LIKE, any of these - answer n for all of them:\n"
        "  * the shape simply POPS on whole at some byte and is absent below\n"
        "    it (the channel is acting as a switch, not a pen);\n"
        "  * the partial states FLICKER or crawl instead of holding;\n"
        "  * the shape is there the whole time and only gets brighter or\n"
        "    dimmer (that is not drawing, that is intensity);\n"
        "  * nothing at all changes across the twelve values.\n"
        "\n"
        "n is the safe answer and costs nothing but the effect: the two\n"
        "write-on arrivals stay authored as plain pops. y unlocks CH16's\n"
        "manual band for the authored cue, so only say it if you SAW the\n"
        "shape build itself.\n"
        "\n"
        "You will be asked for the lowest and highest bytes that drew. Those\n"
        "two numbers become the band edges the engine writes into.")
    wiz.say("")
    status, note = w._simple(
        "draw_test", w._tag_note("draw_verified", "draw_manual_lo",
                                 "draw_manual_hi"), "not answered")(wiz)
    tags = wiz.bench.tags
    if tags.get("draw_verified"):
        note += " - CH16 write-on UNLOCKED (draw_band1)"
    return status, note


def _run_ladder(wiz):
    b = wiz.bench
    if not b.armed:
        return "skipped", "not armed"
    prev = dict(b.tags)
    # Not wiz.run_step(): that one captures stdout so it can PARSE what
    # laser_test printed, and the ladder is our own code - we want its
    # return value, not its transcript. The control-word unwind is the
    # same though, so we flush it by hand exactly where run_step does.
    res = run_ladder(b, echo=print)
    wiz._ladder_result = res
    # Tags FIRST, control word second: 'quit' typed at the last rung must
    # not throw away the four rungs before it. _finish_ladder writes into
    # bench.tags, which the wizard's save() picks up on the way out.
    out = _finish_ladder(wiz, res, prev)
    wiz._flush_pending()
    return out


def _finish_ladder(wiz, res: dict, prev: dict):
    tags = ladder_tags(res, prev)
    wiz.bench.tags.update(tags)
    wiz.session["ladder"] = {k: res.get(k) for k in
                             ("x", "y", "angle", "spin", "aborted", "fps",
                              "bpm")}
    wiz.say("")
    for line in ladder_summary(tags):
        wiz.say("  " + line)
    got = [k for k in ("x_sweep_min_bytes_per_frame_smooth", "y_step_smooth",
                       "angle_sweep_min_rate_smooth",
                       "angle_sweep_max_rate_smooth", "whiptest_verified")
           if k in tags]
    if not got:
        return "skipped", "no rung was judged - nothing tagged"
    note = ", ".join("%s=%r" % (k, tags[k]) for k in got)
    if res.get("aborted"):
        note = "(left early) " + note
    return "done", note


def _run_rhead(wiz):
    b = wiz.bench
    if not b.armed:
        return "skipped", "not armed"
    res = run_rhead(b, echo=print)
    wiz.session["rhead"] = dict(res)
    wiz.say("")
    for line in _wrap(res["consequence"] or "nothing measured", 66):
        wiz.say("  " + line)
    if res["convention"]:
        wiz.bench.tags["r_unit_rotation_convention"] = res["convention"]
        wiz.save()
        wiz._flush_pending()
        return "done", ("r_unit_rotation_convention=%r"
                        % res["convention"])
    wiz._flush_pending()
    if res["mirror"] is None and res["unison"] is None:
        return "skipped", "not answered - the engine keeps today's behaviour"
    return "skipped", "inconclusive - nothing tagged"


def _run_write(wiz):
    return wiz.do_write()


def _run_merge(wiz):
    return wiz.do_merge()


def _run_verify(wiz):
    return wiz.do_verify()


def _run_regen(wiz):
    return wiz.do_regen()


def build_steps() -> list:
    return [
        w.Step("safety", "safety check + ARM", (
            "WHAT THIS IS: the only step where you promise the room is safe.\n"
            "WHY: these units have no dimmer and no shutter. Channel 1 is a\n"
            "  hard on/off switch, so 'let me just try a value' is not a\n"
            "  harmless act. Nothing emits until you type ARM here.\n"
            "WHAT YOU'LL SEE: nothing yet - the tool streams all-zero frames\n"
            "  so the units are HELD dark rather than free-running.\n"
            "WHAT TO ANSWER: ARM (in capitals) once the checklist is true.\n"
            "  This is a morning session, so check the two that change\n"
            "  overnight: nobody asleep downrange, and nothing new (a mirror,\n"
            "  a glass, a cymbal) parked in the beam path."),
            _run_safety, needs_arm=False, always=True),

        w.Step("ycal", "ycal - the vertical band, re-checked   [1/3]", (
            "WHAT THIS MEASURES: which end of CH14 is up, and the highest\n"
            "  and lowest points the show is ever allowed to aim.\n"
            "WHY AGAIN: the band is the one number that makes it impossible\n"
            "  for a cue to aim at a face, and it is only as good as the LAST\n"
            "  time somebody stood in the room. A head that got nudged, a\n"
            "  rig that moved, a room laid out differently this morning - any\n"
            "  of those and yesterday's band is a guess again.\n"
            "WHAT YOU'LL SEE: a small white pattern at the very bottom of the\n"
            "  fixture's range, then the very top. This step is allowed to\n"
            "  point BELOW where the show ever would - that is the point of\n"
            "  it - so the room must be clear downrange.\n"
            "WHAT TO ANSWER: 'up' or 'down' for the two positions, then walk\n"
            "  the beam with +4 / -4 (or =120 to jump), mark 'lo' at the\n"
            "  lowest point you accept and 'hi' at the highest useful one,\n"
            "  then 'done'. Read the paragraph printed below FIRST - today's\n"
            "  question is specifically about what CH14=127 looks like."),
            _run_ycal),

        w.Step("drawtest", "drawtest - the write-on effect   [2/3]", (
            "WHAT THIS MEASURES: whether CH16 draws a pattern on\n"
            "  progressively, like a pen, instead of popping it on whole.\n"
            "WHY THE SHOW NEEDS IT: two arrivals in the Overthinker show are\n"
            "  authored as a line writing itself on. The tag currently says\n"
            "  draw_verified = False, so the engine refuses CH16 and those\n"
            "  moments render as a plain pop. This step is what changes that\n"
            "  - or confirms the pop is all this clone can do.\n"
            "WHAT YOU'LL SEE: twelve CH16 values stepped about a second\n"
            "  apart: 0, 2, 16, 32, 48, 63, 64, 96, 127, 140, 153, 0. The\n"
            "  first six are the manual's 'band 1'; watch those.\n"
            "WHAT TO ANSWER: read the clean/not-clean list printed below,\n"
            "  then y or n, and if y the lowest and highest bytes that drew."),
            _run_drawtest),

        w.Step("ladder", "smoothness ladder - per-axis rates   [3/3]", (
            "WHAT THIS MEASURES: at what RATE each axis stops looking smooth\n"
            "  - X (CH13), Y (CH14, inside the band), the software angle\n"
            "  sweep (CH10 0-127), and continuous spin (CH10 128+).\n"
            "WHY IT IS NOT THE OLD steptest: 'steptest' walks slow -> fast\n"
            "  and STOPS at the first thing you call stepped, so it can only\n"
            "  ever find a top speed. You reported the opposite: X is fine,\n"
            "  Y is choppy at the SLOWEST step, and rotation is choppy slow\n"
            "  and gets better as it speeds up. A ladder that stops at the\n"
            "  first 'no' cannot even record that. This one asks at EVERY\n"
            "  rung and keeps both ends - the floor and the ceiling.\n"
            "WHAT YOU'LL SEE: each axis swept at five rates, slow to fast,\n"
            "  a couple of passes each. About two minutes of light.\n"
            "WHAT TO ANSWER at each rung: s = smooth (one continuous\n"
            "  movement), a = acceptable (you can see it is stepped, but you\n"
            "  would use it), c = choppy (a series of jumps - unusable).\n"
            "  Enter alone means choppy, the safe answer. 'abort' leaves the\n"
            "  ladder and keeps every rung you already judged."),
            _run_ladder, finish_word="abort"),

        w.Step("rhead", "rhead - is the RIGHT unit upside down?  (30 s)", (
            "WHAT THIS MEASURES: whether the two heads draw an ASYMMETRIC\n"
            "  shape the same way up as each other.\n"
            "WHY IT MATTERS: the engine makes a mirrored pair by giving the\n"
            "  right unit the COMPLEMENT of the left one's rotation - and the\n"
            "  complement of 'flat' is 127, which on this channel is 180\n"
            "  degrees. On a fan, a line or an ellipse you cannot tell. On an\n"
            "  arch it is a U versus an upside-down U, and the Overthinker\n"
            "  show has 600-odd frames of arches, Vs, triangles, pentagons\n"
            "  and stars under that symmetry - plus a heart and a spiral\n"
            "  under the OTHER one. Exactly one of the two is inverted on the\n"
            "  right head right now, and nobody has ever looked: the wheel\n"
            "  was named on one unit.\n"
            "WHAT YOU'LL SEE: a white arch on BOTH units, twice - first the\n"
            "  way the drops draw it, then the way the breakdown draws it.\n"
            "  About six seconds each.\n"
            "WHAT TO ANSWER: y if the two arches are the same way up as each\n"
            "  other, n if the right one is flipped over. Answer for each of\n"
            "  the two. 'skip' leaves the engine exactly as it is today."),
            _run_rhead, optional=True),

        w.Step("write", "write the results into config.py", (
            "WHAT THIS DOES: the Y band, the new ladder tags inside\n"
            "  LASER_PATTERN_TAGS, and the CH16 draw unlock inside\n"
            "  LASER_BENCH_VERIFIED get written into config.py. It is backed\n"
            "  up first, you see the exact diff - including the old vs new Y\n"
            "  band - and nothing is written until you say yes. If the result\n"
            "  does not import, the backup is restored automatically.\n"
            "WHAT TO ANSWER: read the diff, then y."),
            _run_write, needs_arm=False),

        w.Step("merge", "merge into the main bench session", (
            "WHAT THIS DOES: copies this morning's three results into\n"
            "  logs/bench/session.json - the big wizard's session - so that\n"
            "  when you next run laser_bench_wizard.py it shows today's band,\n"
            "  today's draw answer and today's ladder instead of yesterday's.\n"
            "  Until this step runs, that file has not been touched at all.\n"
            "WHY IT IS A SEPARATE STEP: it is somebody else's file. It gets\n"
            "  the same treatment as config.py - a backup, a diff you read,\n"
            "  and a restore if the result will not load.\n"
            "WHAT TO ANSWER: read the diff, then y. Answering n changes\n"
            "  nothing you measured; config.py is already written."),
            _run_merge, needs_arm=False),

        w.Step("verify", "verify - what the engine still refuses", (
            "WHAT THIS DOES: runs the bench gate report and shows what the\n"
            "  laser engine will and will not use now. No emission.\n"
            "WHAT TO EXPECT: draw_band1/draw_band2 should flip to OK if you\n"
            "  answered y in step 2. Rows you did not touch this morning are\n"
            "  unchanged - a REFUSED row is the engine saying it has no\n"
            "  evidence, not a failure."),
            _run_verify, needs_arm=False),

        w.Step("regen", "regenerate the Overthinker show (OPTIONAL)", (
            "WHAT THIS DOES: rebuilds the Overthinker show file and re-runs\n"
            "  expand, precompute and the law checks.\n"
            "WHY IT MATTERS THIS MORNING: only if the Y BAND CHANGED. Every\n"
            "  pattern's extent cap is fitted against the band - the rule is\n"
            "  'this shape may not reach below the band floor', measured in\n"
            "  units of the band - so moving either edge re-fits every size\n"
            "  ceiling in the show. If the band is the same as yesterday,\n"
            "  this step says so and skips itself.\n"
            "WHAT TO ANSWER: y to run it now (a couple of minutes), n for\n"
            "  later. Answering n changes nothing you measured."),
            _run_regen, needs_arm=False, optional=True),
    ]


# ══════════════════════════════════════════════════════════════════════
# Dry-run answers for the prompts this wizard adds
# ══════════════════════════════════════════════════════════════════════
_RECAL_SCRIPT = [
    (r"OUT OF RANGE", ["n"]),
    (r"^\s*X \(CH13\)", ["s", "s", "s", "s", "s"]),
    (r"^\s*Y \(CH14\)", ["c", "c", "a", "s", "s"]),
    (r"^\s*ANGLE \(CH10\)", ["c", "a", "s", "s", "a"]),
    (r"^\s*SPIN \(CH10", ["a", "s", "s"]),
    (r"Merge these results", ["y"]),
    (r"Did 2-63 reveal", ["y"]),
    # the arch check: the drops' symmetry reads upright, the breakdown's
    # does not - i.e. the engine is already right and nothing is tagged
    (r"same way up", ["y", "n"]),
]


class RecalAnswers(w.Answers):
    """The big wizard's answer machinery plus the rungs of the ladder."""

    def __init__(self, path: str = "") -> None:
        super().__init__(path)
        self._builtin = [[re.compile(p), list(a), 0]
                         for p, a in _RECAL_SCRIPT] + self._builtin


# ══════════════════════════════════════════════════════════════════════
# The wizard
# ══════════════════════════════════════════════════════════════════════
class RecalWizard(w.Wizard):
    """laser_bench_wizard.Wizard with three steps instead of eighteen."""

    def __init__(self, dry_run=False, answers_path="", session_dir="",
                 session_path="", main_session_path="", config_path="",
                 json_path="", out_dir="", fresh=False,
                 seed_config=None) -> None:
        bdir = bench_dir(session_dir)
        sandbox = out_dir or os.path.join(bdir, "recal_dryrun")
        super().__init__(
            dry_run=dry_run,
            answers_path=answers_path,
            session_path=session_path or recal_session_path_for(
                bdir, bool(dry_run), sandbox),
            config_path=config_path or w.CONFIG_PATH,
            json_path=json_path or w.BENCH_JSON_PATH,
            out_dir=sandbox,
            fresh=fresh,
            backup_root=bdir,
            session_dir=session_dir,
            seed_config=seed_config)
        self.main_session_path = (main_session_path
                                  or os.path.join(bdir, MAIN_SESSION_NAME))
        self.steps = build_steps()
        if self.answers is not None or dry_run or answers_path:
            self.answers = RecalAnswers(answers_path)
        # 'What is on disk right now' has to be read BEFORE ycal mutates the
        # live config module, and out of the file rather than the import.
        self.band_before = band_on_disk(w.CONFIG_PATH)
        self._ladder_result = {}
        self._suppressed_notes = 0
        self._seed_wheel_classes()

    # ── read-only borrowing from the main session ─────────────────────
    def _seed_wheel_classes(self) -> None:
        """The writer asks for an extent class for every shape named in
        LASER_PATTERN_TAGS, and this session inherits ~79 of them from
        config. They were classified at the big bench; borrow those answers
        (read-only) so a morning recal never re-asks 79 questions."""
        if self.session.get("wheel_extent"):
            return
        main = w.load_session(self.main_session_path)
        classes = (main.get("wheel_extent") or {}) if main else {}
        if classes:
            self.session["wheel_extent"] = copy.deepcopy(classes)

    # ── banner / quit message ─────────────────────────────────────────
    def run(self) -> int:
        old, w._BANNER = w._BANNER, _BANNER
        try:
            return super().run()
        finally:
            w._BANNER = old

    def _quit_msg(self) -> None:
        self._exit_msg = (
            "\n" + _RULE + "\n"
            "Saved. Lasers dark, all-zero frames sent.\n"
            "Pick up exactly where you stopped with:\n"
            "    .venv\\Scripts\\python.exe laser_recal_wizard.py\n"
            "and choose [r]esume. Everything you measured is in\n"
            "    %s\n" % self.session_path +
            "The main bench session (%s)\n" % self.main_session_path +
            "is untouched until the merge step runs.\n" + _RULE)

    # ── step 4: config.py ─────────────────────────────────────────────
    def _echo_filtered(self, text) -> None:
        """write_results echoes one note per pattern name, and this session
        inherits 79 names it did not measure. Every one of them is already
        in laser_bench.json, so the notes are all 'kept' - true, and 79
        lines of noise in a session whose whole promise is that it is
        short. Count them, print one line instead."""
        s = str(text)
        if "already exists" in s:
            self._suppressed_notes += 1
            return
        print(s)

    def do_write(self):
        if self.dry_run:
            self._prepare_dry_targets()
        before = self.band_before
        after = self.session.get("ycal") or {}
        print("")
        print("THE Y BAND, OLD vs NEW")
        print(_RULE)
        print("  on file : CH14 %s-%s  invert=%s"
              % (before.get("lo"), before.get("hi"), before.get("invert")))
        if after.get("lo") is None:
            print("  measured: (ycal was not run this morning - the band on")
            print("            file stands, and nothing below changes it)")
        else:
            print("  measured: CH14 %s-%s  invert=%s%s"
                  % (after.get("lo"), after.get("hi"), after.get("invert"),
                     "   <- UNCHANGED" if self._band_same() else
                     "   <- CHANGED"))
            if not self._band_same():
                print("  A changed band re-fits EVERY extent cap in every")
                print("  show: the size ceiling for a rotated pattern is")
                print("  measured in units of this band, so moving an edge")
                print("  moves all of them. Step 7 offers the regen.")
            if after.get("out_of_range"):
                print("  You marked the fixture OUT OF RANGE at CH14=127.")
                print("  Tilt both heads down and re-run ycal; this band is")
                print("  the fixture's stop, not the floor you chose.")
        print(_RULE)
        self._tag_change_table()
        print("")
        print("Here is exactly what will change. Nothing is written yet.")
        print(_RULE)
        self._suppressed_notes = 0
        report = w.write_results(
            self.session, self.config_path, self.json_path,
            confirm=lambda _d: self.ask_yn(
                "Write these changes to config.py?", "n"),
            backup_root=self.backup_root, echo=self._echo_filtered)
        if self._suppressed_notes:
            print("  (%d pattern names inherited from config were already in "
                  "laser_bench.json - kept as they are)" % self._suppressed_notes)
        print(_RULE)
        self.session["write_report"] = {
            k: report[k] for k in ("written", "backup", "notes", "verified",
                                   "message", "restored")}
        if not report["written"] and not report["restored"]:
            return "skipped", report["message"] or "nothing written"
        if report["restored"]:
            return "failed", ("write failed and was rolled back: %s"
                              % report["message"])
        print("written and verified: %s" % report["message"])
        self._hand_edit_notes()
        return "done", "written, backup in %s" % report["backup"]

    def _tag_change_table(self) -> None:
        """Which TAGS actually changed, key by key.

        The unified diff below this rewrites the whole LASER_PATTERN_TAGS
        block, because the writer re-emits the dict in laser_test's own
        print_tags format and the block on disk was laid out differently.
        That is a formatting change, not eighty measurements changing their
        minds - so say which keys really moved before showing it."""
        old = const_from_file(self.config_path, "LASER_PATTERN_TAGS") or {}
        new = self.session.get("tags") or {}
        if not new:
            return
        added = [k for k in sorted(new, key=str) if k not in old]
        changed = [k for k in sorted(new, key=str)
                   if k in old and old[k] != new[k]]
        gone = [k for k in sorted(old, key=str) if k not in new]
        print("")
        print("TAGS - WHAT ACTUALLY CHANGED (%d new, %d changed, %d dropped, "
              "%d untouched)" % (len(added), len(changed), len(gone),
                                 len(new) - len(added) - len(changed)))
        print(_RULE)
        for k in changed:
            print("  ~ %-38s %r -> %r" % (k, old[k], new[k]))
        for k in added:
            print("  + %-38s %r" % (k, new[k]))
        if gone and not self.seed_config:
            print("  - %d tags would be DROPPED, because a dry run starts "
                  "from a" % len(gone))
            print("    blank sheet on purpose (it must not report "
                  "measurements it")
            print("    never made). A real run inherits them and drops "
                  "nothing;")
            print("    --seed-config makes the rehearsal inherit them too.")
        else:
            for k in gone:
                print("  - %-38s (was %r)" % (k, old[k]))
        vold = const_from_file(self.config_path, "LASER_BENCH_VERIFIED") or {}
        caps = (vold.get("capabilities") or {})
        if (self.session.get("tags") or {}).get("draw_verified") and not \
                caps.get("draw_band1"):
            print("  + LASER_BENCH_VERIFIED capabilities.draw_band1 / "
                  "draw_band2")
            print("      the CH16 write-on unlock - the engine stops "
                  "substituting a pop")
        print(_RULE)
        print("Everything else in the block below is the same value in a")
        print("different layout: the writer re-emits the whole dict in")
        print("laser_test's print_tags format. Read the table above; the")
        print("diff is there so nothing is hidden from you.")

    def _band_same(self) -> bool:
        a, b = self.band_before, (self.session.get("ycal") or {})
        if b.get("lo") is None:
            return True
        return (int(a.get("lo") or -1) == int(b["lo"])
                and int(a.get("hi") or -1) == int(b["hi"])
                and bool(a.get("invert")) == bool(b.get("invert")))

    def _hand_edit_notes(self) -> None:
        """What the engine should read NEXT. Said out loud, never edited in
        behind your back - none of these keys exists yet, and inventing one
        silently is how a show starts obeying a number nobody chose."""
        tags = self.session.get("tags") or {}
        rows = [(k, t, why) for k, t, why in ENGINE_FOLLOWUPS
                if tags.get(t) is not None]
        if not rows:
            return
        print("")
        print("FOR THE ENGINE, NOT FOR THIS TOOL")
        print(_RULE)
        print("The ladder's numbers are now in config.LASER_PATTERN_TAGS,")
        print("where anything can read them. These are the config keys the")
        print("authored engine should grow next - none of them exists yet,")
        print("and this tool deliberately did not invent them:")
        for key, tag, why in rows:
            print("")
            print("  %s = %r" % (key, tags.get(tag)))
            print("      from tag %r" % tag)
            for line in _wrap(why, 66):
                print("      %s" % line)
        print(_RULE)

    # ── step 5: the main session ──────────────────────────────────────
    def merged_main_session(self, main: dict) -> dict:
        """The main bench session with this morning's three results folded
        in. Pure function of the two dicts, so a test can check it."""
        out = copy.deepcopy(main)
        out.setdefault("tags", {})
        out["tags"].update(self.session.get("tags") or {})
        ycal = self.session.get("ycal") or {}
        if ycal.get("lo") is not None:
            out["ycal"] = copy.deepcopy(ycal)
        stamp = w._now_iso()
        today = datetime.date.today().isoformat()
        by_key = {}
        for idx, st in enumerate(w.build_steps()):
            by_key[st.key] = str(idx)
        for mine, theirs in (("ycal", "ycal"), ("drawtest", "drawtest"),
                             ("ladder", "steptest")):
            rec = None
            for st in (self.session.get("steps") or {}).values():
                if st.get("key") == mine:
                    rec = st
                    break
            if not rec or rec.get("status") != "done":
                continue
            idx = by_key.get(theirs)
            if idx is None:
                continue
            out.setdefault("steps", {})[idx] = {
                "key": theirs, "status": "done",
                "note": "%s (morning recal %s)" % (rec.get("note", ""), today),
                "ts": stamp}
        out.setdefault("recal", []).append({
            "date": today,
            "ts": stamp,
            "session": os.path.basename(self.session_path),
            "band": copy.deepcopy(ycal) or None,
            "draw_verified": (self.session.get("tags") or {}).get(
                "draw_verified"),
            "ladder": ladder_summary(self.session.get("tags") or {}),
        })
        out["updated"] = stamp
        return out

    def do_merge(self):
        path = self.main_session_path
        if self.dry_run:
            os.makedirs(self.out_dir, exist_ok=True)
            sandbox = os.path.join(self.out_dir, MAIN_SESSION_NAME)
            if os.path.exists(path):
                shutil.copy2(path, sandbox)
            print("DRY RUN: merging into a sandbox COPY at %s" % sandbox)
            print("         %s is NOT touched." % path)
            path = sandbox
        main = w.load_session(path)
        if not main:
            print("No readable bench session at %s - nothing to merge into."
                  % path)
            print("That is not a problem: config.py is already written, and")
            print("the next full bench run will start fresh.")
            return "skipped", "no main session at %s" % path
        merged = self.merged_main_session(main)
        old = _session_text(main)
        new = _session_text(merged)
        if old == new:
            return "skipped", "the main session already says all of this"
        diff = w.unified(old, new, path)
        print(diff if diff.strip() else "(no textual diff)")
        if not self.ask_yn("Merge these results into %s?"
                           % os.path.basename(path), "n"):
            return "skipped", "not merged - config.py is still written"
        backup = w.make_backup([path], self.backup_root)
        print("backed up to %s" % backup)
        w.save_session(path, merged)
        check = w.load_session(path)
        ok = bool(check) and all(
            check.get("tags", {}).get(k) == v
            for k, v in (self.session.get("tags") or {}).items()
            if not isinstance(v, (dict, list)))
        if not ok:
            b = os.path.join(backup, os.path.basename(path))
            if os.path.exists(b):
                shutil.copy2(b, path)
            print("!! the merged session did not load back correctly -")
            print("!! RESTORED %s from %s" % (path, backup))
            return "failed", "merge rolled back"
        print("merged: the big wizard now shows this morning's results.")
        return "done", "merged into %s, backup in %s" % (path, backup)

    # ── step 7: regen, but only when the band actually moved ──────────
    def do_regen(self):
        if self._band_same():
            print("The Y band did not change this morning, so every extent")
            print("cap in every show is still fitted to the same numbers and")
            print("there is nothing for a regen to re-fit. Skipping it.")
            print("(If you want one anyway: run laser_bench_wizard.py and")
            print("choose the regen step, or the four commands in")
            print("docs/shows/OVERTHINKER_TEST_NOTES.md.)")
            return "skipped", "band unchanged - no regen needed"
        b = self.session.get("ycal") or {}
        print("The Y band CHANGED (CH14 %s-%s -> %s-%s). Every pattern's"
              % (self.band_before.get("lo"), self.band_before.get("hi"),
                 b.get("lo"), b.get("hi")))
        print("size ceiling is fitted against the band - the rule is 'the")
        print("lowest lit point of this shape may not fall below the band")
        print("floor', and half_span is measured in units of the band - so")
        print("moving an edge re-fits EVERY extent cap in the show.")
        return super().do_regen()


def _session_text(d: dict) -> str:
    """Exactly what laser_bench_wizard.save_session would write."""
    return json.dumps(d, indent=1, ensure_ascii=False, sort_keys=False)


def _wrap(text: str, width: int) -> list:
    out, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            out.append(line)
            line = word
        else:
            line = (line + " " + word) if line else word
    if line:
        out.append(line)
    return out


_BANNER = """\
======================================================================
 MORNING LASER RECAL  -  three things, then out
----------------------------------------------------------------------
 1. ycal      the vertical band, with today's out-of-range question
 2. drawtest  does CH16 draw the pattern on, or just pop it on
 3. ladder    per-axis smoothness vs RATE (the slow end included)
----------------------------------------------------------------------
 Starts DARK, nothing emits until you type ARM, saves after every step.
 At ANY prompt you may type:  skip   redo   back   quit
======================================================================\
"""


# ══════════════════════════════════════════════════════════════════════
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0

    def opt(name, default=""):
        if name in argv:
            k = argv.index(name)
            if k + 1 < len(argv):
                return argv[k + 1]
        return default

    wiz = RecalWizard(dry_run="--dry-run" in argv,
                      answers_path=opt("--answers"),
                      session_dir=opt("--session-dir"),
                      session_path=opt("--session"),
                      main_session_path=opt("--main-session"),
                      config_path=opt("--config"),
                      json_path=opt("--bench-json"),
                      out_dir=opt("--out-dir"),
                      fresh="--fresh" in argv,
                      seed_config=True if "--seed-config" in argv else None)
    try:
        return wiz.run()
    except _Control as c:
        if c.verb == "quit":
            wiz._quit_msg()
            print(wiz._exit_msg)
            try:
                if wiz.bench is not None:
                    wiz.bench.finish()
            except Exception:                        # noqa: BLE001
                pass
            return 0
        raise
    except KeyboardInterrupt:
        try:
            if wiz.bench is not None:
                wiz.bench.finish(quiet=True)
        except Exception:                            # noqa: BLE001
            pass
        wiz.save()
        print("\nCtrl-C: all-zero frames sent; lasers dark. Session saved at "
              "%s" % wiz.session_path)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
