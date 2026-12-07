"""Small PDF helpers (PyMuPDF), run with python -P from the scripts folder.

  info   <pdf>                         page count and metadata
  render <pdf> <outdir> <first> <last> render 0-based pages first..last at 160 dpi
  text   <pdf> <outtxt>                dump page texts (for locating pages only)
"""
import os
import sys

import pymupdf


def info(path):
    d = pymupdf.open(path)
    print(os.path.basename(path), "pages:", d.page_count)
    for k, v in d.metadata.items():
        if v:
            print("  ", k, ":", v)


def render(path, outdir, first, last, dpi=160):
    d = pymupdf.open(path)
    os.makedirs(outdir, exist_ok=True)
    last = min(last, d.page_count - 1)
    for i in range(first, last + 1):
        out = os.path.join(outdir, f"p{i + 1:03d}_idx{i:03d}.png")
        d[i].get_pixmap(dpi=dpi).save(out)
    print(f"rendered idx {first}..{last} of {d.page_count} to {outdir}")


def text(path, outtxt):
    d = pymupdf.open(path)
    with open(outtxt, "w", encoding="utf-8") as f:
        for i, p in enumerate(d):
            f.write(f"\n===== PDF index {i} (page {i + 1}) =====\n")
            f.write(p.get_text())
    print("wrote", outtxt)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "info":
        for p in sys.argv[2:]:
            info(p)
    elif cmd == "render":
        dpi = int(sys.argv[6]) if len(sys.argv) > 6 else 160
        render(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), dpi)
    elif cmd == "text":
        text(sys.argv[2], sys.argv[3])
