"""
lightdesk/paths.py — every filesystem location the desk knows, resolved in
ONE place (LIGHTDESK.md §2.3).

Nothing else in the package may join a path from a string literal. That is
not tidiness: the draft rule (§2.2.1 R1) is a NAMING rule — a show that
keeps its `_` prefix can never arm — so the one function that decides
whether a path is a draft has to be the one function everything asks.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

# lightdesk/paths.py -> lightdesk/ -> the repo root
ROOT = Path(__file__).resolve().parent.parent
SHOWS = ROOT / "docs" / "shows"
MUSIC = ROOT / "music"
LOGS = ROOT / "logs"
DESK_LOGS = LOGS / "lightdesk"
STEM_CACHE = LOGS / "cache" / "stems"
PEAK_CACHE = LOGS / "cache" / "lightdesk"
GATE = LOGS / "gate"
WIRE_HARNESS = GATE / "wire_harness"
PATCHES = ROOT / "docs" / "design" / "patches"
WEB = Path(__file__).resolve().parent / "web"

SHOW_SUFFIX = ".timecode.json"
EXPANDED_SUFFIX = ".timecode.expanded.json"
ANCHORS_SUFFIX = ".timecode.anchors.npz"
ANNEX_SUFFIX = "_timeline.json"
SIDECAR_SUFFIX = ".lightdesk.json"

# A song key is the show file's stem: inzo_overthinker, levity_pop_off.
_SAFE = re.compile(r"^_?[A-Za-z0-9][A-Za-z0-9_.-]{0,120}$")


class PathError(ValueError):
    """A name that must never be joined onto a directory."""


def safe_key(name) -> str:
    """One show/song key, refused unless it is a bare filename token.

    The browser cannot browse disk (§7.1) and no route may be talked into
    reading `../../config.py`, so every user-supplied name funnels here.
    """
    s = str(name or "").strip()
    if s.endswith(SHOW_SUFFIX):
        s = s[: -len(SHOW_SUFFIX)]
    if s.endswith(".json"):
        s = s[:-5]
    if not _SAFE.match(s) or "/" in s or "\\" in s or ".." in s:
        raise PathError("%r is not a show key (letters, digits, _ . - only)"
                        % (name,))
    return s


def is_draft(key_or_path) -> bool:
    """Is this the `_`-prefixed name `tc.load_registry()` deliberately
    skips? That skip is the entire publish safety story (§2.2.1)."""
    return Path(str(key_or_path)).name.startswith("_")


def draft_key(key: str) -> str:
    key = safe_key(key)
    return key if key.startswith("_") else "_" + key


def published_key(key: str) -> str:
    key = str(key)
    return key[1:] if key.startswith("_") else key


def show_path(key: str) -> Path:
    return SHOWS / (safe_key(key) + SHOW_SUFFIX)


def expanded_path(key: str) -> Path:
    return SHOWS / (safe_key(key) + EXPANDED_SUFFIX)


def anchors_path(key: str) -> Path:
    return SHOWS / (safe_key(key) + ANCHORS_SUFFIX)


def sidecar_path(key: str) -> Path:
    """The sidecar follows the PUBLISHED name: a draft and its published
    twin are one document at two filenames, and the arrangement should not
    vanish when PUBLISH renames the file."""
    return SHOWS / (published_key(safe_key(key)) + SIDECAR_SUFFIX)


def annex_path(key: str) -> Path:
    return SHOWS / (published_key(safe_key(key)) + ANNEX_SUFFIX)


def journal_path(key: str) -> Path:
    return DESK_LOGS / (published_key(safe_key(key)) + ".journal.jsonl")


def presets_path() -> Path:
    return SHOWS / "_presets.lightdesk.json"


def gestures_path() -> Path:
    return SHOWS / "_gestures.json"


def bench_path() -> Path:
    return ROOT / "dmx" / "laser_bench.json"


def preview_recipes_path() -> Path:
    return ROOT / "dmx" / "laser_preview.json"


def wav_path(name) -> Path:
    """A WAV inside music/, by its BASENAME only. `source_file` in a show
    file is repo-relative ("music/INZO - Overthinker.wav"), so accept that
    spelling too — but never anything that escapes music/."""
    s = str(name or "").strip().replace("\\", "/")
    if s.lower().startswith("music/"):
        s = s[6:]
    if not s or "/" in s or ".." in s:
        raise PathError("%r is not a file in music/" % (name,))
    return MUSIC / s


def rel(p) -> str:
    """A path as the repo prints it — forward slashes, repo-relative."""
    try:
        return str(Path(p).resolve().relative_to(ROOT)).replace(os.sep, "/")
    except (ValueError, OSError):
        return str(p).replace(os.sep, "/")


def ensure_dirs() -> None:
    for d in (DESK_LOGS, PEAK_CACHE):
        try:
            d.mkdir(parents=True, exist_ok=True)
        except OSError:                                  # pragma: no cover
            pass
