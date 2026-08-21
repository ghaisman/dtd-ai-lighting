"""
tests/test_recal_wizard.py — THE MORNING RECAL (laser_recal_wizard.py).

Plain stdlib script, same doctrine as test_bench_wizard.py: no pytest, no
rig, no sockets, no lasers. The wizard's --dry-run stubs the Art-Net sender
and the clock and scripts the answers, so the whole three-step flow -
including the ladder, the writer, the merge and the resume - is exercised
here exactly as the user would drive it.

  1. THE DRY-RUN FLOW — every step runs, in order, on a tempdir session;
     the recal session lands in the SANDBOX (never logs/bench), the write
     step writes the sandbox config, and the merge lands in the sandbox
     copy of the main session.
  2. THE LADDER ARITHMETIC — the tags derived from a set of rungs are the
     ones the engine is promised, with the user's own reported shape (X
     smooth everywhere, Y choppy at the slow end, angle choppy slow and
     clean fast). 'acceptable' never widens a budget; a previous value is
     never lowered.
  3. THE WRITER, ON COPIES — the Y band, the ladder tags and the CH16 draw
     unlock land in a COPY of config.py, it still imports, and a COPY of
     laser_bench.json is left alone because a recal names no new shape.
  4. THE MERGE — the big wizard's session gains today's three results, its
     own history survives, and the file is only touched by that one step.
  5. ISOLATION — the REAL logs/bench/session.json, config.py and
     dmx/laser_bench.json are byte-identical before and after the suite.
  6. THE STEP LIST — three measurements, numbered, each with a real
     explanation; skip/redo/back/quit everywhere.
  8. THE R-HEAD CHECK (critic P1-1) — the two poses really are the two
     symmetry conventions, the verdict table reads all four answer pairs,
     and the engine consequence is a no-op until the rig says otherwise.

Run:  .venv\\Scripts\\python.exe tests\\test_recal_wizard.py
"""
from __future__ import annotations

import ast
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import laser_bench_wizard as w                                   # noqa: E402
import laser_recal_wizard as r                                   # noqa: E402

ROOT = w.ROOT
PY = sys.executable
REAL_SESSION = os.path.join(ROOT, "logs", "bench", "session.json")


# ── the house Group helper ────────────────────────────────────────────
class Group:
    def __init__(self, num: int, title: str) -> None:
        self.num, self.title = num, title
        self.fails: list = []
        self.checks = 0

    def check(self, cond, msg: str) -> bool:
        self.checks += 1
        if not cond:
            self.fails.append(msg)
        return bool(cond)

    def report(self) -> bool:
        tag = "PASS" if not self.fails else "FAIL"
        print("%s  group %d: %s (%d checks)" % (tag, self.num, self.title,
                                                self.checks))
        for m in self.fails[:6]:
            print("        %s" % m)
        if len(self.fails) > 6:
            print("        ... and %d more" % (len(self.fails) - 6))
        return not self.fails


# ── helpers ───────────────────────────────────────────────────────────
def const(path: str, name: str):
    """One module-level constant out of a config file, without importing
    it (the copies live outside the repo)."""
    with io.open(path, "rb") as fh:
        src = fh.read().decode("utf-8")
    found = None
    for node in ast.parse(src).body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == name):
            found = node
    if found is None:
        raise AssertionError("no assignment %r in %s" % (name, path))
    return ast.literal_eval(found.value)


def sha(path: str) -> bytes:
    with io.open(path, "rb") as fh:
        return fh.read()


def load(path: str) -> dict:
    with io.open(path, encoding="utf-8") as fh:
        return json.load(fh)


def quiet(fn, *a, **kw) -> tuple:
    """(return value, printed text) — capture_quiet keeps only the text."""
    buf = io.StringIO()
    old, sys.stdout = sys.stdout, buf
    try:
        got = fn(*a, **kw)
    finally:
        sys.stdout = old
    return got, buf.getvalue()


def write_answers(path: str, lines) -> str:
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def a_session_dir(tmp: str, name: str, with_main: bool = True) -> str:
    """A bench directory of our own, optionally holding a COPY of the real
    main session. Nothing in this suite ever names logs/bench."""
    d = os.path.join(tmp, name)
    os.makedirs(d, exist_ok=True)
    if with_main and os.path.exists(REAL_SESSION):
        shutil.copy2(REAL_SESSION, os.path.join(d, "session.json"))
    return d


def run_recal(sdir: str, answers: str = "", extra=()) -> tuple:
    """Drive the real command line the user runs, in --dry-run."""
    cmd = [PY, os.path.join(ROOT, "laser_recal_wizard.py"), "--dry-run",
           "--session-dir", sdir]
    if answers:
        cmd += ["--answers", answers]
    cmd += list(extra)
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def sandbox(sdir: str) -> str:
    return os.path.join(sdir, "recal_dryrun")


def rungs(axis_rates, verdicts):
    return [(rate, v) for rate, v in zip(axis_rates, verdicts)]


def reported_result() -> dict:
    """The user's own report, as a ladder result: X smooth at every rate,
    Y choppy at the two slowest, rotation choppy at the slowest and clean
    once it speeds up."""
    return {
        "fps": 40.0, "bpm": 90.0, "aborted": False,
        "x": rungs(r.X_RATES, ["s", "s", "s", "s", "s"]),
        "y": rungs(r.Y_RATES, ["c", "c", "a", "s", "s"]),
        # ANGLE_BARS is bars per half turn, slow -> fast
        "angle": rungs(r.ANGLE_BARS, ["c", "c", "a", "s", "s"]),
        "spin": rungs(r.SPIN_SPEEDS, ["c", "a", "s"]),
    }


# ══════════════════════════════════════════════════════════════════════
def group_1_dry_flow(g: Group, tmp: str) -> None:
    sdir = a_session_dir(tmp, "g1")
    main_before = sha(os.path.join(sdir, "session.json"))
    rc, out = run_recal(sdir, extra=["--fresh", "--seed-config"])
    g.check(rc == 0, "the dry run exited %d" % rc)

    ses = os.path.join(sandbox(sdir), "recal_session.json")
    g.check(os.path.exists(ses), "no recal session written to the sandbox")
    g.check(not os.path.exists(os.path.join(sdir, "recal_session.json")),
            "a DRY RUN wrote the real recal session file")
    s = load(ses)
    done = {v.get("key"): v.get("status") for v in s["steps"].values()}
    for key in ("safety", "ycal", "drawtest", "ladder", "write", "merge",
                "verify"):
        g.check(done.get(key) == "done",
                "step %r is %r, not done" % (key, done.get(key)))

    g.check(s["ycal"].get("lo") is not None, "ycal did not record a band")
    g.check("out_of_range" in (s["ycal"] or {}),
            "the out-of-range question was never asked")
    g.check(s["tags"].get("draw_verified") is True,
            "drawtest did not tag draw_verified")
    g.check(isinstance(s.get("ladder"), dict) and s["ladder"].get("x"),
            "the ladder's rungs were not saved to the session")

    # the R-head check (critic P1-1): the scripted answers say MIRROR reads
    # upright and UNISON does not, which is the engine's current behaviour -
    # so it records the answer and tags NOTHING.
    rh = s.get("rhead") or {}
    g.check(rh.get("mirror") is True and rh.get("unison") is False,
            "the R-head step did not record both answers: %r" % (rh,))
    g.check(rh.get("convention") == "mirror",
            "MIRROR upright / UNISON flipped did not read as the mirror "
            "convention: %r" % (rh.get("convention"),))
    g.check((s.get("tags") or {}).get("r_unit_rotation_convention")
            == "mirror",
            "the answer the rig gave was not recorded as a tag: %r"
            % ((s.get("tags") or {}).get("r_unit_rotation_convention"),))
    # ... and recording it must not move a byte: `mirror` IS what shipped.
    # (group 8 proves that against the fixture; this only proves the tag
    # the wizard writes is the one the engine reads as a no-op.)
    g.check(r.rhead_verdict(True, False)["convention"] == "mirror",
            "the wizard and the engine disagree about the default name")

    # the three headline numbers reached config - in the SANDBOX
    cfg = os.path.join(sandbox(sdir), "config.py")
    g.check(os.path.exists(cfg), "the dry run wrote no sandbox config")
    g.check(const(cfg, "LASER_Y_MIN") == s["ycal"]["lo"],
            "the measured band did not reach the sandbox config")
    tags = const(cfg, "LASER_PATTERN_TAGS")
    g.check(tags.get("y_step_smooth") is not None,
            "the ladder tags did not reach config.LASER_PATTERN_TAGS")
    unlock = const(cfg, "LASER_BENCH_VERIFIED")
    g.check(unlock.get("capabilities", {}).get("draw_band1") is True,
            "a verified drawtest did not unlock draw_band1")

    # the merge landed in the sandbox copy, not the one we handed it
    merged = os.path.join(sandbox(sdir), "session.json")
    g.check(os.path.exists(merged), "the merge step wrote nothing")
    g.check(sha(os.path.join(sdir, "session.json")) == main_before,
            "a DRY RUN modified the main session it was pointed at")
    m = load(merged)
    g.check(m["tags"].get("y_step_smooth") is not None,
            "the merge did not carry the ladder tags across")
    g.check(m["ycal"] == s["ycal"], "the merge did not carry the band across")
    g.check(isinstance(m.get("recal"), list) and m["recal"],
            "the merge left no record of the recal")

    # the console said the things a user needs to read
    for phrase in ("[1/3]", "[2/3]", "[3/3]", "OUT OF RANGE",
                   "same way up", "upside down",
                   "TILT BOTH HEADS DOWN", "THE Y BAND, OLD vs NEW",
                   "TAGS - WHAT ACTUALLY CHANGED", "FOR THE ENGINE",
                   "LASER_ANGLE_SWEEP_MIN_RATE"):
        g.check(phrase in out, "the session never printed %r" % phrase)
    g.check("skip" in out and "quit" in out,
            "the control words were never offered")

    # a control word part way down the ladder keeps every rung already
    # judged - the hour is only worth having if quitting does not burn it
    sdir2 = a_session_dir(tmp, "g1b")
    rc, out = run_recal(sdir2, write_answers(
        os.path.join(tmp, "g1b.txt"), [r"ANGLE \(CH10\) => quit"]),
        extra=["--fresh"])   # no --seed-config: the live config may carry a REAL ladder
                             # (it does since the 2026-08-21 morning run), and this check is
                             # about what the dry run itself judged
    g.check(rc == 0, "the mid-ladder quit exited %d" % rc)
    s2 = load(os.path.join(sandbox(sdir2), "recal_session.json"))
    g.check(s2["tags"].get("x_sweep_min_bytes_per_frame_smooth") is not None,
            "quitting mid-ladder threw away the X rungs")
    g.check("y_step_smooth" in s2["tags"],
            "quitting mid-ladder threw away the Y rungs")
    g.check("angle_sweep_min_rate_smooth" not in s2["tags"],
            "an axis that was never judged still produced a tag")
    g.check("Saved." in out and "[r]esume" in out,
            "quitting did not print how to resume")
    g.check("untouched until the merge step" in out,
            "quitting did not say the main session is still untouched")


def group_2_ladder_math(g: Group, _tmp: str) -> None:
    res = reported_result()
    t = r.ladder_tags(res)
    for key in ("x_sweep_min_bytes_per_frame_smooth", "y_step_smooth",
                "angle_sweep_max_rate_smooth", "angle_sweep_min_rate_smooth",
                "x_travel_max_span_per_beat", "whiptest_verified",
                "angle_sweep_rate_units", "angle_sweep_min_bars"):
        g.check(key in t, "the ladder did not write the tag %r" % key)

    g.check(t["x_sweep_min_bytes_per_frame_smooth"] == min(r.X_RATES),
            "X smooth at every rate should floor at the slowest: %r"
            % t["x_sweep_min_bytes_per_frame_smooth"])
    g.check(t["x_sweep_max_bytes_per_frame_smooth"] == max(r.X_RATES),
            "X ceiling wrong: %r" % t["x_sweep_max_bytes_per_frame_smooth"])
    g.check(t["whiptest_verified"] is True, "a smooth X did not verify whip")

    g.check(t["y_step_smooth"] is True, "Y was smooth at 1 and 2 bytes/frame")
    g.check(t["y_step_min_bytes_per_frame_smooth"] == 1.0,
            "the Y floor should be the slowest SMOOTH rung: %r"
            % t["y_step_min_bytes_per_frame_smooth"])
    g.check(t["y_step_min_bytes_per_frame_usable"] == 0.5,
            "the 'acceptable' rung should show up as usable, not smooth: %r"
            % t["y_step_min_bytes_per_frame_usable"])

    # the whole point: rotation has a FLOOR, and it is not the slowest rung
    g.check(t["angle_sweep_min_rate_smooth"] == 2.0,
            "the angle floor should be 2 half-turns/bar (0.5 bars), got %r"
            % t["angle_sweep_min_rate_smooth"])
    g.check(t["angle_sweep_max_rate_smooth"] == 4.0,
            "the angle ceiling is the fastest smooth rung: %r"
            % t["angle_sweep_max_rate_smooth"])
    g.check(t["angle_sweep_min_rate_usable"] == 1.0,
            "the 'acceptable' angle rung should be usable: %r"
            % t["angle_sweep_min_rate_usable"])
    g.check(t["angle_sweep_min_bars"] == 0.25,
            "angle_sweep_min_bars must stay laser_test's meaning (bars per "
            "half turn at the FASTEST smooth rate): %r"
            % t["angle_sweep_min_bars"])
    g.check(t["angle_sweep_min_rate_smooth"] > t["angle_sweep_min_rate_usable"],
            "smooth must be a stricter floor than usable")

    # 'acceptable' never widens a budget
    weak = dict(res)
    weak["x"] = rungs(r.X_RATES, ["a", "a", "a", "a", "a"])
    tw = r.ladder_tags(weak)
    g.check(tw["x_sweep_min_bytes_per_frame_smooth"] is None,
            "an 'acceptable' answer claimed smoothness")
    g.check("x_travel_max_span_per_beat" not in tw,
            "an 'acceptable' answer widened the X travel budget")

    # a previous, larger value is never lowered
    prev = {"x_travel_max_span_per_beat": 0.95}
    slow = dict(res)
    slow["x"] = rungs(r.X_RATES, ["s", "c", "c", "c", "c"])
    ts = r.ladder_tags(slow, prev)
    g.check(ts["x_travel_max_span_per_beat"] >= 0.95,
            "a slower measurement LOWERED a travel budget already on file: "
            "%r" % ts["x_travel_max_span_per_beat"])

    # nothing was smooth anywhere: no floor is invented, nothing is unlocked
    dead = {"fps": 40.0, "bpm": 90.0,
            "x": rungs(r.X_RATES, ["c"] * 5),
            "y": rungs(r.Y_RATES, ["c"] * 5),
            "angle": rungs(r.ANGLE_BARS, ["c"] * 5), "spin": []}
    td = r.ladder_tags(dead, {"whiptest_verified": True})
    g.check(td["y_step_smooth"] is False, "a dead ladder claimed Y smooth")
    g.check(td["angle_sweep_min_rate_smooth"] is None,
            "a dead ladder invented an angle floor")
    g.check("whiptest_verified" not in td,
            "a bad morning re-LOCKED a capability the bench had verified")

    # the summary says something true and readable about each axis
    lines = r.ladder_summary(t)
    g.check(len(lines) >= 3, "the ladder summary is missing axes: %r" % lines)
    g.check(any("SLOWER" in ln for ln in lines),
            "the summary never states the slow-end floor: %r" % lines)

    # the engine follow-ups all point at tags the ladder actually writes
    for key, tag, why in r.ENGINE_FOLLOWUPS:
        g.check(key.startswith("LASER_"), "%r is not a config key" % key)
        g.check(len(why) > 60, "%s has no real explanation" % key)
        g.check(tag in t or tag == "x_travel_max_span_per_beat",
                "follow-up %s names tag %r, which the ladder never writes"
                % (key, tag))


def group_3_writer_on_copies(g: Group, tmp: str) -> None:
    d = os.path.join(tmp, "g3")
    os.makedirs(d, exist_ok=True)
    cfg = os.path.join(d, "config.py")
    js = os.path.join(d, "laser_bench.json")
    shutil.copy2(w.CONFIG_PATH, cfg)
    shutil.copy2(w.BENCH_JSON_PATH, js)
    js_before = sha(js)
    sdir = a_session_dir(tmp, "g3dir")

    wiz = r.RecalWizard(session_dir=sdir,
                        session_path=os.path.join(d, "recal.json"),
                        config_path=cfg, json_path=js, fresh=True)
    wiz.answers = r.RecalAnswers(write_answers(
        os.path.join(d, "ans.txt"), [r"Write these changes => y"]))
    wiz.session["ycal"] = {"lo": 108, "hi": 126, "invert": True,
                           "out_of_range": False}
    tags = dict(const(cfg, "LASER_PATTERN_TAGS"))
    tags["draw_verified"] = True
    tags["draw_manual_lo"] = 3
    tags["draw_manual_hi"] = 58
    tags.update(r.ladder_tags(reported_result(), tags))
    wiz.session["tags"] = tags

    out = w.capture_quiet(wiz.do_write)
    g.check("written and verified" in out,
            "the writer did not report a verified write: %s" % out[-400:])
    g.check(const(cfg, "LASER_Y_MIN") == 108, "LASER_Y_MIN not written")
    g.check(const(cfg, "LASER_Y_MAX") == 126, "LASER_Y_MAX not written")
    g.check(const(cfg, "LASER_Y_INVERT") is True, "LASER_Y_INVERT not written")
    got = const(cfg, "LASER_PATTERN_TAGS")
    g.check(got == tags, "LASER_PATTERN_TAGS is not the session's dict")
    for key in ("angle_sweep_min_rate_smooth", "angle_sweep_max_rate_smooth",
                "y_step_smooth", "x_sweep_min_bytes_per_frame_smooth"):
        g.check(key in got, "%s did not reach config.py" % key)
    unlock = const(cfg, "LASER_BENCH_VERIFIED")
    g.check(unlock.get("capabilities", {}).get("draw_band1") is True,
            "the CH16 unlock did not reach LASER_BENCH_VERIFIED")
    g.check(unlock.get("patterns", {}).get("cone") is True,
            "the writer dropped an unlock the recal never measured")

    g.check(sha(js) == js_before,
            "a recal - which names no new shape - rewrote laser_bench.json")
    g.check("laser_bench.json: '" not in out,
            "the inherited pattern names were not collapsed to one line")
    g.check("already in laser_bench.json" in out,
            "the collapsed line does not say what was skipped")
    g.check("TAGS - WHAT ACTUALLY CHANGED" in out,
            "the writer never said which tags actually moved")
    g.check("draw_verified" in out and "angle_sweep_min_rate_smooth" in out,
            "the change table did not name the changed tags")

    # the config copy still imports the way the project loads it
    p = subprocess.run([PY, cfg], cwd=d, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=180)
    g.check(p.returncode == 0, "the written config does not run: %s"
            % (p.stderr or "")[-300:])


def group_4_merge(g: Group, tmp: str) -> None:
    sdir = a_session_dir(tmp, "g4")
    main_path = os.path.join(sdir, "session.json")
    before = load(main_path)
    wiz = r.RecalWizard(session_dir=sdir, fresh=True)
    wiz.answers = r.RecalAnswers(write_answers(
        os.path.join(tmp, "g4ans.txt"), [r"Merge these results => y"]))
    wiz.session["ycal"] = {"lo": 111, "hi": 127, "invert": True,
                           "out_of_range": True}
    wiz.session["tags"] = {"draw_verified": True,
                           "angle_sweep_min_rate_smooth": 2.0}
    wiz.session["steps"] = {
        "1": {"key": "ycal", "status": "done", "note": "band CH14 111-127"},
        "2": {"key": "drawtest", "status": "done", "note": "draw ok"},
        "3": {"key": "ladder", "status": "done", "note": "ladder ok"}}

    merged = wiz.merged_main_session(before)
    g.check(before == load(main_path),
            "merged_main_session mutated the session it was handed")
    g.check(merged["tags"]["draw_verified"] is True,
            "the merge did not overwrite the old draw answer")
    g.check(merged["tags"].get("seg16_color") is not None,
            "the merge dropped tags the big bench measured")
    g.check(merged["ycal"]["lo"] == 111, "the merge did not carry the band")
    g.check(merged["recal"][-1]["band"]["out_of_range"] is True,
            "the merge record lost the out-of-range verdict")
    keys = [merged["steps"][k]["key"] for k in merged["steps"]]
    g.check("steptest" in keys, "the ladder did not land on the big wizard's "
                                "steptest row")
    for idx, rec in merged["steps"].items():
        if rec.get("key") in ("ycal", "drawtest", "steptest"):
            g.check("morning recal" in rec.get("note", ""),
                    "step %s does not say where its result came from" % idx)
    g.check(len(merged["steps"]) == len(before["steps"]),
            "the merge invented or lost steps: %d -> %d"
            % (len(before["steps"]), len(merged["steps"])))

    # ...and the file itself, through the confirm + backup path
    (status, note), out = quiet(wiz.do_merge)
    g.check(status == "done", "do_merge reported %r: %s" % (status, note))
    after = load(main_path)
    g.check(after["tags"]["draw_verified"] is True,
            "do_merge did not write the main session")
    g.check("backed up to" in out, "do_merge wrote without a backup")
    g.check(len(after.get("recal") or []) >= 1,
            "do_merge left no recal record")
    g.check(after["created"] == before["created"],
            "do_merge started a new session instead of merging")

    # a bench directory with no main session is not an error
    empty = os.path.join(tmp, "g4empty")
    os.makedirs(empty, exist_ok=True)
    wiz2 = r.RecalWizard(session_dir=empty, fresh=True)
    wiz2.answers = r.RecalAnswers("")
    (st, _nt), txt = quiet(wiz2.do_merge)
    g.check(st == "skipped", "a missing main session was treated as a failure")
    g.check("nothing to merge" in txt,
            "a missing main session was not explained")


def group_5_isolation(g: Group, tmp: str) -> None:
    """Everything the suite touches is a copy. Proven, not asserted."""
    sdir = a_session_dir(tmp, "g5")
    rc, out = run_recal(sdir, extra=["--fresh"])
    g.check(rc == 0, "the blank-sheet dry run exited %d" % rc)
    g.check("blank sheet" in out or "EMPTY tag sheet" in out,
            "a dry run inherited the live config's tags silently")

    # every path the wizard resolves lands under the directory we gave it
    wiz = r.RecalWizard(session_dir=sdir, fresh=True)
    for name, path in (("session", wiz.session_path),
                       ("main session", wiz.main_session_path),
                       ("backups", wiz.backup_root),
                       ("sandbox", wiz.out_dir)):
        g.check(os.path.abspath(path).startswith(os.path.abspath(sdir)),
                "the %s path escaped the session dir: %s" % (name, path))
    g.check(os.path.basename(wiz.session_path) == "recal_session.json",
            "the recal session must not be named session.json")

    # the env var does the same job as the flag
    old = os.environ.get("LASER_BENCH_DIR")
    os.environ["LASER_BENCH_DIR"] = sdir
    try:
        g.check(os.path.abspath(r.bench_dir()) == os.path.abspath(sdir),
                "LASER_BENCH_DIR was ignored")
        wiz2 = r.RecalWizard(fresh=True)
        g.check(os.path.abspath(wiz2.session_path).startswith(
            os.path.abspath(sdir)),
            "LASER_BENCH_DIR did not move the session: %s" % wiz2.session_path)
    finally:
        if old is None:
            os.environ.pop("LASER_BENCH_DIR", None)
        else:
            os.environ["LASER_BENCH_DIR"] = old
    g.check(os.path.abspath(r.bench_dir()) == os.path.abspath(w.bench_dir()),
            "the two wizards disagree about where logs/bench is")


def group_6_steps_and_controls(g: Group, tmp: str) -> None:
    steps = r.build_steps()
    keys = [s.key for s in steps]
    g.check(keys == ["safety", "ycal", "drawtest", "ladder", "rhead",
                     "write", "merge", "verify", "regen"],
            "the step order is wrong: %r" % keys)
    g.check(steps[keys.index("rhead")].optional,
            "the 30-second R-head check must be optional - it is an extra, "
            "not one of the morning's three measurements")
    g.check(sum(1 for s in steps if "[1/3]" in s.title
                or "[2/3]" in s.title or "[3/3]" in s.title) == 3,
            "the three measurements are not numbered [n/3]")
    for i, st in enumerate(steps):
        g.check(len(st.why) > 120, "step %d (%s) has no real explanation"
                % (i, st.key))
        g.check("WHAT" in st.why, "step %d (%s) never says what it does"
                % (i, st.key))
    g.check(steps[-1].optional, "the regen must be optional")
    g.check(not steps[1].optional, "ycal must not be optional")
    g.check(steps[3].finish_word == "abort",
            "the ladder must close cleanly on a control word")
    g.check(steps[3].key == "ladder", "the ladder moved out of slot 3")

    # the ladder's own prompts have scripted answers, and the control words
    # still reach the wizard
    ans = r.RecalAnswers("")
    g.check(ans.next("    X (CH13) 1 bytes/frame - [s]mooth", "c") == "s",
            "the dry-run script does not answer the X ladder")
    g.check(ans.next("    Y (CH14) 0.125 bytes/frame - [s]mooth", "c") == "c",
            "the dry-run script does not answer the Y ladder")
    g.check(ans.next("Type ARM to enable emission", "") == "ARM",
            "the recal answers lost the big wizard's built-in script")

    wiz = r.RecalWizard(dry_run=True, session_dir=a_session_dir(
        tmp, "g6", with_main=False), fresh=True)
    for word, verb in (("skip", "skip"), ("redo", "redo"), ("back", "back"),
                       ("quit", "quit")):
        wiz.answers = r.RecalAnswers(write_answers(
            os.path.join(tmp, "g6w.txt"), [r".* => " + word]))
        try:
            w.capture_quiet(wiz.ask, "anything", "")
            g.check(False, "%r was not treated as a control word" % word)
        except w._Control as c:
            g.check(c.verb == verb, "%r mapped to %r" % (word, c.verb))

    # the band-changed test is what gates the regen offer
    wiz.band_before = {"lo": 115, "hi": 127, "invert": True}
    wiz.session["ycal"] = {"lo": 115, "hi": 127, "invert": True}
    g.check(wiz._band_same(), "an identical band was reported as changed")
    wiz.session["ycal"] = {"lo": 110, "hi": 127, "invert": True}
    g.check(not wiz._band_same(), "a moved band was reported as unchanged")
    wiz.session["ycal"] = {}
    g.check(wiz._band_same(), "a skipped ycal must not trigger a regen")


def group_8_rhead(g: Group, tmp: str) -> None:
    """CRITIC P1-1. `rotate_angle` mirrors an angle as 127 - raw, so a pair
    authored flat under `mirror` renders L CH10 0 / R CH10 127 - and 127 is
    180 degrees. Invisible on a fan or an ellipse, upside down on an arch.
    Which convention is right is a fact about the HANG, so the wizard asks
    the rig and the engine reads the answer as a tag.

    Three claims: the poses the step shows really are the two conventions;
    the verdict table says the right thing for all four answer pairs; and
    the engine's consumption is byte-neutral for 180-symmetric shapes and
    default-off until the tag exists.
    """
    import config as cfg
    import dmx.laser as lz

    # ── the poses ─────────────────────────────────────────────────────
    g.check((r._rhead_bytes("mirror", False), r._rhead_bytes("mirror", True))
            == (0, 127),
            "the MIRROR pose is not the pair the show renders (L 0 / R 127)")
    g.check((r._rhead_bytes("unison", False), r._rhead_bytes("unison", True))
            == (0, 0),
            "the UNISON pose is not the pair the show renders (L 0 / R 0)")
    grp, sel = r._rhead_select()
    g.check(grp == "geo" and abs(sel * 255 - 100) < 1.0,
            "the R-head check is not drawing the bench table's arch: %r"
            % ((grp, round(sel * 255)),))

    # ── the verdict table ─────────────────────────────────────────────
    for mirror_same, unison_same, want in ((True, False, "mirror"),
                                           (False, True, "unison"),
                                           (True, True, ""),
                                           (False, False, ""),
                                           (None, None, "")):
        v = r.rhead_verdict(mirror_same, unison_same)
        g.check(v["convention"] == want,
                "mirror=%r unison=%r -> %r, wanted %r"
                % (mirror_same, unison_same, v["convention"], want))
        g.check(len(v["consequence"]) > 40,
                "the %r verdict does not say what it means for the engine"
                % (want or "inconclusive",))
    g.check("%" not in r.rhead_verdict(False, True)["consequence"].replace(
        "% 127", ""), "the consequence line has an unformatted % in it")

    # ── the engine consumption ────────────────────────────────────────
    L = lz.ZQ03251Laser(name="l", universe=0, addr=450, mirror=False)
    R = lz.ZQ03251Laser(name="r", universe=0, addr=470, mirror=True)

    def pair(a_l, a_r):
        L.rotate_angle(a_l)
        R.rotate_angle(a_r)
        return L.ch[L.ROTATE], R.ch[R.ROTATE]

    old_tags = getattr(cfg, "LASER_PATTERN_TAGS", {})
    try:
        # default: nothing in the tag sheet -> exactly today's behaviour
        cfg.LASER_PATTERN_TAGS = dict(old_tags)
        cfg.LASER_PATTERN_TAGS.pop("r_unit_rotation_convention", None)
        base_mirror, base_unison = pair(0.0, 0.0), pair(0.0, 1.0)
        g.check(base_mirror == (0, 127) and base_unison == (0, 0),
                "the default mirror/unison angle pair changed: %r / %r"
                % (base_mirror, base_unison))
        sweep_before = [pair(a / 32.0, a / 32.0) for a in range(33)]

        # the tag the rig CAN say, and which changes nothing
        cfg.LASER_PATTERN_TAGS = dict(old_tags,
                                      r_unit_rotation_convention="mirror")
        g.check(pair(0.0, 0.0) == base_mirror
                and [pair(a / 32.0, a / 32.0) for a in range(33)]
                == sweep_before,
                "recording the CURRENT convention moved a byte - the tag "
                "must be a no-op when it confirms what shipped")

        # the tag that fixes the hang
        cfg.LASER_PATTERN_TAGS = dict(old_tags,
                                      r_unit_rotation_convention="unison")
        g.check(pair(0.0, 0.0) == (0, 0),
                "the `unison` convention did not bring the mirrored pair's "
                "flat angle to 0: %r" % (pair(0.0, 0.0),))
        g.check(pair(0.0, 1.0) == (0, 0),
                "the `unison` convention broke the unison pair itself: %r"
                % (pair(0.0, 1.0),))
        # ... and it is only ever the wrap: every other angle is untouched
        moved = [(i, pair(i / 32.0, i / 32.0)) for i in range(1, 33)
                 if pair(i / 32.0, i / 32.0) != sweep_before[i]]
        g.check(not moved,
                "the wrap moved angles other than the 0/127 boundary: %r"
                % (moved[:3],))
        # the extent rule cannot tell 0 from 127 either, so nothing the
        # SAFETY code does changes with the tag
        g.check(lz._rotate_dev(0) == lz._rotate_dev(127) == 0.0,
                "CH10 0 and 127 are not the same deviation - the wrap would "
                "not be safety-neutral")
    finally:
        cfg.LASER_PATTERN_TAGS = old_tags


# ══════════════════════════════════════════════════════════════════════
def main() -> int:
    tmp = tempfile.mkdtemp(prefix="recalwiz_")
    watched = [REAL_SESSION, w.CONFIG_PATH, w.BENCH_JSON_PATH]
    before = {p: sha(p) for p in watched if os.path.exists(p)}
    groups = [
        (1, "the --dry-run flow, end to end, on a tempdir session",
         group_1_dry_flow),
        (2, "the ladder's arithmetic and the tags it promises",
         group_2_ladder_math),
        (3, "the writer, on copies of the real config + bench json",
         group_3_writer_on_copies),
        (4, "the merge into the big wizard's session", group_4_merge),
        (5, "isolation: nothing here can reach the real logs/bench",
         group_5_isolation),
        (6, "the step list, the numbering, the control words",
         group_6_steps_and_controls),
        (8, "the R-head orientation check and its engine consequence",
         group_8_rhead),
    ]
    t0 = time.perf_counter()
    ok = True
    try:
        for num, title, fn in groups:
            grp = Group(num, title)
            try:
                fn(grp, tmp)
            except Exception as e:                    # noqa: BLE001
                grp.check(False, "raised: %r" % (e,))
            ok = grp.report() and ok
        grp = Group(7, "the REAL files are byte-identical after the suite")
        for p, b in before.items():
            grp.check(sha(p) == b, "%s CHANGED during the tests" % p)
        ok = grp.report() and ok
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\nwall %.2f s" % (time.perf_counter() - t0))
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
