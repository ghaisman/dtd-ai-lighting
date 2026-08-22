# Test notes — the three timecoded shows (gate 8, 2026-08-21)

Three laser-forward shows on the calibration you measured (CH14 band **8–32, 0 = down**, the 85-shape wheel, the extent table): **INZO - Overthinker v2.3** (the show you approved in the room, moved lower in the band), **INZO - Angst v2.2.1** (from scratch — chop- and scan-heavy on the drops, as you asked) and **GRiZ x Levity - Pop Off v1.1.2** (from scratch on a new verified timeline). All three: lasers pinned at 100 %, movers at a 0.10 bed and always moving, ceiling / triangle at 0.25 (only the impact white-pops on the ceiling break it), every beat authored, nothing generative under the lock, write-on (CH16) still refused and not authored. Full numbers: `logs/timecode_gate8.json`.

**Common to every show — how to run it**

1. Close QLC+ / anything else sending Art-Net. Haze on. Lasers aimed as calibrated — the band 8–32 is what every show uses; nothing lit ever leaves it.
2. `.venv\Scripts\python.exe soundserver.py` → <http://localhost:8765>. The boot log prints three `TIMECODE ARM` lines: `"INZO - Angst" … 1921 cues / 6 anchors`, `"INZO - Overthinker" … 1501 cues / 12 anchors`, `"GRiZ x Levity - Pop Off" … 2436 cues / 13 anchors`. The two `_v1_*` files in `docs/shows/` are parked and never arm.
3. Play the track from the top through the normal capture path and watch the NOW PLAYING chip: **TC REFINING** once the song is recognised, **TC HARD** when the first anchor confirms (the per-show times are below). From there the cue counter climbs and the chip stays TC HARD to the end (+8 s grace), then the generative room takes over.
4. For the whole song: laser dim 100 %, movers ≤ 10 % (they dip below it on authored beats — the rhythm echo), ceiling / triangle ≤ 25 % except the ceiling's white pops on the impacts. No look changes, no palette rotation, no hero dims.
5. **PANIC wins.** Dark on the next DMX frame, lasers disarmed, the show releases. RESUME + re-arm → generative; the song may not re-arm for 30 s, then it re-locks on the next anchor.
6. Starting mid-song is fine: the show arms on the next anchor (listed per show).

---

## 1. INZO - Overthinker v2.3 — what changed since the show you tested

Only the **height**. The show you approved (v2.2r) is byte-identical on every channel except CH14 (height) and CH8 (size on the lowered ride carriers): the flat statements — beam fans, lines, dashed fans — now sit **lower** in the band: ride carriers at y 0.70, builds / grooves / the exit at 0.60, the flat hero bars at 0.85; every round / polygonal shape and every slam bar stays at the top (1.0) because a tall shape lowered shrinks (its size cap is its height ÷ 1.986 until the bench measures the real half-spans). The ride carriers sit at the cap of their new height (0.35), so every shape chop over them inherits a safe size — the tick layer, the chops, the gestures and the bed are untouched. 28 of 725 cues moved, 697 are byte-identical.

**How to test:** as above. TC HARD by **~6 s** (anchor 1 at 5.335; gate 8 armed at **5.889** on a quiet machine — gate 7: 5.886 — and at 6.36 / 6.77 on two runs made while the wire harness was rendering alongside: the songlock recognises the track at 4.6–6.8 s and the retro-confirm arms on the spot, so the arm follows the recognition). Anchors: 5.3, 26.7, 69.3, 90.7, 118.4, 138.3, 160.0, 179.9, 181.2, 202.7, 228.0, 250.0.

**What to see at the big moments** (the full table is in `OVERTHINKER_TEST_NOTES.md`; what is different now is in bold):

| t (s) | what the room does |
|---|---|
| 0–26.7 | Watts a cappella: dark, then from 5.33 one thin cyan ring at the top of the band. |
| 48.0–66.7 | Build 1: cyan fan pair → dashed-line fans → octagon / pentagon / square / triangle. **The fans sit at 0.60 of the band now; the polygons stay at the top.** |
| **69.33** | **DROP 1:** white X on the flat fan at the top → RED → un-cross → saw-wheel chops. **From bar 27 the ride fans drop to 0.70 (size 0.35) and the bass pumps them up to 0.97**; the saw wheels carry at the top. |
| 82.7 | Hero: the crossed X on the wide fan **at 0.85**. |
| **90.67** | **DROP 1B:** white X on the wide fan at the top → PINK + the ellipse bloom (two rings at the cap 0.50, top of the band); canon bars 36–39. Bar 40 the two-plane sheet at 0.85. |
| 114.7–160 | Breakdown / return: the 128.0 cyan line is the lowest thing in the show (y 0.40, unchanged); the fan pair at 0.60; squiggly circles at the top. |
| 160–181 | Build 2: wide fan at 0.60 → picture frame / double arch / arch at the top → the V converges (0.60) → two lines at the top. |
| **181.335** | **DROP 2:** white X → GREEN; the propeller scissor (70–71, the one spinning picture) at the top; the star carries; **the ride fans at 0.70**; the hero X at 0.85 (74–75). |
| **202.728** | **DROP 2B** (the dragged slam, on the sound): white X on the wide fan → RED + the ellipse bloom at the top → segmented circle / hexagon / octagon chops; bar 79 finer dashed fans **at 0.70**; bars 82–83 the gradient fans **at 0.85**. |
| 224.0 | The four-stab exit **at 0.60**; 234.7 the clock at the top; ends dark at 266.7. |

**Open items:** anchor 5.335's +52 ms publish skew (precompute WARN, corrected by the live nudge); the bench `extent` step on the ellipse / star (until then the round shapes must stay at the top); the write-on (the 5.334 ring and the 128.001 arrival render as plain arrivals).

---

## 2. INZO - Angst v2.2.1 — the new show

From scratch, in the Overthinker style, built on 894 transcribed onsets (kick / snare / wub / vocal / lead). Your direction — *chop- and fast-scanning-heavy drops, laser heavy, lower in the band* — is what the gate measured: inside the drops **29–49 % of every lit frame is a shape chop off the bar's carrier and 34–59 % is inside an x scan**, the carrier fan sits still for 26–42 % — the chops and scans out-vote it in every drop section; every flat statement sits at y 0.55–0.70 (nothing flat is ever above 0.70; the round shapes at 0.84 / 1.0 need the height for their size cap); every shape switch holds ≥ 150 ms (the chop floor — at 150 BPM that is an 8th, so "fast" comes from the density of distinct events, not from sub-floor chops).

**How to test:** the intro is quiet — the songlock takes ~4.5 s and the first anchor is the sub's entry at **20.575 s, so TC HARD lands at ~21.2 s** (the two intro statements before it do not fire on a fresh play; they are the thin line at 8.8 and the dot row at 15.8). Gate 8: armed at 21.168 / 21.165; 1850 of 1921 cues fire; worst live cue error 27–30 ms. Anchors: 20.6, 78.2, 105.8, 113.5, 141.8, 175.9. A PANIC at 82 s (drop 2) went dark in the next sample and re-locked at **112.2 s** (the 30 s cool-down, anchor 105.769 retro-confirmed from the ring).

**What to see at the big moments:**

| t (s) | bar | what the room does |
|---|---|---|
| 8.8 / 15.8 | 7 / 13 | (only if already armed) one thin blue line LOW; at the crest a cyan row of 8 dots — the scan field. |
| 20.6 | 17 | The sub enters: the rows swell on every sub pulse, BREATHE between the melody's phrases (the wire never sits still > 2 beats). |
| 30.2–39.4 | 25–32 | Build A: 16 → 20 → 24 → 28 dots; the lead punches the row left / right (x punches on every lead note); the riser: white stabs, the rows contract to 0.30 and hold; **beat 3 of bar 32 everything dark** (a beat + a frame). |
| **39.77** | **33** | **DROP 1 — the BLOOM:** white X on the wide fan (4 frames, y 0.70) → GREEN + the **dotted-circle bloom at the top** (the cap 0.50) → un-cross; the quiet kicks pump the rings DOWN; the wub at 40.5 is the first chop (dotted circle → finer dotted circle); a dot-field **round-trip scan in every bar**; bars 41–44 the tall carriers at 0.84. |
| 58.9–77 | 49–64 | The trench (one line, dark > a third of the time) → build B: the **beam ladder** (line → dashed line → line with endpoints → short line, 15 chops in 7 bars), the void bar 76.97 (keeper). |
| **78.17** | **65** | **DROP 2 MAIN** (+48 dB out of the void): white X on the LOW fan pair (y 0.62) → RED, **the X held through beat 1**, the kick swells it to 0.95 → un-cross with an L-only stab → **the beam LADDER**: every bass note a rung (fan → dashed-line fan → two dashed fans → finest → …) held to the next note, **every crack a SNAP to two points or the wide fan**; R solo + yflip cut on beat 3; canon bars 9–12 (R an 8th late); the unison row's 3-beat sweep and two splits to the walls. |
| 92.8 / 97.37 | 77 / 81 | Kill (everything dark, movers 0) → the coloured RE-HIT at 97.37 (pink on the red row, 0.4 s of pink) → the dot-field scans: the row flies house left → right in ONE beat. |
| 96.96–113 | 81–93 | Drop 2b: the 16 / 20 / 24 / 28-dot rows, the radar (unison pan + a 3-frame black, alternating direction), canon bars 91–92 with L pink / R red, the kill 105.77 → re-hit 106.97. |
| **112.97–116.57** | 94–96 | **THE TAPE STOP** — the "silence" is a 16th tick train accelerating into the slam: KEEPER 112.968 black, then two tiny dashes LOW, **a size step on every tick (62 steps), the heads swapping sides on every other tick (58 swaps), gate chops on the 8ths**, the triangle ALONE under the voice 114.97–116.12, the collapse, a 2-frame pre-hit flash, the 1/8 void. |
| **116.57** | **97** | **THE RESTART** (the largest step in the file): white X on the wide fan (y 0.66) → YELLOW + **the X-CROSS at the top**, held through beat 1 → three rungs in bar 1 (x-cross → plus → thin plus → four-point star: a cross that rotates 45° by shape), R solo + red stab + yflip; the **opposed SPIN** hero, the angle sweep landing on the plus, canon + the rotating square / diamond, the two-colour fill; kill 122.57 → re-hit 123.77 (yellow, **both heads on the same frame**). |
| 126.2–134.4 | 105–111 | The reprise: squares / four squares / x-cross on the notes, the fill's yellow stabs, the kill 132.17 → the EARLY re-entry 133.18 (red on the yellow X, with the sound, 187 ms before the bar) → act 2 closes dark. |
| 135.8–202 | — | Act 3 (speech): a line and a dashed line, dark most of the time, the filter re-open at 175.86 (keeper); outro dark. |

**Open items:** the reprise is the thinnest drop section (29 % chop-time — its crack mostly goes to the aperture because the 150 ms floor refuses the snaps there); two size stabs 3–4 ms before a canon entry have their right-unit half replayed an 8th late (87.74 / 124.96 — by design of the canon, named on the wire, nothing lost); the generative drop envelope still latches under the lock (a dashboard `drop_arc` flip at 124.7 → 141.2 — the wire is byte-identical with it inert; engineering).

---

## 3. GRiZ x Levity - Pop Off v1.1.2 — the new show

From scratch on a new verified timeline (142.000 BPM, exactly 116 bars; **drop 2 lands on beat 3 of bar 25, half a bar early, and the whole show is authored from that sound, not the grid**). Five impacts, five shape families (THE BOXES / THE DOT FIELD / THE ARCS / the reprise's crosses / THE DOTTED POLYGONS); the bass's voice is the **rung** (the shape switches on the note and holds to the next), the crack snaps, the kicks walk the pair, a sweep in three of every four drop bars. Flat statements at 0.55–0.70, the hero bars at 0.85, the blooms and the two spins at the top. Measured: 37–57 % chop-time and 12–32 % scan-time inside the drops.

**How to test:** the identity resolves by content key — the dashboard's songlock title is **"auto Levity - Pop Off"** (the fingerprint artifact's name) while the timecode chip names **"GRiZ x Levity - Pop Off"**; both are the same key `23f2a78f…`. On clean audio TC HARD at **~5.7 s** (anchor 5.113, score ~0.90; gate 8: 5.712 / 5.732 / 5.714, and 5.727 s on the v1.1.2 re-run); 2408 of 2436 cues fire; worst live cue error 26–30 ms. Anchors (13): 5.1, **7.6, 8.5, 9.3, 10.2, 13.1**, 13.6, 43.2, 84.5, 152.2, 160.8, 162.3, 188.5 — the six bold ones are the ROOM LADDER added in v1.1.2 (see below); on clean audio the show still arms on 5.113 and they only nudge the clock.

**Through a room** (the gate's EQ + 25 dB SNR chain) v1.1.1 armed at **16.0 s, after the hook-A slam** — the intro has no low end at all and its top five analyzer bands sit under a room's own noise floor, so both of its early anchors missed, and a missed anchor holds the pre-lock chain for 4 s. **v1.1.2 fixes it with a ROOM LADDER**: five more anchors at 7.6423 / 8.4898 / 9.3344 / 10.1907 / 13.1483, the earliest instants in the track that a microphone chain can still identify (each one a verified stab in the transcription's `lead` lane, promoted to a fingerprint landmark in the annex), and `riser_start` 11.8835 retired as an anchor. Measured on the real server, three fresh boots on the same degraded WAV: **TC HARD at 9.250 / 9.276 / 9.300 s** — before the hook-A slam (13.559) with room to spare, 0 cues fired on an unconfirmed position, 2397–2398 of 2436 cues. Clean audio is unchanged at ~5.7 s. Nothing else in the show moved: not one cue — the expanded event list is byte-identical to v1.1.1 and so are all 47 law rows. (The rendered wire shifts by up to one 40 Hz frame: 13 anchors nudge the clean-audio grid clock where 9 did. 0 faults, 0 refusals, L14 and L11 unchanged.)

**What to see at the big moments:**

| t (s) | bar | what the room does |
|---|---|---|
| 0–11.9 | 0–6 | Intro: one blue line LOW (y 0.55), the triangle on the E3 stabs. |
| 11.9–13.6 | 7 | The riser: the line divides into a mirrored pair (0.62), then **beat 4 dark** (a beat). |
| **13.56** | **8** | **HOOK A / DROP 1 — the first sub in the track:** white X on the fan pair LOW (y 0.70, 4 frames) → PINK → un-cross → **fan → WIDE RECTANGLE** on the wub (THE BOXES announced) + the 8 Hz burst on the snare; yflip on the kick; black on the pickup. Bars 2–16: the boxes (wide rectangle / line of squares / four squares / picture frame) as carriers at 0.85 and rungs, square-vertices snaps on the crack, round-trip stairs, the hero X (33.84) at 0.85. |
| 40.6–43.2 | 24–25 | The starve (the pair at 0.62, black on the instant) → the 1.5-bar sub void. |
| **43.156** | **25 beat 3** | **DROP 2 MAIN — half a bar early:** white X on the crossed **dot row** (16 dots, LOW) → GREEN, **the X held through beat 1** → rung → 28 dots under the held X; the 8 Hz burst on the bar line AFTER the slam (43.98); the dot COUNT is the note (8 / 12 / 16 / 20 / 24 / 28 dots); canon bars 30–33; the kill 53.76 (every surface 0) → the coloured re-hit 54.10; the unison RADAR rows (bars 34–37, alternating direction); the crossed rows hero (64.25) at 0.85. |
| 71–84.5 | 42–49 | The mid-break: lines / dashed lines at 0.62, the round-trip roll ladders; 84.04 pre-hit flash → the 145 ms sub notch widened to a one-beat void. |
| **84.544** | **50** | **DROP 2B:** white X on the fan pair LOW → RED + **the DOUBLE-ARCH BLOOM at the top**, crossed and held through the 2-bar hole → arch / half arch / dashed semicircle rungs (THE ARCS); the **spun ARCH** hero (opposed 0.15); the second re-entry 97.83 / 98.05; canon + the SEG16 river (104.8); the four-cut exit ladder; **111.59 the cut with the filter: both heads dark on the instant.** |
| 111.6–152 | 66–89 | Breakdown (a coarse dashed circle at 0.85, one line) → build 1 (the lines, the kick swells) → build 2 (the dashed-fan ladder, the snare-16th walks) → **152.15 the LOW-PASS SLAM** (white stab) → 153.84 black. |
| **155.53** | **92** | **THE REPRISE SLAM** (the largest RMS step in the file): white X → GREEN (drop 2's colour), **the X held at 0.66**, the chop chain on the 1/8 bass (propeller / pinwheel / thin plus / x-cross), the 16-kick roll as a MIRROR roll, the last-kick black, the flash, the void. |
| **162.291** | **96** | **DROP 3 — full scale on the bar line:** white X → YELLOW, **the biggest held X of the show (0.70)** → fan → DOTTED TRIANGLE (THE DOTTED POLYGONS), the SEG32 flash under the held X, an R-only stab; canon for 8 bars; the dotted-circle carrier at 0.85 + the split; the lead-arpeggio x ladder; the spun CIRCLE WITH POINTS hero (179.2, top); the SEG32 X with the chop chain on the bass island (182.58); the four-stab exit. |
| 188.49 | 112 | **Black WITH the sub kill** (the top plays on) → 189.33 the coloured re-hit on the last hit → dark. |

**Open items:** the bench `extent` step on `wide_rectangle`, `arch`, `double_arch`, `dotted_circle`, `circle_with_points` (the tall carriers are at 0.85 until then); the engine's `blit()` gate-pulse latch (a pulse armed at master 0 is served on the first lit frame — the show no longer authors one, the mechanism is latent); the write-on.

---

## What the gate measured on all three (the wire, LOCKED_HARD-scoped)

| | Overthinker v2.3 | Angst v2.2.1 | Pop Off v1.1.2 |
|---|---|---|---|
| laws | READY 0 / 1 warn | READY 0 / 1 warn | READY 0 / 1 warn |
| frames after lock / faults | 10484 / 0 | 7244 / 0 | 7618 / 0 |
| gate / edge / unverified refusals, travel clamps | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| dead events on the wire | 0 | 0 | 0 |
| rendered vs authored size (L14, every lit frame) | max 0.0039, 0 states over 0.05 | max 0.0039, 0 | max 0.0039, 0 |
| CH14 outside 8–32 / lit frames below the floor | 0 / 0 | 0 / 0 | 0 / 0 |
| CH1 ∈ {0, 235}; CH16 = 0; CH5 verified | yes | yes | yes |
| shortest shape hold on the wire | 6 frames (150 ms), 0 under | 6 frames, 0 under | 6 frames, 0 under |
| CH1 edges / cycles per s (caps 16 / 10) | 14 / 7 | 11 / 6 | 10 / 5 |
| mover dimmer byte max (0.10 bed = 26) | 25 | 25 | 25 |
| ceiling > 0.25 only in white pops (windows / exempt s); triangle max | 4 / 1.775; 0.25 | 3 / 1.2; 0.25 | 6 / 2.3; 0.25 |
| voids end AT the slam (frames to impact) | 1 / 0 / 0 / −1 | 0 / 0 / 0 | 0 / 0 / 0 / 1 |
| flat statements above y 0.70 | 13 — the 8 slam bars (1.0) + 5 hero bars (0.85) | 0 | 7 hero bars (0.85) |
| determinism (two renders) | identical | identical | identical |
| panic in the render: dark next frame; re-lock | yes; 228.5 | yes; 112.0 | yes; 152.7 |
