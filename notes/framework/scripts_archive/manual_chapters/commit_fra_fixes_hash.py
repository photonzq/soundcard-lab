"""The commit that stamps ui_audit.md's FRA-21, FRA-22 and FRA-23 with the commit that fixed them (8927619), as the audit
gives every fix, with this script and its row in the archive's index. Through a temporary index; main moves only if no
other commit came first. The audit is committed as the working file only if HEAD still holds what 89276197 wrote, and
the archive's index is HEAD's version with this row added.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_chapters/commit_fra_fixes_hash.py
"""
import os
import subprocess
import tempfile

BASES = {"notes/framework/ui_audit.md": "89276197"}
INDEX = "notes/framework/scripts_archive/README.md"
NEW_TEXT = ["notes/framework/scripts_archive/manual_chapters/commit_fra_fixes_hash.py"]
ROW_AFTER = "| `manual_chapters/commit_fra_fixes.py` |"
ROWS = ("| `manual_chapters/commit_fra_fixes_hash.py` | The commit that stamps ui_audit.md's FRA-21 to FRA-23 with the "
        "commit that fixed them, this script and this row, through a temporary index. | Historical |\n")
MESSAGE = "ui_audit.md: FRA-21, FRA-22 and FRA-23, found while writing the manual's Chapter 9, fixed in 89276197"


def edit_index(text):
    if "`manual_chapters/commit_fra_fixes_hash.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of commit_fra_fixes.py is not as expected"
        start = text.index(ROW_AFTER)
        end = text.index("\n", start) + 1
        text = text[:end] + ROWS + text[end:]
    return text


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


def edit_working(path, edit):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    new = edit(text.replace("\r\n", "\n"))
    open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    for path, base in BASES.items():
        assert git("rev-parse", f"{head}:{path}") == git("rev-parse", f"{base}:{path}"), \
            f"{path}: changed on main since {base}; merge by hand"
    meant = {path: text_of(path) for path in NEW_TEXT + list(BASES)}
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="fra-hash-index-")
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
    edit_working(INDEX, edit_index)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {text_of(path) == meant[path]}")


if __name__ == "__main__":
    main()
