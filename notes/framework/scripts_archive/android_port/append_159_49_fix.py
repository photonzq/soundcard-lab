"""Adds the fix of the Windows build's one warning as the last paragraph of plan Section 159.49, before the next heading,
refusing unless 159.49 occurs once and the paragraph is absent. Line ends are kept as the plan has them.

    python append_159_49_fix.py <path of framework_plan.md>
"""
import os
import re
import sys

PLAN = sys.argv[1]
PARA = (
    "The user then had that warning fixed. In `check_rows_rate` of `gateway/checks/queue_check.cpp` the loop's inner\n"
    "`int16_t q` is now `code` (`fix_queue_check_shadow.py`), a rename that leaves the bytes the check reads and the texts\n"
    "it compares as they were. MSVC, compiling that file alone with the project's options for it (`/W4 /permissive- /utf-8\n"
    "/EHsc /wd4324`, C++20, the gateway's three definitions), gives C4456 at line 425 before the rename and no warning\n"
    "after it, and on the Linux test computer `queue_check` built from main with the rename (no warning) passes all 132 of\n"
    "its checks.\n\n")

with open(PLAN, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
if PARA.split("\n")[0] in text:
    sys.exit("the paragraph stands in the plan already")
heads = [m.start() for m in re.finditer(r"(?m)^### 159\.49 ", text)]
if len(heads) != 1:
    sys.exit(f"Section 159.49 occurs {len(heads)} times, not once")
nxt = re.compile(r"(?m)^#{2,3} ").search(text, heads[0] + 1)
if nxt is None:
    sys.exit("no heading follows Section 159.49")
text = text[:nxt.start()] + PARA + text[nxt.start():]
out = text.replace("\n", "\r\n") if crlf else text
tmp = PLAN + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, PLAN)
print(f"the fix added at the end of Section 159.49 ({'CRLF' if crlf else 'LF'})")
