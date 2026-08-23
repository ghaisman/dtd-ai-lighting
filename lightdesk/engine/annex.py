"""
lightdesk/engine/annex.py — `docs/shows/<song>_timeline.json`
(LIGHTDESK.md §7.5, §7.6, §7.7, §10.2).

The annex is the VERIFIED music: the grid with its evidence, the landmarks
with their ± and their confidence, the fingerprint landmarks the hard lock
is built from, and the transcribed onset lanes with a dozen parallel detail
columns per onset.

Three rules:

  * **It is read-only in v1** (§10.2). Every number in it needs two
    independent methods and a written `grid_evidence` entry; an editor that
    makes it easy to write one lightly is worse than no editor. `write()`
    exists and REFUSES, naming the process that is the real answer.
  * **No annex, no timeline** (§7.1 gate 3). A song with no annex opens the
    ANNEX stage, not the editing surface.
  * **The annex always wins** over the transcription (§7.7). Its
    `landmark_checks` rows are surfaced as a PASS/FAIL panel.

`tools/transcribe_lanes.py` is per-song hardcoded (a `SONGS` dict and an
argparse `choices=`). RULING (§7.1): LIGHTDESK generates the proposed
`SONGS` entry into `docs/design/patches/transcribe_<key>.py.txt` with the
command to apply it, and a human reviews and edits the tool. **The app never
edits `tools/transcribe_lanes.py`.**
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from lightdesk import paths
from lightdesk.engine import session
from lightdesk.errors import NotFound, Refused

session.setup()

import config as cfg                                          # noqa: E402


READONLY_WHY = (
    "the annex is READ-ONLY in LIGHTDESK v1 (§10.2). It is normative: every "
    "number in it needs two independent methods and a written "
    "`grid_evidence` entry (CHOREO_PROCESS §1.3). An editor that makes it "
    "easy to write one lightly is worse than no editor. Fix the annex with "
    "the process, or re-run tools/transcribe_lanes.py."
)


# ══════════════════════════════════════════════════════════════════════
# Read
# ══════════════════════════════════════════════════════════════════════
def path_for(key: str) -> Path:
    return paths.annex_path(key)


def exists(key: str) -> bool:
    return path_for(key).exists()


def load(key: str) -> dict:
    """The whole annex, or `{}` when there is none. Absence is NOT an error
    here — it is a pipeline STAGE (§7.1), and the caller decides."""
    p = path_for(key)
    if not p.exists():
        return {}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {"_error": "%s: %s" % (paths.rel(p), e)}
    return d if isinstance(d, dict) else {}


def write(key: str, data: dict) -> dict:
    raise Refused(READONLY_WHY, kind="annex_readonly",
                  extra={"path": paths.rel(path_for(key)),
                         "process": "docs/shows/CHOREO_PROCESS.md §1.3",
                         "tool": ".venv\\Scripts\\python.exe "
                                 "tools/transcribe_lanes.py --song <key>"})


# ══════════════════════════════════════════════════════════════════════
# Summary — what the ruler, the overview and the ANNEX chip draw
# ══════════════════════════════════════════════════════════════════════
def summary(d: dict) -> dict:
    """Everything except the big parallel columns. Overthinker's lane detail
    alone is a dozen columns of a thousand numbers; the ribbons fetch it
    lane by lane (`lanes()`), and the summary stays small enough to ship
    inside `GET /api/project`."""
    if not d:
        return {"present": False}
    if d.get("_error"):
        return {"present": False, "error": d["_error"]}
    bpm = d.get("bpm") or {}
    lanes = d.get("lanes") or {}
    onset_lanes = {}
    for name in getattr(cfg, "TIMECODE_LANES", ()):
        v = lanes.get(name)
        if isinstance(v, list):
            onset_lanes[name] = {"n": len(v),
                                 "kind": ("segments"
                                          if v and isinstance(v[0], dict)
                                          else "onsets"),
                                 "detail": name in (lanes.get("detail") or {})}
    return {
        "present": True,
        "song": str(d.get("song", "")),
        "source_file": str(d.get("source_file", "")),
        "duration_s": float(d.get("duration_s", 0.0) or 0.0),
        "analysis": d.get("analysis") or {},
        "grid": {"bpm": bpm.get("value"), "constant": bpm.get("constant"),
                 "downbeat0_s": bpm.get("downbeat0_s"),
                 "beat_period_s": bpm.get("beat_period_s"),
                 "bar_s": bpm.get("bar_s"),
                 "beats_per_bar": bpm.get("beats_per_bar"),
                 "fitted_bpm": bpm.get("fitted_bpm"),
                 "uncertainty_bpm": bpm.get("uncertainty_bpm"),
                 "confidence": bpm.get("grid_confidence"),
                 # §4.2.3: hovering the ruler shows the PROVENANCE. It is
                 # the annex's own evidence list, verbatim.
                 "evidence": list(bpm.get("grid_evidence") or []),
                 "tracker_cross_check": bpm.get("tracker_cross_check") or {}},
        "landmarks": list(d.get("landmarks") or []),
        "fingerprint_landmarks": list(d.get("fingerprint_landmarks") or []),
        "lanes": onset_lanes,
        "lane_meta": {"schema": lanes.get("schema"),
                      "generated": lanes.get("generated"),
                      "tool": lanes.get("tool"),
                      "normative": lanes.get("normative"),
                      "grid": lanes.get("grid") or {},
                      "methods": lanes.get("methods") or {},
                      "gates": lanes.get("gates") or {},
                      "detail_key": lanes.get("detail_key") or {},
                      "steps_key": lanes.get("steps_key"),
                      "notes": list(lanes.get("notes") or [])},
        # §7.6: not every shipped annex carries a top-level `sections` key —
        # Overthinker's does not — so `coverage` is the reliable proposal
        # source and its absence must not be an error.
        "sections": list(d.get("sections") or []),
        "coverage": list(lanes.get("coverage") or []),
        "landmark_checks": list(lanes.get("landmark_checks") or []),
        "confidence": lanes.get("confidence") or {},
        "density_for_L4": lanes.get("density_for_L4") or {},
        "wub_lfo": list(lanes.get("wub_lfo") or []),
        "caveats": {k: v for k, v in (d.get("analysis") or {}).items()
                    if str(k).endswith("caveat")},
    }


def lanes(d: dict, lane: str) -> dict:
    """One onset lane with EVERY annex column, unrounded (§4.2.5).

    Hovering an onset shows `t`, `conf`/`agree`, `sub`, `res_ms`, `offgrid`,
    `db`, `step_db`, `lvl` — the numbers as measured, because the tolerance
    is part of the datum.
    """
    ln = (d.get("lanes") or {})
    if lane not in ln:
        raise NotFound("no lane %r in this annex (has: %s)"
                       % (lane, ", ".join(sorted(k for k in ln
                                                 if isinstance(ln[k],
                                                               list)))))
    rows = ln.get(lane)
    detail = (ln.get("detail") or {}).get(lane) or {}
    steps = (ln.get("steps") or {}).get(lane)
    return {"lane": lane, "n": len(rows) if isinstance(rows, list) else 0,
            "t": rows, "detail": detail,
            "detail_key": ln.get("detail_key") or {},
            "steps": steps, "steps_key": ln.get("steps_key"),
            "confidence": (ln.get("confidence") or {}).get(lane) or {},
            "groove_map_drops": (ln.get("groove_map_drops")
                                 or {}).get(lane) or {}}


def cross_check(d: dict, header: dict) -> dict:
    """§4.5.5's ANNEX chip cross-check, stated as numbers the UI prints.

    The comparisons are the ones the validator already makes (grid ±0.05
    BPM, downbeat ±0.010 s, every anchor against `fingerprint_landmarks`
    ±50 ms). This is the same question asked early so a designer sees a
    mismatch while authoring instead of at gate time; the VALIDATOR's rows
    remain the verdict.
    """
    if not d:
        return {"present": False}
    bpm = d.get("bpm") or {}
    g = header.get("grid") or {}
    rows = []
    try:
        d_bpm = float(g.get("bpm", 0)) - float(bpm.get("value", 0))
        rows.append({"check": "grid bpm", "pass": abs(d_bpm) <= 0.05,
                     "detail": "show %.4f vs annex %.4f (%+0.4f, tol 0.05)"
                               % (float(g.get("bpm", 0)),
                                  float(bpm.get("value", 0)), d_bpm)})
    except (TypeError, ValueError):
        pass
    try:
        d_db = float(g.get("downbeat0_s", 0)) - float(bpm.get("downbeat0_s",
                                                              0))
        rows.append({"check": "downbeat0_s", "pass": abs(d_db) <= 0.010,
                     "detail": "show %.4f vs annex %.4f (%+0.1f ms, tol "
                               "10 ms)" % (float(g.get("downbeat0_s", 0)),
                                           float(bpm.get("downbeat0_s", 0)),
                                           1000.0 * d_db)})
    except (TypeError, ValueError):
        pass
    fps = [float(x.get("t", 0.0)) for x in
           (d.get("fingerprint_landmarks") or [])]
    miss = []
    for a in (header.get("hard_lock") or {}).get("anchors") or []:
        t = float(a.get("t", 0.0))
        near = min((abs(t - f) for f in fps), default=1e9)
        if near > 0.050:
            miss.append({"t": t, "nearest_ms": round(near * 1000.0, 1)})
    rows.append({"check": "anchors vs fingerprint_landmarks",
                 "pass": not miss,
                 "detail": ("every anchor within 50 ms of a fingerprint "
                            "landmark" if not miss else
                            "%d anchor(s) with no landmark within 50 ms: %s"
                            % (len(miss), ", ".join("%.3f s (%.0f ms)"
                                                    % (m["t"],
                                                       m["nearest_ms"])
                                                    for m in miss[:4])))})
    rows.extend([{"check": r.get("check", ""), "pass": bool(r.get("pass")),
                  "detail": str(r.get("detail", "")), "source": "annex"}
                 for r in ((d.get("lanes") or {}).get("landmark_checks")
                           or [])])
    return {"present": True, "rows": rows,
            "failed": sum(1 for r in rows if not r["pass"])}


# ══════════════════════════════════════════════════════════════════════
# The transcribe hook (§7.7) — a SUBPROCESS, never an import
# ══════════════════════════════════════════════════════════════════════
def tool_songs() -> dict:
    """`tools.transcribe_lanes.SONGS`, read live. Importing the module for
    its TABLE is not importing the detector: nothing is run, and the table
    is the only place the tag ⇄ wav ⇄ annex mapping exists."""
    try:
        sys.path.insert(0, str(paths.ROOT))
        import tools.transcribe_lanes as tl                # noqa: WPS433
        return dict(tl.SONGS)
    except Exception:                                      # noqa: BLE001
        return {}


def song_entry(key: str) -> dict:
    """The `SONGS` row for a show key, matched by its annex file name (the
    only field that ties the two together), then by the WAV."""
    want_annex = ("docs/shows/%s" % path_for(key).name).lower()
    for name, row in tool_songs().items():
        if str(row.get("timeline", "")).replace("\\", "/").lower() \
                == want_annex:
            return {"song": name, **row}
    return {}


def tag_for(key: str, source_file: str = "") -> str:
    """The stem-cache tag. From the tool's own table when the song is in it;
    otherwise a slug of the WAV stem, which is what a NEW song would get."""
    row = song_entry(key)
    if row.get("tag"):
        return str(row["tag"])
    stem = Path(str(source_file or key)).stem
    slug = "".join(ch if ch.isalnum() else "_" for ch in stem.lower())
    return slug.strip("_")[:48] or paths.published_key(key)


def python_exe() -> str:
    """The interpreter the pipeline runs under: this repo's `.venv`, which
    is where demucs 4.0.1 and torch live. `.venv-mm` is the madmom sidecar
    and `transcribe_lanes` shells out to it itself when it needs M3/M4."""
    for cand in (paths.ROOT / ".venv" / "Scripts" / "python.exe",
                 paths.ROOT / ".venv" / "bin" / "python"):
        if cand.exists():
            return str(cand)
    return sys.executable


def transcribe_command(key: str, *, no_demucs: bool = False,
                       no_write: bool = False) -> list:
    row = song_entry(key)
    if not row:
        raise Refused(
            "tools/transcribe_lanes.py has no `SONGS` entry for %r. It is "
            "per-song hardcoded (a SONGS dict and an argparse choices=), and "
            "LIGHTDESK never edits that file (§7.1). Ask for the patch and a "
            "human applies it." % key,
            kind="no_songs_entry",
            extra={"patch": "/api/annex/%s/patch" % key})
    cmd = [python_exe(), str(paths.ROOT / "tools" / "transcribe_lanes.py"),
           "--song", str(row["song"])]
    if no_demucs:
        cmd.append("--no-demucs")
    if no_write:
        cmd.append("--no-write")
    return cmd


def run_transcribe(job, key: str, **kw) -> dict:
    """Run the tool as a subprocess and stream its output into the job log.

    §7.7 is explicit: the app RUNS it; it never imports the detector and
    never forks it. On completion the caller re-reads the annex, rebuilds
    the onset ribbons and offers to play `logs/gate/lanes_<tag>_click.wav`.
    """
    cmd = transcribe_command(key, **kw)
    job.emit("$ " + " ".join(cmd))
    t0 = time.time()
    proc = subprocess.Popen(cmd, cwd=str(paths.ROOT), stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", bufsize=1,
                            env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    try:
        for line in proc.stdout:                           # noqa: WPS440
            job.emit(line)
            if job.cancelled():
                proc.terminate()
                break
    finally:
        rc = proc.wait()
    tag = tag_for(key)
    click = paths.GATE / ("lanes_%s_click.wav" % tag)
    return {"ok": rc == 0, "returncode": rc,
            "elapsed_s": round(time.time() - t0, 1),
            "annex": paths.rel(path_for(key)),
            "annex_present": exists(key),
            "click_wav": paths.rel(click) if click.exists() else "",
            "listen_gate": "the drop tools stay locked until the operator "
                           "ticks \"I listened to %s\" — the one stage where "
                           "a human ear is the gate (§7.1)"
                           % paths.rel(click)}


# ══════════════════════════════════════════════════════════════════════
# The SONGS patch (§7.1's ruling)
# ══════════════════════════════════════════════════════════════════════
def propose_patch(key: str, header: dict, *, write: bool = True) -> dict:
    """Write the proposed `SONGS` entry to
    `docs/design/patches/transcribe_<key>.py.txt`, with the command to
    apply it. A human reviews and edits `tools/transcribe_lanes.py`."""
    k = paths.published_key(paths.safe_key(key))
    grid = header.get("grid") or {}
    secs = header.get("sections") or []
    src = str(header.get("source_file", "")) or "music/<song>.wav"
    lines = []
    lines.append('# PROPOSED tools/transcribe_lanes.py SONGS entry for %s' % k)
    lines.append('#')
    lines.append('# LIGHTDESK generated this and did NOT edit the tool')
    lines.append('# (LIGHTDESK.md §7.1). Review every line, then paste it')
    lines.append('# into the SONGS dict and add the key to the --song')
    lines.append('# argparse choices.')
    lines.append('#')
    lines.append('# Apply:  edit tools/transcribe_lanes.py by hand, then')
    lines.append('#   .venv\\Scripts\\python.exe tools/transcribe_lanes.py '
                 '--song %s' % k)
    lines.append('')
    lines.append('    "%s": {' % k)
    lines.append('        "tag": "%s",' % tag_for(k, src))
    lines.append('        "wav": "%s",' % src)
    lines.append('        "timeline": "docs/shows/%s",' % path_for(k).name)
    lines.append('        "sheet": "docs/shows/%s_lanes.md",' % k)
    lines.append('        "steps_per_bar": %d'
                 % (int(grid.get("beats_per_bar", 4)) * 4) + ',')
    lines.append('        # sections are the annex landmarks, in order')
    lines.append('        "sections": [')
    for s in secs:
        lines.append('            ("%s", %8.3f, %8.3f),'
                     % (s.get("name", "?"), float(s.get("t0", 0.0)),
                        float(s.get("t1", 0.0))))
    lines.append('        ],')
    lines.append('        # instants the lanes MUST agree with (L16 / annex)')
    lines.append('        "impacts": [%s],'
                 % ", ".join("%.3f" % float(s.get("t0", 0.0))
                             for s in secs if s.get("is_drop")))
    lines.append('        "acappella": False,')
    lines.append('        "speech_landmarks": [],')
    lines.append('    },')
    text = "\n".join(lines) + "\n"
    p = paths.PATCHES / ("transcribe_%s.py.txt" % k)
    if write:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return {"path": paths.rel(p), "written": bool(write), "text": text,
            "note": "the app never edits tools/transcribe_lanes.py; a human "
                    "reviews and applies this (§7.1)"}
