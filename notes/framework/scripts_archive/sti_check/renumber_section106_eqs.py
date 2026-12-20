"""Section 106's equations from 431-435 to 433-437 in section106.md, before it went into the plan: another session's
Section 44.7 (c27fd907) took Eqs. 431 and 432 first. Replaces the tags and every "Eq." or "Eqs." mention, highest
number first so that no number is moved twice. Run from this folder: python renumber_section106_eqs.py
"""
import re
from pathlib import Path

p = Path(__file__).resolve().parent / "section106.md"
s = p.read_text(encoding="utf-8")
before = sorted(set(int(m) for m in re.findall(r"\\tag\{(\d+)\}", s)))
assert before == [431, 432, 433, 434, 435], before
for old in (435, 434, 433, 432, 431):
    new = old + 2
    s = s.replace("\\tag{%d}" % old, "\\tag{%d}" % new)
    s = re.sub(r"(Eqs?\. (?:\d+, |\d+ to |\d+ and )*)%d\b" % old, lambda m: m.group(1) + str(new), s)
    s = re.sub(r"(Eqs\. %d)( to | and )" % old, lambda m: "Eqs. %d" % new + m.group(2), s)
p.write_text(s, encoding="utf-8")
print("tags:", sorted(set(int(m) for m in re.findall(r"\\tag\{(\d+)\}", s))))
print("mentions:", sorted(set(re.findall(r"Eqs?\. [0-9][0-9 ,toand]*", s))))
