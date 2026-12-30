import sys, os
root = sys.argv[1]


def edit(rel, reps):
    p = os.path.join(root, rel)
    s = open(p, encoding="utf-8", newline="").read()
    crlf = "\r\n" in s
    s = s.replace("\r\n", "\n")
    assert "\r" not in s
    for a, b in reps:
        assert s.count(a) == 1, (rel, a[:80])
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", "\r\n") if crlf else s)
    for i, line in enumerate(s.split("\n"), 1):
        if len(line) > 120:
            print(rel, "long", i, len(line))


DOC_FFT = '''
Before them, the FFT library and the measurement of FFTW's plans (framework_plan.md, Sections 98 and 178.6): the
library in bin/ answers fft.h's version of its functions, exports each of them and none of FFTW's own; the launcher
with --measure-fft measures what this computer lacks, and a second run measures nothing; and Ctrl+C while it measures
a long length, into a wisdom file of its own, ends it at once, the file kept whole.
'''

PROBE = '''

# The FFT library's interface (framework_plan.md, Sections 178.5 and 178.6), as fft.h of the repository this check lies
# in declares it: the version of its functions (kFftInterfaceVersion) and their names (each declaration that starts
# with SCM_FFT_API).
FFT_H = Path(__file__).resolve().parent.parent / "engine" / "src" / "fft.h"

# Loads the library in a process of its own, so that this check's process does not keep it: prints its version, whether
# it measures, how many of the names given it exports, and how many of FFTW's own functions it exports.
LIBRARY_PROBE = r\'\'\'
import ctypes, sys
lib = ctypes.CDLL(sys.argv[1])
lib.fft_interface_version.restype = ctypes.c_uint32
lib.fft_backend_measures.restype = ctypes.c_bool
fftw = ("fftw_execute", "fftw_plan_dft_r2c_1d", "fftw_import_wisdom_from_file", "fftw_malloc")
print(lib.fft_interface_version(), int(lib.fft_backend_measures()), sum(hasattr(lib, n) for n in sys.argv[2:]),
      sum(hasattr(lib, n) for n in fftw))
\'\'\'


def fft_interface():
    """fft.h's kFftInterfaceVersion and the names of its functions."""
    import re
    text = FFT_H.read_text(encoding="utf-8")
    version = int(re.search(r"kFftInterfaceVersion = (\\d+);", text).group(1))
    names = re.findall(r"^SCM_FFT_API [^(]*?\\b(fft_\\w+)\\(", text, re.M)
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
'''

MEASURE_WIN = '''
    # The launcher measures the FFT lengths this computer lacks before it starts the engine, with the library in bin/
    # (plan Sections 98 and 178.6): here first with --measure-fft, so that the cases' launcher finds them all (the
    # first run on a computer takes about a minute)
    print("1c. The FFT plans measured by the launcher")
    w = subprocess.run([str(root / "soundcardlab.exe"), "--measure-fft"], capture_output=True, text=True, timeout=600)
    print("   " + "\\n   ".join(w.stdout.strip().splitlines()[-3:]))
    check("soundcardlab.exe --measure-fft ends with exit code 0", w.returncode == 0, str(w.returncode))
    w = subprocess.run([str(root / "soundcardlab.exe"), "--measure-fft"], capture_output=True, text=True, timeout=60)
    check("run again it measures nothing (says every length is measured already)",
          w.returncode == 0 and "measured on this computer already" in w.stdout, w.stdout.strip()[-200:])

    log_dir = Path(tempfile.mkdtemp(prefix="scm-package-logs-"))
    measure_stop_case(root / "soundcardlab.exe", a.port, log_dir / "measure-stop.txt")
'''

MEASURE_LIN = MEASURE_WIN.replace("soundcardlab.exe", "soundcardlab")

STOP_WIN = '''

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
'''

STOP_LIN = '''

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
'''

NM_LIN = '''    # Linux: the library's dynamic symbols are fft.h's functions alone (and the linker's own markers), FFTW's and the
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
'''

# ---- Windows ------------------------------------------------------------------------------------------------------
edit("packaging/package_check_windows.py", [
    ("In the other runs the launcher names the page once its gateway holds the port.\n",
     "In the other runs the launcher names the page once its gateway holds the port.\n" + DOC_FFT),
    ("FAILED = []\n", "FAILED = []\n" + PROBE.replace("\\'", "'")),
    ("sizes of its icon file in packaging/icons, and each of its images (RT_ICON) equals that file's; fft_wisdom, a tool\n"
     "    the launcher runs, has none. The check reads the icon files of the repository it lies in.\"\"\"",
     "sizes of its icon file in packaging/icons, and each of its images (RT_ICON) equals that file's; the FFT library\n"
     "    scmfft.dll has none. The check reads the icon files of the repository it lies in.\"\"\""),
    ("                     (\"bin/fft_wisdom.exe\", None)):",
     "                     (\"bin/scmfft.dll\", None)):"),
    ("    for rel in (\"soundcardlab.exe\", \"bin/engine.exe\", \"bin/gateway.exe\", \"bin/recorder.exe\", \"bin/fft_wisdom.exe\",\n"
     "                \"web/index.html\",\n",
     "    for rel in (\"soundcardlab.exe\", \"bin/engine.exe\", \"bin/gateway.exe\", \"bin/recorder.exe\", \"bin/scmfft.dll\",\n"
     "                \"web/index.html\",\n"),
    ("    check(\"the program's own licence is there (licenses/soundcardlab-LICENSE.txt)\",\n"
     "          (root / \"licenses\" / \"soundcardlab-LICENSE.txt\").is_file())\n"
     "    v = subprocess.run([str(root / \"soundcardlab.exe\"), \"--version\"]",
     "    check(\"the program's own licence is there (licenses/soundcardlab-LICENSE.txt)\",\n"
     "          (root / \"licenses\" / \"soundcardlab-LICENSE.txt\").is_file())\n"
     "    check(\"no lib/ folder: the FFT library's import library stays in the build\", not (root / \"lib\").exists())\n"
     "    v = subprocess.run([str(root / \"soundcardlab.exe\"), \"--version\"]"),
    ("    icon_case(root)\n\n\n"
     "    # fft_wisdom measures the FFT lengths this computer lacks before the launcher starts the engine (plan Section 98):\n"
     "    # run here first, so that the cases' launcher finds them all (the first run on a computer takes about a minute)\n"
     "    print(\"1b. fft_wisdom\")\n"
     "    w = subprocess.run([str(root / \"bin\" / \"fft_wisdom.exe\")], capture_output=True, text=True, timeout=600)\n"
     "    print(\"   \" + \"\\n   \".join(w.stdout.strip().splitlines()[-3:]))\n"
     "    check(\"fft_wisdom ends with exit code 0\", w.returncode == 0, str(w.returncode))\n"
     "    w = subprocess.run([str(root / \"bin\" / \"fft_wisdom.exe\")], capture_output=True, text=True, timeout=60)\n"
     "    check(\"fft_wisdom run again measures nothing (says every length is measured already)\",\n"
     "          w.returncode == 0 and \"measured on this computer already\" in w.stdout, w.stdout.strip()[-200:])\n"
     "\n"
     "    log_dir = Path(tempfile.mkdtemp(prefix=\"scm-package-logs-\"))\n",
     "    icon_case(root)\n"
     "    fft_library_case(root / \"bin\" / \"scmfft.dll\")\n" + MEASURE_WIN),
    ("\ndef main():\n", STOP_WIN + "\n\ndef main():\n"),
])

# ---- Linux --------------------------------------------------------------------------------------------------------
edit("packaging/package_check_linux.py", [
    ("In the other runs the launcher names the page once its gateway holds the port.\n",
     "In the other runs the launcher names the page once its gateway holds the port.\n" + DOC_FFT),
    ("FAILED = []\n", "FAILED = []\n" + PROBE.replace("\\'", "'")),
    ("    for rel in (\"soundcardlab\", \"bin/engine\", \"bin/gateway\", \"bin/recorder\", \"bin/fft_wisdom\", \"web/index.html\",\n",
     "    for rel in (\"soundcardlab\", \"bin/engine\", \"bin/gateway\", \"bin/recorder\", \"bin/libscmfft.so\", \"web/index.html\",\n"),
    ("    for rel in (\"soundcardlab\", \"bin/engine\", \"bin/gateway\", \"bin/recorder\", \"bin/fft_wisdom\"):\n"
     "        check(f\"{rel} is executable\", os.access(root / rel, os.X_OK))\n",
     "    for rel in (\"soundcardlab\", \"bin/engine\", \"bin/gateway\", \"bin/recorder\"):\n"
     "        check(f\"{rel} is executable\", os.access(root / rel, os.X_OK))\n"),
    ("    for rel in (\"bin/engine\", \"bin/gateway\", \"bin/recorder\", \"bin/fft_wisdom\", \"soundcardlab\"):\n"
     "        deps = subprocess.run([\"ldd\", str(root / rel)], capture_output=True, text=True).stdout\n"
     "        bad = [l.split()[0] for l in deps.splitlines() if \"libstdc++\" in l or \"libhdf5\" in l or \"libz.so\" in l]\n"
     "        check(f\"{rel} needs no libstdc++, HDF5 or zlib library on the system\", not bad, \", \".join(bad))\n",
     "    for rel in (\"bin/engine\", \"bin/gateway\", \"bin/recorder\", \"bin/libscmfft.so\", \"soundcardlab\"):\n"
     "        deps = subprocess.run([\"ldd\", str(root / rel)], capture_output=True, text=True).stdout\n"
     "        bad = [l.split()[0] for l in deps.splitlines() if \"libstdc++\" in l or \"libhdf5\" in l or \"libz.so\" in l]\n"
     "        check(f\"{rel} needs no libstdc++, HDF5 or zlib library on the system\", not bad, \", \".join(bad))\n"
     "    # the FFT library found beside the programs that link it, by their run path $ORIGIN (the root CMakeLists.txt)\n"
     "    for rel in (\"bin/engine\", \"bin/gateway\"):\n"
     "        deps = subprocess.run([\"ldd\", str(root / rel)], capture_output=True, text=True).stdout\n"
     "        found = [l.split(\"=>\")[1].split()[0] for l in deps.splitlines() if \"libscmfft.so =>\" in l]\n"
     "        check(f\"{rel} takes the FFT library from bin/ beside it\",\n"
     "              len(found) == 1 and Path(found[0]).resolve() == (root / \"bin\" / \"libscmfft.so\").resolve(),\n"
     "              \", \".join(found) or \"not linked\")\n"),
    ("    menu_entry_case(root)\n\n\n"
     "    # fft_wisdom measures the FFT lengths this computer lacks before the launcher starts the engine (plan Section 98):\n"
     "    # run here first, so that the cases' launcher finds them all (the first run on a computer takes about a minute)\n"
     "    print(\"1b. fft_wisdom\")\n"
     "    w = subprocess.run([str(root / \"bin\" / \"fft_wisdom\")], capture_output=True, text=True, timeout=600)\n"
     "    print(\"   \" + \"\\n   \".join(w.stdout.strip().splitlines()[-3:]))\n"
     "    check(\"fft_wisdom ends with exit code 0\", w.returncode == 0, str(w.returncode))\n"
     "    w = subprocess.run([str(root / \"bin\" / \"fft_wisdom\")], capture_output=True, text=True, timeout=60)\n"
     "    check(\"fft_wisdom run again measures nothing (says every length is measured already)\",\n"
     "          w.returncode == 0 and \"measured on this computer already\" in w.stdout, w.stdout.strip()[-200:])\n"
     "\n"
     "    log_dir = Path(tempfile.mkdtemp(prefix=\"scm-package-logs-\"))\n",
     "    menu_entry_case(root)\n"
     "    fft_library_case(root / \"bin\" / \"libscmfft.so\")\n" + MEASURE_LIN),
    ("\ndef main():\n", STOP_LIN + "\n\ndef main():\n"),
])

# the nm check at the end of the Linux library case
p = os.path.join(root, "packaging/package_check_linux.py")
s = open(p, encoding="utf-8", newline="").read()
crlf = "\r\n" in s
s = s.replace("\r\n", "\n")
a = ("    check(\"it exports none of FFTW's own functions (fftw_execute, fftw_plan_dft_r2c_1d, ...)\",\n"
     "          ok and parts[3] == \"0\", parts[3] if ok else \"\")\n")
assert s.count(a) == 1
s = s.replace(a, a + NM_LIN)
open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", "\r\n") if crlf else s)
print("ok")
