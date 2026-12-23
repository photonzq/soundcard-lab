"""Commits the correlation page's gateway part (framework_plan.md, Section 145; interfaces.md, Section 41) through a
temporary index (TEMP_INDEX): the gateway's existing files and checks rebuilt from HEAD's versions by
edit_corr_gateway.py and the notes by notes_correlation_interfaces.py, both in a scratch copy, so that what other
sessions have changed in the same working files stays out; the new files (gateway/src/correlation.cpp,
gateway/checks/correlation_check.cpp) as they stand; the archive index from HEAD's version with this change's rows (also
written into the working file); and the scripts. Each rebuilt file is compared with the working file, and a difference
named (another session's edits). Modes kept; the branch moves only if it is still at HEAD. Run from the repository root
with the repository's own identity set.

Usage: python commit_correlation_gateway.py [--dry-run]"""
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
NEW_CODE = ["gateway/src/correlation.cpp", "gateway/checks/correlation_check.cpp"]
SCRIPTS = [D + "edit_corr_gateway.py", D + "notes_correlation_interfaces.py", D + "commit_correlation_gateway.py"]
ANCHOR = ("| `correlation_page/commit_correlation_engine.py` | The commit of the correlation page's engine part: "
          "the code files from the working tree after review, these rows and the two scripts, through a temporary "
          "index. "
          "| Historical |\n")
ROWS = (
    "| `correlation_page/edit_corr_gateway.py` | The correlation page's edits to the gateway's existing files and "
    "checks, as anchored replacements that apply to HEAD's version of a file other sessions also edit: the main page's "
    "correlation gone, the peak rule over a range of lags, the trace `correlation`, the view and kind, the part's "
    "hooks and route, the store's defaults, the preset section and active lists, and the checks. Idempotent. "
    "Argument: the repository root. | Historical |\n"
    "| `correlation_page/notes_correlation_interfaces.py` | interfaces.md Section 41 (engine and gateway), Section "
    "5's rows, code 37's row, Section 30.1; preset_file_format.md's `active` lists and section `correlation`. "
    "Idempotent. Argument: the repository root. | Historical |\n"
    "| `correlation_page/commit_correlation_gateway.py` | The commit of the correlation page's gateway part: the "
    "shared "
    "files rebuilt from HEAD by the two scripts, the new files, these rows and the scripts, through a temporary index. "
    "| Historical |\n")
MSG = (b"Correlation page, gateway: a part of its own (correlation.cpp; plan Section 145, interfaces.md Section 41): "
       b"the active channels as a table held for every page (store active_channels, null until a page sends its "
       b"browser's table; one list per device by its preset name, the USB instance number ignored; state "
       b"active_channels and active), the page's settings (store correlation_settings, merged over the defaults, "
       b"values refused named), the entries whose channels are active staged by code 24 and set by code 23, code 25 "
       b"when none can run, code 26 for clear/stop/continue, sent again on a change of the settings, the table, the "
       b"streams or the engine; the slot 'correlation' read each pass and sent as binary kind 12 (view "
       b"'correlation') with each row's automatic peak (meas_correlation_peak_range: a pair's of largest magnitude "
       b"within 0.7 of its lags, an autocorrelation's largest value past its first zero crossing); the trace "
       b"'correlation' from it; presets: audio_interface's active lists and a section 'correlation'; the main "
       b"page's correlation readout and the spectrum's correlation names gone; route /correlation; checks: "
       b"correlation_check (98), main_check, files_check, preset_check; interfaces.md Section 41, Sections 5 and "
       b"30.1, preset_file_format.md 6.1, 7.10 and Table 2\n")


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
    if "`correlation_page/commit_correlation_gateway.py`" in text:
        return text
    if text.count(ANCHOR) != 1:
        raise SystemExit("the archive index's anchor is not there once")
    return text.replace(ANCHOR, ANCHOR + ROWS)


raw = pathlib.Path(README).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
new_readme = with_rows(raw.replace("\r\n", "\n"))
pathlib.Path(README).write_bytes((new_readme.replace("\n", "\r\n") if crlf else new_readme).encode("utf-8"))

old = git("rev-parse", "HEAD")
edits = load(D + "edit_corr_gateway.py")
notes = load(D + "notes_correlation_interfaces.py")
shared = sorted({p for p, _, _ in edits.E} | {p for p, _, _ in notes.E})
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="corr-gw-"))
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
