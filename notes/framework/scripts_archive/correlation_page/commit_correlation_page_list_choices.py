"""Commits plan Section 145.12 (the user's four choices on the active channels and the three cases they open) through
a temporary index (TEMP_INDEX): the plan rebuilt from HEAD's version by notes_correlation_page_list_choices.py in a
scratch copy, the
archive index from HEAD's version with this change's rows (also written into the working file), and the two scripts, so
that what other sessions have changed in the same working files stays out; the rebuilt plan is compared with the
working file. Modes kept; the branch moves only if it is still at HEAD. Run from the repository root with the
repository's own identity set.

Usage: python commit_correlation_page_list_choices.py [--dry-run]"""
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
NEW = [D + "notes_correlation_page_list_choices.py", D + "commit_correlation_page_list_choices.py"]
ANCHOR = ("| `correlation_page/commit_correlation_page_where.py` | The commit: the plan rebuilt from HEAD's "
          "version by that script, these rows and the two scripts, through a temporary index. | Historical |\n")
ROWS = (
    "| `correlation_page/notes_correlation_page_list_choices.py` | Plan Section 145.12: the user's four choices on "
    "the active channels (the list in the Settings dialog, every page that offers a channel honouring it, the three "
    "offsets of an output's pair offered on the page, the outputs ticked) and the three cases that honouring it on "
    "every page opens (a channel made inactive under a page, the presets, the list when the streams change), each "
    "with its mechanism, what follows and a suggestion. Runs after `notes_correlation_page_where.py`. Argument: the "
    "repository root. | Historical |\n"
    "| `correlation_page/commit_correlation_page_list_choices.py` | The commit: the plan rebuilt from HEAD's version "
    "by that script, these rows and the two scripts, through a temporary index. | Historical |\n")
MSG = (b"Plan Section 145.12: the user's choices on the active channels: the list is set in the Settings dialog, "
       b"every page that offers a channel honours it (the lock-in and its PLLs, FRA, Sweeps, Impedance, meters, XY, "
       b"Filters, calibration, the main page's trigger and spectrogram inputs), the correlation page offers the three "
       b"offsets of an output's pair, and the active outputs are those ticked. The cases this opens, each with a "
       b"suggestion: a channel made inactive under a page (kept and marked suggested), the presets (carry the list; "
       b"an item naming a left-out channel set and marked), and the list when the streams change (kept per device "
       b"suggested)\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`correlation_page/commit_correlation_page_list_choices.py`" in text:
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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="corr-list-"))
try:
    dst = scratch / PLAN
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(git("show", f"{old}:{PLAN}", text=False))
    r = subprocess.run([sys.executable, D + "notes_correlation_page_list_choices.py", str(scratch)],
                       capture_output=True, text=True)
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
