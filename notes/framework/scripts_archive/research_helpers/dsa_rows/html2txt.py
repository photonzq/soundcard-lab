"""Convert saved HTML files to plain text (stdlib only). Writes <name>.txt next to an output dir.
Usage: python -I html2txt.py <outdir> <file1.htm> [file2 ...]
"""
import sys, os, re, html
from html.parser import HTMLParser

class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out = []
        self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        if tag in ("p", "br", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "pre", "td", "th"):
            self.out.append("\n")
        if tag == "title":
            self.out.append("TITLE: ")
    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1
        if tag in ("p", "h1", "h2", "h3", "h4", "title", "li"):
            self.out.append("\n")
    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)

outdir = sys.argv[1]
os.makedirs(outdir, exist_ok=True)
for f in sys.argv[2:]:
    raw = open(f, "rb").read().decode("utf-8", "replace")
    p = P(); p.feed(raw)
    t = "".join(p.out)
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n\n", t)
    name = os.path.splitext(os.path.basename(f))[0] + ".txt"
    open(os.path.join(outdir, name), "w", encoding="utf-8").write(t)
    print(name, len(t))
