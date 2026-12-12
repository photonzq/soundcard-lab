"""After another session's Section 44 (a time channel, planned: Eqs. 145-147, Tables 85 and 86, Figures 117-119)
reached main first: the merge's conflict in the plan resolved with main's section first and the FRA's signal-to-noise
ratio after it as Section 45, renumbered: Section 44 -> 45, Eqs. 145-154 -> 148-157, Tables 85 and 86 -> 87 and 88,
Figures 117-120 -> 120-123. Every number of a run such as "Eqs. 147 and 148" or "Figures 117 to 120" is mapped once;
the image tags are set from their file names. In the plan only the SNR section's block changes; in every other file
only the lines the fra-snr branch added (git diff BASE..TIP), less the historical scripts and their index rows.
Run from the repository root:  python renumber_snr_section_45.py BASE TIP
"""
import re
import subprocess
import sys
from pathlib import Path

BASE, TIP = sys.argv[1], sys.argv[2]
MAPS = {"eq": {n: n + 3 for n in range(145, 155)}, "table": {85: 87, 86: 88}, "figure": {n: n + 3 for n in range(117, 121)}}
IMAGES = {"stepped": 120, "periodic": 121, "sweep": 122, "sweep_tail": 123}
HISTORICAL = ("plan_snr_section_pointers", "contract_fra_snr", "renumber_snr_section_44", "renumber_snr_section_45")


def run_of(kind):
    def sub(m):
        return re.sub(r"\d+", lambda k: str(MAPS[kind].get(int(k.group(0)), int(k.group(0)))), m.group(0))
    return sub


SEQ = r"\s*\(?\d+\)?(?:\s*(?:,|and|to|-)\s*\(?\d+\)?)*"


def renumber(line):
    line = re.sub(r"\b(Sections?) 44(?=[.\s,)]|$)", r"\1 45", line)
    line = re.sub(r"\b(Sections) 45\.(\d) to 44\.(\d)", r"\1 45.\2 to 45.\3", line)
    line = re.sub(r"^(#{2,3}) 44\.", r"\1 45.", line)
    line = re.sub(r"tag\{(\d+)\}", lambda m: "tag{%d}" % MAPS["eq"].get(int(m.group(1)), int(m.group(1))), line)
    line = re.sub(r"Eqs?\." + SEQ, run_of("eq"), line)
    line = re.sub(r"\bTables?" + SEQ, run_of("table"), line)
    line = re.sub(r"(?<!\[)\bFigures?" + SEQ, run_of("figure"), line)
    for name, n in IMAGES.items():
        line = re.sub(r"!\[Figure \d+\]\(figures/framework_snr_%s\.png\)" % name,
                      f"![Figure {n}](figures/framework_snr_{name}.png)", line)
    return line


# 1. The plan: main's Section 44 first, then the SNR section, renumbered.
plan = Path("notes/framework/framework_plan.md")
text = plan.read_text(encoding="utf-8")
a = text.index("<<<<<<< HEAD\n")
b = text.index("\n=======\n", a)
c = text.index("\n>>>>>>> origin/main\n", b)
mine = text[a + len("<<<<<<< HEAD\n"):b]
theirs = text[b + len("\n=======\n"):c]
if not mine.lstrip().startswith("## 44. The signal-to-noise ratio"):
    raise SystemExit("the conflict's first side is not the SNR section")
mine = "\n".join(renumber(l) for l in mine.split("\n"))
text = text[:a] + theirs + "\n\n" + mine + text[c + len("\n>>>>>>> origin/main"):]
if "<<<<<<<" in text or ">>>>>>>" in text:
    raise SystemExit("the plan holds another conflict")
plan.write_text(text, encoding="utf-8", newline="")
print("plan: main's Section 44 kept, the SNR section is Section 45")

# 2. Every other file the branch changed: only its added lines, not the historical scripts or their rows.
files = subprocess.run(["git", "diff", "--name-only", BASE, TIP], capture_output=True, text=True,
                       check=True).stdout.split()
for name in files:
    if name == "notes/framework/framework_plan.md" or any(h in name for h in HISTORICAL):
        continue
    if not re.search(r"\.(cpp|h|js|py|md|html|css|txt)$", name):
        continue
    diff = subprocess.run(["git", "diff", "-U0", BASE, TIP, "--", name], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout
    added = {l[1:] for l in diff.split("\n") if l.startswith("+") and not l.startswith("+++")}
    p = Path(name)
    if not p.exists():
        continue
    out, changed = [], 0
    for line in p.read_text(encoding="utf-8").split("\n"):
        key = line.rstrip("\r")
        if key in added and not any(h in key for h in HISTORICAL):
            new = renumber(key) + ("\r" if line.endswith("\r") else "")
            changed += new != line
            out.append(new)
        else:
            out.append(line)
    if changed:
        p.write_text("\n".join(out), encoding="utf-8", newline="")
        print(f"{name}: {changed} line(s)")
