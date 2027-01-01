"""A paragraph of plan Section 38.13 (the text of section38_13_held.md beside this script): the first refresh with the
new swap of refresh_package_windows.ps1, refused while an Explorer window held the installed folder and finished by hand
once it closed. It goes at the end of 38.13, before the heading of Section 39, with no numbered item; two rows go at the
end of this folder's section of the scripts' index. With --commit and a message file, both are committed on main through
a temporary index together with this paragraph's text and this script.

The committed text of each file is HEAD's text (git show HEAD:<path>) with these hunks alone, never the working file,
which other sessions may be editing and which git can read stale in the Drive checkout. A working file is written only
when it holds HEAD's text (or the result already); when it holds other changes, the hunks are applied to it as it
stands if each anchor occurs there once, else it is left alone and said so. Every new line outside a table is at most
120 characters. Main is moved only if it is still the HEAD read; the shared index's entries for these paths are then
set to the new blobs, and the committed blobs are read back. Git is given the bytes on its standard input.

Usage, from anywhere:
    python record_section38_13_held.py <repository root> [--check | --write | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
FOLDER = "notes/framework/scripts_archive/multitone_presets"
SCRIPTS = [f"{FOLDER}/{name}" for name in ("section38_13_held.md", "record_section38_13_held.py")]
PLAN_ANCHOR = "\n## 39. "
INDEX_ANCHOR = "| `multitone_presets/section38_13_swap.md` |"
ROWS = [
    "| `multitone_presets/section38_13_held.md` | A paragraph of plan Section 38.13, the first refresh with the new swap: "
    "refused while an Explorer window held the installed folder, finished by hand once it closed, the installed folder "
    "then identical to the zip, as `record_section38_13_held.py` puts it into the plan. | Historical |",
    "| `multitone_presets/record_section38_13_held.py` | That paragraph put at the end of Section 38.13 and these two rows "
    "added to the index, committed on main through a temporary index. Arguments: the repository's root, `--check`, "
    "`--write` or `--commit` and the message file. | Historical |",
]


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def paragraph(root):
    text = (root / FOLDER / "section38_13_held.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    long = [line for line in text.split("\n") if len(line) > 120]
    if long:
        raise SystemExit(f"section38_13_held.md: lines over 120 characters: {long}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        body = paragraph(root)
        if text.count(PLAN_ANCHOR) != 1 or body.split("\n")[0] in text:
            return None
        at = text.index(PLAN_ANCHOR)
        return text[:at].rstrip("\n") + "\n\n" + body + "\n" + text[at:]
    lines = text.split("\n")
    hits = [i for i, line in enumerate(lines) if line.startswith(INDEX_ANCHOR)]
    if len(hits) != 1 or any(r in lines for r in ROWS):
        return None
    return "\n".join(lines[:hits[0] + 1] + ROWS + lines[hits[0] + 1:])


def expected(root):
    """HEAD's text of the plan and the index with the hunks, by path, and HEAD's own text."""
    out, old = {}, {}
    for path in (PLAN, INDEX):
        old[path] = git(root, "show", "HEAD:" + path).decode("utf-8")
        new = with_hunks(old[path], path, root)
        if new is None:
            raise SystemExit(f"{path}: HEAD's text has no single anchor, or holds the hunk already")
        out[path] = new
    return out, old


def write_working(root, path, new, old):
    """Writes the hunk into the working file as it stands, with its line endings; returns what was done."""
    target = root / path
    raw = target.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text == new:
        return "holds the result already"
    if text == old:
        result = new
    else:
        result = with_hunks(text, path, root)
        if result is None:
            return "LEFT ALONE: it holds other changes and the anchor is not there once"
    target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
    return "written" if text == old else "written, keeping the other changes it held"


def commit(root, message_file):
    message = Path(message_file).read_bytes()
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing committed")
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    new_texts, old_texts = expected(root)
    contents = {path: text.encode("utf-8") for path, text in new_texts.items()}
    for path in SCRIPTS:
        contents[path] = (root / path).read_bytes().replace(b"\r\n", b"\n")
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
    for path in (PLAN, INDEX):
        print(f"{path} (working file): {write_working(root, path, new_texts[path], old_texts[path])}")
    print(f"main {head[:8]} -> {new[:8]}")


def main():
    root = Path(sys.argv[1]).resolve()
    if "--commit" in sys.argv[2:]:
        commit(root, sys.argv[sys.argv.index("--commit") + 1])
        return
    new_texts, old_texts = expected(root)
    for path, text in new_texts.items():
        if "--write" in sys.argv[2:]:
            print(f"{path}: {write_working(root, path, text, old_texts[path])}")
        else:
            added = text.count("\n") - old_texts[path].count("\n")
            print(f"{path}: HEAD's text with the hunk, {added} lines added")


if __name__ == "__main__":
    main()
