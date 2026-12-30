"""The commit of edit_fra_openings_hr_external.py's edit: HEAD's versions of the manual's Chapters 9 and 23, the source
map and the scripts' index with that edit's hunks alone, rebuilt by its expected() and compared with the working files,
and the two scripts as they are on disk, through a temporary index made from HEAD's tree. Main is moved only if it is
still the HEAD read here; the shared index's entries for these paths are then set to the new blobs, so that git status
is clean for them, and the committed blobs are read back and compared with what was written. Git is given the files'
bytes on its standard input, never asked to read the working files, which in the Drive checkout it can read stale.

Usage, from anywhere:
    python commit_fra_openings.py <repository root> <message file>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edit_fra_openings_hr_external as edit  # noqa: E402

SCRIPTS = ["notes/framework/scripts_archive/manual_chapters/edit_fra_openings_hr_external.py",
           "notes/framework/scripts_archive/manual_chapters/commit_fra_openings.py"]


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout.decode("utf-8").strip()


def main():
    root = Path(sys.argv[1]).resolve()
    message = Path(sys.argv[2]).read_bytes()
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing done")
    if git(root, "symbolic-ref", "HEAD") != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing done")
    head = git(root, "rev-parse", "HEAD")
    contents = {}
    for path, text in edit.expected(root).items():
        data = text.encode("utf-8")
        if (root / path).read_bytes() != data:
            raise SystemExit(f"{path}: the working file is not HEAD's text with the edits; nothing done")
        contents[path] = data
    for path in SCRIPTS:
        contents[path] = (root / path).read_bytes()
    blobs = {path: git(root, "hash-object", "-w", "--stdin", data=data) for path, data in contents.items()}
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git(root, "read-tree", head, env=env)
        for path, blob in blobs.items():
            git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = git(root, "write-tree", env=env)
    commit = git(root, "commit-tree", tree, "-p", head, "-F", "-", data=message)
    git(root, "update-ref", "refs/heads/main", commit, head)
    for path, blob in blobs.items():
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
    for path, data in contents.items():
        shown = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", f"{commit}:{path}"],
                               capture_output=True, check=True).stdout
        print(f"{path}: {'committed as written' if shown == data else 'DIFFERS in the commit'}")
    print(f"main {head[:8]} -> {commit[:8]}")
    print("git status of these paths:", git(root, "status", "--porcelain", "--", *contents) or "clean")


if __name__ == "__main__":
    main()
