"""Locate pages in a PDF whose extracted text matches a regex (used only to pick pages to render).
Usage: python -I pdfgrep.py <pdf> <regex> [context_chars]
"""
import sys, re, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import pymupdf

pdf, pat = sys.argv[1], sys.argv[2]
ctx = int(sys.argv[3]) if len(sys.argv) > 3 else 80
rx = re.compile(pat, re.I)
d = pymupdf.open(pdf)
print(f"# {pdf}: {d.page_count} pages")
for i in range(d.page_count):
    t = d[i].get_text().replace("\n", " ")
    hits = list(rx.finditer(t))
    if hits:
        print(f"idx {i}: {len(hits)} hit(s)")
        for m in hits[:4]:
            s = max(0, m.start() - ctx); e = min(len(t), m.end() + ctx)
            print("   ...", t[s:e].strip(), "...")
