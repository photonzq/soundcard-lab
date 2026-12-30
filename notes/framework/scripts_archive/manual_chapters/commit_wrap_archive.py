"""The commit of commit_wrap_fix.py, this script and their rows in the archive's index, as
../si_prefix/commit_si_prefix.py commits: the index as HEAD's blob plus these rows, reviewed first and found again at
the commit. Run from the repository's root:

    python commit_wrap_archive.py review <manifest.json>
    python commit_wrap_archive.py commit <manifest.json> <commit message file>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "si_prefix"))
import commit_si_prefix as c  # noqa: E402

c.SHARED[:] = ["notes/framework/scripts_archive/README.md"]
c.OWN[:] = ["notes/framework/scripts_archive/manual_chapters/commit_wrap_fix.py",
            "notes/framework/scripts_archive/manual_chapters/commit_wrap_archive.py"]
c.BINARY.clear()

if __name__ == "__main__":
    c.main()
