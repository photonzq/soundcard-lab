"""Commits plan Section 98 (a long FFT's first measurement holding the engine's loop), its seven flow diagrams' PNGs and
these scripts: the plan's blob is HEAD's plan with Section 98 appended (notes_section98.apply), so that other sessions'
uncommitted edits stay out, and it needs Section 97 in HEAD; every other blob is an ordinary read of the file (git's own
read on this Drive checkout can give stale bytes), keeping the mode HEAD gives it; the scripts archive's index is
HEAD's plus this change's section (insert_rows). Through a temporary index (TEMP_INDEX) built from HEAD; the branch
moves only if it is still at HEAD. Run from the repository root with the repository's own identity set; with
`--readme-only` it only adds the rows to the index in the working tree."""
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from notes_section98 import apply  # noqa: E402

A = "notes/framework/scripts_archive/"
D = A + "fft_measure_stall/"
FIGS = ["now", "estimate", "timelimit", "thread", "process", "ahead", "beat"]
FILES = ([f"notes/framework/figures/framework_fftm_{n}.png" for n in FIGS] + [A + "fig_fft_measure_stall.py"]
         + [D + n for n in ["section98.md", "notes_section98.py", "update_section98.py", "commit_section98.py"]])
PLAN = "notes/framework/framework_plan.md"
README = A + "README.md"
NEXT = "\n## The built-in devices' formats (`device_formats/`, plan Section 16, after Table 19)\n"
HEAD_ROWS = ("## A long FFT's first measurement holds the engine's loop (`fft_measure_stall/`, plan Section 98)\n\n"
             "| Script | What it did | Status |\n|---|---|---|\n")
ROWS = [
    ("fig_fft_measure_stall.py", "Figures 251 to 257 of the plan: a flow diagram for the measured plan made in the control loop as built and for each way out (estimated plans above a set length, FFTW's time limit, a measuring thread, a measuring helper process, every length measured ahead, a heartbeat thread), with flow_style.py; the PNGs only. Arguments: optionally the figures' names.", "Figures"),
    ("fft_measure_stall/section98.md", "The text of plan Section 98, as inserted.", "Plan"),
    ("fft_measure_stall/notes_section98.py", "Appends `section98.md` to the plan after Section 97. Run from the repository root.", "Historical"),
    ("fft_measure_stall/update_section98.py", "Replaces the working plan's Section 98 by `section98.md` as it stands (the user's choices in 98.6, what the thread leaves waiting in 98.7). Run from the repository root.", "Historical"),
    ("fft_measure_stall/commit_section98.py", "Commits the section, its figures and these scripts, the plan as HEAD's plus the section (`--readme-only`: only the rows in the working tree). Run from the repository root.", "Historical"),
]
MSG = (b"Plan Section 98: a long FFT's first measurement holds the engine's loop (12.66 s at 524288 points), what stops, "
       b"what measuring buys, the ways out and the decisions\n")


def insert_rows(text):
    if "fft_measure_stall/section98.md" in text:
        raise SystemExit("the rows are there already")
    if text.count(NEXT) != 1:
        raise SystemExit("the next section's heading not found once")
    rows = "".join(f"| `{n}` | {w} | {st} |\n" for n, w, st in ROWS)
    return text.replace(NEXT, "\n" + HEAD_ROWS + rows + NEXT)


def git(*args, input=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode()}")
    return r.stdout.decode().strip()


def blob_of(data):
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    return b


if "--readme-only" in sys.argv:
    p = pathlib.Path(README)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    t = insert_rows(raw.decode("utf-8").replace("\r\n", "\n"))
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(len(ROWS), "rows")
    sys.exit(0)

old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in FILES:
    data = pathlib.Path(path).read_bytes()
    if not path.endswith(".png"):
        data = data.replace(b"\r\n", b"\n")
        assert b"\x00" not in data
    listed = git("ls-tree", old, "--", path)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{blob_of(data)},{path}", env=env)
plan = subprocess.run(["git", "show", f"{old}:{PLAN}"], capture_output=True).stdout.decode("utf-8").replace("\r\n", "\n")
git("update-index", "--cacheinfo", f"100644,{blob_of(apply(plan).encode('utf-8'))},{PLAN}", env=env)
readme = subprocess.run(["git", "show", f"{old}:{README}"], capture_output=True).stdout.decode("utf-8")
git("update-index", "--cacheinfo", f"100644,{blob_of(insert_rows(readme.replace(chr(13) + chr(10), chr(10))).encode('utf-8'))},{README}",
    env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
