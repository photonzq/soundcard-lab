"""Plan Section 186, a page that a browser throttles, freezes or unloads, the host's saving that goes on, the pause of a
hidden page's rows, the marks of a gap in the spectrogram's rows and the ways to keep a page active (the text of
section186.md beside this script), appended at the end of the plan; this folder's section appended to the scripts'
index; the folder of its figures' PDFs added to .gitignore beside the other such folders. With --commit and a message
file, all three are committed on main through a temporary index together with this folder's scripts, the research
record in research_records/hidden_pages/ and the ten PNGs the section embeds.

The committed text of each file is HEAD's text (git show HEAD:<path>) with these hunks alone, never the working file,
which other sessions may be editing and which git can read stale in the Drive checkout. A working file is written only
when it holds HEAD's text (or the result already); when it holds other changes, the hunks are applied to it as it
stands if each anchor occurs there once, else it is left alone and said so. Every new line outside a table or a heading
is at most 120 characters. Main is moved only if it is still the HEAD read; the committed blobs are read back and the
working files written, and only then are the shared index's entries set, waiting while another git process holds the
index's lock (up to a minute for each path) and never removing a lock. Git is given the bytes on its standard input.

Usage, from anywhere:
    python record_section186.py <repository root> [--check | --write | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
FOLDER = "notes/framework/scripts_archive/hidden_pages"
SCRIPTS = [f"{FOLDER}/{name}" for name in ("fig_hidden_pages.py", "section186.md", "record_section186.py")]
RECORDS = ["notes/framework/research_records/hidden_pages/browser_background_behaviour.md"]
FIGURES = [f"notes/framework/figures/{name}.png" for name in (
    "framework_hidden_pages", "framework_hidden_no_rows", "framework_gap_as_now", "framework_gap_flag_new",
    "framework_gap_times", "framework_gap_real_time", "framework_gap_sent_again", "framework_keep_documented",
    "framework_keep_screen_on", "framework_keep_background")]
IGNORE_ANCHOR = "notes/framework/research_records/best_interface/local/\n"
IGNORE_LINE = "notes/framework/research_records/hidden_pages/local/\n"
ROWS = r"""
## Pages a browser throttles, freezes or unloads (`hidden_pages/`, plan Section 186)

| Script | What it does | Output |
|---|---|---|
| `hidden_pages/fig_hidden_pages.py` | One flow diagram per way of Section 186, with `flow_style.py` and its layout check: the path from the gateway's main loop to the host's files and, through one send queue for each page, to the pages (also the way H1); the main page's rows paused while hidden (H2); the marks of a gap in the spectrogram's rows, as now, a flag after every pause, the rows' times read by the page, the time axis in real time, and the missing rows sent again (G1 to G5); and the ways to keep a page active, as now with the browsers' own means written down, a switch that keeps the screen on, and a switch that keeps a page running in the background (W1 to W3). Arguments: figure names, all without. | Figures 553 to 562, `framework_hidden_pages`, `framework_hidden_no_rows`, `framework_gap_as_now`, `_flag_new`, `_times`, `_real_time`, `_sent_again`, `framework_keep_documented`, `_screen_on`, `_background` (PDFs in `research_records/hidden_pages/local/`, git-ignored) |
| `hidden_pages/section186.md` | The text of plan Section 186, as `record_section186.py` puts it into the plan; its sources on the browsers are in `research_records/hidden_pages/browser_background_behaviour.md`. | Historical |
| `hidden_pages/record_section186.py` | Section 186 appended to the plan, this section of the index and the PDF folder in `.gitignore`, committed on main through a temporary index with this folder's scripts, the research record and the ten PNGs; the shared index's entries set last, waiting for its lock. Arguments: the repository's root, `--check`, `--write` or `--commit` and the message file. | Historical |
"""


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def long_lines(text):
    return [line for line in text.split("\n") if not line.startswith(("|", "#")) and len(line) > 120]


def section(root):
    text = (root / FOLDER / "section186.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("## 186. "):
        raise SystemExit("section186.md does not start with its heading")
    if long_lines(text):
        raise SystemExit(f"section186.md: lines over 120 characters: {long_lines(text)}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        if "\n## 186. " in text or "\n## 185. " not in text:
            return None
        return text.rstrip("\n") + "\n\n" + section(root) + "\n"
    if path == IGNORE:
        if text.count(IGNORE_ANCHOR) != 1 or IGNORE_LINE in text:
            return None
        return text.replace(IGNORE_ANCHOR, IGNORE_ANCHOR + IGNORE_LINE)
    if "(`hidden_pages/`, plan Section 186)" in text:
        return None
    if long_lines(ROWS):
        raise SystemExit(f"index rows: lines over 120 characters: {long_lines(ROWS)}")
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


def set_shared_index(root, blobs):
    """The shared index's entries set to the blobs, waiting while another git process holds its lock."""
    for path, blob in blobs.items():
        for _ in range(60):
            done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "update-index", "--add",
                                   "--cacheinfo", f"100644,{blob},{path}"], capture_output=True)
            if done.returncode == 0:
                break
            if b"index.lock" not in done.stderr:
                raise SystemExit(f"update-index {path}: {done.stderr.decode('utf-8', 'replace')}")
            time.sleep(1.0)
        else:
            return f"the index stayed locked for a minute at {path}; set the rest later with git reset -q -- <paths>"
    return f"the shared index's entries for the {len(blobs)} paths are the commit's blobs"


def new_files(root):
    """This change's own files by path: the scripts and the record as text with LF line ends, the PNGs as bytes."""
    contents = {}
    for path in SCRIPTS + RECORDS:
        if subprocess.run(["git", "-C", str(root), "cat-file", "-e", f"HEAD:{path}"],
                          capture_output=True).returncode == 0:
            raise SystemExit(f"{path} is in HEAD already: nothing committed")
        contents[path] = (root / path).read_bytes().replace(b"\r\n", b"\n")
    for path in FIGURES:
        data = (root / path).read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise SystemExit(f"{path} is not a PNG as read: nothing committed")
        contents[path] = data  # a PNG as its bytes
    return contents


def commit(root, message_file):
    message = Path(message_file).read_bytes()
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    new_texts, old_texts = expected(root)
    contents = {path: text.encode("utf-8") for path, text in new_texts.items()}
    contents.update(new_files(root))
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
    for path, data in contents.items():
        same = git(root, "show", f"{new}:{path}") == data
        print(f"{path}: {'committed as written' if same else 'DIFFERS in the commit'}")
    for path in (PLAN, INDEX, IGNORE):
        print(f"{path} (working file): {write_working(root, path, new_texts[path], old_texts[path])}")
    print(f"main {head[:8]} -> {new[:8]}")
    print(set_shared_index(root, blobs))


def main():
    root = Path(sys.argv[1]).resolve()
    if "--commit" in sys.argv[2:]:
        commit(root, sys.argv[sys.argv.index("--commit") + 1])
        return
    new_texts, old_texts = expected(root)
    files = new_files(root)
    for path, text in new_texts.items():
        if "--write" in sys.argv[2:]:
            print(f"{path}: {write_working(root, path, text, old_texts[path])}")
        else:
            added = text.count("\n") - old_texts[path].count("\n")
            print(f"{path}: HEAD's text with the hunk, {added} lines added")
    print(f"{len(files)} new files ready: {', '.join(Path(p).name for p in files)}")


if __name__ == "__main__":
    main()
