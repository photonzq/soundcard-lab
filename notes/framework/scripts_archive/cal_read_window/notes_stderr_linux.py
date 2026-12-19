"""Plan Section 95.11: the build and the checks on the Linux test computer at 7777596e, in place of "a build and the
checks on Linux" among what was not done; and this script's index row. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
old = ("The clipped reading's reply now has the standard error before \"; the input clipped\", and the check looks for\n"
       "both. Not done: a build and the checks on Linux, and a reading of a live tone.")
new = ("The clipped reading's reply now has the standard error before \"; the input clipped\", and the check looks for\n"
       "both. On the Linux test computer, at 7777596e, `build.sh --run-checks` also compiled with no warning and all 70\n"
       "check programs passed, `calibration_check` with its 489 checks and the page checks among them. Not done: a\n"
       "reading of a live tone.")
assert t.count(old) == 1
plan.write_text(t.replace(old, new), encoding="utf-8")

readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8")
anchor_row = "| `cal_read_window/commit_stderr.py` |"
assert r.count(anchor_row) == 1 and "notes_stderr_linux.py" not in r
end = r.index("\n", r.index(anchor_row)) + 1
r = r[:end] + ("| `cal_read_window/notes_stderr_linux.py` | Plan Section 95.11: the build and the checks on the Linux test "
               "computer; this row. Argument: the repository root. | Historical |\n") + r[end:]
readme.write_text(r, encoding="utf-8")
print("Section 95.11 updated")
