"""
collector.py — BeatNet training-data collection portal.

A standalone process (separate from soundserver.py) that:
  1. captures system audio via the same WASAPI loopback soundserver uses,
  2. serves a web portal at http://localhost:8770 where you tap keys along to
     the music — SPACE = kick, ←/→ = hat, ENTER = drop, , / . = strobe —
  3. records audio + timestamped keypresses while you tap, and
  4. on stop, snaps your taps onto the real audio transients (reaction-time
     correction) and files the result into the training_data/ library.

Run it, open the portal, play music through your default output, hit Record,
and drum along. Each session becomes one labeled clip for train_model.py.

Usage:
    python collector.py
Then open http://localhost:8770

Timing model: keypresses are timestamped on the server with perf_counter at
WebSocket receipt, relative to the moment recording started. On localhost the
browser→server hop is ~1 ms; any constant offset (audio output latency,
reaction time) is removed later by snap-to-onset alignment, so absolute clock
sync is unnecessary — only *relative* event order/spacing matters.
"""
from __future__ import annotations

import asyncio
import json
import logging
import queue
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse

import config as cfg
from beatnet.align import align_session
from beatnet.features import MelExtractor
from beatnet.library import Library

# Reuse soundserver's battle-tested WASAPI loopback (hot-plug watchdog, mono
# downmix, HOP_SIZE framing) instead of reimplementing capture.
from soundserver import AudioCapture

logging.basicConfig(
    level=getattr(logging, cfg.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("collector")

# Keyboard key → event label. The browser sends the label directly; this map is
# the authoritative contract and is mirrored in the portal's JS.
VALID_LABELS = {"kick", "hat", "drop", "strobe"}


def _dedupe_min_gap(frames: list[int], min_gap: int) -> list[int]:
    """Drop frames closer than `min_gap` to the previously kept one (input sorted)."""
    kept: list[int] = []
    for f in frames:
        if not kept or f - kept[-1] >= min_gap:
            kept.append(f)
    return kept


class Recorder:
    """
    Owns the audio stream and the in-progress recording.

    The capture stream runs continuously so the portal always has a live meter;
    audio frames are only retained (and events only accepted) between start()
    and stop_and_save().
    """

    def __init__(self) -> None:
        self.audio_q: "queue.Queue[np.ndarray]" = queue.Queue(maxsize=64)
        self.capture = AudioCapture(self.audio_q, source=cfg.AUDIO_SOURCE)
        self.library = Library(cfg.TRAINING_DATA_DIR)
        self.extractor = MelExtractor.from_config()

        self._lock = threading.Lock()
        self._recording = False
        self._t0 = 0.0
        self._frames: list[np.ndarray] = []
        self._events: list[dict] = []

        # Live meter state (updated every hop by the consumer thread).
        self._level = 0.0
        self._bands = [0.0, 0.0, 0.0]          # low / mid / high
        self._meter_peak = 1e-3                # decaying max for display scaling

        # Precompute band masks for the cheap live FFT on the 512-sample hop.
        self._hop_freqs = np.fft.rfftfreq(cfg.HOP_SIZE, d=1.0 / cfg.SAMPLE_RATE)

        self._stop = threading.Event()
        self._consumer = threading.Thread(
            target=self._consume_loop, daemon=True, name="RecorderConsumer")

    # ── Lifecycle ─────────────────────────────────────────────────────
    def start_capture(self) -> None:
        self.capture.start()
        self._consumer.start()
        log.info("Audio capture started (source=%s).", cfg.AUDIO_SOURCE)

    def shutdown(self) -> None:
        self._stop.set()
        self.capture.stop()

    # ── Recording control ─────────────────────────────────────────────
    def start(self) -> None:
        with self._lock:
            self._frames = []
            self._events = []
            self._t0 = time.perf_counter()
            self._recording = True
        log.info("Recording started.")

    def add_event(self, label: str) -> bool:
        """Stamp a keypress against the recording timeline. No-op if not recording."""
        if label not in VALID_LABELS:
            return False
        with self._lock:
            if not self._recording:
                return False
            t = time.perf_counter() - self._t0
            self._events.append({"t": round(t, 4), "label": label})
            return True

    def cancel(self) -> None:
        with self._lock:
            self._recording = False
            self._frames = []
            self._events = []
        log.info("Recording cancelled.")

    def stop_and_save(self, name: str) -> dict:
        """Finish recording, snap labels, and persist. Returns a summary dict."""
        with self._lock:
            self._recording = False
            frames = self._frames
            events = self._events
            self._frames = []
            self._events = []

        if not frames:
            return {"ok": False, "error": "no audio captured"}

        audio = np.concatenate(frames).astype(np.float32)
        melgram = self.extractor.melgram_from_audio(audio)
        n_frames = melgram.shape[0]

        kick_times = [e["t"] for e in events if e["label"] == "kick"]
        hat_times = [e["t"] for e in events if e["label"] == "hat"]
        snapped = align_session(melgram, self.extractor, kick_times, hat_times)

        # Drop/strobe are cues, not trained onsets — store as raw frame indices.
        def frames_of(label: str) -> list[int]:
            idx = sorted({self.extractor.time_to_frame(e["t"])
                          for e in events if e["label"] == label})
            return [int(np.clip(f, 0, max(0, n_frames - 1))) for f in idx]

        labels = {
            "kick": snapped["kick"],
            "hat": snapped["hat"],
            "drop": frames_of("drop"),
            "strobe": frames_of("strobe"),
        }

        info = self.library.save_session(
            name=name, audio=audio, sr=cfg.SAMPLE_RATE, hop=cfg.HOP_SIZE,
            raw_events=events, labels=labels,
            feature_params=self.extractor.params(),
        )
        log.info("Saved %s — %.1fs, counts=%s", info.id, info.duration_s, info.counts)
        return {"ok": True, "id": info.id, "name": info.name,
                "duration_s": round(info.duration_s, 1), "counts": info.counts}

    # ── Overdub: replay a saved clip and merge in new cues ────────────
    def overdub(self, sid: str, events: list[dict], clear: list[str]) -> dict:
        """
        Add cues to an existing session from a replay pass.

        events  [{"t": seconds_into_clip, "label": ...}, ...] timestamped by the
                browser's audio playback position (so no server-clock alignment
                is needed — t is already audio time).
        clear   class names whose existing labels should be discarded first
                (redo a class), e.g. ["hat"].

        Kick/hat are snapped onto onsets exactly like a fresh recording; drop/
        strobe are placed at the playback position. New cues are merged with the
        kept existing ones and de-duplicated by a per-class minimum gap so two
        passes over the same hit don't create doubles.
        """
        audio = self.library.load_audio(sid)
        meta = self.library.load_meta(sid)
        if audio is None or meta is None:
            return {"ok": False, "error": "session not found"}

        melgram = self.extractor.melgram_from_audio(audio)
        n_frames = melgram.shape[0]

        kick_times = [e["t"] for e in events if e["label"] == "kick"]
        hat_times = [e["t"] for e in events if e["label"] == "hat"]
        snapped = align_session(melgram, self.extractor, kick_times, hat_times)

        def frames_of(label: str) -> list[int]:
            return [self.extractor.time_to_frame(e["t"])
                    for e in events if e["label"] == label]

        new_frames = {
            "kick": snapped["kick"],
            "hat": snapped["hat"],
            "drop": frames_of("drop"),
            "strobe": frames_of("strobe"),
        }

        # Per-class minimum gap (frames) for de-duplication: reuse the onset
        # refractories for kick/hat; a small fixed gap for the cue classes.
        sr, hop = cfg.SAMPLE_RATE, cfg.HOP_SIZE
        min_gap = {
            "kick": max(1, int(round(cfg.NN_KICK_REFRACTORY_S * sr / hop))),
            "hat": max(1, int(round(cfg.NN_HAT_REFRACTORY_S * sr / hop))),
            "drop": 2, "strobe": 2,
        }

        existing = meta.get("labels", {})
        clear_set = set(clear or [])
        merged: dict[str, list[int]] = {}
        for cls in ("kick", "hat", "drop", "strobe"):
            base = [] if cls in clear_set else list(existing.get(cls, []))
            combined = sorted({int(np.clip(f, 0, max(0, n_frames - 1)))
                               for f in base + new_frames.get(cls, [])})
            merged[cls] = _dedupe_min_gap(combined, min_gap[cls])

        # Preserve history: append this pass's raw taps with a timestamp tag.
        raw = list(meta.get("raw_events", []))
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
        for e in events:
            raw.append({"t": round(float(e["t"]), 4),
                        "label": e["label"], "pass": stamp})

        info = self.library.update_labels(sid, merged, raw)
        if info is None:
            return {"ok": False, "error": "save failed"}
        added = {c: len(new_frames[c]) for c in new_frames}
        log.info("Overdub %s — added %s, cleared %s, new counts %s",
                 sid, added, sorted(clear_set), info.counts)
        return {"ok": True, "id": sid, "name": info.name,
                "counts": info.counts, "added": added,
                "cleared": sorted(clear_set)}

    # ── Live meter (consumer thread) ──────────────────────────────────
    def _consume_loop(self) -> None:
        lo_mask = self._hop_freqs < 200.0
        mid_mask = (self._hop_freqs >= 200.0) & (self._hop_freqs < 2000.0)
        hi_mask = self._hop_freqs >= 2000.0
        a = 0.3  # meter smoothing
        while not self._stop.is_set():
            try:
                frame = self.audio_q.get(timeout=0.5)
            except queue.Empty:
                continue

            rms = float(np.sqrt(np.mean(frame ** 2)) + 1e-9)
            spec = np.abs(np.fft.rfft(frame))
            low = float(np.mean(spec[lo_mask])) if lo_mask.any() else 0.0
            mid = float(np.mean(spec[mid_mask])) if mid_mask.any() else 0.0
            high = float(np.mean(spec[hi_mask])) if hi_mask.any() else 0.0

            with self._lock:
                self._level = a * rms + (1 - a) * self._level
                self._bands = [
                    a * low + (1 - a) * self._bands[0],
                    a * mid + (1 - a) * self._bands[1],
                    a * high + (1 - a) * self._bands[2],
                ]
                self._meter_peak = max(self._meter_peak * 0.999,
                                       low, mid, high, 1e-3)
                if self._recording:
                    self._frames.append(frame.copy())

    def live_snapshot(self) -> dict:
        with self._lock:
            peak = max(self._meter_peak, 1e-3)
            counts: dict[str, int] = {}
            for e in self._events:
                counts[e["label"]] = counts.get(e["label"], 0) + 1
            recent = self._events[-12:]
            return {
                "recording": self._recording,
                "elapsed": (time.perf_counter() - self._t0) if self._recording else 0.0,
                "level": min(1.0, self._level * 6.0),
                "bands": [min(1.0, b / peak) for b in self._bands],
                "counts": {k: counts.get(k, 0)
                           for k in ("kick", "hat", "drop", "strobe")},
                "recent": recent,
                "device": self.capture._device_name,
                "source": self.capture.source,
            }


# ──────────────────────────────────────────────────────────────────────
# FastAPI app
# ──────────────────────────────────────────────────────────────────────
def make_app(recorder: Recorder) -> FastAPI:
    here = Path(__file__).parent
    portal = here / "dashboard" / "collector.html"

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        log.info("Collector portal up at http://localhost:%d", cfg.COLLECTOR_PORT)
        yield
        recorder.shutdown()

    app = FastAPI(lifespan=lifespan)

    @app.get("/")
    async def index():
        if not portal.exists():
            return JSONResponse({"error": "dashboard/collector.html missing"},
                                status_code=404)
        return FileResponse(portal)

    @app.get("/sessions")
    async def sessions():
        lib = recorder.library
        return {
            "sessions": [vars(s) for s in lib.list_sessions()],
            "totals": lib.totals(),
        }

    @app.delete("/sessions/{sid}")
    async def delete_session(sid: str):
        return {"ok": recorder.library.delete(sid)}

    @app.get("/sessions/{sid}/audio")
    async def session_audio(sid: str):
        path = recorder.library.audio_path(sid)
        if not path.exists():
            return JSONResponse({"error": "not found"}, status_code=404)
        return FileResponse(path, media_type="audio/wav")

    @app.get("/sessions/{sid}/detail")
    async def session_detail(sid: str):
        """Session meta + existing cue positions as seconds, for the overdub UI."""
        meta = recorder.library.load_meta(sid)
        if meta is None:
            return JSONResponse({"error": "not found"}, status_code=404)
        sr = meta.get("sr", cfg.SAMPLE_RATE)
        hop = meta.get("hop", cfg.HOP_SIZE)
        labels = meta.get("labels", {})
        # Frame -> seconds (window end), matching MelExtractor.frame_to_time.
        label_times = {
            c: [round((f + 1) * hop / sr, 4) for f in labels.get(c, [])]
            for c in ("kick", "hat", "drop", "strobe")
        }
        return {
            "id": sid, "name": meta.get("name", sid),
            "duration_s": meta.get("duration_s", 0.0),
            "counts": meta.get("counts", {}),
            "label_times": label_times,
        }

    @app.post("/sessions/{sid}/overdub")
    async def session_overdub(sid: str, body: dict):
        events = [e for e in body.get("events", [])
                  if isinstance(e, dict) and e.get("label") in VALID_LABELS
                  and isinstance(e.get("t"), (int, float))]
        clear = [c for c in body.get("clear", []) if c in VALID_LABELS]
        # Feature extraction can take a moment — keep the event loop free.
        return await asyncio.to_thread(recorder.overdub, sid, events, clear)

    @app.websocket("/ws")
    async def ws(ws: WebSocket):
        await ws.accept()
        period = 1.0 / cfg.COLLECTOR_WS_FPS
        try:
            while True:
                await ws.send_text(json.dumps(recorder.live_snapshot()))
                try:
                    msg = await asyncio.wait_for(ws.receive_text(), timeout=period)
                except asyncio.TimeoutError:
                    continue
                try:
                    data = json.loads(msg)
                except json.JSONDecodeError:
                    continue
                await _handle_command(ws, recorder, data)
        except WebSocketDisconnect:
            return
        except Exception as e:  # noqa: BLE001 — keep the socket loop alive
            log.debug("WS error: %s", e)

    return app


async def _handle_command(ws: WebSocket, recorder: Recorder, data: dict) -> None:
    mtype = data.get("type")
    if mtype == "event":
        recorder.add_event(str(data.get("label", "")))
    elif mtype == "start":
        recorder.start()
    elif mtype == "cancel":
        recorder.cancel()
    elif mtype == "stop":
        # Save off the event loop — feature extraction can take a moment.
        summary = await asyncio.to_thread(
            recorder.stop_and_save, str(data.get("name", "")))
        await ws.send_text(json.dumps({"type": "saved", "summary": summary}))


def main() -> int:
    log.info("BeatNet collector starting.")
    recorder = Recorder()
    try:
        recorder.start_capture()
    except Exception as e:  # noqa: BLE001
        log.error("Failed to start audio capture: %s", e)
        log.error("On Windows, ensure pyaudiowpatch is installed.")
        return 1

    app = make_app(recorder)
    import uvicorn
    uvicorn.Server(uvicorn.Config(
        app, host=cfg.COLLECTOR_HOST, port=cfg.COLLECTOR_PORT,
        log_level=cfg.LOG_LEVEL.lower(), access_log=False,
    )).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
