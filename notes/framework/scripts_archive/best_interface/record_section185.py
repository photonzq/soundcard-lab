"""Plan Section 185, the best audio interface at start: whole interfaces ranked by what their drivers report, opened at
a rate the user can limit (the text of section185.md beside this script), appended at the end of the plan; this
folder's section appended to the scripts' index; the folder of its figures' PDFs added to .gitignore beside the other
such folders. With --commit and a message file, all three are committed on main through a temporary index together
with this folder's scripts and the five PNGs the section embeds.

The committed text of each file is HEAD's text (git show HEAD:<path>) with these hunks alone, never the working file,
which other sessions may be editing and which git can read stale in the Drive checkout. A working file is written only
when it holds HEAD's text (or the result already); when it holds other changes, the hunks are applied to it as it
stands if each anchor occurs there once, else it is left alone and said so. Every new line outside a table or a heading
is at most 120 characters. Main is moved only if it is still the HEAD read; the committed blobs are read back and the
working files written, and only then are the shared index's entries set, waiting while another git process holds the
index's lock (up to a minute for each path) and never removing a lock. Git is given the bytes on its standard input.

Usage, from anywhere:
    python record_section185.py <repository root> [--check | --write | --commit <message file>]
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
FOLDER = "notes/framework/scripts_archive/best_interface"
SCRIPTS = [f"{FOLDER}/{name}" for name in ("fig_best_rate_band.py", "fig_best_interface_designs.py",
                                            "section185.md", "record_section185.py")]
FIGURES = [f"notes/framework/figures/{name}.png" for name in (
    "framework_best_rate_band", "framework_best_apart", "framework_best_max", "framework_best_capped",
    "framework_best_offered")]
IGNORE_ANCHOR = "notes/framework/research_records/github_ci/local/\n"
IGNORE_LINE = "notes/framework/research_records/best_interface/local/\n"
ROWS = r"""
## The best audio interface at start (`best_interface/`, plan Section 185)

| Script | What it does | Output |
|---|---|---|
| `best_interface/fig_best_rate_band.py` | Where the main page's measurement band starts (Eq. 587) against the rate the input runs at, for the default spectrum's 8192 points and for 32 768 and 131 072 points, with the default window HFT144D and the band's default lower edge of 20 Hz; the rule evaluated, nothing measured. | Figure 548, `framework_best_rate_band` (PDF in `research_records/best_interface/local/`, git-ignored) |
| `best_interface/fig_best_interface_designs.py` | One flow diagram per way of Section 185, with `flow_style.py` and its layout check: each direction ranked apart, whole interfaces opened at the highest rate both directions accept, whole interfaces up to the user's rate limit, and the system's default kept with the best interface offered in the Settings dialog. Arguments: figure names, all without. | Figures 549 to 552, `framework_best_apart`, `_max`, `_capped`, `_offered` (PDFs in `research_records/best_interface/local/`, git-ignored) |
| `best_interface/section185.md` | The text of plan Section 185, as `record_section185.py` puts it into the plan. | Historical |
| `best_interface/record_section185.py` | Section 185 appended to the plan, this section of the index and the PDF folder in `.gitignore`, committed on main through a temporary index with this folder's scripts and the five PNGs; the shared index's entries set last, waiting for its lock. Arguments: the repository's root, `--check`, `--write` or `--commit` and the message file. | Historical |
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
    text = (root / FOLDER / "section185.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("## 185. "):
        raise SystemExit("section185.md does not start with its heading")
    if long_lines(text):
        raise SystemExit(f"section185.md: lines over 120 characters: {long_lines(text)}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        if "\n## 185. " in text or "\n## 184. " not in text:
            return None
        return text.rstrip("\n") + "\n\n" + section(root) + "\n"
    if path == IGNORE:
        if text.count(IGNORE_ANCHOR) != 1 or IGNORE_LINE in text:
            return None
        return text.replace(IGNORE_ANCHOR, IGNORE_ANCHOR + IGNORE_LINE)
    if "(`best_interface/`, plan Section 185)" in text:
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


def commit(root, message_file):
    message = Path(message_file).read_bytes()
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
    for path, text in new_texts.items():
        if "--write" in sys.argv[2:]:
            print(f"{path}: {write_working(root, path, text, old_texts[path])}")
        else:
            added = text.count("\n") - old_texts[path].count("\n")
            print(f"{path}: HEAD's text with the hunk, {added} lines added")


if __name__ == "__main__":
    main()
