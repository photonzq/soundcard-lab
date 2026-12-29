"""The commit of quick_look_58_4_lines.py, a quick look first typed inline, with this script and their rows in the
archive's index, through a temporary index: main's tree with HEAD's index plus these rows alone. The working index
gets the same rows afterwards. Main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/lockin_reply_lines/commit_quick_look_58_4.py
"""
import os
import subprocess
import tempfile

INDEX = "notes/framework/scripts_archive/README.md"
DIR = "notes/framework/scripts_archive/lockin_reply_lines/"
NEW = [DIR + "quick_look_58_4_lines.py", DIR + "commit_quick_look_58_4.py"]
ROW_AFTER = "| `lockin_reply_lines/commit_section58_4_live.py` |"
ROWS = (
    "| `lockin_reply_lines/quick_look_58_4_lines.py` | A quick look first typed inline: plan Section 58.4's longest "
    "line and whether it holds the live run. | Historical |\n"
    "| `lockin_reply_lines/commit_quick_look_58_4.py` | That script, this one and these rows, committed through a "
    "temporary index. | Historical |\n"
)
MESSAGE = "scripts_archive: the quick look at plan Section 58.4's lines kept as a file, with its commit and rows"


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


def edit_index(text):
    if "`lockin_reply_lines/quick_look_58_4_lines.py`" in text:
        return text
    assert text.count(ROW_AFTER) == 1, "the row of commit_section58_4_live.py is not as expected"
    start = text.index(ROW_AFTER)
    end = text.index("\n", start) + 1
    return text[:end] + ROWS + text[end:]


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    for path in NEW:
        assert not git("ls-tree", head, "--", path).strip(), f"{path}: already on main"
    meant = {path: text_of(path) for path in NEW}
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="archive-index-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            git("update-index", "--add", "--cacheinfo", f"100644,{sha},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(index):
            os.remove(index)
    commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    raw = open(INDEX, "rb").read().decode("utf-8")
    crlf = "\r\n" in raw
    new = edit_index(raw.replace("\r\n", "\n"))
    open(INDEX, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    print(f"main {head[:8]} -> {commit[:8]}; committed unlike meant: {bad or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {text_of(path) == meant[path]}")


if __name__ == "__main__":
    main()
