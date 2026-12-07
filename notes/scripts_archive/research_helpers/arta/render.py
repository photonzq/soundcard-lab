"""Render selected PDF pages (0-based indices) to PNG.

Usage: python -I render.py <file.pdf> <outdir> <spec> [dpi]
  spec: comma-separated 0-based indices or ranges, e.g. "0-5,12,40-44"
Files are written as <outdir>/p<index+1>.png (1-based file names = PDF page number).
"""
import os
import sys
import site
# -I excludes the user site directory, where PyMuPDF is installed; add it explicitly.
sys.path.append(site.getusersitepackages())
import pymupdf


def parse(spec, n):
    out = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-")
            out.extend(range(int(a), min(int(b), n - 1) + 1))
        else:
            i = int(part)
            if i < n:
                out.append(i)
    return out


def main():
    fn, outdir, spec = sys.argv[1], sys.argv[2], sys.argv[3]
    dpi = int(sys.argv[4]) if len(sys.argv) > 4 else 160
    os.makedirs(outdir, exist_ok=True)
    d = pymupdf.open(fn)
    for i in parse(spec, d.page_count):
        p = os.path.join(outdir, "p%d.png" % (i + 1))
        d[i].get_pixmap(dpi=dpi).save(p)
        print(p)


if __name__ == "__main__":
    main()
