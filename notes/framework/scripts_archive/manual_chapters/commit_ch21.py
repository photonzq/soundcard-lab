"""The commit of the manual's Chapter 21 (distortion and noise) with its bibliography entries, its rows in the source
map, the script behind its table of floors and its rows in the archive's index. Through a temporary index (main's tree
with these paths alone replaced); main moves only if no other commit came first. The bibliography and the source map
are committed as the working files only if these hold HEAD's text with additions at the end and nothing else.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_chapters/commit_ch21.py
"""
import os
import subprocess
import tempfile

INDEX = "notes/framework/scripts_archive/README.md"
NEW = [
    "notes/manual/ch21_distortion_noise.md",
    "notes/framework/scripts_archive/manual_chapters/ch21_floor_hft144d.py",
    "notes/framework/scripts_archive/manual_chapters/commit_ch21.py",
]
APPENDED = ["notes/manual/references.bib", "notes/manual/source_map.md"]

ROW_AFTER = "| `manual_chapters/commit_ch19.py` |"
ROWS = (
    "| `manual_chapters/ch21_floor_hft144d.py` | The THD+N floor that the analysis sets for a pure tone through "
    "HFT144D, for Chapter 21's table of floors, with the design log's estimator (`distortion_floor.py`), checked first "
    "against Table 32's rows for the rectangular and the 7-term windows. | Current |\n"
    "| `manual_chapters/commit_ch21.py` | The commit: Chapter 21, its bibliography entries and source-map rows, its "
    "script and these rows, through a temporary index. | Historical |\n"
)

MESSAGE = (
    "Manual: Chapter 21, distortion and noise (the figures of one tone and what the Measurements panel computes, the "
    "floor the analysis sets, intermodulation, DIM and multitone, the coherent harmonic fit, distortion against level "
    "and frequency, the J-test), with its sources and source-map rows; HFT144D's floor computed for its table"
)


def edit_index(text):
    if "`manual_chapters/commit_ch21.py`" in text:
        return text
    assert text.count(ROW_AFTER) == 1, "the row of commit_ch19.py is not as expected"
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
