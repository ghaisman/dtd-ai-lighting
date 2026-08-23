"""lightdesk.engine — the ONLY package that imports the shipped engine.

Boundary rule R3 (LIGHTDESK.md §2.4.2): nothing above this package may
re-implement a cap, a byte formula, an extent computation, a law threshold
or a timing floor. Every number crosses this line as the return value of a
call into `show/`, `dmx/`, `effects/`, `eval_show.py` or the wire harness.
"""
