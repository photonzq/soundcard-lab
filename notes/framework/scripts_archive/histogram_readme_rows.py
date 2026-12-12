"""scripts_archive/README.md: the rows of the histogram's scripts (framework plan, Section 41), two in the table of
scripts with outputs after fig_frontend_tests.py, the rest at the end of the table of edits. Argument: the
repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "scripts_archive" / "README.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
FIGS = (
    "| `fig_histogram.py` | One flow diagram for each design of the histogram of the samples (Section 41): the gateway's "
    "own reader of every sample, its blocks and the Meters page (chosen), and the page counting the scope's traces "
    "(limited). | Figures 110 and 111, `framework_histogram_gateway`, `framework_histogram_traces` |\n"
    "| `histogram_shots.py` | Live, in a headless Edge with a fresh profile (starts the engine, the gateway named by "
    "`SCM_GATEWAY_BIN` and Edge; plays tone 0 at -16 dBFS through the speaker): the Meters page's histogram panel saved "
    "in each display (counts, after Fit, density on a logarithmic axis, cumulative distribution, one channel over the "
    "last second with 1024 bins, held, the information popover, a 1100 px window), and the page's time per update "
    "(reading it and the animation frame that draws it) at 256 and 4096 bins. Arguments: `--out DIR`, `--repo ROOT`. | "
    "Figure 112, `framework_histogram_page` (the shot after Fit); the times in Section 41 |\n"
)
EDITS = (
    "| `histogram_plan.py` | `../framework_plan.md`, Section 41: the histogram of the samples on the Meters page (Figures "
    "110 and 111, Table 81, Eqs. 130 to 135), appended after the References (moved by `histogram_plan_move.py`). "
    "Argument: the repository root. | Historical |\n"
    "| `histogram_contract.py` | `../interfaces.md`, Section 29: the histogram's messages, the binary message of kind 8, "
    "the state and the page; the rows of binary kinds and views. Argument: the repository root. | Historical |\n"
    "| `histogram_page.py` | `frontend/web/meters.html` (the panel under the trend plot, its layout rules, the script), "
    "`meters.js` (binary messages to `histogram.js`, the view while the panel is open, the state, units and channels "
    "passed on, the histogram's settings sent last on connecting) and the channel names of `histogram.js`. Argument: "
    "the repository root. | Historical |\n"
    "| `histogram_page_check.py` | `frontend/checks/meters_page_check.js`: `histogram.js` among the scripts and the "
    "section on the histogram of the samples. Argument: the repository root. | Historical |\n"
    "| `histogram_page_fixes.py` | After the first screenshots: the vertical axis of `histogram.js` (0 to 1 for the "
    "cumulative distribution, otherwise a top on a labelled step, kept within a factor 1.6), its status line within 34 "
    "characters, and the three page checks of those. Argument: the repository root. | Historical |\n"
    "| `histogram_notes.py` | After the live runs: Section 41's measured cost (Eq. 136), checks, live results (Eq. 137) "
    "and Figure 112; Section 20's counts (46 built, 18 to build), Figure 17's caption and Table 29's row; Section 25's "
    "comparison with HP's analysers (46 offered, 36 by the analysers; 8 they offer that the program does not); the live "
    "checks' table; `../interfaces.md` Section 29 (the sending rule, the checks); `frontend/README.md`; "
    "`gateway/tools/live_suite.py`. The state in `parity_data.py` was set to built and Figure 17 redrawn with "
    "`fig_parity_distortion.parity_matrix()` alone. Argument: the repository root. | Historical |\n"
    "| `histogram_plan_move.py` | `../framework_plan.md`: Section 41 moved from after the References to before them. "
    "Argument: the repository root. | Historical |\n"
    "| `histogram_figure_cite.py` | `../framework_plan.md`, Section 41: Figures 110 and 111 first cited by their own "
    "names, as `check_note_structure.py` looks for them. Argument: the repository root. | Historical |\n"
    "| `histogram_readme_rows.py` | These rows. Argument: the repository root. | Historical |\n"
)
anchor = "| [`engine_diagnostics/`](engine_diagnostics/README.md)"
if s.count(anchor) != 1 or "`histogram_shots.py`" in s:
    raise SystemExit("anchor not found once, or the rows are there already")
s = s.replace(anchor, FIGS + anchor)
s = s.rstrip("\n") + "\n" + EDITS
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("rows added")
