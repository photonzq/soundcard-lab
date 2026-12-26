"""Checks that plan Section 159.11 in framework_plan.md equals its archived copy section159_11.md (line endings and the
blank lines around it aside). Run from the repository's root; prints "equal" or "DIFFERENT".
"""
from pathlib import Path

plan = Path("notes/framework/framework_plan.md").read_text(encoding="utf-8").replace("\r\n", "\n")
sub = Path("notes/framework/scripts_archive/android_port/section159_11.md").read_text(encoding="utf-8")
sub = sub.replace("\r\n", "\n").strip("\n")
start = plan.index("### 159.11 ")
end = plan.index("\n## 160. ", start)
print("equal" if plan[start:end].strip("\n") == sub else "DIFFERENT")
