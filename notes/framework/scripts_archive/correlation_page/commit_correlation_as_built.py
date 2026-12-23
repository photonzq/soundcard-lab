"""Commits plan Section 145.18 (the correlation page as built) through a temporary index (TEMP_INDEX): the plan
rebuilt from HEAD's version by notes_correlation_as_built.py in a scratch copy, the
archive index from HEAD's version with this change's rows (also written into the working file), and the two scripts, so
that what other sessions have changed in the same working files stays out; the rebuilt plan is compared with the
working file. Modes kept; the branch moves only if it is still at HEAD. Run from the repository root with the
repository's own identity set.

Usage: python commit_correlation_as_built.py [--dry-run]"""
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
NEW = [D + "notes_correlation_as_built.py", D + "commit_correlation_as_built.py"]
ANCHOR = ("| `correlation_page/commit_correlation_active_lists.py` | The commit: the shared files rebuilt from HEAD by "
          "the two scripts, these rows and the scripts, through a temporary index. | Historical |\n")
ROWS = (
    "| `correlation_page/notes_correlation_as_built.py` | Plan Section 145.18: the correlation page and the active "
    "channels as built, the choices the build made within the design, what was checked and what was not run. "
    "Argument: the repository root. | Historical |\n"
    "| `correlation_page/commit_correlation_as_built.py` | The commit: the plan rebuilt from HEAD's version by that "
    "script, these rows and the two scripts, through a temporary index. | Historical |\n")
MSG = (b"Plan Section 145.18: the correlation page and the active channels as built (edb38865, 34ff3908, 48bafe81, "
       b"fb2a273c): the engine's averager, slot 13 and codes 23 to 26; the gateway's part, kind 12 and presets; the "
       b"page at /correlation and the Settings dialog's active channels; every page's lists among the active "
       b"inputs. Choices within the design: an autocorrelation's automatic peak its largest value past the first "
       b"zero crossing, at most 1024 entries, the averager on the processing thread, one input kept active. Checked "
       b"and not run: no live run on a device, the live page checks updated but not run, no Linux build\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`correlation_page/commit_correlation_as_built.py`" in text:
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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="corr-asbuilt-"))
try:
    dst = scratch / PLAN
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(git("show", f"{old}:{PLAN}", text=False))
    for script in ("notes_correlation_as_built.py",):
        r = subprocess.run([sys.executable, D + script, str(scratch)], capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"{script} on HEAD's plan failed: {r.stdout}{r.stderr}")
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
