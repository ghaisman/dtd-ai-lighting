"""
lightdesk/api/routes_catalog.py — `GET /catalog/*`, `GET /profile/fixture`
(LIGHTDESK.md §5.1, §2.4.5).

Everything here is enumerated from the live engine at request time (cached
by the mtime of the bench table and the gesture registry), so a bench
session that unlocks a byte shows up on a browser refresh.
"""
from __future__ import annotations

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse

from lightdesk import paths
from lightdesk.engine import catalog as catalog_mod
from lightdesk.engine import profile as profile_mod
from lightdesk.errors import NotFound

router = APIRouter()


@router.get("/api/catalog")
def get_catalog(reload: bool = Query(False)):
    """The whole library. ~118 kB — one fetch at boot, then cached in the
    browser until a `reload` is asked for."""
    return catalog_mod.reload() if reload else catalog_mod.catalog()


@router.get("/api/catalog/counts")
def get_counts():
    return catalog_mod.catalog()["meta"]


@router.get("/api/catalog/{name}")
def get_section(name: str):
    return catalog_mod.section(name)


@router.post("/api/catalog/reload")
def post_reload():
    """§5.1's "reload catalogs" action: re-read `dmx/laser_bench.json` and
    `docs/shows/_gestures.json` and clear the engine's own caches."""
    cat = catalog_mod.reload()
    return {"ok": True, "counts": cat["meta"]["counts"],
            "built": cat["meta"]["built"]}


@router.get("/api/profile/fixture")
def get_profile():
    """THE FIXTURE PROFILE — every constant the UI draws (§2.4.5). No
    numeric constant from this payload may appear as a literal in
    `lightdesk/web/js/**` (R9)."""
    return profile_mod.fixture_profile()


@router.get("/api/profile/forbidden_literals")
def get_forbidden():
    """What `scripts/check_lightdesk.py` greps the front end for, generated
    from the profile itself so the check cannot drift from the thing it
    checks."""
    return {"literals": profile_mod.forbidden_literals(),
            "rule": "R9 — no fixture-profile constant may be a literal in "
                    "lightdesk/web/js/**"}


@router.get("/api/bench/shape/{group}/{sel}")
def get_shape_photo(group: str, sel: int):
    """§6.2's photo slot. Eighty-five shots is one bench evening, and it
    converts the browser from inference to evidence."""
    p = paths.LOGS / "bench" / "shapes" / ("%s_%d.jpg" % (group, int(sel)))
    if not p.exists():
        raise NotFound("no bench photo at %s — the browser draws the glyph "
                       "with its APPROX badge instead" % paths.rel(p))
    return FileResponse(str(p), media_type="image/jpeg")
