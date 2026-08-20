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
"""
from __future__ import annotations

import bisect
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
    },
    "lasers": {
        "cue":      _A(("name",), (), True),    # set_laser_override
        "dim":      _A(("level",), (), True),   # set_dim("lasers")
        "arm":      _A(("on",), (), True),      # arm_lasers
    },
    "ceiling": {
        "program":  _A(("name",), (), True),    # set_led_override
        "dim":      _A(("level",), (), True),   # set_dim("ceiling")
    },
    "triangle": {
        # The booth triangle is a pure renderer: it obeys the room-shared
        # moment clock and nothing else. So its authored voice IS a moment,
        # fired with the triangle's own transport lead.
        "moment":   _A(("name",), ("bars",), False),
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
        "hit":      _A((), ("moment", "bars", "keys", "white", "surfaces"),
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

    @property
    def is_state(self) -> bool:
        spec = TRACK_ACTIONS.get(self.track, {}).get(self.action)
        return bool(spec and spec["state"])

    @property
    def key(self) -> tuple:
        """State identity: two cues with the same key set the same dial, so
        only the LATEST one <= position needs re-asserting."""
        if self.track == "look":
            return ("look", self.action)
        return (self.track, self.action)

    def lead_s(self) -> float:
        """How early this cue must be dispatched for its light to land ON
        the authored instant: the largest transport lead among the surfaces
        it speaks through. State cues are scene changes, not hits — they
        take no lead (and would look wrong nudged off their own bar)."""
        if self.is_state:
            return 0.0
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
    return Cue(i=i, t_s=float(t_s), label=label, track=track, action=action,
               params=params, dur=dur, at=dict(at), off_grid=off_grid,
               bar=float(bar), beat16=float(beat16))


def _check_params(track: str, action: str, params: dict, where: str,
                  path: str) -> None:
    """Type/range checks that do not need the Director's registries (those
    are WARNINGS in validate_file, never load errors: a show file authored
    against a newer surface vocabulary must still load)."""
    if "level" in params:
        _num(params["level"], "%s.params.level" % where, path, lo=0.0, hi=1.0)
    if "bars" in params:
        _num(params["bars"], "%s.params.bars" % where, path, lo=1.0, hi=64.0)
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

    bits = {"beats_per_bar": bpb, "downbeat0_s": downbeat0,
            "beat_s": 60.0 / bpm}
    raw_cues = _req(raw, "cues", "show", list, p)
    cues = [_parse_cue(c, i, bits, p) for i, c in enumerate(raw_cues)]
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
        notes=str(raw.get("notes", "") or ""))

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
        lo = self.show.next_index(pos - self._max_lead - half)
        hi = self.show.next_index(pos + self._max_lead + half)
        for c in self.show.cues[lo:hi + 1]:
            if c.i in self._fired:
                continue
            if pos + half < c.t_s - c.lead_s():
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
        if not c.off_grid:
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
    L.append("| cues | %d |" % len(show.cues))
    if show.duration_s > 0.0:
        L.append("| duration | %.3f s |" % show.duration_s)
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
    for c in show.cues:
        params = ", ".join("%s=%s" % (k, c.params[k]) for k in sorted(c.params))
        grid = "%d.%04.1f%s" % (int(c.bar), c.beat16, " *" if c.off_grid else "")
        L.append("| %d | %.3f | %s | %s | %s | %s | %s |"
                 % (c.i, c.t_s, grid, c.track, c.action,
                    c.label.replace("|", "/"), params or ""))
    L.append("")
    L.append("`*` = authored OFF-GRID (`at.t_s`): the cue is written to the "
             "SOUND, not the bar line.")
    if warns:
        L.append("")
        L.append("## Validator notes")
        L.append("")
        for w in warns:
            L.append("- %s" % w)
    L.append("")
    return "\n".join(L)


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
    print("unknown command %r (validate | precompute | cuesheet | anchors)"
          % cmd)
    return 2


if __name__ == "__main__":                              # pragma: no cover
    raise SystemExit(main())
