"""The helper library shm_access built with the check programs only (interfaces.md, Section 7.2, the user's choice (b)):
engine/CMakeLists.txt adds it with EXCLUDE_FROM_ALL and makes the target diagnostics depend on it; engine/README.md
and frontend/README.md say where it comes from; atomics.py's message when it is missing names the ways to build it.
Each anchor must occur once; each file keeps its line endings.

Usage: python edit_shm_build.py <repository root>"""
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


edit("engine/CMakeLists.txt", [
    ("# Atomics for clients that read and write the engine's shared-memory mappings.\n"
     "add_library(shm_access SHARED src/shm_access.cpp)\n",
     "# Atomics for clients that read and write the engine's shared-memory mappings: the Python client of the checks\n"
     "# (frontend/scm_client/atomics.py). No program loads it, so it is built with the check programs (the target\n"
     "# `diagnostics`, below) or by its name, not by the default target (interfaces.md, Section 7.2).\n"
     "add_library(shm_access SHARED EXCLUDE_FROM_ALL src/shm_access.cpp)\n"),
    ("add_subdirectory(diagnostics EXCLUDE_FROM_ALL)\n",
     "add_subdirectory(diagnostics EXCLUDE_FROM_ALL)\n"
     "add_dependencies(diagnostics shm_access)  # the Python checks' helper library comes with the check programs\n"),
])

edit("engine/README.md", [
    ("From this folder, configure and build with the Linux presets. The default target builds the engine program and\n"
     "`libshm_access.so`, the helper library of the Python checks; `diagnostics` builds the check programs:\n",
     "From this folder, configure and build with the Linux presets. The default target builds the engine program;\n"
     "`diagnostics` builds the check programs and `libshm_access.so`, the helper library of the Python checks\n"
     "(`notes/framework/interfaces.md`, Section 7.2):\n"),
])

edit("frontend/README.md", [
    ("| Helper library | `engine/src/shm_access.cpp`, built as `shm_access.dll` | ",
     "| Helper library | `engine/src/shm_access.cpp`, built as `shm_access.dll` with the engine's check programs "
     "(the target `diagnostics`) or by its name | "),
])

edit("frontend/scm_client/atomics.py", [
    ("The library is looked for in the folder named by the environment variable SCM_ENGINE_BIN, then in the engine's build\n"
     "trees: %LOCALAPPDATA%\\\\soundcard-engine-build on Windows, ~/soundcard-engine-build on Linux.\"\"\"",
     "The library is built with the engine's check programs (the target diagnostics: build.ps1 -Checks, build.sh --checks)\n"
     "or by its name (the target shm_access), not by the default target. It is looked for in the folder named by the\n"
     "environment variable SCM_ENGINE_BIN, then in the engine's build trees: %LOCALAPPDATA%\\\\soundcard-engine-build on\n"
     "Windows, ~/soundcard-engine-build on Linux.\"\"\""),
    ("    raise FileNotFoundError(f\"{LIBRARY} not found; build the engine or set SCM_ENGINE_BIN\")",
     "    raise FileNotFoundError(f\"{LIBRARY} not found: the engine's build makes it with its check programs; build them \"\n"
     "                            \"(build.ps1 -Checks, build.sh --checks) or the target shm_access, or set SCM_ENGINE_BIN \"\n"
     "                            \"to a folder that holds it\")"),
])
