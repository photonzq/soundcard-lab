"""Commits plan Section 145.7 (the user's choice of an averager of the correlation page's own, and why its mathematics
owes nothing to the spectrum) through a temporary index (TEMP_INDEX): the plan rebuilt from HEAD's version by
notes_correlation_page_choice.py in a scratch copy, the archive index from HEAD's version with this change's rows (also
written into the working file), and the two scripts, so that what other sessions have changed in the same working
files stays out; the rebuilt plan is compared with the working file. Modes kept; the branch moves only if it is still
at HEAD. Run from the repository root with the repository's own identity set.

Usage: python commit_correlation_page_choice.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "correlation_page/"
README = A + "README.md"
PLAN = "notes/framework/framework_plan.md"
NEW = [D + "notes_correlation_page_choice.py", D + "commit_correlation_page_choice.py"]
ANCHOR = ("| `correlation_page/commit_correlation_page_design.py` | The commit: the plan rebuilt from HEAD's version by that "
          "script, this section, the ignore line, the figures and the scripts, through a temporary index. | "
          "Historical |\n")
ROWS = (
    "| `correlation_page/notes_correlation_page_choice.py` | Plan Section 145.7: the user's choice of design B, an "
    "averager of its own, on the condition that its mathematics does not depend on the spectrum's, the code read to "
    "show that it does not, and the three things a build settles (the averaging modes, an accumulator per pair, the "
    "autocorrelation normalised by its value at lag 0). Runs after `notes_correlation_page_design.py`. Argument: the "
    "repository root. | Historical |\n"
    "| `correlation_page/commit_correlation_page_choice.py` | The commit: the plan rebuilt from HEAD's version by that "
    "script, these rows and the two scripts, through a temporary index. | Historical |\n")
MSG = (b"Plan Section 145.7: the user's choice for the correlation page, design B, an averager of its own in the engine, "
       b"on the condition that its mathematics does not depend on the spectrum's. The code read shows it does not: "
       b"welch_correlation and process_segment (engine/src/spectrum.cpp) use only the averager's own products, "
       b"energies, window, record length and average, so a second averager from the same code shares functions with "
       b"the spectrum but no state or setting. Three things a build settles: linear, exponential and latest-record "
       b"averages only (Peak hold and the vector average give no average an autocorrelation can use), an accumulator "
       b"per pair sharing one transform per input, and each autocorrelation normalised by its own value at lag 0\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`correlation_page/commit_correlation_page_choice.py`" in text:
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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="corr-choice-"))
try:
    dst = scratch / PLAN
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(git("show", f"{old}:{PLAN}", text=False))
    r = subprocess.run([sys.executable, D + "notes_correlation_page_choice.py", str(scratch)], capture_output=True,
                       text=True)
    if r.returncode != 0:
        raise SystemExit(f"the notes script on HEAD's plan failed: {r.stdout}{r.stderr}")
    data = dst.read_bytes().replace(b"\r\n", b"\n")
    work = pathlib.Path(PLAN).read_bytes().replace(b"\r\n", b"\n")
    print(("same as the working file: " if data == work else "DIFFERS from the working file: ") + PLAN)
    blobs[PLAN] = data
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
