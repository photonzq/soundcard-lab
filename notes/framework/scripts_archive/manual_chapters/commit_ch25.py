"""The commit of the manual's Chapter 25, room acoustics and speech intelligibility, as the user asked ("Write Chapter
25"): the chapter, its bibliography entries, its section of the source map, Chapter 9's links to it, the README's
list of chapters, the scripts that read its sources and check its numbers, this script and their rows. Through a
temporary index (main's tree with these paths alone replaced); main moves only if no other commit came first.

The edited files are committed as the working files only if HEAD still holds what their last commits wrote; the
archive's index is HEAD's version with these rows put in after the commit_fra_rc_example.py row, and the working index
gets the same rows afterwards.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_chapters/commit_ch25.py
"""
import os
import subprocess
import tempfile

# the commit that last wrote each edited file
BASES = {
    "notes/manual/references.bib": "9815099e",
    "notes/manual/source_map.md": "f4a4b18a",
    "notes/manual/ch09_fra_page.md": "f4a4b18a",
    "notes/manual/README.md": "f4a4b18a",
}
INDEX = "notes/framework/scripts_archive/README.md"
NEW_TEXT = ["notes/manual/ch25_room_sti.md"] + ["notes/framework/scripts_archive/manual_chapters/" + name for name in (
    "pdf_pages.py", "ch25_numbers.py", "ch25_numbers_rounding.py", "ch25_numbers_review.py", "ch25_count_edit.py",
    "commit_ch25.py")]

ROW_AFTER = "| `manual_chapters/commit_fra_rc_example.py` |"
ROWS = (
    "| `manual_chapters/pdf_pages.py` | Finds the pages of a PDF that hold given words and renders chosen pages to "
    "PNG, so that a source is read as rendered pages before it is cited; used for ARTA's manual, §6.5, pp. 118 and "
    "119, for Chapter 25. Arguments: the PDF, then `find` and words, or `render`, a folder and 0-based page indices. "
    "Run with `-P -E` on a downloaded file. | Tool |\n"
    "| `manual_chapters/ch25_numbers.py` | Every number that Chapter 25 substitutes into its equations, computed "
    "again: the octaves' edges and widths, the scatter, bias and tolerance of the decay times, the decay views' "
    "resolutions, wavelet widths and slopes, the STI's modulation frequencies, closed-form transfer, filter "
    "attenuations, A-21's example, the masking pieces, the weights' sums, Table A.4's A-weighted sum, the test "
    "noise's bins and gains, the spreads and the bounds on the STI's scatter; 145 checks. | Check |\n"
    "| `manual_chapters/ch25_numbers_rounding.py` | A one-off edit first typed inline: `ch25_numbers.py`'s references "
    "set to the digits the chapter writes after its first run found two of the design log's rounded values. | "
    "Historical |\n"
    "| `manual_chapters/ch25_numbers_review.py` | A one-off edit first typed inline: `ch25_numbers.py` given the "
    "numbers the chapter gained from the review against the notes and the sources (the filters at the next base-10 "
    "centre, the factor below which the STI's bound holds, 27.288). | Historical |\n"
    "| `manual_chapters/ch25_count_edit.py` | A one-off edit first typed inline: the check count of 145 in the "
    "source map and this commit's script, and `ch25_numbers_review.py` among the commit's files and rows. | "
    "Historical |\n"
    "| `manual_chapters/commit_ch25.py` | The commit: Chapter 25, its bibliography entries, its source-map section, "
    "Chapter 9's links, the README's list, these scripts and rows, through a temporary index. | Historical |\n"
)

MESSAGE = (
    "Manual: Chapter 25, room acoustics and speech intelligibility (the room parameters from an impulse response, the "
    "octave filters run backward with zeros before the start, Lundeby's truncation, Schroeder's curve and the "
    "parameters read from it; their scatter and bias; the decay views; the STI with its octave filters, levels, test "
    "noise and averaging, and its agreement with A-21 and MATLAB), as the user asked, with its bibliography entries, "
    "source-map section, Chapter 9's links and ch25_numbers.py (145 checks)"
)


def edit_index(text):
    if "`manual_chapters/commit_ch25.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of commit_fra_rc_example.py is not as expected"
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
    fd, index = tempfile.mkstemp(prefix="ch25-index-")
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
