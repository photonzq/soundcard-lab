"""Render chosen 0-based page indices of a PDF to PNG.
Usage: python -I render.py <pdf> <outdir> <prefix> <idx1,idx2,...> [dpi]
"""
import sys, os
import pymupdf

pdf, outdir, prefix, idxs = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
dpi = int(sys.argv[5]) if len(sys.argv) > 5 else 160
os.makedirs(outdir, exist_ok=True)
d = pymupdf.open(pdf)
for s in idxs.split(","):
    i = int(s)
    p = os.path.join(outdir, f"{prefix}_idx{i}.png")
    d[i].get_pixmap(dpi=dpi).save(p)
    print(p)
