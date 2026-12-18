"""Commits plan Section 89.8 as rewritten with the Linux loop's findings, the probe scripts and their index rows, with
every blob written from an ordinary read of the file (git's own read of a file on this Drive checkout can give stale
bytes). The plan's blob is the file as it is (its only changes against HEAD are Section 89.8's); the index's blob is
HEAD's index plus these rows (readme_linux_probe.insert_rows), so that other sessions' edits to it stay out. A temporary
index (TEMP_INDEX) is built from HEAD; the branch moves only if it is still at HEAD. Run from the repository root with
the repository's own identity set."""
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from readme_linux_probe import insert_rows  # noqa: E402

D = "notes/framework/scripts_archive/fra_align_delay/"
FILES = [
    "notes/framework/framework_plan.md",
    D + "section89_8.md",
    D + "linux_search_check.sh",
    D + "linux_path_probe.py",
    D + "linux_path_probe.sh",
    D + "linux_align_probe.py",
    D + "notes_linux_probe.py",
    D + "readme_linux_probe.py",
    D + "commit_linux_probe.py",
]
README = "notes/framework/scripts_archive/README.md"
MSG = (b"Plan Section 89.8: the Linux loop's pilot arrives in 0.12 s but 32 dB under the noise; Align delay of 3 s, "
       b"then a stepped run, passed there\n")


def git(*args, input=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode()}")
    return r.stdout.decode().strip()


def blob_of(data):
    assert b"\x00" not in data
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    return b


old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in FILES:
    data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    git("update-index", "--add", "--cacheinfo", f"100644,{blob_of(data)},{path}", env=env)
head_readme = subprocess.run(["git", "show", f"{old}:{README}"], capture_output=True).stdout.decode("utf-8")
readme = insert_rows(head_readme.replace("\r\n", "\n")).encode("utf-8")
git("update-index", "--cacheinfo", f"100644,{blob_of(readme)},{README}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
