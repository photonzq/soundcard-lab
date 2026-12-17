"""Notes after the J-test's marks on the spectrum and the protocol note: interfaces.md Section 18.1 describes the marks;
plan Section 87.6 records them and jtest_protocol.md in place of its "Not built" paragraph; the scripts' index gains
the rows of the marks' and the protocol's scripts. Each anchor must be found once; line ends are kept. Argument: the
repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
NOTES = root / "notes" / "framework"


def edit(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: anchor found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    path.write_bytes(s.encode("utf-8"))
    print(f"{path.name}: {len(pairs)} edits")


edit(NOTES / "interfaces.md", [
    ("per line, J-test line k = 1 (dBc) to k = 61, each with its frequency, expected level and floor in its tooltip. The\n",
     "per line, J-test line k = 1 (dBc) to k = 61, each with its frequency, expected level and floor in its tooltip. On the\n"
     "spectrum (`drawJtestMarks`, after the traces, not over the octave bands) a triangle 8 px wide and 7 px high in each\n"
     "shown channel's colour marks every line, its tip at `tone_dbfs + expected_dbc` in the trace's own units and shift:\n"
     "filled when the line is `above`, open otherwise; a level outside the levels shown holds its triangle at that edge of\n"
     "the plot, so that the 24-bit lines expected near $-175$ dBFS show on the bottom edge. The marks follow each readout\n"
     "and go when the J-test is turned off. The\n"),
    ("`frontend/checks/page_logic_check.js` checks the messages sent, the four messages and the rows.\n",
     "`frontend/checks/page_logic_check.js` checks the messages sent, the four messages, the rows and the marks (2 filled\n"
     "and 14 open for a readout with two lines above the floor, the tip of line 47 at its level; none with the J-test\n"
     "off). The protocol for taking the J-test of a converter is `jtest_protocol.md`.\n"),
])

edit(NOTES / "framework_plan.md", [
    ("**Not built.** The markers on the spectrum at the J-test's lines (Figure 227's design) and a run with a converter\n"
     "under test. The reading does not check",
     "**The marks on the spectrum.** Figure 227's marks were built after the reading: a triangle in each shown channel's\n"
     "colour at every line, its tip at the level Eq. (187) gives it, filled when the line counts and open when it lies\n"
     "within the floor, held at the plot's edge when that level lies outside the levels shown (`interfaces.md`,\n"
     "Section 18.1). The protocol for taking the J-test of a converter, the connections and what each tests, the floor the\n"
     "input needs, the steps and how to read the result, is `jtest_protocol.md`.\n"
     "\n"
     "**Not built.** A run with a converter under test. The reading does not check"),
])

ROWS = [
    ("jtest_reading/page_jtest_marks.py", "The J-test's marks on the main page's spectrum in `frontend/web/app.js` (`followJtestMarks`, `drawJtestMarks`) and the J-test bubble's sentence on them in `index.html`. Argument: the repository root.", "Historical"),
    ("jtest_reading/page_check_jtest_marks.py", "The marks' cases of `frontend/checks/page_logic_check.js`: 2 filled and 14 open triangles on a recording canvas, line 47's tip at its level, none with the J-test off. Argument: the repository root.", "Historical"),
    ("jtest_reading/render_jtest_marks.py", "The marks on a synthetic spectrum (floor at -150 dBFS per bin, the lines at Eq. 187's levels) in a headless Edge with a fresh profile against `zoom_render_check`'s stand-in pages: `jtest_marks_16.png` and `jtest_marks_24.png`. Arguments: the repository root, the output folder.", "`jtest_protocol.md` Figures 2 and 3 (`framework_jtest_marks_16`, `_24`)"),
    ("jtest_reading/jtest_protocol_numbers.py", "The numbers of `jtest_protocol.md`: the floor per bin and the jitter at it and at the margin (Eqs. 4, 5), the averaged bin's spread and the averages' times (Eq. 6), the shared clock's factor 2 sin(pi f_j tau) for tau of 1, 10 and 100 us (Eq. 7), a -110 dBc sideband as a jitter. Prints only.", "`jtest_protocol.md` Tables 2"),
    ("fig_jtest_protocol.py", "The figure of `jtest_protocol.md`: the J-test's chain with the two ways to the converter (straight from the output stream, or through the interface's digital output) and the shared clock's limit; the layout check must pass. Run from this folder.", "`jtest_protocol.md` Figure 1, `framework_jtest_protocol`"),
    ("jtest_reading/notes_jtest_marks.py", "interfaces.md Section 18.1 on the marks and the protocol note, plan Section 87.6 likewise, and these rows. Argument: the repository root.", "Historical"),
]
readme = NOTES / "scripts_archive" / "README.md"
raw = readme.read_bytes().decode("utf-8")
if "jtest_reading/notes_jtest_marks.py" in raw:
    sys.exit("README.md already holds the rows")
eol = "\r\n" if "\r\n" in raw else "\n"
anchor = "| `jtest_reading/notes_jtest_built.py` |"
i = raw.index(anchor)
j = raw.index(eol, i) + len(eol)
readme.write_bytes((raw[:j] + "".join(f"| `{a}` | {b} | {c} |{eol}" for a, b, c in ROWS) + raw[j:]).encode("utf-8"))
print(f"README.md: {len(ROWS)} rows")
