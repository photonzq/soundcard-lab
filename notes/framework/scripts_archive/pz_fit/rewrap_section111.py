"""Refills the prose of section111.md (plan Section 111) to lines of at most 120 characters, as the plan's other
sections are wrapped: paragraphs, list items (continued with two spaces) and captions; tables, headings, display math
and images are left as they are, and no line is broken inside inline math ($...$) or inside a code span (`...`).
Prints the number of lines over 120 before and after.

Run:  python rewrap_section111.py
"""
import re
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECTION = HERE / "section111.md"
WIDTH = 120
NBSP = "\u2007"  # a figure space stands in for the spaces inside math and code spans while wrapping


def protect(text):
    def keep(m):
        return m.group(0).replace(" ", NBSP)

    text = re.sub(r"\$[^$]+\$", keep, text)
    return re.sub(r"`[^`]+`", keep, text)


def fill(text, first="", rest=""):
    words = protect(" ".join(text.split()))
    lines = textwrap.wrap(words, width=WIDTH, initial_indent=first, subsequent_indent=rest, break_long_words=False,
                          break_on_hyphens=False)
    return [line.replace(NBSP, " ") for line in lines]


def over(lines):
    return sum(1 for x in lines if len(x) > WIDTH and not x.startswith(("|", "#", "![")))


def rewrap_text(text):
    """The text with its prose refilled to WIDTH, as main() does for section111.md."""
    src = text.split("\n")
    out = []
    i = 0
    in_math = False
    while i < len(src):
        line = src[i]
        if line.strip() == "$$":
            in_math = not in_math
            out.append(line)
            i += 1
            continue
        if in_math or not line.strip() or line.startswith(("|", "#", "![")):
            out.append(line)
            i += 1
            continue
        if line.startswith("- "):  # a list item and its continuation lines
            item = [line[2:]]
            i += 1
            while i < len(src) and src[i].startswith("  ") and src[i].strip():
                item.append(src[i].strip())
                i += 1
            out.extend(fill(" ".join(item), first="- ", rest="  "))
            continue
        para = [line]  # a paragraph: up to a blank line, a list, a table, a heading or display math
        i += 1
        while (i < len(src) and src[i].strip() and not src[i].startswith(("|", "#", "![", "- "))
               and src[i].strip() != "$$"):
            para.append(src[i])
            i += 1
        out.extend(fill(" ".join(para)))
    return "\n".join(out)


def main():
    src = SECTION.read_text(encoding="utf-8")
    before = over(src.split("\n"))
    text = rewrap_text(src)
    SECTION.write_text(text, encoding="utf-8")
    print(f"lines over {WIDTH}: {before} before, {over(text.split(chr(10)))} after")


if __name__ == "__main__":
    main()
