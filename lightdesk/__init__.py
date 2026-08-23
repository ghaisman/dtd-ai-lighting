"""
LIGHTDESK — the show authoring desk (docs/design/LIGHTDESK.md).

A local FastAPI app that opens a `docs/shows/<song>.timecode.json`, edits it
under the engine's own grammar, and writes it back BYTE-STABLY so the
shipped engine runs it unmodified. It is an authoring front end for a
shipped engine; it is not a second engine, and every number it displays is
a call into `show/timecode.py`, `dmx/*` or the wire harness.

    .venv\\Scripts\\python.exe -m lightdesk      -> http://127.0.0.1:8766

It never opens an Art-Net socket (§0.2 / R7). soundserver.py on 8765 stays
the one owner of universe 0; both processes run at once and normally should.
"""
from __future__ import annotations

__version__ = "1.0.0-m1"
