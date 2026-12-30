"""Plan Section 159.57 (the app's permissions checked, and the cases for a refused microphone's message), committed on
main through a temporary index: section159_57.md inserted into HEAD's plan at the end of Section 159, before Section
160 (refused unless 159.56 is the last subsection there), this script and the section text whole, and their README
rows after commit_159_56.py's row; main moved with the old HEAD as guard; each working file written only where it
equalled HEAD's blob; the index entries reset.

    python commit_159_57.py MESSAGE_FILE        (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/android_port"
OWN = [f"{HERE}/section159_57.md", f"{HERE}/commit_159_57.py"]
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
ANCHOR_PREFIX = "| `android_port/commit_159_56.py` |"
ROWS = ("| `android_port/section159_57.md` | The text of plan Section 159.57: the app's permissions checked against "
        "Android's pages, and the cases P1 and P2 for the message after a refused microphone. | Historical |\n"
        "| `android_port/commit_159_57.py` | Section 159.57 inserted before Section 160 of HEAD's plan and committed on "
        "main through a temporary index with these rows. | Historical |\n")


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def norm(b):
    return b.replace(b"\r\n", b"\n")


head = git("rev-parse", "HEAD").decode().strip()
blobs = {f: norm(Path(f).read_bytes()) for f in OWN}
if any(b"\0" in d for d in blobs.values()):
    sys.exit("NUL bytes in a file: a stale read")
plan = git("show", f"{head}:{PLAN}").decode("utf-8")
cut = plan.index("\n## 160. ")
last = plan.rfind("\n### 159.", 0, cut)
if "### 159.57 " in plan or not plan.startswith("\n### 159.56 ", last):
    sys.exit("the plan holds a 159.57 already, or 159.56 is not the last subsection of Section 159")
section = blobs[f"{HERE}/section159_57.md"].decode("utf-8")
new_plan = plan[:cut].rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n" + plan[cut:]
readme = git("show", f"{head}:{README}").decode("utf-8")
at = readme.find(ANCHOR_PREFIX)
if at < 0 or readme.count(ANCHOR_PREFIX) != 1 or "`android_port/commit_159_57.py`" in readme:
    sys.exit("README: the anchor row is not there once, or the rows are there already")
end = readme.index("\n", at) + 1
new_readme = readme[:end] + ROWS + readme[end:]
blobs[PLAN] = new_plan.encode("utf-8")
blobs[README] = new_readme.encode("utf-8")
base = {PLAN: plan.encode("utf-8"), README: readme.encode("utf-8")}

fd, idx = tempfile.mkstemp(prefix="scm-index-")
os.close(fd)
os.remove(idx)
env = dict(os.environ, GIT_INDEX_FILE=idx)
git("read-tree", head, env=env)
for f, data in blobs.items():
    mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
    sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
    git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
tree = git("write-tree", env=env).decode().strip()
c = git("commit-tree", tree, "-p", head, "-F", sys.argv[1]).decode().strip()
os.remove(idx)
if set(git("diff", "--name-only", head, c).decode().split()) != set(blobs):
    sys.exit("the commit's paths differ from the files meant")
git("update-ref", "-m", "commit: plan 159.57", "refs/heads/main", c, head)
for f, old in base.items():
    w = Path(f).read_bytes()
    if norm(w) == old:
        tmp = Path(f + ".tmp-159-57")
        tmp.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in w else blobs[f])
        os.replace(tmp, f)
    elif norm(w) != blobs[f]:
        print(f"{f}: the working file held other edits: left as it is, the change is in the commit only")
lock = Path(".git/index.lock")
if lock.exists() and lock.stat().st_size == 0:
    lock.unlink()
subprocess.run(["git", "reset", "-q", "--", *blobs], capture_output=True)
bad = [f for f in blobs if git("cat-file", "blob", f"{c}:{f}") != blobs[f]]
print("main ->", c[:8], "| blobs:", "as meant" if not bad else bad)
