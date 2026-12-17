"""Inventory of the plan's frame-drop sections before they move to e2x2_frame_drops.md: for each block (65.4-65.5, 67,
69, 70, 72, 74, 75, 77) its line range, the equation tags, tables and figures it defines, the citation keys it uses,
and the references from it to equations, tables, figures and sections outside the moved blocks.

    python inventory.py   (from this folder)
"""
import re
from pathlib import Path

PLAN = Path(__file__).resolve().parents[2] / "framework_plan.md"
lines = PLAN.read_text(encoding="utf-8").split("\n")

# the blocks by their headings: (first heading, the heading that ends the block)
BLOCKS = [("### 65.4 ", "## 66. "), ("## 67. ", "## 68. "), ("## 69. ", "## 70. "), ("## 70. ", "## 71. "),
          ("## 72. ", "## References"), ("## 74. ", "## 75. "), ("## 75. ", "## 76. "), ("## 77. ", "## 78. ")]


def find(prefix):
    hits = [i for i, ln in enumerate(lines) if ln.startswith(prefix)]
    if len(hits) != 1:
        raise SystemExit(f"{prefix!r} found {len(hits)} times")
    return hits[0]


ranges = [(find(a), find(b)) for a, b in BLOCKS]
moved = set()
for a, b in ranges:
    moved.update(range(a, b))
text_of = lambda rng: "\n".join(lines[rng[0]:rng[1]])  # noqa: E731

eq_def = re.compile(r"\\tag\{(\d+)\}")
tab_def = re.compile(r"^\*Table (\d+)\.")
fig_def = re.compile(r"^!\[Figure (\d+)\]\(([^)]+)\)")
cite = re.compile(r"\[([A-Z]{1,3}\d{1,3}[a-z]?)(?:,[^\]]*)?\]")
eq_ref = re.compile(r"Eqs?\.\s*\(?(\d+)\)?")
tab_ref = re.compile(r"Tables? (\d+)")
fig_ref = re.compile(r"Figures? (\d+)")
sec_ref = re.compile(r"Sections? (\d+)(?:\.(\d+))?")

defs = {"eq": set(), "tab": set(), "fig": set()}
for (a, b), (h, _) in zip(ranges, BLOCKS):
    t = text_of((a, b))
    eqs = [int(x) for x in eq_def.findall(t)]
    tabs = [int(m.group(1)) for ln in lines[a:b] for m in [tab_def.match(ln)] if m]
    figs = [(int(m.group(1)), m.group(2)) for ln in lines[a:b] for m in [fig_def.match(ln)] if m]
    defs["eq"].update(eqs)
    defs["tab"].update(tabs)
    defs["fig"].update(n for n, _ in figs)
    print(f"{h.strip():10s} lines {a + 1}-{b}: {b - a} lines; Eqs {eqs}; Tables {tabs}; Figures {[n for n, _ in figs]}")

alltext = "\n".join(lines[i] for i in sorted(moved))
keys = sorted(set(cite.findall(alltext)))
print(f"\ncitation keys used in the moved text ({len(keys)}): {' '.join(keys)}")

moved_secs = {"65.4", "65.5", "67", "69", "70", "72", "74", "75", "77"}


def is_moved_sec(s, sub):
    return s in {"67", "69", "70", "72", "74", "75", "77"} or (s == "65" and sub in ("4", "5"))


out_eq = sorted({int(n) for n in eq_ref.findall(alltext)} - defs["eq"])
out_tab = sorted({int(n) for n in tab_ref.findall(alltext)} - defs["tab"])
out_fig = sorted({int(n) for n in fig_ref.findall(alltext)} - defs["fig"])
out_sec = sorted({f"{s}.{sub}" if sub else s for s, sub in sec_ref.findall(alltext) if not is_moved_sec(s, sub)},
                 key=lambda x: [int(p) for p in x.split(".")])
print(f"equation numbers referred to but defined elsewhere: {out_eq}")
print(f"table numbers referred to but defined elsewhere: {out_tab}")
print(f"figure numbers referred to but defined elsewhere: {out_fig}")
print(f"sections referred to that stay in the plan: {out_sec}")

# references from the rest of the plan to the moved definitions
rest = "\n".join(ln for i, ln in enumerate(lines) if i not in moved)
print(f"\nfrom the rest of the plan: Eqs {sorted({int(n) for n in eq_ref.findall(rest)} & defs['eq'])}, "
      f"Tables {sorted({int(n) for n in tab_ref.findall(rest)} & defs['tab'])}, "
      f"Figures {sorted({int(n) for n in fig_ref.findall(rest)} & defs['fig'])}")
