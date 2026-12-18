"""interfaces.md Section 38.1: what the crash report gives in a release build (eight crash kinds on Windows and Linux,
with and without the report; how to read the frames; where the reports go; four faults found, open), and the archive
README's rows for scripts_archive/crash_report/. Each edit is applied to the committed text and to the working file, so
that another session's uncommitted edits elsewhere in the same files stay as they are. Arguments: the repository root
and a folder for the committed texts' new versions (interfaces.md and README.md)."""
import subprocess
import sys
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)

SEC = r"""
### 38.1 What a release build's report gives

A test program with the report built in, compiled as the release builds are (MSVC with `/O2 /Ob2 /MD` and no debug
information; GCC with `-O3`, stripped as the Linux package's programs are), was crashed in eight ways, each also
without the report (`scripts_archive/crash_report/`). The table gives whether a report came, and the exit code
(Windows) or status (Linux) without the report and with it.

| Crash | Windows: report | Windows: exit code without, with the report | Linux: report | Linux: status without, with |
|---|---|---|---|---|
| A null pointer written, main thread | yes | 0xC0000005, 0xC0000005 | yes | 139 (SIGSEGV), 139 |
| The same in another thread | yes | 0xC0000005, 0xC0000005 | yes | 139, 139 |
| An integer divided by zero | yes | 0xC0000094, 0xC0000094 | yes (SIGFPE) | 136, 136 |
| An uncaught C++ exception | yes, from the throw (exception 0xE06D7363), without the exception's text | 0xC0000409, 0xE06D7363 | yes, after the C++ runtime's own two lines with the text (SIGABRT) | 134, 134 |
| `abort()` | no | 0xC0000409, 0xC0000409 | yes (SIGABRT) | 134, 134 |
| A heap block freed twice | no | 0xC0000374, 0xC0000374 | yes (the C library aborts) | 134, 134 |
| A stack overflow, main thread | no | 0xC00000FD, 0xC0000005 | yes, on the handler's own stack | 139, 139 |
| A stack overflow, another thread | no | 0xC00000FD, 0xC0000005 | no | 139, 139 |

**Reading the frames.** On Windows the program's own frames give module and offset only, such as
`crash_kinds.exe+0x14b0`. The system's libraries name their frames from their export tables, by the nearest exported
function below the address, so a name inside a system library can be wrong: one frame of the thread case read
`ucrtbase.dll+0x2cd30 wcsrchr+0x150`, which lies in the C runtime's thread start, not in `wcsrchr`. The walk itself is
reliable on x64 without symbols, since every x64 program carries the unwind tables it uses. On Linux the first two
frames are the handler and the C library's return from the signal, and the third is the faulting place; only the
shared libraries' exported functions are named. The Linux package strips its programs, while the build folder keeps the
same build unstripped, which names the program's frames without lines (there is no debug information): `addr2line -f -C
-e <the unstripped program> 0x2b20` gave `null_write()` for a frame reported as `crash_kinds_stripped(+0x2b20)`. On
Windows the same build and a disassembler find the function; a map file written at the link would name it without
changing the program. An offset holds only for the build that reported it, and a function the compiler inlined shows as
the one it was inlined into.

**Where the reports go.** The engine and the gateway write to the launcher's console or terminal. On Windows the
launcher ends after a crash, and a console window it opened itself closes with it, so the report stays only when
`soundcardlab.exe` runs in a console of its own or with its output redirected; on Linux it stays in the terminal, or in
the file that the README's start line writes to. The recorder writes into its log in the recording folder.

**Faults found this way, open.**

1. A stack overflow on Windows ends with 0xC0000005 instead of 0xC00000FD, and without a report: the filter needs more
   stack than the overflowed thread has left, and faults itself.
2. An uncaught C++ exception on Windows ends with 0xE06D7363 instead of 0xC0000409, the code of the C runtime's
   `terminate()`: the report's filter replaces the C runtime's own instead of passing the exception on to it.
3. The gateway's reply for a recorder that ended before registering is the last line of its log; with a report in the
   log, that is the report's last frame rather than "no output (exit code 0xC0000005)".
4. On Windows `abort()` and heap corruption leave no report: Windows ends the process at once without the
   unhandled-exception filter. `abort()` raises SIGABRT before that, which a handler could report; heap corruption
   cannot be reported from inside the process. On Linux an overflow of a thread other than the main one is not reported,
   since only the main thread has the handler's stack.
"""

ROWS = [
    "| `crash_report/crash_kinds.cpp` | A test program with the crash report built in, crashed in one of eight ways (null write, the same in a thread, division by zero, an uncaught exception, `abort()`, a block freed twice, a stack overflow in the main thread or another), with the prefix `plain-` without the report (`interfaces.md`, Section 38.1). | Reusable |",
    "| `crash_report/crash_kinds_build.cmd` | Builds `crash_kinds.exe` with the repository's crash report as the release builds are (MSVC `/O2 /Ob2 /MD`, no debug information). Arguments: the repository root and an output folder. | Reusable |",
    "| `crash_report/crash_kinds_run.py` | Runs every crash kind without and with the report and prints the exit code or status and the report's line count. Argument: the built program. | Reusable |",
    "| `crash_report/crash_kinds_linux.sh` | On the Linux machine: builds with `g++ -O3`, strips a copy as the package does, runs every kind, and names the stripped copy's program frames from the unstripped build with `addr2line`. Argument: the repository root. | Reusable |",
    "| `crash_report/notes_crash_report_release.py` | `interfaces.md` Section 38.1 and these rows, applied to the committed text and to the working file alike. Arguments: the repository root and a folder for the committed texts' new versions. | `interfaces.md` |",
]


def head_text(rel):
    return subprocess.run(["git", "-C", str(root), "show", f"HEAD:{rel}"], capture_output=True, check=True).stdout.decode("utf-8")


def add_section(s):
    a = "\n## References\n"
    i = s.index("## 38. A crash's report on the error output")
    j = s.index(a, i)
    assert s.count("### 38.1 ") == 0
    return s[:j] + "\n" + SEC.strip("\n") + "\n" + s[j:]


def add_rows(s):
    nl = "\r\n" if "\r\n" in s else "\n"
    lines = s.split(nl)
    k = [i for i, l in enumerate(lines) if l.startswith("| `rec_trigger/merge_main_layout11.py` |")]
    assert len(k) == 1
    return nl.join(lines[:k[0] + 1] + ROWS + lines[k[0] + 1:])


for rel, fn, name in (("notes/framework/interfaces.md", add_section, "interfaces.md"),
                      ("notes/framework/scripts_archive/README.md", add_rows, "README.md")):
    committed = fn(head_text(rel))
    (out / name).write_bytes(committed.encode("utf-8"))
    p = root / rel
    work = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in work
    w = fn(work.replace("\r\n", "\n")) if crlf else fn(work)
    if crlf:
        w = w.replace("\n", "\r\n")
    p.write_bytes(w.encode("utf-8"))
print("ok")
