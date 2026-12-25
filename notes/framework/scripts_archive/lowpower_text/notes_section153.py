"""Plan Section 153 (low-power drawing with sharp margins by tiling, measured: Table 360, Figure 444), appended after
the plan's last section from section153.md beside this script; the ignore line of the benchmark's local folder; the rows
of these files in scripts_archive/README.md. With --commit MESSAGE_FILE: HEAD's plan, README and .gitignore with the
edits, this script, section153.md, the benchmark (layer_tiling_cost.py), the figure's script and Figure 444's PNG,
committed through a temporary index on top of main (update-ref with the old HEAD as guard). Without --commit the plan,
README and .gitignore edits are applied to the working files. Run from the repository's root."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
HERE = "notes/framework/scripts_archive/lowpower_text"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
SECTION_FILE = f"{HERE}/section153.md"
TEXT_FILES = [f"{HERE}/notes_section153.py", SECTION_FILE, f"{HERE}/layer_tiling_cost.py",
              f"{HERE}/fig_layer_tiling_cost.py"]
PNG = "notes/framework/figures/framework_layer_tiling_cost.png"

IGNORE_AFTER = "notes/framework/research_records/lowpower_text/local/"
IGNORE_LINE = "notes/framework/research_records/layer_tiling/local/"

ROW_AFTER = "| `lowpower_text/commit_section151.py` |"
ROWS = [
    "| `lowpower_text/layer_tiling_cost.py` | A synthetic streaming plot (1300 by 800 CSS px, 30 frames a second) in a "
    "headless Edge at a pixel ratio of 2, the processor time of all of Edge's processes per case: one canvas at full "
    "resolution and at low power as `keepAxes` draws today, the plot area a canvas of its own at low power (and at "
    "full) beside full-resolution margin canvases with no overlap, a static canvas under a clear trace canvas, and "
    "Section 151's strips; each with the compositing on the processor and on the graphics processor, Edge's feature "
    "status printed. Table 360. | Reusable |",
    "| `lowpower_text/fig_layer_tiling_cost.py` | Figure 444 from the JSON of two runs of `layer_tiling_cost.py`; the "
    "PDF to the ignored `research_records/layer_tiling/local/`. | Historical |",
    "| `lowpower_text/section153.md` | The text of plan Section 153, as `notes_section153.py` appends it. | Historical |",
    "| `lowpower_text/notes_section153.py` | Plan Section 153 appended, the ignore line of the benchmark's local folder "
    "and these rows; `--commit MESSAGE_FILE` commits HEAD's blobs with the edits, the scripts and Figure 444's PNG "
    "through a temporary index. Run from the repository's root. | Historical |",
]


def section_text():
    return (REPO / SECTION_FILE).read_bytes().decode("utf-8").replace("\r\n", "\n")


def plan_edit(text):
    if "\n## 153. " in text:
        sys.exit("plan: a Section 153 is there already")
    i = text.index("\n## 152. ")
    if text.find("\n## ", i + 1) >= 0:
        sys.exit("plan: Section 152 is not the last")
    for n in ("*Table 360.", "*Figure 444."):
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
    lines = text.split("\n")
    if ROWS[0] in lines:
        sys.exit("README: the rows are there already")
    at = [k for k, ln in enumerate(lines) if ln.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the anchor row not found once")
    lines[at[0] + 1:at[0] + 1] = ROWS
    return "\n".join(lines)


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
    for f, data in blobs.items():
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", "commit: plan Section 153", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
