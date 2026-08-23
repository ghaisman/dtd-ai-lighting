"""
lightdesk/api/routes_audio.py — `/audio/*`, `/annex/*` (LIGHTDESK.md §7).

The waveform and the onset ribbons are the reason the app exists: the app
authors to the SOUND, not to the grid. Everything here serves that.

Binary formats are documented on `engine/audio.py`'s `peaks_blob()` and
`bands_blob()`; both carry a 24/26-byte header with the bin size and the
SOURCE's own sample rate, so the client can place a bin on the ruler
without a second request. That per-source rate matters: `transcribe_lanes`
caches every stem at `config.SAMPLE_RATE` (44100) while a master may be
48 kHz, and one shared rate would draw every stem 8.8 % off the ruler.
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Query
from fastapi.responses import FileResponse, Response

from lightdesk import paths
from lightdesk.engine import annex as annex_mod
from lightdesk.engine import audio as audio_mod
from lightdesk.engine import session
from lightdesk.errors import NotFound
from lightdesk.model import project as proj

router = APIRouter()

_BIN_HEADERS = {"Cache-Control": "no-store"}


def _tag_for(song: str = "", key: str = "") -> str:
    if key:
        return annex_mod.tag_for(key)
    p = proj.current_or_none()
    if p is not None:
        return annex_mod.tag_for(p.key, p.raw.get("source_file", ""))
    return annex_mod.tag_for(song or "", song or "")


# ══════════════════════════════════════════════════════════════════════
# The WAV itself
# ══════════════════════════════════════════════════════════════════════
@router.get("/api/audio/list")
def list_wavs(q: str = Query("")):
    """`music/` only. The browser cannot browse disk, and MUST NOT: the
    pipeline requires the WAV to be in `music/` and indexed by
    `songbrain.build_db`, so a native "open anywhere" dialog would invite
    the exact mistake CHOREO_PROCESS §1.2 warns about (§7.1)."""
    rows = []
    for p in sorted(paths.MUSIC.glob("*.wav")):
        if q and q.lower() not in p.name.lower():
            continue
        st = p.stat()
        rows.append({"name": p.name, "bytes": st.st_size,
                     "mtime": st.st_mtime})
    return {"wavs": rows, "dir": paths.rel(paths.MUSIC), "n": len(rows)}


@router.get("/api/audio/info")
def audio_info(song: str = Query(...)):
    return audio_mod.info(song)


@router.get("/api/audio/wav")
def audio_wav(song: str = Query(...)):
    """The master, for `decodeAudioData`. Only the MIX is decoded in the
    tab (§7.2); per-stem playback is out of scope (four decoded stems is
    ~380 MB of Float32)."""
    p = audio_mod.wav_path(song)
    return FileResponse(str(p), media_type="audio/wav", filename=p.name)


# ══════════════════════════════════════════════════════════════════════
# The pyramids
# ══════════════════════════════════════════════════════════════════════
@router.get("/api/audio/cache")
def audio_cache(song: str = Query(""), key: str = Query("")):
    tag = _tag_for(song, key)
    meta = audio_mod.cache_meta(tag)
    return {"tag": tag, "present": bool(meta), "meta": meta,
            "path": paths.rel(audio_mod.peaks_path(tag)),
            "stems": audio_mod.have_stems(tag),
            "bands": audio_mod.lane_bands(),
            "roles": audio_mod.lane_roles(),
            "levels": audio_mod.LEVELS, "base_bin": audio_mod.BASE_BIN,
            "band_hop": audio_mod.BAND_HOP,
            "band_levels": audio_mod.BAND_LEVELS}


@router.post("/api/audio/build")
def audio_build(body: dict = Body(default={})):
    """Build the peak + band pyramids. A few seconds for a 4½-minute song,
    so it runs as a job and the timeline draws as soon as it lands."""
    song = str(body.get("song", ""))
    key = str(body.get("key", ""))
    force = bool(body.get("force"))
    if not song:
        p = proj.current()
        song = str(p.raw.get("source_file", ""))
        key = key or p.key
    tag = _tag_for(song, key)
    job = session.start_job(
        "peaks", "waveform pyramids for %s" % tag,
        lambda j: audio_mod.build_cache(song, tag, job=j, force=force))
    return job.as_json()


@router.get("/api/audio/peaks")
def audio_peaks(song: str = Query(""), key: str = Query(""),
                source: str = Query("mix"), level: int = Query(4),
                i0: int = Query(0), i1: int = Query(-1)):
    """`LDPK` binary — see `engine/audio.py`. Draw it onto a BACKING canvas
    when the view range changes, never per frame (§7.4)."""
    blob = audio_mod.peaks_blob(_tag_for(song, key), source, level, i0, i1)
    return Response(content=blob, media_type="application/octet-stream",
                    headers=_BIN_HEADERS)


@router.get("/api/audio/bands")
def audio_bands(song: str = Query(""), key: str = Query(""),
                source: str = Query("mix"), level: int = Query(0),
                i0: int = Query(0), i1: int = Query(-1)):
    """`LDBD` binary — per-lane band energy for the frequency-coloured
    waveform. NOT Serato's crossovers: the bands the law measures (§7.3)."""
    blob = audio_mod.bands_blob(_tag_for(song, key), source, level, i0, i1)
    return Response(content=blob, media_type="application/octet-stream",
                    headers=_BIN_HEADERS)


@router.get("/api/audio/stems")
def audio_stems(song: str = Query(""), key: str = Query("")):
    """Which stems exist, and the KNOWN SEPARATION FAILURES beside them.

    §7.4: known failures must not be papered over. htdemucs cannot separate
    INZO's dry spoken-word intro, it routes riddim bass to the wrong stem on
    some tracks, and its `bass` stem is empty inside some drops — each annex
    records its own in `analysis.*_caveat`, and the lane header shows it.
    """
    tag = _tag_for(song, key)
    p = proj.current_or_none()
    cav = {}
    notes = []
    if p is not None:
        s = annex_mod.summary(p.annex)
        cav = s.get("caveats") or {}
        notes = (s.get("lane_meta") or {}).get("notes") or []
    return {"tag": tag, "stems": audio_mod.have_stems(tag),
            "dir": paths.rel(audio_mod.cache_dir(tag)),
            "caveats": cav, "notes": notes,
            "source": "tools/transcribe_lanes.py (htdemucs) — the single "
                      "separator and the single cache (§4.3.7)"}


@router.post("/api/audio/separate")
def audio_separate(body: dict = Body(default={})):
    """The OPTIONAL stem separation job (§7.4).

    Runs `tools.transcribe_lanes.separate()` — the tool's own function, in
    the repo's `.venv`, writing the same `logs/cache/stems/<tag>/` cache —
    in a subprocess, so torch never lives in the desk process. htdemucs on
    CPU is 2–4 minutes per song and cached forever after.
    """
    song = str(body.get("song", ""))
    key = str(body.get("key", ""))
    if not song:
        p = proj.current()
        song, key = str(p.raw.get("source_file", "")), key or p.key
    tag = _tag_for(song, key)
    force = bool(body.get("force"))
    job = session.start_job(
        "stems", "htdemucs stems for %s (2-4 min, CPU)" % tag,
        lambda j: audio_mod.run_separate(j, song, tag, force))
    return job.as_json()


# ══════════════════════════════════════════════════════════════════════
# The annex (§7.5 – §7.7)
# ══════════════════════════════════════════════════════════════════════
@router.get("/api/annex/{key}")
def get_annex(key: str):
    d = annex_mod.load(key)
    out = annex_mod.summary(d)
    out["path"] = paths.rel(annex_mod.path_for(key))
    out["editable"] = False
    out["why_not"] = annex_mod.READONLY_WHY
    p = proj.current_or_none()
    if p is not None and p.key == paths.safe_key(key) and out.get("present"):
        out["cross_check"] = annex_mod.cross_check(d, p.header())
    return out


@router.get("/api/annex/{key}/lane/{lane}")
def get_annex_lane(key: str, lane: str):
    """One lane with EVERY annex column, unrounded — the tick position is
    the RAW `t`, never the snapped step (§4.2.5)."""
    d = annex_mod.load(key)
    if not d:
        raise NotFound("no annex at %s"
                       % paths.rel(annex_mod.path_for(key)))
    return annex_mod.lanes(d, lane)


@router.post("/api/annex/{key}/transcribe")
def post_transcribe(key: str, body: dict = Body(default={})):
    """§7.7: run `tools/transcribe_lanes.py` as a SUBPROCESS and stream its
    output. The app never imports the detector and never forks it. On
    completion, re-read the annex and offer to play the click WAV — the one
    stage where a human ear is the gate."""
    k = paths.safe_key(key)
    job = session.start_job(
        "transcribe", "transcribe_lanes %s" % k,
        lambda j: annex_mod.run_transcribe(
            j, k, no_demucs=bool(body.get("no_demucs")),
            no_write=bool(body.get("no_write"))))
    return job.as_json()


@router.get("/api/annex/{key}/click")
def get_click(key: str):
    """`logs/gate/lanes_<tag>_click.wav` — the transcription with a click on
    every detected onset. Listening to it is a PIPELINE GATE (§7.1 #4)."""
    p = paths.GATE / ("lanes_%s_click.wav" % annex_mod.tag_for(key))
    if not p.exists():
        raise NotFound("no click WAV at %s — run the transcription first"
                       % paths.rel(p))
    return FileResponse(str(p), media_type="audio/wav", filename=p.name)


@router.post("/api/annex/{key}/patch")
def post_patch(key: str):
    """§7.1's RULING: `transcribe_lanes.py` is per-song hardcoded, so the
    desk WRITES THE PROPOSED ENTRY to
    `docs/design/patches/transcribe_<key>.py.txt` and a human applies it.
    The app never edits `tools/transcribe_lanes.py`."""
    k = paths.safe_key(key)
    p = proj.current_or_none()
    header = p.header() if (p is not None and p.key == k) else {}
    if not header:
        from lightdesk.model.project import Project
        header = Project(k).header()
    return annex_mod.propose_patch(k, header)
