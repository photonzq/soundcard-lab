"""Commits plan Section 107.1, the renumbering, its scripts and the index rows through a temporary index (TEMP_INDEX) built from HEAD:
blobs from an ordinary read with LF line ends, modes kept, the branch moved only if it is still at HEAD. Run from the
repository root with the repository's own identity set."""
import os
import pathlib
import subprocess

A = "notes/framework/scripts_archive/"
E = A + "event_ring/"
TEXT = ["notes/framework/framework_plan.md", A + "README.md"] + [E + n for n in [
    "section107_1.md", "insert_section107_1.py", "commit_section107_1.py"]]
BINARY = []
MSG = (b"Plan Section 107.1: what the event ring carries, who reads it (the main page's list, the zero-run status, the "
       b"recordings' sidecars, the Python client) and what a lost or mixed record costs (Table 255); 107.2-107.5 renumbered\n")


def git(*args, input=None, env=None):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip()


old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in TEXT + BINARY:
    data = pathlib.Path(path).read_bytes()
    if path in TEXT:
        data = data.replace(b"\r\n", b"\n")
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
