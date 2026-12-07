"""Render PDF pages to PNG at a given dpi.

Usage: python -P render_pdf.py <file.pdf> <outdir> [first_page_1based] [last_page_1based] [dpi]
Also prints the page count. Pages outside the document are skipped.
"""
import os
import sys

import pymupdf


def main():
    pdf, outdir = sys.argv[1], sys.argv[2]
    first = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    last = int(sys.argv[4]) if len(sys.argv) > 4 else 6
    dpi = int(sys.argv[5]) if len(sys.argv) > 5 else 160
    os.makedirs(outdir, exist_ok=True)
    d = pymupdf.open(pdf)
    print("page_count", d.page_count)
    for i in range(first - 1, min(last, d.page_count)):
        out = os.path.join(outdir, f"p{i + 1}.png")
        d[i].get_pixmap(dpi=dpi).save(out)
        print(out)


if __name__ == "__main__":
    main()
