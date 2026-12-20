"""The commit of plan Section 111.14, the curve fit as decided, on main in the
shared checkout, through a temporary index: main's tree with these paths alone replaced, each from the working file as
Python reads it (text with its line endings made LF, as the repository stores it; the PNGs
byte for byte), so that other sessions' staged or unstaged work stays out; then main moved with its old value as a
guard, the real index of these paths reset to it, and every committed blob compared with the working file.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/commit_decided.py
"""
import os
import subprocess
import tempfile

PATHS = [
    "notes/framework/framework_plan.md",
    "notes/framework/hp_dsa_comparison.md",
    "notes/framework/scripts_archive/README.md",
    "notes/framework/scripts_archive/pz_fit/section111.md",
    "notes/framework/scripts_archive/pz_fit/section111_14.md",
    "notes/framework/scripts_archive/pz_fit/notes_pz_fit_decided.py",
    "notes/framework/scripts_archive/pz_fit/commit_decided.py",
    "notes/framework/scripts_archive/pz_fit/rewrap_section111.py",
]
MESSAGE = (
    "Plan Section 111.14: the curve fit as decided (Table 284): in the gateway in C++ with a ported Hessenberg QR, the "
    "reweighted orthonormal fit and maximum likelihood every time, at most 20 poles and 20 zeros, both good-fit tests "
    "as a setting with chi-square k = 3 by default, zeros reduced one at a time, pairs cancelled while the fit stays "
    "good, SNR weights with the floor 0, the delay entered or fitted, each measurement's own fit with two free tables "
    "to copy it into, the synthesized curve also a measurement entry, the controls in a non-modal dialog, three table "
    "forms and the map, s only; Table 29's row and hp_dsa_comparison.md's rows"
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
fd, index = tempfile.mkstemp(prefix="decided-index-")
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
