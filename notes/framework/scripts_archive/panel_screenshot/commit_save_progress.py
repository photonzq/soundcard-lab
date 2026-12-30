"""The commit of the picture menu's indicator (plan Sections 170.11 and 170.12): HEAD's versions of the files that
edit_save_progress.py (capture.js, style.css, capture_check.py) and edit_save_progress_notes.py (the manual's Chapter 5,
the source map, interfaces.md and the plan) change, with their hunks alone, rebuilt by their expected() and compared
with the working files (whose CRLF, in the Drive checkout's code, is taken as LF), HEAD's scripts' index with this
work's three rows (written to the working index too), and the three scripts as they are on disk, through a temporary
index made from HEAD's tree. Main is moved only if it is still the HEAD read here; the shared index's entries for these
paths are then set to the new blobs, so that git status is clean for them, and the committed blobs are read back and
compared with what was written. Git is given the files' bytes on its standard input, never asked to read the working
files, which in the Drive checkout it can read stale.

Usage, from anywhere:
    python commit_save_progress.py <repository root> <message file>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edit_save_progress as code_edit  # noqa: E402
import edit_save_progress_notes as notes_edit  # noqa: E402

INDEX = "notes/framework/scripts_archive/README.md"
SCRIPTS = ["notes/framework/scripts_archive/panel_screenshot/edit_save_progress.py",
           "notes/framework/scripts_archive/panel_screenshot/edit_save_progress_notes.py",
           "notes/framework/scripts_archive/panel_screenshot/commit_save_progress.py"]
ANCHOR = "| `panel_screenshot/record_section170_11.py` |"
ROWS = r"""| `panel_screenshot/edit_save_progress.py` | The picture menu's indicator as the user chose (170.11, case B, the bar after about 300 ms; 170.12): in `capture.js` the line, every item disabled, `aria-busy`, the progress bar after `PROGRESS_DELAY_MS` and the outcome only for the picture still shown; in `style.css` the bar's row kept and the waiting cursor; in `capture_check.py` five checks with the browser's PNG encoder slowed in the page. Each replaced text found once in HEAD's file, written with the working file's line endings. Arguments: the repository's root, `--check` to compare only. | Historical |
| `panel_screenshot/edit_save_progress_notes.py` | The indicator's notes: the manual's Chapter 5 (a paragraph after the right-click's), the source map's row `sec:main-page-plots` (P170.12), interfaces.md Section 9.15 (the menu while an item works), 170.11's status and 170.12, the choice as built with its checks. Arguments: the repository's root, `--check` to compare only. | Historical |
| `panel_screenshot/commit_save_progress.py` | The commit of those two edits: HEAD's files with their hunks alone, rebuilt by their `expected()` and compared with the working files (CRLF taken as LF), the index's three rows and the three scripts, through a temporary index; main moved only if still at the HEAD read, the shared index's entries set to the new blobs and the committed blobs read back. Arguments: the repository's root and the message file. | Historical |
"""


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def index_with_rows(root):
    lines = git(root, "show", "HEAD:" + INDEX).decode("utf-8").split("\n")
    hits = [i for i, line in enumerate(lines) if line.startswith(ANCHOR)]
    if len(hits) != 1:
        raise SystemExit(f"the index's anchor row occurs {len(hits)} times; nothing committed")
    lines[hits[0] + 1:hits[0] + 1] = ROWS.rstrip("\n").split("\n")
    return "\n".join(lines).encode("utf-8")


def main():
    root = Path(sys.argv[1]).resolve()
    message = Path(sys.argv[2]).read_bytes()
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing committed")
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    contents = {}
    for edit in (code_edit, notes_edit):
        for path, text in edit.expected(root).items():
            data = text.encode("utf-8")
            if (root / path).read_bytes().replace(b"\r\n", b"\n") != data:
                raise SystemExit(f"{path}: the working file is not HEAD's text with the edits; nothing committed")
            contents[path] = data
    if (root / INDEX).read_bytes() != git(root, "show", "HEAD:" + INDEX):
        raise SystemExit(f"{INDEX}: the working file differs from HEAD's; nothing committed")
    contents[INDEX] = index_with_rows(root)
    (root / INDEX).write_bytes(contents[INDEX])
    for path in SCRIPTS:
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


if __name__ == "__main__":
    main()
