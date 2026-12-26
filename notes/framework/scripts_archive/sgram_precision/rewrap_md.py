"""Wraps the prose paragraphs and list items of a Markdown file at 120 characters without breaking inside an inline
math span ($...$): headings, table rows, display math ($$ blocks), image lines and blank lines are left as they are;
a list item's continuation lines keep two spaces. The words are checked to be unchanged.

    python rewrap_md.py FILE
"""
import re
import sys
import textwrap
from pathlib import Path

WIDTH = 120
KEEP = re.compile(r"^(#|\||!\[|\$\$|\\)")


def protect(text):
    """Inline math spans with their spaces made unbreakable (U+0001), so that textwrap never splits one."""
    return re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x01"), text)


def wrap(block, first, rest):
    words = protect(" ".join(block)).split()
    lines = textwrap.wrap(" ".join(words), width=WIDTH, initial_indent=first, subsequent_indent=rest,
                          break_long_words=False, break_on_hyphens=False)
    return [line.replace("\x01", " ") for line in lines]


def main():
    path = Path(sys.argv[1])
    raw = path.read_bytes()
    crlf = b"\r\n" in raw
    lines = raw.decode("utf-8").replace("\r\n", "\n").split("\n")
    out, block, item, in_math = [], [], None, False

    def flush():
        nonlocal block, item
        if block:
            out.extend(wrap(block, "- " if item else "", "  " if item else ""))
        block, item = [], None

    for line in lines:
        if line.strip() == "$$":
            flush()
            in_math = not in_math
            out.append(line)
        elif in_math or not line.strip() or KEEP.match(line):
            flush()
            out.append(line)
        elif line.startswith("- "):
            flush()
            item = True
            block = [line[2:]]
        else:
            block.append(line.strip())
    flush()
    before, after = " ".join(lines).split(), " ".join(out).split()
    if before != after:
        sys.exit("the words changed")
    text = "\n".join(out)
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("over 120:", [i for i, l in enumerate(out, 1) if len(l) > WIDTH and not l.startswith("|")])


if __name__ == "__main__":
    main()
