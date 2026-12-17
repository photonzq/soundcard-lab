"""The rows of notes/framework/scripts_archive/README.md for the Impedance page's check of the dwell per point
(impedance_plan.md, Section 9.7), after the last row of the section on the dwell worked out for each point.
Usage: python readme_impedance_dwell.py <path to scripts_archive/README.md>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")

ANCHOR = "| `fra_dwell/readme_fra_dwell.py` | These rows. Argument: the path of this README. | Historical |\n"
ROWS = [
    ("fig_impedance_dwell.py",
     "Prints the numbers of impedance_plan.md Section 9.7 for the Impedance page's default sweep (20 Hz to 20 kHz, 31 "
     "points, Minimum dwell 240 ms): each point's dwell, the run's time, 28.20 s before and 12.31 s now, and each "
     "point's noise bandwidth and noise ratio; draws Figure 15, the noise ratio against frequency before and now; the "
     "PNG to `figures/`, the PDF to the git-ignored `research_records/fra_dwell/local/`. Run with no argument.", "Plan"),
    ("fra_dwell/edit_dsp_check_paired_dwell.py",
     "`engine/diagnostics/dsp_checks.cpp`, \"FRA dwell per point\": the same run with a reference input, as the "
     "Impedance page runs its sweeps: every point's H1 and coherence, the THD read at every point (each window on its "
     "own tone), the shortest and longest dwell, and the output's end. Argument: the repository root. Run after "
     "`edit_dsp_check_loop_dwell.py`.", "Historical"),
    ("fra_dwell/notes_impedance_dwell.py",
     "impedance_plan.md Section 9.7 (Eqs. 33 to 35, Figure 15); interfaces.md Section 13.1's sentence on the impedance "
     "sweeps' dwell, and Section 26.3's overlong lines rewrapped from the first one edited; framework_plan.md 90.1 and "
     "90.6. Arguments: the repository root, the largest THD of the paired run as written (`$-154.5$`) and the "
     "engine's check count (762). Run after `edit_plan_dwell_built.py`.", "Historical"),
    ("fra_dwell/readme_impedance_dwell.py", "These four rows. Argument: the path of this README.", "Historical"),
]
if "fra_dwell/readme_impedance_dwell.py" in s:
    raise SystemExit("the rows are there already")
if s.count(ANCHOR) != 1:
    raise SystemExit("the section's last row not found once")
s = s.replace(ANCHOR, ANCHOR + "".join(f"| `{n}` | {w} | {st} |\n" for n, w, st in ROWS))
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("README.md:", len(ROWS), "rows;", "CRLF" if crlf else "LF")
