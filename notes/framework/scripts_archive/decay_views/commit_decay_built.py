"""Commits the decay views as built (framework_plan.md, Sections 122.7 and 122.8; interfaces.md, Section 13.10) through
a temporary index (TEMP_INDEX): the shared files rebuilt from HEAD's versions in a scratch copy by this folder's scripts
(edit_decay_code.py for fra.cpp, fra.js, fra.html, fra.css and fra_page_check.js; notes_decay_choices.py and then
notes_decay_built.py for the plan and interfaces.md), the archive index from HEAD's version with this change's rows
(also written into the working index), so that what other sessions have changed in the same working files stays out;
each rebuilt file is compared with the working file. The new gateway and page files and the scripts are taken from the
working tree. Modes kept; the branch moves only if it is still at HEAD. Run from the repository root with the
repository's own identity set.

Usage: python commit_decay_built.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "decay_views/"
README = A + "README.md"
EDITED = ["gateway/src/fra.cpp", "frontend/web/fra.js", "frontend/web/fra.html", "frontend/web/fra.css",
          "frontend/checks/fra_page_check.js", "notes/framework/framework_plan.md", "notes/framework/interfaces.md"]
SCRIPTS = ["edit_decay_code.py", "notes_decay_choices.py", "notes_decay_built.py"]
NEW = ["gateway/src/decay_views.h", "gateway/src/decay_views.cpp", "gateway/checks/decay_views_check.cpp",
       "frontend/web/fra_decay.js", "frontend/checks/fra_decay_render_check.py"] + \
      [D + s for s in ["md_wrap.py"] + SCRIPTS + ["commit_decay_built.py"]]
ANCHOR = ("| `decay_views/commit_decay_design.py` | The commit: the plan rebuilt from HEAD's version by that script, these "
          "rows, the ignore line, the figures and the scripts, through a temporary index. | Historical |\n")
ROWS = (
    "| `decay_views/md_wrap.py` | The span-safe wrapping of the plan's paragraphs from notes_decay_design.py, as a module "
    "the later note scripts import. | Imported |\n"
    "| `decay_views/notes_decay_choices.py` | Plan Section 122.7: the user's choices (all three views, computed in the "
    "gateway, drawn in 3D as the waterfall, over the room table's band, the Room and Speaker cases, Save CSV) and what "
    "REW's documentation says of exchanging the export. Argument: the repository root. | Historical |\n"
    "| `decay_views/notes_decay_built.py` | Plan Section 122 brought to REW's meaning of the Window (Eqs. 480 and 481, "
    "Tables 304 and 305), Section 122.8, the views as built (Table 306), and interfaces.md Section 13.10 (the request, "
    "the computation, the reply, the page, Save CSV, the checks). Runs after notes_decay_choices.py. Argument: the "
    "repository root. | Historical |\n"
    "| `decay_views/edit_decay_code.py` | The edits of shared files: the gateway's FRA action decay (fra.cpp), the Room "
    "acoustics panel's Decay… button and the scripts (fra.html), the pop-up's mount and calls (fra.js), its layout "
    "(fra.css), the page check's script list. Argument: the repository root. | Historical |\n"
    "| `decay_views/commit_decay_built.py` | The commit: the shared files rebuilt from HEAD's versions by the three "
    "scripts above, these rows, the new gateway and page files and the scripts, through a temporary index. | "
    "Historical |\n")
MSG = (b"Decay views of the FRA page's impulse response, built (plan Section 122.8): the gateway computes the sliding "
       b"window, the cumulative spectral decay and the burst decay from the impulse it keeps (decay_views.cpp, the FRA "
       b"action decay, reply fra_decay) with REW's definitions, the Window being the right side and the resolution "
       b"1/(rise + window); a pop-up of the Room acoustics panel (fra_decay.js, Decay...) draws the slices in 3D with "
       b"wf3d.js over the room table's band, starts from the Room or the Speaker case (its range 9 ms, under the "
       b"CSD's 10 ms window), thins the drawing when the plot cannot hold every slice, and saves the slices as CSV in "
       b"REW's text conventions; the delays written as short decimals. Checks: decay_views_check (24), "
       b"fra_decay_render_check (20), fra_page_check. Plan Sections 122.7 and 122.8 (Table 306), Eqs. 480 and 481 "
       b"and Tables 304 and 305 corrected to REW's Window; interfaces.md Section 13.10\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`decay_views/notes_decay_built.py`" in text:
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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="decay-built-"))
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
