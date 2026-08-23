"""
lightdesk/api/routes_preview.py — the laser designer's transport
(LIGHTDESK.md §2.3, §6; RD-laser-designer.md Appendix A).

Every route here is a thin shell over `lightdesk.engine.laserpreview` and
`lightdesk.model.laserclip`. No number is computed in this file and none is
computed in the front end (R3 / R9): the browser asks, Python answers, and
the answer is the shipped engine's own.

Routes
    POST /preview/state    {t}                 fidelity-1: the pair at t
    POST /preview/extent   {size,y,angle,...}  authored vs rendered
    GET  /preview/cap      ?y=&dev=            worst_dev_size_cap
    GET  /preview/cap/curve?dev=               the cap line for a lane
    POST /gesture/expand   {cue}               the macro's own steps

    GET  /laser/profile                        the laser fixture numbers
    GET  /laser/shapes                         the 85, with recipes + chips
    GET  /laser/colors | /laser/capabilities | /laser/gestures
    GET  /laser/recipes                        dmx/laser_preview.json verbatim
    GET  /laser/chops      ?from=&y=           the chop filter's own answer
    POST /laser/chop/check {from,to}           one chop's legality
    POST /laser/companion  {y,frames}          the companion size stab

    POST /laser/clip       {t0,t1|section|bars} parse a passage
    POST /laser/clip/check  ...                 the inline refusals
    POST /laser/clip/emit   {clip cues}         what would be written
    POST /laser/curve/cost  {lane,points,...}   1 event · N byte changes
    POST /laser/curve/plan  {lane,points,...}   the cheapest legal form
    POST /laser/curve/cap   {lane,points,y}     the cap line (moving, for angle)
    POST /laser/bounce      {y,to,steps,beats}  the fan_bounce calculator

`/preview/state` and `/gesture/expand` are the two names `web/js/api.js`
already publishes; everything under `/laser/*` is the designer's own and is
namespaced so it can never collide with the catalog router.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from ..engine import laserpreview as lp
from ..errors import DeskError
from ..model import laserclip as clipmod

router = APIRouter()

#: song key -> (RawShow, TimecodeShow). A show costs ~0.1 s to load and does
#: not change while the process lives unless the document is edited; when
#: `model/project.py` is present its OPEN project wins, always.
_LOADED: dict = {}


# ══════════════════════════════════════════════════════════════════════
# The document under the cursor
# ══════════════════════════════════════════════════════════════════════
def _project():
    """The open Project, when the model layer is loaded. The laser half
    never opens a second document: if a project is open, that IS the
    document (§3.2)."""
    try:
        from ..model import project as P            # noqa: WPS433 - optional
    except Exception:                               # noqa: BLE001
        return None
    fn = getattr(P, "current_or_none", None) or getattr(P, "current", None)
    if not callable(fn):
        return None
    try:
        return fn()
    except Exception:                               # noqa: BLE001
        return None


def _load(song: str):
    """(raw dict, loaded show) for one song key — the fallback path when no
    project is open (a test, a probe, a cold start)."""
    from ..engine import showio
    key = str(song or "")
    if not key:
        raise HTTPException(status_code=400,
                            detail="no project open and no `song` given")
    if key in _LOADED:
        return _LOADED[key]
    import show.timecode as tc
    from .. import paths
    raw = showio.load_key(key)
    try:
        show = tc.load_show(paths.show_path(key))
    except tc.TimecodeError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    _LOADED[key] = (raw.raw, show)
    return _LOADED[key]


def _doc(body: dict):
    """(raw, show) for this request: the open project first, `song` second.

    `Project.loaded()` is the desk's ONE validated view of the document,
    cached by its sha — asking it here is what keeps the beam space and the
    law rail looking at the same bytes (§3.2).
    """
    proj = _project()
    if proj is not None:
        show = getattr(proj, "show", None)
        if show is None and hasattr(proj, "loaded"):
            try:
                show = proj.loaded(laws=False).show
            except Exception as e:                  # noqa: BLE001
                raise HTTPException(status_code=422, detail=str(e)) from e
        if show is not None:
            return getattr(proj, "raw", {}) or {}, show
    return _load((body or {}).get("song", ""))


def _guard(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except DeskError as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from e


# ══════════════════════════════════════════════════════════════════════
# 1. The catalogues (the laser half; `routes_catalog.py` may re-export)
# ══════════════════════════════════════════════════════════════════════
@router.get("/laser/profile")
def laser_profile() -> dict:
    return lp.laser_profile()


@router.get("/laser/shapes")
def shapes(refresh: bool = Query(False)) -> dict:
    rows = lp.shape_catalog(refresh)
    return {"shapes": rows, "counts": lp.laser_profile()["counts"],
            "recipes": {"path": lp.recipes()["path"],
                        "present": lp.recipes()["present"],
                        "doc": lp.recipes()["doc"]},
            "families": list(lp.FAMILIES),
            "generators": list(lp.GENERATORS)}


@router.get("/laser/colors")
def colors() -> dict:
    return {"colors": lp.color_catalog()}


@router.get("/laser/capabilities")
def capabilities() -> dict:
    return {"capabilities": lp.capability_catalog()}


@router.get("/laser/gestures")
def gestures(refresh: bool = Query(False)) -> dict:
    return {"gestures": lp.gesture_catalog(refresh)}


@router.get("/laser/recipes")
def recipes() -> dict:
    return lp.recipes()


# ══════════════════════════════════════════════════════════════════════
# 2. The safety queries
# ══════════════════════════════════════════════════════════════════════
@router.post("/preview/state")
def preview_state(body: dict = None) -> dict:
    """Two shapes, one route: with `t` it is FIDELITY 1 — the schedule
    picture at an instant, both units, the bytes and the refusal banner.
    With `params` it is the statement calculator the inspector uses while a
    value is being dragged, before anything is committed."""
    body = body or {}
    if "params" in body:
        return _guard(lp.preview_state, body.get("params") or {},
                      bool(body.get("allow_unverified", False)))
    _raw, show = _doc(body)
    return _guard(lp.schedule_at, show, float(body.get("t", 0.0) or 0.0),
                  float(body.get("dev", 1.0) or 1.0))


@router.post("/preview/extent")
def preview_extent(body: dict = None) -> dict:
    b = body or {}
    if "pattern" in b:
        return _guard(lp.preview_state, b, bool(b.get("allow_unverified")))
    return _guard(lp.preview_extent, float(b.get("size", 0.0) or 0.0),
                  float(b.get("y", 0.0) or 0.0),
                  float(b.get("angle", 0.0) or 0.0),
                  str(b.get("group", "edge")),
                  float(b.get("sel", 0.2) or 0.0),
                  float(b.get("spin", 0.0) or 0.0))


@router.get("/preview/cap")
def preview_cap(y: float = Query(0.7), dev: float = Query(1.0)) -> dict:
    return {"y": y, "dev": dev, "cap": lp.size_cap(y, dev)}


@router.get("/preview/cap/curve")
def preview_cap_curve(dev: float = Query(1.0)) -> dict:
    return {"dev": dev, "points": lp.cap_curve(dev)}


@router.get("/laser/chops")
def chops(from_: str = Query("fan", alias="from"),
          y: float = Query(0.7)) -> dict:
    return lp.chop_targets(from_, y)


@router.post("/laser/chop/check")
def chop_check(body: dict = None) -> dict:
    b = body or {}
    return lp.chop_check(str(b.get("from", "")), str(b.get("to", "")))


@router.post("/laser/companion")
def companion(body: dict = None) -> dict:
    b = body or {}
    return lp.companion_stab(float(b.get("y", 0.7) or 0.0),
                             int(b.get("frames", 6) or 6))


# ══════════════════════════════════════════════════════════════════════
# 3. Gestures
# ══════════════════════════════════════════════════════════════════════
@router.post("/gesture/expand")
def gesture_expand(body: dict = None) -> dict:
    """`{cue: {at:{t_s}, params:{kind,...}}}` — api.js's own shape — or the
    flat `{t, kind, params, unit}` the palette uses while dragging."""
    b = body or {}
    cue = b.get("cue") if isinstance(b.get("cue"), dict) else None
    if cue:
        at = cue.get("at") or {}
        params = dict(cue.get("params") or {})
        kind = str(params.pop("kind", ""))
        t = float(at.get("t_s", b.get("t", 0.0)) or 0.0)
        unit = str(params.get("unit", "both"))
    else:
        params = dict(b.get("params") or {})
        kind = str(b.get("kind", params.pop("kind", "")))
        t = float(b.get("t", 0.0) or 0.0)
        unit = str(b.get("unit", "both"))
    _raw, show = _doc(b)
    return _guard(lp.gesture_cost, show, t, kind, params, unit)


# ══════════════════════════════════════════════════════════════════════
# 4. The clip
# ══════════════════════════════════════════════════════════════════════
def _clip(body: dict):
    raw, show = _doc(body or {})
    b = body or {}
    if b.get("section"):
        return _guard(clipmod.LaserClip.from_section, raw, show,
                      str(b["section"]))
    if b.get("bar0") is not None:
        return _guard(clipmod.LaserClip.from_bars, raw, show,
                      float(b.get("bar0", 0.0)), float(b.get("bar1", 0.0)))
    if b.get("whole"):
        return clipmod.LaserClip.whole_show(raw, show)
    return clipmod.LaserClip.from_window(raw, show,
                                         float(b.get("t0", 0.0) or 0.0),
                                         float(b.get("t1", 0.0) or 0.0),
                                         str(b.get("name", "")))


@router.post("/laser/clip")
def clip(body: dict = None) -> dict:
    return _clip(body).as_json()


@router.post("/laser/clip/check")
def clip_check(body: dict = None) -> dict:
    c = _clip(body)
    found = c.check()
    return {"findings": found,
            "refusals": sum(1 for f in found if f["severity"] == "refuse"),
            "warnings": sum(1 for f in found if f["severity"] == "warn"),
            "cost": c.cost()}


@router.post("/laser/frames")
def clip_frames(body: dict = None) -> dict:
    """Fidelity 1 for a whole passage, at the DMX rate, in one call — what
    the live clip preview plays against the audio clock (§6.3).

    Every rendered size in it came from `preview_extent()`, so a tall shape
    visibly shrinking as it rotates is the ENGINE shrinking it, never an
    animation of ours.
    """
    b = body or {}
    _raw, show = _doc(b)
    if b.get("section") or b.get("bar0") is not None or b.get("whole"):
        c = _clip(b)
        t0, t1 = c.t0, c.t1
    else:
        t0 = float(b.get("t0", 0.0) or 0.0)
        t1 = float(b.get("t1", 0.0) or 0.0)
    return _guard(lp.clip_frames, show, t0, t1,
                  float(b.get("dev", 1.0) or 1.0),
                  int(b.get("max_frames", 4000) or 4000))


@router.post("/laser/clip/emit")
def clip_emit(body: dict = None) -> dict:
    """What this passage would write — the cues themselves, unchanged.

    The emit is the identity on an untouched clip (that is the round-trip
    proof), so this route is how a designer SEES the file before saving it.
    Writing is `POST /project/save`, and nothing here touches disk.
    """
    c = _clip(body)
    return {"cues": c.emit(), "order": list(c.order),
            "n": len(c.emit()), "added": len(c.added),
            "removed": sorted(c.removed)}


# ══════════════════════════════════════════════════════════════════════
# 5. Curves
# ══════════════════════════════════════════════════════════════════════
@router.post("/laser/curve/cost")
def curve_cost(body: dict = None) -> dict:
    b = body or {}
    _raw, show = _doc(b)
    base = b.get("state")
    if not isinstance(base, dict):
        st = lp.pair_state(show, float(b.get("t", 0.0) or 0.0))
        base = st["L"] if str(b.get("unit", "L")) != "R" else st["R"]
    return _guard(lp.curve_cost, show, base, str(b.get("lane", "size")),
                  b.get("points") or [], str(b.get("unit", "L")),
                  float(b.get("bpm", 0.0) or 0.0))


@router.post("/laser/curve/plan")
def curve_plan(body: dict = None) -> dict:
    b = body or {}
    _raw, show = _doc(b)
    bpm = float(b.get("bpm", 0.0) or getattr(show, "bpm", 0.0) or 0.0)
    return lp.curve_plan(str(b.get("lane", "size")), b.get("points") or [],
                         float(b.get("beats", 1.0) or 1.0), bpm,
                         bool(b.get("monotone", True)))


@router.post("/laser/curve/cap")
def curve_cap(body: dict = None) -> dict:
    """The cap line under a curve — flat for `size`, MOVING for `angle`."""
    b = body or {}
    return lp.curve_cap(str(b.get("lane", "size")), b.get("points") or [],
                        float(b.get("y", 0.7) or 0.0),
                        str(b.get("pattern", "") or ""),
                        float(b.get("angle", 0.0) or 0.0),
                        float(b.get("dev", 1.0) or 1.0))


@router.post("/laser/bounce")
def bounce(body: dict = None) -> dict:
    b = body or {}
    _raw, show = _doc(b)
    bpm = float(b.get("bpm", 0.0) or getattr(show, "bpm", 0.0) or 90.0)
    return lp.bounce_calc(float(b.get("y", 0.7) or 0.0),
                          float(b.get("to", 0.35) or 0.0),
                          int(b.get("steps", 8) or 8),
                          float(b.get("beats", 2.0) or 2.0), bpm)


@router.get("/laser/refusals")
def refusals() -> dict:
    """The engine counters the refusal banner lists. Zero on all of them is
    the shipping bar (§6.3)."""
    return lp._refusal_snapshot()
