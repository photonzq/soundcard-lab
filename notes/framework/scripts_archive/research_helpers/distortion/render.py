import sys
import site; sys.path.append(site.getusersitepackages())  # PyMuPDF is installed in the user site
import os, pymupdf
path, outdir, pages = sys.argv[1], sys.argv[2], sys.argv[3]
dpi = int(sys.argv[4]) if len(sys.argv) > 4 else 160
os.makedirs(outdir, exist_ok=True)
d = pymupdf.open(path)
idx = []
for part in pages.split(","):
    if "-" in part:
        a, b = part.split("-"); idx += list(range(int(a), int(b)+1))
    else:
        idx.append(int(part))
for i in idx:
    f = os.path.join(outdir, f"p{i:03d}.png")
    d[i].get_pixmap(dpi=dpi).save(f)
    print(f)
