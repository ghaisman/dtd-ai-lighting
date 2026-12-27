# choreo/ – what the lights do

The show is **Forge** (`CHOREO = "forge"` in `config.py`). The others are one setting, or one button in the
dashboard's effects list, away:

| Design | Idea |
|---|---|
| `tide` | waves roll over the crowd on the beat; the drop is the wave breaking |
| `forge` | a machine: blocks of light slam on and cool like hot metal |
| `duet` | triangle, ceiling and heads talk, copy, interrupt and shout |
| `orbit` | one huge shape turns above the crowd and tears open at the drop |

`CHOREO = "tide,forge,duet"` takes the ceiling, the triangle and the heads from different designs; the LED screen goes with
the ceiling, unless a fourth name says otherwise.
`""` is the old show. Authored shows, a manual mover scene, blackout and the masters always win.

    python -m visualizer --choreo forge                          live in 3D, on this PC's music
    python -m visualizer --choreo forge render song.wav          a song, saved
    python tests/test_choreo.py

## How it works

Every song is learned while it plays (`../know/README.md`). The first time the show hears drops when they come, and misses some. From the
second time on it has the whole song in front of it: it builds up to the drop, holds its breath just before it and in every hole, gives
each drop colours of its own and holds back in the smaller ones for the biggest. `LEARN_SONGS = False` in `config.py` turns that off.

`music.py` turns what listen/ hears into a beat that never stumbles, bars, hits and the time since and
until the drop. `score.py` conducts: mood, how much light fits, colours (`colors.py`), when a new phrase
starts, and when strobing is allowed (only in drops). When nobody recognised a drop but the bass comes back
all at once, the whole room answers with light and new colours, without strobe. When the song is known,
`m.story` says which part it is in, how long that lasts, how big the next drop is and when the music stops for a moment. A design in `designs/` draws the three surfaces from
those two and nothing else, which is why designs can be mixed. `room.py` knows where every light is and
applies the limits no design can get around: heads stay out of people's eyes, no strobe outside drops,
wheels turn in the dark. `live.py` plugs it all into soundserver.py.

**Before using the middle heads for real:** their pan and tilt in `config.py` (`MID_*`) and `forward_pan` in
`visualizer/room.json` are guesses. The eye protection is only as good as those numbers.

## The LED screen over the booth

512 x 64 pixels, drawn for the show that is on, never a video. Each design has its own pictures: Forge shows the work itself (blocks under
the hammer, a plate that breaks, sparks), Tide the sea from the side, Duet two voices, Orbit the shape above the crowd as a map. They follow
the same beat and colours as the ceiling and are often dark on purpose. When the music app or the song tracker knows the song, its name comes up once,
within its first 25 seconds.
A premade show without pictures of its own gets a companion (`screens/companion.py`): the ceiling and the triangle at this very moment, seen
through six different glasses, so its colours and rhythm are always the show's, and it is dark when the room is dark.

The dashboard has a fader and an off switch for it. `MATRIX_BRIGHTNESS` in `config.py` is its brightest. Whatever draws, the program doesn't let it
stay white for more than 0.3 seconds, or flash more than three times a second outside the moments where strobing is allowed.

For now the pictures go to the visualizer only. How they reach the real screen is still open; it will take the place of one small
function, `send` in `screens/output.py`. `MATRIX_IP = ""` means: don't draw it at all.

    python -m choreo.chart song.npz forge sheet.png --screen --from 20 --to 60          pictures one after the other, as they are and as seen from 4 m
    python -m choreo.chart song.npz forge sheet.png --screen --name "Title - Artist"    with the name at the beginning
    python -m choreo.songs contact pop_off sheet.png --from 40 --to 70                  the same for a premade show
    python tests/test_choreo_screen.py

`screen.py` holds the tools: letters whose width and weight can be anything in between, shapes, bending, echoes, noise, sparks, colour. Its
first lines say what works up there and what doesn't.

## Writing or changing a design

Listen to a song once, then draw it as often as you like, 20 times faster than real time:

    python -m choreo.trace song.wav song.npz --drops 54.2        --drops: known in advance, as for library songs
    python -m choreo.render song.npz forge --audio song.wav      saves it for the visualizer, and checks it
    python -m choreo.chart song.npz forge chart.png              the show as one picture

`design.py` describes what a design has to provide, `designs/plain.py` is the smallest one. A render with
`--song NAME` can be compared and mixed with other designs of the same song in the visualizer.
