"""The commit of the zoom window's two fixes (plan Sections 99.19 and 99.20): HEAD's versions of the files that
edit_centre_and_release.py (the window's script and bubble, the gateway's lock-in and zoom parts, the two checks) and
edit_centre_and_release_notes.py (interfaces.md, the manual's Chapter 8 and source map, the plan) change, with their
hunks alone, rebuilt by their expected() and compared with the working files (whose CRLF, in the Drive checkout's
code, is taken as LF), HEAD's scripts' index with this work's three rows (written to the working index too), and the
three scripts as they are on disk, through a temporary index made from HEAD's tree. Main is moved only if it is still
the HEAD read here; the shared index's entries for these paths are then set to the new blobs, so that git status is
clean for them, and the committed blobs are read back and compared with what was written. Git is given the files'
bytes on its standard input, never asked to read the working files, which in the Drive checkout it can read stale.

Usage, from anywhere:
    python commit_centre_and_release.py <repository root> <message file>
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edit_centre_and_release as code_edit  # noqa: E402
import edit_centre_and_release_notes as notes_edit  # noqa: E402

INDEX = "notes/framework/scripts_archive/README.md"
SCRIPTS = ["notes/framework/scripts_archive/zoom/edit_centre_and_release.py",
           "notes/framework/scripts_archive/zoom/edit_centre_and_release_notes.py",
           "notes/framework/scripts_archive/zoom/commit_centre_and_release.py"]
ANCHOR = "| `zoom/make_record_section99_19.py` |"
ROWS = r"""| `zoom/edit_centre_and_release.py` | The zoom window's two fixes as the user chose them (99.20): the Centre (Hz) box follows a demodulator that is on, naming a tone or a PLL in the disabled box, and Start keeps that reference (`zoomspectrum.js` and its bubble); case F1, the window's lock-in messages marked `by: "zoom"`, the gateway switching off a demodulator the zoom switched on when the zoom leaves it (`lockin.cpp`, `lockin.h`, `zoom.cpp`); the page check's and `zoom_check.cpp`'s checks of both. Each replaced text found once in HEAD's file, written only over HEAD's text or this one. Arguments: the repository's root, `--check` to compare only. | Historical |
| `zoom/edit_centre_and_release_notes.py` | The notes of those fixes: interfaces.md Section 8's `lockin` row (`by`), 40.3 (the demodulators the zoom switched on) and 40.5 (the Centre from the demodulator), the manual's Chapter 8 and its source map's row, and the plan's 99.20 with the checks. Arguments: the repository's root, `--check` to compare only. | Historical |
| `zoom/commit_centre_and_release.py` | The commit of those two edits: HEAD's files with their hunks alone, rebuilt by their `expected()` and compared with the working files (CRLF taken as LF), the index's three rows and the three scripts, through a temporary index; main moved only if still at the HEAD read, the shared index's entries set to the new blobs and the committed blobs read back. Arguments: the repository's root and the message file. | Historical |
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
