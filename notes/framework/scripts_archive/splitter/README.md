# Scripts of the side bars' separators, clipped text and the layout review

The scripts behind interfaces.md, Sections 9, 9.4 (its other tables of values), 9.5 and 9.6, and ui_audit.md's layout
review (LAY-1 to LAY-9). The patch scripts edit text in place, keep the line endings and stop if an expected passage is
not found exactly once; run them from the repository's root, in the order listed. The two checks run a headless Edge
with a fresh profile on the pages served from disk (no gateway, no engine), through `../knob/knob_shots.py`.

| Script | What it does |
|---|---|
| `splitter_check.py` | Checks the movable separators on five pages, and the Generator page's separator across the page (framework_plan.md, Section 105): shown, nothing laid out while dragging, the width on release, kept across a reload, the limits, the keyboard, the double click, hidden in a narrow window. `python splitter_check.py <repository root>` |
| `clip_titles_check.py` | Checks on every page that a cut text is shown whole on hover, a text field's value too, a fitting text loses the tooltip, a title of the page's own is kept, and a box that scrolls (the main page's side column, for one), its content wider than it, takes no tooltip from a line in it. `python clip_titles_check.py <repository root>` |
| `layout_shots.py` | Screenshots of the tables the layout review changed (the Generator readout, the Impedance spot readings, the Filters readouts, the Files recordings, the Meters harmonics), each with an ordinary row and one of values far too long, filled through the page's own functions; prints the cells whose content overflows (none). `python layout_shots.py <repository root> <out dir>` |
| `linux_font_coverage.sh` | On a Linux machine: for each code point (hex, one per line on stdin, LF endings), how many installed font families hold it, and whether Noto Sans, DejaVu Sans Mono and Noto Sans Math do (interfaces.md, Section 9) |
| `make_glyph_page.js` | Builds a test page of every non-ASCII character the pages use, in the text font, the value cells' font and the icon font, with real formulas from the pages, for a render in Chrome on Linux. `node make_glyph_page.js <web dir> <code point file> <out html> <stylesheet url>` |
| `edit_math_font_docs.py` | The installation instructions (engine/README.md step 5, packaging/README-linux.txt, BUILDING.md): the math font is for the computer whose browser shows the pages |
| `edit_splitter_pages.py` | `splitter.js` loaded on every page; the separator's rules in `style.css` |
| `edit_splitter_contract.py` | `interfaces.md`, Section 9.5 |
| `edit_clip_titles.py` | The hover rule for clipped text in `header.js` |
| `edit_clip_contract.py` | `interfaces.md`, Section 9.6 |
| `edit_layout_review.py` | `ui_audit.md`: the layout review's findings LAY-1 to LAY-9 |
| `edit_fnum_fit.py` | `fnum` keeps its box's width, `fitText` fits the value (`plot.js`, `lockin.js`; LAY-1) |
| `edit_fnum_checks.py` | `page_logic_check.js`: the scope cursor's checks for fitted values |
| `edit_meters_digits.py` | The meters' digit size from fixed widths (LAY-2) |
| `edit_meters_harm.py`, `edit_meters_harm_check.py` | The Meters harmonics table in a fixed layout, and its checks (LAY-3) |
| `edit_imp_tables.py` | The Impedance spot and cursor tables sized for their values (LAY-4, LAY-5) |
| `edit_fixed_values_tables.py` | `table.fixed-values` in `style.css`; the Generator readout and the stream counters tables (LAY-6, LAY-7) |
| `edit_filters_readouts.py` | The Filters readouts' units in the row names, values fitted, and the checks (LAY-8) |
| `edit_files_names.py`, `edit_files_check.py` | The Files tables in a fixed layout, long names cut with an ellipsis, and the check (LAY-9) |
| `edit_layout_contract.py` | `interfaces.md`, Sections 9 and 9.4, for the above; `ui_audit.md`, LAY-1 to LAY-9 marked fixed |
