"""A subsection of plan Section 181 (the decay views and the shared 3D-view module) put at the end of Section 181, before
the next section's heading or at the end of the plan where 181 is the last; rows added at the end of the table of this
folder's section of the scripts' index (`decay_gl/`, plan Section 181); with --commit and a message file, both are
committed on main through a temporary index together with the other files named (this folder's scripts, PNGs).

The committed text of the plan and the index is HEAD's text (git show HEAD:<path>) with these hunks alone, never the
working file, which other sessions may be editing and which git can read stale in the Drive checkout. A working file is
written only when it holds HEAD's text (or the result already); when it holds other changes, the hunks are applied to it
as it stands if each anchor occurs there once, else it is left alone and said so. Every new line outside a table is at
most 120 characters. Main is moved only if it is still the HEAD read; the shared index's entries for these paths are
then set to the new blobs, and the committed blobs are read back. Git is given the bytes on its standard input.

Usage, from anywhere:
    python record_181_subsection.py <repository root> <subsection .md, in this folder> [--rows <rows .md>]
           [--files <path from the root> ...] [--check | --write | --commit <message file>]
The subsection starts with its heading "### 181.N ...". The rows file holds the index's table rows, one a line.
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
FOLDER = "notes/framework/scripts_archive/decay_gl"
INDEX_HEADING = "## The decay views drawn by the 3D waterfall's WebGL renderer (`decay_gl/`, plan Section 181)"


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def subsection(root, name):
    text = (root / FOLDER / name).read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    m = re.match(r"### (181\.\d+) ", text)
    if not m:
        raise SystemExit(f"{name} does not start with a heading of a subsection of 181")
    long = [line for line in text.split("\n") if not line.startswith(("|", "#")) and len(line) > 120]
    if long:
        raise SystemExit(f"{name}: lines over 120 characters: {long}")
    return text, m.group(1)


def rows_of(root, name):
    if not name:
        return []
    rows = [r for r in (root / FOLDER / name).read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n") if r]
    if not all(r.startswith("| `decay_gl/") and r.endswith("|") for r in rows):
        raise SystemExit(f"{name}: every line must be a row of the index's table for decay_gl/")
    return rows


def with_hunks(text, path, root, sub, rows):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        body, number = subsection(root, sub)
        if f"\n### {number} " in text or text.count("\n## 181. ") != 1:
            return None
        start = text.index("\n## 181. ") + 1
        nxt = re.search(r"^## \d+\. ", text[start + 1:], flags=re.M)
        end = start + 1 + nxt.start() if nxt else len(text)
        before, after = text[:end].rstrip("\n"), text[end:]
        return before + "\n\n" + body + "\n" + ("\n" + after if after else "")
    lines = text.split("\n")
    if lines.count(INDEX_HEADING) != 1 or any(r in lines for r in rows):
        return None
    i = lines.index(INDEX_HEADING) + 1
    while i < len(lines) and not lines[i].startswith("|"):
        i += 1
    while i < len(lines) and lines[i].startswith("|"):
        i += 1
    return "\n".join(lines[:i] + rows + lines[i:])


def expected(root, sub, rows):
    """HEAD's text of the plan (and the index, with rows) with the hunks, by path, and HEAD's own text."""
    out, old = {}, {}
    for path in (PLAN, INDEX) if rows else (PLAN,):
        old[path] = git(root, "show", "HEAD:" + path).decode("utf-8")
        new = with_hunks(old[path], path, root, sub, rows)
        if new is None:
            raise SystemExit(f"{path}: HEAD's text has no single anchor, or holds the hunk already")
        out[path] = new
    return out, old


def write_working(root, path, new, old, sub, rows):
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
        result = with_hunks(text, path, root, sub, rows)
        if result is None:
            return "LEFT ALONE: it holds other changes and the anchor is not there once"
    target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
    return "written" if text == old else "written, keeping the other changes it held"


def commit(root, sub, rows, files, message_file):
    message = Path(message_file).read_bytes()
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing committed")
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    new_texts, old_texts = expected(root, sub, rows)
    contents = {path: text.encode("utf-8") for path, text in new_texts.items()}
    for path in files:
        data = (root / path).read_bytes()
        contents[path] = data if path.endswith(".png") else data.replace(b"\r\n", b"\n")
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
    for path in new_texts:
        print(f"{path} (working file): "
              f"{write_working(root, path, new_texts[path], old_texts[path], sub, rows)}")
    print(f"main {head[:8]} -> {new[:8]}")


def main():
    args = sys.argv[1:]
    root, sub = Path(args[0]).resolve(), args[1]
    take = lambda flag: args[args.index(flag) + 1] if flag in args else None  # noqa: E731
    rows = rows_of(root, take("--rows"))
    files = []
    if "--files" in args:
        for a in args[args.index("--files") + 1:]:
            if a.startswith("--"):
                break
            files.append(a)
    if "--commit" in args:
        commit(root, sub, rows, files, take("--commit"))
        return
    new_texts, old_texts = expected(root, sub, rows)
    for path, text in new_texts.items():
        if "--write" in args:
            print(f"{path}: {write_working(root, path, text, old_texts[path], sub, rows)}")
        else:
            added = text.count("\n") - old_texts[path].count("\n")
            print(f"{path}: HEAD's text with the hunk, {added} lines added")


if __name__ == "__main__":
    main()
