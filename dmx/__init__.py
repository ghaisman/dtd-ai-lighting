"""
dmx — Art-Net / DMX512 lighting for the moving-head + laser rig.

    artnet.py    ArtDMX packet builder + UDP link
    fixtures.py  MovingHead (12-ch beam) + patch/zone loading
    scenes.py    audio-reactive EDM scenes (a cue list) + registry
    show.py      DMXShow thread: runs the active scene, sends Art-Net

Runs inside soundserver alongside the LED effects, reading the same analyzed
AudioState. Scenes are triggered manually (cue list) and modulate from the
robust audio signals — build_intensity, section, band energy, the pulse
follower, and BeatClock only when confident — since beat extraction is weak.
"""
