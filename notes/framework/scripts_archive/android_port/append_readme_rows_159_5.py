"""Adds the rows of plan Section 159.5's two files and of this script to the android_port block of this archive's
README.md, right after the block's last row (the extended commit_own_inserts.py), in the README's own line endings.
Another session's rows followed that row at the end of the README when this ran, so the rows go in after it rather
than at the end. Refuses unless that row occurs exactly once and the rows are not there yet. Run from the archive's
folder (notes/framework/scripts_archive). No arguments.
"""
import sys
from pathlib import Path

LAST = "| `asio_plan/commit_own_inserts.py`, extended |"
ROWS = [
    "| `android_port/section159_5.md` | The text of plan Section 159.5 (Oboe in place of AAudio itself) as appended. "
    "| Plan |",
    "| `android_port/append_section159_5.py` | Appends Section 159.5 at the end of the plan, inside Section 159, "
    "refusing if Section 159 is not the last section, if 159.5 exists or if the subsection holds a numbered item; "
    "appends only. | Historical |",
    "| `android_port/append_readme_rows_159_5.py` | These three rows. | Historical |",
]

p = Path("README.md")
data = p.read_bytes()
nl = b"\r\n" if b"\r\n" in data else b"\n"
text = data.decode("utf-8")
if "android_port/section159_5.md" in text:
    sys.exit("the rows are there already: nothing written")
lines = data.split(nl)
hits = [i for i, ln in enumerate(lines) if ln.decode("utf-8").startswith(LAST)]
if len(hits) != 1:
    sys.exit(f"the android_port block's last row occurs {len(hits)} times: nothing written")
at = hits[0] + 1
lines[at:at] = [r.encode("utf-8") for r in ROWS]
p.write_bytes(nl.join(lines))
print(f"inserted {len(ROWS)} rows after line {at}")
