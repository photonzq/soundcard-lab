"""interfaces.md Section 38 and 38.1 after faults 1 to 3 were fixed: Section 38's ending of a crash (the one-line stack
overflow, the C runtime's filter next), the table's Windows rows measured again with the fixed report, and the fault
list (1 to 3 fixed and how, 4 open); plus the archive README's rows for the fix scripts. Each edit is applied to the
committed text and to the working file, so that another session's uncommitted edits elsewhere in them stay. Arguments:
the repository root and a folder for the committed texts' new versions."""
import subprocess
import sys
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)

PAIRS = [
    ("""`backtrace_symbols_fd()`, which do not allocate. Afterwards the crash goes on as before, so the exit code (Windows,
0xC0000005 for an access violation) or the signal (Linux) stays the crash's own. The recorder's error output is its log""",
     """`backtrace_symbols_fd()`, which do not allocate. A stack overflow on Windows gets one line without the stack walk, since
the overflowed thread has no stack left for it. Afterwards the crash goes on as before: on Windows the filter the report
replaced, the C runtime's, takes the exception next, so the exit code stays the crash's own (0xC0000005 for an access
violation, 0xC00000FD for a stack overflow, 0xC0000409 for an uncaught C++ exception, which the C runtime ends with
`terminate()`); on Linux the signal's default action ends the program. The recorder's error output is its log"""),
    ("""without the report (`scripts_archive/crash_report/`). The table gives whether a report came, and the exit code
(Windows) or status (Linux) without the report and with it.""",
     """without the report (`scripts_archive/crash_report/`). The table gives whether a report came, and the exit code
(Windows) or status (Linux) without the report and with it, with faults 1 and 2 below fixed."""),
    ("""| An uncaught C++ exception | yes, from the throw (exception 0xE06D7363), without the exception's text | 0xC0000409, 0xE06D7363 |""",
     """| An uncaught C++ exception | yes, from the throw (exception 0xE06D7363), without the exception's text | 0xC0000409, 0xC0000409 |"""),
    ("""| A stack overflow, main thread | no | 0xC00000FD, 0xC0000005 |""",
     """| A stack overflow, main thread | one line, without the stack | 0xC00000FD, 0xC00000FD |"""),
    ("""| A stack overflow, another thread | no | 0xC00000FD, 0xC0000005 |""",
     """| A stack overflow, another thread | one line, without the stack | 0xC00000FD, 0xC00000FD |"""),
    ("""**Faults found this way, open.**

1. A stack overflow on Windows ends with 0xC0000005 instead of 0xC00000FD, and without a report: the filter needs more
   stack than the overflowed thread has left, and faults itself.
2. An uncaught C++ exception on Windows ends with 0xE06D7363 instead of 0xC0000409, the code of the C runtime's
   `terminate()`: the report's filter replaces the C runtime's own instead of passing the exception on to it.
3. The gateway's reply for a recorder that ended before registering is the last line of its log; with a report in the
   log, that is the report's last frame rather than "no output (exit code 0xC0000005)".
4. On Windows""",
     """**Faults found this way.** The first three are fixed, and `gateway/checks/crash_report_check.cpp` checks each, on
Windows and on the Linux machine; the fourth is open.

1. A stack overflow on Windows ended with 0xC0000005 instead of 0xC00000FD, and without a report: the filter needed more
   stack than the overflowed thread had left, and faulted itself. For a stack overflow the filter now writes one line
   from a static buffer with `WriteFile`, "crash: exception 0xC00000FD (stack overflow) at 00007FF60D8F14DA; no stack
   walk", and keeps the stack walk in a function of its own that an overflow never reaches; the exit code is 0xC00000FD
   again, in the main thread and in another.
2. An uncaught C++ exception on Windows ended with 0xE06D7363 instead of 0xC0000409, the code of the C runtime's
   `terminate()`: the report's filter replaced the C runtime's own. It now hands every exception on to the filter it
   replaced, after its report, so that every exit code is the one without the report.
3. The gateway's reply for a recorder that ended before registering was the last line of its log, with a report there
   the report's last frame. It now names the report's first line and the log that holds the stack, such as "rec did
   not record: crash: exception 0xC0000005 at 00007FF663A42196, thread 31044; the stack is in
   rec-armed-20261217-142305.log" (`rec_log_reason` in `record_files.h`, from the log's last 16 KiB); without a report
   it gives the log's last line that is not blank, as before, and "no output (exit code …)" for an empty log.
4. On Windows"""),
]

ROWS = [
    "| `crash_report/fix_crash_report_1_3.py` | Faults 1 to 3 of `interfaces.md` Section 38.1 fixed: the one-line stack overflow on Windows, the C runtime's filter after the report, the gateway's reply naming the report's first line (`rec_log_reason`). Argument: the repository root. | Historical |",
    "| `crash_report/fix_linux_warnings.py` | The Linux build's warnings in this work: `record.cpp`'s `Job` aggregate with every field, and `crash_report_check.cpp`'s unused variable and unfilled buffer. Argument: the repository root. | Historical |",
    "| `crash_report/crash_report_build.cmd` | Builds the engine and the gateway with its checks, release, from a folder of the sources into `%LOCALAPPDATA%\\soundcard-engine-build\\crash-report-engine` and `crash-report-gateway`. Argument: the sources' root. | Reusable |",
    "| `crash_report/notes_crash_report_fixes.py` | `interfaces.md` Sections 38 and 38.1 after the fixes, and these rows, applied to the committed text and to the working file alike. Arguments: the repository root and a folder for the committed texts' new versions. | `interfaces.md` |",
]


def head_text(rel):
    return subprocess.run(["git", "-C", str(root), "show", f"HEAD:{rel}"], capture_output=True, check=True).stdout.decode("utf-8")


def fix_text(s):
    for a, b in PAIRS:
        assert s.count(a) == 1, a[:70]
        s = s.replace(a, b)
    return s


def add_rows(s):
    lines = s.split("\n")
    k = [i for i, l in enumerate(lines) if l.startswith("| `crash_report/notes_crash_report_release.py` |")]
    assert len(k) == 1
    return "\n".join(lines[:k[0] + 1] + ROWS + lines[k[0] + 1:])


for rel, fn, name in (("notes/framework/interfaces.md", fix_text, "interfaces.md"),
                      ("notes/framework/scripts_archive/README.md", add_rows, "README.md")):
    (out / name).write_bytes(fn(head_text(rel)).encode("utf-8"))
    p = root / rel
    work = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in work
    w = fn(work.replace("\r\n", "\n"))
    p.write_bytes((w.replace("\n", "\r\n") if crlf else w).encode("utf-8"))
print("ok")
