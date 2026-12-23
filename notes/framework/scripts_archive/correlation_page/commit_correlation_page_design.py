"""Commits plan Section 145 (a correlation page of its own, design and cases, nothing built) through a temporary index
(TEMP_INDEX): the plan rebuilt from HEAD's version by notes_correlation_page_design.py in a scratch copy, the archive
index and .gitignore from HEAD's versions with this change's section and line (both also written into the working
files), the four figures' PNGs (their PDFs stay in the git-ignored research_records/correlation_page/local/) and the
scripts, so that what other sessions have changed in the same working files stays out; the rebuilt plan is compared
with the working file. Modes kept; the branch moves only if it is still at HEAD. Run from the repository root with the
repository's own identity set.

Usage: python commit_correlation_page_design.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "correlation_page/"
README = A + "README.md"
PLAN = "notes/framework/framework_plan.md"
IGNORE = ".gitignore"
IGNORE_LINE = "notes/framework/research_records/correlation_page/local/\n"
FIGS = ["notes/framework/figures/" + n + ".png" for n in
        ("framework_corr_page_shared", "framework_corr_page_own", "framework_corr_page_ring",
         "framework_corr_page_estimators")]
NEW = FIGS + [D + s for s in ("correlation_numbers.py", "fig_correlation_estimators.py", "fig_correlation_designs.py",
                              "notes_correlation_page_design.py", "commit_correlation_page_design.py")]
SECTION = (
    "\n## A correlation page of its own (`correlation_page/`, plan Section 145)\n\n"
    "| Script | Purpose | Output |\n"
    "|---|---|---|\n"
    "| `correlation_page/correlation_numbers.py` | The numbers of plan Section 145: the lag ranges of the spectrum's "
    "correlation and of a zero-padded linear one, the windows' circular autocorrelation (Eq. 526) for Hann and the "
    "flat top HFT144D checked against the direct sum, the share of a core a correlation averager of its own would take "
    "(Eq. 509 with Section 132's transform costs), an echo's autocorrelation peak. No arguments. | Printed |\n"
    "| `correlation_page/fig_correlation_estimators.py` | Figure 428: the autocorrelation of one input and the "
    "correlation of a pair on a made-up pair (low-passed noise and a 250 Hz sine; the pair 10 ms apart), each by the "
    "circular, windowed estimator of the main page and by the linear, zero-padded, unbiased one (Eq. 527), in numpy "
    "with the engine's definitions; prints the peaks the caption quotes. | Figure 428, "
    "`framework_corr_page_estimators.png` |\n"
    "| `correlation_page/fig_correlation_designs.py` | Figures 425 to 427: the three designs for the page's "
    "correlations (from the spectrum's average, an averager of its own, in the gateway from the ring) as flow diagrams "
    "with the layout check. | Figures 425 to 427, `framework_corr_page_shared.png`, `framework_corr_page_own.png`, "
    "`framework_corr_page_ring.png` |\n"
    "| `correlation_page/notes_correlation_page_design.py` | Plan Section 145, appended after Section 144: what there "
    "is now, the autocorrelation and its window (Eq. 526), the three designs, the two estimators (Eq. 527), the work by "
    "layer (Table 345), the cases with the user's direction of peak identification (Table 346) and the questions. "
    "Argument: the repository root. | Historical |\n"
    "| `correlation_page/commit_correlation_page_design.py` | The commit: the plan rebuilt from HEAD's version by that "
    "script, this section, the ignore line, the figures and the scripts, through a temporary index. | Historical |\n")
MSG = (b"Plan Section 145 (design, nothing built): a correlation page of its own, the cross-correlation taken out of "
       b"the main page's Cross-spectrum box and the autocorrelation of single inputs added. What there is now and its "
       b"five ties to the spectrum (one cross row, lags of 0.7 N/4 from the spectrum's FFT length, the spectrum's "
       b"average, one pair, a side plot); the autocorrelation, Eq. 190 with b = a, plain form only, and the windows' "
       b"circular autocorrelation in closed form (Eq. 526: the default flat top falls to 0.179 at the edge of the "
       b"search and to zero at 0.224 N, so an autocorrelation needs Hann); three designs as flow diagrams (Figures 425 "
       b"to 427: from the spectrum's average, limited; an averager of its own in the engine with a slot of its own, "
       b"suggested, 0.075 % of a core for a pair at 48 kHz by Eq. 509; in the gateway from the 10 s ring, limited); "
       b"the circular estimator against a linear, zero-padded, unbiased one (Eq. 527, 5.71 times the lags at the same "
       b"record; Figure 428); the work by layer with the zoom spectrum's sizes as the yardstick (Table 345); the "
       b"choices as cases with the user's direction that peak identification is the most useful readout, and the "
       b"questions (Table 346)\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_section(text):
    if "(`correlation_page/`, plan Section 145)" in text:
        return text
    return text.rstrip("\n") + "\n" + SECTION


def with_ignore(text):
    if IGNORE_LINE.strip() in text.split("\n"):
        return text
    return text.rstrip("\n") + "\n" + IGNORE_LINE


def write_working(path, fn):
    raw = pathlib.Path(path).read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    new = fn(raw.replace("\r\n", "\n"))
    pathlib.Path(path).write_bytes((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


write_working(README, with_section)
write_working(IGNORE, with_ignore)

old = git("rev-parse", "HEAD")
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="corr-page-"))
try:
    dst = scratch / PLAN
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(git("show", f"{old}:{PLAN}", text=False))
    r = subprocess.run([sys.executable, D + "notes_correlation_page_design.py", str(scratch)], capture_output=True,
                       text=True)
    if r.returncode != 0:
        raise SystemExit(f"the notes script on HEAD's plan failed: {r.stdout}{r.stderr}")
    data = dst.read_bytes().replace(b"\r\n", b"\n")
    work = pathlib.Path(PLAN).read_bytes().replace(b"\r\n", b"\n")
    print(("same as the working file: " if data == work else "DIFFERS from the working file: ") + PLAN)
    blobs[PLAN] = data
finally:
    shutil.rmtree(scratch, ignore_errors=True)
for path, fn in ((README, with_section), (IGNORE, with_ignore)):
    blobs[path] = fn(git("show", f"{old}:{path}", text=False).decode("utf-8")).encode("utf-8")
    work = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    print(("same as the working file: " if blobs[path] == work else "DIFFERS from the working file: ") + path)
for path in NEW:
    data = pathlib.Path(path).read_bytes()
    if path.endswith(".png"):
        # a whole PNG: its signature and its end chunk, not a Drive placeholder cut short
        assert data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB`\x82"), path
        blobs[path] = data
    else:
        blobs[path] = data.replace(b"\r\n", b"\n")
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
