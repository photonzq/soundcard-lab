"""Prints the lines of a note longer than its limit, counted in characters, not bytes.

The notes keep their lines to 120 characters. awk in Git's shell counts bytes, so a line with "·" or "°" reads
longer there than it is; this reads the file as UTF-8 and counts characters.

Usage, from anywhere:

    python line_lengths.py FILE[:FIRST-LAST] [FILE[:FIRST-LAST] ...] [--limit 120]

FIRST and LAST are 1-based line numbers, both included; without them the whole file is read. Prints each long line's
file, number and length, then "checked".
"""
import argparse
import re
import sys

ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("targets", nargs="+", help="FILE or FILE:FIRST-LAST")
ap.add_argument("--limit", type=int, default=120)
args = ap.parse_args()

for target in args.targets:
    m = re.fullmatch(r"(.+):(\d+)-(\d+)", target)  # a span at the end; a drive's colon is not followed by digits
    name = m.group(1) if m else target
    lines = open(name, encoding="utf-8").read().split("\n")
    first, last = (int(m.group(2)), int(m.group(3))) if m else (1, len(lines))
    for i in range(first - 1, min(last, len(lines))):
        if len(lines[i]) > args.limit:
            print(f"{name} {i + 1} {len(lines[i])}")
print("checked")
sys.exit(0)
