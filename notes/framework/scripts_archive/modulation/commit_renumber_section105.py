"""Plan Section 105 renumbered to close the gaps after Section 104, as the coordinating session assigned once Section
104's text was on main (Eqs. 418-424, Table 244, Figures 293-305): Eqs. 426-429 become 425-428 and Tables 247-248
become 245-246; Figure 306 stays. Changed in framework_plan.md (Section 105's tags and references, and the two
corrected passages of Section 100.10 and Table 237's caption that cite Eq. 426), in the archive's row of
integrator_coefficients.py, and in the texts of archive_rows_modulation.py and rename_to_section105.py; this script gets
a row of its own after notes_modulation_built.py's.

The commit is made through a temporary index, each changed file as HEAD's blob plus these changes alone (others'
uncommitted work in the shared checkout is never taken in), and main is moved by a guarded ref update. Afterwards each
changed path of the working tree, if it still equals HEAD's old content, takes the new content with its own line
endings, the shared index's entries for these paths are reset to the new HEAD, and every file is compared with its
committed blob in Python. Nothing is pushed.

Run from the repository root:  python notes/framework/scripts_archive/modulation/commit_renumber_section105.py
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
ROWS_SCRIPT = "notes/framework/scripts_archive/modulation/archive_rows_modulation.py"
RENAME_SCRIPT = "notes/framework/scripts_archive/modulation/rename_to_section105.py"
SELF = "notes/framework/scripts_archive/modulation/commit_renumber_section105.py"
EQ = {"426": "425", "427": "426", "428": "427", "429": "428"}
TAB = {"247": "245", "248": "246"}
MESSAGE = ("Plan Section 105 renumbered to close the gaps after Section 104, as the coordinating session assigned: Eqs. "
           "425-428 (from 426-429) and Tables 245-246 (from 247-248), Figure 306 unchanged; also in Section 100.10's text "
           "and Table 237's caption, the archive's row of integrator_coefficients.py and the texts of "
           "archive_rows_modulation.py and rename_to_section105.py (scripts_archive/modulation/"
           "commit_renumber_section105.py)\n")


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, env=env, input=inp)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def blob_text(rev, path):
    return git("cat-file", "blob", f"{rev}:{path}").decode("utf-8").replace("\r\n", "\n")


def count(pattern, text):
    return len(re.findall(pattern, text))


def plan_edit(t):
    want = {"tags": 4, "eq": 3, "tab": 4}
    got = {"tags": count(r"\\tag\{42[6-9]\}", t), "eq": count(r"Eqs?\.\s+\(?42[6-9]\b", t),
           "tab": count(r"Tables?\s+24[78]\b", t)}
    if got != want:
        raise SystemExit(f"plan: expected {want}, found {got}")
    if count(r"\\tag\{425\}", t) or count(r"Tables?\s+24[56]\b", t):
        raise SystemExit("plan: Eq. 425 or Table 245-246 is already used")
    t = re.sub(r"\\tag\{(42[6-9])\}", lambda m: "\\tag{" + EQ[m.group(1)] + "}", t)
    t = re.sub(r"(Eqs?\.\s+\(?)(42[6-9])\b", lambda m: m.group(1) + EQ[m.group(2)], t)
    t = re.sub(r"(Tables?\s+)(24[78])\b", lambda m: m.group(1) + TAB[m.group(2)], t)
    tags = re.findall(r"\\tag\{(\d+)\}", t)
    if tags[-4:] != ["425", "426", "427", "428"] or "429" in tags:
        raise SystemExit(f"plan: the last tags are {tags[-6:]}")
    return t


def once(t, old, new, name):
    if t.count(old) != 1:
        raise SystemExit(f"{name}: expected one occurrence of {old[:70]!r}, found {t.count(old)}")
    return t.replace(old, new)


def readme_edit(t):
    t = once(t, "and its delay, 15 frames (plan Section 105, Table 247).",
             "and its delay, 15 frames (plan Section 105, Table 245).", "README")
    anchor = "| `modulation/notes_modulation_built.py` |"
    k = t.find(anchor)
    if k < 0 or t.count(anchor) != 1:
        raise SystemExit("README: the row of notes_modulation_built.py not found once")
    end = t.find("\n", k) + 1
    row = ("| `modulation/commit_renumber_section105.py` | Plan Section 105 renumbered after Section 104 went in, Eqs. "
           "425-428 and Tables 245-246 (from 426-429 and 247-248), Figure 306 kept; the citations in Section 100.10, "
           "Table 237's caption and these rows; committed through a temporary index with a guarded ref update, the "
           "working tree's paths updated and checked against their blobs. Run from the repository root. | Historical |\n")
    return t[:end] + row + t[end:]


def rows_script_edit(t):
    t = once(t, "plan Section 105 goes in (notes_modulation_built.py, which waits for Section 104); the numbers it names, Table "
                "247 and\nFigure 306, are those agreed for Section 105.",
             "plan Section 105 goes in (notes_modulation_built.py, which waits for Section 104); the numbers it names, Table "
             "245 and\nFigure 306, are Section 105's (renumbered by commit_renumber_section105.py).", ROWS_SCRIPT)
    return once(t, "15 frames (plan Section 105, Table 247).", "15 frames (plan Section 105, Table 245).", ROWS_SCRIPT)


def rename_script_edit(t):
    return once(t, "(Section 105's Eq. 426 and up would otherwise stand in",
                "(Section 105's Eq. 425 and up would otherwise stand in", RENAME_SCRIPT)


def main():
    old = git("rev-parse", "HEAD").decode().strip()
    if git("diff", "--cached", "--name-only").strip():
        raise SystemExit("the shared index holds staged changes: stop")
    edits = {PLAN: plan_edit, README: readme_edit, ROWS_SCRIPT: rows_script_edit, RENAME_SCRIPT: rename_script_edit}
    new_text = {p: fn(blob_text(old, p)) for p, fn in edits.items()}
    new_text[SELF] = (ROOT / SELF).read_bytes().decode("utf-8").replace("\r\n", "\n")
    # the commit through a temporary index
    tmp = Path(tempfile.mkdtemp()) / "index"
    env = dict(os.environ, GIT_INDEX_FILE=str(tmp))
    git("read-tree", old, env=env)
    for p, text in new_text.items():
        blob = git("hash-object", "-w", "--no-filters", "--stdin", inp=text.encode("utf-8")).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{blob},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    commit = git("commit-tree", tree, "-p", old, inp=MESSAGE.encode("utf-8")).decode().strip()
    git("update-ref", "refs/heads/main", commit, old)
    print(f"main {old[:8]} -> {commit[:8]}")
    # the working tree's paths: those still equal to the old HEAD take the new content, with their own line endings
    for p, text in new_text.items():
        path = ROOT / p
        if p != SELF:
            work = path.read_bytes().decode("utf-8")
            if work.replace("\r\n", "\n") != blob_text(old, p):
                raise SystemExit(f"{p}: the working copy differs from the old HEAD; left for a three-way merge by hand")
            crlf = "\r\n" in work
            path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    git("reset", "-q", "--", *new_text.keys())
    # every path against its committed blob
    bad = [p for p in new_text if (ROOT / p).read_bytes().decode("utf-8").replace("\r\n", "\n") != blob_text("HEAD", p)]
    left = git("status", "--porcelain", "--", *new_text.keys()).decode().strip()
    print(f"{len(new_text)} paths checked against HEAD's blobs, {len(bad)} differ; status of these paths: {left or 'clean'}")
    if bad:
        raise SystemExit(f"differ: {bad}")


if __name__ == "__main__":
    sys.exit(main())
