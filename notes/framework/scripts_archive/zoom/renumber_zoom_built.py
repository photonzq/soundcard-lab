"""Puts plan Sections 99.10 to 99.12 (the zoom spectrum's questions, answers and as-built record) before Section 100
when both were appended at the end of the plan on different branches, and renumbers the as-built record's table and
figures after Section 100's: Table 228 becomes Table 236, Figures 270 and 271 become Figures 275 and 276.

The renumbering touches only the zoom text: plan Sections 99.10 to 99.12, notes_zoom_built.py (which wrote
Section 99.12) and the two README rows of the zoom scripts that name the numbers. Section 100's own Table 228 and
Figures 270 to 274 are left as they are. A conflict left by `git merge` at the end of the plan is resolved with the
zoom sections first; without conflict markers the plan is only renumbered.

Run from anywhere: python renumber_zoom_built.py
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent            # notes/framework/scripts_archive/zoom
PLAN = HERE.parents[1] / "framework_plan.md"      # notes/framework/framework_plan.md
README = HERE.parent / "README.md"                # notes/framework/scripts_archive/README.md
BUILT = HERE / "notes_zoom_built.py"

# Explicit phrases first, then the general forms; each is (pattern, replacement).
RULES = [
    (r"Figures 270 and 271", "Figures 275 and 276"),
    (r"Figures 270 \(the parts", "Figures 275 (the parts"),
    (r"and 271 \(the", "and 276 (the"),
    (r"(?<![\d.])Table 228(?!\d)", "Table 236"),
    (r"(?<![\d.])(Figures?) 270(?!\d)", r"\1 275"),
    (r"(?<![\d.])(Figures?) 271(?!\d)", r"\1 276"),
]


def renumber(text):
    counts = []
    for pattern, repl in RULES:
        text, n = re.subn(pattern, repl, text)
        counts.append(n)
    return text, counts


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


# 1. The plan: resolve the end-of-file conflict, zoom sections first.
plan = read(PLAN)
lines = plan.splitlines(keepends=True)
starts = [i for i, s in enumerate(lines) if s.startswith("<<<<<<< ")]
mids = [i for i, s in enumerate(lines) if s.rstrip("\r\n") == "======="]
ends = [i for i, s in enumerate(lines) if s.startswith(">>>>>>> ")]
if starts or mids or ends:
    if not (len(starts) == len(mids) == len(ends) == 1 and starts[0] < mids[0] < ends[0]):
        raise SystemExit(f"unexpected conflict markers: {starts} {mids} {ends}")
    s, m, e = starts[0], mids[0], ends[0]
    ours, theirs = lines[s + 1:m], lines[m + 1:e]
    if not ours[0].startswith("### 99.10 ") or not theirs[0].startswith("## 100. "):
        raise SystemExit("the conflict is not the zoom sections against Section 100")
    eol = "\r\n" if lines[0].endswith("\r\n") else "\n"
    lines = lines[:s] + ours + [eol] + theirs + lines[e + 1:]
    print(f"conflict resolved: {len(ours)} zoom lines, then {len(theirs)} lines of Section 100")
else:
    print("no conflict markers in the plan")

# 2. The plan: renumber Sections 99.10 to 99.12 only.
first = next(i for i, s in enumerate(lines) if s.startswith("### 99.10 "))
last = next(i for i, s in enumerate(lines) if s.startswith("## 100. "))
zoom, counts = renumber("".join(lines[first:last]))
print("plan 99.10-99.12 replacements per rule:", counts)
plan_new = "".join(lines[:first]) + zoom + "".join(lines[last:])
write(PLAN, plan_new)

# 3. The script that wrote Section 99.12.
built, counts = renumber(read(BUILT))
write(BUILT, built)
print("notes_zoom_built.py replacements per rule:", counts)

# 4. The README rows of the zoom scripts.
rows = read(README).splitlines(keepends=True)
total = [0] * len(RULES)
for i, row in enumerate(rows):
    if row.startswith("| `zoom/fig_zoom_built.py`") or row.startswith("| `zoom/notes_zoom_built.py`"):
        rows[i], counts = renumber(row)
        total = [a + b for a, b in zip(total, counts)]
write(README, "".join(rows))
print("README zoom rows replacements per rule:", total)

# 5. Every table and figure caption number in the plan is used once, and Section 99 keeps no old number.
captions = re.findall(r"(?m)^\*(Table|Figure) (\d+)\.", plan_new)
seen = {}
for kind, num in captions:
    seen[(kind, int(num))] = seen.get((kind, int(num)), 0) + 1
twice = sorted(k for k, v in seen.items() if v > 1)
print("caption numbers used more than once:", twice if twice else "none")
for kind in ("Table", "Figure"):
    nums = sorted(n for k, n in seen if k == kind)
    print(f"{kind} captions: {len(nums)}, highest {nums[-1]}")
sec99 = plan_new[plan_new.index("\n## 99. "):plan_new.index("\n## 100. ")]
left = re.findall(r"(?:Table 228|Figures? 27[01])(?!\d)", sec99)
print("old numbers left in Section 99:", left if left else "none")
