"""Commits the Calibration page's No calibration (case B of plan Section 29.9, as the user chose it; 29.10 as built)
through a temporary index (TEMP_INDEX): the ten shared code and check files and the four notes rebuilt from HEAD's
versions by edit_clear_button.py and notes_clear_button.py in a scratch copy and compared with the working files, the
archive index from HEAD's version with this change's rows after the Section 29.9 rows (also written into the working
file), and the new files as they are. What other sessions have changed in the same working files stays out. The branch
moves only if it is still at HEAD. Run from the repository root with the repository's own identity set.

Usage: python commit_clear_button.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "calibration_clear/"
README = A + "README.md"
PLAN = "notes/framework/framework_plan.md"
SHARED = {p: "edit_clear_button.py" for p in (
    "gateway/src/calibration.cpp", "gateway/src/preset.cpp", "frontend/web/calibration.html",
    "frontend/web/calibration.js", "frontend/web/files.js", "frontend/web/files.html",
    "gateway/checks/calibration_check.cpp", "gateway/checks/preset_check.cpp",
    "frontend/checks/calibration_page_check.js", "frontend/checks/files_page_check.js")}
SHARED.update({p: "notes_clear_button.py" for p in (
    PLAN, "notes/framework/interfaces.md", "notes/framework/calibration_file_format.md",
    "notes/framework/preset_file_format.md")})
NEW = [D + "edit_clear_button.py", D + "notes_clear_button.py", D + "section29_10.md", D + "cal_file_panel_shots.py",
       D + "commit_clear_button.py"]
ANCHOR = ("| `calibration_clear/commit_section29_9.py` | The commit: the plan rebuilt from HEAD by that script, these rows "
          "and the scripts, through a temporary index. | Historical |\n")
ROWS = (
    "| `calibration_clear/edit_clear_button.py` | Case B of plan Section 29.9: the file operation `clear` (current.txt "
    "removed first, then New's empty calibration, the calibration frequency kept), the Calibration page's No "
    "calibration button asking only while work no file holds would be lost, the file panel's and the Files page's "
    "words, a preset's empty `calibration`; calibration_check, preset_check, calibration_page_check and "
    "files_page_check. Idempotent. Argument: the repository root. | Historical |\n"
    "| `calibration_clear/section29_10.md` | The text of plan Section 29.10, as built and checked. | Historical |\n"
    "| `calibration_clear/notes_clear_button.py` | Inserts `section29_10.md` after plan 29.9 and updates interfaces.md "
    "(22.4, 22.5), calibration_file_format.md (4.1) and preset_file_format.md (Table 3, 5.3). Idempotent. Argument: "
    "the repository root. | Historical |\n"
    "| `calibration_clear/cal_file_panel_shots.py` | The Calibration page's file panel with No calibration in a headless "
    "Edge (knob_shots' server and browser on random ports, a stand-in state, no gateway): each button's box at windows "
    "of 1600 and 1100 px, whether the row wraps, a screenshot of the panel. Arguments: the repository root, the output "
    "folder. | Reusable |\n"
    "| `calibration_clear/commit_clear_button.py` | The commit: the fourteen shared files rebuilt from HEAD by the two "
    "scripts, these rows and the scripts, through a temporary index. | Historical |\n")
MSG = (b"No calibration on the Calibration page, as the user chose (case B of plan Section 29.9; 29.10 as built): a "
       b"button after Delete sends the new file operation clear, which removes calibration/current.txt first (refused, "
       b"changing nothing, when it cannot) and then puts New's empty calibration in force, the calibration frequency "
       b"kept, so that the next start begins with none too; the files stay. It asks only while work no file holds "
       b"would be lost, as New does. New stays as it was; the file panel's information and the Files page's question "
       b"say what each leaves for the next start. A preset's empty calibration now means no calibration. "
       b"calibration_check (631), preset_check (186), main_check (1077) and the 36 page checks pass, MSVC without a "
       b"warning; not tried with a restart of the real gateway\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`calibration_clear/commit_clear_button.py`" in text:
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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="calclear-"))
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
