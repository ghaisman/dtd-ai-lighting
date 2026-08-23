"""
lightdesk/api/routes_rig.py — THE ONLY OUTBOUND HTTP (LIGHTDESK.md §2.4.4,
§6.7, §0.2).

> **R7.** LIGHTDESK never opens an Art-Net socket. Not behind a flag, not
> behind a confirmation, not in v3.

Two senders on an unacknowledged UDP universe is a beam-safety failure with
no arbitration layer to lose gracefully, and the whole value of the app is
available without it. So every rig audition PROXIES to the running
`soundserver.py`, the one owner of universe 0, and goes through the real
Director under the real authority model.

Exactly two endpoints are called, both on 127.0.0.1:8765:

  * `GET /status` — the interlock probe and the "is the rig there" chip;
  * `POST /show/timecode/{song}/preview/{t}` — park the rig at an instant.

Both are BEST-EFFORT: a connection refusal is a chip that says "soundserver
not running", never an error dialog and never a retry loop.

"Loop the clip on the rig" and "SHOW ON RIG" are NOT built (§10.2). Both
need a new soundserver endpoint (`POST /laser/preview/state`), which is an
engine change with its own gate. The seam is named so it stays cheap: this
file is the only place that would grow, and it would grow one function.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from fastapi import APIRouter, Body

from lightdesk.engine import session
from lightdesk.model import project as proj

session.setup()

import config as cfg                                          # noqa: E402

router = APIRouter()

TIMEOUT_S = 1.5


def base_url() -> str:
    return "http://127.0.0.1:%d" % int(getattr(cfg, "DASHBOARD_PORT", 8765))


def _call(method: str, path: str, timeout: float = TIMEOUT_S) -> dict:
    url = base_url() + path
    req = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as fh:
            body = fh.read().decode("utf-8", "replace")
        try:
            return {"ok": True, "url": url, "json": json.loads(body)}
        except ValueError:
            return {"ok": True, "url": url, "text": body[:2000]}
    except urllib.error.HTTPError as e:
        return {"ok": False, "url": url, "status": e.code,
                "detail": e.read().decode("utf-8", "replace")[:500]}
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        # BEST EFFORT. Not an error dialog, not a retry loop — a chip.
        return {"ok": False, "url": url, "offline": True,
                "detail": "soundserver not running on %s (%s)"
                          % (base_url(), getattr(e, "reason", e))}


@router.get("/api/rig/status")
def rig_status():
    """The "is the rig there" chip. Never blocks the UI for more than
    1.5 s, and offline is a normal state, not a failure."""
    out = _call("GET", "/status")
    out["artnet"] = {"owner": "soundserver.py",
                     "lightdesk_opens_socket": False,
                     "why": "one sender per universe (§0.2 / R7)"}
    out["soundserver_port"] = int(getattr(cfg, "DASHBOARD_PORT", 8765))
    out["lightdesk_port"] = int(getattr(cfg, "LIGHTDESK_PORT", 8766))
    return out


@router.post("/api/rig/preview")
def rig_preview(body: dict = Body(...)):
    """§6.7's one audition mode: SCENE AT THE PLAYHEAD.

    `POST /show/timecode/{song}/preview/{t}` through the running
    soundserver, which dispatches every state cue up to `t` plus the
    one-shots within `cfg.TIMECODE_PREVIEW_TOL_S`. It is the file's own
    truth, on the real rig, from the one process that owns the socket.

    The show must be PUBLISHED for soundserver to know it —
    `load_registry()` skips `_`-prefixed drafts, which is exactly the
    safety this design is built on. A draft says so instead of failing.
    """
    t = float(body.get("t", 0.0))
    p = proj.current_or_none()
    song = str(body.get("song") or (p.key if p is not None else ""))
    from lightdesk import paths
    if paths.is_draft(song):
        return {"ok": False, "draft": True,
                "detail": "%s is a DRAFT — `load_registry()` skips "
                          "`_`-prefixed shows, so soundserver has never "
                          "seen it. That is the point of the prefix (R1). "
                          "PUBLISH first, or audition the published twin."
                          % song}
    out = _call("POST", "/show/timecode/%s/preview/%.3f" % (song, t))
    out["t"] = t
    out["song"] = song
    out["tol_s"] = float(getattr(cfg, "TIMECODE_PREVIEW_TOL_S", 0.2))
    return out


@router.get("/api/rig/not_built")
def not_built():
    """The named seam (§6.7, §10.2), as an endpoint, so the UI can grey the
    buttons with the reason instead of hiding them."""
    return {"show_on_rig": {
        "built": False,
        "why": "needs a new soundserver endpoint (POST "
               "/laser/preview/state) that accepts a raw statement. That is "
               "an engine-side change with its own gate (R4).",
        "seam": "lightdesk/api/routes_rig.py — one function"},
        "loop_on_rig": {
            "built": False,
            "why": "same endpoint, same gate",
            "seam": "lightdesk/api/routes_rig.py"},
        "artnet_from_lightdesk": {
            "built": False,
            "why": "PERMANENTLY out of scope (§0.2). Not behind a flag, not "
                   "behind a confirmation, not in v3."}}
