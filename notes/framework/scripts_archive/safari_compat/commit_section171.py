"""Plan Section 171 (the pages in Safari), its figure, this folder's scripts and its rows at the end of the archive index,
committed on main through a private index read from HEAD, as ../dsp_comments/commit_paths.py does, with two
differences: the figure's PNG is taken byte for byte (commit_paths.py turns CRLF into LF, which would break a PNG's
signature), and the plan's numbering is checked on the new commit (../figure_alt_text/plan_numbers_check.py) before
main moves. The plan and the index must differ from HEAD by insertions alone; the index's new rows are HEAD's index
plus README_ROWS, so that rows other sessions have left uncommitted in the working file stay out. Text files are taken
with LF line ends from their working files; a file holding a NUL byte is refused (a stale read on Drive). Afterwards
the same blobs are set in the repository's own index, and README_ROWS is appended to the working index file too.

usage: python -I commit_section171.py ROOT MESSAGE_FILE NAME EMAIL
"""
import difflib
import os
import re
import subprocess
import sys

PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
PNG = "notes/framework/figures/framework_safari_features.png"
FOLDER = "notes/framework/scripts_archive/safari_compat"
SCRIPTS = ["bcd_versions.py", "fig_safari_features.py", "section171.md", "fix_section171.py", "edit_plan_171.py",
           "commit_section171.py"]
CHECK = "notes/framework/scripts_archive/figure_alt_text/plan_numbers_check.py"

README_ROWS = """
## The pages in Safari (`safari_compat/`)

Plan Section 171, a static reading of the pages against MDN's browser-compat-data: Table 396, Figure 495 and Eq. (567).

| Script | What it did | Status |
|---|---|---|
| `safari_compat/bcd_versions.py` | Table 396's versions: for each web feature the pages use, the first Safari (macOS and iOS), Chrome and Firefox that has it, from MDN's browser-compat-data fetched raw from GitHub into the folder given as argument, with `browsers/safari.json` for the release dates. | Table 396 |
| `safari_compat/fig_safari_features.py` | Figure 495: each feature at the release date of its first Safari, marked by what the pages lose without it. Argument: the folder `bcd_versions.py` filled. | `figures/framework_safari_features.png` |
| `safari_compat/section171.md` | Section 171's text as inserted. | Historical |
| `safari_compat/fix_section171.py` | The corrections made to `section171.md` once its claims were checked against the code and the sources, and the clipboard paragraph wrapped again. | Historical |
| `safari_compat/edit_plan_171.py` | Appends `section171.md` to HEAD's plan, refusing where the working plan differs from HEAD's. Argument: the repository's root. | Historical |
| `safari_compat/commit_section171.py` | Section 171, its figure, these scripts and these rows, committed through a private index read from HEAD, the PNG byte for byte, the plan's numbering checked on the new commit before main moves. | Historical |
"""


def git(root, *args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data, capture_output=True, env=env)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def insertions_only(old, new, path):
    a, b = old.decode().split("\n"), new.decode().split("\n")
    for tag, i1, *_ in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag not in ("equal", "insert"):
            sys.exit(f"refused: {path} differs from HEAD by more than insertions ({tag} at line {i1 + 1})")


def main():
    root, message_file, name, email = sys.argv[1:5]
    head = git(root, "rev-parse", "HEAD").decode().strip()
    index = os.path.join(root, ".git", "commit_section171_index")
    env = dict(os.environ, GIT_INDEX_FILE=index)
    git(root, "read-tree", head, env=env)

    content = {}
    for p in [PLAN] + [f"{FOLDER}/{s}" for s in SCRIPTS]:
        raw = open(os.path.join(root, p), "rb").read()
        if b"\0" in raw:
            sys.exit(f"refused: {p} holds a NUL byte (a stale read?)")
        content[p] = raw.replace(b"\r\n", b"\n")
    insertions_only(git(root, "show", f"{head}:{PLAN}").replace(b"\r\n", b"\n"), content[PLAN], PLAN)
    old_readme = git(root, "show", f"{head}:{README}").replace(b"\r\n", b"\n")
    content[README] = old_readme.rstrip(b"\n") + b"\n" + README_ROWS.encode("utf-8")
    insertions_only(old_readme, content[README], README)
    png = open(os.path.join(root, PNG), "rb").read()
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        sys.exit("refused: the figure is not a PNG (a stale read?)")
    content[PNG] = png

    blobs = {}
    for p, data in content.items():
        blobs[p] = git(root, "hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
    tree = git(root, "write-tree", env=env).decode().strip()
    cenv = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_NAME=name,
                GIT_COMMITTER_EMAIL=email)
    commit = git(root, "commit-tree", tree, "-p", head, "-F", message_file, env=cenv).decode().strip()

    # the plan's numbering on the new commit, before main moves
    r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(root, CHECK), root, commit, "170"],
                       capture_output=True, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    report = r.stdout.decode("utf-8", errors="replace")
    print(report)
    lines = report.splitlines()
    kinds = [ln for ln in lines if ln.startswith(("Eq.:", "Table:", "Figure:"))]
    clean = all("defined more than once none" in ln and re.search(r"missing among \d+ to \d+: none;", ln)
                and ln.endswith("out of reading order among them: none") for ln in kinds)
    highest = all(any(ln.startswith(f"{k}: highest {n};") for ln in kinds)
                  for k, n in (("Eq.", 567), ("Table", 396), ("Figure", 495)))
    alt = any(ln.endswith("alt text unlike the caption below: none") for ln in lines)
    if r.returncode != 0 or len(kinds) != 3 or not (clean and highest and alt):
        sys.exit("the numbering check did not pass; main not moved")

    git(root, "update-ref", "-m", "commit (commit_section171.py)", "refs/heads/main", commit, head)
    os.remove(index)
    print("main:", head[:8], "->", commit[:8])

    # the repository's own index: these paths as committed (another process may hold its lock)
    for p, b in blobs.items():
        r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo",
                            f"100644,{b},{p}"], cwd=root, capture_output=True)
        if r.returncode != 0:
            print("warning: the repository's index not updated for", p, r.stderr.decode(errors="replace").strip())
    # the index's working file: HEAD's rows plus rows other sessions left there, then these rows
    work = open(os.path.join(root, README), "rb").read().replace(b"\r\n", b"\n")
    if README_ROWS.strip().encode("utf-8") not in work:
        open(os.path.join(root, README), "wb").write(work.rstrip(b"\n") + b"\n" + README_ROWS.encode("utf-8"))
    for p, b in blobs.items():
        if p == README:
            continue
        data = open(os.path.join(root, p), "rb").read()
        data = data if p == PNG else data.replace(b"\r\n", b"\n")
        same = git(root, "hash-object", "--no-filters", "--stdin", data=data).decode().strip() == b
        print(("equal  " if same else "DIFFERS"), p)


main()
