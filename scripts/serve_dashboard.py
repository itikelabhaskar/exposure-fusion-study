"""Serve the dashboard so the browser never shows a stale page.

    uv run python scripts/serve_dashboard.py            # http://localhost:8010/dashboard/
    uv run python scripts/serve_dashboard.py --port 8020

Plain `python -m http.server` lets the browser cache HTML pages for a while, so after a
rebuild some pages show the old version until each is reloaded by hand. This server sends
`Cache-Control: no-cache` with every file: the browser asks again on every visit and gets a
quick "304 Not Modified" when nothing changed, so a rebuilt page always appears on the next
click and unchanged images still load from the cache.
"""

import argparse
import functools
import http.server
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "results"


class NoCache(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, format, *args):  # keep the terminal quiet; errors still print
        if args and str(args[1]).startswith(("4", "5")) and "favicon" not in str(args[0]):
            super().log_message(format, *args)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--port", type=int, default=8010)
    args = parser.parse_args()
    if not (ROOT / "dashboard" / "index.html").exists():
        raise SystemExit("no dashboard yet: run uv run python scripts/build_dashboard.py")
    handler = functools.partial(NoCache, directory=str(ROOT))
    with http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"Dashboard: http://localhost:{args.port}/dashboard/  (Ctrl+C to stop)")
        server.serve_forever()


if __name__ == "__main__":
    main()
