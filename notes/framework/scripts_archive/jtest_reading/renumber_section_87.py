"""Renumber the tables and figures of plan Section 87 after Section 86's.

Section 86 already uses Tables 200-203 and Figures 225-226, so Section 87's
Tables 200-204 become 204-208 and its Figures 225-227 become 227-229. Only the
text from the "## 87." heading on is changed. Run from the repository root.
"""
import re
import sys

path = "notes/framework/framework_plan.md"
raw = open(path, "rb").read().decode("utf-8")
start = raw.index("\n## 87. ")
head, tail = raw[:start], raw[start:]

tables = {200: 204, 201: 205, 202: 206, 203: 207, 204: 208}
figures = {225: 227, 226: 228, 227: 229}

def table(m):
    return m.group(1) + str(tables.get(int(m.group(2)), int(m.group(2))))

def figure(m):
    return m.group(1) + str(figures.get(int(m.group(2)), int(m.group(2))))

tail, nt = re.subn(r"(Tables? )(\d{3})", table, tail)
tail, nf = re.subn(r"(Figures? )(\d{3})", figure, tail)
# second numbers in ranges such as "Tables 200 to 204" or "Figures 225-227"
tail, nr = re.subn(r"(Tables \d{3}(?: to |-|–| and ))(\d{3})", table, tail)
tail, nr2 = re.subn(r"(Figures \d{3}(?: to |-|–| and ))(\d{3})", figure, tail)
open(path, "wb").write((head + tail).encode("utf-8"))
print("table refs", nt, "figure refs", nf, "range ends", nr, nr2)
sys.exit(0)
