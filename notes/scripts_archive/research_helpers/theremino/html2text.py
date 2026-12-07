"""Convert a saved HTML page to plain text, keeping link targets.

Usage: python -I html2text.py <in.html> <out.txt>
Links are written as [text](href) so download URLs stay visible.
"""
import sys
import html
from html.parser import HTMLParser


class Extract(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg"}
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
             "section", "article", "table", "ul", "ol", "pre", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.skip = 0
        self.href = None
        self.linktext = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in self.SKIP:
            self.skip += 1
            return
        if tag in self.BLOCK:
            self.out.append("\n")
        if tag in ("h1", "h2", "h3", "h4"):
            self.out.append("#" * int(tag[1]) + " ")
        if tag == "a":
            self.href = a.get("href")
            self.linktext = []
        if tag == "img":
            alt = a.get("alt") or ""
            src = a.get("src") or ""
            self.out.append(f" [img alt='{alt}' src='{src}'] ")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if tag == "a" and self.href is not None:
            text = "".join(self.linktext).strip()
            self.out.append(f"[{text}]({self.href})")
            self.href = None
            self.linktext = []
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if self.skip:
            return
        if self.href is not None:
            self.linktext.append(data)
        else:
            self.out.append(data)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, "r", encoding="utf-8", errors="replace") as f:
        raw = f.read()
    p = Extract()
    p.feed(raw)
    text = "".join(p.out)
    lines = [ln.rstrip() for ln in text.splitlines()]
    cleaned = []
    blank = 0
    for ln in lines:
        if ln.strip() == "":
            blank += 1
            if blank > 1:
                continue
        else:
            blank = 0
        cleaned.append(ln)
    with open(dst, "w", encoding="utf-8") as f:
        f.write("\n".join(cleaned))
    print(f"wrote {dst}: {len(cleaned)} lines")


if __name__ == "__main__":
    main()
