"""Commits the automatic level's pages, the Sweeps runner's part and the notes as built (framework_plan.md, Section
143.8) through a temporary index (TEMP_INDEX): the shared files rebuilt from HEAD's versions in a scratch copy by this
folder's scripts (edit_auto_level_pages.py for the pages' markup and styles, edit_auto_level_scripts.py for the pages'
scripts and their checks, notes_auto_level_built.py for the plan, interfaces.md, preset_file_format.md and
calibration_file_format.md), the archive index from HEAD's version with this change's rows (also written into the
working index), so that what other sessions have changed in the same working files stays out; each rebuilt file is
compared with the working file. The sweeper's files and its check, whose differences from HEAD were read hunk by hunk
to be this change alone, the new page module, the render check and the scripts are taken from the working tree. Modes
kept; the branch moves only if it is still at HEAD. Run from the repository root with the repository's own identity
set.

Usage: python commit_auto_level_built.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "auto_level/"
README = A + "README.md"
EDITED = ["frontend/web/fra.html", "frontend/web/fra.css", "frontend/web/style.css", "frontend/web/impedance.html",
          "frontend/web/sweeps.html", "frontend/web/fra.js", "frontend/web/sweeps.js", "frontend/web/impedance.js",
          "frontend/checks/fra_page_check.js", "frontend/checks/impedance_page_check.js",
          "frontend/checks/sweeps_page_check.js", "notes/framework/framework_plan.md", "notes/framework/interfaces.md",
          "notes/framework/preset_file_format.md", "notes/framework/calibration_file_format.md"]
SCRIPTS = ["edit_auto_level_pages.py", "edit_auto_level_scripts.py", "notes_auto_level_built.py"]
CODE = ["gateway/src/sweeper.cpp", "gateway/src/sweep_calc.h", "gateway/src/sweep_calc.cpp",
        "gateway/checks/sweep_check.cpp", "frontend/web/auto_level_ui.js", "frontend/checks/auto_level_render_check.py"] + \
       [D + s for s in SCRIPTS + ["commit_auto_level_built.py"]]
ANCHOR = ("| `auto_level/commit_auto_level_engine.py` | The commit of the engine's and the gateway's parts: the code from the "
          "working tree, read hunk by hunk, the reference data rebuilt from HEAD's by the script above, these rows, "
          "through a temporary index. | Historical |\n")
ROWS = (
    "| `auto_level/edit_auto_level_pages.py` | The pages' markup and styles: each level field of the FRA, Impedance and "
    "Sweeps pages in a row with its gear (`auto_level_ui.js` loaded before the page's script), the FRA page's Drive "
    "level panel and its flex share, the Sweeps page's Drive level panel and its box in Plots, the row's layout in "
    "`style.css`. Argument: the repository root. | Historical |\n"
    "| `auto_level/edit_auto_level_scripts.py` | The pages' scripts: the gear's popup mounted on each page, the "
    "settings in the start message, the kept form and the Impedance page's settings; the FRA page's Drive level plot "
    "with its marks, cursor words, result bar and CSV columns; the Sweeps page's one level while on, the Automatic "
    "level curve name, the Drive level quantity with its rings, the mark column of its CSV; and the page checks' "
    "cases. Argument: the repository root. | Historical |\n"
    "| `auto_level/notes_auto_level_built.py` | Plan Section 143.8 (the automatic level as built) and the intro's last "
    "sentence; interfaces.md the layout's version 13, the `fra` slot's two rows, the sets' `cfg`, Section 13.11 and "
    "Section 26.3's paragraph; `preset_file_format.md` Sections 7.7 to 7.9; `calibration_file_format.md` Table 3 and "
    "its example. Runs after `notes_auto_level_overflow_choice.py`. Argument: the repository root. | Historical |\n"
    "| `auto_level/commit_auto_level_built.py` | The commit: the shared files rebuilt from HEAD's versions by the three "
    "scripts above, the sweeper's files from the working tree, read hunk by hunk, these rows, the page module, the "
    "render check and the scripts, through a temporary index. | Historical |\n")
MSG = (b"Automatic level on the pages and in the Sweeps runner, as built (plan Section 143.8). A gear beside the level "
       b"field of the FRA, Impedance and Sweeps pages opens a popup, not modal (auto_level_ui.js): the tick box On, the "
       b"input held (Response or Reference; on the Impedance page the current U1 - U2 by default, U2 or U1), the "
       b"target, band, drive ceiling, other input's ceiling, start level and measurements of a point, each with its "
       b"information icon, the dBFS fields turning a positive entry negative; while on, the level field shows Auto, "
       b"greyed, in its place, its value kept, and the popup opens with the focus on its tick box. The FRA page sends "
       b"auto_level with a stepped start and in its kept form, draws each point's drive in a Drive level panel with "
       b"the points kept outside the band ringed and those left out marked, names the mark at the cursor, gives the "
       b"drives' range in the result bar and writes drive_dbfs and auto_level_mark into its CSV. The Impedance page "
       b"sends the setting with its settings; it draws no drive yet. The Sweeps runner, with auto_level on, sweeps the "
       b"frequencies at one level, the start, measuring each point until the rule ends it, the overflow rule in place "
       b"of the stop at clipping, a point left out kept with no values and clipped, each point carrying "
       b"auto_level_mark, the readings naming no level, the output limits judged at the ceiling; the Sweeps page shows "
       b"Auto in both level fields, greys the step, names the curve Automatic level, draws the quantity Drive level "
       b"for such a sweep and writes the mark into its CSV. Notes: plan 143.8, interfaces.md Sections 10, 13, 13.1, "
       b"13.11 and 26.3, preset_file_format.md 7.7 to 7.9, calibration_file_format.md Table 3. Checks: sweep_check "
       b"269, every gateway check program, every page check, auto_level_render_check in a headless Edge, the render "
       b"checks of the pages changed\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`auto_level/commit_auto_level_built.py`" in text:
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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="auto-level-built-"))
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
