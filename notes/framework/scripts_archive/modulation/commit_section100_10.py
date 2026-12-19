"""Commit plan Section 100.10 on main through a temporary index, as commit_section100.py does: the two shared files as
the committed versions with notes_modulation_answers.py's changes alone, the changed and new files of this folder (and
the numbers' output) as their bytes with LF line endings; every committed blob read back and compared; the shared
index's entries for these paths reset to the new HEAD.

Run:  python commit_section100_10.py <message file>
"""
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import notes_modulation_answers as na  # noqa: E402
from commit_section100 import PLAN, README, ROOT, blob, git  # noqa: E402

TEXT = [
    "notes/framework/research_records/modulation/modulation_design_numbers.txt",
    "notes/framework/scripts_archive/modulation/modulation_design_numbers.py",
    "notes/framework/scripts_archive/modulation/reflow_section100.py",
    "notes/framework/scripts_archive/modulation/section100_10.md",
    "notes/framework/scripts_archive/modulation/notes_modulation_answers.py",
    "notes/framework/scripts_archive/modulation/commit_section100_10.py",
]


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    old = git("rev-parse", "refs/heads/main").decode().strip()
    meant = {
        PLAN: na.apply_plan(git("show", f"{old}:{PLAN}").decode("utf-8"), na.SECTION.read_text(encoding="utf-8"))
        .encode("utf-8"),
        README: na.apply_readme(git("show", f"{old}:{README}").decode("utf-8")).encode("utf-8"),
    }
    for p in TEXT:
        meant[p] = (ROOT / p).read_bytes().replace(b"\r\n", b"\n")
    fd, idx = tempfile.mkstemp(prefix="idx_section100_10_")
    os.close(fd)
    os.unlink(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    try:
        git("read-tree", old, env=env)
        for p, data in meant.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{p}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(idx):
            os.unlink(idx)
    new = git("commit-tree", tree, "-p", old, data=msg.encode("utf-8")).decode().strip()
    git("update-ref", "refs/heads/main", new, old)
    bad = sum(git("cat-file", "blob", f"{new}:{p}") != data for p, data in meant.items())
    git("reset", "-q", "--", *meant.keys())
    print("commit", new[:8], "on", old[:8], "-", len(meant), "paths,", bad, "mismatches")
    print(git("log", "-1", "--format=%an <%ae> / %cn <%ce>", new).decode().strip())


if __name__ == "__main__":
    main()
