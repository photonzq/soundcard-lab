"""Commits plan Section 61.5 (after an unplugged interface comes back, reopening the input leaves the output lost:
what the code does, the ways to make it one step, two small fixes) through a temporary index (TEMP_INDEX): the plan
rebuilt from HEAD's version by notes_section61_5.py in a scratch copy and compared with the working file, the archive
index from HEAD's version with this change's rows (also written into the working file), and the new files as they
are. What other sessions have changed in the same working files stays out. The branch moves only if it is still at
HEAD. Run from the repository root with the repository's own identity set.

Usage: python commit_section61_5.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "device_reopen/"
README = A + "README.md"
PLAN = "notes/framework/framework_plan.md"
NEW = [D + "section61_5.md", D + "notes_section61_5.py", D + "commit_section61_5.py"]
ROWS = (
    "\n## Reopening after an unplugged interface comes back (`device_reopen/`; plan Section 61.5)\n\n"
    "| Script | Purpose | Output |\n"
    "|---|---|---|\n"
    "| `device_reopen/section61_5.md` | The text of plan Section 61.5: code 60 reopens the input only, the output "
    "stays lost until code 64; the gateway asks code 43 every second whatever the output's state and never turns its "
    "tones off on an output loss; cases A to E for one step, two small fixes. | Historical |\n"
    "| `device_reopen/notes_section61_5.py` | Inserts `section61_5.md` at the end of plan Section 61. Idempotent. "
    "Argument: the repository root. | Historical |\n"
    "| `device_reopen/commit_section61_5.py` | The commit: the plan rebuilt from HEAD by that script, these rows and "
    "the scripts, through a temporary index. | Historical |\n")
MSG = (b"Plan Section 61.5: after an unplugged interface comes back, reopening the input leaves the output lost, as "
       b"the user saw on the Linux test computer (SOURCE_STATUS refused every second, the status still naming the "
       b"output). Not a fault of the engine: code 60 reopens the input only and the output waits for code 64. Found on "
       b"the way: the gateway asks code 43 every second whatever the output's state, and never turns its tones and "
       b"sources off on an output loss. Cases for one step (one button, code 60 reopening a lost output of the same "
       b"device, reopening by itself, the remaining step named, the dialog asking) and two small fixes, for the user\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`device_reopen/commit_section61_5.py`" in text:
        return text
    if not text.endswith("\n"):
        raise SystemExit("the archive index does not end with a line end")
    return text + ROWS


raw = pathlib.Path(README).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
new_readme = with_rows(raw.replace("\r\n", "\n"))
pathlib.Path(README).write_bytes((new_readme.replace("\n", "\r\n") if crlf else new_readme).encode("utf-8"))

old = git("rev-parse", "HEAD")
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="sec61-5-"))
try:
    dst = scratch / PLAN
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(git("show", f"{old}:{PLAN}", text=False))
    r = subprocess.run([sys.executable, D + "notes_section61_5.py", str(scratch)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"notes_section61_5.py on HEAD's plan failed: {r.stdout}{r.stderr}")
    data = dst.read_bytes().replace(b"\r\n", b"\n")
    w = pathlib.Path(PLAN).read_bytes().replace(b"\r\n", b"\n")
    print(("same as the working file: " if data == w else "DIFFERS from the working file: ") + PLAN)
    blobs[PLAN] = data
finally:
    shutil.rmtree(scratch, ignore_errors=True)
blobs[README] = with_rows(git("show", f"{old}:{README}", text=False).decode("utf-8")).encode("utf-8")
w = pathlib.Path(README).read_bytes().replace(b"\r\n", b"\n")
print(("same as the working file: " if blobs[README] == w else "DIFFERS from the working file: ") + README)
for path in NEW:
    blobs[path] = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
if "--dry-run" in sys.argv:
    print("dry run: nothing committed")
    raise SystemExit(0)

env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path, data in blobs.items():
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
