"""Adds the rows of plan Section 159.6's three files and of this script to the android_port block of this archive's
README.md, right after the block's row of append_readme_rows_159_5.py, in the README's own line endings. Refuses
unless that row occurs exactly once and the rows are not there yet. Run from the archive's folder
(notes/framework/scripts_archive). No arguments.
"""
import sys
from pathlib import Path

AFTER = "| `android_port/append_readme_rows_159_5.py` |"
ROWS = [
    "| `android_port/section159_6.md` | The text of plan Section 159.6 (for the long term the backend on AAudio "
    "itself, Oboe being a library of a game kit over it) as inserted. | Plan |",
    "| `android_port/references159_6.md` | The references [AD31] to [AD34] of Section 159.6, as inserted after [AD30]. "
    "| Plan |",
    "| `android_port/insert_section159_6.py` | Appends Section 159.6 at the end of the plan, inside Section 159, and "
    "inserts its references after [AD30], refusing if Section 159 is not the last section, if 159.6 or [AD31] exists, "
    "if [AD30] is missing or if the subsection holds a numbered item. | Historical |",
    "| `android_port/append_readme_rows_159_6.py` | These four rows. | Historical |",
]

p = Path("README.md")
data = p.read_bytes()
nl = b"\r\n" if b"\r\n" in data else b"\n"
if b"android_port/section159_6.md" in data:
    sys.exit("the rows are there already: nothing written")
lines = data.split(nl)
hits = [i for i, ln in enumerate(lines) if ln.decode("utf-8").startswith(AFTER)]
if len(hits) != 1:
    sys.exit(f"the row to follow occurs {len(hits)} times: nothing written")
at = hits[0] + 1
lines[at:at] = [r.encode("utf-8") for r in ROWS]
p.write_bytes(nl.join(lines))
print(f"inserted {len(ROWS)} rows after line {at}")
