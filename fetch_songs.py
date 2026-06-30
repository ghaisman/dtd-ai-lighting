r"""
fetch_songs.py — song list (text file) → downloaded audio → training data.

Reads a text file with one song per line, downloads each with spotDL (Spotify
metadata + YouTube Music audio), then runs autolabel.py on the results so they
land in training_data/ as teacher-labeled sessions ready for train_model.py.

Song list format (see songs.example.txt):
    # comments and blank lines are ignored
    Daft Punk - One More Time
    Fred again.. - Delilah (pull me out of this)
    https://open.spotify.com/track/...        # Spotify URLs also work

Usage:
    python fetch_songs.py songs.txt                 # download + auto-label
    python fetch_songs.py songs.txt --no-label      # download only
    python fetch_songs.py songs.txt --check         # resolve matches, no download
    python fetch_songs.py songs.txt --format mp3    # smaller files (wav default)

Downloads go to music/ (config.MUSIC_DIR). Both steps are idempotent: spotDL
skips files that already exist, autolabel skips files already labeled — so
re-running after adding lines to the list only processes the new songs.

Requires ffmpeg (spotDL converts with it). If it's not on PATH the script
bootstraps a private copy via `spotdl --download-ffmpeg`.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import config as cfg

# Windows consoles/redirects default to cp1252; song filenames are UTF-8
# (artist names with any non-Latin-1 char crash bare print()). Force UTF-8.
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

AUDIO_EXTS = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".opus"}


def read_song_list(path: Path) -> list[str]:
    if not path.exists():
        sys.exit(f"Song list not found: {path}")
    songs = []
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.split("#", 1)[0].strip() if not raw.strip().startswith("http") \
            else raw.strip()
        # URLs may legitimately contain '#'; only strip comments on non-URLs.
        if line.startswith("http"):
            line = line.split()[0]
        if line:
            songs.append(line)
    return songs


def spotdl(args: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "spotdl", *args],
                          text=True, **kw)


def ensure_ffmpeg() -> list[str]:
    """Return extra spotdl args; bootstrap a private ffmpeg if none on PATH."""
    if shutil.which("ffmpeg"):
        return []
    print("ffmpeg not on PATH — downloading a private copy via spotDL...")
    spotdl(["--download-ffmpeg"], input="y\n", capture_output=True)
    return []          # spotdl auto-uses its downloaded copy


def snapshot(music_dir: Path) -> set[Path]:
    return {p for p in music_dir.rglob("*") if p.suffix.lower() in AUDIO_EXTS}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("songlist", help="text file, one song or Spotify URL per line")
    ap.add_argument("--music-dir", default=cfg.MUSIC_DIR)
    ap.add_argument("--format", default="wav", choices=["wav", "mp3", "flac"],
                    help="output format (wav default: decodes everywhere, "
                         "autolabel-proven; mp3 if disk space matters)")
    ap.add_argument("--no-label", action="store_true",
                    help="download only; skip the autolabel step")
    ap.add_argument("--check", action="store_true",
                    help="resolve each song to its source URL without downloading")
    args = ap.parse_args()

    songs = read_song_list(Path(args.songlist))
    if not songs:
        print("Song list is empty.")
        return 0
    print(f"{len(songs)} song(s) in {args.songlist}")

    if args.check:
        # `spotdl url` resolves Spotify metadata + the matched audio source
        # without downloading — a dry run for verifying the list.
        bad = 0
        for q in songs:
            r = spotdl(["url", q], capture_output=True)
            hit = next((ln for ln in (r.stdout or "").splitlines()
                        if ln.startswith("http")), None)
            print(f"  {'OK ' if hit else '??? '} {q}" + (f"\n        {hit}" if hit else ""))
            bad += hit is None
        print(f"\n{len(songs) - bad}/{len(songs)} resolved.")
        return 0 if bad == 0 else 1

    music_dir = Path(args.music_dir)
    music_dir.mkdir(parents=True, exist_ok=True)
    extra = ensure_ffmpeg()
    template = str(music_dir / "{artists} - {title}.{output-ext}")

    ok, failed = 0, []
    for i, q in enumerate(songs, 1):
        print(f"\n[{i}/{len(songs)}] {q}")
        before = snapshot(music_dir)
        r = spotdl(["download", q, "--output", template,
                    "--format", args.format, *extra])
        new = snapshot(music_dir) - before
        if new:
            for f in sorted(new):
                print(f"    -> {f.name}")
            ok += 1
        elif r.returncode == 0:
            # No new file but a clean exit usually means spotDL skipped an
            # existing download — count as fine.
            print("    (already downloaded)")
            ok += 1
        else:
            failed.append(q)
            print("    FAILED")

    print(f"\nDownloaded/present: {ok}/{len(songs)}")
    if failed:
        print("Failed:")
        for q in failed:
            print(f"  - {q}")

    if not args.no_label and ok:
        print("\nRunning the teacher pipeline (autolabel.py) on", music_dir, "...")
        rc = subprocess.run([sys.executable, "autolabel.py", str(music_dir)]).returncode
        if rc == 0:
            print("\nAll set. Next:  python train_model.py   then  python eval_engines.py")
        return rc
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
