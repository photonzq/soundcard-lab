"""Reflow the paragraphs and list items of section100.md to at most 120 characters a line, the plan's width.

Headings, table rows, images, display mathematics ($$ blocks) and blank lines are kept as they are. Inside a
paragraph, an inline mathematics span ($...$) or a code span (`...`) is never broken, so a line may only exceed 120
characters where one such span alone is longer. A numbered list item keeps its number, its continuation lines indented
by the width of the number and its full stop and space (three spaces, four from item 10).

Run:  python reflow_section100.py [file]      (rewrites section100.md, or the file named, in place and lists any line
      still over 120)
"""
import re
from pathlib import Path

WIDTH = 120
HERE = Path(__file__).resolve().parent
PATH = HERE / "section100.md"

TOKEN = re.compile(r"(\$[^$]+\$|`[^`]+`|\S+)")


def tokens(text):
    """Words, with inline math and code spans glued to the punctuation around them, as unbreakable tokens."""
    out = []
    pos = 0
    text = " ".join(text.split())
    buf = ""
    while pos < len(text):
        if text[pos] == " ":
            if buf:
                out.append(buf)
                buf = ""
            pos += 1
            continue
        m = re.compile(r"\$[^$]+\$|`[^`]+`").match(text, pos)
        if m:
            buf += m.group(0)
            pos = m.end()
            continue
        buf += text[pos]
        pos += 1
    if buf:
        out.append(buf)
    return out


def wrap(words, first_prefix, next_prefix):
    lines = []
    cur = first_prefix
    empty = True
    for w in words:
        if empty:
            cur += w
            empty = False
        elif len(cur) + 1 + len(w) <= WIDTH:
            cur += " " + w
        else:
            lines.append(cur)
            cur = next_prefix + w
    lines.append(cur)
    return lines


def reflow(text):
    lines = text.split("\n")
    out = []
    i = 0
    in_math = False
    while i < len(lines):
        ln = lines[i]
        if ln.strip() == "$$":
            in_math = not in_math
            out.append(ln)
            i += 1
            continue
        if in_math or not ln.strip() or ln.startswith(("#", "|", "![")):
            out.append(ln)
            i += 1
            continue
        m = re.match(r"(\d+\. )", ln)
        if m:  # a list item and its indented continuation lines
            body = [ln[len(m.group(1)):]]
            i += 1
            while i < len(lines) and lines[i].startswith("   ") and lines[i].strip():
                body.append(lines[i].strip())
                i += 1
            out.extend(wrap(tokens(" ".join(body)), m.group(1), " " * len(m.group(1))))
            continue
        body = [ln]
        i += 1
        while (i < len(lines) and lines[i].strip() and lines[i].strip() != "$$"
               and not lines[i].startswith(("#", "|", "![")) and not re.match(r"\d+\. ", lines[i])):
            body.append(lines[i])
            i += 1
        out.extend(wrap(tokens(" ".join(body)), "", ""))
    return "\n".join(out)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        PATH = Path(sys.argv[1]).resolve()
    t = PATH.read_text(encoding="utf-8")
    new = reflow(t)
    if new.split() != t.split():
        raise SystemExit("the reflow changed the words")
    PATH.write_text(new, encoding="utf-8")
    in_math = False
    for n, ln in enumerate(new.split("\n"), 1):
        if ln.strip() == "$$":
            in_math = not in_math
            continue
        if not in_math and len(ln) > WIDTH and not ln.startswith(("|", "![", "#")):
            print(f"line {n}: {len(ln)} characters")
    print("done")
