"""Plan Section 147, a malformed preset that still crashes or hangs the program: the section (section147.md here)
appended after Section 146, this folder's rows in scripts_archive/README.md, the ignore line of its records' local
folder, and with --commit the commit of the plan, the index, .gitignore, the scripts and Figure 432's PNG through a
temporary index on top of main (each text blob HEAD's with only these additions, so that other sessions' uncommitted
edits stay out; the PNG as read; update-ref with the old HEAD as guard). Run from the repository's root:

    python <this file>            (writes the additions into the working files)
    python <this file> --commit
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
HERE = "notes/framework/scripts_archive/preset_robustness"
SECTION = f"{HERE}/section147.md"
FIGURE = "notes/framework/figures/framework_preset_malformed_flow.png"
FILES = [SECTION, f"{HERE}/fig_preset_malformed.py", f"{HERE}/notes_section147.py"]

HEADING = "## 147. "
IGNORE_AFTER = "notes/framework/research_records/fit_band/local/"
IGNORE_LINE = "notes/framework/research_records/preset_robustness/local/"
README_HEAD = "## A malformed preset that still crashes or hangs the program (`preset_robustness/`, plan Section 147)"
README_ROWS = [
    "| Script | What it does | Output |",
    "|---|---|---|",
    "| `preset_robustness/section147.md` | The text of plan Section 147: how a preset is read, what already holds "
    "against a malformed file, the paths that still crash or hang the gateway or the engine (Eqs. 528 to 530, "
    "Table 348), the defect that keeps a saved preset's sources from starting, and the fixes as cases. Read from the "
    "code at main 87eb295b; nothing built or run. | Plan Section 147 |",
    "| `preset_robustness/fig_preset_malformed.py` | Figure 432: the way of a preset from its file to the engine and "
    "where a malformed one still fails, with `flow_style.py`'s layout check. No arguments. | Figure 432, "
    "`framework_preset_malformed_flow.png`; the PDF in the ignored `local/` |",
    "| `preset_robustness/notes_section147.py` | Plan Section 147 appended after Section 146, these rows, the ignore "
    "line and, with `--commit`, the commit through a temporary index. Run from the repository's root. | Historical |",
]


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def section_text():
    return (REPO / SECTION).read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"


def with_section(plan):
    if HEADING in plan:
        sys.exit("plan: a Section 147 is there already")
    return plan.rstrip("\n") + "\n\n" + section_text()


def with_rows(readme):
    if README_HEAD in readme:
        sys.exit("README: the rows are there already")
    return readme.rstrip("\n") + "\n\n" + README_HEAD + "\n\n" + "\n".join(README_ROWS) + "\n"


def with_ignore(text):
    lines = text.split("\n")
    if IGNORE_LINE in lines:
        return text
    at = [k for k, ln in enumerate(lines) if ln == IGNORE_AFTER]
    if len(at) != 1:
        sys.exit(".gitignore: the anchor line not found once")
    lines.insert(at[0] + 1, IGNORE_LINE)
    return "\n".join(lines)


def edit_working(path, fn):
    p = REPO / path
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    out = fn(raw.replace("\r\n", "\n"))
    p.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))
    print("written", path)


def commit():
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {
        PLAN: with_section(git("show", f"{head}:{PLAN}").decode("utf-8")).encode("utf-8"),
        README: with_rows(git("show", f"{head}:{README}").decode("utf-8")).encode("utf-8"),
        IGNORE: with_ignore(git("show", f"{head}:{IGNORE}").decode("utf-8")).encode("utf-8"),
    }
    for f in FILES:
        blobs[f] = (REPO / f).read_bytes().replace(b"\r\n", b"\n")
    png = (REPO / FIGURE).read_bytes()
    if not (png.startswith(b"\x89PNG\r\n\x1a\n") and png.endswith(b"IEND\xaeB`\x82")):
        sys.exit(f"{FIGURE}: not a whole PNG as read")
    for f, data in blobs.items():
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
    blobs[FIGURE] = png
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    msg = ("Plan Section 147: a malformed preset can still crash or hang the program. A file that is not JSON, or JSON "
           "of the wrong shape or types, is refused or skipped cleanly, but valid JSON with values the program does not "
           "expect still ends the gateway or the engine, or hangs them: a value nested some 10^4 deep kept as given and "
           "copied by recursion (the Sweeps' settings, the spectrum's view, the Meters layout, the lock-in's text "
           "fields, a generator filter block), a demodulator's time constant above 2.86e307 s (an endless loop, Eq. "
           "528) or a synchronous mean below 5.2e-15 Hz (a buffer of no size, Eq. 529), a periodic source's period of "
           "2^31 (16 GiB, Eq. 530), a device-name pattern that backtracks under the lock, an RF64 table whose chunk "
           "walk never ends, and files read whole or named outside the code page (Table 348, Figure 432). Found on the "
           "way: a saved preset neither starts nor stops its sources, since every saved source carries its burst "
           "fields and the bursts' branch returns before on and off. The fixes by cause, with the values left to the "
           "user: a nesting limit, upper bounds in the engine, bounded work on the file's account, size limits, an "
           "exception boundary, and the bursts sent only when set\n")
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", "commit: plan Section 147", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


def main():
    if "--commit" in sys.argv[1:]:
        commit()
        return
    edit_working(PLAN, with_section)
    edit_working(README, with_rows)
    edit_working(IGNORE, with_ignore)


if __name__ == "__main__":
    main()
