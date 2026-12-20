"""Commit hp_dsa_comparison.md's item on the 3563A's auto resolution on main through a temporary index: the comparison
note and scripts_archive/README.md as the committed versions with notes_auto_resolution.py's changes alone, this
folder's scripts as their bytes with LF line endings; every committed blob read back and compared; the shared index's
entries for these paths reset to the new HEAD; update-ref refuses if main moved meanwhile.

Run:  python commit_auto_resolution.py <message file>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import notes_auto_resolution as na  # noqa: E402

ROOT = HERE.parents[3]
NOTE = "notes/framework/hp_dsa_comparison.md"
README = "notes/framework/scripts_archive/README.md"
TEXT = [
    "notes/framework/scripts_archive/sweep_auto_resolution/notes_auto_resolution.py",
    "notes/framework/scripts_archive/sweep_auto_resolution/commit_auto_resolution.py",
]


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "-C", str(ROOT), *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    old = git("rev-parse", "refs/heads/main").decode().strip()
    meant = {
        NOTE: na.apply_note(git("show", f"{old}:{NOTE}").decode("utf-8")).encode("utf-8"),
        README: na.apply_readme(git("show", f"{old}:{README}").decode("utf-8")).encode("utf-8"),
    }
    for p in TEXT:
        meant[p] = (ROOT / p).read_bytes().replace(b"\r\n", b"\n")
    fd, idx = tempfile.mkstemp(prefix="idx_auto_res_")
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
