"""framework_plan.md Sections 37.4 and 37.5 and interfaces.md Section 27.5 after the gateway and the recorder were
built and checked on Linux, and the check library ported. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"


def edit(rel, old, new):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    assert s.count(old) == 1, (rel, old[:70])
    p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


edit(PLAN,
     "`shm_open` and `mmap`, the folders under the user's home, `fork` and `exec` for the recorder with `SIGTERM` as its stop,\n"
     "and signal handlers. CivetWeb and yyjson build on Linux as they are.\n",
     "`shm_open` and `mmap`, the folders under the user's home, `fork` and `exec` for the recorder with `SIGTERM` as its stop,\n"
     "and signal handlers. CivetWeb and yyjson build on Linux as they are.\n\n"
     "Most of those blocks had their POSIX branch from the start, and the gateway, the recorder and the gateway's check\n"
     "programs built on the Linux machine with gcc 13.3 and HDF5 1.10 without an error. What Linux still lacked was the\n"
     "recorder's process and its stop, now built as follows (interfaces.md, Section 27.5). The gateway starts the recorder\n"
     "beside its own program (`/proc/self/exe`) with `posix_spawn`, in a session of its own (`POSIX_SPAWN_SETSID`, so that\n"
     "the gateway's Ctrl+C does not reach it), with its output in `NAME.log`, no input, and the default signal mask; a\n"
     "recorder that outlives the gateway's four-second wait for its registration is waited for by a thread, so that it\n"
     "leaves no zombie. The recorder's stop is `SIGTERM`, which it catches and treats as the named event; the gateway and\n"
     "`recorder --stop PID` send it only to a process whose status file is in the status folder and whose program is the\n"
     "recorder (`/proc/PID/comm`), since `SIGTERM` to any other process of the user's would end that one. The status folder\n"
     "is `soundcard-recorder` in the user's runtime folder (`$XDG_RUNTIME_DIR`, `/run/user/<uid>`), whose contents end with\n"
     "the user's last session, as the status files name processes that run. The gateway itself blocks `SIGINT` and\n"
     "`SIGTERM` in all its threads and takes them in one thread of its own, which stops it as Ctrl+C does on Windows, and it\n"
     "ignores `SIGPIPE`, which a page that went away mid-write would otherwise raise.\n")

edit(PLAN,
     "The engine's five check programs run on Linux already (above). The Python harness that drives the live checks attaches\n"
     "to the engine's mappings through the check library (`frontend/scm_client`), which opens POSIX objects in `/dev/shm` on\n"
     "Linux. The render checks start a headless browser: Microsoft Edge on Windows, Google Chrome on the Linux machine.\n",
     "The engine's five check programs run on Linux already (above). The Python harness that drives the live checks attaches\n"
     "to the engine's mappings through the check library (`frontend/scm_client`), which opens POSIX objects in `/dev/shm` on\n"
     "Linux. The render checks start a headless browser: Microsoft Edge on Windows, Google Chrome on the Linux machine.\n\n"
     "The check library opens a mapping by name on both systems (`shm.py`; Python's `SharedMemory` adds the leading slash\n"
     "itself on Linux), takes the directory's name from the user's id (`engine.py`), and loads `libshm_access.so` from the\n"
     "Linux presets' build trees (`atomics.py`).\n\n"
     "The gateway's 15 check programs (`gateway/checks`) were run on both systems. On Windows all pass. On Linux 12 pass in\n"
     "full, the recorder's among them, which was Windows-only before and now starts a recorder process, stops it with\n"
     "`SIGTERM` and checks its files (27 checks). Three fail where they compare with the reference data that the Python\n"
     "gateway wrote on Windows (Section 36.9), not where the gateway's behaviour differs:\n\n"
     "- `files_check`, 73 of 316: paths written with `/` where the references have `\\`, files written with LF where\n"
     "  Python wrote CRLF (and file sizes that differ by one byte a line for that reason), and one number in an FRA file,\n"
     "  24.00907468880581 where the reference has 24.009074688805814, one unit in the last place apart.\n"
     "- `impedance_check`, 11 of 1835: the same line ends in the saved sets, and Linux's text of a missing file, \"[Errno 2]\n"
     "  No such file or directory\", where the references have Windows' \"[WinError 2] The system cannot find the file\n"
     "  specified\".\n"
     "- `eqfit_check`, 1 of 121: a two-shelf fit at 96 kHz ends at a cost of 4.94 where Python's spread allows 18.3 ± 5.24;\n"
     "  the fit found a better minimum by a different path, as the last-place differences of the system's mathematical\n"
     "  library lead it.\n\n"
     "Making these three compare as the system writes (the separator, the line end and the error text taken from the\n"
     "system, numbers compared within a unit in the last place) is the open step of the checks on Linux.\n")

edit(IFACE,
     "- The recorder runs as a child process started with `fork` and `exec`; `SIGTERM` is its stop, in place of the named\n"
     "  event `Local\\scm-rec-stop-<pid>`, and it closes its files as it does on that event.\n",
     "- The recorder runs as a child process started with `posix_spawn` (a `fork` and `exec`) from the gateway's own folder,\n"
     "  in a session of its own, its output in `NAME.log`. `SIGTERM` is its stop, in place of the named event\n"
     "  `Local\\scm-rec-stop-<pid>`, and it closes its files as it does on that event. The gateway and `recorder --stop PID`\n"
     "  send it only to a process that has `PID.json` in the status folder and whose program is the recorder.\n"
     "- The status folder of Section 15.5 is `soundcard-recorder` in the user's runtime folder `$XDG_RUNTIME_DIR`\n"
     "  (`/run/user/<uid>`), or in `~/.local/state` where that is not set.\n"
     "- `SIGINT` and `SIGTERM` stop the gateway as Ctrl+C does on Windows.\n")
print("ok")

# Added after the probe runs on Linux: a paragraph before "Making these three compare ..." in Section 37.5 with the
# block records' agreement in three modes and the open item of event-driven capture on the HDA card (two periods per
# wake-up; waking at half a period, tried in alsa_stream.cpp and undone, changed nothing).
