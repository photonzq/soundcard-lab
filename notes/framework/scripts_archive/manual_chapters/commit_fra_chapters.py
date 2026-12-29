"""The commit of the manual's FRA chapters: Chapter 9 (the FRA page) with its seven pictures in notes/manual/figures/
(taken live by ch09_screenshots.py), Chapter 23 (the frequency response) and Chapter 24 (the curve fit of poles and
zeros), their bibliography entries and source-map sections, the manual's README, the design log's reference [A6] with
its authors in the order of the DOI's record, the scripts behind them and their rows in the archive's index. Through a
temporary index (main's tree with these paths alone replaced); main moves only if no other commit came first.

The PNGs are read as bytes and committed unchanged. The edited files of the manual are committed as the working files
only if HEAD still holds what their last commits wrote, so that no other session's change to them is lost. The design
log and the archive's index are HEAD's versions with this commit's change alone applied, and the working files get
the same change afterwards, other sessions' lines kept.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_chapters/commit_fra_chapters.py
"""
import os
import subprocess
import tempfile

# the commit that last wrote each edited file of the manual
BASES = {
    "notes/manual/references.bib": "e74f2e0b",
    "notes/manual/source_map.md": "7a6bd92c",
    "notes/manual/README.md": "890f9ce3",
}
INDEX = "notes/framework/scripts_archive/README.md"
PLAN = "notes/framework/framework_plan.md"
FIGURES = [f"notes/manual/figures/ch09_{n}.png" for n in (
    "page", "setup", "list", "export_magnitude", "impulse", "gate", "fit")]
NEW_TEXT = [
    "notes/manual/ch09_fra_page.md",
    "notes/manual/ch23_frequency_response.md",
    "notes/manual/ch24_curve_fit.md",
    "notes/framework/scripts_archive/manual_chapters/ch09_screenshots.py",
    "notes/framework/scripts_archive/manual_chapters/ch23_numbers.py",
    "notes/framework/scripts_archive/manual_chapters/reflow_long_paragraphs.py",
    "notes/framework/scripts_archive/manual_chapters/commit_fra_chapters.py",
]

PLAN_OLD = "- [A6] A. Novak, L. Simon, P. Lotton, \"Synchronized Swept-Sine"
PLAN_NEW = "- [A6] A. Novak, P. Lotton, L. Simon, \"Synchronized Swept-Sine"

ROW_AFTER = "| `manual_chapters/commit_title.py` |"
ROWS = (
    "| `manual_chapters/ch09_screenshots.py` | Chapter 9's seven pictures, taken live: an engine and a gateway of their "
    "own instance (7) in shared mode, a headless Edge in the light theme with a new profile, so that the measurements "
    "list starts empty; on the FRA page with its defaults (output 1, input 1, 100 Hz to 10 kHz, -24 dBFS) through the "
    "computer's own speaker and microphone, a stepped sine of 20 points with Normalize at 1 kHz and then a logarithmic "
    "sweep of 2 s; the impulse panel and the gate panel, the page with both measurements shown, its exported Magnitude "
    "plot (`ScmCapture.take`), the setup panel, the measurements list and the Curve fit dialog after Fit with its "
    "defaults. It sends change events that bubble, which the page's form needs to send its settings. Arguments: the "
    "repository root, the release folder (bin/, web/) and an output folder. | Reusable |\n"
    "| `manual_chapters/ch23_numbers.py` | Every number that Chapter 23 substitutes (the pilot's limit and the weakest "
    "pilot found, the dwells and run times, the regularised division's loss, the sweep's rate and its harmonics' "
    "leads, windows, limits and floor, the periodic noise, the SNR's scatter, the normalisation's interpolation, the "
    "group delay's error, the refinement's noise margin, the clipped share and the units of the automatic level), "
    "worked out beside the value the chapter or the design log states, with the difference and a tolerance. No "
    "arguments. | Reusable |\n"
    "| `manual_chapters/reflow_long_paragraphs.py` | Rewraps each paragraph of a chapter that holds a line over 120 "
    "characters, filling lines up to 120 and breaking only at spaces outside inline mathematics, code, citations and "
    "references (a figure's caption may break), link targets and attribute blocks; leaves tables, table captions, "
    "headings and display mathematics alone, keeps list items' indentation, and stops if a paragraph's text other than "
    "white space would change. Used on Chapters 9, 23 and 24. Arguments: the chapter files. | Reusable |\n"
    "| `manual_chapters/commit_fra_chapters.py` | The commit: Chapters 9, 23 and 24, the seven pictures (as bytes), their "
    "bibliography entries and source-map sections with the reviews' outcomes, the manual's README, the design log's "
    "[A6] in the DOI's author order, these scripts and these rows, through a temporary index. | Historical |\n"
)

MESSAGE = (
    "Manual: Chapter 9, the FRA page (the setup, a run and its messages, the measurements list with its files, import "
    "and limits, the plots, the impulse with its gate and the room, the curve fit, the automatic refinement and level, "
    "measurements step by step and what spoils them), with seven pictures taken live; Chapter 23, the frequency "
    "response (the stepped sine with one input and two, the dwell, the impulse methods, a synchronised sweep's "
    "harmonics, each method's SNR, the gate, the normalisation, group delay, margins and comparisons, the refinement "
    "and the automatic level); Chapter 24, the curve fit of poles and zeros; their bibliography entries and source-map "
    "sections; the design log's reference [A6] with its authors in the order of the DOI's record"
)


def edit_index(text):
    if "`manual_chapters/ch09_screenshots.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of commit_title.py is not as expected"
        start = text.index(ROW_AFTER)
        end = text.index("\n", start) + 1
        text = text[:end] + ROWS + text[end:]
    return text


def edit_plan(text):
    if PLAN_NEW not in text:
        assert text.count(PLAN_OLD) == 1, "the design log's [A6] is not as expected"
        text = text.replace(PLAN_OLD, PLAN_NEW)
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
    for path, base in BASES.items():
        assert git("rev-parse", f"{head}:{path}") == git("rev-parse", f"{base}:{path}"), \
            f"{path}: changed on main since {base}; merge by hand"
    for path in NEW_TEXT + FIGURES:
        assert not git("ls-tree", head, "--", path).strip(), f"{path}: already on main; merge by hand"
    meant = {path: bytes_of(path) for path in FIGURES}
    meant.update({path: text_of(path) for path in NEW_TEXT + list(BASES)})
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    meant[PLAN] = edit_plan(git("show", f"{head}:{PLAN}").decode("utf-8")).encode("utf-8")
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
    edit_working(INDEX, edit_index)  # the working files after the commit, other sessions' lines kept
    edit_working(PLAN, edit_plan)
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
