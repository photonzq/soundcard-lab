"""The commit of the curve fit relative to the reference marked (fra.js, fra_fit.js, fra_page_check.js, the dialog's
headless check), plan Section 114 with its figure and record, Section 111.15's sentence, interfaces.md Section 13.8
and these scripts, on main in the shared checkout, through a temporary index: main's tree with these paths alone
replaced. The code, the scripts and the record come from the working files as Python reads them (text with its line
endings made LF, the PNG as it is). The plan, interfaces.md and the archive README, which other sessions also edit,
are main's versions with notes_pzfit_relative.py's edits applied.
Then main moved with its old value as a guard, the real index of these paths reset to it, and every committed blob
compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/commit_pzfit_relative.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_pzfit_relative as notes  # noqa: E402

PZ = "notes/framework/scripts_archive/pz_fit/"
OWN = [
    "frontend/web/fra.js",
    "frontend/web/fra_fit.js",
    "frontend/checks/fra_page_check.js",
    PZ + "pzfit_dialog_render.py",
    PZ + "fig_pzfit_relative.py",
    PZ + "notes_pzfit_relative.py",
    PZ + "commit_pzfit_relative.py",
    "notes/framework/research_records/pz_fit/relative_fit_checks.txt",
    "notes/framework/figures/framework_pzfit_relative.png",
]
SHARED = {
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/interfaces.md": notes.edit_interfaces,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
}
MESSAGE = (
    "Curve fit relative to the reference marked: with another measurement marked Ref the dialog fits H1 over the "
    "reference's H1, both as measured, the reference interpolated against log f as the plots do it, nothing beyond its "
    "span, each point's SNR from both (Eq. 470); the fit and the free tables keep the reference as relative_to, and the "
    "overlay and Add to the list multiply the table by it, so that the plots show the table's own response relative "
    "to it; plan Section 114 (Table 291, Figure 365), Section 111.15's sentence and interfaces.md Section 13.8; "
    "fra_page_check (15 checks) and the dialog's headless check (response A times a known L, with L as the reference, "
    "gives A's own fit)"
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
fd, index = tempfile.mkstemp(prefix="pzfit-relative-index-")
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
