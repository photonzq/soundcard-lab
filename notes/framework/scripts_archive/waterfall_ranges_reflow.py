"""Two paragraphs wrapped again at 120 characters after replacements that ended mid-line left a line over 120 in each:
framework_plan.md, Section 80.7's first paragraph (waterfall_axes_notes.py) and interfaces.md, Section 35.5
(waterfall_ranges_notes.py). Inline math ($...$) and code (`...`) stay whole on a line; each paragraph's words must be
the same before and after, or nothing is written. Run from this folder."""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGETS = [(HERE.parent / "framework_plan.md", "The user asked for design B in a window of its own, as the X–Y window"),
           (HERE.parent / "interfaces.md", "`frontend/checks/waterfall_page_check.js` (the window in Node")]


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
    out = []
    for path, start in TARGETS:
        raw = path.read_bytes().decode("utf-8")
        crlf = raw.count("\r\n")
        if crlf and raw.count("\n") != crlf:
            sys.exit(f"{path.name}: mixed line endings; nothing written")
        text = raw.replace("\r\n", "\n")
        if text.count("\n" + start) != 1:
            sys.exit(f"{path.name}: the paragraph not found once; nothing written")
        a = text.index("\n" + start) + 1
        b = text.index("\n\n", a)
        old = text[a:b]
        new = reflow(old)
        if old.split() != new.split() or any(len(l) > 120 for l in new.split("\n")):
            sys.exit(f"{path.name}: the words changed or a token is longer than a line; nothing written")
        out.append((path, text[:a] + new + text[b:], bool(crlf), old.count("\n") + 1, new.count("\n") + 1))
    for path, text, crlf, n_old, n_new in out:
        path.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
        print(f"{path.name}: {n_old} lines wrapped again into {n_new}")


if __name__ == "__main__":
    main()
