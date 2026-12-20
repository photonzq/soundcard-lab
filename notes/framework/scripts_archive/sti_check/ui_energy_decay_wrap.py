"""After ui_energy_decay_name.py: each line it lengthened past 120 characters split in two at the last space before
column 120 that lies outside $...$ and `...`, the neighbouring lines left as they are. Argument: the repository root.
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
FILES = {"frontend/README.md": "energy decay (Schroeder) curve", "notes/framework/interfaces.md":
         "energy decay (Schroeder) curve", "frontend/web/fra.css": "energy decay (Schroeder) curve"}


def split_line(line, width=120):
    inside = [False] * len(line)
    for m in re.finditer(r"\$[^$]+\$|`[^`]+`", line):
        for k in range(m.start(), m.end()):
            inside[k] = True
    cut = max(k for k in range(min(width, len(line))) if line[k] == " " and not inside[k])
    indent = re.match(r"\s*", line).group(0)
    rest = line[cut + 1:]
    if line.lstrip().startswith("/*"):
        indent += "   "  # a CSS comment's continuation lines up under its text
    return [line[:cut], indent + rest]


for rel, key in FILES.items():
    p = ROOT / rel
    lines = p.read_text(encoding="utf-8").split("\n")
    out = []
    for line in lines:
        out.extend(split_line(line) if key in line and len(line) > 120 else [line])
    p.write_text("\n".join(out), encoding="utf-8", newline="\n")
    print(rel, "longest line:", max(len(l) for l in out))
