"""What people say about a show while they watch it: one readable file per song in notes/."""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

from .recording import slug

ROOT = Path(__file__).resolve().parent.parent
NOTES = ROOT / "notes"
DASHBOARD = "http://127.0.0.1:8765/desk"
KINDS = ("great", "too much", "wrong or late")
_lock = threading.Lock()
_local = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # a proxy can't know this computer's own pages


@lru_cache(1)
def _premade() -> dict[str, tuple[str, str]]:
    """Every way to call a song with a premade show -> (its file's name, its title)."""
    out = {}
    for f in sorted((ROOT / "choreo" / "songs" / "data").glob("*.json")):
        try:
            title = json.loads(f.read_text(encoding="utf-8"))["title"]
        except (OSError, ValueError, KeyError):
            continue
        out[slug(f.stem)] = out[slug(title)] = (f.stem, title)
    return out


def _place(name: str, at: float) -> dict:
    """The bar and the part, where the song's grid is known: that is how choreographers count."""
    try:
        from choreo.songs.tune import Tune
        tune = _tune(name, Tune)
        parts = [p for t, p in tune.parts if t <= at]
        return {"bar": round(tune.at(at).bar, 2)} | ({"part": parts[-1]} if parts else {})
    except Exception:                          # a note without a bar is still a note
        return {}


def file_of(song: str) -> str:
    """The file (without .json) that notes on this song go to; without a song, the day's."""
    return _premade().get(slug(song), (slug(song),))[0] if song else slug(time.strftime("Live %Y-%m-%d"))


@lru_cache(4)
def _tune(name, make):
    return make(name)


def playing() -> dict:
    """What the show says about this moment: {"song", "at", "show"}, as far as it knows."""
    try:
        with _local.open(DASHBOARD, timeout=0.7) as r:
            s = json.load(r)
    except (OSError, ValueError):
        return {"file": file_of("")}
    song, premade = s.get("premade") or s.get("song") or {}, s.get("premade") or {}
    if s.get("on") is False:                   # one of the old effects has the lights
        show = str(s.get("effect", ""))
    elif premade.get("on"):
        titles = dict(premade.get("versions") or [])
        show = titles.get(premade.get("version"), "") if len(titles) > 2 else ""      # today's and the automatic one are always there
        show = show or "premade show"
    else:
        d = s.get("designs") or {}
        names = [str(n).capitalize() for n in d.values()]
        show = names[0] if len(set(names)) == 1 else ", ".join(f"{n} on {k}" for n, k in zip(names, d))
    out = {"show": show, "file": file_of(str(song.get("title") or ""))}
    if song.get("title"):
        out |= {"song": str(song["title"]), "at": float(song.get("position") or 0)}
    return out


def _load(path: Path) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d.get("notes"), list) else {"song": path.stem, "notes": []}
    except FileNotFoundError:
        return {"song": path.stem, "notes": []}


def _save(path: Path, d: dict) -> None:
    if not d["notes"]:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")             # never half a file, even if the power goes
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def everything(root: Path = NOTES) -> list[dict]:
    """[{"file", "song", "notes"}], the song written about last comes first."""
    out = []
    for f in root.glob("*.json"):
        try:
            out.append((f.stat().st_mtime, {"file": f.stem, **_load(f)}))
        except (OSError, ValueError, AttributeError):
            continue                           # someone edited it by hand: leave it alone
    return [d for _, d in sorted(out, key=lambda x: -x[0])]


def add(song: str, at: float | None, text: str = "", kind: str = "", show: str = "", part: str = "",
        root: Path = NOTES) -> dict:
    """Returns {"file", "note"}. Without a song it goes to the day's own file, with the time of day."""
    text, kind = " ".join(str(text).split())[:2000], kind if kind in KINDS else ""
    if not text and not kind:
        raise ValueError("an empty note")
    note = {"id": time.time_ns() // 1000}
    if song:
        file, title = _premade().get(slug(song), (slug(song), song))
        if at is not None:
            at = round(max(0.0, float(at)), 1)
            note |= {"at": at, "time": f"{int(at // 60)}:{at % 60:04.1f}"}
            note |= ({"part": part} if part else {}) | _place(file, at)
    else:
        title = time.strftime("Live %Y-%m-%d")
        file = slug(title)
        note["time"] = time.strftime("%H:%M:%S")
    note |= {k: v for k, v in (("kind", kind), ("text", text), ("show", str(show)[:200])) if v}
    note["written"] = time.strftime("%Y-%m-%d %H:%M")
    path = root / f"{file}.json"
    with _lock:
        try:
            d = _load(path)
        except (OSError, ValueError):          # edited by hand and broken: keep it, go on in another file
            file += "-more"
            path = root / f"{file}.json"
            d = _load(path)
        d["song"] = title
        d["notes"] = sorted([*d["notes"], note], key=lambda n: (n.get("at", 0), n["id"]))
        _save(path, d)
    return {"file": file, "note": note}


def change(file: str, id: int, text: str | None, root: Path = NOTES) -> dict | None:
    """Another text for a note, or None to delete it. Returns the note as it was."""
    path = root / f"{file}.json"
    if path.parent.resolve() != root.resolve():
        raise ValueError("no such song")
    with _lock:
        d = _load(path)
        note = next((n for n in d["notes"] if n.get("id") == id), None)
        if note is None:
            return None
        before = dict(note)
        text = None if text is None else " ".join(text.split())[:2000]
        if text is None or not (text or note.get("kind")):
            d["notes"].remove(note)
        else:
            note["text"] = text
        _save(path, d)
        return before


def restore(file: str, note: dict, root: Path = NOTES) -> None:
    """Undo of a deletion."""
    path = root / f"{file}.json"
    if path.parent.resolve() != root.resolve() or not isinstance(note.get("id"), int):
        raise ValueError("no such note")
    with _lock:
        d = _load(path)
        if d["song"] == path.stem:
            d["song"] = _premade().get(slug(file), (file, file))[1]
        if all(n.get("id") != note["id"] for n in d["notes"]):
            d["notes"] = sorted([*d["notes"], note], key=lambda n: (n.get("at", 0), n["id"]))
        _save(path, d)
