"""170.11, a picture being saved shows nothing until it is done (the user's suggestion of an indicator, and the cases
for it), into the plan at the end of Section 170, before "## 171.", and the scripts' index's rows for its text and this
script, both from HEAD's files, so that the result is HEAD's text plus this insertion alone; written to the working
files as UTF-8 with LF, as HEAD holds them. Every line of the inserted text is at most 120 characters.

With --commit and a message file it then commits those two files and the two archived files (the section's text and
this script) through a temporary index made from HEAD's tree. Main is moved only if it is still the HEAD read; the
shared index's entries for these paths are then set to the new blobs, and the committed blobs are read back. Git is
given the bytes on its standard input and never reads the working files, which in the Drive checkout it can read stale.

Usage, from anywhere:
    python record_section170_11.py <repository root> [--commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
DRAFT = "notes/framework/scripts_archive/panel_screenshot/section170_11.md"
SELF = "notes/framework/scripts_archive/panel_screenshot/record_section170_11.py"
NEXT = "\n## 171. "
ANCHOR = "| `panel_screenshot/png_text_check_doc.py` |"
ROWS = r"""| `panel_screenshot/section170_11.md` | The text of 170.11: the user's suggestion of an indicator while a picture is saved, copied or uploaded, what the menu shows now (the first step only), what takes the time and what can go wrong meanwhile, and the cases A to D with the bar's delay; inserted by `record_section170_11.py`. | Historical |
| `panel_screenshot/record_section170_11.py` | 170.11 into the plan at the end of Section 170, before "## 171.", and these rows, from HEAD's plan and index; with `--commit` and a message file, the commit through a temporary index, main moved only if still at the HEAD read, the shared index's entries set to the new blobs and the committed blobs read back. Arguments: the repository's root, `--commit` and the message file. | Historical |
"""


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def expected(root):
    """HEAD's plan with 170.11 inserted and HEAD's index with the two rows, by path."""
    draft = (root / DRAFT).read_bytes().decode("utf-8")
    long = [line for line in draft.split("\n") if not line.startswith("|") and len(line) > 120]
    if long:
        raise SystemExit(f"lines of 170.11 over 120 characters: {long}")
    plan = git(root, "show", "HEAD:" + PLAN).decode("utf-8")
    if "### 170.11 " in plan:
        raise SystemExit("the plan holds a 170.11 already")
    if plan.count(NEXT) != 1:
        raise SystemExit("the plan's '## 171.' heading is not found once")
    at = plan.index(NEXT) + 1
    if not plan[:at].endswith("\n\n"):
        raise SystemExit("no blank line before '## 171.'")
    plan = plan[:at] + draft + "\n" + plan[at:]
    lines = git(root, "show", "HEAD:" + INDEX).decode("utf-8").split("\n")
    hits = [i for i, line in enumerate(lines) if line.startswith(ANCHOR)]
    if len(hits) != 1:
        raise SystemExit(f"the index's anchor row occurs {len(hits)} times")
    lines[hits[0] + 1:hits[0] + 1] = ROWS.rstrip("\n").split("\n")
    return {PLAN: plan.encode("utf-8"), INDEX: "\n".join(lines).encode("utf-8")}


def commit(root, message_file):
    message = Path(message_file).read_bytes()
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing committed")
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    contents = expected(root)
    for path, data in contents.items():
        if (root / path).read_bytes() != data:
            raise SystemExit(f"{path}: the working file is not HEAD's text with 170.11; nothing committed")
    for path in (DRAFT, SELF):
        contents[path] = (root / path).read_bytes()
    blobs = {path: git(root, "hash-object", "-w", "--stdin", data=data).decode().strip()
             for path, data in contents.items()}
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git(root, "read-tree", head, env=env)
        for path, blob in blobs.items():
            git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = git(root, "write-tree", env=env).decode().strip()
    new = git(root, "commit-tree", tree, "-p", head, "-F", "-", data=message).decode().strip()
    git(root, "update-ref", "refs/heads/main", new, head)
    for path, blob in blobs.items():
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
    for path, data in contents.items():
        same = git(root, "show", f"{new}:{path}") == data
        print(f"{path}: {'committed as written' if same else 'DIFFERS in the commit'}")
    print(f"main {head[:8]} -> {new[:8]}")
    status = git(root, "status", "--porcelain", "--", *contents).decode().strip()
    print("git status of these paths:", status or "clean")


def main():
    root = Path(sys.argv[1]).resolve()
    if "--commit" in sys.argv[2:]:
        commit(root, sys.argv[sys.argv.index("--commit") + 1])
        return
    for path, data in expected(root).items():
        (root / path).write_bytes(data)
        lines = data.count(b"\n")
        print(f"{path}: written, {lines} lines")


if __name__ == "__main__":
    main()
