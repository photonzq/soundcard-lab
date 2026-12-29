"""The FRA example's CSV of every row and the second FRA example that shows the run's progress,
frontend/examples/rest_fra_progress_example.py (plan Section 50.11 and Table 303; interfaces.md, Section 39), with the
stand-in check that runs both, the live check's runs, the package checks' lists and the examples' README, committed as
../si_prefix/commit_si_prefix.py commits: the shared files as HEAD's blobs plus this work's changed lines, reviewed
first and found again at the commit. Run from the repository's root:

    python commit_progress.py review <manifest.json>
    python commit_progress.py commit <manifest.json> <commit message file>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "si_prefix"))
import commit_si_prefix as c  # noqa: E402

c.SHARED[:] = [
    "frontend/examples/rest_fra_example.py", "frontend/examples/README.txt", "frontend/checks/remote_live_check.py",
    "packaging/package_check_windows.py", "packaging/package_check_linux.py", "notes/framework/interfaces.md",
    "notes/framework/framework_plan.md", "notes/framework/scripts_archive/README.md",
    "notes/framework/scripts_archive/remote_fra_example/standin_check.py",
]
c.OWN[:] = [
    "frontend/examples/rest_fra_progress_example.py",
    "notes/framework/scripts_archive/remote_fra_example/commit_progress.py",
]
c.BINARY.clear()

if __name__ == "__main__":
    c.main()
