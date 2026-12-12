"""BUILDING.md and engine/README.md: start.sh, the Linux counterpart of start.ps1, which starts the engine and the
gateway from the preset builds, opens the page and stops both on Ctrl+C, on the terminal closing, or when either ends.
Argument: the repository root. Stops if a passage is not found once.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: passage not found once: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("BUILDING.md", [(
    """page and stops both when the gateway ends (`frontend/README.md`, "Building and starting", lists its options). On Linux,
start the engine, then the gateway (`engine/README.md`, "Running the engine on Linux" and "The gateway on Linux"). The
page is `http://127.0.0.1:8765/`.""",
    """page and stops both when the gateway ends (`frontend/README.md`, "Building and starting", lists its options). On Linux,
`./start.sh` at the repository's root does the same from the `linux-release` builds: Ctrl+C, closing the terminal, or
either program ending stops both, each as on its own Ctrl+C, and an engine that already runs is used and left running
(`./start.sh --help` lists its options: `--shared`, `--port`, `--host`, `--no-browser`, `--preset`, `--engine-arg`).
Each program can also be started by hand (`engine/README.md`, "Running the engine on Linux" and "The gateway on
Linux"). The page is `http://127.0.0.1:8765/`."""),
])

edit("engine/README.md", [(
    """### The gateway on Linux

The gateway builds with its own presets in `../gateway`:""",
    """### Starting both on Linux

`start.sh` at the repository's root starts the engine and the gateway from the preset builds and opens the page; Ctrl+C,
closing the terminal, or either program ending stops both, each as on its own Ctrl+C (the engine ramps its output
down; the gateway closes its pages), and one that has not stopped 10 s later is ended outright. An engine that already
runs is used and left running. It needs `setsid` (package util-linux) and finds `pgrep` (procps) and `xdg-open`
(xdg-utils) when they are there; a missing one is named with what it costs.

```bash
./start.sh --shared
```

`--port`, `--host`, `--no-browser`, `--preset` (another preset build) and `--engine-arg ARG` (repeated) work as for the
package's launcher; `./start.sh --help` lists them.

### The gateway on Linux

The gateway builds with its own presets in `../gateway`:"""),
])
