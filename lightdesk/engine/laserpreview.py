"""
lightdesk/engine/laserpreview.py — the laser half's ONE door into the engine
(LIGHTDESK.md §2.3, §6; RD-laser-designer.md §3, §4, Appendix A).

Everything the laser designer draws — the 85-shape wheel, a chop's legality,
a size cap, the rendered-vs-authored pair, a gesture's expansion, the sixteen
bytes at the playhead — is answered HERE by calling `dmx.laser`,
`dmx.laser_authored` and `show.timecode`. Nothing in this file computes a
cap, a family, a floor or a refusal of its own (R3), and nothing in the front
end computes one at all (R9).

The one number this module SPELLS rather than calls is the pattern-chop floor
(`chop_min_s`): the engine computes it inside `_LawTable._l13_chops`, which
is a method on a law table that needs a whole loaded show, and the editor
needs it at the point of a drag. So it is written out here from the engine's
own inputs — `tc._rate_beats`, `tc.frame_s()` and `config.LASER_PATTERN_TAGS`
— in ONE place, and `tests/test_lightdesk_laser.py` group 3 proves the number
by driving `check_laws()` at the floor and one frame under it. A drift in the
engine fails that test instead of surprising the room.

Two taxonomies, and conflating them is the easiest way to make this app lie
(LIGHTDESK §6.1, RD §1.1.1):

  SAFETY CLASS  `extent_class` from the bench table — tall 62 · line 11 ·
                fanlike 11 · dot 1. Decides the SIZE CAP.
  CHOP FAMILY   `extent_family()`, which folds tall -> fanlike — fanlike 73 ·
                line 11 · dot 1. Decides whether a CH4/CH5 change may happen
                in the light.

`fan -> star` is a legal lit chop. `fan -> 8_dots` is not. A browser that
greyed every `tall` shape would hide 62 of 85.
"""
from __future__ import annotations

import json
import math
import threading
from pathlib import Path

from lightdesk import paths
from lightdesk.errors import EngineRefused, NotFound

_LOCK = threading.RLock()
_CACHE: dict = {}

# The visual families of RD §4.2 — a THIRD taxonomy, for browsing only, and
# allowed to disagree with the other two. The counts are asserted in
# tests/test_lightdesk_laser.py group 1 against dmx/laser_preview.json.
FAMILIES = ("FAN", "BAR", "DOTROW", "RING", "ARC", "POLY", "RADIAL", "CROSS",
            "SPECIAL")
GENERATORS = ("fan", "bar", "dotrow", "ring", "arc", "poly", "radial",
              "spiral", "special")

# Which dimension a gesture macro moves, for the palette's own grouping
# (RD §7.1). The GROUPING is a label; the membership is read from each
# macro's own ops, so a twentieth macro files itself.
_DIM_GROUP = {"x": "X", "y": "Y", "size": "SIZE", "color": "COLOUR",
              "gate": "GATE", "lit": "GATE", "angle": "ANGLE",
              "spin": "ANGLE", "draw": "DRAW", "freeze": "CONTROL",
              "canon": "CONTROL", "symmetry": "CONTROL", "yflip": "YFLIP",
              "pattern": "PATTERN"}
_GROUP_ORDER = ("X", "Y", "SIZE", "COLOUR", "GATE", "ANGLE", "YFLIP",
                "PATTERN", "DRAW", "CONTROL")

# The three impact gestures (a state cue at the same instant is deliberately
# deferred one DMX frame behind them). Read from the registry's own `impact`
# flag; this tuple is only the fallback for a registry that predates it.
_IMPACT_FALLBACK = ("white_hit", "cross", "rehit")


# ══════════════════════════════════════════════════════════════════════
# 0. The engine, imported lazily and exactly once
# ══════════════════════════════════════════════════════════════════════
def _eng() -> tuple:
    """(show.timecode, dmx.laser, dmx.laser_authored, config)."""
    with _LOCK:
        got = _CACHE.get("eng")
        if got is None:
            import config as cfg
            import dmx.laser as lz
            import dmx.laser_authored as la
            import show.timecode as tc
            got = (tc, lz, la, cfg)
            _CACHE["eng"] = got
        return got


def reload_catalogs() -> None:
    """Drop every memo. A bench session that unlocks a byte, or a twentieth
    macro in `_gestures.json`, appears with no code change (R18)."""
    tc, _lz, _la, _cfg = _eng()
    with _LOCK:
        for k in ("shapes", "colors", "caps", "gestures", "recipes",
                  "profile"):
            _CACHE.pop(k, None)
        try:
            tc._GESTURE_CACHE.clear()
        except AttributeError:                            # pragma: no cover
            pass


# ══════════════════════════════════════════════════════════════════════
# 1. THE SHAPE LIBRARY
# ══════════════════════════════════════════════════════════════════════
def recipes() -> dict:
    """`dmx/laser_preview.json` — the glyph recipes, as DATA (§0.4).

    A correction after a bench night is a one-line edit HERE, never a code
    change. A shape the file does not name renders as a dashed placeholder
    box at the correct extent with its name and desc — never as a guessed
    shape — so a missing file degrades the browser's pictures and nothing
    else.
    """
    with _LOCK:
        got = _CACHE.get("recipes")
        if got is not None:
            return got
    path = paths.preview_recipes_path()
    out = {"schema": "", "doc": [], "shapes": {}, "path": paths.rel(path),
           "present": False}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        out["schema"] = str(raw.get("schema", ""))
        out["doc"] = list(raw.get("_doc") or [])
        got = raw.get("shapes")
        out["shapes"] = dict(got) if isinstance(got, dict) else {}
        out["present"] = True
    except FileNotFoundError:
        pass
    except (OSError, json.JSONDecodeError, AttributeError) as e:  # noqa: BLE001
        out["error"] = "%s unreadable (%s)" % (paths.rel(path), e)
    with _LOCK:
        _CACHE["recipes"] = out
    return out


def _photo_for(group: str, sel: int) -> str:
    """The GDTF wheel-slot-image slot (RD §2.4, §4.5): a real photograph at
    logs/bench/shapes/<group>_<sel>.jpg replaces the glyph the moment one
    exists. Eighty-five of those is one bench evening."""
    rel = "logs/bench/shapes/%s_%d.jpg" % (group, int(sel))
    return rel if (paths.ROOT / rel).exists() else ""


def _disagreements(flat: bool, family: str, ext_class: str,
                   chop_fam: str) -> list:
    """Where the GLYPH and the BENCH TABLE disagree, say so on the tile.

    RD §4.2.1 rule 8: `four_dots` is drawn as a flat row and classed `tall`;
    `two_dots` is drawn as a flat pair and classed `fanlike`; six dot rows
    are classed `line`. That is a bench to-do surfaced, not a bug papered
    over — and the SAFETY class binds regardless of what the glyph says.
    """
    out = []
    if flat and ext_class == "tall":
        out.append("drawn flat, classed tall — the cap still charges its "
                   "height at every rotation")
    if not flat and ext_class in ("line", "fanlike", "dot"):
        out.append("drawn with height, classed %s — no cap is charged"
                   % ext_class)
    if family == "DOTROW" and chop_fam != "dot":
        out.append("drawn as a dot row, chop family %s" % chop_fam)
    return out


def shape_catalog(refresh: bool = False) -> list:
    """All 85 CH5 selects, in WHEEL ORDER (group, then `sel_byte`).

    Wheel order because that is the order the fixture's own panel walks and
    the order a bench session re-verifies them in (§5.3). Only the resolved
    LIVE state decides `verified` — the bench table, then
    `config.LASER_PATTERN_TAGS`, then `config.LASER_BENCH_VERIFIED`, lowest
    precedence first — which today is 84 authorable and `pose127` refused.
    A refused shape is GREYED, never hidden: the catalogue is the truth
    about the fixture, including what it will not do (rule 9).
    """
    if refresh:
        reload_catalogs()
    with _LOCK:
        got = _CACHE.get("shapes")
        if got is not None:
            return got
    tc, lz, la, _cfg = _eng()
    table = la.bench_table().get("patterns") or {}
    recs = recipes()["shapes"]
    rows = []
    for name, ent in table.items():
        if not isinstance(ent, dict):
            continue
        grp, sel01, ext, ok, why = la.resolve_pattern(name)
        sel_byte = int(round(float(sel01) * 255.0))
        band = lz.GROUP_BANDS.get(str(grp).lower(), lz.GROUP_BANDS["geo"])
        fam = la.extent_family(ext)
        rec = recs.get(name) if isinstance(recs.get(name), dict) else {}
        vis = str(rec.get("family", "")) or ""
        flat = bool(rec.get("flat", False))
        desc_src = str(ent.get("desc_source") or "(inferred)")
        rows.append({
            "name": name,
            "group": str(grp),
            "sel_byte": sel_byte,
            "ch4_band": [int(band[0]), int(band[1])],
            "extent_class": str(ext),
            "extent_class_reason": str(ent.get("extent_class_reason") or ""),
            "chop_family": fam,
            "verified": bool(ok),
            "reason": str(why),
            "desc": str(ent.get("desc") or ""),
            "desc_source": desc_src,
            "desc_user": desc_src != "(inferred)",
            "family": vis,
            "recipe": list(rec.get("recipe") or []),
            "flat": flat,
            "note": str(rec.get("note") or ""),
            "mapped": bool(rec),
            "photo": _photo_for(str(grp), sel_byte),
            "disagree": _disagreements(flat, vis, str(ext), fam),
        })
    rows.sort(key=lambda r: (r["group"], r["sel_byte"]))
    with _LOCK:
        _CACHE["shapes"] = rows
    return rows


def shape(name: str) -> dict:
    for row in shape_catalog():
        if row["name"] == name:
            return row
    raise NotFound("no shape %r on the wheel" % (name,))


def color_catalog() -> list:
    """The CH2 names, with band and live verified state. CH2 JUMPS — it
    never fades, and a preview that cross-fades a colour is lying."""
    with _LOCK:
        got = _CACHE.get("colors")
        if got is not None:
            return got
    _tc, _lz, la, _cfg = _eng()
    ents = la.bench_table().get("colors") or {}
    rows = []
    for name, ent in ents.items():
        if not isinstance(ent, dict):
            continue
        ch2, ok, why = la.resolve_color(name)
        rows.append({"name": name, "ch2": int(ch2),
                     "band": str(ent.get("band") or ""),
                     "verified": bool(ok), "reason": str(why),
                     "segments": int(_seg_count(name))})
    rows.sort(key=lambda r: r["ch2"])
    with _LOCK:
        _CACHE["colors"] = rows
    return rows


def _seg_count(name: str) -> int:
    """How many coloured arcs a segment bank paints along the path (rule 6).
    A fixed colour is one band; `seg8` is eight. The number is in the NAME —
    the bench table's own key — so this reads it rather than tabulating it.
    """
    s = str(name or "")
    if not s.startswith("seg"):
        return 1
    try:
        return max(1, int(s[3:]))
    except ValueError:
        return 1


def capability_catalog() -> list:
    """The 14 channel capabilities with their live verified state and, for
    a refused one, the exact command that unlocks it (§5.2 STATE chip)."""
    with _LOCK:
        got = _CACHE.get("caps")
        if got is not None:
            return got
    _tc, _lz, la, _cfg = _eng()
    ents = la.bench_table().get("capabilities") or {}
    rows = []
    for name in ents:
        ok, why, ent = la.capability(name)
        rows.append({"name": name, "verified": bool(ok), "reason": str(why),
                     "unlock": _unlock_for(name, ent),
                     "entry": {k: v for k, v in (ent or {}).items()
                               if k not in ("reason",)}})
    rows.sort(key=lambda r: r["name"])
    with _LOCK:
        _CACHE["caps"] = rows
    return rows


def _unlock_for(name: str, ent: dict) -> str:
    """The unlock path, taken from the bench entry's own reason text where
    it names one. Never invented: an entry that does not say how it is
    unlocked gets an empty string and the UI shows the reason alone."""
    why = str((ent or {}).get("reason") or "")
    for tool, cmd in (("drawtest", "laser_test.py drawtest"),
                      ("yfliptest", "laser_test.py yfliptest"),
                      ("whiptest", "laser_test.py whiptest"),
                      ("'chop'", "laser_test.py chop"),
                      ("segtest", "laser_test.py segtest")):
        if tool in why:
            return ".venv\\Scripts\\python.exe " + cmd
    return ""


# ══════════════════════════════════════════════════════════════════════
# 2. THE GESTURE PALETTE
# ══════════════════════════════════════════════════════════════════════
def gesture_catalog(refresh: bool = False) -> list:
    """The 19 macros, verbatim from `docs/shows/_gestures.json` through
    `tc.gesture_registry()` — generated from the file, so a twentieth macro
    appears with no app change (R18, RD §7).

    `reads` is a TYPE GATE, not a vocabulary: a parameter the macro does not
    read is a load error (`tests/test_timecode.py` group 20 asserts
    `reads == defaults.keys()` for every macro), so an inspector generated
    from `reads` cannot offer an illegal field.
    """
    if refresh:
        reload_catalogs()
    with _LOCK:
        got = _CACHE.get("gestures")
        if got is not None:
            return got
    tc, _lz, la, _cfg = _eng()
    table = tc.gesture_registry(paths.SHOWS)
    rows = []
    for kind, spec in table.items():
        spec = spec if isinstance(spec, dict) else {}
        ops = list(spec.get("ops") or [])
        dims = []
        for op in ops:
            d = str(op.get("dim") or "")
            if d and d not in dims:
                dims.append(d)
        group = _DIM_GROUP.get(dims[0] if dims else "", "CONTROL")
        doc = str(spec.get("doc") or "")
        disabled, why = _gesture_disabled(kind, dims)
        rows.append({
            "kind": kind,
            "doc": doc,
            "doc_first": _first_sentence(doc),
            "reads": list(spec.get("reads") or []),
            "defaults": dict(spec.get("defaults") or {}),
            "ops": ops,
            "dims": dims,
            "group": group,
            "impact": bool(spec.get("impact",
                                    kind in _IMPACT_FALLBACK)),
            "disabled": disabled,
            "disabled_reason": why,
        })
    rows.sort(key=lambda r: (_GROUP_ORDER.index(r["group"])
                             if r["group"] in _GROUP_ORDER
                             else len(_GROUP_ORDER), r["kind"]))
    with _LOCK:
        _CACHE["gestures"] = rows
    return rows


def _gesture_disabled(kind: str, dims: list) -> tuple:
    """A macro whose dimension the bench has NOT licensed is disabled with
    the bench's own reason and the unlock path (`write_on` / the draw lane,
    §4.5.6's eleventh row). The gate is the capability table, so the day
    `drawtest` passes the macro lights up as a DATA edit."""
    _tc, _lz, la, _cfg = _eng()
    for dim, cap in (("draw", "draw_band1"), ("yflip", "yflip_cut")):
        if dim in dims:
            ok, why, ent = la.capability(cap)
            if not ok:
                unlock = _unlock_for(cap, ent)
                return True, (why + (" — unlock: " + unlock if unlock else ""))
    return False, ""


def _first_sentence(doc: str) -> str:
    s = str(doc or "").strip()
    for stop in (". ", " — ", " - "):
        j = s.find(stop)
        if 0 < j < 200:
            return s[:j + (1 if stop == ". " else 0)].strip()
    return s[:200]


def gesture(kind: str) -> dict:
    for row in gesture_catalog():
        if row["kind"] == kind:
            return row
    raise NotFound("no gesture macro %r in the registry" % (kind,))


# ══════════════════════════════════════════════════════════════════════
# 3. THE FIXTURE NUMBERS — served, never typed into JS (R9)
# ══════════════════════════════════════════════════════════════════════
def chop_min_s() -> float:
    """The pattern-chop floor: every CH4/CH5 instant on one unit must sit
    this far from the next (L13, `_LawTable._l13_chops`).

    The bench verified the mid-scan switch at `chop_min_note` (1/16) OF THE
    BENCH SESSION'S TEMPO — an ABSOLUTE time, not a 16th of whatever song is
    loaded (pricing it in the show's beats let a 150 BPM show chop at
    100 ms) — rounded DOWN to whole DMX frames so an authored instant never
    quantises to a shorter hold on the wire. 1/16 at 90 BPM = 166.7 ms ->
    6 frames = 150 ms.
    """
    tc, _lz, _la, cfg = _eng()
    tags = getattr(cfg, "LASER_PATTERN_TAGS", None) or {}
    note = str(tags.get("chop_min_note", "1/16") or "1/16")
    try:
        bpm = float(tags.get("chop_note_bpm", 90.0) or 90.0)
    except (TypeError, ValueError):
        bpm = 90.0
    hold = tc._rate_beats(note) * (60.0 / max(1e-6, bpm))
    fr = tc.frame_s()
    return max(fr, int(hold / fr + 1e-9) * fr)


def gate_min_frames() -> int:
    """The CH1 chop floor, 3 frames / 75 ms (`gate_min_frames`)."""
    _tc, _lz, _la, cfg = _eng()
    tags = getattr(cfg, "LASER_PATTERN_TAGS", None) or {}
    try:
        return max(1, int(tags.get("gate_min_frames", 3)))
    except (TypeError, ValueError):                        # pragma: no cover
        return 3


def laser_profile() -> dict:
    """Every constant the laser half of the UI draws, derived at runtime
    (§2.4.5). `lightdesk/engine/profile.py` merges this into
    `GET /profile/fixture`; nothing numeric may be typed in JS (R9).
    """
    with _LOCK:
        got = _CACHE.get("profile")
        if got is not None:
            return got
    tc, lz, la, cfg = _eng()
    tags = getattr(cfg, "LASER_PATTERN_TAGS", None) or {}
    y_min = int(getattr(cfg, "LASER_Y_MIN", 8))
    y_max = int(getattr(cfg, "LASER_Y_MAX", 32))
    rule = [[float(a), float(b)] for a, b in
            (getattr(cfg, "LASER_EXTENT_RULE", ()) or ())]
    out = {
        "dmx_fps": round(1.0 / max(1e-6, tc.frame_s())),
        "frame_s": tc.frame_s(),
        "min_event_s": tc.min_event_s(),
        "min_event_frames": int(getattr(cfg, "TIMECODE_MIN_EVENT_FRAMES", 2)),
        "gate_min_frames": gate_min_frames(),
        "gate_min_s": gate_min_frames() * tc.frame_s(),
        "gate_pulse_min_ms": float(getattr(cfg, "LASER_GATE_PULSE_MIN_MS",
                                           50.0)),
        "gate_pulse_max_ms": float(getattr(cfg, "LASER_GATE_PULSE_MAX_MS",
                                           500.0)),
        "chop_min_s": chop_min_s(),
        "chop_min_note": str(tags.get("chop_min_note", "1/16")),
        "chop_note_bpm": float(tags.get("chop_note_bpm", 90.0) or 90.0),
        "laser_y_min": y_min,
        "laser_y_max": y_max,
        "laser_y_invert": bool(getattr(cfg, "LASER_Y_INVERT", False)),
        "y_band_bytes": y_max - y_min,
        "y_band_values": y_max - y_min + 1,
        "ch14_range": 128,
        "extent_rule": rule,
        "extent_min_size": float(getattr(cfg, "LASER_EXTENT_MIN_SIZE", 0.08)),
        "extent_tol": float(getattr(cfg, "TIMECODE_LAW_EXTENT_TOL", 0.05)),
        "strobe_max_hz": float(getattr(cfg, "LASER_STROBE_MAX_HZ", 8.0)),
        "edge_max_hz": float(getattr(cfg, "LASER_EDGE_MAX_HZ", 10.0)),
        "ch1_edges_per_s": int(getattr(cfg, "TIMECODE_CH1_EDGES_PER_S", 16)),
        "gate_bursts_per_bar": int(getattr(cfg, "TIMECODE_GATE_BURSTS_PER_BAR",
                                           2)),
        "gate_burst_max_s": float(getattr(cfg, "TIMECODE_GATE_BURST_MAX_S",
                                          0.5)),
        "x_travel_max_span_per_beat": la.x_travel_cap(),
        "max_speed_val": int(getattr(cfg, "LASER_MAX_SPEED_VAL", 220)),
        "schedule_lead_s": la.schedule_lead_s(),
        "beat_lead_s": float(getattr(cfg, "LASER_BEAT_LEAD_S", 0.052)),
        "on_value": int(lz.ZQ03251Laser.ON_VALUE),
        "channels": int(getattr(cfg, "LASER_CHANNELS", 16)),
        "addresses": {"laser_l": 450, "laser_r": 470},
        "units": list(tc.UNITS),
        "symmetries": list(tc.SYMMETRIES),
        "lanes": list(tc.LANE_KINDS.get("lasers", ())),
        "onset_lanes": list(getattr(cfg, "TIMECODE_LANES", ())),
        "step_chars": {"rest": tc.STEP_REST, "sustain": tc.STEP_SUSTAIN,
                       "base": tc.STEP_BASE, "hit": tc.STEP_HIT,
                       "burst": tc.STEP_BURST, "hex": tc._HEX16},
        "lane_kinds": {"level": list(tc._LEVEL_LANES),
                       "position": list(tc._POS_LANES),
                       "token": list(tc._TOKEN_LANES),
                       "bool": list(tc._BOOL_LANES),
                       "gate": list(tc._GATE_LANES)},
        "ladders": {
            "y_step": tags.get("y_step_ladder"),
            "angle_sweep": tags.get("angle_sweep_ladder"),
            "spin": tags.get("spin_ladder"),
            "x_sweep": tags.get("x_sweep_ladder"),
        },
        "corridors": {
            "y": {"usable": tags.get("y_step_min_bytes_per_frame_usable"),
                  "smooth_lo": tags.get("y_step_min_bytes_per_frame_smooth"),
                  "smooth_hi": tags.get("y_step_max_bytes_per_frame_smooth"),
                  "units": "bytes/frame over the %d-byte band"
                           % (y_max - y_min)},
            "angle": {"usable": tags.get("angle_sweep_min_rate_usable"),
                      "smooth_lo": tags.get("angle_sweep_min_rate_smooth"),
                      "smooth_hi": tags.get("angle_sweep_max_rate_smooth"),
                      "units": str(tags.get("angle_sweep_rate_units", ""))},
            "x": {"max_span_per_beat": la.x_travel_cap(),
                  "units": "span/beat"},
            "spin": {"usable": tags.get("spin_min_speed_usable"),
                     "smooth_lo": tags.get("spin_min_speed_smooth"),
                     "units": "CH10 speed 0..1"},
            "size": {"units": "no rate limit — the one truly continuous "
                              "channel, and the workhorse"},
        },
        "counts": _counts(),
        "recipes_path": recipes()["path"],
        "recipes_present": recipes()["present"],
    }
    with _LOCK:
        _CACHE["profile"] = out
    return out


def _counts() -> dict:
    """The catalogue's own split, computed — never typed. The two taxonomies
    are reported SEPARATELY (§0.5 made a number)."""
    rows = shape_catalog()
    safety, chop, group, src, vis = {}, {}, {}, {}, {}
    for r in rows:
        safety[r["extent_class"]] = safety.get(r["extent_class"], 0) + 1
        chop[r["chop_family"]] = chop.get(r["chop_family"], 0) + 1
        group[r["group"]] = group.get(r["group"], 0) + 1
        key = "user" if r["desc_user"] else "inferred"
        src[key] = src.get(key, 0) + 1
        vis[r["family"]] = vis.get(r["family"], 0) + 1
    return {"shapes": len(rows),
            "verified": sum(1 for r in rows if r["verified"]),
            "refused": sum(1 for r in rows if not r["verified"]),
            "safety_class": safety, "chop_family": chop, "group": group,
            "desc_source": src, "visual_family": vis,
            "colors": len(color_catalog()),
            "colors_refused": sum(1 for c in color_catalog()
                                  if not c["verified"]),
            "capabilities": len(capability_catalog()),
            "gestures": len(gesture_catalog())}


# ══════════════════════════════════════════════════════════════════════
# 4. THE SAFETY QUERIES — always a QUERY, never a rule (§6.9 rule 4)
# ══════════════════════════════════════════════════════════════════════
def preview_state(params: dict, allow_unverified: bool = False) -> dict:
    """`dmx.laser_authored.preview_state` — what a `lasers.state` actually
    RENDERS: authored vs rendered size and y, the extent verdict, and every
    bench refusal with its named reason. The UI draws the pair; it never
    computes the cap."""
    _tc, _lz, la, _cfg = _eng()
    out = dict(la.preview_state(dict(params or {}),
                               bool(allow_unverified)))
    out["extent_tol"] = laser_profile()["extent_tol"]
    return out


def preview_extent(size: float, y: float, angle: float, group: str,
                   sel: float, spin: float = 0.0) -> dict:
    """`dmx.laser.preview_extent` — the rendered (size, y) for one authored
    state, through the real byte formulas."""
    _tc, lz, _la, _cfg = _eng()
    r_size, r_y = lz.preview_extent(float(size), float(y), float(angle),
                                    str(group), float(sel), float(spin))
    return {"size_authored": float(size), "size_rendered": r_size,
            "size_delta": abs(float(size) - r_size),
            "y_authored": float(y), "y_rendered": r_y,
            "y_delta": abs(float(y) - r_y),
            "extent_tol": laser_profile()["extent_tol"]}


def size_cap(y: float, dev: float = 1.0) -> float:
    """`dmx.laser.worst_dev_size_cap` — the size an author must write so a
    rotation sweep does not pump. dev 1.0 = through vertical, which is also
    what any continuous spin costs. A TALL shape lowered SHRINKS."""
    _tc, lz, _la, _cfg = _eng()
    return float(lz.worst_dev_size_cap(float(y), float(dev)))


def cap_curve(dev: float = 1.0, n: int = 25) -> list:
    """The cap line the size and angle curve views draw across the lane
    (§6.5): [[y, cap], ...] over the whole band, at the band's own
    resolution — 25 authorable values, not a continuous slider."""
    n = max(2, int(n))
    return [[i / float(n - 1), size_cap(i / float(n - 1), dev)]
            for i in range(n)]


def chop_check(from_name: str, to_name: str) -> dict:
    """Is a lit CH4/CH5 change from one shape to another legal?

    The engine's own classifier decides: `tc.laser_pattern_class()` folds
    `tall` into `fanlike`, so `fan -> star` is a legal lit chop and
    `fan -> 8_dots` is not. A cross-family change must hide inside a >= 1
    beat dark window (L8).
    """
    tc, _lz, _la, _cfg = _eng()
    a = tc.laser_pattern_class(str(from_name))
    b = tc.laser_pattern_class(str(to_name))
    known_a, known_b = bool(a), bool(b)
    same = bool(a) and a == b
    out = {"from": from_name, "to": to_name, "from_family": a,
           "to_family": b, "legal": same and from_name != to_name,
           "cross_family": bool(known_a and known_b and not same),
           "no_op": from_name == to_name, "known": known_a and known_b,
           "reason": ""}
    if not (known_a and known_b):
        out["reason"] = ("%r is not a bench-table name"
                         % (from_name if not known_a else to_name))
    elif out["no_op"]:
        out["reason"] = ("a chop to the shape already in force moves no "
                         "byte — the builder refuses it")
    elif out["cross_family"]:
        out["reason"] = ("cross-family: %s (%s) -> %s (%s). Hide this change "
                         "inside a >= 1 beat dark window, or stay in the "
                         "%s family." % (from_name, a, to_name, b, a))
    else:
        out["reason"] = ("same family (%s): the bench-verified lit chop"
                         % a)
    # The size rule still charges the target's height even when the chop is
    # legal in the light — hence the companion size stab, not a refusal.
    try:
        out["to_extent_class"] = shape(str(to_name))["extent_class"]
    except NotFound:
        out["to_extent_class"] = ""
    return out


def chop_targets(from_name: str, y: float = 0.7) -> dict:
    """The browser's most useful state (§6.2 / RD §4.4): opened from a
    pattern-lane step it answers "chops legal from `fan` — 71 targets".

    73 in the fanlike family, less `fan` itself (a no-op) and the refused
    `pose127`. The 11 `line`s and the 1 `dot` field are GREYED, not hidden,
    with the one line that says what to do instead. Naively greying every
    `tall` shape would hide 62 of the 85.
    """
    rows = shape_catalog()
    tc, _lz, _la, _cfg = _eng()
    fam = tc.laser_pattern_class(str(from_name))
    legal, cross, refused = [], [], []
    for r in rows:
        if not r["verified"]:
            refused.append(r["name"])
        elif r["name"] == from_name:
            continue
        elif r["chop_family"] == fam and fam:
            legal.append(r["name"])
        else:
            cross.append(r["name"])
    return {"from": from_name, "from_family": fam,
            "legal": legal, "cross_family": cross, "refused": refused,
            "n_legal": len(legal), "n_cross": len(cross),
            "cap_at_y": size_cap(float(y)),
            "note": ("cross-family: hide this change inside a >= 1 beat dark "
                     "window, or stay in the %s family." % fam) if fam else ""}


def companion_stab(y: float, frames: int) -> dict:
    """The ghost event a `tall` chop needs when the carrier is wider than
    the flat cap (§4.5.6 row 4): a size stab down to `cap_size(y)` with
    `env [0, 1, frames-1]`, for exactly the chop's frames. Same note, other
    dimension — it is free."""
    frames = max(2, int(frames))
    return {"dim": "size", "value": round(size_cap(float(y)), 4),
            "env": [0, 1, frames - 1], "frames": frames,
            "why": "a tall shape's height is charged even when the chop is "
                   "legal in the light; without the stab the event counts "
                   "do not move"}


# ══════════════════════════════════════════════════════════════════════
# 5. FIDELITY 1 — the schedule picture, and the sixteen bytes
# ══════════════════════════════════════════════════════════════════════
def _probe(show):
    """One `_RenderProbe` per loaded show, cached.

    §9.4 group 1 names this path exactly: the bytes the beam-space canvas
    draws are built from `LaserSchedule.state_at()` through the SAME
    `ZQ03251Laser` sequence `show.timecode._RenderProbe._apply` uses. Not a
    copy of it — it.
    """
    tc, _lz, _la, _cfg = _eng()
    key = id(show)
    with _LOCK:
        got = _CACHE.get("probe")
        if got and got[0] == key:
            return got[1]
    p = tc._RenderProbe(show)
    with _LOCK:
        _CACHE["probe"] = (key, p)
    return p


def _schedule(show):
    tc, _lz, _la, _cfg = _eng()
    key = id(show)
    with _LOCK:
        got = _CACHE.get("sched")
        if got and got[0] == key:
            return got[1]
    s = tc.laser_schedule(show)
    with _LOCK:
        _CACHE["sched"] = (key, s)
    return s


def state_bytes(show, state_l: dict, state_r: dict) -> dict:
    """CH1..CH16 for both units, off the real fixture objects.

    `laser_r` carries `mirror=True`, so its byte -> room mapping is the
    fixture's own: getting this wrong reproduces the class of bug that cost
    gate 7 (all 8 wipe-throughs rendering as a unison pan with R pinned
    against CH13 127). The probe's R IS mirrored, so the bytes are the
    room's.
    """
    p = _probe(show)
    return {"L": [int(b) for b in p._apply(p.L, dict(state_l or {}))],
            "R": [int(b) for b in p._apply(p.R, dict(state_r or {}))]}


CHANNEL_NAMES = ("CH1 switch", "CH2 colour", "CH3 flow", "CH4 group",
                 "CH5 pattern", "CH6 dyn", "CH7 dyn speed", "CH8 size",
                 "CH9 scale", "CH10 rotate", "CH11 xflip", "CH12 yflip",
                 "CH13 x", "CH14 y", "CH15 wave", "CH16 draw")

# The pinned and banned channels the byte strip marks (§6.3). Each is a
# CONTRACT the renderer keeps; the strip shows it being kept.
CHANNEL_PINS = {5: "CH6 <= 1", 8: "CH9 = 0", 10: "CH11 = 0", 15: "CH16 = 0",
                3: "CH4 < 192", 0: "CH1 in {0, 235}"}


def pair_state(show, t: float) -> dict:
    """The statement in force at `t`, per unit, in ROOM space.

    `LaserSchedule.state_at()` composes the cumulative statements; the pair
    rule then derives L and R for the two dimensions the renderer re-maps —
    x and angle — through `dmx.laser_authored.sym_pair_x` /
    `sym_pair_angle`, the engine's own functions. A dimension a UNIT-
    ADDRESSED state last wrote is opted out of the pair rule, which is
    exactly why a per-unit x/angle op is room space only under `unison`
    (revise_ot_v22 P0-1).
    """
    _tc, _lz, la, _cfg = _eng()
    sched = _schedule(show)
    t = float(t)
    base = dict(la.BASE_STATE)
    cur = {"L": dict(base), "R": dict(base)}
    owned = {"L": set(), "R": set()}          # dims a unit-addressed state set
    for t0, unit, params in sched.states:
        if t0 > t:
            break
        units = ("L", "R") if unit in ("both", "alt") else (unit,)
        for u in units:
            if u not in cur:
                continue
            cur[u].update({k: v for k, v in params.items() if k != "unit"})
            for k in params:
                if k in ("unit",):
                    continue
                if unit in ("both", "alt"):
                    owned[u].discard(k)
                else:
                    owned[u].add(k)
    sym = str(cur["L"].get("symmetry", "mirror") or "mirror")
    xl, xr = la.sym_pair_x(sym, float(cur["L"].get("x", base["x"]) or 0.0))
    al, ar = la.sym_pair_angle(sym,
                               float(cur["L"].get("angle", 0.0) or 0.0))
    if "x" not in owned["L"]:
        cur["L"]["x"] = xl
    if "x" not in owned["R"]:
        cur["R"]["x"] = xr
    if "angle" not in owned["L"]:
        cur["L"]["angle"] = al
    if "angle" not in owned["R"]:
        cur["R"]["angle"] = ar
    return {"L": cur["L"], "R": cur["R"], "symmetry": sym,
            "unit_owned": {"L": sorted(owned["L"]), "R": sorted(owned["R"])}}


def _apply_excursions(states: dict, events) -> dict:
    """Fold the events still SOUNDING at t on top of the statement.

    `LaserSchedule.active(t)` is the engine's own "what is in flight"
    answer (one bisect back over the longest authored duration). A `gate`
    event takes CH1 off; a `lit` event sets it; every other dimension is a
    value on top of the base.
    """
    out = {"L": dict(states["L"]), "R": dict(states["R"])}
    live = {"L": [], "R": []}
    for e in events:
        units = ("L", "R") if e.unit in ("both", "alt") else (e.unit,)
        for u in units:
            if u not in out:
                continue
            live[u].append({"dim": e.dim, "value": e.value, "kind": e.kind,
                            "t_s": e.t_s, "dur_s": e.dur_s, "hz": e.hz,
                            "env": list(e.env), "label": e.label,
                            "control": bool(e.control)})
            if e.control:
                continue
            if e.dim == "gate":
                out[u]["lit"] = False
                out[u]["_gate"] = str(e.value)
            elif e.dim == "state" and isinstance(e.value, dict):
                out[u].update({k: v for k, v in e.value.items()
                               if k != "unit"})
            elif e.dim in ("pattern", "color"):
                out[u][e.dim] = str(e.value)
            elif e.dim == "lit":
                out[u]["lit"] = bool(float(e.value or 0.0))
            elif e.dim in ("size", "x", "y", "angle", "yflip", "flow",
                           "wave", "spin", "draw"):
                try:
                    out[u][e.dim] = float(e.value)
                except (TypeError, ValueError):
                    pass
    return {"L": out["L"], "R": out["R"], "live": live}


def schedule_at(show, t: float, dev: float = 1.0) -> dict:
    """THE beam-space answer at one instant — fidelity 1 (§0.3).

    Not an approximation of the render: a different question asked of the
    same engine, and labelled as such. Two bisects (`state_at`, `active`)
    plus `preview_state` / `preview_extent` for the authored-vs-rendered
    pair, plus the sixteen bytes off the real fixture objects.

    `t` is SOUND time — the authored instant. `t_wire` is where the same
    picture sits on the wire, 75 ms earlier, because the engine emits early
    on purpose so the photons land on the beat. The file NEVER carries the
    lead and there is no control to compensate for it (§4.2.10).
    """
    _tc, _lz, la, _cfg = _eng()
    sched = _schedule(show)
    t = float(t)
    st = pair_state(show, t)
    folded = _apply_excursions(st, sched.active(t))
    prof = laser_profile()
    units = {}
    for u in ("L", "R"):
        s = folded[u]
        pv = preview_state(s)
        cap = size_cap(float(s.get("y", 0.65) or 0.0), dev)
        units[u] = {
            "state": {k: v for k, v in s.items() if not k.startswith("_")},
            "gate": s.get("_gate", ""),
            "preview": pv,
            "cap": cap,
            "over_cap": float(s.get("size", 0.0) or 0.0) > cap + 1e-9,
            "live": folded["live"][u],
        }
    return {
        "t_s": t,
        "t_wire_s": t - float(sched.lead_s or 0.0),
        "lead_s": float(sched.lead_s or 0.0),
        "symmetry": st["symmetry"],
        "canon_offset": st["L"].get("canon_offset", ""),
        "canon_lag_s": _canon_lag(show, st["L"].get("canon_offset", "")),
        "unit_owned": st["unit_owned"],
        "units": units,
        "bytes": state_bytes(show, folded["L"], folded["R"]),
        "channel_names": list(CHANNEL_NAMES),
        "pins": {str(k): v for k, v in CHANNEL_PINS.items()},
        "y_band": [prof["laser_y_min"], prof["laser_y_max"]],
        "refusals": _refusal_snapshot(),
    }


def _canon_lag(show, offset) -> float:
    """The measured canon lag at this tempo — 325 ms for `1/8` at 90 BPM,
    which is measured, correct and surprising, so the preview draws R at
    its DELAYED state with the tag."""
    _tc, _lz, la, _cfg = _eng()
    if not offset:
        return 0.0
    try:
        beats = la._canon_beats(offset)
    except Exception:                                      # noqa: BLE001
        return 0.0
    return float(beats) * float(getattr(show, "beat_s", 0.5) or 0.5)


def _refusal_snapshot() -> dict:
    """The engine counters the refusal banner lists. ZERO on all of them is
    the shipping bar, so the banner is green and empty on a finished
    passage (§6.3, RD §6.4)."""
    _tc, _lz, la, _cfg = _eng()
    stats = dict(getattr(la, "STATS", {}) or {})
    return {"counters": stats, "reasons": la.refusals()}


def reset_refusals() -> None:
    _tc, _lz, la, _cfg = _eng()
    la.reset_stats()


# ══════════════════════════════════════════════════════════════════════
# 6. GESTURE EXPANSION — the palette preview IS the macro
# ══════════════════════════════════════════════════════════════════════
def gesture_expand(show, t_s: float, kind: str, params: dict,
                   unit: str = "both", label: str = "") -> dict:
    """`tc.expand_gesture()` against the statement in force — the engine's
    own expansion, animated. The palette preview is never an artist's
    impression of a macro: it IS the macro (§5.2).

    A parameter the macro does not `read` is a LOAD ERROR, so this refuses
    it the way the loader does, with the loader's own message.
    """
    tc, _lz, _la, _cfg = _eng()
    p = dict(params or {})
    p["kind"] = str(kind)
    where = "gesture preview"
    try:
        tc._check_gesture(p, where, "preview")
    except tc.TimecodeError as e:
        raise EngineRefused(str(e)) from e
    st = pair_state(show, float(t_s))
    cue = tc.Cue(i=-1, t_s=float(t_s), label=str(label or kind),
                 track="lasers", action="gesture", params=p,
                 at={"t_s": float(t_s)})
    try:
        evs = tc.expand_gesture(show, cue, {"L": st["L"], "R": st["R"]}, 0)
    except tc.TimecodeError as e:
        raise EngineRefused(str(e)) from e
    rows = [e.as_json() for e in evs]
    return {"kind": kind, "unit": unit, "t_s": float(t_s),
            "events": rows,
            "n_events": sum(1 for e in evs if e.counts),
            "n_rows": len(rows),
            "span_s": (max(e.t_s + e.dur_s for e in evs) - float(t_s))
                      if evs else 0.0,
            "impact": bool(gesture(str(kind)).get("impact"))}


def gesture_cost(show, t_s: float, kind: str, params: dict,
                 unit: str = "both") -> dict:
    """What dropping this macro costs, computed BEFORE the drop (§5.2 COST
    chip): counted events, wire rows, seconds of strobe budget, and the
    void it demands."""
    out = gesture_expand(show, t_s, kind, params, unit)
    gate_s = 0.0
    for row in out["events"]:
        if row.get("dim") == "gate":
            gate_s += float(row.get("dur_s", 0.0) or 0.0)
    out["strobe_cost_s"] = gate_s
    out["needs_void"] = bool(out["impact"])
    return out


# ══════════════════════════════════════════════════════════════════════
# 7. THE STEP GRAMMAR — parsed by the engine, never by the front end
# ══════════════════════════════════════════════════════════════════════
def parse_steps(steps, grid, len_bars: float, where: str = "lane") -> dict:
    """`tc.parse_steps()` — the ONE parser. The grid and the string are one
    value edited from either side (§6.4), so both sides go through here.

    A step string that does not fill its window is a LOAD ERROR — "a
    miscount is a rhythm you did not write" — so the editor never emits a
    short string.
    """
    tc, _lz, _la, _cfg = _eng()
    g = grid if isinstance(grid, int) else 16
    if isinstance(grid, dict):
        # onset mode: the window is the onsets in it, not grid x len_bars
        return {"steps": "".join(ch for ch in
                                 ("|".join(steps) if isinstance(steps, list)
                                  else str(steps)) if ch not in "| \t\n"),
                "onset_grid": True, "want": -1}
    try:
        body = tc.parse_steps(steps, int(g), float(len_bars), where,
                              "lane editor")
    except tc.TimecodeError as e:
        raise EngineRefused(str(e)) from e
    return {"steps": body, "onset_grid": False,
            "want": int(round(float(g) * float(len_bars)))}


# ══════════════════════════════════════════════════════════════════════
# 8. CURVES — the corridors, the cost, and the cheapest legal form
# ══════════════════════════════════════════════════════════════════════
def curve_rate(lane: str, v0: float, v1: float, beats: float,
               bpm: float) -> dict:
    """One curve segment's rate, in the units the BENCH measured it in, and
    its verdict against the measured corridor (§6.5).

    The corridors are DRAWN, not validated after the fact — so an illegal
    slope is something a designer can see they are drawing. Every number
    here comes from `config.LASER_PATTERN_TAGS`, which is where the bench
    session wrote them.
    """
    prof = laser_profile()
    corr = dict((prof["corridors"].get(lane) or {}))
    beats = max(1e-6, float(beats))
    bpm = max(1e-6, float(bpm))
    beat_s = 60.0 / bpm
    frames = max(1.0, beats * beat_s / prof["frame_s"])
    delta = abs(float(v1) - float(v0))
    if lane == "y":
        rate = (delta * prof["y_band_bytes"]) / frames
        units = "bytes/frame"
    elif lane == "angle":
        # the ladder is priced in HALF-TURNS PER BAR AT 90 BPM: an absolute
        # rate, not a rate in this song's bars
        bars_at_90 = (beats * beat_s) / (4.0 * (60.0 / 90.0))
        rate = (delta * 2.0) / max(1e-6, bars_at_90)
        units = str(corr.get("units") or "half_turns_per_bar_at_90bpm")
    elif lane == "x":
        rate = delta / beats
        units = "span/beat"
    elif lane == "spin":
        rate = float(v1)
        units = "CH10 speed 0..1"
    else:
        return {"lane": lane, "rate": None, "units": "",
                "verdict": "unlimited", "corridor": corr,
                "why": "CH8 has no rate limit — the one truly continuous "
                       "channel, and the workhorse"}
    lo = corr.get("smooth_lo")
    hi = corr.get("smooth_hi")
    use = corr.get("usable")
    cap = corr.get("max_span_per_beat")
    verdict = "smooth"
    if cap is not None:
        verdict = "smooth" if rate <= float(cap) + 1e-9 else "over"
    else:
        if lo is not None and rate < float(lo):
            verdict = "usable" if (use is not None
                                   and rate >= float(use)) else "choppy"
        if hi is not None and rate > float(hi):
            verdict = "over"
    return {"lane": lane, "rate": rate, "units": units, "verdict": verdict,
            "corridor": corr, "frames": frames, "delta": delta}


def bounce_calc(y_statement: float, to: float, steps: int, beats: float,
                bpm: float) -> dict:
    """`fan_bounce` / `fan_bounce_x4`'s sizing calculator, live
    (AUTHORING.md §5, RD §7.4):

        amp_bytes = |y_statement - to| x <band>
        D_frames  = ((steps-1)/steps) x beats x (60/bpm) x <fps>
        rate      = amp_bytes / D_frames        PASS inside the corridor

    plus the two structural rungs — `steps - 1 <= amp_bytes` (a step that
    cannot move a byte is a step that renders nothing) and >= 1 DMX frame
    per step — and the statement check: author it on a FLAT statement or
    CH8 pumps while CH14 travels.
    """
    prof = laser_profile()
    band = float(prof["y_band_bytes"])
    fps = float(prof["dmx_fps"])
    steps = max(2, int(steps))
    beats = max(1e-6, float(beats))
    bpm = max(1e-6, float(bpm))
    amp = abs(float(y_statement) - float(to)) * band
    d_frames = ((steps - 1) / float(steps)) * beats * (60.0 / bpm) * fps
    rate = amp / max(1e-9, d_frames)
    corr = prof["corridors"]["y"]
    lo = float(corr.get("smooth_lo") or 1.0)
    hi = float(corr.get("smooth_hi") or 2.0)
    use = float(corr.get("usable") or 0.5)
    return {"amp_bytes": amp, "d_frames": d_frames, "rate": rate,
            "smooth": lo <= rate <= hi, "usable": rate >= use,
            "corridor": [use, lo, hi],
            "steps_fit": (steps - 1) <= amp + 1e-9,
            "frame_per_step": (d_frames / float(steps)) >= 1.0,
            "why": "amp_bytes = |y - to| x %d ; D_frames = ((n-1)/n) x beats "
                   "x (60/bpm) x %d" % (int(band), int(fps))}


def curve_cost(show, base_state: dict, lane: str, points, unit: str = "L",
               bpm: float = 0.0) -> dict:
    """`1 event · 817 byte changes` — the readout that makes the dynamic-
    range direction authorable (§6.5, RL-BRIEF §5.1).

    A sweep is ONE event, and its interpolation frames still move bytes.
    Both numbers are MEASURED, not modelled: the byte changes are counted by
    stepping the real fixture object through the curve at the DMX rate, so
    what the curve view prints is what the wire will do.

    `points` are [beat_offset, value] pairs.
    """
    pts = [(float(a), float(b)) for a, b in (points or [])]
    if len(pts) < 2:
        return {"events": 0, "byte_changes": 0, "frames": 0}
    prof = laser_profile()
    fr = float(prof["frame_s"])
    bpm = float(bpm or getattr(show, "bpm", 0.0) or 120.0)
    beat_s = 60.0 / max(1e-6, bpm)
    span_beats = max(1e-6, pts[-1][0] - pts[0][0])
    n = max(2, int(round(span_beats * beat_s / fr)))
    p = _probe(show)
    las = p.L if str(unit) != "R" else p.R
    prev, changes, cap_hits = None, 0, 0
    cap = size_cap(float(base_state.get("y", 0.65) or 0.0))
    for k in range(n + 1):
        f = pts[0][0] + span_beats * (k / float(n))
        v = _interp(pts, f)
        st = dict(base_state)
        st[lane] = v
        row = list(p._apply(las, st))
        if prev is not None:
            changes += sum(1 for a, b in zip(prev, row) if a != b)
        prev = row
        if lane == "size" and v > cap + 1e-9:
            cap_hits += 1
    return {"events": 1, "byte_changes": changes, "frames": n + 1,
            "over_cap_frames": cap_hits, "cap": cap,
            "why": "one authored envelope: RL-BRIEF §5.1 prices a sweep as "
                   "ONE event, and this is what it costs on the wire"}


def _interp(pts, x: float) -> float:
    if x <= pts[0][0]:
        return pts[0][1]
    if x >= pts[-1][0]:
        return pts[-1][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            f = 0.0 if x1 <= x0 else (x - x0) / (x1 - x0)
            return y0 + (y1 - y0) * f
    return pts[-1][1]


# Which authored form each dimension's curve becomes — and the editor SAYS
# WHICH before it commits (§6.5). The macro names are the registry's, so a
# twentieth macro that ramps a dimension is named here as data.
CURVE_FORMS = {
    "size": {"form": "step", "why": "a `lasers.step` with `dur_ms` + `env` "
                                    "— an envelope, ONE counted event"},
    "y": {"form": "gesture", "gesture": "flyover",
          "why": "`flyover` is the registry's y ramp_return (ping-pong)"},
    "x": {"form": "gesture", "gesture": "wipe_through",
          "why": "`wipe_through` is the registry's x ramp; `stairs` is the "
                 "discrete-step (ladder) form"},
    "angle": {"form": "gesture", "gesture": "angle_sweep",
              "why": "`angle_sweep` sizes for the WORST deviation in the "
                     "move and draws the moving cap"},
}


def curve_plan(lane: str, points, beats: float, bpm: float,
               monotone: bool = True) -> dict:
    """The cheapest legal authored form for a drawn curve, NAMED before it
    is committed, with the corridor verdict beside it (§6.5)."""
    pts = [(float(a), float(b)) for a, b in (points or [])]
    row = dict(CURVE_FORMS.get(lane) or
               {"form": "steps", "why": "a position lane's 0-f string"})
    if lane == "x" and not monotone:
        row["gesture"] = "stairs"
    v0 = pts[0][1] if pts else 0.0
    v1 = pts[-1][1] if pts else 0.0
    row.update({"lane": lane, "from": v0, "to": v1,
                "rate": curve_rate(lane, v0, v1, beats, bpm),
                "slopes": corridor_slopes(lane, bpm),
                "events": 1})
    return row


def corridor_slopes(lane: str, bpm: float) -> dict:
    """The corridor, converted to VALUE PER BEAT so the curve view can draw
    it with no arithmetic of its own (R9).

    The bench measured `y` in bytes per FRAME over the band and `angle` in
    half-turns per BAR AT 90 BPM; turning either into "0..1 per beat" needs
    the frame time, the band width and the bench's own tempo, and every one
    of those is a number the front end may not hold.
    """
    prof = laser_profile()
    corr = dict((prof["corridors"].get(lane) or {}))
    bpm = float(bpm or 0.0)
    beat_s = 60.0 / bpm if bpm > 0 else 0.0
    out = {"units": corr.get("units", ""), "lane": lane}
    if not beat_s:
        return out
    if lane == "y":
        band = max(1.0, float(prof["y_band_bytes"]))
        per = (beat_s / float(prof["frame_s"])) / band
    elif lane == "angle":
        bench_bpm = float(prof.get("chop_note_bpm") or 0.0)
        if bench_bpm <= 0:
            return out
        bars_at_bench = beat_s / (4.0 * (60.0 / bench_bpm))
        per = bars_at_bench / 2.0
    elif lane in ("x", "spin"):
        per = 1.0
    else:
        return out
    for key in ("usable", "smooth_lo", "smooth_hi", "max_span_per_beat"):
        v = corr.get(key)
        if v is None:
            continue
        try:
            out[key] = float(v) * per
        except (TypeError, ValueError):                    # pragma: no cover
            pass
    return out


# ══════════════════════════════════════════════════════════════════════
# 9. THE PASSAGE, FRAME BY FRAME — what the live clip preview plays
# ══════════════════════════════════════════════════════════════════════
def clip_frames(show, t0: float, t1: float, dev: float = 1.0,
                max_frames: int = 4000) -> dict:
    """Fidelity 1 for a whole passage, at the DMX rate, in one call.

    The beam-space canvas animates the passage against the audio clock, and
    it must never invent a rendered size between server answers: the extent
    cap is exactly the thing it exists to show, and interpolating it would
    put the app's own arithmetic back on screen (R3). So every frame is
    computed HERE — `state_at` + `active` composed, `preview_extent` for the
    authored/rendered pair, the sixteen bytes off the real fixture objects —
    and the front end only plays the array.

    Struct of arrays, with the pattern and colour NAMES interned, because a
    9-bar passage is ~850 frames and the same six names repeat through all
    of them.

    `t` is SOUND time throughout. The wire moves `lead_s` earlier; the view
    applies that in ONE line and the file never carries it (§4.2.10).
    """
    tc, _lz, la, _cfg = _eng()
    prof = laser_profile()
    fr = float(prof["frame_s"])
    t0 = float(t0)
    t1 = max(t0 + fr, float(t1))
    n = int(round((t1 - t0) / fr))
    step = 1
    if n > int(max_frames):
        step = int(n / float(max_frames)) + 1
        n = int(n / step)
    sched = _schedule(show)
    p = _probe(show)
    names: list = []
    idx: dict = {}

    def intern(s: str) -> int:
        s = str(s or "")
        j = idx.get(s)
        if j is None:
            j = len(names)
            idx[s] = j
            names.append(s)
        return j

    cols = {u: {"lit": [], "pattern": [], "color": [], "size": [],
                "size_rendered": [], "y": [], "y_rendered": [], "x": [],
                "angle": [], "spin": [], "yflip": [], "cap": [],
                "tall": [], "over_cap": [], "bytes": []}
            for u in ("L", "R")}
    times, syms = [], []
    for k in range(n + 1):
        t = t0 + k * step * fr
        st = pair_state(show, t)
        folded = _apply_excursions(st, sched.active(t))
        times.append(round(t, 6))
        syms.append(intern(st["symmetry"]))
        for u in ("L", "R"):
            s = folded[u]
            grp, sel, ext, _ok, _why = la.resolve_pattern(
                str(s.get("pattern", "fan")))
            size = float(s.get("size", 0.0) or 0.0)
            y = float(s.get("y", 0.0) or 0.0)
            ang = float(s.get("angle", 0.0) or 0.0)
            spin = float(s.get("spin", 0.0) or 0.0) \
                if not isinstance(s.get("spin"), dict) \
                else float((s.get("spin") or {}).get("v", 0.0) or 0.0)
            r_size, r_y = _lz_preview(size, y, ang, grp, sel, spin)
            c = cols[u]
            c["lit"].append(1 if s.get("lit") else 0)
            c["pattern"].append(intern(s.get("pattern", "")))
            c["color"].append(intern(s.get("color", "")))
            c["size"].append(round(size, 4))
            c["size_rendered"].append(round(r_size, 4))
            c["y"].append(round(y, 4))
            c["y_rendered"].append(round(r_y, 4))
            c["x"].append(round(float(s.get("x", 0.5) or 0.0), 4))
            c["angle"].append(round(ang, 4))
            c["spin"].append(round(spin, 4))
            c["yflip"].append(round(float(s.get("yflip", 0.0) or 0.0), 3))
            cap = size_cap(y, dev)
            c["cap"].append(round(cap, 4))
            c["tall"].append(1 if str(ext) == "tall" else 0)
            # OVER THE CAP is not "wider than the tall cap": it is what the
            # fixture actually did to the authored size. A flat carrier has
            # no height of its own and carries no cap, and calling it capped
            # would grey the whole flat family for nothing.
            c["over_cap"].append(
                1 if abs(size - r_size) > float(prof["extent_tol"]) else 0)
            c["bytes"].append([int(b) for b in
                               p._apply(p.L if u == "L" else p.R, s)])
    return {"t0": t0, "t1": t1, "frame_s": fr * step, "step": step,
            "n": len(times), "t": times, "names": names, "symmetry": syms,
            "lead_s": float(sched.lead_s or 0.0),
            "y_band": [prof["laser_y_min"], prof["laser_y_max"]],
            "ch14_range": prof["ch14_range"],
            "extent_tol": prof["extent_tol"],
            "units": cols,
            "key": ("struct of arrays, one entry per DMX frame; `pattern` "
                    "and `color` index `names`; `bytes` is CH1..CH16 as the "
                    "real ZQ03251Laser wrote them")}


def _lz_preview(size, y, angle, group, sel, spin):
    _tc, lz, _la, _cfg = _eng()
    return lz.preview_extent(float(size), float(y), float(angle),
                             str(group), float(sel), float(spin))


def curve_cap(lane: str, points, y: float, pattern: str = "",
              angle: float = 0.0, dev: float = 1.0) -> dict:
    """The cap line the curve view draws under a curve (§6.5).

    IT IS A QUERY, NOT A RULE (§6.9 rule 4). Each sample asks
    `preview_extent()` what an authored size of 1.0 RENDERS as for this
    shape at this y and this angle — which IS the cap, computed by the byte
    formulas themselves. So a `tall` shape (charged its height at every
    rotation including 0) gets a flat line, a flat carrier's line TIGHTENS
    as the sweep goes through vertical, and neither behaviour is a rule
    this desk holds: it is the fixture's, read off.

    On an `angle` curve the line therefore MOVES WITH THE CURVE — precisely
    the L14 pump, animated at authoring time instead of measured at gate
    time.
    """
    _tc, lz, la, _cfg = _eng()
    pts = [(float(a), float(b)) for a, b in (points or [])]
    if not pts:
        return {"lane": lane, "points": []}
    name = str(pattern or "")
    if name:
        grp, sel, ext, _ok, _why = la.resolve_pattern(name)
    else:
        grp, sel, ext = "edge", 51 / 255.0, ""

    def cap_at(ang: float) -> float:
        # an authored 1.0 rendered IS the cap at this state
        r_size, _r_y = lz.preview_extent(1.0, float(y), float(ang), grp, sel,
                                         0.0)
        return float(r_size)

    if str(lane) != "angle":
        cap = cap_at(float(angle))
        return {"lane": lane, "moving": False, "pattern": name,
                "extent_class": ext,
                "points": [[pts[0][0], cap], [pts[-1][0], cap]]}
    out = []
    n = 24
    span = max(1e-9, pts[-1][0] - pts[0][0])
    for i in range(n + 1):
        b = pts[0][0] + span * (i / float(n))
        out.append([b, cap_at(_interp(pts, b))])
    moving = max(p[1] for p in out) - min(p[1] for p in out) > 1e-6
    return {"lane": lane, "moving": moving, "pattern": name,
            "extent_class": ext, "points": out,
            "why": "each point is preview_extent(size=1.0) at that angle — "
                   "the cap the fixture itself imposes, not a rule of ours"}
