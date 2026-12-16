"""Plan Section 55.5 after edit_meters_log_row.py: the status goes under the controls in a window too narrow for the
group (said so), and the paragraph re-wrapped at 120 characters. Argument: the repository root.

    python edit_plan_meters_log_row_wrap.py <repository root>"""
import sys
import textwrap
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
p = ROOT / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")

old = """the entry wrap to a new line together, so that the entry and the status stay right of Clear CSV at any width of the
window, and the status keeps"""
new = """the entry wrap to a new line together, so that the entry and the status stay right of Clear CSV in any window wide
enough for the group (in a narrower one the status goes under the controls), and the status keeps"""
if s.count(old) != 1:
    raise SystemExit(f"expected one match, found {s.count(old)}")
s = s.replace(old, new)

start = s.index("In the trend's tools, right of Clear CSV, the entry")
end = s.index("\n\n", start)
para = " ".join(s[start:end].split("\n"))
s = s[:start] + "\n".join(textwrap.wrap(para, 120, break_long_words=False, break_on_hyphens=False)) + s[end:]
if crlf:
    s = s.replace("\n", "\r\n")
p.write_bytes(s.encode("utf-8"))
print("Section 55.5 paragraph rewrapped")
