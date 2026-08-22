# Test notes — the six timecoded shows (gate 9, 2026-08-22)

Six laser-forward shows on the calibration you measured (CH14 band **8–32,
0 = down**, the 85-shape wheel, the extent table), all rebuilt or rebalanced
around your **DYNAMIC-RANGE** direction:

> "For drops or laser dominated scenes, the movers need to be less distracting
> or even off fully... A mix of fully off and ~4 % silhouette maybe with
> gobos/prisms. **This also means that the lasers should be somewhat
> de-emphasized during other parts of the show. Think slower movement, calmer,
> gradients/tunnels/planes or off sometimes. Then the bright fans, beams, chops
> and scanning come during the drops.**"

It was read as a **contrast law, not a volume cut**. Every drop keeps
everything you approved — the template, the density, the chops, the scanning,
the bright fans. What changed is the QUIET around them, so the drops land.

| show | version | contrast | what changed |
|---|---|---|---|
| INZO - Overthinker | v2.5 | **5.73×** (was 2.92×) | rechoreographed for contrast |
| INZO - Angst | v2.3.1 | **8.53×** (was 4.54×) | rechoreographed for contrast |
| GRiZ x Levity - Pop Off | v1.2.1 | **4.38×** (was 2.02×) | rechoreographed for contrast |
| Crankdat & NGHTMRE - TYPE SH\*T | v1.0 | **4.96×** | NEW, from scratch |
| Excision, Subtronics - Bunker Buster VIP | v1.0 | **5.92×** | NEW, from scratch |
| Levity - Postman | v1.1 | **8.70×** | NEW, from scratch |

*Contrast = laser events per bar inside the drops ÷ the rate outside them. The
gate errors below 1.5× and targets 2.5×. All six clear the target.*

**Common to every show — how to run it**

1. Close QLC+ / anything else sending Art-Net. Haze on. Lasers aimed as
   calibrated — the band 8–32 is what every show uses; nothing lit ever leaves
   it (measured: CH14 10–32 across all six, **0 lit frames below the floor**).
2. `.venv\Scripts\python.exe soundserver.py` → <http://localhost:8765>. The boot
   log prints **six** `TIMECODE ARM` lines. The seven `_*` files in
   `docs/shows/` (the parked `_v1_` / `_v23_` / `_v221_` / `_v112_` snapshots,
   the schema example and the integration probe) are skipped and never arm.
3. Play the track from the top through the normal capture path and watch the
   NOW PLAYING chip: **TC REFINING** once the song is recognised, **TC HARD**
   when the first anchor confirms (per-show times below). The cue counter
   climbs and the chip stays TC HARD to the end (+8 s grace).
4. For the whole song: laser dim **100 %**; movers **≤ 10 %** outside the drops
   and **OFF or ≤ 4 %** inside them; ceiling / triangle **≤ 25 %** except the
   ceiling's white pops on the impacts. No look changes, no palette rotation,
   no hero dims.
5. **PANIC wins.** Dark on the next DMX frame, lasers disarmed, the show
   releases. RESUME + re-arm → generative; the song may not re-arm for 30 s.
6. Starting mid-song is fine: the show arms on the next anchor.

**The one thing to listen for at this gate.** In every show there are now
passages with **no beams at all** — whole bars, and in two shows whole
sections. That is authored, not a fault. If the room looks "empty" in an
intro, a breakdown or the Watts speech, that is the contrast doing its job;
the next drop is what it was saved for.

**The movers, per drop.** Every drop records its own choice — fully OFF or a
~4 % silhouette — and consecutive drops differ, as you asked. Where the
silhouette runs, it carries a **GOBO** or a **PRISM**:

| show | drop 1 | drop 2 | drop 3 | drop 4 |
|---|---|---|---|---|
| Overthinker | OFF | 0.04 + prism | OFF | 0.04 + prism |
| Angst | 0.04 + prism | 0.04 + prism | OFF (restart) | — |
| Pop Off | 0.04 + prism | OFF | 0.04 + **gobo** | 0.04 + **gobo** |
| Type Shit | OFF | 0.04 + prism | OFF → 0.04 + **gobo** | — |
| Bunker Buster | OFF | 0.04 + prism | OFF | 0.04 + **gobo** |
| Postman | OFF | 0.04 + prism | OFF | 0.04 + **gobo** |

The gobo is new this gate — until now no timecoded show could put a non-open
gobo on the wire at all. Four shows now do: measured **15 397** mover-frames on
Pop Off, **14 633** on Postman, **8 776** on Bunker Buster, **2 628** on Type
Shit, and **0** frames with a mid head outside its own safe gobo band.

Full numbers: `logs/timecode_gate9.json`.

---

## 1. INZO - Overthinker v2.5 — the show you approved, given its quiet back

**What changed since you last tested it.** The four drops are untouched in
character — same template, same families, same chops. What was rebuilt is
everything between them. `build1` used to run **13.0 laser events per bar**
against its own drops' 10.5: a build nearly as busy as the drop it was
announcing. It now runs **2.00**, and the whole non-drop half fell from 3.61 to
**1.83 ev/bar**, taking the contrast from 2.92× to **5.73×**. There is now
**63.4 s of authored room-dark** outside the drops (the non-drop lit share fell
78.2 % → **64.0 %**). The Watts speech is a single breathing ring on a SEG-16
gradient instead of a busy line, and the breakdown holds a **5.01-bar rest**.

**How to test.** TC HARD by **~6 s** (anchor 1 at 5.335, score 0.995). Gate 9's
booted server armed at **6.438 s** — gate 8 read 5.889 on a quiet machine and
6.36 / 6.77 with a render running alongside, so anywhere in 5.9–6.8 is normal;
the arm follows the recognition. 1381 of 1400 cues fired, worst live cue error
**25.7 ms** (one DMX frame is 25 ms), **0 gate refusals, 0 unrequested state
changes**. Anchors: 5.3, 26.7, 69.3, 90.7, 118.4, 138.3, 160.0, 179.9, 181.2,
202.7, 228.0, 250.0.

| t (s) | what the room does |
|---|---|
| 0–26.7 | Watts a cappella: **dark**, then from 5.33 TWO thin rings breathing on a SEG-16 gradient, mirrored (L at 0.35, R at 0.65 in room space). One picture, moving over bars. |
| 26.7–48 | Sub groove: one sustained statement, a 2-bar rest inside it. 1.37 ev/bar. |
| 48–66.7 | **Build 1, and this is the change:** 2.00 ev/bar through the body with a **1.00-bar hole** at 58.25, then the last 2 bars accelerate hard into the drop. Fans at 0.60; polygons at the top. |
| **69.33** | **DROP 1** — white X on the flat fan at the top → RED → un-cross → saw-wheel chops. **Movers fully OFF** for the whole drop: the beams alone. |
| 82.7 | Hero: the crossed X on the wide fan at 0.85. |
| **90.67** | **DROP 1B** — white X → PINK + the ellipse bloom; canon bars 36–39. **Movers 0.04 silhouette under a PRISM** (booth 166 / mid 216). |
| 114.7–160 | Breakdown: the **longest calm rest in the show, 5.01 bars** — lit only 38.9 % of the time. The 128.0 cyan line is the lowest thing in the show (y 0.40). |
| 160–181 | Build 2: body at 2.55 ev/bar with a **1.12-bar hole** at 170.25; approach 12.2 → 39.5 byte-changes/bar. |
| **181.335** | **DROP 2** — white X → GREEN; the propeller scissor at the top; the star carries. **Movers OFF.** |
| **202.728** | **DROP 2B**, the dragged slam authored to the sound (65 ms behind its bar) — white X → RED + the ellipse bloom; segmented circle / hexagon / octagon chops. **Movers 0.04 + PRISM.** |
| 224–268 | The four-stab exit at 0.60, then the outro speech and a **3.97-bar tail rest**. Ends dark. |

**Open items:** anchor 5.335's +52 ms publish skew (a `precompute` WARN,
corrected by the live nudge — keeping it is what makes the ~6 s arm possible);
the bench `extent` step on the ellipse / star (until then round shapes stay at
the top of the band); write-on (CH16) still refused, so the 5.334 ring and the
128.001 arrival render as plain arrivals.

---

## 2. INZO - Angst v2.3.1 — the biggest quiet in the set

**What changed.** The only laser change inside any drop is three `fan_bounce`
gestures in bars 81–82; everything else that moved is the quiet. Build A's body
fell to **0.50 ev/bar** with both Watts lines played **with the beams
out**; build B's body to **1.60** with a 1.17-bar hole in the middle of the
build; the tape stop's body fell to **0.00** — the keeper black now owns a
whole bar before the tick train starts. Contrast 4.54× → **8.53×**, the highest
in the set, and `act3` holds a **15.97-bar rest**.

**How to test.** The intro is quiet and this is the slowest lock in the library:
the songlock takes ~5 s and the first anchor is the sub's entry at 20.575, so
**TC HARD lands at ~21.2 s** (gate 9: **21.162**, gate 8: 21.168 / 21.165). The
two intro statements before it do not fire on a fresh play. 1706 of 1776 cues
fired, worst live cue error **7.2 ms** — the tightest of the six. Anchors: 20.6,
78.2, 105.8, 113.5, 141.8, 175.9.

| t (s) | what the room does |
|---|---|
| 20.6–30 | The sub enters: the rows swell on every sub pulse and BREATHE between phrases. One plane over BARS plus a SEG-16 gradient, ending in **two bars of darkness**. |
| 30.2–39.4 | Build A at **0.50 ev/bar** — both Watts lines with the **beams out** (1.76 and 1.41 bars of room-dark), then the riser. |
| **39.77** | **DROP 1 — the BLOOM:** white X on the wide fan → GREEN + the dotted-circle bloom at the top; the quiet kicks pump the rings DOWN. **Movers 0.04 + PRISM.** |
| 58.9–77 | The trench (**1.13 ev/bar, 2.94-bar rest**) → build B with a **1.17-bar hole** → the void bar. |
| **78.17** | **DROP 2 MAIN** (+48 dB out of the void): white X on the low fan pair → RED, the X held through beat 1, then the beam LADDER — every bass note a rung. **Movers 0.04 + PRISM.** |
| 92.8 / 97.37 | Kill (everything dark, movers 0) → the coloured RE-HIT → the dot-field scans. |
| **112.97–116.57** | **THE TAPE STOP** — the keeper black owns a whole bar, then the 16th tick train accelerates into the slam; the triangle alone under the voice. |
| **116.57** | **THE RESTART** — white X → YELLOW + the X-CROSS at the top; the opposed SPIN hero. **Movers OFF.** |
| 126.2–134.4 | The reprise: squares / crosses on the notes; the early re-entry at 133.18 with the sound. |
| 135.8–202 | **Act 3 — the longest quiet in the set: a 15.97-bar rest**, lit 44.9 % of the time; the final line at **0.40 ev/bar**; the tail is **completely dark for 9.38 bars**. |

**Open items:** the `outro` is the one section L17 names as carrying no rest of
a whole bar (5.5 bars, longest rest 0.00) — it is lit 100 % of its length; not a
failure, but it is the one calm section that never breathes. The generative drop
envelope still latches under the lock and flips one dashboard field
(`drop_arc` → "" at 141.173): **the only unrequested state change in all six
shows**, the wire is byte-identical with it inert, and it is engine work, not
choreography. Two size stabs 3–4 ms before a canon entry have their right-unit
half replayed an 8th late (87.74 / 124.96) — by design, named on the wire.

---

## 3. GRiZ x Levity - Pop Off v1.2.1 — the busiest show, now with holes in it

**What changed.** This was the show the direction was aimed at: at gate 8 its
whole song was nearly as busy as its drops (a 1.26× wire ratio, and 5.22 non-drop
ev/bar against the drops' 10.53). The builds were rebuilt — `build1` and
`build2` now carry **1.18-bar and 1.07-bar holes**, the midbreak a 1.02-bar
hole — and the intro opens at **0.43 byte-changes per bar with a 5.00-bar
rest**. Contrast 2.02× → **4.38×**; the outro is now **completely dark for its
full 3.98 bars**.

**How to test.** The identity resolves by content key — the dashboard's songlock
title is "auto Levity - Pop Off" while the timecode chip names "GRiZ x Levity -
Pop Off"; same key `23f2a78f…`. On clean audio TC HARD at **~5.7 s** (gate 9:
**5.702**; anchor 5.113, score 0.897). 2130 of 2159 cues fired, worst live cue
error **27.6 ms**, 0 refusals, 0 unrequested. Anchors (13): 5.1, **7.6, 8.5,
9.3, 10.2, 13.1**, 13.6, 43.2, 84.5, 152.2, 160.8, 162.3, 188.5 — the six bold
ones are the ROOM LADDER from v1.1.2, which is what makes this show arm through
a microphone before its own first slam.

| t (s) | what the room does |
|---|---|
| 0–11.9 | Intro: one blue line LOW, **0.43 ev/bar and a 5.00-bar rest** — the quietest opening in the set relative to what follows. |
| 11.9–13.6 | The riser divides the line into a mirrored pair, then **beat 4 dark**. |
| **13.56** | **HOOK A / DROP 1** — white X on the fan pair → PINK → un-cross → fan → WIDE RECTANGLE (THE BOXES). **Movers 0.04 + PRISM.** |
| 40.6–43.2 | The starve, then the 1.5-bar sub void. |
| **43.156** | **DROP 2 — half a bar early, on beat 3 of bar 25**, authored to the sound: white X on the crossed dot row → GREEN, held through beat 1; the dot COUNT is the note (8/12/16/20/24/28). **Movers fully OFF.** |
| 71–84.5 | The mid-break: **1.02-bar hole** at 75.97, then the pre-hit flash. |
| **84.544** | **DROP 2B** — white X → RED + the DOUBLE-ARCH BLOOM; the spun ARCH hero. **Movers 0.04 + GOBO** — the gobo ring walking, new this gate. |
| 111.6–152 | Breakdown (**3.95-bar rest**, lit only 32.2 %) → build 1 (**1.24-bar hole**) → build 2 (**1.06-bar hole**) → the low-pass slam. |
| **155.53** | **THE REPRISE SLAM** — white X → GREEN, the chop chain on the 1/8 bass. |
| **162.291** | **DROP 3** — white X → YELLOW, the biggest held X of the show; the SEG32 flash; the spun CIRCLE WITH POINTS hero. **Movers 0.04 + GOBO.** |
| 188.5–196 | Black WITH the sub kill → the coloured re-hit on the last hit → **the outro is dark for all 3.98 bars**. |

**Open items:** on the wire's byte-change measure this show still reads the
lowest drop-median-to-song-median ratio of the six (1.21×) — its drops are
enormous and its calm sections carry gradients that move bytes continuously, so
the authored-event contrast (4.38×) is the fair number and the byte measure is
not. The bench `extent` step on `wide_rectangle` / `arch` / `double_arch` /
`dotted_circle` / `circle_with_points`; the write-on.

---

## 4. Crankdat & NGHTMRE - TYPE SH\*T v1.0 — NEW: three different slam timings

**The show.** 87.5 BPM, 549 source cues. Three drops, each with a different
relationship to its own bar line — **DROP 1 pushes** (13.4 ms BEFORE bar 26),
**DROP 2 lands** (4 ms under bar 38) and **DROP 3 drags** (38.7 ms BEHIND bar
62). Every impact is authored to the sound, not the grid; 52 ms separates
drop 1's and drop 3's relationship to the same grid in opposite directions.
Outside the drops it is one sustained statement at a time — a SEG-16 gradient
through a `two_lines` TUNNEL in the intro, a dashed-line PLANE pair through
verse A, the picture frame through the builds, a SEG-32 river through verse B.

**How to test.** TC HARD at **~4.7 s** (gate 9: **4.683**; anchor 3.121, score
0.988) — 64 s before the first impact. 1110 of 1129 cues fired, worst live cue
error **24.5 ms**, 0 refusals, 0 unrequested.

| t (s) | what the room does |
|---|---|
| 0–3.1 | Dark. The show cannot lock before ~3 s, so the first bar is top-only stabs; the ceiling answers the 2.4351 low-end event while the beams are still out. |
| 3.12–22.3 | Intro: **ONE two_lines TUNNEL on a SEG-16 gradient, 0.43 ev/bar, and a 2.51-bar rest** in the middle of it. A finer SEG-32 returns inside the rest. |
| 25–47 | Verse A: a dashed-line plane pair, one statement, moving on size over bars. |
| 47–58 | Build A body at **1.00-bar hole**; **57.978 is annex bar 22 — the only bar in the track with nothing below 450 Hz, and the lasers are OFF for all of it.** |
| 58–68.9 | The kill bar (lasers out, 2.8 % lit) then the riser. |
| **68.936** | **DROP 1 — the slam that PUSHES.** White crossed hit, 4 lit frames, size 1.0 on the flat wide fan → RED at +100 ms → un-cross at once → 8 Hz gate stab on beat 3 → yflip on the crack → 3-frame black on the and-of-4. **Movers fully OFF — the beams alone at the slam.** THE SLABS carry. |
| 82.66 | Hero bar: the crossed X of WIDE RECTANGLES. |
| 90.9–101.9 | The break, then **99.541: the deepest hole in the track (1.17 s under −62.8 dBFS) — LASERS OFF for all of it**, then three stutter sub stabs answered one for one. |
| **101.860** | **DROP 2** — white X → GREEN, **the cross HELD for the whole of beat 1**; the carrier lands at 103.220 on a FAN BOUNCE where the annex measured the sub actually holding. **Movers 0.04 + PRISM.** Canon, an L/R colour split, FAN BOUNCE ×4, the SEG-16 gradient hero, THE BLADES. |
| 123.8–167.7 | Verse B on a SEG-32 river; build B (**0.98-bar hole**), the kill bar, the riser. |
| **167.731** | **DROP 3 — the slam that DRAGS**, preceded by a 2-frame PRE-HIT FLASH. White X → PINK, held → un-cross → SOLO L → SOLO R. **Movers OFF for bars 1–4, then 0.04 on the GOBO ring** — the only drop in the set that changes its mover policy mid-drop. THE RINGS, FAN BOUNCE ×4, the SEG-32 hero. |
| 189.6–212.9 | **The outro is dark for eleven seconds**, then one last picture: the two_lines tunnel the show opened with, blue, in a silent room. |

**Open items:** none specific to this show beyond the standing ones (the
`extent` bench step, write-on). Its `laser_any_change_gap_s_max_build` row
fails the harness cap at 2.7 s — that is the two build-body holes above, which
is the direction, and the approach then runs 27.5 → 45.0 byte-changes/bar.

---

## 5. Excision, Subtronics - Bunker Buster VIP v1.0 — NEW, and the longest

**The show.** 145 BPM, 980 source cues, 291 s — the longest in the set, with
**four** drops, each with its own shape family and palette: THE SHOCKWAVE RINGS
(bloodmoon), THE SHRAPNEL (venom), THE VERTEX FIELD (inferno) and THE BUNKER
FRAME (candy). The two rides inherit their drop's mover choice because they are
the same drop still playing. DROP 2 lands **exactly 84 bars** after DROP 1 —
139.0344 s measured against 139.034483 s of grid, 0.1 ms of slip across 2.3
minutes, which is what let the whole file be authored on one constant grid.

**How to test.** TC HARD at **~2.7 s** (gate 9: **2.720**; anchor 1.655, score
0.852) — the fastest arm of the six, 58 s before the first impact. 1962 of 1984
cues fired, worst live cue error **29.3 ms**, 0 refusals, 0 unrequested.

| t (s) | what the room does |
|---|---|
| 0–26.5 | **The lasers are OFF for the first 8 bars.** Then the intro's one statement, with an **8.00-bar rest** — the longest calm rest of any non-drop section in the set. |
| 26.5–52 | Groove A and A', with **both kill bars and both void bars lasers-out**. |
| 53–61.2 | The descending build, then the starve. |
| **61.2414** | **DROP 1** — white crossed hit, 4 lit frames, size 1.0 on the flat fan (flat = no extent cap, so it slams at full size). THE SHOCKWAVE RINGS on the growl, `dashed_semicircle` on the crack. Bloodmoon. **Movers fully OFF.** |
| 86.1–97.7 | DROP 1's ride — same drop, same mover choice (OFF). |
| **100.9781** | **DROP 1B**, authored 12.6 ms AFTER its bar line, to the sound. THE SHRAPNEL (hourglass / diamond / thin_plus), venom. **Movers 0.04 + PRISM** (pose crown). |
| 125.8–163.9 | Breakdown (**four bars of lasers off**), then the melodic return and the lead. This is the show's long quiet — and the one place the gate flags it (below). |
| **200.2758** | **DROP 2** — THE VERTEX FIELD (pentagon / hexagon / octagon vertices), inferno. **Movers fully OFF.** |
| **240.0008** | **DROP 2B, the last slam in the show** — THE BUNKER FRAME (picture_frame / four_squares / line_of_squares), candy. **Movers 0.04 + GOBO** — the gobo ring on 8 776 mover-frames. |
| 264.8–291.3 | **The outro carries ZERO counted laser events** and the last 8.3 s are dark. One blue ring at 264.64 inside the final black stab, then closing. |

**Open items — and this is the show to look at first.** Bunker Buster is the
LEAST dark of the six outside its drops: **77.4 % of non-drop time still has a
beam in the air** (the set's other end is Angst at 55.4 %), and the drop-to-
non-drop lit ratio is only **1.12x**. L17 names **seven** calm sections of >= 4
bars that never rest for a whole bar — `groove`, `groove_b`, `melodic`,
`melodic_lead` and three more. Nothing fails: its authored-event contrast is a
healthy 5.92x because those sections are genuinely calm (1.31 ev/bar), they are
just never *dark*. If you want more air in this one, those four sections are
where a rest belongs. That is a taste call for you, not a defect.

---

## 6. Levity - Postman v1.1 — NEW, and the cleanest contrast in the set

**The show.** 145 BPM, 910 source cues, authored from scratch under the
direction. Two headline findings from the analysis shape the whole file:
**both drops land on BEAT 4**, one beat (413.8 ms) ahead of the bar line they
announce, and the downbeat is 1.036872 s, not the naive 0.62308. Every impact
is authored to `t_s`; a cue on the bar line would fire 414 ms late on the
biggest moment of the show.

The quiet is the most systematic of the six: **the show opens dark for 7.66 s**
(5.95 s of it after the lock) **and ends dark for 3.98 s**, and the intro, the
verse, both breakdowns, the build body, the outro groove and the tail each carry
**one** sustained statement and **no two of them the same one** — a PLANE
(`two_lines`), a TUNNEL (`two_dotted_circles` / `picture_frame` / `ellipse`), a
VORTEX (`spiral`) or a GRADIENT (seg8 / seg16 / seg32 on a forward flow).
Contrast **8.70x**, the best in the set alongside Angst.

**How to test.** TC HARD at **~2.7 s** (gate 9: **2.665**; anchor 1.074, score
0.846) — 24 s before the first impact. 1674 of 1696 cues fired, worst live cue
error **27.8 ms**, 0 refusals, 0 unrequested.

| t (s) | what the room does |
|---|---|
| 0–14.3 | **Dark for the first 7.66 s**, then the intro's single plane. 0.36 ev/bar. |
| 14.3–27.1 | The verse: one statement, moving on size over bars and two slow angle sweeps — never on notes. |
| **27.1029** | **DROP 1**, on annex bar 16 **beat 4** — the sub anticipation, +44.6 dB out of a 0.42 s void. White crossed hit, 4 lit frames, size 1.0 on the flat fan pair (y 0.70) → RED. **r1's word is that the cross is NOT held**: the bar-17 downbeat kick 410 ms later takes the UN-CROSS. Family THE BLADES. **Movers fully OFF for 13.2 s.** |
| 40.3–53.2 | DROP 1's body — **movers come up to the 0.04 silhouette on the GOBO ring**. |
| 53.2–67.2 | Breakdown 1: a `picture_frame` tunnel, **0.59 ev/bar** (L17), 34 % dark. |
| **67.2422** | **DROP 1B**, on the DOWNBEAT this time (unlike drop 1) → PINK, **the cross HELD through beat 1**; CANON, the FAN BOUNCE, the SEG16 river. Family THE DIAMONDS. **Movers 0.04 + PRISM.** |
| 79.7–106.2 | Breakdown 2 (a `spiral` VORTEX, 0.59 ev/bar) → the build, whose body runs **1.27 ev/bar** against the drops' 10.5 before the last 2 bars accelerate. |
| 106.2–108.2 | **THE VOID — 2.05 s of total blackness**, with a 2-frame PRE-HIT FLASH on the last sixteenth. |
| **108.2076** | **DROP 2** — annex bar 65 beat 4; **<150 Hz +54.4 dB, the largest band step in the file**. White X → GREEN, **held**, because the bass anticipates and the top does not arrive until the bar-66 crash 414 ms later; the crash RELEASES the X and announces the family on the same instant. Family THE RINGS, the SPIN hero. **Movers fully OFF.** |
| **134.6615** | **DROP 2B — a COLOURED RE-HIT at 0.70, YELLOW, 4 frames, NOT a white hit**: the annex measures this step 18 dB smaller than 108.208, and the second hit must not out-shout the first. CANON for 8 bars, the SEG32 callback, THE PULSE spent seven times. Family THE GRID. **Movers 0.04 + GOBO.** |
| 149.6–191.4 | The last six bars of drop 2b run **movers fully OFF — the longest laser-only passage of the show** — then the outro groove and a dark tail. |

**Open items:** two calm sections (`verse`, `build`) are named by L17 as
carrying no rest of a whole bar, and the non-drop lit share is **78.0 %** — the
second-least-dark of the six after Bunker Buster. Same taste call as above. The
analyzer cache for this song was built from a 44.1 kHz resample of a 48 kHz
master (the rate the room's capture actually runs at); resampling moves no
instant, and the show locks and fires correctly on the real server, which
settles it.

---

## What the gate measured on all six (the wire, LOCKED_HARD-scoped)

| | Overthinker | Angst | Pop Off | Type Shit | Bunker | Postman |
|---|---|---|---|---|---|---|
| laws | READY 0/1 | READY 0/1 | READY 0/1 | READY 0/1 | READY 0/1 | READY 0/1 |
| builder re-run | byte-identical | yes | yes | yes | yes | yes |
| frames after lock / faults | 10484 / 0 | 7244 / 0 | 7618 / 0 | 8395 / 0 | 11597 / 0 | 7589 / 0 |
| determinism (two renders) | identical | identical | identical | identical | identical | identical |
| dead events | 0 | 0 | 0 | 0 | 0 | 0 |
| **contrast (authored ev/bar)** | **5.73x** | **8.53x** | **4.38x** | **4.96x** | **5.92x** | **8.70x** |
| non-drop lit share | 64.0 % | 55.4 % | 56.1 % | 64.0 % | 77.4 % | 72.0 % |
| longest calm rest | 5.01 bars | 15.97 bars | 5.00 bars | 2.50 bars | 8.00 bars | 4.45 bars |
| CH14 on lit frames (band 8–32) | 10–32 | 14–32 | 13–32 | 12–32 | 12–32 | 16–28 |
| lit frames below the floor | 0 | 0 | 0 | 0 | 0 | 0 |
| CH1 in {0,235} · CH16 = 0 · CH5 verified | yes | yes | yes | yes | yes | yes |
| mover byte max outside drops (0.10 bed = 26) | 25 | 25 | 25 | 25 | 25 | 18 |
| mover byte max in every drop BODY | 10 | 9 | 10 | 10 | 10 | 10 |
| ceiling above the bed (windows / s) — all strobe-class | 4 / 1.775 | 3 / 1.200 | 6 / 2.300 | 3 / 1.275 | 6 / 2.000 | 4 / 1.600 |
| triangle max | 0.25 | 0.25 | 0.25 | 0.25 | 0.25 | 0.25 |
| real server: arm (s) | 6.438 | 21.162 | 5.702 | 4.683 | 2.720 | 2.665 |
| real server: worst live cue error | 25.7 ms | 7.2 ms | 27.6 ms | 24.5 ms | 29.3 ms | 27.8 ms |
| real server: gate refusals | 0 | 0 | 0 | 0 | 0 | 0 |
| real server: unrequested state changes | 0 | **1** | 0 | 0 | 0 | 0 |

*One DMX frame is 25 ms, so "worst live cue error 25.7 ms" is one frame.
Angst's single unrequested change is the known generative `drop_arc` field flip
at 141.173 s — a dashboard field, not a light; the wire is byte-identical with
it inert.*

---

## Through a room (a microphone chain, not a line feed)

Gate 8's one blocker was Pop Off arming at 16.0 s through a degraded chain —
*after* its own first slam. Every new show was checked against the same chain
this gate (the gate-4/5 EQ + 25 dB SNR shaping, `room_make_seed.py`), and the
question is always the same one: **does it arm before its first impact?**

| show | first impact | clean audio | through the room | margin |
|---|---|---|---|---|
| Type Shit | 68.936 s | 4.683 s | **3.130 s** | 65.8 s |
| Bunker Buster VIP | 61.241 s | 2.720 s | **2.646 s** | 58.6 s |
| Postman | 27.103 s | 2.665 s | **2.955 s** | 24.1 s |

All three arm on their first anchor, fire the same cue count as on clean audio
(1114 / 1962 / 1674), and fire **0 cues on an unconfirmed position**. Postman
has the tightest margin of the three and still has 24 seconds of room.

## PANIC, live and mid-drop

PANIC was fired on the real booted server at **110.0 s of Bunker Buster —
inside DROP 1B**. The room answered in **3 ms**: `blackout` true and
`laser_armed` false on the reply itself, and the show released the lock within
36 ms. In the render, the same test on all six shows goes **dark in ONE DMX
frame** (25 ms) from the last lit frame, and the master reaches exactly
**0.000000** on every blackout in every show.

## What is still open, across all six

| item | who |
|---|---|
| **The `extent` bench step** on the ellipse, star, and the tall carriers each show names. Until it is measured the engine charges every closed shape the worst-case half-span, so round shapes must sit at the top of the band and are capped at 0.50. Measuring it would let a saw-wheel carrier run at ~0.7 | **You**, ~2 min per shape on the rig |
| **Write-on (CH16)** is still REFUSED — `draw_verified` is false, so CH16 reads 0 on every frame of every show. The places a write-on belongs (Overthinker's 5.334 ring, the 128.001 arrival) render as plain arrivals | **You**, `laser_recal_wizard.py` step 2 (~2 min) |
| **R-head orientation** — under `mirror` the engine hands R the complement angle, which turns an asymmetric shape upside-down on one head. Every show works around it by giving R one explicit room angle | **You**, 30 s: an `arch` on both heads under `mirror`, then under `unison` |
| **Anchor 5.335's +52 ms publish skew** (Overthinker only) — keeping the anchor is what makes the ~6 s arm possible; dropping it moves the arm to 26.7 s | Engineer's call |
| **The generative drop envelope still latches under an exclusive lock** — one dashboard field flip on Angst, no light. The wire is byte-identical with it inert | Engine |
| **Bunker Buster and Postman are the least dark outside their drops** (77.4 % and 78.0 % of non-drop time still lit). Both pass every law; both would take more air | **You** — a taste call |
