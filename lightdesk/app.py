"""
lightdesk/app.py — the FastAPI app factory (LIGHTDESK.md §2.2, §2.3).

    .venv\\Scripts\\python.exe -m lightdesk      -> http://127.0.0.1:8766

COEXISTING WITH SOUNDSERVER is the designed state, not a compromise:

| resource            | soundserver      | lightdesk                  |
|---------------------|------------------|----------------------------|
| HTTP port           | 8765             | **8766**                   |
| audio input device  | captures         | never opens one            |
| audio output        | none             | the browser's, via WebAudio|
| docs/shows/*.json   | reads at boot    | writes (BY DESIGN — §2.2.1)|
| Art-Net UDP         | **owns it**      | **never opens a socket**   |

Both run at once and normally should: design on 8766, watch the room on
8765. `soundserver.py` is not modified by this build — not one line.

DEGRADATION IS LOUD, NEVER FATAL (A11). The optional routers — the preview
renderer and the laser designer's server half — are mounted when they
import and reported when they do not. The desk starts with soundserver
down, with `wire_drive.py` absent, with no sidecar and with no annex.
"""
from __future__ import annotations

import importlib
import logging
import os
import time

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from lightdesk import __version__, errors, paths
from lightdesk.engine import session

log = logging.getLogger("lightdesk")

# Routers this build owns. A failure here is a real failure.
_CORE_ROUTERS = ("routes_status", "routes_catalog", "routes_project",
                 "routes_laws", "routes_audio", "routes_rig")
# Routers other builders own (§0.3: fidelity 1 in M1, fidelity 2 in M2).
# Absent is a NORMAL state that the status bar names.
_OPTIONAL_ROUTERS = {
    "routes_preview": "the beam-space canvas' server half (fidelity 1) — "
                      "lightdesk/api/routes_preview.py",
    "routes_render": "the full render service (fidelity 2, M2) — "
                     "lightdesk/api/routes_render.py",
}

BOOT: dict = {"t": 0.0, "mounted": [], "missing": {}, "probe": {}}


def create_app() -> FastAPI:
    t0 = time.time()
    paths.ensure_dirs()
    probe = session.setup()

    app = FastAPI(title="LIGHTDESK", version=__version__,
                  docs_url="/api/docs", redoc_url=None,
                  openapi_url="/api/openapi.json")
    errors.install(app)

    mounted, missing = [], {}
    for name in _CORE_ROUTERS:
        mod = importlib.import_module("lightdesk.api." + name)
        app.include_router(mod.router)
        mounted.append(name)
    for name, why in _OPTIONAL_ROUTERS.items():
        try:
            mod = importlib.import_module("lightdesk.api." + name)
        except Exception as e:                             # noqa: BLE001
            missing[name] = {"why": why,
                             "error": "%s: %s" % (type(e).__name__, e)}
            continue
        app.include_router(mod.router)
        mounted.append(name)

    BOOT.update(t=t0, mounted=mounted, missing=missing, probe=probe)

    # `/api/status` and `/api/health` live in api/routes_status.py, not
    # here — see that module's LAYOUT NOTE.

    # ── the front end, served straight off disk (no build step) ──────
    web = paths.WEB
    if (web / "index.html").exists():
        for sub in ("js", "css", "assets"):
            d = web / sub
            if d.is_dir():
                app.mount("/" + sub, StaticFiles(directory=str(d)),
                          name=sub)

        @app.get("/")
        def index():                                       # noqa: ANN202
            return FileResponse(str(web / "index.html"))
    else:
        @app.get("/")
        def no_index():                                    # noqa: ANN202
            # Degrade loudly: the backend is up and the API works; say so
            # and name what is missing rather than returning a 404.
            return JSONResponse({
                "app": "lightdesk", "version": __version__,
                "web": "lightdesk/web/index.html is not present yet",
                "api": "/api/status, /api/catalog, /api/profile/fixture, "
                       "/api/shows, /api/docs",
                "engine": probe})

    log.info("LIGHTDESK %s ready in %.2f s (%d routers, %d missing)",
             __version__, time.time() - t0, len(mounted), len(missing))
    return app


def boot_report(host: str, port: int) -> str:
    """What `python -m lightdesk` prints before uvicorn takes the console."""
    import config as cfg
    probe = session.setup()
    lines = ["LIGHTDESK %s  —  the show authoring desk" % __version__,
             "  http://%s:%d" % (host, port),
             "  repo   %s" % paths.ROOT,
             "  shows  %s" % paths.rel(paths.SHOWS)]
    ss = int(getattr(cfg, "DASHBOARD_PORT", 8765))
    lines.append("  soundserver is expected on 127.0.0.1:%d — both run at "
                 "once and normally should" % ss)
    lines.append("  Art-Net: NOT opened by this process. soundserver.py owns "
                 "universe 0.")
    bad = [k for k, v in probe.get("required", {}).items() if not v["ok"]]
    if bad:
        lines.append("  ENGINE INCOMPLETE: %s" % ", ".join(bad))
        for k in bad:
            lines.append("      %s: %s" % (k, probe["required"][k]["why"]))
    for k, v in probe.get("optional", {}).items():
        if not v["ok"]:
            lines.append("  degraded: %s — %s" % (k, v.get("affects", "")))
            if v.get("fix"):
                lines.append("      fix: %s" % v["fix"])
    lines.append("  the desk never says READY. `python -m show.timecode "
                 "laws` is the file; wire_gate.py is the render; the booted")
    lines.append("  server is the room.")
    return "\n".join(lines)
