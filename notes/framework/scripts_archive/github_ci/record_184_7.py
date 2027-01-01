"""Plan 184.7, the two GitHub workflows as drafted (the text of section184_7.md beside this script), put at the end of
Section 184 (before "## 185." if that section exists by then); the first note for a build server in BUILDING.md
pointed at the two workflows; and this draft's rows added to the scripts' index after those of Section 184. With
--commit and a message file, the three are committed on main through a temporary index together with the workflows
(.github/workflows/packages.yml and checks.yml) and this draft's scripts.

The committed text of each shared file is HEAD's text (git show HEAD:<path>) with these hunks alone, never the working
file, which other sessions may be editing and which git can read stale in the Drive checkout. A working file is written
only when it holds HEAD's text (or the result already); when it holds other changes, the hunks are applied to it as it
stands if each anchor occurs there once, else it is left alone and said so. Every new line outside a table or a heading
is at most 120 characters. Main is moved only if it is still the HEAD read; the committed blobs are read back and the
working files written, and only then are the shared index's entries set, waiting while another git process holds the
index's lock (up to a minute for each path) and never removing a lock.

Usage, from anywhere:
    python record_184_7.py <repository root> [--check | --write | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
BUILDING = "BUILDING.md"
INDEX = "notes/framework/scripts_archive/README.md"
FOLDER = "notes/framework/scripts_archive/github_ci"
FILES = [".github/workflows/packages.yml", ".github/workflows/checks.yml"] + [
    f"{FOLDER}/{name}" for name in ("lint_workflows.py", "section184_7.md", "record_184_7.py")]
BUILDING_OLD = (
    "- A workflow can build both packages on every tagged commit, run the checks that need no sound card on both "
    "systems,\n  and attach the two archives to a release (framework_plan.md, Section 38.7). Hosted build computers "
    "have no audio\n  device, so the live checks and the package checks stay manual.\n")
BUILDING_NEW = (
    "- Two workflows do this on GitHub's hosted runners, each started by hand from the repository's Actions page\n"
    "  (framework_plan.md, Section 184.7). `.github/workflows/packages.yml` builds the Windows zip, the Linux archive "
    "and,\n  with the signing key in the repository's secret `ANDROID_KEYSTORE_B64`, the Android APK, with the "
    "scripts below,\n  and publishes them as a release when given a tag; `.github/workflows/checks.yml` runs "
    "`build.ps1 -RunChecks` and\n  `./build.sh --run-checks`. Hosted build computers have no audio device, so the "
    "live checks and the package checks\n  stay manual.\n")
ROW_AFTER = "| `github_ci/record_section184.py` |"
ROWS = [
    "| `github_ci/lint_workflows.py` | Static checks of `.github/workflows/*.yml`, which only GitHub's runners can "
    "run: each parses, starts by hand only, reads the contents alone by default, names a runner, a time limit and "
    "every step, takes each action at the checked major version, reaches its scripts' inputs and secret through the "
    "environment only, and names the shell of every script step on Windows; in `packages.yml` only the release job "
    "may write, after every package job. Argument: the repository's root. | Section 184.7 |",
    "| `github_ci/section184_7.md` | The text of plan 184.7, as `record_184_7.py` puts it into the plan. "
    "| Historical |",
    "| `github_ci/record_184_7.py` | 184.7 put at the end of Section 184, `BUILDING.md`'s first note for a build "
    "server pointed at the workflows, and these rows, committed on main through a temporary index with the two "
    "workflows and this draft's scripts; the shared index's entries set last, waiting for its lock. Arguments: the "
    "repository's "
    "root, `--check`, `--write` or `--commit` and the message file. | Historical |",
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
    text = (root / FOLDER / "section184_7.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("### 184.7 "):
        raise SystemExit("section184_7.md does not start with its heading")
    if long_lines(text):
        raise SystemExit(f"section184_7.md: lines over 120 characters: {long_lines(text)}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        if "\n### 184.7 " in text or text.count("\n## 184. ") != 1:
            return None
        sub = subsection(root)
        if "\n## 185. " in text:
            head, tail = text.split("\n## 185. ", 1)
            return head.rstrip("\n") + "\n\n" + sub + "\n\n## 185. " + tail
        return text.rstrip("\n") + "\n\n" + sub + "\n"
    if path == BUILDING:
        if text.count(BUILDING_OLD) != 1:
            return None
        if long_lines(BUILDING_NEW):
            raise SystemExit(f"BUILDING.md: lines over 120 characters: {long_lines(BUILDING_NEW)}")
        return text.replace(BUILDING_OLD, BUILDING_NEW)
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if line.startswith(ROW_AFTER)]
    if len(at) != 1 or any(line.startswith("| `github_ci/lint_workflows.py` |") for line in lines):
        return None
    return "\n".join(lines[:at[0] + 1] + ROWS + lines[at[0] + 1:])


def expected(root):
    out, old = {}, {}
    for path in (PLAN, BUILDING, INDEX):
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
    for path in (PLAN, BUILDING, INDEX):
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
