"""Finds the pages of ARTA's user manual that speak of its waterfalls and cumulative spectral decay, so that they could
be rendered and read for plan Section 80: prints each page's index (from 0) with the words found and the last number
standing alone on it, the printed page as a rule. Argument: the path of ARTA-user-manual.pdf
(notes/sources/arta/). Run with python -P, since the manual is a downloaded file."""
import sys

import pymupdf

d = pymupdf.open(sys.argv[1])
print("pages", d.page_count)
for i in range(d.page_count):
    t = d[i].get_text()
    low = t.lower()
    hits = [k for k in ("bunton", "waterfall", "cumulative spectral", "hidden", "copper", "jet") if k in low]
    if hits:
        nums = [l.strip() for l in t.splitlines() if l.strip().isdigit()]
        print(i, hits, "printed?", nums[-1:] if nums else None)
