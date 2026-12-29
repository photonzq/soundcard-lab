"""Finds the pages of a PDF that hold given words, and renders chosen pages to PNG for reading, as a source of the
manual is read before it is cited (the text extraction only finds the pages; the rendered pages are what is read).

Usage:
    python pdf_pages.py <file.pdf> find <word> [<word> ...]        the 0-based page indices holding every word
    python pdf_pages.py <file.pdf> render <out folder> <i> [<i> ...] [--dpi 160]   pages i (0-based) to p<i+1>.png

Run with -I on a downloaded file, from a folder other than the file's.
"""
import sys
from pathlib import Path

import pymupdf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # -E ignores PYTHONIOENCODING; PDFs hold any character
doc = pymupdf.open(sys.argv[1])
cmd = sys.argv[2]
if cmd == "find":
    words = [w.lower() for w in sys.argv[3:]]
    print(f"{doc.page_count} pages")
    for i in range(doc.page_count):
        text = doc[i].get_text().lower()
        if all(w in text for w in words):
            first = " ".join(text.split())[:90]
            print(f"  index {i} (page {i + 1} of the file): {first}")
elif cmd == "render":
    out = Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    args = sys.argv[4:]
    dpi = 160
    if "--dpi" in args:
        k = args.index("--dpi")
        dpi = int(args[k + 1])
        args = args[:k] + args[k + 2:]
    for a in args:
        i = int(a)
        doc[i].get_pixmap(dpi=dpi).save(str(out / f"p{i + 1}.png"))
        print(f"  saved p{i + 1}.png (index {i})")
