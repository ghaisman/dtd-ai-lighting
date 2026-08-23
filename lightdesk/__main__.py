"""
python -m lightdesk — the one command (LIGHTDESK.md §2.2).

    .venv\\Scripts\\python.exe -m lightdesk
    .venv\\Scripts\\python.exe -m lightdesk --port 8767 --no-browser

Coexisting with soundserver.py is the DESIGNED state, not a compromise:
different port, no audio input device, no Art-Net socket, and the only
shared resource is the show file itself. Design on 8766, watch the room on
8765.
"""
from __future__ import annotations

import argparse
import os
import sys
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as cfg                                              # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m lightdesk",
                                 description="LIGHTDESK — the show "
                                             "authoring desk")
    ap.add_argument("--host", default=str(getattr(cfg, "LIGHTDESK_HOST",
                                                  "127.0.0.1")))
    ap.add_argument("--port", type=int,
                    default=int(getattr(cfg, "LIGHTDESK_PORT", 8766)))
    ap.add_argument("--open", dest="open_show", default="",
                    help="show key to open on boot (inzo_overthinker)")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--reload", action="store_true",
                    help="uvicorn autoreload (development only)")
    args = ap.parse_args(argv)

    from lightdesk.app import create_app, boot_report

    print(boot_report(args.host, args.port))
    if args.open_show:
        os.environ["LIGHTDESK_OPEN"] = args.open_show
    if not args.no_browser and not args.reload:
        try:
            webbrowser.open("http://%s:%d/" % (args.host, args.port))
        except Exception:                                 # noqa: BLE001
            pass
    import uvicorn
    if args.reload:
        uvicorn.run("lightdesk.app:create_app", factory=True, host=args.host,
                    port=args.port, reload=True, log_level="warning")
    else:
        uvicorn.run(create_app(), host=args.host, port=args.port,
                    log_level="warning")
    return 0


if __name__ == "__main__":                                # pragma: no cover
    raise SystemExit(main())
