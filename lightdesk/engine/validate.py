"""
lightdesk/engine/validate.py — the validation service (LIGHTDESK.md §4.5).

`python -m show.timecode validate | expand | precompute | laws`, in process,
structured, and fast enough to run on every edit.

Measured on this tree, warm: `load_show` 0.081 s and `check_laws` 0.078 s for
all 60 rows on `inzo_overthinker.timecode.json` (725 source cues -> 1386
expanded events). That is comfortably inside "on every idle after an edit",
which is why the law rail can be permanent (§4.5.1) instead of a button.

Three rules govern this module:

  * **The engine is the authority.** Every row, number and refusal comes
    from `show.timecode`. `detail` is FREE TEXT and is passed through
    untouched — the UI must not paraphrase or parse it, and neither does
    this file. The row identity the UI keys on is `(law, name)`.
  * **The known-explained failures are DATA, not suppression** (§4.5.3).
    `CHOREO_PROCESS.md §6.2` names rows that are harness artefacts rather
    than design faults, and L5 vs L7b are arithmetically unsatisfiable
    together on ~18.6 onsets/bar music. Those rows are ANNOTATED with the
    reason and its citation. The verdict never changes.
  * **The app's own verdict is never READY** (R8). `laws` is the file,
    `wire_gate.py` is the render, the booted server is the room. This
    module publishes the two commands it does not run.
"""
from __future__ import annotations

import io
import time
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from lightdesk import paths
from lightdesk.engine import session, showio
from lightdesk.errors import EngineRefused, NotFound

session.setup()

import config as cfg                                          # noqa: E402
import show.timecode as tc                                    # noqa: E402


# ══════════════════════════════════════════════════════════════════════
# §4.5.3 — the known-explained rows, shipped as data with their source
# ══════════════════════════════════════════════════════════════════════
# Each entry annotates a row; it NEVER suppresses one. `match` is
# (law, name-substring); an empty name matches every row of that law.
KNOWN_EXPLAINED = (
    {"law": "L7b", "name": "gap",
     "why": "L5 and L7b are arithmetically unsatisfiable together on dense "
            "music: answering >= 90 % of ~18.6 onsets/bar forces a modal "
            "inter-event gap, which is exactly what the anti-periodicity "
            "row prices as sameness. A 66 % modal gap is a proven lower "
            "bound on one shipped drop's onsets.",
     "source": "docs/shows/CHOREO_PROCESS.md §6.2"},
    {"law": "L11", "name": "dry render",
     "why": "The dry render probes two real ZQ03251Laser objects with no "
            "room state around them. Rows that depend on DUTY, _FLY or "
            "_MOVER_WATCH read differently here than on the wire; the wire "
            "harness is the authority for those.",
     "source": "docs/shows/CHOREO_PROCESS.md §6.2"},
)


def annotate(law: str, name: str) -> dict:
    for row in KNOWN_EXPLAINED:
        if row["law"] != law:
            continue
        if not row["name"] or row["name"].lower() in str(name).lower():
            return {"known": True, "why": row["why"], "source": row["source"]}
    return {}


# ══════════════════════════════════════════════════════════════════════
# §4.5.1 — the six author-facing groups
# ══════════════════════════════════════════════════════════════════════
# Grouped for the AUTHOR, not by law number. A row whose law is not listed
# lands in "other" rather than being hidden.
LAW_GROUPS = (
    ("density", "boring, and its opposite", ("L4", "L17", "L2")),
    ("music", "every single beat, every note", ("L5", "L7b")),
    ("variety", "periodic sameness", ("L7", "L7a", "L7b2", "L7c", "L7d",
                                      "L15")),
    ("space", "space is a note", ("L8", "L6")),
    ("pair", "two colours maximum", ("L9", "L10")),
    ("fixture", "the room, and the person in it",
     ("L3", "L11", "L12", "L13", "L14", "L18", "L16")),
    ("contract", "the file's own promises", ("L1",)),
)
_GROUP_OF = {}
for _g, _why, _laws in LAW_GROUPS:
    for _l in _laws:
        _GROUP_OF[_l] = _g


def group_of(law: str) -> str:
    law = str(law)
    if law in _GROUP_OF:
        return _GROUP_OF[law]
    # L7b2 / L13a style suffixes fall back to their family
    for n in range(len(law), 1, -1):
        if law[:n] in _GROUP_OF:
            return _GROUP_OF[law[:n]]
    return "other"


# The two commands the desk PRINTS and does not run (R8, §9.6).
NOT_OUR_VERDICT = (
    {"what": "the render", "cmd": ".venv\\Scripts\\python.exe "
     "logs/gate/wire_harness/wire_gate.py <song>"},
    {"what": "the room", "cmd": "logs/gate/gate9_harness/run_real9.sh"},
)


# ══════════════════════════════════════════════════════════════════════
# Loading a document — always through a scratch path (§3.2)
# ══════════════════════════════════════════════════════════════════════
class Loaded:
    """A `TimecodeShow` plus everything the desk asked for while it had it."""

    __slots__ = ("show", "warns", "laws", "path", "scratch", "ms")

    def __init__(self, show, warns, laws, path, scratch, ms) -> None:
        self.show = show
        self.warns = list(warns or ())
        self.laws = laws
        self.path = path          # the REAL show file this document is
        self.scratch = scratch    # the throwaway the loader actually read
        self.ms = ms

    def chips(self) -> dict:
        return chips(self.show, self.path)


def _quiet(fn, *a, **kw):
    """The engine narrates on stdout; the desk is a server."""
    buf = io.StringIO()
    with redirect_stdout(buf), redirect_stderr(buf):
        return fn(*a, **kw)


def load_document(obj: dict, key: str, *, newline: str = "\n",
                  expectations: str = "cache", laws: bool = True,
                  real_path=None) -> Loaded:
    """Validate an IN-MEMORY document.

    `tc.load_show()` takes a path, so the document is written to a scratch
    file BESIDE the show file — `load_show` finds the annex, the gesture
    registry and the anchors sidecar relative to its own directory, and a
    temp file in %TEMP% would silently validate a show with no lanes and no
    gestures (§3.2). The scratch path is never the real show file, so an
    intermediate keystroke can never become the armed artifact.
    """
    t0 = time.perf_counter()
    scratch = showio.write_scratch(obj, key, newline)
    try:
        if laws:
            show, warns = _quiet(tc.validate_file, str(scratch))
            report = show.laws
        else:
            show = _quiet(tc.load_show, str(scratch),
                          expectations=expectations)
            warns, report = [], None
    except tc.TimecodeError as e:
        raise EngineRefused(str(e).replace(str(scratch), key), kind="timecode",
                            extra={"engine": "show.timecode"}) from None
    finally:
        showio.clear_scratch(scratch)
    real = Path(real_path) if real_path else paths.show_path(key)
    return Loaded(show, warns, report, real, scratch,
                  (time.perf_counter() - t0) * 1000.0)


def load_file(path, *, laws: bool = True, build: bool = False) -> Loaded:
    """Validate a file ON DISK, exactly as the CLI does."""
    p = Path(path)
    if not p.exists():
        raise NotFound("%s: no such show file" % paths.rel(p))
    t0 = time.perf_counter()
    try:
        if laws:
            show, warns = _quiet(tc.validate_file, str(p), build=build)
            report = show.laws
        else:
            show = _quiet(tc.load_show, str(p),
                          expectations="build" if build else "cache")
            warns, report = [], None
    except tc.TimecodeError as e:
        raise EngineRefused(str(e), kind="timecode") from None
    return Loaded(show, warns, report, p, None,
                  (time.perf_counter() - t0) * 1000.0)


# ══════════════════════════════════════════════════════════════════════
# The structured law report
# ══════════════════════════════════════════════════════════════════════
def law_json(report, show=None) -> dict:
    """`LawReport.as_json()` plus the author-facing grouping, the
    known-explained annotations and the row key the UI selects on.

    `detail` is copied VERBATIM. Nothing here parses it.
    """
    if report is None:
        return {"ready": None, "rows": [], "failed": 0, "warned": 0,
                "reason": "laws not computed"}
    base = report.as_json()
    rows = []
    for r in base.get("rows", ()):
        verdict = ("pass" if r["ok"]
                   else ("fail" if r["severity"] == "error" else "warn"))
        if r["ok"] and r["severity"] == "info":
            verdict = "info"
        row = dict(r)
        row["verdict"] = verdict
        row["group"] = group_of(r["law"])
        row["key"] = "%s|%s" % (r["law"], r["name"])
        note = annotate(r["law"], r["name"])
        if note and verdict in ("fail", "warn"):
            row["note"] = note
        rows.append(row)
    out = dict(base)
    out["rows"] = rows
    out["groups"] = [{"id": g, "why": why,
                      "failed": sum(1 for r in rows
                                    if r["group"] == g
                                    and r["verdict"] == "fail"),
                      "warned": sum(1 for r in rows
                                    if r["group"] == g
                                    and r["verdict"] == "warn"),
                      "rows": sum(1 for r in rows if r["group"] == g)}
                     for g, why, _ in LAW_GROUPS]
    out["not_our_verdict"] = list(NOT_OUR_VERDICT)
    if show is not None:
        out["authority"] = show.authority
        out["enforced"] = (show.authority == "exclusive"
                           and bool(getattr(cfg, "TIMECODE_LAWS_ENFORCE",
                                            True)))
    return out


def warnings_json(warns) -> list:
    """`validate_file()`'s warning list, split into the three kinds an
    author reads completely differently.

    `validate_file` returns one flat list of strings and the desk must not
    parse them for MEANING (that is what `law_json` is for). It classifies
    them only for GROUPING, on the two prefixes the function itself writes:

      offgrid   "cue N 'label': OFF-GRID at ..." — an authoring DECISION,
                not a fault. Overthinker alone carries 800 of them, and
                burying the real warnings under that list is how a report
                stops being read.
      law       a re-statement of a law row, which the law rail already
                shows properly. Grouped so the rail stays the one place.
      warn      everything else: an unknown name, a refused pose, an
                annex cross-check.
    """
    out = []
    for w in warns or ():
        s = str(w)
        if "OFF-GRID" in s:
            kind = "offgrid"
        elif "[FAIL]" in s or "[warn]" in s:
            kind = "law"
        else:
            kind = "warn"
        out.append({"text": s, "kind": kind})
    return out


# ══════════════════════════════════════════════════════════════════════
# The header chips (§4.5.5) — five numbers that have each cost a gate
# ══════════════════════════════════════════════════════════════════════
def coverage_chip(show) -> dict:
    """"With `confirm_n` N the hard lock cannot arm before T, so X of Y cues
    (Z %) never fire on a fresh play." The single most important number in
    the app: a show that arms at 27 s has silently thrown away its intro.
    """
    anchors = list(show.anchors)
    n = int(show.confirm_n)
    if not anchors or n <= 0 or n > len(anchors):
        return {"ok": False, "arm_s": None,
                "detail": "confirm_n %d against %d anchor(s)"
                          % (n, len(anchors))}
    arm = float(anchors[n - 1].t)
    cues = [c for c in show.source_cues if not c.expanded]
    lost = [c for c in cues if c.t_s < arm]
    frac = (len(lost) / float(len(cues))) if cues else 0.0
    return {"ok": frac <= 0.10, "arm_s": round(arm, 3),
            "confirm_n": n, "anchors": len(anchors),
            "cues": len(cues), "never_fire": len(lost),
            "pct": round(100.0 * frac, 1),
            "detail": "with confirm_n %d the hard lock cannot arm before "
                      "%.3f s, so %d of %d authored cues (%.1f %%) never fire "
                      "on a fresh play"
                      % (n, arm, len(lost), len(cues), 100.0 * frac)}


_KEY_DB_TRIED = [False]


def key_chip(show) -> dict:
    """resolved / authored / UNRESOLVED. A WAV absent from
    `songbrain/db.npz` is not poorly recognised, it is ABSENT, and not one
    authored cue can fire."""
    if not show.key and not show.key_db:
        # `resolve_song_keys` is what `load_registry()` runs at boot; a
        # show loaded on its own has never been through it, so the chip
        # would say UNRESOLVED on a WAV that is indexed. Never fatal.
        try:
            _quiet(tc.resolve_song_keys, [show])
        except Exception:                                  # noqa: BLE001
            pass
    src = show.key_source
    return {"ok": bool(show.key), "key": show.key or "",
            "source": src or "unresolved",
            "db": show.key_db or "",
            "detail": ("content key %r (%s)" % (show.key, src) if show.key
                       else "NO content key — this WAV is not in "
                            "songbrain/db.npz. It is not poorly recognised, "
                            "it is absent, and not one authored cue can "
                            "fire."),
            "fix": "" if show.key else
                   ".venv\\Scripts\\python.exe -m songbrain.build_db"}


def anchors_chip(show, real_path=None) -> dict:
    """fresh / STALE. A stale `.anchors.npz` means the show never reaches
    LOCKED_HARD and NOTHING fires at all."""
    p = Path(real_path or show.path)
    side = Path(str(p).replace(paths.SHOW_SUFFIX, paths.ANCHORS_SUFFIX))
    exp = show.expectations
    if exp is None:
        return {"ok": False, "state": "missing",
                "detail": "no anchor expectations cached — the show can "
                          "never reach LOCKED_HARD and not one cue fires",
                "fix": ".venv\\Scripts\\python.exe -m show.timecode "
                       "precompute %s" % paths.rel(p)}
    stale = side.exists() and p.exists() \
        and side.stat().st_mtime < p.stat().st_mtime
    weak = float(getattr(cfg, "TIMECODE_ANCHOR_WEAK_RIVAL", 0.84))
    amb = []
    for i, a in enumerate(show.anchors):
        j = exp.index_of(a.t)
        if j >= 0 and float(exp.rival[j]) > weak:
            amb.append({"i": i, "t": round(float(a.t), 3),
                        "rival": round(float(exp.rival[j]), 3)})
    return {"ok": not stale, "state": "stale" if stale else "fresh",
            "source": getattr(exp, "source", ""),
            "anchors": len(show.anchors), "ambiguous": amb,
            "detail": ("the .anchors.npz sidecar is OLDER than the show file"
                       if stale else
                       "%d anchors from %s" % (len(show.anchors),
                                               getattr(exp, "source", "?"))),
            "fix": (".venv\\Scripts\\python.exe -m show.timecode precompute "
                    "%s" % paths.rel(p)) if stale else ""}


def annex_chip(show, real_path=None) -> dict:
    p = Path(real_path or show.path).parent / (str(show.lanes_file or ""))
    have = bool(show.lanes_file) and p.exists()
    lanes = {k: len(v) for k, v in (show.lanes or {}).items()
             if isinstance(v, (list, tuple))}
    return {"ok": have, "file": show.lanes_file or "",
            "lanes": lanes,
            "detail": ("%s: %s" % (show.lanes_file,
                                   ", ".join("%s %d" % (k, n)
                                             for k, n in sorted(lanes.items()))
                                   or "no onset lanes")
                       if have else
                       "no verified annex beside the show file — "
                       "CHOREO_PROCESS §1.3: no annex, no timeline")}


def wire_chip() -> dict:
    """The last `logs/gate/wire_metrics.json` WITH ITS DATE and a staleness
    warning. The desk's own preview never certifies a show (R8)."""
    p = paths.GATE / "wire_metrics.json"
    if not p.exists():
        return {"ok": False, "state": "never",
                "detail": "no logs/gate/wire_metrics.json — the render has "
                          "never been gated on this machine",
                "cmd": NOT_OUR_VERDICT[0]["cmd"]}
    age_d = (time.time() - p.stat().st_mtime) / 86400.0
    return {"ok": age_d < 7.0, "state": "stale" if age_d >= 7.0 else "fresh",
            "age_days": round(age_d, 1),
            "mtime": p.stat().st_mtime,
            "detail": "logs/gate/wire_metrics.json is %.1f day(s) old"
                      % age_d,
            "cmd": NOT_OUR_VERDICT[0]["cmd"]}


def chips(show, real_path=None) -> dict:
    """The five header chips (§4.5.5), each of which has cost a gate.

    `real_path` is the show file the document belongs to. It matters:
    staleness is a comparison of two mtimes, and the document the laws ran
    on is a scratch copy written one millisecond ago.
    """
    return {"coverage": coverage_chip(show), "content_key": key_chip(show),
            "anchors": anchors_chip(show, real_path),
            "annex": annex_chip(show, real_path), "wire": wire_chip()}


# ══════════════════════════════════════════════════════════════════════
# The answered/unanswered overlay (§4.2.5) — L5, made visible while you
# author instead of after
# ══════════════════════════════════════════════════════════════════════
def onset_answers(show) -> dict:
    """Per onset: is there a counted laser event within ±1/32 of it?

    This asks the ENGINE for both halves — `tc._Laws(show).count_laser` is
    the same event partition L5 counts on, and the tolerance is the same
    `beat_s / 8` the L5 row names in its own title. `tests/
    test_lightdesk_io.py` group 2 asserts the aggregate against the number
    in L5's own detail string, so a divergence is a test failure and not a
    silently wrong overlay.
    """
    laws = tc._Laws(show)                                   # noqa: SLF001
    times = sorted(e.t_s for e in laws.count_laser)
    tol = show.beat_s / 8.0
    drops = [s for s in show.sections if s.is_drop]
    import bisect
    out = {"tol_s": round(tol, 6), "lanes": {},
           "counted_lanes": ["kick", "snare", "wub"],
           "counted_in": "drop sections only (L5)"}
    for lane, onsets in (show.lanes or {}).items():
        rows = []
        for t in onsets or ():
            if not isinstance(t, (int, float)):
                continue
            j = bisect.bisect_left(times, t - tol)
            hit = j < len(times) and abs(times[j] - t) <= tol
            rows.append([round(float(t), 4), 1 if hit else 0,
                         1 if any(d.covers(t) for d in drops) else 0])
        n_counted = sum(1 for r in rows if r[2])
        out["lanes"][lane] = {
            "n": len(rows), "answered": sum(1 for r in rows if r[1]),
            "in_drops": n_counted,
            "answered_in_drops": sum(1 for r in rows if r[1] and r[2]),
            "onsets": rows}
    counted = [r for k in ("kick", "snare", "wub")
               for r in out["lanes"].get(k, {}).get("onsets", ()) if r[2]]
    out["l5_total"] = len(counted)
    out["l5_answered"] = sum(1 for r in counted if r[1])
    out["l5_floor"] = float(getattr(cfg, "TIMECODE_LAW_ONSET_ANSWER", 0.90))
    return out


# ══════════════════════════════════════════════════════════════════════
# expand / precompute / cuesheet — the CLI verbs, in process
# ══════════════════════════════════════════════════════════════════════
def write_expanded(path) -> dict:
    """`python -m show.timecode expand` on a REAL path (never a scratch
    file: the expansion is the artefact the whole gate agrees on)."""
    p = Path(path)
    show = load_file(p, laws=False).show
    out = _quiet(tc.write_expanded, show)
    las = [e for e in show.expanded if e.track == "lasers"]
    by_dim: dict = {}
    for e in las:
        by_dim[e.dim] = by_dim.get(e.dim, 0) + 1
    return {"ok": True, "path": paths.rel(out) if out else "",
            "source_cues": len(show.source_cues),
            "events": len(show.expanded), "dispatched": len(show.cues),
            "lasers": len(las), "by_dim": by_dim,
            "detail": "%d authored cue(s) -> %d event(s), %d dispatched"
                      % (len(show.source_cues), len(show.expanded),
                         len(show.cues))}


def precompute(path) -> dict:
    """`python -m show.timecode precompute` — measure the anchors from the
    WAV and write the `.anchors.npz` sidecar. Minutes are possible; the
    route runs it as a job."""
    p = Path(path)
    ld = load_file(p, laws=False, build=True)
    exp = ld.show.expectations
    if exp is None:
        return {"ok": False, "detail": "precompute produced no expectations "
                                       "— the source WAV could not be read"}
    return {"ok": True, "anchors": len(ld.show.anchors),
            "source": getattr(exp, "source", ""),
            "detail": "%d anchors from %s" % (len(ld.show.anchors),
                                              getattr(exp, "source", "?")),
            "ms": round(ld.ms, 1)}


def cue_sheet(path) -> str:
    ld = load_file(path, laws=True)
    return _quiet(tc.cue_sheet_md, ld.show, ld.warns)


# ══════════════════════════════════════════════════════════════════════
# The debounced cache — one law pass per document sha (§4.5.1)
# ══════════════════════════════════════════════════════════════════════
class LawCache:
    """Keyed by the document's sha, so a keystroke that lands on a document
    already validated costs nothing and an undo is instant."""

    def __init__(self, cap: int = 8) -> None:
        self.cap = int(cap)
        self._d: dict = {}
        self._order: list = []

    def get(self, sha: str):
        return self._d.get(sha)

    def put(self, sha: str, value) -> None:
        if sha in self._d:
            self._order.remove(sha)
        self._d[sha] = value
        self._order.append(sha)
        while len(self._order) > self.cap:
            self._d.pop(self._order.pop(0), None)

    def clear(self) -> None:
        self._d.clear()
        self._order.clear()
