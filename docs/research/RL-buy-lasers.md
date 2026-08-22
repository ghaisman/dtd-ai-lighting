# RL-BUY-LASERS — what to add to the bar above the booth

**Brief.** Add ~4 laser apertures on a bar above the DJ booth. Galvo/projector
style, **not** moving-head. Budget **~$1,000 total, flexible** if something is
clearly better. Judge every candidate against *this* rig, not against a generic
DJ setup.

**All prices USD, checked 2026-08-22.** Where a price is quoted in GBP/EUR the
original is given and the USD figure is marked as an estimate. Cheap-import
specs are treated as claims, not facts; §8.2 gives the arithmetic that catches
the lies.

**This document assumes:** `docs/research/RL-fixture-envelope.md` (what the
2× ZQ03251 can and cannot do), `dmx/laser.py` + `dmx/laser_authored.py` (how a
laser is driven), `docs/research/RL-lasershow.md` (the craft), and
`docs/shows/CHOREO_PROCESS.md`.

---

## 0. THE ANSWER IN ONE SCREEN

The rig's five named gaps, and what money actually closes them:

| Gap (RL-fixture-envelope §5.2) | 4 more DMX pattern lasers? | A per-diode beam bar? | ILDA + DAC? |
|---|---|---|---|
| **No dimmer / no intensity fades** | **No** — every unit's CH1 stays binary | **YES** (analog-modulated diodes, per-aperture level) | **YES** (intensity is a per-point value) |
| **Beam count as a parameter** | **YES, at aperture resolution** — 6 apertures = a 0..6 ladder | **YES** (10 apertures = a 0..10 ladder) | **YES** (you draw N beams) |
| **Per-beam chase inside one fan** | **No** — but a 4-step chase *across the bar* reads as one from the floor | **YES** at aperture resolution, which is what "beam chase" means in the pro rigs RL-lasershow cites | **YES**, genuinely, inside a single fan |
| **Phase-locked motion** | **YES** — CH10's angle band per frame, phase-offset per unit index (P8 exists; it just needs more units to travel across) | Partially (no scanning at all) | **YES** |
| **Custom geometry / vector content** | **No** — you get the OEM wheel | **No** — no scanning at all | **YES** — the only path |

**The structural finding:** within the DMX pattern-laser category, *nothing at
any price fixes the dimmer or the per-beam gap*. Those are architecture limits,
not budget limits. Every 16-channel DMX pattern laser from $60 to $500 is the
same OEM lineage as the ZQ03251 — even Laserworld's own entry line has no
dimmer channel (§2.2). So the honest shape of the answer is:

* **Aperture count is the capability you can buy for $1,000.** Going 2 → 6
  apertures converts three rows of the "IMPOSSIBLE" table into authorable
  primitives, and it costs almost no code.
* **The dimmer and per-beam control are bought with a different architecture**
  (per-diode beam bar, or ILDA), and both cost more than $1,000 to do properly —
  the bar in hardware, the ILDA path in *engineering weeks*.

Recommendation in §9. Short version: **buy aperture count on the personality you
already have mapped, and spend the change on a single ILDA bench unit rather
than on a marginally better DMX pattern laser.**

---

## 1. THE THREE ARCHITECTURES (read before the product lists)

### 1.1 DMX pattern projector (what you own)

A galvo pair, an OEM pattern ROM, and a DMX personality that selects patterns
and moves/scales/rotates them. Colour is a *selection* from discrete bands
because the diodes are **TTL-modulated** — switched, not dimmed. Seven colours
maximum, no fades. That is exactly the ZQ03251 envelope: CH1 binary, CH2
discrete, no intensity anywhere.

TTL vs analog is the whole game, and vendors blur it. Starshine's own explainer
is blunt: *"TTL treats each color more like a switch, while analog modulation
treats each color more like a dimmer… A TTL laser device can only display seven
colors max"* — and, critically, *"DMX channel names do not prove that the
laser-source hardware uses true analog modulation"*
([TTL vs Analog](https://www.starshinelights.com/blogs/news/ttl-vs-analog-laser-modulation),
[Analog vs TTL](https://www.starshinelights.com/blogs/news/analog-vs-ttl-laser-modulation)).
A channel labelled "dimmer" on a TTL unit is pattern-blanking duty, not a level.

### 1.2 Multi-aperture beam bar

N fixed apertures in a row, each with its own R/G/B diodes, **no scanning at
all**. The good ones (Laserworld BeamBar class) analog-modulate every diode and
expose them individually over DMX — which is precisely "per-beam chase, beam
count, true intensity fade" in hardware. They make **no patterns**: no fan, no
line, no dots, no rotation, no size. Half the ZQ vocabulary evaporates.

This is not what the brief asked for (neither a projector nor galvo), but it is
the only thing in this price region that *actually* delivers the rig's
number-one missing feature, so it is priced in §5 as the honest comparator.

### 1.3 ILDA projector + DAC — a new renderer, not a DMX patch

An ILDA input is an analog X/Y/R/G/B/intensity port. You do not "patch" it; you
**stream points at it** — typically 20-30 kpps — from a DAC. Two credible DACs:

* **Helios Laser DAC — $114** (bitlasers.com, ships US/Norway; open-source
  hardware *and* software; C++/Python/C# SDK, plus an independent pure-Python
  driver `heliospy`)
  ([Bitlasers](https://bitlasers.com/helios-laser-dac/) ·
  [Grix/helios_dac](https://github.com/Grix/helios_dac) ·
  [phar/heliospy](https://github.com/phar/heliospy)).
* **X-Laser Ether Dream 4 — $229** (no case). 16-bit X/Y, 10-bit
  colour+intensity, Ethernet streaming + USB-C, drivers for Win/macOS/Linux,
  TouchDesigner support, made in USA, 2-year warranty
  ([X-Laser](https://www.xlaser.com/products/ether-dream-4)).

**One DAC per projector.** Daisy-chaining ILDA shows the *same* content on every
projector, which is useless for a chase. "4 apertures over ILDA" is 4 projectors
+ 4 DACs.

What ILDA buys: intensity per point (a real dimmer, real fades, real
crossfades), beam count as a literal parameter, per-beam colour inside one fan,
arbitrary geometry, and a temporal resolution that makes the whole 25 ms / 40 fps
authoring floor in RL-fixture-envelope §3.5 obsolete. What it costs: a new
renderer, a new safety layer (the DMX byte clamps do not transfer — §7.3), and
weeks, not days.

---

## 2. TIER 1 — ~$250 to ~$800. Aperture count, minimal integration.

### 2.1 Tier 1a — four more of exactly what you own (**cheapest, zero fixture code**)

**Product:** the same WZYBUTA / UKING ZQ03251-class 16-channel RGB pattern laser
(Amazon [B0CP9JFYW6](https://www.amazon.com/WZYBUTA-Animation-Intuitive-Activated-Birthday/dp/B0CP9JFYW6),
2-pack [B0DK6XGX57](https://www.amazon.com/Animation-Machine-Intuitive-Activated-Birthday/dp/B0DK6XGX57);
the same OEM sells on eBay as UKING / ZQ03070-family units).

| Spec | Value |
|---|---|
| Price | **~$60-$120 each** street. A comparable 500 mW DMX RGB scanner listed at **$61.99** on the UKING eBay store; a "3D Animation Laser DMX" at **$115.99** ([PicClick](https://picclick.com/3D-Animation-Laser-Light-DMX-Colorful-Stage-Lighting-235952245986.html)). **These are not stable prices — check on the day.** |
| Apertures | 1 each → **4 units = 4 apertures**, 6 total on the rig |
| Colours | RGB(W), but **discrete bands only** — 7 fixed colours + segment banks. Not a mixable RGB. |
| Power/aperture | Claimed ~500 mW-1 W. **Unverifiable** (§8.2). Your existing pair is the benchmark: whatever it is, you already know how it reads in the room. |
| DMX | **16 channels** — the identical personality you already have mapped byte-for-byte |
| Real dimmer? | **NO.** CH1 is 0-9 off / 10-255 on. |
| ILDA | No |
| Scanner | Galvo; speed unpublished. Your bench measured a usable 1/16 chop and a 0.6-span/beat X travel on this model (`config.LASER_PATTERN_TAGS`), so it is a real galvo, not a stepper. |
| Mount / power | ~20 W each, standard yoke bracket |

**Why this is the strongest cheap option for *this* codebase:**
`LASER_PATTERN_TAGS` (the bench-mapped CH5 wheel, ~60 named selects),
`LASER_EXTENT_RULE` (measured 2026-08-21: half-span 1.986 at vertical),
`LASER_BENCH_VERIFIED` and `dmx/laser_bench.json` are all **single-model,
module-global tables**. Buying the same model means every one of them transfers
verbatim and `ZQ03251Laser` works unchanged. Buying any other model means all of
that becomes per-model first (§7.2). That asymmetry is worth more than a
spec-sheet upgrade.

**Risk:** clone drift. The OEM ships different firmware / pattern ROMs under the
same listing over time. Mitigate by buying all four **from one seller in one
order** and re-running the wizard's `carrier` session on one unit before
trusting the wheel.

### 2.2 Tier 1b — four brand-name units (**honest specs, thinner personality**)

**Laserworld EL-400RGB S — $189 each** (Thomann US; B-stock $175)
([Thomann](https://www.thomannmusic.com/laserworld_el_400rgb_s.htm) ·
[Laserworld](https://www.laserworld.com/en/laserworld-el/laserworld-el-400rgb-s))

| Spec | Value |
|---|---|
| 4-unit total | **$756** |
| Apertures | 1 each |
| Colours | **Full RGB diodes but TTL-selected** — R 120 mW @650 nm, G 100 mW @532 nm (DPSS), B 180 mW @445 nm |
| Total power | **400 mW** — published, conservative, consistent with its 30 W draw (§8.2) |
| DMX | **9 channels** |
| Real dimmer? | **NO.** The Ecoline chart is CH1 mode select (off / sound / auto / DMX), CH2 pattern, CH3 strobe, CH4 dash, CH5 X, CH6 Y, then rotation/zoom — no intensity channel anywhere ([manual p.8](https://www.manualslib.com/manual/2286075/Laserworld-Ecoline-El-400rgb.html?page=8)) |
| ILDA | **NO** on the "S" revision (the older MK2 had it; the S dropped it) |
| Scanner | Real galvo, **15 kpps @ 8°** |
| Safety | **Key switch + interlock connector** standard; Class 3B |
| Mount / power | 30 W, 3.0 kg, 255×245×100 mm, standard bracket |

**The catch that matters here:** 9 channels is a **thinner** personality than the
16 you already drive. You would pay 3× the price for *fewer* authorable
dimensions per unit and lose the 768-value CH5 wheel you spent a bench session
mapping. On paper it is the better product; for this show it is a downgrade in
vocabulary and an upgrade only in build quality and safety hardware.

**Avoid the cheaper sibling:** Laserworld **EL-230RGB MKII — $133** is a
**stepper-motor** scanner at **2-5 kpps**
([Thomann](https://www.thomannmusic.com/laserworld_el_230rgb_mkii.htm)). That is
not a galvo and cannot render this show's gestures.

### 2.3 Tier 1c — four cheap units that *might* have a real dimmer

**SHEHDS APP Control 1W RGB "Double Pattern" scanner — $139.20 each**
(reg. $160)
([SHEHDS](https://shehds.com/products/shehds-1w-rgb-scan-laser-double-pattern-superimposed-for-performance-stage-dj-nightclub-wedding))

| Spec | Value |
|---|---|
| 4-unit total | **$556.80** |
| Apertures | 1 each; **two superimposed pattern layers** per unit (unusual, genuinely useful) |
| Colours | R 638 nm / G 520 nm / B 450 nm, **all direct diode** |
| Modulation | **"0~5 V analog, up to 25 kHz / TTL"** — *if true, this is the dimmer the rig has never had* |
| DMX | **34 CH or 5 CH** |
| Real dimmer? | **UNVERIFIED.** The 34-channel chart is not published. Analog hardware does not guarantee a DMX intensity channel — Starshine's own guidance says exactly that. **Must be bench-confirmed before it counts.** |
| ILDA | **Claimed in the marketing copy, absent from the spec table** (which lists only DMX in/out). Treat as unverified. |
| Scanner | **20 kpps**, 30° max scan angle |
| Power claim | **Fails arithmetic — §8.2.** Labelled 1 W but classified **3B**, and 3B caps at 500 mW. Both cannot be true; the class label is the regulated number, so read it as **≤500 mW** — which is the right power above a booth anyway. |
| Safety | Interlock via GX-2 signal line, over-current/voltage protection. **No key switch mentioned** — verify (§8.3). |
| Mount / power | **10 W** each, 1.9 kg, 340×168×103 mm — the lightest option, which matters on a bar |

**Verdict:** the most interesting cheap unit in the search, entirely because of
the analog-modulation claim and the twin pattern layers, and entirely
unverifiable from the listing. Buy **one**, bench it, then buy three (§9.2).

---

## 3. TIER 2 — ~$1,000 to ~$1,800. The ILDA renderer, or four serious projectors.

### 3.1 Tier 2a — four ILDA-capable projectors + four DACs (**the full unlock**)

**SHEHDS APP Control 3W RGB Laser Scanner — $311.46 each** (reg. $358)
([SHEHDS](https://shehds.com/products/3000mw-rgb-laser))

| Spec | Value |
|---|---|
| Apertures | 1 each |
| Colours | R 0.8 W / G 0.8 W / B 1.5 W claimed (§8.2 — read as substantially less) |
| DMX | **16 / 20 channels; the vendor states an intensity/dimmer channel is included** |
| **ILDA** | **In *and* Out — confirmed in the spec table**; stated compatible with Beyond / QuickShow FB3/FB4 |
| Scanner | **20 kpps** |
| Safety | **Key switch**, over-current/voltage protection, emission indicator. **Class IV.** |
| Mount / power | 42 W, 3.55 kg, 236×200×180 mm |

**4 units + 4 Helios DACs = $1,245.84 + $456 = $1,701.84.** The cheapest
configuration in this research that delivers **every** item on the impossible
list, on four apertures, over a bar.

**But:** Class IV, ~2-3 m above the DJ's head, four of them. §8.1 argues that is
the wrong power class for this mounting position, and that is the main reason
this tier is not the recommendation.

Better-provenance alternatives at similar money:

* **Laserworld CS-1000RGB MK4 — £379 (~$480-500 est.)**
  ([Knight Sound & Light](https://www.knightsoundandlight.com/products/laserworld-cs-1000rgb-mk4)).
  **800 mW guaranteed** (R 200 / G 70-700 / B 530 mW), **28 kpps @ 8°**,
  **analogue modulated**, ILDA, DMX, key switch + interlock, Class 4, 60 W,
  3.15 kg. Two of these + 2 Helios ≈ $1,190 — a two-aperture ILDA pair rather
  than four, with honest numbers throughout.
* **Unity Lasers RAW 1.7 — $1,194 / RAW 3 — $1,432**
  ([Nice Lasers](https://nicelasers.com/products/unity-raw-1-7)). Built-in DMX
  **and** ILDA; ships with **E-stop, interlocks and safety keys**. One unit eats
  the whole budget; listed because it is the cleanest "one good ILDA hero" if
  the plan changes to depth over width.

### 3.2 Tier 2b — one integrated 4-aperture galvo bar

**NewFeel F4 4-eye array laser — $1,070** (RGB 2 W × 4 lens)
([nfllaser](https://nfllaser.com/products/newfeel-f4-laser) ·
[newfeellight](https://newfeellight.com/products/f4-laser-bar))

| Spec | Value |
|---|---|
| Apertures | **4, each with its own XY galvo set** — literally the brief |
| Colours | RGB. Per aperture: R 500 mW / G 500 mW / B 1000 mW (2 W version) |
| DMX / ILDA | DMX512, **ILDA**, self-run, sound, master/slave. Channel count **not published**. |
| Real dimmer? | **Unknown.** TTL/analog modulation both stated. |
| Scanner | **30 kpps @ 6° per aperture** |
| Mount / power | **400 W max**, metal bracket, flight-case shipping. The 6-eye sibling (**F6, $1,340**) is 22 kg and 115 cm long. |

**Honest read:** this is the product the brief describes and the wrong product
for this room. 400 W and ~15-22 kg over a DJ booth, 8 W of total optical output
at close range to the operator, and an unpublished DMX chart you would have to
reverse-engineer on the bench before authoring a single cue. Four separate small
units cost less, weigh less, draw less, and let you *place* the apertures.

---

## 4. TIER 3 — $2,500+ (or ~$1,800 for the one that changes the answer)

### 4.1 The one that genuinely changes the answer: a per-diode beam bar

**Laserworld BeamBar 10RGB — €1,419 incl. VAT**
([prolighting.de](https://www.prolighting.de/en/lighting-effects/showlaser/laser/laserworld-beambar-10-rgb.html))
**/ £1,375** ([DJ Superstore](https://www.djsuperstore.com/laserworld-beambar-10rgb-2500mw-laser))
→ **~$1,700-1,900 landed in the US, estimated**
([Laserworld](https://www.laserworld.com/en/laserworld-beambar/laserworld-beambar-10rgb))

| Spec | Value |
|---|---|
| Apertures | **10**, in a 1 m bar, 4-point alignment per beam |
| Colours | **True RGB with analog modulation** — R 120 / G 50 / B 80 mW **per aperture**, 2,500 mW guaranteed total |
| DMX | **Every diode individually controllable over standard DMX** |
| **Real dimmer?** | **YES — per aperture, per colour, analog.** The single feature the rig has never had. |
| Scanning | **None.** No patterns, no fan, no rotation, no size. Fixed beams. |
| ILDA | No |
| Mount / power | **72 W**, 10.8 kg, 1000×160×105 mm, Class 3B |

**What it unlocks that nothing else here does:** true intensity fades and
crossfades; a genuine 0..10 beam-count ladder; per-beam chases, runs and colour
splits at the resolution the pro references in RL-lasershow §1 (#10 "beam chase",
#13 "colour split across the array") actually mean — and it does all of it
*through the existing DMX renderer* with a trivial fixture class: 30 bytes of
R/G/B per frame, no extent rule, no galvo speed cap, no scan-fail hazard class
at all.

**What it does not solve:** it makes no shapes. Every statement, gesture and
pattern chop in the current vocabulary is unavailable on it. It is a *second
voice*, not a replacement — the ZQs keep the geometry, the bar takes the
intensity and the counting.

### 4.2 The pro path, for completeness

**X-Laser Skywriter HPX M-2**, 2 W RGB, "less than $2,500" from authorised
dealers, plus the **X-Laser EZ Variance Kit at $79**, which produces an FDA
variance in 6-8 weeks instead of the up-to-two-years a self-filed application can
take ([X-Laser variances](https://www.xlaser.com/pages/variances) ·
[Planet DJ](https://www.planetdj.com/x-laser-ezvariance)). The variance kit works
**only** with genuine X-Laser projectors. If this room is ever a public,
commercial space, that $79 + one X-Laser unit is the cheapest legal on-ramp that
exists (§8.4).

**Wicked Lasers LaserCube 1.2 W WiFi — $1,445**
([NLFX](https://www.nlfxpro.com/lasercube-wifi/)): network protocol, LaserOS,
documented third-party API (TouchDesigner, MadMapper). Mentioned only because its
network API is the least-friction ILDA-class integration for a Python engine —
but $1,445 for one aperture is not this brief.

---

## 5. THE HONEST COMPARISON

| Candidate | $ (4 apertures) | Real dimmer | Per-beam in a fan | Beam count | Phase-lock | Custom geometry | Keeps current vocabulary |
|---|---|---|---|---|---|---|---|
| 4× ZQ03251 clone (1a) | ~$240-480 | ✖ | ✖ (4-across chase only) | **✔ 0..6** | **✔** | ✖ | **✔ verbatim** |
| 4× Laserworld EL-400RGB S (1b) | $756 | ✖ | ✖ | ✔ 0..6 | ✔ | ✖ | ✖ (9-ch, thinner) |
| 4× SHEHDS 1W (1c) | $557 | **?** unverified | ✖ | ✔ 0..6 | ✔ | ✖ | ✖ (new bench + class) |
| 4× SHEHDS 3W + 4× Helios (2a) | $1,702 | **✔** (ILDA) | **✔** | **✔ any N** | **✔** | **✔** | ✖ (new renderer) |
| NewFeel F4 4-eye bar (2b) | $1,070 | ? | ✖ | ✔ 0..4 | ? | ✖ | ✖ (unpublished chart) |
| Laserworld BeamBar 10RGB (3) | ~$1,800 est. | **✔ per aperture** | **✔ at aperture res.** | **✔ 0..10** | ✔ | ✖ | ✖ (no shapes at all) |

Reading the table: **the two right-hand columns are the trade.** Everything that
buys the dimmer costs either the pattern vocabulary (beam bar) or the renderer
(ILDA). Everything that keeps the vocabulary intact buys only aperture count —
which is not nothing: it is three of the five gaps, at aperture resolution, for
the price of the cheapest option on the list.

### 5.1 Four separate projectors vs one bar device

Four separate units win for this room on every axis except tidiness:

* **Placement.** Four yokes on a bar can be aimed independently; a one-piece bar
  has one orientation. Converge/diverge, opposed angles and the crossed-X impact
  gesture (RL-lasershow §3.3) all want independent aim.
* **Weight and power.** 4 × 10-30 W and 4 × 2-3 kg beats 400 W and 15-22 kg over
  a booth.
* **Failure mode.** One dead unit is 25% of the bar; one dead bar is all of it.
* **Staged purchase.** You can buy one, bench it, then buy three (§9.2). You
  cannot buy a quarter of a bar.
* **Address space.** Four 16-channel units is 64 slots; universe 0 has a
  **contiguous free run at 1-299** (movers 300-395, mids 400-443, lasers
  450-485; 340 slots free in total). No re-patching required.

The bar wins only if the product is a *per-diode analog bar* (§4.1) — and then it
wins on the one feature four projectors can never provide.

### 5.2 Why the ILDA path is a renderer, not a patch

Concretely, and this is the part usually understated:

* A DMX frame is **16 bytes at 40 fps**. An ILDA frame is **~200-600 points at
  20-30 kpps** — you compute and ship 20,000-30,000 XYRGBI samples per second per
  projector, forever, on a real-time thread.
* Nothing in `dmx/laser.py` transfers. `_y_band()` clamps a *byte*; ILDA needs a
  **geometric** clamp — clip or blank every point whose Y is below the marked
  plane, in point space, before the DAC.
* The "hot beam" ban becomes a **dwell limiter**. In DMX you cannot easily park a
  zero-scan dot, so `LASER_EXTENT_MIN_SIZE = 0.08` suffices. In ILDA a stationary
  point is one line of code, and it is the single most dangerous thing the
  renderer can emit. A max-dwell / min-angular-velocity rule is mandatory and has
  no analogue in the current codebase.
* The upside is proportional: the entire authoring-floor table in
  RL-fixture-envelope §3.5 (25 ms frames, 50 ms minimum event, no 1/64) is a DMX
  artefact. A 30 kpps scanner redraws a 300-point figure 100× per second.

---

## 6. THINGS THE SEARCH TURNED UP THAT ARE NOT WORTH BUYING

| Product | $ | Why not |
|---|---|---|
| **Starshine Z5 "3 W" RGB** ([link](https://www.starshinelights.com/products/z5-rgb-laser-lights)) | $250 | Claims **3 W optical from a 9.7 W max draw** — 31% wall-plug efficiency across R+G+B including drivers and fans. Not achievable. §8.2. |
| **YUER "6 W" analog/ILDA 30 kpps** ([link](https://yuerlights.com/products/yuer-new-full-color-6w-rgb-animation-laser-stage-light-laser-analog-modulation-30kpps-scanner-ilda-control-for-dj-disco-bar)) | $250 | 6 W from 68 W = 8.8%, ~3× the honest band. A genuine 6 W analog RGB from a named maker is four figures. |
| **YUER 8-eye "8×500 mW" RGB bar** ([link](https://yuerlights.com/products/8-eyes-full-color-rgb-laser-bar-light-dmx512-stage-strobe-effect-projector-dj-disco-party-dance-floor-bar-club-music-restaurant)) | $150 | 4 W of laser for $150. Compare the BeamBar's 2.5 W for ~$1,800 from a maker who publishes per-diode wavelengths and a divergence figure. |
| **Starshine B4 6-eye bar** ([link](https://www.starshinelights.com/products/b4-rgb-laser-bar)) | $600 RGB | Not galvo — a **stepper-motor Y-swing** on fixed beams, 150 W. Closer to a moving bar than a projector; excluded by the brief and gives you nothing the 12 movers don't. |
| **Chauvet DJ Scorpion Bar RG** ([link](https://www.chauvetdj.com/products/scorpion-bar-rg/)) | ~$360 street | **Red/green only — no blue, so no full RGB and no white.** 2× 30 mW R + 2× 20 mW G = 100 mW total across 4 apertures. 2 or 10 DMX channels. **Discontinued since 2017.** Too dim beside the existing pair, and a palette that fights the show's. |
| **Laserworld EL-230RGB MKII** | $133 | 2-5 kpps **stepper**, not a galvo. |

---

## 7. INTEGRATION COST, AGAINST THIS CODEBASE

Groundwork all three picks need:

* **Patch.** `config.py` l.591-595 `DMX_LASERS`. Add four rows, e.g.
  `("bar1", 0, 200, False), ("bar2", 0, 216, False), ("bar3", 0, 232, True), ("bar4", 0, 248, True)`.
  `dmx/laser.py:load_lasers()` (l.1118) already loops the table for arbitrary N,
  and `dmx/show.py:140`, `eval_show.py:1905`, `laser_test.py:133` all call it —
  **no code change to load them.**
* **Wire budget.** Universe 0 free runs are `1-299`, `396-399`, `444-449`,
  `466-469`, `486-512` (340 slots). Four 16-channel units fit in 200-263 with
  room to spare. The Art-Net packet is already a full 512-byte frame every frame
  (`dmx/artnet.py`), so **added fixtures cost zero bandwidth**. DMX512 allows 32
  unit loads; you would be at 18 devices. A new physical run to the bar is the
  only hardware cost, plus a terminator check on the extended chain.
* **Power / switching.** Put the new units on the **same switched outlet** as the
  existing pair. RL-fixture-envelope §0 flags DMX-loss free-run behaviour as
  never tested on these clones; that mitigation must extend to every new unit,
  and `loss` must be run on each (§8.3).

### 7.1 Pick A — 4× the same ZQ03251 (**~1-2 days + one bench evening**)

| File | Change | Size |
|---|---|---|
| `config.py` | 4 rows in `DMX_LASERS` | 4 lines |
| `dmx/laser.py` `_y_band()` / `_xflip_band()` | **The real change.** Both read *module-global* `LASER_Y_MIN` / `LASER_Y_MAX` (currently the bench-measured `[8, 32]` — a 24-byte band). Units hung on a bar at a different height and tilt need their own band. Make the band a per-fixture field on `ZQ03251Laser`, defaulted from config and overridable from the patch row. `extent_apply()` already takes `band` as an argument, so everything downstream follows for free. | ~25 lines |
| `laser_bench_wizard.py` | `ycal` writes one global band (l.862 `wiz.session["ycal"] = {...}`). Needs a per-unit target so each new fixture gets its own floor. | ~40 lines |
| `dmx/laser.py` `_lr(ctx)` (l.1171) | Returns `(ls[0], ls[1])` — hardcoded pair. Add `_units(ctx)` returning the indexed list plus named groups (`pair`, `bar`, `all`). The `room_x()` / `room_angle()` mirror-space helpers already take a fixture, so they generalise unchanged. | ~30 lines |
| `dmx/laser_authored.py` | **The biggest edit.** `LaserSchedule._unit()` (l.752) resolves only `both\|L\|R\|alt`; `self.exc` is a two-key dict `{"L", "R"}`; `sym_pair_x/angle/ccw` (l.1136-1156) are pair-only. Extend the `unit` grammar to `bar1..bar4` + groups, add N-unit symmetry modes (`chase`, `wave`, `count`), and thread it through `adapt_producer` / `compile_schedule` / `validate_schedule` / `preview_state`. Schema version bump. | ~250-400 lines |
| Gate / critic | `logs/gate/wire_metrics.json` and the wire harness read two laser slot ranges; extend to six. | ~30 lines |
| Tests | `tests/test_show_sim.py:876,1552` build from `load_lasers()`, so they pick up the new patch automatically; add per-unit regressions for the new grammar. | ~100 lines |

**Zero new safety code.** Every clamp in `ZQ03251Laser` is already per-instance:
its own `ch[]`, `_size_req`, `_wire_sw`, `_rise_hist` edge ledger, `_gp_left`
gate-pulse ledger and its own `blit()`. Six units = six independent envelopes,
and `_EDGE_MAX_HZ_HARD`, `_speed_cap()` and `extent_apply()` bind on each
identically. The only global that must become per-fixture is the Y band.

**Bench:** run `laser_bench_wizard.py` `ycal` + `loss` per new unit, and
`carrier` on one to confirm the pattern ROM matches the mapped wheel. One
evening.

**What the shows gain, concretely:**

* **P14 beam count** — the row RL-fixture-envelope §5.2 marks *"IMPOSSIBLE as a
  parameter"* becomes a 0..6 ladder. It is also the closest thing to a dimmer the
  DMX rig will ever have: six discrete brightness steps for the laser surface,
  which answers the "no true intensity fades" complaint at the level the room can
  actually see.
* **Beam chase** — RL-lasershow §1 #10 says *"Not available per-beam on ZQ —
  approximate with 8-step X ladder ≤1 bar"*. With four apertures across the booth
  a real 4-step chase at 1/8 or 1/16 replaces the M9 approximation, and M9 goes
  back to being an effect rather than a workaround.
* **Travelling angle wave** — P8 (the only phase-lockable rotation) applied per
  unit with an index-proportional phase offset. Six units sweeping 60 ms apart is
  a single moving object, locked to the grid. Two units is not a wave; six is.
* **Call-and-response, canon, solo** — RL-lasershow §1 #19/#20, currently listed
  as needing per-unit timing offsets a two-fixture rig can only fake. With six
  units, `unit: "bar2"` firing an 8th behind `unit: "bar1"` is the two-head
  signature move done properly.
* **Density budget** — RL-lasershow §2.2 asks for 8-12 discrete laser events in
  drop bar 1. Six independently gated apertures make that reachable *without*
  spending strobe budget or approaching the 10 Hz CH1 edge ceiling, because the
  events spread across fixtures instead of stacking on one CH1.

### 7.2 Pick B — 4× a different DMX model (**~4-6 days + two bench evenings**)

Everything in Pick A, plus:

| File | Change |
|---|---|
| `dmx/laser_<model>.py` | New fixture class. **Do not copy `ZQ03251Laser`** — ~700 of its 1,100 lines are the extent rule, the edge ledger, the gate-pulse window and the speed cap, all model-independent. Factor them into `dmx/laser_safety.py` first and have both classes call in. That refactor *is* the honest cost, and it is worth doing anyway. |
| `dmx/laser.py` `bench_table()` (l.308) | Reads exactly one `dmx/laser_bench.json` for exactly one wheel. Needs a `model` key and a per-model table, with the fallback-to-four-verified-selects behaviour preserved per model. |
| `config.py` | `LASER_PATTERN_TAGS`, `LASER_EXTENT_RULE`, `LASER_BENCH_VERIFIED`, `LASER_Y_*`, `LASER_X_TRAVEL_MAX_SPAN_PER_BEAT` are all single-model globals. All become per-model dicts. |
| `laser_bench_wizard.py` | A second full 10-session run (`ycal` `loss` `circle` `segtest` `drawtest` `extent` `yfliptest` `whiptest` `carrier` `tags`) against the new wheel, writing into the per-model slot. |
| **If the analog dimmer verifies** | A genuinely new primitive and a **show-wide semantic change.** `dmx/show.py` l.702 `las.set_gate(armed, blackout, master * dim_lasers)` currently compares against `_MASTER_MIN = 0.05` — a threshold, not a fader (RL-fixture-envelope §2.3). With real per-unit intensity that becomes a multiply, `DIM_SURFACES` gains meaning for lasers, every authored `lasers.dim` cue in `docs/shows/*.timecode.json` starts meaning what it says, and **Mechanism B** (floor/headroom, §7.5) becomes available on the laser surface for the first time. Budget a day for that alone plus regression work — a lot of existing authoring silently assumes the threshold. |

### 7.3 Pick C — ILDA + Helios, one unit (**2-4 weeks to show quality**)

A new subsystem. `dmx/` is the wrong home: this is a point renderer, not a byte
blitter.

| Component | Work |
|---|---|
| `laser_ilda/transport.py` | Helios via ctypes over the vendor DLL, or vendor the pure-Python `heliospy`. Own thread, own frame pump, own reconnect/watchdog (mirror `dmx/show.py`'s existing thread supervisor). ~2 days. |
| `laser_ilda/safety.py` | **The part that does not transfer.** Geometric Y-plane clip in point space; a **dwell / minimum-angular-velocity limiter** (the hot-beam ban has no ILDA analogue and a parked point is one line of code away); a per-frame max-brightness ceiling; blanking discipline on every jump. Must be structural at the transport, exactly the way `blit()` is the final gate today. ~3 days, and the highest-risk part. |
| `laser_ilda/geometry.py` | Fans, lines, cones, dot fields as point generators with beam count, per-beam colour and per-beam intensity as first-class parameters. Where the show actually gets richer. ~3-5 days. |
| `laser_ilda/cue.py` | An `IldaCue` reading the same immutable `ShowFrame` the DMX cues read. The Director contract, casting, `laser_armed`, blackout, `drop_arc` and the moment vocabulary are **all reusable unchanged**. ~2 days. |
| `dmx/laser_authored.py` | The authored-schedule vocabulary extends with a `kind: "geometry"` step. The `t_s` / `unit` / `params` shape and the `LASER_SCHEDULE_LEAD_S = 0.075` lead still apply. ~2 days. |
| Bench | An entirely new verification pattern. The wizard's DMX-byte sessions are meaningless here; you need a point-space `ycal` (project a horizontal line, walk it down, mark the floor in *point* coordinates), a dwell test and a scan-fail test. ~2 evenings. |

**Do this as a bench spike on one unit before committing the bar to it.** $311
(SHEHDS 3W, confirmed ILDA in/out) + $114 (Helios) = **$425** buys the whole
question an answer, on the bench, without touching the show.

---

## 8. SAFETY AND LEGAL

### 8.1 mW ratings vs what is sane above a booth

The bar sits **above the DJ**, and the DJ is the person standing closest to it,
under it, for hours. "Beams stay above head height" protects the dancefloor; it
does **not** protect the operator directly beneath the fixture.

ILDA's published exposure limits — the numbers the industry actually argues about
([ILDA, safe audience scanning](https://www.ilda.com/audiencescanningsafety.htm)):

| Condition | Limit |
|---|---|
| Static beam / hot spot | **2.5 mW/cm²** |
| Continuously scanned, no hazardous concentration | **10 mW/cm²** |
| ILDA "Level 2 / 10×" proposal, high-risk venues only | 100 mW/cm² |

A 500 mW beam through a 3 mm aperture is roughly 7 W/cm² at the aperture — three
orders of magnitude over the static limit. Scanning is what makes it safe; a scan
failure is what makes it not. That is the entire argument.

**Practical ceiling for a bar over a booth: Class 3B, i.e. ≤500 mW per unit.**
That is enough with haze in a club-sized room (your existing pair proves it), and
it is the class where a scan-fail is a bright painful dot rather than a burn.
**Four Class IV 3 W units two metres over the operator's head is the wrong
purchase for this mounting position**, whatever the show would look like.

Note also that a *low* power beam aimed correctly reads just as bright as a high
power one aimed overhead — ILDA makes exactly this point. Brightness in the room
is a haze-and-contrast problem far more than a wattage problem, and this rig's
own diagnosis (RL-lasershow §0) was a **density** problem, not a brightness one.

### 8.2 The arithmetic that catches an overstated rating

Reputable direct-diode RGB show projectors convert roughly **2-5% of their input
wattage into optical output**. Check every listing against its own numbers:

| Product | Claimed optical | Stated draw | Ratio | Verdict |
|---|---|---|---|---|
| Laserworld EL-400RGB S | 400 mW | 30 W | **1.3%** | honest / conservative |
| Laserworld CS-1000RGB MK4 | 800 mW guaranteed | 60 W | **1.3%** | honest |
| NewFeel F4 (2 W × 4) | 8 W | 400 W | **2.0%** | plausible |
| Laserworld BeamBar 10RGB | 2,500 mW | 72 W | **3.5%** | plausible (all direct diode, no DPSS) |
| SHEHDS 3W | 3.1 W | 42 W | **7.4%** | ~2× the band — overstated |
| YUER "6W" | 6 W | 68 W | **8.8%** | ~3× the band — overstated |
| SHEHDS 1W | 1 W | 10 W | **10%** | overstated — **and labelled Class 3B, which caps at 500 mW.** Label and class contradict each other. |
| Starshine Z5 "3W" | 3 W | **9.7 W** | **31%** | **impossible** |

Two rules follow:

1. **Believe the class label over the marketing wattage.** The class is the
   regulated number (Class 3B = ≤500 mW; Class 4 = >500 mW). A "1 W" unit with a
   3B label is telling you, in the only legally meaningful place on the chassis,
   that it is ≤500 mW.
2. **Any listing where optical/electrical exceeds ~10% is unverifiable at best.**
   Say so, and price the unit at the power you can defend, not the power printed
   on the box.

### 8.3 What to check on any cheap import — before it goes on the bar

1. **Key switch.** Required on Class 3B/4 products under 21 CFR 1040.10. Absent =
   non-compliant, and as the importer of a non-compliant device you inherit the
   problem. The Laserworld and SHEHDS 3W units list one; the SHEHDS 1W listing
   does not — verify.
2. **Remote interlock connector** that actually breaks emission. Test it. Wire it
   to a real e-stop within reach of the booth, not left shorted with the supplied
   jumper.
3. **Emission indicator and emission delay** — a visible indicator plus a 2-3 s
   delay after key/power.
4. **Aperture label, class label, and an FDA accession number** for the model. No
   accession number means no compliance paperwork, which means the unit cannot be
   covered by a variance and cannot legally be used in a public show.
5. **The wall-plug ratio test** (§8.2), plus a divergence figure. Cheap units
   rarely publish divergence; measure the spot at 2 m and 10 m against a wall. A
   beam that stays 3 mm at 10 m is *more* hazardous than one that spreads.
6. **DMX-loss behaviour — run the `loss` bench session on every new unit.**
   RL-fixture-envelope §0 already flags this as never tested on the ZQs; a clone
   that free-runs into sound-active mode when the Art-Net stops is a fixture that
   aims itself. Until measured, every new unit lives on the same switched outlet
   as the existing pair.
7. **Aperture stops / beam blocks.** Confirm the physical scan-angle limit and, if
   the unit ships with aperture masks, that they are fitted the right way up for a
   downward-tilted bar.
8. **Bench the Y floor before the first cue.** `laser_bench_wizard.py`'s `ycal`
   against a marked head-height line, per unit, with the result written into a
   per-fixture band (§7.1). The current global `[8, 32]` was measured for the
   existing hang and will be wrong for a bar.

### 8.4 The variance question, in the US

* **The rule.** Under 21 CFR 1040.10 / 1040.11(c), lasers above 5 mW used in a
  demonstration or entertainment show that is *"introduced into commerce"* —
  which in practice means any show outside your own home — require an approved
  **variance from FDA/CDRH**
  ([lasershowsafety.info](https://www.lasershowsafety.info/us-laws.html) ·
  [FDA Form 3640 reporting guide](https://www.fda.gov/media/72658/download)).
  The obligation sits with the **owner/operator/venue**, not only the
  manufacturer.
* **The separation conditions.** Variance condition 13(a), as commonly applied,
  requires beams to stay **≥3.0 m vertically and ≥2.5 m laterally** from any
  audience-accessible position — roughly 10 ft above any surface a person can
  stand on and about 8 ft of lateral clearance. *The DJ booth is such a surface.*
  Mount and clamp the bar so that no commanded CH13/CH14/CH10 combination can put
  light within that envelope of a standing person, and enforce it in the Y band,
  not in the cue.
* **Even under 5 mW**, aiming a beam at a person may still violate state or local
  law. "No audience scanning" is not a house style; it is the baseline.
* **The cheap legal on-ramp.** If this room is or becomes public/commercial:
  **X-Laser EZ Variance Kit, $79**, ~15-minute application, hard-copy FDA
  approval in **6-8 weeks**, >99% approval rate — but valid **only for genuine
  X-Laser projectors with valid serial numbers**
  ([X-Laser](https://www.xlaser.com/pages/variances) ·
  [Planet DJ](https://www.planetdj.com/x-laser-ezvariance)). Self-filing Form
  3147 for an imported no-accession-number fixture is the slow, uncertain path.
  If a variance is ever going to matter, buy at least one X-Laser unit as the
  variance anchor and file around it.

### 8.5 Why "no audience scanning" is the rule that does not bend

Because the failure mode is not gradual. A scanned beam is safe *only because it
is moving*: the dwell on any one retinal spot is microseconds. When a scanner
fails — driver fault, galvo stall, lost signal, a mechanical knock — the beam
stops moving and the full aperture power parks in one place indefinitely. The
limit drops 4× (10 → 2.5 mW/cm²) and the delivered dose rises by orders of
magnitude in the same instant.

That is why every legitimate audience-scanning show requires a **hardware
scan-fail detector that kills emission within 1-10 ms** (Pangolin PASS and
equivalents), a trained operator with a live e-stop, signage, and pre-show
irradiance measurement ([ILDA](https://www.ilda.com/audiencescanningsafety.htm)).
None of that exists on a $150 import, and none of it can be added in software.

Note also that a general-purpose NOHD calculator is the wrong tool here:
Laserworld's own toolbox says it is *"only relevant for determining the safety
distance for outdoor laser displays with single beams"* and is not suitable for a
scanned show ([NOHD calculator](https://www.laserworld.com/en/laserworld-toolbox/nohd-calculator.html)).
The governing numbers are the irradiance limits in §8.1, measured at the
audience plane.

**So the rule for this rig stays exactly what it is today: the beams never go
below the marked line, and that is enforced in code twice — in every setter and
again in `blit()` — rather than trusted to a cue.** Extending that to four new
units means four new bench-measured Y floors and per-fixture bands (§7.1). It
does not mean four new promises.

---

## 9. RECOMMENDATION

### 9.1 What to buy

**Buy aperture count on the personality you already have mapped, and spend the
change proving the ILDA path on the bench.**

| Item | Qty | Unit | Total |
|---|---|---|---|
| ZQ03251-class 16-ch DMX pattern laser, same OEM/listing as your pair | 4 | ~$60-120 | **$240-480** |
| SHEHDS 3W RGB scanner — **confirmed ILDA in/out**, key switch, 20 kpps ([link](https://shehds.com/products/3000mw-rgb-laser)) | 1 | $311.46 | **$311** |
| Helios Laser DAC ([link](https://bitlasers.com/helios-laser-dac/)) | 1 | $114 | **$114** |
| DMX run to the bar, T-bar/clamps, switched IEC strip | — | — | ~$100 |
| | | **≈ $765-1,005** | |

**Reasoning:**

1. **The four bar units cost essentially nothing to integrate.** `load_lasers()`
   already loops the patch table; every safety clamp in `ZQ03251Laser` is
   per-instance; the entire bench-measured wheel, extent table and pattern-tag
   corpus transfers verbatim. The only structural change is making the Y band
   per-fixture — and that change is correct regardless of what you buy.
2. **They convert three rows of the "IMPOSSIBLE" table into primitives** — beam
   count as a parameter, a real cross-bar chase, and a phase-locked travelling
   wave — which is exactly the density and hierarchy the user's own complaint
   ("boring, drop underwhelming, use the lasers better") was diagnosed as needing
   in RL-lasershow §0. Six independently gated apertures also make the 8-12
   events/bar drop budget reachable *without* spending strobe budget, because the
   events spread across fixtures instead of stacking on one CH1.
3. **The fifth unit + DAC answers the only question worth $400.** Does the ILDA
   path earn a renderer? Bench it on one aperture, off the show, before
   committing the bar. If it does, you know exactly what Tier 2a buys before
   spending $1,700 on it. If it does not, you have spent $425 and gained a spare.
4. **It stays inside Class 3B territory over the booth** for the bar units, with
   the single Class IV unit on a bench rather than over anyone's head.

**Do not mix DMX pattern-laser models on the bar.** `LASER_PATTERN_TAGS`,
`LASER_EXTENT_RULE`, `LASER_BENCH_VERIFIED`, `dmx/laser_bench.json` and the Y band
are all single-model globals; a second model makes all of them per-model before a
single cue can be authored — the most expensive change in this document for the
least new capability. The ILDA unit is exempt because it does not touch that
stack at all.

**If you would rather place one order and be done:** 4× **SHEHDS 1W** ($556.80)
if you are willing to gamble on the analog-modulation claim, or 4× **Laserworld
EL-400RGB S** ($756) if you want honest specs, a key switch and an interlock in
the box and are content to lose the 16-channel personality.

### 9.2 Buy one first

Whichever bar unit you choose, **buy one, run `laser_bench_wizard.py` against it
(`ycal`, `loss`, `carrier`), then order the other three from the same seller.**
This is the codebase's own doctrine — unverified bytes are refused; the bench is
the highest-leverage action — applied to procurement. It costs one week and
catches the two failure modes that ruin a four-unit order: clone drift in the
pattern ROM, and a free-running DMX-loss behaviour you cannot software around.

### 9.3 If the budget stretched

**Laserworld BeamBar 10RGB, ~$1,700-1,900 landed** (estimated from €1,419 incl.
VAT / £1,375). Not instead of the four projectors — *as well as*, later.

It is the only product in this research that gives the rig a **true,
per-aperture, analog dimmer**, and it does so through the existing DMX renderer
with a trivial fixture class: ten sets of R/G/B bytes, no extent rule, no galvo
speed cap, no scan-fail hazard class. It makes no patterns at all, so it cannot
replace the ZQs — it becomes the intensity-and-counting voice sitting behind the
geometry voice, which is exactly the two-layer split RL-lasershow §2.1 describes
as the pro norm.

Second stretch option, if the answer turns out to be depth rather than width:
**Unity RAW 3 ($1,432 — DMX + ILDA, ships with e-stop, interlocks and keys) +
Ether Dream 4 ($229)** — one properly specified, safety-complete ILDA hero over
the booth, with the four cheap ZQs as the array around it.

### 9.4 The one thing NOT to buy

**A sub-$300 "3 W / 6 W / 8-eye" marketplace laser.** Concretely: the Starshine
Z5 at $250 claiming 3 W from a 9.7 W draw, the YUER "6 W" at $250 from 68 W, and
the YUER 8-eye "8 × 500 mW" bar at $150.

Both possible outcomes are bad. Either the power claim is false — in which case
you paid a premium for a unit dimmer than the $62 clone you already own — or it
is true, in which case you have an **undocumented Class IV laser with no FDA
accession number, no verified key switch and no measured divergence, hanging two
metres above the DJ's head**, in a rig whose entire safety posture is built on
knowing exactly what each fixture can emit. This codebase refuses unverified
*bytes*. It should refuse unverified *watts* on the same principle.

---

## 10. SOURCES

Products and prices (all checked **2026-08-22**):

* [SHEHDS APP Control 1W RGB "Double Pattern" scanner — $139.20](https://shehds.com/products/shehds-1w-rgb-scan-laser-double-pattern-superimposed-for-performance-stage-dj-nightclub-wedding)
* [SHEHDS APP Control 3W RGB Laser Scanner — $311.46](https://shehds.com/products/3000mw-rgb-laser)
* [SHEHDS laser collection (Constellaser 3W $374.10, 6W $526.35, 12W $825.63-$1,126.65)](https://shehds.com/collections/laser-light)
* [Laserworld EL-400RGB S — $189 (Thomann US)](https://www.thomannmusic.com/laserworld_el_400rgb_s.htm) · [product page](https://www.laserworld.com/en/laserworld-el/laserworld-el-400rgb-s)
* [Laserworld EL-230RGB MKII — $133 (Thomann US)](https://www.thomannmusic.com/laserworld_el_230rgb_mkii.htm)
* [Laserworld Ecoline EL-400RGB manual, DMX chart p.8](https://www.manualslib.com/manual/2286075/Laserworld-Ecoline-El-400rgb.html?page=8)
* [Laserworld CS-1000RGB MK4 — £379](https://www.knightsoundandlight.com/products/laserworld-cs-1000rgb-mk4)
* [Laserworld BeamBar 10RGB — specs](https://www.laserworld.com/en/laserworld-beambar/laserworld-beambar-10rgb) · [€1,419 incl. VAT](https://www.prolighting.de/en/lighting-effects/showlaser/laser/laserworld-beambar-10-rgb.html) · [£1,375](https://www.djsuperstore.com/laserworld-beambar-10rgb-2500mw-laser)
* [Unity RAW 1.7 — $1,194](https://nicelasers.com/products/unity-raw-1-7) · [Unity Lasers collection](https://nicelasers.com/collections/unity-lasers)
* [NewFeel F4 4-eye array — $1,070](https://nfllaser.com/products/newfeel-f4-laser) · [F4 bar page](https://newfeellight.com/products/f4-laser-bar) · [NF6 6-eye — $1,340](https://nfllaser.com/products/newfeel-nf6-laser)
* [Starshine A-series price list (A14 $280, A17 $400, A19 $550, A10 $688)](https://www.starshinelights.com/collections/all) · [Z5 "3W" $250](https://www.starshinelights.com/products/z5-rgb-laser-lights) · [B4 6-eye bar $430/$600](https://www.starshinelights.com/products/b4-rgb-laser-bar)
* [YUER "6W" analog/ILDA — $250](https://yuerlights.com/products/yuer-new-full-color-6w-rgb-animation-laser-stage-light-laser-analog-modulation-30kpps-scanner-ilda-control-for-dj-disco-bar) · [YUER 8-eye bar — $150](https://yuerlights.com/products/8-eyes-full-color-rgb-laser-bar-light-dmx512-stage-strobe-effect-projector-dj-disco-party-dance-floor-bar-club-music-restaurant)
* [Chauvet DJ Scorpion Bar RG (discontinued 2017)](https://www.chauvetdj.com/products/scorpion-bar-rg/)
* [Wicked Lasers LaserCube 1.2W WiFi — $1,445](https://www.nlfxpro.com/lasercube-wifi/)
* [X-Laser Skywriter HPX M-2 (<$2,500)](https://www.xlaser.com/products/skywriter-hpx-2w-1)

DACs and control:

* [Helios Laser DAC — $114](https://bitlasers.com/helios-laser-dac/) · [SDK: C++/Python/C#](https://github.com/Grix/helios_dac) · [pure-Python driver `heliospy`](https://github.com/phar/heliospy)
* [X-Laser Ether Dream 4 — $229 (no case)](https://www.xlaser.com/products/ether-dream-4)

Technique and safety:

* [Starshine — TTL vs Analog modulation in RGB laser projectors](https://www.starshinelights.com/blogs/news/ttl-vs-analog-laser-modulation)
* [Starshine — Analog vs TTL: choosing the right show projector](https://www.starshinelights.com/blogs/news/analog-vs-ttl-laser-modulation)
* [Starshine — How to control a laser projector with DMX](https://www.starshinelights.com/blogs/news/dmx-laser-projector-control-guide)
* [ILDA — How to do safe audience scanning (MPE numbers, scan-fail requirements)](https://www.ilda.com/audiencescanningsafety.htm)
* [LasershowSafety.info — US laws and regulations (variance, 3 m / 2.5 m separation)](https://www.lasershowsafety.info/us-laws.html)
* [FDA — Form 3640, reporting guide for laser light shows](https://www.fda.gov/media/72658/download)
* [X-Laser — Variances / EZ Variance Kit](https://www.xlaser.com/pages/variances) · [$79 at Planet DJ](https://www.planetdj.com/x-laser-ezvariance)
* [Laserworld NOHD calculator (single-beam only — not valid for scanned shows)](https://www.laserworld.com/en/laserworld-toolbox/nohd-calculator.html)

Internal:
`docs/research/RL-fixture-envelope.md` §2.1-2.5, §3.5, §5.2, §6, §7 ·
`docs/research/RL-lasershow.md` §0-§3 · `dmx/laser.py` (`ZQ03251Laser`,
`load_lasers`, `extent_apply`, `_y_band`, `_lr`) · `dmx/laser_authored.py`
(`LaserSchedule._unit`, `sym_pair_*`) · `config.py` l.591-603, l.1139+, l.1279+ ·
`laser_bench_wizard.py`
