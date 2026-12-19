"""Rewrap the prose of a Markdown section at 120 characters with every inline formula ($...$) kept whole on its line,
since the previewers' inline rule fails on a formula that a line break splits (check_previewer_rules.py in the TIA
notes' archive). Headings, tables, display blocks ($$ ... $$), figure lines and blank lines are left as they are; a
list item keeps its hanging indent of two spaces. One long formula can still make its line longer than 120.

Usage: python reflow_section.py <section.md>   (rewritten in place)
"""
import re
import sys

WIDTH = 120


def tokens(text):
    """Words, with each inline formula and its attached punctuation one token."""
    out, i = [], 0
    words = text.split()
    while i < len(words):
        w = words[i]
        # a formula opens in this word when it holds an odd number of single dollars
        if len(re.findall(r"(?<!\$)\$(?!\$)", w)) % 2 == 1:
            j = i + 1
            while j < len(words) and len(re.findall(r"(?<!\$)\$(?!\$)", " ".join(words[i:j + 1]))) % 2 == 1:
                j += 1
            out.append(" ".join(words[i:j + 1]))
            i = j + 1
        else:
            out.append(w)
            i += 1
    return out


def wrap(text, first, rest):
    lines, line = [], first
    for t in tokens(text):
        if line.strip() and len(line) + 1 + len(t) > WIDTH:
            lines.append(line.rstrip())
            line = rest + t
        else:
            line = line + ("" if not line.strip() or line.endswith(" ") else " ") + t
    if line.strip():
        lines.append(line.rstrip())
    return lines


def main():
    path = sys.argv[1]
    src = open(path, encoding="utf-8").read().split("\n")
    out, para, kind, in_math = [], [], None, False

    def flush():
        nonlocal para, kind
        if para:
            text = " ".join(x.strip() for x in para)
            if kind == "item":
                bullet = re.match(r"^(\s*[-*] )", para[0]).group(1)
                out.extend(wrap(text[len(bullet.strip()) + 1:], bullet, " " * len(bullet)))
            else:
                out.extend(wrap(text, "", ""))
        para, kind = [], None

    for ln in src:
        s = ln.strip()
        if s == "$$":
            flush()
            in_math = not in_math
            out.append(ln)
            continue
        if in_math or not s or s.startswith("#") or s.startswith("|") or s.startswith("![") :
            flush()
            out.append(ln)
            continue
        if re.match(r"^\s*[-*] ", ln) and not s.startswith("*Table") and not s.startswith("*Figure"):
            flush()
            para, kind = [ln], "item"
            continue
        if kind == "item" and ln.startswith("  "):
            para.append(ln)
            continue
        if kind == "item":
            flush()
        para.append(ln)
        kind = kind or "text"
    flush()
    open(path, "w", encoding="utf-8").write("\n".join(out))
    long = [n for n, x in enumerate(out, 1) if len(x) > WIDTH and not x.startswith("|") and not x.startswith("#")]
    print("rewrapped;", "lines over 120 at", long if long else "none")


if __name__ == "__main__":
    main()
