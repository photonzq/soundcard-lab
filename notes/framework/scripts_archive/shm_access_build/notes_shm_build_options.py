"""interfaces.md: Section 7.2, where the helper library shm_access is built: who loads it (the Python client and its
checks only), how the checks find it, and the three ways the user was asked to choose between (debug builds only, with
the check programs, as now). Inserted before Section 8; the anchor must occur once; the file keeps its line endings.

Usage: python notes_shm_build_options.py <repository root>"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")

SECTION = """### 7.2 Where the helper library is built

The user asked whether `shm_access.dll` is still used and, if only the Python test programs use it, for it to be built
only where they need it. What uses it now:

1. **Built.** `engine/CMakeLists.txt` adds it to the default target of every preset
   (`add_library(shm_access SHARED src/shm_access.cpp)`), so every engine build makes it beside `engine.exe`, about
   100 kB on Windows.
2. **Not loaded by the program.** The engine, the gateway, the recorder, `fft_wisdom` and the launcher do not load it;
   the package does not hold it (its `bin` holds `engine`, `gateway`, `recorder` and `fft_wisdom`). The Python gateway,
   which loaded it, was retired when the compiled gateway took its place (framework_plan.md, Section 36.9).
3. **Loaded by the Python client only.** `frontend/scm_client/atomics.py` loads it for `engine.py`, `reader.py`,
   `results.py`, `delta.py` and `shm.py`, and 45 Python programs import these: the live and end-to-end checks in
   `frontend/checks`, `engine/diagnostics/capture_records_probe.py` and `frontend/tools/persist_measure.py`; the live
   suite (`gateway/tools/live_suite.py`) runs the checks. `build.ps1 -RunChecks` and `build.sh --run-checks` do not run them: they run
   the compiled check programs and the page checks, which need no library.
4. **How the checks find it.** `atomics.py` takes the first folder that holds it: `SCM_ENGINE_BIN`, then each preset's
   folder under `%LOCALAPPDATA%\\soundcard-engine-build` (`msvc-release`, `msvc-debug`, `msvc-asan`; on Linux
   `~/soundcard-engine-build` with `linux-release`, `linux-debug`, `linux-tsan`). The checks run the release engine as a
   rule (`programs.engine_dir()` takes `msvc-release` first). The library holds atomic loads, stores, fetch-and-add,
   compare-and-swap and a fence, nothing of the engine's build: one built for debugging works with a release engine, and
   only its version (2, `scm_abi_version`) must match.

The ways it could be built:

| Way | What changes | What can happen |
|---|---|---|
| (a) In debug builds only | Built where `CMAKE_BUILD_TYPE` is `Debug` (`msvc-debug`, `msvc-asio-debug`, `linux-debug`) | A Python check run against a release engine finds the library only in a debug build's folder, so each computer that runs those checks needs a debug build of the engine as well (this computer has only `msvc-release` under `%LOCALAPPDATA%` now); the sanitizer presets (`RelWithDebInfo`) would not make it either |
| (b) With the check programs | Left out of the default target (`EXCLUDE_FROM_ALL`) and built by the target `diagnostics`, which `build.ps1 -Checks` and `build.sh --checks` already build, in every preset | A build of the program alone no longer makes it; any build made with the checks has it beside its engine, so the Python checks run against the release engine as now |
| (c) As now | Nothing | Every build makes it; the program never loads it |

In every way, a library already built stays in its folder until that folder is built afresh, since CMake does not
remove the outputs of a target it no longer builds.

"""
anchor = "## 8. The gateway and the page\n"
n = s.count(anchor)
if n != 1:
    raise SystemExit(f"anchor found {n} times")
s = s.replace(anchor, SECTION + anchor)
out = s.replace("\n", "\r\n") if crlf else s
p.write_bytes(out.encode("utf-8"))
print(f"interfaces.md written ({'CRLF' if crlf else 'LF'})")
