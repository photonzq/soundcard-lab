"""The commit of plan Section 113 brought to the user's answers and of Section 113.9 (why the fit and the exported
model take H1 as measured), with pzfit_norm_question.py and its record, on main in the shared checkout, through a
temporary index: main's tree with these paths alone replaced. The scripts and the record come from the working files
as Python reads them (text with its line endings made LF). The plan and the archive README, which other sessions also
edit, are main's versions with notes_pzfit_norm_finding.py's edits applied.
Then main moved with its old value as a guard, the real index of these paths reset to it, and every committed blob
compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/commit_pzfit_norm_finding.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_pzfit_norm_finding as notes  # noqa: E402

PZ = "notes/framework/scripts_archive/pz_fit/"
OWN = [
    PZ + "pzfit_norm_question.py",
    PZ + "notes_pzfit_norm_finding.py",
    PZ + "commit_pzfit_norm_finding.py",
    "notes/framework/research_records/pz_fit/norm_question.txt",
]
SHARED = {
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
}
MESSAGE = (
    "Plan Section 113 decided as the user answered (MATLAB and Python scripts, made in the page, the measurement as "
    "the list shows it, rad/s with hertz beside, the delay shown in use), and Section 113.9: the fit and the exported "
    "model take H1 as measured, since dividing by the complex value at 1 kHz is a constant phase rotation that no "
    "real model has (Table 290, response A)"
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
fd, index = tempfile.mkstemp(prefix="norm-finding-index-")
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
