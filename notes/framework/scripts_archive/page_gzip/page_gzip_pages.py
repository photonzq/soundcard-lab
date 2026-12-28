"""What each page loads, raw and as the gateway now sends it with gzip (framework_plan.md, Section 43.3, item 2): the
files of each page found as web_release_numbers.py finds them (its HTML, the scripts and style sheets it names under
/static/; the fonts, cached a day, left out), their sizes from page_gzip_sizes.exe's table (the gateway's own
compression, zlib-ng at level 6), summed per page; then every HTML, script and style sheet together.

    python page_gzip_pages.py <repository root> <sizes.tsv>"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1])
WEB = ROOT / "frontend" / "web"
sizes = {}
for line in pathlib.Path(sys.argv[2]).read_text(encoding="utf-8").splitlines():
    path, raw, gz = line.split("\t")
    sizes[path] = (int(raw), int(gz))

print("page | files | raw KiB | gzip KiB | gzip share")
rows = []
for html in sorted(WEB.glob("*.html")):
    text = html.read_text(encoding="utf-8")
    files = [html.name] + re.findall(r'<script[^>]+src="/static/([^"]+)"', text) + \
        re.findall(r'<link[^>]+href="/static/([^"]+\.css)"', text)
    known = [f for f in files if f in sizes]
    raw = sum(sizes[f][0] for f in known)
    gz = sum(sizes[f][1] for f in known)
    rows.append((html.name, len(known), raw, gz))
    print(f"{html.name} | {len(known)} | {raw / 1024:.1f} | {gz / 1024:.1f} | {100 * gz / raw:.0f} %")
raw_all = sum(r for r, g in sizes.values())
gz_all = sum(g for r, g in sizes.values())
print(f"all {len(sizes)} files: raw {raw_all / 1024:.1f} KiB, gzip {gz_all / 1024:.1f} KiB ({100 * gz_all / raw_all:.0f} %)")
