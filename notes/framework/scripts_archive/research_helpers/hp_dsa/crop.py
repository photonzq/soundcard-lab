import sys
import pymupdf
path, p, out, x0, y0, x1, y1, dpi = sys.argv[1], int(sys.argv[2]), sys.argv[3], *map(float, sys.argv[4:8]), int(sys.argv[8])
d = pymupdf.open(path); pg = d[p-1]; r = pg.rect
clip = pymupdf.Rect(r.x0 + x0*r.width, r.y0 + y0*r.height, r.x0 + x1*r.width, r.y0 + y1*r.height)
pg.get_pixmap(dpi=dpi, clip=clip).save(out); print('ok', r)
