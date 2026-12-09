import sys as _s; _s.stdout.reconfigure(encoding="utf-8", errors="replace")
import sys, re, glob, os, pymupdf
# usage: find_models.py <pdf>...   prints pages mentioning each model (text layer, for locating only)
pats = {'35660A': re.compile(r'35660\s*A'), '35665A': re.compile(r'35665\s*A'), '35670A': re.compile(r'35670\s*A'),
        '35680A': re.compile(r'35680\s*A')}
for p in sys.argv[1:]:
    try:
        d = pymupdf.open(p)
    except Exception as e:
        print(os.path.basename(p), 'ERR', e); continue
    hits = {k: [] for k in pats}
    ntext = 0
    for i in range(d.page_count):
        t = d[i].get_text()
        if t.strip():
            ntext += 1
        for k, rx in pats.items():
            n = len(rx.findall(t))
            if n:
                hits[k].append((i + 1, n))
    print(os.path.basename(p), 'pages', d.page_count, 'pages_with_text', ntext)
    for k, v in hits.items():
        if v:
            top = sorted(v, key=lambda x: -x[1])[:8]
            print('  ', k, 'npages', len(v), 'first', v[:6], 'top', top)
