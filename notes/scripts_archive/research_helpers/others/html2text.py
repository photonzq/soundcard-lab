"""Convert a saved HTML page to plain text lines (UTF-8) for grepping.

Usage: python -I html2text.py <in.html> <out.txt>
Each non-empty text fragment is written on its own line, prefixed by its line index.
"""
import html
import re
import sys


def main(src, dst):
    with open(src, encoding="utf-8", errors="replace") as f:
        s = f.read()
    s = re.sub(r"<script.*?</script>", "", s, flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", "", s, flags=re.S | re.I)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<[^>]+>", "\n", s)
    s = html.unescape(s)
    lines = [ln.strip() for ln in s.split("\n") if ln.strip()]
    with open(dst, "w", encoding="utf-8") as f:
        for i, ln in enumerate(lines):
            f.write(f"{i}: {ln}\n")
    print(f"{len(lines)} lines -> {dst}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
