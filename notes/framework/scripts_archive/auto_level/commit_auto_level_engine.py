"""Commits the automatic level's engine and gateway parts (framework_plan.md, Section 143.7) through a temporary index
(TEMP_INDEX): the engine's rule (auto_level.h), code 22, the stepped run one point at a time and the two rows of the
results layout 13; the gateway's settings for the FRA and Impedance starts (auto_level_msg.h), the kept forms, the
presets and the CSV columns; their checks. The Impedance check's reference data are rebuilt from HEAD's version by
reference_impedance_auto_level.py in a scratch copy; the archive index from HEAD's version with this change's rows
(also written into the working index). The code files are taken from the working tree, whose differences from HEAD
were read hunk by hunk to be this change alone (HEAD being this work's previous commit). Modes kept; the branch moves
only if it is still at HEAD. Run from the repository root with the repository's own identity set.

Usage: python commit_auto_level_engine.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "auto_level/"
README = A + "README.md"
CODE = ["engine/apps/engine_main.cpp", "engine/diagnostics/dsp_checks.cpp", "engine/src/command_ring.h",
        "engine/src/fra_run.cpp", "engine/src/fra_run.h", "engine/src/results_layout.h",
        "frontend/scm_client/layout.py", "gateway/checks/fra_check.cpp", "gateway/checks/impedance_check.cpp",
        "gateway/src/files.cpp", "gateway/src/fra.cpp", "gateway/src/impedance.cpp", "gateway/src/preset.cpp",
        "gateway/src/state_defaults.inc", "engine/src/auto_level.h", "gateway/src/auto_level_msg.h",
        D + "reference_impedance_auto_level.py", D + "commit_auto_level_engine.py"]
REF = "gateway/checks/data/impedance_service.json"
ANCHOR = ("| `auto_level/commit_auto_level_overflow_choice.py` | The commit: the plan rebuilt from HEAD's version by that "
          "script, these rows and the two scripts, through a temporary index. | Historical |\n")
ROWS = (
    "| `auto_level/reference_impedance_auto_level.py` | The Impedance check's reference data "
    "(`impedance_service.json`) with the page's `auto_level` settings at their defaults (off, the difference held): "
    "every state's and current set's cfg, the current set's text and the saved sets' files, in their own layout; the "
    "pages' messages left alone; a second run changes nothing. Argument: `gateway/checks/data`. | Reference data |\n"
    "| `auto_level/commit_auto_level_engine.py` | The commit of the engine's and the gateway's parts: the code from the "
    "working tree, read hunk by hunk, the reference data rebuilt from HEAD's by the script above, these rows, through "
    "a temporary index. | Historical |\n")
MSG = (b"Automatic level of the stepped sine, the engine and the gateway (plan Section 143.7, the user's choices): "
       b"auto_level.h holds the rule, HP's correction (Eq. 523) clamped at the drive's ceiling with the other input's "
       b"ceiling, accepted in the band, at the ceiling, at a turn of direction or at the count of tries, and the rule "
       b"of no overflow (a window with an input at full scale never accepted, the drive lowered in one step from the "
       b"share of samples at full scale, Eq. 525, a point still clipped at its last try left out and the run going "
       b"on). Code 22 sets the next stepped run's automatic level (target, band, ceilings, start, hold of the response, "
       b"the reference or their difference, tries), which the next start takes as code 89; the run then plays one "
       b"point at a time, each a pass of one step at its own drive, and carries the drive from point to point. The "
       b"results layout is 13: the stepped table has two rows more, the drive of each point (dBFS) and the automatic "
       b"level's mark (0 in the band, 1 at a ceiling, 2 at a turn, 3 at the tries, 4 left out; NaN without it). The "
       b"gateway parses the FRA start's and the Impedance page's auto_level, sends code 22 right before code 70 "
       b"(an engine without it refuses the start by name), keeps it in the FRA form, the Impedance settings and "
       b"sets and the presets, and writes the two rows into the FRA CSV. Checks: dsp_checks 1050, command_checks, "
       b"fra_check 223, impedance_check 2160 (its reference data with the new settings), preset_check 145, the "
       b"other gateway checks unchanged. The pages follow\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`auto_level/commit_auto_level_engine.py`" in text:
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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="auto-level-engine-"))
try:
    dst = scratch / REF
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(git("show", f"{old}:{REF}", text=False))
    r = subprocess.run([sys.executable, D + "reference_impedance_auto_level.py", str(dst.parent)], capture_output=True,
                       text=True)
    if r.returncode != 0:
        raise SystemExit(f"the reference script on HEAD's file failed: {r.stdout}{r.stderr}")
    data = dst.read_bytes().replace(b"\r\n", b"\n")
    work = pathlib.Path(REF).read_bytes().replace(b"\r\n", b"\n")
    print(("same as the working file: " if data == work else "DIFFERS from the working file: ") + REF)
    blobs[REF] = data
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
