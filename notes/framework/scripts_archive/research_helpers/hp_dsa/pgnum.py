import sys
import pymupdf
from PIL import Image
path, out = sys.argv[1], sys.argv[2]
pages = [int(x) for x in sys.argv[3].split(',')]
d = pymupdf.open(path)
ims = []
for p in pages:
    pg = d[p-1]; r = pg.rect
    for clip in (pymupdf.Rect(r.x0, r.y1 - r.height*0.07, r.x1, r.y1), pymupdf.Rect(r.x0, r.y0, r.x1, r.y0 + r.height*0.06)):
        pix = pg.get_pixmap(dpi=70, clip=clip)
        ims.append(Image.frombytes('RGB', (pix.width, pix.height), pix.samples))
w = max(i.width for i in ims); h = sum(i.height for i in ims)
M = Image.new('RGB', (w, h), 'white'); y = 0
for i in ims:
    M.paste(i, (0, y)); y += i.height
M.save(out); print(M.size)
