"""The commit of Herlufsen's review as Chapter 23's source for H1, H2 and the coherence, and of the chapter's comparison
of H1 and H2 with the ratio of the two inputs' mean demodulated amplitudes, as the user asked ("in the FRA, is there
references given for H1/H2 estimator?", "Yes, cite it", "the definition of the coherence gamma shall also be compared
and cited, the link to the file shall use internet archive's", the link they gave, "what if we just demodulate the two,
separately and divide, we need to comment on how it compares", "a small monte carlo is welcome, and let's put a figure
of this in the note"): the chapter's citations, noise letters and new subsection with its table and figure, the
bibliography entry, the source map's subsection and rows, the git-ignore line for the figure's PDF, the scripts and
their rows.

Through a temporary index: each edited file is committed as HEAD's version with this work's hunks alone applied (the
hunks between HEAD's version and the working file, found with difflib on lines; a hunk is this work's when its old or
new text holds one of the file's markers; any other hunk is left out and listed). The new text files are committed as
they are, the figure as its bytes. The archive's index is HEAD's version with this work's rows put in after the
commit_fra_fixes_hash.py row, and the working index gets the same rows afterwards. main moves only if no other commit
came first.

Run from the repository's root, first with --dry-run to see the hunks:
    python notes/framework/scripts_archive/manual_chapters/commit_herlufsen.py [--dry-run]
"""
import difflib
import os
import subprocess
import sys
import tempfile

EDITED = {
    "notes/manual/ch23_frequency_response.md": ["herlufsen1984", "Herlufsen", "fr-ratio", "fr-estimators", "G_{mm}",
                                                "G_{nn}", "noise $M$ on the reference", "noise $N$ on the reference"],
    "notes/manual/references.bib": ["herlufsen1984"],
    "notes/manual/source_map.md": ["Herlufsen", "fr-ratio", "fr-estimators", "ratio of the mean amplitudes"],
    ".gitignore": ["estimator_ratio"],
}
FOLDER = "notes/framework/scripts_archive/manual_chapters/"
NEW_TEXT = [FOLDER + name for name in (
    "ch23_ratio_numbers.py", "fig_ch23_estimators.py", "rendered_text.py", "commit_herlufsen.py")]
NEW_BINARY = ["notes/manual/figures/ch23_estimators.png"]
INDEX = "notes/framework/scripts_archive/README.md"
ROW_AFTER = "| `manual_chapters/commit_fra_fixes_hash.py` |"
ROWS = (
    "| `manual_chapters/ch23_ratio_numbers.py` | Chapter 23's comparison of $H_1$ and $H_2$ with the ratio of the two "
    "inputs' mean demodulated amplitudes: the table of the gain's biases, the step of the derivation (the mean of "
    "$1/(\\mu + z)$ round a circle) and a small Monte Carlo with a fixed seed of the three estimates' means and "
    "scatters; 25 checks. | Check |\n"
    "| `manual_chapters/fig_ch23_estimators.py` | The figure `fig:fr-estimators`: the bias and the scatter of the gain "
    "of the three estimates against the per-segment signal-to-noise ratio, lines from the chapter's expressions, "
    "markers from a Monte Carlo of four segments, in the plotting guide's style. Arguments: the PNG path "
    "(`notes/manual/figures/ch23_estimators.png`) and the PDF path (the git-ignored "
    "`research_records/estimator_ratio/local/`). | Figure |\n"
    "| `manual_chapters/rendered_text.py` | Prints a test build's rendered text around given words, so that citations, "
    "bibliography entries and tables are read as a reader sees them; first typed inline. Arguments: the HTML file that "
    "`manual_check.py` writes and the words. | Tool |\n"
    "| `manual_chapters/commit_herlufsen.py` | The commit: Herlufsen's review cited in Chapter 23 with its "
    "bibliography entry and source-map subsection, the comparison with the ratio of mean amplitudes with its "
    "table, figure (as bytes) and scripts, the git-ignore line and these rows, through a temporary index with "
    "HEAD's version of each edited file and this work's hunks alone. | Historical |\n"
)
MESSAGE = (
    "Manual: Chapter 23 cites H. Herlufsen's Dual Channel FFT Analysis (Part I) (Bruel & Kjaer Technical Review "
    "1/1984, read in full) for H1, H2 and the coherence, with the definitions compared, the noise letters made his "
    "and the bibliography linking the Internet Archive's copy the user chose; a new subsection compares H1 and H2 "
    "with dividing the two inputs' mean demodulated amplitudes, as the user asked: the same scatter to first order, "
    "a bias that falls as exp(-M S) where H1's and H2's stay, with its derivation, table and a figure of bias and "
    "scatter from a small Monte Carlo; the source map, the scripts and their rows"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.decode("utf-8").replace("\r\n", "\n")


def edit_working(path, edit):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    new = edit(text.replace("\r\n", "\n"))
    open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


def with_my_hunks(path, head_text, work_text, markers, dry):
    a = head_text.splitlines(keepends=True)
    b = work_text.splitlines(keepends=True)
    out, taken, left = [], 0, 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "equal":
            out.extend(a[i1:i2])
            continue
        old, new = "".join(a[i1:i2]), "".join(b[j1:j2])
        mine = any(m in new or m in old for m in markers)
        out.extend(b[j1:j2] if mine else a[i1:i2])
        taken, left = taken + mine, left + (not mine)
        if dry or not mine:
            print(f"--- {path}, lines {i1 + 1}-{i2} of HEAD -> {j1 + 1}-{j2}: {'TAKEN' if mine else 'LEFT OUT'}")
            for line in a[i1:i2]:
                print("  - " + line.rstrip("\n")[:150])
            for line in b[j1:j2]:
                print("  + " + line.rstrip("\n")[:150])
    print(f"{path}: {taken} hunk(s) taken, {left} left out")
    return "".join(out), taken


def edit_index(text):
    if "`manual_chapters/commit_herlufsen.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of commit_fra_fixes_hash.py is not as expected"
        start = text.index(ROW_AFTER)
        end = text.index("\n", start) + 1
        text = text[:end] + ROWS + text[end:]
    return text


def main():
    dry = "--dry-run" in sys.argv
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    assert git("config", "user.email").decode().strip().endswith(".invalid"), "the repository's own identity is not set"
    for path in NEW_TEXT + NEW_BINARY:
        assert not git("ls-tree", head, "--", path).strip(), f"{path}: already on main; merge by hand"
    meant = {}
    for path, markers in EDITED.items():
        text, taken = with_my_hunks(path, git("show", f"{head}:{path}").decode("utf-8"), text_of(path), markers, dry)
        assert taken > 0, f"{path}: no hunk of this work found"
        meant[path] = text.encode("utf-8")
    for path in NEW_TEXT:
        meant[path] = text_of(path).encode("utf-8")
    for path in NEW_BINARY:
        data = open(path, "rb").read()
        assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path}: not a PNG"
        meant[path] = data
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    if dry:
        print(f"dry run: {len(meant)} paths would be committed on {head[:8]}")
        return
    fd, index = tempfile.mkstemp(prefix="herlufsen-index-")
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
        working = open(path, "rb").read()
        if path not in NEW_BINARY:
            working = working.replace(b"\r\n", b"\n")
        print(f"{path}: the working file equals the committed version: {working == meant[path]}")


if __name__ == "__main__":
    main()
