"""ui_audit.md: the layout review after the fixed measurements and lock-in tables (values that move their columns or
spill into the next, digit displays that change size), findings LAY-1 to LAY-9, from reading the pages' code. Run
from the repository's root."""
from pathlib import Path
P = Path("notes/framework/ui_audit.md")
raw = P.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
ANCHOR = "## Names and labels for the user to decide"
SECTION = '''## Values that move their columns, spill or resize the digits (layout review)

After the main page's measurements tables and the Lock-in tables were given a fixed layout (interfaces.md, Section
9.4), the user asked for the code to be reviewed for the same kind of fault, the meters' digit display included. These
findings come from reading the code of every table and number box; the ones marked "to confirm" need a render.

- **LAY-1 (shared, the root of several below).** `fnum` (plot.js, copied in lockin.js) gives a value a box of a fixed
  width, but a value that needs more room widens its box (interfaces.md, Section 9: "a value that needs more room
  widens its box rather than being cut"), the opposite of the fit-in-place rule the tables now follow (fewer decimals,
  then scientific notation, the full value in the tooltip). It is used 53 times on 9 pages: the meters' values, the
  meters' harmonics table, the Lock-in page's PLL, fast-demodulator and controller lines, the main page's largest
  tones, the FRA and Sweeps cursor readouts. Proposal: keep every box at its width and fit the value in it, as
  `mtFit` does, the full value as the box's title.
- **LAY-2 (Meters).** The digit size of a meter is fitted from the widths of its number box and its unit in
  characters (`--num-ch`, `--unit-ch`; meters.html). The unit's width is the length of the unit shown, which changes
  with its prefix (V to mV, Pa to mPa), and the box widens for a value beyond its unit's range (LAY-1): on a meter
  narrow enough for the fit to bind, the digits change size when the prefix changes or a value runs out of range.
  Proposal: the unit's width from the longest unit the setting can show, its prefix counted; the box's width fixed by
  the unit (LAY-1).
- **LAY-3 (Meters, harmonics table).** An automatic layout whose Fundamental cells carry their unit ("dBFS", "dBV",
  "dB SPL": 3 to 6 characters, different per channel with a calibration), and whose boxes widen (LAY-1): the columns
  move with the calibration and with values out of range. Proposal: the fixed layout of Section 9.4, the unit in the
  heading where the channels share it.
- **LAY-4 (Impedance, spot readings table).** The columns are sized in characters of the system font at 12 px
  (`col.imp-sc-val` 11ch) for numbers drawn in the monospaced font, less 10 px of padding: values of 10 to 12
  characters ("-123.45 mΩ", "-179.123 °", "1.2345e+15 Ω") spill into the next column, as the Lock-in table's did.
  Proposal: as the Lock-in tables (Section 9.4).
- **LAY-5 (Impedance, cursor table; to confirm).** A fixed layout 100 % wide whose value cells do not wrap and do not
  clip: in a narrow window a long value spills into the next label. Proposal: clip the value cells and size the
  columns for the values (as LAY-4).
- **LAY-6 (Generator, output readout table).** One column per output, an automatic layout and values written without
  a fitted width: the same pattern as the main page's measurements tables before Section 9.4 (a long value moves the
  columns; many outputs overflow the panel). Proposal: the same layout and code as those tables.
- **LAY-7 (main page's engine panel; Generator's output counters).** The stream counters are written as raw numbers
  into an automatic layout, so the columns shift as a count gains a digit. Proposal: a value column of fixed width,
  wide enough for the largest count shown (12 characters).
- **LAY-8 (Filters, readouts; to confirm).** The readouts carry their unit in each cell ("12345.6 Hz", "-3.01 dB"), in
  a table of two columns; a long value may widen a column. To check by a render before any change.
- **LAY-9 (Files; for the user to decide).** A recording's or snapshot's name never wraps (the user's rule, interfaces.md,
  Section 9), so a long name widens the table beyond its panel. With clipped text now shown whole on hover (Section
  9.6), the names could be cut with an ellipsis instead; that changes the user's rule, so it is theirs to decide.

'''
assert s.count(ANCHOR) == 1
s = s.replace(ANCHOR, SECTION + ANCHOR)
P.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", P)
