"""Plan Section 38.13, the clean rebuild of the Windows package and its comparison with the installed one, inserted
before "## 39." (the text of section38_13.md beside this script), and this folder's section appended to the scripts'
index; with --commit and a message file, both committed on main through a temporary index together with this folder's
scripts.

The committed text of each file is HEAD's text (git show HEAD:<path>) with these hunks alone, never the working file,
which other sessions may be editing and which git can read stale in the Drive checkout. A working file is written only
when it holds HEAD's text (or the result already); when it holds other changes, the hunks are applied to it as it
stands if each anchor occurs there once, else it is left alone and said so. Every new line outside a table is at most
120 characters. Main is moved only if it is still the HEAD read; the shared index's entries for these paths are then
set to the new blobs, and the committed blobs are read back. Git is given the bytes on its standard input.

Usage, from anywhere:
    python record_section38_13.py <repository root> [--check | --write | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
FOLDER = "notes/framework/scripts_archive/clean_rebuild"
SCRIPTS = [f"{FOLDER}/clean_package_windows.ps1", f"{FOLDER}/compare_package_zips.py", f"{FOLDER}/inline_runs.py",
           f"{FOLDER}/record_section38_13.py", f"{FOLDER}/section38_13.md"]
ANCHOR = "\n## 39. Radio reception below about 100 kHz, an idea for later\n"
ROWS = r"""
## A clean rebuild of the Windows package (`clean_rebuild/`, plan Section 38.13)

| Script | What it does | Output |
|---|---|---|
| `clean_rebuild/clean_package_windows.ps1` | A commit's Windows package built from nothing in a build folder of its own (`%USERPROFILE%\soundcard-package-build\windows-clean-<hash>`), not the shared one: the export and the version as `multitone_presets/refresh_package_windows.ps1` makes them, the preset `package-windows` configured there with `-B`, built and packed by CPack at BelowNormal priority; the zip copied into `%USERPROFILE%\soundcard-build` with `-clean` in its name and unpacked as `soundcardlab-new` beside the installed package, which it leaves alone. Arguments: `-Repo` the repository's root, `-Commit` the commit. | The zip, `soundcardlab-new` and `package-build-log-<hash>-clean.txt` in `%USERPROFILE%\soundcard-build` |
| `clean_rebuild/compare_package_zips.py` | Two Windows packages, each a zip or an unpacked folder, compared entry by entry: size and CRC-32, and for a program or library that differs, where its bytes differ and whether only in the fields a link fills anew (the time stamps, the check sum, the CodeView GUID and age, at the offsets of the PE format specification). Arguments: the two packages. Exit code 0 when they are the same apart from those fields. | Printed |
| `clean_rebuild/inline_runs.py` | The three short runs made inline during the clean rebuild, as they ran: the package presets read from `CMakePresets.json` at a commit (`presets`), a package zip's files counted by top folder (`folders`), and whether the working plan and this index hold HEAD's text (`working`, from the repository's root). Arguments: `presets` with the repository's root and the commit, `folders` with the zip, or `working`. | Printed |
| `clean_rebuild/record_section38_13.py` | Section 38.13 (`section38_13.md`, the clean rebuild and the comparison) inserted before "## 39." and this section of the index, committed on main through a temporary index with this folder's scripts. Arguments: the repository's root, `--check`, `--write` or `--commit` and the message file. | Historical |
| `clean_rebuild/section38_13.md` | The text of Section 38.13, as `record_section38_13.py` puts it into the plan. | Historical |
"""


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def section(root):
    text = (root / FOLDER / "section38_13.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("### 38.13 "):
        raise SystemExit("section38_13.md does not start with its heading")
    long = [line for line in text.split("\n")[1:] if not line.startswith("|") and len(line) > 120]
    if long:
        raise SystemExit(f"section38_13.md: lines over 120 characters: {long}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        if text.count(ANCHOR) != 1 or "\n### 38.13 " in text:
            return None
        return text.replace(ANCHOR, "\n" + section(root) + "\n" + ANCHOR)
    if "(`clean_rebuild/`, plan Section 38.13)" in text:
        return None
    long = [line for line in ROWS.split("\n") if not line.startswith("|") and len(line) > 120]
    if long:
        raise SystemExit(f"index rows: lines over 120 characters: {long}")
    return text.rstrip("\n") + "\n" + ROWS


def expected(root):
    """HEAD's text of the plan and of the index with the hunks, by path, and HEAD's own text."""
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
