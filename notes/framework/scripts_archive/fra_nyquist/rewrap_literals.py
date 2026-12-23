"""Rewraps runs of concatenated Python string literals (one literal per line, same indent) to at most WIDTH characters,
splitting only at spaces and keeping each piece's trailing space, as the notes scripts write their text. Comment lines
over WIDTH are reported, not changed.

    python rewrap_literals.py FILE [WIDTH]"""
import re
import sys
from pathlib import Path

WIDTH = int(sys.argv[2]) if len(sys.argv) > 2 else 120
LIT = re.compile(r'^(\s*)(\+ )?"((?:[^"\\]|\\.)*)"(\s*(?:,|\)|\+)?\s*)$')


def rewrap(lines):
    out, i = [], 0
    while i < len(lines):
        m = LIT.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        indent, plus = m.group(1), m.group(2) or ""
        parts, j, suffix = [m.group(3)], i, m.group(4)
        # a run: this literal and the ones that follow it with the same indent and no suffix in between
        while suffix.strip() == "" and j + 1 < len(lines):
            n = LIT.match(lines[j + 1])
            if not n or n.group(1) != indent or n.group(2):
                break
            parts.append(n.group(3))
            suffix = n.group(4)
            j += 1
        if all(len(lines[k]) <= WIDTH for k in range(i, j + 1)):
            out.extend(lines[i:j + 1])
            i = j + 1
            continue
        text = "".join(parts)
        words = re.split(r"(?<= )", text)  # each word keeps its trailing space
        pieces, cur = [], ""
        first = True
        for w in words:
            lead = indent + (plus if first and not pieces else "")
            room = WIDTH - len(lead) - 2 - (len(suffix.rstrip()) if False else 0)
            if cur and len(cur) + len(w) > room:
                pieces.append(cur)
                cur = w
                first = False
            else:
                cur += w
        pieces.append(cur)
        for k, p in enumerate(pieces):
            lead = indent + (plus if k == 0 else "")
            end = suffix if k == len(pieces) - 1 else ""
            line = f'{lead}"{p}"{end}'
            out.append(line)
        i = j + 1
    return out


def main():
    path = Path(sys.argv[1])
    lines = path.read_text(encoding="utf-8").split("\n")
    new = rewrap(lines)
    path.write_text("\n".join(new), encoding="utf-8", newline="\n")
    for k, line in enumerate(new, 1):
        if len(line) > WIDTH:
            print(f"still over {WIDTH}: line {k} ({len(line)}): {line[:60]}")


if __name__ == "__main__":
    main()
