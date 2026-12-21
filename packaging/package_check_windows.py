"""Check of a Windows package (notes/framework/framework_plan.md, Section 38): the archive unpacked into a folder whose
path has spaces and letters beyond ASCII, its layout and licences, the launcher starting the engine and the gateway
with the pages beside them, and five runs that stop it, each of which must stop both programs as on their own
Ctrl+C (the engine prints "stopped", the gateway logs "gateway stopped") and end the launcher:

  1. Ctrl+C in the launcher's console;
  2. the console window closed;
  3. the gateway ended outright (Task Manager): the launcher stops the engine;
  4. Shut down in the pages' Settings (POST /shutdown): the engine and the gateway stop, and the launcher ends;
  5. with --ipv6 (IPv6 is opt-in): the page answers at http://[::1]:PORT/ as well as at 127.0.0.1 and the gateway
     names both addresses; then Shut down stops both programs.

A last run starts the launcher with its port held by another program (a plain listener on 127.0.0.1:PORT, which
completes a client's connection from its backlog): the gateway cannot listen and ends with exit code 1, the launcher
stops the engine as on Ctrl+C and ends with that code, and it names no page, since the socket on the port is not its
gateway's (framework_plan.md, Section 38.10). In the other runs it names the page once its gateway holds the port.

The launcher runs in a hidden console of its own, its output (and its programs', which share its handles) in a file.
It plays nothing; the engine opens the default devices in shared mode. No other engine may run. Each check prints its
value and reference.

    python packaging/package_check_windows.py <soundcardlab-...-windows-x64.zip> [--port 8899]
"""
import argparse
import ctypes
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from ctypes import wintypes
from pathlib import Path

FAILED = []


def check(name, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))
    if not ok:
        FAILED.append(name)


# The helper that sends a console event to the launcher's console: run as a separate process, it attaches to that
# console (a process can hold one console only), and either sends Ctrl+C to it or closes its window.
HELPER = r'''
import ctypes, sys, time
k = ctypes.WinDLL("kernel32", use_last_error=True)
u = ctypes.WinDLL("user32", use_last_error=True)
k.FreeConsole()
if not k.AttachConsole(int(sys.argv[1])):
    sys.exit(2)
if sys.argv[2] == "ctrl-c":
    k.SetConsoleCtrlHandler(None, True)  # this helper ignores the Ctrl+C it sends
    ok = k.GenerateConsoleCtrlEvent(0, 0)
else:
    k.GetConsoleWindow.restype = ctypes.c_void_p
    hwnd = k.GetConsoleWindow()
    ok = bool(hwnd) and u.PostMessageW(ctypes.c_void_p(hwnd), 0x0010, 0, 0)  # WM_CLOSE
time.sleep(0.5)
sys.exit(0 if ok else 3)
'''


def processes_named(name, under):
    """The ids of the running processes of this executable name whose path lies under the folder `under`."""
    # UTF-8 out of PowerShell too: it writes to a pipe in the console's code page, in which the ü of the unpacked
    # folder's name is not UTF-8 (byte 0x81 in code page 850), unless the console that runs this check is set to UTF-8
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
                          f"Get-Process -Name {name} -ErrorAction SilentlyContinue | "
                          "ForEach-Object { \"$($_.Id)`t$($_.Path)\" }"],
                         capture_output=True, text=True, encoding="utf-8").stdout
    ids = []
    for line in out.splitlines():
        pid, _, path = line.partition("\t")
        if path and Path(path).resolve().is_relative_to(Path(under).resolve()):
            ids.append(int(pid))
    return ids


def page_answers(port, host="127.0.0.1"):
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/", timeout=1) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except OSError:
        return None, ""


def shutdown(port):
    """Shut down in the pages' Settings: POST /shutdown with an empty JSON body; the HTTP status, or None."""
    req = urllib.request.Request(f"http://127.0.0.1:{port}/shutdown", data=b"{}", method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except OSError:
        return None


def start_launcher(exe, port, log_path, extra=()):
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0  # SW_HIDE: a console of its own, not shown
    log = open(log_path, "wb")
    # --local-only: the page on this computer, and no firewall question about the freshly unpacked gateway
    p = subprocess.Popen([str(exe), "--no-browser", "--shared", "--local-only", "--port", str(port), *extra],
                         stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=si)
    return p, log


def run_case(title, exe, root, port, log_path, how, extra=()):
    print(title)
    p, log = start_launcher(exe, port, log_path, extra)
    t0 = time.monotonic()
    status, body = None, ""
    while time.monotonic() - t0 < 15 and status is None and p.poll() is None:
        status, body = page_answers(port)
        if status is None:
            time.sleep(0.2)
    check("the page answers within 15 s (HTTP status)", status == 200, str(status))
    check("the page is the package's web/index.html", "<html" in body.lower() and len(body) > 200,
          f"{len(body)} characters")
    engines = processes_named("engine", root)
    gateways = processes_named("gateway", root)
    check("one engine runs from the package's bin", len(engines) == 1, str(engines))
    check("one gateway runs from the package's bin", len(gateways) == 1, str(gateways))
    if "--ipv6" in extra:  # IPv6 as well (gateway/src/listen_address.h): the page on ::1 too
        status6, _ = page_answers(port, "[::1]")
        check("with --ipv6 the page also answers at http://[::1]:PORT/ (HTTP status)", status6 == 200, str(status6))
    time.sleep(1.0)
    if how == "kill-gateway":
        for g in gateways:
            subprocess.run(["taskkill", "/PID", str(g), "/F"], capture_output=True)
    elif how == "shutdown":
        code = shutdown(port)
        check("Shut down in the pages' Settings, POST /shutdown, is answered (HTTP status)", code == 200, str(code))
    else:
        r = subprocess.run([sys.executable, "-c", HELPER, str(p.pid), how], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        # Closing the window also ends the helper, which shares that console: STATUS_CONTROL_C_EXIT (0xC000013A)
        delivered = r.returncode == 0 or (how == "close" and r.returncode == 0xC000013A)
        check(f"the {how} event was delivered (helper's exit code)", delivered, hex(r.returncode))
    try:
        p.wait(timeout=20)
        ended = True
    except subprocess.TimeoutExpired:
        ended = False
        p.kill()
    log.close()
    took = time.monotonic() - t0
    text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    check("the launcher ended within 20 s", ended, f"{took:.1f} s after its start")
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("no engine or gateway of the package is left running", not left, str(left))
    check("the engine stopped as on Ctrl+C (it printed 'stopped')",
          any(line.strip().endswith("stopped") and "gateway" not in line for line in text.splitlines()))
    if how != "kill-gateway":
        check("the gateway stopped as on Ctrl+C (it logged 'gateway stopped')", "gateway stopped" in text)
    else:
        check("the launcher said it stops the engine", "stopping the other program too" in text)
    if "--ipv6" in extra:
        line = f"open http://127.0.0.1:{port}/ or http://[::1]:{port}/ (this computer only)"
        check("the gateway names both addresses of the page", line in text, line)
    check("the launcher named the page once its gateway held the port (a Page: line)", "[launcher] Page:" in text)
    check("nothing was ended outright by the launcher", "it is ended" not in text)
    return text


def taken_port_case(title, exe, root, port, log_path):
    """The port held by another program, a plain listener on 127.0.0.1:PORT (Section 38.10)."""
    print(title)
    other = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    other.bind(("127.0.0.1", port))
    other.listen(8)
    try:
        p, log = start_launcher(exe, port, log_path)
        t0 = time.monotonic()
        try:
            p.wait(timeout=30)
            ended = True
        except subprocess.TimeoutExpired:
            ended = False
            p.kill()
        log.close()
        took = time.monotonic() - t0
    finally:
        other.close()
    text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    check("the launcher ended by itself within 30 s", ended, f"{took:.1f} s after its start")
    check("  with the gateway's exit code, 1", p.returncode == 1, str(p.returncode))
    check("  the gateway said it could not listen on the port", f"could not listen on 127.0.0.1:{port}" in text)
    check("  the launcher named no page, the socket on the port not being its gateway's (Page: lines)",
          "Page:" not in text, str(text.count("Page:")))
    check("  the engine stopped as on Ctrl+C (it printed 'stopped')",
          any(line.strip().endswith("stopped") and "gateway" not in line for line in text.splitlines()))
    check("  nothing was ended outright by the launcher", "it is ended" not in text)
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("  no engine or gateway of the package is left running", not left, str(left))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archive")
    ap.add_argument("--port", type=int, default=8899)
    a = ap.parse_args()
    if subprocess.run(["tasklist", "/FI", "IMAGENAME eq engine.exe"], capture_output=True,
                      text=True).stdout.count("engine.exe"):
        sys.exit("an engine runs already: stop it first")

    base = Path(tempfile.mkdtemp(prefix="scm-package-")) / "Paket prüfung ü"
    base.mkdir(parents=True)
    with zipfile.ZipFile(a.archive) as z:
        z.extractall(base)
    tops = [d for d in base.iterdir() if d.is_dir()]
    print("1. The archive's layout")
    check("the archive unpacks into one folder", len(tops) == 1, ", ".join(d.name for d in tops))
    root = tops[0]
    for rel in ("soundcardlab.exe", "bin/engine.exe", "bin/gateway.exe", "bin/recorder.exe", "bin/fft_wisdom.exe",
                "web/index.html",
                # the examples (framework_plan.md, Section 118)
                "examples/README.txt", "examples/rest_example.py", "examples/fra_script_bode.py",
                "examples/fra_script_lti.py", "examples/fra_loopback_e2x2.py",
                "README.txt", "VERSION", "licenses/README.txt", "licenses/HDF5-COPYING.txt",
                "licenses/CivetWeb-LICENSE.md", "licenses/SciPy-LICENSE.txt", "licenses/FFTW-COPYING.txt",
                "licenses/FFTW-COPYRIGHT.txt", "licenses/zlib-ng-LICENSE.md", "licenses/turbo-colormap-LICENSE.txt",
                # ASIO in the package (framework_plan.md, Sections 110.6 and 110.9, D1): its licences, the GPLv3's
                # text and the logo the Settings dialog shows
                "licenses/ASIO-SDK-LICENSE.txt", "licenses/ASIO-SDK-host-LICENSE.txt", "licenses/GPL-3.0.txt",
                "web/asio-compatible-logo.png"):
        check(f"{rel} is there", (root / rel).is_file())
    check("the program's own licence is there (licenses/soundcardlab-LICENSE.txt)",
          (root / "licenses" / "soundcardlab-LICENSE.txt").is_file())
    v = subprocess.run([str(root / "soundcardlab.exe"), "--version"], capture_output=True, text=True).stdout.strip()
    check("soundcardlab.exe --version names the package's version", v == (root / "VERSION").read_text().strip(), v)


    # fft_wisdom measures the FFT lengths this computer lacks before the launcher starts the engine (plan Section 98):
    # run here first, so that the cases' launcher finds them all (the first run on a computer takes about a minute)
    print("1b. fft_wisdom")
    w = subprocess.run([str(root / "bin" / "fft_wisdom.exe")], capture_output=True, text=True, timeout=600)
    print("   " + "\n   ".join(w.stdout.strip().splitlines()[-3:]))
    check("fft_wisdom ends with exit code 0", w.returncode == 0, str(w.returncode))
    w = subprocess.run([str(root / "bin" / "fft_wisdom.exe")], capture_output=True, text=True, timeout=60)
    check("fft_wisdom run again measures nothing (says every length is measured already)",
          w.returncode == 0 and "measured on this computer already" in w.stdout, w.stdout.strip()[-200:])

    log_dir = Path(tempfile.mkdtemp(prefix="scm-package-logs-"))
    run_case("2. Stopping by Ctrl+C", root / "soundcardlab.exe", root, a.port, log_dir / "ctrl-c.txt", "ctrl-c")
    run_case("3. Stopping by closing the window", root / "soundcardlab.exe", root, a.port, log_dir / "close.txt", "close")
    run_case("4. The gateway ended outright", root / "soundcardlab.exe", root, a.port, log_dir / "kill.txt",
             "kill-gateway")
    run_case("5. Shut down in Settings", root / "soundcardlab.exe", root, a.port, log_dir / "shutdown.txt",
             "shutdown")
    run_case("6. IPv6 as well (--ipv6), then Shut down in Settings", root / "soundcardlab.exe", root, a.port,
             log_dir / "ipv6.txt", "shutdown", ("--ipv6",))
    taken_port_case("7. The port held by another program", root / "soundcardlab.exe", root, a.port,
                    log_dir / "taken.txt")
    print(f"logs in {log_dir}")
    shutil.rmtree(base.parent, ignore_errors=True)
    print("all checks passed" if not FAILED else f"FAILED: {', '.join(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
