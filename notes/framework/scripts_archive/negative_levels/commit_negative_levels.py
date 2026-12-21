"""Commits plan Section 124 (a positive entry in a level field that takes only values at or under 0 dBFS is taken as
its negative) through a temporary index (TEMP_INDEX): units.js, the six pages' HTML, calibration.js, the plan and
interfaces.md rebuilt from HEAD's versions in a scratch copy by edit_negative_levels.py and notes_negative_levels.py,
the archive index from HEAD's version with this change's rows at its end (also written into the working index), so
that what other sessions have changed in the same working files stays out; each rebuilt file is compared with the
working file. The render check and the scripts are taken from the working tree. The branch moves only if it is still at
HEAD. Run from the repository root with the repository's own identity set.

Usage: python commit_negative_levels.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "negative_levels/"
README = A + "README.md"
EDITED = ["frontend/web/units.js", "frontend/web/index.html", "frontend/web/generator.html", "frontend/web/fra.html",
          "frontend/web/impedance.html", "frontend/web/sweeps.html", "frontend/web/lockin.html",
          "frontend/web/calibration.js", "notes/framework/framework_plan.md", "notes/framework/interfaces.md"]
SCRIPTS = ["edit_negative_levels.py", "notes_negative_levels.py"]
NEW = ["frontend/checks/negative_levels_render_check.py"] + [D + s for s in SCRIPTS + ["commit_negative_levels.py"]]
ROWS = (
    "\n## Level fields that take a positive entry as its negative (`negative_levels/`, plan Section 124)\n\n"
    "| Script | Purpose | Output |\n|---|---|---|\n"
    "| `negative_levels/edit_negative_levels.py` | The shared listener at the end of units.js (change and Enter, at the "
    "document in the capture phase) and the attribute data-negative-level on the ten fields of Table 310 (index.html, "
    "generator.html, fra.html, impedance.html, sweeps.html, lockin.html, calibration.js). Argument: the repository "
    "root. | Historical |\n"
    "| `negative_levels/notes_negative_levels.py` | Plan Section 124 (the request, Table 310 and the fields left out, "
    "how, the checks) and interfaces.md Section 9.11. Argument: the repository root. | Historical |\n"
    "| `negative_levels/commit_negative_levels.py` | The commit: the shared files rebuilt from HEAD's versions by the two "
    "scripts above, these rows, the render check and the scripts, through a temporary index. | Historical |\n")
MSG = (b"Level fields in dBFS that take only values at or under 0 take a positive entry as its negative, as the user "
       b"asked: typing 20 sets -20 dBFS, and the field shows -20. units.js listens at the document in the capture phase "
       b"for change and for Enter (which some panels take as their Set before change), puts a minus sign before the "
       b"text of a field marked data-negative-level while its max is 0 or less, and sends an input event; 0, negative "
       b"values and fields whose top lies above 0 (levels in dBV or dBu) stay as typed. Marked: the main page's tone "
       b"and source levels, the Generator's tone and source dialogs, the FRA's and the Impedance page's stimulus peak, "
       b"the Sweeps start and stop levels, the lock-in burst level, the Calibration output tone levels. Check: "
       b"negative_levels_render_check (43, headless Edge, stand-in gateway). Plan Section 124 (Table 310); "
       b"interfaces.md Section 9.11\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`negative_levels/edit_negative_levels.py`" in text:
        return text
    return text.rstrip("\n") + "\n" + ROWS


raw = pathlib.Path(README).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
new_readme = with_rows(raw.replace("\r\n", "\n"))
pathlib.Path(README).write_bytes((new_readme.replace("\n", "\r\n") if crlf else new_readme).encode("utf-8"))

old = git("rev-parse", "HEAD")
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="negative-levels-"))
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
