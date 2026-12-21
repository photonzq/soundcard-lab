"""interfaces.md Section 7.2 after the user's choice: the library built with the check programs (way (b)) as built and
checked; Section 7's opening sentence says where the build makes it; item 1 of 7.2 put in the past; and the archive
index rows of shm_access_build/. Each anchor must occur once; each file keeps its line endings.

Usage: python notes_shm_build_built.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel} written ({'CRLF' if crlf else 'LF'})")


BUILT = """In every way, a library already built stays in its folder until that folder is built afresh, since CMake does not
remove the outputs of a target it no longer builds.

**The user's choice: (b), with the check programs.** As built, `engine/CMakeLists.txt` adds the library with
`EXCLUDE_FROM_ALL` and makes the target `diagnostics` depend on it (`add_dependencies(diagnostics shm_access)`), on
Windows and Linux alike; `cmake --build --preset <preset> --target shm_access` builds it alone, as the hand-built
commands in `frontend/README.md` already did. When `atomics.py` finds it nowhere, its message says that the engine's
build makes it with the check programs and names `build.ps1 -Checks`, `build.sh --checks`, the target and
`SCM_ENGINE_BIN`; `engine/README.md` and `frontend/README.md` say the same. Checks on Windows
(`scripts_archive/shm_access_build/`): an engine configured afresh with `msvc-release` has no step naming
`shm_access` among the commands of the default target `all` (0, and 1 naming `engine.exe`) and 2 among those of
`diagnostics` (its compile and its link); the target `shm_access` alone builds `shm_access.dll`; with that library,
`atomics.py` stores, loads, adds and compares and swaps on a local buffer as it must (6 checks), and with no library
to be found it raises the new message. Not checked on Linux, where the same CMake lines apply. The permanent build
on this computer keeps its `shm_access.dll`, built before; its programs do not change.
"""

edit("notes/framework/interfaces.md", [
    ("Python has no atomic operations on shared memory, so the engine's build produces a small library, `shm_access.dll`\n"
     "on Windows, that a client loads with `ctypes`:",
     "Python has no atomic operations on shared memory, so the engine's build makes a small library, `shm_access.dll`\n"
     "on Windows, that a client loads with `ctypes`; it comes with the engine's check programs (Section 7.2):"),
    ("1. **Built.** `engine/CMakeLists.txt` adds it to the default target of every preset\n"
     "   (`add_library(shm_access SHARED src/shm_access.cpp)`), so every engine build makes it beside `engine.exe`, about\n"
     "   100 kB on Windows.",
     "1. **Built.** `engine/CMakeLists.txt` added it to the default target of every preset\n"
     "   (`add_library(shm_access SHARED src/shm_access.cpp)`), so every engine build made it beside `engine.exe`, about\n"
     "   100 kB on Windows."),
    ("In every way, a library already built stays in its folder until that folder is built afresh, since CMake does not\n"
     "remove the outputs of a target it no longer builds.\n", BUILT),
])

ROWS = """
## Where the helper library is built (`shm_access_build/`, interfaces.md Section 7.2)

| Script | Purpose | Output |
|---|---|---|
| `shm_access_build/notes_shm_build_options.py` | interfaces.md Section 7.2: who loads `shm_access` (the Python client of the checks only), how the checks find it, and the three ways the user chose between. Argument: the repository root. | Historical |
| `shm_access_build/edit_shm_build.py` | The user's way (b): `EXCLUDE_FROM_ALL` and `add_dependencies(diagnostics shm_access)` in `engine/CMakeLists.txt`, the two READMEs, and `atomics.py`'s message when the library is missing. Argument: the repository root. | Historical |
| `shm_access_build/check_shm_targets.ps1` | Configures the engine afresh with `msvc-release` in a folder of its own (Visual Studio's developer shell found by vswhere) and reads Ninja's commands: none naming `shm_access` in `all`, its compile and link in `diagnostics`; then builds the target `shm_access` alone. Run from the repository root; argument: a scratch folder. | Printed |
| `shm_access_build/check_atomics_loading.py` | `atomics.py` with that library: store, load, fetch-and-add and compare-and-swap on a local buffer, and the message when no library is found. Arguments: the repository root, the library's folder, an empty folder. | Printed |
| `shm_access_build/notes_shm_build_built.py` | Section 7.2's choice and as built, Section 7's opening, and these rows. Argument: the repository root. | Historical |
| `shm_access_build/commit_shm_build.py` | The commit of the build change, the READMEs, `atomics.py`, the note and these scripts through a temporary index. | Historical |
"""
p = ROOT / "notes/framework/scripts_archive/README.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "shm_access_build/" in s:
    raise SystemExit("rows already there")
s = s.rstrip("\n") + "\n" + ROWS
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("README rows added")
