"""Adds the audit of drawing-optimization (audit_section.md beside this script) to canvas_2d_drawing_review.md, before
its section "## Original review", refusing unless that heading occurs once and the audit is absent. Line ends are kept
as the note has them.

    python append_audit.py <path of notes/framework/canvas_2d_drawing_review.md>
"""
import os
import sys

NOTE = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
ANCHOR = "\n## Original review\n"
with open(NOTE, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
with open(os.path.join(HERE, "audit_section.md"), encoding="utf-8") as fh:
    section = fh.read().replace("\r\n", "\n").strip("\n") + "\n"
if "\n## Audit before the merge into main\n" in text:
    sys.exit("the note holds the audit already")
if text.count(ANCHOR) != 1:
    sys.exit(f"the section '## Original review' occurs {text.count(ANCHOR)} times, not once")
at = text.index(ANCHOR) + 1
text = text[:at] + section + "\n" + text[at:]
out = text.replace("\n", "\r\n") if crlf else text
tmp = NOTE + ".tmp"
with open(tmp, "wb") as fh:
    fh.write(out.encode("utf-8"))
os.replace(tmp, NOTE)
print(f"the audit added before the original review ({'CRLF' if crlf else 'LF'})")
