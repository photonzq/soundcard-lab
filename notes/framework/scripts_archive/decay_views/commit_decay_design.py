"""Commits plan Section 122 (decay views, the design and its questions): framework_plan.md rebuilt from HEAD's version by
notes_decay_design.py in a scratch copy, the archive index and .gitignore from HEAD's versions with their lines added
(both also written into the working files), Figures 374 to 376 (PNG only; the PDFs stay in the ignored local folder)
and the scripts; through a temporary index (TEMP_INDEX), each rebuilt file compared with the working file. The branch
moves only if it is still at HEAD. Run from the repository root with the repository's own identity set.

Usage: python commit_decay_design.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "decay_views/"
PLAN = "notes/framework/framework_plan.md"
README = A + "README.md"
IGNORE = ".gitignore"
NEW = [D + "fig_decay_example.py", D + "fig_decay_designs.py", D + "notes_decay_design.py", D + "commit_decay_design.py",
       "notes/framework/figures/framework_decay_example.png", "notes/framework/figures/framework_decay_gateway.png",
       "notes/framework/figures/framework_decay_page.png"]
ROWS = """
## Decay views of the impulse response (`decay_views/`, plan Section 122)

| Script | Purpose | Output |
|---|---|---|
| `decay_views/fig_decay_example.py` | Figure 374: a made-up room response with three modes in the 63 Hz octave, the octave's energy decay (Schroeder) curve against sliding-window decay slices at five delays; prints the check of Eq. 482 (Parseval) and the slices' levels at the modes that the text quotes. | Figure 374, `framework_decay_example`; printed |
| `decay_views/fig_decay_designs.py` | Figures 375 and 376: the slices computed in the gateway (suggested) or in the page (limited), as flow diagrams with the layout check. | Figures 375 and 376 |
| `decay_views/notes_decay_design.py` | Plan Section 122: the views, Eqs. 479 to 486, Tables 304 and 305, the two designs and the questions, its paragraphs wrapped without breaking an inline formula. Argument: the repository root. | Historical |
| `decay_views/commit_decay_design.py` | The commit: the plan rebuilt from HEAD's version by that script, these rows, the ignore line, the figures and the scripts, through a temporary index. | Historical |
"""
IGNORE_AFTER = "notes/framework/research_records/pz_fit/local/\n"
IGNORE_LINE = "notes/framework/research_records/decay_views/local/\n"
MSG = (b"Plan Section 122 (design, nothing built): decay views of the FRA page's impulse response in a pop-up of the Room "
       b"acoustics panel, the cumulative spectral decay, the sliding window and the burst decay (Eqs. 479 to 486, Table "
       b"304), why the panel's octave curves hide what rings inside an octave (Figure 374, a made-up example), the "
       b"slices computed in the gateway (suggested, Figure 375) or in the page (Figure 376), the settings with REW's "
       b"documented values as cases (Table 305), and the questions for the user\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    return text if "`decay_views/fig_decay_example.py`" in text else text.rstrip("\n") + "\n" + ROWS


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
scratch = pathlib.Path(tempfile.mkdtemp(prefix="decay-"))
try:
    dst = scratch / PLAN
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(git("show", f"{old}:{PLAN}", text=False))
    r = subprocess.run([sys.executable, D + "notes_decay_design.py", str(scratch)], capture_output=True, text=True)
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
