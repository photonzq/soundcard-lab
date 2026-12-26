"""Adds the rows of a text file (one table row per line) to this archive's README.md right after the row that starts
with the given prefix, in the README's own line endings. Refuses unless that row occurs exactly once and the first of
the new rows is not there yet. Run from the archive's folder (notes/framework/scripts_archive). (Used from plan
Section 159.7 on; earlier rows had scripts of their own.)

Usage: python android_port/add_readme_rows.py <rows file> "<prefix of the row to follow>"
"""
import sys
from pathlib import Path

rows_file, after = sys.argv[1], sys.argv[2]
rows = [r for r in Path(rows_file).read_text(encoding="utf-8").replace("\r\n", "\n").split("\n") if r.strip()]
p = Path("README.md")
data = p.read_bytes()
nl = b"\r\n" if b"\r\n" in data else b"\n"
if rows[0].encode("utf-8") in data:
    sys.exit("the first row is there already: nothing written")
lines = data.split(nl)
hits = [i for i, ln in enumerate(lines) if ln.decode("utf-8").startswith(after)]
if len(hits) != 1:
    sys.exit(f"the row to follow occurs {len(hits)} times: nothing written")
at = hits[0] + 1
lines[at:at] = [r.encode("utf-8") for r in rows]
p.write_bytes(nl.join(lines))
print(f"inserted {len(rows)} rows after line {at}")
