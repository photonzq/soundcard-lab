"""Inserts plan Section 161 (two copies started close together share instance 1: the race, its causes and the ways
out, design) into notes/framework/framework_plan.md: the text of section_161.md beside this script after Section 160,
the end of the plan; the references [LX9] and [LX10] after [LX8], and [W23] to [W25] after [W22]; and a paragraph at
the end of Section 148.8 that names Section 161. Each anchor must occur exactly once, and nothing of it may be there.

    python plan_section_161.py PLAN

PLAN is the plan's path (the working file, or a copy of HEAD's text for the commit).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

LX = """- [LX9] Linux man-pages 6.20 (2026-02-08), flock(2): a lock belongs to an open file description and is let go by
  `LOCK_UN` or when all descriptors of that description are closed; with `LOCK_NB` a request on a held lock fails with
  `EWOULDBLOCK`; descriptors made by fork(2) or dup(2) refer to the same lock, and the lock is kept across execve(2);
  read 26 December 2026. https://man7.org/linux/man-pages/man2/flock.2.html
- [LX10] The Open Group Base Specifications Issue 8, IEEE Std 1003.1-2024, `_Exit` and `_exit`: the consequences of
  process termination, which hold for termination "caused by any reason", a signal included (its rationale), the first
  being that every file descriptor open in the process is closed; read 26 December 2026.
  https://pubs.opengroup.org/onlinepubs/9799919799/functions/_exit.html
"""

W = """- [W23] Microsoft, Mutex Objects (Win32 synchronization, updated 15 April 2025): a mutex is signaled while no thread
  owns it and nonsignaled while one does; one whose owning thread ends without letting it go is abandoned, and a
  waiting thread gets it while the wait returns `WAIT_ABANDONED`; threads of other processes open a named mutex by its
  name; read 26 December 2026. https://learn.microsoft.com/en-us/windows/win32/sync/mutex-objects
- [W24] Microsoft, CreateMutexW function (synchapi.h, updated 20 November 2024): with the name of an existing mutex it
  returns a handle to that mutex and `GetLastError` gives `ERROR_ALREADY_EXISTS`, `bInitialOwner` then being ignored;
  a "Local" prefix for the session's namespace; the system closes the handle when the process ends, and the mutex goes
  with its last handle; read 26 December 2026.
  https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-createmutexw
- [W25] Microsoft, WaitForSingleObject function (synchapi.h, updated 20 November 2024): with a timeout of zero it
  returns at once; `WAIT_TIMEOUT` when the time-out passes with the object nonsignaled; `WAIT_ABANDONED` for a mutex
  whose owning thread ended without letting it go, ownership then granted to the caller; read 26 December 2026.
  https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject
"""

POINTER_ANCHOR = ("interfaces.md Sections 3, 8.9 and 27.1, the lock-in history's and the Meters log's folders and the "
                  "enhancements journal;\n`gateway/README.md`, `engine/README.md`, `BUILDING.md` and the packages' "
                  "READMEs.\n")
POINTER = ("\nLinux's package check ran its runs 6 to 9 at efff5556, 1ff16dfe and 22949651, all 144 checks passing, "
           "at 22949651 in a\nsecond run after a first had failed cases 7 and 8. Section 161 reads the two races "
           "behind that failure, two copies\nstarted close together that both take instance 1 and an engine stopped "
           "before it catches Ctrl+C, and sets out the\nways out.\n")


def entry_end(t, label):
    """The index just past the reference entry `- [label] ...` and its indented continuation lines."""
    start = t.index(f"\n- [{label}] ") + 1
    i = t.index("\n", start) + 1
    while t.startswith("  ", i):
        i = t.index("\n", i) + 1
    return i


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if "\n## 161. " in t or "- [LX9] " in t or "- [W23] " in t:
        sys.exit(f"{path}: Section 161 or its references are there already")
    for label in ("LX8", "W22"):
        if t.count(f"\n- [{label}] ") != 1:
            sys.exit(f"{path}: [{label}] occurs {t.count(chr(10) + '- [' + label + '] ')} times")
    if t.count(POINTER_ANCHOR) != 1:
        sys.exit(f"{path}: Section 148.8's last paragraph occurs {t.count(POINTER_ANCHOR)} times")
    i = entry_end(t, "LX8")
    t = t[:i] + LX + t[i:]
    i = entry_end(t, "W22")
    t = t[:i] + W + t[i:]
    t = t.replace(POINTER_ANCHOR, POINTER_ANCHOR + POINTER)
    section = (HERE / "section_161.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    t = t.rstrip("\n") + "\n\n" + section + "\n"
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("inserted Section 161, [LX9]-[LX10], [W23]-[W25] and the pointer in 148.8 into", path)


if __name__ == "__main__":
    main()
