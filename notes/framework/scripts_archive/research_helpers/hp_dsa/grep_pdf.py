import sys as _s; _s.stdout.reconfigure(encoding="utf-8", errors="replace")
import sys, re, pymupdf
# usage: grep_pdf.py <pdf> <regex> [context_chars]
p, pat = sys.argv[1], sys.argv[2]
c = int(sys.argv[3]) if len(sys.argv) > 3 else 80
d = pymupdf.open(p)
rx = re.compile(pat, re.I)
for i in range(d.page_count):
    t = d[i].get_text().replace('\n', ' ')
    for m in rx.finditer(t):
        s = max(0, m.start() - c); e = min(len(t), m.end() + c)
        print(f'p{i+1}: ...{t[s:e]}...')
