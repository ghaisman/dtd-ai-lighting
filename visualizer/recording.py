"""Saved shows: a folder of PNGs, one pixel row per frame.

A row is the ceiling LEDs, then the triangle LEDs, then the DMX window packed
three channels to a pixel. PNG is lossless and any browser can decode it.
"""
from __future__ import annotations

import json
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


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "show"


class Recorder(threading.Thread):
    """Samples the receiver at a fixed rate until stop()."""

    def __init__(self, rx: Receiver, start_at: float | None = None) -> None:
        super().__init__(daemon=True, name="viz-recorder")
        self.rx, self.start_at = rx, start_at
        self.frames: list[bytes] = []
        self._halt = threading.Event()

    def run(self) -> None:
        t0 = self.start_at if self.start_at is not None else time.perf_counter()
        while not self._halt.is_set():
            wait = t0 + len(self.frames) / FPS - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            self.frames.append(self.rx.snapshot())

    def finish(self) -> list[bytes]:
        self._halt.set()
        self.join(2)
        return self.frames


def save(frames: list[bytes], title: str, leds: tuple[int, int],
         audio: Path | None = None, sections: list | None = None,
         note: str = "", root: Path = RECORDINGS, song: str = "", design: str = "") -> Path:
    """leds = (ceiling count, triangle count). Returns the recording folder. Shows with the same
    `song` and another `design` can be compared and mixed in the viewer."""
    if not frames:
        raise ValueError("nothing was recorded")
    out = root / slug(title)
    if audio is None and out.exists():         # live takes never overwrite
        n = 2
        while (root / f"{slug(title)}-{n}").exists():
            n += 1
        out = root / f"{slug(title)}-{n}"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("frames-*.png"):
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
    ov = np.stack([[lane[a:max(b, a + 1)].mean(0) for a, b in zip(edges, edges[1:])]
                   for lane in lanes])
    ov = 255 * (ov / max(1.0, ov.max())) ** 0.6
    Image.fromarray(ov.astype(np.uint8)).save(out / "overview.png")

    meta = {"title": title, "note": note, "fps": FPS, "frames": len(img),
            "rows_per_file": ROWS_PER_FILE, "files": files,
            "bytes_per_frame": raw.shape[1], "sections": sections or []}
    if song:
        meta |= {"song": song, "design": design}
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
                          **{k: m[k] for k in ("song", "design") if k in m}})
        except (OSError, ValueError, KeyError):
            continue
    return items
