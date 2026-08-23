"""
lightdesk/model/ — the in-memory document and the ONLY things that mutate it.

Nothing here imports `show.*` or `dmx.*`; every engine question goes through
`lightdesk.engine`. That boundary is what makes R3 checkable.
"""
from __future__ import annotations
