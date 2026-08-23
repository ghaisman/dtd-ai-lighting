"""
lightdesk/engine/catalog.py — the effect library, ENUMERATED AT RUNTIME
(LIGHTDESK.md §5.1, R18).

> **R18.** Every list below is enumerated from the live modules and data
> files. A bench session that unlocks a byte, or a twentieth gesture added
> to `_gestures.json`, appears in the UI **with no code change**.

There is not one hand-typed vocabulary in this file. Where a name appears as
a literal it is either (a) a KEY into a live registry, or (b) one of the two
data tables §4.5.3 and R6 make normative, each carrying its citation. The
mechanism matters: "a name in the palette that nothing renders" is the shape
of this repo's two most expensive bugs, and the only structural cure is that
the palette IS the registry.

Two things this module is careful about, because they are the easiest things
in the app to get wrong:

  * **Only the RESOLVED LIVE state decides** whether a shape is authorable.
    `dmx/laser_bench.json` -> `config.LASER_PATTERN_TAGS` ->
    `config.LASER_BENCH_VERIFIED`, lowest precedence to highest, and the
    answer comes from `la.resolve_pattern()` — never from reading
    `entry["verified"]`. On this tree that is 84 authorable and `pose127`
    refused, against 83/2 in the raw file.
  * **The two taxonomies are separate** (§0.5, §6.1). `extent_class`
    (`tall` 62 / `line` 11 / `fanlike` 11 / `dot` 1) is the SAFETY class and
    decides the size cap. `extent_family()` folds `tall -> fanlike` and
    gives the CHOP family (`fanlike` 73 / `line` 11 / `dot` 1), which
    decides whether a CH4/CH5 change may happen in the light. Conflating
    them would grey 62 of 85 shapes and delete the expressive half of the
    wheel.
"""
from __future__ import annotations

import json
import threading
import time

from lightdesk import paths
from lightdesk.engine import session

session.setup()

import config as cfg                                          # noqa: E402
import show.timecode as tc                                    # noqa: E402
from dmx import laser as _laser                               # noqa: E402
from dmx import laser_authored as la                          # noqa: E402


# ══════════════════════════════════════════════════════════════════════
# R6 — the six moment names that render NOTHING anywhere
# ══════════════════════════════════════════════════════════════════════
# Normative list, cited: LIGHTDESK.md §2.4.2 R6. It is a DATA table, not a
# heuristic, because the heuristic gets it wrong: a scan of the renderer
# sources for the quoted name finds `pillars` in `dmx/laser.py` — inside
# `LEAD_SLOTS`, which is a scheduling slot and not a moment the renderer
# consumes. `consumed_by` below publishes the scan anyway, as information,
# and `renders` publishes the ruling.
DEAD_MOMENTS = ("beam_whip", "triple_pop", "scissor_arm", "sheet_drop",
                "laser_dark", "pillars")
DEAD_MOMENT_WHY = ("LIGHTDESK.md §2.4.2 R6 — the moment name is published "
                   "by Director.MOMENT_BARS but no renderer consumes it, so "
                   "authoring it produces no light at all")

# Which module source carries each surface's moment handling, for the
# informational `consumed_by` scan. Paths, not imported symbols: the scan
# reads text and never guesses at behaviour.
_MOMENT_SOURCES = {
    "lasers": ("dmx/laser.py", "dmx/laser_authored.py"),
    "movers": ("dmx/mover_programs.py",),
    "triangle": ("effects/triangle.py",),
    "ceiling": ("effects/led_show.py",),
}


# ══════════════════════════════════════════════════════════════════════
# The cache — one enumeration, invalidated by mtime or by hand (§5.1)
# ══════════════════════════════════════════════════════════════════════
_LOCK = threading.RLock()
_CACHE: dict = {"built": 0.0, "stamp": None, "data": None}


def _stamp() -> tuple:
    """What must change for the catalogue to be stale: the bench table and
    the gesture registry, both of which a bench night edits by hand."""
    out = []
    for p in (paths.bench_path(), paths.gestures_path(),
              paths.preview_recipes_path()):
        try:
            out.append((str(p), p.stat().st_mtime, p.stat().st_size))
        except OSError:
            out.append((str(p), None, None))
    return tuple(out)


def catalog(force: bool = False) -> dict:
    with _LOCK:
        st = _stamp()
        if not force and _CACHE["data"] is not None and _CACHE["stamp"] == st:
            return _CACHE["data"]
        data = _build()
        _CACHE.update(built=time.time(), stamp=st, data=data)
        return data


def reload() -> dict:
    """The "reload catalogs" action (§5.1). Clears the engine's own caches
    too — `tc._GESTURE_CACHE` is keyed per directory and `dmx.laser`'s
    bench cache throttles its own stat() to 0.5 s."""
    with _LOCK:
        try:
            tc._GESTURE_CACHE.clear()                      # noqa: SLF001
        except Exception:                                  # noqa: BLE001
            pass
        try:
            _laser._BENCH_CACHE["data"] = None             # noqa: SLF001
        except Exception:                                  # noqa: BLE001
            pass
        return catalog(force=True)


def section(name: str) -> dict:
    cat = catalog()
    if name not in cat:
        from lightdesk.errors import NotFound
        raise NotFound("no catalog section %r (have: %s)"
                       % (name, ", ".join(sorted(k for k in cat
                                                 if k != "meta"))))
    return {"meta": cat["meta"], name: cat[name]}


# ══════════════════════════════════════════════════════════════════════
# 1. The lasers
# ══════════════════════════════════════════════════════════════════════
def _shapes() -> list:
    """All 85 wheel selects. `verified` is the RESOLVED live answer."""
    table = (la.bench_table().get("patterns") or {})
    preview = _preview_recipes()
    out = []
    for name in sorted(table):
        ent = table[name] if isinstance(table[name], dict) else {}
        grp, sel01, ext, ok, why = la.resolve_pattern(name)
        fam = la.extent_family(ext)
        sel_byte = int(round(float(sel01) * 255.0))
        rec = preview.get("%s:%d" % (grp, sel_byte)) or preview.get(name) or {}
        out.append({
            "name": name,
            "group": grp,
            "sel_byte": sel_byte,
            "sel_01": round(float(sel01), 6),
            "group_band": list(_laser.GROUP_BANDS.get(grp, (0, 63))),
            # THE TWO TAXONOMIES, side by side and never merged (§0.5).
            "extent_class": ext,                # SAFETY: decides the cap
            "chop_family": fam,                 # CHOP: decides a lit switch
            "verified": bool(ok),
            "reason": str(why),
            "desc": str(ent.get("desc", "")),
            "desc_source": str(ent.get("desc_source", "inferred")),
            "extent_class_reason": str(ent.get("extent_class_reason", "")),
            "tag_flag": str(ent.get("tag_flag", "")),
            "tag_sel": str(ent.get("tag_sel", "")),
            "raw_verified": bool(ent.get("verified", False)),
            "photo": _photo_for(grp, sel_byte),
            "preview": rec})
    return out


def _photo_for(group: str, sel_byte: int):
    """§6.2's photo slot: `logs/bench/shapes/<group>_<sel>.jpg`. Eighty-five
    is one bench evening, and it converts the browser from inference to
    evidence."""
    p = paths.LOGS / "bench" / "shapes" / ("%s_%d.jpg" % (group, sel_byte))
    if p.exists():
        return {"url": "/api/bench/shape/%s/%d" % (group, sel_byte),
                "mtime": p.stat().st_mtime}
    return None


def _preview_recipes() -> dict:
    """`dmx/laser_preview.json` (§0.4) — DATA beside the bench table, owned
    by the laser designer builder. Absent is normal in M1: the browser then
    draws the dashed placeholder box at the correct extent (§6.2) and never
    a guessed shape."""
    p = paths.preview_recipes_path()
    if not p.exists():
        return {}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    recs = d.get("shapes") or d.get("recipes") or {}
    if isinstance(recs, list):
        recs = {str(r.get("key") or r.get("name") or i): r
                for i, r in enumerate(recs)}
    return recs if isinstance(recs, dict) else {}


def _colors() -> list:
    table = (la.bench_table().get("colors") or {})
    out = []
    for name in sorted(table):
        ent = table[name] if isinstance(table[name], dict) else {}
        ch2, ok, why = la.resolve_color(name)
        out.append({"name": name, "ch2": int(ch2), "verified": bool(ok),
                    "reason": str(why), "band": str(ent.get("band", "")),
                    "tag_flag": str(ent.get("tag_flag", ""))})
    # `c1`/`c2` are palette indirections resolved through the show header,
    # not CH2 names — they belong in the browser, marked as what they are.
    for pc in tc.PALETTE_COLORS:
        out.append({"name": pc, "ch2": -1, "verified": True,
                    "reason": "palette indirection — resolved through the "
                              "show header's `laser_palettes`",
                    "band": "", "palette_ref": True})
    return out


def _capabilities() -> list:
    table = (la.bench_table().get("capabilities") or {})
    out = []
    for name in sorted(table):
        ent = table[name] if isinstance(table[name], dict) else {}
        ok, why, _e = la.capability(name)
        row = {"name": name, "verified": bool(ok), "reason": str(why)}
        for k in ("lo", "hi", "max_span_per_beat"):
            if k in ent:
                row[k] = ent[k]
        if not ok:
            # §5.2: refused entries are GREYED, never hidden, and carry the
            # exact command that unlocks them.
            row["unlock"] = _unlock_hint(name)
        out.append(row)
    return out


def _unlock_hint(cap: str) -> str:
    hints = {"draw_band1": ".venv\\Scripts\\python.exe laser_test.py drawtest",
             "draw_band2": ".venv\\Scripts\\python.exe laser_test.py drawtest",
             "x_travel": ".venv\\Scripts\\python.exe laser_test.py whiptest",
             "yflip_cut": ".venv\\Scripts\\python.exe laser_test.py yfliptest",
             "pattern_chop": ".venv\\Scripts\\python.exe laser_test.py "
                             "choptest"}
    return hints.get(str(cap), ".venv\\Scripts\\python.exe laser_bench_wizard.py")


def _gestures() -> list:
    """The macros from `docs/shows/_gestures.json`, via
    `tc.gesture_registry()` — so a twentieth appears with no app change."""
    reg = tc.gesture_registry(paths.SHOWS) or {}
    impact = set(getattr(tc, "_IMPACT_GESTURES", ()) or ())
    out = []
    for name in sorted(reg):
        g = reg[name] if isinstance(reg[name], dict) else {}
        reads = list(g.get("reads") or ())
        defaults = dict(g.get("defaults") or {})
        doc = str(g.get("doc", ""))
        # §5.2: the inspector offers exactly the macro's own `reads` with
        # its `defaults`. A parameter the macro does not read is a LOAD
        # ERROR, so the type gate is physical, not advisory.
        ok = la.capability("draw_band1")[0] if name == "write_on" else True
        out.append({"name": name, "doc": doc,
                    "summary": doc.split(".")[0][:180],
                    "reads": reads, "defaults": defaults,
                    "ops": list(g.get("ops") or ()),
                    "n_ops": len(g.get("ops") or ()),
                    "dims": sorted({str(o.get("dim")) for o in
                                    (g.get("ops") or ()) if o.get("dim")}),
                    "impact": name in impact,
                    "verified": bool(ok),
                    "reason": "" if ok else
                              "the DRAW lane is bench-refused: %s"
                              % la.capability("draw_band1")[1],
                    "unlock": "" if ok else _unlock_hint("draw_band1")})
    return out


def _legacy_laser_cues(vocab: dict) -> list:
    """§5.2's last paragraph: the registry cue names appear GREYED, as
    reference only, with the reason on the tooltip. Showing them and
    explaining why beats hiding them, because the user's own history is
    full of them."""
    names = sorted(vocab.get("laser") or ())
    legal = ("off", "authored", "auto")
    return [{"name": n, "legal_under_exclusive": n in legal,
             "reason": "" if n in legal else
                       "L1: under authority \"exclusive\" the only legal "
                       "`lasers.cue` values are `off` and `authored` — a "
                       "registry cue is the generative vocabulary"}
            for n in names]


# ══════════════════════════════════════════════════════════════════════
# 2. The bed surfaces
# ══════════════════════════════════════════════════════════════════════
def _registry_rows(reg: dict, order=()) -> list:
    """A `{name: class}` registry as browser rows, with the class's own
    docstring as the description. Never a second copy of the text."""
    order = list(order or ())
    names = sorted(reg or {}, key=lambda n: (order.index(n)
                                             if n in order else 999, n))
    out = []
    for n in names:
        obj = (reg or {}).get(n)
        doc = " ".join(str(getattr(obj, "__doc__", "") or "").split())
        out.append({"name": n, "doc": doc, "summary": doc.split(". ")[0][:200],
                    "impl": getattr(obj, "__name__", "")})
    return out


def _moments(vocab: dict) -> list:
    """Every `Director.MOMENT_BARS` name, with the R6 ruling and the
    informational consumer scan."""
    scan = _moment_scan()
    laser_names = sorted(tc.LASER_MOMENT_NAMES)
    out = []
    for n in sorted(vocab.get("moment") or ()):
        dead = n in DEAD_MOMENTS
        out.append({"name": n, "renders": not dead,
                    "reason": DEAD_MOMENT_WHY if dead else "",
                    "consumed_by": scan.get(n, []),
                    "laser": n in laser_names,
                    "surfaces": scan.get(n, [])})
    return out


def _moment_scan() -> dict:
    """Which renderer module source mentions each moment name. INFORMATION,
    never a verdict — see DEAD_MOMENTS above for why."""
    text = {}
    for surf, files in _MOMENT_SOURCES.items():
        buf = []
        for f in files:
            p = paths.ROOT / f
            try:
                buf.append(p.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass
        text[surf] = "".join(buf)
    out: dict = {}
    try:
        from show import director as d
        names = sorted(d.MOMENT_BARS)
    except Exception:                                      # noqa: BLE001
        names = []
    for n in names:
        out[n] = [s for s, t in text.items()
                  if ('"%s"' % n) in t or ("'%s'" % n) in t]
    return out


# ══════════════════════════════════════════════════════════════════════
# 3. The grammar itself — what the inspector is generated from (§4.2.8)
# ══════════════════════════════════════════════════════════════════════
def _track_actions() -> dict:
    out: dict = {}
    for track in tc.TRACKS:
        acts = {}
        for action, spec in (tc.TRACK_ACTIONS.get(track) or {}).items():
            acts[action] = {"required": list(spec["req"]),
                            "optional": list(spec["opt"]),
                            "state": bool(spec["state"]),
                            "vocab": {k[2]: v for k, v in
                                      tc._PARAM_VOCAB.items()   # noqa: SLF001
                                      if k[0] == track and k[1] == action}}
        out[track] = {"actions": acts,
                      "lanes": list(tc.LANE_KINDS.get(track, ())),
                      "enabled": True, "reason": ""}
    # §4.2.6: `ceremony` is DRAWN but permanently disabled, with the reason.
    if "ceremony" in out:
        out["ceremony"]["enabled"] = False
        out["ceremony"]["reason"] = ("L1 forbids `ceremony.drop` under "
                                     "authority \"exclusive\" — the slam is "
                                     "an authored SEQUENCE, not a delegated "
                                     "2.6 s envelope")
    return out


def _step_grammar() -> dict:
    """The step-string characters, from the module's own constants."""
    return {"rest": tc.STEP_REST, "sustain": tc.STEP_SUSTAIN,
            "base": tc.STEP_BASE, "hit": tc.STEP_HIT, "burst": tc.STEP_BURST,
            "hex": tc._HEX16,                              # noqa: SLF001
            "level_lanes": list(tc._LEVEL_LANES),          # noqa: SLF001
            "pos_lanes": list(tc._POS_LANES),              # noqa: SLF001
            "token_lanes": list(tc._TOKEN_LANES),          # noqa: SLF001
            "bool_lanes": list(tc._BOOL_LANES),            # noqa: SLF001
            "gate_lanes": list(tc._GATE_LANES),            # noqa: SLF001
            "doc": {".": "rest", "-": "sustain the previous value",
                    "_": "forced return to base", "x": "hit at the lane's "
                    "`hit`", "1-9": "hit at base + (hit-base)*n/9",
                    "0-f": "16 positions across `range` (x/y/angle)",
                    "s": "burst at `hz` for `ms` (gate lane)",
                    "|": "bar separator, ignored"}}


# ══════════════════════════════════════════════════════════════════════
# 4. The build
# ══════════════════════════════════════════════════════════════════════
def _build() -> dict:
    vocab = tc.known_names()          # {} when a registry cannot import —
    #                                   "unknown, do not warn" (§5.1)
    shapes = _shapes()
    colors = _colors()
    caps = _capabilities()
    gestures = _gestures()
    live_moments = [m for m in _moments(vocab) if m["renders"]]
    hidden = [m for m in _moments(vocab) if not m["renders"]]

    try:
        import dmx.mover_programs as mp
        mover_programs = _registry_rows(mp.MOVER_PROGRAMS)
    except Exception:                                      # noqa: BLE001
        mover_programs = []
    try:
        import dmx.scenes as sc
        mover_scenes = _registry_rows(sc.SCENES)
    except Exception:                                      # noqa: BLE001
        mover_scenes = []
    try:
        import effects.programs as ep
        led_programs = _registry_rows(ep.LED_PROGRAMS,
                                      getattr(ep, "LED_PROGRAM_ORDER", ()))
    except Exception:                                      # noqa: BLE001
        led_programs = []
    try:
        from show import palettes as pal
        order = list(getattr(pal, "PALETTE_ORDER", ()) or ())
        palettes = [_palette_row(n, pal.PALETTES[n])
                    for n in sorted(pal.PALETTES,
                                    key=lambda n: (order.index(n)
                                                   if n in order else 99, n))]
    except Exception:                                      # noqa: BLE001
        palettes = []

    strobe_class = list(getattr(cfg, "TIMECODE_STROBE_CLASS", ()) or ())
    hold_strobe = list(tc._HOLD_STROBE_CLASS)              # noqa: SLF001
    carriers = [{"name": n, "strobe_class": n in hold_strobe,
                 "why": "a `room.hold` of this carrier is real strobe "
                        "seconds on the wire and the room meter bills them"
                        if n in hold_strobe else ""}
                for n in sorted(vocab.get("carrier") or ())]

    counts = {
        "shapes": len(shapes),
        "shapes_verified": sum(1 for s in shapes if s["verified"]),
        "shapes_refused": sum(1 for s in shapes if not s["verified"]),
        "extent_class": _tally(shapes, "extent_class"),
        "chop_family": _tally(shapes, "chop_family"),
        "group": _tally(shapes, "group"),
        "desc_source": _tally(shapes, "desc_source"),
        "colors": len([c for c in colors if not c.get("palette_ref")]),
        "colors_refused": sum(1 for c in colors
                              if not c["verified"] and not
                              c.get("palette_ref")),
        "capabilities": len(caps),
        "capabilities_refused": sum(1 for c in caps if not c["verified"]),
        "gestures": len(gestures),
        "mover_programs": len(mover_programs),
        "mover_scenes": len(mover_scenes),
        "mover_poses": len(vocab.get("pose") or ()),
        "led_programs": len(led_programs),
        "looks": len(vocab.get("look") or ()),
        "palettes": len(palettes),
        "carriers": len(carriers),
        "carriers_strobe_class": sum(1 for c in carriers
                                     if c["strobe_class"]),
        "moments_live": len(live_moments),
        "moments_dead": len(hidden),
        "laser_moments": len(tc.LASER_MOMENT_NAMES),
        "symmetries": len(tc.SYMMETRIES),
        "laser_lanes": len(tc.LANE_KINDS.get("lasers", ())),
    }

    return {
        "meta": {"built": time.time(),
                 "bench_table": paths.rel(paths.bench_path()),
                 "bench_version": (la.bench_table() or {}).get("version"),
                 "gestures_file": paths.rel(paths.gestures_path()),
                 "preview_recipes": paths.rel(paths.preview_recipes_path()),
                 "preview_recipes_present":
                     paths.preview_recipes_path().exists(),
                 "registry_probe_empty": [k for k in
                                          ("look", "moment", "pose",
                                           "carrier", "palette", "mover",
                                           "laser", "led")
                                          if not vocab.get(k)],
                 "counts": counts},
        # ── lasers ────────────────────────────────────────────────────
        "shapes": shapes,
        "colors": colors,
        "capabilities": caps,
        "gestures": gestures,
        "symmetries": list(tc.SYMMETRIES),
        "units": list(tc.UNITS),
        "laser_lanes": list(tc.LANE_KINDS.get("lasers", ())),
        "laser_moments": sorted(tc.LASER_MOMENT_NAMES),
        "legacy_laser_cues": _legacy_laser_cues(vocab),
        # ── the bed ───────────────────────────────────────────────────
        "mover_programs": mover_programs,
        "mover_scenes": mover_scenes,
        "mover_poses": [{"name": n,
                         "available": n != "apron",
                         "reason": "" if n != "apron" else
                                   "pose APRON is refused on an "
                                   "uncalibrated rig (CHOREOGRAPHY 8.6 "
                                   "ships it unavailable)"}
                        for n in sorted(vocab.get("pose") or ())],
        "led_programs": led_programs,
        "looks": [{"name": n} for n in sorted(vocab.get("look") or ())],
        "palettes": palettes,
        "carriers": carriers,
        "moments": live_moments,
        "moments_hidden": hidden,
        "accents": [{"name": n, "strobe_class": True} for n in strobe_class],
        "fixtures": [{"name": n} for n in sorted(vocab.get("fixture") or ())],
        "arcs": sorted(vocab.get("arc") or ()),
        "hits": sorted(vocab.get("hit") or ()),
        # ── the grammar ───────────────────────────────────────────────
        "tracks": list(tc.TRACKS),
        "track_actions": _track_actions(),
        "lane_kinds": {k: list(v) for k, v in tc.LANE_KINDS.items()},
        "pattern_tracks": list(tc.PATTERN_TRACKS),
        "section_kinds": list(tc.SECTION_KINDS),
        "drop_kinds": list(tc.DROP_KINDS),
        "palette_colors": list(tc.PALETTE_COLORS),
        "step_grammar": _step_grammar(),
        "onset_lanes": list(getattr(cfg, "TIMECODE_LANES", ())),
    }


def _palette_row(name: str, p) -> dict:
    """One `show.palettes.Palette`, as the browser draws it. Every field is
    read off the live object; nothing is re-listed here."""
    def _hex(rgb):
        try:
            return "#%02x%02x%02x" % tuple(int(v) & 0xFF for v in rgb)
        except (TypeError, ValueError):                    # pragma: no cover
            return ""
    return {"name": name,
            "label": str(getattr(p, "label", name)),
            "anchors": [_hex(a) for a in (getattr(p, "anchors", ()) or ())],
            "accent": _hex(getattr(p, "accent", (0, 0, 0))),
            "mover_color": str(getattr(p, "mover_color", "")),
            "laser_color": getattr(p, "laser_color", None),
            "laser_color_flow": getattr(p, "laser_color_flow", None)}


def _tally(rows, field: str) -> dict:
    out: dict = {}
    for r in rows:
        k = str(r.get(field, ""))
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))
