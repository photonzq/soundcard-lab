"""Rewraps at 120 columns the paragraphs of interfaces.md that notes_fra_relative_scale.py left with longer lines (its
sentences replaced across line breaks), keeping inline mathematics ($...$) on one line. Only paragraphs holding a line
longer than 120 characters between the FRA page's markers below are touched; table rows and list items are skipped.
Run from the repository root, after notes_fra_relative_scale.py.
"""
import re
import textwrap
from pathlib import Path

P = Path("notes/framework/interfaces.md")
START, END = "**A reference to compare with.**", "**The 1k Norm switch**"
NBSP = " "


def wrap(par):
    text = " ".join(line.strip() for line in par)
    text = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", NBSP), text)  # math kept whole
    lines = textwrap.wrap(text, width=120, break_long_words=False, break_on_hyphens=False)
    return [line.replace(NBSP, " ") for line in lines]


def main():
    raw = P.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.replace("\r\n", "\n").split("\n")
    a = next(i for i, l in enumerate(lines) if l.startswith(START))
    b = next(i for i, l in enumerate(lines) if i > a and l.startswith(END))
    b_end = next((i for i in range(b + 1, len(lines)) if not lines[i].strip()), len(lines))  # the 1k Norm paragraph too
    out, i, changed = lines[:a], a, 0
    while i < b_end:
        if not lines[i].strip():
            out.append(lines[i])
            i += 1
            continue
        j = i
        while j < len(lines) and lines[j].strip():
            j += 1
        par = lines[i:j]
        if any(len(l) > 120 for l in par) and not par[0].lstrip().startswith(("|", "-", "*  ", "1.")):
            out.extend(wrap(par))
            changed += 1
        else:
            out.extend(par)
        i = j
    out.extend(lines[b_end:])
    P.write_bytes("\n".join(out).replace("\n", nl).encode("utf-8"))
    print(f"{changed} paragraphs rewrapped")


if __name__ == "__main__":
    main()
