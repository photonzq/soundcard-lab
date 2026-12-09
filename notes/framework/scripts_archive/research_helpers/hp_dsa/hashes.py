import sys as _s; _s.stdout.reconfigure(encoding="utf-8", errors="replace")
import sys, hashlib, glob, os, pymupdf
pymupdf.TOOLS.mupdf_display_errors(False)
for p in sorted(glob.glob(sys.argv[1] + '/*/*.pdf')):
    h = hashlib.sha256(open(p, 'rb').read()).hexdigest()[:12]
    try:
        n = pymupdf.open(p).page_count
    except Exception as e:
        n = 'ERR'
    print(f'{h}  {n:>4}  {os.path.getsize(p):>10}  {p.replace(chr(92), "/")}')
