"""Screenshots of the FRA and Impedance pages as served without a gateway, to look at the buttons Import... and Import
ZMA... in their rows (plan Section 169): frontend/web served on a random local port (/fra, /impedance and /static/),
headless Microsoft Edge at a desktop size, one PNG per page into OUT. No engine or gateway; the pages show their state
before a connection.

    python static_panels_shot.py REPOSITORY_ROOT OUT
"""
import functools
import http.server
import socket
import subprocess
import sys
import threading
from pathlib import Path

ROOT, OUT = Path(sys.argv[1]), Path(sys.argv[2])
WEB = ROOT / "frontend" / "web"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


class Handler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        path = path.split("?")[0]
        if path.startswith("/static/"):
            return str(WEB / path[len("/static/"):])
        return str(WEB / (path.strip("/") + ".html"))

    def log_message(self, *args):
        pass


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=str(WEB)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        for page in ("fra", "impedance"):
            png = OUT / f"{page}.png"
            subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--screenshot={png}",
                            "--window-size=1600,1300", f"--user-data-dir={OUT / 'edge-profile'}",
                            "--virtual-time-budget=4000", f"http://127.0.0.1:{port}/{page}"],
                           check=False, capture_output=True, timeout=120)
            print(page, png.exists() and png.stat().st_size)
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
