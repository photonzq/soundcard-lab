"""Locate pages in a PDF whose extracted text matches any of the given regexes.

Used only to decide which pages to render; the rendered images are what is read.
Usage: python -I locate.py <file.pdf> <regex1> [<regex2> ...]
Prints: 0-based index, 1-based page number, matched terms, short context.
"""
import sys
import os
import re

# -I drops the user site-packages folder where PyMuPDF lives; append it explicitly.
sys.path.append(os.path.join(os.environ.get("APPDATA", ""), "Python", "Python313", "site-packages"))
import pymupdf  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
pdf = sys.argv[1]
pats = [re.compile(p, re.I) for p in sys.argv[2:]]
d = pymupdf.open(pdf)
for i in range(d.page_count):
    t = d[i].get_text()
    hits = []
    for p in pats:
        for m in p.finditer(t):
            s = max(0, m.start() - 50)
            e = min(len(t), m.end() + 50)
            hits.append((p.pattern, t[s:e].replace("\n", " ")))
    if hits:
        print(f"idx {i} (page {i+1}): " + " || ".join(f"[{h[0]}] ...{h[1]}..." for h in hits[:4]))
