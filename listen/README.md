# listen/ – how the show hears the music

| File | What it hears | Runs in |
|---|---|---|
| `beats.py`, `beat_line.py`, `beat_net.py` | tempo, beat, bar (a small neural network, no GPU) | its own process |
| `song.py`, `song_ear.py`, `song_library.py`, `song_titles.py` | which song of your library plays, where in it, how fast | its own process |
| `player.py` | what Spotify or another Windows player says it plays: a hint for the song tracker, and news of skips for the beat tracker | in the song process |
| `hits.py`, `levels.py` | kicks, snares, hats with strength; balanced bass, mid and treble | the sound thread |
| `sections.py` | builds, drops, breakdowns | the sound thread |

`service.py` feeds them all and puts their answers on one clock, `worker.py` runs the two
processes and restarts one that dies, `bridge.py` translates to the `AudioState` the
effects and the director read, and `types.py` is the vocabulary.

**On or off:** `LISTEN_ENGINE` in `config.py`: `"new"`, or `"old"` for the engine from before.
If a listener can't run, the old one takes its place by itself.

**Setup:** `pip install -r requirements.txt`. The song tracker uses the same index as
before (`songbrain/db.npz`). After adding songs to it, restart the sound server.

**Songs without setup:** `../know` learns every song that plays, and hands its spectral peaks to the song tracker, so
that it is recognised by ear the next time, without `music/` and without `db.npz`.

**Line-in:** the player news is only a hint. With a mixer on the line input everything
works from the sound alone.

## Try it on recordings

    python tests/test_listen_show.py
    python -m unittest tests.test_listen_beats tests.test_listen_song tests.test_listen_player tests.test_listen_reactive
    python -m listen.bench.beats CORPUS          # songs with known beats
    python -m listen.bench.songs CORPUS          # library songs played, skipped, pitched, mixed
    python -m listen.bench.reactive --help       # hits, levels, drops
    python -m visualizer render song.wav         # the whole show

Each bench file says what its CORPUS folder holds.

## The beat network

`models/beat_live.onnx` is "Beat This! Live" by the Institute of Computational Perception,
JKU Linz (<https://github.com/CPJKU/beat_this>), under the MIT licence in
`models/beat_live.LICENSE.txt`. `beat_export.py` rebuilds the file from their checkpoint.
