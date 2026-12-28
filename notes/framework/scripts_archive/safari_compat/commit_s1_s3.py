"""The user's choices S1 to S3 of plan Section 171.5 committed on main with plan Section 171.6 and this folder's new rows
in the archive index, through a private index read from HEAD, as commit_section171.py does. Each file that
edit_s1_s3.py edits is taken only if its working text (LF line ends, no NUL byte) equals HEAD's text with
edit_s1_s3.EDITS applied, so that no other session's change goes in with it. The plan gets section171_6.md at its end
and the index gets README_ROWS after this folder's last row, both as insertions alone; the plan's numbering is checked
on the new commit (unchanged: Eq. 567, Table 396, Figure 495) before main moves. Then the same blobs are set in the
repository's own index, and the rows go into the index's working file too.

usage: python -I commit_s1_s3.py ROOT MESSAGE_FILE NAME EMAIL
"""
import difflib
import importlib.util
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
FOLDER = "notes/framework/scripts_archive/safari_compat"
SCRIPTS = ["edit_s1_s3.py", "section171_6.md", "commit_s1_s3.py"]
CHECK = "notes/framework/scripts_archive/figure_alt_text/plan_numbers_check.py"
ANCHOR = "| `safari_compat/commit_section171.py` |"

README_ROWS = (
    "| `safari_compat/edit_s1_s3.py` | The user's choices S1 to S3 of Section 171.5 made in the working files: the browsers "
    "in `frontend/README.md`, the copy started in the click in `capture.js` and `interfaces.md` Section 9.15, the check "
    "that clicks Copy picture in `capture_check.py`, and `-webkit-user-select` in `style.css` and `impedance.css`. "
    "Argument: the repository's root. | Historical |\n"
    "| `safari_compat/section171_6.md` | Section 171.6's text, the choices as built. | Historical |\n"
    "| `safari_compat/commit_s1_s3.py` | S1 to S3, Section 171.6 and these rows committed through a private index read "
    "from HEAD, each edited file taken only if it is HEAD's text with `edit_s1_s3.py`'s edits. | Historical |\n")


def git(root, *args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data, capture_output=True, env=env)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def insertions_only(old, new, path):
    a, b = old.split("\n"), new.split("\n")
    for tag, i1, *_ in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag not in ("equal", "insert"):
            sys.exit(f"refused: {path} differs from HEAD by more than insertions ({tag} at line {i1 + 1})")


def read_text(root, path):
    raw = open(os.path.join(root, path), "rb").read()
    if b"\0" in raw:
        sys.exit(f"refused: {path} holds a NUL byte (a stale read?)")
    return raw.decode("utf-8").replace("\r\n", "\n")


def main():
    root, message_file, name, email = sys.argv[1:5]
    spec = importlib.util.spec_from_file_location("edit_s1_s3", os.path.join(HERE, "edit_s1_s3.py"))
    edit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(edit)
    head = git(root, "rev-parse", "HEAD").decode().strip()
    show = lambda p: git(root, "show", f"{head}:{p}").decode("utf-8").replace("\r\n", "\n")  # noqa: E731

    content = {}
    for path, edits in edit.EDITS.items():
        text = show(path)
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"refused: HEAD's {path} no longer takes the edit {old[:60]!r}")
            text = text.replace(old, new)
        if read_text(root, path) != text:
            sys.exit(f"refused: the working {path} is not HEAD's with the edits alone")
        content[path] = text
    plan = show(PLAN)
    content[PLAN] = plan.rstrip("\n") + "\n\n" + read_text(root, f"{FOLDER}/section171_6.md").rstrip("\n") + "\n"
    insertions_only(plan, content[PLAN], PLAN)
    readme = show(README)
    lines = readme.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith(ANCHOR)]
    if len(at) != 1:
        sys.exit(f"refused: {len(at)} rows start with {ANCHOR}")
    lines[at[0] + 1:at[0] + 1] = README_ROWS.rstrip("\n").split("\n")
    content[README] = "\n".join(lines)
    insertions_only(readme, content[README], README)
    for s in SCRIPTS:
        content[f"{FOLDER}/{s}"] = read_text(root, f"{FOLDER}/{s}")

    index = os.path.join(root, ".git", "commit_s1_s3_index")
    env = dict(os.environ, GIT_INDEX_FILE=index)
    git(root, "read-tree", head, env=env)
    blobs = {}
    for p, text in content.items():
        blobs[p] = git(root, "hash-object", "-w", "--no-filters", "--stdin", data=text.encode("utf-8")).decode().strip()
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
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
                  for k, n in (("Eq.", 567), ("Table", 396), ("Figure", 495)))
    alt = "alt text unlike the caption below: none" in report
    if r.returncode != 0 or len(kinds) != 3 or not (clean and highest and alt):
        sys.exit("the numbering check did not pass; main not moved")

    git(root, "update-ref", "-m", "commit (commit_s1_s3.py)", "refs/heads/main", commit, head)
    os.remove(index)
    print("main:", head[:8], "->", commit[:8])

    for p, b in blobs.items():
        r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo",
                            f"100644,{b},{p}"], cwd=root, capture_output=True)
        if r.returncode != 0:
            print("warning: the repository's index not updated for", p, r.stderr.decode(errors="replace").strip())
    for p in (PLAN, README):  # the working files: their own text (other sessions' rows kept) plus this commit's
        work = read_text(root, p)
        if p == PLAN and "\n### 171.6 " not in work:
            work = content[PLAN] if work == plan else sys.exit("the working plan changed meanwhile: add 171.6 by hand")
        if p == README and README_ROWS.split("\n")[0] not in work:
            wl = work.split("\n")
            i = [k for k, ln in enumerate(wl) if ln.startswith(ANCHOR)][0]
            wl[i + 1:i + 1] = README_ROWS.rstrip("\n").split("\n")
            work = "\n".join(wl)
        open(os.path.join(root, p), "wb").write(work.encode("utf-8"))
    for p, b in blobs.items():
        same = git(root, "hash-object", "--no-filters", "--stdin",
                   data=read_text(root, p).encode("utf-8")).decode().strip() == b
        print(("equal  " if same else "DIFFERS"), p)


main()
