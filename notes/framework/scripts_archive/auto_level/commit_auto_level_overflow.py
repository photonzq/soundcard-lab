"""Commits plan Section 143.7's rule of no overflow under the automatic level (the user's choice, the target of -1 dBFS
and the band of +-2 dB kept) and its cases (Eq. 525) through a temporary index (TEMP_INDEX): the plan rebuilt from
HEAD's version by notes_auto_level_overflow.py in a scratch copy, the archive index from HEAD's version with its rows
added after the choices' (also written into the working index), and the two scripts; each rebuilt file is compared with
the working file. The branch moves only if it is still at HEAD. Run from the repository root with the repository's own
identity set.

Usage: python commit_auto_level_overflow.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "auto_level/"
PLAN = "notes/framework/framework_plan.md"
README = A + "README.md"
NEW = [D + "notes_auto_level_overflow.py", D + "commit_auto_level_overflow.py"]
ANCHOR = ("| `auto_level/commit_auto_level_choices.py` | The commit: the plan rebuilt from HEAD's version by that script, "
          "these rows and the two scripts, through a temporary index. | Historical |\n")
ROWS = ("| `auto_level/notes_auto_level_overflow.py` | Plan Section 143.7: the user's rule that no window may overflow "
        "under the automatic level (the drive lowered and the point measured again), the target of -1 dBFS and the "
        "band of +-2 dB kept, with the cases of how far to lower (a fixed step, the band's width, or from the share of "
        "samples at full scale, Eq. 525) and the details for the user. Argument: the repository root. | Historical |\n"
        "| `auto_level/commit_auto_level_overflow.py` | The commit: the plan rebuilt from HEAD's version by that script, "
        "these rows and the two scripts, through a temporary index. | Historical |\n")
MSG = (b"Plan Section 143.7: the user's rule of no overflow under the automatic level: a window in which an input "
       b"reaches full scale is never accepted, the drive is lowered and the point measured again, so that the target "
       b"of -1 dBFS and the band of +-2 dB stay; the cases of how far to lower the drive (a fixed step, the band's "
       b"width, or from the share of the window's samples at full scale, Eq. 525) and two details for the user\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`auto_level/notes_auto_level_overflow.py`" in text:
        return text
    if text.count(ANCHOR) != 1:
        raise SystemExit("the archive index's anchor is not there once")
    return text.replace(ANCHOR, ANCHOR + ROWS)


def write_working(path, fn):
    raw = pathlib.Path(path).read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    new = fn(raw.replace("\r\n", "\n"))
    pathlib.Path(path).write_bytes((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


write_working(README, with_rows)
old = git("rev-parse", "HEAD")
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="auto-level-overflow-"))
try:
    dst = scratch / PLAN
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(git("show", f"{old}:{PLAN}", text=False))
    r = subprocess.run([sys.executable, D + "notes_auto_level_overflow.py", str(scratch)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"the section on HEAD's plan failed: {r.stdout}{r.stderr}")
    blobs[PLAN] = dst.read_bytes().replace(b"\r\n", b"\n")
finally:
    shutil.rmtree(scratch, ignore_errors=True)
blobs[README] = with_rows(git("show", f"{old}:{README}", text=False).decode("utf-8")).encode("utf-8")
for path in (PLAN, README):
    work = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    print(("same as the working file: " if blobs[path] == work else "DIFFERS from the working file: ") + path)
for path in NEW:
    data = pathlib.Path(path).read_bytes()
    blobs[path] = data if path.endswith(".png") else data.replace(b"\r\n", b"\n")
if "--dry-run" in sys.argv:
    raise SystemExit("dry run: nothing committed")

env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path, data in blobs.items():
    if not path.endswith(".png"):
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
