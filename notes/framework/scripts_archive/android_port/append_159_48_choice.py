"""Adds the user's choice L2 (section159_48_choice.md beside this script) as the last paragraph of plan Section 159.48,
before the next heading, refusing unless 159.48 occurs once and the paragraph is absent. Line ends are kept as the
plan has them.

    python append_159_48_choice.py <path of framework_plan.md>
"""
import os
import re
import sys

PLAN = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
with open(PLAN, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
with open(os.path.join(HERE, "section159_48_choice.md"), encoding="utf-8") as fh:
    para = fh.read().replace("\r\n", "\n").strip("\n") + "\n\n"

if para.split("\n")[0] in text:
    sys.exit("the paragraph stands in the plan already")
heads = [m.start() for m in re.finditer(r"(?m)^### 159\.48 ", text)]
if len(heads) != 1:
    sys.exit(f"Section 159.48 occurs {len(heads)} times, not once")
nxt = re.compile(r"(?m)^#{2,3} ").search(text, heads[0] + 1)
if nxt is None:
    sys.exit("no heading follows Section 159.48")
text = text[:nxt.start()] + para + text[nxt.start():]
out = text.replace("\n", "\r\n") if crlf else text
tmp = PLAN + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, PLAN)
print(f"the choice added at the end of Section 159.48 ({para.count(chr(10)) - 1} lines, {'CRLF' if crlf else 'LF'})")
