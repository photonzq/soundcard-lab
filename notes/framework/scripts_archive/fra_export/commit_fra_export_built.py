"""The commit of the MATLAB and Python scripts as built (plan Section 116): fra_export.js, the page's buttons and
gathering (fra.js, fra_fit.js, fra.html), the checks (fra_export_check.js, fra_page_check.js, the MATLAB check, the
dialog's headless check), Section 116 with its figure and record, Section 113's heading, interfaces.md Section 13.9 and
these scripts, on main in the shared checkout, through a temporary index: main's tree with these paths alone replaced.
The code, the scripts and the record come from the working files as Python reads them (text with its line endings made
LF, the PNG as it is). The plan, interfaces.md and the archive README, which other sessions also edit, are main's
versions with notes_fra_export_built.py's edits applied.
Then main moved with its old value as a guard, the real index of these paths reset to it, and every committed blob
compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/fra_export/commit_fra_export_built.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_fra_export_built as notes  # noqa: E402

EXP = "notes/framework/scripts_archive/fra_export/"
OWN = [
    "frontend/web/fra_export.js",
    "frontend/web/fra.js",
    "frontend/web/fra_fit.js",
    "frontend/web/fra.html",
    "frontend/checks/fra_export_check.js",
    "frontend/checks/fra_page_check.js",
    "notes/framework/scripts_archive/pz_fit/pzfit_dialog_render.py",
    EXP + "fra_export_matlab_check.m",
    EXP + "fig_fra_export_buttons.py",
    EXP + "notes_fra_export_built.py",
    EXP + "commit_fra_export_built.py",
    "notes/framework/research_records/fra_export/scripts_checks.txt",
    "notes/framework/figures/framework_fra_export_buttons.png",
]
SHARED = {
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/interfaces.md": notes.edit_interfaces,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
}
MESSAGE = (
    "FRA page: the measurement and the curve fit as MATLAB and Python scripts, Save .m and Save .py as separate buttons "
    "in the measurements' list (after Save norm.) and in the curve-fit dialog (beside Add to the list); each script "
    "pairs a table with the data it was fitted to (over its reference, its shown_db), the roots in hertz and in rad/s "
    "with each pair twice, k = K (2 pi)^(P - Z), the delay as InputDelay and as exp(-j w T) in H_model, MATLAB's zpk and "
    "frd, python-control's zpk else SciPy's ZerosPolesGain; numbers as the shortest exact text, ASCII; plan Section 116 "
    "(Tables 294-295, Figure 367), Section 113's heading, interfaces.md Section 13.9; fra_export_check (31, the Python "
    "script run), the MATLAB check, fra_page_check (10 more) and the dialog's headless check with the downloads run"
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
fd, index = tempfile.mkstemp(prefix="fra-export-index-")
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
