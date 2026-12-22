"""Commits plan Section 140 (the zoom window's Status panel, layout A, and the cursor readout in slots of fixed width)
through a temporary index (TEMP_INDEX): zoomspectrum.html, zoomspectrum.js, the two zoom window checks, the plan and
interfaces.md rebuilt from HEAD's versions in a scratch copy by edit_zoom_status.py, notes_zoom_status_design.py and
notes_zoom_status_built.py, the archive index from HEAD's version with this change's rows at its end (also written into
the working index), so that what other sessions have changed in the same working files stays out; each rebuilt file is
compared with the working file. The scripts are taken from the working tree. The branch moves only if it is still at
HEAD. Run from the repository root with the repository's own identity set.

Usage: python commit_zoom_status.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "zoom_status/"
README = A + "README.md"
EDITED = ["frontend/web/zoomspectrum.html", "frontend/web/zoomspectrum.js", "frontend/checks/zoomspectrum_page_check.js",
          "frontend/checks/zoomspectrum_render_check.py", "notes/framework/framework_plan.md",
          "notes/framework/interfaces.md"]
SCRIPTS = ["edit_zoom_status.py", "notes_zoom_status_design.py", "notes_zoom_status_built.py"]
NEW = [D + s for s in SCRIPTS + ["commit_zoom_status.py"]]
ROWS = (
    "\n## The zoom window's Status panel (`zoom_status/`, plan Section 140)\n\n"
    "| Script | Purpose | Output |\n|---|---|---|\n"
    "| `zoom_status/notes_zoom_status_design.py` | Plan Section 140 to 140.3: the request, layouts A and B of the Status "
    "panel, the readout in fixed slots, the question. Argument: the repository root. | Historical |\n"
    "| `zoom_status/edit_zoom_status.py` | Layout A as the user chose it: zoomspectrum.html (the Status panel at the side "
    "column's top with the bar and the zoom's lines, the Reading panel gone, the readout's six slots), zoomspectrum.js "
    "(the slots filled, the records averaged in Status), zoomspectrum_page_check.js and zoomspectrum_render_check.py "
    "(the new structure; the readout's box holding still). Argument: the repository root. | Historical |\n"
    "| `zoom_status/notes_zoom_status_built.py` | Plan Section 140.4 (the choice, the panel and the readout as built, the "
    "checks) and interfaces.md Section 40.5 brought to them. Runs after notes_zoom_status_design.py. Argument: the "
    "repository root. | Historical |\n"
    "| `zoom_status/commit_zoom_status.py` | The commit: the shared files rebuilt from HEAD's versions by the three "
    "scripts above, these rows and the scripts, through a temporary index. | Historical |\n")
MSG = (b"Zoom spectrum window: the record in progress's bar and its text leave the plot's heading for a Status panel at "
       b"the top of the side column, which also holds the zoom's state, the records averaged, the centre, the span and "
       b"the resolution, each line in a reserved room (layout A, as the user chose; the Reading panel is gone, its "
       b"information note moved to Status); the cursor readout becomes six slots of fixed width in the monospace font, "
       b"so that nothing in the heading moves as the pointer moves. Checks: zoomspectrum_page_check (the structure, the "
       b"readout from its slots), zoomspectrum_render_check (the readout's box 457.0 px and the scale controls at "
       b"665.4 px with and without a reading). Plan Section 140 (140.4 as built); interfaces.md Section 40.5\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`zoom_status/edit_zoom_status.py`" in text:
        return text
    return text.rstrip("\n") + "\n" + ROWS


raw = pathlib.Path(README).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
new_readme = with_rows(raw.replace("\r\n", "\n"))
pathlib.Path(README).write_bytes((new_readme.replace("\n", "\r\n") if crlf else new_readme).encode("utf-8"))

old = git("rev-parse", "HEAD")
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="zoom-status-"))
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
