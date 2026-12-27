"""Saved shows: a folder of PNGs, one pixel row per frame.

A row is the ceiling LEDs, then the triangle LEDs, then the DMX window packed
three channels to a pixel. PNG is lossless and any browser can decode it.

The LED screen would be a gigabyte that way. Its pictures are kept as WebP, a second
of them stacked in one file, in sRGB so that what is lost is lost where eyes don't look.
"""
from __future__ import annotations

import io
import json
import queue
import re
import shutil
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image

from .receiver import Receiver

RECORDINGS = Path(__file__).with_name("recordings")
FPS = 40
ROWS_PER_FILE = 800
OVERVIEW_COLUMNS = 1200
SCREEN = (64, 512, 3)
PER_SHEET = 40                         # screen pictures in one file
SHEET_BYTES = 140_000                  # per second of show, on average: 4 minutes stay under 35 MB
QUALITIES = (84, 70, 52, 34, 18, 5)

_u = np.arange(256) / 255
_TO_SRGB = (np.where(_u <= 0.0031308, _u * 12.92, 1.055 * _u ** (1 / 2.4) - 0.055) * 255 + 0.5).astype(np.uint8).tobytes()


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "show"


class ScreenWriter:
    """Squeezes the screen's pictures as they come, so that a long take fits in memory."""

    def __init__(self, fps: float = FPS) -> None:
        self.fps, self.count, self.lit = fps, 0, False
        self.sheets: list[bytes] = []
        self.colors: list[np.ndarray] = []     # each picture's average, for the scrub bar
        self._stack: list[bytes] = []
        self._level, self._spare = 0, 0        # which quality; bytes that quiet passages left over
        self._black: dict[int, bytes] = {}

    def add(self, picture) -> None:
        """RGB bytes or an array (64, 512, 3), linear like every light here; None is dark."""
        if picture is None:
            raw = bytes(SCREEN[0] * SCREEN[1] * 3)
        else:
            raw = picture if isinstance(picture, bytes) else np.asarray(picture, np.uint8).tobytes()
        if len(raw) != SCREEN[0] * SCREEN[1] * 3:
            raise ValueError(f"a picture for the screen has {SCREEN[0]} x {SCREEN[1]} x 3 bytes, not {len(raw)}")
        self.colors.append(np.frombuffer(raw, np.uint8).reshape(-1, 3)[::7].mean(0))
        self._stack.append(raw.translate(_TO_SRGB))
        self.count += 1
        if len(self._stack) == PER_SHEET:
            self._flush()

    def _flush(self) -> None:
        n, raw = len(self._stack), b"".join(self._stack)
        self._stack = []
        dark = not raw.strip(b"\0")
        self.lit |= not dark
        if dark and n in self._black:
            sheet = self._black[n]
        else:
            image = Image.frombytes("RGB", (SCREEN[1], SCREEN[0] * n), raw)
            most = SHEET_BYTES / self.fps * n + self._spare / 4
            while True:
                out = io.BytesIO()
                image.save(out, "WEBP", quality=QUALITIES[self._level], method=2)
                sheet = out.getvalue()
                if len(sheet) <= most or self._level + 1 == len(QUALITIES):
                    break
                self._level += 1
            if len(sheet) < most * 0.6 and self._level:
                self._level -= 1               # try a better one next time
            if dark:
                self._black[n] = sheet
        self._spare = max(0, self._spare + SHEET_BYTES / self.fps * n - len(sheet))
        self.sheets.append(sheet)

    def finish(self) -> "ScreenWriter":
        if self._stack:
            self._flush()
        return self


def _written(screen, frames: int, fps: float | None) -> ScreenWriter:
    if isinstance(screen, ScreenWriter):
        return screen.finish()
    if fps is None:
        if not hasattr(screen, "__len__"):
            fps = FPS
        else:                                  # fewer pictures than frames: a lower rate, a whole number if one fits
            fps = len(screen) * FPS / frames
            whole = round(fps)
            if abs(len(screen) - frames * whole / FPS) <= 1.01:
                fps = whole
    w = ScreenWriter(fps)
    for picture in screen:
        w.add(picture)
    return w.finish()


class Recorder(threading.Thread):
    """Samples the receiver at a fixed rate until stop()."""

    def __init__(self, rx: Receiver, start_at: float | None = None) -> None:
        super().__init__(daemon=True, name="viz-recorder")
        self.rx, self.start_at = rx, start_at
        self.frames: list[bytes] = []
        self._halt = threading.Event()
        # The screen is taken at the same moments, and squeezed beside it so that sampling stays punctual.
        self.screen: ScreenWriter | None = ScreenWriter()
        self._pictures: queue.SimpleQueue = queue.SimpleQueue()
        self._press = threading.Thread(target=self._squeeze, daemon=True, name="viz-recorder-screen")

    def _squeeze(self) -> None:
        for picture in iter(self._pictures.get, "end"):
            self.screen.add(picture)

    def run(self) -> None:
        t0 = self.start_at if self.start_at is not None else time.perf_counter()
        self._press.start()
        while not self._halt.is_set():
            wait = t0 + len(self.frames) / FPS - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            self.frames.append(self.rx.snapshot())
            self._pictures.put(self.rx.picture())
        self._pictures.put("end")

    def finish(self) -> list[bytes]:
        self._halt.set()
        self.join(2)
        self._press.join()
        if self.screen and not self.screen.finish().lit:
            self.screen = None                 # nothing was on it
        return self.frames


def save(frames: list[bytes], title: str, leds: tuple[int, int],
         audio: Path | None = None, sections: list | None = None,
         note: str = "", root: Path = RECORDINGS, song: str = "", design: str = "",
         screen=None, screen_fps: float | None = None) -> Path:
    """leds = (ceiling count, triangle count). Returns the recording folder. Shows with the same
    `song` and another `design` can be compared and mixed in the viewer.

    screen: the LED screen's pictures, uint8 (64, 512, 3) each, linear: an array, a generator (a whole
    song at once is a gigabyte) or a ScreenWriter. As many as there are frames, or fewer for a lower rate;
    picture i belongs to second i / screen_fps. A generator needs screen_fps unless it is FPS."""
    if not frames:
        raise ValueError("nothing was recorded")
    pictures = _written(screen, len(frames), screen_fps) if screen is not None else None
    out = root / slug(title)
    if audio is None and out.exists():         # live takes never overwrite
        n = 2
        while (root / f"{slug(title)}-{n}").exists():
            n += 1
        out = root / f"{slug(title)}-{n}"
    out.mkdir(parents=True, exist_ok=True)
    for old in (*out.glob("frames-*.png"), *out.glob("screen-*.webp")):
        old.unlink()

    raw = np.frombuffer(b"".join(frames), np.uint8).reshape(len(frames), -1)
    pad = -raw.shape[1] % 3
    img = np.pad(raw, ((0, 0), (0, pad))).reshape(len(frames), -1, 3)
    files = []
    for i in range(0, len(img), ROWS_PER_FILE):
        name = f"frames-{i // ROWS_PER_FILE:03d}.png"
        Image.fromarray(img[i:i + ROWS_PER_FILE]).save(out / name, optimize=True)
        files.append(name)

    # Scrub-bar picture: average ceiling and triangle colour over time.
    nc, nt = leds
    cols = min(OVERVIEW_COLUMNS, len(img))
    edges = np.linspace(0, len(img), cols + 1).astype(int)
    lanes = [img[:, :nc].mean(1), img[:, nc:nc + nt].mean(1)]
    if pictures and pictures.count:
        at = np.minimum(np.arange(len(img)) * pictures.fps // FPS, pictures.count - 1).astype(int)
        lanes.insert(0, np.stack(pictures.colors)[at])
    ov = np.stack([[lane[a:max(b, a + 1)].mean(0) for a, b in zip(edges, edges[1:])]
                   for lane in lanes])
    ov = 255 * (ov / max(1.0, ov.max())) ** 0.6
    Image.fromarray(ov.astype(np.uint8)).save(out / "overview.png")

    meta = {"title": title, "note": note, "fps": FPS, "frames": len(img),
            "rows_per_file": ROWS_PER_FILE, "files": files,
            "bytes_per_frame": raw.shape[1], "sections": sections or []}
    if song:
        meta |= {"song": song, "design": design}
    if pictures and pictures.count:
        names = [f"screen-{i:03d}.webp" for i in range(len(pictures.sheets))]
        for name, sheet in zip(names, pictures.sheets):
            (out / name).write_bytes(sheet)
        meta["screen"] = {"fps": pictures.fps, "frames": pictures.count, "rows": SCREEN[0], "cols": SCREEN[1],
                          "per_file": PER_SHEET, "files": names}
    if audio is not None:
        meta["audio"] = audio.name
        if audio.resolve() != (out / audio.name).resolve():
            shutil.copy(audio, out / audio.name)
    (out / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return out


def index(root: Path = RECORDINGS) -> list[dict]:
    items = []
    for f in sorted(root.glob("*/meta.json")):
        try:
            m = json.loads(f.read_text(encoding="utf-8"))
            items.append({"id": f.parent.name, "title": m["title"],
                          "seconds": m["frames"] / m["fps"],
                          "screen": "screen" in m,
                          **{k: m[k] for k in ("song", "design") if k in m}})
        except (OSError, ValueError, KeyError):
            continue
    return items
