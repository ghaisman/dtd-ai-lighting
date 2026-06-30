"""
beatnet.library — the on-disk training-data library.

Layout:
    training_data/
        session_20260610_153012_my-track/
            audio.wav        16-bit PCM mono @ SAMPLE_RATE (re-labelable source)
            session.json     metadata + raw tapped events + snapped frame labels

Each session is self-contained: the WAV is the ground-truth audio and the JSON
holds both the *raw* tapped event times (so labels can be re-snapped later with
a different window) and the *snapped* per-class frame indices the trainer reads.

Only stdlib + numpy here — no torch, no scipy — so the collector stays light.
"""
from __future__ import annotations

import json
import re
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slugify(name: str) -> str:
    slug = _SLUG_RE.sub("-", (name or "").strip().lower()).strip("-")
    return slug[:48] or "session"


@dataclass
class SessionInfo:
    """Lightweight view of a session for listings (no audio loaded)."""
    id: str
    name: str
    created_at: str
    duration_s: float
    counts: dict


class Library:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    # ── Writing ───────────────────────────────────────────────────────
    def save_session(self, *, name: str, audio: np.ndarray, sr: int, hop: int,
                     raw_events: list[dict], labels: dict[str, list[int]],
                     feature_params: dict,
                     extra_meta: Optional[dict] = None) -> SessionInfo:
        """
        Persist one labeling session.

        audio        float32 mono in [-1, 1]; written as 16-bit PCM.
        raw_events   [{"t": seconds_from_start, "label": "kick"|...}, ...]
        labels       {"kick": [frame...], "hat": [...], "drop": [...],
                      "strobe": [...]} — frame indices into the melgram.
        """
        audio = np.ascontiguousarray(audio, dtype=np.float32)
        n_frames = int(audio.shape[0] // hop)
        duration_s = float(audio.shape[0] / sr) if sr else 0.0
        created = time.strftime("%Y%m%d_%H%M%S")
        sid = f"session_{created}_{_slugify(name)}"
        sess_dir = self.root / sid
        sess_dir.mkdir(parents=True, exist_ok=True)

        self._write_wav(sess_dir / "audio.wav", audio, sr)

        counts = {k: len(v) for k, v in labels.items()}
        meta = {
            "id": sid,
            "name": name or sid,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "sr": int(sr),
            "hop": int(hop),
            "n_frames": n_frames,
            "duration_s": round(duration_s, 3),
            "feature": feature_params,
            "counts": counts,
            # Classes the user actually labeled in this session. The trainer
            # masks its loss to these — otherwise a kicks-only pass would
            # teach the net that every (unlabeled) hat is a true negative.
            "labeled_classes": [k for k, v in labels.items() if v],
            "raw_events": raw_events,
            "labels": {k: list(map(int, v)) for k, v in labels.items()},
        }
        if extra_meta:
            # Pipeline-specific fields (e.g. source="auto", teacher beat grid).
            # Core keys above always win.
            meta = {**extra_meta, **meta}
        (sess_dir / "session.json").write_text(json.dumps(meta, indent=2))
        return SessionInfo(sid, meta["name"], meta["created_at"], duration_s, counts)

    def update_labels(self, sid: str, labels: dict[str, list[int]],
                      raw_events: list[dict],
                      extras: Optional[dict] = None) -> Optional[SessionInfo]:
        """
        Rewrite an existing session's labels + raw events in place (audio.wav is
        untouched). Used by multi-pass overdubbing and by autolabel --relabel.
        `extras` (e.g. label_strengths, teacher info) is merged into the meta.
        Returns the refreshed SessionInfo, or None if the session is missing.
        """
        meta = self._read_meta(self.root / sid)
        if meta is None:
            return None
        meta["labels"] = {k: list(map(int, v)) for k, v in labels.items()}
        meta["counts"] = {k: len(v) for k, v in labels.items()}
        meta["labeled_classes"] = [k for k, v in labels.items() if v]
        meta["raw_events"] = raw_events
        if extras:
            meta.update(extras)
        (self.root / sid / "session.json").write_text(json.dumps(meta, indent=2))
        return SessionInfo(
            id=meta.get("id", sid), name=meta.get("name", sid),
            created_at=meta.get("created_at", ""),
            duration_s=float(meta.get("duration_s", 0.0)),
            counts=meta["counts"],
        )

    @staticmethod
    def _write_wav(path: Path, audio: np.ndarray, sr: int) -> None:
        pcm = np.clip(audio, -1.0, 1.0)
        pcm = (pcm * 32767.0).astype("<i2")
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(int(sr))
            w.writeframes(pcm.tobytes())

    # ── Reading ───────────────────────────────────────────────────────
    def _session_dirs(self) -> list[Path]:
        return sorted(p for p in self.root.glob("session_*") if p.is_dir())

    def list_sessions(self) -> list[SessionInfo]:
        out: list[SessionInfo] = []
        for d in self._session_dirs():
            meta = self._read_meta(d)
            if meta is None:
                continue
            out.append(SessionInfo(
                id=meta.get("id", d.name),
                name=meta.get("name", d.name),
                created_at=meta.get("created_at", ""),
                duration_s=float(meta.get("duration_s", 0.0)),
                counts=meta.get("counts", {}),
            ))
        out.sort(key=lambda s: s.created_at, reverse=True)
        return out

    def totals(self) -> dict:
        """Aggregate counts + duration across the whole library."""
        agg = {"sessions": 0, "duration_s": 0.0,
               "kick": 0, "hat": 0, "drop": 0, "strobe": 0}
        for s in self.list_sessions():
            agg["sessions"] += 1
            agg["duration_s"] += s.duration_s
            for k in ("kick", "hat", "drop", "strobe"):
                agg[k] += int(s.counts.get(k, 0))
        agg["duration_s"] = round(agg["duration_s"], 1)
        return agg

    @staticmethod
    def _read_meta(sess_dir: Path) -> Optional[dict]:
        f = sess_dir / "session.json"
        if not f.exists():
            return None
        try:
            return json.loads(f.read_text())
        except (json.JSONDecodeError, OSError):
            return None

    def load_meta(self, sid: str) -> Optional[dict]:
        return self._read_meta(self.root / sid)

    def load_audio(self, sid: str) -> Optional[np.ndarray]:
        """Return float32 mono audio for a session, or None if missing."""
        path = self.root / sid / "audio.wav"
        if not path.exists():
            return None
        with wave.open(str(path), "rb") as w:
            frames = w.readframes(w.getnframes())
        return (np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0)

    def audio_path(self, sid: str) -> Path:
        return self.root / sid / "audio.wav"

    def delete(self, sid: str) -> bool:
        sess_dir = self.root / sid
        if not sess_dir.is_dir() or sess_dir.parent != self.root:
            return False
        for child in sess_dir.iterdir():
            child.unlink()
        sess_dir.rmdir()
        return True
