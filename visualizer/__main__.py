"""See the light show in 3D, without the lights.

    python -m visualizer                    run the show live on this PC's audio
    python -m visualizer --view-only        just the viewer (saved shows, or
                                            packets from something else)
    python -m visualizer render song.wav    play a song through the show and
                                            save it, so you can scrub through it
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = 8767


def start_show(*args: str) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-m", "visualizer.show_runner", *args], cwd=ROOT)


def stop_show(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()


def render(song: Path, title: str, sections: Path | None, note: str, choreo: list) -> int:
    import json

    import soundfile as sf

    from . import recording
    from .receiver import Receiver

    seconds = sf.info(str(song)).duration
    marks = json.loads(sections.read_text()) if sections else []
    rx = Receiver()
    rx.start()
    proc = start_show(str(song.resolve()), *choreo)
    try:
        for _ in range(600):
            if rx.started.wait(0.1):
                break
            if proc.poll() is not None:
                print("The lighting software stopped before the song began. "
                      "Its messages are above.")
                return 1
        else:
            print("The lighting software didn't start within a minute.")
            return 1
        print(f"Playing {song.name} through the show ({seconds:.0f} s, real time)...")
        rec = recording.Recorder(rx, rx.start_time)
        rec.start()
        end = rx.start_time + seconds
        while time.perf_counter() < end:
            if proc.poll() is not None:
                print("The lighting software stopped mid-song; nothing saved.")
                return 1
            time.sleep(0.1)
        frames = rec.finish()[:int(seconds * recording.FPS)]
        out = recording.save(frames, title, (rx.ceiling.size // 3, rx.triangle.size // 3),
                             audio=song, sections=marks, note=note, screen=rec.screen)
        c, t, d, p = (n / seconds for n in rx.counts())
        print(f"Saved {out}  (ceiling {c:.0f}, triangle {t:.0f}, DMX {d:.0f}, screen {p:.0f} frames/s)")
        return 0
    finally:
        stop_show(proc)
        rx.stop()


def serve(view_only: bool, port: int, browser: bool, choreo: list) -> int:
    import uvicorn

    from .receiver import Receiver
    from .server import make_app, stamp

    rx = Receiver()
    rx.start()
    proc = None if view_only else start_show(*choreo)
    url = f"http://localhost:{port}"
    print(f"\nVisualizer: {url}\nDashboard:  http://localhost:8765\n"
          "Nothing is sent to the real lights. Ctrl+C stops both.\n")
    if browser:
        threading.Timer(1.5, webbrowser.open, (f"{url}/?v={stamp()}",)).start()
    try:
        uvicorn.run(make_app(rx), host="127.0.0.1", port=port, log_level="warning",
                    ws_per_message_deflate=False)       # it never leaves this computer: squeezing the screen costs more than it saves
    finally:
        if proc:
            stop_show(proc)
        rx.stop()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="python -m visualizer", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--view-only", action="store_true")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--playing", help="with render: as if Spotify said that this song of choreo/songs plays")
    ap.add_argument("--choreo", help="which choreography, as config.CHOREO")
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("render", help="save a show for a song file")
    r.add_argument("song", type=Path)
    r.add_argument("--title", default="")
    r.add_argument("--sections", type=Path, help='JSON: [[seconds, "name"], ...]')
    r.add_argument("--note", default="")
    a = ap.parse_args()
    choreo = ["--choreo", a.choreo] if a.choreo is not None else []
    choreo += ["--playing", a.playing] if a.playing else []
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.winmm.timeBeginPeriod(1)   # else sleeps round up to 16 ms
    try:
        if a.cmd == "render":
            if not a.song.is_file():
                ap.error(f"no such file: {a.song}")
            return render(a.song, a.title or a.song.stem, a.sections, a.note, choreo)
        return serve(a.view_only, a.port, not a.no_browser, choreo)
    except RuntimeError as e:
        print(e)
        return 1
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
