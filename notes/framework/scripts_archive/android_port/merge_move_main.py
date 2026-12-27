"""Moves the shared Drive checkout's main forward to a commit that is already in the repository (the merge of
android-port, framework_plan.md, Sections 159.48 and 159.49), without `git merge` or `git checkout` there: the method of
auto_refinement/merge_into_main.py, which fetched the commit from a clone first.

Several sessions edit that checkout at once, some with changes not committed, and git there may read a file's content
stale, so:

1. check that main is still at the commit given as main's and that the new commit descends from it;
2. for each path the new commit changes against main, take main's and the new version and read the working file with
   Python; a text file is compared with its line endings made alike (the checkout holds some files with LF and most
   with CRLF, which git counts as equal) and written back in the working file's own line endings, a binary one byte
   for byte. A file as main has it is replaced by the new version; a file already as the new version is left; a file
   someone has edited since main is merged three ways (`git merge-file`), and a conflict stops everything before
   anything is written;
3. write each file beside its name and rename it onto the name (on Drive a file git has just replaced may refuse to be
   written in place), move main (`git update-ref` with the old value as a guard) and set the index of those paths to
   it (`git reset`), then check the index's SHA-1 trailer;
4. read every path back with Python against what was written.

Usage: python merge_move_main.py <shared checkout> <new commit> <main's commit now> [--dry-run]
With --dry-run it prints what it would do to each path and stops before writing anything.
"""
import hashlib
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CHECKOUT, NEW, OLD = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
DRY = sys.argv[4:] == ["--dry-run"]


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


NEW = git("rev-parse", NEW).decode().strip()
main = git("rev-parse", "refs/heads/main").decode().strip()
if main != git("rev-parse", OLD).decode().strip():
    raise SystemExit(f"main is at {main}, not at {OLD}: build the merge again")
OLD = main
if subprocess.run(["git", "-C", str(CHECKOUT), "merge-base", "--is-ancestor", OLD, NEW]).returncode != 0:
    raise SystemExit("the new commit does not descend from main")

entries = git("diff", "--name-status", "-z", "--no-renames", OLD, NEW).split(b"\0")
changes = [(entries[i].decode(), entries[i + 1].decode()) for i in range(0, len(entries) - 1, 2)]


def filtered(rev, path):
    """The version as a checkout writes it (line endings by the attributes)."""
    return subprocess.run(["git", "-C", str(CHECKOUT), "cat-file", "--filters", f"{rev}:{path}"],
                          capture_output=True, check=True).stdout


def is_text(data):
    if b"\0" in data:
        return False
    try:
        data.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def lf(data):
    return data.replace(b"\r\n", b"\n")


def styled(data, like):
    """LF text in the line endings of `like` (a working file), CRLF where `like` has CRLF or is None."""
    return data if like is not None and b"\r\n" not in like else data.replace(b"\n", b"\r\n")


plan = []  # (path, content to write or None to delete, how)
for status, path in changes:
    f = CHECKOUT / path
    have = f.read_bytes() if f.exists() else None
    new = filtered(NEW, path) if status != "D" else None
    old = filtered(OLD, path) if status != "A" else None
    text = is_text(new if new is not None else old)
    same = (lambda x, y: lf(x) == lf(y)) if text else (lambda x, y: x == y)
    if status == "A":
        if have is not None and not same(have, new):
            raise SystemExit(f"{path}: added by the merge, but a different file is there; nothing written")
        plan.append((path, new, "added"))
    elif status == "D":
        if have is not None and not same(have, old):
            raise SystemExit(f"{path}: deleted by the merge, but edited since main; nothing written")
        plan.append((path, None, "deleted"))
    elif have is None or same(have, old):
        plan.append((path, styled(lf(new), have) if text else new, "as merged"))
    elif same(have, new):
        plan.append((path, have, "already as merged"))
    elif not text:
        raise SystemExit(f"{path}: a binary file edited since main; nothing written")
    else:  # edited in the checkout since main: three-way merge of the edits and the merge's changes
        with tempfile.TemporaryDirectory() as d:
            a, o, b = Path(d, "working"), Path(d, "main"), Path(d, "merge")
            a.write_bytes(lf(have))
            o.write_bytes(lf(old))
            b.write_bytes(lf(new))
            r = subprocess.run(["git", "merge-file", "-p", str(a), str(o), str(b)], capture_output=True)
            if r.returncode != 0:
                raise SystemExit(f"{path}: the checkout's own edits conflict with the merge; nothing written")
            plan.append((path, styled(r.stdout, have), "merged with the checkout's edits"))

if DRY:
    counts = {}
    for _, _, how in plan:
        counts[how] = counts.get(how, 0) + 1
    print(f"dry run: main {OLD[:8]} -> {NEW[:8]}; {len(plan)} paths {counts}; nothing written")
    for path, _, how in plan:
        if how not in ("as merged", "added"):
            print(f"  {how}: {path}")
    raise SystemExit(0)
for path, content, how in plan:
    f = CHECKOUT / path
    if content is None:
        f.unlink(missing_ok=True)
    elif how != "already as merged":
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f.name + ".merge-tmp")
        tmp.write_bytes(content)
        os.replace(tmp, f)
git("update-ref", "-m", "merge of android-port", "refs/heads/main", NEW, OLD)
paths = [p for p, _, _ in plan]
for i in range(0, len(paths), 50):
    git("reset", "-q", "--", *paths[i:i + 50], ok=(0, 1))
index = Path(git("rev-parse", "--git-path", "index").decode().strip())
index = index if index.is_absolute() else CHECKOUT / index
data = index.read_bytes()
trailer = "ok" if hashlib.sha1(data[:-20]).digest() == data[-20:] else "NOT OK: tell the other sessions"
bad = []
for path, content, how in plan:
    f = CHECKOUT / path
    now = f.read_bytes() if f.exists() else None
    if now != content:
        bad.append(path)
counts = {}
for _, _, how in plan:
    counts[how] = counts.get(how, 0) + 1
print(f"main {OLD[:8]} -> {NEW[:8]}; {len(plan)} paths {counts}; index trailer {trailer}; "
      f"read back unlike written: {bad or 'none'}")
for path, _, how in plan:
    if how == "merged with the checkout's edits":
        print(f"  merged with the checkout's edits: {path}")
