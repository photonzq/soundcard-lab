"""Inventory of the information bubbles written into the pages (frontend/web/*.html, elements of class info-pop), for
choosing which to rewrite in the headed form of framework_plan.md, Sections 78.4 and 78.5: for each, the page, the id,
the length of its text (tags dropped, MathML counted as the text it shows), its inline and block equations, whether
it already has heads or items, and its first words. Sorted longest first; prints a Markdown table. Bubbles that the
scripts build (settings.js and others) are not in the pages and are listed by bubble_render.py instead. Run from the
repository's root:

    python <this file> [--min 0]"""
import html
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

WEB = Path("frontend/web")


class Bubbles(HTMLParser):
    """Each element whose class holds info-pop: its id, its text, its equations and whether it has heads or items."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found, self.stack = [], []  # stack: open elements inside a bubble, the bubble's record at depth 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get("class") or "").split()
        if not self.stack and "info-pop" in cls:
            rec = {"id": a.get("id", "?"), "tag": tag, "text": [], "inline": 0, "block": 0, "heads": 0, "items": 0,
                   "math": "info-math" in cls, "wide": "info-wide" in cls}
            self.found.append(rec)
            self.stack.append((tag, rec))
            return
        if self.stack:
            rec = self.stack[0][1]
            if tag == "math":
                rec["block" if a.get("display") == "block" else "inline"] += 1
            if "info-head" in cls:
                rec["heads"] += 1
            if "info-item" in cls:
                rec["items"] += 1
            if tag in ("br", "p", "li"):
                rec["text"].append("\n")
            if tag not in ("br", "img", "input", "mspace", "none", "mprescripts"):
                self.stack.append((tag, None))

    def handle_startendtag(self, tag, attrs):
        if self.stack and tag == "br":
            self.stack[0][1]["text"].append("\n")

    def handle_endtag(self, tag):
        if not self.stack:
            return
        for k in range(len(self.stack) - 1, -1, -1):  # close up to the matching open element
            if self.stack[k][0] == tag:
                del self.stack[k:]
                return

    def handle_data(self, data):
        if self.stack:
            self.stack[0][1]["text"].append(data)


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # the texts hold letters the console's code page lacks
    low = int(sys.argv[sys.argv.index("--min") + 1]) if "--min" in sys.argv else 0
    rows = []
    for page in sorted(WEB.glob("*.html")):
        p = Bubbles()
        p.feed(page.read_text(encoding="utf-8"))
        for r in p.found:
            text = html.unescape("".join(r["text"]))
            flat = " ".join(text.split())
            rows.append((len(flat), page.name, r, flat))
    rows.sort(key=lambda x: -x[0])
    print("| Characters | Page | Bubble | Equations (inline, block) | Heads, items | Class | Begins |")
    print("|---|---|---|---|---|---|---|")
    for n, page, r, flat in rows:
        if n < low:
            continue
        cls = "math" if r["math"] else ("wide" if r["wide"] else "")
        print(f"| {n} | {page} | `{r['id']}` | {r['inline']}, {r['block']} | {r['heads']}, {r['items']} | {cls} | "
              f"{flat[:70].replace('|', '/')} |")
    print(f"\n{len(rows)} bubbles in {len(list(WEB.glob('*.html')))} pages; "
          f"{sum(1 for x in rows if x[0] >= 600)} of 600 characters or more")


if __name__ == "__main__":
    main()
