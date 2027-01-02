"""Commits the Generator page's volume line and the removal of its folded Output line (plan Section 105.1) through a
temporary index (TEMP_INDEX): the page, its two checks and interfaces.md rebuilt from HEAD's versions by
edit_gen_volume.py, and the plan by notes_section105_1.py, in a scratch copy and compared with the working files; the
archive index from HEAD's version with this change's rows at its end (also written into the working file); and the new
files as they are. What other sessions have changed in the same working files stays out. The branch moves only if it
is still at HEAD. Run from the repository root with the repository's own identity set.

Usage: python commit_gen_volume.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "gen_output_volume/"
README = A + "README.md"
PLAN = "notes/framework/framework_plan.md"
SHARED = {p: "edit_gen_volume.py" for p in (
    "frontend/web/generator.html", "frontend/web/generator.js", "frontend/checks/generator_page_check.js",
    "frontend/checks/generator_render_check.py", "notes/framework/interfaces.md")}
SHARED[PLAN] = "notes_section105_1.py"
NEW = [D + "edit_gen_volume.py", D + "section105_1.md", D + "notes_section105_1.py", D + "commit_gen_volume.py"]
ROWS = (
    "\n## The Generator page's output volume line (`gen_output_volume/`; plan Section 105.1)\n\n"
    "| Script | Purpose | Output |\n"
    "|---|---|---|\n"
    "| `gen_output_volume/edit_gen_volume.py` | The output's volume and mute as a third line at the Generator "
    "diagram's top left, in the main page's words (\"Volume: -12.50 dB, slider at 45 %, muted\"), empty where the "
    "system gives none; the folded Output line and its code removed; generator_page_check, the render check's "
    "stand-in volume, interfaces.md 8.1. Idempotent. Argument: the repository root. | Historical |\n"
    "| `gen_output_volume/section105_1.md` | The text of plan Section 105.1, as built and checked. | Historical |\n"
    "| `gen_output_volume/notes_section105_1.py` | Inserts `section105_1.md` at the end of plan Section 105. "
    "Idempotent. Argument: the repository root. | Historical |\n"
    "| `gen_output_volume/commit_gen_volume.py` | The commit: the five shared files and the plan rebuilt from HEAD by "
    "the two scripts, these rows and the scripts, through a temporary index. | Historical |\n")
MSG = (b"Generator page: show the output volume and mute; remove the folded Output line\n\n"
       b"The output device's lines at the top left of the block diagram gain a third line with the system's volume\n"
       b"and mute, worded as on the main page's Output panel, e.g. \"Volume: -12.50 dB, slider at 45 %, muted\".\n"
       b"It stays empty where the system gives no volume, and keeps its height so nothing moves.\n"
       b"The folded \"Output: ...\" line under the diagram, which repeated the device, format and mode, is removed.\n\n"
       b"Checked: generator page check (10 new checks), all 36 page checks, the generator render in headless Edge.\n"
       b"Notes: plan Section 105.1, interfaces.md Section 8.1.\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`gen_output_volume/commit_gen_volume.py`" in text:
        return text
    if not text.endswith("\n"):
        raise SystemExit("the archive index does not end with a line end")
    return text + ROWS


raw = pathlib.Path(README).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
new_readme = with_rows(raw.replace("\r\n", "\n"))
pathlib.Path(README).write_bytes((new_readme.replace("\n", "\r\n") if crlf else new_readme).encode("utf-8"))

old = git("rev-parse", "HEAD")
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="genvol-"))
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
