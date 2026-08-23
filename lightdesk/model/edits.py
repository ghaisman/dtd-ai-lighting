"""
lightdesk/model/edits.py — THE ONLY MUTATORS (LIGHTDESK.md §3.3, R14, R15).

> **R14.** All mutation goes through `model/edits.py`. Every operation is a
> named, invertible, JSON-serialisable record —
> `{"op":"cue.move","uid":"u0007","from":{…},"to":{…}}` — which is what
> makes undo linear and named, the diff view honest, and the front end
> incapable of hand-crafting a params dict the grammar refuses.

> **R15.** Every operation validates its result against the grammar
> **before** committing. An operation whose result would not load is
> refused in place with THE LOADER'S OWN MESSAGE, and the document is not
> touched.

The implementation of R15 is deliberately blunt and deliberately slow: the
operation is applied to a DEEP COPY, the copy is handed to `tc.load_show()`
through `engine.validate`, and only a copy that loads is swapped in. There
is no cheaper check that is also honest — the grammar is 6739 lines of
loader, and any summary of it in this file would be exactly the second
source of truth the whole design exists to avoid. A commit costs ~160 ms on
the 725-cue show, which is a drag release, not a keystroke.

ADDRESSING. Operations address a cue by its position in `raw["cues"]` —
`{"i": 340}`. That is not `Cue.i` after a load (the loader sorts by time and
drops the other bed regime); it is the RAW array index, which is the only
identity the document itself has. `model/project.py` resolves the sidecar's
uids to raw indices before an op is applied and re-syncs them after.
"""
from __future__ import annotations

import copy
import json

from lightdesk.errors import DeskError, EngineRefused

# The operation set R14 names. A name not in here cannot be applied.
OPS = ("cue.add", "cue.remove", "cue.move", "cue.set_param",
       "cue.set_label", "cue.set_section", "cue.set_dur",
       "lane.set_steps", "lane.set_field", "state.set_dim",
       "gesture.set_param", "section.edit", "section.add", "section.remove",
       "header.set", "selection.shift")

# Header keys an operation may touch. Everything else in the header is
# either derived (`grid` comes verbatim from the annex — §4.3.7 refuses a
# grid editor) or safety (`allow_unverified` — R5).
HEADER_KEYS = ("song", "notes", "profile", "authority", "bed",
               "strobe_budget_s", "laser_palettes", "lane_map", "duration_s",
               "lanes_file", "song_key", "hard_lock")
HEADER_REFUSED = {
    "grid": "the grid is copied VERBATIM from the annex and `constant` must "
            "be true. CHOREO_PROCESS §1.3 requires >= 2 independent methods "
            "per number; there is no grid editor and no tempo detection "
            "(§4.3.7). If the grid is wrong, the annex is wrong.",
    "allow_unverified": "R5 — the flag is not exposed, not settable, and "
                        "`save_raw` refuses a show object carrying it true.",
    "cues": "cues are edited by the cue.* operations, never as a blob.",
    "sections": "sections are edited by the section.* operations.",
}


class OpRefused(DeskError):
    """An operation the desk itself will not build. Distinct from
    `EngineRefused`, which is the loader talking."""
    status = 422
    kind = "op"


class Op:
    """One applied operation: what it was, what it undoes to, what to call
    it in the history list."""

    __slots__ = ("name", "args", "label", "undo", "seq", "shift")

    def __init__(self, name: str, args: dict, label: str, undo,
                 shift=None) -> None:
        self.name = name
        self.args = args
        self.label = label
        self.undo = undo            # a list of Op records that reverse this
        self.seq = 0
        # (kind, index) when this op MOVED every cue index at or after
        # `index`: ("insert", i) or ("delete", i). The sidecar's uid -> raw
        # index map is adjusted by exactly this, so a note stays on its cue
        # through an insertion without any content-key guessing (§3.3).
        self.shift = shift

    def as_json(self) -> dict:
        return {"op": self.name, "args": self.args, "label": self.label,
                "seq": self.seq, "shift": list(self.shift) if self.shift
                else None,
                "undo": [u if isinstance(u, dict) else u.as_json()
                         for u in (self.undo or ())]}


# ══════════════════════════════════════════════════════════════════════
# Helpers over the raw document
# ══════════════════════════════════════════════════════════════════════
def cues(raw: dict) -> list:
    c = raw.get("cues")
    if not isinstance(c, list):
        raise OpRefused("the document has no `cues` array")
    return c


def cue_at(raw: dict, i) -> dict:
    arr = cues(raw)
    try:
        i = int(i)
    except (TypeError, ValueError):
        raise OpRefused("cue index %r is not an integer" % (i,)) from None
    if not 0 <= i < len(arr):
        raise OpRefused("cue index %d is outside 0..%d"
                        % (i, len(arr) - 1))
    row = arr[i]
    if not isinstance(row, dict):
        raise OpRefused("cues[%d] is not an object" % i)
    return row


def describe_cue(c: dict) -> str:
    at = c.get("at") or {}
    if "t_s" in at:
        where = "%.3f s" % float(at["t_s"])
    else:
        where = "bar %s.%s" % (at.get("bar", "?"), at.get("beat16", 0))
    return "%s.%s at %s" % (c.get("track", "?"), c.get("action", "?"), where)


def _sections(raw: dict) -> list:
    s = raw.get("sections")
    if not isinstance(s, list):
        raise OpRefused("the document has no `sections` array")
    return s


def _jsonable(v, what: str):
    try:
        json.dumps(v)
    except (TypeError, ValueError) as e:
        raise OpRefused("%s is not JSON-serialisable (%s)" % (what, e)) \
            from None
    return v


# ══════════════════════════════════════════════════════════════════════
# The operations
# ══════════════════════════════════════════════════════════════════════
def _op_cue_add(raw: dict, a: dict) -> Op:
    arr = cues(raw)
    cue = _jsonable(a.get("cue"), "cue.add `cue`")
    if not isinstance(cue, dict):
        raise OpRefused("cue.add needs a `cue` object")
    for k in ("at", "track", "action"):
        if k not in cue:
            raise OpRefused("cue.add: a cue needs `%s`" % k)
    i = a.get("i")
    i = len(arr) if i is None else max(0, min(len(arr), int(i)))
    arr.insert(i, copy.deepcopy(cue))
    return Op("cue.add", {"i": i, "cue": cue},
              "add %s" % describe_cue(cue),
              [{"op": "cue.remove", "args": {"i": i}}],
              shift=("insert", i))


def _op_cue_remove(raw: dict, a: dict) -> Op:
    i = int(a["i"])
    old = copy.deepcopy(cue_at(raw, i))
    cues(raw).pop(i)
    return Op("cue.remove", {"i": i}, "remove %s" % describe_cue(old),
              [{"op": "cue.add", "args": {"i": i, "cue": old}}],
              shift=("delete", i))


def _op_cue_move(raw: dict, a: dict) -> Op:
    """Move a cue's instant. §4.3.3: a bar/beat16 snap writes
    `{"bar": n, "beat16": k}`; an onset or free placement writes
    `{"t_s": s}` VERBATIM and marks the cue off-grid. `t_s` is never
    snapped afterwards."""
    i = int(a["i"])
    c = cue_at(raw, i)
    to = _jsonable(a.get("to"), "cue.move `to`")
    if not isinstance(to, dict) or not to:
        raise OpRefused("cue.move needs `to` as {\"bar\": n, \"beat16\": k} "
                        "or {\"t_s\": s}")
    extra = set(to) - {"bar", "beat16", "t_s"}
    if extra:
        raise OpRefused("cue.move `to` may only carry bar/beat16/t_s, got %s"
                        % ", ".join(sorted(extra)))
    if ("t_s" in to) == ("bar" in to):
        raise OpRefused("cue.move `to` is either {\"t_s\": s} (authored to "
                        "the sound) or {\"bar\": n, \"beat16\": k} (on the "
                        "grid) — never both and never neither")
    old = copy.deepcopy(c.get("at"))
    c["at"] = dict(to)
    return Op("cue.move", {"i": i, "to": dict(to), "from": old},
              "move %s -> %s" % (describe_cue({**c, "at": old}),
                                 describe_cue(c)),
              [{"op": "cue.move.raw", "args": {"i": i, "at": old}}])


def _op_cue_move_raw(raw: dict, a: dict) -> Op:
    """The inverse of cue.move: restores an `at` block verbatim (including
    one that named neither form, which a hand-edited file may)."""
    i = int(a["i"])
    c = cue_at(raw, i)
    old = copy.deepcopy(c.get("at"))
    c["at"] = copy.deepcopy(a.get("at"))
    return Op("cue.move.raw", {"i": i, "at": copy.deepcopy(a.get("at"))},
              "restore instant of %s" % describe_cue(c),
              [{"op": "cue.move.raw", "args": {"i": i, "at": old}}])


def _op_cue_set_param(raw: dict, a: dict) -> Op:
    i = int(a["i"])
    c = cue_at(raw, i)
    key = str(a.get("key", ""))
    if not key:
        raise OpRefused("cue.set_param needs `key`")
    params = c.setdefault("params", {})
    if not isinstance(params, dict):
        raise OpRefused("cues[%d].params is not an object" % i)
    had = key in params
    old = copy.deepcopy(params.get(key))
    if "value" in a and a["value"] is not None:
        params[key] = _jsonable(a["value"], "cue.set_param `value`")
    else:
        params.pop(key, None)
    undo = ({"op": "cue.set_param", "args": {"i": i, "key": key,
                                             "value": old}} if had
            else {"op": "cue.unset_param", "args": {"i": i, "key": key}})
    return Op("cue.set_param", {"i": i, "key": key,
                                "value": params.get(key)},
              "%s %s = %s" % (describe_cue(c), key,
                              _short(params.get(key))), [undo])


def _op_cue_unset_param(raw: dict, a: dict) -> Op:
    i = int(a["i"])
    c = cue_at(raw, i)
    key = str(a["key"])
    params = c.setdefault("params", {})
    had = key in params
    old = copy.deepcopy(params.get(key))
    params.pop(key, None)
    undo = ([{"op": "cue.set_param", "args": {"i": i, "key": key,
                                              "value": old}}] if had else [])
    return Op("cue.unset_param", {"i": i, "key": key},
              "%s clear %s" % (describe_cue(c), key), undo)


def _op_cue_set_label(raw: dict, a: dict) -> Op:
    i = int(a["i"])
    c = cue_at(raw, i)
    old = c.get("label", "")
    c["label"] = str(a.get("label", ""))
    return Op("cue.set_label", {"i": i, "label": c["label"]},
              "label %s" % _short(c["label"]),
              [{"op": "cue.set_label", "args": {"i": i, "label": old}}])


def _op_cue_set_section(raw: dict, a: dict) -> Op:
    i = int(a["i"])
    c = cue_at(raw, i)
    old = c.get("section")
    val = a.get("section")
    if val is None:
        c.pop("section", None)
    else:
        c["section"] = str(val)
    return Op("cue.set_section", {"i": i, "section": val},
              "%s section = %s" % (describe_cue(c), val or "(none)"),
              [{"op": "cue.set_section", "args": {"i": i, "section": old}}])


def _op_cue_set_dur(raw: dict, a: dict) -> Op:
    """§4.3.3: resizing applies only where the grammar HAS a duration."""
    i = int(a["i"])
    c = cue_at(raw, i)
    old = c.get("dur")
    val = a.get("dur")
    if val is None:
        c.pop("dur", None)
    else:
        c["dur"] = float(val)
    return Op("cue.set_dur", {"i": i, "dur": val},
              "%s dur = %s" % (describe_cue(c), val),
              [{"op": "cue.set_dur", "args": {"i": i, "dur": old}}])


def _lane_of(raw: dict, i: int, lane: str) -> dict:
    c = cue_at(raw, i)
    if c.get("action") != "pattern":
        raise OpRefused("cues[%d] is %s.%s, not a pattern cue — lanes live "
                        "on `pattern` cues" % (i, c.get("track"),
                                               c.get("action")))
    lanes = (c.setdefault("params", {})).setdefault("lanes", {})
    if not isinstance(lanes, dict):
        raise OpRefused("cues[%d].params.lanes is not an object" % i)
    row = lanes.get(lane)
    if not isinstance(row, dict):
        raise OpRefused("cues[%d] has no lane %r (has: %s)"
                        % (i, lane, ", ".join(sorted(lanes)) or "none"))
    return row


def _op_lane_set_steps(raw: dict, a: dict) -> Op:
    """The grid and the string are ONE value, edited from either side
    (§6.4). The window is `grid x len_bars` and cannot be the wrong length —
    a step string that does not fill its window is a load error, which is
    exactly what R15's verify pass reports."""
    i = int(a["i"])
    lane = str(a["lane"])
    row = _lane_of(raw, i, lane)
    old = copy.deepcopy(row.get("steps"))
    row["steps"] = _jsonable(a.get("steps"), "lane.set_steps `steps`")
    return Op("lane.set_steps", {"i": i, "lane": lane,
                                 "steps": row["steps"]},
              "%s lane %s = %s" % (describe_cue(cue_at(raw, i)), lane,
                                   _short(row["steps"])),
              [{"op": "lane.set_steps", "args": {"i": i, "lane": lane,
                                                 "steps": old}}])


def _op_lane_set_field(raw: dict, a: dict) -> Op:
    i = int(a["i"])
    lane = str(a["lane"])
    key = str(a["key"])
    row = _lane_of(raw, i, lane)
    had = key in row
    old = copy.deepcopy(row.get(key))
    if "value" in a and a["value"] is not None:
        row[key] = _jsonable(a["value"], "lane.set_field `value`")
    else:
        row.pop(key, None)
    undo = ({"op": "lane.set_field", "args": {"i": i, "lane": lane,
                                              "key": key, "value": old}}
            if had else
            {"op": "lane.unset_field", "args": {"i": i, "lane": lane,
                                                "key": key}})
    return Op("lane.set_field", {"i": i, "lane": lane, "key": key,
                                 "value": row.get(key)},
              "lane %s %s = %s" % (lane, key, _short(row.get(key))), [undo])


def _op_lane_unset_field(raw: dict, a: dict) -> Op:
    i, lane, key = int(a["i"]), str(a["lane"]), str(a["key"])
    row = _lane_of(raw, i, lane)
    had = key in row
    old = copy.deepcopy(row.get(key))
    row.pop(key, None)
    return Op("lane.unset_field", {"i": i, "lane": lane, "key": key},
              "lane %s clear %s" % (lane, key),
              [{"op": "lane.set_field", "args": {"i": i, "lane": lane,
                                                 "key": key, "value": old}}]
              if had else [])


def _op_state_set_dim(raw: dict, a: dict) -> Op:
    """A `lasers.state` dimension. Same storage as `cue.set_param`; a
    separate op because the STATEMENT band is where a designer thinks it
    lives, and the history should say so."""
    i = int(a["i"])
    c = cue_at(raw, i)
    if c.get("action") != "state":
        raise OpRefused("cues[%d] is %s.%s, not a state cue"
                        % (i, c.get("track"), c.get("action")))
    op = _op_cue_set_param(raw, {"i": i, "key": a.get("dim"),
                                 "value": a.get("value")})
    op.name = "state.set_dim"
    op.args = {"i": i, "dim": a.get("dim"), "value": a.get("value")}
    op.label = "statement %s = %s" % (a.get("dim"), _short(a.get("value")))
    return op


def _op_gesture_set_param(raw: dict, a: dict) -> Op:
    i = int(a["i"])
    c = cue_at(raw, i)
    if c.get("action") != "gesture":
        raise OpRefused("cues[%d] is %s.%s, not a gesture cue"
                        % (i, c.get("track"), c.get("action")))
    op = _op_cue_set_param(raw, {"i": i, "key": a.get("key"),
                                 "value": a.get("value")})
    op.name = "gesture.set_param"
    op.args = {"i": i, "key": a.get("key"), "value": a.get("value")}
    op.label = "%s %s = %s" % (c.get("params", {}).get("kind", "gesture"),
                               a.get("key"), _short(a.get("value")))
    return op


def _op_section_edit(raw: dict, a: dict) -> Op:
    """Sections are show-file data and ARE editable — they are the metering
    buckets, and a wrong `kind` is worse than no section (§7.6)."""
    arr = _sections(raw)
    i = int(a["i"])
    if not 0 <= i < len(arr):
        raise OpRefused("section index %d is outside 0..%d"
                        % (i, len(arr) - 1))
    old = copy.deepcopy(arr[i])
    patch = _jsonable(a.get("patch") or {}, "section.edit `patch`")
    if not isinstance(patch, dict):
        raise OpRefused("section.edit needs a `patch` object")
    for k, v in patch.items():
        if v is None:
            arr[i].pop(k, None)
        else:
            arr[i][k] = v
    return Op("section.edit", {"i": i, "patch": patch},
              "section %s: %s" % (old.get("name", i),
                                  ", ".join(sorted(patch))),
              [{"op": "section.replace", "args": {"i": i, "section": old}}])


def _op_section_replace(raw: dict, a: dict) -> Op:
    arr = _sections(raw)
    i = int(a["i"])
    old = copy.deepcopy(arr[i])
    arr[i] = copy.deepcopy(a["section"])
    return Op("section.replace", {"i": i, "section": arr[i]},
              "restore section %s" % old.get("name", i),
              [{"op": "section.replace", "args": {"i": i, "section": old}}])


def _op_section_add(raw: dict, a: dict) -> Op:
    arr = _sections(raw)
    sec = _jsonable(a.get("section"), "section.add `section`")
    if not isinstance(sec, dict):
        raise OpRefused("section.add needs a `section` object")
    i = a.get("i")
    i = len(arr) if i is None else max(0, min(len(arr), int(i)))
    arr.insert(i, copy.deepcopy(sec))
    return Op("section.add", {"i": i, "section": sec},
              "add section %s" % sec.get("name", "?"),
              [{"op": "section.remove", "args": {"i": i}}])


def _op_section_remove(raw: dict, a: dict) -> Op:
    arr = _sections(raw)
    i = int(a["i"])
    if not 0 <= i < len(arr):
        raise OpRefused("section index %d is outside 0..%d"
                        % (i, len(arr) - 1))
    old = copy.deepcopy(arr.pop(i))
    return Op("section.remove", {"i": i}, "remove section %s"
              % old.get("name", i),
              [{"op": "section.add", "args": {"i": i, "section": old}}])


def _op_header_set(raw: dict, a: dict) -> Op:
    key = str(a.get("key", ""))
    if key in HEADER_REFUSED:
        raise OpRefused("header key %r is not editable: %s"
                        % (key, HEADER_REFUSED[key]))
    if key not in HEADER_KEYS:
        raise OpRefused("header key %r is not one of %s"
                        % (key, ", ".join(HEADER_KEYS)))
    had = key in raw
    old = copy.deepcopy(raw.get(key))
    if "value" in a and a["value"] is not None:
        raw[key] = _jsonable(a["value"], "header.set `value`")
    else:
        raw.pop(key, None)
    undo = ({"op": "header.set", "args": {"key": key, "value": old}} if had
            else {"op": "header.unset", "args": {"key": key}})
    return Op("header.set", {"key": key, "value": raw.get(key)},
              "header %s = %s" % (key, _short(raw.get(key))), [undo])


def _op_header_unset(raw: dict, a: dict) -> Op:
    key = str(a["key"])
    if key in HEADER_REFUSED:
        raise OpRefused("header key %r is not editable: %s"
                        % (key, HEADER_REFUSED[key]))
    had = key in raw
    old = copy.deepcopy(raw.get(key))
    raw.pop(key, None)
    return Op("header.unset", {"key": key}, "header clear %s" % key,
              [{"op": "header.set", "args": {"key": key, "value": old}}]
              if had else [])


def _op_selection_shift(raw: dict, a: dict) -> Op:
    """§4.3.5's typed shift — the SAFE replacement for ripple edit.

    Ripple is refused (§4.3.7) because the audio master is fixed and every
    cue's value is its relationship to a measured instant in it; rippling a
    deletion desyncs every later cue from the sound and silently invalidates
    the anchors sidecar. A typed shift moves a NAMED SELECTION by a stated
    delta and nothing else.
    """
    idx = [int(x) for x in (a.get("i") or [])]
    dt = float(a.get("dt_s", 0.0))
    if not idx:
        raise OpRefused("selection.shift needs `i`, a list of cue indices")
    if dt == 0.0:
        raise OpRefused("selection.shift by 0 s is not an edit")
    grid = a.get("grid")            # {"bpm":…, "downbeat0_s":…, "bpb":…}
    undo_rows = []
    for i in idx:
        c = cue_at(raw, i)
        at = c.get("at") or {}
        undo_rows.append({"op": "cue.move.raw",
                          "args": {"i": i, "at": copy.deepcopy(at)}})
        if "t_s" in at:
            c["at"] = {"t_s": round(float(at["t_s"]) + dt, 6)}
        elif grid:
            # A shift off the grid makes the cue off-grid, and the grammar
            # says so by writing t_s. Never silently re-snap.
            beat_s = 60.0 / float(grid["bpm"])
            bpb = int(grid.get("bpb", 4))
            t = (float(grid.get("downbeat0_s", 0.0))
                 + (float(at.get("bar", 0)) * bpb
                    + float(at.get("beat16", 0)) / 4.0) * beat_s)
            c["at"] = {"t_s": round(t + dt, 6)}
        else:
            raise OpRefused("cues[%d] is authored on the grid; shifting it "
                            "needs the show's grid block" % i)
    return Op("selection.shift", {"i": idx, "dt_s": dt},
              "shift %d cue(s) %+.0f ms" % (len(idx), dt * 1000.0),
              undo_rows)


_TABLE = {
    "cue.add": _op_cue_add,
    "cue.remove": _op_cue_remove,
    "cue.move": _op_cue_move,
    "cue.move.raw": _op_cue_move_raw,
    "cue.set_param": _op_cue_set_param,
    "cue.unset_param": _op_cue_unset_param,
    "cue.set_label": _op_cue_set_label,
    "cue.set_section": _op_cue_set_section,
    "cue.set_dur": _op_cue_set_dur,
    "lane.set_steps": _op_lane_set_steps,
    "lane.set_field": _op_lane_set_field,
    "lane.unset_field": _op_lane_unset_field,
    "state.set_dim": _op_state_set_dim,
    "gesture.set_param": _op_gesture_set_param,
    "section.edit": _op_section_edit,
    "section.replace": _op_section_replace,
    "section.add": _op_section_add,
    "section.remove": _op_section_remove,
    "header.set": _op_header_set,
    "header.unset": _op_header_unset,
    "selection.shift": _op_selection_shift,
}


def _short(v) -> str:
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return s if len(s) <= 40 else s[:37] + "..."


# ══════════════════════════════════════════════════════════════════════
# Apply — on a COPY, verified, then swapped in (R15)
# ══════════════════════════════════════════════════════════════════════
def apply_to(raw: dict, records) -> list:
    """Apply operation records to `raw` IN PLACE. No validation — this is
    the primitive `apply()` and `undo()` are built on, and the only callers
    are in this module and `model/project.py`."""
    out = []
    for rec in records:
        name = str(rec.get("op", ""))
        fn = _TABLE.get(name)
        if fn is None:
            raise OpRefused("unknown operation %r (known: %s)"
                            % (name, ", ".join(sorted(_TABLE))))
        out.append(fn(raw, dict(rec.get("args") or {})))
    return out


def apply(raw: dict, records, *, verify=None) -> tuple:
    """(new_raw, [Op]). The document is deep-copied, the ops are applied to
    the copy, and `verify(copy)` must accept it before the copy is
    returned. On refusal the caller's `raw` is untouched — byte for byte,
    which is `tests/test_lightdesk_edits.py`'s assertion.

    `verify` is `engine.validate.load_document` in production and `None` in
    a test that is checking the op algebra rather than the grammar.
    """
    if isinstance(records, dict):
        records = [records]
    work = copy.deepcopy(raw)
    ops = apply_to(work, records)
    if verify is not None:
        try:
            verify(work)
        except EngineRefused:
            raise
        except DeskError:
            raise
        except Exception as e:                             # noqa: BLE001
            raise EngineRefused(str(e), kind="timecode") from None
    return work, ops


def invert(ops) -> list:
    """The records that undo `ops`, in reverse order."""
    out = []
    for op in reversed(list(ops)):
        for rec in (op.undo or ()):
            out.append(rec if isinstance(rec, dict) else rec.as_json())
    return out
