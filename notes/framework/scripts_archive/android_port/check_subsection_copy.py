"""Checks that a subsection of framework_plan.md equals its archived copy (line endings and the blank lines around it
aside): the text from the subsection's heading to the next heading of its level or above. Run from the repository's
root; prints "equal" or "DIFFERENT" and returns 1 for the latter.

Usage: python check_subsection_copy.py <subsection, e.g. 159.12> <copy under scripts_archive/android_port>
"""
import re
import sys
from pathlib import Path

number, copy = sys.argv[1], sys.argv[2]
plan = Path("notes/framework/framework_plan.md").read_text(encoding="utf-8").replace("\r\n", "\n")
sub = (Path("notes/framework/scripts_archive/android_port") / copy).read_text(encoding="utf-8")
sub = sub.replace("\r\n", "\n").strip("\n")
start = plan.index(f"### {number} ")
nxt = re.compile(r"^#{2,3} ", re.M).search(plan, start + 4)
text = plan[start:nxt.start() if nxt else len(plan)].strip("\n")
print("equal" if text == sub else "DIFFERENT")
sys.exit(0 if text == sub else 1)
