"""Convert a saved HTML page to plain text and list its links.

Usage: python -I html2text.py <file.htm> [<file2.htm> ...]
Prints the visible text (tags stripped, whitespace collapsed per line)
followed by a list of href targets with their anchor text.
"""
import sys
import re
import html
from html.parser import HTMLParser


class TextAndLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines = []
        self.cur = []
        self.links = []
        self._in_a = False
        self._a_href = None
        self._a_text = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in ("script", "style"):
            self._skip += 1
        if t in ("br", "p", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "td", "th", "hr"):
            self._flush()
        if t == "a":
            d = dict(attrs)
            self._in_a = True
            self._a_href = d.get("href")
            self._a_text = []
        if t == "img":
            d = dict(attrs)
            self.cur.append("[img src=%s alt=%s]" % (d.get("src"), d.get("alt")))

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("script", "style"):
            self._skip = max(0, self._skip - 1)
        if t == "a" and self._in_a:
            self.links.append((self._a_href, " ".join("".join(self._a_text).split())))
            self._in_a = False
        if t in ("p", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table"):
            self._flush()

    def handle_data(self, data):
        if self._skip:
            return
        self.cur.append(data)
        if self._in_a:
            self._a_text.append(data)

    def _flush(self):
        s = " ".join("".join(self.cur).split())
        if s:
            self.lines.append(s)
        self.cur = []

    def close(self):
        super().close()
        self._flush()


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for fn in sys.argv[1:]:
        raw = open(fn, "rb").read()
        # try utf-8, fall back to cp1250 / latin-1
        for enc in ("utf-8", "cp1250", "latin-1"):
            try:
                txt = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        p = TextAndLinks()
        p.feed(txt)
        p.close()
        print("=" * 30, fn, "=" * 30)
        for ln in p.lines:
            print(ln)
        print("-" * 10, "LINKS", "-" * 10)
        for href, text in p.links:
            print("%s  ->  %s" % (text, href))


if __name__ == "__main__":
    main()
