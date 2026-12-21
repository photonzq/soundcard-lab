"""The commit of plan Section 121.5 and its two fixes (pzfit_check's reference run replaced, fra_export_check.js finding
a Python with NumPy and SciPy) on main in the shared checkout, through a temporary index: main's tree with these paths
alone replaced. The own files come from the working files as Python reads them (line endings made LF); the plan, the
archive README and interfaces.md, which other sessions also edit, are main's versions with notes_pzfit_builds.py's
edits applied. Then main moved with its old value as a guard, the real index of these paths reset to it, and every
committed blob compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/commit_pzfit_builds.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_pzfit_builds as notes  # noqa: E402

PZ = "notes/framework/scripts_archive/pz_fit/"
OWN = [
    "frontend/checks/fra_export_check.js",
    "gateway/checks/data/pzfit_reference.json",
    PZ + "pzfit_reference.py",
    PZ + "notes_pzfit_builds.py",
    PZ + "commit_pzfit_builds.py",
]
SHARED = {
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
    "notes/framework/interfaces.md": notes.edit_interfaces,
}
MESSAGE = (
    "Plan Section 121.5: 5573cf3e built and checked on Linux and on Windows, and the two fixes it asked for. "
    "pzfit_check's run refining the advanced fit's 28 roots with stable poles, ill-conditioned, ended in different "
    "places with gcc and MSVC; it is replaced by A's fit with its real pole put in the right half-plane, refined back "
    "to A's fit (432 checks pass on both). fra_export_check.js now takes --python or PYTHON, else the first system "
    "Python that imports NumPy and SciPy, and skips the scripts' runs saying so when there is none (Linux's python3 "
    "has no NumPy; Windows' python is the Store's stand-in). The Linux package passed its check and runs both "
    "examples; the Windows build trees are at 5573cf3e"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    data = open(path, "rb").read()
    return data if b"\0" in data or path.endswith(".png") else data.replace(b"\r\n", b"\n")


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    meant = {p: content(p) for p in OWN}
    for path, edit in SHARED.items():
        old = git("show", f"{head}:{path}").decode("utf-8")
        meant[path] = edit(old).encode("utf-8")
        print(f"{path}: main's version with these edits equals the working file: {meant[path] == content(path)}")
    fd, index = tempfile.mkstemp(prefix="pzfit-builds-index-")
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


if __name__ == "__main__":
    main()
