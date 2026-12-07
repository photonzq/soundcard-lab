"""Render all pages of a PDF as thumbnails into one contact-sheet PNG (to locate pages).

Usage: python -I contact_sheet.py <pdf> <out.png> [cols] [dpi]
"""
import sys, site
sys.path.append(site.getusersitepackages())
import pymupdf
from PIL import Image, ImageDraw

pdf, out = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 6
dpi = int(sys.argv[4]) if len(sys.argv) > 4 else 40
d = pymupdf.open(pdf)
ims = []
for i in range(d.page_count):
    pm = d[i].get_pixmap(dpi=dpi)
    im = Image.frombytes("RGB", (pm.width, pm.height), pm.samples)
    ImageDraw.Draw(im).text((3, 3), str(i), fill=(255, 0, 0))
    ims.append(im)
w = max(i.width for i in ims); h = max(i.height for i in ims)
rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (cols * w, rows * h), "white")
for k, im in enumerate(ims):
    sheet.paste(im, ((k % cols) * w, (k // cols) * h))
sheet.save(out)
print(out, sheet.size)
