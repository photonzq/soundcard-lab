"""Commits every header time as ISO 8601 and as Unix seconds (interfaces.md, Section 37.1) through a temporary index
(TEMP_INDEX): impedance.cpp, fra_decay.js, fra_decay_render_check.py, the impedance check's reference data and
interfaces.md rebuilt from HEAD's versions by edit_header_unix_times.py in a scratch copy and compared with the working
files, the archive index from HEAD's version with this change's rows (also written into the working file), and the two
scripts, so that what other sessions have changed in the same working files stays out. Modes kept; the branch moves
only if it is still at HEAD. Run from the repository root with the repository's own identity set.

Usage: python commit_header_unix_times.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "csv_time/"
README = A + "README.md"
SHARED = ["gateway/src/impedance.cpp", "frontend/web/fra_decay.js", "frontend/checks/fra_decay_render_check.py",
          "gateway/checks/data/impedance_service.json", "notes/framework/interfaces.md"]
NEW = [D + "edit_header_unix_times.py", D + "commit_header_unix_times.py"]
ANCHOR = ("| `pass_gain_limit/commit_pass_gain_limit.py` | The commit: the five shared files rebuilt from HEAD by the edit "
          "script, these rows and the two scripts, through a temporary index. | Historical |\n")
ROWS = (
    "| `csv_time/edit_header_unix_times.py` | interfaces.md Section 37.1's rule, as the user asked: every time in a "
    "CSV's header as ISO 8601 and as Unix seconds, in the header only. The impedance sweep's CSV gets `measured` and "
    "`measured_unix` lines (the title keeps the run), the Thiele-Small CSV `free_air_measured` and `loaded_measured` "
    "with their `_unix` lines, the decay views' CSV its written lines; the decay render check; impedance_service.json's "
    "reference CSVs at the check's t0 from Python's datetime; Section 37.1, 37.2, 37.4. Idempotent. Argument: the "
    "repository root. | Historical |\n"
    "| `csv_time/commit_header_unix_times.py` | The commit: the five shared files rebuilt from HEAD by the edit script, "
    "these rows and the two scripts, through a temporary index. | Historical |\n")
MSG = (b"Every time in a CSV's header as ISO 8601 and as Unix seconds, in the header only, as the user asked "
       b"(interfaces.md, Section 37.1). The written time and a time series' time zero already were; the impedance "
       b"sweep's CSV now says when it was measured as measured: <ISO with offset> and measured_unix: <s> instead of a "
       b"local time without offset in its title, the Thiele-Small CSV its runs' times likewise, and the FRA decay "
       b"views' CSV, which had no time, its written lines. Rows keep their own time columns. The impedance check's "
       b"reference CSVs updated; the decay render check reads the two lines back\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`csv_time/commit_header_unix_times.py`" in text:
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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="csv-unix-"))
try:
    for path in SHARED:
        dst = scratch / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(git("show", f"{old}:{path}", text=False))
    r = subprocess.run([sys.executable, D + "edit_header_unix_times.py", str(scratch)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"edit_header_unix_times.py on HEAD's files failed: {r.stdout}{r.stderr}")
    for path in SHARED:
        data = (scratch / path).read_bytes().replace(b"\r\n", b"\n")
        work = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
        print(("same as the working file: " if data == work else "DIFFERS from the working file: ") + path)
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
