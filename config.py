"""
config.py — All user-tunable settings live here.

Edit WLED_IP to match your ESP32, verify LEDS_PER_STRIP/NUM_STRIPS, then run
`python soundserver.py`.
"""

# ── WLED target ───────────────────────────────────────────────────────
WLED_IP = "192.168.0.104"        # <-- EDIT ME: IP of your ESP32 running WLED
WLED_UDP_PORT = 11988            # Must match WLED → AudioReactive → Port
WLED_HTTP_PORT = 80
WLED_REALTIME_UDP_PORT = 21324   # WLED realtime (DNRGB) — used for pixel streaming
REALTIME_TIMEOUT_S = 2           # WLED reverts to its own effects this long after last packet
DNRGB_TARGET_PACKETS = 4         # aim to split the strand into this many equal packets

# Realtime pixel transport: "ddp" (Distributed Display Protocol, port 4048)
# or "dnrgb" (WLED port 21324).
#
# Use DDP. A 1600-LED frame spans 4 UDP packets; DNRGB has no "frame complete"
# marker, so WLED renders whatever packets have arrived and the last packet
# (highest-index strips) consistently misses the show → those strips lag a
# frame behind (worse the higher the fps). DDP sets a PUSH flag on the final
# packet; WLED buffers the whole frame and renders it atomically on PUSH, so
# all strips update together. (Neither protocol raises raw throughput — this
# is about frame integrity, which is what actually fixes the tail-strip lag.)
OUTPUT_PROTOCOL = "ddp"
DDP_PORT = 4048                  # standard DDP port WLED listens on

# A 1600-LED frame is 4 UDP packets. Fired back-to-back they overrun the
# ESP32's WiFi RX buffer, which drops the LAST packet of the burst → the
# highest-index strips lag a frame behind. Spacing the packets by a few ms
# lets the ESP32 drain each before the next arrives, so the whole frame lands.
# Total send time = (packets-1) × gap; keep it well under the frame period
# (1/fps). Raise if tail strips still lag; 0 disables pacing.
REALTIME_PACKET_GAP_S = 0.003
# WS2812 needs ~30 µs per LED to bit-bang the data line, so 1600 LEDs caps
# physical refresh at ~20 fps. Sending faster than the ESP32 can render just
# causes mid-frame buffer overwrites — the tail strips (highest LED indices)
# lose updates because the render starts at LED 0. EFFECT_HTTP_FPS below
# matches this hardware ceiling.

# ── Strip layout ──────────────────────────────────────────────────────
# 8 horizontal strips, all driven from one ESP32, wired in sequence.
# Strip 0 = LEDs 0..199, Strip 1 = LEDs 200..399, etc.
# These ranges MUST match the segments configured inside WLED's LED Settings.
LEDS_PER_STRIP = 200
NUM_STRIPS = 8
TOTAL_LEDS = LEDS_PER_STRIP * NUM_STRIPS
SEGMENTS = [
    (i * LEDS_PER_STRIP, (i + 1) * LEDS_PER_STRIP)
    for i in range(NUM_STRIPS)
]
# Physical->frequency mapping (low at strip 0, high at strip 7):
#   Strip 0: sub-bass / bass
#   Strip 1: bass
#   Strip 2: low-mid
#   Strip 3: mid
#   Strip 4: upper-mid
#   Strip 5: presence
#   Strip 6: treble
#   Strip 7: air / high treble

# ── Triangle strip (second WLED device, over the DJ booth) ────────────
# A separate ESP running WLED, independent of the 8-strip ceiling rig at
# WLED_IP. It's a distinct shape (a triangle over the booth), so rather than
# pretend it's strip #9 wired in sequence it gets its OWN WLEDController and a
# dedicated renderer (effects/triangle.py) that paints it every frame from the
# same analyzed audio as the main effect — beat flashes, a pulse lapping the
# perimeter, build ramps, drop bursts — so it stays coherent with the ceiling
# whatever effect is selected (including wled_builtin). It reuses the shared
# realtime transport (OUTPUT_PROTOCOL / DDP_PORT / WLED_REALTIME_UDP_PORT) and
# WLED_HTTP_PORT, just aimed at TRIANGLE_WLED_IP.
# NOTE: not 192.168.0.101 — that IP is the Art-Net→DMX adapter (ARTNET_IP).
TRIANGLE_ENABLED = True
TRIANGLE_WLED_IP = "192.168.0.100"   # ESP running WLED for the booth triangle
TRIANGLE_LEDS = 1014                  # LEDs around the triangle perimeter

# ── Audio capture / analysis ──────────────────────────────────────────
SAMPLE_RATE = 44100
HOP_SIZE = 512                   # PyAudio frames_per_buffer; ~11.6 ms @ 44.1k
WIN_SIZE = 1024                  # aubio window size (2× hop recommended)
FFT_CHUNK = 4096                 # FFT window — 4096 → 10.77 Hz/bin so low
                                 # bands (40–200 Hz) actually contain bins.
                                 # Adds ~70 ms of analysis latency, fine for visuals.
FFT_BANDS = 16                   # WLED V2 protocol expects exactly 16
TARGET_FPS = 50                  # UDP packets/sec sent to WLED

# ── Audio source selection ───────────────────────────────────────────
# "system" = WASAPI loopback on this machine's default output (default —
#            you hear your own music and the LEDs react to it).
# "mic"    = WASAPI input on this machine's default microphone (use when
#            someone else is playing music — the mic picks up room audio).
# Toggleable at runtime via the dashboard SRC chip or the M key.
AUDIO_SOURCE = "system"

# ── Audio device watchdog ─────────────────────────────────────────────
# Restart capture if the WASAPI stream goes silent for this long (e.g.
# user plugs in a USB DAC and Windows redirects the default output).
AUDIO_SILENCE_RESTART_S = 2.5
AUDIO_DEVICE_POLL_S = 1.5        # how often to check if default device changed

# ── aubio BPM correction ──────────────────────────────────────────────
BPM_CONFIDENCE_THRESHOLD = 0.35  # ignore BPM readings below this confidence
BPM_DOUBLE_CONFIDENCE = 0.6      # only apply octave correction above this confidence
BPM_DOUBLING_THRESHOLD = 70.0    # if reported BPM < this, double it (half-time)
BPM_HALVING_THRESHOLD = 180.0    # if reported BPM > this, halve it (16th-note lock)
BPM_MEDIAN_WINDOW = 8            # rolling median size for smoothed BPM

# ── Aubio BPM tracker ────────────────────────────────────────────────
# Kept for BPM display. Onset detection now uses band-specific detectors
# below (see KICK_* and HAT_*), which are empirically tuned to this
# specific FFT layout where bar 2 follows kicks and the last 2 bars
# follow hats — observed directly from the dashboard.
AUBIO_SILENCE_DB = -40.0
AUBIO_TEMPO_THRESHOLD = 0.25

# ── Robust onset detection (raw log-magnitude spectral flux) ──────────
# Each detector watches a frequency range of the raw rfft output (NOT the
# post-AGC 16-band display values — AGC actively flattens loudness, which
# is exactly the wrong signal for onset detection: a loud kick raises the
# AGC scale and masks the next hit).
#
# Algorithm per frame, per detector:
#   1. Slice log1p(spectrum) by [freq_lo, freq_hi].
#   2. flux = sum over bins of max(0, log_spec[t] - log_spec[t-1]).
#      Per-bin half-wave rectification: a spike in any one bin contributes
#      even if neighbours are decaying. (The old band-averaged approach
#      could cancel an attack against a simultaneous decay.)
#   3. threshold = median(flux_history) + SENSITIVITY × MAD(flux_history),
#      clamped below by MIN_FLUX. Median+MAD is the robust analogue of
#      mean+std — a single loud beat can't inflate the threshold and mask
#      the next 1-2 hits the way the old mean×ratio scheme did.
#   4. Fire if flux > threshold and we're past the refractory window.
#
# Three detectors: kick (bass-drum range), snare (backbeat range), hat.
# Kick + snare both feed `is_beat` because some songs ride the backbeat
# (rock, hip-hop with claps) without a kick on every beat. Hat is
# excluded from `is_beat` — hats are typically 8th/16th notes, too fast
# to drive beat-locked visuals.
KICK_FREQ_LO = 30.0
KICK_FREQ_HI = 250.0
KICK_SENSITIVITY = 1.6      # threshold = median + SENSITIVITY × MAD
KICK_MIN_FLUX = 0.4         # absolute floor (log-domain, ~20 bins summed)
KICK_REFRACTORY_S = 0.09    # 90 ms — fast enough for d'n'b double-kicks

SNARE_FREQ_LO = 200.0
SNARE_FREQ_HI = 2500.0
SNARE_SENSITIVITY = 1.7
SNARE_MIN_FLUX = 1.5        # ~210 bins summed → higher floor
SNARE_REFRACTORY_S = 0.09

HAT_FREQ_LO = 4000.0
HAT_FREQ_HI = 16000.0
HAT_SENSITIVITY = 1.8
HAT_MIN_FLUX = 2.5          # ~1100 bins summed → higher floor
HAT_REFRACTORY_S = 0.04     # 40 ms — hats can roll fast (16th notes at 180 BPM)

# Rolling window for the median/MAD threshold. Shorter = adapts faster
# after silence and tempo changes; longer = more stable in steady music.
# 0.8 s ≈ 70 frames at the 86 Hz hop rate — enough for a robust median,
# short enough that a 1-second quiet passage doesn't keep the threshold
# stuck high.
ONSET_HISTORY_S = 0.8

# ── BeatClock (tempo induction + phase-locked beat grid) ──────────────
# The clock replaces aubio as the primary BPM/phase source (aubio still
# runs as a cross-check, shown on the dashboard). It autocorrelates an
# 8-second kick-weighted onset-envelope ring buffer, scores candidate
# tempos with a harmonic comb + continuity prior, then phase-locks a beat
# grid that real kick/snare onsets continuously nudge. Unlike raw onset
# detection, the clock *predicts*: it keeps the grid running through
# breakdowns and lets effects fire ON the beat instead of after it.
BEATCLOCK_WINDOW_S = 8.0          # envelope history for tempo induction
BEATCLOCK_REINDUCE_S = 0.5        # how often to re-run tempo induction
BEATCLOCK_BPM_MIN = 60.0
BEATCLOCK_BPM_MAX = 240.0
BEATCLOCK_PLL_GAIN = 0.25         # how hard a confident onset pulls phase
BEATCLOCK_CONTINUITY = 0.35       # 0..1 prior strength toward current tempo
BEATCLOCK_GRACE_S = 0.030         # real onset wins over grid-fill inside this
BEATCLOCK_MIN_CONFIDENCE = 0.20   # below this the grid won't emit beats

# Send-ahead compensation for scheduled (predicted) beats: UDP + ESP32
# render latency. Effects that fire on is_beat_scheduled land on the beat.
TRANSPORT_LATENCY_S = 0.030

# ── Structure tracker (build / drop / breakdown / steady) ─────────────
# Heuristic section state machine over slow band-energy trends. Drives
# is_drop / build_intensity / section in AudioState. Tuned for 4/4
# EDM/pop; degrades to "steady" elsewhere.
STRUCT_FAST_S = 0.5               # fast EMA horizon
STRUCT_SLOW_S = 8.0               # slow (baseline) EMA horizon
STRUCT_BUILD_MIN_S = 2.0          # sustained rise required to enter build
STRUCT_DROP_LOW_RATIO = 2.0       # low-band jump (vs breakdown level) = drop
STRUCT_BREAKDOWN_RATIO = 0.45     # loudness below this × baseline = breakdown
STRUCT_BUILD_HIGH_RATIO = 1.08    # high-band fast/slow ratio to enter a build
# NOTE: kick-gating / drought / lows-return drop heuristics were tried and
# reverted (2026-06-11) — still over/under-fired. The trained drop head
# (train_model.py, NN_DROP_* below) is the path forward; the simple energy
# heuristic above remains as the placeholder until it has enough labels.

# ── Strobe burst durations (drop effects) ─────────────────────────────
STROBE_DROP_BURST_S = 6.0         # strobe_drop's post-drop burst length
BUILD_STROBE_BURST_S = 8.0        # build_strobe's full drop sequence length

# ── AGC (automatic gain control) ──────────────────────────────────────
AGC_ENABLED = True
AGC_DECAY = 0.995                # how slowly the rolling-max fades
AGC_ATTACK = 0.1                 # how fast new peaks pull max up
AGC_TARGET = 128.0               # mid-scale target (0–255)
AGC_FLOOR = 1e-3                 # prevent div-by-zero
AGC_HISTORY_SECONDS = 2.0        # rolling normalization window

# ── Dashboard ─────────────────────────────────────────────────────────
DASHBOARD_PORT = 8765
DASHBOARD_HOST = "0.0.0.0"
DASHBOARD_WS_FPS = 30

# ── Default effect on startup ─────────────────────────────────────────
# "auto_pilot" is the leave-it-running show director: grooves rotate during
# steady sections, builds/drops/breakdowns hand over to the structure effects.
# Any single effect name works too (beat_flash, cascade, strobe_drop, ...);
# "wled_builtin" hands control to WLED's own audio-reactive effects.
DEFAULT_EFFECT = "auto_pilot"

# ── AutoPilot (structure-aware effect director) ──────────────────────
AUTOPILOT_ROTATE_S = 45.0        # rotate groove effects this often (steady)
AUTOPILOT_SILENCE_S = 3.0        # quiet this long = idle; resume = new song
AUTOPILOT_DROP_HOLD_S = 3.0      # stay on the arc effect this long post-drop

# ── Manual drop (the "D" button — go berserk on command) ──────────────
# When triggered, the EffectRunner overlays a berserk burst for this long
# regardless of the selected effect, then resumes. Also latches is_drop so
# the dashboard + drop-aware effects stay coherent.
BERSERK_DROP_S = 2.6

# ── Manual performance (jam) + pulse follower (stutter) ───────────────
NUM_PADS = 8                     # jam pads = QWERTYUI on the dashboard, 1/strip
PULSE_REFRACTORY_S = 0.03        # min gap between pulses → ~33 Hz detection cap.
                                 # Three ceilings: this refractory (33 Hz), the
                                 # 86 fps RMS envelope (reliable to ~30 Hz, hard
                                 # Nyquist 43 Hz), and the effect render rate
                                 # (72 fps shows ~36 distinct flashes/s). 33 Hz
                                 # covers fast 32nd rolls / buzz-stutters; faster
                                 # than that is a tone, not distinct pulses.
PULSE_RISE_RATIO = 1.3           # hop-RMS must jump this x above the previous
                                 # frame to count as a pulse (higher = pickier)

# Per-effect frame rate caps (Hz).
#
# With OUTPUT_PROTOCOL="ddp" each frame renders atomically (PUSH flag), so the
# tail-strip lag is gone and we can run fast: the 8 parallel GPIO outputs make
# WLED's show() ~6 ms, well over 100 fps of headroom. 50 fps for motion, 72 for
# strobe/manual (a clean ~12 Hz strobe wants ≥4 frames/cycle). If WLED's
# info-panel FPS ever stops matching these, lower DEFAULT_EFFECT_FPS.
# (Requires DDP — on plain DNRGB these rates reintroduce partial-frame lag.)
DEFAULT_EFFECT_FPS = 50
EFFECT_HTTP_FPS = {
    "auto_pilot": 50,
    "beat_flash": 50,
    "freq_bars": 50,
    "cascade": 50,
    "bass_kick": 50,
    "rainbow_rain": 50,
    "dual_pulse": 50,
    "note_fall": 50,
    "build_drop": 50,
    "drop_wave": 50,
    "strobe_drop": 72,           # clean fast strobes — atomic frames, no tearing
    "build_strobe": 72,
    "jam": 72,                   # manual performance pads (QWERTYUI) — snappy
    "stutter_pulse": 72,         # fast pulse follower
    "berserk_drop": 72,          # manual-drop overlay
}

# ── Neural beat engine (BeatNet) ──────────────────────────────────────
# Which onset engine the analyzer uses for is_kick / is_hat:
#   "spectralflux" — the hand-tuned SpectralFluxOnsetDetector triad (default,
#                    no training required, always available).
#   "nn"           — the trained BeatNet TCN (collect data with collector.py,
#                    train with train_model.py). Falls back to spectralflux
#                    automatically if torch or the model file is missing.
# The snare detector and aubio BPM tracker run in both modes. When a model
# is present it ALWAYS runs in shadow mode (kick_prob / hat_prob exposed on
# the dashboard for A/B comparison); BEAT_ENGINE only decides which engine
# drives is_kick / is_hat.
# "nn" earned its slot on 2026-06-10: trained on demucs drum-stem teacher
# labels (autolabel.py), it beat spectral flux on held-out songs — kick F1
# 0.85 vs 0.84, hat F1 0.92 vs 0.74 (eval_engines.py). Re-run that A/B after
# any retrain before keeping this setting.
BEAT_ENGINE = "nn"
NN_MODEL_PATH = "models/beatnet.pt"

# Decision thresholds + refractory for the NN's per-frame probabilities.
# None = inherit the validation-calibrated values baked into the checkpoint
# at train time (recommended).
NN_KICK_THRESHOLD = None
NN_HAT_THRESHOLD = None
NN_KICK_REFRACTORY_S = 0.09       # matches KICK_REFRACTORY_S
NN_HAT_REFRACTORY_S = 0.04        # matches HAT_REFRACTORY_S

# Trained drop head (train_model.py adds it automatically when drop labels
# exist in the library; ~100+ labeled drops needed before it's trustworthy).
# NN_DROP_THRESHOLD: None = the head's probability is exposed on the
# dashboard (NN D) but does NOT fire is_drop — the heuristic stays in
# charge. Set a value (e.g. 0.7) to let the net fire drops once it's earned
# trust; the calibrated value baked into the checkpoint is a starting point.
NN_DROP_THRESHOLD = None
NN_DROP_REFRACTORY_S = 8.0        # matches the heuristic's drop cooldown

# Log-mel feature front-end shared by the collector, trainer, and inference.
# These MUST be identical across all three or the model sees different inputs;
# they are also stamped into the checkpoint so inference can self-describe.
NN_N_MELS = 64
NN_MEL_FMIN = 30.0                # below the lowest kick fundamental
NN_MEL_FMAX = 17000.0             # above the top of the hat shimmer

# ── Training-data collector portal ────────────────────────────────────
COLLECTOR_PORT = 8770             # http://localhost:8770 — separate from the
                                  # main dashboard so both can run at once
COLLECTOR_HOST = "0.0.0.0"
COLLECTOR_WS_FPS = 30             # live meter refresh rate
TRAINING_DATA_DIR = "training_data"   # session library root
MODELS_DIR = "models"             # trained checkpoints land here
MUSIC_DIR = "music"               # fetch_songs.py downloads land here before
                                  # autolabel.py turns them into sessions

# ══════════════════════════════════════════════════════════════════════
# DMX / Art-Net rig: 12 moving heads + 2 lasers — an EDM light show
# ══════════════════════════════════════════════════════════════════════
# Off until you set ARTNET_IP and the patch below. The show runs alongside
# the LED effects in soundserver, reading the same analyzed audio; scenes are
# triggered as a cue list (dashboard MOVERS bar / Shift+digit keys) and modulate
# themselves from the ROBUST audio signals (build_intensity, section, band
# energy, the pulse follower, BeatClock only when confident) — not is_beat,
# since beat extraction is still unreliable.
DMX_ENABLED = True               # moving-head show runs inside soundserver
ARTNET_IP = "192.168.0.101"      # the ESP Art-Net→DMX adapter wired to the
                                 # fixtures (NOT the Pi/QLC+ at .107 — QLC+
                                 # just forwards to this adapter). Unicast here
                                 # keeps our Art-Net off the WLED ESP.
# Fallback if this IP is wrong: "192.168.0.255" (subnet broadcast) is proven to
# reach the adapter, but also sprays the WLED ESP — prefer the exact IP.
# NOTE: only ONE Art-Net source may drive the adapter at a time. Turn OFF QLC+'s
# Art-Net output (or close QLC+) before running soundserver.py / dmx_calibrate.py.
ARTNET_PORT = 6454               # standard Art-Net UDP port
DMX_FPS = 40                     # DMX refresh rate (DMX512 tops out ~44 Hz)

# ── Moving head: 120W white BEAM, 12-channel mode ─────────────────────
# Channel map (1-based, from the fixture doc):
#   1 pan  2 pan-fine  3 tilt  4 tilt-fine  5 speed  6 dimmer  7 strobe
#   8 color-wheel  9 gobo  10 prism  11 auto-mode  12 reset
# NOTE: single white LED — colour is an 8-slot WHEEL (ch 8), not RGB mixing.
MH_CHANNELS = 12
MH_PAN_RANGE_DEG = 540
MH_TILT_RANGE_DEG = 180
MH_SPEED = 0                     # ch5: 0 = fastest tracking on most heads, so
                                 # our software LFOs control the motion smoothly
MH_PAN_INVERT = False            # flip if a head pans mirror-image (calibrate)
MH_TILT_INVERT = False
MH_PAN_TILT_SWAP = False         # set True only if the fixture physically moves
                                 # the WRONG axis (your clone wired pan/tilt
                                 # motors opposite its own DMX chart)
# Usable pan/tilt arc. Scenes emit 0..1 which maps into [MIN, MAX] — fractions
# of the fixture's FULL mechanical range — so you aim beams at a useful arc
# (sweep the floor, not the ceiling) and set where "centre" (scene 0.5) points.
# Full range = 0.0/1.0. Find these in dmx_calibrate.py: move with p/t, then
# pmin/pmax/tmin/tmax to record the edges; 'q' prints the values to paste.
MH_PAN_MIN = 0.0
MH_PAN_MAX = 0.655
MH_TILT_MIN = 0.0
MH_TILT_MAX = 1.0
MH_STROBE_MIN = 20               # ch7 value where the fixture's strobe begins
                                 # (0 = open/no strobe); recalibrate to yours

# Colour-wheel slots (0-127) — CALIBRATED on the real fixtures (verified
# 2026-08-10: these render the named colours correctly). Do NOT retune these;
# names are what scenes/programs/palettes ask for.
MH_COLORS = {
    "red": 16,
    "green": 32,
    "blue": 48,
    "magenta": 64,
    "yellow": 80,
    "orange": 96,
    "cyan": 112,
    # The wheel's OPEN slot. These are single white-LED beams, so "no filter"
    # is literally white — palettes (show/palettes.py, "mono") name it, and
    # programs use it for drop hits where a colour would only dull the punch.
    "white": 0,
}
# Gobo slots (0-127): open + a few patterns. Recalibrate as needed.
MH_GOBOS = {"open": 0, "dots": 20, "lines": 40, "break": 60, "star": 80}

# ── Middle heads: DIFFERENT MODEL, 11-channel mode ────────────────────
# The 4 heads of the second line over the dancefloor. Channel map (1-based,
# manufacturer manual received 2026-08-11; the authority is
# SHOW_ARCHITECTURE.md 0.2 — read it before touching anything here):
#   1 pan(8-bit)  2 tilt(8-bit)  3 pan/tilt speed  4 dimmer  5 strobe
#   6 colour  7 gobo  8 prism  9 focus  10 auto-mode  11 reset
# Panels are set to CHnd = 11CH. The four hazards on this fixture — colour
# >= 140 (its own colour-cycle), gobo >= 129 (its own pattern-cycle), CH10
# >= 60 (internal auto/sound shows) and CH11 >= 250 (fixture reset) — are
# clamped and pinned inside MidMovingHead, NOT here: they are not tunables.
MID_CHANNELS = 11
MID_PAN_RANGE_DEG = 540
MID_TILT_RANGE_DEG = 180
MID_SPEED = 0                    # ch3: 0 = fastest tracking, same story as
                                 # MH_SPEED — our slew limiter owns smoothing
MID_PAN_INVERT = False           # flip if a head pans mirror-image (calibrate)
MID_TILT_INVERT = False
# Usable pan/tilt arc, exactly like MH_PAN_MIN..MH_TILT_MAX but for this line:
# scenes emit 0..1 which maps into [MIN, MAX] of the full mechanical range.
# Full range = 0.0/1.0 = UNCALIBRATED — record real edges with dmx_calibrate.py
# ('f mid1', move with p/t, then pmin/pmax/tmin/tmax; 'q' prints the block).
MID_PAN_MIN = 0.0
MID_PAN_MAX = 1.0
MID_TILT_MIN = 0.0
MID_TILT_MAX = 1.0
MID_STROBE_MIN = 20              # ch5 strobe onset — UNCALIBRATED GUESS: the
                                 # manual documents no bands for this channel
MID_FOCUS_DEFAULT = 128          # ch9, written every frame — UNCALIBRATED
                                 # (mid-scale guess; find the sharp value on
                                 # the bench with dmx_calibrate's 'focus')

# Colour-wheel slots (0-139) — ***GUESSES***, evenly spaced over the slot band
# with white assumed to be the open slot at 0. NOTHING here has been seen on
# the real fixture: "green" may well be pink. These exist so palettes and
# programs can name colours today; book a dmx_calibrate session ('f mid1',
# csweep, tag <name>) and paste the real values over them.
# Contrast with MH_COLORS above, which IS calibrated and must not be retuned.
MID_COLORS = {
    "white": 0,                  # assumed OPEN slot (single white LED source)
    "red": 20,
    "green": 40,
    "blue": 60,
    "yellow": 80,
    "orange": 100,
    "cyan": 120,
}
# Gobo slots (0-127) — open is the only one we are sure of; the rest are
# guesses on the same footing as MID_COLORS. gtag them on the bench.
MID_GOBOS = {"open": 0, "dots": 24, "lines": 48, "break": 72, "star": 96}

# ── Patch table ───────────────────────────────────────────────────────
# One row per fixture:
#   (name, ART-NET universe, start_channel[1-based], zone, profile)
# `profile` names the fixture class in dmx/fixtures.py, because the two lines
# are different models with different channel maps:
#   "beam12" — the 12-ch 120W booth beam (MovingHead). ASSUMED when the field
#              is omitted, so a 4-field row written before the mid heads
#              arrived still loads exactly as it did.
#   "mid11"  — the 11-ch middle head (MidMovingHead), SHOW_ARCHITECTURE 0.2.
# An unrecognised profile is skipped with a warning rather than guessed — a
# wrong channel map on a live universe is how a head ends up in auto mode.
# The universe field is the ART-NET universe number (0-based). QLC+'s
# "Universe 1" is Art-Net universe 0 — confirmed by the broadcast scan — so
# these use 0. The 8 booth heads are at ch 300-395, LEFT→RIGHT from the booth's
# view so scene fans read correctly. The 4 middle heads hang as a SECOND LINE
# over the dancefloor, parallel to and deeper than the booth line, mid1
# leftmost from the DJ's view — the room's depth axis (CHOREOGRAPHY.md 6).
# Their chart arrived 2026-08-11, so they are live: panels set to CHnd = 11CH,
# Addr d400/d411/d422/d433 inside the reserved 400-443 block.
DMX_MOVING_HEADS = [
    ("booth1", 0, 300, "booth", "beam12"),   # leftmost
    ("booth2", 0, 312, "booth", "beam12"),
    ("booth3", 0, 324, "booth", "beam12"),
    ("booth4", 0, 336, "booth", "beam12"),
    ("booth5", 0, 348, "booth", "beam12"),
    ("booth6", 0, 360, "booth", "beam12"),
    ("booth7", 0, 372, "booth", "beam12"),
    ("booth8", 0, 384, "booth", "beam12"),   # rightmost
    # ── Middle 4: the floor line (11-ch, different model) ──
    ("mid1", 0, 400, "middle", "mid11"),     # leftmost (DJ's view)
    ("mid2", 0, 411, "middle", "mid11"),
    ("mid3", 0, 422, "middle", "mid11"),
    ("mid4", 0, 433, "middle", "mid11"),     # rightmost
]

DMX_DEFAULT_SCENE = "ambient_wash"   # scene on startup

# ── Logging ───────────────────────────────────────────────────────────
LOG_LEVEL = "INFO"               # DEBUG, INFO, WARNING, ERROR

# ══════════════════════════════════════════════════════════════════════
# Show director ("Conductor") — see SHOW_ARCHITECTURE.md
# ══════════════════════════════════════════════════════════════════════
# One brain (show/director.py) decides beat / phrase / energy / drop / look /
# palette once per tick and publishes an immutable ShowFrame; the LED effects,
# the triangle, the movers and the lasers all read THAT instead of each
# improvising from raw audio. These are its tunables.

# ── Show director ──
DIRECTOR_FPS = 100        # > the 86 Hz analyzer, so no analyzer frame is missed
PHRASE_BARS = 8
LOOK_MIN_S = 8.0
DROP_HIT_S = 0.5
DROP_BURST_S = 2.6        # MUST equal BERSERK_DROP_S (2.6): the LED berserk
                          # window and the DMX/laser burst are one moment, and
                          # they only end together if these two agree. Change
                          # both or neither.
DROP_TAIL_S = 8.0
ENERGY_PEAK_THRESHOLD = 0.65
GRAND_MASTER_DEFAULT = 1.0
# ── Movers ──
MH_MAX_SLEW_PER_S = 1.4   # calibrated-arc fractions/sec (finalize clamp)
# ── Lasers (ZQ03251, 16-ch mode) ──
# Both units must be set on their panel to CHND = CH 16. Addresses sit clear
# of the movers (300-395) and the reserved middle heads (400-443).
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
