"""After main's own Section 43 (optimising the release package, Eqs. 143 and 144, Tables 83 and 84, Figure 116) reached
main first: the merge's conflict in the plan resolved with main's section first and the FRA's signal-to-noise ratio
after it as Section 44, renumbered: Section 43 -> 44, Eqs. 143-152 -> 145-154, Tables 83 and 84 -> 85 and 86,
Figures 116-119 -> 117-120. In the plan only the SNR section's block changes; in every other file only the lines that
the fra-snr branch added (git diff BASE..TIP) change, so that main's references to its own Section 43 stay.
Run from the repository root:  python renumber_snr_section_44.py BASE TIP
"""
import re
import subprocess
import sys
from pathlib import Path

BASE, TIP = sys.argv[1], sys.argv[2]
EQ = {n: n + 2 for n in range(143, 153)}
TABLE = {83: 85, 84: 86}
FIGURE = {n: n + 1 for n in range(116, 120)}


def renumber(line):
    line = re.sub(r"\b(Sections?) 43(?=[.\s,)]|$)", r"\1 44", line)
    line = re.sub(r"Sections 43\.(\d) to 43\.(\d)", r"Sections 44.\1 to 44.\2", line)
    line = re.sub(r"^(#{2,3}) 43\.", r"\1 44.", line)
    line = re.sub(r"tag\{(\d+)\}", lambda m: "tag{%d}" % EQ.get(int(m.group(1)), int(m.group(1))), line)

    def eqs(m):
        return re.sub(r"\d+", lambda k: str(EQ.get(int(k.group(0)), int(k.group(0)))), m.group(0))
    line = re.sub(r"Eqs?\.\s*\(?\d+\)?(?:\s*(?:,|and|to|-)\s*\(?\d+\)?)*", eqs, line)
    line = re.sub(r"\b(Tables?) (8[34])\b", lambda m: f"{m.group(1)} {TABLE[int(m.group(2))]}", line)
    line = re.sub(r"\b(Figures?) (11[6-9])\b", lambda m: f"{m.group(1)} {FIGURE[int(m.group(2))]}", line)
    line = re.sub(r"Figures 117 to 119\b", "Figures 117 to 120", line)  # a range whose second number was mapped first
    line = re.sub(r"!\[Figure (11[6-9])\]", lambda m: f"![Figure {FIGURE[int(m.group(1))]}]", line)
    return line


# 1. The plan: main's Section 43 first, then the SNR section, renumbered.
plan = Path("notes/framework/framework_plan.md")
text = plan.read_text(encoding="utf-8")
a = text.index("<<<<<<< HEAD\n")
b = text.index("\n=======\n", a)
c = text.index("\n>>>>>>> origin/main\n", b)
mine = text[a + len("<<<<<<< HEAD\n"):b]
theirs = text[b + len("\n=======\n"):c]
mine = "\n".join(renumber(l) for l in mine.split("\n"))
text = text[:a] + theirs + "\n\n" + mine + text[c + len("\n>>>>>>> origin/main"):]
if "<<<<<<<" in text or ">>>>>>>" in text:
    raise SystemExit("the plan holds another conflict")
plan.write_text(text, encoding="utf-8", newline="")
print("plan: main's Section 43 kept, the SNR section is Section 44")

# 2. Every other file the branch changed: only its added lines.
files = subprocess.run(["git", "diff", "--name-only", BASE, TIP], capture_output=True, text=True,
                       check=True).stdout.split()
for name in files:
    if name == str(plan).replace("\\", "/") or not re.search(r"\.(cpp|h|js|py|md|html|css|txt)$", name):
        continue
    diff = subprocess.run(["git", "diff", "-U0", BASE, TIP, "--", name], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout
    added = {l[1:] for l in diff.split("\n") if l.startswith("+") and not l.startswith("+++")}
    p = Path(name)
    if not p.exists():
        continue
    raw = p.read_text(encoding="utf-8")
    out, changed = [], 0
    for line in raw.split("\n"):
        key = line.rstrip("\r")
        if key in added:
            new = renumber(key) + ("\r" if line.endswith("\r") else "")
            changed += new != line
            out.append(new)
        else:
            out.append(line)
    if changed:
        p.write_text("\n".join(out), encoding="utf-8", newline="")
        print(f"{name}: {changed} line(s)")
