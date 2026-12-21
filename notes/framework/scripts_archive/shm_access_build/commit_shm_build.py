"""Commits the helper library built with the check programs (engine/CMakeLists.txt, engine/README.md,
frontend/README.md, frontend/scm_client/atomics.py), interfaces.md Section 7.2 and these scripts through a temporary
index (TEMP_INDEX) built from HEAD: blobs from an ordinary read with LF line ends, modes kept, the branch moved only if
it is still at HEAD. Run from the repository root with the repository's own identity set."""
import os
import pathlib
import subprocess

A = "notes/framework/scripts_archive/"
D = A + "shm_access_build/"
FILES = ["engine/CMakeLists.txt", "engine/README.md", "frontend/README.md", "frontend/scm_client/atomics.py",
         "notes/framework/interfaces.md", A + "README.md", D + "notes_shm_build_options.py", D + "edit_shm_build.py",
         D + "check_shm_targets.ps1", D + "check_atomics_loading.py", D + "notes_shm_build_built.py",
         D + "commit_shm_build.py"]
MSG = (b"Engine build: the helper library shm_access, which only the Python client of the checks loads, is left out of "
       b"the default target and built with the check programs (the target diagnostics: build.ps1 -Checks, build.sh "
       b"--checks) or by its name; atomics.py's message when it is missing names these; engine/README.md and "
       b"frontend/README.md say so; interfaces.md Section 7.2 records who loads it, the three ways, the user's choice "
       b"and the checks\n")


def git(*args, input=None, env=None):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip()


old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in FILES:
    data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    assert b"\x00" not in data and b"\r" not in data, path
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    listed = git("ls-tree", old, "--", path)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{b},{path}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
