"""Insert the plan's Section 53 (the lock-in history kept on disk) before the References of framework_plan.md.

The section's text is section53.md beside this script. The plan's line endings are kept. Refuses to run twice.

Run from the repository's root:  python notes/framework/scripts_archive/lockin_history/notes_lockin_history.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent.parent / "framework_plan.md"

text = PLAN.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in text else "\n"
if "## 53. " in text:
    raise SystemExit("Section 53 is already in the plan")
anchor = nl + "## References" + nl
assert text.count(anchor) == 1, "the References heading must occur once"
section = (HERE / "section53.md").read_text(encoding="utf-8").strip("\n").replace("\n", nl)
text = text.replace(anchor, nl + section + nl + anchor, 1)
PLAN.write_bytes(text.encode("utf-8"))
print("Section 53 inserted")
