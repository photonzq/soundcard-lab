"""The fix of the tone messages that kept a frequency or level that was not a number (plan Section 174.4; interfaces.md,
Section 8, the `tone` row), with the generator check's reference, the manual's source map and the archive's rows,
committed as commit_si_prefix.py commits: the shared files as HEAD's blobs plus this work's changed lines, reviewed
first and found again at the commit. Run from the repository's root:

    python commit_tone_nan.py review <manifest.json>
    python commit_tone_nan.py commit <manifest.json> <commit message file>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commit_si_prefix as c  # noqa: E402

c.SHARED[:] = [
    "gateway/src/generator.cpp", "gateway/checks/data/gen_messages.json", "notes/framework/interfaces.md",
    "notes/framework/framework_plan.md", "notes/manual/source_map.md", "notes/framework/scripts_archive/README.md",
]
c.OWN[:] = ["notes/framework/scripts_archive/si_prefix/gen_reference_tone_nan.py",
            "notes/framework/scripts_archive/si_prefix/commit_tone_nan.py"]
c.BINARY.clear()

if __name__ == "__main__":
    c.main()
