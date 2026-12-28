"""Commits symbol_share.py, this script and their index section from the files' text as Python reads it (git on this
Drive checkout can read a stale copy), as civetweb_minimal/commit_civetweb_minimal.py commits: LF line ends, a private
index read from HEAD, main moved only if it is still at that HEAD, and the index refused unless its change from HEAD is
insertions alone. Arguments: the repository root, the commit message's file, the repository's identity as NAME, EMAIL.
"""
import difflib
import os
import subprocess
import sys

root, message_file, name, email = sys.argv[1:5]
INDEX_MD = "notes/framework/scripts_archive/README.md"
PATHS = [INDEX_MD, "notes/framework/scripts_archive/hdf5_footprint/symbol_share.py",
         "notes/framework/scripts_archive/hdf5_footprint/commit_hdf5_footprint.py"]


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data, capture_output=True, env=env)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


head = git("rev-parse", "HEAD").decode().strip()
index = os.path.join(root, ".git", "hdf5_footprint_index")
env = dict(os.environ, GIT_INDEX_FILE=index)
git("read-tree", head, env=env)
blobs = {}
for p in PATHS:
    raw = open(os.path.join(root, p), "rb").read()
    if b"\0" in raw:
        sys.exit(f"refused: {p} holds a NUL byte (a stale read?)")
    text = raw.replace(b"\r\n", b"\n")
    if p == INDEX_MD:
        old = git("show", f"{head}:{p}").replace(b"\r\n", b"\n").decode().split("\n")
        for tag, i1, *_ in difflib.SequenceMatcher(None, old, text.decode().split("\n"), autojunk=False).get_opcodes():
            if tag not in ("equal", "insert"):
                sys.exit(f"refused: {p} differs from HEAD by more than insertions ({tag} at line {i1 + 1})")
    blobs[p] = git("hash-object", "-w", "--no-filters", "--stdin", data=text).decode().strip()
    git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
tree = git("write-tree", env=env).decode().strip()
cenv = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_NAME=name,
            GIT_COMMITTER_EMAIL=email)
commit = git("commit-tree", tree, "-p", head, "-F", message_file, env=cenv).decode().strip()
git("update-ref", "-m", "commit: hdf5_footprint", "refs/heads/main", commit, head)
os.remove(index)
for p, blob in blobs.items():
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},{p}")
print(commit)
