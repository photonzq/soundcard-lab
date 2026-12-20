"""interfaces.md, Section 38: the SIGABRT and invalid-parameter handlers on Windows as built. The section's opening names
them; 38.1's list says fault 4 is fixed in part; a paragraph after the further probe says what was built and what the
check found; and the index rows. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "notes/framework/interfaces.md"
t = p.read_text(encoding="utf-8")
assert "**Fault 4 fixed for" not in t
pairs = [
    ("The report runs inside a process that has already failed and is therefore best effort: on Windows\n"
     "an unhandled-exception filter walks the stack with DbgHelp, which may allocate;",
     "The report runs inside a process that has already failed and is therefore best effort: on Windows\n"
     "an unhandled-exception filter, a SIGABRT handler and an invalid-parameter handler walk the stack with DbgHelp,\n"
     "which may allocate;"),
    ("Windows and on the Linux machine; the fourth is open.",
     "Windows and on the Linux machine; the fourth is fixed in part, for `abort()` and invalid arguments (below)."),
    ("alone, with the sending process named for a sent signal. An overflow of a thread other than the main one remains\n"
     "unreported on Linux, as above.\n",
     "alone, with the sending process named for a sent signal. An overflow of a thread other than the main one remains\n"
     "unreported on Linux, as above.\n\n"
     "**Fault 4 fixed for `abort()` and invalid arguments.** The user asked for the SIGABRT and the invalid-parameter\n"
     "handlers on Windows. `crash_report_install` now also sets `signal(SIGABRT, …)` and\n"
     "`_set_invalid_parameter_handler` (`engine/src/crash_report.cpp`).\n\n"
     "- **What each handler writes.** Each captures the current context with `RtlCaptureContext` and writes a first line,\n"
     "  \"crash: abort() (SIGABRT), thread N\" or \"crash: invalid parameter in a C library call, thread N\" (with the\n"
     "  expression, function, file and line where the runtime gives them, in debug builds only). Then come the registers\n"
     "  and the stack walk, as after an exception. The first frames are the report's own and the C runtime's, then the\n"
     "  caller's.\n"
     "- **The opt-in dump.** With `SCM_CRASH_DUMP` set, the dump is written as after an exception, with an exception record\n"
     "  of `STATUS_FATAL_APP_EXIT` (0x40000015), the code `abort()` reports to the system.\n"
     "- **How the process ends.** The SIGABRT handler returns, so that `abort()` ends the process as before. The\n"
     "  invalid-parameter handler calls `abort()`, so that the program ends as it did rather than going on with the call's\n"
     "  error return. The exit code stays 0xC0000409 in each case.\n"
     "- **One report per process.** The exception filter and both handlers share one flag. An uncaught exception, whose\n"
     "  filter reports and whose `terminate()` then calls `abort()`, and an invalid argument, whose handler calls `abort()`,\n"
     "  each give one report.\n"
     "- **The check.** `crash_report_check` adds `abort()` and an invalid argument to its copies. On Windows it checks each\n"
     "  report's first line, the registers and frames for `abort()`, one report each, the uncaught exception's single\n"
     "  report, and the exit code 0xC0000409. On Linux it checks `abort()`'s SIGABRT report and the invalid argument's\n"
     "  SIGSEGV report. On Windows all 76 check programs passed, `crash_report_check` among them with no failure, and the\n"
     "  build gave no compiler warning.\n"
     "- **Still open.** The exception's type and message on Windows, which a terminate handler could add. The Linux\n"
     "  report's \"address\" for a sent signal. A thread other than the main one overflowing its stack on Linux. Heap\n"
     "  corruption and the stack cookie's check on Windows, which no handler inside the process reaches.\n"),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_text(t, encoding="utf-8")

r = root / "notes/framework/scripts_archive/README.md"
u = r.read_text(encoding="utf-8")
anchor = "| `crash_abort/commit_fault4.py` |"
assert u.count(anchor) == 1 and "notes_fault4_fixed.py" not in u
e = u.index("\n", u.index(anchor)) + 1
u = u[:e] + ("| `crash_abort/notes_fault4_fixed.py` | interfaces.md Section 38: the SIGABRT and invalid-parameter handlers as "
             "built and checked; and these rows. Argument: the repository root. | Historical |\n"
             "| `crash_abort/commit_fault4_fixed.py` | The commit of `crash_report.cpp`, `crash_report.h`, "
             "`crash_report_check.cpp`, that note and these scripts through a temporary index. | Historical |\n") + u[e:]
r.write_text(u, encoding="utf-8")
print("interfaces.md Section 38 updated")
