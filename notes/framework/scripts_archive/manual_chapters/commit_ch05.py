"""The commit of the manual's Chapter 5 (the main page) with its rows in the source map, the scripts behind the commit
and their rows in the archive's index. Through a temporary index (main's tree with these paths alone replaced); main
moves only if no other commit came first. The source map is committed as the working file only if it holds HEAD's
text with additions at the end and nothing else.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_chapters/commit_ch05.py
"""
import os
import subprocess
import tempfile

INDEX = "notes/framework/scripts_archive/README.md"
NEW = [
    "notes/manual/ch05_main_page.md",
    "notes/framework/scripts_archive/manual_chapters/commit_ch05.py",
    "notes/framework/scripts_archive/manual_chapters/make_commit_ch05.py",
]
APPENDED = ["notes/manual/source_map.md"]

ROW_AFTER = "| `manual_chapters/commit_ch21.py` |"
ROWS = (
    "| `manual_chapters/commit_ch05.py` | The commit: Chapter 5, the main page, its source-map rows, the script that "
    "made this one and these rows, through a temporary index. | Historical |\n"
    "| `manual_chapters/make_commit_ch05.py` | How `commit_ch05.py` was made from `commit_ch21.py`, as run. "
    "| Historical |\n"
)

MESSAGE = (
    "Manual: Chapter 5, the main page (its plots and panels, the scope with its trigger, average and persistence, the "
    "spectrum with its averages, cross-spectrum, band power, octave bands and background, the spectrogram, the "
    "measurements, the tone and the sources, the input and output panels with platform notes, measurements step by "
    "step and what spoils them), with its source-map rows"
)


def edit_index(text):
    if "`manual_chapters/commit_ch05.py`" in text:
        return text
    assert text.count(ROW_AFTER) == 1, "the row of commit_ch21.py is not as expected"
    start = text.index(ROW_AFTER)
    end = text.index("\n", start) + 1
    return text[:end] + ROWS + text[end:]


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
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
    meant = {path: content(path) for path in NEW}
    for path in APPENDED:
        old, now = git("show", f"{head}:{path}").replace(b"\r\n", b"\n"), content(path)
        assert now.startswith(old) and len(now) > len(old), f"{path}: not HEAD's text with additions at the end"
        meant[path] = now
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
    edit_working(INDEX, edit_index)  # the working index after the commit, other sessions' lines kept
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    main()
