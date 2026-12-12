"""interfaces.md, Section 9.4: the Lock-in page's readout and statistics tables under the same rule. Run from the
repository's root."""
from pathlib import Path
P = Path("notes/framework/interfaces.md")
raw = P.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
ANCHOR = "## 10. Results computed by the engine: the results mapping"
PARA = '''The Lock-in page's readout and statistics tables follow the same rule. They had fixed widths already, but in
characters of the system font, while the numbers are drawn in the wider monospaced font, less 8 px of padding, so a
value in scientific notation ran into its neighbour. Both tables now take their widths in characters of the
monospaced font (the headings and the text cells keep the system font), each value column as wide as its widest
format and one character of space: R 11, R in dB 9, the phase 9, X and Y 12 (`-1.2345e-06` is 11 characters), the
reference 11 and the ENBW 10; in the statistics table the means and deviations 12 each. The values without a fixed
width are fitted to their columns as the measurements are (`lockinFit` in `lockin.js`: R in dB and the phase to 8
characters, the reference to 10, the ENBW to 9), the full value in the cell's tooltip; the Unit column cuts a long
unit with an ellipsis, its text in the tooltip. `lockin_units_check.js` checks `lockinFit`; `lockin_table_shots.py`
(`scripts_archive/measure_table`) renders both tables with the values of a laptop's microphone and with values too
long for their columns, and reports any cell whose content overflows (none).

'''
assert s.count(ANCHOR) == 1
s = s.replace(ANCHOR, PARA + ANCHOR)
P.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", P)
