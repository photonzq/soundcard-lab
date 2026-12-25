"""Plan Section 153.5 (the tiling as built; Figure 445), placed at the end of Section 153 from section153_5.md beside
this script, and the rows of these files in scripts_archive/README.md. With --commit MESSAGE_FILE --patch PATCH also the
change itself (plot.js, lockin.js, display.js, style.css, app.js, filters.js, nyquist_popup.js, fra_decay.js,
waterfall.js, zoomspectrum.js, lockin_units_check.js, frontend/README.md, interfaces.md) as the patch
`git diff --binary` wrote of the working files, and the new files (frontend/checks/plot_tiles_render_check.py, the
figure's script, this script, section153_5.md, Figure 445's PNG): HEAD read into a temporary index, the patch applied
to it (git apply --cached, so that only these hunks enter), the plan's and the README's blobs made from HEAD's with the
edits, the new files added, and a commit on top of main (update-ref with the old HEAD as guard). Without --commit the
plan and README edits are applied to the working files. Run from the repository's root."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
HERE = "notes/framework/scripts_archive/lowpower_text"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
SECTION_FILE = f"{HERE}/section153_5.md"
TEXT_FILES = [f"{HERE}/notes_section153_5.py", SECTION_FILE, f"{HERE}/fig_plot_tiles.py",
              "frontend/checks/plot_tiles_render_check.py"]
PNG = "notes/framework/figures/framework_plot_tiles_corner.png"

ROW_AFTER = "| `lowpower_text/notes_section153.py` |"
ROWS = [
    "| `lowpower_text/fig_plot_tiles.py` | Figure 445: the scope's top left corner with low-power drawing on at 2 device "
    "pixels to a CSS pixel, without tiles and with them, from the screenshots of `frontend/checks/"
    "plot_tiles_render_check.py`; the PDF to the ignored `research_records/layer_tiling/local/`. | Historical |",
    "| `lowpower_text/section153_5.md` | The text of plan Section 153.5, as `notes_section153_5.py` places it. "
    "| Historical |",
    "| `lowpower_text/notes_section153_5.py` | Plan Section 153.5 placed at the end of Section 153 and these rows; "
    "`--commit MESSAGE_FILE --patch PATCH` commits HEAD with the patch of the tiling and the new files through a "
    "temporary index. Run from the repository's root. | Historical |",
]


def section_text():
    return (REPO / SECTION_FILE).read_bytes().decode("utf-8").replace("\r\n", "\n")


def plan_edit(text):
    if "\n### 153.5 " in text:
        sys.exit("plan: a Section 153.5 is there already")
    i = text.index("\n### 153.4 ")
    j = text.find("\n## ", i + 1)
    if text.find("\n### ", i + 1, j if j >= 0 else len(text)) >= 0:
        sys.exit("plan: Section 153.4 is not the last subsection of 153")
    if j >= 0:
        sys.exit("plan: a Section after 153 is there; Figure 445 would break the reading order")
    if "*Figure 445." in text:
        sys.exit("plan: Figure 445 is taken")
    return text.rstrip("\n") + "\n\n" + section_text().rstrip("\n") + "\n"


def readme_edit(text):
    lines = text.split("\n")
    if ROWS[0] in lines:
        sys.exit("README: the rows are there already")
    at = [k for k, ln in enumerate(lines) if ln.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the anchor row not found once")
    lines[at[0] + 1:at[0] + 1] = ROWS
    return "\n".join(lines)


EDITS = {PLAN: plan_edit, README: readme_edit}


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
    git("update-ref", "-m", "commit: tiles, plan Section 153.5", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
