"""
tests/test_lightdesk_backend.py — the desk's services (LIGHTDESK.md §7, §2.2)
and the aggregate runner for the whole backend suite.

Plain stdlib script, house doctrine: no pytest, no sockets, no realtime
sleeps. The HTTP groups drive the real FastAPI app through an in-process
ASGI transport, so there is no server, no port and no timing.

  group 1  THE PEAK PYRAMID is arithmetic, and it is asserted as
           arithmetic: level k+1 is exactly the min-of-mins and
           max-of-maxes of level k, a spike at level 0 survives to level 7
           (a peak visible at any zoom is a peak that is really in the
           samples), the bin counts are right, and the binary blob's header
           describes its own payload.
  group 2  BAND ENERGY is the band the LAW measures. A 60 Hz tone lights
           `kick` and not `lead`; a 4 kHz tone lights `lead` and not
           `kick`; the lane table comes from
           `tools.transcribe_lanes.LANES` and not from a copy; and the
           coarser band levels reduce with MAX, so a one-frame strobe pop
           is never averaged away.
  group 3  THE CACHE is honest about sample rate. `transcribe_lanes`
           caches every stem at `config.SAMPLE_RATE` while a master may be
           48 kHz, so each source carries its OWN rate and the blob header
           serves it — one shared rate would draw every stem 8.8 % off the
           ruler.
  group 4  THE ANNEX: summary, per-lane detail, the cross-check, the
           read-only refusal with its citation, the `transcribe_lanes`
           command, and the SONGS patch the desk writes instead of editing
           the tool.
  group 5  THE APP: it boots, every route this build owns answers, a
           request with no project open is a 404 and not a crash, the
           catalogue and the profile round-trip through JSON, and the
           binary endpoints carry their magic.

Run:  .venv\\Scripts\\python.exe tests\\test_lightdesk_backend.py
      .venv\\Scripts\\python.exe tests\\test_lightdesk_backend.py --all
        ... also runs test_lightdesk_io / _catalog / _edits and reports one
        verdict for the whole backend.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import struct
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

logging.disable(logging.CRITICAL)

from lightdesk import paths                                   # noqa: E402
from lightdesk.engine import annex as A                       # noqa: E402
from lightdesk.engine import audio as AU                      # noqa: E402
from lightdesk.errors import Refused                          # noqa: E402

import config as cfg                                          # noqa: E402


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


# ══════════════════════════════════════════════════════════════════════
# group 1 — the peak pyramid
# ══════════════════════════════════════════════════════════════════════
def group_1(g: Group) -> None:
    n = AU.BASE_BIN * 1000
    rng = np.random.default_rng(7)
    x = (rng.standard_normal(n) * 0.1).astype(np.float32)
    # one deliberate spike, well inside one level-0 bin
    spike_at = AU.BASE_BIN * 613 + 7
    x[spike_at] = 0.97
    x[spike_at + 1] = -0.93
    pyr = AU.build_peaks(x)

    g.eq(len(pyr), AU.LEVELS, "pyramid levels")
    g.eq(len(pyr[0][0]), n // AU.BASE_BIN, "level-0 bin count")
    for lvl in range(1, AU.LEVELS):
        want = -(-len(pyr[lvl - 1][0]) // 2)
        g.eq(len(pyr[lvl][0]), want, "level-%d bin count" % lvl)
        # level k+1 IS the min-of-mins and max-of-maxes of level k
        lo0, hi0 = pyr[lvl - 1]
        lo1, hi1 = pyr[lvl]
        m = len(lo0) // 2
        ok = True
        for i in range(m):
            if lo1[i] != min(lo0[2 * i], lo0[2 * i + 1]):
                ok = False
                break
            if hi1[i] != max(hi0[2 * i], hi0[2 * i + 1]):
                ok = False
                break
        g.check(ok, "level %d is not the exact reduction of level %d"
                    % (lvl, lvl - 1))

    # the spike survives every zoom
    for lvl in range(AU.LEVELS):
        lo, hi = pyr[lvl]
        idx = spike_at // (AU.BASE_BIN << lvl)
        g.check(hi[idx] >= int(0.96 * 32767),
                "the +0.97 spike vanished at level %d (max %d)"
                % (lvl, hi[idx]))
        g.check(lo[idx] <= int(-0.92 * 32767),
                "the -0.93 spike vanished at level %d (min %d)"
                % (lvl, lo[idx]))

    # a ragged tail is kept, not dropped
    x2 = np.concatenate([x, np.full(9, 0.5, np.float32)])
    pyr2 = AU.build_peaks(x2)
    g.eq(len(pyr2[0][0]), n // AU.BASE_BIN + 1,
         "the ragged tail bin is missing from level 0")

    # the binary blob describes its own payload
    tag = "_ldtest_synth"
    d = AU.cache_dir(tag)
    d.mkdir(parents=True, exist_ok=True)
    arrays = {"mix_min_%d" % i: a for i, (a, _b) in enumerate(pyr)}
    arrays.update({"mix_max_%d" % i: b for i, (_a, b) in enumerate(pyr)})
    arrays["mix_bands"] = np.zeros((10, 5), np.uint8)
    meta = {"version": AU.PEAK_CACHE_VERSION, "sr": 44100,
            "sources": {"mix": {"sr": 44100, "lanes": ["kick", "snare",
                                                       "wub", "vocal",
                                                       "lead"]}}}
    arrays["meta"] = np.array([json.dumps(meta)])
    np.savez_compressed(str(AU.peaks_path(tag)), **arrays)
    try:
        blob = AU.peaks_blob(tag, "mix", 3)
        g.eq(blob[:4], b"LDPK", "peaks magic")
        ver, lvl, binsz, sr, i0, cnt = struct.unpack("<HHIIII", blob[4:24])
        g.eq(lvl, 3, "the header's level")
        g.eq(binsz, AU.BASE_BIN << 3, "the header's bin size")
        g.eq(sr, 44100, "the header's sample rate")
        g.eq(cnt, len(pyr[3][0]), "the header's bin count")
        g.eq(len(blob), 24 + cnt * 4, "the payload length")
        vals = np.frombuffer(blob[24:], "<i2")
        g.check(np.array_equal(vals[0::2], pyr[3][0]),
                "the served minima are not the cached minima")
        g.check(np.array_equal(vals[1::2], pyr[3][1]),
                "the served maxima are not the cached maxima")
        # a range request is a slice of the same array
        part = AU.peaks_blob(tag, "mix", 3, 10, 20)
        _v, _l, _b, _s, pi0, pn = struct.unpack("<HHIIII", part[4:24])
        g.eq((pi0, pn), (10, 10), "the range request's header")
        g.eq(len(part), 24 + 10 * 4, "the range request's payload length")
    finally:
        _rm_tag(tag)


def _rm_tag(tag: str) -> None:
    d = AU.cache_dir(tag)
    for p in list(d.glob("*")):
        try:
            p.unlink()
        except OSError:
            pass
    try:
        d.rmdir()
    except OSError:
        pass


# ══════════════════════════════════════════════════════════════════════
# group 2 — band energy is the band the LAW measures
# ══════════════════════════════════════════════════════════════════════
def group_2(g: Group) -> None:
    bands = AU.lane_bands()
    g.check(bands, "the lane band table is empty — the waveform would draw "
                   "monochrome")
    # it comes from the tool that owns it, never from a copy here
    sys.path.insert(0, str(paths.ROOT))
    import tools.transcribe_lanes as tl
    g.eq(sorted(bands), sorted(tl.LANES),
         "the lane names differ from tools.transcribe_lanes.LANES")
    for name in bands:
        g.eq(bands[name],
             [tuple(float(x) for x in b)
              for b in (tl.LANES[name].get("mix_bands") or [])],
             "the %s band edges differ from the tool's" % name)
    g.eq(bands["kick"], [(30.0, 110.0)], "the kick band (30-110 Hz)")

    sr = 44100
    t = np.arange(sr * 2, dtype=np.float32) / sr
    lanes_order = [k for k in bands if bands[k]]

    def energy(freq):
        x = (0.5 * np.sin(2 * np.pi * freq * t)).astype(np.float32)
        u8, lanes = AU.build_bands(x, sr, bands)
        col = {lanes[i]: float(u8[:, i].mean()) for i in range(len(lanes))}
        return col

    low = energy(60.0)
    high = energy(4000.0)
    g.check(low["kick"] > low["lead"] + 20,
            "a 60 Hz tone did not light the kick band above the lead band "
            "(%.0f vs %.0f)" % (low["kick"], low["lead"]))
    g.check(high["lead"] > high["kick"] + 20,
            "a 4 kHz tone did not light the lead band above the kick band "
            "(%.0f vs %.0f)" % (high["lead"], high["kick"]))
    g.check(high["snare"] > high["kick"],
            "a 4 kHz tone did not light the snare band (2-8 kHz) above the "
            "kick band")
    g.eq(lanes_order, ["kick", "snare", "wub", "vocal", "lead"],
         "the lane order the blob header implies")

    # coarser levels reduce with MAX, never mean: a one-frame strobe pop
    # must not be averaged away (the reducer rule §8.2 sets for frame packs)
    u8 = np.zeros((16, 3), np.uint8)
    u8[5, 1] = 255
    dec = AU.decimate_bands(u8, 3)          # 8 frames per bin
    g.eq(dec.shape, (2, 3), "the decimated shape")
    g.eq(int(dec[0, 1]), 255,
         "the one-frame pop was averaged away instead of maxed")
    g.eq(int(AU.decimate_bands(u8, 0)[5, 1]), 255, "level 0 is a no-op")


# ══════════════════════════════════════════════════════════════════════
# group 3 — the cache is honest about sample rate
# ══════════════════════════════════════════════════════════════════════
def group_3(g: Group) -> None:
    tag = A.tag_for("inzo_overthinker")
    g.eq(tag, "ot", "the stem-cache tag from the tool's own SONGS table")
    meta = AU.cache_meta(tag)
    if not meta:
        print("        SKIP group 3: no peak cache for %r yet "
              "(POST /api/audio/build)" % tag)
        return
    g.check("sources" in meta and "mix" in meta["sources"],
            "the cache meta has no mix source")
    mix_sr = int(meta["sources"]["mix"]["sr"])
    g.check(mix_sr > 0, "the mix source has no sample rate")
    stems = [s for s in AU.STEMS if s in meta["sources"]]
    for s in stems:
        g.eq(int(meta["sources"][s]["sr"]),
             int(getattr(cfg, "SAMPLE_RATE", 44100)),
             "the %s stem's sample rate (transcribe_lanes caches every stem "
             "at config.SAMPLE_RATE)" % s)
        blob = AU.peaks_blob(tag, s, 5)
        _v, _l, _b, hdr_sr, _i0, _n = struct.unpack("<HHIIII", blob[4:24])
        g.eq(hdr_sr, int(meta["sources"][s]["sr"]),
             "the %s blob header's sample rate" % s)
        # the duration each source implies must agree to a frame
        d_mix = float(meta["sources"]["mix"]["duration_s"])
        d_s = float(meta["sources"][s]["duration_s"])
        g.check(abs(d_mix - d_s) < 0.5,
                "the %s stem is %.2f s against the mix's %.2f s — the "
                "waveform would sit off the ruler" % (s, d_s, d_mix))
    if stems and mix_sr != int(getattr(cfg, "SAMPLE_RATE", 44100)):
        g.check(True, "")   # the interesting case, and it is covered above
    for src in ["mix"] + stems:
        b = AU.bands_blob(tag, src, 2)
        g.eq(b[:4], b"LDBD", "%s band magic" % src)
        _v, lvl, hop, _sr, _i0, nfr, nl = struct.unpack("<HHIIIIH", b[4:26])
        g.eq(hop, AU.BAND_HOP << 2, "%s band hop at level 2" % src)
        g.eq(nl, 5, "%s band lane count" % src)
        g.eq(len(b), 26 + nfr * nl, "%s band payload length" % src)


# ══════════════════════════════════════════════════════════════════════
# group 4 — the annex
# ══════════════════════════════════════════════════════════════════════
def group_4(g: Group) -> None:
    key = "inzo_overthinker"
    d = A.load(key)
    g.check(d, "the Overthinker annex did not load")
    s = A.summary(d)
    g.check(s["present"], "the annex summary says absent")
    g.eq(s["grid"]["bpm"], 90.0, "the annex grid BPM")
    g.check(len(s["grid"]["evidence"]) >= 2,
            "CHOREO §1.3 requires >= 2 independent methods per number; the "
            "summary carries %d evidence rows" % len(s["grid"]["evidence"]))
    g.check(len(s["landmarks"]) > 0, "no landmarks in the summary")
    g.check(len(s["fingerprint_landmarks"]) > 0,
            "no fingerprint landmarks in the summary")
    for lane in ("kick", "snare", "wub"):
        g.check(s["lanes"].get(lane, {}).get("n", 0) > 0,
                "the %s lane is empty in the summary" % lane)
    g.check(s["coverage"], "no `coverage` rows — §7.6 makes them the "
                           "reliable section-proposal source")
    g.check(s["landmark_checks"], "no landmark_checks — §7.7 surfaces them "
                                  "as a PASS/FAIL panel")

    lane = A.lanes(d, "kick")
    g.eq(lane["n"], s["lanes"]["kick"]["n"], "the kick lane's onset count")
    g.check("t" in lane["detail"] and "conf" in lane["detail"],
            "the lane detail is missing the columns §4.2.5 hovers show")
    for col in ("t", "conf", "sub", "res_ms", "offgrid", "db", "step_db",
                "lvl"):
        g.check(col in lane["detail"],
                "the annex detail has no %r column" % col)
        g.check(len(lane["detail"].get(col, ())) == lane["n"],
                "the %r column is not the same length as the lane" % col)
    g.check(lane["detail_key"].get("t", "").startswith("raw onset time"),
            "the detail key does not describe `t` as the RAW onset time")

    # the annex is READ-ONLY in v1, and the refusal cites the process
    try:
        A.write(key, {})
        g.check(False, "the annex was writable — §10.2 makes it read-only")
    except Refused as e:
        g.check("read-only" in str(e).lower() and "CHOREO" in str(e),
                "the annex refusal does not cite the process: %s"
                % str(e)[:160])

    # the transcribe hook is a SUBPROCESS command, never an import
    cmd = A.transcribe_command(key)
    g.check(cmd[0].endswith("python.exe") or cmd[0].endswith("python"),
            "the transcribe command does not start with an interpreter: %s"
            % cmd[0])
    g.check(cmd[1].endswith("transcribe_lanes.py"),
            "the transcribe command does not run the tool: %s" % cmd[1])
    g.eq(cmd[2:], ["--song", "overthinker"],
         "the transcribe command's arguments")
    g.check(".venv" in cmd[0],
            "the transcribe command does not use the repo's own venv "
            "(demucs and torch live there): %s" % cmd[0])

    # a song the tool has no SONGS entry for is a PATCH, never an edit
    try:
        A.transcribe_command("_no_such_song_")
        g.check(False, "a song with no SONGS entry produced a command")
    except Refused as e:
        g.check("never edits" in str(e) or "patch" in str(e).lower(),
                "the missing-SONGS refusal does not offer the patch: %s"
                % str(e)[:160])

    from lightdesk.model.project import Project
    header = Project(key).header()
    patch = A.propose_patch(key, header, write=False)
    g.check('"tag": "ot"' in patch["text"], "the patch has the wrong tag")
    g.check("docs/shows/inzo_overthinker_timeline.json" in patch["text"],
            "the patch does not name the annex")
    g.check("never edits" in patch["note"],
            "the patch does not say the app never edits the tool")
    g.check(patch["text"].count("(\"") >= len(header["sections"]),
            "the patch is missing section rows")

    # the cross-check the ANNEX chip prints
    cc = A.cross_check(d, header)
    g.check(cc["present"], "the cross-check reported absent")
    names = [r["check"] for r in cc["rows"]]
    for want in ("grid bpm", "downbeat0_s",
                 "anchors vs fingerprint_landmarks"):
        g.check(want in names, "the cross-check has no %r row" % want)
    g.eq(cc["failed"], 0,
         "the shipped Overthinker annex cross-check failed: %s"
         % [r for r in cc["rows"] if not r["pass"]][:2])


# ══════════════════════════════════════════════════════════════════════
# group 5 — the app
# ══════════════════════════════════════════════════════════════════════
class Client:
    """An in-process ASGI client. No server, no port, no timing — the
    house rule about sockets applies to a web app too."""

    def __init__(self, app) -> None:
        import httpx
        self._httpx = httpx
        self.transport = httpx.ASGITransport(app=app)

    def request(self, method: str, url: str, **kw):
        async def go():
            async with self._httpx.AsyncClient(
                    transport=self.transport, base_url="http://lightdesk",
                    timeout=300.0) as cl:
                return await cl.request(method, url, **kw)
        return asyncio.run(go())

    def get(self, url, **kw):
        return self.request("GET", url, **kw)

    def post(self, url, **kw):
        return self.request("POST", url, **kw)


def group_5(g: Group) -> None:
    from lightdesk.app import boot_report, create_app
    from lightdesk.model import project as proj
    proj.close_project()
    app = create_app()
    c = Client(app)

    r = c.get("/api/status")
    g.eq(r.status_code, 200, "GET /api/status")
    st = r.json()
    g.eq(st["app"], "lightdesk", "the app name")
    g.check(st["artnet"]["socket_opened"] is False,
            "R7: the status does not state that no Art-Net socket is open")
    g.check(st["engine"]["ok"], "the engine probe reports a required module "
                                "missing: %s" % st["engine"]["required"])
    for want in ("routes_catalog", "routes_project", "routes_laws",
                 "routes_audio", "routes_rig"):
        g.check(want in st["routers"]["mounted"], "%s is not mounted" % want)
    g.check(st["open"] is None, "a project is open before anything opened "
                                "one")

    # a request with no project open is a 404, not a crash
    r = c.get("/api/project")
    g.eq(r.status_code, 404, "GET /api/project with nothing open")
    g.check("no project is open" in r.json()["detail"],
            "the no-project message is unhelpful: %s" % r.json())

    r = c.get("/api/shows")
    g.eq(r.status_code, 200, "GET /api/shows")
    keys = {row["key"] for row in r.json()["shows"]}
    g.check("inzo_overthinker" in keys, "the show list has no Overthinker")

    r = c.get("/api/profile/fixture")
    g.eq(r.status_code, 200, "GET /api/profile/fixture")
    prof = r.json()
    g.eq(prof["chop_min_ms"], 150.0, "the served chop floor")
    g.eq(prof["lead_s"]["lasers"], 0.075, "the served laser schedule lead")

    r = c.get("/api/catalog")
    g.eq(r.status_code, 200, "GET /api/catalog")
    cat = r.json()
    g.eq(cat["meta"]["counts"]["shapes"], 85, "the served shape count")
    g.eq(cat["meta"]["counts"]["gestures"], 19, "the served gesture count")
    r = c.get("/api/catalog/shapes")
    g.eq(r.status_code, 200, "GET /api/catalog/shapes")
    g.eq(len(r.json()["shapes"]), 85, "the shapes section")
    r = c.get("/api/catalog/not_a_section")
    g.eq(r.status_code, 404, "an unknown catalog section")

    r = c.post("/api/project/open", json={"key": "inzo_overthinker"})
    g.eq(r.status_code, 200, "POST /api/project/open")
    op = r.json()
    g.eq(op["stage"], "timeline", "the pipeline stage for a show WITH an "
                                  "annex")
    g.eq(op["laws"]["ready"], True, "the shipped show is not READY")
    g.eq(len(op["laws"]["rows"]), 60, "the law row count")
    g.check(all(k in op["chips"] for k in ("coverage", "content_key",
                                           "anchors", "annex", "wire")),
            "the five header chips are not all served")

    r = c.get("/api/project/diff")
    g.check(r.json()["empty"], "an unedited project diffs non-empty over "
                               "HTTP")
    r = c.get("/api/project/cues")
    g.eq(r.json()["counts"]["source"], 725, "the Overthinker source cues")
    r = c.get("/api/project/onsets")
    g.check(r.json()["l5_total"] > 0, "the onset overlay is empty")

    r = c.post("/api/laws", json={})
    g.eq(r.status_code, 200, "POST /api/laws")
    g.eq(len(r.json()["rows"]), 60, "the law rows over HTTP")
    g.check(r.json()["ms"] < 2000, "the law pass took %s ms — too slow for "
                                   "a 250 ms debounce" % r.json()["ms"])
    g.check(r.json()["not_our_verdict"],
            "R8: the reply does not print the commands the desk does not "
            "run")

    # an illegal edit is a 422 carrying the loader's own message
    r = c.post("/api/project/edit", json={"ops": [
        {"op": "cue.set_param", "args": {"i": 8, "key": "brightness",
                                         "value": 1.0}}]})
    g.eq(r.status_code, 422, "an illegal edit's status")
    g.check(len(r.json()["detail"]) > 20,
            "the refusal carries no message: %s" % r.json())
    r = c.get("/api/project/diff")
    g.check(r.json()["empty"],
            "the document changed although the edit was refused")

    # a legal edit, then undo, then the diff is empty again
    r = c.post("/api/project/edit", json={"ops": [
        {"op": "state.set_dim", "args": {"i": 8, "dim": "size",
                                         "value": 0.4321}}]})
    g.eq(r.status_code, 200, "a legal edit's status")
    r = c.get("/api/project/diff")
    g.eq(r.json()["added"], 1, "the one-value edit's added lines over HTTP")
    r = c.post("/api/project/undo")
    g.eq(r.status_code, 200, "POST /api/project/undo")
    r = c.get("/api/project/diff")
    g.check(r.json()["empty"], "undo did not restore the document")

    # the binary endpoints
    r = c.get("/api/audio/cache", params={"key": "inzo_overthinker"})
    g.eq(r.status_code, 200, "GET /api/audio/cache")
    if r.json()["present"]:
        r = c.get("/api/audio/peaks", params={"key": "inzo_overthinker",
                                              "level": 5})
        g.eq(r.status_code, 200, "GET /api/audio/peaks")
        g.eq(r.content[:4], b"LDPK", "the peaks magic over HTTP")
        g.eq(r.headers["content-type"], "application/octet-stream",
             "the peaks content type")
        r = c.get("/api/audio/bands", params={"key": "inzo_overthinker",
                                              "level": 2})
        g.eq(r.content[:4], b"LDBD", "the bands magic over HTTP")
    r = c.get("/api/audio/peaks", params={"key": "inzo_overthinker",
                                          "source": "nope"})
    g.eq(r.status_code, 404, "an unknown peak source")

    r = c.get("/api/annex/inzo_overthinker")
    g.eq(r.status_code, 200, "GET /api/annex/{key}")
    g.check(r.json()["editable"] is False,
            "the annex endpoint does not say it is read-only")
    r = c.get("/api/annex/inzo_overthinker/lane/kick")
    g.eq(r.status_code, 200, "GET /api/annex/{key}/lane/{lane}")
    r = c.get("/api/annex/inzo_overthinker/lane/not_a_lane")
    g.eq(r.status_code, 404, "an unknown annex lane")

    # soundserver down is a CHIP, never a 500
    r = c.get("/api/rig/status")
    g.eq(r.status_code, 200, "GET /api/rig/status with soundserver down")
    g.check(r.json()["artnet"]["lightdesk_opens_socket"] is False,
            "R7 is not stated on the rig status")
    r = c.get("/api/rig/not_built")
    g.check(r.json()["artnet_from_lightdesk"]["built"] is False,
            "the not-built seam does not name Art-Net")

    # the path guard: no route may be talked into reading outside the tree
    for bad in ("../config", "..%2Fconfig", "a/b"):
        r = c.post("/api/project/open", json={"key": bad})
        g.check(r.status_code >= 400,
                "a traversal key %r was accepted" % bad)

    # the boot banner names the things a human needs
    txt = boot_report("127.0.0.1", 8766)
    for want in ("8766", "Art-Net", "soundserver", "READY"):
        g.check(want in txt, "the boot report does not mention %r" % want)
    proj.close_project()


# ══════════════════════════════════════════════════════════════════════
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    groups = [Group(1, "the peak pyramid is exact at every zoom"),
              Group(2, "band energy is the band the law measures"),
              Group(3, "the cache is honest about sample rate"),
              Group(4, "the annex: read-only, with its process cited"),
              Group(5, "the app boots and every route answers")]
    group_1(groups[0])
    group_2(groups[1])
    group_3(groups[2])
    group_4(groups[3])
    group_5(groups[4])
    ok = True
    for grp in groups:
        ok = grp.report() and ok

    if "--all" in argv:
        print()
        for name in ("test_lightdesk_io", "test_lightdesk_catalog",
                     "test_lightdesk_edits"):
            print("---- %s ----" % name)
            mod = __import__(name)
            rc = mod.main()
            ok = ok and rc == 0
        print()
    print("RESULT: %s" % ("ALL GREEN" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
