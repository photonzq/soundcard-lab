"""Commits plan Section 143 (the automatic source level of HP's analysers and the SR785, and its adoption for the FRA,
Impedance and Sweeps pages: the design and its questions, nothing built) through a temporary index (TEMP_INDEX): the
plan rebuilt from HEAD's version by notes_auto_level_design.py in a scratch copy, the archive index and .gitignore from
HEAD's versions with their lines added (both also written into the working files), Figures 418 to 421 (PNG only; the
PDFs stay in the ignored local folder), the three research records and the scripts; each rebuilt file is compared with
the working file. The branch moves only if it is still at HEAD. Run from the repository root with the repository's own
identity set.

Usage: python commit_auto_level_design.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "auto_level/"
R = "notes/framework/research_records/hp_autolevel/"
PLAN = "notes/framework/framework_plan.md"
README = A + "README.md"
IGNORE = ".gitignore"
NEW = [D + "fig_auto_level_example.py", D + "fig_auto_level_designs.py", D + "notes_auto_level_design.py",
       D + "commit_auto_level_design.py", R + "hp3562_3563_findings.md", R + "hp35670_findings.md",
       R + "sr785_findings.md", "notes/framework/figures/framework_auto_level_example.png",
       "notes/framework/figures/framework_auto_level_point.png", "notes/framework/figures/framework_auto_level_passes.png",
       "notes/framework/figures/framework_auto_level_ahead.png"]
ROWS = """
## Automatic source level in the stepped sine (`auto_level/`, plan Section 143)

| Script | Purpose | Output |
|---|---|---|
| `auto_level/fig_auto_level_example.py` | Figure 418: a made-up device with a peak of +20 dB and a dip of -40 dB (Eq. 524), at a constant drive and with the level held at the response input (Eq. 523); prints the levels the text quotes. | Figure 418, `framework_auto_level_example`; printed |
| `auto_level/fig_auto_level_designs.py` | Figures 419 to 421: the loop of the engine's stepped sine one step at a time (suggested), in passes, or back to back with an older prediction (both limited), as flow diagrams with the layout check. | Figures 419 to 421 |
| `auto_level/notes_auto_level_design.py` | Plan Section 143: the analysers' automatic level (Table 342), Eqs. 523 and 524, what the three pages have, the three designs, the settings as cases (Table 343), the questions; the references H19 to H22. Argument: the repository root. | Historical |
| `auto_level/commit_auto_level_design.py` | The commit: the plan rebuilt from HEAD's version by that script, these rows, the ignore line, the figures, the research records and the scripts, through a temporary index. | Historical |
"""
IGNORE_AFTER = "notes/framework/research_records/decay_views/local/\n"
IGNORE_LINE = "notes/framework/research_records/hp_autolevel/local/\n"
MSG = (b"Plan Section 143 (design, nothing built): the automatic source level of HP's dynamic signal analysers (3562A "
       b"and 3563A auto gain, 35665A and 35670A autolevel) and the SR785 in swept sine, from their manuals (Table 342; "
       b"research records in research_records/hp_autolevel), the correction of Eq. 523, an example on a made-up device "
       b"(Figure 418, Eq. 524), what the FRA, Impedance and Sweeps pages have, three ways to run the loop in the "
       b"engine's stepped sine (one step at a time, suggested; passes; back to back; Figures 419 to 421), the settings "
       b"with the analysers' values as cases (Table 343), and the questions for the user\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    return text if "`auto_level/fig_auto_level_example.py`" in text else text.rstrip("\n") + "\n" + ROWS


def with_ignore(text):
    if IGNORE_LINE in text:
        return text
    if text.count(IGNORE_AFTER) != 1:
        raise SystemExit("the ignore anchor is not there once")
    return text.replace(IGNORE_AFTER, IGNORE_AFTER + IGNORE_LINE)


def write_working(path, fn):
    raw = pathlib.Path(path).read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    new = fn(raw.replace("\r\n", "\n"))
    pathlib.Path(path).write_bytes((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


write_working(README, with_rows)
write_working(IGNORE, with_ignore)
old = git("rev-parse", "HEAD")
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="auto-level-"))
try:
    dst = scratch / PLAN
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(git("show", f"{old}:{PLAN}", text=False))
    r = subprocess.run([sys.executable, D + "notes_auto_level_design.py", str(scratch)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"the section on HEAD's plan failed: {r.stdout}{r.stderr}")
    blobs[PLAN] = dst.read_bytes().replace(b"\r\n", b"\n")
finally:
    shutil.rmtree(scratch, ignore_errors=True)
blobs[README] = with_rows(git("show", f"{old}:{README}", text=False).decode("utf-8")).encode("utf-8")
blobs[IGNORE] = with_ignore(git("show", f"{old}:{IGNORE}", text=False).decode("utf-8")).encode("utf-8")
for path in (PLAN, README, IGNORE):
    work = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    print(("same as the working file: " if blobs[path] == work else "DIFFERS from the working file: ") + path)
for path in NEW:
    data = pathlib.Path(path).read_bytes()
    blobs[path] = data if path.endswith(".png") else data.replace(b"\r\n", b"\n")
if "--dry-run" in sys.argv:
    raise SystemExit("dry run: nothing committed")

env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path, data in blobs.items():
    if not path.endswith(".png"):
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
