"""The rows of the fix of the Windows build's one warning (plan Section 159.49) in the archive's index, after the row of
commit_on.py, refusing unless that row occurs once and these rows are absent. Line ends are kept as the index has them.

    python readme_159_49_fix.py <path of scripts_archive/README.md>
"""
import os
import sys

README = sys.argv[1]
AFTER = "| `android_port/commit_on.py` |"
ROWS = [
    "| `android_port/fix_queue_check_shadow.py` | The Windows build's one warning fixed (Section 159.49): the inner "
    "`int16_t q` of `check_rows_rate` in `gateway/checks/queue_check.cpp`, which hid the function's `SendQueue q` "
    "(MSVC's C4456), renamed `code`; the block found once or nothing written, a second run changes nothing. Argument: "
    "the file's path. | Historical |",
    "| `android_port/append_159_49_fix.py` | Adds the fix's paragraph at the end of Section 159.49, refusing unless "
    "159.49 occurs once and the paragraph is absent. Argument: the plan's path. | Historical |",
    "| `android_port/readme_159_49_fix.py` | These rows, after the row of `commit_on.py`. Argument: this index's "
    "path. | Historical |",
]

with open(README, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
lines = raw.decode("utf-8").replace("\r\n", "\n").split("\n")
if any(line.startswith("| `android_port/fix_queue_check_shadow.py` |") for line in lines):
    sys.exit("the index holds these rows already")
at = [i for i, line in enumerate(lines) if line.startswith(AFTER)]
if len(at) != 1:
    sys.exit(f"the row of commit_on.py occurs {len(at)} times, not once")
lines[at[0] + 1:at[0] + 1] = ROWS
text = "\n".join(lines)
out = text.replace("\n", "\r\n") if crlf else text
tmp = README + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, README)
print(f"{len(ROWS)} rows inserted after the row of commit_on.py ({'CRLF' if crlf else 'LF'})")
