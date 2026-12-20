"""Moves a shared checkout's main to a merge commit made in a separate clone, without a checkout in the shared tree
(framework_plan.md, Section 108.10: the automatic refinement's branch merged into main).

Several sessions edit the shared checkout at once, some with changes not committed, and git there may read a file's
content stale, so neither `git merge` nor `git checkout` runs there. Instead:

1. fetch the clone's branch into the checkout (FETCH_HEAD) and check that it descends from main and that main has not
   moved from the commit the merge was made on;
2. for each path the merge changes against main, take main's and the merge's version as the checkout writes them
   (`git cat-file --filters`, line endings included) and read the working file with Python: a file as main has it is
   replaced by the merge's version; a file already as the merge has it is left; a file someone has edited since main is
   merged three ways (`git merge-file`), and a conflict stops everything before anything is written;
3. move main (`git update-ref`, with the old value as a guard) and set the index of those paths to it (`git reset`);
4. read every path back with Python against what was written.

Usage: python merge_into_main.py <shared checkout> <clone> <branch in the clone> <main's commit the merge was made on>
"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CHECKOUT, CLONE, BRANCH, OLD = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]


def git(*args, ok=(0,)):
    for attempt in range(30):  # another session's git may hold the index briefly
        r = subprocess.run(["git", "-C", str(CHECKOUT), *args], capture_output=True)
        if r.returncode in ok:
            return r.stdout
        if b"index.lock" in r.stderr:
            time.sleep(1.0)
            continue
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    raise SystemExit("the index stayed locked for 30 s: nothing more done")


git("fetch", "-q", CLONE, BRANCH)
NEW = git("rev-parse", "FETCH_HEAD").decode().strip()
main = git("rev-parse", "refs/heads/main").decode().strip()
if not main.startswith(OLD) and main != OLD:
    raise SystemExit(f"main is at {main}, not at {OLD}: merge again")
OLD = main
if subprocess.run(["git", "-C", str(CHECKOUT), "merge-base", "--is-ancestor", OLD, NEW]).returncode != 0:
    raise SystemExit("the merge does not descend from main")

entries = git("diff", "--name-status", "-z", "--no-renames", OLD, NEW).split(b"\0")
changes = [(entries[i].decode(), entries[i + 1].decode()) for i in range(0, len(entries) - 1, 2)]


def filtered(rev, path):
    return subprocess.run(["git", "-C", str(CHECKOUT), "cat-file", "--filters", f"{rev}:{path}"],
                          capture_output=True, check=True).stdout


plan = []  # (path, content to write or None to delete, how)
for status, path in changes:
    f = CHECKOUT / path
    have = f.read_bytes() if f.exists() else None
    new = filtered(NEW, path) if status != "D" else None
    old = filtered(OLD, path) if status != "A" else None
    if status == "A":
        if have is not None and have != new:
            raise SystemExit(f"{path}: added by the merge, but a different file is there")
        plan.append((path, new, "added"))
    elif status == "D":
        if have is not None and have != old:
            raise SystemExit(f"{path}: deleted by the merge, but edited since main")
        plan.append((path, None, "deleted"))
    elif have == old or have is None:
        plan.append((path, new, "as merged"))
    elif have == new:
        plan.append((path, new, "already as merged"))
    else:  # edited in the checkout since main: three-way merge of the edits and the merge's changes
        with tempfile.TemporaryDirectory() as d:
            a, o, b = Path(d, "working"), Path(d, "main"), Path(d, "merge")
            a.write_bytes(have)
            o.write_bytes(old)
            b.write_bytes(new)
            r = subprocess.run(["git", "merge-file", "-p", str(a), str(o), str(b)], capture_output=True)
            if r.returncode != 0:
                raise SystemExit(f"{path}: the checkout's own edits conflict with the merge; nothing written")
            plan.append((path, r.stdout, "merged with the checkout's edits"))

for path, content, how in plan:
    f = CHECKOUT / path
    if content is None:
        f.unlink(missing_ok=True)
    else:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(content)
git("update-ref", "-m", "merge of the automatic refinement", "refs/heads/main", NEW, OLD)
paths = [p for p, _, _ in plan]
for i in range(0, len(paths), 50):
    git("reset", "-q", "--", *paths[i:i + 50], ok=(0, 1))
bad = []
for path, content, how in plan:
    f = CHECKOUT / path
    now = f.read_bytes() if f.exists() else None
    if now != content:
        bad.append(path)
    print(f"{how:34s} {path}")
print(f"main {OLD[:8]} -> {NEW[:8]}; {len(plan)} paths; read back unlike written: {bad or 'none'}")
