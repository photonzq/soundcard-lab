"""interfaces.md, Section 38.1: the build and the checks on the Linux test computer at 2a06da12, after the Windows result
of the fault 4 fix; and this script's index row. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "notes/framework/interfaces.md"
t = p.read_text(encoding="utf-8")
old = ("  SIGSEGV report. On Windows all 76 check programs passed, `crash_report_check` among them with no failure, and the\n"
       "  build gave no compiler warning.\n")
new = ("  SIGSEGV report. On Windows all 76 check programs passed, `crash_report_check` among them with no failure, and the\n"
       "  build gave no compiler warning. On the Linux test computer, at 2a06da12, `build.sh --run-checks` also compiled\n"
       "  with no warning and passed all 76 check programs, `crash_report_check` with no failure.\n")
assert t.count(old) == 1
p.write_text(t.replace(old, new), encoding="utf-8")
r = root / "notes/framework/scripts_archive/README.md"
u = r.read_text(encoding="utf-8")
anchor = "| `crash_abort/commit_fault4_fixed.py` |"
assert u.count(anchor) == 1 and "notes_fault4_linux.py" not in u
e = u.index("\n", u.index(anchor)) + 1
u = u[:e] + ("| `crash_abort/notes_fault4_linux.py` | interfaces.md Section 38.1: the run on the Linux test computer; this row; "
             "committed by `commit_fault4_linux.py`. Argument: the repository root. | Historical |\n") + u[e:]
r.write_text(u, encoding="utf-8")
print("Section 38.1 updated")
