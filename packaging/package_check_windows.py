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

Then the port and the copies (framework_plan.md, Sections 38.10 and 148):

  7. the port held by another program (a plain listener on 127.0.0.1:PORT, which completes a client's connection from
     its backlog): the gateway passes over it and listens on PORT + 1, and the launcher names that page, its own
     gateway's; Shut down then stops both programs;
  8. both ports of --port-tries 2 held: the gateway cannot listen, says which ports were taken and ends with exit code
     1, the launcher stops the engine as on Ctrl+C, ends with that code and names no page;
  9. a second copy while the first runs: it serves instance 2, its engine writes the directory Local\\scm-engine-2,
     its gateway listens on PORT + 1, and each page's state names its own engine's process; Shut down on the second
     stops the second copy alone, then on the first the first;
 10. an engine started by hand: the launcher uses it as instance 1 and leaves it running when it stops.

In the other runs the launcher names the page once its gateway holds the port.

Before them, the FFT library and the measurement of FFTW's plans (framework_plan.md, Sections 98 and 178.6): the
library in bin/ answers fft.h's version of its functions, exports each of them and none of FFTW's own; the launcher
with --measure-fft measures what this computer lacks, and a second run measures nothing; and Ctrl+C while it measures
a long length, into a wisdom file of its own, ends it at once, the file kept whole.

The launcher runs in a hidden console of its own, its output (and its programs', which share its handles) in a file.
It plays nothing; the engine opens the default devices in shared mode. No other engine may run. Each check prints its
value and reference.

    python packaging/package_check_windows.py <soundcardlab-...-windows-x64.zip> [--port 8899]
"""
import argparse
import atexit
import ctypes
import json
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


# The FFT library's interface (framework_plan.md, Sections 178.5 and 178.6), as fft.h of the repository this check lies
# in declares it: the version of its functions (kFftInterfaceVersion) and their names (each declaration that starts
# with SCM_FFT_API).
FFT_H = Path(__file__).resolve().parent.parent / "engine" / "src" / "fft.h"

# Loads the library in a process of its own, so that this check's process does not keep it: prints its version, whether
# it measures, how many of the names given it exports, and how many of FFTW's own functions it exports.
LIBRARY_PROBE = r'''
import ctypes, sys
lib = ctypes.CDLL(sys.argv[1])
lib.fft_interface_version.restype = ctypes.c_uint32
lib.fft_backend_measures.restype = ctypes.c_bool
fftw = ("fftw_execute", "fftw_plan_dft_r2c_1d", "fftw_import_wisdom_from_file", "fftw_malloc")
print(lib.fft_interface_version(), int(lib.fft_backend_measures()), sum(hasattr(lib, n) for n in sys.argv[2:]),
      sum(hasattr(lib, n) for n in fftw))
'''


def fft_interface():
    """fft.h's kFftInterfaceVersion and the names of its functions."""
    import re
    text = FFT_H.read_text(encoding="utf-8")
    version = int(re.search(r"kFftInterfaceVersion = (\d+);", text).group(1))
    names = re.findall(r"^SCM_FFT_API [^(]*?\b(fft_\w+)\(", text, re.M)
    return version, names


def fft_library_case(library):
    """The FFT library in bin/ (framework_plan.md, Section 178.6): it answers fft.h's version of its functions, exports
    each of them, measures its plans (FFTW), and exports none of FFTW's own functions."""
    print("1b. The FFT library")
    version, names = fft_interface()
    r = subprocess.run([sys.executable, "-c", LIBRARY_PROBE, str(library), *names], capture_output=True, text=True)
    parts = r.stdout.split()
    ok = r.returncode == 0 and len(parts) == 4
    check(f"{library.name} loads and answers fft.h's version of its functions (fft_interface_version)",
          ok and int(parts[0]) == version, (r.stdout.strip() or r.stderr.strip()[-200:]) + f"; fft.h's {version}")
    check(f"it exports each of fft.h's {len(names)} functions", ok and int(parts[2]) == len(names),
          parts[2] if ok else "")
    check("it measures its plans (fft_backend_measures: FFTW)", ok and parts[1] == "1", parts[1] if ok else "")
    check("it exports none of FFTW's own functions (fftw_execute, fftw_plan_dft_r2c_1d, ...)",
          ok and parts[3] == "0", parts[3] if ok else "")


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


_HOME = None


def launcher_env():
    """This process's environment with a home folder (USERPROFILE) of the check's own, made once and removed at the
    end, so that the gateway the launcher starts keeps its data folder, soundcard-recordings in the home folder, apart
    from the user's and neither reads nor writes the user's settings (framework_plan.md, Section 185.18). The engine's
    files stay in %LOCALAPPDATA%."""
    global _HOME
    if _HOME is None:
        _HOME = Path(tempfile.mkdtemp(prefix="scm-package-home-"))
        atexit.register(shutil.rmtree, _HOME, ignore_errors=True)
    return dict(os.environ, USERPROFILE=str(_HOME))


def start_launcher(exe, port, log_path, extra=()):
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0  # SW_HIDE: a console of its own, not shown
    log = open(log_path, "wb")
    # --local-only: the page on this computer, and no firewall question about the freshly unpacked gateway
    p = subprocess.Popen([str(exe), "--no-browser", "--shared", "--local-only", "--port", str(port), *extra],
                         stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=launcher_env(),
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


def hold_port(port):
    """A plain listener on 127.0.0.1:port, as another program holding the port."""
    other = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    other.bind(("127.0.0.1", port))
    other.listen(8)
    return other


def page_line(log_path, wait=20):
    """The launcher's Page line in its log, once it is there (at most `wait` s), or ""."""
    t0 = time.monotonic()
    while time.monotonic() - t0 < wait:
        for line in Path(log_path).read_text(encoding="utf-8", errors="replace").splitlines():
            if "[launcher] Page:" in line:
                return line
        time.sleep(0.2)
    return ""


def engine_of_page(port):
    """The process number of the engine that the page's gateway attaches to (GET /api/v1/state), or None."""
    for _ in range(50):  # the gateway finds its engine a moment after it listens
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/state", timeout=2) as r:
                engine = json.loads(r.read().decode("utf-8")).get("engine") or {}
                if engine.get("pid"):
                    return int(engine["pid"])
        except (OSError, ValueError):
            pass
        time.sleep(0.2)
    return None


def wait_end(p, log, seconds):
    try:
        p.wait(timeout=seconds)
        ended = True
    except subprocess.TimeoutExpired:
        ended = False
        p.kill()
    log.close()
    return ended


def engine_stopped(text):
    return any(line.strip().endswith("stopped") and "gateway" not in line for line in text.splitlines())


def next_port_case(title, exe, root, port, log_path):
    """The port held by another program, a plain listener on 127.0.0.1:PORT: the next one is taken (Section 148.3)."""
    print(title)
    other = hold_port(port)
    try:
        p, log = start_launcher(exe, port, log_path)
        line = page_line(log_path)
        want = f"Page: http://127.0.0.1:{port + 1}/"
        check("the launcher named the page on the next port", want in line, line.strip() or "no Page line")
        status, _ = page_answers(port + 1)
        check("  the page answers there (HTTP status)", status == 200, str(status))
        check("  one engine and one gateway run from the package's bin",
              len(processes_named("engine", root)) == 1 and len(processes_named("gateway", root)) == 1)
        code = shutdown(port + 1)
        check("  Shut down there is answered (HTTP status)", code == 200, str(code))
        ended = wait_end(p, log, 20)
    finally:
        other.close()
    text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    check("  the launcher ended within 20 s", ended)
    check("  the gateway said the port was taken and the next is tried",
          f"port {port}: " in text and "the next port is tried" in text)
    check(f"  and that it listens on port {port + 1}", f"listening on port {port + 1}, the first free one from {port}"
          in text)
    check("  the engine stopped as on Ctrl+C (it printed 'stopped')", engine_stopped(text))
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("  no engine or gateway of the package is left running", not left, str(left))


def range_taken_case(title, exe, root, port, log_path):
    """Both ports of --port-tries 2 held: the end of Section 38.10, with the range named (Section 148.3)."""
    print(title)
    held = [hold_port(port), hold_port(port + 1)]
    try:
        p, log = start_launcher(exe, port, log_path, ("--port-tries", "2"))
        t0 = time.monotonic()
        ended = wait_end(p, log, 30)
        took = time.monotonic() - t0
    finally:
        for s in held:
            s.close()
    text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    check("the launcher ended by itself within 30 s", ended, f"{took:.1f} s after its start")
    check("  with the gateway's exit code, 1", p.returncode == 1, str(p.returncode))
    check("  the gateway named the range taken and --port",
          f"every port from {port} to {port + 1} is taken" in text and "--port" in text)
    check("  the launcher named no page (Page: lines)", "Page:" not in text, str(text.count("Page:")))
    check("  the engine stopped as on Ctrl+C (it printed 'stopped')", engine_stopped(text))
    check("  nothing was ended outright by the launcher", "it is ended" not in text)
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("  no engine or gateway of the package is left running", not left, str(left))


def second_copy_case(title, exe, root, port, log_dir):
    """A second copy while the first runs: instance 2 with its own engine and the next port (Section 148.4)."""
    print(title)
    p1, log1 = start_launcher(exe, port, log_dir / "copy1.txt")
    line1 = page_line(log_dir / "copy1.txt")
    check("the first copy named its page", f"Page: http://127.0.0.1:{port}/" in line1, line1.strip())
    p2, log2 = start_launcher(exe, port, log_dir / "copy2.txt")
    line2 = page_line(log_dir / "copy2.txt", wait=40)
    check("the second copy named its page on the next port, as instance 2",
          f"Page: http://127.0.0.1:{port + 1}/  (instance 2)" in line2, line2.strip() or "no Page line")
    engines = processes_named("engine", root)
    check("  two engines and two gateways run from the package's bin",
          len(engines) == 2 and len(processes_named("gateway", root)) == 2, str(engines))
    e1, e2 = engine_of_page(port), engine_of_page(port + 1)
    check("  each page's state names an engine of its own (GET /api/v1/state)",
          e1 is not None and e2 is not None and e1 != e2 and {e1, e2} == set(engines), f"{e1}, {e2}, {engines}")
    text2 = Path(log_dir / "copy2.txt").read_text(encoding="utf-8", errors="replace")
    check("  the second engine is instance 2 with its own directory",
          "instance 2" in text2 and "directory: Local\\scm-engine-2" in text2)
    code = shutdown(port + 1)
    check("  Shut down on the second page is answered (HTTP status)", code == 200, str(code))
    check("  the second copy ended within 20 s", wait_end(p2, log2, 20))
    status, _ = page_answers(port)
    check("  the first page still answers (HTTP status)", status == 200, str(status))
    left = processes_named("engine", root)
    check("  the first copy's engine alone still runs", left == [e1], f"{left}")
    code = shutdown(port)
    check("  Shut down on the first page is answered (HTTP status)", code == 200, str(code))
    check("  the first copy ended within 20 s", wait_end(p1, log1, 20))
    text1 = Path(log_dir / "copy1.txt").read_text(encoding="utf-8", errors="replace")
    text2 = Path(log_dir / "copy2.txt").read_text(encoding="utf-8", errors="replace")
    check("  both engines stopped as on Ctrl+C (each printed 'stopped')",
          engine_stopped(text1) and engine_stopped(text2))
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("  no engine or gateway of the package is left running", not left, str(left))


def hand_engine_case(title, exe, root, port, log_dir):
    """An engine started by hand: the launcher uses it as instance 1 and leaves it running (Section 148.7, 1c)."""
    print(title)
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    elog = open(log_dir / "hand-engine.txt", "wb")
    # Ctrl+C on for the engine, as in a console where someone types the command: a process that ignores Ctrl+C passes
    # that on to the programs it starts, as this check may have inherited it, and the launcher turns it on for its own
    # programs in the same way (launcher.cpp, SetConsoleCtrlHandler(nullptr, FALSE))
    ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
    eng = subprocess.Popen([str(root / "bin" / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=si)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 20 and "directory:" not in Path(log_dir / "hand-engine.txt").read_text(
            encoding="utf-8", errors="replace"):
        time.sleep(0.2)
    p, log = start_launcher(exe, port, log_dir / "hand-launcher.txt")
    line = page_line(log_dir / "hand-launcher.txt")
    check("the launcher named its page", f"Page: http://127.0.0.1:{port}/" in line, line.strip())
    check("  its page's state names the engine started by hand", engine_of_page(port) == eng.pid, str(eng.pid))
    r = subprocess.run([sys.executable, "-c", HELPER, str(p.pid), "ctrl-c"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    check("  Ctrl+C delivered to the launcher (helper's exit code)", r.returncode == 0, hex(r.returncode))
    check("  the launcher ended within 20 s", wait_end(p, log, 20))
    text = Path(log_dir / "hand-launcher.txt").read_text(encoding="utf-8", errors="replace")
    check("  it said it uses the engine started by hand",
          f"An engine started by hand already runs as instance 1 (process {eng.pid})" in text)
    check("  the engine started by hand still runs", eng.poll() is None)
    r = subprocess.run([sys.executable, "-c", HELPER, str(eng.pid), "ctrl-c"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        eng.wait(timeout=20)
    except subprocess.TimeoutExpired:
        eng.kill()
    elog.close()
    check("  then stopped by its own Ctrl+C (it printed 'stopped')",
          engine_stopped(Path(log_dir / "hand-engine.txt").read_text(encoding="utf-8", errors="replace")))
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("  no engine or gateway of the package is left running", not left, str(left))


def taken_instance_case(title, root, log_dir):
    """A second engine on an instance in use: it stops at its first step with exit code 3, and the first engine keeps
    running (framework_plan.md, Section 161, case A)."""
    print(title)
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    elog = open(log_dir / "taken-first.txt", "wb")
    ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)  # Ctrl+C on for the engine, as in hand_engine_case
    first = subprocess.Popen([str(root / "bin" / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,
                             stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=si)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 20 and "directory:" not in Path(log_dir / "taken-first.txt").read_text(
            encoding="utf-8", errors="replace"):
        time.sleep(0.2)
    second = subprocess.run([str(root / "bin" / "engine.exe"), "--capture-shared", "--render-shared"],
                            capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    (log_dir / "taken-second.txt").write_text(second.stdout + second.stderr, encoding="utf-8")
    check("a second engine on instance 1 ends with exit code 3", second.returncode == 3, str(second.returncode))
    check("  and says that its instance is in use", "is in use by another engine" in second.stdout,
          second.stdout.strip()[-160:])
    check("  the first engine still runs", first.poll() is None)
    r = subprocess.run([sys.executable, "-c", HELPER, str(first.pid), "ctrl-c"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        first.wait(timeout=20)
    except subprocess.TimeoutExpired:
        first.kill()
    elog.close()
    check("  the first engine then stopped by its Ctrl+C (it printed 'stopped')",
          engine_stopped(Path(log_dir / "taken-first.txt").read_text(encoding="utf-8", errors="replace")))
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("  no engine or gateway of the package is left running", not left, str(left))


def resource(module, name, kind):
    """A resource's bytes (FindResourceW, LoadResource, LockResource), or None when the module has none of that name."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.FindResourceW.restype = wintypes.HANDLE
    k32.FindResourceW.argtypes = (wintypes.HMODULE, wintypes.LPVOID, wintypes.LPVOID)
    k32.SizeofResource.restype = wintypes.DWORD
    k32.SizeofResource.argtypes = (wintypes.HMODULE, wintypes.HANDLE)
    k32.LoadResource.restype = wintypes.HANDLE
    k32.LoadResource.argtypes = (wintypes.HMODULE, wintypes.HANDLE)
    k32.LockResource.restype = ctypes.c_void_p
    k32.LockResource.argtypes = (wintypes.HANDLE,)
    found = k32.FindResourceW(module, ctypes.c_void_p(name), ctypes.c_void_p(kind))
    if not found:
        return None
    size = k32.SizeofResource(module, found)
    return ctypes.string_at(k32.LockResource(k32.LoadResource(module, found)), size)


def icon_case(root):
    """The programs' icons (framework_plan.md, Section 177): each program's icon group 1 (RT_GROUP_ICON) lists the
    sizes of its icon file in packaging/icons, and each of its images (RT_ICON) equals that file's; the FFT library
    scmfft.dll has none. The check reads the icon files of the repository it lies in."""
    import struct
    print("1a. The programs' icons")
    icons = Path(__file__).resolve().parent / "icons"
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.LoadLibraryExW.restype = wintypes.HMODULE
    k32.LoadLibraryExW.argtypes = (wintypes.LPCWSTR, wintypes.HANDLE, wintypes.DWORD)
    k32.FreeLibrary.argtypes = (wintypes.HMODULE,)
    datafile = 0x2 | 0x20   # LOAD_LIBRARY_AS_DATAFILE | LOAD_LIBRARY_AS_IMAGE_RESOURCE: nothing of it runs
    for exe, ico in (("soundcardlab.exe", "soundcardlab.ico"), ("bin/engine.exe", "engine.ico"),
                     ("bin/gateway.exe", "gateway.ico"), ("bin/recorder.exe", "recorder.ico"),
                     ("bin/scmfft.dll", None)):
        module = k32.LoadLibraryExW(str(root / exe), None, datafile)
        if not module:
            check(f"{exe} opens as a data file", False, f"error {ctypes.get_last_error()}")
            continue
        try:
            group = resource(module, 1, 14)                  # RT_GROUP_ICON
            if ico is None:
                check(f"{exe} has no icon", group is None)
                continue
            data = (icons / ico).read_bytes()
            count = struct.unpack_from("<H", data, 4)[0]
            images = []
            for i in range(count):
                w, h, _, _, _, _, size, offset = struct.unpack_from("<BBBBHHII", data, 6 + 16 * i)
                images.append(((w or 256, h or 256), data[offset:offset + size]))
            if group is None:
                check(f"{exe} carries an icon", False, "no icon group 1")
                continue
            n = struct.unpack_from("<H", group, 4)[0]
            same, sizes = n == count, []
            for i in range(n):
                w, h, _, _, _, _, size, rid = struct.unpack_from("<BBBBHHIH", group, 6 + 14 * i)
                sizes.append(w or 256)
                image = resource(module, rid, 3)             # RT_ICON
                same = same and i < count and image == images[i][1]
            check(f"{exe} carries {ico}: the same {count} images", same,
                  "sizes " + ", ".join(str(s) for s in sizes))
        finally:
            k32.FreeLibrary(module)


def measure_stop_case(exe, port, log_path):
    """Ctrl+C while the launcher measures the FFT plans (framework_plan.md, Section 178.6): with a wisdom file of its
    own that does not exist yet, the launcher measures from 16 points up; Ctrl+C half a second into 262144 points,
    which take some 5 s to measure on this project's computers, ends it within 2.5 s (the helper's own half second
    included), though FFTW's planner is inside that length, with exit code 0; the file holds the shorter lengths,
    whole (FFTW's text, its parentheses balanced). Nothing else is started."""
    print("1d. Ctrl+C while the FFT plans are measured")
    folder = Path(tempfile.mkdtemp(prefix="scm-wisdom-"))
    wisdom = folder / "fftw-wisdom.txt"
    p, log = start_launcher(exe, port, log_path,
                            ("--measure-fft", "--engine-arg", "--fftw-wisdom", "--engine-arg", str(wisdom)))
    t0 = time.monotonic()
    reached = False
    while time.monotonic() - t0 < 60 and p.poll() is None and not reached:
        reached = "measuring 262144 points" in Path(log_path).read_text(encoding="utf-8", errors="replace")
        time.sleep(0.1)
    check("the launcher reached 262144 points within 60 s", reached, f"{time.monotonic() - t0:.1f} s")
    time.sleep(0.5)
    t1 = time.monotonic()
    r = subprocess.run([sys.executable, "-c", HELPER, str(p.pid), "ctrl-c"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    check("the ctrl-c event was delivered (helper's exit code)", r.returncode == 0, hex(r.returncode))
    try:
        p.wait(timeout=10)
        ended = True
    except subprocess.TimeoutExpired:
        ended = False
        p.kill()
    took = time.monotonic() - t1
    log.close()
    text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    check("the launcher ended within 2.5 s of Ctrl+C, in the middle of a length", ended and took < 2.5,
          f"{took:.2f} s")
    check("its exit code is 0", ended and p.returncode == 0, str(p.returncode))
    check("it said that it stopped while measuring", "Stopped while the FFT plans were measured" in text)
    content = wisdom.read_text(encoding="utf-8", errors="replace") if wisdom.is_file() else ""
    check("the wisdom file holds what was measured, whole (FFTW's text, its parentheses balanced)",
          content.startswith("(fftw-") and content.count("(") == content.count(")") > 1, f"{len(content)} characters")
    left = processes_named("engine", Path(exe).parent) + processes_named("gateway", Path(exe).parent)
    check("no engine or gateway was started", not left, str(left))
    shutil.rmtree(folder, ignore_errors=True)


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
    for rel in ("soundcardlab.exe", "bin/engine.exe", "bin/gateway.exe", "bin/recorder.exe", "bin/scmfft.dll",
                "web/index.html",
                # the examples (framework_plan.md, Section 118)
                "examples/README.txt", "examples/rest_example.py", "examples/fra_script_bode.py",
                "examples/fra_script_lti.py", "examples/fra_loopback_e2x2.py", "examples/rest_fra_example.py",
                "examples/rest_fra_progress_example.py", "examples/rest_persist_example.py",
                "README.txt", "VERSION", "licenses/README.txt", "licenses/HDF5-COPYING.txt",
                "licenses/CivetWeb-LICENSE.md", "licenses/SciPy-LICENSE.txt", "licenses/FFTW-COPYING.txt",
                "licenses/FFTW-COPYRIGHT.txt", "licenses/zlib-ng-LICENSE.md", "licenses/turbo-colormap-LICENSE.txt",
                # ASIO in the package (framework_plan.md, Sections 110.6 and 110.9, D1): its licences, the GPLv3's
                # text and the logo the Settings dialog shows
                "licenses/ASIO-SDK-LICENSE.txt", "licenses/ASIO-SDK-host-LICENSE.txt", "licenses/GPL-3.0.txt",
                "web/asio-compatible-logo.png",
                # the same texts for the pages, ".md" named ".txt" (framework_plan.md, Section 166.8)
                "web/licenses/index.html", "web/licenses/README.txt", "web/licenses/CivetWeb-LICENSE.txt",
                "web/licenses/ASIO-SDK-LICENSE.txt"):
        check(f"{rel} is there", (root / rel).is_file())
    check("the program's own licence is there (licenses/soundcardlab-LICENSE.txt)",
          (root / "licenses" / "soundcardlab-LICENSE.txt").is_file())
    check("no lib/ folder: the FFT library's import library stays in the build", not (root / "lib").exists())
    v = subprocess.run([str(root / "soundcardlab.exe"), "--version"], capture_output=True, text=True).stdout.strip()
    check("soundcardlab.exe --version names the package's version", v == (root / "VERSION").read_text().strip(), v)
    icon_case(root)
    fft_library_case(root / "bin" / "scmfft.dll")

    # The launcher measures the FFT lengths this computer lacks before it starts the engine, with the library in bin/
    # (plan Sections 98 and 178.6): here first with --measure-fft, so that the cases' launcher finds them all (the
    # first run on a computer takes about a minute)
    print("1c. The FFT plans measured by the launcher")
    w = subprocess.run([str(root / "soundcardlab.exe"), "--measure-fft"], capture_output=True, text=True,
                       timeout=600)
    print("   " + "\n   ".join(w.stdout.strip().splitlines()[-3:]))
    check("soundcardlab.exe --measure-fft ends with exit code 0", w.returncode == 0, str(w.returncode))
    w = subprocess.run([str(root / "soundcardlab.exe"), "--measure-fft"], capture_output=True, text=True,
                       timeout=60)
    check("run again it measures nothing (says every length is measured already)",
          w.returncode == 0 and "measured on this computer already" in w.stdout, w.stdout.strip()[-200:])

    log_dir = Path(tempfile.mkdtemp(prefix="scm-package-logs-"))
    measure_stop_case(root / "soundcardlab.exe", a.port, log_dir / "measure-stop.txt")
    run_case("2. Stopping by Ctrl+C", root / "soundcardlab.exe", root, a.port, log_dir / "ctrl-c.txt", "ctrl-c")
    run_case("3. Stopping by closing the window", root / "soundcardlab.exe", root, a.port, log_dir / "close.txt", "close")
    run_case("4. The gateway ended outright", root / "soundcardlab.exe", root, a.port, log_dir / "kill.txt",
             "kill-gateway")
    run_case("5. Shut down in Settings", root / "soundcardlab.exe", root, a.port, log_dir / "shutdown.txt",
             "shutdown")
    run_case("6. IPv6 as well (--ipv6), then Shut down in Settings", root / "soundcardlab.exe", root, a.port,
             log_dir / "ipv6.txt", "shutdown", ("--ipv6",))
    next_port_case("7. The port held by another program: the next one", root / "soundcardlab.exe", root, a.port,
                   log_dir / "taken.txt")
    range_taken_case("8. Both ports of --port-tries 2 held", root / "soundcardlab.exe", root, a.port,
                     log_dir / "range-taken.txt")
    second_copy_case("9. A second copy while the first runs", root / "soundcardlab.exe", root, a.port, log_dir)
    hand_engine_case("10. An engine started by hand", root / "soundcardlab.exe", root, a.port, log_dir)
    taken_instance_case("11. A second engine on an instance in use", root, log_dir)
    print(f"logs in {log_dir}")
    shutil.rmtree(base.parent, ignore_errors=True)
    print("all checks passed" if not FAILED else f"FAILED: {', '.join(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
