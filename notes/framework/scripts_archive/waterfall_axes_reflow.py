"""interfaces.md, Section 35.4: the paragraph on the geometry and the drawing wrapped again at 120 characters after
waterfall_axes_notes.py left a short line in it; inline math ($...$) and code (`...`) are kept whole on one line.
The paragraph's words must be the same before and after, or nothing is written. Run from this folder."""
import re
import sys
from pathlib import Path

CONTRACT = Path(__file__).resolve().parent.parent / "interfaces.md"
START = "The geometry is the plan's Eqs. (295) and (296) in device pixels of the plot area"


def reflow(paragraph, width=120):
    tokens = re.findall(r"(?:\$[^$]*\$|`[^`]*`|[^\s$`])+", paragraph)
    lines, line = [], ""
    for t in tokens:
        if line and len(line) + 1 + len(t) > width:
            lines.append(line)
            line = t
        else:
            line = f"{line} {t}" if line else t
    lines.append(line)
    return "\n".join(lines)


def main():
    raw = CONTRACT.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        sys.exit("interfaces.md: mixed line endings; nothing written")
    text = raw.replace("\r\n", "\n")
    if text.count("\n" + START) != 1:
        sys.exit("interfaces.md: the paragraph not found once; nothing written")
    a = text.index("\n" + START) + 1
    b = text.index("\n\n", a)
    old = text[a:b]
    new = reflow(old)
    if old.split() != new.split():
        sys.exit("the words changed; nothing written")
    if any(len(l) > 120 for l in new.split("\n")):
        sys.exit("a token longer than a line; nothing written")
    text = text[:a] + new + text[b:]
    CONTRACT.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
    print(f"interfaces.md: {old.count(chr(10)) + 1} lines wrapped again into {new.count(chr(10)) + 1}")


if __name__ == "__main__":
    main()
