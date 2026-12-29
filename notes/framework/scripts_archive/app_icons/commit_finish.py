"""The follow-up of Section 177's commit: commit_app_icons.py with its write-back fixed, finish_app_icons.py and this
script whole from the working tree, and their README rows added to HEAD's blob after commit_app_icons.py's row;
through a temporary index, main moved with the old HEAD as guard, the index entries reset.

    python commit_finish.py MESSAGE_FILE        (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/app_icons"
OWN = [f"{HERE}/commit_app_icons.py", f"{HERE}/finish_app_icons.py", f"{HERE}/commit_finish.py"]
README = "notes/framework/scripts_archive/README.md"
ANCHOR = "| `app_icons/commit_app_icons.py` | These, committed through a temporary index on top of main. | Historical |\n"
ROWS = ("| `app_icons/finish_app_icons.py` | The rest of `commit_app_icons.py --update` after its first run stopped in "
        "the write-back (main moved already): the shared working files written, the index reset, the blobs compared. "
        "| Historical |\n"
        "| `app_icons/commit_finish.py` | `commit_app_icons.py` with the write-back fixed and `finish_app_icons.py`, "
        "committed through a temporary index. | Historical |\n")


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


head = git("rev-parse", "HEAD").decode().strip()
blobs = {f: Path(f).read_bytes().replace(b"\r\n", b"\n") for f in OWN}
if any(b"\0" in d for d in blobs.values()):
    sys.exit("NUL bytes in a file: a stale read")
readme = git("show", f"{head}:{README}").decode("utf-8")
if readme.count(ANCHOR) != 1 or "`app_icons/finish_app_icons.py`" in readme:
    sys.exit("README: the anchor row is not there once, or the rows are there already")
blobs[README] = readme.replace(ANCHOR, ANCHOR + ROWS).encode("utf-8")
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
git("update-ref", "-m", "commit: Section 177's commit script fixed", "refs/heads/main", c, head)
work = Path(README).read_bytes()
if work.replace(b"\r\n", b"\n") == readme.encode("utf-8"):
    new = blobs[README]
    Path(README + ".tmp").write_bytes(new.replace(b"\n", b"\r\n") if b"\r\n" in work else new)
    os.replace(README + ".tmp", README)
else:
    print("README: the working file held other edits: left as it is, the rows are in the commit only")
lock = Path(".git/index.lock")
if lock.exists() and lock.stat().st_size == 0:
    lock.unlink()
subprocess.run(["git", "reset", "-q", "--", *blobs], capture_output=True)
bad = [f for f in OWN if git("cat-file", "blob", f"{c}:{f}") != Path(f).read_bytes().replace(b"\r\n", b"\n")]
print("main ->", c[:8], "| blobs:", "as meant" if not bad else bad)
