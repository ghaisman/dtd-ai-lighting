"""
lightdesk/engine/showio.py — the byte-stable document layer
(LIGHTDESK.md §3.1, R10, R11, R5).

THE SHOW FILE IS THE EDITOR'S DOCUMENT. There is no compiler and no project
format (§0.1). Open is `json.loads`, save is
`json.dump(obj, fh, indent=1, ensure_ascii=False)`, and measured on this
tree that round trip is byte-identical on all six shipped shows. Python
dicts preserve key order and `repr(float)` is shortest-round-trip, so the
fidelity a compile model was invented to buy is already free — `_README`
blocks, `_note` keys and every other underscore-prefixed comment key are
ordinary dict entries and survive untouched.

Two rules this module exists to keep:

  R10  every save asserts that re-reading and re-serialising the file is
       byte-identical to what it just wrote. A failure ABORTS the save; it
       never leaves a half-written show. (The write is atomic: temp file in
       the same directory, then `os.replace`.)
  R11  LIGHTDESK never normalises whitespace and never rewrites line
       endings. A file's own newline is measured on open and used on save,
       so a one-line edit is a one-line diff on every platform.

  R5   `allow_unverified: true` is refused on save. The flag is an ERROR on
       a gate run and a button for it would be pressed.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from lightdesk import paths
from lightdesk.errors import Conflict, EngineRefused, NotFound, Refused

INDENT = 1
ENSURE_ASCII = False


# ══════════════════════════════════════════════════════════════════════
# Bytes in, bytes out
# ══════════════════════════════════════════════════════════════════════
def sha_of(data: bytes) -> str:
    return hashlib.sha256(bytes(data)).hexdigest()


def detect_newline(data: bytes) -> str:
    """The file's OWN line ending. `config.py` is CRLF, the docs are LF, and
    a one-line edit that produced a whole-file diff has already cost this
    repo a commit (R11) — so the file decides, never the platform."""
    if b"\r\n" in data:
        return "\r\n"
    if b"\n" in data:
        return "\n"
    return os.linesep


def dumps(obj, newline: str = "\n") -> bytes:
    """THE canonical serialisation, and the only one. `indent=1,
    ensure_ascii=False` is not a preference — it is what
    `_build_<song>.py` writes, and matching it is the contract (§3.1)."""
    text = json.dumps(obj, indent=INDENT, ensure_ascii=ENSURE_ASCII)
    if newline != "\n":
        text = text.replace("\n", newline)
    return text.encode("utf-8")


def loads(data: bytes, where: str = "<bytes>") -> dict:
    try:
        obj = json.loads(bytes(data).decode("utf-8"))
    except UnicodeDecodeError as e:
        raise EngineRefused("%s: not UTF-8 (%s)" % (where, e)) from None
    except json.JSONDecodeError as e:
        raise EngineRefused("%s: not valid JSON (%s)" % (where, e)) from None
    if not isinstance(obj, dict):
        raise EngineRefused("%s: the top level must be an object" % where)
    return obj


class RawShow:
    """One show file as bytes + parsed object + the identity of both."""

    __slots__ = ("path", "raw", "data", "sha", "newline")

    def __init__(self, path: Path, raw: dict, data: bytes, sha: str,
                 newline: str) -> None:
        self.path = Path(path)
        self.raw = raw
        self.data = data
        self.sha = sha
        self.newline = newline

    @property
    def key(self) -> str:
        return self.path.name[: -len(paths.SHOW_SUFFIX)] \
            if self.path.name.endswith(paths.SHOW_SUFFIX) else self.path.stem

    @property
    def is_draft(self) -> bool:
        return paths.is_draft(self.path)

    def as_json(self) -> dict:
        return {"path": paths.rel(self.path), "key": self.key,
                "sha": self.sha, "bytes": len(self.data),
                "newline": "crlf" if self.newline == "\r\n" else "lf",
                "draft": self.is_draft,
                "cues": len(self.raw.get("cues") or []),
                "sections": len(self.raw.get("sections") or []),
                "song": str(self.raw.get("song", "")),
                "authority": str(self.raw.get("authority", "shared")),
                "source_file": str(self.raw.get("source_file", ""))}


def load_raw(path) -> RawShow:
    p = Path(path)
    try:
        data = p.read_bytes()
    except FileNotFoundError:
        raise NotFound("%s: no such show file" % paths.rel(p)) from None
    except OSError as e:
        raise NotFound("%s: unreadable (%s)" % (paths.rel(p), e)) from None
    obj = loads(data, paths.rel(p))
    return RawShow(p, obj, data, sha_of(data), detect_newline(data))


def load_key(key: str) -> RawShow:
    return load_raw(paths.show_path(key))


# ══════════════════════════════════════════════════════════════════════
# Save — atomic, asserted, and refusing the one flag that must not ship
# ══════════════════════════════════════════════════════════════════════
def check_savable(obj: dict) -> None:
    """R5. The flag is not exposed, not settable, and a document carrying
    it true is refused before a byte is written."""
    if obj.get("allow_unverified") is True:
        raise Refused(
            "allow_unverified: true is refused on save (R5). It is an ERROR "
            "on a gate run — the show would ship with unverified bench "
            "bytes on the wire. Remove the flag, or unlock the byte at the "
            "bench and let dmx/laser_bench.json say so.",
            kind="allow_unverified")


def save_raw(path, obj: dict, *, newline: str = None,
             expect_sha: str = None) -> RawShow:
    """Write the document. Atomic, asserted (R10), newline-preserving (R11).

    `expect_sha`, when given, is the sha of the bytes the editor believes
    are on disk. A mismatch is a CONFLICT and is never resolved silently:
    somebody hand-edited the file or a builder ran, and both are legitimate
    (§3.3) — the human decides.
    """
    p = Path(path)
    check_savable(obj)
    if newline is None:
        newline = detect_newline(p.read_bytes()) if p.exists() else os.linesep
    if expect_sha is not None and p.exists():
        cur = sha_of(p.read_bytes())
        if cur != expect_sha:
            raise Conflict(
                "%s changed on disk since it was opened (sha %s, expected "
                "%s). LIGHTDESK never merges silently — reload, or save as "
                "a new draft." % (paths.rel(p), cur[:12], expect_sha[:12]),
                extra={"disk_sha": cur, "expected_sha": expect_sha})

    data = dumps(obj, newline)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=".ld_", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        # R10: prove the file we are about to publish re-reads and
        # re-serialises to exactly what we meant to write, BEFORE it
        # becomes the show file.
        back = Path(tmp).read_bytes()
        if back != data:
            raise Refused("%s: the write did not land byte-for-byte "
                          "(%d bytes out, %d back) — save aborted, the show "
                          "file is untouched"
                          % (paths.rel(p), len(data), len(back)))
        again = dumps(loads(back, paths.rel(p)), newline)
        if again != data:
            raise Refused(
                "%s: round-trip assertion failed (R10) — re-reading and "
                "re-serialising the bytes just written differs in %d byte(s). "
                "Save aborted; the show file is untouched."
                % (paths.rel(p), sum(1 for a, b in zip(again, data)
                                     if a != b) + abs(len(again) - len(data))))
        os.replace(tmp, str(p))
        tmp = ""
    finally:
        if tmp and os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:                                # pragma: no cover
                pass
    return RawShow(p, obj, data, sha_of(data), newline)


# ══════════════════════════════════════════════════════════════════════
# The diff — a review before every write (§1.2 #4)
# ══════════════════════════════════════════════════════════════════════
def unified(old: bytes, new: bytes, *, from_name: str = "on disk",
            to_name: str = "editor", context: int = 3) -> str:
    a = bytes(old).decode("utf-8", "replace").splitlines()
    b = bytes(new).decode("utf-8", "replace").splitlines()
    return "\n".join(difflib.unified_diff(a, b, fromfile=from_name,
                                          tofile=to_name, lineterm="",
                                          n=int(context)))


def diff_stat(text: str) -> dict:
    add = sum(1 for ln in text.splitlines()
              if ln.startswith("+") and not ln.startswith("+++"))
    rem = sum(1 for ln in text.splitlines()
              if ln.startswith("-") and not ln.startswith("---"))
    return {"added": add, "removed": rem, "hunks":
            sum(1 for ln in text.splitlines() if ln.startswith("@@")),
            "empty": not text.strip()}


def diff_against_disk(path, obj: dict, *, newline: str = None,
                      context: int = 3) -> dict:
    p = Path(path)
    old = p.read_bytes() if p.exists() else b""
    nl = newline or (detect_newline(old) if old else os.linesep)
    new = dumps(obj, nl)
    text = unified(old, new, from_name=paths.rel(p) + " (on disk)",
                   to_name=paths.rel(p) + " (editor)", context=context)
    out = diff_stat(text)
    out.update({"diff": text, "old_bytes": len(old), "new_bytes": len(new),
                "old_sha": sha_of(old) if old else "",
                "new_sha": sha_of(new)})
    return out


# ══════════════════════════════════════════════════════════════════════
# The temp copy the validator loads (§3.2)
# ══════════════════════════════════════════════════════════════════════
def write_scratch(obj: dict, key: str, newline: str = "\n") -> Path:
    """`tc.load_show()` takes a PATH, not a dict, and adding `load_obj()` is
    an engine change with its own tests (§3.2). So the desk writes the
    in-memory document to a scratch path and loads THAT.

    The scratch file lives BESIDE the show file, because `load_show` finds
    the annex, the gesture registry and the anchors sidecar by looking at
    its own directory — a temp file in %TEMP% would silently validate a
    show with no lanes and no gestures. It keeps the `_` prefix and a
    `.ld_scratch` infix so `load_registry()` skips it and no human mistakes
    it for a draft.
    """
    key = paths.safe_key(key)
    p = paths.SHOWS / ("_ld_scratch_%s%s"
                       % (paths.published_key(key), paths.SHOW_SUFFIX))
    p.write_bytes(dumps(obj, newline))
    # The `.anchors.npz` sidecar belongs to the DOCUMENT, not to the
    # filename: `_cache_key()` keys it on the source WAV's stat and the
    # anchor times, never on the show path. Copying it beside the scratch
    # file is therefore not a trick — it is the same sidecar answering for
    # the same anchors — and without it every scratch load would report
    # "no expectations" and the ANCHORS chip (§4.5.5) would cry stale on a
    # show that is fine.
    src = paths.SHOWS / (key + paths.ANCHORS_SUFFIX)
    if src.exists():
        try:
            shutil.copyfile(str(src), str(scratch_anchors(p)))
        except OSError:                                    # pragma: no cover
            pass
    return p


def scratch_anchors(scratch) -> Path:
    return Path(str(scratch).replace(paths.SHOW_SUFFIX,
                                     paths.ANCHORS_SUFFIX))


def clear_scratch(p) -> None:
    for ext in (paths.SHOW_SUFFIX, paths.EXPANDED_SUFFIX,
                paths.ANCHORS_SUFFIX):
        q = Path(str(p).replace(paths.SHOW_SUFFIX, ext))
        try:
            if q.exists():
                q.unlink()
        except OSError:                                    # pragma: no cover
            pass


# ══════════════════════════════════════════════════════════════════════
# Draft ↔ publish naming (§2.2.1 R1)
# ══════════════════════════════════════════════════════════════════════
def draft_path_for(key: str) -> Path:
    return paths.show_path(paths.draft_key(key))


def published_path_for(key: str) -> Path:
    return paths.show_path(paths.published_key(paths.safe_key(key)))


def list_shows() -> list:
    """Every show file in docs/shows, drafts included, with the sidecar
    artifacts that decide whether it can arm."""
    out = []
    for p in sorted(paths.SHOWS.glob("*" + paths.SHOW_SUFFIX)):
        key = p.name[: -len(paths.SHOW_SUFFIX)]
        pub = paths.published_key(key)
        try:
            st = p.stat()
        except OSError:                                    # pragma: no cover
            continue
        row = {"key": key, "path": paths.rel(p), "bytes": st.st_size,
               "mtime": st.st_mtime, "draft": paths.is_draft(key),
               "annex": (paths.SHOWS / (pub + paths.ANNEX_SUFFIX)).exists(),
               "anchors": (paths.SHOWS
                           / (key + paths.ANCHORS_SUFFIX)).exists(),
               "expanded": (paths.SHOWS
                            / (key + paths.EXPANDED_SUFFIX)).exists(),
               "sidecar": (paths.SHOWS
                           / (pub + paths.SIDECAR_SUFFIX)).exists()}
        try:
            head = json.loads(p.read_text(encoding="utf-8"))
            row["song"] = str(head.get("song", ""))
            row["source_file"] = str(head.get("source_file", ""))
            row["authority"] = str(head.get("authority", "shared"))
            row["duration_s"] = float(head.get("duration_s", 0.0) or 0.0)
            row["cues"] = len(head.get("cues") or [])
        except (OSError, ValueError):
            row["song"] = ""
            row["broken"] = True
        out.append(row)
    return out
