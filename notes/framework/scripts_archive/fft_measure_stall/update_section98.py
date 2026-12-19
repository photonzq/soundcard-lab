"""framework_plan.md: Section 98 in the working tree replaced by section98.md as it now stands (the user's choices in
98.6 and what the measuring thread leaves waiting in 98.7). Section 98 runs to the next section's heading or to the
end. Run from the repository's root."""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from notes_section98 import section  # noqa: E402

p = pathlib.Path("notes/framework/framework_plan.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if s.count("\n## 98. ") != 1:
    raise SystemExit("Section 98 not found once")
a = s.index("\n## 98. ") + 1
b = s.find("\n## 99. ", a)
b = len(s) if b < 0 else b + 1
tail = s[b:]
s = s[:a] + section() + "\n" + ("\n" + tail if tail else "")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("Section 98 replaced")
