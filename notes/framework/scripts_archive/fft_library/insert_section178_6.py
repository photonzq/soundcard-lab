"""Appends plan Section 178.6 (section178_6.md beside this script) to framework_plan.md, after 178.5, which ends the
plan; refuses when 178.6 is there already, when 178.5 is not the last subsection, or when the text still holds a
placeholder of a result not yet in. The plan's own line endings are kept.

    python insert_section178_6.py <repository root>
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes" / "framework" / "framework_plan.md"
text = (Path(__file__).resolve().parent / "section178_6.md").read_text(encoding="utf-8")
assert "RESULT_" not in text, "a result is still a placeholder"
s = plan.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
body = s.replace("\r\n", "\n")
assert "### 178.6 " not in body, "178.6 is in the plan already"
last = body.rfind("\n### ")
assert body[last:].startswith("\n### 178.5 "), "178.5 is not the plan's last subsection"
assert "\n## " not in body[last:], "a section follows 178.5"
out = body.rstrip("\n") + "\n" + text.rstrip("\n") + "\n"
plan.write_bytes(out.replace("\n", nl).encode("utf-8"))
print("178.6 appended:", text.count("\n"), "lines")
