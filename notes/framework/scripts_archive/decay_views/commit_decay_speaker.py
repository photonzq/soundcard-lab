"""Commits the user's decision on the Speaker case's time range (9 ms kept; framework_plan.md, Section 122.8) through a
temporary index (TEMP_INDEX): the plan, interfaces.md and frontend/web/fra_decay.js rebuilt from HEAD's versions in a
scratch copy by edit_decay_speaker.py, the archive index from HEAD's version with this change's rows (also written into
the working index), so that what other sessions have changed in the same working files stays out; each rebuilt file is
compared with the working file. The branch moves only if it is still at HEAD. Run from the repository root with the
repository's own identity set.

Usage: python commit_decay_speaker.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "decay_views/"
README = A + "README.md"
EDITED = ["notes/framework/framework_plan.md", "notes/framework/interfaces.md", "frontend/web/fra_decay.js"]
NEW = [D + "edit_decay_speaker.py", D + "commit_decay_speaker.py"]
ANCHOR = ("| `decay_views/commit_decay_built.py` | The commit: the shared files rebuilt from HEAD's versions by the three "
          "scripts above, these rows, the new gateway and page files and the scripts, through a temporary index. | "
          "Historical |\n")
ROWS = (
    "| `decay_views/edit_decay_speaker.py` | The user's decision to keep the Speaker case's time range at 9 ms with its "
    "10 ms window: plan Sections 122.7 and 122.8 (the decision, the case's settings, the refusal of a longer range; the "
    "item taken off the list left for the user), interfaces.md Section 13.10, and fra_decay.js (the cases' comment, the "
    "information note). Argument: the repository root. | Historical |\n"
    "| `decay_views/commit_decay_speaker.py` | The commit: those three files rebuilt from HEAD's versions by that script, "
    "these rows and the two scripts, through a temporary index. | Historical |\n")
MSG = (b"Decay views: the Speaker case keeps its time range of 9 ms with its 10 ms window, as the user decided (the "
       b"cumulative spectral decay needs the range shorter than the window; an 11 ms window with the 10 ms range was "
       b"the other way). Plan Section 122.8 states the decision, the case's settings (first slice 11 ms wide, 90.9 Hz; "
       b"last 2 ms, 500 Hz) and the refusal of a longer range, and drops it from the list left for the user; Section "
       b"122.7 points to it; interfaces.md Section 13.10 gives the reason beside the case; fra_decay.js says it in the "
       b"cases' comment and in the pop-up's information note, which now says REW should draw the same slices rather "
       b"than that it does. fra_page_check and fra_decay_render_check pass\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`decay_views/edit_decay_speaker.py`" in text:
        return text
    if text.count(ANCHOR) != 1:
        raise SystemExit("the archive index's anchor is not there once")
    return text.replace(ANCHOR, ANCHOR + ROWS)


raw = pathlib.Path(README).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
new_readme = with_rows(raw.replace("\r\n", "\n"))
pathlib.Path(README).write_bytes((new_readme.replace("\n", "\r\n") if crlf else new_readme).encode("utf-8"))

old = git("rev-parse", "HEAD")
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="decay-speaker-"))
try:
    for path in EDITED:
        dst = scratch / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(git("show", f"{old}:{path}", text=False))
    r = subprocess.run([sys.executable, D + "edit_decay_speaker.py", str(scratch)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"edit_decay_speaker.py on HEAD's files failed: {r.stdout}{r.stderr}")
    for path in EDITED:
        data = (scratch / path).read_bytes().replace(b"\r\n", b"\n")
        work = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
        if data == work:
            print(f"same as the working file: {path}")
        else:
            a, b = data.split(b"\n"), work.split(b"\n")
            print(f"DIFFERS from the working file (others' edits stay out): {path}, {len(a)} against {len(b)} lines")
        blobs[path] = data
finally:
    shutil.rmtree(scratch, ignore_errors=True)
blobs[README] = with_rows(git("show", f"{old}:{README}", text=False).decode("utf-8")).encode("utf-8")
work = pathlib.Path(README).read_bytes().replace(b"\r\n", b"\n")
print(("same as the working file: " if blobs[README] == work else "DIFFERS from the working file: ") + README)
for path in NEW:
    blobs[path] = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
if "--dry-run" in sys.argv:
    raise SystemExit("dry run: nothing committed")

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
