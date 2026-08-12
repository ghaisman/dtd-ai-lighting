"""
songbrain.labels — turn detected slams into training labels, without ever
losing a human tap.

Two jobs, in this order:

1. MOVE HAND TAPS OUT OF THE WAY. The 15 existing hand drop labels are
   internally inconsistent (measured slam-minus-label sd 3.83 s; in one session
   three taps at 109.48/112.22/114.87 s all resolve to the SAME slam at
   118.92 s; one tap lands 1.93 s AFTER its slam). They mix crest-marking and
   slam-marking, so they cannot define the training target. They move to the
   top-level `hand_drop` key, which train_model.py already reads and holds out
   of training by construction — an eval-only sanity set.

2. WRITE THE AUTO SLAM LABELS. High-confidence detections only, as label frames
   into meta['labels']['drop'], with provenance teacher.drops =
   'auto/bass-slam-v1' and a full `drop_meta` sidecar carrying every tier so
   thresholds can be re-picked later WITHOUT re-running any audio.

NON-DESTRUCTIVE IS THE WHOLE POINT. autolabel --relabel once wiped overdubbed
drop labels on auto sessions because the teacher wrote drop:[] and the update
was wholesale; that is exactly the bug this module must not re-introduce. The
guards here:

  * a tap is classified as HUMAN unless this module itself wrote it, which is
    decided by looking the frame up in the session's own `drop_meta` — not by
    trusting a provenance string that a later overdub would silently invalidate;
  * hand_drop is a UNION with whatever is already there, never an overwrite;
  * `raw_events`, `labels['kick'|'hat'|'strobe']`, `label_strengths` and every
    other key are never touched;
  * --dry-run prints the exact diff and writes nothing.

CLI:
    python -m songbrain.labels --dry-run
    python -m songbrain.labels --match womp
    python -m songbrain.labels                  # commit
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from songbrain import paths
else:
    from . import paths

PROVENANCE = "auto/bass-slam-v1"
TIERS_TRAINED = ("high",)


def _auto_frames(meta: dict) -> set:
    """Frames THIS module wrote, from the session's own drop_meta sidecar."""
    out = set()
    for d in meta.get("drop_meta") or []:
        f = d.get("label_frame")
        if isinstance(f, int):
            out.add(f)
    return out


def plan_session(session: paths.Session) -> dict:
    """Compute the label change for one session without applying it."""
    meta = session.meta
    sb = session.songbrain()
    labels = meta.get("labels") or {}
    existing = [int(f) for f in (labels.get("drop") or [])]
    known_auto = _auto_frames(meta)

    # Anything in labels['drop'] that this module did not write is a human tap,
    # whatever the provenance string says. An overdub after an auto pass would
    # otherwise be misread as ours and destroyed.
    human = sorted(f for f in existing if f not in known_auto)
    hand_now = sorted(set(int(f) for f in (meta.get("hand_drop") or [])) | set(human))

    new_drops, new_meta = [], []
    if sb:
        for d in sb.get("drops") or []:
            frame = d.get("label_frame")
            if not isinstance(frame, int) or frame < 0:
                continue
            entry = {
                "label_frame": frame,
                "t": d.get("t"), "crest_t": d.get("crest_t"),
                "lead_s": d.get("lead_s"), "confidence": d.get("confidence"),
                "slam_db": d.get("slam_db"), "riser_db": d.get("riser_db"),
                "starve_db": d.get("starve_db"),
                "sustain_db": d.get("sustain_db"), "score": d.get("score"),
                "beat": d.get("beat"), "bar": d.get("bar"),
            }
            new_meta.append(entry)
            if d.get("confidence") in TIERS_TRAINED:
                new_drops.append(frame)
    new_drops = sorted(set(new_drops))

    hand_before = sorted(int(f) for f in (meta.get("hand_drop") or []))
    has_sb = bool(sb)
    # Two INDEPENDENT changes, and they must stay independent. Migrating hand
    # taps is safe and correct on any session; writing auto labels requires an
    # analysis. Gating the migration on the analysis (the obvious shape) would
    # strand all 15 taps forever, because they sit on collector sessions that
    # have no songbrain.json and never will.
    return {
        "sid": session.sid, "name": session.name,
        "has_songbrain": has_sb,
        "drop_before": existing, "drop_after": new_drops if has_sb else existing,
        "hand_moved": human, "hand_after": hand_now,
        "drop_meta": new_meta,
        "migrate": hand_now != hand_before,
        "write_auto": has_sb and (new_drops != existing
                                  or (meta.get("teacher") or {}).get("drops")
                                  != PROVENANCE),
    }


def apply_session(session: paths.Session, p: dict) -> None:
    """Apply a plan. Only ever writes the keys named here.

    `raw_events`, `labels['kick'|'hat'|'strobe']`, `label_strengths`, `beats`
    and everything else are never touched — the wholesale update is exactly the
    bug that once wiped overdubbed drop labels.
    """
    meta = session.meta
    labels = meta.setdefault("labels", {})

    if p["migrate"]:
        meta["hand_drop"] = list(p["hand_after"])
        meta["hand_drop_note"] = ("hand-tapped drop cues, moved out of "
                                  "labels['drop'] by songbrain.labels; "
                                  "eval-only, never trained on")
        # The taps are now safely in hand_drop, so they come out of the
        # training key. If there is no auto analysis to replace them, drop
        # simply goes empty — the labels are relocated, never deleted.
        labels["drop"] = [f for f in labels.get("drop", [])
                          if f not in set(p["hand_moved"])]

    if p["write_auto"]:
        labels["drop"] = list(p["drop_after"])
        meta["drop_meta"] = p["drop_meta"]
        teacher = meta.setdefault("teacher", {})
        teacher["drops"] = PROVENANCE
        teacher["drops_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    # Keep the two derived keys consistent with labels, exactly as
    # Library.update_labels does — the trainer masks its loss on them.
    meta["counts"] = {k: len(v) for k, v in labels.items()}
    meta["labeled_classes"] = [k for k, v in labels.items() if v]
    session.save_meta()


def run(sessions=None, dry_run: bool = False, progress=print) -> dict:
    sessions = list(sessions if sessions is not None else paths.iter_sessions(source=None))
    n_written = n_drops = n_hand = n_changed = 0
    tiers = {"high": 0, "medium": 0, "low": 0}
    for s in sessions:
        p = plan_session(s)
        for d in p["drop_meta"]:
            tiers[d.get("confidence", "low")] = tiers.get(d.get("confidence", "low"), 0) + 1
        if p["migrate"]:
            n_hand += len(p["hand_moved"])
            progress(f"  hand taps -> hand_drop: {len(p['hand_moved'])} in {s.name}")
        if not (p["migrate"] or p["write_auto"]):
            continue
        n_changed += 1
        if p["write_auto"]:
            n_drops += len(p["drop_after"])
        if not dry_run:
            apply_session(s, p)
            n_written += 1
        else:
            progress(f"  [dry] {s.name[:50]:<50} drop {len(p['drop_before'])} -> "
                     f"{len(p['drop_after'])}  hand_drop {len(p['hand_after'])}")
    progress(f"labels: {n_changed} session(s) changed"
             f"{' (dry run, nothing written)' if dry_run else f', {n_written} written'}"
             f"; {n_drops} auto drop label(s) "
             f"(tiers high={tiers['high']} medium={tiers['medium']} low={tiers['low']}); "
             f"{n_hand} hand tap(s) moved to hand_drop")
    return {"changed": n_changed, "written": n_written, "drops": n_drops,
            "hand_moved": n_hand, "tiers": tiers}


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="slam labels -> training labels")
    ap.add_argument("--dry-run", action="store_true",
                    help="print the diff, write nothing")
    ap.add_argument("--match", default="")
    args = ap.parse_args(argv)
    sessions = list(paths.iter_sessions(source=None))
    if args.match:
        m = args.match.lower()
        sessions = [s for s in sessions if m in s.name.lower()]
    run(sessions, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
