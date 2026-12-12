"""interfaces.md, Section 9.4: the main page's measurements tables in a fixed layout, and the pointer to it from the
rule on readout tables (Section 9). Run from the repository's root:  python edit_measure_contract.py
"""
from pathlib import Path

P = Path("notes/framework/interfaces.md")
raw = P.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

OLD_BULLET = ("- **Readout tables** (`td.num`) are right-aligned already; a fixed format per column (`fixedText` or "
              "`sciText`) keeps the")
assert s.count(OLD_BULLET) == 1
i = s.index(OLD_BULLET)
j = s.index("\n- **", i + 2)
old = s[i:j]
new = old.rstrip(".") + (". The main page's measurements tables keep a fixed layout of their own (Section 9.4)."
                         if not old.rstrip().endswith(".") else "") if False else None
# keep the bullet and add one sentence at its end
new = old.rstrip() + " The main page's measurements tables have a fixed layout of their own (Section 9.4)."
s = s[:i] + new + s[i + len(old):]

SECTION = '''### 9.4 The measurements tables in a fixed layout

The main page's measurements tables (the waveform's and the spectrum's, `showMeasurements` in `app.js`) once took
their column widths from their contents, so a long value, a cell with its unit appended or a text such as
"Difference frequency (CCIF)" widened a column and moved the whole table; the user asked for a fixed layout and chose
its rules.

1. **Widths that never follow the values.** Both tables have `table-layout: fixed` and one set of column widths, in
   characters of the monospaced font (`--mono`), given by a `colgroup`: a column of row labels 24 characters wide, in
   the system font, a long label wrapping onto a second line; and one column per channel, 10 characters for the value,
   right-aligned, one for the gap and a unit slot as wide as the longest unit the settings can give, counting a prefix
   on the units that take one (`mtUnitSlot`). The widths change with the number of channels, the unit system and the
   calibration, and with nothing else; in full scale the unit slot holds "dB re FS²/Hz", 12 characters, so a channel's
   column is 23 characters wide and two channels make a table of 70.
2. **A value that does not fit.** A value is shown with its row's decimals, with fewer while it needs more than 10
   characters, then in scientific notation of 10 characters at most (`mtFit`: 123456789.123 Hz with two decimals reads
   `123456789`, 12345678901 reads `1.2346e+10`). The cell's tooltip holds the value to ten significant figures with
   its unit.
3. **The unit in each cell.** Every cell has its unit slot, filled on every row, so a row whose channels differ in unit
   (a channel in volts beside one left in full scale) needs no unit in its label; the labels carry none ("Level",
   "THD", "Noise density"), and two rows of one quantity in two units ("THD" in % and in dB) are told apart by their
   cells. The RMS in dB is the row "RMS level".
4. **More channels than the panel holds.** The tables sit in one box that scrolls sideways (`.mt-scroll`); the label
   column stays in place (`position: sticky`) on the panel's background, so the channel columns pass under it.
5. **Numbers only in the value columns.** The intermodulation rows are numbers: the method as a short code ("SMPTE/DIN",
   "CCIF", "Power", its full name in the tooltip), then "Tone 1" and "Tone 2" in Hz, the IMD in % and in dB, and d2
   and d3 in %.

The checks are in `frontend/checks/page_logic_check.js` ("the measurements tables in a fixed layout"): `mtFit`'s
results, the shared columns, columns unchanged by values a million times larger, every value within 10 characters,
the tooltip and the unit slot.

'''
ANCHOR = "## 10. Results computed by the engine: the results mapping"
assert s.count(ANCHOR) == 1
s = s.replace(ANCHOR, SECTION + ANCHOR)
P.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("patched", P)
