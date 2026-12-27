# Visualizer

A 3D view of the ceiling strips, triangle, moving heads and the LED screen over the booth, driven by the same
packets the real lights get. The lighting software isn't modified: it is started
with its output addresses pointed at this PC, so nothing reaches the real rig.

    pip install -r requirements.txt
    python -m visualizer                    # live: play Spotify on this PC and watch
    python -m visualizer --view-only        # only look at saved shows
    python -m visualizer render song.wav    # save a song's show, to scrub through
    python -m visualizer --choreo tide      # with one of the new choreographies (see choreo/README.md)

Close the normal lighting software first; both use the same dashboard port.
The view opens at http://localhost:8767 and the usual dashboard at :8765.

Drag to look around, scroll to zoom. Space plays, the arrow keys skip 5 s,
1-5 change the viewpoint; 5 is close to the booth and the screen.

## Two versions of a show

Some songs have an older version of their premade show beside today's. To see which one is better, play the song in Spotify and:

- **V** gives the lights to the other version at once, at the same moment of the song. Once more goes back. The two are also
  buttons at the top right; they are only there when the song has more than one version.
- **P**, or the button Ghost, shows an idea for a new light: a Pepper's ghost on the booth, a clear pane that leans over an LED panel. So far only
  "Ignition" has pictures for it (choreo/songs/ignition_ghost.py). It exists only in this 3D room; switched off, everything is as it was.
- **C**, or the button Compare, shows both at the same time: two rooms side by side, over each other in a tall window. You look at
  them from the same place, so dragging and 1-5 move both.
- **S** changes between two rooms and one picture with a line in it: left of the line is one version, right of it the
  other. Drag the round handle.
- While you compare, V lets the two change places. The names say which is which; a click on a name chooses another
  version, or "Automatic": the show that songs without a premade one get.
- Notes are about both, until you click on a room (or on Notes beside its name): then they are about that one. Click again for both.
- C once more goes back to one room, the first of the two.

A song with only one version is compared with the automatic show. If nothing can be compared, it says why.
The version you leave on stays on for that song until you close the program; next time it is today's again. The left (or
upper) room is the one the lights get. The usual dashboard can switch versions too, with the button "Use first version" or V.

Saved shows of the same song are compared with the same keys. To save both versions of one, without music:

    python -m choreo.songs render ignition
    python -m choreo.songs render ignition --version first

The second room takes a little more of the computer, only while you compare. If it is short of time, the second room moves less smoothly first.

## Notes

While a show plays, live or saved, press **N**, type what you think and press Enter: the note keeps the moment
you pressed N. **G** says "great", **T** "too much" and **W** "wrong or late" in one key; the same are buttons at
the bottom right. The last button there opens the list. In a saved show a click on a time goes there, a click on a
text changes it. **Copy notes** puts them on the clipboard, to paste into a chat, with bar numbers for the songs
that have a premade show.

They are saved as text in the folder `notes`, one file per song, and stay on this computer (git leaves them out).
Live, the song's name comes from the lighting software. If it doesn't know the song, the note goes to the day's
own file with the time of day.

## On a Mac

It hears whatever the Mac plays, also on headphones (macOS 13 and newer). Try that first:

    python mac_audio.py test

macOS asks once for permission: System Settings > Privacy & Security > Screen & System Audio Recording, switch on
your terminal app, then quit and reopen it. macOS files the sound of other apps under screen recording; nothing
is recorded or saved.

- **Bluetooth headphones** play late, so the lights seem early. Move Delay in the viewer's Settings, about 0.2 s.
- **Older macOS:** it uses the microphone, or BlackHole (`brew install blackhole-2ch`) if that is installed.
- **Premade shows** (choreo/songs) start by themselves when Spotify plays one of their songs. macOS asks once whether your
  terminal may control Spotify: allow it, or later in System Settings > Privacy & Security > Automation. It only reads
  the song and the position. Use the Spotify app, not the web player.

## The room

`room.json` holds every size and position, in metres, measured from three photos.
Near the booth it should be good to about 10 cm. The back half and the right-hand
wall were not in the photos, so they are guesses. x points to the DJ's left from the
middle of the strips, y up, z from the booth to the back. Still to confirm on the rig:
strip direction (`first_led_at_dj_left`, `row_flip`), which triangle corner is LED 0
(the first of `corners`), and each mover's `forward_pan` (the pan value, 0 to 1, at
which it points straight out across the dance floor); the mid heads' is a guess.

## What it can't show

- Laser beams.
- WLED's own built-in effects, which run on the controller. Only streamed frames show.
- True brightness. LED, screen and mover levels are balanced by eye; use Exposure.

## Files

`receiver.py` takes the packets in, `recording.py` saves shows (lossless PNG, 40 fps; the screen as WebP, which
loses a little), `notes.py` keeps the notes,
`show_runner.py` starts the lighting software safely, `second.py` draws the second version for comparing (it goes to the
visualizer only, never to a lamp), `server.py` serves the page.
In `web/`, `room.js` builds the room, `movers.js` turns DMX into beams, `light.js` works out light bouncing round
the room, `stage.js` draws it, `rooms.js` puts one or two of them in the window, `screen.js` the LED screen, and `main.js` is the player.
The screen's picture comes as DDP on port 4052: 512 x 64 pixels RGB, row by row from the crowd's top left.
Check with `python tests/test_visualizer.py`.
