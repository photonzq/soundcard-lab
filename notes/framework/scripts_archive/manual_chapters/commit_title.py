"""The commit of the manual's title, the user's choice "User's Manual for soundcardlab": metadata.yaml (the title, so
that every build carries it), manual_outline.md (Section 8 records the choice) and the manual's README, with the title
check and this script and their rows in the archive's index. Through a temporary index: main's tree with these paths
alone replaced; the edited files are committed as the working files only if HEAD still holds what b5669de0 committed
for them, and the index is HEAD's with these rows added. Main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_chapters/commit_title.py
"""
import os
import subprocess
import tempfile

BASE = "b5669de0"
INDEX = "notes/framework/scripts_archive/README.md"
DIR = "notes/framework/scripts_archive/manual_chapters/"
NEW = [DIR + "title_check.py", DIR + "commit_title.py"]
EDITED = ["notes/manual/metadata.yaml", "notes/manual/manual_outline.md", "notes/manual/README.md"]
ROW_AFTER = "| `manual_chapters/commit_ch08_ch22.py` |"
ROWS = (
    "| `manual_chapters/title_check.py` | The manual's title as `metadata.yaml` gives it and as a built HTML file gives "
    "it (the `<title>` element and the title heading). Arguments: the manual's folder and a built HTML file. "
    "| Reusable |\n"
    "| `manual_chapters/commit_title.py` | The commit: the title in `metadata.yaml`, the outline's Section 8 and the "
    "README, these scripts and these rows, through a temporary index. | Historical |\n"
)
MESSAGE = ("Manual: the book's title, \"User's Manual for soundcardlab\", as the user chose, in metadata.yaml so that "
           "every build carries it, recorded in the outline's Section 8 and the README")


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
    if "`manual_chapters/commit_title.py`" in text:
        return text
    assert text.count(ROW_AFTER) == 1, "the row of commit_ch08_ch22.py is not as expected"
    start = text.index(ROW_AFTER)
    end = text.index("\n", start) + 1
    return text[:end] + ROWS + text[end:]


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    for path in EDITED:
        assert git("rev-parse", f"{head}:{path}") == git("rev-parse", f"{BASE}:{path}"), \
            f"{path}: changed on main since {BASE}; merge by hand"
    for path in NEW:
        assert not git("ls-tree", head, "--", path).strip(), f"{path}: already on main"
    meant = {path: text_of(path) for path in NEW + EDITED}
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="manual-index-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            listed = git("ls-tree", head, "--", path).decode().split()
            mode = listed[0] if listed else "100644"
            git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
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
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {text_of(path) == meant[path]}")


if __name__ == "__main__":
    main()
