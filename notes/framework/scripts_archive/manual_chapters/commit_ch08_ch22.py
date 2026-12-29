"""The commit of the manual's lock-in chapters: Chapter 8 (the Lock-in page) with its six pictures in
notes/manual/figures/ (taken live by ch08_screenshots.py) and Chapter 22 (the lock-in's theory), their bibliography
entries and source-map rows, the links to them from Chapters 5, 19 and 21, Chapter 21's citation of Audio Precision's
page 9-14 written so that it prints as written, the manual's README, the scripts behind them and their rows in the
archive's index. Through a temporary index (main's tree with these paths alone replaced); main moves only if no other
commit came first.

The PNGs are read as bytes and committed unchanged. The edited files are committed as the working files only if HEAD
still holds what 62d2a981 committed for them, so that no other session's change to them is lost; the archive's index
is HEAD's version with these rows added, and the working index gets the same rows afterwards.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_chapters/commit_ch08_ch22.py
"""
import os
import subprocess
import tempfile

BASE = "62d2a981"  # the commit that last wrote the edited files
INDEX = "notes/framework/scripts_archive/README.md"
FIGURES = [f"notes/manual/figures/ch08_{n}.png" for n in (
    "page", "demod_panel", "demods", "offset", "strip", "export_strip")]
NEW_TEXT = [
    "notes/manual/ch08_lockin_page.md",
    "notes/manual/ch22_lockin.md",
    "notes/framework/scripts_archive/manual_chapters/split_long_lines.py",
    "notes/framework/scripts_archive/manual_chapters/citation_locator_probe.py",
    "notes/framework/scripts_archive/manual_chapters/ch08_screenshots.py",
    "notes/framework/scripts_archive/manual_chapters/commit_ch08_ch22.py",
]
EDITED = [
    "notes/manual/ch05_main_page.md",
    "notes/manual/ch19_spectrum.md",
    "notes/manual/ch21_distortion_noise.md",
    "notes/manual/references.bib",
    "notes/manual/source_map.md",
    "notes/manual/README.md",
]

ROW_AFTER = "| `manual_chapters/commit_ch05_figures.py` |"
ROWS = (
    "| `manual_chapters/split_long_lines.py` | Splits a chapter's prose lines over 120 characters at the last space "
    "before column 110 that lies outside inline mathematics, citations and bold text, leaves table rows and display "
    "mathematics alone and lists what it could not split; used on Chapters 8 and 22, whose short leftover lines were "
    "then rewrapped by hand. Arguments: the chapter files. | Reusable |\n"
    "| `manual_chapters/citation_locator_probe.py` | How pandoc's citeproc renders citations whose page numbers hold a "
    "hyphen (the SR830 manual's \"3-21\"), written in several ways, and every citation of the chapters given beside "
    "its rendering: `p. {3-21}` prints the braces and a range's dash, while the empty locator `[@key{}, p. 3-21]` "
    "prints the page as written. Arguments: the manual's folder, pandoc and the chapter files. | Reusable |\n"
    "| `manual_chapters/ch08_screenshots.py` | Chapter 8's six pictures, taken live: an engine and a gateway of their "
    "own instance (7) in shared mode, tone 1 at 1000 Hz and -30 dBFS through the computer's own speaker, the offset "
    "measured with the page's Measure, three demodulators on the generator tone (inputs 1 and 2, and the second "
    "harmonic as a ratio), Auto phase, a headless Edge in the light theme; the page, the readout table, the strip chart "
    "with its statistics and its exported picture (`ScmCapture.take`), the Demodulator panel and the offset box. "
    "Arguments: the repository root, the release folder (bin/, web/) and an output folder; `--run` seconds after Auto "
    "phase. | Reusable |\n"
    "| `manual_chapters/commit_ch08_ch22.py` | The commit: Chapters 8 and 22, the six pictures (as bytes), their "
    "bibliography entries and source-map rows, the links from Chapters 5, 19 and 21, the manual's README, these scripts "
    "and these rows, through a temporary index. | Historical |\n"
)

MESSAGE = (
    "Manual: Chapter 8, the Lock-in page (setting a demodulator, the readout table, the output rate, the offset with "
    "Auto phase and the knob, the plots, the statistics, Units, the saved history, feedback, the PLL, measurements step "
    "by step and what spoils them), with six pictures taken live, and Chapter 22, the lock-in (the demodulation and its "
    "references, the filters, the output rate and its means, the PLL, the offset and the delays of feedback through "
    "the interface, Auto phase, the statistics), with their bibliography entries and source-map rows; the lock-in "
    "linked from Chapters 5, 19 and 21, and page numbers that hold a hyphen cited so that they print as written"
)


def edit_index(text):
    if "`manual_chapters/ch08_screenshots.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of commit_ch05_figures.py is not as expected"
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
    for path in NEW_TEXT + FIGURES:
        assert not git("ls-tree", head, "--", path).strip(), f"{path}: already on main; merge by hand"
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
