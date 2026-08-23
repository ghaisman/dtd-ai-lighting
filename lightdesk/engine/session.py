"""
lightdesk/engine/session.py — process-wide setup (LIGHTDESK.md §2.3).

Three jobs, all of them things that must happen exactly once and before any
show is loaded:

  1. `cfg.TIMECODE_EXPAND_WRITE = False`. `tc.load_show()` writes
     `<song>.timecode.expanded.json` as a SIDE EFFECT when a show carries
     pattern or gesture cues. The desk calls `load_show` on a 250 ms
     debounce off a temp copy of a document that is mid-keystroke; without
     this flag every keystroke would rewrite the artifact the gate reads.
     Expansion becomes an explicit action (§2.2.1 R2, `POST /api/expand`).
  2. Quiet the engine's narration. The Director and the loader log at INFO
     by design; a desk that recomputes the laws four times a second would
     print a screenful per edit.
  3. The background JOB registry — stem separation and `transcribe_lanes`
     are minutes long (§7.1, §7.7) and must never block a request.

It also owns the ENGINE PROBE: which of the optional pieces imported, so
the status bar can name a missing file and the command that restores it
rather than the app failing to start (§2.4.3, A11).
"""
from __future__ import annotations

import itertools
import logging
import threading
import time
import traceback
import uuid

_LOCK = threading.RLock()
_STATE: dict = {"ready": False, "probe": {}}

log = logging.getLogger("lightdesk")

_QUIET = ("show.timecode", "show.director", "show.profiles", "dmx.laser",
          "dmx.laser_authored", "dmx.show", "dmx.fixtures",
          "dmx.mover_programs", "effects.base", "effects.led_show",
          "uvicorn.access")

_REQUIRED = ("config", "show.timecode", "show.director", "show.palettes",
             "dmx.laser", "dmx.laser_authored", "dmx.fixtures",
             "dmx.mover_programs", "dmx.scenes", "effects.programs")


# ══════════════════════════════════════════════════════════════════════
# 1. Setup
# ══════════════════════════════════════════════════════════════════════
def setup() -> dict:
    """Idempotent. Returns the engine probe (§2.4.3)."""
    with _LOCK:
        if _STATE["ready"]:
            return _STATE["probe"]
        import config as cfg

        # (1) THE ONE cfg mutation the desk makes at runtime, and it is a
        # write-suppression, never a behaviour change: expansion still
        # happens in memory and `cues` is still the dispatch list.
        cfg.TIMECODE_EXPAND_WRITE = False

        # (2) quiet
        for name in _QUIET:
            logging.getLogger(name).setLevel(logging.WARNING)

        _STATE["probe"] = _probe()
        _STATE["ready"] = True
        return _STATE["probe"]


def probe() -> dict:
    return dict(setup())


def _opt(name: str, fix: str, affects: str) -> dict:
    """Import one OPTIONAL module and report the failure instead of
    raising it. Degrading loudly beats not starting (§2.4.3)."""
    try:
        mod = __import__("lightdesk.engine." + name, fromlist=[name])
    except Exception as e:                                 # noqa: BLE001
        return {"ok": False, "why": "%s: %s" % (type(e).__name__, e),
                "fix": fix, "affects": affects}
    ok, why = True, ""
    probe_fn = getattr(mod, "available", None)
    if callable(probe_fn):
        try:
            ok = bool(probe_fn())
            why = str(getattr(mod, "why", lambda: "")() or "")
        except Exception as e:                             # noqa: BLE001
            ok, why = False, "%s: %s" % (type(e).__name__, e)
    return {"ok": ok, "why": why, "fix": "" if ok else fix,
            "affects": "" if ok else affects}


def _probe() -> dict:
    """What imported, and what the UI should say when it did not."""
    out: dict = {"required": {}, "optional": {}}
    for mod in _REQUIRED:
        try:
            __import__(mod)
            out["required"][mod] = {"ok": True, "why": ""}
        except Exception as e:                             # noqa: BLE001
            out["required"][mod] = {"ok": False,
                                    "why": "%s: %s" % (type(e).__name__, e)}
    # The one fragile import, and it degrades LOUDLY (§2.4.3): the app
    # starts, fidelity 2 is disabled, and the status bar names the file
    # and the command that restores it.
    out["optional"]["harness"] = _opt(
        "harness",
        "git add -f logs/gate/wire_harness/wire_drive.py wire_gate.py "
        "integration_probe.py",
        "preview fidelity 2 — the room view and the WIRE rows")
    out["optional"]["render"] = _opt(
        "render", "lightdesk/engine/render.py is an M2 deliverable",
        "the full render service")
    out["optional"]["laserpreview"] = _opt(
        "laserpreview", "lightdesk/engine/laserpreview.py — the beam-space "
        "canvas' server half",
        "preview fidelity 1 — the beam-space canvas")
    out["ok"] = all(v["ok"] for v in out["required"].values())
    out["degraded"] = [k for k, v in out["optional"].items() if not v["ok"]]
    return out


# ══════════════════════════════════════════════════════════════════════
# 2. Background jobs (§7.1, §7.7)
# ══════════════════════════════════════════════════════════════════════
class Job:
    """One long-running thing, with its own log. Never a coroutine: the
    work is `subprocess.run` and numpy, both of which block."""

    def __init__(self, kind: str, title: str) -> None:
        self.id = "j%s" % uuid.uuid4().hex[:8]
        self.kind = str(kind)
        self.title = str(title)
        self.state = "queued"       # queued running done failed cancelled
        self.pct = 0.0
        self.step = ""
        self.lines: list = []
        self.result: dict = {}
        self.error = ""
        self.started = 0.0
        self.ended = 0.0
        self.seq = 0
        self.cancel = threading.Event()
        self._lock = threading.Lock()

    # -- from the worker ------------------------------------------------
    def emit(self, line) -> None:
        with self._lock:
            self.lines.append(str(line).rstrip())
            if len(self.lines) > 4000:
                del self.lines[:1000]

    def progress(self, pct: float, step: str = "") -> None:
        with self._lock:
            self.pct = max(0.0, min(100.0, float(pct)))
            if step:
                self.step = str(step)

    def cancelled(self) -> bool:
        return self.cancel.is_set()

    # -- to the API -----------------------------------------------------
    def as_json(self, tail: int = 40) -> dict:
        with self._lock:
            end = self.ended or time.time()
            return {"id": self.id, "kind": self.kind, "title": self.title,
                    "state": self.state, "pct": round(self.pct, 1),
                    "step": self.step, "error": self.error,
                    "result": dict(self.result),
                    "started": self.started, "ended": self.ended,
                    "elapsed_s": round(end - self.started, 1)
                    if self.started else 0.0,
                    "lines": list(self.lines[-int(tail):]) if tail else [],
                    "n_lines": len(self.lines)}


_JOBS: dict = {}
_JOB_SEQ = itertools.count(1)


def start_job(kind: str, title: str, fn) -> Job:
    """`fn(job)` runs on its own thread. One live job per KIND — two demucs
    runs on one CPU is slower than one and confuses the cache, and the
    caller gets the running job back instead of an error."""
    with _LOCK:
        for j in _JOBS.values():
            if j.kind == kind and j.state in ("queued", "running"):
                return j
        job = Job(kind, title)
        job.seq = next(_JOB_SEQ)
        _JOBS[job.id] = job
        done = [j for j in sorted(_JOBS.values(), key=lambda x: x.seq)
                if j.state in ("done", "failed", "cancelled")]
        for old in done[:-30]:
            _JOBS.pop(old.id, None)

    def _run() -> None:
        job.started = time.time()
        job.state = "running"
        try:
            out = fn(job)
            if job.cancel.is_set():
                job.state = "cancelled"
            else:
                job.state = "done"
                job.pct = 100.0
                if isinstance(out, dict):
                    job.result = out
        except Exception as e:                             # noqa: BLE001
            job.state = "failed"
            job.error = "%s: %s" % (type(e).__name__, e)
            job.emit(traceback.format_exc())
            log.warning("lightdesk job %s failed: %s", job.kind, job.error)
        finally:
            job.ended = time.time()

    threading.Thread(target=_run, name="lightdesk-%s" % kind,
                     daemon=True).start()
    return job


def get_job(job_id):
    return _JOBS.get(str(job_id))


def jobs() -> list:
    return sorted(_JOBS.values(), key=lambda j: j.seq)


def reset_jobs_for_test() -> None:
    with _LOCK:
        _JOBS.clear()
