"""Rewraps to 120 characters the prose paragraphs and list items of the REST sections of the manual's Chapters 5, 8
and 9 (from the heading "... from a program ..." to the next "What spoils" heading) that hold a line over 120
characters, as the review's corrections left some. Code blocks, tables, headings and captions are left alone; an
inline code span is never broken, and a list item keeps its "- " and its two-space continuation. Line endings are
kept. Run in notes/manual:

    python reflow_rest_sections.py"""
import re

WIDTH = 120
TOKEN = re.compile(r"`[^`]*`\S*|\S+")


def wrap(words, first, rest):
    lines, line, empty = [], first, True  # empty: the line holds its prefix alone
    for w in words:
        if not empty and len(line) + 1 + len(w) > WIDTH:
            lines.append(line)
            line = rest + w
        else:
            line = line + ("" if empty else " ") + w
        empty = False
    lines.append(line)
    return lines


def reflow(block):
    """A paragraph or a list item (its lines) rewrapped."""
    text = " ".join(l.strip() for l in block)
    if block[0].lstrip().startswith("- "):
        indent = block[0][:len(block[0]) - len(block[0].lstrip())]
        words = TOKEN.findall(text[2:].strip())
        return wrap(words, indent + "- ", indent + "  ")
    return wrap(TOKEN.findall(text), "", "")


def process(name):
    with open(name, encoding="utf-8", newline="") as f:
        text = f.read()
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.replace("\r\n", "\n").split("\n")
    s = next(i for i, l in enumerate(lines) if l.startswith("## ") and "from a program" in l)
    e = next(i for i, l in enumerate(lines) if i > s and l.startswith("## What spoils"))
    out, i, code, changed = lines[:s], s, False, 0
    while i < e:
        l = lines[i]
        if l.startswith("```"):
            code = not code
        if code or l.startswith("```") or l.startswith("|") or l.startswith("#") or l.startswith(":") or not l.strip():
            out.append(l)
            i += 1
            continue
        # a paragraph, or a list item with its continuation lines
        j = i + 1
        while j < e and lines[j].strip() and not lines[j].startswith(("```", "|", "#", ":")) and \
                not lines[j].lstrip().startswith("- "):
            j += 1
        block = lines[i:j]
        if any(len(b) > WIDTH for b in block):
            out.extend(reflow(block))
            changed += 1
        else:
            out.extend(block)
        i = j
    out.extend(lines[e:])
    with open(name, "w", encoding="utf-8", newline="") as f:
        f.write(nl.join(out))
    print(name, changed, "blocks rewrapped")


if __name__ == "__main__":
    for name in ("ch05_main_page.md", "ch08_lockin_page.md", "ch09_fra_page.md"):
        process(name)
