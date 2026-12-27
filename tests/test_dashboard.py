"""The desk in the browser: every key does what it says, and nothing held stays held.

    python tests/test_dashboard.py

Runs the real show (visualizer.show_runner, no real lights) on a made-up track and plays it with
real touches, mouse and keys. Needs node with playwright for that; without them only the pages
are checked.
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
fails = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global fails
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  ' + detail if detail and not ok else ''}", flush=True)


def track(path: Path, seconds=70, bpm=128, rate=44100) -> None:
    """Kicks, hats and a bass note: enough to find a beat in."""
    import soundfile as sf
    t = np.arange(seconds * rate) / rate
    beat, off = t % (60 / bpm), (t + 30 / bpm) % (60 / bpm)
    kick = np.sin(2 * np.pi * (50 * beat + 6 * (1 - np.exp(-beat * 30)))) * np.exp(-beat * 9)
    hat = np.random.default_rng(1).normal(size=len(t)) * np.exp(-off * 60)
    sf.write(path, 0.6 * kick + 0.12 * hat + 0.15 * np.sin(2 * np.pi * 55 * t), rate)


BROWSER = r"""
const { chromium } = require("playwright");
const url = process.argv[2], check = (name, ok, detail) => console.log(JSON.stringify([name, !!ok, detail === undefined ? "" : JSON.stringify(detail)]));
const wait = ms => new Promise(r => setTimeout(r, ms));
const state = async () => (await fetch(url + "/desk")).json();
/** The state once it is as wanted, or after a while. */
async function until(want, ms = 1500) { let s; for (const end = Date.now() + ms; ;) { s = await state(); if (want(s) || Date.now() > end) return s; await wait(25); } }
const is = async (name, want, show) => { const s = await until(want); check(name, want(s), show?.(s)); };

(async () => {
  const browser = await chromium.launch();
  const wrong = [];
  const open = async o => { const c = await browser.newContext(o), p = await c.newPage(); p.on("pageerror", e => wrong.push(e.message)); p.on("console", m => m.type() === "error" && wrong.push(m.text())); await p.goto(url); await p.waitForSelector("body:not(.away) .palettes button", { state: "attached" }); return p; };
  const p = await open({ viewport: { width: 1280, height: 720 } });
  await until(s => s.lock > .9 && !s.silent, 15000);

  // ── one press each ──
  const drops = async () => (await state()).drops, held = s => s.held.join();
  let n = await drops();
  await p.click("#drop");
  await is("Drop drops", s => s.drops === n + 1, s => [n, s.drops]);
  await wait(900);
  await p.keyboard.press("Space");
  await is("space drops, also with a key in focus", s => s.drops === n + 2, s => [n, s.drops]);
  let turn = (await state()).turn;
  await p.keyboard.press("n");
  await is("N turns to the next look", s => s.turn > turn);
  await p.click("[data-value=white]");
  await wait(60);
  check("a hit is seen in the picture", Buffer.from((await state()).picture.leds, "base64")[300] > 100);
  await p.click(".palettes button:nth-child(4)");
  await is("a colour is pinned", s => s.palette_pin && s.colors === s.palette_pin, s => s.palette_pin);
  await p.click("[data-mood=calm]");
  await is("energy is pinned", s => s.mood_pin === "calm");
  await p.keyboard.press("4");
  await is("4 is a design for the whole room", s => new Set(Object.values(s.designs)).size === 1 && s.designs.ceiling !== "forge", s => s.designs);
  await p.click(".scope button:nth-child(3)");
  await p.click(".designs button:nth-child(1)");
  await is("one surface gets its own design", s => s.designs.triangle === "forge" && s.designs.ceiling !== "forge", s => s.designs);
  await p.click("[data-name=mid] .onoff");
  await is("the middle heads are off", s => s.off.includes("mid"));
  await p.click("[data-name=screen] .onoff");
  await is("the LED screen is off", s => s.off.includes("screen"), s => [s.screen, s.off]);
  await p.click("[data-name=screen] .onoff");
  await is("and on again", s => !s.off.includes("screen"));
  await p.click(".scope [data-scope=screen]");
  await p.click(".designs button:nth-child(1)");
  await is("the LED screen follows a design of its own", s => s.designs.screen === "forge" && s.designs.ceiling !== "forge", s => s.designs);
  const box = await p.locator("[data-name=ceiling] .track").boundingBox();
  await p.mouse.move(box.x + 20, box.y + 10); await p.mouse.down(); await p.mouse.move(box.x + 20, box.y + box.height * .6, { steps: 5 }); await p.mouse.up();
  await is("a fader is moved", s => Math.abs(s.levels.ceiling - .4) < .03, s => s.levels);
  await p.locator("[data-name=master] .track").focus(); await p.keyboard.press("ArrowDown");
  await is("a fader listens to arrows", s => Math.abs(s.master - .95) < .01, s => s.master);
  await wait(500);
  check("what is changed is listed", await p.locator(".chip").count() === 6, await p.locator(".chip").allTextContents());
  await p.click("#handback");
  await is("one press gives everything back", s => !s.palette_pin && !s.mood_pin && !s.off.length && s.levels.ceiling === 1 && s.master === 1 && new Set(Object.values(s.designs)).size === 1);
  await p.waitForSelector("#alone:visible");
  await p.keyboard.press("Escape");
  await is("escape is blackout", s => s.blackout);
  await p.click("#note button");
  await is("and it is easy to leave", s => !s.blackout);

  // ── held with keys and mouse ──
  await p.keyboard.down("b"); await wait(1200);
  await is("B builds", s => held(s) === "build" && s.build > 0 && s.mood !== "drop", s => [s.held, s.build, s.mood]);
  check("and the key fills", await p.evaluate(() => +getComputedStyle(document.querySelector("#build")).getPropertyValue("--fill")) > .02);
  n = await drops(); await p.keyboard.up("b");
  await is("letting go drops", s => s.drops === n + 1 && !s.held.length, s => [n, s.drops, s.held]);
  await p.keyboard.down("Shift"); await p.keyboard.down("s"); await p.keyboard.up("Shift");
  await is("shift S is the fast strobe", s => held(s) === "strobe_fast", held);
  await p.keyboard.up("s");
  await is("until S is up, whatever shift does", s => !s.held.length, held);
  await p.keyboard.down("w"); await until(s => s.held.length);
  await p.evaluate(() => dispatchEvent(new Event("blur")));
  await is("losing the focus lets go", s => !s.held.length, held);
  await p.keyboard.up("w");

  // ── held with fingers ──
  const t = await open({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }), cdp = await t.context().newCDPSession(t);
  const at = async (hold, id) => { const b = await t.locator(`#play [data-hold=${hold}]`).boundingBox(); return { x: b.x + b.width / 2, y: b.y + b.height / 2, id }; };
  const touch = (type, touchPoints) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints });
  const a = await at("only_ceiling", 1), b = await at("strobe", 2);
  await touch("touchStart", [a]); await touch("touchStart", [a, b]);
  await is("two fingers hold two things", s => held(s) === "strobe,only_ceiling", held);
  await touch("touchMove", [a, { ...b, x: 380, y: 30 }]); await wait(700);
  await is("a finger that slides off still holds", s => held(s) === "strobe,only_ceiling", held);
  await touch("touchEnd", [a]);
  await is("one up, the other stays", s => held(s) === "strobe", held);
  const t0 = Date.now(); await touch("touchCancel", []);
  await is("pointercancel lets go", s => !s.held.length, held);
  check("at once", Date.now() - t0 < 400, Date.now() - t0);
  n = await drops();
  await touch("touchStart", [await at("build", 1)]); await until(s => s.held.length); await touch("touchCancel", []);
  await is("a build the system interrupts ends", s => !s.held.length, held);
  await wait(300);
  check("without a drop", await drops() === n);
  await touch("touchStart", [await at("dark", 1)]); await until(s => s.held.length);
  const hide = on => t.evaluate(on => { Object.defineProperty(document, "hidden", { configurable: true, get: () => on }); document.dispatchEvent(new Event("visibilitychange")); }, on);
  await hide(true);
  await is("hiding the page lets go", s => !s.held.length, held);
  await wait(300);
  await touch("touchEnd", []); await hide(false);
  await t.waitForSelector("body:not(.away)");
  await touch("touchStart", [await at("white", 1)]);
  await is("back again, holds work", s => held(s) === "white", held);
  await t.close();
  await is("closing the page lets go", s => !s.held.length, held);

  // ── the line breaks ──
  const q = await (await browser.newContext()).newPage();
  let cut = false, lines = [];
  await q.routeWebSocket(/ws\/desk/, ws => { if (cut) return ws.close(); ws.connectToServer(); lines.push(ws); });
  await q.goto(url); await q.waitForSelector("body:not(.away)");
  cut = true; for (const ws of lines) await ws.close();
  await q.waitForSelector("body.away #note:visible");
  check("a lost connection is said", /no connection/i.test(await q.locator("#note").textContent()));
  turn = (await state()).turn; await q.keyboard.press("n"); await wait(200);
  check("and no key pretends", await q.locator("#toast.on").count() === 1 && (await state()).turn === turn);
  cut = false;
  await q.waitForSelector("body:not(.away)", { timeout: 4000 });
  check("it comes back by itself", await q.locator("#note").isHidden());

  // ── a premade show with an older version (the track here has none, so the show's words are changed on the way) ──
  const v = await (await browser.newContext()).newPage(), asked = [];
  let has = "";
  await v.routeWebSocket(/ws\/desk/, ws => {
    const s = ws.connectToServer();
    s.onMessage(m => { const d = JSON.parse(m); if (d.designs) d.premade = { song: "pop_off", title: "Pop Off", position: 9, on: has !== "auto", version: has, other: "first", versions: [["first", "First version"], ["", "Today's"], ["auto", "Automatic"]] }; ws.send(JSON.stringify(d)); });
    ws.onMessage(m => { const d = JSON.parse(m); if (d.do === "version") { asked.push(d.value); has = d.value; } else s.send(m); });
  });
  await v.goto(url); await v.waitForSelector("#version:visible");
  check("the older version is offered", await v.textContent("#version") === "Use first version", await v.textContent("#version"));
  await v.click("#version"); await v.waitForFunction(() => /today/.test(document.querySelector("#version").textContent));
  check("and it says which one plays", /first version/.test(await v.textContent("#alone")), await v.textContent("#alone"));
  await v.keyboard.press("v"); await wait(200);
  check("V goes back", asked.join() === "first,", asked);
  const no = await (await fetch(url + "/desk", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ do: "version", value: "first" }) })).json();
  check("without such a song nothing changes", !no.ok && /no song/.test(no.error), no);

  for (const [w, h] of [[1280, 720], [1920, 1080], [1024, 768], [820, 1180], [390, 844], [375, 667], [844, 390]]) {
    await p.setViewportSize({ width: w, height: h }); await wait(120);
    const bad = await p.evaluate(() => [...(document.documentElement.scrollHeight > innerHeight || document.documentElement.scrollWidth > innerWidth ? ["scrolls"] : []),
      ...[...document.querySelectorAll("button, .track")].filter(e => e.offsetParent && !e.closest("dialog, #chips")).filter(e => { const r = e.getBoundingClientRect(); return r.width < 47.5 || r.height < 47.5 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1; }).map(e => e.textContent.trim())]);
    check(`everything fits and is big enough at ${w} x ${h}`, !bad.length, bad);
  }
  check("no errors in the page", !wrong.length, wrong);
  await browser.close();
})().catch(e => { check("the browser part ran to its end", false, e.message.slice(0, 400)); process.exit(1); });
"""


def main() -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        track(tmp / "t.wav")
        code = (f"import sys, config; config.DASHBOARD_PORT = {port}; sys.argv = ['x', {str(tmp / 't.wav')!r}]\n"
                "from visualizer import show_runner; show_runner.main()")
        with open(tmp / "log", "w") as log:
            show = subprocess.Popen([sys.executable, "-c", code], cwd=ROOT, stdout=log, stderr=log, env=os.environ | {"KNOWN_SONGS_DIR": str(tmp / "known")})
        try:
            for _ in range(80):
                try:
                    if get(url + "/desk")[0].get("designs"):
                        break
                except OSError:
                    time.sleep(0.5)
            page, old = (urllib.request.urlopen(url + p).read().decode() for p in ("/", "/old"))
            check("/ is the new page, /old the old one", "/live/desk.js" in page and '"/ws"' in old)
            kind = urllib.request.urlopen(url + "/live/desk.js").headers["content-type"]
            check("modules are served as javascript", "javascript" in kind, kind)
            files = "".join(f.read_text(encoding="utf-8") for f in (ROOT / "dashboard" / "live").glob("*.*") if f.suffix in (".html", ".css", ".js"))
            check("nothing comes from the internet", "https://" not in files and "//fonts" not in files)
            node = shutil.which("node")
            if not node or subprocess.run([node, "-e", "require('playwright')"], capture_output=True).returncode:
                print("SKIP  the keys: needs node with playwright")
                return
            (tmp / "drive.js").write_text(BROWSER, encoding="utf-8")
            with subprocess.Popen([node, str(tmp / "drive.js"), url], stdout=subprocess.PIPE, text=True, encoding="utf-8") as run:
                for line in run.stdout:
                    check(*json.loads(line))
        finally:
            show.terminate()
            show.wait(10)


def get(url):
    with urllib.request.urlopen(url, timeout=2) as r:
        return json.load(r), r.headers


if __name__ == "__main__":
    main()
    print(f"\n{'ALL PASS' if not fails else f'{fails} FAILED'}")
    sys.exit(bool(fails))
