r"""
laser_bench_wizard.py — THE GUIDED LASER BENCH SESSION.

One file. You run it with the lasers on, it walks you through every
calibration in the right order, explains WHY each one matters before you do
it, saves after every single step, and then writes the answers into
config.py and dmx/laser_bench.json FOR you (after showing you the diff).

    .venv\Scripts\python.exe laser_bench_wizard.py

That is the whole command. Nothing else to remember.

WHAT THIS IS FOR
    The two ZQ03251 lasers are clones. The manual is wrong in places and
    silent in others, so the show currently runs on GUESSES: which end of
    the vertical channel is up, how far a rotated pattern hangs below its
    centre, what the pattern wheel actually contains, whether the fixture
    keeps firing when the software stops. Until somebody stands in the room
    and LOOKS, the engine refuses to use the bytes it cannot vouch for —
    which is why parts of the Overthinker show are authored around
    substitutes instead of the real thing.

    This wizard is that hour of looking, turned into a checklist.

WHAT IT FIXES ABOUT THE OLD TOOL
    laser_test.py does all the real measuring, and this wizard calls its
    methods — it does not re-implement a single measurement. What it adds:
      * every result is written to logs/bench/session.json the moment it
        happens, so quitting (or a crash, or Ctrl-C) never loses your work;
      * you can stop and resume, redo one step, or skip one;
      * it asks the extent class of every shape you name AT THE MOMENT you
        name it, so there is no hand-classification left over at the end;
      * it edits config.py and dmx/laser_bench.json itself, with a backup
        and a diff you approve first, instead of leaving you three paste
        blocks and two files to hand-merge.

EVERY PROMPT accepts these four words, anywhere:
    skip    give up on this step, mark it skipped, move to the next
    redo    run this step again from the top
    back    go back to the previous step
    quit    save everything and exit (it prints how to resume)
Plus whatever that particular step offers (+4, -8, =71, mark, done, y, n).

SAFETY — unchanged from laser_test.py, because it is the same code:
    * the tool starts DARK and streams all-zero frames; nothing emits until
      you type ARM at the safety prompt;
    * the lasers are darkened between every step and on any error or Ctrl-C;
    * the CH14 safe band is only opened inside 'ycal' and 'extent', the two
      steps whose whole job is to measure it, and both re-lock afterwards;
    * close soundserver.py and QLC+ first — only ONE Art-Net source may
      drive the adapter or your CH1=0 frames can lose a race.

TESTING WITHOUT LASERS
    .venv\Scripts\python.exe laser_bench_wizard.py --dry-run
    No hardware, no packets: the Art-Net sender is stubbed, the clock is
    faked, the answers come from a script, and the config/json writes land
    on sandbox COPIES under logs/bench/dryrun/. The real files are never
    touched in a dry run.

Options:
    --dry-run              no hardware; scripted answers; sandbox writes
    --answers <file>       answer script (see --help-answers)
    --session <file>       session state file (default <bench dir>/session.json;
                           a dry run defaults to <sandbox>/session.json)
    --session-dir <dir>    the bench directory itself: session.json, the
                           backups and the dry-run sandbox all live under it.
                           Env var LASER_BENCH_DIR does the same thing, so a
                           test (or a second room) can run the whole wizard
                           without ever naming the real logs/bench.
    --out-dir <dir>        dry-run sandbox directory
    --config <file>        config.py to write (tests only)
    --bench-json <file>    dmx/laser_bench.json to write (tests only)
    --seed-config          dry run only: start from the live config's
                           LASER_PATTERN_TAGS instead of an empty sheet
    --fresh                ignore any saved session and start over

ISOLATION — the real session is the user's hour of work
    logs/bench/session.json is a MEASUREMENT RECORD, not scratch space. A
    dry run must never read it (a rehearsal that resumes the real session
    reports steps the rehearsal never ran) and must never write it. So:
      * --dry-run puts its session in the sandbox (<out-dir>/session.json)
        and starts from an EMPTY tag sheet — the live config's measured
        tags are the room's, not the rehearsal's (--seed-config opts in);
      * LASER_BENCH_DIR / --session-dir move the whole bench directory, so
        tests point it at a tempdir and the real file is untouchable.
"""
from __future__ import annotations

import ast
import datetime
import difflib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import laser_test                                             # noqa: E402
from laser_test import LaserBench                             # noqa: E402

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CONFIG_PATH = os.path.join(ROOT, "config.py")
BENCH_JSON_PATH = os.path.join(ROOT, "dmx", "laser_bench.json")


def bench_dir(override: str = "") -> str:
    """The bench directory: --session-dir, else $LASER_BENCH_DIR, else
    logs/bench. Everything the wizard persists (the session, the backups,
    the dry-run sandbox) hangs off this ONE function, so a test that sets
    the env var cannot reach the real logs/bench by any route."""
    d = (override or os.environ.get("LASER_BENCH_DIR", "") or "").strip()
    if not d:
        return os.path.join(ROOT, "logs", "bench")
    return d if os.path.isabs(d) else os.path.join(ROOT, d)


def session_path_for(bdir: str = "", dry_run: bool = False,
                     out_dir: str = "") -> str:
    """Where the session lives. A DRY RUN never names the real one."""
    bdir = bdir or bench_dir()
    if dry_run:
        return os.path.join(out_dir or os.path.join(bdir, "dryrun"),
                            "session.json")
    return os.path.join(bdir, "session.json")


BENCH_DIR = bench_dir()
SESSION_PATH = os.path.join(BENCH_DIR, "session.json")
DRYRUN_DIR = os.path.join(BENCH_DIR, "dryrun")
SHOW_JSON = os.path.join(ROOT, "docs", "shows", "inzo_overthinker.timecode.json")
BUILD_SCRIPT = os.path.join(ROOT, "docs", "shows", "_build_inzo_overthinker.py")

SESSION_VERSION = 1
_RULE = "-" * 70

# P0-2 (gate 7): the old rubric put FANS and CIRCLES under one word,
# `fanlike`, and promised the user that word meant "the show assumes the
# shape hangs below its centre and shrinks it near the floor". The engine
# kept that promise only for a ROTATED pattern - a beam fan really is flat
# at angle 0, and the rule was written for the fan - so sixty-odd closed
# shapes got classified on a promise the code did not keep. The word is now
# SPLIT: `fanlike` is the flat beam fans and nothing else, `tall` is
# everything with height at angle 0, and `tall` is the DEFAULT, because it
# is the answer that cannot put light lower than the user meant.
EXTENT_CLASSES = ("fanlike", "tall", "line", "dot")
EXTENT_DEFAULT = "tall"                 # the safe answer, in every prompt
EXTENT_RUBRIC = (
    "  fanlike  a beam FAN: a flat, horizontal SPREAD OF BEAMS and nothing\n"
    "           else. It has no height of its own when it is not tilted.\n"
    "  tall     a CLOSED or 2-D shape - circles, ellipses, polygons, stars,\n"
    "           hearts, frames, arches, crosses, fields of dots: anything\n"
    "           about as TALL as it is wide. This is the SAFE answer: it\n"
    "           makes the show assume the shape hangs below where it is\n"
    "           aimed and shrink it near the floor.\n"
    "  line     ONE thin line, or a single horizontal row.\n"
    "  dot      a row of separate points, no connecting lines.\n"
    "  If you are not sure, answer tall. Calling a circle a 'fan' or a\n"
    "  'line' is the one guess that can put light lower than you meant."
)


# ══════════════════════════════════════════════════════════════════════
# Control flow: the four words every prompt understands
# ══════════════════════════════════════════════════════════════════════
class _Control(Exception):
    """skip / redo / back / quit, raised out of whatever prompt saw it."""

    def __init__(self, verb: str) -> None:
        super().__init__(verb)
        self.verb = verb


_CONTROL_WORDS = {"skip": "skip", "redo": "redo", "back": "back",
                  "quit": "quit", "exit": "quit"}


# ══════════════════════════════════════════════════════════════════════
# Dry-run plumbing: a dead Art-Net link, a fake clock, scripted answers
# ══════════════════════════════════════════════════════════════════════
class _NullLink:
    """Stands in for dmx.artnet.ArtNetLink: counts, sends nothing."""

    def __init__(self, *_a, **_k) -> None:
        self.packets = 0

    def send(self, universe, data) -> None:          # noqa: D401
        self.packets += 1

    def close(self) -> None:
        pass


class _FastClock:
    """Stands in for laser_test's `time`: sleeps advance a fake clock so a
    whole bench session (which really takes ~20 minutes of waiting) runs in
    a fraction of a second. Only ever installed by --dry-run."""

    def __init__(self) -> None:
        self._t = 10000.0

    def sleep(self, s) -> None:
        try:
            self._t += max(0.0, float(s))
        except (TypeError, ValueError):
            pass

    def perf_counter(self) -> float:
        self._t += 1e-4                              # always monotonic
        return self._t

    def time(self) -> float:
        return self._t


# Built-in dry-run answers: (regex on the prompt, answers to cycle through).
# First match wins, so put the specific ones first.
_SCRIPT = [
    (r"Type ARM", ["ARM"]),
    (r"type YES", ["YES"]),
    (r"type GO", ["GO"]),
    (r"\[u\]p / \[d\]own", ["d", "u"]),
    (r"^ycal \(CH14", ["=112", "hi", "=76", "lo", "done"]),
    (r"What did it do", ["h"]),
    (r"^group \[geo", ["geo"]),
    (r"^geo CH5=", ["=158", "name dry_geo_fan", "done"]),
    (r"^edge CH5=", ["=51", "name dry_edge_fan", "done"]),
    (r"^dots CH5=", ["=51", "name dry_dot_field", "done"]),
    (r"^circle \(CH5", ["=71", "mark"]),
    (r"^extent \(CH14", ["=82", "mark"]),
    (r"Enter for the next case", [""]),
    (r"lowest byte that visibly draws", ["2"]),
    (r"highest manual-draw byte", ["63"]),
    (r"byte that gave ~16", ["186"]),
    (r"byte that gave ~32", ["232"]),
    (r"Fastest rate that stayed clean", ["1/8"]),
    (r"extent class for", ["fanlike"]),
    (r"Regenerate the Overthinker", ["n"]),
    (r"\[r\]esume", ["r"]),
    (r"Write these changes", ["y"]),
    (r"\[y/n", ["y"]),
    (r"Enter=run", [""]),
]


class Answers:
    """Scripted answers for --dry-run.

    An answer file may hold two kinds of line:
        <regex> => <answer>     a rule; matched against the prompt, cycled
        <answer>                a plain answer, taken in order (FIFO)
    Rules are tried first (file order), then the FIFO, then the built-in
    table above, then the prompt's own safe default.
    """

    def __init__(self, path: str = "") -> None:
        self.rules: list = []
        self.queue: list = []
        if path:
            with io.open(path, encoding="utf-8") as fh:
                for raw in fh:
                    line = raw.rstrip("\r\n")
                    if not line.strip() or line.lstrip().startswith("#"):
                        continue
                    if "=>" in line:
                        pat, _, ans = line.partition("=>")
                        self.rules.append([re.compile(pat.strip()),
                                           [a for a in ans.split("|")], 0])
                    else:
                        self.queue.append(line)
        self._builtin = [[re.compile(p), list(a), 0] for p, a in _SCRIPT]

    @staticmethod
    def _take(rule) -> str:
        rx, answers, idx = rule
        rule[2] = idx + 1
        return answers[idx % len(answers)].strip()

    def next(self, prompt: str, default: str) -> str:
        for rule in self.rules:
            if rule[0].search(prompt):
                return self._take(rule)
        if self.queue:
            return self.queue.pop(0)
        for rule in self._builtin:
            if rule[0].search(prompt):
                return self._take(rule)
        return default


class _Tee:
    """Prints to the real console AND keeps a copy, so the wizard can read
    the numbers laser_test.py prints (the ycal band, the loss verdict)
    without re-implementing either measurement."""

    def __init__(self, real) -> None:
        self.real = real
        self.buf = io.StringIO()

    def write(self, s):
        self.real.write(s)
        self.buf.write(s)
        return len(s)

    def flush(self) -> None:
        try:
            self.real.flush()
        except Exception:                            # noqa: BLE001
            pass

    def isatty(self) -> bool:
        return bool(getattr(self.real, "isatty", lambda: False)())

    def text(self) -> str:
        return self.buf.getvalue()


def capture(fn, *args, **kw) -> str:
    """Run fn with stdout teed to a buffer; return what it printed."""
    tee = _Tee(sys.stdout)
    old = sys.stdout
    sys.stdout = tee
    try:
        fn(*args, **kw)
    finally:
        sys.stdout = old
    return tee.text()


# ══════════════════════════════════════════════════════════════════════
# Session state — written after EVERY step, so nothing is ever lost
# ══════════════════════════════════════════════════════════════════════
def _now_iso() -> str:
    return datetime.datetime.now().replace(microsecond=0).isoformat(" ")


def new_session() -> dict:
    return {
        "version": SESSION_VERSION,
        "created": _now_iso(),
        "updated": _now_iso(),
        "tags": {},
        "extent_rows": None,
        "ycal": None,
        "loss": None,
        "wheel_extent": {},
        "steps": {},
    }


def load_session(path: str) -> dict:
    try:
        with io.open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("version") != SESSION_VERSION:
        return {}
    base = new_session()
    base.update(data)
    for key, empty in (("tags", {}), ("wheel_extent", {}), ("steps", {})):
        if not isinstance(base.get(key), dict):
            base[key] = dict(empty)
    return base


def save_session(path: str, session: dict) -> None:
    session["updated"] = _now_iso()
    d = os.path.dirname(os.path.abspath(path))
    if d:
        os.makedirs(d, exist_ok=True)
    tmp = path + ".tmp"
    with io.open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(session, fh, indent=1, ensure_ascii=False, sort_keys=False)
    os.replace(tmp, path)


def step_status(session: dict, idx: int) -> dict:
    return (session.get("steps") or {}).get(str(idx)) or {}


def set_step(session: dict, idx: int, key: str, status: str,
             note: str = "") -> None:
    session.setdefault("steps", {})[str(idx)] = {
        "key": key, "status": status, "note": note, "ts": _now_iso()}


# ══════════════════════════════════════════════════════════════════════
# The paste blocks — generated by laser_test.print_tags itself
# ══════════════════════════════════════════════════════════════════════
def paste_blocks(tags: dict, extent_rows=None) -> dict:
    """{name: source text} for LASER_PATTERN_TAGS / LASER_EXTENT_RULE /
    LASER_BENCH_VERIFIED, taken verbatim out of laser_test's own
    print_tags() so the wizard cannot drift from the tool's format."""
    from types import SimpleNamespace
    stub = SimpleNamespace(tags=dict(tags or {}),
                           extent_rows=list(extent_rows) if extent_rows
                           else None)
    text = capture_quiet(LaserBench.print_tags, stub)
    out: dict = {}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        for name, closer in (("LASER_PATTERN_TAGS", "}"),
                             ("LASER_EXTENT_RULE", "]")):
            if line.startswith(name + " = ") and line.rstrip().endswith(
                    "{" if closer == "}" else "["):
                body = [line.split("=", 1)[1].strip()]
                i += 1
                while i < len(lines):
                    body.append(lines[i])
                    if lines[i].rstrip() == closer:
                        break
                    i += 1
                out[name] = "\n".join(body)
                break
        else:
            if line.startswith("LASER_BENCH_VERIFIED = "):
                out["LASER_BENCH_VERIFIED"] = line.split("=", 1)[1].strip()
        i += 1
    for name, src in list(out.items()):
        try:
            ast.literal_eval(src)
        except (SyntaxError, ValueError):             # never write junk
            out.pop(name)
    return out


def capture_quiet(fn, *args, **kw) -> str:
    """capture() without echoing to the console."""
    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        fn(*args, **kw)
    finally:
        sys.stdout = old
    return buf.getvalue()


def stamp_source(src: str, note: str) -> str:
    """Put a dated 'this was measured' comment inside the literal, so a
    re-run replaces it instead of stacking another comment above it."""
    if src.startswith("{") and not src.startswith("{}"):
        return "{  # %s\n%s" % (note, src[1:].lstrip("\n"))
    if src.startswith("[") and not src.startswith("[]"):
        return "[  # %s\n%s" % (note, src[1:].lstrip("\n"))
    return src


# ══════════════════════════════════════════════════════════════════════
# The config.py writer — AST-exact, value-only, comment-preserving
# ══════════════════════════════════════════════════════════════════════
def _line_starts(src: bytes) -> list:
    starts = [0]
    for m in re.finditer(rb"\r\n|\r|\n", src):
        starts.append(m.end())
    return starts


def _dominant_newline(src: bytes) -> str:
    return "\r\n" if src.count(b"\r\n") >= src.count(b"\n") - src.count(
        b"\r\n") else "\n"


def replace_assignment_value(src: bytes, name: str, new_text: str,
                             trailing_comment=None) -> bytes:
    """Replace the VALUE of the last top-level `name = ...` assignment.

    AST-exact: only the value expression's span is touched, so the trailing
    `# comment` on a one-liner and every comment around the block survive.
    Pass trailing_comment to ALSO rewrite the rest of that one line — used
    only for the three Y-band constants, whose shipped comments say
    "CONSERVATIVE GUESS, bench-calibrate" and would be a lie afterwards.
    Raises KeyError if the name is not assigned at module level.
    """
    tree = ast.parse(src.decode("utf-8"))
    target = None
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == name):
            target = node                            # LAST one wins, as Python does
    if target is None:
        raise KeyError(name)
    val = target.value
    starts = _line_starts(src)
    a = starts[val.lineno - 1] + val.col_offset      # col_offset is UTF-8 bytes
    z = starts[val.end_lineno - 1] + val.end_col_offset
    nl = _dominant_newline(src)
    payload = new_text.replace("\r\n", "\n").replace("\n", nl)
    if trailing_comment is not None and val.lineno == val.end_lineno:
        m = re.compile(rb"\r\n|\r|\n").search(src, z)
        z = m.start() if m else len(src)
        payload += "  # " + trailing_comment
    return src[:a] + payload.encode("utf-8") + src[z:]


def _unlock_source(src: str) -> str:
    """print_tags emits LASER_BENCH_VERIFIED as one repr() line; config.py
    is a 79-column file, so lay it out a section per line."""
    try:
        d = ast.literal_eval(src)
    except (SyntaxError, ValueError):
        return src
    if not isinstance(d, dict) or not d:
        return "{}"
    lines = ["{"]
    for section in sorted(d):
        sub = d[section]
        if not isinstance(sub, dict):
            lines.append("    %r: %r," % (section, sub))
            continue
        head = "    %r: {" % section
        pad = " " * len(head)
        cur, first = head, True
        for key in sorted(sub):
            piece = "%r: %r, " % (key, sub[key])
            if not first and len(cur) + len(piece) > 76:
                lines.append(cur.rstrip())
                cur = pad
            cur += piece
            first = False
        lines.append(cur.rstrip().rstrip(",") + "},")
    lines.append("}")
    return "\n".join(lines)


def config_edits(session: dict) -> list:
    """[(NAME, source text, trailing comment or None)] the session wants
    written into config.py."""
    edits: list = []
    today = datetime.date.today().isoformat()
    stamp = "bench-measured %s by laser_bench_wizard.py" % today
    ycal = session.get("ycal") or {}
    if ycal.get("lo") is not None and ycal.get("hi") is not None:
        inv = bool(ycal.get("invert"))
        edits.append(("LASER_Y_MIN", str(int(ycal["lo"])),
                      "CH14 safe band - BENCH-MEASURED %s by" % today))
        edits.append(("LASER_Y_MAX", str(int(ycal["hi"])),
                      "  laser_bench_wizard.py; every cue clamps in here"))
        edits.append(("LASER_Y_INVERT", "True" if inv else "False",
                      "bench-measured: CH14 0 = %s" % ("up" if inv
                                                       else "down")))
    tags = session.get("tags") or {}
    rows = session.get("extent_rows")
    blocks = paste_blocks(tags, rows)
    if tags and "LASER_PATTERN_TAGS" in blocks:
        edits.append(("LASER_PATTERN_TAGS",
                      stamp_source(blocks["LASER_PATTERN_TAGS"], stamp), None))
    if tags and "LASER_BENCH_VERIFIED" in blocks:
        edits.append(("LASER_BENCH_VERIFIED",
                      _unlock_source(blocks["LASER_BENCH_VERIFIED"]), None))
    if rows and "LASER_EXTENT_RULE" in blocks:
        edits.append(("LASER_EXTENT_RULE",
                      stamp_source(blocks["LASER_EXTENT_RULE"], stamp), None))
    return edits


def new_config_text(config_path: str, session: dict) -> tuple:
    """(old_bytes, new_bytes, [notes]) — does not write anything."""
    with io.open(config_path, "rb") as fh:
        old = fh.read()
    new = old
    notes: list = []
    for name, src, comment in config_edits(session):
        try:
            new = replace_assignment_value(new, name, src, comment)
            notes.append("config.py: %s replaced" % name)
        except KeyError:
            notes.append("config.py: %s NOT FOUND - left alone" % name)
        except SyntaxError as e:                     # noqa: PERF203
            notes.append("config.py: %s skipped (%s)" % (name, e))
    return old, new, notes


# ══════════════════════════════════════════════════════════════════════
# The dmx/laser_bench.json writer — additive, never clobbers
# ══════════════════════════════════════════════════════════════════════
def wheel_entries(session: dict) -> list:
    """[(name, entry dict, group)] for every shape named in a wheel sweep."""
    tags = session.get("tags") or {}
    classes = session.get("wheel_extent") or {}
    today = datetime.date.today().isoformat()
    out: list = []
    for grp in ("geo", "edge", "dots"):
        wheel = tags.get("wheel_%s" % grp)
        if not isinstance(wheel, dict):
            continue
        for nm in sorted(wheel):
            try:
                byte = max(0, min(255, int(wheel[nm])))
            except (TypeError, ValueError):
                continue
            cls = (classes.get(grp) or {}).get(nm)
            if cls not in EXTENT_CLASSES:
                cls = EXTENT_DEFAULT                 # the safe default
            out.append((str(nm), {
                "group": grp, "sel_byte": byte, "extent_class": cls,
                "verified": True,
                "reason": "bench %s sweep %s" % (grp, today),
            }, grp))
    return out


def new_bench_json_text(json_path: str, session: dict) -> tuple:
    """(old_text, new_text, [notes]).

    New pattern entries are INSERTED as text right after `"patterns": {` so
    the rest of the file — its _doc block, its hand-wrapped reasons — stays
    byte for byte identical and the diff stays readable. An entry whose name
    already exists is never overwritten; it is reported instead.
    """
    with io.open(json_path, encoding="utf-8") as fh:
        old = fh.read()
    try:
        data = json.loads(old)
    except ValueError as e:
        return old, old, ["laser_bench.json: unreadable (%s) - left alone" % e]
    existing = (data.get("patterns") or {}) if isinstance(data, dict) else {}
    notes: list = []
    adds: list = []
    for name, entry, grp in wheel_entries(session):
        if name in existing:
            ex = existing[name]
            same = (isinstance(ex, dict)
                    and str(ex.get("group")) == grp
                    and int(ex.get("sel_byte", -1)) == entry["sel_byte"])
            notes.append(
                "laser_bench.json: '%s' already exists (%s %s) - kept, %s"
                % (name, ex.get("group"), ex.get("sel_byte"),
                   "your sweep agrees with it" if same else
                   "rename yours in the wheel step if it is a different shape"))
            continue
        adds.append((name, entry))
    if not adds:
        return old, old, notes
    lines = old.split("\n")
    at = None
    for i, line in enumerate(lines):
        if re.match(r'^\s*"patterns"\s*:\s*\{\s*$', line):
            at = i + 1
            break
    if at is None:                                   # no anchor: round-trip it
        for name, entry in adds:
            data.setdefault("patterns", {})[name] = entry
            notes.append("laser_bench.json: added '%s' (%s %d, %s)"
                         % (name, entry["group"], entry["sel_byte"],
                            entry["extent_class"]))
        return old, json.dumps(data, indent=2, ensure_ascii=False) + "\n", notes
    block: list = []
    for name, entry in adds:
        head = '    %s: {' % json.dumps(name)
        pad = " " * len(head)
        block.append('%s"group": "%s", "sel_byte": %d, "extent_class": "%s",'
                     % (head, entry["group"], entry["sel_byte"],
                        entry["extent_class"]))
        block.append('%s"verified": true, "reason": %s},'
                     % (pad, json.dumps(entry["reason"])))
        notes.append("laser_bench.json: added '%s' (%s %d, %s)"
                     % (name, entry["group"], entry["sel_byte"],
                        entry["extent_class"]))
    lines[at:at] = block
    return old, "\n".join(lines), notes


# ══════════════════════════════════════════════════════════════════════
# Backup / verify / restore
# ══════════════════════════════════════════════════════════════════════
def make_backup(paths, backup_root: str = "") -> str:
    backup_root = backup_root or bench_dir()
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    d = os.path.join(backup_root, "backup_" + stamp)
    n = 1
    while os.path.exists(d):
        n += 1
        d = os.path.join(backup_root, "backup_%s_%d" % (stamp, n))
    os.makedirs(d, exist_ok=True)
    for p in paths:
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(d, os.path.basename(p)))
    return d


def default_verifier(config_path: str, json_path: str) -> tuple:
    """Prove both files still parse. The real config.py is verified the way
    the rest of the project loads it — `python -c "import config"`."""
    try:
        with io.open(json_path, encoding="utf-8") as fh:
            json.load(fh)
    except (OSError, ValueError) as e:
        return False, "%s does not parse as JSON: %s" % (json_path, e)
    if os.path.abspath(config_path) == os.path.abspath(CONFIG_PATH):
        cmd = [sys.executable, "-c", "import config"]
        cwd = ROOT
    else:
        cmd = [sys.executable, config_path]
        cwd = os.path.dirname(os.path.abspath(config_path)) or ROOT
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=180)
    except (OSError, subprocess.SubprocessError) as e:
        return False, "could not run the config check: %s" % e
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or "").strip().splitlines()[-6:]
        return False, "config does not import:\n    " + "\n    ".join(tail)
    return True, "config imports and laser_bench.json parses"


def unified(old: str, new: str, path: str) -> str:
    return "".join(difflib.unified_diff(
        old.splitlines(True), new.splitlines(True),
        fromfile=path + " (before)", tofile=path + " (after)", n=2))


def write_results(session: dict, config_path: str, json_path: str,
                  confirm=None, verifier=None, backup_root: str = "",
                  echo=print) -> dict:
    """Back up, diff, confirm, write, verify — and restore on any failure.

    Returns a report dict: {"written", "backup", "notes", "verified",
    "message", "restored"}.
    """
    verifier = verifier or default_verifier
    report = {"written": False, "backup": "", "notes": [], "verified": False,
              "message": "", "restored": False, "diff": ""}

    cfg_old, cfg_new, cfg_notes = new_config_text(config_path, session)
    js_old, js_new, js_notes = new_bench_json_text(json_path, session)
    report["notes"] = list(cfg_notes) + list(js_notes)

    cfg_changed = cfg_new != cfg_old
    js_changed = js_new != js_old
    if not cfg_changed and not js_changed:
        report["message"] = "nothing to write - no measurement changed a value."
        return report

    diff = ""
    if cfg_changed:
        diff += unified(cfg_old.decode("utf-8"), cfg_new.decode("utf-8"),
                        config_path)
    if js_changed:
        diff += unified(js_old, js_new, json_path)
    report["diff"] = diff
    echo(diff if diff.strip() else "(no textual diff)")
    for n in report["notes"]:
        echo("  " + n)

    if confirm is not None and not confirm(diff):
        report["message"] = "cancelled - nothing was written."
        return report

    backup = make_backup([config_path, json_path], backup_root)
    report["backup"] = backup
    echo("backed up to %s" % backup)

    if cfg_changed:
        with io.open(config_path, "wb") as fh:
            fh.write(cfg_new)
    if js_changed:
        with io.open(json_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(js_new)
    report["written"] = True

    ok, msg = verifier(config_path, json_path)
    report["verified"] = bool(ok)
    report["message"] = msg
    if not ok:
        for p in (config_path, json_path):
            b = os.path.join(backup, os.path.basename(p))
            if os.path.exists(b):
                shutil.copy2(b, p)
        report["restored"] = True
        report["written"] = False
        echo("!! %s" % msg)
        echo("!! RESTORED both files from %s - nothing was left broken."
             % backup)
    return report


# ══════════════════════════════════════════════════════════════════════
# The steps
# ══════════════════════════════════════════════════════════════════════
class Step:
    def __init__(self, key, title, why, run, needs_arm=True, optional=False,
                 finish_word=None, always=False) -> None:
        self.key = key
        self.title = title
        self.why = why
        self.run = run
        self.needs_arm = needs_arm
        self.optional = optional
        self.finish_word = finish_word
        self.always = always


def _run_safety(wiz):
    b = wiz.bench
    wiz.say(
        "CHECK, out loud, before anything emits:\n"
        "  1. soundserver.py is stopped and QLC+ is CLOSED. Only one program\n"
        "     may drive the Art-Net adapter; if two do, your 'go dark'\n"
        "     frames can lose the race to somebody else's 'stay on'.\n"
        "  2. Both units are aimed at a WALL or CEILING above every head in\n"
        "     the room, and the beams stay above head height across their\n"
        "     whole sweep - not just where they are pointing now.\n"
        "  3. Nobody is downrange. No mirrors, no glass, no shiny cymbal.\n"
        "  4. Both units are set on their own panel to CHND = CH 16, DMX\n"
        "     mode - NOT sound-active, NOT auto.\n"
        "  5. Haze or fog if you have it: you are judging SHAPES tonight,\n"
        "     and you cannot judge a shape you can only see where it lands.\n"
        "  6. Laser glasses on. Hand on the power switch.\n"
        "\n"
        "The switched outlet matters because we do not yet know what these\n"
        "units do when the software stops - step 2 is the step that finds\n"
        "out. Until then, assume they keep firing.")
    if b.armed:
        return "done", "already armed"
    b._arm_prompt()                                  # the harness's own gate
    if not b.armed:
        return "skipped", ("not armed - every measurement below will refuse "
                           "until you arm")
    return "done", "armed"


def apply_ycal_live(lo: int, hi: int, invert: bool, echo=print) -> None:
    """Put the band the user just marked into the LIVE config module.

    dmx/laser.py reads LASER_Y_MIN / MAX / INVERT out of config on every
    call, so this takes effect on the very next frame: every step AFTER
    ycal is then clamped into the band the user approved, instead of the
    unmeasured guess it started with. It also makes 'extent' correct - it
    divides by exactly this band - hours before config.py is written.
    """
    import config as _cfg
    _cfg.LASER_Y_MIN = int(lo)
    _cfg.LASER_Y_MAX = int(hi)
    _cfg.LASER_Y_INVERT = bool(invert)
    echo("The safe band is now LIVE for the rest of this session: every step")
    echo("below is clamped into CH14 %d-%d (0 = %s). config.py is written at"
         % (lo, hi, "up" if invert else "down"))
    echo("step 15, once you have seen the diff.")


def _run_ycal(wiz):
    b = wiz.bench
    text = wiz.run_step(b.y_calibrate)
    lo = _grab_int(text, "LASER_Y_MIN")
    hi = _grab_int(text, "LASER_Y_MAX")
    inv = _grab_bool(text, "LASER_Y_INVERT")
    if lo is None or hi is None:
        return "skipped", "no band marked - the config guess [70,127] stands"
    wiz.session["ycal"] = {"lo": lo, "hi": hi, "invert": bool(inv)}
    apply_ycal_live(lo, hi, bool(inv))
    return "done", ("band CH14 %d-%d, invert=%s" % (lo, hi, bool(inv)))


def _run_loss(wiz):
    b = wiz.bench
    text = wiz.run_step(b.loss_test)
    code, verdict = "", ""
    for line in text.splitlines():
        if line.startswith("RESULT:"):
            verdict = line[7:].strip()
            low = verdict.lower()
            code = ("d" if "dark" in low else
                    "h" if "hold" in low else
                    "a" if "sound-active" in low or "auto" in low else "")
            break
    if not code:
        return "skipped", "cancelled - assume the units free-run (switched outlet)"
    wiz.session["loss"] = {"code": code, "result": verdict.split(" - ")[0]}
    rule = {"d": "no switched outlet needed, but still blackout before you stop",
            "h": "NEVER kill the sender while emitting - switched outlet",
            "a": "SWITCHED OUTLET REQUIRED - kill power before stopping the show"}
    return "done", "%s -> %s" % (code, rule[code])


def _make_wheel(grp: str):
    def run(wiz):
        b = wiz.bench
        before = dict(b.tags.get("wheel_%s" % grp) or {})
        wiz.run_step(b.wheel_sweep, grp)
        found = dict(b.tags.get("wheel_%s" % grp) or {})
        if not found:
            return "skipped", "no shapes named in the %s group" % grp
        wiz.ask_extent_classes(grp, found)
        fresh = [k for k in found if k not in before]
        return "done", ("%d shape%s named (%d new this run): %s"
                        % (len(found), "" if len(found) == 1 else "s",
                           len(fresh), ", ".join(sorted(found))))
    return run


def _simple(method_name: str, done_note, skip_note: str):
    def run(wiz):
        b = wiz.bench
        wiz.run_step(getattr(b, method_name))
        note = done_note(b.tags) if callable(done_note) else done_note
        if note is None:
            return "skipped", skip_note
        return "done", note
    return run


def _run_extent(wiz):
    b = wiz.bench
    wiz.run_step(b.extent_test)
    if not b.extent_rows:
        return "skipped", ("no rows measured - the conservative extent table "
                           "in config.py stays in force (safe, just small)")
    wiz.session["extent_rows"] = [list(r) for r in b.extent_rows]
    return "done", "rows %r" % (b.extent_rows,)


def _run_write(wiz):
    return wiz.do_write()


def _run_verify(wiz):
    return wiz.do_verify()


def _run_regen(wiz):
    return wiz.do_regen()


def _grab_int(text: str, name: str):
    m = re.search(r"^%s = (-?\d+)\s*$" % re.escape(name), text, re.M)
    return int(m.group(1)) if m else None


def _grab_bool(text: str, name: str):
    m = re.search(r"^%s = (True|False)\s*$" % re.escape(name), text, re.M)
    return (m.group(1) == "True") if m else None


def _tag_note(*keys):
    def note(tags):
        got = [k for k in keys if k in tags]
        if not got:
            return None
        return ", ".join("%s=%r" % (k, tags[k]) for k in got)
    return note


def build_steps() -> list:
    return [
        Step("safety", "safety check + ARM", (
            "WHAT THIS IS: the only step where you promise the room is safe.\n"
            "WHY: these units have no dimmer and no shutter. Channel 1 is a\n"
            "  hard on/off switch, so 'let me just try a value' is not a\n"
            "  harmless act. Nothing emits until you type ARM here.\n"
            "WHAT YOU'LL SEE: nothing yet. The tool is streaming all-zero\n"
            "  frames so the units are HELD dark rather than free-running.\n"
            "WHAT TO ANSWER: type ARM (in capitals) when every line of the\n"
            "  checklist is true. Anything else leaves the lasers dark."),
            _run_safety, needs_arm=False, always=True),

        Step("ycal", "ycal - the SAFETY BAND (mandatory)", (
            "WHAT THIS MEASURES: which end of the vertical channel is UP, and\n"
            "  the highest and lowest points the show is ever allowed to aim.\n"
            "WHY THE SHOW NEEDS IT: today's band is a GUESS typed into\n"
            "  config.py by a person who had never seen the rig, and nobody\n"
            "  knows which end of the channel is up on this hang. Every cue\n"
            "  in every show is clamped into the band you mark here - it is\n"
            "  the thing that makes it impossible for a cue to aim at a face.\n"
            "  This is the one step you must not skip.\n"
            "WHAT YOU'LL SEE: a small white pattern jump to the very bottom\n"
            "  of the fixture's range, then the very top. This step is\n"
            "  allowed to point BELOW where the show ever would - that is\n"
            "  the point of it - so the room must be clear downrange.\n"
            "WHAT TO ANSWER: 'up' or 'down' for each of the two positions.\n"
            "  Then walk the beam with +4 / -4 (or =60 to jump) to the\n"
            "  LOWEST point you would ever accept - low enough to be useful,\n"
            "  high enough that the whole fan still clears every head - and\n"
            "  type lo. Then walk it to the highest useful point and type\n"
            "  hi. Then done."),
            _run_ycal),

        Step("loss", "loss - what happens when the software stops", (
            "WHAT THIS MEASURES: what the fixture does when Art-Net stops\n"
            "  arriving: go dark, freeze the last frame, or start scanning\n"
            "  on its own in sound-active mode.\n"
            "WHY THE SHOW NEEDS IT: it decides the shutdown procedure for the\n"
            "  whole rig. If these clones free-run when the software stops,\n"
            "  they ignore the safe band you just measured and can aim\n"
            "  anywhere - and then they MUST live on a switched outlet you\n"
            "  kill before you stop soundserver.\n"
            "WHAT YOU'LL SEE: a small green pattern, then the stream stops\n"
            "  dead. Watch the unit for about 15 seconds.\n"
            "WHAT TO ANSWER: d if it went dark, h if it froze on the last\n"
            "  frame and kept emitting, a if it started moving by itself."),
            _run_loss),

        Step("wheel_geo", "wheel geo - name every shape in the geo group", (
            "WHAT THIS MEASURES: what is actually ON the pattern wheel.\n"
            "WHY THE SHOW NEEDS IT: the engine owns FOUR pattern bytes out of\n"
            "  768 legal ones. Everything else is a shape nobody has ever\n"
            "  looked at, so the show cannot ask for it by name. This step is\n"
            "  the single highest-leverage hour in the project: every shape\n"
            "  you name here becomes a word the choreographer can write.\n"
            "WHAT YOU'LL SEE: one green pattern that changes as you step the\n"
            "  select byte from 0 to 255. Many bytes will look identical -\n"
            "  they are the same shape. You only name the DISTINCT ones.\n"
            "WHAT TO ANSWER: + and - step by 4, ++ and -- by 1, =120 jumps.\n"
            "  When you see a shape worth having, type: name wide_fan\n"
            "  (one word, no spaces). 'list' shows what you have. 'done'\n"
            "  finishes and SAVES. Straight after done, this wizard asks you\n"
            "  one question about each shape - what kind of shape it is - so\n"
            "  there is no classifying left to do later.\n"
            "NOTE: if you ran 'wheel geo' in the old tool and lost the tags\n"
            "  when you quit, they are gone - the old tool only kept them in\n"
            "  memory. Just do the sweep again; this time it is saved to\n"
            "  disk the moment you type done."),
            _make_wheel("geo"), finish_word="done"),

        Step("wheel_edge", "wheel edge - name every shape in the edge group", (
            "SAME AS THE LAST STEP, on the second graphics group. The edge\n"
            "  group is where the show's main fan carrier lives, so extra\n"
            "  shapes here are immediately useful.\n"
            "WHAT TO ANSWER: as before - name <word> on each distinct shape,\n"
            "  done when the sweep is finished."),
            _make_wheel("edge"), finish_word="done"),

        Step("wheel_dots", "wheel dots - name every shape in the dots group", (
            "SAME AGAIN, on the dot-field group. The show currently has ONE\n"
            "  dot field and uses it for two different moments, which is why\n"
            "  they look alike. Any second dot pattern you find fixes that.\n"
            "WHAT TO ANSWER: as before."),
            _make_wheel("dots"), finish_word="done"),

        Step("circle", "circle - find the circle / cone byte", (
            "WHAT THIS MEASURES: which select byte in the geo group draws a\n"
            "  closed ring or ellipse.\n"
            "WHY THE SHOW NEEDS IT: the twin-cone moments and the blooms at\n"
            "  the slams are authored on a byte that is currently a GUESS.\n"
            "  Right now the engine refuses it and substitutes a wide fan.\n"
            "WHAT YOU'LL SEE: a green pattern you step through the geo group.\n"
            "WHAT TO ANSWER: nudge with +4 / -4 or jump with =71 until you\n"
            "  see a CLOSED RING or ellipse - not a line, not a fan - then\n"
            "  type mark. 'abort' if there is no circle on this wheel."),
            _simple("circle_tag",
                    _tag_note("circle_sel", "circle_verified"),
                    "no circle marked - cone moments keep substituting a fan")),

        Step("yfliptest", "yfliptest - is the mirror flip a clean cut?", (
            "WHAT THIS MEASURES: whether flipping the pattern horizontally is\n"
            "  an INSTANT mirror, or whether you catch it travelling.\n"
            "WHY THE SHOW NEEDS IT: a jump cut on a word only works if it is\n"
            "  a cut. If the fixture smears the flip, the show has to write\n"
            "  those moments as position jumps instead.\n"
            "WHAT YOU'LL SEE: a tilted green pattern mirror itself six times,\n"
            "  about two thirds of a second apart.\n"
            "WHAT TO ANSWER: y only if EVERY one of the six was instant and\n"
            "  clean. If even one smeared or tore, answer n - n is safe."),
            _simple("yflip_test", _tag_note("yflip_clean", "yflip_verified"),
                    "not answered")),

        Step("chop", "chop - the every-note unlock", (
            "WHAT THIS MEASURES: whether the fixture can change pattern in the\n"
            "  middle of a scan without tearing.\n"
            "WHY THE SHOW NEEDS IT: THIS IS THE BIG ONE. A note-resolution\n"
            "  show wants to change the shape on individual notes - eighths,\n"
            "  sixteenths. If the clone finishes its frame and redraws, the\n"
            "  choreographer gets per-note pattern changes as a primitive and\n"
            "  the show can answer the music note for note. If it tears, every\n"
            "  pattern change has to keep a whole beat of darkness around it,\n"
            "  and the show stays chunky. One test, two very different shows.\n"
            "WHAT YOU'LL SEE: two shapes alternating at quarter notes, then\n"
            "  eighths, then sixteenths - twice, once inside one shape family\n"
            "  and once across two. The second pair is SUPPOSED to jump in\n"
            "  size and height; that is the safety rule doing its job, not a\n"
            "  glitch. Judge the FIRST pair.\n"
            "WHAT TO ANSWER: y only if the first pair switched cleanly at\n"
            "  every rate - no half-drawn frames, no ripping. Then say the\n"
            "  fastest rate that still looked clean."),
            _simple("chop_test", _tag_note("chop_verified", "chop_min_note"),
                    "not answered")),

        Step("segtest", "segtest - the colour-segment bands", (
            "WHAT THIS MEASURES: which colour bytes really give 16 and 32\n"
            "  colour segments along the beam on THIS clone.\n"
            "WHY THE SHOW NEEDS IT: the gradient moments are authored on band\n"
            "  centres taken from the manual. If the clone's bands sit\n"
            "  elsewhere, a '16-segment gradient' renders as eight fat\n"
            "  blocks - ugly, never unsafe. Today the show falls back to the\n"
            "  one verified 8-segment byte.\n"
            "WHAT YOU'LL SEE: five cases on a line, Enter between each.\n"
            "  Watch for: smooth gradient / distinct colour blocks / washed\n"
            "  out to pastel.\n"
            "WHAT TO ANSWER: y if 186 looked like ~16 narrow bands and 232\n"
            "  like ~32 smooth ones. If not, you get to nudge the two byte\n"
            "  values yourself."),
            _simple("seg_test",
                    _tag_note("seg16_color", "seg32_color", "seg_verified"),
                    "not answered")),

        Step("drawtest", "drawtest - the write-on effect", (
            "WHAT THIS MEASURES: whether the fixture can draw a pattern on\n"
            "  progressively, like a pen, instead of popping it on.\n"
            "WHY THE SHOW NEEDS IT: two arrivals in the Overthinker show are\n"
            "  authored as a line writing itself on. If this channel does\n"
            "  nothing on this clone, those moments are just a pop.\n"
            "WHAT YOU'LL SEE: twelve values stepped about a second apart, the\n"
            "  pattern appearing in pieces if the effect works.\n"
            "WHAT TO ANSWER: y if the low values really did reveal the shape\n"
            "  gradually, then the lowest and highest bytes that did it."),
            _simple("draw_test",
                    _tag_note("draw_verified", "draw_manual_lo",
                              "draw_manual_hi"),
                    "not answered")),

        Step("whiptest", "whiptest - is a fast sweep smooth?", (
            "WHAT THIS MEASURES: whether a beam swept across the room in one\n"
            "  beat looks smooth or stair-steps.\n"
            "WHY THE SHOW NEEDS IT: every wipe and flyover is capped at a\n"
            "  cautious travel distance because nobody has ever looked. If it\n"
            "  is smooth, the wipes get to be twice as wide.\n"
            "WHAT YOU'LL SEE: a fan whipped left to right four times.\n"
            "WHAT TO ANSWER: y if it was a smooth sweep. n makes it try a\n"
            "  shorter, safer travel and ask again."),
            _simple("whip_test", _tag_note("whip_x_lo", "whip_x_hi"),
                    "not answered")),

        Step("gatetest", "gatetest - how short can a black stab be?", (
            "WHAT THIS MEASURES: whether a 50, 75 or 100 millisecond blackout\n"
            "  is actually VISIBLE on this fixture.\n"
            "WHY THE SHOW NEEDS IT: the show's punctuation is short black\n"
            "  stabs. It assumes 50 ms reads. If it doesn't on this clone,\n"
            "  every stab in every show needs to be longer.\n"
            "WHAT YOU'LL SEE: three rounds of six quick blackouts, getting\n"
            "  longer each round. It runs through the real rate limiter, so\n"
            "  what you see is exactly what the show will do.\n"
            "WHAT TO ANSWER: y only if you clearly saw all six of that round."),
            _simple("gate_test", _tag_note("gate_min_frames"),
                    "not answered")),

        Step("steptest", "steptest - the movement budgets", (
            "WHAT THIS MEASURES: how far the beam may move per beat - sideways,\n"
            "  vertically, and in rotation - before the movement visibly\n"
            "  stair-steps at the show's frame rate.\n"
            "WHY THE SHOW NEEDS IT: these three numbers are the speed limits\n"
            "  for wipes, flyovers and angle sweeps. They are guesses today.\n"
            "WHAT YOU'LL SEE: three sets of moves, each set getting faster\n"
            "  until you say it looks stepped.\n"
            "WHAT TO ANSWER: y while it still looks smooth, n at the first\n"
            "  one that stair-steps. It stops asking about that axis then."),
            _simple("step_test",
                    _tag_note("x_travel_max_span_per_beat",
                              "y_travel_max_span_per_beat",
                              "angle_sweep_min_bars", "whiptest_verified"),
                    "nothing was smooth - the conservative defaults stay")),

        Step("extent", "extent - how far a tilted pattern hangs (OPTIONAL)", (
            "*** OPTIONAL, AND THE ONE STEP THAT OPENS THE SAFETY BAND ***\n"
            "WHAT THIS MEASURES: how far below its centre a rotated pattern\n"
            "  actually reaches, so the show can shrink patterns near the\n"
            "  floor by the real amount instead of a cautious guess.\n"
            "WHY THE SHOW NEEDS IT: without it, patterns near the bottom of\n"
            "  the band get shrunk more than necessary. Skipping this is\n"
            "  SAFE - it just means the lasers stay a bit smaller down low.\n"
            "  If the room is not clear, or you are tired, SKIP IT.\n"
            "WHAT YOU'LL SEE: this step is allowed to command output BELOW\n"
            "  the floor you marked in ycal. Beams must be on a wall and the\n"
            "  room must be empty downrange, exactly like ycal.\n"
            "WHAT TO ANSWER: for each of six cases, walk the centre DOWN\n"
            "  until the lowest lit point of the pattern just touches the\n"
            "  floor you marked, then type mark. 'skip' passes on one case;\n"
            "  type 'abort' to leave the whole step (it keeps what you\n"
            "  already measured).\n"
            "  To skip the step entirely, answer skip at the prompt below."),
            _run_extent, optional=True, finish_word="abort"),

        Step("write", "write the results into config.py + laser_bench.json", (
            "WHAT THIS DOES: everything you measured gets written into the\n"
            "  two files the show reads - config.py and dmx/laser_bench.json.\n"
            "  Both are backed up first, you see the exact diff, and nothing\n"
            "  is written until you say yes. If the result does not parse,\n"
            "  the backups are restored automatically.\n"
            "WHAT TO ANSWER: read the diff, then y."),
            _run_write, needs_arm=False),

        Step("verify", "verify - what the engine still refuses", (
            "WHAT THIS DOES: runs the bench gate report and shows what the\n"
            "  laser engine will and will not use now. No emission.\n"
            "WHAT TO EXPECT: rows you measured should read OK. Rows you\n"
            "  skipped, or answered 'no' to, stay REFUSED with the reason\n"
            "  printed - that is correct, not a failure."),
            _run_verify, needs_arm=False),

        Step("regen", "regenerate the Overthinker show (OPTIONAL)", (
            "WHAT THIS DOES: rebuilds the Overthinker show file and re-runs\n"
            "  the expander, the anchor precompute and the law checks, so the\n"
            "  show is re-validated against your new measurements.\n"
            "WHY: parts of that show are authored AROUND the things that were\n"
            "  locked. Once they are unlocked, the choreographer can go back\n"
            "  and re-author those moments with the real shapes.\n"
            "WHAT TO ANSWER: y to run it now (a couple of minutes), n to do\n"
            "  it later. Answering n changes nothing you measured."),
            _run_regen, needs_arm=False, optional=True),
    ]


# ══════════════════════════════════════════════════════════════════════
# The wizard
# ══════════════════════════════════════════════════════════════════════
class Wizard:
    def __init__(self, dry_run=False, answers_path="", session_path="",
                 config_path=CONFIG_PATH, json_path=BENCH_JSON_PATH,
                 out_dir="", fresh=False, backup_root="", session_dir="",
                 seed_config=None) -> None:
        self.dry_run = bool(dry_run)
        self.answers = Answers(answers_path) if (dry_run or answers_path) else None
        # ── where this run is allowed to write ────────────────────────
        # ONE resolution, used by the session, the backups and the
        # sandbox alike: an explicit path wins, then --session-dir /
        # $LASER_BENCH_DIR, then logs/bench. A dry run's session lives in
        # the sandbox, so the real session file is not even named.
        bdir = bench_dir(session_dir)
        self.bench_dir = bdir
        self.out_dir = out_dir or os.path.join(bdir, "dryrun")
        self.session_path = session_path or session_path_for(
            bdir, self.dry_run, self.out_dir)
        self.config_path = config_path
        self.json_path = json_path
        self.backup_root = backup_root or bdir
        # A rehearsal starts from a BLANK sheet: the live config's tags are
        # the room's measurements, and a dry run that inherits them reports
        # steps it never ran (and its session file is then a lie).
        self.seed_config = (not self.dry_run) if seed_config is None \
            else bool(seed_config)
        self.steps = build_steps()
        self.session = {} if fresh else load_session(self.session_path)
        self.resumed = bool(self.session)
        if not self.session:
            self.session = new_session()
        self.bench = None
        self._real_ask = None
        self._pending = ""
        self._pending_uses = 0
        self._finish_word = None
        self._out = sys.stdout
        self._exit_msg = ""
        if self.dry_run:
            self.config_path = os.path.join(self.out_dir, "config.py")
            self.json_path = os.path.join(self.out_dir, "laser_bench.json")
            self.backup_root = self.out_dir          # keep logs/bench clean

    # ── talking ───────────────────────────────────────────────────────
    def say(self, text: str) -> None:
        print(text)

    def _read(self, prompt: str, default: str = "") -> str:
        line = "%s [%s]: " % (prompt, default or "cancel")
        if self.answers is not None:
            ans = self.answers.next(prompt, default)
            sys.stdout.write(line + ans + "\n")
            return ans
        sys.stdout.write(line)
        try:
            sys.stdout.flush()
        except Exception:                            # noqa: BLE001
            pass
        raw = sys.stdin.readline()
        if raw == "":                                # EOF = Ctrl-Z / pipe end
            raise _Control("quit")
        return raw.strip() or default

    def ask(self, prompt: str, default: str = "") -> str:
        """A wizard-level prompt: the four control words apply here too."""
        raw = self._read(prompt, default)
        verb = _CONTROL_WORDS.get(raw.strip().lower())
        if verb:
            raise _Control(verb)
        return raw

    def ask_yn(self, prompt: str, default: str = "n") -> bool:
        return self.ask(prompt + " [y/n]", default)[:1].lower() == "y"

    # ── the _ask hook installed over laser_test._ask ──────────────────
    def _ask_hook(self, prompt: str, default: str = "") -> str:
        if self._pending:
            # We are unwinding a control word: answer the step's own
            # finish word once, then take the safe default for anything
            # else it asks on the way out.
            self._pending_uses += 1
            if self._pending_uses == 1 and self._finish_word:
                return self._finish_word
            return default
        try:
            raw = self._read(prompt, default)
        except _Control:
            raw = "quit"
        verb = _CONTROL_WORDS.get(raw.strip().lower())
        if not verb:
            return raw
        if self._finish_word:
            self._pending = verb
            self._pending_uses = 1
            print("  (closing this step cleanly first - answering '%s' so "
                  "what you have is kept)" % self._finish_word)
            return self._finish_word
        raise _Control(verb)

    def _flush_pending(self) -> None:
        if self._pending:
            verb, self._pending = self._pending, ""
            self._pending_uses = 0
            raise _Control(verb)

    def run_step(self, fn, *args):
        """Run one laser_test measurement with output captured, then honour
        any control word the user typed inside it."""
        text = capture(fn, *args)
        self._flush_pending()
        return text

    # ── the harness ───────────────────────────────────────────────────
    def build_bench(self) -> None:
        if self.dry_run:
            laser_test.ArtNetLink = _NullLink
            laser_test.time = _FastClock()
        self.bench = LaserBench()
        if self.dry_run:
            self.bench._stop.set()                   # the tx thread exits at once
        if not self.seed_config:
            # LaserBench seeds its tags from config.LASER_PATTERN_TAGS so a
            # REAL partial session refines the room instead of resetting it.
            # A rehearsal must not: the config's tags are measurements this
            # run did not make, and they would be written back into the
            # session as if it had. --seed-config opts back in.
            self.bench.tags.clear()
            print("Starting from an EMPTY tag sheet (a dry run does not "
                  "inherit the live config's measurements; --seed-config "
                  "opts in).")
        self.bench.tags.update(self.session.get("tags") or {})
        rows = self.session.get("extent_rows")
        if rows:
            self.bench.extent_rows = [tuple(r) for r in rows]
        ycal = self.session.get("ycal") or {}
        if ycal.get("lo") is not None and ycal.get("hi") is not None:
            # A resumed session re-applies the band it already measured, so
            # steps 2-14 are never run against the guess after ycal passed.
            apply_ycal_live(ycal["lo"], ycal["hi"], bool(ycal.get("invert")),
                            echo=lambda *_a, **_k: None)
            print("Re-applied the safe band you measured earlier: CH14 %d-%d "
                  "(0 = %s)." % (ycal["lo"], ycal["hi"],
                                 "up" if ycal.get("invert") else "down"))
        self.bench.start()

    def dark(self) -> None:
        try:
            self.bench.apply("off")                  # the harness's own path
        except Exception:                            # noqa: BLE001
            pass

    def save(self) -> None:
        if self.bench is not None:
            self.session["tags"] = dict(self.bench.tags)
            if self.bench.extent_rows:
                self.session["extent_rows"] = [list(r) for r
                                               in self.bench.extent_rows]
        save_session(self.session_path, self.session)

    # ── extent classes, asked at naming time ──────────────────────────
    def ask_extent_classes(self, grp: str, found: dict) -> None:
        store = self.session.setdefault("wheel_extent", {}).setdefault(grp, {})
        todo = [n for n in sorted(found) if store.get(n) not in EXTENT_CLASSES]
        if not todo:
            return
        print("")
        print("Now say what KIND of shape each one is. The show uses this to")
        print("work out how far the shape hangs below where it is aimed, so")
        print("it can shrink it near the floor. One word each:")
        print(EXTENT_RUBRIC)
        for name in todo:
            ans = self._ask_hook(
                "extent class for '%s' (%s byte %d) [%s]"
                % (name, grp, found[name], "|".join(EXTENT_CLASSES)),
                EXTENT_DEFAULT).strip().lower()
            if ans not in EXTENT_CLASSES:
                if ans:
                    print("  '%s' is not one of %s - using %s, the safe "
                          "answer." % (ans, "/".join(EXTENT_CLASSES),
                                       EXTENT_DEFAULT))
                ans = EXTENT_DEFAULT
            store[name] = ans
            print("  %s = %s" % (name, ans))
            self.save()

    # ── step 15/16/17 ─────────────────────────────────────────────────
    def _prepare_dry_targets(self) -> None:
        os.makedirs(self.out_dir, exist_ok=True)
        shutil.copy2(CONFIG_PATH, self.config_path)
        shutil.copy2(BENCH_JSON_PATH, self.json_path)
        print("DRY RUN: writing to sandbox copies under %s" % self.out_dir)
        print("         the real config.py and dmx/laser_bench.json are NOT "
              "touched.")

    def do_write(self):
        if self.dry_run:
            self._prepare_dry_targets()
        missing = self._missing_classes()
        if missing:
            print("Before writing, a couple of shapes still need a kind:")
            for grp, names in missing.items():
                wheel = (self.session.get("tags") or {}).get("wheel_%s" % grp)
                self.ask_extent_classes(grp, {n: wheel[n] for n in names})
        print("")
        print("Here is exactly what will change. Nothing is written yet.")
        print(_RULE)
        report = write_results(
            self.session, self.config_path, self.json_path,
            confirm=lambda _d: self.ask_yn(
                "Write these changes to config.py and laser_bench.json?", "n"),
            backup_root=self.backup_root)
        print(_RULE)
        self.session["write_report"] = {
            k: report[k] for k in ("written", "backup", "notes", "verified",
                                   "message", "restored")}
        if not report["written"] and not report["restored"]:
            return "skipped", report["message"] or "nothing written"
        if report["restored"]:
            return "failed", "write failed and was rolled back: %s" % report[
                "message"]
        print("written and verified: %s" % report["message"])
        self._hand_edit_notes()
        return "done", "written, backup in %s" % report["backup"]

    def _hand_edit_notes(self) -> None:
        """The two numbers a measurement UNLOCKS but does not itself set -
        said out loud rather than changed behind the user's back."""
        tags = self.session.get("tags") or {}
        span = tags.get("x_travel_max_span_per_beat")
        if tags.get("whiptest_verified") and span:
            print("")
            print("ONE THING LEFT BY HAND: steptest measured that a sweep of")
            print("  %.2f of the room per beat still looks smooth, but" % span)
            print("  config.LASER_X_TRAVEL_MAX_SPAN_PER_BEAT is still the")
            print("  cautious 0.4. Raising it widens every wipe and flyover -")
            print("  do it deliberately, after you have watched a show run.")

    def _missing_classes(self) -> dict:
        tags = self.session.get("tags") or {}
        classes = self.session.get("wheel_extent") or {}
        out: dict = {}
        for grp in ("geo", "edge", "dots"):
            wheel = tags.get("wheel_%s" % grp)
            if not isinstance(wheel, dict):
                continue
            miss = [n for n in sorted(wheel)
                    if (classes.get(grp) or {}).get(n) not in EXTENT_CLASSES]
            if miss:
                out[grp] = miss
        return out

    def do_verify(self):
        print("Running: %s laser_test.py bench" % os.path.basename(sys.executable))
        print(_RULE)
        try:
            r = subprocess.run([sys.executable, "laser_test.py", "bench"],
                               cwd=ROOT, capture_output=True, text=True,
                               encoding="utf-8", errors="replace",
                               timeout=180)
        except (OSError, subprocess.SubprocessError) as e:
            print("could not run it: %s" % e)
            return "failed", "bench gate did not run: %s" % e
        out = (r.stdout or "") + (r.stderr or "")
        print(out.rstrip())
        print(_RULE)
        refused = len(re.findall(r"REFUSED", out))
        ok = len(re.findall(r"\bOK\b", out))
        print("%d rows OK, %d still refused." % (ok, refused))
        if refused:
            print("A refused row is not a failure - it is the engine saying it")
            print("has no evidence for that byte. Each one prints WHY. The")
            print("usual reasons: you skipped that step, you answered 'no'")
            print("(the fixture genuinely cannot do it), or the shape you")
            print("named needs the show re-authored to ask for it by name.")
        if self.dry_run:
            print("(DRY RUN: this read the REAL config, not the sandbox copy, "
                  "so it shows today's state.)")
        return "done", "%d OK / %d refused" % (ok, refused)

    def do_regen(self):
        if self.dry_run:
            print("DRY RUN: show regeneration skipped (it would rewrite the "
                  "real show files).")
            return "skipped", "dry run"
        if not self.ask_yn("Regenerate the Overthinker show now?", "n"):
            return "skipped", ("not regenerated - run it later with the four "
                               "commands printed above")
        cmds = [
            ([sys.executable, BUILD_SCRIPT], "rebuild the show file"),
            ([sys.executable, "-m", "show.timecode", "expand", SHOW_JSON],
             "expand every pattern and gesture"),
            ([sys.executable, "-m", "show.timecode", "precompute", SHOW_JSON],
             "measure the anchors from the audio (this one is slow)"),
            ([sys.executable, "-m", "show.timecode", "laws", SHOW_JSON],
             "the law checks"),
        ]
        results = []
        for cmd, what in cmds:
            print("")
            print("%s  (%s)" % (" ".join(os.path.basename(c) for c in cmd), what))
            print(_RULE)
            try:
                r = subprocess.run(cmd, cwd=ROOT, capture_output=True,
                                   text=True, encoding="utf-8",
                                   errors="replace", timeout=1800)
            except (OSError, subprocess.SubprocessError) as e:
                print("failed to run: %s" % e)
                results.append("%s: could not run" % what)
                continue
            tail = ((r.stdout or "") + (r.stderr or "")).rstrip().splitlines()
            for line in tail[-14:]:
                print("  " + line)
            print("  -> exit %d" % r.returncode)
            results.append("%s: exit %d" % (what, r.returncode))
        print("")
        print("The choreographer can now re-author the substituted moments:")
        print("  docs/shows/_build_inzo_overthinker.py is the source of truth.")
        return "done", "; ".join(results)

    # ── the status table + resume menu ────────────────────────────────
    def status_table(self) -> None:
        print("")
        print("SESSION SO FAR (%s)" % self.session_path)
        print(_RULE)
        for i, st in enumerate(self.steps):
            rec = step_status(self.session, i)
            status = rec.get("status", "-")
            mark = {"done": "[x]", "skipped": "[s]", "failed": "[!]"}.get(
                status, "[ ]")
            print("  %s %2d  %-46s %s" % (mark, i, st.title[:46], status))
            if rec.get("note"):
                print("           %s" % rec["note"][:64])
        print(_RULE)
        print("  [x] done   [s] skipped   [!] failed   [ ] not run yet")

    def resume_menu(self) -> int:
        self.status_table()
        print("")
        while True:
            ans = self._read("[r]esume where you left off / [d]o one step "
                             "again / [f]resh start / [q]uit", "r")[:1].lower()
            if ans == "q":
                raise _Control("quit")
            if ans == "f":
                if self._read("This ERASES the saved session. Type YES",
                              "no") == "YES":
                    self.session = new_session()
                    self.save()
                    print("fresh session.")
                    return 0
                continue
            if ans == "d":
                raw = self._read("which step number", "0")
                try:
                    n = int(raw)
                except ValueError:
                    print("  that is not a number.")
                    continue
                if not 0 <= n < len(self.steps):
                    print("  step numbers are 0 to %d." % (len(self.steps) - 1))
                    continue
                self.session.setdefault("steps", {}).pop(str(n), None)
                self.save()
                return n
            first = 0
            for i in range(len(self.steps)):
                if step_status(self.session, i).get("status") != "done":
                    first = i
                    break
            else:
                first = len(self.steps) - 1
            return first

    # ── the loop ──────────────────────────────────────────────────────
    def run(self) -> int:
        print(_BANNER)
        start = 0
        if self.resumed:
            print("Found a saved session from %s."
                  % self.session.get("updated", "?"))
            start = self.resume_menu()
        else:
            print("No saved session - starting from the top. Everything you")
            print("measure is written to %s as it happens, so you can stop"
                  % self.session_path)
            print("at any prompt with 'quit' and pick up exactly where you left.")
        self.build_bench()
        self._real_ask = laser_test._ask
        laser_test._ask = self._ask_hook
        try:
            self._loop(start)
        finally:
            laser_test._ask = self._real_ask
            self.save()
            try:
                self.bench.finish()
            except Exception:                        # noqa: BLE001
                pass
        if self._exit_msg:
            print(self._exit_msg)
        return 0

    def _loop(self, start: int) -> None:
        i = max(0, min(start, len(self.steps) - 1))
        last = len(self.steps) - 1
        while i <= last:
            step = self.steps[i]
            rec = step_status(self.session, i)
            if rec.get("status") == "done" and not step.always:
                if i < start:                        # already behind us
                    i += 1
                    continue
                print("")
                print("[%d/%d] %s - already done (%s)"
                      % (i, last, step.title, rec.get("note", "")))
                try:
                    # 'redo' unwinds through _handle_control, which clears the
                    # saved result, so the next pass runs the step for real.
                    self.ask("[%d/%d] Enter=move on   redo   back   quit"
                             % (i, last), "")
                except _Control as c:
                    if not self._handle_control(c.verb, i):
                        return
                    i = self._next_i
                    continue
                i += 1
                continue
            print("")
            print(_RULE)
            print("[%d/%d]  %s%s" % (i, last, step.title,
                                     "   (optional)" if step.optional else ""))
            print(_RULE)
            print(step.why)
            print("")
            hint = "[%d/%d] Enter=run this step   skip   back   quit" % (i, last)
            if step.optional:
                hint = ("[%d/%d] Enter=run this step   skip (safe)   back   "
                        "quit" % (i, last))
            try:
                self.ask(hint, "")                   # skip/redo/back/quit here
            except _Control as c:
                if c.verb == "redo":                 # "redo" before running = run
                    pass
                elif not self._handle_control(c.verb, i):
                    return
                else:
                    i = self._next_i
                    continue
            if step.needs_arm and not self.bench.armed:
                print("The lasers are not armed, so this step would refuse.")
                try:
                    if self.ask_yn("Arm now (the safety checklist runs again)?",
                                   "n"):
                        self.bench._arm_prompt()
                except _Control as c:
                    if not self._handle_control(c.verb, i):
                        return
                    i = self._next_i
                    continue
                if not self.bench.armed:
                    set_step(self.session, i, step.key, "skipped",
                             "not armed")
                    self.save()
                    i += 1
                    continue
            self._finish_word = step.finish_word
            self._pending = ""
            self._pending_uses = 0
            try:
                status, note = step.run(self)
            except _Control as c:
                self.dark()
                set_step(self.session, i, step.key, "skipped",
                         "left with '%s'" % c.verb)
                self.save()
                if not self._handle_control(c.verb, i):
                    return
                i = self._next_i
                continue
            except KeyboardInterrupt:
                self.dark()
                set_step(self.session, i, step.key, "skipped", "Ctrl-C")
                self.save()
                self._quit_msg()
                return
            except Exception as e:                   # noqa: BLE001
                self.dark()
                print("")
                print("!! that step hit a problem: %s: %s"
                      % (type(e).__name__, e))
                print("!! nothing else is affected; the session is saved.")
                set_step(self.session, i, step.key, "failed",
                         "%s: %s" % (type(e).__name__, e))
                self.save()
                i += 1
                continue
            finally:
                self._finish_word = None
            self.dark()
            set_step(self.session, i, step.key, status, note)
            self.save()
            print("  -> %s: %s" % (status.upper(), note))
            i += 1
        print("")
        print(_RULE)
        print("ALL STEPS DONE. Session saved at %s" % self.session_path)
        print(_RULE)
        self.status_table()

    def _handle_control(self, verb: str, i: int) -> bool:
        """Returns False to stop the loop; sets self._next_i otherwise."""
        self.dark()
        if verb == "quit":
            self._quit_msg()
            return False
        if verb == "back":
            self._next_i = max(0, i - 1)
            print("  <- back to step %d" % self._next_i)
            return True
        if verb == "redo":
            self._next_i = i
            self.session.setdefault("steps", {}).pop(str(i), None)
            self.save()
            print("  redoing step %d" % i)
            return True
        rec = step_status(self.session, i)
        if rec.get("status") not in ("done", "skipped", "failed"):
            set_step(self.session, i, self.steps[i].key, "skipped",
                     "skipped by the user")
            self.save()
        self._next_i = i + 1
        return True

    def _quit_msg(self) -> None:
        self._exit_msg = (
            "\n" + _RULE + "\n"
            "Saved. Lasers dark, all-zero frames sent.\n"
            "Pick up exactly where you stopped with:\n"
            "    .venv\\Scripts\\python.exe laser_bench_wizard.py\n"
            "and choose [r]esume. Everything you measured is in\n"
            "    %s\n" % self.session_path + _RULE)


_BANNER = """\
======================================================================
 GUIDED LASER BENCH WIZARD
----------------------------------------------------------------------
 One pass through every calibration the show is waiting on. It starts
 DARK, nothing emits until you type ARM, and it saves after every step.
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

    sdir = bench_dir(opt("--session-dir"))
    wiz = Wizard(dry_run="--dry-run" in argv,
                 answers_path=opt("--answers"),
                 session_dir=sdir,
                 session_path=opt("--session"),
                 config_path=opt("--config", CONFIG_PATH),
                 json_path=opt("--bench-json", BENCH_JSON_PATH),
                 out_dir=opt("--out-dir"),
                 seed_config=True if "--seed-config" in argv else None,
                 fresh="--fresh" in argv)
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
