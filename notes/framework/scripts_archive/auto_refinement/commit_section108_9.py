"""Commit plan Section 108.9 on main through a temporary index, as commit_section108.py does: the plan and the archive's
README as the committed versions with notes_refinement_decided.py's changes alone, this folder's new files as their bytes
with LF line endings; every committed blob read back and compared; the shared index's entries reset to the new HEAD.

Run:  python commit_section108_9.py <message file>
"""
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import notes_refinement_decided as nr  # noqa: E402
from commit_section108 import PLAN, README, ROOT, git  # noqa: E402

TEXT = [
    "notes/framework/scripts_archive/auto_refinement/section108_9.md",
    "notes/framework/scripts_archive/auto_refinement/notes_refinement_decided.py",
    "notes/framework/scripts_archive/auto_refinement/commit_section108_9.py",
]


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    old = git("rev-parse", "refs/heads/main").decode().strip()
    meant = {
        PLAN: nr.apply_plan(git("show", f"{old}:{PLAN}").decode("utf-8"), nr.SECTION.read_text(encoding="utf-8"))
        .encode("utf-8"),
        README: nr.apply_readme(git("show", f"{old}:{README}").decode("utf-8")).encode("utf-8"),
    }
    for p in TEXT:
        meant[p] = (ROOT / p).read_bytes().replace(b"\r\n", b"\n")
    fd, idx = tempfile.mkstemp(prefix="idx_section108_9_")
    os.close(fd)
    os.unlink(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    try:
        git("read-tree", old, env=env)
        for p, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            git("update-index", "--add", "--cacheinfo", f"100644,{sha},{p}", env=env)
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
