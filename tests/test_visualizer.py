"""Visualizer checks: packets in, saved shows out, notes, and room.json vs the rig.

    python tests/test_visualizer.py
"""
from __future__ import annotations

import json
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config as cfg                                              # noqa: E402
from dmx.artnet import build_artdmx                               # noqa: E402
from dmx.fixtures import MidMovingHead, MovingHead                # noqa: E402
from visualizer import notes, receiver, recording                 # noqa: E402

ROOM = receiver.load_room()
fails = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global fails
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  ' + detail if detail and not ok else ''}")


def ddp(data: bytes, offset: int, push: bool) -> bytes:
    import struct
    return struct.pack(">BBBBIH", 0x40 | push, 1, 1, 1, offset, len(data)) + data


# ── room.json agrees with the software that drives the lights ─────────
c = ROOM["ceiling"]
check("ceiling size matches config", (c["strips"], c["leds_per_strip"]) == (cfg.NUM_STRIPS, cfg.LEDS_PER_STRIP))
check("triangle size matches config", ROOM["triangle"]["leds"] == cfg.TRIANGLE_LEDS)
check("mover patch matches config",
      [(m["name"], m["address"], m["profile"]) for m in ROOM["movers"]]
      == [(n, a, p) for n, _, a, _, p in cfg.DMX_MOVING_HEADS])
for key, cls, colors, gobos, onset in (
        ("beam12", MovingHead, cfg.MH_COLORS, cfg.MH_GOBOS, cfg.MH_STROBE_MIN),
        ("mid11", MidMovingHead, cfg.MID_COLORS, cfg.MID_GOBOS, cfg.MID_STROBE_MIN)):
    p = ROOM["profiles"][key]
    check(f"{key} channels match the fixture class",
          (p["pan"][0], p["tilt"][0], p["dimmer"], p["strobe"], p["color"], p["gobo"], p["prism"])
          == (cls.PAN, cls.TILT, cls.DIMMER, cls.STROBE, cls.COLOR, cls.GOBO, cls.PRISM))
    check(f"{key} wheels match config", (p["colors"], p["gobos"], p["strobe_onset"]) == (colors, gobos, onset))
check("screen size matches config", (ROOM["screen"]["rows"], ROOM["screen"]["cols"]) == (cfg.MATRIX_ROWS, cfg.MATRIX_COLS) == recording.SCREEN[:2])
first, count = ROOM["dmx_window"]["first"], ROOM["dmx_window"]["count"]
from choreo.songs.ignition_ghost import draw as _ghost  # noqa: E402
from visualizer import server as _server  # noqa: E402
check("the ghost's pictures fit its panel", _ghost(33.0).shape == (ROOM["ghost"]["rows"], ROOM["ghost"]["cols"], 3))
check("the page asks for today's files", all(f"{f}?v={_server.stamp()}" in _server.page() for f in ("main.js", "stage.js", "ghost.js", "style.css")))
check("DMX window covers every mover", all(
    first <= m["address"] and m["address"] + 11 <= first + count for m in ROOM["movers"]))

# ── packets ───────────────────────────────────────────────────────────
f = receiver.DDPFrame(4)
f.feed(ddp(b"\x01" * 6, 0, False))
check("half a frame is not shown", f.data == bytes(12) and f.count == 0)
f.feed(ddp(b"\x02" * 6, 6, True))
check("PUSH completes the frame", f.data == b"\x01" * 6 + b"\x02" * 6)
check("oversized and junk packets are ignored",
      not f.feed(ddp(b"\x03" * 12, 6, True)) and not f.feed(b"\x40") and not f.feed(b""))
f.feed(bytes((0x51, 1, 1, 1, 0, 0, 0, 0, 0, 12)) + b"time" + b"\x05" * 12)
check("a timecode in the header is skipped", f.data == b"\x05" * 12)
d = receiver.DMXFrame(300, 4)
d.feed(build_artdmx(1, 0, bytes(299) + b"\x07\x08\x09\x0a" + bytes(209)))
check("DMX window is 1-based", d.data == b"\x07\x08\x09\x0a")
check("other universes are ignored", not d.feed(build_artdmx(1, 1, bytes(512))))

rx = receiver.Receiver(ROOM)
rx.start()
try:
    rng = np.random.default_rng(0)
    ceil, tri = (rng.integers(0, 256, n * 3, np.uint8).tobytes() for n in (1600, 1014))
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        for port, data in ((receiver.DDP_PORT, ceil), (receiver.TRIANGLE_PORT, tri)):
            for o in range(0, len(data), 1440):
                s.sendto(ddp(data[o:o + 1440], o, o + 1440 >= len(data)), (receiver.HOST, port))
        s.sendto(build_artdmx(1, 0, bytes(i % 256 for i in range(512))), (receiver.HOST, receiver.ARTNET_PORT))
    time.sleep(0.3)
    snap = rx.snapshot()
    check("ceiling and triangle stay separate over UDP", snap[:4800] == ceil and snap[4800:7842] == tri)
    check("DMX arrives over UDP", snap[7842:7846] == bytes((43, 44, 45, 46)))
    # the screen: 70 packets a picture, 40 pictures a second, sampled by a recorder at the same time
    check("no picture while nobody sends one", rx.picture() is None)
    # each picture is one brightness: a torn or lost one would show
    pictures = [bytes([i * 2 + 40]) * (64 * 512 * 3) for i in range(80)]
    rec = recording.Recorder(rx)
    rec.start()
    t0, torn = time.perf_counter(), 0
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        for i, p in enumerate(pictures):
            for o in range(0, len(p), 1440):
                s.sendto(ddp(p[o:o + 1440], o, o + 1440 >= len(p)), (receiver.HOST, receiver.SCREEN_PORT))
            time.sleep(max(0.0, t0 + (i + 1) / 40 - time.perf_counter()))
            now = rx.picture()
            torn += now is not None and len(set(now[::997])) > 1
    took = time.perf_counter() - t0
    check("40 pictures a second arrive whole", rx.screen.count >= 78 and not torn, f"{rx.screen.count} of 80 in {took:.1f} s, {torn} torn")
    frames = rec.finish()
    check("the recorder takes the screen along", rec.screen is not None and rec.screen.count == len(frames) > 60)
    time.sleep(receiver.STALE_S)
    check("a silent source goes dark", not any(rx.snapshot()) and rx.picture() is None)
finally:
    rx.stop()

# ── saved shows ───────────────────────────────────────────────────────
with tempfile.TemporaryDirectory() as tmp:
    frames = [bytes(np.random.default_rng(i).integers(0, 256, 7986, np.uint8)) for i in range(recording.ROWS_PER_FILE + 5)]
    out = recording.save(frames, "A/B: test?", (1600, 1014), root=Path(tmp))
    meta = json.loads((out / "meta.json").read_text())
    back = np.concatenate([np.asarray(Image.open(out / n)) for n in meta["files"]]).reshape(len(frames), -1)
    check("saved shows are lossless", back[:, :7986].tobytes() == b"".join(frames))
    check("live takes never overwrite", recording.save(frames[:2], "A/B: test?", (1600, 1014), root=Path(tmp)) != out)

    # The screen's pictures: the number of each written in it as 12 fat bits.
    def picture(i: int) -> np.ndarray:
        a = np.zeros(recording.SCREEN, np.uint8)
        for k in range(12):
            a[8:56, k * 32 + 4:k * 32 + 28] = [200, 60, 20] if i >> k & 1 else 0
        return a

    def read(out: Path, i: int) -> np.ndarray:
        m = json.loads((out / "meta.json").read_text())["screen"]
        sheet = np.asarray(Image.open(out / m["files"][i // m["per_file"]]).convert("RGB"))
        return sheet[i % m["per_file"] * 64:][:64]

    def number(a: np.ndarray) -> int:
        return sum(1 << k for k in range(12) if a[32, k * 32 + 16, 0] > 100)

    out = recording.save(frames[:130], "with a screen", (1600, 1014), root=Path(tmp), screen=np.stack([picture(i) for i in range(130)]))
    m = json.loads((out / "meta.json").read_text())["screen"]
    check("every picture is in its place", (m["fps"], m["frames"]) == (40, 130) and all(number(read(out, i)) == i for i in range(130)))
    linear = (np.asarray(read(out, 1)[32, 16], float) / 255) ** 2.2 * 255
    check("colours survive", np.abs(linear - [200, 60, 20]).max() < 14, str(linear))
    out = recording.save(frames[:130], "slower", (1600, 1014), root=Path(tmp), screen=[picture(i) for i in range(65)])
    check("fewer pictures mean a lower rate", json.loads((out / "meta.json").read_text())["screen"]["fps"] == 20)
    check("the list says which have a screen", {r["id"]: r["screen"] for r in recording.index(Path(tmp))} == {"a-b-test": False, "a-b-test-2": False, "with-a-screen": True, "slower": True})
    w, rng = recording.ScreenWriter(), np.random.default_rng(0)
    grain = [(rng.random(recording.SCREEN) ** 6 * 90).astype(np.uint8) for _ in range(8)]
    for i in range(200):
        w.add(np.maximum(np.roll(picture(i * 37 % 4096), i * 3, 1), grain[i % 8] if i % 80 < 20 else 0))
    size = sum(map(len, w.finish().sheets)) / 5 * 240
    check("four minutes stay well under 40 MB", size < 38e6, f"{size / 1e6:.0f} MB")

# ── notes ─────────────────────────────────────────────────────────────
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / "notes"
    a = notes.add("Pop Off", 100.04, "  the triangle\nis late ", show="premade show", root=root)
    b = notes.add("pop_off", 60.0, kind="great", root=root)
    saved = json.loads((root / "pop_off.json").read_text(encoding="utf-8"))
    check("a song has one file, whatever it is called", a["file"] == b["file"] == "pop_off" and saved["song"] == "Pop Off")
    check("notes are in the song's order, with time and bar",
          [(n["time"], n.get("text"), n.get("kind")) for n in saved["notes"]] == [("1:00.0", None, "great"), ("1:40.0", "the triangle is late", None)]
          and abs(saved["notes"][0]["bar"] - 36.48) < 0.1, str(saved))
    c = notes.add("Brand new / song: Ü?", 5, "ja", root=root)
    check("other songs work, and can't leave the folder", (root / f"{c['file']}.json").is_file() and "bar" not in c["note"]
          and notes.add("../../x", 1, "y", root=root)["file"] == "x")
    d = notes.add("", None, "no idea what plays", root=root)
    check("without a song it goes to the day, with the time of day", d["file"].startswith("live-20") and "at" not in d["note"])
    notes.change("pop_off", a["note"]["id"], "it is early", root=root)
    gone = notes.change("pop_off", b["note"]["id"], None, root=root)
    left = json.loads((root / "pop_off.json").read_text(encoding="utf-8"))["notes"]
    check("edit and delete", [n["text"] for n in left] == ["it is early"] and gone["kind"] == "great")
    notes.restore("pop_off", gone, root=root)
    check("undo", len(json.loads((root / "pop_off.json").read_text(encoding="utf-8"))["notes"]) == 2)
    (root / "pop_off.json").write_text("{ broken", encoding="utf-8")
    e = notes.add("Pop Off", 3, "still kept", root=root)
    check("a file broken by hand is left alone", e["file"] == "pop_off-more" and (root / "pop_off.json").read_text() == "{ broken")
    check("the list skips what it can't read", {s["file"] for s in notes.everything(root)} == {"pop_off-more", c["file"], "x", d["file"]})
    for bad in ("../x", "a/../../x"):
        try:
            notes.change(bad, 1, None, root=root)
            check(f"{bad} is refused", False)
        except ValueError:
            check(f"{bad} is refused", True)

# ── two versions of a show, live, in a real page (needs node with playwright) ──
PAGE = r"""
const { chromium } = require("playwright");
const check = (name, ok, detail) => console.log(JSON.stringify([name, !!ok, detail === undefined ? "" : JSON.stringify(detail)]));
(async () => {
  const b = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const p = await b.newPage({ viewport: { width: 700, height: 420 } }), wrong = [], wait = ms => p.waitForTimeout(ms);
  p.on("pageerror", e => wrong.push(e.message));
  let note;
  await p.route("**/notes/add", r => { note = JSON.parse(r.request().postData()); r.fulfill({ json: { songs: [], added: { file: "x", note: { id: 1, time: "0:01.0" } } } }); });
  await p.goto(process.argv[2]);
  await p.waitForFunction(() => window.viz?.cast(), null, { timeout: 40000 });
  // The colour of each room: today's is red, the first one green. The room's own light tells, not only the lamps.
  const seen = () => p.evaluate(async () => {
    await new Promise(requestAnimationFrame);
    viz.composer.renderer.getContext().finish();
    const c = document.createElement("canvas"), g = c.getContext("2d");
    return await new Promise(ok => requestAnimationFrame(() => {
      const v = document.querySelector("#view"); c.width = v.width; c.height = v.height; g.drawImage(v, 0, 0);
      const who = (x0, x1) => { const d = g.getImageData(x0 * c.width | 0, 0, (x1 - x0) * c.width | 0, c.height).data; let r = 0, q = 0; for (let i = 0; i < d.length; i += 4) { r += d[i]; q += d[i + 1]; } return r > 1.5 * q ? "red" : q > 1.5 * r ? "green" : `${r} ${q}`; };
      ok([who(0, 0.45), who(0.55, 1)].join());
    }));
  });
  const until = async want => { let s; for (let i = 0; i < 40; i++) { s = await seen(); if (s === want) break; await wait(100); } return s; };
  const is = async (name, want) => { const s = await until(want); check(name, s === want, s); };
  await is("one room, today's version", "red,red");
  check("a choice of two", (await p.locator("#designs button:visible").allTextContents()).join() === "First version,Today's");
  await p.keyboard.press("v"); await is("V: the other one", "green,green");
  await p.keyboard.press("v"); await is("and back", "red,red");
  await p.keyboard.press("c"); await is("C: both, side by side", "red,green");
  await p.keyboard.press("s"); await is("S: one picture with a line", "red,green");
  check("the line is there", await p.isVisible("#line"));
  await p.keyboard.press("v"); await is("V: they change places", "green,red");
  await p.keyboard.press("s"); await is("side by side again", "green,red");
  const noted = async () => { for (let i = 0; i < 40 && !note; i++) await wait(100); const n = note; note = null; return n || {}; };
  await p.keyboard.press("g"); note = await noted();
  check("a note is about both", note.show === "First version and Today's, compared", note); note = null;
  await p.mouse.click(660, 230); await wait(300); await p.keyboard.press("t"); note = await noted();
  check("or about the one that was clicked", note.show === "Today's", note);
  await p.setViewportSize({ width: 420, height: 800 }); await wait(800);
  const s = await p.evaluate(() => [viz.camera.aspect, document.querySelectorAll(".who")[1].getBoundingClientRect().top]);
  check("over each other in a tall window", s[0] > 1 && s[1] > 150, s);
  await p.setViewportSize({ width: 700, height: 420 });
  await p.keyboard.press("c"); await is("C: one room again", "green,green");
  await fetch(process.argv[2] + "/version", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ against: "over" }) });      // the song is over
  await p.waitForFunction(() => !viz.cast());
  await p.keyboard.press("c"); await wait(200);
  check("without a premade song it says why", /No song with a premade show/.test(await p.textContent("#said")), await p.textContent("#said"));
  check("no errors in the page", !wrong.length, wrong);
  await b.close();
})().catch(e => { check("the page ran to its end", false, e.message.slice(0, 400)); process.exit(1); });
"""


def compared() -> None:
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('playwright')"], capture_output=True).returncode:
        print("SKIP  comparing in the page: needs node with playwright")
        return
    import uvicorn

    from visualizer.server import make_app
    rx = receiver.Receiver(ROOM)                   # not started: the lighting software is played here
    plays, asked = {"version": "", "other": "first", "on": True}, []
    room = {v: bytes(c * 2614) + bytes(count) for v, c in (("", (200, 0, 0)), ("first", (0, 200, 0)))}
    rx.snapshot = lambda: room[plays["version"]]
    rx.line.lights = lambda: room[plays["other"]] if {"watch": True} in asked else None
    rx.line.state = lambda: {"song": "pop_off", "title": "Pop Off", **plays, "why": "", "versions": [["first", "First version"], ["", "Today's"], ["auto", "Automatic"]]} if plays["on"] else {"why": "No song with a premade show is playing."}

    def say(what):
        asked.append(what)
        if what.get("against") == "over":
            plays["on"] = False
        elif what.get("version", "") is None:
            plays.update(version=plays["other"], other=plays["version"])
        return True
    rx.line.say = say
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(make_app(rx), host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        (Path(tmp) / "page.js").write_text(PAGE, encoding="utf-8")
        with subprocess.Popen([node, str(Path(tmp) / "page.js"), f"http://127.0.0.1:{port}"], stdout=subprocess.PIPE, text=True, encoding="utf-8") as run:
            for line in run.stdout:
                check(*json.loads(line))
    server.should_exit = True


compared()
print(f"\n{'ALL PASS' if not fails else f'{fails} FAILED'}")
sys.exit(bool(fails))
