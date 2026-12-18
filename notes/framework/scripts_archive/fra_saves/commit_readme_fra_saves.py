"""Commits the scripts archive's index with the fra_saves/ rows in a section of their own, and readme_fra_saves_section.py
and this script, each blob written from an ordinary read of the file (git's own read on this Drive checkout can give
stale bytes), through a temporary index (TEMP_INDEX) built from HEAD; the branch moves only if it is still at HEAD. Run
from the repository root with the repository's own identity set."""
import os
import pathlib
import subprocess

D = "notes/framework/scripts_archive/"
FILES = [D + "README.md", D + "fra_saves/readme_fra_saves_section.py", D + "fra_saves/commit_readme_fra_saves.py"]
MSG = b"Scripts archive index: the FRA Save buttons' scripts in a section of their own, out of the race fixes' table\n"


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
    assert b"\x00" not in data
    blob = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", blob], capture_output=True).stdout == data
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
