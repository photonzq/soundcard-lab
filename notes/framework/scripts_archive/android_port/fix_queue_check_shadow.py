"""The one compiler warning of the merge's Windows build (framework_plan.md, Section 159.49), fixed as the user asked:
in check_rows_rate of gateway/checks/queue_check.cpp, the loop that reads back the 16-bit level codes declared an inner
`int16_t q` that hid the function's `SendQueue q` (MSVC's C4456 at /W4, since 038f1605); it is now `code`. A rename
only: the check reads the same bytes and compares the same text. The block is found exactly once, or nothing is
written; a file that holds the new block already is left as it is. Line ends are kept as the file has them.

    python fix_queue_check_shadow.py <path of gateway/checks/queue_check.cpp>
"""
import os
import sys

PATH = sys.argv[1]
OLD = ("        int16_t q;\n"
       "        std::memcpy(&q, codes.data() + 2 * i, 2);\n"
       "        coded += (i ? \" \" : \"\") + std::to_string(q);\n")
NEW = ("        int16_t code;\n"
       "        std::memcpy(&code, codes.data() + 2 * i, 2);\n"
       "        coded += (i ? \" \" : \"\") + std::to_string(code);\n")

with open(PATH, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
if text.count(NEW) == 1 and OLD not in text:
    print("the rename stands already: nothing written")
    sys.exit(0)
if text.count(OLD) != 1:
    sys.exit(f"the block to rename occurs {text.count(OLD)} times, not once: nothing written")
text = text.replace(OLD, NEW)
out = text.replace("\n", "\r\n") if crlf else text
tmp = PATH + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, PATH)
print(f"renamed the inner q to code in check_rows_rate ({'CRLF' if crlf else 'LF'})")
