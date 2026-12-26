# WLED Audio Server

A Python audio server for Windows that captures system audio via WASAPI
loopback, performs FFT and beat detection, and drives a WLED-powered LED
installation (8 strips × 200 LEDs = 1600 LEDs on one ESP32) via:

1. **WLED V2 UDP audio-sync packets** at 50 fps — feeds WLED's built-in
   audio-reactive effects.
2. **WLED JSON HTTP API** — drives custom Python effects that update
   individual LEDs.

The desk at <http://localhost:8765> shows the room and lets you play with the show;
the old dashboard with the analyzed audio and all effects is at `/old`.

---

## Hardware target

- 1× ESP32 running **WLED 0.15.x** with the AudioReactive usermod compiled in
- 8 LED strips wired in sequence: strip 0 = LEDs 0–199, strip 1 = LEDs
  200–399, …, strip 7 = LEDs 1400–1599
- A Windows PC on the same LAN as the ESP32

If your strip count or LED-per-strip differs, change `LEDS_PER_STRIP` and
`NUM_STRIPS` in `config.py`.

---

## Setup

### 1. WLED side

In the WLED web UI:

1. **Config → LED Preferences**
   - Total LEDs: 1600 (or `NUM_STRIPS × LEDS_PER_STRIP`)
   - Create 8 segments matching `SEGMENTS` in `config.py`
     (200 LEDs each, starting at 0, 200, 400, … 1400)
2. **Config → Sync**
   - Enable **"Receive UDP Realtime"**
3. **Usermods → AudioReactive**
   - Enabled: ON
   - Sync Mode: **Receive**
   - UDP Port: **11988**
4. **Config → WiFi**
   - **Disable "WiFi Sleep"** (critical for low-latency UDP)
5. Reboot WLED.
6. Pick any audio-reactive effect (e.g. "* GEQ") for built-in mode, OR
   switch one of the Python effects in this server's dashboard, which will
   override the segments via HTTP.

### 2. Python side (Windows)

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Edit `config.py`:
- Set `WLED_IP` to your ESP32's IP.
- Verify `LEDS_PER_STRIP` and `NUM_STRIPS`.

### 3. Run

```
python soundserver.py
```

Open <http://localhost:8765> for the desk (also on a tablet or phone).

---

## Verifying it works

In the WLED info panel you should see:

- `Audio Source: UDP sound sync — receiving`
- `UDP Sound Sync: receive mode v2`

In the old dashboard (<http://localhost:8765/old>):

- FFT bars dance with the music (16 bands).
- BPM display locks within 8–10 seconds of a song.
- The phase ring sweeps once per beat.
- Selecting a Python effect changes the LEDs immediately.

---

## Effects

| Name             | Style                                                              |
|------------------|--------------------------------------------------------------------|
| `beat_flash`     | Full-strip flash on every beat; color from dominant frequency.     |
| `freq_bars`      | 8 strips as horizontal VU bars, fills from left, peak hats.        |
| `cascade`        | Energy ripples outward from center strips on beat.                 |
| `spectrum_chase` | Hue from major peak; a comet runs along each strip.                |
| `bpm_pulse`      | Mirrored pulses race across strips, locked to BPM.                 |
| `wave_sweep`     | A sine wave of color sweeps across all 8 strips coherently.        |
| `wled_builtin`   | Hands control back to WLED's built-in effect (UDP-driven GEQ).     |

---

## Architecture

```
soundserver.py
├── AudioCapture        ← PyAudioWPatch WASAPI loopback (callback thread)
├── AudioAnalyzer       ← FFT + aubio beat & onset detection (Thread)
├── SharedState         ← thread-safe AudioState container
├── UDPSender           ← 50 fps V2 packets to WLED (Thread)
├── WLEDController      ← HTTP JSON API worker (Thread + queue)
├── EffectRunner        ← runs the active Python effect (Thread)
└── FastAPI app         ← /, /ws, /status, /effect/{name}
```

The threading model:

- The audio callback runs on a PyAudio-owned thread; it just queues PCM frames.
- The analyzer thread consumes those, runs FFT + aubio, and atomically
  replaces a single shared `AudioState`.
- The UDP sender thread runs on a tight 50 fps clock, packs the latest
  `AudioState` into a V2 packet, and sends it directly to the ESP32's IP.
- The effect runner thread reads the latest `AudioState` at the effect's
  HTTP rate cap and enqueues a JSON payload for the WLED HTTP worker, which
  in turn POSTs to `/json/state`.

---

## Tuning notes

- `BPM_DOUBLING_THRESHOLD` and `BPM_DOUBLE_CONFIDENCE` in `config.py` control
  aubio's tendency to lock half-time on slower tracks.
- `AGC_DECAY` and `AGC_ATTACK` shape how quickly the gain adapts; lower
  `AGC_DECAY` (e.g. 0.99) reacts faster but pumps more on quiet passages.
- For each effect, `EFFECT_HTTP_FPS` caps how often it pushes new pixel data
  to WLED. Going above ~25 fps can stress the ESP32 with 1600 LEDs.

---

## Troubleshooting

- **No audio detected** — Confirm music is actually playing through the
  Windows default output. PyAudioWPatch loopback follows the default device.
- **WLED dot stays red** — Check `WLED_IP`, make sure WLED HTTP is on port 80
  and reachable from this machine (no firewall block).
- **Beats look late / lagged** — Disable WiFi Sleep in WLED, then verify
  `TARGET_FPS = 50` and that the ESP32 isn't running other heavy usermods.
- **freq_bars stutters** — Lower `EFFECT_HTTP_FPS["freq_bars"]` to 15.
