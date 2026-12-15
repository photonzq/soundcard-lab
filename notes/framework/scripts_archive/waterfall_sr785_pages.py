"""Finds the pages of the SR785's manual that hold its waterfall's scrolling, angles and hidden lines, so that they
could be rendered and read for plan Section 80: prints each page's index (from 0) with the phrases found. Argument: the
path of SR785m.pdf (notes/framework/sources/sr785/). Run with python -P, since the manual is a downloaded file."""
import sys

import pymupdf

d = pymupdf.open(sys.argv[1])
keys = ("fast angles", "hidden lines", "scroll fast enough", "constant frequency", "graphics architecture", "behind")
for i in range(d.page_count):
    low = d[i].get_text().lower().replace("\n", " ")
    hits = [k for k in keys if k in low]
    if hits:
        print(i, hits)
