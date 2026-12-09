import sys as _s; _s.stdout.reconfigure(encoding="utf-8", errors="replace")
import sys, pymupdf
d = pymupdf.open(sys.argv[1])
for p in sys.argv[2:]:
    print('=== PDF p', p); print(d[int(p)-1].get_text())
