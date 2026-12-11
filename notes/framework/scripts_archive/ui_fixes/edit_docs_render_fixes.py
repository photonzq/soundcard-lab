"""interfaces.md Sections 8.3 and 22.6 after the first render checks of the UI audit's fixes: the Stop reply's slot of
40em that gives way to 16em (the user found 16em too small for a reply), and the Generator page's own reserved line for
the units' volume warning. A changed paragraph or list item is wrapped again at 120 characters. Argument: the
repository root.
"""
import re
import sys
import textwrap

PATH = sys.argv[1] + "/notes/framework/interfaces.md"
EDITS = [
    ("in a slot of fixed width (16em of its 12 px type) cut with an ellipsis,",
     "in a slot 40em wide at its 12 px type, which gives way down to 16em in a narrow window but never follows its text, "
     "one line tall also when empty, cut with an ellipsis,"),
    ("Meters: a cell of the status strip under the toolbar; a page that passes no line, as the Generator still does, gets "
     "a span after the list):",
     "Meters: a cell of the status strip under the toolbar; the Generator: a line under its Units line; a page that "
     "passes no line gets a span after the list):"),
]
ITEM = re.compile(r"^(\s*)(\d+\.|-)\s")


def block(lines, i):
    if lines[i].startswith("|"):
        return i, i + 1, ""
    s = i
    while s > 0 and lines[s - 1].strip() and not lines[s - 1].startswith("#") and not ITEM.match(lines[s]) \
            and not lines[s].startswith("|"):
        s -= 1
    e = i + 1
    while e < len(lines) and lines[e].strip() and not ITEM.match(lines[e]) and not lines[e].startswith("#"):
        e += 1
    m = ITEM.match(lines[s])
    return s, e, " " * len(m.group(0)) if m else ""


def main():
    with open(PATH, encoding="utf-8", newline="") as f:
        src = f.read()
    eol = "\r\n" if "\r\n" in src else "\n"
    lines = src.split(eol)
    for old, new in EDITS:
        pat = re.compile(r"\s+".join(re.escape(w) for w in old.split()))
        hits = []
        for i in range(len(lines)):
            if not lines[i].strip() or lines[i].startswith("#"):
                continue
            s, e, indent = block(lines, i)
            if s == i:
                joined = " ".join(l.strip() for l in lines[s:e])
                if pat.search(joined):
                    hits.append((s, e, indent, joined))
        if len(hits) != 1:
            sys.exit(f"not found once: {old[:60]}")
        s, e, indent, joined = hits[0]
        text = pat.sub(lambda m: new, joined)
        if lines[s].startswith("|"):
            lines[s:e] = [text]
        else:
            lines[s:e] = textwrap.wrap(text, width=120, subsequent_indent=indent, break_long_words=False,
                                       break_on_hyphens=False)
    with open(PATH, "w", encoding="utf-8", newline="") as f:
        f.write(eol.join(lines))


if __name__ == "__main__":
    main()
