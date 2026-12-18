"""The rows of notes/framework/scripts_archive/README.md for the correlation within 0.7 of the record's lags and its
delay in the snapshot (corr_lag_limit/, framework_plan.md Section 91), appended at its end.
Usage: python readme_corr_lag_limit.py <path to scripts_archive/README.md>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")

ROWS = [
    ("corr_lag_limit/edit_corr_lag_limit.py",
     "The gateway's peak search within `max_lag` and `kCorrLagFraction` = 0.7 (`measure.h`, `measure.cpp`), the "
     "readout's `lag_limit_s` (`main_page.cpp`), the correlation trace's header with the pair, the limit and the delay "
     "(`files.cpp`), the page's plot within the limit (`app.js`), and the checks in `main_check.cpp` and "
     "`files_check.cpp` (the spectrum slot of 33 points). Argument: the repository root. Run first.", "Historical"),
    ("corr_lag_limit/edit_corr_page_check.py",
     "`frontend/checks/page_logic_check.js`: Whole range's labels from -20 to 20 ms, and a view of +-50 ms drawing "
     "no lag beyond +-29.9 ms. Argument: the repository root.", "Historical"),
    ("corr_lag_limit/tips_corr_lag_limit.py",
     "The Cross-spectrum tip `cross-help` in `frontend_edits/info_tips_texts_main.py`: the limit, the search within it "
     "and what Snapshot keeps; then `info_tips_apply.py . <info_tips_texts_main.py> --only cross-help`. Argument: the "
     "repository root.", "Historical"),
    ("corr_lag_limit/corr_edge_numbers.py",
     "Table 213 of plan Section 91: for each of the engine's windows and N = 8192, the window's circular correlation "
     "c_w, a true delay's height h_e and the noise growth G_e at 0.7 of N/4 and at N/4, and where c_w first reaches "
     "the engine's clip. Run with no argument.", "Plan"),
    ("fig_corr_edges.py",
     "Figure 235 of plan Section 91: the noise growth G_e against lag for Hann, the 7-term Blackman-Harris, HFT90D and "
     "HFT144D, the limit marked; the PNG to `figures/`, the PDF to the git-ignored "
     "`research_records/corr_lag_limit/local/`. Run with no argument.", "Plan"),
    ("corr_lag_limit/notes_corr_lag_limit.py",
     "Plan Section 91 (Eqs. 340 to 342, Table 213, Figure 235), interfaces.md Section 30.1's paragraph on the gateway "
     "and the Files page, rewrapped from the line edited, and the `.gitignore` line. Argument: the repository root.",
     "Historical"),
    ("corr_lag_limit/readme_corr_lag_limit.py", "These rows. Argument: the path of this README.", "Historical"),
]
head = ("\n## The correlation within 0.7 of the record's lags, and its delay in the snapshot (`corr_lag_limit/`, plan "
        "Section 91)\n\n"
        "The scripts that change files run in the order listed.\n\n"
        "| Script | What it did | Status |\n|---|---|---|\n")
if "corr_lag_limit/readme_corr_lag_limit.py" in s:
    raise SystemExit("the rows are there already")
if not s.endswith("\n"):
    s += "\n"
s += head + "".join(f"| `{n}` | {w} | {st} |\n" for n, w, st in ROWS)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("README.md:", len(ROWS), "rows;", "CRLF" if crlf else "LF")
