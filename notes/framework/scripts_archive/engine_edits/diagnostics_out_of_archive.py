"""The engine's diagnostics (its check programs, tools and their data) moved out of the archive into the engine's tree,
notes/framework/scripts_archive/engine_diagnostics -> engine/diagnostics, so that no build reads the notes folder: the
engine's CMakeLists adds `diagnostics` (it added ../notes/framework/scripts_archive/engine_diagnostics, which made a
configure fail without the notes); the two Python helpers that find the repository's root count two folders up instead
of four; and the paths in the code's comments and the documents follow. Run from the repository's root, after
`git mv notes/framework/scripts_archive/engine_diagnostics engine/diagnostics`; each change is counted."""
import re
from pathlib import Path


def edit(path, pairs):
    """Each (old, new, count): old replaced by new, found exactly count times (old a plain text or a compiled regex)."""
    p = Path(path)
    b = p.read_bytes()
    eol = "\r\n" if b"\r\n" in b else "\n"
    t = b.decode("utf-8").replace("\r\n", "\n")
    for old, new, count in pairs:
        if isinstance(old, re.Pattern):
            t, n = old.subn(new, t)
        else:
            n = t.count(old)
            t = t.replace(old, new)
        assert n == count, (path, getattr(old, "pattern", old)[:70], n, count)
    p.write_bytes(t.replace("\n", eol).encode("utf-8"))
    print(f"{path}: {sum(c for _, _, c in pairs)} changes")


assert Path("engine/diagnostics/dsp_checks.cpp").exists(), "run git mv first"

# the build: the subdirectory now in the engine's own tree
edit("engine/CMakeLists.txt", [
    ("add_subdirectory(../notes/framework/scripts_archive/engine_diagnostics engine_diagnostics EXCLUDE_FROM_ALL)",
     "# The check programs and tools (diagnostics/README.md), built on request: the target `diagnostics` or each by name.\n"
     "add_subdirectory(diagnostics EXCLUDE_FROM_ALL)", 1),
])
edit("engine/diagnostics/CMakeLists.txt", [
    ("# The archive subdirectory is excluded from the routine build in engine/CMakeLists.txt.",
     "# The engine's check programs and tools: engine/CMakeLists.txt adds this folder excluded from the routine build.", 1),
])
# the Python helpers: the repository's root two folders up (engine/diagnostics/x.py)
edit("engine/diagnostics/capture_records_probe.py", [
    ("ROOT = Path(__file__).resolve().parents[4]", "ROOT = Path(__file__).resolve().parents[2]", 1),
])
edit("engine/diagnostics/input_filter_check.py", [
    ('sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "frontend"))',
     'sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "frontend"))', 1),
])

# comments in the code
edit("gateway/src/delta_est.h", [("scripts_archive/engine_diagnostics/loopback_probe.cpp",
                                  "engine/diagnostics/loopback_probe.cpp", 1)])
edit("frontend/scm_client/delta.py", [("scripts_archive/engine_diagnostics/loopback_probe.cpp",
                                       "engine/diagnostics/loopback_probe.cpp", 1)])

# the engine's README (links relative to engine/)
edit("engine/README.md", [
    ("[Engine diagnostics archive](../notes/framework/scripts_archive/engine_diagnostics/)",
     "[`diagnostics/`](diagnostics/)", 1),
    ("(../notes/framework/scripts_archive/engine_diagnostics/welch_reference_check.py)",
     "(diagnostics/welch_reference_check.py)", 1),
])

# the plan and the interfaces (in notes/framework): the table's link two folders up, and the paths in code spans from
# the repository's root (the full path, the archive-relative one, and the folder's name alone)
for doc, n_full, n_archive, n_bare in (("notes/framework/framework_plan.md", 0, 5, 2),
                                       ("notes/framework/interfaces.md", 1, 5, 1)):
    edit(doc, [
        ("[Engine diagnostics archive](scripts_archive/engine_diagnostics/)",
         "[Engine diagnostics](../../engine/diagnostics/)", 1),
        ("notes/framework/scripts_archive/engine_diagnostics", "engine/diagnostics", n_full),
        ("scripts_archive/engine_diagnostics", "engine/diagnostics", n_archive),
        (re.compile(r"`engine_diagnostics/"), "`engine/diagnostics/", n_bare),
    ])

# the archive's own notes: the folder's row says where it went; the other rows name the files by their new path
edit("notes/framework/scripts_archive/README.md", [
    ("| [`engine_diagnostics/`](engine_diagnostics/README.md) | Optional native checks, endpoint tools, demo and probe. "
     "| Built on demand |",
     "| [`engine/diagnostics/`](../../../engine/diagnostics/README.md) | The engine's native checks, endpoint tools, demo "
     "and probe, kept here as `engine_diagnostics` until they moved into the engine's tree, so that no build reads "
     "the notes folder; the rows below give their paths there. | Built on demand |", 1),
    (re.compile(r"(?<![\w/])engine_diagnostics/"), "engine/diagnostics/", 18),
])
edit("notes/framework/scripts_archive/fra/README.md", [
    ("The [archived loopback probe](../engine_diagnostics/README.md)",
     "The [loopback probe](../../../../engine/diagnostics/README.md)", 1),
])
edit("notes/framework/scripts_archive/fra_periodic/README.md", [
    ("`scripts_archive/engine_diagnostics/dsp_checks.cpp`", "`engine/diagnostics/dsp_checks.cpp`", 1),
    ("Run in `engine_diagnostics` |", "Run in the diagnostics' folder, now `engine/diagnostics` |", 1),
])
