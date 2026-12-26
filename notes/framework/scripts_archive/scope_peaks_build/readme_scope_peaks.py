"""This index's section for `scope_peaks_build/` (framework_plan.md, Section 155.11), put after the section of
`scope_interp/`. Run once; it stops if the section is there.

    python readme_scope_peaks.py <this index's path>
"""
import sys
from pathlib import Path

PATH = Path(sys.argv[1])
HEADING = "## The scope's curve and the meters' true peaks as built (`scope_peaks_build/`, plan Section 155.11)"
AFTER = "\n## The 3D waterfall in WebGL2 (`waterfall_webgl/`, plan Section 156)\n"

TEXT = HEADING + r"""

| Script | What it does | Output |
|---|---|---|
| `scope_peaks_build/scope_peaks_build.cmd` | Builds the engine with the check programs this work changed (`core_checks`, `triggered_average_checks`, `meters_checks`, `command_checks`) and the gateway with all its check programs, release with Ninja, from a folder of the sources into `%LOCALAPPDATA%\soundcard-engine-build\scopepeaks-engine` and `scopepeaks-gateway`. Argument: the sources' root. | The build folders |
| `scope_peaks_build/edit_meters_peaks_html.py` | The Meters page's group Peaks with its gear, the popup Peaks from with its three choices and its information bubble (the equations converted by latex2mathml), a sentence in the readings' bubble, and the popup's layout, in `meters.html`. Argument: the repository root. | Historical |
| `scope_peaks_build/update_filter_meters_reference.py` | The gateway's reference data of the decoded meters message (`gateway/checks/data/filter_meters.json`) with the fields of results layout 15, `over` per channel and `peaks`, kept in the file's compact form. Argument: the repository root. | Historical |
| `scope_peaks_build/edit_interfaces_peaks.py` | interfaces.md for the frames beyond the scope's span and the meters' peaks: the frame's and the result's flags, the layout version, the messages, and Sections 9.13, 11.1, 19.1 to 19.4, 26.6, 31.1 and 39.5. Argument: the repository root. | Historical |
| `scope_peaks_build/rewrap_paragraph.py` | Wraps one paragraph of a Markdown note again, at 120 columns unless told otherwise, without breaking inside inline mathematics. Arguments: the note, the paragraph's first words, the width. | The note |
| `scope_peaks_build/render_peaks_pages.py` | Screenshots by a headless Edge of a static copy of the pages served on a free port, without engine or gateway: the Meters page with the popup open and shut, OVER and the names True ..., and the scope at 1 ms with Auto and with Lines. Arguments: the repository root and an output folder. | PNG files, kept out of the repository |
| `scope_peaks_build/edit_frontend_readme_peaks.py` | frontend/README.md: the Scope's list Draw in its Scope bullet and the Meters page's gear Peaks in its Toolbar bullet, each bullet wrapped again. Argument: the repository root. | Historical |
| `scope_peaks_build/plan_155_10_11.py` | Plan Sections 155.10, the user's choices, and 155.11, as built with the checks, put after 155.9. Argument: the repository root. | Historical |
| `scope_peaks_build/edit_ui_audit_peaks.py` | ui_audit.md's section on the new controls, appended. Argument: the repository root. | Historical |
| `scope_peaks_build/readme_scope_peaks.py` | This section. Argument: this index's path. | Historical |
"""

text = PATH.read_text(encoding="utf-8")
if HEADING in text:
    sys.exit("the section is there already")
if text.count(AFTER) != 1:
    sys.exit("the section after which this one goes was not found once")
at = text.index(AFTER)
PATH.write_text(text[:at] + "\n" + TEXT.rstrip("\n") + "\n" + text[at:], encoding="utf-8", newline="\n")
print("README.md: the section of scope_peaks_build/ added")
