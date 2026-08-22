# LASER TROUBLESHOOT — is it the software or is it the rig?

*Five tests, about a minute each. Written 2026-08-22 off the wire diagnostic in
`logs/gate/laser_diag_report.md`.*

The complaint this is built to settle:

> *"Sometimes the right laser (from DJ perspective) lags behind, but that might
> be an actual hardware issue since the image is also stretched a bit
> horizontally and a bit blurred."*

## What the software side already answered

The whole authored show was re-rendered through the real Director, the real
`DMXShow` and the real `blit()`, and both units' 16 channels were diffed on
every one of ~8 000 frames per show. Three things came out of it, and you need
all three before you point a screwdriver at anything.

| | Finding |
|---|---|
| **The right unit is NOT transmitted late.** | Both lasers sit in universe 0, so both units' bytes leave in **one Art-Net datagram** (measured: exactly 1 packet per DMX frame). The only stagger is DMX512 slot time between address 450 and 470: **0.88 ms**, 3.5 % of one 25 ms frame. Cross-correlating the two units' byte-change trains puts the best alignment at **lag 0** in all three shows. There is no transport skew to find. |
| **The right unit IS deliberately late, in named windows.** | `canon` symmetry delays the right unit's *excursions* (stabs, chops, gates) by half a beat, on purpose. Measured on the wire at exactly the authored offset. **This is a real, visible "right laser lags behind" — and it is the show, not a fault.** Windows listed below. |
| **One genuine software bug, now fixed.** | The CH10 speed cap used to bite asymmetrically, so above `spin` 0.46 a mirrored counter-rotating pair ran at two different rates — the right unit at **75.7 %** of the left's. It never touched the three authored shows; it hit the *generative* room (any song without a show file) for 2–6 s per song. Fixed in `dmx/laser.py`; re-measured at 0 asymmetric frames. |

### The canon windows — the right unit is meant to be behind here

If what you saw falls inside one of these, the software is doing exactly what it
was told to do.

| Show | Window (s) | Length | Right unit runs late by |
|---|---|---|---|
| INZO — Angst (150 BPM) | 87.7 – 93.4 | 5.6 s | **200 ms** (8 frames) |
| | 108.2 – 113.8 | 5.6 s | 200 ms |
| | 125.0 – 129.8 | 4.8 s | 200 ms |
| | | **16.0 s = 8.4 % of the show** | |
| INZO — Overthinker (90 BPM) | 96.0 – 107.3 | 11.2 s | **325 ms** (13 frames) |
| | 204.1 – 224.0 | 19.9 s | 325 ms |
| | | **31.1 s = 11.6 % of the show** | |
| GRiZ × Levity — Pop Off (142 BPM) | 50.7 – 53.8 | 3.0 s | **200–225 ms** (8–9 frames) |
| | 101.4 – 118.4 | 16.9 s | 200–225 ms |
| | 157.2 – 158.9 | 1.7 s | 200–225 ms |
| | 164.4 – 179.2 | 14.8 s | 200–225 ms |
| | | **36.4 s = 19.2 % of the show** | |

Outside those windows the two units are commanded on the **same frame**, every
frame. If the right unit looks behind *outside* a canon window, that is the rig,
and the tests below find it.

---

## Before you start

* **Stop `soundserver.py` and close QLC+.** Only one Art-Net source may drive the
  adapter at a time or the two senders interleave frames and you will be
  debugging the fight, not the fixture.
* Power the lasers from a switched outlet you can kill.
* Run the bench tool: `.venv\Scripts\python.exe laser_test.py`
  It starts dark and will not emit until you type `arm` and then literally `ARM`.
* Stand **where the crowd stands**, on the centre line, not at the booth. Half of
  "stretched horizontally" is parallax.

---

## Test 1 — THE STILL FRAME (60 s) · does the fault survive with all motion off?

This is the whole test. Everything after it is refinement.

```
arm                 (then type ARM)
sel both
color white
group geo 0.03      CH5 = 7, the LINE
angle 0             CH10 = 0, flat, no spin
rot 0               no spin
wave 0              CH15 = 0, no X wave
size 0.40
pos 0.5 0.5         dead centre of the safe band
on
```

Both units are now holding **byte-identical, completely static frames**. Nothing
moves. Nothing is scheduled. There is no left/right difference anywhere in the
software from this point on — verify it with `show`, which prints set vs actually
sent values for each unit.

**Look at the two lines and answer three questions.**

| What you see | What it means |
|---|---|
| Right line **longer / wider** than left | **Hardware or placement.** No software path can stretch one axis: the 16-channel personality has *one* size channel (CH8, uniform) and no separate X/Y scale. A one-sided horizontal stretch is projection geometry — the unit is further away, or aimed at a shallower angle to the surface, or its own internal size/scan setting differs from its twin. |
| Right line **fuzzier / hazier** at the same length | **Hardware.** Focus, a dirty or fogged output window, or a different internal scan-rate / points setting. Both units got the same bytes. |
| Both lines **equally stretched** (wide and shallow) | **Placement, both units.** The pair is throwing at too shallow an angle onto the surface. Nothing to fix in software. |
| Both lines **equally sharp and equal length** | The still frame is clean. Go to Test 2 — the fault is motion-dependent. |

Then repeat with `angle 0.5` (CH10 = 63, the line stands up vertical) and compare
**horizontal length vs vertical length on the same unit**. If horizontal is
noticeably longer than vertical, that is the fixture/optics aspect, and it is a
property of the projector at any size — the show cannot cause it and cannot
correct it.

---

## Test 2 — ONE UNIT AT A TIME (30 s) · is the pair even comparable?

```
sel l
off
sel r
on
```
Look. Then swap (`sel r` / `off`, `sel l` / `on`). Same still frame, one beam in
the room at a time, so your eye is not doing the comparison across a 3 m gap.

**What to look for:** brightness, line length, sharpness, and where the line
lands on the wall relative to centre. Note the difference in *centimetres at the
wall*, not in impressions.

**Meaning:** any difference here is 100 % hardware or aim. Both units received
identical bytes with all motion off.

---

## Test 3 — SLOW SINGLE-AXIS SWEEP (60 s) · does the lag track an axis?

Still one shape, still no spin, still no wave. Walk **X only**, by hand, slowly:

```
sel both
pos 0.20 0.5
pos 0.35 0.5
pos 0.50 0.5
pos 0.65 0.5
pos 0.80 0.5
```

Then walk **Y only** (`pos 0.5 0.2` … `pos 0.5 0.8`). The Y band is deliberately
narrow (CH14 8–32), so Y moves are small — that is correct, not a fault.

| What you see | What it means |
|---|---|
| Right beam **arrives at each X step after** the left | Hardware: the right unit's X galvo is slower or its driver is damped differently. Both units get their new CH13 byte in the same datagram. |
| Right beam **overshoots and settles** on each step | Hardware: galvo tuning / damping on that unit. |
| Both step together, but the right one **smears during the step** | Hardware: that galvo cannot make the jump in the blanking interval. Note *which direction* smears. |
| Lag appears on **X only, never Y** | The X galvo. Y uses the other mirror; a fault on one axis exonerates the other. |
| Lag appears on **both axes** | The whole scan head or its driver board, not one mirror. |
| **No lag at all here** | The lag you saw was motion- or content-dependent → Test 4, and re-check the canon table above. |

---

## Test 4 — THE SPEED TEST (60 s) · does blur track scan rate?

Add the fixture's own motion back, one generator at a time, from slow to fast:

```
rot 0.10            slow spin
rot 0.30            the show's normal ceiling
rot 0.44            the fastest a MIRRORED PAIR can go (see below)
rot 0
wave 0.15           CH15 X wave, low gear
wave 0.20
wave 0
```

**What to look for:** at what point does the shape start to smear or dim? Blur
that appears only above a certain rate and is *the same on both units* is the
scanner's own speed limit — the classic "driven past its comfortable point count"
symptom, and it is a property of the fixture. Blur that appears on **one** unit at
a rate the other handles cleanly is that unit's scan head.

**Important:** `rot 0.44` is now the ceiling for both units. Above it the byte
stops changing — see *Knob 1* below for why.

---

## Test 5 — THE SIZE TEST (60 s) · does blur track CH8?

```
rot 0
wave 0
size 0.20
size 0.40
size 0.70
size 1.00
```

A projector draws a pattern at a roughly fixed points-per-second. Make the pattern
twice as big and the galvos travel twice as far per cycle, so the refresh per
pattern halves — the image gets dimmer and softer. **This is normal and it is
symmetric.**

| What you see | What it means |
|---|---|
| Both units soften together as size rises | Normal fixture behaviour. The shows only reach CH8 255 in **1–4 frame stabs** (1.5–3.2 s per whole show), so it is not what you are seeing sustained. |
| **One** unit softens much earlier than the other | Hardware: that unit's scan rate / point count setting, on its own panel. Match the two units' internal settings. |

---

## The two knobs you can actually turn

### Knob 1 — `LASER_MAX_SPEED_VAL` in `config.py` (currently **220**)

The manufacturer's scanner-damage cap. **Config may only ever LOWER it** — the
code clamps it into `[0, 220]`, so a typo cannot raise it.

Since 2026-08-22 it caps the CH10 spin *offset* identically in both direction
bands, which is what makes a mirrored counter-rotating pair run at one rate.
Consequence: **`rotate_speed` now tops out at 0.444 in both directions** (that was
already all the right unit could do; the left one used to run away from it).

**Before you reach for it, know what it will and will not do.** Measured on the
shipped Angst render:

| Cap | Bytes that change in the show |
|---|---|
| 220 → 210 | **none** |
| 220 → 201 | **none** |
| 220 → 200 | 48 frames, CH10 only (the one 1.2 s spin) |
| 220 → 190 | same 48 frames |

The shows never come near the cap on anything else: their highest CH15 wave byte
is **46** (gear 2 of 8) and their highest CH3 flow byte is **43**. You would have
to set the cap below 46 to touch the wave — which would also stop every spin
dead. **So lowering this knob is not a blur fix for the shipped shows.** It is
worth one try at **200** if and only if Test 4 showed blur that tracks *spin*
specifically.

### Knob 2 — per-unit placement and aim (this is the likely one)

Everything Test 1 can reveal lives here:

* **Distance to the surface.** Same CH8 byte, longer throw, bigger and dimmer
  image. If the right unit is further from the wall, it *will* look bigger and
  softer. Measure both throws.
* **Angle of incidence.** A beam hitting the surface off-axis stretches the image
  along that axis — this is exactly "stretched a bit horizontally". Square the
  unit up to the surface, or match the two units' angles to each other.
* **Roll about the beam axis.** If one unit is rotated a few degrees in its
  clamp, its whole image tilts and the mirror-symmetry never quite lands.
* **The unit's own panel.** These are 16-channel clones: confirm both are set to
  **CHND = CH 16**, and compare any internal size / scan-rate / point-count menu
  item between the two. A mismatch there produces exactly the "one is bigger and
  blurrier" picture with byte-identical DMX.
* **Focus** on the output window, if the unit has one, and clean the glass.

---

## Reading the result

| Test 1 still frame | Test 3 sweep | Verdict |
|---|---|---|
| Right is stretched / blurred | — | **Hardware or placement.** Knob 2. Software is exonerated for that symptom by construction: identical bytes, no motion. |
| Clean | Right lags on X steps | **Right unit's X galvo.** Knob 2 will not fix it; it is a service/replace item. |
| Clean | Clean | **The lag was authored canon.** Cross it against the window table above. If it was inside a window, nothing is wrong. |
| Clean | Clean, and the moment was **outside** every canon window, on a song with **no** show file | That was the CH10 spin asymmetry, and it is fixed as of 2026-08-22 — re-watch a drop and confirm. |

---

## If you want the machine to check it for you again

```
.venv\Scripts\python.exe logs\gate\laser_diag\diag_wire.py          per-unit byte diff + lag
.venv\Scripts\python.exe logs\gate\laser_diag\diag_attrib.py        every L/R difference, charged to a cause
.venv\Scripts\python.exe logs\gate\laser_diag\diag_canon_stretch.py canon lag + the scan-rate offenders
.venv\Scripts\python.exe logs\gate\laser_diag\diag_auto.py          the generative room's CH10 symmetry
.venv\Scripts\python.exe logs\gate\laser_diag\diag_lead.py          LASER_SCHEDULE_LEAD_S applied once
```

Full write-up with every number: `logs/gate/laser_diag_report.md`.
