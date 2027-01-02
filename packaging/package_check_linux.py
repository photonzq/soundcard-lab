"""Check of a Linux package (notes/framework/framework_plan.md, Section 38): the archive unpacked into a folder whose
path has spaces and letters beyond ASCII, its layout and licences, the launcher starting the engine and the gateway
with the pages beside them, and four runs that stop it, each of which must stop both programs as on their own
Ctrl+C (the engine prints "stopped", the gateway logs "gateway stopped") and end the launcher:

  1. Ctrl+C: SIGINT to the launcher's process group, as a terminal sends it to its foreground group;
  2. the terminal closed (SIGHUP to the launcher's process group, as when an SSH session ends): the launcher and both
     programs keep running and the page answers; then Shut down in the pages' Settings (POST /shutdown) stops them;
  3. the gateway ended outright (SIGKILL): the launcher stops the engine;
  4. with --ipv6 (IPv6 is opt-in): the page answers at http://[::1]:PORT/ as well as at 127.0.0.1 and the gateway
     names both addresses; then Shut down stops both programs.

Then the port and the copies (framework_plan.md, Sections 38.10 and 148):

  6. the port held by another program (a plain listener on 127.0.0.1:PORT, which completes a client's connection from
     its backlog): the gateway passes over it and listens on PORT + 1, and the launcher names that page, its own
     gateway's; Shut down then stops both programs;
  7. both ports of --port-tries 2 held: the gateway cannot listen, says which ports were taken and ends with exit code
     1, the launcher stops the engine as on Ctrl+C, ends with that code and names no page;
  8. a second copy while the first runs: it serves instance 2, its engine writes the directory /scm-<uid>-engine-2,
     its gateway listens on PORT + 1, and each page's state names its own engine's process; Shut down on the second
     stops the second copy alone, then on the first the first;
  9. an engine started by hand: the launcher uses it as instance 1 and leaves it running when it stops.

In the other runs the launcher names the page once its gateway holds the port.

Before them, the FFT library and the measurement of FFTW's plans (framework_plan.md, Sections 98 and 178.6): the
library in bin/ answers fft.h's version of its functions, exports each of them and none of FFTW's own; the launcher
with --measure-fft measures what this computer lacks, and a second run measures nothing; and Ctrl+C while it measures
a long length, into a wisdom file of its own, ends it at once, the file kept whole.

Three runs without --no-browser check that the page is opened only in a desktop session (framework_plan.md,
Section 141): a stand-in xdg-open first on PATH only writes its arguments to a file, so that no browser opens.
 10. a desktop session (WAYLAND_DISPLAY set): the stand-in gets the page's address;
 11. no desktop session (neither DISPLAY nor WAYLAND_DISPLAY): the stand-in is not called, and the launcher says why
     and gives the address;
 12. a desktop session but no xdg-open on PATH: the launcher says so and gives the address.
Each then ends with Shut down in the pages' Settings.

The launcher runs in a session of its own, its output (and its programs', which share its descriptors) in a file. It
plays nothing; the engine opens the shared device (--shared). No other engine may run. Each check prints its value.

    python3 packaging/package_check_linux.py <soundcardlab-...-linux-x86_64.tar.gz> [--port 8899]
"""
import argparse
import atexit
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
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
    # Linux: the library's dynamic symbols are fft.h's functions alone (and the linker's own markers), FFTW's and the
    # static C++ runtime's kept inside it (--exclude-libs, engine/CMakeLists.txt)
    if shutil.which("nm") is None:
        print("   (nm, of binutils, was not found: the library's exported names are not listed)")
    else:
        nm = subprocess.run(["nm", "-D", "--defined-only", str(library)], capture_output=True, text=True)
        exported = [line.split()[-1] for line in nm.stdout.splitlines() if line.strip()]
        markers = ("_init", "_fini", "_edata", "_end", "__bss_start")
        others = [n for n in exported if not n.startswith("fft_") and n not in markers]
        check("its exported names are fft.h's functions alone (nm -D)", nm.returncode == 0 and not others,
              ", ".join(others[:8]) if others else f"{len(exported)} names")


def check(name, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))
    if not ok:
        FAILED.append(name)


def processes_named(name, under):
    """The ids of the running processes of this executable name whose executable lies under the folder `under`."""
    ids = []
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            exe = Path(os.readlink(d / "exe"))
        except OSError:
            continue
        if exe.name == name and str(exe).startswith(str(Path(under).resolve())):
            ids.append(int(d.name))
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


def launcher_env(base=None):
    """The environment (base, else this process's) with a home folder (HOME) of the check's own, made once and removed
    at the end, so that the gateway the launcher starts keeps its data folder, soundcard-recordings in the home folder,
    apart from the user's and neither reads nor writes the user's settings (framework_plan.md, Section 185.18);
    XDG_CACHE_HOME keeps the engine's cache, the FFT plans' wisdom, where it was."""
    global _HOME
    if _HOME is None:
        _HOME = Path(tempfile.mkdtemp(prefix="scm-package-home-"))
        atexit.register(shutil.rmtree, _HOME, ignore_errors=True)
    env = dict(os.environ if base is None else base)
    env.setdefault("XDG_CACHE_HOME", str(Path.home() / ".cache"))
    env["HOME"] = str(_HOME)
    return env


def run_case(title, exe, root, port, log_path, how, extra=()):
    print(title)
    log = open(log_path, "wb")
    # --local-only: the page on this computer, and no firewall question about the freshly unpacked gateway
    p = subprocess.Popen([str(exe), "--no-browser", "--shared", "--local-only", "--port", str(port), *extra],
                         stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=launcher_env(),
                         start_new_session=True)
    t0 = time.monotonic()
    status, body = None, ""
    while time.monotonic() - t0 < 15 and status is None and p.poll() is None:
        status, body = page_answers(port)
        if status is None:
            time.sleep(0.2)
    check("the page answers within 15 s (HTTP status)", status == 200, str(status))
    check("the page is the package's web/index.html", "<html" in body.lower() and len(body) > 200,
          f"{len(body)} characters")
    engines, gateways = processes_named("engine", root), processes_named("gateway", root)
    check("one engine runs from the package's bin", len(engines) == 1, str(engines))
    check("one gateway runs from the package's bin", len(gateways) == 1, str(gateways))
    check("the programs run in process groups other than the launcher's",
          all(os.getpgid(q) != os.getpgid(p.pid) for q in engines + gateways))
    if "--ipv6" in extra:  # IPv6 as well (gateway/src/listen_address.h): the page on ::1 too
        status6, _ = page_answers(port, "[::1]")
        check("with --ipv6 the page also answers at http://[::1]:PORT/ (HTTP status)", status6 == 200, str(status6))
    time.sleep(1.0)
    if how == "ctrl-c":
        os.killpg(os.getpgid(p.pid), signal.SIGINT)
    elif how == "hangup":
        os.killpg(os.getpgid(p.pid), signal.SIGHUP)
        time.sleep(3.0)
        check("after the hang-up the launcher still runs", p.poll() is None)
        check("  and so do the engine and the gateway, the same processes",
              processes_named("engine", root) == engines and processes_named("gateway", root) == gateways)
        later, _ = page_answers(port)
        check("  and the page still answers (HTTP status)", later == 200, str(later))
        code = shutdown(port)
        check("Shut down in the pages' Settings, POST /shutdown, is answered (HTTP status)", code == 200, str(code))
    elif how == "shutdown":
        code = shutdown(port)
        check("Shut down in the pages' Settings, POST /shutdown, is answered (HTTP status)", code == 200, str(code))
    else:
        for g in gateways:
            os.kill(g, signal.SIGKILL)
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
    time.sleep(0.5)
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


def hold_port(port):
    """A plain listener on 127.0.0.1:port, as another program holding the port. The run before closed its page
    connections on this port only seconds ago, and Linux keeps them in TIME_WAIT for a minute, which refuses a plain
    bind (Errno 98). SO_REUSEADDR binds past TIME_WAIT, as the gateway itself does, and is still refused while another
    program listens on the port, so the port is held all the same."""
    other = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    other.bind(("127.0.0.1", port))
    other.listen(8)
    return other


def start_launcher(exe, port, log_path, extra=()):
    log = open(log_path, "wb")
    p = subprocess.Popen([str(exe), "--no-browser", "--shared", "--local-only", "--port", str(port), *extra],
                         stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=launcher_env(),
                         start_new_session=True)
    return p, log


def wait_end(p, log, seconds):
    try:
        p.wait(timeout=seconds)
        ended = True
    except subprocess.TimeoutExpired:
        ended = False
        os.killpg(os.getpgid(p.pid), signal.SIGKILL)
    log.close()
    return ended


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
    time.sleep(0.5)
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
    time.sleep(0.5)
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
          "instance 2" in text2 and f"directory: /scm-{os.getuid()}-engine-2" in text2)
    code = shutdown(port + 1)
    check("  Shut down on the second page is answered (HTTP status)", code == 200, str(code))
    check("  the second copy ended within 20 s", wait_end(p2, log2, 20))
    status, _ = page_answers(port)
    check("  the first page still answers (HTTP status)", status == 200, str(status))
    time.sleep(0.5)
    left = processes_named("engine", root)
    check("  the first copy's engine alone still runs", left == [e1], f"{left}")
    code = shutdown(port)
    check("  Shut down on the first page is answered (HTTP status)", code == 200, str(code))
    check("  the first copy ended within 20 s", wait_end(p1, log1, 20))
    text1 = Path(log_dir / "copy1.txt").read_text(encoding="utf-8", errors="replace")
    text2 = Path(log_dir / "copy2.txt").read_text(encoding="utf-8", errors="replace")
    check("  both engines stopped as on Ctrl+C (each printed 'stopped')",
          engine_stopped(text1) and engine_stopped(text2))
    time.sleep(0.5)
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("  no engine or gateway of the package is left running", not left, str(left))


def hand_engine_case(title, exe, root, port, log_dir):
    """An engine started by hand: the launcher uses it as instance 1 and leaves it running (Section 148.7, 1c)."""
    print(title)
    elog = open(log_dir / "hand-engine.txt", "wb")
    eng = subprocess.Popen([str(root / "bin" / "engine"), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 20 and "directory:" not in Path(log_dir / "hand-engine.txt").read_text(
            encoding="utf-8", errors="replace"):
        time.sleep(0.2)
    p, log = start_launcher(exe, port, log_dir / "hand-launcher.txt")
    line = page_line(log_dir / "hand-launcher.txt")
    check("the launcher named its page", f"Page: http://127.0.0.1:{port}/" in line, line.strip())
    check("  its page's state names the engine started by hand", engine_of_page(port) == eng.pid, str(eng.pid))
    os.killpg(os.getpgid(p.pid), signal.SIGINT)  # Ctrl+C in the launcher's terminal
    check("  the launcher ended within 20 s", wait_end(p, log, 20))
    text = Path(log_dir / "hand-launcher.txt").read_text(encoding="utf-8", errors="replace")
    check("  it said it uses the engine started by hand",
          f"An engine started by hand already runs as instance 1 (process {eng.pid})" in text)
    check("  the engine started by hand still runs", eng.poll() is None)
    eng.send_signal(signal.SIGINT)
    try:
        eng.wait(timeout=20)
    except subprocess.TimeoutExpired:
        eng.kill()
    elog.close()
    check("  then stopped by its own Ctrl+C (it printed 'stopped')",
          engine_stopped(Path(log_dir / "hand-engine.txt").read_text(encoding="utf-8", errors="replace")))
    time.sleep(0.5)
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("  no engine or gateway of the package is left running", not left, str(left))


def directory_pid(instance=1):
    """The process number that instance's directory names (interfaces.md, Section 3), or None."""
    name = f"/dev/shm/scm-{os.getuid()}-engine" + ("" if instance == 1 else f"-{instance}")
    try:
        data = Path(name).read_bytes()[:16]
    except OSError:
        return None
    return int.from_bytes(data[12:16], "little") if data[:8] == b"SCMDIR01" else None


def taken_instance_case(title, root, log_dir):
    """A second engine on an instance in use: it stops at its first step with exit code 3, and the first engine keeps
    its directory (framework_plan.md, Section 161, case A)."""
    print(title)
    elog = open(log_dir / "taken-first.txt", "wb")
    first = subprocess.Popen([str(root / "bin" / "engine"), "--capture-shared", "--render-shared"], stdout=elog,
                             stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 20 and "directory:" not in Path(log_dir / "taken-first.txt").read_text(
            encoding="utf-8", errors="replace"):
        time.sleep(0.2)
    second = subprocess.run([str(root / "bin" / "engine"), "--capture-shared", "--render-shared"],
                            capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
    (log_dir / "taken-second.txt").write_text(second.stdout + second.stderr, encoding="utf-8")
    check("a second engine on instance 1 ends with exit code 3", second.returncode == 3, str(second.returncode))
    check("  and says that its instance is in use", "is in use by another engine" in second.stdout,
          second.stdout.strip()[-160:])
    check("  the first engine still runs", first.poll() is None)
    check("  and the directory still names it", directory_pid(1) == first.pid, f"{directory_pid(1)}, {first.pid}")
    first.send_signal(signal.SIGINT)
    try:
        first.wait(timeout=20)
    except subprocess.TimeoutExpired:
        first.kill()
    elog.close()
    check("  the first engine then stopped by its Ctrl+C (it printed 'stopped')",
          engine_stopped(Path(log_dir / "taken-first.txt").read_text(encoding="utf-8", errors="replace")))
    time.sleep(0.5)
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("  no engine or gateway of the package is left running", not left, str(left))


def browser_case(title, exe, root, port, log_path, how):
    """The page opened only in a desktop session (framework_plan.md, Section 141): the launcher without --no-browser,
    a stand-in xdg-open first on PATH that only writes its arguments to a file. how: "desktop" (WAYLAND_DISPLAY set
    to a name no display listens on, which the stand-in never uses), "no-desktop" (neither variable set) or
    "no-xdg-open" (WAYLAND_DISPLAY set, and a PATH without xdg-open: the stand-in's folder, /usr/sbin and /sbin)."""
    print(title)
    stub_dir = Path(tempfile.mkdtemp(prefix="scm-xdg-open-"))
    record = stub_dir / "opened.txt"
    env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
    if how == "no-xdg-open":
        env["PATH"] = f"{stub_dir}:/usr/sbin:/sbin"
    else:
        stub = stub_dir / "xdg-open"
        stub.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$@\" > '{record}'\n")
        stub.chmod(0o755)
        env["PATH"] = f"{stub_dir}:{env.get('PATH', '/usr/bin:/bin')}"
    if how != "no-desktop":
        env["WAYLAND_DISPLAY"] = "scm-check-display"
    url = f"http://127.0.0.1:{port}/"
    log = open(log_path, "wb")
    p = subprocess.Popen([str(exe), "--shared", "--local-only", "--port", str(port)], env=launcher_env(env), stdout=log,
                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    t0 = time.monotonic()
    status = None
    while time.monotonic() - t0 < 15 and status is None and p.poll() is None:
        status, _ = page_answers(port)
        if status is None:
            time.sleep(0.2)
    check("the page answers within 15 s (HTTP status)", status == 200, str(status))
    named = False  # the launcher decides on the browser just before its Page line
    while time.monotonic() - t0 < 20 and not named:
        named = "[launcher] Page:" in Path(log_path).read_text(encoding="utf-8", errors="replace")
        if not named:
            time.sleep(0.2)
    check("  the launcher named the page (a Page: line)", named)
    t1 = time.monotonic()
    while how == "desktop" and not record.exists() and time.monotonic() - t1 < 3:
        time.sleep(0.1)
    if how != "desktop":
        time.sleep(1.5)  # time enough for a stand-in that should not run
    opened = record.read_text().strip() if record.exists() else None
    text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    no_desktop = f"No desktop session here (neither DISPLAY nor WAYLAND_DISPLAY is set): open {url} in a browser."
    no_xdg = f"xdg-open was not found (package xdg-utils), so the page is not opened: open {url} in a browser."
    if how == "desktop":
        check("  the launcher ran xdg-open with the page's address", opened == url, str(opened))
        check("  and printed neither line of a page left unopened",
              no_desktop not in text and "xdg-open was not found" not in text)
    elif how == "no-desktop":
        check("  the launcher ran no xdg-open (the stand-in was not called)", opened is None, str(opened))
        check("  it says why and gives the address", no_desktop in text, no_desktop)
    else:
        check("  it says xdg-open was not found and gives the address", no_xdg in text, no_xdg)
    code = shutdown(port)
    check("  Shut down in the pages' Settings, POST /shutdown, is answered (HTTP status)", code == 200, str(code))
    try:
        p.wait(timeout=20)
        ended = True
    except subprocess.TimeoutExpired:
        ended = False
        os.killpg(os.getpgid(p.pid), signal.SIGKILL)
    log.close()
    check("  the launcher ended within 20 s", ended, f"{time.monotonic() - t0:.1f} s after its start")
    time.sleep(0.5)
    left = processes_named("engine", root) + processes_named("gateway", root)
    check("  no engine or gateway of the package is left running", not left, str(left))
    shutil.rmtree(stub_dir, ignore_errors=True)


def desktop_exec(path):
    """A path as the Exec key of a desktop entry writes it: \\ " ` $ escaped by a backslash (the specification's quoting
    of arguments), then every backslash doubled (its escaping of string values), % written as %%."""
    quoted = "".join("\\" + c if c in '\\"`$' else c for c in path)
    return quoted.replace("\\", "\\\\").replace("%", "%%")


def menu_entry_case(root):
    """The menu entry (framework_plan.md, Section 177): install-desktop-entry.sh run with XDG_DATA_HOME set to a folder
    of its own writes the entry, whose Exec names this folder's launcher in double quotes (the folder's path holds a
    space and a letter beyond ASCII), and the icon equal to the package's; desktop-file-validate, where it is
    installed, finds nothing wrong with the entry; --remove takes both out."""
    print("1a. The application menu (install-desktop-entry.sh)")
    data = Path(tempfile.mkdtemp(prefix="scm-menu-"))
    env = dict(os.environ, XDG_DATA_HOME=str(data))
    r = subprocess.run([str(root / "install-desktop-entry.sh")], capture_output=True, text=True, env=env)
    check("the script ends with exit code 0", r.returncode == 0, (r.stderr or r.stdout).strip()[-200:])
    entry = data / "applications" / "soundcardlab.desktop"
    icon = data / "icons" / "hicolor" / "scalable" / "apps" / "soundcardlab.svg"
    text = entry.read_text(encoding="utf-8") if entry.is_file() else ""
    exe = str((root / "soundcardlab").resolve())
    want = 'Exec="' + desktop_exec(exe) + '"'
    got = next((line for line in text.splitlines() if line.startswith("Exec=")), "no Exec line")
    check("the entry starts this folder's launcher", got == want, got)
    for line in ("Icon=soundcardlab", "Terminal=true", "Type=Application"):
        check(f"the entry says {line}", line in text.splitlines())
    check("the icon is the package's share/soundcardlab.svg",
          icon.is_file() and icon.read_bytes() == (root / "share" / "soundcardlab.svg").read_bytes())
    if shutil.which("desktop-file-validate"):
        v = subprocess.run(["desktop-file-validate", str(entry)], capture_output=True, text=True)
        check("desktop-file-validate finds nothing wrong with the entry", v.returncode == 0 and not v.stdout.strip(),
              (v.stdout + v.stderr).strip() or "nothing printed")
    else:
        print("  (desktop-file-validate is not installed here: the entry is not validated; package "
              "desktop-file-utils)")
    r = subprocess.run([str(root / "install-desktop-entry.sh"), "--remove"], capture_output=True, text=True, env=env)
    check("--remove ends with exit code 0 and takes the entry and the icon out",
          r.returncode == 0 and not entry.exists() and not icon.exists(), (r.stderr or r.stdout).strip()[-200:])
    shutil.rmtree(data, ignore_errors=True)


def measure_stop_case(exe, port, log_path):
    """Ctrl+C while the launcher measures the FFT plans (framework_plan.md, Section 178.6): with a wisdom file of its
    own that does not exist yet, the launcher measures from 16 points up; SIGINT to its process group half a second
    into 262144 points, which take some 5 s to measure on this project's computers, ends it within 2 s, though FFTW's
    planner is inside that length, with exit code 0; the file holds the shorter lengths, whole (FFTW's text, its
    parentheses balanced). Nothing else is started."""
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
    os.killpg(os.getpgid(p.pid), signal.SIGINT)  # Ctrl+C in the launcher's terminal
    ended = wait_end(p, log, 10)
    took = time.monotonic() - t1
    text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    check("the launcher ended within 2 s of Ctrl+C, in the middle of a length", ended and took < 2.0, f"{took:.2f} s")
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
    if processes_named("engine", "/"):
        sys.exit("an engine runs already: stop it first")

    base = Path(tempfile.mkdtemp(prefix="scm-package-")) / "Paket prüfung ü"
    base.mkdir(parents=True)
    with tarfile.open(a.archive) as t:
        t.extractall(base)
    tops = [d for d in base.iterdir() if d.is_dir()]
    print("1. The archive's layout")
    check("the archive unpacks into one folder", len(tops) == 1, ", ".join(d.name for d in tops))
    root = tops[0]
    for rel in ("soundcardlab", "bin/engine", "bin/gateway", "bin/recorder", "bin/libscmfft.so", "web/index.html",
                # the examples (framework_plan.md, Section 118)
                "examples/README.txt", "examples/rest_example.py", "examples/fra_script_bode.py",
                "examples/fra_script_lti.py", "examples/fra_loopback_e2x2.py", "examples/rest_fra_example.py",
                "examples/rest_fra_progress_example.py", "examples/rest_persist_example.py",
                "README.txt", "VERSION",
                "licenses/README.txt", "licenses/HDF5-COPYING.txt", "licenses/CivetWeb-LICENSE.md",
                "licenses/SciPy-LICENSE.txt", "licenses/FFTW-COPYING.txt", "licenses/FFTW-COPYRIGHT.txt",
                "licenses/zlib-ng-LICENSE.md", "licenses/turbo-colormap-LICENSE.txt",
                # the same texts for the pages, ".md" named ".txt" (framework_plan.md, Section 166.8)
                "web/licenses/index.html", "web/licenses/README.txt", "web/licenses/CivetWeb-LICENSE.txt",
                # the menu entry's icon and script (framework_plan.md, Section 177)
                "share/soundcardlab.svg", "install-desktop-entry.sh"):
        check(f"{rel} is there", (root / rel).is_file())
    for rel in ("soundcardlab", "bin/engine", "bin/gateway", "bin/recorder"):
        check(f"{rel} is executable", os.access(root / rel, os.X_OK))
    check("install-desktop-entry.sh is executable", os.access(root / "install-desktop-entry.sh", os.X_OK))
    check("the program's own licence is there (licenses/soundcardlab-LICENSE.txt)",
          (root / "licenses" / "soundcardlab-LICENSE.txt").is_file())
    v = subprocess.run([str(root / "soundcardlab"), "--version"], capture_output=True, text=True).stdout.strip()
    check("soundcardlab --version names the package's version", v == (root / "VERSION").read_text().strip(), v)
    for rel in ("bin/engine", "bin/gateway", "bin/recorder", "bin/libscmfft.so", "soundcardlab"):
        deps = subprocess.run(["ldd", str(root / rel)], capture_output=True, text=True).stdout
        bad = [l.split()[0] for l in deps.splitlines() if "libstdc++" in l or "libhdf5" in l or "libz.so" in l]
        check(f"{rel} needs no libstdc++, HDF5 or zlib library on the system", not bad, ", ".join(bad))
    # the FFT library found beside the programs that link it, by their run path $ORIGIN (the root CMakeLists.txt)
    for rel in ("bin/engine", "bin/gateway"):
        deps = subprocess.run(["ldd", str(root / rel)], capture_output=True, text=True).stdout
        # "libscmfft.so => <path> (0x...)", the path whole, as the package's folder has spaces
        found = [l.split("=>", 1)[1].strip().rsplit(" (", 1)[0] for l in deps.splitlines() if "libscmfft.so =>" in l]
        check(f"{rel} takes the FFT library from bin/ beside it",
              len(found) == 1 and Path(found[0]).resolve() == (root / "bin" / "libscmfft.so").resolve(),
              ", ".join(found) or "not linked")
    menu_entry_case(root)
    fft_library_case(root / "bin" / "libscmfft.so")

    # The launcher measures the FFT lengths this computer lacks before it starts the engine, with the library in bin/
    # (plan Sections 98 and 178.6): here first with --measure-fft, so that the cases' launcher finds them all (the
    # first run on a computer takes about a minute)
    print("1c. The FFT plans measured by the launcher")
    w = subprocess.run([str(root / "soundcardlab"), "--measure-fft"], capture_output=True, text=True,
                       timeout=600)
    print("   " + "\n   ".join(w.stdout.strip().splitlines()[-3:]))
    check("soundcardlab --measure-fft ends with exit code 0", w.returncode == 0, str(w.returncode))
    w = subprocess.run([str(root / "soundcardlab"), "--measure-fft"], capture_output=True, text=True,
                       timeout=60)
    check("run again it measures nothing (says every length is measured already)",
          w.returncode == 0 and "measured on this computer already" in w.stdout, w.stdout.strip()[-200:])

    log_dir = Path(tempfile.mkdtemp(prefix="scm-package-logs-"))
    measure_stop_case(root / "soundcardlab", a.port, log_dir / "measure-stop.txt")
    run_case("2. Stopping by Ctrl+C", root / "soundcardlab", root, a.port, log_dir / "ctrl-c.txt", "ctrl-c")
    run_case("3. The terminal closed, then Shut down in Settings", root / "soundcardlab", root, a.port,
             log_dir / "hangup.txt", "hangup")
    run_case("4. The gateway ended outright", root / "soundcardlab", root, a.port, log_dir / "kill.txt", "kill-gateway")
    run_case("5. IPv6 as well (--ipv6), then Shut down in Settings", root / "soundcardlab", root, a.port,
             log_dir / "ipv6.txt", "shutdown", ("--ipv6",))
    next_port_case("6. The port held by another program: the next one", root / "soundcardlab", root, a.port,
                   log_dir / "taken.txt")
    range_taken_case("7. Both ports of --port-tries 2 held", root / "soundcardlab", root, a.port,
                     log_dir / "range-taken.txt")
    second_copy_case("8. A second copy while the first runs", root / "soundcardlab", root, a.port, log_dir)
    hand_engine_case("9. An engine started by hand", root / "soundcardlab", root, a.port, log_dir)
    browser_case("10. A desktop session (WAYLAND_DISPLAY set): the page opened through xdg-open",
                 root / "soundcardlab", root, a.port, log_dir / "browser-desktop.txt", "desktop")
    browser_case("11. No desktop session: no browser, the address printed", root / "soundcardlab", root, a.port,
                 log_dir / "browser-none.txt", "no-desktop")
    browser_case("12. A desktop session without xdg-open: the launcher says so", root / "soundcardlab", root, a.port,
                 log_dir / "browser-no-xdg-open.txt", "no-xdg-open")
    taken_instance_case("13. A second engine on an instance in use", root, log_dir)
    print(f"logs in {log_dir}")
    shutil.rmtree(base.parent, ignore_errors=True)
    print("all checks passed" if not FAILED else f"FAILED: {', '.join(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
