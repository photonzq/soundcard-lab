import sys as _s; _s.stdout.reconfigure(encoding="utf-8", errors="replace")
import sys, os, pymupdf
# usage: render.py <pdf> <outdir> <prefix> <first_1based> <last_1based> [dpi]
p, outdir, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
a, b = int(sys.argv[4]), int(sys.argv[5])
dpi = int(sys.argv[6]) if len(sys.argv) > 6 else 160
os.makedirs(outdir, exist_ok=True)
d = pymupdf.open(p)
for i in range(a - 1, min(b, d.page_count)):
    f = os.path.join(outdir, f'{prefix}_p{i+1}.png')
    d[i].get_pixmap(dpi=dpi).save(f)
    print(f)
