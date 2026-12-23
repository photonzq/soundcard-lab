"""Commits the correlation page's engine part (framework_plan.md, Section 145): the averager (engine/src/correlation.h,
correlation.cpp), slot 13 and layout version 14, commands 23 to 26, the live processor's calls, the spectrum's
correlation forms taken out, the checks (correlation_checks.cpp, spectrum_extras_checks.cpp, command_checks.cpp,
layout_dump.cpp) and the Python client's layout, through a temporary index (TEMP_INDEX): the code files as they stand
in the working tree (their hunks reviewed: other sessions' uncommitted files, in the gateway, stay out), the archive
index from HEAD's version with this change's rows (also written into the working file), and the two scripts. Modes
kept; the branch moves only if it is still at HEAD. Run from the repository root with the repository's own identity
set.

Usage: python commit_correlation_engine.py [--dry-run]"""
import os
import pathlib
import subprocess
import sys

A = "notes/framework/scripts_archive/"
D = A + "correlation_page/"
README = A + "README.md"
CODE = [
    "engine/CMakeLists.txt", "engine/apps/engine_main.cpp", "engine/diagnostics/CMakeLists.txt",
    "engine/diagnostics/command_checks.cpp", "engine/diagnostics/correlation_checks.cpp",
    "engine/diagnostics/layout_dump.cpp", "engine/diagnostics/spectrum_extras_checks.cpp",
    "engine/src/command_ring.h", "engine/src/correlation.cpp", "engine/src/correlation.h", "engine/src/live.cpp",
    "engine/src/live.h", "engine/src/results_layout.h", "engine/src/spectrum.cpp", "engine/src/spectrum.h",
    "frontend/scm_client/layout.py",
]
NEW = [D + "reflow_comments.py", D + "commit_correlation_engine.py"]
ANCHOR = ("| `correlation_page/commit_correlation_page_code.py` | The commit: the plan rebuilt from HEAD's version by "
          "the two scripts, these rows and the three scripts, through a temporary index. | Historical |\n")
ROWS = (
    "| `correlation_page/reflow_comments.py` | Wraps again, to at most 120 characters, every `//` comment paragraph "
    "of a C++ or JavaScript file that holds a longer line (a paragraph ends at an empty comment line, a code line or "
    "a list item); other paragraphs and the line endings stay. Arguments: the files. | Current |\n"
    "| `correlation_page/commit_correlation_engine.py` | The commit of the correlation page's engine part: the code "
    "files from the working tree after review, these rows and the two scripts, through a temporary index. "
    "| Historical |\n")
MSG = (b"Correlation page, engine: an averager of its own (correlation.h, correlation.cpp; plan Section 145) for the "
       b"autocorrelations of single signals and the cross-correlations of pairs, inputs or output-ring channels "
       b"paired by an offset (none, command 35's Delta, or the FRA's delay kept; the fraction as a phase ramp), the "
       b"circular Hann estimator (lags -N/4..N/4) or the linear zero-padded one (Eq. 527, lags -(N-1)..N-1), the "
       b"spectrum's record lengths and overlaps, linear, exponential or latest-record averages, clipped records left "
       b"out; results slot 13 'correlation' (kind 14, 2^22 values, layout version 14, CorrResultInfo); commands 23 "
       b"set, 24 stage entries, 25 off, 26 average; the live processor feeds it the spectrum's pieces and the main "
       b"loop hands it the output stream and the offset; the spectrum's cross forms 3 and 4 refused as out of range "
       b"and their code gone; correlation_checks (110 checks), spectrum_extras_checks trimmed (30), command_checks "
       b"and layout_dump for slot 13, the Python client's layout\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`correlation_page/commit_correlation_engine.py`" in text:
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
blobs[README] = with_rows(git("show", f"{old}:{README}", text=False).decode("utf-8")).encode("utf-8")
work = pathlib.Path(README).read_bytes().replace(b"\r\n", b"\n")
print(("same as the working file: " if blobs[README] == work else "DIFFERS from the working file: ") + README)
for path in CODE + NEW:
    blobs[path] = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
for path in CODE:
    print(f"{path}: {len(blobs[path])} bytes")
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
