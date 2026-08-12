"""
songbrain.paths — the small shared layer every offline stage sits on.

Three jobs:
  * config access with getattr defaults, so songbrain never hard-requires a
    config key that an older config.py has not got yet;
  * the source_file <-> session mapping, which is the key EVERY stage is
    incremental on (SONGBRAIN.md section 2: "idempotent, incremental by
    source_file");
  * content-hash song keys, so a rebuilt fingerprint index keeps stable ids
    even when the library grows (R2: it grew 263 -> 284 mid-session).

Only stdlib + numpy here. Importing this must never pull in torch, librosa or
sklearn — the live path and the collector both reach into it.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Iterator, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config as cfg  # noqa: E402  (after the sys.path fix-up)


# ── config with defaults ──────────────────────────────────────────────
def cv(name: str, default):
    """Config value with a default — songbrain must run on a config.py that
    predates the S2 block."""
    return getattr(cfg, name, default)


# Label-frame rate: the grid the analyzer, the teacher and the trainer all
# share. Frame f covers samples [f*HOP, f*HOP+HOP), so its CENTRE-ish time -
# and the convention every cached grid in training_data/ was written with -
# is (f + 1) * HOP / SR.
SAMPLE_RATE = int(cv("SAMPLE_RATE", 44100))
HOP_SIZE = int(cv("HOP_SIZE", 512))
FR_LABEL = SAMPLE_RATE / HOP_SIZE                       # 86.1328125 Hz

def cpath(name: str, default) -> Path:
    """A config path, anchored to the REPO ROOT when it is relative.

    config.py writes these as short relative strings ("songbrain/db.npz"), and
    the offline jobs are launched from wherever the orchestrator happens to
    be — resolving against the CWD would put the index somewhere new every run.
    """
    p = Path(str(cv(name, default)))
    return p if p.is_absolute() else (ROOT / p)


TRAINING_DATA_DIR = cpath("TRAINING_DATA_DIR", "training_data")
MUSIC_DIR = cpath("MUSIC_DIR", "music")
SONGBRAIN_DIR = cpath("SONGBRAIN_DIR", "songbrain")
LOG_DIR = cpath("SONGBRAIN_LOG_DIR", "logs")

FP_DB_PATH = cpath("SONGBRAIN_FP_DB", "songbrain/db.npz")
VIBE_CENTROIDS_PATH = cpath("SONGBRAIN_VIBE_CENTROIDS",
                            "songbrain/vibe_centroids.json")
VIBE_OVERRIDES_PATH = cpath("SONGBRAIN_VIBE_OVERRIDES",
                            "songbrain/vibe_overrides.json")
MADMOM_VENV = cpath("SONGBRAIN_MADMOM_VENV", ".venv-mm")

SONGBRAIN_JSON = "songbrain.json"
CURVES_NPZ = "songbrain_curves.npz"
SHOWPLAN_JSON = "showplan.json"

SCHEMA_VERSION = 1


def frames_to_time(frames) -> "list[float] | float":
    """Label frame index -> seconds, the one true conversion."""
    import numpy as np
    a = np.asarray(frames, dtype=float)
    t = (a + 1.0) * HOP_SIZE / SAMPLE_RATE
    return t


def time_to_frames(t):
    import numpy as np
    a = np.asarray(t, dtype=float)
    return np.rint(a * SAMPLE_RATE / HOP_SIZE - 1.0).astype(int)


# ── paths ─────────────────────────────────────────────────────────────
def norm(p) -> str:
    """Canonical form of a path for dict keys (Windows: case-insensitive)."""
    if not p:
        return ""
    return os.path.normcase(os.path.abspath(str(p)))


def madmom_python() -> Path:
    win = MADMOM_VENV / "Scripts" / "python.exe"
    return win if win.exists() else MADMOM_VENV / "bin" / "python"


# ── content-hash song keys ────────────────────────────────────────────
_HASH_CHUNK = 1 << 20        # 1 MiB from each end


def content_key(path) -> str:
    """Stable 16-hex-char id for a song FILE.

    Hashes size + the first and last 1 MiB rather than the whole 40 MB WAV:
    full hashing the 11.5 GB library costs a minute per pass for no added
    safety (two distinct songs sharing size AND both PCM ends is not a
    collision risk worth paying for), and this stays cheap enough to re-key on
    every ingest run. Keyed on CONTENT, not on array position, so index
    rebuilds after the library grows keep ids stable (R2).
    """
    p = Path(path)
    size = p.stat().st_size
    h = hashlib.sha1()
    h.update(str(size).encode())
    with open(p, "rb") as f:
        h.update(f.read(_HASH_CHUNK))
        if size > 2 * _HASH_CHUNK:
            f.seek(-_HASH_CHUNK, os.SEEK_END)
            h.update(f.read(_HASH_CHUNK))
    return h.hexdigest()[:16]


# ── atomic json ───────────────────────────────────────────────────────
def read_json(path) -> Optional[dict]:
    p = Path(path)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def write_json(path, obj) -> None:
    """Write via a temp file + replace: a killed batch job must never leave a
    half-written songbrain.json that the next run happily parses as truncated."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


# ── the session view ──────────────────────────────────────────────────
class Session:
    """One auto session: its dir, its meta, and the source WAV it came from."""

    __slots__ = ("sid", "dir", "meta")

    def __init__(self, sid: str, sdir: Path, meta: dict):
        self.sid, self.dir, self.meta = sid, sdir, meta

    @property
    def source_file(self) -> str:
        return self.meta.get("source_file") or ""

    @property
    def name(self) -> str:
        return self.meta.get("name") or self.sid

    @property
    def audio(self) -> Path:
        """The audio to analyze: the original music/ WAV when it still exists
        (48 kHz stereo, the real master), else the session's mono copy."""
        src = self.source_file
        if src and Path(src).exists():
            return Path(src)
        return self.dir / "audio.wav"

    @property
    def duration_s(self) -> float:
        return float(self.meta.get("duration_s") or 0.0)

    def path(self, *parts) -> Path:
        return self.dir.joinpath(*parts)

    def songbrain(self) -> Optional[dict]:
        return read_json(self.path(SONGBRAIN_JSON))

    def showplan(self) -> Optional[dict]:
        return read_json(self.path(SHOWPLAN_JSON))

    def save_meta(self) -> None:
        write_json(self.path("session.json"), self.meta)


def iter_sessions(root=None, source: str = "auto") -> Iterator[Session]:
    """All sessions under training_data/, newest last. `source=None` = all."""
    root = Path(root or TRAINING_DATA_DIR)
    for d in sorted(root.glob("session_*")):
        if not d.is_dir():
            continue
        meta = read_json(d / "session.json")
        if meta is None:
            continue
        if source is not None and meta.get("source") != source:
            continue
        yield Session(meta.get("id", d.name), d, meta)


def sessions_by_source(root=None, source: str = "auto") -> dict:
    """normalized source_file -> Session. The incremental key of every stage.

    When two sessions claim the same source file (a re-label that created a
    second session) the LAST one wins, matching list order = creation order.
    """
    out = {}
    for s in iter_sessions(root, source):
        if s.source_file:
            out[norm(s.source_file)] = s
    return out


def find_session(source_file, root=None, source: str = "auto") -> Optional[Session]:
    return sessions_by_source(root, source).get(norm(source_file))


# ── logging ───────────────────────────────────────────────────────────
def log_line(job: str, text: str) -> None:
    """Append one line to logs/<job>.log. Per-file failures are logged, never
    fatal — one corrupt WAV must not take a library pass down (R2/R3: the
    HAARPER file)."""
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_DIR / f"{job}.log", "a", encoding="utf-8") as f:
            f.write(text.rstrip("\n") + "\n")
    except OSError:
        pass
