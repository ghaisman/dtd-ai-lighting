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
    python tests/test_choreo_songs.py             limits of every show, and finding the place in the song

A show is `<name>.py` (its scenes, see show.py) and `data/<name>.json` (the notes of the song, see tune.py), made by convert.py
from a measured timeline in docs/shows. `SONG_SHOWS = False` in config.py turns all of them off.
