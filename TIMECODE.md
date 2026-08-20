# TIMECODE — hand-authored show contract (v1.1, 2026-08-20)

> **v1.1 (2026-08-20)** — three amendments, all forced by the section 4 gate
> run against the real WAVs (logs/timecode_gate.json). They change the
> CONTRACT, not just the code, so they are written into the sections they
> belong to and marked `v1.1` inline:
>
> 1. **§1** `look: auto` / `palette: auto` release the pin, like every other
>    track. Before v1.1 a show file could pin a look but never hand it back.
> 2. **§2** the anchor evidence's timestamp convention is now normative (the
>    live analyzer's, not the offline window's), and `confirm_n` is a
>    per-file decision with a stated cost, not a house default of 3.
> 3. **§3** during a drop envelope the structural promotion OVERLAYS an
>    authored look pin and hands it back at the tail: **an authored look
>    states the scene between slams; the slam machinery owns the slam.**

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
- **v1.1 — `auto` releases a pin, on EVERY track that takes a name.**
  `{track: look, action: look, params: {name: auto}}` hands the look back to
  the structural engine; same for `look.palette`, and for the
  `movers.program` / `movers.pose` / `lasers.cue` / `ceiling.program` cues
  that already spelled it that way. A pin with no release is a pin for the
  rest of the song: both v1 INZO files pinned `lift` before a drop and never
  let go, and the room played the whole drop section as the build. Author a
  look for the section it describes, then `auto`.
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

**v1.1 — the evidence's timestamp convention is NORMATIVE.** Both halves of
the anchor comparison must name a band frame's instant the way
`AudioAnalyzer._process` does: it takes `now` when the HOP_SIZE chunk has
finished arriving and then FFTs the FFT_CHUNK samples ENDING at that
instant, so **a frame's time is the time its window ends**. The offline
sampler indexes `band_frames_from_wav` frame j (which spans
`[j*HOP, j*HOP+NFFT)`) at `j/frame_rate + FFT_CHUNK/SAMPLE_RATE`
(`show.timecode.LIVE_FRAME_LAG_S`, 92.9 ms at 4096/44.1k). v1 indexed it at
the window's START, and every authored cue landed 80-90 ms late on both
shows; the confirm scan only searches ±tol_ms, so the true alignment sat
outside the search window and, through a real speaker→mic chain, the lock
never armed at all. The convention is part of the sidecar cache key, and
`SIG_VERSION` refuses every sidecar built under an older one.
Room latency (speaker→mic→capture) is deliberately NOT modelled: it is a
constant on both the fingerprint's position estimate and the band ring —
they are the same microphone — so it cancels in a comparison that only ever
measures live-against-position.

**v1.1 — a confirm moves the position only over a peak worth moving for.**
Both samplers quantise to the analyzer's 11.6 ms frame grid, so the top of a
confirm scan is a plateau; an anchor over a slow passage can be flat to
0.002 of score across the whole ±tol window. Taking its argmax applies
measurement noise as a correction and drags the next anchor's search with
it. The winner must beat *staying put* by `TIMECODE_CONFIRM_MOVE_MIN`, or
the offset is zero. Same doctrine as the re-seed's two bars: refusing to
move is cheaper than moving to the wrong place.

**v1.1 — `confirm_n` is a per-file decision with a stated cost.** The hard
lock cannot arm before the `confirm_n`-th anchor has been heard, and every
cue before that instant is generative on EVERY play — not an edge case, the
normal case. 3 is only a sane default when the first three anchors sit early
and close together; Overthinker's sit at 5.3 / 69.3 / 118.4 s, so
`confirm_n: 3` left 51 of 118 cues (43 %, including both first-half drops)
unreachable, while Angst's `confirm_n: 1` locks at 21.1 s and misses 9 of
102. Either lower `confirm_n` or author an early anchor PAIR a few seconds
apart so the confirms are cheap. `python -m show.timecode validate` prices
this and warns above 10 % of the cue list.

## 3. Playback

TimecodePlayer (Director-side): on LOCKED_HARD with a show file loaded, the
authored cue list conducts; generative machinery renders under it (delegated
sections). Missed-cue policy: on a position jump (late lock/nudge), fire
nothing retroactively; resume at the next cue ≥ position; state-type cues
(look/program) are re-asserted from the latest one ≤ position so mid-song
locks land in the right scene. All cues also dispatchable for bench preview
(/show/timecode/{song}/preview/{t}).

**v1.1 — the slam overlay. An authored look states the scene BETWEEN slams;
the slam machinery owns the slam.** While a drop envelope is live under
LOCKED_HARD, the structural promotion (`impact` on hit/burst, `peak` on
sustain) OVERLAYS a forced look; at the TAIL — the instant the engine would
ask for `afterglow` — the authored pin is handed straight back. Without this
a pinned look silenced the envelope: on the real WAVs every authored
`ceremony.drop` rendered as `mover=build_rise / led=charge /
laser=build_spin`, `drop_slam` / `drop_burst` / `shockwave` never appeared in
either four-minute render, and an `arc: strobe` finale put 0.00 s of strobe
on the wire while the room's meter still billed the licensed windows to
zero. The overlay is reachable ONLY under an active hard lock: with no show
conducting, a look pin short-circuits exactly as it always did, and a
non-timecoded session stays byte-identical with the show registry attached
or empty (§4's hash). It is the slam only — palette pins are never
overlaid, and neither is any other pinned dial.

## 4. Verification

Render BOTH shows end-to-end against the actual WAVs through the real
analyzer+Director+surfaces (eval_show sweep machinery): every cue fires within
±1 frame of its authored instant; anchor confirms happen at the authored
times; a deliberately mis-seeded position (±3 s) is corrected by anchors
before any cue fires; LOCKED_HARD survives synthetic famines and rival
injections; suites all green. The show reads on paper: a human-readable
docs/shows/<song>_show.md cue sheet generated alongside each json.
