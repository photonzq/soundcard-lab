"""The REST live check's expectation of the stepped sine's rows raised from thirteen to fifteen once H_r's gain and
phase were added (plan Sections 50.11 and 175.8; interfaces.md, Section 13.13), committed as
../si_prefix/commit_si_prefix.py commits: the shared files as HEAD's blobs plus this work's changed lines, reviewed
first and found again at the commit. Run from the repository's root:

    python commit_rows15.py review <manifest.json>
    python commit_rows15.py commit <manifest.json> <commit message file>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "si_prefix"))
import commit_si_prefix as c  # noqa: E402

c.SHARED[:] = ["frontend/checks/remote_live_check.py", "notes/framework/framework_plan.md",
               "notes/framework/scripts_archive/README.md"]
c.OWN[:] = ["notes/framework/scripts_archive/remote_fra_example/commit_rows15.py"]
c.BINARY.clear()

if __name__ == "__main__":
    c.main()
