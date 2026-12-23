"""Commits the correlation page's pages part (framework_plan.md, Section 145; interfaces.md, Section 41.9) through a
temporary index (TEMP_INDEX): the pages' existing files and checks rebuilt from HEAD's versions by edit_corr_pages.py
and the notes by notes_correlation_page_section.py, both in a scratch copy, so that what other sessions have changed in
the same working files stays out; the new files (correlation.html, correlation.js, correlation_page_check.js,
correlation_render_check.py) as they stand; edit_corr_gateway.py's corrected test of an edit made; the archive index
from HEAD's version with this change's rows (also written into the working file); and the scripts. Each rebuilt file
is compared with the working file, and a difference named (another session's edits). Modes kept; the branch moves only
if it is still at HEAD. Run from the repository root with the repository's own identity set.

Usage: python commit_correlation_pages.py [--dry-run]"""
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "correlation_page/"
README = A + "README.md"
NEW_CODE = ["frontend/web/correlation.html", "frontend/web/correlation.js", "frontend/checks/correlation_page_check.js",
            "frontend/checks/correlation_render_check.py"]
SCRIPTS = [D + "edit_corr_pages.py", D + "notes_correlation_page_section.py", D + "commit_correlation_pages.py",
           D + "edit_corr_gateway.py"]
ANCHOR = ("| `correlation_page/commit_correlation_gateway.py` | The commit of the correlation page's gateway part: the "
          "shared files rebuilt from HEAD by the two scripts, the new files, these rows and the scripts, through a "
          "temporary index. | Historical |\n")
ROWS = (
    "| `correlation_page/edit_corr_pages.py` | The correlation page's edits to the pages' existing files and checks, "
    "as anchored replacements and cuts that apply to HEAD's version of a file other sessions also edit: the "
    "main "
    "page's correlation gone, the Settings dialog's active channels and the browser's copy of the table, the ticks "
    "among the active channels, the eleventh link on every page, and the checks. Idempotent. Argument: the "
    "repository root. | Historical |\n"
    "| `correlation_page/notes_correlation_page_section.py` | interfaces.md Section 41.9 (the page) and 41.8's checks; "
    "frontend/README.md's zoom check. Idempotent. Argument: the repository root. | Historical |\n"
    "| `correlation_page/commit_correlation_pages.py` | The commit of the correlation page's pages part: the shared "
    "files rebuilt from HEAD by the two scripts, the new files, these rows and the scripts, through a temporary "
    "index. | Historical |\n")
MSG = (b"Correlation page, pages: correlation.html and correlation.js at /correlation, the eleventh link on every page: "
       b"a curve per entry against lag with its automatic peak, the lags beyond the search limit shaded, a region "
       b"dragged (Peak in region, armed as Zoom) or typed whose peaks the page finds by the gateway's rule, a table "
       b"of the peaks, the entries offered by the active channels (autocorrelations, pairs, output pairs; Inv. and "
       b"PHAT), the record, estimator, overlap, offset and the spectrum's averaging box, the settings kept by the "
       b"rule of the kept forms (browser copy written back while the gateway holds none); the Settings dialog's "
       b"active channels per device and every page keeping the table; the main page's ticks among the active inputs "
       b"(channelTicks build(n, active)) and its Cross-spectrum box without the correlation; checks: "
       b"correlation_page_check.js, correlation_render_check.py, and the main page's, the header's and the replies' "
       b"checks updated; interfaces.md Section 41.9\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def load(path):
    spec = importlib.util.spec_from_file_location(pathlib.Path(path).stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def with_rows(text):
    if "`correlation_page/commit_correlation_pages.py`" in text:
        return text
    if text.count(ANCHOR) != 1:
        raise SystemExit("the archive index's anchor is not there once")
    return text.replace(ANCHOR, ANCHOR + ROWS)


raw = pathlib.Path(README).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
new_readme = with_rows(raw.replace("\r\n", "\n"))
pathlib.Path(README).write_bytes((new_readme.replace("\n", "\r\n") if crlf else new_readme).encode("utf-8"))

old = git("rev-parse", "HEAD")
edits = load(D + "edit_corr_pages.py")
notes = load(D + "notes_correlation_page_section.py")
shared = sorted({e[1] for e in edits.E} | {p for p, _, _ in notes.E} | {p for p, _, _ in notes.P})
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="corr-pages-"))
try:
    for path in shared:
        dst = scratch / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(git("show", f"{old}:{path}", text=False))
    edits.apply(str(scratch))
    notes.apply(str(scratch))
    for path in shared:
        data = (scratch / path).read_bytes().replace(b"\r\n", b"\n")
        work = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
        print(("same as the working file: " if data == work else "differs from the working file (another "
               "session's edits there): ") + path)
        blobs[path] = data
finally:
    shutil.rmtree(scratch, ignore_errors=True)
blobs[README] = with_rows(git("show", f"{old}:{README}", text=False).decode("utf-8")).encode("utf-8")
work = pathlib.Path(README).read_bytes().replace(b"\r\n", b"\n")
print(("same as the working file: " if blobs[README] == work else "DIFFERS from the working file: ") + README)
for path in NEW_CODE + SCRIPTS:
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
