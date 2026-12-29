"""The commit of Chapter 5's pictures: the nine PNGs in notes/manual/figures/ (taken live by ch05_screenshots.py), the
chapter with their captions, the source map's rows, the manual's README, the checker that now looks for the figures'
files, the scripts behind them and their rows in the archive's index. Through a temporary index (main's tree with these
paths alone replaced); main moves only if no other commit came first.

The PNGs are read as bytes and committed unchanged (a PNG's signature holds the bytes CR LF, which the text files'
line-ending rule would break). The edited files are committed as the working files only if HEAD still holds what
f69dcbb3 committed for them, so that no other session's change to them is lost.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_chapters/commit_ch05_figures.py
"""
import os
import subprocess
import tempfile

BASE = "f69dcbb3"  # the commit that last wrote the edited files
INDEX = "notes/framework/scripts_archive/README.md"
FIGURES = [f"notes/manual/figures/ch05_{n}.png" for n in (
    "page", "scope", "spectrum", "spectrogram", "measurements", "tone",
    "export_spectrum", "export_scope", "export_spectrogram")]
NEW_TEXT = [
    "notes/framework/scripts_archive/manual_chapters/ch05_screenshots.py",
    "notes/framework/scripts_archive/manual_chapters/png_text_chunks.py",
    "notes/framework/scripts_archive/manual_chapters/commit_ch05_figures.py",
]
EDITED = [
    "notes/manual/ch05_main_page.md",
    "notes/manual/source_map.md",
    "notes/manual/README.md",
    "notes/framework/scripts_archive/manual_chapters/manual_check.py",
]

ROW_AFTER = "| `manual_chapters/make_commit_ch05.py` |"
ROWS = (
    "| `manual_chapters/ch05_screenshots.py` | Chapter 5's nine pictures, taken live: an engine and a gateway of their "
    "own instance (7) on the computer's own microphone and speaker in shared mode, tone 1 at 1000 Hz and -30 dBFS "
    "locked to a bin for the few seconds the pictures need, a headless Edge in the light theme; the page, the scope, "
    "spectrum and spectrogram panels, the Measurements and tone panels, and three pictures as the page exports them "
    "(`ScmCapture.take`). Arguments: the repository root, the release folder (bin/, web/) and an output folder; "
    "`--settle` seconds of input before the tone. | Reusable |\n"
    "| `manual_chapters/png_text_chunks.py` | The text chunks of PNG files, to see what a picture carries besides its "
    "image (the exported pictures' iTXt: the bar's lines, the moment, the input device). Arguments: the files. "
    "| Reusable |\n"
    "| `manual_chapters/commit_ch05_figures.py` | The commit: the nine pictures (as bytes), the chapter's captions, "
    "the source map, the manual's README, the checker, these scripts and these rows, through a temporary index. "
    "| Historical |\n"
)
CHECK_ROW_OLD = ("display-math fences, cross-references against the chapters' labels, "
                 "citations against `references.bib`")
CHECK_ROW_NEW = ("display-math fences, the figures' image files, cross-references against the chapters' labels, "
                 "citations against `references.bib`")

MESSAGE = (
    "Manual, Chapter 5: nine pictures of the main page taken live (the page with tone 1 played through the computer's "
    "own speaker into its microphone, the scope, spectrum and spectrogram panels, the Measurements and tone panels, and "
    "three pictures as the page exports them), their captions and source-map rows, and the script that retakes them"
)


def edit_index(text):
    if "`manual_chapters/ch05_screenshots.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of make_commit_ch05.py is not as expected"
        start = text.index(ROW_AFTER)
        end = text.index("\n", start) + 1
        text = text[:end] + ROWS + text[end:]
    if CHECK_ROW_NEW not in text:
        assert text.count(CHECK_ROW_OLD) == 1, "the row of manual_check.py is not as expected"
        text = text.replace(CHECK_ROW_OLD, CHECK_ROW_NEW)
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


def bytes_of(path):
    raw = open(path, "rb").read()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n" and raw[-8:-4] == b"IEND", f"{path}: not a whole PNG"
    return raw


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
    for path in EDITED:
        assert git("rev-parse", f"{head}:{path}") == git("rev-parse", f"{BASE}:{path}"), \
            f"{path}: changed on main since {BASE}; merge by hand"
    meant = {path: bytes_of(path) for path in FIGURES}
    meant.update({path: text_of(path) for path in NEW_TEXT + EDITED})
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
        same = (bytes_of(path) if path in FIGURES else text_of(path)) == meant[path]
        print(f"{path}: the working file equals the committed version: {same}")


if __name__ == "__main__":
    main()
