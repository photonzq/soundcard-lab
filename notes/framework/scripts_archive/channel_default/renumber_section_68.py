"""Renumbers this work's plan section from 67 to 68 after main took Section 67 (the two-hour lock-in record, Table 132,
Figures 164 to 167, Eq. 255): "Section 67" becomes "Section 68" (with its subsections 67.1 to 67.3), "Table 132"
"Table 133" and "Figure 164" "Figure 168", in the files this work changed or wrote and in no other; section67.md
becomes section68.md. None of these files held "Section 67" before this work. Argument: the repository root.

    python renumber_section_68.py <repository root>"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
HERE = ROOT / "notes" / "framework" / "scripts_archive" / "channel_default"
FILES = ["frontend/web/app.js", "frontend/web/header.js", "frontend/web/style.css", "gateway/src/generator.cpp",
         "frontend/checks/page_logic_check.js"] + [str(p.relative_to(ROOT)).replace("\\", "/")
                                                   for p in sorted(HERE.glob("*")) if p.suffix in (".py", ".md")
                                                   and p.name != "renumber_section_68.py"]
SUBS = [(re.compile(r"\bSection 67\b"), "Section 68"), (re.compile(r"\bSections? 67\.([123])\b"), r"Section 68.\1"),
        (re.compile(r"^## 67\. ", re.M), "## 68. "), (re.compile(r"^### 67\.([123]) ", re.M), r"### 68.\1 "),
        (re.compile(r"\bTable 132\b"), "Table 133"), (re.compile(r"\bFigure 164\b"), "Figure 168"),
        (re.compile(r"section67\.md"), "section68.md")]


def main():
    for rel in FILES:
        path = ROOT / rel
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        t = raw.replace("\r\n", "\n")
        n_total = 0
        for rx, rep in SUBS:
            t, n = rx.subn(rep, t)
            n_total += n
        if n_total:
            path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
        print(f"{rel}: {n_total} changes")
    old, new = HERE / "section67.md", HERE / "section68.md"
    if old.exists():
        old.rename(new)
        print("section67.md renamed section68.md")


if __name__ == "__main__":
    main()
