"""The picture menu's scroll bar, found in use (plan Section 170.12): the menu never scrolls (overflow: hidden, its
content laid out to fit) and is 280 pixels wide; capture_check.py checks that it does not scroll; 170.12 records the
finding, read from the code without a run, and the fix; the scripts' index gains this script's row.

Each edit replaces a text found exactly once in HEAD's version of its file (git show HEAD:<path>), so that the result
is HEAD's text plus these hunks alone; written to the working file with the line endings it has there (the Drive
checkout holds the code with CRLF and the notes with LF; git stores LF). Every new line outside a table is at most
120 characters.

With --commit and a message file it then commits those files and this script through a temporary index made from
HEAD's tree. Main is moved only if it is still the HEAD read; the shared index's entries for these paths are then set
to the new blobs, and the committed blobs are read back. Git is given the bytes on its standard input and never reads
the working files, which in the Drive checkout it can read stale.

Usage, from anywhere:
    python fix_menu_scroll.py <repository root> [--check | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

STYLE = "frontend/web/style.css"
CHECK = "frontend/checks/capture_check.py"
PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
SELF = "notes/framework/scripts_archive/panel_screenshot/fix_menu_scroll.py"

EDITS = {
    STYLE: [
        (r"""    width: 260px;
    font-size: 12px;
    line-height: 16px;
}
""",
         r"""    width: 280px;
    font-size: 12px;
    line-height: 16px;
    /* never a scroll bar: the browser's popover scrolls whatever overflows it (overflow: auto), and the menu's content
       is laid out to fit, a hairline over included (framework_plan.md, Section 170.12, found in use) */
    overflow: hidden;
}
"""),
    ],
    CHECK: [
        (r"""  kept row only after 300 ms and goes with the outcome, the menu's height never changes, and a right-click meanwhile
  keeps the earlier save's outcome off the new picture's line;
""",
         r"""  kept row only after 300 ms and goes with the outcome, the menu's height never changes and it never scrolls, and a
  right-click meanwhile keeps the earlier save's outcome off the new picture's line;
"""),
        (r"""          height: Math.round(m.getBoundingClientRect().height)}; })()\"\"\"
""".replace('\\"', '"'),
         r"""          height: Math.round(m.getBoundingClientRect().height), overflow: getComputedStyle(m).overflowX,
          over: [m.scrollWidth - m.clientWidth, m.scrollHeight - m.clientHeight]}; })()\"\"\"
""".replace('\\"', '"')),
        (r"""    check("  idle: the bar hidden, its row kept, the menu not busy",
          m and m["open"] and not idle["bar"] and idle["row"] > 0 and not idle["busy"], idle)
""",
         r"""    # "over": how far the content passes the menu's box, in pixels across and down, printed to find what overflows
    check("  idle: the bar hidden, its row kept, the menu not busy and never scrolling (overflow hidden)",
          m and m["open"] and not idle["bar"] and idle["row"] > 0 and not idle["busy"] and
          idle["overflow"] == "hidden", idle)
"""),
    ],
    PLAN: [
        (r"""interfaces.md Section 9.15 describe the indicator. Nothing was tried on a weak computer.
""",
         r"""interfaces.md Section 9.15 describe the indicator. Nothing was tried on a weak computer.

**Found in use: a scroll bar in the menu.** The user saw a scroll bar appear in the menu, which looked a little too
narrow. The menu set no `overflow` of its own and so had the browser's default for a popover, `overflow: auto`, under
which anything wider or taller than its content box makes it scroll. Read from the code, nothing in it is wider than
the 246 pixels inside its 260: the buttons' labels are short, the longest being "Save to the data folder", the line
wraps anywhere and is clipped at 32 pixels, and the bar is 100 % wide, with no margin in the browser's own style for
it. The bar is the only element 170.12 added, and how the browser lays out an indeterminate bar's moving part was not
read from its source, so the cause was not pinned down; a run, which the user's rule for bugs seen in use leaves for
the user to ask for, would show which element overflows. The fix holds whatever the cause: the menu never scrolls
(`overflow: hidden`, its content being laid out to fit) and is 280 pixels wide, as the report suggests.
`capture_check.py` now checks that the menu does not scroll; it has not been run since. Status: fixed, not seen in a
browser.
"""),
    ],
}
ANCHOR = "| `panel_screenshot/commit_save_progress.py` |"
ROW = r"""| `panel_screenshot/fix_menu_scroll.py` | The picture menu's scroll bar, found in use (170.12): the menu never scrolls (`overflow: hidden`) and is 280 pixels wide, `capture_check.py` checks that it does not scroll, 170.12 records the finding read from the code and the fix, and this row; with `--commit` and a message file, the commit through a temporary index, main moved only if still at the HEAD read, the shared index's entries set and the committed blobs read back. Arguments: the repository's root, `--check` or `--commit` and the message file. | Historical |"""


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def apply(text, path):
    for old, new in EDITS[path]:
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{path}: the text to replace occurs {count} times: {old[:70]!r}")
        long = [line for line in new.split("\n") if not line.startswith("|") and len(line) > 120]
        if long:
            raise SystemExit(f"{path}: new lines over 120 characters: {long}")
        text = text.replace(old, new)
    return text


def expected(root):
    """HEAD's text of each changed file with these edits (LF), by path, the index with this script's row."""
    out = {path: apply(git(root, "show", "HEAD:" + path).decode("utf-8"), path) for path in EDITS}
    lines = git(root, "show", "HEAD:" + INDEX).decode("utf-8").split("\n")
    hits = [i for i, line in enumerate(lines) if line.startswith(ANCHOR)]
    if len(hits) != 1:
        raise SystemExit(f"the index's anchor row occurs {len(hits)} times")
    lines.insert(hits[0] + 1, ROW)
    out[INDEX] = "\n".join(lines)
    return out


def on_disk(text, target):
    """The text with the line endings the working file has (CRLF where it holds any)."""
    crlf = target.exists() and b"\r\n" in target.read_bytes()
    return (text.replace("\n", "\r\n") if crlf else text).encode("utf-8")


def commit(root, message_file):
    message = Path(message_file).read_bytes()
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing committed")
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    contents = {}
    for path, text in expected(root).items():
        data = text.encode("utf-8")
        if (root / path).read_bytes().replace(b"\r\n", b"\n") != data:
            raise SystemExit(f"{path}: the working file is not HEAD's text with the edits; nothing committed")
        contents[path] = data
    contents[SELF] = (root / SELF).read_bytes()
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
    check = "--check" in sys.argv[2:]
    for path, text in expected(root).items():
        target = root / path
        data = on_disk(text, target)
        if check:
            same = target.read_bytes() == data
            print(f"{path}: {'holds the edits' if same else 'DIFFERS from HEAD with the edits'}")
        else:
            target.write_bytes(data)
            lines = data.count(b"\n")
            print(f"{path}: written, {lines} lines")


if __name__ == "__main__":
    main()
