"""The commit of three FRA page fixes found while writing the manual's Chapter 9, as the user asked: the Distortion
plot's bubble naming the list's Save harm. instead of a removed Save CSV (ui_audit.md, FRA-21); a curve fit's entry
named as a model in the result bar instead of as the old Store's response (FRA-22); and Run refusing, in the engine's
words, the Start, Minimum dwell, Sweep, Trigger timeout, Decay tail and trigger level that the engine would refuse
(FRA-23). With the page check's new checks, the audit's entries, the manual's Chapter 9 and its source map (the user's
decision that the Cancel during an Impedance run is not a problem), this script and its row. Through a temporary index
(main's tree with these paths alone replaced); main moves only if no other commit came first.

The edited files are committed as the working files only if HEAD still holds what their last commits wrote, so that
no other session's change to them is lost; the archive's index is HEAD's version with this row added, and the working
index gets the same row afterwards.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_chapters/commit_fra_fixes.py
"""
import os
import subprocess
import tempfile

# the commit that last wrote each edited file
BASES = {
    "frontend/web/fra.html": "56239b62",
    "frontend/web/fra.js": "9f50c80d",
    "frontend/checks/fra_page_check.js": "dc00c571",
    "notes/framework/ui_audit.md": "04e9c2c7",
    "notes/manual/ch09_fra_page.md": "9815099e",
    "notes/manual/source_map.md": "9815099e",
}
INDEX = "notes/framework/scripts_archive/README.md"
NEW_TEXT = ["notes/framework/scripts_archive/manual_chapters/commit_fra_fixes.py"]

ROW_AFTER = "| `manual_chapters/commit_fra_chapters.py` |"
ROWS = (
    "| `manual_chapters/commit_fra_fixes.py` | The commit: the FRA page's fixes FRA-21 (the Distortion bubble's Save harm.), "
    "FRA-22 (a fit's entry in the result bar) and FRA-23 (Run refusing what the engine would refuse), the page check's "
    "checks, the audit's entries, the manual's Chapter 9 and source map, this script and this row, through a temporary "
    "index. | Historical |\n"
)

MESSAGE = (
    "FRA page: the Distortion bubble names Save harm. instead of a removed Save CSV (FRA-21); a curve fit's entry of the "
    "list reads as a model in the result bar, not as the old Store's response (FRA-22); Run refuses, in the engine's "
    "words, a Start, Minimum dwell, Sweep, Trigger timeout or Decay tail of 0 and a trigger level under 1e-5 FS, which "
    "the engine would refuse (FRA-23); fra_page_check.js checks them (542 pass); ui_audit.md, the manual's Chapter 9 "
    "and its source map, where the Cancel during an Impedance run is recorded as not a problem, the user's decision"
)


def edit_index(text):
    if "`manual_chapters/commit_fra_fixes.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of commit_fra_chapters.py is not as expected"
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
    for path in NEW_TEXT:
        assert not git("ls-tree", head, "--", path).strip(), f"{path}: already on main; merge by hand"
    meant = {path: text_of(path) for path in NEW_TEXT + list(BASES)}
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="fra-fix-index-")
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
    edit_working(INDEX, edit_index)  # the working index after the commit, other sessions' lines kept
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {text_of(path) == meant[path]}")


if __name__ == "__main__":
    main()
