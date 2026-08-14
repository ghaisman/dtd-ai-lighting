"""apc — the Akai APC mini mk2 busking surface (BUSKING §1.11, annex RE).

One import boundary, four modules:

    ports.py    the six-method MIDI seam (the ONLY rtmidi importer) + fakes
    mapping.py  the FROZEN 8x8 semantic map, button/fader tables, gating
    leds.py     RE R5's state grammar -> wire bytes, shadow-diffed
    bridge.py   the 60 Hz loop and the thread Team A constructs

Wiring (soundserver make_app lifespan), exactly this signature:

    from apc import ApcBridgeThread
    apc = ApcBridgeThread(dispatch=dispatch_command, state=show_state, cfg=cfg)
    apc.start()                       # ... apc.stop() on shutdown
    # show_state()'s busk block: {..., **apc.view()}  -> midi_connected

The package is additive and fails soft: no rtmidi, no device, no Director,
APC_ENABLED=False — every one of those is a bridge that reports
midi_connected: false and changes nothing else about the show.
"""
from .bridge import ApcBridge, ApcBridgeThread
from .leds import LedSurface
from .mapping import (FADERS, PADS, TRACKS, StateView, note_pad, pad_note,
                      pad_spec)
from .ports import FakeClock, FakeMidiPort, MidiPort, RtMidiPort

__all__ = ["ApcBridge", "ApcBridgeThread", "LedSurface", "MidiPort",
           "RtMidiPort", "FakeMidiPort", "FakeClock", "StateView",
           "pad_note", "note_pad", "pad_spec", "PADS", "TRACKS", "FADERS"]
