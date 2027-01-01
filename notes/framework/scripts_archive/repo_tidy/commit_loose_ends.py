"""Loose ends left in the shared checkout, committed at the user's word ("if there is any uncommitted work, let's wrap
them up and commit as well, first"), on main through a temporary index:
- the one-off `civetweb_nocaching_guards.py`, written for plan Section 168 but left uncommitted in `instances/`,
  archived with Section 168's scripts as `civetweb_minimal/civetweb_nocaching_guards.py` (its bytes as they stand, CR LF
  made LF), with a row at the end of that section of the scripts' index; the untracked copy in `instances/` is removed
  afterwards;
- `.gitignore`'s line for `research_records/help_texts/local/`, the PDF folder of plan Section 179's figure, whose line
  had not been added, so that the figure's PDF stays out of git as the other sections' do;
- this script's own row, in a section of its own at the end of the index.
The committed text of the index and of `.gitignore` is HEAD's text with these hunks alone, never the working file; the
working files are written afterwards only where they hold HEAD's text (or the result already). Main is moved only if it
is still the HEAD read, the shared index's entries are then set to the new blobs, and the committed blobs are read back.

Usage:  python commit_loose_ends.py <repository root> [--check | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

INDEX = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
OLD = "notes/framework/scripts_archive/instances/civetweb_nocaching_guards.py"
NEW = "notes/framework/scripts_archive/civetweb_minimal/civetweb_nocaching_guards.py"
SELF = "notes/framework/scripts_archive/repo_tidy/commit_loose_ends.py"
IGNORE_ANCHOR = "notes/framework/research_records/decay_gl/local/\n"
IGNORE_LINE = "notes/framework/research_records/help_texts/local/\n"
ROW_ANCHOR = "| `civetweb_minimal/commit_civetweb_results.py` |"
ROW = ("| `civetweb_minimal/civetweb_nocaching_guards.py` | One-off: for every line of CivetWeb's `civetweb.c` that "
       "tests `NO_CACHING`, the preprocessor conditions around it, to see which of `NO_CACHING`'s effects remain once "
       "`NO_FILES` and `NO_FILESYSTEMS` are defined (plan Section 168). Written then and left uncommitted in "
       "`instances/`; archived here by `repo_tidy/commit_loose_ends.py`. Argument: the path of `civetweb.c`. "
       "| Printed |")
SECTION = ("\n## Loose ends committed at the user's word (`repo_tidy/`)\n\n"
           "| Script | What it does | Output |\n|---|---|---|\n"
           "| `repo_tidy/commit_loose_ends.py` | The loose ends of the shared checkout committed through a temporary "
           "index: Section 168's one-off `civetweb_nocaching_guards.py` archived in `civetweb_minimal/` with its row, "
           "and `.gitignore`'s line for `research_records/help_texts/local/`. Arguments: the repository's root, "
           "`--check` or `--commit` and the message file. | Historical |\n")


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def with_hunks(text, path):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == IGNORE:
        if text.count(IGNORE_ANCHOR) != 1 or IGNORE_LINE in text:
            return None
        return text.replace(IGNORE_ANCHOR, IGNORE_ANCHOR + IGNORE_LINE)
    lines = text.split("\n")
    hits = [i for i, line in enumerate(lines) if line.startswith(ROW_ANCHOR)]
    if len(hits) != 1 or ROW in lines or "(`repo_tidy/`)" in text:
        return None
    lines = lines[:hits[0] + 1] + [ROW] + lines[hits[0] + 1:]
    return "\n".join(lines).rstrip("\n") + "\n" + SECTION


def expected(root):
    out, old = {}, {}
    for path in (INDEX, IGNORE):
        old[path] = git(root, "show", "HEAD:" + path).decode("utf-8")
        new = with_hunks(old[path], path)
        if new is None:
            raise SystemExit(f"{path}: HEAD's text has no single anchor, or holds the hunk already")
        out[path] = new
    return out, old


def write_working(root, path, new, old):
    target = root / path
    raw = target.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text == new:
        return "holds the result already"
    if text != old:
        return "LEFT ALONE: it holds other changes"
    target.write_bytes((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    return "written"


def main():
    root = Path(sys.argv[1]).resolve()
    new_texts, old_texts = expected(root)
    if not (root / OLD).exists() and not (root / NEW).exists():
        raise SystemExit(f"{OLD} is not there")
    if "--commit" not in sys.argv[2:]:
        for path, text in new_texts.items():
            added = text.count("\n") - old_texts[path].count("\n")
            print(f"{path}: HEAD's text with the hunk, {added} lines added")
        print(f"{OLD} -> {NEW}")
        return
    message = Path(sys.argv[sys.argv.index("--commit") + 1]).read_bytes()
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing committed")
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    contents = {path: text.encode("utf-8") for path, text in new_texts.items()}
    contents[NEW] = (root / (OLD if (root / OLD).exists() else NEW)).read_bytes().replace(b"\r\n", b"\n")
    contents[SELF] = (root / SELF).read_bytes().replace(b"\r\n", b"\n")
    blobs = {p: git(root, "hash-object", "-w", "--stdin", data=d).decode().strip() for p, d in contents.items()}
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
    for path in (INDEX, IGNORE):
        print(f"{path} (working file): {write_working(root, path, new_texts[path], old_texts[path])}")
    if (root / OLD).exists():
        (root / NEW).write_bytes(contents[NEW])
        (root / OLD).unlink()
        print(f"moved {OLD} -> {NEW}")
    print(f"main {head[:8]} -> {new[:8]}")


if __name__ == "__main__":
    main()
