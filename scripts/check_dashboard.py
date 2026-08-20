"""Structural check for dashboard/index.html.

    .venv\\Scripts\\python.exe scripts\\check_dashboard.py [path/to/index.html]

The dashboard is 200 kB of hand-written HTML/CSS/JS with no build step and no
test in tests/ — nothing under tests/ so much as opens the file. So the class
of bug it is exposed to is not a logic bug, it is a WIRING bug: a script that
reaches for an element the markup no longer has, a class the script writes
that the stylesheet never styles, a property written twice in one rule
because two states were copy-pasted. Every one of those is silent in the
browser (undefined, or the last declaration quietly winning) and every one of
them shows up as "the dashboard just doesn't do that any more".

This checks the wiring, plus the TIMECODE lock contract specifically:
TIMECODE.md §2 makes HARD a kind of lock rather than a confidence, and the
chip fell through to the confidence reading for a whole release cycle while
the room was being conducted by a hand-authored cue list. That regression is
now an assertion.

Exit 0 = clean, 1 = findings.
"""
from __future__ import annotations

import html.parser
import re
import sys
from pathlib import Path

HIDDEN_SENTINEL = "-HIDDEN-"


def find_src(argv) -> Path:
    if len(argv) > 1:
        return Path(argv[1])
    return Path(__file__).resolve().parent.parent / "dashboard" / "index.html"


SRC = find_src(sys.argv)
if not SRC.exists():
    print("dashboard not found: %s" % SRC)
    raise SystemExit(2)
TXT = SRC.read_text(encoding="utf-8")

fails: list = []
oks = 0


def check(cond, msg: str) -> None:
    global oks
    if cond:
        oks += 1
    else:
        fails.append(msg)


# ── 1. it parses, the tag tree balances, ids are unique ───────────────
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}


class P(html.parser.HTMLParser):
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


p = P()
p.feed(TXT)
check(not p.bad, "unbalanced tags: %s" % p.bad[:5])
check(not p.stack, "unclosed tags: %s" % p.stack[:5])
dupes = {i for i in p.ids if p.ids.count(i) > 1}
check(not dupes, "duplicate ids (getElementById returns the first): %s"
      % sorted(dupes))

# ── 2. every element the script reaches for exists ────────────────────
have = set(p.ids)
wanted = set(re.findall(r'getElementById\("([^"]+)"\)', TXT))
check(wanted <= have,
      "getElementById targets with no element: %s" % sorted(wanted - have))
for q in set(re.findall(r'querySelectorAll?\("#([A-Za-z0-9_-]+)', TXT)):
    check(q in have, "querySelector(\"#%s\") has no element" % q)

# ── 3. the TIMECODE visibility contract (TIMECODE.md §2/§3) ───────────
for el in ("npTc", "npTcKey", "npTcVal", "ribWhy"):
    check(el in have, "TIMECODE element #%s is missing" % el)
for fn in ("lockStateOf", "songLockOf", "displayTitle", "tcChip",
           "paintTimecode", "tcOf", "mmss"):
    check(re.search(r"function\s+%s\s*\(" % fn, TXT) is not None,
          "function %s() is missing" % fn)

m = re.search(r"const LOCK_TEXT = \{(.*?)\};", TXT, re.S)
check(m is not None, "LOCK_TEXT table missing")
if m:
    for key, want in (("locked", "LOCKED"), ("hard", "TC HARD"),
                      ("refining", "TC REFINING"),
                      ("mismatch", "TC MISMATCH")):
        check(re.search(r"\b%s:\s*\"%s\"" % (key, want), m.group(1)) is not None,
              "LOCK_TEXT.%s is not %r — the four lock states must each have "
              "their own word" % (key, want))

lm = re.search(r"function lockStateOf\(s\) \{(.*?)\n  \}", TXT, re.S)
check(lm is not None, "lockStateOf() not found")
if lm:
    body = lm.group(1)
    check('"HARD"' in body and '"REFINING"' in body,
          "lockStateOf() does not read the timecode state")
    check("why_not" in body, "lockStateOf() does not read the WHY-NOT")
    if '"HARD"' in body and "songLockOf" in body:
        check(body.index("songLockOf") > body.index('"HARD"'),
              "lockStateOf() falls through to the confidence reading BEFORE "
              "the timecode state — that is the regression this file exists "
              "to catch (TIMECODE.md §2: HARD is a kind of lock, not a "
              "confidence)")
    check("severity" in body,
          "lockStateOf() ignores WHY-NOT severity — every unauthored song "
          "would paint TC MISMATCH")

dm = re.search(r"function displayTitle\(t\) \{(.*?)\n  \}", TXT, re.S)
check(dm is not None, "displayTitle() not found")
if dm:
    check("auto" in dm.group(1),
          "displayTitle() does not strip the leading 'auto ' prefix")
for line in TXT.splitlines():
    if "s.song_title" in line and "typeof" not in line:
        check("displayTitle(" in line,
              "a raw song_title is drawn without displayTitle(): %s"
              % line.strip())

# ── 4. every class the script writes is styled ────────────────────────
css = TXT.split("</style>")[0]
for cls in ("np-id.hard", "np-id.refining", "np-id.mismatch",
            "np-tc.hard", "np-tc.refining", "np-tc.mismatch",
            "now-strip.tc-hard", "now-strip.tc-miss",
            "rib-lock.hard", "rib-lock.refining", "rib-lock.mismatch",
            "rib-why"):
    check(("." + cls) in css, "CSS rule for .%s is missing" % cls)
# Each state must colour the LED itself, not only the word: the LED is what
# the operator reads from across the room.
for st in ("hard", "refining", "mismatch"):
    check(re.search(r"\.np-id\.%s\s+\.np-led\s*\{" % st, css) is not None,
          "the .%s state does not style the LED (.np-id.%s .np-led)"
          % (st, st))
    check(re.search(r"\.np-id\.%s\s+\.np-lock\s*\{" % st, css) is not None,
          "the .%s state does not colour the lock word" % st)

# A property declared twice in one rule is a copy/paste bug — UNLESS the
# later value is a progressive-enhancement upgrade of the earlier one (the
# pad states ship an rgba() fallback under a color-mix()).
UPGRADES = ("color-mix(", "env(", "clamp(", "image-set(", "-webkit-")
for rule in re.findall(r"\{([^{}]*)\}", css):
    seen: dict = {}
    for d in rule.split(";"):
        if ":" not in d or d.strip().startswith("/*"):
            continue
        k, _, v = d.partition(":")
        k, v = k.strip(), v.strip()
        if not k:
            continue
        if k in seen and not any(u in v for u in UPGRADES):
            check(False, "duplicated CSS property %r (%r then %r) in {%s}"
                  % (k, seen[k], v, rule.strip()[:60]))
        seen[k] = v

print("dashboard structural check (%s): %d passed, %d failed"
      % (SRC.name, oks, len(fails)))
for f in fails:
    print("  FAIL %s" % f)
raise SystemExit(1 if fails else 0)
