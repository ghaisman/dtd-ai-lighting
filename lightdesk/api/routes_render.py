"""
lightdesk/api/routes_render.py -- the render service, the frame packs, the
room-view rig payload and the sync contract (LIGHTDESK.md 2.3, M2).

Every route here is a thin shell over `lightdesk.engine.render` /
`lightdesk.engine.sync`. No number is computed in this file: the boundary
rule (R3) says every cap, byte, lead and geometry constant arrives from a
Python call into the engine, and these routes are that call's transport.

Routes
    GET  /render/status              service + harness + self-test state
    POST /render/{song}              start a full render, returns a job
    POST /render/{song}/region       incremental re-render of one region
    GET  /render/job/{job_id}        progress
    POST /render/job/{job_id}/cancel supersede a running render
    GET  /render/rig                 the room view's geometry + colour tables
    GET  /render/sync/vectors        the golden vectors framesync.js proves
    GET  /render/sync/budget         the documented latency budget
    GET  /frames/{show_sha}          a binary FramePack (deflate)

The frame route is `application/octet-stream` with `Content-Encoding:
deflate`; the browser decodes it into typed-array views over the response
ArrayBuffer with zero copies (`lightdesk/web/js/framepack.js`).
"""
from __future__ import annotations

import zlib

from fastapi import APIRouter, HTTPException, Query, Request, Response

from ..engine import harness, render as R, sync as S

router = APIRouter()

#: song key -> (show, cached). Loading a show costs ~1 s and the analyzer
#: cache ~30 ms; neither changes while the process lives unless the file is
#: edited, and an edit arrives as a whole show object from the model layer.
_LOADED: dict = {}


def _need_harness() -> None:
    if not harness.available():
        raise HTTPException(
            status_code=503,
            detail={"error": "wire harness unavailable",
                    "reason": harness.why(),
                    "restore_cmd": harness.RESTORE_CMD,
                    "note": "the desk runs without it; the room view and the "
                            "WIRE rows are the only things off"})


def _load(song: str):
    """The show object + its cached analyzer sweep, by name."""
    key = str(song)
    if key in _LOADED:
        return _LOADED[key]
    _need_harness()
    try:
        show = harness.load_show(key)
        cached = harness.load_cached(show)
    except SystemExit as exc:                    # the harness's own refusal
        raise HTTPException(status_code=404, detail=str(exc))
    _LOADED[key] = (show, cached)
    return show, cached


@router.get("/render/status")
def render_status() -> dict:
    return R.SERVICE.status()


@router.post("/render/{song}")
def render_full(song: str,
                led: bool = Query(True, description="render LED pixels too"),
                checkpoint_s: float = Query(R.REGION_S),
                dur_s: float = Query(0.0),
                self_test: bool = Query(True)) -> dict:
    show, cached = _load(song)
    jid = R.SERVICE.submit_full(show, cached, want_led=led,
                                checkpoint_s=checkpoint_s,
                                dur_s=(dur_s or None), self_test=self_test)
    return {"job": jid, "show_sha": R.show_sha_of(show), "song": show.song,
            "duration_s": float(show.duration_s or cached.duration_s)}


@router.post("/render/{song}/region")
async def render_region(song: str, request: Request,
                        t0: float = Query(...), t1: float = Query(...),
                        base_sha: str = Query(...),
                        led: bool = Query(True)) -> dict:
    """Re-render [t0, t1) after an edit.

    The edited show arrives as the CALLER's object, not as a file: the model
    layer owns the document and this route only renders what it is handed.
    When no body is posted the currently loaded show is used, which is the
    "re-render this span, nothing changed" case.
    """
    show, cached = _load(song)
    jid = R.SERVICE.submit_region(show, cached, t0=t0, t1=t1,
                                  base_sha=base_sha, want_led=led)
    return {"job": jid, "show_sha": R.show_sha_of(show)}


@router.get("/render/job/{job_id}")
def render_job(job_id: str) -> dict:
    j = R.SERVICE.job(job_id)
    if j is None:
        raise HTTPException(status_code=404, detail="no such job")
    return j


@router.post("/render/job/{job_id}/cancel")
def render_cancel(job_id: str) -> dict:
    return {"cancelled": R.SERVICE.cancel(job_id)}


@router.get("/render/sync/vectors")
def sync_vectors() -> dict:
    return S.golden_vectors()


@router.get("/render/sync/budget")
def sync_budget() -> dict:
    return S.latency_budget()


@router.get("/render/rig")
def rig() -> dict:
    """Everything the room view draws, derived at runtime. Never a literal
    in JS (R9)."""
    return rig_payload()


@router.get("/frames/{show_sha}")
def frames(show_sha: str,
           i0: int = Query(0), n: int = Query(0),
           t0: float = Query(-1.0), t1: float = Query(-1.0),
           layers: str = Query(""),
           deflate: bool = Query(True)) -> Response:
    fr = R.SERVICE.frames(show_sha)
    if fr is None:
        raise HTTPException(status_code=404,
                            detail="no render for %s" % show_sha)
    if t0 >= 0.0 and t1 >= 0.0:
        a, b = fr.region_bounds(t0, t1)
    else:
        a = max(0, int(i0))
        b = min(fr.n, a + int(n)) if n else min(fr.n,
                                                a + int(R.REGION_S * fr.hz))
    want = tuple(x for x in layers.split(",") if x) or None
    blob = fr.pack(a, b, layers=want).to_bytes()
    headers = {"X-Lightdesk-Show-Sha": fr.show_sha,
               "X-Lightdesk-Frames": str(b - a),
               "X-Lightdesk-I0": str(a),
               "Cache-Control": "no-store"}
    if deflate:
        blob = zlib.compress(blob, 6)
        headers["Content-Encoding"] = "deflate"
    return Response(content=blob, media_type="application/octet-stream",
                    headers=headers)


# ── the rig payload ───────────────────────────────────────────────────
#
# Split out of the route so `tests/test_lightdesk_render.py` can assert it
# without a socket (house doctrine: no sockets in tests).


def rig_payload() -> dict:
    """The room view's whole world, from config + dmx.fixtures + the bench.

    Two things in here are UNVERIFIED ON THE RIG and say so, because the
    room view is required to show which end it believes is the booth and
    make it a one-click flip (LIGHTDESK 4.2.12, R6 risk 1):
    `ceiling.booth_at_strip0` and `ceiling.row_flip`.
    """
    import config as cfg
    from dmx import fixtures as fx

    heads = []
    booth_i = mid_i = 0
    for name, universe, addr, zone, profile in getattr(
            cfg, "DMX_MOVING_HEADS", ()):
        mid = str(profile).startswith("mid")
        if mid:
            idx, mid_i = mid_i, mid_i + 1
        else:
            idx, booth_i = booth_i, booth_i + 1
        heads.append({"name": name, "universe": universe, "addr": addr,
                      "zone": zone, "profile": profile, "mid": mid,
                      "line_index": idx})
    n_booth, n_mid = booth_i, mid_i

    lasers = []
    for name, universe, addr, mirror in getattr(cfg, "DMX_LASERS", ()):
        lasers.append({"name": name, "universe": universe, "addr": addr,
                       "mirror": bool(mirror)})

    show_lo, show_hi = fx.show_band()
    zone = fx.apron_zone()
    apron = None
    if zone is not None:
        apron = {"pan_lo": zone[0], "pan_hi": zone[1],
                 "tilt_lo": zone[2], "tilt_hi": zone[3],
                 "available": bool(fx.apron_available())}

    from dmx.laser import GROUP_BANDS, ZQ03251Laser
    bench = _bench()

    # The three byte BOUNDS the room view needs to map a channel back to a
    # room coordinate. Derived by ASKING A FIXTURE rather than by typing a
    # number: a probe laser is driven to each extreme through the shipped
    # setters and the resulting byte is read back, so a fixture change moves
    # these with it and no literal ever enters the front end (R3, R9).
    probe = ZQ03251Laser(name="_profile", universe=0, addr=1)
    probe.pos(1.0, 0.5)
    pos_x_max = int(probe.ch[ZQ03251Laser.POS_X])
    probe.yflip(1.0)
    yflip_max = int(probe.ch[ZQ03251Laser.YFLIP])
    probe.rotate_angle(1.0)
    rotate_angle_max = int(probe.ch[ZQ03251Laser.ROTATE])
    # The spin band's floor: the smallest speed that is still a spin. `v <= 0`
    # parks the angle at 0, so the probe asks for the smallest positive one.
    probe.rotate_speed(1e-6)
    rotate_spin_min = int(probe.ch[ZQ03251Laser.ROTATE])
    probe.rotate_speed(1.0)
    rotate_spin_max = int(probe.ch[ZQ03251Laser.ROTATE])

    return {
        "heads": heads,
        "n_booth": n_booth, "n_mid": n_mid,
        "lasers": lasers,
        "mover": {
            "booth": {"pan_min": float(cfg.MH_PAN_MIN),
                      "pan_max": float(cfg.MH_PAN_MAX),
                      "tilt_min": float(cfg.MH_TILT_MIN),
                      "tilt_max": float(cfg.MH_TILT_MAX),
                      "pan_range_deg": float(getattr(cfg, "MH_PAN_RANGE_DEG",
                                                     540.0)),
                      "tilt_range_deg": float(getattr(cfg,
                                                      "MH_TILT_RANGE_DEG",
                                                      180.0)),
                      "pan_invert": bool(getattr(cfg, "MH_PAN_INVERT",
                                                 False)),
                      "tilt_invert": bool(getattr(cfg, "MH_TILT_INVERT",
                                                  False)),
                      "colors": dict(cfg.MH_COLORS),
                      "gobos": dict(getattr(cfg, "MH_GOBOS", {})),
                      "bits": 16},
            "mid": {"pan_min": float(cfg.MID_PAN_MIN),
                    "pan_max": float(cfg.MID_PAN_MAX),
                    "tilt_min": float(cfg.MID_TILT_MIN),
                    "tilt_max": float(cfg.MID_TILT_MAX),
                    "pan_range_deg": float(getattr(cfg, "MID_PAN_RANGE_DEG",
                                                   540.0)),
                    "tilt_range_deg": float(getattr(cfg, "MID_TILT_RANGE_DEG",
                                                    180.0)),
                    "pan_invert": bool(getattr(cfg, "MID_PAN_INVERT", False)),
                    "tilt_invert": bool(getattr(cfg, "MID_TILT_INVERT",
                                                False)),
                    "colors": dict(getattr(cfg, "MID_COLORS", {})),
                    "colors_calibrated": False,
                    "gobos": dict(getattr(cfg, "MID_GOBOS", {})),
                    "bits": 8},
            "bands": {
                "show": [float(show_lo), float(show_hi)],
                "apron": apron,
                "recorded_show": list(fx.RECORDED_SHOW_TILT),
                "recorded_apron_tilt": list(fx.RECORDED_APRON_TILT),
                "recorded_apron_pan": list(fx.RECORDED_APRON_PAN),
                "note": "tilt strictly between the SHOW band and the APRON "
                        "is the crowd's faces. `MovingHead.finalize` forces "
                        "any frame whose OUTPUT tilt lands there dark; the "
                        "room view hatches it so a designer sees WHY a beam "
                        "vanished instead of guessing.",
            },
        },
        "ceiling": {
            "num_strips": int(cfg.NUM_STRIPS),
            "leds_per_strip": int(cfg.LEDS_PER_STRIP),
            "bins": R.CEILING_BINS,
            "reducer": R.PACK_REDUCER,
            "booth_at_strip0": bool(getattr(cfg, "CEILING_DEPTH", {})
                                    .get("booth_at_strip0", True)),
            "row_flip": list(getattr(cfg, "CEILING_DEPTH", {})
                             .get("row_flip", [False] * int(cfg.NUM_STRIPS))),
            "depth_verified": False,
            "note": "booth_at_strip0 and row_flip are UNVERIFIED ON THE RIG. "
                    "The view says which end it believes is the booth and "
                    "makes it a one-click flip.",
        },
        "triangle": {"leds": int(cfg.TRIANGLE_LEDS), "bins": R.TRIANGLE_BINS,
                     "reducer": R.PACK_REDUCER},
        "laser": {
            "channels": int(getattr(cfg, "LASER_CHANNELS", 16)),
            "ch": {"switch": ZQ03251Laser.SWITCH, "color": ZQ03251Laser.COLOR,
                   "flow": ZQ03251Laser.FLOW, "group": ZQ03251Laser.GROUP,
                   "pattern": ZQ03251Laser.PATTERN, "dyn": ZQ03251Laser.DYN,
                   "dyn_speed": ZQ03251Laser.DYN_SPEED,
                   "size": ZQ03251Laser.SIZE, "scale": ZQ03251Laser.SCALE,
                   "rotate": ZQ03251Laser.ROTATE, "xflip": ZQ03251Laser.XFLIP,
                   "yflip": ZQ03251Laser.YFLIP, "pos_x": ZQ03251Laser.POS_X,
                   "pos_y": ZQ03251Laser.POS_Y, "wave": ZQ03251Laser.WAVE,
                   "draw": ZQ03251Laser.DRAW},
            "on_value": int(ZQ03251Laser.ON_VALUE),
            "y_min": int(cfg.LASER_Y_MIN), "y_max": int(cfg.LASER_Y_MAX),
            "y_invert": bool(getattr(cfg, "LASER_Y_INVERT", False)),
            "group_bands": {k: list(v) for k, v in GROUP_BANDS.items()},
            "pos_x_max": pos_x_max,
            "yflip_max": yflip_max,
            "rotate_angle_max": rotate_angle_max,
            "rotate_spin_min": rotate_spin_min,
            "rotate_spin_max": rotate_spin_max,
            "colors": bench.get("colors", {}),
            "patterns": bench.get("patterns", {}),
            "note": "CH1 is BINARY (0 or %d). The preview never fakes "
                    "opacity from it: there is no laser dimmer, and faking "
                    "one would lie about exactly what L3 exists to teach."
                    % int(ZQ03251Laser.ON_VALUE),
        },
        "pack": {"ceiling_bins": R.CEILING_BINS,
                 "triangle_bins": R.TRIANGLE_BINS,
                 "region_s": R.REGION_S,
                 "dmx_layers": list(R.DMX_LAYERS),
                 "led_layers": list(R.LED_LAYERS),
                 "flag_bits": {"armed": R.FLAG_ARMED,
                               "blackout": R.FLAG_BLACKOUT,
                               "stale": R.FLAG_STALE},
                 "band_ids": {"show": R.BAND_SHOW, "apron": R.BAND_APRON,
                              "gap": R.BAND_GAP}},
        "shapes": _shape_rows(bench),
        "clock": {"dmx_fps": S.dmx_hz(),
                  "director_fps": float(getattr(cfg, "DIRECTOR_FPS", 100)),
                  "leads": S.leads()},
    }


def _bench() -> dict:
    """`dmx/laser_bench.json`, the 85 bench-verified shapes. Read, never
    interpreted: the app must not decide what a shape looks like."""
    import json
    try:
        from ..paths import bench_path
        p = str(bench_path())
    except Exception:                            # pragma: no cover
        import os
        p = os.path.join(harness.ROOT, "dmx", "laser_bench.json")
    try:
        with open(p, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except OSError:                              # pragma: no cover
        return {}


def _shape_rows(bench: dict) -> dict:
    """`(group:sel) -> the row `shapes.js` draws`, joined from the two DATA
    files and interpreted by neither.

    `dmx/laser_bench.json` owns the IDENTITY (group, sel_byte), the SAFETY
    class and the desc + its source; `dmx/laser_preview.json` owns the
    GLYPH recipe. Where the preview file's `flat` hint disagrees with the
    bench's `extent_class`, THE BENCH TABLE WINS and the disagreement is
    reported rather than resolved -- it is a bench to-do surfaced, not a bug
    papered over.

    A select the preview file does not carry gets a row with no recipe, and
    the room view draws the dashed placeholder at the correct extent. Never
    a guessed shape.
    """
    import json
    out = {}
    prev = {}
    try:
        from ..paths import preview_recipes_path
        p = str(preview_recipes_path())
    except Exception:                            # pragma: no cover
        import os
        p = os.path.join(harness.ROOT, "dmx", "laser_preview.json")
    try:
        with open(p, "r", encoding="utf-8") as fh:
            prev = (json.load(fh) or {}).get("shapes", {}) or {}
    except OSError:
        prev = {}
    for name, row in (bench.get("patterns") or {}).items():
        rec = prev.get(name) or {}
        src = str(row.get("desc_source", "") or "")
        out["%s:%s" % (row.get("group"), row.get("sel_byte"))] = {
            "name": name,
            "group": row.get("group"),
            "sel": row.get("sel_byte"),
            "extent_class": row.get("extent_class"),
            "verified": bool(row.get("verified")),
            "desc": row.get("desc", ""),
            "desc_source": src,
            "desc_user": src.startswith("user"),
            "photo": False,
            "recipe": rec.get("recipe"),
            "family": rec.get("family", ""),
            "flat": bool(rec.get("flat", False)),
            "flat_disagrees": bool(
                rec and (bool(rec.get("flat", False))
                         != (row.get("extent_class") in ("line", "dot",
                                                         "fanlike")))),
        }
    return out
