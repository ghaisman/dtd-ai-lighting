# RL — Why the timecode shows read as boring (craft post-mortem)

**Date:** 2026-08-20 · **Scope:** `docs/shows/inzo_overthinker.timecode.json` (120 cues) and `docs/shows/inzo_angst.timecode.json` (101 cues), as they render through the real Director · **Purpose:** drive a from-scratch rebuild. No diplomacy.

**User verdict (verbatim):** "choreography for these shows is boring. Should be more dynamic and changing faster during high energy times. Drop is very underwhelming. Use the lasers better... Instead of reusing effects from the show, come up with the choreography from scratch. Every single beat, every note, every moment should be choreographed and dynamic, like a professional laser show. Especially the drop should be coordinated."

## Method

Both shows were rendered end to end through the real `Director` (timecode layer armed, `LOCKED_HARD` at 5.89 s / 21.13 s) against the cached real-analyzer sweep of each WAV (`logs/eval_cache/gate_inzo_*.npz`), at the Director's 100 Hz, and **every change of the published room state** was logged: look, palette, mover program, laser cue, laser/LED/mover override, LED program, pose, drop phase/arc/block/fill, moment, dims, grand master, blackout. The effective laser cue was resolved the way the real `DMXShow._resolve_cue` does it — **override wins over the auto cue** — which matters because the gate's `SurfaceRig` (`eval_show.py:SurfaceRig.step`) reads `frame.laser_cue` and ignores `laser_override`, so every gate's laser number was measured on a cue the room was not showing (see §3). Onset counts come from a spectral-flux detector on the WAVs, cross-checked against the evidence annex (it reports 103 onsets in 202.7–226 s; the detector finds 101).

Harness: `scratchpad/rl/timeline_probe.py`; timelines `scratchpad/rl/tl_ot.json`, `tl_angst.json`.

## The one-paragraph diagnosis

The shows are **arrival lists**, not choreography. Across a 4.5-minute song the room's published state changes 129 times (Overthinker) / 125 times (Angst) — once every 2.1 s / 1.6 s, and a third of those are envelope bookkeeping (`hit→burst→sustain`, moment expiries). Inside the drops the authored cue list touches **about one beat in five** (OT: 8 authored instants per 8-bar drop against 32 beats, 128 sixteenths, ~70 onsets; Angst: 20 instants in a 29-bar drop against 87 beats, 348 sixteenths, ~176 onsets), and of those instants **roughly a third do nothing** because the laser moments they fire (`beam_whip`, `triple_pop`, `laser_dark`, `scissor_arm`, `sheet_drop`) are names no surface renders. What the room actually shows during a drop is one mover gesture, one laser statement and one LED program held **for 19–23 seconds** with a periodic per-beat texture on top, plus four to six one-bar one-shots. In Overthinker the lasers spent both first-half drops (45 s, full brightness) on a **single horizontal line pinned at bar 10 and never released**. In Angst every slam collapsed to a v2 three-second envelope and the room entered **afterglow — embers, centre blooms, "no new gestures" — 2.8 s after each drop hit**, while the Director's hero scheduler dimmed the whole room to 40 % four times inside the main drop. The craft law that produced this ("author ARRIVALS, delegate per-beat texture"; "do not exceed ~5 accents per 8-bar block — the value is exactness, not count"; "120–180 events per 4-min track") did exactly what it says. The user has rejected it, and the numbers below say he is right.

---

## 1. Event-rate forensics

Grid: Overthinker 90 BPM 4/4 (bar 2.667 s, beat 0.667 s, 16th 0.167 s). Angst 150 BPM 3/4 (bar 1.200 s, beat 0.400 s, 16th 0.100 s). "Instants" = distinct authored times (a 6-cue slam cluster is one instant — one visible event). Note-resolution columns are what a show that choreographs every beat / every 16th / every onset would have.

### Overthinker

| section | span (s) | bars | cues | instants | inst/bar | inst/beat | inst/min | beats | 16ths | onsets* | beats touched |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S0–S1 intro | 26.7 | 10 | 8 | 2 | 0.20 | 0.05 | 4.5 | 40 | 160 | — | 5 % |
| S2 groove | 21.3 | 8 | 6 | 2 | 0.25 | 0.06 | 5.6 | 32 | 128 | — | 6 % |
| S3 build 1 | 21.3 | 8 | 9 | 5 | 0.62 | 0.16 | 14 | 32 | 128 | — | 16 % |
| **DROP 1** | 21.3 | 8 | 13 | 8 | 1.00 | 0.25 | 22 | 32 | 128 | 71 | 25 % |
| **DROP 1B** | 24.0 | 9 | 9 | 8 | 0.89 | 0.22 | 20 | 36 | 144 | 97 | 22 % |
| S6 speech | 24.0 | 9 | 10 | 4 | 0.44 | 0.11 | 10 | 36 | 144 | — | 11 % |
| S7 return | 21.3 | 8 | 9 | 5 | 0.62 | 0.16 | 14 | 32 | 128 | — | 16 % |
| BUILD 2 + crux | 21.3 | 8 | 14 | 7 | 0.88 | 0.22 | 20 | 32 | 128 | 109 | 22 % |
| **DROP 2** | 21.4 | 8 | 13 | 8 | 1.00 | 0.25 | 22 | 32 | 128 | 70 | 25 % |
| **DROP 2B** | 25.2 | 9.5 | 8 | 7 | 0.74 | 0.19 | 17 | 38 | 151 | 101 | 19 % |
| S11 outro | 17.4 | 6.5 | 8 | 3 | 0.46 | 0.12 | 10 | 26 | 104 | — | 12 % |
| S12 tail | 22.7 | 8.5 | 13 | 6 | 0.71 | 0.18 | 16 | 34 | 136 | — | 18 % |
| **total** | 268 | 100.5 | 120 | **65** | 0.65 | 0.16 | **14.6** | 402 | 1608 | | |

### Angst

| section | span (s) | bars | cues | instants | inst/bar | inst/beat | inst/min | beats | 16ths | onsets* | beats touched |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 intro | 20.6 | 17 | 6 | 2 | 0.12 | 0.04 | 5.8 | 51 | 206 | — | 4 % |
| 2 build A | 19.2 | 16 | 11 | 7 | 0.44 | 0.15 | 22 | 48 | 192 | — | 15 % |
| **DROP 1** | 19.2 | 16 | 12 | 10 | 0.62 | 0.21 | 31 | 48 | 192 | 153 | 21 % |
| 4 build B | 19.2 | 16 | 11 | 7 | 0.44 | 0.15 | 22 | 48 | 192 | 140 | 15 % |
| **DROP 2 MAIN** | 34.8 | 29 | 22 | 20 | 0.69 | 0.23 | 34 | 87 | 348 | 176 | 23 % |
| 6 tape-stop | 3.6 | 3 | 6 | 3 | 1.00 | 0.33 | 50 | 9 | 36 | — | 33 % |
| **RESTART** | 17.8 | 15 | 16 | 12 | 0.81 | 0.27 | 40 | 45 | 178 | 71 | 27 % |
| 8 act 3 | 41.0 | 34 | 9 | 7 | 0.21 | 0.07 | 10 | 102 | 410 | — | 7 % |
| 9 outro | 26.9 | 22 | 8 | 3 | 0.13 | 0.04 | 6.7 | 67 | 269 | — | 4 % |
| **total** | 202 | 168 | 101 | **71** | 0.42 | 0.14 | **21.1** | 505 | 2022 | | |

\* spectral-flux onsets (all bands) in the window, ±10 %.

### The gap, in numbers

* **Drops touch one beat in four or five.** The best drops in either show (OT DROP 1 / DROP 2) author 8 instants for 32 beats. The main Angst drop authors 20 instants for 87 beats. A show that choreographs every beat needs ≥ 1 event per beat on *some* surface; one that choreographs every note needs the wub/kick onsets mirrored on the fastest surface (LED gate, laser CH1 gate, mover binary cut) — ~70 per 8-bar OT drop, ~176 in the Angst main drop.
* **What an 8-bar OT drop should carry vs what it has.** Minimum for "every beat choreographed": 32 beat events + 8 per-bar mover pose/gesture changes + 4 laser statement changes (one per 2 bars) + 2 colour steps + a slam written as a ≥ 8-event first bar ≈ **55 events**. For "every note": add the ~70 onsets on the gate surfaces ≈ **120–150 events**. Authored: **7–8 instants**; rendered (after the dead laser moments): **5–7**. Gap: **7× at the floor, 15–20× at the note level.**
* **Angst main drop (29 bars):** should carry ≈ 87 + 29 + 15 + 7 + 8 ≈ **145 at the beat level**, ~**300 at the note level**. Authored: 20. Gap 7×/15×.
* **The mean spacing of authored instants inside drops is 2.7–3.6 s** (OT) and 1.5–1.9 s (Angst). At 90 BPM halftime that is one event per bar; the music's pulse in these sections is an 8th note (0.33 s) and its bass pattern moves on triplet-16ths.
* **The brief's own density law set this rate.** The craft brief (timecode-analysis, "AUTHORING BRIEF — GLOBAL LAWS") specifies "one authored ARRIVAL per phrase boundary (8 bars)", "pick 3–5 signature off-grid hits per 8-bar block … do not exceed ~5 per block — the value is exactness, not count", "target ≈120–180 authored events per 4-min track". The shows hit the brief (106 and 130 per 4-min equivalent). The brief is the bug.

---

## 2. The delegation problem — what the generative layer actually does during each drop

The contract: the show authors arrivals and the running programs supply the texture. Here is what ran, and for how long, measured from the rendered timeline. "Held" = the program/cue/statement did not change; each has internal periodic texture (per-beat bloom, 8 X-steps per bar, a 10 s ellipse) that is deterministic and therefore reads as one state after two bars.

### Overthinker (dubstep_bass: hit 0.5 s → burst 2.6 s → open-ended sustain → 8 s tail)

| drop | impact (slam machinery) | then: movers | lasers (effective) | LED | palette | block / switches | moments fired (live / dead) |
|---|---|---|---|---|---|---|---|
| DROP 1 69.335 (wub / wall / unison_pop / esc 0) | `drop_slam` + `drop_burst` + `shockwave`, **2.6 s** | `drop_ride` arc D block 0 = **"grind"**: FAN pose, ±0.10 pan ellipse on a **10 s period**, wub-follower dimmer; floor line at 55 % (esc 0). **Held 18.7 s** (7 bars) | **`ambient_lines` — the line pinned at bar 10, dim 1.0. Held 21.3 s.** `drop_burst` never reached the wire. | `shockwave` 2.7 s then `beat_bloom` **held 18.7 s** | `bloodmoon` — **unchanged from the build**, 21.3 s | block 0 only; fill at bar 7; **no SWITCH ever** | white_pop, flash, unison_hit, white_pop, spotlight, fan_wipe (live) / beam_whip (dead) |
| DROP 1B 90.668 (chase / down / bloom_center / esc 1) | same trio, 2.6 s | arc A block 0 = **"runner4"** FAN, **held 18.7 s**, then block 1 "volley" for the last 2.7 s | **`ambient_lines` still pinned. Held 24.0 s.** | `beat_bloom` **held 21.3 s** | `voltage` 24 s | block 1 at 112.0 — one SWITCH, 2.7 s before the breakdown | white_pop, unison_hit, flash, white_pop, fan_wipe (live) / beam_whip, triple_pop (dead) |
| DROP 2 181.335 (canopy / cross / ripple_lr / esc 2 / gasp) | same trio, 2.6 s | arc C block 0 = **"canopy breathe"** (crossed beams, breathing), **held 18.7 s** | `drop_burst` 2.7 s, then **`dot_scan` held 18.7 s** | `shockwave` 2.7 s, `depth_wave` **16.0 s**, `beat_bloom` 2.7 s | `bloodmoon` — **unchanged from the build**, 21.4 s | block 0 only; **no SWITCH** | white_pop, crowd_dip, unison_hit, white_pop, white_pop (live) / beam_whip, laser_dark (dead) |
| DROP 2B 202.728 (strobe / scatter / front_vs_floor / esc 3 finale) | same trio, 2.6 s | arc B block 0 = **"chase:a"** FAN, **held 18.7 s**, block 1 "scatter" for the last 3.2 s | `drop_burst` 2.6 s, then **`dot_scan` AGAIN, held 22.6 s** | `beat_bloom` **held 22.6 s** | `toxic` 25 s | block 1 at 224.06, 3.9 s before the outro | unison_hit, white_pop, white_pop, flash (live) / beam_whip, scissor_arm (dead) |

Reading the table:

* **Every OT drop is 2.6 s of slam and ~19 s of one mover gesture + one laser statement + one LED program.** The arc sequencer changes its gesture only at 8-bar SWITCH boundaries; because the show fires a new `ceremony.drop` every 8 bars, **the block clock is reset to 0 at every slam and the SWITCH — the arc machinery's only mid-drop arrival — happens zero times in DROP 1 and DROP 2** and once, 3 s before the section ends, in 1B and 2B. The entire RC drop-arc design (IMPACT → RIDE → FILL → SWITCH, escalating blocks, rotating reveals) is reduced to IMPACT → RIDE → FILL.
* **The lasers in both first-half drops were one static horizontal line at full brightness.** Cue 11 (`lasers cue ambient_lines`, 26.668) is a pin; the next `lasers cue` is `off` at 114.668. `DMXShow._resolve_cue` returns the override before the auto cue, so `drop_burst`, the beam whips, the "canopy" — none of it reached the lasers for 45 seconds of drop. The 69.335 `lasers dim 1.0` cue made the line brighter. (The gate never saw this: its `SurfaceRig` renders `frame.laser_cue`, not the override, which is why gate 3 reported `fan_wipe 15.1 %` for a show whose lasers were never on `fan_wipe`.)
* **Same laser cue for both halves of each drop pair**: `ambient_lines` ×2 (pinned), `dot_scan` ×2 (peak ring had rotated to dot_scan and `laser_phrases=5` means the peak laser ring rotates every 40 bars = 107 s at this tempo — longer than any drop). The four "different treatments" share their laser statement pairwise.
* **The main slams do not change colour.** DROP 1 and DROP 2 keep the build's `bloodmoon`; the palette step is saved for 1B/2B. The biggest hit of the night is a 0.5 s white wall that settles back into the build's colour.
* **Slam = 0.5 s.** `drop_hit_s` is 0.5 s for every hit variant (wall/down/cross/scatter). The "four different treatments" differ for half a second, then the burst (strobe chase odd/even, 8-seg laser flow + 8 Hz gate for one bar, LED wavefronts) is the same for all four.
* The only continuous variation in the ride is the **wub follower** (mover dim + laser size + ceiling together). It is a follower: it cannot anticipate, cut, or syncopate; it makes the room breathe with the LFO, which is texture, not choreography.

### Angst (big_room: `sustain_locked_only` — with no section end supplied the envelope is the v2 shape: hit 0.5 s → burst 2.6 s → **tail 5 s → done**)

| drop | impact | 2.8 s → 8.0 s after the slam | 8 s → section end | grand master inside the drop |
|---|---|---|---|---|
| DROP 1 39.773 (chase/wall/bloom_center/esc 0) | `drop_slam`/`drop_burst`/`shockwave` **2.8 s** | **AFTERGLOW** 5.2 s: `center_bloom` + `afterglow_embers` + `matrix_pop`→`gradient_line`, `drop_env` decaying to 0 by 46.7 s | `peak` ring: `ping_pong` 11.2 s; lasers `scissor`(hero) → `fan_wipe` → **`mirror_cross` pinned 9.6 s**; LED `beat_bloom` 6.4 s / `depth_wave` 4.8 s. `drop_arc=''`, `drop_block=-1`: **arc machinery off** | **0.4 for 1.3 s and 0.6 s** (two `scissor_hero` slots the Director scheduled itself) |
| DROP 2 MAIN 78.171 (canopy/down/ripple_lr/esc 1) | same, 2.8 s | **AFTERGLOW** 5.2 s (`center_bloom`, `afterglow_embers`, `gradient_line`→`beat_step`) | `peak`: `down_matrix` **16.0 s** then `center_bloom` 10.8 s; `dot_scan` interrupted by **four `scissor_hero` slots** (3.2 + 3.2 + 2.0 + 1.0 s); LED `beat_bloom` **25.6 s** | **0.4 for 9.4 s of the 34.8 s drop** (heroes), 0.0 for 1.8 s (the two authored kills — correct) |
| RESTART 116.568 (strobe/scatter/front_vs_floor/esc 2 finale) | same, 2.8 s | **AFTERGLOW** 5.2 s (`center_bloom`, `afterglow_embers`, `beat_step`→`matrix_pop`) | `peak`: `line_wave` 9.8 s; `mirror_cross` 7.6 s; LED `depth_wave` 9.8 s | 0.0 ×2 (authored kills — correct) |

Reading the table:

* **Angst has no drop sustain at all.** `_tc_drop` calls `_fire_slam(now, self._model, drop, period)` with `model=None` (no artifact), so `sustain_end_age` is None; `big_room.sustain_locked_only` then zeroes the plateau (`show/director.py:2786`). The authored `arc=canopy / arc=strobe / escalation / reveal` parameters govern **2.6 seconds**. Then the room enters the post-drop language — `afterglow` ("no new gestures", CHOREOGRAPHY 7.7; `center_bloom` on CROWN; `afterglow_embers` on the ceiling) — **while the track is at full volume**, and after 8 s hands over to the ordinary peak ring as if no drop were happening. The strobe-arc "finale" put its strobe on the wire for one bar.
* **The Director's hero scheduler fights the drop.** `_update_heroes` refuses to run "over a ceremony, a live drop envelope, a running moment" — but the envelope is over 8 s after the slam, so inside the main drop it scheduled `scissor_hero` four times, each dimming the ceiling and movers to **40 %** for the blades. 9.4 s of the loudest 35 s of the song at 40 % brightness, at instants nobody authored.
* **All three Angst drops have the same shape**: white hit → 2 s strobe chase → centre blooms and embers → whichever peak program the ring was holding. The "bloom / void+slam / restart" escalation exists on paper; in the room the differentiator is which ring member happened to be on deck.
* The longest holds inside the main drop: LED `beat_bloom` 25.6 s, movers `down_matrix` 16.0 s, palette `voltage` 34.8 s (the whole drop, one colour).

### The persistence answer

The key question was "how long does any visual state persist during a drop?" **Mover gesture: 18.7–22 s (OT), 10–16 s (Angst). Laser statement: 18.7–24 s (OT, and 45 s across each drop pair), 6–10 s (Angst, broken only by heroes the show did not ask for). LED program: 16–25 s. Palette: the full drop, 21–35 s, and in OT's two main drops the same palette as the preceding build.** Against a bar of 2.67 s / 1.2 s these are 7–9-bar and 8–29-bar holds. That is the boredom, named with its duration.

---

## 3. Laser under-use

### Authored laser instructions

| | Overthinker (268 s) | Angst (202 s) |
|---|---|---|
| `lasers.cue` statement changes | **6** (`ambient_lines`, `off`, `gradient_line`, `auto`, `ambient_lines`, `gradient_line`) | **12** (`ambient_lines`, `dot_scan`, `auto`, `mirror_cross`, `ambient_lines`, `auto`, `off`, `auto`, `off`, `ambient_lines`, `gradient_line`, `off`) |
| `lasers.dim` moves | 11 | 0 |
| laser one-shots authored | 11: `beam_whip` ×4, `fan_wipe` ×3, `triple_pop`, `laser_dark`, `scissor_arm`, `sheet_drop` | 7: `triple_pop` ×4, `beam_whip`, `sheet_drop`, `scissor_arm` |
| laser one-shots that **render** | **3** (the three `fan_wipe` flyovers, via `_busk_flyover`) | **0** |
| distinct registry cues authored | 2 real + `off` (`ambient_lines`, `gradient_line`) | 4 real + `off` (`ambient_lines`, `dot_scan`, `mirror_cross`, `gradient_line`) |
| registry cues never authored in either show | `sky_fan`, `converge_diverge`, `beat_step`, `matrix_pop`, `fan_wipe` (as a cue), `scissor`, `build_spin`, `drop_burst`, `breakdown_dots`, `pillars` — **10 of 14** | |

**The dead gestures.** `MOMENT_BARS` in `show/director.py:137` lists `beam_whip`, `triple_pop`, `scissor_arm`, `sheet_drop`, `laser_dark` as vocabulary ("publish before their surface voices land", BUSKING §1.6). No surface voice ever landed: `dmx/laser.py` reads `frame.moment` in exactly three places — the `_overlay` (gasp / laser_statement / room_wave / unison_hit / re_hit), the scissor cue's `scissor_hero` check, and the `fan_wipe` flyover. `grep -n "triple_pop\|beam_whip\|laser_dark\|scissor_arm\|sheet_drop" dmx/laser.py` returns nothing. The laser's internal M2 whip and M4 triple pop exist but are scheduled by the cue's own bar clock and ceremony counters, not by the moment name — and under these shows the ceremony counters are cold (`bars_to_drop = -1`, "timeline layer stays inert"). So **15 of the 18 laser gestures the two shows author produce no light**, including every "laser whip into the phrase turn", every "THE stab" triple pop, the "sheet lift", the "scissor hero phrase", and DROP 2's "lasers bow out for the voice". The brief warned about exactly this ("verify each named registry entry exists before authoring against it, or the shows will reference vocabulary the renderer doesn't speak"). Nobody verified.

### Laser instructions inside the drops

* **Overthinker, 92 s of drops:** 1 dim move (69.335 → 1.0), **0 statement changes**, 2 working flyovers (`fan_wipe` at 89.3 and 113.3 — both in the last bar of a drop, i.e. exits), 7 dead gestures. The lasers received **three working instructions in four drops**, and for the first two drops the statement they were holding was the pinned ambient line.
* **Angst, 72 s of drops:** 2 statement changes (`mirror_cross` at 49.373, `auto` at 116.568), **0 working gestures**, 5 dead ones.

### What the lasers did on the wire (rendered, effective cue)

| | Overthinker | Angst |
|---|---|---|
| effective laser segments ≥ 0.1 s over the whole song | **17** | 45 (of which 14 are the Director's own hero interruptions and authored kills) |
| holds ≥ 8 bars | `ambient_lines` **88.0 s / 33 bars** (26.7→114.7: build 1 + DROP 1 + DROP 1B); `dot_scan` 22.6 s (DROP 2B); `gradient_line` 21.3 s (tail) | `ambient_lines` 13.1 s; `dot_scan` 17.4 s; `mirror_cross` 9.6 s; `ambient_lines` 9.6 s; `off` 20.5 s; `ambient_lines` 20.9 s; `gradient_line` 15.1 s; `off` 10.1 s |
| bars (after lock) whose laser state differs from the previous bar | **13 of 97 = 13 %** | 33 of 150 = 22 % |
| time share, top 3 | `ambient_lines` 98.6 s, `dot_scan` 41.3 s, `gradient_line` 32.0 s | `ambient_lines` 43.7 s, `off` 35.2 s, `dot_scan` 32.8 s |
| `drop_burst` on the wire | 5.3 s (two slams — DROP 1/1B were pinned away) | 8.5 s |

**In Overthinker the lasers do something different from the previous bar in 13 % of bars, and the single most-shown laser image of a dubstep show is one horizontal ambient line (37 % of the song).** The cue sheet calls this "the Prydz move". Eric Prydz's line is held over a ten-minute build; here it is held over two drops because nobody wrote the release.

---

## 4. Why the drop is underwhelming — beat-by-beat autopsy

### Overthinker DROP 2 (bar 68 = 181.335 s; the show's biggest slam)

Preceding 1.5 s (the crux, authored well): 179.850 dims to 0.12/0.08/0 for the last spoken line; 181.013 blackout hold 0.31 s riding the lowpass gate; released 181.323.

| time | bar:beat | what the room does | what is missing |
|---|---|---|---|
| 181.32 (−1 frame) | 67:4 | The `look: auto` release lands one tick before the ceremony: for 10 ms the frame is `peak` / `scatter_chase` / `scissor` cue / `scissor_hero` moment / **grand_master 0.4**. A glitch frame at the most important instant of the show. | Order the release after the slam, or make `ceremony.drop` imply it. |
| 181.335 (frame 0) | 68:1 | `impact`: movers snap to CROSS canopy, white, full, prism, frozen; lasers white wide geo fan size 1.0; LED solid white wall. Palette **still `bloodmoon`** (no colour event). | The hit is one frame of white. A coordinated slam is a *sequence*: white wall → 2nd-8th palette snap → 4th-8th reveal ripple L→R → beat-2 laser write-on → beat-3 ceiling shockwave → beat-4 floor-line echo. At least 8 authored events in bar 1. There are 2 (the ceremony and the pose release). |
| 181.835 (+0.5 s) | 68:1.75 | `burst`: strobe chase odd/even, one dark snap to CROSS at the bar turn; lasers 8-seg forward flow, opposing rotation, 8 Hz gate for one bar; LED wavefronts booth→back. | Correct texture but generic — identical for all four OT slams and all three Angst slams. The drop's identity (the 68 dB high-band jump, the wub pattern that starts on beat 3) is not in it. |
| 183.93 (+2.6 s) | 69:1 | Sustain: movers → `drop_ride` **canopy breathe**, look → `peak`, lasers → `dot_scan`, LED → `depth_wave`. From here to 202.67 nothing but moments changes. | Bar 2 of the drop should be a new statement, not the hand-over to a ring. |
| 185.00 | 69:2.5 (beat16 6) | `white_pop` on the ceiling. | One LED pop per bar is the entire authored rhythm. The wub plays ~9 onsets per bar. |
| 186.67 | 70:1 | `crowd_dip` (2 bars): the front line dives to the apron and back. | Fine, but it is the only mover event in the drop. |
| 191.00 | 71:2.5 (beat16 10) | `unison_hit`: 13-head white flash + LED + triangle, 1 beat. | — |
| 197.00 | 73:3.5 (beat16 14) | `beam_whip` → **renders nothing**. | Bars 72–74 (8 s) have no working event at all. |
| 198.33 | 74:2.5 | `white_pop` ceiling. | — |
| 200.00 | 75:1 | `drop_fill` starts (last bar of block 0): LED `beat_bloom`, movers' canopy fill (uncalibrated → depth chase double-time). | This is the only place the arc machinery varies itself, and it is unauthored. |
| 200.48 | 75:1.3 | `laser_dark` (the vocal break) → **renders nothing**; lasers stay on `dot_scan` through the bass collapse. | The one authored laser *silence* in the drop is a no-op. |
| 202.50 | 75:4.75 | `white_pop` triangle — the pickup 16th (good, exact). | — |
| 202.728 | 76 +65 ms | DROP 2B ceremony resets the arc (block 0 again), `toxic` palette, scatter hit. | The first colour event since bar 60 (42 s ago). |

**Where it goes static:** at +2.6 s. From 183.93 to 202.67 (18.7 s, 7 bars) the room is canopy-breathe + dot_scan + depth_wave + bloodmoon, with 4 working one-bar moments, 2 dead ones and 1 automatic fill. **The impact is carried by a single 0.5 s slam with a 2.1 s generic burst behind it and nothing authored behind that.** A professional show would have, conservatively, 4–16 more events at: bar 1 (the slam sequence, +6), bar 2 (statement arrival, +2), every bar turnaround (pose/gesture or laser statement, +6), the wub's off-beats (gate accents, +20–30), the vocal break at 200.48 (a real laser kill + mover freeze, +2), the pickup into 2B (a 3-hit build, +3).

### Angst DROP 2 MAIN (bar 65 = 78.171 s; "THE hit of the song")

Preceding: 75.771/76.171/76.571 three white blinks (good), 76.971 **void bar** blackout 1.15 s (good).

| time | bar:beat | what the room does | what is missing |
|---|---|---|---|
| 78.13 | 64:3.9 | Blackout released 40 ms early; grand_master back to 1.0 on `build_rise` / `build_spin` / `charge` for 4 frames. | The release should land *into* the slam (same tick), or the hit should be the thing that un-blacks the room. |
| 78.17 (−1 frame) | 65:1 | `look: auto` lands first: one tick of `groove` / `beam_ladder` / `converge_diverge` / `depth_wave`. | Same ordering glitch. |
| 78.18 | 65:1 | `impact`: down-slam hit (heads low, all-ON), `drop_burst` white fan, `shockwave`, palette `voltage`. | 1 event + 1 colour. Bar 1 needs the sequence, as above. |
| 78.68 → 80.78 | 65:2 → 67:1 | burst: strobe chase, laser 8-seg + 8 Hz gate, LED wavefronts. | — |
| **80.78 (+2.6 s)** | 67:1 | **`tail`. drop_env starts decaying.** | The envelope is over; the music has 27 more bars. |
| 81.01 | 67:1 | **`afterglow`**: `center_bloom` (CROWN, per-beat bloom decaying with drop_env), `afterglow_embers` on the ceiling, lasers `gradient_line` (afterglow ring). | The room is visibly winding down 3 s into the loudest section. |
| 81.50 | 67:3.33 | floor flash (transcribed triplet) — 4 floor heads, 1 beat. | The only authored event in bars 66–68. |
| 83.01 | 69:1 | lasers → `beat_step` (afterglow ring rotation, `laser_phrases=1`). | Unauthored. |
| 84.04 | 69:3.67 | `triple_pop` → **renders nothing**. | — |
| 85.14 | 70:3 | `drop_env` reaches 0. | — |
| 86.02 / 86.18 | 71:2.5 / 71:3 | `white_pop`; look → `peak`: `down_matrix` / `dot_scan` / `beat_bloom`; `drop_arc=''`. | The drop machinery is gone for good. |
| 87.57 / 87.77 | 72:3.5 / 73:1 | `unison_hit` then floor flash on the block-2 downbeat. | The "block-2 SWITCH" in the cue sheet is a flash; no statement, pose, colour or laser change. |
| **89.12 → 92.32** | 74:1 → 76:3 | **`scissor_hero` scheduled by the Director: grand_master 0.4, movers freeze on WALL at 0.15, lasers scissor.** | Nobody asked for this. The room dims by 60 % for 3.2 s at bar 74 of the drop. |
| 92.37 | 76:3.5 | `beam_whip` → **renders nothing**. | — |
| 92.80 → 93.35 | 77:1.2 | authored kill (blackout 0.55 s) — good, exact. | — |
| **93.92 → 97.12** | 78:1 → 80:2 | **second `scissor_hero`, grand_master 0.4.** | — |
| 97.17 / 97.37 | 80:3.5 / 81:1 | `white_pop`, `unison_hit` on the re-slam. | The re-slam (the music dips 2 beats and slams again) gets one white flash. It should be a second authored hit sequence. |
| 99.50, 101.97 | | floor flash, `white_pop`. | — |
| 102.22 | 85:1 | movers → `center_bloom` (peak ring rotation, 16 s after `down_matrix`). | Unauthored. |
| **103.54 → 105.58** | 86:1 → 88:1 | **third `scissor_hero`, 0.4.** | — |
| 105.64 | 87:3.67 | `triple_pop` → **nothing**. | — |
| 105.77 → 106.92 | 88 | authored one-bar kill — good. 106.97 `unison_hit` on the restore — good. | — |
| 109.17, 110.87 | | floor flashes. | — |
| **111.82 → 112.82** | 93:1 → 93:3.5 | **fourth `scissor_hero`, 0.4**, then `mirror_cross` for 0.15 s. | — |
| 112.87 / 112.97 | 93:3.75 / 94:1 | last `white_pop`; tape-stop cut to black. | — |

**Where it goes static / wrong:** the drop does not go static so much as it **goes away** — at +2.6 s the envelope is in tail, at +2.8 s the room is in afterglow, at +8 s it is an ordinary peak section with the hero scheduler free to dim it. The impact is a 0.5 s down-slam, a 2 s burst, and then a wind-down. Of the 19 authored one-shots in the drop, 4 are dead laser gestures and 9 are single-surface floor flashes or ceiling pops; there are **no authored pose changes, no authored laser statement changes, no authored colour changes after the slam, no authored mover gesture changes** in 29 bars. A professional show has, at minimum: the bar-1 slam sequence (+6), a statement change at bar 9 (the SWITCH the sheet claims, +3), the re-slam at 97.37 as a full second hit (+4), a colour step per 8 bars (+3), the kill restores as reveals rather than flashes (+2 each), and the triplet wub line on the gate surfaces throughout (+60–80).

---

## 5. Repetition audit

### Overthinker: the accent template

Accent position relative to each drop's first bar (bar+offset; beat16 in the bar):

| drop | bar+1 | bar+3 | bar+5 | extras |
|---|---|---|---|---|
| DROP 1 | **white_pop ceiling @ +1.37 (b16 6)** | **unison_hit @ +3.62 (b16 10)** | **beam_whip @ +5.87 (b16 14)** | flash +2.87, white_pop +4.37, spotlight, fan_wipe +7.5 |
| DROP 1B | **white_pop ceiling @ +1.37 (b16 6)** | **unison_hit @ +3.62 (b16 10)** | **beam_whip @ +5.87 (b16 14)** | flash +4.37, triple_pop +6.0, white_pop +7.5, fan_wipe +8.5 |
| DROP 2 | **white_pop ceiling @ +1.37 (b16 6)** | **unison_hit @ +3.62 (b16 10)** | **beam_whip @ +5.87 (b16 14)** | crowd_dip +2.0, white_pop +6.37, laser_dark, white_pop +7.94 |
| DROP 2B | unison_hit +1.14 (b16 2.667) | white_pop +2.39, +3.48 | beam_whip +5.64 (b16 10.667) | scissor_arm +5.98, flash +8.85 |

**Three of four drops place the same three gestures on the same three sub-beats of the same three bars.** The cue sheet's "why" column calls each of these "the and-of-2 a reactive system never lands" / "syncopated room hit on the and-of-3" / "whip into the phrase turn" — the same three sentences, three times. Beat16 histogram across all OT drop one-shots: 6 ×6, 14 ×5, 8 ×4, 10 ×3, 0 ×3 — 21 of 26 on four slots. Inter-accent gaps: 1.5 bars ×4, 0.75 ×3, 2.25 ×2. This is the "periodic generator wearing a transcription's clothes" the gate flagged in Angst, present in Overthinker too and never flagged because the gate only histogrammed Angst.

One-shot vocabulary for the whole show: `white_pop→ceiling` ×9, `unison_hit` ×5, `flash→movers` ×4, `beam_whip` ×4 (dead), `white_pop→triangle` ×3, `fan_wipe` ×3, and nine singletons. **Two gestures (ceiling pop, white unison) are 14 of 23 drop one-shots.**

### Angst

Gate 2 re-transcribed the accents and they are genuinely on measured onsets now (14 distinct beat16 slots, triplets present). But: `flash:floor` ×14 and `white_pop movers+ceiling` ×12 are **26 of 37** drop one-shots; beat16 10 is still the modal slot (8 of 33 on-grid); and every one of the 37 is a single-beat intensity flash on one or two surfaces. Transcribing the rhythm correctly and then playing it on one drum is still one drum.

### Do the different drops look different in the room?

* **OT DROP 1 vs DROP 2**: same 0.5 s white hit (wall vs cross — both white, both frozen), same 2.1 s burst, same palette as their builds (`bloodmoon` both), same LED family, same accent template at the same bars. Differences: mover gesture (grind-on-FAN vs canopy-breathe) and the laser (pinned ambient line vs dot_scan). **Two of five surfaces differ, for 19 s, after an identical first 2.6 s.**
* **OT DROP 1B vs 2B**: runner4 vs chase:a on the same FAN pose; ambient line vs dot_scan; `beat_bloom` both; `voltage` vs `toxic`. Same accent template.
* **Angst ×3**: identical shape (hit → burst → afterglow → ring). The reveal/arc/escalation parameters the cue sheet enumerates — "three distinct arcs, three distinct hit variants, three distinct reveals" — are visible for 0.5–2.6 s each. What differs for the remaining 15–30 s is which ring member happened to be on deck (`ping_pong`/`mirror_cross`, `down_matrix`/`dot_scan`, `line_wave`/`mirror_cross`) — i.e. luck.
* **Across the two songs**: both open on `deep` + `dusk` + `ambient_lines`; both breakdowns are `deep` + `ambient_lines` + heartbeat; both speech passages are `deep`, laser silence, one `gradient_line`/`ambient_lines` arrival, `spotlight` + `heartbeat` + `call_response`; both builds are `lift` (`build_rise`/`build_spin`/`charge`) with a `sheet_drop` (dead) at −4 bars and `focus` converge; both finales are a strobe arc; both end on a blackout button. The two shows are the same show with different timestamps. That is what "reusing effects from the show" looks like from the floor.

### Other repetition

* The `lift` look is 42.6 s of OT and 34 s of Angst — every build is the same `build_rise` glide FAN→FOCUS + `build_spin` + `charge`, and the `sheet_drop` that was supposed to distinguish the level-3 builds renders nothing.
* Every laser silence resolves into `ambient_lines` or `gradient_line` (OT: 3 of 3; Angst: 3 of 3).
* Every slam cluster is the same six cues (pose auto, dim ×3 → 1.0, look auto, ceremony.drop).

---

## 6. What to keep

The gate praised specific moments. Honest assessment against the new brief ("every beat choreographed"):

| moment | what it is | verdict |
|---|---|---|
| **OT crux**: 179.850 dims 0.12/0.08/0 for the last spoken line → 181.013 blackout riding the 0.32 s lowpass gate → 181.335 slam | Authored to the sound, to the millisecond; a 1.5 s inversion before the biggest hit | **KEEP, verbatim.** This *is* "every moment choreographed". Density does not kill it — density makes it land: a 0.31 s hole in a dense field reads bigger than a hole in a sparse one. Fix the one-frame glitch (release after slam). |
| **OT 202.728 dragged slam** (`t_s`, 65 ms behind bar 76) + 202.501 pickup 16th | The thesis: light on the sound, not the grid | **KEEP, and generalise.** In the rebuild every hit is authored to its onset; this stops being a showpiece and becomes the rule. |
| **OT 128.001 `gradient_line` arrival** after 13 s of laser silence in the Watts passage | One arrival, held | **KEEP the shape, not the sparsity.** Speech should still be the contrast — but choreographed at *speech* cadence (sentence boundaries, breath pauses, the bass re-entry at 138.295), with micro-events (size, write-on, dim breaths on the phrases) rather than one event per 10 s. The laser silence → one write-on arrival is the right idea; make the arrival a write-on (M6 exists) and time the held line's 2-phrase re-lights to sentences instead of the cue's internal clock. |
| **Angst tape-stop** 112.968–116.568: black → triangle spotlight for the voice → black → dims restored 100 ms before the restart slam | The best 3.6 s in either show | **KEEP, verbatim.** |
| **Angst void bar** 76.971 (blackout 1.15 s after three blinks) | Room does what the track does | **KEEP the void; rebuild the approach.** Three blinks in the last bar is the generic `build_rise` final-bar gesture; the last 4 bars should be authored per beat (blink pattern that accelerates, convergence per bar, laser sheet that actually lifts). |
| **Angst 175.860 filter re-open** (dim 0 → 1, `gradient_line`, `aurora`, `room_wave` on the novelty maximum) after 174.164 strip-to-one-element | — | **KEEP.** |
| **Angst kill doublets** (92.800, 105.769, 122.568, 132.167) and the **133.180 early re-entry hit** | Exact darks on engineered gaps; one hit 185 ms ahead of the grid | **KEEP the kills; upgrade the restores.** A restore is a reveal (ripple, bloom, write-on), not a white flash. |
| OT outro "no cue at 226.662" / fall with the music at 227.950 | An omission as a gesture | **KEEP** — but only because the tail after it is dense enough to make an omission visible; today it is one omission among many. |
| The four-hit-variant / escalation idea (wall → down → cross → scatter; 0 → 3) | Right instinct | **KEEP the intent, kill the implementation.** Escalation by *subtraction* (drop 1 withholds the floor, the strobe, the gasp) made the first drop of each song a non-event. Escalate by vocabulary and colour; every drop gets the full rig. Each hit variant needs to be a 1–2 bar authored sequence, not a 0.5 s pose. |
| Pinned looks (`deep`/`groove`/`lift`) that state the scene between slams | — | **KILL as the primary mechanism.** Under the new brief the show authors the programs, poses, statements and colours directly on the bar/beat; a "look" pin that hands the drop to a ring rotating every 40 bars is the delegation the user rejected. |
| The `ceremony.drop` cue as the whole slam | — | **KILL.** It is a 2.6 s envelope that (a) resets the arc clock on every re-use, (b) has no section length on a `sustain_locked_only` profile and collapses to the v2 tail, (c) differs between variants for half a second. The slam must be authored as a sequence of per-beat/per-16th events on every surface, and the engine must give the show a way to say "this drop is N bars". |

### Root causes the rebuild must not carry forward

1. **The craft law.** "Author arrivals, delegate texture" + "≤ 5 accents per 8-bar block" + "120–180 events per 4 min" produced 0.2 events per beat in the drops. Replace with: every beat has an authored event on at least one surface; every onset of the lead rhythmic element has a gate-surface event; every bar has a pose/gesture or statement change; every 4 bars a colour step; the slam is a ≥ 8-event bar.
2. **Rings, heroes and the moment fallback stay live under LOCKED_HARD.** The peak laser ring (40 bars), mover ring (16 bars) and LED ring (24 bars) rotate on their own clocks; the hero scheduler dimmed Angst's main drop four times. Under an authored show the generative schedulers must be inert; the show owns the clock.
3. **Dead vocabulary.** 15 of 18 authored laser gestures had no renderer. Every name a show file uses must be rejected by the validator unless a surface implements it (`tests/test_busk.py:289` only checks the name is *in the dictionary*).
4. **Pins without releases, and a gate that could not see them.** `ambient_lines` pinned through two drops; the gate's `SurfaceRig` ignores `laser_override`/`mover_override` and so measured a show that was not on the wire. Fix the rig to resolve exactly as `DMXShow` does, and make the validator flag any laser/ceiling/mover pin that crosses a `ceremony.drop`.
5. **Envelope plumbing.** `_tc_drop` passes no section length; `big_room` zeroes its plateau without one; the slam resets the block clock. An authored drop needs an authored length, and an authored SWITCH needs to be a cue, not a side effect of a timer.
6. **One colour per drop, the same colour as the build.** Palette is the cheapest large-scale change the rig has (every surface obeys it) and it moved 10 times in 268 s.
7. **One moment slot.** `frame.moment` is a single field held for `MOMENT_BARS` (a `white_pop` holds it for a full bar although the pop lasts 150 ms). Two accents in one bar cannot coexist; the rebuild needs per-surface accent lanes with sub-beat durations.

### Targets for the rebuild, stated as numbers

| | today (OT DROP 2) | rebuild floor | rebuild "every note" |
|---|---|---|---|
| authored instants per 8-bar drop | 8 (6 rendered) | ≥ 55 | 120–150 |
| longest hold of any mover gesture / laser statement / LED program inside a drop | 18.7 s / 18.7 s / 16.0 s | ≤ 1 bar / ≤ 2 bars / ≤ 2 bars | — |
| laser statement changes per drop | 0 | ≥ 4 | ≥ 8 + gate accents on every bass onset |
| bars whose laser state differs from the previous bar | 13 % | ≥ 60 % in drops | — |
| colour events per drop | 0 | ≥ 2 | per 4 bars + the slam |
| events in the slam's first bar | 2 | ≥ 8 on ≥ 4 surfaces | — |
| gestures authored that render nothing | 15 of 18 laser gestures | 0 (validator-enforced) | 0 |
| unrequested generative changes inside a drop (ring rotations, heroes, fallback moments) | 4 heroes + 3 rotations (Angst main) | 0 | 0 |
