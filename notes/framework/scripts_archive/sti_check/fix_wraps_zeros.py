"""After notes_zeros_fix.py: interfaces.md Section 13.4's paragraph back to its committed wrapping with only the
sentence on the zeros replaced (a plain re-wrap had split a formula and a code span across lines), and the plan's
paragraphs of the fix (Section 106.10's checks, Section 109's fix as built) wrapped at 120 characters without
breaking inside $...$ or `...`. Argument: the repository root.
"""
import re
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
NOTES = ROOT / "notes" / "framework"
NBSP = "\u0007"  # a placeholder for spaces inside $...$ and `...` while wrapping


def wrap_protected(text, width=120):
    protected = re.sub(r"(\$[^$]+\$|`[^`]+`)", lambda m: m.group(0).replace(" ", NBSP), text)
    lines = textwrap.wrap(protected, width=width, break_long_words=False, break_on_hyphens=False)
    return [l.replace(NBSP, " ") for l in lines]


# interfaces.md: the committed paragraph, the sentence replaced in place
inter = NOTES / "interfaces.md"
head = subprocess.run(["git", "-C", str(ROOT), "show", "HEAD:notes/framework/interfaces.md"], capture_output=True,
                      text=True, encoding="utf-8").stdout.replace("\r\n", "\n")
old = ("start. As built, the band energy the backward filter moves before the start is not counted, which leaves the direct\n"
       "sound out of the octave values (framework_plan.md, Section 109). In each band, Lundeby's iteration estimates the\n"
       "noise floor from the tail, fits the late decay (5 to 25 dB above\n")
new = ("start. The filter also runs over 0.3 s of zeros placed before the start, and the band energy it moves into them, the\n"
       "direct sound's, is added at the start (framework_plan.md, Section 109). In each band, Lundeby's iteration estimates\n"
       "the noise floor from the tail, fits the late decay (5 to 25 dB above\n")
if head.count(old) != 1:
    sys.exit("interfaces.md: the committed sentence not found once")
cur = inter.read_text(encoding="utf-8")
a = head.index("**What the gateway computes.** When a complete impulse result arrives")
b = head.index("\n\n", a)
para_head = head[a:b].replace(old.rstrip("\n"), new.rstrip("\n"))
ca = cur.index("**What the gateway computes.** When a complete impulse result arrives")
cb = cur.index("\n\n", ca)
cur = cur[:ca] + para_head + cur[cb:]
inter.write_text(cur, encoding="utf-8", newline="\n")

# the plan: re-wrap the fix's paragraphs, keeping formulas and code spans whole
plan = NOTES / "framework_plan.md"
lines = plan.read_text(encoding="utf-8").split("\n")
starts = ("**Checks.** `gateway/checks/sti_check.cpp` checks each step",
          "**The user chose zeros before the start, 0.3 s",
          "Two checks now hold the direct sound in place.")
for start in starts:
    idx = [i for i, l in enumerate(lines) if l.startswith(start)]
    if len(idx) != 1:
        sys.exit(f"plan: {start!r} found {len(idx)} times")
    i = idx[0]
    e = i
    while e + 1 < len(lines) and lines[e + 1].strip():
        e += 1
    lines[i:e + 1] = wrap_protected(" ".join(lines[i:e + 1]))
plan.write_text("\n".join(lines), encoding="utf-8", newline="\n")
print("wrapped")
