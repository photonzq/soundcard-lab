"""Render PDF pages to PNG with PyMuPDF (run with python -I).

Usage:
    python -I render_pdf.py <file.pdf> <outdir> [first_page] [last_page] [dpi]

Pages are 1-based and inclusive. PyMuPDF lives in the user site-packages,
which isolated mode (-I) excludes, so that one directory is appended
explicitly; nothing is loaded from the current or the script directory.
"""
import os
import sys

USER_SITE = os.path.join(os.environ.get('APPDATA', ''), 'Python', 'Python313', 'site-packages')
if USER_SITE not in sys.path:
    sys.path.append(USER_SITE)

import pymupdf  # noqa: E402


def main():
    pdf, outdir = sys.argv[1], sys.argv[2]
    d = pymupdf.open(pdf)
    first = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    last = int(sys.argv[4]) if len(sys.argv) > 4 else d.page_count
    dpi = int(sys.argv[5]) if len(sys.argv) > 5 else 160
    last = min(last, d.page_count)
    os.makedirs(outdir, exist_ok=True)
    print('page_count', d.page_count)
    print('metadata', d.metadata)
    for i in range(first - 1, last):
        out = os.path.join(outdir, f'p{i + 1}.png')
        d[i].get_pixmap(dpi=dpi).save(out)
        print('saved', out)


if __name__ == '__main__':
    main()
