"""Commits every page's channel lists honouring the active list (framework_plan.md, Sections 145.12, 145.13 and 145.17)
through a temporary index (TEMP_INDEX): the pages' and the gateway's files rebuilt from HEAD's versions by
edit_corr_active_lists.py and the notes by notes_correlation_active_lists.py, both in a scratch copy, so that what other
sessions have changed in the same working files stays out; the archive index from HEAD's version with this change's
rows (also written into the working file); and the scripts. Each rebuilt file is compared with the working file, and
a difference named. Modes kept; the branch moves only if it is still at HEAD. Run from the repository root with the
repository's own identity set.

Usage: python commit_correlation_active_lists.py [--dry-run]"""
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
NEW_CODE = []
SCRIPTS = [D + "edit_corr_active_lists.py", D + "notes_correlation_active_lists.py", D + "commit_correlation_active_lists.py"]
ANCHOR = ("| `correlation_page/commit_correlation_pages.py` | The commit of the correlation page's pages part: the "
          "shared files rebuilt from HEAD by the two scripts, the new files, these rows and the scripts, through a "
          "temporary index. | Historical |\n")
ROWS = (
    "| `correlation_page/edit_corr_active_lists.py` | Every page's lists of an input among the active inputs, an input "
    "in use kept and marked (not active): settings.js's `activeInputs`, the main page's lists, the lock-in's fields "
    "as lists, FRA, Sweeps, Impedance, meters and histogram, X-Y, Filters, calibration, the generator's pass-through "
    "and modulation inputs; a preset's items naming an inactive input named in the report; page_logic_check's "
    "check. Idempotent. Argument: the repository root. | Historical |\n"
    "| `correlation_page/notes_correlation_active_lists.py` | interfaces.md 41.9's paragraph on the lists and "
    "preset_file_format.md 6.1's report line. Idempotent. Argument: the repository root. | Historical |\n"
    "| `correlation_page/commit_correlation_active_lists.py` | The commit: the shared files rebuilt from HEAD by the two "
    "scripts, these rows and the scripts, through a temporary index. | Historical |\n")
MSG = (b"Active channels on every page: each list of an input offers the active inputs alone, an input in use that "
       b"the list leaves out kept and marked (not active), built again when what it offers changes (plan Sections "
       b"145.12, 145.13): the main page's trigger, spectrogram and cross pair (its Ch button stepping through them); "
       b"the lock-in's channels A and B, PLL, fast demodulator and offset probe as lists in place of number fields "
       b"up to 32 (145.17); FRA and Sweeps response and reference; Impedance U1 and U2; the meters' new meter and "
       b"trace, each panel's channel and the histogram's; X-Y; Filters; the calibration's reference; the "
       b"generator's pass-through and modulation inputs (ScmSettings.activeInputs); a preset's items naming an "
       b"inactive input named in its report; page_logic_check's check; interfaces.md 41.9, preset_file_format.md "
       b"6.1\n")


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
    if "`correlation_page/commit_correlation_active_lists.py`" in text:
        return text
    if text.count(ANCHOR) != 1:
        raise SystemExit("the archive index's anchor is not there once")
    return text.replace(ANCHOR, ANCHOR + ROWS)


raw = pathlib.Path(README).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
new_readme = with_rows(raw.replace("\r\n", "\n"))
pathlib.Path(README).write_bytes((new_readme.replace("\n", "\r\n") if crlf else new_readme).encode("utf-8"))

old = git("rev-parse", "HEAD")
edits = load(D + "edit_corr_active_lists.py")
notes = load(D + "notes_correlation_active_lists.py")
shared = sorted({e[1] for e in edits.E} | {p for p, _, _ in notes.P})
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="corr-lists-"))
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
