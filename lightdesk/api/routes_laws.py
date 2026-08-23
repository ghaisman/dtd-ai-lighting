"""
lightdesk/api/routes_laws.py — `/laws`, `/validate`, `/expand`,
`/precompute`, `/cuesheet` (LIGHTDESK.md §4.5, §9.6).

`python -m show.timecode <verb>`, in process, structured.

> **R8.** The app's own verdict is never "READY". `laws` is the file,
> `wire_gate.py` is the render, the booted server is the room, and a show is
> not done until all three agree. Every reply from this module carries the
> two commands it does not run.
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Query

from lightdesk import paths
from lightdesk.engine import session, validate
from lightdesk.model import project as proj

router = APIRouter()


@router.post("/api/laws")
def post_laws(body: dict = Body(default={})):
    """The 60 rows for the CURRENT document, on the 250 ms debounce the
    front end owns. Cached by document sha, so an undo is free."""
    p = proj.current()
    ld = p.loaded(laws=True)
    out = validate.law_json(ld.laws, ld.show)
    out["ms"] = round(ld.ms, 1)
    out["sha"] = p.sha
    out["chips"] = ld.chips()
    if body.get("warnings", True):
        out["warnings"] = validate.warnings_json(ld.warns)
    return out


@router.get("/api/laws/known")
def get_known():
    """§4.5.3: the known-explained rows, shipped as DATA with their source.
    They ANNOTATE a row; they never suppress one."""
    return {"rows": list(validate.KNOWN_EXPLAINED),
            "groups": [{"id": g, "why": w, "laws": list(ls)}
                       for g, w, ls in validate.LAW_GROUPS]}


@router.post("/api/validate")
def post_validate():
    """`validate` — the loader plus the non-law warnings, on the current
    document."""
    p = proj.current()
    ld = p.loaded(laws=True)
    return {"ok": True, "warnings": validate.warnings_json(ld.warns),
            "n_warnings": len(ld.warns),
            "cues": len(ld.show.source_cues),
            "events": len(ld.show.expanded),
            "dispatched": len(ld.show.cues),
            "ms": round(ld.ms, 1)}


@router.post("/api/expand")
def post_expand(body: dict = Body(default={})):
    """`expand` — write `<song>.timecode.expanded.json`. Runs on the FILE,
    never on a scratch copy: the expansion is the artefact the whole gate
    agrees on, and it must describe what is on disk."""
    p = proj.current()
    if p.dirty and not body.get("force"):
        from lightdesk.errors import Refused
        raise Refused("save first — `expand` writes the artefact the gate "
                      "reads, and it must describe the file on disk, not "
                      "the document in the editor", kind="dirty")
    return validate.write_expanded(p.path)


@router.post("/api/precompute")
def post_precompute(body: dict = Body(default={})):
    """`precompute` — measure the anchors from the WAV and write the
    `.anchors.npz` sidecar. Runs as a JOB: a stale sidecar means the show
    never reaches LOCKED_HARD and NOTHING fires, so it is worth waiting
    for, but not worth blocking a request thread for."""
    p = proj.current()
    path = p.path
    job = session.start_job("precompute", "precompute %s" % p.key,
                            lambda j: validate.precompute(path))
    return job.as_json()


@router.post("/api/cuesheet")
def post_cuesheet(write: bool = Query(False)):
    """The show on paper (`docs/shows/<song>_show.md`)."""
    p = proj.current()
    md = validate.cue_sheet(p.path)
    out = {"markdown": md, "bytes": len(md), "written": ""}
    if write:
        dst = paths.SHOWS / p.path.name.replace(paths.SHOW_SUFFIX,
                                                "_show.md")
        dst.write_text(md, encoding="utf-8")
        out["written"] = paths.rel(dst)
    return out


@router.get("/api/laws/not_our_verdict")
def get_not_ours():
    """R8, as an endpoint: the two commands the desk PRINTS and does not
    run, plus the last wire result with its date and staleness warning."""
    return {"commands": list(validate.NOT_OUR_VERDICT),
            "wire": validate.wire_chip(),
            "why": "two adversarial critics have returned NOT READY on "
                   "shows whose law table said READY. The app does not "
                   "certify a show."}


@router.get("/api/jobs")
def get_jobs(tail: int = Query(20)):
    return {"jobs": [j.as_json(tail) for j in session.jobs()]}


@router.get("/api/jobs/{job_id}")
def get_job(job_id: str, tail: int = Query(200)):
    j = session.get_job(job_id)
    if j is None:
        from lightdesk.errors import NotFound
        raise NotFound("no job %r" % job_id)
    return j.as_json(tail)


@router.post("/api/jobs/{job_id}/cancel")
def post_cancel(job_id: str):
    j = session.get_job(job_id)
    if j is None:
        from lightdesk.errors import NotFound
        raise NotFound("no job %r" % job_id)
    j.cancel.set()
    return j.as_json(0)
