"""Web server for the 3D view: static page, saved shows, live frames."""
from __future__ import annotations

import asyncio
import json
import time

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import recording
from .receiver import ROOM_PATH, Receiver

SEND_HZ = 60
MAX_TAKE_S = 15 * 60


def make_app(rx: Receiver) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None)
    # Other web pages must not be able to reach this through DNS tricks.
    app.add_middleware(TrustedHostMiddleware,
                       allowed_hosts=["localhost", "127.0.0.1", "testserver"])
    leds = (rx.ceiling.size // 3, rx.triangle.size // 3)
    state: dict = {"recorder": None}
    recording.RECORDINGS.mkdir(exist_ok=True)

    @app.get("/room.json")
    def room():
        return FileResponse(ROOM_PATH, headers={"Cache-Control": "no-store"})

    @app.get("/recordings/index.json")
    def recordings():
        return JSONResponse({"live": True, "recordings": recording.index()},
                            headers={"Cache-Control": "no-store"})

    @app.post("/record/start")
    def record_start():
        if state["recorder"] is None:
            state["recorder"] = recording.Recorder(rx)
            state["recorder"].start()
        return {"ok": True}

    @app.post("/record/stop")
    def record_stop():
        rec, state["recorder"] = state["recorder"], None
        if rec is None:
            return JSONResponse({"ok": False, "error": "Not recording."}, 409)
        title = "Live " + time.strftime("%Y-%m-%d %H.%M")
        try:
            out = recording.save(rec.finish(), title, leds)
        except (OSError, ValueError) as e:
            return JSONResponse({"ok": False, "error": str(e)}, 500)
        return {"ok": True, "id": out.name}

    @app.websocket("/live")
    async def live(ws: WebSocket):
        origin = ws.headers.get("origin", "")
        if origin and origin.split("//")[-1] != ws.headers.get("host"):
            await ws.close(1008)
            return
        await ws.accept()
        last, before, t_stats = b"", rx.counts(), time.perf_counter()
        try:
            while True:
                frame = rx.snapshot()
                if frame != last:
                    await ws.send_bytes(frame)
                    last = frame
                now = time.perf_counter()
                if now - t_stats >= 1.0:
                    counts = rx.counts()
                    rates = [round((b - a) / (now - t_stats))
                             for a, b in zip(before, counts)]
                    before, t_stats = counts, now
                    rec = state["recorder"]
                    if rec and len(rec.frames) > MAX_TAKE_S * recording.FPS:
                        await asyncio.to_thread(record_stop)
                    await ws.send_text(json.dumps(
                        {"rates": rates, "recording": state["recorder"] is not None}))
                await asyncio.sleep(1 / SEND_HZ)
        except (WebSocketDisconnect, RuntimeError):
            pass

    app.mount("/recordings", StaticFiles(directory=recording.RECORDINGS))
    app.mount("/", StaticFiles(directory=ROOM_PATH.with_name("web"), html=True))
    return app
