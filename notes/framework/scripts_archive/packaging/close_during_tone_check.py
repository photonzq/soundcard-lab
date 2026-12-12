"""Closing the launcher's console window while a tone plays (framework_plan.md, Section 38.2): the engine must still
stop as on Ctrl+C, ramping the tone down, within Windows' time-out for the close event (about 5 s). The packaged
launcher runs from the archive given, in a hidden console of its own, its output in a file; a tone at -40 dBFS, 1 kHz,
is switched on through the gateway's WebSocket and confirmed by the engine's log, then the window is closed (WM_CLOSE
to the console window, from a helper that attaches to that console). Prints each check's value. No other engine may
run.

    python close_during_tone_check.py <soundcardlab-...-windows-x64.zip> [--port 8898]
"""
import argparse
import asyncio
import json
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import aiohttp

HELPER = r'''
import ctypes, sys, time
k = ctypes.WinDLL("kernel32", use_last_error=True)
u = ctypes.WinDLL("user32", use_last_error=True)
k.FreeConsole()
if not k.AttachConsole(int(sys.argv[1])):
    sys.exit(2)
k.GetConsoleWindow.restype = ctypes.c_void_p
hwnd = k.GetConsoleWindow()
sys.exit(0 if hwnd and u.PostMessageW(ctypes.c_void_p(hwnd), 0x0010, 0, 0) else 3)
'''
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))
    if not ok:
        FAILED.append(name)


async def tone_on(port):
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(f"http://127.0.0.1:{port}/ws") as ws:
            await ws.send_str(json.dumps({"type": "tone", "on": True, "freq_hz": 1000.0, "dbfs": -40.0}))
            await asyncio.sleep(1.5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archive")
    ap.add_argument("--port", type=int, default=8898)
    a = ap.parse_args()
    if "engine.exe" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq engine.exe"], capture_output=True,
                                      text=True).stdout:
        sys.exit("an engine runs already: stop it first")
    base = Path(tempfile.mkdtemp(prefix="scm-close-"))
    with zipfile.ZipFile(a.archive) as z:
        z.extractall(base)
    root = next(d for d in base.iterdir() if d.is_dir())
    log_path = base / "launcher.txt"
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    log = open(log_path, "wb")
    p = subprocess.Popen([str(root / "soundcardlab.exe"), "--no-browser", "--shared", "--port", str(a.port)], stdout=log,
                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=si)
    t0 = time.monotonic()
    # the page answers before the gateway has found the engine: wait for the engine to see the gateway connect
    while time.monotonic() - t0 < 15 and "(gateway, pid" not in log_path.read_text(encoding="utf-8", errors="replace"):
        time.sleep(0.2)
    time.sleep(1.0)
    asyncio.run(tone_on(a.port))
    t1 = time.monotonic()
    while time.monotonic() - t1 < 5 and "TONE_SET" not in log_path.read_text(encoding="utf-8", errors="replace"):
        time.sleep(0.2)
    time.sleep(1.0)  # the tone plays for a second before the window closes
    text = log_path.read_text(encoding="utf-8", errors="replace")
    check("the engine took the tone (cmd TONE_SET ... ok)",
          any("TONE_SET" in line and ": ok" in line for line in text.splitlines()))
    t_close = time.monotonic()
    r = subprocess.run([sys.executable, "-c", HELPER, str(p.pid)], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    check("the window was closed (helper's exit code; 0xc000013a: it was closed with it)",
          r.returncode in (0, 0xC000013A), hex(r.returncode))
    try:
        p.wait(timeout=20)
    except subprocess.TimeoutExpired:
        p.kill()
    took = time.monotonic() - t_close
    log.close()
    text = log_path.read_text(encoding="utf-8", errors="replace")
    check("the launcher ended within Windows' 5 s for the close event (s after the close)", took <= 5.0, f"{took:.2f}")
    check("the engine stopped as on Ctrl+C (it printed 'stopped')",
          any(line.strip() == "stopped" for line in text.splitlines()))
    check("the gateway stopped as on Ctrl+C (it logged 'gateway stopped')", "gateway stopped" in text)
    time.sleep(1.0)
    left = subprocess.run(["powershell", "-NoProfile", "-Command",
                           "Get-Process -Name engine,gateway -ErrorAction SilentlyContinue | ForEach-Object Path"],
                          capture_output=True, text=True).stdout.split()
    ours = [x for x in left if x and Path(x).resolve().is_relative_to(root.resolve())]
    check("no engine or gateway of the package is left running", not ours, str(ours))
    print("log:", log_path)
    print("all checks passed" if not FAILED else f"FAILED: {', '.join(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
