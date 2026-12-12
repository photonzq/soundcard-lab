"""interfaces.md: Section 9's rule for number boxes (fitted in place, not widened; ui_audit.md, LAY-1) and Section 9.4
extended to the other tables of values (LAY-2 to LAY-9); ui_audit.md: LAY-1 to LAY-9 marked fixed. Run from the
repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:70]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("notes/framework/interfaces.md", [
("""  right-aligned. `fnum(v, int, dec, signed)` gives `v` with `dec` decimals in a box wide enough for `int` integer digits
  and, if `signed`, a sign; a value that needs more room widens its box rather than being cut. Copying the value copies
  only the number.""",
"""  right-aligned. `fnum(v, int, dec, signed)` gives `v` with `dec` decimals in a box wide enough for `int` integer digits
  and, if `signed`, a sign. The box keeps its width whatever the value (the user's choice, ui_audit.md, LAY-1): a value
  that needs more room is fitted in it by `fitText`, with fewer decimals while it is too long and then in scientific
  notation, and the box's title holds the full value; only a box of fewer than 5 characters, which cannot hold
  scientific notation, widens for such a value. Copying the value copies only the number."""),
("""The Lock-in page's readout and statistics tables follow the same rule.""",
"""The other tables of values follow the same rule (ui_audit.md, LAY-2 to LAY-9). A shared class, `table.fixed-values` in
`style.css`, gives a table the fixed layout in characters of the monospaced font, names and headings in the system
font and value cells that clip as the last resort; the page sets the columns' widths. The Generator page's output
readout table has a names column of 16 characters and one of 10 + 1 per output, its values fitted; the stream counters
tables (the main page's engine panel, the Generator's output) give each count 12 + 1 characters. The Meters page's
harmonics table takes its widths from the cells' number boxes, the fundamental's unit in its heading where the channels
share it; a meter's digits are sized from its box's fixed width and from the longest unit its setting can show (a
prefix counted on V and Pa), so they keep their size as the value or its prefix changes. The Impedance page's spot and
cursor tables are sized in characters of the monospaced font for values of up to 12 characters. The Filters page's
readouts carry their units in the rows' names and fit each value to the 10 characters a column holds in the side bar.
The Files page's tables keep within their panel, a long name cut with an ellipsis and shown whole on hover (the user's
choice).

The Lock-in page's readout and statistics tables follow the same rule."""),
])

s_path = Path("notes/framework/ui_audit.md")
raw = s_path.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
marks = {
    "- **LAY-1 (shared, the root of several below).**": "- **LAY-1 (shared, the root of several below; fixed: `fnum` and `fitText`, interfaces.md, Section 9).**",
    "- **LAY-2 (Meters).**": "- **LAY-2 (Meters; fixed).**",
    "- **LAY-3 (Meters, harmonics table).**": "- **LAY-3 (Meters, harmonics table; fixed).**",
    "- **LAY-4 (Impedance, spot readings table).**": "- **LAY-4 (Impedance, spot readings table; fixed).**",
    "- **LAY-5 (Impedance, cursor table; to confirm).**": "- **LAY-5 (Impedance, cursor table; fixed).**",
    "- **LAY-6 (Generator, output readout table).**": "- **LAY-6 (Generator, output readout table; fixed).**",
    "- **LAY-7 (main page's engine panel; Generator's output counters).**": "- **LAY-7 (main page's engine panel; Generator's output counters; fixed).**",
    "- **LAY-8 (Filters, readouts; to confirm).**": "- **LAY-8 (Filters, readouts; fixed: a settling time of 1.234 s, \"1234.567 ms\", needed 11 of the 10 characters a column holds).**",
    "- **LAY-9 (Files; for the user to decide).**": "- **LAY-9 (Files; the user chose the ellipsis; fixed).**",
}
for o, n in marks.items():
    assert s.count(o) == 1, o; s = s.replace(o, n)
s_path.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", s_path)
