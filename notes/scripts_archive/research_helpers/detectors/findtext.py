"""Locate pages in a PDF whose text matches a regex (case-insensitive).

Usage: python -I findtext.py <pdf> <regex> [context_chars]
Prints page number (1-based) and a short context for each hit. Used only to
locate pages worth rendering.
"""
import sys, site, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.append(site.getusersitepackages())
import pymupdf

pdf, pat = sys.argv[1], sys.argv[2]
ctx = int(sys.argv[3]) if len(sys.argv) > 3 else 80
d = pymupdf.open(pdf)
print('page_count', d.page_count)
rx = re.compile(pat, re.I)
for i, page in enumerate(d):
    t = page.get_text()
    for m in rx.finditer(t):
        a, b = max(0, m.start() - ctx), min(len(t), m.end() + ctx)
        print(f'p{i+1}:', t[a:b].replace('\n', ' '))
