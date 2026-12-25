"""Rewrap the paragraphs of section156.md that contain given anchors to 120 characters, never breaking inside $...$.
Usage: python rewrap156.py FILE ANCHOR [ANCHOR ...]"""
import re
import sys
from pathlib import Path

WIDTH = 120


def tokens(text):
    # words, with $...$ spans kept whole (a span may hold spaces)
    out, i = [], 0
    parts = re.split(r"(\$[^$]*\$)", text)
    cur = ""
    for part in parts:
        if part.startswith("$") and part.endswith("$") and len(part) > 1:
            cur += part
            continue
        bits = part.split(" ")
        for k, b in enumerate(bits):
            if k == 0:
                cur += b
            else:
                if cur:
                    out.append(cur)
                cur = b
    if cur:
        out.append(cur)
    return out


def wrap(text, first, rest):
    lines, line = [], first
    for t in tokens(text):
        cand = (line + " " + t) if line.strip() else line + t
        if len(cand) > WIDTH and line.strip():
            lines.append(line)
            line = rest + t
        else:
            line = cand
    lines.append(line)
    return lines


def main():
    path = Path(sys.argv[1])
    anchors = sys.argv[2:]
    src = path.read_text(encoding="utf-8").split("\n")
    out, i = [], 0
    done = set()
    while i < len(src):
        ln = src[i]
        # a paragraph: consecutive lines, not blank, not tables, not display math, not headings
        if ln.strip() and not ln.startswith(("|", "$$", "#", "!", "*Table", "*Figure", "\\")):
            j = i
            bullet = ln.startswith("- ")
            while j + 1 < len(src):
                nx = src[j + 1]
                if not nx.strip() or nx.startswith(("|", "$$", "#", "!", "- ")):
                    break
                if bullet and not nx.startswith("  "):
                    break
                j += 1
            block = src[i:j + 1]
            joined = " ".join(b.strip() for b in block)
            hit = [a for a in anchors if a in joined]
            if hit:
                done.update(hit)
                if bullet:
                    out += wrap(joined[2:], "- ", "  ")
                else:
                    out += wrap(joined, "", "")
            else:
                out += block
            i = j + 1
            continue
        out.append(ln)
        i += 1
    missing = [a for a in anchors if a not in done]
    if missing:
        sys.exit(f"anchors not found: {missing}")
    path.write_text("\n".join(out), encoding="utf-8")
    long = [(k + 1, len(l)) for k, l in enumerate(out) if len(l) > WIDTH and not l.startswith("|")]
    print("rewrapped", len(anchors), "; long lines left:", long)


if __name__ == "__main__":
    main()
