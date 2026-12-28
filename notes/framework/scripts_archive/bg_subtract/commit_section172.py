"""Plan Section 172 (a background subtracted from the main page's spectrum and spectrogram: design and cases, notes
only) committed on main through a private index read from HEAD: the plan is HEAD's with section172.md appended, the
archive index HEAD's with README_ROWS appended, the figure's PNG byte for byte, this folder's scripts from their files
(LF line ends, no NUL byte). The plan's numbering is checked on the new commit (Eq. 569, Table 398, Figure 496 the
highest, nothing missing, twice or out of order, alt texts matching) before main moves. Afterwards the same blobs are
set in the repository's own index, and the working plan and index get the same text (the index's working file keeps
rows other sessions left in it).

usage: python -I commit_section172.py ROOT MESSAGE_FILE NAME EMAIL
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
PNG = "notes/framework/figures/framework_bg_subtract.png"
FOLDER = "notes/framework/scripts_archive/bg_subtract"
SCRIPTS = ["residue_table.py", "fig_bg_subtract.py", "section172.md", "commit_section172.py"]
CHECK = "notes/framework/scripts_archive/figure_alt_text/plan_numbers_check.py"

README_ROWS = """
## A background subtracted from the spectrum and the spectrogram (`bg_subtract/`)

Plan Section 172, a design with its cases for the user: Eqs. (568) and (569), Tables 397 and 398, Figure 496.

| Script | What it did | Status |
|---|---|---|
| `bg_subtract/residue_table.py` | Table 397: the level of the residue's scatter relative to the background, Eq. (569), in a bin of background alone, for the main page's default spectrum and spectrogram, from the engine's windows and the equivalent count with the overlap correlation. | Table 397 |
| `bg_subtract/fig_bg_subtract.py` | Figure 496: the subtraction as proposed (cases M1, W1, B2), a flow diagram with `flow_style.py` whose layout check passes. | `figures/framework_bg_subtract.png` |
| `bg_subtract/section172.md` | Section 172's text as inserted. | Historical |
| `bg_subtract/commit_section172.py` | Section 172, its figure, these scripts and these rows, committed through a private index read from HEAD, the PNG byte for byte, the plan's numbering checked on the new commit before main moves. | Historical |
"""


def git(root, *args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data, capture_output=True, env=env)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def read_text(root, path):
    raw = open(os.path.join(root, path), "rb").read()
    if b"\0" in raw:
        sys.exit(f"refused: {path} holds a NUL byte (a stale read?)")
    return raw.decode("utf-8").replace("\r\n", "\n")


def main():
    root, message_file, name, email = sys.argv[1:5]
    head = git(root, "rev-parse", "HEAD").decode().strip()
    show = lambda p: git(root, "show", f"{head}:{p}").decode("utf-8").replace("\r\n", "\n")  # noqa: E731
    plan, readme = show(PLAN), show(README)
    if "\n## 172. " in plan:
        sys.exit("refused: HEAD's plan already has a Section 172")
    if read_text(root, PLAN) != plan:
        sys.exit("refused: the working plan differs from HEAD's (another session's edit in progress)")
    content = {
        PLAN: plan.rstrip("\n") + "\n\n" + read_text(root, f"{FOLDER}/section172.md").rstrip("\n") + "\n",
        README: readme.rstrip("\n") + "\n" + README_ROWS,
    }
    for s in SCRIPTS:
        content[f"{FOLDER}/{s}"] = read_text(root, f"{FOLDER}/{s}")
    blobs = {p: git(root, "hash-object", "-w", "--no-filters", "--stdin", data=t.encode("utf-8")).decode().strip()
             for p, t in content.items()}
    png = open(os.path.join(root, PNG), "rb").read()
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        sys.exit("refused: the figure is not a PNG (a stale read?)")
    blobs[PNG] = git(root, "hash-object", "-w", "--no-filters", "--stdin", data=png).decode().strip()

    index = os.path.join(root, ".git", "commit_section172_index")
    env = dict(os.environ, GIT_INDEX_FILE=index)
    git(root, "read-tree", head, env=env)
    for p, b in blobs.items():
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{b},{p}", env=env)
    tree = git(root, "write-tree", env=env).decode().strip()
    cenv = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_NAME=name,
                GIT_COMMITTER_EMAIL=email)
    commit = git(root, "commit-tree", tree, "-p", head, "-F", message_file, env=cenv).decode().strip()

    r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(root, CHECK), root, commit, "171"],
                       capture_output=True, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    report = r.stdout.decode("utf-8", errors="replace")
    print(report)
    kinds = [ln for ln in report.splitlines() if ln.startswith(("Eq.:", "Table:", "Figure:"))]
    clean = all("defined more than once none" in ln and re.search(r"missing among \d+ to \d+: none;", ln)
                and ln.endswith("out of reading order among them: none") for ln in kinds)
    highest = all(any(ln.startswith(f"{k}: highest {n};") for ln in kinds)
                  for k, n in (("Eq.", 569), ("Table", 398), ("Figure", 496)))
    alt = "alt text unlike the caption below: none" in report
    if r.returncode != 0 or len(kinds) != 3 or not (clean and highest and alt):
        os.remove(index)
        sys.exit("the numbering check did not pass; main not moved")

    git(root, "update-ref", "-m", "commit (commit_section172.py)", "refs/heads/main", commit, head)
    os.remove(index)
    print("main:", head[:8], "->", commit[:8])

    for p, b in blobs.items():
        r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo",
                            f"100644,{b},{p}"], cwd=root, capture_output=True)
        if r.returncode != 0:
            print("warning: the repository's index not updated for", p, r.stderr.decode(errors="replace").strip())
    open(os.path.join(root, PLAN), "wb").write(content[PLAN].encode("utf-8"))
    work = read_text(root, README)
    if README_ROWS.strip().split("\n")[0] not in work:
        open(os.path.join(root, README), "wb").write((work.rstrip("\n") + "\n" + README_ROWS).encode("utf-8"))
    for p, b in blobs.items():
        data = open(os.path.join(root, p), "rb").read()
        data = data if p == PNG else data.replace(b"\r\n", b"\n")
        same = git(root, "hash-object", "--no-filters", "--stdin", data=data).decode().strip() == b
        print(("equal  " if same else "DIFFERS"), p)


main()
