"""What happens when the gateway's port is already taken (Windows): the package unpacked to a temporary folder, a plain
listening socket on 127.0.0.1:PORT standing for the other program (it accepts no connection, so the operating system
completes a client's connect from its backlog, as it does for a busy server), then

  A. the gateway alone with --local-only --port PORT: its message and exit code;
  B. the launcher with --no-browser --local-only --port PORT and the engine opening only the default input, in shared
     mode (--engine-arg --no-render --engine-arg --capture-shared; the engine needs one stream at least), in a hidden
     console of its own as packaging/package_check_windows.py runs it (a Ctrl+C the launcher sends reaches only that
     console): its lines, its exit code, how long it took, whether it said "Page:", whether the engine stopped as on
     Ctrl+C, and whether anything was left running or ended outright.

Nothing is played; the input is shared, so other programs keep using it. Each check prints ok or FAIL, its name and
value.

    python port_taken_check.py <soundcardlab-...-windows-x64.zip> [--port 8933]
"""
import argparse
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

FAILED = []


def check(name, ok, value):
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: {value}")
    if not ok:
        FAILED.append(name)


def running_under(folder, name):
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
                          f"Get-Process -Name {name} -ErrorAction SilentlyContinue | "
                          "ForEach-Object { \"$($_.Id)`t$($_.Path)\" }"],
                         capture_output=True, text=True, encoding="utf-8").stdout
    return [int(l.split("\t")[0]) for l in out.splitlines()
            if "\t" in l and Path(l.split("\t", 1)[1]).resolve().is_relative_to(folder.resolve())]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archive")
    ap.add_argument("--port", type=int, default=8933)
    a = ap.parse_args()
    if subprocess.run(["tasklist", "/FI", "IMAGENAME eq engine.exe"], capture_output=True, text=True).stdout.count("engine.exe"):
        sys.exit("an engine runs already: stop it first")
    base = Path(tempfile.mkdtemp(prefix="scm-port-taken-"))
    with zipfile.ZipFile(a.archive) as z:
        z.extractall(base)
    root = next(d for d in base.iterdir() if d.is_dir())
    print("package", root.name)

    other = socket.socket(socket.AF_INET, socket.SOCK_STREAM)  # the other program on the port
    other.bind(("127.0.0.1", a.port))
    other.listen(8)
    try:
        print(f"A. the gateway alone, 127.0.0.1:{a.port} taken")
        t0 = time.monotonic()
        r = subprocess.run([str(root / "bin" / "gateway.exe"), "--local-only", "--port", str(a.port)],
                           capture_output=True, timeout=60)
        out = (r.stdout + r.stderr).decode("utf-8", "replace")
        line = next((l for l in out.splitlines() if "could not listen" in l), "")
        check("the gateway ends by itself, exit code 1", r.returncode == 1, f"{r.returncode} after {time.monotonic() - t0:.1f} s")
        check("it says where it could not listen and why", f"127.0.0.1:{a.port}" in line and "cannot bind" in line,
              line.split("] ", 1)[-1].strip())
        check("  nothing of the package left running", not running_under(root, "gateway"), running_under(root, "gateway"))

        print(f"B. the launcher, 127.0.0.1:{a.port} taken, the engine on the default input in shared mode")
        log_path = base / "launcher.txt"
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0  # SW_HIDE
        with open(log_path, "wb") as log:
            t0 = time.monotonic()
            p = subprocess.Popen([str(root / "soundcardlab.exe"), "--no-browser", "--local-only", "--port", str(a.port),
                                  "--engine-arg", "--no-render", "--engine-arg", "--capture-shared"],
                                 stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=si)
            try:
                p.wait(timeout=40)
                ended = True
            except subprocess.TimeoutExpired:
                ended = False
                p.kill()
            took = time.monotonic() - t0
        text = log_path.read_text(encoding="utf-8", errors="replace")
        print("  the launcher's console:")
        for l in text.splitlines():
            print("    " + l)
        check("the launcher ends by itself", ended, f"after {took:.1f} s, exit code {p.returncode}")
        check("  with the gateway's exit code, 1", p.returncode == 1, p.returncode)
        check("  it names the gateway's stop and stops the engine", "The gateway has stopped (exit code 1); stopping the "
              "other program too." in text, "said" if "stopping the other program too" in text else "not said")
        check("  the engine stopped as on Ctrl+C (it printed 'stopped')",
              any(l.strip().endswith("stopped") and "gateway" not in l for l in text.splitlines()), "")
        check("  nothing was ended outright", "it is ended" not in text, "")
        left = running_under(root, "engine") + running_under(root, "gateway")
        check("  nothing of the package left running", not left, left)
        page = [l for l in text.splitlines() if "Page:" in l]
        print(f"  (the launcher said Page: {'yes: ' + page[0].strip() if page else 'no'})")
    finally:
        other.close()
        time.sleep(0.5)
        shutil.rmtree(base, ignore_errors=True)
    print("all checks passed" if not FAILED else f"FAILED: {', '.join(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
