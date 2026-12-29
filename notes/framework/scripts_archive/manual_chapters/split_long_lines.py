"""Splits the prose lines of a manual chapter that run over 120 characters into two, at the last space before column
110 that lies outside inline mathematics ($...$), a citation or cross-reference ([@...]) and bold (**...**). Markdown
joins the lines of a paragraph, so the text does not change. Table rows, display mathematics and lines that hold no
safe space are left alone and listed.
Usage: python split_long_lines.py <chapter.md> [...]
"""
import sys

LIMIT, AIM = 120, 110


def safe(line, i):
    before = line[:i]
    return (before.count("$") % 2 == 0 and before.count("**") % 2 == 0
            and before.count("[") == before.count("]") and before.count("(") >= before.count(")"))


for name in sys.argv[1:]:
    lines = open(name, encoding="utf-8").read().split("\n")
    out, left = [], []
    in_math = False
    for n, line in enumerate(lines, 1):
        if line.strip().startswith("$$"):
            in_math = not in_math if line.strip() == "$$" else False
        if len(line) <= LIMIT or line.startswith("|") or in_math or line.strip().startswith("$$"):
            if len(line) > LIMIT:
                left.append(n)
            out.append(line)
            continue
        indent = len(line) - len(line.lstrip(" "))
        cut = next((i for i in range(min(AIM, len(line) - 1), indent + 20, -1) if line[i] == " " and safe(line, i)),
                   None)
        if cut is None:
            left.append(n)
            out.append(line)
            continue
        cont = " " * (indent if not line.lstrip().startswith(("- ", "1.", "2.", "3.", "4.", "5.")) else indent + 2)
        out += [line[:cut], cont + line[cut + 1:]]
    open(name, "w", encoding="utf-8", newline="\n").write("\n".join(out))
    print(f"{name}: lines split; left over 120: {left or 'none'}")
