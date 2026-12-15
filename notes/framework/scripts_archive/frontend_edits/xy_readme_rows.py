"""Rows of this folder's README.md for the X-Y window's scripts (framework_plan.md, Section 76), after the row of
edit_dsa_comparison_kaiser_worse.py. Argument: the repository root.

    python xy_readme_rows.py <repository root>"""
import sys
from pathlib import Path

ROWS = [
    ("frontend_edits/edit_main_page_xy.py",
     "`frontend/web/index.html` and `app.js`: the scope's X–Y button, which opens `/static/xy.html` in a window named "
     "`scm-xy`; every scope trace posted to that window at this origin with each channel's factor and unit; while the "
     "window says hello (once a second, within 3 s), the points asked for raised to every frame of the span, at most "
     "65 536. Argument: the path of `frontend/web`.", "Historical"),
    ("frontend_edits/edit_page_logic_check_xy.py",
     "`frontend/checks/page_logic_check.js`: a stand-in window and clock in the sandbox and the section on the X–Y "
     "window (the button, the points asked for, the traces posted and to which origin, min-max traces, the hellos, a "
     "bye, a closed window, other origins); the clock set again in that section, since an earlier section deletes its "
     "own. Argument: the path of `frontend/checks`.", "Historical"),
    ("frontend_edits/edit_xy_message_owner.py",
     "`frontend/web/xy.js`: one owner for the side panel's message line (the main page's state first, then the note "
     "on units that do not allow equal scales), so that a closed main page no longer makes the line blink. Run from "
     "the repository root.", "Historical"),
    ("frontend_edits/edit_xy_auto_range.py",
     "`frontend/web/xy.js`: an auto range of its own (each end rounded out to a grid step, 5 % room; the shared "
     "`niceRange` spans a fixed 8 steps and gave a trace of ±0.8 the range ±2), the frames and rms lines cleared when "
     "nothing is drawn; `app.js`: the window opened at 980 × 680. Run from the repository root.", "Historical"),
    ("frontend_edits/edit_xy_number_text.py",
     "`frontend/web/xy.js`: the trace's span to four significant digits, and a correlation coefficient that rounds to "
     "zero written without its minus sign. Run from the repository root.", "Historical"),
    ("frontend_edits/edit_xy_frames_text.py",
     "`frontend/web/xy.js`: the frame limit in the min-max message written \"131 072\", as the information text "
     "writes it. Run from the repository root.", "Historical"),
    ("frontend_edits/edit_xy_close_with_main.py",
     "`frontend/web/xy.js`: the window closes itself when the main page is closed (not when it is reloaded). Run from "
     "the repository root.", "Historical"),
    ("frontend_edits/xy_window_shots.py",
     "Render check of the X–Y window with the pages served statically (no gateway, no engine) in a headless Edge or "
     "Chrome with a fresh profile: a stand-in opener, synthetic traces posted at the page's origin, 18 cases (equal "
     "and independent scales, auto and by-hand ranges, a by-hand range the wrong way round, units that differ, points, "
     "a zoom, a min-max trace, held, stale, the main page closed, a wide and a narrow window, no opener); prints the "
     "axes, the units per pixel of each axis, the box of the pixels drawn in the Y input's colour, the side panel's "
     "lines and the header's links under its right-hand group, and saves a screenshot of each. Arguments: the "
     "repository root and the folder for the screenshots.", "Reusable"),
    ("frontend_edits/xy_readme_rows.py", "These rows. Argument: the repository root.", "Historical"),
]

readme = Path(sys.argv[1]) / "notes" / "framework" / "scripts_archive" / "README.md"
raw = readme.read_bytes().decode()
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = next(line for line in s.split("\n") if line.startswith("| `frontend_edits/edit_dsa_comparison_kaiser_worse.py` |"))
assert s.count(anchor + "\n") == 1
new = [f"| `{name}` | {text} | {status} |" for name, text, status in ROWS]
for row in new:
    assert row.split(" | ")[0] not in s, row
s = s.replace(anchor + "\n", anchor + "\n" + "\n".join(new) + "\n")
readme.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode())
print(f"{len(new)} rows added to {readme}")
