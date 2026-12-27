# The listening desk

A show for a song is made by someone who can't hear it: an AI that sees pictures and reads text. This is its pair of ears.
It works from the measurements that `choreo.songs.learn` writes (never from a recording), and it checks the finished lights against the sound.

    python -m choreo.songs.desk story  ignition                    1. read this first: the song as a listener would tell it
    python -m choreo.songs.desk sounds ignition                    2. which sounds there are, and every place of each: give each voice its own light
    python -m choreo.songs.desk loops  ignition                    3. which bars repeat, and what is new or missing in the repeat
    python -m choreo.songs.desk loops  ignition --bar 64              one bar against the bar it repeats, as a picture
    python -m choreo.songs.desk look   ignition --bar 49 --bars 2  4. any moment, any zoom (--bars 0.5), as a picture
    python -m choreo.songs.desk look   ignition --bar 49 --text       the same in words and numbers, sixteenth by sixteenth
    python -m choreo.songs.desk check  ignition                    5. the finished show: what is heard and not seen, late lights, lights without a sound
    python -m choreo.songs.desk check  ignition --bar 57              sound above, light below

A song is named as in `choreo/songs/data`, by words of its title, or by the path of its zip; zips are looked for in `learned/` and in the
chat's uploads (`DESK_SONGS` adds folders). Pictures go where `--out` says, else to `~/.cache/dtd-desk/pictures`; each command prints the place.
The first look at a song takes 20 to 60 seconds, a show has to be drawn once too (up to a minute); after that everything answers in seconds.

**Places** are `bar:beat`, the first beat is 1 and a sixteenth is .25: `53:3.25` is `T.time(53, 3.25)` in a show. Hand tables in the older shows count beats from 0.

## How to read it

- **Pictures.** Bright is loud, up is high, left to right is time. A kick is a bright line that falls into the sub, a snare a tall line, a wobble stripes, a laser
  a slanted line, a held note a flat line. Black is silence, and silence is the best thing that can happen to a light show.
- **Voices and sounds.** A letter is a voice (`B`, the snare), the number a variant (`B2`, the same with another ring or note). The name is a guess; the numbers beside it are
  measured. Only places where the sound surely is are listed, so some are missing: look at the picture before a part is finished. Two sounds that always come together count as one,
  most of all in songs learned as one mix. Newer recordings have drums, bass, voice and the rest apart: then every one of them has its own sounds and its own row.
- **Energy and tension** are a digit per bar. Tension is high where something climbs or where the bass is held back.
- **Check.** "Answered" means that the light changes clearly between 40 ms before and 100 ms after a sound. Compare the number with the two behind it: the same show laid
  over the wrong seconds and over the wrong bars. If the second is nearly as high, the lights follow the beat and not the song. Nobody wants 100%: the list says what a
  listener would notice, a choreographer decides. Stillness of two beats and more is taken as meant and only mentioned. It judges what the show draws, not what slow heads make of it.

## How good it is

`python -m choreo.songs.desk truth` measures it on a made-up song of 15 instruments where every note is known:

- Of the places the catalogue lists, 96 to 98 of 100 are right when it has only the mix, 94 to 100 when the instruments are apart. Of kicks, basses and growls it finds nearly all, of
  snares three quarters, of quiet hats under loud things about half to two thirds.
- Starts are usually placed within 5 ms. Gliding lines: 3 or 4 of 5 found, no false ones.
- Every change planted in a repeat (a stab, a sung syllable, two lasers, another cymbal) is found.
- On Ignition, whose drums a person had read off the pictures: 93 of 100 places of the two main kick sounds and 98 of 100 of the main snare agree with him; of his kicks 78 of 100 are somewhere in the
  catalogue, of his snares 98.

The settings were chosen on that made-up song, so expect a little less on a real one.
It can't tell a voice from a synth in a mix, a slow riser made of noise is told as "brighter, louder" and not as a line, and it has no taste.
