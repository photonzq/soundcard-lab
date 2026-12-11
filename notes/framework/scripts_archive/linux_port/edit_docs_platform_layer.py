"""interfaces.md Section 27.1 and framework_plan.md Section 37.3 after the platform layer was built (Section 37.3).
Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, old, new):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    assert s.count(old) == 1, (rel, old[:60])
    p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")


edit("notes/framework/interfaces.md",
     "user's id keeps each user's engine apart. The engine creates the objects with mode 0600, for the owner alone, and\n"
     "removes them with `shm_unlink` when it stops.\n",
     "user's id keeps each user's engine apart. The engine creates the objects with mode 0600, for the owner alone, and\n"
     "removes them with `shm_unlink` when it stops.\n\n"
     "An object stays in `/dev/shm` until its name is removed, whoever still maps it, and this makes two rules that Windows\n"
     "does not need. The directory mapping is opened if it exists, and its name is left in place when the engine stops, as a\n"
     "client's handle keeps the mapping on Windows, so that a client holding it sees the next engine's entry. And an engine\n"
     "that ended without stopping (a crash, `SIGKILL`) leaves its objects behind: the next engine of the same user removes,\n"
     "at its start, every object named `<prefix>-<kind>-<pid>-…`, `<kind>` three letters, whose process no longer runs, and\n"
     "prints how many it removed. A mapping is refused if its object belongs to another user.\n")

edit("notes/framework/framework_plan.md",
     "   of their own (interfaces.md, Section 27.1). The objects are created for the owner alone (mode 0600) and removed with\n"
     "   `shm_unlink` when the engine stops.\n",
     "   of their own (interfaces.md, Section 27.1). The objects are created for the owner alone (mode 0600) and removed with\n"
     "   `shm_unlink` when the engine stops. Since an object outlives every process that maps it, the directory's name is\n"
     "   kept when the engine stops, as a client's handle keeps it on Windows, and the objects of an engine that ended\n"
     "   without stopping are removed by the next one at its start.\n")

edit("notes/framework/framework_plan.md",
     "6. **Windows' processing.** Linux applies no system effects to a PCM,",
     "6. **Windows' processing.** Linux applies no system effects to a PCM,")  # anchor check only

edit("notes/framework/framework_plan.md",
     "   one, read once a second into the same fields.\n\n### 37.4 The gateway and the recorder",
     "   one, read once a second into the same fields.\n\n"
     "The engine reaches these through four headers, each with a Windows and a Linux file behind it: `platform.h` (the\n"
     "names' prefix, the process id, the clocks, sleeping, the console's stop, a stream thread's set-up, UTF-8 for the\n"
     "endpoints' identifiers; `platform_win.cpp`, `platform_posix.cpp`), `shm.h` (the mappings; `shm_win.cpp`,\n"
     "`shm_posix.cpp`), `sysfx.h` (the enhancements switch; `wasapi_sysfx.cpp`, and `sysfx_none.cpp`, which refuses every\n"
     "change) and `audio.h` (the streams and devices under one set of names, `audio_open`, `audio_capture_loop` and so on;\n"
     "WASAPI, or ALSA in `alsa_stream.cpp`). The settings, readings and device records both audio layers share are in\n"
     "`stream_types.h`. With these the engine's own files, the host, the directory and the device list, have no\n"
     "operating-system call left. A check program, `platform_checks` (`scripts_archive/engine_diagnostics`), checks the\n"
     "layer on both systems: the prefix, the clocks against the C library's, a process that runs and one that cannot,\n"
     "UTF-8 round trips with non-Latin text, identifiers too long for their buffer refused, the shared memory (a new mapping\n"
     "zero-filled, a name that exists refused, a client's write seen by the creator, the name gone after close), and on\n"
     "Linux the directory's name kept, a stale object removed while a running process's stays, and the stop signals. All\n"
     "its checks pass on Windows and on the Linux machine.\n\n### 37.4 The gateway and the recorder")
print("ok")
