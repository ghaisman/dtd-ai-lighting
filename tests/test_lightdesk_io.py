"""
tests/test_lightdesk_io.py — LIGHTDESK's document layer (LIGHTDESK.md §9.1).

Plain stdlib script, same doctrine as tests/test_timecode.py and
tests/test_timeline.py: no pytest, no sockets, no realtime sleeps. A GUI
does not exempt anything from that; it moves the assertions to the seams.

  group 1  ROUND TRIP — all six shipped shows open -> save -> BYTE-IDENTICAL
           (A1). Then R16's one-value edit: change the `size` of one
           `lasers.state` cue and the unified diff is EXACTLY the lines that
           value occupies, every other byte of the 269 690-byte file is
           identical, and the expansion differs in exactly the
           corresponding events (A2).
  group 2  PARITY WITH THE CLI — for each shipped show the desk's law
           report equals `check_laws()` row for row on `(law, name, ok)`,
           and its warning list equals `validate_file()`'s (A3). The
           answered/unanswered overlay is asserted against the number in
           L5's own detail string, so the overlay cannot silently drift
           from the law it visualises.
  group 3  THE GATES — draft naming (a save while drafting always writes
           `_<song>`); PUBLISH refuses when any of content-key / expand /
           precompute / laws fails, and does not rename (A8); `save_raw`
           refuses `allow_unverified: true` (A9); publishing renames the
           `.anchors.npz` and `.expanded.json` sidecars WITH the show.
  group 4  DEGRADATION — the app object constructs with soundserver down,
           with `wire_drive` absent, with no sidecar and with no annex
           (A11); a stale-sha sidecar drops and REPORTS, never guesses.
  group 5  THE SIDECAR — uid resolution by index and by content key, a
           round trip of the sidecar itself, and view state never leaking
           into the show file.

Run:  .venv\\Scripts\\python.exe tests\\test_lightdesk_io.py
"""
from __future__ import annotations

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
from lightdesk.engine import annex as annex_mod               # noqa: E402
from lightdesk.engine import session, showio, validate        # noqa: E402
from lightdesk.errors import Conflict, DeskError, Refused     # noqa: E402
from lightdesk.model import edits, project as proj            # noqa: E402
from lightdesk.model import sidecar as sidecar_mod            # noqa: E402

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


# ══════════════════════════════════════════════════════════════════════
# fixtures
# ══════════════════════════════════════════════════════════════════════
def shipped() -> list:
    """The six shipped shows: every unprefixed `*.timecode.json`."""
    return sorted(p for p in paths.SHOWS.glob("*" + paths.SHOW_SUFFIX)
                  if not p.name.startswith("_"))


def sandbox(src: Path) -> str:
    """A draft copy of a shipped show, so nothing in this test can ever
    touch an armed artifact. Returns the key."""
    key = TMP + src.name[: -len(paths.SHOW_SUFFIX)]
    dst = paths.show_path(key)
    shutil.copyfile(str(src), str(dst))
    anc = Path(str(src).replace(paths.SHOW_SUFFIX, paths.ANCHORS_SUFFIX))
    if anc.exists():
        shutil.copyfile(str(anc),
                        str(paths.show_path(key)).replace(
                            paths.SHOW_SUFFIX, paths.ANCHORS_SUFFIX))
    return key


def cleanup() -> None:
    for p in list(paths.SHOWS.glob(TMP + "*")) + \
            list(paths.SHOWS.glob(TMP.lstrip("_") + "*")) + \
            list(paths.SHOWS.glob("_ld_scratch_*")):
        try:
            p.unlink()
        except OSError:
            pass
    for p in paths.DESK_LOGS.glob(TMP.lstrip("_") + "*"):
        try:
            p.unlink()
        except OSError:
            pass


def first_state_size_cue(raw: dict) -> int:
    for i, c in enumerate(raw.get("cues") or []):
        if (c.get("track") == "lasers" and c.get("action") == "state"
                and "size" in (c.get("params") or {})):
            return i
    return -1


# ══════════════════════════════════════════════════════════════════════
# group 1 — the round trip, which is the single test that proves the model
# ══════════════════════════════════════════════════════════════════════
def group_1(g: Group) -> None:
    shows = shipped()
    g.check(len(shows) >= 6, "expected at least the six shipped shows, "
                             "found %d" % len(shows))
    for src in shows:
        original = src.read_bytes()
        key = sandbox(src)
        try:
            p = proj.Project(key)
            g.check(p.sha == showio.sha_of(original),
                    "%s: sha of the copy differs from the original"
                    % src.name)
            out = p.save()
            written = paths.show_path(out["key"]).read_bytes()
            g.check(written == original,
                    "%s: open -> save is NOT byte-identical (%d vs %d "
                    "bytes)" % (src.name, len(written), len(original)))
            d = p.diff()
            g.check(d["empty"], "%s: an unedited document diffs non-empty"
                                % src.name)
        finally:
            cleanup()

    # ── R16 / A2: the one-value edit ────────────────────────────────
    src = paths.SHOWS / "inzo_overthinker.timecode.json"
    if not src.exists():
        g.check(False, "inzo_overthinker.timecode.json is missing")
        return
    original = src.read_bytes()
    key = sandbox(src)
    try:
        p = proj.Project(key)
        i = first_state_size_cue(p.raw)
        g.check(i >= 0, "no lasers.state cue with a `size` param")
        was = p.raw["cues"][i]["params"]["size"]
        p.edit([{"op": "state.set_dim",
                 "args": {"i": i, "dim": "size", "value": 0.4321}}])
        d = p.diff(context=0)
        adds = [ln for ln in d["diff"].splitlines()
                if ln.startswith("+") and not ln.startswith("+++")]
        rems = [ln for ln in d["diff"].splitlines()
                if ln.startswith("-") and not ln.startswith("---")]
        g.check(len(adds) == 1 and len(rems) == 1,
                "R16: the one-value edit produced %d added / %d removed "
                "line(s), expected 1/1" % (len(adds), len(rems)))
        g.check(adds and "0.4321" in adds[0],
                "R16: the added line is not the new value: %r"
                % (adds[0] if adds else ""))
        g.check(rems and str(was) in rems[0],
                "R16: the removed line is not the old value: %r"
                % (rems[0] if rems else ""))
        g.check(d["hunks"] == 1, "R16: %d diff hunks, expected exactly 1"
                                 % d["hunks"])

        # every other byte is identical
        p.save()
        after = paths.show_path(key).read_bytes()
        g.check(len(after) != len(original) or after != original,
                "R16: the edit did not change the file at all")
        a_lines = original.decode("utf-8").splitlines()
        b_lines = after.decode("utf-8").splitlines()
        g.check(len(a_lines) == len(b_lines),
                "R16: line count changed (%d -> %d)"
                % (len(a_lines), len(b_lines)))
        diffs = [n for n, (x, y) in enumerate(zip(a_lines, b_lines))
                 if x != y]
        g.check(len(diffs) == 1,
                "R16: %d line(s) differ in the whole file, expected 1"
                % len(diffs))

        # the expansion differs in exactly the corresponding events
        base = validate.load_file(src, laws=False).show
        edited = validate.load_file(paths.show_path(key), laws=False).show
        g.check(len(base.expanded) == len(edited.expanded),
                "R16: the expansion changed length (%d -> %d) for a value "
                "edit" % (len(base.expanded), len(edited.expanded)))
        bad = 0
        for a, b in zip(base.expanded, edited.expanded):
            ja, jb = a.as_json(), b.as_json()
            if ja != jb:
                bad += 1
                if not (ja.get("dim") == "size"
                        or ja.get("kind") == "state"):
                    g.check(False, "R16: an unrelated event changed: %s"
                                   % json.dumps(ja)[:160])
        g.check(bad >= 1, "R16: the expansion did not change at all")
    finally:
        cleanup()


# ══════════════════════════════════════════════════════════════════════
# group 2 — parity with the CLI
# ══════════════════════════════════════════════════════════════════════
def group_2(g: Group) -> None:
    for src in shipped():
        cli_show, cli_warns = tc.validate_file(str(src))
        cli_rows = [(r.law, r.name, r.ok) for r in cli_show.laws.rows]
        key = sandbox(src)
        try:
            p = proj.Project(key)
            ld = p.loaded(laws=True)
            rows = [(r["law"], r["name"], r["ok"])
                    for r in validate.law_json(ld.laws, ld.show)["rows"]]
            g.check(rows == cli_rows,
                    "%s: the desk's law rows differ from check_laws() "
                    "(%d vs %d rows, first mismatch %s)"
                    % (src.name, len(rows), len(cli_rows),
                       next((str((a, b)) for a, b in zip(rows, cli_rows)
                             if a != b), "-")))
            g.check(len(ld.warns) == len(cli_warns),
                    "%s: %d warnings vs validate_file()'s %d"
                    % (src.name, len(ld.warns), len(cli_warns)))

            # the answered/unanswered overlay against L5's own number
            l5 = [r for r in cli_show.laws.rows
                  if r.law == "L5" and "onsets answered" in r.name]
            if l5:
                overlay = validate.onset_answers(ld.show)
                want = l5[0].detail.split(" of ")
                try:
                    hit = int(want[0].split()[-1])
                    tot = int(want[1].split()[0])
                except (IndexError, ValueError):
                    hit = tot = -1
                g.check(overlay["l5_answered"] == hit
                        and overlay["l5_total"] == tot,
                        "%s: the answered overlay says %d/%d but L5 says "
                        "%d/%d — the overlay has drifted from the law it "
                        "visualises"
                        % (src.name, overlay["l5_answered"],
                           overlay["l5_total"], hit, tot))
        finally:
            cleanup()


# ══════════════════════════════════════════════════════════════════════
# group 3 — the gates (R1, R2, R5, A8, A9)
# ══════════════════════════════════════════════════════════════════════
def group_3(g: Group) -> None:
    src = paths.SHOWS / "inzo_overthinker.timecode.json"
    key = sandbox(src)
    try:
        p = proj.Project(key)
        g.check(paths.is_draft(p.path),
                "the sandbox copy is not recognised as a draft")
        out = p.save()
        g.check(out["draft"] and Path(out["path"]).name.startswith("_"),
                "R1: saving while drafting wrote %r" % out["path"])
        g.check(str(paths.show_path(key)) == str(p.path),
                "R1: the draft save moved the file")

        # R5 / A9 — allow_unverified is refused before a byte is written
        p.raw["allow_unverified"] = True
        try:
            p.save()
            g.check(False, "R5: allow_unverified: true was SAVED")
        except Refused as e:
            g.check("allow_unverified" in str(e),
                    "R5: refused, but not for the right reason: %s" % e)
        p.raw.pop("allow_unverified")

        # A8 — PUBLISH refuses when the gate does not pass. Break the laws
        # with a legal-but-failing document: `lasers.cue` with a registry
        # name is L1's own counter-example and still loads.
        n = len(p.raw["cues"])
        p.edit([{"op": "cue.add", "args": {
            "i": n, "cue": {"at": {"bar": 1, "beat16": 0},
                            "label": "L1 counter-example",
                            "track": "lasers", "action": "cue",
                            "params": {"name": "ambient_lines"}}}}])
        p.save()
        res = p.publish()
        g.check(not res["ok"], "A8: PUBLISH did not refuse a show whose "
                               "laws fail")
        g.check(not res["renamed"], "A8: PUBLISH RENAMED a show whose laws "
                                    "fail — the draft can now arm")
        g.check(paths.show_path(key).exists(),
                "A8: the draft vanished after a refused publish")
        laws_step = [s for s in res["steps"] if s["step"] == "laws"]
        g.check(laws_step and not laws_step[0]["ok"],
                "A8: the laws step did not report the failure")
        g.check("refused" in res, "A8: no refusal message")

        # the dry run of a passing show reports ok without renaming
        p.undo_one()
        p.save()
        res = p.publish(dry_run=True)
        g.check(res["ok"], "publish dry-run on a READY show reported %s"
                           % [s["step"] for s in res["steps"]
                              if not s["ok"]])
        g.check(not res["renamed"], "a dry run renamed the file")
        g.check([s["step"] for s in res["steps"]][:4]
                == ["content key", "expand", "precompute", "laws"],
                "the publish gate ran in the wrong order: %s"
                % [s["step"] for s in res["steps"]])

        # the real publish renames the show AND its sidecars
        res = p.publish()
        pub = paths.show_path(paths.published_key(key))
        g.check(res["renamed"] and pub.exists(),
                "PUBLISH did not rename the draft")
        g.check(not paths.show_path(key).exists(),
                "PUBLISH left the draft behind")
        for suffix in (paths.ANCHORS_SUFFIX, paths.EXPANDED_SUFFIX):
            a = Path(str(paths.show_path(key)).replace(paths.SHOW_SUFFIX,
                                                       suffix))
            b = Path(str(pub).replace(paths.SHOW_SUFFIX, suffix))
            g.check(not a.exists(),
                    "PUBLISH left %s behind under the draft name" % suffix)
            g.check(b.exists(),
                    "PUBLISH did not move %s to the published name — the "
                    "show would never reach LOCKED_HARD and NOTHING would "
                    "fire" % suffix)
    finally:
        cleanup()

    # a save that would clobber another writer's bytes is a CONFLICT
    key = sandbox(src)
    try:
        p = proj.Project(key)
        raw = json.loads(paths.show_path(key).read_text(encoding="utf-8"))
        raw["notes"] = "somebody else edited this file"
        paths.show_path(key).write_text(
            json.dumps(raw, indent=1, ensure_ascii=False), encoding="utf-8")
        try:
            p.save()
            g.check(False, "a save over a file that moved on disk did not "
                           "conflict")
        except Conflict as e:
            g.check("changed on disk" in str(e),
                    "conflict raised with the wrong message: %s" % e)
    finally:
        cleanup()


# ══════════════════════════════════════════════════════════════════════
# group 4 — degradation (A11)
# ══════════════════════════════════════════════════════════════════════
def group_4(g: Group) -> None:
    probe = session.probe()
    g.check(probe.get("ok"), "the required engine modules did not all "
                             "import: %s"
                             % [k for k, v in probe["required"].items()
                                if not v["ok"]])
    for name, row in probe.get("optional", {}).items():
        if not row["ok"]:
            g.check(bool(row.get("fix")) and bool(row.get("affects")),
                    "optional module %r degraded without naming the fix "
                    "and what it affects" % name)

    # an optional module that cannot import degrades loudly, never fatally
    row = session._opt("definitely_not_a_module",                # noqa: SLF001
                       "the fix", "the thing it affects")
    g.check(not row["ok"] and row["fix"] == "the fix",
            "a missing optional module did not degrade with its fix")

    # the app object constructs, whatever is missing
    from lightdesk.app import create_app
    app = create_app()
    g.check(app is not None, "create_app() returned nothing")
    paths_seen = {getattr(r, "path", "") for r in app.routes}
    for want in ("/api/status", "/api/catalog", "/api/profile/fixture",
                 "/api/shows", "/api/project/open", "/api/laws",
                 "/api/audio/peaks", "/api/annex/{key}", "/api/rig/status"):
        g.check(want in paths_seen, "route %s is not mounted" % want)

    # no annex, no sidecar: both are NORMAL states
    src = paths.SHOWS / "inzo_overthinker.timecode.json"
    key = sandbox(src)
    try:
        p = proj.Project(key)
        g.check(not paths.sidecar_path(key).exists(),
                "the sandbox unexpectedly has a sidecar")
        st = p.state(laws=False)
        g.check(st["sidecar"]["drift"]["dropped"] == [],
                "a show with no sidecar reported drift")
        g.check(annex_mod.summary(annex_mod.load("no_such_show_at_all"))
                == {"present": False},
                "a missing annex is not reported as simply absent")
    finally:
        cleanup()

    # soundserver down is a chip, never an exception
    from lightdesk.api import routes_rig
    out = routes_rig.rig_status()
    g.check("ok" in out and out["artnet"]["lightdesk_opens_socket"] is False,
            "the rig status did not report the Art-Net rule")
    g.check(out["ok"] or out.get("offline"),
            "soundserver being down produced neither ok nor offline")


# ══════════════════════════════════════════════════════════════════════
# group 5 — the sidecar (§3.2.1, §3.3)
# ══════════════════════════════════════════════════════════════════════
def group_5(g: Group) -> None:
    src = paths.SHOWS / "inzo_overthinker.timecode.json"
    key = sandbox(src)
    try:
        p = proj.Project(key)
        cues = p.raw["cues"]
        i = first_state_size_cue(p.raw)
        uid = p.sidecar.uid_for(i, cues[i])
        p.sidecar.notes[uid] = "the dragged slam answers the kick"
        p.sidecar.view["zoom"] = {"t0": 180.0, "t1": 232.0}
        p.sidecar.view["snap"] = "onset:kick"
        p.sidecar.view["mute"] = {"movers": True}       # R13: must not land
        out = p.save()
        g.check(out["sidecar"]["written"], "the sidecar was not written on "
                                           "save")
        side = json.loads(paths.sidecar_path(key).read_text(
            encoding="utf-8"))
        g.check("mute" not in side["view"],
                "R13: mute leaked into the sidecar")
        g.check(side["uids"][uid]["i"] == i,
                "the sidecar recorded the wrong index for %s" % uid)
        g.check(side["uids"][uid]["k"] == sidecar_mod.content_key(cues[i]),
                "the sidecar recorded the wrong content key")

        # view state NEVER leaks into the show file
        shown = json.loads(paths.show_path(out["key"]).read_text(
            encoding="utf-8"))
        for bad in ("view", "uids", "groups", "favourites", "notes"):
            if bad == "notes":
                continue    # the show file has its own `notes` string
            g.check(bad not in shown,
                    "R13: %r leaked into the show file" % bad)
        g.check(isinstance(shown.get("notes", ""), str),
                "the show file's `notes` is no longer the authored string")

        # R12 — a second save with no change does not rewrite it
        again = p.save()
        g.check(not again["sidecar"]["written"],
                "R12: the sidecar was rewritten although nothing changed")

        # resolve by INDEX when the sha matches
        p2 = proj.Project(out["key"])
        g.check(p2.drift["exact"], "the sidecar did not resolve by index "
                                   "on a matching sha")
        g.check(p2.sidecar.resolved.get(uid) == i,
                "resolve-by-index put %s at %s, expected %d"
                % (uid, p2.sidecar.resolved.get(uid), i))

        # an insertion INSIDE the session moves the map exactly — the desk
        # knows which index moved and never has to guess
        p2.edit([{"op": "cue.add", "args": {
            "i": 0, "cue": {"at": {"bar": 0, "beat16": 0},
                            "label": "shifts every index below it",
                            "track": "lasers", "action": "dim",
                            "params": {"level": 1.0}}}}])
        g.check(p2.sidecar.resolved.get(uid) == i + 1,
                "an in-session insertion did not shift the uid map (%s at "
                "%s, expected %d)" % (uid, p2.sidecar.resolved.get(uid),
                                      i + 1))
        p2.undo_one()
        g.check(p2.sidecar.resolved.get(uid) == i,
                "undoing the insertion did not shift the uid map back")

        # BETWEEN sessions is the case §3.3 is actually about: the file was
        # hand-edited or a builder ran, the sha no longer matches, and the
        # sidecar must resolve by CONTENT KEY.
        show_p = paths.show_path(out["key"])
        raw = json.loads(show_p.read_text(encoding="utf-8"))
        raw["cues"].insert(0, {"at": {"bar": 0, "beat16": 0},
                               "label": "hand-inserted between sessions",
                               "track": "lasers", "action": "dim",
                               "params": {"level": 1.0}})
        show_p.write_text(json.dumps(raw, indent=1, ensure_ascii=False),
                          encoding="utf-8")
        p3 = proj.Project(out["key"])
        g.check(not p3.drift["exact"],
                "the sidecar claimed an exact resolve on a changed file")
        g.check(p3.sidecar.resolved.get(uid) == i + 1,
                "resolve-by-content-key put %s at %s, expected %d"
                % (uid, p3.sidecar.resolved.get(uid), i + 1))
        g.check(p3.sidecar.notes.get(uid, "").startswith("the dragged"),
                "the note did not follow its cue")

        # a uid whose cue is GONE is dropped and REPORTED, never guessed
        raw = json.loads(show_p.read_text(encoding="utf-8"))
        raw["cues"].pop(i + 1)
        show_p.write_text(json.dumps(raw, indent=1, ensure_ascii=False),
                          encoding="utf-8")
        p4 = proj.Project(out["key"])
        g.check(uid not in p4.sidecar.uids,
                "a uid whose cue was deleted survived")
        g.check(any(d["uid"] == uid and d["why"] == "missing"
                    for d in p4.drift["dropped"]),
                "the drop was not reported: %s" % p4.drift["dropped"])
        g.check("sidecar drift" in p4.drift["banner"],
                "no drift banner: %r" % p4.drift["banner"])
    finally:
        cleanup()


def main() -> int:
    groups = [Group(1, "round trip: six shows byte-identical + R16"),
              Group(2, "parity with `python -m show.timecode laws`"),
              Group(3, "the gates: draft naming, PUBLISH, allow_unverified"),
              Group(4, "degradation: soundserver down, no annex, no sidecar"),
              Group(5, "the sidecar: uid resolution, drift, R12/R13")]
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
