"""Plan Section 103: its prose paragraphs rewrapped to 120 characters (six lines ran over), inline mathematics kept whole on
one line, tables, headings, displayed equations, figures and captions left as they are; the archived section103.md
made equal to the section as it now stands in the plan. Argument: the repository root.
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
here = Path(__file__).resolve().parent
p = root / "notes/framework/framework_plan.md"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
head = "\n## 103. The lock-in's statistics kept in blocks"
i = s.find(head)
if i < 0 or s.count(head) != 1:
    sys.exit("Section 103 is not there once")
j = s.find("\n## ", i + 1)
j = len(s) if j < 0 else j
lines = s[i + 1:j].split("\n")


def prose(line):
    return line.strip() != "" and not line.startswith(("|", "#", "$$", "![", "*Figure", "*Table", "\\tag")) \
        and not line.startswith(("n' =", "n =", "C(B)", "M' =", "M =")) and "\\tag{" not in line


in_math = False
out, k = [], 0
while k < len(lines):
    line = lines[k]
    if line.strip() == "$$":
        in_math = not in_math
        out.append(line)
        k += 1
        continue
    if in_math or not prose(line):
        out.append(line)
        k += 1
        continue
    m = k
    while m < len(lines) and prose(lines[m]) and lines[m].strip() != "$$":
        m += 1
    para = lines[k:m]
    if any(len(x) > 120 for x in para):
        toks = re.findall(r"\$[^$]+\$\S*|\S+", " ".join(para))
        cur, new = "", []
        for t in toks:
            if cur and len(cur) + 1 + len(t) > 120:
                new.append(cur)
                cur = t
            else:
                cur = t if not cur else cur + " " + t
        new.append(cur)
        out.extend(new)
    else:
        out.extend(para)
    k = m
section = "\n".join(out)
s = s[:i + 1] + section + s[j:]
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
(here / "section103.md").write_text(section.rstrip("\n") + "\n", encoding="utf-8")
long_lines = [x for x in section.split("\n") if len(x) > 120 and not x.startswith("|")]
print("rewrapped; lines over 120 left:", len(long_lines))
