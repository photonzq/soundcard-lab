"""Commits the user's two later choices for the automatic level (framework_plan.md, Section 143.8): the Impedance
page's readouts name the stimulus level of the point at the cursor ("Stim. -12.5 dBFS"), and the automatic level's
visible words say Stimulus. Through a temporary index (TEMP_INDEX): the shared files rebuilt from HEAD's versions in a
scratch copy by this folder's scripts (edit_auto_level_drive_readout.py, then edit_auto_level_stimulus_words.py, for
the pages and their checks; notes_auto_level_stimulus.py for the plan and interfaces.md), the archive index from HEAD's
version with this change's rows (also written into the working index), so that what other sessions have changed in the
same working files stays out; each rebuilt file is compared with the working file. The gateway's and the engine's
files, the popup's module and the render check, whose differences from HEAD were read hunk by hunk to be this change
alone, and the scripts are taken from the working tree. Modes kept; the branch moves only if it is still at HEAD. Run
from the repository root with the repository's own identity set.

Usage: python commit_auto_level_stimulus.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "auto_level/"
README = A + "README.md"
EDITED = ["frontend/web/impedance.js", "frontend/checks/impedance_page_check.js", "frontend/web/fra.html",
          "frontend/web/sweeps.html", "frontend/web/fra.js", "frontend/web/sweeps.js",
          "frontend/checks/fra_page_check.js", "frontend/checks/sweeps_page_check.js",
          "notes/framework/framework_plan.md", "notes/framework/interfaces.md"]
SCRIPTS = ["edit_auto_level_drive_readout.py", "edit_auto_level_stimulus_words.py", "notes_auto_level_stimulus.py"]
CODE = ["gateway/src/impedance.cpp", "gateway/checks/impedance_check.cpp", "engine/src/fra_run.cpp",
        "frontend/web/auto_level_ui.js", "frontend/checks/auto_level_render_check.py"] + \
       [D + s for s in SCRIPTS + ["commit_auto_level_stimulus.py"]]
ANCHOR = ("| `auto_level/commit_auto_level_built.py` | The commit: the shared files rebuilt from HEAD's versions by the three "
          "scripts above, the sweeper's files from the working tree, read hunk by hunk, these rows, the page module, the "
          "render check and the scripts, through a temporary index. | Historical |\n")
ROWS = (
    "| `auto_level/edit_auto_level_drive_readout.py` | The Impedance page's plot readouts end with the stimulus level of "
    "the point at the cursor, \", Stim. -12.5 dBFS\", for a sweep made with the automatic level (the result's "
    "`drive_dbfs`), the user's choice in place of a trace; the page check's cases. Argument: the repository root. | "
    "Historical |\n"
    "| `auto_level/edit_auto_level_stimulus_words.py` | The automatic level's visible words say Stimulus, as the pages "
    "name what a measurement plays (IMP-27), at the user's word: the Stimulus level panels of the FRA and Sweeps pages "
    "and the Sweeps page's box in Plots, the Impedance tip of Input held, the comments and the checks' names; the data's "
    "names stay. Runs after `edit_auto_level_pages.py` and `edit_auto_level_scripts.py`. Argument: the repository "
    "root. | Historical |\n"
    "| `auto_level/notes_auto_level_stimulus.py` | Plan Section 143.8 (the pages, the Impedance readouts, the words, "
    "the checks) and interfaces.md (the `impedance_result` row's `drive_dbfs`, Section 13.11, Section 26.3's "
    "paragraph), each paragraph unwrapped, edited and wrapped again. Runs after `notes_auto_level_built.py`. Argument: "
    "the repository root. | Historical |\n"
    "| `auto_level/commit_auto_level_stimulus.py` | The commit: the shared files rebuilt from HEAD's versions by the "
    "three scripts above, the gateway's and the engine's files, the popup's module and the render check from the "
    "working tree, read hunk by hunk, these rows, through a temporary index. | Historical |\n")
MSG = (b"Automatic level: the stimulus level at the Impedance page's cursor, and the word Stimulus (plan Section 143.8, "
       b"the user's choices). The gateway passes each point's stimulus level of a device sweep made with the automatic "
       b"level into impedance_result as drive_dbfs (row 11 when row 12 has a mark; the partial results too), and the "
       b"Impedance page's plot readouts, the complex plane's too, end with \", Stim. -12.5 dBFS\" for the point at "
       b"the cursor, in place of a trace. The automatic level's visible words say Stimulus, as the pages name what a "
       b"measurement plays (ui_audit.md, IMP-27): the popup's Stimulus ceiling and its tips, the Stimulus level panels "
       b"of the FRA and Sweeps pages, the Impedance tip of Input held, and the engine's refusal \"Stimulus ceiling "
       b"above limit.\"; the data keep the name drive (drive_dbfs, the CSV columns, row 11). Notes: plan 143.8, "
       b"interfaces.md 13.11, 26.3 and the impedance_result row. Checks: impedance_check 2163, every gateway check "
       b"program, dsp_checks, command_checks, every page check, auto_level_render_check in a headless Edge\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`auto_level/commit_auto_level_stimulus.py`" in text:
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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="auto-level-stimulus-"))
try:
    for path in EDITED:
        dst = scratch / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(git("show", f"{old}:{path}", text=False))
    for s in SCRIPTS:
        r = subprocess.run([sys.executable, D + s, str(scratch)], capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"{s} on HEAD's files failed: {r.stdout}{r.stderr}")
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
for path in CODE:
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
