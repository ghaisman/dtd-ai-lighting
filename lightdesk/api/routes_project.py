"""
lightdesk/api/routes_project.py — open / edit / undo / save / publish / diff
(LIGHTDESK.md §3, §2.2.1).

Every mutation is a POST of R14 operation RECORDS. There is no route that
takes a params dict and writes it into a cue: the front end cannot
hand-craft a document the grammar refuses, because the front end never
builds a document at all.
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Query

from lightdesk import paths
from lightdesk.engine import annex as annex_mod
from lightdesk.engine import showio, validate
from lightdesk.model import project as proj
from lightdesk.model import sidecar as sidecar_mod

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
# The library
# ══════════════════════════════════════════════════════════════════════
@router.get("/api/shows")
def list_shows():
    """Every show file in `docs/shows`, drafts included, with the sidecar
    artifacts that decide whether it can arm."""
    rows = showio.list_shows()
    for r in rows:
        r["annex_path"] = paths.rel(annex_mod.path_for(r["key"]))
    return {"shows": rows, "dir": paths.rel(paths.SHOWS)}


# ══════════════════════════════════════════════════════════════════════
# Open / close
# ══════════════════════════════════════════════════════════════════════
@router.post("/api/project/open")
def open_project(body: dict = Body(...)):
    key = paths.safe_key(body.get("key") or body.get("song") or "")
    offer = proj.Project.journal_offer(key)
    p = proj.open_project(key)
    st = p.state(laws=bool(body.get("laws", True)))
    st["journal"] = offer
    # §7.1 gate 3: NO ANNEX, NO TIMELINE. The app opens the ANNEX stage
    # instead, pointing at CHOREO_PROCESS §1.3.
    st["stage"] = "timeline" if annex_mod.exists(key) else "annex"
    if st["stage"] == "annex":
        st["stage_why"] = ("no verified annex at %s — CHOREO_PROCESS §1.3: "
                           "no annex, no timeline. The grid, the landmarks "
                           "and the onset lanes all come from it, and every "
                           "number in it needs two independent methods."
                           % paths.rel(annex_mod.path_for(key)))
    return st


@router.post("/api/project/close")
def close_project():
    return proj.close_project()


@router.get("/api/project")
def get_project(laws: bool = Query(True)):
    return proj.current().state(laws=laws)


@router.get("/api/project/raw")
def get_raw():
    """THE DOCUMENT itself. The front end reads it; only `model/edits.py`
    writes it."""
    p = proj.current()
    return {"key": p.key, "sha": p.sha, "raw": p.raw}


@router.get("/api/project/cues")
def get_cues():
    return proj.current().cue_rows()


@router.get("/api/project/header")
def get_header():
    return proj.current().header()


@router.get("/api/project/onsets")
def get_onset_overlay():
    """§4.2.5's answered/unanswered overlay — an onset with no laser event
    within ±1/32 is hollow. The single most valuable thing on the screen:
    it makes L5's 90 % target visible WHILE you author instead of after."""
    p = proj.current()
    return validate.onset_answers(p.loaded(laws=False).show)


# ══════════════════════════════════════════════════════════════════════
# Editing
# ══════════════════════════════════════════════════════════════════════
@router.post("/api/project/edit")
def post_edit(body: dict = Body(...)):
    """`{"ops": [{"op": "...", "args": {...}}], "label": "..."}`.

    Applied to a deep copy, verified against `tc.load_show()`, and swapped
    in only if it loads. On refusal the document is untouched and the reply
    carries the loader's own message (R15).
    """
    ops = body.get("ops") or body.get("op")
    return proj.current().edit(ops, label=str(body.get("label", "")),
                               verify=bool(body.get("verify", True)))


@router.post("/api/project/undo")
def post_undo():
    return proj.current().undo_one()


@router.post("/api/project/redo")
def post_redo():
    return proj.current().redo_one()


@router.get("/api/project/history")
def get_history():
    """§4.3.6: the history is a VISIBLE list, and clicking an entry rewinds
    to it."""
    return proj.current().undo.as_json()


@router.post("/api/project/journal/replay")
def post_replay():
    return proj.current().replay_journal()


@router.post("/api/project/journal/discard")
def post_discard():
    proj.current().clear_journal()
    return {"ok": True}


# ══════════════════════════════════════════════════════════════════════
# Diff / save / publish
# ══════════════════════════════════════════════════════════════════════
@router.get("/api/project/diff")
def get_diff(context: int = Query(3)):
    """A diff before every write (§1.2 #4). Byte-stable round trip means an
    unedited document diffs to nothing at all."""
    return proj.current().diff(context=context)


@router.post("/api/project/save")
def post_save(body: dict = Body(default={})):
    """R1: saving while drafting always writes `_<song>.timecode.json`.
    R2: saving an already-published show re-runs expand and precompute."""
    p = proj.current()
    return p.save(as_draft=body.get("draft"), force=bool(body.get("force")))


@router.post("/api/project/publish")
def post_publish(body: dict = Body(default={})):
    """PUBLISH IS A RENAME (R1). expand -> precompute -> laws, and it
    refuses to rename if any of them fails or if `laws` is not READY."""
    return proj.current().publish(dry_run=bool(body.get("dry_run")))


# ══════════════════════════════════════════════════════════════════════
# The sidecar (§3.2.1)
# ══════════════════════════════════════════════════════════════════════
@router.get("/api/project/sidecar")
def get_sidecar():
    p = proj.current()
    return {"view": p.sidecar.view, "groups": p.sidecar.groups,
            "notes": p.sidecar.notes, "presets": p.sidecar.presets,
            "favourites": p.sidecar.favourites, "recent": p.sidecar.recent,
            "uids": p.sidecar.uids, "drift": p.drift,
            "path": paths.rel(paths.sidecar_path(p.key)),
            "written_on": "save only (R12)"}


@router.post("/api/project/sidecar")
def post_sidecar(body: dict = Body(...)):
    """Update editor-only state IN MEMORY. R12: it reaches disk on SAVE and
    only when it differs. R13: mute/solo/selection are refused — a muted
    track that silently ships is a bug class this repo has already paid
    for, so they die with the session."""
    p = proj.current()
    refused = []
    for k in body:
        if k in sidecar_mod.SESSION_ONLY:
            refused.append(k)
    if "view" in body:
        for k, v in (body["view"] or {}).items():
            if k in sidecar_mod.SESSION_ONLY:
                refused.append("view.%s" % k)
            elif k in sidecar_mod.VIEW_KEYS:
                p.sidecar.view[k] = v
            else:
                refused.append("view.%s" % k)
    for field in ("groups", "notes", "presets", "favourites", "recent",
                  "recipes"):
        if field in body:
            setattr(p.sidecar, field, body[field])
    return {"ok": True, "view": p.sidecar.view,
            "refused": refused,
            "why": ("R13 — view state that dies with the session, and never "
                    "file state" if refused else "")}


@router.post("/api/project/uid")
def post_uid(body: dict = Body(...)):
    """Mint (or fetch) the uid naming one raw cue, so the sidecar can carry
    a note, a colour or a group membership against it (§3.3)."""
    p = proj.current()
    i = int(body["i"])
    cues = p.raw.get("cues") or []
    if not 0 <= i < len(cues):
        from lightdesk.errors import NotFound
        raise NotFound("cue index %d is outside 0..%d" % (i, len(cues) - 1))
    uid = p.sidecar.uid_for(i, cues[i])
    p.sidecar.resolved = getattr(p.sidecar, "resolved", {})
    p.sidecar.resolved[uid] = i
    return {"uid": uid, "i": i,
            "k": sidecar_mod.content_key(cues[i])}
