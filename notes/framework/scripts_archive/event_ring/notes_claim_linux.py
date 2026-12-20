"""Plan Section 107.6: the build and the checks on the Linux test computer at aecc8f09, in place of "a build and the
checks on Linux" among what was not done; and this script's index row. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
old = "of the last 1024 events was missing at the end of any run. Not done: a build and the checks on Linux.\n"
new = ("of the last 1024 events was missing at the end of any run. On the Linux test computer, at aecc8f09,\n"
       "`build.sh --run-checks` compiled with no warning and passed all 76 check programs, and `core_checks` passed 20\n"
       "runs out of 20; its four cores let the writers give up more events, 1706 over the 20 runs, and none was mixed.\n")
assert t.count(old) == 1
plan.write_text(t.replace(old, new), encoding="utf-8")
readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8")
anchor = "| `event_ring/commit_claim_built.py` |"
assert r.count(anchor) == 1 and "notes_claim_linux.py" not in r
e = r.index("\n", r.index(anchor)) + 1
r = r[:e] + ("| `event_ring/notes_claim_linux.py` | Plan Section 107.6: the run on the Linux test computer; this row; "
             "committed by `commit_claim_linux.py`. Argument: the repository root. | Historical |\n") + r[e:]
readme.write_text(r, encoding="utf-8")
print("Section 107.6 updated")
