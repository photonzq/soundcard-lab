"""Plan Section 152 (the axes of the plots that keep them darkened frame by frame, fixed; Eq. 538, Table 359, Figure
443), appended after the plan's last section from section152.md beside this script; the ignore line of the figure's
local folder; the rows of this folder in scripts_archive/README.md. With --commit MESSAGE_FILE --patch PATCH also the
change itself (plot.js, lockin.js, lockin_units_check.js, frontend/README.md, interfaces.md) as the patch
`git diff --binary` wrote of the working files, and the new files (frontend/checks/kept_margins_render_check.py, this
folder's scripts, Figure 443's PNG): HEAD read into a temporary index, the patch applied to it (git apply --cached, so
that only these hunks enter), the plan's, the README's and .gitignore's blobs made from HEAD's with the edits, the new
files added, and a commit on top of main (update-ref with the old HEAD as guard). Without --commit the plan, README and
.gitignore edits are applied to the working files. Run from the repository's root."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
HERE = "notes/framework/scripts_archive/kept_margins"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
SECTION_FILE = f"{HERE}/section152.md"
TEXT_FILES = [f"{HERE}/notes_section152.py", SECTION_FILE, f"{HERE}/left_column_diag.py",
              f"{HERE}/fig_kept_margins.py", "frontend/checks/kept_margins_render_check.py"]
PNG = "notes/framework/figures/framework_kept_margins_corner.png"

IGNORE_AFTER = "notes/framework/research_records/correlation_audit/local/"
IGNORE_LINE = "notes/framework/research_records/kept_margins/local/"

README_BLOCK = """
## The kept margins darkened by the grid's edge lines (`kept_margins/`, plan Section 152)

| Script | What it does | Output |
|---|---|---|
| `kept_margins/left_column_diag.py` | The device columns left of the main page's scope plot area at 1 device pixel to a CSS pixel, after one draw and after 150 with the same axes, and which canvas call changes the column one CSS pixel outside (each drawing call wrapped, the column compared before and after it): `gridX`'s stroke, a step of the trigger's tenths ending a hair outside the edge. Uses the static server and DevTools client of `frontend/checks/zoom_render_check.py`. Run from `frontend/checks`. | Historical |
| `kept_margins/fig_kept_margins.py` | Figure 443: the scope's top left corner at 2 device pixels to a CSS pixel after 150 draws, before and after the fix, from the screenshots of two runs of `kept_margins_render_check.py` (`BEFORE_DIR AFTER_DIR`); the PNG to `notes/framework/figures`, the PDF to the ignored `research_records/kept_margins/local/`. | Historical |
| `kept_margins/section152.md` | The text of plan Section 152, as `notes_section152.py` appends it. | Historical |
| `kept_margins/notes_section152.py` | Plan Section 152 appended, the ignore line of the figure's local folder and these rows; `--commit MESSAGE_FILE --patch PATCH` commits HEAD with the patch of the change and the new files through a temporary index. Run from the repository's root. | Historical |
"""


def section_text():
    return (REPO / SECTION_FILE).read_bytes().decode("utf-8").replace("\r\n", "\n")


def plan_edit(text):
    if "\n## 152. " in text:
        sys.exit("plan: a Section 152 is there already")
    i = text.index("\n## 151. ")
    if text.find("\n## ", i + 1) >= 0:
        sys.exit("plan: Section 151 is not the last")
    for n in ("tag{538}", "*Table 359.", "*Figure 443."):
        if n in text:
            sys.exit(f"plan: {n} is taken")
    return text.rstrip("\n") + "\n\n" + section_text().rstrip("\n") + "\n"


def ignore_edit(text):
    lines = text.split("\n")
    if IGNORE_LINE in lines:
        return text
    at = [k for k, ln in enumerate(lines) if ln == IGNORE_AFTER]
    if len(at) != 1:
        sys.exit(".gitignore: the anchor line not found once")
    lines.insert(at[0] + 1, IGNORE_LINE)
    return "\n".join(lines)


def readme_edit(text):
    if "`kept_margins/" in text:
        sys.exit("README: the rows are there already")
    return text.rstrip("\n") + "\n" + README_BLOCK


EDITS = {PLAN: plan_edit, IGNORE: ignore_edit, README: readme_edit}


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    argv = sys.argv[1:]
    if "--commit" not in argv:
        for path, fn in EDITS.items():
            p = REPO / path
            raw = p.read_bytes().decode("utf-8")
            crlf = "\r\n" in raw
            out = fn(raw.replace("\r\n", "\n"))
            p.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))
            print("written", path)
        return
    msg = Path(argv[argv.index("--commit") + 1]).read_text(encoding="utf-8")
    patch = Path(argv[argv.index("--patch") + 1]).resolve()
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {path: fn(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8") for path, fn in EDITS.items()}
    for f in TEXT_FILES:
        blobs[f] = (REPO / f).read_bytes().replace(b"\r\n", b"\n")
    for f, data in blobs.items():
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
    png = (REPO / PNG).read_bytes()
    if not png.startswith(b"\x89PNG\r\n\x1a\n") or not png.endswith(b"IEND\xaeB`\x82"):
        sys.exit(f"{PNG}: not a whole PNG")
    blobs[PNG] = png
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    git("apply", "--cached", str(patch), env=env)
    for f, data in blobs.items():
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", "commit: kept margins, plan Section 152", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
