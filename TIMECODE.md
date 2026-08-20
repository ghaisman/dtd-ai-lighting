# TIMECODE — hand-authored show contract (v1.4, 2026-08-20)

> **v1.4 (2026-08-20)** — one amendment, forced by the last untested gap in
> the chain: every gate, and every version above, verified the hard lock
> DIGITALLY — the library file against a replay of itself. The user plays
> songs through SPEAKERS into a MIC. Measured through a modelled
> speaker→room→mic chain at the ordinary end of realistic (±6 dB tilt, room
> modes to ±8 dB, 15–25 dB SNR, RT60 0.3 s), the v1.3 anchor patch lost up
> to 0.9 of its own score, 19 of 54 anchor confirms fell below their bars,
> and on two anchors a position three seconds WRONG outscored the right one.
> The mechanism is arithmetic: a static transfer function adds the same dB
> offset to every window of the patch, and nothing in v1.3 removed it.
> **§2 now requires invariance to a static per-band gain, and states what
> that costs.** (Recognition — the fingerprinter — was measured over the same
> chain and needed no change: 176/176 correct locks, zero misidentifications.
> logs/gate/roomchain_report.md.)

> **v1.3 (2026-08-20)** — one amendment, forced by the first LIVE test while
> all three release gates were green. §2 opens "when songlock's incumbent is
> a timecoded song" and never said how the room DECIDES that. The code's
> answer was a display-name comparison, and the live server publishes the
> songbrain artifact's name (`auto INZO - Overthinker`) rather than the WAV
> stem the show file is authored against — so for Overthinker the answer was
> permanently "no", REFINING was never entered, LOCKED_HARD was structurally
> unreachable, and not one authored cue could fire. Angst, having no
> artifact, worked; the bug bit exactly the STUDIED songs, which is most of
> the library from here on. Every gate harness fed synthetic titles matched
> against show files built from those same titles, so the identity question
> was a tautology in all three. **§2 now states the identity contract, and
> the engine must be able to SAY when it cannot satisfy it.**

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

**v1.3 — IDENTITY. "A timecoded song" is decided by CONTENT, not by name.**
A show file's identity is the fingerprint DB's **content key** for its
`source_file`, resolved automatically at registry load
(`show.timecode.resolve_song_keys`, matching the show's source basename
against `songbrain/db.npz`'s own `files` list) and compared against the live
`song_id`, which IS that key (`SongLockThread._publish`:
`song_id = db.key_of(sid)`). A show file MAY author `song_key` to override
the resolution; it never needs to. Display names are a FALLBACK ladder
underneath it, in this order, and `show.timecode.resolve_show` is the single
spelling of the whole ladder:

1. **content key** — hash against hash, immune to every display name in the
   chain;
2. **exact normalised name** — the v1 rule, for a WAV that is not indexed;
3. **tolerant name** — one normalised name an ANCHORED prefix or suffix of
   the other, both ≥ `TIMECODE_TITLE_MIN_CHARS` (8). Decoration is added at
   the ends (`auto <name>`, `<name> (radio edit)`); a truncation is not, so
   `Overthink` must not arm the Overthinker show.

**Ambiguity is refused at every rung.** A name that would fit two registered
shows takes NEITHER, and says so. A wrong show is worse than no show.

**v1.3 — the engine must be able to say WHY NOT.** When songlock's incumbent
is LOCKED/DRIFTING/HOLDING above the REFINING confidence floor and no show
file claims it, the Director records a **WHY-NOT** — the live title, the
live `song_id`, and every registered show's near-miss — once per song, and
publishes it through `timecode_state()`. The v1 code returned silently on
that path, so the only symptom of the live failure was an ABSENCE, and an
absence reproduces on no harness and shows on no dashboard. A recognition
contract the room cannot report on is not verifiable, and this one now is.

**v1.4 — the evidence must survive THE ROOM.** The recognition contract is
not a digital one. The songs come out of SPEAKERS and go into a MIC, so
between the library file and the analyzer sit a non-flat transfer function
(speaker response + room modes + mic coloration), the room's noise floor and
its reverb. v1–v1.3 were all verified library-file-against-itself and were
silent about all three.

The anchor patch is therefore **invariant to any static per-band gain**, not
merely to a per-frame one. Each of the patch's five windows is a spectral
shape with its own mean over BANDS removed (that is the AGC, and was always
the contract); v1.4 removes a second mean, over the patch's own five windows
— the anchor's **local spectrum** — so a transfer function, which adds the
same dB offset vector to every window, cancels on both sides before the
cosine. Proved as algebra, not as a tolerance: with the dB floor clear of
the audio's own range the residual is float noise (< 1e-9).

Consequences that are part of the contract:

* the score scale MOVED. The absolute spectral shape of the anchor's
  neighbourhood is no longer in the comparison — it is exactly what the room
  corrupts — so true hits and rivals both fall, and the confirm bar's floor,
  ceiling and margin (`TIMECODE_ANCHOR_CONFIRM`, `_MAX`, `CONFIRM_MARGIN`,
  `RESEED_MARGIN`, `ANCHOR_WEAK_RIVAL`) are re-derived from the MEASURED
  rival population, never carried across a `SIG_VERSION` bump. A sidecar
  built under an older version is refused, as always.
* the calibration's resolvability floor (`TIMECODE_CAL_MIN_SLOPE`) is no
  longer pinned to `TIMECODE_CONFIRM_MOVE_MIN`. They answer different
  questions — one is an offline measurement on a noiseless file, the other
  is a live decision — and the v1.4 curve is steep enough that sharing a
  number leaves real skews uncalibrated.
* an anchor authored on **near-silence** is not usable through a microphone
  and no feature can make it so: the analyzer publishes uint8, and a bar
  whose loudest band is single digits carries the room's noise floor, not
  the music. `python -m show.timecode anchors` prints each anchor's rival
  and calibration; a show designer choosing between two candidate instants
  should prefer the louder one.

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

**v1.3 — a gate that feeds itself its own strings proves nothing about
identity.** Every §2 arm check must use the strings THIS DISK will actually
produce: the real registry, the real `songbrain/db.npz` content keys, the
real `training_data/session_*/songbrain.json` display name, and a view built
by the real `SongLockThread._publish` — never a friendly title invented by
the harness and matched against a show file built from that same title. That
tautology is what let a structurally unreachable hard lock pass three gates.
`tests/test_timecode.py` group 11 is that gate, and it asserts up front that
the v1 exact-name rule still REJECTS the live title, so the regression it
guards cannot quietly stop being reproducible.
