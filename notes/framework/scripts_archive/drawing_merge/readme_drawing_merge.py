"""This work's section in the archive's index (scripts_archive/README.md), appended at its end, refusing if it is there
already. Line ends are kept as the index has them.

    python readme_drawing_merge.py <path of scripts_archive/README.md>
"""
import os
import sys

README = sys.argv[1]
SECTION = [
    "## drawing-optimization audited and merged into main (`drawing_merge/`, `../canvas_2d_drawing_review.md`)",
    "",
    "| Script | What it did | Status |",
    "|---|---|---|",
    "| `drawing_merge/audit_section.md` | The section \"Audit before the merge into main\" of "
    "`canvas_2d_drawing_review.md` as committed: what the audit of the branch's fifteen commits checked, and that it "
    "found no defect and no conflict with main. | Note |",
    "| `drawing_merge/append_audit.py` | Adds that section before \"## Original review\", refusing unless that heading "
    "occurs once and the audit is absent. Argument: the note's path. | Historical |",
    "| `drawing_merge/readme_drawing_merge.py` | This section of the index, appended at its end. Argument: this "
    "index's path. | Historical |",
]

with open(README, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
if SECTION[0] in text:
    sys.exit("the index holds this section already")
text = text.rstrip("\n") + "\n\n" + "\n".join(SECTION) + "\n"
out = text.replace("\n", "\r\n") if crlf else text
tmp = README + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, README)
print(f"the section appended at the end of the index ({'CRLF' if crlf else 'LF'})")
