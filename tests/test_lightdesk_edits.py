"""
tests/test_lightdesk_edits.py — the edit operations (LIGHTDESK.md §9.1,
R14, R15).

Plain stdlib script, house doctrine: no pytest, no sockets, no realtime
sleeps.

  group 1  A5 — every operation, applied to every shipped show, produces a
           document `tc.load_show()` accepts.
  group 2  A6 — an operation that would produce an illegal document leaves
           the document BYTE-IDENTICAL and returns the loader's own message.
           Asserted on the bytes, not on a flag: "the document is not
           touched" is the promise, and only a byte comparison keeps it.
  group 3  undo of every operation restores the document byte-identically,
           and redo re-applies it byte-identically.
  group 4  `lane.set_steps` round-trips through `tc.parse_steps()`, and a
           step string that does not fill its `grid x len_bars` window is
           refused with the loader's own sentence.
  group 5  the REFUSALS the interaction model owes: no grid editor, no
           `allow_unverified`, no ripple edit (the typed shift is the safe
           replacement), and an unknown operation name.

Run:  .venv\\Scripts\\python.exe tests\\test_lightdesk_edits.py
"""
from __future__ import annotations

import copy
import json
import logging
import os
import shutil
import sys
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

logging.disable(logging.CRITICAL)

from lightdesk import paths                                   # noqa: E402
from lightdesk.engine import showio, validate                 # noqa: E402
from lightdesk.errors import DeskError, EngineRefused         # noqa: E402
from lightdesk.model import edits, project as proj            # noqa: E402

import show.timecode as tc                                    # noqa: E402

TMP = "_ldtest_"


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
        for msg in self.fails[:8]:
            print("        %s" % msg)
        if len(self.fails) > 8:
            print("        ... and %d more" % (len(self.fails) - 8))
        return not self.fails


def shipped() -> list:
    return sorted(p for p in paths.SHOWS.glob("*" + paths.SHOW_SUFFIX)
                  if not p.name.startswith("_"))


def sandbox(src: Path) -> str:
    key = TMP + src.name[: -len(paths.SHOW_SUFFIX)]
    shutil.copyfile(str(src), str(paths.show_path(key)))
    anc = Path(str(src).replace(paths.SHOW_SUFFIX, paths.ANCHORS_SUFFIX))
    if anc.exists():
        shutil.copyfile(str(anc),
                        str(paths.show_path(key)).replace(
                            paths.SHOW_SUFFIX, paths.ANCHORS_SUFFIX))
    return key


def cleanup() -> None:
    for pat in (TMP + "*", "_ld_scratch_*"):
        for p in paths.SHOWS.glob(pat):
            try:
                p.unlink()
            except OSError:
                pass
    for p in paths.DESK_LOGS.glob(TMP.lstrip("_") + "*"):
        try:
            p.unlink()
        except OSError:
            pass


def find(raw: dict, track: str, action: str, need_param: str = "") -> int:
    for i, c in enumerate(raw.get("cues") or []):
        if c.get("track") == track and c.get("action") == action:
            if not need_param or need_param in (c.get("params") or {}):
                return i
    return -1


def find_pattern_lane(raw: dict, want: str = "") -> tuple:
    """(cue index, lane name) for a pattern cue with a steps lane. `want`
    picks a specific lane: the pattern (CH4/CH5 token) lane behaves
    completely differently from a dim lane, and a test that means one and
    gets the other proves nothing."""
    for i, c in enumerate(raw.get("cues") or []):
        if c.get("action") != "pattern":
            continue
        lanes = (c.get("params") or {}).get("lanes") or {}
        for name, row in lanes.items():
            if want and name != want:
                continue
            if isinstance(row, dict) and isinstance(row.get("steps"),
                                                    (str, list)):
                return i, name
    return -1, ""


def all_ops(raw: dict, grid: dict) -> list:
    """(name, [records]) per operation R14 names, aimed at cues this show
    actually has. A few entries are PAIRS, because the grammar refuses the
    op on its own for a good reason: `sections` is a PARTITION, so the only
    legal `section.add` is one that fills a gap, and removing a section is
    how a gap is made."""
    out = []
    i_any = 0
    i_state = find(raw, "lasers", "state")
    i_gest = find(raw, "lasers", "gesture")
    i_pat, lane = find_pattern_lane(raw)
    n = len(raw.get("cues") or [])
    out.append(("cue.add", [{"op": "cue.add", "args": {"i": n, "cue": {
        "at": {"bar": 1, "beat16": 0}, "label": "test add",
        "track": "lasers", "action": "dim", "params": {"level": 1.0}}}}]))
    out.append(("cue.remove", [{"op": "cue.remove",
                                "args": {"i": n - 1}}]))
    out.append(("cue.move", [{"op": "cue.move",
                              "args": {"i": i_any,
                                       "to": {"bar": 0, "beat16": 2}}}]))
    out.append(("cue.move", [{"op": "cue.move",
                              "args": {"i": i_any,
                                       "to": {"t_s": 1.234}}}]))
    out.append(("cue.set_label", [{"op": "cue.set_label",
                                   "args": {"i": i_any,
                                            "label": "test label"}}]))
    out.append(("cue.set_section", [{"op": "cue.set_section",
                                     "args": {"i": i_any,
                                              "section": None}}]))
    out.append(("cue.set_dur", [{"op": "cue.set_dur",
                                 "args": {"i": i_any, "dur": None}}]))
    if i_state >= 0:
        out.append(("cue.set_param", [{"op": "cue.set_param",
                                       "args": {"i": i_state, "key": "size",
                                                "value": 0.42}}]))
        out.append(("state.set_dim", [{"op": "state.set_dim",
                                       "args": {"i": i_state, "dim": "y",
                                                "value": 0.7}}]))
    if i_gest >= 0:
        g = raw["cues"][i_gest]["params"]
        kind = str(g.get("kind", ""))
        reg = tc.gesture_registry(paths.SHOWS).get(kind) or {}
        reads = list(reg.get("reads") or ())
        if reads:
            k = reads[0]
            v = (reg.get("defaults") or {}).get(k)
            out.append(("gesture.set_param",
                        [{"op": "gesture.set_param",
                          "args": {"i": i_gest, "key": k, "value": v}}]))
    if i_pat >= 0:
        row = raw["cues"][i_pat]["params"]["lanes"][lane]
        steps = row["steps"]
        body = ("|".join(steps) if isinstance(steps, (list, tuple))
                else steps)
        out.append(("lane.set_steps",
                    [{"op": "lane.set_steps",
                      "args": {"i": i_pat, "lane": lane, "steps": body}}]))
        out.append(("lane.set_field",
                    [{"op": "lane.set_field",
                      "args": {"i": i_pat, "lane": lane, "key": "unit",
                               "value": "both"}}]))
    secs = raw.get("sections") or []
    if secs:
        out.append(("section.edit", [{"op": "section.edit",
                                      "args": {"i": 0,
                                               "patch": {"note": "test"}}}]))
        last = len(secs) - 1
        out.append(("section.remove", [{"op": "section.remove",
                                        "args": {"i": last}}]))
        out.append(("section.add",
                    [{"op": "section.remove", "args": {"i": last}},
                     {"op": "section.add",
                      "args": {"i": last,
                               "section": copy.deepcopy(secs[last])}}]))
    out.append(("header.set",
                [{"op": "header.set",
                  "args": {"key": "notes",
                           "value": str(raw.get("notes", "")) + " (t)"}}]))
    out.append(("selection.shift",
                [{"op": "selection.shift",
                  "args": {"i": [i_any], "dt_s": 0.025, "grid": grid}}]))
    return out


# ══════════════════════════════════════════════════════════════════════
def group_1(g: Group) -> None:
    """A5 — every operation on every shipped show still loads."""
    covered = set()
    for src in shipped():
        key = sandbox(src)
        try:
            p = proj.Project(key)
            base = showio.dumps(p.raw, p.newline)
            grid = {"bpm": p.header()["grid"]["bpm"],
                    "downbeat0_s": p.header()["grid"]["downbeat0_s"],
                    "bpb": p.header()["grid"]["beats_per_bar"]}
            for name, records in all_ops(p.raw, grid):
                covered.add(name)
                fresh = proj.Project(key)
                try:
                    fresh.edit(records)
                except DeskError as e:
                    g.check(False, "%s: %s refused on a legal document: %s"
                                   % (src.name, name, str(e)[:160]))
                    continue
                try:
                    validate.load_document(fresh.raw, key,
                                           newline=fresh.newline, laws=False,
                                           real_path=fresh.path)
                    g.check(True, "")
                except EngineRefused as e:
                    g.check(False, "%s: %s produced a document the loader "
                                   "refuses: %s" % (src.name, name,
                                                    str(e)[:200]))
            g.check(showio.dumps(p.raw, p.newline) == base,
                    "%s: the untouched project changed during the sweep"
                    % src.name)
        finally:
            cleanup()
    for name in edits.OPS:
        g.check(name in covered,
                "operation %r was never exercised by the sweep" % name)


def group_2(g: Group) -> None:
    """A6 — an illegal result leaves the document byte-identical."""
    src = paths.SHOWS / "inzo_overthinker.timecode.json"
    key = sandbox(src)
    try:
        p = proj.Project(key)
        cases = [
            # a pattern token that is not a bench-table name. It has to be
            # the pattern lane: a dim lane's tokens are not CH4/CH5 names
            # and the loader is right not to price them as such.
            ("lane.set_field", lambda: {
                "i": find_pattern_lane(p.raw, "pattern")[0],
                "lane": find_pattern_lane(p.raw, "pattern")[1],
                "key": "tokens", "value": {"x": "not_a_real_shape"}}),
            # a step string that does not fill its window
            ("lane.set_steps", lambda: {
                "i": find_pattern_lane(p.raw)[0],
                "lane": find_pattern_lane(p.raw)[1], "steps": "x"}),
            # a lasers.state param the grammar does not have
            ("cue.set_param", lambda: {
                "i": find(p.raw, "lasers", "state"), "key": "brightness",
                "value": 0.5}),
            # a symmetry that is not one of the seven
            ("cue.set_param", lambda: {
                "i": find(p.raw, "lasers", "state"), "key": "symmetry",
                "value": "sideways"}),
            # a cue on a track that does not exist
            ("cue.add", lambda: {
                "i": 0, "cue": {"at": {"bar": 0, "beat16": 0},
                                "label": "no such track",
                                "track": "smoke_machine", "action": "on",
                                "params": {}}}),
            # a grid the loader will not accept
            ("header.set", lambda: {"key": "duration_s", "value": -5.0}),
        ]
        for name, mk in cases:
            args = mk()
            if args.get("i", 0) < 0:
                continue
            # snapshot PER CASE: "the document is not touched" is a promise
            # about each refusal, and a cascade would hide which one broke.
            before = showio.dumps(p.raw, p.newline)
            try:
                p.edit([{"op": name, "args": args}])
                g.check(False, "%s with %r was ACCEPTED"
                               % (name, json.dumps(args)[:90]))
            except DeskError as e:
                g.check(showio.dumps(p.raw, p.newline) == before,
                        "%s: the document changed although the operation "
                        "was refused" % name)
                g.check(len(str(e)) > 20,
                        "%s: refused with an empty message" % name)
                g.check("lightdesk" not in str(e).lower()
                        or "scratch" not in str(e).lower(),
                        "%s: the refusal leaked the scratch path: %s"
                        % (name, str(e)[:120]))
        g.check(not p.undo.can_undo(),
                "a refused operation was pushed onto the undo stack")
    finally:
        cleanup()


def group_3(g: Group) -> None:
    """Undo restores the document byte-identically; redo re-applies it."""
    src = paths.SHOWS / "inzo_overthinker.timecode.json"
    key = sandbox(src)
    try:
        p = proj.Project(key)
        grid = {"bpm": p.header()["grid"]["bpm"],
                "downbeat0_s": p.header()["grid"]["downbeat0_s"],
                "bpb": p.header()["grid"]["beats_per_bar"]}
        for name, records in all_ops(p.raw, grid):
            fresh = proj.Project(key)
            before = showio.dumps(fresh.raw, fresh.newline)
            try:
                fresh.edit(records)
            except DeskError:
                continue
            after = showio.dumps(fresh.raw, fresh.newline)
            fresh.undo_one()
            g.check(showio.dumps(fresh.raw, fresh.newline) == before,
                    "undo of %s did not restore the document byte-identically"
                    % name)
            fresh.redo_one()
            g.check(showio.dumps(fresh.raw, fresh.newline) == after,
                    "redo of %s did not re-apply it byte-identically" % name)
        # the history is NAMED
        fresh = proj.Project(key)
        i = find(fresh.raw, "lasers", "state", "size")
        fresh.edit([{"op": "state.set_dim",
                     "args": {"i": i, "dim": "size", "value": 0.42}}])
        h = fresh.undo.as_json()
        g.check(h["undo"] and "size" in h["undo"][-1]["label"],
                "the undo entry is not named after what it did: %s" % h)
        g.check(h["cap"] == 500, "the undo stack cap is %s, expected 500"
                                 % h["cap"])
    finally:
        cleanup()


def group_4(g: Group) -> None:
    """`lane.set_steps` round-trips through `tc.parse_steps()`."""
    src = paths.SHOWS / "inzo_overthinker.timecode.json"
    key = sandbox(src)
    try:
        p = proj.Project(key)
        i, lane = find_pattern_lane(p.raw)
        g.check(i >= 0, "no pattern cue with a steps lane in the show")
        if i < 0:
            return
        params = p.raw["cues"][i]["params"]
        row = params["lanes"][lane]
        grid = params.get("grid", 16)
        grid = grid if isinstance(grid, int) else 16
        len_bars = float(params.get("len_bars", 1.0))
        steps = row["steps"]
        body = tc.parse_steps(steps, grid, len_bars, "lane %s" % lane,
                              "test")
        g.check(len(body) == int(round(grid * len_bars)),
                "parse_steps returned %d chars for a %g-step window"
                % (len(body), grid * len_bars))

        # the grid and the string are ONE value, edited from either side
        p.edit([{"op": "lane.set_steps",
                 "args": {"i": i, "lane": lane, "steps": body}}])
        again = p.raw["cues"][i]["params"]["lanes"][lane]["steps"]
        g.check(tc.parse_steps(again, grid, len_bars, "lane", "test")
                == body,
                "a step string set from the text field did not round-trip")

        # a short string is a LOAD ERROR, and the message is the loader's
        try:
            p.edit([{"op": "lane.set_steps",
                     "args": {"i": i, "lane": lane, "steps": body[:-1]}}])
            g.check(False, "a step string one character short was accepted")
        except EngineRefused as e:
            g.check("steps but grid" in str(e) or "has %d steps"
                    % (len(body) - 1) in str(e),
                    "the short-string refusal is not the loader's own "
                    "message: %s" % str(e)[:200])

        # a lane the grammar does not have for this track
        try:
            p.edit([{"op": "lane.set_field",
                     "args": {"i": i, "lane": "not_a_lane", "key": "unit",
                              "value": "both"}}])
            g.check(False, "an unknown lane name was accepted")
        except DeskError as e:
            g.check("no lane" in str(e) or "not a" in str(e),
                    "unknown lane refused with: %s" % str(e)[:140])
    finally:
        cleanup()


def group_5(g: Group) -> None:
    """The refusals the interaction model owes (§4.3.7, R5, R14)."""
    src = paths.SHOWS / "inzo_overthinker.timecode.json"
    key = sandbox(src)
    try:
        p = proj.Project(key)
        before = showio.dumps(p.raw, p.newline)

        # NO GRID EDITOR, and the refusal cites why
        try:
            p.edit([{"op": "header.set",
                     "args": {"key": "grid", "value": {"bpm": 128.0,
                                                       "constant": True}}}])
            g.check(False, "the grid was editable — there is no grid editor "
                           "and no tempo detection (§4.3.7)")
        except DeskError as e:
            g.check("annex" in str(e),
                    "the grid refusal does not point at the annex: %s"
                    % str(e)[:140])

        # allow_unverified is not settable (R5)
        try:
            p.edit([{"op": "header.set",
                     "args": {"key": "allow_unverified", "value": True}}])
            g.check(False, "R5: allow_unverified was settable")
        except DeskError as e:
            g.check("R5" in str(e), "the allow_unverified refusal does not "
                                    "cite R5: %s" % str(e)[:140])

        # cues and sections are not editable as a blob
        for key_name in ("cues", "sections"):
            try:
                p.edit([{"op": "header.set",
                         "args": {"key": key_name, "value": []}}])
                g.check(False, "%s was writable as a blob" % key_name)
            except DeskError:
                g.check(True, "")

        # an unknown operation name
        try:
            p.edit([{"op": "cue.ripple", "args": {"dt_s": 1.0}}])
            g.check(False, "an unknown operation was accepted")
        except DeskError as e:
            g.check("unknown operation" in str(e),
                    "unknown op refused with: %s" % str(e)[:140])

        # the typed shift IS available, and it writes t_s (never re-snaps)
        i = find(p.raw, "lasers", "state")
        grid = {"bpm": p.header()["grid"]["bpm"],
                "downbeat0_s": p.header()["grid"]["downbeat0_s"],
                "bpb": p.header()["grid"]["beats_per_bar"]}
        p.edit([{"op": "selection.shift",
                 "args": {"i": [i], "dt_s": -0.025, "grid": grid}}])
        g.check("t_s" in p.raw["cues"][i]["at"],
                "a typed shift did not write t_s — a shifted cue must be "
                "off-grid, never silently re-snapped")
        p.undo_one()
        g.check(showio.dumps(p.raw, p.newline) == before,
                "the refusals or the shift left the document changed")
    finally:
        cleanup()


def main() -> int:
    groups = [Group(1, "A5: every op on every shipped show still loads"),
              Group(2, "A6: an illegal op leaves the document untouched"),
              Group(3, "undo/redo are byte-identical, and named"),
              Group(4, "lane.set_steps round-trips through parse_steps()"),
              Group(5, "the refusals: no grid editor, no ripple, no R5")]
    cleanup()
    try:
        group_1(groups[0])
        group_2(groups[1])
        group_3(groups[2])
        group_4(groups[3])
        group_5(groups[4])
    finally:
        cleanup()
    ok = True
    for grp in groups:
        ok = grp.report() and ok
    print("RESULT: %s" % ("ALL GREEN" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
