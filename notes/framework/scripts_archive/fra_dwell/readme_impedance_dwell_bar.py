"""The rows of notes/framework/scripts_archive/README.md for the dwell on the Impedance page's result bar
(impedance_plan.md, Section 9.8), after the rows of Section 9.7's check.
Usage: python readme_impedance_dwell_bar.py <path to scripts_archive/README.md>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")

ANCHOR = "| `fra_dwell/readme_impedance_dwell.py` | These four rows. Argument: the path of this README. | Historical |\n"
ROWS = [
    ("fra_dwell/edit_impedance_dwell_bar.py",
     "The dwell on the Impedance page's result bar: the gateway's impedance hooks take the run's shortest and longest "
     "point's dwell from `fra.cpp`, the device's sweep keeps them, `impedance_result` carries `dwell_ms` and "
     "`dwell_max_ms` (`impedance.h`, `impedance.cpp`); the bar's text by `dwellText` (`impedance.js`); the checks in "
     "part 7 of `impedance_check.cpp` and in `impedance_page_check.js`. Argument: the repository root.", "Historical"),
    ("fra_dwell/notes_impedance_dwell_bar.py",
     "impedance_plan.md Section 9.8 and 9.7's sentence on the page's dwell; interfaces.md: `impedance_result`'s new "
     "fields and Section 13.1's sweeps bullet, rewrapped from the line edited. Arguments: the repository root and the "
     "check counts written into 9.8 (`impedance_check`'s, the page checks'). Run after `notes_impedance_dwell.py`.",
     "Historical"),
    ("fra_dwell/readme_impedance_dwell_bar.py", "These three rows. Argument: the path of this README.", "Historical"),
]
if "fra_dwell/readme_impedance_dwell_bar.py" in s:
    raise SystemExit("the rows are there already")
if s.count(ANCHOR) != 1:
    raise SystemExit("the row after which these go not found once")
s = s.replace(ANCHOR, ANCHOR + "".join(f"| `{n}` | {w} | {st} |\n" for n, w, st in ROWS))
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("README.md:", len(ROWS), "rows;", "CRLF" if crlf else "LF")
