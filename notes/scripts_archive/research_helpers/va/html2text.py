"""Convert saved HTML pages to plain text (with link targets) for reading.

Usage: python -I html2text.py <file.html> [<file2.html> ...]
Writes nothing; prints text to stdout. Link hrefs are shown in [brackets].
"""
import sys
import re
import html
from html.parser import HTMLParser


class TextExtractor(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
             "section", "article", "header", "footer", "table", "ul", "ol",
             "dt", "dd", "pre", "blockquote", "main", "nav", "figure", "figcaption"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.skip = 0
        self.href_stack = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
            return
        if tag in self.BLOCK:
            self.out.append("\n")
        if tag in ("h1", "h2", "h3", "h4"):
            self.out.append("#" * int(tag[1]) + " ")
        if tag == "li":
            self.out.append("- ")
        if tag == "a":
            self.href_stack.append(a.get("href"))
        if tag == "img":
            alt = a.get("alt") or ""
            src = a.get("src") or ""
            self.out.append(f"[img alt='{alt}' src='{src}']")
        if tag == "meta" and a.get("name") in ("description", "author", "keywords", "generator"):
            self.out.append(f"\n[meta {a.get('name')}: {a.get('content')}]\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
            return
        if tag == "a":
            href = self.href_stack.pop() if self.href_stack else None
            if href:
                self.out.append(f" [{href}]")
        if tag in self.BLOCK:
            self.out.append("\n")
        if tag in ("td", "th"):
            self.out.append(" | ")

    def handle_data(self, data):
        if self.skip:
            return
        self.out.append(data)

    def handle_comment(self, data):
        self.out.append(f"\n[HTML comment: {data.strip()}]\n")


def convert(path):
    raw = open(path, "rb").read()
    m = re.search(rb'charset=["\']?([A-Za-z0-9_\-]+)', raw[:4000])
    enc = m.group(1).decode() if m else "utf-8"
    try:
        txt = raw.decode(enc)
    except Exception:
        txt = raw.decode("latin-1")
    p = TextExtractor()
    p.feed(txt)
    s = "".join(p.out)
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n\n", s)
    return s.strip()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for f in sys.argv[1:]:
        print("=" * 30, f)
        print(convert(f))
