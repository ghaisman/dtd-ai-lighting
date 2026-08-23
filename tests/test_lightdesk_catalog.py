"""
tests/test_lightdesk_catalog.py — the library cannot drift (LIGHTDESK.md
§9.3, R18).

Plain stdlib script, house doctrine: no pytest, no sockets, no realtime
sleeps.

The catalogue is the app's single biggest correctness risk, because it is
the one place where "a name in the palette that nothing renders" — the
shape of this repo's two most expensive bugs — becomes possible again. So
every count is asserted against a FRESH in-process enumeration of the live
modules, and the two shape taxonomies are asserted SEPARATELY:

  group 1  the lasers: 85 shapes with 84 live-verified and `pose127`
           refused; the SAFETY split (`tall` 62 / `line` 11 / `fanlike` 11 /
           `dot` 1) and the CHOP-FAMILY split (`fanlike` 73 / `line` 11 /
           `dot` 1) as two different answers (§0.5); 18 colours with 5
           refused; 14 capabilities with `draw_band1`/`draw_band2` refused;
           19 gestures whose `reads` equals `defaults.keys()`.
  group 2  the bed: 18 mover programs, 8 scenes, 8 poses, 10 LED programs,
           7 looks, 11 palettes, 15 carriers with 5 strobe-class, the 7
           `LASER_MOMENT_NAMES` — and the six dead moment names ABSENT from
           every offered list (R6).
  group 3  the RESOLVED live state decides. The raw file says 83 verified;
           `resolve_pattern()` says 84, because `config.LASER_PATTERN_TAGS`
           and `config.LASER_BENCH_VERIFIED` sit above it. Asserted from
           both directions, so a future reader cannot mistake one for the
           other.
  group 4  the fixture profile: every §2.4.5 constant is present, is a
           COMPUTATION where the design says it is (the 150 ms chop floor
           is `chop_min_note` at `chop_note_bpm` floored to whole frames),
           and matches a fresh read of the module that owns it.
  group 5  `dmx/laser_preview.json`, when it is present: all 85 selects
           covered, every recipe naming one of the nine generators, and no
           recipe's `flat` hint used as a safety class.

Run:  .venv\\Scripts\\python.exe tests\\test_lightdesk_catalog.py
"""
from __future__ import annotations

import json
import logging
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

logging.disable(logging.CRITICAL)

from lightdesk import paths                                   # noqa: E402
from lightdesk.engine import catalog as C                     # noqa: E402
from lightdesk.engine import profile as P                     # noqa: E402

import config as cfg                                          # noqa: E402
import show.timecode as tc                                    # noqa: E402
from dmx import laser as L                                    # noqa: E402
from dmx import laser_authored as la                          # noqa: E402

GENERATORS = ("fan", "bar", "dotrow", "ring", "arc", "poly", "radial",
              "spiral", "special")


class Group:
    def __init__(self, num: int, title: str) -> None:
        self.num, self.title = num, title
        self.fails: list = []
        self.checks = 0

    def check(self, cond, msg: str) -> bool:
        self.checks += 1
        if not cond:
            self.fails.append(msg)
            return False
        return True

    def eq(self, got, want, what: str) -> bool:
        return self.check(got == want, "%s: got %r, expected %r"
                          % (what, got, want))

    def report(self) -> bool:
        tag = "PASS" if not self.fails else "FAIL"
        print("%s  group %d: %s (%d checks)" % (tag, self.num, self.title,
                                                self.checks))
        for msg in self.fails[:8]:
            print("        %s" % msg)
        if len(self.fails) > 8:
            print("        ... and %d more" % (len(self.fails) - 8))
        return not self.fails


def tally(rows, field):
    out = {}
    for r in rows:
        out[r[field]] = out.get(r[field], 0) + 1
    return out


# ══════════════════════════════════════════════════════════════════════
def group_1(g: Group) -> None:
    cat = C.catalog(force=True)
    shapes = cat["shapes"]
    table = la.bench_table().get("patterns") or {}

    g.eq(len(shapes), len(table), "shape count vs the bench table")
    g.eq(len(shapes), 85, "shape count")
    live_ok = [n for n in table if la.resolve_pattern(n)[3]]
    g.eq(sum(1 for s in shapes if s["verified"]), len(live_ok),
         "authorable shapes vs a fresh resolve_pattern() sweep")
    g.eq(sum(1 for s in shapes if s["verified"]), 84, "authorable shapes")
    refused = [s["name"] for s in shapes if not s["verified"]]
    g.eq(refused, ["pose127"], "the refused shape")
    bad = [s for s in shapes if not s["verified"] and not s["reason"]]
    g.check(not bad, "a refused shape with no named reason: %s"
                     % [s["name"] for s in bad])

    # §0.5 — THE TWO TAXONOMIES, asserted separately. Conflating them would
    # grey 62 of 85 shapes and delete the expressive half of the wheel.
    g.eq(tally(shapes, "extent_class"),
         {"tall": 62, "line": 11, "fanlike": 11, "dot": 1},
         "the SAFETY split (extent_class)")
    g.eq(tally(shapes, "chop_family"),
         {"fanlike": 73, "line": 11, "dot": 1},
         "the CHOP-FAMILY split (extent_family)")
    g.check(tally(shapes, "extent_class") != tally(shapes, "chop_family"),
            "the two taxonomies came out identical — one of them is being "
            "computed from the other")
    for s in shapes:
        if s["extent_class"] == "tall":
            g.checks += 1
            if s["chop_family"] != "fanlike":
                g.fails.append("%s is `tall` but folds to %r, not `fanlike`"
                               % (s["name"], s["chop_family"]))
                break
    # `fan -> star` is a LEGAL lit chop; `fan -> 8_dots` is not.
    fam = {s["name"]: s["chop_family"] for s in shapes}
    g.eq(fam.get("fan"), fam.get("star"),
         "fan and star are not in the same chop family — the browser would "
         "refuse the legal chop")
    g.check(fam.get("fan") != fam.get("8_dots"),
            "fan and 8_dots came out in the same chop family — the browser "
            "would allow a cross-family chop in the light")
    chop_targets = sum(1 for s in shapes
                       if s["chop_family"] == "fanlike" and s["verified"]
                       and s["name"] != "fan")
    g.eq(chop_targets, 71, "chop targets from `fan` (§9.5 test 5)")

    g.eq(tally(shapes, "group"), {"geo": 42, "dots": 22, "edge": 21},
         "the wheel groups")
    # §6.2: only 8 of 85 descs come from somebody looking at light on a wall
    photo = sum(1 for s in shapes if s["desc_source"] != "(inferred)")
    g.eq(photo, 8, "descs from a bench session (the rest are APPROX)")

    colors = [c for c in cat["colors"] if not c.get("palette_ref")]
    g.eq(len(colors), 18, "CH2 colours")
    g.eq(sorted(c["name"] for c in colors if not c["verified"]),
         ["flow_whole", "pattern_default", "rainbow7", "seg3", "seg4"],
         "the refused colours")
    caps = cat["capabilities"]
    g.eq(len(caps), 14, "capabilities")
    g.eq(sorted(c["name"] for c in caps if not c["verified"]),
         ["draw_band1", "draw_band2"], "the refused capabilities")
    for c in caps:
        if not c["verified"]:
            g.check(bool(c.get("unlock")),
                    "%s is refused with no unlock command" % c["name"])

    gest = cat["gestures"]
    g.eq(len(gest), 19, "gestures")
    reg = tc.gesture_registry(paths.SHOWS)
    g.eq(sorted(x["name"] for x in gest), sorted(reg), "gesture names")
    for x in gest:
        g.checks += 1
        if sorted(x["reads"]) != sorted(x["defaults"].keys()):
            g.fails.append("%s: `reads` %s != defaults %s — the inspector "
                           "would offer a parameter the macro does not read, "
                           "which is a LOAD ERROR"
                           % (x["name"], sorted(x["reads"]),
                              sorted(x["defaults"])))
    wo = [x for x in gest if x["name"] == "write_on"]
    g.check(wo and not wo[0]["verified"],
            "`write_on` is not disabled — the DRAW lane is bench-refused")
    g.eq(len(cat["symmetries"]), 7, "symmetries")
    g.eq(cat["symmetries"], list(tc.SYMMETRIES), "symmetry names")
    g.eq(len(cat["laser_lanes"]), 14, "laser lanes")
    g.eq(cat["laser_lanes"], list(tc.LANE_KINDS["lasers"]), "lane names")


def group_2(g: Group) -> None:
    cat = C.catalog()
    c = cat["meta"]["counts"]
    g.eq(c["mover_programs"], 18, "mover programs")
    g.eq(c["mover_scenes"], 8, "mover scenes")
    g.eq(c["mover_poses"], 8, "mover poses")
    g.eq(c["led_programs"], 10, "LED programs")
    g.eq(c["looks"], 7, "looks")
    g.eq(c["palettes"], 11, "palettes")
    g.eq(c["carriers"], 15, "room carriers")
    g.eq(c["carriers_strobe_class"], 5, "strobe-class carriers")
    g.eq(c["laser_moments"], 7, "LASER_MOMENT_NAMES")
    g.eq(sorted(cat["laser_moments"]), sorted(tc.LASER_MOMENT_NAMES),
         "laser moment names")

    import dmx.mover_programs as mp
    import dmx.scenes as sc
    import effects.programs as ep
    g.eq(sorted(x["name"] for x in cat["mover_programs"]),
         sorted(mp.MOVER_PROGRAMS), "mover program names")
    g.eq(sorted(x["name"] for x in cat["mover_scenes"]), sorted(sc.SCENES),
         "mover scene names")
    g.eq(sorted(x["name"] for x in cat["led_programs"]),
         sorted(ep.LED_PROGRAMS), "LED program names")

    # R6 — the six dead moment names are ABSENT from every offered list.
    offered = set()
    for key in ("moments", "carriers", "accents", "laser_moments", "looks",
                "mover_programs", "led_programs"):
        for row in cat[key]:
            offered.add(row["name"] if isinstance(row, dict) else str(row))
    for dead in C.DEAD_MOMENTS:
        g.checks += 1
        if dead in offered:
            g.fails.append("R6: %r is offered although nothing renders it"
                           % dead)
    hidden = {m["name"] for m in cat["moments_hidden"]}
    g.eq(sorted(hidden), sorted(C.DEAD_MOMENTS), "the hidden moment names")
    for m in cat["moments_hidden"]:
        g.check(bool(m["reason"]), "%s is hidden with no reason" % m["name"])
    for m in cat["moments"]:
        g.check(m["renders"], "%s is offered but marked as not rendering"
                              % m["name"])

    # §5.2: the 16 legacy laser cues are SHOWN and explained, never hidden
    g.eq(len(cat["legacy_laser_cues"]), 16, "legacy laser cue names")
    legal = [x["name"] for x in cat["legacy_laser_cues"]
             if x["legal_under_exclusive"]]
    g.eq(sorted(legal), ["authored", "off"],
         "the cue names L1 allows under `exclusive` (`auto` is legal in the "
         "grammar but is not a registry name, so it never appears here)")
    for x in cat["legacy_laser_cues"]:
        if not x["legal_under_exclusive"]:
            g.check("L1" in x["reason"],
                    "%s is greyed without citing L1" % x["name"])

    # `known_names()` returns {} for a registry it cannot import; empty must
    # mean "unknown, do not warn", never "nothing available".
    g.eq(cat["meta"]["registry_probe_empty"], [],
         "a live registry came back empty on this tree")

    g.eq(sorted(cat["tracks"]), sorted(tc.TRACKS), "tracks")
    g.check(not cat["track_actions"]["ceremony"]["enabled"],
            "the `ceremony` track is not disabled — L1 forbids "
            "`ceremony.drop` under `exclusive`")
    for track, spec in cat["track_actions"].items():
        for action, row in spec["actions"].items():
            live = tc.TRACK_ACTIONS[track][action]
            g.checks += 1
            if (tuple(row["required"]) != live["req"]
                    or tuple(row["optional"]) != live["opt"]
                    or row["state"] != live["state"]):
                g.fails.append("%s.%s: the inspector's key set differs from "
                               "tc.TRACK_ACTIONS" % (track, action))


def group_3(g: Group) -> None:
    """Only the RESOLVED live state decides."""
    table = la.bench_table().get("patterns") or {}
    raw_true = sum(1 for e in table.values() if e.get("verified"))
    live_true = sum(1 for n in table if la.resolve_pattern(n)[3])
    g.eq(raw_true, 83, "raw `verified: true` entries in laser_bench.json")
    g.eq(live_true, 84, "entries the LIVE resolve authorises")
    g.check(raw_true != live_true,
            "the raw file and the resolved state agree — this test can no "
            "longer tell whether the catalogue reads the right one")
    cat = C.catalog()
    by = {s["name"]: s for s in cat["shapes"]}
    lift = [n for n in table
            if bool(table[n].get("verified")) != la.resolve_pattern(n)[3]]
    for n in lift:
        g.checks += 1
        if by[n]["verified"] != la.resolve_pattern(n)[3]:
            g.fails.append("%s: the catalogue used the RAW flag (%s) instead "
                           "of the resolved one (%s)"
                           % (n, by[n]["raw_verified"], by[n]["verified"]))
    g.check(lift, "no entry differs between the raw file and the resolved "
                  "state, so precedence is untested here")

    # the precedence chain itself, named in §5.1
    g.check(isinstance(getattr(cfg, "LASER_PATTERN_TAGS", None), dict),
            "config.LASER_PATTERN_TAGS is not a dict — the precedence chain "
            "is broken")


def group_4(g: Group) -> None:
    p = P.fixture_profile()
    # every §2.4.5 name is present
    for key in ("dmx_fps", "director_fps", "frame_s", "min_event_frames",
                "gate_min_frames", "chop_min_ms", "lead_s", "laser",
                "movers", "ceiling", "triangle", "meters", "onsets"):
        g.check(key in p, "the fixture profile is missing %r" % key)
    g.eq(p["dmx_fps"], int(getattr(cfg, "DMX_FPS", 40)), "dmx_fps")
    g.eq(p["director_fps"], int(getattr(cfg, "DIRECTOR_FPS", 100)),
         "director_fps")
    g.eq(p["frame_s"], round(tc.frame_s(), 6), "frame_s")
    g.eq(p["min_event_s"], round(tc.min_event_s(), 6), "min_event_s")
    g.eq(p["gate_min_frames"],
         int(getattr(cfg, "LASER_PATTERN_TAGS", {}).get("gate_min_frames",
                                                        3)),
         "gate_min_frames")
    g.eq(p["gate_min_s"], round(3 * tc.frame_s(), 6), "gate_min_s (75 ms)")

    # the chop floor is a COMPUTATION, not a number: a 1/16 at the BENCH's
    # 90 BPM, floored to whole DMX frames.
    tags = getattr(cfg, "LASER_PATTERN_TAGS", {})
    note = str(tags.get("chop_min_note", "1/16"))
    bench_bpm = float(tags.get("chop_note_bpm", 90.0))
    want = tc._rate_beats(note) * (60.0 / bench_bpm)          # noqa: SLF001
    want = max(tc.frame_s(), int(want / tc.frame_s() + 1e-9) * tc.frame_s())
    g.eq(round(p["chop_min_s"], 6), round(want, 6), "chop_min_s")
    g.eq(p["chop_min_ms"], 150.0, "chop_min_ms (1/16 at 90 BPM = 6 frames)")
    g.check(p["chop_min_ms"] != 1000.0 * tc._rate_beats(note)  # noqa: SLF001
            * 60.0 / bench_bpm,
            "chop_min_ms was NOT floored to whole frames")

    yb = p["laser"]["y_band"]
    g.eq(yb["ch14_min"], int(getattr(cfg, "LASER_Y_MIN", 8)), "LASER_Y_MIN")
    g.eq(yb["ch14_max"], int(getattr(cfg, "LASER_Y_MAX", 32)), "LASER_Y_MAX")
    g.eq(yb["span_bytes"], 24, "the y band is 24 bytes wide")
    g.eq(yb["values"], 25, "the y band is 25 authorable values")
    g.eq(p["laser"]["extent_rule"],
         [list(r) for r in getattr(cfg, "LASER_EXTENT_RULE", ())],
         "extent_rule")
    g.eq(p["laser"]["extent_min_size"],
         float(getattr(cfg, "LASER_EXTENT_MIN_SIZE", 0.08)),
         "extent_min_size")
    g.eq(p["laser"]["x_travel_max_span_per_beat"], float(la.x_travel_cap()),
         "x_travel cap")
    for name in ("y_step", "angle_sweep", "spin"):
        g.check(p["laser"]["ladders"][name] is not None,
                "the %s ladder is missing from the profile" % name)

    # the four surface leads, and the pair that is the whole point of §4.2.10
    g.eq(p["lead_s"]["lasers"], float(la.schedule_lead_s()),
         "the laser SCHEDULE lead (0.075 on the wire)")
    g.eq(p["lead_s"]["lasers_dispatch"], float(tc.surface_lead_s("lasers")),
         "the laser DISPATCH lead (0.052)")
    g.check(p["lead_s"]["lasers"] != p["lead_s"]["lasers_dispatch"],
            "the two laser leads came out equal — one of them is wrong, and "
            "the designer would 'fix' a timing that was already correct")
    for surf in ("movers", "ceiling", "triangle"):
        g.eq(p["lead_s"][surf], float(tc.surface_lead_s(surf)),
             "the %s lead" % surf)

    units = p["laser"]["units"]
    g.eq([u["addr"] for u in units], [450, 470], "the laser addresses")
    g.eq([u["mirror"] for u in units], [False, True],
         "laser_r.mirror — getting this wrong reproduces the gate-7 bug")
    g.eq(p["ceiling"]["leds_per_strip"],
         int(getattr(cfg, "LEDS_PER_STRIP", 200)), "leds_per_strip")
    g.eq(p["ceiling"]["num_strips"], int(getattr(cfg, "NUM_STRIPS", 8)),
         "num_strips")
    g.eq(p["triangle"]["leds"], int(getattr(cfg, "TRIANGLE_LEDS", 1014)),
         "triangle_leds")

    # the forbidden tilt band comes from dmx.fixtures, not from arithmetic
    from dmx import fixtures as fx
    g.check("gap" in p["movers"]["band_grid"]["legend"],
            "the mover band grid has no forbidden region — the room view "
            "would draw a beam the fixture forces dark")
    g.eq(p["movers"]["tilt"], {"min": float(fx.show_band()[0]),
                               "max": float(fx.show_band()[1])},
         "the mover tilt band")

    # the byte strip's pins (§6.3)
    pins = {row["ch"] for row in p["laser"]["channels"]["pins"]}
    for want in ("CH6", "CH9", "CH11", "CH16", "CH4", "CH1"):
        g.check(want in pins, "the byte strip does not mark %s" % want)
    g.eq(p["laser"]["channels"]["on_value"], int(L.ZQ03251Laser.ON_VALUE),
         "CH1's ON value")

    g.check(p["artnet"]["opened_by_lightdesk"] is False,
            "the profile does not state that LIGHTDESK never opens Art-Net")
    lits = P.forbidden_literals()
    g.check(len(lits) > 30, "the R9 literal list is suspiciously short (%d)"
                            % len(lits))
    for want in ("40", "100", "0.025", "150", "220", "1014", "235"):
        g.check(want in lits or want in {str(x) for x in lits},
                "R9: %r is not in the forbidden-literal list" % want)


def group_5(g: Group) -> None:
    p = paths.preview_recipes_path()
    if not p.exists():
        print("        SKIP group 5: %s is not present (the laser "
              "designer's DATA file, §0.4) — the browser draws the dashed "
              "placeholder instead" % paths.rel(p))
        return
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        g.check(False, "%s is unreadable: %s" % (paths.rel(p), e))
        return
    recs = d.get("shapes") or d.get("recipes") or {}
    if isinstance(recs, list):
        recs = {str(r.get("key") or r.get("name") or i): r
                for i, r in enumerate(recs)}
    shapes = C.catalog()["shapes"]
    missing = [s["name"] for s in shapes
               if not (recs.get("%s:%d" % (s["group"], s["sel_byte"]))
                       or recs.get(s["name"]))]
    g.check(not missing, "%d of 85 selects have no preview recipe: %s"
                         % (len(missing), ", ".join(missing[:8])))
    bad_gen = []
    flat_as_class = []
    for k, r in recs.items():
        if not isinstance(r, dict):
            continue
        gen = str(r.get("gen") or r.get("generator") or "")
        if gen and gen not in GENERATORS:
            bad_gen.append("%s -> %s" % (k, gen))
        if str(r.get("flat", "")) in ("tall", "line", "fanlike", "dot"):
            flat_as_class.append(k)
    g.check(not bad_gen, "recipes naming a generator outside the nine: %s"
                         % ", ".join(bad_gen[:6]))
    g.check(not flat_as_class,
            "`flat` is a DRAWING hint and deliberately not the safety class "
            "(§6.2); these use it as one: %s"
            % ", ".join(flat_as_class[:6]))


def main() -> int:
    groups = [Group(1, "the lasers: 85 shapes, two taxonomies, 19 gestures"),
              Group(2, "the bed, and R6's six dead moment names"),
              Group(3, "only the RESOLVED live state decides"),
              Group(4, "the fixture profile is every §2.4.5 constant"),
              Group(5, "dmx/laser_preview.json covers all 85 selects")]
    group_1(groups[0])
    group_2(groups[1])
    group_3(groups[2])
    group_4(groups[3])
    group_5(groups[4])
    ok = True
    for grp in groups:
        ok = grp.report() and ok
    print("RESULT: %s" % ("ALL GREEN" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
