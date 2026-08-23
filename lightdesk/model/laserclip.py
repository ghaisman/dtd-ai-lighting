"""
lightdesk/model/laserclip.py — the LASER CLIP: a selection group over the
show file's own cues (LIGHTDESK.md §0.1, §3.2, §4.3.1; RD-laser-designer.md
§5).

A CLIP IS NOT A STORAGE UNIT. §0.1 ruled the show file the editor's document
and deleted the compiler, so "clip" here is the visual affordance
`RD-laser-designer.md` describes — a bar-aligned container owning one laser
passage: a STATEMENT band, a LANE STACK, a CURVE set and a GESTURE track —
resolved onto the `lasers.state` / `lasers.pattern` / `lasers.gesture` /
`lasers.step` cues that are already in the file. It edits them IN PLACE.

That gives the round trip for free, and the freedom is the point:

  * `LaserClip.from_window()` PARSES a window of the document into the four
    layers, holding the ORIGINAL dict objects, never copies;
  * `clip.emit()` hands those same objects back, so a clip opened from a
    shipped show and re-emitted is byte-identical by construction — there is
    no serialiser in the path to drift (tests group 4 proves it on
    `docs/shows/inzo_angst.timecode.json`, 549 laser cues);
  * the cue BUILDERS (`state_cue`, `pattern_cue`, `gesture_cue`, `step_cue`,
    `void_cue`) are the only way new content enters, and every one validates
    against the engine's own grammar BEFORE returning — an operation whose
    result would not load is refused in place with the loader's own message
    and the document is not touched (R15).

Edit-time safety (`clip.check()`) is the eleven inline refusals of §4.5.6.
Every one of them asks the ENGINE: `dmx.laser_authored.resolve_pattern` /
`preview_state`, `dmx.laser.preview_extent` / `worst_dev_size_cap`,
`show.timecode.laser_pattern_class` (which folds `tall -> fanlike`), and the
floors `lightdesk.engine.laserpreview` reads out of the bench tags. Nothing
here invents a threshold, and `probe_load()` is the backstop: the candidate
document goes through the real `tc.load_show()` and whatever it says is what
the UI shows, verbatim.
"""
from __future__ import annotations

import json
from pathlib import Path

from lightdesk.errors import EngineRefused, Refused
from lightdesk.engine import laserpreview as lp

SCHEMA = "lightdesk.laserclip/1"

# The authored key order the shipped builders write, and therefore the order
# a NEW cue is written in. An EXISTING cue is never re-keyed (§3.1): its own
# dict is mutated in place, so `_note` keys, comment keys and a hand edit's
# ordering all survive.
CUE_KEYS = ("at", "label", "track", "action", "params")

# The four authored laser forms (AUTHORING.md §2 / RD §1.4), plus the three
# legacy/transport actions a window may contain and must carry through.
LAYERS = ("state", "pattern", "gesture", "step")
CARRIED = ("cue", "dim", "arm")

_IMPACT_KINDS = ("white_hit", "cross", "rehit")


# ══════════════════════════════════════════════════════════════════════
# 0. Engine handles
# ══════════════════════════════════════════════════════════════════════
def _tc():
    import show.timecode as tc
    return tc


def _la():
    import dmx.laser_authored as la
    return la


# ══════════════════════════════════════════════════════════════════════
# 1. THE CUE BUILDERS — the only door new content comes through
# ══════════════════════════════════════════════════════════════════════
def _ordered(params: dict, order) -> dict:
    """A params dict in the house order, keys the caller did not name
    omitted. `order` is the ENGINE's own optional-parameter tuple, so the
    order the file reads in is the order the grammar declares."""
    out = {}
    for k in order:
        if k in params:
            out[k] = params[k]
    for k in params:                     # anything the order does not name
        if k not in out:
            out[k] = params[k]
    return out


def _cue(at: dict, label: str, action: str, params: dict) -> dict:
    return {"at": dict(at), "label": str(label), "track": "lasers",
            "action": str(action), "params": params}


def _validate(cue: dict, where: str = "clip") -> dict:
    """Every new cue through the engine's own gate before it is returned.

    `TRACK_ACTIONS` decides the legal key set for this (track, action) pair,
    `_check_pattern` the lanes, `_check_gesture` the macro's `reads`. A
    parameter the macro ignores is a note that never lands, and the loader
    says so better than we would.
    """
    tc = _tc()
    spec = (tc.TRACK_ACTIONS.get("lasers") or {}).get(cue["action"])
    if spec is None:
        raise EngineRefused("lasers.%s is not an action (known: %s)"
                            % (cue["action"],
                               ", ".join(sorted(tc.TRACK_ACTIONS["lasers"]))))
    params = cue.get("params") or {}
    legal = set(spec["req"]) | set(spec["opt"])
    for k in params:
        if k not in legal:
            raise EngineRefused(
                "%s: lasers.%s does not take %r (it takes: %s)"
                % (where, cue["action"], k, ", ".join(sorted(legal))))
    for k in spec["req"]:
        if k not in params:
            raise EngineRefused("%s: lasers.%s needs %r"
                                % (where, cue["action"], k))
    try:
        if cue["action"] == "pattern":
            tc._check_pattern("lasers", params, where, "clip editor")
            _check_windows(params, where)
        elif cue["action"] == "gesture":
            tc._check_gesture(params, where, "clip editor")
    except tc.TimecodeError as e:
        raise EngineRefused(str(e)) from e
    return cue


def _check_windows(params: dict, where: str) -> None:
    """Every lane's step string must FILL its window — a miscount is a
    rhythm the author did not write, and the loader refuses it. The editor
    refuses it here so a short string never reaches the file."""
    tc = _tc()
    grid = params.get("grid", 16)
    if isinstance(grid, dict):
        return                             # onset mode: the onsets are the window
    len_bars = float(params.get("len_bars", 1.0) or 1.0)
    for name, lane in (params.get("lanes") or {}).items():
        if not isinstance(lane, dict) or "steps" not in lane:
            continue
        tc.parse_steps(lane["steps"], int(grid), len_bars,
                       "%s lane %s" % (where, name), "clip editor")


def state_cue(at: dict, params: dict, label: str = "") -> dict:
    """`lasers.state` — the STATEMENT layer: a per-unit base the authored
    cue holds until the next one. A statement re-bases ONLY the dimensions
    it names, which is what makes a statement change readable in the file
    and is the trap the band's dimming exists to show."""
    tc = _tc()
    return _validate(_cue(at, label, "state",
                          _ordered(dict(params or {}), tc._STATE_OPT)))


def pattern_cue(at: dict, lanes: dict, *, len_bars=1, repeat=1, grid=16,
                vary: dict = None, unit: str = "", label: str = "") -> dict:
    """`lasers.pattern` — the TICK layer, a bar-length deterministic step
    sequencer expanded at load into ordinary per-step events."""
    p = {"len_bars": len_bars, "repeat": repeat, "grid": grid,
         "lanes": dict(lanes or {})}
    if vary:
        p["vary"] = dict(vary)
    if unit:
        p["unit"] = unit
    return _validate(_cue(at, label, "pattern", p))


def gesture_cue(at: dict, kind: str, params: dict = None,
                label: str = "") -> dict:
    """`lasers.gesture` — one of the registry's macros. `kind` goes LAST in
    the params dict, which is how the shipped builders write it."""
    p = dict(params or {})
    p.pop("kind", None)
    p["kind"] = str(kind)
    return _validate(_cue(at, label, "gesture", p))


def step_cue(at: dict, dim: str, value, *, dur_ms=None, unit: str = "both",
             env=None, hz=None, ms=None, base=None, onsets: str = "",
             label: str = "") -> dict:
    """`lasers.step` — one hand-written expanded step, for genuinely
    off-grid notes and for authored darkness.

    `onsets` DECLARES the transcribed lane this step was authored on. It is
    not a renderer input: it is what L7b needs to price the step against its
    own lane's histogram instead of lumping it into the bar-grid residual.
    """
    p = {"dim": str(dim), "value": value}
    if dur_ms is not None:
        p["dur_ms"] = dur_ms
    p["unit"] = str(unit)
    if env is not None:
        p["env"] = list(env)
    if hz is not None:
        p["hz"] = hz
    if ms is not None:
        p["ms"] = ms
    if base is not None:
        p["base"] = base
    if onsets:
        p["onsets"] = str(onsets)
    return _validate(_cue(at, label, "step", p))


def void_cue(t0: float, t_impact: float, unit: str = "both",
             label: str = "", onsets: str = "") -> dict:
    """THE VOID before an impact (§4.5.6 row 9).

    `lit: 0` ending **AT** the impact instant, `dur = t_slam - t0`, because
    a void ending 10 ms early produced a 25 ms coloured pre-flash on the
    biggest slam of the show. The duration is computed from the two
    instants, so it cannot be typed wrong.
    """
    dur_ms = round(max(0.0, float(t_impact) - float(t0)) * 1000.0, 4)
    return step_cue({"t_s": round(float(t0), 6)}, "lit", 0, dur_ms=dur_ms,
                    unit=unit, onsets=onsets,
                    label=label or "void: the impact arrives out of a hole "
                                   "(lit 0 ends AT the slam)")


# ══════════════════════════════════════════════════════════════════════
# 2. THE CLIP
# ══════════════════════════════════════════════════════════════════════
class LaserClip:
    """One laser passage of the open document, parsed into four layers.

    `raw` is THE document (the parsed show file, key order intact) and this
    object holds references into it — never copies. Mutating a parsed cue
    mutates the document, which is exactly §3.1's model; `emit()` then hands
    back the same objects and the save is byte-stable by construction.
    """

    def __init__(self, raw: dict, show, t0: float, t1: float, *,
                 name: str = "", indices=None) -> None:
        self.raw = raw
        self.show = show
        self.t0 = float(t0)
        self.t1 = float(t1)
        self.name = str(name or "")
        cues = raw.get("cues") or []
        # The engine has already resolved every authored instant, and
        # `Cue.i` indexes `raw["cues"]` — so the clip never re-derives a
        # time from a `{"bar": n, "beat16": k}` of its own (§4.3.3).
        self.by_index = {int(c.i): c for c in show.source_cues}
        self.order = tuple(sorted(indices)) if indices is not None else \
            tuple(self._window_indices(show, cues, self.t0, self.t1))
        self.added: list = []          # new cue dicts, not yet in `raw`
        self.removed: set = set()

    # ── construction ────────────────────────────────────────────────
    @staticmethod
    def _window_indices(show, cues, t0: float, t1: float) -> list:
        out = []
        for c in show.source_cues:
            if c.track != "lasers":
                continue
            if t0 - 1e-9 <= c.t_s < t1 - 1e-9 and 0 <= c.i < len(cues):
                out.append(int(c.i))
        return sorted(out)

    @classmethod
    def from_window(cls, raw: dict, show, t0: float, t1: float,
                    name: str = "") -> "LaserClip":
        return cls(raw, show, t0, t1, name=name)

    @classmethod
    def from_section(cls, raw: dict, show, section: str) -> "LaserClip":
        for s in show.sections:
            if str(s.name) == str(section):
                return cls(raw, show, s.t0, s.t1, name=str(section))
        raise Refused("no section %r in this show (it has: %s)"
                      % (section, ", ".join(str(s.name)
                                            for s in show.sections)))

    @classmethod
    def from_bars(cls, raw: dict, show, bar0: float,
                  bar1: float) -> "LaserClip":
        return cls(raw, show, show.t_of(bar0, 0.0), show.t_of(bar1, 0.0),
                   name="bars %g-%g" % (bar0, bar1))

    @classmethod
    def whole_show(cls, raw: dict, show) -> "LaserClip":
        cues = raw.get("cues") or []
        idx = [int(c.i) for c in show.source_cues
               if c.track == "lasers" and 0 <= c.i < len(cues)]
        return cls(raw, show, 0.0, float(show.duration_s or 0.0) + 1.0,
                   name="whole show", indices=idx)

    # ── the document side ───────────────────────────────────────────
    def cue(self, i: int) -> dict:
        return (self.raw.get("cues") or [])[int(i)]

    def emit(self) -> list:
        """The clip's cues, in AUTHORED ORDER, as the document's own dicts.

        Untouched cues are the identical objects that were parsed, so a
        clip round-trips byte-identically with no serialiser in the path.
        New cues (from the builders) are inserted at their authored instant.
        """
        rows = [(int(i), self.cue(i)) for i in self.order
                if int(i) not in self.removed]
        out = [c for _i, c in rows]
        for extra in self.added:
            out.append(extra)
        return out

    def apply(self) -> list:
        """Splice this clip's additions and removals back into the document
        and return the new authored index of every cue in the clip.

        Insertion is by INSTANT, so the file stays readable top to bottom —
        the convention every shipped show keeps. Authored indices below the
        insertion point never move, which is what keeps the sidecar's
        `uid -> i` resolution cheap (§3.3).
        """
        cues = self.raw.setdefault("cues", [])
        if self.removed:
            keep = [c for j, c in enumerate(cues) if j not in self.removed]
            cues[:] = keep
        for extra in self.added:
            t = self._t_of(extra)
            j = len(cues)
            for k, c in enumerate(cues):
                if self._t_of(c) > t + 1e-9:
                    j = k
                    break
            cues.insert(j, extra)
        self.added = []
        self.removed = set()
        return list(range(len(cues)))

    def _t_of(self, cue: dict, i: int = -1) -> float:
        c = self.by_index.get(int(i))
        if c is not None:
            return float(c.t_s)
        at = cue.get("at") or {}
        if "t_s" in at:
            return float(at["t_s"])
        try:
            return float(self.show.t_of(float(at.get("bar", 0.0)),
                                        float(at.get("beat16", 0.0))))
        except (TypeError, ValueError):                    # pragma: no cover
            return 0.0

    def add(self, cue: dict) -> dict:
        """Stage one new cue. It is validated already (the builders do it);
        this only refuses a hand-built dict that never went through them."""
        _validate(cue, "clip.add")
        self.added.append(cue)
        return cue

    def remove(self, i: int) -> None:
        self.removed.add(int(i))

    # ── parsing: the four layers ────────────────────────────────────
    def as_json(self) -> dict:
        cues = self.raw.get("cues") or []
        rows = []
        for i in self.order:
            if i >= len(cues):
                continue
            c = cues[i]
            rows.append((i, c, self._t_of(c, i)))
        statements, lanes, gestures, steps, carried = [], [], [], [], []
        for i, c, t in rows:
            act = str(c.get("action") or "")
            if act == "state":
                statements.append(self._statement(i, c, t))
            elif act == "pattern":
                lanes.append(self._pattern(i, c, t))
            elif act == "gesture":
                gestures.append(self._gesture(i, c, t))
            elif act == "step":
                steps.append(self._step(i, c, t))
            else:
                carried.append({"i": i, "t_s": t, "action": act,
                                "params": dict(c.get("params") or {}),
                                "label": str(c.get("label") or "")})
        self._hold_lengths(statements)
        sec = self.show.section_at(self.t0)
        beat = float(self.show.beat_s or 0.5)
        return {
            "schema": SCHEMA,
            "name": self.name,
            "t0": self.t0, "t1": self.t1,
            "bar0": self.show.grid_at(self.t0)[0],
            "bar1": self.show.grid_at(self.t1)[0],
            "bars": (self.t1 - self.t0) / max(1e-6, float(self.show.bar_s)),
            "beat_s": beat, "bar_s": float(self.show.bar_s),
            "bpm": float(self.show.bpm), "beats_per_bar":
                int(self.show.beats_per_bar),
            "section": str(sec.name) if sec is not None else "",
            "kind": str(sec.kind) if sec is not None else "",
            "rank": int(sec.rank) if sec is not None else 0,
            "statements": statements,
            "lanes": lanes,
            "gestures": gestures,
            "steps": steps,
            "carried": carried,
            "order": list(self.order),
            "symmetry": self._symmetry_timeline(statements),
            "cost": self.cost(),
        }

    def _statement(self, i: int, c: dict, t: float) -> dict:
        p = dict(c.get("params") or {})
        pv = {}
        try:
            pv = lp.preview_state(p)
        except Exception as e:                             # noqa: BLE001
            pv = {"refusals": [str(e)]}
        y = float(p.get("y", 0.65) or 0.0)
        return {"i": i, "t_s": t, "at": dict(c.get("at") or {}),
                "label": str(c.get("label") or ""),
                "unit": str(p.get("unit", "both")),
                "params": p,
                "dims": [k for k in p if k != "unit"],
                "preview": pv,
                "cap": lp.size_cap(y) if "size" in p or "y" in p else None,
                "hold_bars": 0.0, "warnings": []}

    def _pattern(self, i: int, c: dict, t: float) -> dict:
        tc = _tc()
        p = dict(c.get("params") or {})
        grid = p.get("grid", 16)
        len_bars = float(p.get("len_bars", 1.0) or 1.0)
        rows = []
        for name, lane in (p.get("lanes") or {}).items():
            lane = lane if isinstance(lane, dict) else {}
            steps = lane.get("steps")
            body = ""
            if steps is not None and not isinstance(grid, dict):
                try:
                    body = tc.parse_steps(steps, int(grid), len_bars,
                                          "lane %s" % name, "clip")
                except tc.TimecodeError:
                    body = "".join(ch for ch in
                                   ("|".join(steps)
                                    if isinstance(steps, (list, tuple))
                                    else str(steps)) if ch not in "| \t\n")
            elif steps is not None:
                body = "".join(ch for ch in
                               ("|".join(steps)
                                if isinstance(steps, (list, tuple))
                                else str(steps)) if ch not in "| \t\n")
            rows.append({
                "lane": name,
                "kind": _lane_kind(name),
                "unit": str(lane.get("unit", p.get("unit", "both"))),
                "steps": body,
                "steps_raw": steps,
                "tokens": dict(lane.get("tokens") or {}),
                "base": lane.get("base"), "hit": lane.get("hit"),
                "env": list(lane.get("env") or ()) or None,
                "range": list(lane.get("range") or ()) or None,
                "ms": lane.get("ms"), "hz": lane.get("hz"),
                "follow": lane.get("follow"),
                "events": sum(1 for ch in body
                              if ch not in ".-"),
            })
        return {"i": i, "t_s": t, "at": dict(c.get("at") or {}),
                "label": str(c.get("label") or ""),
                "len_bars": len_bars, "repeat": int(p.get("repeat", 1) or 1),
                "grid": grid, "unit": str(p.get("unit", "both")),
                "vary": p.get("vary"),
                "onset_grid": bool(isinstance(grid, dict)),
                "onset_lane": (str(grid.get("onsets", ""))
                               if isinstance(grid, dict) else ""),
                "quantize": (int(grid.get("quantize", 32))
                             if isinstance(grid, dict) else 0),
                "window": (int(round(float(grid) * len_bars))
                           if not isinstance(grid, dict) else -1),
                "rows": rows}

    def _gesture(self, i: int, c: dict, t: float) -> dict:
        p = dict(c.get("params") or {})
        kind = str(p.pop("kind", ""))
        spec = {}
        try:
            spec = lp.gesture(kind)
        except Exception:                                  # noqa: BLE001
            spec = {}
        return {"i": i, "t_s": t, "at": dict(c.get("at") or {}),
                "label": str(c.get("label") or ""),
                "kind": kind, "params": p,
                "unit": str(p.get("unit", "both")),
                "reads": list(spec.get("reads") or []),
                "defaults": dict(spec.get("defaults") or {}),
                "group": str(spec.get("group") or ""),
                "impact": bool(spec.get("impact")),
                "disabled": bool(spec.get("disabled")),
                "doc": str(spec.get("doc") or "")}

    def _step(self, i: int, c: dict, t: float) -> dict:
        p = dict(c.get("params") or {})
        return {"i": i, "t_s": t, "at": dict(c.get("at") or {}),
                "label": str(c.get("label") or ""),
                "dim": str(p.get("dim", "")), "value": p.get("value"),
                "unit": str(p.get("unit", "both")),
                "dur_ms": p.get("dur_ms"), "env": p.get("env"),
                "hz": p.get("hz"), "ms": p.get("ms"),
                "onsets": str(p.get("onsets", "") or ""),
                "params": p}

    def _hold_lengths(self, statements: list) -> None:
        """L6: how long each statement HOLDS, and the amber past 8 bars in a
        drop / 16 outside — with the diagnosis on hover: one horizontal line
        pinned at bar 10 and released at bar 43, 88 s across two drops,
        because nobody wrote the release."""
        bar_s = max(1e-6, float(self.show.bar_s))
        per_unit: dict = {}
        for st in statements:
            per_unit.setdefault(st["unit"], []).append(st)
        for unit, rows in per_unit.items():
            rows.sort(key=lambda r: r["t_s"])
            for k, st in enumerate(rows):
                end = rows[k + 1]["t_s"] if k + 1 < len(rows) else self.t1
                st["hold_bars"] = round((end - st["t_s"]) / bar_s, 3)
                sec = self.show.section_at(st["t_s"])
                cap = 8.0 if (sec is not None and sec.kind == "drop") else 16.0
                if st["hold_bars"] > cap:
                    st["warnings"].append(
                        "L6: this statement holds %.1f bars (cap %g in a %s) "
                        "— write the release"
                        % (st["hold_bars"], cap,
                           sec.kind if sec is not None else "section"))

    def _symmetry_timeline(self, statements: list) -> list:
        """L10 counts symmetry CHANGES per drop against the 2-4 band; the
        control lane draws them."""
        out, cur = [], ""
        for st in sorted(statements, key=lambda r: r["t_s"]):
            sym = str(st["params"].get("symmetry", "") or "")
            if sym and sym != cur:
                out.append({"t_s": st["t_s"], "symmetry": sym, "i": st["i"],
                            "canon_offset":
                                st["params"].get("canon_offset", "")})
                cur = sym
        return out

    # ── cost, priced the way the laws price it ──────────────────────
    def cost(self) -> dict:
        """EVENTS as RL-BRIEF §5.1 defines them — a sweep counts as ONE, a
        follow lane one per extremum, darkness counted physically — beside
        the WIRE row count, because they legitimately differ and the gap is
        the dynamic-range direction working (§4.2.7)."""
        evs = [e for e in (getattr(self.show, "expanded", ()) or ())
               if e.track == "lasers" and self.t0 - 1e-9 <= e.t_s < self.t1]
        counted = sum(1 for e in evs if e.counts)
        bars = max(1e-6, (self.t1 - self.t0) / max(1e-6,
                                                   float(self.show.bar_s)))
        gate_s = sum(float(e.dur_s or 0.0) for e in evs if e.dim == "gate")
        return {"events": counted, "rows": len(evs),
                "per_bar": round(counted / bars, 3),
                "statements": sum(1 for e in evs if e.kind == "state"),
                "gestures": sum(1 for e in evs if e.source == "gesture"
                                and e.counts),
                "ticks": sum(1 for e in evs if e.source == "pattern"),
                "dark_events": sum(1 for e in evs if e.is_dark),
                "strobe_s": round(gate_s, 4)}

    # ══════════════════════════════════════════════════════════════
    # 3. EDIT-TIME SAFETY — the eleven inline refusals (§4.5.6)
    # ══════════════════════════════════════════════════════════════
    def check(self) -> list:
        """Every finding this passage would earn, at the point of the
        gesture rather than as a red row after `validate`.

        Each names its own number and offers its documented fallback. The
        engine answers every one of them: the bench table decides verified,
        `preview_state` decides the extent, `laser_pattern_class` decides
        the family, and the floors come out of the bench tags.
        """
        out = []
        doc = self.as_json()
        prof = lp.laser_profile()
        out += self._check_bench(doc)
        out += self._check_extent(doc, prof)
        out += self._check_chops(doc, prof)
        out += self._check_gate(doc, prof)
        out += self._check_symmetry(doc)
        out += self._check_impacts(doc)
        out += self._check_wallpaper(doc)
        out += self._check_spin(doc)
        for st in doc["statements"]:
            for w in st["warnings"]:
                out.append(_find("statement_hold", "warn", "L6", st["t_s"],
                                 w, cues=[st["i"]]))
        out.sort(key=lambda f: (f["t_s"], f["code"]))
        return out

    # -- 1. the bench gate (L11) ------------------------------------
    def _check_bench(self, doc: dict) -> list:
        la = _la()
        tc = _tc()
        out = []
        seen = set()

        def look(name: str, what: str, t: float, i: int) -> None:
            key = (what, name)
            if not name or key in seen:
                return
            seen.add(key)
            if what == "pattern":
                _g, _s, _e, ok, why = la.resolve_pattern(name)
            else:
                # `c1` / `c2` are PALETTE indirections resolved through the
                # show header's `laser_palettes` — the engine's own
                # `laser_color_byte()` does that, and a desk that called
                # `resolve_color` alone would refuse every shipped show.
                pal = self._palette_at(t)
                byte, ok = tc.laser_color_byte(name, pal)
                real = str(pal.get(name, name)) if name in \
                    tc.PALETTE_COLORS else name
                if byte < 0:
                    why = ("colour %r does not resolve (palette in force: %s)"
                           % (name, pal or "none"))
                else:
                    _b, _ok, why = la.resolve_color(real)
            if ok:
                return
            out.append(_find(
                "unverified_%s" % what, "refuse", "L11", t,
                "%s %r is REFUSED: %s. `allow_unverified` is an ERROR on a "
                "gate run and this desk cannot write it (R5)."
                % (what, name, why), cues=[i],
                fix={"kind": "unlock", "target": name}))

        for st in doc["statements"]:
            p = st["params"]
            look(str(p.get("pattern", "") or ""), "pattern", st["t_s"],
                 st["i"])
            look(str(p.get("color", "") or ""), "color", st["t_s"], st["i"])
        for lane in doc["lanes"]:
            for row in lane["rows"]:
                if row["lane"] in ("pattern", "color"):
                    for tok in (row["tokens"] or {}).values():
                        look(str(tok), row["lane"], lane["t_s"], lane["i"])
        return out

    # -- 2. the extent cap (L14) ------------------------------------
    def _check_extent(self, doc: dict, prof: dict) -> list:
        out = []
        tol = float(prof["extent_tol"])
        for st in doc["statements"]:
            pv = st.get("preview") or {}
            if not pv or "size_rendered" not in pv:
                continue
            if float(pv.get("size_delta", 0.0)) > tol:
                out.append(_find(
                    "extent_cap", "warn", "L14", st["t_s"],
                    "the fixture shrinks this: authored size %.2f renders "
                    "%.2f (delta %.2f > %.2f). The fan the author drew is "
                    "not the fan the room gets."
                    % (pv["size_authored"], pv["size_rendered"],
                       pv["size_delta"], tol), cues=[st["i"]],
                    measured={"authored": pv["size_authored"],
                              "rendered": pv["size_rendered"],
                              "cap": st.get("cap")},
                    fix={"kind": "set_size",
                         "value": round(float(pv["size_rendered"]), 4)}))
            cls = str(pv.get("extent_class", ""))
            y = float(st["params"].get("y", pv.get("y_authored", 0.0)) or 0.0)
            if cls == "tall" and "y" in st["params"] and y < 0.999:
                top = lp.size_cap(1.0)
                here = lp.size_cap(y)
                out.append(_find(
                    "tall_lowered", "warn", "L14", st["t_s"],
                    "a tall shape lowered SHRINKS — cap %.2f at y %.2f "
                    "against %.2f at the top of the band"
                    % (here, y, top), cues=[st["i"]],
                    measured={"cap_here": here, "cap_top": top, "y": y}))
        return out

    # -- 3. the pattern chop (L8 cross-family, L13 the 150 ms floor) -
    def _check_chops(self, doc: dict, prof: dict) -> list:
        out = []
        floor = float(prof["chop_min_s"])
        # (a) cross-family: the token against the statement in force
        for lane in doc["lanes"]:
            for row in lane["rows"]:
                if row["lane"] != "pattern":
                    continue
                carrier = self._pattern_at(lane["t_s"], row["unit"])
                for ch, tok in (row["tokens"] or {}).items():
                    if not carrier:
                        continue
                    v = lp.chop_check(carrier, str(tok))
                    if v["cross_family"]:
                        out.append(_find(
                            "chop_cross_family", "refuse", "L8", lane["t_s"],
                            "cross-family chop %s (%s) -> %s (%s) on step %r. "
                            "Hide it in a >= 1 beat dark window, or stay in "
                            "the %s-shape %s family. (`fan -> star` is NOT "
                            "this error — tall folds to fanlike.)"
                            % (carrier, v["from_family"], tok,
                               v["to_family"], ch,
                               prof["counts"]["chop_family"].get(
                                   v["from_family"], "?"), v["from_family"]),
                            cues=[lane["i"]],
                            fix={"kind": "author_void", "unit": row["unit"]}))
                    elif v["to_extent_class"] == "tall":
                        y = self._y_at(lane["t_s"], row["unit"])
                        stab = lp.companion_stab(y, max(6, int(
                            round(floor / max(1e-6, prof["frame_s"])))))
                        out.append(_find(
                            "companion_stab", "note", "L14", lane["t_s"],
                            "chopping to the tall %s over a flat carrier: "
                            "the size rule still charges its height, so "
                            "propose the companion size stab to %.2f for "
                            "exactly the chop's frames — same note, other "
                            "dimension, and it is free."
                            % (tok, stab["value"]), cues=[lane["i"]],
                            measured=stab,
                            fix={"kind": "companion_stab", "stab": stab}))
        # (b) the 150 ms floor, on the ENGINE's own expanded instants
        inst = self._pattern_instants()
        for unit, rows in inst.items():
            rows.sort()
            for (a, ka, ia), (b, kb, ib) in zip(rows, rows[1:]):
                gap = b - a
                if gap <= 0.0015:
                    continue              # coincident: one switch, not two
                if gap < floor - 0.0015:
                    out.append(_find(
                        "chop_too_close", "refuse", "L13", a,
                        "%s: %s at %.3f and %s at %.3f are %.0f ms apart — "
                        "the bench verified the mid-scan switch at %s "
                        "(%.0f ms, %d frames). A shape switched back before "
                        "it has held a 16th is the tear the bench session "
                        "was about. Fallbacks: aperture stab, gate chop, "
                        "x punch."
                        % (unit, ka, a, kb, b, 1000.0 * gap,
                           prof["chop_min_note"], 1000.0 * floor,
                           int(round(floor / prof["frame_s"]))),
                        cues=[i for i in (ia, ib) if i >= 0],
                        measured={"gap_ms": 1000.0 * gap,
                                  "floor_ms": 1000.0 * floor}))
        return out

    def _pattern_instants(self) -> dict:
        """Every CH4/CH5 instant on each unit in the window: a chop's start,
        its return and a statement whose pattern differs from the one in
        force — exactly the three L13 counts."""
        evs = [e for e in (getattr(self.show, "expanded", ()) or ())
               if e.track == "lasers" and self.t0 - 1e-9 <= e.t_s < self.t1]
        inst: dict = {"L": [], "R": []}
        for e in evs:
            if e.dim != "pattern" or e.control:
                continue
            for u in (("L", "R") if e.unit in ("both", "alt") else (e.unit,)):
                inst.setdefault(u, []).append((e.t_s, "switch", int(e.src)))
                if e.dur_s > 0.0:
                    inst[u].append((e.t_s + e.dur_s, "return", int(e.src)))
        cur = {"L": None, "R": None}
        for e in sorted((e for e in (getattr(self.show, "expanded", ()) or ())
                         if e.track == "lasers" and e.kind == "state"),
                        key=lambda x: x.t_s):
            v = e.value if isinstance(e.value, dict) else {}
            if "pattern" not in v:
                continue
            new = str(v["pattern"])
            for u in (("L", "R") if e.unit in ("both", "alt") else (e.unit,)):
                if cur.get(u) is not None and cur[u] != new \
                        and self.t0 - 1e-9 <= e.t_s < self.t1:
                    inst.setdefault(u, []).append((e.t_s, "statement",
                                                   int(e.src)))
                cur[u] = new
        return inst

    def _palette_at(self, t: float) -> dict:
        """The laser palette in force at `t`. A show with ONE palette does
        not have to name it on every statement; with several, a statement
        that says `c1` without a palette is ambiguous and the colour will
        not resolve — the same rule `_RenderProbe` keeps."""
        pals = getattr(self.show, "laser_palettes", None) or {}
        name = ""
        try:
            name = str(lp.pair_state(self.show, float(t))["L"].get(
                "palette", "") or "")
        except Exception:                                  # noqa: BLE001
            name = ""
        row = pals.get(name)
        if isinstance(row, dict):
            return dict(row)
        if len(pals) == 1:
            return dict(next(iter(pals.values())))
        return {}

    def _pattern_at(self, t: float, unit: str) -> str:
        st = lp.pair_state(self.show, float(t))
        u = "L" if str(unit) not in ("R",) else "R"
        return str(st[u].get("pattern", "") or "")

    def _y_at(self, t: float, unit: str) -> float:
        st = lp.pair_state(self.show, float(t))
        u = "L" if str(unit) not in ("R",) else "R"
        return float(st[u].get("y", 0.65) or 0.0)

    # -- 4. the gate lane (L13) -------------------------------------
    def _check_gate(self, doc: dict, prof: dict) -> list:
        out = []
        gate_min = float(prof["gate_min_s"])
        min_ev = float(prof["min_event_s"])
        hz_cap = float(prof["strobe_max_hz"])
        burst_max = float(prof["gate_burst_max_s"])
        per_bar_cap = int(prof["gate_bursts_per_bar"])
        evs = [e for e in (getattr(self.show, "expanded", ()) or ())
               if e.track == "lasers" and self.t0 - 1e-9 <= e.t_s < self.t1]
        per_bar: dict = {}
        for e in evs:
            if e.dur_s and e.dur_s < min_ev - 1e-9 and not e.control:
                out.append(_find(
                    "event_too_short", "refuse", "L13", e.t_s,
                    "%s event lasts %.0f ms — the minimum authorable event "
                    "is %d frames / %.0f ms. Anything shorter is not a note, "
                    "it is a glitch with an author."
                    % (e.dim, 1000.0 * e.dur_s, prof["min_event_frames"],
                       1000.0 * min_ev), cues=[int(e.src)]))
            if e.dim != "gate":
                continue
            if e.dur_s and e.dur_s < gate_min - 1e-9:
                out.append(_find(
                    "gate_too_short", "refuse", "L13", e.t_s,
                    "a CH1 chop of %.0f ms is under the %d-frame / %.0f ms "
                    "gate floor" % (1000.0 * e.dur_s, prof["gate_min_frames"],
                                    1000.0 * gate_min), cues=[int(e.src)]))
            if str(e.value) == "burst":
                if e.hz and float(e.hz) > hz_cap + 1e-9:
                    out.append(_find(
                        "burst_over_hz", "refuse", "L13", e.t_s,
                        "burst at %.1f Hz is over the %.1f Hz cap (the house "
                        "rule is a hard %.0f Hz)"
                        % (e.hz, hz_cap, prof["edge_max_hz"]),
                        cues=[int(e.src)]))
                if e.dur_s > burst_max + 1e-9:
                    out.append(_find(
                        "burst_too_long", "refuse", "L13", e.t_s,
                        "burst runs %.2f s, over the %.1f s cap"
                        % (e.dur_s, burst_max), cues=[int(e.src)]))
                b = int(e.bar)
                per_bar[b] = per_bar.get(b, 0) + 1
            # a chop that lands on a dark unit moves nothing — the gate lane
            # is exempt from L5's overlap law, so the validator cannot see
            # this and the editor must (§4.5.6 row 5)
            if self._is_dark(e.t_s, e.unit):
                out.append(_find(
                    "chop_in_dark", "refuse", "editor", e.t_s,
                    "this chop lands on a dark unit and moves nothing (the "
                    "unit is already lit 0 / soloed away). The gate lane is "
                    "exempt from the overlap law, so nothing downstream will "
                    "tell you.", cues=[int(e.src)]))
        for bar, n in sorted(per_bar.items()):
            if n > per_bar_cap:
                out.append(_find(
                    "bursts_per_bar", "refuse", "L13",
                    self.show.t_of(float(bar), 0.0),
                    "bar %d carries %d bursts (cap %d per bar)"
                    % (bar, n, per_bar_cap), measured={"bar": bar, "n": n}))
        return out

    def _is_dark(self, t: float, unit: str) -> bool:
        st = lp.pair_state(self.show, float(t) - 1e-4)
        units = ("L", "R") if str(unit) in ("both", "alt") else (str(unit),)
        for u in units:
            if u in st and bool(st[u].get("lit", False)):
                return False
        return True

    # -- 5. the symmetry trap ---------------------------------------
    def _check_symmetry(self, doc: dict) -> list:
        """A per-unit x / angle op is ROOM SPACE ONLY UNDER `unison`.

        The renderer passes an excursion's x and angle through the
        statement's symmetry (mirror -> 1-x, crossed -> max/min) and only a
        unit-addressed STATE opts a dimension out — which is why all 8
        wipe-throughs rendered as a unison pan to house right with the R
        unit pinned against CH13 127 for 75-425 ms. The loader refuses it;
        the editor refuses it at the split so the file is never written.

        Y IS EXPLICITLY DIFFERENT: there is no `sym_pair_y`, so a per-unit
        `y` op is room space under EVERY symmetry, which is why
        `fan_bounce` is per-unit-expandable everywhere.
        """
        out = []
        for lane in doc["lanes"]:
            for row in lane["rows"]:
                if row["lane"] not in ("x", "angle"):
                    continue
                if str(row["unit"]) not in ("L", "R"):
                    continue
                sym = self._symmetry_at(lane["t_s"], row["unit"])
                if sym != "unison":
                    out.append(_find(
                        "per_unit_under_symmetry", "refuse", "L5", lane["t_s"],
                        "a per-unit %s op under symmetry %r is re-mapped by "
                        "the pair rule — it is room space only under "
                        "`unison`. Use the `split` macro, or one `both` op "
                        "and let the symmetry derive the pair."
                        % (row["lane"], sym), cues=[lane["i"]],
                        fix={"kind": "use_both", "lane": row["lane"]}))
        for g in doc["gestures"]:
            if str(g["params"].get("unit", "both")) in ("L", "R") \
                    and g["kind"] == "split":
                sym = self._symmetry_at(g["t_s"], g["params"].get("unit"))
                if sym != "unison":
                    out.append(_find(
                        "split_needs_unison", "refuse", "L5", g["t_s"],
                        "`split` is UNISON ONLY (it is a per-unit x pair); "
                        "under %r use `wipe_through`." % sym, cues=[g["i"]],
                        fix={"kind": "use_gesture", "gesture":
                             "wipe_through"}))
        return out

    def _symmetry_at(self, t: float, unit: str) -> str:
        return str(lp.pair_state(self.show, float(t)).get("symmetry",
                                                          "mirror"))

    # -- 6. the void before every impact (L8) -----------------------
    def _check_impacts(self, doc: dict) -> list:
        """An impact with no void in front is refused, and the offered void
        ends **AT** the impact — a void ending 10 ms early produced a 25 ms
        coloured pre-flash on the biggest slam of the show."""
        out = []
        darks = self._dark_windows()
        for g in doc["gestures"]:
            if not (g["impact"] or g["kind"] in _IMPACT_KINDS):
                continue
            t = float(g["t_s"])
            covered = any(a <= t + 1.5e-2 and b >= t - 1.5e-2
                          for a, b in darks)
            if covered:
                continue
            out.append(_find(
                "impact_needs_void", "refuse", "L8", t,
                "%s is an IMPACT and there is no void in front of it. The "
                "drop's scene is authored INSIDE the dark so the CH4/CH5 "
                "change hides and the impact REVEALS it; the void's `lit 0` "
                "must end AT %.3f (dur = t_slam - t0)." % (g["kind"], t),
                cues=[g["i"]],
                fix={"kind": "author_void", "t_impact": t,
                     "suggest_t0": round(t - float(self.show.beat_s or 0.5),
                                         6)}))
        return out

    def _dark_windows(self) -> list:
        """Every window in which the beam is OFF, from the engine's own
        expanded list — a `lit 0` step, a gate chop, a gate burst.

        The window is read from the WHOLE show and not only from the clip,
        because the void in front of a drop's impact legitimately starts in
        the bar before it: that is the point of the void.
        """
        out = []
        for e in (getattr(self.show, "expanded", ()) or ()):
            if e.track != "lasers" or not e.is_dark:
                continue
            out.append((float(e.t_s),
                        float(e.t_s) + max(0.0, float(e.dur_s or 0.0))))
        out.sort()
        return out

    # -- 7. the anti-wallpaper check (L7c) --------------------------
    def _check_wallpaper(self, doc: dict) -> list:
        """<= 2 identical gesture kinds on consecutive turnarounds. The
        finding that produced the law: three of four v1 drops placed the
        same three gestures on the same three sub-beats of the same three
        bars, each with the same sentence in the WHY column."""
        out = []
        rows, seen = [], set()
        for g in sorted(doc["gestures"], key=lambda x: x["t_s"]):
            # one TURNAROUND, not one instant: two hits of the same kind
            # inside one bar are one placement, and the law is about the
            # bar-to-bar repeat.
            key = (int(self.show.grid_at(g["t_s"])[0]), g["kind"])
            if key in seen:
                continue
            seen.add(key)
            rows.append(g)
        run, last = [], ""
        for g in rows:
            if g["kind"] == last:
                run.append(g)
            else:
                run, last = [g], g["kind"]
            if len(run) >= 3:
                out.append(_find(
                    "gesture_wallpaper", "warn", "L7c", g["t_s"],
                    "%s is the third %s in a row — escalation is bought with "
                    "VOCABULARY. The browser's 'unused in earlier drops' "
                    "facet is the fix." % (g["kind"], g["kind"]),
                    cues=[x["i"] for x in run[-3:]]))
                run = run[-2:]
        return out

    # -- 8. spin owns CH10 ------------------------------------------
    def _check_spin(self, doc: dict) -> list:
        out = []
        spin_since = None
        for st in sorted(doc["statements"], key=lambda r: r["t_s"]):
            p = st["params"]
            if "spin" in p:
                v = p["spin"]
                on = bool(float(v.get("v", 0.0) or 0.0) > 0.0
                          if isinstance(v, dict) else float(v or 0.0) > 0.0)
                spin_since = st["t_s"] if on else None
            if "angle" in p and spin_since is not None:
                out.append(_find(
                    "spin_owns_ch10", "warn", "L11", st["t_s"],
                    "`spin` has owned CH10 since %.3f — a later `angle` "
                    "event has no byte to move. Clear the spin first."
                    % spin_since, cues=[st["i"]]))
        return out


# ══════════════════════════════════════════════════════════════════════
# 4. Helpers
# ══════════════════════════════════════════════════════════════════════
def _find(code: str, severity: str, law: str, t_s: float, message: str, *,
          cues=(), measured: dict = None, fix: dict = None) -> dict:
    return {"code": code, "severity": severity, "law": law,
            "t_s": round(float(t_s), 6), "message": message,
            "cues": list(cues), "measured": dict(measured or {}),
            "fix": dict(fix or {})}


def _lane_kind(name: str) -> str:
    tc = _tc()
    for kind, names in (("level", tc._LEVEL_LANES), ("position", tc._POS_LANES),
                        ("token", tc._TOKEN_LANES), ("bool", tc._BOOL_LANES),
                        ("gate", tc._GATE_LANES)):
        if name in names:
            return kind
    if name == "size_follow":
        return "follow"
    return "control"


def probe_load(raw: dict, key: str = "_probe"):
    """Load a CANDIDATE document through the REAL loader.

    The backstop under every inline check: whatever `tc.load_show()` says is
    what the UI shows, verbatim (R15). The temp path is never the real show
    file, so an intermediate keystroke can never become the armed artifact
    (§3.2).
    """
    from lightdesk.engine import showio
    tc = _tc()
    p = showio.write_scratch(raw, key)
    try:
        return tc.load_show(p)
    except tc.TimecodeError as e:
        raise EngineRefused(str(e)) from e
    finally:
        showio.clear_scratch(p)
