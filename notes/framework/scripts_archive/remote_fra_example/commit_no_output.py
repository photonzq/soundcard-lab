"""The FRA examples' refusal to start with no output ticked and their guard against an external result (plan Section
50.11, the user's choice "Refuse up front"), with the stand-in check's cases, the examples' README and this index's
rows, committed as ../si_prefix/commit_si_prefix.py commits: the shared files as HEAD's blobs plus this work's
changed lines, reviewed first and found again at the commit. Run from the repository's root:

    python commit_no_output.py review <manifest.json>
    python commit_no_output.py commit <manifest.json> <commit message file>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "si_prefix"))
import commit_si_prefix as c  # noqa: E402

c.SHARED[:] = [
    "frontend/examples/rest_fra_example.py", "frontend/examples/rest_fra_progress_example.py",
    "frontend/examples/README.txt", "notes/framework/framework_plan.md", "notes/framework/scripts_archive/README.md",
    "notes/framework/scripts_archive/remote_fra_example/standin_check.py",
]
c.OWN[:] = ["notes/framework/scripts_archive/remote_fra_example/" + n for n in (
    "commit_no_output.py", "edit_index_rows15.py", "edit_index_progress.py", "edit_standin_no_output.py",
    "edit_index_no_output.py", "edit_index_edit_scripts.py")] + [
    "notes/framework/scripts_archive/si_prefix/edit_plan_1747_inline.py",
    "notes/framework/scripts_archive/si_prefix/edit_plan_1747_move.py"]
c.BINARY.clear()

if __name__ == "__main__":
    c.main()
