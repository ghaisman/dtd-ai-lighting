# SHOW_ARCHITECTURE — the unified show director ("Conductor")

**Status: build contract.** This document is the authoritative interface contract for the
coordinated show system. Every module below is built against it; if an implementation
must deviate, the deviation gets recorded here in the same commit.

Goal: turn the three independent renderers (LED auto_pilot, TriangleRenderer, manual DMX
cue list) plus a brand-new laser layer into **one coordinated room** — auto-directed from
musical structure, phrase-quantized, palette-agreed, with per-layer manual override,
a grand master, one panic blackout, and hard laser safety invariants.
Reference aesthetic: RÜFÜS DU SOL / Levity — restrained, phrase-aware, big coordinated
moments, not constant chaos.

---

## 0. Rig facts (fixed)

| Surface | Hardware | Transport | Where |
|---|---|---|---|
| Ceiling LEDs | 8×200 WS2812, WLED @ 192.168.0.104 | DDP :4048 (or WLED-builtin V2 :11988) | horizontal rows, booth → back of room |
| Triangle | 1014-LED perimeter, WLED @ 192.168.0.100 | DDP | at the booth |
| Movers | 8× 120 W white beam, 12-ch (`MovingHead`) | Art-Net → DMX @ 192.168.0.101, universe 0, ch 300–395, left→right | line over the booth |
| Lasers | 2× WZYBUTA ZQ03251 (UKING OEM), 16-ch mode | same DMX line, universe 0 | left + right of booth |
| Middle movers | 4× white beam, 11-ch (`MidMovingHead`, §0.2) | same DMX line, universe 0, ch 400/411/422/433 | second line over the dancefloor, mid1 leftmost from the DJ — live since 2026-08-11 (chart received) |

- Only ONE Art-Net source may drive the adapter (QLC+ must stay closed).
- Analyzer produces `AudioState` at ~86 Hz; consumers poll snapshots (no event bus).
- One-frame booleans in `AudioState` can be missed by every consumer → **counters and
  timestamps only** in the new layer, never one-frame flags.

## 0.1 ZQ03251 DMX personality (16-ch mode) — AUTHORITATIVE, from manufacturer manual

Both units must be set on their panel to `CHND = CH 16`; addresses: `laser_l ADDR = 450`,
`laser_r ADDR = 470` (universe 0, clear of movers 300–395 and reserved 400–443).

| CH | Function | Value map |
|---|---|---|
| 1 | Main switch | 0–9 **laser off**, 10–255 laser on. **No dimmer/shutter exists.** |
| 2 | Color | 0–69 fixed colors (White Red Blue Pink Cyan Yellow Green); 70–79 whole-color flow; 80–89 pattern default color; 90–94 rainbow-7; 95–109 2-seg; 110–129 3-seg; 130–145 4-seg; 146–161 8-seg; 162–209 16-seg; 210–255 32-seg (flow speed = CH3) |
| 3 | Color flow speed | 0–9 static; 10–127 forward slow→fast; 128–255 reverse slow→fast |
| 4 | Graphics group | 0–63 group 1 geometric; 64–127 group 2 edge-highlight; 128–191 group 3 dots; 192–249 group 4 animation; 250–255 group 5 animation. (Manual prints 0–69/64–127 overlap; treat boundary as 63/64.) |
| 5 | Pattern select | 0–255 within group chosen by CH4 |
| 6 | Built-in dynamics | 0–1 none; 2–235 effect select (speed=CH7, color=CH2); 236–245 random geometric; 246–249 random animation; 250–255 random both |
| 7 | Dynamics speed | 0–1 default; 2–255 slow→fast |
| 8 | Pattern size | 0–255 manual size |
| 9 | Auto scaling | 0–15 size sel; 16–55 grow; 56–95 shrink; 96–135 zoom cycle; 136–175 ½ irregular; 176–255 ⅓ irregular |
| 10 | Rotation (center) | 0–127 angle; 128–191 CW speed; 192–255 CCW speed |
| 11 | X-axis flip (vertical) | 0–127 flip position; 128–255 flip speed |
| 12 | Y-axis flip (horizontal) | 0–127 flip position; 128–255 flip speed |
| 13 | Horizontal position | 0–127 position; 128–255 auto-move speed |
| 14 | Vertical position | 0–127 position (manual mislabels this range — it IS vertical position); 128–255 auto-move speed |
| 15 | X wave | 0–9 none; 10–255 amplitude+speed, 8 gears of 32 |
| 16 | Gradual drawing | 0–1 none; 2–63 manual 1; 64–127 manual 2; 128–153 auto grow; 154–179 auto shrink; 180–205 auto grow-then-shrink reverse; 206–255 same-direction |

Manufacturer warning: do not drive scan-speed fields at max (scanner damage). Cap all
speed-range writes at 220.

## 0.2 Middle moving heads (4×, 11-ch mode) — AUTHORITATIVE, from manufacturer manual

White-source beam, pan 540° / tilt 180°, panel menu `CHnd = 11CH`, `Addr` d400/d411/
d422/d433 (universe 0, reserved block 400–443). Received 2026-08-11.

| CH | Function | Value map |
|---|---|---|
| 1 | Pan (8-bit) | 0–255 |
| 2 | Tilt (8-bit) | 0–255 |
| 3 | Pan/tilt speed | 0–255 (0 = fastest, convention; software owns smoothing) |
| 4 | Dimmer | 0–255 |
| 5 | Strobe | 0–255 (no bands documented; treat 0 = open, calibrate onset) |
| 6 | Color | 0–139 slot selection; **140–255 = fixture's auto color-cycle — FORBIDDEN, clamp ≤ 139** (slot values uncalibrated; `MID_COLORS` starts as guesses) |
| 7 | Gobo | 0–128 fixed; **129–255 auto pattern-cycle — FORBIDDEN, clamp ≤ 127** |
| 8 | Prism | 0–99 off; 100–127 static on; 128–255 rotation **fast→slow (INVERTED vs booth heads — API must flip so 0..1 stays slow→fast)** |
| 9 | Focus | 0–255 (no booth-head equivalent; `MID_FOCUS_DEFAULT`, calibrate) |
| 10 | Auto mode | **0–59 = normal DMX ("other channel effects"); ≥ 60 = internal auto/sound shows — blit-time structural pin ≤ 59 (write 0)** |
| 11 | Reset | **250–255 held 5 s = fixture reset — blit-time structural pin to 0** (bench tool may expose an explicit reset command) |

13CH mode exists (adds pan/tilt fine) but the units are set to 11CH per the user.

### Laser SAFETY INVARIANTS (enforced in the fixture class, not in cues)

User policy: **no audience scanning — all output stays above the crowd.**

1. `CH1 = 0` unless (`armed` AND NOT `blackout` AND cue explicitly requests emission).
   Park at 0 in `reset_defaults()`. On any exception in a cue: CH1 = 0 for that frame.
2. `CH14` (vertical position): manual range only — **auto-move values 128–255 are
   forbidden**. Position clamped to `[LASER_Y_MIN, LASER_Y_MAX]` (config; conservative
   defaults until bench calibration via `laser_test.py`).
3. `CH11` (vertical flip, tilts the fan out of plane): position mode only (0–127),
   clamped to `[LASER_XFLIP_MIN, LASER_XFLIP_MAX]`; speed mode forbidden.
4. All of CH3, CH7, CH9(16–135), CH10(128–255), CH13(128–255), CH15 speed writes
   clamped ≤ `LASER_MAX_SPEED_VAL` (220).
5. CH1 on/off gating used as "laser strobe" may not exceed `STROBE_MAX_HZ` (10 Hz).
6. Grand master < 0.05, panic, or disarm ⇒ CH1 = 0 (checked at blit time — final gate).

Bench facts still unknown (get from `laser_test.py` session): which end of CH14 0–127 is
"up", DMX-signal-loss behavior (test: kill sender, observe — if the unit falls back to
sound-active/auto, ALWAYS leave the show running or power the lasers via switched outlet).

---

## 1. Architecture

```
AudioAnalyzer (86 Hz) ──> SharedState ──> snapshot()
                                            │
                              ┌─────────────┴───────────┐
                              │  Director (100 Hz)      │  show/director.py
                              │  beat/pulse/drop        │
                              │  counters, phrase clock,│
                              │  energy macro, looks,   │
                              │  palettes, drop env,    │
                              │  master/panic/overrides │
                              └────────┬────────────────┘
                                       │ director.snapshot() -> ShowFrame
              ┌───────────────┬────────┴───────┬──────────────────┐
        EffectRunner     TriangleRenderer   DMXShow (40 Hz)   Dashboard WS
        (50/72 Hz LEDs)  (palette + env)    movers + lasers   (status 30 Hz)
```

The Director is a **thread** (like DMXShow), polling `shared.snapshot()` at
`DIRECTOR_FPS` (100 Hz > 86 Hz analyzer so no analyzer frame is missed), publishing an
immutable `ShowFrame` guarded by a lock (`snapshot()` returns the current frame object;
frames are never mutated after publish — build a new one each tick).

Consumers keep their own cadence and detect events via **monotonic counters**
(`beat_count`, `pulse_count`, `drop_count`, `phrase_count`) — never one-frame flags.

## 2. `show/` package (NEW)

### 2.1 `show/director.py`

```python
@dataclass(frozen=True)
class ShowFrame:
    t: float                    # perf_counter when computed
    # ── beat authority (grid-confidence ≥ 0.4, else pulse fallback) ──
    beat_count: int             # ++ on each trusted grid-beat phase wrap
    last_beat_t: float
    beat_phase: float           # pass-through
    bpm: float
    beat_reliable: bool         # grid_confidence ≥ 0.4 and bpm > 0
    pulse_count: int            # ++ on each PulseFollower pulse (beat-free fallback)
    # ── phrase clock ──
    bar_count: int              # ++ every 4 trusted beats (uses beat_in_bar==0 sync)
    beat_in_bar: int            # pass-through
    phrase_count: int           # ++ every PHRASE_BARS bars
    phrase_pos: float           # 0..1 position within current phrase
    # ── structure / energy ──
    section: str                # pass-through
    build_intensity: float      # pass-through
    energy: float               # 0..1 macro from RAW magnitude (not post-AGC),
                                # rolling-peak normalized, ~250 ms EMA
    silent: bool                # sample_smth < 3.0 for > AUTOPILOT_SILENCE_S
    # ── unified drop envelope (single authority for the whole room) ──
    drop_count: int
    last_drop_t: float
    drop_phase: str             # "none" | "hit" | "burst" | "tail"
    drop_env: float             # 1.0 at hit → 0.0 at end of tail (piecewise linear)
    # ── creative state ──
    look: str                   # LOOKS key
    look_since: float
    palette: str                # PALETTES key
    mover_program: str          # what auto mode wants movers doing
    laser_cue: str              # what auto mode wants lasers doing
    # ── operator state ──
    mode: str                   # "auto" | "manual"  (movers+lasers direction)
    mover_override: str | None  # manual scene name or None
    laser_override: str | None  # manual cue name or None
    laser_armed: bool
    grand_master: float         # 0..1
    blackout: bool              # panic latch
```

```python
class Director(threading.Thread):
    def __init__(self, shared): ...
    def snapshot(self) -> ShowFrame          # thread-safe, non-blocking
    def stop(self) -> None
    # thread-safe operator setters (called from FastAPI handlers):
    def set_mode(self, mode: str) -> bool                 # "auto"/"manual"
    def set_mover_override(self, scene: str | None) -> bool
    def set_laser_override(self, cue: str | None) -> bool
    def arm_lasers(self, armed: bool) -> None
    def set_master(self, v: float) -> None
    def panic(self) -> None                  # blackout=True, laser_armed=False
    def resume(self) -> None                 # blackout=False (lasers stay disarmed)
    def force_look(self, look: str | None) -> bool   # None = back to auto looks
    def force_palette(self, name: str | None) -> bool
    def register_manual_drop(self) -> None   # optional mirror of analyzer's
```

**Drop envelope** (config `DROP_HIT_S=0.5`, `DROP_BURST_S=2.6`, `DROP_TAIL_S=8.0`):
age = now − last_drop_t. `hit` for age<HIT_S (env 1.0), `burst` to BURST_S (env
1.0→0.65), `tail` to TAIL_S (env 0.65→0.0), else `none` (env 0.0). BERSERK_DROP_S
stays 2.6 == DROP_BURST_S so the LED berserk window and DMX burst agree by construction.

**Look state machine** (looks are room-wide moods; changes quantized to phrase
boundaries when `beat_reliable`, except `impact`/`lift` which are immediate):

| Look | Enter when | Movers program | Laser cue | Palette behavior |
|---|---|---|---|---|
| `idle` | silent | `drift` | `off` | rotate palette for next song |
| `deep` | section==breakdown | `breakdown_drift` | `breakdown_dots` | hold |
| `groove` | steady, energy < 0.65 | rotate: `line_wave`→`crossover`→`phrase_fan` every 2 phrases | alternate `ambient_lines` / `sky_fan` every 4 phrases | rotate every 4 phrases |
| `peak` | steady, energy ≥ 0.65 | rotate: `center_bloom`→`line_wave(fast)` | `beat_step` | hold |
| `lift` | section==build | `build_rise` | `build_spin` | hold |
| `impact` | drop_phase in (hit, burst) | `drop_slam` | `drop_burst` | hold |
| `afterglow` | drop_phase==tail | `center_bloom` | `beat_step` | hold |

Hysteresis: a look holds ≥ `LOOK_MIN_S` (8 s) except transitions into
`lift`/`impact`/`deep`, which are immediate. `force_look` pins until cleared.

### 2.2 `show/palettes.py`

```python
@dataclass(frozen=True)
class Palette:
    name: str
    label: str
    anchors: tuple                 # 3+ RGB tuples, LED gradient anchors
    accent: tuple                  # RGB for hits/flashes
    mover_color: str               # key into cfg.MH_COLORS ("white" allowed = 0/open)
    laser_color: int               # ZQ03251 CH2 value (fixed band or segment mode)
    laser_color_flow: int          # CH3 value to pair with it
    def led_gradient(self, t: float) -> tuple[int,int,int]   # 0..1 → RGB interp

PALETTES: dict[str, Palette]       # ≥6 curated, e.g.:
#  dusk      amber/coral/violet      (RÜFÜS sunset)         mover orange, laser 2-seg warm
#  ocean     teal/cyan/deep blue                            mover cyan,   laser blue/cyan
#  bloodmoon red/crimson/amber                              mover red,    laser red
#  ultra     violet/magenta/blue                            mover magenta,laser pink
#  mono      white/steel/ice-blue                           mover white(0),laser white
#  jungle    green/lime/teal                                mover green,  laser green
PALETTE_ORDER: list[str]
```

`MH_COLORS` gains `"white": 0` (wave-2 config change) so palettes may name it.

### 2.3 Beat/pulse/drop counters

- beat: on `beat_phase` wrap while `grid_confidence ≥ 0.4 and bpm > 0` (same rule as
  today's `DMXShow._update_triggers`) → `beat_count += 1`, `last_beat_t = now`.
- bar: `beat_count % 4` synced to analyzer `beat_in_bar == 0` when observed.
- phrase: every `PHRASE_BARS` (8) bars.
- pulse: `state.last_pulse_t` advanced → `pulse_count += 1`.
- drop: `state.last_drop_t` advanced → `drop_count += 1`.

## 3. Mover choreography — `dmx/mover_programs.py` (NEW)

Programs implement the existing `Scene` interface (`enter(ctx)` / `render(ctx)`) but read
`ctx.show` (ShowFrame). Registered separately:

```python
MOVER_PROGRAMS: dict[str, type]   # keys above: drift, line_wave, crossover, phrase_fan,
PROGRAM_ORDER: list[str]          # center_bloom, build_rise, drop_slam, breakdown_drift
```

Design language for a line of 8 heads over the booth (index 0 = leftmost):
symmetric around the center pair (3,4); wave phase offsets along the line; dimmer chases;
phrase-quantized formation changes (pan fans open/close over exactly one phrase);
per-beat accents via `beat_count` change; `drop_slam` reads `drop_phase`:
hit → wide symmetric fan, full dimmer, prism on, color=palette accent slot;
burst → strobe at ≤10 Hz with alternating odd/even; tail → per-beat tilt bounces
decaying with `drop_env`. All programs use `palette.mover_color`; `mono` accent = white.

**Slew limiting** (added to `MovingHead`, `dmx/fixtures.py`):
- New method `finalize(dt: float)` called by DMXShow after render, before blit:
  clamps pan/tilt 16-bit targets to move ≤ `MH_MAX_SLEW_PER_S` (config, units: fraction
  of calibrated arc per second, default 1.4) from the previous frame's output; keeps
  last-output state across frames. `reset_defaults()` must NOT reset the slew memory.
- Programs may set `head.snap = True` for the current frame to bypass (drop hits);
  `finalize` clears it.
- `set_dimmer` result additionally multiplied by `grand_master` at finalize time;
  blackout ⇒ dimmer 0 + strobe 0.

## 4. Laser layer — `dmx/laser.py` (NEW)

```python
@dataclass
class ZQ03251Laser:
    name: str; universe: int; addr: int; mirror: bool   # right unit mirrors X
    ch: list[int]                                        # 16 bytes
    armed: bool = False          # set by DMXShow from ShowFrame each frame
    emit_ok: bool = False        # set by DMXShow: armed and not blackout and master ok
    # API (all values normalized 0..1 unless stated; safety clamps inside):
    def reset_defaults(self): ...          # ALL 16 ch to 0 (CH1=0 = dark)
    def on(self, emitting: bool): ...      # CH1 = 235 iff emitting AND self.emit_ok
    def color(self, ch2: int, flow: int = 0): ...
    def pattern(self, group: str, sel: float): ...   # group: geo|edge|dots|anim1|anim2
    def size(self, v: float): ...                    # CH8
    def rotate_angle(self, v: float): ...            # CH10 0..127 (mirror → 127-v)
    def rotate_speed(self, v: float, ccw: bool = False): ...  # capped, mirror flips ccw
    def pos(self, x: float, y: float): ...  # CH13/CH14 manual, y clamped to safe band,
                                            # x mirrored for the right unit
    def wave(self, v: float): ...           # CH15, speed-capped
    def draw(self, v: int): ...             # CH16 raw band value
    def blit(self, buffers: dict): ...      # final gate: if not emit_ok → CH1=0
```

Cue interface + registry (module-level):

```python
class LaserCue:               # mirrors Scene
    name: str; label: str
    def enter(self, ctx): ...
    def render(self, ctx): ...   # ctx.lasers = [laser_l, laser_r], ctx.show = ShowFrame

LASER_CUES: dict[str, type]
CUE_ORDER = ["off", "ambient_lines", "sky_fan", "beat_step",
             "build_spin", "drop_burst", "breakdown_dots"]
```

Cue design (all Y positions in the safe band; L/R mirrored so the room reads symmetric):
- `off` — CH1 0.
- `ambient_lines` — single geometric line, palette color, slow flow, gentle X wave,
  very slow rotate_angle drift. The "liquid sky" idle.
- `sky_fan` — beam-group pattern, held high, slow opposing rotation L vs R.
- `beat_step` — pattern angle steps on `beat_count` change (quantized 8 positions),
  size breathes with energy; on `pulse_count` in unreliable-beat sections.
- `build_spin` — rotation speed and size ramp with `build_intensity`; color flow
  accelerates; final bar (phrase_pos > 0.875) adds X wave.
- `drop_burst` — hit: rainbow-7 (CH2 90) wide fan max size; burst: 8-seg color fast
  flow + CH1 gate-strobe at 8 Hz; tail: settle into `beat_step` behavior with drop_env.
- `breakdown_dots` — dot group, small size, near-static, slow color flow.

`laser_test.py` (NEW, root): interactive bench tool modeled on `dmx_calibrate.py`
(same single-source warning): type-to-confirm ARM prompt; per-channel poke; guided
Y-orientation + safe-band capture printing a paste-ready `LASER_Y_MIN/MAX` block;
DMX-loss behavior test procedure (prompts you to kill it and observe); everything
defaults dark.

## 5. DMXShow rework (`dmx/show.py`, wave 2)

- Constructor takes `(shared, director)`. Loads heads AND lasers
  (`load_lasers()` from `dmx/laser.py`, patched via `cfg.DMX_LASERS`).
- Each frame: audio snapshot + `director.snapshot()` → extended `ShowContext`
  (existing fields unchanged; add `ctx.show`, `ctx.lasers`, and `ctx.beat`/`ctx.pulse`
  now derived from ShowFrame counters so all consumers share one authority).
- Layer resolution per frame:
  - movers: `blackout` → Blackout; else `mode=="manual"` or `mover_override` → that
    scene (existing SCENES); else `MOVER_PROGRAMS[frame.mover_program]`.
  - lasers: `blackout`/disarmed → off; else `laser_override` or `frame.laser_cue`.
  - The old `_drop_overlay` forcing is REMOVED in auto mode (drop_slam owns drops);
    kept for manual scenes (unchanged behavior, window = DROP_BURST_S).
- After render: `head.finalize(dt)` for slew+master, `laser.blit` final gate.
- Program/cue instances cached per name; `enter()` on switch (same as scenes today).

## 6. soundserver wiring (wave 2)

- `main()`: construct `Director(shared)` before DMXShow; pass to `DMXShow`,
  `EffectRunner`, and `make_app`. Start after analyzer, stop on shutdown.
- `EffectRunner`: multiply the outgoing main-rig buffer by `grand_master` (and black on
  `blackout`) just before `set_pixels`; same for triangle. **No other LED changes.**
- `TriangleRenderer.update()` gains optional `frame: ShowFrame` param: hue eases toward
  palette anchor hue instead of melody hue when frame present; drop burst window uses
  `drop_phase in ("hit","burst")` instead of its private 0.6 s.
- `AutoPilot.update` unchanged in wave 2 except: rotation uses phrase boundaries when
  a ShowFrame is provided (EffectRunner passes it via a new optional setter;
  fall back to current timer behavior when absent).

### API additions (`make_app`)

- `/status` adds: `show` object — `{look, palette, energy, mode, mover_program,
  laser_cue, mover_override, laser_override, laser_armed, grand_master, blackout,
  phrase_count, beat_reliable, laser_cues: CUE_ORDER, mover_programs: PROGRAM_ORDER,
  palettes: PALETTE_ORDER, looks: [...]}`.
- WS status payload (30 Hz) adds the same `show` block (cheap fields only).
- WS commands (and matching REST for curl):
  `set_dmx_mode {"mode"}`, `set_mover_override {"scene"|null}`,
  `set_laser_override {"cue"|null}`, `arm_lasers {"armed"}`, `set_master {"v"}`,
  `panic {}`, `resume {}`, `force_look {"look"|null}`, `force_palette {"name"|null}`.
  REST: `POST /show/mode/{mode}`, `/show/arm/{0|1}`, `/show/panic`, `/show/resume`,
  `/show/master/{v}`, `/show/look/{name|auto}`, `/show/palette/{name|auto}`,
  `/show/mover/{scene|auto}`, `/show/laser/{cue|auto}`.

## 7. Dashboard (wave 2)

New SHOW strip above the MOVERS bar:
- Status: look • palette • energy meter • phrase LED (blinks per bar, bright on phrase).
- AUTO/MANUAL toggle; mover program grid + laser cue grid (act as overrides in auto —
  selecting one sets override, "AUTO" chip clears).
- Laser ARM toggle: styled as a safety switch, requires a confirm click, red when armed.
- GRAND MASTER slider; **PANIC** button (biggest thing on the bar) → `/show/panic`;
  RESUME appears after panic.
- Existing MOVERS scene grid becomes the manual-scene override list (unchanged keys).
- Keyboard: `Esc Esc` (double-press < 600 ms) = panic. `M` = mode toggle. Legend updated.

## 8. Config additions (wave 2, single block appended; owner: integration agent)

```python
# ── Show director ──
DIRECTOR_FPS = 100
PHRASE_BARS = 8
LOOK_MIN_S = 8.0
DROP_HIT_S = 0.5
DROP_BURST_S = 2.6        # == BERSERK_DROP_S by design; keep equal
DROP_TAIL_S = 8.0
ENERGY_PEAK_THRESHOLD = 0.65
GRAND_MASTER_DEFAULT = 1.0
# ── Movers ──
MH_MAX_SLEW_PER_S = 1.4   # calibrated-arc fractions/sec (finalize clamp)
# MH_COLORS gains "white": 0
# ── Lasers (ZQ03251, 16-ch mode) ──
DMX_LASERS = [            # (name, universe, addr, mirror)
    ("laser_l", 0, 450, False),
    ("laser_r", 0, 470, True),
]
LASER_CHANNELS = 16
LASER_ARM_ON_START = False
LASER_Y_MIN = 70          # CH14 safe band — CONSERVATIVE GUESS, bench-calibrate
LASER_Y_MAX = 127         #   with laser_test.py and paste real values
LASER_Y_INVERT = False    # set True if bench shows 0 = up
LASER_XFLIP_MIN = 0       # CH11 allowed band (0 = flat)
LASER_XFLIP_MAX = 0
LASER_MAX_SPEED_VAL = 220 # scanner-protection cap on all speed-range writes
LASER_STROBE_MAX_HZ = 8.0 # CH1 gate-strobe cap (< 10 Hz house rule)
```

## 9. Verification — `tests/test_show_sim.py` (NEW; plain script, no pytest dep)

Synthesizes an `AudioState` timeline (steady 124 BPM → build → drop → breakdown, with
grid-confident beats, pulses, silence gap) and drives Director + DMXShow's render path
with a fake Art-Net link capturing buffers, plus every mover program and laser cue.
Asserts (exit non-zero + readable FAIL lines):
1. Laser CH14 always within `[LASER_Y_MIN, LASER_Y_MAX]`, CH14 < 128 always;
   CH11 within its band; all speed writes ≤ 220.
2. CH1 == 0 whenever disarmed or blackout or master < 0.05 — across every cue.
3. Mover channel bytes 0–255; pan/tilt slew between consecutive frames ≤ limit
   (except snap frames); dimmer 0 under blackout.
4. Drop: `drop_phase` sequence none→hit→burst→tail→none with monotonic env; look
   becomes `impact` immediately; `beat_count` advances ≈ (duration × bpm/60) ± 2.
5. Every look/program/cue combination renders 200 frames without exception.
6. Phrase counter: 32 trusted beats ⇒ exactly 1 phrase_count increment.

Run: `.venv\Scripts\python tests\test_show_sim.py` (must pass before the build is done).

## 10. Division of labor

| Agent | Owns (writes) | Must not touch |
|---|---|---|
| A show-core | `show/__init__.py`, `show/director.py`, `show/palettes.py` | everything else |
| B laser | `dmx/laser.py`, `laser_test.py` | fixtures.py, show.py |
| C movers | `dmx/mover_programs.py`, `dmx/fixtures.py` (finalize/slew only) | scenes.py, show.py |
| D integration | `config.py`, `soundserver.py`, `dmx/show.py`, `effects/triangle.py`, `effects/auto_pilot.py` (minimal edits per §6) | new modules' internals |
| E dashboard | `dashboard/index.html` | server code |
| F verify | `tests/test_show_sim.py`, `SHOW.md`, `DMX.md` update | production code |

Wave 1 = A, B, C in parallel (new files + fixtures.py additions only).
Wave 2 = D, E, F in parallel (D reads A/B/C's actual code).
Wave 3 = adversarial review + fixes + sim must pass.

All code: Python 3.11+, match existing style (module docstring explaining the WHY,
dataclasses, `import config as cfg`, logging via `logging.getLogger`), ASCII-only in
anything a .bat might touch, no new dependencies.

## 11. Accepted deviations (as built)

This spec was written before the build. Where the shipped code deliberately
differs, the code is right and this section is the record of why. Nothing here
is a TODO.

| # | Spec said / implied | As built | Why |
|---|---|---|---|
| 1 | §7: bare `M` toggles the show mode | **Shift+M** toggles auto/manual (`dashboard/index.html`) | Plain `M` has been the MIC/SYS audio-source toggle since v1 and is advertised on the SRC chip; taking it back would silently change what an existing muscle-memory keypress does mid-set. The show layer takes the shifted key, same family as Shift+1..8 (DMX scenes). |
| 2 | `ShowFrame` built field-by-field | **Every `ShowFrame` field has a default** | The Director publishes a sane frame in `__init__`, before the thread starts, so a consumer that polls early never has to handle `None`. Defaults are what make that one-liner possible, and they keep adding a field from breaking every construction site. |
| 3 | `finalize(dt)` | **`finalize(dt, master=1.0, blackout=False)`** | Grand master and panic are applied at the last fixture-level write, after the scene rendered — a cue cannot forget them, and the defaults keep the pre-Director call sites valid. |
| 4 | laser blit gate = "armed" | **gate = `armed AND emit_ok`** | `armed` is the operator's intent; `emit_ok` is what `set_gate()` derived for THIS frame (not blacked out, master ≥ 0.05). Both must hold, so a stale `armed` cannot outlive the frame that justified it. |
| 5 | rotate angle in raw DMX | **`rotate_angle(v)` takes 0..1** | Every other geometry setter is normalized; cues never see raw bytes, so the mirrored unit's `127 - v` and the band math stay in one place. |
| 6 | `show` block always present | **`show` is `null` when no Director runs** | That is how the dashboard knows to hide the SHOW strip entirely, rather than rendering a strip of zeros that looks like a dead director. |
| 7 | WS commands acknowledged | **WS commands are fire-and-forget; the dashboard reconciles** | The 30 Hz state push is the source of truth (`reconcileShow`, also on a 250 ms timer so it still runs with the WS down). A rejected name surfaces on the next push instead of needing a per-command reply path. |
| 8 | manual drop → Director only | **`/manual_drop` → `analyzer.register_manual_drop()` AND `director.register_manual_drop()`** | The LED side reads the analyzer's `is_drop`, the DMX side reads the Director's envelope. Both must be told, or the ceiling and the movers disagree about whether a drop happened. |
| 9 | `LOOK_MIN_S` hysteresis on every change | **Three exemptions** | `immediate=True` looks (`deep`, `lift`, `impact`) are structural — arriving a phrase late reads as the lights not listening; leaving `idle` is always immediate (otherwise the room sits dark for `LOOK_MIN_S` after the track starts); and `impact → afterglow` is immediate because the drop envelope owns its own aftermath (the tail is over before `LOOK_MIN_S` elapses, so afterglow would be unreachable). |
| 10 | ceilings live in `config.py` | **Speed 220 and strobe 10 Hz are HARD ceilings in code** | Config may only lower them. 220 is the manufacturer's scanner-damage limit and 10 Hz is the photosensitivity house rule; a typo in config must not be able to raise either. Note the CH10 speed cap applies to the **offset inside the direction band** (128-191 CW / 192-255 CCW), never to the finished byte — capping the byte would flip CCW into CW or collapse a spin into the 0-127 static-angle band. |
| 11 | blackout handled by `set_output_gain` | **`wled_builtin` mode streams zeroed realtime frames while blackout is latched** | In `wled_builtin` mode no Python effect calls `set_pixels`, so the gain/blackout applied inside `set_pixels` never runs — and `UDPSender` is still streaming V2 audio packets that drive WLED's own effect. The EffectRunner therefore pushes an all-black full-rig buffer at the idle cadence (~20 fps): any realtime pixel packet puts WLED into realtime override, which outranks its built-in effects for as long as frames keep arriving, so black wins over V2. When blackout clears we simply stop sending; the override lapses after `REALTIME_TIMEOUT_S` and the built-in effect resumes on its own. |
| 12 | §5: lasers = "blackout/disarmed → off; else `laser_override` or `frame.laser_cue`" (no `mode` term) | **`_resolve_cue` honours `mode == "manual"`: override, else `off` — never `frame.laser_cue`** | The mode switch is advertised to the operator as "who drives movers **and** lasers" in three places (§2.1's `mode` comment, SHOW.md's control table, the dashboard tooltip), and the movers already honour it. Leaving the laser layer on the Director meant an operator who took MANUAL during an announcement still got `drop_burst` — rainbow, widest fan, 8 Hz gate strobe — the moment the analyzer called a drop. One control may not govern one layer only. |
| 13 | §2.1: `set_mode` just switches who is driving | **Entering `manual` PINS the running auto choices as overrides when none are set; leaving `manual` releases only what it pinned** | Without the pin, MANUAL *changes* the room at the exact moment the operator asked to take hold of it: the movers jump to whatever manual scene was last selected and the lasers go dark. Pinning means the room holds its look and every change from there is the operator's. Overrides the operator set by hand are not released on the way out — clicking a chip has always meant "hold this until I clear it". |
| 14 | §2.1: `arm_lasers(armed)` latches operator intent | **Arming is REFUSED while the blackout latch is held, and `resume()` re-asserts `laser_armed = False`** | Behind a blackout the fixture gate keeps CH1 at 0, so an arm click there changes nothing on the wire and everything about the next RESUME: emission would start within one DMX frame of lifting the latch, from a click made earlier for a different reason. PANIC → RESUME must guarantee dark lasers, which is what the docstring, SHOW.md and the dashboard banner all already promise. Disarming is never refused. |
| 15 | §2.1: `LOOK_MIN_S` hysteresis on every exit; deviation 9 lists only entry exemptions | **Structural looks (`deep`/`lift`/`impact`/`afterglow`) may also be LEFT as soon as their structural condition is gone, after a 1.5 s debounce** | Entry was immediate but exit cost `LOOK_MIN_S` *plus* the next phrase edge — 8–23.5 s. Measured: a 6 s breakdown parked `breakdown_drift` + `breakdown_dots` over ~15 s of full-energy music, and a fizzled build held `build_rise` for 19 s over an ordinary groove. `LOOK_MIN_S` is hysteresis for the steady family (`groove` ↔ `peak`), which is where it earns its keep; a structural look is a claim about the song, and the claim expires with the section. `STRUCT_EXIT_MIN_S` (1.5 s) is all that remains, against a flapping section detector. |
| 16 | deviation 9: `impact → afterglow` is immediate | **Quantized to the next trusted beat (still immediate when the grid is untrusted)** | Immediate was right about *hysteresis* — the tail is over before `LOOK_MIN_S` — but the `DROP_BURST_S` boundary is a stopwatch, not a musical event. Cutting there swapped `drop_slam`+`drop_burst` for `center_bloom`+`beat_step` on an arbitrary off-beat frame: mover dimmers 255→66 in one 25 ms frame while the show's own `drop_env` still read 0.65. Landing it on the next beat costs at most one beat, makes `drop_slam`/`drop_burst`'s `drop_env` tail branches render in auto instead of only under a pinned override, and `center_bloom`/`beat_step` now floor their intensity on `drop_env` so the seam decays instead of cutting. |
| 17 | `phrase_pos` = "0..1 position within current phrase" | **Fades to 0 once the beat grid has been stale past `QUANTIZE_STALE_S`** | The phrase clock only advances on trusted beats, so an untrusted grid froze `phrase_pos` at whatever it last was — and every consumer written as `phrase_pos > 0.875` ("one bar out") latched ON for the whole outage (measured: `BuildRise`'s white pre-hit strobe on 29% of frames of a 24 s riser, ~15× its design duty) or, 7 times in 8, silently never fired. The counters are held and re-sync on the next downbeat; only the published position decays, so a stale grid reads as "start of a phrase, nothing pending" — the honest answer. `BuildRise` additionally requires `beat_reliable` for its final-bar strobe. |
| 18 | §2.1 look table: `peak` palette behaviour = "hold"; rotation window restarts per look | **`peak` rotates on the same 4-phrase cadence as `groove`, and the rotation mark survives look changes** | Re-marking on every look change meant rotation needed 4 *consecutive* phrases (~62 s) inside `groove` with no drop, build or breakdown crossing it — verified: a 30 s run reached phrase 10 still on the opening palette, and a continuous set never changed colour at all. The mark now belongs to the palette (only `_rotate_palette` moves it) and `peak` rotates too, so a set that keeps crossing the energy threshold is not a set that never changes colour. `force_palette` still pins. |
| 19 | §6: the `/status` `show` object | **Adds `mover_active` and `laser_active`** | `mover_program` / `laser_cue` are what the Director *asked* for. What is on the wire is what DMXShow *resolved* — an override, manual mode, the Blackout scene or the manual-drop overlay all land somewhere else — and the dashboard has to be able to show the difference. `null` when there is no DMX layer to ask. |
| 20 | §5: the exit path writes an all-zero universe | **It writes it 3× at ~25 ms, inside a `try/finally`** | Art-Net is unacknowledged UDP to a Wi-Fi adapter that holds the last frame it received. Every other frame in this system survives loss by being re-sent 40×/s; the one frame that cannot afford to be dropped was the one frame sent once — and `ArtNetLink.send` swallows `OSError` silently, so its loss is invisible. `laser_test.finish()` has always repeated it on the identical fixtures. The `try/finally` is so an exception escaping the frame loop cannot skip blanking entirely. |
| 21 | §3 mover design language and §4 laser cue design (v1: beat-rate wiggle, rainbow-7 drop hit, continuous sky_fan spin, angle drift) | **Motion language v2 supersedes v1 — see [CHOREOGRAPHY.md](CHOREOGRAPHY.md)** | Same registry names, internals rewritten to the designer's v2 grammar: poses + dark-move discipline + ≤ 0.5 arc/s lit motion for the movers, one-statement/darkness-as-punctuation grammar for the lasers, regression-gated by test group 8. Fine-grained deviations from CHOREOGRAPHY.md are recorded in the program/cue docstrings. |
| 22 | CHOREOGRAPHY §6 / §0.2: the middle line (v2.1) | **Programs split into a front voice (booth 8, v2 unchanged — proven byte-identical on an 8-head patch) and a floor voice (middle 4) resolved via `_lines()`; `MidMovingHead` added with the same public API; patch rows grew an optional 5th `profile` field; the whole sim runs on both the 12-head and the booth-only patch, with group 9 gating the mid-head hazards** | Accepted deviations from the letter of §6/§0.2, judged sound: drop_slam's canopy holds the floor on FAN_TIGHT, not full FAN (counter-pose grammar; no two heads in the room share a pan — the X is pure tilt, 0.72 vs the front's 0.52); the tail's depth chase lags half a BEAT, not half a bar (a per-beat pulse echoed two beats later lands back ON the beats and reads as unison); line_wave's floor crest runs half a WAVE CYCLE behind (equals the doc's half-bar in the slow wave; a half-bar lag in the doubled peak-rate wave is a full cycle, i.e. no chase); the burst's front-line-vs-floor-line strobe replaces odd/even ONLY when a floor is patched; breakdown keeps the dark front AIMED at SKY (dark heads may move; whatever relights it finds it placed); gobo clamps at 127, one slot short of the chart's 128 fixed-band edge (margin against the 129+ auto-cycle); an unknown patch `profile` is skipped with a warning, never guessed (a wrong channel map on a live universe is how a head lands in auto mode); dmx_calibrate's `fixreset` reaches CH11 by writing the universe buffer AFTER blit rather than adding a bypass to `blit()` — the pin stays structural, the escape hatch lives in the bench tool, releases in a `finally`; CH9 focus is written by `reset_defaults()` each frame (not forced at blit) so `set_focus()` can override for a frame; colour ≤ 139 / gobo ≤ 127 are ALSO re-clamped at blit (gate hardening, same footing as the CH10/CH11 pins), and the colour/gobo ceilings are hard-coded in the class, not config, like the laser speed cap. `MID_COLORS`/`MID_GOBOS`/`MID_STROBE_MIN`/`MID_FOCUS_DEFAULT` ship as labelled guesses until a `dmx_calibrate` `f mid1` session (SHOW.md §7.3). |

### 11.1 v3 (SONGBRAIN.md waves 1–2) — deviations from the team reports

Same rule as above: the code is right, this is the record. Sources are the
build's own gate files (`logs/wave1_gate.json`, `logs/wave2_gate.json`) and the
two v3 commits (`9d0f484` wave 1, `341baac` wave 2). Entries 23–26 are things
the integration gate *changed*; 27–31 are seams the gate *accepted*, and this
section exists so nobody rediscovers them as bugs.

| # | Contract / team report said | As built | Why |
|---|---|---|---|
| 23 | SONGBRAIN §4: "Director Look table gains `leds` rings + `led_phrases`" — S4 owns the ceiling, S3 owns the table | **The rings were added by the wave-2 integration gate, not by either team**, on `Look` in `show/director.py`: `idle`→`breathe`, `deep`→`embers`, `groove`→`depth_wave`/`row_tide`/`starfield` @2 phrases, `peak`→`beat_bloom`/`depth_wave` @2, `lift`→`charge`, `impact`→`shockwave`, `afterglow`→`afterglow_embers` | The field fell exactly down the S3/S4 seam: S4 built ten programs and the host, S3 built the Look table, and neither owned the line that connects them. As shipped by the teams, `frame.led_program` was permanently `"breathe"` — the ceiling had ten programs and the Director never cast one of them. Mover and laser rings stay byte-identical to v2.1. `strobe_wall` is deliberately in **no** auto ring: strobe scarcity is the house grammar, so it remains a manual/berserk word. |
| 24 | R6 / S4: `LedShow._apply_ceremony` scales its buffer by `room_dim` | **The buffer multiply was removed. `room_dim` reaches the ceiling exactly once, through the published `grand_master`** | The Director folds `room_dim` into `grand_master`, and `EffectRunner` applies `grand_master` to every LED pixel via `set_output_gain`. Multiplying again in the host squared the trench on the ceiling — 0.218 became 0.047 — while the movers, which ride the master once, sat at 0.218. One room, two different trenches. `room_dim` is still read in the host as the gasp signal and the ambient-floor gate; `tests/test_led_programs.py` group 8 now asserts the buffer is **not** pre-dimmed, so the multiply cannot come back quietly. |
| 25 | SONGBRAIN §8: `eval_show` drop-hit timing target "≤ 30 ms known / **≤ 120 ms unknown**" | **≤ 30 ms locked is a HARD gate; the unknown-mode number is measured and reported, not gated** | Unknown mode is v2 with `timeline_conf = 0`, so its drop instant is whatever the v2 heuristic detector produced — and R1/R5 measured that detector firing 3–10 s after the slam (P 0.18 / R 0.33). A 120 ms hard gate on it could only be met by a detector nobody has built, so as a gate it would fail every night for a reason `eval_show` neither owns nor can fix. It is reported instead as the baseline the anticipation advantage is measured *against*, which is the number the contract actually wants. `--strict` promotes every soft target if a later gate wants them hard. |
| 26 | SONGBRAIN §8: the sim gains groups "sync", "ceiling realism" and "timeline" | **`tests/test_show_sim.py` groups 10 (timeline) and 11 (ceiling realism) DELEGATE to `tests/test_timeline.py` and `tests/test_led_programs.py` rather than restating their assertions; "sync" stayed in `tests/test_sync.py`** | Two copies of an assertion is one copy that rots. Group 10 imports test_timeline and runs its six group bodies through an adapter that forwards every check, so editing the standalone harness edits the sim; group 11 reuses test_led_programs' own hull/crest/edge helpers so the two scripts cannot disagree about what a "crest" is. Group 11 runs R6's five room-visible gates (palette hull, depth under both `booth_at_strip0` wirings, 20-vs-72 fps invariance, the 10 Hz rule measured on the wire, no black while loud); the full 550-run program × palette × profile matrix stays in the dedicated script, which is where a 40-second pre-gig check should leave it. `test_sync.py` is a synthetic click-track harness with its own rig and nothing to gain from the move. Teeth verified: moving the trench from 16 to 12 bars fails group 10; one out-of-palette pixel fails group 11 on 11 palettes. |
| 27 | S5: the gasp reaches the surfaces as `frame.moment == "gasp"` (branches in `dmx/mover_programs._moment_sync`, `dmx/laser.LaserCue._overlay`, `effects/triangle._room_overlays`) | **The Director never publishes `moment = "gasp"`. The gasp is delivered by `grand_master == 0`, and those branches are dead code** | Byte-verified on all four surfaces in the wave-2 ceremony smoke: on the gasp frame the mover dimmers, the laser CH1, the ceiling buffer and the triangle are all zero, through the master alone. The branches are harmless — they cannot fire — but they *read* as the mechanism, which is worse than absent. Either publish the moment or delete them: a wave-3 decision, deliberately not made under a gate. |
| 28 | S5 / SONGBRAIN §5: "the Director publishes remaining budget", consumed by the surfaces as `frame.strobe_budget_left` | **`ShowFrame` has no `strobe_budget_left` field; S3 never published it. Every consumer reads it through `getattr(..., -1.0)` and falls back to its own per-song meter** | The fallback is by design, not by accident: the fixture caps are structural and each surface already meters its own strobe seconds per song, so the budget holds with or without the published number. What is genuinely missing is the *shared* budget — three surfaces can each spend the full allowance independently. Recorded rather than fixed because publishing the field is an S3 change and the local meters are the safety-relevant half. `eval_show.py` measures the room's total strobe seconds against the plan's budget, so the gap is now visible in a number. **CLOSED in the v3 close-out — see #32.** |
| 29 | SONGBRAIN §3/§5: one set of ceremony stage constants | **`config.py` carries them TWICE — S5's block (`CEREMONY_TRENCH_BARS`/`CEREMONY_STRIP2_BARS`/`CEREMONY_CONVERGE_BARS`/`CEREMONY_BLINK_BARS`, ~line 609) and S3's (`CEREMONY_TRENCH_BARS`/`CEREMONY_STRIP_BARS`/…, ~line 757). The Director reads `CEREMONY_STRIP_BARS`; the movers and lasers read `CEREMONY_STRIP2_BARS`** | The duplicated names hold identical values, so the later definition wins harmlessly. The **differently named** strip constant is the hazard: today both are 8.0 and the room agrees, but change one and the Director strips a layer at a bar count the surfaces have never heard of — silently, with no error anywhere. Squash to one block in the integration pass; until then, edit both. |
| 30 | SONGBRAIN §2/§3: plans carry ceremony levels 0–3, and a locked song drives the room | **Today's artifacts license almost no ceremony, and `songbrain/db.npz` does not exist yet, so the live show is exactly v2 until the J3 data job lands** | Measured on the shipped artifacts: 27 show plans, of which exactly one carries a level-3 drop with `gasp_planned` — and its `party_pop` vibe caps ceremonies at 2, so nothing in `training_data/` runs a full trench today. The cause is upstream (wave 1's gate: the vibe centroids were fitted on 27 of 293 songs and on pre-regrid half-time grids, so 266 of 293 songs classify as `default`). Every ceremony path is nevertheless proven end to end — by `tests/test_timeline.py` on synthetic artifacts, and by the wave-2 ceremony smoke on real ones with only the vibe tag flipped. Without `db.npz` SongLock warns once at startup and the timeline layer stays inert, which is the designed fallback, not a failure. |
| 31 | SONGBRAIN §4: `DEFAULT_EFFECT = "show"` lands with the LED work (wave 2) | **The flip was held to the wave-3 evals gate, and `tests/test_led_programs.py` group 1 asserted `auto_pilot` until then** | Wave 2 shipped the ceiling, but nothing had yet driven it over real songs. The assertion was a deliberate tripwire so the default could not drift in ahead of the evidence, and it was flipped — with `eval_show.py` and the full suite green on the same machine run — by the gate that owns it. `auto_pilot` and the numbered effects remain manual options; `A` still selects the legacy ceiling, `S` the new one. |
| 32 | Deviation 28 accepted "no shared strobe budget"; the punch list demanded `frame.strobe_budget_left` with surfaces reporting or the Director estimating — "pick the cleanest honest design" | **The Director ESTIMATES: it bills wall seconds over the union of the windows in which the frames it publishes LICENSE a strobe — drop envelope `hit`+`burst` (drop_slam's chase, drop_burst's first-bar gate, shockwave's gate, the berserk overlay), the halftime sustain plateau (drop_slam strobes the whole dnb/dubstep plateau), a committed build's final bar, the ceremony's last half-bar. Metered per LOCKED song against the plan's `strobe_budget_s` (else the profile's); unlocked publishes `-1.0` (no song identity ⇒ the surfaces' local per-song meters remain the cap, exactly v2). Published `strobe_budget_left` holds ONE BAR in reserve; movers, lasers and the LED `_gate` all SOFT-STOP at ≤ 0 — a strobe already running finishes its bar, nothing new starts** | Surfaces *reporting* consumption was rejected: the DMX thread, the LED host and the eval rig would each need a Director back-channel, and the eval's byte-capture rig (the thing the hard gate trusts) has none — a design the gate cannot measure is not enforceable. The estimate is honest because it is an upper bound built from the same frames the surfaces obey, concurrent surfaces bill once (the budget is the ROOM's number, the same union `eval_show` measures), and the one-bar reserve is exactly the soft stop's worst-case overshoot, so the measured total stays inside the budget. `eval_show`'s "strobe inside budget" gate is hard again. The laser cue's local meter also resets on cue activation now (mirroring the movers): keyed on `song_id` alone it never reset while unlocked — `song_id None` reads back as `""`, the class default — so a handful of unlocked drops silenced the gate strobe for the rest of the night. |
| 33 | SONGBRAIN §3: continuity guard = "reject discontinuous jumps unless ≥ 2.5× votes + 3 confirms; **degrade confidence inside offline-computed self-similar repeat regions**" | **The first half is built (`songbrain/songlock.py`: same-song discontinuous jumps need `JUMP_V_MULT = 2.5×` the vote floor AND `N_CONFIRM_JUMP = 3` CONSECUTIVE confirms — a consistent match clears a same-song jump hypothesis; different-song rivals keep the ordinary 2). The second half is NOT: no self-similarity field exists in any artifact** | Degrading confidence inside repeat regions needs an offline self-similarity analysis that `songbrain/analyze.py` does not produce and `schema.py` does not carry; adding it means re-analysing the library and a schema bump — a data job, not a close-out patch. The vote/confirm escalation is the operative half (the wrong-repeat lock cannot be adopted on ordinary evidence), and `tests/test_songlock.py` gates it. If wrong-repeat locks still show up in the field, the repeat-region term is the next tool, and this row is where to find that decision. |
| 34 | Deviation 30: "`songbrain/db.npz` does not exist yet, so the live show is exactly v2 until the J3 data job lands" | **Historical. J3 landed: `db.npz` covers the library (345 songs), 361 sessions carry `songbrain.json` + `showplan.json`, and the plans license real ceremonies (101 level-3 drops, 94 planned gasps)** | Recorded so nobody reads deviation 30 as a reachability argument any more — several v3 review findings were triaged against it after it had gone stale. The timeline layer is live with shipped defaults; a song the index knows but the sessions don't compiles to an inert model and publishes `timeline_conf = 0` (the Director guards this explicitly now), so the honest-fallback doctrine holds either way. |

### 11.2 v4 (CHOREOGRAPHY.md §8) — TEAM A, Director core (drop arcs / variety)

Same rule: the code is right, this is the record. Contract: CHOREOGRAPHY §8.3
+ §8.4 (Director side); annexes RC-droparch and RD-variety are normative.

| # | Contract / annex said | As built | Why |
|---|---|---|---|
| 35 | RC rec 1: the six ShowFrame arc fields publish "inside drop_phase=='sustain' (and spanning burst->sustain)"; RC rec 4 promotes unknown-song drops | **Arc fields go live only on (a) a plan-scheduled slam, (b) a BIG DROP, (c) the heuristic promotion itself. A plain reactive/manual drop keeps `drop_arc == ''` with every field at its frozen default through its whole v2 envelope** | Reconciles rec 1's identity clause with rec 4: the sim's v4 identity gate (group 13, `_audit_unlocked`) demands the unlocked quiet drop stay field-for-field v2, while the promotion is explicitly "re-enter sustain at 0.6 **with the arc running**" — so the arc arrives with the promotion, never at the latch. `drop_arc` is the single key the whole layer hangs off. |
| 36 | 8.3: "big_room GAINS sustain_level 0.7 (data contradicts its v2 shape)" | **`drop_sustain_level = 0.7` with `sustain_locked_only = True`: the plateau holds only against a KNOWN section end (a locked, scheduled slam). An unlocked big_room-guessed drop keeps the exact v2 envelope and relies on the promotion** | 8.3's own auto-extend line reads "locked = artifact section end (exists)"; an unconditional 0.7 made every unlocked 124-132 BPM reactive drop insert a sustain blip, breaking the unknown-song fallback identity the sim enforces. The corpus argument (med 18, p90 40 bars) is about real drop sections, i.e. the locked case; unlocked loud drops still get their plateau via the promotion. |
| 37 | RC rec 2: vibe defaults "dubstep->D, house->E, big_room->B/A, dnb->A/C, party_pop->A, tech_house->none"; rec 3: "never the same arc twice consecutively" | **`arc_cycle` per profile, always >= 2 entries when non-empty: dubstep (wub, strobe), house_melodic (soft, canopy), party_pop (chase, strobe), default (chase, strobe); big_room (strobe, chase) and dnb (chase, canopy) as written** | A single-arc default cannot satisfy never-twice on multi-drop songs (dubstep averages 3.04 drops). Alternates chosen inside the genre's grammar: strobe for dubstep (the 10 s budget carries it), canopy for house (the no-strobe arc). RC names no default-vibe arc; chase/strobe is the judgment call — the unknown-song drop is the one rec 4's promotion exists to save and it needs an arc to ride. |
| 38 | RC rec 3: the last drop gets "escalation 2 + the 'everything' block as its final cell" | **`drop_escalation` publishes 3 during the finale drop's LAST 8-bar cell (plan `finale: true`), 0..2 everywhere else** | The frame needed one word for "this is the everything cell" and a fourth escalation value is exactly that word — no new field, and every consumer that clamps at 2 renders escalation 2, which is the safe degradation. |
| 39 | RC rec 3: escalation "clamped by remaining strobe budget, ceremony_cap and night_arc" (no numbers) | **Runtime clamps at arc assignment: `strobe_budget_left == 0` means escalation <= 1; `night_arc < 0.3` means escalation <= 1; the plan already clamps by ceremony_cap via `min(k, 2)`** | The annex names the clamps but not their shapes; these are the minimal monotone ones (a depleted budget or a warm-up room can only lower the ladder). Tune from real nights, don't sweep on no data. |
| 40 | RC rec 4: promotion "if loud is still >= 0.55 when the 8 s tail would end" | **The promotion window is the tail's last 10% (age in [burst + 0.9*tail, burst + tail))** | "When the tail would end" needs a finite window to be checkable at 100 Hz without racing the envelope into `none`; the last tenth of the tail is the moment the room is visibly dying, which is what the promotion exists to catch. |
| 41 | RC rec 6: trench-from-sustain — "blocks stop switching, the arc strips one layer per 4 bars" | **The Director freezes the whole block clock (drop_bar/drop_block/drop_fill hold) while a ceremony stage runs over a live sustain; the per-4-bar layer strip is the surfaces' render of drop_ceremony + bars_to_drop over a frozen arc** | The Director publishes state, not gestures; a frozen clock is the one signal every surface needs to stop switching, and the ceremony fields they already obey say how deep the strip is. Abort exits through the single existing room_dim ease — the one exit both machines share (RC risk: "reuse the abort ease"). |
| 42 | RC rec 7a: re-slam for "score tier 'high' or a locked next-song drop" >= 8 bars into a sustain | **Only plan-SCHEDULED slams may re-slam, gated on the drop's `confidence == "high"` (plan key, falling back to the songbrain drop's tier at the same beat); every other plan re-fire into a live envelope (drop_env > 0.3) becomes a 1-bar `moment == "re_hit"` accent; analyzer echoes keep their existing suppression untouched** | The live analyzer publishes no score tier, so the heuristic path cannot qualify — exactly the double-fire hole RC's own risk list says to keep closed. RD R2c's re-hit is the demotion for everything that does not qualify. |
| 43 | 8.3 / RC rec 7b: "SongLock song-switch mid-sustain = SWITCH arrival, not tail" | **Implemented (arc running: plateau rides on under the loudness-hold, block clock bumps to the next cell); `tests/test_timeline.py` group 8b was AMENDED — its v3 assertion ("the plateau ends when song B locks") is superseded by §8.3** | §8 amends §1-7 where stated, and this is stated verbatim. Without an arc the v3 clamp holds unchanged, so the fallback identity survives. The loudness-hold ends the ridden plateau within ~1.5 s of the DJ actually pulling the energy — the same protection the old clamp bought, without killing a riding blend. |
| 44 | Sim group 4 asserted the v2 sequence `hit->burst->tail->none` with monotone env on its (loud) timeline | **`tests/test_show_sim.py` group 4 AMENDED: the promoted sequence `hit->burst->tail->sustain->tail->none` is equally in contract, and the single sanctioned env rise is the tail->sustain promotion step** | The sim's own timeline holds mag 700 after the drop — loud >= 0.55 when the tail ends — so §8.3's promotion MUST fire there; the old assertion described the very "drop dies at 11 s" behaviour v4 exists to remove. A quiet aftermath still renders the exact v2 sequence, and group 13's `_audit_unlocked` gates that side. |
| 45 | RD R5: "wire the casting" (cast + opening_look) | **Rings intersect the cast with a seed-rotated order (fallback to the full ring when the intersection < 2, unlocked = v2 rings verbatim); `opening_look` applies only within the song's first 32 beats and only from a steady/idle look** | A mid-song relock or a structural look must not be yanked by a casting hint; the opening look is an OPENING statement. |
| 46 | RD R4: Director moment fallback "fired >= planned" | **8 bars of groove/peak with no moment fired injects call_response / room_wave (alternating), priced by the novelty budget at base 6 per 10 min scaled by night arc; locked path only (moments are beat-indexed against the plan grid)** | The pricing keeps the injection from out-shouting planned moments on dense plans; `_fire_moment`'s spacing + afterglow discipline still gate every injection, so a drop tail is never talked over. |
| 47 | 8.4 R7: energy-adaptive floors (dim floor 0.22 + 0.35*loud, motion_scale >= 0.7 in peak) | **Shipped as `show/profiles.py::dim_floor()` / `motion_scale_for()` — Director-side hooks; the surfaces consume them** | The Director cannot reach a fixture dimmer; publishing the numbers as one shared pair of functions keeps R7's constants in exactly one place for every surface team. |
| 48 | RD R2b: "minimum program run of 1 phrase" | **Enforced for steady-family look swaps (groove <-> peak) on top of LOOK_MIN_S; ring steps already rotate on whole phrases by construction; structural looks keep their §11 deviation-15 exits** | A one-phrase floor on structural exits would re-introduce the parked-breakdown failure deviation 15 exists to prevent. |
| 49 | BUSKING §1.8 "per-surface dims folded into finalize()/gain paths exactly like grand master"; §1.7 held pose; §1.9 SPEED/STROBE-RATE; §1.3 momentary carriers | **v4 review closure — the render half now exists. `dim_movers`/`dim_lasers` fold multiplicatively into the SAME master `DMXShow._render_frame` already passes to `h.finalize()` / `las.set_gate()` (ceiling was already live via `EffectRunner`); the pinned pose and the held STROBE / BLINDER / SWEEP-L/R / CANOPY / APRON render in one place, `DMXShow._busk_overlay` — over the program's output, under `finalize()`, so the slew clamp, apron enforcement, per-surface dims and master/panic all still bind; `strobe_rate` folds into both surfaces' `_strobe_grant` (authored rates only, caps untouched) and `motion_scale` into the movers' `_mscale` (profile clamps kept). Sweeps/canopy/pose land on the movers only; the lasers' busk voice is the dim/gate (they have no dimmer, so below the emission threshold = off, exactly the grand-master semantics); the LED ceiling's busk voice remains `dim_ceiling`** | Before this, every one of these controls was published, echoed on both surfaces (APC LEDs + dashboard read-back) and rendered by NOTHING — an operator pulling the MOVERS fader to 0 got a confirmed 0 on every surface and full output on the wire. One overlay site under finalize() means no new path can escape a structural gate, and the frozen defaults are byte-identical (test_show_sim group 17 gates it). |
| 50 | BUSKING §1.3 keepalive contract ("clients ping at BUSK_KEEPALIVE_HZ while held"); RE-apc-mk2 belt-and-braces (bridge release + Director dead-man) | **The APC bridge now re-pings every held momentary at BUSK_KEEPALIVE_HZ from `tick()` — before this it dispatched the press exactly once and the Director's 500 ms dead-man released every hardware hold mid-press while both surfaces kept painting HELD. The wire gained an optional `press` flag: True = the operator's press edge, False = keepalive, absent = legacy (fresh-is-a-press, unchanged). A keepalive that races the dead-man re-establishes the carrier but NEVER re-fires the press-edge actions (BIG DROP, the gasp arm); both shipped clients (dashboard, bridge) mark their pings, and REST carries it as `/show/flash/{name}/1?press=0`** | The keepalive is the mechanism, not an optimisation — a non-pinging client defeats the dead-man's purpose and creates the exact split brain RE risk 5 warns about. The press flag closes the other half: without it, the ping that revives a dead-manned DROP hold was indistinguishable from a second press, and fired a second +16-bar escalation the operator never asked for (test_busk group 10, test_apc_bridge group 15). |
| 51 | RD R2c / deviation 42: the demoted plan re-fire is a "1-bar re-hit ACCENT (surfaces: snap + white pop on `moment == "re_hit"`)" | **The accent now renders: movers pop to full white on the accent's first beat and decay across its bar (`_fx`), the lasers answer with a first-beat size pop (`_overlay`), the triangle carries the white flash; all self-expire with the bar. The LED ceiling still does not read `moment` (unchanged; the room's pop reads through the other three surfaces + the abort ease)** | `_rehit()` consumes a real plan drop and tears down a ceremony that may have been building 16 bars; publishing a moment no surface knew made that instant render as NOTHING — a 16-bar strip-down resolving into a hole. eval_show already credits the conversion as fired (wave-1 A1), which is exactly why the gap was invisible to the gate (test_surfaces_v3 group 15). |
| 52 | CHOREOGRAPHY 8.6: apron "dwell <= 2 bars auto-lift" (structural caps: dim <= 0.4, strobe 0, prism off) | **`MovingHead._apron_enforce` auto-lift reworked: the lift targets the SHALLOW (crowd-safe) zone edge derived from the tilt calibration (invert + arc direction), never the "nearest" edge; on dwell expiry it GLIDES there inside the frame slew budget, continuing from the wire's own slew memory so a program that re-commands the pose every frame still gets lifted (it then parks capped at the boundary); the in-zone caps bind on EVERY in-zone wire frame, the lift glide included. The flag-off case keeps the immediate lift (now also to the shallow edge): with the feature off, "no in-zone frame on the wire" outranks the slew nicety** | The old lift picked the nearest edge — past mid-zone, with the shipped inversion, that is the DEEP edge, so the safety lift aimed the beam further down than the wash it was ending; it also returned before the cap block (dimmer/strobe/prism restored at an in-zone-boundary aim) and wrote raw ~4x the slew budget. Dwell expiry may end the wash; it may never hand an in-zone beam its dimmer back (test_surfaces_v3 group 11). |
| 53 | Scissor-hero amendment (§11.2 #35ff wave-3): "duration authority is the moment clock (`_moment_until`)" | **`ShowFrame` now publishes `moment_until` (0 while no moment runs) and the mover surface's `_moment_sync` honours it as the duration authority, falling back to its bpm-derived `_MOMENT_BARS` table only when the field is absent. The gasp keeps its own one-beat window; unknown names still render neutral** | The mover surface privately recomputed the hero window from `frame.bpm`, which legitimately sits an octave off the Director's octave-reconciled `_tl_period` (locked song, grid not vouched, double-time live lock) — the supporting cast unfroze 4+ bars before the blades stopped leading, breaking the RB M3 freeze and the one-fast-voice law. Publishing the clock the Director already keeps is the zero-drift fix (test_surfaces_v3 group 15). |
| 54 | BUSKING §3 / deviation 32's honesty rule: the strobe budget is "an upper bound built from the same frames the surfaces obey" | **Strobe-class holds (STROBE, BLINDER) still bill the room budget every held tick (unchanged), and now the render obeys the same meter: `_busk_overlay` refuses both once `strobe_budget_left` hits the soft stop, exactly where the surfaces' `_strobe_grant` stops the auto strobes** | Before the render half existed the pads were pure billing — a 5 s hold produced nothing and silently spent the budget the drop's FILL bar needed. With the render wired the billing is honest again in both directions: held = rendered = billed, exhausted = neither (test_show_sim group 17). |

### 11.3 v4 (CHOREOGRAPHY.md §8.5) — TEAM C, laser moments (annex RB-laser)

Same rule: the code is right, this is the record. Contract: CHOREOGRAPHY §8.5;
annex RB-laser's recipes are channel-exact and normative. Suites gating this
slice: sim groups 14/15/16, test_sync, test_surfaces_v3 group 3.

| # | Contract / annex said | As built | Why |
|---|---|---|---|
| 49 | RB M1: "at slam t=0: y snaps to 1.00 with drop_burst's white wall" | **The hit keeps the v2 wall exactly (y 0.85, x 0.5/0.75 per variant); only the SHEET's own y is the moment's motion** | §8.3 freezes IMPACT as "byte-identical hit/burst" and the sim's identity gates enforce it; the ceiling-of-light leap from 0.25 to the wall reads identically with the wall where v2 put it. |
| 50 | RB M10: pillars rise y 0.40 → 0.75 | **0.55 → 0.75** | RB's own risks set the interim rule for unmeasured rotated statements — size ≤ 0.35 AND y ≥ 0.55 — and sim group 15 enforces it structurally. The bench `extent` session can buy the deeper start back by replacing the interim caps with measured half-spans. |
| 51 | RB risks: "until measured, rotated statements cap at size 0.35 and y >= 0.55" vs M5's cone at size up to 0.95, spinning | **The EXTENT RULE has two regimes: field-verified fan/flat/dot selects (and bench-tagged patterns) ride a proportional table (y_norm − half_span(dev)·size ≥ 0, `LASER_EXTENT_RULE`); everything else — including the LINE — takes the interim caps, enforced in every setter path AND at blit, with CH14 RAISED (never refused) and a min-size floor so the clamp can never crush a lit pattern into a zero-scan dot. The circle select ships a labelled guess tag (`geo:71`, rotation-invariant) routing the cone to the table** | The interim caps and the M5/M3 recipes contradict each other; the two-regime rule keeps both honest — the table still bounds the tagged cone (lowest ≥ y − 0.5·size), and the unmeasured wheel stays under RB's numbers. `cal_unlocked` (bench only) is the measuring hatch, same doctrine as the Y band. |
| 52 | RB M2: whips "every bar turnaround inside drop burst/sustain" | **Sustain bar turnarounds only — every 2nd bar at escalation 0, every bar at ≥ 1, never in a fill bar; burst is untouched** | Burst bar 1 is already the one sanctioned pile-on and the burst is one bar long; a whip there would double the only legal collision. All drop-window gestures key off the RC block fields, so `drop_arc == ''` renders the v3 drop byte-for-byte. |
| 53 | RB M9: stairs step "per half-beat via accent_due; halftime-aware" | **The ladder steps on the scheduled accent plus a latched half-beat midpoint, at FULL tempo, in fill bars only — and stairs OWNERSHIP LATCHES for the whole bar: movers turning fast mid-fill make the stairs yield DARK, never flip the statement lit, and the base look re-arrives through a 1-beat gap** | §8.3 fills are the double-time acknowledgment, so full rate is the fill's own grammar. The latch closed a real two-fast-voices hole sim group 14 caught against the live Drop Kit: falling through to the base look on a mover-snap frame IS a lit statement change. |
| 54 | RB M4/M2 + the pop schedule | **The beat_step pop/accent chain keeps ticking through whip-owned frames** | test_sync holds the laser accent to 100% of beats, and a skipped accent flips the halftime divider's parity; the sweep is that beat's acknowledgment, not a hole in the clock. |
| 55 | RB H3: pillars ≤ 1/night | **≤ `LASER_PILLARS_PER_NIGHT` per `LASER_NIGHT_S` via the DUTY ledger, with a 30 s REJOIN window: re-selection mid-moment rejoins the running hero on its original clock instead of burning a second slot** | A Director look flap (or the sim's double render) re-enters cues freely; without the rejoin the once-a-night gesture cut to the fallback halfway through and the night budget burned twice for one moment. |
| 56 | RB coordination law: "≤ 30% duty across the night", "lead in exactly 4 places" | **The `DUTY` ledger in dmx/laser.py: cues mark gestures/leads, `render_cue()` commits per frame; enforcement at gesture LAUNCH (`allow_gesture`, `LASER_SUPPORT_DUTY_MAX`) and hero arming (novelty budgets); `LEAD_SLOTS` is the closed 4-name set; `_movers_held()` reads mover snap flags AND lit motion above 0.55 arc/s off ctx.heads (the DMXShow frame order makes both visible to the cue)** | Metering the v2 statement grammar itself would fork the v2/v3 fallback identity — the ledger prices only the v4 gestures and leads, which is what RB's scarcity doctrine is about. Licensed 8.1 rakes carry no snap flag, so "held" must read speed too or whips pile onto chase arcs. |
| 57 | RB M11 / §8.3 SWITCH: "laser statement change" at block boundaries | **The SWITCH arrival inside a sustain is one beat of darkness + the SAME statement re-arriving yflip'd (the zero-motion jump cut); the plateau seams (burst→sustain, sustain→tail) take the same 1-beat CH1 gap while the channel STATE (pattern, size law) updates on the seam frame** | One fast voice: the movers re-pose exactly on those seams, so the laser's pattern change hides behind its own gap — and the wub size law never skips a frame, which test_surfaces_v3 group 3 pins byte-exact. |
| 58 | RB M1 gasp row: "at the gasp: dark (existing _ov_dark)" | **The sheet honours `_ov_dark` but the gasp is DELIVERED by `grand_master == 0` (deviation 27); the sheet's abort eases y home at one band per bar, monotone, and never engages unless ceremony ≥ 2 AND `timeline_conf` ≥ `LASER_SHEET_MIN_CONF` with the ≤ 2/hour budget free** | Deviation 27 already ruled the moment branch dead code; the abort is the annex's own design ("the exit is designed before the entrance"), and sim group 16 gates the descent's monotony, the abort's rate bound and the hour budget. |

### 11.4 v4.2 (CHOREOGRAPHY.md §9) — TEAM B, the binary grammar

Same rule: the code is right, this is the record. Contract: CHOREOGRAPHY §9
(user feedback 2026-08-18, normative; §1–8 bind except where §9 amends).
Suites gating this slice: sim group 18, test_surfaces_v3 groups 16–19,
test_led_programs group 13.

| # | Contract said | As built | Why |
|---|---|---|---|
| 59 | §9.4: "blocks may now schedule ONE full-room strobe bar (movers+ceiling+laser gate) per 16 bars within budget" | **Movers (chase-deck pattern f, all heads) + ceiling (the budgeted wall voice) join the odd block's fill bar; the laser CH1 gate does NOT join** | dmx/laser.py is outside this slice's owned surfaces, and its fill bar already belongs to M9 BEAM STAIRS with the ownership latch deviation 53 records — a gate strobe piled onto the movers' unison fill would be a second fast voice in exactly the frame the latch exists to protect. The laser's sanctioned pile-on stays burst bar 1. |
| 60 | §9.7: "eval_show: hit-variant distinctness column; ride gesture-family count" | **Not added — the 9.7 regression lives in sim group 18 (hit ring ≥ 3 distinct across 4 drops, opening-block rule, LED weight billing) and test_surfaces_v3 group 19 (variant distinctness, ride diversity across every deck)** | eval_show.py belongs to the eval slice (being reworked in a parallel v4.2 stream this same session); the scored columns should land with that stream against these same names rather than fork the harness from two sides at once. |
| 61 | §8.3's one-changed-dimension-per-switch vs §9.6's ride diversity (≥ 3 gesture families per 4 consecutive blocks) | **The deck tables author the diversity rule (scatter/down rows join every arc; E rotates ANALOG families — bloom/canopy/xmorph) and the one-dimension discipline yields on exactly those rows; arc E carries no binary cuts** | §9 is normative where it amends §8; a STROBE deck whose four blocks were all chase patterns is the "ride is always alternate-brightness beams" verdict verbatim. E stays soft because 9.1 is a flavour, not a mandate — hard cuts inside the house bloom would break the soft-drop grammar §5.3 still binds. |

### 11.5 v4.3 (BUSKING.md §5) — TEAM J, JAM map v2 + jam mode

Same rule: the code is right, this is the record. Contract: BUSKING §5 (the
user-ordered 2026-08-19 remap — the §1/RE frozen map is dead by user order;
map-parity tests REGENERATE from the one table, which is sanctioned).
Suites gating this slice: test_apc_bridge (regenerated groups 1/5/7/10/11/
13/14 + new 16), test_busk groups 11–13.

| # | Contract said | As built | Why |
|---|---|---|---|
| 62 | §5: pads dispatch through the frozen surfaces; apc/bridge.py not in this slice's owned files | **One line in `ApcBridge._keepalive` generalises the press-marking from `type == "momentary"` to `("momentary", "jam", "jam_fixture")`** | The keepalive-marks-press=False rule is the whole defence against the dead-man race, and the §5 tap/hold pads ride the same hold grammar: an unmarked jam keepalive that raced the dead-man would read as a fresh press and manufacture a phantom TAP (a flash the operator never played). Kept to one line; everything else in the bridge is untouched. |
| 63 | §5 r2: "crowd-dip (apron)" | **The pad dispatches the CHOREOGRAPHY 10.1 `crowd_dip` MOMENT (gated on `apron_available`), not a raw apron momentary** | The parallel 10.1 slice landed crowd_dip as a rendered, budget-priced moment with the tilt-floor double bind this session; a second raw-apron carrier under the same pad name would be two voices for one gesture. The pad refuses (dark) while the zone is uncalibrated, same as every apron path. |
| 64 | §5 r7: "ceiling wall (HOLD)" and r8: "strobe_wall (HOLD)" | **Both pads share the ONE carrier `led_strobe` (holds the `strobe_wall` LED program; billed at `LED_STROBE_WEIGHT`)** | They are the same gesture reached from two rows; two names for one voice is the split the busk block exists to prevent. Both pads light together while it is held, which is the truthful LED. |
| 65 | §5 r7 "chase A (tap-latch block)" vs §3/§5 "strobe-class = hold-only" | **Chase A is a ONE-BLOCK (8-bar) self-expiring moment (`strobe_chase`), never an open-ended latch; billed into the room strobe budget for exactly its window** | "Tap-latch block" and "hold-only + budget" can only coexist if the latch cannot outlive a block: the moment clock is the expiry, the budget union is the price, and a spent budget renders the held-low base with no runner. |
| 66 | §5.1: alt 7–8 "spend real budget … degraded never silenced" | **Alt 8 spends `jam_slam` (novelty ring) and refuses when `strobe_budget_left == 0`; alt 7 spends `jam_room`; degradation steps 8→7→6, and a degraded altitude keeps its line-wide flash but does NOT fire the alt-6 laser pop** | A budget-degraded room hit that borrowed a different room voice (triple_pop) would spend the moment slot the budget just refused — the flash is the honest degrade. |
| 67 | §5: "solo-hold … the show dims 0.3 around it" | **Movers dim per-head in `_fx` (the soloed head never pays); ceiling+lasers dim through the published per-surface dims; `grand_master`/`room_dim` untouched** | Folding 0.3 into the master would dim the soloed head too — the one head the gesture exists to keep lit. Per-head + per-surface is the only composition that renders the sentence as written. |
| 68 | §5.1: "jam pads pulse on-beat while an echo runs (LED feedback)" | **Rendered as `LED_HELD` (0x99 pulse 1/4) on the whole jam row via `pad_led_state`, and the dashboard's `st-held` pulse class** | "Through the existing busk LED grammar" verbatim: the APC's hardware pulse is device-clocked (1/4 note at its own tempo), not sample-accurate on-beat — the same approximation every held pad already shows. No new wire state, no leds.py change. |
| 69 | §5 map: strobe_front / strobe_gate / strobe_bar / fan_wipe / white_pop voices | **Published + budget-metered from day one; rendered where owned surfaces reach (strobe_front/strobe_bar as ≤10 Hz dim-gated squares in mover `_fx`; strobe_gate, fan_wipe, white_pop publish and render neutral until dmx/laser.py + effects grow the voices — RB2 names them)** | House doctrine ("the row is safe to publish in full before the voices land"; a missing gesture, never a wrong one). dmx/laser.py and the LED gesture set are outside this slice's owned files. |

### 11.6 v4.4 (docs/research/RB2-laser) — laser vocabulary v2 (the real-night feedback pass)

Same rule: the code is right, this is the record. Contract: RB2-laser
(channel recipes / ring prescriptions / keep-retire list — normative) +
CHOREOGRAPHY §4 as amended (the amendment is USER-SANCTIONED, 2026-08-19:
"rainbow gradient lines, fast fans" — it supersedes the v2 rainbow ban
exactly as far as §4 now says, and no further). Suites gating this slice:
test_show_sim groups 5/13/15/16/17, test_surfaces_v3, test_led_programs
group 14, test_apc_bridge group 1.

| # | Contract said | As built | Why |
|---|---|---|---|
| 70 | §4 v2: "rainbow-7 exists ONLY inside the 0.5 s drop hit" (the color ban) | **AMENDED per user order: 8/16/32-seg banks + FORWARD flow licensed in `gradient_line`, `mirror_cross` phrase-B and `drop_burst`'s burst; ≤ 2 gradient cues per ring; ONE-MOVING-DIMENSION; flow tiered by section (0.06–0.14 groove/deep, 0.25–0.30 peak, 0.90 burst only); rainbow-7 still drop-hit-only** | The user explicitly ordered the standard looks (rainbow-gradient line, fast fans); the license ships WITH its guards because pros run color chases at selected moments, not as wallpaper — if tuning ever strips the guards, the old ban was better than the unguarded license (RB2 risks). |
| 71 | RB2 summary: "a 14-cue shipped registry" | **15 names ship (off + 6 keepers + 3 internal upgrades + 5 new)** | RB2's own recommendation lists them: 5 new + 3 changed + 6 kept + off + the ring-less heroes; the summary's arithmetic under-counted by one. Names, not the count, are the contract — every v2/v4 name is stable so dashboard chips and busking pads survive. |
| 72 | RB2 rec 2 (beat_step): "internals replaced" | **Carrier geo 0.50 → edge 51 fan; 8 rotation steps → 4 mirrored (x, angle) pose marks; pop +12 % → +18 %; pose steps DEFER while the movers are the fast voice** | The x-mark walk makes the per-bar step a (tiny) CH13 statement change, which the one-fast-voice audit rightly flags against a snapping mover — deferring the step (never skipping the walk order) keeps the law without giving up the pose grammar. geo 0.50 (byte 127) is retired as a carrier; its `_EXTENT_FANLIKE` tag stays because it is still verified-rendered. |
| 73 | RB2 optional: "DropBurst tail reads frame.laser_cue and renders the afterglow member's look" | **NOT shipped this wave; the tail still renders the beat_step look** | RB2's own risk list forbids shipping it in the same wave as the afterglow ring change (two moving pieces on one seam = unattributable regressions). The afterglow ring rotation alone kills the dominant share of "always beat_step". |
| 74 | Deviation #69: "strobe_gate, fan_wipe, white_pop render neutral until dmx/laser.py + effects grow the voices" | **CLOSED. strobe_gate = a held CH1 gate over the active cue's emission, billed through the cue's `_strobe_grant` (the one strobe path); fan_wipe = the 1-beat FLYOVER one-shot over any cue, walking the one-fast-voice + duty gates; white_pop = one clean white ceiling pop in `LedShow._white_pop` (blink-width full white, eased out inside its beat, convex toward the hull's white vertex)** | RB2 named the voices; each renders in its surface's own grammar (single-path strobe billing, whip-gated fast gestures, ceremony-blink white) so the busk layer stays a layer, not a second show. |
| 75 | RB2 C8: "burst color alternates by drop_count parity SEG8 ↔ SEG16" | **Alternation is licensed by `drop_arc != ''` (like the whole M7 variant ring); arc-less drops always burst SEG8** | The drop_arc=='' byte-identity gate is a shipped invariant (8.3, sim-enforced); an unlicensed parity flip would break it for every pre-arc frame. |
| 76 | RB2 busking hooks: "one-shot pad → matrix_pop yflip-cut" | **Not a pad this wave; matrix_pop yflip-cuts on every accent by itself and is reachable as the afterglow ring member + the r3 DOTS latch's sibling** | The r3 row is full (6 function columns, frozen grammar) and the map grew by user order only as far as re-pointing the two latches (gradient_line, dot_scan); a new column is a map change the user has not ordered. |
| 77 | RB2 rec 2 ring shares ("beat_step falls to ~20 % of peak") × v4 casting (RD R5: rings intersect the locked song's cast) | **Laser cast widened 3 → 5 names (`songbrain/plan.py`; all showplans recompiled against the 15-name registry) and the LASER rings keep a cast only at ≥ 3 intersection members (`_cast_ring` min_keep), else the full ring; movers/leds keep the v4.1 threshold** | The v4.3 laser gate audited the DEFAULT locked experience (the v4 lesson): every on-disk showplan predated RB2, so groove's cast intersection filtered dot_scan/gradient_line out of the ring entirely, and after a bare recompile a 2-member peak intersection handed beat_step 50 % of whole songs — 44 % of peak+afterglow over the gate's 3-song mini-night vs 13 % with the width + floor (gate ≤ 30 %). A ring must stay a rotation, not a coin flip. |
