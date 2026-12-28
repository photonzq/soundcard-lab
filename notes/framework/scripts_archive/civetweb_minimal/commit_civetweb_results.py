"""Commits plan Section 168.6's results with section168.md, the results' scripts and their index rows, as
commit_civetweb_minimal.py commits: from the files' text as Python reads it (git on this Drive checkout can read a
stale copy), with LF line ends, into a private index read from HEAD; main moves to the commit only if it is still at
that HEAD. For the plan and the scripts index it refuses unless the change from HEAD is the expected kind: insertions
alone in the index, and in the plan changes inside Section 168 alone. Then it sets the same blobs in the repository's
own index. Arguments: the repository root, the commit message's file, and the repository's identity as NAME and EMAIL.
"""
import difflib
import os
import subprocess
import sys

root, message_file, name, email = sys.argv[1:5]
PATHS = [
    "notes/framework/framework_plan.md",
    "notes/framework/scripts_archive/README.md",
] + [f"notes/framework/scripts_archive/civetweb_minimal/{n}" for n in (
    "section168.md", "linux_android_run.sh", "android_rerun.sh", "section168_results.py", "readme_civetweb_results.py",
    "commit_civetweb_results.py")]


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data, capture_output=True, env=env)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


head = git("rev-parse", "HEAD").decode().strip()
index = os.path.join(root, ".git", "civetweb_results_index")
env = dict(os.environ, GIT_INDEX_FILE=index)
git("read-tree", head, env=env)
blobs = {}
for p in PATHS:
    raw = open(os.path.join(root, p), "rb").read()
    if b"\0" in raw:
        sys.exit(f"refused: {p} holds a NUL byte (a stale read?)")
    text = raw.replace(b"\r\n", b"\n")
    if p == "notes/framework/scripts_archive/README.md" or p == "notes/framework/framework_plan.md":
        old = git("show", f"{head}:{p}").replace(b"\r\n", b"\n").decode().split("\n")
        new = text.decode().split("\n")
        start = next((i for i, line in enumerate(old) if line.startswith("## 168.")), None)
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
            if tag == "equal":
                continue
            if p.endswith("README.md") and tag != "insert":
                sys.exit(f"refused: {p} differs from HEAD by more than insertions ({tag} at line {i1 + 1})")
            if p.endswith("framework_plan.md") and (start is None or i1 < start):
                sys.exit(f"refused: {p} changes outside Section 168 ({tag} at line {i1 + 1})")
    blob = git("hash-object", "-w", "--no-filters", "--stdin", data=text).decode().strip()
    blobs[p] = blob
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},{p}", env=env)
tree = git("write-tree", env=env).decode().strip()
cenv = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_NAME=name,
            GIT_COMMITTER_EMAIL=email)
commit = git("commit-tree", tree, "-p", head, "-F", message_file, env=cenv).decode().strip()
git("update-ref", "-m", "commit: plan 168.6 results", "refs/heads/main", commit, head)
os.remove(index)
for p, blob in blobs.items():
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},{p}")
print(commit)
