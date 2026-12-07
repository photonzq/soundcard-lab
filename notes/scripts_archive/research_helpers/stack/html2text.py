"""Convert saved HTML pages to plain text for grepping.

Usage: python -I html2text.py <file1.html> [<file2.html> ...]
Writes <file>.txt next to each input. Standard library only.
Script/style/nav content is dropped; block elements become line breaks.
"""
import sys
import html
from html.parser import HTMLParser

BLOCK = {"p", "div", "br", "li", "ul", "ol", "tr", "td", "th", "table", "h1", "h2",
         "h3", "h4", "h5", "h6", "pre", "section", "article", "dt", "dd", "dl",
         "blockquote", "header", "footer", "hr"}
SKIP = {"script", "style", "noscript", "svg"}


class Extract(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip += 1
        if tag in BLOCK:
            self.out.append("\n")
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.out.append("#" * int(tag[1]) + " ")

    def handle_endtag(self, tag):
        if tag in SKIP and self.skip:
            self.skip -= 1
        if tag in BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def convert(path):
    raw = open(path, "rb").read()
    text = raw.decode("utf-8", errors="replace")
    p = Extract()
    p.feed(text)
    s = "".join(p.out)
    s = html.unescape(s)
    lines = [" ".join(l.split()) for l in s.splitlines()]
    cleaned = []
    blank = False
    for l in lines:
        if not l:
            if not blank:
                cleaned.append("")
            blank = True
        else:
            cleaned.append(l)
            blank = False
    out = path.rsplit(".", 1)[0] + ".txt"
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(cleaned))
    return out, len(cleaned)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        try:
            o, n = convert(p)
            print(f"{o}\t{n} lines")
        except Exception as e:  # report and continue
            print(f"FAILED {p}: {e}")
