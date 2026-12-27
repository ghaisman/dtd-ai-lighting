"""Web server for the 3D view: static page, saved shows, live frames, notes."""
from __future__ import annotations

import asyncio
import json
import time

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import notes, recording
from .receiver import ROOM_PATH, Receiver

WEB = ROOM_PATH.with_name("web")
SEND_HZ = 60
MAX_TAKE_S = 15 * 60


def same_page(conn: Request | WebSocket) -> bool:
    origin = conn.headers.get("origin", "")
    return not origin or origin.split("//")[-1] == conn.headers.get("host")


def stamp() -> str:
    """Another one after every update. Browsers keep files they know; a new name makes them ask for the new ones."""
    return format(max(f.stat().st_mtime_ns for f in WEB.iterdir() if f.is_file()), "x")


def page() -> str:
    v, html = stamp(), (WEB / "index.html").read_text(encoding="utf-8")
    names = "".join(f'"./{f.name}":"./{f.name}?v={v}",' for f in sorted(WEB.glob("*.js")))
    return html.replace('{"imports":{', '{"imports":{' + names).replace('src="main.js"', f'src="main.js?v={v}"').replace('href="style.css"', f'href="style.css?v={v}"')


class Fresh(StaticFiles):
    """Files the browser may keep, but has to ask about each time."""

    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        r.headers["Cache-Control"] = "no-cache"
        return r


def make_app(rx: Receiver) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None)
    # Other web pages must not be able to reach this through DNS tricks.
    app.add_middleware(TrustedHostMiddleware,
                       allowed_hosts=["localhost", "127.0.0.1", "testserver"])
    leds = (rx.ceiling.size // 3, rx.triangle.size // 3)
    state: dict = {"recorder": None}
    recording.RECORDINGS.mkdir(exist_ok=True)

    @app.get("/")
    @app.get("/index.html")
    def index():
        return HTMLResponse(page(), headers={"Cache-Control": "no-store"})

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
            frames = rec.finish()
            out = recording.save(frames, title, leds, screen=rec.screen)
        except (OSError, ValueError) as e:
            return JSONResponse({"ok": False, "error": str(e)}, 500)
        return {"ok": True, "id": out.name}

    @app.websocket("/live")
    async def live(ws: WebSocket):
        if not same_page(ws):
            await ws.close(1008)
            return
        await ws.accept()
        last, before, t_stats, told = b"", rx.counts(), time.perf_counter(), -1.0
        try:
            while True:
                frame = rx.snapshot()
                if frame != last:
                    await ws.send_bytes(frame)
                    last = frame
                now, says = time.perf_counter(), rx.line.state()
                key = says and [v for k, v in says.items() if k != "position"]
                if key != told:                          # which song, which version: at once
                    told = key
                    await ws.send_text(json.dumps({"plays": says}))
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

    @app.websocket("/live/second")
    async def second(ws: WebSocket):
        """The other version of the show, for the second room. It is drawn only while a page listens here."""
        if not same_page(ws):
            await ws.close(1008)
            return
        await ws.accept()
        last, asked, sent = None, 0.0, 0.0
        try:
            while True:
                now, frame = time.perf_counter(), rx.line.lights()
                if now - asked > 0.4:
                    asked = now
                    rx.line.say({"watch": True})
                if frame != last or now - sent > 1:      # again now and then: that is how a closed page is noticed
                    await ws.send_bytes(frame or b"")
                    last, sent = frame, now
                await asyncio.sleep(1 / SEND_HZ)
        except (WebSocketDisconnect, RuntimeError):
            pass

    @app.post("/version")
    def version(data: dict, request: Request):
        """Which version of the premade show has the lights: {"version": name, null for the other of the two; "against": to compare with}."""
        if not same_page(request):
            raise HTTPException(403)
        if not all(v is None or isinstance(v, str) for v in data.values()):
            raise HTTPException(400)
        return {"ok": rx.line.say({"version": data.get("version"), "against": data.get("against")})}

    @app.websocket("/live/screen")
    async def screen(ws: WebSocket):
        """The LED screen's pictures on a line of their own: twelve times the bytes of all other lights together,
        so they must never queue in front of them. A slow page gets fewer pictures, always the newest."""
        await pictures(ws, rx.screen)

    @app.websocket("/live/second/screen")
    async def second_screen(ws: WebSocket):
        await pictures(ws, rx.second_screen)

    @app.websocket("/live/ghost")
    async def ghost(ws: WebSocket):
        """The ghost over the booth. It is drawn only while a page listens here."""
        await pictures(ws, rx.ghost, {"ghost": True})

    async def pictures(ws: WebSocket, of, ask: dict | None = None):
        if not same_page(ws):
            await ws.close(1008)
            return
        await ws.accept()
        seen, dark, said, asked = -1, False, time.perf_counter(), 0.0
        try:
            while True:
                now, n, picture = time.perf_counter(), of.count, rx.picture(of)
                if ask and now - asked > 0.4:
                    asked = now
                    rx.line.say(ask)
                if picture is None:
                    if not dark or now - said > 1:      # again now and then: that is how a closed page is noticed
                        await ws.send_bytes(b"")
                        dark, said = True, now
                elif n != seen or dark:
                    await ws.send_bytes(picture)
                    seen, dark = n, False
                await asyncio.sleep(1 / 120)
        except (WebSocketDisconnect, RuntimeError):
            pass

    # ── notes ──
    def shelf(**more):
        return JSONResponse({"songs": notes.everything(), **more}, headers={"Cache-Control": "no-store"})

    @app.get("/notes")
    def notes_all(song: str = ""):
        return shelf(**({"file": notes.file_of(song)} if song else {}))

    @app.get("/notes/now")
    def notes_now():
        return notes.playing()

    @app.post("/notes/{do}")
    def notes_do(do: str, data: dict, request: Request):
        if not same_page(request):
            raise HTTPException(403)
        try:
            if do == "add":
                at = data.get("at")
                return shelf(added=notes.add(str(data.get("song") or ""), None if at is None else float(at), str(data.get("text") or ""),
                                             str(data.get("kind") or ""), str(data.get("show") or ""), str(data.get("part") or "")))
            if do == "edit":
                notes.change(str(data["file"]), int(data["id"]), str(data["text"]))
            elif do == "delete":
                return shelf(deleted=notes.change(str(data["file"]), int(data["id"]), None))
            elif do == "restore":
                notes.restore(str(data["file"]), dict(data["note"]))
            else:
                raise HTTPException(404)
        except (KeyError, TypeError, ValueError, OSError) as e:
            return JSONResponse({"error": f"The note was not saved: {e}"}, 400)
        return shelf()

    app.mount("/recordings", StaticFiles(directory=recording.RECORDINGS))
    app.mount("/", Fresh(directory=WEB))
    return app
