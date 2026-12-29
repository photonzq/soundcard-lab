"""The resistances, capacitances and inductances added to the SI prefixes (plan Section 174.7; interfaces.md, Section
9.17), committed as commit_si_prefix.py commits: the shared files as HEAD's blobs plus this work's changed lines,
reviewed first and found again at the commit. Run from the repository's root:

    python commit_si_rcl.py review <manifest.json>
    python commit_si_rcl.py commit <manifest.json> <commit message file>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commit_si_prefix as c  # noqa: E402

c.SHARED[:] = [
    "frontend/web/units.js", "frontend/web/impedance.html", "frontend/web/sweeps.html",
    "frontend/checks/si_prefix_render_check.py", "frontend/README.md", "notes/framework/interfaces.md",
    "notes/framework/framework_plan.md", "notes/framework/scripts_archive/README.md",
]
c.OWN[:] = [
    "notes/framework/scripts_archive/si_prefix/mark_rcl_fields.py",
    "notes/framework/scripts_archive/si_prefix/commit_si_rcl.py",
]
c.BINARY.clear()

if __name__ == "__main__":
    c.main()
