"""The commit of plan Section 118.6, what the curve fit holds the model to (a real impulse response) and what it leaves
free, with Eq. 475: notes_pzfit_causality.py, this script, the plan and the archive README, on main in the shared
checkout, through a temporary index: main's tree with these paths alone replaced. The scripts come from the working
files as Python reads them (line endings made LF). The plan and the README, which other sessions also edit, are main's
versions with notes_pzfit_causality.py's edits applied. Then main moved with its old value as a guard, the real index
of these paths reset to it, and every committed blob compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/commit_pzfit_causality.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_pzfit_causality as notes  # noqa: E402

PZ = "notes/framework/scripts_archive/pz_fit/"
OWN = [
    PZ + "notes_pzfit_causality.py",
    PZ + "commit_pzfit_causality.py",
]
SHARED = {
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
}
MESSAGE = (
    "Plan Section 118.6: the curve fit holds the model to a real impulse response (points mirrored to -f, a real "
    "gain, exact conjugate pairs) and to neither causality nor stability: the roots' real parts and the delay are "
    "bounded in both signs, Fixed Order may end with more zeros than poles, and a root in the right half-plane is not "
    "flagged (Section 34.4 planned it). On the imaginary axis such a pole is an anticausal term (Eq. 475), so a fit "
    "with them describes a stable system that is not causal; the causal reading of MATLAB, python-control and SciPy "
    "makes it grow. Enforcing causality takes O3 with O2 of Section 118.5"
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
assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
meant = {p: content(p) for p in OWN}
for path, edit in SHARED.items():
    old = git("show", f"{head}:{path}").decode("utf-8")
    meant[path] = edit(old).encode("utf-8")
    print(f"{path}: main's version with these edits equals the working file: {meant[path] == content(path)}")
fd, index = tempfile.mkstemp(prefix="pzfit-causality-index-")
os.close(fd)
os.remove(index)
env = dict(os.environ, GIT_INDEX_FILE=index)
try:
    git("read-tree", head, env=env)
    for path, data in meant.items():
        sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
        listed = git("ls-tree", head, "--", path).decode().split()
        mode = listed[0] if listed else "100644"
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
    tree = git("write-tree", env=env).decode().strip()
finally:
    if os.path.exists(index):
        os.remove(index)
commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
git("update-ref", "refs/heads/main", commit, head)
git("reset", "-q", "--", *meant)
bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
changed = git("diff", "--name-only", head, commit).decode().split()
print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
      f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
