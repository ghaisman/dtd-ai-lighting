"""
songbrain — the offline study of the library + the live timeline lock.

SONGBRAIN.md section 2 (offline, team S2) and section 3 (live, team S3).

The offline half turns every song in music/ into two artifacts that sit beside
the audio in its training_data session:

    training_data/<session>/songbrain.json      structure, drops, vibe, palette
    training_data/<session>/songbrain_curves.npz   float16 energy/band curves

plus one library-wide artifact each for the fingerprint index, the vibe
centroids and the per-song show plans. Everything is a pure function of
(audio, grid): re-running is the normal operation, and every stage is
idempotent and incremental keyed on `source_file`.

Modules
  fp        constellation fingerprinter (measured params — do not retune)
  match     index load + two-pass scoring + least-squares scale refine
  build_db  library index builder (content-hash song keys, params baked in)
  songlock  streaming identification/tracking state machine (live, S3)
  grids     beat-grid truth layer: cached beat_this + madmom sidecar referee
  analyze   per-song songbrain.json + curves
  vibe      genre clustering -> profile names
  plan      showplan.json compiler
  labels    high-confidence slams -> session labels['drop']
  ingest    the one CLI that chains all of the above

Absolute seconds in these artifacts are for human inspection and for the
offline jobs. The live Director must resolve every cue through the locked beat
grid (BEAT INDICES), because DJ playback warps the timeline by up to +-8%.
"""

__all__ = [
    "fp", "match", "build_db", "songlock", "grids", "analyze", "vibe",
    "plan", "labels", "ingest", "paths",
]

SCHEMA_VERSION = 1
