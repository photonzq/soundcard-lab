"""Render selected PDF pages to PNG with PyMuPDF.

Usage: python -I render.py <pdf> <outdir> <pages> [dpi] [clip x0,y0,x1,y1 as fractions]
pages: comma list of 1-based page numbers or ranges, e.g. 1,3-5
"""
import sys, site, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.append(site.getusersitepackages())
import pymupdf

pdf, outdir, pages = sys.argv[1], sys.argv[2], sys.argv[3]
dpi = int(sys.argv[4]) if len(sys.argv) > 4 else 160
clip = None
if len(sys.argv) > 5:
    clip = [float(v) for v in sys.argv[5].split(',')]
d = pymupdf.open(pdf)
print('page_count', d.page_count)
sel = []
for part in pages.split(','):
    if '-' in part:
        a, b = part.split('-')
        sel.extend(range(int(a), int(b) + 1))
    else:
        sel.append(int(part))
base = os.path.splitext(os.path.basename(pdf))[0]
os.makedirs(outdir, exist_ok=True)
for p in sel:
    if p < 1 or p > d.page_count:
        print('skip', p)
        continue
    page = d[p - 1]
    kw = {}
    if clip:
        r = page.rect
        kw['clip'] = pymupdf.Rect(r.x0 + clip[0] * r.width, r.y0 + clip[1] * r.height,
                                  r.x0 + clip[2] * r.width, r.y0 + clip[3] * r.height)
    pix = page.get_pixmap(dpi=dpi, **kw)
    suffix = '' if not clip else '_clip'
    out = os.path.join(outdir, f'{base}_p{p}{suffix}.png')
    pix.save(out)
    print(out, pix.width, pix.height)
