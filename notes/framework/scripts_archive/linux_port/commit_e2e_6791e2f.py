"""Commits the Linux end-to-end suite's results (framework_plan.md, Sections 37.5 and 89.8), its runner script and these
scripts, each blob written from an ordinary read of the file (git's own read on this Drive checkout can give stale
bytes) and keeping the mode HEAD gives it, the scripts archive's index as HEAD's plus these rows
(readme_e2e_suite_linux.insert_rows), through a temporary index (TEMP_INDEX) built from HEAD; the branch moves only
if it is still at HEAD. Run from the repository root with the repository's own identity set."""
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from readme_e2e_suite_linux import insert_rows  # noqa: E402

D = "notes/framework/scripts_archive/linux_port/"
FILES = ["notes/framework/framework_plan.md"] + [D + n for n in [
    "e2e_suite_linux.sh", "notes_e2e_6791e2f.py", "readme_e2e_suite_linux.py", "commit_e2e_6791e2f.py"]]
README = "notes/framework/scripts_archive/README.md"
MSG = (b"Plan Section 37.5: the end-to-end suite on the Linux test computer's E2x2 loop at 6791e2fd, 45 of 56; "
       b"Section 89.8: the loop gains +12.6 dB in exclusive mode, so the PipeWire path loses about 68 dB of its own\n")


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
    listed = git("ls-tree", old, "--", path)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{blob_of(data)},{path}", env=env)
head = subprocess.run(["git", "show", f"{old}:{README}"], capture_output=True).stdout.decode("utf-8")
readme = insert_rows(head.replace("\r\n", "\n")).encode("utf-8")
git("update-index", "--cacheinfo", f"100644,{blob_of(readme)},{README}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
