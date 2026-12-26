# choreo/ – what the lights do

The show is **Forge** (`CHOREO = "forge"` in `config.py`). The others are one setting, or one button in the
dashboard's effects list, away:

| Design | Idea |
|---|---|
| `tide` | waves roll over the crowd on the beat; the drop is the wave breaking |
| `forge` | a machine: blocks of light slam on and cool like hot metal |
| `duet` | triangle, ceiling and heads talk, copy, interrupt and shout |
| `orbit` | one huge shape turns above the crowd and tears open at the drop |

`CHOREO = "tide,forge,duet"` takes the ceiling, the triangle and the heads from different designs.
`""` is the old show. Authored shows, a manual mover scene, blackout and the masters always win.

    python -m visualizer --choreo forge                          live in 3D, on this PC's music
    python -m visualizer --choreo forge render song.wav          a song, saved
    python tests/test_choreo.py

## How it works

`music.py` turns what listen/ hears into a beat that never stumbles, bars, hits and the time since and
until the drop. `score.py` conducts: mood, how much light fits, colours (`colors.py`), when a new phrase
starts, and when strobing is allowed (only in drops). When nobody recognised a drop but the bass comes back
all at once, the whole room answers with light and new colours, without strobe. A design in `designs/` draws the three surfaces from
those two and nothing else, which is why designs can be mixed. `room.py` knows where every light is and
applies the limits no design can get around: heads stay out of people's eyes, no strobe outside drops,
wheels turn in the dark. `live.py` plugs it all into soundserver.py.

**Before using the middle heads for real:** their pan and tilt in `config.py` (`MID_*`) and `forward_pan` in
`visualizer/room.json` are guesses. The eye protection is only as good as those numbers.

## Writing or changing a design

Listen to a song once, then draw it as often as you like, 20 times faster than real time:

    python -m choreo.trace song.wav song.npz --drops 54.2        --drops: known in advance, as for library songs
    python -m choreo.render song.npz forge --audio song.wav      saves it for the visualizer, and checks it
    python -m choreo.chart song.npz forge chart.png              the show as one picture

`design.py` describes what a design has to provide, `designs/plain.py` is the smallest one. A render with
`--song NAME` can be compared and mixed with other designs of the same song in the visualizer.
