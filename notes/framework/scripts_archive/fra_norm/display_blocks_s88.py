"""Rewrites plan Section 88's display equations, each written as $$...$$ on one line, as blocks with $$ on lines of
their own, as Markdown previewers need (in framework_plan.md and in section88.md alike). Only lines within Section 88
that start and end with $$ are changed. The plan keeps its CRLF line ends.

Run:  python display_blocks_s88.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path


def blocks(text, start_marker):
    start = text.index(start_marker)
    end = text.find("\n## ", start + 1)
    end = len(text) if end < 0 else end
    lines = text[start:end].split("\n")
    out, n = [], 0
    for line in lines:
        s = line.strip()
        if s.startswith("$$") and s.endswith("$$") and len(s) > 4:
            out += ["$$", s[2:-2].strip(), "$$"]
            n += 1
        else:
            out.append(line)
    return text[:start] + "\n".join(out) + text[end:], n


def main():
    root = Path(sys.argv[1])
    plan = root / "notes" / "framework" / "framework_plan.md"
    t = plan.read_bytes().decode("utf-8").replace("\r\n", "\n")
    t, n = blocks(t, "\n## 88. ")
    plan.write_bytes(t.replace("\n", "\r\n").encode("utf-8"))
    s88 = Path(__file__).resolve().parent / "section88.md"
    s, m = blocks("\n" + s88.read_text(encoding="utf-8"), "\n## 88. ")
    s88.write_text(s[1:], encoding="utf-8")
    print("display blocks rewritten:", n, "in the plan,", m, "in section88.md")


if __name__ == "__main__":
    main()
