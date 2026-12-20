"""The commit of the user's answer on the curve fit's second starts (plan Section 111.15) on main in the shared
checkout, through a temporary index: main's tree with these paths alone replaced, each from the working file as Python
reads it (text with its line endings made LF, as the repository stores it), so that other sessions' staged or unstaged
work stays out; then main moved with its old value as a guard, the real index of these paths reset to it, and every
committed blob compared with the working file.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/commit_pzfit_kept.py
"""
import os
import subprocess
import tempfile

PATHS = [
    "notes/framework/framework_plan.md",
    "notes/framework/scripts_archive/README.md",
    "notes/framework/scripts_archive/pz_fit/section111.md",
    "notes/framework/scripts_archive/pz_fit/notes_pzfit_kept.py",
    "notes/framework/scripts_archive/pz_fit/commit_pzfit_kept.py",
]
MESSAGE = (
    "Plan Section 111.15: the curve fit's second start from the peak stays at every fit whose reweighted fit is not "
    "good, as decided, since the order stays in the user's hands: Fixed Order fits exactly the numbers typed, and a "
    "pole is deleted by hand in a free table with Eq. 464's correction of the gain"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    data = open(path, "rb").read()
    return data if b"\0" in data or path.endswith(".png") else data.replace(b"\r\n", b"\n")


head = git("rev-parse", "HEAD").decode().strip()
fd, index = tempfile.mkstemp(prefix="kept-index-")
os.close(fd)
os.remove(index)
env = dict(os.environ, GIT_INDEX_FILE=index)
try:
    git("read-tree", head, env=env)
    for path in PATHS:
        sha = git("hash-object", "-w", "--no-filters", "--stdin", data=content(path)).decode().strip()
        listed = git("ls-tree", head, "--", path).decode().split()
        mode = listed[0] if listed else "100644"
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
    tree = git("write-tree", env=env).decode().strip()
finally:
    if os.path.exists(index):
        os.remove(index)
commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
git("update-ref", "refs/heads/main", commit, head)
git("reset", "-q", "--", *PATHS)
bad = [p for p in PATHS if git("cat-file", "blob", f"{commit}:{p}") != content(p)]
print(f"main {head[:8]} -> {commit[:8]}; {len(PATHS)} paths; committed unlike the working file: {bad or 'none'}")
