"""
songbrain.vibe — genre profile per song.

R3's verdict on the prototype classifier was blunt: it is BPM bands plus
spectral heuristics and it dumped 14 of 40 songs into 'other'. With sklearn
installed and full features cached for the whole library, the right move is to
CLUSTER the library and name the clusters, which separates melodic-house from
festival-EDM in a way hand-tuned BPM ranges cannot.

The output vocabulary is fixed by SONGBRAIN.md section 3 — it is what
show/profiles.py will key on:

    party_pop  house_melodic  dnb  dubstep_bass  big_room  tech_house  default

Design notes:

* THE CENTROID FILE IS MEANT TO BE HAND-EDITED. `fit` writes
  songbrain/vibe_centroids.json with a first-pass name per cluster derived from
  the cluster's own centre (BPM band, bass ratio, dynamics, vocal fraction) plus
  the exemplar songs nearest each centre. Auditing those exemplars and editing
  the `names` array is the "hand-checked centroid naming" step; `assign` only
  ever reads names from the file, so an edit needs no code change and no refit.
* FALLBACK IS 'default', NOT A GUESS. A song whose nearest centroid is further
  than `reject_dist` away gets 'default' — v2 behaviour, which is the whole
  fallback doctrine. A wrong profile changes trench depth, strobe budget and
  halftime clocks; 'default' is always safe.
* vocal_frac joins the feature set only when most of the library actually has a
  demucs vocals stem. Until then it is absent everywhere and would be a constant
  column (R3: the cheap mid/side proxy is not shippable).
* Per-song overrides in songbrain/vibe_overrides.json always win.

CLI:
    python -m songbrain.vibe fit --k 6      # cluster the library, name clusters
    python -m songbrain.vibe assign         # write vibe.profile into every song
    python -m songbrain.vibe show           # print the current centroid table
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Optional

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from songbrain import paths, analyze
else:
    from . import paths, analyze

PROFILES = ("party_pop", "house_melodic", "dnb", "dubstep_bass",
            "big_room", "tech_house", "default")

# Features that describe the SOUND, in a fixed order. mfcc_0 is overall
# loudness of a peak-normalised file — it carries no genre information and is
# deliberately excluded.
BASE_FEATURES = (
    "bpm", "centroid_hz", "rolloff_hz", "flatness",
    "bass_ratio", "sub_ratio", "hi_ratio", "mid_ratio", "lmid_ratio",
    "dynamics_db", "onset_rate", "drop_rate_per_min",
) + tuple(f"mfcc_{i}" for i in range(1, 13)) \
  + tuple(f"contrast_{i}" for i in range(7))

OPTIONAL_FEATURES = ("vocal_frac",)

K_DEFAULT = int(paths.cv("SONGBRAIN_VIBE_K", 6))
# How far from its nearest centroid a song may sit before it is called
# 'default' instead of guessed at. This is a MULTIPLE of the fitted clusters'
# own p90 radius, not an absolute distance: the feature count and the BPM
# weight both change the scale of the space, and a constant tuned in one
# fit silently rejects most of the library in the next (measured: an absolute
# 3.2 rejected 17 of 27 songs once the BPM weight widened the space).
REJECT_MULT = float(paths.cv("SONGBRAIN_VIBE_REJECT_MULT", 1.5))
REJECT_DIST = float(paths.cv("SONGBRAIN_VIBE_REJECT_DIST", 3.2))  # fallback only
VOCAL_MIN_COVERAGE = 0.5

# Tempo is the single strongest genre signal in dance music — the profile
# vocabulary is largely tempo families (dnb ~174, dubstep ~140, house ~124) —
# but standardized BPM is only 1 of ~32 columns and gets diluted by 12 MFCCs
# and 7 contrast bands. Measured on a 27-song fit without this weight, k-means
# put a 139 BPM Subtronics track in the same cluster as 120 BPM house. The
# weight is applied AFTER standardization and is stored in the centroid file,
# so `assign` reproduces the same space.
W_BPM = float(paths.cv("SONGBRAIN_VIBE_BPM_WEIGHT", 2.5))


# ── feature extraction ────────────────────────────────────────────────
def feature_keys(rows: list[dict]) -> list[str]:
    """BASE_FEATURES, plus vocal_frac only when the library actually has it."""
    keys = list(BASE_FEATURES)
    if rows:
        cov = np.mean([r.get("vocal_frac") is not None for r in rows])
        if cov >= VOCAL_MIN_COVERAGE:
            keys += list(OPTIONAL_FEATURES)
    return keys


def vector(feats: dict, keys: list[str]) -> Optional[np.ndarray]:
    v = []
    for k in keys:
        x = feats.get(k)
        if x is None or not np.isfinite(float(x)):
            return None
        v.append(float(x))
    return np.asarray(v, dtype=np.float64)


def weights_for(keys: list[str]) -> np.ndarray:
    """Per-feature weights applied after standardization (see W_BPM)."""
    return np.asarray([W_BPM if k == "bpm" else 1.0 for k in keys],
                      dtype=np.float64)


def collect(sessions=None) -> tuple[list, np.ndarray, list[str]]:
    """(sessions_with_features, feature_matrix, keys) over analyzed songs."""
    sessions = list(sessions if sessions is not None else paths.iter_sessions())
    rows, keep = [], []
    for s in sessions:
        sb = s.songbrain()
        if not sb:
            continue
        f = (sb.get("vibe") or {}).get("features") or {}
        if not f:
            continue
        rows.append(f)
        keep.append(s)
    keys = feature_keys(rows)
    X, ok = [], []
    for s, f in zip(keep, rows):
        v = vector(f, keys)
        if v is not None:
            X.append(v)
            ok.append(s)
    return ok, (np.vstack(X) if X else np.zeros((0, len(keys)))), keys


# ── first-pass cluster naming ─────────────────────────────────────────
def name_centroid(c: dict, med: dict | None = None) -> str:
    """Name a cluster from its centre, in original feature units.

    TEMPO-FIRST, and every secondary test is RELATIVE to the library's own
    median rather than an absolute threshold. That is not a stylistic choice —
    absolute thresholds carried over from the prototype were simply wrong about
    the scale: `bass_ratio` here is low-band power over total power, which runs
    0.50-0.76 across this library, so the prototype's `bass_ratio > 0.28`
    dubstep test passes for essentially every track and separates nothing.
    Comparing against the library median cannot make that mistake, and it needs
    no tuning as the library grows.

    Deliberately a short, readable ladder: this is a FIRST PASS whose whole job
    is to be easy to audit and override by editing `names` in the JSON.
    """
    med = med or {}
    bpm = c.get("bpm", 0.0)

    def hi_side(key: str, default: float) -> bool:
        return c.get(key, 0.0) >= med.get(key, default)

    if bpm >= 158.0:
        return "dnb"
    if bpm >= 132.0:
        return "dubstep_bass" if hi_side("bass_ratio", 0.6) else "big_room"
    if bpm >= 126.0:
        return "big_room" if hi_side("drop_rate_per_min", 0.9) else "tech_house"
    if bpm >= 118.0:
        if not hi_side("dynamics_db", 12.0) and not hi_side("drop_rate_per_min", 0.9):
            return "tech_house"
        return "house_melodic"
    if bpm >= 104.0:
        return "house_melodic"
    return "party_pop"


# ── fit ───────────────────────────────────────────────────────────────
def fit(sessions=None, k: int = K_DEFAULT, seed: int = 0,
        progress=print) -> dict:
    """Cluster the analyzed library and write the labeled centroid file."""
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler

    ss, X, keys = collect(sessions)
    if len(ss) < max(k * 3, 12):
        raise RuntimeError(f"only {len(ss)} analyzed song(s) — need at least "
                           f"{max(k * 3, 12)} to cluster; run analyze first")
    scaler = StandardScaler().fit(X)
    w = weights_for(keys)
    Z = scaler.transform(X) * w
    km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(Z)
    lab = km.labels_
    d = np.linalg.norm(Z - km.cluster_centers_[lab], axis=1)
    # Library medians in ORIGINAL units — the naming ladder compares against
    # these instead of against absolute constants it would have to guess.
    med = {kk: float(np.median(X[:, j])) for j, kk in enumerate(keys)}

    clusters = []
    for i in range(k):
        m = lab == i
        centre_orig = dict(zip(keys, scaler.inverse_transform(
            (km.cluster_centers_[i:i + 1] / w))[0]))
        order = np.argsort(np.where(m, d, np.inf))[:min(6, int(m.sum()))]
        clusters.append({
            "index": i,
            "name": name_centroid(centre_orig, med),
            "size": int(m.sum()),
            "radius_p90": round(float(np.percentile(d[m], 90)) if m.any() else 0.0, 3),
            "centre": {kk: round(float(vv), 5) for kk, vv in centre_orig.items()},
            "exemplars": [ss[j].name for j in order],
        })

    reject = float(np.percentile(d, 90) * REJECT_MULT) if len(d) else REJECT_DIST
    doc = {
        "schema_version": paths.SCHEMA_VERSION,
        "fitted_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "n_songs": len(ss), "k": k, "seed": seed,
        "reject_dist": round(reject, 4),
        "reject_mult": REJECT_MULT,
        "feature_keys": keys,
        "weights": [round(float(v), 4) for v in w],
        "medians": {kk: round(vv, 6) for kk, vv in med.items()},
        "mean": [round(float(v), 8) for v in scaler.mean_],
        "scale": [round(float(v), 8) for v in scaler.scale_],
        "centroids": [[round(float(v), 6) for v in row]
                      for row in km.cluster_centers_],
        "names": [c["name"] for c in clusters],
        "clusters": clusters,
        "note": ("EDIT the `names` array to re-label a cluster by hand; assign "
                 "reads names from here and never re-derives them."),
    }
    paths.write_json(paths.VIBE_CENTROIDS_PATH, doc)
    progress(f"vibe fit: {len(ss)} songs, k={k}, reject_dist {reject:.2f} "
             f"-> {paths.VIBE_CENTROIDS_PATH}")
    for c in clusters:
        progress(f"  [{c['index']}] {c['name']:<14} n={c['size']:<4} "
                 f"bpm={c['centre'].get('bpm', 0):6.1f} "
                 f"bass={c['centre'].get('bass_ratio', 0):.3f} "
                 f"dyn={c['centre'].get('dynamics_db', 0):5.1f} "
                 f"drops/min={c['centre'].get('drop_rate_per_min', 0):.2f}")
        progress(f"       e.g. {'; '.join(x[:34] for x in c['exemplars'][:3])}")
    return doc


# ── assign ────────────────────────────────────────────────────────────
class Centroids:
    """The fitted model, loaded from JSON — no sklearn needed to USE it."""

    def __init__(self, doc: dict):
        self.keys = list(doc["feature_keys"])
        self.mean = np.asarray(doc["mean"], dtype=np.float64)
        self.scale = np.asarray(doc["scale"], dtype=np.float64)
        self.centroids = np.asarray(doc["centroids"], dtype=np.float64)
        self.names = list(doc["names"])
        self.reject = float(doc.get("reject_dist", REJECT_DIST))
        # Must reproduce the fitted space exactly, weights included.
        self.weights = np.asarray(doc.get("weights") or [1.0] * len(self.keys),
                                  dtype=np.float64)

    def classify(self, feats: dict) -> tuple[str, float, float]:
        """(profile, confidence, distance). 'default' when nothing fits."""
        v = vector(feats, self.keys)
        if v is None:
            return "default", 0.0, float("inf")
        z = ((v - self.mean) / np.where(self.scale > 0, self.scale, 1.0)) \
            * self.weights
        d = np.linalg.norm(self.centroids - z, axis=1)
        i = int(np.argmin(d))
        best = float(d[i])
        if best > self.reject:
            return "default", 0.0, best
        rest = np.delete(d, i)
        runner = float(rest.min()) if rest.size else best * 2.0
        # Confidence blends "close to its own centre" with "clearly closer than
        # the next one" — a song sitting between two genres reads as unsure.
        near = float(np.clip(1.0 - best / self.reject, 0.0, 1.0))
        sep = float(np.clip((runner - best) / max(runner, 1e-6), 0.0, 1.0))
        name = self.names[i] if i < len(self.names) else "default"
        if name not in PROFILES:
            name = "default"
        return name, round(0.5 * near + 0.5 * sep, 3), best


def load_centroids() -> Optional[Centroids]:
    doc = paths.read_json(paths.VIBE_CENTROIDS_PATH)
    if not doc or not doc.get("centroids"):
        return None
    try:
        return Centroids(doc)
    except (KeyError, ValueError):
        return None


def overrides() -> dict:
    """{song_key or source_file or session name: profile} — hand rulings."""
    doc = paths.read_json(paths.VIBE_OVERRIDES_PATH) or {}
    return {str(k).lower(): v for k, v in doc.items()
            if isinstance(v, str) and v in PROFILES}


def profile_for(sb: dict, cen: Optional[Centroids], ovr: dict) -> tuple[str, str, float]:
    """(profile, source, confidence) for one songbrain doc."""
    for key in (sb.get("song_key"), sb.get("source_file"),
                Path(sb.get("source_file") or "").name, sb.get("name")):
        if key and str(key).lower() in ovr:
            return ovr[str(key).lower()], "override", 1.0
    if cen is None:
        return "default", "no-centroids", 0.0
    feats = (sb.get("vibe") or {}).get("features") or {}
    name, conf, _ = cen.classify(feats)
    return name, ("cluster" if name != "default" else "cluster-reject"), conf


def assign(sessions=None, progress=print) -> dict:
    """Write vibe.profile (+ palette family) into every analyzed songbrain.json."""
    cen = load_centroids()
    ovr = overrides()
    if cen is None:
        progress("vibe assign: no centroids file — every song falls back to "
                 "'default' (run `python -m songbrain.vibe fit` first)")
    sessions = list(sessions if sessions is not None else paths.iter_sessions())
    counts, n = {}, 0
    for s in sessions:
        sb = s.songbrain()
        if not sb:
            continue
        prof, src, conf = profile_for(sb, cen, ovr)
        vibe = sb.setdefault("vibe", {})
        vibe["profile"], vibe["source"], vibe["confidence"] = prof, src, conf
        fam = analyze.family_for(prof)
        primary = fam[0]
        secondary = fam[1] if len(fam) > 1 else fam[0]
        sb["palette"] = {"primary": primary, "secondary": secondary, "family": fam}
        for seg in sb.get("segments", []):
            seg["palette"] = (secondary
                              if seg.get("label") in ("intro", "breakdown", "outro")
                              else primary)
        paths.write_json(s.path(paths.SONGBRAIN_JSON), sb)
        counts[prof] = counts.get(prof, 0) + 1
        n += 1
    progress(f"vibe assign: {n} song(s) -> " +
             ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    return {"n": n, "counts": counts}


# ── CLI ───────────────────────────────────────────────────────────────
def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="genre profile clustering")
    ap.add_argument("cmd", choices=["fit", "assign", "show"], nargs="?",
                    default="assign")
    ap.add_argument("--k", type=int, default=K_DEFAULT)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)

    if args.cmd == "fit":
        try:
            fit(k=args.k, seed=args.seed)
        except RuntimeError as exc:
            print("vibe fit skipped:", exc)
            return 1
        assign()
        return 0
    if args.cmd == "show":
        doc = paths.read_json(paths.VIBE_CENTROIDS_PATH)
        if not doc:
            print("no centroid file at", paths.VIBE_CENTROIDS_PATH)
            return 1
        print(f"fitted {doc.get('fitted_at')} on {doc.get('n_songs')} songs, "
              f"k={doc.get('k')}, {len(doc.get('feature_keys', []))} features")
        for c in doc.get("clusters", []):
            print(f"  [{c['index']}] {c['name']:<14} n={c['size']:<4} "
                  f"bpm={c['centre'].get('bpm', 0):6.1f}")
            for e in c.get("exemplars", [])[:4]:
                print(f"        {e}")
        return 0
    assign()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
