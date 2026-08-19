"""
show.profiles — the six genre profiles (SONGBRAIN.md section 3, R4 rank 2).

A GenreProfile is the parameter sheet the Director and every surface consume
so the same rig plays a RÜFÜS set and a Subtronics set differently ON PURPOSE.
The library census (R4) is ~75 bass/dubstep tracks against ~35 melodic-house:
the profile system, not the default, carries the aggression — the default
stays exactly v2 so an unknown song renders the show everyone already knows.

Numbers are R4 rank 2's concrete sets. Everything here is professional-
practice judgment calibrated to genre convention, NOT measured on this room
(R4 risks): ship these, tune from real nights, don't sweep on no data.

The drop envelope convention (consumed by show/director.py::_drop_envelope):

    hit_s            full-blast phase length (env = 1.0)
    burst_s          age at which the burst ENDS (env decays 1.0 -> 0.65,
                     the v2 shape). For the default this is DROP_BURST_S,
                     which config keeps equal to BERSERK_DROP_S by design.
    sustain_level    0 = no sustain phase (v2 exact: burst -> tail).
                     > 0 = a dnb/dubstep drop is a 16-32 bar SECTION, so the
                     envelope holds a plateau at this level from burst end
                     until the known section end (locked timeline) or an
                     energy collapse (unknown) — decay-to-zero reads dead.
    tail_s           DECAY DURATION of the tail (env -> 0), appended after
                     the burst (no sustain) or after the sustain ends.
                     The v2 default keeps its historical shape: tail ends at
                     DROP_TAIL_S absolute, i.e. decay = TAIL - BURST.

`soft_drop` marks the house bloom variant: surfaces render the hit as a 1-bar
bloom to the palette accent + a canopy GLIDE — no white slam, no strobe.
`halftime` tells surfaces to derive every chase/step rate from the half-tempo
(a 174 BPM dnb groove pulses at 87). `wub_follow` licenses the 40-120 Hz
follower (`frame.wub`) to drive ceiling brightness / mover dimmer / laser
size during the drop sustain — the dubstep signature.

Palette families reference show/palettes.py names. candy/aurora/ember/toxic/
voltage are R4 rank 5's NEW palettes (S5's file); until they land, families
listing them simply resolve through palettes.get()'s safe fallback, so a
profile can name tomorrow's colour today without risking the room.
"""
from __future__ import annotations

from dataclasses import dataclass

import config as cfg

# ── config (getattr defaults so an older config.py still loads) ───────
_HIT_S = float(getattr(cfg, "DROP_HIT_S", 0.5))
_BURST_S = float(getattr(cfg, "DROP_BURST_S", getattr(cfg, "BERSERK_DROP_S", 2.6)))
_TAIL_S = float(getattr(cfg, "DROP_TAIL_S", 8.0))

# v4.2 strobe-forward drops (CHOREOGRAPHY §9.4): the bass genres' per-song
# mover strobe budgets RISE (dubstep 10->14, big_room 8->11, dnb 6->9).
# config.STROBE_BUDGET_RAISES is the knob; these numbers are its contract
# defaults. The house 10 Hz cap and every structural fixture cap are
# untouched — a budget prices SECONDS, never rate.
_RAISES = dict(getattr(cfg, "STROBE_BUDGET_RAISES",
                       {"dubstep_bass": 14.0, "big_room": 11.0, "dnb": 9.0}))


def _budget(name: str, default: float) -> float:
    try:
        return float(_RAISES.get(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class GenreProfile:
    name: str
    label: str
    # ── room level ──
    cruise_dim: float           # the profile's steady-state room level 0..1
    trench_depth: float         # pre-drop trench floor (absolute, < cruise)
    # ── motion ──
    motion_scale: float         # 1.0 = v2 speeds; 0.5 = half-speed glides
    glide_period_s: float       # typical lit-glide period for this genre
    # ── strobe discipline (fixture caps stay structural regardless) ──
    strobe_budget_s: float      # per-song wall-clock strobe allowance
    strobe_max_hz: float        # profile cap (house rule <= 10 Hz holds)
    # ── drop envelope (see module docstring for the convention) ──
    drop_hit_s: float
    drop_burst_s: float
    drop_sustain_level: float   # 0 = exact v2 envelope
    drop_tail_s: float          # tail DECAY duration
    # ── colour ──
    palette_family: tuple       # show/palettes.py names, preference order
    color_cadence_phrases: int  # palette rotation cadence (0 = hold)
    # ── lasers ──
    laser_family: tuple         # preferred cue names
    # ── genre switches ──
    halftime: bool              # chase/step rates derive from half-tempo
    wub_follow: bool            # frame.wub drives dimmers in drop sustain
    soft_drop: bool             # house bloom variant: no white slam/strobe
    ceremony_cap: int           # highest ceremony level this genre wears
    # ── v4 drop arcs (CHOREOGRAPHY 8.3; RC rec 2) ──
    # The vibe-default arc rotation for UNPLANNED drops (reactive, manual,
    # BIG DROP) and the pool the plan compiler cycles for planned ones.
    # Always >= 2 entries when non-empty so "never the same arc twice in a
    # row" holds by construction; () = this genre runs no arc (tech_house —
    # its cap stands), which is also the drop_arc=='' identity path.
    arc_cycle: tuple = ()
    # 8.3 auto-extend: "locked = artifact section end (exists); big_room
    # GAINS sustain_level 0.7". True = the plateau applies only when a
    # KNOWN section end was latched (a locked, scheduled slam); an
    # unlocked reactive drop keeps the v2 envelope and relies on the
    # heuristic promotion — which keeps the unknown-song fallback
    # byte-identical to v3 for this genre.
    sustain_locked_only: bool = False


# The default IS v2: envelope numbers come straight from config so with an
# unknown song nothing about the shipped show changes (fallback doctrine).
_DEFAULT = GenreProfile(
    name="default", label="Default (v2)",
    cruise_dim=0.65, trench_depth=0.30,
    motion_scale=1.0, glide_period_s=6.0,
    strobe_budget_s=8.0, strobe_max_hz=10.0,
    drop_hit_s=_HIT_S, drop_burst_s=_BURST_S,
    drop_sustain_level=0.0, drop_tail_s=max(0.0, _TAIL_S - _BURST_S),
    palette_family=("dusk", "ocean", "bloodmoon", "ultra", "mono", "jungle"),
    color_cadence_phrases=4,
    laser_family=("ambient_lines", "sky_fan", "beat_step"),
    halftime=False, wub_follow=False, soft_drop=False,
    ceremony_cap=2,
    # RC gives no default-vibe arc; chase/strobe is the judgment call — the
    # unknown-song drop is exactly the one RC rec 4's promotion exists to
    # save, and it needs an arc to ride (deviation recorded, 11.2).
    arc_cycle=("chase", "strobe"),
)

PROFILES: dict[str, GenreProfile] = {
    p.name: p for p in (
        _DEFAULT,
        # Kylie, Glass Animals, Disclosure — colour-FORWARD, chorus-led.
        GenreProfile(
            name="party_pop", label="Party Pop",
            cruise_dim=0.65, trench_depth=0.35,
            motion_scale=1.0, glide_period_s=6.0,       # 4-8 s glides
            strobe_budget_s=3.0, strobe_max_hz=8.0,     # chorus hits only
            drop_hit_s=0.3, drop_burst_s=1.2,
            drop_sustain_level=0.0, drop_tail_s=4.0,
            palette_family=("dusk", "ultra", "ocean", "candy"),
            color_cadence_phrases=2,                    # rotate every chorus
            laser_family=("sky_fan", "beat_step"),      # no rainbow
            halftime=False, wub_follow=False, soft_drop=False,
            ceremony_cap=2,
            arc_cycle=("chase", "strobe"),   # RC: party_pop -> A (+B alternate)
        ),
        # RÜFÜS, Ben Böhmer, Tinlicker, ODESZA — restraint IS the look.
        GenreProfile(
            name="house_melodic", label="Melodic House",
            cruise_dim=0.50, trench_depth=0.30,
            motion_scale=0.5, glide_period_s=16.0,      # 8-30 s, pose/phrase
            strobe_budget_s=1.0, strobe_max_hz=8.0,     # zero for most tracks
            drop_hit_s=0.8, drop_burst_s=4.0,
            drop_sustain_level=0.5, drop_tail_s=12.0,   # soft-drop bloom
            palette_family=("dusk", "ocean", "aurora", "ember"),
            color_cadence_phrases=8,
            laser_family=("ambient_lines",),            # liquid sky
            halftime=False, wub_follow=False, soft_drop=True,
            ceremony_cap=2,
            # RC: house -> E; canopy is the no-strobe alternate that keeps
            # "never the same arc twice" true on multi-drop songs.
            arc_cycle=("soft", "canopy"),
        ),
        # Dimension, Sub Focus, Friction — 170-176 BPM, halftime pulse,
        # drop = SUSTAINED PLATEAU (16-32 bars; decay-to-zero reads dead).
        GenreProfile(
            name="dnb", label="Drum & Bass",
            cruise_dim=0.55, trench_depth=0.25,
            motion_scale=0.9, glide_period_s=8.0,
            strobe_budget_s=_budget("dnb", 9.0), strobe_max_hz=10.0,
            drop_hit_s=0.4, drop_burst_s=2.8,           # ~2 bars at 172 BPM
            drop_sustain_level=0.75, drop_tail_s=6.0,
            palette_family=("ocean", "ultra", "mono"),  # cold / electric
            color_cadence_phrases=4,
            laser_family=("beat_step", "ambient_lines"),
            halftime=True, wub_follow=False, soft_drop=False,
            ceremony_cap=3,
            arc_cycle=("chase", "canopy"),   # RC: dnb -> A/C
        ),
        # Subtronics, Excision, Kai Wachi, SLANDER — the DEEPEST trench, the
        # most violent contrast, and the wub follower is the genre signature.
        GenreProfile(
            name="dubstep_bass", label="Dubstep / Bass",
            cruise_dim=0.55, trench_depth=0.12,         # 0.10-0.15 per R4
            motion_scale=1.0, glide_period_s=6.0,
            # v4.2 (§9.4): 10 -> 14 s; SPATIAL strobes still preferred
            strobe_budget_s=_budget("dubstep_bass", 14.0), strobe_max_hz=10.0,
            drop_hit_s=0.5, drop_burst_s=2.6,
            drop_sustain_level=0.8, drop_tail_s=8.0,    # hold until section end
            palette_family=("bloodmoon", "mono", "toxic", "voltage"),
            color_cadence_phrases=4,
            laser_family=("beat_step", "drop_burst"),
            halftime=True, wub_follow=True, soft_drop=False,
            ceremony_cap=3,
            # RC: dubstep -> D; strobe is the alternate (10 s budget carries
            # it) so consecutive drops never repeat the arc.
            arc_cycle=("wub", "strobe"),
        ),
        # Tiësto, DVBBS, Showtek — the most formulaic builds, SongBrain's
        # easiest wins; the current default envelope already fits.
        GenreProfile(
            name="big_room", label="Big Room",
            cruise_dim=0.62, trench_depth=0.30,
            motion_scale=1.0, glide_period_s=6.0,
            strobe_budget_s=_budget("big_room", 11.0), strobe_max_hz=10.0,
            drop_hit_s=_HIT_S, drop_burst_s=_BURST_S,
            # v4 (CHOREOGRAPHY 8.3 / RC rec 4): the corpus contradicts the
            # old "v2 shape, no sustain" — big_room has the LONGEST drops
            # (med 18, p90 40 bars), so it gains a sustain plateau.
            drop_sustain_level=0.7, drop_tail_s=max(0.0, _TAIL_S - _BURST_S),
            palette_family=("ultra", "bloodmoon", "ocean"),
            color_cadence_phrases=4,
            laser_family=("sky_fan", "beat_step"),
            halftime=False, wub_follow=False, soft_drop=False,
            ceremony_cap=3,                             # full ceremony each drop
            arc_cycle=("strobe", "chase"),   # RC: big_room -> B/A
            sustain_locked_only=True,        # plateau = the LOCKED shape
        ),
        # FISHER, Dom Dolla, Mau P — rolling dimmer waves, restraint reads pro.
        GenreProfile(
            name="tech_house", label="Tech House",
            cruise_dim=0.55, trench_depth=0.45,
            motion_scale=0.7, glide_period_s=10.0,
            strobe_budget_s=0.0, strobe_max_hz=8.0,
            drop_hit_s=0.3, drop_burst_s=1.9,           # a 1-bar accent at ~126
            drop_sustain_level=0.0, drop_tail_s=2.0,    # straight back to groove
            palette_family=("mono", "ocean", "jungle"),
            color_cadence_phrases=8,
            laser_family=("ambient_lines", "beat_step"),
            halftime=False, wub_follow=False, soft_drop=False,
            ceremony_cap=1,
        ),
    )
}

PROFILE_ORDER: list[str] = list(PROFILES.keys())
DEFAULT_PROFILE = "default"


def get(name: str) -> GenreProfile:
    """Profile by name, falling back to the default rather than raising — a
    stale vibe tag in an old artifact must never take the show down."""
    return PROFILES.get(str(name), PROFILES[DEFAULT_PROFILE])


def guess_profile(bpm: float, energy: float, bass_dominant: bool) -> str:
    """Crude live fallback when no song is locked (SONGBRAIN 3: "BPM band +
    energy — crude is fine, 'default' when unsure").

    Deliberately conservative: only the tempo-unambiguous genres are guessed —
    dnb lives alone at 165-182, dubstep's 138-152 needs the bass to actually
    dominate, big_room's 124-132 needs the room to be running hot AND its
    profile is behaviourally identical to the default (same envelope, no
    ceremony without a lock), so a wrong guess there costs nothing.
    party_pop / house_melodic / tech_house share the 110-128 window with half
    the library; guessing among them from BPM alone would reshape the drop
    envelope on a coin flip, so they come only from a locked song's vibe tag.
    """
    if bpm <= 0.0:
        return DEFAULT_PROFILE
    if 165.0 <= bpm <= 182.0 and energy >= 0.35:
        return "dnb"
    if 138.0 <= bpm <= 152.0 and bass_dominant:
        return "dubstep_bass"
    if 124.0 <= bpm <= 132.0 and energy >= 0.55:
        return "big_room"
    return DEFAULT_PROFILE


# ── v4 energy-adaptive floors (CHOREOGRAPHY 8.4 R7) — the Director-side
# hooks the surfaces consume so the numbers live in exactly one place. ──
def dim_floor(loud: float) -> float:
    """Steady-look dimmer floor as a function of frame.loud (RD R7: the
    measured peak look sat at 0.24-0.34 mean — the hot look read dim).
    Surfaces apply it to groove/peak dimmers: floor = 0.22 + 0.35 * loud."""
    l = 0.0 if loud < 0.0 else 1.0 if loud > 1.0 else float(loud)
    return 0.22 + 0.35 * l


def motion_scale_for(profile: GenreProfile, look: str) -> float:
    """Effective motion scale for a look (RD R7): clamped >= 0.7 while the
    room is in the peak look, so a slow genre (house motion_scale 0.5,
    measured 22 deg/min tilt travel) still moves when it is hot. The 0.5
    arc/s lit ceiling is untouched — this moves authored speed only."""
    ms = float(profile.motion_scale)
    return max(0.7, ms) if look == "peak" else ms
