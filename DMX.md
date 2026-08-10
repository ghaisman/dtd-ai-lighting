# DMX / Art-Net moving-head show

Coordinates 12 moving heads (8 over the DJ booth, 4 in the room) as an EDM
light show, running inside `soundserver.py` alongside the LED effects and
reading the same analyzed audio. Scenes are a **cue list you trigger**; they
modulate themselves from the **robust** audio signals (build_intensity,
section, band energy, the pulse follower, BeatClock only when confident) — not
`is_beat`, which is still unreliable. Lasers are stubbed for later.

```
dmx/
  artnet.py    ArtDMX packet + UDP link (port 6454)
  fixtures.py  MovingHead (12-ch beam) + patch/zone loading
  scenes.py    the cue list (audio-reactive looks) + registry
  show.py      DMXShow thread: runs the active scene, sends Art-Net at 40 fps
```

## 1. Turn it on

In `config.py`:
```python
DMX_ENABLED = True
ARTNET_IP   = "192.168.0.50"   # your Art-Net node's IP
```
Then run `python soundserver.py`. The dashboard grows a **MOVERS** bar; fire
scenes by clicking or with **Shift+1 … Shift+8**.

## 2. Patch your fixtures

Edit `DMX_MOVING_HEADS` in `config.py` — one row per head:
```python
("booth1", 0, 1,  "booth"),   # (name, universe, start_channel[1-based], zone)
```
The addresses shipped are **placeholders** (booth on ch 1,13,…85; middle at
201…237, all universe 0). Set each fixture's DMX start address in its menu to
match, or edit these rows to match your real patch. Multiple universes: just
use different universe numbers. Each head is 12 channels (12-ch mode).

Zones: `"booth"` (the 8 over the DJ) and `"middle"` (the 4 in the room) are
driven distinctly by the scenes — patch order within a zone = physical order,
so fans/sweeps read left-to-right.

## 3. Calibrate (do this once with the rig)

The fixture is a **single white LED with an 8-slot colour wheel** (no RGB), so
"colour" is discrete wheel positions. These are approximate — fix them to your
wheel:
- `MH_COLORS` — map colour names → wheel DMX value (0-127).
- `MH_GOBOS` — gobo slots.
- `MH_STROBE_MIN` — where ch7 strobe starts (0 = open).
- `MH_PAN_INVERT` / `MH_TILT_INVERT` — flip a head that mirrors.
- `MH_SPEED` — ch5. 0 = fastest tracking (our software LFOs do the smoothing);
  raise it if you want the fixture to slew slowly instead.

Tip: select the **Blackout** scene, then temporarily hard-set one head's
channels to find the real wheel/gobo values, and drop them into config.

## 4. The scenes (Shift+1 … Shift+8)

| # | Scene | What it does | Main signal |
|---|---|---|---|
| 1 | Ambient | slow drift, warm, dimmer follows volume | level |
| 2 | Beam Fan | booth fans to crowd, middle counter-sweeps | mid energy + section |
| 3 | Sweep | searchlight LFO, faster/wider with energy | build + energy |
| 4 | **Pulse Hits** | every amplitude pulse flashes heads, booth/middle call-and-response | pulse follower (**beat-free**) |
| 5 | Build/Riser | tilt lifts + intensifies with the build, snaps down + strobes on the drop | build_intensity |
| 6 | Drop Strobe | full strobe, fast wide movement, prism spin | manual moment |
| 7 | Colour Cycle | steps the wheel (on beat when confident, else timer) | level + beat? |
| 8 | Blackout | heads dark | — |

**Weak-beat friendly:** scenes 4 (Pulse Hits) and 5 (Build/Riser) rely on the
most reliable signals (the pulse follower and the build ramp), so they look
tight even when beat tracking doesn't. Lean on those.

**Drop overlay:** pressing the LED **D** button (manual drop) also makes the
movers slam into the coordinated Drop-Strobe look for the same window, so LEDs
and movers hit together — no matter which scene is selected.

## Adding scenes

Subclass `Scene` in `dmx/scenes.py`, implement `render(ctx)` (set fixture
dimmer/pan/tilt/colour/strobe from `ctx.state` + `ctx.pulse`/`ctx.beat`/
`ctx.drop_age`), and add it to `SCENES` + `SCENE_ORDER`.

## Lasers (TODO)

Two cheap DMX lasers will slot in the same way: a `Laser` fixture in
`fixtures.py` with its channel map, a `DMX_LASERS` patch table in config, and
laser behavior added to the scenes. Send the laser DMX chart when you have it.
