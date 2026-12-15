"""Rows of this folder's README.md for the scripts of the X-Y window's colour grading in the engine and its scale
controls (framework_plan.md, Section 76.7), after the row of xy_grading_notes.py, and the row of xy_window_shots.py
brought to its new cases. Argument: the repository root.

    python xy_grade_readme_rows.py <repository root>"""
import sys
from pathlib import Path

ROWS = [
    ("frontend_edits/edit_engine_xy_persist.py",
     "The engine's X–Y picture: `PERSIST_XY` and `persist_add_xy` (`persistence.h`, `.cpp`), code 49, results layout "
     "version 7 with slot 10 of kind 11, the live processor's second persistence state fed with every piece of input "
     "and published on the persistence's schedule, the command kept for a reopen (`engine_main.cpp`). Argument: the "
     "repository root.", "Historical"),
    ("frontend_edits/edit_engine_xy_persist_checks.py",
     "`dsp_checks` (`check_xy_persistence`), `core_checks` (`check_live_xy_persist`) and `command_checks` (eleven "
     "slots) for the X–Y picture. Argument: the repository root.", "Historical"),
    ("frontend_edits/edit_layout_xy_persist.py",
     "Results layout version 7 outside the engine: `scm_client/layout.py`, `scm_client/results.py` and the gateway's "
     "slot reader (`engine_link.cpp`). Argument: the repository root.", "Historical"),
    ("frontend_edits/xy_build.cmd",
     "Configures once and builds the engine of the repository given as its argument with Ninja in a build folder of "
     "its own (`xy-grade-release`), the further arguments going to `cmake --build`.", "Reusable"),
    ("frontend_edits/edit_gateway_xy_persist.py",
     "The gateway's part of the X–Y picture: the message and settings `xy_persist`, code 49 "
     "(`main_xy_persist_command`), the pictures of slot 10 as kind 9 to the view `xy_persist` (`picture_frame` shared "
     "with kind 7), the view's name, the cached picture's aging, the defaults. Argument: the repository root.",
     "Historical"),
    ("frontend_edits/edit_gateway_xy_persist_check.py",
     "`gateway/checks/main_check.cpp`: code 49 for settings on, infinite, off and a size below 16. Argument: the "
     "repository root.", "Historical"),
    ("frontend_edits/xy_gateway_build.cmd",
     "Configures once and builds the compiled gateway of the repository given as its argument, with its check "
     "programs, in a build folder of its own (`xy-grade-gateway`), the further arguments going to `cmake --build`.",
     "Reusable"),
    ("frontend_edits/edit_main_page_xy_grade.py",
     "`frontend/web/app.js`: the X–Y window's grading settings from its hellos passed on to the gateway (off when the "
     "window goes), the view `xy_persist`, pictures of kind 9 parsed, inflated (`inflatePicture`, shared) and posted "
     "to the window, the scope's view asked for with the tab hidden while the window is open. Run from the repository "
     "root.", "Historical"),
    ("frontend_edits/edit_main_page_xy_grade_message.py",
     "`frontend/web/app.js`: the X–Y window's trace messages carry the gateway's reply about its persistence. Run from "
     "the repository root.", "Historical"),
    ("frontend_edits/edit_page_logic_check_xy_grade.py",
     "`frontend/checks/page_logic_check.js`: 13 checks of the main page's relay of the X–Y window's grading. Argument: "
     "the path of `frontend/checks`.", "Historical"),
    ("frontend_edits/edit_xy_shots_grade.py",
     "`xy_window_shots.py`: the cases of the heading's scale controls and of the persistence drawn from posted "
     "pictures. Argument: the path of `xy_window_shots.py`.", "Historical"),
    ("frontend_edits/xy_grade_notes.py",
     "`../framework_plan.md` Section 76.7 (Eq. 278, Table 161, Figure 183); `../interfaces.md` Section 33.5 and the "
     "rows and paragraphs of Sections 8, 10, 33.2 and 33.4; `frontend/README.md`, the X–Y bullet. Argument: the "
     "repository root.", "Historical"),
    ("frontend_edits/xy_grade_readme_rows.py", "These rows. Argument: the repository root.", "Historical"),
]

readme = Path(sys.argv[1]) / "notes" / "framework" / "scripts_archive" / "README.md"
raw = readme.read_bytes().decode()
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = next(l for l in s.split("\n") if l.startswith("| `frontend_edits/xy_grading_notes.py` |")) + "\n"
assert s.count(anchor) == 1
for name, _, _ in ROWS:
    assert f"| `{name}` |" not in s, name
s = s.replace(anchor, anchor + "".join(f"| `{n}` | {t} | {st} |\n" for n, t, st in ROWS))
old = "then the narrowest window, 760 to 964 px in steps of 4, whose header has no link under that group."
new = ("then the narrowest window, 760 to 964 px in steps of 4, whose header has no link under that group; and the "
       "heading's scale controls and the persistence drawn from posted pictures (`edit_xy_shots_grade.py`), with a "
       "screenshot of each step.")
assert s.count(old) == 1
s = s.replace(old, new)
readme.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode())
print(f"{len(ROWS)} rows added and one brought up to date in {readme}")
