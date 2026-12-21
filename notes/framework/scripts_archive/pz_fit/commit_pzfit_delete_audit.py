"""The commit of plan Section 117, the audit of deleting a root from a curve fit's table: pzfit_delete_audit.py and its
record, fig_pzfit_delete.py and Figure 368, these scripts, the plan and the archive README, on main in the shared
checkout, through a temporary index: main's tree with these paths alone replaced. The scripts and the record come from
the working files as Python reads them (text with its line endings made LF, the PNG as it is). The plan and the README,
which other sessions also edit, are main's versions with notes_pzfit_delete_audit.py's edits applied.
Then main moved with its old value as a guard, the real index of these paths reset to it, and every committed blob
compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/commit_pzfit_delete_audit.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_pzfit_delete_audit as notes  # noqa: E402

PZ = "notes/framework/scripts_archive/pz_fit/"
OWN = [
    PZ + "pzfit_delete_audit.py",
    PZ + "fig_pzfit_delete.py",
    PZ + "notes_pzfit_delete_audit.py",
    PZ + "commit_pzfit_delete_audit.py",
    "notes/framework/research_records/pz_fit/delete_audit.txt",
    "notes/framework/figures/framework_pzfit_delete.png",
]
SHARED = {
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
}
MESSAGE = (
    "Plan Section 117: deleting a root from a curve fit's table, audited. A deleted root leaves its own factor, a "
    "constant above the band and a slope below it (Eq. 472); a doublet deleted together changes the band by at most "
    "Eq. 473. Every row of six fits deleted as the dialog does it, with the band's level kept and refined by the "
    "gateway's code (Table 296, Figure 368): roots between the band's top and ten times it jump the band by 98-206 dB "
    "only because the dialog leaves K uncorrected there (their shape changes 0.09-9.3 dB, Refine recovers); roots in "
    "or below the band and single doublet members change it intrinsically; doublets go in pairs (0.003-0.037 dB). "
    "Options O1-O5 for the user, none built"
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
fd, index = tempfile.mkstemp(prefix="pzfit-delete-index-")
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
