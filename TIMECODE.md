# TIMECODE — hand-authored show contract (v1, 2026-08-20)

**Status: build contract.** Annexes: docs/shows/inzo_overthinker_timeline.json +
_evidence.md, docs/shows/inzo_angst_timeline.json + _evidence.md (verified
landmark tables — NORMATIVE; every time in a show file must trace to one), and
the timecode craft brief (analysis workflow result; its authoring laws + density
tables are NORMATIVE for the show designers). User intent: "looks like a person
deliberately pre-programmed this."

## 1. Show file — docs/shows/<song>.timecode.json

{ song, source_file, grid: {bpm, downbeat0_s, constant: true},
  hard_lock: { anchors: [{t, feature_note}] (the timeline's
    fingerprint_landmarks), confirm_n: 3, tol_ms: 60 },
  cues: [ {at: {bar, beat16} | {t_s}, label, track, action, params, dur?} ] }

- `at.bar/beat16` = authored on the verified grid (bar floats allowed);
  `at.t_s` = absolute seconds for OFF-GRID hits (e.g. Overthinker DROP 2B at
  202.728 — the slam drags 65 ms behind bar 76; author to the SOUND, not the
  grid). Loader precomputes every cue to seconds via the grid once.
- `track` ∈ {look, movers, lasers, ceiling, triangle, moment, ceremony,
  room, accent} — cue actions ride EXISTING machinery (set look/program/cue/
  pose/moment/arc/hit-variant/room_dim/strobe grants); `accent` = a one-shot
  scheduled multi-surface hit at the exact instant (the timecode signature:
  syncopated hits reactive systems cannot do). Craft law: author ARRIVALS,
  delegate per-beat texture to the running programs.
- All v4 safety/legality laws bind unchanged (budgets, one-fast-voice, dark
  gaps, extent, two-band tilt, gasp gating). Hand authorship changes WHO
  chooses, never what is legal.

## 2. Hard lock (the user's recognition contract)

When songlock's incumbent is a timecoded song: enter REFINING — at each
authored anchor instant, compare live band-energy signature against the
precomputed expectation from the source file (the anchors were chosen for
unique spectral signatures); a match within tol_ms confirms, a strong miss
re-seeds position search around the fingerprint estimate. After confirm_n
consecutive confirms → **LOCKED_HARD**: timeline_conf pinned high, rival
switching DISABLED, sticky-coast demotion DISABLED, position advances on the
grid clock with only micro phase nudges (≤20 ms) from subsequent anchors;
exit ONLY by manual relock, panic, song end + grace, or total silence >10 s.
Before LOCKED_HARD the generative show runs normally — no cue fires on an
unconfirmed position (a wrong timecode cue is worse than none).

## 3. Playback

TimecodePlayer (Director-side): on LOCKED_HARD with a show file loaded, the
authored cue list conducts; generative machinery renders under it (delegated
sections). Missed-cue policy: on a position jump (late lock/nudge), fire
nothing retroactively; resume at the next cue ≥ position; state-type cues
(look/program) are re-asserted from the latest one ≤ position so mid-song
locks land in the right scene. All cues also dispatchable for bench preview
(/show/timecode/{song}/preview/{t}).

## 4. Verification

Render BOTH shows end-to-end against the actual WAVs through the real
analyzer+Director+surfaces (eval_show sweep machinery): every cue fires within
±1 frame of its authored instant; anchor confirms happen at the authored
times; a deliberately mis-seeded position (±3 s) is corrected by anchors
before any cue fires; LOCKED_HARD survives synthetic famines and rival
injections; suites all green. The show reads on paper: a human-readable
docs/shows/<song>_show.md cue sheet generated alongside each json.
