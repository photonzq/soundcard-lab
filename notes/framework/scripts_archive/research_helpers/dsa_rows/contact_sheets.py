"""Render PDF pages into 2x2 contact sheets (PNG) for reading.
Usage: python -P contact_sheets.py <pdf> <outdir> [zoom] [cols] [rows]
"""
import sys
import os
import pymupdf

pdf, outdir = sys.argv[1], sys.argv[2]
zoom = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
cols = int(sys.argv[4]) if len(sys.argv) > 4 else 2
rows = int(sys.argv[5]) if len(sys.argv) > 5 else 2
os.makedirs(outdir, exist_ok=True)
d = pymupdf.open(pdf)
n = d.page_count
per = cols * rows
for s in range(0, n, per):
    pix = [d[i].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)) for i in range(s, min(s + per, n))]
    w = max(p.width for p in pix)
    h = max(p.height for p in pix)
    sheet = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, w * cols, h * rows), False)
    sheet.clear_with(255)
    for k, p in enumerate(pix):
        if p.alpha:
            p = pymupdf.Pixmap(p, 0)
        if p.colorspace.n != 3:
            p = pymupdf.Pixmap(pymupdf.csRGB, p)
        x = (k % cols) * w
        y = (k // cols) * h
        p.set_origin(x, y)
        sheet.copy(p, p.irect)
    name = os.path.join(outdir, f"sheet_p{s + 1:03d}-{min(s + per, n):03d}.png")
    sheet.save(name)
    print(name)
