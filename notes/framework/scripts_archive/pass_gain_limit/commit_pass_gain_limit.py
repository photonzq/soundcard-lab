"""Commits the pass-through's gain limit fix (framework_plan.md, Section 30.8) through a temporary index (TEMP_INDEX):
generator.js, generator.html, generator_page_check.js, interfaces.md and the plan rebuilt from HEAD's versions by
edit_pass_gain_limit.py in a scratch copy and compared with the working files, the archive index from HEAD's version
with this change's rows (also written into the working file), and the two scripts, so that what other sessions have
changed in the same working files stays out. Modes kept; the branch moves only if it is still at HEAD. Run from the
repository root with the repository's own identity set.

Usage: python commit_pass_gain_limit.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "pass_gain_limit/"
README = A + "README.md"
SHARED = ["frontend/web/generator.js", "frontend/web/generator.html", "frontend/checks/generator_page_check.js",
          "notes/framework/interfaces.md", "notes/framework/framework_plan.md"]
NEW = [D + "edit_pass_gain_limit.py", D + "commit_pass_gain_limit.py"]
ANCHOR = ("| `correlation_page/commit_correlation_phat_bubble.py` | The commit: correlation.html rebuilt from HEAD by the "
          "edit script, these rows and the three scripts, through a temporary index. | Historical |\n")
ROWS = (
    "| `pass_gain_limit/edit_pass_gain_limit.py` | Plan Section 30.8: the pass-through's gain limit takes any value and "
    "its bubble no longer says that 0 dB keeps a loop from howling (the user's correction); the source dialog keeps a "
    "limit typed in the pass-through box until Set (sentDialog left the box's fields marked), the field's step any; "
    "the page check; interfaces.md 23.6; Table 60's row. Idempotent. Argument: the repository root. | Historical |\n"
    "| `pass_gain_limit/commit_pass_gain_limit.py` | The commit: the five shared files rebuilt from HEAD by the edit "
    "script, these rows and the two scripts, through a temporary index. | Historical |\n")
MSG = (b"The pass-through's gain limit: a row's gain can exceed 1 and the limit's explanation no longer says that 0 dB "
       b"keeps a loop through the air from howling, as the user asked (plan Section 30.8). By Eq. (85) the loop howls "
       b"where the gain, with the input filter and the row's filter, times the coupling reaches 1, and the coupling "
       b"can exceed 0 dB; Table 60's row says so now. The bug found on the way: a source sent from the dialog cleared "
       b"the pass-through box's edited marks, so a limit typed and not yet set was refilled with the gateway's 0 dB "
       b"and the row's gain refused; the box's fields now stay as typed until Set, and the limit takes fractions. "
       b"The default stays 0 dB, its cases written out\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`pass_gain_limit/commit_pass_gain_limit.py`" in text:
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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="pass-limit-"))
try:
    for path in SHARED:
        dst = scratch / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(git("show", f"{old}:{path}", text=False))
    r = subprocess.run([sys.executable, D + "edit_pass_gain_limit.py", str(scratch)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"edit_pass_gain_limit.py on HEAD's files failed: {r.stdout}{r.stderr}")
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
