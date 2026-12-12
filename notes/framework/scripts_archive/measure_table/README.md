# Scripts of the measurements tables' fixed layout

The scripts that made the main page's measurements tables a fixed layout (interfaces.md, Section 9.4) and checked it.
Each patch script edits text in place, keeps the line endings and stops if an expected passage is not found exactly
once; run them from the repository's root, in the order listed.

| Script | What it does |
|---|---|
| `edit_measure_table.py` | `frontend/web/app.js`: the tables' code replaced (one set of column widths in characters, `mtFit`, a unit slot in every cell, numeric intermodulation rows); `index.html`: both tables in one scrolling box; `style.css`: their rules |
| `edit_measure_checks.py` | `frontend/checks/page_logic_check.js`: `rowCells` and the checks that read the old markup, for the new one |
| `add_measure_layout_checks.py` | `page_logic_check.js`: the checks of the fixed layout (`mtFit`, shared columns, columns unchanged by values a million times larger, the tooltip, the unit slot) |
| `edit_measure_contract.py` | `notes/framework/interfaces.md`: Section 9.4 as first written, and its pointer from the rule on readout tables |
| `edit_measure_shared_units.py` | After the render in the 291 px side column: the unit in the row label where the channels share it (`mtMixed`), a 13-character label column, channel columns of 11; the checks' helpers for cells without a unit slot |
| `edit_measure_checks_shared.py` | `page_logic_check.js`: the checks for the units in the labels, and for the unit slots with channels in different units |
| `edit_measure_imd_label.py` | The intermodulation method's row named "IMD method", which the narrow label column no longer breaks inside a word |
| `edit_measure_contract2.py` | `interfaces.md`, Section 9.4 rewritten for the units in the labels |
| `measure_table_shots.py` | Screenshots of the side column's tables in a headless Edge with a fresh profile, the pages served from disk (no gateway, no engine; it uses `../knob/knob_shots.py`): two channels, values a million times larger, eight channels and eight scrolled, the intermodulation rows; prints the column widths and the cells whose content overflows. `python measure_table_shots.py <repository root> <out dir>` |
| `measure_table_debug.py` | Debugging aid for it: the first rows' HTML and the boxes of the first value cells, which found the unit slot left without a width |
| `edit_lockin_tables.py` | The Lock-in page's readout and statistics tables: widths in characters of the monospaced font (`lockin.html`, `lockin.css`), each value column as wide as its widest format and a character of space, and `lockinFit` for R in dB, the phase, the reference and the ENBW (`lockin.js`) |
| `add_lockin_fit_checks.py` | `frontend/checks/lockin_units_check.js`: the checks of `lockinFit` |
| `edit_lockin_contract.py` | `interfaces.md`, Section 9.4: the Lock-in tables under the same rule |
| `lockin_table_shots.py` | Screenshots of the Lock-in tables in a headless Edge, the pages served from disk (no gateway, no engine), with the values of a laptop's microphone and with values too long for their columns, and the whole Demodulators panel with an ordinary and a too-long "Input, reference"; prints each value cell and whether it overflows, and the panel's and tables' widths. `python lockin_table_shots.py <repository root> <out dir>` |
| `edit_lockin_table_width.py` | The Lock-in tables only as wide as their columns: "Input, reference" 20em with an ellipsis, the statistics' Unit 8em, each table the sum of its columns (`lockin.html`, `lockin.css`) |
