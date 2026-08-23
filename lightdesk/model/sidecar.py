"""
lightdesk/model/sidecar.py — `docs/shows/<song>.lightdesk.json`
(LIGHTDESK.md §3.2.1, §3.3, R12, R13).

Everything the editor needs and the show file has no field for: track order,
folds, lane visibility, zoom, snap, groups, notes, favourites. It is
**advisory in full** — deleting it loses arrangement, never authorship, and
a show opened with no sidecar is completely editable.

Two rules with teeth:

> **R12.** Written only on SAVE, never on a keystroke, and only when it
> differs. It is git-tracked and hand-editable, so churning it on every
> drag would make the show's own diff unreadable.

> **R13.** `preview_offset_ms`, fold, zoom and selection are VIEW state and
> never file state. **Mute and solo are not even in the sidecar** — a muted
> track that silently ships is a bug class this repo has already paid for,
> so they die with the session.

### Cue identity, which is the interesting part (§3.3)

A show cue has no id in the file, and `Cue.i` shifts when a cue is inserted
above it. So the sidecar names a cue two ways at once:

    uid -> {"i": <raw index at the last save>, "k": <content key>}
    k = sha1(json.dumps({at, track, action, label}, sort_keys=True))[:12]

On open: if `show_sha` matches the file's bytes, resolve by `i` (exact).
Otherwise resolve by `k`. Anything that resolves to neither — or to MORE
than one cue — is **dropped and reported**. Never guessed. A show file
edited by hand or by a builder between sessions is a normal, supported
thing; a sidecar that silently reattached a note to the wrong cue would not
be.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from lightdesk import paths

SCHEMA = "lightdesk/1"

# §3.2.1's `view` block. Anything not listed is dropped on load with a note,
# so a hand-edited sidecar cannot smuggle state past R13.
VIEW_KEYS = ("track_order", "track_color", "folds", "lane_visible",
             "lane_height", "zoom", "snap", "snap_strength", "layer_focus",
             "stems_shown", "wire_rows", "preview_offset_ms",
             "detail_lanes", "overview_stem")

# R13, enforced: these die with the session and are refused on write.
SESSION_ONLY = ("mute", "solo", "selection", "playhead", "muted", "soloed")


def content_key(cue: dict) -> str:
    """The identity a cue carries in its own content. Deliberately NOT the
    params: a note about "the dragged slam" should survive an edit to the
    slam's size, and should not survive the slam being retimed to a
    different beat."""
    body = {"at": cue.get("at"), "track": cue.get("track"),
            "action": cue.get("action"), "label": cue.get("label", "")}
    return hashlib.sha1(
        json.dumps(body, sort_keys=True, ensure_ascii=False)
        .encode("utf-8")).hexdigest()[:12]


class Sidecar:
    """The parsed sidecar plus the drift report from the last resolve."""

    def __init__(self, key: str, data: dict = None) -> None:
        self.key = paths.published_key(key)
        d = dict(data or {})
        self.schema = str(d.get("schema", SCHEMA))
        self.show_file = str(d.get("show_file", "")) or (
            paths.published_key(key) + paths.SHOW_SUFFIX)
        self.show_sha = str(d.get("show_sha", ""))
        self.generated = str(d.get("generated", ""))
        self.view = {k: v for k, v in (d.get("view") or {}).items()
                     if k in VIEW_KEYS}
        self.uids = {str(k): dict(v) for k, v in (d.get("uids") or {}).items()
                     if isinstance(v, dict)}
        self.groups = [dict(g) for g in (d.get("groups") or [])
                       if isinstance(g, dict)]
        self.notes = {str(k): str(v) for k, v in (d.get("notes")
                                                  or {}).items()}
        self.presets = {str(k): str(v) for k, v in (d.get("presets")
                                                    or {}).items()}
        self.favourites = dict(d.get("favourites") or {})
        self.recent = dict(d.get("recent") or {})
        self.recipes = list(d.get("recipes") or [])
        self.drift: list = []
        self.dropped: list = []
        self._loaded_from = dict(d)

    # ── identity ────────────────────────────────────────────────────
    def next_uid(self) -> str:
        n = 0
        for u in self.uids:
            try:
                n = max(n, int(str(u).lstrip("u")))
            except ValueError:
                pass
        return "u%04d" % (n + 1)

    def uid_for(self, i: int, cue: dict) -> str:
        """The uid naming raw cue `i`, minting one if the sidecar needs to
        name a cue it has not named before."""
        for u, row in self.uids.items():
            if int(row.get("i", -1)) == int(i):
                return u
        u = self.next_uid()
        self.uids[u] = {"i": int(i), "k": content_key(cue)}
        return u

    def resolve(self, raw: dict, sha: str) -> dict:
        """Point every uid at a raw cue index for THIS document.

        Returns the drift report. Nothing here mutates the show.
        """
        cues = raw.get("cues") or []
        keys: dict = {}
        for i, c in enumerate(cues):
            if isinstance(c, dict):
                keys.setdefault(content_key(c), []).append(i)
        exact = bool(sha) and sha == self.show_sha
        resolved: dict = {}
        dropped: list = []
        for uid, row in self.uids.items():
            i = row.get("i")
            k = str(row.get("k", ""))
            if exact and isinstance(i, int) and 0 <= i < len(cues):
                resolved[uid] = i
                continue
            hits = keys.get(k, [])
            if len(hits) == 1:
                resolved[uid] = hits[0]
            elif len(hits) > 1:
                dropped.append({"uid": uid, "why": "ambiguous",
                                "detail": "content key %s matches %d cues "
                                          "(%s) — never guessed"
                                          % (k, len(hits),
                                             ", ".join(str(x) for x in
                                                       hits[:6]))})
            else:
                dropped.append({"uid": uid, "why": "missing",
                                "detail": "content key %s matches no cue in "
                                          "this document" % k})
        for row in dropped:
            self.uids.pop(row["uid"], None)
            self.notes.pop(row["uid"], None)
            self.presets.pop(row["uid"], None)
        if dropped:
            for g in self.groups:
                g["uids"] = [u for u in (g.get("uids") or [])
                             if u in resolved]
        self.dropped = dropped
        self.drift = dropped
        self.resolved = resolved
        return {"exact": exact, "resolved": len(resolved),
                "dropped": dropped,
                "banner": ("" if not dropped else
                           "sidecar drift: %d entr%s dropped"
                           % (len(dropped),
                              "y" if len(dropped) == 1 else "ies"))}

    # ── persistence ─────────────────────────────────────────────────
    def as_json(self, *, show_sha: str = "", cues=()) -> dict:
        """The object written to disk. `i` is refreshed from the CURRENT
        document so the next open can resolve exactly."""
        uids = {}
        cues = list(cues or ())
        for u, row in self.uids.items():
            i = getattr(self, "resolved", {}).get(u, row.get("i"))
            k = row.get("k", "")
            if isinstance(i, int) and 0 <= i < len(cues):
                k = content_key(cues[i])
            uids[u] = {"i": i, "k": k}
        view = {k: v for k, v in self.view.items()
                if k in VIEW_KEYS and k not in SESSION_ONLY}
        return {"schema": SCHEMA,
                "show_file": self.show_file,
                "show_sha": show_sha or self.show_sha,
                "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "view": view,
                "uids": uids,
                "groups": self.groups,
                "notes": self.notes,
                "presets": self.presets,
                "favourites": self.favourites,
                "recent": self.recent,
                "recipes": self.recipes}

    def differs_from_disk(self, path: Path, payload: dict) -> bool:
        """R12: written only when it DIFFERS. `generated` is a timestamp and
        would make every save a diff, so it is excluded from the comparison
        — and only from the comparison."""
        if not path.exists():
            return True
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return True
        a = {k: v for k, v in old.items() if k != "generated"}
        b = {k: v for k, v in payload.items() if k != "generated"}
        return a != b


def load(key: str) -> Sidecar:
    p = paths.sidecar_path(key)
    if not p.exists():
        return Sidecar(key)
    try:
        return Sidecar(key, json.loads(p.read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        sc = Sidecar(key)
        sc.drift = [{"uid": "", "why": "unreadable",
                     "detail": "%s: %s — opened with no sidecar, which loses "
                               "arrangement and never authorship"
                               % (paths.rel(p), e)}]
        return sc


def save(key: str, sc: Sidecar, *, show_sha: str, cues=()) -> dict:
    """R12. Returns {"written": bool, "path": …}."""
    p = paths.sidecar_path(key)
    payload = sc.as_json(show_sha=show_sha, cues=cues)
    if not sc.differs_from_disk(p, payload):
        return {"written": False, "path": paths.rel(p),
                "why": "identical to disk (R12: written only when it "
                       "differs)"}
    p.parent.mkdir(parents=True, exist_ok=True)
    # The sidecar is git-tracked and hand-editable, so it gets the same
    # spelling the show file gets: indent 1, no ASCII escaping, and the
    # file's own newline.
    text = json.dumps(payload, indent=1, ensure_ascii=False)
    nl = "\r\n"
    if p.exists():
        data = p.read_bytes()
        nl = "\r\n" if b"\r\n" in data else "\n"
    p.write_bytes(text.replace("\n", nl).encode("utf-8"))
    return {"written": True, "path": paths.rel(p), "bytes": len(text)}
