import sys as _s; _s.stdout.reconfigure(encoding="utf-8", errors="replace")
import sys, hashlib, pymupdf
# usage: pdfinfo.py <pdf> [maxchars_per_page]
p = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 200
h = hashlib.sha256(open(p, 'rb').read()).hexdigest()
d = pymupdf.open(p)
print('FILE', p)
print('SHA256', h[:12], 'pages', d.page_count)
print('META', d.metadata)
for i in range(d.page_count):
    t = d[i].get_text().replace('\n', ' | ')
    print(f'--- PDF p{i+1}: {t[:n]}')
