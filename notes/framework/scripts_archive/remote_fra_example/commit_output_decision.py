"""The user's decision on the FRA start's unused `output` (leave the gateway as it is, since a start cannot crash it),
written into plan Section 50.11 and the manual's source map, committed as ../si_prefix/commit_si_prefix.py commits:
the shared files as HEAD's blobs plus these changed lines, reviewed first and found again at the commit. Run from the
repository's root:

    python commit_output_decision.py review <manifest.json>
    python commit_output_decision.py commit <manifest.json> <commit message file>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "si_prefix"))
import commit_si_prefix as c  # noqa: E402

c.SHARED[:] = [
    "notes/framework/framework_plan.md", "notes/manual/source_map.md", "notes/framework/scripts_archive/README.md",
]
c.OWN[:] = ["notes/framework/scripts_archive/remote_fra_example/commit_output_decision.py"]
c.BINARY.clear()

if __name__ == "__main__":
    c.main()
