"""Commits case A of plan Section 61.5 and the gateway's two fixes (Section 61.6) through a temporary index
(TEMP_INDEX): the nine shared files rebuilt from HEAD's versions by edit_reopen_both.py, and the plan by
notes_section61_6.py, in a scratch copy, each compared with the working file; the archive index from HEAD's version
with this change's rows (also written into the working file); and the new files as they are. What other sessions have
changed in the same working files stays out. Modes kept; the branch moves only if it is still at HEAD. Run from the
repository root with the repository's own identity set.

Usage: python commit_section61_6.py [--dry-run]"""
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
SHARED = {"frontend/web/settings.js": "edit_reopen_both.py", "gateway/src/gw.h": "edit_reopen_both.py",
          "gateway/src/gw_core.cpp": "edit_reopen_both.py", "gateway/src/generator.cpp": "edit_reopen_both.py",
          "gateway/src/modules.h": "edit_reopen_both.py", "gateway/checks/gen_check.cpp": "edit_reopen_both.py",
          "frontend/checks/page_logic_check.js": "edit_reopen_both.py",
          "frontend/checks/settings_check.js": "edit_reopen_both.py",
          "notes/framework/interfaces.md": "edit_reopen_both.py", PLAN: "notes_section61_6.py"}
NEW = [D + "edit_reopen_both.py", D + "section61_6.md", D + "notes_section61_6.py", D + "commit_section61_6.py"]
ANCHOR = ("| `device_reopen/commit_section61_5.py` | The commit: the plan rebuilt from HEAD by that script, these rows "
          "and the scripts, through a temporary index. | Historical |\n")
ROWS = (
    "| `device_reopen/edit_reopen_both.py` | Case A of plan Section 61.5: the Settings dialog's one button, Reopen "
    "input and output, while both streams are lost (the input's request, then the output's; the input's alone on "
    "ASIO); the gateway asks code 43 only while the output runs (`gw_output_gone`) and turns its tones and sources off "
    "once on an output loss (`gen_output_lost`); the status names the button; page_logic_check, settings_check, "
    "gen_check block 13; interfaces.md 8.12 and 9.7. Idempotent. Argument: the repository root. | Historical |\n"
    "| `device_reopen/section61_6.md` | The text of plan Section 61.6, as built and checked. | Historical |\n"
    "| `device_reopen/notes_section61_6.py` | Inserts `section61_6.md` at the end of plan Section 61. Idempotent. "
    "Argument: the repository root. | Historical |\n"
    "| `device_reopen/commit_section61_6.py` | The commit: the nine shared files and the plan rebuilt from HEAD by the "
    "two scripts, these rows and the scripts, through a temporary index. | Historical |\n")
MSG = (b"One button for both lost streams, as the user chose (case A of plan Section 61.5; 61.6 as built): while "
       b"the input and the output are both lost or failed, the Settings dialog shows Reopen input and output in place "
       b"of the two buttons, asks as the input's does, and sends the input's request and then the output's (the input's "
       b"alone on an ASIO driver). With the two fixes: the gateway no longer asks for the sources' status (code 43) "
       b"while the output is lost, which the engine refused every second, and turns its tones and sources off once "
       b"on the loss, saying why; the status names the button that brings the stream back. Page checks, gen_check "
       b"(1885) and main_check (1077) pass, MSVC /W4 without a warning; not tried with a real unplugging\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`device_reopen/commit_section61_6.py`" in text:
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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="sec61-6-"))
try:
    for path in SHARED:
        dst = scratch / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(git("show", f"{old}:{path}", text=False))
    for script in sorted(set(SHARED.values())):
        r = subprocess.run([sys.executable, D + script, str(scratch)], capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"{script} on HEAD's files failed: {r.stdout}{r.stderr}")
    for path in SHARED:
        data = (scratch / path).read_bytes().replace(b"\r\n", b"\n")
        w = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
        print(("same as the working file: " if data == w else "DIFFERS from the working file: ") + path)
        blobs[path] = data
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
