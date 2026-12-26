r"""Plan Section 158: a fast FFT for doubles on ARM boards, the permissive libraries with NEON kernels and what pulling
one in takes (the user's question; notes only, nothing built). Appends section158.md, beside this script, to the end of
framework_plan.md, after Section 157, wrapped at 120 columns: paragraphs and captions as paragraphs, list items with
their continuation lines indented under the item's text, `...` and $...$ kept whole; headings, tables and image lines
as they are. Idempotent: does nothing when the plan already holds "## 158."; stops when the plan's last section is not
157. The file keeps its line endings.

Usage: python notes_section158.py <repository root>"""
import re
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent


def wrap(par, first="", rest=""):
    parts = re.split(r"(\$[^$]+\$|`[^`]+`|<https?://[^>]+>)", par)
    prot = "".join(p.replace(" ", "\x00") if p[:1] in "$`<" else p for p in parts)
    lines = textwrap.wrap(prot, 120, initial_indent=first, subsequent_indent=rest, break_on_hyphens=False,
                          break_long_words=False)
    return "\n".join(line.replace("\x00", " ") for line in lines)


def render(md):
    out = []
    for block in md.strip("\n").split("\n\n"):
        lines = block.split("\n")
        head = lines[0]
        if head.startswith(("#", "|", "![")):
            out.append(block)
            continue
        items = []
        for line in lines:
            m = re.match(r"^(\s*)(- |\d+\. )(.*)$", line)
            if m:
                items.append((m.group(1), m.group(2), m.group(3)))
            elif items:
                items[-1] = (items[-1][0], items[-1][1], items[-1][2] + " " + line.strip())
            else:
                items.append(("", "", line))
        if len(items) == 1 and items[0][1] == "":
            out.append(wrap(" ".join(lines)))
            continue
        rendered = []
        for indent, mark, text in items:
            rendered.append(wrap(text, first=indent + mark, rest=indent + " " * len(mark)))
        out.append("\n".join(rendered))
    return "\n\n".join(out) + "\n"


def main():
    root = Path(sys.argv[1])
    plan = root / "notes" / "framework" / "framework_plan.md"
    raw = plan.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    if re.search(r"^## 158\. ", text, re.M):
        print("Section 158 is in the plan already")
        return
    sections = re.findall(r"^## (\d+)\. ", text, re.M)
    if not sections or sections[-1] != "157":
        raise SystemExit(f"the plan's last section is {sections[-1] if sections else 'none'}, not 157")
    body = render((HERE / "section158.md").read_text(encoding="utf-8"))
    text = text.rstrip("\n") + "\n\n" + body
    plan.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"Section 158 appended: {len(body.splitlines())} lines")


if __name__ == "__main__":
    main()
