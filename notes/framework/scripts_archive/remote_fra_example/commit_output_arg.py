"""The REST FRA examples without --output (edit_drop_output_arg.py, edit_standin_output.py), with their notes, committed
as ../si_prefix/commit_si_prefix.py commits: the shared files as HEAD's blobs plus this work's changed lines, reviewed
first and found again at the commit. Run from the repository's root:

    python commit_output_arg.py review <manifest.json>
    python commit_output_arg.py commit <manifest.json> <commit message file>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "si_prefix"))
import commit_si_prefix as c  # noqa: E402

c.SHARED[:] = [
    "frontend/examples/rest_fra_example.py", "frontend/examples/rest_fra_progress_example.py",
    "frontend/examples/README.txt", "notes/framework/scripts_archive/remote_fra_example/standin_check.py",
    "notes/framework/framework_plan.md", "notes/manual/ch09_fra_page.md", "notes/manual/source_map.md",
    "notes/framework/scripts_archive/README.md",
]
c.OWN[:] = ["notes/framework/scripts_archive/remote_fra_example/" + n for n in (
    "edit_drop_output_arg.py", "edit_standin_output.py", "commit_output_arg.py")]
c.BINARY.clear()

if __name__ == "__main__":
    c.main()
