"""README.md: its "Building" section rewritten to point to BUILDING.md (clean-computer builds, packages, the checks
without a sound card and the live ones), the parts' READMEs and the package READMEs; BUILDING.md: the launcher named
soundcardlab, as the package names it. Argument: the repository root. Stops if a passage is not found once.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    for old, new, count in pairs:
        if s.count(old) != count:
            sys.exit(f"{rel}: {old[:70]!r} found {s.count(old)} times, expected {count}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("README.md", [(
    """## Building

Windows first. See `engine/README.md` for the engine's build commands and the tools they need, and `frontend/README.md` for building the gateway and starting both with `start.ps1`.
""",
    """## Building, checking and starting

`BUILDING.md` builds the program from a clean computer on Windows and on Linux, starts a development build, builds the
packages, and lists the checks that need no sound card, which a build server can run, apart from the live checks. The
parts' own READMEs go further: `engine/README.md` (the engine, setting up a Linux machine, running it),
`gateway/README.md` (the gateway's options, structure and checks) and `frontend/README.md` (the pages, `start.ps1` and
every check). A package carries its own README (`packaging/README-windows.txt`, `packaging/README-linux.txt`), which
tells its user how to start it, stop it and open the page from another device.
""", 1)])

edit("BUILDING.md", [
    ("and, for a package, the launcher (`launcher/`).", "and, for a package, the launcher `soundcardlab` (`launcher/`).", 1),
    ("and the launcher `soundcard`,\nwhich starts both programs", "and the launcher\n`soundcardlab`, which starts both programs", 1),
])
