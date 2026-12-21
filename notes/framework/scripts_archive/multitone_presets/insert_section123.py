"""Plan Section 123 (standard two- and three-tone signals in the multitone source) at the plan's end, from
section123.md; the git-ignore line of research_records/multitone_presets/local/; and this archive's heading and rows.
Each file gets the addition in the working copy and, separately, in its committed (HEAD) text, which is staged with git
update-index, so that another session's uncommitted edits in the same files stay out of the commit.
Argument: the repository root.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
HERE = ROOT / "notes" / "framework" / "scripts_archive" / "multitone_presets"
SECTION = (HERE / "section123.md").read_text(encoding="utf-8")
IGNORE = "notes/framework/research_records/multitone_presets/local/"
ROWS = """
## Standard two- and three-tone signals in the multitone source (`multitone_presets/`, plan Section 123)

| Script | What it did | Status |
|---|---|---|
| `multitone_presets/preset_numbers.py` | Numbers of plan Section 123: each two- and three-tone signal's tones as the multitone plays them on its period's bins at 48 and 44.1 kHz (Eq. 487), each tone's level for a combined peak of 1 FS, the sum's rms and crest factor (Eq. 488; Tables 307 and 308). No arguments. | Current |
| `multitone_presets/fig_multitone_presets.py` | Figure 377, the eight signals' tones and levels, and Figure 378, the design's flow diagram with the layout check; the PNGs to `figures/`, the PDFs to the git-ignored `research_records/multitone_presets/local/`. | Current |
| `multitone_presets/section123.md` | The text of plan Section 123 as inserted. | Historical |
| `multitone_presets/insert_section123.py` | Plan Section 123 at the plan's end, the git-ignore line of `research_records/multitone_presets/local/` and these rows, each staged from the committed text. Argument: the repository root. | Historical |
"""


def git(*args, data=None):
    r = subprocess.run(["git", "-C", str(ROOT), *args], input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {args[0]}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def add_plan(s):
    if "\n## 123. " in s:
        sys.exit("plan: Section 123 already present")
    return s.rstrip("\n") + "\n" + SECTION.rstrip("\n") + "\n"


def add_ignore(s):
    if IGNORE in s:
        sys.exit(".gitignore: the line is already there")
    return s.rstrip("\n") + "\n" + IGNORE + "\n"


def add_rows(s):
    if "(`multitone_presets/`, plan Section 123)" in s:
        sys.exit("README: the heading is already there")
    return s.rstrip("\n") + "\n" + ROWS


for rel, fn in (("notes/framework/framework_plan.md", add_plan), (".gitignore", add_ignore),
                ("notes/framework/scripts_archive/README.md", add_rows)):
    head = git("show", f"HEAD:{rel}").decode("utf-8").replace("\r\n", "\n")
    work = (ROOT / rel).read_text(encoding="utf-8")
    sha = git("hash-object", "-w", "--stdin", data=fn(head).encode("utf-8")).decode().strip()
    git("update-index", "--cacheinfo", f"100644,{sha},{rel}")
    (ROOT / rel).write_text(fn(work), encoding="utf-8", newline="\n")
    print(rel, "staged", sha[:8])
