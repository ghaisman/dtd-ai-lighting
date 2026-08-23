"""Structural check for the LIGHTDESK front end.

    .venv\\Scripts\\python.exe scripts\\check_lightdesk.py [lightdesk/web]

The direct sibling of scripts/check_dashboard.py, same doctrine and same
justification (docs/design/LIGHTDESK.md 9.2): the front end is hand-written
HTML/CSS/JS with no build step and no test that opens it, so the class of
bug it is exposed to is not a logic bug, it is a WIRING bug -- a script
reaching for an element the markup no longer has, a class the script writes
that the stylesheet never styles, an import that names an export nobody
exports, a property declared twice because two states were copy-pasted.
Every one of those is silent in the browser.

It also mechanises four rules the plan makes normative:

  R9   no fixture constant may appear as a numeric literal in web/js --
       every number the UI draws arrives from GET /profile/fixture (2.4.5).
  2.1  the :root block is LIFTED from dashboard/index.html; the seven shared
       custom properties are an assertion, not a habit.
  2.3  js/api.js is the ONLY place that talks to the server.
  R14  every mutation the front end emits is one of the named typed
       operations, so the front end cannot hand-craft a params dict.

Groups, then ALL GREEN.  Exit 0 = clean, 1 = findings.
"""
from __future__ import annotations

import html.parser
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "lightdesk" / "web"
DASH = ROOT / "dashboard" / "index.html"

# ── ids that exist for structure or for another builder's module ──────
# Every other id in the markup must be reached by a script in web/js.
#
# The list is the UX2 shell (docs/design/UX2.md 4.1): three regions at rest
# -- command bar, stage, status line -- plus the two that arrive with a
# selection and the checks surface that is DETACHED until G opens it.
ALLOW_UNREFERENCED_IDS = {
    # layout containers -- styled, never scripted
    "app", "cmdbar", "stage", "stage-grid", "track-foot",
    "status", "status-checks", "status-line",
    "ctx-tabs", "ctx-body", "ctx-foot", "drawer-head",
    "checks-head", "checks-tabs", "checks-body", "checks-foot",
    "stem-group", "modal-box", "lane-stack",
    # hosts and widgets owned by another builder's module (mounted by main.js
    # through their HOST element, which IS referenced)
    "lanestack-title",
}

# ── R9: the fixture profile's own numbers (2.4.5) ─────────────────────
#
# The list is DERIVED, not restated: lightdesk/engine/profile.py publishes
# `forbidden_literals()`, so a bench night that changes a byte changes this
# check with no edit here.  It is split into two tiers for one reason, and
# the reason is measured: the engine's list contains 2, 3, 8, 16, 25, 32,
# 40, 0.5 and 0.25, and a canvas front end cannot be written without those
# as array indices, pixel paddings and half-pixel line offsets.  Banning
# them outright would not make the UI honest, it would make the check
# ignored.  So:
#
#   HARD    -- a value that means nothing in a UI but one thing on the rig
#              (0.075, 220, 235, 1014, 450 ...) fails ANYWHERE.
#   CONTEXT -- a universal small number fails only on a line that also
#              names a fixture concept, which is exactly the shape of the
#              bug this rule exists to stop: `const FPS = 40`.
#
# Every number with a written decimal zero (8.0, 25.0, 150.0) is HARD by
# TEXT: nobody writes a pixel as 8.0, so the form itself is the tell.
# Values that are universal arithmetic in any canvas front end and mean
# nothing on their own: array indices, half-pixel line offsets, rounding.
# These are never flagged, in any context.
ALWAYS_OK = {0, 0.5, 1, 2, 3, 4, 5, 6, 10}

# HARD: a value that is implausible as a pixel, an index or a fraction and
# unmistakable as a rig constant.  Everything else the engine publishes goes
# to the CONTEXT tier, where it fails only beside a fixture word.
HARD_KEEP = {
    0.025, 0.052, 0.075, 0.005,        # frame_s and the three leads
    1.833, 1.986, 0.502, 0.444444,     # the extent rule, the spin pair cap
    0.525, 0.785, 0.815,               # the mover bands
    1014, 450, 470, 6454, 8765, 8766,  # triangle LEDs, the addresses, the ports
    150,                               # the chop floor in whole milliseconds
}
FALLBACK_CONTEXT = {8, 16, 24, 25, 32, 40, 100, 127, 128, 192, 200, 220, 235, 255}

CONTEXT_WORDS = re.compile(
    r"(fps|frame_s|frames|lead|dmx|artnet|byte|bytes|sizebyte|ch\d{1,2}|hz"
    r"|strobe|extent|chop|universe|address|budget|min_event|gate_min|laser_y"
    r"|y_min|y_max|leds_per|num_strips|triangle_leds|strobe_max|edge_max"
    r"|max_speed|on_value|dimmer)",
    re.I)


def r9_tiers() -> tuple:
    """(hard_values, hard_texts, context_values, source).

    Derived from the engine, split into two tiers.  The split is not a
    softening of R9, it is what makes R9 enforceable: the engine's list
    contains 2, 3, 8, 16, 25, 32, 40, 0.5 and 0.25, and no canvas front end
    can be written without those as indices and half-pixel offsets.  A ban
    that has to be ignored protects nothing.  So the values that could only
    ever be a rig constant fail everywhere, and the universal ones fail on
    a line that also names a fixture concept -- `const FPS = 40`, which is
    the bug the rule exists to stop.
    """
    texts: list = []
    try:
        sys.path.insert(0, str(ROOT))
        from lightdesk.engine import profile as _p     # noqa: E402
        texts = [str(t) for t in _p.forbidden_literals()]
        source = "lightdesk/engine/profile.py::forbidden_literals()"
    except Exception:                                   # pragma: no cover
        texts = []
        source = "the static fallback (the engine did not import)"
    hard_v, hard_t, ctx_v = set(HARD_KEEP), set(), set()
    for t in texts:
        try:
            v = float(t)
        except ValueError:
            continue
        if any(abs(v - a) < 1e-12 for a in ALWAYS_OK):
            continue
        if "." in t and t.endswith(".0"):
            hard_t.add(t)          # nobody writes a pixel as 8.0
            continue
        if any(abs(v - h) < 1e-12 for h in HARD_KEEP):
            continue
        ctx_v.add(v)
    if not texts:
        ctx_v |= FALLBACK_CONTEXT
    return hard_v, hard_t, ctx_v, source


# ── R14: the typed operation set ──────────────────────────────────────
# Derived from `lightdesk/model/edits.py`'s own table when it imports, so
# an operation the engine grows is legal here the moment it exists and one
# the front end invents is a failure.  The plan's own list (3.3) is the
# fallback when the model cannot be imported.
R14_FALLBACK = {
    "cue.add", "cue.remove", "cue.move", "cue.set_param", "cue.set_label",
    "cue.set_section", "lane.set_steps", "lane.set_field", "state.set_dim",
    "gesture.set_param", "section.edit", "header.set", "selection.shift",
}
R14_PREFIXES = ("group.",)


def r14_ops() -> tuple:
    try:
        sys.path.insert(0, str(ROOT))
        from lightdesk.model import edits as _e                # noqa: E402
        ops = set(getattr(_e, "OPS", ()) or ()) | set(getattr(_e, "_TABLE", {}))
        if ops:
            return ops, "lightdesk/model/edits.py"
    except Exception:                                          # pragma: no cover
        pass
    return set(R14_FALLBACK), "the plan's own list (3.3)"

SHARED_VARS = ("--bg", "--phosphor", "--phosphor-dim", "--phosphor-bright",
               "--amber", "--red", "--cyan")

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}


class Findings:
    def __init__(self) -> None:
        self.group = ""
        self.rows: list = []
        self.oks = 0

    def start(self, name: str) -> None:
        self.group = name

    def check(self, cond, msg: str) -> bool:
        if cond:
            self.oks += 1
        else:
            self.rows.append((self.group, msg))
        return bool(cond)


class Parser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list = []
        self.bad: list = []
        self.ids: list = []

    def handle_starttag(self, tag, attrs) -> None:
        d = dict(attrs)
        if "id" in d:
            self.ids.append(d["id"])
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs) -> None:
        d = dict(attrs)
        if "id" in d:
            self.ids.append(d["id"])

    def handle_endtag(self, tag) -> None:
        if tag in VOID:
            return
        if not self.stack:
            self.bad.append("stray </%s>" % tag)
        elif self.stack[-1] != tag:
            self.bad.append("</%s> closes <%s>" % (tag, self.stack[-1]))
            if tag in self.stack:
                while self.stack and self.stack.pop() != tag:
                    pass
        else:
            self.stack.pop()


# ══ JS lexing: strings, comments and regexes out, code in ═════════════
def strip_js(src: str) -> str:
    """Blank out strings, template literals, comments and regex literals,
    preserving offsets and newlines so line numbers stay true."""
    out = list(src)
    i, n = 0, len(src)
    prev_sig = ""          # last significant character before a '/'
    while i < n:
        c = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "/":
            while i < n and src[i] != "\n":
                out[i] = " "
                i += 1
            continue
        if c == "/" and nxt == "*":
            while i < n and not (src[i] == "*" and i + 1 < n and src[i + 1] == "/"):
                if src[i] != "\n":
                    out[i] = " "
                i += 1
            for k in range(i, min(i + 2, n)):
                out[k] = " "
            i += 2
            continue
        if c in "\"'`":
            quote = c
            out[i] = " "
            i += 1
            while i < n:
                if src[i] == "\\":
                    out[i] = " "
                    if i + 1 < n and src[i + 1] != "\n":
                        out[i + 1] = " "
                    i += 2
                    continue
                if src[i] == quote:
                    out[i] = " "
                    i += 1
                    break
                if src[i] != "\n":
                    out[i] = " "
                i += 1
            prev_sig = "x"
            continue
        if c == "/" and prev_sig in ("", "(", ",", "=", ":", "[", "!", "&",
                                     "|", "?", "{", "}", ";", "<", ">", "~"):
            # a regex literal, not a division
            out[i] = " "
            i += 1
            in_class = False
            while i < n and src[i] != "\n":
                if src[i] == "\\":
                    out[i] = " "
                    if i + 1 < n:
                        out[i + 1] = " "
                    i += 2
                    continue
                if src[i] == "[":
                    in_class = True
                elif src[i] == "]":
                    in_class = False
                elif src[i] == "/" and not in_class:
                    out[i] = " "
                    i += 1
                    while i < n and src[i].isalpha():   # flags
                        out[i] = " "
                        i += 1
                    break
                out[i] = " "
                i += 1
            prev_sig = "x"
            continue
        if not c.isspace():
            prev_sig = c
        i += 1
    return "".join(out)


NUM_RE = re.compile(r"(?<![\w.$])(\d+\.\d+|\.\d+|\d+)(?![\w.])")
EXP_RE = re.compile(r"[eE][-+]?\d")


def js_files() -> list:
    return sorted((WEB / "js").glob("*.js"))


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT)).replace("\\", "/")


# ══ the groups ════════════════════════════════════════════════════════
def group1_markup(f: Findings, html_txt: str) -> Parser:
    f.start("1 markup")
    p = Parser()
    p.feed(html_txt)
    f.check(not p.bad, "unbalanced tags: %s" % p.bad[:5])
    f.check(not p.stack, "unclosed tags: %s" % p.stack[:5])
    dupes = sorted({i for i in p.ids if p.ids.count(i) > 1})
    f.check(not dupes, "duplicate ids (getElementById returns the first): %s" % dupes)
    f.check("<script type=\"module\"" in html_txt,
            "index.html does not load its entry point as an ES module "
            "(2.1: no build step, ES modules straight off disk)")
    f.check("css/lightdesk.css" in html_txt, "index.html does not link css/lightdesk.css")
    return p


COMMENT_RE = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)


def strip_comments(src: str) -> str:
    """Blank comments, preserving newlines.

    group2 scans for `$("id")` in the SOURCE, not in the code, because the
    id is inside a string and `strip_js` would blank it.  A doc comment
    that quotes the idiom -- `getElementById("literal")` in a module's own
    header explaining why it does NOT do that -- is prose, not a reach for
    an element, and reporting it as a ghost id is a false positive that
    teaches people to ignore the check.
    """
    return COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), src)


def group2_wiring(f: Findings, p: Parser, js: dict) -> None:
    f.start("2 element wiring")
    have = set(p.ids)
    wanted: set = set()
    quoted: set = set()
    for raw in js.values():
        src = strip_comments(raw)
        wanted |= set(re.findall(r'getElementById\("([^"]+)"\)', src))
        wanted |= set(re.findall(r'\$\("([A-Za-z0-9_-]+)"\)', src))
        wanted |= set(re.findall(r'querySelectorAll?\("#([A-Za-z0-9_-]+)', src))
        # an id reached through one declared indirection (the HOSTS table,
        # the splitter table) still counts as reached: what must never
        # happen is an id NOTHING in web/js so much as names.
        quoted |= set(re.findall(r'"([A-Za-z][A-Za-z0-9_-]*)"', raw))
    ghosts = sorted(wanted - have)
    f.check(not ghosts, "the script reaches for ids the markup does not have: %s" % ghosts)
    # every id in the markup is referenced, or declared as structure
    created = set()
    for src in js.values():
        created |= set(re.findall(r'id:\s*"([A-Za-z0-9_-]+)"', src))
    orphans = sorted(have - wanted - quoted - ALLOW_UNREFERENCED_IDS - created)
    f.check(not orphans,
            "ids in the markup nothing reaches and nothing allows: %s" % orphans)


CLASS_TOKEN = re.compile(r"^[A-Za-z][\w-]*$")


def css_universe(css: str, html_txt: str, js: dict) -> str:
    """Everywhere a rule can legally live: the stylesheet, a <style> block in
    the markup, a second sheet under web/css/, and any CSS blob a module
    injects for its own panel -- another builder's surface ships its own
    rules and must not be forced into ours."""
    parts = [css]
    parts += re.findall(r"<style[^>]*>(.*?)</style>", html_txt, re.S)
    for extra in sorted((WEB / "css").glob("*.css")):
        parts.append(extra.read_text(encoding="utf-8"))
    for src in js.values():
        blobs = re.findall(r"`([^`]*)`", src) + re.findall(r'"([^"]{40,})"', src)
        for blob in blobs:
            if "{" in blob and "}" in blob and ":" in blob and "." in blob:
                parts.append(blob)
    return "\n".join(parts)


def group3_classes(f: Findings, js: dict, css: str, html_txt: str) -> None:
    f.start("3 classes are styled")
    universe = css_universe(css, html_txt, js)
    tokens: set = set()
    for src in js.values():
        for m in re.finditer(r'classList\.(?:add|remove|toggle)\(([^)]*)\)', src):
            tokens |= set(re.findall(r'"([^"]+)"', m.group(1)))
        for m in re.finditer(r'(?:className\s*=|class:)\s*"([^"]*)"', src):
            tokens |= set(m.group(1).split())
        for m in re.finditer(r'class=\\?"([^"\\]*)\\?"', src):
            tokens |= set(m.group(1).split())
    tokens = {t for t in tokens if CLASS_TOKEN.match(t)}
    missing = sorted(t for t in tokens if ("." + t) not in universe)
    f.check(not missing,
            "classes the script writes that nothing styles: %s" % missing)


def group4_css(f: Findings, css: str, dash_txt: str) -> None:
    f.start("4 stylesheet")
    upgrades = ("color-mix(", "env(", "clamp(", "image-set(", "-webkit-")
    dupes = []
    for rule in re.findall(r"\{([^{}]*)\}", css):
        seen: dict = {}
        for d in rule.split(";"):
            if ":" not in d or d.strip().startswith("/*"):
                continue
            k, _, v = d.partition(":")
            k, v = k.strip(), v.strip()
            if not k or k.startswith("--"):
                continue
            if k in seen and not any(u in v for u in upgrades):
                dupes.append("%s (%r then %r)" % (k, seen[k], v))
            seen[k] = v
    f.check(not dupes, "duplicated CSS properties inside one rule: %s" % dupes[:6])

    # 2.1 / 9.2 check 6 -- the colour law is an assertion, not a habit
    def root_vars(text: str) -> dict:
        m = re.search(r":root\s*\{(.*?)\}", text, re.S)
        if not m:
            return {}
        out = {}
        body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
        for line in body.split(";"):
            if ":" in line:
                k, _, v = line.partition(":")
                out[k.strip()] = v.split("/*")[0].strip()
        return out

    mine, theirs = root_vars(css), root_vars(dash_txt)
    f.check(bool(theirs), "could not read the dashboard's :root block")
    for var in SHARED_VARS:
        f.check(var in mine, "the :root block is missing %s" % var)
        if var in mine and var in theirs:
            f.check(mine[var] == theirs[var],
                    "%s is %s here and %s in dashboard/index.html -- the colour "
                    "law is normative (2.1)" % (var, mine[var], theirs[var]))


def group5_imports(f: Findings, js: dict) -> None:
    f.start("5 module graph")
    names = {p.name for p in js_files()}
    exports: dict = {}
    for path, src in js.items():
        code = strip_js(src)
        ex = set()
        ex |= set(re.findall(r"export\s+(?:async\s+)?function\s+([\w$]+)", code))
        ex |= set(re.findall(r"export\s+(?:const|let|var|class)\s+([\w$]+)", code))
        for m in re.finditer(r"export\s*\{([^}]*)\}", code):
            for part in m.group(1).split(","):
                part = part.strip()
                if not part:
                    continue
                ex.add(part.split()[-1])
        exports[path] = ex

    for path, src in js.items():
        code = strip_js(src)
        for m in re.finditer(r'import\s+([^"\']+?)\s+from\s+["\']([^"\']+)["\']', src):
            what, spec = m.group(1).strip(), m.group(2)
            target = spec.split("/")[-1]
            if not f.check(target in names,
                           "%s imports %s, which does not exist" % (path, spec)):
                continue
            if what.startswith("*"):
                ns = what.split("as")[-1].strip()
                used = set(re.findall(r"\b%s\.(\w+)" % re.escape(ns), code))
                unknown = sorted(used - exports[target])
                f.check(not unknown,
                        "%s uses %s.{%s} but %s exports none of them"
                        % (path, ns, ", ".join(unknown), target))
            elif what.startswith("{"):
                wanted = set()
                for part in what.strip("{} ").split(","):
                    part = part.strip()
                    if part:
                        wanted.add(part.split()[0])
                unknown = sorted(wanted - exports[target])
                f.check(not unknown,
                        "%s imports {%s} from %s, which does not export them"
                        % (path, ", ".join(unknown), target))
        for m in re.finditer(r'import\(["\']([^"\']+)["\']\)', src):
            spec = m.group(1)
            if spec.split("/")[-1] not in names:
                print("      note  %s dynamically imports %s -- optional, the "
                      "shell degrades loudly when it is absent (2.4.3)" % (path, spec))


def group6_literals(f: Findings, js: dict) -> None:
    hard_v, hard_t, ctx_v, source = r9_tiers()
    f.start("6 R9 -- no fixture constant as a literal (from %s)" % source)
    hits = []
    for path, src in js.items():
        code = strip_js(src)
        for ln, line in enumerate(code.split("\n"), 1):
            ctx = bool(CONTEXT_WORDS.search(line))
            for m in NUM_RE.finditer(line):
                txt = m.group(1)
                start = m.start(1)
                if start and line[start - 1] in "eE":
                    continue
                try:
                    val = float(txt)
                except ValueError:
                    continue
                bad = txt in hard_t or any(abs(val - h) < 1e-12 for h in hard_v)
                if not bad and ctx and any(abs(val - c) < 1e-12 for c in ctx_v):
                    bad = True
                if bad:
                    hits.append("%s:%d  %s   in: %s" % (path, ln, txt, line.strip()[:70]))
    f.check(not hits,
            "fixture constants written as literals -- every number the UI draws "
            "must arrive from GET /profile/fixture (R9):\n        "
            + "\n        ".join(hits[:10]))


def group7_boundaries(f: Findings, js: dict) -> None:
    f.start("7 boundary rules")
    for path, src in js.items():
        code = strip_js(src)
        # 2.3: "fetch wrappers -- the ONLY place that talks to the server".
        # The rule's purpose is that a backend rename is a one-line fix and
        # that no view module invents its own transport, so it is enforced
        # as: HTTP lives in an *api.js module and nowhere else.
        if not path.endswith("api.js"):
            f.check("fetch(" not in code,
                    "%s calls fetch() -- HTTP belongs in an *api.js module, "
                    "never in a view module (2.3)" % path)
            f.check("XMLHttpRequest" not in code, "%s opens an XMLHttpRequest" % path)
        f.check("WebSocket(" not in code, "%s opens a WebSocket" % path)
    joined = "\n".join(strip_js(v) for v in js.values())
    for word in ("artnet", "art-net", "6454", "dgram", "createSocket"):
        f.check(word not in joined.lower(),
                "web/js mentions %r -- LIGHTDESK never opens an Art-Net socket, "
                "not behind a flag, not in v3 (0.2, R7)" % word)
    f.check("allow_unverified" not in joined,
            "web/js writes allow_unverified -- the flag is not exposed, not "
            "settable, and save_raw refuses it (R5)")
    # R6: six moment names that render nothing anywhere
    for dead in ("beam_whip", "triple_pop", "scissor_arm", "sheet_drop",
                 "laser_dark", "pillars"):
        f.check(dead not in joined,
                "web/js names the dead moment %r (R6)" % dead)


def group8_ops(f: Findings, js: dict) -> None:
    ops, source = r14_ops()
    f.start("8 R14 -- the typed operation set (from %s)" % source)
    used = set()
    for src in js.values():
        used |= set(re.findall(r'op:\s*"([a-z_]+\.[a-z_.]+)"', src))
    unknown = sorted(o for o in used
                     if o not in ops and not o.startswith(R14_PREFIXES))
    f.check(not unknown,
            "the front end emits operations R14 does not name: %s" % unknown)
    f.check(bool(used), "the front end emits no edit operation at all")


def group9_balance(f: Findings, js: dict) -> None:
    f.start("9 lexical balance")
    pairs = {")": "(", "]": "[", "}": "{"}
    for path, src in js.items():
        code = strip_js(src)
        stack = []
        bad = ""
        for ch in code:
            if ch in "([{":
                stack.append(ch)
            elif ch in ")]}":
                if not stack or stack[-1] != pairs[ch]:
                    bad = "stray %r" % ch
                    break
                stack.pop()
        f.check(not bad and not stack,
                "%s does not balance: %s" % (path, bad or ("unclosed " + "".join(stack[:6]))))
        f.check(src.count("`") % 2 == 0, "%s has an odd number of backticks" % path)


def group10_backend(f: Findings, js: dict) -> None:
    f.start("10 routes exist")
    api_dir = ROOT / "lightdesk" / "api"
    routes = set()
    sources = list(api_dir.glob("*.py")) if api_dir.is_dir() else []
    app_py = ROOT / "lightdesk" / "app.py"
    if app_py.exists():
        sources.append(app_py)     # /api/status and /api/health live here
    for py in sources:
        txt = py.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'@\w+\.(get|post)\(\s*["\']([^"\']+)["\']', txt):
            routes.add(m.group(2))
    if not routes:
        print("      SKIP  lightdesk/api is not present yet -- the route check "
              "runs once the backend lands (builder 1)")
        return
    api_src = js.get("api.js", "")
    # api.js keeps its mount prefix in one constant and writes the tail of
    # each path beside it, so read the CALLS rather than every string: a
    # bare "/cancel" in `A + "/jobs/" + id + "/cancel"` is a fragment, not
    # a route, and must not be reported as one.
    prefix = ""
    m = re.search(r'const\s+A\s*=\s*"(/[a-z0-9_-]+)"', api_src)
    if m:
        prefix = m.group(1)
    wanted = set()
    for tail in re.findall(r'(?:GET|POST)\(\s*A\s*\+\s*"(/[^"]+)"', api_src):
        wanted.add(prefix + tail)
    for whole in re.findall(r'(?:GET|POST)\(\s*"(/[^"]+)"', api_src):
        wanted.add(whole)
    for tail in re.findall(r'=>\s*A\s*\+\s*"(/[^"]+)"', api_src):
        wanted.add(prefix + tail)
    families = {r.strip("/").split("/")[0] for r in routes}
    ghosts, unknown = [], set()
    for w in sorted(wanted):
        stem = w.split("?")[0].rstrip("/")
        if not stem:
            continue
        if stem.strip("/").split("/")[0] not in families:
            unknown.add(stem)      # that route module has not landed yet
            continue
        if any(stem == r or stem.startswith(r.split("{")[0].rstrip("/"))
               for r in routes):
            continue
        ghosts.append(stem)
    if unknown:
        print("      note  literals whose route family the backend does not "
              "declare (another builder mid-flight, or a fragment): %s"
              % ", ".join(sorted(unknown)))
    f.check(not ghosts,
            "api.js calls a route whose family the backend declares but whose "
            "path it does not: %s" % ghosts)


def main() -> int:
    index = WEB / "index.html"
    if not index.exists():
        print("lightdesk front end not found at %s" % rel(index))
        return 2
    html_txt = index.read_text(encoding="utf-8")
    css = (WEB / "css" / "lightdesk.css").read_text(encoding="utf-8")
    dash_txt = DASH.read_text(encoding="utf-8") if DASH.exists() else ""
    js = {p.name: p.read_text(encoding="utf-8") for p in js_files()}

    f = Findings()
    p = group1_markup(f, html_txt)
    group2_wiring(f, p, js)
    group3_classes(f, js, css, html_txt)
    group4_css(f, css, dash_txt)
    group5_imports(f, js)
    group6_literals(f, js)
    group7_boundaries(f, js)
    group8_ops(f, js)
    group9_balance(f, js)
    group10_backend(f, js)

    print("lightdesk structural check: %d files, %d passed, %d failed"
          % (len(js) + 2, f.oks, len(f.rows)))
    if f.rows:
        last = ""
        for grp, msg in f.rows:
            if grp != last:
                print("  [%s]" % grp)
                last = grp
            print("    FAIL %s" % msg)
        return 1
    print("ALL GREEN")
    return 0


if __name__ == "__main__":
    sys.exit(main())
