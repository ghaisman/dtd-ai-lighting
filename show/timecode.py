"""show.timecode — the hand-authored show contract (TIMECODE.md, v1).

The reactive show guesses. A TIMECODE show KNOWS: a human sat with the
waveform, wrote down what happens at 202.728 s, and the room does exactly
that — including the 65 ms the Overthinker DROP 2B slam drags behind its own
bar line, which no beat-following system will ever produce on purpose. That
"looks like a person deliberately pre-programmed this" is the whole point.

Three things live here, and nothing else:

  1. **The show file** (`load_show`) — schema validation, and one precompute
     pass that turns every authored `{bar, beat16}` into absolute seconds on
     the verified grid. Off-grid cues (`{t_s}`) pass through untouched: the
     author writes to the SOUND, and the loader must never "helpfully" snap
     them back onto the grid. Plus, since v1.3, its IDENTITY: which song
     this show file is for, resolved to the fingerprint DB's content key at
     registry load (`resolve_song_keys`) so that recognition is a hash
     comparison and not a display-name comparison — see `resolve_show`.

  2. **Anchor expectations** (`build_expectations`) — the hard lock's
     evidence. Each authored anchor instant is reduced, from the SOURCE WAV,
     to a temporal-spectral patch: five band-energy windows spanning
     -0.40 s .. +0.50 s around the instant, each expressed as a spectral
     SHAPE (dB relative to that window's own peak band, mean-removed, unit
     norm). Shape, never level: the live signal arrives through the
     analyzer's AGC, so any absolute-level feature would be comparing the
     room's volume knob against the source file. Cached to a sidecar
     `.anchors.npz` keyed on the WAV's size+mtime and the anchor list, so a
     4-minute analysis happens once per show file, not once per boot.

     Measured on the two verified annexes (12 anchors, both WAVs, scored
     against their own AGC-normalised 16-band replay): every anchor's best
     alignment lands within 20 ms of its authored instant at a similarity of
     0.950-0.999, while the best rival alignment elsewhere in a +-3.5 s
     search sits at 0.44-0.99. The per-anchor rival is measured at precompute
     and stored beside the patch — it is what lets the matcher refuse to
     re-seed off an ambiguous anchor (Overthinker's t=250.0 ambient-tail
     anchor scores 0.996 against itself 0.9 s away: fine for CONFIRMING a
     position we already believe, useless for FINDING one).

  3. **The player** (`TimecodePlayer`) — cue dispatch policy: what fires,
     when, and what happens after a position jump. It owns no rendering and
     no Director state; it calls a sink (show.director) which conducts the
     cue through the machinery that already exists. TIMECODE.md section 3's
     missed-cue policy is implemented here, verbatim: nothing retroactive,
     resume at the next cue >= position, state-type cues re-asserted from the
     latest one <= position.

CLI (the designers' tool):

    python -m show.timecode validate docs/shows/<song>.timecode.json
    python -m show.timecode cuesheet docs/shows/<song>.timecode.json
    python -m show.timecode anchors  docs/shows/<song>.timecode.json
    python -m show.timecode expand   docs/shows/<song>.timecode.json
    python -m show.timecode laws     docs/shows/<song>.timecode.json
"""
from __future__ import annotations

import bisect
import dataclasses
import hashlib
import json
import logging
import math
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

try:
    import config as cfg
except ImportError:                                    # pragma: no cover
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import config as cfg

log = logging.getLogger("timecode")

SCHEMA_VERSION = 1
SIG_VERSION = 4                 # bump = every sidecar recomputes
#
# v1 -> v2 (2026-08-20, gate blocker 1): the offline sampler indexed frames
# by their window START while the live analyzer stamps them at their window
# END, so every authored cue landed ~85 ms late. Every v1 sidecar measured
# the wrong 4096 samples and is refused (see LIVE_FRAME_LAG_S).
#
# v2 -> v3 (2026-08-20, gate2 residual): v2 got the frame's TIME right but
# still compared the analyzer's raw band magnitudes against what the room
# actually publishes, which is those magnitudes after the AGC envelope and a
# uint8 truncation. At a sharp attack the two disagree by up to two analyzer
# frames, so ONE anchor per show could confirm off its own instant and walk
# the hard lock. v3 measures that per-anchor skew at precompute
# (AnchorExpectations.skew) and subtracts it in confirm(); a v2 sidecar has
# no skew column and is refused.
#
# v3 -> v4 (2026-08-20, the ROOM): v1-v3 were all measured, end to end, in
# the DIGITAL domain — the library file against a replay of itself. The
# user's rig does not work that way: the songs come out of SPEAKERS and go
# into a MIC, and between the two sit a non-flat transfer function, the
# room's noise floor and its reverb. v3's patch is five per-window spectral
# SHAPES, and mean-removal over BANDS makes a shape invariant to a per-frame
# GAIN — which is the AGC, and was always the point. It is NOT invariant to
# a per-BAND gain: a static room EQ adds the same offset vector to all five
# windows and rides straight into the cosine. Measured on the two annexes
# through a modelled speaker->room->mic chain, at the brief's own worst case
# (+-6 dB tilt, modes to +-8 dB, 15 dB SNR, RT60 0.3 s): 19 of 54
# anchor x room confirms fell below their own bar, one to 0.03, and on two
# anchors a position 3 s WRONG outscored the right one. v4 removes a second
# mean — over the patch's own five windows, i.e. along TIME — so any vector
# common to every window (which is exactly what a static transfer function
# is) cancels on both sides before the comparison. See `signature`.
# The score scale changes with the feature, so the confirm bar's floor,
# ceiling and margin were re-derived from the measured rival population
# (config TEAM T). A v3 sidecar is refused on the version number.


class TimecodeError(ValueError):
    """A show file the loader refuses. Always names the offending path."""


# ══════════════════════════════════════════════════════════════════════
# 1. The authored vocabulary (TIMECODE.md section 1)
#
# Every action below RIDES machinery that already exists — the Director
# setter or the internal one-shot the generative show already uses. A cue
# is a hand-written call to the same thing auto mode calls; it is never a
# second implementation of it. That is why `track` is a small closed set:
# a track the Director cannot conduct through existing actions has no
# business in a show file.
# ══════════════════════════════════════════════════════════════════════

TRACKS = ("look", "movers", "lasers", "ceiling", "triangle",
          "moment", "ceremony", "room", "accent")

# action -> (required params, optional params, is_state)
#
# STATE actions describe a scene that PERSISTS (the room is in this look
# now). They are the ones re-asserted after a late lock — section 3's "so
# mid-song locks land in the right scene". One-shots are events: they are
# never fired retroactively, because a hit that already happened is just a
# wrong hit.
def _A(req=(), opt=(), state=False) -> dict:
    return {"req": tuple(req), "opt": tuple(opt), "state": bool(state)}


# ── v2.0 parameter tables (RL-BRIEF §4.3) ─────────────────────────────
#
# `lasers.state` is the eleven-dimension address space of ONE unit, in ROOM
# coordinates (0 = house left, 1 = house right); the engine converts for the
# mirrored right unit, so the envelope §6.3 trap ("right.pos(0.20) lands at
# x = 0.80") is not the author's problem. Everything optional: a state cue
# re-bases only the dimensions it names, which is what makes a statement
# change readable in the file.
_STATE_OPT = ("unit", "lit", "pattern", "color", "flow", "size", "x", "y",
              "angle", "spin", "yflip", "wave", "draw", "symmetry",
              "canon_offset", "palette", "hero")

# A PATTERN cue is a bar-length deterministic step sequencer. `lanes` is
# required; everything else has a default that makes a one-bar 16-step
# pattern the obvious thing to write.
_PATTERN_OPT = ("len_bars", "repeat", "grid", "vary", "unit", "onsets",
                "quantize")

# The 15 gesture macros take the union of their own parameters — each macro
# in the registry declares which it reads and the validator refuses the rest
# against that declaration, so this list is a type gate, not a vocabulary.
_GESTURE_OPT = ("beats", "bars", "span", "frames", "hz", "ms", "color",
                "crossed", "unit", "to", "from", "offset", "size", "steps",
                "x", "y", "level", "pattern")

# One EXPANDED step. Authors may write these directly (a pattern of one step
# IS a per-event cue), but they are normally produced by the expander and
# written to <song>.timecode.expanded.json for the validator and for a human.
# `onsets` (v2.0.2, revise_ot P0-5): a hand-written step may DECLARE the
# transcribed lane whose onset it was authored on (`"onsets": "wub"`). It is
# a declaration for the anti-periodicity law, not a renderer input: L7b then
# prices the step with the other events of that lane against the lane's own
# onset histogram (exactly as an onset-grid PATTERN is priced) instead of
# lumping a generator's derived ticks into the bar-grid residual, where a
# tick layer that answers 18.6 onsets/bar can only ever read as a metronome.
_STEP_OPT = ("unit", "dur_ms", "env", "hz", "ms", "base", "of", "src_label",
             "onsets")

TRACK_ACTIONS: dict = {
    "look": {
        # Director.force_look / force_palette (the operator's own pins).
        "look":     _A(("name",), (), True),
        "palette":  _A(("name",), (), True),
    },
    "movers": {
        "program":  _A(("name",), (), True),    # set_mover_override
        "pose":     _A(("name",), (), True),    # set_pose ("auto" releases)
        "dim":      _A(("level",), (), True),   # set_dim("movers")
        # v2.0 (RL-BRIEF §4.1): the bed's own step sequencer — dim-chase,
        # pose and flash lanes on the SAME grammar the lasers use.
        "pattern":  _A(("lanes",), _PATTERN_OPT, False),
        "step":     _A(("dim", "value"), _STEP_OPT, False),
    },
    "lasers": {
        "cue":      _A(("name",), (), True),    # set_laser_override
        "dim":      _A(("level",), (), True),   # set_dim("lasers")
        "arm":      _A(("on",), (), True),      # arm_lasers
        # ── v2.0, the laser-primary vocabulary (RL-BRIEF §4.3) ────────
        # `state` is the STATEMENT layer: a per-unit base the authored cue
        # holds until the next one. `pattern` is the TICK layer, expanded
        # at load into per-step `step` events. `gesture` is one of the 15
        # macros in the registry, expanded the same way. Nothing here is a
        # second renderer: every one lands on dmx.laser's existing setters
        # through the `authored` cue, so extent, band clamps, the speed cap
        # and blit() re-assertion all apply unchanged.
        "state":    _A((), _STATE_OPT, True),
        "pattern":  _A(("lanes",), _PATTERN_OPT, False),
        "gesture":  _A(("kind",), _GESTURE_OPT, False),
        "step":     _A(("dim", "value"), _STEP_OPT, False),
    },
    "ceiling": {
        "program":  _A(("name",), (), True),    # set_led_override
        "dim":      _A(("level",), (), True),   # set_dim("ceiling")
        "pattern":  _A(("lanes",), _PATTERN_OPT, False),
        "step":     _A(("dim", "value"), _STEP_OPT, False),
    },
    "triangle": {
        # The booth triangle is a pure renderer: it obeys the room-shared
        # moment clock and nothing else. So its authored voice IS a moment,
        # fired with the triangle's own transport lead.
        "moment":   _A(("name",), ("bars",), False),
        # v2.0 (RL-fixture-envelope §7.4): the triangle finally has a dim.
        # `"triangle"` joins DIM_SURFACES, ShowFrame gains `dim_triangle`
        # and EffectRunner._apply_output_gain multiplies it in, so a show
        # can hold the booth at 25 % the same way it holds the ceiling.
        "dim":      _A(("level",), (), True),   # set_dim("triangle")
        "pattern":  _A(("lanes",), _PATTERN_OPT, False),
        "step":     _A(("dim", "value"), _STEP_OPT, False),
    },
    "moment": {
        "fire":     _A(("name",), ("bars",), False),   # Director._fire_moment
    },
    "ceremony": {
        # The authored slam: Director._fire_slam — the SAME path a planned
        # drop takes, so the envelope, the arc, the hit variant and the
        # strobe budget all behave exactly as they do in auto mode.
        "drop":     _A((), ("arc", "escalation", "hit", "reveal", "gasp",
                            "finale", "ceremony"), False),
        "abort":    _A((), ("why",), False),           # _abort_ceremony
    },
    "room": {
        # The momentary carriers, held for `dur` by the player's keepalive —
        # the same dead-man every busk surface lives under.
        "hold":     _A(("carrier",), (), False),
        "release":  _A(("carrier",), (), False),
        "strobe_rate": _A(("level",), (), True),       # set_strobe_rate
        "speed":    _A(("level",), (), True),          # set_speed
    },
    "accent": {
        # THE syncopation weapon: one instant, several surfaces, each armed
        # with its own transport lead so the LIGHT lands with the SOUND.
        # v2.0: `dur_ms` is the accent's OWN length. The diagnosis's root
        # cause #7 was one `frame.moment` slot held for MOMENT_BARS — a
        # `white_pop` occupied a whole bar although the pop lasts 150 ms,
        # so two accents in one bar could not coexist. With `dur_ms` the
        # accent publishes into a per-surface LANE (`frame.accents`) with
        # its own expiry, and the bar can carry as many as the author wrote.
        "hit":      _A((), ("moment", "bars", "keys", "white", "surfaces",
                            "dur_ms"),
                       False),
    },
}

# Which surfaces an accent addresses by default, and the transport lead each
# one needs. These are the EXISTING accent leads (config MOVER/LASER/LED/
# TRIANGLE_BEAT_LEAD_S — the same numbers dmx.mover_programs.accent_due and
# effects.base.accent_due subtract from next_beat_t), read here so a cue can
# be scheduled early enough that the photons arrive on the authored
# millisecond instead of one DMX frame after it.
ACCENT_SURFACES = ("movers", "lasers", "ceiling", "triangle")


def surface_lead_s(surface: str) -> float:
    """Transport lead for one surface, in seconds (0 for unknown ones)."""
    key = {"movers": "MOVER_BEAT_LEAD_S", "lasers": "LASER_BEAT_LEAD_S",
           "ceiling": "LED_BEAT_LEAD_S", "triangle": "TRIANGLE_BEAT_LEAD_S",
           }.get(str(surface), "")
    if not key:
        return 0.0
    try:
        return max(0.0, float(getattr(cfg, key, 0.0)))
    except (TypeError, ValueError):                    # pragma: no cover
        return 0.0


# Which surfaces each track's one-shots speak through (for the lead).
_TRACK_SURFACES = {
    "triangle": ("triangle",),
    "moment": ACCENT_SURFACES,
    "ceremony": ("movers", "lasers", "ceiling"),
    "accent": ACCENT_SURFACES,
    "room": ACCENT_SURFACES,
}


def _norm_name(s) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


# ── identity (v1.3) ───────────────────────────────────────────────────
#
# A show file has to be recognised as belonging to the song SongLock just
# locked, and until v1.3 that recognition was a DISPLAY-NAME comparison:
# the live title (SongLockThread._artifacts_for) normalised, tested for
# exact membership against the show's `song` and its source stem. That is
# a contract on name hygiene, and name hygiene is not a contract anyone
# maintains. `_artifacts_for` starts from the WAV stem but OVERRIDES it
# with the songbrain artifact's `name` when the song has been studied —
# and Overthinker's artifact is named "auto INZO - Overthinker". So
# 'autoinzooverthinker' != 'inzooverthinker', matches() said no on every
# tick, and the hard lock was STRUCTURALLY UNREACHABLE for exactly the
# songs the rig knows best. Three gate harnesses fed clean synthetic
# titles and all three were blind to it.
#
# v1.3 makes identity layered, strongest first:
#
#   1. CONTENT KEY — `resolve_song_keys()` matches each show's
#      source_file basename against the fingerprint DB's own file list at
#      registry load and stores that row's content key. Live, `song_id`
#      IS that key (soundserver._publish: `song_id = db.key_of(sid)`), so
#      the comparison is a hash against a hash: exact, and immune to any
#      display name anywhere in the chain. An authored `song_key` still
#      overrides it.
#   2. EXACT TITLE — the v1 rule, unchanged, for shows whose WAV is not
#      in the DB at all.
#   3. TOLERANT TITLE — containment either way, with a length floor, so a
#      decorated title ("auto INZO - Overthinker", "INZO - Overthinker
#      (radio edit)") still finds its show. Ambiguity is REFUSED: if a
#      tolerant match would take more than one registered show, it takes
#      none. A wrong show is worse than no show.
#
# `resolve_show()` below is the ONE spelling of that ladder; the Director
# and the REST lookup both call it, and its `misses` are what the WHY-NOT
# diagnostic publishes when nothing matched.

TITLE_MIN_CHARS = max(3, int(getattr(cfg, "TIMECODE_TITLE_MIN_CHARS", 8)))


def _tolerant(want: str, cand: str) -> bool:
    """Is `want` the same title as `cand`, allowing DECORATION?

    Two rules, and the second one was earned. Both names normalised and
    both at least TITLE_MIN_CHARS long — so 'auto' (4) and 'zo' find
    nothing — and one an ANCHORED prefix or suffix of the other.

    Anchored, not merely contained, because decoration is added at the
    ENDS and a truncation is not: 'auto INZO - Overthinker' and 'INZO -
    Overthinker (radio edit)' are the same song wearing a prefix and a
    suffix, while 'Overthink' is a BROKEN name, and a broken name is the
    exact failure mode a tolerant rule exists to be careful about. (The
    first draft of this function used plain containment; group 11 caught
    'Overthink' arming the Overthinker show and this is the fix.)
    """
    if len(want) < TITLE_MIN_CHARS or len(cand) < TITLE_MIN_CHARS:
        return False
    lo, hi = (want, cand) if len(want) <= len(cand) else (cand, want)
    return hi.startswith(lo) or hi.endswith(lo)


# ══════════════════════════════════════════════════════════════════════
# 2. The show file
# ══════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class Anchor:
    """One hard-lock anchor: an instant chosen for a unique spectral
    signature (the timeline annexes' `fingerprint_landmarks`)."""
    t: float
    note: str = ""

    def __str__(self) -> str:                          # pragma: no cover
        return "anchor@%.3f" % self.t


@dataclass(frozen=True)
class Cue:
    """One authored cue, with its instant already resolved to seconds."""
    i: int                       # authored index (stable id; log/preview key)
    t_s: float                   # LIBRARY seconds — the authored instant
    label: str
    track: str
    action: str
    params: dict = field(default_factory=dict)
    dur: float = 0.0             # seconds (0 = the action's own length)
    at: dict = field(default_factory=dict)   # the authored `at` block, as written
    off_grid: bool = False       # authored as t_s (never snapped to the grid)
    bar: float = -1.0            # grid position (derived; -1 = before bar 0)
    beat16: float = 0.0
    # ── v2.0 tags (RL-BRIEF §4.2) ────────────────────────────────────
    section: str = ""            # which §5 bucket this cue is metered in
    rank: int = 0                # drop rank (§3.5 escalation); 0 = not a drop
    regime: str = ""             # "" = both bed regimes; "A"/"B" = the loader
                                 #   DROPS this cue when the header disagrees
    delay_s: float = 0.0         # deliberate dispatch delay (the impact
                                 #   ordering fix — never authored, derived)
    impact: bool = False         # this cue IS an impact instant (the thing
                                 #   state cues at the same instant defer to)
    expanded: bool = False       # produced by the expander, not hand-written

    @property
    def is_state(self) -> bool:
        spec = TRACK_ACTIONS.get(self.track, {}).get(self.action)
        return bool(spec and spec["state"])

    @property
    def key(self) -> tuple:
        """State identity: two cues with the same key set the same dial, so
        only the LATEST one <= position needs re-asserting.

        v2.0: `lasers.state` is per UNIT — an L statement and an R statement
        are two dials, and collapsing them would re-assert only whichever
        was written last after a seek (the pair would come back in unison
        from a mid-song lock, silently).
        """
        if self.track == "look":
            return ("look", self.action)
        if self.track == "lasers" and self.action == "state":
            return ("lasers", "state", str(self.params.get("unit", "both")))
        return (self.track, self.action)

    @property
    def due_s(self) -> float:
        """The position at which this cue is DUE: its authored instant, less
        its transport lead, plus any deliberate ordering delay."""
        return self.t_s - self.lead_s() + self.delay_s

    def lead_s(self) -> float:
        """How early this cue must be dispatched for its light to land ON
        the authored instant: the largest transport lead among the surfaces
        it speaks through. State cues are scene changes, not hits — they
        take no lead (and would look wrong nudged off their own bar)."""
        if self.is_state:
            return 0.0
        if self.action in ("step", "gesture", "pattern"):
            # v2.0: an EXPANDED laser step carries NO player-side lead. The
            # `authored` cue evaluates the published schedule at
            # `song_pos_s + LASER_SCHEDULE_LEAD_S` inside the 40 Hz DMX
            # thread (RL-BRIEF §4.4.1), so the lead is applied exactly once,
            # by the consumer that knows its own path. Leading here as well
            # would land every laser tick two transport paths early.
            return 0.0 if self.track == "lasers" else surface_lead_s(self.track)
        if self.track == "accent":
            surfs = self.params.get("surfaces") or ACCENT_SURFACES
        else:
            surfs = _TRACK_SURFACES.get(self.track, ())
        return max([surface_lead_s(s) for s in surfs] or [0.0])

    def describe(self) -> str:
        bits = []
        for k in sorted(self.params):
            bits.append("%s=%s" % (k, self.params[k]))
        p = (" " + " ".join(bits)) if bits else ""
        return "%s.%s%s" % (self.track, self.action, p)


# The section kinds the density law (L4) meters against. Everything the
# brief's table names, plus "fill" for the bar-8/16 fill and "void" for an
# authored silence long enough to be its own bucket.
SECTION_KINDS = ("intro", "speech", "ambient", "groove", "verse", "breakdown",
                 "build", "drop", "drop_body", "fill", "outro", "void")

# Which of those are metered as a DROP for the tighter L4/L6/L7/L8 rows.
DROP_KINDS = ("drop", "drop_body", "fill")


@dataclass(frozen=True)
class Section:
    """One authored §5 bucket: what kind of music this span is, so the
    density floors, the anti-periodicity windows and the escalation score
    are all measured against the right column of RL-BRIEF's L4 table.

    Authored in the show header (`sections`), cross-checked against the
    verified timeline annex's landmarks by the validator. `rank` is the
    drop rank (§3.5) — the reserved-word ladder and the escalation score
    both key on it.
    """
    name: str
    kind: str
    t0: float
    t1: float
    rank: int = 0
    note: str = ""

    def covers(self, t: float) -> bool:
        return self.t0 <= float(t) < self.t1

    @property
    def span_s(self) -> float:
        return max(0.0, self.t1 - self.t0)

    @property
    def is_drop(self) -> bool:
        return self.kind in DROP_KINDS


@dataclass
class TimecodeShow:
    """A validated show file with its grid and cue instants precomputed."""
    song: str
    source_file: str
    path: str
    bpm: float
    downbeat0_s: float
    beats_per_bar: int
    anchors: tuple
    confirm_n: int
    tol_ms: float
    cues: tuple
    duration_s: float = 0.0
    song_key: str = ""           # AUTHORED override (usually absent)
    resolved_key: str = ""       # v1.3: filled from the fingerprint DB at
                                 #   registry load — see resolve_song_keys()
    key_db: str = ""             # which DB resolved_key came from (""  =
                                 #   never resolved; makes the pass idempotent)
    profile: str = ""            # show.profiles key ("" = keep the live guess)
    notes: str = ""
    expectations: "AnchorExpectations | None" = None
    # ── v2.0 header (RL-BRIEF §4.2) ──────────────────────────────────
    authority: str = "shared"    # "shared" = v1.x (the generative layer is a
                                 #   collaborator); "exclusive" = L1, the show
                                 #   owns the clock and nothing generative
                                 #   changes the room between lock and end
    bed_regime: str = "A"        # §3.7: "A" = hard ceiling, "B" = resting
                                 #   level with authored impact excursions
    bed_level: float = 0.25      # L12: where movers/ceiling/triangle rest
    laser_palettes: dict = field(default_factory=dict)   # name -> {c1,c2,...}
    lanes_file: str = ""         # the transcribed onset annex (§4.7)
    lane_map: dict = field(default_factory=dict)         # section -> {lane: dim}
    sections: tuple = ()         # Section rows, in time order
    strobe_budget_s: float = -1.0    # authored CH1 gate seconds for the show
    allow_unverified: bool = False   # bench-tag escape hatch (never on a gate)
    expanded: tuple = ()         # ExpandedEvent rows — the canonical list
                                 #   every §5 metric is computed on
    lanes: dict = field(default_factory=dict)    # the annex's onset lanes
    gestures: dict = field(default_factory=dict)  # the macro registry used
    source_cues: tuple = ()      # the HAND-WRITTEN list, before expansion —
                                 #   what the cue sheet prints and what a
                                 #   human diffs; `cues` is what dispatches
    schedule: object = None      # the LaserSchedule published on ShowFrame
    laws: object = None          # the last LawReport from validate_file

    # ── grid ──────────────────────────────────────────────────────────
    @property
    def beat_s(self) -> float:
        return 60.0 / self.bpm

    @property
    def bar_s(self) -> float:
        return self.beats_per_bar * self.beat_s

    def t_of(self, bar: float, beat16: float = 0.0) -> float:
        """Authored grid position -> library seconds. `bar` may be a float
        (the annexes carry fractional bars); `beat16` counts SIXTEENTHS from
        the bar line, so 4 = beat 2 and 6 = the 'e-and' of beat 2."""
        beats = float(bar) * self.beats_per_bar + float(beat16) / 4.0
        return self.downbeat0_s + beats * self.beat_s

    def grid_at(self, t: float) -> tuple:
        """Library seconds -> (bar, beat16) on the authored grid."""
        beats = (float(t) - self.downbeat0_s) / self.beat_s
        bar = math.floor(beats / self.beats_per_bar)
        return bar, (beats - bar * self.beats_per_bar) * 4.0

    # ── cue lookup ────────────────────────────────────────────────────
    @property
    def cue_times(self) -> list:
        return [c.t_s for c in self.cues]

    def next_index(self, pos: float) -> int:
        """First cue index with t_s >= pos (len(cues) when past the end)."""
        return bisect.bisect_left(self.cue_times, pos)

    def state_cues_at(self, pos: float) -> list:
        """The latest STATE cue <= pos for each dial, in authored order —
        section 3's mid-song scene reconstruction."""
        latest: dict = {}
        for c in self.cues:
            if c.t_s > pos:
                break
            if c.is_state:
                latest[c.key] = c
        return sorted(latest.values(), key=lambda c: (c.t_s, c.i))

    # ── identity (v1.3; see the note above TITLE_MIN_CHARS) ───────────
    @property
    def key(self) -> str:
        """The content key this show belongs to: the authored `song_key`
        when the file states one, else whatever the fingerprint DB
        resolved from its source_file. "" when neither exists."""
        return self.song_key or self.resolved_key

    @property
    def key_source(self) -> str:
        return ("authored" if self.song_key
                else ("db" if self.resolved_key else ""))

    @property
    def names(self) -> tuple:
        """The normalised display names this show answers to."""
        return (_norm_name(self.song), _norm_name(Path(self.source_file).stem))

    def arm_names(self) -> tuple:
        """Every string this show answers to, as a human reads them: the
        content key first (the identity that actually decides), then the
        display names the fallback ladder compares. Published so the boot
        log and /show/timecode can PRINT the rule instead of reproducing
        it — widen the rule here and every reader widens with it."""
        out = []
        for v in (self.key, self.song, Path(self.source_file).stem):
            v = str(v or "").strip()
            if v and v not in out:
                out.append(v)
        return tuple(out)

    def matches(self, title: str, song_id: str = "") -> bool:
        """Is this the show file for the song SongLock just locked?

        EXACT only: content key, or an exactly-equal normalised name. The
        tolerant name rule lives in `resolve_show()`, because accepting a
        decorated title is only safe once the whole registry has been
        checked for a second show it would also fit.
        """
        k = self.key
        if song_id and k and str(song_id) == k:
            return True
        want = _norm_name(title)
        if not want:
            return False
        return want in self.names

    def title_near(self, title: str) -> bool:
        """The tolerant name test: this show's name or its source stem is
        an anchored prefix/suffix of the live title, or the live title is
        one of theirs — both at least TITLE_MIN_CHARS long."""
        want = _norm_name(title)
        return any(_tolerant(want, c) for c in self.names if c)

    def near_miss(self, title: str, song_id: str = "") -> dict:
        """Why this show did NOT match — one JSON-safe row of the WHY-NOT
        diagnostic. Says which of the three tests failed and with what,
        so the answer is readable without a debugger attached."""
        want, sid, k = _norm_name(title), str(song_id or ""), self.key
        show_n, stem_n = self.names
        alts = [n for n in dict.fromkeys((show_n, stem_n)) if n]
        if not k:
            parts = ["no song_key: %s is not in the fingerprint DB"
                     % os.path.basename(self.source_file)]
        elif not sid:
            parts = ["song_key %s not compared (live song_id is empty)" % k]
        elif sid == k:
            parts = ["song_key %s MATCHES" % k]
        else:
            parts = ["song_key %s != live song_id %s" % (k, sid)]
        if not want:
            parts.append("the live title is empty")
        elif want in alts:
            parts.append("title %r matches exactly" % want)
        elif self.title_near(title):
            parts.append("title %r is a TOLERANT match for %s"
                         % (want, " / ".join(repr(a) for a in alts)))
        else:
            parts.append("title %r is not %s"
                         % (want, " or ".join(repr(a) for a in alts)))
        why = "; ".join(parts)
        return {"show": self.song,
                "file": os.path.basename(self.path),
                "source": os.path.basename(self.source_file),
                "key": k, "key_source": self.key_source,
                "show_norm": show_n, "stem_norm": stem_n,
                "title_near": bool(self.title_near(title)),
                "why": why}

    # ── v2.0 helpers ─────────────────────────────────────────────────
    @property
    def is_exclusive(self) -> bool:
        """L1: does this show own the clock? Read by the Director at
        LOCKED_HARD; a config switch can force the whole registry back to
        the v1.x behaviour without editing a show file."""
        return (self.authority == "exclusive"
                and bool(getattr(cfg, "TIMECODE_EXCLUSIVE_ENABLED", True)))

    @property
    def sixteenth_s(self) -> float:
        return self.beat_s / 4.0

    @property
    def steps_per_bar(self) -> int:
        """The authoring grid: 16 steps in 4/4, 12 in 3/4 (RL-BRIEF L13)."""
        return int(self.beats_per_bar) * 4

    def section_at(self, t: float):
        """Which authored §5 bucket `t` falls in ("" when unbucketed)."""
        for s in self.sections:
            if s.covers(t):
                return s
        return None

    def slot_of(self, t: float) -> int:
        """The sixteenth slot of `t` inside its bar, 0..steps_per_bar-1.

        Quantised to the NEAREST slot, and wrapped: a hit authored 65 ms
        behind bar 76 belongs to slot 0 of bar 76, not to the last slot of
        bar 75, because that is the note the ear assigns it to.
        """
        n = self.steps_per_bar
        beats = (float(t) - self.downbeat0_s) / self.beat_s
        return int(round(beats * 4.0)) % n

    def strobe_budget(self) -> float:
        """The show's own CH1 gate-seconds budget. Under exclusive authority
        the AUTHOR is the budget, inside the hard ceilings (RL-BRIEF §6) —
        LASER_STROBE_MAX_HZ and the 10 Hz house rule still bind every edge.
        """
        if self.strobe_budget_s >= 0.0:
            return self.strobe_budget_s
        return float(getattr(cfg, "TIMECODE_STROBE_BUDGET_DEFAULT", 12.0))

    def expanded_path(self) -> Path:
        p = Path(self.path)
        return p.with_name(p.name.replace(".json", "") + ".expanded.json")

    @property
    def end_s(self) -> float:
        """When the show is over: the file's own duration when it carries
        one, else the last cue plus a bar."""
        if self.duration_s > 0.0:
            return self.duration_s
        return (self.cues[-1].t_s + self.bar_s) if self.cues else 0.0

    def source_path(self) -> Path:
        """The WAV, resolved: as written when absolute, else relative to the
        repo root (the annexes write `music/<song>.wav`)."""
        p = Path(self.source_file)
        if p.is_absolute():
            return p
        root = Path(__file__).resolve().parent.parent
        cand = root / self.source_file
        if cand.exists():
            return cand
        return (Path(self.path).resolve().parent / self.source_file)

    def sidecar_path(self) -> Path:
        p = Path(self.path)
        return p.with_name(p.name.replace(".json", "") + ".anchors.npz")


# ── validation helpers ────────────────────────────────────────────────

def _req(d: dict, key: str, where: str, types, path: str):
    if key not in d:
        raise TimecodeError("%s: %s is missing %r" % (path, where, key))
    v = d[key]
    if not isinstance(v, types):
        raise TimecodeError("%s: %s.%s must be %s, got %r"
                            % (path, where, key, _tname(types), v))
    return v


def _tname(types) -> str:
    if isinstance(types, tuple):
        return " or ".join(t.__name__ for t in types)
    return types.__name__


def _num(v, where: str, path: str, *, lo=None, hi=None) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise TimecodeError("%s: %s must be a number, got %r" % (path, where, v))
    f = float(v)
    if not math.isfinite(f):
        raise TimecodeError("%s: %s must be finite, got %r" % (path, where, v))
    if lo is not None and f < lo:
        raise TimecodeError("%s: %s must be >= %s, got %s" % (path, where, lo, f))
    if hi is not None and f > hi:
        raise TimecodeError("%s: %s must be <= %s, got %s" % (path, where, hi, f))
    return f


def _parse_cue(raw, i: int, show_bits: dict, path: str) -> Cue:
    where = "cues[%d]" % i
    if not isinstance(raw, dict):
        raise TimecodeError("%s: %s must be an object" % (path, where))
    at = _req(raw, "at", where, dict, path)
    has_t = "t_s" in at
    has_grid = "bar" in at or "beat16" in at
    if has_t and has_grid:
        raise TimecodeError("%s: %s.at carries BOTH t_s and bar/beat16 — one "
                            "instant, one authority" % (path, where))
    if not has_t and not has_grid:
        raise TimecodeError("%s: %s.at needs {bar, beat16} or {t_s}"
                            % (path, where))
    bpb = int(show_bits["beats_per_bar"])
    if has_t:
        t_s = _num(at["t_s"], "%s.at.t_s" % where, path, lo=0.0)
        beats = (t_s - show_bits["downbeat0_s"]) / show_bits["beat_s"]
        bar = math.floor(beats / bpb)
        beat16 = (beats - bar * bpb) * 4.0
        off_grid = True
    else:
        bar = _num(at.get("bar", 0.0), "%s.at.bar" % where, path)
        beat16 = _num(at.get("beat16", 0.0), "%s.at.beat16" % where, path,
                      lo=0.0, hi=float(bpb) * 4.0)
        t_s = (show_bits["downbeat0_s"]
               + (bar * bpb + beat16 / 4.0) * show_bits["beat_s"])
        off_grid = False
        if t_s < 0.0:
            raise TimecodeError("%s: %s resolves to %.3f s — before the file "
                                "starts" % (path, where, t_s))
    label = str(raw.get("label", "") or "")
    if not label:
        raise TimecodeError("%s: %s needs a label (the cue sheet is read by "
                            "humans)" % (path, where))
    track = str(_req(raw, "track", where, str, path))
    if track not in TRACKS:
        raise TimecodeError("%s: %s unknown track %r (known: %s)"
                            % (path, where, track, ", ".join(TRACKS)))
    action = str(_req(raw, "action", where, str, path))
    spec = TRACK_ACTIONS[track].get(action)
    if spec is None:
        raise TimecodeError("%s: %s track %r has no action %r (known: %s)"
                            % (path, where, track, action,
                               ", ".join(sorted(TRACK_ACTIONS[track]))))
    params = raw.get("params") or {}
    if not isinstance(params, dict):
        raise TimecodeError("%s: %s.params must be an object" % (path, where))
    params = dict(params)
    for k in spec["req"]:
        if k not in params:
            raise TimecodeError("%s: %s %s.%s needs params.%s"
                                % (path, where, track, action, k))
    allowed = set(spec["req"]) | set(spec["opt"])
    for k in params:
        if k not in allowed:
            raise TimecodeError("%s: %s %s.%s has no parameter %r (allowed: %s)"
                                % (path, where, track, action, k,
                                   ", ".join(sorted(allowed)) or "none"))
    _check_params(track, action, params, where, path)
    dur = _num(raw.get("dur", 0.0), "%s.dur" % where, path, lo=0.0)
    if track == "room" and action == "hold" and dur <= 0.0:
        raise TimecodeError("%s: %s room.hold needs a dur — a carrier with no "
                            "end is a latch, and carriers are never latchable"
                            % (path, where))
    # ── v2.0 tags (RL-BRIEF §4.2) ────────────────────────────────────
    section = str(raw.get("section", "") or "")
    rank = raw.get("rank", 0)
    if isinstance(rank, bool) or not isinstance(rank, int) or not 0 <= rank <= 8:
        raise TimecodeError("%s: %s.rank must be an int 0..8 (the drop rank, "
                            "0 = not a drop), got %r" % (path, where, rank))
    regime = str(raw.get("regime", "") or "")
    if regime not in ("", "A", "B"):
        raise TimecodeError("%s: %s.regime must be \"A\" or \"B\" (§3.7), "
                            "got %r" % (path, where, regime))
    impact = raw.get("impact")
    if impact is not None and not isinstance(impact, bool):
        raise TimecodeError("%s: %s.impact must be true/false" % (path, where))
    if impact is None:
        impact = _is_impact(track, action, params)
    return Cue(i=i, t_s=float(t_s), label=label, track=track, action=action,
               params=params, dur=dur, at=dict(at), off_grid=off_grid,
               bar=float(bar), beat16=float(beat16),
               section=section, rank=int(rank), regime=regime,
               impact=bool(impact))


# The impact instants everything else at the same instant defers to
# (RL-diagnosis §4: the one-frame release-order glitch at 181.32 / 78.17).
_IMPACT_GESTURES = ("white_hit", "rehit", "cross")


def _is_impact(track: str, action: str, params: dict) -> bool:
    if track == "ceremony" and action == "drop":
        return True
    if track == "lasers" and action == "gesture":
        return str(params.get("kind", "")) in _IMPACT_GESTURES
    return False


def _apply_impact_ordering(cues) -> tuple:
    """RL-BRIEF §4.5.3 — state cues and releases authored at the same instant
    as an impact dispatch AFTER the impact's first frame.

    The diagnosis measured what the other order does: Overthinker's biggest
    slam (181.335) had a `look: auto` release on the same instant, the
    release landed one tick FIRST, and for 10 ms the room published
    `peak / scatter_chase / scissor / grand_master 0.4` — a glitch frame at
    the most important instant of the show. Angst's 78.171 did the same.

    So the impact keeps the instant, and every state cue (and every `auto`
    release, which is a state cue) inside TIMECODE_IMPACT_WINDOW_S of it is
    pushed one DMX frame later. One frame is deliberate: long enough that
    the impact's own frame is published alone, short enough that the scene
    the author wrote for the drop is standing by the second frame.
    """
    win = float(getattr(cfg, "TIMECODE_IMPACT_WINDOW_S", 0.030))
    delay = float(getattr(cfg, "TIMECODE_IMPACT_ORDER_S", 0.025))
    if delay <= 0.0:
        return tuple(cues)
    impacts = sorted(c.t_s for c in cues if c.impact)
    if not impacts:
        return tuple(cues)
    out = []
    for c in cues:
        if c.is_state and c.delay_s <= 0.0:
            j = bisect.bisect_left(impacts, c.t_s - win)
            if j < len(impacts) and abs(impacts[j] - c.t_s) <= win:
                out.append(dataclasses.replace(c, delay_s=delay))
                continue
        out.append(c)
    return tuple(out)


def _check_params(track: str, action: str, params: dict, where: str,
                  path: str) -> None:
    """Type/range checks that do not need the Director's registries (those
    are WARNINGS in validate_file, never load errors: a show file authored
    against a newer surface vocabulary must still load)."""
    if "level" in params:
        _num(params["level"], "%s.params.level" % where, path, lo=0.0, hi=1.0)
    if "bars" in params:
        # A MOMENT's `bars` is a whole number of bars it occupies; a
        # GESTURE's is how long the gesture takes, and half a bar is a
        # perfectly ordinary angle sweep.
        if action in ("gesture", "pattern", "step"):
            _num(params["bars"], "%s.params.bars" % where, path,
                 lo=0.0625, hi=64.0)
        else:
            _num(params["bars"], "%s.params.bars" % where, path,
                 lo=1.0, hi=64.0)
    if "escalation" in params:
        _num(params["escalation"], "%s.params.escalation" % where, path,
             lo=0.0, hi=3.0)
    if "ceremony" in params:
        _num(params["ceremony"], "%s.params.ceremony" % where, path,
             lo=0.0, hi=3.0)
    for k in ("on", "white", "gasp", "finale"):
        if k in params and not isinstance(params[k], bool):
            raise TimecodeError("%s: %s.params.%s must be true/false, got %r"
                                % (path, where, k, params[k]))
    for k in ("name", "carrier", "arc", "hit", "reveal", "why"):
        if k in params and not isinstance(params[k], str):
            raise TimecodeError("%s: %s.params.%s must be a string, got %r"
                                % (path, where, k, params[k]))
    for k in ("keys", "surfaces"):
        if k in params:
            v = params[k]
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                raise TimecodeError("%s: %s.params.%s must be a list of "
                                    "strings" % (path, where, k))
            params[k] = [str(x) for x in v]
    if track == "accent" and action == "hit":
        for s in params.get("surfaces", ()) or ():
            if s not in ACCENT_SURFACES:
                raise TimecodeError("%s: %s accent surface %r unknown (known: "
                                    "%s)" % (path, where, s,
                                             ", ".join(ACCENT_SURFACES)))
    # ── v2.0 (RL-BRIEF §4.3) ─────────────────────────────────────────
    if "dur_ms" in params:
        _num(params["dur_ms"], "%s.params.dur_ms" % where, path,
             lo=0.0, hi=60000.0)
    if "unit" in params and str(params["unit"]) not in UNITS:
        raise TimecodeError("%s: %s.params.unit must be one of %s, got %r"
                            % (path, where, ", ".join(UNITS), params["unit"]))
    if "symmetry" in params and str(params["symmetry"]) not in SYMMETRIES:
        raise TimecodeError("%s: %s.params.symmetry must be one of %s, got %r"
                            % (path, where, ", ".join(SYMMETRIES),
                               params["symmetry"]))
    for k in ("size", "x", "y", "angle", "flow", "yflip", "wave"):
        if k in params:
            _num(params[k], "%s.params.%s" % (where, k), path, lo=0.0, hi=1.0)
    if "draw" in params:
        _num(params["draw"], "%s.params.draw" % where, path, lo=0.0, hi=255.0)
    if "hz" in params:
        _num(params["hz"], "%s.params.hz" % where, path, lo=0.0, hi=64.0)
    if "ms" in params:
        _num(params["ms"], "%s.params.ms" % where, path, lo=0.0, hi=60000.0)
    if "frames" in params:
        _num(params["frames"], "%s.params.frames" % where, path,
             lo=1.0, hi=400.0)
    if "beats" in params:
        _num(params["beats"], "%s.params.beats" % where, path,
             lo=0.0, hi=64.0)
    if "len_bars" in params:
        _num(params["len_bars"], "%s.params.len_bars" % where, path,
             lo=0.0625, hi=64.0)
    if "repeat" in params:
        r = params["repeat"]
        if isinstance(r, bool) or not isinstance(r, int) or not 1 <= r <= 256:
            raise TimecodeError("%s: %s.params.repeat must be an int 1..256, "
                                "got %r" % (path, where, r))
    if "spin" in params:
        sp = params["spin"]
        if not isinstance(sp, dict):
            raise TimecodeError("%s: %s.params.spin must be an object "
                                "{v, ccw}" % (path, where))
        _num(sp.get("v", 0.0), "%s.params.spin.v" % where, path, lo=0.0,
             hi=0.30)
    if "lit" in params and not isinstance(params["lit"], bool):
        raise TimecodeError("%s: %s.params.lit must be true/false"
                            % (path, where))
    if "crossed" in params and not isinstance(params["crossed"], bool):
        raise TimecodeError("%s: %s.params.crossed must be true/false"
                            % (path, where))
    if track in PATTERN_TRACKS and action == "pattern":
        _check_pattern(track, params, where, path)
    if track == "lasers" and action == "gesture":
        _check_gesture(params, where, path)
    if action == "step":
        dim = str(params.get("dim", ""))
        if dim not in LANE_KINDS.get(track, ()):
            raise TimecodeError("%s: %s %s.step dimension %r is not a lane of "
                                "the %s track (known: %s)"
                                % (path, where, track, dim, track,
                                   ", ".join(LANE_KINDS.get(track, ()))))
        if "onsets" in params:
            known = tuple(getattr(cfg, "TIMECODE_LANES", ()))
            if str(params["onsets"]) not in known:
                raise TimecodeError("%s: %s %s.step declares onsets=%r, which "
                                    "is not a transcribed lane (known: %s)"
                                    % (path, where, track, params["onsets"],
                                       ", ".join(known)))



# ══════════════════════════════════════════════════════════════════════
# 2b. THE PATTERN LANGUAGE  (TIMECODE.md v2.0 §1b; RL-BRIEF §4.1/§4.3)
#
# Count first, then decide the form. Overthinker at the brief's TARGET
# density is ~30 statements + ~70 gestures + ~450 laser ticks + ~400 bed
# events = about 950 events; Angst about 800. At 7-9 lines of JSON per cue
# that is 7-9 thousand lines per show — unreviewable by eye, un-auditable
# against the anti-periodicity law, and unfixable in bulk when the bench
# corrects a byte or the transcription corrects a lane.
#
# So: hand-written per-event JSON stays the right form for STATEMENTS,
# GESTURES and every off-grid hit (about 120 entries per show), and the
# TICK layer — which is by nature a rhythm applied to a lane — is authored
# as a bar-length step sequencer that is EXPANDED AT LOAD into ordinary
# per-step events. A pattern of one step is a per-event cue, so nothing is
# lost by having the sequencer, and the expanded list is written to disk
# (<song>.timecode.expanded.json) so the validator, the gate and a human
# all read exactly what will fire.
#
# NO RANDOMNESS ANYWHERE. Variety is authored through enumerated cycles
# (`vary.cycle`, `swap_units_every_bars`, `cycle_beats`). Two loads of the
# same file produce byte-identical expansions, which is the only way a
# rehearsal means anything.
# ══════════════════════════════════════════════════════════════════════

# Which tracks speak the pattern grammar at all.
PATTERN_TRACKS = ("lasers", "movers", "ceiling", "triangle")

# `unit` addresses the pair. Room space throughout: 0 = house left, 1 =
# house right, and the engine converts for the mirrored right unit
# (RL-fixture-envelope §6.3). `alt` alternates per HIT, which is how a
# canon is written without a second cue.
UNITS = ("both", "L", "R", "alt")

# L10: symmetry is a STATEMENT variable, not a per-note one.
SYMMETRIES = ("mirror", "unison", "opposed", "crossed", "canon",
              "solo_L", "solo_R")

# The lanes each track can play. One dimension per lane; the validator
# refuses two lanes moving the same dimension in the same window (L5), and
# refuses a tick lane and a gesture sharing a dimension (§2.5 rule 3).
LANE_KINDS = {
    "lasers": ("size", "size_follow", "gate", "color", "x", "y", "angle",
               "yflip", "draw", "pattern", "lit", "canon", "freeze",
               "symmetry"),
    # The bed answers notes only as the rhythm echo (a dimmer chase while
    # the lasers hold) or the low-frequency visualiser — never as geometry,
    # and never in a lane the lasers are playing in the same bar (L2).
    "movers": ("dim", "pose", "flash"),
    "ceiling": ("dim", "flash", "program"),
    "triangle": ("dim", "flash"),
}

# How each lane reads its step characters.
_LEVEL_LANES = ("size", "dim", "draw")
_POS_LANES = ("x", "y", "angle")
_TOKEN_LANES = ("color", "pattern", "pose", "program", "flash", "symmetry")
_BOOL_LANES = ("yflip", "lit")
_GATE_LANES = ("gate",)

# The held carriers that SPEND the room's strobe budget. Mirrors
# show.director.STROBE_CLASS_MOMENTS (which cannot be imported here — the
# Director imports this module) so L13 prices what the Director's exclusive
# meter bills: `room.hold strobe` is real strobe seconds on the wire.
# `led_strobe` is billed separately at LED_STROBE_WEIGHT (§9.4 grammar).
_HOLD_STROBE_CLASS = ("strobe", "blinder", "strobe_front", "strobe_bar",
                      "strobe_gate")
_HOLD_LED_STROBE = "led_strobe"

# ── The laser address space, in bytes (RL-fixture-envelope §1/§4/§8.1) ─
#
# Only the names below exist. `pattern` resolves to a (CH4 group, CH5
# select) pair; `color` to a CH2 value. Each carries the BENCH TAG that
# licenses it: a name whose tag is False is a validator ERROR unless the
# show header sets `allow_unverified` (which a gate run never does), because
# a note-resolution show authored against a guessed byte is wrong on every
# one of thousands of cues — RL-fixture-envelope §0, the blocking one.
#
# (group, CH5 byte, tag key or True when the byte is field-verified)
LASER_PATTERN_BYTES = {
    "fan":      ("edge", 51, True),      # field-verified as rendering
    "wide_fan": ("geo", 158, True),      # field-verified as rendering
    "line":     ("geo", 7, True),        # field-verified: horizontal line
    "dots":     ("dots", 51, True),      # field-verified as rendering
    "cone":     ("geo", 71, "circle_verified"),   # GUESS until the bench
}

# CH2. The fixed colours come from the manufacturer's personality chart
# (authoritative); the segment BANK centres are clone guesses that the
# bench 'segtest' confirms, and 16/32-seg are gated on it.
LASER_COLOR_BYTES = {
    "white": (5, True), "red": (15, True), "blue": (25, True),
    "pink": (35, True), "cyan": (45, True), "yellow": (55, True),
    "green": (65, True),
    "seg2": (102, True), "seg8": (153, True),
    "seg16": (186, "seg_verified"), "seg32": (232, "seg_verified"),
}
# Palette indirections resolved through the header's `laser_palettes`.
PALETTE_COLORS = ("c1", "c2")
# CH12 yflip cleanliness is ASSUMED, never measured (envelope §0) — T6 is a
# B-status primitive, so the lane is bench-gated like the guessed bytes.
YFLIP_TAG = "yflip_verified"
DRAW_TAG = "draw_verified"

# Which room MOMENTS the laser layer actually reads (RL-fixture-envelope
# §6.5). `MOMENT_BARS` publishes many more, and `dmx/laser.py` reads these:
# authoring any other name on the laser surface produces no light at all.
# Discovered from dmx.laser when it publishes its own list — T1 owns that
# file, and a table duplicated across two owners is a table that drifts —
# and falls back to the envelope's measured seven.
_LASER_MOMENTS_FALLBACK = ("laser_statement", "room_wave", "unison_hit",
                           "re_hit", "scissor_hero", "fan_wipe", "gasp")


def _laser_moment_names() -> frozenset:
    try:
        from dmx import laser as _l                 # noqa: WPS433 - lazy
        got = getattr(_l, "MOMENT_NAMES", None)
        if got:
            return frozenset(str(x) for x in got)
    except Exception:                               # noqa: BLE001
        pass
    return frozenset(_LASER_MOMENTS_FALLBACK)


LASER_MOMENT_NAMES = _laser_moment_names()


def _bench():
    """T1's bench table (`dmx.laser_authored`), when it is importable.

    THE TABLE HAS ONE OWNER. The fixture layer decides which bytes the
    bench has verified — it is the layer that puts them on the wire and the
    layer `laser_test.py` writes back into — so the validator asks IT
    rather than keeping a second copy that drifts. The tables below are the
    fallback for a tree where dmx/ cannot import (a bench machine with no
    Director, a docs-only checkout), and they carry the same four
    field-verified selects the envelope §0 records.
    """
    try:
        from dmx import laser_authored as la          # noqa: WPS433 - lazy
        return la
    except Exception:                                 # noqa: BLE001
        return None


def _laser_tag(key) -> bool:
    """Is this byte licensed? `True` means field-verified; a string names the
    flag in `config.LASER_PATTERN_TAGS` that the bench session flips."""
    if key is True:
        return True
    tags = getattr(cfg, "LASER_PATTERN_TAGS", None)
    if not isinstance(tags, dict):
        return False
    return bool(tags.get(str(key), False))


def laser_color_byte(name: str, palettes_: dict = None) -> tuple:
    """(CH2 byte, verified) for one authored colour name, resolving `c1`/`c2`
    through the show's laser palette. (-1, False) for an unknown name."""
    n = str(name or "")
    if n in PALETTE_COLORS and isinstance(palettes_, dict):
        n = str(palettes_.get(n, "") or "")
    la = _bench()
    if la is not None:
        try:
            ch2, ok, _why = la.resolve_color(n)
            if ok or n in getattr(la, "bench_table")().get("colors", {}):
                return int(ch2), bool(ok)
            return -1, False
        except Exception:                             # noqa: BLE001
            pass
    row = LASER_COLOR_BYTES.get(n)
    if row is None:
        return -1, False
    return int(row[0]), _laser_tag(row[1])


def laser_pattern_bytes(name: str) -> tuple:
    """(group, sel 0..1, verified, known) for one authored pattern name."""
    la = _bench()
    if la is not None:
        try:
            grp, sel, _ext, ok, why = la.resolve_pattern(str(name))
            known = "unknown pattern name" not in str(why)
            return grp, float(sel), bool(ok), known
        except Exception:                             # noqa: BLE001
            pass
    row = LASER_PATTERN_BYTES.get(str(name))
    if row is None:
        return "edge", 51 / 255.0, False, False
    return row[0], row[1] / 255.0, _laser_tag(row[2]), True


def laser_pattern_class(name: str) -> str:
    """The bench table's shape FAMILY (fanlike / line / dot) for one authored
    pattern name, '' when the name is unknown. A same-class switch is the
    chop the bench verified clean; a cross-class switch snaps CH8 and CH14
    in the same frame and still hides in the dark (RL-fixture-envelope P1).

    The bench table has FOUR extent classes since P0-2 (gate 7): `tall` was
    split out of `fanlike` so the SIZE rule can tell a flat beam fan from a
    closed shape that hangs below its centre at angle 0. That is a fact
    about height, not about which family of looks a shape belongs to, so it
    folds back here through `extent_family` — L8 asks whether the chop stays
    inside one kind of picture, and the answer did not change when the
    safety rule learned to read the wheel."""
    la = _bench()
    if la is not None:
        try:
            _grp, _sel, ext, _ok, why = la.resolve_pattern(str(name))
            if "unknown pattern name" in str(why):
                return ""
            fam = getattr(la, "extent_family", None)
            return str(fam(ext) if callable(fam) else (ext or ""))
        except Exception:                             # noqa: BLE001
            pass
    return ""


def laser_capability(name: str) -> bool:
    """Has the bench licensed this channel capability (yflip_cut, draw_band1,
    pattern_chop, x_travel, ...)? Unknown capabilities are UNVERIFIED, never
    silently allowed."""
    la = _bench()
    if la is not None:
        try:
            ok, _why, _ent = la.capability(str(name))
            return bool(ok)
        except Exception:                             # noqa: BLE001
            pass
    return _laser_tag({"yflip_cut": YFLIP_TAG,
                       "draw_band1": DRAW_TAG,
                       "draw_band2": DRAW_TAG}.get(str(name), str(name)))


# ── The step-string grammar (RL-BRIEF §4.3) ──────────────────────────
#
#   .   rest                       -   sustain the previous value
#   x   hit at the lane's `hit`    _   forced return to base
#   1-9 hit at base + (hit-base)*n/9
#   0-9 a-f  (x/y/angle lanes) 16 positions across `range`
#   s   (gate lane) burst at `hz` for `ms`
#   |   bar separator, ignored     whitespace ignored
#
# One character per step; `grid` steps per bar. That is 16 in 4/4 and 12 in
# a 3-beat bar, which is the authoring grid the timing floors are stated in.
STEP_REST = "."
STEP_SUSTAIN = "-"
STEP_BASE = "_"
STEP_HIT = "x"
STEP_BURST = "s"
_HEX16 = "0123456789abcdef"


def parse_steps(steps, grid: int, len_bars: float, where: str,
                path: str) -> str:
    """One lane's step string, normalised to exactly `grid * len_bars`
    characters. Accepts a list of per-bar strings (how a long pattern stays
    readable) or one string with `|` bar separators."""
    if isinstance(steps, (list, tuple)):
        steps = "|".join(str(s) for s in steps)
    if not isinstance(steps, str):
        raise TimecodeError("%s: %s steps must be a string (or a list of "
                            "them), got %r" % (path, where, steps))
    body = "".join(ch for ch in steps if ch not in "| \t\n")
    want = int(round(float(grid) * float(len_bars)))
    if want <= 0:
        raise TimecodeError("%s: %s has no steps (grid %s x len_bars %s)"
                            % (path, where, grid, len_bars))
    if len(body) != want:
        raise TimecodeError("%s: %s has %d steps but grid %d x len_bars %g = "
                            "%d — a step string states the whole window, so a "
                            "miscount is a rhythm the author did not write"
                            % (path, where, len(body), grid, len_bars, want))
    return body


def _step_value(ch: str, kind: str, lane: dict, prev, base: float,
                where: str, path: str):
    """One character -> (value, is_event). `None` value means 'no event'."""
    if ch == STEP_REST:
        return None, False
    if ch == STEP_SUSTAIN:
        return prev, False          # extends the previous event, no new one
    if ch == STEP_BASE:
        return base, True
    if kind in _GATE_LANES:
        if ch == STEP_HIT:
            return "chop", True
        if ch == STEP_BURST:
            return "burst", True
        raise TimecodeError("%s: %s gate lanes take '.', 'x' (chop), 's' "
                            "(burst), '-' or '_', got %r"
                            % (path, where, ch))
    if kind in _TOKEN_LANES:
        tokens = lane.get("tokens") or {}
        if ch not in tokens:
            raise TimecodeError("%s: %s step %r has no entry in this lane's "
                                "`tokens` (a %s lane spells its values out, so "
                                "the cue sheet reads)" % (path, where, ch, kind))
        return str(tokens[ch]), True
    if kind in _BOOL_LANES:
        if ch == STEP_HIT:
            return 1.0, True
        if ch in "01":
            return float(ch), True
        raise TimecodeError("%s: %s %s lanes take '.', 'x', '0', '1', '-' or "
                            "'_', got %r" % (path, where, kind, ch))
    if kind in _POS_LANES:
        rng = lane.get("range") or [0.0, 1.0]
        lo, hi = float(rng[0]), float(rng[1])
        if ch == STEP_HIT:
            return hi, True
        j = _HEX16.find(ch)
        if j < 0:
            raise TimecodeError("%s: %s position lanes take '0'-'9','a'-'f' "
                                "(16 places across `range`), 'x', '.', '-' or "
                                "'_', got %r" % (path, where, ch))
        return lo + (hi - lo) * (j / 15.0), True
    # level lanes
    hit = float(lane.get("hit", 1.0))
    if ch == STEP_HIT:
        return hit, True
    if ch.isdigit():
        n = int(ch)
        if n == 0:
            return base, True
        return base + (hit - base) * (n / 9.0), True
    raise TimecodeError("%s: %s level lanes take '.', 'x', '1'-'9', '-' or "
                        "'_', got %r" % (path, where, ch))


# ── The expanded event ───────────────────────────────────────────────

@dataclass(frozen=True)
class ExpandedEvent:
    """One entry of the canonical list (RL-BRIEF §5.1's definition of an
    EVENT): a statement change, a gesture, or a pattern step. Every §5
    metric is computed on these, the gate matches each one against a wire
    byte delta, and the player dispatches each one individually — the
    missed-cue policy applies per EVENT, not per source cue.
    """
    seq: int                 # position in the canonical list
    src: int                 # the source cue's authored index
    t_s: float               # library seconds (the SOUND's instant)
    track: str               # lasers | movers | ceiling | triangle | ...
    dim: str                 # the lane / dimension this event moves
    value: object            # float, or a name for the token lanes
    unit: str = "both"       # both | L | R
    dur_s: float = 0.0       # how long it lasts (0 = until the next one)
    kind: str = "step"       # step | state | gesture | accent | dim | control
    source: str = "pattern"  # pattern | gesture | cue | state
    section: str = ""
    rank: int = 0
    bar: float = -1.0
    slot: int = -1           # sixteenth slot inside the bar (-1 = unbucketed)
    hz: float = 0.0          # gate lanes only
    env: tuple = ()          # level lanes: (attack, hold, release) frames
    label: str = ""
    control: bool = False    # a marker the renderer OBEYS but does not draw
                             #   on its own instant (canon offset, freeze) —
                             #   the one stated exemption from L11

    def as_json(self) -> dict:
        d = {"seq": self.seq, "src": self.src, "t_s": round(self.t_s, 6),
             "track": self.track, "dim": self.dim, "value": self.value,
             "unit": self.unit, "dur_s": round(self.dur_s, 6),
             "kind": self.kind, "source": self.source,
             "section": self.section, "rank": self.rank,
             "bar": round(self.bar, 4), "slot": self.slot,
             "label": self.label}
        if self.hz:
            d["hz"] = round(self.hz, 4)
        if self.env:
            d["env"] = list(self.env)
        if self.control:
            d["control"] = True
        return d

    @property
    def is_laser(self) -> bool:
        return self.track == "lasers"

    @property
    def counts(self) -> bool:
        """Is this row an EVENT for the density and periodicity laws?

        RL-BRIEF §5.1 defines it: "A continuous follow lane counts one event
        per extremum. A sweep counts as one event." A wipe-through is one
        gesture the room sees once — pricing its eight interpolation frames
        as eight events would make a single wipe look like a bar of
        sixteenths, blow the L4 cap and flatten the L7 gap histogram onto
        one value. So the sweep's FIRST frame carries the event and the
        rest are `sweep` rows: rendered, matched on the wire, and not
        counted twice.
        """
        return self.kind != "sweep" and not self.control

    @property
    def is_dark(self) -> bool:
        """A laser event that takes the beam OFF (L8 counts these)."""
        return (self.track == "lasers"
                and ((self.dim == "gate")
                     or (self.dim == "lit" and not float(self.value or 0.0))))


# ── The laser schedule the DMX thread reads (RL-BRIEF §4.4.1) ────────

@dataclass(frozen=True)
class LaserSchedule:
    """The expanded laser list, published on the ShowFrame so dmx.laser's
    `authored` cue can evaluate it by SONG POSITION in the 40 Hz DMX thread
    instead of waiting for Director tick dispatch.

    Why by position and not by dispatch: a step evaluated against
    `frame.song_pos_s + LASER_SCHEDULE_LEAD_S` lands at frame precision on
    the surface's own path, a seek or a late lock re-asserts the whole
    statement for free, and a missed tick cannot swallow a note. The
    Director still dispatches every step as a cue as well (that is the
    missed-cue policy, and it is what makes a bed step land), but the
    laser's own bytes come from here.

    THE CONSUMER CONTRACT (T1 implements against exactly this):
      sched.lead_s              seconds to add to song_pos_s before lookup
      sched.state_at(t)         the statement dict in force at t, per unit
      sched.active(t)           events whose [t_s, t_s+dur_s) covers t
      sched.window(t0, t1)      events with t0 <= t_s < t1, in order
      sched.index_at(t)         first index with t_s >= t (bisect cursor)
      sched.events              the whole tuple, sorted by t_s
    Everything is immutable and precomputed: no allocation per DMX frame
    beyond the returned lists.
    """
    song: str
    lead_s: float
    events: tuple = ()
    states: tuple = ()       # (t_s, unit, params) statement changes in order
    palettes: dict = field(default_factory=dict)   # name -> {c1, c2, ...},
                             #   so `color: "c1"` resolves inside the DMX
                             #   thread without reaching back for the show
    beat_s: float = 0.5      # the show's verified beat, for the one thing
                             #   that is still authored in BEATS after the
                             #   expansion: `canon_offset` ("1/8") inside a
                             #   statement. Everything else is absolute
                             #   seconds by the time it reaches here.
    bpm: float = 0.0
    allow_unverified: bool = False   # the bench-tag escape hatch, carried so
                             #   the renderer refuses the same bytes the
                             #   validator refused (never true on a gate run)
    version: int = 2

    def __post_init__(self) -> None:
        object.__setattr__(self, "_times", [e.t_s for e in self.events])
        object.__setattr__(self, "_state_times", [s[0] for s in self.states])

    def index_at(self, t: float) -> int:
        return bisect.bisect_left(getattr(self, "_times"), float(t))

    def window(self, t0: float, t1: float) -> list:
        times = getattr(self, "_times")
        lo = bisect.bisect_left(times, float(t0))
        hi = bisect.bisect_left(times, float(t1))
        return list(self.events[lo:hi])

    def active(self, t: float) -> list:
        """Every event still SOUNDING at t. Scanned back over the longest
        authored duration only, so this is O(the few events in flight)."""
        t = float(t)
        times = getattr(self, "_times")
        span = max([e.dur_s for e in self.events] or [0.0])
        lo = bisect.bisect_left(times, t - span - 1e-9)
        hi = bisect.bisect_right(times, t)
        out = []
        for e in self.events[lo:hi]:
            if e.t_s <= t < e.t_s + max(e.dur_s, 1e-9):
                out.append(e)
        return out

    def state_at(self, t: float) -> dict:
        """The composed statement in force at t, per unit: {"L": {...},
        "R": {...}}. Statements are cumulative — a state cue re-bases only
        the dimensions it names — so this walks from the top once and is
        meant to be called on a seek, not every frame."""
        t = float(t)
        out = {"L": {}, "R": {}}
        for t0, unit, params in self.states:
            if t0 > t:
                break
            for u in (("L", "R") if unit in ("both", "alt") else (unit,)):
                if u in out:
                    out[u].update(params)
        return out

    def __len__(self) -> int:
        return len(self.events)


# ── The gesture registry (RL-BRIEF §4.3, the 15 macros) ──────────────
#
# Every gesture is a PATTERN EXPANSION declared as data, so an author can
# add one without engine code and the validator can dry-render it. The
# shipped table below is written out to docs/shows/_gestures.json at first
# use; if that file exists it WINS, which is how a choreographer adds the
# 16th macro.
#
# Ops: set (one value), ramp (N events from -> to), ramp_return (out and
# back), ladder (N discrete steps), burst (gate at hz for ms), dark (gate
# off for N frames), pulse (level stab with an [attack, hold, release]
# envelope), mark (a control marker the renderer obeys — canon, freeze).
#
# Values may be a number, "$param" (the gesture's own parameter),
# "$state.<dim>" (the statement in force), or "+0.4"/"-0.4" (relative to
# the statement). Nothing else — the point of a registry is that it cannot
# grow a scripting language.
_DEFAULT_GESTURES = {
    "wipe_through": {
        "doc": "G1 — L and R travel toward and THROUGH each other, crossing "
               "at centre inside the beat. The bar-4/8 turnaround. ONE "
               "`both` ramp from the statement's x by +span: under MIRROR "
               "the engine gives L -> house right and R -> house left; "
               "under CANON R crosses an 8th late. (revise_ot_v22 P0-1: a "
               "per-unit x op is room space only under UNISON — `split`.)",
        "reads": ["beats", "span"],
        "defaults": {"beats": 1.0, "span": 0.4},
        "ops": [
            {"dim": "x", "op": "ramp", "unit": "both", "at": 0.0,
             "beats": "$beats", "from": "$state.x", "to": "+$span",
             "steps": 8},
        ]},
    "split": {
        "doc": "G1b — UNISON ONLY: the one picture divides, L slides +span "
               "and R slides -span from the statement's x (room space). "
               "Under any other symmetry the loader refuses the cue.",
        "reads": ["beats", "span"],
        "defaults": {"beats": 1.0, "span": 0.4},
        "ops": [
            {"dim": "x", "op": "ramp", "unit": "L", "at": 0.0,
             "beats": "$beats", "from": "$state.x", "to": "+$span",
             "steps": 8},
            {"dim": "x", "op": "ramp", "unit": "R", "at": 0.0,
             "beats": "$beats", "from": "$state.x", "to": "-$span",
             "steps": 8},
        ]},
    "flyover": {
        "doc": "G2 — the sheet dives over the room and returns. Y is not "
               "mirrored, so this is unison by construction.",
        "reads": ["beats", "to"],
        "defaults": {"beats": 2.0, "to": 0.35},
        "ops": [
            {"dim": "y", "op": "ramp_return", "unit": "both", "at": 0.0,
             "beats": "$beats", "from": "$state.y", "to": "$to", "steps": 8},
        ]},
    "stairs": {
        "doc": "G3 — eight X steps across at most a bar. The honest "
               "substitute for a per-beam chase, which this fixture cannot do.",
        "reads": ["beats", "steps", "from", "to"],
        "defaults": {"beats": 4.0, "steps": 8, "from": 0.2, "to": 0.8},
        "ops": [
            {"dim": "x", "op": "ladder", "unit": "both", "at": 0.0,
             "beats": "$beats", "from": "$from", "to": "$to",
             "steps": "$steps"},
        ]},
    "strobe_burst": {
        "doc": "G4 — T3 at 6-8 Hz over the held shape. Snare rolls, build "
               "bar -1, drop bar 1 beat 3, fill bars. Grant-metered.",
        "reads": ["hz", "ms"],
        "defaults": {"hz": 6.0, "ms": 250.0},
        "ops": [{"dim": "gate", "op": "burst", "at": 0.0, "hz": "$hz",
                 "ms": "$ms"}]},
    "black_stab": {
        "doc": "G5 — the beam out for 2-3 frames. The 'and of 4', the last "
               "8th before a re-entry, any authored rest. Free, and counted.",
        "reads": ["frames"],
        "defaults": {"frames": 3},
        "ops": [{"dim": "gate", "op": "dark", "at": 0.0, "frames": "$frames"}]},
    "color_snap": {
        "doc": "G6 — the whole pair changes hue on an instant. Downbeats, "
               "section boundaries, impact + 100 ms.",
        "reads": ["color"],
        "defaults": {"color": "c1"},
        "ops": [{"dim": "color", "op": "set", "unit": "both", "at": 0.0,
                 "value": "$color"}]},
    "white_hit": {
        "doc": "G7 — impact only, once per drop. White at size 1.0 for four "
               "frames: the slam is an accent, not a colour.",
        "reads": ["frames", "crossed", "size"],
        "defaults": {"frames": 4, "crossed": True, "size": 1.0},
        "impact": True,
        "ops": [
            {"dim": "lit", "op": "set", "unit": "both", "at": 0.0,
             "value": 1.0, "frames": "$frames"},
            {"dim": "color", "op": "set", "unit": "both", "at": 0.0,
             "value": "white", "frames": "$frames"},
            {"dim": "size", "op": "set", "unit": "both", "at": 0.0,
             "value": "$size", "frames": "$frames"},
            # ONE both-op: the scene's `crossed` symmetry derives L 0.75 /
            # R 0.25 (revise_ot_v22 P0-1: no per-unit x op outside unison)
            {"dim": "x", "op": "set", "unit": "both", "at": 0.0,
             "value": 0.75, "frames": "$frames", "when": "$crossed"},
        ]},
    "cross": {
        "doc": "G8a — the pair jumps to crossed (L 0.75 / R 0.25 in room "
               "space). The biggest word two heads have; it reads as VOLUME. "
               "Fans stay flat, so the extent rule is not in play.",
        "reads": ["frames"],
        "defaults": {"frames": 4},
        "impact": True,
        "ops": [
            # `frames` is DECLARED in `reads`, so both ops must carry it —
            # without the key the expansion fell back to the 2-frame
            # minimum event and the parameter changed nothing, which is the
            # exact failure `reads` exists to prevent, one level down
            # (engine_integration.json open issue 8).
            {"dim": "x", "op": "set", "unit": "both", "at": 0.0,
             "value": 0.75, "frames": "$frames"},
        ]},
    "uncross": {
        "doc": "G8b — out of the cross over one beat: ONE `both` ramp "
               "0.75 -> 0.75 - span. The author emits `symmetry: mirror, "
               "x: 0.75` AT the gesture instant (byte-identical to the held "
               "X) and `x: 0.75 - span` at its end: under `crossed` the "
               "engine folds a both-x to max(x, 1-x) and the ramp bounces; "
               "under MIRROR it is the brief's L 0.75 -> 0.35 / R 0.25 -> "
               "0.65. Keep span / beats <= the measured 0.6.",
        "reads": ["beats", "span"],
        "defaults": {"beats": 1.0, "span": 0.4},
        "ops": [
            {"dim": "x", "op": "ramp", "unit": "both", "at": 0.0,
             "beats": "$beats", "from": 0.75, "to": "-$span", "steps": 8},
        ]},
    "write_on": {
        "doc": "G9 — the pattern draws itself in over two beats (CH16 manual "
               "band). Arrivals, chorus entries, every second statement.",
        "reads": ["beats", "to"],
        "defaults": {"beats": 2.0, "to": 63},
        "ops": [
            {"dim": "draw", "op": "ramp", "unit": "both", "at": 0.0,
             "beats": "$beats", "from": 2, "to": "$to", "steps": 8},
        ]},
    "angle_sweep": {
        "doc": "G10 — the only phase-lockable rotation: a fan that ARRIVES "
               "vertical on the downbeat. Size must be authored for the worst "
               "deviation in the move or the fan pumps.",
        "reads": ["bars", "to"],
        "defaults": {"bars": 1.0, "to": 0.5},
        "ops": [
            {"dim": "angle", "op": "ramp", "unit": "both", "at": 0.0,
             "bars": "$bars", "from": "$state.angle", "to": "$to",
             "steps": 8},
        ]},
    "solo": {
        "doc": "G11 — one unit dark. An accent, or the stereo pan of a synth. "
               "Per-unit darkness is a gate event: arm and dim are single "
               "scalars on this rig and are never split.",
        "reads": ["unit", "beats"],
        "defaults": {"unit": "L", "beats": 1.0},
        "ops": [{"dim": "gate", "op": "dark_other", "at": 0.0,
                 "beats": "$beats", "unit": "$unit"}]},
    "canon": {
        "doc": "G12 — R answers L one 8th (or one beat) later, for N bars. "
               "The two-head signature. A marker: the renderer delays the "
               "right unit's excursions, it draws nothing of its own.",
        "reads": ["offset", "bars"],
        "defaults": {"offset": "1/8", "bars": 4.0},
        "ops": [{"dim": "canon", "op": "mark", "at": 0.0, "value": "$offset",
                 "bars": "$bars"}]},
    "freeze": {
        "doc": "The speech break inside a drop: hold the shape, no tick, no "
               "gestures, for N beats. The diagnosis's `laser_dark` at 200.48 "
               "that rendered nothing becomes a real freeze.",
        "reads": ["beats"],
        "defaults": {"beats": 4.0},
        "ops": [{"dim": "freeze", "op": "mark", "at": 0.0, "value": "$beats",
                 "beats": "$beats"}]},
    "rehit": {
        "doc": "The internal re-entry (bar 9 / 17 of a long drop): COLOURED, "
               "not white, and smaller than the impact — the second hit must "
               "not out-shout the first.",
        "reads": ["size", "color", "frames"],
        "defaults": {"size": 0.7, "color": "c1", "frames": 4},
        "impact": True,
        "ops": [
            {"dim": "lit", "op": "set", "unit": "both", "at": 0.0,
             "value": 1.0, "frames": "$frames"},
            {"dim": "color", "op": "set", "unit": "both", "at": 0.0,
             "value": "$color", "frames": "$frames"},
            {"dim": "size", "op": "pulse", "unit": "both", "at": 0.0,
             "value": "$size", "env": [0, 2, 6]},
        ]},
}

_GESTURE_CACHE: dict = {}


def gesture_registry(directory=None) -> dict:
    """The macro table: docs/shows/_gestures.json when it exists, else the
    shipped one. Cached per directory — a show file loading 900 steps must
    not re-read it 900 times."""
    d = Path(directory) if directory else shows_dir()
    key = str(d)
    if key in _GESTURE_CACHE:
        return _GESTURE_CACHE[key]
    table = dict(_DEFAULT_GESTURES)
    p = d / "_gestures.json"
    try:
        with open(p, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        got = raw.get("gestures") if isinstance(raw, dict) else None
        if isinstance(got, dict) and got:
            table = dict(got)
            log.info("timecode: %d gesture macros from %s", len(table), p)
    except FileNotFoundError:
        pass
    except (OSError, json.JSONDecodeError, AttributeError) as e:  # noqa: BLE001
        log.warning("timecode: %s unreadable (%s) — using the shipped "
                    "gesture table", p, e)
    _GESTURE_CACHE[key] = table
    return table


def _check_gesture(params: dict, where: str, path: str) -> None:
    kind = str(params.get("kind", ""))
    table = gesture_registry()
    spec = table.get(kind)
    if spec is None:
        raise TimecodeError("%s: %s gesture %r is not in the registry "
                            "(known: %s). RL-diagnosis root cause 3: 15 of 18 "
                            "authored laser gestures had no renderer, and the "
                            "old validator only checked the name was in a "
                            "dictionary." % (path, where, kind,
                                             ", ".join(sorted(table))))
    reads = set(spec.get("reads") or ())
    for k in params:
        if k in ("kind", "unit"):
            continue
        if k not in reads:
            raise TimecodeError("%s: %s gesture %r does not read %r (it reads: "
                                "%s) — a parameter the macro ignores is a "
                                "note that never lands"
                                % (path, where, kind, k,
                                   ", ".join(sorted(reads)) or "nothing"))


def _check_pattern(track: str, params: dict, where: str, path: str) -> None:
    lanes = params.get("lanes")
    if not isinstance(lanes, dict) or not lanes:
        raise TimecodeError("%s: %s pattern needs a non-empty `lanes` object"
                            % (path, where))
    known = LANE_KINDS.get(track, ())
    for name, lane in lanes.items():
        if name not in known:
            raise TimecodeError("%s: %s lane %r is not a %s dimension "
                                "(known: %s)" % (path, where, name, track,
                                                 ", ".join(known)))
        if not isinstance(lane, dict):
            raise TimecodeError("%s: %s lane %r must be an object"
                                % (path, where, name))
        if name == "size_follow":
            f = lane.get("follow")
            if not isinstance(f, dict) or not f.get("lane"):
                raise TimecodeError("%s: %s size_follow needs `follow: {lane, "
                                    "amp}` naming a transcribed LFO lane"
                                    % (path, where))
        elif "steps" not in lane:
            raise TimecodeError("%s: %s lane %r needs `steps`"
                                % (path, where, name))
        for tok in (lane.get("tokens") or {}).values():
            if name == "pattern" and not laser_pattern_bytes(str(tok))[3]:
                raise TimecodeError("%s: %s pattern token %r is not a bench-"
                                    "table name" % (path, where, tok))
            if name == "color" and str(tok) not in PALETTE_COLORS \
                    and laser_color_byte(str(tok))[0] < 0:
                raise TimecodeError("%s: %s colour token %r is not a CH2 "
                                    "colour" % (path, where, tok))
        u = str(lane.get("unit", "both"))
        if u not in UNITS:
            raise TimecodeError("%s: %s lane %r unit %r must be one of %s"
                                % (path, where, name, u, ", ".join(UNITS)))
    grid = params.get("grid")
    if grid is not None and not isinstance(grid, (int, dict)):
        raise TimecodeError("%s: %s grid must be an integer (steps per bar) "
                            "or {\"onsets\": \"<lane>\"}" % (path, where))
    if isinstance(grid, dict):
        lane = str(grid.get("onsets", ""))
        if lane not in tuple(getattr(cfg, "TIMECODE_LANES", ())):
            raise TimecodeError("%s: %s grid.onsets %r is not a transcribed "
                                "lane (known: %s)"
                                % (path, where, lane,
                                   ", ".join(getattr(cfg, "TIMECODE_LANES",
                                                     ()))))
    vary = params.get("vary")
    if vary is not None and not isinstance(vary, dict):
        raise TimecodeError("%s: %s vary must be an object" % (path, where))
    if isinstance(vary, dict):
        cyc = vary.get("cycle")
        if cyc is not None and (not isinstance(cyc, list)
                                or not all(isinstance(x, str) for x in cyc)):
            raise TimecodeError("%s: %s vary.cycle must be a list of variant "
                                "names" % (path, where))
        for nm in (cyc or []):
            if nm != "A" and not isinstance(vary.get(nm), dict):
                raise TimecodeError("%s: %s vary.cycle names %r but there is "
                                    "no %r variant beside it"
                                    % (path, where, nm, nm))


# ══════════════════════════════════════════════════════════════════════
# 2c. THE EXPANDER — patterns and gestures become per-step events
# ══════════════════════════════════════════════════════════════════════

# Expanded cues take their own index space so a source cue's id never moves
# when a pattern beside it gains a step, and so a human reading a log can
# tell a hand-written cue from a machine-expanded one at a glance.
EXPANDED_CUE_BASE = 100000

_DEFAULT_ENV = (0, 2, 6)          # T1's aperture stab: [attack, hold, release]
_DEFAULT_CHOP_MS = 75.0           # T3's 2-3 frame gate chop
_DEFAULT_BURST_MS = 250.0         # G4's 0.25 s burst
_DEFAULT_BURST_HZ = 6.0


def frame_s() -> float:
    return max(1e-4, float(getattr(cfg, "TIMECODE_FRAME_S", 0.025)))


def min_event_s() -> float:
    """RL-BRIEF L13: the minimum authorable event is 2 frames / 50 ms.
    Anything shorter is not a note, it is a glitch with an author."""
    return frame_s() * max(1, int(getattr(cfg, "TIMECODE_MIN_EVENT_FRAMES", 2)))


def _rate_beats(rate) -> float:
    """A transcribed LFO rate ('1/8', '1/16T', 0.5) -> cycle length in beats."""
    if isinstance(rate, (int, float)) and not isinstance(rate, bool):
        return max(1e-3, float(rate))
    s = str(rate or "1/8").strip().lower()
    trip = s.endswith("t")
    if trip:
        s = s[:-1]
    try:
        num, den = s.split("/")
        beats = 4.0 * float(num) / float(den)
    except (ValueError, ZeroDivisionError):
        beats = 0.5
    if trip:
        beats *= 2.0 / 3.0
    return max(1e-3, beats)


def _resolve(v, params: dict, state: dict, base=None):
    """One gesture-op value. Numbers pass through; "$param" reads the
    gesture's own parameter; "$state.<dim>" reads the statement in force;
    "+0.4" / "-$span" are relative to the statement. Deliberately not a
    scripting language — a registry that can compute is a registry nobody
    can audit."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    if isinstance(v, bool):
        return v
    s = str(v)
    if not s:
        return s
    sign = 0.0
    if s[0] in "+-" and len(s) > 1 and (s[1] == "$" or s[1].isdigit()
                                        or s[1] == "."):
        sign = 1.0 if s[0] == "+" else -1.0
        s = s[1:]
    if s.startswith("$state."):
        got = state.get(s[7:], base)
        out = float(got) if isinstance(got, (int, float)) else (base or 0.0)
    elif s.startswith("$"):
        got = params.get(s[1:])
        if isinstance(got, str) or isinstance(got, bool) or got is None:
            return got if got is not None else base
        out = float(got)
    else:
        try:
            out = float(s)
        except ValueError:
            return s
    if sign:
        anchor = base if isinstance(base, (int, float)) else 0.0
        return float(anchor) + sign * out
    return out


class _Builder:
    """Accumulates one expansion's events. Holds the mutable rows so a
    `-` (sustain) can extend the previous event of its own lane, then
    freezes everything into ExpandedEvent."""

    def __init__(self, show, cue, source: str) -> None:
        self.show = show
        self.cue = cue
        self.source = source
        self.rows: list = []
        self._last: dict = {}      # (track, dim, unit) -> row index

    def add(self, t_s: float, track: str, dim: str, value, *, unit="both",
            dur_s=0.0, kind="step", hz=0.0, env=(), label="",
            control=False) -> dict:
        row = {"t_s": float(t_s), "track": track, "dim": dim, "value": value,
               "unit": str(unit), "dur_s": float(dur_s), "kind": kind,
               "hz": float(hz), "env": tuple(env), "label": label,
               "control": bool(control)}
        self.rows.append(row)
        self._last[(track, dim, str(unit))] = len(self.rows) - 1
        return row

    def sustain(self, track: str, dim: str, unit: str, extra_s: float) -> None:
        j = self._last.get((track, dim, str(unit)))
        if j is not None:
            self.rows[j]["dur_s"] += float(extra_s)

    def freeze(self, seq0: int) -> list:
        show, cue = self.show, self.cue
        out = []
        self.rows.sort(key=lambda r: (r["t_s"], r["track"], r["dim"]))
        for k, r in enumerate(self.rows):
            bar, _b16 = show.grid_at(r["t_s"])
            sec = cue.section or ""
            rank = cue.rank
            if not sec:
                s = show.section_at(r["t_s"])
                if s is not None:
                    sec, rank = s.name, (rank or s.rank)
            out.append(ExpandedEvent(
                seq=seq0 + k, src=cue.i, t_s=r["t_s"], track=r["track"],
                dim=r["dim"], value=r["value"], unit=r["unit"],
                dur_s=r["dur_s"], kind=r["kind"], source=self.source,
                section=sec, rank=rank, bar=float(bar),
                slot=show.slot_of(r["t_s"]), hz=r["hz"], env=r["env"],
                label=r["label"] or cue.label, control=r["control"]))
        return out


def _lane_units(lane: dict, bar_idx: int, swap_every: int, hit_n: int) -> str:
    u = str(lane.get("unit", "both"))
    if u == "alt":
        return "L" if hit_n % 2 == 0 else "R"
    if swap_every > 0 and u in ("L", "R") \
            and (int(bar_idx // swap_every) % 2) == 1:
        return "R" if u == "L" else "L"
    return u


def _merge_lanes(base: dict, over) -> dict:
    """A `vary` variant overrides lanes field by field, so a variant that
    only changes the gate's step string keeps every other lane verbatim."""
    out = {k: dict(v) for k, v in base.items()}
    for name, lane in ((over or {}).get("lanes") or {}).items():
        if name in out and isinstance(lane, dict):
            out[name].update(lane)
        elif isinstance(lane, dict):
            out[name] = dict(lane)
    return out


def expand_pattern(show, cue, state: dict, seq0: int) -> list:
    """One `*.pattern` cue -> its per-step events (RL-BRIEF §4.3)."""
    p = cue.params
    path, where = show.path, "cue %d %r" % (cue.i, cue.label)
    track = cue.track
    len_bars = float(p.get("len_bars", 1.0))
    repeat = int(p.get("repeat", 1))
    grid_raw = p.get("grid", show.steps_per_bar)
    vary = p.get("vary") or {}
    cycle = list(vary.get("cycle") or [])
    swap_every = int(vary.get("swap_units_every_bars", 0) or 0)
    cycle_beats = int(vary.get("cycle_beats", 0) or 0)
    cycle_lane = str(vary.get("cycle_lane", "") or "")
    bar_s = show.bar_s
    bpb = int(show.beats_per_bar)
    b = _Builder(show, cue, "pattern")
    onset_mode = isinstance(grid_raw, dict)
    grid = show.steps_per_bar if onset_mode else int(grid_raw)
    if not onset_mode and grid <= 0:
        raise TimecodeError("%s: %s grid must be positive" % (path, where))
    steps_per_beat = max(1, int(round(grid / float(bpb))))

    for rep in range(repeat):
        variant = cycle[rep % len(cycle)] if cycle else "A"
        lanes = (dict((k, dict(v)) for k, v in
                      (p.get("lanes") or {}).items()) if variant == "A"
                 else _merge_lanes(p.get("lanes") or {}, vary.get(variant)))
        rep_t0 = cue.t_s + rep * len_bars * bar_s
        for lane_name, lane in lanes.items():
            if lane_name == "size_follow":
                _expand_follow(show, b, cue, lane, rep_t0,
                               rep_t0 + len_bars * bar_s, state)
                continue
            where_l = "%s lane %r" % (where, lane_name)
            if onset_mode:
                _expand_onset_lane(show, b, cue, lane_name, lane, grid_raw,
                                   rep_t0, rep_t0 + len_bars * bar_s,
                                   state, where_l, path)
                continue
            body = parse_steps(lane.get("steps"), grid, len_bars, where_l, path)
            if cycle_beats > 0 and (not cycle_lane or cycle_lane == lane_name):
                sh = ((rep * len_bars * bpb) % cycle_beats) * steps_per_beat
                sh = int(round(sh)) % max(1, len(body))
                body = body[sh:] + body[:sh]
            step_s = bar_s / float(grid)
            _emit_lane(show, b, cue, lane_name, lane, body, rep_t0, step_s,
                       state, swap_every, where_l, path, grid)
    return b.freeze(seq0)


def _lane_base(show, lane: dict, lane_name: str, state: dict) -> float:
    if "base" in lane:
        return float(lane["base"])
    if lane_name == "dim":
        return float(show.bed_level)
    got = state.get(lane_name)
    if isinstance(got, (int, float)) and not isinstance(got, bool):
        return float(got)
    return {"size": 0.5, "x": 0.5, "y": 0.6, "angle": 0.0,
            "draw": 0.0, "yflip": 0.0, "lit": 1.0}.get(lane_name, 0.0)


def _emit_lane(show, b, cue, lane_name, lane, body, t0, step_s, state,
               swap_every, where, path, grid: int = 16) -> None:
    base = _lane_base(show, lane, lane_name, state)
    prev = base
    hits = 0
    env = tuple(lane.get("env", _DEFAULT_ENV))
    for i, ch in enumerate(body):
        t = t0 + i * step_s
        bar_idx = int(i // max(1, int(grid)))
        unit = _lane_units(lane, bar_idx, swap_every, hits)
        val, is_ev = _step_value(ch, lane_name, lane, prev, base, where, path)
        if val is None:
            continue
        if not is_ev:                       # '-' sustains the previous event
            b.sustain(cue.track, lane_name, unit, step_s)
            continue
        prev = val
        hits += 1
        _add_lane_event(show, b, cue, lane_name, lane, val, t, step_s, unit,
                        env)


def _add_lane_event(show, b, cue, lane_name, lane, val, t, step_s, unit,
                    env) -> None:
    track = cue.track
    if lane_name in _GATE_LANES:
        ms = float(lane.get("ms", _DEFAULT_CHOP_MS if val == "chop"
                            else _DEFAULT_BURST_MS))
        hz = float(lane.get("hz", _DEFAULT_BURST_HZ)) if val == "burst" else 0.0
        b.add(t, track, "gate", ("burst" if val == "burst" else "chop"),
              unit=unit, dur_s=max(min_event_s(), ms / 1000.0),
              kind="step", hz=hz)
        return
    if lane_name in _LEVEL_LANES:
        dur = max(min_event_s(), sum(float(x) for x in env) * frame_s())
        b.add(t, track, lane_name, float(val), unit=unit, dur_s=dur,
              kind="step", env=env)
        return
    # position / token / bool lanes hold until the next step of their lane
    b.add(t, track, lane_name, val, unit=unit,
          dur_s=max(min_event_s(), step_s), kind="step")


def _expand_onset_lane(show, b, cue, lane_name, lane, grid_raw, t0, t1,
                       state, where, path) -> None:
    """`grid: {"onsets": "wub"}` — the lane's steps are applied to successive
    TRANSCRIBED onsets in the window instead of to grid slots. This is what
    makes "every note choreographed" literal: the step string says which of
    the bass's own notes get a response and how big, and the response lands
    on the SOUND (RL-BRIEF L11)."""
    name = str(grid_raw.get("onsets", ""))
    onsets = [float(x) for x in (show.lanes.get(name) or [])
              if isinstance(x, (int, float))]
    onsets = [t for t in onsets if t0 - 1e-6 <= t < t1 - 1e-6]
    raw = lane.get("steps")
    if isinstance(raw, (list, tuple)):
        raw = "|".join(str(s) for s in raw)
    body = "".join(ch for ch in str(raw or "") if ch not in "| \t\n")
    if not body:
        raise TimecodeError("%s: %s onset lane needs `steps`" % (path, where))
    base = _lane_base(show, lane, lane_name, state)
    env = tuple(lane.get("env", _DEFAULT_ENV))
    prev, hits = base, 0
    for k, t in enumerate(onsets):
        ch = body[k % len(body)]
        val, is_ev = _step_value(ch, lane_name, lane, prev, base, where, path)
        if val is None or not is_ev:
            continue
        prev = val
        unit = _lane_units(lane, 0, 0, hits)
        hits += 1
        nxt = onsets[k + 1] if k + 1 < len(onsets) else t1
        _add_lane_event(show, b, cue, lane_name, lane, val, t,
                        max(min_event_s(), nxt - t), unit, env)


def _expand_follow(show, b, cue, lane, t0, t1, state) -> None:
    """T2 wub-follow: the aperture tracks the transcribed bass LFO, and
    SWITCHES RATE when the bass does (L7e — a constant 1/8 pulse under a
    1/16-triplet bass is the 'generator in transcription's clothes' tell).
    One event per extremum, which is §5.1's definition for a follow lane."""
    f = lane.get("follow") or {}
    amp = float(f.get("amp", 0.25))
    base = _lane_base(show, lane, "size", state)
    segs = show.lanes.get(str(f.get("lane", "wub_lfo"))) or []
    beat = show.beat_s
    for seg in segs:
        if not isinstance(seg, dict):
            continue
        s0 = max(float(seg.get("t0", 0.0)), t0)
        s1 = min(float(seg.get("t1", 0.0)), t1)
        if s1 <= s0:
            continue
        half = 0.5 * _rate_beats(seg.get("rate")) * beat
        if half <= 0.0:
            continue
        # phase-locked to the authored grid, not to the segment's own start
        k0 = math.ceil((s0 - show.downbeat0_s) / half - 1e-9)
        t = show.downbeat0_s + k0 * half
        n = 0
        while t < s1 - 1e-9:
            val = base + (amp if (k0 + n) % 2 == 0 else -amp)
            b.add(t, cue.track, "size", max(0.0, min(1.0, val)),
                  unit=str(lane.get("unit", "both")),
                  dur_s=max(min_event_s(), half), kind="step",
                  label="%s · wub %s" % (cue.label, seg.get("rate", "")))
            n += 1
            t = show.downbeat0_s + (k0 + n) * half


def expand_gesture(show, cue, state: dict, seq0: int) -> list:
    """One `lasers.gesture` cue -> its per-step events, from the registry.

    Every macro is a pattern expansion declared as DATA (docs/shows/
    _gestures.json), so an author adds the sixteenth macro without engine
    code and the validator can dry-render all of them. That is the direct
    answer to the diagnosis's root cause 3: `beam_whip`, `triple_pop`,
    `scissor_arm`, `sheet_drop` and `laser_dark` were names in a dictionary
    that no surface rendered, and the old validator only checked the
    dictionary.
    """
    p = dict(cue.params)
    kind = str(p.pop("kind", ""))
    spec = gesture_registry().get(kind) or {}
    params = dict(spec.get("defaults") or {})
    params.update(p)
    b = _Builder(show, cue, "gesture")
    beat = show.beat_s
    st_l = state.get("L", {}) if "L" in state else state
    st_r = state.get("R", {}) if "R" in state else state
    for op in (spec.get("ops") or []):
        when = op.get("when")
        if when is not None and not _resolve(when, params, {}, None):
            continue
        dim = str(op.get("dim"))
        unit = str(_resolve(op.get("unit", "both"), params, {}, "both")
                   or "both")
        st = st_r if unit == "R" else st_l
        if unit in ("L", "R") and dim in ("x", "angle"):
            # revise_ot_v22 P0-1 (c): the renderer passes an excursion's x /
            # angle through the statement's symmetry (mirror -> 1-x, crossed
            # -> max/min; only a unit-addressed STATE opts a dimension out),
            # so a per-unit op is room space ONLY under unison. The v2.2
            # wipe-throughs rendered as a unison pan with R pinned at CH13
            # 127 for exactly this reason.
            sym = str(st.get("symmetry", "mirror") or "mirror")
            if sym != "unison":
                raise TimecodeError(
                    "%s: cue %d %r gesture %r has a per-unit %s op on %s "
                    "under symmetry %r — the renderer re-maps it by the "
                    "pair rule; a unit-addressed x/angle op is room space "
                    "only under `unison` (use a `both` op and let the "
                    "symmetry derive the pair)"
                    % (show.path, cue.i, cue.label, kind, dim, unit, sym))
        at = float(_resolve(op.get("at", 0.0), params, st, 0.0) or 0.0)
        t0 = cue.t_s + at * beat
        span_beats = float(_resolve(op.get("beats", 0.0), params, st, 0.0)
                           or 0.0)
        if "bars" in op:
            span_beats = float(_resolve(op.get("bars"), params, st, 0.0)
                               or 0.0) * show.beats_per_bar
        frames = float(_resolve(op.get("frames", 0), params, st, 0) or 0)
        kindop = str(op.get("op", "set"))
        label = "%s · %s" % (cue.label, kind)
        if kindop == "burst":
            hz = float(_resolve(op.get("hz", _DEFAULT_BURST_HZ), params, st,
                                _DEFAULT_BURST_HZ))
            ms = float(_resolve(op.get("ms", _DEFAULT_BURST_MS), params, st,
                                _DEFAULT_BURST_MS))
            b.add(t0, cue.track, "gate", "burst", unit=unit,
                  dur_s=max(min_event_s(), ms / 1000.0), kind="gesture",
                  hz=hz, label=label)
        elif kindop == "dark":
            b.add(t0, cue.track, "gate", "chop", unit=unit,
                  dur_s=max(min_event_s(), frames * frame_s()),
                  kind="gesture", label=label)
        elif kindop == "dark_other":
            other = "R" if unit == "L" else "L"
            b.add(t0, cue.track, "gate", "chop", unit=other,
                  dur_s=max(min_event_s(), span_beats * beat),
                  kind="gesture", label=label)
        elif kindop == "mark":
            b.add(t0, cue.track, dim,
                  _resolve(op.get("value"), params, st, 0.0), unit=unit,
                  dur_s=max(0.0, span_beats * beat), kind="gesture",
                  label=label, control=True)
        elif kindop in ("ramp", "ramp_return", "ladder"):
            n = int(_resolve(op.get("steps", 8), params, st, 8) or 8)
            n = max(2, n)
            v0 = float(_resolve(op.get("from", 0.0), params, st, 0.0) or 0.0)
            v1 = float(_resolve(op.get("to", 1.0), params, st, v0) or 0.0)
            total = max(min_event_s(), span_beats * beat)
            step = total / float(n)
            for i in range(n):
                if kindop == "ramp_return":
                    fpos = (i / (n - 1.0)) * 2.0
                    f = fpos if fpos <= 1.0 else 2.0 - fpos
                else:
                    f = i / (n - 1.0)
                b.add(t0 + i * step, cue.track, dim, v0 + (v1 - v0) * f,
                      unit=unit, dur_s=max(min_event_s(), step),
                      # §5.1: the sweep is ONE event; its interpolation
                      # frames still render and still have to hit the wire
                      kind=("gesture" if i == 0 else "sweep"), label=label)
        elif kindop == "pulse":
            env = tuple(op.get("env", _DEFAULT_ENV))
            b.add(t0, cue.track, dim,
                  _resolve(op.get("value", 1.0), params, st, 1.0), unit=unit,
                  dur_s=max(min_event_s(), sum(float(x) for x in env)
                            * frame_s()),
                  kind="gesture", env=env, label=label)
        else:                                            # "set"
            dur = (frames * frame_s() if frames else
                   (span_beats * beat if span_beats else min_event_s()))
            b.add(t0, cue.track, dim,
                  _resolve(op.get("value", 1.0), params, st, None), unit=unit,
                  dur_s=max(min_event_s(), dur), kind="gesture", label=label)
    return b.freeze(seq0)


def _state_events(show, cue, seq0: int) -> list:
    """A `lasers.state` cue is ONE event of the canonical list — a statement
    change (§5.1). It is what L6's hold lengths and L3's dark ratios are
    measured on, and what the schedule re-asserts after a seek."""
    b = _Builder(show, cue, "state")
    unit = str(cue.params.get("unit", "both"))
    b.add(cue.t_s, "lasers", "state", dict(cue.params), unit=unit,
          dur_s=0.0, kind="state", label=cue.label)
    return b.freeze(seq0)


def _plain_events(show, cue, seq0: int) -> list:
    """Everything else that changes the room and must be COUNTED: bed dims,
    accents (one event per addressed surface — the per-surface lanes are
    what let two accents in one bar coexist), moments, and the legacy
    one-shots a v1.x file still carries."""
    b = _Builder(show, cue, "cue")
    p = cue.params
    if cue.action == "dim":
        b.add(cue.t_s, cue.track, "dim", float(p.get("level", 1.0)),
              dur_s=0.0, kind="dim", label=cue.label)
    elif cue.track == "accent" and cue.action == "hit":
        dur = float(p.get("dur_ms", 0.0) or 0.0) / 1000.0
        for s in (p.get("surfaces") or ACCENT_SURFACES):
            b.add(cue.t_s, s, "flash", str(p.get("moment", "") or "hit"),
                  dur_s=dur, kind="accent", label=cue.label)
    elif cue.track in ("moment", "triangle") and cue.action in ("fire",
                                                                "moment"):
        surfs = (("triangle",) if cue.track == "triangle" else ACCENT_SURFACES)
        for s in surfs:
            b.add(cue.t_s, s, "flash", str(p.get("name", "")), dur_s=0.0,
                  kind="accent", label=cue.label)
    elif cue.track in ("movers", "ceiling", "lasers") and cue.action in (
            "program", "pose", "cue"):
        b.add(cue.t_s, cue.track, cue.action, str(p.get("name", "")),
              dur_s=0.0, kind="state", label=cue.label)
    elif cue.track == "ceremony" and cue.action == "drop":
        b.add(cue.t_s, "room", "ceremony", "drop", dur_s=0.0, kind="state",
              label=cue.label)
    return b.freeze(seq0)


def _event_cue(show, ev, i: int, impact: bool) -> "Cue":
    """One expanded event as a dispatchable cue. RL-BRIEF: 'every expanded
    event must be individually dispatchable (missed-cue policy applies per
    event)' — so a jump past a step drops that step and nothing else, and a
    seek re-asserts the statement without replaying the ticks."""
    params = {"dim": ev.dim, "value": ev.value, "unit": ev.unit}
    if ev.dur_s > 0.0:
        params["dur_ms"] = round(ev.dur_s * 1000.0, 3)
    if ev.hz:
        params["hz"] = ev.hz
    if ev.env:
        params["env"] = list(ev.env)
    params["of"] = ev.src
    bar, beat16 = show.grid_at(ev.t_s)
    return Cue(i=i, t_s=ev.t_s, label=ev.label, track=ev.track, action="step",
               params=params, dur=ev.dur_s, at={"t_s": ev.t_s},
               off_grid=True, bar=float(bar), beat16=float(beat16),
               section=ev.section, rank=ev.rank, impact=impact,
               expanded=True)


def expand_show(show) -> tuple:
    """(expanded events, dispatchable cues) for one loaded show.

    Deterministic and total: the same file always expands to the same list,
    and the list is written to <song>.timecode.expanded.json so the
    validator, the gate and a human all read exactly what will fire.
    """
    events: list = []
    cues: list = []
    state = {"L": {}, "R": {}}
    cap = int(getattr(cfg, "TIMECODE_EXPAND_MAX", 20000))
    gestures = gesture_registry()
    for c in show.cues:
        new: list = []
        container = False
        if c.action == "pattern":
            new = expand_pattern(show, c, state.get("L", {}), len(events))
            container = True
        elif c.track == "lasers" and c.action == "gesture":
            new = expand_gesture(show, c, state, len(events))
            container = True
        elif c.track == "lasers" and c.action == "state":
            new = _state_events(show, c, len(events))
            u = str(c.params.get("unit", "both"))
            for k in (("L", "R") if u in ("both", "alt") else (u,)):
                if k in state:
                    state[k].update({kk: vv for kk, vv in c.params.items()
                                     if kk != "unit"})
        elif c.action == "step":
            new = [ExpandedEvent(
                seq=len(events), src=c.i, t_s=c.t_s, track=c.track,
                dim=str(c.params.get("dim")), value=c.params.get("value"),
                unit=str(c.params.get("unit", "both")),
                dur_s=float(c.params.get("dur_ms", 0.0) or 0.0) / 1000.0,
                kind="step", source="cue", section=c.section, rank=c.rank,
                bar=c.bar, slot=show.slot_of(c.t_s),
                hz=float(c.params.get("hz", 0.0) or 0.0),
                env=tuple(c.params.get("env", ()) or ()), label=c.label)]
        else:
            new = _plain_events(show, c, len(events))
        events.extend(new)
        if len(events) > cap:
            raise TimecodeError("%s: the expansion passed %d events at cue %d "
                                "%r — check `repeat` and `len_bars` (a "
                                "mis-typed repeat is an unreadable file and a "
                                "40-minute load)" % (show.path, cap, c.i,
                                                     c.label))
        if container:
            impact = bool(c.impact or (gestures.get(
                str(c.params.get("kind", "")), {}) or {}).get("impact"))
            for k, ev in enumerate(new):
                cues.append(_event_cue(show, ev,
                                       EXPANDED_CUE_BASE + ev.seq, impact))
        else:
            cues.append(c)
    cues.sort(key=lambda c: (c.t_s, c.i))
    # The canonical list is globally in time order and re-numbered: a cue
    # is expanded as a unit, but a five-bar pattern's steps interleave with
    # every cue authored inside those five bars, and both the schedule's
    # bisect cursor and every §5 metric read the list as a timeline.
    events.sort(key=lambda e: (e.t_s, e.track, e.dim, e.unit))
    events = [dataclasses.replace(e, seq=i) for i, e in enumerate(events)]
    return tuple(events), tuple(cues)


def laser_schedule(show) -> "LaserSchedule":
    """The immutable schedule the DMX thread reads (RL-BRIEF §4.4.1)."""
    evs = tuple(e for e in show.expanded
                if e.track == "lasers" and e.kind != "state")
    states = tuple((e.t_s, e.unit,
                    {k: v for k, v in (e.value or {}).items() if k != "unit"})
                   for e in show.expanded
                   if e.track == "lasers" and e.kind == "state"
                   and isinstance(e.value, dict))
    return LaserSchedule(song=show.song,
                         lead_s=float(getattr(cfg, "LASER_SCHEDULE_LEAD_S",
                                              0.075)),
                         events=evs, states=states,
                         palettes=dict(show.laser_palettes or {}),
                         beat_s=show.beat_s, bpm=show.bpm,
                         allow_unverified=bool(show.allow_unverified))


def write_expanded(show, path=None) -> "Path | None":
    """Write <song>.timecode.expanded.json — every step with its instant,
    unit, dimension, value and source cue. The point is that the expansion
    is READABLE: a human, the validator and the gate all audit the same
    file, and a bulk fix (the bench corrects a byte, the transcription
    corrects a lane) is visible as a diff."""
    p = Path(path) if path else show.expanded_path()
    body = {
        "song": show.song,
        "source_file": show.source_file,
        "show_file": os.path.basename(show.path),
        "schema": "timecode.expanded/2",
        "authority": show.authority,
        "bed": {"regime": show.bed_regime, "level": show.bed_level},
        "grid": {"bpm": show.bpm, "downbeat0_s": show.downbeat0_s,
                 "beats_per_bar": show.beats_per_bar,
                 "steps_per_bar": show.steps_per_bar},
        "sections": [{"name": s.name, "kind": s.kind, "t0": round(s.t0, 4),
                      "t1": round(s.t1, 4), "rank": s.rank}
                     for s in show.sections],
        "counts": {"source_cues": len(show.source_cues),
                   "events": len(show.expanded),
                   "laser_events": sum(1 for e in show.expanded
                                       if e.track == "lasers")},
        "events": [e.as_json() for e in show.expanded],
    }
    try:
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(body, fh, indent=1)
    except OSError as e:                              # noqa: BLE001
        log.warning("timecode: could not write %s (%s)", p, e)
        return None
    return p


def _parse_sections(raw, bits: dict, path: str) -> tuple:
    """The §5 metering buckets, from the show header.

    Every density floor, every anti-periodicity window and the escalation
    score are per SECTION, and a metric measured against the wrong column of
    RL-BRIEF's L4 table is worse than no metric. The validator cross-checks
    these boundaries against the verified timeline annex's landmarks.
    """
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise TimecodeError("%s: sections must be a list of "
                            "{name, kind, from, to} objects" % path)
    bpb, db0, beat = bits["beats_per_bar"], bits["downbeat0_s"], bits["beat_s"]

    def _at(v, where):
        if not isinstance(v, dict):
            raise TimecodeError("%s: %s must be {bar} or {t_s}"
                                % (path, where))
        if "t_s" in v:
            return _num(v["t_s"], "%s.t_s" % where, path, lo=0.0)
        bar = _num(v.get("bar", 0.0), "%s.bar" % where, path)
        b16 = _num(v.get("beat16", 0.0), "%s.beat16" % where, path, lo=0.0,
                   hi=float(bpb) * 4.0)
        return db0 + (bar * bpb + b16 / 4.0) * beat

    out, last = [], -1e9
    for i, s in enumerate(raw):
        where = "sections[%d]" % i
        if not isinstance(s, dict):
            raise TimecodeError("%s: %s must be an object" % (path, where))
        name = str(_req(s, "name", where, str, path))
        kind = str(_req(s, "kind", where, str, path))
        if kind not in SECTION_KINDS:
            raise TimecodeError("%s: %s kind %r is not one of %s"
                                % (path, where, kind, ", ".join(SECTION_KINDS)))
        t0 = _at(_req(s, "from", where, dict, path), "%s.from" % where)
        t1 = _at(_req(s, "to", where, dict, path), "%s.to" % where)
        if t1 <= t0:
            raise TimecodeError("%s: %s ends at %.3f s, at or before its own "
                                "start %.3f s" % (path, where, t1, t0))
        if t0 < last - 1e-6:
            raise TimecodeError("%s: %s starts at %.3f s, before the previous "
                                "section ended (%.3f s) — sections are a "
                                "partition, not a pile" % (path, where, t0,
                                                           last))
        last = t1
        rank = s.get("rank", 0)
        if isinstance(rank, bool) or not isinstance(rank, int) \
                or not 0 <= rank <= 8:
            raise TimecodeError("%s: %s.rank must be an int 0..8"
                                % (path, where))
        out.append(Section(name=name, kind=kind, t0=t0, t1=t1, rank=int(rank),
                           note=str(s.get("note", "") or "")))
    return tuple(out)


def _load_lanes(show) -> dict:
    """The transcribed onset lanes from the timeline annex (RL-BRIEF §4.7):
    {"kick": [t...], "snare": [t...], "wub": [t...],
     "wub_lfo": [{t0, t1, rate}], "vocal": [t...], "lead": [t...]}.

    NORMATIVE like the landmarks. Missing is not an error — a show with no
    onset-grid pattern never asks — but a pattern that DOES ask for a lane
    that is not there fails loudly in the expander, because a tick lane
    silently expanding to nothing is exactly the class of failure the
    diagnosis found 15 times.
    """
    d = Path(show.path).parent
    cands = []
    if show.lanes_file:
        cands.append(d / show.lanes_file)
    stem = _norm_name(Path(show.source_file).stem)
    cands.extend(sorted(d.glob("*_timeline.json")))
    known = tuple(getattr(cfg, "TIMECODE_LANES", ()))
    for cand in cands:
        try:
            with open(cand, "r", encoding="utf-8") as fh:
                tl = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(tl, dict):
            continue
        if not show.lanes_file:
            if _norm_name(tl.get("song", "")) != _norm_name(show.song) \
                    and _norm_name(
                        Path(str(tl.get("source_file", ""))).stem) != stem:
                continue
        lanes = tl.get("lanes")
        if isinstance(lanes, dict):
            return {k: v for k, v in lanes.items() if k in known}
        if show.lanes_file:
            break
    return {}


def load_show(path, *, expectations: str = "cache") -> TimecodeShow:
    """Parse, validate and precompute one show file.

    `expectations`: "cache" (default) loads a fresh sidecar if there is one
    and leaves `show.expectations` None otherwise; "build" computes and
    writes the sidecar from the source WAV; "off" skips it entirely.
    """
    p = str(path)
    try:
        with open(p, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except FileNotFoundError:
        raise TimecodeError("%s: no such show file" % p) from None
    except json.JSONDecodeError as e:
        raise TimecodeError("%s: not valid JSON (%s)" % (p, e)) from None
    if not isinstance(raw, dict):
        raise TimecodeError("%s: the top level must be an object" % p)

    song = str(_req(raw, "song", "show", str, p))
    source_file = str(_req(raw, "source_file", "show", str, p))
    grid = _req(raw, "grid", "show", dict, p)
    bpm = _num(_req(grid, "bpm", "grid", (int, float), p), "grid.bpm", p,
               lo=20.0, hi=400.0)
    downbeat0 = _num(grid.get("downbeat0_s", 0.0), "grid.downbeat0_s", p,
                     lo=-1.0, hi=600.0)
    if grid.get("constant") is not True:
        raise TimecodeError("%s: grid.constant must be true — a show file is "
                            "authored on ONE verified constant grid (a tempo "
                            "map is a different contract)" % p)
    bpb = grid.get("beats_per_bar", 4)
    if isinstance(bpb, bool) or not isinstance(bpb, int) or not 1 <= bpb <= 16:
        raise TimecodeError("%s: grid.beats_per_bar must be an int 1..16 "
                            "(INZO - Angst is 3), got %r" % (p, bpb))

    hl = _req(raw, "hard_lock", "show", dict, p)
    raw_anchors = _req(hl, "anchors", "hard_lock", list, p)
    if not raw_anchors:
        raise TimecodeError("%s: hard_lock.anchors is empty — without anchors "
                            "the lock can never be confirmed and no cue may "
                            "fire" % p)
    anchors = []
    last = -1e9
    for i, a in enumerate(raw_anchors):
        if not isinstance(a, dict):
            raise TimecodeError("%s: hard_lock.anchors[%d] must be an object"
                                % (p, i))
        t = _num(_req(a, "t", "hard_lock.anchors[%d]" % i, (int, float), p),
                 "hard_lock.anchors[%d].t" % i, p, lo=0.0)
        if t <= last:
            raise TimecodeError("%s: hard_lock.anchors must increase in time "
                                "(anchors[%d] t=%.3f follows %.3f)"
                                % (p, i, t, last))
        last = t
        anchors.append(Anchor(t=t, note=str(a.get("feature_note",
                                                  a.get("note", "")) or "")))
    confirm_n = hl.get("confirm_n", 3)
    if isinstance(confirm_n, bool) or not isinstance(confirm_n, int) \
            or not 1 <= confirm_n <= 16:
        raise TimecodeError("%s: hard_lock.confirm_n must be an int 1..16, "
                            "got %r" % (p, confirm_n))
    if confirm_n > len(anchors):
        raise TimecodeError("%s: hard_lock.confirm_n = %d but the file only "
                            "has %d anchors — the lock could never arm"
                            % (p, confirm_n, len(anchors)))
    tol_ms = _num(hl.get("tol_ms", 60.0), "hard_lock.tol_ms", p,
                  lo=1.0, hi=500.0)

    # ── v2.0 header (RL-BRIEF §4.2) ──────────────────────────────────
    authority = str(raw.get("authority",
                            getattr(cfg, "TIMECODE_AUTHORITY_DEFAULT",
                                    "shared")) or "shared")
    if authority not in ("shared", "exclusive"):
        raise TimecodeError("%s: authority must be \"shared\" (v1.x: the "
                            "generative layer collaborates) or \"exclusive\" "
                            "(L1: the show owns the clock), got %r"
                            % (p, authority))
    bed = raw.get("bed") or {}
    if not isinstance(bed, dict):
        raise TimecodeError("%s: bed must be an object {regime, level}" % p)
    bed_regime = str(bed.get("regime", "A") or "A")
    if bed_regime not in ("A", "B"):
        raise TimecodeError("%s: bed.regime must be \"A\" (hard ceiling) or "
                            "\"B\" (resting level with authored impact "
                            "excursions), got %r" % (p, bed_regime))
    bed_level = _num(bed.get("level",
                             getattr(cfg, "TIMECODE_BED_LEVEL_DEFAULT", 0.25)),
                     "bed.level", p, lo=0.0, hi=1.0)
    lp = raw.get("laser_palettes") or {}
    if not isinstance(lp, dict):
        raise TimecodeError("%s: laser_palettes must be an object" % p)
    for nm, row in lp.items():
        if not isinstance(row, dict):
            raise TimecodeError("%s: laser_palettes[%r] must be an object "
                                "{c1, c2, bed_hue_deg}" % (p, nm))
        for ck in PALETTE_COLORS:
            if ck in row and str(row[ck]) not in LASER_COLOR_BYTES:
                raise TimecodeError("%s: laser_palettes[%r].%s = %r is not a "
                                    "CH2 colour (known: %s)"
                                    % (p, nm, ck, row[ck],
                                       ", ".join(sorted(LASER_COLOR_BYTES))))
    lane_map = raw.get("lane_map") or {}
    if not isinstance(lane_map, dict):
        raise TimecodeError("%s: lane_map must be an object: section -> "
                            "{transcribed lane: laser dimension}" % p)
    strobe_budget = _num(raw.get("strobe_budget_s", -1.0), "strobe_budget_s",
                         p, lo=-1.0,
                         hi=float(getattr(cfg, "TIMECODE_STROBE_BUDGET_MAX",
                                          45.0)))
    allow_unverified = bool(raw.get("allow_unverified", False))

    bits = {"beats_per_bar": bpb, "downbeat0_s": downbeat0,
            "beat_s": 60.0 / bpm}
    sections = _parse_sections(raw.get("sections"), bits, p)
    raw_cues = _req(raw, "cues", "show", list, p)
    cues = [_parse_cue(c, i, bits, p) for i, c in enumerate(raw_cues)]
    # §3.7: the file is written for BOTH bed regimes and the loader keeps the
    # half the header asked for. Authoring once for A and B is what lets the
    # user change their mind about the impact without a rewrite.
    dropped = [c for c in cues if c.regime and c.regime != bed_regime]
    if dropped:
        log.info("TIMECODE %s: bed regime %s — %d cue%s tagged for the other "
                 "regime not loaded", os.path.basename(p), bed_regime,
                 len(dropped), "" if len(dropped) == 1 else "s")
    cues = [c for c in cues if not c.regime or c.regime == bed_regime]
    cues.sort(key=lambda c: (c.t_s, c.i))

    duration = _num(raw.get("duration_s", 0.0), "duration_s", p, lo=0.0)
    if duration > 0.0:
        for c in cues:
            if c.t_s > duration + 1.0:
                raise TimecodeError("%s: cues[%d] %r at %.3f s is past the "
                                    "file's own duration (%.3f s)"
                                    % (p, c.i, c.label, c.t_s, duration))
        for a in anchors:
            if a.t > duration:
                raise TimecodeError("%s: anchor at %.3f s is past the file's "
                                    "own duration (%.3f s)" % (p, a.t, duration))

    show = TimecodeShow(
        song=song, source_file=source_file, path=os.path.abspath(p),
        bpm=bpm, downbeat0_s=downbeat0, beats_per_bar=bpb,
        anchors=tuple(anchors), confirm_n=confirm_n, tol_ms=tol_ms,
        cues=tuple(cues), duration_s=duration,
        song_key=str(raw.get("song_key", "") or ""),
        profile=str(raw.get("profile", "") or ""),
        notes=str(raw.get("notes", "") or ""),
        authority=authority, bed_regime=bed_regime, bed_level=bed_level,
        laser_palettes=dict(lp), lanes_file=str(raw.get("lanes_file", "") or ""),
        lane_map=dict(lane_map), sections=sections,
        strobe_budget_s=strobe_budget, allow_unverified=allow_unverified,
        source_cues=tuple(cues))

    # ── v2.0: the transcribed onset lanes, then the expansion ────────
    #
    # Expansion happens AT LOAD, once, and its result is what dispatches:
    # the pattern and gesture cues are containers and never fire themselves.
    # A show with no pattern and no gesture expands to itself, which is why
    # every v1.x file keeps loading and keeps behaving identically.
    show.lanes = _load_lanes(show)
    show.gestures = gesture_registry(Path(show.path).parent)
    show.expanded, dispatch = expand_show(show)
    show.cues = _apply_impact_ordering(dispatch)
    show.schedule = laser_schedule(show)
    if getattr(cfg, "TIMECODE_EXPAND_WRITE", True) and show.expanded \
            and any(c.action in ("pattern", "gesture")
                    for c in show.source_cues):
        write_expanded(show)

    if expectations == "build":
        show.expectations = build_expectations(show, write=True)
    elif expectations == "cache":
        show.expectations = load_expectations(show)
    return show


# ══════════════════════════════════════════════════════════════════════
# 3. Band-energy signatures (the hard lock's evidence)
#
# The live side of this comparison is AudioState.fft_bands: 16 log-spaced
# bands, 40 Hz .. 20 kHz, AGC-normalised to 0..255. AGC means the LEVEL is
# the room's volume knob, not the music — so every feature here is a SHAPE:
# each band in dB relative to the loudest band of the same window, floored,
# mean-removed and unit-normalised. That transformation is exactly
# invariant to any per-frame gain, which is what makes an offline WAV
# measurement comparable to a live capture at all.
# ══════════════════════════════════════════════════════════════════════

SR = int(getattr(cfg, "SAMPLE_RATE", 44100))
HOP = int(getattr(cfg, "HOP_SIZE", 512))
NFFT = int(getattr(cfg, "FFT_CHUNK", 4096))
NBANDS = int(getattr(cfg, "FFT_BANDS", 16))
BAND_EDGES = np.logspace(np.log10(40), np.log10(20000), NBANDS + 1)

# ── THE TIMESTAMP CONVENTION (gate blocker 1, v1.1) ───────────────────
#
# The two halves of the anchor comparison have to agree about what time a
# band frame IS, and until v1.1 they did not. Read AudioAnalyzer._process
# (soundserver.py) and the capture beside it:
#
#   AudioCapture opens the stream with frames_per_buffer=cfg.HOP_SIZE, so
#   one queue item is exactly HOP samples. _process takes its timestamp
#   FIRST — `now = time.perf_counter()`, the instant that hop finished
#   arriving — then shifts the hop into `self._fft_buf` (the most recent
#   FFT_CHUNK samples) and runs ONE rfft over it. So the window a live
#   frame carries is the NFFT samples that END at its own timestamp:
#
#       live frame stamped t  <->  audio [t - NFFT/SR, t]
#
#   band_frames_from_wav, by contrast, builds frame j from x[j*HOP :
#   j*HOP + NFFT] and _frames_sampler indexed it at j/frame_rate — the
#   window's START:
#
#       offline frame j (v1)  <->  audio [j/fr, j/fr + NFFT/SR]
#
# Same audio, two names for its instant, NFFT/SR = 92.9 ms apart. The
# offline expectation therefore described audio 92.9 ms in the anchor's
# FUTURE, the confirm scan only searches +-tol_ms (60 ms), and the true
# alignment sat outside the search window: anchors confirmed at the window
# edge, dragged the position 30-50 ms per confirm, and settled ~80 ms late
# (measured on all 12 anchors of both INZO shows). Through a real speaker
# -> mic chain the same anchors fall outside +-60 ms altogether and the
# hard lock never arms at all, which is exactly what the user saw.
#
# One number fixes it: an offline frame is stamped at its window END, like
# the analyzer's. LIVE_FRAME_LAG_S is that offset, and _frames_sampler
# subtracts it before indexing. It is part of the sidecar cache key, so a
# build with a different FFT size can never read a stale patch.
#
# NOT included here, deliberately: the speaker -> mic -> capture latency of
# the real room. It is a constant added to BOTH the fingerprint's position
# estimate and the band ring (they are the same microphone), so it cancels
# in the anchor comparison, which only ever measures live-vs-position.
LIVE_FRAME_LAG_S = float(NFFT) / float(SR)

# The patch: five windows around the anchor instant. Two before (the state
# the music was in), three after (the attack, its first 150 ms and its
# settle) — an EDGE is what the annexes chose their anchors for, and an edge
# is only visible as a before/after pair.
SIG_WINDOWS = ((-0.40, -0.20), (-0.20, -0.03), (0.005, 0.10),
               (0.10, 0.25), (0.25, 0.50))
SIG_PRE_S = -SIG_WINDOWS[0][0]
SIG_POST_S = SIG_WINDOWS[-1][1]
SIG_DIM = NBANDS * len(SIG_WINDOWS)
SIG_FLOOR_DB = -48.0        # below this a band carries noise, not shape


def band_db(v) -> np.ndarray:
    """One band vector -> its dB shape, mean-removed OVER BANDS.

    dB relative to this window's own loudest band, floored, then the mean
    subtracted. That subtraction is what makes the result invariant to a
    per-frame GAIN — the AGC, the front-of-house fader, the distance to the
    speaker — because a gain is a constant in dB and mean-removal deletes
    constants.

    Deliberately NOT unit-normed. The norm is a per-window scalar and
    `signature` has to subtract one window vector from another, which a
    per-window scalar would spoil (see v4 below).
    """
    v = np.asarray(v, dtype=np.float64)
    m = float(v.max()) if v.size else 0.0
    if m <= 0.0:
        return np.zeros(v.shape, dtype=np.float64)
    db = 20.0 * np.log10(np.maximum(v / m, 1e-9))
    db = np.maximum(db, SIG_FLOOR_DB)
    return db - db.mean()


def band_shape(v) -> np.ndarray:
    """One band vector -> its unit-norm dB shape (gain-invariant)."""
    db = band_db(v)
    n = float(np.linalg.norm(db))
    return db / n if n > 1e-9 else db


def signature(sample) -> "np.ndarray | None":
    """Build the patch from a callable `sample(a, b) -> band vector | None`
    covering the window [t+a, t+b]. None whenever any window is unavailable
    (the buffer does not reach that far yet).

    ── v4: the second mean, and why the room needs it ──────────────────

    `band_db` removes each window's mean over BANDS, so the patch does not
    care how loud the room is. It still cares what SHAPE the room is. Write
    the chain out: the speaker, the room's modes and the microphone together
    apply a static per-band gain, so in dB the live bands are

        live_w[k] = clean_w[k] + G[k]                   for every window w

    and after `band_db`'s mean-removal that is `clean_w + (G - mean G)` —
    the SAME offset vector added to all five windows. Nothing downstream of
    a per-window normalisation can remove it, and at the brief's worst
    realistic chain it costs up to 0.9 of cosine similarity: an anchor
    scores 0.03 against its own instant, and on two anchors a position three
    seconds WRONG scores higher than the right one.

    So subtract a second mean, this time along TIME: the mean of the five
    windows' own dB shapes — the anchor's own local spectrum, measured from
    the same 0.9 s of audio the patch already samples, on whichever side of
    the comparison it is being built. `G - mean G` is in that mean by
    construction, so it cancels EXACTLY:

        (clean_w + g) - mean_w(clean_w + g) = clean_w - mean_w(clean_w)

    and what survives is precisely what the annexes chose their anchors for:
    how each window's spectrum DEPARTS from the anchor's own average. An
    edge is a departure. A room is not.

    Two details that are the difference between working and nearly working:

      * the mean is taken over the five dB SHAPES, not over the raw band
        vectors of the same span. dB is where the room is additive; a mean
        in the linear domain and then a log does not commute with it, and
        measured, that version is materially worse (rival separation 0.27
        vs 0.41 median at moderate severity).
      * the five windows are weighted EQUALLY, not by duration. The patch's
        job is to describe five instants, and its own average is the average
        of those five instants.

    Cost, measured on both annexes: the anchor's absolute spectral shape is
    no longer part of the comparison, so clean true scores fall 0.997 ->
    0.981 (median) — and RIVAL scores fall 0.906 -> 0.518, because the
    absolute shape was most of what made a wrong position look right. The
    bar is derived from the rival, so the whole scale moves down together
    and the SEPARATION, which is the only thing that matters, roughly
    quadruples.
    """
    parts = []
    for a, b in SIG_WINDOWS:
        v = sample(a, b)
        if v is None:
            return None
        parts.append(band_db(v))
    local = np.mean(parts, axis=0)          # the anchor's own local spectrum
    out = np.concatenate([p - local for p in parts])
    n = float(np.linalg.norm(out))
    return (out / n).astype(np.float32) if n > 1e-9 else out.astype(np.float32)


def sig_score(a, b) -> float:
    """Similarity of two patches: 1.0 = identical, 0 = unrelated."""
    if a is None or b is None:
        return -1.0
    return float(np.dot(np.asarray(a, np.float64), np.asarray(b, np.float64)))


def band_frames_from_wav(path, *, sr: int = SR, hop: int = HOP,
                         nfft: int = NFFT) -> tuple:
    """(frames, frame_rate): the analyzer's 16-band aggregation, offline.

    Deliberately the same window, the same hop, the same log-spaced edges
    and the same "mean magnitude per band" as AudioAnalyzer._process — the
    live comparison is only meaningful if both sides measure the same thing.
    The AGC is NOT reproduced: band_shape() divides it out.

    Frame j is the window x[j*hop : j*hop + nfft], i.e. the audio that has
    ENDED by (j*hop + nfft)/sr. Callers index frames through
    _frames_sampler, which applies LIVE_FRAME_LAG_S so that stamp is the
    analyzer's, not the window's left edge.

    The file is resampled to `sr` when it does not already match (INZO -
    Overthinker ships at 48 kHz; the capture chain delivers 44.1 kHz), with
    the same soxr HQ pass the eval sweep uses — so the two sides of the
    comparison see the same samples, not two resamplers' opinions.
    """
    import soundfile as sf
    x, file_sr = sf.read(str(path), dtype="float32", always_2d=True)
    x = x.mean(axis=1).astype(np.float32)
    if file_sr != sr:
        import soxr
        x = soxr.resample(x, file_sr, sr, quality="HQ").astype(np.float32)
    n = (len(x) - nfft) // hop + 1
    if n <= 0:
        raise TimecodeError("%s: too short to analyse" % path)
    win = np.hanning(nfft).astype(np.float32)
    freqs = np.fft.rfftfreq(nfft, d=1.0 / sr)
    edges = np.logspace(np.log10(40), np.log10(20000), NBANDS + 1)
    masks = [(freqs >= edges[i]) & (freqs < edges[i + 1])
             for i in range(NBANDS)]
    out = np.zeros((n, NBANDS), np.float32)
    # Batched: one rfft call per 512-frame block keeps a 4-minute file at a
    # couple of seconds instead of a couple of minutes.
    idx = np.arange(nfft)
    for start in range(0, n, 512):
        stop = min(n, start + 512)
        offs = np.arange(start, stop) * hop
        seg = x[offs[:, None] + idx[None, :]] * win
        S = np.abs(np.fft.rfft(seg, n=nfft, axis=1))
        for i, m in enumerate(masks):
            if m.any():
                out[start:stop, i] = S[:, m].mean(axis=1)
    return out, float(sr) / float(hop)


# ── THE PUBLISH CONVENTION (gate2 residual, v1.2) ─────────────────────
#
# LIVE_FRAME_LAG_S got the frame's TIME right. This gets its VALUE right.
#
# `band_frames_from_wav` reproduces `AudioAnalyzer._process`'s `raw_bands`
# exactly — same 4096-sample window, same hop, same log-spaced edges, same
# per-band mean. But raw_bands is not what the room ever sees. The analyzer
# publishes `fft_bands`, which is raw_bands after two more steps
# (soundserver.py, the "16-band aggregation" block):
#
#     current_max = raw_bands.max()
#     _agc_max   *= AGC_DECAY                       # ~1.4 s half-life
#     if current_max > _agc_max:                    # instant-ish attack
#         _agc_max += (current_max - _agc_max) * AGC_ATTACK
#     published   = uint8(clip(raw_bands / max(_agc_max, AGC_FLOOR)
#                              * AGC_TARGET * 2, 0, 255))
#
# `band_shape` divides the AGC's GAIN out — that was always the point, and
# it is exactly why a room's volume knob is invisible to the lock. What it
# cannot divide out is the uint8 truncation UNDERNEATH that gain: floor() of
# a scaled vector is not a scaling of floor(), so when scale_ref jumps on a
# transient frame the quiet bands round differently either side of the
# attack and the patch's SHAPE moves. Over a pad the jump is small and the
# effect is nil (all 12 Overthinker anchors measure within +-1 ms). At a
# one-bar kill it is up to two analyzer frames.
#
# So the expectation is measured against this stream, not against
# raw_bands. Verified bit-for-bit against the real analyzer's own sweep over
# both WAVs (23076/23076 Overthinker rows identical, 17413 Angst rows with a
# worst single-band disagreement of 1 LSB) — this is not a model of the
# analyzer, it IS the analyzer's publish path, minus the parts that cannot
# touch fft_bands.
def analyzer_published_bands(frames: np.ndarray) -> np.ndarray:
    """Raw band matrix -> the uint8 stream the analyzer actually publishes.

    Same indexing as `frames`: row j is still the window ending at
    j/frame_rate + LIVE_FRAME_LAG_S. The AGC is a one-pole envelope over the
    whole file, so it must be run from the first frame; its ~1.4 s half-life
    means the analyzer's 7 zero-padded start-up frames (which this does not
    reproduce, and which no anchor can reach) are long forgotten by the
    earliest instant an anchor may be authored at.
    """
    f = np.asarray(frames, dtype=np.float32)
    n = f.shape[0]
    if n == 0:
        return np.zeros(f.shape, np.uint8)
    dec = float(getattr(cfg, "AGC_DECAY", 0.995))
    att = float(getattr(cfg, "AGC_ATTACK", 0.1))
    tgt = float(getattr(cfg, "AGC_TARGET", 128.0)) * 2.0
    flo = float(getattr(cfg, "AGC_FLOOR", 1e-3))
    if not bool(getattr(cfg, "AGC_ENABLED", True)):
        # The analyzer's other branch: a rolling max over `_band_history`,
        # which is a deque of maxlen 50*AGC_HISTORY_SECONDS that the current
        # frame has already been appended to. Not the shipped path
        # (AGC_ENABLED is True), but the same truncation sits underneath it,
        # so it is reproduced properly rather than approximated.
        win = max(1, int(50 * float(getattr(cfg, "AGC_HISTORY_SECONDS", 2.0))))
        cur = f.max(axis=1).astype(np.float64)
        ref = np.empty(n, np.float64)
        for i in range(n):
            ref[i] = float(cur[max(0, i - win + 1):i + 1].max())
        ref = np.maximum(ref, flo)
    else:
        cur = f.max(axis=1)
        ref = np.empty(n, np.float64)
        agc = 1e-3                       # AudioAnalyzer._agc_max at boot
        for i in range(n):
            agc *= dec
            c = float(cur[i])
            if c > agc:
                agc += (c - agc) * att
            ref[i] = agc
        ref = np.maximum(ref, flo)
    return np.clip(f / ref[:, None] * tgt, 0, 255).astype(np.uint8)


def _frames_sampler(frames: np.ndarray, fr: float, t: float,
                    lag_s: float = None):
    """`sample(a, b)` over a dense frame matrix (offline).

    The window [t+a, t+b] is asked for in LIVE time — the time the analyzer
    would have stamped those frames — so the index is taken LIVE_FRAME_LAG_S
    earlier: offline frame j carries the audio that ends at j/fr + lag, and
    the live ring's frame at instant T carries the audio that ends at T.
    This one subtraction is the whole of gate blocker 1; without it the
    expectation describes the anchor's future by NFFT/SR = 92.9 ms.
    """
    n = frames.shape[0]
    lag = LIVE_FRAME_LAG_S if lag_s is None else float(lag_s)

    def sample(a, b):
        i0 = int(round((t + a - lag) * fr))
        i1 = int(round((t + b - lag) * fr))
        if i0 < 0 or i1 > n or i1 <= i0:
            return None
        return frames[i0:i1].mean(axis=0)
    return sample


@dataclass
class AnchorExpectations:
    """What the anchors are expected to look like, precomputed once."""
    t: np.ndarray                # (n,) anchor instants
    sig: np.ndarray              # (n, SIG_DIM) patches
    rival: np.ndarray            # (n,) best score elsewhere in the source
    skew: "np.ndarray | None" = None       # (n,) applied calibration, seconds
    skew_raw: "np.ndarray | None" = None   # (n,) as measured, before gating
    skew_slope: "np.ndarray | None" = None  # (n,) score(peak) - score(0)
    source: str = ""
    version: int = SIG_VERSION

    def __post_init__(self) -> None:
        n = int(self.t.shape[0])
        for name in ("skew", "skew_raw", "skew_slope"):
            v = getattr(self, name)
            if v is None or np.asarray(v).shape[:1] != (n,):
                setattr(self, name, np.zeros(n, np.float64))
            else:
                setattr(self, name, np.asarray(v, np.float64))

    def __len__(self) -> int:
        return int(self.t.shape[0])

    def index_of(self, t: float, tol: float = 1e-3) -> int:
        for i, tv in enumerate(self.t):
            if abs(float(tv) - float(t)) <= tol:
                return i
        return -1


# ── calibration policy (part of the cache key: change it, rebuild) ────
CAL_SCAN_HALF_S = float(getattr(cfg, "TIMECODE_CAL_SCAN_HALF_S", 0.12))
CAL_STEP_S = float(getattr(cfg, "TIMECODE_CAL_STEP_S", 0.001))
CAL_MAX_S = float(getattr(cfg, "TIMECODE_CAL_MAX_S", 0.040))


def cal_min_slope() -> float:
    """How much an anchor's own curve has to slope before its skew is a
    MEASUREMENT rather than noise. Defaults to the same bar confirm() uses
    to decide the anchor may move the position at all — an anchor that
    cannot resolve 10 ms cannot resolve its own bias either, and the one it
    reports would be the argmax of a plateau."""
    v = float(getattr(cfg, "TIMECODE_CAL_MIN_SLOPE", 0.0) or 0.0)
    if v > 0.0:
        return v
    return max(0.0, float(getattr(cfg, "TIMECODE_CONFIRM_MOVE_MIN", 0.012)))


def measure_skew(want, published: np.ndarray, fr: float, t: float) -> tuple:
    """(peak offset, slope) of one anchor against the PUBLISHED band stream.

    This is the whole calibration: build the patch the live room will
    actually see at `t + d` for d across +-CAL_SCAN_HALF_S, and report where
    the similarity to the authored expectation peaks. A peak at +20 ms means
    "when the position is right, this anchor's evidence looks best 20 ms
    late" — a property of the attack and the analyzer, identical on every
    play, and therefore a constant to subtract rather than a live error to
    chase.

    The estimate is the MIDPOINT of the argmax plateau, not its left edge:
    the sampler quantises to the 11.6 ms frame grid, so the top of the curve
    is a tread, and taking its first grid point biases every reading low by
    up to half a tread.

    `slope` is score(peak) - score(0) — how much the anchor can actually
    resolve. A flat anchor reports a peak too, and it means nothing.
    """
    half, step = CAL_SCAN_HALF_S, CAL_STEP_S
    ds = np.arange(-half, half + 1e-9, step)
    ss = np.empty(ds.shape[0], np.float64)
    for i, d in enumerate(ds):
        ss[i] = sig_score(want, signature(
            _frames_sampler(published, fr, t + float(d))))
    top = float(ss.max())
    if top <= -1.0 + 1e-9:
        return 0.0, 0.0                 # nothing measurable this near the edge
    win = ds[ss >= top - 1e-9]
    mid = float(0.5 * (float(win.min()) + float(win.max())))
    zero = ss[int(np.argmin(np.abs(ds)))]
    return mid, top - float(zero)


def _gate_skew(raw: float, slope: float) -> tuple:
    """(applied calibration, why-it-was-refused). Two refusals:

    * a skew past CAL_MAX_S is not an analyzer artefact — three and a half
      analyzer frames of disagreement means the authored instant is not the
      instant the anchor's own audio marks. Calibrating that away would hide
      a mis-authored anchor behind a plausible-looking constant. Checked
      FIRST, and reported even when the anchor is also too flat to act on:
      a flat anchor's skew cannot move a CONFIRMED position (the move
      threshold holds it), but a RE-SEED has no such threshold — it takes
      the argmax of a wide search — so it will hand back a position that far
      out. Measured: Overthinker's t=5.335 (+52 ms, flat to 0.0023) is the
      show's first anchor, and a -3 s mis-seed that lands on it under the
      live publish convention settles ~50 ms late.
    * a curve flatter than `cal_min_slope()` did not measure anything, so
      there is nothing to subtract.
    """
    if abs(raw) > CAL_MAX_S:
        return 0.0, "over-cap"
    if slope < cal_min_slope():
        return 0.0, "flat"
    return float(raw), ""


def _cache_key(show: TimecodeShow, src: Path) -> str:
    try:
        st = src.stat()
        stamp = "%d:%d" % (int(st.st_size), int(st.st_mtime))
    except OSError:
        stamp = "missing"
    body = "|".join([stamp, "%d" % SIG_VERSION, "%d" % SR, "%d" % HOP,
                     "%d" % NFFT, "%d" % NBANDS,
                     "%.6f" % LIVE_FRAME_LAG_S,
                     ",".join("%.4f" % a.t for a in show.anchors),
                     ",".join("%.3f,%.3f" % w for w in SIG_WINDOWS),
                     # the calibration is measured data: its policy and the
                     # analyzer's publish parameters belong in the key, or a
                     # changed AGC would be read back out of a stale sidecar
                     "cal:%.4f,%.4f,%.4f,%.5f" % (CAL_SCAN_HALF_S, CAL_STEP_S,
                                                  CAL_MAX_S, cal_min_slope()),
                     "agc:%d,%.5f,%.5f,%.3f,%.6f"
                     % (int(bool(getattr(cfg, "AGC_ENABLED", True))),
                        float(getattr(cfg, "AGC_DECAY", 0.995)),
                        float(getattr(cfg, "AGC_ATTACK", 0.1)),
                        float(getattr(cfg, "AGC_TARGET", 128.0)),
                        float(getattr(cfg, "AGC_FLOOR", 1e-3)))])
    return hashlib.sha1(body.encode("utf-8")).hexdigest()


RESEED_WINDOW_S = float(getattr(cfg, "TIMECODE_RESEED_WINDOW_S", 3.5))


def build_expectations(show: TimecodeShow, *, write: bool = True,
                       frames=None, frame_rate: float = 0.0
                       ) -> AnchorExpectations:
    """Measure every anchor's signature in the SOURCE file, plus the best
    rival score anywhere else within the re-seed search window, plus its
    live-publish self-skew.

    The rival is not diagnostics: it is the number that decides whether an
    anchor may ever MOVE the position. An anchor whose own file answers
    "0.996, and also 0.996 a second away" cannot tell the matcher where it
    is; it can only agree that a position we already believe looks right.

    Neither is the SKEW. The patch above is measured on the analyzer's raw
    bands; the room is handed those bands post-AGC and truncated to uint8,
    and at a sharp attack the truncation moves the patch's shape (see
    `analyzer_published_bands`). So every anchor is immediately re-scored
    against the stream the room will actually publish, and where its peak
    lands is recorded. confirm() searches around THAT instant instead of the
    authored one — which turns a per-anchor transient-response mismatch from
    a live position error into a measured constant, with nothing for the
    show designer to know or author around.
    """
    src = show.source_path()
    if frames is None:
        if not src.exists():
            raise TimecodeError("%s: source_file %s not found (anchors cannot "
                                "be precomputed)" % (show.path, src))
        frames, frame_rate = band_frames_from_wav(src)
    fr = float(frame_rate)
    n = len(show.anchors)
    sig = np.zeros((n, SIG_DIM), np.float32)
    rival = np.zeros(n, np.float32)
    skew = np.zeros(n, np.float64)
    skew_raw = np.zeros(n, np.float64)
    skew_slope = np.zeros(n, np.float64)
    published = analyzer_published_bands(frames)
    span = frames.shape[0] / fr
    for i, a in enumerate(show.anchors):
        s = signature(_frames_sampler(frames, fr, a.t))
        if s is None:
            raise TimecodeError("%s: anchor at %.3f s is too close to the "
                                "file's edge to measure (needs %.2f s before "
                                "and %.2f s after; file is %.2f s)"
                                % (show.path, a.t,
                                   SIG_PRE_S + LIVE_FRAME_LAG_S,
                                   max(0.0, SIG_POST_S - LIVE_FRAME_LAG_S),
                                   span))
        sig[i] = s
        best = -1.0
        step = 0.02
        d = -RESEED_WINDOW_S
        while d <= RESEED_WINDOW_S + 1e-9:
            if abs(d) > 0.30:
                o = signature(_frames_sampler(frames, fr, a.t + d))
                if o is not None:
                    best = max(best, sig_score(s, o))
            d += step
        rival[i] = max(0.0, best)
        raw, slope = measure_skew(s, published, fr, a.t)
        skew_raw[i], skew_slope[i] = raw, slope
        skew[i], why = _gate_skew(raw, slope)
        if why == "over-cap":
            log.warning("timecode: %s anchor %d (%.3f s) measures a %+.1f ms "
                        "live-publish skew — past the %.0f ms cap, so it is "
                        "NOT calibrated. Re-author the anchor onto the "
                        "instant its own audio marks, or do not let a "
                        "re-seed land on it.", show.song, i, a.t,
                        raw * 1000.0, CAL_MAX_S * 1000.0)
        elif abs(skew[i]) > 0.0:
            log.info("timecode: %s anchor %d (%.3f s) calibrated %+.1f ms "
                     "(slope %.4f)", show.song, i, a.t, skew[i] * 1000.0,
                     slope)
    exp = AnchorExpectations(t=np.array([a.t for a in show.anchors], np.float64),
                             sig=sig, rival=rival, skew=skew,
                             skew_raw=skew_raw, skew_slope=skew_slope,
                             source=str(src))
    if write:
        try:
            np.savez_compressed(
                str(show.sidecar_path()), t=exp.t, sig=exp.sig,
                rival=exp.rival, skew=exp.skew, skew_raw=exp.skew_raw,
                skew_slope=exp.skew_slope,
                meta=np.array([json.dumps({
                    "key": _cache_key(show, src), "source": str(src),
                    "version": SIG_VERSION, "sr": SR, "hop": HOP,
                    "nfft": NFFT, "bands": NBANDS,
                    "frame_lag_s": LIVE_FRAME_LAG_S,
                    "windows": [list(w) for w in SIG_WINDOWS],
                    "cal_scan_half_s": CAL_SCAN_HALF_S,
                    "cal_step_s": CAL_STEP_S,
                    "cal_max_s": CAL_MAX_S,
                    "cal_min_slope": cal_min_slope(),
                    "song": show.song})]))
        except OSError as e:                           # pragma: no cover
            log.warning("timecode: could not write %s (%s)",
                        show.sidecar_path(), e)
    return exp


def load_expectations(show: TimecodeShow) -> "AnchorExpectations | None":
    """The sidecar, if it exists and still describes THIS file+anchors."""
    p = show.sidecar_path()
    if not p.exists():
        return None
    try:
        with np.load(str(p), allow_pickle=False) as z:
            meta = json.loads(str(z["meta"][0]))
            # Version FIRST, and on its own: a sidecar written by an older
            # engine measured a different 4096 samples per frame (v1 used
            # the window's start instead of the analyzer's stamp). Its key
            # can still match by accident if it was written by a patched
            # tree that forgot to bump — refusing on the version number is
            # what makes "bump SIG_VERSION" actually mean "recompute".
            if int(meta.get("version", 0)) != SIG_VERSION:
                log.warning("timecode: %s was built by signature v%s (this "
                            "build is v%d) — it will be rebuilt", p.name,
                            meta.get("version", "?"), SIG_VERSION)
                return None
            if meta.get("key") != _cache_key(show, show.source_path()):
                log.info("timecode: %s is stale (source or anchors changed) "
                         "— it will be rebuilt", p.name)
                return None
            exp = AnchorExpectations(
                t=np.asarray(z["t"], np.float64),
                sig=np.asarray(z["sig"], np.float32),
                rival=np.asarray(z["rival"], np.float32),
                # v3 columns. The version check above already refuses any
                # sidecar that predates them, so a KeyError here would mean
                # a truncated file — which is what the except catches.
                skew=np.asarray(z["skew"], np.float64),
                skew_raw=np.asarray(z["skew_raw"], np.float64),
                skew_slope=np.asarray(z["skew_slope"], np.float64),
                source=str(meta.get("source", "")),
                version=int(meta.get("version", 0)))
    except (OSError, KeyError, ValueError) as e:
        log.warning("timecode: unreadable sidecar %s (%s) — it will be rebuilt",
                    p, e)
        return None
    if len(exp) != len(show.anchors) or exp.sig.shape[1] != SIG_DIM:
        return None
    return exp


# ══════════════════════════════════════════════════════════════════════
# 4. Live matching
# ══════════════════════════════════════════════════════════════════════

class LiveBands:
    """A short ring of (wall time, 16-band vector) — the live half of the
    comparison. Fed one row per Director tick from AudioState.fft_bands;
    duplicate analyzer frames (the Director ticks at 100 Hz, the analyzer
    publishes at 86) are dropped by frame counter so a repeated frame cannot
    weight a window twice."""

    def __init__(self, seconds: float = 10.0, rate_hz: float = 100.0) -> None:
        self.cap = max(64, int(seconds * rate_hz))
        self._t = np.zeros(self.cap, np.float64)
        self._b = np.zeros((self.cap, NBANDS), np.float32)
        self._n = 0                      # rows written (monotonic)
        self._last_counter = -1

    def clear(self) -> None:
        self._n = 0
        self._last_counter = -1

    def push(self, t: float, bands, counter: int = -1) -> bool:
        if counter >= 0 and counter == self._last_counter:
            return False
        self._last_counter = counter
        v = np.asarray(bands, dtype=np.float32)
        if v.shape != (NBANDS,):
            return False
        i = self._n % self.cap
        self._t[i] = float(t)
        self._b[i] = v
        self._n += 1
        return True

    @property
    def span(self) -> tuple:
        """(oldest, newest) wall time held, or (0, 0) when empty."""
        if self._n == 0:
            return 0.0, 0.0
        if self._n < self.cap:
            return float(self._t[0]), float(self._t[self._n - 1])
        i = self._n % self.cap
        return float(self._t[i]), float(self._t[i - 1])

    def _rows(self) -> tuple:
        """(times, bands) in chronological order."""
        if self._n == 0:
            return self._t[:0], self._b[:0]
        if self._n < self.cap:
            return self._t[:self._n], self._b[:self._n]
        i = self._n % self.cap
        return (np.concatenate([self._t[i:], self._t[:i]]),
                np.concatenate([self._b[i:], self._b[:i]]))

    def sampler(self, t: float):
        """`sample(a, b)` over the ring, by wall time.

        A window that is not FULLY covered returns None rather than a mean
        over whatever happened to be held: a patch built from a truncated
        window is a different measurement wearing the same name."""
        ts, bs = self._rows()
        if ts.size < 2:
            return lambda a, b: None
        t_lo, t_hi = float(ts[0]), float(ts[-1])

        def sample(a, b):
            w0, w1 = t + a, t + b
            if w0 < t_lo or w1 > t_hi:
                return None
            i0 = int(np.searchsorted(ts, w0, "left"))
            i1 = int(np.searchsorted(ts, w1, "right"))
            if i1 <= i0:
                return None
            return bs[i0:i1].mean(axis=0)
        return sample

    def signature_at(self, t: float):
        return signature(self.sampler(t))


# Match outcomes.
CONFIRM, MISS, INCONCLUSIVE, UNREADY = "confirm", "miss", "inconclusive", "unready"


@dataclass
class AnchorResult:
    outcome: str
    anchor_i: int
    t: float                     # the anchor's library instant
    offset_s: float = 0.0        # live is LATE by this much => we are AHEAD
    score: float = -1.0
    rival: float = -1.0          # best score outside the winner's neighbourhood
    reseed: bool = False         # `offset_s` is a position correction, not a nudge


class AnchorMatcher:
    """Scores anchors against the live band ring (TIMECODE.md section 2).

    Two questions, deliberately separate — and separate IN TIME, which is
    the part that is easy to get wrong:

      CONFIRM (`confirm`) — "is the position we believe right?" Search only
      +-tol_ms around where our position says the anchor happened. Askable
      the moment that little window is in the past.

      RE-SEED (`reseed`) — "then where ARE we?" Only asked after a strong
      miss, and it needs +-RESEED_WINDOW_S of audio AROUND the believed
      instant. If our position is running EARLY, the anchor's real audio
      has not been played yet: there is nothing to find, and asking now
      would consume the anchor and answer "no idea". So the caller holds
      the anchor pending until the window exists. A position that is wrong
      is not corrected by hurrying.

      Either way the answer is only allowed to MOVE the position when the
      anchor's own source file says it can: the winner must beat both the
      precomputed rival and the live runner-up by a margin. An ambiguous
      anchor confirms but never re-seeds — refusing to move is always
      cheaper than moving to the wrong place, because a wrong timecode cue
      is worse than none.
    """

    def __init__(self, show: TimecodeShow, exp: AnchorExpectations,
                 *, confirm_min: float = 0.0, confirm_max: float = 0.0,
                 confirm_margin: float = -1.0, reseed_margin: float = 0.0,
                 reseed_window_s: float = 0.0) -> None:
        self.show = show
        self.exp = exp
        # Defaults are the SIG v4 scale (config TEAM T carries the same
        # numbers and the derivation). A v3-era config that still says 0.86
        # would refuse every anchor, so it is deliberately not the fallback.
        self.confirm_min = float(confirm_min or getattr(
            cfg, "TIMECODE_ANCHOR_CONFIRM", 0.62))
        self.confirm_max = float(confirm_max or getattr(
            cfg, "TIMECODE_ANCHOR_CONFIRM_MAX", 0.90))
        self.confirm_margin = float(
            getattr(cfg, "TIMECODE_CONFIRM_MARGIN", 0.06)
            if confirm_margin < 0.0 else confirm_margin)
        self.reseed_margin = float(reseed_margin or getattr(
            cfg, "TIMECODE_RESEED_MARGIN", 0.06))
        self.reseed_window_s = float(reseed_window_s or RESEED_WINDOW_S)
        self.step_s = float(getattr(cfg, "TIMECODE_MATCH_STEP_S", 0.01))
        self.move_min = max(0.0, float(getattr(
            cfg, "TIMECODE_CONFIRM_MOVE_MIN", 0.012)))

    def calibration_for(self, ei: int) -> float:
        """This anchor's measured live-publish self-skew, in seconds.

        Where the anchor's evidence peaks when the position is RIGHT. Zero
        for every anchor that is not attack-sensitive (all 12 Overthinker
        anchors, four of Angst's six), and never larger than CAL_MAX_S — the
        clamp is belt-and-braces over the same cap build_expectations
        already applied, so a hand-edited sidecar cannot move the search
        further than a precompute would have.
        """
        sk = getattr(self.exp, "skew", None)
        if sk is None or not 0 <= ei < len(sk):
            return 0.0
        v = float(sk[ei])
        if not math.isfinite(v):
            return 0.0
        return max(-CAL_MAX_S, min(CAL_MAX_S, v))

    def floor_for(self, ei: int) -> float:
        """The score THIS anchor must beat to say anything at all.

        Per anchor, not per config: an anchor whose own source file answers
        0.95 a second away cannot be trusted at 0.90, and one whose rivals
        sit at 0.44 should not be held to the same bar as its neighbour.
        The floor is the recorded rival plus a margin, clamped into
        [CONFIRM, CONFIRM_MAX] — the ceiling matters because an anchor with
        a rival of 0.996 (a long ambient passage) would otherwise be given
        an unreachable bar and could never confirm at all, when confirming
        is exactly the one job it CAN do.
        """
        r = float(self.exp.rival[ei]) if 0 <= ei < len(self.exp) else 0.0
        return min(self.confirm_max,
                   max(self.confirm_min, r + self.confirm_margin))

    def ready(self, bands: LiveBands, wall_t: float) -> bool:
        """Is there enough audio around `wall_t` to score an anchor?"""
        lo, hi = bands.span
        return (hi - lo) > 0.0 and lo <= wall_t - SIG_PRE_S \
            and hi >= wall_t + SIG_POST_S

    def scan_span(self, anchor_i: int, wall_t: float) -> tuple:
        """(oldest, newest) wall instant `confirm(anchor_i, ..., wall_t)`
        will READ — the +-tol search, each offset of it carrying the patch's
        own -0.40..+0.50 s, all of it recentred on this anchor's measured
        calibration. The confirm's window, spelled once, here, so a caller
        asking "is that evidence still in the ring?" cannot answer a
        slightly different question than the one confirm() goes on to ask.
        """
        _a, ei, _want = self._want(anchor_i)
        centre = wall_t + self.calibration_for(ei)
        tol = self.show.tol_ms / 1000.0
        return (centre - tol - SIG_PRE_S, centre + tol + SIG_POST_S)

    def resident(self, anchor_i: int, bands: LiveBands,
                 wall_t: float) -> bool:
        """Is EVERY sample that confirm() would read still in the ring?

        `ready` is the LIVE question — the anchor's own patch has just
        finished arriving, and the far edge of the +-tol scan may still be
        a few ms in the future (the caller is standing at the leading edge
        of the ring, so it can only be scored one way). `resident` is the
        RETROSPECTIVE one, asked about an instant that is already in the
        past: there is no leading edge to be short of, so the whole scan is
        demanded. It is therefore strictly STRONGER than `ready` — a
        retro-confirm is never scored on less evidence than a live one, and
        usually on a little more.

        This answers only "is the evidence there". It says nothing about
        whether the anchor is worth asking; that is the caller's business
        (see Director._tc_anchor_from) and the ANSWER is confirm()'s, on the
        same bars, with no retrospective discount anywhere.
        """
        _a, _ei, want = self._want(anchor_i)
        if want is None:
            return False
        # The RING'S OWN span, always — never TIMECODE_BAND_BUFFER_S. That
        # constant sizes the ring in ROWS (buffer x the Director's tick
        # rate) and the analyzer publishes slower than the Director ticks,
        # so the seconds actually held are longer than the constant and
        # depend on the rig. Reading `span` is how this stays true on a
        # machine nobody measured.
        lo, hi = bands.span
        s0, s1 = self.scan_span(anchor_i, wall_t)
        return (hi - lo) > 0.0 and lo <= s0 and hi >= s1

    def _scan(self, bands: LiveBands, wall_t: float, half: float,
              want, step: float) -> tuple:
        """(best offset, best score, best rival outside +-0.3 s of it)."""
        offs = np.arange(-half, half + 1e-9, step)
        best_d, best_s = 0.0, -1.0
        scored = []
        for d in offs:
            s = sig_score(want, bands.signature_at(wall_t + float(d)))
            scored.append((float(d), s))
            if s > best_s:
                best_s, best_d = s, float(d)
        rival = -1.0
        for d, s in scored:
            if abs(d - best_d) > 0.30:
                rival = max(rival, s)
        return best_d, best_s, rival

    def _want(self, anchor_i: int):
        a = self.show.anchors[anchor_i]
        ei = self.exp.index_of(a.t)
        return (a, ei, self.exp.sig[ei] if ei >= 0 else None)

    def confirm(self, anchor_i: int, bands: LiveBands,
                wall_t: float) -> AnchorResult:
        """Is anchor `anchor_i` — which our position says happened at wall
        time `wall_t` — actually there? CONFIRM, MISS ("not here"; the
        caller may then ask `reseed` where it IS), or UNREADY when the ring
        does not yet hold the evidence."""
        a, ei, want = self._want(anchor_i)
        if want is None or not self.ready(bands, wall_t):
            return AnchorResult(UNREADY, anchor_i, a.t)
        tol = self.show.tol_ms / 1000.0
        # Search around where this anchor's evidence is EXPECTED to peak,
        # not around the authored instant. For a pad the two are the same
        # instant; at a sharp attack the analyzer's own publish path moves
        # the peak by a measured, constant amount (see measure_skew), and
        # searching around the authored instant would read that constant as
        # a live position error every single play. `offset_s` therefore
        # stays exactly what it always was — how far the position is out —
        # and the Director needs no change.
        cal = self.calibration_for(ei)
        d, s, _ = self._scan(bands, wall_t + cal, tol, want, self.step_s)
        rival = float(self.exp.rival[ei])
        if s >= self.floor_for(ei):
            # ... but the position only MOVES over a peak that is better
            # than staying put. Both samplers quantise to the analyzer's
            # 11.6 ms frame grid, so the top of a confirm scan is a
            # plateau, and an anchor over a slow passage can be flat to
            # 0.002 across the whole +-tol window — taking its argmax
            # applies measurement noise as a position correction, and each
            # one drags the next anchor's search with it. Same doctrine as
            # the re-seed's two bars: refusing to move is always cheaper
            # than moving to the wrong place. A real error is not flat
            # (40 ms off costs ~0.015 of score on the same anchor).
            if d != 0.0 and (s - sig_score(
                    want, bands.signature_at(wall_t + cal))) < self.move_min:
                d = 0.0
            return AnchorResult(CONFIRM, anchor_i, a.t, offset_s=d, score=s,
                                rival=rival)
        return AnchorResult(MISS, anchor_i, a.t, offset_s=0.0, score=s,
                            rival=rival)

    def reseed_ready(self, bands: LiveBands, wall_t: float) -> bool:
        """Is there enough audio EITHER SIDE of the believed instant to go
        looking? Running early means the anchor has not happened yet."""
        lo, hi = bands.span
        need = self.reseed_window_s
        return (wall_t - SIG_PRE_S - lo) >= need - 1e-6 \
            and (hi - SIG_POST_S - wall_t) >= need - 1e-6

    def reseed(self, anchor_i: int, bands: LiveBands,
               wall_t: float) -> AnchorResult:
        """Where IS the music? A wide search around the believed instant.

        `reseed=True` on the result means "move the position by offset_s";
        `reseed=False` means the search found nothing it is willing to bet
        the show on, and the position must NOT move."""
        a, ei, want = self._want(anchor_i)
        if want is None:
            return AnchorResult(UNREADY, anchor_i, a.t)
        lo, hi = bands.span
        cal = self.calibration_for(ei)      # same expected peak as confirm()
        centre = wall_t + cal
        half = min(self.reseed_window_s,
                   max(0.0, centre - SIG_PRE_S - lo),
                   max(0.0, hi - SIG_POST_S - centre))
        own_rival = float(self.exp.rival[ei])
        if half < 0.25:
            return AnchorResult(INCONCLUSIVE, anchor_i, a.t, offset_s=0.0,
                                score=-1.0, rival=own_rival, reseed=False)
        d2, s2, riv = self._scan(bands, centre, half, want,
                                 max(self.step_s, 0.02))
        # Two independent bars, and the position moves only over BOTH: the
        # winner must be good enough for this anchor (its own recorded
        # rival + a margin) AND clearly better than the best other place in
        # the live search. Either alone is a coin flip on a plateau.
        floor = max(self.floor_for(ei), own_rival + self.reseed_margin)
        if s2 >= floor and s2 >= riv + self.reseed_margin:
            # refine around the coarse winner at full resolution
            d3, s3, _ = self._scan(bands, centre + d2, 0.05, want, self.step_s)
            return AnchorResult(MISS, anchor_i, a.t, offset_s=d2 + d3,
                                score=s3, rival=riv, reseed=True)
        return AnchorResult(INCONCLUSIVE, anchor_i, a.t, offset_s=0.0,
                            score=s2, rival=riv, reseed=False)

    def evaluate(self, anchor_i: int, bands: LiveBands,
                 wall_t: float) -> AnchorResult:
        """confirm(), then reseed() when it did not confirm. The bench/
        one-shot form; the Director runs the two phases separately because
        they become answerable at different times."""
        res = self.confirm(anchor_i, bands, wall_t)
        if res.outcome != MISS:
            return res
        return self.reseed(anchor_i, bands, wall_t)


# ══════════════════════════════════════════════════════════════════════
# 5. The player (TIMECODE.md section 3)
# ══════════════════════════════════════════════════════════════════════

@dataclass
class FiredCue:
    """One dispatch, for the log, the dashboard and the harnesses."""
    i: int
    t_s: float                   # the AUTHORED instant
    pos: float                   # position when it was dispatched
    wall_t: float                # wall instant the cue was scheduled FOR
    lead_s: float
    label: str
    track: str
    action: str
    ok: bool = True
    detail: str = ""
    reasserted: bool = False

    @property
    def error_s(self) -> float:
        """How far the DISPATCH landed from the authored instant, with the
        transport lead taken back out. This — not the wall clock of the
        call — is what "+-1 frame of its authored instant" means."""
        return (self.pos + self.lead_s) - self.t_s


class TimecodePlayer:
    """Conducts an authored cue list against a position.

    The player owns POLICY only. Every cue is handed to `sink.timecode_
    dispatch(cue, wall_t=..., now=..., pos=...)`, which is the Director:
    the actions themselves are the Director's existing setters and one-shot
    paths, and this class never touches a light.

    Section 3, verbatim: on a position jump nothing fires retroactively; the
    cursor resumes at the next cue >= position; state-type cues are
    re-asserted from the latest one <= position so a mid-song lock lands in
    the right scene. A cue is dispatched EARLY by its own transport lead
    (`Cue.lead_s`) and told the wall instant it is aiming at, so the surface
    that needs 52 ms of Art-Net + lamp response gets it.
    """

    def __init__(self, show: TimecodeShow, sink, *, tick_s: float = 0.01
                 ) -> None:
        self.show = show
        self.sink = sink
        self.tick_s = max(1e-4, float(tick_s))
        self._fired: set = set()         # cue indices already dispatched
        self._holds: dict = {}           # carrier -> release position
        self._pins: set = set()          # state keys this show has taken
        self._pos = -1.0                 # last position advance() saw
        self.log: list = []              # FiredCue, newest last
        self.misses: list = []           # cues refused by the machinery
        self._log_max = int(getattr(cfg, "TIMECODE_LOG_MAX", 512))
        self._max_lead = max([c.lead_s() for c in show.cues] or [0.0])
        self._max_delay = max([c.delay_s for c in show.cues] or [0.0])

    # ── cursor ────────────────────────────────────────────────────────
    #
    # There IS no cursor, deliberately. The window of cues that may fire is
    # derived from the position every tick, and `_fired` is the only memory.
    # A cursor is a second opinion about where we are, and section 3 is a
    # list of ways the position moves out from under one: a late lock, a
    # re-seed, a 20 ms phase nudge backwards over a cue that just fired.
    def reset(self) -> None:
        self._fired.clear()
        self._holds.clear()
        self._pos = -1.0
        self.log.clear()
        self.misses.clear()

    def next_cue(self, pos: float = None):
        p = self._pos if pos is None else pos
        i = self.show.next_index(max(0.0, p))
        return self.show.cues[i] if i < len(self.show.cues) else None

    @property
    def fired_count(self) -> int:
        return len(self._fired)

    def seek(self, pos: float, now: float, *, reassert: bool = True,
             why: str = "") -> list:
        """A position jump: late lock, a re-seed, an operator preview.

        Nothing between the old position and here is fired — a hit whose
        moment has passed is not a hit, it is a mistake with a timestamp.
        The scene, though, is not an event: every state dial gets its latest
        authored value <= pos, so a lock at 2:40 lands in the right look
        instead of whatever the generative show happened to be wearing.

        Re-asserted cues are NOT marked fired: the cue keeps its own
        instant, so a seek BACKWARDS over one still fires it on time.
        """
        self._pos = float(pos)
        out: list = []
        if reassert:
            for c in self.show.state_cues_at(pos):
                out.append(self._dispatch(c, pos, now, reasserted=True))
        nxt = self.next_cue(pos)
        log.info("TIMECODE seek -> %.3f s (%s): next cue %s, %d state cue%s "
                 "re-asserted", pos, why or "jump",
                 nxt.label if nxt else "(end)", len(out),
                 "" if len(out) == 1 else "s")
        return out

    # ── the hot path ──────────────────────────────────────────────────
    def advance(self, pos: float, now: float) -> list:
        """Fire everything due at `pos` (library seconds). Returns the cues
        dispatched this tick (usually none).

        Due means `pos >= t_s - lead`, so a cue is dispatched EARLY by its
        surface's transport lead and lands on the authored millisecond.
        Cues older than that window are never looked at: after a jump they
        are simply gone, which is section 3's whole missed-cue policy.
        """
        self._pos = float(pos)
        out: list = []
        self._release_expired(pos, now)
        half = 0.5 * self.tick_s
        # The scan spans the whole lead window, and does NOT stop at the
        # first cue that is not due: cues are ordered by their authored
        # instant, but they become DUE in order of `t_s - lead`, and an
        # accent 30 ms after a look change is due 22 ms before it.
        lo = self.show.next_index(pos - self._max_lead - self._max_delay
                                  - half)
        hi = self.show.next_index(pos + self._max_lead + half)
        for c in self.show.cues[lo:hi + 1]:
            if c.i in self._fired:
                continue
            # `due_s` is the authored instant less this surface's transport
            # lead PLUS any deliberate ordering delay — v2.0's one-frame
            # deferral of a state cue that shares an instant with an impact
            # (RL-diagnosis §4: the release that landed one tick BEFORE
            # Overthinker's biggest slam and published the generative scene
            # for 10 ms at the most important instant of the show).
            if pos + half < c.due_s:
                continue
            out.append(self._dispatch(c, pos, now))
        out.sort(key=lambda r: (r.t_s, r.i))
        return out

    def _dispatch(self, c: Cue, pos: float, now: float, *,
                  reasserted: bool = False) -> FiredCue:
        lead = c.lead_s()
        wall_t = now + (c.t_s - pos)
        rec = FiredCue(i=c.i, t_s=c.t_s, pos=pos, wall_t=wall_t, lead_s=lead,
                       label=c.label, track=c.track, action=c.action,
                       reasserted=reasserted)
        try:
            ok, detail = self.sink.timecode_dispatch(c, wall_t=wall_t, now=now,
                                                     pos=pos)
        except Exception as e:      # noqa: BLE001 - a bad cue must not stop
            ok, detail = False, "dispatch error: %s" % e     # the show
            log.error("TIMECODE cue %d (%s) raised: %s", c.i, c.label, e)
        rec.ok, rec.detail = bool(ok), str(detail or "")
        if not reasserted:
            self._fired.add(c.i)
        if c.is_state:
            self._pins.add(c.key)
        if c.track == "room" and c.action == "hold" and rec.ok:
            self._holds[str(c.params.get("carrier"))] = c.t_s + c.dur
        if c.track == "room" and c.action == "release":
            self._holds.pop(str(c.params.get("carrier")), None)
        self.log.append(rec)
        del self.log[:-self._log_max]
        if not rec.ok:
            self.misses.append(rec)
            del self.misses[:-self._log_max]
        return rec

    def _release_expired(self, pos: float, now: float) -> None:
        """Momentary carriers: keepalive while held, release at dur. The
        dead-man is still underneath — this is the show being tidy, not the
        safety mechanism."""
        for carrier, end in list(self._holds.items()):
            if pos >= end:
                self._holds.pop(carrier, None)
                self.sink.timecode_hold(carrier, False, now)
            else:
                self.sink.timecode_hold(carrier, True, now)

    def release(self, now: float) -> None:
        """The show is over (or the lock is gone): hand every pin back to
        auto and drop every carrier. A show that ends must leave the room
        exactly as generative as it found it."""
        for carrier in list(self._holds):
            self.sink.timecode_hold(carrier, False, now)
        self._holds.clear()
        if self._pins:
            self.sink.timecode_release_pins(sorted(self._pins), now)
            self._pins.clear()

    # ── bench preview (section 3) ─────────────────────────────────────
    def preview(self, t: float, now: float, *, window_s: float = 0.0) -> list:
        """Show what the room looks like at `t`: the scene as it would have
        been built up to there, plus any one-shot authored within a hair of
        it. Bench tool — it does not move the player's own cursor."""
        window = float(window_s or getattr(cfg, "TIMECODE_PREVIEW_TOL_S", 0.2))
        out = []
        for c in self.show.state_cues_at(t):
            out.append(self._preview_one(c, t, now))
        for c in self.show.cues:
            if c.is_state:
                continue
            if t - window <= c.t_s <= t + window:
                out.append(self._preview_one(c, t, now))
        return out

    def _preview_one(self, c: Cue, t: float, now: float) -> FiredCue:
        rec = FiredCue(i=c.i, t_s=c.t_s, pos=t, wall_t=now, lead_s=0.0,
                       label=c.label, track=c.track, action=c.action)
        try:
            ok, detail = self.sink.timecode_dispatch(c, wall_t=now, now=now,
                                                     pos=t, preview=True)
        except Exception as e:      # noqa: BLE001
            ok, detail = False, "dispatch error: %s" % e
        rec.ok, rec.detail = bool(ok), str(detail or "")
        return rec


# ══════════════════════════════════════════════════════════════════════
# 6. The paper show (TIMECODE.md section 4) + validation report
# ══════════════════════════════════════════════════════════════════════

def known_names() -> dict:
    """The Director's live vocabularies, when they can be imported. Used for
    WARNINGS only: a show file authored against a surface that lands next
    week must still load and still run everything else."""
    out: dict = {}
    try:
        from . import director as d           # noqa: WPS433 - lazy by design
    except Exception:                         # noqa: BLE001
        try:
            import show.director as d         # type: ignore  # noqa: WPS433
        except Exception:                     # noqa: BLE001
            return out
    try:
        out["look"] = set(d.LOOKS)
        out["moment"] = set(d.MOMENT_BARS)
        out["pose"] = set(d.POSE_NAMES)
        out["carrier"] = set(d.MOMENTARY_NAMES)
        out["fixture"] = set(d.JAM_FIXTURES) | {"all", "floor"}
        out["arc"] = set(getattr(d.Director, "_ARC_IDS", ()) or ())
        out["hit"] = set(getattr(d.Director, "_HIT_VARIANTS", ()) or ())
        from . import palettes as pal
        out["palette"] = set(pal.PALETTES)
        out["mover"] = d._mover_names()
        out["laser"] = d._laser_names()
        out["led"] = d._led_names()
    except Exception as e:                    # noqa: BLE001
        log.debug("timecode: registry probe incomplete (%s)", e)
    return out


_PARAM_VOCAB = {
    ("look", "look", "name"): "look",
    ("look", "palette", "name"): "palette",
    ("movers", "program", "name"): "mover",
    ("movers", "pose", "name"): "pose",
    ("lasers", "cue", "name"): "laser",
    ("ceiling", "program", "name"): "led",
    ("moment", "fire", "name"): "moment",
    ("triangle", "moment", "name"): "moment",
    ("accent", "hit", "moment"): "moment",
    ("room", "hold", "carrier"): "carrier",
    ("room", "release", "carrier"): "carrier",
    ("ceremony", "drop", "arc"): "arc",
    ("ceremony", "drop", "hit"): "hit",
}


def validate_file(path, *, build: bool = False,
                  timeline=None) -> tuple:
    """(show, warnings). Raises TimecodeError on anything that would make
    the file unrunnable; everything survivable comes back as a warning."""
    show = load_show(path, expectations="build" if build else "cache")
    warns: list = []
    vocab = known_names()
    for c in show.cues:
        for pkey in c.params:
            kind = _PARAM_VOCAB.get((c.track, c.action, pkey))
            if not kind:
                continue
            name = str(c.params.get(pkey, ""))
            if name in ("", "auto", "none"):
                continue
            known = vocab.get(kind)
            if known and name not in known:
                warns.append("cue %d %r: %s %r is not in this build's registry"
                             % (c.i, c.label, kind, name))
        if c.track == "movers" and c.action == "pose" \
                and str(c.params.get("name")) == "apron":
            warns.append("cue %d %r: pose APRON is refused on an uncalibrated "
                         "rig (CHOREOGRAPHY 8.6 ships it unavailable)"
                         % (c.i, c.label))
        for k in c.params.get("keys", ()) or ():
            known = vocab.get("fixture")
            if known and k not in known:
                warns.append("cue %d %r: fixture key %r unknown"
                             % (c.i, c.label, k))
    # off-grid authoring is a DECISION; say so out loud in the report, and
    # measure it against BOTH rulers: the bar line (is this a dragged
    # downbeat?) and the nearest 16th (is it off the grid at all, or just
    # authored somewhere the bar/beat16 form could have said?).
    sixteenth = show.beat_s / 4.0
    for c in show.cues:
        if not c.off_grid or c.expanded:
            # An EXPANDED step is off-grid by construction (the expander
            # writes every event as `at: {t_s}`), so warning on each one
            # buried the report under 250 lines of noise on the first
            # pattern-authored show. Off-grid authoring is a decision the
            # AUTHOR makes; report it for the cues the author wrote.
            continue
        beats = (c.t_s - show.downbeat0_s) / show.beat_s
        nbar = round(beats / show.beats_per_bar)
        d_bar = (c.t_s - show.t_of(nbar, 0.0)) * 1000.0
        d_16 = (c.t_s - (show.downbeat0_s
                         + round(beats * 4.0) * sixteenth)) * 1000.0
        warns.append("cue %d %r: OFF-GRID at %.3f s (%+.0f ms from bar %d, "
                     "%+.0f ms from the nearest 16th) -- authored to the sound"
                     % (c.i, c.label, c.t_s, d_bar, int(nbar), d_16))
    # the annex cross-check: a show file's grid and anchors are NORMATIVE
    # only because they came from a verified timeline
    if show.profile:
        try:
            from . import profiles as _p
            if show.profile not in _p.PROFILES:
                warns.append("profile %r is not one of this build's genre "
                             "profiles (%s)" % (show.profile,
                                                ", ".join(sorted(_p.PROFILES))))
        except Exception:                     # noqa: BLE001
            pass
    tl = _find_timeline(show) if timeline is None else timeline
    if tl:
        warns.extend(_cross_check_timeline(show, tl))
    else:
        warns.append("no verified timeline annex found beside this show file "
                     "-- grid and anchors could not be cross-checked")
    # ── how much show is generative on a FRESH play (gate blocker 3) ──
    #
    # confirm_n is a per-FILE choice, not a house constant: the hard lock
    # cannot arm before the confirm_n-th anchor has been heard, and every
    # cue before that instant is generative on every single play. That cost
    # is invisible in the cue sheet, so the validator prices it.
    if show.anchors and show.cues:
        arm_t = (float(show.anchors[min(show.confirm_n,
                                        len(show.anchors)) - 1].t)
                 + SIG_POST_S)
        missed = [c for c in show.cues if c.t_s < arm_t]
        share = len(missed) / float(len(show.cues))
        if share > 0.10:
            warns.append("COVERAGE: with confirm_n %d the hard lock cannot "
                         "arm before %.3f s (anchor %d of %d), so %d of %d "
                         "cues (%.0f%%) never fire on a fresh play. Lower "
                         "confirm_n, or author an early anchor PAIR close "
                         "together so %d confirms are cheap."
                         % (show.confirm_n, arm_t, show.confirm_n,
                            len(show.anchors), len(missed), len(show.cues),
                            100.0 * share, show.confirm_n))
    exp = show.expectations
    if exp is not None:
        for i, a in enumerate(show.anchors):
            j = exp.index_of(a.t)
            if j >= 0 and float(exp.rival[j]) > float(
                    getattr(cfg, "TIMECODE_ANCHOR_WEAK_RIVAL", 0.84)):
                warns.append("anchor %d (%.3f s) is AMBIGUOUS in its own "
                             "source (rival %.3f): it can confirm a position "
                             "but will never re-seed one"
                             % (i, a.t, float(exp.rival[j])))
            if j < 0:
                continue
            raw = float(exp.skew_raw[j])
            slope = float(exp.skew_slope[j])
            applied = float(exp.skew[j])
            if abs(raw) > CAL_MAX_S:
                warns.append("anchor %d (%.3f s) has a %+.0f ms live-publish "
                             "skew, past the %.0f ms cap — it is NOT "
                             "calibrated. %s A RE-SEED that lands on it has "
                             "no such threshold and will place the position "
                             "%+.0f ms out. The authored instant is not the "
                             "instant this anchor's own audio marks: "
                             "re-author it, or do not make it the anchor a "
                             "fresh play seeks first."
                             % (i, a.t, raw * 1000.0, CAL_MAX_S * 1000.0,
                                ("Its curve is too flat to move a CONFIRMED "
                                 "position (the move threshold holds it at "
                                 "+0.0 ms)." if slope < cal_min_slope()
                                 else "It will pull a confirmed position that "
                                 "far every play."), raw * 1000.0))
            elif abs(applied) > 0.0:
                warns.append("anchor %d (%.3f s) is attack-sensitive: its "
                             "evidence peaks %+.0f ms off the authored "
                             "instant through the analyzer's publish path "
                             "(slope %.4f). Calibrated in the sidecar — "
                             "nothing to re-author."
                             % (i, a.t, applied * 1000.0, slope))
    else:
        warns.append("no anchor expectations cached -- run `python -m "
                     "show.timecode precompute %s` before the show"
                     % os.path.basename(str(path)))
    # ── v2.0: THE LAW GATE (RL-BRIEF §4.8/§5) ────────────────────────
    #
    # The v1.x validator returned warnings. This one returns a VERDICT:
    # every L1-L16 metric computed on the expanded list, every authored
    # name dry-rendered against a real ZQ03251Laser, with the numbers. A
    # failed row is an error for an exclusive show (the author asked to own
    # the clock, so the author owns the floors too) and a warning for a
    # shared one, where the generative layer is still supplying texture the
    # law's densities were never meant to price.
    report = check_laws(show)
    show.laws = report
    hard = (show.authority == "exclusive"
            and bool(getattr(cfg, "TIMECODE_LAWS_ENFORCE", True)))
    for r in report.rows:
        if r.ok or r.severity == "info":
            continue
        warns.append("%s %s [%s]: %s" % (r.law, r.name,
                                         "FAIL" if (hard and r.severity
                                                    == "error") else "warn",
                                         r.detail))
    return show, warns


def _find_timeline(show: TimecodeShow):
    """The verified annex beside the show file, if the names line up."""
    d = Path(show.path).parent
    stem = _norm_name(Path(show.source_file).stem)
    for cand in sorted(d.glob("*_timeline.json")):
        try:
            with open(cand, "r", encoding="utf-8") as fh:
                tl = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
        if _norm_name(tl.get("song", "")) == _norm_name(show.song) \
                or _norm_name(Path(str(tl.get("source_file", ""))).stem) == stem:
            return tl
    return None


def _cross_check_timeline(show: TimecodeShow, tl: dict) -> list:
    out: list = []
    b = tl.get("bpm") or {}
    tl_bpm = float(b.get("value") or 0.0)
    tl_db0 = float(b.get("downbeat0_s") or 0.0)
    tl_bpb = int(b.get("beats_per_bar") or 4)
    if tl_bpm > 0.0 and abs(tl_bpm - show.bpm) > 0.05:
        out.append("grid.bpm %.4f does not match the verified timeline's "
                   "%.4f" % (show.bpm, tl_bpm))
    if abs(tl_db0 - show.downbeat0_s) > 0.010:
        out.append("grid.downbeat0_s %.4f does not match the verified "
                   "timeline's %.4f" % (show.downbeat0_s, tl_db0))
    if tl_bpb != show.beats_per_bar:
        out.append("grid.beats_per_bar %d does not match the verified "
                   "timeline's %d" % (show.beats_per_bar, tl_bpb))
    fps = [float(f.get("t")) for f in (tl.get("fingerprint_landmarks") or [])
           if isinstance(f, dict) and isinstance(f.get("t"), (int, float))]
    for i, a in enumerate(show.anchors):
        if fps and min(abs(a.t - t) for t in fps) > 0.05:
            out.append("anchor %d (%.3f s) is not one of the timeline's "
                       "verified fingerprint_landmarks" % (i, a.t))
    lms = [float(m.get("t")) for m in (tl.get("landmarks") or [])
           if isinstance(m, dict) and isinstance(m.get("t"), (int, float))]
    if lms:
        for c in show.cues:
            # Same rule as validate_file's own off-grid loop: an EXPANDED
            # step is off-grid by construction (the expander writes every
            # event as `at: {t_s}`), and 256 of these buried the report on
            # the first pattern-authored show. The question "does this
            # off-grid instant trace to a verified landmark" is about the
            # cues the AUTHOR wrote.
            if c.expanded:
                continue
            if c.off_grid and min(abs(c.t_s - t) for t in lms) > 0.25:
                out.append("cue %d %r is authored OFF-GRID at %.3f s but does "
                           "not trace to any verified landmark"
                           % (c.i, c.label, c.t_s))
    return out


def cue_sheet_md(show: TimecodeShow, warns=()) -> str:
    """The show, on paper (TIMECODE.md section 4)."""
    L: list = []
    L.append("# %s — timecode cue sheet" % show.song)
    L.append("")
    L.append("Generated by `python -m show.timecode cuesheet %s`."
             % os.path.basename(show.path))
    L.append("")
    L.append("| | |")
    L.append("|---|---|")
    L.append("| source | `%s` |" % show.source_file)
    L.append("| grid | %.4f BPM, downbeat0 %.4f s, %d beats/bar (constant) |"
             % (show.bpm, show.downbeat0_s, show.beats_per_bar))
    L.append("| bar length | %.4f s |" % show.bar_s)
    L.append("| hard lock | %d anchors, %d consecutive confirms, +-%.0f ms |"
             % (len(show.anchors), show.confirm_n, show.tol_ms))
    L.append("| authority | %s |" % show.authority)
    L.append("| bed | regime %s at %.2f |" % (show.bed_regime, show.bed_level))
    L.append("| cues | %d authored, %d dispatched after expansion |"
             % (len(show.source_cues), len(show.cues)))
    if show.expanded:
        las = sum(1 for e in show.expanded if e.track == "lasers")
        L.append("| expanded events | %d (%d laser, %.0f %%) |"
                 % (len(show.expanded), las,
                    100.0 * las / max(1, len(show.expanded))))
    if show.strobe_budget_s >= 0.0:
        L.append("| strobe budget | %.2f s of authored CH1 gate time |"
                 % show.strobe_budget_s)
    if show.duration_s > 0.0:
        L.append("| duration | %.3f s |" % show.duration_s)
    L.append("")
    if show.sections:
        L.append("## Sections")
        L.append("")
        L.append("| name | kind | rank | from (s) | to (s) | bars |")
        L.append("|---|---|---|---|---|---|")
        for s in show.sections:
            L.append("| %s | %s | %s | %.3f | %.3f | %.1f |"
                     % (s.name, s.kind, s.rank or "", s.t0, s.t1,
                        s.span_s / show.bar_s))
        L.append("")
    L.append("## Anchors")
    L.append("")
    L.append("| # | t (s) | bar | note |")
    L.append("|---|---|---|---|")
    for i, a in enumerate(show.anchors):
        bar, b16 = show.grid_at(a.t)
        L.append("| %d | %.3f | %d.%04.1f | %s |"
                 % (i, a.t, bar, b16, a.note.replace("|", "/")))
    L.append("")
    L.append("## Cues")
    L.append("")
    L.append("| # | t (s) | bar.16th | track | action | label | params |")
    L.append("|---|---|---|---|---|---|---|")
    for c in (show.source_cues or show.cues):
        params = ", ".join("%s=%s" % (k, c.params[k]) for k in sorted(c.params))
        grid = "%d.%04.1f%s" % (int(c.bar), c.beat16, " *" if c.off_grid else "")
        L.append("| %d | %.3f | %s | %s | %s | %s | %s |"
                 % (c.i, c.t_s, grid, c.track, c.action,
                    c.label.replace("|", "/"), params or ""))
    L.append("")
    L.append("`*` = authored OFF-GRID (`at.t_s`): the cue is written to the "
             "SOUND, not the bar line.")
    if getattr(show, "laws", None) is not None:
        L.append("")
        L.append("## The law gate (RL-BRIEF §1, §5)")
        L.append("")
        L.append("```")
        L.append(show.laws.as_text())
        L.append("```")
    if warns:
        L.append("")
        L.append("## Validator notes")
        L.append("")
        for w in warns:
            L.append("- %s" % w)
    L.append("")
    return "\n".join(L)



# ══════════════════════════════════════════════════════════════════════
# 6b. THE LAW GATE  (RL-BRIEF §1 L1-L16, §4.8, §5)
#
# The v1.x validator checked that a name was in a dictionary. The
# diagnosis measured what that misses: 15 of 18 authored laser gestures
# had no renderer at all — `beam_whip` four times, `triple_pop`,
# `scissor_arm`, `sheet_drop`, `laser_dark` — so "the lasers bow out for
# the voice" at 200.48 s was a no-op, and every "whip into the phrase
# turn" was a comment in a JSON file. Root cause 3, verbatim: "only checks
# the name is in the dictionary".
#
# So the validator becomes a GATE. It
#   * DRY-RENDERS every authored name against a real ZQ03251Laser and
#     fails any that moves no byte,
#   * refuses bench-unverified bytes (a note-resolution show authored on
#     a guessed CH5 select is wrong on every one of thousands of cues),
#   * checks same-dimension overlaps and the gate budget, and
#   * computes every L4-L16 metric on the EXPANDED list, reporting
#     PASS/FAIL per law WITH THE NUMBERS.
#
# Rows carry a SCOPE. "list" is computed here from the expansion; "render"
# needs dmx.laser; "wire" needs the full render through the real Director
# and DMXShow with the byte logger, which is eval_show's gate — those rows
# are reported as informational so the show designer sees which promises
# this validator is not the one keeping.
# ══════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class LawRow:
    """One law, one verdict, with the number that decided it."""
    law: str
    name: str
    ok: bool
    detail: str = ""
    scope: str = "list"          # list | render | wire
    severity: str = "error"      # error | warn | info

    def line(self) -> str:
        mark = "PASS" if self.ok else ("FAIL" if self.severity == "error"
                                       else "WARN")
        return "%-4s %-4s %-46s %s" % (mark, self.law, self.name, self.detail)


@dataclass
class LawReport:
    show: str = ""
    rows: tuple = ()

    @property
    def failures(self) -> list:
        return [r for r in self.rows if not r.ok and r.severity == "error"]

    @property
    def warnings(self) -> list:
        return [r for r in self.rows if not r.ok and r.severity == "warn"]

    @property
    def ok(self) -> bool:
        return not self.failures

    def as_json(self) -> dict:
        return {"show": self.show, "ready": self.ok,
                "failed": len(self.failures), "warned": len(self.warnings),
                "rows": [{"law": r.law, "name": r.name, "ok": r.ok,
                          "detail": r.detail, "scope": r.scope,
                          "severity": r.severity} for r in self.rows]}

    def as_text(self) -> str:
        return "\n".join(r.line() for r in self.rows)


class _Laws:
    """One pass of the gate over one loaded show."""

    def __init__(self, show) -> None:
        self.s = show
        self.ev = list(show.expanded)
        self.rows: list = []
        self.four4 = int(show.beats_per_bar) == 4
        self.bar_s = show.bar_s
        self.laser = [e for e in self.ev if e.track == "lasers"
                      and e.kind != "state"]
        # what the DENSITY and PERIODICITY laws count (§5.1)
        self.count_ev = [e for e in self.ev if e.counts]
        self.count_laser = [e for e in self.laser if e.counts]
        # STATEMENTS. `_plain_events` also emits kind="state" rows for
        # `lasers.cue`, and for a v1.x SHARED show that is right: the pinned
        # registry cue IS the statement, and its hold is the diagnosis's own
        # 88-second `ambient_lines`. The one exception is `authored`, which
        # is not a look at all — it is the CONTAINER that plays the schedule,
        # pinned once at bar 0, and the statements underneath it are the
        # `lasers.state` cues. Counting it made L6 measure the hold from the
        # bar-0 pin to the show's first statement and report a 66-bar
        # statement nobody wrote.
        self.states = [e for e in self.ev if e.track == "lasers"
                       and e.kind == "state"
                       and (isinstance(e.value, dict)
                            or str(e.value) != "authored")]
        # the authored cue behind each expanded event — L7b needs to know
        # which ONSET LANE a lane was written against
        self._src = {c.i: c for c in (show.source_cues or ())}
        self._gap_note: list = []

    # ── plumbing ──────────────────────────────────────────────────────
    def row(self, law, name, ok, detail="", scope="list", severity="error"):
        self.rows.append(LawRow(law=law, name=name, ok=bool(ok),
                                detail=str(detail), scope=scope,
                                severity=severity))

    def in_sec(self, sec, events=None):
        lo, hi = sec.t0, sec.t1
        return [e for e in (self.ev if events is None else events)
                if lo - 1e-9 <= e.t_s < hi - 1e-9]

    def bars_of(self, sec) -> float:
        return max(1e-6, sec.span_s / self.bar_s)

    # ── L1 ────────────────────────────────────────────────────────────
    def l1(self) -> None:
        s = self.s
        if s.authority != "exclusive":
            self.row("L1", "authority", True,
                     "authority `shared` — the v1.x contract; the generative "
                     "layer still collaborates", severity="info")
            return
        cer = [c for c in s.source_cues
               if c.track == "ceremony" and c.action == "drop"]
        self.row("L1", "no ceremony.drop under exclusive", not cer,
                 "%d `ceremony.drop` cue(s). RL-diagnosis §6: it is a 2.6 s "
                 "envelope that resets the arc clock on every re-use, "
                 "collapses to the v2 tail on a sustain_locked_only profile, "
                 "and differs between its four variants for half a second. "
                 "The slam is an authored SEQUENCE." % len(cer)
                 if cer else "0 — the slam is authored, not delegated")
        bad = [c for c in s.source_cues
               if c.track == "lasers" and c.action == "cue"
               and str(c.params.get("name")) not in ("off", "authored", "auto")]
        self.row("L1", "laser cue whitelist", not bad,
                 "%d registry cue name(s) authored (%s). Only `off` and "
                 "`authored` are legal: a registry cue is the generative "
                 "vocabulary, and 10 of 14 of them were never authored while "
                 "2 were pinned across whole drops."
                 % (len(bad), ", ".join(sorted({str(c.params.get("name"))
                                                for c in bad}))[:120])
                 if bad else "only off/authored")

    # ── L2 ────────────────────────────────────────────────────────────
    def l2(self) -> None:
        floor = float(getattr(cfg, "TIMECODE_LAW_LASER_SHARE", 0.60))
        worst, worst_name, n = 1.0, "", 0
        for sec in self.s.sections:
            if sec.kind not in ("build",) and not sec.is_drop:
                continue
            evs = self.in_sec(sec, self.count_ev)
            if not evs:
                continue
            n += 1
            share = sum(1 for e in evs if e.is_laser) / float(len(evs))
            if share < worst:
                worst, worst_name = share, sec.name
        if not n:
            self.row("L2", "laser share of build/drop events", True,
                     "no build or drop section declared", severity="warn")
            return
        self.row("L2", "laser share of build/drop events", worst >= floor,
                 "worst section %r at %.0f %% (floor %.0f %%, target 70 %%) — "
                 "the lasers are the rhythm voice and the geometry voice; the "
                 "bed answers notes only as the rhythm echo"
                 % (worst_name, 100.0 * worst, 100.0 * floor))

    # ── L3 ────────────────────────────────────────────────────────────
    def l3(self) -> None:
        s = self.s
        low = [c for c in s.source_cues
               if c.track == "lasers" and c.action == "dim"
               and float(c.params.get("level", 1.0)) < 1.0]
        self.row("L3", "the laser pin is a gate, not a level", not low,
                 "%d `lasers.dim` below 1.0 (at %s). CH1 is BINARY (0/235) "
                 "and dim_lasers is a 0.05 threshold: 0.5 and 1.0 are "
                 "byte-identical on the wire, so a dim authored as a level is "
                 "a level nobody will ever see. Author darkness as a gate "
                 "event or `lit: false`."
                 % (len(low), ", ".join("%.3f s" % c.t_s for c in low[:4]))
                 if low else "0 — pinned at 1.0 for the whole show")
        if s.authority != "exclusive":
            return
        armed = [c for c in s.source_cues if c.track == "lasers"
                 and c.action == "arm" and c.params.get("on") is True]
        pinned = [c for c in s.source_cues if c.track == "lasers"
                  and c.action == "dim" and float(c.params.get("level", 0)) >= 1.0]
        self.row("L3", "arm on + dim 1.0 authored", bool(armed and pinned),
                 "arm=%d dim1.0=%d (both needed at bar 0 — the pin is the "
                 "gate staying open, not a brightness)"
                 % (len(armed), len(pinned)))

    # ── L4 ────────────────────────────────────────────────────────────
    # (laser ev/bar FLOOR, CAP) per meter, all-surface FLOOR, beats-touched
    _L4 = {
        "intro":     ((0.10, 0.50), (0.10, 0.40), 0.5, 0.0),
        "speech":    ((0.10, 0.50), (0.10, 0.40), 0.5, 0.0),
        "ambient":   ((0.10, 0.50), (0.10, 0.40), 0.5, 0.0),
        "groove":    ((1.00, 4.00), (0.75, 3.00), 2.0, 0.25),
        "verse":     ((1.00, 4.00), (0.75, 3.00), 2.0, 0.25),
        "breakdown": ((0.25, 1.00), (0.20, 0.80), 1.0, 0.0),
        "build":     ((2.00, 99.0), (1.50, 99.0), 3.0, 0.40),
        "drop":      ((6.00, 12.0), (4.00, 9.00), 8.0, 0.90),
        "drop_body": ((6.00, 12.0), (4.00, 9.00), 8.0, 0.90),
        "fill":      ((8.00, 99.0), (6.00, 99.0), 10.0, 1.00),
        "outro":     ((0.00, 0.10), (0.00, 0.10), 0.3, 0.0),
        "void":      ((0.00, 99.0), (0.00, 99.0), 0.0, 0.0),
    }

    def l4(self) -> None:
        if not self.s.sections:
            self.row("L4", "density floors by section", False,
                     "the show declares no `sections`, so no density floor "
                     "can be metered — RL-BRIEF L4 is a per-section table and "
                     "a show that cannot be bucketed cannot be gated",
                     severity="warn")
            return
        bad, worst = [], []
        for sec in self.s.sections:
            spec = self._L4.get(sec.kind)
            if spec is None:
                continue
            (f44, c44), (f34, c34), all_floor, touched_floor = spec
            floor, cap = (f44, c44) if self.four4 else (f34, c34)
            bars = self.bars_of(sec)
            evs = self.in_sec(sec, self.count_ev)
            las = [e for e in evs if e.is_laser]
            lpb, apb = len(las) / bars, len(evs) / bars
            note = ("%s[%s] %.2f laser/bar (floor %.2f cap %.2f), %.2f "
                    "all/bar (floor %.2f) over %.1f bars"
                    % (sec.name, sec.kind, lpb, floor, cap, apb, all_floor,
                       bars))
            if lpb < floor or lpb > cap or apb < all_floor:
                bad.append(note)
            worst.append(note)
            if touched_floor > 0.0:
                beats = max(1, int(round(bars * self.s.beats_per_bar)))
                hit = {int((e.t_s - sec.t0) / self.s.beat_s) for e in evs}
                frac = len(hit) / float(beats)
                if frac < touched_floor:
                    bad.append("%s beats touched %.0f %% (floor %.0f %%)"
                               % (sec.name, 100.0 * frac,
                                  100.0 * touched_floor))
        self.row("L4", "density floors and caps by section", not bad,
                 ("%d row(s) out of band: %s" % (len(bad), " · ".join(bad[:4])))
                 if bad else ("%d section(s) inside the table"
                              % len(worst)))
        self._l4_impact()

    def _l4_impact(self) -> None:
        """The impact bar is the one the diagnosis measured at 0-1 events
        against a floor of 10. It gets its own row."""
        drops = [s for s in self.s.sections if s.is_drop and s.kind == "drop"]
        if not drops:
            return
        floor_l = 10 if self.four4 else 8
        bad = []
        for sec in drops:
            # 4/4: bar 1. 3/4: bar 1 + beat 1 of bar 2 (the accent is on
            # beat 1 there, so the stab lands in the next bar).
            span = self.bar_s * (1.0 if self.four4
                                 else 1.0 + 1.0 / self.s.beats_per_bar)
            evs = [e for e in self.count_ev
                   if sec.t0 - 1e-9 <= e.t_s < sec.t0 + span]
            las = [e for e in evs if e.is_laser]
            surfaces = {e.track for e in evs}
            if len(las) < floor_l or len(evs) < 16 or len(surfaces) < 4:
                bad.append("%s: %d laser (floor %d), %d all on %d surface(s) "
                           "(floor 16 on 4)" % (sec.name, len(las), floor_l,
                                                len(evs), len(surfaces)))
        self.row("L4", "the impact bar", not bad,
                 (" · ".join(bad) + " — the diagnosis measured 0-1 laser "
                  "events and 2 all-surface events in this bar; a coordinated "
                  "slam is a SEQUENCE")
                 if bad else "every drop's bar 1 clears %d laser / 16 "
                             "all-surface on >= 4 surfaces" % floor_l)

    # ── L5 ────────────────────────────────────────────────────────────
    def l5(self) -> None:
        clash = []
        for sec, table in (self.s.lane_map or {}).items():
            seen = {}
            for lane, dim in (table or {}).items():
                if dim in seen:
                    clash.append("%s: %s and %s both -> %s"
                                 % (sec, seen[dim], lane, dim))
                seen[dim] = lane
        self.row("L5", "one lane per dimension per section", not clash,
                 " · ".join(clash) if clash else
                 "%d section table(s), no two lanes on one dimension"
                 % len(self.s.lane_map or {}))
        self._l5_onsets()

    def _l5_onsets(self) -> None:
        lanes = self.s.lanes or {}
        want = [t for k in ("kick", "snare", "wub")
                for t in (lanes.get(k) or [])
                if isinstance(t, (int, float))]
        drops = [s for s in self.s.sections if s.is_drop]
        want = [t for t in want if any(d.covers(t) for d in drops)]
        if not want:
            self.row("L5", "transcribed onsets answered", True,
                     "no kick/snare/wub lanes in the annex for the drop "
                     "sections — the onset floor cannot be measured until "
                     "tools/transcribe_lanes.py has run", scope="list",
                     severity="warn")
            return
        tol = self.s.beat_s / 8.0        # +-1/32
        times = sorted(e.t_s for e in self.count_laser)
        hit = 0
        for t in want:
            j = bisect.bisect_left(times, t - tol)
            if j < len(times) and abs(times[j] - t) <= tol:
                hit += 1
        frac = hit / float(len(want))
        floor = float(getattr(cfg, "TIMECODE_LAW_ONSET_ANSWER", 0.90))
        self.row("L5", "transcribed onsets answered (+-1/32)", frac >= floor,
                 "%d of %d kick+snare+wub onsets inside drops have a laser "
                 "event within %.0f ms (%.0f %%, floor %.0f %%)"
                 % (hit, len(want), tol * 1000.0, 100.0 * frac, 100.0 * floor))

    # ── L6 ────────────────────────────────────────────────────────────
    def l6(self) -> None:
        st = sorted(self.states, key=lambda e: e.t_s)
        end = self.s.end_s
        drops = [s for s in self.s.sections if s.is_drop]
        worst_hold, worst_at = 0.0, -1.0
        for i, e in enumerate(st):
            nxt = st[i + 1].t_s if i + 1 < len(st) else end
            hold = (nxt - e.t_s) / self.bar_s
            if hold > worst_hold:
                worst_hold, worst_at = hold, e.t_s
        cap_any = float(getattr(cfg, "TIMECODE_LAW_STATEMENT_BARS", 16.0))
        cap_drop = float(getattr(cfg, "TIMECODE_LAW_STATEMENT_DROP_BARS", 8.0))
        in_drop = any(d.covers(worst_at) for d in drops)
        cap = cap_drop if in_drop else cap_any
        self.row("L6", "longest laser statement hold", worst_hold <= cap,
                 "%.1f bars at %.3f s (cap %.0f %s). The diagnosis: one "
                 "horizontal line pinned at bar 10 and held 88 s across two "
                 "drops, because nobody wrote the release."
                 % (worst_hold, worst_at, cap,
                    "inside a drop" if in_drop else "outside a drop"))
        floor = 4 if self.four4 else 3
        bad = []
        for sec in drops:
            n = len([e for e in st if sec.covers(e.t_s)])
            if n < floor:
                bad.append("%s: %d statement change(s), floor %d"
                           % (sec.name, n, floor))
        self.row("L6", "statement changes per drop", not bad,
                 " · ".join(bad) if bad else
                 "every drop clears %d (today's shows author 0)" % floor)
        gbad = []
        for sec in drops:
            g = [e for e in self.in_sec(sec, self.count_laser)
                 if e.source == "gesture"]
            bars = self.bars_of(sec)
            for w0 in range(0, max(1, int(bars)), 8):
                lo = sec.t0 + w0 * self.bar_s
                hi = min(sec.t1, lo + 8 * self.bar_s)
                if hi - lo < 4.0 * self.bar_s:
                    continue
                n = len({round(e.t_s, 3) for e in g if lo <= e.t_s < hi})
                if n < 3:
                    gbad.append("%s bars %d-%d: %d gesture instant(s), floor 3"
                                % (sec.name, w0, w0 + 8, n))
        self.row("L6", "gestures per 8-bar drop window", not gbad,
                 " · ".join(gbad[:3]) if gbad else
                 "every 8-bar drop window carries >= 3")

    # ── L7 ────────────────────────────────────────────────────────────
    def l7(self) -> None:
        ent_floor = float(getattr(cfg, "TIMECODE_LAW_ENTROPY_44" if self.four4
                                  else "TIMECODE_LAW_ENTROPY_34", 0.75))
        slots_floor = int(getattr(cfg, "TIMECODE_LAW_SLOTS_44" if self.four4
                                  else "TIMECODE_LAW_SLOTS_34", 8))
        share_cap = float(getattr(cfg, "TIMECODE_LAW_SLOT_SHARE", 0.25))
        gap_cap = float(getattr(cfg, "TIMECODE_LAW_GAP_SHARE", 0.35))
        gap_vals = int(getattr(cfg, "TIMECODE_LAW_GAP_VALUES", 4))
        run_cap = int(getattr(cfg, "TIMECODE_LAW_REPEAT_RUN", 2))
        nslots = self.s.steps_per_bar
        bad_a, bad_b, bad_c, bad_e = [], [], [], []
        windows = 0
        for sec in self.s.sections:
            if sec.kind != "build" and not sec.is_drop:
                continue
            bars = self.bars_of(sec)
            for w0 in range(0, max(1, int(round(bars))), 8):
                lo = sec.t0 + w0 * self.bar_s
                hi = min(sec.t1, lo + 8 * self.bar_s)
                # RL-BRIEF evaluates L7 "per 8-bar window". A window with
                # only a bar or two in it is not a periodicity measurement,
                # it is a small sample, and failing a show on one would be
                # the gate inventing a fault.
                if hi - lo < 4.0 * self.bar_s or len(evs := [
                        e for e in self.count_laser if lo <= e.t_s < hi]) < 12:
                    continue
                windows += 1
                tag = "%s[%d-%d]" % (sec.name, w0, w0 + 8)
                # (a) subdivision distribution
                hist = {}
                for e in evs:
                    hist[e.slot] = hist.get(e.slot, 0) + 1
                tot = float(len(evs))
                ent = -sum((n / tot) * math.log(n / tot) for n in hist.values())
                ent /= math.log(nslots)
                top = max(hist.values()) / tot
                if ent < ent_floor or top > share_cap or len(hist) < slots_floor:
                    bad_a.append("%s entropy %.2f (floor %.2f), top slot "
                                 "%.0f %% (cap %.0f %%), %d slot(s) (floor %d)"
                                 % (tag, ent, ent_floor, 100.0 * top,
                                    100.0 * share_cap, len(hist), slots_floor))
                # (b) gap histogram — PER LANE, against the music each lane
                #     answers. See _l7_gap_rows for the re-pricing and its
                #     arithmetic reason.
                bad_b.extend(self._l7_gap_rows(evs, lo, hi, tag))
                bad_e.extend(self._l7_lane_echo(evs, tag))
                # (c) identical consecutive bar vectors
                vecs = {}
                for e in evs:
                    b = int((e.t_s - sec.t0) / self.bar_s)
                    vecs.setdefault(b, set()).add((e.dim, e.slot,
                                                   str(e.value)[:12]))
                keys = sorted(vecs)
                run, worst_run = 1, 1
                for i in range(1, len(keys)):
                    if vecs[keys[i]] == vecs[keys[i - 1]] and vecs[keys[i]]:
                        run += 1
                    else:
                        run = 1
                    worst_run = max(worst_run, run)
                if worst_run > run_cap:
                    bad_c.append("%s %d identical consecutive bar(s) (cap %d "
                                 "— AAB, then A')" % (tag, worst_run, run_cap))
        if not windows:
            self.row("L7", "anti-periodicity (8-bar windows)", True,
                     "no build/drop window carries enough laser events to "
                     "measure", severity="warn")
            return
        self.row("L7a", "subdivision entropy / slot spread", not bad_a,
                 " · ".join(bad_a[:3]) if bad_a else
                 "%d window(s) clear entropy %.2f, top-slot %.0f %%, %d slots"
                 % (windows, ent_floor, 100.0 * share_cap, slots_floor))
        self.row("L7b", "gap histogram per lane, against the music's own",
                 not bad_b,
                 " · ".join(bad_b[:3]) if bad_b else
                 "%d window(s): every onset-derived lane is inside its own "
                 "source lane's modal gap + %.0f %%, and the bar-grid lanes "
                 "clear %.0f %% / %d values"
                 % (windows, 100.0 * float(getattr(
                     cfg, "TIMECODE_LAW_GAP_EXCESS", 0.10)),
                    100.0 * gap_cap, gap_vals))
        self.row("L7b2", "no two lanes running one rhythm", not bad_e,
                 " · ".join(bad_e[:3]) if bad_e else
                 "no two lanes with different sources share their instants")
        if self._gap_note:
            # The pre-v2.0 row, kept as a NUMBER and not as a gate: on music
            # at ~18.6 onsets/bar it measures the music's density, not the
            # show's periodicity (see _l7_gap_rows).
            self.row("L7b", "merged-timeline modal gap (informational)", True,
                     " · ".join(self._gap_note[:3]), severity="warn")
        self.row("L7c", "max identical bar run", not bad_c,
                 " · ".join(bad_c[:3]) if bad_c else
                 "no window repeats a bar more than %d times" % run_cap)
        self._l7_odd()

    # ── L7b, RE-PRICED (engine_integration.json open issue 2) ─────────
    #
    # L7b was written as: inter-event gaps on the MERGED laser timeline,
    # quantised to 1/16; the modal gap holds <= 35 % of gaps. The
    # integrator proved that row and L5 (>= 90 % of transcribed onsets
    # answered within +-1/32) are arithmetically unsatisfiable together on
    # Overthinker's drops, which carry 18.6 onsets/bar:
    #
    #   the MINIMUM point cover of the drop's own onsets is 74 points over
    #   8 bars (9.11/bar) for 100 % coverage, and its gap histogram is
    #   {1: 48, 2: 15, 3: 6, 4: 3, 6: 1} -> a 66 % modal gap. That is a
    #   LOWER BOUND for any event set that answers this music: the onsets
    #   themselves cluster a sixteenth apart, so anything landing on them
    #   inherits the distribution. With integer gaps >= 1 and mean gap m
    #   sixteenths, p(gap == 1) >= 2 - m; the density L5 needs (~11/bar)
    #   puts m ~ 1.37, forcing p(gap == 1) >= 0.63. A 35 % cap therefore
    #   implies <= 9.7 distinct laser instants per bar — below what L5
    #   needs. Measured: the probe's best periodic configuration inside the
    #   L4 cap reaches 92.6 % coverage at a 74 % modal gap; the best that
    #   clears 35 % reaches 67.8 % coverage, 22 points under the L5 floor.
    #
    # L5 is the point of the rebuild ("every single beat, every note"), so
    # the CAP is what was wrong. The merged 1/16 row was measuring the
    # MUSIC's density. What L7 exists to catch is periodicity the music
    # does NOT have — a generator's metronome — and that is measured per
    # LANE, against the lane's own source:
    #
    #   * a lane authored on an onset grid (`grid: {onsets: X}`) is
    #     measured on its own instants, at its own quantise, against lane
    #     X's onset histogram inside the same window. Its modal gap may
    #     exceed the source's by at most TIMECODE_LAW_GAP_EXCESS, and it
    #     may never carry fewer distinct gap values than its source (down
    #     to the configured floor). A size lane following the wubs is
    #     ALLOWED to mirror the wub rhythm — that is the lane doing its
    #     job. What it may not do is be MORE regular than the bass.
    #   * every other lane — bar-grid patterns, gestures, hand-authored
    #     steps — is merged and measured exactly as before: 35 % modal,
    #     >= 4 distinct values, at 1/16. A show with no transcription
    #     annex therefore runs the v1.x law verbatim.
    #   * L7b2 adds the tell the merged row could never see: two lanes
    #     whose instants are the SAME rhythm while answering different
    #     sources.
    #
    # L7a (entropy / slot spread) and L7c (identical bar vectors, repeat
    # runs) are untouched and stay the anti-generator guards.
    def _lane_source(self, e) -> tuple:
        """(the onset lane this event's cue was authored against, the
        quantise it was authored at). '' when the cue is on the bar grid."""
        c = self._src.get(e.src)
        g = (c.params or {}).get("grid") if c is not None else None
        if c is not None and c.action == "step"                 and (c.params or {}).get("onsets"):
            # a hand-written step that DECLARES the lane it was authored on
            # (the generator's derived ticks) is priced with that lane
            return str(c.params["onsets"]), int(getattr(
                cfg, "TIMECODE_LANE_QUANTIZE", 32) or 32)
        if isinstance(g, dict):
            qz = int(g.get("quantize", getattr(cfg, "TIMECODE_LANE_QUANTIZE",
                                               32)) or 32)
            return str(g.get("onsets", "") or ""), max(1, qz)
        if isinstance(g, (int, float)) and not isinstance(g, bool) \
                and int(g) > 0:
            return "", int(g)
        return "", int(self.s.steps_per_bar)

    @staticmethod
    def _gap_hist(times, q: float) -> dict:
        ts = sorted({round(float(t), 4) for t in times})
        h = {}
        for i in range(1, len(ts)):
            k = max(1, int(round((ts[i] - ts[i - 1]) / max(1e-9, q))))
            h[k] = h.get(k, 0) + 1
        return h

    @staticmethod
    def _modal(h: dict) -> float:
        return (max(h.values()) / float(sum(h.values()))) if h else 0.0

    def _l7_gap_rows(self, evs, lo: float, hi: float, tag: str) -> list:
        cap0 = float(getattr(cfg, "TIMECODE_LAW_GAP_SHARE", 0.35))
        vals0 = int(getattr(cfg, "TIMECODE_LAW_GAP_VALUES", 4))
        excess = float(getattr(cfg, "TIMECODE_LAW_GAP_EXCESS", 0.10))
        lane_min = int(getattr(cfg, "TIMECODE_LAW_GAP_LANE_MIN", 6))
        lanes = self.s.lanes or {}
        bad = []
        # the pre-v2.0 number, reported and not gated
        merged = self._gap_hist([e.t_s for e in evs], self.s.sixteenth_s)
        self._gap_note.append(
            "%s %.0f %% over %d distinct value(s) on the merged 1/16 "
            "timeline (the pre-v2.0 row; on onset-derived music this "
            "measures the MUSIC's density — L7b now prices each lane "
            "against its own source)"
            % (tag, 100.0 * self._modal(merged), len(merged)))
        onset_lanes, grid_evs = {}, []
        for e in evs:
            nm, qz = self._lane_source(e)
            if nm:
                onset_lanes.setdefault((e.dim, nm, qz), []).append(e)
            else:
                grid_evs.append(e)
        for (dim, nm, qz), es in sorted(onset_lanes.items()):
            if len(es) < lane_min:
                grid_evs.extend(es)     # too few instants to be a rhythm
                continue
            q = self.bar_s / float(max(1, qz))
            h = self._gap_hist([e.t_s for e in es], q)
            ref = [t for t in (lanes.get(nm) or ())
                   if isinstance(t, (int, float)) and lo <= t < hi]
            hr = self._gap_hist(ref, q)
            cap = max(cap0, min(1.0, self._modal(hr) + excess))
            floor = min(vals0, len(hr)) if hr else vals0
            m = self._modal(h)
            if m > cap + 1e-9 or len(h) < floor:
                bad.append(
                    "%s lane %s<-%s modal gap %.0f %% (cap %.0f %% = the %s "
                    "onsets' own %.0f %% + %.0f %%), %d distinct value(s) "
                    "(floor %d)"
                    % (tag, dim, nm, 100.0 * m, 100.0 * cap, nm,
                       100.0 * self._modal(hr), 100.0 * excess, len(h), floor))
        # the residual: everything the author placed on the bar grid
        if len(grid_evs) >= max(8, vals0 + 1):
            h = self._gap_hist([e.t_s for e in grid_evs], self.s.sixteenth_s)
            m = self._modal(h)
            if m > cap0 + 1e-9 or len(h) < vals0:
                bad.append("%s bar-grid lanes modal gap %.0f %% (cap %.0f %%),"
                           " %d distinct value(s) (floor %d)"
                           % (tag, 100.0 * m, 100.0 * cap0, len(h), vals0))
        return bad

    def _l7_lane_echo(self, evs, tag: str) -> list:
        """Two lanes answering different things on identical instants — the
        generator tell the merged histogram could never see, because it
        merged exactly the lanes that would have shown it."""
        thr = float(getattr(cfg, "TIMECODE_LAW_LANE_ECHO", 0.90))
        lane_min = int(getattr(cfg, "TIMECODE_LAW_GAP_LANE_MIN", 6))
        by = {}
        for e in evs:
            nm, qz = self._lane_source(e)
            row = by.setdefault(e.dim, {"src": set(), "qz": 16, "t": []})
            row["src"].add(nm)
            row["qz"] = max(row["qz"], qz)
            row["t"].append(e.t_s)
        dims = sorted(d for d, r in by.items() if len(r["t"]) >= lane_min)
        bad = []
        for i, a in enumerate(dims):
            for b in dims[i + 1:]:
                ra, rb = by[a], by[b]
                sa = {x for x in ra["src"] if x}
                sb = {x for x in rb["src"] if x}
                if sa and sb and sa == sb:
                    continue     # two lanes following the SAME onset lane
                q = self.bar_s / float(max(1, ra["qz"], rb["qz"]))
                ka = {int(round(t / q)) for t in ra["t"]}
                kb = {int(round(t / q)) for t in rb["t"]}
                union = len(ka | kb)
                if not union:
                    continue
                jac = len(ka & kb) / float(union)
                if jac >= thr:
                    bad.append("%s lanes %s and %s share %.0f %% of their "
                               "instants (cap %.0f %%) while answering %s and "
                               "%s — one rhythm wearing two dimensions"
                               % (tag, a, b, 100.0 * jac, 100.0 * thr,
                                  "/".join(sorted(sa)) or "the bar grid",
                                  "/".join(sorted(sb)) or "the bar grid"))
        return bad

    def _l7_odd(self) -> None:
        """(d) every drop runs at least one lane on a cycle coprime with the
        bar, so the composite repeats only every 12 beats."""
        bad = []
        for sec in [s for s in self.s.sections if s.is_drop]:
            found = False
            for c in self.s.source_cues:
                if c.action != "pattern" or not sec.covers(c.t_s):
                    continue
                k = int(((c.params.get("vary") or {}).get("cycle_beats", 0))
                        or 0)
                reps = int(c.params.get("repeat", 1) or 1)
                # a re-phase that never gets a second repetition to re-phase
                # is a parameter, not a rhythm
                if k > 0 and reps > 1 \
                        and math.gcd(k, int(self.s.beats_per_bar)) == 1:
                    found = True
                    break
            if not found:
                bad.append(sec.name)
        self.row("L7d", "odd-cycle lane per drop", not bad,
                 ("no REPEATING lane on a cycle coprime with the bar in: %s — "
                  "without one the eye predicts the composite after two bars "
                  "(`vary.cycle_beats` needs `repeat` > 1 to re-phase "
                  "anything)" % ", ".join(bad))
                 if bad else "every drop runs one")

    # ── L8 ────────────────────────────────────────────────────────────
    def l8(self) -> None:
        cap = float(getattr(cfg, "TIMECODE_LAW_DARK_CAP", 0.15))
        bad, rests = [], []
        for sec in [s for s in self.s.sections if s.is_drop]:
            # How much of the drop the beams are actually OUT. A gate BURST
            # is 50 % duty, so it is dark for half its length, not all of
            # it; and one unit dark while the other plays (G11 solo) is
            # half the room's darkness, not all of it. Pricing either at
            # face value makes an author choose between the brief's own
            # punctuation and the brief's own cap.
            dark = sum(e.dur_s * (0.5 if str(e.value) == "burst" else 1.0)
                       * (1.0 if e.unit in ("both", "alt") else 0.5)
                       for e in self.in_sec(sec, self.laser) if e.is_dark)
            frac = dark / max(1e-6, sec.span_s)
            if frac > cap:
                bad.append("%s dark %.0f %% (cap %.0f %%) — rest is "
                           "punctuation, not absence"
                           % (sec.name, 100.0 * frac, 100.0 * cap))
            # >= 1 laser rest of >= 1/8 per 2 bars
            eighth = self.s.beat_s / 2.0
            n_needed = int(self.bars_of(sec) // 2)
            n_have = len([e for e in self.in_sec(sec, self.laser)
                          if e.is_dark and e.dur_s >= eighth - 1e-6])
            if n_needed and n_have < n_needed:
                rests.append("%s: %d rest(s) of >= 1/8, needs %d (one per 2 "
                             "bars)" % (sec.name, n_have, n_needed))
        self.row("L8", "laser-dark share inside drops", not bad,
                 " · ".join(bad) if bad else "every drop inside the %.0f %% "
                 "cap" % (100.0 * cap))
        self.row("L8", "laser rests (>= 1/8 per 2 bars)", not rests,
                 " · ".join(rests[:3]) if rests else "every drop clears it")
        self._l8_void()
        self._l8_pattern_dark()

    def _l8_void(self) -> None:
        """A VOID — every surface dark — before every impact, >= 1/8 and
        <= 2 beats, or exactly the music's own gap."""
        impacts = sorted({round(e.t_s, 4) for e in self.ev
                          if e.kind == "gesture" and e.dim == "lit"
                          and float(e.value or 0.0) >= 1.0}
                         | {round(c.t_s, 4) for c in self.s.source_cues
                            if c.impact})
        if not impacts:
            return
        eighth, two_beats = self.s.beat_s / 2.0, 2.0 * self.s.beat_s
        bad = []
        for t in impacts:
            # the void is authored as darkness that ENDS at the impact
            dark = [e for e in self.laser if e.is_dark
                    and e.t_s < t + 1e-6 and e.t_s + e.dur_s >= t - 0.030]
            span = max([e.dur_s for e in dark] or [0.0])
            if span < eighth - 1e-6:
                bad.append("%.3f s: void %.0f ms (floor %.0f ms)"
                           % (t, span * 1000.0, eighth * 1000.0))
            elif span > two_beats + 1e-6:
                bad.append("%.3f s: void %.0f ms (cap %.0f ms)"
                           % (t, span * 1000.0, two_beats * 1000.0))
        self.row("L8", "void before every impact", not bad,
                 (" · ".join(bad[:4]) + " — the contrast IS the void; a hit "
                  "out of a lit room is a hit nobody sees arrive")
                 if bad else "%d impact(s), each preceded by 1/8..2 beats of "
                             "dark" % len(impacts))

    def _l8_pattern_dark(self) -> None:
        """Every CH4/CH5 CHANGE sits inside a gate-dark window of >= 1 beat
        until the bench's pattern-switch glitch test passes.

        Two things are deliberately not flagged. A state cue that RESTATES
        the pattern it already had changes no byte, so there is nothing to
        tear; and a change made while the beam is already out is hidden by
        construction — the whole point of the rule is that the switch is not
        visible, and `lit: false` is the cheapest way to arrange that.
        """
        changes, cur, lit = [], None, False
        # Once the bench has verified the mid-scan switch (capability
        # `pattern_chop`), a change that stays inside ONE extent class is
        # exactly the chop it verified clean to 1/16 and may happen in the
        # light - that is what makes per-note shape switching a tick
        # primitive. A CROSS-class change (fan -> line) still snaps CH8 and
        # CH14 in the same frame and still hides in the dark.
        chop_ok = laser_capability("pattern_chop")
        same_class = 0
        for e in sorted([e for e in self.laser if e.dim == "pattern"]
                        + [e for e in self.states
                           if isinstance(e.value, dict)],
                        key=lambda e: e.t_s):
            if e.dim == "pattern":
                new, new_lit = str(e.value), lit
            else:
                if "pattern" not in e.value and "lit" not in e.value:
                    continue
                new = str(e.value.get("pattern", cur))
                new_lit = bool(e.value.get("lit", lit))
            if new != cur and cur is not None and lit:
                c0, c1 = laser_pattern_class(cur), laser_pattern_class(new)
                if chop_ok and c0 and c0 == c1:
                    same_class += 1
                else:
                    changes.append(e)
            cur, lit = new, new_lit
        if not changes:
            self.row("L8", "pattern changes hide in the dark", True,
                     ("no cross-class CH4/CH5 change happens with the beam "
                      "lit (%d same-class switch(es) in the light - the "
                      "bench-verified chop)" % same_class)
                     if same_class else
                     "no CH4/CH5 change happens with the beam lit")
            return
        need = self.s.beat_s
        bad = []
        for e in changes:
            covered = any(d.is_dark and d.t_s <= e.t_s <= d.t_s + d.dur_s
                          and d.dur_s >= need - 1e-6 for d in self.laser)
            if not covered:
                bad.append("%.3f s" % e.t_s)
        self.row("L8", "pattern changes hide in the dark", not bad,
                 ("%d CH4/CH5 change(s) outside a >= 1 beat dark window (%s). "
                  "%s"
                  % (len(bad), ", ".join(bad[:4]),
                     "A cross-class switch (fan -> line) snaps CH8 and CH14 "
                     "in the same frame; it hides in the dark even with the "
                     "chop verified." if chop_ok else
                     "The clone's mid-scan switch behaviour is UNMEASURED "
                     "(RL-fixture-envelope §8.3 item 2): until the bench "
                     "runs, a pattern chop in the light may tear."))
                 if bad else "%d cross-class change(s), all behind a dark "
                             "window; %d same-class switch(es) in the light "
                             "(the bench-verified chop)"
                             % (len(changes), same_class))

    # ── L9 ────────────────────────────────────────────────────────────
    def l9(self) -> None:
        cols = [e for e in self.laser if e.dim == "color"]
        white = [e for e in cols if str(e.value) == "white"]
        cap_s = 4 * frame_s()
        long_white = [e for e in white if e.dur_s > cap_s + 1e-6]
        self.row("L9", "white is an accent (<= 4 frames)", not long_white,
                 ("%d white event(s) longer than %.0f ms (worst %.0f ms) — "
                  "white is the brightest state the fixture has and the one "
                  "the impact spends; held, it is just a bright room"
                  % (len(long_white), cap_s * 1000.0,
                     1000.0 * max(e.dur_s for e in long_white)))
                 if long_white else "%d white event(s), none over 4 frames"
                                    % len(white))
        # At most two distinct hues ACROSS BOTH UNITS at any instant. The
        # hue in force on a unit is the latest thing that set it: a colour
        # excursion while it lasts, otherwise the unit's statement. An
        # accent colour REPLACES the statement's — that is what an accent
        # is — so the impact white is one hue, not a third.
        edges = sorted({round(e.t_s, 4) for e in cols}
                       | {round(e.t_s, 4) for e in self.states})
        worst, worst_t = 0, -1.0
        for t in edges:
            live = set()
            for u in ("L", "R"):
                exc = [e for e in cols
                       if e.t_s <= t < e.t_s + max(e.dur_s, 1e-6)
                       and (e.unit == u or e.unit in ("both", "alt"))]
                if exc:
                    live.add(str(max(exc, key=lambda e: e.t_s).value))
                    continue
                st = [s for s in self.states
                      if s.t_s <= t and isinstance(s.value, dict)
                      and s.value.get("color")
                      and (s.unit == u or s.unit in ("both", "alt"))]
                if st:
                    live.add(str(max(st, key=lambda s: s.t_s).value["color"]))
            live.discard("None")
            if len(live) > worst:
                worst, worst_t = len(live), t
        self.row("L9", "at most two hues at any instant", worst <= 2,
                 "worst %d distinct hue(s) at %.3f s (cap 2; a segment bank "
                 "counts as one gradient)" % (worst, worst_t))

    # ── L10 ───────────────────────────────────────────────────────────
    def l10(self) -> None:
        syms = [e for e in self.states if isinstance(e.value, dict)
                and e.value.get("symmetry")]
        syms += [e for e in self.laser if e.dim == "symmetry"]
        drops = [s for s in self.s.sections if s.is_drop]
        bad = []
        for sec in drops:
            n = len([e for e in syms if sec.covers(e.t_s)])
            if not 2 <= n <= 4:
                bad.append("%s: %d symmetry change(s), the band is 2-4"
                           % (sec.name, n))
        self.row("L10", "symmetry changes per drop", not bad,
                 " · ".join(bad[:4]) if bad else
                 "%d drop(s), each inside 2-4" % len(drops))

    # ── L11 + L14: the DRY RENDER ─────────────────────────────────────
    def l11(self) -> None:
        if not getattr(cfg, "TIMECODE_DRY_RENDER", True):
            self.row("L11", "every event renders bytes", True,
                     "dry render disabled by config", scope="render",
                     severity="warn")
            return
        try:
            probe = _RenderProbe(self.s)
        except Exception as e:                        # noqa: BLE001
            self.row("L11", "every event renders bytes", True,
                     "dmx.laser could not be imported here (%s) — the byte "
                     "proof is the gate's" % e, scope="render", severity="warn")
            return
        dead, unverified, extent, mute = probe.run(self.ev, self.states)
        self.row("L11", "no-op events (restate what is already on the wire)",
                 not mute,
                 ("%d event(s) move no byte because they restate the value "
                  "already in force: %s. Not structural — a sweep's first "
                  "frame legitimately equals what it is sweeping away from — "
                  "but a lane that keeps re-asserting its own value is a lane "
                  "with nothing to say."
                  % (len(mute), " · ".join(sorted(mute)[:4])))
                 if mute else "every event moves a byte at its own instant",
                 scope="render", severity="warn")
        self.row("L11", "every authored name renders >= 1 byte", not dead,
                 ("%d name(s) render NOTHING: %s. This is the diagnosis's "
                  "root cause 3 — `beam_whip`, `triple_pop`, `scissor_arm`, "
                  "`sheet_drop` and `laser_dark` were 15 of 18 authored laser "
                  "gestures and no surface spoke any of them."
                  % (len(dead), ", ".join(sorted(dead)[:6])))
                 if dead else "%d distinct name(s) dry-rendered, all move a "
                              "byte on a real ZQ03251Laser" % probe.n_names,
                 scope="render")
        allow = self.s.allow_unverified
        self.row("L11", "bench-verified bytes only", not unverified or allow,
                 ("%d unverified byte(s): %s. RL-fixture-envelope §0: the "
                  "bench session has never been run, and a note-resolution "
                  "show authored against a guessed CH5 select is wrong on "
                  "every one of thousands of cues. `allow_unverified: true` "
                  "overrides — never on a gate run."
                  % (len(unverified), ", ".join(sorted(unverified))))
                 if unverified else "every pattern and colour byte is "
                                    "field-verified or bench-tagged",
                 scope="render",
                 severity="warn" if allow else "error")
        self.row("L14", "extent-aware authoring", not extent,
                 ("%d state(s) whose rendered size differs from the authored "
                  "one by > 0.05: %s. A silent extent cap is an AUTHORING "
                  "error — the fan the author drew is not the fan the room "
                  "gets." % (len(extent), " · ".join(extent[:3])))
                 if extent else "every authored size survives _apply_extent "
                                "within 0.05", scope="render")

    def l11_moments(self) -> None:
        """RL-fixture-envelope §6.5, made enforceable.

        `MOMENT_BARS` publishes many names; the laser layer reads seven of
        them. `beam_whip`, `triple_pop`, `scissor_arm`, `sheet_drop`,
        `laser_dark` and the rest are published and consumed by nothing, so
        `moment.fire beam_whip` does exactly nothing to the lasers — which
        is 15 of the 18 laser gestures the two shipped shows author, every
        "whip into the phrase turn", "THE stab", the "sheet lift" and DROP
        2's "lasers bow out for the voice".
        """
        want = LASER_MOMENT_NAMES
        bad = {}
        for e in self.ev:
            if e.track != "lasers" or e.dim != "flash":
                continue
            name = str(e.value)
            if name and name not in want:
                bad.setdefault(name, 0)
                bad[name] += 1
        self.row("L11", "laser accents name a moment the lasers consume",
                 not bad,
                 ("%d name(s) the laser layer does not read: %s. "
                  "RL-fixture-envelope §6.5 — it consumes %s and nothing "
                  "else. Under v2.0 the answer is not a new moment name: it "
                  "is `lasers.gesture`, which expands to bytes."
                  % (len(bad),
                     ", ".join("%s x%d" % (k, n)
                               for k, n in sorted(bad.items()))[:160],
                     ", ".join(sorted(want))))
                 if bad else "every laser accent names a consumed moment",
                 scope="render")

    # ── L12 ───────────────────────────────────────────────────────────
    def l12(self) -> None:
        s = self.s
        lvl, eps = s.bed_level, float(getattr(cfg, "TIMECODE_BED_EPS", 0.005))
        strobe_class = frozenset(getattr(cfg, "TIMECODE_STROBE_CLASS", ()))
        over = []
        for e in self.ev:
            if e.track not in ("movers", "ceiling", "triangle"):
                continue
            if e.dim != "dim":
                continue
            try:
                v = float(e.value)
            except (TypeError, ValueError):
                continue
            if v <= lvl + eps:
                continue
            # regime B licenses paired excursions around an impact; the
            # movers never get one.
            src = next((c for c in s.source_cues if c.i == e.src), None)
            if s.bed_regime == "B" and e.track != "movers" \
                    and src is not None and src.regime == "B":
                continue
            over.append("%s %.2f at %.3f s" % (e.track, v, e.t_s))
        self.row("L12", "the bed rests at the authored level", not over,
                 ("%d excursion(s) above %.2f: %s. Under regime %s the wash "
                  "is a hard ceiling — the only exemption is a strobe-class "
                  "ceiling event (%s), and the movers have none at all."
                  % (len(over), lvl, " · ".join(over[:4]), s.bed_regime,
                     ", ".join(sorted(strobe_class)[:4])))
                 if over else "movers/ceiling/triangle held at %.2f" % lvl)
        if s.authority == "exclusive":
            have = {e.track for e in self.ev if e.dim == "dim"
                    and e.track in ("movers", "ceiling", "triangle")}
            missing = sorted({"movers", "ceiling", "triangle"} - have)
            self.row("L12", "every wash surface has an authored dim",
                     not missing,
                     ("%s never authored a dim — an unauthored surface runs "
                      "at whatever the last show left, which is 1.0"
                      % ", ".join(missing)) if missing else
                     "movers, ceiling and triangle all pinned")

    # ── L13 ───────────────────────────────────────────────────────────
    def l13(self) -> None:
        floor = min_event_s()
        short = [e for e in self.ev if 0.0 < e.dur_s < floor - 1e-9]
        self.row("L13", "minimum event 2 frames / 50 ms", not short,
                 ("%d event(s) below %.0f ms (worst %.0f ms at %.3f s)"
                  % (len(short), floor * 1000.0,
                     1000.0 * min(e.dur_s for e in short),
                     min(short, key=lambda e: e.dur_s).t_s))
                 if short else "%d event(s), none under %.0f ms"
                               % (len(self.ev), floor * 1000.0))
        # a 16th gate at 150 BPM is 10 Hz — the hard ceiling. Use size chops.
        gates = sorted(e.t_s for e in self.laser if e.dim == "gate")
        six = self.s.sixteenth_s
        tight = 0
        for i in range(1, len(gates)):
            if gates[i] - gates[i - 1] < six * 1.5:
                tight += 1
        bad16 = (not self.four4) and tight > 0
        self.row("L13", "no sustained 1/16 gate at a 3-beat bar", not bad16,
                 ("%d gate pair(s) closer than a 16th at %.0f BPM — that is a "
                  "%.1f Hz gate, at or over the 10 Hz house rule. Use size "
                  "chops (T1) instead." % (tight, self.s.bpm, 1.0 / six))
                 if bad16 else "gate spacing inside the ceiling")
        # bursts: <= 2 per bar, <= 0.5 s each
        bursts = [e for e in self.laser if e.dim == "gate"
                  and str(e.value) == "burst"]
        cap_len = float(getattr(cfg, "TIMECODE_GATE_BURST_MAX_S", 0.5))
        cap_bar = int(getattr(cfg, "TIMECODE_GATE_BURSTS_PER_BAR", 2))
        longb = [e for e in bursts if e.dur_s > cap_len + 1e-6]
        per_bar = {}
        for e in bursts:
            per_bar[int(e.bar)] = per_bar.get(int(e.bar), 0) + 1
        dense = [b for b, n in per_bar.items() if n > cap_bar]
        self.row("L13", "gate bursts: <= 2 per bar, <= 0.5 s", not longb
                 and not dense,
                 "%d burst(s) over %.2f s; %d bar(s) with more than %d "
                 "(%s)" % (len(longb), cap_len, len(dense), cap_bar,
                           ", ".join("bar %d" % b for b in sorted(dense)[:4]))
                 if (longb or dense) else
                 "%d burst(s), all inside the budget" % len(bursts))
        self._l13_budget(bursts)
        self._l13_chops()

    def _l13_chops(self) -> None:
        """Gate 7: the bench verified the mid-scan CH4/CH5 switch clean at
        `chop_min_note` (config LASER_PATTERN_TAGS, '1/16') — a shape HELD
        for that note between two switches. Every pattern instant on a unit
        (a chop's start, its return, a statement whose pattern differs from
        the one in force) must therefore sit at least that far from the
        next, rounded DOWN to whole DMX frames so an authored instant never
        quantises to a shorter hold on the wire (1/16 at 90 BPM = 166.7 ms
        -> 6 frames = 150 ms). Coincident instants are one switch."""
        tags = getattr(cfg, "LASER_PATTERN_TAGS", None)
        note = str((tags or {}).get("chop_min_note", "1/16") or "1/16")
        # The note is an ABSOLUTE time: the bench verified the switch at a
        # 16th OF THE BENCH SESSION's tempo (90 BPM, the tempo the ladder
        # tags are priced in - `angle_sweep_rate_units`), not a 16th of
        # whatever song is loaded. Pricing it in the show's beats let a
        # 150 BPM show chop at 100 ms (revise_angst P2-8): `chop_note_bpm`
        # in the tags overrides the 90 when a bench re-measures it.
        try:
            bench_bpm = float((tags or {}).get("chop_note_bpm", 90.0) or 90.0)
        except (TypeError, ValueError):
            bench_bpm = 90.0
        beat = 60.0 / max(1e-6, bench_bpm)
        hold = _rate_beats(note) * beat
        fr = frame_s()
        hold = max(fr, int(hold / fr + 1e-9) * fr)
        inst = {"L": [], "R": []}
        for e in self.laser:
            if e.dim != "pattern" or e.control:
                continue
            for u in (("L", "R") if e.unit in ("both", "alt") else (e.unit,)):
                inst.setdefault(u, []).append((e.t_s, "switch"))
                if e.dur_s > 0.0:
                    inst[u].append((e.t_s + e.dur_s, "return"))
        cur = {"L": None, "R": None}
        for st in sorted(self.states, key=lambda x: x.t_s):
            if not isinstance(st.value, dict) or "pattern" not in st.value:
                continue
            new = str(st.value["pattern"])
            for u in (("L", "R") if st.unit in ("both", "alt") else (st.unit,)):
                if cur.get(u) is not None and cur[u] != new:
                    inst.setdefault(u, []).append((st.t_s, "statement"))
                cur[u] = new
        bad, n_pairs = [], 0
        for u, rows in inst.items():
            rows.sort()
            for (a, ka), (b, kb) in zip(rows, rows[1:]):
                g = b - a
                if g <= 0.0015:
                    continue                      # one switch, not two
                n_pairs += 1
                if g < hold - 0.0015:
                    bad.append("%s %.3f->%.3f (%.0f ms, %s->%s)"
                               % (u, a, b, 1000.0 * g, ka, kb))
        self.row("L13", "pattern switches no faster than the bench's chop "
                        "note",
                 not bad,
                 ("%d pattern switch pair(s) closer than %.0f ms (the bench "
                  "verified the mid-scan switch at %s = %.0f ms, 6 frames): "
                  "%s%s. A shape switched back before it has held a 16th is "
                  "the tear the bench session was about."
                  % (len(bad), 1000.0 * hold, note,
                     1000.0 * _rate_beats(note) * beat, " · ".join(bad[:4]),
                     " · …" if len(bad) > 4 else ""))
                 if bad else
                 "%d switch pair(s) on the two units, every hold >= %.0f ms "
                 "(%s at the bench's %.0f BPM = %.0f ms, whole frames - an "
                 "absolute time, not a 16th of this song's %.0f BPM)"
                 % (n_pairs, 1000.0 * hold, note, bench_bpm,
                    1000.0 * _rate_beats(note) * beat, self.s.bpm))

    def _l13_budget(self, bursts) -> None:
        """RL-BRIEF §6: under exclusive authority the AUTHOR is the budget,
        inside the hard ceilings. The validator prices it so the room's own
        meter never has to degrade a step — and since v2.0 that is a
        promise the two halves can keep, because Director._tc_strobe_meter
        bills exactly this sum and nothing else (open issue 1). Whatever is
        priced here is metered there; whatever is metered there is priced
        here. That includes the strobe-class carriers a show HOLDS: a
        `room.hold strobe` is real strobe seconds on the wire and the room
        meter charges for them, so the price has to see them too."""
        gate_s = sum(e.dur_s for e in self.laser if e.dim == "gate")
        hold_s, held = 0.0, []
        led_w = max(0.0, float(getattr(cfg, "LED_STROBE_WEIGHT", 0.5)))
        for c in (self.s.source_cues or ()):
            if c.track != "room" or c.action != "hold" or c.dur <= 0.0:
                continue
            carrier = str(c.params.get("carrier", "") or "")
            if carrier in _HOLD_STROBE_CLASS:
                hold_s += float(c.dur)
                held.append("%s %.2f s" % (carrier, c.dur))
            elif carrier == _HOLD_LED_STROBE and led_w > 0.0:
                hold_s += led_w * float(c.dur)
                held.append("%s %.2f s x %.2f" % (carrier, c.dur, led_w))
        gate_s += hold_s
        budget = self.s.strobe_budget()
        hz_cap = float(getattr(cfg, "LASER_STROBE_MAX_HZ", 8.0))
        over_hz = [e for e in bursts if e.hz > hz_cap + 1e-6]
        self.row("L13", "authored strobe budget", gate_s <= budget + 1e-6,
                 "%.2f s of authored strobe time against a %.2f s budget "
                 "(header `strobe_budget_s`)%s. This is the SAME number the "
                 "room's meter bills under exclusive authority, so a refused "
                 "grant — which degrades to a size stab and increments "
                 "frame.laser_gate_refused — is exactly a show that is over "
                 "this line; a valid show renders 0 of them."
                 % (gate_s, budget,
                    (" (CH1 gate %.2f s + held carriers %.2f s: %s)"
                     % (gate_s - hold_s, hold_s, ", ".join(held[:3])))
                    if held else ""))
        self.row("L13", "no burst above the strobe ceiling", not over_hz,
                 ("%d burst(s) above %.1f Hz (worst %.1f) — the fixture hard-"
                  "clamps at 10 Hz on every path, so this would be authored "
                  "for a rate the room will not produce"
                  % (len(over_hz), hz_cap, max(e.hz for e in over_hz)))
                 if over_hz else "every burst <= %.1f Hz" % hz_cap)

    # ── same-dimension overlap (§2.5 rule 2 / §4.8) ───────────────────
    def overlaps(self) -> None:
        by = {}
        for e in self.laser:
            if e.control or e.dim in ("gate",):
                continue
            for u in (("L", "R") if e.unit in ("both", "alt") else (e.unit,)):
                by.setdefault((e.dim, u), []).append(e)
        clash = []
        for (dim, u), evs in sorted(by.items()):
            evs.sort(key=lambda e: e.t_s)
            for i in range(1, len(evs)):
                a, b = evs[i - 1], evs[i]
                if a.src == b.src and a.source == b.source == "pattern":
                    continue          # one lane's own successive steps
                if b.t_s < a.t_s + a.dur_s - 1e-6:
                    clash.append("%s/%s at %.3f s (cue %d over cue %d)"
                                 % (dim, u, b.t_s, b.src, a.src))
        self.row("L5", "no two excursions on one dimension", not clash,
                 ("%d overlap(s): %s. Tick and gesture never share a "
                  "dimension: if the wub owns size, the bar's gesture is "
                  "position or colour."
                  % (len(clash), " · ".join(clash[:4])))
                 if clash else "no dimension carries two live excursions")
        self.dark_collisions()

    # ── CH1 collisions (engine_integration.json open issue 4) ─────────
    #
    # The same-dimension overlap law above deliberately SKIPS `gate`,
    # because a chop is a momentary excursion that legitimately rides on
    # top of whatever the statement is doing. The cost was that a chop
    # authored inside darkness the author had already written — a `lit: 0`
    # step, a `lit: 0` statement, a `solo` (which expands to a gate on the
    # other unit), or simply another chop — had no byte to move and no row
    # saw it. Measured on the integration probe: 2 of its 61 gate steps
    # landed inside its own `lit: 0` void and moved nothing, and once the
    # strobe meter stopped refusing the rest, a third landed inside another
    # chop. The converse costs more: CH1 is ONE byte, so a chop covering an
    # impact's `lit: 1` re-light holds the slam dark for the chop's length
    # — the probe's DROP 2B keeper lands its size, colour and crossing on
    # time and its beam 47 ms late.
    #
    # A WARNING, not an error: this is a composition judgement (an author
    # may want the chop to win), and it is reported with instants so the
    # judgement can be made.
    def _dark_spans(self) -> dict:
        """Per unit, the windows in which the beam is already OFF."""
        spans = {"L": [], "R": []}
        lit = {"L": True, "R": True}
        opened = {"L": None, "R": None}
        for e in sorted(self.states, key=lambda x: x.t_s):
            if not isinstance(e.value, dict) or "lit" not in e.value:
                continue
            on = bool(float(e.value.get("lit") or 0.0))
            units = ("L", "R") if e.unit in ("both", "alt") else (e.unit,)
            for u in units:
                if u not in spans:
                    continue
                if not on and lit[u]:
                    opened[u] = e.t_s
                elif on and not lit[u] and opened[u] is not None:
                    spans[u].append((opened[u], e.t_s, "statement lit:0", -1))
                    opened[u] = None
                lit[u] = on
        for u in ("L", "R"):
            if opened[u] is not None:
                spans[u].append((opened[u], self.s.end_s,
                                 "statement lit:0", -1))
        for e in self.laser:
            if e.control or not e.is_dark:
                continue
            if e.dim == "gate" and str(e.value) == "burst":
                continue   # a BURST toggles CH1 at its rate; it does not
                           # hold the unit dark, so an event inside one
                           # still has a byte to move
            why = ("gate %s" % e.value) if e.dim == "gate" else "lit:0 step"
            t1 = e.t_s + max(e.dur_s, 1e-6)
            for u in (("L", "R") if e.unit in ("both", "alt") else (e.unit,)):
                if u in spans:
                    spans[u].append((e.t_s, t1, why, e.seq))
        for u in spans:
            spans[u].sort()
        return spans

    def dark_collisions(self) -> None:
        spans = self._dark_spans()
        lost = []
        for e in self.laser:
            if e.control or e.dim not in ("gate", "lit"):
                continue
            relight = e.dim == "lit" and bool(float(e.value or 0.0))
            if e.dim == "lit" and not relight:
                continue          # a rest inside a rest is still a rest
            for u in (("L", "R") if e.unit in ("both", "alt") else (e.unit,)):
                for a, b, why, sq in spans.get(u, ()):
                    if sq == e.seq or b <= e.t_s + 1e-6 or a > e.t_s + 1e-6:
                        continue
                    if relight and not why.startswith("gate"):
                        continue  # a `lit: 1` inside a lit:0 IS the re-light
                    lost.append("%s %s on %s at %.3f s inside %s (%.3f-%.3f)"
                                % ("re-light" if relight else "chop",
                                   str(e.value)[:8], u, e.t_s, why, a, b))
                    break
        self.row("L11", "no chop or re-light lost inside authored darkness",
                 not lost,
                 ("%d event(s) have no byte to move — CH1 is already low on "
                  "that unit at that instant: %s%s"
                  % (len(lost), " · ".join(lost[:4]),
                     " · …" if len(lost) > 4 else ""))
                 if lost else
                 "every gate step and re-light lands on a lit unit",
                 severity="warn")
        self.canon_skips()

    # ── the canon boundary (measured on the integration probe) ────────
    #
    # Under `symmetry: canon` the delayed unit evaluates the schedule at
    # `pos - canon_offset` (dmx.laser_authored.render). When the canon
    # statement ENDS, that unit's evaluation position jumps FORWARD by the
    # offset in one frame — so every excursion authored into the last
    # `canon_offset` of the canon window is stepped over on that unit and
    # never renders. Measured on the integration probe: `canon 1/8` runs
    # 208.001 -> 213.335 s at 90 BPM (offset 333 ms), and the R chop
    # authored at 213.194 s put no byte on the wire although nothing
    # refused it — dmx.laser_authored.STATS reported gate_refused 0 and
    # edge_refused 0 on that render.
    #
    # The mirror image at the START of a canon window (the unit's position
    # jumps BACK, so it replays the offset) is a REPEAT, not a loss, and is
    # reported as a count rather than gated.
    def canon_skips(self) -> None:
        beat = self.s.beat_s
        spans, sym, off, opened = [], "", 0.5 * beat, None
        for e in sorted(self.states, key=lambda x: x.t_s):
            if not isinstance(e.value, dict):
                continue
            v = e.value
            if v.get("canon_offset") is not None:
                try:
                    off = _rate_beats(v["canon_offset"]) * beat
                except (TypeError, ValueError):          # noqa: BLE001
                    pass
            if "symmetry" not in v:
                continue
            new = str(v["symmetry"] or "")
            if new == "canon" and sym != "canon":
                opened = e.t_s
            elif new != "canon" and sym == "canon" and opened is not None:
                spans.append((opened, e.t_s, off))
                opened = None
            sym = new
        # a canon window still open at show end never jumps, so it skips
        # nothing: the show simply finishes an offset late on that unit
        lost, half = [], 0
        for a, b, o in spans:
            lo = b - max(0.0, o)
            for e in self.laser:
                if e.control or not (lo - 1e-9 <= e.t_s < b - 1e-9):
                    continue
                if e.unit == "R":
                    lost.append("%s %s on R at %.3f s (canon %.0f ms ends "
                                "%.3f s)" % (e.dim, str(e.value)[:8], e.t_s,
                                             1000.0 * o, b))
                elif e.unit in ("both", "alt"):
                    half += 1
        self.row("L11", "no excursion stepped over at a canon boundary",
                 not lost,
                 ("%d event(s) addressed to the DELAYED unit fall in the "
                  "last %.0f ms of a canon window: that unit's position "
                  "jumps the offset when the statement ends, so it never "
                  "reaches them — %s%s. Author them before the window's "
                  "last %s, or end the canon a beat later."
                  % (len(lost), 1000.0 * max((o for _a, _b, o in spans),
                                             default=0.0),
                     " · ".join(lost[:4]), " · …" if len(lost) > 4 else "",
                     "offset"))
                 if lost else
                 ("%d canon window(s), nothing authored into the jump"
                  % len(spans)) + ("; %d `both` event(s) lose their delayed "
                                   "half there" % half if half else ""),
                 severity="warn")

    # ── L15 ───────────────────────────────────────────────────────────
    def l15(self) -> None:
        drops = [s for s in self.s.sections if s.is_drop and s.rank > 0]
        if len(drops) < 2:
            self.row("L15", "escalation by vocabulary", True,
                     "fewer than two ranked drops to compare", severity="warn")
            return
        drops.sort(key=lambda s: s.rank)
        rows, prev, bad = [], None, []
        for sec in drops:
            evs = self.in_sec(sec, self.count_laser)
            bar1 = [e for e in evs if e.t_s < sec.t0 + self.bar_s]
            prims = {(e.dim, str(e.value)[:8]) for e in evs}
            peak = 0
            for bi in range(int(self.bars_of(sec)) + 1):
                lo = sec.t0 + bi * self.bar_s
                peak = max(peak, len([e for e in evs
                                      if lo <= e.t_s < lo + self.bar_s]))
            cols = len([e for e in evs if e.dim == "color"])
            reserved = len([e for e in evs if e.source == "gesture"])
            score = (1.0 * len(bar1) + 2.0 * len(prims) + 1.0 * peak
                     + 3.0 * reserved + 0.5 * cols)
            h = hashlib.sha1(
                ("|".join("%.3f:%s:%s" % (e.t_s - sec.t0, e.dim,
                                          str(e.value)[:8])
                          for e in sorted(bar1, key=lambda e: e.t_s)))
                .encode("utf-8")).hexdigest()[:8]
            rows.append((sec, len(bar1), len(prims), score, h))
            if prev is not None:
                need = float(getattr(cfg, "TIMECODE_LAW_ESCALATION", 1.15))
                if score < prev[3] * need:
                    bad.append("r%d score %.1f < %.2f x r%d's %.1f"
                               % (sec.rank, score, need, prev[0].rank, prev[3]))
                if len(bar1) <= prev[1]:
                    bad.append("r%d bar-1 %d not above r%d's %d"
                               % (sec.rank, len(bar1), prev[0].rank, prev[1]))
                if len(prims) <= prev[2]:
                    bad.append("r%d distinct primitives %d not above r%d's %d"
                               % (sec.rank, len(prims), prev[0].rank, prev[2]))
                if h == prev[4]:
                    bad.append("r%d shares r%d's bar-1 sequence hash"
                               % (sec.rank, prev[0].rank))
            prev = rows[-1]
        self.row("L15", "escalation strictly increasing", not bad,
                 (" · ".join(bad[:4]) + " — escalation by SUBTRACTION made "
                  "the first drop of each song a non-event; every drop gets "
                  "the full rig, later drops add vocabulary")
                 if bad else " · ".join("r%d S=%.1f bar1=%d prim=%d"
                                        % (r[0].rank, r[3], r[1], r[2])
                                        for r in rows))

    # ── L16 ───────────────────────────────────────────────────────────
    def l16(self) -> None:
        keepers = _keeper_instants(self.s)
        if not keepers:
            return
        tol = float(getattr(cfg, "TIMECODE_KEEPER_TOL_S", 0.010))
        times = sorted(c.t_s for c in self.s.cues)
        missing = []
        for t, why in keepers:
            j = bisect.bisect_left(times, t - tol)
            if not (j < len(times) and abs(times[j] - t) <= tol):
                missing.append("%.3f s (%s)" % (t, why))
        self.row("L16", "the keeper instants", not missing,
                 ("%d keeper(s) not authored within %.0f ms: %s — these are "
                  "the moments the diagnosis said to keep VERBATIM"
                  % (len(missing), tol * 1000.0, " · ".join(missing)))
                 if missing else "all %d present within %.0f ms"
                                 % (len(keepers), tol * 1000.0))

    # ── L17: DYNAMIC RANGE (the user's contrast direction) ────────────
    #
    # "For drops or laser dominated scenes, the movers need to be less
    # distracting or even off fully... This also means that the lasers
    # should be somewhat de-emphasized during other parts of the show.
    # Think slower movement, calmer, gradients/tunnels/planes or off
    # sometimes. Then the bright fans, beams, chops and scanning come
    # during the drops." (user, 2026-08-22)
    #
    # Read as a CONTRAST law, not a volume cut: the drops are approved and
    # keep everything they have; what was missing is the QUIET that makes
    # them land. L4 floors and caps each section on its own and no L4 row
    # can see the RATIO — a show can clear every per-section band and still
    # author a build as busy as its drop, which is exactly what the three
    # shipped shows do (Overthinker's build1 runs 14.4 laser ev/bar against
    # its own drops' 10.5).
    #
    # Every row here is `warn` except the contrast FLOOR, on purpose: the
    # shipped shows were authored before the direction and the point of
    # this pass is to publish their numbers, not to un-gate them. Promote
    # the caps to `error` once the choreographers have landed it.
    _L17_CAP = {"intro": 1.0, "speech": 1.0, "ambient": 1.0, "outro": 1.0,
                "breakdown": 1.5, "groove": 3.0, "verse": 3.0, "build": 3.0}

    def _room_dark(self) -> list:
        """The windows in which BOTH units are dark — the room's own laser
        rests, merged and in time order.

        `_dark_spans()` is per unit. One unit dark while the other plays is
        a SOLO, not a rest (L8 already prices it at half a room's darkness),
        so a rest is the INTERSECTION of the two.
        """
        spans = self._dark_spans()

        def merge(rows):
            out = []
            for a, b in sorted((float(r[0]), float(r[1])) for r in rows):
                if out and a <= out[-1][1] + 1e-9:
                    out[-1][1] = max(out[-1][1], b)
                else:
                    out.append([a, b])
            return out

        left, right = merge(spans.get("L", ())), merge(spans.get("R", ()))
        out, i, j = [], 0, 0
        while i < len(left) and j < len(right):
            lo = max(left[i][0], right[j][0])
            hi = min(left[i][1], right[j][1])
            if hi > lo + 1e-9:
                out.append((lo, hi))
            if left[i][1] < right[j][1]:
                i += 1
            else:
                j += 1
        return out

    @staticmethod
    def _clip_spans(spans, t0: float, t1: float) -> list:
        out = []
        for a, b in spans:
            lo, hi = max(a, t0), min(b, t1)
            if hi > lo + 1e-9:
                out.append((lo, hi))
        return out

    def _mover_levels(self) -> list:
        """(t, level) for every authored mover dim, in time order. A
        `movers.dim` cue and a `movers.pattern` dim lane both land here as
        track `movers`, dim `dim` — the same rows L12 prices."""
        out = []
        for e in self.ev:
            if e.track != "movers" or e.dim != "dim":
                continue
            try:
                out.append((float(e.t_s), float(e.value)))
            except (TypeError, ValueError):
                continue
        out.sort(key=lambda r: r[0])
        return out

    def l17(self) -> None:
        s = self.s
        if not s.sections:
            self.row("L17", "non-drop laser event rate", True,
                     "the show declares no `sections`, so drop and non-drop "
                     "cannot be told apart — the contrast ratio is a "
                     "per-section number and an unbucketed show cannot be "
                     "measured", severity="warn")
            return
        appr = float(getattr(cfg, "TIMECODE_BUILD_APPROACH_BARS", 2.0))
        over, seen = [], []
        d_ev = d_bars = n_ev = n_bars = 0.0
        for sec in s.sections:
            bars = self.bars_of(sec)
            evs = self.in_sec(sec, self.count_laser)
            if sec.is_drop:
                d_ev += len(evs)
                d_bars += bars
                continue
            n_ev += len(evs)
            n_bars += bars
            cap = self._L17_CAP.get(sec.kind)
            if cap is None:
                continue                  # `void` is a hole, not a body
            t1, note = sec.t1, ""
            if sec.kind == "build":
                # the LAST bars of a build are the APPROACH and stay busy:
                # the direction de-emphasises the body, not the arrival
                t1 = sec.t1 - appr * self.bar_s
                if t1 - sec.t0 < self.bar_s:
                    seen.append("%s[%s] %.2f bars — all approach, exempt"
                                % (sec.name, sec.kind, bars))
                    continue
                note = " (last %.0f bars = the approach, exempt)" % appr
            body = [e for e in self.count_laser
                    if sec.t0 - 1e-9 <= e.t_s < t1 - 1e-9]
            bbars = max(1e-6, (t1 - sec.t0) / self.bar_s)
            rate = len(body) / bbars
            seen.append("%s[%s] %.2f/bar (cap %.1f)"
                        % (sec.name, sec.kind, rate, cap))
            if rate > cap + 1e-9:
                over.append("%s[%s] %.2f laser ev/bar over %.1f%s"
                            % (sec.name, sec.kind, rate, cap, note))
        self.row("L17", "non-drop laser event rate", not over,
                 ("%d section(s) over the calm cap: %s%s — the direction is "
                  "<= 3 laser ev/bar in grooves and build BODIES and <= 1 in "
                  "speech/ambient/intro/outro, so the drop's own density is "
                  "something the room has not heard yet. A single sustained "
                  "statement, slow parameter movement, a gradient / plane / "
                  "tunnel and a real rest replace the ticks."
                  % (len(over), " · ".join(over[:5]),
                     " · …" if len(over) > 5 else ""))
                 if over else
                 ("%d non-drop body section(s), every one inside the calm "
                  "cap: %s" % (len(seen), " · ".join(seen[:6]))),
                 severity="warn")
        d_rate = d_ev / max(1e-6, d_bars)
        n_rate = n_ev / max(1e-6, n_bars)
        self._l17_contrast(d_rate, n_rate, d_bars, n_bars)
        self._l17_rest()
        self._l17_movers()

    def _l17_contrast(self, d_rate, n_rate, d_bars, n_bars) -> None:
        floor = float(getattr(cfg, "TIMECODE_CONTRAST_FLOOR", 1.5))
        want = float(getattr(cfg, "TIMECODE_CONTRAST_TARGET", 2.5))
        if d_bars <= 0.0 or n_bars <= 0.0:
            self.row("L17", "contrast ratio drop / non-drop", True,
                     "%.1f drop bar(s) and %.1f non-drop bar(s) — a ratio "
                     "needs both" % (d_bars, n_bars), severity="warn")
            return
        if n_rate <= 1e-9:
            self.row("L17", "contrast ratio drop / non-drop", True,
                     "%.2f laser ev/bar in the drops against ZERO outside "
                     "them: the contrast is unbounded and the quiet total"
                     % d_rate, severity="warn")
            return
        ratio = d_rate / n_rate
        detail = ("%.2fx — %.2f laser ev/bar over %.1f drop bar(s) against "
                  "%.2f over %.1f non-drop bar(s)"
                  % (ratio, d_rate, d_bars, n_rate, n_bars))
        self.row("L17", "contrast ratio (floor %.1fx)" % floor,
                 ratio >= floor - 1e-9,
                 detail + ("" if ratio >= floor else
                           " — a show whose builds are nearly as busy as "
                           "its drops has failed the direction even if every "
                           "other law passes"))
        self.row("L17", "contrast ratio (target %.1fx)" % want,
                 ratio >= want - 1e-9,
                 detail + ("" if ratio >= want else
                           " — under the target: cut the event rate in "
                           "the grooves and build bodies rather than adding "
                           "to the drops, which the user has approved"),
                 severity="warn")

    def _l17_rest(self) -> None:
        """How much of the non-drop show is DARK, and how long the longest
        authored rest is. 'A laser rest of 2+ bars is a legitimate section
        choice, and lasers off entirely is licensed for whole passages.'"""
        dark = self._room_dark()
        cap = float(getattr(cfg, "TIMECODE_NONDROP_LIT_CAP", 0.95))
        need = float(getattr(cfg, "TIMECODE_NONDROP_REST_BARS", 1.0))
        span = dead = 0.0
        best, best_sec, thin = 0.0, "", []
        for sec in self.s.sections:
            if sec.is_drop:
                continue
            span += sec.span_s
            rows = self._clip_spans(dark, sec.t0, sec.t1)
            dead += sum(b - a for a, b in rows)
            longest = max([b - a for a, b in rows] or [0.0])
            if longest > best:
                best, best_sec = longest, sec.name
            if self.bars_of(sec) >= 4.0 \
                    and longest < need * self.bar_s - 1e-9:
                thin.append("%s (%.1f bars, longest rest %.2f)"
                            % (sec.name, self.bars_of(sec),
                               longest / self.bar_s))
        if span <= 0.0:
            return
        lit = 1.0 - dead / span
        self.row("L17", "non-drop frames with any laser lit", lit <= cap,
                 "%.1f %% of the %.1f s outside the drops has a beam in the "
                 "air (%.1f s of authored room-dark)%s"
                 % (100.0 * lit, span, dead,
                    "" if lit <= cap else
                    " — over the %.0f %% cap: the calm sections are lit "
                    "wall to wall, so the drops arrive out of light instead "
                    "of out of darkness" % (100.0 * cap)), severity="warn")
        self.row("L17", "the longest laser rest outside the drops",
                 best >= need * self.bar_s - 1e-9,
                 "%.2f bars in %r%s%s"
                 % (best / self.bar_s, best_sec,
                    ("; %d calm section(s) of >= 4 bars carry no rest of a "
                     "bar: %s" % (len(thin), " · ".join(thin[:4])))
                    if thin else "",
                    "" if best >= need * self.bar_s - 1e-9 else
                    " — nothing outside the drops rests for a whole bar; "
                    "real darkness is a section choice, not an accident"),
                 severity="warn")

    def _l17_movers(self) -> None:
        """The movers inside a drop: OFF, or a silhouette. 'A mix of fully
        off and ~4 % silhouette maybe with gobos/prisms' — so the gate
        reports WHICH per drop and refuses neither; it prices only the bed
        level the user asked to be gone."""
        drops = [s for s in self.s.sections if s.is_drop]
        if not drops:
            return
        sil = float(getattr(cfg, "TIMECODE_DROP_MOVER_SILHOUETTE", 0.05))
        rows = self._mover_levels()
        bad, note = [], []
        for sec in drops:
            lvl = None
            for t, v in rows:
                if t <= sec.t0 + 1e-9:
                    lvl = v
                else:
                    break
            vals = ([lvl] if lvl is not None else []) \
                + [v for t, v in rows if sec.t0 - 1e-9 <= t < sec.t1]
            if not vals:
                note.append("%s: no authored mover dim in or before it"
                            % sec.name)
                continue
            top = max(vals)
            how = ("OFF" if top <= 1e-9 else
                   ("silhouette %.3f" % top) if top <= sil + 1e-9 else
                   ("bed %.3f" % top))
            note.append("%s: %s" % (sec.name, how))
            if top > sil + 1e-9:
                bad.append("%s mover dim %.3f (silhouette cap %.2f)"
                           % (sec.name, top, sil))
        self.row("L17", "movers in a drop are OFF or a silhouette", not bad,
                 ("%d drop(s) ride the bed: %s. The direction is a MIX — "
                  "dim 0.0 through some impacts and rides, ~0.04 as a moving "
                  "silhouette in others (gobo and/or prism on the silhouette "
                  "passes, inside the mid-head clamps), chosen so consecutive "
                  "drops differ, and recorded per drop in the cue sheet. "
                  "Per drop: %s"
                  % (len(bad), " · ".join(bad[:4]), " · ".join(note[:8])))
                 if bad else "per drop: %s" % " · ".join(note[:8]),
                 severity="warn")

    # ── L18: THE Y BOUNCE (`fan_bounce`, user 2026-08-22) ──────────────
    #
    # "try experimenting with bouncing fans up and down quickly for
    # pulsations/beats for edm". Y is the narrowest axis this rig has —
    # LASER_Y_MIN..LASER_Y_MAX is 8..32, TWENTY-FOUR bytes — and the recal
    # wizard's ladder measured it CHOPPY at the slow end and SMOOTH at the
    # fast end (`y_step_ladder` 0.125 c / 0.25 c / 0.5 a / 1.0 s / 2.0 s
    # bytes per frame). That is the whole argument FOR the bounce and
    # AGAINST a slow y drift, and it is a grammar nobody can eyeball: at
    # 90 BPM a ten-byte bounce reads over a 16th and stutters over a beat,
    # and the same numbers move a whole ladder rung at 150.
    #
    # So every authored y excursion is priced here, grouped by the cue
    # that wrote it: the band it reaches, the bytes each step moves, the
    # frames between steps, the sweep rate against the measured ladder,
    # and what the extent rule does to CH8 while CH14 travels.
    def _y_groups(self) -> list:
        """[(cue, unit, run, [(t, y), ...])] — every authored y excursion,
        grouped by its source cue and unit and then SPLIT INTO RUNS.

        One cue can carry several separate travels: `fan_bounce_x4` is four
        bounces on four beats from a single cue, and averaging its rate
        across the three beats of stillness between them reports 0.74
        bytes/frame for a move that is actually 1.62. A run ends wherever
        the gap to the next step is more than four times this excursion's
        own median step (and at least two frames) — uniform ramps and slow
        drifts stay one run, a repeated pulse becomes one run per pulse.
        """
        by = {}
        for e in self.ev:
            if e.track != "lasers" or e.dim != "y" or e.control:
                continue
            try:
                v = float(e.value)
            except (TypeError, ValueError):
                continue
            by.setdefault((e.src, str(e.unit)), []).append((e.t_s, v))
        out = []
        for (src, unit), rows in sorted(by.items()):
            rows.sort()
            gaps = sorted(rows[k][0] - rows[k - 1][0]
                          for k in range(1, len(rows)))
            med = gaps[len(gaps) // 2] if gaps else 0.0
            cut = max(4.0 * med, 2.0 * frame_s())
            run, n = [rows[0]] if rows else [], 0
            for k in range(1, len(rows)):
                if rows[k][0] - rows[k - 1][0] > cut + 1e-9:
                    out.append((self._src.get(src), unit, n, run))
                    n, run = n + 1, []
                run.append(rows[k])
            if run:
                out.append((self._src.get(src), unit, n, run))
        return out

    def l18(self) -> None:
        groups = self._y_groups()
        if not groups:
            return
        try:
            from dmx.laser import _y_band            # noqa: WPS433 - lazy
            lo, hi = _y_band(False)
        except Exception:                            # noqa: BLE001
            lo = int(getattr(cfg, "LASER_Y_MIN", 8))
            hi = int(getattr(cfg, "LASER_Y_MAX", 32))
        inv = bool(getattr(cfg, "LASER_Y_INVERT", False))
        span = max(1, int(hi) - int(lo))
        tags = dict(getattr(cfg, "LASER_PATTERN_TAGS", {}) or {})
        smooth = float(tags.get("y_step_min_bytes_per_frame_smooth", 1.0))
        usable = float(tags.get("y_step_min_bytes_per_frame_usable", 0.5))
        ladder = [float(r[0]) for r in (tags.get("y_step_ladder") or ())
                  if isinstance(r, (list, tuple)) and r]
        top = max(ladder or [2.0])
        fr = frame_s()

        def byte(y: float) -> int:
            v = 1.0 - y if inv else y
            v = min(1.0, max(0.0, v))
            return int(lo) + int(round(v * span))

        try:
            probe = _RenderProbe(self.s)
        except Exception:                            # noqa: BLE001
            probe = None
        band, dead, dead_step = [], [], []
        crowded, slow, fast, pump = [], [], [], []
        for cue, unit, run, rows in groups:
            where = "cue %s %r%s" % (getattr(cue, "i", "?"),
                                     str(getattr(cue, "label", "?"))[:28],
                                     (" run %d" % run) if run else "")
            ys = [v for _t, v in rows]
            if min(ys) < -1e-9 or max(ys) > 1.0 + 1e-9:
                band.append("%s reaches y %.3f..%.3f (the band is 0..1 and "
                            "anything outside is silently clamped)"
                            % (where, min(ys), max(ys)))
            bs = [byte(v) for v in ys]
            if max(bs) - min(bs) < 1:
                dead.append("%s travels y %.3f..%.3f and moves NO byte of "
                            "CH14 (the whole band is %d bytes)"
                            % (where, min(ys), max(ys), span))
                continue
            for k in range(1, len(rows)):
                d = abs(bs[k] - bs[k - 1])
                gap = rows[k][0] - rows[k - 1][0]
                if d < 1:
                    dead_step.append("%s step %d moves no byte (y %.3f -> "
                                     "%.3f is CH14 %d -> %d)"
                                     % (where, k, ys[k - 1], ys[k],
                                        bs[k - 1], bs[k]))
                if gap < fr - 1e-9:
                    crowded.append("%s steps %d/%d are %.0f ms apart (a DMX "
                                   "frame is %.0f ms, so one of them never "
                                   "reaches the wire)"
                                   % (where, k - 1, k, 1000.0 * gap,
                                      1000.0 * fr))
            travel = sum(abs(bs[k] - bs[k - 1]) for k in range(1, len(bs)))
            dur = max(1e-9, rows[-1][0] - rows[0][0])
            rate = travel / (dur / fr)
            if rate < usable - 1e-9:
                slow.append("%s sweeps CH14 at %.2f bytes/frame (usable from "
                            "%.2f, smooth from %.2f)"
                            % (where, rate, usable, smooth))
            elif rate > top + 1e-9:
                fast.append("%s sweeps CH14 at %.2f bytes/frame (the ladder "
                            "was measured to %.2f and no further)"
                            % (where, rate, top))
            pump.extend(self._y_extent_pump(probe, cue, unit, ys, where))
        self.row("L18", "every y excursion stays in the CH14 band", not band,
                 (" · ".join(band[:4]) + " — CH14 is clamped at the "
                  "setter AND again at blit(), so an out-of-band y is not a "
                  "bigger bounce, it is a flat spot at the rail")
                 if band else "%d y excursion(s), every value inside 0..1 of "
                              "the %d-byte band" % (len(groups), span))
        self.row("L18", "every y excursion moves CH14", not dead,
                 (" · ".join(dead[:4]) + " — an excursion whose ends round to "
                  "the same byte is `beam_whip` on a new dimension: authored, "
                  "counted by every density law, and invisible")
                 if dead else "%d y excursion(s), each moving >= 1 byte of "
                              "CH14 end to end" % len(groups))
        self.row("L18", "every y step moves a byte", not dead_step,
                 (" · ".join(dead_step[:4])
                  + ("%s — the band is %d bytes, so `steps` above the "
                     "amplitude IN BYTES buys frames that render nothing "
                     "(n - 1 <= amplitude_bytes). The excursion still reads; "
                     "the wasted steps are frames the schedule dispatches "
                     "for no light."
                     % (" · …" if len(dead_step) > 4 else "", span)))
                 if dead_step else "every step of every y excursion moves "
                                   ">= 1 byte of CH14", severity="warn")
        self.row("L18", "y steps at least one DMX frame apart", not crowded,
                 " · ".join(crowded[:4]) if crowded else
                 "no two y steps of one excursion share a frame",
                 severity="warn")
        self.row("L18", "y sweep rate inside the measured ladder",
                 not slow and not fast,
                 (" · ".join((slow + fast)[:4])
                  + " — the recal ladder is the only measurement there "
                    "is: Y is CHOPPY at the slow end and smooth at the fast "
                    "end, which is why a bounce reads and a slow y drift "
                    "does not")
                 if (slow or fast) else
                 "%d y excursion(s), every sweep between %.2f and %.2f "
                 "bytes/frame" % (len(groups), usable, top), severity="warn")
        self.row("L18", "y motion does not pump the extent cap", not pump,
                 (" · ".join(pump[:4])
                  + " — the extent cap is y / half_span, so a bounce "
                    "under a TALL or rotated statement drives CH8 with CH14. "
                    "Author it on a flat parked shape (fanlike / line / dot "
                    "at angle 0, no spin), which extent_apply returns "
                    "untouched")
                 if pump else "every y excursion rides a flat statement — "
                              "CH8 holds still while CH14 moves",
                 severity="warn")

    def _state_in_force(self, t: float, unit: str) -> dict:
        """The composed statement on one unit at `t` — the same base and
        the same walk the L11 dry render uses, so the two rows are always
        talking about the same picture."""
        u = "R" if str(unit) == "R" else "L"
        st = {"lit": True, "pattern": "fan", "color": "white", "size": 0.5,
              "x": 0.5, "y": 0.6, "angle": 0.0}
        for e in sorted(self.states, key=lambda x: x.t_s):
            if e.t_s > t + 1e-9 or not isinstance(e.value, dict):
                continue
            if e.unit in ("both", "alt") or str(e.unit) == u:
                st.update({k: v for k, v in e.value.items() if k != "unit"})
        return st

    def _y_extent_pump(self, probe, cue, unit, ys, where) -> list:
        """What the extent rule does to CH8 while CH14 travels — measured,
        not guessed, by DRY-RENDERING the statement at each y on a real
        ZQ03251Laser and reading the size byte back.

        Guessing was not good enough: `laser_pattern_class` folds the
        `tall` split back into its LOOK family (a star reads `fanlike`
        there, which is right for L8's chop question and wrong for this
        one), and the interim rule for an unmeasured rotated select moves
        CH14 as well as CH8. extent_apply is the only thing that knows.
        """
        if probe is None:
            return []
        t0 = float(getattr(cue, "t_s", 0.0) or 0.0)
        st = self._state_in_force(t0, unit)
        las = probe.R if str(unit) == "R" else probe.L
        sizes = []
        for y in ys:
            probe._apply(las, dict(st, y=float(y)))
            sizes.append(las.ch[las.SIZE] / 255.0)
        swing = max(sizes) - min(sizes)
        if swing <= float(getattr(cfg, "TIMECODE_LAW_EXTENT_TOL", 0.05)):
            return []
        return ["%s on %r at angle %s: the RENDERED size swings %.2f "
                "(%.2f..%.2f) as y travels %.2f..%.2f"
                % (where, str(st.get("pattern", "?")),
                   ("spin" if isinstance(st.get("spin"), dict)
                    and float((st.get("spin") or {}).get("v", 0.0) or 0.0) > 0
                    else "%.2f" % float(st.get("angle", 0.0) or 0.0)),
                   swing, min(sizes), max(sizes), min(ys), max(ys))]

    # ── the wire rows this validator does not own ─────────────────────
    def wire(self) -> None:
        for name in ("CH1 = 235 on every lit frame without a gate event",
                     "every expanded event matched to a wire byte delta",
                     "CH1 edges in any sliding 1 s window <= %d"
                     % int(getattr(cfg, "TIMECODE_CH1_EDGES_PER_S", 16)),
                     "mover dimmer byte <= 64 on every frame",
                     "unrequested generative state changes = 0"):
            self.row("L*", name, True,
                     "measured on the WIRE by eval_show's byte logger, not "
                     "here", scope="wire", severity="info")

    def run(self) -> LawReport:
        for fn in (self.l1, self.l2, self.l3, self.l4, self.l5, self.l6,
                   self.l7, self.l8, self.l9, self.l10, self.l11,
                   self.l11_moments, self.l12, self.l13, self.overlaps,
                   self.l15, self.l16, self.l17, self.l18,
                   self.wire):
            try:
                fn()
            except Exception as e:                    # noqa: BLE001
                self.row(fn.__name__.upper(), "law check raised", False,
                         "%s: %s" % (type(e).__name__, e))
        return LawReport(show=self.s.song, rows=tuple(self.rows))


# The six moments the diagnosis said to keep VERBATIM (§6/L16). Matched by
# the SOURCE file's name so a show for a different song is not asked for
# somebody else's landmarks.
_KEEPERS = {
    "overthinker": ((179.850, "the crux: dims for the last spoken line"),
                    (181.013, "the crux: blackout riding the lowpass gate"),
                    (181.335, "the crux: DROP 2"),
                    (202.501, "the pickup 16th"),
                    (202.728, "the dragged slam, 65 ms behind bar 76")),
    "angst": ((76.971, "the void bar"),
              (92.800, "kill doublet"),
              (105.769, "kill doublet"),
              (112.968, "the tape-stop"),
              (116.568, "the restart"),
              (122.568, "kill doublet"),
              (132.167, "kill doublet"),
              (175.860, "the filter re-open")),
}


def _keeper_instants(show) -> tuple:
    stem = _norm_name(Path(show.source_file).stem)
    for key, rows in _KEEPERS.items():
        if key in stem:
            return rows
    return ()


def _state_key(st: dict) -> tuple:
    """A hashable signature of one per-unit statement, so the dry-render's
    dedupe can be keyed on the picture an event is painted on."""
    return tuple(sorted((str(k), repr(v)) for k, v in (st or {}).items()))


class _RenderProbe:
    """Dry-renders authored states and events on a real pair of
    ZQ03251Laser objects and reports what moved no byte.

    It calls the SAME setters the `authored` cue calls, so extent, the Y
    band, the speed cap and blit()'s re-assertion are all in the answer. A
    name that cannot move a byte here cannot move one in the room.
    """

    def __init__(self, show) -> None:
        from dmx.laser import ZQ03251Laser        # noqa: WPS433 - lazy
        self.show = show
        self.L = ZQ03251Laser(name="probeL", universe=0, addr=1, mirror=False)
        self.R = ZQ03251Laser(name="probeR", universe=0, addr=17, mirror=True)
        for las in (self.L, self.R):
            las.set_gate(True, False, 1.0)
        self.n_names = 0
        # A show with ONE laser palette does not have to name it on every
        # statement; with several, a statement that says `c1` without a
        # palette is ambiguous and the colour will not resolve.
        pals = show.laser_palettes or {}
        self.pal = dict(next(iter(pals.values()))) if len(pals) == 1 else {}

    def _palette(self, st: dict) -> dict:
        name = str(st.get("palette", "") or "")
        row = (self.show.laser_palettes or {}).get(name)
        return dict(row) if isinstance(row, dict) else (self.pal or {})

    def _apply(self, las, st: dict) -> list:
        las.reset_defaults()
        las.set_gate(True, False, 1.0)
        pal = self._palette(st) or self.pal
        pat = str(st.get("pattern", "fan"))
        grp, sel, _ok, _known = laser_pattern_bytes(pat)
        las.pattern(grp, sel)
        cb, _v = laser_color_byte(str(st.get("color", "white")), pal)
        flow = float(st.get("flow", 0.0) or 0.0)
        las.color(cb if cb >= 0 else 5,
                  int(round(10 + 117 * flow)) if flow > 0.0 else 0)
        spin = st.get("spin")
        # (revise_ot) the RENDERER hands CH10 back to `angle` when spin.v
        # is 0 (dmx.laser_authored: `if spin > 0.0`); the probe used to key
        # on the dict's presence alone, so every angle event after a
        # `spin: {v: 0}` statement probed dead - the critic's P2-4.
        if isinstance(spin, dict) and float(spin.get("v", 0.0) or 0.0) > 0.0:
            las.rotate_speed(float(spin.get("v", 0.0)),
                             bool(spin.get("ccw", False)))
        else:
            las.rotate_angle(float(st.get("angle", 0.0) or 0.0))
        las.size(float(st.get("size", 0.5) or 0.0))
        las.pos(float(st.get("x", 0.5) or 0.0), float(st.get("y", 0.6) or 0.0))
        las.yflip(float(st.get("yflip", 0.0) or 0.0))
        las.wave(float(st.get("wave", 0.0) or 0.0))
        las.draw(int(float(st.get("draw", 0) or 0)))
        las.on(bool(st.get("lit", True)))
        return list(las.ch)

    def run(self, events, states) -> tuple:
        dead, unverified, extent, mute = set(), set(), [], set()
        base = {"lit": True, "pattern": "fan", "color": "white", "size": 0.5,
                "x": 0.5, "y": 0.6, "angle": 0.0}
        cur = {"L": dict(base), "R": dict(base)}
        seen = set()
        # the statement in force at every instant, so an event is always
        # judged against the picture it is actually painted on top of
        timeline = []          # (t_s, {"L": {...}, "R": {...}})
        walk = {"L": dict(base), "R": dict(base)}
        for st_ev in sorted(states, key=lambda e: e.t_s):
            if not isinstance(st_ev.value, dict):
                continue
            v = {k: x for k, x in st_ev.value.items() if k != "unit"}
            for u in (("L", "R") if st_ev.unit in ("both", "alt")
                      else (st_ev.unit,)):
                if u in walk:
                    walk[u] = dict(walk[u])
                    walk[u].update(v)
            timeline.append((st_ev.t_s, {"L": dict(walk["L"]),
                                         "R": dict(walk["R"])}))
        t_index = [t for t, _ in timeline]

        def state_at(t, u):
            j = bisect.bisect_right(t_index, float(t)) - 1
            return dict(timeline[j][1][u]) if j >= 0 else dict(base)

        for st_ev in states:
            if not isinstance(st_ev.value, dict):
                continue
            v = {k: x for k, x in st_ev.value.items() if k != "unit"}
            self.pal = self._palette(v) or self.pal
            units = ("L", "R") if st_ev.unit in ("both", "alt") else (st_ev.unit,)
            for u in units:
                las = self.L if u == "L" else self.R
                before = self._apply(las, cur[u])
                cur[u].update(v)
                after = self._apply(las, cur[u])
                if before == after:
                    mute.add("state@%.3f" % st_ev.t_s)
                # unverified bytes
                pat = str(cur[u].get("pattern", "fan"))
                _g, _s, pok, pknown = laser_pattern_bytes(pat)
                if not pknown:
                    dead.add("pattern:%s" % pat)
                elif not pok:
                    unverified.add("pattern:%s" % pat)
                cname = str(cur[u].get("color", "white"))
                cb, ver = laser_color_byte(cname, self.pal)
                if cb < 0:
                    dead.add("color:%s" % cname)
                elif not ver:
                    unverified.add("color:%s" % cname)
                if float(cur[u].get("draw", 0) or 0) > 0 \
                        and not laser_capability("draw_band1"):
                    unverified.add("draw (CH16 manual band unmeasured)")
                if float(cur[u].get("yflip", 0) or 0) > 0 \
                        and not laser_capability("yflip_cut"):
                    unverified.add("yflip (CH12 cleanliness assumed, never "
                                   "measured)")
                # L14: what the extent rule did to the authored size
                want = float(cur[u].get("size", 0.5) or 0.0)
                got = las.ch[las.SIZE] / 255.0
                if abs(want - got) > 0.05:
                    extent.append("%.3f s %s: authored %.2f -> rendered %.2f"
                                  % (st_ev.t_s, u, want, got))
        # every distinct (dim, value-class, STATEMENT IN FORCE) an event
        # uses must move a byte.
        #
        # The statement belongs in the key (engine_integration.json open
        # issue 3). Keying on (dim, value-class) alone renders only the
        # FIRST event of each dimension in the whole show, so a dimension a
        # later statement CAPTURES is never probed again: the probe
        # authored an off-grid `angle 0.22` at 205.050 s, bar 70's
        # statement had already set `spin`, and `spin` owns CH10 for the
        # rest of the show — the event had no byte to move and L11 passed,
        # because the only angle event ever rendered was the one authored
        # before the spin. `state_at` already exists for exactly this
        # reason; the dedupe now uses it, so the question the row asks is
        # "does this dimension render ON THE PICTURE IT IS PAINTED ON".
        for e in events:
            if e.track != "lasers" or e.kind == "state" or e.control:
                continue
            if e.dim not in LANE_KINDS["lasers"]:
                continue        # `flash` / `dim` on the laser surface are
                                # the MOMENT question, not the byte one
            u = "R" if e.unit == "R" else "L"
            st = state_at(e.t_s, u)
            key = (e.dim, str(e.value)[:16] if e.dim in _TOKEN_LANES
                   or e.dim == "gate" else "", _state_key(st))
            if key in seen:
                continue
            seen.add(key)
            self.n_names += 1
            las = self.L if u == "L" else self.R
            if not st.get("lit", True) and e.dim not in ("lit",):
                continue          # nothing is painted on a dark unit
            before = self._apply(las, st)
            after = self._event_bytes(las, st, e)
            if before == after:
                # Does this DIMENSION have a renderer at all? That is the
                # question root cause 3 was really about — `beam_whip` had
                # none. A dimension that moves a byte against a contrasting
                # value is implemented; this particular event just restated
                # what was already there.
                if self._dim_renders(las, st, e):
                    mute.add("%s:%s@%.3f" % (e.dim, str(e.value)[:12], e.t_s))
                else:
                    dead.add("%s:%s" % (e.dim, str(e.value)[:16]))
            if e.dim == "yflip" and not laser_capability("yflip_cut"):
                unverified.add("yflip (CH12 cleanliness assumed)")
            if e.dim == "draw" and not laser_capability("draw_band1"):
                unverified.add("draw (CH16 manual band unmeasured)")
            if e.dim == "pattern":
                pat = str(e.value)
                _g, _s, pok, pknown = laser_pattern_bytes(pat)
                if not pknown:
                    dead.add("pattern:%s" % pat)
                elif not pok:
                    unverified.add("pattern:%s" % pat)
                if not laser_capability("pattern_chop"):
                    unverified.add("pattern chop (the clone's mid-scan "
                                   "switch is unmeasured)")
            if e.dim == "color":
                cb, ver = laser_color_byte(str(e.value), self.pal)
                if cb < 0:
                    dead.add("color:%s" % e.value)
                elif not ver:
                    unverified.add("color:%s" % e.value)
        return dead, unverified, extent, mute

    _CONTRAST = {"size": (0.1, 0.9), "x": (0.1, 0.9), "y": (0.1, 0.9),
                 "angle": (0.0, 0.5), "yflip": (0.0, 1.0), "draw": (0, 60),
                 "lit": (0.0, 1.0)}

    def _dim_renders(self, las, st: dict, e) -> bool:
        """Is this DIMENSION implemented — i.e. can any value of it move a
        byte? Proved against the same statement with two contrasting
        values, so the answer is about the renderer and not about this
        event's own redundancy."""
        lo_hi = self._CONTRAST.get(e.dim)
        if lo_hi is None:
            return e.dim in ("color", "pattern", "gate", "symmetry")
        a, b = lo_hi
        s1, s2 = dict(st), dict(st)
        if e.dim == "lit":
            s1["lit"], s2["lit"] = False, True
        else:
            s1[e.dim], s2[e.dim] = a, b
        return self._apply(las, s1) != self._apply(las, s2)

    def _event_bytes(self, las, st: dict, e) -> list:
        """The statement with this ONE event applied on top."""
        over = dict(st)
        if e.dim == "gate":
            over["lit"] = False
        elif e.dim == "lit":
            over["lit"] = bool(float(e.value or 0.0))
        elif e.dim in ("size", "x", "y", "angle", "yflip", "draw"):
            try:
                over[e.dim] = float(e.value)
            except (TypeError, ValueError):
                return self._apply(las, over)
        elif e.dim in ("color", "pattern"):
            over[e.dim] = str(e.value)
        elif e.dim == "symmetry":
            over["x"] = 1.0 - float(over.get("x", 0.5) or 0.0)
        return self._apply(las, over)


def check_laws(show) -> LawReport:
    """The gate, as a report: PASS/FAIL per law, with the numbers."""
    return _Laws(show).run()


# ══════════════════════════════════════════════════════════════════════
# 7. Registry + CLI
# ══════════════════════════════════════════════════════════════════════

def shows_dir() -> Path:
    d = getattr(cfg, "TIMECODE_SHOWS_DIR", "")
    if d:
        return Path(d)
    return Path(__file__).resolve().parent.parent / "docs" / "shows"


def load_registry(directory=None, *, expectations: str = "cache") -> tuple:
    """(shows, errors) for every docs/shows/*.timecode.json.

    A file that fails validation is REPORTED and skipped: one broken show
    file must never keep the other one — or the reactive show — off the air.
    Files whose name starts with '_' are references for the designers (the
    schema example), not shows to arm.
    """
    d = Path(directory) if directory else shows_dir()
    shows, errors = [], []
    if not d.exists():
        return shows, errors
    for p in sorted(d.glob("*.timecode.json")):
        if p.name.startswith("_"):
            continue            # a designers' reference, not a show to arm
        try:
            shows.append(load_show(p, expectations=expectations))
        except TimecodeError as e:
            errors.append(str(e))
        except Exception as e:      # noqa: BLE001 - never fatal at boot
            errors.append("%s: %s" % (p, e))
    resolve_song_keys(shows)
    return shows, errors


# ══════════════════════════════════════════════════════════════════════
# 8. Identity resolution (v1.3) — which show file is THIS song?
# ══════════════════════════════════════════════════════════════════════

def fp_db_path() -> Path:
    """The fingerprint index the live server recognises songs against."""
    try:
        from songbrain import paths as sb_paths
        p = Path(str(sb_paths.FP_DB_PATH))
        if p.exists():
            return p
    except Exception:               # noqa: BLE001 - songbrain is optional
        pass
    return Path(__file__).resolve().parent.parent / "songbrain" / "db.npz"


def resolve_song_keys(shows, *, db=None) -> int:
    """Fill `resolved_key` on every show from the fingerprint DB, by file.

    The DB stores one row per indexed WAV — `files` ('INZO - Overthinker
    .wav') beside `song_keys` ('59a38abe993e55fa') — and the live
    `song_id` is that content key verbatim. So resolving the show's own
    `source_file` against that list, once, at registry load, converts
    every later identity check from a name comparison into a hash
    comparison. Returns how many shows were resolved.

    Never fatal and never noisy: a missing DB, an unreadable one, or a
    WAV that was never indexed all leave `resolved_key` empty and the
    name ladder in charge, which is exactly the pre-v1.3 behaviour.

    An AMBIGUOUS file name (two DB rows, two different keys, same
    basename) resolves to nothing and says so — the same refusal the
    tolerant title rule makes, for the same reason.
    """
    shows = [s for s in (shows or ()) if s is not None]
    if not shows:
        return 0
    p = Path(db) if db is not None else fp_db_path()
    # Idempotent, and SILENT when it is a repeat: load_registry resolves
    # and then attach_timecode resolves again (so the guarantee holds for
    # every caller, including a test that builds a registry by hand). The
    # second pass must not re-narrate the boot log.
    stamp = str(p)
    if all(getattr(s, "key_db", "") == stamp for s in shows):
        return sum(1 for s in shows if s.resolved_key)
    try:
        with np.load(str(p), allow_pickle=False) as z:
            files = [str(x) for x in z["files"]]
            keys = [str(x) for x in z["song_keys"]]
    except Exception as e:          # noqa: BLE001 - the rig boots without it
        log.info("TIMECODE identity: no fingerprint DB at %s (%s) — show "
                 "files fall back to name matching", p, e)
        return 0
    by_base: dict = {}
    by_norm: dict = {}
    for f, k in zip(files, keys):
        if not k:
            continue
        base = os.path.basename(f.replace("\\", "/")).lower()
        by_base.setdefault(base, set()).add(k)
        by_norm.setdefault(_norm_name(os.path.splitext(base)[0]),
                           set()).add(k)
    n = 0
    for s in shows:
        s.resolved_key = ""
        s.key_db = stamp
        base = os.path.basename(str(s.source_file).replace("\\", "/")).lower()
        cand = by_base.get(base) or by_norm.get(
            _norm_name(os.path.splitext(base)[0])) or set()
        if len(cand) == 1:
            s.resolved_key = next(iter(cand))
            n += 1
            if s.song_key and s.song_key != s.resolved_key:
                log.warning("TIMECODE identity: %r authors song_key %s but "
                            "%s is indexed as %s — the AUTHORED key wins "
                            "(fix the show file if that is wrong)",
                            s.song, s.song_key, base, s.resolved_key)
        elif len(cand) > 1:
            log.warning("TIMECODE identity: %r — %s is indexed under %d "
                        "different content keys (%s); resolving none",
                        s.song, base, len(cand), ", ".join(sorted(cand)))
        else:
            log.warning("TIMECODE identity: %r — %s is not in %s, so this "
                        "show can only be recognised by NAME (run "
                        "`python -m songbrain.build_db`)",
                        s.song, base, p.name)
    log.info("TIMECODE identity: %d/%d show file%s carry a content key "
             "(%s)", n + sum(1 for s in shows if s.song_key and not
                             s.resolved_key), len(shows),
             "" if len(shows) == 1 else "s",
             ", ".join("%s=%s%s" % (s.song, s.key or "-",
                                    "" if not s.key
                                    else "[%s]" % s.key_source)
                       for s in shows))
    return n


def resolve_show(shows, title: str, song_id: str = "") -> tuple:
    """(show, how, misses) — the ONE identity ladder.

    `how` is "key" | "title" | "title~" when a show was found, and
    "none" | "ambiguous" when none was. `misses` is the per-show
    near-miss table, populated only on failure (it is what the Director's
    WHY-NOT publishes) — computing it costs a few regexes and only ever
    happens on the once-per-song failure path.
    """
    reg = tuple(s for s in (shows or ()) if s is not None)
    sid = str(song_id or "")
    if not reg:
        return None, "none", ()
    # 1. content key: a hash against a hash, immune to every display name
    hits = [s for s in reg if sid and s.key and sid == s.key]
    if len(hits) == 1:
        return hits[0], "key", ()
    if len(hits) > 1:
        return None, "ambiguous", tuple(s.near_miss(title, sid) for s in reg)
    # 2. the exact name rule (v1), for shows whose WAV is not indexed
    hits = [s for s in reg if s.matches(title, sid)]
    if len(hits) == 1:
        return hits[0], "title", ()
    if len(hits) > 1:
        return None, "ambiguous", tuple(s.near_miss(title, sid) for s in reg)
    # 3. the tolerant name rule — decoration allowed, ambiguity refused
    hits = [s for s in reg if s.title_near(title)]
    if len(hits) == 1:
        return hits[0], "title~", ()
    misses = tuple(s.near_miss(title, sid) for s in reg)
    if len(hits) > 1:
        return None, "ambiguous", misses
    return None, "none", misses


def _cli_validate(paths, build: bool) -> int:
    rc = 0
    for path in paths:
        try:
            show, warns = validate_file(path, build=build)
        except TimecodeError as e:
            print("FAIL  %s" % e)
            rc = 1
            continue
        print("OK    %s" % path)
        print("      %s | %.4f BPM, %d beats/bar, downbeat0 %.4f s, bar %.4f s"
              % (show.song, show.bpm, show.beats_per_bar, show.downbeat0_s,
                 show.bar_s))
        print("      %d cues, %d anchors, confirm_n %d, tol %.0f ms%s"
              % (len(show.cues), len(show.anchors), show.confirm_n,
                 show.tol_ms,
                 ", expectations cached" if show.expectations is not None
                 else ", NO expectations"))
        tracks: dict = {}
        for c in show.cues:
            tracks[c.track] = tracks.get(c.track, 0) + 1
        print("      tracks: %s" % ", ".join("%s x%d" % (k, tracks[k])
                                             for k in sorted(tracks)))
        for w in warns:
            print("WARN  %s" % w)
    return rc


def _cli_cuesheet(paths, write: bool) -> int:
    rc = 0
    for path in paths:
        try:
            show, warns = validate_file(path)
        except TimecodeError as e:
            print("FAIL  %s" % e)
            rc = 1
            continue
        md = cue_sheet_md(show, warns)
        if write:
            out = Path(show.path).with_name(
                Path(show.path).name.replace(".timecode.json", "_show.md"))
            out.write_text(md, encoding="utf-8")
            print("wrote %s" % out)
        else:
            print(md)
    return rc


def _cli_expand(paths) -> int:
    """`expand` — write <song>.timecode.expanded.json and say what is in it.

    The expansion is the artefact the whole gate agrees on: the validator
    computes every §5 metric on it, eval_show matches every row of it to a
    wire byte delta, and a human reads it to know exactly what will fire.
    """
    rc = 0
    for path in paths:
        try:
            show = load_show(path, expectations="off")
        except TimecodeError as e:
            print("FAIL  %s" % e)
            rc = 1
            continue
        out = write_expanded(show)
        las = [e for e in show.expanded if e.track == "lasers"]
        by_dim: dict = {}
        for e in las:
            by_dim[e.dim] = by_dim.get(e.dim, 0) + 1
        print("OK    %s" % path)
        print("      %d authored cue(s) -> %d event(s), %d dispatched"
              % (len(show.source_cues), len(show.expanded), len(show.cues)))
        print("      lasers %d (%s)"
              % (len(las), ", ".join("%s x%d" % (k, by_dim[k])
                                     for k in sorted(by_dim)) or "none"))
        for track in ("movers", "ceiling", "triangle"):
            n = sum(1 for e in show.expanded if e.track == track)
            if n:
                print("      %-9s %d" % (track, n))
        print("      wrote %s" % (out or "(nothing)"))
    return rc


def _cli_laws(paths) -> int:
    """`laws` — the gate, as a verdict. PASS/FAIL per law, with numbers."""
    rc = 0
    for path in paths:
        try:
            show, _warns = validate_file(path)
        except TimecodeError as e:
            print("FAIL  %s" % e)
            rc = 1
            continue
        rep = show.laws
        print("== %s (%s authority) ==" % (show.song, show.authority))
        print(rep.as_text())
        print("-- %s: %d failed, %d warned"
              % ("READY" if rep.ok else "NOT READY", len(rep.failures),
                 len(rep.warnings)))
        if not rep.ok and show.authority == "exclusive":
            rc = 1
    return rc


def _cli_anchors(paths, build: bool) -> int:
    rc = 0
    for path in paths:
        try:
            show = load_show(path, expectations="build" if build else "cache")
        except TimecodeError as e:
            print("FAIL  %s" % e)
            rc = 1
            continue
        exp = show.expectations
        if exp is None:
            print("FAIL  %s: no expectations (run `precompute`)" % path)
            rc = 1
            continue
        print("%s -- %d anchors from %s" % (show.song, len(exp), exp.source))
        for i, a in enumerate(show.anchors):
            j = exp.index_of(a.t)
            riv = float(exp.rival[j]) if j >= 0 else float("nan")
            bar, b16 = show.grid_at(a.t)
            flag = "  <-- AMBIGUOUS" if riv > float(getattr(
                cfg, "TIMECODE_ANCHOR_WEAK_RIVAL", 0.84)) else ""
            cal = float(exp.skew[j]) if j >= 0 else 0.0
            slope = float(exp.skew_slope[j]) if j >= 0 else 0.0
            raw = float(exp.skew_raw[j]) if j >= 0 else 0.0
            if abs(cal) > 0.0:
                cal_s = "cal %+5.1f ms" % (cal * 1000.0)
            elif slope < cal_min_slope():
                cal_s = "cal    -      (flat, %.4f)" % slope
            elif abs(raw) > CAL_MAX_S:
                cal_s = "cal REFUSED (%+.0f ms over cap)" % (raw * 1000.0)
            else:
                cal_s = "cal   0.0 ms"
            print("  %d  t=%9.3f  bar %5d.%04.1f  rival %.3f  %s%s"
                  % (i, a.t, bar, b16, riv, cal_s, flag))
            if a.note:
                print("       %s" % a.note[:110])
    return rc


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip().split("CLI (the designers' tool):")[-1].strip())
        print("\n  precompute <file>   measure the anchors from the WAV and "
              "write the .anchors.npz sidecar")
        print("  cuesheet <file> [--write]   the show on paper "
              "(docs/shows/<song>_show.md)")
        print("  expand <file>       expand every pattern and gesture into "
              "<song>.timecode.expanded.json")
        print("  laws <file>         the L1-L16 gate, PASS/FAIL per law with "
              "the numbers")
        return 0
    cmd, rest = argv[0], argv[1:]
    write = "--write" in rest
    rest = [a for a in rest if not a.startswith("--")]
    if not rest:
        print("usage: python -m show.timecode %s <file.timecode.json>" % cmd)
        return 2
    if cmd == "validate":
        return _cli_validate(rest, build=False)
    if cmd == "precompute":
        return _cli_validate(rest, build=True)
    if cmd == "cuesheet":
        return _cli_cuesheet(rest, write=write)
    if cmd == "anchors":
        return _cli_anchors(rest, build=False)
    if cmd == "expand":
        return _cli_expand(rest)
    if cmd == "laws":
        return _cli_laws(rest)
    print("unknown command %r (validate | precompute | cuesheet | anchors | "
          "expand | laws)" % cmd)
    return 2


if __name__ == "__main__":                              # pragma: no cover
    raise SystemExit(main())
