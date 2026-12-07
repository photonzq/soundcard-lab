"""Convert saved Daqarta HTML pages to plain text for reading.

Usage: python -I html2txt.py [--full] <html_file> [<html_file> ...]
By default prints only the page title and the main content cell
(from <td class="main"> up to the next feat/apps/foot cell), with
links shown as [text](href). --full prints the whole page.
Standard library only.
"""
import re
import sys
from html.parser import HTMLParser


class TextExtractor(HTMLParser):
    BLOCK = {"p", "br", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li",
             "tr", "table", "ul", "ol", "pre", "hr", "dt", "dd", "title",
             "blockquote", "center"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.href_stack = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
        if tag in self.BLOCK:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("* ")
        if tag == "a":
            self.href_stack.append(a.get("href"))
            self.parts.append("[")
        if tag == "img":
            alt = a.get("alt") or ""
            src = a.get("src") or ""
            self.parts.append(f"{{img:{src} {alt}}}")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag == "a":
            href = self.href_stack.pop() if self.href_stack else None
            self.parts.append(f"]({href})" if href else "]")
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.skip:
            return
        self.parts.append(data)


def to_text(fragment):
    p = TextExtractor()
    p.feed(fragment)
    out = "".join(p.parts)
    lines = [" ".join(line.split()) for line in out.splitlines()]
    cleaned = []
    blank = 0
    for line in lines:
        if not line:
            blank += 1
            if blank > 1:
                continue
        else:
            blank = 0
        cleaned.append(line)
    return "\n".join(cleaned).strip()


def convert(path, full=False):
    with open(path, "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    if full:
        return to_text(text)
    title = re.search(r"<title>(.*?)</title>", text, re.S | re.I)
    title = " ".join(title.group(1).split()) if title else "(no title)"
    nav = re.search(r'<div class="helpnav">(.*?)</div>', text, re.S | re.I)
    navtxt = to_text(nav.group(1)).replace("\n", " ") if nav else ""
    m = re.search(r'<td class="main">', text, re.I)
    if not m:
        return f"TITLE: {title}\n(no main cell)\n" + to_text(text)
    rest = text[m.end():]
    ends = [rest.find(s) for s in ('<td class="feat"', '<td class="apps"',
                                    '<td class="foot"')]
    ends = [e for e in ends if e >= 0]
    body = rest[:min(ends)] if ends else rest
    return f"TITLE: {title}\nNAV: {navtxt}\n" + to_text(body)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    full = False
    if args and args[0] == "--full":
        full = True
        args = args[1:]
    for path in args:
        print(f"===== {path} =====")
        print(convert(path, full))
        print()
