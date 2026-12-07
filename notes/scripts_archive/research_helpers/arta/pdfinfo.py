"""Print page count, metadata, outline and a short per-page text head for PDFs.

Usage: python -I pdfinfo.py <file.pdf> [--heads N] [--grep REGEX]
  --heads N   print the first N characters of text of every page (for locating pages)
  --grep RE   print 0-based page indices whose text matches RE (case-insensitive)
The text is only used to locate pages; pages are read from renders.
"""
import sys
import re
import site
# -I excludes the user site directory, where PyMuPDF is installed; add it explicitly.
sys.path.append(site.getusersitepackages())
import pymupdf


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    fn = args[0]
    heads = 0
    grep = None
    if "--heads" in args:
        heads = int(args[args.index("--heads") + 1])
    if "--grep" in args:
        grep = args[args.index("--grep") + 1]
    d = pymupdf.open(fn)
    print("FILE", fn)
    print("pages", d.page_count)
    print("metadata", d.metadata)
    toc = d.get_toc()
    if toc:
        print("OUTLINE (level, title, 1-based page):")
        for lvl, title, pg in toc:
            print("  " * (lvl - 1), lvl, title, pg)
    if heads:
        for i in range(d.page_count):
            t = " ".join(d[i].get_text().split())
            print("[idx %d] %s" % (i, t[:heads]))
    if grep:
        rx = re.compile(grep, re.I)
        for i in range(d.page_count):
            t = d[i].get_text()
            for m in rx.finditer(t):
                s = max(0, m.start() - 80)
                e = min(len(t), m.end() + 80)
                print("[idx %d] ...%s..." % (i, " ".join(t[s:e].split())))


if __name__ == "__main__":
    main()
