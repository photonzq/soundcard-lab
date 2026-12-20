"""Commits the floating dialogs' title bar (header.js, style.css), interfaces.md Section 9.10 and these scripts through a
temporary index (TEMP_INDEX) built from HEAD: blobs from an ordinary read with LF line ends, modes kept, the branch moved
only if it is still at HEAD. Run from the repository root with the repository's own identity set."""
import os
import pathlib
import subprocess

A = "notes/framework/scripts_archive/"
D = A + "dialog_bar/"
FILES = ["frontend/web/header.js", "frontend/web/style.css", "notes/framework/interfaces.md", A + "README.md",
         D + "dialog_bar_shots.py", D + "notes_dialog_bar.py", D + "commit_dialog_bar.py"]
MSG = (b"Pages: the floating dialogs get a title bar to drag them by (header.js, style.css), the dialog's own Close "
       b"moved into it as the close glyph, red under the pointer, its id and listeners kept, and a button row left "
       b"empty removed; a dragged dialog stays 8 px inside the window, as one does when the window narrows; Close is "
       b"disabled while show() runs, so the first focus stays where it was; interfaces.md Section 9.10, Sections 8.3 "
       b"and 25.5 brought up to date; dialog_bar_shots.py checks all floating dialogs in a headless Edge (128 checks)\n")


def git(*args, input=None, env=None):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip()


old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in FILES:
    data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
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
