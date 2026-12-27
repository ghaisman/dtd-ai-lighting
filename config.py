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
# ── Booth triangle operator dim (dashboard slider beside the TRI chip) ──
# STARTING value for a runtime-only control: an operator level for the
# TRIANGLE ALONE, multiplied on top of the grand master inside the triangle's
# own WLEDController. It exists because the triangle hangs at head height over
# the booth while the ceiling is 3 m up — the one surface that is regularly too
# bright for the room the rest of the rig is lit for. Pulling the grand master
# to fix it takes the ceiling, the movers and (under 5%) the lasers with it.
# NOT persisted: the runner holds the live value, so a restart comes back here,
# which is the honest default for a per-night, per-room judgement.
TRIANGLE_DIM_DEFAULT = 1.0            # 0..1 (clamped; 1.0 = no attenuation)

# ── Audio capture / analysis ──────────────────────────────────────────
SAMPLE_RATE = 44100
HOP_SIZE = 512                   # PyAudio frames_per_buffer; ~11.6 ms @ 44.1k
WIN_SIZE = 1024                  # aubio window size (2× hop recommended)
FFT_CHUNK = 4096                 # FFT window — 4096 → 10.77 Hz/bin so low
                                 # bands (40–200 Hz) actually contain bins.
                                 # Adds ~70 ms of analysis latency, fine for visuals.
FFT_BANDS = 16                   # WLED V2 protocol expects exactly 16
TARGET_FPS = 50                  # UDP packets/sec sent to WLED

# ── Listening engine ─────────────────────────────────────────────────
# "new" = listen/ (beats and bars from a trained live model, song tracking that
#         follows skips and pitch, hits with strength, balanced bands).
# "old" = the engine in this file's remaining audio settings and songbrain/songlock.
# Beats and songs fall back to the old engine by themselves if listen/ can't run.
LISTEN_ENGINE = "new"

# ── Choreography ─────────────────────────────────────────────────────
# Which design from choreo/designs drives ceiling, triangle and moving heads:
#   ""               the old show (the Director's looks)
#   "tide"           one design for the whole room
#   "tide,forge,duet"  one each for ceiling, triangle, heads
# Every design is also a button in the dashboard's effects list. Needs LISTEN_ENGINE "new".
CHOREO = "forge"

# Premade shows for songs we know by heart (choreo/songs): they take over when Spotify or the
# song tracker says that such a song plays.
SONG_SHOWS = True

# Every song that plays while the lights run is learned once: next time the show knows from its first seconds when the
# drops, builds and breaks come (know/README.md). Its sound stays in memory and is gone when it has been measured; what is
# kept is a small file per song in the folder known/ on this computer. False = always listen as if for the first time.
LEARN_SONGS = True

# The LED matrix over the booth (512 x 64), as one DDP stream of RGB pixels, row by row from the top left.
# "" = there is no controller to send to yet: only the visualizer shows it.
MATRIX_IP = ""
MATRIX_PORT = 4048
MATRIX_COLS, MATRIX_ROWS = 512, 64
MATRIX_FPS = 40
MATRIX_BRIGHTNESS = 0.5       # it is bright and right above the DJ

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

# ── Drop attack gate (docs/DROP_DETECTION_PLAN.md Phase 2) ────────────
# A causal attack-normalized confirm in front of the heuristic's build → drop
# slam:  mean(low_db[t+0.05 .. t+0.55]) - mean(low_db[t-2.5 .. t-0.3]) >= _DB.
# Held out over 34 songs / 101 high-confidence slams it removes 8 of 22 false
# fires at ZERO true-positive cost: P 0.500 → 0.611, FP/min 0.18 → 0.11, recall
# unchanged (paired bootstrap ΔF1 +0.018, 95% CI [+0.007, +0.032], P(Δ>0) 1.000).
# Cost: _POST_S of fire latency, negligible beside the 2.4 s crest→slam lead the
# detector already gives away. Set _DB = 0.0 to disable the gate entirely and
# get the pre-2026-08-18 detector back verbatim.
# NOT a rolling loudness percentile: that variant looked best in-sample and
# collapsed on held-out songs (see the plan §1.5) — it is measured by
# eval_drops.py on every run so the trap stays visible.
STRUCT_DROP_ATTACK_DB = 6.0       # causal low-band jump required at the slam
STRUCT_DROP_ATTACK_PRE_S = (2.5, 0.3)   # trailing baseline window (s before)
STRUCT_DROP_ATTACK_POST_S = 0.5         # confirm window (= the fire latency)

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
# "show" (key S) is the v3 ceiling: the Director casts one of ten palette-native
# spatial programs per look, crossfading at 72 fps, obeying the room's depth
# axis and the ceremony. It is the default because the ceiling is a surface of
# the show now, not a texture running beside it.
# "auto_pilot" (key A) is the v2 leave-it-running ceiling and is untouched:
# grooves rotate during steady sections, builds/drops/breakdowns hand over to
# the structure effects. Any single effect name works too (beat_flash, cascade,
# strobe_drop, ...); "wled_builtin" hands control to WLED's own audio-reactive
# effects (and refuses ceremonies — see SHOW.md section 5.4).
# Flipped by the wave-3 evals gate (SONGBRAIN section 8), with eval_show.py and
# the full harness suite green on the same machine run; see
# SHOW_ARCHITECTURE.md section 11.1 deviation 31.
DEFAULT_EFFECT = "show"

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

# ── Trained drop head (docs/DROP_DETECTION_PLAN.md Phase 3) ───────────
# ENABLED 2026-08-18 on held-out evidence, not on the checkpoint's calibration.
# The checkpoint's calibrated 0.9 is far too low for live use (0.93 false fires
# per minute, five times the heuristic's rate); F1 peaks near 0.93 but F1 is the
# wrong objective — a false fire costs a ~90 s bogus sustained arc (plan §1.7),
# so the operating point is chosen on PRECISION and FP/min.
#
# NN_DROP_THRESHOLD: None = probe-only (probability on the dashboard as "NN D",
# no firing) and the heuristic owns the drop bus. A value ARMS the head, and
# while it is armed the head OWNS the bus outright — soundserver suppresses the
# heuristic's own fire. That is deliberate: the plan measured the hybrid and it
# is the worst option (AND collapses recall to 0.149; OR triples false fires to
# 0.61/min) because `drop_prob` averages ~0.28 everywhere, so the two detectors
# are correlated, not independent evidence. Re-measured on the shipped stack:
# OR-ing them costs 0.31 FP/min vs 0.11 for the head alone. The heuristic (with
# the attack gate above) is the FALLBACK — what runs when no drop head is
# loaded, or when this knob goes back to None.
#
# Held out, 34 songs / 124.1 min / 101 high-confidence slams, window [-4s,+10s]:
#   heuristic baseline  P 0.500  R 0.218  F1 0.303  FP/min 0.18
#   NN 0.99/16 + 4 dB   P 0.720  R 0.356  F1 0.477  FP/min 0.11
#   paired bootstrap ΔF1 +0.174, 95% CI [+0.020, +0.323], P(Δ>0) 0.986
# Re-run `python eval_drops.py` after ANY retrain: a retrain invalidates every
# number above and the thresholds must be re-earned, not inherited.
NN_DROP_THRESHOLD = 0.99          # was None (probe-only) until 2026-08-18
NN_DROP_REFRACTORY_S = 16.0       # was 8.0; 0.98/12 buys +0.09 recall for +71%
                                  # more false fires and its F1 edge is not
                                  # significant — take the quieter point
NN_DROP_ARC_THRESHOLD = 0.995     # >= this earns the FULL drop path (sustained
                                  # arc, up to 48 bars). Below it the Director
                                  # renders a SOFT impact instead: hit+burst,
                                  # no plateau, no promotion. Held-out precision
                                  # by band: [0.99,0.995) 0.64 → soft,
                                  # [0.995,1.0] 0.73 → arc. Only the top band
                                  # may start a 90 s ceremony-free sustain.
NN_DROP_ATTACK_DB = 4.0           # attack interlock on the head's fires, same
                                  # causal gate as STRUCT_DROP_ATTACK_DB above.
                                  # Measured ~neutral (it is the head's sanity
                                  # check against gain/level drift, not a
                                  # precision lever); 0.0 disables it.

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

# ── DMX thread supervision (the mover-freeze watchdog) ────────────────
# The rig failure these exist for: the DMX thread stops, the process does not.
# Art-Net nodes hold their last frame, so the movers simply freeze mid-show
# while the dashboard still shows a running scene. The supervisor watches for
# both ways that happens — the thread dying, and the thread living but not
# shipping frames — and restarts it, rate-limited so a fault that reproduces
# instantly cannot become a restart loop that strobes the rig.
DMX_STALL_S = 2.0                # no frame shipped for this long = stalled
DMX_WATCHDOG_POLL_S = 1.0        # how often the supervisor checks
DMX_RESTART_MIN_INTERVAL_S = 60.0  # at most one auto-restart per minute
DMX_FAULT_LOG_EVERY_S = 5.0      # rate limit on frame-fault tracebacks: a
                                 # persistent fault throws 40x/s and the first
                                 # traceback is the only one worth reading
DMX_FLIGHT_FRAMES = 100          # ring buffer depth (program/phase/dimmer/exc)
DMX_FLIGHT_PATH = "logs/dmx_flight.json"   # dumped on restart or panic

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
MH_TILT_INVERT = True
MH_PAN_TILT_SWAP = False         # set True only if the fixture physically moves
                                 # the WRONG axis (your clone wired pan/tilt
                                 # motors opposite its own DMX chart)
# Usable pan/tilt arc. Scenes emit 0..1 which maps into [MIN, MAX] — fractions
# of the fixture's FULL mechanical range — so you aim beams at a useful arc
# (sweep the floor, not the ceiling) and set where "centre" (scene 0.5) points.
# Full range = 0.0/1.0. Find these in dmx_calibrate.py: move with p/t, then
# pmin/pmax/tmin/tmax to record the edges; 'q' prints the values to paste.
MH_PAN_MIN = 0.525
MH_PAN_MAX = 0.785
MH_TILT_MIN = 0.0
MH_TILT_MAX = 0.05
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
LASER_Y_MIN = 8  # CH14 safe band FLOOR - bench morning 15 -> user 10 -> user 8 (2026-08-21); 0 = down
LASER_Y_MAX = 32  #   laser_bench_wizard.py; every cue clamps in here
LASER_Y_INVERT = False  # bench-measured: CH14 0 = down
LASER_XFLIP_MIN = 0       # CH11 allowed band (0 = flat)
LASER_XFLIP_MAX = 0
LASER_MAX_SPEED_VAL = 220 # scanner-protection cap on all speed-range writes
LASER_STROBE_MAX_HZ = 8.0 # CH1 gate-strobe cap (< 10 Hz house rule)
# ── G1 closure: the STRUCTURAL CH1 edge ceiling (RL-fixture-envelope 2.5) ──
# The 10 Hz photosensitivity rule used to live only inside strobe(): a cue
# toggling on()/off() per frame produced 20 Hz at 40 fps and spent no strobe
# budget. dmx/laser.py's blit() now rate-limits the RISING edge of CH1 on
# every path. 10.0 is the house ceiling and is HARD-CODED there as well —
# this key may only ever SLOW the gate down.
LASER_EDGE_MAX_HZ = 10.0
# gate_pulse() dark-window bounds. The floor is the 2-frame authoring
# minimum (RL-BRIEF L13: below it, jitter is half the event and one lost
# UDP datagram erases it); the ceiling is the burst cap.
LASER_GATE_PULSE_MIN_MS = 50.0
LASER_GATE_PULSE_MAX_MS = 500.0

# ══════════════════════════════════════════════════════════════════════
# TEAM S6 — TRAINING / LABEL SEMANTICS (SONGBRAIN.md section 6)
# ══════════════════════════════════════════════════════════════════════
# Read via getattr(cfg, "...", default) everywhere so an older config still
# loads. These four constants are the ONE definition of "what is a positive"
# shared by autolabel.py, beatnet/dataset.py and train_model.py — R5 measured
# that the three used to disagree on 77% of kick labels.

# ── Salience (autolabel.py) ──
# Per-onset salience = clip(peak_flux / P95_flux, SALIENCE_FLOOR, 1.0).
# Was 0.25, which pinned 65% of kick / 56% of hat labels AT the floor and
# destroyed the gradation the student is supposed to learn (R5). 0.05 keeps
# ghost notes as genuine low-weight positives instead of a flat plateau.
SALIENCE_FLOOR = 0.05

# ── The positive/scoreable split (dataset.py + train_model.py) ──
# POSITIVE (trains, counts in pos_weight): every teacher onset, i.e. any label
#   with strength >= SALIENCE_FLOOR. Strength is the BCE target amplitude.
# SCOREABLE (counts in F1 truth): only onsets the show must commit light to,
#   strength >= SALIENCE_TRUTH_MIN.
# BETWEEN the two lies a DON'T-CARE band: a prediction landing on a real but
# sub-salient teacher onset is neither TP nor FP — the teacher confirms a hit
# is there, the model is simply below the show's commit level. See TRAINING.md.
SALIENCE_TRUTH_MIN = 0.5

# ── Anticipatory drop target (beatnet/dataset.py make_drop_target) ──
# Drop labels are SLAM-anchored (auto/bass-slam-v1), not riser-crest taps, so
# the positive zone must sit BEFORE the slam or the head learns to fire late —
# exactly the "reactions late" complaint (R3). Ramp 0->1 over
# [slam-RAMP_S, slam-PLATEAU_PRE_S], plateau to slam+PLATEAU_POST_S, decay to
# 0 by slam+PLATEAU_POST_S+FALL_S.
DROP_TARGET_RAMP_S = 4.0
DROP_TARGET_PLATEAU_PRE_S = 1.0
DROP_TARGET_PLATEAU_POST_S = 2.0
DROP_TARGET_FALL_S = 2.0

# ── Drop head gate (train_model.py) ──
# The shipped 0.56 drop F1 was measured IN-SAMPLE over 15 labels (the trainer
# logged the warning itself). Below this count the head is refused, not merely
# warned about; --force-drop-head overrides for deliberate experiments.
DROP_HEAD_MIN_LABELS = 100

# ══════════════════════════════════════════════════════════════════════
# TEAM S1 — SYNC block (SONGBRAIN.md section 1; evidence: docs/research/
# R1-sync.md). Every key here is read through getattr with the same default,
# so removing this block degrades the show to v2 reactive behaviour instead
# of breaking it.
# ══════════════════════════════════════════════════════════════════════

# ── Per-surface beat leads ────────────────────────────────────────────
# How far AHEAD of the grid instant each surface must be commanded so the
# light lands ON the beat. Each is the measured transport of that path only;
# the consumer's own frame quantization is compensated separately (the accent
# helper adds half of its OWN measured poll period, so one lead is correct at
# 20, 40, 50 or 72 fps). R1 budgets: movers +55..92 ms end to end, of which
# ~52 ms is Art-Net/DMX512 slot time plus fixture response; lasers share that
# path; the ceiling is 20.4-30.4 ms of DDP + ESP32 + WS2812; the booth
# triangle adds its 30.4 ms strip-shift and send skew on top of the ceiling's.
# BENCH THESE (R1 rank 11): every number below is a measured-plus-estimated
# budget, not a room calibration. Film the rig against a click track before
# trusting them to the millisecond.
MOVER_BEAT_LEAD_S = 0.052    # Art-Net -> DMX slot -> mover dimmer response
LASER_BEAT_LEAD_S = 0.052    # same DMX frame as the movers (R1: +72..78 ms)
LED_BEAT_LEAD_S = TRANSPORT_LATENCY_S   # ceiling: DDP -> ESP32 -> WS2812
TRIANGLE_BEAT_LEAD_S = 0.040  # ceiling transport + 30.4 ms strip shift skew

# ── DDP packet pacing ─────────────────────────────────────────────────
# REALTIME_PACKET_GAP_S exists to stop DNRGB partial-frame tearing, which
# DDP's PUSH flag already fixes on its own. R1 measured the gap costing
# 9.44 ms (ceiling) + 6.51 ms (triangle) of time.sleep INSIDE the render
# thread every frame — 78% of a 20 ms budget. The DDP path now paces at this
# key instead, default 0. If tail-strip loss ever reappears under DDP, raise
# it — but it is HARD-CAPPED at 0.5 ms in WLEDController, because anything
# larger belongs in a sender thread, not in the renderer.
DDP_PACKET_GAP_S = 0.0

# ══════════════════════════════════════════════════════════════════════
# TEAM S5 — SURFACE CHOREOGRAPHY v3 (SONGBRAIN.md section 5; R4 +
# CHOREOGRAPHY.md). Every key is read through getattr with the same
# default, so an older config still loads and removing this block
# degrades the surfaces to exact v2 behaviour.
# All numeric grammar values here are professional-practice judgment, NOT
# measured on this room (R4 risks): ship these, tune from real nights.
# ══════════════════════════════════════════════════════════════════════

# ── Ceremony thresholds (bars_to_drop, published by the Director) ─────
CEREMONY_TRENCH_BARS = 16.0     # layer stripping begins (floor line fades)
CEREMONY_STRIP2_BARS = 8.0      # lasers drop to a single statement / dark
CEREMONY_CONVERGE_BARS = 4.0    # all heads glide to FOCUS over the floor
CEREMONY_BLINK_BARS = 1.0       # room-wide unison blinks on the beats

# ── Drop SUSTAIN phase (dnb / dubstep plateau; R4 rank 2) ─────────────
SUSTAIN_LEVEL_DEFAULT = 0.75    # plateau dimmer when the profile has no say
SUSTAIN_WUB_FLOOR = 0.25        # dimmer floor while the wub follower drives

# ── Strobe budget enforcement (per-song; fixture caps stay structural) ─
# The Director publishes remaining seconds as frame.strobe_budget_left;
# the surfaces ALSO meter locally against the profile's own budget, so an
# absent Director field cannot un-cap a genre look. Mover strobe "rate" is
# 0..1; this maps a profile's Hz cap onto it (0.5 ~= 10 Hz house ceiling).
MOVER_STROBE_HZ_PER_RATE = 20.0

# ══════════════════════════════════════════════════════════════════════
# TEAM B — v4 MOVER CATALOG + DROP KIT (CHOREOGRAPHY.md section 8;
# annexes docs/research/RA-promovers.md, RC-droparch.md, RD-variety.md).
# Every key here is read through getattr with the same default, so an
# older config still loads and removing this block degrades the movers
# to exact v2/v3 behaviour (license tiers collapse to the 0.5 arc/s lit
# rule, the drop-arc layer stays inert, APRON stays unavailable).
# ══════════════════════════════════════════════════════════════════════

# ── Three-tier motion license (CHOREOGRAPHY 8.1) ──────────────────────
# Lit ceilings per tier, arc fractions/sec. groove keeps LIT_RATE_PER_S
# (0.5, unchanged). The impact tier is deliberately 82% of the 1.4 slew
# budget so the finalize() clamp NEVER touches authored licensed motion —
# clipping is the amateur smear v2 was built to kill. These are authored-
# motion ceilings, not safety caps: MH_MAX_SLEW_PER_S stays the structural
# limit underneath and must not be lowered toward these.
MH_LIT_RATE_PEAK = 0.9           # look in {peak, impact} or fill bars
MH_LIT_RATE_IMPACT = 1.15        # drop blocks / licensed sweeps only
# Line-coherence bounds (8.1): stagger-type waves (waved rake, peel) keep
# per-head offsets <= this; period detune (ballyhoo) stays <= 15%.
MH_COHERENCE_OFFSET_MAX_S = 0.15
MH_COHERENCE_DETUNE_MAX = 0.15

# ── Drop Kit sustain ride (CHOREOGRAPHY 8.3; RD R1) ───────────────────
# One knob: the ride's counter-sweep period (6-10 s band). The strobe
# cadence (one 1-bar burst per 8 bars) and the re-hit/switch cadence are
# NOT config — they are the Director's published block clock (drop_fill /
# drop_block), so the movers can never drift from the room's boundaries.
DROP_RIDE_SWEEP_S = 8.0

# ── APRON down-tilt zone (CHOREOGRAPHY 8.6) — THE TWO-BAND TILT MODEL ─
# The strip of floor in front of the booth the front line may wash. All
# geometry is RAW mechanical fractions (the units dmx_calibrate records,
# same space as MH_PAN_MIN/MH_TILT_MIN), captured by the calibrator's
# 'tdown' flow. -1.0 = UNRECORDED: the zone does not exist, programs
# render no in-zone frames, and the arc tables skip their apron fills.
#
# THE MODEL. The rig has TWO places a booth beam may point, and a wide
# band between them that is the CROWD'S FACES:
#
#   SHOW band   tilt MH_TILT_MIN..MH_TILT_MAX = 0.000..0.070, at ANY pan
#               in the show arc. This band IS program space: set_tilt()
#               maps a cue's 0..1 onto it and clamps, so the entire mover
#               vocabulary lives here and nothing else can be authored.
#   APRON zone  tilt MH_APRON_TILT_LO..HI = 0.400..0.700 AND pan
#               MH_APRON_PAN_LO..HI = 0.500..0.815 (the pan slice is wider
#               than the show arc, so the strip is reachable at any pan a
#               show pose uses). Reached ONLY by the explicit apron
#               gestures, through the RAW setters, and only while
#               MH_APRON_AVAILABLE arms it.
#   FORBIDDEN   DERIVED from the two bands above — never configured, never
#     region    edited: tilt strictly between them, (0.070, 0.400), at ANY
#               pan; PLUS tilt at apron depth (>= 0.400) with the pan
#               OUTSIDE the apron slice; PLUS tilt past the strip's far
#               edge (> 0.700). Any frame whose OUTPUT tilt lands in there
#               is forced DARK — dimmer 0 and strobe 0 — inside
#               MovingHead/MidMovingHead.finalize(), after every program
#               and busk layer and before the blit. Same tier as the laser
#               Y-clamp: no cue can opt out and none has to remember it.
#
# Crossing between the bands is a DARK TRANSIT: the head snaps across (the
# slew clamp stands aside — a slow crossing is the unsafe one) and the
# light stays off for MH_APRON_TRANSIT_S afterwards, so the beam is dark
# for the whole physical swing and relights only once it has arrived.
#
# The recorded numbers are ALSO hard-coded in dmx/fixtures.RECORDED_* as
# the OUTER BOUND of every legal band. Config may NARROW a band (a smaller
# window is a smaller hazard) but may NOT widen one: re-surveying the room
# is a bench job that edits both places, on purpose. An apron band that
# TOUCHES the show window is refused outright — one merged window would
# legalize exactly the face band this model exists to forbid.
#
# Five gestures are wired to the zone (CHOREOGRAPHY 10): the crowd_dip
# moment, the ceremony's apron alternate, arc C's fill bar, the H2 down
# slam and the breakdown searchlight. Setting MH_APRON_AVAILABLE = False
# (or clearing any value below to -1.0) puts every one of them back on its
# documented fallback with no other edit, and leaves the forbidden region
# forbidden — an unarmed zone is not a legal zone, it is a dark one.
# The in-zone caps (dim <= MH_APRON_DIM_MAX, strobe 0, prism off, dwell
# auto-lift) are STRUCTURAL — enforced in MovingHead.finalize(), never in
# cues — because a beam at chest height is an eye-safety adjacency (RC).
# Lasers are NEVER part of the down-tilt grammar; their Y floor stands.
MH_APRON_AVAILABLE = True   # arms the feature — review the values before pasting
MH_APRON_PAN_LO = 0.5
MH_APRON_PAN_HI = 0.815
MH_APRON_TILT_LO = 0.4
MH_APRON_TILT_HI = 0.7
MH_APRON_TILT = 0.5           # the wash aim itself, recorded on the bench
MH_APRON_DIM_MAX = 0.4           # structural in-zone dimmer ceiling
MH_APRON_DWELL_S = 3.9           # ~2 bars at 124 BPM — wall-clock, per the
                                 # house rule (a fixture knows no bar clock);
                                 # past this finalize() auto-lifts the beam
MH_APRON_TRANSIT_S = 0.9         # dark-transit hold across the forbidden
                                 # gap: ~60 deg of tilt at these heads'
                                 # speed, with margin. Read through getattr
                                 # and clamped to [0.35, 3.0] in
                                 # dmx/fixtures.py — config may LENGTHEN
                                 # the dark crossing (safer), never shorten
                                 # it past the dark-move doctrine's floor.

# ── v4.3 build liveness floor (CHOREOGRAPHY 10) ───────────────────────
# The per-bar unison nod every build renders under, in arc fractions of
# tilt (the texture drift rides beside it). This is a FLOOR, not a look:
# build_rise's pose is otherwise a pure function of build_intensity, and
# that signal converges and then sits flat for most of a build — which
# rendered as a dead stop on the rig. Lowering this below ~0.02 puts the
# recovery leg back under the 0.01 arc/s "is it moving" meter; the module
# clamps it to [0.02, 0.20] for exactly that reason.
BUILD_NOD_ARC = 0.07

# ── v4.3 drop-arc rotation override (CHOREOGRAPHY 10.2) ───────────────
# Extends a genre profile's arc_cycle without editing show/profiles.py.
# Unknown arc ids are dropped and a cycle shorter than 2 entries is
# ignored (the "never the same arc twice in a row" rule is structural).
# big_room: arc C (canopy/depth) joins B/A so the apron wash its fill bar
# now renders actually reaches the room's most frequent drop genre.
ARC_CYCLE_OVERRIDE = {
    "big_room": ("strobe", "chase", "canopy"),
}

# ══════════════════════════════════════════════════════════════════════
# SongBrain offline (team S2) — see SONGBRAIN.md section 2, docs/research/
# R2-fingerprint.md and R3-analysis.md
# ══════════════════════════════════════════════════════════════════════
# The offline study of the library: beat-grid truth, per-song structure/drops/
# vibe, show plans, drop labels and the fingerprint index. Every key here is
# read through getattr with the default shown, so songbrain runs unchanged on a
# config.py that predates this block.
#
# The fingerprint parameters themselves are deliberately NOT config: they are
# R2's measurement (100% ID at >=4 s, 0/124 false locks), they must match
# between index and query or matching silently fails, and they are baked into
# db.npz and asserted on load. They live in songbrain/fp.py.

# ── Paths ──
SONGBRAIN_DIR = "songbrain"                  # artifacts live beside the code
SONGBRAIN_FP_DB = "songbrain/db.npz"         # constellation index
SONGBRAIN_VIBE_CENTROIDS = "songbrain/vibe_centroids.json"
SONGBRAIN_VIBE_OVERRIDES = "songbrain/vibe_overrides.json"   # hand rulings
SONGBRAIN_MADMOM_VENV = ".venv-mm"           # sidecar (numpy<2, madmom master)
SONGBRAIN_LOG_DIR = "logs"

# ── Worker counts (15.4 GiB box, other jobs run alongside) ──
SONGBRAIN_WORKERS = 6            # analyze (librosa) processes
SONGBRAIN_FP_WORKERS = 6         # build_db processes (R2 measured 66.5 s/281)
SONGBRAIN_MADMOM_WORKERS = 3     # madmom is ~0.5 GB and 3.9x realtime/process
SONGBRAIN_DEMUCS_WORKERS = 2     # HARD CAP 4 in ingest.py: demucs is ~2-3 GB
                                 # per process and already saturates 8 threads,
                                 # so more processes cost RAM and buy little.

# ── Beat-grid confidence (songbrain/grids.py) ──
# Three INDEPENDENT ways a grid can be wrong, so three terms. Collapsing them
# would hide the worst case: Womp Portal's half-time grid has a fault rate of
# 0.061 — a perfectly regular grid at exactly the wrong tempo.
SONGBRAIN_GRID_FAULT_TOL = 0.25    # |IBI/local_median - 1| above this = a fault
SONGBRAIN_GRID_FAULT_SCALE = 0.10  # fault rate that drives confidence to 0
SONGBRAIN_GRID_GAP_SCALE = 0.25    # rate of MISSING beats that drives it to 0
SONGBRAIN_BEAT_MATCH_S = 0.07      # two trackers "agree" within this
# Octave reconciliation. The prior is what actually breaks a 2x tie; the cached
# drum-stem kick comb is supporting evidence, never the decider.
SONGBRAIN_BPM_PRIOR_CENTER = 132.0
SONGBRAIN_BPM_PRIOR_SIGMA_OCT = 0.32   # sigma in octaves
SONGBRAIN_BPM_WINDOW_LO = 88.0
SONGBRAIN_BPM_WINDOW_HI = 190.0
SONGBRAIN_OCTAVE_TOL = 0.03        # ratio within this of 1.0/2.0/0.5 = octave

# ── Analysis (songbrain/analyze.py) ──
SONGBRAIN_ANALYSIS_SR = 22050
SONGBRAIN_ANALYSIS_HOP = 512       # -> 43.07 Hz curve rate
SONGBRAIN_SEG_SECONDS = 20.0       # target seconds per structure segment
SONGBRAIN_SEG_MAX = 18             # cap (R3: the old 12 mis-segmented long tracks)

# ── Drop detector (songbrain/analyze.py), R3-calibrated ──
# The drop is the BASS SLAM, measured in dB with a floor at P95 x 1e-4. Raw
# ratios were the v1 bug: a silent intro produced riser=5.7e14 and a false drop
# at 5.57 s. Tier rule: high = slam >= 8 dB AND build evidence — build evidence
# is what separates an arranged drop from any loud entry (a jazz control track
# scores on slam alone with riser -0.1 dB and is correctly demoted).
SONGBRAIN_DROP_MIN_SLAM_DB = 4.0
SONGBRAIN_DROP_MIN_SCORE = 0.60
SONGBRAIN_DROP_MIN_GAP_S = 16.0    # two slams closer than this are one drop
SONGBRAIN_DROP_HIGH_SLAM_DB = 8.0
SONGBRAIN_DROP_MED_SLAM_DB = 12.0
SONGBRAIN_DROP_RISER_DB = 1.5      # high-band swell into the slam
SONGBRAIN_DROP_STARVE_DB = 4.0     # lows pulled out before the slam

# ── Vibe clustering (songbrain/vibe.py) ──
SONGBRAIN_VIBE_K = 6               # one cluster per named profile
SONGBRAIN_VIBE_REJECT_MULT = 1.5   # reject radius = 1.5 x the clusters own p90
SONGBRAIN_VIBE_BPM_WEIGHT = 2.5    # tempo is the strongest genre signal

# ── Show plans (songbrain/plan.py) ──
SONGBRAIN_MOMENT_MIN_BEATS = 32    # minimum spacing between one-shot moments

# ══════════════════════════════════════════════════════════════════════
# TEAM S4 — LED CEILING block (SONGBRAIN.md section 4; evidence:
# docs/research/R6-led.md). Every key here is read through getattr with the
# same default, so removing this block degrades the ceiling to its contract
# defaults instead of breaking it.
# ══════════════════════════════════════════════════════════════════════

# ── Depth axis (the room's spatial truth) ─────────────────────────────
# strip index -> room row. booth_at_strip0=True means strip 0 hangs over the
# booth and strip 7 over the back wall; row_flip marks strips whose in-row
# pixel order runs backwards (serpentine wiring). BOTH ARE UNVERIFIED ON THE
# RIG (R6 risk 1): run the cascade 'front_back' variant and watch which wall
# lights first BEFORE trusting the shockwave's direction. One-flag fixes.
CEILING_DEPTH = {
    "booth_at_strip0": True,
    "row_flip": [False] * 8,
}

# ── LED show host ("show" effect) ─────────────────────────────────────
LED_CROSSFADE_S = 0.2        # program-switch buffer melt (hard cut INTO
                             # shockwave/charge — impact must snap)
LED_PALETTE_MELT_S = 0.4     # palette LUT melt; snaps during drop hits and
                             # dark frames (LEDs may melt where movers must
                             # change colour in darkness — R6 declared
                             # deviation from the mover grammar)
LED_STROBE_MAX_HZ = 10.0     # house rule. STRUCTURAL ceiling is 10 Hz in
                             # effects/programs/base.py; this may only LOWER it
LED_AMBIENT_FLOOR = 2.5      # 8-bit peak of the per-row palette coat that
                             # keeps the ceiling from reading dead while the
                             # room is loud (never applies inside the gasp)

# ── Genre parameter table overrides ───────────────────────────────────
# Per-profile knob overrides merged over effects/programs/base.py's
# LED_PROFILES defaults (keys: default/edm/dnb/house/pop_hiphop), e.g.
#   LED_PROFILES = {"dnb": {"crest_width": 0.12, "strobe_hz": 8.0}}
LED_PROFILES = {}

# The conductor renders at strobe-clean rate (R6: DDP + 8-way GPIO proven at
# 72 by strobe_drop; all program timing is wall-clock analytic, so a slipped
# frame degrades smoothness, never sync).
EFFECT_HTTP_FPS["show"] = 72

# ══════════════════════════════════════════════════════════════════════
# TEAM S3 — TIMELINE DIRECTOR block (SONGBRAIN.md section 3; evidence:
# docs/research/R2-fingerprint.md + R4-vjdesign.md). Every key here is read
# through getattr with the same default, so removing this block degrades the
# show to v2 reactive behaviour instead of breaking it. Ceremony numbers are
# R4 professional-practice judgment, NOT room-measured: tune from real
# nights, don't sweep on no data (project memory).
# ══════════════════════════════════════════════════════════════════════

# ── SongLock (live fingerprint timeline tracker) ──────────────────────
SONGLOCK_ENABLED = True      # False = no song ID thread, show is exactly v2
SONGLOCK_PUSH_S = 0.25       # audio-push cadence into the tracker (R2 design)

# LOCK_MODE — what happens when the fingerprint evidence goes away.
#
#   "sticky" (default)  Once LOCKED, the lock is NEVER given up because
#       confidence sagged. After LOCK_HOLD_AFTER_S without a confirming match
#       the tracker enters HOLDING and coasts on the last good
#       (position, scale) — R2 measured coasting position error at 7-12 ms
#       over the seconds a filter sweep or a 50/50 crossfade lasts, while a
#       sustained hard low-pass collapses votes to p10 = 6, i.e. the evidence
#       disappears long before the SONG does. The rival search keeps running
#       throughout, so the lock still changes the instant the NEXT TRACK is
#       genuinely identified; it just never dissolves into nothing.
#
#   "auto"  The R2 state machine verbatim: LOCKED -> DRIFTING (4 s) -> LOST
#       (12 s), position discarded on LOST. Keep for A/B against sticky.
#
# NOTE both modes carry this session's measured defect fixes (window-normalised
# confidence, and the incumbent keeping the TRACK vote floor instead of being
# re-judged at the SEARCH floor on a shrunken window). LOCK_MODE selects the
# HOLD POLICY only — it is not a switch back to the bugs.
LOCK_MODE = "sticky"

# Confidence while a sticky lock is HELD. The floor applies for the WHOLE
# hold, not only while coasting: it is a statement about the TIMELINE (which a
# coast keeps to 7-12 ms, R2) rather than about one probe's vote count, so a
# weak-but-consistent confirm during a filter sweep publishes it too. Once
# there is no confirming match at all the reading decays from the last good
# one toward the floor with time constant LOCK_HOLD_CONF_TAU_S — honestly, and
# never below the floor while the hold stands. Consumers that need to know the
# match was WEAK or STALE read `confirm_age_s`, which keeps growing.
#
# CEREMONY IMPLICATIONS, on purpose: the floor equals CEREMONY_MIN_CONF, so a
# coasting lock can still arm the small ceremonies (director._conf_cap(0.60)
# = level 1, blinks) off a timeline whose position is still trustworthy. It
# sits BELOW GASP_MIN_CONF (0.9), so the gasp cannot fire on a coast — and it
# is doubly gated, because the -4-bar re-confirmation reads `confirm_age_s`,
# which keeps growing for exactly as long as the coast lasts. The gasp
# therefore demands a FRESH match, which is the correct answer: a dark room on
# an extrapolated guess is the one gesture that must never be wrong.
LOCK_HOLD_AFTER_S = 4.0      # unconfirmed for this long -> HOLDING (= DRIFT_S)
LOCK_HOLD_CONF_FLOOR = 0.60  # == CEREMONY_MIN_CONF (see above)
LOCK_HOLD_CONF_TAU_S = 20.0
# The track is OVER when the extrapolated position runs past the song's own
# indexed duration by this much. This is the only automatic way out of a
# sticky hold that is not a positive identification of something else.
LOCK_RELEASE_GRACE_S = 10.0
# Consecutive self-consistent confirms a DIFFERENT song needs to take a sticky
# hold away (R2's rival rule of 2, plus one). Below this it is a blend
# artefact, not the next track.
LOCK_SWITCH_CONFIRMS = 3

# ── Timeline beat authority (SONGBRAIN.md 1.1 + 3) ────────────────────
# Measured on the ten cached eval traces (logs/eval_cache/*.npz): the live
# BeatClock holds grid_confidence >= 0.4 for a MEDIAN of only 83.5% of a
# track (worst 38.3%, median 16 dropouts/track, longest single outage 29.5 s)
# and, while "trusted", reports a wrong tempo octave for up to 22% of frames.
# That is the user's "spotty beat lock": an envelope tracker honestly reports
# low confidence through filtered breakdowns, sidechained pads and vocal
# passages — but a LOCKED song's grid is already KNOWN offline. While the
# fingerprint says which song this is and where we are in it, the artifact's
# beat grid (mapped through SongLock's live offset/scale) IS the beat, and the
# live clock demotes to a phase referee. Unlocked, the BeatClock is still the
# sole authority — exactly v2/v3.0.
TIMELINE_BEAT_AUTHORITY = True   # False = live BeatClock always (v3.0 behaviour)
TIMELINE_BEAT_MIN_CONF = 0.7     # timeline_conf needed to TAKE the grid over
TIMELINE_BEAT_KEEP_CONF = 0.6    # ... and to KEEP it, same song (hysteresis).
#                                  MEASURED (livefix gate, famine replay of a
#                                  real 20 s EQ famine): the last confirm
#                                  before a sticky coast is itself weak (0.65
#                                  on the real trace), so the hold coasts
#                                  BELOW 0.7 and, without this, the authority
#                                  handed the beat back to a live clock
#                                  flapping 0-172 BPM mid-famine — the exact
#                                  spotty behaviour it exists to remove. Equal
#                                  to CEREMONY_MIN_CONF/LOCK_HOLD_CONF_FLOOR:
#                                  while the timeline may still arm ceremonies,
#                                  its grid keeps the beat. Clamped to
#                                  TIMELINE_BEAT_MIN_CONF in the Director.
TIMELINE_BEAT_MIN_GCONF = 0.4    # artifact grid.grid_confidence floor
TIMELINE_BEAT_MIN_OCONF = 0.6    # artifact grid.bpm_octave_confidence floor:
#                                  a grid the ANALYSIS flags as octave-suspect
#                                  never becomes the room's beat (missing grid
#                                  metadata reads as suspect -> BeatClock).
TIMELINE_BEAT_SLEW_S_PER_S = 0.008  # max library-position correction per second.
#                                     SongLock re-solves position ~1/s and EMAs
#                                     it, so pos_s STEPS; reading it per tick
#                                     would put that step straight into every
#                                     beat instant. 8 ms/s bounds the resulting
#                                     jitter to ~4 ms at 120 BPM and still
#                                     absorbs a 0.8% residual tempo-ratio error.
TIMELINE_BEAT_RESYNC_S = 0.35       # position error above this = hard re-anchor
TIMELINE_BEAT_SCALE_TAU_S = 2.0     # tempo-ratio (pitch fader) follow constant
# Phase cross-check against a CONFIDENT live clock at the same octave: the DJ
# rides the pitch fader mid-song and SongLock's scale lags a little, so a
# persistent disagreement is real evidence — nudged in, never snapped.
TIMELINE_BEAT_NUDGE_S = 0.080       # disagreement that counts as a disagreement
TIMELINE_BEAT_NUDGE_BEATS = 4       # consecutive such beats before nudging
TIMELINE_BEAT_NUDGE_RATE = 0.010    # seconds of phase pulled in per second
# DIAGNOSTIC ONLY (deliberately not a veto). A confident live clock insisting
# on a tempo that is neither the artifact's nor an octave of it looks like the
# signal to hand the beat back on. Measured on logs/eval_cache, it is not: the
# longest continuous non-octave disagreement on songs whose grid is RIGHT runs
# to 59 s, vs 14 s on the one song eval_show flags as mismatched — and on that
# flagged song the kick onsets sit on the ARTIFACT's grid (70% inside 60 ms),
# so the live estimator was the wrong one there too. Held this long, the
# disagreement is logged once per song and the grid keeps the beat. Refusing a
# grid needs better evidence than the tracker being replaced (onset alignment,
# over more than ten songs) — until then _grid_vouches, the artifact's own
# offline self-assessment, is the only thing that can decline it.
TIMELINE_BEAT_DISAGREE_S = 8.0

# ── Ceremony timeline (R4 rank 1, normative) ──────────────────────────
# Bars before the planned slam at which each stage begins. The stage itself
# is derived by surfaces from drop_ceremony + bars_to_drop.
CEREMONY_TRENCH_BARS = 16.0  # room dim slide + palette lock + layer strip
CEREMONY_STRIP_BARS = 8.0    # strip layer two (lasers to one statement/dark)
CEREMONY_CONVERGE_BARS = 4.0 # all heads glide to FOCUS + booth->back fill
CEREMONY_BLINK_BARS = 1.0    # room-wide unison blinks on the beats
# THE GASP (-1 beat, all surfaces dark): the highest-value gesture and the
# most dangerous one. All three gates must pass or it silently degrades to
# blinks-into-slam — a missing gesture, never a wrong one.
GASP_MIN_CONF = 0.9          # timeline confidence floor
GASP_CONFIRM_MAX_AGE_S = 3.0 # fingerprint re-confirm age allowed at -4 bars
GASP_PER_SONG = 1            # novelty budget (plan may lower, never raise)
# Ceremony gating and degradation.
CEREMONY_MIN_CONF = 0.6      # below this no ceremony arms at all
CEREMONY_ABORT_CONF = 0.5    # mid-ceremony sag below this = abort (1-bar ease)
CEREMONY3_PER_HOUR = 4       # level-3 budget, scaled by the night arc
BREAKDOWN_PREDIM = 0.85      # pre-dim level 1 bar before a known breakdown

# ── Drop sustain phase (dnb / dubstep / house bloom) ──────────────────
# Unknown section end: the sustain holds until the room's raw loudness sits
# under SUSTAIN_COLLAPSE_LOUD for SUSTAIN_COLLAPSE_S, hard-capped at
# SUSTAIN_MAX_S. A locked timeline uses the known section boundary instead.
SUSTAIN_COLLAPSE_LOUD = 0.30
SUSTAIN_COLLAPSE_S = 1.0
SUSTAIN_MAX_S = 60.0

# ── Live profile guess (no lock) ──────────────────────────────────────
PROFILE_GUESS_DWELL_S = 3.0  # the guess must hold this long before it commits

# ── Moments (one-shot gestures over the running look) ─────────────────
MOMENT_MIN_BEATS = 32        # minimum spacing (plan budgets may override)

# ── Night arc (warmup / peak / wind-down governor) ────────────────────
# (hour, level) pairs; hours > 24 mean past midnight. Piecewise-linear on the
# wall clock, overridable live via POST /show/arc/{v} (or /show/arc/auto).
NIGHT_ARC_SCHEDULE = (
    (21.0, 0.35),   # doors: warm-up floor
    (23.0, 0.75),   # filling
    (24.5, 1.00),   # peak window opens (00:30)
    (26.5, 1.00),   # peak window closes (02:30)
    (28.0, 0.40),   # wind-down (04:00)
)

# ── Wub follower (analyzer-side, published as AudioState.wub) ─────────
WUB_FREQ_LO = 40.0
WUB_FREQ_HI = 120.0

# ══════════════════════════════════════════════════════════════════════
# TEAM C — LASER MOMENTS v4 (CHOREOGRAPHY.md §8.5; docs/research/RB-laser)
# ══════════════════════════════════════════════════════════════════════
# Every key below is read through getattr with the same default, so an older
# config.py degrades the lasers to the v2/v3 cue grammar instead of breaking.
# The structural ceilings (speed 220, strobe 10 Hz, the Y band clamp) stay
# hard-coded in dmx/laser.py — nothing here can raise them.

# ── Bench pattern tags (laser_test.py prints a paste block for this) ──
# Every NEW CH5/CH16 byte is a clone-wheel unknown (RB risks): the values
# below are labelled GUESSES that make the new cues render *something* safe;
# the bench session ('circle' / 'drawtest' / 'yfliptest' / 'whiptest' /
# 'extent' commands, then 'tags') replaces this dict with measured facts.
LASER_PATTERN_TAGS = {  # bench-measured 2026-08-21 by laser_bench_wizard.py
    'angle_sweep_ladder': [[0.25, 'c'], [0.5, 'a'], [1.0, 's'], [2.0, 's'], [4.0, 's']],
    'angle_sweep_max_bars': 1.0,
    'angle_sweep_max_rate_smooth': 4.0,
    'angle_sweep_max_rate_usable': 4.0,
    'angle_sweep_min_bars': 0.25,
    'angle_sweep_min_rate_smooth': 1.0,
    'angle_sweep_min_rate_usable': 0.5,
    'angle_sweep_rate_units': 'half_turns_per_bar_at_90bpm',
    'chop_min_note': '1/16',
    'chop_verified': True,
    'circle_sel': 0.0,
    'circle_verified': True,
    'dot_grid_sel': 0.2,
    'dot_scatter_sel': 0.2,
    'dots:100': 'triangle_vertices fan - bench-measured 2026-08-21 (fanlike)',
    'dots:112': 'dotted_triangle fan - bench-measured 2026-08-21 (fanlike)',
    'dots:120': 'finer_dotted_triangle fan - bench-measured 2026-08-21 (fanlike)',
    'dots:132': 'square_vertices fan - bench-measured 2026-08-21 (fanlike)',
    'dots:140': 'dotted_square fan - bench-measured 2026-08-21 (fanlike)',
    'dots:16': 'two_dots fan - bench-measured 2026-08-21 (fanlike)',
    'dots:160': 'two_dotted_circles fan - bench-measured 2026-08-21 (fanlike)',
    'dots:172': 'dotted_quarter_circle fan - bench-measured 2026-08-21 (fanlike)',
    'dots:20': 'four_dots flat line - bench-measured 2026-08-21 (line)',
    'dots:200': 'dotted_semicircle fan - bench-measured 2026-08-21 (fanlike)',
    'dots:212': 'dotted_circle flat line - bench-measured 2026-08-21 (line)',
    'dots:220': 'finer_dotted_circle fan - bench-measured 2026-08-21 (fanlike)',
    'dots:232': 'pentagon_vertices fan - bench-measured 2026-08-21 (fanlike)',
    'dots:240': 'hexagon_vertices fan - bench-measured 2026-08-21 (fanlike)',
    'dots:252': 'octagon_vertices fan - bench-measured 2026-08-21 (fanlike)',
    'dots:32': '8_dots flat line - bench-measured 2026-08-21 (line)',
    'dots:40': '12_dots flat line - bench-measured 2026-08-21 (line)',
    'dots:52': '16_dots flat line - bench-measured 2026-08-21 (line)',
    'dots:60': '20_dots flat line - bench-measured 2026-08-21 (line)',
    'dots:72': '24_dots flat line - bench-measured 2026-08-21 (line)',
    'dots:80': '28_dots flat line - bench-measured 2026-08-21 (line)',
    'dots_verified': False,
    'draw_manual_hi': 63,
    'draw_manual_lo': 2,
    'draw_verified': False,
    'edge:0': 'line_with_endpoints flat line - bench-measured 2026-08-21 (line)',
    'edge:120': 'two_dashed_line_fans fan - bench-measured 2026-08-21 (fanlike)',
    'edge:132': 'triangle_with_vertices fan - bench-measured 2026-08-21 (fanlike)',
    'edge:140': 'square_with_vertices fan - bench-measured 2026-08-21 (fanlike)',
    'edge:152': 'pentagon_with_vertices fan - bench-measured 2026-08-21 (fanlike)',
    'edge:160': 'hexagon_with_vertices fan - bench-measured 2026-08-21 (fanlike)',
    'edge:172': 'octagon_with_vertices fan - bench-measured 2026-08-21 (fanlike)',
    'edge:180': 'circle_with_points fan - bench-measured 2026-08-21 (fanlike)',
    'edge:192': 'dashed_circle fan - bench-measured 2026-08-21 (fanlike)',
    'edge:20': 'fan_with_fill fan - bench-measured 2026-08-21 (fanlike)',
    'edge:200': 'coarse_dashed_circle fan - bench-measured 2026-08-21 (fanlike)',
    'edge:220': 'dashed_semicircle fan - bench-measured 2026-08-21 (fanlike)',
    'edge:232': 'dashed_quarter_circle fan - bench-measured 2026-08-21 (fanlike)',
    'edge:240': 'semicircle_with_endpoints fan - bench-measured 2026-08-21 (fanlike)',
    'edge:252': 'quarter_circle_with_endpoints fan - bench-measured 2026-08-21 (fanlike)',
    'edge:32': 'two_dashes_on_the_same_level fan - bench-measured 2026-08-21 (fanlike)',
    'edge:40': 'dashed_line_fan fan - bench-measured 2026-08-21 (fanlike)',
    'edge:52': 'finer_dashed_line_fan fan - bench-measured 2026-08-21 (fanlike)',
    'edge:60': 'even_finer_dashed_line_fan fan - bench-measured 2026-08-21 (fanlike)',
    'edge:72': 'finest_dashed_line_fan fan - bench-measured 2026-08-21 (fanlike)',
    'gate_min_frames': 3,
    'geo:0': 'circle bench-verified - rotation-invariant, extent-safe',
    'geo:100': 'arch fan - bench-measured 2026-08-21 (fanlike)',
    'geo:108': 'double_arch fan - bench-measured 2026-08-21 (fanlike)',
    'geo:116': 'short_line flat line - bench-measured 2026-08-21 (line)',
    'geo:12': 'line flat line - bench-measured 2026-08-21 (line)',
    'geo:132': 'snowflake fan - bench-measured 2026-08-21 (fanlike)',
    'geo:140': 'clock fan - bench-measured 2026-08-21 (fanlike)',
    'geo:152': 'ring_of_triangles fan - bench-measured 2026-08-21 (fanlike)',
    'geo:16': 'squiggly_circle fan - bench-measured 2026-08-21 (fanlike)',
    'geo:160': 'tri_blade_propeller fan - bench-measured 2026-08-21 (fanlike)',
    'geo:168': 'half_arch fan - bench-measured 2026-08-21 (fanlike)',
    'geo:172': 'plus fan - bench-measured 2026-08-21 (fanlike)',
    'geo:176': 'hourglass fan - bench-measured 2026-08-21 (fanlike)',
    'geo:192': 'four_squares fan - bench-measured 2026-08-21 (fanlike)',
    'geo:196': 'line_of_squares flat line - bench-measured 2026-08-21 (line)',
    'geo:20': 'spiral fan - bench-measured 2026-08-21 (fanlike)',
    'geo:200': 'wide_rectangle flat line - bench-measured 2026-08-21 (line)',
    'geo:208': 'two_wide_rectangles fan - bench-measured 2026-08-21 (fanlike)',
    'geo:212': 'segmented_circle fan - bench-measured 2026-08-21 (fanlike)',
    'geo:216': 'dashed_line flat line - bench-measured 2026-08-21 (line)',
    'geo:220': 'two_lines fan - bench-measured 2026-08-21 (fanlike)',
    'geo:228': 'v_shape fan - bench-measured 2026-08-21 (fanlike)',
    'geo:232': 'x_cross fan - bench-measured 2026-08-21 (fanlike)',
    'geo:236': 'thin_plus fan - bench-measured 2026-08-21 (fanlike)',
    'geo:28': 'saw_wheel fan - bench-measured 2026-08-21 (fanlike)',
    'geo:36': 'spiky_circle fan - bench-measured 2026-08-21 (fanlike)',
    'geo:48': 'flower fan - bench-measured 2026-08-21 (fanlike)',
    'geo:52': 'heart fan - bench-measured 2026-08-21 (fanlike)',
    'geo:56': 'triangle fan - bench-measured 2026-08-21 (fanlike)',
    'geo:60': 'square fan - bench-measured 2026-08-21 (fanlike)',
    'geo:68': 'diamond fan - bench-measured 2026-08-21 (fanlike)',
    'geo:72': 'pentagon fan - bench-measured 2026-08-21 (fanlike)',
    'geo:76': 'octagon fan - bench-measured 2026-08-21 (fanlike)',
    'geo:8': 'dashed_elipse fan - bench-measured 2026-08-21 (fanlike)',
    'geo:80': 'pinwheel fan - bench-measured 2026-08-21 (fanlike)',
    'geo:88': 'picture_frame fan - bench-measured 2026-08-21 (fanlike)',
    'geo:92': 'four_point_star fan - bench-measured 2026-08-21 (fanlike)',
    'geo:96': 'star fan - bench-measured 2026-08-21 (fanlike)',
    'ladder_measured': '2026-08-21',
    'seg16_color': 186,
    'seg32_color': 232,
    'seg_verified': True,
    'spin_ladder': [[0.15, 's'], [0.45, 's'], [0.8, 's']],
    'spin_min_speed_smooth': 0.15,
    'spin_min_speed_usable': 0.15,
    'wheel_dots': {'12_dots': 40, '16_dots': 52, '20_dots': 60, '24_dots': 72, '28_dots': 80, '8_dots': 32, 'dotted_circle': 212, 'dotted_quarter_circle': 172, 'dotted_semicircle': 200, 'dotted_square': 140, 'dotted_triangle': 112, 'finer_dotted_circle': 220, 'finer_dotted_triangle': 120, 'four_dots': 20, 'hexagon_vertices': 240, 'octagon_vertices': 252, 'pentagon_vertices': 232, 'square_vertices': 132, 'triangle_vertices': 100, 'two_dots': 16, 'two_dotted_circles': 160},
    'wheel_edge': {'circle_with_points': 180, 'coarse_dashed_circle': 200, 'dashed_circle': 192, 'dashed_line_fan': 40, 'dashed_quarter_circle': 232, 'dashed_semicircle': 220, 'even_finer_dashed_line_fan': 60, 'fan_with_fill': 20, 'finer_dashed_line_fan': 52, 'finest_dashed_line_fan': 72, 'hexagon_with_vertices': 160, 'line_with_endpoints': 0, 'octagon_with_vertices': 172, 'pentagon_with_vertices': 152, 'quarter_circle_with_endpoints': 252, 'semicircle_with_endpoints': 240, 'square_with_vertices': 140, 'triangle_with_vertices': 132, 'two_dashed_line_fans': 120, 'two_dashes_on_the_same_level': 32},
    'wheel_geo': {'arch': 100, 'clock': 140, 'dashed_elipse': 8, 'dashed_line': 216, 'diamond': 68, 'double_arch': 108, 'ellipse': 0, 'flower': 48, 'four_point_star': 92, 'four_squares': 192, 'half_arch': 168, 'heart': 52, 'hourglass': 176, 'line': 12, 'line_of_squares': 196, 'octagon': 76, 'pentagon': 72, 'picture_frame': 88, 'pinwheel': 80, 'plus': 172, 'ring_of_triangles': 152, 'saw_wheel': 28, 'segmented_circle': 212, 'short_line': 116, 'snowflake': 132, 'spiky_circle': 36, 'spiral': 20, 'square': 60, 'squiggly_circle': 16, 'star': 96, 'thin_plus': 236, 'tri_blade_propeller': 160, 'triangle': 56, 'two_lines': 220, 'two_wide_rectangles': 208, 'v_shape': 228, 'wide_rectangle': 200, 'x_cross': 232},
    'whip_x_hi': 0.7,
    'whip_x_lo': 0.3,
    'whiptest_verified': True,
    'x_sweep_ladder': [[1.0, 'c'], [2.0, 'c'], [4.0, 'c'], [8.0, 'c'], [16.0, 'c']],
    'x_sweep_max_bytes_per_frame_smooth': None,
    'x_sweep_min_bytes_per_frame_smooth': None,
    'x_sweep_min_bytes_per_frame_usable': None,
    'x_travel_max_span_per_beat': 0.6,
    'y_band_recal_date': '2026-08-21',
    'y_fixture_out_of_range': False,
    'y_step_ladder': [[0.125, 'c'], [0.25, 'c'], [0.5, 'a'], [1.0, 's'], [2.0, 's']],
    'y_step_max_bytes_per_frame_smooth': 2.0,
    'y_step_min_bytes_per_frame_smooth': 1.0,
    'y_step_min_bytes_per_frame_usable': 0.5,
    'y_step_smooth': True,
    'y_travel_max_span_per_beat': 1.0,
    'yflip_clean': True,
    'yflip_verified': True,
}

# ── Extent rule table (CHOREOGRAPHY 8.5: size ceiling vs rotation) ────
# The CH14 clamp constrains the pattern CENTER, not its extents — a large
# pattern rotated toward vertical dips below center by ~half its projected
# height. Rows are (dev_hi, half_span): for rotation deviation-from-horizontal
# dev in 0..1 (0 = flat, 1 = vertical; continuous spin counts as worst-case
# 1.0), a full-size pattern's half-extent is half_span in units of the
# calibrated Y band. The structural rule in dmx/laser.py caps CH8 so that
# y_norm - half_span(dev) * size_norm >= 0 (the band floor) on every frame,
# setters AND blit. CONSERVATIVE PLACEHOLDER until the bench 'extent' session
# measures the real spans — config may retune the table, but dmx/laser.py
# clamps half_span into [0.02, 2.0] so a typo cannot delete the rule.
LASER_EXTENT_RULE = [  # bench-measured 2026-08-21 by laser_bench_wizard.py
    (0.15, 0.050),
    (0.65, 1.833),
    (1.01, 1.986),
]
LASER_EXTENT_MIN_SIZE = 0.08   # the cap never crushes a lit pattern below
                               # this (a zero-scan dot concentrates power —
                               # the "hot beam" RB bans outright)

# ── Coordination law (RB: lasers support by default, lead in 4 places) ─
LASER_SUPPORT_DUTY_MAX = 0.30  # fast-gesture + hero duty ceiling across the
                               # night; new gestures are refused above it
LASER_HERO_PHRASE_EVERY = 4    # scissor hero: 1 phrase in every 4 peak phrases
LASER_PILLARS_PER_NIGHT = 1    # M10 dueling pillars novelty budget
LASER_NIGHT_S = 21600.0        # the "night" window for per-night budgets (6 h)
LASER_SHEET_PER_HOUR = 2       # M1 sheet-descend hero budget (RB: <= 2/hour)
LASER_SHEET_MIN_CONF = 0.75    # M1 gate: ceremony >= 2 AND conf >= this

# ══════════════════════════════════════════════════════════════════════
# TEAM T1 — AUTHORED LASER CUE (RL-BRIEF 4.4; dmx/laser_authored.py)
# ══════════════════════════════════════════════════════════════════════
# The `authored` cue walks a pre-expanded per-step schedule by song
# position inside the 40 Hz DMX thread. Every key here is read through
# getattr with the same default, so removing this block degrades the
# lasers to the 15-cue registry instead of breaking.

# How far AHEAD of the song instant the schedule is read (RL-BRIEF Q7).
# MEASURED-COMPOSED, not guessed:
#     transport, LASER_BEAT_LEAD_S (R1)              52.0 ms
#   + mean sampling lateness at DMX_FPS = 40         12.5 ms   = 64.5 ms
#     R1 end-to-end measured laser path           72 .. 78 ms
#   + our sampling term (R1 could not see it)        12.5 ms   = 84.5..90.5
# The schedule path has no accent_due() to add half a poll period for it,
# so the sampling term has to be in the constant. 0.075 s sits inside R1's
# band and one half-frame above the configured transport; the residual
# (which end of R1's 6 ms band THIS room is) is a bench calibration — film
# the rig against a click track — not a code change.
LASER_SCHEDULE_LEAD_S = 0.075
# THE ONE DEFINITION. The TIMECODE v2.0 block further down used to
# re-state this key at the same value; the duplicate is gone, because
# Python takes the LAST assignment and the copy would have silently
# owned the number the moment the two disagreed.

# The bench-tag GATE is data, not code: dmx/laser_bench.json holds every
# pattern byte, colour byte and channel capability with a `verified` flag
# and a named REASON, and an unverified byte is refused. Point this
# somewhere else to swap tables; leave it None for the shipped one.
LASER_BENCH_TABLE = None
# The direct unlock door for anything LASER_PATTERN_TAGS has no key for:
#   {"patterns": {"cone": True}, "colors": {"seg16": True},
#    "capabilities": {"yflip_cut": True, "pattern_chop": True}}
# Unlocking after the user's bench session is an edit HERE (or in
# LASER_PATTERN_TAGS), never a code change.
LASER_BENCH_VERIFIED = {
    'capabilities': {'pattern_chop': True, 'x_travel': True,
                     'yflip_cut': True},
    'colors': {'seg16': True, 'seg32': True},
    'patterns': {'cone': True},
}
# CH13 stepping visibility at 40 fps was measured by the 2026-08-21 bench
# session (LASER_PATTERN_TAGS x_travel_max_span_per_beat 0.6, whiptest
# verified): continuous X travel is capped at this many spans per beat
# (envelope P6). x_travel_cap() takes min(tag, this), so the placeholder
# 0.4 here clamped every generative `rel` sweep a span below the measured
# room (revise_ot_v22 P2-3).
LASER_X_TRAVEL_MAX_SPAN_PER_BEAT = 0.6

# ══════════════════════════════════════════════════════════════════════
# TEAM A — DIRECTOR CORE v4 (CHOREOGRAPHY.md §8.3/§8.4; docs/research/
# RC-droparch + RD-variety). Every key is read through getattr with the
# same default, so removing this block degrades the Director to the v3
# grammar instead of breaking it. With DROP_ARCS_ENABLED = False every
# ShowFrame arc field keeps its frozen default and the drop envelope is
# byte-for-byte the v3 machine (the drop_arc=='' identity gate).
# ══════════════════════════════════════════════════════════════════════

# ── Drop arcs (8.3: the "drop dies after seconds" fix) ────────────────
DROP_ARCS_ENABLED = True       # False = no arc ever assigned (v3 exactly)
DROP_ARC_BLOCK_BARS = 8        # the block cell: IMPACT/RIDE/FILL/SWITCH clock

# ── Auto-extend (RC rec 4): unlocked sustain = loudness-HOLD ──────────
# Locked keeps the artifact section end verbatim. Unlocked (arc running):
# sustain persists while loud >= SUSTAIN_HOLD_LOUD with a grace window; the
# collapse rule (SUSTAIN_COLLAPSE_*) stays unchanged underneath; hard cap in
# BARS (converts via the current beat period), covering the corpus p90=32
# with headroom. Without an arc the old SUSTAIN_MAX_S semantics hold (v3).
SUSTAIN_HOLD_LOUD = 0.45
SUSTAIN_HOLD_GRACE_S = 1.5
SUSTAIN_MAX_BARS = 48
# Heuristic promotion: a non-sustain profile still loud when the 8 s tail
# would end re-enters sustain at PROMOTE_LEVEL with the arc running — the
# single change that stops unknown-song drops from dying at 11 s (RC rec 4).
SUSTAIN_PROMOTE_LOUD = 0.55
SUSTAIN_PROMOTE_LEVEL = 0.6

# ── BIG DROP (RC rec 5: manual extend/escalate; dashboard/APC/POST) ───
BIGDROP_DEBOUNCE_S = 2.0       # wall-clock debounce on the operator button
BIGDROP_EXTEND_BARS = 16       # sustain extension per press (during a drop)

# ── Second wind (RC rec 6: paired drops keep the room hot) ────────────
SECOND_WIND_BARS = 32          # next planned drop within this = hand to PEAK
SECOND_WIND_FLOOR_BOOST = 0.1  # cruise-floor lift surfaces apply meanwhile

# ── Re-slam exceptions (RC rec 7, high-tier only) ─────────────────────
RESLAM_MIN_BARS = 8            # a high-tier slam this far into a sustain
                               # re-enters IMPACT (escalation +1, blocks reset)

# ── Steady-state variety, Director side (8.4 / RD R2+R4) ──────────────
LOOK_PEAK_ENTER = 0.70         # groove->peak energy hysteresis (RD R2a);
LOOK_PEAK_EXIT = 0.58          #   ENERGY_PEAK_THRESHOLD stays the surfaces'
                               #   own "run hot" knob, untouched
MOMENT_FALLBACK_BARS = 8       # groove/peak bars without a moment/fill before
                               # the Director injects call_response/room_wave

# ══════════════════════════════════════════════════════════════════════
# TEAM R — CAST THE SHOW (CHOREOGRAPHY.md §8.2/§8.4/§8.5; annexes RA/RB/RD
# deployment prescriptions). Ring recast + Director hero scheduling. Every
# key is read through getattr with the same default — removing this block
# keeps the recast rings but degrades the hero slots to their contract
# defaults, never breaks.
# ══════════════════════════════════════════════════════════════════════
# ── Scissor hero (RB M3 / hero H2): 1 designated peak phrase in every
# LASER_HERO_PHRASE_EVERY (TEAM C block above), Director-cast — NOT a ring
# member. The supporting cast holds its breath:
SCISSOR_HERO_MOVER_DIM = 0.15  # movers freeze on WALL at this dim
SCISSOR_HERO_CEILING_DIM = 0.4 # ceiling factor folded into room_dim
SCISSOR_HERO_PER_HOUR = 6      # novelty price ON TOP of the 1-in-4 cadence
                               # (night-arc scaled like every budget)
# ── Pillars hero (RB M10 / hero H3): cast over the deep ring, priced
# <= 1/night Director-side AND in the cue's own DUTY ledger.
PILLARS_MIN_NIGHT_ARC = 0.5    # 'deepest breakdown of the night' proxy: the
                               # slot only opens once the night has warmed

# ══════════════════════════════════════════════════════════════════════
# TEAM A — v4 BUSKING CORE (BUSKING.md section 1; annexes
# docs/research/RE-apc-mk2.md + RF-buskui.md). The manual override layer:
# momentaries with a server-side dead-man, drop sequences, poses,
# per-surface dims and the published `busk` block both surfaces render
# from. Every key is read through getattr with the same default, so an
# older config still loads; BUSK_ENABLED = False refuses every busk
# command and keeps every busk ShowFrame field at its frozen default —
# the v4-wave-1 Director exactly.
# ══════════════════════════════════════════════════════════════════════

BUSK_ENABLED = True            # False = the whole override layer refuses

# ── Momentaries (BUSKING 1.3 / 3): hold-only, never latchable ─────────
# The dead-man is the SAFETY mechanism, not the client's release: a lost
# pointerup, a discarded tab, a slept tablet or an unplugged APC must not
# leave a strobe on the rig. Clients ping at BUSK_KEEPALIVE_HZ while held;
# the Director releases anything not re-pinged inside the window.
BUSK_DEADMAN_MS = 500          # auto-release after the last keepalive
BUSK_KEEPALIVE_HZ = 5.0        # documented client ping rate (surfaces read it)
BUSK_GASP_BEATS = 1.0          # GASP-safe: beat-quantized, exactly one beat
BUSK_GASP_MIN_GAP_S = 1.5      # no second gasp inside this (one press = one
                               # gasp; a held pad can never machine-gun the room)

# ── Manual moments (BUSKING 1.6) ──────────────────────────────────────
# A hand-fired one-shot is quantized to the next boundary so it still lands
# ON something musical. In BEATS: 1 = the next beat (the default — a busk
# pad that waited up to eight bars would not be a busking control), 4 = the
# next bar, 0 = fire immediately. The PLAN's moments stay phrase-placed by
# the compiler, untouched by this knob.
BUSK_MOMENT_QUANT_BEATS = 1.0

# ── Levels (BUSKING 1.8/1.9) ──────────────────────────────────────────
BUSK_DIM_MIN = 0.0             # per-surface dims: multiplicative under the
BUSK_DIM_MAX = 1.0             # grand master, panic still wins
BUSK_STROBE_RATE_MIN = 0.0     # scales AUTHORED gesture rates only; the
BUSK_STROBE_RATE_MAX = 1.0     # structural 10 Hz / fixture caps stay underneath
BUSK_SPEED_MIN = 0.25          # motion_scale multiplier band (RF: 0.25-2.0);
BUSK_SPEED_MAX = 2.0           # lit-motion ceilings are untouched by it

# ── Drop sequences (BUSKING 1.4; CHOREOGRAPHY 8.3 arcs) ───────────────
# Pad -> arc. seq 1 = the default arc path (the profile's own cycle), 6 =
# BIG DROP alias, 7-8 stay unauthored (dark pads). The 8x8 semantic map is
# FROZEN (RE risk: pads may light up later, never move), so a future arc
# lands on 7/8 here rather than moving anything.
BUSK_DROP_SEQ_ARCS = {2: "chase", 3: "strobe", 4: "canopy", 5: "wub"}

# ── Pad banks (RF: the scene column = pages A-H) ──────────────────────
BUSK_BANKS = 8

# ══════════════════════════════════════════════════════════════════════
# TEAM J — v4.3 JAM MAP v2 + JAM MODE (BUSKING.md section 5 — the
# user-ordered remap + the semi-auto instrument). Read by show/director.py
# (JamConductor + the per-fixture tap/hold layer) and dmx/mover_programs.py
# (the _fx render hooks); every knob is read through getattr with these
# defaults, so an older config still loads.
# ══════════════════════════════════════════════════════════════════════

# Tap vs hold: a pad released inside this window is a TAP (the quantized
# impact/flash); held past it, the pad is a HOLD (solo / the altitude's
# sustained form) under the same dead-man the momentaries use.
JAM_HOLD_MS = 150

# Per-fixture flash pop window (the published busk_flash lifetime): long
# enough that a 40 Hz DMX consumer never misses it, short enough to read
# as a pop, not a hold.
JAM_FLASH_MS = 150

# Solo-hold: the show dims to this around the soloed head (§5: "solo-hold
# it lit while the show dims 0.3 around it"). Movers apply it per-head in
# _fx (the soloed head never pays it); ceiling/lasers ride the published
# per-surface dims.
JAM_SOLO_DIM = 0.3

# JAM ECHO (§5.1): the loop locks when the tap pattern repeats for >= 2
# bars with inter-tap intervals matching within this tolerance AFTER
# 16th-quantization.
JAM_ECHO_TOL_MS = 80

# Jam budgets (§5.1: altitude 7-8 spend real budget; a starved budget
# DEGRADES the altitude, never silences it). Priced through the same
# _NoveltyBudget ring the ceremonies use, scaled by the night arc; the
# alt-8 mini-slam additionally refuses when the room strobe budget reads
# spent (strobe_budget_left == 0).
JAM_SLAM_PER_10MIN = 6         # alt-8 mini-slams per rolling 10 minutes
JAM_ROOM_PER_10MIN = 12        # alt-7 room unison hits per rolling 10 min

# ══════════════════════════════════════════════════════════════════════
# TEAM B — APC mini mk2 BRIDGE (BUSKING.md §1.11, annex docs/research/
# RE-apc-mk2.md, normative). Read by the apc/ package and nothing else;
# soundserver constructs the thread fail-soft, so a missing module, a
# missing rtmidi, a device held by another process or no device at all
# leaves the show unchanged. APC_ENABLED = False never even attempts it.
# ══════════════════════════════════════════════════════════════════════
APC_ENABLED = True             # False = no MIDI thread at all (show unchanged)
APC_PORT_NAME = "APC mini mk2"  # SUBSTRING match: RtMidi appends the port index
                               # ("APC mini mk2 0"), and the device's second
                               # endpoint (MIDIIN2/MIDIOUT2) is always excluded
APC_TICK_HZ = 60               # bridge loop: drain-all + fader flush per tick
APC_LED_HZ = 20                # LED render cadence (shadow-diffed writes)
APC_FADER_MIN_MS = 100         # == the dashboard's MASTER_MIN_MS; MIDI has no
                               # release event, so the final value idle-flushes
APC_RESCAN_S = 2.0             # hot-plug probe while disconnected (WinMM has
                               # no callbacks; get_ports() re-queries fresh)
APC_ARM_CONFIRM_MS = 3000      # ARM two-step window IN THE BRIDGE: the Director
                               # arms instantly, so the surface owns the
                               # interlock (BUSKING §3 — every surface, always)

# ══════════════════════════════════════════════════════════════════════
# TEAM B — v4.2 BINARY GRAMMAR (CHOREOGRAPHY.md §9; user feedback
# 2026-08-18, normative). Every key is read through getattr with the same
# default, so an older config still loads; removing this block degrades
# the room to v4.1 behaviour (analog crossover melt everywhere, no
# down-zone authoring, LED strobe billed at lamp weight, v4.1 budgets).
# The structural caps (10 Hz house rule, fixture strobe/slew clamps) are
# hard-coded in the surfaces — nothing here can raise them.
# ══════════════════════════════════════════════════════════════════════

# ── 9.1 hard-cut intensity mode ───────────────────────────────────────
BINARY_CUT_ENERGY = 0.75     # crossover's odd/even melt becomes a hard 0<->1
                             # cut above this frame energy (peak-energy variant)
BINARY_GATE_MAX_HZ = 10.0    # per-head on/off CYCLE ceiling for every binary
                             # gesture, wall-clock; may only LOWER the
                             # structural 10 Hz in dmx/mover_programs.py

# ── 9.3 down_matrix — heads down, cycling on/off ──────────────────────
# The tilt band is PROGRAM space inside the user-calibrated window
# (MH_TILT_MIN/MAX) — beams into the crowd airspace, NOT the APRON
# floor-wash (which stays raw-calibrated + structurally clamped).
DOWN_ZONE_TILT_LO = 0.02
DOWN_ZONE_TILT_HI = 0.12
DOWN_ZONE_DIM_CAP = 0.85     # dimmer cap while a head's commanded tilt < 0.15

# ── 9.4 strobe-forward drops ──────────────────────────────────────────
LED_STROBE_WEIGHT = 0.5      # ceiling strobe-seconds bill the room strobe
                             # budget at this weight — metered separately
                             # from the lamps (the ceiling is the room's
                             # brightest strobe surface; use it as such)
# Mover strobe budget raises (show/profiles.py consumes; per-song seconds).
STROBE_BUDGET_RAISES = {"dubstep_bass": 14.0, "big_room": 11.0, "dnb": 9.0}
FULL_ROOM_STROBE_BARS = 16   # blocks may schedule ONE full-room strobe bar
                             # (movers + ceiling) per this many bars, within
                             # budget — the odd block's fill bar

# ══════════════════════════════════════════════════════════════════════
# TEAM T — TIMECODE (TIMECODE.md, normative; annexes docs/shows/*_timeline
# .json + _evidence.md). The hand-authored show: a designer writes what
# happens at 202.728 s and the room does exactly that.
#
# Every key is read through getattr with the same default, so an older
# config still loads. TIMECODE_ENABLED = False takes the whole layer off
# the air — the Director then never leaves its songlock-driven behaviour
# and renders exactly the v4.3 show, frame for frame. Deleting this block
# is the same thing with the defaults left on.
#
# Nothing here can raise a safety ceiling: budgets, the 10 Hz house rule,
# one-fast-voice, dark gaps, extent and the gasp gates all live in the
# surfaces and the Director's own budget machinery, underneath every cue.
# ══════════════════════════════════════════════════════════════════════
TIMECODE_ENABLED = False       # the old show files (docs/shows). choreo/songs has new shows for the same songs
TIMECODE_SHOWS_DIR = ""        # "" = <repo>/docs/shows

# ── Identity: which show file is THIS song? (v1.3) ────────────────────
# Primary identity is the fingerprint DB's CONTENT KEY, resolved from each
# show's source_file at registry load and compared against the live
# song_id (which IS that key). Names are the fallback, and the fallback is
# tolerant because the live title is a DISPLAY name: SongLock publishes
# the songbrain artifact's `name` when the song has been studied, and that
# name carries decoration the show file does not ("auto INZO -
# Overthinker" vs "INZO - Overthinker"). Exactly that mismatch made the
# hard lock structurally unreachable on the live rig while every gate
# harness — all of which fed clean synthetic titles — stayed green.
TIMECODE_TITLE_MIN_CHARS = 8   # a tolerant name match needs BOTH
                               # normalised names at least this long, and
                               # one an ANCHORED prefix/suffix of the
                               # other — decoration is added at the ends,
                               # a truncation is not ('Overthink' must not
                               # arm the Overthinker show). A tolerant
                               # match that would fit TWO registered shows
                               # is refused outright: a wrong show is
                               # worse than no show at all.

# ── The hard lock (TIMECODE.md §2) ────────────────────────────────────
# Anchor scoring is a cosine similarity between a live temporal-spectral
# patch and the one precomputed from the source WAV (show/timecode.py §3).
#
# EVERY NUMBER IN THIS BLOCK MOVED AT SIG v4 (2026-08-20, the room chain).
# The v4 patch subtracts the anchor's own local spectrum from each of its
# five windows, which cancels the speaker/room/mic transfer function — and
# with it the anchor's absolute spectral shape, which was most of what made
# a WRONG position look right. So the whole score scale moved DOWN together,
# true hits and rivals alike, and a bar calibrated for v3 would simply
# refuse every anchor. These are re-derived from the measured populations
# (logs/gate/roomchain_report.md), not scaled by eye:
#
#            correct alignment      best rival within +-3.5 s
#   v3       0.947 - 1.000          0.44 - 0.996      separation 0.03 median
#   v4       0.836 - 0.999          0.38 - 0.764      separation 0.41 median
#
# The bar an anchor must clear is PER ANCHOR: its own recorded rival plus
# CONFIRM_MARGIN, clamped into [CONFIRM, CONFIRM_MAX]. A fixed bar cannot
# work in both directions at once — Overthinker's breakdown anchor answers
# well above the floor to a position a second wrong (so a low fixed bar
# would confirm a lie), while its ambient-tail anchor is self-similar
# enough that a bar derived from the rival alone would be unreachable, and
# the one thing that anchor CAN do — agree with a position we already
# believe — would be lost.
#
# Chosen by sweeping (floor, margin) over all 18 anchors x 8 room
# conditions x 3 rooms = 270 measured confirms, plus the synthetic fixture
# in tests/test_timecode.py (whose live feed is coarsely requantised on
# purpose and is the tightest wrong-position case anywhere). The two
# populations at 0.62: 98.5% of correct alignments above it, 87% of
# wrong-position alignments below it — and the per-anchor rival term
# raises the bar further wherever that anchor's own source says it must.
# Going lower buys back one anchor (Overthinker's 26.667) at 15 dB SNR and
# costs 5x the wrong-position exposure; a missed confirm makes the hard
# lock WAIT, a false one makes it lie.
TIMECODE_ANCHOR_CONFIRM = 0.62    # the floor of that band  (v3: 0.86)
TIMECODE_ANCHOR_CONFIRM_MAX = 0.90   # ... and its ceiling  (v3: 0.97)
TIMECODE_CONFIRM_MARGIN = 0.06    # how far above its own rival an anchor
                                  # must score to confirm  (v3: 0.02). The
                                  # binding anchor is Angst's 113.500 —
                                  # authored on a near-silent bar, where
                                  # the room's own noise floor is most of
                                  # the published signal; it tolerates
                                  # 0.08 and no more.
TIMECODE_RESEED_WINDOW_S = 3.5    # how far either side a re-seed searches
TIMECODE_RESEED_MARGIN = 0.06     # a re-seed must beat BOTH the anchor's
                                  # own recorded rival and the runner-up in
                                  # the live search by this much — an
                                  # ambiguous anchor may confirm a position
                                  # but never move one. (v3: 0.03.) The
                                  # binding pair are Overthinker's two slam
                                  # anchors (90.668, 202.728): the OTHER
                                  # slam a couple of seconds away answers
                                  # 0.88 to them even under v4, leaving
                                  # 0.083 of honest headroom. Anything
                                  # larger refuses a re-seed those two
                                  # anchors can in fact make.
TIMECODE_MATCH_STEP_S = 0.01      # search resolution (10 ms)
TIMECODE_CONFIRM_MOVE_MIN = 0.012  # v1.1: how much better than STAYING PUT
                                  # the winning offset must score before a
                                  # confirm is allowed to move the position.
                                  # The samplers quantise to the analyzer's
                                  # 11.6 ms frame grid, so the last few ms
                                  # of a confirm scan are a plateau — and an
                                  # anchor over a slow pad is flat across
                                  # +-50 ms. Taking the argmax there applied
                                  # noise as a correction and dragged the
                                  # position 30-50 ms per confirm. A REAL
                                  # error still clears this easily: under v4
                                  # a 40 ms error costs 0.049 of score
                                  # (median), against a correct position's
                                  # own peak-minus-centre of 0.0004.
                                  # (v3: 0.004, against a 0.015 cost — the
                                  # same 4x ratio on a 3x steeper curve.)

# ── Per-anchor live-convention calibration (v1.2, gate2 residual) ─────
#
# The offline expectation is built from the analyzer's RAW band magnitudes;
# what the room actually publishes is those bands after the AGC envelope and
# a uint8 truncation. Over a pad the two are the same shape and the anchor's
# alignment peak sits on zero. At a SHARP attack they are not: the AGC's
# scale_ref jumps on the transient frame, the truncation rounds the quiet
# bands differently either side of it, and the peak of the similarity curve
# moves — measured, up to +20 ms (Angst's 105.769 one-bar kill) while every
# Overthinker anchor stays inside +-1 ms.
#
# That skew is a CONSTANT of the anchor, not a live error, so it is measured
# once at precompute (build_expectations -> AnchorExpectations.skew) and
# subtracted by AnchorMatcher.confirm(). The designer never has to know which
# of their instants are attack-sensitive.
TIMECODE_CAL_SCAN_HALF_S = 0.12   # how far either side of the authored
                                  # instant the calibration scan looks
                                  # (~10 analyzer frames; every measured
                                  # skew to date is inside +-20 ms)
TIMECODE_CAL_STEP_S = 0.001       # calibration resolution. Finer than the
                                  # matcher's 10 ms search on purpose: this
                                  # is a measurement, not a search, and the
                                  # argmax plateau's MIDPOINT is the estimate
TIMECODE_CAL_MAX_S = 0.040        # a skew larger than ~3.5 analyzer frames
                                  # is not a transient-response mismatch, it
                                  # is a bad anchor. Refused (calibration 0)
                                  # and reported by the validator.
TIMECODE_CAL_MIN_SLOPE = 0.005    # resolvability floor: an anchor whose own
                                  # curve is flatter than this across the
                                  # scan cannot measure its own skew, so it
                                  # gets none. 0 = use CONFIRM_MOVE_MIN, the
                                  # same bar confirm() uses to decide the
                                  # anchor may move the position at all.
                                  # v4 UNPINS the two: under v3 the same
                                  # number served both because the same
                                  # curve was being read, but v4's patch is
                                  # a DIFFERENCE of windows, so the curve is
                                  # ~3x steeper at a real error while its
                                  # peak-minus-centre at a CORRECT position
                                  # stays near zero. MOVE_MIN has to sit
                                  # above the live scatter (0.012); the
                                  # calibration is an offline measurement on
                                  # a noiseless file and only has to sit
                                  # above ITS scatter. Holding it at 0.012
                                  # would leave Angst's 105.769 one-bar kill
                                  # (slope 0.0078, peak +15 ms) uncalibrated
                                  # — exactly the anchor v1.2 exists for.

TIMECODE_ANCHOR_WEAK_RIVAL = 0.84  # validate/anchors flag anchors whose own
                                  # source answers this well a second away.
                                  # v4: CONFIRM_MAX - CONFIRM_MARGIN, i.e.
                                  # exactly the rival above which the bar
                                  # HAS to be clamped — such an anchor can
                                  # agree with a position but must never be
                                  # allowed to choose one. (v3: 0.97, the
                                  # same relation on the old scale.)
TIMECODE_BAND_BUFFER_S = 10.0     # live band ring: must cover the re-seed
                                  # window plus the patch (3.5 + 0.9 s)
TIMECODE_REFINE_MIN_CONF = 0.5    # songlock confidence needed to even start
                                  # REFINING (the fingerprint still has to
                                  # believe it knows the song)
TIMECODE_LOCK_CONF = 0.98         # timeline_conf pinned here while
                                  # LOCKED_HARD (§2: "pinned high")
TIMECODE_NUDGE_MAX_MS = 20.0      # §2's micro phase nudge cap, per anchor
TIMECODE_END_GRACE_S = 8.0        # exit 3: past the file's own end by this
TIMECODE_SILENCE_EXIT_S = 10.0    # exit 4: total silence for this long
TIMECODE_REARM_COOLDOWN_S = 30.0  # after ANY exit, that song may not re-arm
                                  # for this long — an exit is a decision
                                  # about the song, and the tracker is still
                                  # sitting on the same confident lock

# ── v1.5: ask the anchor the ring still remembers ─────────────────────
#
# The arm time used to depend on which side of ONE instant songlock's
# recognition happened to land. Overthinker's first anchor is at 5.335 s;
# the engine asked "the first anchor still AHEAD of us", so a lock at
# 5.8 s armed the show at 6.0 s and a lock at 6.5 s armed it at 27.0 s.
# Six real-server boots, three each side, nothing else different
# (logs/gate/timecode_gate4.json). The 21-second cliff was never a lack of
# evidence: TIMECODE_BAND_BUFFER_S of live audio is still in the ring, so
# at a 7 s lock that anchor's whole patch AND its whole ±tol search are
# sitting in memory, already recorded.
#
# So the engine now prefers the oldest anchor it has NOT yet asked whose
# confirm scan is still fully resident in the ring, and falls back to the
# first anchor ahead when nothing behind it can be answered any more. What
# an answer IS does not change: same AnchorMatcher.confirm, same per-anchor
# bar, same calibration, same confirm_n, and the residency test is strictly
# stronger than the readiness a live confirm clears — a retro confirm is
# never scored on less evidence than a live one. An anchor is asked once
# and once only (its audio lingering in the ring does not make it two
# witnesses).
#
# False = the pre-v1.5 rule, exactly. Kept because "arm later" is a
# survivable failure and this is the switch you want at 22:00 if the retro
# path is ever suspected; there is no other way back to it.
TIMECODE_RETRO_CONFIRM = True

# ── v1.5: the tracker's dissent, under a healthy hard lock ────────────
#
# §2 disables rivals and demotion under LOCKED_HARD on purpose, so when the
# stream moves on the room keeps conducting the authored show — for up to
# four minutes, by design, until RE-SEARCH/panic/end+grace/silence. Gate 4
# measured the consequence: the tracker named the new song at ~7.4 s and
# NOW PLAYING kept publishing the old one for 23 s, with no way to see the
# disagreement except by comparing two fields of the same payload by eye.
#
# The Director now publishes a `tracker_disagrees` advisory (its own key,
# NOT the WHY-NOT channel — the show IS driving the room here, correctly)
# once the tracker has confidently named a different song for this long.
# Long enough that a song change, a needle drop or a one-second rival does
# not flicker the chip; short enough that the operator learns it while the
# night is still fixable. The confidence bar is TIMECODE_REFINE_MIN_CONF —
# i.e. the advisory fires exactly when the tracker has found something the
# engine WOULD have armed on, had the room not already been conducting.
TIMECODE_DISAGREE_S = 3.0

# ── Playback (TIMECODE.md §3) ─────────────────────────────────────────
TIMECODE_PREVIEW_TOL_S = 0.2   # /show/timecode/{song}/preview/{t} fires the
                               # one-shots within this of t (state cues are
                               # always rebuilt from the start)
TIMECODE_LOG_MAX = 512         # fired-cue records kept for the dashboard

# ══════════════════════════════════════════════════════════════════════
# TEAM T — TIMECODE v2.0: THE AUTHORED SHOW OWNS THE CLOCK
# (RL-BRIEF.md §4 THE ENGINE ASK; RL-diagnosis.md root causes 1-7)
#
# v1.x authored ARRIVALS and delegated per-beat texture to the running
# programs. Measured, that produced 0.2 authored events per beat inside the
# drops, a laser statement held 88 s across two drops, 15 of 18 authored
# laser gestures rendering nothing, and a hero scheduler dimming the main
# Angst drop four times. The law is repealed: under `authority: exclusive`
# the author owns every beat and the generative layer is a bed, not a
# collaborator.
#
# Every key below is read through getattr with the same default, so an
# older config still loads and every v1.x show file behaves exactly as it
# did (they are `authority: shared`, which is the default).
# ══════════════════════════════════════════════════════════════════════

# ── Expansion (RL-BRIEF §4.1: the PATTERN cue type) ───────────────────
# A note-resolution show is ~950 events. Hand-written per-event JSON is the
# right form for statements, gestures and off-grid hits (~120 entries) and
# the wrong form for the tick layer, which is a rhythm applied to a lane.
# `lasers.pattern` (and the same grammar on the bed tracks) is a bar-length
# deterministic step sequencer, EXPANDED AT LOAD into ordinary per-step
# events. Nothing is random: variety is authored through enumerated cycles.
TIMECODE_EXPAND_WRITE = True   # write <song>.timecode.expanded.json beside
                               # the show file at load. The expanded list is
                               # what the validator, the gate and a human
                               # read to know exactly what will fire.
TIMECODE_EXPAND_MAX = 20000    # refuse a show whose expansion runs away (a
                               # mis-typed `repeat` is otherwise a 40-minute
                               # load and an unreadable file)
TIMECODE_FRAME_S = 0.025       # the DMX frame. The 2-frame / 50 ms floor
                               # (RL-BRIEF L13) is measured in these.
TIMECODE_MIN_EVENT_FRAMES = 2  # nothing shorter than this may be authored

# ── The laser schedule (RL-BRIEF §4.4.1) ──────────────────────────────
# The expanded laser steps are published on the ShowFrame as an immutable
# schedule; dmx.laser's `authored` cue evaluates it at
# `frame.song_pos_s + LASER_SCHEDULE_LEAD_S` in the 40 Hz DMX thread rather
# than waiting for Director tick dispatch, so steps land at FRAME precision
# and a seek / late lock re-assertion is free.
# LASER_SCHEDULE_LEAD_S lives in the LASER block above, next to the
# measurement that fixed it (transport 52.0 ms + a measured 12.4 ms mean
# sampling lateness at DMX_FPS = 40, inside R1's 72..78 ms end-to-end
# band). It was assigned in BOTH blocks at the same value; Python takes
# the last, so the copy down here silently owned the number while the
# measurement sat upstairs. One key, one owner.
TIMECODE_SCHEDULE_PUBLISH = True   # False = the schedule field stays None
                                   # and the laser side runs v1.x exactly

# ── Authority (RL-BRIEF L1) ───────────────────────────────────────────
# `authority: "exclusive"` in a show header. From LOCKED_HARD to show end
# EVERY change of published room state must trace to an authored cue: the
# hero scheduler, ring rotation (lasers 40-bar, movers 16-bar, LEDs 24-bar),
# the fallback moment injector, the ceremony/drop envelope machinery, the
# palette rotator, the structural look engine and the v1.1 slam overlay all
# stand down. `shared` (the default) is v1.x, byte for byte.
TIMECODE_AUTHORITY_DEFAULT = "shared"
TIMECODE_EXCLUSIVE_ENABLED = True  # False = `exclusive` loads and validates
                                   # but conducts as `shared` (the switch you
                                   # want at 22:00 if the new path misbehaves)

# ── The release-order glitch (RL-diagnosis §4, 181.32 and 78.17) ──────
# A `look: auto` release authored at the same instant as an impact landed
# ONE TICK BEFORE it, and for 10 ms the room published the generative scene
# at the most important instant of the show. State cues and releases sharing
# an instant with an impact-class one-shot are deliberately deferred by one
# frame, so the impact is always the first thing that happens at its own
# instant.
TIMECODE_IMPACT_ORDER_S = 0.025   # one DMX frame
TIMECODE_IMPACT_WINDOW_S = 0.030  # "the same instant" for that rule

# ── The 25 % bed and the STROBE EXEMPTION (RL-BRIEF L12 / §4.6) ───────
# The user's decision: movers + ceiling + triangle held at 0.25 HARD for the
# whole show, with ONE exemption — strobe-class WLED ceiling events may
# flash full. Movers have NO exemption (a lit mover at full through a snap
# move is the DARK-MOVE rule's problem, and the apron cap is eye safety).
TIMECODE_BED_LEVEL_DEFAULT = 0.25
TIMECODE_BED_EPS = 0.005          # float slack when the validator compares an
                                  # authored level against the bed level
TIMECODE_STROBE_EXEMPT = True     # False = the bed dim binds even strobes
TIMECODE_STROBE_CLASS = (         # the ceiling/triangle events that may
    "strobe_wall", "white_pop", "strobe", "blinder", "strobe_burst",
    "led_strobe", "white_hit", "pre_hit_flash",
)
TIMECODE_STROBE_EXEMPT_MAX_S = 0.60   # one exemption window may not exceed
                                      # this (a "strobe" held for a bar is a
                                      # dim excursion wearing a strobe's name)

# ── The strobe budget the AUTHOR owns (RL-BRIEF §6 / Q6) ──────────────
# Under exclusive authority the author IS the budget, inside the hard
# ceilings: the show header names its own `strobe_budget_s` and the
# validator prices every authored gate step and burst against it. Nothing
# here can raise LASER_STROBE_MAX_HZ or the 10 Hz house rule.
TIMECODE_STROBE_BUDGET_DEFAULT = 12.0   # seconds of authored CH1 gate time
                                        # per show when the header is silent
TIMECODE_STROBE_BUDGET_MAX = 45.0       # a header above this is refused
# The METER that grants the gate must be the same number the validator
# PRICED (engine_integration.json open issue 1). Under exclusive authority
# the Director's room meter takes its budget from the show header via
# Director.strobe_budget_for(), bills the authored gate windows exactly as
# the validator prices them (each step's own dur_s, once, on dispatch) plus
# any strobe-class carrier the show or the operator HOLDS, and bills NONE
# of the generative licensed windows (drop hit/burst, the halftime plateau,
# the arc FILL bars, the build-end `lift` term, the tl_level/bars_to_drop
# term) because under exclusive authority the layer that would render them
# is inert. Nothing here touches a HARD ceiling: LASER_STROBE_MAX_HZ, the
# 10 Hz CH1 house rule inside blit(), the burst length/per-bar caps and the
# WLED strobe caps all still bind byte-for-byte, and this only prices how
# much of them a show may spend.
TIMECODE_STROBE_METER_EXCLUSIVE = True  # False = an exclusive show is
                                        # metered the v1.x way (the genre
                                        # profile's budget + the generative
                                        # windows), i.e. the pre-fix engine
TIMECODE_GATE_BURSTS_PER_BAR = 2        # RL-BRIEF L13: <= 2 bursts per bar
TIMECODE_GATE_BURST_MAX_S = 0.5         # ... each <= 0.5 s
TIMECODE_CH1_EDGES_PER_S = 16           # sliding-1 s CH1 edge ceiling (8 Hz
                                        # gate = 16 edges; the wire gate
                                        # measures the same number)

# ── The law gate (RL-BRIEF §5) ────────────────────────────────────────
# The validator is a gate in itself: it DRY-RENDERS every authored name
# (a cue that produces no byte change on any surface is an ERROR — the
# diagnosis found 15 of 18 authored laser one-shots rendering nothing),
# refuses bench-unverified bytes, and computes every L4-L16 metric on the
# EXPANDED list with numbers.
TIMECODE_LAWS_ENFORCE = True   # False = every law row is reported as a
                               # WARNING instead of an error (authoring aid;
                               # a gate run never sets it)
TIMECODE_DRY_RENDER = True     # import dmx.laser and prove each name moves
                               # a byte. Off only where dmx/ cannot import.
TIMECODE_LAW_ENTROPY_44 = 0.75    # L7a normalised slot entropy, 4/4
TIMECODE_LAW_ENTROPY_34 = 0.70    # ... and 3/4
TIMECODE_LAW_SLOT_SHARE = 0.25    # L7a: no single sixteenth slot holds more
TIMECODE_LAW_SLOTS_44 = 8         # L7a: distinct slots used per 8-bar window
TIMECODE_LAW_SLOTS_34 = 6
TIMECODE_LAW_GAP_SHARE = 0.35     # L7b: modal inter-event gap share
TIMECODE_LAW_GAP_VALUES = 4       # L7b: distinct gap values per window
# ── L7b RE-PRICED (v2.0, engine_integration.json open issue 2) ────────
# The integrator proved L5 (>= 90 % of transcribed onsets answered within
# 1/32) and L7b-as-written (modal inter-event gap <= 35 % on the MERGED
# instant timeline, quantised to 1/16) are arithmetically unsatisfiable
# together on music at 18.6 onsets/bar: the minimum point cover of the
# drop's OWN onsets is 74 points over 8 bars with gap histogram
# {1:48, 2:15, 3:6, 4:3, 6:1} -> a 66 % modal gap. Any event set that
# ANSWERS that music inherits that distribution, so the merged 1/16 row was
# measuring the music's density, not the show's periodicity. L5 is the
# point of the rebuild, so L7b is re-priced to measure what it was for:
# periodicity the MUSIC DOES NOT HAVE.
#   * a lane whose pattern cue declares `grid: {onsets: X}` is measured on
#     its OWN gap histogram, at its OWN quantise, against lane X's onset
#     histogram in the same window: its modal gap may exceed the source's
#     by at most TIMECODE_LAW_GAP_EXCESS (never below the 35 % floor);
#   * every other lane (bar-grid and hand-authored) is merged and measured
#     exactly as before — 35 % / 4 values at 1/16;
#   * no two lanes with DIFFERENT sources may share one rhythm.
# L7a (entropy / slot spread) and L7c (identical bar vectors, repeat runs)
# are unchanged and remain the anti-generator guards.
TIMECODE_LAW_GAP_EXCESS = 0.10    # L7b: how much more periodic than its
                                  # own source onset lane a show lane may be
TIMECODE_LAW_GAP_LANE_MIN = 6     # L7b: events a lane needs in a window
                                  # before its gap histogram is a measurement
TIMECODE_LAW_LANE_ECHO = 0.90     # L7b2: instant-set Jaccard at which two
                                  # lanes are running ONE rhythm
TIMECODE_LAW_REPEAT_RUN = 2       # L7c: identical consecutive bar vectors
TIMECODE_LAW_STATEMENT_DROP_BARS = 8.0    # L6: statement hold inside a drop
TIMECODE_LAW_STATEMENT_BARS = 16.0        # ... and anywhere else
TIMECODE_LAW_LASER_SHARE = 0.60   # L2: laser share of build/drop events
TIMECODE_LAW_DARK_CAP = 0.15      # L8: total laser-dark time inside a drop
TIMECODE_LAW_ONSET_ANSWER = 0.90  # L5: transcribed kick+snare+wub onsets
                                  # answered within +-1/32
TIMECODE_LAW_ESCALATION = 1.15    # L15: S(r+1) >= this x S(r)
TIMECODE_KEEPER_TOL_S = 0.010     # L16: the six keeper instants, +-10 ms

# ── The timeline annex's onset lanes (RL-BRIEF §4.7) ──────────────────
# docs/shows/<song>_timeline.json gains a "lanes" key, NORMATIVE like the
# landmarks. A pattern cue may address {"onsets": "wub", "quantize": 32}
# instead of a grid, and the lane's steps are then applied to successive
# transcribed onsets in the window.
TIMECODE_LANES = ("kick", "snare", "wub", "wub_lfo", "vocal", "lead")
TIMECODE_LANE_QUANTIZE = 32    # default onset quantisation (1/32 grid)

# -- LIGHTDESK, the show authoring desk (docs/design/LIGHTDESK.md 2.2) --
# Its own process on its own port, beside soundserver's DASHBOARD_PORT.
# It never opens an Art-Net socket (LIGHTDESK.md 0.2 / R7): soundserver
# stays the one owner of universe 0.
LIGHTDESK_HOST = "127.0.0.1"
LIGHTDESK_PORT = 8766
