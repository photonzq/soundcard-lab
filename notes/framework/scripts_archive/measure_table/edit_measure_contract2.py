"""interfaces.md, Section 9.4 rewritten for the units in the row labels when every channel shares them (the user's
choice after the render in the 291 px side column). Run from the repository's root."""
from pathlib import Path

P = Path("notes/framework/interfaces.md")
raw = P.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
a = s.index("### 9.4 The measurements tables in a fixed layout")
b = s.index("## 10. Results computed by the engine: the results mapping")
SECTION = '''### 9.4 The measurements tables in a fixed layout

The main page's measurements tables (the waveform's and the spectrum's, `showMeasurements` in `app.js`) once took
their column widths from their contents, so a long value, a cell with its unit appended or a text such as
"Difference frequency (CCIF)" widened a column and moved the whole table; the user asked for a fixed layout and chose
its rules. The tables sit in the main page's side column, 291 px wide in a 1600 px window.

1. **Widths that never follow the values.** Both tables have `table-layout: fixed` and one set of column widths, in
   characters of the monospaced font (`--mono`), given by a `colgroup`: a column of row labels 13 characters wide, in
   the system font, a long label wrapping onto further lines; and one column per channel, 10 characters for the value,
   right-aligned, and one of space. The widths change with the number of channels, the unit system and the
   calibration, and with nothing else. Two channels take 13 + 2 × 11 = 35 characters, 287 px, which the side column
   holds.
2. **The unit in the label where the channels share it.** Without a calibration, or with one that converts every
   channel alike, each row's channels share its unit, and the label carries it: "Level (dBFS)", "Noise density
   (dB re FS²/Hz)", "THD (%)" and "THD (dB)". Where the calibration gives the channels different units (a channel in
   volts beside one left in full scale; `mtMixed`, decided from the settings alone), the labels carry none and every
   cell has a unit slot after its value, as wide as the longest unit the settings can give, counting a prefix on the
   units that take one (`mtUnitSlot`); in volts beside full scale that is "dB re FS²/Hz", 12 characters, so a
   channel's column is 10 + 1 + 12 + 1 = 24 characters and the tables scroll.
3. **A value that does not fit.** A value is shown with its row's decimals, with fewer while it needs more than 10
   characters, then in scientific notation of 10 characters at most (`mtFit`: 123456789.123 Hz with two decimals reads
   `123456789`, 12345678901 reads `1.2346e+10`). The cell's tooltip holds the value to ten significant figures with
   its unit.
4. **More channels than the panel holds.** The tables sit in one box that scrolls sideways (`.mt-scroll`); the label
   column stays in place (`position: sticky`) on the panel's background, so the channel columns pass under it.
5. **Numbers only in the value columns.** The intermodulation rows are numbers: the method as a short code
   ("SMPTE/DIN", "CCIF", "Power", its full name in the tooltip) in the row "IMD method", then "Tone 1" and "Tone 2" in
   Hz, the IMD in % and in dB, and d2 and d3 in %. The RMS in dB is the row "RMS level".

The checks are in `frontend/checks/page_logic_check.js` ("the measurements tables in a fixed layout" and the physical
units): `mtFit`'s results, the shared columns, columns unchanged by values a million times larger, every value within
10 characters, the tooltip, the units in the labels in full scale (13, 11 and 11 characters, 35 in all) and the unit
slots with channels in different units (13, 24 and 24). `measure_table_shots.py` (`scripts_archive/measure_table`)
renders the side column in a headless Edge with two channels, values a million times larger, eight channels scrolled
and the intermodulation rows, and reports the widths and any cell whose content overflows (none).

'''
s = s[:a] + SECTION + s[b:]
P.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("patched", P)
