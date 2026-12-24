"""Commits the manual's outline (notes/manual/manual_outline.md) and the survey script behind it through a temporary
index (TEMP_INDEX): the two new files and this commit script as they are, and the archive index from HEAD's version
with this change's rows appended (also written into the working file), so that what other sessions have changed in
the same working files stays out. The branch moves only if it is still at HEAD. Run from the repository root with the
repository's own identity set.

Usage: python commit_manual_outline.py [--dry-run]"""
import os
import pathlib
import subprocess
import sys

A = "notes/framework/scripts_archive/"
D = A + "manual_outline/"
README = A + "README.md"
NEW = ["notes/manual/manual_outline.md", D + "notes_survey.py", D + "commit_manual_outline.py"]
ROWS = (
    "| `manual_outline/notes_survey.py` | The survey behind `notes/manual/manual_outline.md`: every note's lines, "
    "words, numbered equations, display and inline formulas and images; the design log's sections with their "
    "equations, "
    "tables and figures, and with `--subsections` the equations of each subsection; the pages' information bubbles and "
    "MathML formulas. Arguments: the repository root, optionally `--subsections N,M,...`. "
    "| Reusable |\n"
    "| `manual_outline/commit_manual_outline.py` | The commit: the outline, the survey script and these rows, "
    "through a "
    "temporary index. | Historical |\n")
MSG = (b"A manual's outline and table of contents (draft, nothing written yet): notes/manual/manual_outline.md, as the "
       b"user asked. Four parts: getting started, a chapter for each page, the theory of the measurements with the "
       b"design log's sections and equation numbers each chapter is to be compiled from, and the reference (files, "
       b"remote control, limits, options, troubleshooting), with appendices for procedures, notation, bibliography and "
       b"a source map. Thin sources named (Thiele-Small math only in the code; the one-input stepped sine without "
       b"equations); the choices of form, numbering, bubbles, publication and order of writing left to the user\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`manual_outline/commit_manual_outline.py`" in text:
        return text
    if not text.endswith("\n"):
        raise SystemExit("the archive index does not end with a line end")
    return text + ROWS


raw = pathlib.Path(README).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
new_readme = with_rows(raw.replace("\r\n", "\n"))
pathlib.Path(README).write_bytes((new_readme.replace("\n", "\r\n") if crlf else new_readme).encode("utf-8"))

old = git("rev-parse", "HEAD")
blobs = {README: with_rows(git("show", f"{old}:{README}", text=False).decode("utf-8")).encode("utf-8")}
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
