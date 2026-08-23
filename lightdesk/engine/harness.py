"""
lightdesk/engine/harness.py — THE ONE IMPORT SITE for the wire harness
(LIGHTDESK.md §2.4.3).

`logs/gate/wire_harness/wire_drive.py` is the preview renderer every RD
document names, and `logs/` is gitignored, so on a fresh clone the file may
simply not be there. §2.4.3 rules two things, both required:

  1. the three files the gate already depends on are force-added to git
     (`wire_drive.py`, `wire_gate.py`, `integration_probe.py`) — a TRACKING
     change, not a code change;
  2. this module is the SINGLE place that puts `logs/gate/wire_harness` on
     `sys.path`. **If the import fails the app starts anyway**, fidelity 2
     (the wire render and the room view) is disabled, and the status bar
     names the missing file and the command that restores it.

Degrading loudly beats not starting. `available()` is the whole contract;
`why()` is what the status bar prints.

Nothing here wraps, copies or "improves" `wire_drive.render()`. It is
re-exported by name so `lightdesk.engine.render` calls the same function
`logs/gate/wire_harness/wire_gate.py` calls, which is the only reason the
preview can be trusted (§9.4 group 1).
"""
from __future__ import annotations

import os
import sys

# ── repo root, and the harness directory ──────────────────────────────
try:                                            # the one place paths live
    from ..paths import ROOT as _ROOT, WIRE_HARNESS as _WH
    ROOT = str(_ROOT)
    HARNESS_DIR = str(_WH)
except Exception:                               # pragma: no cover - bootstrap
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    HARNESS_DIR = os.path.join(ROOT, "logs", "gate", "wire_harness")

#: The command that restores the missing file, printed verbatim in the UI.
RESTORE_CMD = ("git add -f logs/gate/wire_harness/wire_drive.py "
               "logs/gate/wire_harness/wire_gate.py "
               "logs/gate/wire_harness/integration_probe.py")

_WIRE_DRIVE = None
_ERROR = ""

# The names re-exported when the harness is present. Every one is used by
# `lightdesk.engine.render`; nothing else in the package may import
# `wire_drive` directly.
_EXPORTS = ("render", "load_cached", "load_show", "reset_room_state",
            "FakeLink", "quiet_logs", "dead_event_probe", "one_shot_cues",
            "gate_cache_path", "MASTER_HZ")

render = None
load_cached = None
load_show = None
reset_room_state = None
FakeLink = None
quiet_logs = None
dead_event_probe = None
one_shot_cues = None
gate_cache_path = None
MASTER_HZ = 200.0


def _try_import() -> None:
    """Import once. Never raises: a missing harness is a DEGRADED app."""
    global _WIRE_DRIVE, _ERROR
    if _WIRE_DRIVE is not None or _ERROR:
        return
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    if not os.path.isfile(os.path.join(HARNESS_DIR, "wire_drive.py")):
        _ERROR = ("logs/gate/wire_harness/wire_drive.py is missing "
                  "(logs/ is gitignored). Restore it with:  " + RESTORE_CMD)
        return
    if HARNESS_DIR not in sys.path:
        sys.path.insert(0, HARNESS_DIR)
    try:
        import wire_drive as wd                                   # noqa: E402
    except Exception as exc:                     # pragma: no cover - env
        _ERROR = "wire_drive.py failed to import: %r" % (exc,)
        return
    missing = [n for n in _EXPORTS if not hasattr(wd, n)]
    if missing:
        _ERROR = ("wire_drive.py is present but does not export %s — the "
                  "harness has changed shape under the app"
                  % ", ".join(sorted(missing)))
        return
    _WIRE_DRIVE = wd
    g = globals()
    for n in _EXPORTS:
        g[n] = getattr(wd, n)


# Resolved at import. `_try_import()` never raises, so an eager attempt
# costs nothing and means the re-exported names below are bound (or left
# None) before any caller looks at them.
_try_import()


def available() -> bool:
    """True when fidelity 2 (the full wire render) can be built."""
    _try_import()
    return _WIRE_DRIVE is not None


def why() -> str:
    """'' when available; otherwise the sentence the status bar prints."""
    _try_import()
    return _ERROR


def module():
    """The `wire_drive` module itself, or None. Used by the render service
    to reach `wire_drive._Shared` / `wire_drive.Director` for the render
    OBSERVATION taps (lightdesk/engine/render.py §taps) — never to
    reimplement anything in it."""
    _try_import()
    return _WIRE_DRIVE


def status() -> dict:
    """The status-bar payload."""
    _try_import()
    return {"available": _WIRE_DRIVE is not None,
            "path": os.path.join(HARNESS_DIR, "wire_drive.py"),
            "reason": _ERROR,
            "restore_cmd": RESTORE_CMD}
