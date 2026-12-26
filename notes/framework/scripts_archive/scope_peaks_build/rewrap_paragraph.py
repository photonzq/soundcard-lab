"""Wrap one paragraph of a Markdown note again at 120 columns without breaking inside inline mathematics ($...$),
whose spaces stand as no-break spaces while the paragraph is wrapped. The paragraph is the one that starts with the
text given, which must occur exactly once at the start of a line; it ends at the next blank line. A list item's
continuation lines keep the item's indent.

    python rewrap_paragraph.py <note.md> "<the paragraph's first words>" [width]
"""
import re
import sys
import textwrap
from pathlib import Path

path, first = Path(sys.argv[1]), sys.argv[2]
width = int(sys.argv[3]) if len(sys.argv) > 3 else 120
text = path.read_text(encoding="utf-8")
starts = [m.start() for m in re.finditer("^" + re.escape(first), text, flags=re.M)]
if len(starts) != 1:
    sys.exit(f"the paragraph's first words found {len(starts)} times at a line's start")
start = starts[0]
end = text.find("\n\n", start)
end = len(text) if end < 0 else end
lines = text[start:end].split("\n")
indent = "  " if lines[0].startswith("- ") else ""
para = " ".join(line.strip() for line in lines)
NBSP = "\u00a0"
if NBSP in para:
    sys.exit("the paragraph holds a no-break space already")
para = re.sub(r"(?<![\\$])\$(?!\$)(.+?)(?<![\\$])\$(?!\$)", lambda m: m.group(0).replace(" ", NBSP), para)
wrapped = textwrap.fill(para, width=width, subsequent_indent=indent, break_long_words=False, break_on_hyphens=False)
wrapped = wrapped.replace(NBSP, " ")
text = text[:start] + wrapped + text[end:]
path.write_text(text, encoding="utf-8", newline="\n")
longest = max(len(line) for line in wrapped.split("\n"))
print(f"{path.name}: the paragraph wrapped again, {wrapped.count(chr(10)) + 1} lines, the longest {longest} characters")
