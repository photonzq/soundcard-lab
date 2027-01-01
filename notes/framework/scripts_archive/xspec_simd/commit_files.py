"""Commits files of the working tree as they stand (CR LF made LF) on main through a temporary index, for files that no
other session edits (framework_plan.md, Section 182: the cross-spectrum's vector kernel). Before committing, each file's
difference from HEAD is printed as its count of changed lines, and a file whose working text equals HEAD's is refused,
so that nothing is committed by mistake; main is moved only if it is still the HEAD read; the shared index's entries
for the paths are then set to the new blobs, and the committed blobs are read back.

Usage:  python commit_files.py <repository root> <message file> <path> [<path> ...]
"""
import difflib
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def main():
    root, message_file, paths = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3:]
    message = Path(message_file).read_bytes()
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing committed")
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    contents = {}
    for p in paths:
        data = (root / p).read_bytes().replace(b"\r\n", b"\n")
        try:
            old = git(root, "show", f"HEAD:{p}")
        except SystemExit:
            old = b""
        if data == old:
            raise SystemExit(f"{p} equals HEAD's text; nothing committed")
        changed = sum(1 for d in difflib.unified_diff(old.decode("utf-8").split("\n"), data.decode("utf-8").split("\n"),
                                                     lineterm="", n=0) if d[:1] in "+-" and d[:3] not in ("+++", "---"))
        print(f"{p}: {changed} lines changed against HEAD")
        contents[p] = data
    blobs = {p: git(root, "hash-object", "-w", "--stdin", data=d).decode().strip() for p, d in contents.items()}
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git(root, "read-tree", head, env=env)
        for p, b in blobs.items():
            git(root, "update-index", "--add", "--cacheinfo", f"100644,{b},{p}", env=env)
        tree = git(root, "write-tree", env=env).decode().strip()
    new = git(root, "commit-tree", tree, "-p", head, "-F", "-", data=message).decode().strip()
    git(root, "update-ref", "refs/heads/main", new, head)
    for p, b in blobs.items():
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{b},{p}")
    for p, d in contents.items():
        print(f"{p}: {'committed as written' if git(root, 'show', f'{new}:{p}') == d else 'DIFFERS in the commit'}")
    print(f"main {head[:8]} -> {new[:8]}")


if __name__ == "__main__":
    main()
