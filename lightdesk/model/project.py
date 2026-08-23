"""
lightdesk/model/project.py — the in-memory Project (LIGHTDESK.md §3.2, §3.5,
§2.2.1).

    path   docs/shows/_<song>.timecode.json (or the published name)
    raw    THE DOCUMENT — the parsed show file, key order intact
    sha    sha256 of the bytes last read or written
    show   tc.load_show() of the current document (READ-ONLY, derived)
    laws   check_laws(show)                        (READ-ONLY, derived)
    warns  validate_file()'s non-law warnings
    annex  <song>_timeline.json                    (READ-ONLY)
    sidecar the editor-only state (§3.2.1)
    undo   a linear, NAMED stack of operation records, in memory, 500 deep

`show` and `laws` are derived and never edited. They are recomputed from
`raw` by writing it to a scratch path and calling `tc.load_show()` — the
scratch path is never the real show file, so an intermediate keystroke can
never become the armed artifact.

THE DRAFT RULE, which is the whole publish safety story (§2.2.1):

> **R1.** LIGHTDESK saves to `docs/shows/_<song>.timecode.json` while
> drafting. **PUBLISH is a rename**, and it runs `expand`, `precompute` and
> `laws` in that order and **refuses to rename if any of them fails or if
> `laws` is not READY**.

> **R2.** Saving an already-published (unprefixed) show re-runs `expand`
> and `precompute` on save, always, without asking.

`load_registry()` skips `docs/shows/_*.timecode.json`, so a draft can never
arm. That turns the app's most dangerous failure mode — shipping a show
whose `.anchors.npz` is stale, which means the show never reaches
`LOCKED_HARD` and **not one cue fires, invisibly** — into a button that
cannot be pressed wrong.
"""
from __future__ import annotations

import json
import shutil
import threading
import time
from pathlib import Path

from lightdesk import paths
from lightdesk.engine import annex as annex_mod
from lightdesk.engine import showio, validate
from lightdesk.errors import Conflict, NotFound, Refused
from lightdesk.model import edits, sidecar as sidecar_mod

UNDO_CAP = 500
JOURNAL_DEBOUNCE_S = 1.0


class UndoStack:
    """Linear, NAMED, in memory, capped at 500 (§3.5). Not persisted in the
    sidecar — it would churn a tracked artifact on every keystroke."""

    def __init__(self, cap: int = UNDO_CAP) -> None:
        self.cap = int(cap)
        self.done: list = []        # [{label, records, undo_records}]
        self.undone: list = []

    def push(self, label: str, records: list, undo_records: list) -> None:
        self.done.append({"label": label, "records": list(records),
                          "undo": list(undo_records), "t": time.time()})
        del self.done[: max(0, len(self.done) - self.cap)]
        self.undone.clear()

    def can_undo(self) -> bool:
        return bool(self.done)

    def can_redo(self) -> bool:
        return bool(self.undone)

    def as_json(self) -> dict:
        return {"undo": [{"label": e["label"], "t": e["t"]}
                         for e in self.done[-60:]],
                "redo": [{"label": e["label"], "t": e["t"]}
                         for e in self.undone[-60:]],
                "depth": len(self.done), "cap": self.cap}


class Project:
    """One open show. The desk holds exactly one — "one song open at a
    time" is a memory decision (§10.1) and a clarity decision."""

    def __init__(self, key: str) -> None:
        self.key = paths.safe_key(key)
        self.path = paths.show_path(self.key)
        self.lock = threading.RLock()
        raw_show = showio.load_raw(self.path)
        self.raw = raw_show.raw
        self.newline = raw_show.newline
        self.sha = raw_show.sha
        self.disk_sha = raw_show.sha
        self.dirty = False
        self.undo = UndoStack()
        self.sidecar = sidecar_mod.load(self.key)
        self.drift = self.sidecar.resolve(self.raw, self.sha)
        self.annex = annex_mod.load(self.key)
        self._cache = validate.LawCache()
        self._loaded = None            # validate.Loaded for the current sha
        self._journal_t = 0.0
        self._journal_buf: list = []
        self.opened_at = time.time()

    # ══════════════════════════════════════════════════════════════════
    # Derived state — recomputed from `raw`, never edited (§3.2)
    # ══════════════════════════════════════════════════════════════════
    def _current_sha(self) -> str:
        return showio.sha_of(showio.dumps(self.raw, self.newline))

    def loaded(self, *, laws: bool = True) -> validate.Loaded:
        """The validated view of the CURRENT document, cached by its sha."""
        with self.lock:
            sha = self._current_sha()
            hit = self._cache.get(sha)
            if hit is not None and (hit.laws is not None or not laws):
                return hit
            ld = validate.load_document(self.raw, self.key,
                                        newline=self.newline, laws=laws,
                                        real_path=self.path)
            self._cache.put(sha, ld)
            self.sha = sha
            return ld

    # ══════════════════════════════════════════════════════════════════
    # Editing — every mutation, R14/R15
    # ══════════════════════════════════════════════════════════════════
    def _verify(self, candidate: dict) -> None:
        validate.load_document(candidate, self.key, newline=self.newline,
                               laws=False, real_path=self.path)

    def edit(self, records, *, label: str = "", verify: bool = True) -> dict:
        """Apply operation records. On refusal the document is byte-for-byte
        untouched and the caller gets the loader's own message."""
        with self.lock:
            recs = [records] if isinstance(records, dict) else list(records)
            if not recs:
                raise Refused("no operations")
            before = showio.dumps(self.raw, self.newline)
            new_raw, ops = edits.apply(self.raw, recs,
                                       verify=self._verify if verify
                                       else None)
            undo_records = edits.invert(ops)
            self.raw = new_raw
            self.dirty = True
            self._shift_uids(ops)
            lbl = label or (ops[0].label if len(ops) == 1
                            else "%d edits" % len(ops))
            self.undo.push(lbl, recs, undo_records)
            self._journal(recs, lbl)
            after = showio.dumps(self.raw, self.newline)
            self.sha = showio.sha_of(after)
            return {"ok": True, "label": lbl,
                    "ops": [o.as_json() for o in ops],
                    "changed_bytes": len(after) - len(before),
                    "sha": self.sha, "dirty": self.dirty}

    def undo_one(self) -> dict:
        with self.lock:
            if not self.undo.done:
                raise Refused("nothing to undo")
            entry = self.undo.done.pop()
            new_raw, ops = edits.apply(self.raw, entry["undo"],
                                       verify=self._verify)
            self.raw = new_raw
            self.dirty = True
            self._shift_uids(ops)
            self.undone_push(entry, ops)
            self.sha = self._current_sha()
            return {"ok": True, "label": entry["label"], "undid": True,
                    "sha": self.sha}

    def _shift_uids(self, ops) -> None:
        """Keep the sidecar's uid -> raw index map exact through an
        insertion or a deletion.

        §3.3's content-key resolution is for a document that changed
        BETWEEN sessions — a hand edit, a builder run. Inside a session the
        desk knows precisely which index moved, so it moves the map instead
        of guessing, and a note never has to survive a lookup it could
        lose.
        """
        res = getattr(self.sidecar, "resolved", None)
        if res is None:
            res = self.sidecar.resolved = {}
        for op in ops:
            if not op.shift:
                continue
            kind, at = op.shift
            drop = []
            for uid, i in list(res.items()):
                if kind == "insert" and i >= at:
                    res[uid] = i + 1
                elif kind == "delete":
                    if i == at:
                        drop.append(uid)
                    elif i > at:
                        res[uid] = i - 1
            for uid in drop:
                res.pop(uid, None)
                self.sidecar.uids.pop(uid, None)
                self.sidecar.notes.pop(uid, None)
                self.sidecar.presets.pop(uid, None)
                for grp in self.sidecar.groups:
                    grp["uids"] = [u for u in (grp.get("uids") or [])
                                   if u != uid]
        for uid, i in res.items():
            if uid in self.sidecar.uids:
                self.sidecar.uids[uid]["i"] = i

    def undone_push(self, entry: dict, ops) -> None:
        self.undo.undone.append({"label": entry["label"],
                                 "records": entry["records"],
                                 "undo": edits.invert(ops),
                                 "t": time.time()})

    def redo_one(self) -> dict:
        with self.lock:
            if not self.undo.undone:
                raise Refused("nothing to redo")
            entry = self.undo.undone.pop()
            new_raw, ops = edits.apply(self.raw, entry["records"],
                                       verify=self._verify)
            self.raw = new_raw
            self.dirty = True
            self._shift_uids(ops)
            self.undo.done.append({"label": entry["label"],
                                   "records": entry["records"],
                                   "undo": edits.invert(ops),
                                   "t": time.time()})
            self.sha = self._current_sha()
            return {"ok": True, "label": entry["label"], "redid": True,
                    "sha": self.sha}

    # ══════════════════════════════════════════════════════════════════
    # The crash journal (§3.5)
    # ══════════════════════════════════════════════════════════════════
    def _journal(self, records, label: str) -> None:
        """One operation record per line, flushed on a 1 s debounce. `logs/`
        is gitignored, which is exactly right for a churny file."""
        self._journal_buf.append({"t": time.time(), "label": label,
                                  "records": records})
        if time.time() - self._journal_t < JOURNAL_DEBOUNCE_S:
            return
        self.flush_journal()

    def flush_journal(self) -> None:
        if not self._journal_buf:
            return
        p = paths.journal_path(self.key)
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "a", encoding="utf-8") as fh:
                for row in self._journal_buf:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError:                                    # pragma: no cover
            return
        self._journal_buf.clear()
        self._journal_t = time.time()

    def clear_journal(self) -> None:
        self._journal_buf.clear()
        p = paths.journal_path(self.key)
        try:
            if p.exists():
                p.unlink()
        except OSError:                                    # pragma: no cover
            pass

    @staticmethod
    def journal_offer(key: str) -> dict:
        """On open, a journal newer than the show file offers "recover N
        unsaved edits" — replay or discard, NEVER automatic."""
        p = paths.journal_path(key)
        show = paths.show_path(key)
        if not p.exists():
            return {"offer": False}
        try:
            newer = (not show.exists()
                     or p.stat().st_mtime > show.stat().st_mtime)
            rows = [json.loads(ln) for ln in
                    p.read_text(encoding="utf-8").splitlines() if ln.strip()]
        except (OSError, ValueError):
            return {"offer": False}
        if not newer or not rows:
            return {"offer": False}
        return {"offer": True, "n": len(rows), "path": paths.rel(p),
                "labels": [r.get("label", "") for r in rows[-12:]],
                "since": rows[0].get("t", 0.0)}

    def replay_journal(self) -> dict:
        rows = []
        p = paths.journal_path(self.key)
        try:
            rows = [json.loads(ln) for ln in
                    p.read_text(encoding="utf-8").splitlines() if ln.strip()]
        except (OSError, ValueError):
            raise NotFound("no journal for %s" % self.key) from None
        done, failed = 0, []
        for row in rows:
            try:
                self.edit(row.get("records") or [],
                          label=row.get("label", "recovered"))
                done += 1
            except Exception as e:                         # noqa: BLE001
                failed.append({"label": row.get("label", ""),
                               "detail": str(e)})
        return {"replayed": done, "failed": failed}

    # ══════════════════════════════════════════════════════════════════
    # Save / publish (§2.2.1)
    # ══════════════════════════════════════════════════════════════════
    def diff(self, context: int = 3) -> dict:
        return showio.diff_against_disk(self.path, self.raw,
                                        newline=self.newline,
                                        context=context)

    def save(self, *, as_draft: bool = None, force: bool = False) -> dict:
        """R1/R2. Saving while drafting always writes `_<song>`; saving an
        already-published show re-runs expand and precompute, always."""
        with self.lock:
            draft = paths.is_draft(self.path) if as_draft is None \
                else bool(as_draft)
            target = (showio.draft_path_for(self.key) if draft
                      else showio.published_path_for(self.key))
            expect = None if force else (self.disk_sha
                                         if target == self.path else None)
            out = showio.save_raw(target, self.raw, newline=self.newline,
                                  expect_sha=expect)
            moved = target != self.path
            self.path = target
            self.key = out.key
            self.sha = out.sha
            self.disk_sha = out.sha
            self.dirty = False
            self.clear_journal()
            res = {"ok": True, "path": paths.rel(target), "key": self.key,
                   "sha": out.sha, "bytes": len(out.data), "draft": draft,
                   "renamed": moved}
            # R12: the sidecar is written on SAVE and only when it differs.
            res["sidecar"] = sidecar_mod.save(
                self.key, self.sidecar, show_sha=out.sha,
                cues=self.raw.get("cues") or [])
            if not draft:
                # R2 — no asking. A published show whose `.anchors.npz` is
                # stale never reaches LOCKED_HARD and NOTHING fires.
                res["expand"] = self._safe(validate.write_expanded, target)
                res["precompute"] = self._safe(validate.precompute, target)
            return res

    @staticmethod
    def _safe(fn, *a) -> dict:
        try:
            return fn(*a)
        except Exception as e:                             # noqa: BLE001
            return {"ok": False, "detail": "%s: %s" % (type(e).__name__, e)}

    def publish(self, *, dry_run: bool = False) -> dict:
        """PUBLISH IS A RENAME, and the gate runs first (R1).

        expand -> precompute -> laws, in that order, on the DRAFT file. Any
        failure, or a law report that is not READY, refuses the rename. The
        `.anchors.npz` and `.expanded.json` sidecars are renamed WITH the
        show: leaving them behind would publish a show whose sidecar the
        engine cannot find, which is the exact invisible failure this gate
        exists to prevent.
        """
        with self.lock:
            if self.dirty:
                raise Refused("save before publishing — the gate runs on the "
                              "file, and the file is not what you are "
                              "looking at", kind="dirty")
            src = self.path
            dst = showio.published_path_for(self.key)
            steps = []
            gate_ok = True

            # §4.5.5 chip 2, which blocks publish: a WAV absent from
            # `songbrain/db.npz` is not poorly recognised, it is ABSENT,
            # and not one authored cue can fire. Publishing a show the
            # server cannot identify ships a file that does nothing.
            key_chip = validate.key_chip(self.loaded(laws=False).show)
            gate_ok = gate_ok and bool(key_chip["ok"])
            steps.append({"step": "content key", "ok": bool(key_chip["ok"]),
                          "result": key_chip})

            def step(name, fn, *a):
                nonlocal gate_ok
                t0 = time.perf_counter()
                try:
                    out = fn(*a)
                    ok = bool(out.get("ok", True)) if isinstance(out, dict) \
                        else True
                except Exception as e:                     # noqa: BLE001
                    out, ok = {"detail": "%s: %s" % (type(e).__name__, e)}, \
                        False
                gate_ok = gate_ok and ok
                steps.append({"step": name, "ok": ok,
                              "ms": round((time.perf_counter() - t0) * 1000,
                                          1),
                              "result": out})
                return ok

            step("expand", validate.write_expanded, src)
            step("precompute", validate.precompute, src)

            report = None
            t0 = time.perf_counter()
            try:
                ld = validate.load_file(src, laws=True)
                report = validate.law_json(ld.laws, ld.show)
                ready = bool(report.get("ready"))
                gate_ok = gate_ok and ready
                steps.append({"step": "laws", "ok": ready,
                              "ms": round((time.perf_counter() - t0) * 1000,
                                          1),
                              "result": {"ready": ready,
                                         "failed": report.get("failed"),
                                         "warned": report.get("warned")}})
            except Exception as e:                         # noqa: BLE001
                gate_ok = False
                steps.append({"step": "laws", "ok": False,
                              "result": {"detail": "%s: %s"
                                         % (type(e).__name__, e)}})

            out = {"ok": gate_ok, "from": paths.rel(src),
                   "to": paths.rel(dst), "steps": steps, "laws": report,
                   "renamed": False, "dry_run": bool(dry_run)}
            if not gate_ok:
                out["refused"] = (
                    "PUBLISH refused: %s. A published show whose expansion "
                    "or `.anchors.npz` is stale never reaches LOCKED_HARD, "
                    "and not one cue fires — invisibly. The draft keeps its "
                    "`_` prefix and cannot arm."
                    % ", ".join(s["step"] for s in steps if not s["ok"]))
                return out
            if dry_run or src == dst:
                out["renamed"] = (src == dst)
                return out
            if dst.exists():
                raise Conflict("%s already exists — publishing would "
                               "overwrite an armed show" % paths.rel(dst))
            for suffix in (paths.SHOW_SUFFIX, paths.EXPANDED_SUFFIX,
                           paths.ANCHORS_SUFFIX):
                a = Path(str(src).replace(paths.SHOW_SUFFIX, suffix))
                b = Path(str(dst).replace(paths.SHOW_SUFFIX, suffix))
                if a.exists():
                    shutil.move(str(a), str(b))
            self.path = dst
            self.key = paths.published_key(self.key)
            self.disk_sha = self.sha = showio.load_raw(dst).sha
            out["renamed"] = True
            return out

    # ══════════════════════════════════════════════════════════════════
    # What the timeline draws (§4.2.7)
    # ══════════════════════════════════════════════════════════════════
    def cue_rows(self) -> dict:
        """SOURCE cues and EXPANDED events, both, because they are two
        questions and not one (§4.2.7). A sweep is ONE source cue and many
        expanded rows; reading the gap as a discrepancy rather than as two
        answers is a documented way to fix the wrong thing."""
        ld = self.loaded(laws=False)
        show = ld.show
        raw_cues = self.raw.get("cues") or []
        # `Cue.i` IS the raw array index — `_parse_cue` is called with
        # `enumerate(raw_cues)` — so the map is exact even after the loader
        # sorts by time and drops the other bed regime.
        src = []
        for c in show.source_cues:
            src.append({"i": c.i, "t_s": round(c.t_s, 6), "track": c.track,
                        "action": c.action, "label": c.label,
                        "at": c.at, "off_grid": bool(c.off_grid),
                        "bar": round(c.bar, 4), "beat16": round(c.beat16, 3),
                        "section": c.section, "rank": c.rank,
                        "dur": c.dur, "delay_s": round(c.delay_s, 6),
                        "impact": bool(c.impact),
                        "state": bool(c.is_state),
                        "expanded": bool(c.expanded),
                        "params": (raw_cues[c.i].get("params", {})
                                   if 0 <= c.i < len(raw_cues)
                                   and isinstance(raw_cues[c.i], dict)
                                   else dict(c.params)),
                        "uid": self.sidecar.uid_for(c.i, raw_cues[c.i])
                        if (0 <= c.i < len(raw_cues)
                            and any(int(r.get("i", -1)) == c.i
                                    for r in self.sidecar.uids.values()))
                        else ""})
        return {"source": src,
                "expanded": [e.as_json() for e in show.expanded],
                "counts": {"source": len(src),
                           "expanded": len(show.expanded),
                           "dispatched": len(show.cues)},
                "tracks": _by_track(src)}

    def header(self) -> dict:
        """The show header the ruler, the overview and the inspector read."""
        ld = self.loaded(laws=False)
        s = ld.show
        return {
            "song": s.song, "source_file": s.source_file,
            "duration_s": s.duration_s, "authority": s.authority,
            "bed": {"regime": s.bed_regime, "level": s.bed_level},
            "strobe_budget_s": s.strobe_budget_s,
            "profile": s.profile, "notes": s.notes,
            "lanes_file": s.lanes_file, "lane_map": s.lane_map,
            "laser_palettes": s.laser_palettes,
            "grid": {"bpm": s.bpm, "downbeat0_s": s.downbeat0_s,
                     "beats_per_bar": s.beats_per_bar, "constant": True,
                     "beat_s": s.beat_s, "bar_s": s.bar_s,
                     "steps_per_bar": s.steps_per_bar,
                     "editable": False,
                     "why_not": "the grid is copied VERBATIM from the annex "
                                "and is read-only here (§4.3.7). If it is "
                                "wrong, the annex is wrong."},
            "hard_lock": {"confirm_n": s.confirm_n, "tol_ms": s.tol_ms,
                          "anchors": [{"t": a.t, "note": a.note}
                                      for a in s.anchors]},
            "sections": [{"name": x.name, "kind": x.kind, "t0": x.t0,
                          "t1": x.t1, "rank": x.rank, "note": x.note,
                          "is_drop": x.is_drop} for x in s.sections],
            "end_s": s.end_s,
        }

    def state(self, *, laws: bool = True) -> dict:
        ld = self.loaded(laws=laws)
        return {
            "key": self.key, "path": paths.rel(self.path),
            "draft": paths.is_draft(self.path), "dirty": self.dirty,
            "sha": self.sha, "disk_sha": self.disk_sha,
            "bytes": len(showio.dumps(self.raw, self.newline)),
            "newline": "crlf" if self.newline == "\r\n" else "lf",
            "opened_at": self.opened_at,
            "validate_ms": round(ld.ms, 1),
            "header": self.header(),
            "laws": validate.law_json(ld.laws, ld.show) if laws else None,
            "warnings": validate.warnings_json(ld.warns),
            "chips": ld.chips(),
            "undo": self.undo.as_json(),
            "sidecar": {"view": self.sidecar.view,
                        "groups": self.sidecar.groups,
                        "notes": self.sidecar.notes,
                        "favourites": self.sidecar.favourites,
                        "recent": self.sidecar.recent,
                        "drift": self.drift},
            "annex": annex_mod.summary(self.annex),
        }


# ══════════════════════════════════════════════════════════════════════
# The desk holds exactly ONE open project
# ══════════════════════════════════════════════════════════════════════
# "One song open at a time" is a memory decision (§10.1: a decoded 268 s mix
# is ~95 MB in the tab) and a clarity decision — the law rail, the chips and
# the beam-space canvas all answer about ONE show, and a second would make
# every one of them ask "which".
_OPEN: dict = {"project": None}
_OPEN_LOCK = threading.RLock()


def current() -> "Project":
    p = _OPEN["project"]
    if p is None:
        raise NotFound("no project is open — POST /api/project/open first")
    return p


def current_or_none():
    return _OPEN["project"]


def open_project(key: str) -> "Project":
    with _OPEN_LOCK:
        old = _OPEN["project"]
        if old is not None:
            old.flush_journal()
        _OPEN["project"] = Project(key)
        return _OPEN["project"]


def close_project() -> dict:
    with _OPEN_LOCK:
        p = _OPEN["project"]
        if p is None:
            return {"closed": False}
        p.flush_journal()
        _OPEN["project"] = None
        return {"closed": True, "key": p.key, "dirty": p.dirty}


def _by_track(rows) -> dict:
    out: dict = {}
    for r in rows:
        out.setdefault(r["track"], {"n": 0, "actions": {}})
        out[r["track"]]["n"] += 1
        acts = out[r["track"]]["actions"]
        acts[r["action"]] = acts.get(r["action"], 0) + 1
    return out
