# Copies plan Section 80.7 as it now stands into waterfall_window_notes.py's SECTION, so that the archived script
# holds the text as written. The plan's section runs from "\n### 80.7 " to the end of the file.
import sys
from pathlib import Path
here = Path(sys.argv[1]).resolve()
plan = (here.parent / "framework_plan.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
sec = plan[plan.index("\n### 80.7 "):]
script = here / "waterfall_window_notes.py"
s = script.read_text(encoding="utf-8")
a = s.index('SECTION = r"""') + len('SECTION = r"""')
b = s.index('"""\n\nCONTRACT_PAIRS')
s = s[:a] + sec + s[b:]
script.write_text(s, encoding="utf-8", newline="")
print("SECTION synced:", len(sec), "characters")
