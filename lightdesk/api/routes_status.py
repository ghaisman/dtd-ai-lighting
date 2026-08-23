"""
lightdesk/api/routes_status.py — what the desk is, and what it is missing.

`GET /api/status` is the status bar's whole feed: the version, the repo it
is looking at, which routers mounted, which optional pieces DEGRADED and
what restores them (§2.4.3), what show is open, and — stated explicitly
because it is the one promise a user cannot verify by looking —
**no Art-Net socket is open** (§0.2 / R7).

LAYOUT NOTE. §2.3 gives `app.py` the job of "FastAPI app factory; mounts
api/ and web/" and names no home for the status route. It lives here rather
than inside the factory for one concrete reason: `scripts/check_lightdesk.py`
group 10 proves that every route `web/js/api.js` calls actually exists, and
it discovers routes by scanning `lightdesk/api/*.py`. A route declared
inside the factory function is invisible to that check, which would turn the
single most-called endpoint in the app into the one endpoint nothing
verifies. The paths are unchanged.
"""
from __future__ import annotations

import os
import time

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from lightdesk import __version__, paths
from lightdesk.engine import session

router = APIRouter()

BOOT_T = time.time()


@router.get("/api/status")
def status():
    from lightdesk.app import BOOT
    from lightdesk.model import project as proj

    p = proj.current_or_none()
    probe = session.probe()
    return {"app": "lightdesk", "version": __version__,
            "root": paths.rel(paths.ROOT),
            "uptime_s": round(time.time() - (BOOT.get("t") or BOOT_T), 1),
            "engine": probe,
            "routers": {"mounted": list(BOOT.get("mounted") or ()),
                        "missing": dict(BOOT.get("missing") or {})},
            "web": {"present": (paths.WEB / "index.html").exists(),
                    "dir": paths.rel(paths.WEB)},
            "open": (None if p is None else
                     {"key": p.key, "path": paths.rel(p.path),
                      "draft": paths.is_draft(p.path),
                      "dirty": p.dirty, "sha": p.sha}),
            "open_on_boot": os.environ.get("LIGHTDESK_OPEN", ""),
            "jobs": [j.as_json(0) for j in session.jobs()
                     if j.state in ("queued", "running")],
            "artnet": {"socket_opened": False,
                       "why": "LIGHTDESK never opens an Art-Net socket "
                              "(§0.2 / R7); soundserver.py owns universe 0"},
            "verdict": {"ours": False,
                        "why": "R8 — the desk's own verdict is never READY. "
                               "`python -m show.timecode laws` is the file, "
                               "wire_gate.py is the render, the booted "
                               "server is the room."}}


@router.get("/api/health", response_class=PlainTextResponse)
def health():
    return "ok"
