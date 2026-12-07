"""Render selected 0-based pages of a PDF to PNG at a given dpi.

Usage: python -I render_pages.py <pdf> <outdir> <dpi> <idx> [<idx> ...]
Output names: <pdfstem>_p<idx>.png (idx is the 0-based PDF page index).
"""
import os
import site
import sys

sys.path.append(site.getusersitepackages())
import pymupdf  # noqa: E402


def main():
    pdf, outdir, dpi = sys.argv[1], sys.argv[2], int(sys.argv[3])
    idxs = [int(x) for x in sys.argv[4:]]
    os.makedirs(outdir, exist_ok=True)
    doc = pymupdf.open(pdf)
    stem = os.path.splitext(os.path.basename(pdf))[0]
    for i in idxs:
        if 0 <= i < doc.page_count:
            out = os.path.join(outdir, f"{stem}_p{i}.png")
            doc[i].get_pixmap(dpi=dpi).save(out)
            print(out)


if __name__ == "__main__":
    main()
