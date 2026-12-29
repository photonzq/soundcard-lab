"""Prints, from a test build of the manual (an HTML file that manual_check.py writes), the rendered text around each
occurrence of the given words, so that citations, bibliography entries, tables and references can be read as a reader
sees them (tags removed, entities decoded, non-breaking spaces shown as ordinary ones).

Usage:
    python rendered_text.py <file.html> <words> [<words> ...] [--width 300] [--max 3]
"""
import argparse
import html
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("file")
ap.add_argument("words", nargs="+")
ap.add_argument("--width", type=int, default=300)
ap.add_argument("--max", type=int, default=3)
args = ap.parse_args()

text = open(args.file, encoding="utf-8").read()
text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text, flags=re.S)
plain = html.unescape(re.sub(r"<[^>]+>", "", text)).replace("\u00a0", " ")
plain = re.sub(r"[ \t]*\n[ \t\n]*", " | ", plain)
for words in args.words:
    starts = [m.start() for m in re.finditer(re.escape(words), plain)]
    print(f"== {words!r}: {len(starts)} occurrence(s)")
    for start in starts[: args.max]:
        print("   ..." + plain[max(0, start - 40): start + args.width] + "...")
