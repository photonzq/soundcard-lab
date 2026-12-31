"""Plan Section 180, the Time response computed four times as finely (the text of section180.md beside this script),
appended at the end of the plan; this folder's section appended to the scripts' index; the folder of its figures' PDFs
added to .gitignore beside the other such folders. With --commit and a message file, all three are committed on main
through a temporary index together with this folder's scripts and the six PNGs the section embeds.

The committed text of each file is HEAD's text (git show HEAD:<path>) with these hunks alone, never the working file,
which other sessions may be editing and which git can read stale in the Drive checkout. A working file is written only
when it holds HEAD's text (or the result already); when it holds other changes, the hunks are applied to it as it
stands if each anchor occurs there once, else it is left alone and said so. Every new line outside a table is at most
120 characters. Main is moved only if it is still the HEAD read; the shared index's entries for these paths are then
set to the new blobs, and the committed blobs are read back. Git is given the bytes on its standard input.

Usage, from anywhere:
    python record_section180.py <repository root> [--check | --write | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
FOLDER = "notes/framework/scripts_archive/time_interp"
SCRIPTS = [f"{FOLDER}/{name}" for name in ("fig_time_interp.py", "fig_time_interp_designs.py",
                                           "time_interp_numbers.py", "section180.md", "record_section180.py")]
FIGURES = [f"notes/framework/figures/{name}.png" for name in (
    "framework_time_interp", "framework_time_ifft_padded", "framework_time_impulse_gateway",
    "framework_time_impulse_sinc", "framework_time_impulse_measured", "framework_time_fit_points")]
IGNORE_ANCHOR = "notes/framework/research_records/external_mode/local/\n"
IGNORE_LINE = "notes/framework/research_records/time_interp/local/\n"
ROWS = r"""
## The Time response computed four times as finely (`time_interp/`, plan Section 180)

| Script | What it does | Output |
|---|---|---|
| `time_interp/fig_time_interp.py` | `fra_time_from_response` (`gateway/src/fra_calc.cpp`) ported step by step to Python with a factor `over` that pads the half spectrum with zeros to `over` times its length (Eq. 579), run on a stepped sine's result JSON: the spacing and points sent today and four times as finely, the check that every fourth sample of the long transform times 4 equals today's, the peak as the gateway finds it and the largest point drawn, and the figure of the impulse's onset both ways. Arguments: the result JSON (the manual's Chapter 9 example, an RC network at 192 kHz), and `--info` for the numbers alone. | Figure 524, `framework_time_interp` (PDF in `research_records/time_interp/local/`, git-ignored) |
| `time_interp/fig_time_interp_designs.py` | One flow diagram per design of Section 180, with `flow_style.py` and its layout check: the inverse transform padded with zeros (the user's design), the newest impulse padded on the gateway, interpolated by a windowed sinc in the page, or as measured, and a fit's model at more points. Arguments: figure names, all without. | Figures 525 to 529, `framework_time_*` |
| `time_interp/time_interp_numbers.py` | Table 412: the window's samples, the stride, the points sent and their spacing today and four times as finely for the rates and Spans of the table, a fit's spacing at 1000 and 4000 points, every Span choice read from `fra.html` at 48 kHz, and with a result JSON the reply's two arrays in bytes, each number in its shortest exact form. Arguments: the repository's root, and a result JSON. | Printed |
| `time_interp/section180.md` | The text of plan Section 180, as `record_section180.py` puts it into the plan. | Historical |
| `time_interp/record_section180.py` | Section 180 appended to the plan, this section of the index, and the PDF folder in `.gitignore`, committed on main through a temporary index with this folder's scripts and the six PNGs. Arguments: the repository's root, `--check`, `--write` or `--commit` and the message file. | Historical |
"""


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def section(root):
    text = (root / FOLDER / "section180.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("## 180. "):
        raise SystemExit("section180.md does not start with its heading")
    long = [line for line in text.split("\n") if not line.startswith(("|", "#")) and len(line) > 120]
    if long:
        raise SystemExit(f"section180.md: lines over 120 characters: {long}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        if "\n## 180. " in text:
            return None
        return text.rstrip("\n") + "\n\n" + section(root) + "\n"
    if path == IGNORE:
        if text.count(IGNORE_ANCHOR) != 1 or IGNORE_LINE in text:
            return None
        return text.replace(IGNORE_ANCHOR, IGNORE_ANCHOR + IGNORE_LINE)
    if "(`time_interp/`, plan Section 180)" in text:
        return None
    long = [line for line in ROWS.split("\n") if not line.startswith("|") and len(line) > 120]
    if long:
        raise SystemExit(f"index rows: lines over 120 characters: {long}")
    return text.rstrip("\n") + "\n" + ROWS


def expected(root):
    """HEAD's text of the plan, the index and .gitignore with the hunks, by path, and HEAD's own text."""
    out, old = {}, {}
    for path in (PLAN, INDEX, IGNORE):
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
    for path in (PLAN, INDEX, IGNORE):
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
