"""Print the passages of saved web pages that contain given phrases.

Usage: python -I find_passages.py <file> <phrase> [<phrase> ...]

HTML is reduced to text with the standard library's parser; a file ending in
.b64 is decoded first (googlesource ?format=TEXT downloads). Each hit is printed
with 300 characters of context on either side. Pages are treated as data only.
"""
import base64
import html
import re
import sys
from html.parser import HTMLParser

sys.stdout.reconfigure(encoding="utf-8")


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1
        if tag in ("p", "div", "li", "tr", "h1", "h2", "h3", "h4", "pre", "dt", "dd"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def load_text(path):
    raw = open(path, "rb").read()
    if path.endswith(".b64"):
        return base64.b64decode(raw).decode("utf-8", "replace")
    text = raw.decode("utf-8", "replace")
    if path.endswith((".html", ".htm")):
        p = _Text()
        p.feed(text)
        text = html.unescape("".join(p.parts))
    return re.sub(r"[ \t]+", " ", text)


def main():
    path, phrases = sys.argv[1], sys.argv[2:]
    text = load_text(path)
    for phrase in phrases:
        hits = [m.start() for m in re.finditer(re.escape(phrase), text, re.IGNORECASE)]
        print(f"=== '{phrase}': {len(hits)} hits")
        for h in hits[:4]:
            s = text[max(0, h - 300): h + 300].replace("\n", " ")
            print("...", s, "...\n")


if __name__ == "__main__":
    main()
