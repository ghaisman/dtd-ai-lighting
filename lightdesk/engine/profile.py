"""
lightdesk/engine/profile.py — THE FIXTURE PROFILE (LIGHTDESK.md §2.4.5, R9).

    GET /api/profile/fixture

One JSON object carrying EVERY constant the UI draws, derived at runtime
from `config.py`, `dmx/laser_bench.json` and `dmx/fixtures.py`.

> **R9.** No numeric constant from that list may appear as a literal in
> `lightdesk/web/js/**`. `scripts/check_lightdesk.py` enforces it.

That rule is why this file exists at all. The 150 ms chop floor is not a
number, it is a COMPUTATION — `chop_min_note` (a 1/16) at `chop_note_bpm`
(the bench session's 90, not the song's tempo), floored to whole DMX frames.
Typing `150` into the front end would be right today and wrong the first
time a bench re-measures the switch, and it would be wrong SILENTLY. So the
front end asks, and this module answers with the same arithmetic
`show.timecode._l13_chops` uses.

It is also the ILDA seam (§6.9 #1): everything the UI draws about the
fixture arrives from here, so a different projector is a different profile
and not a different front end.
"""
from __future__ import annotations

from lightdesk.engine import session

session.setup()

import config as cfg                                          # noqa: E402
import show.timecode as tc                                    # noqa: E402
from dmx import laser as L                                    # noqa: E402
from dmx import laser_authored as la                          # noqa: E402


def _tags() -> dict:
    t = getattr(cfg, "LASER_PATTERN_TAGS", None)
    return t if isinstance(t, dict) else {}


def chop_min_s() -> float:
    """The bench's chop floor, computed exactly as `_l13_chops` computes it.

    The note is an ABSOLUTE time: the bench verified the mid-scan CH4/CH5
    switch at a 16th OF THE BENCH SESSION's tempo (90 BPM), not a 16th of
    whatever song is loaded — pricing it in the show's beats let a 150 BPM
    show chop at 100 ms. Rounded DOWN to whole DMX frames so an authored
    instant never quantises to a shorter hold on the wire: 1/16 at 90 BPM =
    166.7 ms -> 6 frames = 150 ms.
    """
    tags = _tags()
    note = str(tags.get("chop_min_note", "1/16") or "1/16")
    try:
        bench_bpm = float(tags.get("chop_note_bpm", 90.0) or 90.0)
    except (TypeError, ValueError):                        # pragma: no cover
        bench_bpm = 90.0
    hold = tc._rate_beats(note) * (60.0 / max(1e-6, bench_bpm))  # noqa: SLF001
    fr = tc.frame_s()
    return max(fr, int(hold / fr + 1e-9) * fr)


def _y_band() -> dict:
    lo, hi = L._y_band(False)                              # noqa: SLF001
    invert = bool(getattr(cfg, "LASER_Y_INVERT", False))
    return {"ch14_min": int(lo), "ch14_max": int(hi),
            "invert": invert,
            "span_bytes": int(hi - lo),
            "values": int(hi - lo + 1),
            "note": "the authorable strip is %d bytes wide — %d values out "
                    "of 128, all in the bottom quarter of CH14. Seeing that "
                    "is what stops a designer authoring an invisible "
                    "flyover." % (hi - lo, hi - lo + 1)}


def _lasers() -> list:
    """The patch, from the live fixture objects — addresses, universe and
    the MIRROR flag whose room mapping cost gate 7."""
    out = []
    for u in L.load_lasers():
        out.append({"name": u.name, "universe": int(u.universe),
                    "addr": int(u.addr), "mirror": bool(u.mirror),
                    "channels": len(u.ch),
                    "side": "R" if u.mirror else "L"})
    return out


def _channels() -> dict:
    """The 16 CH indices by name, plus the pinned and banned channels the
    byte strip marks (§6.3). Read off `ZQ03251Laser`'s own constants."""
    Z = L.ZQ03251Laser
    names = {}
    for attr in ("SWITCH", "COLOR", "FLOW", "GROUP", "PATTERN", "DYN",
                 "DYN_SPEED", "SIZE", "SCALE", "ROTATE", "XFLIP", "YFLIP",
                 "POS_X", "POS_Y", "WAVE", "DRAW"):
        names["CH%d" % (int(getattr(Z, attr)) + 1)] = attr.lower()
    return {"names": names,
            "on_value": int(Z.ON_VALUE),
            "speed_channels": ["CH%d" % (i + 1) for i in Z.SPEED_CHANNELS],
            "group_bands": {k: list(v) for k, v in L.GROUP_BANDS.items()},
            "pins": [
                {"ch": "CH6", "rule": "<= 1", "why": "dynamic effects off"},
                {"ch": "CH9", "rule": "= 0", "why": "scale/zoom pinned"},
                {"ch": "CH11", "rule": "= 0", "why": "x-flip pinned "
                                                     "(position mode only)"},
                {"ch": "CH16", "rule": "= 0", "why": "manual DRAW band is "
                                                     "bench-refused"},
                {"ch": "CH4", "rule": "< 192", "why": "the anim clipart "
                                                      "groups are "
                                                      "contract-banned"},
                {"ch": "CH1", "rule": "in {0, %d}" % int(Z.ON_VALUE),
                 "why": "emission is BINARY — there is no laser dimmer"}]}


def _movers() -> dict:
    """Pan/tilt bands and THE FORBIDDEN TILT BAND, from `dmx.fixtures` —
    the one predicate the eval, the tests and finalize() all read, so
    nobody re-derives the geometry."""
    from dmx import fixtures as fx
    band = fx.show_band()
    zone = fx.apron_zone() if fx.apron_available() else None
    out = {"pan": {"min": float(getattr(cfg, "MH_PAN_MIN", 0.0)),
                   "max": float(getattr(cfg, "MH_PAN_MAX", 1.0))},
           "tilt": {"min": float(band[0]), "max": float(band[1])},
           "mid_tilt": {"min": float(getattr(cfg, "MID_TILT_MIN", 0.0)),
                        "max": float(getattr(cfg, "MID_TILT_MAX", 1.0))},
           "apron_available": bool(fx.apron_available()),
           "apron_zone": (list(zone) if zone else None),
           "apron_zone_key": ["pan_lo", "pan_hi", "tilt_lo", "tilt_hi"],
           "transit_s": float(fx.transit_s()),
           "colors": dict(getattr(cfg, "MH_COLORS", {}) or {}),
           "profiles": sorted(getattr(fx, "PROFILES", {}) or {}),
           "forbidden_note": "the gap between the show band and the apron "
                             "zone: the fixture forces those frames dark, "
                             "and a designer should see why their beam "
                             "vanished"}
    # A coarse sample of the derived forbidden region so the room view can
    # hatch it without re-deriving the geometry (§4.2.12). The PREDICATE
    # stays `fx.tilt_band()`; this is only the picture.
    grid = []
    for i in range(21):
        pan = i / 20.0
        row = []
        for j in range(21):
            tilt = j / 20.0
            row.append(fx.tilt_band(pan, tilt))
        grid.append(row)
    out["band_grid"] = {"pan_steps": 21, "tilt_steps": 21, "grid": grid,
                        "legend": sorted({v for r in grid for v in r})}
    return out


def fixture_profile() -> dict:
    fr = tc.frame_s()
    tags = _tags()
    chop = chop_min_s()
    gate_min_frames = int(tags.get("gate_min_frames", 3) or 3)
    min_ev_frames = int(getattr(cfg, "TIMECODE_MIN_EVENT_FRAMES", 2))
    return {
        # ── time ──────────────────────────────────────────────────────
        "dmx_fps": int(getattr(cfg, "DMX_FPS", 40)),
        "director_fps": int(getattr(cfg, "DIRECTOR_FPS", 100)),
        "frame_s": round(fr, 6),
        "frame_ms": round(fr * 1000.0, 3),
        "min_event_frames": min_ev_frames,
        "min_event_s": round(tc.min_event_s(), 6),
        "gate_min_frames": gate_min_frames,
        "gate_min_s": round(gate_min_frames * fr, 6),
        "chop_min_s": round(chop, 6),
        "chop_min_ms": round(chop * 1000.0, 3),
        "chop_min_note": str(tags.get("chop_min_note", "1/16")),
        "chop_note_bpm": float(tags.get("chop_note_bpm", 90.0) or 90.0),
        "nudge_s": round(fr, 6),          # §4.3.1: a nudge is ONE DMX frame
        "impact_window_s": float(getattr(cfg, "TIMECODE_IMPACT_WINDOW_S",
                                         0.030)),
        "impact_order_s": float(getattr(cfg, "TIMECODE_IMPACT_ORDER_S",
                                        0.025)),
        # ── the per-surface lead (§4.2.10) ────────────────────────────
        # Applied per surface, IN THE VIEW, in exactly one line, and
        # nowhere else. `lasers` is the pair the design warns about: the
        # SCHEDULE lead (what the 40 Hz DMX thread evaluates the schedule
        # at) and the DISPATCH lead (what the player subtracts) are two
        # different numbers for two different paths.
        "lead_s": {
            "lasers": float(la.schedule_lead_s()),
            "lasers_dispatch": float(tc.surface_lead_s("lasers")),
            "movers": float(tc.surface_lead_s("movers")),
            "ceiling": float(tc.surface_lead_s("ceiling")),
            "triangle": float(tc.surface_lead_s("triangle"))},
        "lead_note": "the light SEEN at song time t comes from the wire "
                     "frame emitted at t - lead. Apply it per surface, in "
                     "the view, once. AUTHORING.md §8.6 forbids "
                     "compensating in the file and there is no control to "
                     "do so.",
        # ── the laser (§6.3) ──────────────────────────────────────────
        "laser": {
            "y_band": _y_band(),
            "extent_rule": [list(r) for r in
                            (getattr(cfg, "LASER_EXTENT_RULE", ()) or ())],
            "extent_min_size": float(getattr(cfg, "LASER_EXTENT_MIN_SIZE",
                                             0.08)),
            "extent_tol": float(getattr(cfg, "TIMECODE_LAW_EXTENT_TOL",
                                        0.05)),
            "strobe_max_hz": float(getattr(cfg, "LASER_STROBE_MAX_HZ", 8.0)),
            "edge_max_hz": float(getattr(cfg, "LASER_EDGE_MAX_HZ", 10.0)),
            "ch1_edges_per_s": int(getattr(cfg, "TIMECODE_CH1_EDGES_PER_S",
                                           16)),
            "gate_bursts_per_bar": int(getattr(
                cfg, "TIMECODE_GATE_BURSTS_PER_BAR", 2)),
            "gate_burst_max_s": float(getattr(cfg,
                                              "TIMECODE_GATE_BURST_MAX_S",
                                              0.5)),
            "x_travel_max_span_per_beat": float(la.x_travel_cap()),
            "max_speed_val": int(getattr(cfg, "LASER_MAX_SPEED_VAL", 220)),
            "spin_pair_max": float(L.spin_pair_max()),
            "xflip_band": list(L._xflip_band(False)),      # noqa: SLF001
            "ladders": {
                "y_step": tags.get("y_step_ladder"),
                "angle_sweep": tags.get("angle_sweep_ladder"),
                "spin": tags.get("spin_ladder"),
                "x_sweep": tags.get("x_sweep_ladder")},
            "corridors": {
                # §6.5's drawn corridors: usable .. smooth, per lane.
                "y": {"usable_min": tags.get(
                          "y_step_min_bytes_per_frame_usable"),
                      "smooth_min": tags.get(
                          "y_step_min_bytes_per_frame_smooth"),
                      "smooth_max": tags.get(
                          "y_step_max_bytes_per_frame_smooth"),
                      "units": "bytes per frame over the CH14 band"},
                "angle": {"usable_min": tags.get(
                              "angle_sweep_min_rate_usable"),
                          "usable_max": tags.get(
                              "angle_sweep_max_rate_usable"),
                          "smooth_min": tags.get(
                              "angle_sweep_min_rate_smooth"),
                          "smooth_max": tags.get(
                              "angle_sweep_max_rate_smooth"),
                          "units": str(tags.get("angle_sweep_rate_units",
                                                ""))},
                "x": {"max_span_per_beat": float(la.x_travel_cap()),
                      "units": "room span per beat"},
                "spin": {"usable_min": tags.get("spin_min_speed_usable"),
                         "smooth_min": tags.get("spin_min_speed_smooth")},
                "size": {"note": "no rate limit — CH8 is the one truly "
                                 "continuous channel, and the workhorse"}},
            "channels": _channels(),
            "units": _lasers(),
            "ladder_measured": str(tags.get("ladder_measured", "")),
            "y_band_recal_date": str(tags.get("y_band_recal_date", "")),
            "brightness_note": "CH1 is binary 0/%d. No opacity ramps, no "
                               "dimmer, ever — faking one would lie about "
                               "exactly what L3 exists to teach."
                               % int(L.ZQ03251Laser.ON_VALUE)},
        # ── the bed ───────────────────────────────────────────────────
        "movers": _movers(),
        "ceiling": {
            "leds_per_strip": int(getattr(cfg, "LEDS_PER_STRIP", 200)),
            "num_strips": int(getattr(cfg, "NUM_STRIPS", 8)),
            "depth": dict(getattr(cfg, "CEILING_DEPTH", {}) or {}),
            "depth_unverified": "CEILING_DEPTH.booth_at_strip0 and row_flip "
                                "are UNVERIFIED on the rig — the room view "
                                "says which end it believes is the booth "
                                "and makes it a one-click flip"},
        "triangle": {"leds": int(getattr(cfg, "TRIANGLE_LEDS", 1014))},
        # ── the meters (§4.5.4) ───────────────────────────────────────
        "meters": {
            "bed_eps": float(getattr(cfg, "TIMECODE_BED_EPS", 0.005)),
            "bed_level_default": float(getattr(
                cfg, "TIMECODE_BED_LEVEL_DEFAULT", 0.25)),
            "strobe_exempt_max_s": float(getattr(
                cfg, "TIMECODE_STROBE_EXEMPT_MAX_S", 0.60)),
            "strobe_budget_max_s": float(getattr(
                cfg, "TIMECODE_STROBE_BUDGET_MAX", 45.0)),
            "contrast_floor": float(getattr(cfg, "TIMECODE_CONTRAST_FLOOR",
                                            1.5)),
            "contrast_target": float(getattr(cfg, "TIMECODE_CONTRAST_TARGET",
                                             2.5)),
            "escalation": float(getattr(cfg, "TIMECODE_LAW_ESCALATION",
                                        1.15)),
            "onset_answer_floor": float(getattr(
                cfg, "TIMECODE_LAW_ONSET_ANSWER", 0.90)),
            "dark_cap": float(getattr(cfg, "TIMECODE_LAW_DARK_CAP", 0.15)),
            "statement_bars": float(getattr(
                cfg, "TIMECODE_LAW_STATEMENT_BARS", 16.0)),
            "statement_drop_bars": float(getattr(
                cfg, "TIMECODE_LAW_STATEMENT_DROP_BARS", 8.0)),
            "laser_share": float(getattr(cfg, "TIMECODE_LAW_LASER_SHARE",
                                         0.60)),
            "keeper_tol_s": float(getattr(cfg, "TIMECODE_KEEPER_TOL_S",
                                          0.010))},
        # ── the annex / snap (§4.3.3) ─────────────────────────────────
        "onsets": {
            "lanes": list(getattr(cfg, "TIMECODE_LANES", ())),
            "default_quantize": int(getattr(cfg, "TIMECODE_LANE_QUANTIZE",
                                            32)),
            # §7.3: lane colours and waveform colours are the SAME colours,
            # so a designer sees the low-band spike and the kick tick in one
            # glance. These are the house palette's own names.
            "colors": {"kick": "--amber", "snare": "--phosphor",
                       "wub": "--red", "vocal": "--cyan",
                       "lead": "--phosphor-bright",
                       "wub_lfo": "--red"},
            "snap_targets": ["ONSET:kick", "ONSET:snare", "ONSET:wub",
                             "ONSET:vocal", "ONSET:lead",
                             "1/32", "1/24", "1/16", "1/12", "1/8",
                             "beat", "bar", "OFF"],
            "snap_default": "ONSET:kick",
            "snap_strength": ["strong", "near", "off"]},
        "preview_tol_s": float(getattr(cfg, "TIMECODE_PREVIEW_TOL_S", 0.2)),
        "artnet": {"opened_by_lightdesk": False,
                   "why": "LIGHTDESK never opens an Art-Net socket "
                          "(§0.2 / R7). soundserver.py owns universe 0; two "
                          "senders on an unacknowledged UDP universe is a "
                          "beam-safety failure with no arbitration layer to "
                          "lose gracefully."},
    }


# The literals `scripts/check_lightdesk.py` greps the front end for (R9).
# Generated from the profile itself, so the check can never drift from the
# thing it is checking.
def forbidden_literals() -> list:
    p = fixture_profile()
    out = set()

    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k in ("note", "why", "units", "legend", "lead_note",
                         "forbidden_note", "depth_unverified",
                         "brightness_note", "band_grid"):
                    continue
                walk(x)
        elif isinstance(v, (list, tuple)):
            for x in v:
                walk(x)
        elif isinstance(v, bool):
            return
        elif isinstance(v, (int, float)):
            f = float(v)
            if abs(f) >= 2.0 or (0.0 < abs(f) < 1.0):
                out.add(repr(round(f, 6)) if isinstance(v, float)
                        else repr(int(v)))
                # A float that is integral is written BOTH ways in JS —
                # `150` and `150.0` are the same literal to a reader and
                # two different strings to a grep, so the check must
                # forbid both spellings of it.
                if f == int(f):
                    out.add(repr(int(f)))
                elif isinstance(v, int):
                    out.add(repr(float(v)))
    walk(p)
    return sorted(out)
