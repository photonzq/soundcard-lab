"""Plan Section 20, a fifth pass over the feature parity: Table 29's rows for the import of FRD, CSV and ZMA files
(Section 169), the picture of a plot panel (Section 170), the background subtracted from the main page's spectrum and
spectrogram (Section 172) and the normalized copy of a recording (Section 164.4); the paragraphs around the table and
Figure 17's caption; parity_data.py's list of what the marks follow; and Figure 17 drawn again from parity_data.py,
whose PNG was last drawn before the decay views were marked built. No mark changes: 63 of the 67 features stay built.
Then the commit through a temporary index (main's tree with these paths alone replaced), as the archived commit
scripts do; main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/parity_refresh_import_picture_bgsub.py               (the commit)
    python notes/framework/scripts_archive/parity_refresh_import_picture_bgsub.py --preview DIR (Figure 17 and the
        new Section 20 written into DIR, with the words each edited paragraph gains and loses)
"""
import difflib
import importlib
import os
import re
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"
DATA = "notes/framework/scripts_archive/parity_data.py"
README = "notes/framework/scripts_archive/README.md"
PNG = "notes/framework/figures/framework_feature_parity.png"
SELF = "notes/framework/scripts_archive/parity_refresh_import_picture_bgsub.py"
WIDTH = 120

# Paragraph edits: (the paragraph's first words, [(old, new), ...]) on the paragraph's text with its lines joined.
PARAGRAPHS = [
    ("*Figure 17. ", [
        ("the stepped sine's automatic resolution (Section 108) and the curve fit of poles and zeros with its scripts "
         "for MATLAB and Python (Sections 111 and 116): built and offered",
         "the stepped sine's automatic resolution and level (Sections 108 and 143.7), the curve fit of poles and zeros "
         "with its scripts for MATLAB and Python (Sections 111 and 116), the decay views of an impulse response "
         "(interface note, Section 13.10), the normalized copy of a recording for listening (Section 164.4), the "
         "import of FRD, CSV and ZMA files (Section 169), the picture of a plot panel (Section 170) and a background "
         "subtracted from the main page's spectrum and spectrogram (Section 172): built and offered"),
    ]),
    ("**Where the program stands.**", [
        ("in a window of its own (Section 99). The scope",
         "in a window of its own (Section 99). A background measured on the page can be subtracted from the spectrum "
         "and the spectrogram as they are drawn, by its mean or its median (Section 172), and every plot panel gives "
         "a picture of itself, a PNG with the page's settings in a bar above the plot and in the file's text (Section "
         "170). The scope"),
        ("fractional octaves, and exports CSV and WAV files;",
         "fractional octaves, exports CSV and WAV files, and imports FRD and CSV responses, a file of gain alone "
         "taking the minimum phase of its gain (Section 169);"),
        ("Thiele–Small parameter extraction (Section 49), and the Filters page",
         "Thiele–Small parameter extraction (Section 49), or takes the impedance from a ZMA file (Section 169), and "
         "the Filters page"),
        ("exports WAV or RF64 files (interface note, Section 15.5). The",
         "exports WAV or RF64 files (interface note, Section 15.5), and the Files page makes a normalized copy of a "
         "recording for listening (Section 164.4). The"),
    ]),
    ("**The next items.**", [
        ("the analysis of a recording through the measurements, the import of FRD and ZMA files, alarms on the logs,",
         "the analysis of a recording through the measurements, alarms on the logs,"),
    ]),
    ("*Table 29. ", []),  # wrapped again only: its second line held 138 characters
]

# Table 29's rows, each one line: (old, new), each old occurring once.
ROWS = [
    ("(Sections 116 and 121); the import of results (FRD, ZMA) to add |",
     "(Sections 116 and 121); FRD and CSV responses imported into the FRA page's list, a file of gain alone given the "
     "minimum phase of its gain, and a ZMA file taken by the Impedance page in place of a sweep (Section 169); a "
     "picture of any plot panel as a PNG, with the settings and the time in its text (Section 170) |"),
    ("difference (dB) and ratio on the FRA page (Section 51.7); general trace arithmetic and user functions to build "
     "| `frontend/web/fra.js` |",
     "difference (dB) and ratio on the FRA page (Section 51.7), and a background measured on the main page "
     "subtracted from its spectrum and spectrogram, by the mean or the median (Section 172); general trace arithmetic "
     "and user functions to build | `frontend/web/fra.js`, `frontend/web/bgsub.js` |"),
    ("the STI's speech and noise levels analysed from a recording (Section 106); the analysis of a recording through "
     "the other measurements to add |",
     "the STI's speech and noise levels analysed from a recording (Section 106); a normalized copy of a recording "
     "for listening, made on the Files page (Section 164.4); the analysis of a recording through the other "
     "measurements to add |"),
]

DATA_OLD = """speech transmission index on the FRA page (Section 106), the zoom spectrum (Section 99), the generator's
amplitude, phase and frequency modulation (Sections 100, 105 and 119), the stepped sine's automatic resolution
(Section 108) and the curve fit of poles and zeros on the FRA page with its scripts for MATLAB and Python
(Sections 111 and 116). A feature built in part counts as built, with what is left named in Table 29 of the
plan, as for minimum phase, the logs' alarms, the stepped sine's automatic level, an equaliser designed for a
device under test, order tracking and automated test runs.
"""
DATA_NEW = """speech transmission index on the FRA page (Section 106), the zoom spectrum (Section 99), the generator's
amplitude, phase and frequency modulation (Sections 100, 105 and 119), the stepped sine's automatic resolution
and level (Sections 108 and 143.7), the curve fit of poles and zeros on the FRA page with its scripts for MATLAB
and Python (Sections 111 and 116), the decay views of an impulse response (interface note, Section 13.10), the
normalized copy of a recording for listening (Section 164.4), the import of FRD, CSV and ZMA files (Section 169),
the picture of a plot panel (Section 170) and a background subtracted from the main page's spectrum and
spectrogram (Section 172). A feature built in part counts as built, with what is left named in Table 29 of the
plan, as for dither on the output, general trace arithmetic and user functions, spectrum limit lines, the logs'
alarms, an equaliser designed for a device under test, order tracking and automated test runs.
"""

ROW_AFTER = "| `commit_parity_refresh_zoom_mod_fit.py` |"
ROW = ("| `parity_refresh_import_picture_bgsub.py` | Plan Section 20, a fifth pass: Table 29's rows for the import of "
       "FRD, CSV and ZMA files (Section 169), the picture of a plot panel (Section 170), the background subtracted "
       "from the main page's spectrum and spectrogram (Section 172) and the normalized copy of a recording (Section "
       "164.4); the paragraphs around the table and Figure 17's caption; `parity_data.py`'s list of what the marks "
       "follow; Figure 17 drawn again from `parity_data.py` (its PNG was last drawn before the decay views were marked "
       "built; no mark changes, 63 of 67 built); and the commit through a temporary index. `--preview DIR` writes the "
       "figure and the new Section 20 alone. | Historical |\n")

MESSAGE = (
    "Plan Section 20, a fifth pass over the feature parity: Table 29 with the import of FRD, CSV and ZMA files "
    "(Section 169), the picture of a plot panel (Section 170), the background subtracted from the main page's "
    "spectrum and spectrogram (Section 172) and the normalized copy of a recording (Section 164.4); the import no "
    "longer among the parts left. Figure 17 drawn again: its PNG still showed the decay views as to build, which "
    "Table 29 and parity_data.py have marked built since fbd41a63; no mark changes, 63 of the 67 features built"
)

UNSAFE_START = re.compile(r"^(\d+[.)] |[-+*] |#|>|\|)")


def wrap(text):
    """The paragraph at WIDTH characters, at spaces only, no line starting as a list item, heading, quote or row."""
    for width in range(WIDTH, WIDTH - 10, -1):
        lines = textwrap.wrap(text, width=width, break_long_words=False, break_on_hyphens=False)
        if not any(UNSAFE_START.match(line) for line in lines[1:]):
            return lines
    raise SystemExit("no safe wrapping found")


def edit_plan(text):
    lines = text.split("\n")
    for start, pairs in PARAGRAPHS:
        first = [i for i, line in enumerate(lines) if line.startswith(start)]
        assert len(first) == 1, f"paragraph {start!r}: found {len(first)} times"
        a = first[0]
        b = a
        while b + 1 < len(lines) and lines[b + 1].strip():
            b += 1
        joined = " ".join(line.strip() for line in lines[a:b + 1])
        for old, new in pairs:
            if new in joined:
                continue
            assert joined.count(old) == 1, f"paragraph {start!r}: {old[:60]!r} found {joined.count(old)} times"
            joined = joined.replace(old, new)
        lines[a:b + 1] = wrap(joined)
    text = "\n".join(lines)
    for old, new in ROWS:
        if new in text:
            continue
        assert text.count(old) == 1, f"row: {old[:60]!r} found {text.count(old)} times"
        text = text.replace(old, new)
    return text


def edit_data(text):
    if DATA_NEW in text:
        return text
    assert text.count(DATA_OLD) == 1, "parity_data.py's list is not as expected"
    return text.replace(DATA_OLD, DATA_NEW)


def edit_readme(text):
    if "`parity_refresh_import_picture_bgsub.py`" in text:
        return text
    assert text.count(ROW_AFTER) == 1, "the row of commit_parity_refresh_zoom_mod_fit.py is not as expected"
    start = text.index(ROW_AFTER)
    end = text.index("\n", start) + 1
    return text[:end] + ROW + text[end:]


def figure(folder):
    """Figure 17 drawn from parity_data.py into folder; returns the PNG's bytes."""
    sys.path.insert(0, str(HERE))
    fig = importlib.import_module("fig_parity_distortion")
    fig.FIG = Path(folder)
    fig.parity_matrix()
    return (Path(folder) / "framework_feature_parity.png").read_bytes()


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


def preview(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    figure(folder)
    head = git("show", f"HEAD:{PLAN}").decode("utf-8")
    new = edit_plan(head)
    start, end = new.index("\n## 20. "), new.index("\n## 21. ")
    (folder / "section20.md").write_text(new[start + 1:end], encoding="utf-8", newline="\n")
    old_words = head[head.index("\n## 20. "):head.index("\n## 21. ")].split()
    new_words = new[start:end].split()
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old_words, new_words, autojunk=False).get_opcodes():
        if tag != "equal":
            print(f"{tag}: -[{' '.join(old_words[i1:i2])}] +[{' '.join(new_words[j1:j2])}]")
    over = [(i + 1, len(line)) for i, line in enumerate(new[start + 1:end].split("\n")) if len(line) > WIDTH]
    rows = sum(1 for line in new[start + 1:end].split("\n") if line.startswith("| ") and "|" in line[2:])
    print(f"Section 20: lines over {WIDTH} characters outside table rows:",
          [x for x in over if not new[start + 1:end].split("\n")[x[0] - 1].startswith("|")] or "none",
          f"; table lines {rows}")
    edit_data(git("show", f"HEAD:{DATA}").decode("utf-8"))
    edit_readme(git("show", f"HEAD:{README}").decode("utf-8"))
    print("parity_data.py and README.md edits apply to HEAD's versions")


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    shared = {PLAN: edit_plan, DATA: edit_data, README: edit_readme}
    meant = {SELF: content(SELF)}
    for path, edit in shared.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    with tempfile.TemporaryDirectory(prefix="parity-fig-") as folder:
        meant[PNG] = figure(folder)
    fd, index = tempfile.mkstemp(prefix="parity-index-")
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
    for path, edit in shared.items():  # the working files after the commit, other sessions' lines kept
        edit_working(path, edit)
    open(PNG, "wb").write(meant[PNG])
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        same = (open(path, "rb").read() if path == PNG else content(path)) == meant[path]
        print(f"{path}: the working file equals the committed version: {same}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        preview(sys.argv[2])
    else:
        main()
