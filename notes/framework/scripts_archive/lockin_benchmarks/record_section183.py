"""Plan Section 183, the benchmarks that a comparison with commercial lock-in amplifiers needs (the text of
section183.md beside this script), appended at the end of the plan; this folder's section appended to the scripts'
index; and the folder of its figure's PDF added to .gitignore beside the other such folders. With --commit and a
message file, the three are committed on main through a temporary index together with this folder's scripts and the
PNG the section embeds.

The committed text of each of the three files is HEAD's text (git show HEAD:<path>) with this script's hunk alone,
never the working file, which other sessions may be editing and which git can read stale in the Drive checkout. A
working file is written only when it holds HEAD's text (or the result already); when it holds other changes, the hunk is
applied to it as it stands if its anchor occurs there once, else it is left alone and said so. Every new line outside a
table or a heading is at most 120 characters. Main is moved only if it is still the HEAD read; the shared index's
entries for these paths are then set to the new blobs, and the committed blobs are read back. Git is given the bytes
on its standard input. This is record_section182.py's procedure (xspec_simd/) with this section's files.

Usage, from anywhere:
    python record_section183.py <repository root> [--check | --write | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
FOLDER = "notes/framework/scripts_archive/lockin_benchmarks"
SCRIPTS = [f"{FOLDER}/{name}" for name in (
    "benchmark_numbers.py", "fig_lockin_benchmark_setups.py", "section183.md", "record_section183.py")]
FIGURES = ["notes/framework/figures/framework_lockin_benchmark_setups.png"]
IGNORE_ANCHOR = "notes/framework/research_records/xspec_simd/local/\n"
IGNORE_LINE = "notes/framework/research_records/lockin_benchmarks/local/\n"
ROWS = r"""
## The benchmarks against commercial lock-in amplifiers (`lockin_benchmarks/`, plan Section 183)

| Script | What it does | Output |
|---|---|---|
| `lockin_benchmarks/benchmark_numbers.py` | The numbers of Section 183: the dynamic reserve that noise alone leaves (Eq. 584), the phase's rms from noise alone at the sheets' setting (Eq. 585), the noise in volts per volt of full scale and the range in 1 Hz (Eq. 583), and the unit changes that put the benchmark instruments' figures beside the measured ones, each input cited to `notes/lockin_performance.md`, `gain_stability.md` or a benchmark's manual, each result checked a second way. No arguments. | Printed; Tables 418 and 419, Eqs. 583 to 585 |
| `lockin_benchmarks/fig_lockin_benchmark_setups.py` | The two bench setups with `flow_style.py` and its layout check: a calibrated source with a voltmeter and a termination, and two tones summed into an input for the reserve. | Figure 541, `framework_lockin_benchmark_setups.png` (PDF in the git-ignored `research_records/lockin_benchmarks/local/`) |
| `lockin_benchmarks/section183.md` | The text of plan Section 183, as `record_section183.py` puts it into the plan. | Historical |
| `lockin_benchmarks/record_section183.py` | Section 183 appended to the plan, this section of the index and the PDF folder in `.gitignore`, committed on main through a temporary index from HEAD's text with these hunks alone. Arguments: the repository's root and `--check`, `--write` or `--commit` with a message file. | Historical |
"""


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "-C", str(root), *args], input=data, capture_output=True, env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def long_lines(text):
    return [line for line in text.split("\n") if not line.startswith(("|", "#")) and len(line) > 120]


def section(root):
    text = (root / FOLDER / "section183.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("## 183. "):
        raise SystemExit("section183.md does not start with its heading")
    if long_lines(text):
        raise SystemExit(f"section183.md: lines over 120 characters: {long_lines(text)}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        if "\n## 183. " in text or "\n## 182. " not in text:
            return None
        return text.rstrip("\n") + "\n\n" + section(root) + "\n"
    if path == IGNORE:
        if text.count(IGNORE_ANCHOR) != 1 or IGNORE_LINE in text:
            return None
        return text.replace(IGNORE_ANCHOR, IGNORE_ANCHOR + IGNORE_LINE)
    if "(`lockin_benchmarks/`, plan Section 183)" in text:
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
        data = (root / path).read_bytes().replace(b"\r\n", b"\n")
        if b"\0" in data:
            raise SystemExit(f"{path}: NUL bytes, a stale read; nothing committed")
        contents[path] = data
    for path in FIGURES:
        data = (root / path).read_bytes()  # a PNG as its bytes
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise SystemExit(f"{path}: not a PNG, a stale read; nothing committed")
        contents[path] = data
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
    done = subprocess.run(["git", "-C", str(root), "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("shared index:", "set for these paths" if done.returncode == 0
          else "NOT set: " + done.stderr.decode("utf-8", "replace").strip())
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
