"""Commit plan Section 100 on main through a temporary index, so that other sessions' uncommitted work in the shared
checkout is neither committed nor touched.

The two shared files go in as the committed versions with this folder's changes alone (apply_plan and apply_readme of
notes_modulation_design.py on HEAD's blobs); the new files (the five figures, the numbers' output and this folder's
scripts) as their bytes, text with LF line endings. Each blob is written with `git hash-object -w --no-filters`, the
commit made with `commit-tree` on HEAD and moved onto main with `update-ref`, which refuses if main moved meanwhile.
Then every committed blob is read back and compared with the bytes meant, the shared index's entries for these paths
are reset to the new HEAD, and the commit's author and committer are printed.

Run:  python commit_section100.py <message file>      (from any folder; the repository is found from this file)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import notes_modulation_design as nm  # noqa: E402

ROOT = HERE.parents[3]
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
NEW_TEXT = [
    "notes/framework/research_records/modulation/modulation_design_numbers.txt",
    "notes/framework/scripts_archive/modulation/modulation_design_numbers.py",
    "notes/framework/scripts_archive/modulation/fig_modulation_designs.py",
    "notes/framework/scripts_archive/modulation/section100.md",
    "notes/framework/scripts_archive/modulation/reflow_section100.py",
    "notes/framework/scripts_archive/modulation/notes_modulation_design.py",
    "notes/framework/scripts_archive/modulation/fix_section100_cites.py",
    "notes/framework/scripts_archive/modulation/commit_section100.py",
]
NEW_BINARY = [f"notes/framework/figures/framework_mod_{n}.png" for n in
              ("rowbox", "source", "hilbert", "timebase", "page")]


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "-C", str(ROOT), *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    old = git("rev-parse", "refs/heads/main").decode().strip()
    meant = {}
    head_plan = git("show", f"{old}:{PLAN}").decode("utf-8")
    head_readme = git("show", f"{old}:{README}").decode("utf-8")
    section = nm.SECTION.read_text(encoding="utf-8")
    meant[PLAN] = nm.apply_plan(head_plan, section).encode("utf-8")
    meant[README] = nm.apply_readme(head_readme).encode("utf-8")
    for p in NEW_TEXT:
        meant[p] = (ROOT / p).read_bytes().replace(b"\r\n", b"\n")
    for p in NEW_BINARY:
        meant[p] = (ROOT / p).read_bytes()
    fd, idx = tempfile.mkstemp(prefix="idx_section100_")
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
    bad = 0
    for p, data in meant.items():
        got = git("cat-file", "blob", f"{new}:{p}")
        if got != data:
            print("MISMATCH", p)
            bad += 1
    git("reset", "-q", "--", *meant.keys())
    print("commit", new[:8], "on", old[:8], "-", len(meant), "paths,", bad, "mismatches")
    print(git("log", "-1", "--format=%an <%ae> / %cn <%ce>", new).decode().strip())


if __name__ == "__main__":
    main()
