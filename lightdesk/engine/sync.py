"""
lightdesk/engine/sync.py -- THE SYNC MATH, and its golden vectors.

The browser owns the clock (LIGHTDESK.md 2.1): `AudioContext.currentTime`
advances off the audio device's own sample counter, `songT` is RECOMPUTED
from it every rAF and never integrated, so drift is structurally impossible
-- including across a hidden tab, where rAF stops and audio does not.

Everything downstream of `songT` is arithmetic, and this module is where
that arithmetic is DEFINED. `lightdesk/web/js/framesync.js` is a
transliteration of it, and it proves itself on load against
`golden_vectors()` served by `GET /render/sync/vectors`: if the two ever
disagree the front end says so in the status bar instead of quietly running
the preview a frame early.

Why a golden-vector contract instead of a test that runs the JS: this tree
has no JavaScript runtime (`node`, `deno`, `bun`, and every Python JS engine
are all absent), and house doctrine is plain stdlib scripts with no sockets
and no toolchain. So the math is asserted HERE, headlessly, in
`tests/test_lightdesk_render.py`, and the browser asserts it MATCHES here,
on every load, out loud. Neither half is trusted on its own.

THE ONE LINE THAT MATTERS
-------------------------
The engine emits early on purpose so the photons land on the beat. The light
SEEN at song time t came from the wire frame emitted at t - lead:

    i_surface = round((songT - LEAD[surface]) * hz)

Applied PER SURFACE, in the VIEW, in exactly one place, and nowhere else.
`AUTHORING.md` 8.6 forbids compensating for the lead in the show file, and
there is no control in this app that could. If the shift is skipped, every
surface runs 30-75 ms early, the designer perceives the lasers as
anticipating the kick, and "fixes" a timing that was already correct.
"""
from __future__ import annotations

import math

# The transport actions the view must get right (RD-architecture 6.3).
TRANSPORT_ACTIONS = ("play", "pause", "seek", "scrub", "loop", "frame_step")


def leads() -> dict:
    """Per-surface WIRE lead, in seconds, from `config.py`. Never a literal."""
    from .render import surface_leads
    return surface_leads()


def dmx_hz() -> float:
    import config as cfg
    return float(getattr(cfg, "DMX_FPS", 40))


def frame_index(song_t: float, lead: float, hz: float, n: int = -1) -> int:
    """The pack frame whose bytes were SEEN at `song_t` on this surface.

    `round`, not `floor`: the frame boundary is a sample point, not a
    bucket, and flooring biases every surface half a frame late -- 12.5 ms,
    which is an eighth of the 4-frame white hit this app exists to check.
    """
    i = int(math.floor((float(song_t) - float(lead)) * float(hz) + 0.5))
    if i < 0:
        i = 0
    if n >= 0 and i > n - 1:
        i = max(0, n - 1)
    return i


def song_time_of(frame_i: int, lead: float, hz: float) -> float:
    """The inverse: the song instant at which frame `frame_i` is SEEN.

    This is the function the timeline uses to place a wire frame back on the
    ruler. `frame_index(song_time_of(i, L, hz), L, hz) == i` for every i,
    which is asserted -- a regression here is the "designer fixes a timing
    that was already correct" failure (LIGHTDESK 9.4 group 2).
    """
    return float(frame_i) / float(hz) + float(lead)


def preview_offset_default(output_latency: float, base_latency: float
                           ) -> float:
    """The seed for the one global preview-offset slider.

    View only -- never written to the show. It nulls the residual of the
    USER's own audio output path, which is a property of their machine and
    not of the room.
    """
    v = float(output_latency or 0.0) + float(base_latency or 0.0)
    return max(-0.100, min(0.100, v))


def transport_song_t(st: dict, ctx_now: float) -> float:
    """`songT` for a transport state, RECOMPUTED (never integrated).

    `st` is the browser's transport record:
        playing     bool
        t0          `ctx.currentTime` at which playback began
        base        the song offset playback began from
        paused_at   the song time a pause froze at
        loop        None, or (loop_start, loop_end)
        offset      the preview-offset slider, seconds (view only)
    """
    off = float(st.get("offset", 0.0) or 0.0)
    if not st.get("playing"):
        return float(st.get("paused_at", 0.0) or 0.0) + off
    elapsed = float(ctx_now) - float(st.get("t0", 0.0) or 0.0)
    if elapsed < 0.0:
        elapsed = 0.0                 # scheduled start not reached yet
    base = float(st.get("base", 0.0) or 0.0)
    loop = st.get("loop")
    if loop:
        a, b = float(loop[0]), float(loop[1])
        span = b - a
        if span > 1e-6:
            # The audio thread loops sample-accurately via the source node's
            # own `loop` / `loopStart` / `loopEnd`; the view derives the same
            # wrap so it cannot drift from what is being heard.
            first = max(0.0, b - base)
            if elapsed < first:
                return base + elapsed + off
            return a + ((elapsed - first) % span) + off
    return base + elapsed + off


def frame_for(st: dict, ctx_now: float, surface: str, *, hz: float,
              lead_table: dict, n: int = -1) -> int:
    """The one call the room view makes per surface per rAF."""
    t = transport_song_t(st, ctx_now)
    return frame_index(t, float(lead_table.get(surface, 0.0)), hz, n)


def step_frames(song_t: float, k: int, hz: float) -> float:
    """Frame step: left/right nudge one DMX frame (25 ms at 40 Hz).

    Quantise FIRST, then step, so repeated presses walk the grid instead of
    accumulating an off-grid remainder -- that is how "the white LIT frames
    must be 4, not 2" gets checked at all.
    """
    i = int(math.floor(float(song_t) * float(hz) + 0.5)) + int(k)
    if i < 0:
        i = 0
    return i / float(hz)


def step_sixteenths(song_t: float, k: int, bpm: float,
                    beats_per_bar: int = 4, downbeat0_s: float = 0.0
                    ) -> float:
    """shift+left/right: one sixteenth of the show's own grid."""
    beat = 60.0 / max(1e-6, float(bpm))
    six = beat / 4.0
    rel = float(song_t) - float(downbeat0_s)
    i = int(math.floor(rel / six + 0.5)) + int(k)
    return float(downbeat0_s) + i * six


def region_of(song_t: float, region_s: float) -> int:
    """Which FramePack region a song instant falls in."""
    return int(math.floor(max(0.0, float(song_t)) / float(region_s)))


def regions_for(st: dict, ctx_now: float, *, region_s: float, ahead: int = 2,
                behind: int = 1, n_regions: int = 1 << 30) -> list:
    """Playhead-first region fetch order (RD-architecture 7.2).

    The playhead's own region, then forward, then one behind: a seek should
    be able to draw the room before the rest of the show has streamed.
    """
    r = region_of(transport_song_t(st, ctx_now), region_s)
    out = [r]
    for k in range(1, int(ahead) + 1):
        out.append(r + k)
    for k in range(1, int(behind) + 1):
        out.append(r - k)
    return [x for x in out if 0 <= x < int(n_regions)]


# ── the latency budget ────────────────────────────────────────────────
#
# Documented, not measured here: these are the terms the preview's timing
# error is made of, and the only one the app can tune is the last.


def latency_budget() -> dict:
    """Every term between "the sample plays" and "the pixel is drawn"."""
    hz = dmx_hz()
    frame_ms = 1000.0 / hz
    return {
        "master_clock": {
            "source": "AudioContext.currentTime",
            "note": "advances off the audio device's sample counter; songT "
                    "is recomputed from it every rAF and never integrated, "
                    "so accumulated drift is 0 by construction",
            "error_ms": 0.0,
        },
        "frame_quantisation": {
            "note": "the preview holds one pack frame for 1/DMX_FPS; "
                    "`frame_index` rounds, so the worst-case age of the "
                    "drawn frame is half a frame",
            "error_ms": round(frame_ms / 2.0, 3),
        },
        "display": {
            "note": "one rAF at 60 Hz between the index and the photon",
            "error_ms": round(1000.0 / 60.0, 3),
        },
        "audio_output": {
            "note": "ctx.outputLatency + ctx.baseLatency -- the user's own "
                    "device, nulled by the preview-offset slider (view "
                    "only, never written to the show)",
            "error_ms": None,
            "slider_range_ms": 100.0,
        },
        "surface_lead": {
            "note": "NOT an error: the engine emits early on purpose. "
                    "Applied per surface in the view, in exactly one line",
            "leads_ms": {k: round(v * 1000.0, 1)
                         for k, v in leads().items()},
        },
        "totals": {
            "dmx_frame_ms": round(frame_ms, 3),
            "quantisation_ms": round(frame_ms / 2.0, 3),
            "display_ms": round(1000.0 / 60.0, 3),
            "worst_case_view_error_ms": round(frame_ms / 2.0 + 1000.0 / 60.0,
                                              3),
            "white_hit_4_frames_ms": round(4.0 * frame_ms, 1),
            "verdict": "worst case %.1f ms = %.2f DMX frames, and it is "
                       "BOUNDED, not accumulated: half a frame of pack "
                       "quantisation plus one 60 Hz display frame. It is "
                       "%.0f%% of the 4-frame white hit (%.0f ms) this app "
                       "exists to let a designer count, so a hit that is 4 "
                       "frames on the wire can never read as 3 or 5 in the "
                       "preview. The user's own output latency is the only "
                       "unbounded term and the preview-offset slider "
                       "(+-100 ms, view only) is what nulls it."
                       % (frame_ms / 2.0 + 1000.0 / 60.0,
                          (frame_ms / 2.0 + 1000.0 / 60.0) / frame_ms,
                          100.0 * (frame_ms / 2.0 + 1000.0 / 60.0)
                          / (4.0 * frame_ms),
                          4.0 * frame_ms),
        },
    }


# ── the golden vectors ────────────────────────────────────────────────
#
# Every case the front end must reproduce exactly. Keep them small, exact
# and named: a failure names the behaviour, not a line number.


def golden_vectors() -> dict:
    """The contract `framesync.js` proves itself against on load."""
    hz = dmx_hz()
    L = leads()
    cases = []

    def add(name, fn, args, want):
        cases.append({"name": name, "fn": fn, "args": args, "want": want})

    # frame_index -- the one line that matters, per surface.
    for surf in ("lasers", "movers", "ceiling", "triangle"):
        for t in (0.0, 1.0, 2.5, 60.125, 187.9):
            add("frame_index/%s@%g" % (surf, t), "frame_index",
                [t, L[surf], hz, -1], frame_index(t, L[surf], hz))
    # the clamp at both ends
    add("frame_index/clamp_lo", "frame_index", [0.0, L["lasers"], hz, 100],
        frame_index(0.0, L["lasers"], hz, 100))
    add("frame_index/clamp_hi", "frame_index", [900.0, L["lasers"], hz, 100],
        frame_index(900.0, L["lasers"], hz, 100))
    # the round trip that stops the "fixed a timing that was correct" bug
    for i in (0, 1, 3, 400, 7654):
        add("roundtrip/laser_frame_%d" % i, "song_time_of",
            [i, L["lasers"], hz], song_time_of(i, L["lasers"], hz))
        add("roundtrip/back_%d" % i, "frame_index",
            [song_time_of(i, L["lasers"], hz), L["lasers"], hz, -1], i)

    # transport
    play = {"playing": True, "t0": 10.0, "base": 0.0, "paused_at": 0.0,
            "loop": None, "offset": 0.0}
    for now in (10.0, 10.5, 12.25):
        add("transport/play@%g" % now, "transport_song_t", [play, now],
            transport_song_t(play, now))
    early = dict(play, t0=10.02)
    add("transport/play_scheduled_start", "transport_song_t", [early, 10.0],
        transport_song_t(early, 10.0))
    paused = {"playing": False, "t0": 10.0, "base": 0.0, "paused_at": 42.5,
              "loop": None, "offset": 0.0}
    add("transport/paused", "transport_song_t", [paused, 999.0],
        transport_song_t(paused, 999.0))
    seek = {"playing": True, "t0": 100.0, "base": 200.0, "paused_at": 0.0,
            "loop": None, "offset": 0.0}
    add("transport/after_seek", "transport_song_t", [seek, 100.75],
        transport_song_t(seek, 100.75))
    off = dict(play, offset=0.030)
    add("transport/preview_offset", "transport_song_t", [off, 11.0],
        transport_song_t(off, 11.0))
    loop = {"playing": True, "t0": 5.0, "base": 60.0, "paused_at": 0.0,
            "loop": [64.0, 68.0], "offset": 0.0}
    for now in (5.0, 8.0, 9.0, 13.5, 17.0):
        add("transport/loop@%g" % now, "transport_song_t", [loop, now],
            transport_song_t(loop, now))

    # frame step + sixteenth step
    for k in (-2, -1, 1, 4):
        add("step/frames_%d" % k, "step_frames", [10.0, k, hz],
            step_frames(10.0, k, hz))
    add("step/frames_floor", "step_frames", [0.0, -3, hz],
        step_frames(0.0, -3, hz))
    for k in (-1, 1):
        add("step/sixteenth_%d" % k, "step_sixteenths",
            [10.0, k, 140.0, 4, 0.25],
            step_sixteenths(10.0, k, 140.0, 4, 0.25))

    # region fetch order
    add("region/of", "region_of", [17.5, 8.0], region_of(17.5, 8.0))
    add("region/order", "regions_for", [play, 30.0, 8.0, 2, 1, 40],
        regions_for(play, 30.0, region_s=8.0, ahead=2, behind=1,
                    n_regions=40))

    return {"hz": hz, "leads": L, "cases": cases,
            "note": "framesync.js must reproduce every `want` exactly; a "
                    "mismatch is reported in the status bar, not swallowed"}
