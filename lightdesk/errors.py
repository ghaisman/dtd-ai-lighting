"""
lightdesk/errors.py — the refusal boundary (LIGHTDESK.md §2.3).

One rule, and it is R15's: when the engine refuses something, the desk
reports THE ENGINE'S OWN MESSAGE. It never paraphrases a `TimecodeError`,
never re-words a bench reason, never invents a friendlier sentence. The
whole value of the app is that the number on screen is the number the gate
computed, and a rewritten error is the first place that stops being true.
"""
from __future__ import annotations


class DeskError(Exception):
    """Anything the desk itself refuses. `status` is the HTTP code; `kind`
    is a machine-readable tag the front end can key on; `detail` is free
    text that is shown VERBATIM."""

    status = 400
    kind = "desk"

    def __init__(self, detail: str, *, kind: str = "", status: int = 0,
                 extra: dict = None) -> None:
        super().__init__(detail)
        self.detail = str(detail)
        if kind:
            self.kind = kind
        if status:
            self.status = int(status)
        self.extra = dict(extra or {})

    def as_json(self) -> dict:
        out = {"error": self.kind, "detail": self.detail}
        out.update(self.extra)
        return out


class NotFound(DeskError):
    status = 404
    kind = "not_found"


class Refused(DeskError):
    """A legal request the desk declines on a rule of its own — the draft
    rule, `allow_unverified`, a publish gate that did not pass."""
    status = 409
    kind = "refused"


class EngineRefused(DeskError):
    """`show.timecode` said no. `detail` is its sentence, untouched."""
    status = 422
    kind = "timecode"


class Conflict(DeskError):
    """The file on disk moved under us (someone hand-edited it, or a
    builder ran). Never resolved silently — §3.3's doctrine."""
    status = 409
    kind = "stale"


def install(app) -> None:
    """Wire the handlers onto a FastAPI app."""
    from fastapi.responses import JSONResponse

    from lightdesk.paths import PathError

    @app.exception_handler(DeskError)
    async def _desk(_req, exc: DeskError):                   # noqa: ANN001
        return JSONResponse(status_code=exc.status, content=exc.as_json())

    @app.exception_handler(PathError)
    async def _path(_req, exc: PathError):                   # noqa: ANN001
        # A name that must never be joined onto a directory. The browser
        # cannot browse disk (§7.1), so every user-supplied name funnels
        # through `paths.safe_key()` — and a traversal attempt is a plain
        # 400 with the rule, not a stack trace.
        return JSONResponse(status_code=400,
                            content={"error": "bad_name",
                                     "detail": str(exc)})
