"""Rows of this folder's README.md for the X-Y window's later scripts (framework_plan.md, Section 76), after the row
of xy_readme_rows.py, and the row of xy_window_shots.py brought to its header scan. Argument: the repository root.

    python xy_readme_rows2.py <repository root>"""
import sys
from pathlib import Path

ROWS = [
    ("frontend_edits/edit_xy_pixels_only_unreduced.py",
     "`frontend/web/app.js`: while the X–Y window is open, the points asked for are raised only when the trace can "
     "then come unreduced, ceil(round(T f_s) / 2) + 1 up to 65 536 (a longer span comes as minima and maxima anyway); "
     "`frontend/checks/page_logic_check.js`: 2.7 s asks for 64 801 points, 10 s for the plot's own. Run from the "
     "repository root.", "Historical"),
    ("frontend_edits/fig_xy_display.py",
     "`../figures/framework_xy_window`, `framework_xy_dialog` and `framework_xy_page` (PNG at 600 dpi and PDF): the "
     "flow diagrams of the three designs of the X–Y display (plan Figures 177 to 179), drawn with `flow_style.py`, "
     "whose layout check must pass.", "Reusable"),
    ("frontend_edits/xy_window_figure.py",
     "`../figures/xy_window_scales.png` (plan Figure 180): two screenshots of `xy_window_shots.py` side by side, the "
     "same ellipse on equal and on independent scales. Argument: the folder of the screenshots.", "Reusable"),
    ("frontend_edits/xy_notes.py",
     "`../framework_plan.md` Section 76 (Eqs. 270 to 273, Tables 156 and 157, Figures 177 to 180) and reference "
     "[H12]; `../interfaces.md` Section 33, a row of Section 9.8's table and a sentence on the scope's detail; "
     "`frontend/README.md`, the X–Y bullet; `../hp_dsa_comparison.md`, the orbit built. Argument: the repository "
     "root.", "Historical"),
    ("frontend_edits/xy_readme_rows2.py", "These rows. Argument: the repository root.", "Historical"),
]

readme = Path(sys.argv[1]) / "notes" / "framework" / "scripts_archive" / "README.md"
raw = readme.read_bytes().decode()
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = "| `frontend_edits/xy_readme_rows.py` | These rows. Argument: the repository root. | Historical |\n"
assert s.count(anchor) == 1
for name, _, _ in ROWS:
    assert f"| `{name}` |" not in s, name
s = s.replace(anchor, anchor + "".join(f"| `{n}` | {t} | {st} |\n" for n, t, st in ROWS))
old = "and the header's links under its right-hand group, and saves a screenshot of each."
new = ("and the header's links under its right-hand group, and saves a screenshot of each; then the narrowest window, "
       "760 to 964 px in steps of 4, whose header has no link under that group.")
assert s.count(old) == 1
s = s.replace(old, new)
readme.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode())
print(f"{len(ROWS)} rows added and one brought up to date in {readme}")
