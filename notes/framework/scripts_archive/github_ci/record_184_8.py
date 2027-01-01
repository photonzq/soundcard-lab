"""Plan 184.8, running the workflows and what GitHub Free allows on a private repository, current as of 1 January 2027
(the text of section184_8.md beside this script), put at the end of Section 184 (before "## 185." if that section
exists by then), and its rows added to the scripts' index after the last of Section 184's. With --commit and a message
file, both are committed on main through a temporary index together with this subsection's scripts, the research
record research_records/github_ci/runner_facts.md (now with the pages of 184.8) and the PNG of Figure 547.

The committed text of each shared file is HEAD's text (git show HEAD:<path>) with these hunks alone, never the working
file, which other sessions may be editing and which git can read stale in the Drive checkout. A working file is written
only when it holds HEAD's text (or the result already); when it holds other changes, the hunks are applied to it as it
stands if each anchor occurs there once, else it is left alone and said so. Every new line outside a table or a heading
is at most 120 characters. Main is moved only if it is still the HEAD read; the committed blobs are read back and the
working files written, and only then are the shared index's entries set, waiting while another git process holds the
index's lock (up to a minute for each path) and never removing a lock.

Usage, from anywhere:
    python record_184_8.py <repository root> [--check | --write | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
FOLDER = "notes/framework/scripts_archive/github_ci"
FILES = [f"{FOLDER}/{name}" for name in ("fig_ci_private_runs.py", "section184_8.md", "record_184_8.py")] + [
    "notes/framework/research_records/github_ci/runner_facts.md"]
FIGURES = ["notes/framework/figures/framework_ci_private_runs.png"]
ROW_AFTER = "| `github_ci/fix_184_7_keystore.py` |"
ROWS = [
    "| `github_ci/fig_ci_private_runs.py` | The runs of the packages' workflow that GitHub Free's monthly compute pays "
    "for on a private repository (Eq. 586), against the Windows job's minutes, for three estimates of the Linux and "
    "Android jobs' minutes; GitHub's rates as read on 1 January 2027. | Figure 547, `framework_ci_private_runs` (PDF "
    "in `research_records/github_ci/local/`, git-ignored) |",
    "| `github_ci/section184_8.md` | The text of plan 184.8, as `record_184_8.py` puts it into the plan. "
    "| Historical |",
    "| `github_ci/record_184_8.py` | 184.8 put at the end of Section 184 and these rows, committed on main through a "
    "temporary index with this subsection's scripts, the research record `runner_facts.md` and the PNG of Figure 547; "
    "the shared index's entries set last, waiting for its lock. Arguments: the repository's root, `--check`, "
    "`--write` or `--commit` and the message file. | Historical |",
]


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def long_lines(text):
    return [line for line in text.split("\n") if not line.startswith(("|", "#")) and len(line) > 120]


def subsection(root):
    text = (root / FOLDER / "section184_8.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("### 184.8 "):
        raise SystemExit("section184_8.md does not start with its heading")
    if long_lines(text):
        raise SystemExit(f"section184_8.md: lines over 120 characters: {long_lines(text)}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        if "\n### 184.8 " in text or "\n### 184.7 " not in text:
            return None
        sub = subsection(root)
        if "\n## 185. " in text:
            head, tail = text.split("\n## 185. ", 1)
            return head.rstrip("\n") + "\n\n" + sub + "\n\n## 185. " + tail
        return text.rstrip("\n") + "\n\n" + sub + "\n"
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if line.startswith(ROW_AFTER)]
    if len(at) != 1 or any(line.startswith("| `github_ci/fig_ci_private_runs.py` |") for line in lines):
        return None
    return "\n".join(lines[:at[0] + 1] + ROWS + lines[at[0] + 1:])


def expected(root):
    out, old = {}, {}
    for path in (PLAN, INDEX):
        old[path] = git(root, "show", "HEAD:" + path).decode("utf-8")
        new = with_hunks(old[path], path, root)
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
    if text == old:
        result = new
    else:
        result = with_hunks(text, path, root)
        if result is None:
            return "LEFT ALONE: it holds other changes and the anchor is not there once"
    target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
    return "written" if text == old else "written, keeping the other changes it held"


def set_shared_index(root, blobs):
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
    for path in FILES:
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
    for path in (PLAN, INDEX):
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
