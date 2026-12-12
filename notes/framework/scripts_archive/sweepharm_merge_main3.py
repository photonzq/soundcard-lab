"""After sweepharm_merge_main2.py: the three pointers to Section 43 that a line break split, in the harmonics' check
and two scripts, set to Section 46. Argument: the repository root."""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
for rel, old, new in [
    ("gateway/checks/sweep_harmonics_check.cpp", "// Section 43). The engine's synchronised sweep", "// Section 46). The engine's synchronised sweep"),
    ("notes/framework/scripts_archive/sweep_harmonics_prototype.py", "with the window rules of Section 43, and compares",
     "with the window rules of Section 46, and compares"),
    ("notes/framework/scripts_archive/sweepharm_live_diagnostic.py", "\nSection 43): whether the levels read", "\nSection 46): whether the levels read"),
]:
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    if s.count(old) != 1:
        raise SystemExit(f"{rel}: not found once")
    s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)
