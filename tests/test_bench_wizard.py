"""
tests/test_bench_wizard.py — the GUIDED BENCH WIZARD (laser_bench_wizard.py).

Plain stdlib script, same doctrine as test_laser_authored.py /
test_show_sim.py: no pytest, no rig, no sockets, no lasers. The wizard's
--dry-run mode stubs the Art-Net sender and the clock and scripts the
answers, so the whole 18-step flow — including persistence, resume, the
diff and the writer — is exercised here exactly as a user would drive it.

  1. PERSISTENCE + RESUME — a session quit in the middle keeps everything
     already measured, and the second run picks up at the first step that
     is not done. This is the wizard's whole reason to exist: laser_test.py
     kept its tags in memory, so quitting threw the hour away.
  2. SKIP / REDO — a skipped step is recorded as skipped and re-runs on
     resume; 'do one step again' clears the old result and re-measures.
  3. THE WRITER — on a COPY of the real config.py and the real
     dmx/laser_bench.json (never the originals), the session's values land
     in the right assignments, the file still imports, the json still
     parses, and every entry that was already there survives.
  4. BACKUP + RESTORE — if the written result does not verify, both files
     are put back byte for byte from the backup, automatically.
  5. WHEEL -> EXTENT CLASS -> JSON — a shape named at the bench becomes a
     verified "patterns" entry carrying the class the user chose, a missing
     class defaults to the SAFE one, and a name that already exists is
     never clobbered.
  6. THE PASTE BLOCKS ARE laser_test's OWN — the wizard does not
     re-implement print_tags; what it writes is what print_tags emits.
  7. CONTROL WORDS + the answer script.

Run:  .venv\\Scripts\\python.exe tests\\test_bench_wizard.py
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
import laser_test                                                # noqa: E402

ROOT = w.ROOT
PY = sys.executable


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
    """Read one module-level constant out of a config file, without
    importing it (the copies live outside the repo)."""
    with io.open(path, "rb") as fh:
        src = fh.read().decode("utf-8")
    for node in ast.parse(src).body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == name):
            found = node
    try:
        return ast.literal_eval(found.value)
    except NameError:
        raise AssertionError("no assignment %r in %s" % (name, path))


def bench_env(tmp: str) -> dict:
    """The environment every wizard subprocess runs under: the bench
    directory is the TEMPDIR, so no route through the wizard — not the
    default session, not a backup, not the dry-run sandbox — can reach the
    user's real logs/bench."""
    env = dict(os.environ)
    env["LASER_BENCH_DIR"] = os.path.join(tmp, "benchdir")
    return env


def run_wizard(tmp: str, session: str = "", answers: str = "",
               extra=(), env=None) -> tuple:
    """Drive the real command line the user runs, in --dry-run."""
    cmd = [PY, os.path.join(ROOT, "laser_bench_wizard.py"), "--dry-run"]
    if session:
        cmd += ["--session", session]
    cmd += ["--out-dir", os.path.join(tmp, "sandbox")]
    if answers:
        cmd += ["--answers", answers]
    cmd += list(extra)
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600,
                       env=bench_env(tmp) if env is None else env)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def write_answers(path: str, lines) -> str:
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def load(path: str) -> dict:
    with io.open(path, encoding="utf-8") as fh:
        return json.load(fh)


def sample_session() -> dict:
    """A finished-looking session: a measured band, a full tag set, one
    named shape per group, and an extent table."""
    s = w.new_session()
    s["ycal"] = {"lo": 80, "hi": 120, "invert": True}
    s["loss"] = {"code": "a", "result": "falls back to SOUND-ACTIVE"}
    s["extent_rows"] = [[0.15, 0.05], [0.65, 0.44], [1.01, 0.61]]
    s["tags"] = {
        "circle_sel": 0.2784, "circle_verified": True,
        "geo:71": "circle bench-verified - rotation-invariant, extent-safe",
        "draw_manual_lo": 3, "draw_manual_hi": 60, "draw_verified": True,
        "yflip_clean": False, "yflip_verified": False,
        "seg16_color": 190, "seg32_color": 236, "seg_verified": True,
        "chop_verified": True, "chop_min_note": "1/16",
        "gate_min_frames": 3, "whip_x_lo": 0.30, "whip_x_hi": 0.70,
        "whiptest_verified": True, "x_travel_max_span_per_beat": 0.6,
        "wheel_geo": {"test_ring": 71, "test_bar": 9},
        "wheel_edge": {"test_cone": 90},
        "wheel_dots": {"test_scatter": 120},
    }
    s["wheel_extent"] = {"geo": {"test_ring": "fanlike", "test_bar": "line"},
                         "edge": {"test_cone": "fanlike"}}
    #                  wheel_dots.test_scatter deliberately UNCLASSIFIED
    return s


def copies(tmp: str) -> tuple:
    """Copies of the REAL config.py and dmx/laser_bench.json. The tests
    never touch the originals."""
    cfg = os.path.join(tmp, "config.py")
    js = os.path.join(tmp, "laser_bench.json")
    shutil.copy2(w.CONFIG_PATH, cfg)
    shutil.copy2(w.BENCH_JSON_PATH, js)
    return cfg, js


def sha(path: str) -> bytes:
    with io.open(path, "rb") as fh:
        return fh.read()


# ══════════════════════════════════════════════════════════════════════
def group_1_resume(g: Group, tmp: str) -> None:
    """Quit at step 3, then resume: nothing measured is lost."""
    ses = os.path.join(tmp, "g1.json")
    ans = write_answers(os.path.join(tmp, "g1a.txt"),
                        [r"\[3/17\] => quit"])
    rc, out = run_wizard(tmp, ses, ans, extra=["--fresh"])
    g.check(rc == 0, "first run exited %d" % rc)
    g.check(os.path.exists(ses), "no session file written")
    s1 = load(ses)
    done = {k: v["status"] for k, v in s1["steps"].items()}
    g.check(done.get("0") == "done", "step 0 (arm) not done: %r" % done.get("0"))
    g.check(done.get("1") == "done", "step 1 (ycal) not done: %r" % done.get("1"))
    g.check(done.get("2") == "done", "step 2 (loss) not done: %r" % done.get("2"))
    g.check("4" not in done, "steps past the quit point were run anyway")
    g.check(s1["ycal"] == {"lo": 76, "hi": 112, "invert": False},
            "ycal band not captured out of laser_test's own output: %r"
            % (s1["ycal"],))
    g.check((s1.get("loss") or {}).get("code") == "h",
            "loss verdict not captured: %r" % (s1.get("loss"),))
    g.check("Saved." in out and "resume" in out,
            "quitting did not print how to resume")

    # ── resume: same session file, no --fresh ─────────────────────────
    rc, out = run_wizard(tmp, ses, ans.replace("g1a", "g1b")
                         if False else write_answers(
                             os.path.join(tmp, "g1b.txt"), ["# resume clean"]))
    g.check(rc == 0, "resume run exited %d" % rc)
    g.check("Found a saved session" in out, "resume did not see the session")
    g.check("Re-applied the safe band" in out,
            "resume did not re-apply the measured Y band to the live config")
    s2 = load(ses)
    g.check(s2["ycal"] == s1["ycal"], "resume lost the ycal band")
    g.check(s2["created"] == s1["created"], "resume started a new session")
    for i in range(0, 17):
        st = (s2["steps"].get(str(i)) or {}).get("status")
        g.check(st in ("done", "skipped"),
                "after resume step %d is %r" % (i, st))
    g.check(s2["tags"].get("wheel_geo") == {"dry_geo_fan": 158},
            "the wheel sweep after the resume did not land in the session")


def group_2_skip_redo(g: Group, tmp: str) -> None:
    ses = os.path.join(tmp, "g2.json")
    ans = write_answers(os.path.join(tmp, "g2a.txt"), [r"\[6/17\] => skip"])
    rc, _out = run_wizard(tmp, ses, ans, extra=["--fresh"])
    g.check(rc == 0, "skip run exited %d" % rc)
    s = load(ses)
    g.check((s["steps"].get("6") or {}).get("status") == "skipped",
            "'skip' did not record step 6 as skipped: %r" % (s["steps"].get("6"),))
    g.check(s["tags"].get("circle_verified") is not True,
            "a skipped circle step still tagged circle_verified")
    g.check((s["steps"].get("7") or {}).get("status") == "done",
            "skip did not carry on to the next step")

    # resume: the skipped step is the first not-done, so it runs
    rc, _out = run_wizard(tmp, ses, write_answers(
        os.path.join(tmp, "g2b.txt"), ["# plain resume"]))
    g.check(rc == 0, "resume-after-skip exited %d" % rc)
    s2 = load(ses)
    g.check((s2["steps"].get("6") or {}).get("status") == "done",
            "the skipped step did not re-run on resume")
    g.check(s2["tags"].get("circle_verified") is True,
            "re-run circle step did not tag circle_verified")

    # 'do one step again' from the menu: clear step 1 and re-measure it
    ts_before = (s2["steps"].get("1") or {}).get("ts")
    time.sleep(1.05)                                  # the stamp is 1 s coarse
    rc, out = run_wizard(tmp, ses, write_answers(
        os.path.join(tmp, "g2c.txt"),
        [r"\[r\]esume => d", r"which step number => 1",
         r"\[2/17\] Enter=move on => redo"]))
    g.check(rc == 0, "redo run exited %d" % rc)
    s3 = load(ses)
    g.check((s3["steps"].get("1") or {}).get("ts") != ts_before,
            "redo did not re-run step 1")
    g.check((s3["steps"].get("1") or {}).get("status") == "done",
            "redone step 1 is not done")
    g.check("already done" in out,
            "a finished step did not offer 'move on / redo'")

    # a control word typed INSIDE a wheel sweep keeps the names already given
    ses2 = os.path.join(tmp, "g2d.json")
    rc, out = run_wizard(tmp, ses2, write_answers(
        os.path.join(tmp, "g2d.txt"),
        [r"^geo CH5= => =158|name kept_shape|quit"]), extra=["--fresh"])
    g.check(rc == 0, "mid-step quit exited %d" % rc)
    s4 = load(ses2)
    g.check(s4["tags"].get("wheel_geo") == {"kept_shape": 158},
            "quitting mid-sweep threw away the named shape: %r"
            % (s4["tags"].get("wheel_geo"),))
    g.check((s4["steps"].get("3") or {}).get("status") == "skipped",
            "mid-step quit did not record the step")


def group_3_writer(g: Group, tmp: str) -> None:
    d = os.path.join(tmp, "w3")
    os.makedirs(d, exist_ok=True)
    cfg, js = copies(d)
    cfg0, js0 = sha(cfg), sha(js)
    ses = sample_session()

    seen = {}
    rep = w.write_results(ses, cfg, js,
                          confirm=lambda diff: seen.setdefault("diff", diff)
                          is not None,
                          backup_root=os.path.join(d, "bk"), echo=lambda *_a: None)
    g.check(rep["written"], "nothing was written: %r" % rep["message"])
    g.check(rep["verified"], "verify failed: %s" % rep["message"])
    g.check(not rep["restored"], "a good write was rolled back")
    g.check("LASER_Y_MIN" in seen.get("diff", ""),
            "the confirm callback was not shown a diff of the change")

    g.check(const(cfg, "LASER_Y_MIN") == 80, "LASER_Y_MIN not written")
    g.check(const(cfg, "LASER_Y_MAX") == 120, "LASER_Y_MAX not written")
    g.check(const(cfg, "LASER_Y_INVERT") is True, "LASER_Y_INVERT not written")
    tags = const(cfg, "LASER_PATTERN_TAGS")
    g.check(tags == ses["tags"],
            "LASER_PATTERN_TAGS is not the session's dict")
    g.check(const(cfg, "LASER_EXTENT_RULE") == [(0.15, 0.05), (0.65, 0.44),
                                                (1.01, 0.61)],
            "LASER_EXTENT_RULE not written: %r"
            % (const(cfg, "LASER_EXTENT_RULE"),))
    unlock = const(cfg, "LASER_BENCH_VERIFIED")
    g.check(unlock.get("patterns", {}).get("cone") is True,
            "circle_verified did not unlock the cone pattern")
    g.check(unlock.get("colors", {}) == {"seg16": True, "seg32": True},
            "seg_verified did not unlock both gradient colours")
    g.check("yflip_cut" not in unlock.get("capabilities", {}),
            "a FAILED yflip measurement unlocked the yflip cut anyway")
    g.check(unlock.get("capabilities", {}).get("pattern_chop") is True,
            "chop_verified did not unlock pattern chops")

    # the trailing comments on the Y band were rewritten, not left lying
    text = sha(cfg).decode("utf-8")
    g.check("CONSERVATIVE GUESS, bench-calibrate" not in text,
            "the 'this is a guess' comment survived a real measurement")
    g.check("BENCH-MEASURED" in text, "no measured-on stamp in config.py")
    g.check(text.count("\r\n") > 1000 and "\n\n" not in text.replace(
        "\r\n", "\n").replace("\n\n", "\x00\n"), "config.py line endings changed")

    # the json: the new shapes are there, everything that was there survives
    data = load(js)
    pats = data["patterns"]
    for name, grp, byte, klass in (("test_ring", "geo", 71, "fanlike"),
                                   ("test_bar", "geo", 9, "line"),
                                   ("test_cone", "edge", 90, "fanlike"),
                                   # never classified in the session: the
                                   # writer must fall back to the SAFE class
                                   ("test_scatter", "dots", 120, "tall")):
        ent = pats.get(name)
        if not g.check(isinstance(ent, dict), "json is missing %r" % name):
            continue
        g.check(ent.get("group") == grp, "%s group %r" % (name, ent.get("group")))
        g.check(ent.get("sel_byte") == byte, "%s byte %r" % (name, ent.get("sel_byte")))
        g.check(ent.get("extent_class") == klass,
                "%s extent_class %r (wanted %s)" % (name, ent.get("extent_class"),
                                                    klass))
        g.check(ent.get("verified") is True, "%s not verified" % name)
        g.check("bench" in str(ent.get("reason", "")),
                "%s has no bench reason" % name)
    old = json.loads(js0.decode("utf-8"))
    for name, ent in old["patterns"].items():
        g.check(pats.get(name) == ent, "existing pattern %r was clobbered" % name)
    g.check(data["colors"] == old["colors"], "colors section was touched")
    g.check(data["capabilities"] == old["capabilities"],
            "capabilities section was touched")
    g.check(data.get("_doc") == old.get("_doc"), "the _doc block was lost")

    # the backup really holds the untouched originals
    bk = rep["backup"]
    g.check(sha(os.path.join(bk, "config.py")) == cfg0,
            "the config backup is not the original")
    g.check(sha(os.path.join(bk, "laser_bench.json")) == js0,
            "the json backup is not the original")

    # nothing to write is not an error
    rep2 = w.write_results(w.new_session(), cfg, js, confirm=lambda _d: True,
                           backup_root=os.path.join(d, "bk"),
                           echo=lambda *_a: None)
    g.check(not rep2["written"] and "nothing to write" in rep2["message"],
            "an empty session still wrote: %r" % rep2["message"])

    # declining the diff writes nothing at all
    d2 = os.path.join(tmp, "w3b")
    os.makedirs(d2, exist_ok=True)
    cfg2, js2 = copies(d2)
    before = (sha(cfg2), sha(js2))
    rep3 = w.write_results(sample_session(), cfg2, js2,
                           confirm=lambda _d: False,
                           backup_root=os.path.join(d2, "bk"),
                           echo=lambda *_a: None)
    g.check(not rep3["written"], "a declined diff was written anyway")
    g.check((sha(cfg2), sha(js2)) == before,
            "a declined diff still changed the files")


def group_4_restore(g: Group, tmp: str) -> None:
    d = os.path.join(tmp, "w4")
    os.makedirs(d, exist_ok=True)
    cfg, js = copies(d)
    before = (sha(cfg), sha(js))
    rep = w.write_results(sample_session(), cfg, js, confirm=lambda _d: True,
                          verifier=lambda _c, _j: (False, "forced failure"),
                          backup_root=os.path.join(d, "bk"),
                          echo=lambda *_a: None)
    g.check(rep["restored"], "a failed verify did not restore")
    g.check(not rep["written"], "a rolled-back write still reports written")
    g.check("forced failure" in rep["message"], "the reason was not kept")
    g.check((sha(cfg), sha(js)) == before,
            "the files were NOT restored byte for byte after a failed verify")

    # and the real verifier does catch a genuinely broken file
    broken = os.path.join(d, "broken_config.py")
    with io.open(broken, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("LASER_Y_MIN = (((\n")
    ok, msg = w.default_verifier(broken, js)
    g.check(not ok, "the verifier passed a config that cannot parse")
    g.check("config" in msg.lower(), "unhelpful verifier message: %r" % msg)
    badjson = os.path.join(d, "broken.json")
    with io.open(badjson, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("{not json")
    ok, _msg = w.default_verifier(cfg, badjson)
    g.check(not ok, "the verifier passed a json that cannot parse")


def group_5_wheel_to_json(g: Group, tmp: str) -> None:
    ses = sample_session()
    ents = {name: (ent, grp) for name, ent, grp in w.wheel_entries(ses)}
    g.check(len(ents) == 4, "wheel_entries produced %d entries" % len(ents))
    g.check(ents["test_bar"][0]["extent_class"] == "line",
            "the class the user chose was not carried through")
    g.check(ents["test_scatter"][0]["extent_class"] == w.EXTENT_DEFAULT
            == "tall",
            "an unclassified shape did not default to the SAFE class "
            "(P0-2: the safe answer is `tall`, not `fanlike` - a closed "
            "shape hangs below its centre at angle 0 and a fan does not)")
    g.check(all(e[0]["verified"] is True for e in ents.values()),
            "a bench-named shape was not marked verified")

    # a name that already exists is reported, never overwritten
    d = os.path.join(tmp, "w5")
    os.makedirs(d, exist_ok=True)
    _cfg, js = copies(d)
    clash = w.new_session()
    clash["tags"] = {"wheel_geo": {"line": 7, "brand_new": 200}}
    clash["wheel_extent"] = {"geo": {"line": "dot", "brand_new": "dot"}}
    old_text, new_text, notes = w.new_bench_json_text(js, clash)
    data = json.loads(new_text)
    g.check(data["patterns"]["line"]["extent_class"] == "line",
            "an existing entry was overwritten by a same-named bench shape")
    g.check(data["patterns"]["brand_new"]["sel_byte"] == 200,
            "the genuinely new shape was not added")
    g.check(any("already exists" in n for n in notes),
            "the collision was not reported to the user")
    # everything except the inserted lines is byte-identical: the writer
    # must not reflow a hand-formatted data file it is only adding to.
    import difflib
    ops = [op for op in difflib.SequenceMatcher(
        None, old_text.split("\n"), new_text.split("\n")).get_opcodes()
        if op[0] != "equal"]
    g.check(all(op[0] == "insert" for op in ops),
            "the insert changed or deleted existing lines: %r" % (ops,))
    g.check(sum(op[4] - op[3] for op in ops) == 2,
            "expected exactly 2 inserted lines, got %r" % (ops,))


def group_6_paste_blocks(g: Group, tmp: str) -> None:
    tags = sample_session()["tags"]
    rows = [(0.15, 0.05), (0.65, 0.44)]
    blocks = w.paste_blocks(tags, rows)
    g.check(ast.literal_eval(blocks["LASER_PATTERN_TAGS"]) == tags,
            "the tags block does not round-trip to the session's tags")
    g.check(ast.literal_eval(blocks["LASER_EXTENT_RULE"]) == rows,
            "the extent block does not round-trip")
    # ... and it IS print_tags' own output, not a re-implementation
    from types import SimpleNamespace
    printed = w.capture_quiet(laser_test.LaserBench.print_tags,
                              SimpleNamespace(tags=dict(tags),
                                              extent_rows=list(rows)))
    for line in blocks["LASER_PATTERN_TAGS"].split("\n")[1:-1]:
        g.check(line in printed,
                "wizard emitted a tag line print_tags never printed: %r" % line)
    g.check(ast.literal_eval(blocks["LASER_BENCH_VERIFIED"])
            == ast.literal_eval(printed.split("LASER_BENCH_VERIFIED = ")[1]
                                .split("\n")[0]),
            "the unlock dict is not print_tags' own")

    # the AST replacement is value-only and newline-preserving
    src = ("# lead\r\nA = 1   # keep me\r\nB = {\r\n    'x': 1,\r\n}"
           "   # tail\r\nA = 2   # the last one wins\r\n").encode("utf-8")
    out = w.replace_assignment_value(src, "A", "9").decode("utf-8")
    g.check("A = 1   # keep me" in out, "the FIRST A was rewritten")
    g.check("A = 9   # the last one wins" in out,
            "the last assignment was not the one replaced: %r" % out)
    g.check(out.count("\r\n") == 6, "CRLF endings were not preserved")
    out2 = w.replace_assignment_value(src, "A", "9", "measured").decode("utf-8")
    g.check("A = 9  # measured" in out2, "trailing comment not rewritten")
    out3 = w.replace_assignment_value(src, "B", "{}").decode("utf-8")
    g.check("B = {}   # tail" in out3,
            "replacing a multi-line dict lost its trailing comment: %r" % out3)
    try:
        w.replace_assignment_value(src, "NOPE", "1")
        g.check(False, "a missing name did not raise")
    except KeyError:
        g.check(True, "")

    # unicode before the value: byte vs character offsets
    uni = "X = 1\nY = 2  # em — dash\nZ = 3\n".encode("utf-8")
    got = w.replace_assignment_value(uni, "Z", "99").decode("utf-8")
    g.check(got.endswith("Z = 99\n") and "em — dash" in got,
            "non-ASCII earlier in the file broke the offsets: %r" % got)


def group_7_controls(g: Group, tmp: str) -> None:
    ans = w.Answers(write_answers(os.path.join(tmp, "g7.txt"),
                                  [r"colou?r => red|blue", "plain one"]))
    g.check(ans.next("pick a color", "x") == "red", "rule did not fire")
    g.check(ans.next("pick a colour", "x") == "blue", "rule did not cycle")
    g.check(ans.next("something else", "x") == "plain one", "FIFO not used")
    g.check(ans.next("Type ARM to enable", "x") == "ARM",
            "the built-in script did not answer the arm prompt")
    g.check(ans.next("totally unmatched", "safe") == "safe",
            "an unmatched prompt did not fall back to the safe default")

    wiz = w.Wizard(dry_run=True, session_path=os.path.join(tmp, "g7.json"),
                   out_dir=os.path.join(tmp, "g7out"), fresh=True)
    for word, verb in (("skip", "skip"), ("redo", "redo"), ("back", "back"),
                       ("quit", "quit"), ("QUIT", "quit"), ("exit", "quit")):
        wiz.answers = w.Answers(write_answers(
            os.path.join(tmp, "g7w.txt"), [r".* => " + word]))
        try:
            w.capture_quiet(wiz.ask, "anything", "")
            g.check(False, "%r was not treated as a control word" % word)
        except w._Control as c:
            g.check(c.verb == verb, "%r mapped to %r" % (word, c.verb))
    # a normal answer is passed straight through
    wiz.answers = w.Answers(write_answers(os.path.join(tmp, "g7w.txt"),
                                          [r".* => mark"]))
    g.check(w.capture_quiet(lambda: None) == "", "")
    out = io.StringIO()
    old, sys.stdout = sys.stdout, out
    try:
        got = wiz.ask("do a thing", "")
    finally:
        sys.stdout = old
    g.check(got == "mark", "a normal answer did not pass through: %r" % got)

    # every step has an explanation a non-programmer can read first
    steps = w.build_steps()
    g.check(len(steps) == 18, "expected 18 steps, got %d" % len(steps))
    for i, st in enumerate(steps):
        g.check(len(st.why) > 120, "step %d (%s) has no real explanation"
                % (i, st.key))
        g.check("WHAT" in st.why or "SAME" in st.why,
                "step %d (%s) never says what it does" % (i, st.key))
    keys = [s.key for s in steps]
    g.check(keys[:3] == ["safety", "ycal", "loss"],
            "safety first, then the band, then loss: got %r" % keys[:3])
    g.check(keys[-3:] == ["write", "verify", "regen"],
            "the tail order is wrong: %r" % keys[-3:])
    g.check(steps[14].optional and steps[17].optional,
            "extent and regen must be flagged optional")
    g.check(not steps[1].optional, "ycal must not be optional")


def group_8_isolation(g: Group, tmp: str) -> None:
    """THE REAL SESSION IS NOT SCRATCH SPACE.

    logs/bench/session.json is the user's measured hour. Before this group
    existed, `laser_bench_wizard.BENCH_DIR` was a module constant, so a
    bare `--dry-run` RESUMED the real session and SAVED over it: a
    rehearsal wrote itself into the measurement record. The session
    directory is now one function (`bench_dir`), fed by --session-dir or
    $LASER_BENCH_DIR, and a dry run keeps its session in the sandbox.
    """
    real = w.session_path_for(os.path.join(ROOT, "logs", "bench"))
    before = sha(real) if os.path.exists(real) else None

    # (a) the directory is data, not a constant
    d = os.path.join(tmp, "elsewhere")
    g.check(w.bench_dir(d) == d, "--session-dir was ignored: %r"
            % w.bench_dir(d))
    g.check(w.session_path_for(d) == os.path.join(d, "session.json"),
            "the session does not live in the bench directory")
    g.check(os.path.abspath(w.session_path_for(d, dry_run=True))
            != os.path.abspath(w.session_path_for(d)),
            "a DRY RUN and a real run share one session file")

    env = dict(os.environ)
    env["LASER_BENCH_DIR"] = d
    r = subprocess.run(
        [PY, "-c", "import laser_bench_wizard as w; print(w.BENCH_DIR)"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=300, env=env)
    g.check(r.stdout.strip() == d,
            "$LASER_BENCH_DIR did not move the bench directory: %r"
            % r.stdout.strip())

    # (b) a bare --dry-run — no --session, the way a user types it — must
    #     not name the real session file at all.
    tmp2 = os.path.join(tmp, "bare")
    os.makedirs(tmp2, exist_ok=True)
    rc, out = run_wizard(tmp2, answers=write_answers(
        os.path.join(tmp2, "a.txt"), [r"\[4/17\] => quit"]),
        extra=["--fresh"])
    g.check(rc == 0, "the bare dry run exited %d" % rc)
    g.check(os.path.abspath(real).replace("\\", "/").lower()
            not in out.replace("\\", "/").lower(),
            "a bare --dry-run still names the real session file")
    sandbox_ses = os.path.join(tmp2, "sandbox", "session.json")
    g.check(os.path.exists(sandbox_ses),
            "a bare --dry-run wrote no session inside its own sandbox")
    g.check(not os.path.exists(os.path.join(tmp2, "benchdir", "session.json")),
            "a dry run wrote a session into the BENCH dir, not the sandbox")

    # (c) the rehearsal starts from an EMPTY sheet: the live config's
    #     measurements are the room's, and a dry run that inherits them
    #     writes measurements it never made into its session file.
    s = load(sandbox_ses)
    live = dict(getattr(__import__("config"), "LASER_PATTERN_TAGS", {}) or {})
    leaked = [k for k in ("wheel_geo", "wheel_edge", "wheel_dots")
              if k in live and s["tags"].get(k) == live[k]]
    g.check(not leaked,
            "the dry run inherited the live config's %s" % (leaked,))
    g.check("EMPTY tag sheet" in out,
            "the dry run did not say it was starting from a blank sheet")
    rc, out2 = run_wizard(tmp2, answers=write_answers(
        os.path.join(tmp2, "b.txt"), [r"\[2/17\] => quit"]),
        extra=["--fresh", "--seed-config"])
    g.check(rc == 0 and "EMPTY tag sheet" not in out2,
            "--seed-config did not opt back in to the live config's tags")

    # (d) and after all of that the real file is byte for byte what it was
    if before is None:
        g.check(True, "")
    else:
        g.check(sha(real) == before,
                "THE REAL logs/bench/session.json CHANGED during the suite")


# ══════════════════════════════════════════════════════════════════════
def main() -> int:
    tmp = tempfile.mkdtemp(prefix="benchwiz_")
    # The isolation proof, taken across the WHOLE suite: the user's real
    # measurement record and the two files the writer edits are read once
    # here and compared once at the end. Any group that reaches the real
    # logs/bench (or the real config.py / dmx/laser_bench.json) fails here,
    # whatever else it asserted.
    guarded = [os.path.join(ROOT, "logs", "bench", "session.json"),
               w.CONFIG_PATH, w.BENCH_JSON_PATH]
    before = {p: sha(p) for p in guarded if os.path.exists(p)}
    groups = [
        (1, "persistence + resume after a mid-session quit", group_1_resume),
        (2, "skip / redo / mid-step control words", group_2_skip_redo),
        (3, "the writer, on copies of the real config + bench json",
         group_3_writer),
        (4, "backup and automatic restore on a failed verify",
         group_4_restore),
        (5, "wheel -> extent class -> json entry", group_5_wheel_to_json),
        (6, "the paste blocks are laser_test's own", group_6_paste_blocks),
        (7, "control words, the answer script, the step list",
         group_7_controls),
        (8, "isolation: the real session is never read or written",
         group_8_isolation),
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
        proof = Group(9, "the real files are byte for byte what they were")
        for p in guarded:
            now = sha(p) if os.path.exists(p) else None
            proof.check(now == before.get(p),
                        "%s CHANGED during the suite" % p)
        ok = proof.report() and ok
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\nwall %.2f s" % (time.perf_counter() - t0))
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
