"""Renumbers the new citation keys of the frame-drops note's Section 10 (windows.md beside this script) into reading
order after the draft used FD6 for the isochronous-transfer page, FD7 for Microsoft's media guidance and FD7a for the
PCIe link-power page: FD6 -> FD5, FD7 -> FD6, FD7a -> FD7. Keys are matched whole (FD7 is not touched inside FD7a).

    python renumber_fd_keys.py"""
import re
from pathlib import Path

p = Path(__file__).resolve().parent / "windows.md"
t = p.read_text(encoding="utf-8")
mapping = {"FD6": "FD5", "FD7": "FD6", "FD7a": "FD7"}
t2, n = re.subn(r"\bFD(6|7a|7)\b", lambda m: mapping["FD" + m.group(1)], t)
print(f"{n} keys renumbered")
p.write_text(t2, encoding="utf-8")
