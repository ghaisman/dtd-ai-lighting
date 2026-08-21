# INZO - Overthinker v2.1 — test notes (gate 6, 2026-08-20)

The from-scratch laser-forward show on the v2.0 engine. **Lasers pinned at 100 %, movers / ceiling / triangle held at 25 % (only the four impact white-pops on the ceiling break it), movers keep moving, every beat authored, nothing generative runs under the lock.** Gate 6 measured it on the real server three times (clean audio, a degraded room chain, a panic mid-drop) and on the wire: 0 gate refusals, 0 unrequested room changes, arms at ~6 s. Full numbers: `logs/timecode_gate6.json`.

## How to test (10 minutes)

1. Close QLC+ / anything else sending Art-Net. Haze on (the geometry does not read without it). Lasers aimed above head height, as always.
2. `.venv\Scripts\python.exe soundserver.py` → open <http://localhost:8765>. The boot log prints `TIMECODE ARM "INZO - Overthinker" … 1638 cues / 12 anchors`.
3. Play **INZO - Overthinker** from the top through the normal capture path. Watch the NOW PLAYING chip: **TC REFINING** within ~4 s, **TC HARD** by **~6 s** (the first anchor is the pad entry at 5.335). From there the cue counter climbs the whole song (~1620 cues) and the chip stays TC HARD until the song ends (+8 s grace) — then the generative room takes over again.
4. Things that should be true for the whole song: the laser dim slider reads 100 % and the movers / ceiling / triangle sliders read 25 % (they dip *below* 25 % on authored beats — that is the rhythm echo — and only the ceiling pops *above* it, once per impact). Nothing changes that the show did not write: no look changes, no palette rotation, no hero dims.
5. **PANIC still wins.** Hit PANIC during a drop: every surface dark on the next frame, lasers disarmed, the show releases. RESUME + re-arm the lasers → the room is generative; the show may not re-arm for 30 s (cool-down), then it re-locks on the next anchor (in gate 6: panic at 190 s → TC HARD again at 228.5 s, the outro anchor).
6. If the chip says **TC MISMATCH** or never leaves REFINING, the chip beside it says why. RE-SEARCH re-identifies from scratch. Starting the track mid-song is fine: it arms on the next anchor (26.7, 69.3, 90.7, 118.4, 138.3, 160.0, 179.9, 181.2, 202.7, 228.0, 250.0).

## What you should see at the big moments

| t (s) | bar | what the room does |
|---|---|---|
| 0–26.7 | 0–9 | Watts a cappella: dark, then from 5.33 one thin cyan liquid line low under the pad; it rests through the middle sentences (12.2–21.3). Movers a dim silhouette, ceiling swells on the sentence pauses. |
| 26.7 | 10 | The sub enters: the line turns **blue** and grows. Bass thickens it; the bed takes the off-beats. |
| 48.0 | 18 | Drums — build 1: a **cyan fan pair**, the bass nudging it in and out. Bar 19 flyover, bar 20 the fans tilt to 40°, bar 21 they wipe **through** each other. |
| 58.7–66.7 | 22–24 | A **blue sheet descends on the snare roll** (every hit of the roll is a step), alternating gate chops, the aperture shrinking on the lead. |
| 66.7 | 25 | Bar −1: two 6 Hz bursts and white stabs, then **everything goes dark for beats 3–4** (movers, ceiling, triangle and lasers all at 0). |
| **69.33** | **26** | **DROP 1:** a white **X** (both beams crossed, 4 frames) → snaps **RED** at +100 ms → un-crosses → stairs on the kick → 8 Hz stab on the snare → x jump on beat 4 → black stab on the and-of-4. Ceiling white pop on the hit. From bar 27 every kick/snare/wub has a laser move; a rest in the music's own gap every 2 bars. |
| 82.7 | 31 | Hero: the **crossed X on the wide fan**, red, high; bed ducks to 10 %. 86.29 the vocal break: the beams **freeze** for 0.8 s. Bar 33 fill: stairs under the snare fill, void on beat 4. |
| **90.67** | **34** | **DROP 1B:** white X → **PINK**; the X is **held the whole bar** while the aperture pumps on the kicks; a red colour stab is the beat-4 word; un-cross on the pickup snare. Bars 36–39 **canon** (right answers left an 8th late), 38–39 pink/red L-R split, bar 40 the two-plane line + gradient. |
| 114.7 | 43 | Breakdown: cyan line, Watts again 118.4–138.3; the 128.0 arrival by colour. 138.7 the groove returns. |
| 160.0 | 60 | Build 2 — a different shape: a **wide fan** carrier that tilts and flies (61–63), then a pair that **converges** to one narrow V (64–66), descending only in the gated bar 67. |
| 178.7–181.3 | 67 | The crux: 179.85 the last spoken line (beams narrow), 180.45 pre-hit flash, 180.59 dark, **181.013 the 0.32 s gate — the whole room black**, |
| **181.335** | **68** | **DROP 2 (the big one):** white X → **GREEN**; un-cross over one beat; left-solo / right-solo alternation on the wub pair; x jump outward; black on the wub. Bar 71 pink stab, bar 72 the 4-bar colour event (pink), bar 74 the wide-fan X slams on the dark downbeat. 200.48 vocal break: freeze. |
| **202.728** | 76 | **DROP 2B — the dragged slam, on the sound (65 ms behind the bar):** ceiling pickup pop at 202.50, white X on the hit → **RED** (the callback) → un-cross + the first 8 Hz stab on the syncopated snare → **canon** from the second snare + a yellow stab → L yellow split. 78–79 yellow/red split, bar 80 the seg-8 gradient callback, bar 81 counter angle sweep, 82–83 hero (bed 10 %). |
| 224.0 | 84 | **The four-stab exit:** 2-frame cuts on the music's last four hits, the aperture stepping down between them. |
| 227.95 | — | The music falls away under the voice: lasers cut with it. One line rides the lowpassed tail to the crest at 264.0; **ends dark at 266.7**. |

## What is still locked — and the 15-minute bench that unlocks it

`.venv\Scripts\python.exe laser_test.py bench` prints exactly what the engine refuses right now and why (no emission — safe before arming). Today: **cone/circle** (CH5 geo 71 is a guess), **seg16 / seg32** gradients, **draw** write-on (CH16), **yflip cut** (CH12), **x travel > 0.4 span/beat**, **pattern chops** (the mid-scan switch glitch). The show is authored around them: cones and yflip cuts are substituted by the wide fan and x jumps; the 2B gradient uses the verified seg-8 byte; wipes travel at the 0.4 cap.

The session (`python laser_test.py`, `arm`, then run each; every prompt defaults to the safe answer; `tags` at the end prints the paste block for `config.py` — data, never code):

| min | command | what you do | unlocks |
|---|---|---|---|
| 2 | `circle` | step the geo group until a circle/ellipse appears, name it | S5 twin cones, cone blooms at the slams |
| 3 | `segtest` | walk CH2 153/186/232 at three sizes, nudge the band centres | 16/32-segment gradients (the 2B callback at full resolution) |
| 2 | `drawtest` | walk the CH16 bands | write-on / write-off (the 5.334 line, the breakdown arrival) |
| 2 | `yfliptest` | CH12 0↔127: clean cut or tear? | the yflip cut on the beat-4 word (today an x jump) |
| 2 | `whiptest` | CH13 stepped ~5 bytes/frame | x travel past 0.4 span per beat (wider wipes and flyovers) |
| 2 | `chop` | alternate two CH5 bytes at 1/4, 1/8, 1/16 | per-note pattern chops (T7) if the clone does not tear |
| 1 | `gatetest` | CH1 at 2 / 3 / 4 frames | confirms the 50 ms authoring floor on this clone |
| 1 | `steptest` | CH13 / CH14 / CH10 stepping at 40 fps | the travel budgets for wipe / flyover / angle sweep |
| — | `tags` | paste into `config.LASER_PATTERN_TAGS` / `LASER_BENCH_VERIFIED` | `laser_test.py bench` should then print OK on every row |

After the bench the show can be re-authored for the unlocked words without an engine change (`docs/shows/_build_inzo_overthinker.py` → `expand` → `precompute` → `laws`).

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

## Known, not blocking

* Anchor 1 (5.335) carries a +52 ms live-publish skew (precompute WARN); the live nudge corrects it on the next anchor. Arms were 5.89 / 6.03 / 6.25 / 6.44 s across the gate-6 boots.
* After PANIC the song may not re-arm for 30 s — deliberate (`TIMECODE_REARM_COOLDOWN_S`).
* The Angst show is still the v1.x one (authority shared, generative texture underneath) — it is next.
