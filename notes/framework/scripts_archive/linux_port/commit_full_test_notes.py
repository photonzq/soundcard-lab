"""Commits the full Linux test run's notes (framework_plan.md, Sections 37.5 and 98.8), the run's script and these
scripts, with the scripts archive's index; each blob written from an ordinary read of the file (git's own read on this
Drive checkout can give stale bytes) and keeping its mode, through a temporary index (TEMP_INDEX) built from HEAD; the
branch moves only if it is still at HEAD. The plan and the index must differ from HEAD by this change's hunks alone.
Run from the repository root with the repository's own identity set."""
import os
import pathlib
import subprocess

A = "notes/framework/scripts_archive/"
D = A + "linux_port/"
FILES = ["notes/framework/framework_plan.md", A + "README.md"] + [D + n for n in [
    "linux_full_test.sh", "notes_full_test_a2954c5.py", "readme_linux_full_test.py", "commit_full_test_notes.py"]]
MSG = (b"Plan Sections 37.5 and 98.8: the full Linux run at a2954c52, no compiler warning, the suite 46 of 58, the "
       b"package checked with fft_wisdom\n")


def git(*args, input=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode()}")
    return r.stdout.decode().strip()


old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in FILES:
    data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    assert b"\x00" not in data, path
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    listed = git("ls-tree", old, "--", path)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{b},{path}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
