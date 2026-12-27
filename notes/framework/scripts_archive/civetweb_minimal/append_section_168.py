"""Appends section168.md (beside this script) at the end of the plan, with the plan's line ends, refusing unless the
plan's last section is 167 and no Section 168 exists. Argument: the plan's path.
"""
import os
import re
import sys

plan = sys.argv[1]
text = open(plan, encoding="utf-8", newline="").read()
crlf = "\r\n" in text
body = text.replace("\r\n", "\n")
heads = re.findall(r"^## (\d+)\.", body, flags=re.M)
if not heads or heads[-1] != "167" or "168" in heads:
    sys.exit(f"refused: the last section is {heads[-1] if heads else None}, Section 168 present: {'168' in heads}")
new = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "section168.md"), encoding="utf-8").read()
new = new.replace("\r\n", "\n")
body = body.rstrip("\n") + "\n\n" + new.rstrip("\n") + "\n"
with open(plan, "w", encoding="utf-8", newline="") as f:
    f.write(body.replace("\n", "\r\n") if crlf else body)
print("appended Section 168")
