"""Records in plan Section 159.55, claim 5b (framework_plan.md), the user's choice of no lock for now: whenever a stream
is open, Android's audio server keeps the processor awake already. The anchor must occur once, else nothing is
written; the plan's line endings are kept. Run from the repository's root: python <this script>
"""
import sys
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
OLD = """without the locks and once with them, comparing how the pages answer and the gaps in the gateway's console.
"""
NEW = """without the locks and once with them, comparing how the pages answer and the gaps in the gateway's console.

The user chose 1, no lock for now: whenever a stream is open, and so whenever the engine does something, Android's
audio server keeps the processor awake already; the case left, an engine idle with the screen off, is not worth a lock
yet. Should the pages be found to stall in that case, 2 is the remedy, and the trial above shows it.
"""

data = PLAN.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in data else "\n"
o, n = OLD.replace("\n", nl), NEW.replace("\n", nl)
if data.count(o) != 1:
    sys.exit(f"anchor found {data.count(o)} times: nothing written")
PLAN.write_bytes(data.replace(o, n).encode("utf-8"))
print("Section 159.55, claim 5b: the user's choice written")
