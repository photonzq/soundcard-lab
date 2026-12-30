"""Brings a worktree's branch into main in the shared checkout while other sessions commit to main: main merged into
the branch in the worktree, then main moved to the branch with its old value as guard, the branch's files written into
the shared checkout only where its working files are still main's (the scripts index, a pure append on the branch,
added to the end of a working copy that holds another session's rows), and the index entries of those files refreshed.
When main moves between the merge and the move, it tries again, at most five times.

    python ff_main.py <worktree> <shared checkout>
"""
import difflib
import subprocess
import sys
import time
from pathlib import Path

WT, SHARED = Path(sys.argv[1]), Path(sys.argv[2])
README = "notes/framework/scripts_archive/README.md"


def git(cwd, *a, ok=False):
    r = subprocess.run(["git", *a], capture_output=True, cwd=cwd)
    if r.returncode and not ok:
        sys.exit(f"git {' '.join(a)}: {r.stderr.decode(errors='replace')}")
    return r


def attempt():
    git(WT, "merge", "--no-edit", "-q", "main")
    new = git(WT, "rev-parse", "HEAD").stdout.decode().strip()
    old = git(SHARED, "rev-parse", "main").stdout.decode().strip()
    if git(SHARED, "merge-base", "--is-ancestor", old, new, ok=True).returncode:
        return False  # main moved since the merge
    paths = git(SHARED, "diff", "--name-only", old, new).stdout.decode().split()
    clean = [p for p in paths if p != README]
    for p in clean:
        f = SHARED / p
        if git(SHARED, "rev-parse", "--verify", "-q", f"{old}:{p}", ok=True).returncode:
            if f.exists():
                sys.exit(f"{p}: in the checkout already, not in main")
            continue
        if f.read_bytes().replace(b"\r\n", b"\n") != git(SHARED, "show", f"{old}:{p}").stdout.replace(b"\r\n", b"\n"):
            sys.exit(f"{p}: changed in the shared checkout; stopped")
    merged = None
    if README in paths:
        old_r = git(SHARED, "show", f"{old}:{README}").stdout.decode("utf-8").replace("\r\n", "\n")
        new_r = git(SHARED, "show", f"{new}:{README}").stdout.decode("utf-8").replace("\r\n", "\n")
        if not new_r.startswith(old_r):
            sys.exit("README: the branch's change is not a pure append")
        raw = (SHARED / README).read_bytes().decode("utf-8")
        nl = "\r\n" if "\r\n" in raw else "\n"
        work = raw.replace("\r\n", "\n")
        merged = work + new_r[len(old_r):]
        extra = [ln for ln in difflib.unified_diff(new_r.splitlines(), merged.splitlines(), lineterm="", n=0)
                 if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]
        if not all(ln.startswith("+") for ln in extra):
            sys.exit("README: the working copy lacks lines of main's; stopped")
        print(f"README: {len(extra)} lines of another session's kept beside the branch's rows")
    if git(SHARED, "update-ref", "-m", "merge: a worktree's branch, fast-forward", "refs/heads/main", new, old,
           ok=True).returncode:
        return False
    if clean:
        git(SHARED, "checkout", "HEAD", "--", *clean)
    if merged is not None:
        (SHARED / README).write_bytes(merged.replace("\n", nl).encode("utf-8"))
        git(SHARED, "reset", "-q", "--", README)
    print("main ->", new[:8], "from", old[:8], "; files:", paths)
    return True


for k in range(5):
    if attempt():
        break
    print("main moved; again")
    time.sleep(1)
else:
    sys.exit("main kept moving; nothing written")
