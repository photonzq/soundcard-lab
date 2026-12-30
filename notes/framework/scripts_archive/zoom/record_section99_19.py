"""99.19, the zoom window's Centre that does not follow the chosen demodulator (the user's report, and the cases for
what "already there" means and for a tone or a PLL as the reference), into the plan at the end of Section 99, before
"## 100.", and the scripts' index's rows for its text and this script, both from HEAD's files, so that the result is
HEAD's text plus this insertion alone; written to the working files as UTF-8 with LF, as HEAD holds them. Every line
of the inserted text is at most 120 characters.

With --commit and a message file it then commits those two files and the archived ones (the section's text, this
script and the one-off that wrote it) through a temporary index made from HEAD's tree. Main is moved only if it is
still the HEAD read; the shared index's entries for these paths are then set to the new blobs, and the committed blobs
are read back. Git is given the bytes on its standard input and never reads the working files, which in the Drive
checkout it can read stale. Without --commit it writes only over a working file that holds HEAD's text or this text
already, never over another session's uncommitted edits.

Usage, from anywhere:
    python record_section99_19.py <repository root> [--commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
DRAFT = "notes/framework/scripts_archive/zoom/section99_19.md"
SELF = "notes/framework/scripts_archive/zoom/record_section99_19.py"
MAKER = "notes/framework/scripts_archive/zoom/make_record_section99_19.py"  # the one-off that wrote this script
NEXT = "\n## 100. "
ANCHOR = "| `zoom/zoom_route_as_built.py` |"
ROWS = r"""| `zoom/section99_19.md` | The text of 99.19, the user's two reports on the zoom window: the Centre that does not follow the chosen demodulator (as built, the user's answers: only a demodulator that is on is there, a tone or a PLL named in the box with the box disabled) and the demodulators the zoom switches on and never off (the cause read from the code, the cases F1 to F3); inserted by `record_section99_19.py`. | Historical |
| `zoom/record_section99_19.py` | 99.19 into the plan at the end of Section 99, before "## 100.", and these rows, from HEAD's plan and index; with `--commit` and a message file, the commit through a temporary index, main moved only if still at the HEAD read, the shared index's entries set to the new blobs and the committed blobs read back. Arguments: the repository's root, `--commit` and the message file. | Historical |
| `zoom/make_record_section99_19.py` | A one-off, first run inline: wrote `record_section99_19.py` from `panel_screenshot/record_section170_11.py` with the section's names changed; that script's docstring was then rewrapped by hand and a sentence of its row dropped; a second inline run replaced the row of `section99_19.md` in it after the user's answers. Run from the repository's root. | Historical |
"""


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def expected(root):
    """HEAD's plan with 99.19 inserted and HEAD's index with the two rows, by path."""
    draft = (root / DRAFT).read_bytes().decode("utf-8")
    long = [line for line in draft.split("\n") if not line.startswith("|") and len(line) > 120]
    if long:
        raise SystemExit(f"lines of 99.19 over 120 characters: {long}")
    plan = git(root, "show", "HEAD:" + PLAN).decode("utf-8")
    if "### 99.19 " in plan:
        raise SystemExit("the plan holds a 99.19 already")
    if plan.count(NEXT) != 1:
        raise SystemExit("the plan's '## 100.' heading is not found once")
    at = plan.index(NEXT) + 1
    if not plan[:at].endswith("\n\n"):
        raise SystemExit("no blank line before '## 100.'")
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
            raise SystemExit(f"{path}: the working file is not HEAD's text with 99.19; nothing committed")
    for path in (DRAFT, SELF, MAKER):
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
        # never over another session's uncommitted edits: the working file must hold HEAD's text, or this text already
        working = (root / path).read_bytes().replace(b"\r\n", b"\n")
        if working not in (git(root, "show", "HEAD:" + path), data):
            raise SystemExit(f"{path}: the working file holds changes that are not HEAD's (another session's "
                             "uncommitted edits?); nothing written")
    for path, data in expected(root).items():
        (root / path).write_bytes(data)
        lines = data.count(b"\n")
        print(f"{path}: written, {lines} lines")


if __name__ == "__main__":
    main()
