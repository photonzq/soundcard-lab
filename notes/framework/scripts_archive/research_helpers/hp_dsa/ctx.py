import sys, re
import pymupdf
path, term = sys.argv[1], sys.argv[2]
pages = [int(x) for x in sys.argv[3].split(',')]
w = int(sys.argv[4]) if len(sys.argv) > 4 else 80
d = pymupdf.open(path)
for p in pages:
    t = d[p - 1].get_text().replace('\n', ' ')
    for m in re.finditer(re.escape(term), t):
        print(p, '...', t[max(0, m.start() - w):m.end() + w], '...')
