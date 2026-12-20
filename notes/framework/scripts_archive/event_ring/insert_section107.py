"""Appends plan Section 107 (section107.md, beside this script), the event ring's records from two writers, to the end of
framework_plan.md, and the scripts archive's index rows. Refuses when Section 107, Table 254 or Figures 326 to 329 are
already in the plan. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent
plan = root / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
for taken in ["## 107.", "Table 254.", "![Figure 326]", "![Figure 327]", "![Figure 328]", "![Figure 329]"]:
    assert taken not in t, taken
assert "## 106. " in t
text = (here / "section107.md").read_text(encoding="utf-8").rstrip("\n")
plan.write_text(t.rstrip("\n") + "\n\n" + text + "\n", encoding="utf-8")

readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8").rstrip("\n")
assert "event_ring/" not in r
r += """

## The event ring's records from two writers (`event_ring/`, plan Section 107)

| Script | What it did | Status |
|---|---|---|
| `event_ring/event_ring_race.cpp` | The race replayed step by step on `engine/src/events.h` as it is (a reader accepts a record of two writers), the same steps with a writer that claims its slot by compare-and-swap, and a stress of 4 and 16 writers with one reader for both writers; plain checks. Build with `cl /O2 /EHsc /std:c++17 /I engine\\src`; argument: runs per configuration. Output: `research_records/event_ring/event_ring_race_output.txt`. | Current |
| `event_ring/fig_event_ring.py` | Figures 326 to 329: one flow diagram per way of keeping two writers out of one slot; the PNGs to `figures/`, the PDFs to a folder given as argument. | Current |
| `event_ring/section107.md` | The text of plan Section 107 as appended. | Historical |
| `event_ring/insert_section107.py` | Appended Section 107 and these rows. Argument: the repository root. | Historical |
| `event_ring/commit_section107.py` | The commit of the section, its figures, its output and these scripts through a temporary index. | Historical |
"""
readme.write_text(r, encoding="utf-8")
print("appended Section 107 and the index rows")
