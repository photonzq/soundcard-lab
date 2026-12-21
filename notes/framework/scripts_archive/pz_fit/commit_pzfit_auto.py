"""The commit of plan Section 118, the automatic curve fit on a measured analog loop: pzfit_auto_loopback.py,
pzfit_auto_refine.py and pzfit_auto_advance.py with their records, fig_pzfit_auto_loopback.py and
fig_pzfit_auto_advance.py with Figures 369 and 370, these scripts, the plan and the archive README, on main in the
shared checkout, through a temporary index: main's tree with these paths alone replaced. The scripts and the records
come from the working files as Python reads them (text with its line endings made LF, the PNGs as they are). The plan
and the README, which other sessions also edit, are main's versions with notes_pzfit_auto.py's edits applied.
Then main moved with its old value as a guard, the real index of these paths reset to it, and every committed blob
compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/commit_pzfit_auto.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_pzfit_auto as notes  # noqa: E402

PZ = "notes/framework/scripts_archive/pz_fit/"
RR = "notes/framework/research_records/pz_fit/"
OWN = [
    PZ + "pzfit_auto_loopback.py",
    PZ + "pzfit_auto_refine.py",
    PZ + "pzfit_auto_advance.py",
    PZ + "fig_pzfit_auto_loopback.py",
    PZ + "fig_pzfit_auto_advance.py",
    PZ + "notes_pzfit_auto.py",
    PZ + "commit_pzfit_auto.py",
    RR + "auto_loopback.txt",
    RR + "auto_refine.txt",
    RR + "auto_advance.txt",
    "notes/framework/figures/framework_pzfit_auto_loopback.png",
    "notes/framework/figures/framework_pzfit_auto_advance.png",
]
SHARED = {
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
}
MESSAGE = (
    "Plan Section 118: the automatic curve fit on the E2x2's analog loop measured from 1 Hz to 95 kHz. With the "
    "dialog's defaults it ends at its bounds, 20 poles and 20 zeros, within 0.036 dB of every point but 10 to 24 times "
    "their noise (Table 297, Figure 369); Refine at those orders gains 0.4 %, nine of its poles sit in doublets, and "
    "made on half the points it misses the other half by up to 101 times their noise (Table 298), while at the floor "
    "1e-3 it is good at 8 and 8, within 0.013 dB, and holds between the points. Every passing fit keeps poles in the "
    "right half-plane from 40 to 131 kHz (Table 299): the loop's phase leads as its gain droops, as a mirrored pole "
    "does (Eq. 474, Figure 370), and an advance of 5 us entered instead gives a stable good fit (Table 300), while "
    "Eq. 460's start is +14.7 us from the converters' edge. Options O1-O4 for the user, none built"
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
fd, index = tempfile.mkstemp(prefix="pzfit-auto-index-")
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
