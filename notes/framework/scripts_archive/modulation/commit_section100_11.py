"""Commit plan Section 100.11 on main through a temporary index, as commit_section100.py does: the two shared files as
the committed versions with notes_modulation_decided.py's changes alone, this folder's new and changed files as their
bytes with LF line endings; every committed blob read back and compared; the shared index's entries for these paths
reset to the new HEAD.

Run:  python commit_section100_11.py <message file>
"""
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import notes_modulation_decided as nd  # noqa: E402
from commit_section100 import PLAN, README, ROOT, blob, git  # noqa: E402

TEXT = [
    "notes/framework/scripts_archive/modulation/reflow_section100.py",
    "notes/framework/scripts_archive/modulation/section100_11.md",
    "notes/framework/scripts_archive/modulation/notes_modulation_decided.py",
    "notes/framework/scripts_archive/modulation/commit_section100_11.py",
]


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    old = git("rev-parse", "refs/heads/main").decode().strip()
    meant = {
        PLAN: nd.apply_plan(git("show", f"{old}:{PLAN}").decode("utf-8"), nd.SECTION.read_text(encoding="utf-8"))
        .encode("utf-8"),
        README: nd.apply_readme(git("show", f"{old}:{README}").decode("utf-8")).encode("utf-8"),
    }
    for p in TEXT:
        meant[p] = (ROOT / p).read_bytes().replace(b"\r\n", b"\n")
    fd, idx = tempfile.mkstemp(prefix="idx_section100_11_")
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
