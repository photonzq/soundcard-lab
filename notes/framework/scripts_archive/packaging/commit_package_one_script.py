"""The commit of the one-script package builds (plan Section 38.11) on main in the shared checkout, through a temporary
index: main's tree with these paths alone replaced. The package scripts, .gitattributes, the record and these scripts
come from the working files as Python reads them (text with its line endings made LF, as the repository stores it).
The shared files (the plan, BUILDING.md and the archive README), which other sessions also edit, are main's versions
with notes_package_one_script.py's edits applied, so that no other session's change comes along. Then main moved with
its old value as a guard, the real index of these paths reset to it, and every committed blob compared with what was
meant.

Run from the repository's root:  python notes/framework/scripts_archive/packaging/commit_package_one_script.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_package_one_script as notes  # noqa: E402

OWN = [
    ".gitattributes",
    "packaging/build_deps_windows.cmd",
    "packaging/build_package_windows.cmd",
    "packaging/build_deps_linux.sh",
    "packaging/build_package_linux.sh",
    "notes/framework/research_records/packaging/one_script_checks.txt",
    "notes/framework/scripts_archive/packaging/check_package_scripts_windows.py",
    "notes/framework/scripts_archive/packaging/notes_package_one_script.py",
    "notes/framework/scripts_archive/packaging/commit_package_one_script.py",
]
SHARED = {
    "BUILDING.md": notes.edit_building,
    "notes/framework/framework_plan.md": notes.edit_plan,
    "notes/framework/scripts_archive/README.md": notes.edit_readme,
}
MESSAGE = (
    "Package scripts: one script per system builds the package from nothing, the static libraries built when one is "
    "missing (their source releases downloaded and their SHA-256 checked, now also on Windows with curl and certutil) "
    "and a build folder set up from another copy of the sources configured afresh; the Windows scripts find Visual "
    "Studio by vswhere; .gitattributes keeps .cmd files in CRLF and .sh files in LF; plan Sections 38.5 and 38.11 and "
    "BUILDING.md"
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
fd, index = tempfile.mkstemp(prefix="package-index-")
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
