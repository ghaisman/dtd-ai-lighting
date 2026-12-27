# Premade shows

A show made by hand for one song. It takes over by itself while that song plays, and gives the room back to the design
(`CHOREO` in config.py) when it ends, is paused or skipped. Drops, holds, faders and blackout on the desk work on top;
"Use Forge instead" on the dashboard leaves the song to the design.

How it knows the song: the music app says so (Spotify on Windows and on a Mac), or the song tracker recognises it by ear
from the library (line-in from a mixer). Title, artist and length have to fit, so remixes and edits are left alone.
What the app says is off by up to a second; the drums heard are laid over the drums on record, which gives the exact place.

    python -m choreo.songs list
    python -m choreo.songs render pop_off         for the visualizer's Recordings; also checks the limits
    python -m choreo.songs chart pop_off out.png  the show as one picture
    python -m choreo.songs contact pop_off out.png --from 40 --to 70      what the LED screen shows
    python tests/test_choreo_songs.py             limits of every show, and finding the place in the song

## Another song

    python -m choreo.songs.learn "rising tides"      then play it once in the Spotify app, from its beginning

It listens along (on a Mac to what the Mac plays, also on headphones), then takes the song apart into drums, bass, voice and everything
else, the drums into kick, snare, hats and toms, and measures each by itself. That takes a few minutes for each song (on a small Mac perhaps one and a half times
as long as the song) and wants 2 to 3 GB of memory: quit the browser meanwhile. Several songs in one go work too; it measures them after the last one.

- The first time it fetches what it needs for that, 800 MB, before it asks for the song. It is kept in `~/.cache/dtd-lighting`.
- `pip install -r requirements.txt` once more after an update, for the words. Without that everything else still works.
- What comes out is `learned/<song>.zip`, about 10 MB: drum hits, beats, loudness, pitch and width over time, and the words that are sung.
  Not the sound. The words are for you: only when each word begins and how long it lasts goes into this repository.
- If a step fails (no internet, too little memory), it says so and goes on without it. The recording stays in memory until it is done.
- `--mix` leaves the taking apart out: half a minute, but basses, voices and brass that sound together stay mixed up.

An audio file works too: `python -m choreo.songs.learn song.wav`. `python -m choreo.songs.understand` turns the zip into `data/<name>.json`, with what
a person found (parts, tempo changes) from `data/hand/<name>.json`; the show itself is then made by hand. Zips from before still work, with fewer kinds of notes:

| | in `lanes` | in `curves` (for `m.level("...")`) |
|---|---|---|
| every zip | kick, snare, wub, lead | sub, bass, mid, high, air (parts of the spectrum), pitch |
| taken apart | also hat, tom, vocal (syllables), word, stab (short loud chords and blasts) | also drums, kicks, snares, hats, bassline, voice, music (loudness of each by itself); bassline, voice and music also with .bright, .pitch and, from stereo, .wide; bassline.wobble |

`lengths` has the seconds each wub, vocal, lead, stab and word lasts, in the order of the lane; `phrases` where a voice is, `wobble` where the bass wobbles and how fast.

A show is `<name>.py` (its scenes, see show.py) and `data/<name>.json` (the notes of the song, see tune.py), made by convert.py
from a measured timeline in docs/shows. A show that draws on the LED screen itself says `SCREEN = True` (tools: choreo/screen.py); the others get a
picture made from their own ceiling and triangle. `SONG_SHOWS = False` in config.py turns all of them off.
