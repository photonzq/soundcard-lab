"""Impedance: the spot readings table and the cursor table sized for their values (ui_audit.md, LAY-4 and LAY-5;
interfaces.md, Section 9.4): both take their widths in characters of the monospaced font, in which their numbers are
drawn, the names in the system font; the spot table's value columns 13 characters (values of up to 12, "1.2345e+15 Ω",
and a character of space), the cursor table at least as wide as three names and three such values; a value cell clips
as the last resort, its whole text shown on hover (Section 9.6). Run from the repository's root."""
from pathlib import Path
P = Path("frontend/web/impedance.css")
raw = P.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
old = """#imp-cursor-table { width: 100%; }
#imp-cursor-table td:nth-child(odd) { width: 5.5em; }
#imp-cursor-table td.imp-flags-cell { overflow: hidden; text-overflow: ellipsis; }
#imp-spot-table col.imp-sc-name { width: 5em; }
#imp-spot-table col.imp-sc-val { width: 11ch; }
#imp-spot-table col.imp-sc-extra { width: 12ch; }"""
new = """/* The two readout tables sized for their values (interfaces.md, Section 9.4; ui_audit.md, LAY-4, LAY-5): widths in
   characters of the monospaced font, in which the numbers are drawn (they were in the system font's, so a value of 10
   to 12 characters, "-123.45 mΩ" or "1.2345e+15 Ω", spilled into the next column); the names in the system font; a
   value cell clips as the last resort, its whole text shown on hover (Section 9.6). */
#imp-spot-table, #imp-cursor-table { font-family: var(--mono); }
#imp-spot-table td:not(.num), #imp-cursor-table td:not(.num) { font-family: var(--sans); }
#imp-spot-table td, #imp-cursor-table td { padding: 1px 1ch 1px 0; }
#imp-spot-table td.num, #imp-cursor-table td.num { overflow: hidden; }
#imp-spot-table { width: calc(5em + 39ch); }
#imp-cursor-table { width: 100%; min-width: calc(16.5em + 39ch); }
#imp-cursor-table td:nth-child(odd) { width: 5.5em; }
#imp-cursor-table td.imp-flags-cell { overflow: hidden; text-overflow: ellipsis; }
#imp-spot-table col.imp-sc-name { width: 5em; }
#imp-spot-table col.imp-sc-val { width: 13ch; }
#imp-spot-table col.imp-sc-extra { width: 13ch; }"""
assert s.count(old) == 1
s = s.replace(old, new)
P.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", P)
