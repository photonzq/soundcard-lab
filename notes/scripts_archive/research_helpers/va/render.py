"""Render PDF pages to PNG with PyMuPDF.

Usage: python -I render.py <file.pdf> <outdir> <first_index0> <last_index0_inclusive> [dpi]
Output files are named p<index0+1>.png (1-based PDF page number).
"""
import sys
import os

# -I drops the user site-packages folder where PyMuPDF lives; append it explicitly.
sys.path.append(os.path.join(os.environ.get("APPDATA", ""), "Python", "Python313", "site-packages"))
import pymupdf  # noqa: E402

pdf, outdir, a, b = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
dpi = int(sys.argv[5]) if len(sys.argv) > 5 else 160
os.makedirs(outdir, exist_ok=True)
d = pymupdf.open(pdf)
b = min(b, d.page_count - 1)
for i in range(a, b + 1):
    out = os.path.join(outdir, f"p{i+1}.png")
    d[i].get_pixmap(dpi=dpi).save(out)
print(f"rendered {a}..{b} of {d.page_count} pages from {os.path.basename(pdf)} at {dpi} dpi into {outdir}")
