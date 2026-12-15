"""framework_plan.md Section 73 with the Windows build (73.6, Table 149's Windows columns), the dependency scripts'
CMake 4 setting and the Linux package check (73.4); the open items move to 73.7. Adds the archive rows of
nofftw_windows.cmd, welch_windows.cmd and this script. Run from the repository's root; it refuses to run twice.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

EDITS = [
("""section gives how that was built, checked and measured on the Linux test computer. The Windows build was not run yet
(73.6).""",
"""section gives how that was built, checked and measured on the Linux test computer and, in 73.6, on the Windows
laptop."""),
("""`packaging/fftw_version.cmake` corrects that line before configuring.""",
"""`packaging/fftw_version.cmake` corrects that line before configuring. The same file asks for CMake 3.0, which CMake 4
(the one that Visual Studio 18 brings) refuses; the scripts pass `CMAKE_POLICY_VERSION_MINIMUM=3.5`, which older CMake
ignores."""),
("""the GPL.
Table 149 gives what the two libraries add to the programs.""",
"""the GPL.
Table 149 gives what the two libraries add to the programs. The Linux package, built with the
`package-linux` preset, carries both libraries and passed `packaging/package_check_linux.py`
(`research_records/fftw_build/package_check_linux.txt`)."""),
("""| Program | Without FFTW and zlib-ng (MB) | With them (MB) | Added (MB) |
|---|---|---|---|
| engine | 1.03 | 3.17 | 2.15 |
| gateway | 7.81 | 10.06 | 2.26 |
| recorder | 0.60 | 0.60 | 0.00 |""",
"""| Program | Linux, without FFTW and zlib-ng (MB) | Linux, with them (MB) | Linux, added (MB) | Windows, without (MB) | Windows, with (MB) | Windows, added (MB) |
|---|---|---|---|---|---|---|
| engine | 1.03 | 3.17 | 2.15 | 0.88 | 3.01 | 2.13 |
| gateway | 7.81 | 10.06 | 2.26 | 5.96 | 8.13 | 2.17 |
| recorder | 0.60 | 0.60 | 0.00 | 0.65 | 0.65 | 0.00 |"""),
("""*Table 149. The programs' sizes on Linux, stripped, built from this section's commit with and without FFTW and zlib-ng
(HDF5 static in both; `research_records/fftw_build/fftw_engine/sizes.txt`).*""",
"""*Table 149. The programs' sizes, built from one commit with and without FFTW and zlib-ng, HDF5 static in both: on
Linux stripped (`research_records/fftw_build/fftw_engine/sizes.txt`), on Windows the executables as MSVC links them,
with their symbols in separate files (`windows/sizes_windows.txt`, `scripts_archive/fftw_build/nofftw_windows.cmd`).*"""),
("""foretold
(2.21 MB); the recorder links neither.""",
"""foretold
(2.21 MB); on Windows they add 2.13 and 2.17 MB. The recorder links neither."""),
]

OLD_OPEN = """### 73.6 What is still open

- The Windows side was not built or checked: the laptop was running an engine on the E2x2 at 192 kHz throughout, and a
  build's load could have disturbed it. Still to do there: `packaging\\build_deps_windows.cmd` with the two new archives
  (FFTW's AVX2 code with MSVC), `build.ps1 -RunChecks`, the programs' sizes, and the page checks against a built
  gateway.
- The engine's wait at a first measurement was measured as `welch_init`'s time (Table 148), not watched in a running
  engine with a gateway attached.
- How long a browser takes to inflate a picture was not measured.
- The HDF5 snapshots keep zlib, as the user decided."""

NEW_OPEN = """### 73.6 The Windows build

The Windows side was built once no engine was running on the laptop any more. `build_deps_windows.cmd`
built FFTW and zlib-ng from the same archives (the SHA-256 of 73.4) after the CMake 4 setting above was added; MSVC
built FFTW with its SSE2 and AVX2 code (its version string `fftw-3.3.10-sse2-avx2-avx2_128`, as on Linux), and the
static libraries came to 6.39 MB (`fftw3.lib`) and 0.39 MB (`zlibstatic-ng.lib`). `build.ps1 -RunChecks -Fresh` then
linked both into the engine and the gateway with the static runtime and built without a compiler warning; every check
passed: the engine's diagnostics with `fft_checks` (51 of 51), the 29 gateway check programs with `zero_runs_check`
(26 of 26), and the page checks (`research_records/fftw_build/windows/build_checks_windows.txt`). The executables hold
no path of the dependency folder (searched for in them; the static libraries' member names do name it, but a linker does
not copy those). Table 149 gives their sizes.

The spectrum segment was timed on the laptop (Intel Core i7-1185G7, Windows 11, MSVC with the static runtime) by
`welch_windows.cmd`, one run of each kind while the laptop was in use, so its absolute times are rougher than Table
148's. FFTW's measured plans took 8.7 $\\mu$s at 1024 points against pocketfft's 16.5 $\\mu$s (1.89 times), 94.3
against 223.1 $\\mu$s at 8192 (2.37 times), 0.97 against 2.41 ms at 65536 (2.48 times) and 11.9 against 33.0 ms at
524288 (2.77 times); with the vector average 1.92 times at 8192 and 2.47 times at 524288. The first measurements took
0.13, 0.36, 1.59 and 22.0 s at those four lengths (`research_records/fftw_build/windows/welch_*_win.txt`): on this
laptop the engine waits 22 s the first time a spectrum of 524288 points is asked for, more than the capture ring's
10 s.

### 73.7 What is still open

- The engine's wait at a first measurement was timed as `welch_init`'s (Table 148 and 73.6), not watched in a running
  engine with a gateway attached.
- The Windows package (`packaging\\build_package_windows.cmd`, the `package-windows` preset) was not built.
- How long a browser takes to inflate a picture was not measured.
- The HDF5 snapshots keep zlib, as the user decided."""

ROWS = """| `fftw_build/nofftw_windows.cmd` | The Windows engine and gateway without FFTW and zlib-ng (static runtime and static HDF5 as `build.ps1` builds them), into `nofftw\\` beside the script, for Table 149's Windows columns. | `../research_records/fftw_build/windows/sizes_windows.txt` |
| `fftw_build/welch_windows.cmd` | `welchbench_fftw.cpp` built with MSVC and run on Windows: pocketfft, FFTW without wisdom, FFTW from the wisdom (one run each), into `welchwin\\` beside the script. | `../research_records/fftw_build/windows/welch_*_win.txt` |
| `fftw_build/notes_fftw_windows.py` | Plan Section 73.6 (the Windows build), Table 149's Windows columns, the CMake 4 setting and the Linux package check in 73.4, the open items in 73.7, and these rows. | Historical |
"""


def main():
    plan = PLAN.read_text(encoding="utf-8")
    if "### 73.6 The Windows build" in plan:
        raise SystemExit("already done")
    for a, b in EDITS + [(OLD_OPEN, NEW_OPEN)]:
        assert plan.count(a) == 1, a[:60]
        plan = plan.replace(a, b)
    PLAN.write_bytes(plan.encode("utf-8"))
    readme = README.read_text(encoding="utf-8")
    anchor = "| `fftw_build/section73.md` |"
    i = readme.index(anchor)
    j = readme.index("\n", i) + 1
    README.write_bytes((readme[:j] + ROWS + readme[j:]).encode("utf-8"))
    print("Section 73 updated and", ROWS.count("\n"), "rows added")


if __name__ == "__main__":
    main()
