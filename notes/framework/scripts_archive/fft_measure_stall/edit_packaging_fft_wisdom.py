"""The package and the build scripts with fft_wisdom (framework_plan.md, Section 98): the package checks find
bin/fft_wisdom in the archive (executable, without libstdc++ on Linux) and run it before their cases, so that the
cases' launcher finds every length measured (the first run on a computer measures for about a minute), and a second
run measures nothing; build.ps1 and build.sh start it with --help with the programs when FFTW is linked. Run from the
repository's root."""
import pathlib


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: found {s.count(old)} times:\n{old[:300]}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


TOOL_STEP = '''
    # fft_wisdom measures the FFT lengths this computer lacks before the launcher starts the engine (plan Section 98):
    # run here first, so that the cases' launcher finds them all (the first run on a computer takes about a minute)
    print("1b. fft_wisdom")
    w = subprocess.run([str(root / "bin" / "{exe}")], capture_output=True, text=True, timeout=600)
    print("   " + "\\n   ".join(w.stdout.strip().splitlines()[-3:]))
    check("fft_wisdom ends with exit code 0", w.returncode == 0, str(w.returncode))
    w = subprocess.run([str(root / "bin" / "{exe}")], capture_output=True, text=True, timeout=60)
    check("fft_wisdom run again measures nothing (says every length is measured already)",
          w.returncode == 0 and "measured on this computer already" in w.stdout, w.stdout.strip()[-200:])
'''

edit("packaging/package_check_windows.py", [
    ("""    for rel in ("soundcardlab.exe", "bin/engine.exe", "bin/gateway.exe", "bin/recorder.exe", "web/index.html",
""",
     """    for rel in ("soundcardlab.exe", "bin/engine.exe", "bin/gateway.exe", "bin/recorder.exe", "bin/fft_wisdom.exe",
                "web/index.html",
"""),
    ("""    log_dir = Path(tempfile.mkdtemp(prefix="scm-package-logs-"))
    run_case("2. Stopping by Ctrl+C", root / "soundcardlab.exe", root, a.port, log_dir / "ctrl-c.txt", "ctrl-c")
""",
     TOOL_STEP.replace("{exe}", "fft_wisdom.exe") + """
    log_dir = Path(tempfile.mkdtemp(prefix="scm-package-logs-"))
    run_case("2. Stopping by Ctrl+C", root / "soundcardlab.exe", root, a.port, log_dir / "ctrl-c.txt", "ctrl-c")
"""),
])

edit("packaging/package_check_linux.py", [
    ("""    for rel in ("soundcardlab", "bin/engine", "bin/gateway", "bin/recorder", "web/index.html", "README.txt", "VERSION",
""",
     """    for rel in ("soundcardlab", "bin/engine", "bin/gateway", "bin/recorder", "bin/fft_wisdom", "web/index.html",
                "README.txt", "VERSION",
"""),
    ("""    for rel in ("soundcardlab", "bin/engine", "bin/gateway", "bin/recorder"):
        check(f"{rel} is executable", os.access(root / rel, os.X_OK))
""",
     """    for rel in ("soundcardlab", "bin/engine", "bin/gateway", "bin/recorder", "bin/fft_wisdom"):
        check(f"{rel} is executable", os.access(root / rel, os.X_OK))
"""),
    ("""    for rel in ("bin/engine", "bin/gateway", "bin/recorder", "soundcardlab"):
        deps = subprocess.run(["ldd", str(root / rel)], capture_output=True, text=True).stdout
""",
     """    for rel in ("bin/engine", "bin/gateway", "bin/recorder", "bin/fft_wisdom", "soundcardlab"):
        deps = subprocess.run(["ldd", str(root / rel)], capture_output=True, text=True).stdout
"""),
    ("""    log_dir = Path(tempfile.mkdtemp(prefix="scm-package-logs-"))
    run_case("2. Stopping by Ctrl+C", root / "soundcardlab", root, a.port, log_dir / "ctrl-c.txt", "ctrl-c")
""",
     TOOL_STEP.replace("{exe}", "fft_wisdom") + """
    log_dir = Path(tempfile.mkdtemp(prefix="scm-package-logs-"))
    run_case("2. Stopping by Ctrl+C", root / "soundcardlab", root, a.port, log_dir / "ctrl-c.txt", "ctrl-c")
"""),
])

edit("build.ps1", [
    ("""Step "the programs start"
foreach ($exe in $engineExe, $gatewayExe) {
""",
     """Step "the programs start"
# fft_wisdom, built with FFTW only, measures FFTW's plans for the engine and the gateway (plan Section 98)
$wisdomExe = Join-Path (BuildDir "engine") "fft_wisdom.exe"
$started = @($engineExe, $gatewayExe) + $(if ($Fftw -eq "on") { @($wisdomExe) } else { @() })
foreach ($exe in $started) {
"""),
])

edit("build.sh", [
    ("""step "the programs start"
for exe in "$engine_exe" "$gateway_exe"; do
""",
     """step "the programs start"
# fft_wisdom, built with FFTW only, measures FFTW's plans for the engine and the gateway (plan Section 98)
wisdom_exe=""
[ "$fftw" = on ] && wisdom_exe=$(build_dir engine)/fft_wisdom
for exe in "$engine_exe" "$gateway_exe" $wisdom_exe; do
"""),
])
