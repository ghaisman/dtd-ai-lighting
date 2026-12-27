"""Older versions of the shows, kept so that they can be played and compared with today's.

    python -m choreo.songs.versions                       which there are
    python -m choreo.songs.versions save second "Second version" [--songs ignition pop_off]
    python -m choreo.songs.versions restore first ignition      makes it today's show again

A version is a folder in choreo/songs/saved with the shows and the notes they were made from. It draws
with today's tools (tune.py, show.py, room.py, screen.py): saving checks that it draws the same light.
"""
from __future__ import annotations

import argparse
import importlib
import json
import re
import shutil
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
SAVED = HERE / "saved"


def versions(slug: str) -> list[tuple[str, str]]:
    """(folder, title) of the saved versions of a song, oldest first."""
    found = []
    for f in SAVED.glob("*/about.json"):
        if (f.parent / f"{slug}.py").exists():
            about = json.loads(f.read_text(encoding="utf-8"))
            found.append((about["saved"], f.parent.name, about["title"]))
    return [(name, title) for _, name, title in sorted(found)]


def _moved(text: str, version: str) -> str:
    """The module's text for its new place: the tools stay where they are, its own files come along."""
    text = re.sub(r"^(\s*)from \.\.(\w)", r"\1from choreo.\2", text, flags=re.M)
    text = re.sub(r"^(\s*)from \.\. import", r"\1from choreo import", text, flags=re.M)
    text = re.sub(r"^(\s*)from \.(show|tune|guide|clock|lyrics)\b", r"\1from choreo.songs.\2", text, flags=re.M)
    return re.sub(r"\bTune\(\"(\w+)\"\)", rf'Tune("\1", "{version}")', text)


def _back(text: str) -> str:
    text = re.sub(r"^(\s*)from choreo\.songs\.(show|tune|guide|clock|lyrics)\b", r"\1from .\2", text, flags=re.M)
    text = re.sub(r"^(\s*)from choreo\.(\w)", r"\1from ..\2", text, flags=re.M)
    text = re.sub(r"^(\s*)from choreo import", r"\1from .. import", text, flags=re.M)
    return re.sub(r"\bTune\(\"(\w+)\", \"\w+\"\)", r'Tune("\1")', text)


def _files(folder: Path, slug: str):
    return [f for f in (folder / f"{slug}.py", *sorted(folder.glob(f"{slug}_*.py"))) if f.exists()]


def save(version: str, title: str, songs, source: Path = HERE) -> Path:
    if not re.fullmatch(r"[a-z]\w*", version):
        raise SystemExit("A version's name is one word of small letters.")
    to = SAVED / version
    if to.exists():
        raise SystemExit(f"{to} exists already.")
    (to / "data").mkdir(parents=True)
    (SAVED / "__init__.py").touch()
    (to / "__init__.py").touch()
    for slug in songs:
        for f in _files(source, slug):
            (to / f.name).write_text(_moved(f.read_text(encoding="utf-8"), version), encoding="utf-8")
        shutil.copy(source / "data" / f"{slug}.json", to / "data" / f"{slug}.json")
    (to / "about.json").write_text(json.dumps({"title": title, "saved": time.strftime("%Y-%m-%dT%H:%M")}, indent=1), encoding="utf-8")
    return to


def differs(a, b, want=("ceiling", "triangle", "movers", "screen"), moments=60) -> float:
    """The largest difference between two SongShows, over moments all through the song."""
    worst = 0.0
    for t in np.linspace(0.5, a.tune.seconds - 0.5, moments):
        x, y = a.draw(float(t), want), b.draw(float(t), want)
        pairs = [(x.ceiling, y.ceiling), (x.triangle, y.triangle), (x.heads.dim, y.heads.dim), (x.heads.az, y.heads.az), (x.screen, y.screen)]
        worst = max(worst, *(float(np.abs(p - q).max()) for p, q in pairs if p is not None))
    return worst


def restore(version: str, slug: str) -> None:
    for f in _files(HERE, slug):
        f.unlink()
    for f in _files(SAVED / version, slug):
        (HERE / f.name).write_text(_back(f.read_text(encoding="utf-8")), encoding="utf-8")
    shutil.copy(SAVED / version / "data" / f"{slug}.json", HERE / "data" / f"{slug}.json")


def main():
    from .show import SongShow, names
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="?", default="list", choices=("list", "save", "restore"))
    ap.add_argument("version", nargs="?")
    ap.add_argument("title", nargs="?", help="save: what people read; restore: the song")
    ap.add_argument("--songs", nargs="*")
    a = ap.parse_args()
    if a.what == "list":
        for n in names():
            print(f"{n:20}", ", ".join([f"{t} ({v})" for v, t in versions(n)] + ["today's"]))
    elif a.what == "save":
        songs = a.songs or names()
        print("saved to", save(a.version, a.title or a.version, songs))
        for n in songs:
            d = differs(SongShow(n), SongShow(n, a.version))
            print(f"  {n:20}", "draws the same" if d < 1e-6 else f"! differs by {d:.3f}")
    else:
        if (a.version, a.title) not in [(v, a.title) for v, _ in versions(a.title or "")]:
            raise SystemExit("No such version of that song.")
        kept = time.strftime("before_%Y%m%d_%H%M%S")
        save(kept, "Before restoring", [a.title])
        restore(a.version, a.title)
        importlib.invalidate_caches()
        print(f"{a.title} is the {a.version} version again. What was there is kept as {kept}.")


if __name__ == "__main__":
    main()
