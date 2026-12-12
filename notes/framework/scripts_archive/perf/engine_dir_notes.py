"""interfaces.md Sections 3 and 27.1: the engine withdraws its directory when it stops (process number 0 written, the
name removed on Linux), which replaces the rule that left the directory's name in place on Linux; the clients' check of
the engine's process. performance_review.md, "Found on the way": the leftover directory fixed.

    python engine_dir_notes.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("notes/framework/interfaces.md", [
("""name, `Local\\scm-engine` (the prefix `scm` is a placeholder until the program has a name). The engine creates it, or
opens the one an earlier run left behind while a client still held it, and overwrites it at start-up.""",
 """name, `Local\\scm-engine` (the prefix `scm` is a placeholder until the program has a name). The engine creates it, or
opens the one an earlier run left behind while a client still held it, and overwrites it at start-up. When it stops it
withdraws the entry (`engine_dir_withdraw`): if the entry still names it, it writes 0 into `engine_pid`, so that a client
still holding the mapping reads that no engine runs, and on Linux it removes the mapping's name (Section 27.1)."""),
("""The mapping is 4096 bytes long. A client reads it under the sequence count, then attaches to the two mappings it
names and checks that the control header's process ID equals `engine_pid`.""",
 """The mapping is 4096 bytes long. A client reads it under the sequence count, checks that a process with the number
`engine_pid` runs (0 never does; a crashed engine's number no longer does), then attaches to the two mappings it names
and checks that the control header's process ID equals `engine_pid`. The gateway (`gateway/src/engine_link.cpp`) and
the client package (`scm_client/engine.py`, `process_running`) do so; both say "the engine named in the directory has
stopped" otherwise."""),
("""An object stays in `/dev/shm` until its name is removed, whoever still maps it, and this makes two rules that Windows
does not need. The directory mapping is opened if it exists, and its name is left in place when the engine stops, as a
client's handle keeps the mapping on Windows, so that a client holding it sees the next engine's entry. And an engine
that ended without stopping (a crash, `SIGKILL`) leaves its objects behind: the next engine of the same user removes,
at its start, every object named `<prefix>-<kind>-<pid>-…`, `<kind>` three letters, whose process no longer runs, and
prints how many it removed. A mapping is refused if its object belongs to another user.""",
 """An object stays in `/dev/shm` until its name is removed, whoever still maps it, and this makes two rules that Windows
does not need. The directory mapping is opened if it exists, and the engine removes its name when it stops, after
writing 0 into its `engine_pid` (Section 3): a stopped engine leaves nothing in `/dev/shm`, a client still holding the
old mapping reads that no engine runs, and a client finds the next engine by opening the name again, as it does at
every connection. (Before, the name was left in place, as a client's handle keeps the mapping on Windows, and every
stopped engine left `/scm-<uid>-engine` behind.) And an engine that ended without stopping (a crash, `SIGKILL`) leaves
its objects behind, the directory naming a process that no longer runs: clients check that process (Section 3), the
next engine overwrites the directory, and at its start it removes every object named `<prefix>-<kind>-<pid>-…`,
`<kind>` three letters, whose process no longer runs, and prints how many it removed. A mapping is refused if its
object belongs to another user. Checks: `platform_checks` (`check_engine_directory`), `engine_link_check`,
`frontend/checks/engine_client_check.py`."""),
])

edit("notes/framework/performance_review.md", [(
"""On Linux the engine leaves its directory object `/dev/shm/scm-<uid>-engine` behind when it stops, also after a clean
stop; on Windows the named mapping goes with the process. Its stale removal (`shm_remove_stale`) handles the other
objects only. The gateway's `recorder_check` then fails ("synthetic engine created (requires the directory to be
free)") after any engine has run, until the object is removed.""",
"""On Linux the engine left its directory object `/dev/shm/scm-<uid>-engine` behind when it stopped, also after a clean
stop; on Windows the named mapping goes with the process. Its stale removal (`shm_remove_stale`) handles the other
objects only. The gateway's `recorder_check` then failed ("synthetic engine created (requires the directory to be
free)") after any engine had run, until the object was removed. The engine now withdraws its directory when it stops
(process number 0 written into it, and on Linux its name removed), and the gateway and the client package refuse a
directory whose process does not run, which covers a crash (interfaces.md, Sections 3 and 27.1).""")])
