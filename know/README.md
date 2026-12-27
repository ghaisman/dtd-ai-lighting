# know/ – a song played once is known from then on

While the lights run, every song that plays is listened to from end to end. Afterwards the program works out, in the
background, where its beats and bars are, where it builds up, breaks down, stops for a moment and drops, and how big each drop is next to
the others. The next time the song plays, the automatic show (Forge and the others) has all that in front of it: it can build up *to*
the drop, go dark just before it and in every hole, give each drop its own colours and keep the biggest for the biggest.

There is nothing to set up. The desk says what is going on, under the name of the song:

| The desk says | It means |
|---|---|
| Learning this song | It plays for the first time. Let it play to its end. |
| Going through the last song | It is being worked out. That takes about half a minute to two minutes, longer when the computer is busy. |
| Known song, finding the place in it | A few seconds of sound are needed to know the exact place. |
| Known: 3 drops, next in 12 bars | The show knows what comes. |
| Learning the rest of this song | Only a part of it was heard before. |

In the desk's Setup is a button to forget the song that plays. `LEARN_SONGS = False` in `config.py` switches all of it off.

    python -m know                      all songs, and what is known of them
    python -m know show "ignition"      one song: drops, parts, holes
    python -m know learn "Artist - Title.wav"       from a file, without playing it
    python -m know forget "ignition"    it is learned anew when it plays again

## How it knows which song it is

- **Spotify** says title, artist, length and roughly the place. The sound itself then gives the exact place, after about three seconds,
  and keeps proving it. A remix or another version sounds different and is learned as a song of its own.
- **From a mixer (line-in, djay)** nobody says anything. Songs that were learned before are recognised by ear, also a few percent
  faster or slower. That takes about five to ten seconds, and what doesn't fit clearly, as in the middle of a long blend, is heard live as before.
- So for a party: play the songs once in Spotify beforehand while the lights program runs. In a mix without pauses nothing new is learned,
  since nobody can tell where one song ends. Songs with silence between them are, without a name.

When the DJ jumps, loops or blends in another song, the show notices within one to three seconds and goes back to hearing live.

## What is kept

Two small files a song, together about one megabyte, in the folder `known/`. Only measurements, never the sound: that stays in memory while the song plays,
and is gone when it has been measured. Songs measured with `python -m choreo.songs.learn` (`learned/*.zip`) are taken in by themselves.

The `.json` is made to be read, and to be corrected: change the seconds of a drop, take one out, add one, then write `"corrected": true`. Within
half a minute the program uses it, and nothing overwrites it. Parts are `intro`, `groove`, `break`, `build`, `drop` and `outro`.

## The files

| File | What it does |
|---|---|
| `knower.py` | keeps the sound of the song that plays, notices pauses, jumps and other songs, hands over what is to be learned |
| `tape.py`, `trace.py`, `place.py` | the last seconds of sound, how a recording goes in a few numbers, and where in it we are |
| `work.py`, `hear.py` | learning, in a process of its own that rests when the lights need the computer |
| `beats.py`, `moments.py`, `whole.py` | the song understood as a whole: beats and bars, drops, parts, holes |
| `book.py` | the folder with the songs |
| `story.py` | what the conductor (`choreo/score.py`) is told |
| `teach.py`, `judge.npz` | how the program learnt what a drop is, from songs in which they were marked by hand |

What comes next in Spotify's queue could be told with `Knower.next_song`; nothing does so yet.

    python tests/test_know.py
