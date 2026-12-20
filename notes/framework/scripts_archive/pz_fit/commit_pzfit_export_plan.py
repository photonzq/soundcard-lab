"""The commit of Add to the list's 1k Norm (frontend/web/fra.js and fra_fit.js, the render's check) and of plan Section
113 (the exports for MATLAB and Python, planned) with its two figures, on main in the shared checkout, through a
temporary index: main's tree with these paths alone replaced. The page's files, the scripts and the figures come from
the working files as Python reads them (text with its line endings made LF; the PNGs as they are). The plan and the
archive README, which other sessions also edit, are main's versions with notes_pzfit_export_plan.py's edits applied.
Then main moved with its old value as a guard, the real index of these paths reset to it, and every committed blob
compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/commit_pzfit_export_plan.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_pzfit_export_plan as notes  # noqa: E402

PZ = "notes/framework/scripts_archive/pz_fit/"
OWN = [
    "frontend/web/fra.js",
    "frontend/web/fra_fit.js",
    PZ + "pzfit_dialog_render.py",
    PZ + "fig_pzfit_export.py",
    PZ + "notes_pzfit_export_plan.py",
    PZ + "commit_pzfit_export_plan.py",
    "notes/framework/figures/framework_pzfit_export_page.png",
    "notes/framework/figures/framework_pzfit_export_gateway.png",
]
SHARED = {
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
}
MESSAGE = (
    "Curve fit: Add to the list takes the 1k Norm switch of the measurement it comes from, as the list shows it; plan "
    "Section 113 (planned): the fit and its measurement exported for MATLAB and Python, what the tools take, five "
    "formats, the file made in the page or in the gateway, what it holds, the decisions"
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
fd, index = tempfile.mkstemp(prefix="export-plan-index-")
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
