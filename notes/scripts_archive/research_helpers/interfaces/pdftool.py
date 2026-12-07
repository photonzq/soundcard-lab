"""Helper: locate pages by keyword and render pages to PNG (PyMuPDF).

Usage:
  python -I pdftool.py info <pdf>
  python -I pdftool.py find <pdf> <kw1> [<kw2> ...]      (case-insensitive; prints 0-based index)
  python -I pdftool.py render <pdf> <outprefix> <i0,i1,...> [dpi]
  python -I pdftool.py text <pdf> <i>
"""
import sys, site
sys.path.append(site.getusersitepackages())
import pymupdf


def main():
    cmd, pdf = sys.argv[1], sys.argv[2]
    d = pymupdf.open(pdf)
    if cmd == "info":
        print("pages", d.page_count, d.metadata)
        # print page labels if any
        try:
            labs = [d[i].get_label() for i in range(min(d.page_count, 5))]
            print("labels(first5)", labs)
        except Exception as e:
            print("nolabels", e)
    elif cmd == "find":
        kws = [k.lower() for k in sys.argv[3:]]
        for i in range(d.page_count):
            t = d[i].get_text().lower()
            hits = [k for k in kws if k in t]
            if hits:
                print(i, hits)
    elif cmd == "render":
        out = sys.argv[3]
        idx = [int(x) for x in sys.argv[4].split(",")]
        dpi = int(sys.argv[5]) if len(sys.argv) > 5 else 160
        for i in idx:
            fn = f"{out}_p{i}.png"
            d[i].get_pixmap(dpi=dpi).save(fn)
            print(fn)
    elif cmd == "text":
        print(d[int(sys.argv[3])].get_text())


if __name__ == "__main__":
    main()
