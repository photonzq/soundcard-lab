"""performance_review.md's subsection on the dB conversion as timed, its Figure 12, this folder's scripts and its
section of the archive index, committed on main through a private index read from HEAD: text files with LF line ends
from their working files (no NUL byte), the PNG byte for byte, the review and the index only where they differ from
HEAD by insertions alone; main moves only if it is still at that HEAD. Afterwards the same blobs are set in the
repository's own index (skipped with a warning where another process holds its lock).

usage: python -I commit_logbench.py ROOT MESSAGE_FILE NAME EMAIL
"""
import difflib
import os
import subprocess
import sys

INSERT_ONLY = ["notes/framework/performance_review.md", "notes/framework/scripts_archive/README.md"]
PNG = "notes/framework/figures/performance_logbench.png"
FOLDER = "notes/framework/scripts_archive/vector_log"
SCRIPTS = ["logbench.cpp", "logbench_fast.cpp", "logbench.sh", "logbench.ps1", "fig_logbench.py",
           "review_logbench.py", "commit_logbench.py"]


def git(root, *args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data, capture_output=True, env=env)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text(root, path):
    raw = open(os.path.join(root, path), "rb").read()
    if b"\0" in raw:
        sys.exit(f"refused: {path} holds a NUL byte (a stale read?)")
    return raw.replace(b"\r\n", b"\n")


def main():
    root, message_file, name, email = sys.argv[1:5]
    head = git(root, "rev-parse", "HEAD").decode().strip()
    content = {p: text(root, p) for p in INSERT_ONLY + [f"{FOLDER}/{s}" for s in SCRIPTS]}
    for p in INSERT_ONLY:
        old = git(root, "show", f"{head}:{p}").replace(b"\r\n", b"\n").decode().split("\n")
        for tag, i1, *_ in difflib.SequenceMatcher(None, old, content[p].decode().split("\n"),
                                                     autojunk=False).get_opcodes():
            if tag not in ("equal", "insert"):
                sys.exit(f"refused: {p} differs from HEAD by more than insertions ({tag} at line {i1 + 1})")
    png = open(os.path.join(root, PNG), "rb").read()
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        sys.exit("refused: the figure is not a PNG (a stale read?)")
    content[PNG] = png
    index = os.path.join(root, ".git", "commit_logbench_index")
    env = dict(os.environ, GIT_INDEX_FILE=index)
    git(root, "read-tree", head, env=env)
    blobs = {}
    for p, data in content.items():
        blobs[p] = git(root, "hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
    tree = git(root, "write-tree", env=env).decode().strip()
    cenv = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_NAME=name,
                GIT_COMMITTER_EMAIL=email)
    commit = git(root, "commit-tree", tree, "-p", head, "-F", message_file, env=cenv).decode().strip()
    git(root, "update-ref", "-m", "commit (commit_logbench.py)", "refs/heads/main", commit, head)
    os.remove(index)
    print("main:", head[:8], "->", commit[:8])
    for p, b in blobs.items():
        r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo", f"100644,{b},{p}"],
                           cwd=root, capture_output=True)
        if r.returncode != 0:
            print("warning: the repository's index not updated for", p, r.stderr.decode(errors="replace").strip())


main()
