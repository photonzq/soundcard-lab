"""One-off edit: plan Section 161.6, after the user asked whether the start's console line "status (error): no engine
running (no engine directory)" is expected: why the gateway logs it at a normal start (the launcher starts the gateway
once its engine holds the instance's lock, before the engine has opened its devices and published its directory),
when it is a fault, and three ways to treat it for the user's choice. No numbered item (a late subsection takes none).
With --readme, the scripts index gains the rows of this work's scripts after the last row of instances/.

    python plan_section_161_6.py PLAN
    python plan_section_161_6.py --readme README

PLAN and README are paths (the working file, or a copy of HEAD's text for the commit). Each old text must occur
exactly once.
"""
import sys

ANCHOR = """taken at the first engine's first step.

## 162. """

SECTION = """taken at the first engine's first step.

### 161.6 The gateway starts before the engine's directory, so a normal start logs "no engine running" once

The user asked whether the start's console line `[gateway] status (error): no engine running (no engine directory)`
is expected. It is, as the start is built, and it is harmless when `[gateway] status (ok): engine found` follows. The
launcher starts the gateway as soon as its engine holds the instance's lock (`wait_claim` in `launcher/launcher.cpp`),
which is the engine's first step (`plat_init` in `engine/apps/engine_main.cpp`; before the user's choice A in 161.4 the
launcher did not wait at all). The engine then loads the FFT wisdom, opens its capture and render streams and makes its
mappings, and only then publishes its directory (`engine_dir_publish`), printing `directory:`, `control:` and
`commands:`. The gateway looks for the engine at the first pass of its loop and then once a second (`connect_engine` in
`gateway/src/gw_core.cpp`). A look that finds no directory sets the status "no engine running (no engine directory)"
at the level `error`, which the gateway logs once, as it logs every change of its status; the look that finds the
directory logs "engine found". The gap is the engine's own start, the wisdom and the devices: within a second or two
as a rule, longer for a device that is slow to open. A page opened within it shows the status in the error colour until
the engine is found. The line is a fault only when "engine found" never follows; the engine's own lines in the same
console then say why it stopped.

Three ways to treat it, for the user's choice:

- **A. Leave it as it is.** The line is a true account of the gateway's first look, and the next status line ends it.
- **B. The gateway calls a miss in its first seconds a wait.** While no engine has been found in the first 10 s after
  the gateway's start (the launcher's own wait, `kClaimSeconds`), the status reads "waiting for the engine to start" at
  the level `ok`; "no engine running" stays an error after those seconds, and when a running engine is lost. A normal
  start then shows no error in the console or on the page; a gateway started on its own, without an engine, says the
  error 10 s later than it does now.
- **C. The launcher waits for the engine's directory, not only its lock.** The gateway then finds the engine at its
  first look, but the page comes up only once the devices are open, and the launcher needs a limit of its own for an
  engine that never publishes its directory, such as one whose device does not open.
"""

ROWS_ANCHOR = "| `instances/readme_instance_lock.py` | These rows. Argument: this index's path. | Historical |\n"
ROWS = """| `instances/plan_section_161_6.py` | Plan Section 161.6: why a normal start logs "no engine running (no engine directory)" once (the gateway starts once the engine holds its lock, before the engine publishes its directory), when it is a fault, and three ways to treat it for the user; with `--readme`, these rows. Arguments: the plan's path, or `--readme` and this index's path. | Historical |
| `instances/commit_section_161_6.py` | Commits 161.6, its scripts and these rows through a private index, each shared file built from HEAD's text by `plan_section_161_6.py`, as `commit_instance_lock.py` does. Arguments: the repository root and the private index's path. | Historical |
"""


def edit(path, old, new):
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if t.count(old) != 1:
        sys.exit(f"{path}: not once ({t.count(old)}): {old[:70]}")
    t = t.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


def main():
    if sys.argv[1] == "--readme":
        edit(sys.argv[2], ROWS_ANCHOR, ROWS_ANCHOR + ROWS)
    else:
        edit(sys.argv[1], ANCHOR, SECTION + "\n## 162. ")


if __name__ == "__main__":
    main()
