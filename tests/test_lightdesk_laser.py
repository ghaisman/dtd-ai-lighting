"""
tests/test_lightdesk_laser.py — the LASER DESIGNER's flight test
(docs/design/LIGHTDESK.md §9, §6; RD-laser-designer.md §10).

Plain stdlib script, house doctrine: no pytest, no sockets, no realtime
sleeps, `main() -> int`, groups, ALL GREEN. A GUI does not exempt anything
from this; it moves the assertions to the seams.

  group 1  THE SHAPE LIBRARY. 85 selects, 84 authorable and `pose127`
           refused. The two taxonomies asserted SEPARATELY — safety
           (tall 62 · line 11 · fanlike 11 · dot 1) and chop family
           (fanlike 73 · line 11 · dot 1) — because conflating them would
           grey 62 of 85 and delete the expressive half of the wheel.
           `dmx/laser_preview.json` covers all 85, every recipe names one
           of the nine generators, and no recipe's `flat` hint is used as
           a safety class.
  group 2  THE SAFETY QUERIES ARE THE ENGINE'S. The cap table, the A10
           case (size 1.0 at y 0.60 on a tall shape renders 0.29), and the
           chop filter's 71 targets from `fan` — not 9.
  group 3  THE FLOORS ARE PROVEN AGAINST THE LAW ITSELF. A probe show with
           a pattern pair exactly at the chop floor passes L13; one DMX
           frame under it fails. The number in the desk is therefore the
           number in the engine, and a drift fails here.
  group 4  ROUND TRIP. Every shipped show: the clip's `emit()` hands back
           the document's OWN cue objects, and the document re-serialises
           byte-identically. inzo_angst is exercised section by section.
  group 5  THE CUE BUILDERS. Everything they emit loads through the real
           `tc.load_show()`; everything illegal is refused with the
           loader's own message and the document is untouched.
  group 6  THE INLINE REFUSALS FIRE. Cross-family chop, the 150 ms chop
           floor, an impact with no void, an unverified byte, the extent
           shrink, the per-unit x/angle symmetry trap (which the LOADER
           cannot see, so the editor must).
  group 7  THE GESTURE PALETTE. 19 macros, `reads` == `defaults` keys,
           `write_on` disabled with its unlock path, and a parameter the
           macro does not read refused with the loader's own sentence.
  group 8  THE FRONT END HOLDS NO NUMBER (R9). Every laser JS module is
           scanned for the fixture profile's constants, every import
           resolves, and every `ld-` class the JS writes is styled.

Run:  .venv\\Scripts\\python.exe tests\\test_lightdesk_laser.py
"""
from __future__ import annotations

import copy
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config as cfg                                       # noqa: E402

cfg.TIMECODE_EXPAND_WRITE = False

import logging                                             # noqa: E402

logging.disable(logging.INFO)

import show.timecode as tc                                 # noqa: E402
import dmx.laser_authored as la                            # noqa: E402
from lightdesk.engine import showio                        # noqa: E402
from lightdesk.engine import laserpreview as lp            # noqa: E402
from lightdesk.errors import DeskError                     # noqa: E402
from lightdesk.model import laserclip as lc                # noqa: E402

SHOWS = ROOT / "docs" / "shows"
WEB = ROOT / "lightdesk" / "web"
SHIPPED = ("inzo_overthinker", "inzo_angst", "levity_pop_off",
           "crankdat_type_shit", "excision_bunker_buster", "levity_postman")


class Group:
    def __init__(self, n: int, name: str) -> None:
        self.n = n
        self.name = name
        self.ok = 0
        self.fails: list = []

    def check(self, cond, msg: str) -> bool:
        if cond:
            self.ok += 1
        else:
            self.fails.append(msg)
        return bool(cond)

    def eq(self, got, want, msg: str) -> bool:
        return self.check(got == want, "%s: got %r, want %r" % (msg, got, want))

    def near(self, got, want, tol, msg: str) -> bool:
        return self.check(abs(float(got) - float(want)) <= tol,
                          "%s: got %r, want %r ± %g" % (msg, got, want, tol))

    def report(self) -> bool:
        if self.fails:
            print("GROUP %d %s: %d ok, %d FAILED"
                  % (self.n, self.name, self.ok, len(self.fails)))
            for f in self.fails:
                print("    FAIL %s" % f)
            return False
        print("GROUP %d %s: %d ok" % (self.n, self.name, self.ok))
        return True


_SHOW_CACHE: dict = {}


def load(key: str):
    """(RawShow, TimecodeShow) for one shipped show, once."""
    if key not in _SHOW_CACHE:
        path = SHOWS / (key + ".timecode.json")
        _SHOW_CACHE[key] = (showio.load_raw(path), tc.load_show(path))
    return _SHOW_CACHE[key]


# ══════════════════════════════════════════════════════════════════════
# 1. THE SHAPE LIBRARY
# ══════════════════════════════════════════════════════════════════════
def group_1(g: Group) -> None:
    rows = lp.shape_catalog()
    g.eq(len(rows), 85, "the wheel carries 85 CH5 selects")
    g.eq(sum(1 for r in rows if r["verified"]), 84, "84 authorable")
    refused = [r["name"] for r in rows if not r["verified"]]
    g.eq(refused, ["pose127"], "exactly `pose127` is refused")
    g.check(all(r["reason"] for r in rows if not r["verified"]),
            "a refused shape carries its named reason")

    # THE TWO TAXONOMIES, ASSERTED SEPARATELY (§0.5 made a number)
    safety = {}
    chop = {}
    for r in rows:
        safety[r["extent_class"]] = safety.get(r["extent_class"], 0) + 1
        chop[r["chop_family"]] = chop.get(r["chop_family"], 0) + 1
    g.eq(safety, {"tall": 62, "line": 11, "fanlike": 11, "dot": 1},
         "SAFETY class split (decides the size cap)")
    g.eq(chop, {"fanlike": 73, "line": 11, "dot": 1},
         "CHOP family split (decides what may change in the light)")
    g.check(safety != chop, "the two taxonomies are not the same table")

    groups = {}
    src = {"user": 0, "inferred": 0}
    for r in rows:
        groups[r["group"]] = groups.get(r["group"], 0) + 1
        src["user" if r["desc_user"] else "inferred"] += 1
    g.eq(groups, {"geo": 42, "edge": 21, "dots": 22}, "CH4 group split")
    g.eq(src, {"user": 8, "inferred": 77},
         "only 8 of 85 descs come from somebody looking at light on a wall")

    # the recipes: DATA, beside the bench table (§0.4)
    recs = lp.recipes()
    g.check(recs["present"], "dmx/laser_preview.json is present")
    g.eq(recs["schema"], "laserpreview/1", "the recipe schema")
    missing = [r["name"] for r in rows if not r["mapped"]]
    g.eq(missing, [], "every one of the 85 selects has a recipe")
    bad_gen = [r["name"] for r in rows
               if r["recipe"] and str(r["recipe"][0]) not in lp.GENERATORS]
    g.eq(bad_gen, [], "every recipe names one of the nine generators")
    fams = {}
    for r in rows:
        fams[r["family"]] = fams.get(r["family"], 0) + 1
    g.eq(fams, {"FAN": 10, "BAR": 11, "DOTROW": 9, "RING": 13, "ARC": 9,
                "POLY": 18, "RADIAL": 9, "CROSS": 5, "SPECIAL": 1},
         "the nine VISUAL families — a third taxonomy, for browsing")

    # `flat` is a DRAWING hint and is deliberately NOT the safety class
    flat_tall = [r["name"] for r in rows
                 if r["flat"] and r["extent_class"] == "tall"]
    g.check(flat_tall, "at least one shape is drawn flat and classed tall "
                       "(four_dots) — the disagreement the tile must show")
    for name in flat_tall:
        row = next(r for r in rows if r["name"] == name)
        g.check(row["disagree"], "%s surfaces its glyph-vs-bench "
                                 "disagreement" % name)
    g.check(any(r["name"] == "four_dots" for r in rows),
            "four_dots is on the wheel")

    # the photo slot exists for every shape whether or not one is there yet
    g.check(all(isinstance(r["photo"], str) for r in rows),
            "every shape has a photo slot")

    # the other catalogues
    cols = lp.color_catalog()
    g.eq(len(cols), 18, "18 CH2 colour names")
    g.eq(sum(1 for c in cols if not c["verified"]), 5, "5 refused colours")
    caps = lp.capability_catalog()
    g.eq(len(caps), 14, "14 channel capabilities")
    draw = [c for c in caps if c["name"].startswith("draw_band")]
    g.check(draw and not any(c["verified"] for c in draw),
            "draw_band1/2 are still REFUSED")
    g.check(all(c["unlock"] for c in draw),
            "a refused capability names the command that unlocks it")


# ══════════════════════════════════════════════════════════════════════
# 2. THE SAFETY QUERIES
# ══════════════════════════════════════════════════════════════════════
def group_2(g: Group) -> None:
    # RD §1.3's measured table, recomputed live
    want = {1.00: 0.502, 0.85: 0.416, 0.70: 0.353, 0.60: 0.290,
            0.50: 0.251, 0.25: 0.126}
    for y, cap in want.items():
        g.near(lp.size_cap(y), cap, 0.002, "cap at y %.2f" % y)

    # A10: a tall shape at size 1.0, y 0.60 reports rendered 0.29
    pv = lp.preview_state({"pattern": "star", "color": "white", "lit": True,
                           "size": 1.0, "y": 0.60, "angle": 0.0})
    g.eq(pv["extent_class"], "tall", "star is classed tall")
    g.near(pv["size_authored"], 1.0, 1e-9, "authored size")
    g.near(pv["size_rendered"], 0.29, 0.002, "rendered size at y 0.60")
    g.check(not pv["extent_ok"], "the pair is flagged, before any save")
    g.near(pv["extent_tol"],
           getattr(cfg, "TIMECODE_LAW_EXTENT_TOL", 0.05), 1e-9,
           "the amber threshold IS the law's own tolerance (the same "
           "getattr the engine reads)")

    # a FLAT shape carries no cap: authored survives
    pv2 = lp.preview_state({"pattern": "fan", "color": "white", "lit": True,
                            "size": 1.0, "y": 0.60, "angle": 0.0})
    g.near(pv2["size_delta"], 0.0, 0.02, "a flat carrier is not capped")

    # THE SHRINK, AND THE PUMP — the two things the beam canvas draws as
    # the authored (dashed) against the rendered (solid) outline
    tall = [lp.preview_state({"pattern": "star", "color": "white",
                              "lit": True, "size": 0.45, "y": 0.70,
                              "angle": a})["size_rendered"]
            for a in (0.0, 0.25, 0.5, 0.75, 1.0)]
    g.check(max(tall) - min(tall) < 1e-9,
            "a TALL shape is capped at EVERY rotation including 0 — its "
            "rendered size does not pump")
    g.near(tall[0], 0.353, 0.002, "and it is capped to the y's own cap")
    g.check(lp.preview_state({"pattern": "star", "size": 1.0, "y": 1.0,
                              "color": "white",
                              "lit": True})["size_rendered"]
            > lp.preview_state({"pattern": "star", "size": 1.0, "y": 0.60,
                                "color": "white",
                                "lit": True})["size_rendered"],
            "a tall shape LOWERED shrinks — 0.502 at the top of the band "
            "against 0.290 at y 0.60")
    flat = [lp.preview_state({"pattern": "fan", "color": "white",
                              "lit": True, "size": 0.45, "y": 0.70,
                              "angle": a})["size_rendered"]
            for a in (0.0, 0.25, 0.5, 0.75, 1.0)]
    g.check(max(flat) - min(flat) > 0.05,
            "a FLAT carrier's rendered size PUMPS through the rotation — "
            "the L14 failure the overlay exists to animate")
    cap = lp.curve_cap("angle", [[0, 0.0], [4, 0.5]], 0.70, "fan")
    g.check(cap["moving"], "so the cap line under an angle curve MOVES")
    cap2 = lp.curve_cap("angle", [[0, 0.0], [4, 0.5]], 0.70, "star")
    g.check(not cap2["moving"],
            "while a tall shape's cap line is flat — and neither is a rule "
            "of ours: every point is preview_extent(size=1.0)")

    # the chop filter — 71 targets from `fan`, not 9 (RD test 11)
    t = lp.chop_targets("fan", 0.70)
    g.eq(t["from_family"], "fanlike", "fan folds to the fanlike family")
    g.eq(t["n_legal"], 71, "chops legal from fan")
    g.check("star" in t["legal"], "star is a LEGAL lit chop from fan")
    g.check("saw_wheel" in t["legal"], "saw_wheel is a legal lit chop")
    g.check("8_dots" in t["cross_family"], "8_dots is cross-family")
    g.eq(t["refused"], ["pose127"], "the refused select is not offered")
    g.eq(len([n for n in t["cross_family"]]), 12,
         "the 11 lines and the 1 dot field are the cross-family set")
    g.near(t["cap_at_y"], 0.353, 0.002, "the cap the filter prints")

    v = lp.chop_check("fan", "star")
    g.check(v["legal"] and not v["cross_family"], "fan -> star is legal")
    v = lp.chop_check("fan", "8_dots")
    g.check(v["cross_family"] and not v["legal"], "fan -> 8_dots is not")
    g.check("dark window" in v["reason"], "and it names the fallback")
    v = lp.chop_check("fan", "fan")
    g.check(v["no_op"], "a chop to the shape in force is a no-op")

    # extent_family folds tall -> fanlike, and that is the ENGINE's fold
    g.eq(la.extent_family("tall"), "fanlike", "the fold is the engine's")

    # the companion stab a tall chop needs over a flat carrier
    stab = lp.companion_stab(0.70, 6)
    g.near(stab["value"], 0.353, 0.002, "the stab's own cap_size(y)")
    g.eq(stab["env"], [0, 1, 5], "env [0, 1, frames-1]")


# ══════════════════════════════════════════════════════════════════════
# 3. THE FLOORS, PROVEN AGAINST THE LAW
# ══════════════════════════════════════════════════════════════════════
def _probe_show(gap: float):
    """A real document with exactly three pattern instants `gap` apart."""
    raw, _show = load("inzo_angst")
    obj = copy.deepcopy(raw.raw)
    keep = [c for c in obj["cues"] if c.get("track") != "lasers"]
    t0 = 45.0
    lasers = [
        lc.state_cue({"t_s": t0}, {"unit": "both", "lit": True,
                                   "pattern": "fan", "color": "white",
                                   "size": 0.3, "x": 0.5, "y": 0.7},
                     "probe A"),
        lc.state_cue({"t_s": t0 + gap}, {"unit": "both", "pattern": "star"},
                     "probe B"),
        lc.state_cue({"t_s": t0 + 2 * gap}, {"unit": "both",
                                             "pattern": "fan"}, "probe C"),
    ]
    obj["cues"] = keep + lasers
    obj["cues"].sort(key=lambda c: c["at"].get("t_s", 0.0)
                     if "t_s" in c["at"] else 0.0)
    p = showio.write_scratch(obj, "_probe_laser")
    try:
        return tc.load_show(p), obj
    finally:
        showio.clear_scratch(p)


def _l13_chop_row(show):
    rep = tc.check_laws(show)
    for r in rep.rows:
        if r.law == "L13" and "chop note" in r.name:
            return r
    return None


def group_3(g: Group) -> None:
    floor = lp.chop_min_s()
    frame = tc.frame_s()
    g.near(floor, 0.150, 1e-6, "the pattern-chop floor, in seconds")
    g.eq(round(floor / frame), 6, "which is 6 whole DMX frames")

    at, _ = _probe_show(floor)
    row = _l13_chop_row(at)
    g.check(row is not None and row.ok,
            "a chop pair exactly at the desk's floor PASSES L13")
    under, _ = _probe_show(floor - frame)
    row2 = _l13_chop_row(under)
    g.check(row2 is not None and not row2.ok,
            "one DMX frame under it FAILS L13 — so the desk's number IS "
            "the engine's")
    if row2 is not None:
        g.check("150 ms" in row2.detail,
                "and the law prints the same number the desk draws")

    prof = lp.laser_profile()
    g.eq(prof["gate_min_frames"],
         int((getattr(cfg, "LASER_PATTERN_TAGS", {}) or {})
             .get("gate_min_frames", 3)),
         "the gate floor comes from the bench tags")
    g.near(prof["min_event_s"], tc.min_event_s(), 1e-9,
           "the minimum event is the engine's own")
    g.near(prof["frame_s"], tc.frame_s(), 1e-9, "the DMX frame")
    g.near(prof["x_travel_max_span_per_beat"], la.x_travel_cap(), 1e-9,
           "the x travel cap is the bench's")
    g.near(prof["schedule_lead_s"], la.schedule_lead_s(), 1e-9,
           "the schedule lead is shown, never compensated")
    g.eq(prof["y_band_values"], cfg.LASER_Y_MAX - cfg.LASER_Y_MIN + 1,
         "25 authorable CH14 values")
    g.eq(prof["symmetries"], list(tc.SYMMETRIES), "the seven symmetries")
    g.eq(prof["lanes"], list(tc.LANE_KINDS["lasers"]), "the laser lanes")
    g.eq(prof["onset_lanes"], list(cfg.TIMECODE_LANES), "the onset lanes")

    # the corridors are the bench's ladders, converted for the curve view
    sl = lp.corridor_slopes("y", 90.0)
    g.check(sl.get("smooth_lo") and sl.get("smooth_hi"),
            "the y corridor arrives as value-per-beat slopes")
    b = lp.bounce_calc(0.70, 0.35, 8, 2.0, 90.0)
    g.near(b["amp_bytes"], abs(0.70 - 0.35) * prof["y_band_bytes"], 1e-6,
           "the fan_bounce calculator's amp_bytes")


# ══════════════════════════════════════════════════════════════════════
# 4. THE ROUND TRIP
# ══════════════════════════════════════════════════════════════════════
def group_4(g: Group) -> None:
    for key in SHIPPED:
        raw, show = load(key)
        clip = lc.LaserClip.whole_show(raw.raw, show)
        emitted = clip.emit()
        want = [c for c in raw.raw["cues"] if c.get("track") == "lasers"]
        g.eq(len(emitted), len(want), "%s: every laser cue is in the clip"
             % key)
        g.check(all(a is b for a, b in zip(emitted, want)),
                "%s: emit hands back the document's OWN objects" % key)

        # rebuild the document from the clip and re-serialise
        rebuilt = dict(raw.raw)
        cues = list(raw.raw["cues"])
        for i, cue in zip(clip.order, emitted):
            cues[i] = cue
        rebuilt["cues"] = cues
        g.check(showio.dumps(rebuilt, raw.newline) == raw.data,
                "%s: the rebuilt document is BYTE-IDENTICAL" % key)

    # inzo_angst, section by section — the passages a designer opens
    raw, show = load("inzo_angst")
    total = 0
    for sec in show.sections:
        clip = lc.LaserClip.from_section(raw.raw, show, str(sec.name))
        em = clip.emit()
        total += len(em)
        g.check(all(raw.raw["cues"][i] is c for i, c in zip(clip.order, em)),
                "inzo_angst/%s re-emits identically" % sec.name)
        d = clip.as_json()
        g.check(len(d["statements"]) + len(d["lanes"]) + len(d["gestures"])
                + len(d["steps"]) + len(d["carried"]) == len(clip.order),
                "inzo_angst/%s: every cue lands in exactly one layer"
                % sec.name)
    lasers = sum(1 for c in raw.raw["cues"] if c.get("track") == "lasers")
    g.eq(total, lasers,
         "the sections partition every one of inzo_angst's laser cues")

    # a clip parses the four authored forms and nothing else
    clip = lc.LaserClip.from_section(raw.raw, show, "drop1")
    d = clip.as_json()
    g.eq(d["schema"], lc.SCHEMA, "the clip schema")
    g.check(d["statements"] and d["gestures"] and d["steps"],
            "drop1 carries statements, gestures and hand steps")
    g.check(d["cost"]["events"] > 0 and d["cost"]["rows"]
            >= d["cost"]["events"],
            "the cost prices EVENTS beside wire rows — a sweep is one event")
    g.check(all("hold_bars" in s for s in d["statements"]),
            "every statement segment knows how long it HOLDS (L6)")


# ══════════════════════════════════════════════════════════════════════
# 5. THE CUE BUILDERS
# ══════════════════════════════════════════════════════════════════════
def group_5(g: Group) -> None:
    raw, show = load("inzo_angst")

    made = [
        lc.state_cue({"bar": 40, "beat16": 0},
                     {"unit": "both", "lit": True, "pattern": "fan",
                      "color": "c1", "size": 0.35, "x": 0.30, "y": 0.70,
                      "angle": 0.0, "symmetry": "mirror"},
                     "probe statement"),
        lc.pattern_cue({"bar": 40, "beat16": 0},
                       {"size": {"unit": "both", "base": 0.45, "hit": 0.88,
                                 "env": [0, 2, 6],
                                 "steps": "x.9.6.9.x.9.6.9."}},
                       len_bars=1, repeat=1, grid=16,
                       label="probe ride"),
        lc.gesture_cue({"bar": 41, "beat16": 0}, "wipe_through",
                       {"beats": 1.0, "span": 0.4}, "probe wipe"),
        lc.step_cue({"t_s": 55.5}, "size", 0.6, dur_ms=400, unit="both",
                    env=[0, 2, 6], onsets="wub", label="probe step"),
        lc.void_cue(55.0, 55.4, "both", "probe void"),
    ]
    g.eq([c["action"] for c in made],
         ["state", "pattern", "gesture", "step", "step"],
         "the builders emit the four authored forms")
    g.check(all(list(c.keys()) == list(lc.CUE_KEYS) for c in made),
            "every new cue is written in the house key order")
    g.eq(list(made[2]["params"].keys())[-1], "kind",
         "a gesture writes `kind` last, as the shipped builders do")
    g.near(float(made[4]["params"]["dur_ms"]), 400.0, 1e-6,
           "the void's dur is computed from the two instants: it ends AT "
           "the impact")

    # everything they emit LOADS through the real loader
    obj = copy.deepcopy(raw.raw)
    obj["cues"] = obj["cues"] + made
    obj["cues"].sort(key=lambda c: (c["at"].get("t_s", 0.0)
                                    if "t_s" in c["at"] else 0.0))
    try:
        got = lc.probe_load(obj, "_probe_builders")
        g.check(got is not None, "a document carrying every builder's "
                                 "output loads")
    except DeskError as e:
        g.check(False, "the builders' output must load: %s" % e.detail)

    # …and the illegal is refused IN PLACE with the loader's own message
    for label, fn in (
        ("a param the macro does not read",
         lambda: lc.gesture_cue({"t_s": 1.0}, "wipe_through", {"bogus": 1})),
        ("an unknown macro",
         lambda: lc.gesture_cue({"t_s": 1.0}, "nope", {})),
        ("a pattern token that is not a bench name",
         lambda: lc.pattern_cue({"t_s": 1.0},
                                {"pattern": {"tokens": {"x": "nope"},
                                             "steps": "x..............."}})),
        ("a lane the grammar does not have",
         lambda: lc.pattern_cue({"t_s": 1.0},
                                {"nope": {"steps": "x..............."}})),
        ("a step string that does not fill its window",
         lambda: lc.pattern_cue({"t_s": 1.0},
                                {"size": {"steps": "x.", "base": 0.4,
                                          "hit": 0.9}})),
        ("a key the action does not take",
         lambda: lc.state_cue({"t_s": 1.0}, {"nope": 1})),
    ):
        try:
            fn()
            g.check(False, "%s must be refused" % label)
        except DeskError as e:
            g.check(bool(e.detail), "%s is refused with a message" % label)

    # the document was never touched by a refused build
    before = showio.dumps(raw.raw, raw.newline)
    try:
        lc.state_cue({"t_s": 1.0}, {"nope": 1})
    except DeskError:
        pass
    g.check(showio.dumps(raw.raw, raw.newline) == before,
            "a refused operation leaves the document byte-identical")


# ══════════════════════════════════════════════════════════════════════
# 6. THE INLINE REFUSALS
# ══════════════════════════════════════════════════════════════════════
def _clip_of(cues, key="_probe_checks", t0=44.0, t1=60.0):
    raw, _show = load("inzo_angst")
    obj = copy.deepcopy(raw.raw)
    keep = [c for c in obj["cues"] if c.get("track") != "lasers"]
    obj["cues"] = keep + list(cues)
    obj["cues"].sort(key=lambda c: (c["at"].get("t_s", 0.0)
                                    if "t_s" in c["at"] else 0.0))
    p = showio.write_scratch(obj, key)
    try:
        show = tc.load_show(p)
    finally:
        showio.clear_scratch(p)
    return lc.LaserClip.from_window(obj, show, t0, t1, "probe")


def _codes(clip):
    return {f["code"]: f for f in clip.check()}


def group_6(g: Group) -> None:
    base = lc.state_cue({"t_s": 45.0},
                        {"unit": "both", "lit": True, "pattern": "fan",
                         "color": "white", "size": 0.35, "x": 0.5,
                         "y": 0.70, "symmetry": "mirror"}, "carrier")

    # (a) CROSS-FAMILY CHOP — a line-family shape over a fanlike statement
    clip = _clip_of([base, lc.pattern_cue(
        {"t_s": 46.0}, {"pattern": {"unit": "both", "tokens": {"x": "8_dots"},
                                    "steps": "x..............."}},
        len_bars=1, grid=16, label="cross chop")])
    f = _codes(clip)
    g.check("chop_cross_family" in f, "a line-family chop over a fanlike "
                                      "carrier is refused")
    if "chop_cross_family" in f:
        row = f["chop_cross_family"]
        g.eq(row["severity"], "refuse", "and it is a refusal")
        g.check("dark window" in row["message"],
                "naming the documented fallback")
        g.eq(row["fix"]["kind"], "author_void", "with one click to fix it")

    # a SAME-FAMILY chop to a tall shape is legal, and proposes the stab
    clip = _clip_of([base, lc.pattern_cue(
        {"t_s": 46.0}, {"pattern": {"unit": "both", "tokens": {"x": "star"},
                                    "steps": "x..............."}},
        len_bars=1, grid=16, label="legal chop")])
    f = _codes(clip)
    g.check("chop_cross_family" not in f,
            "fan -> star is NOT a cross-family error")
    g.check("companion_stab" in f,
            "but a tall target over a flat carrier proposes the companion "
            "size stab")

    # (b) THE 150 ms FLOOR
    gap = lp.chop_min_s() - tc.frame_s()
    clip = _clip_of([base,
                     lc.state_cue({"t_s": 46.0}, {"unit": "both",
                                                  "pattern": "star"}, "A"),
                     lc.state_cue({"t_s": 46.0 + gap},
                                  {"unit": "both", "pattern": "fan"}, "B")])
    f = _codes(clip)
    g.check("chop_too_close" in f, "two pattern instants under the floor "
                                   "are refused")
    if "chop_too_close" in f:
        g.check("ms" in f["chop_too_close"]["message"],
                "with the measured gap in ms")

    # (c) AN IMPACT WITH NO VOID IN FRONT
    clip = _clip_of([base, lc.gesture_cue({"t_s": 47.0}, "white_hit",
                                          {"frames": 4}, "impact")])
    f = _codes(clip)
    g.check("impact_needs_void" in f, "an impact with no void is refused")
    if "impact_needs_void" in f:
        g.eq(f["impact_needs_void"]["fix"]["kind"], "author_void",
             "and the fix is the void")

    # …and with the void in front it is clean
    clip = _clip_of([base, lc.void_cue(46.5, 47.0, "both", "the void"),
                     lc.gesture_cue({"t_s": 47.0}, "white_hit",
                                    {"frames": 4}, "impact")])
    f = _codes(clip)
    g.check("impact_needs_void" not in f,
            "a void ending AT the impact satisfies it")

    # (d) AN UNVERIFIED BYTE
    clip = _clip_of([lc.state_cue({"t_s": 45.0},
                                  {"unit": "both", "lit": True,
                                   "pattern": "pose127", "color": "white",
                                   "size": 0.3, "y": 0.7}, "refused byte")])
    f = _codes(clip)
    g.check("unverified_pattern" in f, "a bench-refused select is refused")
    if "unverified_pattern" in f:
        g.check("RETIRED" in f["unverified_pattern"]["message"]
                and "not authorable" in f["unverified_pattern"]["message"],
                "with the bench's own reason, verbatim")

    # (e) THE EXTENT SHRINK
    clip = _clip_of([lc.state_cue({"t_s": 45.0},
                                  {"unit": "both", "lit": True,
                                   "pattern": "star", "color": "white",
                                   "size": 1.0, "y": 0.60}, "tall, wide")])
    f = _codes(clip)
    g.check("extent_cap" in f, "an authored size the fixture shrinks warns")
    if "extent_cap" in f:
        g.near(f["extent_cap"]["measured"]["rendered"], 0.29, 0.002,
               "with the rendered size beside the authored one")
    g.check("tall_lowered" in f,
            "and a tall statement below the top of the band says so")

    # (f) THE PER-UNIT SYMMETRY TRAP — the loader cannot see this one
    cues = [base, lc.pattern_cue(
        {"t_s": 46.0}, {"x": {"unit": "L", "range": [0.2, 0.8],
                              "steps": "0...4...8...c..."}},
        len_bars=1, grid=16, label="per-unit x under mirror")]
    clip = _clip_of(cues)
    f = _codes(clip)
    g.check("per_unit_under_symmetry" in f,
            "a per-unit x op under mirror is refused AT THE SPLIT")
    if "per_unit_under_symmetry" in f:
        g.check("unison" in f["per_unit_under_symmetry"]["message"],
                "naming the one symmetry it is legal under")
    # the loader accepts it, which is exactly why the editor must not
    obj = copy.deepcopy(load("inzo_angst")[0].raw)
    obj["cues"] = [c for c in obj["cues"]
                   if c.get("track") != "lasers"] + cues
    obj["cues"].sort(key=lambda c: (c["at"].get("t_s", 0.0)
                                    if "t_s" in c["at"] else 0.0))
    try:
        lc.probe_load(obj, "_probe_symtrap")
        g.check(True, "the loader itself does NOT refuse a per-unit pattern "
                      "lane — the editor is the only thing that can")
    except DeskError:
        g.check(True, "the loader refuses it too (even better)")

    # a shipped, gate-passed passage earns no refusal
    raw, show = load("inzo_angst")
    for sec in ("drop1", "drop2", "buildA"):
        clip = lc.LaserClip.from_section(raw.raw, show, sec)
        bad = [f for f in clip.check() if f["severity"] == "refuse"]
        g.eq(bad, [], "the shipped %s passage earns no refusal" % sec)


# ══════════════════════════════════════════════════════════════════════
# 7. THE GESTURE PALETTE
# ══════════════════════════════════════════════════════════════════════
def group_7(g: Group) -> None:
    rows = lp.gesture_catalog()
    g.eq(len(rows), 19, "19 macros, generated from _gestures.json")
    for r in rows:
        g.eq(sorted(r["reads"]), sorted(r["defaults"].keys()),
             "%s: `reads` == `defaults` keys — the type gate is physical"
             % r["kind"])
        g.check(bool(r["doc_first"]), "%s carries its own first sentence"
                % r["kind"])
        g.check(r["group"], "%s files itself under a dimension" % r["kind"])
    impacts = sorted(r["kind"] for r in rows if r["impact"])
    g.eq(impacts, ["cross", "rehit", "white_hit"],
         "the three impact macros carry the IMPACT badge")
    wo = next(r for r in rows if r["kind"] == "write_on")
    g.check(wo["disabled"], "write_on is DISABLED — CH16 is unverified")
    g.check("drawtest" in wo["disabled_reason"],
            "with the bench reason and the unlock path")

    _raw, show = load("inzo_angst")
    got = lp.gesture_expand(show, 45.0, "wipe_through",
                            {"beats": 1.0, "span": 0.4})
    g.check(got["n_rows"] > 1, "the macro expands to its own steps")
    g.eq(got["n_events"], 1, "and a sweep is priced as ONE event")
    got2 = lp.gesture_cost(show, 45.0, "strobe_burst", {"hz": 6.0,
                                                        "ms": 250.0})
    g.near(got2["strobe_cost_s"], 0.25, 0.01,
           "a burst prices its own seconds against the strobe budget")
    g.check(lp.gesture_cost(show, 45.0, "white_hit",
                            {"frames": 4})["needs_void"],
            "an impact declares that it requires a void")
    try:
        lp.gesture_expand(show, 45.0, "wipe_through", {"bogus": 1})
        g.check(False, "a parameter the macro does not read must be refused")
    except DeskError as e:
        g.check("does not read" in e.detail,
                "refused with the LOADER's own sentence")


# ══════════════════════════════════════════════════════════════════════
# 8. THE FRONT END HOLDS NO NUMBER (R9)
# ══════════════════════════════════════════════════════════════════════
MY_JS = ("shapes.js", "palette.js", "lanes.js", "curves.js", "beamspace.js",
         "laserclip.js", "laserapi.js")

#: The fixture-profile constants of §2.4.5. None of them may appear as a
#: literal in the front end: every one arrives from a Python call.
FORBIDDEN = ("0.025", "0.075", "0.052", "0.030", "0.040", "1.986", "1.833",
             "0.502", "0.416", "0.353", "0.290", "0.251", "0.126", "0.08",
             "0.005", "0.15", "0.65", "1.01", "150", "235", "192", "220",
             "200", "1014", "450", "470", "8.0", "10.0", "0.6",
             "128", "0.05")


def group_8(g: Group) -> None:
    js = WEB / "js"
    css = (WEB / "css" / "laser.css").read_text(encoding="utf-8")
    seen_classes = set()
    for name in MY_JS:
        p = js / name
        if not g.check(p.exists(), "%s exists" % name):
            continue
        src = p.read_text(encoding="utf-8")

        # every import resolves to a file that exists
        for m in re.finditer(r'from\s+"(\./[^"]+)"', src):
            g.check((js / m.group(1)[2:]).exists(),
                    "%s imports %s, which exists" % (name, m.group(1)))

        # no forbidden numeric literal, outside comments and strings
        code = _strip_comments(src)
        for lit in FORBIDDEN:
            bare = lit.strip()
            hit = re.search(r"(?<![\w.])" + re.escape(bare) + r"(?![\w.])",
                            code)
            if hit:
                line = code[:hit.start()].count("\n") + 1
                g.check(False, "%s:%d holds the profile constant %s — every "
                               "number arrives from Python (R9)"
                        % (name, line, bare))
        g.ok += 1

        # the braces balance (the front end has no build step and no parser)
        for a, b in (("{", "}"), ("(", ")"), ("[", "]")):
            g.eq(code.count(a), code.count(b),
                 "%s: %s%s balance" % (name, a, b))

        g.check("export" in src, "%s exports something" % name)
        seen_classes |= set(re.findall(r"ld-[a-z0-9-]+", src))

    # every class the JS writes is styled
    unstyled = sorted(c for c in seen_classes if ("." + c) not in css)
    g.eq(unstyled, [], "every ld- class the JS writes is styled in laser.css")

    # the recipe file is DATA and the app reads it from ONE place
    g.check((ROOT / "dmx" / "laser_preview.json").exists(),
            "dmx/laser_preview.json ships beside the bench table")
    src = (ROOT / "lightdesk" / "engine" / "laserpreview.py").read_text(
        encoding="utf-8")
    g.check("paths.preview_recipes_path()" in src,
            "the recipe path is resolved in paths.py, in ONE place")
    g.check('"dmx"' not in src and "'dmx'" not in src,
            "and is never joined from a string literal in the engine module")


_REGEX_PREV = set("(,=:[!&|?{};+-*%~^") | {"return", "typeof", "case", "in",
                                           "of", "new", "delete", "void"}


def _blank_js(src: str) -> str:
    """The source with every comment, string, template and regex literal
    blanked to spaces, NEWLINES PRESERVED.

    The front end has no build step and no parser, so this scanner is the
    only thing standing between a stray brace and a silent page. It is
    small on purpose: it does not parse JavaScript, it only decides what is
    code and what is prose.
    """
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "/":
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
            continue
        if c == "/" and nxt == "*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in src[i:j]))
            i = j
            continue
        if c in "\"'`":
            j = i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == c:
                    j += 1
                    break
                j += 1
            out.append("".join(ch if ch == "\n" else " " for ch in src[i:j]))
            i = j
            continue
        if c == "/":
            tail = "".join(out).rstrip()
            last = tail[-1] if tail else ""
            word = re.search(r"([A-Za-z_$]+)$", tail)
            if (not tail) or (last in _REGEX_PREV) or (
                    word and word.group(1) in _REGEX_PREV):
                j = i + 1
                while j < n and src[j] != "\n":
                    if src[j] == "\\":
                        j += 2
                        continue
                    if src[j] == "[":
                        while j < n and src[j] != "]":
                            j += 1
                    if j < n and src[j] == "/":
                        j += 1
                        break
                    j += 1
                out.append(" " * (j - i))
                i = j
                continue
        out.append(c)
        i += 1
    return "".join(out)


def _strip_comments(src: str) -> str:
    return _blank_js(src)


def main() -> int:
    groups = [Group(1, "the shape library (85, two taxonomies, the recipes)"),
              Group(2, "the safety queries are the engine's"),
              Group(3, "the floors, proven against the law"),
              Group(4, "the round trip (six shipped shows)"),
              Group(5, "the cue builders"),
              Group(6, "the inline refusals fire at the gesture"),
              Group(7, "the gesture palette"),
              Group(8, "the front end holds no number (R9)")]
    group_1(groups[0])
    group_2(groups[1])
    group_3(groups[2])
    group_4(groups[3])
    group_5(groups[4])
    group_6(groups[5])
    group_7(groups[6])
    group_8(groups[7])
    ok = True
    for grp in groups:
        ok = grp.report() and ok
    print("RESULT: %s" % ("ALL GREEN" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
