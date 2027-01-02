"""Live check of the zoom window's address (notes/framework/framework_plan.md, Section 99.17; interfaces.md, Section 40.5):
a gateway of its own, without an engine, on this computer only and a port of its own, serves the window's page
(frontend/web/zoomspectrum.html) at /zoom, with a demodulator in the address, and still at /static/zoomspectrum.html;
each answer is the page's file byte for byte, with the validator and no-cache of the other pages. A running engine is
refused: the gateway would attach to it.

    python frontend/checks/zoom_route_live_check.py

SCM_GATEWAY_BIN chooses the build (gateway_cmd.py). Each check prints ok or FAIL, its name, value, reference, error and
tolerance."""
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

CHECKS = Path(__file__).resolve().parent
sys.path.insert(0, str(CHECKS))
from gateway_cmd import gateway_data_dir, gateway_exe  # noqa: E402

WEB = CHECKS.parent / "web"
failed = 0
count = 0


def check(name, value, reference):
    global failed, count
    ok = value == reference
    count += 1
    if not ok:
        failed += 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value!r}, reference {reference!r}, error {0 if ok else 1}, "
          f"tolerance 0", flush=True)


def engine_running():
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq engine.exe"], capture_output=True, text=True).stdout
        return "engine.exe" in out.lower()
    return subprocess.run(["pgrep", "-x", "engine"], capture_output=True).returncode == 0


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def get(port, path):
    """(status, body, headers) of a GET, or (status, b"", {}) for an HTTP error."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, b"", {}


def main():
    if engine_running():
        print("An engine runs on this computer: the check's gateway would attach to it. Stop it first.")
        return 2
    port = free_port()
    # a data folder of this check's own, never the user's (framework_plan.md, Section 185.18)
    p = subprocess.Popen([str(gateway_exe()), "--local-only", "--no-mdns", "--port", str(port), "--data-dir",
                          str(gateway_data_dir()), "--web", str(WEB)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):  # until it answers, at most 10 s
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    break
            except OSError:
                time.sleep(0.1)
        page = (WEB / "zoomspectrum.html").read_bytes()
        print("the zoom window's address")
        for path in ["/zoom", "/zoom?demod=3", "/static/zoomspectrum.html"]:
            status, body, headers = get(port, path)
            check(f"{path}: status", status, 200)
            check(f"{path}: the window's page, byte for byte", body == page, True)
            check(f"{path}: no-cache with a validator", (headers.get("Cache-Control"), "ETag" in headers),
                  ("no-cache", True))
        status, _, _ = get(port, "/zoomx")
        check("/zoomx: not the window (the route is /zoom alone)", status, 404)
    finally:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/shutdown", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=5).read()
        except OSError:
            pass
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
    print(f"\n{count - failed} of {count} checks passed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
