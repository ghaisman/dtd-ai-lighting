"""
songbrain.schema — what a songbrain.json / showplan.json must contain.

A dependency-free structural check (stdlib only) so it can run as a gate in any
interpreter, including the sidecar or a bare orchestrator shell. It answers one
question: would a consumer that follows SONGBRAIN.md section 2 find what it
expects, with values in range?

This is deliberately a VALIDATOR, not a parser — it never repairs. A malformed
artifact must fail loudly in a batch job, not be quietly patched into something
the Director then trusts.

CLI:
    python -m songbrain.schema                 # validate the whole library
    python -m songbrain.schema --match womp -v
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from songbrain import paths
else:
    from . import paths

RICH_LABELS = {"intro", "verse", "verse_high", "chorus", "build", "drop",
               "breakdown", "outro"}
SECTIONS = {"steady", "build", "breakdown"}
LOOKS = {"idle", "deep", "groove", "peak", "lift", "impact", "afterglow"}
TIERS = {"high", "medium", "low"}
PROFILES = {"party_pop", "house_melodic", "dnb", "dubstep_bass", "big_room",
            "tech_house", "default"}
REVEALS = {"unison_pop", "ripple_lr", "bloom_center", "front_vs_floor"}
MOMENTS = {"room_wave", "unison_hit", "spotlight", "call_response",
           "heartbeat", "laser_statement"}


def _need(d, key, types, errs, where):
    if key not in d:
        errs.append(f"{where}: missing '{key}'")
        return None
    v = d[key]
    if types and not isinstance(v, types):
        errs.append(f"{where}.{key}: expected {types}, got {type(v).__name__}")
        return None
    return v


def _rng(v, lo, hi, errs, where):
    if v is None:
        return
    if not (lo <= float(v) <= hi):
        errs.append(f"{where}: {v} out of range [{lo}, {hi}]")


def validate_songbrain(doc: dict, palettes: set | None = None) -> list:
    """Return a list of problems; empty means valid."""
    e: list = []
    if not isinstance(doc, dict):
        return ["songbrain.json is not an object"]
    if _need(doc, "schema_version", int, e, "root") not in (None, paths.SCHEMA_VERSION):
        e.append(f"root.schema_version: expected {paths.SCHEMA_VERSION}")
    for k in ("session_id", "source_file", "name", "audio_key", "analyzed_at"):
        _need(doc, k, str, e, "root")
    dur = _need(doc, "duration_s", (int, float), e, "root")
    if dur is not None and dur <= 0:
        e.append("root.duration_s must be > 0")

    g = _need(doc, "grid", dict, e, "root")
    if g is not None:
        _need(g, "source", str, e, "grid")
        nb = _need(g, "n_beats", int, e, "grid")
        if nb is not None and nb < 8:
            e.append(f"grid.n_beats: {nb} is too few to build a show on")
        for k in ("fault_rate", "gap_rate", "grid_confidence",
                  "bpm_octave_confidence"):
            _rng(_need(g, k, (int, float), e, "grid"), 0.0, 1.0, e, f"grid.{k}")
        _need(g, "beat_reliable", bool, e, "grid")

    b = _need(doc, "bpm", dict, e, "root")
    if b is not None:
        _rng(_need(b, "global", (int, float), e, "bpm"), 20.0, 300.0, e, "bpm.global")
        ct = _need(b, "curve_t", list, e, "bpm")
        cb = _need(b, "curve_bpm", list, e, "bpm")
        if ct is not None and cb is not None and len(ct) != len(cb):
            e.append(f"bpm: curve_t ({len(ct)}) and curve_bpm ({len(cb)}) differ")
        _need(b, "variable", bool, e, "bpm")

    c = _need(doc, "curves", dict, e, "root")
    if c is not None:
        _need(c, "file", str, e, "curves")
        _rng(_need(c, "fps", (int, float), e, "curves"), 1.0, 200.0, e, "curves.fps")
        keys = _need(c, "keys", list, e, "curves") or []
        for k in ("rms", "low", "high", "onset"):
            if k not in keys:
                e.append(f"curves.keys: missing required curve '{k}'")
        units = _need(c, "units", dict, e, "curves") or {}
        for k in keys:
            if k not in units:
                e.append(f"curves.units: no unit declared for '{k}'")

    segs = _need(doc, "segments", list, e, "root")
    if segs is not None:
        if not segs:
            e.append("segments: empty")
        prev_end = -1.0
        for i, s in enumerate(segs):
            w = f"segments[{i}]"
            if not isinstance(s, dict):
                e.append(f"{w}: not an object")
                continue
            st = _need(s, "start", (int, float), e, w)
            en = _need(s, "end", (int, float), e, w)
            if st is not None and en is not None and en <= st:
                e.append(f"{w}: end {en} <= start {st}")
            if st is not None and st < prev_end - 1e-6:
                e.append(f"{w}: starts {st} before the previous segment ended "
                         f"{prev_end}")
            prev_end = en if en is not None else prev_end
            lab = _need(s, "label", str, e, w)
            if lab is not None and lab not in RICH_LABELS:
                e.append(f"{w}.label: '{lab}' not in {sorted(RICH_LABELS)}")
            sec = _need(s, "section", str, e, w)
            if sec is not None and sec not in SECTIONS:
                e.append(f"{w}.section: '{sec}' is not Director vocabulary "
                         f"{sorted(SECTIONS)}")
            lk = _need(s, "look", str, e, w)
            if lk is not None and lk not in LOOKS:
                e.append(f"{w}.look: '{lk}' is not a Director look")
            pal = _need(s, "palette", str, e, w)
            if pal is not None and palettes is not None and pal not in palettes:
                e.append(f"{w}.palette: '{pal}' does not resolve in "
                         f"show/palettes.py")
            _need(s, "start_beat", int, e, w)

    drops = _need(doc, "drops", list, e, "root")
    if drops is not None:
        last = -1
        for i, d in enumerate(drops):
            w = f"drops[{i}]"
            if not isinstance(d, dict):
                e.append(f"{w}: not an object")
                continue
            t = _need(d, "t", (int, float), e, w)
            if t is not None and dur is not None and not (0 <= t <= dur):
                e.append(f"{w}.t: {t} outside the track (0..{dur})")
            if t is not None and t < last:
                e.append(f"{w}: drops are not in time order")
            last = t if t is not None else last
            conf = _need(d, "confidence", str, e, w)
            if conf is not None and conf not in TIERS:
                e.append(f"{w}.confidence: '{conf}' not in {sorted(TIERS)}")
            bt = _need(d, "beat", int, e, w)
            if bt is not None and bt < 0:
                e.append(f"{w}.beat: {bt} — every drop needs a beat index, "
                         f"seconds do not survive a DJ tempo shift")
            lf = _need(d, "label_frame", int, e, w)
            if lf is not None and lf < 0:
                e.append(f"{w}.label_frame: {lf} is negative")
            for k in ("slam_db", "riser_db", "starve_db", "crest_t"):
                _need(d, k, (int, float), e, w)

    v = _need(doc, "vibe", dict, e, "root")
    if v is not None:
        prof = _need(v, "profile", str, e, "vibe")
        if prof is not None and prof not in PROFILES:
            e.append(f"vibe.profile: '{prof}' not in {sorted(PROFILES)}")
        _need(v, "vocal_available", bool, e, "vibe")
        f = _need(v, "features", dict, e, "vibe")
        if f is not None:
            for k in ("bpm", "bass_ratio", "hi_ratio", "dynamics_db"):
                _need(f, k, (int, float), e, "vibe.features")

    p = _need(doc, "palette", dict, e, "root")
    if p is not None:
        for k in ("primary", "secondary"):
            name = _need(p, k, str, e, "palette")
            if name is not None and palettes is not None and name not in palettes:
                e.append(f"palette.{k}: '{name}' does not resolve in "
                         f"show/palettes.py")
    return e


def validate_showplan(doc: dict, palettes: set | None = None) -> list:
    e: list = []
    if not isinstance(doc, dict):
        return ["showplan.json is not an object"]
    if _need(doc, "schema_version", int, e, "root") not in (None, paths.SCHEMA_VERSION):
        e.append(f"root.schema_version: expected {paths.SCHEMA_VERSION}")
    _need(doc, "seed", int, e, "root")
    prof = _need(doc, "profile", str, e, "root")
    if prof is not None and prof not in PROFILES:
        e.append(f"root.profile: '{prof}' not in {sorted(PROFILES)}")
    bpb = _need(doc, "beats_per_bar", int, e, "root")
    if bpb not in (None, 4):
        e.append(f"root.beats_per_bar: {bpb} (this library is 4/4 throughout)")

    p = _need(doc, "palette", dict, e, "root")
    if p is not None:
        for k in ("primary", "secondary"):
            name = _need(p, k, str, e, "palette")
            if name is not None and palettes is not None and name not in palettes:
                e.append(f"palette.{k}: '{name}' does not resolve")

    cast = _need(doc, "cast", dict, e, "root")
    if cast is not None:
        for k in ("mover_programs", "laser_cues", "led_programs"):
            v = _need(cast, k, list, e, "cast")
            if v is not None and not v:
                e.append(f"cast.{k}: empty")

    for i, d in enumerate(_need(doc, "drops", list, e, "root") or []):
        w = f"drops[{i}]"
        if not isinstance(d, dict):
            e.append(f"{w}: not an object")
            continue
        beat = _need(d, "beat", int, e, w)
        lvl = _need(d, "ceremony", int, e, w)
        if lvl is not None and not (0 <= lvl <= 3):
            e.append(f"{w}.ceremony: {lvl} outside 0..3")
        rev = _need(d, "reveal", str, e, w)
        if rev is not None and rev not in REVEALS:
            e.append(f"{w}.reveal: '{rev}' not in {sorted(REVEALS)}")
        gasp = _need(d, "gasp_planned", bool, e, w)
        marks = _need(d, "marks", dict, e, w)
        if marks is not None and beat is not None:
            for k in ("trench_beat", "strip_two_beat", "convergence_beat",
                      "blink_beat", "gasp_beat", "slam_beat"):
                _need(marks, k, int, e, f"{w}.marks")
            if marks.get("slam_beat") != beat:
                e.append(f"{w}.marks.slam_beat != drop beat")
            order = [marks.get(k) for k in
                     ("trench_beat", "strip_two_beat", "convergence_beat",
                      "blink_beat", "gasp_beat", "slam_beat")]
            if any(a is None for a in order):
                pass
            elif any(order[i] >= order[i + 1] for i in range(len(order) - 1)):
                e.append(f"{w}.marks: ceremony marks are not in ascending "
                         f"beat order {order}")
        if gasp and lvl is not None and lvl < 3:
            e.append(f"{w}: gasp_planned on a level-{lvl} ceremony")

    for i, m in enumerate(_need(doc, "moments", list, e, "root") or []):
        w = f"moments[{i}]"
        if not isinstance(m, dict):
            e.append(f"{w}: not an object")
            continue
        name = _need(m, "name", str, e, w)
        if name is not None and name not in MOMENTS:
            e.append(f"{w}.name: '{name}' not in {sorted(MOMENTS)}")
        b = _need(m, "beat", int, e, w)
        if b is not None and b < 0:
            e.append(f"{w}.beat: negative")

    for i, s in enumerate(_need(doc, "sections", list, e, "root") or []):
        w = f"sections[{i}]"
        if not isinstance(s, dict):
            e.append(f"{w}: not an object")
            continue
        _need(s, "start_beat", int, e, w)
        sec = _need(s, "section", str, e, w)
        if sec is not None and sec not in SECTIONS:
            e.append(f"{w}.section: '{sec}' is not Director vocabulary")

    bud = _need(doc, "budgets", dict, e, "root")
    if bud is not None:
        _need(bud, "strobe_budget_s", (int, float), e, "budgets")
        _need(bud, "gasp_max_per_song", int, e, "budgets")
    return e


def _palettes() -> set | None:
    try:
        from show import palettes as _p
        return set(_p.PALETTE_ORDER)
    except Exception:                                   # noqa: BLE001
        return None


def validate_library(sessions=None, verbose: bool = False,
                     progress=print) -> dict:
    pal = _palettes()
    sessions = list(sessions if sessions is not None else paths.iter_sessions())
    n_sb = n_sp = bad_sb = bad_sp = 0
    for s in sessions:
        sb = s.songbrain()
        if sb is not None:
            n_sb += 1
            errs = validate_songbrain(sb, pal)
            if errs:
                bad_sb += 1
                progress(f"  INVALID songbrain.json {s.name}")
                for x in errs[:8]:
                    progress(f"      {x}")
            elif verbose:
                progress(f"  ok songbrain.json {s.name}")
        sp = s.showplan()
        if sp is not None:
            n_sp += 1
            errs = validate_showplan(sp, pal)
            if errs:
                bad_sp += 1
                progress(f"  INVALID showplan.json {s.name}")
                for x in errs[:8]:
                    progress(f"      {x}")
            elif verbose:
                progress(f"  ok showplan.json {s.name}")
    progress(f"schema: {n_sb} songbrain.json ({bad_sb} invalid), "
             f"{n_sp} showplan.json ({bad_sp} invalid)"
             + ("" if pal else "  [palette names unchecked: show/palettes.py "
                               "did not import]"))
    return {"songbrain": n_sb, "showplan": n_sp,
            "invalid_songbrain": bad_sb, "invalid_showplan": bad_sp}


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="validate songbrain artifacts")
    ap.add_argument("--match", default="")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    sessions = list(paths.iter_sessions())
    if args.match:
        m = args.match.lower()
        sessions = [s for s in sessions if m in s.name.lower()]
    r = validate_library(sessions, verbose=args.verbose)
    return 1 if (r["invalid_songbrain"] or r["invalid_showplan"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
