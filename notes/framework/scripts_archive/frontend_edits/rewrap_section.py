"""Rewraps the prose paragraphs of one section of a Markdown note to a width (120 by default), keeping each inline math
span ($...$) and each code span (`...`) whole on one line; headings, tables, lists, display math and fenced code are left
as they are. The section runs from its heading line to the next heading of the same or a higher level.
Usage: python rewrap_section.py <note.md> "<heading line, e.g. ### 30.6 FRA page: the measurement history>" [width]
"""
import re
import sys
from pathlib import Path

PATH, HEADING = Path(sys.argv[1]), sys.argv[2]
WIDTH = int(sys.argv[3]) if len(sys.argv) > 3 else 120
SPAN = re.compile(r"\$[^$]+\$|`[^`]+`")


def wrap(text):
    # spans glued to their neighbours stay together: spaces inside a span become a placeholder while wrapping
    glued = SPAN.sub(lambda m: m.group(0).replace(" ", "\x00"), text)
    words, lines, line = glued.split(), [], ""
    for w in words:
        if line and len(line) + 1 + len(w) > WIDTH:
            lines.append(line)
            line = w
        else:
            line = w if not line else line + " " + w
    if line:
        lines.append(line)
    return [l.replace("\x00", " ") for l in lines]


def main():
    raw = PATH.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    lines = raw.replace("\r\n", "\n").split("\n")
    start = lines.index(HEADING)
    level = len(HEADING) - len(HEADING.lstrip("#"))
    end = next((i for i in range(start + 1, len(lines))
                if re.match(r"^#{1,%d} " % level, lines[i])), len(lines))
    out, para = [], []

    def flush():
        if para:
            out.extend(wrap(" ".join(p.strip() for p in para)))
            para.clear()

    in_fence = False
    for line in lines[start + 1:end]:
        if line.startswith("```"):
            flush()
            in_fence = not in_fence
            out.append(line)
        elif in_fence or not line.strip() or line.lstrip().startswith(("|", "#", "- ", "* ", "$$", "![", "*Figure", "*Table")) \
                or re.match(r"^\s*\d+\. ", line):
            flush()
            out.append(line)
        else:
            para.append(line)
    flush()
    new = lines[:start + 1] + out + lines[end:]
    text = "\n".join(new)
    PATH.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"rewrapped lines {start + 2} to {end} of {PATH.name} at {WIDTH}")


if __name__ == "__main__":
    main()
