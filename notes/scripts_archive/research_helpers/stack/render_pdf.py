"""Render PDF pages to PNG at dpi=160 (default) with PyMuPDF.

Run isolated:  python -I render_pdf.py <file.pdf> <outdir> [first last] [dpi]
Pages are 1-based and inclusive; default renders all pages.
Also:          python -I render_pdf.py --find <file.pdf> <regex>
prints page numbers whose extracted text matches (used only to locate pages).
PyMuPDF lives in the per-user site-packages, which -I excludes, so that one
folder is appended explicitly (the script dir and cwd stay off sys.path).
"""
import os
import re
import sys

sys.path.append(os.path.expandvars(r"%APPDATA%\Python\Python313\site-packages"))
import pymupdf  # noqa: E402

if sys.argv[1] == "--find":
    doc = pymupdf.open(sys.argv[2])
    rx = re.compile(sys.argv[3], re.I)
    print("page_count", doc.page_count)
    for i, page in enumerate(doc):
        t = page.get_text()
        if rx.search(t):
            print(i + 1)
    sys.exit(0)

pdf, outdir = sys.argv[1], sys.argv[2]
doc = pymupdf.open(pdf)
first = int(sys.argv[3]) if len(sys.argv) > 3 else 1
last = int(sys.argv[4]) if len(sys.argv) > 4 else doc.page_count
dpi = int(sys.argv[5]) if len(sys.argv) > 5 else 160
os.makedirs(outdir, exist_ok=True)
print("page_count", doc.page_count, "metadata", doc.metadata)
for i in range(first - 1, min(last, doc.page_count)):
    out = os.path.join(outdir, f"p{i + 1}.png")
    doc[i].get_pixmap(dpi=dpi).save(out)
    print(out)
