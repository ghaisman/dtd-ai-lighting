# INZO - Overthinker v2.2r — test notes (gate 7, 2026-08-21)

The from-scratch laser-forward show, now fitted to the fixture **you measured** (the 2026-08-21 bench: CH14 115–127 with 0 = up, the extent table, the 85-shape wheel). **Lasers pinned at 100 %, movers / ceiling / triangle held at 25 % (only the four impact white-pops on the ceiling break it), movers keep moving, every beat authored, nothing generative runs under the lock.** Gate 7 measured it on the real server four times (clean audio twice, a degraded room chain, a panic mid-drop) and on the wire against the calibrated band: 0 gate refusals, 0 unrequested room changes, arms at ~6 s, CH14 never outside 115–127, every rendered size within 0.004 of the authored one, every shape switch held a 16th. Full numbers: `logs/timecode_gate7.json` (the gate-6 baseline is `logs/timecode_gate6.json`).

## What changed since v2.1 (the show you tested at gate 6)

**The calibration made it a different show.** v2.1 was authored against a guessed Y band (CH14 70–127) and a guessed extent table; your bench measured 12 steps of vertical travel (115–127, inverted) and a line that hangs ~2 bands below its centre at 90°. So:

* **No flyovers, sheet lifts or descents any more** — with 12 steps they were invisible. Motion is in X (wipes at the measured 0.6 span/beat, stairs, punches), **size** (the aperture pumps on every bass note), **shape** (per-note chops — see below), **colour**, **symmetry** (mirror / crossed / canon / opposed / unison) and **yflip cuts** (CH12, verified clean). Every statement sits at one height, the top of the band.
* **No angle sweeps; one spinning statement.** The measured table caps any rotated or spinning pattern very small, so the v2.1 tilts/counter-sweeps are gone. The one spin left is the DROP 2 bars 70–71 **propeller scissor** (tri-blade propeller, opposed spin), authored at the cap 0.50; its stabs go *down* from the cap. L14 (rendered vs authored size) reads 0 on every state, on every frame.
* **The wheel is the palette.** Ring / spiral / clock under the Watts passages; octagon → pentagon → square → triangle tightening through build 1; picture frame, double arch, arch, two lines in build 2; and a distinct chop family per drop that *carries* two bars of each drop: **THE TEETH** (saw wheel / spiky circle, drop 1), **THE ANGLES** (x-cross / v-shape / square, drop 1B), **STARS & BLADES** (star / four-point star / propeller, drop 2), **THE CIRCLES** (segmented circle / squiggly / dashed ellipse / flower, drop 2B). Every round shape sits at the flat cap 0.50 at the top of the band so nothing hangs below the floor you marked.
* **Per-note shape chops are real now** (the bench verified the mid-scan CH5 switch clean to 1/16): on a third of the bass notes the carrier flips to one of the drop's shapes and back; on the snare cracks a polygon with bright vertices snaps in. **Gate 7's one show fix:** every one of those switches now *holds at least a 16th* (150 ms = 6 frames at 40 Hz) — v2.2r as received had 125 ms polygon snaps, chops shortened to 78–113 ms and chops 6 ms apart; on the wire the shortest hold was one frame. They are 167 ms holds now or, where a 16th does not fit, an aperture stab / gate chop / x punch instead. The validator has a new L13 row for it.
* **The white hits land on the flat fan at size 1.0, the ellipse bloom follows at +100 ms** (1B and 2B): two rings at the cap, pumping down on the kicks. Circle/cone resolves to *your* ellipse (geo 0).
* **Wipes cross, un-crosses do not bounce** (revise_ot_v22): under MIRROR the left beam goes to house right and the right beam to house left — they pass through each other; the un-cross is one ramp (L 0.75 → 0.35, R 0.25 → 0.65). Both heads draw every shape upright at CH10 0 (R's angle is opted out of the pair rule once, at 47.67).
* **seg16 / seg32 gradients** carry the 1B bar-40 two-plane sheet and the 2B bar-80 callback at full resolution; the gate floor is the measured 3 frames; x travel 0.6 span/beat.

## How to test (10 minutes)

1. Close QLC+ / anything else sending Art-Net. Haze on (the geometry does not read without it). Lasers aimed above head height, as always — the band you marked is what the show uses.
2. `.venv\Scripts\python.exe soundserver.py` → open <http://localhost:8765>. The boot log prints `TIMECODE ARM "INZO - Overthinker" … 1501 cues / 12 anchors`.
3. Play **INZO - Overthinker** from the top through the normal capture path. Watch the NOW PLAYING chip: **TC REFINING** within ~4 s, **TC HARD** by **~6 s** (the first anchor is the pad entry at 5.335). From there the cue counter climbs the whole song (~1480 cues) and the chip stays TC HARD until the song ends (+8 s grace) — then the generative room takes over again.
4. Things that should be true for the whole song: the laser dim slider reads 100 % and the movers / ceiling / triangle sliders read 25 % (they dip *below* 25 % on authored beats — that is the rhythm echo — and only the ceiling pops *above* it, once per impact). Nothing changes that the show did not write: no look changes, no palette rotation, no hero dims.
5. **PANIC still wins.** Hit PANIC during a drop: every surface dark on the next frame, lasers disarmed, the show releases. RESUME + re-arm the lasers → the room is generative; the show may not re-arm for 30 s (cool-down), then it re-locks on the next anchor (gate 7: panic at 190 s → TC HARD again at 228.5 s, the outro anchor).
6. If the chip says **TC MISMATCH** or never leaves REFINING, the chip beside it says why. RE-SEARCH re-identifies from scratch. Starting the track mid-song is fine: it arms on the next anchor (26.7, 69.3, 90.7, 118.4, 138.3, 160.0, 179.9, 181.2, 202.7, 228.0, 250.0).
7. **Watch the beams' height.** Every lit frame is inside CH14 115–127; the lowest anything reaches is the floor you marked at `ycal`. If the beams still look too high at their lowest, that is calibration follow-up (1) below — not a show setting.

## What you should see at the big moments

| t (s) | bar | what the room does |
|---|---|---|
| 0–26.7 | 0–9 | Watts a cappella: dark, then from 5.33 **one thin cyan ring** (the ellipse, size 0.25) at the top of the band; it rests on the sentence pauses (12.2–21.3). Movers a dim silhouette, ceiling swells on the pauses. |
| 26.7 | 10 | The sub enters: the ring turns **blue** and grows over 2 beats; bar 13 it **splits** (L/R slide to the walls), bar 16 size 0.48. The bed takes the off-beats. |
| 48.0 | 18 | Drums — build 1: a **cyan fan pair** (x 0.25), then dashed-line fans (19), **octagon → pentagon** (20), **square → triangle** (21) — the polygons tighten, all at 0.50 — a yflip cut in 19, a wipe-through in 21. |
| 58.7–66.7 | 22–24 | A **blue sheet (one line, unison)** that **flickers line ↔ dashed line on the snare roll** (four cracks in six, every hold a 16th), compressing as the roll accelerates; gate chops alternate heads, the aperture shrinks on the lead. |
| 66.7 | 25 | Bar −1: two 0.5 s bursts and white stabs, then **everything goes dark for beats 3–4** (movers, ceiling, triangle and lasers all at 0). |
| **69.33** | **26** | **DROP 1:** a white **X** on the flat fan (4 frames) → snaps **RED** at +100 ms → un-crosses at once (one ramp, L left / R right) → stairs on the kick → 8 Hz stab on the snare → **the first shape chop: fan → SAW WHEEL** on the wub at 10.1 → yflip cut on beat 4 → black on the and-of-4. Ceiling white pop on the hit. Bars 28–29 the **saw wheels carry** (chops to spiky circle / fan; triangle-with-vertices snaps on the cracks); bar 29 wipe-through; bar 30 pink. |
| 82.7 | 31 | Hero: the **crossed X on the wide fan**, red, the bass pumping it; bed ducks to 10 %. 86.29 the vocal break: the beams **freeze** 0.8 s. Bar 33 fill: stairs under the snare-fill snaps, void on beat 4. |
| **90.67** | **34** | **DROP 1B:** white X on the wide fan → **PINK + the ELLIPSE BLOOM** (two rings at the cap); the X is **held the whole bar** while the rings pump *down* on the kicks; 8 Hz stab beat 3; a red colour stab is the beat-4 word; **ellipse → X CROSS** chop on the kick 14.17; un-cross on the pickup snare. Bars 36–39 **canon** (right answers left an 8th late) on the rings, an x-cross shape hold in 36, the fan pair back in 37, red + L/R split 38–39; bar 40 the **two-plane sheet + seg-16 gradient**. |
| 114.7 | 43 | Breakdown: cut to black; 128.0 the **cyan line** arrival (keeper); 135.45 a cyan **spiral**; 138.7 the groove returns on a fan pair, squiggly circles in 54, stairs in 58. |
| 160.0 | 60 | Build 2 — a different shape: a **wide fan** carrier, then **picture frame** (61), **double arch** (62), **arch** (63), the pair **converges** to one narrow V (65–66), then **two lines**; bar 67 the plane contracts. No descent — the height is fixed. |
| 178.7–181.3 | 67 | The crux: 179.85 the last spoken line (beams narrow to 0.24), 180.45 pre-hit flash, 180.59 dark, **181.013 the 0.32 s gate — the whole room black**. |
| **181.335** | **68** | **DROP 2 (the big one):** white X → **GREEN**; un-cross over beat 2; left-solo / right-solo alternation on the wub pair; **fan → STAR** chop on the wub 9.4; yflip cut beat 4; black on the wub; **four-point star** on the pickup. Bar 69 fans wide + wipe-through; **bars 70–71 the PROPELLER SCISSOR** (opposed spin, the one rotating picture of the show, bed 10 %), chops to snowflake / pinwheel; bars 72–73 **the STAR carries**, pink, L green / R pink split; bar 74 the wide-fan X slams on the dark downbeat. 200.48 vocal break: freeze. |
| **202.728** | 76 | **DROP 2B — the dragged slam, on the sound (65 ms behind the bar):** ceiling pickup pop at 202.50, white X on the wide fan → **RED + the ellipse bloom** → **ellipse → SEGMENTED CIRCLE** on the first wub, held straight into the **hexagon snap** under the first 8 Hz stab (4.6) while the beams un-cross → canon from the second stab + the **octagon snap** + a yellow stab (8.8) → L yellow split → yflip cut → black on the ghost kick. Bars 77–78 **the segmented circles carry** (chops through the circle family), 78 the fan pair as the accent; 79 finer dashed-line fans; bar 80 the **seg-32 gradient callback**; 81 reverse stairs; 82–83 hero (bed 10 %). |
| 224.0 | 84 | **The four-stab exit:** 2-frame cuts on the music's last four hits, the aperture stepping **down and holding** 0.50 → 0.44 → 0.40 → 0.32 → 0.28, a 3-frame black on the last 8th. |
| 227.95 | — | The music falls away under the voice: lasers cut with it. 234.7 one cyan **clock** (a circle with a hand) under the last sentences; blue from 245.3; it thickens on the swell and widens to 0.50 at the crest 264.0; **ends dark at 266.7**. |

## What is still locked

**Only the write-on (CH16 `draw`).** `.venv\Scripts\python.exe laser_test.py bench` prints it: `draw_band1` / `draw_band2` REFUSED (the manual's CH16 bands, never measured on this clone), plus the colour bands nobody authors (`flow_whole`, `pattern_default`, `rainbow7`, `seg3`, `seg4`). Everything else the v2.1 notes listed as locked — cone/circle, seg16/seg32, yflip, x travel past 0.4, pattern chops — **you unlocked on 2026-08-21** and the show uses all of it. The two places a write-on would go (the 5.334 ring and the 128.001 line) render as plain arrivals until `drawtest` runs; the validator refuses the draw lane, so nothing reaches CH16 (0 on every frame of the wire).

## The two calibration follow-ups

1. **Re-check `ycal` (recal step 1) if the beam at CH14 = 127 was still too high.** 127 is the fixture's lowest manual angle: if at 127 the beam is not yet at the lowest point you would accept above heads, the fixture is **out of range** and no byte fixes it — switch off, tilt both heads down a few degrees on their yokes, and measure the band again. A new band re-fits every extent cap in the show (the sizes are measured in units of that band), so the recal wizard offers the rebuild when the band changes. The show as gated uses 115–127.
2. **Run `drawtest` (recal step 2 / wizard step 10).** Two minutes: walk the CH16 bands, answer whether the shape appears a piece at a time and holds each partial state. `y` writes `draw_verified` and unlocks the write-on for the two arrivals; the builder can then author them without an engine change (`_build_inzo_overthinker.py` → `expand` → `precompute` → `laws`).

Both are `.venv\Scripts\python.exe laser_recal_wizard.py` (the three-step morning session, below); the full wizard is the hour-long version.

## Bench wizard — one command, no paste blocks

Do not run the table above by hand unless you want to. There is a guided version:

```
.venv\Scripts\python.exe laser_bench_wizard.py
```

That is the whole command. It walks all of it in order — safety check and `arm`, then **`ycal`** (the safety band, which is still a guess and is the one step you must not skip), then `loss` (what the units do when the software stops — it decides whether they need a switched outlet), then the three `wheel` sweeps, then the table above, and `extent` last and clearly optional. Before each step it says in plain English what it measures, why the show needs it, what you will see and what to answer.

What it adds over driving `laser_test.py` yourself — it calls the same methods, so the measurements are identical:

* **It saves after every step** to `logs/bench/session.json`. `laser_test.py` keeps tags in memory only, so quitting throws the session away; here you can stop at any prompt and pick up where you left off. Every prompt also takes `skip`, `redo`, `back` and `quit`.
* **It asks the extent class of every shape you name, right when you name it** (fanlike / line / dot, with a one-line rubric and `fanlike` as the safe default), so no hand-classification is left over.
* **It writes the results for you**: `LASER_Y_MIN/MAX/INVERT`, `LASER_PATTERN_TAGS`, `LASER_BENCH_VERIFIED` and (if measured) `LASER_EXTENT_RULE` into `config.py`, and each named shape into `dmx/laser_bench.json` as a verified `patterns` entry. Both files are backed up to `logs/bench/backup_<timestamp>/` first, you approve a unified diff before anything is written, and if the result does not import/parse the backups are restored automatically.
* **It applies the band you just marked immediately**, in memory, so every step after `ycal` is clamped into the band you approved rather than the shipped guess.
* Then it runs `laser_test.py bench` for you and explains what is still refused, and offers to re-run the build → `expand` → `precompute` → `laws` chain.

`--dry-run` walks the whole thing with no hardware, no packets and sandbox copies of the two files (`logs/bench/dryrun/`) — useful for seeing the flow before you stand in the room. Tests: `tests\test_bench_wizard.py`.

## Morning recal — three things, then out

The full wizard is an hour. The morning after, when you already know what you want to look at again, run the short one instead:

```
.venv\Scripts\python.exe laser_recal_wizard.py
```

It does exactly three measurements, numbered `[1/3]`..`[3/3]`, and reuses the big wizard for everything else — the same step runner, the same four control words (`skip` / `redo` / `back` / `quit` at any prompt), the same save-after-every-step session file, the same backup → diff → confirm → verify → auto-restore writer, the same `--dry-run`. Its session is its own (`logs/bench/recal_session.json`); **`logs/bench/session.json` is not touched at all** until the merge step, which gives it the same backup-and-diff treatment as `config.py`.

1. **`ycal` — the vertical band, with today's question.** Not "is the band right" but: at **CH14 = 127**, the fixture's *lowest* manual angle, is the beam at the lowest point you would accept above heads — or is the fixture simply **out of range**, and you would go lower if the channel let you? The step prints that distinction before it measures, because the fix for out-of-range is physical: switch off, **tilt both heads down a few degrees** on their yokes, and run the step again. No byte in `config.py` buys an angle the fixture does not have. Today's band on file is **CH14 115–127, invert True**; the write step shows old vs new side by side.
2. **`drawtest` — the write-on effect (CH16).** Clean is the shape appearing *a piece at a time* and holding each partial state; not-clean is a pop at some byte, a flicker, or just brightness changing. `y` writes `draw_verified` plus the band edges and unlocks `draw_band1`/`draw_band2` for the authored cue (today `draw_verified` is `False`, so the two write-on arrivals render as plain pops).
3. **The smoothness ladder — per-axis rate limits.** This is the one thing neither tool had. `steptest` walks each axis slow → fast and *stops at the first "no"*, so it can only ever find a top speed; the reported problem is the opposite shape — X fine, **Y choppy at the slowest step**, rotation **choppy slow and better as it speeds up**. The ladder sweeps X (CH13) and Y (CH14, inside the band) at 1/2/4/8/16 bytes per frame — Y below 1 byte/frame is the same byte *held* for N frames, because the band is only ~12 bytes wide — the software angle sweep (CH10 0–127) at half a turn over 4 bars / 2 bars / 1 bar / 2 beats / 1 beat at 90 BPM, and continuous spin (CH10 128+) at three speeds. Every rung is judged `s` / `a` / `c` (Enter = choppy, the safe answer), and both ends are recorded.

The ladder writes `x_sweep_min_bytes_per_frame_smooth`, `x_sweep_max_bytes_per_frame_smooth`, `y_step_smooth`, `y_step_min_bytes_per_frame_smooth`, `angle_sweep_min_rate_smooth` (**the slow-end floor** — the number the report is actually about), `angle_sweep_max_rate_smooth`, the matching `*_usable` pair for "I can see the steps but I would use it", the raw `*_ladder` rungs, and the existing `whiptest_verified` / `x_travel_max_span_per_beat` / `angle_sweep_min_bars` keys the engine already reads. Angle rates are in **half-turns per bar at 90 BPM**. An `acceptable` answer never widens a budget and a bad morning never lowers or re-locks one the bench already verified.

Then it prints the config keys the **engine** should grow next, and deliberately does not invent them: `LASER_ANGLE_SWEEP_MIN_RATE` (a validator warning for an authored sweep slower than the measured floor), `LASER_ANGLE_SWEEP_MAX_RATE`, `LASER_Y_STEP_MIN_BYTES_PER_FRAME` (below it, author the Y move as a cut — a slow glide across a 12-byte band is a staircase by construction), and the existing `LASER_X_TRAVEL_MAX_SPAN_PER_BEAT`, still the cautious 0.4.

Finally it merges the three results into `logs/bench/session.json` so the big wizard's view stays current, runs `laser_test.py bench`, and offers the show regen **only if the Y band changed** — a band change re-fits every extent cap in the show, because a pattern's size ceiling is measured in units of that band.

`--dry-run` walks all of it with no hardware and sandbox copies of every file (`logs/bench/recal_dryrun/`), starting from a blank tag sheet so a rehearsal never reports a measurement it did not make (`--seed-config` opts back in). `--session-dir` / `$LASER_BENCH_DIR` move the whole bench directory. Tests: `tests\test_recal_wizard.py`.

## Known, not blocking

* Anchor 1 (5.335) carries a +52 ms live-publish skew (precompute WARN); the live nudge corrects it on the next anchor. Arms were 5.89 / 5.89 / 5.89 s on clean audio and 7.41 s on the degraded room chain (anchor 1 retro-confirmed at score 0.77) across the gate-7 boots.
* After PANIC the song may not re-arm for 30 s — deliberate (`TIMECODE_REARM_COOLDOWN_S`).
* One canon echo (R's half of the bar-83 slot-14 aperture stab) lands 1.8 ms before the bar-84 exit statement and is lost to frame quantisation; the left head plays the note.
* Both heads draw every shape at CH10 0. If the 30-second rig check (`arch` on both heads under mirror, then unison) shows R hung inverted, the correction is one byte in the engine's unison complement — tell the dev team which way it hangs.
* The Angst show is still the v1.x one (authority shared, generative texture underneath) — it is next.
