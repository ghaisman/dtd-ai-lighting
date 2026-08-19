"""
songbrain.plan — the per-song ShowPlan compiler.

Writes training_data/<session>/showplan.json: what THIS song's show looks like,
decided once, offline, from a seed derived from the song's own content hash.
Same track always wears its own look (recognisability is a feature, R4 rank 3a);
different tracks differ by construction because their seeds differ.

EVERYTHING IS IN BEAT AND BAR INDICES. Not seconds. A DJ plays this library at
up to +-8% and blends tracks, so a stored absolute timestamp is wrong by
seconds on a pitched-up track — R3 lists that as a top risk and R4 repeats it.
Seconds appear in this file only in `_debug_s` fields, which no consumer may
read.

What the plan fixes per song:
  * palette (primary/secondary) drawn from the profile's family
  * the opening look and the groove program casting (a subset for THIS song)
  * per-drop CEREMONY LEVEL 3..0 and the reveal variant, first drop = 3
  * the -16/-8/-4/-1bar/-1beat ceremony beat marks for each drop
  * moment placements at structurally known points (chorus/section entries,
    breakdown pre-dims, vocal entries when a real vocal curve exists)
  * the novelty budgets the Director spends at runtime

What it does NOT do: anything session-scoped. Anti-repetition across ADJACENT
songs, the night-arc governor and budget depletion are Director state (S3) —
a plan compiled offline cannot know what the previous track did.

Ceremony levels degrade with the evidence: a plan built on a low-confidence
grid or a medium-confidence drop asks for less ceremony, because a trench and
a gasp for a drop that never lands is a VISIBLE failure (R4 risk 1). At the
bottom of the ladder, level 0 is exactly v2 reactive behaviour.

CLI:
    python -m songbrain.plan --limit 3 --print
    python -m songbrain.plan --match innerbloom --force --print
"""
from __future__ import annotations

import argparse
import hashlib
import random
import sys
import time
from pathlib import Path
from typing import Optional

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from songbrain import paths
else:
    from . import paths

BEATS_PER_BAR = 4

# ── ceremony geometry, in BARS before the slam (SONGBRAIN.md section 3) ──
TRENCH_BARS = 16
STRIP_TWO_BARS = 8
CONVERGE_BARS = 4
BLINK_BARS = 1
GASP_BEATS = 1

REVEAL_VARIANTS = ("unison_pop", "ripple_lr", "bloom_center", "front_vs_floor")
MOMENTS = ("room_wave", "unison_hit", "spotlight", "call_response",
           "heartbeat", "laser_statement")
MOMENT_MIN_BEATS = int(paths.cv("SONGBRAIN_MOMENT_MIN_BEATS", 32))

# ── profile parameters ────────────────────────────────────────────────
# show/profiles.py (team S3) is the AUTHORITY for these once it lands; this
# table is the fallback so the offline pipeline can compile plans before it
# exists, and `_profile_params` prefers the real module whenever it imports.
PROFILE_FALLBACK = {
    #                    ceremony_cap, strobe_budget_s, opening look, soft drop
    # arc_cycle (v4, CHOREOGRAPHY 8.3 / RC rec 2): the per-vibe drop-arc
    # rotation. show/profiles.py is the authority once importable; these
    # mirror it. Always >= 2 entries when non-empty so "never the same arc
    # twice consecutively" holds by construction; () = no arc (tech_house).
    "party_pop":     dict(ceremony_cap=3, strobe_budget_s=3.0, opening="groove",
                          arc_cycle=("chase", "strobe")),
    "house_melodic": dict(ceremony_cap=2, strobe_budget_s=1.0, opening="groove",
                          soft_drop=True, arc_cycle=("soft", "canopy")),
    "dnb":           dict(ceremony_cap=3, strobe_budget_s=6.0, opening="groove",
                          halftime=True, arc_cycle=("chase", "canopy")),
    "dubstep_bass":  dict(ceremony_cap=3, strobe_budget_s=10.0, opening="groove",
                          halftime=True, arc_cycle=("wub", "strobe")),
    "big_room":      dict(ceremony_cap=3, strobe_budget_s=8.0, opening="groove",
                          arc_cycle=("strobe", "chase")),
    "tech_house":    dict(ceremony_cap=1, strobe_budget_s=0.0, opening="groove",
                          arc_cycle=()),
    "default":       dict(ceremony_cap=2, strobe_budget_s=4.0, opening="groove",
                          arc_cycle=("chase", "strobe")),
}

GROOVE_MOVERS_FALLBACK = ("drift", "line_wave", "crossover", "phrase_fan",
                          "center_bloom", "lazy_ballyhoo", "pod_work",
                          "beam_ladder", "ping_pong", "ballyhoo",
                          "prism_rake")
GROOVE_LASERS_FALLBACK = ("ambient_lines", "sky_fan", "converge_diverge",
                          "beat_step")
# R6's ceiling programs (team S4). Cast forward-compatibly and filtered against
# what actually exists, exactly like the palette names.
LED_PROGRAMS_FALLBACK = ("breathe", "embers", "depth_wave", "row_tide",
                         "beat_bloom", "starfield")


def _profile_params(profile: str) -> dict:
    """Profile knobs — from show/profiles.py when S3 has landed it, else the
    fallback table."""
    base = dict(PROFILE_FALLBACK.get(profile, PROFILE_FALLBACK["default"]))
    try:
        from show import profiles as _p                 # type: ignore
        prof = _p.PROFILES.get(profile)                 # type: ignore[attr-defined]
        if prof is not None:
            for k in ("ceremony_cap", "strobe_budget_s", "halftime",
                      "arc_cycle"):
                if hasattr(prof, k):
                    base[k] = getattr(prof, k)
    except Exception:                                   # noqa: BLE001
        pass
    return base


def _names(module_path: str, attr: str, fallback: tuple) -> list:
    """Registry names if the module imports, else the documented fallback.
    Never lets a not-yet-built registry stop a plan from compiling."""
    try:
        mod = __import__(module_path, fromlist=[attr])
        got = list(getattr(mod, attr))
        return got or list(fallback)
    except Exception:                                   # noqa: BLE001
        return list(fallback)


def groove_movers() -> list:
    order = _names("dmx.mover_programs", "PROGRAM_ORDER", GROOVE_MOVERS_FALLBACK)
    # structural programs are driven by the section machine, never cast;
    # drop_ride is the Director's own sustain cast (v4), never the plan's
    return [p for p in order
            if p not in ("build_rise", "drop_slam", "drop_ride",
                         "breakdown_drift")]


def groove_lasers() -> list:
    order = _names("dmx.laser", "CUE_ORDER", GROOVE_LASERS_FALLBACK)
    # the heroes (scissor / pillars) are Director-SCHEDULED slots
    # (CHOREOGRAPHY 8.5), never plain ring/cast members
    return [c for c in order
            if c not in ("off", "build_spin", "drop_burst", "breakdown_dots",
                         "scissor", "pillars")]


def led_programs() -> list:
    got = _names("effects.programs", "PROGRAM_ORDER", LED_PROGRAMS_FALLBACK)
    return [p for p in got if p not in ("shockwave", "charge", "strobe_wall")] \
        or list(LED_PROGRAMS_FALLBACK)


# ── seed ──────────────────────────────────────────────────────────────
def seed_for(sb: dict) -> int:
    """Deterministic per-song seed: the song's own content hash.

    Keyed on content rather than on the session id or the filename, so
    re-ingesting or renaming a file does not change the show it gets.
    """
    key = (sb.get("song_key") or sb.get("audio_key")
           or sb.get("source_file") or sb.get("name") or "")
    return int(hashlib.sha1(str(key).encode("utf-8")).hexdigest()[:8], 16)


# ── the compiler ──────────────────────────────────────────────────────
def compile_plan(sb: dict) -> dict:
    """(songbrain dict) -> showplan dict. Pure and deterministic."""
    rng = random.Random(seed_for(sb))
    profile = (sb.get("vibe") or {}).get("profile") or "default"
    pp = _profile_params(profile)
    grid = sb.get("grid") or {}
    gconf = float(grid.get("grid_confidence", 0.0))
    oconf = float(grid.get("bpm_octave_confidence", 0.0))
    n_beats = int(grid.get("n_beats", 0))

    fam = list((sb.get("palette") or {}).get("family") or [])
    if not fam:
        fam = ["dusk"]
    primary = fam[rng.randrange(len(fam))]
    others = [p for p in fam if p != primary] or [primary]
    secondary = others[rng.randrange(len(others))]

    # v4.1 (RD R5 deployment): the pools cover the FULL registries (the 8.2
    # catalog programs included) and the cast is wide enough that
    # ring INTERSECT cast keeps >= 2 members on the recast 5-6 program
    # rings — per-song casts differ meaningfully instead of collapsing to
    # the full-ring fallback every song.
    movers = groove_movers()
    rng.shuffle(movers)
    cast_movers = movers[:5] if len(movers) >= 5 else movers
    lasers = groove_lasers()
    rng.shuffle(lasers)
    leds = led_programs()
    rng.shuffle(leds)

    # ── sections, in beats ───────────────────────────────────────────
    sections = []
    for s in sb.get("segments", []):
        sections.append({
            "start_beat": int(s.get("start_beat", 0)),
            "end_beat": int(s.get("end_beat", 0)),
            "label": s.get("label", "verse"),
            "section": s.get("section", "steady"),
            "look": s.get("look", "groove"),
            "palette": primary if s.get("label") not in
                       ("intro", "breakdown", "outro") else secondary,
            "_debug_s": [s.get("start"), s.get("end")],
        })

    # ── drops -> ceremonies ──────────────────────────────────────────
    cap = int(pp.get("ceremony_cap", 2))
    # The whole anticipation stack is gated on the timeline being trustworthy.
    # A grid we do not believe buys a smaller ceremony, not a louder one.
    if gconf < 0.4 or oconf < 0.4:
        cap = min(cap, 0)
    elif gconf < 0.6 or oconf < 0.6:
        cap = min(cap, 1)

    drops = []
    n_hi = 0
    for i, d in enumerate(sb.get("drops", [])):
        beat = int(d.get("beat", -1))
        if beat < 0:
            continue
        conf = d.get("confidence", "low")
        if conf == "high":
            want = 3 if n_hi == 0 else (2 if n_hi == 1 else 1)
            n_hi += 1
        elif conf == "medium":
            want = 1
        else:
            want = 0
        level = max(0, min(want, cap))
        # A ceremony needs room in front of it: a drop 12 bars into the track
        # cannot have a 16-bar trench, so the level drops to what fits.
        bars_available = beat // BEATS_PER_BAR
        if level >= 3 and bars_available < TRENCH_BARS:
            level = 2
        if level >= 2 and bars_available < CONVERGE_BARS:
            level = 1
        entry = {
            "beat": beat,
            "bar": int(d.get("bar", beat // BEATS_PER_BAR)),
            "confidence": conf,
            "ceremony": level,
            "reveal": REVEAL_VARIANTS[(i + rng.randrange(len(REVEAL_VARIANTS)))
                                      % len(REVEAL_VARIANTS)],
            "soft_drop": bool(pp.get("soft_drop", False)),
            "crest_beat": int(d.get("crest_beat", beat)),
            "lead_beats": max(0, beat - int(d.get("crest_beat", beat))),
            "slam_db": d.get("slam_db"),
            "_debug_s": d.get("t"),
        }
        # The ceremony marks. Present at every level so a consumer can read
        # them uniformly; `ceremony` says how many of them actually fire.
        entry["marks"] = {
            "trench_beat": beat - TRENCH_BARS * BEATS_PER_BAR,
            "strip_two_beat": beat - STRIP_TWO_BARS * BEATS_PER_BAR,
            "convergence_beat": beat - CONVERGE_BARS * BEATS_PER_BAR,
            "blink_beat": beat - BLINK_BARS * BEATS_PER_BAR,
            "gasp_beat": beat - GASP_BEATS,
            "slam_beat": beat,
        }
        # The gasp is the highest-value and highest-risk gesture in the whole
        # design: it blacks the entire room one beat before the hit. It is
        # planned ONLY for a full ceremony on a high-confidence drop sitting on
        # a grid we trust; the Director re-confirms at -4 bars before committing.
        entry["gasp_planned"] = bool(level >= 3 and conf == "high"
                                     and gconf >= 0.9 and oconf >= 0.9)
        drops.append(entry)

    # ── v4 drop arcs (CHOREOGRAPHY 8.3; RC rec 3): per drop k, (arc_k,
    # escalation_k). Never the same arc twice consecutively (the cycles are
    # >= 2 entries whenever non-empty, so k % len alternates by
    # construction); escalation = min(k, 2) — the runtime clamps (strobe
    # budget, night arc) are the Director's, since a plan compiled offline
    # cannot know what the night has already spent; drop 1 WITHHOLDS (no
    # floor strobe / strobe_wall — the LD first-drop convention, so drop 2
    # visibly exceeds it); the LAST drop gets the "everything" final cell.
    arc_cycle = tuple(pp.get("arc_cycle") or ())
    prev_arc = ""
    for k, d in enumerate(drops):
        arc = ""
        if arc_cycle:
            arc = arc_cycle[k % len(arc_cycle)]
            if arc == prev_arc and len(arc_cycle) > 1:
                arc = arc_cycle[(k + 1) % len(arc_cycle)]
        d["arc"] = arc
        d["escalation"] = min(k, 2) if arc else 0
        d["withhold"] = bool(k == 0)
        d["finale"] = False
        prev_arc = arc
    if drops and arc_cycle:
        drops[-1]["finale"] = True
        drops[-1]["escalation"] = 2

    # ── moments at structurally known points ─────────────────────────
    moments = []
    vocal_known = bool((sb.get("vibe") or {}).get("vocal_available"))
    drop_beats = {d["beat"] for d in drops}
    for j, s in enumerate(sections):
        lab, b0 = s["label"], s["start_beat"]
        if b0 <= 0:
            continue
        if lab == "chorus":
            moments.append(_moment("unison_hit", b0, 1, "chorus entry"))
            if vocal_known:
                moments.append(_moment("spotlight", b0, 2, "vocal entry"))
        elif lab == "breakdown":
            # pre-dim ONE BAR EARLY: v2 exits a breakdown 1.5 s late and that
            # is the single most obvious way for lights to look un-musical.
            moments.append(_moment("heartbeat", b0 - BEATS_PER_BAR, 2,
                                   "breakdown pre-dim"))
        elif lab == "verse_high" and j > 0:
            moments.append(_moment("room_wave", b0, 2, "energy lift"))
        elif lab == "drop" and b0 not in drop_beats:
            moments.append(_moment("call_response", b0, 2, "drop section entry"))
    if len(sections) > 2:
        pick = sections[rng.randrange(1, len(sections) - 1)]
        moments.append(_moment("laser_statement", pick["start_beat"], 1,
                               "seeded statement"))

    # Afterglow discipline: no new gesture inside a drop's aftermath, and never
    # two moments on top of each other.
    moments = _thin(moments, drops, n_beats)

    plan = {
        "schema_version": paths.SCHEMA_VERSION,
        "session_id": sb.get("session_id"),
        "song_key": sb.get("song_key"),
        "source_file": sb.get("source_file"),
        "name": sb.get("name"),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "seed": seed_for(sb),
        "profile": profile,
        "beats_per_bar": BEATS_PER_BAR,
        "n_beats": n_beats,
        "bpm_hint": (sb.get("bpm") or {}).get("global", 0.0),
        "timeline_gates": {
            "grid_confidence": round(gconf, 3),
            "bpm_octave_confidence": round(oconf, 3),
            "ceremony_cap": cap,
        },
        "palette": {"primary": primary, "secondary": secondary, "family": fam},
        "opening_look": pp.get("opening", "groove"),
        "cast": {
            "mover_programs": cast_movers,
            # v4.4 (RB2 laser vocabulary v2): 5 names, up from 3 — the same
            # RD R5 width rule the movers already follow ("cast wide enough
            # that ring INTERSECT cast keeps >= 2 members"). The castable
            # laser pool grew from 4 to 9 and the peak/groove rings to 5
            # members; a 3-name cast intersected those rings down to 2 (or
            # to the full-ring fallback), which on 2-member songs handed
            # beat_step 50 % of peak again — the exact dominance RB2's ring
            # rebalance exists to kill. Measured on the v4.3 laser gate's
            # 3-song mini-night: beat_step 44 % of peak+afterglow with
            # 3-name casts; 31 % with 5 alone; 13 % with 5 plus the
            # Director's >= 3-member laser-intersection floor (_cast_ring).
            "laser_cues": lasers[:5],
            "led_programs": leds[:3],
        },
        "sections": sections,
        "drops": drops,
        "moments": moments,
        "budgets": {
            # R4 rank 3c prices the rare gestures so they stay rare. The
            # Director spends these; the plan only states them.
            "strobe_budget_s": float(pp.get("strobe_budget_s", 4.0)),
            "gasp_max_per_song": 1,
            "ceremony3_max_per_hour": 4,
            "canopy_max_per_15min": 1,
            "floor_solo_max_per_hour": 2,
            "moment_min_beats": MOMENT_MIN_BEATS,
        },
    }
    return plan


def _moment(name: str, beat: int, bars: int, why: str) -> dict:
    return {"name": name, "beat": int(max(0, beat)), "bars": int(bars),
            "why": why}


def _thin(moments: list, drops: list, n_beats: int) -> list:
    """Enforce spacing and afterglow silence.

    R4's afterglow discipline: during a drop's tail there are NO new gestures.
    Anything landing inside 8 bars after a slam is dropped, as is any moment
    that crowds the one before it.
    """
    tail = [(d["beat"], d["beat"] + 8 * BEATS_PER_BAR) for d in drops]
    out: list = []
    for m in sorted(moments, key=lambda x: x["beat"]):
        b = m["beat"]
        if b <= 0 or (n_beats and b >= n_beats):
            continue
        if any(a < b < z for a, z in tail):
            continue
        if out and b - out[-1]["beat"] < MOMENT_MIN_BEATS:
            continue
        out.append(m)
    return out


# ── batch ─────────────────────────────────────────────────────────────
def plan_session(session: paths.Session, force: bool = False) -> Optional[dict]:
    sb = session.songbrain()
    if not sb:
        return None
    prev = session.showplan()
    if (not force and prev
            and prev.get("schema_version") == paths.SCHEMA_VERSION
            and prev.get("song_key") == sb.get("song_key")
            and prev.get("profile") == (sb.get("vibe") or {}).get("profile")
            and prev.get("n_beats") == int((sb.get("grid") or {}).get("n_beats", 0))):
        prev["_skipped"] = True
        return prev
    plan = compile_plan(sb)
    paths.write_json(session.path(paths.SHOWPLAN_JSON), plan)
    return plan


def plan_all(sessions=None, force: bool = False, progress=print) -> dict:
    sessions = list(sessions if sessions is not None else paths.iter_sessions())
    n = skipped = failed = 0
    cer = {0: 0, 1: 0, 2: 0, 3: 0}
    gasps = 0
    for s in sessions:
        try:
            p = plan_session(s, force=force)
        except Exception as exc:                        # noqa: BLE001
            failed += 1
            paths.log_line("songbrain_plan", f"FAIL {s.sid}: {exc}")
            progress(f"  FAIL {s.name}: {type(exc).__name__}: {exc}")
            continue
        if p is None:
            continue
        n += 1
        if p.get("_skipped"):
            skipped += 1
        for d in p.get("drops", []):
            cer[int(d.get("ceremony", 0))] = cer.get(int(d.get("ceremony", 0)), 0) + 1
            gasps += bool(d.get("gasp_planned"))
    progress(f"plan: {n} showplan(s) ({skipped} unchanged, {failed} failed); "
             f"ceremonies " + " ".join(f"L{k}={v}" for k, v in sorted(cer.items()))
             + f"; gasps planned {gasps}")
    return {"n": n, "skipped": skipped, "failed": failed,
            "ceremonies": cer, "gasps": gasps}


# ── CLI ───────────────────────────────────────────────────────────────
def _print_plan(p: dict) -> None:
    print("=" * 78)
    print(f"{p['name']}  seed={p['seed']}  profile={p['profile']} "
          f"palette={p['palette']['primary']}/{p['palette']['secondary']}")
    print(f"  cast movers={p['cast']['mover_programs']} "
          f"lasers={p['cast']['laser_cues']}")
    print(f"  leds={p['cast']['led_programs']} opening={p['opening_look']}")
    print(f"  gates {p['timeline_gates']}  budgets strobe="
          f"{p['budgets']['strobe_budget_s']}s")
    print(f"  DROPS ({len(p['drops'])}):")
    for d in p["drops"]:
        m = d["marks"]
        print(f"     beat {d['beat']:5d} bar {d['bar']:4d} {d['confidence']:<6} "
              f"ceremony {d['ceremony']} reveal {d['reveal']:<14} "
              f"gasp={'yes' if d['gasp_planned'] else 'no':<3} "
              f"trench@{m['trench_beat']} conv@{m['convergence_beat']} "
              f"gasp@{m['gasp_beat']}")
    print(f"  MOMENTS ({len(p['moments'])}):")
    for m in p["moments"]:
        print(f"     beat {m['beat']:5d} {m['name']:<15} {m['bars']} bar(s)  {m['why']}")
    print(f"  SECTIONS ({len(p['sections'])}): "
          + ", ".join(f"{s['label']}@{s['start_beat']}" for s in p["sections"]))


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="per-song ShowPlan compiler")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--match", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--print", dest="show", action="store_true")
    args = ap.parse_args(argv)

    sessions = list(paths.iter_sessions())
    if args.match:
        m = args.match.lower()
        sessions = [s for s in sessions if m in s.name.lower()]
    if args.limit:
        sessions = sessions[:args.limit]
    if args.show:
        for s in sessions:
            p = plan_session(s, force=args.force)
            if p:
                _print_plan(p)
        return 0
    plan_all(sessions, force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
