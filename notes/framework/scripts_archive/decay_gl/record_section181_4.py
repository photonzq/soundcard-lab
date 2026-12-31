"""Plan Section 181.4, the shared 3D-view module the user chose, with the 2D drawing in it too (the text of
section181_4.md beside this script), put at the end of Section 181 (before the next section's heading, or at the end of
the plan where 181 is the last); three rows added to this folder's section of the scripts' index. With --commit and a
message file, both are committed on main through a temporary index together with this folder's new scripts and the two
PNGs the subsection embeds.

The committed text of each file is HEAD's text (git show HEAD:<path>) with these hunks alone, never the working file,
which other sessions may be editing and which git can read stale in the Drive checkout. A working file is written only
when it holds HEAD's text (or the result already); when it holds other changes, the hunks are applied to it as it
stands if each anchor occurs there once, else it is left alone and said so. Every new line outside a table is at most
120 characters. Main is moved only if it is still the HEAD read; the shared index's entries for these paths are then
set to the new blobs, and the committed blobs are read back. Git is given the bytes on its standard input.

Usage, from anywhere:
    python record_section181_4.py <repository root> [--check | --write | --commit <message file>]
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
SCRIPTS = [f"{FOLDER}/{name}" for name in ("fig_decay_gl_split.py", "section181_4.md", "record_section181_4.py")]
FIGURES = [f"notes/framework/figures/{name}.png" for name in (
    "framework_decay_gl_split_gl", "framework_decay_gl_split_both")]
INDEX_ANCHOR = "| `decay_gl/record_section181.py` |"
ROWS = r"""| `decay_gl/fig_decay_gl_split.py` | One flow diagram for each place the 2D drawing can live in the shared module of Section 181.4, with the roles and grid of `fig_decay_gl_designs.py` and `flow_style.py`'s layout check: the module drawing by WebGL alone, each page keeping its own 2D drawing, or the module drawing by WebGL or in 2D (the user's suggestion). Arguments: figure names, all without. | Figures 533 and 534, `framework_decay_gl_split_*` (PDFs in `research_records/decay_gl/local/`, git-ignored) |
| `decay_gl/section181_4.md` | The text of plan Section 181.4, as `record_section181_4.py` puts it into the plan. | Historical |
| `decay_gl/record_section181_4.py` | Section 181.4 put at the end of Section 181 and three rows of this section of the index, committed on main through a temporary index with this folder's new scripts and the two PNGs. Arguments: the repository's root, `--check`, `--write` or `--commit` and the message file. | Historical |
"""


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def subsection(root):
    text = (root / FOLDER / "section181_4.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("### 181.4 "):
        raise SystemExit("section181_4.md does not start with its heading")
    long = [line for line in text.split("\n") if not line.startswith(("|", "#")) and len(line) > 120]
    if long:
        raise SystemExit(f"section181_4.md: lines over 120 characters: {long}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        if "\n### 181.4 " in text or text.count("\n## 181. ") != 1:
            return None
        start = text.index("\n## 181. ") + 1
        nxt = re.search(r"^## \d+\. ", text[start + 1:], flags=re.M)
        end = start + 1 + nxt.start() if nxt else len(text)
        before, after = text[:end].rstrip("\n"), text[end:]
        return before + "\n\n" + subsection(root) + "\n" + ("\n" + after if after else "")
    if "| `decay_gl/section181_4.md` |" in text:
        return None
    lines = text.split("\n")
    hits = [i for i, line in enumerate(lines) if line.startswith(INDEX_ANCHOR)]
    if len(hits) != 1:
        return None
    return "\n".join(lines[:hits[0] + 1] + ROWS.rstrip("\n").split("\n") + lines[hits[0] + 1:])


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
    for path in FIGURES:
        contents[path] = (root / path).read_bytes()  # a PNG as its bytes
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
