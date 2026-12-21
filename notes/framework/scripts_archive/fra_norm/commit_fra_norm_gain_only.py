"""The commit of the 1k Norm dividing the gain only and of the curve fit taking the data as shown (plan Section 115):
the gateway (fra.cpp, fra_calc.cpp and .h, files.cpp), its check and reference case, the page (fra.js, fra_fit.js,
fra_math.js, fra.html), its checks, the dialog's headless check, plan Section 115 with its figure and record,
interfaces.md and these scripts, on main in the shared checkout, through a temporary index: main's tree with these
paths alone replaced. The code, the scripts and the record come from the working files as Python reads them (text with
its line endings made LF, the PNG as it is). The engine's results_layout.h, which other sessions also edit, is main's
version with this change's comment applied (edit_layout). The plan, interfaces.md and the archive README with
notes_fra_norm_gain_only.py's edits went into main with commit 9d962f90, which another session made from the working
files while these edits were in them; they are checked here, not committed again: main's versions must hold them.
Then main moved with its old value as a guard, the real index of these paths reset to it, and every committed blob
compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/fra_norm/commit_fra_norm_gain_only.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notes_fra_norm_gain_only as notes  # noqa: E402

NORM = "notes/framework/scripts_archive/fra_norm/"
OWN = [
    "frontend/web/fra.js",
    "frontend/web/fra_fit.js",
    "frontend/web/fra_math.js",
    "frontend/web/fra.html",
    "frontend/checks/fra_math_check.js",
    "frontend/checks/fra_page_check.js",
    "gateway/src/fra.cpp",
    "gateway/src/fra_calc.cpp",
    "gateway/src/fra_calc.h",
    "gateway/src/files.cpp",
    "gateway/checks/fra_check.cpp",
    "gateway/checks/data/fra_calc.json",
    "notes/framework/scripts_archive/pz_fit/pzfit_dialog_render.py",
    NORM + "fra_calc_renormalize_magnitude.py",
    NORM + "fig_fra_norm_gain_only.py",
    NORM + "notes_fra_norm_gain_only.py",
    NORM + "commit_fra_norm_gain_only.py",
    "notes/framework/research_records/fra_norm/gain_only_checks.txt",
    "notes/framework/figures/framework_fra_norm_gain_only.png",
]


def edit_layout(text):
    """engine/src/results_layout.h: the comments on `normalized` and on norm_db and norm_deg."""
    pairs = [
        ("    uint32_t normalized;        // 1: H1 is to be divided by the measured value at 1 kHz, norm_db and norm_deg "
         "below\n",
         "    uint32_t normalized;        // 1: H1 is to be normalized by the measured value at 1 kHz, norm_db and "
         "norm_deg below\n"),
        ("    double norm_db, norm_deg;   // the 1 kHz value: H1's rows travel un-normalized, the reader subtracts these\n",
         "    double norm_db, norm_deg;   // the 1 kHz value: H1's rows travel un-normalized; the gateway subtracts "
         "norm_db only\n"
         "                                // (its gain; the phase stays as measured, framework_plan.md, Section 115)\n"),
    ]
    for old, new in pairs:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return text


def edit_readme_rows(text):
    """The archive README's rows of the notes and commit scripts, which went into main with 9d962f90, told how the
    notes went in."""
    pairs = [
        ("these rows, and the record `research_records/fra_norm/gain_only_checks.txt` from the checks' outputs; each edit "
         "a function of the text, which the commit applies to the committed versions. | Historical |",
         "these rows, and the record `research_records/fra_norm/gain_only_checks.txt` from the checks' outputs; each edit "
         "a function of the text. The notes' edits went into main with commit 9d962f90, which another session made from "
         "the working files while they held them. | Historical |"),
        ("the render's check), Section 115 with its figure, `interfaces.md` and these scripts through a temporary index; "
         "the shared files as their committed versions with these edits alone. | Historical |",
         "the render's check), Section 115's figure and record and these scripts through a temporary index, after "
         "checking that main holds the notes' edits (commit 9d962f90); the engine's `results_layout.h` as its committed "
         "version with this change's comment. | Historical |"),
    ]
    for old, new in pairs:
        assert text.count(old) == 1, old[:60]
        text = text.replace(old, new)
    return text


SHARED = {
    "engine/src/results_layout.h": edit_layout,
    "notes/framework/scripts_archive/README.md": edit_readme_rows,
}
# what notes_fra_norm_gain_only.py wrote into the notes, which main must already hold (commit 9d962f90)
IN_MAIN = {
    "notes/framework/framework_plan.md": [notes.section115(), notes.S88_NEW[-60:], notes.S1141_NEW[-60:]],
    "notes/framework/interfaces.md": ["`norm_deg` 0 since the phase is not divided", "**What the page keeps.**"],
    "notes/framework/scripts_archive/README.md": ["| " + a + " | " + b + " | " + c + " |" for a, b, c in notes.ROWS],
}
MESSAGE = (
    "1k Norm divides the gain only: the page's switch and the gateway's Normalize at 1 kHz divide H1's gain by its "
    "magnitude at 1 kHz and leave the phase as measured, the input filter's and the calibration's renormalizations "
    "likewise, norm_deg 0; a run kept from before with its phase divided is shown with norm_deg added back, the phase "
    "unwraps from its first point either way, the CSVs name relative_gain_db and phase_deg; the curve fit takes the "
    "data as the plots show them, keeping shown_db, and its overlay and list entry follow the switches; plan Section "
    "115's figure, record and scripts (its text, the pointers in Sections 88, 113.9 and 114.1, interfaces.md and the "
    "README's rows went in with 9d962f90, made from the working files while they held them); fra_check (192), "
    "files_check (507), fra_math_check, fra_page_check (363) and the dialog's headless check"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    data = open(path, "rb").read()
    return data if b"\0" in data or path.endswith(".png") else data.replace(b"\r\n", b"\n")


head = git("rev-parse", "HEAD").decode().strip()
assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
for path, pieces in IN_MAIN.items():
    text = git("show", f"{head}:{path}").decode("utf-8")
    missing = [p[:60] for p in pieces if " ".join(p.split()) not in " ".join(text.split())]
    assert not missing, (path, missing)
    print(f"{path}: main holds this change's edits")
meant = {p: content(p) for p in OWN}
for path, edit in SHARED.items():
    old = git("show", f"{head}:{path}").decode("utf-8")
    meant[path] = edit(old).encode("utf-8")
    print(f"{path}: main's version with these edits equals the working file: {meant[path] == content(path)}")
fd, index = tempfile.mkstemp(prefix="fra-norm-gain-index-")
os.close(fd)
os.remove(index)
env = dict(os.environ, GIT_INDEX_FILE=index)
try:
    git("read-tree", head, env=env)
    for path, data in meant.items():
        sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
        listed = git("ls-tree", head, "--", path).decode().split()
        mode = listed[0] if listed else "100644"
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
    tree = git("write-tree", env=env).decode().strip()
finally:
    if os.path.exists(index):
        os.remove(index)
commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
git("update-ref", "refs/heads/main", commit, head)
git("reset", "-q", "--", *meant)
bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
changed = git("diff", "--name-only", head, commit).decode().split()
print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
      f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
