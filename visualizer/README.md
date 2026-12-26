# Visualizer

A 3D view of the ceiling strips, triangle and moving heads, driven by the same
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
1-4 change the viewpoint.

## On a Mac

Everything runs on a Mac too, except that a Mac can't record what it plays. Two ways round that:

- **Microphone, nothing to install:** play the music out loud and allow the terminal to use the microphone.
- **BlackHole, clean sound:** `brew install blackhole-2ch`, restart, then in Audio MIDI Setup make a
  Multi-Output Device of your speakers and BlackHole and choose it as the sound output. It is found by itself.

The show doesn't see what Spotify says it plays on a Mac; it recognises songs by ear.

## The room

`room.json` holds every size and position, in metres, measured from three photos.
Near the booth it should be good to about 10 cm. The back half and the right-hand
wall were not in the photos, so they are guesses. x points to the DJ's left from the
middle of the strips, y up, z from the booth to the back. Still to confirm on the rig:
strip direction (`first_led_at_dj_left`, `row_flip`), which triangle corner is LED 0
(the first of `corners`), and each mover's `forward_pan` (the pan value, 0 to 1, at
which it points straight out across the dance floor); the mid heads' is a guess.

## What it can't show

- Laser beams, or anything on the curved LED screen.
- WLED's own built-in effects, which run on the controller. Only streamed frames show.
- True brightness. LED and mover levels are balanced by eye; use Exposure.

## Files

`receiver.py` takes the packets in, `recording.py` saves shows (lossless PNG, 40 fps),
`show_runner.py` starts the lighting software safely, `server.py` serves the page.
In `web/`, `room.js` builds the room, `movers.js` turns DMX into beams, `light.js` works out light bouncing round
the room, `stage.js` draws it and `main.js` is the player.
Check with `python tests/test_visualizer.py`.
