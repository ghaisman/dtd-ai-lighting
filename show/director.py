"""
show.director — the one brain the whole room obeys.

Before this module every renderer improvised: the LED auto_pilot rotated on its
own timer, the triangle ran a private 0.6 s drop window, DMX scenes were picked
by hand and each layer derived "is it a beat?" differently. Same song, four
opinions. The Director makes ONE set of decisions per frame — where we are
musically (beat / bar / phrase), how hard the room is going (energy), what the
drop is doing right now (one envelope), what mood we are in (look), what colour
everything is (palette) — and publishes them as an immutable ShowFrame that
every consumer reads at its own cadence.

Two rules shape the design:

1. **Counters, never flags.** AudioState's one-frame booleans (is_beat, is_drop)
   live for 11.6 ms; a 40 Hz DMX thread misses most of them. Everything here is
   a monotonic counter or a timestamp, so a consumer polling at any rate can ask
   "has it changed since I last looked?" and never miss an event.

2. **Immutable frames.** A ShowFrame is built fresh each tick and published
   under a lock; nothing mutates one after publish, so a consumer can hold on to
   a frame for a whole render pass without tearing.

The thread runs at DIRECTOR_FPS (100 Hz) — deliberately faster than the 86 Hz
analyzer so no analyzer frame goes unseen. Beat authority is the same rule
DMXShow has always used (grid phase wrap, trusted only at grid_confidence >=
0.4), so the new layer and the old one agree on what a beat is by construction.

Operator setters are called from FastAPI handlers on other threads; they take
the same lock and validate their input, and unknown names are rejected rather
than latched — a typo from the dashboard must not blank the room mid-set.
"""
from __future__ import annotations

import bisect
import logging
import math
import os
import threading
import time
import zlib
from dataclasses import dataclass, replace

import config as cfg

from . import palettes, profiles
from . import timecode as tc

log = logging.getLogger("director")

# Beat authority: the BeatClock's lock confidence below which we do not trust
# the grid at all and fall back to the pulse follower (same value DMXShow uses).
GRID_TRUST = 0.4
# Silence: sample_smth below this counts as quiet (same test AutoPilot makes).
SILENCE_LEVEL = 3.0
TC_JUMP_S = 0.4                 # further off than this is a seek, not drift
TC_LEAN = 0.05                  # how fast a show leans towards the tracker (s per s)
TC_GONE = "the music changed"
TC_GONE_S = 0.6                 # a song lost for less than this was only hard to hear
# A look change is quantized to the phrase only while the phrase clock is
# actually running. If no trusted beat has landed this recently the grid is
# stale (silence, a lost lock that has not decayed yet) and waiting for a
# phrase boundary that will never arrive would freeze the room in the old look.
QUANTIZE_STALE_S = 2.0
# Energy macro shaping. The peak decays slowly so a quiet passage does not
# instantly re-normalize itself back up to "peak". The decay is per SECOND and
# applied through dt, not per tick: the EMA beside it is already dt-aware,
# DIRECTOR_FPS is a documented config knob, and run()'s catch-up branch drops
# ticks under load — a per-tick multiply would silently retune the peak/groove
# threshold with the loop rate. 0.9512/s is exactly the old 0.9995/tick at the
# default 100 Hz, so the shipped feel is unchanged.
ENERGY_EMA_S = 0.25
ENERGY_PEAK_DECAY_PER_S = 0.9512
ENERGY_PEAK_FLOOR = 1e-3
# `loud` is the same machinery with the peak following the RAW magnitude
# instead of its own smoothed copy (SONGBRAIN 1.6): energy's peak tracks the
# EMA, so a transient can never push the normalizer and the macro reads as a
# slow arc — right for "how big is this section", wrong for "how loud is the
# room RIGHT NOW". Post-AGC energy_mid / sample_smth cannot answer either: R1
# measured them ANTI-correlated with real loudness (-0.42 / -0.36), i.e. every
# dimmer driven by them dips on the drop. LOUD_EMA_S is the contract's ~250 ms.
LOUD_EMA_S = 0.25
# Structural looks (entered because the SONG is doing something) may be LEFT as
# soon as that thing stops, instead of serving out LOOK_MIN_S — otherwise the
# room sits in breakdown_drift over a full-energy section. This short dwell is
# the only thing between them and a flapping section detector.
STRUCTURAL_LOOKS = ("deep", "lift", "impact", "afterglow")
STRUCT_EXIT_MIN_S = 1.5

# ══════════════════════════════════════════════════════════════════════
# v4 BUSKING vocabulary (BUSKING.md §1; RF-buskui.md's 8x8 map is FROZEN).
# These names are the wire contract shared by the browser BUSK grid, the
# APC bridge and every /show/* adapter — they may gain entries, never move.
# ══════════════════════════════════════════════════════════════════════

# The momentary carriers + the right-rail holds. HOLD-ONLY, every one of
# them: the whole point of the momentary layer is that a strobe or a
# blackout cannot be LEFT on, by anyone, ever (BUSKING §3).
# v4.3 (BUSKING §5): the JAM map's r7 STROBE OPTIONS and the r8/r3 dark
# carriers join the same layer — same dead-man, same keepalives, same
# budget metering. strobe_front = spatial front/floor, strobe = all-12
# unison, led_strobe = the ceiling strobe_wall held, strobe_gate = the
# laser gate, strobe_bar = the full-room bar; strips_dark / lasers_dark
# zero their surface's published dim while held.
MOMENTARY_NAMES = ("strobe", "blinder", "gasp", "blackout",
                   "sweep_l", "sweep_r", "canopy", "apron", "drop",
                   "strobe_front", "strobe_bar", "strobe_gate", "led_strobe",
                   "strips_dark", "lasers_dark")
# Metered exactly like an auto strobe: these spend the room's published
# strobe budget while held, so the surfaces' own _strobe_grant (which reads
# strobe_budget_left) stops them at the same place it stops the show's.
# led_strobe is billed separately at LED_STROBE_WEIGHT (§9.4 grammar).
STROBE_CLASS_MOMENTS = ("strobe", "blinder", "strobe_front", "strobe_bar",
                        "strobe_gate")
# Aliases the surfaces may send (pad labels, hyphens, the dashboard's words).
_MOMENTARY_ALIASES = {"black": "blackout", "blk": "blackout", "stb": "strobe",
                      "blnd": "blinder", "swpl": "sweep_l", "swpr": "sweep_r",
                      "sweepl": "sweep_l", "sweepr": "sweep_r",
                      "cnpy": "canopy", "bigdrop": "drop", "big_drop": "drop"}

# r2 POSE/ZONE. The mover pose vocabulary (dmx.mover_programs §"POSE
# VOCABULARY") plus the v4 apron down-tilt zone, which is REFUSED until the
# calibrator has recorded one (CHOREOGRAPHY 8.6: it ships unavailable).
POSE_NAMES = ("wall", "fan", "fan_tight", "cross", "crown", "focus", "sky",
              "apron")
_POSE_ALIASES = {"tght": "fan_tight", "tight": "fan_tight", "fantight":
                 "fan_tight", "cros": "cross", "crwn": "crown",
                 "focs": "focus", "dtilt": "apron", "down_tilt": "apron",
                 "apron_wash": "apron"}

# r7 MOMENTS: the §7.6 room vocabulary plus RB's laser moments. A name a
# surface does not know renders NEUTRAL there (every _moment_sync self-
# expires an unknown name), so the row is safe to publish in full before
# the laser voices land.
MOMENT_BARS = {"room_wave": 2, "unison_hit": 1, "spotlight": 2,
               "call_response": 1, "heartbeat": 2, "laser_statement": 1,
               # v4.3 (CHOREOGRAPHY 10.1): the APRON moment — the movers
               # dive off the ceiling and wash the floor at the crowd's
               # feet. Injected by the peak fallback only, never planned.
               "crowd_dip": 2,
               "beam_whip": 1, "triple_pop": 1, "scissor_arm": 2,
               "sheet_drop": 2, "pillars": 4, "laser_dark": 1,
               # v4.3 (BUSKING §5): the JAM map's tap one-shots. white_pop
               # (r8 strips) and fan_wipe (r3 lasers) publish before their
               # surface voices land (unknown names render neutral there);
               # strobe_chase is r7's "tap-latch block" — ONE 8-bar block,
               # self-expiring, so the hold-only strobe doctrine keeps its
               # teeth while the pad still reads as a latch.
               "white_pop": 1, "fan_wipe": 1, "strobe_chase": 8}

# /show/dim/{surface}/{v}
# The OPERATOR's dim surfaces — the three APC faders (0x30/0x31/0x32), the
# three dashboard sliders, BUSKING §1.8's contract. Unchanged since v4, and
# deliberately: the busk vocabulary is a frozen contract that the pads, the
# faders and two suites all check against.
DIM_SURFACES = ("movers", "lasers", "ceiling")

# v2.0 (RL-fixture-envelope §7.4): the SHOW's dim surfaces. The triangle
# finally has an authorable dim. Before this it was a runtime-only operator
# level owned by EffectRunner._triangle_dim, so "hold the booth at 25 % for
# THIS show" had no spelling — only a config default that applies to every
# show all night. Joining this list gives it state re-assertion,
# release-on-show-end and the busk gate for free; the operator's own TRI
# slider stays as a second multiplier on the wire, so the two levels
# compose instead of fighting.
#
# It is a SECOND name rather than a wider DIM_SURFACES on purpose: the
# triangle has no APC fader and is not part of the busk contract, and a
# surface appearing in the operator's vocabulary that no operator control
# reaches is a worse lie than two lists. `set_dim` accepts this one.
SHOW_DIM_SURFACES = DIM_SURFACES + ("triangle",)

# The ONE exemption to the 25 % bed (the user's decision, RL-BRIEF L12):
# strobe-class WLED ceiling/triangle events flash FULL while everything else
# on those surfaces is multiplied by the authored bed level. Movers have no
# exemption — a lit mover at full through a snap move is the DARK-MOVE
# rule's problem and MH_APRON_DIM_MAX is eye safety.
LED_STROBE_CLASS = frozenset(getattr(
    cfg, "TIMECODE_STROBE_CLASS",
    ("strobe_wall", "white_pop", "strobe", "blinder", "strobe_burst",
     "led_strobe", "white_hit", "pre_hit_flash")))

# v4.3 (BUSKING §5): the per-fixture pad vocabulary (rows r4-r6). mid1-4 =
# the middle line, booth1-8 = the booth line, floor = the whole middle line
# as one voice (the r6 floor-line flash / floor-solo toggle).
JAM_FIXTURES = ("mid1", "mid2", "mid3", "mid4",
                "booth1", "booth2", "booth3", "booth4",
                "booth5", "booth6", "booth7", "booth8", "floor")


def _clip01(v: float) -> float:
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


def _f(v, default: float = 0.0) -> float:
    """float(v) or `default` — artifacts are third-party JSON."""
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _apron_config_ok() -> bool:
    """Is it worth ASKING for an apron gesture on this rig? (v4.3)

    The Director owns no fixture knowledge and does not import dmx — the
    surfaces decide what they can render. But a gesture the surfaces will
    certainly refuse still costs something here: the crowd dip TAKES a
    moment-fallback slot and spends a night budget, so firing it into a rig
    that cannot aim there trades a real room_wave for two silent bars. This
    is the cheap config-only half of the surface's reachability test (see
    dmx/mover_programs._apron_prog): the flag is on and the recorded wash
    aim lies inside the recorded APRON band — the SECOND band of the
    two-band model (CHOREOGRAPHY 8.6), never the show window. Testing it
    against the show window was v4.3's single-window reading, and against
    the geometry the room was actually surveyed at it refused every time:
    the two bands are disjoint by construction, with the crowd's faces in
    between, so a wash aim inside the show window would be an aim at
    nothing. Anything subtler stays the surface's call."""
    if not bool(getattr(cfg, "MH_APRON_AVAILABLE", False)):
        return False
    raw_t = _f(getattr(cfg, "MH_APRON_TILT", -1.0), -1.0)
    lo = min(_f(getattr(cfg, "MH_APRON_TILT_LO", -1.0), -1.0),
             _f(getattr(cfg, "MH_APRON_TILT_HI", -1.0), -1.0))
    hi = max(_f(getattr(cfg, "MH_APRON_TILT_LO", -1.0), -1.0),
             _f(getattr(cfg, "MH_APRON_TILT_HI", -1.0), -1.0))
    return raw_t >= 0.0 and lo >= 0.0 and lo - 1e-9 <= raw_t <= hi + 1e-9


# ══════════════════════════════════════════════════════════════════════
# SONGBRAIN live (SONGBRAIN.md section 3): the timeline layer.
#
# Everything below is ADDITIVE. With no SongLock attached — or one that is
# SEARCHING/LOST — every field it feeds keeps its frozen default, room_dim
# stays 1.0, and the Director renders exactly the v2 reactive show. That is
# the fallback doctrine, and tests/test_timeline.py asserts it frame by frame.
# ══════════════════════════════════════════════════════════════════════

@dataclass
class SongLockView:
    """What the Director polls off the SongLock thread each tick.

    `pos_s` is LIBRARY seconds at the instant `view(now)` was asked for —
    the provider extrapolates pos0 + scale*(now - t0), so a 0.25 s query
    cadence never shows up as position stair-steps. `confirm_age_s` is the
    time since the last full-confidence fingerprint hit; the gasp's -4-bar
    re-confirmation gate reads it (R2: wrong-repeat locks are show-visible).
    """
    state: str = "SEARCHING"      # SEARCHING | LOCKED | DRIFTING | LOST
    song_id: str = ""             # stable content-hash key ("" = none)
    title: str = ""
    conf: float = 0.0             # 0..1 match confidence
    pos_s: float = -1.0           # library seconds at `now` (-1 = unknown)
    scale: float = 1.0            # live/library tempo ratio
    confirm_age_s: float = 1e9    # seconds since the last confirming match
    songbrain: dict | None = None   # loaded songbrain.json (or None)
    showplan: dict | None = None    # loaded showplan.json (or None)
    # True when the tracker checks song AND position against the audio all the time
    # (listen/song.py). An authored show then starts, seeks, follows the pitch fader
    # and stops with the tracker, instead of proving the position by itself and
    # holding on through everything but the four exits.
    follow: bool = False


def _follows(view) -> bool:
    return bool(getattr(view, "follow", False))


_TIERS = {"high": 2, "medium": 1, "low": 0}


class _SongModel:
    """A locked song's artifacts compiled for 100 Hz consumption.

    Positions are consumed in BEATS, never seconds (a DJ tempo shift warps
    the second, not the beat index): the seconds->beats map is piecewise-
    linear over every (t, beat) anchor pair the artifacts carry (segment
    starts/ends, drop slams), with the global BPM as the extrapolation slope.
    The map lives in LIBRARY time — the fingerprinter reports library
    seconds, so the warp never enters it; only wall-clock scheduling uses
    the live beat period.
    """

    __slots__ = ("song_id", "title", "bpm", "profile", "palette",
                 "drops", "sections", "moments", "budgets",
                 "grid_conf", "octave_conf", "grid_disputed",
                 "beats_per_bar", "bar0_beat",
                 "cast", "opening_look", "cast_seed",
                 "_at", "_ab")

    def __init__(self, song_id: str, songbrain: dict | None,
                 showplan: dict | None, title: str = "") -> None:
        sb = songbrain if isinstance(songbrain, dict) else {}
        sp = showplan if isinstance(showplan, dict) else {}
        self.song_id = song_id
        # `title` is SongLockView.title — the WAV stem the fingerprint index
        # already resolved. Without it an artifact-less lock fell through to
        # the 16-hex content key, and NOW PLAYING scrolled a hash where the
        # song name belongs.
        self.title = str(sb.get("name") or sp.get("name") or title or song_id)
        self.bpm = float((sb.get("bpm") or {}).get("global")
                         or sp.get("bpm_hint") or 0.0)
        self.profile = str(sp.get("profile")
                           or (sb.get("vibe") or {}).get("profile")
                           or profiles.DEFAULT_PROFILE)
        self.palette = dict(sp.get("palette") or sb.get("palette") or {})

        # ── how much the OFFLINE grid vouches for itself ───────────────
        # The Director hands the beat to this artifact only if its own
        # analysis stands behind it (config TIMELINE_BEAT_MIN_*). An artifact
        # with no grid block at all cannot vouch for anything, so it reads as
        # zero — the live BeatClock keeps the beat, which is the v3.0 show.
        g = sb.get("grid") if isinstance(sb.get("grid"), dict) else {}
        gates = sp.get("timeline_gates") if isinstance(
            sp.get("timeline_gates"), dict) else {}
        self.grid_conf = _f(g.get("grid_confidence",
                                  gates.get("grid_confidence")))
        self.octave_conf = _f(g.get("bpm_octave_confidence",
                                    gates.get("bpm_octave_confidence")))
        self.grid_disputed = bool(g.get("disputed", False))
        self.beats_per_bar = max(1, int(g.get("beats_per_bar")
                                        or sp.get("beats_per_bar") or 4))

        # seconds -> beats anchors
        pairs: dict = {}
        for s in (sb.get("segments") or []):
            if isinstance(s, dict):
                for tk, bk in (("start", "start_beat"), ("end", "end_beat")):
                    t, b = s.get(tk), s.get(bk)
                    if isinstance(t, (int, float)) and isinstance(b, int):
                        pairs[round(float(t), 4)] = float(b)
        for d in (sb.get("drops") or []):
            if isinstance(d, dict):
                t, b = d.get("t"), d.get("beat")
                if isinstance(t, (int, float)) and isinstance(b, int):
                    pairs[round(float(t), 4)] = float(b)
        at = sorted(pairs)
        ab = [pairs[t] for t in at]
        # anchors must be monotonic in BOTH axes or interpolation lies
        keep_t, keep_b = [], []
        for t, b in zip(at, ab):
            if not keep_b or b > keep_b[-1]:
                keep_t.append(t)
                keep_b.append(b)
        self._at, self._ab = keep_t, keep_b

        # Which beat index is a DOWNBEAT. The analyzer snaps every segment
        # boundary to a downbeat and records both indices, so one (start_beat,
        # start_bar) pair fixes the bar phase of the whole grid. Without one
        # (a plan-only artifact) beat 0 is assumed to be a downbeat — the same
        # assumption the beat index itself already encodes.
        self.bar0_beat = 0
        for s in (sb.get("segments") or []):
            if (isinstance(s, dict) and isinstance(s.get("start_beat"), int)
                    and isinstance(s.get("start_bar"), int)):
                self.bar0_beat = int(s["start_beat"]) % self.beats_per_bar
                break

        # drops: the show plan is the authority; a songbrain-only artifact
        # still yields ceremony levels from its confidence tiers (no plan =
        # no planned gasp — the gasp is a level-3 plan decision).
        # the analyzer's own confidence tiers, for plans that predate the
        # v4 compiler carrying them (the re-slam licence reads the tier)
        sb_tier = {}
        for d in (sb.get("drops") or []):
            if isinstance(d, dict) and isinstance(d.get("beat"), int):
                sb_tier[int(d["beat"])] = str(d.get("confidence", ""))
        drops = []
        for d in (sp.get("drops") or []):
            if isinstance(d, dict) and isinstance(d.get("beat"), int):
                drops.append({
                    "beat": int(d["beat"]),
                    "ceremony": int(d.get("ceremony", 0)),
                    "gasp": bool(d.get("gasp_planned", False)),
                    "reveal": str(d.get("reveal", "unison_pop")),
                    # v4 arc plan (CHOREOGRAPHY 8.3; RC rec 3). escalation -1
                    # = unplanned: the Director's session ladder decides.
                    "arc": str(d.get("arc", "")),
                    "escalation": int(_f(d.get("escalation"), -1.0)),
                    "finale": bool(d.get("finale", False)),
                    "tier": str(d.get("confidence", "")
                                or sb_tier.get(int(d["beat"]), "")),
                })
        if not drops:
            for d in (sb.get("drops") or []):
                if isinstance(d, dict) and isinstance(d.get("beat"), int):
                    lvl = _TIERS.get(str(d.get("confidence", "low")), 0)
                    drops.append({"beat": int(d["beat"]), "ceremony": lvl,
                                  "gasp": False, "reveal": "unison_pop",
                                  "arc": "", "escalation": -1,
                                  "finale": False,
                                  "tier": str(d.get("confidence", "low"))})
        self.drops = sorted(drops, key=lambda d: d["beat"])

        # ── v4 casting (CHOREOGRAPHY 8.4 / RD R5): the plan's per-song cast
        # and opening look, WIRED at last (confirmed dead code before: plan.py
        # wrote them, nothing read them, so every song ran identical rings).
        c = sp.get("cast") if isinstance(sp.get("cast"), dict) else {}
        self.cast = {}
        for k in ("mover_programs", "laser_cues", "led_programs"):
            v = c.get(k)
            self.cast[k] = (tuple(str(x) for x in v)
                            if isinstance(v, (list, tuple)) else ())
        self.opening_look = str(sp.get("opening_look") or "")
        # Seed for the per-song ring-order rotation (RD R5): content-keyed so
        # the same track always wears the same order, and adjacent songs
        # differ by construction.
        self.cast_seed = zlib.crc32(str(song_id).encode("utf-8", "ignore"))

        sections = []
        for s in (sp.get("sections") or []):
            if isinstance(s, dict) and isinstance(s.get("start_beat"), int):
                sections.append({
                    "beat": int(s["start_beat"]),
                    "section": str(s.get("section", "steady")),
                    "label": str(s.get("label", "")),
                    "palette": str(s.get("palette", "")),
                    "look": str(s.get("look", "")),
                })
        if not sections:
            for s in (sb.get("segments") or []):
                if isinstance(s, dict) and isinstance(s.get("start_beat"), int):
                    sections.append({
                        "beat": int(s["start_beat"]),
                        "section": str(s.get("section", "steady")),
                        "label": str(s.get("label", "")),
                        "palette": str(s.get("palette", "")),
                        "look": str(s.get("look", "")),
                    })
        self.sections = sorted(sections, key=lambda s: s["beat"])

        self.moments = [
            {"name": str(m.get("name", "")), "beat": int(m["beat"]),
             "bars": max(1, int(m.get("bars", 1)))}
            for m in (sp.get("moments") or [])
            if isinstance(m, dict) and isinstance(m.get("beat"), int)
        ]
        self.moments.sort(key=lambda m: m["beat"])
        self.budgets = dict(sp.get("budgets") or {})

    def beats_at(self, t: float) -> float:
        """Library seconds -> beat index (float), piecewise-linear."""
        at, ab = self._at, self._ab
        n = len(at)
        slope = self.bpm / 60.0 if self.bpm > 0 else 2.0
        if n == 0:
            return t * slope
        if n == 1:
            return ab[0] + (t - at[0]) * slope
        i = bisect.bisect_right(at, t)
        if i <= 0:
            return ab[0] + (t - at[0]) * (ab[1] - ab[0]) / max(1e-6, at[1] - at[0])
        if i >= n:
            return ab[-1] + (t - at[-1]) * (ab[-1] - ab[-2]) / max(1e-6, at[-1] - at[-2])
        f = (t - at[i - 1]) / max(1e-6, at[i] - at[i - 1])
        return ab[i - 1] + f * (ab[i] - ab[i - 1])

    def seconds_at(self, beat: float) -> float:
        """Beat index -> library seconds: the exact inverse of beats_at over
        the same anchors (both axes are strictly increasing by construction),
        with the global BPM as the extrapolation slope. This is the artifact's
        BEAT GRID — every integer beat has a library instant."""
        at, ab = self._at, self._ab
        n = len(at)
        slope = 60.0 / self.bpm if self.bpm > 0 else 0.5   # seconds per beat
        if n == 0:
            return beat * slope
        if n == 1:
            return at[0] + (beat - ab[0]) * slope
        i = bisect.bisect_right(ab, beat)
        if i <= 0:
            return at[0] + (beat - ab[0]) * (at[1] - at[0]) / max(1e-6,
                                                                  ab[1] - ab[0])
        if i >= n:
            return at[-1] + (beat - ab[-1]) * (at[-1] - at[-2]) / max(
                1e-6, ab[-1] - ab[-2])
        f = (beat - ab[i - 1]) / max(1e-6, ab[i] - ab[i - 1])
        return at[i - 1] + f * (at[i] - at[i - 1])

    def section_index_at(self, beat: float) -> int:
        """Index into self.sections of the section containing `beat` (-1 =
        before the first section)."""
        idx = -1
        for i, s in enumerate(self.sections):
            if s["beat"] <= beat:
                idx = i
            else:
                break
        return idx

    def section_end_beat(self, beat: float) -> float | None:
        """First section boundary AFTER `beat` (None = unknown)."""
        for s in self.sections:
            if s["beat"] > beat:
                return float(s["beat"])
        return None


class _NoveltyBudget:
    """Priced rare gestures (R4 rank 3c): a per-gesture ring of spend times
    over a rolling window, with the allowance scaled by the night arc — the
    declared peak may spend more than the warm-up. Exhausted budget degrades
    a planned ceremony one level rather than refusing the drop outright."""

    def __init__(self) -> None:
        self._spent: dict = {}         # name -> list of wall times

    def _allow(self, base: int, night_arc: float) -> int:
        return max(1, int(round(base * (0.5 + night_arc))))

    def ok(self, name: str, base_per_window: int, window_s: float,
           now: float, night_arc: float) -> bool:
        times = [t for t in self._spent.get(name, []) if now - t < window_s]
        self._spent[name] = times
        return len(times) < self._allow(base_per_window, night_arc)

    def spend(self, name: str, now: float) -> None:
        self._spent.setdefault(name, []).append(now)


# ── Looks ─────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Look:
    """A room-wide mood: which mover program and laser cue auto mode wants, and
    how those rotate. Rotation is expressed in PHRASES (not seconds) so a
    formation change lands on a musical boundary instead of a stopwatch."""
    name: str
    label: str
    movers: tuple                  # rotation ring of MOVER_PROGRAMS keys
    lasers: tuple                  # rotation ring of LASER_CUES keys
    leds: tuple = ()               # rotation ring of LED_PROGRAMS keys
    #                                (SONGBRAIN 4: frame.led_program; empty
    #                                falls back to "breathe" in _publish)
    mover_phrases: int = 0         # phrases per mover step (0 = no rotation)
    laser_phrases: int = 0         # phrases per laser step (0 = no rotation)
    led_phrases: int = 0           # phrases per LED step (0 = no rotation)
    palette_phrases: int = 0       # phrases per palette rotation (0 = hold)
    immediate: bool = False        # bypasses LOOK_MIN_S + phrase quantization

    def mover_at(self, phrase: int) -> str:
        return _ring(self.movers, self.mover_phrases, phrase, "drift")

    def laser_at(self, phrase: int) -> str:
        return _ring(self.lasers, self.laser_phrases, phrase, "off")


def _ring(items: tuple, every: int, phrase: int, fallback: str) -> str:
    if not items:
        return fallback
    if every <= 0 or len(items) == 1:
        return items[0]
    return items[(max(0, phrase) // every) % len(items)]


LOOKS: dict[str, Look] = {
    look.name: look for look in (
        # silent: park the room, and the palette has already rotated for the
        # next song (see _update_silence — resume from silence is the hook).
        # LED rings (SONGBRAIN 4): the ceiling's cast per look, rotating on
        # the phrase clock like the mover rings. strobe_wall is deliberately
        # in no auto ring — strobe scarcity is the house grammar; it stays a
        # manual/berserk language.
        Look("idle", "Idle", ("drift",), ("off",), leds=("breathe",)),
        # breakdown: immediate, because arriving late to a breakdown is the
        # single most obvious way for lights to look un-musical. The
        # searchlight crossing (RA rank 14) lives INSIDE breakdown_drift;
        # pillars is NOT a ring member — it is the <=1/night hero the
        # Director schedules over this ring (RB H3, _update_heroes).
        Look("deep", "Deep", ("breakdown_drift",), ("breakdown_dots",),
             leds=("embers",), immediate=True),
        # v4 ring decoupling (CHOREOGRAPHY 8.4 / RD R6): mover 2 / led 3 /
        # laser 5 phrases — prime cadences so the three surfaces stop
        # stepping in lock-step (measured: identical repeat-gap lists, one
        # variety axis instead of three; full room-state repeat period goes
        # from ~93 s to > 20 min at 124 BPM).
        # v4.1 RING RECAST (CHOREOGRAPHY 8.2/8.5; annexes RA rank 6/7/8/12/
        # 13/17 + RB M8 — the deployment prescriptions): the catalog's
        # steady-state moves join the rings as standalone programs, and the
        # groove laser ring gains converge/diverge (the groove motion
        # floor, alternating with sky_fan). Ring CONTENTS are director
        # policy — the v2/v3 identity gates bind the drop/timeline
        # machinery, not the cast list.
        # v4.2 (CHOREOGRAPHY 9.2): scatter_chase joins the groove ring in
        # its slow tier — the user's favourite effect must not be a
        # drops-only look.
        # v4.4 RING REBALANCE (RB2 rec 2, user feedback — the "always
        # defaults to beat_step" fix, laser side): the two winner looks
        # (dot_scan, gradient_line) reach groove without displacing the v2
        # idle grammar.
        Look("groove", "Groove",
             ("line_wave", "crossover", "phrase_fan",
              "lazy_ballyhoo", "pod_work", "beam_ladder", "scatter_chase"),
             ("ambient_lines", "sky_fan", "converge_diverge",
              "dot_scan", "gradient_line"),
             leds=("depth_wave", "row_tide", "starfield"),
             mover_phrases=2, laser_phrases=5, led_phrases=3, palette_phrases=4),
        # peak: line_wave here is the same program run hot (it reads `energy`).
        # peak rotates the palette on the same cadence as groove: a set that
        # keeps crossing the energy threshold must not be a set that never
        # changes colour (see _enter_look — the rotation mark survives look
        # changes now, and holding here would still stall it in every hot set).
        # v4 (RD R6): peak's laser gains a 2-cue ring so it rotates at all
        # (beat_step NEVER rotated before); sky_fan is the held-fan alternate.
        # v4.1: the peak mover ring gains the annex's peak voices —
        # ballyhoo (fast), prism_rake, ping_pong. SCISSOR is deliberately in
        # no ring: it is the 1-per-4-peak-phrases hero the Director
        # schedules with the supporting-cast dim (RB M3, _update_heroes).
        # v4.2 (9.2/9.3): the binary voices join the peak ring — scatter
        # at the 0.9 tier with the 8th-note walk, down_matrix cycling on
        # the beat with the tilt-low band.
        # v4.4 (RB2 rec 2, THE "always beat_step" fix): peak's laser ring
        # grows to 5 members — beat_step falls from ~50 % of peak to 20 %,
        # ring repeat = 25 phrases (~6.5 min at 124 BPM), still prime-
        # decoupled from mover 2 / led 3. sky_fan leaves peak (it still
        # lives in groove and as scissor's support pose).
        Look("peak", "Peak",
             ("center_bloom", "line_wave", "ballyhoo",
              "prism_rake", "ping_pong", "scatter_chase", "down_matrix"),
             ("beat_step", "fan_wipe", "dot_scan", "mirror_cross",
              "gradient_line"),
             leds=("beat_bloom", "depth_wave"),
             mover_phrases=2, laser_phrases=5, led_phrases=3,
             palette_phrases=4),
        Look("lift", "Lift", ("build_rise",), ("build_spin",),
             leds=("charge",), immediate=True),
        Look("impact", "Impact", ("drop_slam",), ("drop_burst",),
             leds=("shockwave",), immediate=True),
        # v4.4 (RB2 rec 2, THE key fix): the post-drop look ROTATES per
        # phrase_count (laser_phrases=1), so consecutive drops stop landing
        # on the same exit — every drop in the night funnels through this
        # ring, which is why afterglow was the biggest share of the
        # "always defaults to beat_step" feeling. (The DropBurst tail still
        # renders the beat_step look for its sub-bar handoff — RB2's
        # OPTIONAL tail-reads-the-ring change deliberately does NOT ship in
        # the same wave as the ring change: two moving pieces on one seam.)
        Look("afterglow", "Afterglow", ("center_bloom",),
             ("beat_step", "matrix_pop", "gradient_line"),
             leds=("afterglow_embers",), laser_phrases=1),
    )
}
LOOK_ORDER: list[str] = ["idle", "deep", "groove", "peak",
                         "lift", "impact", "afterglow"]


# ── The published frame ───────────────────────────────────────────────
@dataclass(frozen=True)
class ShowFrame:
    t: float = 0.0              # perf_counter when computed
    # ── beat authority (grid-confidence >= 0.4, else pulse fallback) ──
    beat_count: int = 0         # ++ on each trusted grid-beat phase wrap
    last_beat_t: float = 0.0    # the GRID instant of that beat, NOT the poll
                                #   time that noticed it (SONGBRAIN 1.1)
    next_beat_t: float = 0.0    # absolute perf_counter of the NEXT grid beat
                                #   (0 = unknown). Consumers fire an accent at
                                #   next_beat_t - their own transport lead.
    beat_lead_ok: bool = False  # next_beat_t is trustworthy: grid trusted AND
                                #   the BeatClock published a valid eta. False
                                #   means "fall back to v2 reactive edges".
    beat_phase: float = 0.0     # pass-through
    bpm: float = 0.0
    beat_reliable: bool = False  # grid_confidence >= 0.4 and bpm > 0
    pulse_count: int = 0        # ++ on each PulseFollower pulse (beat-free)
    # ── phrase clock ──
    bar_count: int = 0          # ++ every 4 trusted beats (beat_in_bar==0 sync)
    beat_in_bar: int = 0        # pass-through
    phrase_count: int = 0       # ++ every PHRASE_BARS bars
    phrase_pos: float = 0.0     # 0..1 within the phrase; fades to 0 while the
                                #   beat grid is stale (see _phrase_pos)
    # ── structure / energy ──
    section: str = "steady"     # pass-through
    build_intensity: float = 0.0  # pass-through
    energy: float = 0.0         # 0..1 macro from RAW magnitude (not post-AGC)
    loud: float = 0.0           # 0..1 raw dynamics: fft_magnitude against a
                                #   rolling peak of the RAW signal, 250 ms EMA.
                                #   The intensity authority for dimmers.
    silent: bool = False        # sample_smth < 3.0 for > AUTOPILOT_SILENCE_S
    # ── unified drop envelope (single authority for the whole room) ──
    drop_count: int = 0
    last_drop_t: float = 0.0
    drop_phase: str = "none"    # "none" | "hit" | "burst" | "sustain" | "tail"
                                #   "sustain" exists only for profiles with
                                #   drop_sustain_level > 0 (dnb/dubstep/house
                                #   bloom) — a dnb drop is a 16-32 bar SECTION
    drop_env: float = 0.0       # 1.0 at hit -> 0.0 at end of tail
    # ── v4 drop-arc block clock (CHOREOGRAPHY 8.3; RC rec 1). Frozen
    # defaults: with drop_arc == '' every consumer renders exactly the
    # v2/v3 sustain — the identity gate extends verbatim. ──
    drop_bar: float = -1.0      # bars since the slam (-1 = no arc running)
    drop_section_bars: float = -1.0  # known drop-section length in bars
                                #   (-1 = open-ended under the loudness-hold)
    drop_block: int = -1        # 0-based 8-bar cell index (bar 0 = IMPACT;
                                #   a block change is the SWITCH arrival)
    drop_fill: float = 0.0      # 0->1 through the LAST bar of each block
                                #   (the FILL: double-time acknowledgment,
                                #   may spend strobe budget), else 0
    drop_arc: str = ""          # arc id: chase|strobe|canopy|wub|soft
    drop_escalation: int = 0    # 0..2 per RC rec 3; 3 = the last drop's
                                #   "everything" final cell
    # ── v4.2 hit/ride variant plumbing (CHOREOGRAPHY 9.5/9.6). Frozen
    # defaults are the v4.1 fallback: drop_hit '' renders the H1 white
    # wall + T1 pulse tail byte-identical, drop_block_off 0 opens every
    # deck on its authored row. Published only while an envelope is live.
    drop_hit: str = ""          # hit variant: wall|down|scatter|cross
                                #   ('' = the v4.1 hit) — the ride-out
                                #   variant cycles WITH it on the surface
    drop_block_off: int = 0     # per-drop deck rotation: the opening-block
                                #   never-same rule, one level below arcs
    # ── SongBrain timeline (SONGBRAIN 3; defaults = "no song locked") ──
    song_id: str | None = None  # stable content-hash key of the locked song
    song_title: str = ""
    timeline_conf: float = 0.0  # 0 = the whole layer is inert (v2 exactly)
    song_pos_beats: float = -1.0  # position on the LIBRARY beat grid (beats,
                                  #   never seconds — DJ tempo shift)
    bars_to_drop: float = -1.0  # bars until the next planned slam (-1 = none)
    next_event: str = ""        # "drop" or the next section's label
    next_event_beats: float = -1.0
    ceremony_pose: str = ""     # v4.3 (CHOREOGRAPHY 10.1): which target the
                                #   CONVERGENCE glides onto — '' = FOCUS (the
                                #   v4.2 ceremony, byte for byte), 'apron' =
                                #   FOCUS with a dip onto the calibrated
                                #   booth-front strip between -4 and -1 bars.
                                #   Alternates on the reveal ring at level >=2;
                                #   surfaces with no calibrated zone ignore it
    drop_ceremony: int = 0      # active ceremony level 0..3; the STAGE is
                                #   derived from bars_to_drop (<=16 trench,
                                #   <=8 strip, <=4 convergence, <=1 blinks,
                                #   <=1 beat gasp) — surfaces key on both
    moment: str = ""            # one-shot moment name ("" = none)
    moment_t0: float = 0.0      # perf_counter when the moment started
    moment_until: float = 0.0   # the Director's own moment clock: absolute
                                #   perf_counter end of the moment (0 = not
                                #   published; consumers derive a bpm-table
                                #   fallback). This is the DURATION AUTHORITY:
                                #   a surface's private bpm-derived timer can
                                #   disagree with the octave-reconciled
                                #   _tl_period by 2x (the scissor-hero freeze
                                #   expired 4+ bars early on exactly that).
    profile: str = "default"    # show.profiles key (locked vibe, else guess)
    night_arc: float = 0.5      # slow warm-up/peak/wind-down meta scalar
    wub: float = 0.0            # 40-120 Hz envelope follower (analyzer)
    strobe_budget_left: float = -1.0  # spendable strobe seconds left in the
                                #   LOCKED song's room budget (deviation 28,
                                #   closed: see SHOW_ARCHITECTURE 11.1 #32).
                                #   -1 = unmetered (no song identity): the
                                #   surfaces' local per-song meters apply, v2
                                #   exactly. Surfaces soft-stop at <= 0 —
                                #   finish the current bar, start nothing new.
    room_dim: float = 1.0       # the Director's ceremony dim scalar. THE
                                #   trench/gasp mechanism: it is folded into
                                #   the published grand_master below, so every
                                #   surface that already obeys the master
                                #   obeys the ceremony with zero new wiring.
                                #   1.0 whenever no ceremony is running.
    led_program: str = "breathe"  # what auto mode wants the LED ceiling doing
    # ── creative state ──
    look: str = "idle"          # LOOKS key
    look_since: float = 0.0
    palette: str = palettes.DEFAULT_PALETTE   # PALETTES key
    mover_program: str = "drift"  # what auto mode wants movers doing
    laser_cue: str = "off"        # what auto mode wants lasers doing
    # ── operator state ──
    mode: str = "auto"          # "auto" | "manual" (movers + lasers direction)
    mover_override: str | None = None   # manual scene name or None
    laser_override: str | None = None   # manual cue name or None
    laser_armed: bool = False
    grand_master: float = 1.0   # 0..1 — the EFFECTIVE room master: operator
                                #   master x room_dim. With no ceremony
                                #   room_dim is 1.0 and this is exactly the
                                #   operator value, as it always was.
    operator_master: float = 1.0  # the OPERATOR's own master, before room_dim.
                                #   The dashboard fader reads AND writes this
                                #   one unit — echoing the effective master
                                #   into a control that writes the operator
                                #   master ratcheted the room down every time
                                #   the fader was touched mid-ceremony.
    blackout: bool = False      # panic latch
    # ── v4 busk override layer (BUSKING.md §1). Frozen defaults ARE the
    # wave-1 show: with nothing held, no pose pinned and every level at 1.0
    # this block is inert and every consumer renders exactly as before. The
    # dark carriers (blackout-hold, the gasp) do their work through the
    # fields the whole room already obeys — room_dim/grand_master and the
    # moment vocabulary — so they are live on today's surfaces; the gesture
    # carriers below are published state the surfaces render as they land.
    led_override: str | None = None   # operator-pinned LED program (None=auto)
    pose: str = ""              # held pose under the running program's
                                #   intensity ("" = the program's own)
    busk_hold: tuple = ()       # momentary carriers held RIGHT NOW, sorted.
                                #   Never latchable: the dead-man clears it.
    dim_movers: float = 1.0     # per-surface dims, multiplicative UNDER the
    dim_lasers: float = 1.0     #   grand master (panic still wins outright)
    dim_ceiling: float = 1.0
    dim_triangle: float = 1.0   # v2.0: the booth triangle's authorable dim.
                                #   EffectRunner._apply_output_gain folds it
                                #   in as master x dim_triangle x the
                                #   operator's own slider, so 1.0 is the
                                #   pre-v2 behaviour byte for byte.
    strobe_rate: float = 1.0    # scales AUTHORED strobe rates, never the
                                #   structural caps (10 Hz house rule stands)
    motion_scale: float = 1.0   # speed multiplier 0.25..2.0; the lit-motion
                                #   ceilings are untouched by it
    # ── v4.3 JAM layer (BUSKING §5). Frozen defaults ARE the v4.2 show:
    # with no flash window open, nothing soloed and no echo running every
    # consumer renders exactly as before. The per-fixture flash rides the
    # accent path (mover _fx reads these); solo dims the REST of the room
    # 0.3 — movers per-head in _fx, ceiling/lasers through the published
    # dims below (never through grand_master, which would dim the soloed
    # head too).
    busk_flash: tuple = ()      # per-fixture keys inside the flash window
    busk_flash_white: bool = False  # the flash landed on a downbeat
    busk_flash_t: float = 0.0   # the QUANTIZED grid instant of the flash
    busk_solo: tuple = ()       # per-fixture keys solo-held right now
    jam_echo: bool = False      # a JAM ECHO loop is running (LED pulse)
    # ── TIMECODE (TIMECODE.md §2/§3). Frozen defaults ARE the v4.3 show:
    # "" means no hand-authored show file is conducting and every consumer
    # renders exactly as before. Published for the dashboard's NOW PLAYING
    # lock LED, which draws HARD as a state of its own — a hard lock is a
    # different claim from a confident fingerprint match, and the operator
    # is entitled to see which one the room is running on.
    timecode: str = ""          # "" | "REFINING" | "HARD"
    timecode_pos: float = -1.0  # authored-show seconds (-1 = not tracking)
    # ── TIMECODE v2.0 (RL-BRIEF §4.4/§4.5). Frozen defaults ARE the v1.5
    # show: authority "", no schedule, no accents, so every consumer
    # renders exactly as before and a `shared` show file is unchanged. ──
    authority: str = ""         # "" | "shared" | "exclusive". L1: under
                                #   `exclusive` every change of published
                                #   room state traces to an authored cue —
                                #   the hero scheduler, the ring rotations,
                                #   the fallback moment, the drop envelope
                                #   machinery and the look/palette engines
                                #   are all inert between lock and show end.
    song_pos_s: float = -1.0    # the LOCKED position in library seconds,
                                #   published every tick (grid clock + micro
                                #   nudges). -1 before LOCKED_HARD. This is
                                #   what lets a 40 Hz surface evaluate an
                                #   authored schedule at frame precision
                                #   instead of waiting for tick dispatch.
    laser_schedule: object = None   # show.timecode.LaserSchedule: the whole
                                #   expanded laser step list, immutable, for
                                #   dmx.laser's `authored` cue. None = no
                                #   authored laser show is conducting.
    accents: tuple = ()         # PER-SURFACE accent lanes, replacing the
                                #   single `moment` slot for authored shows:
                                #   ((surface, name, t0, dur_s), ...). The
                                #   diagnosis's root cause 7 — a `white_pop`
                                #   held the one moment slot for a full bar
                                #   although the pop lasts 150 ms, so two
                                #   accents in one bar could not coexist.
                                #   `moment` is still published underneath
                                #   for every surface that reads it today.
    laser_gate_refused: int = 0  # gate steps a strobe grant refused (they
                                #   degrade to a size stab, never to
                                #   nothing). A valid show renders 0.


# ── Lazy registry lookups (wave-2 modules) ────────────────────────────
def _mover_names() -> set:
    """Valid mover-override names: manual scenes plus auto programs.

    Imported inside the call on purpose. dmx.mover_programs does not exist until
    wave 2, and importing dmx.scenes at module scope would drag the whole DMX
    stack (and an import cycle through dmx.show) into the Director.
    """
    names: set = set()
    try:
        from dmx.scenes import SCENES
        names.update(SCENES)
    except Exception:  # noqa: BLE001 - module optional at this layer
        log.debug("dmx.scenes unavailable for override validation")
    try:
        from dmx.mover_programs import MOVER_PROGRAMS
        names.update(MOVER_PROGRAMS)
    except Exception:  # noqa: BLE001 - wave-2 module
        log.debug("dmx.mover_programs unavailable for override validation")
    return names


def _laser_names() -> set:
    try:
        from dmx.laser import LASER_CUES
        return set(LASER_CUES)
    except Exception:  # noqa: BLE001 - wave-2 module
        log.debug("dmx.laser unavailable for override validation")
        return set()


def _led_names() -> set:
    """Valid LED-ceiling program names (SONGBRAIN 4 registry). Same lazy
    doctrine as the two above: the ceiling host is an optional layer, and an
    unavailable registry accepts the name unvalidated rather than refusing
    the operator."""
    try:
        from effects.programs import LED_PROGRAMS
        return set(LED_PROGRAMS)
    except Exception:  # noqa: BLE001 - optional layer
        log.debug("effects.programs unavailable for override validation")
        return set()


# ══════════════════════════════════════════════════════════════════════
# v4.3 JAM MODE (BUSKING §5.1) — the semi-auto instrument's brain.
# ══════════════════════════════════════════════════════════════════════
class JamConductor:
    """The jam row's conductor: the operator plays RHYTHM + DYNAMICS, this
    orchestrates WHAT fires.

    Pure state + arithmetic — no clocks, no threads, no Director imports.
    The Director mutates it only under its own lock (taps arrive on FastAPI
    threads, the schedule drains on the tick thread), and every instant it
    stores is already 16th-quantized by the caller, which is what makes the
    ±80 ms echo tolerance a POST-quantization number (§5.1).

    JAM ECHO: when the tap pattern repeats for >= 2 bars (every tap in the
    last cycle matches one in the cycle before it, same altitude, within
    tol_s), the loop LOCKS and pop_echo_due() keeps scheduling it — cycle
    after cycle — until a new pattern is taught (any manual tap unlocks and
    teaching continues), jam-clear wipes it, or the Director yields it to a
    drop envelope (the Director skips fires while one runs and resumes on
    RESOLVE; the schedule here never stops advancing, so resume is
    seamless)."""

    _BOOTH = ("booth1", "booth2", "booth3", "booth4",
              "booth5", "booth6", "booth7", "booth8")
    _MIDS = ("mid1", "mid2", "mid3", "mid4")

    def __init__(self, tol_s: float = 0.08) -> None:
        self.tol_s = max(0.0, float(tol_s))
        self.taps: list = []          # [(qt, alt)] the teaching buffer
        self.pending: list = []       # [(qt, alt)] quantized fires not yet due
        self.echo: dict | None = None  # {"L", "events", "i", "cycle"}
        self._opt: dict = {}          # alt -> variety-ring position

    def clear(self) -> None:
        """jam-clear (r2 col8): forget the loop AND the teaching buffer."""
        self.taps = []
        self.pending = []
        self.echo = None

    # ── teaching ──────────────────────────────────────────────────────
    def tap(self, qt: float, alt: int, bar_s: float) -> None:
        """A quantized operator tap. A tap while an echo runs is the
        operator taking the instrument back: the loop unlocks and teaching
        continues (it re-locks the moment two bars match again)."""
        self.echo = None
        self.pending.append((float(qt), int(alt)))
        self.taps.append((float(qt), int(alt)))
        cutoff = float(qt) - 4.0 * max(0.25, bar_s) - 1.0
        self.taps = [(t, a) for t, a in self.taps if t >= cutoff]
        self._try_lock(float(qt), max(0.25, bar_s))

    def _try_lock(self, now_q: float, bar_s: float) -> bool:
        """>=2 bars of matching inter-tap intervals (±tol_s, same altitude)
        locks the loop. Candidate loop lengths: 1 bar and 2 bars — a 1-bar
        loop matched once IS two bars of repetition."""
        for loop in (bar_s, 2.0 * bar_s):
            cur = [(t, a) for t, a in self.taps
                   if now_q - loop < t <= now_q + 1e-9]
            prev = [(t, a) for t, a in self.taps
                    if now_q - 2.0 * loop < t <= now_q - loop]
            if not cur or len(cur) != len(prev):
                continue
            if len(cur) + len(prev) < 2:
                continue
            good = True
            for (tc, ac), (tp, ap) in zip(sorted(cur), sorted(prev)):
                if ac != ap or abs((tp + loop) - tc) > self.tol_s:
                    good = False
                    break
            if good:
                self.echo = {"L": loop, "events": sorted(cur),
                             "i": 0, "cycle": 1}
                return True
        return False

    # ── scheduling ────────────────────────────────────────────────────
    def pop_due(self, now: float) -> list:
        """Quantized taps whose grid instant has arrived, oldest first."""
        due = sorted((t, a) for t, a in self.pending if t <= now)
        if due:
            self.pending = [(t, a) for t, a in self.pending if t > now]
        return due

    def pop_echo_due(self, now: float) -> list:
        """Echo events due by `now` — the locked pattern replayed cycle
        after cycle. The caller decides whether each one FIRES (it yields
        to drop envelopes); the schedule itself never stalls."""
        out: list = []
        e = self.echo
        while e is not None:
            t, a = e["events"][e["i"]]
            ft = t + e["cycle"] * e["L"]
            if ft > now:
                break
            out.append((ft, a))
            e["i"] += 1
            if e["i"] >= len(e["events"]):
                e["i"] = 0
                e["cycle"] += 1
            if len(out) > 64:          # a stalled clock must not flood
                break
        return out

    # ── the altitude -> orchestration table (§5.1) ────────────────────
    def orchestrate(self, alt: int, look: str) -> dict:
        """What altitude `alt` fires in look `look`. The variety ring
        advances per call, so consecutive same-altitude taps orchestrate
        differently — and an echo auto-varies per cycle for free.

        Returns {"keys": per-fixture flash keys, "white": bool,
        "moment": the room-scale word for alt 7/8 ("" below),
        "laser_pop": alt-6's laser accent}. The keys are ALWAYS present:
        they are the degrade path when the moment slot is owned (a drop,
        another moment) — degraded, never silenced."""
        i = self._opt.get(alt, 0)
        self._opt[alt] = i + 1
        booth, mids = self._BOOTH, self._MIDS
        deep = look in ("deep", "idle")       # texture looks: stay small/dark
        a = max(1, min(8, int(alt)))
        if a == 1:                             # single head / strip texture
            keys = (mids[i % 4],) if deep else (booth[i % 8],)
        elif a == 2:                           # paired texture accents
            keys = ((mids[i % 4], mids[(i + 2) % 4]) if deep
                    else (booth[i % 8], booth[7 - (i % 8)]))
        elif a == 3:                           # pod gestures
            keys = mids if i % 2 == 0 else booth[:4]
        elif a == 4:                           # row gestures
            keys = booth[:4] if i % 2 == 0 else booth[4:]
        elif a == 5:                           # line-wide accents
            keys = booth if i % 2 == 0 else booth + ("floor",)
        else:                                  # 6-8: the whole room
            keys = booth + ("floor",)
        white = bool((a >= 7) or (a == 6 and i % 2 == 0 and not deep))
        moment = "unison_hit" if a == 7 else ("re_hit" if a >= 8 else "")
        return {"keys": tuple(keys), "white": white, "moment": moment,
                "laser_pop": bool(a == 6 and not deep)}


class Director(threading.Thread):
    def __init__(self, shared) -> None:
        super().__init__(daemon=True, name="Director")
        self.shared = shared
        # NOT named _stop: threading.Thread._stop is a real method that join()
        # calls internally, so shadowing it makes director.join() raise
        # TypeError. The other show threads only ever get .stop()'d, which is
        # why they get away with it; this one is meant to be joinable.
        self._stopping = threading.Event()
        # One lock guards the published frame AND the operator state. It is
        # never held across a call to another method of this class.
        self._lock = threading.Lock()

        # ── Tunables. The config block lands in wave 2, so every new key is
        # read defensively with its contract default (SHOW_ARCHITECTURE §8).
        self._fps = max(1, int(getattr(cfg, "DIRECTOR_FPS", 100)))
        self._phrase_bars = max(1, int(getattr(cfg, "PHRASE_BARS", 8)))
        self._look_min_s = float(getattr(cfg, "LOOK_MIN_S", 8.0))
        self._hit_s = float(getattr(cfg, "DROP_HIT_S", 0.5))
        # BERSERK_DROP_S and DROP_BURST_S are equal BY DESIGN so the LED berserk
        # window and the DMX burst end on the same millisecond.
        self._burst_s = float(getattr(cfg, "DROP_BURST_S",
                                      getattr(cfg, "BERSERK_DROP_S", 2.6)))
        self._tail_s = float(getattr(cfg, "DROP_TAIL_S", 8.0))
        self._peak_energy = float(getattr(cfg, "ENERGY_PEAK_THRESHOLD", 0.65))
        self._silence_s = float(cfg.AUTOPILOT_SILENCE_S)

        # ── Operator state (guarded by _lock) ─────────────────────────
        self._mode = "auto"
        self._mover_override: str | None = None
        self._laser_override: str | None = None
        self._laser_armed = bool(getattr(cfg, "LASER_ARM_ON_START", False))
        self._grand_master = _clip01(float(getattr(cfg, "GRAND_MASTER_DEFAULT", 1.0)))
        self._blackout = False
        self._forced_look: str | None = None
        self._forced_palette: str | None = None
        self._manual_drop_t = 0.0
        # True while an override was pinned BY set_mode("manual") rather than
        # by the operator, so returning to auto can hand the layer back.
        self._mover_pin_auto = False
        self._laser_pin_auto = False

        # ── Director state (thread-owned; only the run loop touches it) ──
        now = time.perf_counter()
        self._last_t = now
        self._prev_phase = 0.0
        self._tick_err_n = 0       # rate-limits the tick failure log (see run)
        self._tick_err_last_log = 0.0
        self._triggers_primed = False
        self._seen_pulse_t = 0.0
        self._seen_drop_t = 0.0
        self._beat_count = 0
        self._last_beat_t = 0.0
        self._next_beat_t = 0.0
        self._live_next_t = 0.0    # the live BeatClock's own next-beat estimate,
        #                            maintained every tick whoever owns the beat
        self._beat_lead_ok = False
        self._beat_reliable = False
        self._beat_phase = 0.0     # published phase (authority-aware)
        self._beat_bpm = 0.0       # published bpm   (authority-aware)
        self._beat_in_bar = 0      # published bar position (authority-aware)
        # ── timeline beat authority (T2) ──────────────────────────────
        self._view = None          # this tick's SongLockView (polled ONCE)
        self._auth_on = False      # the artifact grid owns the beat right now
        self._auth_song = ""       # song the anchor below belongs to
        self._auth_t0 = 0.0        # wall anchor (re-based every tick)
        self._auth_lib0 = 0.0      # library seconds at _auth_t0
        self._auth_scale = 1.0     # live/library tempo ratio, smoothed
        self._auth_phase = 0.0     # wall-seconds nudge applied to the grid
        self._auth_beat_i = -1     # last integer grid beat crossed
        self._auth_edge = False
        self._auth_next_t = 0.0
        self._auth_last_t = 0.0
        self._auth_phase01 = 0.0
        self._auth_period = 0.0
        self._auth_beat_in_bar = 0
        self._auth_run = 0         # consecutive beats disagreeing with live
        self._auth_run_sign = 0
        self._auth_bad_t0 = 0.0    # start of a non-octave live disagreement
        self._auth_bad_song = ""   # song already reported as disagreeing
        self._pulse_count = 0
        self._drop_count = 0
        self._last_drop_t = 0.0
        self._bar_count = 0
        self._bar_beat = -1        # position of the last trusted beat in its bar
        self._bar_in_phrase = -1   # -1 = phrase clock has not started yet
        self._phrase_count = 0
        self._energy = 0.0
        self._energy_ema = 0.0
        self._energy_peak = ENERGY_PEAK_FLOOR
        self._energy_primed = False
        self._loud = 0.0
        self._loud_ema = 0.0
        self._loud_peak = ENERGY_PEAK_FLOOR
        self._loud_primed = False
        self._quiet_since = 0.0
        self._silent = False
        self._heard_music = False  # False until real audio arrives even once
        self._beat_edge = False    # a trusted beat landed on THIS tick
        self._look = "idle"
        self._look_since = now
        self._palette = palettes.DEFAULT_PALETTE
        self._palette_phrase_mark = 0

        # ── SongBrain timeline (SONGBRAIN 3). Config through getattr with
        # the contract defaults — the S3 block in config.py is optional.
        self._trench_bars = float(getattr(cfg, "CEREMONY_TRENCH_BARS", 16.0))
        self._strip_bars = float(getattr(cfg, "CEREMONY_STRIP_BARS", 8.0))
        self._conv_bars = float(getattr(cfg, "CEREMONY_CONVERGE_BARS", 4.0))
        self._blink_bars = float(getattr(cfg, "CEREMONY_BLINK_BARS", 1.0))
        self._gasp_min_conf = float(getattr(cfg, "GASP_MIN_CONF", 0.9))
        self._confirm_max_age = float(getattr(cfg, "GASP_CONFIRM_MAX_AGE_S", 3.0))
        self._cer_min_conf = float(getattr(cfg, "CEREMONY_MIN_CONF", 0.6))
        self._cer_abort_conf = float(getattr(cfg, "CEREMONY_ABORT_CONF", 0.5))
        self._cer3_per_hour = int(getattr(cfg, "CEREMONY3_PER_HOUR", 4))
        self._gasp_per_song = int(getattr(cfg, "GASP_PER_SONG", 1))
        self._moment_min_beats = float(getattr(cfg, "MOMENT_MIN_BEATS", 32.0))
        self._predim_level = float(getattr(cfg, "BREAKDOWN_PREDIM", 0.85))
        self._sustain_collapse = float(getattr(cfg, "SUSTAIN_COLLAPSE_LOUD", 0.30))
        self._sustain_collapse_s = float(getattr(cfg, "SUSTAIN_COLLAPSE_S", 1.0))
        self._sustain_max_s = float(getattr(cfg, "SUSTAIN_MAX_S", 60.0))

        # ── Timeline beat authority (config block above; see
        # _update_beat_authority for the whole argument).
        self._auth_enabled = bool(getattr(cfg, "TIMELINE_BEAT_AUTHORITY", True))
        self._auth_min_conf = float(getattr(cfg, "TIMELINE_BEAT_MIN_CONF", 0.7))
        # Hysteresis: TAKE the beat at min_conf, KEEP it down to keep_conf.
        # MEASURED (livefix gate, famine replay): a filter sweep's LAST confirm
        # before the coast is itself weak — real trace: conf 0.65 at the final
        # match, so the sticky hold coasts at 0.63-0.65, under min_conf 0.7 —
        # and without hysteresis the authority collapsed mid-famine, handing
        # the beat to a live clock flapping between 0 and 172 BPM: exactly the
        # spotty behaviour this authority exists to remove. While the tracker
        # still owns the SAME song at ceremony-grade confidence, the grid
        # keeps the beat; keep_conf is clamped to never exceed min_conf.
        self._auth_keep_conf = min(self._auth_min_conf, float(
            getattr(cfg, "TIMELINE_BEAT_KEEP_CONF", 0.6)))
        self._auth_min_gconf = float(getattr(cfg, "TIMELINE_BEAT_MIN_GCONF", 0.4))
        self._auth_min_oconf = float(getattr(cfg, "TIMELINE_BEAT_MIN_OCONF", 0.6))
        self._auth_slew = float(getattr(cfg, "TIMELINE_BEAT_SLEW_S_PER_S", 0.008))
        self._auth_resync_s = float(getattr(cfg, "TIMELINE_BEAT_RESYNC_S", 0.35))
        self._auth_scale_tau = float(getattr(cfg, "TIMELINE_BEAT_SCALE_TAU_S", 2.0))
        self._auth_nudge_s = float(getattr(cfg, "TIMELINE_BEAT_NUDGE_S", 0.080))
        self._auth_nudge_beats = int(getattr(cfg, "TIMELINE_BEAT_NUDGE_BEATS", 4))
        self._auth_nudge_rate = float(getattr(cfg, "TIMELINE_BEAT_NUDGE_RATE", 0.010))
        self._auth_disagree_s = float(getattr(cfg, "TIMELINE_BEAT_DISAGREE_S", 8.0))

        self._songlock = None          # provider with .view(now) (see
        #                                SongLockView); attach_songlock() sets it
        self._view_err_t = 0.0
        self._active_effect = ""       # EffectRunner reports it (wled gate)
        self._night_arc_override: float | None = None
        self._night_arc = 0.5
        self._night_arc_t = 0.0

        # locked-song state
        self._model: _SongModel | None = None
        self._model_err_id = ""        # song we failed to model (log once)
        self._prev_song_id = ""        # for adjacent-song plan divergence
        self._tl_conf = 0.0
        self._tl_pos_beats = -1.0
        self._tl_bars_to_drop = -1.0
        self._tl_next_event = ""
        self._tl_next_event_beats = -1.0
        self._tl_level = 0
        self._tl_section = ""          # plan section at pos (locked, conf>=0.7)
        self._tl_look = ""             # plan section's declared steady look
        self._tl_period = 0.5          # last library-octave beat period (s)

        # profile (locked vibe, else the crude live guess with a dwell)
        self._profile = profiles.get(profiles.DEFAULT_PROFILE)
        self._prof_want = profiles.DEFAULT_PROFILE
        self._prof_want_since = now
        self._prof_dwell_s = float(getattr(cfg, "PROFILE_GUESS_DWELL_S", 3.0))

        # ceremony machine (counters/timestamps, never one-frame flags)
        self._cer_drop_beat: int | None = None   # armed drop (plan beat index)
        self._cer_level = 0            # level at arm, degrade-only after
        self._cer_stage = ""           # ""|trench|strip|converge|blinks|gasp|abort
        self._cer_confirm_checked = False
        self._cer_confirmed = False    # fingerprint re-confirmed at -4 bars
        self._cer_gasp_on = False
        self._cer_slam_t = 0.0         # scheduled slam instant (0 = not yet)
        self._cer_rearm_block_t = 0.0  # no re-arm until then (post-abort)
        # v4.3 (CHOREOGRAPHY 10.1): the convergence's reveal ring. Level >= 2
        # ceremonies alternate a plain FOCUS convergence with one that DIPS
        # to the apron on the way in; the ring counts ARMED ceremonies so
        # the alternation is a property of the night, not of one song.
        self._cer_ring = 0
        self._cer_pose = ""            # published as frame.ceremony_pose
        self._consumed_drops: set = set()
        self._drop_suppress_t0 = 0.0   # analyzer-drop suppression window
        self._drop_suppress_t1 = 0.0   #   around a scheduled slam
        self._slam_fired_t = 0.0       # last SCHEDULED slam that actually
        #                                fired: its whole envelope owns the
        #                                drop, so late reactive echoes are
        #                                suppressed past the fixed window too
        self._room_dim = 1.0
        self._abort_from = 1.0
        self._abort_t0 = 0.0
        self._abort_bar_s = 2.0

        # variety engine (session ring buffers + priced novelty budget)
        self._budget = _NoveltyBudget()
        self._gasp_song_id = ""
        self._gasp_song_spent = 0
        self._palette_ring: list = []  # last 3 palette names (no repeats)
        self._palette_pool: tuple = () # LOCKED: the plan's palette family —
        #                                rotation picks inside it (punch B)
        self._reveal_ring: list = []   # cycle all 4 reveals before repeating
        # v4.2 (CHOREOGRAPHY 9.5/9.6): the HIT-VARIANT ring — every full
        # drop wears the next of the four hits (wall/down/scatter/cross)
        # until all four have been seen; the ride-out variant cycles WITH
        # it on the surface. The deck offset is the opening-block rule:
        # two consecutive drops on the SAME arc may not open on the same
        # block family, so the deck rotates one row per same-arc drop.
        self._hit_ring: list = []
        self._hit_cur = ""
        self._deck_off = 0
        self._deck_last_arc = ""
        self._seen_section_idx = -2    # -2 = unprimed (adopt, don't fire)
        self._moments_done: set = set()
        self._outro_rotated: set = set()
        self._last_moment_beat = -1e9
        self._moment = ""
        self._moment_t0 = 0.0
        self._moment_until = 0.0

        # room-level strobe budget (SONGBRAIN 5; deviation 28 closed): billed
        # against the LOCKED song's plan/profile budget, published as
        # frame.strobe_budget_left. -1 when no song identity exists.
        self._strobe_used = 0.0
        self._strobe_song = ""
        self._strobe_left = -1.0

        # drop envelope, latched at each drop so a profile change mid-tail
        # cannot reshape an envelope already in flight
        self._env_hit = self._hit_s
        self._env_burst = self._burst_s
        self._env_slevel = 0.0
        self._env_tail = max(0.0, self._tail_s - self._burst_s)
        self._env_sustain_end_age: float | None = None
        self._env_collapse_since = 0.0

        # ── v4 drop arcs + steady-state variety (CHOREOGRAPHY 8.3/8.4;
        # RC + RD annexes). Config through getattr with contract defaults —
        # the TEAM A block in config.py is optional, and DROP_ARCS_ENABLED
        # False (or an empty profile arc_cycle) keeps drop_arc == '' with
        # every arc field at its frozen default: the v3 machine exactly.
        self._arc_enabled = bool(getattr(cfg, "DROP_ARCS_ENABLED", True))
        self._arc_block_bars = max(1, int(getattr(cfg, "DROP_ARC_BLOCK_BARS", 8)))
        self._sustain_hold_loud = float(getattr(cfg, "SUSTAIN_HOLD_LOUD", 0.45))
        self._sustain_hold_grace = float(getattr(cfg, "SUSTAIN_HOLD_GRACE_S", 1.5))
        self._sustain_max_bars = float(getattr(cfg, "SUSTAIN_MAX_BARS", 48))
        self._promote_loud = float(getattr(cfg, "SUSTAIN_PROMOTE_LOUD", 0.55))
        self._promote_level = _clip01(float(getattr(cfg, "SUSTAIN_PROMOTE_LEVEL", 0.6)))
        self._bigdrop_debounce = float(getattr(cfg, "BIGDROP_DEBOUNCE_S", 2.0))
        self._bigdrop_extend_bars = float(getattr(cfg, "BIGDROP_EXTEND_BARS", 16))
        self._second_wind_bars = float(getattr(cfg, "SECOND_WIND_BARS", 32))
        self._peak_enter = float(getattr(cfg, "LOOK_PEAK_ENTER", 0.70))
        self._peak_exit = float(getattr(cfg, "LOOK_PEAK_EXIT", 0.58))
        self._reslam_min_bars = float(getattr(cfg, "RESLAM_MIN_BARS", 8))
        # Graduated response (plan option (e)): the confidence a reactive drop
        # must carry to earn the full path. Unset (or the head disabled) leaves
        # every reactive drop at conf 0.0, which is never soft — v3 exactly.
        self._arc_conf = float(getattr(cfg, "NN_DROP_ARC_THRESHOLD", 0.995)
                               or 0.995)
        self._fallback_beats = 4.0 * float(getattr(cfg, "MOMENT_FALLBACK_BARS", 8))

        # arc state (thread-owned; the block clock inside burst+sustain)
        self._arc_id = ""              # active arc ('' = layer inert)
        self._arc_escalation = 0
        self._arc_finale = False       # last planned drop: "everything" cell
        self._arc_beats = 0.0          # beats since the slam (grid-integrated)
        self._arc_wall_period = 0.5    # latched beat period: the 8x-bar wall
        #                                timer when the grid is untrusted
        self._arc_section_bars = -1.0  # known section length (-1 = open)
        self._arc_fill = 0.0           # this tick's FILL position 0..1
        self._arc_last = ""            # session ring: never same arc twice
        self._arc_drop_n = 0           # unplanned-drop escalation ladder
        self._arc_fresh = False        # set by _arc_begin; _update_arc skips
        #                                one advance so the birth tick is not
        #                                counted twice (boundary exactness)
        self._env_hold_since = 0.0     # loudness-hold grace timer (RC rec 4)
        self._drop_soft = False        # this envelope is a SOFT impact: no
        #                                plateau, and _update_sustain may not
        #                                promote it into one
        self._env_slevel_full = 0.0    # the plateau a soft impact would have
        #                                had, latched for a possible upgrade
        self._drop_conf = 0.0          # the head's confidence in the live drop,
        #                                re-read every tick while it ripens

        self._steady_hot = False       # groove<->peak hysteresis state (RD R2a)
        self._second_wind = False      # RC rec 6: paired drops keep PEAK
        self._prev_drop_phase = "none"
        self._cur_drop_phase = "none"  # this tick's phase, for _update_look
        self._bigdrop_accept_t = -1e9  # debounce anchor (wall-clock gate)
        self._bigdrop_req_t = 0.0      # pending request (tick thread consumes)
        self._bigdrop_fire_pending = False
        self._fallback_mark = None     # pos_beats the fallback clock counts from
        self._fallback_flip = False    # alternate call_response / room_wave
        self._ride_ok = None           # dmx registry carries "drop_ride"
        #                                (resolved lazily once, like the
        #                                override validators)

        # ── v4.1 laser HERO scheduling (CHOREOGRAPHY 8.5; RB M3/H2 +
        # M10/H3). The heroes are deliberately in NO auto ring: the
        # Director casts them — scissor for one designated peak phrase in
        # every LASER_HERO_PHRASE_EVERY (novelty-priced, supporting cast
        # dimmed: movers WALL 0.15 via the scissor_hero moment, ceiling
        # 40% via the room factor below), pillars over the deep ring
        # <= 1/night. Locked-only: the hero slots are a planned-show
        # feature, so the unlocked room stays the v2/v3 reactive show.
        self._hero_cue = ""            # Director-cast hero cue ("" = ring)
        self._hero_room = 1.0          # supporting-cast ceiling factor
        self._hero_phrase = -1         # phrase the scissor hero armed on
        self._hero_owed_until = -1     # carry-forward deadline (phrase index):
                                       # a designated hero phrase consumed by a
                                       # drop/ceremony/trench rolls to the next
                                       # QUIET peak phrase within one cycle —
                                       # without this, drop-dense genres starve
                                       # the hero entirely (wave-3 gate finding:
                                       # ~1.4/h effective vs the 6/h intent).
        self._hero_every = max(2, int(getattr(cfg,
                                              "LASER_HERO_PHRASE_EVERY", 4)))
        self._scissor_per_hour = max(1, int(getattr(cfg,
                                                    "SCISSOR_HERO_PER_HOUR",
                                                    6)))
        self._scissor_room = _clip01(float(getattr(
            cfg, "SCISSOR_HERO_CEILING_DIM", 0.4)))
        self._pillars_arc_min = float(getattr(cfg,
                                              "PILLARS_MIN_NIGHT_ARC", 0.5))

        # ── v4 BUSK override layer (BUSKING §1). Operator state, guarded by
        # _lock and read LIVE by busk_state()/snapshot_live — a pad's LED and
        # the browser's pad must never disagree with each other or lag the
        # press that lit them (RE risk 5: split brain).
        self._busk_on = bool(getattr(cfg, "BUSK_ENABLED", True))
        self._deadman_s = max(0.05, float(
            getattr(cfg, "BUSK_DEADMAN_MS", 500)) / 1000.0)
        self._keepalive_hz = float(getattr(cfg, "BUSK_KEEPALIVE_HZ", 5.0))
        self._gasp_beats = max(0.25, float(getattr(cfg, "BUSK_GASP_BEATS", 1.0)))
        self._gasp_gap_s = max(0.0, float(getattr(cfg, "BUSK_GASP_MIN_GAP_S",
                                                  1.5)))
        self._dim_lo = _clip01(float(getattr(cfg, "BUSK_DIM_MIN", 0.0)))
        self._dim_hi = _clip01(float(getattr(cfg, "BUSK_DIM_MAX", 1.0)))
        self._srate_lo = max(0.0, float(getattr(cfg, "BUSK_STROBE_RATE_MIN", 0.0)))
        self._srate_hi = max(self._srate_lo,
                             float(getattr(cfg, "BUSK_STROBE_RATE_MAX", 1.0)))
        self._speed_lo = max(0.01, float(getattr(cfg, "BUSK_SPEED_MIN", 0.25)))
        self._speed_hi = max(self._speed_lo,
                             float(getattr(cfg, "BUSK_SPEED_MAX", 2.0)))
        self._moment_quant_beats = max(0.0, float(
            getattr(cfg, "BUSK_MOMENT_QUANT_BEATS", 1.0)))
        self._seq_arcs = {int(k): str(v) for k, v in
                          (getattr(cfg, "BUSK_DROP_SEQ_ARCS", {}) or {}).items()}
        # name -> {"t0": press, "ping": last keepalive, "source": who}
        self._held: dict = {}
        self._pose = ""
        self._dims = {"movers": 1.0, "lasers": 1.0, "ceiling": 1.0,
                      "triangle": 1.0}
        self._strobe_rate = 1.0
        self._motion_scale = 1.0
        self._led_override: str | None = None
        self._busk_room = 1.0          # this tick's dark-carrier room factor
        self._busk_gasp_arm = 0.0      # a press waiting for its beat (0 = none)
        self._busk_gasp_t0 = 0.0       # last gasp fired (the re-arm gate)
        self._busk_seq = 0             # last drop sequence fired (pad truth)
        self._busk_drop_req: list = [] # (seq, arc) pending on the tick thread
        self._busk_fire_pending = False
        self._arc_want = ""            # arc the NEXT latch must use ('' = cycle)
        self._busk_moment_q: tuple | None = None   # (name, bars) awaiting its
        #                                            quantization boundary
        self._apron_ok = None          # dmx.fixtures.apron_available(), lazy

        # ── v4.3 JAM layer (BUSKING §5). Intake state is guarded by _lock
        # (taps land on FastAPI threads); the derived render state below the
        # conductor is tick-thread-owned and published through the frame.
        self._jam = JamConductor(tol_s=max(0.0, float(
            getattr(cfg, "JAM_ECHO_TOL_MS", 80)) / 1000.0))
        self._jam_hold_s = max(0.05, float(
            getattr(cfg, "JAM_HOLD_MS", 150)) / 1000.0)
        self._jam_flash_s = max(0.05, float(
            getattr(cfg, "JAM_FLASH_MS", 150)) / 1000.0)
        self._jam_solo_dim = _clip01(float(getattr(cfg, "JAM_SOLO_DIM", 0.3)))
        self._jam_slam_per = max(1, int(getattr(cfg, "JAM_SLAM_PER_10MIN", 6)))
        self._jam_room_per = max(1, int(getattr(cfg, "JAM_ROOM_PER_10MIN",
                                                 12)))
        self._jam_fx_pend: list = []   # (qt, key): fixture flashes awaiting
        #                                their quantized grid instant
        self._jam_flashes: list = []   # (qt, keys, white): fired windows
        self._floor_solo = False       # the r6 floor-solo TOGGLE (a pin)
        self._jam_last_alt = 0
        # tick-derived (published; benign cross-thread reads):
        self._jam_pose = ""            # the held altitude's pose form
        self._jam_synth: tuple = ()    # synthesized carriers (blinder/strobe
        #                                for jam 7/8 holds — same renderers,
        #                                same budget, zero new wiring)
        self._jam_solo_now: tuple = () # solo keys right now
        self._jam_echo_on = False

        # ── TIMECODE (TIMECODE.md; show/timecode.py owns the file format,
        # the anchor evidence and the cue policy — this block is the LAYER
        # over songlock's states plus the sink the player conducts through).
        # With no show file registered every field below stays frozen and
        # _update_timecode returns the raw view untouched: the v4.3 show,
        # frame for frame. That is the fallback doctrine, unchanged.
        self._tc_enabled = bool(getattr(cfg, "TIMECODE_ENABLED", True))
        self._tc_shows: tuple = ()     # registered TimecodeShow objects
        self._tc_state = ""            # "" | "REFINING" | "LOCKED_HARD"
        self._tc_show = None           # the show file we are tracking
        self._tc_player = None         # show.timecode.TimecodePlayer
        # ── v2.0 (RL-BRIEF L1 + §4.5) ─────────────────────────────────
        self._tc_excl = False          # authority `exclusive` is CONDUCTING
        self._excl_cast = ()           # (mover, laser, led) frozen at lock:
                                       #   under exclusive the rings do not
                                       #   rotate, so the published auto cast
                                       #   is whatever the room was wearing
                                       #   when the author took the clock
        self._accents = []             # per-surface accent lanes:
                                       #   [surface, name, t0, until]
        self._tc_laser_state = {"L": {}, "R": {}}   # the statement in force
        self._tc_steps = 0             # expanded steps dispatched this show
        self._tc_gate_refused = 0      # gate steps a strobe grant refused
                                       #   at DISPATCH (a log line: the
                                       #   Director does not render lasers)
        self._tc_gate_stat0 = None     # dmx.laser_authored.STATS baseline at
                                       #   the hard lock, so the frame can
                                       #   publish the RENDERING layer's own
                                       #   refusal count per show
        self._tc_gate_pub = 0          # ... that number, published
        self._tc_matcher = None        # show.timecode.AnchorMatcher
        self._tc_bands = tc.LiveBands(
            seconds=float(getattr(cfg, "TIMECODE_BAND_BUFFER_S", 10.0)),
            rate_hz=float(self._fps))
        self._tc_song = ""             # song_id the hard lock belongs to
        self._tc_title = ""
        self._tc_pos0 = 0.0            # position (show seconds) at _tc_t0
        self._tc_t0 = 0.0              # wall anchor of the hard clock
        self._tc_off = 0.0             # REFINING: correction on view.pos_s
        self._tc_anchor_i = 0          # next anchor to score
        self._tc_anchor_done = 0       # v1.5: anchors already ANSWERED. The
                                       #   retro selection may reach back
                                       #   into the ring but never past this
        self._tc_pending = False       # that anchor is waiting for its
        self._tc_pending_res = None    #   re-seed window to fill
        self._tc_model = False         # we installed the song model below
        self._tc_confirms = 0          # consecutive confirms (confirm_n arms)
        self._tc_last_confirm_t = 0.0
        self._tc_last_result = None    # AnchorResult, for the dashboard
        self._tc_nudge_total = 0.0     # accumulated micro nudges (seconds)
        self._tc_reseeds = 0
        self._tc_gone_t = 0.0           # when the followed song went missing
        self._tc_rate = 1.0
        self._tc_silent_since = 0.0
        self._tc_period = 0.0          # the authored grid's beat period
        self._tc_hard_t0 = 0.0         # wall time LOCKED_HARD was entered
        self._tc_release_req = ""      # cross-thread exit request (why)
        self._tc_block_song = ""       # a song that just exited, and until
        self._tc_block_until = 0.0     #   when it may not re-arm
        self._tc_cooldown = float(getattr(cfg, "TIMECODE_REARM_COOLDOWN_S",
                                          30.0))
        self._tc_preview_q = None      # (show, t) queued by the REST thread
        self._tc_busk_warned = False
        self._tc_whynot = None         # v1.3: why a confidently-locked song
        self._tc_whynot_song = ""      #   matched NO show file (once/song)
        # v1.5: what the TRACKER is naming while the hard lock conducts
        # something else. An observation, never a decision — see
        # _tc_note_disagreement.
        self._tc_dis_song = ""
        self._tc_dis_title = ""
        self._tc_dis_state = ""
        self._tc_dis_conf = 0.0
        self._tc_dis_pos = -1.0
        self._tc_dis_since = 0.0
        self._tc_dis_held = 0.0
        self._tc_dis_log_t = 0.0       # rate limit on the two log lines
        self._tc_dis_min = max(0.0, float(getattr(cfg, "TIMECODE_DISAGREE_S",
                                                  3.0)))
        self._tc_retro = bool(getattr(cfg, "TIMECODE_RETRO_CONFIRM", True))
        self._tc_conf = _clip01(float(getattr(cfg, "TIMECODE_LOCK_CONF", 0.98)))
        self._tc_nudge_max = max(0.0, float(
            getattr(cfg, "TIMECODE_NUDGE_MAX_MS", 20.0)) / 1000.0)
        self._tc_end_grace = float(getattr(cfg, "TIMECODE_END_GRACE_S", 8.0))
        self._tc_silence_exit = float(getattr(cfg, "TIMECODE_SILENCE_EXIT_S",
                                              10.0))
        self._tc_min_conf = _clip01(float(getattr(cfg, "TIMECODE_REFINE_MIN_CONF",
                                                  0.5)))
        # How long an unanswerable anchor is held before it is given up on:
        # the re-seed window plus its own patch, i.e. exactly the time it
        # takes for "the audio has not been played yet" to stop being true.
        self._tc_wait_s = float(getattr(cfg, "TIMECODE_RESEED_WINDOW_S",
                                        3.5)) + 1.0

        # Publish a sane frame before the thread starts so a consumer that
        # polls early never has to handle None.
        spec = LOOKS[self._look]
        self._frame = ShowFrame(
            t=now,
            look=self._look, look_since=self._look_since,
            palette=self._palette,
            mover_program=spec.mover_at(0), laser_cue=spec.laser_at(0),
            mode=self._mode, laser_armed=self._laser_armed,
            grand_master=self._grand_master,
        )
        log.info("Director ready: %d Hz, phrase = %d bars, drop env %.2f/%.2f/%.2f s",
                 self._fps, self._phrase_bars, self._hit_s, self._burst_s, self._tail_s)

    # ── Consumer API ──────────────────────────────────────────────────
    def snapshot(self) -> ShowFrame:
        """The most recently published frame. Frozen — hold it as long as you
        like; the next tick builds a new one instead of mutating this.

        Staleness: this is the LAST PUBLISHED frame, not a live read of the
        Director's fields. The operator setters (set_mode, the overrides,
        set_grand_master, set_blackout, …) mutate thread-owned state; the
        change only becomes visible here once the next tick publishes — up to
        one tick period (1/fps) later. That is deliberate: consumers get a
        self-consistent frame rather than a mix of old and new fields. Callers
        that must echo an operator action back immediately (the /show/* HTTP
        replies) are accepting that one-tick lag, not reading it live.
        """
        with self._lock:
            return self._frame

    def snapshot_live(self) -> ShowFrame:
        """The last published frame with the OPERATOR-owned fields read live.

        snapshot() is up to one tick (1/fps) stale by design; that is fine
        for renderers but not for the /show/* HTTP replies, which are built
        in the same call stack as the setter they acknowledge. A pre-command
        echo there makes the WS-down dashboard report every successful
        command as REJECTED — and a fresh PANIC as UNCONFIRMED over a rig
        that is already dark. Only the operator-owned fields are overlaid;
        the musical fields keep the published frame's self-consistency."""
        with self._lock:
            f = self._frame
            forced_look = self._forced_look
            forced_pal = self._forced_palette
            arc = self._night_arc_override
            # The busk layer is operator state too: a pad's own echo must
            # show the press, or every held momentary reads as REJECTED on
            # the WS-down path (and the APC's LED lights a tick late).
            held = tuple(sorted(self._held))
            room_dim = _clip01(f.room_dim
                               * (0.0 if "blackout" in held else 1.0))
            return replace(
                f,
                mode=self._mode,
                mover_override=self._mover_override,
                laser_override=self._laser_override,
                laser_armed=self._laser_armed,
                operator_master=self._grand_master,
                grand_master=_clip01(self._grand_master * room_dim),
                room_dim=room_dim,
                blackout=self._blackout,
                look=forced_look if forced_look is not None else f.look,
                palette=forced_pal if forced_pal is not None else f.palette,
                night_arc=arc if arc is not None else f.night_arc,
                led_override=self._led_override,
                led_program=self._led_override or f.led_program,
                pose=self._pose,
                busk_hold=held,
                dim_movers=self._dims["movers"],
                dim_lasers=self._dims["lasers"],
                dim_ceiling=self._dims["ceiling"],
                dim_triangle=self._dims["triangle"],
                strobe_rate=self._strobe_rate,
                motion_scale=self._motion_scale,
            )

    def has_songlock(self) -> bool:
        """True when a SongLock provider is attached. Published to the
        dashboard as `songlock` so a server with the layer off (the
        SONGLOCK_ENABLED big red switch) takes the NOW PLAYING strip with it
        instead of rendering a permanently-LOST readout (SHOW.md §5.2: 'no
        strip means no song brain')."""
        return self._songlock is not None

    def stop(self) -> None:
        self._stopping.set()

    # ── Operator API (called from FastAPI handler threads) ────────────
    def set_mode(self, mode: str) -> bool:
        """auto/manual. MANUAL takes BOTH layers — movers AND lasers.

        Entering it with nothing pinned would otherwise mean "movers jump to
        whatever manual scene was last selected, lasers go dark", i.e. the room
        changes at the exact moment the operator asked to freeze it. So pin the
        auto choices that are already on the rig; from there every change is
        the operator's. Leaving manual hands back only what WE pinned — an
        override the operator set by hand survives, because clicking a chip has
        always meant "hold this until I clear it"."""
        if mode not in ("auto", "manual"):
            log.warning("Director: unknown mode %r", mode)
            return False
        with self._lock:
            self._mode = mode
            if mode == "manual":
                f = self._frame
                if self._mover_override is None:
                    self._mover_override = f.mover_program
                    self._mover_pin_auto = True
                if self._laser_override is None:
                    self._laser_override = f.laser_cue
                    self._laser_pin_auto = True
            else:
                if self._mover_pin_auto:
                    self._mover_override = None
                    self._mover_pin_auto = False
                if self._laser_pin_auto:
                    self._laser_override = None
                    self._laser_pin_auto = False
            pinned = (self._mover_override, self._laser_override)
        log.info("Show mode -> %s (movers %s, lasers %s)", mode,
                 pinned[0] or "auto", pinned[1] or "auto")
        return True

    def set_mover_override(self, scene: str | None) -> bool:
        if scene is None:
            with self._lock:
                self._mover_override = None
                self._mover_pin_auto = False
            log.info("Mover override -> auto")
            return True
        known = _mover_names()
        if known and scene not in known:
            log.warning("Director: unknown mover scene/program %r", scene)
            return False
        if not known:
            log.warning("Director: mover registries unavailable; accepting %r "
                        "unvalidated", scene)
        with self._lock:
            self._mover_override = scene
            self._mover_pin_auto = False      # the operator owns it now
        log.info("Mover override -> %s", scene)
        return True

    def set_laser_override(self, cue: str | None) -> bool:
        if cue is None:
            with self._lock:
                self._laser_override = None
                self._laser_pin_auto = False
            log.info("Laser override -> auto")
            return True
        known = _laser_names()
        if known and cue not in known:
            log.warning("Director: unknown laser cue %r", cue)
            return False
        if not known:
            log.warning("Director: laser registry unavailable; accepting %r "
                        "unvalidated", cue)
        with self._lock:
            self._laser_override = cue
            self._laser_pin_auto = False      # the operator owns it now
        log.info("Laser override -> %s", cue)
        return True

    def arm_lasers(self, armed: bool) -> None:
        """Operator intent only — the fixture gate still has the last word.

        Arming is REFUSED while the blackout latch is held. Behind a blackout
        the fixture gate keeps CH1 at 0, so an arm click there changes nothing
        on the wire and everything about the next RESUME: emission would start
        within one DMX frame of lifting the latch, from a click made minutes
        earlier for a different reason. Disarming is never refused."""
        with self._lock:
            if armed and self._blackout:
                log.warning("LASER ARM REFUSED: blackout latched "
                            "(resume first, then arm)")
                return
            self._laser_armed = bool(armed)
        log.warning("LASERS %s", "ARMED" if armed else "disarmed")

    def set_master(self, v: float) -> None:
        try:
            level = _clip01(float(v))
        except (TypeError, ValueError):
            log.warning("Director: bad master value %r", v)
            return
        with self._lock:
            self._grand_master = level
        log.debug("Grand master -> %.2f", level)

    def panic(self) -> None:
        """Everything dark, lasers disarmed. The one button that always works."""
        with self._lock:
            self._blackout = True
            self._laser_armed = False
        # TIMECODE §2: panic is one of the hard lock's four exits. The
        # request is consumed on the tick thread (which is also what hands
        # the show's pins back), so PANIC never writes render state from a
        # FastAPI thread — it only ever adds darkness.
        self.timecode_release("panic")
        log.warning("PANIC: blackout latched, lasers disarmed")

    def resume(self) -> None:
        """Lift the blackout. Lasers stay disarmed — re-arming is deliberate.

        The disarm is re-asserted here rather than merely inherited from
        panic(): the dashboard, SHOW.md and this docstring all promise RESUME
        leaves the lasers dark, and a promise that depends on nothing having
        touched the flag in between is not a promise. arm_lasers() already
        refuses while the latch is held; this is the belt to that pair of
        braces."""
        with self._lock:
            self._blackout = False
            self._laser_armed = False
        log.warning("Blackout released (lasers still disarmed)")

    def force_look(self, look: str | None) -> bool:
        if look is not None and look not in LOOKS:
            log.warning("Director: unknown look %r", look)
            return False
        with self._lock:
            self._forced_look = look
        log.info("Look pinned -> %s", look if look else "auto")
        return True

    def force_palette(self, name: str | None) -> bool:
        if name is not None and name not in palettes.PALETTES:
            log.warning("Director: unknown palette %r", name)
            return False
        with self._lock:
            self._forced_palette = name
        log.info("Palette pinned -> %s", name if name else "auto")
        return True

    def register_manual_drop(self) -> None:
        """Operator hit the drop button — same timeline as an analyzer drop, so
        one envelope still drives the whole room."""
        with self._lock:
            self._manual_drop_t = time.perf_counter()

    def big_drop(self, now: float | None = None) -> dict:
        """BIG DROP (CHOREOGRAPHY 8.3; RC rec 5) — the operator's escalation
        button. Called from FastAPI/WS threads; the actual work happens on
        the next tick (thread-owned state), like every other operator intent.

        During a live envelope: +BIGDROP_EXTEND_BARS of sustain, escalation
        +1 (clamped), an immediate SWITCH arrival. Outside a drop: the full
        drop path through the manual-drop machinery (the D-key contract:
        absorbs ceremonies, full-bright hit, one envelope for the room),
        escalation starting at 1, arc = next in the session cycle, sustain
        latched open-ended under the loudness-hold. Debounced 2 s on the
        wall clock. It never buys strobe the profile refused (the budget
        clamps escalation) and never arms a gasp (gasp stays ceremony-gated
        — this path touches none of that machinery)."""
        if now is None:
            now = time.perf_counter()
        with self._lock:
            if now - self._bigdrop_accept_t < self._bigdrop_debounce:
                return {"ok": False, "action": "debounced",
                        "error": "big drop debounced (%.1f s)"
                                 % self._bigdrop_debounce}
            self._bigdrop_accept_t = now
            self._bigdrop_req_t = now
            phase = self._frame.drop_phase
        action = "extend" if phase != "none" else "fire"
        log.warning("BIG DROP requested (%s path)", action)
        return {"ok": True, "action": action}

    # ── SongBrain wiring (SONGBRAIN 3) ────────────────────────────────
    def attach_songlock(self, provider) -> None:
        """Attach the SongLock provider: any object with `view(now) ->
        SongLockView | None`. Called once from main() before start(); the
        Director polls it every tick and treats every failure as "no lock",
        so a dead SongLock thread degrades to v2 instead of taking the show
        down."""
        self._songlock = provider
        log.info("SongLock attached to the Director.")

    def set_active_effect(self, name) -> None:
        """EffectRunner reports its active effect here. The only consumer is
        the ceremony gate: no ceremony (and above all no gasp) may be
        scheduled while `wled_builtin` runs the ceiling — panic/grand-master
        cannot black that mode out, so a room-wide dark gesture would leave
        the largest surface dancing (R4 risk)."""
        self._active_effect = str(name or "")

    def set_night_arc(self, v) -> bool:
        """Operator override for the night-arc scalar. None (or "auto")
        returns it to the wall clock."""
        if v is None:
            self._night_arc_override = None
            log.info("Night arc -> auto (wall clock)")
            return True
        try:
            level = _clip01(float(v))
        except (TypeError, ValueError):
            log.warning("Director: bad night arc value %r", v)
            return False
        self._night_arc_override = level
        log.info("Night arc -> %.2f (operator)", level)
        return True

    # ══════════════════════════════════════════════════════════════════
    # v4 BUSK override layer (BUSKING.md §1) — the operator's manual show.
    #
    # Doctrine (BUSKING §3): busking is an OVERRIDE LAYER over this
    # Director through the SAME authority path the dashboard uses. Every
    # method below is called from soundserver's dispatch_command and from
    # nowhere else, so the browser, the REST adapters and the APC bridge
    # are one authority with one published truth (busk_state) — the split
    # brain RE risk 5 warns about is structurally impossible.
    #
    # Nothing here can violate a safety gate: momentaries are hold-only
    # with a server-side dead-man, strobe-class holds spend the same
    # budget auto does, the APRON refuses while the zone is uncalibrated,
    # PANIC is not reachable from this layer at all, and every dark
    # carrier rides room_dim — the mechanism panic outranks by
    # construction.
    # ══════════════════════════════════════════════════════════════════
    @staticmethod
    def _norm(name) -> str:
        return str(name or "").strip().lower().replace("-", "_")

    def _apron_available(self) -> bool:
        """Is the down-tilt zone calibrated AND enabled? Resolved lazily
        once (dmx is an optional layer here, same doctrine as
        _mover_names). False keeps every APRON gesture refused, which is
        exactly how CHOREOGRAPHY 8.6 ships it."""
        if self._apron_ok is None:
            try:
                from dmx.fixtures import apron_available
                self._apron_ok = bool(apron_available())
            except Exception:  # noqa: BLE001 - no DMX layer = no apron
                self._apron_ok = False
        return bool(self._apron_ok)

    def _busk_reply(self, ok: bool, error: str = "", **extra) -> dict:
        r = {"ok": bool(ok), "error": str(error), "busk": self.busk_state()}
        r.update(extra)
        return r

    # ── Momentaries (BUSKING §1.3) ────────────────────────────────────
    def momentary(self, name, on, now: float | None = None,
                  source: str = "", press: bool | None = None) -> dict:
        """Hold a momentary carrier, or release it. `on=True` is BOTH the
        press and the keepalive: clients ping at BUSK_KEEPALIVE_HZ while
        the pad is down and the dead-man releases anything that stops
        pinging (BUSK_DEADMAN_MS). That is the mechanism — the client's
        own pointerup/note-off is defence in depth, not the guarantee.

        `press` disambiguates the two on the wire: True = the operator's
        physical press (edge actions may fire), False = a keepalive (NEVER
        an edge, even if the dead-man raced the ping and dropped the hold
        — the ping silently re-establishes it instead of re-firing BIG
        DROP or re-arming the gasp), None = a legacy client that does not
        mark its pings (the old fresh-is-a-press behaviour stands).

        Never latchable: there is no code path that leaves a carrier held
        without a live keepalive, which is the whole safety argument for
        exposing a strobe and a blackout to a pad at all."""
        if now is None:
            now = time.perf_counter()
        key = self._norm(name)
        key = _MOMENTARY_ALIASES.get(key, key)
        if not self._busk_on:
            return self._busk_reply(False, "busking disabled", name=key)
        if key not in MOMENTARY_NAMES:
            return self._busk_reply(False, "unknown momentary %r" % name,
                                    name=key)
        if not on:
            with self._lock:
                gone = self._held.pop(key, None)
                if key == "gasp":
                    self._busk_gasp_arm = 0.0
            if gone is not None:
                log.info("Momentary %s released (%s)", key,
                         gone.get("source") or "operator")
            return self._busk_reply(True, name=key, on=False)
        # ── press / keepalive ─────────────────────────────────────────
        if key == "apron" and not self._apron_available():
            return self._busk_reply(False, "apron zone uncalibrated/disabled",
                                    name=key, on=False)
        if key == "gasp" and self._active_effect == "wled_builtin":
            # The same R4 gate the ceremony gasp obeys: panic and the grand
            # master cannot black out WLED's own effect engine, so a
            # room-wide dark gesture would leave the largest surface
            # dancing. A missing gesture, never a wrong one.
            return self._busk_reply(False, "gasp refused: wled_builtin owns "
                                           "the ceiling", name=key, on=False)
        with self._lock:
            fresh = key not in self._held
            # A hold the dead-man popped while the finger never left the pad
            # comes back through its next keepalive — but a keepalive is not
            # a press: re-establishing the CARRIER is safe (blackout goes
            # dark again), re-firing the press-edge ACTIONS is not (a second
            # BIG DROP / a second gasp the operator never asked for).
            edge = fresh and press is not False
            entry = self._held.get(key) or {"t0": now, "source": str(source)}
            entry["ping"] = now
            if fresh:
                entry["t0"] = now
                entry["source"] = str(source)
            self._held[key] = entry
            if key == "gasp" and edge:
                # Armed here, FIRED on the next beat (see _update_busk): a
                # dark beat that lands off the grid reads as a fault.
                self._busk_gasp_arm = now
        if fresh and not edge:
            log.info("Momentary %s re-established by keepalive (the "
                     "dead-man raced the ping); press actions suppressed",
                     key)
        if edge:
            log.info("Momentary %s held (%s)", key, source or "operator")
            if key == "drop":
                # The r1 DROP pad is the BIG DROP under the hold grammar:
                # it fires once on the press and can never latch.
                r = self.big_drop(now)
                return self._busk_reply(bool(r.get("ok")),
                                        str(r.get("error", "")), name=key,
                                        on=True, bigdrop=r.get("action", ""))
        return self._busk_reply(True, name=key, on=True)

    def release_momentaries(self, source: str | None = None,
                            why: str = "") -> list:
        """Release held carriers — all of them, or only one source's.

        Called on WS close and on APC unplug (BUSKING §3: a disconnect
        releases immediately, without waiting out the dead-man). Passing
        the disconnecting surface's own source releases what IT held, so a
        dashboard tab dying does not drop the strobe the APC is holding;
        source=None is the unconditional "everything off" the panic-adjacent
        paths want."""
        with self._lock:
            if source is None:
                names = sorted(self._held)
                self._held.clear()
            else:
                names = sorted(k for k, e in self._held.items()
                               if e.get("source") == source)
                for k in names:
                    self._held.pop(k, None)
            if "gasp" in names:
                self._busk_gasp_arm = 0.0
        if names:
            log.warning("Momentaries released (%s): %s",
                        why or source or "all", ", ".join(names))
        return names

    def held_momentaries(self) -> list:
        with self._lock:
            return sorted(self._held)

    # ── Held pose (BUSKING §1.7) ──────────────────────────────────────
    def set_pose(self, name: str | None) -> bool:
        """Pin a pose under the running program's intensity. None/'auto'
        hands the aim back to the program. APRON is refused while the zone
        is uncalibrated — the same refusal the momentary makes."""
        if not self._busk_on:
            return False
        if name is None:
            with self._lock:
                self._pose = ""
            log.info("Pose -> auto")
            return True
        key = self._norm(name)
        key = _POSE_ALIASES.get(key, key)
        if key not in POSE_NAMES:
            log.warning("Director: unknown pose %r", name)
            return False
        if key == "apron" and not self._apron_available():
            log.warning("POSE APRON REFUSED: zone uncalibrated/disabled")
            return False
        with self._lock:
            self._pose = key
        log.info("Pose pinned -> %s", key)
        return True

    # ── Per-surface dims + levels (BUSKING §1.8/1.9) ──────────────────
    def set_dim(self, surface: str, v) -> bool:
        """Per-surface dim, 0..1. MULTIPLICATIVE under the grand master and
        the ceremony's room_dim — never a second master — so panic still
        wins outright and a ceremony still owns the room."""
        if not self._busk_on:
            return False
        key = self._norm(surface)
        if key not in SHOW_DIM_SURFACES:
            log.warning("Director: unknown dim surface %r", surface)
            return False
        try:
            level = float(v)
        except (TypeError, ValueError):
            log.warning("Director: bad dim value %r", v)
            return False
        level = min(self._dim_hi, max(self._dim_lo, level))
        with self._lock:
            self._dims[key] = level
        log.info("Dim %s -> %.2f", key, level)
        return True

    def set_strobe_rate(self, v) -> bool:
        """Scale AUTHORED strobe rates (BUSKING §1.9). It cannot raise a
        cap: the profile's Hz ceiling, the room's strobe budget and the
        structural 10 Hz house rule all sit underneath and always win."""
        if not self._busk_on:
            return False
        try:
            level = float(v)
        except (TypeError, ValueError):
            log.warning("Director: bad strobe rate %r", v)
            return False
        level = min(self._srate_hi, max(self._srate_lo, level))
        with self._lock:
            self._strobe_rate = level
        log.info("Strobe rate -> %.2f", level)
        return True

    def set_speed(self, v) -> bool:
        """motion_scale multiplier, clamped to the documented 0.25-2.0 band.
        The lit-motion ceilings (CHOREOGRAPHY 8.1) are NOT scaled by it —
        this speeds up authored cadences, it does not buy arc/s."""
        if not self._busk_on:
            return False
        try:
            level = float(v)
        except (TypeError, ValueError):
            log.warning("Director: bad speed %r", v)
            return False
        level = min(self._speed_hi, max(self._speed_lo, level))
        with self._lock:
            self._motion_scale = level
        log.info("Speed -> %.2fx", level)
        return True

    # ── LED ceiling override (BUSKING §1.5) ───────────────────────────
    def set_led_override(self, program: str | None) -> bool:
        """Pin the ceiling's program, exactly the mover/laser grammar:
        None = auto (the look's own ring), a name = held until cleared."""
        if program is None:
            with self._lock:
                self._led_override = None
            log.info("LED override -> auto")
            return True
        name = self._norm(program)
        known = _led_names()
        if known and name not in known:
            log.warning("Director: unknown LED program %r", program)
            return False
        if not known:
            log.warning("Director: LED registry unavailable; accepting %r "
                        "unvalidated", name)
        with self._lock:
            self._led_override = name
        log.info("LED override -> %s", name)
        return True

    # ── Manual moments (BUSKING §1.6) ─────────────────────────────────
    def busk_moment(self, name: str, now: float | None = None) -> dict:
        """Queue a one-shot from the room vocabulary. Quantized to the next
        beat boundary (BUSK_MOMENT_QUANT_BEATS) so a hand-fired moment still
        lands ON something musical, and refused during a live drop envelope —
        afterglow discipline (CHOREOGRAPHY 7.7) is house grammar, not an auto-
        mode convenience.

        Names the surfaces do not know yet (RB's laser moments) are accepted
        and published: every _moment_sync treats an unknown name as neutral
        and self-expires it, so the row is safe to wire before the voices
        land."""
        if now is None:
            now = time.perf_counter()
        if not self._busk_on:
            return self._busk_reply(False, "busking disabled", name=name)
        key = self._norm(name)
        if key not in MOMENT_BARS:
            return self._busk_reply(False, "unknown moment %r" % name,
                                    name=key)
        if self._drop_envelope(now)[0] != "none":
            return self._busk_reply(False, "afterglow: no new gestures during "
                                           "a drop", name=key)
        with self._lock:
            self._busk_moment_q = (key, int(MOMENT_BARS[key]), now)
        return self._busk_reply(True, name=key, queued=True)

    # ── Drop sequences (BUSKING §1.4) ─────────────────────────────────
    def busk_drop(self, seq, now: float | None = None) -> dict:
        """/show/drop/{1..8} and `manual_drop {seq}`.

        seq 1  = the default arc path (the profile's own arc cycle)
        seq 2-5 = the CHOREOGRAPHY 8.3 arcs, per BUSK_DROP_SEQ_ARCS
        seq 6  = BIG DROP (the alias — same debounce, same escalation)
        seq 7-8 = reserved, refused until authored (dark pads)

        Fired outside a drop = the full drop path carrying that arc; fired
        during a live envelope = a SWITCH to that arc at the next block
        boundary. The reply's `action` tells the caller which happened, so
        the LED overlay only fires on a real drop."""
        if now is None:
            now = time.perf_counter()
        if not self._busk_on:
            return self._busk_reply(False, "busking disabled", seq=0)
        try:
            n = int(seq)
        except (TypeError, ValueError):
            return self._busk_reply(False, "bad drop sequence %r" % seq, seq=0)
        if n == 6:
            r = self.big_drop(now)
            if r.get("ok"):
                with self._lock:
                    self._busk_seq = 6
            return self._busk_reply(bool(r.get("ok")), str(r.get("error", "")),
                                    seq=6, action=str(r.get("action", "")))
        if n < 1 or n > 8 or (n >= 7):
            return self._busk_reply(False, "drop sequence %r unauthored" % seq,
                                    seq=0, action="dark")
        arc = self._seq_arcs.get(n, "")
        if arc and arc not in self._ARC_IDS:
            return self._busk_reply(False, "drop sequence %d maps to unknown "
                                           "arc %r" % (n, arc), seq=0)
        with self._lock:
            self._busk_seq = n
            self._busk_drop_req.append((n, arc, now))
            phase = self._frame.drop_phase
        action = "switch" if phase != "none" else "fire"
        log.warning("BUSK DROP seq %d (%s path, arc %s)", n, action,
                    arc or "cycle")
        return self._busk_reply(True, seq=n, action=action)

    # ── v4.3 JAM layer intake (BUSKING §5) ────────────────────────────
    def _quantize16(self, t: float) -> float:
        """Nearest 16th on the live grid (§5.1). With no trusted grid there
        is no boundary to honour and the tap fires as played."""
        lb, per = self._last_beat_t, self._beat_period()
        if not self._beat_reliable or lb <= 0.0 or per <= 0.0:
            return t
        six = per / 4.0
        return lb + round((t - lb) / six) * six

    def _jam_reply(self, ok: bool, error: str = "", **extra) -> dict:
        return self._busk_reply(ok, error, **extra)

    def _jam_press(self, key: str, on, now: float, source: str,
                   press) -> tuple:
        """Shared tap/hold intake for jam + fixture pads. Returns
        (handled_release: bool, tapped: bool). The HOLD grammar is the
        momentary layer's: entries live in _held, keepalives re-ping them,
        the dead-man pops them (a dead-man pop is a hold-release, never a
        tap — taps have real releases inside JAM_HOLD_MS). The third value
        is the PRESS instant — the moment the operator actually played,
        which is what gets quantized (a drummer times the press, not the
        release)."""
        if not on:
            with self._lock:
                gone = self._held.pop(key, None)
            t0 = float(gone.get("t0", now)) if gone is not None else now
            tapped = gone is not None and now - t0 < self._jam_hold_s
            return True, tapped, t0
        with self._lock:
            fresh = key not in self._held
            entry = self._held.get(key) or {"t0": now, "source": str(source)}
            entry["ping"] = now
            if fresh:
                entry["t0"] = now
                entry["source"] = str(source)
                if press is False:
                    # a keepalive racing the dead-man re-establishes the
                    # CARRIER; backdate t0 past the tap window so the next
                    # release can never read as a tap the operator made once
                    entry["t0"] = now - 2.0 * self._jam_hold_s
            self._held[key] = entry
        return False, False, now

    def jam_pad(self, alt, on, now: float | None = None, source: str = "",
                press: bool | None = None) -> dict:
        """r1 JAM ROW (§5.1): TAP = a 16th-quantized orchestrated impact at
        altitude `alt`; HOLD = the altitude's sustained form (dead-man rules
        apply). The tap resolves on RELEASE — that is what makes tap-vs-hold
        a server-side timing decision instead of a surface convention."""
        if now is None:
            now = time.perf_counter()
        if not self._busk_on:
            return self._jam_reply(False, "busking disabled")
        try:
            a = int(alt)
        except (TypeError, ValueError):
            return self._jam_reply(False, "bad jam altitude %r" % (alt,))
        if not 1 <= a <= 8:
            return self._jam_reply(False, "jam altitude out of range %r" % a)
        key = "jam%d" % a
        released, tapped, t0 = self._jam_press(key, on, now, source, press)
        if released:
            if tapped:
                qt = self._quantize16(t0)
                with self._lock:
                    self._jam.tap(qt, a, 4.0 * self._beat_period())
                    self._jam_last_alt = a
                return self._jam_reply(True, alt=a, on=False, tapped=True,
                                       quantized_t=qt)
            return self._jam_reply(True, alt=a, on=False, tapped=False)
        return self._jam_reply(True, alt=a, on=True)

    def jam_fixture(self, name, on, now: float | None = None,
                    source: str = "", press: bool | None = None) -> dict:
        """Per-fixture pads (§5 r4-r6): TAP = a beat-quantized flash pop on
        THAT head (current palette, white on downbeats — the accent path);
        HOLD = solo-hold it lit while the show dims 0.3 around it."""
        if now is None:
            now = time.perf_counter()
        if not self._busk_on:
            return self._jam_reply(False, "busking disabled")
        key = self._norm(name)
        if key not in JAM_FIXTURES:
            return self._jam_reply(False, "unknown fixture %r" % (name,))
        released, tapped, t0 = self._jam_press(key, on, now, source, press)
        if released:
            if tapped:
                qt = self._quantize16(t0)
                with self._lock:
                    self._jam_fx_pend.append((qt, key))
                return self._jam_reply(True, fixture=key, on=False,
                                       tapped=True, quantized_t=qt)
            return self._jam_reply(True, fixture=key, on=False, tapped=False)
        return self._jam_reply(True, fixture=key, on=True)

    def jam_flash(self, name, now: float | None = None) -> dict:
        """A tap-only flash (the r6 floor-line flash pad): quantized to the
        grid like every fixture tap, no hold form."""
        if now is None:
            now = time.perf_counter()
        if not self._busk_on:
            return self._jam_reply(False, "busking disabled")
        key = self._norm(name)
        if key not in JAM_FIXTURES:
            return self._jam_reply(False, "unknown fixture %r" % (name,))
        qt = self._quantize16(now)
        with self._lock:
            self._jam_fx_pend.append((qt, key))
        return self._jam_reply(True, fixture=key, quantized_t=qt)

    def jam_solo(self, name, clear: bool | None = None) -> dict:
        """The r6 floor-solo TOGGLE: a pin, not a hold — TAP pins the floor
        line solo (rest of the room at 0.3), tap again (or SHIFT / clear)
        releases it."""
        if not self._busk_on:
            return self._jam_reply(False, "busking disabled")
        key = self._norm(name)
        if key != "floor":
            return self._jam_reply(False,
                                   "only the floor line has a solo toggle")
        with self._lock:
            self._floor_solo = (False if clear
                                else not self._floor_solo)
        log.info("Floor solo -> %s", "ON" if self._floor_solo else "off")
        return self._jam_reply(True, fixture=key,
                               floor_solo=self._floor_solo)

    def jam_clear(self) -> dict:
        """r2 col8: wipe the echo loop, the teaching buffer and every
        pending jam fire. The floor-solo pin is its own latch and stays."""
        with self._lock:
            self._jam.clear()
            self._jam_fx_pend = []
        self._jam_echo_on = False
        log.info("JAM cleared (echo + teaching buffer)")
        return self._jam_reply(True, cleared=True)

    # ── The published busk block (BUSKING §1.10) ──────────────────────
    def busk_state(self) -> dict:
        """The single LED/pad truth for BOTH surfaces: what is running per
        RF row, what is LATCHED (an operator pin, drawn dashed/blinking),
        what is HELD right now, and the levels. Read live under the lock —
        the published frame is up to one tick stale, and a pad that lights
        a tick after the finger left it reads as a broken surface.

        Built BEFORE any of it is wired to hardware, on purpose (BUSKING
        §1.10): two surfaces rendering from two local states is the exact
        bug the mover_active/mover_program split already fixed once."""
        with self._lock:
            f = self._frame
            held = sorted(self._held)
            pose = self._pose
            dims = dict(self._dims)
            srate, speed = self._strobe_rate, self._motion_scale
            led_ov = self._led_override
            mover_ov, laser_ov = self._mover_override, self._laser_override
            look_ov, pal_ov = self._forced_look, self._forced_palette
            seq = self._busk_seq
            enabled = self._busk_on
            floor_solo = self._floor_solo
            echo = self._jam.echo
            jam_alt = self._jam_last_alt
        pins = {"mover": mover_ov, "laser": laser_ov, "led": led_ov,
                "palette": pal_ov, "look": look_ov, "pose": pose or None,
                "floor_solo": "floor_solo" if floor_solo else None}
        return {
            "enabled": enabled,
            # active per row (RF r1..r8, bottom to top), by NAME — both
            # surfaces light a pad by matching its own name against these.
            "active": {
                "pose": pose,                        # r2 POSE/ZONE
                "palette": f.palette,                # r3 PALETTE
                "led": led_ov or f.led_program,      # r4 LED PROGRAM
                "laser": laser_ov or f.laser_cue,    # r5 LASER CUE
                "mover": mover_ov or f.mover_program,  # r6 MOVER PROGRAM
                "moment": f.moment,                  # r7 MOMENTS
                "drop_seq": ("seq%d" % seq) if seq else "",   # r8 DROP SEQ
            },
            # the operator's PINS, by name: drawn dashed (browser) / blinking
            # (APC). Auto-chosen names live in `active` and are drawn solid.
            "latched": [v for v in pins.values() if v],
            "pins": pins,
            "held": held,                            # r1 FLASH (hold-only)
            "pending": [],                           # server never guesses
            "dim": dims,
            "strobe_rate": round(float(srate), 4),
            "speed": round(float(speed), 4),
            "drop_seq": seq,
            "deadman_ms": int(round(self._deadman_s * 1000.0)),
            "keepalive_hz": round(float(self._keepalive_hz), 3),
            "apron": self._apron_available(),
            # ── v4.3 JAM block (BUSKING §5): the jam layer's LED truth.
            # Its PRESENCE is also the capability signal (apc.mapping's
            # StateView.caps adds "jam" when it sees it).
            "jam": {
                "echo": bool(echo),
                "pattern": len(echo["events"]) if echo else 0,
                "alt": int(jam_alt),
                "hold_ms": int(round(self._jam_hold_s * 1000.0)),
                "solo": list(self._jam_solo_now),
                "floor_solo": bool(floor_solo),
                "fixtures": list(JAM_FIXTURES),
            },
        }

    # ── Frame loop ────────────────────────────────────────────────────
    def _grid_vouches(self, model) -> bool:
        """Does the ARTIFACT stand behind its own beat grid? The live clock's
        confidence asserts grid REGULARITY, never the octave, and the offline
        analysis is the only thing that ever measured the octave at all
        (songbrain/grids.py reconcile_octave). A grid the analysis flagged as
        disputed or octave-suspect — or one that carries no grid block to be
        judged by — never becomes the room's beat."""
        return (model is not None and model.bpm > 0.0
                and not model.grid_disputed
                and model.grid_conf >= self._auth_min_gconf
                and model.octave_conf >= self._auth_min_oconf)

    def _auth_wall(self, model, beat: float) -> float:
        """Wall-clock instant of a LIBRARY beat index, through the live
        (offset, scale) anchor plus the phase nudge. _auth_t0 is re-based to
        `now` every tick, so this stays numerically boring all night."""
        return (self._auth_t0
                + (model.seconds_at(beat) - self._auth_lib0) / self._auth_scale
                + self._auth_phase)

    def _drop_authority(self, why: str) -> None:
        if self._auth_on:
            log.info("Beat authority -> live BeatClock (%s)", why)
        self._auth_on = False
        self._auth_edge = False
        self._auth_beat_i = -1
        self._auth_run = 0
        self._auth_run_sign = 0
        self._auth_bad_t0 = 0.0

    def _anchor_authority(self, model, view, now: float, scale: float) -> None:
        """(Re-)seat the grid on the fingerprint's position. Called on the
        first tick of a lock and whenever the timeline itself moved (a DJ
        needle-drop, a re-lock, SongLock adopting a new occurrence)."""
        self._auth_song = model.song_id
        self._auth_t0 = now
        self._auth_lib0 = float(view.pos_s)
        self._auth_scale = scale
        self._auth_phase = 0.0
        self._auth_beat_i = -1
        self._auth_run = 0
        self._auth_run_sign = 0
        self._auth_bad_t0 = 0.0

    def _update_beat_authority(self, state, now: float, dt: float) -> None:
        """Decide who owns the beat this tick, and — when it is the locked
        song's own grid — map that grid into wall time.

        WHY THIS EXISTS (the user's "spotty BPM/beat lock"): the live
        BeatClock is an envelope tracker. Over the ten cached eval traces it
        holds grid_confidence >= GRID_TRUST for a median 83.5% of a track
        (worst 38.3%, one 29.5 s continuous outage) and, while trusted,
        publishes a wrong tempo octave for up to 22% of frames. Every outage
        freezes the phrase clock, blanks next_beat_t and drops beat_reliable,
        so accents stop and looks stop landing on the music. None of that is a
        bug in the tracker: a filtered breakdown genuinely carries no tempo
        evidence. But when the fingerprint says WHICH song this is and WHERE
        we are in it, the grid is already KNOWN — it was measured offline by
        madmom/beat_this and reconciled for octave. SONGBRAIN's spirit is that
        the locked song knows its own grid, so while the lock is confident the
        artifact's beats ARE the beats and the BeatClock demotes to a phase
        referee. Unlocked, it is the sole authority, exactly as before.

        The mapping is deliberately NOT a per-tick read of view.pos_s: SongLock
        re-solves position about once a second and EMAs it, so the raw position
        steps by tens of ms and would jitter every beat instant derived from
        it. Instead we hold our own (offset, scale) anchor, free-run it on the
        wall clock, and slew it toward the fingerprint at a bounded rate — a
        position error big enough to be a real timeline move (a needle-drop)
        re-anchors instead."""
        view = self._poll_view(now)
        self._view = view                       # the timecode layer reads it
        # TIMECODE (§2/§3) sits between the tracker and everything else: it
        # scores anchors, conducts the authored cue list, and — once
        # LOCKED_HARD — hands back a view of its own. From this line down,
        # the Director consumes ONE view and does not know or care which
        # kind it is; that is what makes the hard lock's three promises
        # (no rivals, no demotion, grid-clock position) hold everywhere at
        # once instead of at a dozen call sites.
        view = self._update_timecode(state, now, dt, view)
        self._view = view                       # _update_timeline reuses it
        model = self._model
        locked = (view is not None
                  and view.state in ("LOCKED", "DRIFTING", "HOLDING")
                  and bool(view.song_id) and float(view.pos_s) >= 0.0)
        # TAKE the beat at min_conf; KEEP it down to keep_conf while it is
        # still the SAME song (hysteresis — see __init__ for the measured
        # famine collapse this prevents). A NEW song must clear the full bar.
        holding_same = (self._auth_on and model is not None
                        and self._auth_song == model.song_id)
        need_conf = self._auth_keep_conf if holding_same else self._auth_min_conf
        if not (self._auth_enabled and locked and model is not None
                and model.song_id == str(view.song_id)
                and _clip01(float(view.conf)) >= need_conf
                and self._grid_vouches(model)):
            self._drop_authority("unlocked" if not locked else "grid not trusted")
            return

        scale = min(2.0, max(0.5, float(view.scale) or 1.0))
        if not self._auth_on or self._auth_song != model.song_id:
            self._anchor_authority(model, view, now, scale)
            self._auth_on = True
            log.info("Beat authority -> timeline grid (%s, %.2f BPM x %.3f)",
                     model.title, model.bpm, scale)
        else:
            # follow the pitch fader slowly, then correct residual position
            a = 1.0 if self._auth_scale_tau <= 0.0 else min(
                1.0, dt / self._auth_scale_tau)
            self._auth_scale += a * (scale - self._auth_scale)
            pred = self._auth_lib0 + self._auth_scale * (now - self._auth_t0)
            err = float(view.pos_s) - pred
            if abs(err) > self._auth_resync_s:
                self._anchor_authority(model, view, now, scale)
                log.info("Beat authority re-anchored (%.2f s timeline jump)", err)
            else:
                step = self._auth_slew * max(0.0, dt)
                self._auth_t0 = now
                self._auth_lib0 = pred + max(-step, min(step, err))

        # ── the grid, in wall time ────────────────────────────────────
        # _auth_t0 == now here, so lib(now - phase) = lib0 - scale*phase.
        lib_now = self._auth_lib0 - self._auth_scale * self._auth_phase
        bf = model.beats_at(lib_now)
        i = math.floor(bf)
        t_prev = self._auth_wall(model, i)
        t_next = self._auth_wall(model, i + 1)
        period = max(1e-3, t_next - t_prev)
        self._auth_period = period
        self._auth_last_t = t_prev
        self._auth_next_t = t_next
        self._auth_phase01 = _clip01((now - t_prev) / period)
        self._auth_beat_in_bar = int((i - model.bar0_beat)
                                     % model.beats_per_bar)
        if self._auth_beat_i < 0 or i < self._auth_beat_i:
            self._auth_edge = False             # prime / re-anchor: no phantom
        else:
            self._auth_edge = i > self._auth_beat_i
        self._auth_beat_i = i
        self._cross_check_live(state, now, dt, period)

    def _cross_check_live(self, state, now: float, dt: float,
                          period: float) -> None:
        """The live clock's remaining job while the timeline owns the beat:
        phase referee. A DJ riding the pitch fader moves the room's beats
        before SongLock's scale catches up, and a systematic fingerprint
        offset shifts the whole grid — both show up as the SAME persistent
        disagreement with a CONFIDENT live clock at the SAME octave (a
        half/double-time live lock is measuring another pulse and gets no
        vote). Persistent means >_auth_nudge_beats beats on the same side;
        the correction is then pulled in at _auth_nudge_rate, never snapped —
        a snap is exactly the flap this whole change exists to remove.

        A confident live tempo that is NEITHER the artifact's nor an octave of
        it is REPORTED and otherwise ignored, and that is a measured decision,
        not laziness. It reads like the signal you would want to hand the beat
        back on — a wrong-repeat lock, or an artifact whose offline grid is
        simply wrong. It is not: across the ten cached eval traces the longest
        continuous non-octave disagreement on songs whose grid is RIGHT runs
        up to 59 s (ben-böhmer, artifact 126 vs a live clock sitting on 150+),
        which is longer than the run on the one song eval_show flags as
        mismatched (14 s). Worse, on that flagged song the kick onsets land on
        the ARTIFACT's grid, not the live clock's (70% inside 60 ms) — the
        live estimator was the wrong one there too. There is no threshold on
        this signal that removes a bad grid without also removing good ones,
        so the artifact's own offline self-assessment (_grid_vouches) stays
        the only thing that can refuse the grid. A live veto needs better
        evidence than the tracker we are replacing — onset alignment against
        the grid, measured over more than ten songs."""
        confident = (state.grid_confidence >= GRID_TRUST and state.bpm > 0.0
                     and float(state.next_beat_eta_s) >= 0.0
                     and self._live_next_t > 0.0)
        ratio = (60.0 / float(state.bpm)) / period if confident else 1.0
        octave = (0.88 <= ratio <= 1.14 or 1.76 <= ratio <= 2.28
                  or 0.44 <= ratio <= 0.57)
        if confident and not octave:
            if self._auth_bad_t0 <= 0.0:
                self._auth_bad_t0 = now
            elif (now - self._auth_bad_t0 >= self._auth_disagree_s
                  and self._auth_bad_song != self._auth_song):
                self._auth_bad_song = self._auth_song      # once per song
                log.info("Live clock disagrees with the artifact grid for "
                         "%.0f s (%.1f vs %.1f BPM) — keeping the grid",
                         now - self._auth_bad_t0, 60.0 / period,
                         float(state.bpm))
        else:
            self._auth_bad_t0 = 0.0
        live_ok = confident and 0.88 <= ratio <= 1.14
        if not live_ok:
            self._auth_run = 0
            self._auth_run_sign = 0
            return
        d = (self._live_next_t - self._auth_next_t + 0.5 * period) % period \
            - 0.5 * period
        sign = 1 if d > 0.0 else -1
        if abs(d) <= self._auth_nudge_s or sign != self._auth_run_sign:
            self._auth_run = 1 if abs(d) > self._auth_nudge_s else 0
            self._auth_run_sign = sign if self._auth_run else 0
            return
        if self._auth_edge:
            self._auth_run += 1
        if self._auth_run > self._auth_nudge_beats:
            step = self._auth_nudge_rate * max(0.0, dt)
            self._auth_phase += max(-step, min(step, d))
            # never let the nudge walk the grid onto a neighbouring beat
            lim = 0.5 * period
            self._auth_phase = max(-lim, min(lim, self._auth_phase))

    def _update_triggers(self, state, now: float) -> bool:
        """Advance the beat / bar / phrase / pulse / drop counters.
        Returns True when this tick crossed a phrase boundary."""
        if not self._triggers_primed:
            # Adopt whatever the analyzer already had as "seen". A drop that
            # fired before the Director existed is not ours to react to, and a
            # consumer watching drop_count must not see a phantom bump on the
            # first tick.
            self._triggers_primed = True
            self._seen_pulse_t = float(state.last_pulse_t)
            self._seen_drop_t = float(state.last_drop_t)
            self._prev_phase = float(state.beat_phase)

        # Pulse edge (beat-free fallback): timestamp comparison, not a flag.
        if state.last_pulse_t > self._seen_pulse_t:
            self._seen_pulse_t = state.last_pulse_t
            self._pulse_count += 1

        # Drop edge: analyzer drops and operator drops share one timeline.
        # When a SLAM is scheduled off the locked timeline, the analyzer's own
        # heuristic (which fires 3-10 s late — R5) is suppressed inside a
        # window around it: the scheduled instant IS the drop, and a late
        # reactive echo restarting the envelope would undo the whole point of
        # anticipation. Manual drops are the operator's and always win.
        with self._lock:
            manual_t = self._manual_drop_t
        drop_t = max(float(state.last_drop_t), manual_t)
        # The head's confidence keeps ripening for a few seconds after the fire
        # (soundserver.DROP_CONF_WINDOW_S), so it is read EVERY tick, not only
        # at the edge — _update_sustain upgrades a soft impact that clears the
        # bar while its burst is still speaking.
        self._drop_conf = float(getattr(state, "last_drop_conf", 0.0) or 0.0)
        if drop_t > self._seen_drop_t:
            self._seen_drop_t = drop_t
            in_window = (self._drop_suppress_t0 < drop_t
                         < self._drop_suppress_t1)
            # A slam the timeline already fired owns its WHOLE envelope, not
            # just a fixed 8 s: R5's own numbers put the reactive detector
            # 3-10 s late, and the eval measured extras re-latching the room
            # 30+ s into a sustain plateau. So the suppression stays live
            # until the envelope the scheduled slam started returns to
            # "none" — the second half of the fixed window's job.
            echo = (self._slam_fired_t > 0.0
                    and self._last_drop_t == self._slam_fired_t
                    and drop_t > self._slam_fired_t
                    and self._drop_envelope(now)[0] != "none")
            suppressed = drop_t != manual_t and (in_window or echo)
            if not suppressed:
                # GRADUATED RESPONSE (plan option (e)). A reactive fire the
                # trained head published with a confidence BELOW
                # NN_DROP_ARC_THRESHOLD, and with no plan/lock backing (a
                # scheduled slam never reaches here — it is suppressed above and
                # fires through _fire_slam), is a SOFT impact. conf == 0.0 means
                # the analyzer had no NN opinion at all — heuristic or manual —
                # and that keeps the v2/v3 fallback identity exactly.
                conf = self._drop_conf
                soft = (drop_t != manual_t and 0.0 < conf < self._arc_conf)
                self._last_drop_t = drop_t
                self._drop_count += 1
                self._latch_envelope(soft=soft)
                if soft:
                    log.info("Reactive drop conf %.3f < %.3f -> SOFT impact "
                             "(no sustain, no arc)", conf, self._arc_conf)
                if drop_t == manual_t:
                    self._absorb_manual_drop(now)
                # v4 (CHOREOGRAPHY 8.3): a BIG DROP fired through this path
                # (RC rec 5) gets an arc immediately — escalation >= 1,
                # sustain latched open-ended under the loudness-hold. Every
                # OTHER reactive/manual drop keeps drop_arc == '' (the
                # v2/v3 fallback identity): its arc arrives with the
                # heuristic promotion, if the room stays loud enough to
                # earn one — never at the latch.
                bigdrop = self._bigdrop_fire_pending and drop_t == manual_t
                # A busk drop sequence takes the same path with the SEQUENCE's
                # arc instead of the escalation (BUSKING 1.4: "fired outside a
                # drop = full drop path with that arc"); the ladder stays the
                # session's, so a pad is a variant, not a bigger hammer.
                busk = self._busk_fire_pending and drop_t == manual_t
                self._bigdrop_fire_pending = False
                self._busk_fire_pending = False
                if bigdrop or busk:
                    self._arc_begin(now, bigdrop=bigdrop)
                    if self._env_slevel <= 0.0:
                        self._env_slevel = self._promote_level
                else:
                    self._arc_reset()
                # v4.2 (9.5): every FULL drop wears the next hit variant
                # off the ring — the "always the same white-gobo fan" fix
                # applies to reactive and manual drops too. A SOFT impact
                # stays '': its whole point is the v2 accent, unadorned.
                self._pick_hit("" if soft else None)

        # Grid beat edge, trusted only when the clock is locked — identical to
        # DMXShow._update_triggers so both layers call the same frames beats.
        live_reliable = (state.grid_confidence >= GRID_TRUST
                         and state.bpm > 0)
        beat = False
        if live_reliable:
            ph = state.beat_phase
            if ph + 1e-6 < self._prev_phase:      # phase wrapped -> new beat
                beat = True
            self._prev_phase = ph
        else:
            self._prev_phase = state.beat_phase
        # The locked song's own grid outranks the live clock (see
        # _update_beat_authority): it is KNOWN, so it stays reliable through
        # exactly the passages where the envelope tracker gives up. The live
        # branch above still runs every tick — it is the phase referee, and it
        # must be warm the instant the lock goes away.
        self._beat_reliable = self._auth_on or live_reliable

        # ── Publish the GRID, not the poll (SONGBRAIN 1.1) ────────────
        # BeatClock already knows where the next grid line is; next_beat_eta_s
        # is that knowledge in relative form and, until now, nothing but the
        # EffectRunner ever read it. Turn it into an ABSOLUTE instant so every
        # surface can subtract its own transport lead from it.
        period = 60.0 / state.bpm if state.bpm > 0.0 else 0.0
        eta = float(state.next_beat_eta_s)
        if eta >= 0.0 and period > 0.0:
            cand = now + eta
            # eta is measured on the ANALYZER's clock and read on ours, so it
            # is always STALE — never early — by the age of the frame we are
            # looking at (0..~11.6 ms of hop, plus our own poll offset). Adding
            # it to the poll time therefore places the grid line slightly LATE,
            # and does so afresh every tick. Since the error only ever has one
            # sign, the EARLIEST estimate seen for a given beat is the best
            # one: keep the minimum while the candidate still refers to the
            # same grid line, and resync whenever it moves by half a period or
            # more (the beat passed, or the clock re-anchored).
            if (self._live_next_t <= 0.0
                    or abs(cand - self._live_next_t) >= 0.5 * period):
                self._live_next_t = cand
            else:
                self._live_next_t = min(self._live_next_t, cand)
        else:
            self._live_next_t = 0.0

        if self._auth_on:
            # The grid instant is COMPUTED, not sampled: no hop quantization,
            # no poll offset, nothing to take a minimum over.
            beat = self._auth_edge
            self._next_beat_t = self._auth_next_t
            self._beat_lead_ok = self._auth_next_t > 0.0
            self._beat_phase = self._auth_phase01
            self._beat_bpm = 60.0 / self._auth_period
            self._beat_in_bar = self._auth_beat_in_bar
        else:
            self._next_beat_t = self._live_next_t
            # Trusted only where the show layer trusts the grid at all, so a
            # lead can never fire ahead of a beat the Director itself does not
            # believe.
            self._beat_lead_ok = (self._beat_reliable and eta >= 0.0
                                  and self._next_beat_t > 0.0)
            self._beat_phase = float(state.beat_phase)
            self._beat_bpm = float(state.bpm)
            self._beat_in_bar = int(state.beat_in_bar)

        self._beat_edge = beat
        phrase_edge = False
        if beat:
            self._beat_count += 1
            # last_beat_t is the GRID instant, not this poll: the wrap is only
            # NOTICED here (analyzer hop quantization + our poll = mean +10.8,
            # max +21.6 ms after the fact — R1). beat_phase measures how far
            # past the line we already are, so back it out. Any consumer that
            # asks "how long since the beat" now gets the honest answer.
            if self._auth_on:
                self._last_beat_t = self._auth_last_t
                # ONE authority for the bar too: the phrase clock, the
                # ceremony's bars_to_drop and every phrase-quantized look
                # must be counting the same bars, so the grid's own bar
                # position wins outright rather than being re-derived here.
                self._bar_beat = self._auth_beat_in_bar
            else:
                self._last_beat_t = (now - _clip01(state.beat_phase) * period
                                     if period > 0.0 else now)
                # Bar position advances mod 4 and snaps whenever the analyzer
                # says this beat is a downbeat, so a mis-count self-heals
                # within a bar.
                if state.beat_in_bar == 0:
                    self._bar_beat = 0
                else:
                    self._bar_beat = (self._bar_beat + 1) % 4
            if self._bar_beat == 0:
                self._bar_count += 1
                if (self._bar_in_phrase < 0
                        or self._bar_in_phrase + 1 >= self._phrase_bars):
                    self._bar_in_phrase = 0
                    self._phrase_count += 1
                    phrase_edge = True
                else:
                    self._bar_in_phrase += 1
        return phrase_edge

    def _phrase_pos(self, state, now: float) -> float:
        """0..1 through the current phrase. 0 until the clock has a downbeat.

        The clock only advances on TRUSTED beats, so when the grid goes away
        (a filtered riser with no percussion is the normal case, not a corner
        one) the raw position would freeze wherever it stopped — and every
        consumer written as `phrase_pos > 0.875` ("one bar out") would latch
        ON or OFF for the whole outage. Movers strobed pre-hits for a 30 s
        build that way; more often the last-bar cue simply never fired.

        So: hold the internal clock (it re-syncs on the next downbeat and the
        bar/phrase counters stay put), but publish a position that FADES to 0
        once the grid has been stale past QUANTIZE_STALE_S. A stale grid then
        reads as "start of a phrase, nothing pending", which is the honest
        answer, and every phrase gate relaxes instead of latching."""
        if self._bar_in_phrase < 0:
            return 0.0
        bar_prog = (self._bar_beat + _clip01(self._beat_phase)) / 4.0
        pos = _clip01((self._bar_in_phrase + bar_prog) / self._phrase_bars)
        if self._quantizing(now):
            return pos                       # clock is live: as measured
        if self._last_beat_t <= 0.0:
            return 0.0
        stale = now - self._last_beat_t
        fade = _clip01(1.0 - (stale - QUANTIZE_STALE_S) / max(1e-6,
                                                              QUANTIZE_STALE_S))
        return pos * fade

    def _update_energy(self, state, dt: float) -> float:
        """Macro energy from the RAW band sum: the AGC deliberately flattens
        loudness over time, which would erase exactly the arc we want."""
        raw = max(0.0, float(state.fft_magnitude))
        if not self._energy_primed:
            self._energy_ema = raw
            self._energy_primed = True
        else:
            alpha = 1.0 - math.exp(-dt / ENERGY_EMA_S)
            self._energy_ema += alpha * (raw - self._energy_ema)
        decay = ENERGY_PEAK_DECAY_PER_S ** max(0.0, dt)
        self._energy_peak = max(self._energy_peak * decay, ENERGY_PEAK_FLOOR)
        if self._energy_ema > self._energy_peak:
            self._energy_peak = self._energy_ema     # attack: jump to new peaks
        self._energy = _clip01(self._energy_ema / self._energy_peak)
        return self._energy

    def _update_loud(self, state, dt: float) -> float:
        """Raw dynamics, 0..1 — the intensity authority (SONGBRAIN 1.6).

        Same rolling-peak shape as _update_energy with ONE difference: the peak
        follows the UN-SMOOTHED magnitude, so it is a true recent maximum of
        what the room actually did rather than of a 250 ms average of it. That
        makes `loud` sit lower and move harder than `energy`, which is what a
        dimmer wants: energy answers "how big is this section", loud answers
        "how loud is it right now". Everything post-AGC (energy_mid,
        sample_smth) answers neither — R1 measured them anti-correlated with
        real loudness, so dimmers riding them dip exactly when the drop lands.
        """
        raw = max(0.0, float(state.fft_magnitude))
        decay = ENERGY_PEAK_DECAY_PER_S ** max(0.0, dt)
        self._loud_peak = max(self._loud_peak * decay, ENERGY_PEAK_FLOOR)
        if raw > self._loud_peak:
            self._loud_peak = raw          # attack: jump to new peaks
        inst = _clip01(raw / self._loud_peak)
        if not self._loud_primed:
            self._loud_ema = inst
            self._loud_primed = True
        else:
            alpha = 1.0 - math.exp(-dt / LOUD_EMA_S)
            self._loud_ema += alpha * (inst - self._loud_ema)
        self._loud = _clip01(self._loud_ema)
        return self._loud

    def _update_silence(self, state, now: float) -> bool:
        quiet = state.sample_smth < SILENCE_LEVEL
        if quiet:
            if self._quiet_since <= 0.0:
                self._quiet_since = now
        else:
            self._quiet_since = 0.0
        silent = quiet and (now - self._quiet_since) >= self._silence_s
        if not quiet:
            self._heard_music = True
        elif not self._heard_music:
            # Startup into a silent room (soundserver before the music — the
            # normal load-in order). AUTOPILOT_SILENCE_S exists to ride out a
            # gap BETWEEN sounds; there is no sound yet to ride out from, and
            # waiting it out publishes a full music look — line_wave sweeping
            # at 22-50%, ambient_lines emitting if armed — over an empty room
            # for the silence timer plus LOOK_MIN_S. Park immediately instead.
            silent = True
        if self._silent and not silent:
            # Music is back after a gap: treat it as the next song and open on
            # a new colour. This is the whole "rotate palette" idle behaviour.
            self._rotate_palette()
        self._silent = silent
        return silent

    def _latch_envelope(self, sustain_end_age: float | None = None, *,
                        soft: bool = False) -> None:
        """Latch the active profile's envelope for the drop firing NOW. Latched
        (not read live) so a profile change mid-tail cannot reshape an envelope
        already in flight. `sustain_end_age` is the known sustain end (seconds
        after the slam) when the locked timeline knows the section boundary;
        None = end on energy collapse (the unknown-song path).

        `soft` is the GRADUATED RESPONSE (plan option (e)): a reactive drop the
        trained head is only medium-sure about (below NN_DROP_ARC_THRESHOLD)
        gets a low-ceremony IMPACT — hit + burst + tail with the plateau forced
        off and `_update_sustain`'s promotion suppressed, i.e. the v2 envelope
        `_drop_envelope` already renders byte-for-byte at sustain_level == 0.
        That is what makes it SHORT: the full path can hold a plateau for up to
        SUSTAIN_MAX_BARS (48 bars ≈ 90 s at 128 BPM), the soft one is over in
        burst + tail. The point is the price of being wrong — at 0.64 precision
        one in three of these is a false fire, and the cost of that has to be a
        three-second accent, not a ninety-second arc."""
        p = self._profile
        self._drop_soft = bool(soft)
        self._env_hit = float(p.drop_hit_s)
        self._env_burst = float(p.drop_burst_s)
        self._env_slevel = _clip01(float(p.drop_sustain_level))
        # v4 (8.3 auto-extend): a sustain_locked_only profile (big_room)
        # holds its plateau only against a KNOWN section end; without one
        # it keeps the exact v2 envelope and the promotion is its unlocked
        # path — the unknown-song fallback stays byte-identical to v3.
        if sustain_end_age is None and bool(getattr(p, "sustain_locked_only",
                                                    False)):
            self._env_slevel = 0.0
        # The plateau this drop WOULD have had. Latched like everything else
        # here, so an upgrade a second later restores the shape this drop was
        # born with — not whatever profile the room has drifted onto since.
        self._env_slevel_full = self._env_slevel
        if soft:
            self._env_slevel = 0.0
        self._env_tail = max(0.0, float(p.drop_tail_s))
        self._env_sustain_end_age = sustain_end_age
        self._env_collapse_since = 0.0
        self._env_hold_since = 0.0

    def _drop_envelope(self, now: float) -> tuple[str, float]:
        """One envelope for the entire room, so LEDs / movers / lasers decay
        together instead of each running a private timer.

        Shape (all values latched by _latch_envelope at the drop):
          hit     age < hit_s                      env 1.0
          burst   age < burst_s                    env 1.0 -> 0.65 (v2 shape)
          sustain profiles with sustain_level > 0  env = sustain_level, held
                  until the known section end (locked) or an energy collapse
                  (unknown; _update_sustain watches `loud`) — a dnb/dubstep
                  drop is a 16-32 bar section and decay-to-zero reads dead
          tail    tail_s of decay to 0 from wherever the hold ended
        With sustain_level == 0 (the default profile) this is byte-for-byte
        the v2 envelope: burst -> tail, tail ending at burst_s + tail_s.
        """
        if self._last_drop_t <= 0.0:
            return "none", 0.0
        age = now - self._last_drop_t
        if age < 0.0:
            return "none", 0.0
        if age < self._env_hit:
            return "hit", 1.0
        if age < self._env_burst:
            f = (age - self._env_hit) / max(1e-6, self._env_burst - self._env_hit)
            return "burst", 1.0 - 0.35 * _clip01(f)
        if self._env_slevel > 0.0:
            s_end = self._env_sustain_end_age
            if s_end is None:
                # Open-ended: with an arc running the cap is 48 BARS at the
                # latched period (RC rec 4 — covers the corpus p90=32 with
                # headroom); without one, the v3 SUSTAIN_MAX_S verbatim.
                if self._arc_id:
                    s_end = max(self._env_burst,
                                self._sustain_max_bars * 4.0
                                * max(0.1, self._arc_wall_period))
                else:
                    s_end = self._env_burst + self._sustain_max_s
            s_end = max(s_end, self._env_burst)
            if age < s_end:
                return "sustain", self._env_slevel
            tail_from, start_env = s_end, self._env_slevel
        else:
            tail_from, start_env = self._env_burst, 0.65
        if age < tail_from + self._env_tail:
            f = (age - tail_from) / max(1e-6, self._env_tail)
            return "tail", start_env * (1.0 - _clip01(f))
        return "none", 0.0

    def _update_sustain(self, now: float) -> None:
        """End an open-ended sustain on energy collapse (SONGBRAIN 3: 'ending
        at the known section end (locked) or energy collapse (unknown)').
        `loud` is the raw-dynamics authority, so a DJ pulling the track out
        ends the plateau within ~a second instead of holding a lit room over
        silence.

        v4 (CHOREOGRAPHY 8.3 / RC rec 4), gated on a RUNNING ARC so the
        drop_arc=='' path stays the v3 machine byte for byte:
          * heuristic PROMOTION — a non-sustain profile still loud
            (>= SUSTAIN_PROMOTE_LOUD) as its tail ENDS re-enters sustain at
            SUSTAIN_PROMOTE_LEVEL, open-ended. The single change that stops
            unknown-song drops from dying at 11 s.
          * loudness-HOLD — an open-ended sustain persists only while
            loud >= SUSTAIN_HOLD_LOUD, with a 1.5 s grace; the collapse rule
            (0.30 / 1.0 s) stays unchanged underneath; the hard cap becomes
            48 bars (see _drop_envelope). The exit is the graceful RESOLVE
            (the tail), never a snap — same doctrine as the ceremony abort.
        """
        if self._last_drop_t <= 0.0:
            return
        age = now - self._last_drop_t
        # ── soft impact UPGRADE, while the burst is still speaking ─────
        # A medium-confidence fire opens as a soft impact because at the fire
        # instant that is all the head has said. If its probability run then
        # reaches NN_DROP_ARC_THRESHOLD, this was a real drop and the room
        # should get the whole thing. The window is the BURST: past it the
        # envelope has already committed to its shape and resurrecting a
        # plateau underneath a decaying tail is the churn RD measured.
        if (self._drop_soft and age < self._env_burst
                and self._drop_conf >= self._arc_conf):
            self._drop_soft = False
            self._env_slevel = self._env_slevel_full
            log.info("SOFT impact upgraded at conf %.3f (%.2f s in)",
                     self._drop_conf, age)
        # ── heuristic promotion, at the tail's last 10% ────────────────
        # The arc STARTS here on the unlocked path ("re-enter sustain at
        # 0.6 with the arc running"): before this instant a reactive drop
        # published nothing, which is the v2/v3 fallback identity. A
        # profile with no arc cycle (tech_house, or the kill switch) never
        # promotes — its 1-bar accent grammar stands.
        # A SOFT impact never promotes — that is the whole point of the band:
        # its fires are only ~0.64 precise, so they may buy a burst and a tail
        # and nothing that outlives them.
        if (not self._drop_soft
                and not self._arc_id and self._env_slevel <= 0.0
                and self._env_tail > 0.0
                and self._loud >= self._promote_loud
                and self._pick_arc()):
            tail_end = self._env_burst + self._env_tail
            if tail_end - 0.1 * self._env_tail <= age < tail_end:
                self._env_slevel = self._promote_level
                self._env_sustain_end_age = None
                self._env_collapse_since = 0.0
                self._env_hold_since = 0.0
                self._arc_begin(now)     # beats measured from the slam
                log.info("Sustain promoted at tail end (loud %.2f, arc %s)",
                         self._loud, self._arc_id)
        if (self._env_slevel <= 0.0
                or self._env_sustain_end_age is not None):
            return
        if age < self._env_burst:
            return
        cap = (self._sustain_max_bars * 4.0 * max(0.1, self._arc_wall_period)
               if self._arc_id else self._env_burst + self._sustain_max_s)
        if age >= cap:
            return                       # the hard cap already ends it
        ended = False
        if self._loud < self._sustain_collapse:
            if self._env_collapse_since <= 0.0:
                self._env_collapse_since = now
            elif now - self._env_collapse_since >= self._sustain_collapse_s:
                ended = True
        else:
            self._env_collapse_since = 0.0
        if self._arc_id:                 # the loudness-hold (arc path only)
            if self._loud < self._sustain_hold_loud:
                if self._env_hold_since <= 0.0:
                    self._env_hold_since = now
                elif now - self._env_hold_since >= self._sustain_hold_grace:
                    ended = True
            else:
                self._env_hold_since = 0.0
        if ended:
            self._env_sustain_end_age = age

    # ══════════════════════════════════════════════════════════════════
    # v4 DROP ARCS (CHOREOGRAPHY 8.3; RC recs 1-7). The arc layer is a
    # SEQUENCER over existing vocabulary: the Director publishes the block
    # clock; the surfaces render it. With no arc every field below keeps
    # its frozen default and nothing else in this file behaves differently.
    # ══════════════════════════════════════════════════════════════════
    _ARC_IDS = ("chase", "strobe", "canopy", "wub", "soft")

    def _arc_cycle(self) -> tuple:
        """The rotation this profile draws unplanned arcs from.

        v4.3 (CHOREOGRAPHY 10.2): config may EXTEND a profile's cycle —
        which is how arc C (canopy/depth, whose fill bar is the apron wash)
        finally enters rotation on big_room without editing the genre table
        another team owns. Unknown arc ids are dropped rather than trusted,
        and an empty/absent override leaves profiles.py the authority."""
        cycle = tuple(getattr(self._profile, "arc_cycle", ()) or ())
        try:
            over = dict(getattr(cfg, "ARC_CYCLE_OVERRIDE", {}) or {})
            want = tuple(over.get(self._profile.name, ()) or ())
        except (TypeError, ValueError):
            want = ()
        want = tuple(a for a in want if a in self._ARC_IDS)
        # A one-entry cycle would break "never the same arc twice in a row",
        # which the rest of _pick_arc relies on by construction.
        return want if len(want) >= 2 else cycle

    def _pick_arc(self, want: str = "") -> str:
        """The arc for a drop: the plan's word when it gave one, else the
        next entry of the profile's vibe-default cycle, never repeating the
        session's previous arc (RC rec 3)."""
        if not self._arc_enabled:
            return ""
        if want in self._ARC_IDS:
            return want
        cycle = self._arc_cycle()
        if not cycle:
            return ""
        try:
            i = (cycle.index(self._arc_last) + 1) % len(cycle)
        except ValueError:
            i = 0
        arc = cycle[i]
        if arc == self._arc_last and len(cycle) > 1:
            arc = cycle[(i + 1) % len(cycle)]
        return arc

    def _arc_reset(self) -> None:
        """Back to the inert layer: every published field at its frozen
        default. The session memory (_arc_last, the escalation ladder)
        survives — variety is a session property, inertness a frame one."""
        self._arc_id = ""
        self._arc_escalation = 0
        self._arc_finale = False
        self._arc_beats = 0.0
        self._arc_fill = 0.0
        self._arc_section_bars = -1.0

    def _section_bars_now(self) -> float:
        if self._env_sustain_end_age is None:
            return -1.0
        return self._env_sustain_end_age / (4.0 * max(0.1,
                                                      self._arc_wall_period))

    def _arc_begin(self, now: float, planned=None, *, bigdrop: bool = False,
                   reslam: bool = False) -> None:
        """Assign (arc, escalation) for the drop that just latched its
        envelope. `planned` is the plan's drop dict on a scheduled slam;
        None = reactive / manual / BIG DROP (vibe defaults, session ladder).
        reslam (RC rec 7a): keep the arc, escalation +1, block counter
        reset — a DJ double-drop reads as a bigger second hit."""
        p = self._tl_period if self._tl_period > 0.05 else 0.5
        self._arc_wall_period = p
        self._arc_fresh = True
        if reslam and self._arc_id:
            self._arc_escalation = min(self._arc_escalation + 1, 2)
            self._arc_beats = 0.0
            self._arc_fill = 0.0
            self._arc_section_bars = self._section_bars_now()
            # v4.2 (9.5 opening-block rule): the re-slam keeps its arc and
            # resets the block counter, so the deck MUST rotate — the
            # re-entered IMPACT may not open on the block it already ran.
            self._deck_off = (self._deck_off + 1) % 4
            self._deck_last_arc = self._arc_id
            log.info("RE-SLAM: arc %s rides on, escalation %d, blocks reset",
                     self._arc_id, self._arc_escalation)
            return
        # A busk drop sequence names its arc for exactly one latch (BUSKING
        # 1.4); everything else falls through to the plan's word or the
        # profile's cycle, unchanged.
        want = str(planned.get("arc", "")) if planned else self._arc_want
        self._arc_want = ""
        arc = self._pick_arc(want)
        esc = int(planned.get("escalation", -1)) if planned else -1
        if esc < 0:
            esc = min(self._arc_drop_n, 2)     # session ladder (unplanned)
        if bigdrop:
            esc = max(esc, 1)                  # RC rec 5: start at 1
        # Runtime clamps (RC rec 3): a depleted strobe budget or a warm-up
        # room caps the ladder — an escalation can never buy refused strobe.
        if self._strobe_left == 0.0:
            esc = min(esc, 1)
        if self._night_arc < 0.3:
            esc = min(esc, 1)
        self._arc_id = arc
        self._arc_escalation = max(0, min(2, esc)) if arc else 0
        self._arc_finale = bool(planned.get("finale", False)) if (
            planned and arc) else False
        # measure from the true slam instant (a scheduled slam's t0 can sit
        # a hair before this tick), so bar 0 is bar 0
        self._arc_beats = max(0.0, (now - self._last_drop_t) / max(0.05, p))
        self._arc_fill = 0.0
        self._arc_section_bars = self._section_bars_now()
        self._env_hold_since = 0.0
        if not reslam:
            self._arc_drop_n += 1
        # v4.2 (9.5): the opening-block rule, one level below never-same-
        # arc — a drop on the SAME arc as the previous one rotates the
        # deck a row so its opening block family differs; a fresh arc
        # opens on its authored row (families differ across arcs by
        # construction). Published as drop_block_off while the arc runs.
        if arc:
            if arc == self._deck_last_arc:
                self._deck_off = (self._deck_off + 1) % 4
            else:
                self._deck_off = 0
            self._deck_last_arc = arc
        if arc:
            self._arc_last = arc
            log.info("Drop arc -> %s (escalation %d%s, section %s)",
                     arc, self._arc_escalation,
                     ", finale" if self._arc_finale else "",
                     "%.0f bars" % self._arc_section_bars
                     if self._arc_section_bars >= 0.0 else "open")

    def _update_arc(self, now: float, dt: float, drop_phase: str) -> None:
        """Advance the 8-bar block clock inside the drop envelope. Boundaries
        come from the beat grid while it is trusted (the period is refreshed
        every trusted tick); when trust goes away the LAST trusted period
        keeps ticking — the 8x-bar wall timer (RC risk: a half-time-wrong
        grid scattering switch-ups mid-cell reads worse than none; surfaces
        soften switches to lit glides on !beat_reliable)."""
        if drop_phase == "none" or self._last_drop_t <= 0.0:
            # A slam whose t0 is still a few milliseconds AHEAD is not "no
            # arc", it is "not yet": _drop_envelope reports none until the
            # instant arrives, and resetting here would throw away the arc
            # and escalation _arc_begin just assigned. Only a TIMECODE cue
            # schedules an envelope in the future (an authored slam is
            # dispatched early by its transport lead so the light lands with
            # the sound); every other path latches at `now` and never sees
            # this branch.
            if self._last_drop_t > now:
                return
            if self._arc_id or self._arc_beats > 0.0:
                self._arc_reset()
            return
        if not self._arc_id:
            return
        if (self._auth_on or self._beat_reliable) and self._tl_period > 0.05:
            self._arc_wall_period = self._tl_period
        # Trench-from-sustain (RC rec 6): when the next ceremony overlaps a
        # running sustain the blocks STOP SWITCHING — the strip-down IS the
        # exit ramp, and its abort ease is the single exit for both machines.
        frozen = self._cer_stage in ("trench", "strip", "converge",
                                     "blinks", "gasp")
        if self._arc_fresh:
            self._arc_fresh = False      # the birth tick already measured
            #                              its offset from the slam instant
        elif not frozen:
            self._arc_beats += dt / max(0.05, self._arc_wall_period)
        bar_in_block = (self._arc_beats / 4.0) % float(self._arc_block_bars)
        fill = _clip01(bar_in_block - (self._arc_block_bars - 1.0))
        self._arc_fill = fill if (drop_phase == "sustain"
                                  and not frozen) else 0.0

    def _process_bigdrop(self, now: float) -> None:
        """Consume a pending BIG DROP on the tick thread (RC rec 5)."""
        with self._lock:
            req = self._bigdrop_req_t
            self._bigdrop_req_t = 0.0
        if req <= 0.0:
            return
        phase, _env = self._drop_envelope(now)
        if phase == "none":
            # Full drop path: route through the manual-drop machinery so it
            # inherits the D-key contract (absorbs ceremonies, full-bright
            # hit, one envelope, analyzer echo handling).
            with self._lock:
                self._manual_drop_t = now
            self._bigdrop_fire_pending = True
            return
        # During a live envelope: extend + escalate + immediate SWITCH.
        bar_s = 4.0 * max(0.1, self._arc_wall_period)
        age = now - self._last_drop_t
        # The operator overrules the graduated response: a BIG DROP on top of a
        # soft impact is a deliberate escalation, not a medium-confidence guess.
        self._drop_soft = False
        if self._env_slevel <= 0.0:
            self._env_slevel = self._promote_level
        if self._env_sustain_end_age is not None:
            self._env_sustain_end_age = (max(self._env_sustain_end_age, age)
                                         + self._bigdrop_extend_bars * bar_s)
            if self._arc_section_bars >= 0.0:
                self._arc_section_bars += self._bigdrop_extend_bars
        # (already open-ended = nothing to extend: the loudness-hold owns it)
        self._env_collapse_since = 0.0
        self._env_hold_since = 0.0
        if not self._arc_id:
            arc = self._pick_arc()
            if arc:
                self._arc_id = arc
                self._arc_last = arc
                self._arc_finale = False
                self._arc_beats = max(0.0, age / max(0.05,
                                                     self._arc_wall_period))
                self._arc_escalation = 0
        self._arc_escalation = min(self._arc_escalation + 1, 2)
        if phase in ("sustain", "tail"):
            blk = float(self._arc_block_bars) * 4.0
            self._arc_beats = (math.floor(self._arc_beats / blk) + 1.0) * blk
        log.warning("BIG DROP: +%d bars, escalation %d, arc %s (%s)",
                    int(self._bigdrop_extend_bars), self._arc_escalation,
                    self._arc_id or "-", phase)

    # ══════════════════════════════════════════════════════════════════
    # BUSK layer, tick side (BUSKING §1.3/1.4/1.6). Inert with nothing
    # held: _busk_room stays 1.0 and every published busk field keeps its
    # frozen default, so a Director nobody is busking is the wave-1 one.
    # ══════════════════════════════════════════════════════════════════
    def _beat_period(self) -> float:
        """Seconds per beat for the busk layer's own quantization, with the
        same musical stand-in the surfaces use when the grid is unsure."""
        if self._beat_bpm > 20.0:
            return 60.0 / self._beat_bpm
        return self._tl_period if self._tl_period > 0.05 else 0.5

    def _fire_busk_moment(self, name: str, bars: int, now: float,
                          period: float) -> None:
        """The operator's own one-shot. It bypasses the novelty SPACING (the
        operator is the novelty budget) but not the afterglow discipline the
        caller re-checks, and it self-expires like every other moment."""
        self._moment = name
        self._moment_t0 = now
        self._moment_until = now + max(1, int(bars)) * 4.0 * max(0.1, period)
        if self._tl_pos_beats >= 0.0:
            self._last_moment_beat = self._tl_pos_beats
        log.info("BUSK moment: %s (%d bar%s)", name, bars,
                 "s" if bars != 1 else "")

    def _process_busk_drop(self, now: float) -> None:
        """Consume pending drop-sequence presses on the tick thread.

        Outside an envelope the press routes through the manual-drop
        machinery (the D-key contract: absorbs ceremonies, full-bright hit,
        ONE envelope for the room) carrying the sequence's arc. Inside one it
        is a SWITCH: the arc changes and the block clock jumps to the next
        boundary, which is the arrival every surface already renders."""
        with self._lock:
            reqs, self._busk_drop_req = self._busk_drop_req, []
        for seq, arc, _t in reqs:
            phase, _env = self._drop_envelope(now)
            if phase == "none":
                with self._lock:
                    self._manual_drop_t = now
                self._arc_want = arc
                self._busk_fire_pending = True
                continue
            self._drop_soft = False      # the operator overrules a soft impact
            want = self._pick_arc(arc)
            if want and want != self._arc_id:
                if not self._arc_id:
                    # No arc was running (a v3 reactive drop): adopt one from
                    # the slam instant so the block clock stays honest.
                    self._arc_beats = max(0.0, (now - self._last_drop_t)
                                          / max(0.05, self._arc_wall_period))
                    self._arc_escalation = 0
                    self._arc_finale = False
                self._arc_id = want
                self._arc_last = want
            if self._arc_id and phase in ("sustain", "tail"):
                blk = float(self._arc_block_bars) * 4.0
                self._arc_beats = (math.floor(self._arc_beats / blk)
                                   + 1.0) * blk
                self._arc_fill = 0.0
            log.warning("BUSK DROP seq %d: SWITCH to arc %s (%s)", seq,
                        self._arc_id or "-", phase)

    def _update_busk(self, now: float, dt: float) -> None:
        """The dead-man, the beat-quantized gasp, the queued moment and this
        tick's dark-carrier room factor."""
        expired = []
        with self._lock:
            for name, e in list(self._held.items()):
                if now - float(e.get("ping", 0.0)) > self._deadman_s:
                    self._held.pop(name, None)
                    expired.append(name)
            if "gasp" in expired:
                self._busk_gasp_arm = 0.0
            held = set(self._held)
            gasp_arm = self._busk_gasp_arm
            queued = self._busk_moment_q
        if expired:
            log.warning("Momentary dead-man released %s (no keepalive for "
                        "%.0f ms)", ", ".join(sorted(expired)),
                        self._deadman_s * 1000.0)

        period = self._beat_period()
        # ── GASP-safe: ONE beat of dark, quantized to the grid. A dark beat
        # that lands between beats reads as a fault, not a gesture — so the
        # press ARMS and the beat FIRES. With no trusted grid there is no
        # boundary to wait for and it fires at once; either way it waits at
        # most one beat. One press = one gasp (the re-arm gate), so a pad
        # leant on cannot machine-gun the room.
        if gasp_arm > 0.0 and now - self._busk_gasp_t0 >= self._gasp_gap_s:
            edge = self._beat_edge and self._last_beat_t > 0.0
            if edge or not self._beat_reliable or now - gasp_arm >= period:
                t0 = self._last_beat_t if edge else now
                with self._lock:
                    self._busk_gasp_arm = 0.0
                self._busk_gasp_t0 = t0
                self._moment = "gasp"
                self._moment_t0 = t0
                self._moment_until = t0 + self._gasp_beats * period
                log.info("BUSK GASP: dark for %.0f ms (%s)",
                         self._gasp_beats * period * 1000.0,
                         "on the beat" if edge else "unquantized: no grid")

        # ── queued moment: fires on the next beat boundary (or at once with
        # no grid), and is dropped if a drop envelope opened meanwhile.
        if queued is not None:
            name, bars, t_req = queued
            if self._drop_envelope(now)[0] != "none":
                with self._lock:
                    self._busk_moment_q = None
                log.info("BUSK moment %s dropped: a drop envelope opened", name)
            elif (self._beat_edge or not self._beat_reliable
                  or now - t_req >= self._moment_quant_beats * period):
                with self._lock:
                    self._busk_moment_q = None
                self._fire_busk_moment(name, bars, now, period)

        # ── dark carriers. room_dim is the room's ONE dimming authority —
        # panic outranks it, every surface already obeys it, and nothing new
        # had to learn a thing (BUSKING §1.3: reuse, do not invent).
        gasp_dark = (self._moment == "gasp" and self._busk_gasp_t0 > 0.0
                     and 0.0 <= now - self._busk_gasp_t0
                     < self._gasp_beats * period)
        self._busk_room = 0.0 if ("blackout" in held or gasp_dark) else 1.0

    # ══════════════════════════════════════════════════════════════════
    # v4.3 JAM layer, tick side (BUSKING §5). Inert with nothing pending:
    # no flash window, no solo, no echo — every published field keeps its
    # frozen default, so a Director nobody is jamming is the v4.2 one.
    # ══════════════════════════════════════════════════════════════════
    def _jam_fire(self, alt: int, qt: float, now: float) -> None:
        """One jam impact: altitude -> orchestration, budget-priced at the
        top of the ladder (§5.1: alt 7-8 spend real budget; a starved
        budget DEGRADES the altitude, never silences it)."""
        period = self._beat_period()
        a = max(1, min(8, int(alt)))
        self._jam_last_alt = a
        drop_live = self._cur_drop_phase != "none"
        if a >= 8 and not (self._strobe_left != 0.0
                           and self._budget.ok("jam_slam", self._jam_slam_per,
                                               600.0, now, self._night_arc)):
            a = 7                       # degraded: still a room hit
        if a >= 7 and not self._budget.ok("jam_room", self._jam_room_per,
                                          600.0, now, self._night_arc):
            a = 6                       # degraded: still a line-wide accent
        degraded = a != int(alt)
        act = self._jam.orchestrate(a, self._look)
        # the room-scale altitudes speak through the moment vocabulary —
        # unison_hit / re_hit are rendered by every surface already. A drop
        # envelope owns the room (echo yields upstream; a manual tap lands
        # as its flash keys instead), and a running moment is not talked
        # over — the keys below are the degrade path either way.
        if a >= 7 and not drop_live and not self._moment:
            name = str(act.get("moment") or "unison_hit")
            self._budget.spend("jam_slam" if a >= 8 else "jam_room", now)
            self._fire_busk_moment(name, 1, now, period)
        elif (act.get("laser_pop") and not degraded and not drop_live
              and not self._moment):
            # a GENUINE alt-6 tap earns its laser pop; a budget-degraded
            # 7/8 keeps only the flash — it lost its room voice, it does
            # not get to borrow a different one.
            self._fire_busk_moment("triple_pop", 1, now, period)
        keys = tuple(act.get("keys") or ())
        if keys:
            white = bool(act.get("white")) or (self._beat_in_bar == 0
                                               and self._beat_phase < 0.3)
            self._jam_flashes.append((qt, keys, white))

    def _update_jam(self, now: float, dt: float) -> None:
        """Drain the quantized fire queues, run the echo schedule (yielding
        to drop envelopes, resuming after RESOLVE), and derive this tick's
        solo / sustained-form / synth-carrier state from what is held."""
        with self._lock:
            due_fx = sorted((qt, k) for qt, k in self._jam_fx_pend
                            if qt <= now)
            if due_fx:
                self._jam_fx_pend = [(qt, k) for qt, k in self._jam_fx_pend
                                     if qt > now]
            due_taps = self._jam.pop_due(now)
            due_echo = self._jam.pop_echo_due(now)
            echo_on = self._jam.echo is not None
            held = {k: dict(e) for k, e in self._held.items()}
            floor_solo = self._floor_solo
        self._jam_echo_on = echo_on

        # per-fixture flashes: the accent path's per-head pop, white on
        # downbeats (§5 per-fixture pad grammar)
        if due_fx:
            white = self._beat_in_bar == 0 and self._beat_phase < 0.3
            for qt, key in due_fx:
                self._jam_flashes.append((qt, (key,), white))
        for qt, a in due_taps:
            self._jam_fire(a, qt, now)
        if due_echo:
            drop_live = self._drop_envelope(now)[0] != "none"
            for t, a in due_echo:
                if drop_live:
                    continue            # yield to the drop; RESOLVE resumes
                self._jam_fire(a, self._quantize16(t), now)
        # prune spent flash windows (publish reads the live ones)
        if self._jam_flashes:
            keep_from = now - self._jam_flash_s - 0.5
            self._jam_flashes = [f for f in self._jam_flashes
                                 if f[0] >= keep_from]

        # ── holds past the tap window: solo + the altitude's sustained
        # form (§5.1 HOLD = wash / held pose / strobe-chase per altitude)
        solo: set = set()
        top = 0
        for key, e in held.items():
            if now - float(e.get("t0", now)) < self._jam_hold_s:
                continue
            if (key.startswith("jam") and key[3:].isdigit()):
                top = max(top, int(key[3:]))
            elif key in JAM_FIXTURES:
                solo.add(key)
        if floor_solo:
            solo.add("floor")
        pose, synth = "", ()
        if top in (1, 2):
            solo.add("floor")           # the texture wash: mid line lit
        elif top in (3, 4):
            pose = "fan"                # held pose form
        elif top in (5, 6):
            pose = "sky"                # the canopy wash form
        elif top == 7:
            synth = ("blinder",)        # room unison sustained = the blinder
        elif top == 8:
            synth = ("strobe",)         # mini-slam sustained = strobe chase
        self._jam_solo_now = tuple(sorted(solo))
        self._jam_pose = pose
        self._jam_synth = synth

    def _update_second_wind(self, drop_phase: str) -> None:
        """RC rec 6: when an envelope ends with another planned drop within
        32 bars, afterglow hands to PEAK (palette held, surfaces lift the
        cruise floor) instead of sinking to groove."""
        if drop_phase != "none":
            self._second_wind = False
        elif self._prev_drop_phase != "none":
            # the envelope ended THIS tick: is a paired drop close?
            self._second_wind = (self._model is not None
                                 and self._tl_conf > 0.0
                                 and 0.0 <= self._tl_bars_to_drop
                                 <= self._second_wind_bars)
        elif self._second_wind and not (
                self._model is not None and self._tl_conf > 0.0
                and 0.0 <= self._tl_bars_to_drop <= self._second_wind_bars):
            self._second_wind = False      # the drop went away (or fired)
        self._prev_drop_phase = drop_phase

    def _desired_look(self, state, silent: bool, drop_phase: str,
                      energy: float) -> str:
        if silent:
            return "idle"
        if drop_phase in ("hit", "burst"):
            return "impact"
        if drop_phase == "sustain":
            # A sustained drop section is the song at full throttle: the room
            # grooves HOT (peak) on the plateau, with drop_env riding at the
            # profile's sustain level for every envelope consumer. impact is
            # drop_slam's language — frozen poses + strobe chase — and holding
            # it for 16-32 bars would read as the rig hanging.
            return "peak"
        # LOCKED at conf >= 0.7: the PLAN's section map is the structural
        # authority (punch A — "the timeline drives the show"). The analyzer's
        # reactive detector lags real boundaries by seconds and flaps
        # mid-section; the artifact knows where the song actually turns, so
        # the structural looks (and the steady groove/peak choice, which the
        # plan states per section) land ON the boundaries. Unlocked, both
        # fields are "" and this is byte-for-byte the v2 reactive path.
        section = self._tl_section or state.section
        if section == "build":
            return "lift"
        if section == "breakdown":
            return "deep"
        if drop_phase == "tail":
            return "afterglow"
        # v4 (RD R2a): the groove<->peak seam gets HYSTERESIS — enter peak at
        # >= 0.70, exit at <= 0.58 — instead of the single 0.65 threshold
        # that flapped the steady family on every energy wobble (measured:
        # median mover run 4.4-9.8 s, 48-66% of runs under 8 s).
        if energy >= self._peak_enter:
            self._steady_hot = True
        elif energy <= self._peak_exit:
            self._steady_hot = False
        if self._tl_look in ("groove", "peak"):
            want = self._tl_look
        else:
            want = "peak" if self._steady_hot else "groove"
        # v4 (RC rec 6): second wind — paired drops never sink to groove.
        if want == "groove" and self._second_wind:
            want = "peak"
        return want

    # ══════════════════════════════════════════════════════════════
    # TIMECODE v2.0 — L1: THE SHOW OWNS THE CLOCK
    #
    # `authority: "exclusive"` in the show header. From LOCKED_HARD to show
    # end every change of published room state must trace to an authored
    # cue. The diagnosis measured what the alternative costs: inside Angst's
    # main drop the peak laser ring (40 bars), the mover ring (16) and the
    # LED ring (24) rotated on clocks of their own, the fallback moment
    # injector took the single moment slot an authored accent needed, and
    # the hero scheduler dimmed the whole room to 40 % four times — 9.4 s of
    # the loudest 35 s of the song, at instants nobody authored.
    #
    # So under exclusive authority all of it stands down: `_update_heroes`
    # returns before it can arm, `_update_ceremony` and `_update_moments`
    # go inert, `_update_palette` and the structural look engine hold, and
    # the published auto cast is frozen to what the room was wearing when
    # the lock armed. Restored the instant the show ends or the lock is
    # lost — `_tc_exit` clears the flag, and everything above resumes on
    # the next tick exactly as it always did.
    # ══════════════════════════════════════════════════════════════
    def _tc_exclusive(self) -> bool:
        """Is an exclusive-authority show conducting RIGHT NOW?"""
        return bool(self._tc_excl and self._tc_state == "LOCKED_HARD")

    def strobe_budget_for(self, song=None) -> float:
        """The authored CH1 gate-seconds budget for the conducting show
        (RL-BRIEF §6). Under exclusive authority the AUTHOR is the budget,
        inside the hard ceilings: LASER_STROBE_MAX_HZ and the 10 Hz house
        rule still bind every edge, and this only prices how much of it the
        show may spend. -1 when no authored show is conducting, which is
        the surfaces' own per-song meters, exactly v1.x."""
        show = self._tc_show if song is None else song
        if show is None:
            return -1.0
        try:
            return float(show.strobe_budget())
        except (AttributeError, TypeError, ValueError):   # noqa: BLE001
            return -1.0

    # ── the meter that GRANTS the gate (open issue 1) ─────────────────
    #
    # v2.0 priced the authored gate layer against `strobe_budget_s` in the
    # show header and then metered it against a completely different
    # number: `_update_strobe_budget` read the genre profile's 8 s and
    # billed the GENERATIVE licensed windows (the drop envelope, the
    # halftime plateau, the arc fills, the build-end `lift` term, the
    # tl_level/bars_to_drop term) while an exclusive show was conducting
    # and that whole layer was inert. Measured on the integration probe:
    # `_strobe_used` climbed ~1 s per second through the drops, reached the
    # profile budget five seconds into DROP 2, pinned `strobe_budget_left`
    # at 0.0, and 55 of the show's 61 authored gate steps were refused and
    # degraded to size stabs — a show priced at 6.74 s against 12.00 s.
    #
    # Under exclusive authority the budget IS the header's priced budget
    # and the meter bills exactly what the validator priced: each authored
    # gate step's own `dur_s`, once, when it is dispatched (L13's
    # `sum(e.dur_s for gate events)`), plus any strobe-class carrier the
    # show or the operator is HOLDING, which L13 prices the same way. So
    # `gate_s <= budget` in the validator is the same statement as "this
    # show renders 0 refusals" in the room.
    #
    # SAFETY: none of this can raise a ceiling. LASER_STROBE_MAX_HZ, the
    # 10 Hz CH1 house rule inside blit(), gate_pulse()'s 2-frame floor and
    # 500 ms cap, the <= 2 bursts/bar rule and the WLED strobe caps all
    # live in the fixtures and bind byte-for-byte whatever this says. The
    # budget prices how much of a rate the room may spend, never the rate.
    def _tc_strobe_meter(self, now: float, dt: float) -> None:
        """Room strobe metering while an EXCLUSIVE show conducts."""
        show = self._tc_show
        budget = self.strobe_budget_for()
        key = "tc:%s" % (getattr(show, "key", "") or
                         getattr(show, "song", "") or "?")
        if key != self._strobe_song:
            self._strobe_song = key
            self._strobe_used = 0.0
        if budget < 0.0:
            self._strobe_left = -1.0
            return
        # The only windows that put a strobe on the wire without an
        # authored gate step behind them: a strobe-class carrier HELD
        # (BUSKING §3 / `room.hold`) — the operator's word over the show,
        # and the author's own held carrier, both real seconds of strobe.
        # Every generative term is absent because the layer that renders
        # it is standing down (`_tc_exclusive`).
        if self._strobe_class_held():
            self._strobe_used += dt
        led_w = max(0.0, float(getattr(cfg, "LED_STROBE_WEIGHT", 0.5)))
        if led_w > 0.0:
            with self._lock:
                led_held = "led_strobe" in self._held
            if led_held:
                self._strobe_used += led_w * dt
        # NO reserve. The one-bar reserve exists so the generative
        # surfaces' soft stop can finish the bar the budget dies in; under
        # exclusive authority the author's number is the author's number,
        # and withholding a bar of it would refuse the last steps of a
        # show the validator passed.
        self._strobe_left = max(0.0, budget - self._strobe_used)

    def _tc_gate_refused_rendered(self) -> int:
        """The refusal count from the layer that actually DEGRADES.

        Open issue 7: there were two counters called `laser_gate_refused`.
        The Director's branch increments one at DISPATCH and then returns —
        it does not render lasers. The size stab is produced in the DMX
        thread by `AuthoredLaserCue._bill_refusal`, which counts on the cue
        and on `dmx.laser_authored.STATS`, one frame earlier (the schedule
        is evaluated at `song_pos_s + LASER_SCHEDULE_LEAD_S`, i.e. AHEAD of
        dispatch). The frame publishes the rendering layer's number, which
        is the one the wire gate reads; the Director's stays a log line in
        `timecode_state()`. Baselined at the hard lock so the published
        count is THIS show's.

        The import is lazy and guarded: `show/` must stay importable on a
        tree where `dmx/` cannot (the validator makes the same promise). If
        that layer is not RENDERING this show — an offline sim, a headless
        Director, a rig with no lasers — its counter is a constant 0 and
        publishing it would turn "a valid show renders 0 refusals" into a
        statement about nothing, so the Director's own dispatch count is
        published instead. `STATS['frames']` advancing since the lock is
        the liveness proof: it is incremented once per frame the
        `authored` cue evaluates the schedule."""
        try:
            from dmx import laser_authored as _la      # noqa: WPS433
            total = int(_la.STATS.get("gate_refused", 0))
            frames = int(_la.STATS.get("frames", 0))
        except Exception:                              # noqa: BLE001
            self._tc_gate_pub = int(self._tc_gate_refused)
            return self._tc_gate_pub
        if self._tc_gate_stat0 is None:
            self._tc_gate_stat0 = (total, frames)
        base_r, base_f = self._tc_gate_stat0
        if frames <= base_f:                 # that layer never ran
            self._tc_gate_pub = int(self._tc_gate_refused)
        else:
            self._tc_gate_pub = max(0, total - int(base_r))
        return self._tc_gate_pub

    def _tc_strobe_bill(self, dur_s: float) -> None:
        """Bill one AUTHORED strobe window, exactly as L13 priced it, and
        settle `_strobe_left` in the same breath — several steps can be
        dispatched inside one tick, and the DMX thread reads the published
        number a frame later."""
        self._strobe_used += max(0.0, float(dur_s))
        budget = self.strobe_budget_for()
        if budget >= 0.0:
            self._strobe_left = max(0.0, budget - self._strobe_used)

    # ── per-surface accent lanes (RL-BRIEF §4.5.2) ────────────────────
    #
    # The diagnosis's root cause 7: `frame.moment` is ONE field held for
    # MOMENT_BARS, so a `white_pop` occupied a whole bar although the pop
    # lasts 150 ms and two accents in one bar could not coexist. An
    # authored show needs the opposite — a ceiling pop on the "and of 2"
    # and a triangle bump on beat 3 are two different surfaces answering
    # two different notes, and both are one bar long only by accident.
    def _tc_accent_lane(self, surface: str, name: str, t0: float,
                        dur_s: float) -> None:
        surf = str(surface)
        end = float(t0) + max(0.0, float(dur_s))
        # one lane per surface: a second accent on the same surface REPLACES
        # the first (the newer note is the one the author meant to hear)
        self._accents = [a for a in self._accents if a[0] != surf]
        self._accents.append([surf, str(name), float(t0), end])

    def _tc_accents_now(self, now: float) -> tuple:
        live = [a for a in self._accents if now < a[3]]
        # keep the list short even if a consumer never reads it
        del self._accents[:]
        self._accents.extend(live)
        return tuple((a[0], a[1], a[2], max(0.0, a[3] - a[2])) for a in live)

    def _tc_strobe_exempt(self, now: float) -> frozenset:
        """Which wash surfaces are inside a STROBE-CLASS accent right now.

        The user's one exemption to the 25 % hard bed: strobe-class WLED
        ceiling events may flash full. Explicitly a CLASS, not a level —
        `LED_STROBE_CLASS` names it — and capped at
        TIMECODE_STROBE_EXEMPT_MAX_S so a "strobe" held for a bar cannot
        become a dim excursion wearing a strobe's name. Movers are never in
        the set: they have no exemption.
        """
        if not getattr(cfg, "TIMECODE_STROBE_EXEMPT", True):
            return frozenset()
        cap = float(getattr(cfg, "TIMECODE_STROBE_EXEMPT_MAX_S", 0.60))
        out = set()
        for surf, name, t0, end in self._accents:
            if surf not in ("ceiling", "triangle"):
                continue
            if name in LED_STROBE_CLASS and t0 <= now < min(end, t0 + cap):
                out.add(surf)
        return frozenset(out)

    def _tc_slam_overlay(self, want: str) -> bool:
        """TIMECODE v1.1 (gate blocker 2): may the structural promotion
        OVERLAY an authored look pin right now?

        A hand-authored show pins a look to state the scene, and before
        v1.1 that pin also silenced the drop envelope's own promotion —
        `_update_look` short-circuited on `_forced_look`, so an authored
        `ceremony.drop` rendered with whatever the pin said (measured on
        both INZO shows: every slam came out as mover=build_rise /
        led=charge / laser=build_spin, and drop_slam / drop_burst /
        shockwave never appeared in a four-minute render).

        The division of labour, in one line: **an authored look states the
        scene BETWEEN slams; the slam machinery owns the slam.** While the
        drop envelope is live the structural want (`impact` on hit/burst,
        `peak` on sustain) wins; at the TAIL — the instant the engine would
        ask for `afterglow` — the pin is handed straight back, because the
        author's scene is what the room returns to.

        Reachable ONLY under LOCKED_HARD. A session with no timecode lock
        (which is every non-timecoded song, and every operator look pin
        outside an authored show) takes the same short-circuit it always
        did, byte for byte — the gate hashes 120 s of a studied session
        with the show registry attached and empty to keep that true.
        """
        # v2.0: under EXCLUSIVE authority there is no slam machinery to
        # hand the look to — `ceremony.drop` is refused by the validator and
        # the envelope never opens — so the overlay has nothing to overlay
        # and the authored pin is simply the truth.
        return (self._tc_state == "LOCKED_HARD" and not self._tc_excl
                and self._cur_drop_phase in ("hit", "burst", "sustain")
                and want in ("impact", "peak"))

    def _update_look(self, want: str, phrase_edge: bool, now: float) -> None:
        if self._look_since > now:
            # Clock base moved under us (a simulated timeline, a consumer
            # driving _tick directly). Re-anchor instead of holding forever.
            self._look_since = now
        with self._lock:
            forced = self._forced_look
        if forced is not None and not self._tc_slam_overlay(want):
            self._enter_look(forced, now)
            return
        # L1: an exclusive show states the scene itself. With no pin the
        # look HOLDS rather than following the structural engine — a look
        # change the author did not write is exactly the "unrequested state
        # change" the law counts, and the rendered timeline diff must be 0.
        if self._tc_exclusive():
            return
        if want == self._look:
            return

        # lift / impact / deep are structural: arriving a phrase late reads as
        # the lights not listening to the song.
        immediate = LOOKS[want].immediate
        # idle is the ABSENCE of music, not a mood worth holding — the moment
        # there is something to react to, react. (Without this the room sits
        # dark for LOOK_MIN_S, or a whole phrase, after the track starts.)
        if self._look == "idle":
            immediate = True
        # Structural looks are entered because the SONG is doing something, so
        # they are LEFT the moment it stops: holding LOOK_MIN_S (plus the next
        # phrase edge — up to 23 s) on the way out is what parks the room in
        # breakdown_drift over a full-energy section, or in build_rise over an
        # ordinary groove after a build fizzles. LOOK_MIN_S is hysteresis for
        # the steady family (groove <-> peak), which is where it earns its
        # keep. STRUCT_EXIT_MIN_S is all that remains, to keep a flapping
        # section detector from ping-ponging the room.
        struct_exit = (self._look in STRUCTURAL_LOOKS
                       and (now - self._look_since) >= STRUCT_EXIT_MIN_S)
        # The drop envelope owns the timing of its own aftermath: impact ends
        # when the burst ends, not LOOK_MIN_S later (which would make afterglow
        # unreachable, since the tail is over by then). But the burst boundary
        # is a stopwatch, not a musical event — cutting there dropped the whole
        # rig from full to ambient on an arbitrary off-beat frame. Land it on
        # the next trusted beat instead; with no trusted grid there is nothing
        # to wait for, so it stays immediate. drop_slam / drop_burst keep
        # rendering their own drop_env-driven `tail` branch until it lands.
        if self._look == "impact" and want == "afterglow":
            immediate = self._beat_edge or not self._beat_reliable
            struct_exit = False          # the envelope owns this seam (dev 16)
        # v4 (RD R1 / CHOREOGRAPHY 8.3): burst -> sustain exits impact
        # DETERMINISTICALLY, on the next trusted beat — the same seam
        # treatment as deviation 16, bypassing _section_gate so sustain
        # choreography is never plan-map luck (measured: a 145 s dubstep
        # sustain held in impact because the plan's next boundary sat in the
        # gate's dead zone, while house escaped by accident). The ceremony /
        # gasp / abort machinery is untouched — this is only the look seam.
        if (self._look == "impact" and want == "peak"
                and self._cur_drop_phase == "sustain"):
            immediate = self._beat_edge or not self._beat_reliable
            struct_exit = False
        if immediate:
            self._enter_look(want, now)
            return

        # Punch A: while LOCKED with a section map, non-immediate look changes
        # land within +-1 bar of a plan section boundary instead of on the
        # phrase clock — "the looks change where the music changes" as a
        # number, not a hope. `sect` is None whenever the timeline has no say
        # (unlocked, no sections, sparse map), and every unlocked path below
        # is byte-for-byte the v2 behaviour. Parking the room (want == idle)
        # is about silence, not structure — never held for a boundary.
        sect = None if want == "idle" else self._section_gate()
        if struct_exit:
            # v2 (deviation 15): leave as soon as the claim expires. LOCKED:
            # the structural wants come from the plan's own sections, so the
            # claim expires AT a boundary and the gate costs at most the
            # map's +-1 bar tolerance.
            if sect is None or sect:
                self._enter_look(want, now)
            return
        if (now - self._look_since) < self._look_min_s:
            return                       # hysteresis: the current look holds
        # v4 (RD R2b): a steady-family swap (groove <-> peak) additionally
        # holds for ONE FULL PHRASE — a look change that lasts 2 s reads as
        # a glitch and burns ring novelty for nothing.
        if want in ("groove", "peak") and self._look in ("groove", "peak"):
            phrase_s = (4.0 * self._phrase_bars
                        * max(0.1, min(1.0, self._tl_period)))
            if (now - self._look_since) < phrase_s:
                return
        if sect is not None:
            if sect:
                self._enter_look(want, now)
            return                       # hold for the boundary window
        if self._quantizing(now) and not phrase_edge:
            return                       # wait for the phrase to wrap
        self._enter_look(want, now)

    def _quantizing(self, now: float) -> bool:
        """True while the phrase clock is live enough to schedule against."""
        return (self._beat_reliable and self._last_beat_t > 0.0
                and (now - self._last_beat_t) < QUANTIZE_STALE_S)

    def _section_gate(self):
        """Punch A's boundary window. None = the timeline has no say (no
        lock, no sections, no position, or a map too sparse to wait on) —
        the caller falls back to phrase quantization, i.e. exact v2. Else
        True/False = the position is inside/outside +-1 bar of a plan
        section boundary."""
        model = self._model
        pos = self._tl_pos_beats
        if (model is None or self._tl_conf <= 0.0 or not model.sections
                or pos < 0.0):
            return None
        tol = 4.0                       # +-1 bar in beats (the plans are 4/4)
        prev_d, next_d = 1e9, 1e9
        for s in model.sections:        # sorted by beat
            d = s["beat"] - pos
            if d <= 0.0:
                prev_d = -d
            else:
                next_d = d
                break
        if min(prev_d, next_d) <= tol:
            return True
        # A sparse map must not freeze the room: with the next boundary more
        # than two phrases out, hand back to the phrase clock rather than
        # hold a stale look for half a song.
        if next_d > 2.0 * 4.0 * self._phrase_bars:
            return None
        return False

    def _enter_look(self, name: str, now: float) -> None:
        if name == self._look:
            return
        log.info("Look %s -> %s (energy %.2f, phrase %d)",
                 self._look, name, self._energy, self._phrase_count)
        self._look = name
        self._look_since = now
        # v4 (RD R4): the moment-fallback clock counts bars WITHIN the
        # steady look; a look change re-arms it from here.
        self._fallback_mark = None
        # NOTE: the palette rotation mark is deliberately NOT reset here. It
        # used to be, "so a look never inherits a half-elapsed window" — but
        # rotation needs 4 consecutive phrases (~62 s) inside a rotating look,
        # and every drop, build and breakdown crosses this line. Re-marking on
        # each one meant the counter never reached 4: a whole set ran on the
        # palette it started with. The mark now belongs to the PALETTE (only
        # _rotate_palette moves it), so colour turns over on the phrase clock
        # regardless of how many looks the song passes through.

    def _update_palette(self) -> None:
        with self._lock:
            forced = self._forced_palette
        if forced is not None:
            self._palette = forced
            return
        # L1: the palette is the cheapest large-scale change the rig has
        # (every surface obeys it), which is exactly why an exclusive show
        # authors every step of it. The rotator holds.
        if self._tc_exclusive():
            return
        if self._second_wind:
            return       # RC rec 6: palette HELD between paired drops
        every = LOOKS[self._look].palette_phrases
        if every > 0 and (self._phrase_count - self._palette_phrase_mark) >= every:
            self._rotate_palette()

    def _rotate_palette(self) -> None:
        with self._lock:
            forced = self._forced_palette
        if forced is not None:
            return
        # Punch B: while LOCKED, rotation stays inside the plan's palette
        # family (primary/secondary/family + the section palettes — built at
        # lock time). The variety ring still prevents repeats; when the
        # family is smaller than the ring the oldest colour cycles back in
        # rather than rotation dying (never the CURRENT colour twice).
        pool = (self._palette_pool
                if (self._model is not None and self._tl_conf > 0.0) else ())
        if pool:
            try:
                start = pool.index(self._palette) + 1
            except ValueError:
                start = 0
            pick = fallback = None
            for i in range(len(pool)):
                cand = pool[(start + i) % len(pool)]
                if cand == self._palette:
                    continue
                if fallback is None:
                    fallback = cand
                if cand not in self._palette_ring:
                    pick = cand
                    break
            pick = pick or fallback
            if pick is None:
                # a one-colour family: hold it, and stop retrying this window
                self._palette_phrase_mark = self._phrase_count
                return
            self._palette = pick
        else:
            self._palette = palettes.next_palette(self._palette)
        self._palette_phrase_mark = self._phrase_count
        self._palette_ring.append(self._palette)   # the variety ring sees
        del self._palette_ring[:-3]                #   every palette change
        log.info("Palette -> %s%s", self._palette, " (family)" if pool else "")

    # ══════════════════════════════════════════════════════════════════
    # SONGBRAIN timeline (SONGBRAIN.md section 3). Runs every tick; with no
    # provider (or no lock) every branch below is inert and the published
    # frame keeps its frozen v3 defaults — the v2 show, byte for byte.
    # ══════════════════════════════════════════════════════════════════
    def _poll_view(self, now: float):
        if self._songlock is None:
            return None
        try:
            return self._songlock.view(now)
        except Exception as e:  # noqa: BLE001 - a dead SongLock = v2, not down
            if now - self._view_err_t > 5.0:
                self._view_err_t = now
                log.error("SongLock view failed: %s", e)
            return None

    @staticmethod
    def _conf_cap(conf: float) -> int:
        """Ceremony level the confidence itself licenses. The gasp keeps its
        own harder 0.9 gate on top of this."""
        if conf >= 0.9:
            return 3
        if conf >= 0.75:
            return 2
        if conf >= 0.6:
            return 1
        return 0

    def _update_night_arc(self, now: float) -> None:
        """Slow warm-up/peak/wind-down scalar. Operator override wins; else a
        wall-clock schedule of (hour, value) pairs where hours > 24 mean past
        midnight (config NIGHT_ARC_SCHEDULE). Recomputed once a second."""
        if self._night_arc_override is not None:
            self._night_arc = self._night_arc_override
            return
        if now - self._night_arc_t < 1.0:
            return
        self._night_arc_t = now
        try:
            sched = getattr(cfg, "NIGHT_ARC_SCHEDULE",
                            ((21.0, 0.35), (23.0, 0.75), (24.5, 1.0),
                             (26.5, 1.0), (28.0, 0.4)))
            pts = sorted((float(h), _clip01(float(v))) for h, v in sched)
            if not pts:
                self._night_arc = 0.5
                return
            lt = time.localtime()
            hour = lt.tm_hour + lt.tm_min / 60.0
            if hour < 12.0:
                hour += 24.0        # 0..12 reads as "after midnight tonight"
            if hour <= pts[0][0]:
                self._night_arc = pts[0][1]
            elif hour >= pts[-1][0]:
                self._night_arc = pts[-1][1]
            else:
                for (h0, v0), (h1, v1) in zip(pts, pts[1:]):
                    if h0 <= hour <= h1:
                        f = (hour - h0) / max(1e-6, h1 - h0)
                        self._night_arc = v0 + (v1 - v0) * f
                        break
        except Exception:  # noqa: BLE001 - a bad schedule must not kill ticks
            self._night_arc = 0.5

    def _update_profile(self, state, now: float, model) -> None:
        """frame.profile: the locked song's vibe tag is authoritative and
        applies immediately; unlocked, the crude live guess (BPM band +
        energy) must hold for a dwell before it commits, so a BPM wobble on
        a fill can't flap the room's parameter sheet."""
        if model is not None:
            want = model.profile
            if want != self._profile.name:
                self._profile = profiles.get(want)
                log.info("Profile -> %s (locked vibe)", self._profile.name)
            return
        bpm = float(state.bpm) if self._beat_reliable else 0.0
        bass = float(state.energy_low) > 1.25 * max(float(state.energy_high), 1e-3)
        want = profiles.guess_profile(bpm, self._energy, bass)
        if want != self._prof_want:
            self._prof_want = want
            self._prof_want_since = now
        if (want != self._profile.name
                and now - self._prof_want_since >= self._prof_dwell_s):
            self._profile = profiles.get(want)
            log.info("Profile -> %s (live guess: %.0f BPM, energy %.2f)",
                     self._profile.name, bpm, self._energy)

    def _apply_palette(self, name, alternates=()) -> None:
        """Set the palette through the variety ring: no repeat within the
        last 3 choices — try the alternates (plan secondary, family) before
        giving up and holding the current colour. Unknown names (R4's new
        palettes before S5 lands them) are skipped quietly."""
        with self._lock:
            if self._forced_palette is not None:
                return
        cands = [name] + [a for a in alternates if a]
        for cand in cands:
            cand = str(cand)
            if cand not in palettes.PALETTES or cand == self._palette:
                continue
            if cand in self._palette_ring:
                continue
            self._palette = cand
            self._palette_phrase_mark = self._phrase_count
            self._palette_ring.append(cand)
            del self._palette_ring[:-3]
            log.info("Palette -> %s (plan)", cand)
            return

    def _on_song_lock(self, sid: str, view, now: float) -> None:
        """A NEW song locked: compile its artifacts and reset per-song state."""
        try:
            model = _SongModel(sid, view.songbrain, view.showplan,
                               title=str(getattr(view, "title", "") or ""))
        except Exception as e:  # noqa: BLE001 - a bad artifact = v2, not down
            if sid != self._model_err_id:
                self._model_err_id = sid
                log.error("Song artifacts unusable for %s: %s", sid, e)
            self._model = None
            return
        if not model.drops and not model.sections and model.bpm <= 0.0:
            # An indexed song with no session artifacts (the fingerprint db
            # covers every wav; sessions only exist where autolabel ran).
            # Publishing full timeline_conf over an empty model told the
            # operator the anticipation layer was driving the room when no
            # ceremony could ever arm — treat it exactly like a bad artifact:
            # the layer stays inert (v2), honestly.
            if sid != self._model_err_id:
                self._model_err_id = sid
                log.warning("Song %s locked with no usable artifacts — "
                            "timeline layer stays inert (v2)", sid)
            self._model = None
            return
        if self._cer_stage not in ("", "abort"):
            self._abort_ceremony(now, "song changed")
        # A sustain plateau latched for the PREVIOUS song's section end must
        # not run on under the new one. v4 (RC rec 7b): with an ARC running,
        # the song switch is a SWITCH ARRIVAL, not a tail-out — the blend
        # keeps riding, handed to the loudness-hold (which ends it within
        # ~1.5 s of the DJ actually pulling the energy). Without an arc the
        # v3 behaviour holds verbatim: the tail starts here.
        if self._env_sustain_end_age is not None and self._last_drop_t > 0.0:
            age = now - self._last_drop_t
            if age < self._env_sustain_end_age:
                if self._arc_id:
                    self._env_sustain_end_age = None
                    self._env_collapse_since = 0.0
                    self._env_hold_since = 0.0
                    self._arc_section_bars = -1.0
                    blk = float(self._arc_block_bars) * 4.0
                    self._arc_beats = (math.floor(self._arc_beats / blk)
                                       + 1.0) * blk
                    log.info("Song switch mid-sustain: SWITCH arrival, "
                             "plateau rides on under the loudness-hold")
                else:
                    self._env_sustain_end_age = max(self._env_burst, age)
        self._model = model
        # per-song v4 state: the unplanned-arc escalation ladder and the
        # moment-fallback clock restart with the song (RC rec 3 / RD R4)
        self._arc_drop_n = 0
        self._fallback_mark = None
        self._fallback_flip = False
        self._consumed_drops = set()
        self._moments_done = set()
        self._outro_rotated = set()
        self._seen_section_idx = -2
        # Moment spacing lives in the LOCKED song's own beat indices; carrying
        # the previous song's mark forward ratcheted `_last_moment_beat` up
        # monotonically all night and silently suppressed the whole moment
        # vocabulary from the second song on. A moment still running expires
        # with the song that scheduled it, too.
        self._last_moment_beat = -1e9
        self._moment = ""
        self._moment_t0 = 0.0
        self._moment_until = 0.0
        # a hero slot never survives its song (the moment above was its
        # clock); the night-scoped budgets in _budget do survive.
        self._hero_cue = ""
        self._hero_room = 1.0
        self._hero_phrase = -1
        self._hero_owed_until = -1
        if sid != self._gasp_song_id:
            self._gasp_song_id = sid
            self._gasp_song_spent = 0
        # The plan's palette, through the no-repeat ring. Adjacent-song
        # divergence falls out of the ring: the previous song's colours are
        # still in it, so a colliding plan lands on its secondary/family.
        # The same names become the LOCKED rotation pool (punch B): while
        # this song plays, every rotation picks inside its family.
        fam = model.palette.get("family") or self._profile.palette_family
        pool: list = []
        for cand in (model.palette.get("primary"),
                     model.palette.get("secondary"), *fam,
                     *(s["palette"] for s in model.sections if s["palette"])):
            cand = str(cand or "")
            if cand and cand in palettes.PALETTES and cand not in pool:
                pool.append(cand)
        self._palette_pool = tuple(pool)
        self._apply_palette(model.palette.get("primary"),
                            alternates=(model.palette.get("secondary"), *fam))
        # v4 casting (RD R5): the plan's opening look, applied only near the
        # song's START (a mid-song relock must not yank the room) and only
        # within the steady family — structural looks stay the machine's.
        try:
            pos0 = model.beats_at(float(view.pos_s)) if view.pos_s >= 0 else 1e9
        except Exception:  # noqa: BLE001 - artifacts are third-party JSON
            pos0 = 1e9
        if (model.opening_look in ("groove", "peak") and pos0 <= 32.0
                and self._look in ("idle", "groove", "peak")):
            self._enter_look(model.opening_look, now)
        self._prev_song_id = sid
        log.info("Song locked: %s (profile %s, %d drops, %d sections)",
                 model.title, model.profile, len(model.drops),
                 len(model.sections))

    def _abort_ceremony(self, now: float, why: str) -> None:
        """Never snap-abort: ease the room back to cruise over one bar (R4).
        The eased quantity is room_dim; everything else clears immediately."""
        if self._cer_drop_beat is None and self._cer_stage in ("", "abort"):
            return
        log.info("Ceremony ABORT (%s) at room_dim %.2f", why, self._room_dim)
        if self._cer_slam_t > 0.0 and self._drop_suppress_t1 > now:
            # A SCHEDULED slam is being preempted: release the analyzer-drop
            # suppression window it armed, or the aborted ceremony swallows
            # the real drop for the next ~8 s — no slam ever fires AND the
            # analyzer's late reactive drop is discarded, so the room's one
            # drop authority goes silent across the loudest moment of the
            # song. Clamp to `now` rather than zero both ends: echoes of a
            # slam that DID fire (cer_slam_t already 0) keep their window.
            self._drop_suppress_t1 = now
        self._abort_from = self._room_dim
        self._abort_t0 = now
        self._cer_drop_beat = None
        self._cer_level = 0
        self._cer_stage = "abort"
        self._cer_gasp_on = False
        self._cer_pose = ""
        self._cer_slam_t = 0.0
        self._cer_rearm_block_t = now + 8.0

    def _absorb_manual_drop(self, now: float) -> None:
        """The operator hit D: their drop ABSORBS any armed ceremony instead
        of fighting it. Without this the trench kept dimming the berserk the
        operator just asked for, the gasp could black the room out in the
        middle of it, and the scheduled slam re-triggered the envelope they
        already had. The hit is FULL — snap bright, mirroring _fire_slam;
        the abort ease is for ceremonies ending WITHOUT a drop."""
        if self._cer_drop_beat is not None:
            if self._cer_slam_t > 0.0:
                # The slam was already scheduled (~1 beat out): the operator
                # simply beat it to the punch — this IS that drop. Consume it
                # so the schedule cannot fire it a second time.
                self._consumed_drops.add(self._cer_drop_beat)
            log.info("Ceremony absorbed by a manual drop (beat %s)",
                     self._cer_drop_beat)
            self._cer_drop_beat = None
            self._cer_level = 0
            self._cer_stage = ""
            self._cer_gasp_on = False
            self._cer_pose = ""
            self._cer_slam_t = 0.0
            self._cer_rearm_block_t = now + 8.0
        # The operator owns the drop timeline now: any pending suppression
        # window belonged to a slam that no longer speaks for the room.
        self._drop_suppress_t0 = 0.0
        self._drop_suppress_t1 = 0.0
        self._room_dim = 1.0            # the hit is FULL — snap bright

    # v4.2 (CHOREOGRAPHY 9.5): the four hit variants, and the plan-reveal
    # words that prefer one (a plan may still say which reveal a drop
    # wears; the ring keeps consecutive drops from repeating it).
    _HIT_VARIANTS = ("wall", "down", "scatter", "cross")
    _REVEAL_HITS = {"unison_pop": "wall", "ripple_lr": "cross",
                    "bloom_center": "down", "front_vs_floor": "scatter"}

    def _pick_hit(self, preferred: str | None = None) -> None:
        """Assign the drop that just latched its hit variant (9.5): the
        preferred variant when it has not been worn recently, else the
        first of the four the session ring has not seen — 4 drops always
        show >= 3 distinct hits (in fact all four). `preferred=""` forces
        the v4.1 hit (soft impacts, the kill switch); the layer is gated
        on DROP_ARCS_ENABLED like the rest of v4, so switching arcs off
        restores the pre-variant show frame for frame."""
        if preferred == "" or not self._arc_enabled:
            self._hit_cur = ""
            return
        hit = preferred if preferred in self._HIT_VARIANTS else ""
        if not hit or hit in self._hit_ring:
            for cand in self._HIT_VARIANTS:
                if cand not in self._hit_ring:
                    hit = cand
                    break
            else:                        # ring corrupted: rotate blindly
                hit = self._HIT_VARIANTS[self._drop_count
                                         % len(self._HIT_VARIANTS)]
        self._hit_ring.append(hit)
        del self._hit_ring[:-3]          # remember 3 => all 4 cycle
        self._hit_cur = hit

    def _fire_slam(self, now: float, model, drop, period: float,
                   reslam: bool = False) -> None:
        """The scheduled slam instant arrived: t=0 of the room's one drop
        envelope is set AT that instant (SONGBRAIN 1.7/3), making the hit
        acoustically exact instead of 3-10 s late. The v2 impact language
        renders it unchanged from here. `reslam` (RC rec 7a): a high-tier
        slam >= 8 bars into a sustain re-enters IMPACT with the same arc,
        escalation +1 and the block counter reset."""
        t0 = self._cer_slam_t if self._cer_slam_t > 0.0 else now
        gasped = self._cer_gasp_on          # captured before the reset below
        self._last_drop_t = t0
        self._slam_fired_t = t0             # this envelope owns the drop:
        #                                     late reactive echoes stay
        #                                     suppressed until it ends
        self._drop_count += 1
        sustain_end_age = None
        if model is not None and period > 0.0:
            end_beat = model.section_end_beat(drop["beat"] + 0.5)
            if end_beat is not None:
                sustain_end_age = max(0.0, (end_beat - drop["beat"]) * period)
        self._latch_envelope(sustain_end_age)
        self._arc_begin(now, planned=drop, reslam=reslam)
        # v4.2 (9.5): the scheduled slam wears the next hit variant; the
        # plan's reveal word states a preference, the ring enforces the
        # never-recent rule. A RE-SLAM re-enters IMPACT, so it rotates too.
        self._pick_hit(self._REVEAL_HITS.get(str(drop.get("reveal", "")),
                                             None))
        # Reveal-variant cycling (variety ring): a repeated identical drop
        # wears a different reveal until all four have been seen. Published
        # to no surface yet — S5's wave consumes it; the ring keeps session
        # history from day one so its first night already varies.
        reveal = str(drop.get("reveal", "unison_pop"))
        if reveal in self._reveal_ring:
            for cand in ("unison_pop", "ripple_lr", "bloom_center",
                         "front_vs_floor"):
                if cand not in self._reveal_ring:
                    reveal = cand
                    break
        self._reveal_ring.append(reveal)
        del self._reveal_ring[:-3]
        self._consumed_drops.add(drop["beat"])
        self._cer_drop_beat = None
        self._cer_level = 0
        self._cer_stage = ""
        self._cer_gasp_on = False
        self._cer_pose = ""
        self._cer_slam_t = 0.0
        self._room_dim = 1.0            # the hit is FULL — snap bright
        log.info("SLAM fired on schedule (beat %d, gasp %s, sustain %s)",
                 drop["beat"], "yes" if gasped else "no",
                 f"{sustain_end_age:.1f}s" if sustain_end_age else "open")

    def _update_ceremony(self, state, now: float, model, view, conf: float,
                         pos_beats: float, period: float) -> tuple:
        """The pre-drop ceremony state machine (R4 rank 1, normative timeline:
        -16 bars trench -> -8 strip -> -4 convergence -> -1 bar blinks ->
        -1 beat gasp -> 0 slam). Returns (bars_to_drop, published_level,
        dim_target). The STAGE itself is not a frame field: surfaces derive
        it from drop_ceremony + bars_to_drop, which cannot skew against each
        other the way a separate enum could."""
        # L1: an exclusive authored show writes its own approach, its own
        # void and its own impact as a SEQUENCE of per-beat events (the
        # brief's §3 template). `ceremony.drop` is refused by the validator
        # for such a file, so there is no planned slam to prepare and the
        # whole state machine is inert — no trench, no strip, no
        # convergence, no blinks, no gasp, and no 3-second envelope that
        # governs 2.6 s of a 35-second drop and then hands the room to a
        # ring (RL-diagnosis §2).
        if self._tc_exclusive():
            if self._cer_stage not in ("", "abort"):
                self._abort_ceremony(now, "authored show owns the clock")
            return -1.0, 0, 1.0
        # candidate drop
        drop = None
        if model is not None and pos_beats >= 0.0:
            for d in model.drops:
                if d["beat"] in self._consumed_drops:
                    continue
                if d["beat"] >= pos_beats - 0.5:
                    drop = d
                    break
            if (self._cer_slam_t > 0.0 and self._cer_drop_beat is not None
                    and (drop is None
                         or drop["beat"] != self._cer_drop_beat)):
                # A frozen slam is about to fire (<= ~1.25 beats away): the
                # ARMED drop stays the candidate even as pos_beats slides
                # past beat + 0.5. A live grid a shade slow schedules the
                # slam a hair late, and letting the candidate age out first
                # aborted the ceremony ON the drop — the room's one slam
                # swallowed by its own bookkeeping.
                for d in model.drops:
                    if d["beat"] == self._cer_drop_beat:
                        drop = d
                        break
        bars = (drop["beat"] - pos_beats) / 4.0 if drop is not None else -1.0

        armed = self._cer_drop_beat is not None
        wled = self._active_effect == "wled_builtin"
        if armed:
            changed = drop is None or drop["beat"] != self._cer_drop_beat
            jump = (not changed) and bars > self._trench_bars + 2.0
            if (model is None or conf < self._cer_abort_conf or wled
                    or changed or jump):
                self._abort_ceremony(
                    now, "lock lost" if (model is None
                                         or conf < self._cer_abort_conf)
                    else "wled_builtin" if wled else "position jump")
                armed = False

        # arming: -16 bars out, gated on confidence / budget / wled
        if (not armed and drop is not None and not wled
                and 0.0 <= bars <= self._trench_bars
                and now >= self._cer_rearm_block_t
                and conf >= self._cer_min_conf
                and self._cer_stage != "abort"):
            lvl = min(int(drop["ceremony"]), int(self._profile.ceremony_cap),
                      self._conf_cap(conf))
            if lvl >= 3 and not self._budget.ok("ceremony3",
                                                self._cer3_per_hour, 3600.0,
                                                now, self._night_arc):
                lvl = 2                 # exhausted budget degrades one level
            if lvl >= 3:
                self._budget.spend("ceremony3", now)
            self._cer_drop_beat = drop["beat"]
            self._cer_level = lvl
            self._cer_stage = ""
            self._cer_confirm_checked = False
            self._cer_confirmed = False
            self._cer_gasp_on = False
            self._cer_slam_t = 0.0
            # v4.3 (10.1): FOCUS <-> apron-dip on the reveal ring. Priced
            # like every other rare gesture — the dip is a statement, and a
            # statement made every four minutes is a habit. The surface
            # refuses it outright on an uncalibrated rig; the flag check
            # here only stops the budget being spent on nothing (the
            # Director still owns no fixture knowledge beyond config).
            self._cer_pose = ""
            if lvl >= 2:
                self._cer_ring += 1
                if (self._cer_ring % 2 == 1 and _apron_config_ok()
                        and self._budget.ok("apron_cer", 2, 3600.0, now,
                                            self._night_arc)):
                    self._cer_pose = "apron"
                    self._budget.spend("apron_cer", now)
            armed = True
            log.info("Ceremony ARMED: drop at beat %d, %.1f bars out, "
                     "level %d (plan %d, conf %.2f)",
                     drop["beat"], bars, lvl, drop["ceremony"], conf)

        dim_target = 1.0
        published = 0
        if not armed or drop is None:
            return bars, published, dim_target

        # degrade-only re-evaluation: confidence sagging mid-ceremony lowers
        # the gestures; it never upgrades a ceremony already in flight.
        lvl = min(self._cer_level, self._conf_cap(conf))
        self._cer_level = lvl
        published = lvl
        beats_to = drop["beat"] - pos_beats

        stage = ""
        if lvl >= 3 and bars <= self._trench_bars:
            stage = "trench"
        if lvl >= 3 and bars <= self._strip_bars:
            stage = "strip"
        if lvl >= 2 and bars <= self._conv_bars:
            stage = "converge"
        if lvl >= 1 and bars <= self._blink_bars:
            stage = "blinks"

        # -4 bars: the fingerprint re-confirmation the gasp requires (R2's
        # wrong-repeat locks are exactly the failure this catches).
        if bars <= self._conv_bars and not self._cer_confirm_checked:
            self._cer_confirm_checked = True
            self._cer_confirmed = (view is not None
                                   and view.confirm_age_s <= self._confirm_max_age)
            if not self._cer_confirmed:
                log.info("Gasp vetoed at -4 bars: last confirm %.1fs ago",
                         view.confirm_age_s if view else -1.0)

        # schedule the slam instant once the drop is ~a beat out; freeze it so
        # position jitter cannot smear t=0 (R2: position p90 is 30 ms — the
        # estimate at -1 beat is as good as it gets).
        if beats_to <= 1.25 and self._cer_slam_t <= 0.0 and period > 0.0:
            self._cer_slam_t = now + max(0.0, beats_to) * period
            self._drop_suppress_t0 = self._cer_slam_t - 4.0
            self._drop_suppress_t1 = self._cer_slam_t + 8.0

        # THE GASP: one beat of room-wide dark. Gates (all of them): level
        # >= 2, timeline_conf >= 0.9, fingerprint re-confirmed at -4 bars,
        # beat grid trusted (beat_lead_ok), the per-song budget, no
        # wled_builtin. Any miss = no gasp, blinks carry straight into the
        # slam — a missing gesture, never a wrong one.
        gasp_budget = int(self._budget_gasp_max())
        if (not self._cer_gasp_on and self._cer_slam_t > 0.0
                and now >= self._cer_slam_t - period
                # A gasp needs most of its beat left to read as a GESTURE: a
                # gate (beat_lead_ok, the re-confirm) turning true only tens
                # of ms before the slam yields a 70 ms flicker, which is a
                # WRONG gesture, not a late one. Below 60% of a beat, skip
                # it — blinks carry straight into the slam, as designed.
                and now <= self._cer_slam_t - 0.6 * period
                and lvl >= 2
                and conf >= self._gasp_min_conf
                and self._cer_confirmed
                and self._beat_lead_ok
                and self._gasp_song_spent < gasp_budget):
            self._cer_gasp_on = True
            self._gasp_song_spent += 1
            log.info("THE GASP: dark for one beat (%.0f ms)", period * 1000.0)
        if self._cer_gasp_on and now < self._cer_slam_t:
            stage = "gasp"

        # the slam
        if self._cer_slam_t > 0.0 and now >= self._cer_slam_t:
            # v4 (RC rec 7 / RD R2c): a plan drop firing while the previous
            # envelope is still speaking. HIGH tier >= 8 bars into a sustain
            # = a licensed RE-SLAM (impact re-entry, escalation +1, blocks
            # reset — a DJ double-drop reads as a bigger second hit). Every
            # other mid-envelope re-fire becomes a 1-bar re-hit ACCENT: full
            # impact re-entry over a live plateau was exactly the churn RD
            # measured. Analyzer echoes keep their existing suppression.
            ph, env = self._drop_envelope(now)
            if env > 0.3 and ph in ("hit", "burst", "sustain"):
                bars_in = ((now - self._last_drop_t)
                           / (4.0 * max(0.1, period)))
                if (ph == "sustain" and bars_in >= self._reslam_min_bars
                        and str(drop.get("tier", "")) == "high"):
                    self._fire_slam(now, model, drop, period, reslam=True)
                else:
                    self._rehit(now, drop, period)
                return -1.0, 0, 1.0
            self._fire_slam(now, model, drop, period)
            return -1.0, 0, 1.0

        self._cer_stage = stage
        # dim target per stage. The trench is RELATIVE: room_dim multiplies
        # the grand master, and the profile's cruise level is the surfaces'
        # business, so the trench asks for trench_depth/cruise_dim of
        # whatever the room is doing — the perceived slide R4 wants without
        # the Director seizing absolute brightness authority it doesn't have.
        if stage:
            ratio = _clip01(self._profile.trench_depth
                            / max(self._profile.cruise_dim, 1e-3))
            ratio = max(0.05, ratio)
            if lvl >= 3:
                if stage == "trench":
                    span = max(1e-6, self._trench_bars - self._strip_bars)
                    frac = _clip01((self._trench_bars - bars) / span)
                    dim_target = 1.0 + (ratio - 1.0) * frac
                elif stage in ("strip", "converge", "blinks"):
                    dim_target = ratio
            if stage == "gasp":
                dim_target = 0.0
        return bars, published, dim_target

    def _rehit(self, now: float, drop, period: float) -> None:
        """RD R2c: a plan drop re-firing into a live envelope becomes a
        1-bar RE-HIT accent (surfaces: snap + white pop on `moment ==
        "re_hit"`), never a full impact re-entry. Any armed ceremony exits
        through the single abort ease — the one exit both machines share
        (RC rec 6) — and the drop is consumed so it cannot re-schedule."""
        self._consumed_drops.add(drop["beat"])
        self._abort_ceremony(now, "re-hit accent (envelope still live)")
        self._moment = "re_hit"
        self._moment_t0 = now
        self._moment_until = now + 4.0 * max(0.1, period)
        log.info("Plan drop at beat %d -> 1-bar re-hit accent", drop["beat"])

    def _budget_gasp_max(self) -> int:
        m = self._model
        if m is not None:
            try:
                return int(m.budgets.get("gasp_max_per_song",
                                         self._gasp_per_song))
            except (TypeError, ValueError):
                pass
        return self._gasp_per_song

    def _fire_moment(self, name: str, now: float, bars: int, period: float,
                     pos_beats: float) -> None:
        """One-shot moment, layered over the running look. Afterglow
        discipline: nothing fires while the drop envelope is live (the tail
        is the drop still speaking), and moments keep their minimum spacing."""
        if self._moment:
            return
        if self._drop_envelope(now)[0] != "none":
            return
        min_beats = self._moment_min_beats
        m = self._model
        if m is not None:
            try:
                min_beats = float(m.budgets.get("moment_min_beats", min_beats))
            except (TypeError, ValueError):
                pass
        if pos_beats - self._last_moment_beat < min_beats:
            return
        self._moment = name
        self._moment_t0 = now
        self._moment_until = now + max(1, bars) * 4.0 * max(0.1, period)
        self._last_moment_beat = pos_beats
        log.info("Moment: %s (%d bar%s)", name, bars, "s" if bars != 1 else "")

    def _update_moments(self, now: float, model, conf: float,
                        pos_beats: float, period: float) -> float:
        """Moments + section-entry gestures. Returns the breakdown pre-dim
        target (1.0 = none) so the caller can fold it into room_dim."""
        if self._moment and now >= self._moment_until:
            self._moment = ""
        # L1: under an exclusive show every moment, every section gesture
        # and every palette step is AUTHORED. The fallback injector already
        # stood down under a hard lock (v1.x); the section-entry palettes
        # and the plan's own moments do so now too, because both fire on a
        # clock the author did not write.
        if self._tc_exclusive():
            self._seen_section_idx = -2
            return 1.0
        if model is None or pos_beats < 0.0 or conf < 0.7:
            self._seen_section_idx = -2
            return 1.0

        # section entries: chorus = unison_hit moment (+ surfaces read the
        # moment for their brightness lift); plan palettes follow sections.
        idx = model.section_index_at(pos_beats)
        entered = None
        if self._seen_section_idx == -2:
            self._seen_section_idx = idx     # adopt, never fire on arrival
        elif idx != self._seen_section_idx:
            self._seen_section_idx = idx
            if 0 <= idx < len(model.sections):
                entered = model.sections[idx]
        if entered is not None and self._cer_stage in ("", "abort"):
            if entered.get("palette"):
                self._apply_palette(entered["palette"])
            if entered.get("label") == "chorus":
                self._fire_moment("unison_hit", now, 1, period, pos_beats)

        # planned moments from the show plan (phrase placement was the
        # compiler's job; we fire within 2 beats of the mark or not at all)
        ceremony_busy = self._cer_stage not in ("", "abort")
        for m in model.moments:
            key = (m["name"], m["beat"])
            if key in self._moments_done:
                continue
            if m["beat"] > pos_beats:
                break
            self._moments_done.add(key)
            if pos_beats - m["beat"] <= 2.0 and not ceremony_busy:
                self._fire_moment(m["name"], now, m["bars"], period, pos_beats)

        # v4 moment fallback (CHOREOGRAPHY 8.4 / RD R4): 8 bars of groove or
        # peak with no moment fired earns an injected call_response /
        # room_wave, priced by the novelty budget — measured moments fired
        # per song were 1-4 against plans placing up to 9, with unison_hit
        # and spotlight at ZERO. _fire_moment's own spacing + afterglow
        # discipline still gate it, so a drop tail is never talked over.
        if self._fallback_mark is None:
            self._fallback_mark = pos_beats
        # v4.1: a designated scissor-hero phrase (8.5) is the LASER's — the
        # fallback never talks over the slot _update_heroes is about to arm.
        hero_slot = (self._look == "peak"
                     and (self._phrase_count % self._hero_every)
                     == self._hero_every - 1)
        # TIMECODE §3: under a hard lock the AUTHORED cue list conducts and
        # the generative machinery renders under it. The injected fallback
        # moment is the one generative voice that would talk OVER the
        # author — it fires on a clock of its own and takes the single
        # moment slot an authored accent needs — so it stands down. Nothing
        # else in this pass does: palettes, pre-dims and section gestures
        # are exactly the delegated texture the craft brief asks for.
        if (self._look in ("groove", "peak") and not self._moment
                and self._tc_state != "LOCKED_HARD"
                and not ceremony_busy and not hero_slot
                and pos_beats - max(self._last_moment_beat,
                                    self._fallback_mark)
                >= self._fallback_beats
                and self._drop_envelope(now)[0] == "none"
                and self._budget.ok("moment_fallback", 6, 600.0,
                                    now, self._night_arc)):
            name = "room_wave" if self._fallback_flip else "call_response"
            self._fallback_flip = not self._fallback_flip
            # v4.3 (CHOREOGRAPHY 10.1): CROWD DIP joins the rotation — but
            # only at PEAK, only with a calibrated zone, and only three
            # times a night (base 2 x the night-arc allowance tops out at
            # 3): the beams coming down off the ceiling and washing the
            # floor at the crowd's feet is the rarest thing the rig can do,
            # and the room has to have earned it. It TAKES this fallback
            # slot rather than adding one, so the moment rate is unchanged.
            if (self._look == "peak" and _apron_config_ok()
                    and self._budget.ok("crowd_dip", 2, 8.0 * 3600.0, now,
                                        self._night_arc)):
                name = "crowd_dip"
            bars = {"room_wave": 2, "crowd_dip": 2}.get(name, 1)
            self._fire_moment(name, now, bars, period, pos_beats)
            if self._moment == name:
                self._budget.spend("moment_fallback", now)
                if name == "crowd_dip":
                    self._budget.spend("crowd_dip", now)
                self._fallback_mark = pos_beats

        # breakdown pre-dim (1 bar early) + outro palette pre-rotation
        predim = 1.0
        nxt = None
        for s in model.sections:
            if s["beat"] > pos_beats:
                nxt = s
                break
        if nxt is not None:
            gap = nxt["beat"] - pos_beats
            if nxt["section"] == "breakdown" and gap <= 4.0:
                frac = _clip01((4.0 - gap) / 4.0)
                predim = 1.0 + (self._predim_level - 1.0) * frac
            if (nxt["label"] == "outro" and gap <= 4.0
                    and nxt["beat"] not in self._outro_rotated):
                self._outro_rotated.add(nxt["beat"])
                self._rotate_palette()      # pre-rotate for the DJ blend
        return predim

    # ══════════════════════════════════════════════════════════════════
    # TIMECODE — the hand-authored show (TIMECODE.md §2 hard lock, §3
    # playback). show/timecode.py owns the file, the anchor evidence and
    # the cue policy; everything here is the LAYER over songlock's states
    # and the SINK the player conducts through.
    #
    # The layer is one substitution. `_update_timecode` runs at the top of
    # _update_beat_authority — the single place the raw SongLockView enters
    # the Director — and, once LOCKED_HARD, hands back a view of its own:
    # the hard-locked identity, the grid clock's position and a pinned
    # confidence. Every consumer downstream (beat authority, ceremony,
    # moments, the published frame) then does exactly what it always did,
    # and gets §2's three promises for free:
    #
    #   rival switching DISABLED      — the substituted view never changes
    #                                   song_id, so nothing downstream can
    #                                   act on a rival that wins the search
    #   sticky-coast demotion DISABLED— it never leaves state LOCKED, and
    #                                   its confidence never sags
    #   position on the grid clock    — pos_s free-runs from the anchor and
    #                                   moves only by <=20 ms nudges
    #
    # There are exactly four ways out (§2), and they are the four checks in
    # `_tc_exit_reason`. A famine is not one of them; a rival is not one of
    # them. That is the recognition contract: once the room has PROVED it
    # knows this song, it does not change its mind because the evidence got
    # quiet for a while.
    # ══════════════════════════════════════════════════════════════════

    # ── registration + operator API (any thread) ──────────────────────
    def attach_timecode(self, shows) -> int:
        """Register the loaded show files (soundserver does this at boot,
        and again when a background precompute finishes). Replaces the
        registry wholesale; a show currently conducting keeps conducting
        only if its file is still in the new set."""
        try:
            reg = tuple(s for s in (shows or ()) if s is not None)
        except TypeError:
            reg = ()
        # v1.3 identity: every show's content key, resolved from the same
        # fingerprint DB the live `song_id` comes out of, BEFORE the
        # registry goes live. load_registry does this too; doing it here
        # as well is what makes the guarantee hold for every caller —
        # a test, a bench script, the background precompute re-attach.
        # Cheap (one npz header read) and never fatal.
        try:
            tc.resolve_song_keys(reg)
        except Exception as e:      # noqa: BLE001 - names still work
            log.warning("TIMECODE: song_key resolution failed (%s) — show "
                        "files fall back to name matching", e)
        with self._lock:
            self._tc_shows = reg
            self._tc_whynot = None
            self._tc_whynot_song = ""
        if self._tc_show is not None and self._tc_show not in reg:
            self._tc_release_req = "show file reloaded"
        log.info("TIMECODE: %d show file%s registered%s%s", len(reg),
                 "" if len(reg) == 1 else "s",
                 "" if self._tc_enabled else " (TIMECODE_ENABLED is off)",
                 "".join("\n    %s -> song_key %s (%s), source %s"
                         % (s.song, s.key or "NONE (name matching only)",
                            s.key_source or "unresolved",
                            os.path.basename(s.source_file)) for s in reg))
        return len(reg)

    def timecode_shows(self) -> tuple:
        with self._lock:
            return self._tc_shows

    def timecode_release(self, why: str = "operator") -> bool:
        """One of §2's four exits, asked for from another thread (manual
        relock, panic, the REST release). Consumed on the tick thread."""
        if not self._tc_state:
            return False
        self._tc_release_req = str(why or "operator")
        return True

    def timecode_preview(self, song: str, t: float) -> dict:
        """Bench preview (§3): dispatch the authored scene at `t` — every
        state cue up to there, plus any one-shot within a hair of it.

        The dispatch itself is QUEUED for the tick thread (the same rule the
        busk moment queue follows: FastAPI threads never write render
        state), so this returns what WILL fire, computed from the file."""
        if not self._tc_enabled:
            # The tick thread is the only thing that drains the queue, and
            # with the layer off it never looks: refuse here rather than
            # accept a dispatch that would never happen.
            return {"ok": False, "error": "TIMECODE_ENABLED is off"}
        show = self._tc_find_show(song)
        if show is None:
            return {"ok": False, "error": "no show file for %r" % song}
        try:
            t = float(t)
        except (TypeError, ValueError):
            return {"ok": False, "error": "bad preview time %r" % t}
        if t < 0.0 or (show.end_s > 0.0 and t > show.end_s + 60.0):
            return {"ok": False, "error": "preview time %.3f is outside the "
                                          "show" % t}
        window = float(getattr(cfg, "TIMECODE_PREVIEW_TOL_S", 0.2))
        cues = [c for c in show.state_cues_at(t)]
        cues += [c for c in show.cues
                 if not c.is_state and t - window <= c.t_s <= t + window]
        with self._lock:
            self._tc_preview_q = (show, t)
        return {"ok": True, "song": show.song, "t": round(t, 4),
                "cues": [{"i": c.i, "t_s": round(c.t_s, 4), "label": c.label,
                          "track": c.track, "action": c.action,
                          "params": dict(c.params), "state": c.is_state}
                         for c in sorted(cues, key=lambda c: (c.t_s, c.i))]}

    def timecode_show(self, song: str):
        """The registered show file for `song` (title, file name or key),
        or None. The REST layer's lookup — one spelling of the rule."""
        return self._tc_find_show(song)

    def _tc_find_show(self, song: str):
        """`song` may be a title, a show FILE name, or a content key. The
        file name is this lookup's own affordance (the REST layer takes
        one); everything else goes through the v1.3 identity ladder, so
        the operator's lookup and the live arm agree by construction."""
        reg = self.timecode_shows()
        want = tc._norm_name(song)
        if want:
            for s in reg:
                if want in (tc._norm_name(s.path.rsplit("/", 1)[-1]),
                            tc._norm_name(s.path.rsplit("\\", 1)[-1])):
                    return s
        show, _how, _misses = tc.resolve_show(reg, song, song)
        return show

    def timecode_state(self) -> dict:
        """What the dashboard's NOW PLAYING lock LED and /show/timecode
        read. Cheap: no numpy, no file access, no lock held over work."""
        show, player = self._tc_show, self._tc_player
        res = self._tc_last_result
        out = {
            "enabled": bool(self._tc_enabled),
            "shows": len(self.timecode_shows()),
            "state": ("HARD" if self._tc_state == "LOCKED_HARD"
                      else self._tc_state),
            "song": show.song if show is not None else "",
            "pos_s": round(self._tc_position(time.perf_counter()), 3)
            if self._tc_state else -1.0,
            "confirms": int(self._tc_confirms),
            "confirm_n": int(show.confirm_n) if show is not None else 0,
            "anchors": len(show.anchors) if show is not None else 0,
            "anchor_next": int(self._tc_anchor_i),
            "reseeds": int(self._tc_reseeds),
            "nudge_ms": round(self._tc_nudge_total * 1000.0, 1),
            "cues": len(show.cues) if show is not None else 0,
            "fired": player.fired_count if player is not None else 0,
            "song_key": show.key if show is not None else "",
            # ── v2.0: what an operator needs to see about an AUTHORED show
            # that owns the clock. `authority` says whether the generative
            # layer is standing down; `steps` and `gate_refused` say whether
            # the note-resolution layer is actually landing. A refused gate
            # step degrades to a size stab rather than to nothing, so it is
            # never a fault the room shows — but it IS a number the
            # validator promised would be zero.
            "authority": (getattr(show, "authority", "shared")
                          if show is not None else ""),
            "exclusive": bool(self._tc_exclusive()),
            "source_cues": (len(getattr(show, "source_cues", ()) or ())
                            if show is not None else 0),
            "expanded": (len(getattr(show, "expanded", ()) or ())
                         if show is not None else 0),
            "steps": int(self._tc_steps),
            # two numbers on purpose (open issue 7): `gate_refused` is what
            # the ROOM rendered as a size stab (the published frame's
            # number, from dmx.laser_authored), `gate_refused_dispatch` is
            # the Director's own branch, which degrades nothing.
            "gate_refused": int(self._tc_gate_pub),
            "gate_refused_dispatch": int(self._tc_gate_refused),
            "strobe_budget_s": round(self.strobe_budget_for(), 2),
            "bed_level": (round(float(getattr(show, "bed_level", 1.0)), 3)
                          if show is not None else 1.0),
        }
        if show is not None and getattr(show, "schedule", None) is not None:
            out["laser_schedule"] = {
                "events": len(show.schedule),
                "lead_ms": round(show.schedule.lead_s * 1000.0, 1),
                "live": bool(self._tc_state == "LOCKED_HARD")}
        # v1.3: "locked hard on a song, and no show file claims it" — the
        # failure that used to be an absence. Present ONLY while it is
        # true; entering REFINING clears it.
        wn = self._tc_whynot
        if wn is not None:
            out["why_not"] = dict(wn)
        # v1.5: the hard lock is healthy AND the tracker has been naming a
        # different song for a while. A SEPARATE key on purpose — the
        # WHY-NOT channel means "the authored show is not driving the
        # room", guarantee 4 promises none is recorded while REFINING or
        # HARD, and this is the opposite situation: the show IS driving the
        # room, correctly, and the operator should know the room and the
        # tracker have parted company. Present ONLY while it is true.
        dis = self._tc_disagreement()
        if dis is not None:
            out["tracker_disagrees"] = dis
        if res is not None:
            out["last_anchor"] = {
                "i": int(res.anchor_i), "t": round(float(res.t), 3),
                "outcome": res.outcome, "score": round(float(res.score), 3),
                "offset_ms": round(float(res.offset_s) * 1000.0, 1),
                "reseed": bool(res.reseed)}
        if player is not None and player.log:
            last = player.log[-1]
            out["last_cue"] = {"i": last.i, "label": last.label,
                               "track": last.track, "action": last.action,
                               "t_s": round(last.t_s, 3),
                               "error_ms": round(last.error_s * 1000.0, 1),
                               "ok": bool(last.ok), "detail": last.detail}
        return out

    # ── the layer (tick thread) ───────────────────────────────────────
    def _tc_position(self, now: float) -> float:
        """Where the authored show thinks we are, in show-file seconds."""
        if self._tc_state == "LOCKED_HARD":
            return self._tc_pos0 + (now - self._tc_t0)
        if self._tc_state == "REFINING" and self._view is not None:
            return float(self._view.pos_s) + self._tc_off
        return -1.0

    def _update_timecode(self, state, now: float, dt: float, view):
        """One pass of the timecode layer. Returns the view the rest of the
        Director should consume — the raw one, or the hard lock's."""
        if not self._tc_enabled or (not self._tc_shows and not self._tc_state):
            # Nothing authored, nothing running: the layer does not even
            # keep a band ring. A rig with no show files pays exactly one
            # branch per tick for TIMECODE existing.
            return view
        # The live half of the anchor evidence, at the Director's own rate.
        # frame_counter dedupes: we tick at 100 Hz over an 86 Hz analyzer,
        # and a repeated frame must not weight a window twice.
        if state is not None:
            # `or -1` would have turned counter 0 into -1, and the analyzer
            # wraps its counter (& 0xFF), so every 256th frame opted itself
            # OUT of the ring dedupe and got pushed twice — double-weighting
            # one frame of evidence in whatever window it landed in. A
            # counter of 0 is a perfectly good counter; only a MISSING one
            # is -1.
            fc = getattr(state, "frame_counter", None)
            try:
                fc = -1 if fc is None else int(fc)
            except (TypeError, ValueError):
                fc = -1
            self._tc_bands.push(now, getattr(state, "fft_bands", ()), fc)
        quiet = (state is not None
                 and float(getattr(state, "sample_smth", 0.0)) < SILENCE_LEVEL)
        if quiet:
            if self._tc_silent_since <= 0.0:
                self._tc_silent_since = now
        else:
            self._tc_silent_since = 0.0

        with self._lock:
            preview = self._tc_preview_q
            self._tc_preview_q = None
        if preview is not None:
            self._tc_run_preview(preview[0], preview[1], now)

        if not self._tc_state:
            self._tc_maybe_enter(view, now)
            return view
        why = self._tc_exit_reason(now)
        if why:
            self._tc_exit(why, now)
            return view
        if self._tc_state == "REFINING":
            self._tc_refine(view, now)
            return view                      # the raw view still governs
        return self._tc_hard(view, now)

    def _tc_maybe_enter(self, view, now: float) -> None:
        """§2: when songlock's incumbent is a timecoded song, enter
        REFINING. Nothing else changes — the generative show runs normally
        and no cue fires, because the position is not proven yet."""
        if view is None or not getattr(view, "song_id", ""):
            return
        if view.state not in ("LOCKED", "DRIFTING", "HOLDING"):
            return
        if self._blackout:
            return          # PANIC is held: the room is dark, on purpose
        # An exit is a DECISION about this song, and it has to stick for
        # longer than one tick. Without the cool-down a manual relock (or a
        # panic + resume) would hand the room straight back to the show the
        # operator just took it away from, because the tracker is still
        # sitting on the same confident lock.
        if (str(view.song_id) == self._tc_block_song
                and now < self._tc_block_until):
            return
        if _clip01(float(view.conf)) < self._tc_min_conf:
            return
        if float(view.pos_s) < 0.0:
            return
        title = str(getattr(view, "title", "") or "")
        show, how, misses = tc.resolve_show(self.timecode_shows(), title,
                                            str(view.song_id))
        if show is None:
            # §2 DIAGNOSABILITY (v1.3): the room is confidently locked to a
            # song and NO show file claims it. Before v1.3 that was a
            # `return` — silent, once per tick, forever — and it is how the
            # live test lost a whole show while three gates stayed green.
            # It is now a recorded fact, published through timecode_state().
            self._tc_why_not(view, title, how, misses, now)
            return
        if show.expectations is None and not _follows(view):
            if self._tc_song != str(view.song_id):
                self._tc_song = str(view.song_id)
                log.warning("TIMECODE: %r has a show file but no anchor "
                            "expectations — it cannot be hard-locked "
                            "(run `python -m show.timecode precompute %s`)",
                            show.song, os.path.basename(show.path))
            # Matched, but unarmable. Also a why-not: from the room's side
            # "the show never came up" looks identical either way, and the
            # dashboard should not make anyone go read a log to tell them
            # apart.
            self._tc_why_not(view, title, "no anchor expectations",
                             (show.near_miss(title, str(view.song_id)),),
                             now, show=show)
            return
        self._tc_clear_why_not()
        if how == "title~":
            log.warning("TIMECODE: live title %r is not %r exactly — matched "
                        "%s by tolerant name (no content key: %s is not in "
                        "the fingerprint DB)", title, show.song,
                        os.path.basename(show.path),
                        os.path.basename(show.source_file))
        self._tc_show = show
        self._tc_song = str(view.song_id)
        self._tc_title = str(getattr(view, "title", "") or show.song)
        self._tc_state = "REFINING"
        self._tc_off = 0.0
        self._tc_pending = False
        self._tc_pending_res = None
        self._tc_confirms = 0
        self._tc_reseeds = 0
        self._tc_nudge_total = 0.0
        self._tc_last_result = None
        self._tc_period = show.beat_s
        self._tc_matcher = (None if _follows(view) else
                            tc.AnchorMatcher(show, show.expectations))
        self._tc_player = tc.TimecodePlayer(show, self,
                                            tick_s=1.0 / max(1, self._fps))
        pos = float(view.pos_s)
        if _follows(view):
            self._tc_enter_hard(view, now)
            return
        self._tc_anchor_done = 0
        self._tc_anchor_i = self._tc_anchor_from(pos, now)
        a_i = self._tc_anchor_i
        retro = a_i < len(show.anchors) and show.anchors[a_i].t <= pos \
            - tc.SIG_POST_S
        log.warning("TIMECODE REFINING: %r at %.2f s — %d cues waiting on "
                    "%d consecutive anchor confirms, from anchor %d/%d "
                    "(%.3f s)%s", show.song, pos, len(show.cues),
                    show.confirm_n, a_i + 1, len(show.anchors),
                    show.anchors[a_i].t if a_i < len(show.anchors) else -1.0,
                    " — RETRO, its evidence is still in the ring"
                    if retro else "")

    # ── §2 diagnosability (v1.3) ──────────────────────────────────────
    #
    # THE FAILURE THIS EXISTS FOR. On the live rig, INZO - Overthinker
    # locked at conf 1.00 and the hard lock never armed, because the title
    # SongLock published was the songbrain artifact's name ("auto INZO -
    # Overthinker") and the show file is authored "INZO - Overthinker".
    # `matches()` returned False on every tick and `_tc_maybe_enter`
    # returned — no log line, no state, nothing to look at. The engine had
    # no way to SAY "I am locked to a song and none of my show files
    # claims it", so the only symptom was an absence, and an absence
    # reproduces on no harness.
    #
    # Now that exact situation is a record: the live title, the live
    # song_id, and every registered show's near-miss. Once per song (an
    # error log at 100 Hz is its own outage), published through
    # timecode_state() so the dashboard shows it without anyone reading a
    # log file.
    def _tc_clear_why_not(self) -> None:
        if self._tc_whynot is not None or self._tc_whynot_song:
            self._tc_whynot = None
            self._tc_whynot_song = ""

    def _tc_why_not(self, view, title: str, how: str, misses, now: float,
                    show=None) -> None:
        sid = str(view.song_id)
        if self._tc_whynot_song == sid:
            return                          # said once, for this song
        self._tc_whynot_song = sid
        reason = {
            "none": "no show file claims this song",
            "ambiguous": "more than one show file would claim this song "
                         "— refusing to guess",
        }.get(how, how)
        near = [dict(m) for m in (misses or ())][:8]
        self._tc_whynot = {
            "song_id": sid, "title": title,
            "state": str(getattr(view, "state", "")),
            "conf": round(_clip01(float(view.conf)), 3),
            "pos_s": round(float(view.pos_s), 3),
            "min_conf": round(float(self._tc_min_conf), 3),
            "reason": reason, "how": str(how),
            "shows": len(self.timecode_shows()),
            "show": show.song if show is not None else "",
            "wall": time.time(), "near": near,
        }
        log.error("TIMECODE WHY-NOT: songlock is %s on %r (song_id %s, conf "
                  "%.2f, pos %.1f s) and %s. %s",
                  self._tc_whynot["state"], title, sid or "-",
                  self._tc_whynot["conf"], self._tc_whynot["pos_s"], reason,
                  " | ".join("%s [%s]: %s" % (m.get("show"), m.get("file"),
                                              m.get("why")) for m in near)
                  or "no show files are registered")

    def _tc_consume(self, i: int) -> None:
        """Anchor `i` has been answered. It is spent — and it stays spent
        even though its audio sits in the ring for another ten-odd seconds:
        asking one anchor twice is not two witnesses, it is one witness
        counted twice, and `confirm_n` counts WITNESSES. This is what keeps
        the retro selection below from re-confirming the very anchor a
        re-seed just used to move the position (which would confirm, every
        time, by construction)."""
        self._tc_anchor_i = i + 1
        self._tc_anchor_done = max(self._tc_anchor_done, i + 1)

    def _tc_anchor_from(self, pos: float, now: float = -1.0) -> int:
        """Which anchor to ask next, from position `pos` at wall time `now`.

        The rule was "the first anchor still ahead of `pos`", and that rule
        cost the user 21 seconds a night. Overthinker's first anchor is at
        5.335 s; songlock's recognition lands somewhere in 3.6-7.4 s
        depending on the room, and a lock arriving after 5.835 s
        (5.335 + SIG_POST_S) found that anchor already behind it, skipped
        it, and waited for 26.667 s. Measured over six real-server boots:
        three armed at ~6.0 s and three at ~27.0 s, off nothing but which
        side of one instant the fingerprinter happened to land. To the
        operator that is not a distribution, it is "sometimes it does not
        hard lock".

        THE EVIDENCE WAS NEVER GONE. The band ring holds ten-odd seconds of
        live audio (its ACTUAL span, read from LiveBands.span — the config
        knob sizes it in rows, not seconds), so at a 7 s lock the 5.335 s
        anchor's whole patch — and its whole +-tol search — is still
        sitting in memory, ALREADY RECORDED, waiting to be asked. So ask
        it: prefer the OLDEST unspent anchor whose confirm scan is still
        fully resident, and fall back to the first anchor ahead when
        nothing behind us can be answered any more.

        Three things this deliberately does NOT change:

          * WHAT AN ANSWER IS. The retro-confirm runs `AnchorMatcher.confirm`
            on the same ring, the same patch, the same per-anchor bar and
            the same calibration as a live one — `resident()` is strictly
            stronger than the `ready()` a live confirm clears, so if
            anything it is scored on MORE evidence. There is no retro
            discount, no lowered `confirm_n`, and no arming on an
            unconfirmed position.
          * WHICH ANCHORS ARE AVAILABLE. Only ones never asked before
            (`_tc_anchor_done`) — see _tc_consume.
          * WHEN IT IS ASKED. At the two moments the engine already picks
            an anchor: entering REFINING, and after a re-seed has moved the
            position out from under the old choice. There is no per-tick
            re-scan, and none is needed: an anchor's believed wall instant
            is FIXED once the position is, the ring's trailing edge only
            ever advances, so an anchor that is not resident now can never
            become resident later. Residency decays; it does not arrive.

        ORDERING — oldest first, and this is a decision, not an accident.
        Several passed anchors can be resident at once (a lock landing at
        30 s on a show with anchors at 22 and 27), and they ARE independent
        evidence: different instants, different patches, different rivals.
        Taking the oldest and letting the ordinary per-tick path walk
        forward consumes every one of them within a few ticks — 10 ms
        apart, so a `confirm_n: 3` show arms on all three inside 30 ms
        rather than waiting out two more anchors. Oldest-first, rather than
        best-first or newest-first, because:
          1. it is the order the anchors would have been asked in had the
             lock arrived on time, so the sequence of `_tc_off` corrections
             — and therefore what every later anchor is scored against — is
             the one the engine is already tested for;
          2. a newer anchor confirmed first would shift the position that
             the older ones are then judged against, which is exactly how
             independent evidence stops being independent;
          3. the oldest resident anchor is the one about to fall out of the
             ring. It is the only ordering that never loses a witness.
        """
        show, m = self._tc_show, self._tc_matcher
        if show is None:
            return 0
        first = self._tc_anchor_done
        nxt = len(show.anchors)
        for i in range(first, len(show.anchors)):
            if show.anchors[i].t > pos - tc.SIG_POST_S:
                nxt = i
                break
        if m is None or now < 0.0 or not self._tc_retro:
            return nxt
        for i in range(first, nxt):
            # Where our position says anchor i happened, in wall time. The
            # projection is the same one _tc_score makes at every live
            # anchor; it just reaches further back, and it is only as good
            # as the assumption that the tracker's clock ran at 1.0 over
            # that stretch — which is the ring's own depth, seconds, not
            # minutes.
            if m.resident(i, self._tc_bands, now - (pos - show.anchors[i].t)):
                return i
        return nxt

    def _tc_score(self, pos: float, now: float):
        """Score the due anchor, in two phases (see AnchorMatcher).

        PHASE 1, as soon as the anchor's own +-tol window is in the past:
        confirm. A confirm consumes the anchor and we are done.

        PHASE 2, only after a strong miss: re-seed — and that needs
        RESEED_WINDOW_S of audio on BOTH sides of where we think the anchor
        was. If our position is running early the anchor has not been
        played yet, so the anchor stays PENDING until the window exists (or
        until the deadline, at which point it is consumed unanswered). This
        is the whole reason a +3 s mis-seed is correctable: the evidence
        arrives three seconds after we first ask for it, and the anchor is
        still there waiting for it.

        Returns the AnchorResult, or None while nothing is answerable.
        """
        show, m = self._tc_show, self._tc_matcher
        if show is None or m is None or self._tc_anchor_i >= len(show.anchors):
            return None
        i = self._tc_anchor_i
        a = show.anchors[i]
        if pos < a.t + tc.SIG_POST_S + 0.05:
            return None                       # its own audio is still ahead
        wall_t = now - (pos - a.t)             # when our position says it was
        if not self._tc_pending:
            res = m.confirm(i, self._tc_bands, wall_t)
            if res.outcome == tc.UNREADY:
                # no evidence yet at all: hold, but not forever
                if pos > a.t + tc.SIG_POST_S + self._tc_wait_s:
                    self._tc_consume(i)
                return None
            if res.outcome == tc.CONFIRM \
                    or self._tc_state == "LOCKED_HARD":
                # Under the hard lock a non-confirm is just a non-confirm:
                # §2 allows anchors to NUDGE the grid clock and nothing
                # else, so there is no question left for a wide search to
                # answer and no reason to spend one.
                self._tc_consume(i)
                self._tc_last_result = res
                return res
            self._tc_pending = True            # -> phase 2
            self._tc_pending_res = res
        # phase 2
        if not m.reseed_ready(self._tc_bands, wall_t) \
                and pos <= a.t + tc.SIG_POST_S + self._tc_wait_s:
            return None                        # the window is still filling
        res = m.reseed(i, self._tc_bands, wall_t)
        self._tc_consume(i)
        self._tc_pending = False
        self._tc_pending_res = None
        self._tc_last_result = res
        return res

    def _tc_refine(self, view, now: float) -> None:
        """REFINING: the fingerprint's position, corrected by anchors, until
        confirm_n consecutive confirms earn the hard lock."""
        if view is None or view.state not in ("LOCKED", "DRIFTING", "HOLDING") \
                or str(view.song_id) != self._tc_song:
            self._tc_exit("lock lost before it was proven", now)
            return
        pos = float(view.pos_s) + self._tc_off
        res = self._tc_score(pos, now)
        if res is None or res.outcome == tc.UNREADY:
            return
        show = self._tc_show
        if res.outcome == tc.CONFIRM:
            self._tc_off -= res.offset_s          # live late => we are ahead
            self._tc_confirms += 1
            self._tc_last_confirm_t = now
            log.info("TIMECODE anchor %d/%d CONFIRM (score %.3f, %+.0f ms) "
                     "— %d/%d", res.anchor_i + 1, len(show.anchors),
                     res.score, res.offset_s * 1000.0, self._tc_confirms,
                     show.confirm_n)
            if self._tc_confirms >= show.confirm_n:
                self._tc_enter_hard(view, now)
            return
        self._tc_confirms = 0
        if res.outcome == tc.MISS and res.reseed:
            self._tc_off -= res.offset_s
            self._tc_reseeds += 1
            new_pos = float(view.pos_s) + self._tc_off
            self._tc_anchor_i = self._tc_anchor_from(new_pos, now)
            log.warning("TIMECODE anchor %d MISS -> RE-SEED %+.3f s (score "
                        "%.3f): position was %.2f, now %.2f", res.anchor_i,
                        -res.offset_s, res.score, pos, new_pos)
        else:
            log.info("TIMECODE anchor %d %s (score %.3f) — confirms reset",
                     res.anchor_i, res.outcome, res.score)

    def _tc_install_model(self, show, now: float) -> None:
        """Give the timeline layer a model built from the SHOW FILE, when
        the song has no usable songbrain artifacts of its own.

        Without this the room would hard-lock a song it can name, at a
        position it has proved, and still publish timeline_conf 0 — because
        the whole SongBrain layer is gated on having a compiled model. The
        show file carries everything that gate actually needs: a verified
        constant grid a human stood behind (so grid_confidence and
        bpm_octave_confidence are 1.0 and _grid_vouches passes — this IS
        the strongest grid claim in the building), a duration, and a name.
        It carries no drops and no sections on purpose: the ceremony and the
        planned-moment machinery stay inert, because under a hard lock the
        AUTHOR schedules those, not the compiler.

        Never installed over real artifacts: a song with a songbrain.json
        keeps it, and the authored cues ride on top of the show it produces.
        """
        if self._model is not None or self._tc_model:
            return
        nbeats = max(1, int(round((show.end_s - show.downbeat0_s)
                                  / max(1e-6, show.beat_s))))
        sb = {
            "name": show.song, "duration_s": show.end_s,
            "bpm": {"global": show.bpm, "variable": False},
            "grid": {"beats_per_bar": show.beats_per_bar,
                     "grid_confidence": 1.0, "bpm_octave_confidence": 1.0,
                     "disputed": False},
            "segments": [{"start": show.downbeat0_s, "end": show.end_s,
                          "start_beat": 0, "end_beat": nbeats,
                          "start_bar": 0, "section": "steady", "label": ""}],
        }
        sp = {"beats_per_bar": show.beats_per_bar}
        try:
            model = _SongModel(self._tc_song, sb, sp, title=show.song)
        except Exception as e:  # noqa: BLE001 - a model is a bonus, not a gate
            log.error("TIMECODE: could not build a model from %r (%s)",
                      show.song, e)
            return
        # The profile is the room's parameter sheet, not a creative choice:
        # the show file may name one, and otherwise the live guess we are
        # already running is FROZEN for the show (a hand-authored set should
        # not have its parameter sheet flapping under it).
        want = str(getattr(show, "profile", "") or "")
        model.profile = want if want in profiles.PROFILES else self._profile.name
        self._model = model
        self._tc_model = True
        log.info("TIMECODE: song model built from the show file (%0.4f BPM, "
                 "%d beats, profile %s)", show.bpm, nbeats, model.profile)

    def _tc_enter_hard(self, view, now: float) -> None:
        """LOCKED_HARD. From here the room is running the author's show."""
        pos = float(view.pos_s) + self._tc_off
        self._tc_pos0, self._tc_t0 = pos, now
        self._tc_state = "LOCKED_HARD"
        self._tc_hard_t0 = now
        self._tc_last_confirm_t = now
        # L1 arms HERE, not at REFINING: before the lock nothing authored
        # may fire, so the generative show is still the only show and must
        # keep running. `_excl_cast` freezes the three rings at whatever
        # the room was wearing on this instant, so from here the published
        # auto cast cannot change on a clock the author did not write.
        self._tc_excl = bool(getattr(self._tc_show, "is_exclusive", False))
        if self._tc_excl:
            self._excl_cancel_generative(now)
        f = self._frame
        self._excl_cast = (f.mover_program, f.laser_cue, f.led_program)
        self._tc_steps = 0
        self._tc_gate_refused = 0
        # The gate meter starts the show cold: from here the budget is the
        # HEADER's and the spend is the show's own authored windows, so
        # whatever the generative room billed before the lock is not this
        # show's. `_strobe_song` re-keys on exit and resets it back.
        self._strobe_song = ""
        self._strobe_used = 0.0
        self._tc_gate_stat0 = None
        self._tc_gate_pub = 0
        self._tc_laser_state = {"L": {}, "R": {}}
        del self._accents[:]
        self._tc_install_model(self._tc_show, now)
        if self._tc_player is not None:
            self._tc_player.reset()
            self._tc_player.seek(pos, now, reassert=True, why="hard lock")
        log.warning("TIMECODE LOCKED_HARD: %r at %.3f s — the authored show "
                    "is conducting (%d cues, %s authority, rivals and "
                    "demotion disabled)", self._tc_show.song, pos,
                    len(self._tc_show.cues),
                    getattr(self._tc_show, "authority", "shared"))
        if self._tc_excl:
            log.warning("TIMECODE AUTHORITY EXCLUSIVE: heroes, ring rotation, "
                        "fallback moments, the ceremony/drop envelope, the "
                        "palette rotator and the structural look engine are "
                        "INERT until this show ends — every change of room "
                        "state from here traces to a cue")

    def _excl_cancel_generative(self, now: float) -> None:
        """L1 (gate 7): every generative ONE-SHOT WITH A CLOCK dies at the
        LOCKED_HARD boundary, so the wire is the author's from the first
        locked frame.

        THE FAILURE THIS EXISTS FOR. The gate-7 panic run: PANIC at 190.0 s
        released the lock, the generative room came back and fired a
        `heartbeat` moment, the operator re-armed — and at 230.809 s, deep
        inside a re-established LOCKED_HARD, the moment reached its own
        expiry and published `moment heartbeat -> ""`. One unrequested
        state change under the lock, from a clock started before the lock
        existed. Every standing-down guard was already correct and none of
        them could see it: `_update_moments` stands the INJECTOR down under
        exclusive authority, `_update_heroes` stands the SCHEDULER down —
        but both of those decide whether to START something, and the thing
        that spoke had already started. The moment's own expiry line runs
        ABOVE the exclusive return, because a moment must always be able to
        end.

        So the boundary itself clears them: entering LOCKED_HARD under
        `authority: exclusive` cancels the moment in flight (whichever
        machine armed it — a planned moment, an injected fallback, a busk
        press, a re-hit, a scissor hero), the busk moment still queued for
        its beat, the gasp waiting to be armed, and the hero cast that
        would have to unwind on a clock of its own. It also re-anchors the
        fallback clock, so the first thing the generative layer measures
        after the show ends is the show ending, not a mark from before it.

        Nothing here can start anything: it is all clearing. An AUTHORED
        moment cannot be lost to it, because the player is reset and
        re-seeked below this line — every cue the show wants at this
        instant is dispatched after the room has been emptied.
        """
        killed = []
        if self._moment:
            killed.append(self._moment)
        self._moment = ""
        self._moment_t0 = 0.0
        self._moment_until = 0.0
        # the two busk queues are written from the request thread too, so
        # they are cleared under the same lock every other writer takes
        with self._lock:
            if self._busk_moment_q is not None:
                killed.append("queued:%s" % (self._busk_moment_q[0],))
            self._busk_moment_q = None
            if self._busk_gasp_arm > 0.0:
                killed.append("queued:gasp")
            self._busk_gasp_arm = 0.0
        if self._hero_cue:
            killed.append("hero:%s" % self._hero_cue)
        self._hero_cue = ""
        self._hero_room = 1.0
        self._hero_phrase = -1
        # the injected-fallback clock counts from HERE, not from whatever
        # the generative room was doing before the lock
        self._fallback_mark = None
        if killed:
            log.warning("TIMECODE AUTHORITY EXCLUSIVE: cancelled %d "
                        "generative one-shot(s) still in flight at the lock "
                        "(%s) - the author owns the wire from this frame",
                        len(killed), ", ".join(killed))

    # ── §2 diagnosability (v1.5): the tracker's dissent ───────────────
    #
    # THE FAILURE THIS EXISTS FOR. Gate 4's sticky case: Overthinker
    # LOCKED_HARD, the stream switched to Angst, the tracker named Angst at
    # Angst t~7.4 s — and NOW PLAYING went on publishing "auto INZO -
    # Overthinker" for another 23 seconds. Every part of that is CORRECT.
    # §2 disables rivals and demotion under the hard lock on purpose: the
    # room is conducting a hand-authored cue list off a grid clock, and a
    # cue list that can be taken away by whatever the fingerprinter thinks
    # this second is not a hard lock. It is also indefensible as a thing to
    # show an operator, because the disagreement was PUBLISHED — playing
    # .title said Angst, tc_song said Overthinker, in the same payload —
    # and the only way to notice was to compare two fields by eye.
    #
    # So: record it. Not act on it. Nothing below changes the lock, the
    # position, the cue list or any exit; the four exits are still the four
    # exits and RE-SEARCH is still the operator's button. This only gives
    # the dashboard something to SAY.
    def _tc_dis_clear(self) -> None:
        self._tc_dis_song = ""
        self._tc_dis_title = ""
        self._tc_dis_state = ""
        self._tc_dis_conf = 0.0
        self._tc_dis_pos = -1.0
        self._tc_dis_since = 0.0
        self._tc_dis_held = 0.0

    def _tc_note_disagreement(self, view, now: float) -> None:
        """Is the tracker confidently naming a DIFFERENT song, and since
        when? Called once per tick under the hard lock, on the RAW view —
        `self._view` is the substituted one by the time anyone else reads
        it, and the substituted view says the locked song by definition, so
        it can never see this.

        "Confidently" is the same bar `_tc_maybe_enter` uses to decide a
        song is worth REFINING on (a live state above TIMECODE_REFINE_MIN_
        CONF). That is the point: this advisory fires exactly when the
        tracker has found something the engine WOULD have armed on, had the
        room not already been conducting. A HOLDING coast at conf 0.2 is
        not dissent, it is the tracker having a quiet moment, and an
        advisory that cried wolf at those would be off by the second week.
        """
        ok = (view is not None
              and str(getattr(view, "song_id", "") or "")
              and str(view.song_id) != self._tc_song
              and str(getattr(view, "state", "")) in ("LOCKED", "DRIFTING",
                                                      "HOLDING")
              and _clip01(float(getattr(view, "conf", 0.0)))
              >= self._tc_min_conf)
        # Both log lines below are rate-limited together. A tracker that
        # flaps between two songs would otherwise write one line per tick,
        # and a log at 100 Hz is its own outage — the same lesson v1.3's
        # once-per-song WHY-NOT learned. The ADVISORY is the contract; the
        # log is a courtesy, and it is allowed to say less.
        def _say(*a) -> None:
            if now - self._tc_dis_log_t >= self._tc_dis_min:
                self._tc_dis_log_t = now
                log.warning(*a)

        if not ok:
            # Agreement (or a tracker with nothing to say) ENDS it — the
            # advisory is a live reading, not a strike on a record.
            if self._tc_dis_song:
                _say("TIMECODE: the tracker agrees again (%r) — clearing "
                     "the disagreement advisory", self._tc_title)
                self._tc_dis_clear()
            return
        sid = str(view.song_id)
        if sid != self._tc_dis_song:
            self._tc_dis_song = sid
            self._tc_dis_since = now
            _say("TIMECODE: LOCKED_HARD is conducting %r but the tracker "
                 "now names %r (song_id %s, conf %.2f). The hard lock does "
                 "NOT follow rivals (§2) — the room keeps the authored show "
                 "until RE-SEARCH, panic, the song's end or silence.",
                 self._tc_title, str(getattr(view, "title", "") or ""), sid,
                 _clip01(float(view.conf)))
        self._tc_dis_title = str(getattr(view, "title", "") or "")
        self._tc_dis_state = str(getattr(view, "state", "") or "")
        self._tc_dis_conf = _clip01(float(view.conf))
        self._tc_dis_pos = float(getattr(view, "pos_s", -1.0))
        # Measured on the TICK thread's clock, not the publish thread's:
        # "how long the engine has WATCHED them disagree". timecode_state()
        # then needs no clock of its own, so a slow REST poll can never
        # report a duration the tick loop never observed — and if the tick
        # loop stalls this stops growing, which is the honest answer.
        self._tc_dis_held = max(0.0, now - self._tc_dis_since)

    def _tc_disagreement(self) -> "dict | None":
        """The published advisory, or None. Read by timecode_state()."""
        if self._tc_state != "LOCKED_HARD" or not self._tc_dis_song:
            return None
        held = self._tc_dis_held
        if held < self._tc_dis_min:
            return None            # a switch takes a moment; let it settle
        mine = self._tc_title or (self._tc_show.song
                                  if self._tc_show is not None else "")
        theirs = self._tc_dis_title or self._tc_dis_song or "another song"
        return {
            # WHAT THE TRACKER HEARS.
            "song_id": self._tc_dis_song, "title": self._tc_dis_title,
            "conf": round(self._tc_dis_conf, 3),
            "state": self._tc_dis_state,
            "pos_s": round(self._tc_dis_pos, 3),
            "for_s": round(held, 1), "after_s": round(self._tc_dis_min, 1),
            # WHAT THE ROOM IS CONDUCTING. Its position is `pos_s` at the
            # top of the same payload — published once, so the two can
            # never be seen to disagree with each other.
            "locked_song": mine, "locked_song_id": self._tc_song,
            "show": (self._tc_show.song if self._tc_show is not None else ""),
            # ... and the same four words the WHY-NOT chip already speaks,
            # so a dashboard can paint this without a second vocabulary.
            # `severity` is deliberately a THIRD word: "miss" is the red
            # chip for a show that could not arm, "info" is the quiet one,
            # and this is neither — the lock is healthy and doing exactly
            # what it promised, and the operator still needs to look.
            "code": "TRACKER DISAGREES", "severity": "warn",
            "source": "director",
            "text": "the room is conducting %r and the tracker hears %r "
                    "(conf %.2f) — %.0f s" % (mine, theirs,
                                              self._tc_dis_conf, held),
            "detail": "hit RE-SEARCH to hand the room to the tracker. The "
                      "hard lock ignores rivals by design (TIMECODE.md §2) "
                      "and will hold this show until RE-SEARCH, panic, the "
                      "authored end + grace, or 10 s of silence.",
            "wall": time.time(),
        }

    def _tc_hard(self, view, now: float):
        """LOCKED_HARD: the grid clock owns the position, anchors may only
        nudge it, and the cue list conducts."""
        if _follows(view):
            return self._tc_follow(view, now)
        self._tc_note_disagreement(view, now)
        pos = self._tc_pos0 + (now - self._tc_t0)
        res = self._tc_score(pos, now)
        if res is not None and res.outcome == tc.CONFIRM:
            # §2: micro phase nudges ONLY. A confirm that wants more than
            # the cap gets the cap — a hard lock that can be walked a
            # second at a time by one noisy anchor is not a hard lock.
            d = max(-self._tc_nudge_max, min(self._tc_nudge_max, res.offset_s))
            self._tc_pos0 -= d
            pos -= d
            self._tc_nudge_total += abs(d)
            self._tc_last_confirm_t = now
            if abs(d) > 0.0005:
                log.info("TIMECODE nudge %+.1f ms (anchor %d, score %.3f)",
                         -d * 1000.0, res.anchor_i, res.score)
        elif res is not None and res.outcome != tc.UNREADY:
            # A miss NEVER demotes: it is logged, and the show goes on.
            log.info("TIMECODE anchor %d %s under the hard lock (score %.3f)"
                     " — position held", res.anchor_i, res.outcome, res.score)
        if self._tc_player is not None:
            self._tc_player.advance(pos, now)
        return self._tc_view(view, now, pos)

    def _tc_follow(self, view, now: float):
        """The show's clock runs at the music's speed and leans towards the
        tracker's position; it only jumps when the music did."""
        dt = max(0.0, now - self._tc_t0)
        if view.song_id:
            self._tc_rate = view.scale
            self._tc_last_confirm_t = now - float(view.confirm_age_s)
        pos = self._tc_pos0 + self._tc_rate * dt
        err = float(view.pos_s) - pos if view.song_id else 0.0      # lost for a moment: play on
        jump = abs(err) > TC_JUMP_S
        if jump:
            log.warning("TIMECODE: the music jumped %+.1f s, following", err)
            pos += err
        else:
            pos += max(-TC_LEAN * dt, min(TC_LEAN * dt, err))
        self._tc_pos0, self._tc_t0 = pos, now
        if self._tc_player is not None:
            if jump:
                self._tc_player.reset()
                self._tc_player.seek(pos, now, reassert=True, why="the music jumped")
            else:
                self._tc_player.advance(pos, now)
        return replace(self._tc_view(view, now, pos), scale=self._tc_rate)

    def _tc_view(self, view, now: float, pos: float):
        """The substituted view — the whole hard lock, in one object."""
        conf = max(self._tc_conf,
                   _clip01(float(view.conf)) if view is not None else 0.0)
        age = max(0.0, now - self._tc_last_confirm_t)
        if view is not None and str(view.song_id) == self._tc_song:
            return replace(view, state="LOCKED", conf=conf, pos_s=pos,
                           scale=1.0, confirm_age_s=age)
        # The tracker has gone somewhere else entirely (a rival won its
        # search, or the thread died). It does not get a vote.
        return SongLockView(
            state="LOCKED", song_id=self._tc_song, title=self._tc_title,
            conf=conf, pos_s=pos, scale=1.0, confirm_age_s=age,
            songbrain=(view.songbrain if view is not None else None),
            showplan=(view.showplan if view is not None else None))

    def _tc_exit_reason(self, now: float) -> str:
        """§2's four exits — and only those four."""
        if self._tc_release_req:
            why, self._tc_release_req = self._tc_release_req, ""
            return why
        if self._blackout:
            return "panic"
        v = self._view
        if _follows(v) and str(v.song_id) != self._tc_song:
            self._tc_gone_t = self._tc_gone_t or now
            if v.song_id or now - self._tc_gone_t > TC_GONE_S:
                return TC_GONE
        else:
            self._tc_gone_t = 0.0
        show = self._tc_show
        if show is not None and self._tc_state == "LOCKED_HARD":
            end = show.end_s
            if end > 0.0 and self._tc_position(now) > end + self._tc_end_grace:
                return "song ended (+%.0f s grace)" % self._tc_end_grace
        if self._tc_silent_since > 0.0 \
                and now - self._tc_silent_since > self._tc_silence_exit:
            return "total silence for %.0f s" % self._tc_silence_exit
        return ""

    def _tc_exit(self, why: str, now: float) -> None:
        was, show = self._tc_state, self._tc_show
        self._tc_block_song = self._tc_song
        # the cool-down is for decisions a person made, not for a paused song
        self._tc_block_until = now + (0.0 if why == TC_GONE else self._tc_cooldown)
        if self._tc_player is not None:
            self._tc_player.release(now)
        if self._tc_model:
            # The model was OURS, built from the show file. It goes with the
            # show: leaving it behind would keep the timeline layer claiming
            # a song nothing is tracking any more.
            self._model = None
            self._tc_model = False
        self._tc_state = ""
        self._tc_show = None
        self._tc_player = None
        self._tc_matcher = None
        # the generative layers resume on the very next tick: a show that
        # ends must leave the room exactly as generative as it found it
        self._tc_excl = False
        self._excl_cast = ()
        self._tc_laser_state = {"L": {}, "R": {}}
        del self._accents[:]
        self._tc_song = ""
        self._tc_title = ""
        self._tc_confirms = 0
        self._tc_off = 0.0
        self._tc_period = 0.0
        self._tc_release_req = ""
        self._tc_pending = False
        self._tc_pending_res = None
        self._tc_anchor_done = 0
        self._tc_dis_clear()
        self._tc_bands.clear()
        if was:
            log.warning("TIMECODE %s released: %s (%r)", was, why,
                        show.song if show is not None else "")

    def _tc_run_preview(self, show, t: float, now: float) -> None:
        """The queued bench preview, on the tick thread."""
        player = self._tc_player
        if player is None or player.show is not show:
            player = tc.TimecodePlayer(show, self, tick_s=1.0 / max(1, self._fps))
        fired = player.preview(t, now)
        log.warning("TIMECODE PREVIEW %r @ %.3f s: %d cue%s dispatched",
                    show.song, t, len(fired), "" if len(fired) == 1 else "s")

    # ── the sink: what an authored cue actually DOES ──────────────────
    #
    # Every branch below calls the SAME thing auto mode or the operator
    # calls. There is no timecode renderer, no timecode look engine and no
    # timecode envelope: a cue is a hand-written call to machinery that was
    # already there, which is why a show file can only ask for things the
    # room already knows how to do.
    def timecode_dispatch(self, cue, *, wall_t: float, now: float,
                          pos: float, preview: bool = False) -> tuple:
        t, a, p = cue.track, cue.action, cue.params
        period = self._tc_period or self._tl_period or self._beat_period()
        pos_beats = ((pos - self._tc_show.downbeat0_s) / max(1e-6, period)
                     if self._tc_show is not None else self._tl_pos_beats)
        if t == "look":
            # "auto" RELEASES the pin, exactly as it does on every other
            # track (movers/lasers/ceiling already spelled it this way).
            # Without it a show file had no way to hand a look back: it
            # pinned once and the structural engine was mute for the rest
            # of the song, which is half of gate blocker 2.
            name = str(p["name"])
            if a == "look":
                ok = self.force_look(None if name in ("auto", "") else name)
                return ok, "" if ok else "unknown look"
            ok = self.force_palette(None if name in ("auto", "") else name)
            return ok, "" if ok else "unknown palette"
        # ── v2.0: the expanded step (RL-BRIEF §4.1) ──────────────────
        # Every pattern and every gesture is expanded AT LOAD into these,
        # and each one is dispatched individually — the missed-cue policy
        # applies per EVENT, so a jump past a step drops that step and
        # nothing else.
        if a == "step":
            return self._tc_step(cue, wall_t, now, period, pos_beats)
        if t == "lasers" and a == "state":
            return self._tc_laser_statement(cue)
        if a in ("pattern", "gesture"):
            # containers: the loader expands them and removes them from the
            # dispatch list, so reaching here means an expansion was skipped
            return False, ("%s.%s is a container — it expands at load and "
                           "never dispatches" % (t, a))
        if t == "movers":
            if a == "program":
                name = str(p["name"])
                ok = self.set_mover_override(None if name in ("auto", "")
                                             else name)
                return ok, "" if ok else "unknown mover program"
            if a == "pose":
                name = str(p["name"])
                ok = self.set_pose(None if name in ("auto", "") else name)
                return ok, "" if ok else self._tc_busk_hint("pose refused")
            ok = self.set_dim("movers", float(p["level"]))
            return ok, "" if ok else self._tc_busk_hint("dim refused")
        if t == "lasers":
            if a == "cue":
                name = str(p["name"])
                ok = self.set_laser_override(None if name in ("auto", "")
                                             else name)
                return ok, "" if ok else "unknown laser cue"
            if a == "arm":
                self.arm_lasers(bool(p["on"]))
                return True, ""
            ok = self.set_dim("lasers", float(p["level"]))
            return ok, "" if ok else self._tc_busk_hint("dim refused")
        if t == "ceiling":
            if a == "program":
                name = str(p["name"])
                ok = self.set_led_override(None if name in ("auto", "")
                                           else name)
                return ok, "" if ok else "unknown LED program"
            ok = self.set_dim("ceiling", float(p["level"]))
            return ok, "" if ok else self._tc_busk_hint("dim refused")
        if t == "triangle" and a == "dim":
            # v2.0 (RL-fixture-envelope §7.4): the booth's own level, at
            # last authorable. It inherits state re-assertion, release on
            # show end and the busk gate from SHOW_DIM_SURFACES; the
            # TRI slider stays as a second multiplier on the wire.
            ok = self.set_dim("triangle", float(p["level"]))
            return ok, "" if ok else self._tc_busk_hint("dim refused")
        if t == "room":
            if a == "hold":
                return self.timecode_hold(str(p["carrier"]), True, now)
            if a == "release":
                return self.timecode_hold(str(p["carrier"]), False, now)
            if a == "strobe_rate":
                ok = self.set_strobe_rate(float(p["level"]))
                return ok, "" if ok else self._tc_busk_hint("strobe rate")
            ok = self.set_speed(float(p["level"]))
            return ok, "" if ok else self._tc_busk_hint("speed")
        if t in ("moment", "triangle"):
            lead = cue.lead_s()
            return self._tc_moment(str(p["name"]), int(p.get("bars", 0) or 0),
                                   wall_t - lead, now, period, pos_beats)
        if t == "accent":
            return self._tc_accent(cue, wall_t, now, period, pos_beats)
        if t == "ceremony":
            if a == "abort":
                self._abort_ceremony(now, str(p.get("why", "authored abort")))
                return True, ""
            return self._tc_drop(cue, wall_t, now, period, pos_beats)
        return False, "unknown track %r" % t

    def _tc_laser_statement(self, cue) -> tuple:
        """`lasers.state` — the STATEMENT layer (RL-BRIEF §4.3).

        The bytes do not come from here. dmx.laser's `authored` cue holds
        the per-unit base and composes it with the active excursions from
        the published schedule, every DMX frame, through the EXISTING
        setters — so extent, the Y band, the speed cap and blit()'s
        re-assertion all apply unchanged and there is no second renderer to
        keep in step. What the Director owns is the record: which statement
        is in force, so `timecode_state()` can say so and a seek can prove
        the room was rebuilt correctly.

        A state cue re-bases only the dimensions it NAMES — that is what
        makes a statement change readable in the file ("same fan, new
        colour" is one line) and it is why this update()s rather than
        replaces.
        """
        p = dict(cue.params)
        unit = str(p.pop("unit", "both"))
        for u in (("L", "R") if unit in ("both", "alt") else (unit,)):
            if u in self._tc_laser_state:
                self._tc_laser_state[u].update(p)
        return True, "statement %s" % unit

    def _tc_step(self, cue, wall_t: float, now: float, period: float,
                 pos_beats: float) -> tuple:
        """One EXPANDED step (RL-BRIEF §4.1/§4.3).

        The lasers are the special case and the reason the schedule exists:
        a laser step's bytes are produced by the `authored` cue evaluating
        the published schedule at `song_pos_s + LASER_SCHEDULE_LEAD_S` in
        the 40 Hz DMX thread, which lands it at FRAME precision on the
        surface's own path instead of at whatever tick the Director happens
        to notice it. Dispatching it here is still what makes it an EVENT —
        it is counted, it is logged, and the missed-cue policy applies to it
        individually — but the Director does not race the DMX thread for
        the byte.

        The bed's steps have no such thread, so they land the ordinary way:
        a `dim` lane is a dim, a `flash` lane is a per-surface accent with
        its own duration, `pose`/`program` are the same setters an authored
        state cue calls.
        """
        p = cue.params
        dim = str(p.get("dim", ""))
        val = p.get("value")
        dur_s = float(p.get("dur_ms", 0.0) or 0.0) / 1000.0
        if cue.track == "lasers":
            self._tc_steps += 1
            if dim == "gate":
                if not self._strobe_ok(now):
                    # RL-BRIEF §4.4.5: a refused gate degrades to a size
                    # stab, never to nothing. The DEGRADATION is rendered in
                    # the DMX thread by AuthoredLaserCue._bill_refusal and
                    # the frame publishes THAT layer's count; this counter
                    # is the dispatch log's own opinion of the same event.
                    self._tc_gate_refused += 1
                    return True, "gate refused -> size stab"
                # Billed exactly as L13 priced it: this step's own window,
                # once, whichever units it addresses. A REFUSED step is not
                # billed — it renders a size stab, and a size stab is not
                # CH1 gate time.
                self._tc_strobe_bill(dur_s)
            return True, "%s %s" % (dim, val)
        surf = cue.track
        if dim == "dim":
            ok = self.set_dim(surf, float(val))
            return ok, "" if ok else self._tc_busk_hint("dim refused")
        if dim == "flash":
            name = str(val or "")
            self._tc_accent_lane(surf, name, wall_t, dur_s)
            if surf == "movers":
                keys = JAM_FIXTURES
                self._jam_flashes.append(
                    (wall_t - tc.surface_lead_s("movers"), keys,
                     cue.beat16 == 0.0))
                return True, "flash x%d" % len(keys)
            ok, why = self._tc_moment(name, 0, wall_t, now, period, pos_beats,
                                      dur_s=dur_s)
            return (True, "accent %s on %s" % (name, surf)) if ok else (
                True, "accent lane %s (%s)" % (surf, why))
        if dim == "pose":
            name = str(val or "")
            ok = self.set_pose(None if name in ("auto", "") else name)
            return ok, "" if ok else self._tc_busk_hint("pose refused")
        if dim == "program":
            name = str(val or "")
            if surf == "ceiling":
                ok = self.set_led_override(None if name in ("auto", "")
                                           else name)
            else:
                ok = self.set_mover_override(None if name in ("auto", "")
                                             else name)
            return ok, "" if ok else "unknown program"
        return False, "no renderer for %s.%s" % (surf, dim)

    def _strobe_ok(self, now: float) -> bool:
        """Is there strobe budget left for one more authored gate step?
        The room's meter is the authority; the author's own budget is
        priced by the validator BEFORE the night, which is why this is
        expected to be True on every step of a valid show."""
        return not (self._strobe_left >= 0.0 and self._strobe_left <= 0.0)

    def _tc_busk_hint(self, what: str) -> str:
        if not self._busk_on:
            if not self._tc_busk_warned:
                self._tc_busk_warned = True
                log.warning("TIMECODE: BUSK_ENABLED is off, so pose / dim / "
                            "level / carrier cues are refused — the authored "
                            "show will run without them")
            return "%s: busk layer disabled" % what
        return what

    def _tc_moment(self, name: str, bars: int, t0: float, now: float,
                   period: float, pos_beats: float, dur_s: float = 0.0
                   ) -> tuple:
        """An authored one-shot, through _fire_busk_moment — the existing
        path for "someone with a plan asked for this", which bypasses the
        novelty SPACING (the author IS the novelty budget) and leaves the
        afterglow judgement to the caller, i.e. right here.

        What the author may NOT talk over is the GASP: a dark beat that goes
        bright in the middle reads as a fault, and darkness outranks
        everything on every surface already."""
        if self._moment == "gasp" and now < self._moment_until:
            return False, "the gasp holds the room"
        if not bars:
            bars = int(MOMENT_BARS.get(name, 1))
        if self._moment and self._moment != name:
            log.info("TIMECODE: authored %s preempts the running moment %s",
                     name, self._moment)
        self._fire_busk_moment(name, max(1, bars), t0, period)
        # v2.0: an accent with its OWN length ends when the author said,
        # not MOMENT_BARS later. Root cause 7 in one line — a `white_pop`
        # held the single moment slot for a full bar although the pop lasts
        # 150 ms, so the next authored accent in that bar had nowhere to go.
        if dur_s > 0.0:
            self._moment_until = t0 + max(dur_s, 2.0 * (1.0 / max(1, self._fps)))
        if pos_beats >= 0.0:
            self._last_moment_beat = pos_beats
        return True, ""

    def _tc_accent(self, cue, wall_t: float, now: float, period: float,
                   pos_beats: float) -> tuple:
        """THE accent (TIMECODE.md §1): one instant, several surfaces, each
        armed with ITS OWN transport lead so the light lands with the sound.

        Two carriers, because that is what the surfaces already read:

          * the per-fixture FLASH keys — the movers' accent path, scheduled
            at the exact instant minus MOVER_BEAT_LEAD_S. This is the same
            queue the JAM layer's taps land in, so the window, the white-on-
            downbeat rule and the render are all the existing ones.
          * a room MOMENT for the other surfaces, at their own lead.

        A moment that the room refuses (a gasp) still leaves the flash: that
        is the jam layer's own degrade path, unchanged — the accent gets
        quieter, never late, and never nothing.
        """
        p = cue.params
        surfs = tuple(p.get("surfaces") or tc.ACCENT_SURFACES)
        dur_s = float(p.get("dur_ms", 0.0) or 0.0) / 1000.0
        detail = []
        ok = False
        # v2.0: every addressed surface gets its own lane entry, so two
        # accents in one bar on two surfaces coexist instead of fighting
        # over one `frame.moment` slot.
        for s in surfs:
            self._tc_accent_lane(s, str(p.get("moment", "") or "hit"),
                                 wall_t - tc.surface_lead_s(s), dur_s)
        if "movers" in surfs:
            keys = tuple(p.get("keys") or ())
            if not keys or "all" in keys:
                keys = JAM_FIXTURES
            white = bool(p.get("white", cue.beat16 == 0.0))
            qt = wall_t - tc.surface_lead_s("movers")
            self._jam_flashes.append((qt, keys, white))
            detail.append("flash x%d%s" % (len(keys), " white" if white else ""))
            ok = True
        name = str(p.get("moment", "") or "")
        others = [s for s in surfs if s != "movers"]
        if name and others:
            lead = max(tc.surface_lead_s(s) for s in others)
            m_ok, m_why = self._tc_moment(name, int(p.get("bars", 0) or 0),
                                          wall_t - lead, now, period,
                                          pos_beats, dur_s=dur_s)
            detail.append("moment %s" % name if m_ok else "moment refused (%s)"
                          % m_why)
            ok = ok or m_ok
        if not ok:
            return False, "; ".join(detail) or "accent addressed nothing"
        return True, "; ".join(detail)

    def _tc_drop(self, cue, wall_t: float, now: float, period: float,
                 pos_beats: float) -> tuple:
        """The authored slam: Director._fire_slam, the SAME path a planned
        drop takes. The envelope opens at the AUTHORED instant (_cer_slam_t
        is the exact-instant mechanism the ceremony already uses), so the
        arc, the hit variant, the sustain length and every budget behave
        exactly as they do in auto mode."""
        p = cue.params
        drop = {"beat": int(round(max(0.0, pos_beats))),
                "ceremony": int(_f(p.get("ceremony"), 0.0)),
                "gasp": bool(p.get("gasp", False)),
                "reveal": str(p.get("reveal", "unison_pop")),
                "arc": str(p.get("arc", "")),
                "escalation": int(_f(p.get("escalation"), -1.0)),
                "finale": bool(p.get("finale", False)),
                "tier": "high"}
        hit = str(p.get("hit", "") or "")
        self._cer_slam_t = wall_t
        self._fire_slam(now, self._model, drop, period)
        if hit and hit in self._HIT_VARIANTS and self._hit_cur != hit:
            # _fire_slam already rotated the variety ring. That ring exists
            # so the AUTO show does not wear the same hit twice; an author
            # who wrote "wall" wants a wall, and re-picking would hand them
            # whatever the ring had left. The ring's memory is corrected to
            # what actually happened, so the next unplanned drop still
            # varies against the truth.
            self._hit_ring[-1:] = [hit]
            self._hit_cur = hit
        return True, "arc %s" % (self._arc_id or "cycle")

    def timecode_hold(self, carrier: str, on: bool, now: float) -> tuple:
        """A momentary carrier held by the show file. The player pings it
        every tick for as long as the cue's `dur` runs, so the dead-man is
        still the mechanism that guarantees it cannot latch — a Director
        that stops ticking drops the carrier in BUSK_DEADMAN_MS."""
        r = self.momentary(carrier, bool(on), now, source="timecode",
                           press=(True if on else None))
        ok = bool(r.get("ok"))
        return ok, "" if ok else self._tc_busk_hint(str(r.get("error", "")))

    def timecode_release_pins(self, keys, now: float) -> None:
        """Hand every dial the show pinned back to auto. A show that ends
        must leave the room exactly as generative as it found it."""
        for key in keys:
            # v2.0: `("lasers", "state", unit)` is a THREE-part key (the L
            # and R statements are two dials), so the unpack is defensive.
            track, action = key[0], key[1]
            if track == "lasers" and action == "state":
                self._tc_laser_state = {"L": {}, "R": {}}
                continue
            if track == "look" and action == "look":
                self.force_look(None)
            elif track == "look" and action == "palette":
                self.force_palette(None)
            elif track == "movers" and action == "program":
                self.set_mover_override(None)
            elif track == "movers" and action == "pose":
                self.set_pose(None)
            elif track == "lasers" and action == "cue":
                self.set_laser_override(None)
            elif track == "ceiling" and action == "program":
                self.set_led_override(None)
            elif action == "dim":
                self.set_dim(track, 1.0)
            elif track == "room" and action == "strobe_rate":
                self.set_strobe_rate(1.0)
            elif track == "room" and action == "speed":
                self.set_speed(1.0)
            # ("lasers", "arm") is deliberately NOT undone: re-arming (or
            # disarming) lasers is always a deliberate human act.
        log.info("TIMECODE: %d authored pin%s handed back to auto",
                 len(keys), "" if len(keys) == 1 else "s")

    def _update_timeline(self, state, now: float, dt: float) -> None:
        """One pass of the SongBrain layer: poll the lock, keep the model,
        run ceremony + moments, and settle room_dim. Everything published
        from here defaults to 'inert' the moment confidence goes away."""
        self._update_night_arc(now)
        # Polled ONCE per tick, by _update_beat_authority, which runs first
        # because the beat it decides is what this whole layer schedules
        # against. Two view() calls a tick could disagree with each other.
        view = self._view
        # HOLDING is a sticky coast (config.LOCK_MODE): the tracker still owns
        # a song and a position, it simply has not had a confirming match for
        # a while — the same standing as DRIFTING, consumed the same way.
        # Everything that must tell a coast from a fresh match already reads
        # `conf` (floored at LOCK_HOLD_CONF_FLOOR while holding, below
        # GASP_MIN_CONF by construction) or `confirm_age_s`, which keeps
        # growing right through the coast so the gasp's -4-bar re-confirmation
        # still demands a real match.
        locked = (view is not None
                  and view.state in ("LOCKED", "DRIFTING", "HOLDING")
                  and bool(view.song_id))
        conf = _clip01(float(view.conf)) if locked else 0.0

        model = None
        if locked:
            sid = str(view.song_id)
            if ((self._model is None or self._model.song_id != sid)
                    and sid != self._model_err_id):   # a bad artifact fails once,
                self._on_song_lock(sid, view, now)    # not 100x a second
            if self._model is not None and self._model.song_id == sid:
                model = self._model
        elif (self._env_sustain_end_age is not None
              and self._drop_envelope(now)[0] == "sustain"):
            # The lock that computed this plateau's end is gone. Hand the
            # plateau to the unknown-song machinery (energy-collapse guard +
            # SUSTAIN_MAX_S) instead of holding a boundary that belonged to a
            # timeline nobody is tracking any more — a DJ pulling the track
            # out now ends it within ~a second, as _update_sustain promises.
            self._env_sustain_end_age = None

        self._update_profile(state, now, model)

        pos_beats = -1.0
        if model is not None and view.pos_s >= 0.0:
            pos_beats = model.beats_at(float(view.pos_s))

        # live beat period: the trusted grid first (it IS the warped tempo),
        # the artifact's BPM x the fingerprint scale as the fallback.
        #
        # TIMECODE first of all, though: a hard-locked show file carries a
        # grid a human VERIFIED against the waveform and declared constant,
        # which is a stronger claim than any estimator makes. Everything
        # this period sizes — moment lengths, ceremony bars, the arc block
        # clock — is then measured with the same grid the cues were
        # authored on, which is the only way an authored 8-bar moment ends
        # where the author drew it.
        if self._tc_state == "LOCKED_HARD" and self._tc_period > 0.05:
            period = self._tc_period
        elif self._auth_on:
            # NO double-clocking: while the timeline owns the beat, the
            # ceremony measures its bars with the very same grid the slam will
            # be scheduled on. (The reconciliation below is what the artifact
            # would have needed from a live clock — the grid is already in the
            # library octave by construction.)
            period = self._auth_period
        elif self._beat_reliable and state.bpm > 0.0:
            period = 60.0 / float(state.bpm)
            if model is not None and model.bpm > 0.0:
                # OCTAVE RECONCILIATION: every quantity this period multiplies
                # (beats_to, sustain lengths, the gasp's one beat, bar_s) is
                # measured in LIBRARY beats, so the period must be seconds-
                # per-LIBRARY-beat. The live clock's confidence asserts grid
                # REGULARITY, not the octave (songbrain/grids.py: "a perfectly
                # regular grid at exactly the wrong tempo"). Three cases:
                #   ~1x   the DJ-warp band — the live grid IS the warped
                #         library beat: trust it raw (tightest estimate).
                #   ~2x / ~0.5x   a half/double-time live lock: FOLD it onto
                #         the artifact's octave (same pulse, wrong unit).
                #   anything else (a 3:2 lock, a mid-blend grid) is measuring
                #         some OTHER pulse: multiplying library beats by it is
                #         wrong in every direction, so the artifact's own
                #         period (warped by the fingerprint scale) wins.
                scale = float(view.scale) if view is not None else 1.0
                lib_period = 60.0 / (model.bpm * min(2.0, max(0.5, scale)))
                ratio = period / max(1e-6, lib_period)
                if 0.88 <= ratio <= 1.14:
                    pass                          # DJ-warp band: live wins
                elif 1.76 <= ratio <= 2.28:
                    period *= 0.5                 # half-time live lock
                elif 0.44 <= ratio <= 0.57:
                    period *= 2.0                 # double-time live lock
                else:
                    period = lib_period           # non-octave disagreement
        elif model is not None and model.bpm > 0.0:
            scale = float(view.scale) if view is not None else 1.0
            period = 60.0 / (model.bpm * min(2.0, max(0.5, scale)))
        else:
            period = 0.5
        self._tl_period = period

        # The plan's section at the current position — the structural look
        # authority while locked (punch A; same 0.7 gate as the moments).
        self._tl_section = ""
        self._tl_look = ""
        if model is not None and pos_beats >= 0.0 and conf >= 0.7:
            idx = model.section_index_at(pos_beats)
            if 0 <= idx < len(model.sections):
                s = model.sections[idx]
                self._tl_section = str(s.get("section") or "")
                self._tl_look = str(s.get("look") or "")

        bars, level, cer_dim = self._update_ceremony(
            state, now, model, view, conf, pos_beats, period)
        predim = self._update_moments(now, model, conf, pos_beats, period)

        # next event (the nearer of: next planned drop, next section start)
        nev, nev_beats = "", -1.0
        if model is not None and pos_beats >= 0.0:
            best = None
            for d in model.drops:
                if d["beat"] > pos_beats - 0.5 and d["beat"] not in self._consumed_drops:
                    best = ("drop", d["beat"])
                    break
            for s in model.sections:
                if s["beat"] > pos_beats:
                    if best is None or s["beat"] < best[1]:
                        best = (s["label"] or s["section"], s["beat"])
                    break
            if best is not None:
                nev, nev_beats = best[0], best[1] - pos_beats

        # ── room_dim: the one dial the whole ceremony rides ──────────────
        # gasp snaps DARK (that is the gesture), the slam snapped BRIGHT in
        # _fire_slam; every other move — trench slide, degradation, abort,
        # pre-dim release — is rate-limited to one full swing per bar, which
        # is exactly R4's "ease back over 1 bar, never snap-abort".
        target = min(cer_dim, predim)
        bar_s = 4.0 * period
        if self._cer_stage == "abort":
            f = _clip01((now - self._abort_t0) / max(1e-6, bar_s))
            self._room_dim = self._abort_from + (1.0 - self._abort_from) * f
            if f >= 1.0:
                self._cer_stage = ""
        elif target <= 0.0:
            self._room_dim = 0.0
        else:
            step = dt / max(1e-6, bar_s)
            delta = target - self._room_dim
            if delta > step:
                delta = step
            elif delta < -step:
                delta = -step
            self._room_dim = _clip01(self._room_dim + delta)

        # published fields. timeline_conf is gated on the MODEL, not the raw
        # match: a lock whose artifacts were unusable renders v2, and the
        # frame must say so ("0 = the whole layer is inert") instead of
        # showing LOCKED/0.95 over a timeline that cannot arm anything.
        self._tl_conf = conf if model is not None else 0.0
        self._tl_pos_beats = pos_beats if model is not None else -1.0
        self._tl_bars_to_drop = bars if model is not None else -1.0
        self._tl_next_event = nev
        self._tl_next_event_beats = nev_beats
        self._tl_level = level

    def _update_strobe_budget(self, state, now: float, dt: float,
                              drop_phase: str) -> None:
        """Room-level strobe metering (SONGBRAIN §5; closes deviation 28 —
        design recorded as SHOW_ARCHITECTURE 11.1 #32).

        The Director cannot see fixture bytes, so it bills wall seconds over
        the UNION of the windows in which the frames it publishes LICENSE a
        strobe: the drop envelope's hit+burst (drop_slam's chase, drop_burst's
        first-bar gate strobe, shockwave's gate, the berserk overlay — all
        live there), the halftime sustain plateau (drop_slam's alternating
        strobe runs the whole plateau on dnb/dubstep), the committed final
        bar of a build (build_rise/charge pre-hit strobes) and the ceremony's
        last half bar. Concurrent surfaces bill ONCE — the budget is the
        ROOM's scarcity number, the same union eval_show measures.

        Published as `strobe_budget_left` with ONE BAR held in reserve: the
        surfaces' soft stop finishes the bar the budget dies in, so the
        reserve is what keeps the measured total inside the budget. Metered
        only while a song is LOCKED (a per-song budget needs a song
        identity); unlocked publishes -1 and the surfaces' local per-song
        meters remain the cap, exactly v2.

        v2.0 (open issue 1): while an EXCLUSIVE show conducts, the whole
        licensed-window union below belongs to a layer that is inert, and
        the budget belongs to the show header — see `_tc_strobe_meter`.
        `shared` authority and every auto show take the path unchanged."""
        if self._tc_exclusive() and bool(getattr(
                cfg, "TIMECODE_STROBE_METER_EXCLUSIVE", True)):
            self._tc_strobe_meter(now, dt)
            return
        model = self._model if self._tl_conf > 0.0 else None
        if model is None:
            self._strobe_left = -1.0
            self._strobe_song = ""
            return
        if model.song_id != self._strobe_song:
            self._strobe_song = model.song_id
            self._strobe_used = 0.0
        try:
            budget = float(model.budgets.get("strobe_budget_s",
                                             self._profile.strobe_budget_s))
        except (TypeError, ValueError):
            budget = float(self._profile.strobe_budget_s)
        if budget < 0.0:
            self._strobe_left = -1.0
            return
        licensed = (
            drop_phase in ("hit", "burst")
            # the v3 halftime plateau strobe belongs to _render_sustain,
            # which only runs on the drop_arc=='' identity path; with an
            # arc live the Drop Kit replaces it and spends in FILLS only
            or (drop_phase == "sustain" and bool(self._profile.halftime)
                and not self._arc_id)
            # v4 (CHOREOGRAPHY 8.3): the Drop Kit's licensed strobe window
            # is the FILL bar of arcs A/B/D (escalation 0 withholds to the
            # final half-bar); E never strobes and C's fill is the apron
            # wash. Billed as exactly that union so the whole-arc total
            # stays inside the room budget (RC risk 1) WITHOUT the meter
            # starving the fills it exists to price.
            or (drop_phase == "sustain"
                and self._arc_id in ("chase", "strobe", "wub")
                and self._arc_fill > (0.5 if self._arc_escalation == 0
                                      else 0.0))
            or (self._look == "lift" and self._beat_reliable
                and float(state.build_intensity) > 0.6
                and 0 <= self._bar_in_phrase
                and self._bar_in_phrase + 1 >= self._phrase_bars)
            or (self._tl_level >= 1
                and 0.0 <= self._tl_bars_to_drop <= 0.5)
            # v4 busking (BUSKING §3): a strobe-class momentary spends the
            # same budget auto does. Billed here, in the same union, so the
            # surfaces' own _strobe_grant — which lowers every wanted rate
            # against frame.strobe_budget_left — stops a held pad at exactly
            # the place it stops the show. The busk layer buys no exemption.
            or bool(self._strobe_class_held())
            # v4.3 (BUSKING §5): the r7 chase-A block latch is a licensed
            # strobe window for exactly its 8 bars — tap-latch, self-
            # expiring, billed like the FILL it resembles.
            or self._moment == "strobe_chase")
        if licensed:
            self._strobe_used += dt
        # ── v4.2 (CHOREOGRAPHY 9.4): LED strobe spend is metered
        # SEPARATELY from the lamps, into the same room budget, at
        # LED_STROBE_WEIGHT (the strips strobe brightly for cheap). The
        # union of windows in which the published frames license a CEILING
        # strobe: the promoted strobe_wall through hit+burst on arcs A/B,
        # the STROBE arc's fill wall, and the full-room bar's fill (the
        # odd block on A/D). No arc = no LED windows = v4.1 billing exact.
        led_w = max(0.0, float(getattr(cfg, "LED_STROBE_WEIGHT", 0.5)))
        # v4.3 (BUSKING §5): a held ceiling strobe (led_strobe pins the
        # strobe_wall program while down) bills at the LED weight — the
        # strips strobe brightly for cheap, same §9.4 grammar as the arcs.
        if led_w > 0.0:
            with self._lock:
                led_held = "led_strobe" in self._held
            if led_held:
                self._strobe_used += led_w * dt
        if led_w > 0.0 and self._arc_id:
            blocks_per = max(1, int(round(
                float(getattr(cfg, "FULL_ROOM_STROBE_BARS", 16))
                / max(1, self._arc_block_bars))))
            blk = int((self._arc_beats / 4.0) // self._arc_block_bars)
            fill_on = self._arc_fill > (0.5 if self._arc_escalation == 0
                                        else 0.0)
            led_licensed = (
                (self._arc_id in ("chase", "strobe")
                 and drop_phase in ("hit", "burst"))
                or (drop_phase == "sustain" and fill_on
                    and (self._arc_id == "strobe"
                         or (self._arc_id in ("chase", "wub")
                             and blk % blocks_per == blocks_per - 1))))
            if led_licensed:
                self._strobe_used += led_w * dt
        reserve = 4.0 * max(0.1, min(1.0, self._tl_period))   # one bar
        self._strobe_left = max(0.0, budget - self._strobe_used - reserve)

    def _strobe_class_held(self) -> tuple:
        """Held momentaries that spend strobe budget (STROBE, BLINDER, the
        §5 strobe options) — including the jam layer's synthesized carriers
        (a jam-8 hold IS a strobe hold and pays like one)."""
        with self._lock:
            held = set(self._held)
        held.update(self._jam_synth)
        return tuple(n for n in STROBE_CLASS_MOMENTS if n in held)

    def _cast_ring(self, items: tuple, kind: str) -> tuple:
        """v4 casting (RD R5): a look's rotation ring INTERSECTED with the
        locked song's cast, in a seed-rotated order — per-song variety with
        zero new state. Falls back to the full ring when the intersection is
        smaller than 2 (a structural look's one-program ring, a stale cast),
        and is a no-op unlocked — the v2/v3 rings verbatim."""
        if (self._model is None or self._tl_conf <= 0.0 or not items):
            return items
        cast = self._model.cast.get(kind) or ()
        if not cast:
            return items
        inter = tuple(x for x in items if x in cast)
        # v4.4 (RB2 rec 2, the "always defaults to beat_step" fix, cast
        # side): a LASER intersection of 2 turns the rebalanced 5-member
        # rings back into a coin flip — a song whose cast intersects peak
        # to {beat_step, X} hands beat_step 50 % of that song's peak, the
        # exact dominance the ring rebalance exists to kill (measured on
        # the v4.3 laser gate's 3-song mini-night: 44 % of peak+afterglow
        # with narrow 3-name casts binding, 31 % with 5-name casts alone,
        # 13 % once 2-member intersections fall back to the full ring).
        # So the laser rings keep a cast only when it still ROTATES
        # (>= 3 members); movers/leds keep the v4.1 threshold — their
        # rings are 7 wide and their dominance risk never existed.
        min_keep = 3 if kind == "laser_cues" else 2
        if len(inter) < min_keep:
            return items
        off = self._model.cast_seed % len(inter)
        return inter[off:] + inter[:off]

    def _update_heroes(self, now: float) -> None:
        """v4.1 hero SCHEDULING (CHOREOGRAPHY 8.5). Runs on the tick thread
        after the look settles; publishes through _hero_cue (the laser cast
        override) and _hero_room (the supporting-cast ceiling factor folded
        into room_dim -> grand_master, which the LED ceiling's output gain
        and the triangle already obey).

        SCISSOR (RB M3 / hero H2): ONE designated hero phrase in every
        LASER_HERO_PHRASE_EVERY peak phrases (phrase_count % N == N-1 — the
        cue derives its hero window from the same arithmetic, so cast and
        blades agree by construction). Supporting cast: movers freeze on
        WALL at 0.15 (the scissor_hero moment, dmx.mover_programs._fx),
        ceiling drops to 40%. Priced by the novelty budget on top of the
        1-in-4 cadence; never over a ceremony, a live drop envelope, a
        running moment, or inside trench range of a planned drop — the
        blades own a QUIET phrase or none at all.

        PILLARS (RB M10 / hero H3): the <= 1/night breakdown hero, cast
        over the deep ring once the night arc says the room has warmed
        (the 'deepest breakdown of the night' proxy). The cue's own DUTY
        ledger enforces the night budget structurally and renders the
        starfield fallback when spent, so casting it is always safe."""
        # L1: under an exclusive authored show the hero scheduler is
        # INERT. This is the machinery that dimmed Angst's main drop to
        # 40 % four times, for 9.4 s of its loudest 35 s, at instants
        # nobody authored — "never over a ceremony, a live drop envelope,
        # a running moment" was true and still left the whole ride open.
        if self._tc_exclusive():
            if self._hero_cue or self._hero_room != 1.0:
                self._hero_cue = ""
                self._hero_room = 1.0
                self._hero_phrase = -1
            return
        # Same standing as the ceremony machinery: while WLED's built-in
        # effects own the ceiling the room is not ours to dim — no hero
        # arms, and a running one ends (locked flips False below).
        wled = self._active_effect == "wled_builtin"
        locked = (self._model is not None and self._tl_conf >= 0.7
                  and not wled)
        every = self._hero_every
        hero_ph = (self._phrase_count % every) == (every - 1)
        # ── expiry: the scissor hero lives exactly its phrase; pillars
        # lives exactly its deep look. An operator moment replacing
        # scissor_hero ends the hero too — the busk layer always wins.
        if self._hero_cue == "scissor":
            # Duration authority is the moment clock (_moment_until = one
            # full phrase from ARMING), not the phrase wrap — a hero armed
            # late in a carried phrase still lives its full length instead
            # of dying at the boundary 1 tick later (wave-3 follow-up: the
            # aktive audit measured a 1-tick hero that spent real budget).
            if (not locked or self._look != "peak"
                    or self._moment != "scissor_hero"
                    or self._phrase_count > self._hero_phrase + 1):
                # Early death = died inside its own ARMING phrase (e.g. the
                # look flipped out of peak one tick after arming): the grant
                # bought nothing visible, so re-owe the designation and let
                # it retry on the next quiet peak phrase within the cycle.
                # (Phrase-indexed, not wall-clock — the re-arm guard below
                # blocks same-phrase retries, so this cannot loop.)
                if self._phrase_count <= self._hero_phrase:
                    self._hero_owed_until = self._phrase_count + every
                self._hero_cue = ""
                self._hero_room = 1.0
                if self._moment == "scissor_hero":
                    self._moment = ""
                    self._moment_until = 0.0
            else:
                return
        elif self._hero_cue == "pillars":
            if not locked or self._look != "deep":
                self._hero_cue = ""
            else:
                return
        # ── scissor arming: the designated phrase, or a CARRIED one — a
        # designation consumed by a drop/ceremony/moment/trench rolls to
        # the next quiet peak phrase within one cycle. Wave-3 gate finding:
        # v4 arcs now occupy 50-80% of drop-dense songs, so 'quiet %4==3 or
        # nothing' starved the hero to ~1.4/h on exactly the music the
        # room plays; the debt restores the RB M3 cadence without ever
        # firing over a louder voice.
        quiet = (self._cer_stage in ("", "abort")
                 and self._cur_drop_phase == "none"
                 and not self._moment
                 and (self._tl_bars_to_drop < 0.0
                      or self._tl_bars_to_drop > self._trench_bars
                      + float(getattr(cfg, "PHRASE_BARS", 8))))
        # Debt accrues whenever a designated phrase passes anywhere the
        # hero could not live (mid-drop, ceremony, build, breakdown, or a
        # loud peak) — on drop-dense songs the peak look itself may only
        # exist BETWEEN envelopes, so requiring look==peak at designation
        # time re-starves exactly the songs the fix is for. The debt still
        # expires after one cycle and only ever cashes on a QUIET peak
        # phrase, so the blades never fire over a louder voice.
        if locked and hero_ph and not (self._look == "peak" and quiet):
            self._hero_owed_until = self._phrase_count + every
        owed = self._phrase_count <= self._hero_owed_until
        if (locked and self._look == "peak" and (hero_ph or owed)
                and quiet
                and self._phrase_count != self._hero_phrase
                and self._budget.ok("scissor_hero", self._scissor_per_hour,
                                    3600.0, now, self._night_arc)):
            self._hero_owed_until = -1
            self._hero_phrase = self._phrase_count
            self._budget.spend("scissor_hero", now)
            self._hero_cue = "scissor"
            self._hero_room = self._scissor_room
            period = self._tl_period if self._tl_period > 0.05 else 0.5
            bars = max(1, int(getattr(cfg, "PHRASE_BARS", 8)))
            self._moment = "scissor_hero"
            self._moment_t0 = now
            self._moment_until = now + bars * 4.0 * period
            if self._tl_pos_beats >= 0.0:
                self._last_moment_beat = self._tl_pos_beats
            log.info("SCISSOR HERO: phrase %d (movers WALL 0.15, "
                     "ceiling %.0f%%)", self._phrase_count,
                     100.0 * self._scissor_room)
            return
        # ── pillars arming, on entering a deep look worth the slot ──
        if (locked and self._look == "deep"
                and self._night_arc >= self._pillars_arc_min
                and self._cur_drop_phase == "none"
                and self._cer_stage in ("", "abort")
                and self._budget.ok("pillars_hero", 1,
                                    float(getattr(cfg, "LASER_NIGHT_S",
                                                  21600.0)), now, 0.0)):
            # night_arc 0.0 on purpose: _allow(1, 0.0) == 1, so the
            # Director-side price stays exactly <= 1/night regardless of
            # the declared peak (the cue's DUTY ledger double-binds it).
            self._budget.spend("pillars_hero", now)
            self._hero_cue = "pillars"
            log.info("PILLARS HERO: cast over the deep ring (<=1/night)")

    def _ride_available(self) -> bool:
        """Does the mover registry carry the Drop Kit voice? Resolved once,
        lazily (dmx is a wave-2 module — same doctrine as _mover_names)."""
        if self._ride_ok is None:
            try:
                from dmx.mover_programs import MOVER_PROGRAMS
                self._ride_ok = "drop_ride" in MOVER_PROGRAMS
            except Exception:  # noqa: BLE001 - older tree = no ride voice
                self._ride_ok = False
        return self._ride_ok

    def _publish(self, state, now: float, energy: float, loud: float,
                 silent: bool, drop_phase: str, drop_env: float) -> None:
        spec = LOOKS[self._look]
        # v4 arc fields (frozen defaults whenever no arc runs)
        if self._arc_id:
            arc_bar = self._arc_beats / 4.0
            arc_block = int(arc_bar // self._arc_block_bars)
            arc_esc = self._arc_escalation
            if (self._arc_finale and self._arc_section_bars > 0.0
                    and arc_bar >= self._arc_section_bars
                    - self._arc_block_bars):
                arc_esc = 3          # the last drop's "everything" cell
        else:
            arc_bar, arc_block, arc_esc = -1.0, -1, 0
        # v4 busk layer: the auto cast, then the operator's pin over it. The
        # dark carriers fold into room_dim — the same scalar the ceremony
        # uses, which the grand master already carries to every surface —
        # so BLACKOUT-hold and the GASP are live on today's rig without a
        # single new renderer.
        led_auto = _ring(
            self._cast_ring(getattr(spec, "leds", ()) or (), "led_programs"),
            int(getattr(spec, "led_phrases", 0) or 0),
            self._phrase_count, "breathe")
        # L1: under an exclusive authored show the three rings do not
        # rotate. The diagnosis measured them rotating THROUGH the drops on
        # clocks of their own — the peak laser ring every 40 bars (107 s at
        # 90 BPM, longer than any drop, which is why both halves of each
        # Overthinker drop pair wore the same laser statement), the mover
        # ring every 16, the LED ring every 24 — so "which ring member
        # happened to be on deck" was the differentiator between drops.
        # Frozen to whatever the room was wearing when the author took the
        # clock; the authored overrides still win downstream exactly as
        # they always did.
        excl = self._tc_exclusive()
        if excl and self._excl_cast:
            led_auto = self._excl_cast[2]
        # ── v4.3 jam publications (tick-owned state; inert defaults) ──
        fl_keys: list = []
        fl_white, fl_t = False, 0.0
        for t, keys, w in self._jam_flashes:
            if 0.0 <= now - t < self._jam_flash_s:
                fl_keys.extend(keys)
                fl_white = fl_white or w
                fl_t = max(fl_t, t)
        jam_solo = self._jam_solo_now
        with self._lock:
            # _hero_room is the scissor hero's supporting-cast ceiling
            # factor (RB M3: ceiling 40%) — 1.0 whenever no hero runs, so
            # this line is byte-identical outside the hero slot.
            room_dim = _clip01(self._room_dim * self._busk_room
                               * self._hero_room)
            # held = the operator's carriers + the jam layer's synthesized
            # ones (a jam-7/8 hold renders as BLINDER/STROBE — the same
            # renderers, the same budget, zero new wiring)
            held_pub = tuple(sorted(set(self._held) | set(self._jam_synth)))
            led_pub = ("strobe_wall" if "led_strobe" in held_pub
                       else self._led_override or led_auto)
            # dark carriers + the solo dim on the non-mover surfaces (§5:
            # "the show dims 0.3 around it" — the movers do it per-head in
            # _fx, so the soloed head itself never dims)
            dim_l = 0.0 if "lasers_dark" in held_pub else self._dims["lasers"]
            dim_c = 0.0 if "strips_dark" in held_pub else self._dims["ceiling"]
            dim_t = self._dims["triangle"]
            if jam_solo:
                dim_l *= self._jam_solo_dim
                dim_c *= self._jam_solo_dim
            # THE STROBE EXEMPTION (the user's decision; RL-BRIEF L12).
            # Movers + ceiling + triangle are held at 0.25 HARD for the
            # whole show — a drop slam renders at 25 % too, which is the
            # point: the lasers are the voice. The single exemption is a
            # strobe-class WLED event, which flashes full and then falls
            # straight back to the bed. It is a CLASS (LED_STROBE_CLASS),
            # it is time-capped, and the movers are never in it.
            for _s in self._tc_strobe_exempt(now):
                if _s == "ceiling" and "strips_dark" not in held_pub:
                    dim_c = 1.0
                elif _s == "triangle":
                    dim_t = 1.0
            self._frame = ShowFrame(
                t=now,
                beat_count=self._beat_count,
                last_beat_t=self._last_beat_t,
                next_beat_t=self._next_beat_t,
                beat_lead_ok=self._beat_lead_ok,
                beat_phase=self._beat_phase,
                bpm=self._beat_bpm,
                beat_reliable=self._beat_reliable,
                pulse_count=self._pulse_count,
                bar_count=self._bar_count,
                beat_in_bar=self._beat_in_bar,
                phrase_count=self._phrase_count,
                phrase_pos=self._phrase_pos(state, now),
                section=str(state.section),
                build_intensity=float(state.build_intensity),
                energy=energy,
                loud=loud,
                silent=silent,
                drop_count=self._drop_count,
                last_drop_t=self._last_drop_t,
                drop_phase=drop_phase,
                drop_env=drop_env,
                drop_bar=arc_bar,
                drop_section_bars=(self._arc_section_bars
                                   if self._arc_id else -1.0),
                drop_block=arc_block,
                drop_fill=(self._arc_fill if self._arc_id else 0.0),
                drop_arc=self._arc_id,
                drop_escalation=arc_esc,
                # v4.2 (9.5/9.6): the hit/ride variant rides only a LIVE
                # envelope; the deck offset only a running arc — both at
                # their frozen defaults everywhere else (identity).
                drop_hit=(self._hit_cur if drop_phase != "none" else ""),
                drop_block_off=(self._deck_off if self._arc_id else 0),
                song_id=(self._model.song_id
                         if (self._model is not None and self._tl_conf > 0.0)
                         else None),
                song_title=(self._model.title
                            if (self._model is not None and self._tl_conf > 0.0)
                            else ""),
                timeline_conf=self._tl_conf,
                song_pos_beats=self._tl_pos_beats,
                bars_to_drop=self._tl_bars_to_drop,
                next_event=self._tl_next_event,
                next_event_beats=self._tl_next_event_beats,
                drop_ceremony=self._tl_level,
                # Published only while a ceremony is actually live, so the
                # field is '' (identity) on every other frame in the set.
                ceremony_pose=(self._cer_pose if self._tl_level >= 2 else ""),
                moment=self._moment,
                moment_t0=self._moment_t0,
                moment_until=(self._moment_until if self._moment else 0.0),
                profile=self._profile.name,
                night_arc=self._night_arc,
                wub=float(getattr(state, "wub", 0.0) or 0.0),
                strobe_budget_left=self._strobe_left,
                room_dim=room_dim,
                led_program=led_pub,
                led_override=self._led_override,
                look=self._look,
                look_since=self._look_since,
                palette=self._palette,
                # v4 casting (RD R5): rings intersect the locked song's cast.
                # During an ARC sustain the Director casts the Drop Kit
                # voice itself (RD R1: "drop_ride cast for sustain") — the
                # look exits impact deterministically, but the movers keep
                # riding the arc sequencer instead of the peak ring.
                mover_program=(
                    self._excl_cast[0] if (excl and self._excl_cast) else
                    ("drop_ride"
                     if (self._arc_id and drop_phase == "sustain"
                         and self._ride_available())
                     else _ring(
                         self._cast_ring(spec.movers, "mover_programs"),
                         spec.mover_phrases, self._phrase_count, "drift"))),
                # A scheduled HERO (scissor / pillars) overrides the ring
                # for exactly its slot (8.5) — never the operator's own
                # laser_override, which still wins downstream in manual.
                laser_cue=(self._excl_cast[1]
                           if (excl and self._excl_cast)
                           else (self._hero_cue or _ring(
                               self._cast_ring(spec.lasers, "laser_cues"),
                               spec.laser_phrases, self._phrase_count,
                               "off"))),
                mode=self._mode,
                mover_override=self._mover_override,
                laser_override=self._laser_override,
                laser_armed=self._laser_armed,
                # room_dim IS the trench/gasp (and now the busk layer's dark
                # carriers): folding it here means every surface that already
                # obeys the master obeys them too. 1.0 outside ceremonies with
                # nothing held, so this is the plain operator value whenever
                # both layers are inert (v2 identity).
                grand_master=_clip01(self._grand_master * room_dim),
                operator_master=self._grand_master,
                blackout=self._blackout,
                # a jam hold's sustained pose form outranks the pinned pose
                # for exactly its hold (the operator's finger is the word)
                pose=self._jam_pose or self._pose,
                busk_hold=held_pub,
                dim_movers=self._dims["movers"],
                dim_lasers=_clip01(dim_l),
                dim_ceiling=_clip01(dim_c),
                dim_triangle=_clip01(dim_t),
                strobe_rate=self._strobe_rate,
                motion_scale=self._motion_scale,
                busk_flash=tuple(sorted(set(fl_keys))),
                busk_flash_white=bool(fl_white),
                busk_flash_t=fl_t,
                busk_solo=jam_solo,
                jam_echo=self._jam_echo_on,
                # TIMECODE: frozen "" / -1.0 whenever no show file is
                # tracking, which is every frame in the v4.3 set.
                timecode=("HARD" if self._tc_state == "LOCKED_HARD"
                          else self._tc_state),
                timecode_pos=(self._tc_position(now) if self._tc_state
                              else -1.0),
                # ── v2.0 ──────────────────────────────────────────────
                authority=(self._tc_show.authority
                           if self._tc_show is not None else ""),
                # The LOCKED position, published every tick so a 40 Hz
                # surface can evaluate the authored schedule at frame
                # precision instead of waiting for tick dispatch. None
                # before LOCKED_HARD: nothing may fire on an unproven
                # position, and that has not changed since v1.
                song_pos_s=(self._tc_position(now)
                            if self._tc_state == "LOCKED_HARD" else -1.0),
                laser_schedule=(
                    getattr(self._tc_show, "schedule", None)
                    if (self._tc_state == "LOCKED_HARD"
                        and self._tc_show is not None
                        and getattr(cfg, "TIMECODE_SCHEDULE_PUBLISH", True))
                    else None),
                accents=self._tc_accents_now(now),
                # open issue 7: the RENDERING layer's count, not the
                # dispatcher's — see _tc_gate_refused_rendered.
                laser_gate_refused=(self._tc_gate_refused_rendered()
                                    if self._tc_state == "LOCKED_HARD"
                                    else 0),
            )

    def _tick(self, state, now: float, dt: float) -> None:
        # Who owns the beat is decided BEFORE the counters advance on it: the
        # phrase clock, the ceremony and every accent consumer must all be
        # counting the same beats within a tick.
        self._update_beat_authority(state, now, dt)
        # BIG DROP intents are consumed before the drop-edge scan so a
        # "fire" press latches its envelope on THIS tick (RC rec 5). Busk
        # drop sequences ride the same rule for the same reason.
        self._process_bigdrop(now)
        self._process_busk_drop(now)
        phrase_edge = self._update_triggers(state, now)
        energy = self._update_energy(state, dt)
        loud = self._update_loud(state, dt)
        silent = self._update_silence(state, now)
        # The SongBrain layer runs BEFORE the envelope so a slam it fires on
        # schedule shapes THIS tick's drop_phase, not the next one.
        self._update_timeline(state, now, dt)
        # The busk layer runs AFTER the timeline (its gasp and its moment are
        # the operator's word over the plan's) and BEFORE the envelope, so a
        # dark carrier held this tick is dark in THIS tick's frame.
        self._update_busk(now, dt)
        # The jam layer runs right after the busk dead-man (its holds live
        # in the same table) and before the envelope/budget passes, so a
        # jam-synthesized carrier is billed on THIS tick.
        self._update_jam(now, dt)
        self._update_sustain(now)
        drop_phase, drop_env = self._drop_envelope(now)
        self._cur_drop_phase = drop_phase
        # the arc block clock rides the envelope it was latched with, and
        # must settle before the strobe budget bills its FILL windows
        self._update_arc(now, dt, drop_phase)
        self._update_strobe_budget(state, now, dt, drop_phase)
        self._update_second_wind(drop_phase)
        want = self._desired_look(state, silent, drop_phase, energy)
        self._update_look(want, phrase_edge, now)
        # hero slots settle after the look does (they read this tick's look)
        self._update_heroes(now)
        self._update_palette()
        self._publish(state, now, energy, loud, silent, drop_phase, drop_env)

    def _log_tick_error(self, e: Exception) -> None:
        """Rate-limited tick-failure logging. A fault that reproduces every
        tick fires at the Director's full rate, and every traceback is the
        same one — unthrottled it buries the rest of the log (and the disk)
        within seconds. Keep the FULL traceback for the first failure, then
        again every 100th failure or once every 5 s, whichever comes first;
        in between, one counted line so the rate is still visible."""
        self._tick_err_n += 1
        now = time.perf_counter()
        if (self._tick_err_n == 1 or self._tick_err_n % 100 == 0
                or now - self._tick_err_last_log >= 5.0):
            self._tick_err_last_log = now
            log.exception("Director tick failed (#%d): %s", self._tick_err_n, e)
        else:
            log.warning("Director tick failed (#%d, traceback suppressed): %s",
                        self._tick_err_n, e)

    def run(self) -> None:
        log.info("Director thread started.")
        period = 1.0 / self._fps
        next_t = time.perf_counter()
        while not self._stopping.is_set():
            now = time.perf_counter()
            if now < next_t:
                time.sleep(max(0.0, next_t - now))
            next_t += period
            if time.perf_counter() - next_t > period * 4:
                next_t = time.perf_counter() + period

            try:
                # shared.snapshot() is inside the guard too: if it ever raises,
                # an unguarded call would kill this thread outright and every
                # consumer would silently freeze on the last published frame
                # (snapshot() never returns None, so nothing would notice).
                state = self.shared.snapshot()
                now = time.perf_counter()
                dt = min(0.5, max(1e-4, now - self._last_t))
                self._last_t = now
                self._tick(state, now, dt)
            except Exception as e:  # noqa: BLE001 - the show must not stop
                self._log_tick_error(e)
        log.info("Director thread exiting.")
