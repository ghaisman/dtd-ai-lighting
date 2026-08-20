SUMMARY:
R-L PROFESSIONAL LASER CHOREOGRAPHY — the "every beat, every note" brief for the laser-forward rebuild (2× ZQ03251 at 100%, everything else a 25% bed). The user's verdict ("boring, drop underwhelming, use the lasers better") is, in pro terms, a DENSITY-HIERARCHY problem, not a vocabulary problem: the shipped shows author ~0.17 laser cues per bar (Overthinker: 17 laser cues in 100 bars; the drops carry 1–2 laser events each) while a professional beam show runs three simultaneous layers — a STATEMENT that changes every 4–16 bars, a GESTURE lane firing 1–2× per bar, and a TICK lane that answers individual drum/bass notes — and a drop bar alone carries 8–12 discrete laser events. What the pros say, in their own words: "I want the music to sound like it's painting the lasers... every little sound, every little nuance, every tonal shift in a bass frequency" (Corbin Sharpe, Levity/EyeKandi); "if you just hit the breakdown and hit the drop, you're already one of the top one percentile" (Anthony Garcia, Laserface); "Hit the beat, the off beat. But wait for the last possible moment. Then save something for the next drop, and the next" and "a maximum of two colors at once" (Ed Warren, Skrillex/Fred again../Four Tet MSG); "the lasers and lighting would sequence every four beats on the drop to fire beams as fast and as bright as possible" (David Fairless/ER Productions, Alison Wonderland). Delivered: (1) a 22-primitive vocabulary with musical use, change rate, two-laser form and the ZQ03251 channel path; (2) the three-layer density model with events-per-bar budgets per section and the anti-periodicity rules that keep dense from becoming wallpaper; (3) a frame-accurate drop dissection (approach / void / impact / ride / exit) with a template at 90 BPM 4/4 half-time and 150 BPM 3/4; (4) nine named style references reduced to what transfers to two heads; (5) the two-projector craft (six symmetry modes and what reads big); (6) laser + 25%-bed interplay rules; (7) bar-numbered application to Overthinker and Angst. Cited where a source exists; numbers that are synthesized practitioner norms are marked [house].

FINDINGS:

## 0. The diagnosis in numbers

- Current authored laser density (docs/shows/*.timecode.json): Overthinker 17 laser cues / ~100 bars (0.17/bar), 6 of them `cue` changes and 11 dimmer levels; Angst 12 laser cues / ~160 bars. Drop 1 of Overthinker (bars 26–43, 17 bars) has ONE laser event (`dim 1.0` at bar 26). The generative rings fill the gap with phrase-locked statements (changes every 5 phrases ≈ 40 bars at peak) plus `beat_step` pops. That is a pro AMBIENT density applied to a drop.
- Pro reference density, reconstructed from the practice described below: a beam show at a drop runs a statement layer (changes every 4–8 bars), a gesture layer (1–2 events per bar, on bar turnarounds and fills), and a tick layer answering every kick/snare/wub (4–16 events per bar as parameter moves, not cue changes). Drop bar 1 alone: impact frame, color snap, 2 strobe stabs, 2–4 note-follow moves, 1 geometry gesture = 8–12 events in 2.67 s at 90 BPM. [house; consistent with Garcia's "every beat / two beats / four beats / half beat" alternation menu and Fairless's "every four beats" sequencing]
- The failure the user named ("periodic sameness, a generator wearing a transcription's clothes") is exactly what ILDA judges score down: "repetitious" beam elements, "insufficient variety in beam effects," beams "unrelated to the audio track"; the top score requires "all visual elements well designed and synchronized precisely to the originally produced soundtrack" ([ILDA judging](https://www.ilda.com/awards_judging.htm)). ILDA's 2025 scoring: Artistic Competency / Quality and Variety of Laser Effects / Visuals Following Music, each 0–10 ([ILDA 2025](https://www.ilda.com/awards2025.htm)).

## 1. Vocabulary at note resolution — the primitive grammar

Conventions: "rate" = how often the primitive itself changes state in pro practice; "2-laser form" = what the pair does; "ZQ path" = the channel route on our fixture (from RB/RB2: CH1 gate, CH2 color banks, CH3 flow, CH4/5 pattern group/select, CH8 size, CH9 zoom-cycle (never), CH10 rotate angle, CH11 rotate speed, CH12 yflip, CH13 X, CH14 Y, CH15 wave, CH16 draw). Industry effect names per [Pangolin effect types](https://pangolin.com/blogs/news/types-of-laser-shows), [LaserOS](https://www.laseros.com/blog/laser-effects/), BEYOND's effect engine ([Pangolin wiki](https://wiki.pangolin.com/beyond:effects)).

| # | Primitive | What it is | Musical use | Rate | 2-laser form | ZQ path |
|---|---|---|---|---|---|---|
| 1 | Static fan | Radiating lines from one aperture, parked | Verse/groove carrier; the "held statement" | Change every 4–16 bars | Mirrored pair = a single symmetric object; opposed angles = "V" roof | edge 0.20 / size / angle |
| 2 | Sweeping fan | Fan rotating or translating continuously | Groove motion floor; build ramps | Speed changes per 8 bars; never parked mid-sweep | Mirror gives counter-rotation for free (scissor) | CH11 ≤0.15 groove, ≤0.44 for L/R symmetry |
| 3 | Opening / closing fan (aperture) | Fan size breathes or snaps | THE beat primitive: open on kick, snap shut on snare; wub-follow | Per beat / per 8th / LFO-rate | Unison = big breath; alternate L/R = call-and-response | CH8 per frame |
| 4 | Tunnel / cone | Scanned circle = volumetric cone | Sustain/plateau carrier, euphoric sections; "the drop finally triggers a full tunnel" ([Starshine](https://www.starshinelights.com/blogs/news/what-is-a-laser-show)) | Size pumps per beat; rotation slow | Twin cones over booth; alternate-size L/R per bar | circle select (bench byte pending), CH8 pump |
| 5 | Sheet / plane | Wide flat fan, no spin — "a false ceiling… raising and lowering it to change the feeling of the space" ([Pangolin](https://pangolin.com/blogs/news/types-of-laser-shows)) | Breakdown/atmosphere; build compression (descending ceiling) | Height moves over 4–16 bars; snaps at impact | One sheet each, stacked at two heights = depth | geo 0.03 line, CH14 glide |
| 6 | Liquid sky | Sheet + haze swirl + slow wave | Ambient/intro/outro; the "beautiful" register | Near-static; wave 0.08–0.15 | Both at same height = one ocean | line + CH15 |
| 7 | Scanning dots / starfield | Dot field drifting or stepping | Breakdowns; "distant" texture; peak: stepped scan | Drift 8 bars; scan 8 steps/bar | Mirror converge-scan | dots 0.20 + CH13 steps |
| 8 | Line scan / wipe | A line or fan translating edge-to-edge in ≤1 beat | Fills, bar-4/8 turnarounds, riser tops | 1 beat travel; ≤2 per phrase in groove, 1 per bar in peak | Mirror = wipe toward and THROUGH each other, crossing at center on the half-beat | CH13 per frame (27 frames/beat at 90 BPM) |
| 9 | Flyover | Sheet/fan dives over the room and returns | Pre-drop lift, hook entries | 1–2 beats round trip | Unison | CH14 round trip inside Y band |
| 10 | Beam chase | Sequential beams across an array | Hi-hat / arpeggio lanes in multi-projector rigs | 8th/16th | Not available per-beam on ZQ — approximate with 8-step X ladder ≤1 bar ("beam stairs") | CH13 stepped |
| 11 | Strobe / chop | Gate the output at 5–8 Hz over a held shape | Snare rolls, build tops, impact, drop bar 1/3 stabs | 0.25–0.5 s bursts; ≤8 Hz gate | Unison for hits; alternate L/R at 4 Hz reads as 8 Hz ping-pong | CH1 gate via _strobe_grant |
| 12 | Blackout stab | Full dark for 1 frame to 1 beat | Punctuation: before every arrival, on rests, on the "and" before a re-entry | 1–2 per phrase groove; 1 per bar peak max | Both dark = rest; one dark = accent | CH1 |
| 13 | Color split across the array | Half the beams one hue, half another; or L one, R another | Verse/chorus identity; "halfway of blue beams that change to white every beat… two beats… four beats… half beat" (Garcia) | Alternation per 1/2/4 beats | L/R two-color = the cleanest split with two heads | CH2 SEG2 102 or per-unit color |
| 14 | Color chase / gradient flow | Bands moving along the pattern | Peak texture; "rainbow line" | Flow 0.25–0.30 peak; 0.06–0.14 groove | Opposite flow direction L/R | CH2 153/186/232 + CH3 |
| 15 | Color snap | Whole-rig hue change on an instant | Downbeats, section boundaries, impact+1 | Per 4/8 bars; per beat only in the final build bar | Unison | CH2 |
| 16 | White hit | Everything white, max size, 2–3 frames | Impact frame only; "the slam is an accent, not a color" | 1 per drop | Unison, crossed | CH2 white |
| 17 | Mirrored pair | L = mirror(R) | Default; reads as ONE big object | — | — | mirror patch |
| 18 | Opposed pair | Counter-rotating / diverging | Tension, builds, scissor hero | 1 phrase per 4 | — | mirror + CH11 |
| 19 | Canon / call-and-response | L fires, R answers a beat (or 8th) later | Syncopated drums, vocal chops, the "and" | Per beat / per bar | The two-head signature move | per-unit timing offset |
| 20 | Solo / asymmetry | One head only | Accent, "surprise" beat, left-right panning of a synth | ≤1 per 2 bars | — | CH1 per unit |
| 21 | Write-on / draw | Pattern draws itself in over 1–2 beats | Arrivals, chorus entries | Every 2nd statement change | Unison | CH16 2–63 |
| 22 | Yflip jump-cut | Instant horizontal flip | Zero-motion editorial cut on a beat | Per accent | Alternate L/R | CH12 |

Out of scope on this rig: graphics/text/logos, audience scanning (policy: all output terminates above head height; the high-power class at Levity is likewise "terminated above everybody… a pretty thin little laser wall" per Sharpe), per-beam chases (no per-beam control), CH6 auto-modes and CH9 zoom cycles (the fixture's own show = toy).

Hot-beam rule carried forward: "keeping hot beams continuously moving" ([Pangolin](https://pangolin.com/blogs/news/types-of-laser-shows)) — never park a zero-scan dot.

## 2. Note-level density craft — dense AND surprising

### 2.1 The three-layer model (what pros actually run simultaneously)

The density a pro show has is not one thing changing fast; it is three things changing at three rates, and the ear/eye assigns each to a different musical element.

| Layer | Changes every | Carries | Authored as |
|---|---|---|---|
| STATEMENT (carrier) | 4, 8 or 16 bars — on phrase boundaries only | Shape family, symmetry mode, base color, height | `lasers.cue` + palette |
| GESTURE | 1–2 per bar in peak; 1 per 2–4 bars in groove; 0 in ambient | Wipes, flyovers, stairs, yflip cuts, color snaps, strobe bursts | `accent` one-shots on exact bar.beat16 |
| TICK (note-follow) | Every transcribed note of the lead lane | Size/aperture, brightness gate, position nudge, color split flip | A LANE, not cues: the running program follows the transcription's kick/snare/wub/lead lanes |

Corbin Sharpe describes exactly this division: "I don't utilize a lot of very complex cues. I do a lot of things that are very minimal, but when utilized with the musicality — I want the music to sound like it's painting the lasers… Every little sound, every little nuance, every tonal shift in a bass frequency" ([EDM Identity](https://edmidentity.com/2026/01/22/levity-lasers-corbin-sharpe-interview/)). Adam LaBay's work for Sophie turned BEYOND into "a real time live laser synthesizer… all laser effects are generated by the music she creates live. If she drops in a new synthesizer patch or changes a rhythm pattern, the lasers react instantly" ([PLSN](https://plsn.com/articles/plsn-interview/laser-specialist-adam-labay/)). BEYOND's effect engine is built for it: every oscillating effect has duration "in Time (seconds) or in Beats," with delay/phase, damping and waveforms (linear, accelerate, decelerate, ping-pong, discrete steps, random) ([Pangolin wiki](https://wiki.pangolin.com/beyond:effects)) — i.e. pros set size/rotation/color oscillators to 1/2, 1, 2 or 4 beats and let the BPM clock drive them.

### 2.2 Events-per-bar budget by section [house, derived from §3–§4 sources]

| Section | Statement | Gesture | Tick lane | Total discrete laser events / bar | Dark ratio |
|---|---|---|---|---|---|
| Intro / speech / ambient | 1 per 8–16 bars | 0 | none (slow wave only) | 0.1–0.25 | lasers dark ≥50% of the time |
| Groove / verse | 1 per 8 | 1 per 2–4 bars | kick-follow on size, small | 1–2 | 1 dark beat per phrase |
| Build (last 16 bars) | 1 per 4 → 1 per 2 | 1 per bar → 1 per beat in bar −1 | snare-roll strobe from bar −2 | 2 → 8 (doubling every 4 bars) | void of 1/8–1 beat before impact |
| Drop bar 1 | new | impact + 2–3 stabs | every kick/snare/wub | 8–12 | 0 (but the 2–3-frame white hit IS a contrast event) |
| Drop body | 1 per 4–8 | 1 per bar (turnarounds) | every kick/snare/wub | 4–8 | 1 dark 8th per 2 bars (the "and" rest) |
| Drop bar 8/16 (fill) | — | 2–4 (stairs/wipe/strobe) | — | 6–10 | dark on the last 8th before the re-entry |
| Breakdown | 1 per 8–16 | ≤1 per 8 | none | 0.25–0.5 | ≥1 full dark bar per 16 |
| Outro | 1 per 16 | 0 | none | ≤0.1 | ends dark |

Pros run this as "design in phrases, not spam" ([Starshine pro playbook](https://www.starshinelights.com/blogs/news/laser-for-light-show-pro-guide)) and "Avoid overloading cues — sometimes less is more" ([Limelight timecode guide](https://www.limelightwired.com/post/programming-timecoded-lighting-shows)). Both are statements about the STATEMENT layer, not the tick layer — the tick layer is what makes the rig look played.

### 2.3 What repeats vs what varies (the anti-wallpaper rules)

1. **Repeat the grid, vary the content.** The tick lane repeats rhythmically (that is what reads as "in time"); the statement must NOT repeat its shape within a section more than twice in a row (AAB, then A'). ILDA's explicit demerit is "repetitious" beams.
2. **Rule of 2-then-change in peak, 4-then-change in groove** [house]: the same gesture may fire on two consecutive turnarounds; the third must differ (wipe, wipe, STAIRS; or L-solo, R-solo, unison).
3. **Follow the off-beat, not just the kick.** Ed Warren: "I've always followed the off beat whenever possible… Hit the beat, the off beat. But wait for the last possible moment" ([EDM.com](https://edm.com/interviews/skrillex-fred-again-four-tet-msg-rave-how-ed-warren-designed-lighting-lasers/)). Practical: in half-time dubstep the SNARE on 3 is the hit the crowd feels; kick-on-1 gets the open, snare-on-3 gets the chop/strobe, and the "and of 4" gets the blackout stab before the next bar.
4. **Follow the lead instrument, not the grid.** Sharpe: "every tonal shift in a bass frequency." The wub LFO rate (1/4, 1/8, 1/16 — dubstep wobble practice) should drive aperture size directly; when the producer switches LFO rate mid-bar, the fan must switch with it. A laser that pulses at a constant 1/8 while the bass does 1/16 triplets is the "generator in transcription's clothes" tell.
5. **Hierarchy, not equality.** Every note gets a response but not the same size of response: kick = 100% aperture event, snare = gate/chop, hat = nothing or a 1-frame brightness tick, wub = continuous size, vocal chop = yflip cut or color split flip, riser = position ramp. "Every note choreographed" means every note is ASSIGNED, not every note is LOUD.
6. **Odd cycles against even bars** [house, borrowed from BEYOND's phase/delay practice]: run one modulator on a 3-beat or 6-beat cycle inside 4/4 (or a 4-beat cycle inside Angst's 3/4) so the composite pattern only repeats every 12 beats; the eye stops predicting it.
7. **Space is a note.** The pre-arrival dark gap (1 beat), the "and" rest (1 8th), and the full-bar black before a re-entry are authored events with the same weight as hits. nicelasers: "restraint and darkness play a huge role in making the bright moments hit harder" ([Nice Lasers](https://nicelasers.com/blogs/laser-design-academy/laser-design-academy-how-to-start-learning-laser-show-design)). Ed Warren again: "I found myself winding it right back down at certain moments… just to be able to build it back up again."
8. **Two colors maximum at once** (Warren), single-hue verses → full-spectrum chorus ([Starshine](https://www.starshinelights.com/blogs/news/laser-for-light-show-pro-guide)). Color is a STATEMENT-layer variable except for (a) per-beat split flips licensed in the drop body and (b) the impact white.
9. **Never let the tick lane and the gesture lane move the same dimension at once** (RB2's one-moving-dimension rule generalizes): if aperture is following the wub, the gesture must be position or color, not size.
10. **Timing resolution.** At 40 fps a frame is 25 ms; the shortest perceivable laser event is 2 frames (50 ms) [house]. 90 BPM: beat 667 ms, 8th 333 ms, 16th 167 ms (6.7 frames) — 16th-note ticks are renderable. 150 BPM: beat 400 ms, 8th 200 ms, 16th 100 ms (4 frames) — 16ths are at the edge; author Angst ticks at 8th resolution. Garcia's point about why lasers carry this role: "their ability to move so quickly and change color instantly… 60,000 points per second" ([PLSN](https://plsn.com/articles/features/gareth-emery-brings-laserface-to-san-francisco/)); our galvos re-aim in one frame (RB).

## 3. The drop — dissection

### 3.1 Approach (bars −16 … −1)

- **Subtract, don't add.** "During the build-up, the lights should not give everything away too early. A slow tunnel effect or a few thin beams can create tension. When the drop finally lands, the lasers can open wide" ([Starshine EDM guide](https://www.starshinelights.com/blogs/news/edm-laser-lights-guide)). Prydz HOLO at Steel Yard: during the build "four red lasers floated majestically across space… two spotlights illuminated the DJ booth, then faded to darkness. At the drop the place exploded with strobes, and a brutal red laser show" ([Data Transmission review](https://datatransmission.co/club-review/reviewed-eric-prydz-presents-holo-at-steel-yard/)). Note the recipe: FEW beams, SLOW motion, ONE color, wash fading to black — then everything.
- **Compression geometry** (RB M1): the sheet descends from y 1.0 to 0.25 over the last 8 (or 16) bars; aperture shrinks; the pair converges toward center. The room gets physically smaller as the riser rises.
- **Rate doubling**: strobe/stab rate tracks the snare roll — "Automating the flash rate from slow to fast perfectly matches the musical riser or snare roll before a drop" ([Litelees](https://www.litelees.com/blogs/advanced-strobe-dj-light-techniques/)). Bars −4/−3: quarter-note stabs; bar −2: 8ths; bar −1 beats 1–2: 16ths (as a 6–8 Hz gate burst), beats 3–4: the void. Odesza's version on the lighting side: "flash trays right on the build, right before the chorus, to amplify what's to come" ([PLSN](https://plsn.com/articles/production-spotlight/odesza-the-last-goodbye-tour/)).
- **Color desaturation**: the build ends monochrome (white or the palette's coolest hue) so the drop's color snap reads as the arrival of color.

### 3.2 The void (the last 1/8 to 1 beat)

- Everything out: lasers AND the 25% bed. "A flash of blinding light followed by a moment of complete darkness" is the Warren move; Odesza: "a big crescendo moment where all the lights turn off." The void length is the song's: Overthinker gates its bass for the final bar (bar 67) and the speech stops 0.32 s before DROP 2 (181.01 → 181.34 s) — that 320 ms silence IS the void; author lasers dark from 181.01 (or the last 8th, 180.67) and nothing else. If the music has no gate, use 1 8th (333 ms at 90, 200 ms at 150).
- Strobe "pre-hit" variant (bass shows): a single 2-frame white flash on the last 16th before the void, then black — a "frozen-in-time" freeze-frame ([DJClub](https://www.djclublight.com/edm-stage-lighting-design-how-to-ignite-the-crowd-with-professional-beam-lights/)). Use on drop 2 only (variant cycling), never both drops.

### 3.3 Impact (t = 0 … 1 bar)

Frame-by-frame template at 90 BPM (frame = 25 ms, beat = 27 frames):

| Time | Lasers | Bed (movers/ceiling/triangle) |
|---|---|---|
| t=0 (frame 0–2, 0–75 ms) | WHITE, size 1.0, both heads, CROSSED (x 0.75 mirrored → the X over the floor), steady, no wave | Full-room white bump to 100% (the one sanctioned pile-on), strobes open |
| frame 3 (75 ms) | hold white, size 1.0 | bed snaps back to 25% |
| beat 1 + 1/16 (167 ms) | COLOR SNAP to drop palette (the "white-then-color" law); aperture begins wub-follow | ceiling takes the wub as brightness |
| beat 2 (667 ms) | first geometry gesture: the crossed X un-crosses to the widest parallel fans (x 0.75 → 0.50 over one beat) | movers hold the canopy pose, dim |
| beat 3 (1.33 s) — the SNARE | strobe stab 6–8 Hz for 0.25 s on the held fans (Fairless/ER: "fire beams as fast and as bright as possible") | strobe bump 1 frame |
| beat 4 "and" (2.33 s) | 1-frame black stab, then bar 2 downbeat re-open | — |

Why white first: a saturated color at max power reads dimmer than white on a 2-head rig; white for 2–3 frames then color gives both the maximum-brightness flash and the "color arrives" read [house, consistent with RB's "hit stays white"]. Why crossed: the X over the audience is the only geometry two heads can make that reads as VOLUME rather than two fans; it is the pair's biggest word and must be reserved for impacts (Thunderdome coverage describes beams "dancing over the crowd and crashing into each other" as the signature event gesture, [EDM.com](https://edm.com/events/watch-excision-star-wars-laser-lightsaber-intro-thunderdome-2023/)).

At 150 BPM 3/4 (Angst; beat 400 ms, bar 1.2 s): white frames 0–2, color at +100 ms, un-cross over beat 2, snare/accent stab on beat 3 if the drums put it there (Angst's fold test shows a strong beat-1 accent: per-position onset means [7.13, 2.42, 2.79]) — so in Angst the stab goes on beat 1 of bar 2 and the gesture on beat 3 of bar 1, the reverse of dubstep half-time.

### 3.4 The ride (bars 2–32): keep it from going static

Rule: change SOMETHING every 2 bars, change the STATEMENT every 4–8, change EVERYTHING (including symmetry mode) every 16, and put a void + re-hit at any internal re-entry. [house; the phrase-structure convention every timecode guide shares — "work by sections: Intro/Verse/Pre/Chorus" ([Starshine grandMA3 guide](https://www.starshinelights.com/blogs/news/grandma3-timecode-guide))]

| Bars | Statement | Gesture per bar | Tick lane | Symmetry |
|---|---|---|---|---|
| 1–4 | Carrier A: wide parallel fans, palette color 1 | bar 4: wipe (L/R through each other) | wub → aperture; snare → chop | mirror |
| 5–8 | Carrier A + color split L/R (color 1 / color 2) flipping every 2 beats | bar 8: stairs fill + dark 8th | same | mirror, colors opposed |
| 9–12 | Carrier B: twin cones (tunnels), size pumps on kick | bar 12: flyover | wub → cone size | unison |
| 13–16 | Carrier B, canon: R answers L one 8th late on every snare | bar 16: strobe burst + blackout last 8th | same | call-and-response |
| 17 (re-entry / 1B) | VOID (1 beat) → re-hit SMALLER than bar 1 (size 0.7, colored not white) — the second hit must not out-shout the first | — | — | mirror |
| 17–24 | Carrier C: scissor (counter-rotating fans, ≤0.15) — the between-drops wow | bar 20/24: yflip cuts on vocal chops | kick → brightness gate only (scissor owns size) | opposed |
| 25–32 | Carrier A' (A at half size, gradient flow 0.25) — the callback | bar 28: wipe; bar 32: 4 quarter stabs then black | wub → aperture | mirror |

What makes a drop "devastating vs underwhelming," reduced: (1) the contrast ratio between the last build bar and impact (void + white + crossed + bed bump); (2) the FIRST bar being the largest geometry of the section (not growing into it); (3) the snare getting its own event (not only the kick); (4) the tick lane actually following the bass's LFO so the fans visibly talk; (5) the 16-bar re-entry getting a void of its own; (6) the second drop saving something ("save something for the next drop, and the next" — Warren): the pre-hit flash, the crossed X held for a whole beat, the scissor, or the stripped single-beam variant.

### 3.5 The stripped variant (when the music thins, strip the rig)

Fairless's favorite look of the Red Rocks show: "a large bass rolling drop, and all video and lighting is stripped back to just the X4 Bar 20s slowly tilting in green and a tight beam punching through the smoke… one of the most powerful looks of the show" ([PLSN](https://plsn.com/articles/live-events/alison-wonderland-at-red-rocks/)). Transferable 1:1: for a bass-led drop with no drum kit (Angst drop 1, "bass-led, no drum kit", 39.773–58.972 s), do NOT run the full template — run ONE head, one thin fan at size 0.3, green or single palette color, aperture breathing with the bass, bed at 10% — and save the template for drop 2 (78.171 s).

### 3.6 Exit

- If the music cuts (Overthinker bar 43 "everything drops away"; Angst full stop at 112.968 s for 3 bars): lasers cut ON the downbeat to black, hold black ≥2 beats, then a single liquid line fades in. The show already does this; keep it — "two full seconds of true darkness."
- If the music decays: aperture shrinks over the last 2 bars to a line, color to the breakdown hue, then the 1-beat dark gap into the breakdown statement.
- If the drop hands to a speech/vocal break inside the drop (Overthinker 86.29 s, 200.48 s): lasers freeze (no tick lane, no gestures) for the break's duration, then resume with the re-hit. Silence in the loudest voice is the accent.

## 4. Style references — what is recognizable, what transfers to two heads

| Reference | Who / source | Recognizable signature | Transfer to 2× ZQ |
|---|---|---|---|
| Excision / Seven Lions (laser programmer Garrett Gosting; Nexus PD Chris Pekar) | [Immanent](http://www.immanent.tv/excision-nexus-tour/), Thunderdome coverage | Dozens of projectors; beams "crashing into each other"; lightsaber duels; saturated RGB; every wub answered; strobe-chopped fans on snares; beams "reach out into the crowd" | The X cross slam; snare chop; wub-follow aperture; L/R dueling (solo alternation per bar); beam-count illusion via scissor + stairs |
| Subtronics (Laser Light Company, 16× Kvant Clubmax 6 W) | [LLC](https://www.laserlightcompany.com/subtronics-x-believe-music-hall-a-night-engineered-for-impact/) | "clean beam fans, tight sweeps, and wide-angle fills that played off the music's pacing"; "build tension during slower moments and amplified the big hits when the beat dropped"; operator cueing on the fly through "fast, complex transitions" | Exactly three words: FAN (statement), SWEEP (gesture), FILL (impact width). Keep the vocabulary that small and vary the timing instead |
| Eric Prydz HOLO (LD Ross Chapple, 150 laser diodes) | [Live Design](https://www.livedesignonline.com/news/eric-prydz-holo-stuns-holographic-3d-fx-powered-by-avolites-ai), [Data Transmission](https://datatransmission.co/club-review/reviewed-eric-prydz-presents-holo-at-steel-yard/) | Architectural: grids, planes, "geometric matrix of intense light beams"; monochrome red/white/green; builds with 4 slow beams; drop = strobes + "brutal red" | Monochrome statements; slow sheet geometry in builds; the color of the drop is ONE color; precision alignment of the pair (the two sheets must be exactly level) |
| Anyma / Afterlife (visual co-creative director Alessio De Vecchi) | [Collater.al](https://www.collater.al/en/anyma-afterlife-genesys-sphere-las-vegas-new-year-alessio-de-vecchi-visual-art/) | Lasers extend the screen's geometry: white/red planes and grids held for whole phrases, changing on the 16 | Hold statements for 16 bars in melodic sections; align laser planes with the ceiling-row geometry; change on phrase boundaries only |
| Laserface / LSR:CITY (Anthony Garcia, Nice Lasers; 120 projectors SF) | [PLSN](https://plsn.com/articles/features/gareth-emery-brings-laserface-to-san-francisco/), [Festival Squad](https://festivalsquad.com/2019/10/behind-the-scenes-of-laserface-with-creator-and-mastermind-anthony-garcia-exclusive-interview/) | Waves and cones of beams; per-beat color alternation (1/2, 1, 2, 4 beats); "translating from music to light"; programmed in BEYOND to timecode from the CDJ | The alternation menu (§2.3 #3); hit the breakdown and the drop before anything else; wrap the room (our version: the sheet at full width) |
| Levity LASERSHIP (Corbin Sharpe, EyeKandi; 20 lasers: 8×40 W, 8×20 W, 4×5 W; Slick Lasers bars) | [EDM Identity](https://edmidentity.com/2026/01/22/levity-lasers-corbin-sharpe-interview/) | "very minimal" cues + total musicality; "every little nuance"; high-powers as "a pretty thin little laser wall" above the crowd; 3–4 weeks programming per tour | The tick lane. Also the division of labor: "a bass hit where it's a strobe or a dimmer chase on the movers. And then you have the laser moments" — bed takes some hits so laser hits stay special |
| Rufus Du Sol (LD Matt Smith, Colourblind) | [Live Design](https://www.livedesignonline.com/concerts/rufus-du-sol-s-solace-tour), [Martin](https://www.martin.com/en/news/rufus-du-sol-s-solace-tour-lights-up-stages-worldwide-with-martin-by-harman) | "minimal approach"; one big color-forward structure; "striking strobe looks… elegant textures"; lasers as peak punctuation only | Color-forward statements; long holds; lasers dark for whole sections so their entrance is an event |
| Odesza (creative director Luke Tanaka; laser programmer Jesse Parker; grandMA2 runs lights+video+lasers+SFX from one showfile) | [PLSN](https://plsn.com/articles/production-spotlight/odesza-the-last-goodbye-tour/) | "use them sparingly… we ended up carving out moments for the lasers"; flash trays on the build; "a huge explosion, and everything went black"; drum-line hits get their own SFX | Carve laser moments (the drop, the re-entry, one breakdown arrival) and keep the rest of the song laser-dark or laser-minimal |
| Alison Wonderland (LD David Fairless; lasers ER Productions, 10 BB3 + 18 Kinekt + 8 Lynx) | [PLSN Awake](https://plsn.com/articles/wide-focus/alison-wonderland-awake-tour/), [PLSN Red Rocks](https://plsn.com/articles/live-events/alison-wonderland-at-red-rocks/) | "planning each musical drop and individual moment"; "sequence every four beats on the drop to fire beams as fast and as bright as possible"; the stripped single-beam drop | The 4-beat strobe sequence on drops; the stripped variant (§3.5) |
| Skrillex / Fred again.. / Four Tet MSG (LD Ed Warren) | [EDM.com](https://edm.com/interviews/skrillex-fred-again-four-tet-msg-rave-how-ed-warren-designed-lighting-lasers/) | ONE laser: "a single flat sheet of a single color, a few flourishes"; ≤2 colors; off-beat; "uncluttered, geometric and sparse"; 90 minutes of house lights then cut at the drop | Proof that head count is not the lever. A single sheet + timing beat a 40-head wallpaper |
| Zeds Dead (laser designer Tyler Barbone, Deadrocks 2024) | [Timeless Design](https://www.timelessdesign.live/work/zedsdeaddeadrocksx2024) (credits only — no programming interview found) | Bass-house/dubstep hybrid: color-forward fans, heavy use of slow liquid sky in their melodic halves [uncited characterization] | Treat as Excision-lite: fewer stabs, more sheet |

## 5. Two lasers specifically

- **What the pair can be** — six symmetry modes, each a statement-layer variable; change mode on phrase boundaries (every 4–16 bars) except call-and-response, which IS the per-beat alternation:
  1. MIRROR (default): L = mirror(R). Reads as one object twice the width. Cheapest "big."
  2. UNISON: identical, not mirrored. Reads as two sources — use for parallel fans that sweep the same direction (a pan across the room).
  3. OPPOSED: counter-rotating or diverging. Reads as tension; the scissor X.
  4. CROSSED: each head aims past center (x 0.75 mirrored). Reads as VOLUME — the only depth cue two heads have. Impacts and hero bars only.
  5. CANON: R repeats L one 8th/beat later. Reads as a rhythm the rig is playing. The two-head signature.
  6. SOLO: one head. Reads as an accent or a stereo pan. ≤1 per 2 bars, or a whole stripped section.
- **What reads as big with two heads** [house + sources]: (a) a sheet spanning the full room width at the ceiling ("false ceiling" — Pangolin); (b) the crossed X over the floor; (c) the fan wipe through each other (crossing at center on the half-beat); (d) unison white hit with the bed bumped; (e) above all, CONTRAST — a room that has been laser-dark for 8 bars makes two heads look like ten. Warren did MSG with one. Starshine's two-fixture guidance: "two matching lasers provide better symmetry and can create mirrored fans, crossing beams, and wider coverage" ([Starshine](https://www.starshinelights.com/blogs/news/2026-moving-head-laser-light-guide)).
- **Width vs depth**: width comes from low-angle fans parked at the outer x marks (0.30/0.70 mirrored) at the same height; depth comes from stacking the sheets at two heights (y 0.4 and 0.8) or crossing. Alternate the two per 8 bars in the ride so the room's perceived shape changes.
- **Alignment discipline**: paired sheets must be level to within the fixture's resolution or the pair reads as a mistake. Bench-verify both heads' Y calibration to the same ceiling line before the first show (RB's LASER_Y_MIN item).
- **Call-and-response recipes** for the two songs: Overthinker (90 BPM half-time): kick on 1 → L opens; snare on 3 → R chops; "and of 4" → both black. Angst (150 BPM, 3 beats, strong beat 1): beat 1 → both; beat 2 → L only; beat 3 → R only, rotating which head gets beat 2 every 4 bars.
- **Never** make both heads do different gestures at once (reads as chaos); the one-fast-voice rule applies within the pair as well as across surfaces.

## 6. Laser + dim (25%) bed interplay

- **Haze is the medium; darkness is the amplifier.** "Darker rooms have higher contrast resulting in stronger-looking beams, while bright rooms with LED walls, wash lights, and neon cause beams to get 'eaten'" ([Starshine haze guide](https://www.starshinelights.com/blogs/news/haze-vs-fog-machine-for-laser-shows)); "Maintain low ambient stage lighting and steady haze distribution to maximize visual impact and color saturation" ([LaserOS](https://www.laseros.com/blog/laser-effects/)). Haze, not fog: "beams reading well from frame to frame" ([Starshine fog vs haze](https://www.starshinelights.com/blogs/news/fog-vs-haze-basics); [ILDA](https://www.ilda.com/hazefoglasers.htm)). The 25% cap is therefore the correct default, and the bed should go DARKER, not brighter, whenever the lasers do a hero statement (scissor, cross, sheet lift): bed 10% or off.
- **Five jobs for the bed** (so the room never feels empty):
  1. COLOR BED: ceiling rows and movers hold a hue that is analogous-but-darker than the laser color (never the same hue — the beams vanish into it; never complementary at equal saturation — it fights). Rule: bed hue = laser hue ± 30°, at ≤25% [house].
  2. SILHOUETTE: a back/low mover at 15–25% behind the booth gives the DJ an outline under the laser sheet (the Prydz "two spotlights on the booth, then faded to darkness" move, cut at the void).
  3. RHYTHM ECHO: the bed takes the beat-level dimmer chase when the lasers are holding a statement, and freezes when the lasers gesture (one-fast-voice). Sharpe: "a bass hit where it's a strobe or a dimmer chase on the movers. And then you have the laser moments."
  4. LOW-FREQUENCY VISUALIZER: the 1014-LED triangle and ceiling rows follow the sub/wub envelope as brightness while the lasers follow the rhythm as geometry — two different lanes, never the same lane on both.
  5. THE SANCTIONED PILE-ON: the bed's only 100% moment is the impact frame (≤2 beats, then back to 25%). Everything else in the drop stays at the bed level so the lasers own it.
- **Movers vs lasers by physics** (RB): movers slew at ≤1.4 arc/s — they do slow, majestic, lit travel; laser galvos re-aim in one frame — they do every sub-second gesture. Do not ask the movers to answer notes; ask them to change POSE once per 8 bars and to breathe.
- **Blackout semantics**: lasers-only dark with the bed held = a laser REST (use freely, 1–2 per phrase); everything dark = the VOID (reserve for pre-impact and song-level stops, ≤1 per 16 bars).

## 7. Application — cue-level plan for the two INZO shows

### 7.1 Overthinker (90 BPM, 4/4 half-time; bar = 2.667 s; landmarks from docs/shows/inzo_overthinker_timeline.json)

| Bars / time | Music | Laser plan (statement / gesture / tick) | Events/bar |
|---|---|---|---|
| 0–10 (0–26.7 s) | Watts a cappella, pad+sub at bar 2 | Dark until bar 10; at bar 10 one liquid line writes on (CH16, 2 beats), y 0.62, held low | 0.1 |
| 10–18 | sub-bass groove + speech | Line; tick: sub envelope → wave depth only (no size); one dark beat at bar 14 and 18 | 0.25 |
| 18–25 (build 1) | drums enter | Bars 18–21: fan pair mirror, kick → aperture; bar 21 turnaround: wipe. Bars 22–25: sheet descends y 1.0→0.3; stabs quarter-note bar 23, 8ths bar 24, 16ths (6–8 Hz gate) bar 25 beats 1–2; color desaturates to white by bar 24 | 2→8 |
| 25.5–26 (68.0–69.33 s) | riser crest, low-band starve | VOID: lasers + bed dark from bar 25 beat 3 (68.0 s) | — |
| 26 (69.33 s) DROP 1 | first slam | Impact template §3.3: white crossed 3 frames → palette color at 69.50 s → un-cross over beat 2 → snare stab beat 3 → black 8th on "and of 4" | 10 |
| 26–34 (ride 1) | drop 1 body | Carrier A (wide fans) 4 bars + split-color 4 bars; gestures on bars 29 and 33; tick: wub → aperture, snare → chop | 5–7 |
| 32.36 (86.29 s) | speech break inside drop | Freeze: hold shape, no tick, no gestures, for the break's duration | 0 |
| 34 (90.67 s) DROP 1B | kick-driven, bass-less | Void 1 beat (bar 33 beat 4) → re-hit at size 0.7, colored; Carrier B (twin cones, kick pumps) 4 bars; then CANON 4 bars (R answers L one 8th late) | 4–6 |
| 38–43 | drop 1 back half | Carrier C scissor (bars 38–41, ≤0.15) with kick → gate only; bars 42–43: Carrier A' at half size + gradient flow; bar 42 beat 4 → 4 quarter stabs; bar 43 downbeat: CUT to black | 3–6 |
| 43–52 (breakdown + speech) | everything drops away; a cappella 44.4–51.9 | Black ≥2 beats; bar 44: one line at 0.35; bar 48: gradient line blooms (keep); nothing else | 0.1 |
| 52–60 | bass/groove return | Fan pair at 0.45, tick kick→aperture small; dark beat at bars 55/59 | 1 |
| 60–67 (build 2) | drums re-enter | As build 1 but the OTHER gestures (flyover bar 63, stairs bar 65) and the sheet held at y 0.8 (no descent) — the second build must differ | 2→8 |
| 67 (178.66 s) | bass gated, final bar | Sheet DESCENDS only now (bar 67, 1 bar, 1.0→0.25); strobe 16ths beats 1–2; speech 179.85–181.01 → single line, everything else dark | 6 |
| 181.01–181.34 s | 0.32 s gate | VOID — all dark | — |
| 68 (181.34 s) DROP 2 | biggest slam | Pre-hit variant: white flash 2 frames at 181.17 s, black, then impact at 181.34 crossed, white 3 frames, held crossed for the WHOLE of beat 1 (this is the thing saved for drop 2), color at beat 2, snare stab beat 3, bed 100% for 2 beats | 12 |
| 68–76 | drop 2 body | Carrier order rotated vs drop 1 (cones → fans → scissor), gestures on bars 71/75, tick identical | 5–7 |
| 76 (202.728 s, off-grid) | DROP 2B syncopated re-entry | Void on the preceding 8th; re-hit ON THE SOUND (202.728), not the grid; CANON for 8 bars | 6 |
| 85–92 | outro speech, music falls away | Cut to black at 227.95 s; liquid line at bar 88 low; gradient line at 92 at a whisper | 0.1 |
| 92–100 | lowpassed tail, final swell at 99 | Line only; at the crest (263.99 s) the line widens to full and then fades to black over 2 bars; lasers out | 0.1 |

Laser event count: ~450 across the song vs 17 authored today; ~80% of those are tick-lane parameter moves delegated to the running program following the transcription (kick/snare/wub lanes), ~60 are authored `accent` gestures, ~25 are statement cues.

### 7.2 Angst (150.01 BPM, 3 beats/bar felt as 6/8; bar = 1.2 s; 16-bar phrase = 19.2 s; sections from docs/shows/inzo_angst_timeline.json)

| Time | Music | Laser plan | Events/bar |
|---|---|---|---|
| 1.65–20.6 s (intro, pad, no bass) | | Dark until the line at 1.654 (keep: "the first visible thing"), then NOTHING changes for 16 bars | 0.06 |
| 20.6–39.8 s (build A, bass pulse + Watts) | 16 bars | Tick: bass pulse → aperture of one mirrored fan (small). Gestures only at bars 8 and 16 of the phrase; stabs 8ths in the last 2 bars; sheet descends over the last 4 | 1→6 |
| 39.773 s DROP 1 (bass-led, no kit) | 16 bars | STRIPPED variant (§3.5): one head, thin fan size 0.3, single color, aperture = bass; bed 10%. No white hit, no cross. This drop is deliberately under-played so drop 2 has somewhere to go | 2–3 |
| 58.97–76.97 s (breakdown / build B) | 15 bars | Bars 1–7: dot drift; bars 8–15: both heads, mirror fans, rate doubling (quarters → 8ths), sheet descent, desaturate to white; final 8th dark | 0.5→8 |
| 78.171 s DROP 2 (main, 29 bars) | | FULL impact template (3/4 version): white crossed 3 frames, color +100 ms, un-cross beat 2, stab on beat 1 of bar 2; bed 100% 1 bar. Ride: statement every 8 bars (fans → cones → scissor → fans'), gesture every 2 bars (Angst bars are short — 1 per bar reads as busy), tick: beat 1 both / beat 2 L / beat 3 R rotating every 4 bars | 4–6 |
| 112.968 s full stop (3 bars) | | CUT to black on the downbeat, hold 3 bars (keep) | 0 |
| 116.568 s reprise (15 bars) | | Re-hit at 0.7 size colored (no white), CANON carrier, then the exit: last 2 bars shrink to a line | 4 |
| 135.8–175.4 s act 3 (low-passed monologue) | 33 bars | Dark until 154.924 (keep "THE laser arrival"), one liquid line; tick: NONE; one dark bar per 16 | 0.05 |
| 175.4–191 s outro (filter re-open) | | Gradient line blooms at 175.86 (keep); widens with the filter; fades to black over the last 4 bars | 0.1 |

## 8. Anti-pattern checklist (the "toy" tells)

1. Constant motion with no rest (ILDA: "repetitious"; Warren: "wind it back down").
2. Tick lane at a fixed subdivision while the bass changes LFO rate.
3. Same gesture three turnarounds running.
4. Symmetry mode never changes (always mirror) — or changes every bar (chaos).
5. More than two colors visible at once; rainbow as wallpaper.
6. Color snap on every beat outside the final build bar.
7. Bed brighter than 25% anywhere but the impact.
8. Second drop identical to the first.
9. The impact is the same size as the ride.
10. No void before the impact; no black 8th before the re-entry.
11. Both heads gesturing differently at once.
12. A parked hot beam.

RECOMMENDATIONS:
- Build the TICK LANE as a first-class engine feature: per-song transcribed lanes (kick, snare, wub LFO rate+phase, lead, vocal chop) mapped to laser parameters (aperture, gate, yflip, color-split flip, position nudge) with per-lane hierarchy weights; this is where ~80% of the user's "every note" lives, and it is what Sharpe/LaBay describe. Author the lanes in the timeline JSON next to landmarks.
- Raise authored gesture density to 1 per bar in drops (bar turnarounds) and 1 per 2–4 bars in grooves via `accent` one-shots; add wipe/flyover/stairs/yflip/strobe-burst/solo as accent kinds if not already present.
- Implement the impact template (§3.3) as a parameterized `ceremony.drop` variant set: {white_frames 2–3, crossed: bool, hold_cross_beats 0|1, prehit_flash: bool, bed_bump_beats 1|2, color_at_ms 100|167}; cycle variants per drop within a song; never repeat a variant on consecutive drops.
- Add SYMMETRY MODE (mirror/unison/opposed/crossed/canon/solo) as a laser cue parameter changeable on phrase boundaries, and a canon offset (1/8 or 1 beat).
- Enforce the ride rule in the sim: something changes every 2 bars, statement every ≤8, symmetry/family every ≤16 inside any drop envelope; flag any 8-bar window of a drop with <3 laser gestures.
- Bed rules: cap 25% except impact; bed hue = laser hue ± 30°; bed to ≤10% during laser hero statements; void = all dark, rest = lasers-only dark.
- Bench: both heads' Y calibration to one ceiling line; circle select byte (cones are a third of the ride vocabulary); CH16 write-on; 16th-note tick rendering at 90 BPM (6.7 frames) and 8th at 150 BPM (8 frames).

RISKS:
- Strobe budget and the ≤8 Hz CH1 gate: the drop template spends ~1–1.5 s of gate time per drop plus build stabs; keep within _strobe_grant; note broadcast PSE guidance sits at ≤3 Hz ([Ofcom/Harding](https://en.wikipedia.org/wiki/Harding_test)) — club practice exceeds it, but bursts must stay short (≤0.5 s) and infrequent.
- Tick-lane density at 150 BPM 3/4 can read as shimmer rather than rhythm; author Angst ticks at 8th resolution and let gestures fall every 2 bars.
- Over-correction: "every note" read as "every note loud" reproduces wallpaper at higher speed. The hierarchy (§2.3 #5) and dark ratios (§2.2) are the guard.
- The stripped drop-1 variant for Angst is a taste call the user may read as "underwhelming" again; the payoff is drop 2. If rejected, fall back to the full template at size 0.8 without the cross, and keep the cross for drop 2.
- Several style characterizations (Zeds Dead, Anyma laser language) are from coverage and credits, not programmer interviews — marked as such.

REFERENCES:
- [Corbin Sharpe (Levity/EyeKandi) interview — EDM Identity, 2026](https://edmidentity.com/2026/01/22/levity-lasers-corbin-sharpe-interview/)
- [Anthony Garcia (Laserface) interview — Festival Squad, 2019](https://festivalsquad.com/2019/10/behind-the-scenes-of-laserface-with-creator-and-mastermind-anthony-garcia-exclusive-interview/)
- [Gareth Emery Brings Laserface to San Francisco — PLSN](https://plsn.com/articles/features/gareth-emery-brings-laserface-to-san-francisco/)
- [Laser Specialist Adam LaBay — PLSN](https://plsn.com/articles/plsn-interview/laser-specialist-adam-labay/)
- [Ed Warren on the Skrillex/Fred again../Four Tet MSG rave — EDM.com](https://edm.com/interviews/skrillex-fred-again-four-tet-msg-rave-how-ed-warren-designed-lighting-lasers/)
- [Alison Wonderland Awake Tour — PLSN](https://plsn.com/articles/wide-focus/alison-wonderland-awake-tour/)
- [Alison Wonderland at Red Rocks — PLSN](https://plsn.com/articles/live-events/alison-wonderland-at-red-rocks/)
- [ODESZA: The Last Goodbye Tour — PLSN](https://plsn.com/articles/production-spotlight/odesza-the-last-goodbye-tour/)
- [Subtronics x Believe Music Hall — Laser Light Company](https://www.laserlightcompany.com/subtronics-x-believe-music-hall-a-night-engineered-for-impact/)
- [Excision Nexus Tour credits — Immanent](http://www.immanent.tv/excision-nexus-tour/)
- [Excision Thunderdome lightsaber intro — EDM.com](https://edm.com/events/watch-excision-star-wars-laser-lightsaber-intro-thunderdome-2023/)
- [Eric Prydz HOLO — Live Design](https://www.livedesignonline.com/news/eric-prydz-holo-stuns-holographic-3d-fx-powered-by-avolites-ai)
- [Eric Prydz HOLO at Steel Yard review — Data Transmission](https://datatransmission.co/club-review/reviewed-eric-prydz-presents-holo-at-steel-yard/)
- [Anyma / Alessio De Vecchi — Collater.al](https://www.collater.al/en/anyma-afterlife-genesys-sphere-las-vegas-new-year-alessio-de-vecchi-visual-art/)
- [Rufus Du Sol Solace Tour — Live Design](https://www.livedesignonline.com/concerts/rufus-du-sol-s-solace-tour)
- [Zeds Dead Deadrocks 2024 credits — Timeless Design](https://www.timelessdesign.live/work/zedsdeaddeadrocksx2024)
- [Image Engineering Beam Composer (Excision/David Hauss) — PLSN](https://plsn.com/articles/product-spotlight/image-engineerings-beam-composer/)
- [Types of Laser Shows & Effects — Pangolin](https://pangolin.com/blogs/news/types-of-laser-shows)
- [Using Effects in BEYOND — Pangolin wiki](https://wiki.pangolin.com/beyond:effects)
- [Synchronize Laser Light Shows to Music — Pangolin](https://pangolin.com/blogs/news/synchronize-laser-light-shows-to-music)
- [Laser Effects Explained — LaserOS](https://www.laseros.com/blog/laser-effects/)
- [ILDA Awards judging guidelines](https://www.ilda.com/awards_judging.htm) and [2025 winners](https://www.ilda.com/awards2025.htm)
- [How to Start Learning Laser Show Design — Nice Lasers](https://nicelasers.com/blogs/laser-design-academy/laser-design-academy-how-to-start-learning-laser-show-design)
- [Laser for Light Show: A Pro's Playbook — Starshine](https://www.starshinelights.com/blogs/news/laser-for-light-show-pro-guide)
- [EDM Laser Lights Guide — Starshine](https://www.starshinelights.com/blogs/news/edm-laser-lights-guide)
- [grandMA3 timecode workflow — Starshine](https://www.starshinelights.com/blogs/news/grandma3-timecode-guide)
- [Programming Timecoded Lighting Shows — Limelight](https://www.limelightwired.com/post/programming-timecoded-lighting-shows)
- [Essential Busking Pages — On Stage Lighting](https://www.onstagelighting.co.uk/console-programming/essential-busking-page-lighting-control/)
- [Advanced Strobe Techniques — Litelees](https://www.litelees.com/blogs/advanced-strobe-dj-light-techniques/)
- [EDM Stage Lighting Design — DJClub](https://www.djclublight.com/edm-stage-lighting-design-how-to-ignite-the-crowd-with-professional-beam-lights/)
- [Haze vs Fog for Laser Shows — Starshine](https://www.starshinelights.com/blogs/news/haze-vs-fog-machine-for-laser-shows), [Fog vs Haze Basics — Starshine](https://www.starshinelights.com/blogs/news/fog-vs-haze-basics), [ILDA haze & fog](https://www.ilda.com/hazefoglasers.htm)
- [Moving-head laser placement (two fixtures) — Starshine](https://www.starshinelights.com/blogs/news/2026-moving-head-laser-light-guide)
- [Harding test / Ofcom flashing guidance — Wikipedia](https://en.wikipedia.org/wiki/Harding_test)
- [Steve Lieberman (SJ Lighting) — Vice](https://www.vice.com/en/article/steve-lieberman-ultra-music-festival-lighting-interview/)
- Internal: docs/research/RB-laser.md, RB2-laser.md (fixture truth table, cue registry), TIMECODE.md, docs/shows/inzo_*_timeline.json
